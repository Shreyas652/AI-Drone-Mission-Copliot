"""Multi-Agent Coordination System.

Implements specialized mission agents that collaborate through a shared
message bus. Each agent owns a distinct domain and publishes findings;
the Coordinator Agent aggregates assessments into a unified mission picture.

Architecture:
  WeatherAgent  ──┐
  ThreatAgent   ──┼── AgentBus ──▶ CoordinatorAgent ──▶ MissionBrief
  LogisticsAgent──┘

All agents run concurrently on independent cycles and share state via
the AgentBus. This is a lightweight in-process pub/sub — no external broker needed.
"""

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional

from backend.simulator.drone_simulator import (
    DroneSimulator,
    simulate_radar_zones,
    simulate_terrain,
    simulate_weather,
)

logger = logging.getLogger(__name__)


# ─── Message Bus ────────────────────────────────────────────────────────────────

class MessageType(str, Enum):
    WEATHER_UPDATE = "weather_update"
    THREAT_UPDATE = "threat_update"
    LOGISTICS_UPDATE = "logistics_update"
    COORDINATION_BRIEF = "coordination_brief"
    AGENT_HEARTBEAT = "agent_heartbeat"


@dataclass
class AgentMessage:
    msg_id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    timestamp: float = field(default_factory=time.time)
    source: str = ""
    msg_type: str = ""
    payload: dict = field(default_factory=dict)
    priority: int = 0  # 0=normal, 1=elevated, 2=critical

    def to_dict(self) -> dict:
        return {
            "msg_id": self.msg_id,
            "timestamp": self.timestamp,
            "source": self.source,
            "msg_type": self.msg_type,
            "payload": self.payload,
            "priority": self.priority,
        }


class AgentBus:
    """Simple in-process async pub/sub bus for inter-agent communication."""

    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = {}
        self._history: list[AgentMessage] = []
        self._max_history = 200

    def subscribe(self, msg_type: str, callback: Callable):
        self._subscribers.setdefault(msg_type, []).append(callback)

    async def publish(self, message: AgentMessage):
        self._history.append(message)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]
        handlers = self._subscribers.get(message.msg_type, [])
        for handler in handlers:
            try:
                await handler(message)
            except Exception as e:
                logger.error("Bus handler error for %s: %s", message.msg_type, e)

    @property
    def message_count(self) -> int:
        return len(self._history)

    def get_history(self, msg_type: str | None = None, limit: int = 50) -> list[dict]:
        msgs = self._history if msg_type is None else [m for m in self._history if m.msg_type == msg_type]
        return [m.to_dict() for m in msgs[-limit:]]


# ─── Base Agent ─────────────────────────────────────────────────────────────────

class BaseAgent:
    """Abstract base for all specialized agents."""

    NAME = "base"
    CYCLE_INTERVAL = 8.0

    def __init__(self, bus: AgentBus):
        self.bus = bus
        self._running = False
        self._cycle_count = 0
        self._last_update: dict = {}

    async def run(self):
        self._running = True
        logger.info("%s agent started (interval %.1fs)", self.NAME, self.CYCLE_INTERVAL)
        while self._running:
            try:
                await self._cycle()
                self._cycle_count += 1
                await self.bus.publish(AgentMessage(
                    source=self.NAME,
                    msg_type=MessageType.AGENT_HEARTBEAT,
                    payload={"cycle": self._cycle_count, "status": "ok"},
                ))
            except Exception as e:
                logger.error("%s agent cycle error: %s", self.NAME, e)
            await asyncio.sleep(self.CYCLE_INTERVAL)

    def stop(self):
        self._running = False

    @property
    def last_update(self) -> dict:
        return self._last_update

    async def _cycle(self):
        raise NotImplementedError

    def get_status(self) -> dict:
        return {
            "name": self.NAME,
            "running": self._running,
            "cycle_count": self._cycle_count,
            "last_update": self._last_update,
        }


# ─── Weather Agent ──────────────────────────────────────────────────────────────

