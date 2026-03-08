# System Architecture

## Overview

The AI UAV Mission Safety & Risk Intelligence Platform is a defense-grade AI decision-support system designed for UAV mission planning, real-time situational awareness, and threat analysis.

---

## Architecture Diagram

```
                   ┌───────────────────────────┐
                   │      Operator Dashboard    │
                   │   React + Tactical MapUI   │
                   └─────────────┬─────────────┘
                                 │ WebSocket + REST
                                 ▼
                     ┌──────────────────────┐
                     │  FastAPI Backend API  │
                     │  (Mission / Risk /    │
                     │   Drone Endpoints)    │
                     └─────────┬────────────┘
                               │
              ┌────────────────┼─────────────────┐
              │                │                  │
              ▼                ▼                  ▼
     Drone Simulator    Data Ingestion     AI Reasoning
     (Telemetry Gen)    Pipeline           Engine
              │          (TelemetryBuffer)       │
              │                │                  │
              ▼                ▼                  ▼
     Simulated Data     Feature             Amazon Nova
     Weather/Terrain    Engineering         (Bedrock API)
     Radar Zones        (risk features)     Nova 2 Lite
                               │             Nova Embeddings
                               ▼
                        Threat Detection
                        Engine (Rule-based
                        + AI Hybrid)
                               │
                               ▼
                        Mission Risk Output
                        • Risk Score 0-100
                        • Threat Factors
                        • Route Recommendations
                        • Scenario Simulations
```

---

## Component Breakdown

### 1. Drone Simulator (`backend/simulator/`)
- Generates realistic multi-drone telemetry streams
- Simulates weather, terrain, and radar/threat zones
- Provides async streaming for real-time demo

### 2. Data Pipeline (`backend/pipelines/`)
- **Data Ingestion**: In-memory async buffer with pub/sub (production: Amazon Kinesis)
- **Feature Engineering**: Extracts risk-relevant features from raw telemetry + environment
- **Telemetry Processing**: Aggregation, anomaly detection

### 3. AI Models (`backend/ai_models/`)
- **Nova Reasoning** (`nova_reasoning.py`): Mission risk analysis, route recommendation, scenario simulation via Amazon Nova 2 Lite (Bedrock Converse API)
- **Multimodal Analysis** (`multimodal_analysis.py`): Image/text embedding via Nova multimodal embeddings for drone imagery threat detection
- **Threat Detection** (`threat_detection.py`): Rule-based composite risk scoring engine

### 4. API Layer (`backend/api/`)
- **Mission Routes**: CRUD missions, analyze, route recommend, scenario sim
- **Risk Analysis**: Quick (rule-based) and AI (Nova-powered) risk endpoints
- **Drone Data**: Real-time status, telemetry WebSocket, image analysis

### 5. Frontend Dashboard (`frontend/`)
- Military-style tactical command interface
- Real-time drone fleet tracking with WebSocket
- Interactive map with drone positions and radar zones
- Risk score visualization with breakdown
- AI analysis and scenario simulation panels

### 6. Infrastructure
- Docker Compose for local development
- Terraform for AWS (VPC, ECS Fargate, S3, Kinesis, IAM)
- GitHub Actions CI/CD pipeline
- Nginx reverse proxy for production

---

## Data Flow

1. **Drone Simulator** generates telemetry every 2 seconds
2. **Data Ingestion** buffers and fans out to subscribers
3. **Feature Engineering** extracts weather/terrain/radar/comm features
4. **Threat Detection** computes weighted composite risk score
5. **Nova Reasoning** (on demand) provides AI-powered deep analysis
6. **API** serves all results to the **Dashboard** via REST + WebSocket

---

## AWS Services Used

| Service | Purpose |
|---------|---------|
| Amazon Bedrock | Nova 2 Lite reasoning, Nova multimodal embeddings |
| Amazon S3 | Data lake for telemetry archives, imagery |
| Amazon Kinesis | Real-time telemetry streaming (production) |
| AWS ECS Fargate | Container orchestration |
| Amazon ECR | Docker image registry |
| AWS CloudWatch | Monitoring and logging |
| AWS IAM | Security and access control |
| AWS VPC | Network isolation |

---

## Security

- All S3 buckets have public access blocked and KMS encryption
- IAM roles follow least-privilege principle
- VPC with public subnets (private subnets recommended for production)
- No credentials stored in code — use environment variables or IAM roles
