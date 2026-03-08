"""Risk analysis API routes.

Provides standalone risk computation endpoints that combine
rule-based threat detection with Nova AI reasoning.
All endpoints have graceful fallbacks when Nova is unavailable.
"""

import asyncio
import logging

from fastapi import APIRouter
from pydantic import BaseModel

from backend.ai_models.nova_reasoning import analyze_mission_risk
from backend.ai_models.threat_detection import compute_composite_risk
from backend.data.global_threats import compute_threat_at_point, get_threats_in_bounds
from backend.pipelines.feature_engineering import extract_features
from backend.simulator.drone_simulator import (
    simulate_radar_zones,
    simulate_terrain,
    simulate_weather,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/risk", tags=["risk"])


class RiskRequest(BaseModel):
    lat: float
    lon: float
    altitude: float = 300
    speed: float = 50
    battery: float = 85
    drone_id: str = "UAV-TEST"


@router.post("/quick")
async def quick_risk_assessment(req: RiskRequest):
    """Fast rule-based risk assessment (no AI call)."""
    weather = simulate_weather(req.lat, req.lon)
    terrain = simulate_terrain(req.lat, req.lon)
    radar_zones = simulate_radar_zones(req.lat, req.lon)

    # Enrich with real threat data
    real_threats = compute_threat_at_point(req.lat, req.lon, req.altitude)
    nearby_systems = get_threats_in_bounds(
        req.lat - 2, req.lat + 2, req.lon - 2, req.lon + 2
    )

    telemetry = {
        "drone_id": req.drone_id,
        "lat": req.lat,
        "lon": req.lon,
        "altitude": req.altitude,
        "speed": req.speed,
        "battery": req.battery,
    }
    features = extract_features(telemetry, weather, terrain, radar_zones)
    risk = compute_composite_risk(features)

    return {
        "assessment_type": "rule_based",
        "features": features,
        "risk": risk,
        "weather": weather,
        "terrain": terrain,
        "radar_zones": radar_zones,
        "real_threat_assessment": real_threats,
        "nearby_defense_systems": nearby_systems[:10],
    }


@router.post("/ai")
async def ai_risk_assessment(req: RiskRequest):
    """Full AI-powered risk assessment using Amazon Nova.

    Falls back to rule-based assessment if Nova is unavailable.
    The AI risk analysis function itself handles fallback internally.
    """
    weather = simulate_weather(req.lat, req.lon)
    terrain = simulate_terrain(req.lat, req.lon)
    radar_zones = simulate_radar_zones(req.lat, req.lon)

    # Enrich with real threat data
    real_threats = compute_threat_at_point(req.lat, req.lon, req.altitude)
    nearby_systems = get_threats_in_bounds(
        req.lat - 2, req.lat + 2, req.lon - 2, req.lon + 2
    )

    telemetry = {
        "drone_id": req.drone_id,
        "lat": req.lat,
        "lon": req.lon,
        "altitude": req.altitude,
        "speed": req.speed,
        "battery": req.battery,
    }
    features = extract_features(telemetry, weather, terrain, radar_zones)

    # Rule-based assessment (always succeeds)
    rule_risk = compute_composite_risk(features)

    # AI-powered assessment via Nova (has internal fallback)
    # Wrapped in to_thread to avoid blocking the async event loop
    try:
        ai_risk = await asyncio.to_thread(analyze_mission_risk, features)
    except Exception as e:
        logger.error("AI risk analysis failed unexpectedly: %s", e)
        ai_risk = {
            "risk_score": rule_risk.get("risk_score", 50),
            "risk_level": rule_risk.get("risk_level", "medium"),
            "threat_factors": ["AI analysis unavailable — using rule-based assessment"],
            "compound_threats": [],
            "recommendations": rule_risk.get("factors", {}).keys(),
            "mission_success_probability": max(5, 100 - rule_risk.get("risk_score", 50)),
            "commanders_recommendation": "HOLD",
            "reasoning": "Nova AI unavailable. Showing rule-based risk assessment only.",
            "source": "error_fallback",
        }

    return {
        "assessment_type": "hybrid",
        "features": features,
        "rule_based_risk": rule_risk,
        "ai_risk_analysis": ai_risk,
        "weather": weather,
        "terrain": terrain,
        "radar_zones": radar_zones,
        "real_threat_assessment": real_threats,
        "nearby_defense_systems": nearby_systems[:10],
    }
