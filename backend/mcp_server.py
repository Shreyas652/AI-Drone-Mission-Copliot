"""MCP (Model Context Protocol) Server for the AI Drone Mission Copilot.

Exposes drone operations, risk analysis, weather intelligence, and mission
planning as MCP tools that LLMs can invoke autonomously. This turns the
entire platform into an AI-native service discoverable by any MCP client.

Protocol: JSON-RPC 2.0 over stdin/stdout (standard MCP transport).
"""

import asyncio
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

import httpx

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger("mcp-server")

API_BASE = "http://localhost:8000"

# ─── Tool Definitions ──────────────────────────────────────────────────────────

TOOLS = [
    {
        "name": "get_drone_status",
        "description": "Get real-time status of all active UAV drones including position, altitude, speed, battery, heading, and anomaly alerts. Returns an array of drone telemetry objects.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "assess_mission_risk",
        "description": "Perform a comprehensive risk assessment for a drone at a specific location. Returns risk score (0-100), threat level, weather conditions, terrain analysis, and nearby radar threats. Use 'quick' mode for instant rule-based scoring or 'ai' mode for Amazon Nova deep analysis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lat": {"type": "number", "description": "Latitude of the assessment point"},
                "lon": {"type": "number", "description": "Longitude of the assessment point"},
                "altitude": {"type": "number", "description": "Flight altitude in meters (50-5000)", "default": 300},
                "speed": {"type": "number", "description": "Airspeed in km/h", "default": 50},
                "battery": {"type": "number", "description": "Battery level percentage (0-100)", "default": 85},
                "drone_id": {"type": "string", "description": "Drone identifier", "default": "UAV-MCP"},
                "mode": {"type": "string", "enum": ["quick", "ai"], "description": "Assessment mode: 'quick' for rule-based, 'ai' for Nova deep analysis", "default": "quick"},
            },
            "required": ["lat", "lon"],
        },
    },
    {
        "name": "create_mission",
        "description": "Create a new UAV mission with origin and destination coordinates. Returns a mission ID and initial status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Mission name/codename"},
                "drone_id": {"type": "string", "description": "Drone to assign"},
                "origin_lat": {"type": "number", "description": "Origin latitude"},
                "origin_lon": {"type": "number", "description": "Origin longitude"},
                "dest_lat": {"type": "number", "description": "Destination latitude"},
                "dest_lon": {"type": "number", "description": "Destination longitude"},
                "altitude": {"type": "number", "description": "Cruise altitude in meters", "default": 300},
                "priority": {"type": "string", "enum": ["low", "medium", "high", "critical"], "default": "medium"},
            },
            "required": ["name", "drone_id", "origin_lat", "origin_lon", "dest_lat", "dest_lon"],
        },
    },
    {
        "name": "get_weather",
        "description": "Get current weather conditions at a specific location including temperature, wind speed/direction, cloud cover, humidity, precipitation, and weather description.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lat": {"type": "number", "description": "Latitude"},
                "lon": {"type": "number", "description": "Longitude"},
            },
            "required": ["lat", "lon"],
        },
    },
    {
        "name": "get_wind_grid",
        "description": "Get a grid of wind data across a geographic area for visualization or route planning. Returns wind speed, direction, gusts, temperature, and precipitation at each grid point.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "lat_min": {"type": "number", "description": "Southern boundary latitude"},
                "lat_max": {"type": "number", "description": "Northern boundary latitude"},
                "lon_min": {"type": "number", "description": "Western boundary longitude"},
                "lon_max": {"type": "number", "description": "Eastern boundary longitude"},
                "step": {"type": "number", "description": "Grid spacing in degrees", "default": 0.5},
            },
            "required": ["lat_min", "lat_max", "lon_min", "lon_max"],
        },
    },
    {
        "name": "query_knowledge_base",
        "description": "Query the military doctrine knowledge base using RAG (Retrieval-Augmented Generation). Searches vectorized military documents and returns AI-synthesized answers grounded in doctrine. Topics include UAV operations, SIGINT, threat assessment, ISR procedures, and rules of engagement.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "Natural language question about military doctrine or UAV operations"},
                "top_k": {"type": "integer", "description": "Number of source chunks to retrieve", "default": 4},
            },
            "required": ["question"],
        },
    },
    {
        "name": "get_agent_status",
        "description": "Get the current status of the autonomous OODA Loop Agent including its phase (OBSERVE/ORIENT/DECIDE/ACT), cycle count, latest decisions for each drone, and recent alerts.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "get_agent_decisions",
        "description": "Get the latest autonomous decision for each active drone from the OODA agent. Returns action type (GO/HOLD/ABORT/ESCALATE), severity, risk score, and detailed reasoning chain.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "simulate_scenarios",
        "description": "Run AI-powered what-if scenario simulation for a mission. Analyzes best-case, worst-case, and most-likely outcomes with probability estimates and recommended contingencies.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mission_name": {"type": "string", "description": "Name of the scenario"},
                "origin_lat": {"type": "number"},
                "origin_lon": {"type": "number"},
                "dest_lat": {"type": "number"},
                "dest_lon": {"type": "number"},
                "altitude": {"type": "number", "default": 300},
                "priority": {"type": "string", "default": "medium"},
            },
            "required": ["mission_name", "origin_lat", "origin_lon", "dest_lat", "dest_lon"],
        },
    },
    {
        "name": "recommend_route",
        "description": "Get AI-recommended optimal flight route between two points considering weather, terrain, and threat zones. Returns waypoints, estimated time, distance, and risk level.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "origin_lat": {"type": "number"},
                "origin_lon": {"type": "number"},
                "dest_lat": {"type": "number"},
                "dest_lon": {"type": "number"},
                "altitude": {"type": "number", "default": 300},
                "priority": {"type": "string", "enum": ["low", "medium", "high", "critical"], "default": "medium"},
            },
            "required": ["origin_lat", "origin_lon", "dest_lat", "dest_lon"],
        },
    },
]

