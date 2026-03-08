"""FastAPI application entry point.

Initializes the drone simulator, telemetry pipeline, and all API routers.
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.agents.multi_agent import MultiAgentSystem
from backend.agents.ooda_agent import OODAAgent
from backend.ai_models import vector_store
from backend.api import agent as agent_api
from backend.api import aws_services, command_center, drone_data, intelligence, live_video_feed, mcp_api, mission_routes, multi_agent_api, rag, reports_api, risk_analysis, satellite, terrain, weather
from backend.config import config
from backend.middleware.security import APIKeyMiddleware, RateLimitMiddleware
from backend.aws.kinesis_client import KinesisEnhancedBuffer
from backend.simulator.drone_simulator import DroneSimulator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Shared services
simulator = DroneSimulator(num_drones=3)
telemetry_buffer = KinesisEnhancedBuffer()  # Kinesis-backed when available, in-memory fallback
ooda_agent = OODAAgent(simulator)
multi_agent_system = MultiAgentSystem(simulator)
_sim_task: asyncio.Task | None = None
_agent_task: asyncio.Task | None = None


async def _run_simulator():
    """Background task that feeds simulator output into telemetry buffer."""
    logger.info("Drone simulator started — streaming telemetry")
    async for batch in simulator.stream():
        await telemetry_buffer.ingest(batch)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _sim_task, _agent_task
    drone_data.init_services(simulator, telemetry_buffer)
    agent_api.init_agent(ooda_agent)
    multi_agent_api.init_multi_agent(multi_agent_system)
    reports_api.init_reports(simulator, ooda_agent, multi_agent_system)
    command_center.init_command_center(simulator, ooda_agent, multi_agent_system, telemetry_buffer)
    if config.rag.enabled:
        vector_store.init()
        logger.info("RAG knowledge base initialized: %s", vector_store.get_stats())
    _sim_task = asyncio.create_task(_run_simulator())
    _agent_task = asyncio.create_task(ooda_agent.run())
    await multi_agent_system.start()
    await command_center.start_command_engine()
    # Register simulated drones with IoT Core shadows
    try:
        from backend.aws import iot_core_client
        for drone in simulator.drones.values():
            iot_core_client.update_shadow(drone.drone_id, {
                "lat": drone.lat, "lon": drone.lon,
                "altitude": drone.altitude, "battery": drone.battery,
                "status": "active",
            })
    except Exception:
        pass
    logger.info("Application started — %d drones active, OODA agent running, multi-agent system active, command center active", len(simulator.drones))
    yield
    command_center.stop_command_engine()
    ooda_agent.stop()
    multi_agent_system.stop()
    if _agent_task:
        _agent_task.cancel()
    if _sim_task:
        _sim_task.cancel()
    logger.info("Application shut down")


app = FastAPI(
    title="AI Drone Mission Risk & Intelligence Copilot",
    description="Defense-grade AI decision support system for UAV mission planning",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for frontend — restrict to specific methods and headers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3004", "http://localhost:3005", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
)

# Security middleware (outermost middleware runs first in Starlette)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(APIKeyMiddleware)

# Include routers
app.include_router(mission_routes.router)
app.include_router(risk_analysis.router)
app.include_router(drone_data.router)
app.include_router(intelligence.router)
app.include_router(rag.router)
app.include_router(agent_api.router)
app.include_router(weather.router)
app.include_router(terrain.router)
app.include_router(satellite.router)
app.include_router(mcp_api.router)
app.include_router(multi_agent_api.router)
app.include_router(reports_api.router)
app.include_router(command_center.router)
app.include_router(live_video_feed.router)
app.include_router(aws_services.router)


@app.get("/")
async def root():
    return {
        "service": "AI Drone Mission Risk & Intelligence Copilot",
        "status": "operational",
        "drones_active": len(simulator.drones),
        "agent": ooda_agent.get_status(),
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}
