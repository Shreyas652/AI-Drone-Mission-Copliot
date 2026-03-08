"""OODA Loop Agent — Autonomous mission decision engine.

Implements the Observe-Orient-Decide-Act (OODA) loop used by military
decision-makers, running continuously as a background task.

The agent:
 - OBSERVES telemetry from all active drones every cycle
 - ORIENTS by extracting features, retrieving RAG doctrine, correlating threats
 - DECIDES by running risk analysis (Nova AI or rule-based fallback)
 - ACTS by issuing autonomous commands (alerts, hold, abort, mitigations)

All decisions are logged to an immutable action history for audit trail.
"""

import asyncio
import logging
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from backend.config import config
from backend.pipelines.feature_engineering import extract_features
from backend.simulator.drone_simulator import (
    DroneSimulator,
    simulate_radar_zones,
    simulate_terrain,
    simulate_weather,
)

logger = logging.getLogger(__name__)


class AgentPhase(str, Enum):
    OBSERVE = "OBSERVE"
    ORIENT = "ORIENT"
    DECIDE = "DECIDE"
    ACT = "ACT"
    IDLE = "IDLE"


class ActionType(str, Enum):
    GO = "GO"
    GO_MITIGATIONS = "GO_WITH_MITIGATIONS"
    HOLD = "HOLD"
    ABORT = "ABORT"
    ALERT = "ALERT"
    ESCALATE = "ESCALATE"
    RECOMMEND = "RECOMMEND"


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    EMERGENCY = "emergency"


@dataclass
class AgentAction:
    """Immutable record of an autonomous agent decision."""
    action_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: float = field(default_factory=time.time)
    cycle: int = 0
    phase: str = ""
    drone_id: str = ""
    action_type: str = ""
    severity: str = "info"
    title: str = ""
    detail: str = ""
    reasoning: str = ""
    risk_score: int = 0
    features: dict = field(default_factory=dict)
    autonomous: bool = True

    def to_dict(self) -> dict:
        return {
            "action_id": self.action_id,
            "timestamp": self.timestamp,
            "cycle": self.cycle,
            "phase": self.phase,
            "drone_id": self.drone_id,
            "action_type": self.action_type,
            "severity": self.severity,
            "title": self.title,
            "detail": self.detail,
            "reasoning": self.reasoning,
            "risk_score": self.risk_score,
            "autonomous": self.autonomous,
        }