# ─── Tool Execution ────────────────────────────────────────────────────────────

async def execute_tool(name: str, arguments: dict[str, Any]) -> str:
    """Execute an MCP tool by calling the backend API and returning formatted results."""
    async with httpx.AsyncClient(base_url=API_BASE, timeout=30.0) as client:
        if name == "get_drone_status":
            r = await client.get("/api/drones/status")
            data = r.json()
            drones = data.get("drones", [])
            if not drones:
                return "No active drones detected."
            lines = [f"## Active Drones ({len(drones)})\n"]
            for d in drones:
                lines.append(
                    f"- **{d['drone_id']}** | Pos: {d['lat']:.4f}, {d['lon']:.4f} | "
                    f"Alt: {d.get('altitude', 0):.0f}m | Spd: {d.get('speed', 0):.0f} km/h | "
                    f"Bat: {d.get('battery', 0):.0f}% | Hdg: {d.get('heading', 0):.0f}deg | "
                    f"Status: {d.get('status', 'unknown')}"
                )
                if d.get("anomalies"):
                    lines.append(f"  - ANOMALIES: {', '.join(d['anomalies'])}")
            return "\n".join(lines)

        elif name == "assess_mission_risk":
            mode = arguments.get("mode", "quick")
            endpoint = "/api/risk/quick" if mode == "quick" else "/api/risk/ai"
            payload = {
                "lat": arguments["lat"],
                "lon": arguments["lon"],
                "altitude": arguments.get("altitude", 300),
                "speed": arguments.get("speed", 50),
                "battery": arguments.get("battery", 85),
                "drone_id": arguments.get("drone_id", "UAV-MCP"),
            }
            r = await client.post(endpoint, json=payload)
            data = r.json()
            risk = data.get("risk", data)
            weather = data.get("weather", {})
            terrain = data.get("terrain", {})
            lines = [
                f"## Risk Assessment ({mode.upper()} mode)\n",
                f"**Risk Score:** {risk.get('composite_risk', risk.get('risk_score', 'N/A'))}/100",
                f"**Threat Level:** {risk.get('risk_level', 'N/A')}",
                f"**Decision:** {risk.get('recommendation', risk.get('decision', 'N/A'))}",
            ]
            if risk.get("factors"):
                lines.append("\n### Risk Factors")
                for f in risk["factors"]:
                    lines.append(f"- {f}")
            if weather:
                lines.append(f"\n### Weather: {weather.get('condition', 'N/A')} | Wind: {weather.get('wind_speed', 0)} km/h | Vis: {weather.get('visibility', 'N/A')} km")
            if terrain:
                lines.append(f"### Terrain: {terrain.get('type', 'N/A')} | Elevation: {terrain.get('elevation', 0)}m")
            if risk.get("analysis"):
                lines.append(f"\n### AI Analysis\n{risk['analysis']}")
            return "\n".join(lines)

        elif name == "create_mission":
            payload = {
                "name": arguments["name"],
                "drone_id": arguments["drone_id"],
                "origin": {"lat": arguments["origin_lat"], "lon": arguments["origin_lon"]},
                "destination": {"lat": arguments["dest_lat"], "lon": arguments["dest_lon"]},
                "altitude": arguments.get("altitude", 300),
                "priority": arguments.get("priority", "medium"),
            }
            r = await client.post("/api/missions/create", json=payload)
            data = r.json()
            return f"## Mission Created\n\n**ID:** {data.get('mission_id')}\n**Name:** {data.get('name')}\n**Status:** {data.get('status')}\n**Priority:** {data.get('priority')}"

        elif name == "get_weather":
            r = await client.get("/api/weather/current", params={"lat": arguments["lat"], "lon": arguments["lon"]})
            data = r.json()
            if not data.get("available"):
                return "Weather data unavailable for this location."
            return (
                f"## Weather at {arguments['lat']:.2f}, {arguments['lon']:.2f}\n\n"
                f"**Temperature:** {data.get('temperature_c', 'N/A')}°C\n"
                f"**Condition:** {data.get('weather_description', 'N/A')}\n"
                f"**Wind:** {data.get('wind_speed_kmh', 0):.0f} km/h @ {data.get('wind_direction_deg', 0)}°\n"
                f"**Gusts:** {data.get('wind_gusts_kmh', 0):.0f} km/h\n"
                f"**Cloud Cover:** {data.get('cloud_cover_pct', 0)}%\n"
                f"**Humidity:** {data.get('humidity_pct', 0)}%\n"
                f"**Pressure:** {data.get('pressure_hpa', 0)} hPa\n"
                f"**Precipitation:** {data.get('precipitation_mm', 0)} mm"
            )

        elif name == "get_wind_grid":
            params = {k: arguments[k] for k in ["lat_min", "lat_max", "lon_min", "lon_max"]}
            params["step"] = arguments.get("step", 0.5)
            r = await client.get("/api/weather/wind-grid", params=params)
            data = r.json()
            return f"## Wind Grid ({data.get('point_count', 0)} points)\n\nBounds: {data.get('bounds')}\nStep: {data.get('step')}°\nSample: {json.dumps(data.get('grid', [])[:3], indent=2)}\n\n*{data.get('point_count', 0)} total grid points returned*"

        elif name == "query_knowledge_base":
            payload = {"question": arguments["question"], "top_k": arguments.get("top_k", 4)}
            r = await client.post("/api/rag/query", json=payload)
            data = r.json()
            lines = [f"## Knowledge Base Answer\n\n{data.get('answer', 'No answer generated.')}\n"]
            sources = data.get("sources", [])
            if sources:
                lines.append("### Sources")
                for s in sources[:5]:
                    lines.append(f"- [{s.get('document', 'doc')}] (score: {s.get('score', 0):.2f}): {s.get('text', '')[:120]}...")
            return "\n".join(lines)

        elif name == "get_agent_status":
            r = await client.get("/api/agent/status")
            data = r.json()
            lines = [
                f"## OODA Agent Status\n",
                f"**Phase:** {data.get('phase', 'N/A')}",
                f"**Running:** {data.get('running', False)}",
                f"**Cycle Count:** {data.get('cycle_count', 0)}",
                f"**Interval:** {data.get('interval_sec', 5)}s",
            ]
            decisions = data.get("latest_decisions", {})
            if decisions:
                lines.append("\n### Latest Decisions")
                for drone_id, dec in decisions.items():
                    lines.append(f"- **{drone_id}:** {dec.get('action')} ({dec.get('severity')}) | Risk: {dec.get('risk_score', 0)}")
            return "\n".join(lines)

        elif name == "get_agent_decisions":
            r = await client.get("/api/agent/decisions")
            data = r.json()
            decisions = data.get("decisions", {})
            if not decisions:
                return "No agent decisions available yet."
            lines = ["## OODA Agent Decisions\n"]
            for drone_id, dec in decisions.items():
                lines.append(
                    f"### {drone_id}\n"
                    f"- **Action:** {dec.get('action')}\n"
                    f"- **Severity:** {dec.get('severity')}\n"
                    f"- **Risk Score:** {dec.get('risk_score', 0)}/100\n"
                    f"- **Reasoning:** {dec.get('reasoning', 'N/A')}\n"
                )
            return "\n".join(lines)

        elif name == "simulate_scenarios":
            payload = {
                "name": arguments["mission_name"],
                "drone_id": "UAV-SIM",
                "origin": {"lat": arguments["origin_lat"], "lon": arguments["origin_lon"]},
                "destination": {"lat": arguments["dest_lat"], "lon": arguments["dest_lon"]},
                "altitude": arguments.get("altitude", 300),
                "priority": arguments.get("priority", "medium"),
            }
            r = await client.post("/api/missions/scenarios/simulate", json=payload)
            data = r.json()
            return f"## Scenario Simulation: {arguments['mission_name']}\n\n{json.dumps(data, indent=2)}"

        elif name == "recommend_route":
            payload = {
                "origin": {"lat": arguments["origin_lat"], "lon": arguments["origin_lon"]},
                "destination": {"lat": arguments["dest_lat"], "lon": arguments["dest_lon"]},
                "altitude": arguments.get("altitude", 300),
                "priority": arguments.get("priority", "medium"),
            }
            r = await client.post("/api/missions/route/recommend", json=payload)
            data = r.json()
            return f"## Route Recommendation\n\n{json.dumps(data, indent=2)}"

        else:
            return f"Unknown tool: {name}"

