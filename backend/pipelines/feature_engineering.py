"""Telemetry processing and feature engineering.

Extracts derived features from raw telemetry that feed into risk models.
"""

import math
from typing import Optional


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance between two points in km."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def compute_radar_proximity(drone_lat: float, drone_lon: float, radar_zones: list[dict]) -> dict:
    """Compute closest radar zone and whether drone is inside any."""
    min_dist = float("inf")
    closest_zone = None
    inside_zones = []

    for zone in radar_zones:
        dist = haversine_km(drone_lat, drone_lon, zone["lat"], zone["lon"])
        if dist < min_dist:
            min_dist = dist
            closest_zone = zone
        if dist <= zone["radius_km"]:
            inside_zones.append(zone)

    return {
        "closest_radar_km": round(min_dist, 2),
        "closest_zone": closest_zone,
        "inside_zones": inside_zones,
        "in_danger": len(inside_zones) > 0,
    }


def compute_communication_strength(drone_lat: float, drone_lon: float,
                                    base_lat: float = 33.45, base_lon: float = -112.07,
                                    max_range_km: float = 50.0) -> dict:
    """Estimate communication link quality based on distance to base."""
    dist = haversine_km(drone_lat, drone_lon, base_lat, base_lon)
    signal = max(0.0, 1.0 - (dist / max_range_km))
    return {
        "distance_to_base_km": round(dist, 2),
        "signal_strength": round(signal, 3),
        "comm_status": "strong" if signal > 0.6 else "weak" if signal > 0.3 else "critical",
    }


def extract_features(telemetry: dict, weather: dict, terrain: dict,
                     radar_zones: list[dict]) -> dict:
    """Extract all features for risk analysis from raw data sources."""
    radar_prox = compute_radar_proximity(telemetry["lat"], telemetry["lon"], radar_zones)
    comm = compute_communication_strength(telemetry["lat"], telemetry["lon"])

    return {
        "drone_id": telemetry["drone_id"],
        "lat": telemetry["lat"],
        "lon": telemetry["lon"],
        "altitude": telemetry["altitude"],
        "speed": telemetry["speed"],
        "battery": telemetry["battery"],
        # Weather features
        "wind_speed_kmh": weather.get("wind_speed_kmh", 0),
        "visibility_km": weather.get("visibility_km", 10),
        "precipitation": weather.get("precipitation", "none"),
        "weather_condition": weather.get("condition", "clear"),
        # Terrain features
        "terrain_type": terrain.get("terrain_type", "flat"),
        "elevation_m": terrain.get("elevation_m", 0),
        "obstacle_density": terrain.get("obstacle_density", 0),
        # Radar / threat features
        "closest_radar_km": radar_prox["closest_radar_km"],
        "in_radar_zone": radar_prox["in_danger"],
        "radar_zones_inside": len(radar_prox["inside_zones"]),
        # Communication features
        "distance_to_base_km": comm["distance_to_base_km"],
        "signal_strength": comm["signal_strength"],
        "comm_status": comm["comm_status"],
    }
