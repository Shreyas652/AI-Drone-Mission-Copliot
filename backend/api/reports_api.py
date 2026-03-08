"""PDF Report API router.

Generates downloadable PDF mission briefings combining data from
drones, risk analysis, weather, agent decisions, and multi-agent briefs.

All data is gathered by calling internal functions directly (no HTTP
loopback) to avoid deadlocking the single-threaded async event loop.
"""

import asyncio
import logging
from dataclasses import asdict

import httpx
from fastapi import APIRouter
from fastapi.responses import Response

from backend.ai_models.threat_detection import compute_composite_risk
from backend.pipelines.feature_engineering import extract_features
from backend.reports.pdf_generator import generate_mission_report
from backend.simulator.drone_simulator import (
    simulate_radar_zones,
    simulate_terrain,
    simulate_weather,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/reports", tags=["reports"])

_simulator = None
_ooda_agent = None
_multi_agent_system = None


def init_reports(simulator, ooda_agent, multi_agent_system):
    global _simulator, _ooda_agent, _multi_agent_system
    _simulator = simulator
    _ooda_agent = ooda_agent
    _multi_agent_system = multi_agent_system


@router.get("/mission-pdf")
async def download_mission_pdf():
    """Generate and return a PDF mission report with current platform data."""
    try:
        drones_list = []
        risk_data = None
        weather_data = None
        agent_decisions = {}
        multi_briefs = {}

        # Drone data from simulator — convert dataclass objects to dicts
        if _simulator:
            drones_list = [
                asdict(d) if hasattr(d, "__dataclass_fields__") else d
                for d in _simulator.drones.values()
            ]

        # Risk + weather for the first drone — call internal functions directly
        if drones_list:
            d = drones_list[0]
            try:
                weather_sim = simulate_weather(d["lat"], d["lon"])
                terrain_sim = simulate_terrain(d["lat"], d["lon"])
                radar_sim = simulate_radar_zones(d["lat"], d["lon"])
                telemetry = {
                    "drone_id": d.get("drone_id", "UAV-RPT"),
                    "lat": d["lat"],
                    "lon": d["lon"],
                    "altitude": d.get("altitude", 300),
                    "speed": d.get("speed", 50),
                    "battery": d.get("battery", 85),
                }
                features = extract_features(telemetry, weather_sim, terrain_sim, radar_sim)
                risk_data = {
                    "risk": compute_composite_risk(features),
                    "weather": weather_sim,
                    "terrain": terrain_sim,
                    "radar_zones": radar_sim,
                }
            except Exception as e:
                logger.warning("Risk computation for PDF failed: %s", e)

            # Real weather from Open-Meteo (external call is fine)
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    r = await client.get(
                        "https://api.open-meteo.com/v1/forecast",
                        params={
                            "latitude": d["lat"],
                            "longitude": d["lon"],
                            "current": "temperature_2m,wind_speed_10m,wind_gusts_10m,cloud_cover,precipitation,weather_code",
                            "forecast_days": 1,
                            "timezone": "auto",
                        },
                    )
                    if r.status_code == 200:
                        cur = r.json().get("current", {})
                        weather_data = {
                            "temperature_c": cur.get("temperature_2m"),
                            "wind_speed_kmh": cur.get("wind_speed_10m"),
                            "wind_gusts_kmh": cur.get("wind_gusts_10m"),
                            "cloud_cover_pct": cur.get("cloud_cover"),
                            "precipitation_mm": cur.get("precipitation"),
                            "weather_code": cur.get("weather_code"),
                        }
            except Exception as e:
                logger.warning("Weather fetch for PDF failed: %s", e)

        # OODA agent decisions
        if _ooda_agent:
            status = _ooda_agent.get_status()
            agent_decisions = status.get("latest_decisions", {})

        # Multi-agent briefs
        if _multi_agent_system:
            multi_briefs = _multi_agent_system.get_briefs()

        mission = {
            "name": "CURRENT OPERATIONAL PICTURE",
            "mission_id": "AUTO-GENERATED",
            "priority": "high",
            "status": "active",
            "altitude": drones_list[0].get("altitude", 300) if drones_list else 300,
        }

        pdf_bytes = await asyncio.to_thread(
            generate_mission_report,
            mission=mission,
            drones=drones_list,
            risk=risk_data,
            weather=weather_data,
            agent_decisions=agent_decisions,
            multi_agent_briefs=multi_briefs,
        )

        # Upload to S3 for archival (non-blocking, best-effort)
        s3_uri = None
        s3_url = None
        try:
            from backend.aws import s3_client
            s3_uri = s3_client.upload_mission_report(pdf_bytes, mission.get("mission_id", "auto"))
            if s3_uri:
                s3_key = s3_uri.replace(f"s3://{s3_client.config.aws.s3_bucket}/", "")
                s3_url = s3_client.get_presigned_url(s3_key)
                logger.info("Mission report archived to S3: %s", s3_uri)
        except Exception as e:
            logger.debug("S3 upload skipped: %s", e)

        headers = {"Content-Disposition": "attachment; filename=mission-report.pdf"}
        if s3_uri:
            headers["X-S3-URI"] = s3_uri
        if s3_url:
            headers["X-S3-Download-URL"] = s3_url

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers=headers,
        )
    except Exception:
        logger.exception("PDF generation failed")
        raise
