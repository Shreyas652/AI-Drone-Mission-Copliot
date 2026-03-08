"""Command Center API — Live drone ingestion, AI decision engine, and army alert system.

This module provides:
1. **Live Drone Ingestion**: REST + WebSocket endpoints for real drones to push telemetry
2. **AI Command Decision Engine**: Fuses OODA + Multi-Agent + satellite + threat data
   into actionable command-level decisions via Nova AI
3. **Command Alert System**: Priority-based alerts broadcast to all army command subscribers
   with severity escalation (FLASH, IMMEDIATE, PRIORITY, ROUTINE)

Military alert precedence follows NATO standards:
  FLASH (Z) — Enemy contact, drone loss, immediate threat
  IMMEDIATE (O) — Critical risk, abort recommendation
  PRIORITY (P) — Elevated risk, hold/reroute recommendation
  ROUTINE (R) — Status updates, nominal operations
"""

import asyncio
import logging
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/command", tags=["command-center"])
logger = logging.getLogger(__name__)


# ─── Models ───────────────────────────────────────────────────────────

class AlertPrecedence(str, Enum):
    FLASH = "FLASH"            # Z — Enemy contact, drone compromise
    IMMEDIATE = "IMMEDIATE"    # O — Critical risk, abort
    PRIORITY = "PRIORITY"      # P — Elevated risk, hold/reroute
    ROUTINE = "ROUTINE"        # R — Status updates


class DroneIngestPayload(BaseModel):
    drone_id: str
    lat: float
    lon: float
    altitude: float = 300
    speed: float = 0
    heading: float = 0
    battery: float = 100
    status: str = "active"
    mission_id: str | None = None
    sensor_data: dict = Field(default_factory=dict)
    timestamp: str | None = None


class CommandAlert(BaseModel):
    alert_id: str = Field(default_factory=lambda: f"CMD-{uuid.uuid4().hex[:8].upper()}")
    timestamp: float = Field(default_factory=time.time)
    precedence: str = "ROUTINE"
    drone_id: str | None = None
    title: str = ""
    detail: str = ""
    ai_recommendation: str = ""
    risk_score: int = 0
    threat_factors: list[str] = Field(default_factory=list)
    source: str = "COMMAND_AI"
    acknowledged: bool = False
    requires_action: bool = False


# ─── State ────────────────────────────────────────────────────────────

# Live drone registry — real drones register here via POST/WS
_live_drones: dict[str, dict] = {}
_live_drone_history: dict[str, deque] = {}  # drone_id → last 100 telemetry

# Command alert log
_alerts: deque[dict] = deque(maxlen=500)
_alert_subscribers: list[asyncio.Queue] = []

# Decision log
_command_decisions: deque[dict] = deque(maxlen=200)
_latest_decisions: dict[str, dict] = {}

# External system references (set during init)
_ooda_agent = None
_multi_agent_system = None
_simulator = None
_telemetry_buffer = None

# Background task
_command_engine_task: asyncio.Task | None = None


def init_command_center(simulator, ooda_agent, multi_agent_system, telemetry_buffer):
    """Initialize with shared system refs. Called from app.py lifespan."""
    global _simulator, _ooda_agent, _multi_agent_system, _telemetry_buffer
    _simulator = simulator
    _ooda_agent = ooda_agent
    _multi_agent_system = multi_agent_system
    _telemetry_buffer = telemetry_buffer


async def start_command_engine():
    """Start the background command decision engine."""
    global _command_engine_task
    _command_engine_task = asyncio.create_task(_command_decision_loop())
    logger.info("Command Center decision engine started")


def stop_command_engine():
    if _command_engine_task:
        _command_engine_task.cancel()


# ─── Alert Broadcasting ──────────────────────────────────────────────

def _subscribe_alerts() -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=200)
    _alert_subscribers.append(q)
    return q


def _unsubscribe_alerts(q: asyncio.Queue):
    try:
        _alert_subscribers.remove(q)
    except ValueError:
        pass


async def _broadcast_alert(alert: dict):
    """Push alert to all connected command subscribers + persist to DynamoDB."""
    _alerts.append(alert)
    for q in list(_alert_subscribers):
        try:
            q.put_nowait(alert)
        except asyncio.QueueFull:
            pass
    # Persist to DynamoDB (best-effort, non-blocking)
    try:
        from backend.aws import dynamodb_client
        await asyncio.to_thread(dynamodb_client.put_alert, alert)
    except Exception:
        pass  # DynamoDB unavailable — in-memory deque is primary


