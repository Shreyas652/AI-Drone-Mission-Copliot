"""AWS Services API router — unified status and management endpoints.

Exposes:
 - GET /api/aws/status — aggregate status of all AWS integrations
 - GET /api/aws/s3/status — S3 status
 - GET /api/aws/s3/objects — list objects in S3 bucket
 - GET /api/aws/dynamodb/status — DynamoDB status
 - GET /api/aws/dynamodb/decisions — query persisted decisions
 - GET /api/aws/dynamodb/alerts — query persisted alerts
 - GET /api/aws/kinesis/status — Kinesis stream status
 - GET /api/aws/iot/status — IoT Core status
 - GET /api/aws/iot/fleet — list drone fleet
 - GET /api/aws/iot/shadow/{drone_id} — get device shadow
 - POST /api/aws/iot/command/{drone_id} — send command to drone
"""

import logging

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.aws import dynamodb_client, iot_core_client, kinesis_client, s3_client

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/aws", tags=["aws-services"])


# ─── Aggregate Status ────────────────────────────────────────────────

@router.get("/status")
async def get_aws_status():
    """Get the status of all AWS service integrations."""
    return {
        "s3": s3_client.get_status(),
        "dynamodb": dynamodb_client.get_status(),
        "kinesis": kinesis_client.get_status(),
        "iot_core": iot_core_client.get_status(),
        "services_available": sum([
            s3_client.is_available(),
            dynamodb_client.is_available(),
            kinesis_client.is_available(),
            iot_core_client.is_available(),
        ]),
        "total_services": 4,
    }


# ─── S3 Endpoints ────────────────────────────────────────────────────

@router.get("/s3/status")
async def get_s3_status():
    return s3_client.get_status()


@router.get("/s3/objects")
async def list_s3_objects(prefix: str = "", limit: int = 50):
    """List objects in the S3 bucket under a given prefix."""
    objects = s3_client.list_objects(prefix, max_keys=limit)
    return {"objects": objects, "count": len(objects), "prefix": prefix}


@router.get("/s3/reports")
async def list_reports():
    """List archived mission reports in S3."""
    objects = s3_client.list_objects("reports/", max_keys=50)
    return {"reports": objects, "count": len(objects)}


@router.get("/s3/video-frames")
async def list_video_frames(session_id: str = ""):
    """List archived video frames in S3."""
    prefix = f"video-frames/{session_id}" if session_id else "video-frames/"
    objects = s3_client.list_objects(prefix, max_keys=100)
    return {"frames": objects, "count": len(objects)}


# ─── DynamoDB Endpoints ──────────────────────────────────────────────

@router.get("/dynamodb/status")
async def get_dynamodb_status():
    return dynamodb_client.get_status()


@router.get("/dynamodb/decisions")
async def get_persisted_decisions(drone_id: str = "", limit: int = 50):
    """Query persisted OODA/command decisions from DynamoDB."""
    if drone_id:
        decisions = dynamodb_client.query_decisions(drone_id, limit)
    else:
        decisions = []
        # Query for known drones
        for did in ["UAV-ALPHA", "UAV-BRAVO", "UAV-CHARLIE"]:
            decisions.extend(dynamodb_client.query_decisions(did, limit // 3))
    return {"decisions": decisions, "count": len(decisions), "source": "dynamodb"}


@router.get("/dynamodb/alerts")
async def get_persisted_alerts(limit: int = 50):
    """Query persisted command alerts from DynamoDB."""
    alerts = dynamodb_client.query_alerts(limit)
    return {"alerts": alerts, "count": len(alerts), "source": "dynamodb"}


# ─── Kinesis Endpoints ───────────────────────────────────────────────

@router.get("/kinesis/status")
async def get_kinesis_status():
    return kinesis_client.get_status()


@router.get("/kinesis/stream-info")
async def get_kinesis_stream_info():
    """Get Kinesis stream details."""
    return kinesis_client.get_stream_info()


# ─── IoT Core Endpoints ──────────────────────────────────────────────

@router.get("/iot/status")
async def get_iot_status():
    return iot_core_client.get_status()


@router.get("/iot/fleet")
async def get_iot_fleet():
    """List all registered drone things in IoT Core."""
    fleet = iot_core_client.list_fleet()
    return {"fleet": fleet, "count": len(fleet)}


@router.get("/iot/shadow/{drone_id}")
async def get_drone_shadow(drone_id: str):
    """Get the device shadow for a specific drone."""
    shadow = iot_core_client.get_shadow(drone_id)
    return {"drone_id": drone_id, "shadow": shadow}


class DroneCommand(BaseModel):
    action: str = Field(..., description="Command action: RTB, HOLD, PROCEED, ABORT, REPOSITION")
    target_lat: float | None = None
    target_lon: float | None = None
    target_altitude: float | None = None
    mission_mode: str | None = None
    parameters: dict = Field(default_factory=dict)


@router.post("/iot/command/{drone_id}")
async def send_drone_command(drone_id: str, command: DroneCommand):
    """Send a command to a drone via IoT Core MQTT."""
    cmd_dict = command.model_dump(exclude_none=True)
    shadow = iot_core_client.set_desired_state(drone_id, cmd_dict)
    published = iot_core_client.publish_command(drone_id, cmd_dict)
    return {
        "drone_id": drone_id,
        "command": cmd_dict,
        "shadow_updated": True,
        "mqtt_published": published,
        "iot_available": iot_core_client.is_available(),
    }


@router.post("/iot/fleet-command")
async def send_fleet_command(command: DroneCommand):
    """Broadcast a command to all drones."""
    cmd_dict = command.model_dump(exclude_none=True)
    result = iot_core_client.publish_fleet_command(cmd_dict)
    return {"command": cmd_dict, **result}


@router.get("/iot/commands")
async def get_command_history(drone_id: str = "", limit: int = 50):
    """Get IoT command history."""
    history = iot_core_client.get_command_history(drone_id or None, limit)
    return {"commands": history, "count": len(history)}
