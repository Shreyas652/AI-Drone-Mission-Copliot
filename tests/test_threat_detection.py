"""Tests for the threat detection / risk scoring engine."""

from backend.ai_models.threat_detection import (
    compute_composite_risk,
    compute_weather_risk,
    compute_terrain_risk,
    compute_battery_risk,
    compute_radar_risk,
    compute_comm_risk,
)


def test_low_risk_scenario():
    features = {
        "wind_speed_kmh": 5,
        "visibility_km": 10,
        "precipitation": "none",
        "terrain_type": "flat",
        "obstacle_density": 0.1,
        "battery": 90,
        "in_radar_zone": False,
        "closest_radar_km": 20,
        "comm_status": "strong",
    }
    result = compute_composite_risk(features)
    assert result["risk_level"] in ("low", "medium")
    assert result["risk_score"] < 50


def test_high_risk_scenario():
    features = {
        "wind_speed_kmh": 50,
        "visibility_km": 1,
        "precipitation": "heavy_rain",
        "terrain_type": "mountainous",
        "obstacle_density": 0.8,
        "battery": 15,
        "in_radar_zone": True,
        "closest_radar_km": 0.5,
        "comm_status": "critical",
    }
    result = compute_composite_risk(features)
    assert result["risk_level"] in ("high", "critical")
    assert result["risk_score"] >= 50


def test_battery_risk_critical():
    assert compute_battery_risk(10) == 1.0


def test_battery_risk_healthy():
    assert compute_battery_risk(90) == 0.0


def test_weather_risk_stormy():
    weather = {"wind_speed_kmh": 50, "visibility_km": 1.5, "precipitation": "heavy_rain"}
    risk = compute_weather_risk(weather)
    assert risk > 0.5


def test_composite_risk_structure():
    features = {
        "wind_speed_kmh": 15,
        "visibility_km": 6,
        "precipitation": "none",
        "terrain_type": "hilly",
        "obstacle_density": 0.3,
        "battery": 55,
        "in_radar_zone": False,
        "closest_radar_km": 8,
        "comm_status": "weak",
    }
    result = compute_composite_risk(features)
    assert "risk_score" in result
    assert "risk_level" in result
    assert "breakdown" in result
    assert "threat_factors" in result
    assert 0 <= result["risk_score"] <= 100