async def _emit_alert(
    precedence: str,
    title: str,
    detail: str,
    drone_id: str | None = None,
    risk_score: int = 0,
    ai_recommendation: str = "",
    threat_factors: list[str] | None = None,
    source: str = "COMMAND_AI",
):
    alert = CommandAlert(
        precedence=precedence,
        drone_id=drone_id,
        title=title,
        detail=detail,
        ai_recommendation=ai_recommendation,
        risk_score=risk_score,
        threat_factors=threat_factors or [],
        source=source,
        requires_action=precedence in ("FLASH", "IMMEDIATE"),
    )
    await _broadcast_alert(alert.model_dump())
    log_fn = logger.critical if precedence == "FLASH" else logger.warning if precedence == "IMMEDIATE" else logger.info
    log_fn("COMMAND ALERT [%s] %s — %s", precedence, title, drone_id or "ALL")


# ─── AI Command Decision Engine ──────────────────────────────────────

def _classify_precedence(risk_score: int, action_type: str) -> str:
    """Map risk scores and actions to NATO alert precedence."""
    if action_type in ("ABORT", "ESCALATE") or risk_score >= 80:
        return "FLASH"
    if action_type == "HOLD" or risk_score >= 60:
        return "IMMEDIATE"
    if action_type == "GO_WITH_MITIGATIONS" or risk_score >= 35:
        return "PRIORITY"
    return "ROUTINE"


async def _process_drone_decision(drone_id: str, decision: dict):
    """Process an OODA decision and generate command-level alert if needed."""
    risk_score = decision.get("risk_score", 0)
    action_type = decision.get("action_type", "GO")
    severity = decision.get("severity", "info")
    reasoning = decision.get("reasoning", "")
    factors = decision.get("threat_factors", [])

    precedence = _classify_precedence(risk_score, action_type)

    # Build AI recommendation
    if action_type == "ABORT":
        recommendation = f"ABORT MISSION — Drone {drone_id} under critical threat. Recommend immediate RTB. Notify QRF standby."
    elif action_type == "HOLD":
        recommendation = f"HOLD POSITION — Drone {drone_id} in high-risk zone (risk={risk_score}). Await commander authorization to proceed."
    elif action_type == "ESCALATE":
        recommendation = f"ESCALATION — AI analysis triggered for {drone_id}. Nova AI assessing compound threats. Stand by for detailed intel."
    elif action_type == "GO_WITH_MITIGATIONS":
        recommendation = f"PROCEED WITH CAUTION — {drone_id} authorized with mitigations. Monitor threat factors closely."
    else:
        recommendation = f"ALL CLEAR — {drone_id} operating nominally. No action required."

    cmd_decision = {
        "decision_id": f"CMD-{uuid.uuid4().hex[:8].upper()}",
        "timestamp": time.time(),
        "drone_id": drone_id,
        "action_type": action_type,
        "risk_score": risk_score,
        "precedence": precedence,
        "recommendation": recommendation,
        "reasoning": reasoning,
        "threat_factors": factors if isinstance(factors, list) else [str(factors)],
        "multi_agent_brief": None,
    }

    # Enrich with multi-agent coordinator brief if available
    if _multi_agent_system:
        try:
            briefs = _multi_agent_system.get_briefs()
            if drone_id in briefs:
                brief = briefs[drone_id]
                cmd_decision["multi_agent_brief"] = {
                    "composite_risk": brief.get("composite_risk", 0),
                    "weather_risk": brief.get("weather_risk", 0),
                    "threat_score": brief.get("threat_score", 0),
                    "logistics_risk": brief.get("logistics_risk", 0),
                    "recommendation": brief.get("recommendation", ""),
                    "advisories": brief.get("advisories", []),
                }
        except Exception:
            pass

    _command_decisions.append(cmd_decision)
    _latest_decisions[drone_id] = cmd_decision

    # Persist decision to DynamoDB (best-effort)
    try:
        from backend.aws import dynamodb_client
        await asyncio.to_thread(dynamodb_client.put_decision, cmd_decision)
    except Exception:
        pass

    # Only alert if non-routine
    if precedence != "ROUTINE":
        await _emit_alert(
            precedence=precedence,
            title=f"{action_type}: {drone_id}",
            detail=reasoning,
            drone_id=drone_id,
            risk_score=risk_score,
            ai_recommendation=recommendation,
            threat_factors=cmd_decision["threat_factors"],
            source="OODA_AI",
        )

    return cmd_decision


