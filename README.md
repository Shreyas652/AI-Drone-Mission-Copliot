# AI UAV Mission Safety & Risk Intelligence Platform

> **Amazon Nova AI Hackathon** — Defense-grade AI decision support for autonomous UAV mission planning, powered by Amazon Nova (Bedrock), MCP Protocol, multi-agent coordination, and real-time telemetry.

[![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green?logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-blue?logo=react)](https://react.dev)
[![AWS Bedrock](https://img.shields.io/badge/Amazon_Nova-Bedrock-orange?logo=amazonaws)](https://aws.amazon.com/bedrock/)
[![MCP](https://img.shields.io/badge/MCP-Protocol-purple)](https://modelcontextprotocol.io)

---

## Architecture

```mermaid
graph TB
    subgraph FIELD["🛩️ Field Drones"]
        D1["UAV Alpha<br/>Telemetry Stream"]
        D2["UAV Bravo<br/>Telemetry Stream"]
        D3["UAV Charlie<br/>Telemetry Stream"]
        DReal["Real Drones<br/>REST / WebSocket Ingest"]
    end

    subgraph INGEST["📡 Data Ingestion Layer"]
        SIM["Drone Simulator<br/>3 drones, 2s cycle"]
        BUF["Telemetry Buffer<br/>Async Pub/Sub"]
        LIVE["Live Drone Ingestion<br/>REST POST + WebSocket"]
    end

    subgraph FEAT["⚙️ Feature Engineering"]
        FE["16 Derived Features<br/>Haversine · Radar Proximity<br/>Comm Signal · Battery Rate"]
    end

    subgraph AI_CORE["🧠 AI Decision Core"]
        subgraph OODA["OODA Loop Agent"]
            OBS["Observe"] --> ORI["Orient"]
            ORI --> DEC["Decide"]
            DEC --> ACT["Act"]
        end
        subgraph MULTI["Multi-Agent System"]
            WA["Weather Agent<br/>10s cycle"]
            TA["Threat Agent<br/>7s cycle"]
            LA["Logistics Agent<br/>6s cycle"]
            CA["Coordinator Agent<br/>12s cycle"]
            BUS["Agent Bus<br/>Pub/Sub"]
        end
        NOVA["Amazon Nova AI<br/>Bedrock Converse API<br/>Risk · Route · Scenario"]
        THREAT["Threat Detection<br/>Weighted Composite<br/>W20% T15% B20% R30% C15%"]
        RAG["RAG Knowledge Base<br/>FAISS + TF-IDF<br/>67 Chunks · 6 Doctrines"]
    end

    subgraph CMD["🎖️ Command Center"]
        ENGINE["Decision Engine<br/>6s loop"]
        NATO["NATO Precedence<br/>FLASH · IMMEDIATE<br/>PRIORITY · ROUTINE"]
        ALERTS["Alert System<br/>WebSocket Broadcast"]
    end

    subgraph API_LAYER["🔌 API Layer"]
        REST["REST API<br/>50+ Endpoints<br/>13 Routers"]
        WS["WebSocket Streams<br/>Telemetry · Agents<br/>Commands · Alerts"]
        MCP["MCP Server<br/>10 Tools<br/>JSON-RPC 2.0"]
    end

    subgraph FRONTEND["💻 React Frontend"]
        MAP["Tactical Map<br/>MapLibre GL"]
        RISK["Risk Panel"]
        CMD_UI["Command Center UI"]
        AGENT_UI["Agent Dashboard"]
        INTEL["Intelligence Hub"]
        KB["Knowledge Base"]
        DEMO["Guided Demo"]
        PLAN["Mission Planner"]
    end

    subgraph EXTERNAL["🌐 External Services"]
        BEDROCK["AWS Bedrock<br/>Nova 2 Lite"]
        NASA["NASA APIs<br/>GIBS · FIRMS · EONET"]
        WEATHER["Open-Meteo<br/>Weather + Elevation"]
        RAIN["RainViewer<br/>Radar Tiles"]
        GTDB["Global Threat DB<br/>45+ Positions · 7 Regions"]
    end

    D1 & D2 & D3 --> SIM --> BUF
    DReal --> LIVE --> BUF
    BUF --> FE
    FE --> OODA & MULTI & THREAT
    OODA -- "auto-escalate" --> NOVA
    MULTI -- "fused briefs" --> CMD
    OODA -- "decisions" --> CMD
    ENGINE --> NATO --> ALERTS
    WA & TA & LA --> BUS --> CA
    NOVA --> RAG
    AI_CORE --> API_LAYER
    CMD --> API_LAYER
    API_LAYER --> FRONTEND
    BEDROCK --> NOVA
    NASA --> INTEL
    WEATHER --> WA
    RAIN --> MAP
    GTDB --> THREAT
```

## Key Features

### 1. MCP (Model Context Protocol) Server
- **10 AI-invocable tools** exposed via standard MCP JSON-RPC 2.0
- Tools: `get_drone_status`, `assess_mission_risk`, `create_mission`, `get_weather`, `get_wind_grid`, `query_knowledge_base`, `get_agent_status`, `get_agent_decisions`, `simulate_scenarios`, `recommend_route`
- Dual transport: **stdio** (for Claude/LLM clients) + **REST** (for web)
- Any MCP-compatible AI client can discover and invoke platform capabilities

### 2. Autonomous OODA Loop Agent
- Military **Observe-Orient-Decide-Act** decision cycle running every 5 seconds
- Compound threat scoring (0-100) across weather, terrain, radar, battery, comms
- Autonomous **GO / HOLD / ABORT** decisions with full reasoning chains
- Immutable 500-action audit trail with WebSocket broadcast
- Auto-escalation to Amazon Nova AI for critical situations

### 3. Multi-Agent Coordination
- **4 specialized agents**: Weather, Threat Intel, Logistics, Coordinator
- In-process **message bus** for inter-agent pub/sub communication
- Coordinator agent fuses all domain inputs into **unified mission briefs**
- Weighted composite scoring: Weather(30%) + Threat(40%) + Logistics(30%)

### 4. RAG Knowledge Base
- **FAISS + TF-IDF** hybrid vector search
- 6 military doctrine documents, 67 vectorized chunks
- Topics: UAV ops, SIGINT, threat assessment, ISR, rules of engagement
- AI-synthesized answers grounded in actual doctrine

### 5. Real-Time Operations Map
- **MapLibre GL** with CARTO dark basemap
- Canvas-based **wind particle animation** (3,000 particles, bilinear interpolation)
- **Temperature heatmap** (pixel-level canvas rendering)
- **RainViewer radar tiles** with timeline slider and auto-play
- Drone markers, radar zones, 8 region presets, 4 layer modes

### 6. Risk Intelligence Engine
- Rule-based instant scoring + Amazon Nova AI deep analysis
- Factor breakdown: weather, terrain, battery, radar, communications
- Scenario simulation (best/worst/most-likely outcomes)
- Route recommendation with waypoint optimization

### 7. PDF Mission Reports
- **ReportLab**-generated professional mission briefings
- Includes: drone status, risk assessment, weather, agent decisions, multi-agent briefs
- Military-style format with classification headers
- One-click download from Operations view

### 8. Guided Demo Mode
- 8-step automated walkthrough of all platform capabilities
- Queries live backend data at each step
- Progress bar, step indicators, animated transitions
- Executes real MCP tool calls during demo

### 9. Command Center & NATO Alert System
- **AI Command Decision Engine** running a 6-second autonomous loop
- Classifies OODA decisions into **NATO precedence**: FLASH / IMMEDIATE / PRIORITY / ROUTINE
- Enriches alerts with **multi-agent fusion briefs** (weather + threat + logistics)
- **Live drone ingestion** — ingest real drone telemetry via REST or WebSocket
- Full alert management: acknowledge, filter, history
- WebSocket broadcast (`/api/command/ws/alerts`) for real-time alert streaming

### 10. NASA Satellite Integration
- **GIBS tiles** — 8 Earth observation layers (MODIS, VIIRS, sea surface temp, etc.)
- **FIRMS fires** — real-time active fire data from NASA Fire Information
- **EONET events** — NASA Earth Observatory natural events (wildfires, storms, volcanoes)
- Satellite layer controls integrated into the tactical map

### 11. Global Threat Database & Terrain Intelligence
- **45+ threat positions** across 7 world regions (Ukraine, Taiwan Strait, Kaliningrad, etc.)
- Threat zones with type, radius, and severity metadata
- **Elevation API** — real terrain elevation via Open-Meteo
- **Risk heatmap** — grid-based risk scoring combining elevation + threats + terrain difficulty
- Nearby threat enrichment for any GPS coordinate

### 12. AWS Cloud Integration (S3, DynamoDB, Kinesis, IoT Core)
- **Amazon S3** — Mission report archival (PDFs), drone video frame storage, telemetry archives with presigned download URLs
- **Amazon DynamoDB** — Persistent storage for OODA decisions, command alerts, drone telemetry (survives restarts). 30/90/7-day TTLs.
- **Amazon Kinesis Data Streams** — Real-time telemetry stream processing via `KinesisEnhancedBuffer` (hybrid: Kinesis persistence + in-memory fan-out for WebSocket speed)
- **AWS IoT Core** — MQTT-based drone connectivity with device shadows (reported/desired state), fleet commands, per-drone command topics
- All services use **graceful fallback** — system runs fully locally without AWS credentials

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **AI** | Amazon Nova 2 Lite (Bedrock), FAISS, TF-IDF |
| **Backend** | Python 3.13, FastAPI, Pydantic v2, uvicorn |
| **Frontend** | React 18, Vite 6, MapLibre GL |
| **Protocol** | MCP (JSON-RPC 2.0), WebSocket, REST |
| **AWS Storage** | Amazon S3 (reports, frames), DynamoDB (decisions, alerts, telemetry) |
| **AWS Streaming** | Amazon Kinesis Data Streams (real-time telemetry) |
| **AWS IoT** | AWS IoT Core (MQTT, device shadows, fleet commands) |
| **Weather** | Open-Meteo API, RainViewer API |
| **Satellite** | NASA GIBS, FIRMS fires, EONET events |
| **Terrain** | Open-Meteo elevation, global threat database |
| **Reports** | ReportLab (PDF generation) |
| **Infra** | Docker, Nginx, Terraform (AWS), GitHub Actions |

## Project Structure

```
Amazon Nova/
├── backend/
│   ├── app.py                       # FastAPI entry point, lifespan, 15 routers
│   ├── config.py                    # Configuration (env vars, model IDs)
│   ├── mcp_server.py                # MCP Server (10 tools, JSON-RPC 2.0)
│   ├── __init__.py
│   ├── agents/
│   │   ├── ooda_agent.py            # OODA Loop Agent (480 lines, 5s cycle)
│   │   ├── multi_agent.py           # Multi-Agent System (4 agents + bus)
│   │   └── __init__.py
│   ├── ai_models/
│   │   ├── nova_reasoning.py        # Amazon Nova prompt engineering (400+ lines)
│   │   ├── threat_detection.py      # Weighted composite risk scoring
│   │   ├── vector_store.py          # FAISS + TF-IDF hybrid store
│   │   ├── bedrock_client.py        # AWS Bedrock client wrapper
│   │   ├── multimodal_analysis.py   # Nova multimodal embeddings
│   │   ├── vision_analysis.py       # Image threat classification
│   │   └── __init__.py
│   ├── aws/
│   │   ├── __init__.py              # AWS integrations package
│   │   ├── s3_client.py             # S3: reports, frames, archives
│   │   ├── dynamodb_client.py       # DynamoDB: decisions, alerts, telemetry
│   │   ├── kinesis_client.py        # Kinesis: real-time stream + hybrid buffer
│   │   └── iot_core_client.py       # IoT Core: MQTT, shadows, fleet commands
│   ├── api/
│   │   ├── drone_data.py            # Drone telemetry + WebSocket
│   │   ├── risk_analysis.py         # Risk assessment (quick + AI)
│   │   ├── mission_routes.py        # Mission CRUD + scenarios
│   │   ├── intelligence.py          # Image/satellite/sensor analysis
│   │   ├── rag.py                   # RAG query/search/stats
│   │   ├── agent.py                 # OODA agent API + WebSocket
│   │   ├── multi_agent_api.py       # Multi-agent briefs/assessments
│   │   ├── mcp_api.py               # MCP REST bridge
│   │   ├── reports_api.py           # PDF report generation
│   │   ├── weather.py               # Weather/wind/radar endpoints
│   │   ├── command_center.py        # Command Center + NATO alerts (450 lines)
│   │   ├── live_video_feed.py       # Live FMV analysis + Nova vision
│   │   ├── aws_services.py          # AWS services unified API (S3/DDB/Kinesis/IoT)
│   │   ├── satellite.py             # NASA GIBS/FIRMS/EONET integration
│   │   ├── terrain.py               # Elevation API + risk heatmap
│   │   └── __init__.py
│   ├── data/
│   │   └── global_threats.py        # Global threat database (45+ positions)
│   ├── fixtures/
│   │   ├── sim_drone_image.json     # Simulated drone imagery
│   │   ├── sim_intel_report.json    # Simulated intel reports
│   │   ├── sim_satellite.json       # Simulated satellite data
│   │   ├── sim_sensor.json          # Simulated sensor logs
│   │   ├── sim_terrain.json         # Simulated terrain data
│   │   └── sim_video.json           # Simulated video feeds
│   ├── knowledge_base/
│   │   ├── doctrine/
│   │   │   ├── electronic_warfare.md
│   │   │   ├── intelligence_analysis.md
│   │   │   ├── mission_planning.md
│   │   │   ├── terrain_analysis.md
│   │   │   ├── threat_identification.md
│   │   │   └── uav_operations.md
│   │   └── .index/                  # FAISS index + metadata
│   ├── middleware/
│   │   ├── security.py              # Security middleware
│   │   └── __init__.py
│   ├── pipelines/
│   │   ├── data_ingestion.py        # Telemetry buffer (async pub/sub)
│   │   ├── feature_engineering.py   # Feature extraction (16 features)
│   │   └── rag_pipeline.py          # RAG retrieval + synthesis
│   ├── reports/
│   │   └── pdf_generator.py         # ReportLab PDF builder
│   └── simulator/
│       └── drone_simulator.py       # Multi-drone telemetry generator
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx                  # Main app (9 views)
│       ├── api.js                   # API client (40+ functions)
│       ├── main.jsx                 # React entry point
│       ├── index.css                # Global styles
│       └── components/
│           ├── Header.jsx           # Navigation (9 tabs)
│           ├── MapView.jsx          # Tactical map (MapLibre GL, 700+ lines)
│           ├── MissionPlanner.jsx   # 5 demo scenarios
│           ├── RiskPanel.jsx        # Risk assessment + PDF download
│           ├── DroneList.jsx        # Drone status sidebar
│           ├── IntelligenceHub.jsx  # Intelligence analysis hub
│           ├── KnowledgeBase.jsx    # RAG query interface
│           ├── AgentDashboard.jsx   # OODA agent monitoring
│           ├── MCPPanel.jsx         # MCP tool registry + execution
│           ├── MultiAgentDashboard.jsx # Multi-agent status + briefs
│           ├── CommandCenter.jsx    # NATO alert console + live drones
│           ├── GuidedDemo.jsx       # 8-step automated demo
│           ├── ErrorBoundary.jsx    # React error boundary
│           └── intel/
│               ├── ImageAnalysis.jsx
│               ├── IntelReports.jsx
│               ├── SatelliteAnalysis.jsx
│               ├── SensorLogs.jsx
│               └── VideoAnalysis.jsx
├── tests/
│   ├── test_agent.py                # OODA agent tests
│   ├── test_api.py                  # API endpoint tests
│   ├── test_feature_engineering.py  # Feature extraction tests
│   ├── test_simulator.py           # Drone simulator tests
│   ├── test_threat_detection.py    # Threat scoring tests
│   └── __init__.py
├── docs/
│   ├── api_documentation.md         # Full API reference
│   ├── architecture.md              # Architecture deep dive
│   ├── demo_script.md               # Demo walkthrough guide
│   └── deployment_guide.md          # Production deployment
├── infrastructure/
│   ├── nginx.conf                   # Nginx reverse proxy config
│   └── terraform/
│       └── main.tf                  # AWS Terraform IaC
├── .github/
│   └── workflows/
│       └── ci-cd.yml                # GitHub Actions CI/CD
├── .env.example                     # Environment variable template
├── .gitignore
├── docker-compose.yml               # Docker multi-service setup
├── Dockerfile.backend               # Backend container
├── Dockerfile.frontend              # Frontend container
├── mcp-config.json                  # MCP server configuration
├── requirements.txt                 # Python dependencies
├── test_scenarios.py                # Integration test scenarios
└── README.md
```

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 18+
- AWS credentials configured (`aws configure`)

### Backend Setup

```bash
cd "Amazon Nova"
pip install -r requirements.txt
uvicorn backend.app:app --host 0.0.0.0 --port 8000
```

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` — the platform loads with:
- 3 simulated drones streaming real-time telemetry
- OODA agent running autonomous 5-second decision cycles
- 4 multi-agent coordinators active
- 10 MCP tools discoverable

### MCP Server (for AI clients)

```bash
# Direct stdio mode (for Claude Desktop, etc.)
python backend/mcp_server.py

# Or add to your MCP client's configuration:
cat mcp-config.json
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| **Drones** | | |
| GET | `/api/drones/status` | All drone telemetry |
| GET | `/api/drones/telemetry/latest` | Latest telemetry records |
| WS | `/api/drones/ws/telemetry` | Real-time telemetry stream |
| **Risk Analysis** | | |
| POST | `/api/risk/quick` | Rule-based risk assessment (< 50ms) |
| POST | `/api/risk/ai` | Amazon Nova deep analysis |
| **Missions** | | |
| POST | `/api/missions/create` | Create mission |
| GET | `/api/missions/list` | List all missions |
| POST | `/api/missions/scenarios/simulate` | What-if simulation |
| POST | `/api/missions/route/recommend` | AI route optimization |
| **OODA Agent** | | |
| GET | `/api/agent/status` | OODA agent status + cycle count |
| GET | `/api/agent/history` | Decision audit trail |
| WS | `/api/agent/ws` | Agent decision stream |
| **Multi-Agent** | | |
| GET | `/api/agents/status` | Multi-agent system status |
| GET | `/api/agents/briefs` | Coordinated mission briefs |
| GET | `/api/agents/assessments` | Domain assessments |
| GET | `/api/agents/bus/history` | Agent bus message history |
| **Command Center** | | |
| GET | `/api/command/status` | Command center status |
| GET | `/api/command/decisions` | AI command decisions |
| GET | `/api/command/alerts` | NATO precedence alerts |
| POST | `/api/command/acknowledge/{id}` | Acknowledge alert |
| POST | `/api/command/ingest` | Ingest live drone telemetry |
| GET | `/api/command/live-drones` | List live ingested drones |
| WS | `/api/command/ws/alerts` | Real-time alert stream |
| WS | `/api/command/ws/ingest` | WebSocket drone ingestion |
| **Knowledge Base** | | |
| POST | `/api/rag/query` | RAG knowledge base query |
| GET | `/api/rag/search` | Doctrine search |
| GET | `/api/rag/stats` | RAG index statistics |
| **Satellite & Terrain** | | |
| GET | `/api/satellite/gibs-layers` | NASA GIBS tile layers |
| GET | `/api/satellite/firms-fires` | Active fire data |
| GET | `/api/satellite/eonet-events` | NASA natural events |
| GET | `/api/terrain/elevation` | Real terrain elevation |
| GET | `/api/terrain/threats` | Nearby threat zones |
| GET | `/api/terrain/risk-heatmap` | Grid-based risk heatmap |
| **MCP** | | |
| GET | `/api/mcp/tools` | List MCP tools |
| POST | `/api/mcp/call` | Invoke MCP tool |
| GET | `/api/mcp/info` | MCP server info |
| **AWS Services** | | |
| GET | `/api/aws/status` | Aggregate AWS integration status |
| GET | `/api/aws/s3/status` | S3 bucket status |
| GET | `/api/aws/s3/reports` | List archived mission reports |
| GET | `/api/aws/s3/video-frames` | List archived video frames |
| GET | `/api/aws/dynamodb/decisions` | Query persisted decisions |
| GET | `/api/aws/dynamodb/alerts` | Query persisted alerts |
| GET | `/api/aws/kinesis/status` | Kinesis stream status |
| GET | `/api/aws/iot/status` | IoT Core status |
| GET | `/api/aws/iot/fleet` | List drone fleet (IoT things) |
| GET | `/api/aws/iot/shadow/{id}` | Get drone device shadow |
| POST | `/api/aws/iot/command/{id}` | Send command to drone via MQTT |
| POST | `/api/aws/iot/fleet-command` | Broadcast command to fleet |
| **Other** | | |
| GET | `/api/reports/mission-pdf` | Download PDF report |
| GET | `/api/weather/current` | Current weather |
| GET | `/api/weather/wind-grid` | Wind grid data |
| GET | `/api/weather/radar-tiles` | Radar tile URLs |
| GET | `/api/intelligence/*` | Image/satellite/sensor intel |

## MCP Tools

The platform exposes 10 tools via the Model Context Protocol:

| Tool | Description |
|------|-------------|
| `get_drone_status` | Real-time UAV fleet status |
| `assess_mission_risk` | Comprehensive risk scoring |
| `create_mission` | Create new UAV mission |
| `get_weather` | Location weather conditions |
| `get_wind_grid` | Wind data grid |
| `query_knowledge_base` | RAG doctrine search |
| `get_agent_status` | OODA agent status |
| `get_agent_decisions` | Autonomous decisions |
| `simulate_scenarios` | What-if analysis |
| `recommend_route` | AI route planning |

## Amazon Nova Integration

- **Model**: `us.amazon.nova-2-lite-v1:0` (inference profile)
- **Use Cases**: Deep risk analysis, scenario simulation, route optimization, doctrine-grounded RAG answers
- **Fallback**: Full rule-based decision engine when Nova is rate-limited
- **Prompt Engineering**: Military officer persona with structured operational output

## AWS Services Architecture

| Service | Purpose | Integration Point |
|---------|---------|-------------------|
| **Amazon Bedrock** | Nova AI inference (risk, routing, vision) | `bedrock_client.py` → all AI modules |
| **Amazon S3** | Report archival, video frames, telemetry JSON | `s3_client.py` → reports, video feed |
| **Amazon DynamoDB** | Persist decisions, alerts, telemetry (survives restart) | `dynamodb_client.py` → OODA, command center |
| **Amazon Kinesis** | Real-time telemetry stream (1000s of drones) | `kinesis_client.py` → KinesisEnhancedBuffer |
| **AWS IoT Core** | MQTT device shadows, fleet commands | `iot_core_client.py` → drone ingestion |

All services use **graceful fallback** — the system runs fully locally without AWS credentials using in-memory buffers and rule-based engines. When AWS is configured, data is automatically persisted to cloud services.

## License

Built for the Amazon Nova AI Hackathon. All AI assessments are for demonstration purposes and should be validated by qualified personnel.
| Battery level | 20% | Drone telemetry |
| Terrain difficulty | 15% | Elevation, obstacles |
| Communication link | 15% | Distance to base station |

### AI Capabilities

1. **Quick Risk**: Rule-based, < 50ms — always available
2. **Nova AI Analysis**: Deep reasoning with natural language explanations
3. **Scenario Simulation**: Nova generates 3+ alternative mission plans ranked by risk
4. **Image Analysis**: Multimodal embeddings compare drone imagery against threat categories

---

## AWS Setup

1. Enable **Amazon Nova Lite** and **Nova Multimodal Embeddings** in AWS Bedrock console
2. Configure AWS credentials:
   ```bash
   cp .env.example .env
   # Add your AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY
   ```
3. The system works without AWS credentials — the simulator and rule-based risk engine run locally, and the AI features gracefully fall back to simulated responses.
4. **AWS services auto-configure**: DynamoDB tables are auto-created on first write, IoT things registered automatically, S3 uploads activate when bucket exists.
5. **Infrastructure as Code**: Run `terraform apply` in `infrastructure/terraform/` to provision all AWS resources (VPC, S3, DynamoDB, Kinesis, IoT Core, ECS Fargate).

---

## Key Features

- **Real-time drone fleet monitoring** via WebSocket telemetry streaming
- **Live drone ingestion** — connect real drones via REST or WebSocket
- **18+ extracted risk features** from telemetry, weather, terrain, and threats
- **Hybrid risk assessment**: instant rule-based + deep AI reasoning
- **AI scenario simulation**: multiple mission plans compared and ranked
- **Multimodal threat detection**: drone imagery analyzed via Nova embeddings
- **Command Center with NATO alerts**: FLASH/IMMEDIATE/PRIORITY/ROUTINE precedence
- **NASA satellite integration**: GIBS tiles, FIRMS fires, EONET natural events
- **Global threat database**: 45+ positions across 7 world regions
- **Terrain intelligence**: real elevation data + grid-based risk heatmaps
- **Military-style tactical UI**: dark-theme command console with live map
- **Production infrastructure**: Docker, Terraform, CI/CD, monitoring

---

## Category

**Agentic AI** + **Multimodal Understanding**

The system uses Amazon Nova's reasoning capabilities to tackle the complex, real-world problem of UAV mission safety. It combines agentic decision-making (scenario simulation, route recommendation) with multimodal understanding (aerial image threat detection).

---

## License

MIT
