"""Real terrain and elevation data API.

Uses Open-Meteo Elevation API (free, no API key) for real elevation data,
combined with the global threat database for air-defense risk computation.
Produces composite risk heatmap grids for map overlay.
"""

import logging
import math
import time

import httpx
from fastapi import APIRouter

from backend.data.global_threats import (
    SAM_SYSTEMS,
    get_threats_in_bounds,
    compute_threat_at_point,
)

router = APIRouter(prefix="/api/terrain", tags=["terrain"])
logger = logging.getLogger(__name__)

_MAX_CACHE_ENTRIES = 100
_cache: dict = {}
_CACHE_TTL = 1800  # 30 min (elevation & threats change slowly)

_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=15.0)
    return _http_client


# ── Real elevation via Open-Meteo ──

async def _fetch_elevation_batch(lats: list[float], lons: list[float]) -> list[float]:
    """Fetch real elevation for a batch of coordinates from Open-Meteo."""
    lat_csv = ",".join(f"{la:.4f}" for la in lats)
    lon_csv = ",".join(f"{lo:.4f}" for lo in lons)
    try:
        client = _get_http_client()
        resp = await client.get(
            "https://api.open-meteo.com/v1/elevation",
            params={"latitude": lat_csv, "longitude": lon_csv},
        )
        resp.raise_for_status()
        data = resp.json()
        elevations = data.get("elevation", [])
        if isinstance(elevations, list):
            return [float(e) if e is not None else 0.0 for e in elevations]
        return [float(elevations)] if elevations is not None else [0.0]
    except Exception as e:
        logger.warning("Elevation fetch failed: %s", e)
        return [0.0] * len(lats)


def _classify_terrain(elevation: float, lat: float, lon: float) -> dict:
    """Classify terrain type from elevation and coordinates."""
    if elevation <= 0:
        terrain_type = "water"
        obstacle_density = 0.0
    elif elevation < 50:
        terrain_type = "flat"
        obstacle_density = 0.1
    elif elevation < 200:
        terrain_type = "urban" if abs(lat) < 55 else "flat"
        obstacle_density = 0.4 if terrain_type == "urban" else 0.15
    elif elevation < 500:
        terrain_type = "hilly"
        obstacle_density = 0.3
    elif elevation < 1500:
        terrain_type = "forest" if abs(lat) < 50 else "mountainous"
        obstacle_density = 0.5 if terrain_type == "forest" else 0.6
    else:
        terrain_type = "mountainous"
        obstacle_density = 0.7 + min(0.3, (elevation - 1500) / 5000)

    return {
        "terrain_type": terrain_type,
        "obstacle_density": round(obstacle_density, 2),
    }


@router.get("/elevation-grid")
async def get_elevation_grid(
    lat_min: float = 32.5,
    lat_max: float = 34.5,
    lon_min: float = -113.0,
    lon_max: float = -111.0,
    step: float = 0.25,
):
    """Fetch real elevation data grid from Open-Meteo for the given bounding box."""
    cache_key = f"elev:{lat_min}:{lat_max}:{lon_min}:{lon_max}:{step}"
    cached = _cache.get(cache_key)
    if cached and time.time() - cached["ts"] < _CACHE_TTL:
        return cached["data"]

    lats, lat = [], lat_min
    while lat <= lat_max:
        lats.append(round(lat, 4))
        lat += step
    lons, lon = [], lon_min
    while lon <= lon_max:
        lons.append(round(lon, 4))
        lon += step

    if len(lats) * len(lons) > 400:
        return {"error": "Grid too large. Reduce bounding box or increase step."}

    points = [(la, lo) for la in lats for lo in lons]

    # Batch fetch in groups of 100 (Open-Meteo elevation supports larger batches)
    all_elevations = []
    batch_size = 100
    for i in range(0, len(points), batch_size):
        batch = points[i:i + batch_size]
        batch_lats = [p[0] for p in batch]
        batch_lons = [p[1] for p in batch]
        elevs = await _fetch_elevation_batch(batch_lats, batch_lons)
        all_elevations.extend(elevs)

    grid = []
    for (la, lo), elev in zip(points, all_elevations):
        tc = _classify_terrain(elev, la, lo)
        grid.append({
            "lat": la,
            "lon": lo,
            "elevation_m": round(elev, 1),
            "terrain_type": tc["terrain_type"],
            "obstacle_density": tc["obstacle_density"],
        })

    data = {
        "grid": grid,
        "bounds": {"lat_min": lat_min, "lat_max": lat_max, "lon_min": lon_min, "lon_max": lon_max},
        "step": step,
        "point_count": len(grid),
        "timestamp": time.time(),
    }
    _cache[cache_key] = {"data": data, "ts": time.time()}
    if len(_cache) > _MAX_CACHE_ENTRIES:
        now = time.time()
        for k in [k for k, v in _cache.items() if now - v["ts"] > _CACHE_TTL]:
            del _cache[k]
    return data