async def _command_decision_loop():
    """Background loop: monitors OODA agent decisions and generates command alerts.

    Runs every 6 seconds, checks latest OODA decisions for all drones,
    and produces command-level alerts when threats are detected.
    """
    logger.info("Command decision engine loop starting...")
    await asyncio.sleep(3)  # let other systems warm up

    prev_cycles: dict[str, int] = {}

    while True:
        try:
            if _ooda_agent and hasattr(_ooda_agent, '_latest_decisions'):
                for drone_id, decision in dict(_ooda_agent._latest_decisions).items():
                    # Only process if this is a new decision (cycle changed)
                    cycle = decision.get("cycle", 0)
                    if prev_cycles.get(drone_id) == cycle:
                        continue
                    prev_cycles[drone_id] = cycle
                    await _process_drone_decision(drone_id, decision)

            # Also check live ingested drones for anomalies
            for drone_id, data in dict(_live_drones).items():
                battery = data.get("battery", 100)
                if battery <= 15:
                    await _emit_alert(
                        precedence="FLASH",
                        title=f"CRITICAL BATTERY: {drone_id}",
                        detail=f"Battery at {battery}% — mandatory RTB required",
                        drone_id=drone_id,
                        risk_score=95,
                        ai_recommendation=f"ABORT — {drone_id} battery critical ({battery}%). Initiate emergency RTB immediately.",
                        source="BATTERY_MONITOR",
                    )
                elif battery <= 30:
                    await _emit_alert(
                        precedence="PRIORITY",
                        title=f"LOW BATTERY: {drone_id}",
                        detail=f"Battery at {battery}% — plan RTB",
                        drone_id=drone_id,
                        risk_score=60,
                        ai_recommendation=f"Plan RTB for {drone_id}. Battery {battery}% with limited endurance.",
                        source="BATTERY_MONITOR",
                    )

        except Exception as e:
            logger.error("Command decision engine error: %s", e)

        await asyncio.sleep(6)


# ─── REST Endpoints ──────────────────────────────────────────────────

@router.post("/ingest")
async def ingest_drone_telemetry(payload: DroneIngestPayload):
    """Ingest live telemetry from a real drone.

    Real drones POST their telemetry here. The data feeds into:
    - The live drone registry for map visualization
    - The command decision engine for AI analysis
    - The telemetry buffer for historical tracking
    """
    data = payload.model_dump()
    data["ingested_at"] = time.time()
    data["source"] = "live_drone"

    _live_drones[payload.drone_id] = data

    # Update IoT Core device shadow (best-effort)
    try:
        from backend.aws import iot_core_client
        iot_core_client.update_shadow(payload.drone_id, {
            "lat": payload.lat, "lon": payload.lon,
            "altitude": payload.altitude, "speed": payload.speed,
            "battery": payload.battery, "status": payload.status,
        })
    except Exception:
        pass

    # Track history
    if payload.drone_id not in _live_drone_history:
        _live_drone_history[payload.drone_id] = deque(maxlen=100)
    _live_drone_history[payload.drone_id].append(data)

    # Also push into telemetry buffer so OODA agent and map see it
    if _telemetry_buffer:
        await _telemetry_buffer.ingest([data])

    return {
        "status": "received",
        "drone_id": payload.drone_id,
        "timestamp": data["ingested_at"],
        "message": f"Telemetry for {payload.drone_id} ingested into command pipeline",
    }


@router.get("/live-drones")
async def get_live_drones():
    """Get current status of all live-connected drones."""
    return {
        "drones": list(_live_drones.values()),
        "count": len(_live_drones),
    }


@router.get("/alerts")
async def get_alerts(precedence: str | None = None, limit: int = 50):
    """Get command alerts, optionally filtered by precedence."""
    alerts = list(_alerts)
    if precedence:
        precedence_upper = precedence.upper()
        alerts = [a for a in alerts if a.get("precedence") == precedence_upper]
    return {
        "alerts": alerts[-limit:],
        "total": len(alerts),
    }


