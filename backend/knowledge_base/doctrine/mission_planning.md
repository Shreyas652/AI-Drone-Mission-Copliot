# Mission Planning Doctrine — Joint Publication 3-60 & JFACC Procedures

## Mission Planning Process

### Step 1: Intelligence Preparation of the Battlespace (IPB)
- Define the area of interest (AI) and area of operations (AO).
- Identify all known and suspected threat systems within the AO. Include air defense, EW, and observation posts.
- Determine adversary most likely course of action (MLCOA) and most dangerous course of action (MDCOA).
- Assess weather effects on both friendly and adversary operations.
- Product: Threat overlay with engagement zones, EW coverage, and avenues of approach.

### Step 2: Mission Analysis
- Determine essential tasks: What MUST be accomplished for mission success?
- Identify constraints (limitations on action) and restraints (requirements for action).
- Calculate time-distance factors: How far, how fast, how long?
- Assess risk vs. expected intelligence gain (Risk-Gain Matrix).
- Commander's Critical Information Requirements (CCIR): What information will cause the commander to change the plan?

### Step 3: Course of Action Development
- Develop minimum 2 courses of action (COA).
- Each COA must include: route, altitude profile, sensor plan, contingency triggers, abort criteria.
- War-game each COA against threat MDCOA. Identify decision points.
- Evaluate COAs against criteria: mission success probability, risk level, intelligence collection value, resource cost.

### Step 4: Mission Execution
- Brief all participants on primary plan, contingencies, and abort criteria.
- Establish communication checkpoints (scheduled position/status reports).
- Monitor mission progress against planned timeline. Identify deviations early.
- Commander's decision points: pre-planned moments where commander assesses GO/NO-GO for next mission phase.

### Step 5: Post-Mission
- Debrief: What happened vs. what was planned? Threats encountered? Intelligence collected?
- Battle Damage Assessment (BDA) if applicable.
- Update threat database with new information.
- Lessons learned: Feed back into next mission planning cycle.

## Risk Assessment Framework

### Operational Risk Management (ORM)
1. **Identify Hazards**: Threat systems, weather, terrain, equipment limitations, comm degradation.
2. **Assess Risks**: For each hazard, evaluate probability (1-5) × severity (1-5) = risk score.
3. **Analyze Risk Controls**: What can be done to reduce probability or severity?
4. **Make Risk Decisions**: Accept residual risk at the appropriate command level.
   - Low risk (1-8): Flight leader can accept
   - Medium risk (9-16): Squadron commander must accept
   - High risk (17-20): Wing commander must accept
   - Critical risk (21-25): General officer must accept

### Abort Criteria
Standard abort criteria for UAS missions:
- Battery/fuel below emergency reserve (15%)
- Complete loss of communication link for > 60 seconds with no automated recovery
- Confirmed hostile fire directed at the UAS
- Mission area declared hostile (enemy forces in the collection area)
- Equipment malfunction affecting flight safety (IMU failure, control surface malfunction)
- Weather below minimums (visibility < 1 km, winds > 50 km/h, icing conditions)

### Decision Points
Pre-planned decision points for a standard ISR mission:
- **Checkpoint ALPHA**: Pre-launch. Final GO/NO-GO based on weather, threats, equipment status.
- **Checkpoint BRAVO**: Ingress waypoint (entry into area of operations). Confirm comm link, verify no new threats.
- **Checkpoint CHARLIE**: Arriving on station. Confirm sensor operation, begin collection plan.
- **Checkpoint DELTA**: Mid-mission. Assess battery/fuel, intelligence collected, threat changes. Continue or RTB?
- **Checkpoint ECHO**: Egress waypoint. Confirm RTB route clear. Switch to recovery comm frequency.

## Compound Risk Methodology
When multiple risk factors are present simultaneously:
- Two MEDIUM risks = HIGH risk equivalent (compound effect)
- Any HIGH + any MEDIUM = CRITICAL
- Risk multiplication: Weather risk 0.3 × Threat risk 0.4 × Equipment risk 0.2 = Compound mission failure probability
- Never simply average risks — multiply probability factors for true compound assessment
- Environmental risks (weather, terrain) compound with tactical risks (threats, EW) non-linearly
