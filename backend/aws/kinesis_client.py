"""Amazon Kinesis Data Streams integration — real-time telemetry processing.

Replaces the in-memory TelemetryBuffer with a Kinesis-backed stream
processor capable of handling thousands of drones at scale.

Architecture:
 - Producer: Drone telemetry → Kinesis PutRecords (batched)
 - Consumer: Kinesis GetRecords → fan-out to subscribers
 - Hybrid mode: Kinesis for persistence + in-memory fan-out for WebSocket speed

Graceful fallback: uses in-memory buffer when Kinesis is unavailable.
"""

import asyncio
import json
import logging
import time
from collections import deque
from typing import Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from backend.config import config

logger = logging.getLogger(__name__)

_kinesis_client = None
_kinesis_available = False

STREAM_NAME = "drone-copilot-telemetry"


def _get_kinesis_client():
    """Return the singleton Kinesis client."""
    global _kinesis_client, _kinesis_available
    if _kinesis_client is None or not _kinesis_available:
        try:
            if _kinesis_client is None:
                _kinesis_client = boto3.client("kinesis", region_name=config.aws.region)
            # Verify stream exists
            _kinesis_client.describe_stream_summary(StreamName=STREAM_NAME)
            _kinesis_available = True
            logger.info("Kinesis connected — stream: %s", STREAM_NAME)
        except (BotoCoreError, ClientError, Exception) as e:
            logger.warning("Kinesis unavailable (using in-memory fallback): %s", e)
            _kinesis_available = False
    return _kinesis_client


def is_available() -> bool:
    """Check if Kinesis is available."""
    _get_kinesis_client()
    return _kinesis_available


def put_records(records: list[dict]) -> dict:
    """Put telemetry records into the Kinesis stream.

    Each record is partitioned by drone_id for ordered per-drone delivery.
    Returns {success_count, failure_count, kinesis_available}.
    """
    if not is_available():
        return {"success_count": 0, "failure_count": len(records), "kinesis_available": False}

    try:
        kinesis_records = []
        for rec in records:
            drone_id = rec.get("drone_id", "unknown")
            kinesis_records.append({
                "Data": json.dumps(rec, default=str).encode("utf-8"),
                "PartitionKey": drone_id,
            })

        # Kinesis supports max 500 records per PutRecords call
        results = {"success_count": 0, "failure_count": 0, "kinesis_available": True}
        for i in range(0, len(kinesis_records), 500):
            batch = kinesis_records[i:i + 500]
            resp = _kinesis_client.put_records(
                StreamName=STREAM_NAME,
                Records=batch,
            )
            failed = resp.get("FailedRecordCount", 0)
            results["success_count"] += len(batch) - failed
            results["failure_count"] += failed

        return results
    except (BotoCoreError, ClientError) as e:
        logger.error("Kinesis put_records failed: %s", e)
        return {"success_count": 0, "failure_count": len(records), "kinesis_available": True, "error": str(e)}


def get_shard_iterator(shard_id: str = "shardId-000000000000",
                       iterator_type: str = "LATEST") -> Optional[str]:
    """Get a shard iterator for consuming records."""
    if not is_available():
        return None
    try:
        resp = _kinesis_client.get_shard_iterator(
            StreamName=STREAM_NAME,
            ShardId=shard_id,
            ShardIteratorType=iterator_type,
        )
        return resp.get("ShardIterator")
    except (BotoCoreError, ClientError) as e:
        logger.error("Kinesis get_shard_iterator failed: %s", e)
        return None


def get_records(shard_iterator: str, limit: int = 100) -> tuple[list[dict], Optional[str]]:
    """Get records from a shard iterator.

    Returns (records, next_shard_iterator).
    """
    if not is_available() or not shard_iterator:
        return [], None
    try:
        resp = _kinesis_client.get_records(
            ShardIterator=shard_iterator,
            Limit=limit,
        )
        records = []
        for rec in resp.get("Records", []):
            try:
                data = json.loads(rec["Data"])
                data["_kinesis_sequence"] = rec.get("SequenceNumber")
                data["_kinesis_timestamp"] = rec.get("ApproximateArrivalTimestamp", "")
                records.append(data)
            except (json.JSONDecodeError, KeyError):
                pass
        return records, resp.get("NextShardIterator")
    except (BotoCoreError, ClientError) as e:
        logger.error("Kinesis get_records failed: %s", e)
        return [], None


def get_stream_info() -> dict:
    """Get Kinesis stream information."""
    if not is_available():
        return {"available": False, "stream_name": STREAM_NAME}
    try:
        resp = _kinesis_client.describe_stream_summary(StreamName=STREAM_NAME)
        summary = resp.get("StreamDescriptionSummary", {})
        return {
            "available": True,
            "stream_name": STREAM_NAME,
            "status": summary.get("StreamStatus", "UNKNOWN"),
            "shard_count": summary.get("OpenShardCount", 0),
            "retention_hours": summary.get("RetentionPeriodHours", 0),
        }
    except (BotoCoreError, ClientError) as e:
        return {"available": False, "stream_name": STREAM_NAME, "error": str(e)}


class KinesisEnhancedBuffer:
    """Hybrid telemetry buffer: Kinesis persistence + in-memory fan-out.

    Drops-in as a replacement for the original TelemetryBuffer.
    When Kinesis is available, records are also persisted to the stream.
    The in-memory buffer continues to serve local WebSocket subscribers
    with sub-millisecond latency.
    """

    def __init__(self, max_size: int = 10_000):
        self._buffer: deque[dict] = deque(maxlen=max_size)
        self._subscribers: list[asyncio.Queue] = []
        self._kinesis_stats = {"records_sent": 0, "records_failed": 0}

    async def ingest(self, records: list[dict]) -> int:
        """Ingest telemetry: write to in-memory buffer + Kinesis (if available)."""
        for record in records:
            self._buffer.append(record)
            for q in list(self._subscribers):
                try:
                    q.put_nowait(record)
                except asyncio.QueueFull:
                    pass

        # Async Kinesis write (non-blocking)
        if is_available() and records:
            try:
                result = await asyncio.to_thread(put_records, records)
                self._kinesis_stats["records_sent"] += result.get("success_count", 0)
                self._kinesis_stats["records_failed"] += result.get("failure_count", 0)
            except Exception as e:
                logger.debug("Kinesis background write failed: %s", e)

        return len(records)

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue):
        try:
            self._subscribers.remove(q)
        except ValueError:
            pass

    def get_latest(self, n: int = 50) -> list[dict]:
        items = list(self._buffer)
        return items[-n:]

    def get_latest_by_drone(self) -> dict[str, dict]:
        latest: dict[str, dict] = {}
        for rec in self._buffer:
            latest[rec.get("drone_id", "unknown")] = rec
        return latest

    def get_kinesis_stats(self) -> dict:
        return {
            **self._kinesis_stats,
            "kinesis_available": is_available(),
            "stream_info": get_stream_info(),
            "buffer_size": len(self._buffer),
            "subscriber_count": len(self._subscribers),
        }


def get_status() -> dict:
    """Return Kinesis integration status."""
    return {
        "available": is_available(),
        "stream_name": STREAM_NAME,
        "region": config.aws.region,
    }
