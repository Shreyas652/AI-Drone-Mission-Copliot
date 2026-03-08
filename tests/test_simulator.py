"""Tests for the drone simulator."""

from backend.simulator.drone_simulator import (
    DroneSimulator,
    simulate_weather,
    simulate_terrain,
    simulate_radar_zones,
)


def test_simulator_creates_drones():
    sim = DroneSimulator(num_drones=5)
    assert len(sim.drones) == 5


def test_simulator_tick_returns_telemetry():
    sim = DroneSimulator(num_drones=2)
    batch = sim.tick()
    assert len(batch) == 2
    for record in batch:
        assert "drone_id" in record
        assert "lat" in record
        assert "lon" in record
        assert "altitude" in record
        assert "battery" in record


def test_battery_drains():
    sim = DroneSimulator(num_drones=1)
    drone = list(sim.drones.values())[0]
    initial_battery = drone.battery
    sim.tick()
    assert drone.battery < initial_battery


def test_simulate_weather():
    weather = simulate_weather(33.5, -112.0)
    assert "condition" in weather
    assert "wind_speed_kmh" in weather
    assert "visibility_km" in weather


def test_simulate_terrain():
    terrain = simulate_terrain(33.5, -112.0)
    assert "terrain_type" in terrain
    assert "elevation_m" in terrain
    assert "obstacle_density" in terrain


def test_simulate_radar_zones():
    zones = simulate_radar_zones(33.5, -112.0, count=4)
    assert len(zones) == 4
    for zone in zones:
        assert "zone_id" in zone
        assert "radius_km" in zone
        assert "threat_level" in zone
