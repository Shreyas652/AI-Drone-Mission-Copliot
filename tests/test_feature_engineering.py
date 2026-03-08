"""Tests for the feature engineering pipeline."""

from backend.pipelines.feature_engineering import (
    extract_features,
    haversine_km,
    compute_radar_proximity,
    compute_communication_strength,
)


def test_haversine_known_distance():
    # Phoenix to Scottsdale ~roughly 15 km
    dist = haversine_km(33.45, -112.07, 33.50, -111.93)
    assert 5 < dist < 25


def test_radar_proximity_inside():
    zones = [{"lat": 33.5, "lon": -112.0, "radius_km": 10, "zone_id": "Z1", "threat_level": "high", "type": "radar"}]
    result = compute_radar_proximity(33.5, -112.0, zones)
    assert result["in_danger"] is True


def test_radar_proximity_outside():
    zones = [{"lat": 34.0, "lon": -113.0, "radius_km": 1, "zone_id": "Z1", "threat_level": "low", "type": "radar"}]
    result = compute_radar_proximity(33.5, -112.0, zones)
    assert result["in_danger"] is False


def test_comm_strength_close():
    result = compute_communication_strength(33.45, -112.07)
    assert result["signal_strength"] > 0.8
    assert result["comm_status"] == "strong"


def test_comm_strength_far():
    result = compute_communication_strength(34.0, -113.0)
    assert result["signal_strength"] < 0.5


def test_extract_features_structure():
    telemetry = {"drone_id": "UAV-TEST", "lat": 33.5, "lon": -112.0, "altitude": 300, "speed": 50, "battery": 80}
    weather = {"wind_speed_kmh": 15, "visibility_km": 8, "precipitation": "none", "condition": "clear"}
    terrain = {"terrain_type": "flat", "elevation_m": 50, "obstacle_density": 0.1}
    radar = [{"lat": 33.52, "lon": -111.98, "radius_km": 3, "zone_id": "R1", "threat_level": "medium", "type": "radar"}]

    features = extract_features(telemetry, weather, terrain, radar)
    assert features["drone_id"] == "UAV-TEST"
    assert "wind_speed_kmh" in features
    assert "terrain_type" in features
    assert "closest_radar_km" in features
    assert "signal_strength" in features
