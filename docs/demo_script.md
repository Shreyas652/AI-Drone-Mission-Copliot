# Demo Script — 3-Minute Hackathon Presentation

## Opening (0:00 - 0:30)

> "Imagine you're an air force mission planner sending a drone fleet into an area with unknown threats — bad weather, radar zones, and limited battery.
>
> Today, operators rely on manual checklists and gut instinct.
>
> We built **AI UAV Mission Copilot** — a defense-grade AI platform that uses Amazon Nova to predict mission risks, detect threats, and recommend safer flight plans in real time."

---

## Live Demo (0:30 - 2:00)

### Show Dashboard
- Open the tactical command dashboard
- Point out: "This is a military-style mission console. You see three live drones streaming telemetry."

### Drone Fleet Status
- "Each drone reports GPS, altitude, speed, and battery in real time via WebSocket."
- Click a drone — show its data updating live

### Risk Assessment
- "When I select a drone, the system automatically calculates a composite risk score..."
- Show the risk breakdown: weather, terrain, battery, radar, communication
- "This uses our multi-factor scoring engine — no AI call needed, under 50ms."

### Nova AI Deep Analysis
- Click "Nova AI Deep Analysis" button
- "Now we send all the mission data to **Amazon Nova 2 Lite** via AWS Bedrock..."
- Show the AI response: risk score, reasoning, specific recommendations
- "Nova analyzed the crosswinds, radar proximity, and battery margin to recommend dropping altitude by 100m and shifting the route 2km west."

### Scenario Simulator
- Click "Scenario Simulator"
- "Nova generates three alternative mission plans and ranks them..."
- Show the scenarios with risk scores
- "The AI recommends the Low Altitude Bypass — 35% risk vs 62% on the direct route."

### Map View
- "The map shows drone positions, heading vectors, and radar threat zones in real time."
- Point to radar zones: "Red zones are SAM sites, orange is radar coverage."

---

## Architecture (2:00 - 2:30)

> "Under the hood:
> - **Drone simulator** generates realistic telemetry streams
> - **Feature engineering pipeline** extracts 18+ risk features
> - **Threat detection engine** computes composite risk instantly
> - **Amazon Nova 2 Lite** provides deep reasoning and scenario simulation
> - **Nova multimodal embeddings** analyze drone imagery for threats
> - Deployed on **AWS ECS Fargate** with **Terraform infrastructure-as-code**"

---

## Close (2:30 - 3:00)

> "This isn't just a demo — it's a real architecture used by aerospace companies.
>
> With Amazon Nova, we get defense-grade AI reasoning at a fraction of the cost, making this accessible to disaster response teams, aviation authorities, and humanitarian operations.
>
> **AI UAV Mission Copilot** — because every flight deserves an AI co-pilot."

---

## Sample Mission Scenario for Demo

| Parameter | Value |
|-----------|-------|
| Mission | Reconnaissance over mountainous terrain |
| Weather | Strong crosswinds (45 km/h) |
| Altitude | 400m |
| Battery | 64% |
| Threats | SAM site 3km north, radar coverage in sector C |
| Comm signal | Degrading (weak) |

**Expected AI Output:**
- Risk Score: 58 (HIGH)
- Top threats: Radar proximity, adverse weather, weak comm link
- Recommendation: Drop to 250m, route 2km west, increase comm checks
- Scenario recommendation: Low Altitude Bypass (risk 35% vs 58%)
