"""Data ingestion pipeline.

Handles buffering and processing of streaming drone telemetry.
In production this would use Amazon Kinesis; here we use an in-memory
async queue for the hackathon demo.
"""

import asyncio
import logging
from collections import deque
from typing import Any

logger = logging.getLogger(__name__)


class TelemetryBuffer:
    """Thread-safe async buffer for drone telemetry data.

    In production, replace with Amazon Kinesis Data Stream consumer.
    """

    def __init__(self, max_size: int = 10_000):
        self._buffer: deque[dict] = deque(maxlen=max_size)
        self._subscribers: list[asyncio.Queue] = []

    async def ingest(self, records: list[dict]) -> int:
        """Ingest a batch of telemetry records."""
        for record in records:
            self._buffer.append(record)
            # Fan out to all subscribers (snapshot to avoid mutation during iteration)
            for q in list(self._subscribers):
                try:
                    q.put_nowait(record)
                except asyncio.QueueFull:
                    pass  # subscriber too slow, drop oldest
        return len(records)

    def subscribe(self) -> asyncio.Queue:
        """Create a new subscription queue for real-time telemetry."""
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        self._subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue):
        try:
            self._subscribers.remove(q)
        except ValueError:
            pass  # already removed or never subscribed

    def get_latest(self, n: int = 50) -> list[dict]:
        """Return the most recent n records."""
        items = list(self._buffer)
        return items[-n:]

    def get_latest_by_drone(self) -> dict[str, dict]:
        """Return the latest record per drone_id."""
        latest: dict[str, dict] = {}
        for rec in self._buffer:
            latest[rec["drone_id"]] = rec
        return latest
