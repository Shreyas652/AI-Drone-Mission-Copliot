"""Telemetry processing helpers.

Aggregates and transforms raw telemetry streams for downstream consumption.
"""

from collections import defaultdict
from typing import Any


def aggregate_telemetry(records: list[dict]) -> dict:
    """Produce summary statistics across a batch of telemetry records."""
    if not records:
        return {}

    by_drone: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_drone[r["drone_id"]].append(r)

    summaries = {}
    for drone_id, recs in by_drone.items():
        alts = [r["altitude"] for r in recs]
        speeds = [r["speed"] for r in recs]
        bats = [r["battery"] for r in recs]
        summaries[drone_id] = {
            "count": len(recs),
            "avg_altitude": round(sum(alts) / len(alts), 1),
            "avg_speed": round(sum(speeds) / len(speeds), 1),
            "min_battery": round(min(bats), 1),
            "latest": recs[-1],
        }
    return summaries


def detect_anomalies(telemetry: dict) -> list[str]:
    """Simple rule-based anomaly detection on a single telemetry record."""
    anomalies = []
    if telemetry.get("battery", 100) < 20:
        anomalies.append("CRITICAL_BATTERY")
    if telemetry.get("speed", 0) > 75:
        anomalies.append("EXCESSIVE_SPEED")
    if telemetry.get("altitude", 0) > 480:
        anomalies.append("HIGH_ALTITUDE")
    if telemetry.get("altitude", 300) < 110:
        anomalies.append("LOW_ALTITUDE")
    return anomalies
