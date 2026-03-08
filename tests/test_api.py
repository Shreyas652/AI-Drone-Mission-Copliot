"""Tests for FastAPI endpoints (backend not requiring AWS)."""

import pytest
from httpx import AsyncClient, ASGITransport
from backend.app import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_root():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "operational"


@pytest.mark.anyio
async def test_health():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


@pytest.mark.anyio
async def test_drone_status():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/drones/status")
    assert resp.status_code == 200
    assert "drones" in resp.json()


@pytest.mark.anyio
async def test_quick_risk():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/risk/quick", json={
            "lat": 33.5, "lon": -112.0, "altitude": 300,
            "speed": 50, "battery": 80, "drone_id": "UAV-TEST"
        })
    assert resp.status_code == 200
    data = resp.json()
    assert "risk" in data
    assert "risk_score" in data["risk"]


@pytest.mark.anyio
async def test_create_and_list_mission():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/missions/create", json={
            "name": "Test Recon",
            "drone_id": "UAV-TEST",
            "origin": {"lat": 33.45, "lon": -112.07},
            "destination": {"lat": 33.55, "lon": -111.95},
        })
    assert resp.status_code == 200
    mission_id = resp.json()["mission"]["mission_id"]

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/missions/list")
    assert resp.status_code == 200
    ids = [m["mission_id"] for m in resp.json()["missions"]]
    assert mission_id in ids
