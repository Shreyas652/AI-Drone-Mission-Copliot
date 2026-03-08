"""Security middleware: API key authentication and rate limiting."""

import hashlib
import hmac
import time
from collections import defaultdict

from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from backend.config import config

# Paths that never require authentication
_PUBLIC_PATHS = frozenset({"/", "/health", "/docs", "/openapi.json", "/redoc"})

# Paths that are WebSocket upgrades (auth checked differently)
_WS_PREFIXES = ("/api/drones/ws/", "/api/agent/ws")


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Reject requests missing a valid X-API-Key header.

    When config.security.api_key is empty, all requests are allowed (dev mode).
    """

    async def dispatch(self, request: Request, call_next):
        expected = config.security.api_key
        if not expected:
            return await call_next(request)

        path = request.url.path

        # Allow public endpoints
        if path in _PUBLIC_PATHS:
            return await call_next(request)

        # Allow WebSocket upgrade requests (browsers can't set custom headers on WS)
        if any(path.startswith(p) for p in _WS_PREFIXES):
            return await call_next(request)

        # Allow preflight CORS OPTIONS
        if request.method == "OPTIONS":
            return await call_next(request)

        provided = request.headers.get("X-API-Key", "")
        if not provided or not hmac.compare_digest(provided, expected):
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or missing API key"},
            )

        return await call_next(request)


# ── In-memory sliding-window rate limiter ────────────────────────────────────

# Expensive endpoints that trigger Bedrock / heavy compute
_EXPENSIVE_PREFIXES = (
    "/api/risk/ai",
    "/api/rag/rebuild",
    "/api/rag/query",
    "/api/intel/analyze/",
    "/api/intel/report/generate",
    "/api/missions/scenarios/simulate",
    "/api/missions/route/recommend",
)

# Store: client_key -> list of timestamps
_request_log: dict[str, list[float]] = defaultdict(list)


def _client_key(request: Request) -> str:
    """Derive a rate-limit key from the client IP."""
    forwarded = request.headers.get("X-Forwarded-For")
    ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
    return ip


def _is_expensive(path: str) -> bool:
    return any(path.startswith(p) for p in _EXPENSIVE_PREFIXES)


def _cleanup(timestamps: list[float], window: float) -> list[float]:
    """Remove entries older than *window* seconds."""
    cutoff = time.monotonic() - window
    return [t for t in timestamps if t > cutoff]


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple sliding-window rate limiter per client IP.

    Two tiers:
      - General: config.security.rate_limit_per_minute (default 60)
      - Expensive: config.security.rate_limit_expensive_per_minute (default 10)
    """

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Don't rate-limit public health/root
        if path in _PUBLIC_PATHS or request.method == "OPTIONS":
            return await call_next(request)

        client = _client_key(request)
        now = time.monotonic()
        window = 60.0  # 1-minute window

        # --- expensive tier ---
        if _is_expensive(path):
            exp_key = f"exp:{client}"
            _request_log[exp_key] = _cleanup(_request_log[exp_key], window)
            if len(_request_log[exp_key]) >= config.security.rate_limit_expensive_per_minute:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded for expensive operation"},
                )
            _request_log[exp_key].append(now)

        # --- general tier ---
        gen_key = f"gen:{client}"
        _request_log[gen_key] = _cleanup(_request_log[gen_key], window)
        if len(_request_log[gen_key]) >= config.security.rate_limit_per_minute:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded"},
            )
        _request_log[gen_key].append(now)

        # Evict stale keys periodically (every ~100 requests)
        if len(_request_log) > 500:
            stale_keys = [k for k, v in _request_log.items() if not v or v[-1] < now - window]
            for k in stale_keys:
                del _request_log[k]

        return await call_next(request)
