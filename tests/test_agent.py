"""Tests for the OODA Agent and Agent API."""

import asyncio
import pytest

from backend.agents.ooda_agent import OODAAgent, AgentPhase, ActionType, Severity, AgentAction
from backend.simulator.drone_simulator import DroneSimulator


@pytest.fixture
def simulator():
    return DroneSimulator(num_drones=2)


@pytest.fixture
def agent(simulator):
    return OODAAgent(simulator)


def test_agent_initial_state(agent):
    status = agent.get_status()
    assert status["running"] is False
    assert status["phase"] == "IDLE"
    assert status["cycle_count"] == 0
    assert status["total_actions"] == 0


def test_agent_history_empty(agent):
    assert agent.get_history() == []


def test_agent_alerts_empty(agent):
    assert agent.get_alerts("info") == []


def test_agent_decide_low_risk(agent):
    features = {
        "drone_id": "UAV-TEST01",
        "battery": 90,
        "in_radar_zone": False,
        "closest_radar_km": 20,
        "wind_speed_kmh": 10,
        "visibility_km": 10,
        "comm_status": "strong",
        "signal_strength": 0.9,
    }
    decision = agent._decide(features, cycle=1)
    assert decision["action_type"] == ActionType.GO.value
    assert decision["severity"] == Severity.INFO.value
    assert decision["risk_score"] < 35


def test_agent_decide_critical_battery(agent):
    features = {
        "drone_id": "UAV-TEST02",
        "battery": 15,
        "in_radar_zone": False,
        "closest_radar_km": 50,
        "wind_speed_kmh": 5,
        "visibility_km": 10,
        "comm_status": "strong",
        "signal_strength": 0.8,
    }
    decision = agent._decide(features, cycle=1)
    assert decision["risk_score"] >= 35
    assert "BATTERY CRITICAL" in " ".join(decision["threat_factors"])


def test_agent_decide_in_radar_zone(agent):
    features = {
        "drone_id": "UAV-TEST03",
        "battery": 80,
        "in_radar_zone": True,
        "closest_radar_km": 1.5,
        "wind_speed_kmh": 10,
        "visibility_km": 8,
        "comm_status": "strong",
        "signal_strength": 0.7,
    }
    decision = agent._decide(features, cycle=1)
    assert decision["risk_score"] >= 35
    assert "INSIDE ACTIVE RADAR ZONE" in decision["threat_factors"]


def test_agent_decide_ew_environment(agent):
    """Radar + degraded comms = electronic warfare detected → auto-escalate."""
    features = {
        "drone_id": "UAV-TEST04",
        "battery": 70,
        "in_radar_zone": True,
        "closest_radar_km": 2.0,
        "wind_speed_kmh": 15,
        "visibility_km": 6,
        "comm_status": "critical",
        "signal_strength": 0.2,
    }
    decision = agent._decide(features, cycle=1)
    assert decision["ew_detected"] is True
    assert decision["action_type"] == ActionType.ESCALATE.value
    assert "PROBABLE EW ENVIRONMENT" in decision["threat_factors"]


def test_agent_decide_compound_threats(agent):
    """Multiple moderate threats = high cumulative risk."""
    features = {
        "drone_id": "UAV-TEST05",
        "battery": 35,
        "in_radar_zone": True,
        "closest_radar_km": 3,
        "wind_speed_kmh": 35,
        "visibility_km": 3,
        "comm_status": "weak",
        "signal_strength": 0.4,
    }
    decision = agent._decide(features, cycle=1)
    assert decision["risk_score"] >= 60


def test_agent_action_to_dict():
    action = AgentAction(
        cycle=5,
        phase="ACT",
        drone_id="UAV-X",
        action_type="ABORT",
        severity="emergency",
        title="Test abort",
        risk_score=95,
    )
    d = action.to_dict()
    assert d["cycle"] == 5
    assert d["drone_id"] == "UAV-X"
    assert d["action_type"] == "ABORT"
    assert d["risk_score"] == 95
    assert d["autonomous"] is True


def test_agent_subscribe_unsubscribe(agent):
    q = agent.subscribe()
    assert q in agent._ws_subscribers
    agent.unsubscribe(q)
    assert q not in agent._ws_subscribers


@pytest.mark.asyncio
async def test_agent_single_cycle(agent):
    """Run one OODA cycle and verify actions are recorded."""
    await agent._execute_cycle()
    assert agent.cycle_count == 0  # cycle_count is incremented in run(), not _execute_cycle
    # But decisions should be recorded
    assert len(agent._latest_decisions) == 2  # 2 drones


@pytest.mark.asyncio
async def test_agent_broadcast(agent):
    """Test that subscribers receive messages."""
    q = agent.subscribe()
    await agent._broadcast({"type": "test", "data": "hello"})
    msg = q.get_nowait()
    assert msg["type"] == "test"
    assert msg["data"] == "hello"
    agent.unsubscribe(q)