# ─── MCP Protocol Handler ──────────────────────────────────────────────────────

SERVER_INFO = {
    "name": "drone-mission-copilot",
    "version": "1.0.0",
    "description": "AI Drone Mission Risk & Intelligence Copilot — MCP Server exposing UAV operations, risk analysis, weather, RAG knowledge base, and autonomous OODA agent decisions.",
}

CAPABILITIES = {
    "tools": {"listChanged": False},
}


async def handle_request(request: dict) -> dict | None:
    """Process a single JSON-RPC 2.0 request and return the response."""
    method = request.get("method")
    req_id = request.get("id")
    params = request.get("params", {})

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "serverInfo": SERVER_INFO,
                "capabilities": CAPABILITIES,
            },
        }

    elif method == "notifications/initialized":
        logger.info("MCP client initialized")
        return None  # Notification, no response

    elif method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": TOOLS},
        }

    elif method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        logger.info("Tool call: %s(%s)", tool_name, json.dumps(arguments)[:200])
        try:
            result_text = await execute_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": result_text}],
                    "isError": False,
                },
            }
        except Exception as exc:
            logger.error("Tool execution error: %s", exc)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error executing {tool_name}: {exc}"}],
                    "isError": True,
                },
            }

    elif method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    else:
        # Unknown method — return error for requests (with id), ignore notifications
        if req_id is not None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        return None