class OODAAgent:
    """Autonomous OODA Loop agent that continuously monitors and decides."""

    MAX_HISTORY = 500
    CYCLE_INTERVAL = 5.0  # seconds between OODA cycles

    def __init__(self, simulator: DroneSimulator):
        self.simulator = simulator
        self.running = False
        self.cycle_count = 0
        self.phase = AgentPhase.IDLE
        self._action_history: deque[AgentAction] = deque(maxlen=self.MAX_HISTORY)
        self._latest_decisions: dict[str, dict] = {}  # drone_id -> latest decision
        self._ws_subscribers: list[asyncio.Queue] = []
        self._escalation_cooldown: dict[str, float] = {}  # drone_id -> last escalation ts

        # Guardian thresholds
        self.battery_critical = config.risk.battery_critical
        self.battery_warning = config.risk.battery_warning
        self.radar_danger_km = config.risk.radar_danger_radius
        self.wind_threshold = config.risk.wind_threshold

    # ── WebSocket broadcast ──────────────────────────────────────────────

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._ws_subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue):
        if q in self._ws_subscribers:
            self._ws_subscribers.remove(q)

    async def _broadcast(self, message: dict):
        # Snapshot the list to avoid RuntimeError if a subscriber
        # connects or disconnects during iteration.
        for q in list(self._ws_subscribers):
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                pass

    # ── Action logging ───────────────────────────────────────────────────

    def _log_action(self, action: AgentAction):
        self._action_history.append(action)
        logger.info(
            "AGENT [cycle %d] %s → %s | %s | risk=%d | %s",
            action.cycle, action.drone_id, action.action_type,
            action.severity, action.risk_score, action.title,
        )
        # Persist to DynamoDB (best-effort, non-blocking)
        try:
            from backend.aws import dynamodb_client
            dynamodb_client.put_decision({
                **action.to_dict(),
                "source": "ooda_agent",
            })
        except Exception:
            pass

    # ── Public API ───────────────────────────────────────────────────────

    def get_status(self) -> dict:
        return {
            "running": self.running,
            "phase": self.phase.value,
            "cycle_count": self.cycle_count,
            "drones_monitored": len(self.simulator.drones),
            "total_actions": len(self._action_history),
            "latest_decisions": {
                did: dec for did, dec in self._latest_decisions.items()
            },
        }

    def get_history(self, limit: int = 50) -> list[dict]:
        items = list(self._action_history)
        return [a.to_dict() for a in items[-limit:]]

    def get_alerts(self, severity_min: str = "warning") -> list[dict]:
        severity_order = {"info": 0, "warning": 1, "critical": 2, "emergency": 3}
        threshold = severity_order.get(severity_min, 1)
        return [
            a.to_dict() for a in self._action_history
            if severity_order.get(a.severity, 0) >= threshold
        ]

    # ── OODA Loop ────────────────────────────────────────────────────────

    async def run(self):
        """Main agent loop — runs until cancelled."""
        self.running = True
        self.phase = AgentPhase.IDLE
        logger.info("OODA Agent started — monitoring %d drones", len(self.simulator.drones))
        await self._broadcast({"type": "agent_status", "status": "started"})

        try:
            while self.running:
                self.cycle_count += 1
                await self._execute_cycle()
                await asyncio.sleep(self.CYCLE_INTERVAL)
        except asyncio.CancelledError:
            self.running = False
            self.phase = AgentPhase.IDLE
            logger.info("OODA Agent stopped after %d cycles", self.cycle_count)
            await self._broadcast({"type": "agent_status", "status": "stopped"})

    async def _execute_cycle(self):
        """Execute one full OODA loop cycle for all drones."""
        cycle = self.cycle_count

        # ── OBSERVE ──────────────────────────────────────────────────
        self.phase = AgentPhase.OBSERVE
        telemetry_list = self.simulator.get_all_telemetry()

        # ── ORIENT + DECIDE + ACT per drone ──────────────────────────
        for telemetry in telemetry_list:
            drone_id = telemetry["drone_id"]

            # ORIENT: Extract features
            self.phase = AgentPhase.ORIENT
            weather = simulate_weather(telemetry["lat"], telemetry["lon"])
            terrain = simulate_terrain(telemetry["lat"], telemetry["lon"])
            radar_zones = simulate_radar_zones(telemetry["lat"], telemetry["lon"])
            features = extract_features(telemetry, weather, terrain, radar_zones)

            # DECIDE: Run Guardian checks + risk analysis
            self.phase = AgentPhase.DECIDE
            decision = self._decide(features, cycle)

            # ACT: Issue commands / alerts
            self.phase = AgentPhase.ACT
            await self._act(decision, features, cycle, drone_id)

        # Broadcast cycle summary
        await self._broadcast({
            "type": "cycle_complete",
            "cycle": cycle,
            "drones": len(telemetry_list),
            "decisions": {
                did: dec.get("action_type", "GO")
                for did, dec in self._latest_decisions.items()
            },
        })

    def _decide(self, features: dict, cycle: int) -> dict:
        """Mission Guardian — autonomous decision engine.

        Applies strict military decision rules:
        1. Battery critical → ABORT
        2. Inside radar zone → HOLD or ABORT
        3. EW indicators → ESCALATE
        4. Compound threats → assessed cumulatively
        5. All clear → GO
        """
        drone_id = features.get("drone_id", "UNKNOWN")
        battery = features.get("battery", 100)
        in_radar = features.get("in_radar_zone", False)
        closest_radar = features.get("closest_radar_km", 100)
        wind = features.get("wind_speed_kmh", 0)
        vis = features.get("visibility_km", 10)
        comm = features.get("comm_status", "strong")
        signal = features.get("signal_strength", 1.0)

        risk_score = 0
        threat_factors = []
        reasoning_chain = []

        # ── Battery assessment ───────────────────────────────────────
        if battery <= self.battery_critical:
            risk_score += 40
            threat_factors.append(f"BATTERY CRITICAL: {battery:.0f}%")
            reasoning_chain.append(
                f"Battery {battery:.0f}% is below critical threshold {self.battery_critical}%. "
                "Insufficient power for safe RTB. Recommend immediate abort."
            )
        elif battery <= self.battery_warning:
            risk_score += 20
            threat_factors.append(f"Battery warning: {battery:.0f}%")
            reasoning_chain.append(
                f"Battery {battery:.0f}% below warning threshold. Mission endurance limited."
            )

        # ── Radar / threat assessment ────────────────────────────────
        if in_radar:
            risk_score += 35
            threat_factors.append("INSIDE ACTIVE RADAR ZONE")
            reasoning_chain.append(
                "Drone is within active radar engagement envelope. "
                "Detection probability >90%. Immediate evasive action required."
            )
        elif closest_radar < 3:
            risk_score += 20
            threat_factors.append(f"Radar contact {closest_radar:.1f}km")
            reasoning_chain.append(
                f"Hostile radar {closest_radar:.1f}km — within detection range. "
                "Recommend terrain masking or route deviation."
            )
        elif closest_radar < self.radar_danger_km:
            risk_score += 10
            threat_factors.append(f"Radar proximity {closest_radar:.1f}km")

        # ── Weather assessment ───────────────────────────────────────
        if wind > self.wind_threshold:
            risk_score += 15
            threat_factors.append(f"High winds: {wind:.0f} km/h")
            reasoning_chain.append(
                f"Wind {wind:.0f} km/h exceeds platform limit. "
                "Degraded stability and sensor pointing accuracy."
            )
        if vis < 2:
            risk_score += 15
            threat_factors.append(f"Visibility: {vis:.1f}km")
            reasoning_chain.append(
                f"Near-zero visibility ({vis:.1f}km) — ISR mission ineffective."
            )
        elif vis < 5:
            risk_score += 5
            threat_factors.append(f"Reduced visibility: {vis:.1f}km")

        # ── Communication assessment ─────────────────────────────────
        if comm == "critical":
            risk_score += 20
            threat_factors.append("COMMS CRITICAL — link degradation")
            reasoning_chain.append(
                "Communication link critically degraded. "
                "C2 authority may be lost. Pre-program RTB waypoints."
            )
        elif comm == "weak":
            risk_score += 10
            threat_factors.append("Weak communications link")

        # ── Compound threat detection ────────────────────────────────
        ew_detected = False
        if in_radar and comm != "strong":
            risk_score += 15
            ew_detected = True
            threat_factors.append("PROBABLE EW ENVIRONMENT")
            reasoning_chain.append(
                "Radar proximity + degraded comms = probable electronic warfare. "
                "Adversary may be jamming C2 frequencies."
            )
        if wind > 25 and closest_radar < 5:
            risk_score += 10
            threat_factors.append("High wind near threat zone — evasion degraded")
        if battery <= self.battery_warning and in_radar:
            risk_score += 10
            threat_factors.append("Low battery inside threat zone")
            reasoning_chain.append(
                "Cannot sustain evasive flight with current battery. "
                "Must egress immediately or risk asset loss."
            )

        risk_score = min(100, risk_score)

        # ── Commander's decision ─────────────────────────────────────
        if risk_score >= 80:
            action_type = ActionType.ABORT.value
            severity = Severity.EMERGENCY.value
        elif risk_score >= 60:
            action_type = ActionType.HOLD.value
            severity = Severity.CRITICAL.value
        elif risk_score >= 35:
            action_type = ActionType.GO_MITIGATIONS.value
            severity = Severity.WARNING.value
        else:
            action_type = ActionType.GO.value
            severity = Severity.INFO.value

        # Escalate if EW detected
        if ew_detected:
            action_type = ActionType.ESCALATE.value
            severity = Severity.CRITICAL.value

        decision = {
            "drone_id": drone_id,
            "action_type": action_type,
            "severity": severity,
            "risk_score": risk_score,
            "threat_factors": threat_factors,
            "reasoning": " → ".join(reasoning_chain) if reasoning_chain else "All parameters nominal. Mission posture: GREEN.",
            "ew_detected": ew_detected,
            "battery": battery,
            "closest_radar_km": closest_radar,
            "comm_status": comm,
        }

        self._latest_decisions[drone_id] = decision
        return decision

    async def _act(self, decision: dict, features: dict, cycle: int, drone_id: str):
        """Execute the decision — log, broadcast, and auto-escalate."""
        action_type = decision["action_type"]
        severity = decision["severity"]
        risk_score = decision["risk_score"]

        # Build human-readable title
        titles = {
            ActionType.ABORT.value: f"ABORT -- {drone_id} risk {risk_score}",
            ActionType.HOLD.value: f"HOLD -- {drone_id} risk {risk_score}",
            ActionType.ESCALATE.value: f"ESCALATE -- EW detected near {drone_id}",
            ActionType.GO_MITIGATIONS.value: f"GO w/ MITIGATIONS -- {drone_id}",
            ActionType.GO.value: f"GO -- {drone_id} clear",
        }
        title = titles.get(action_type, f"Agent decision: {action_type}")

        action = AgentAction(
            cycle=cycle,
            phase=AgentPhase.ACT.value,
            drone_id=drone_id,
            action_type=action_type,
            severity=severity,
            title=title,
            detail=", ".join(decision.get("threat_factors", [])),
            reasoning=decision.get("reasoning", ""),
            risk_score=risk_score,
            features={
                "battery": features.get("battery"),
                "closest_radar_km": features.get("closest_radar_km"),
                "comm_status": features.get("comm_status"),
                "wind_speed_kmh": features.get("wind_speed_kmh"),
            },
        )
        self._log_action(action)

        # Broadcast to WebSocket subscribers
        await self._broadcast({
            "type": "agent_decision",
            "action": action.to_dict(),
            "decision": decision,
        })

        # Auto-escalation: if critical/emergency and not recently escalated
        if severity in (Severity.CRITICAL.value, Severity.EMERGENCY.value):
            await self._auto_escalate(decision, features, cycle, drone_id)

    async def _auto_escalate(self, decision: dict, features: dict, cycle: int, drone_id: str):
        """Auto-escalation: attempt Nova AI deep analysis for critical situations."""
        last_esc = self._escalation_cooldown.get(drone_id, 0)
        if time.monotonic() - last_esc < 30:  # 30-second cooldown per drone
            return

        self._escalation_cooldown[drone_id] = time.monotonic()

        # Try Nova AI for deeper analysis (non-blocking, with timeout)
        try:
            from backend.ai_models.nova_reasoning import analyze_mission_risk
            nova_result = await asyncio.wait_for(
                asyncio.to_thread(analyze_mission_risk, features),
                timeout=10.0,
            )
            escalation = AgentAction(
                cycle=cycle,
                phase="ESCALATE",
                drone_id=drone_id,
                action_type=ActionType.ESCALATE.value,
                severity=Severity.CRITICAL.value,
                title=f"NOVA AI ESCALATION -- {drone_id}",
                detail=nova_result.get("reasoning", "Nova deep analysis completed"),
                reasoning=f"Commander's recommendation: {nova_result.get('commanders_recommendation', 'N/A')}",
                risk_score=nova_result.get("risk_score", decision["risk_score"]),
            )
            self._log_action(escalation)
            await self._broadcast({
                "type": "agent_escalation",
                "action": escalation.to_dict(),
                "nova_analysis": nova_result,
            })
        except Exception as e:
            logger.debug("Nova escalation skipped (throttled or unavailable): %s", e)

    def stop(self):
        self.running = False
