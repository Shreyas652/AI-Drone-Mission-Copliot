"""Drone telemetry simulator for hackathon demo.

Generates realistic UAV telemetry data including GPS coordinates,
altitude, speed, battery, and simulated sensor readings.
"""

import asyncio
import math
import random
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

from backend.config import config


@dataclass
class DroneState:
    drone_id: str = field(default_factory=lambda: f"UAV-{uuid.uuid4().hex[:6].upper()}")
    lat: float = 33.5
    lon: float = -112.0
    altitude: float = 300.0
    speed: float = 50.0
    heading: float = 0.0  # degrees
    battery: float = 100.0
    status: str = "active"
    mission_id: Optional[str] = None
    timestamp: float = field(default_factory=time.time)


class DroneSimulator:
    """Simulates one or more drones producing telemetry streams."""

    def __init__(self, num_drones: int = 3):
        cfg = config.simulator
        self.drones: dict[str, DroneState] = {}
        for _ in range(num_drones):
            drone = DroneState(
                lat=random.uniform(*cfg.lat_range),
                lon=random.uniform(*cfg.lon_range),
                altitude=random.uniform(*cfg.altitude_range),
                speed=random.uniform(*cfg.speed_range),
                heading=random.uniform(0, 360),
                battery=random.uniform(70, 100),
            )
            self.drones[drone.drone_id] = drone

    def _update_drone(self, drone: DroneState) -> dict:
        """Advance drone state by one tick and return telemetry packet."""
        cfg = config.simulator

        # Move drone along its heading with slight random deviation
        drone.heading += random.uniform(-15, 15)
        drone.heading %= 360
        rad = math.radians(drone.heading)
        # Roughly convert speed (km/h) to lat/lon delta per tick
        delta = (drone.speed / 3600) * cfg.update_interval * 0.009
        drone.lat += delta * math.cos(rad)
        drone.lon += delta * math.sin(rad)

        # Keep within bounds
        drone.lat = max(cfg.lat_range[0], min(cfg.lat_range[1], drone.lat))
        drone.lon = max(cfg.lon_range[0], min(cfg.lon_range[1], drone.lon))

        # Altitude wobble
        drone.altitude += random.uniform(-10, 10)
        drone.altitude = max(cfg.altitude_range[0], min(cfg.altitude_range[1], drone.altitude))

        # Speed variation
        drone.speed += random.uniform(-5, 5)
        drone.speed = max(cfg.speed_range[0], min(cfg.speed_range[1], drone.speed))

        # Battery drain
        drone.battery -= cfg.battery_drain_rate + random.uniform(0, 0.2)
        drone.battery = max(0, drone.battery)
        if drone.battery <= 0:
            drone.status = "battery_critical"

        drone.timestamp = time.time()

        return self._to_telemetry(drone)

    @staticmethod
    def _to_telemetry(drone: DroneState) -> dict:
        return {
            "drone_id": drone.drone_id,
            "lat": round(drone.lat, 6),
            "lon": round(drone.lon, 6),
            "altitude": round(drone.altitude, 1),
            "speed": round(drone.speed, 1),
            "heading": round(drone.heading, 1),
            "battery": round(drone.battery, 1),
            "status": drone.status,
            "mission_id": drone.mission_id,
            "timestamp": drone.timestamp,
        }

    def tick(self) -> list[dict]:
        """Advance all drones by one step and return telemetry list."""
        return [self._update_drone(d) for d in self.drones.values()]

    def get_all_telemetry(self) -> list[dict]:
        """Return current telemetry without advancing state."""
        return [self._to_telemetry(d) for d in self.drones.values()]

    async def stream(self):
        """Async generator yielding telemetry packets at configured interval."""
        while True:
            yield self.tick()
            await asyncio.sleep(config.simulator.update_interval)


# --- Weather simulation ---

WEATHER_CONDITIONS = [
    {"condition": "clear", "wind_speed": 5, "visibility": 10, "precipitation": "none"},
    {"condition": "partly_cloudy", "wind_speed": 12, "visibility": 8, "precipitation": "none"},
    {"condition": "overcast", "wind_speed": 20, "visibility": 5, "precipitation": "light_rain"},
    {"condition": "stormy", "wind_speed": 45, "visibility": 2, "precipitation": "heavy_rain"},
    {"condition": "foggy", "wind_speed": 8, "visibility": 1, "precipitation": "none"},
]


def simulate_weather(lat: float, lon: float) -> dict:
    """Return simulated weather for a given coordinate."""
    base = random.choice(WEATHER_CONDITIONS)
    return {
        "lat": round(lat, 4),
        "lon": round(lon, 4),
        "condition": base["condition"],
        "wind_speed_kmh": base["wind_speed"] + random.uniform(-5, 5),
        "wind_direction": random.randint(0, 359),
        "visibility_km": max(0.5, base["visibility"] + random.uniform(-1, 1)),
        "precipitation": base["precipitation"],
        "temperature_c": random.uniform(-5, 40),
    }


# --- Terrain simulation ---

TERRAIN_TYPES = ["flat", "hilly", "mountainous", "urban", "forest", "desert", "water"]


def simulate_terrain(lat: float, lon: float) -> dict:
    """Return simulated terrain data for a coordinate."""
    terrain = random.choice(TERRAIN_TYPES)
    elevation = {
        "flat": random.uniform(0, 100),
        "hilly": random.uniform(100, 500),
        "mountainous": random.uniform(500, 3000),
        "urban": random.uniform(0, 200),
        "forest": random.uniform(50, 400),
        "desert": random.uniform(0, 300),
        "water": 0,
    }
    return {
        "lat": round(lat, 4),
        "lon": round(lon, 4),
        "terrain_type": terrain,
        "elevation_m": round(elevation[terrain], 1),
        "obstacle_density": round(random.uniform(0, 1), 2),
    }


# --- Radar / threat zone simulation ---

def simulate_radar_zones(center_lat: float, center_lon: float, count: int = 3) -> list[dict]:
    """Generate simulated radar/threat zones near a center point."""
    zones = []
    for i in range(count):
        zones.append({
            "zone_id": f"RADAR-{i+1:02d}",
            "lat": round(center_lat + random.uniform(-0.1, 0.1), 6),
            "lon": round(center_lon + random.uniform(-0.1, 0.1), 6),
            "radius_km": round(random.uniform(1, 8), 1),
            "threat_level": random.choice(["low", "medium", "high"]),
            "type": random.choice(["SAM", "radar", "EW_jammer"]),
        })
    return zones