class WeatherAgent(BaseAgent):
    """Monitors weather conditions and publishes flight-safety assessments."""

    NAME = "weather"
    CYCLE_INTERVAL = 10.0

    def __init__(self, bus: AgentBus, simulator):
        super().__init__(bus)
        self.simulator = simulator

    async def _cycle(self):
        assessments = {}
        for drone in self.simulator.drones.values():
            weather = simulate_weather(drone.lat, drone.lon)
            wind = weather.get("wind_speed_kmh", 0)
            vis = weather.get("visibility_km", 10)
            precip_str = weather.get("precipitation", "none")
            precip = {"none": 0, "light_rain": 3, "heavy_rain": 10}.get(precip_str, 0)

            severity = "clear"
            if wind > 40 or vis < 2 or precip > 10:
                severity = "severe"
            elif wind > 25 or vis < 5 or precip > 3:
                severity = "moderate"

            flight_risk = min(100, int(wind * 1.5 + (10 - min(vis, 10)) * 5 + precip * 3))
            assessments[drone.drone_id] = {
                "weather": weather,
                "severity": severity,
                "flight_risk": flight_risk,
                "advisory": self._generate_advisory(severity, weather),
            }

        self._last_update = assessments
        await self.bus.publish(AgentMessage(
            source=self.NAME,
            msg_type=MessageType.WEATHER_UPDATE,
            payload=assessments,
            priority=2 if any(a["severity"] == "severe" for a in assessments.values()) else 0,
        ))

    @staticmethod
    def _generate_advisory(severity: str, weather: dict) -> str:
        if severity == "severe":
            return f"WEATHER ALERT: Hazardous conditions \u2014 wind {weather.get('wind_speed_kmh', 0):.0f}km/h, visibility {weather.get('visibility_km', 0):.1f}km. Recommend mission HOLD."
        elif severity == "moderate":
            return f"WEATHER CAUTION: Degraded conditions \u2014 wind {weather.get('wind_speed_kmh', 0):.0f}km/h. Reduce altitude and speed."
        return "Weather nominal — all parameters within flight envelope."


# ─── Threat Intelligence Agent ──────────────────────────────────────────────────

class ThreatAgent(BaseAgent):
    """Assesses threat landscape from radar, terrain, and communication data."""

    NAME = "threat"
    CYCLE_INTERVAL = 7.0

    def __init__(self, bus: AgentBus, simulator):
        super().__init__(bus)
        self.simulator = simulator

    async def _cycle(self):
        assessments = {}
        for drone in self.simulator.drones.values():
            radar = simulate_radar_zones(drone.lat, drone.lon)
            terrain = simulate_terrain(drone.lat, drone.lon)

            # Calculate closest radar distance and threat exposure
            closest_radar = float("inf")
            radar_threats = []
            for zone in radar:
                dist = ((drone.lat - zone["lat"])**2 + (drone.lon - zone["lon"])**2)**0.5 * 111
                if dist < closest_radar:
                    closest_radar = dist
                if dist < zone.get("radius_km", 5):
                    radar_threats.append(zone)

            threat_level = "low"
            threat_score = 0
            if radar_threats:
                threat_level = "high"
                threat_score = min(100, 50 + len(radar_threats) * 20)
            elif closest_radar < 10:
                threat_level = "medium"
                threat_score = min(100, int(60 - closest_radar * 3))

            # Terrain risk
            terrain_risk = 0
            if terrain.get("terrain_type") == "mountainous":
                terrain_risk = 30
            elif terrain.get("terrain_type") == "urban":
                terrain_risk = 20

            total_score = min(100, threat_score + terrain_risk)

            assessments[drone.drone_id] = {
                "threat_level": threat_level,
                "threat_score": total_score,
                "closest_radar_km": round(closest_radar, 1),
                "radar_threats": len(radar_threats),
                "terrain": terrain,
                "terrain_risk": terrain_risk,
                "evasion_advisory": self._evasion_advisory(threat_level, closest_radar),
            }

        self._last_update = assessments
        await self.bus.publish(AgentMessage(
            source=self.NAME,
            msg_type=MessageType.THREAT_UPDATE,
            payload=assessments,
            priority=2 if any(a["threat_level"] == "high" for a in assessments.values()) else 0,
        ))

    @staticmethod
    def _evasion_advisory(level: str, radar_km: float) -> str:
        if level == "high":
            return f"THREAT: Inside radar coverage ({radar_km:.1f}km). Execute evasive maneuver — drop altitude, change heading ±45deg."
        elif level == "medium":
            return f"THREAT PROXIMITY: Radar at {radar_km:.1f}km. Maintain current profile, prepare evasion."
        return "Clear of known threats."