async def main():
    """Main MCP server loop — reads JSON-RPC from stdin, writes to stdout."""
    logger.info("MCP Server starting — drone-mission-copilot v1.0.0")
    reader = asyncio.StreamReader()
    protocol = asyncio.StreamReaderProtocol(reader)
    await asyncio.get_event_loop().connect_read_pipe(lambda: protocol, sys.stdin.buffer)

    writer_transport, writer_protocol = await asyncio.get_event_loop().connect_write_pipe(
        asyncio.streams.FlowControlMixin, sys.stdout.buffer
    )
    writer = asyncio.StreamWriter(writer_transport, writer_protocol, reader, asyncio.get_event_loop())

    logger.info("MCP Server ready — listening on stdin/stdout")

    while True:
        try:
            line = await reader.readline()
            if not line:
                logger.info("stdin closed, shutting down")
                break
            line = line.strip()
            if not line:
                continue
            request = json.loads(line)
            response = await handle_request(request)
            if response is not None:
                out = json.dumps(response) + "\n"
                writer.write(out.encode())
                await writer.drain()
        except json.JSONDecodeError as e:
            logger.warning("Invalid JSON: %s", e)
        except Exception as e:
            logger.error("Unexpected error: %s", e)


if __name__ == "__main__":
    asyncio.run(main())
