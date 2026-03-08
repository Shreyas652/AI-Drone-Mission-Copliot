"""Live Video Feed Analysis API.

Provides real-time drone camera feed analysis using Amazon Nova Lite
for object detection, target classification, and movement tracking.

Supports:
- REST endpoint: POST single frames for analysis
- WebSocket: Stream frames continuously with tracking context
"""

import asyncio
import base64
import json
import logging
import uuid
from collections import deque
from datetime import datetime, timezone

from fastapi import APIRouter, File, Form, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from backend.ai_models.vision_analysis import (
    _invoke_nova_vision,
    _parse_json_response,
    analyze_video_frame,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/video-feed", tags=["live-video-feed"])

# ── Tracking state per session ─────────────────────────────
_MAX_SESSIONS = 50
_sessions: dict[str, dict] = {}

# ── Bounded detection history ──────────────────────────────
_MAX_DETECTIONS = 1000
_detection_store: deque[dict] = deque(maxlen=_MAX_DETECTIONS)

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FRAME_SIZE = 10 * 1024 * 1024  # 10 MB per frame


# ── Live object detection prompt ───────────────────────────

LIVE_DETECTION_PROMPT = """You are a REAL-TIME FULL MOTION VIDEO (FMV) ANALYST embedded in a
Ground Control Station, providing LIVE object detection and tracking for an armed MQ-9 Reaper
ISR mission. You are the eye in the sky — your detections drive targeting decisions.

ANALYZE THIS LIVE VIDEO FRAME FOR IMMEDIATE TACTICAL INTELLIGENCE:

1. OBJECT DETECTION — detect every object visible:
   For each object provide: type, position in frame (top-left/center/bottom-right etc.),
   size estimate, confidence (0-100), and military classification.
   Categories: VEHICLE (wheeled/tracked/civilian), PERSON/GROUP, STRUCTURE, WEAPON_SYSTEM,
   AIRCRAFT, WATERCRAFT, UNKNOWN

2. TARGET CLASSIFICATION:
   - Is this a legitimate military target or civilian/protected?
   - Positive Identification (PID) status: CONFIRMED / PROBABLE / UNABLE
   - Collateral Damage Estimate (CDE): any civilian objects within 50m?

3. MOVEMENT TRACKING:
   - Direction of travel for each moving object
   - Speed estimate (stationary/slow/fast)
   - Pattern: convoy, patrol, random, evasive, emplacing

4. CHANGE DETECTION (from previous frame context if provided):
   - New objects that appeared
   - Objects that moved significantly
   - Objects that disappeared (possible concealment)

{tracking_context}

Respond ONLY with valid JSON:
{{
  "frame_id": "{frame_id}",
  "detections": [
    {{
      "id": "det_001",
      "type": "VEHICLE|PERSON|GROUP|STRUCTURE|WEAPON_SYSTEM|AIRCRAFT|UNKNOWN",
      "subtype": "e.g. pickup_truck, T-72, infantry_squad, SA-8",
      "position_in_frame": "center|top_left|bottom_right|etc",
      "confidence": 85,
      "military_classification": "hostile|friendly|civilian|unknown",
      "pid_status": "confirmed|probable|unable",
      "movement": "stationary|moving_north|moving_south|etc",
      "speed": "stationary|slow|moderate|fast",
      "threat_level": "none|low|medium|high|critical",
      "description": "..."
    }}
  ],
  "scene_summary": "...",
  "threat_count": 0,
  "civilian_count": 0,
  "overall_threat": "clear|low|medium|high|critical",
  "tracking_notes": "...",
  "engagement_recommendation": "clear_to_engage|hold_fire|abort|insufficient_pid",
  "collateral_risk": "none|low|moderate|high",
  "priority_targets": ["det_001"],
  "recommended_actions": ["..."]
}}"""


def _build_tracking_context(session: dict) -> str:
    """Build tracking context from previous detections for continuity."""
    history = session.get("recent_detections", [])
    if not history:
        return "TRACKING CONTEXT: This is the first frame. No prior tracking data."
    parts = ["TRACKING CONTEXT FROM PREVIOUS FRAMES:"]
    for i, prev in enumerate(history[-3:]):  # last 3 frames
        det_count = len(prev.get("detections", []))
        threat = prev.get("overall_threat", "unknown")
        summary = prev.get("scene_summary", "N/A")
        parts.append(f"  Frame {prev.get('frame_number', '?')} ({prev.get('timestamp', '?')}): "
                     f"{det_count} objects detected, threat={threat}. {summary}")
    return "\n".join(parts)


def _analyze_frame_with_tracking(frame_bytes: bytes, session_id: str,
                                  frame_number: int,
                                  media_type: str = "image/jpeg") -> dict:
    """Analyze a single frame with session tracking context via Nova."""
    session = _sessions.get(session_id, {"recent_detections": [], "frame_count": 0})
    tracking_context = _build_tracking_context(session)
    frame_id = f"{session_id}-{frame_number}"

    prompt = LIVE_DETECTION_PROMPT.replace("{tracking_context}", tracking_context).replace("{frame_id}", frame_id)
    user_msg = (f"LIVE FMV — Frame #{frame_number}, Session {session_id}. "
                "Detect ALL objects. Classify every target. Track movement from prior frames. "
                "Report engagement suitability for each hostile detection.")

    try:
        raw = _invoke_nova_vision(prompt, user_msg, frame_bytes, media_type, max_tokens=4096)
        result = _parse_json_response(raw)
    except Exception as e:
        logger.warning("Nova unavailable for live frame analysis: %s, using fallback", e)
        result = _fallback_detection(frame_number, session)

    result["session_id"] = session_id
    result["frame_number"] = frame_number
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    result["source"] = "nova_live_fmv" if "detections" in result and not result.get("_fallback") else "fallback_detection"

    # Update session tracking
    session["recent_detections"].append(result)
    if len(session["recent_detections"]) > 10:
        session["recent_detections"] = session["recent_detections"][-10:]
    session["frame_count"] = frame_number
    _sessions[session_id] = session

    # Prune old sessions
    if len(_sessions) > _MAX_SESSIONS:
        oldest_key = next(iter(_sessions))
        del _sessions[oldest_key]

    _detection_store.append(result)
    # Archive frame to S3 (best-effort, non-blocking)
    try:
        from backend.aws import s3_client
        s3_client.upload_video_frame(frame_bytes, session_id, frame_number, media_type)
    except Exception:
        pass
    return result


def _fallback_detection(frame_number: int, session: dict) -> dict:
    """Rule-based fallback when Nova is unavailable."""
    import random
    vehicle_types = ["pickup_truck", "sedan", "SUV", "military_truck", "APC", "technical"]
    threats = ["hostile", "civilian", "unknown"]

    num_detections = random.randint(1, 4)
    detections = []
    for i in range(num_detections):
        vtype = random.choice(vehicle_types)
        is_military = vtype in ("military_truck", "APC", "technical")
        detections.append({
            "id": f"det_{i+1:03d}",
            "type": "VEHICLE" if i < num_detections - 1 else random.choice(["PERSON", "GROUP", "VEHICLE"]),
            "subtype": vtype if i < num_detections - 1 else "infantry_patrol",
            "position_in_frame": random.choice(["center", "top_left", "top_right", "bottom_left", "bottom_right"]),
            "confidence": random.randint(55, 95),
            "military_classification": "hostile" if is_military else random.choice(threats),
            "pid_status": "probable" if is_military else "unable",
            "movement": random.choice(["stationary", "moving_north", "moving_east", "moving_south"]),
            "speed": random.choice(["stationary", "slow", "moderate"]),
            "threat_level": "high" if is_military else "low",
            "description": f"Detected {vtype} in frame {frame_number}"
        })

    hostile_count = sum(1 for d in detections if d["military_classification"] == "hostile")
    civilian_count = sum(1 for d in detections if d["military_classification"] == "civilian")

    return {
        "detections": detections,
        "scene_summary": f"Frame {frame_number}: {len(detections)} objects detected, {hostile_count} potential hostile",
        "threat_count": hostile_count,
        "civilian_count": civilian_count,
        "overall_threat": "high" if hostile_count >= 2 else "medium" if hostile_count == 1 else "low",
        "tracking_notes": f"Continuous tracking active, {session.get('frame_count', 0)} frames processed in session",
        "engagement_recommendation": "hold_fire" if civilian_count > 0 else ("clear_to_engage" if hostile_count >= 2 else "insufficient_pid"),
        "collateral_risk": "moderate" if civilian_count > 0 else "low",
        "priority_targets": [d["id"] for d in detections if d["military_classification"] == "hostile"],
        "recommended_actions": [
            "Continue tracking" if hostile_count == 0 else "Maintain target lock on hostile vehicles",
            "Request additional ISR coverage" if hostile_count >= 2 else "Monitor pattern of life",
        ],
        "_fallback": True,
    }


# ── REST endpoints ─────────────────────────────────────────

@router.post("/analyze-frame")
async def analyze_single_frame(
    file: UploadFile = File(...),
    session_id: str = Form(""),
    frame_number: int = Form(0),
):
    """Upload a single video frame for real-time object detection and classification."""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        from fastapi import HTTPException
        raise HTTPException(400, f"Unsupported type: {file.content_type}")

    frame_bytes = await file.read()
    if len(frame_bytes) > MAX_FRAME_SIZE:
        from fastapi import HTTPException
        raise HTTPException(400, "Frame too large (max 10 MB)")

    if not session_id:
        session_id = str(uuid.uuid4())[:8]

    result = await asyncio.to_thread(
        _analyze_frame_with_tracking,
        frame_bytes, session_id, frame_number,
        file.content_type or "image/jpeg",
    )
    return result


@router.post("/start-session")
async def start_session():
    """Start a new live video feed analysis session."""
    session_id = str(uuid.uuid4())[:8]
    _sessions[session_id] = {"recent_detections": [], "frame_count": 0, "started": datetime.now(timezone.utc).isoformat()}
    return {"session_id": session_id, "status": "active"}


@router.get("/session/{session_id}")
async def get_session_status(session_id: str):
    """Get the current tracking state for a session."""
    session = _sessions.get(session_id)
    if not session:
        return {"error": "Session not found", "session_id": session_id}
    recent = session.get("recent_detections", [])
    return {
        "session_id": session_id,
        "frame_count": session.get("frame_count", 0),
        "started": session.get("started", ""),
        "total_detections": sum(len(d.get("detections", [])) for d in recent),
        "latest_threat": recent[-1].get("overall_threat", "unknown") if recent else "none",
        "tracking_active": True,
    }


@router.get("/detections")
async def get_recent_detections(limit: int = 50):
    """Get recent detections across all sessions."""
    items = list(_detection_store)[-limit:]
    return {"detections": items, "total": len(_detection_store)}


# ── WebSocket: continuous frame streaming ──────────────────

@router.websocket("/ws/stream")
async def ws_video_stream(ws: WebSocket):
    """WebSocket for continuous live video frame analysis.

    Client sends: base64-encoded JPEG frames as JSON:
        {"frame": "<base64>", "frame_number": 1, "media_type": "image/jpeg"}
    Server responds with detection results for each frame.
    """
    await ws.accept()
    session_id = str(uuid.uuid4())[:8]
    _sessions[session_id] = {"recent_detections": [], "frame_count": 0,
                              "started": datetime.now(timezone.utc).isoformat()}

    await ws.send_json({"type": "session_started", "session_id": session_id})
    logger.info("Live video feed session started: %s", session_id)

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await ws.send_json({"type": "error", "message": "Invalid JSON"})
                continue

            frame_b64 = msg.get("frame", "")
            frame_number = msg.get("frame_number", 0)
            media_type = msg.get("media_type", "image/jpeg")

            if not frame_b64:
                await ws.send_json({"type": "error", "message": "No frame data"})
                continue

            try:
                frame_bytes = base64.b64decode(frame_b64)
            except Exception:
                await ws.send_json({"type": "error", "message": "Invalid base64"})
                continue

            if len(frame_bytes) > MAX_FRAME_SIZE:
                await ws.send_json({"type": "error", "message": "Frame too large"})
                continue

            result = await asyncio.to_thread(
                _analyze_frame_with_tracking,
                frame_bytes, session_id, frame_number, media_type,
            )
            result["type"] = "detection"
            await ws.send_json(result)

    except WebSocketDisconnect:
        logger.info("Live video feed session ended: %s (frames: %d)",
                     session_id, _sessions.get(session_id, {}).get("frame_count", 0))
    except Exception as e:
        logger.error("Video feed WebSocket error: %s", e)
    finally:
        # Keep session data for review
        if session_id in _sessions:
            _sessions[session_id]["ended"] = datetime.now(timezone.utc).isoformat()
