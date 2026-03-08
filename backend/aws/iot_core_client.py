"""AWS IoT Core integration — MQTT-based real drone connectivity.

Provides:
 - Device shadow management (desired/reported state per drone)
 - MQTT message publishing for drone commands
 - Telemetry ingestion via IoT topics
 - Fleet-wide device registry

Architecture:
 - Each drone is an IoT "thing" with a device shadow
 - Shadow: {reported: {lat, lon, alt, battery, status}, desired: {target, command}}
 - Commands published to: drones/{drone_id}/command
 - Telemetry received on: drones/{drone_id}/telemetry

Graceful fallback: uses in-memory shadow store when IoT Core is unavailable.
"""

import json
import logging
import time
import uuid
from typing import Any, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from backend.config import config

logger = logging.getLogger(__name__)

_iot_client = None
_iot_data_client = None
_iot_available = False

# In-memory shadow store (fallback when IoT Core unavailable)
_shadow_store: dict[str, dict] = {}
_command_history: list[dict] = []

THING_TYPE = "MilitaryDrone"
POLICY_NAME = "drone-copilot-iot-policy"


def _get_iot_clients():
    """Initialize IoT control plane + data plane clients."""
    global _iot_client, _iot_data_client, _iot_available
    if _iot_client is None:
        try:
            _iot_client = boto3.client("iot", region_name=config.aws.region)
            _iot_data_client = boto3.client("iot-data", region_name=config.aws.region)
            # Quick check: describe endpoint
            _iot_client.describe_endpoint(endpointType="iot:Data-ATS")
            _iot_available = True
            logger.info("IoT Core connected — region: %s", config.aws.region)
        except (BotoCoreError, ClientError, Exception) as e:
            logger.warning("IoT Core unavailable (using in-memory shadows): %s", e)
            _iot_available = False
    return _iot_client, _iot_data_client


def is_available() -> bool:
    """Check if IoT Core is available."""
    _get_iot_clients()
    return _iot_available


# ─── Device Shadow Management ────────────────────────────────────────

def update_shadow(drone_id: str, reported_state: dict) -> dict:
    """Update the reported state of a drone's device shadow.

    This is called when a drone reports its telemetry.
    Returns the updated shadow document.
    """
    _get_iot_clients()

    shadow_doc = {
        "state": {
            "reported": {
                "drone_id": drone_id,
                "timestamp": time.time(),
                **reported_state,
            }
        }
    }

    if _iot_available:
        try:
            _iot_data_client.update_thing_shadow(
                thingName=drone_id,
                payload=json.dumps(shadow_doc).encode(),
            )
            logger.debug("IoT shadow updated: %s", drone_id)
        except ClientError as e:
            # Thing might not exist yet — create it
            if e.response["Error"]["Code"] == "ResourceNotFoundException":
                _register_thing(drone_id)
                try:
                    _iot_data_client.update_thing_shadow(
                        thingName=drone_id,
                        payload=json.dumps(shadow_doc).encode(),
                    )
                except (BotoCoreError, ClientError) as e2:
                    logger.error("IoT shadow update retry failed for %s: %s", drone_id, e2)
            else:
                logger.error("IoT shadow update failed for %s: %s", drone_id, e)
        except BotoCoreError as e:
            logger.error("IoT shadow update failed for %s: %s", drone_id, e)

    # Always update local shadow store (for fast reads + fallback)
    if drone_id not in _shadow_store:
        _shadow_store[drone_id] = {"reported": {}, "desired": {}, "metadata": {}}
    _shadow_store[drone_id]["reported"] = shadow_doc["state"]["reported"]
    _shadow_store[drone_id]["metadata"]["last_updated"] = time.time()

    return _shadow_store[drone_id]


def get_shadow(drone_id: str) -> Optional[dict]:
    """Get the device shadow for a drone."""
    _get_iot_clients()

    if _iot_available:
        try:
            resp = _iot_data_client.get_thing_shadow(thingName=drone_id)
            payload = json.loads(resp["payload"].read())
            state = payload.get("state", {})
            # Merge with local store
            _shadow_store[drone_id] = {
                "reported": state.get("reported", {}),
                "desired": state.get("desired", {}),
                "delta": state.get("delta", {}),
                "metadata": payload.get("metadata", {}),
            }
            return _shadow_store[drone_id]
        except (BotoCoreError, ClientError) as e:
            logger.debug("IoT get_shadow fallback for %s: %s", drone_id, e)

    # Fallback to local shadow store
    return _shadow_store.get(drone_id)


