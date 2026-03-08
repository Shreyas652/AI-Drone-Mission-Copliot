"""Amazon DynamoDB integration — persistent storage for mission data.

Persists:
 - OODA agent decisions (action history, audit trail)
 - Command Center alerts (NATO precedence alerts)
 - Command decisions (drone-level command actions)
 - Drone telemetry snapshots (time-series data)

Tables (auto-created if credentials available):
 - drone-copilot-decisions: OODA + command decisions
 - drone-copilot-alerts: Command alerts
 - drone-copilot-telemetry: Telemetry snapshots

Graceful fallback: logs to in-memory deques when DynamoDB is unavailable.
"""

import logging
import time
import uuid
from decimal import Decimal
from typing import Any, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from backend.config import config

logger = logging.getLogger(__name__)

_dynamodb = None
_dynamodb_available = False
_tables_verified = False

# Table names
TABLE_DECISIONS = "drone-copilot-decisions"
TABLE_ALERTS = "drone-copilot-alerts"
TABLE_TELEMETRY = "drone-copilot-telemetry"


def _float_to_decimal(obj):
    """Convert floats to Decimal for DynamoDB compatibility."""
    if isinstance(obj, float):
        return Decimal(str(round(obj, 6)))
    if isinstance(obj, dict):
        return {k: _float_to_decimal(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_float_to_decimal(i) for i in obj]
    return obj


def _decimal_to_float(obj):
    """Convert Decimal back to float for JSON responses."""
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _decimal_to_float(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_decimal_to_float(i) for i in obj]
    return obj


def _get_dynamodb():
    """Return the singleton DynamoDB resource."""
    global _dynamodb, _dynamodb_available
    if _dynamodb is None or not _dynamodb_available:
        try:
            if _dynamodb is None:
                _dynamodb = boto3.resource("dynamodb", region_name=config.aws.region)
            # Quick check: list tables to verify credentials
            client = _dynamodb.meta.client
            client.list_tables(Limit=1)
            _dynamodb_available = True
            logger.info("DynamoDB connected — region: %s", config.aws.region)
        except (BotoCoreError, ClientError, Exception) as e:
            logger.warning("DynamoDB unavailable (using in-memory fallback): %s", e)
            _dynamodb_available = False
    return _dynamodb


def _ensure_tables():
    """Create tables if they don't exist. Called once on first write."""
    global _tables_verified
    if _tables_verified or not _dynamodb_available:
        return

    client = _dynamodb.meta.client
    existing = client.list_tables().get("TableNames", [])

    table_defs = [
        {
            "name": TABLE_DECISIONS,
            "keys": [
                {"AttributeName": "drone_id", "KeyType": "HASH"},
                {"AttributeName": "timestamp", "KeyType": "RANGE"},
            ],
            "attrs": [
                {"AttributeName": "drone_id", "AttributeType": "S"},
                {"AttributeName": "timestamp", "AttributeType": "N"},
            ],
        },
        {
            "name": TABLE_ALERTS,
            "keys": [
                {"AttributeName": "alert_id", "KeyType": "HASH"},
                {"AttributeName": "timestamp", "KeyType": "RANGE"},
            ],
            "attrs": [
                {"AttributeName": "alert_id", "AttributeType": "S"},
                {"AttributeName": "timestamp", "AttributeType": "N"},
            ],
        },
        {
            "name": TABLE_TELEMETRY,
            "keys": [
                {"AttributeName": "drone_id", "KeyType": "HASH"},
                {"AttributeName": "timestamp", "KeyType": "RANGE"},
            ],
            "attrs": [
                {"AttributeName": "drone_id", "AttributeType": "S"},
                {"AttributeName": "timestamp", "AttributeType": "N"},
            ],
        },
    ]

    for tdef in table_defs:
        if tdef["name"] not in existing:
            try:
                client.create_table(
                    TableName=tdef["name"],
                    KeySchema=tdef["keys"],
                    AttributeDefinitions=tdef["attrs"],
                    BillingMode="PAY_PER_REQUEST",
                )
                logger.info("DynamoDB table created: %s", tdef["name"])
            except ClientError as e:
                if e.response["Error"]["Code"] != "ResourceInUseException":
                    logger.error("Failed to create table %s: %s", tdef["name"], e)

    _tables_verified = True


def is_available() -> bool:
    """Check if DynamoDB is available."""
    _get_dynamodb()
    return _dynamodb_available


def put_decision(decision: dict) -> bool:
    """Persist an OODA or command decision.

    Returns True if written to DynamoDB, False if fallback/unavailable.
    """
    if not is_available():
        return False
    _ensure_tables()
    try:
        table = _dynamodb.Table(TABLE_DECISIONS)
        item = _float_to_decimal({
            "drone_id": decision.get("drone_id", "UNKNOWN"),
            "timestamp": Decimal(str(round(decision.get("timestamp", time.time()), 3))),
            "decision_id": decision.get("decision_id", decision.get("action_id", uuid.uuid4().hex[:12])),
            "action_type": decision.get("action_type", ""),
            "severity": decision.get("severity", "info"),
            "risk_score": decision.get("risk_score", 0),
            "reasoning": decision.get("reasoning", ""),
            "threat_factors": decision.get("threat_factors", []),
            "source": decision.get("source", "ooda_agent"),
            "precedence": decision.get("precedence", ""),
            "ttl": int(time.time()) + 86400 * 30,  # 30-day TTL
        })
        table.put_item(Item=item)
        return True
    except (BotoCoreError, ClientError) as e:
        logger.error("DynamoDB put_decision failed: %s", e)
        return False


def put_alert(alert: dict) -> bool:
    """Persist a command alert."""
    if not is_available():
        return False
    _ensure_tables()
    try:
        table = _dynamodb.Table(TABLE_ALERTS)
        item = _float_to_decimal({
            "alert_id": alert.get("alert_id", f"CMD-{uuid.uuid4().hex[:8].upper()}"),
            "timestamp": Decimal(str(round(alert.get("timestamp", time.time()), 3))),
            "precedence": alert.get("precedence", "ROUTINE"),
            "drone_id": alert.get("drone_id", ""),
            "title": alert.get("title", ""),
            "detail": alert.get("detail", ""),
            "risk_score": alert.get("risk_score", 0),
            "ai_recommendation": alert.get("ai_recommendation", ""),
            "source": alert.get("source", "COMMAND_AI"),
            "acknowledged": alert.get("acknowledged", False),
            "ttl": int(time.time()) + 86400 * 90,  # 90-day TTL
        })
        table.put_item(Item=item)
        return True
    except (BotoCoreError, ClientError) as e:
        logger.error("DynamoDB put_alert failed: %s", e)
        return False


def put_telemetry(telemetry: dict) -> bool:
    """Persist a telemetry snapshot."""
    if not is_available():
        return False
    _ensure_tables()
    try:
        table = _dynamodb.Table(TABLE_TELEMETRY)
        item = _float_to_decimal({
            "drone_id": telemetry.get("drone_id", "UNKNOWN"),
            "timestamp": Decimal(str(round(telemetry.get("timestamp", time.time()), 3))),
            "lat": telemetry.get("lat", 0),
            "lon": telemetry.get("lon", 0),
            "altitude": telemetry.get("altitude", 0),
            "speed": telemetry.get("speed", 0),
            "battery": telemetry.get("battery", 100),
            "status": telemetry.get("status", "active"),
            "ttl": int(time.time()) + 86400 * 7,  # 7-day TTL
        })
        table.put_item(Item=item)
        return True
    except (BotoCoreError, ClientError) as e:
        logger.error("DynamoDB put_telemetry failed: %s", e)
        return False


def query_decisions(drone_id: str, limit: int = 50) -> list[dict]:
    """Query recent decisions for a drone."""
    if not is_available():
        return []
    try:
        table = _dynamodb.Table(TABLE_DECISIONS)
        resp = table.query(
            KeyConditionExpression="drone_id = :did",
            ExpressionAttributeValues={":did": drone_id},
            ScanIndexForward=False,
            Limit=limit,
        )
        return [_decimal_to_float(item) for item in resp.get("Items", [])]
    except (BotoCoreError, ClientError) as e:
        logger.error("DynamoDB query_decisions failed: %s", e)
        return []


def query_alerts(limit: int = 50) -> list[dict]:
    """Scan recent alerts (unfiltered)."""
    if not is_available():
        return []
    try:
        table = _dynamodb.Table(TABLE_ALERTS)
        resp = table.scan(Limit=limit)
        items = [_decimal_to_float(item) for item in resp.get("Items", [])]
        items.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
        return items[:limit]
    except (BotoCoreError, ClientError) as e:
        logger.error("DynamoDB query_alerts failed: %s", e)
        return []


def get_status() -> dict:
    """Return DynamoDB integration status."""
    return {
        "available": is_available(),
        "tables": [TABLE_DECISIONS, TABLE_ALERTS, TABLE_TELEMETRY],
        "region": config.aws.region,
    }