# ── Threat zones in viewport ──

@router.get("/threats")
async def get_threat_zones(
    lat_min: float = 32.5,
    lat_max: float = 34.5,
    lon_min: float = -113.0,
    lon_max: float = -111.0,
):
    """Return all known air-defense / radar threat zones visible in the given bounds."""
    threats = get_threats_in_bounds(lat_min, lat_max, lon_min, lon_max)
    return {
        "threats": threats,
        "count": len(threats),
        "bounds": {"lat_min": lat_min, "lat_max": lat_max, "lon_min": lon_min, "lon_max": lon_max},
    }


# ── Composite risk heatmap grid ──

def _elevation_risk(elevation_m: float, drone_alt: float = 300) -> float:
    """Risk from terrain elevation relative to drone altitude.
    Higher terrain = more risk of collision, less margin.
    """
    if elevation_m <= 0:
        return 0
    margin = drone_alt - elevation_m
    if margin < 0:
        return 100  # terrain above drone
    if margin < 50:
        return 80
    if margin < 100:
        return 50
    if margin < 200:
        return 25
    return max(0, 10 - margin / 100)


def _weather_risk(wind_kmh: float, precip_mm: float, visibility_code: int = 0) -> float:
    """Risk from weather conditions."""
    risk = 0
    if wind_kmh > 50:
        risk += 40
    elif wind_kmh > 30:
        risk += 25
    elif wind_kmh > 15:
        risk += 10

    if precip_mm > 5:
        risk += 30
    elif precip_mm > 1:
        risk += 15
    elif precip_mm > 0:
        risk += 5

    # High weather codes = severe conditions
    if visibility_code >= 95:
        risk += 25  # Thunderstorm
    elif visibility_code >= 61:
        risk += 15  # Rain
    elif visibility_code >= 45:
        risk += 20  # Fog

    return min(100, risk)


