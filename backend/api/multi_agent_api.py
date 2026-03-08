"""Multi-Agent Coordination API router.

Exposes the specialized agent system — weather, threat, logistics,
and coordinator agents — with real-time briefings and bus history.
"""

import logging
from typing import Optional

from fastapi import APIRouter

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/agents", tags=["multi-agent"])

_multi_agent = None


def init_multi_agent(mas):
    global _multi_agent
    _multi_agent = mas


@router.get("/status")
async def multi_agent_status():
    if not _multi_agent:
        return {"error": "Multi-agent system not initialized"}
    return _multi_agent.get_status()


@router.get("/briefs")
async def get_briefs():
    """Get the latest coordinated mission brief for all drones."""
    if not _multi_agent:
        return {"briefs": {}}
    return {"briefs": _multi_agent.get_briefs()}


@router.get("/assessments")
async def get_all_assessments():
    """Get the latest assessment from every specialized agent."""
    if not _multi_agent:
        return {"assessments": {}}
    return {"assessments": _multi_agent.get_all_assessments()}


@router.get("/bus/history")
async def bus_history(msg_type: Optional[str] = None, limit: int = 50):
    """Get inter-agent message bus history."""
    if not _multi_agent:
        return {"messages": []}
    return {"messages": _multi_agent.get_bus_history(msg_type, limit)}
