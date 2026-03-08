"""Agent API routes — status, history, alerts, and WebSocket stream.

Provides real-time agent decision streaming and audit trail access.
"""

import asyncio
import json

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

router = APIRouter(prefix="/api/agent", tags=["agent"])

# Shared agent instance (set by app startup)
_agent = None


def init_agent(agent):
    global _agent
    _agent = agent


@router.get("/status")
async def agent_status():
    """Get current agent status, phase, and latest decisions."""
    if _agent is None:
        return {"running": False, "error": "Agent not initialized"}
    return _agent.get_status()


@router.get("/history")
async def agent_history(limit: int = Query(50, ge=1, le=500)):
    """Get agent action history (audit trail)."""
    if _agent is None:
        return {"actions": []}
    return {"actions": _agent.get_history(limit)}


@router.get("/alerts")
async def agent_alerts(severity: str = Query("warning")):
    """Get agent alerts filtered by minimum severity."""
    if severity not in ("info", "warning", "critical", "emergency"):
        severity = "warning"
    if _agent is None:
        return {"alerts": []}
    return {"alerts": _agent.get_alerts(severity)}


@router.get("/decisions")
async def agent_decisions():
    """Get the latest decision per drone."""
    if _agent is None:
        return {"decisions": {}}
    status = _agent.get_status()
    return {"decisions": status.get("latest_decisions", {})}


@router.websocket("/ws")
async def agent_websocket(websocket: WebSocket):
    """WebSocket for real-time agent decision streaming."""
    await websocket.accept()
    if _agent is None:
        await websocket.send_json({"type": "error", "message": "Agent not initialized"})
        await websocket.close()
        return

    queue = _agent.subscribe()
    try:
        # Send current status on connect
        await websocket.send_json({
            "type": "agent_status",
            "status": _agent.get_status(),
        })
        while True:
            message = await queue.get()
            await websocket.send_json(message)
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        _agent.unsubscribe(queue)
