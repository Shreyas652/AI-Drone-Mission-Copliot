"""Drone data and telemetry API routes.

Provides real-time drone status, telemetry streaming via WebSocket,
and image analysis endpoints.
"""

import asyncio
import base64
import json
import functools

from fastapi import APIRouter, File, UploadFile, WebSocket, WebSocketDisconnect

from backend.ai_models.multimodal_analysis import get_image_embedding, get_text_embedding, cosine_similarity
from backend.pipelines.data_ingestion import TelemetryBuffer
from backend.pipelines.telemetry_processing import aggregate_telemetry, detect_anomalies
from backend.simulator.drone_simulator import DroneSimulator

router = APIRouter(prefix="/api/drones", tags=["drones"])

# Shared instances (initialized by app startup)
simulator: DroneSimulator | None = None
telemetry_buffer: TelemetryBuffer | None = None


def init_services(sim: DroneSimulator, buf: TelemetryBuffer):
    """Called during app startup to inject shared instances."""
    global simulator, telemetry_buffer
    simulator = sim
    telemetry_buffer = buf


@router.get("/status")
async def get_drone_status():
    """Get current status of all drones."""
    if simulator is None:
        return {"drones": []}
    telemetry = simulator.get_all_telemetry()
    for t in telemetry:
        t["anomalies"] = detect_anomalies(t)
    return {"drones": telemetry}


@router.get("/telemetry/latest")
async def get_latest_telemetry():
    """Get latest telemetry records from the buffer."""
    if telemetry_buffer is None:
        return {"records": []}
    return {"records": telemetry_buffer.get_latest(100)}


@router.get("/telemetry/summary")
async def get_telemetry_summary():
    """Get aggregated telemetry summary per drone."""
    if telemetry_buffer is None:
        return {"summary": {}}
    records = telemetry_buffer.get_latest(500)
    return {"summary": aggregate_telemetry(records)}


@router.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket):
    """WebSocket endpoint for real-time telemetry streaming."""
    await websocket.accept()
    if telemetry_buffer is None:
        await websocket.close(reason="Service not initialized")
        return

    queue = telemetry_buffer.subscribe()
    try:
        while True:
            record = await queue.get()
            record["anomalies"] = detect_anomalies(record)
            await websocket.send_json(record)
    except WebSocketDisconnect:
        pass
    finally:
        telemetry_buffer.unsubscribe(queue)


@router.post("/analyze-image")
async def analyze_drone_image(
    file: UploadFile = File(...),
    description: str = "Analyze this drone reconnaissance image for threats",
):
    """Analyze a drone image using Nova multimodal embeddings.

    Compares the image embedding against known threat category embeddings
    to detect vehicles, infrastructure, radar systems, etc.
    """
    image_bytes = await file.read()

    # Get image embedding (wrapped to avoid blocking the event loop)
    image_emb = await asyncio.to_thread(get_image_embedding, image_bytes)

    # Compare against threat categories
    threat_categories = [
        "military vehicle convoy on road",
        "radar installation or antenna array",
        "anti-aircraft missile launcher SAM site",
        "civilian infrastructure buildings city",
        "empty terrain open field",
        "troop movement soldiers patrol",
    ]

    # Batch all text embeddings in a single thread call to reduce overhead
    def _compute_similarities(img_emb, categories):
        out = []
        for cat in categories:
            t_emb = get_text_embedding(cat)
            out.append({"category": cat, "similarity": round(cosine_similarity(img_emb, t_emb), 4)})
        return out

    results = await asyncio.to_thread(_compute_similarities, image_emb, threat_categories)

    results.sort(key=lambda x: x["similarity"], reverse=True)

    return {
        "filename": file.filename,
        "description": description,
        "threat_analysis": results,
        "top_match": results[0] if results else None,
    }