@router.post("/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str):
    """Acknowledge a command alert (army commander action)."""
    for alert in _alerts:
        if alert.get("alert_id") == alert_id:
            alert["acknowledged"] = True
            alert["acknowledged_at"] = time.time()
            # Broadcast the acknowledgment
            await _broadcast_alert({
                "type": "alert_acknowledged",
                "alert_id": alert_id,
                "acknowledged_at": alert["acknowledged_at"],
            })
            return {"status": "acknowledged", "alert_id": alert_id}
    return {"status": "not_found", "alert_id": alert_id}


@router.get("/decisions")
async def get_command_decisions(limit: int = 50):
    """Get latest command decisions for all drones."""
    return {
        "decisions": list(_command_decisions)[-limit:],
        "latest": _latest_decisions,
        "total": len(_command_decisions),
    }


@router.get("/decisions/{drone_id}")
async def get_drone_decision(drone_id: str):
    """Get latest command decision for a specific drone."""
    decision = _latest_decisions.get(drone_id)
    history = [d for d in _command_decisions if d.get("drone_id") == drone_id][-10:]
    return {
        "drone_id": drone_id,
        "latest": decision,
        "history": history,
    }


@router.get("/status")
async def get_command_status():
    """Get overall command center status."""
    alert_list = list(_alerts)
    unacknowledged = sum(1 for a in alert_list if not a.get("acknowledged"))
    flash_count = sum(1 for a in alert_list if a.get("precedence") == "FLASH" and not a.get("acknowledged"))
    immediate_count = sum(1 for a in alert_list if a.get("precedence") == "IMMEDIATE" and not a.get("acknowledged"))

    return {
        "status": "ACTIVE",
        "live_drones": len(_live_drones),
        "simulated_drones": len(_simulator.drones) if _simulator else 0,
        "total_alerts": len(alert_list),
        "unacknowledged_alerts": unacknowledged,
        "flash_alerts": flash_count,
        "immediate_alerts": immediate_count,
        "total_decisions": len(_command_decisions),
        "monitored_drones": list(_latest_decisions.keys()),
        "engine_running": _command_engine_task is not None and not _command_engine_task.done(),
    }


# ─── WebSocket: Live Drone Telemetry Ingestion ───────────────────────

@router.websocket("/ws/ingest")
async def ws_drone_ingest(ws: WebSocket):
    """WebSocket endpoint for real-time drone telemetry ingestion.

    Real drone systems connect here and stream JSON telemetry:
    {"drone_id": "UAV-REAL-001", "lat": 33.5, "lon": -112.0, "altitude": 300, ...}

    The system acknowledges each frame and pushes it into the command pipeline.
    """
    await ws.accept()
    drone_id = "unknown"
    logger.info("Live drone WebSocket connected")

    try:
        while True:
            raw = await ws.receive_text()
            try:
                import json
                data = json.loads(raw)
                drone_id = data.get("drone_id", "unknown")
                data["ingested_at"] = time.time()
                data["source"] = "live_drone_ws"

                _live_drones[drone_id] = data
                if drone_id not in _live_drone_history:
                    _live_drone_history[drone_id] = deque(maxlen=100)
                _live_drone_history[drone_id].append(data)

                if _telemetry_buffer:
                    await _telemetry_buffer.ingest([data])

                await ws.send_json({
                    "status": "ack",
                    "drone_id": drone_id,
                    "timestamp": data["ingested_at"],
                })
            except Exception as e:
                await ws.send_json({"status": "error", "message": str(e)})
    except WebSocketDisconnect:
        logger.info("Live drone %s disconnected", drone_id)
        if drone_id in _live_drones:
            _live_drones[drone_id]["status"] = "disconnected"
            await _emit_alert(
                precedence="IMMEDIATE",
                title=f"DRONE LINK LOST: {drone_id}",
                detail=f"WebSocket connection lost for {drone_id}. Last known position: ({_live_drones[drone_id].get('lat')}, {_live_drones[drone_id].get('lon')})",
                drone_id=drone_id,
                risk_score=75,
                ai_recommendation=f"LINK LOST — Verify {drone_id} status via alternate comms. Prepare recovery/abort procedures.",
                source="LINK_MONITOR",
            )


# ─── WebSocket: Command Alert Stream ─────────────────────────────────

@router.websocket("/ws/alerts")
async def ws_command_alerts(ws: WebSocket):
    """WebSocket for streaming command alerts to army command consoles.

    Connected clients receive:
    - All new command alerts as they're generated
    - Alert acknowledgments from other operators
    - Drone decisions from the AI command engine

    This is the primary real-time notification channel for field commanders.
    """
    await ws.accept()
    q = _subscribe_alerts()

    # Send current status and recent unacknowledged alerts on connect
    try:
        unacked = [a for a in _alerts if not a.get("acknowledged")][-20:]
        await ws.send_json({
            "type": "initial_state",
            "pending_alerts": unacked,
            "latest_decisions": _latest_decisions,
            "live_drones": len(_live_drones),
            "status": "COMMAND_CENTER_ACTIVE",
        })

        while True:
            alert = await q.get()
            await ws.send_json({
                "type": "command_alert",
                "alert": alert,
            })
    except WebSocketDisconnect:
        pass
    finally:
        _unsubscribe_alerts(q)
