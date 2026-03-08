"""MCP (Model Context Protocol) API router.

Exposes MCP tool registry and invocation via REST endpoints,
complementing the stdin/stdout MCP server for web clients.
"""

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.mcp_server import TOOLS, SERVER_INFO, execute_tool

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/mcp", tags=["mcp"])

# Build a lookup for tool schemas
_TOOL_SCHEMAS: dict[str, dict] = {t["name"]: t.get("inputSchema", {}) for t in TOOLS}


def _validate_tool_arguments(name: str, arguments: dict[str, Any]) -> list[str]:
    """Validate arguments against the tool's inputSchema. Returns list of errors."""
    schema = _TOOL_SCHEMAS.get(name)
    if not schema:
        return []

    errors: list[str] = []
    properties = schema.get("properties", {})
    required = set(schema.get("required", []))

    # Check required fields
    for field in required:
        if field not in arguments:
            errors.append(f"Missing required argument: '{field}'")

    # Check types and reject unknown keys
    for key, value in arguments.items():
        if key not in properties:
            errors.append(f"Unknown argument: '{key}'")
            continue
        expected_type = properties[key].get("type")
        if expected_type == "number" and not isinstance(value, (int, float)):
            errors.append(f"Argument '{key}' must be a number, got {type(value).__name__}")
        elif expected_type == "integer" and not isinstance(value, int):
            errors.append(f"Argument '{key}' must be an integer, got {type(value).__name__}")
        elif expected_type == "string" and not isinstance(value, str):
            errors.append(f"Argument '{key}' must be a string, got {type(value).__name__}")
        # Check enum constraints
        if "enum" in properties[key] and value not in properties[key]["enum"]:
            errors.append(f"Argument '{key}' must be one of {properties[key]['enum']}, got '{value}'")

    return errors


class ToolCallRequest(BaseModel):
    name: str
    arguments: dict[str, Any] = {}


@router.get("/info")
async def mcp_info():
    """Return MCP server info and capabilities."""
    return {
        "server": SERVER_INFO,
        "protocol_version": "2024-11-05",
        "transport": ["stdio", "rest"],
        "tool_count": len(TOOLS),
    }


@router.get("/tools")
async def list_tools():
    """List all available MCP tools with their schemas."""
    return {"tools": TOOLS}


@router.post("/call")
async def call_tool(req: ToolCallRequest):
    """Invoke an MCP tool and return the result."""
    valid_names = {t["name"] for t in TOOLS}
    if req.name not in valid_names:
        raise HTTPException(status_code=404, detail=f"Unknown tool: {req.name}")

    # Validate arguments against tool input schema
    validation_errors = _validate_tool_arguments(req.name, req.arguments)
    if validation_errors:
        raise HTTPException(status_code=422, detail={"validation_errors": validation_errors})

    try:
        result = await execute_tool(req.name, req.arguments)
        return {"tool": req.name, "result": result, "isError": False}
    except Exception as exc:
        logger.error("MCP tool call failed: %s — %s", req.name, exc)
        return {"tool": req.name, "result": str(exc), "isError": True}
