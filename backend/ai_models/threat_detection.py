"""Threat detection engine.

Combines rule-based risk scoring with Nova AI reasoning to produce
composite mission risk assessments.
"""

import math
from typing import Any

from backend.config import config


def compute_weather_risk(weather: dict) -> float:
    """Score weather risk from 0 to 1."""
    risk = 0.0
    wind = weather.get("wind_speed_kmh", 0)
    vis = weather.get("visibility_km", 10)
    precip = weather.get("precipitation", "none")

    # Wind risk
    if wind > config.risk.wind_threshold:
        risk += 0.3
    elif wind > config.risk.wind_threshold * 0.6:
        risk += 0.15

    # Visibility risk
    if vis < 2:
        risk += 0.3
    elif vis < 5:
        risk += 0.15

    # Precipitation risk
    precip_scores = {"none": 0, "light_rain": 0.1, "heavy_rain": 0.25}
    risk += precip_scores.get(precip, 0.15)

    return min(1.0, risk)


def compute_terrain_risk(terrain: dict) -> float:
    """Score terrain risk from 0 to 1."""
    risk = 0.0
    terrain_type = terrain.get("terrain_type", "flat")
    obstacle = terrain.get("obstacle_density", 0)

    terrain_scores = {
        "flat": 0.0, "desert": 0.05, "water": 0.1,
        "hilly": 0.15, "forest": 0.2, "urban": 0.25, "mountainous": 0.3,
    }
    risk += terrain_scores.get(terrain_type, 0.1)
    risk += obstacle * 0.3
    return min(1.0, risk)


def compute_battery_risk(battery: float) -> float:
    """Score battery risk from 0 to 1."""
    if battery <= config.risk.battery_critical:
        return 1.0
    elif battery <= config.risk.battery_warning:
        return 0.5
    elif battery <= 60:
        return 0.2
    return 0.0


def compute_radar_risk(features: dict) -> float:
    """Score radar/threat zone risk from 0 to 1."""
    if features.get("in_radar_zone"):
        return 0.9
    closest = features.get("closest_radar_km", 100)
    if closest < 2:
        return 0.6
    elif closest < config.risk.radar_danger_radius:
        return 0.3
    return 0.0


def compute_comm_risk(features: dict) -> float:
    """Score communication link risk from 0 to 1."""
    status = features.get("comm_status", "strong")
    return {"strong": 0.0, "weak": 0.4, "critical": 0.8}.get(status, 0.2)


def compute_composite_risk(features: dict) -> dict:
    """Compute weighted composite risk score and breakdown.

    Returns a dict with overall risk_score (0-100), risk_level,
    and per-factor breakdown.
    """
    weather_r = compute_weather_risk(features)
    terrain_r = compute_terrain_risk(features)
    battery_r = compute_battery_risk(features.get("battery", 100))
    radar_r = compute_radar_risk(features)
    comm_r = compute_comm_risk(features)

    # Weighted average
    weights = {
        "weather": 0.2,
        "terrain": 0.15,
        "battery": 0.2,
        "radar": 0.3,
        "communication": 0.15,
    }
    composite = (
        weather_r * weights["weather"]
        + terrain_r * weights["terrain"]
        + battery_r * weights["battery"]
        + radar_r * weights["radar"]
        + comm_r * weights["communication"]
    )
    score = round(composite * 100)

    if score >= 75:
        level = "critical"
    elif score >= 50:
        level = "high"
    elif score >= 25:
        level = "medium"
    else:
        level = "low"

    # Identify top threat factors
    factors = []
    factor_map = [
        (weather_r, "Adverse weather conditions"),
        (terrain_r, "Difficult terrain / obstacles"),
        (battery_r, "Low battery level"),
        (radar_r, "Proximity to radar / threat zones"),
        (comm_r, "Weak communication link"),
    ]
    for val, label in sorted(factor_map, key=lambda x: x[0], reverse=True):
        if val > 0.1:
            factors.append(f"{label} (risk: {val:.0%})")

    return {
        "risk_score": score,
        "risk_level": level,
        "mission_success_probability": max(0, 100 - score),
        "breakdown": {
            "weather": round(weather_r * 100),
            "terrain": round(terrain_r * 100),
            "battery": round(battery_r * 100),
            "radar": round(radar_r * 100),
            "communication": round(comm_r * 100),
        },
        "threat_factors": factors,
    }