def set_desired_state(drone_id: str, desired_state: dict) -> dict:
    """Set the desired state for a drone (command from operator).

    The drone reads this via its shadow and acts accordingly.
    Example desired states:
     - {"command": "RTB"}  — Return to base
     - {"command": "HOLD"} — Hold position
     - {"target": {"lat": 33.5, "lon": -112.0, "altitude": 400}}
     - {"mission_mode": "ISR", "waypoints": [...]}
    """
    _get_iot_clients()

    shadow_doc = {
        "state": {
            "desired": {
                "drone_id": drone_id,
                "command_id": uuid.uuid4().hex[:8],
                "timestamp": time.time(),
                **desired_state,
            }
        }
    }

    if _iot_available:
        try:
            _iot_data_client.update_thing_shadow(
                thingName=drone_id,
                payload=json.dumps(shadow_doc).encode(),
            )
        except (BotoCoreError, ClientError) as e:
            logger.error("IoT set desired state failed for %s: %s", drone_id, e)

    # Update local store
    if drone_id not in _shadow_store:
        _shadow_store[drone_id] = {"reported": {}, "desired": {}, "metadata": {}}
    _shadow_store[drone_id]["desired"] = shadow_doc["state"]["desired"]

    # Log command
    cmd = {
        "drone_id": drone_id,
        "command": desired_state,
        "timestamp": time.time(),
        "source": "iot_core" if _iot_available else "local",
    }
    _command_history.append(cmd)
    if len(_command_history) > 500:
        _command_history.pop(0)

    return _shadow_store[drone_id]


# ─── MQTT Publishing ─────────────────────────────────────────────────

def publish_command(drone_id: str, command: dict) -> bool:
    """Publish a command to a drone's MQTT topic.

    Topic: drones/{drone_id}/command
    """
    _get_iot_clients()

    payload = json.dumps({
        "command_id": uuid.uuid4().hex[:8],
        "drone_id": drone_id,
        "timestamp": time.time(),
        **command,
    })

    if _iot_available:
        try:
            _iot_data_client.publish(
                topic=f"drones/{drone_id}/command",
                qos=1,
                payload=payload.encode(),
            )
            logger.info("IoT command published to %s: %s", drone_id, command.get("action", "unknown"))
            return True
        except (BotoCoreError, ClientError) as e:
            logger.error("IoT publish failed for %s: %s", drone_id, e)
            return False

    # Fallback: log locally
    logger.info("IoT command (local): %s → %s", drone_id, command.get("action", "unknown"))
    return False


def publish_fleet_command(command: dict, drone_ids: Optional[list[str]] = None) -> dict:
    """Publish a command to multiple drones or the entire fleet.

    Topic: drones/fleet/command (broadcast) or per-drone topics.
    """
    _get_iot_clients()
    results = {"sent": 0, "failed": 0, "drones": []}

    if drone_ids is None:
        drone_ids = list(_shadow_store.keys())

    for drone_id in drone_ids:
        success = publish_command(drone_id, command)
        if success:
            results["sent"] += 1
        else:
            results["failed"] += 1
        results["drones"].append({"drone_id": drone_id, "delivered": success})

    return results


# ─── Thing Registry ───────────────────────────────────────────────────

def _register_thing(drone_id: str):
    """Register a new IoT thing for a drone."""
    if not _iot_available:
        return
    try:
        _iot_client.create_thing(
            thingName=drone_id,
            thingTypeName=THING_TYPE,
            attributePayload={
                "attributes": {
                    "platform": "UAV",
                    "registered_at": str(int(time.time())),
                }
            },
        )
        logger.info("IoT thing registered: %s", drone_id)
    except ClientError as e:
        if e.response["Error"]["Code"] != "ResourceAlreadyExistsException":
            logger.error("IoT thing registration failed for %s: %s", drone_id, e)


def list_fleet() -> list[dict]:
    """List all registered drone things."""
    _get_iot_clients()

    if _iot_available:
        try:
            resp = _iot_client.list_things(thingTypeName=THING_TYPE, maxResults=100)
            things = resp.get("things", [])
            return [
                {
                    "drone_id": t["thingName"],
                    "attributes": t.get("attributes", {}),
                    "shadow": _shadow_store.get(t["thingName"], {}),
                }
                for t in things
            ]
        except (BotoCoreError, ClientError) as e:
            logger.error("IoT list_things failed: %s", e)

    # Fallback: return local shadow store
    return [
        {"drone_id": did, "attributes": {}, "shadow": shadow}
        for did, shadow in _shadow_store.items()
    ]


# ─── Status & History ────────────────────────────────────────────────

def get_command_history(drone_id: Optional[str] = None, limit: int = 50) -> list[dict]:
    """Get recent command history."""
    cmds = _command_history
    if drone_id:
        cmds = [c for c in cmds if c.get("drone_id") == drone_id]
    return cmds[-limit:]


def get_status() -> dict:
    """Return IoT Core integration status."""
    _get_iot_clients()
    return {
        "available": _iot_available,
        "fleet_size": len(_shadow_store),
        "active_shadows": len([s for s in _shadow_store.values()
                               if s.get("reported", {}).get("status") == "active"]),
        "total_commands": len(_command_history),
        "region": config.aws.region,
    }
