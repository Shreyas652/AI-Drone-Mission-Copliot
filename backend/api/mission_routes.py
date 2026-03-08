"""Mission planning and management API routes.

All Nova AI calls are wrapped with graceful fallbacks.
"""

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.ai_models.nova_reasoning import (
    analyze_mission_risk,
    recommend_route,
    simulate_scenarios,
)
from backend.pipelines.feature_engineering import extract_features
from backend.simulator.drone_simulator import (
    simulate_radar_zones,
    simulate_terrain,
    simulate_weather,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/missions", tags=["missions"])

# In-memory mission store — bounded to prevent memory leaks
_MAX_MISSIONS = 200
_missions: dict[str, dict] = {}


class MissionCreate(BaseModel):
    name: str
    drone_id: str
    origin: dict
    destination: dict
    altitude: float = 300
    priority: str = "normal"


class RouteRequest(BaseModel):
    origin: dict
    destination: dict
    altitude: float = 300


class ScenarioRequest(BaseModel):
    mission_id: Optional[str] = None
    context: Optional[dict] = None
    num_scenarios: int = 3


@router.post("/create")
async def create_mission(req: MissionCreate):
    """Create a new drone mission."""
    mission_id = f"MSN-{uuid.uuid4().hex[:8].upper()}"
    mission = {
        "mission_id": mission_id,
        "name": req.name,
        "drone_id": req.drone_id,
        "origin": req.origin,
        "destination": req.destination,
        "altitude": req.altitude,
        "priority": req.priority,
        "status": "planned",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _missions[mission_id] = mission
    # Evict oldest missions to prevent unbounded memory growth
    if len(_missions) > _MAX_MISSIONS:
        oldest_key = next(iter(_missions))
        del _missions[oldest_key]
    return {"status": "created", "mission": mission}


@router.get("/list")
async def list_missions():
    """List all missions."""
    return {"missions": list(_missions.values())}


@router.get("/{mission_id}")
async def get_mission(mission_id: str):
    """Get mission details."""
    mission = _missions.get(mission_id)
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")
    return mission


@router.post("/{mission_id}/analyze")
async def analyze_mission(mission_id: str):
    """Run AI risk analysis on a mission using Amazon Nova."""
    mission = _missions.get(mission_id)
    if not mission:
        raise HTTPException(status_code=404, detail="Mission not found")

    origin = mission["origin"]
    weather = simulate_weather(origin["lat"], origin["lon"])
    terrain = simulate_terrain(origin["lat"], origin["lon"])
    radar_zones = simulate_radar_zones(origin["lat"], origin["lon"])

    # Build feature vector
    telemetry = {
        "drone_id": mission["drone_id"],
        "lat": origin["lat"],
        "lon": origin["lon"],
        "altitude": mission["altitude"],
        "speed": 50,
        "battery": 85,
    }
    features = extract_features(telemetry, weather, terrain, radar_zones)

    # Call Nova reasoning (has internal fallback)
    # Wrapped in to_thread to avoid blocking the async event loop
    try:
        ai_analysis = await asyncio.to_thread(analyze_mission_risk, features)
    except Exception as e:
        logger.error("Mission analysis failed: %s", e)
        ai_analysis = {
            "risk_score": 50,
            "risk_level": "medium",
            "threat_factors": ["AI analysis unavailable — manual threat assessment required"],
            "recommendations": ["Conduct manual mission risk assessment before launch"],
            "commanders_recommendation": "HOLD",
            "reasoning": "Nova AI unavailable. Request manual intelligence assessment.",
            "source": "error_fallback",
        }

    result = {
        "mission_id": mission_id,
        "features": features,
        "weather": weather,
        "terrain": terrain,
        "radar_zones": radar_zones,
        "ai_risk_analysis": ai_analysis,
    }
    mission["last_analysis"] = result
    return result


@router.post("/route/recommend")
async def get_route_recommendation(req: RouteRequest):
    """Get AI-recommended route using Amazon Nova."""
    weather = simulate_weather(req.origin["lat"], req.origin["lon"])
    terrain = simulate_terrain(req.origin["lat"], req.origin["lon"])
    radar_zones = simulate_radar_zones(req.origin["lat"], req.origin["lon"])

    try:
        recommendation = await asyncio.to_thread(recommend_route, req.origin, req.destination, weather, terrain, radar_zones)
    except Exception as e:
        logger.error("Route recommendation failed: %s", e)
        recommendation = {
            "route_summary": "AI route planning unavailable. Use direct route with manual threat avoidance.",
            "recommended_waypoints": [],
            "estimated_risk_reduction": 0,
            "fuel_impact": "unknown",
            "contingency": "Plan manual route using available terrain and threat data",
            "source": "error_fallback",
        }

    return {
        "origin": req.origin,
        "destination": req.destination,
        "weather": weather,
        "terrain": terrain,
        "radar_zones": radar_zones,
        "recommendation": recommendation,
    }


@router.post("/scenarios/simulate")
async def run_scenario_simulation(req: ScenarioRequest):
    """Run AI mission scenario simulation using Amazon Nova."""
    context = req.context or {}
    if req.mission_id:
        mission = _missions.get(req.mission_id)
        if not mission:
            raise HTTPException(status_code=404, detail="Mission not found")
        context.update(mission)

    if not context:
        raise HTTPException(status_code=400, detail="Provide mission_id or context")

    # Enrich with simulated environment
    lat = context.get("origin", {}).get("lat", 33.5)
    lon = context.get("origin", {}).get("lon", -112.0)
    context["weather"] = simulate_weather(lat, lon)
    context["terrain"] = simulate_terrain(lat, lon)
    context["radar_zones"] = simulate_radar_zones(lat, lon)

    try:
        scenarios = await asyncio.to_thread(simulate_scenarios, context, req.num_scenarios)
    except Exception as e:
        logger.error("Scenario simulation failed: %s", e)
        scenarios = {
            "scenarios": [],
            "recommended_scenario": "unknown",
            "reasoning": "AI scenario simulation unavailable. Conduct manual mission rehearsal.",
            "source": "error_fallback",
        }

    return {"mission_context": context, "simulation": scenarios}
