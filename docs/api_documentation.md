# API Documentation

## Base URL

```
http://localhost:8000
```

---

## Health & Status

### `GET /`
System information.

**Response:**
```json
{
  "service": "AI Drone Mission Risk & Intelligence Copilot",
  "status": "operational",
  "drones_active": 3
}
```

### `GET /health`
Health check.

**Response:** `{"status": "healthy"}`

---

## Drone Endpoints

### `GET /api/drones/status`
Get real-time status of all drones including anomaly detection.

**Response:**
```json
{
  "drones": [
    {
      "drone_id": "UAV-A1B2C3",
      "lat": 33.4812,
      "lon": -112.0341,
      "altitude": 320.5,
      "speed": 55.2,
      "heading": 45.0,
      "battery": 82.1,
      "status": "active",
      "anomalies": []
    }
  ]
}
```

### `GET /api/drones/telemetry/latest`
Get latest telemetry records from the buffer.

### `GET /api/drones/telemetry/summary`
Get aggregated telemetry summary per drone.

### `WebSocket /api/drones/ws/telemetry`
Real-time telemetry stream. Each message is a JSON telemetry record.

### `POST /api/drones/analyze-image`
Analyze a drone image using Nova multimodal embeddings.

**Body:** `multipart/form-data` with `file` (image) and `description` (string)

**Response:**
```json
{
  "filename": "recon_001.jpg",
  "threat_analysis": [
    {"category": "military vehicle convoy on road", "similarity": 0.8245},
    {"category": "civilian infrastructure buildings city", "similarity": 0.6102}
  ],
  "top_match": {"category": "military vehicle convoy on road", "similarity": 0.8245}
}
```

---

## Risk Analysis Endpoints

### `POST /api/risk/quick`
Fast rule-based risk assessment (no AI model call).

**Body:**
```json
{
  "lat": 33.5,
  "lon": -112.0,
  "altitude": 300,
  "speed": 50,
  "battery": 85,
  "drone_id": "UAV-TEST"
}
```

**Response:** Risk score with breakdown by weather, terrain, battery, radar, communication.

### `POST /api/risk/ai`
Full hybrid risk assessment using rule-based engine + Amazon Nova 2 Lite.

**Body:** Same as `/api/risk/quick`

**Response:** Includes both `rule_based_risk` and `ai_risk_analysis` with Nova reasoning.

---

## Mission Endpoints

### `POST /api/missions/create`
Create a new drone mission.

**Body:**
```json
{
  "name": "Recon Alpha",
  "drone_id": "UAV-A1B2C3",
  "origin": {"lat": 33.45, "lon": -112.07},
  "destination": {"lat": 33.55, "lon": -111.95},
  "altitude": 300,
  "priority": "high"
}
```

### `GET /api/missions/list`
List all missions.

### `GET /api/missions/{mission_id}`
Get mission details.

### `POST /api/missions/{mission_id}/analyze`
Run full AI risk analysis on a mission (calls Nova).

### `POST /api/missions/route/recommend`
Get AI-recommended route with waypoints.

**Body:**
```json
{
  "origin": {"lat": 33.45, "lon": -112.07},
  "destination": {"lat": 33.55, "lon": -111.95},
  "altitude": 300
}
```

### `POST /api/missions/scenarios/simulate`
Run AI mission scenario simulation (multiple outcomes).

**Body:**
```json
{
  "context": {
    "origin": {"lat": 33.45, "lon": -112.07},
    "destination": {"lat": 33.55, "lon": -111.95},
    "altitude": 300
  },
  "num_scenarios": 3
}
```