# ─── Logistics Agent ────────────────────────────────────────────────────────────

class LogisticsAgent(BaseAgent):
    """Monitors battery, fuel, communication, and mission endurance."""

    NAME = "logistics"
    CYCLE_INTERVAL = 6.0

    def __init__(self, bus: AgentBus, simulator):
        super().__init__(bus)
        self.simulator = simulator

    async def _cycle(self):
        assessments = {}
        for drone in self.simulator.drones.values():
            battery = drone.battery
            speed = drone.speed
            altitude = drone.altitude

            # Estimate remaining flight time at current drain
            drain_rate = 0.3 + (speed / 200) + (altitude / 5000)
            minutes_remaining = max(0, (battery - 15) / drain_rate * 2)

            # Communication quality (simulated)
            comm_quality = max(0, min(100, 95 - battery * 0.1 + speed * 0.05))
            comm_status = "strong" if comm_quality > 70 else "degraded" if comm_quality > 40 else "weak"

            status = "nominal"
            if battery < 20 or minutes_remaining < 10:
                status = "critical"
            elif battery < 40 or minutes_remaining < 25:
                status = "caution"

            assessments[drone.drone_id] = {
                "battery_pct": round(battery, 1),
                "drain_rate_pct_min": round(drain_rate, 2),
                "minutes_remaining": round(minutes_remaining, 1),
                "comm_quality": round(comm_quality, 1),
                "comm_status": comm_status,
                "logistics_status": status,
                "advisory": self._logistics_advisory(status, battery, minutes_remaining),
            }

        self._last_update = assessments
        await self.bus.publish(AgentMessage(
            source=self.NAME,
            msg_type=MessageType.LOGISTICS_UPDATE,
            payload=assessments,
            priority=2 if any(a["logistics_status"] == "critical" for a in assessments.values()) else 0,
        ))

    @staticmethod
    def _logistics_advisory(status: str, battery: float, mins: float) -> str:
        if status == "critical":
            return f"LOGISTICS CRITICAL: Battery {battery:.0f}%, est. {mins:.0f}min remaining. Initiate RTB immediately."
        elif status == "caution":
            return f"LOGISTICS CAUTION: Battery {battery:.0f}%, est. {mins:.0f}min remaining. Plan return-to-base."
        return f"Logistics nominal — {mins:.0f}min endurance remaining."


# ─── Coordinator Agent ──────────────────────────────────────────────────────────

