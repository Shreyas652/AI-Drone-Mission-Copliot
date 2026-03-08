"""Intelligence analysis API routes.

Provides endpoints for:
- Drone image analysis
- Satellite imagery analysis
- Video frame analysis
- Sensor log analysis
- Terrain map analysis
- Intelligence report generation
"""

import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from backend.ai_models.vision_analysis import (
    analyze_drone_image,
    analyze_satellite_image,
    analyze_sensor_logs,
    analyze_terrain_map,
    analyze_video_frame,
    generate_intel_report,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/intel", tags=["intelligence"])

# In-memory store for demo — bounded to prevent memory leaks
_MAX_STORE = 500
_analysis_store: list[dict] = []
_report_store: list[dict] = []

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


async def _read_upload(file: UploadFile, allowed_types: set[str]) -> bytes:
    """Read and validate an uploaded file."""
    if file.content_type not in allowed_types:
        raise HTTPException(400, f"Unsupported file type: {file.content_type}. Allowed: {allowed_types}")
    data = await file.read()
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(400, f"File too large. Max size: {MAX_FILE_SIZE // (1024*1024)} MB")
    return data


# ── Drone Image Analysis ──────────────────────────────────

@router.post("/analyze/drone-image")
async def api_analyze_drone_image(
    file: UploadFile = File(...),
    context: str = Form(""),
):
    """Upload a drone image for AI-powered military intelligence analysis."""
    image_bytes = await _read_upload(file, ALLOWED_IMAGE_TYPES)
    try:
        result = await asyncio.to_thread(
            analyze_drone_image,
            image_bytes, context=context,
            media_type=file.content_type or "image/jpeg",
        )
    except Exception as e:
        logger.error("Drone image analysis failed: %s", e)
        # Return a simulated analysis when Nova is unavailable
        result = _sim_drone_image_analysis()

    result["id"] = str(uuid.uuid4())[:8]
    result["filename"] = file.filename
    _analysis_store.append(result)
    if len(_analysis_store) > _MAX_STORE:
        _analysis_store[:] = _analysis_store[-_MAX_STORE:]
    return result


# ── Satellite Imagery Analysis ────────────────────────────

@router.post("/analyze/satellite")
async def api_analyze_satellite(
    file: UploadFile = File(...),
    region: str = Form(""),
    prev_context: str = Form(""),
):
    """Upload satellite imagery for strategic intelligence analysis."""
    image_bytes = await _read_upload(file, ALLOWED_IMAGE_TYPES)
    try:
        result = await asyncio.to_thread(
            analyze_satellite_image,
            image_bytes, region=region, prev_context=prev_context,
            media_type=file.content_type or "image/jpeg",
        )
    except Exception as e:
        logger.error("Satellite analysis failed: %s", e)
        result = _sim_satellite_analysis(region)

    result["id"] = str(uuid.uuid4())[:8]
    result["filename"] = file.filename
    _analysis_store.append(result)
    if len(_analysis_store) > _MAX_STORE:
        _analysis_store[:] = _analysis_store[-_MAX_STORE:]
    return result


# ── Video Frame Analysis ──────────────────────────────────

@router.post("/analyze/video-frame")
async def api_analyze_video_frame(
    file: UploadFile = File(...),
    frame_number: int = Form(0),
    total_frames: int = Form(1),
):
    """Upload a video frame for movement / activity analysis."""
    image_bytes = await _read_upload(file, ALLOWED_IMAGE_TYPES)
    try:
        result = await asyncio.to_thread(
            analyze_video_frame,
            image_bytes,
            frame_number=frame_number,
            total_frames=total_frames,
            media_type=file.content_type or "image/jpeg",
        )
    except Exception as e:
        logger.error("Video frame analysis failed: %s", e)
        result = _sim_video_analysis(frame_number, total_frames)

    result["id"] = str(uuid.uuid4())[:8]
    result["filename"] = file.filename
    _analysis_store.append(result)
    if len(_analysis_store) > _MAX_STORE:
        _analysis_store[:] = _analysis_store[-_MAX_STORE:]
    return result


# ── Terrain Map Analysis ──────────────────────────────────

@router.post("/analyze/terrain")
async def api_analyze_terrain(
    file: UploadFile = File(...),
    region: str = Form(""),
):
    """Upload a terrain / topographic map for operational planning analysis."""
    image_bytes = await _read_upload(file, ALLOWED_IMAGE_TYPES)
    try:
        result = await asyncio.to_thread(
            analyze_terrain_map,
            image_bytes, region=region,
            media_type=file.content_type or "image/jpeg",
        )
    except Exception as e:
        logger.error("Terrain analysis failed: %s", e)
        result = _sim_terrain_analysis(region)

    result["id"] = str(uuid.uuid4())[:8]
    result["filename"] = file.filename
    _analysis_store.append(result)
    if len(_analysis_store) > _MAX_STORE:
        _analysis_store[:] = _analysis_store[-_MAX_STORE:]
    return result


# ── Sensor Log Analysis ───────────────────────────────────

class SensorLogRequest(BaseModel):
    log_data: str
    sensor_types: list[str] = []


@router.post("/analyze/sensor-logs")
async def api_analyze_sensor_logs(req: SensorLogRequest):
    """Submit sensor log text for AI anomaly and threat analysis."""
    try:
        result = await asyncio.to_thread(analyze_sensor_logs, req.log_data, req.sensor_types or None)
    except Exception as e:
        logger.error("Sensor log analysis failed: %s", e)
        result = _sim_sensor_analysis()

    result["id"] = str(uuid.uuid4())[:8]
    _analysis_store.append(result)
    if len(_analysis_store) > _MAX_STORE:
        _analysis_store[:] = _analysis_store[-_MAX_STORE:]
    return result


# ── Intelligence Report ───────────────────────────────────

class ReportRequest(BaseModel):
    analysis_ids: list[str] = []
    mission_context: str = ""


@router.post("/report/generate")
async def api_generate_report(req: ReportRequest):
    """Generate a compiled intelligence report from previous analyses."""
    if req.analysis_ids:
        analyses = [a for a in _analysis_store if a.get("id") in req.analysis_ids]
    else:
        analyses = _analysis_store[-10:]  # last 10

    if not analyses:
        raise HTTPException(400, "No analyses found to compile report from")

    try:
        result = await asyncio.to_thread(generate_intel_report, analyses, req.mission_context)
    except Exception as e:
        logger.error("Report generation failed: %s", e)
        result = _sim_intel_report(analyses)

    result["id"] = str(uuid.uuid4())[:8]
    _report_store.append(result)
    if len(_report_store) > _MAX_STORE:
        _report_store[:] = _report_store[-_MAX_STORE:]
    return result


# ── Browse stored analyses / reports ──────────────────────

@router.get("/analyses")
async def list_analyses(limit: int = 50):
    """List recent analysis results."""
    return {"analyses": _analysis_store[-limit:], "total": len(_analysis_store)}


@router.get("/reports")
async def list_reports(limit: int = 20):
    """List generated intelligence reports."""
    return {"reports": _report_store[-limit:], "total": len(_report_store)}


# ══════════════════════════════════════════════════════════
#  Simulation fallbacks (when Nova API is unavailable)
#  Data loaded from backend/fixtures/*.json
# ══════════════════════════════════════════════════════════

_FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _load_fixture(name: str) -> dict:
    with open(_FIXTURES_DIR / name, encoding="utf-8") as f:
        return json.load(f)


def _sim_drone_image_analysis() -> dict:
    data = _load_fixture("sim_drone_image.json")
    data["timestamp"] = datetime.now(timezone.utc).isoformat()
    return data


def _sim_satellite_analysis(region: str = "") -> dict:
    data = _load_fixture("sim_satellite.json")
    data["terrain_analysis"] = (
        f"Region {region or 'unspecified'}: Flat to gently rolling terrain (< 5% slope) "
        "suitable for armored maneuver. Limited natural concealment — sparse vegetation. "
        "Soil appears firm (supports heavy vehicles off-road). Seasonal dry riverbed (wadi) "
        "1.5km south could canalize ground movement."
    )
    data["timestamp"] = datetime.now(timezone.utc).isoformat()
    return data


def _sim_video_analysis(frame_num: int = 0, total: int = 1) -> dict:
    data = _load_fixture("sim_video.json")
    data["frame_number"] = frame_num
    data["summary"] = data.pop("summary_template").format(frame_num=frame_num, total=total)
    data["timestamp"] = datetime.now(timezone.utc).isoformat()
    return data


def _sim_terrain_analysis(region: str = "") -> dict:
    data = _load_fixture("sim_terrain.json")
    data["elevation_assessment"] = data.pop("elevation_assessment_template").format(
        region=region or "unspecified",
    )
    data["timestamp"] = datetime.now(timezone.utc).isoformat()
    return data


def _sim_sensor_analysis() -> dict:
    data = _load_fixture("sim_sensor.json")
    data["timestamp"] = datetime.now(timezone.utc).isoformat()
    return data


def _sim_intel_report(analyses: list[dict]) -> dict:
    types = [a.get("analysis_type", "unknown") for a in analyses]
    data = _load_fixture("sim_intel_report.json")
    data["report_id"] = f"INTSUM-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M')}"
    data["title"] = (
        f"Intelligence Summary — Multi-Source Assessment "
        f"({len(analyses)} sources: {', '.join(set(types))})"
    )
    data["executive_summary"] = data.pop("executive_summary_template").format(
        source_count=len(analyses),
    )
    data["source_count"] = len(analyses)
    data["timestamp"] = datetime.now(timezone.utc).isoformat()
    return data