@router.get("/risk-heatmap")
async def get_risk_heatmap(
    lat_min: float = 32.5,
    lat_max: float = 34.5,
    lon_min: float = -113.0,
    lon_max: float = -111.0,
    step: float = 0.5,
    drone_altitude: float = 300,
):
    """Compute composite risk heatmap grid combining:
    - Real terrain elevation (collision risk)
    - Global air-defense threat database (engagement risk)
    - Real-time weather conditions (operational risk)

    Returns a grid of risk scores (0-100) suitable for canvas overlay rendering.
    """
    cache_key = f"risk:{lat_min}:{lat_max}:{lon_min}:{lon_max}:{step}:{drone_altitude}"
    cached = _cache.get(cache_key)
    if cached and time.time() - cached["ts"] < 300:  # 5 min cache (weather changes)
        return cached["data"]

    # Build grid points
    lats, lat = [], lat_min
    while lat <= lat_max:
        lats.append(round(lat, 4))
        lat += step
    lons, lon = [], lon_min
    while lon <= lon_max:
        lons.append(round(lon, 4))
        lon += step

    if len(lats) * len(lons) > 600:
        return {"error": "Grid too large. Reduce bounding box or increase step."}

    points = [(la, lo) for la in lats for lo in lons]

    # 1) Fetch real elevations in parallel batches
    all_elevations = []
    batch_size = 100
    for i in range(0, len(points), batch_size):
        batch = points[i:i + batch_size]
        elevs = await _fetch_elevation_batch([p[0] for p in batch], [p[1] for p in batch])
        all_elevations.extend(elevs)

    # 2) Fetch real weather for grid (reuse wind-grid endpoint pattern)
    weather_map: dict[tuple, dict] = {}
    try:
        client = _get_http_client()
        weather_batch_size = 50
        for i in range(0, len(points), weather_batch_size):
            batch = points[i:i + weather_batch_size]
            lat_csv = ",".join(f"{p[0]:.4f}" for p in batch)
            lon_csv = ",".join(f"{p[1]:.4f}" for p in batch)
            resp = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat_csv,
                    "longitude": lon_csv,
                    "current": "wind_speed_10m,precipitation,weather_code",
                    "forecast_days": 1,
                    "timezone": "auto",
                },
            )
            resp.raise_for_status()
            data_list = resp.json()
            responses = data_list if isinstance(data_list, list) else [data_list]
            for (la, lo), r in zip(batch, responses):
                c = r.get("current", {}) if isinstance(r, dict) else {}
                weather_map[(la, lo)] = {
                    "wind_kmh": c.get("wind_speed_10m", 0),
                    "precip_mm": c.get("precipitation", 0),
                    "code": c.get("weather_code", 0),
                }
    except Exception as e:
        logger.warning("Weather for risk heatmap failed: %s", e)

    # 3) Compute composite risk per point
    grid = []
    for (la, lo), elev in zip(points, all_elevations):
        # Terrain risk
        t_risk = _elevation_risk(elev, drone_altitude)

        # Threat risk (air defense)
        threat_info = compute_threat_at_point(la, lo, drone_altitude)
        d_risk = threat_info["threat_score"]

        # Weather risk
        wx = weather_map.get((la, lo), {})
        w_risk = _weather_risk(
            wx.get("wind_kmh", 0),
            wx.get("precip_mm", 0),
            wx.get("code", 0),
        )

        # Composite: weighted average (threat is most critical)
        composite = (
            d_risk * 0.50 +   # Air defense is dominant factor
            t_risk * 0.30 +   # Terrain/elevation collision risk
            w_risk * 0.20     # Weather operational risk
        )
        composite = min(100, composite)

        # Determine risk level
        if composite >= 70:
            level = "critical"
        elif composite >= 45:
            level = "high"
        elif composite >= 20:
            level = "medium"
        elif composite > 0:
            level = "low"
        else:
            level = "none"

        grid.append({
            "lat": la,
            "lon": lo,
            "risk_score": round(composite, 1),
            "risk_level": level,
            "elevation_m": round(elev, 1),
            "terrain_risk": round(t_risk, 1),
            "threat_risk": round(d_risk, 1),
            "weather_risk": round(w_risk, 1),
            "threat_systems": threat_info["system_count"],
        })

    data = {
        "grid": grid,
        "bounds": {"lat_min": lat_min, "lat_max": lat_max, "lon_min": lon_min, "lon_max": lon_max},
        "step": step,
        "drone_altitude": drone_altitude,
        "point_count": len(grid),
        "risk_summary": {
            "avg_risk": round(sum(p["risk_score"] for p in grid) / max(1, len(grid)), 1),
            "max_risk": round(max((p["risk_score"] for p in grid), default=0), 1),
            "critical_cells": sum(1 for p in grid if p["risk_level"] == "critical"),
            "high_cells": sum(1 for p in grid if p["risk_level"] == "high"),
        },
        "timestamp": time.time(),
    }
    _cache[cache_key] = {"data": data, "ts": time.time()}
    if len(_cache) > _MAX_CACHE_ENTRIES:
        now = time.time()
        for k in [k for k, v in _cache.items() if now - v["ts"] > _CACHE_TTL]:
            del _cache[k]
    return data