class CoordinatorAgent(BaseAgent):
    """Fuses inputs from all specialized agents into unified mission briefs."""

    NAME = "coordinator"
    CYCLE_INTERVAL = 12.0

    def __init__(self, bus: AgentBus, simulator):
        super().__init__(bus)
        self.simulator = simulator
        self._weather_data: dict = {}
        self._threat_data: dict = {}
        self._logistics_data: dict = {}

        # Subscribe to all domain agents
        bus.subscribe(MessageType.WEATHER_UPDATE, self._on_weather)
        bus.subscribe(MessageType.THREAT_UPDATE, self._on_threat)
        bus.subscribe(MessageType.LOGISTICS_UPDATE, self._on_logistics)

    async def _on_weather(self, msg: AgentMessage):
        self._weather_data = msg.payload

    async def _on_threat(self, msg: AgentMessage):
        self._threat_data = msg.payload

    async def _on_logistics(self, msg: AgentMessage):
        self._logistics_data = msg.payload

    async def _cycle(self):
        briefs = {}
        for drone in self.simulator.drones.values():
            did = drone.drone_id
            wx = self._weather_data.get(did, {})
            threat = self._threat_data.get(did, {})
            logis = self._logistics_data.get(did, {})

            # Composite scoring: weighted average of all domains
            wx_risk = wx.get("flight_risk", 0)
            threat_score = threat.get("threat_score", 0)
            logistics_critical = 80 if logis.get("logistics_status") == "critical" else 20 if logis.get("logistics_status") == "caution" else 0

            composite = int(wx_risk * 0.3 + threat_score * 0.4 + logistics_critical * 0.3)

            # Mission recommendation
            if composite > 70:
                recommendation = "ABORT"
                color = "critical"
            elif composite > 45:
                recommendation = "HOLD"
                color = "warning"
            elif composite > 25:
                recommendation = "GO_MITIGATIONS"
                color = "caution"
            else:
                recommendation = "GO"
                color = "nominal"

            briefs[did] = {
                "composite_risk": composite,
                "recommendation": recommendation,
                "color": color,
                "weather_risk": wx_risk,
                "threat_risk": threat_score,
                "logistics_risk": logistics_critical,
                "weather_advisory": wx.get("advisory", ""),
                "threat_advisory": threat.get("evasion_advisory", ""),
                "logistics_advisory": logis.get("advisory", ""),
                "weather_severity": wx.get("severity", "unknown"),
                "threat_level": threat.get("threat_level", "unknown"),
                "logistics_status": logis.get("logistics_status", "unknown"),
                "battery_pct": logis.get("battery_pct", 0),
                "minutes_remaining": logis.get("minutes_remaining", 0),
            }

        self._last_update = briefs
        await self.bus.publish(AgentMessage(
            source=self.NAME,
            msg_type=MessageType.COORDINATION_BRIEF,
            payload=briefs,
            priority=2 if any(b["recommendation"] == "ABORT" for b in briefs.values()) else 0,
        ))


# ─── Multi-Agent System ────────────────────────────────────────────────────────

class MultiAgentSystem:
    """Manages the lifecycle of all specialized agents and the coordination bus."""

    def __init__(self, simulator: DroneSimulator):
        self.bus = AgentBus()
        self.weather_agent = WeatherAgent(self.bus, simulator)
        self.threat_agent = ThreatAgent(self.bus, simulator)
        self.logistics_agent = LogisticsAgent(self.bus, simulator)
        self.coordinator = CoordinatorAgent(self.bus, simulator)
        self._tasks: list[asyncio.Task] = []

    async def start(self):
        logger.info("Multi-Agent System starting — 4 agents")
        self._tasks = [
            asyncio.create_task(self.weather_agent.run()),
            asyncio.create_task(self.threat_agent.run()),
            asyncio.create_task(self.logistics_agent.run()),
            asyncio.create_task(self.coordinator.run()),
        ]

    def stop(self):
        self.weather_agent.stop()
        self.threat_agent.stop()
        self.logistics_agent.stop()
        self.coordinator.stop()
        for task in self._tasks:
            task.cancel()
        logger.info("Multi-Agent System stopped")

    def get_status(self) -> dict:
        return {
            "agents": {
                "weather": self.weather_agent.get_status(),
                "threat": self.threat_agent.get_status(),
                "logistics": self.logistics_agent.get_status(),
                "coordinator": self.coordinator.get_status(),
            },
            "bus_messages": self.bus.message_count,
        }

    def get_briefs(self) -> dict:
        return self.coordinator.last_update

    def get_all_assessments(self) -> dict:
        return {
            "weather": self.weather_agent.last_update,
            "threat": self.threat_agent.last_update,
            "logistics": self.logistics_agent.last_update,
            "coordination": self.coordinator.last_update,
        }

    def get_bus_history(self, msg_type: str | None = None, limit: int = 50) -> list[dict]:
        return self.bus.get_history(msg_type, limit)
