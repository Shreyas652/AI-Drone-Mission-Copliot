"""Amazon Nova reasoning integration via AWS Bedrock.

Uses Nova 2 Lite for mission risk analysis, decision recommendations,
and scenario simulation through the Bedrock Converse API.

All prompts are calibrated to the perspective of a Senior Air Force
Intelligence Officer (O-5/O-6) with 20+ years of ISR, SEAD, and
combat mission planning experience.
"""

import json
import logging
from typing import Any, Optional

from botocore.exceptions import ClientError

from backend.ai_models.bedrock_client import get_bedrock_client
from backend.config import config

logger = logging.getLogger(__name__)


def get_rag_context(query: str) -> str:
    """Retrieve relevant doctrine context from RAG knowledge base."""
    if not config.rag.enabled:
        return ""
    try:
        from backend.ai_models.vector_store import get_context_for_prompt
        return get_context_for_prompt(
            query,
            top_k=config.rag.top_k,
            max_tokens=config.rag.max_context_tokens,
        )
    except Exception as e:
        logger.warning("RAG retrieval failed: %s", e)
        return ""


def _get_client():
    return get_bedrock_client()


def parse_nova_json(raw: str) -> dict | None:
    """Extract JSON from Nova response that may be wrapped in markdown fences."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def invoke_nova(system_prompt: str, user_message: str,
                max_tokens: int = 4096, temperature: float = 0.25) -> str:
    """Send a prompt to Amazon Nova via Bedrock Converse API and return the response text."""
    client = _get_client()
    try:
        response = client.converse(
            modelId=config.aws.bedrock_model_id,
            system=[{"text": system_prompt}],
            messages=[
                {"role": "user", "content": [{"text": user_message}]}
            ],
            inferenceConfig={
                "maxTokens": max_tokens,
                "temperature": temperature,
            },
        )
        return response["output"]["message"]["content"][0]["text"]
    except ClientError as e:
        logger.error("Bedrock API error: %s", e)
        raise


# ---------------------------------------------------------------------------
# Mission Risk Analysis
# ---------------------------------------------------------------------------

RISK_SYSTEM_PROMPT = """You are a SENIOR AIR FORCE INTELLIGENCE OFFICER (Colonel, O-6) with
25 years of operational experience in combat ISR, Suppression of Enemy Air Defenses (SEAD),
and Joint Force Air Component Command mission planning. You have served in CENTCOM, EUCOM,
and INDOPACOM theaters.

Your task: Analyze drone telemetry, weather, terrain, radar threat data and produce a
mission risk assessment the way a senior air militant would brief a Joint Task Force
Commander before authorizing a sortie.

THINK STEP-BY-STEP:
1. THREAT CORRELATION: Cross-reference radar proximity, comm degradation, and terrain masking.
   A radar zone within 5 km + degraded comms is NOT a coincidence — classify it as probable
   electronic warfare (EW) environment.
2. WEATHER-THREAT COMPOUND RISK: High winds OR low visibility near threat zones multiply risk.
   A drone in 30 km/h winds near a radar site cannot perform evasive maneuvers effectively.
3. BATTERY vs MISSION DEPTH: Calculate whether remaining battery supports egress to a safe
   recovery zone. If battery < 35% and drone is > 15 km from RTB, that's a abort-or-lose
   situation regardless of other factors.
4. TERRAIN MASKING ANALYSIS: Mountainous or urban terrain near radar zones provides both
   concealment AND collision risk. Identify terrain masking opportunities AND obstacles.
5. MISSION SUCCESS PROBABILITY: Factor in ALL of the above. A 70% weather-ok + 60% threat-ok
   does NOT give 65% success — compound probabilities: 0.7 × 0.6 = 42%.
6. COMMANDER'S DECISION RECOMMENDATION: "GO", "GO WITH MITIGATIONS", "HOLD", or "ABORT".
   Be decisive. Commanders need clear recommendations, not hedging.

Always respond in valid JSON with the following schema:
{
  "risk_score": <int 0-100>,
  "risk_level": "low" | "medium" | "high" | "critical",
  "threat_factors": [<string>, ...],
  "compound_threats": [<string — describe threat interactions>],
  "electronic_warfare_assessment": "<EW threat level and indicators>",
  "battery_egress_analysis": "<can the drone safely RTB from deepest mission point>",
  "terrain_masking_opportunities": [<string>],
  "recommendations": [<string — specific, actionable>],
  "mission_success_probability": <int 0-100>,
  "commanders_recommendation": "GO" | "GO_WITH_MITIGATIONS" | "HOLD" | "ABORT",
  "reasoning": "<senior officer-level reasoning chain>"
}
"""


def analyze_mission_risk(features: dict) -> dict:
    """Use Nova to reason about mission risk given extracted features."""
    # Build RAG-augmented context
    rag_query = f"drone mission risk assessment battery {features.get('battery', '')} radar {features.get('closest_radar_km', '')} wind {features.get('wind_speed_kmh', '')} altitude {features.get('altitude', '')}"
    rag_context = get_rag_context(rag_query)

    user_msg = f"""MISSION RISK ASSESSMENT REQUEST — PRIORITY: IMMEDIATE

Requesting senior-level threat analysis for active drone mission.
Analyze ALL data points. Correlate threats. Apply compound risk methodology.

MISSION TELEMETRY & ENVIRONMENT:
{json.dumps(features, indent=2)}

STANDING ORDERS:
- Any risk score > 75 requires explicit abort recommendation
- Battery < 30% with > 10 km to RTB = automatic critical risk
- EW indicators + radar proximity = compound threat multiplier 1.5x
- Provide specific altitude/route mitigations if GO_WITH_MITIGATIONS
{rag_context}

Deliver your assessment in the required JSON format. Think like you are
briefing a general who will authorize or cancel this mission in 60 seconds."""

    try:
        raw = invoke_nova(RISK_SYSTEM_PROMPT, user_msg)
    except ClientError as e:
        logger.warning("Nova unavailable for risk analysis, using rule-based fallback: %s", e)
        return _fallback_risk_analysis(features)

    result = parse_nova_json(raw)
    if result:
        return result

    logger.warning("Nova returned non-JSON response, wrapping as raw text")
    return {
        "risk_score": 50,
        "risk_level": "medium",
        "threat_factors": ["AI response parsing failed — manual review required"],
        "compound_threats": [],
        "electronic_warfare_assessment": "Unable to assess — AI response malformed",
        "battery_egress_analysis": "Unable to assess",
        "terrain_masking_opportunities": [],
        "recommendations": ["Request manual intelligence assessment", "Maintain current posture until reassessment"],
        "mission_success_probability": 50,
        "commanders_recommendation": "HOLD",
        "reasoning": raw,
    }


def _fallback_risk_analysis(features: dict) -> dict:
    """Rule-based risk analysis when Nova is unavailable."""
    score = 0
    factors = []
    compounds = []

    # Battery analysis
    battery = features.get("battery", 100)
    if battery < 20:
        score += 35
        factors.append(f"CRITICAL: Battery at {battery}% — insufficient for safe RTB")
    elif battery < 40:
        score += 20
        factors.append(f"WARNING: Battery at {battery}% — limited mission endurance")

    # Radar proximity
    in_radar = features.get("in_radar_zone", False)
    closest_radar = features.get("closest_radar_km", 100)
    if in_radar:
        score += 30
        factors.append("CRITICAL: Drone is INSIDE active radar zone — immediate detection risk")
    elif closest_radar < 3:
        score += 20
        factors.append(f"HIGH: Radar contact {closest_radar:.1f} km — within engagement envelope")
    elif closest_radar < 5:
        score += 10
        factors.append(f"ELEVATED: Radar site {closest_radar:.1f} km — within detection range")

    # Weather
    wind = features.get("wind_speed_kmh", 0)
    vis = features.get("visibility_km", 10)
    if wind > 30:
        score += 15
        factors.append(f"High wind ({wind} km/h) — degraded maneuverability and sensor stability")
    if vis < 3:
        score += 10
        factors.append(f"Low visibility ({vis} km) — degraded ISR capability")

    # Compound threats
    comm = features.get("comm_status", "strong")
    if in_radar and comm != "strong":
        score += 15
        compounds.append("PROBABLE EW ENVIRONMENT: Radar proximity + degraded comms indicates electronic warfare activity")
    if wind > 25 and closest_radar < 5:
        score += 10
        compounds.append("COMPOUND: High winds near radar zone — evasive maneuver capability severely limited")
    if battery < 40 and in_radar:
        score += 10
        compounds.append("COMPOUND: Low battery inside threat zone — cannot sustain evasive flight profile")

    score = min(100, score)
    if score >= 75:
        level, cmd = "critical", "ABORT"
    elif score >= 50:
        level, cmd = "high", "HOLD"
    elif score >= 25:
        level, cmd = "medium", "GO_WITH_MITIGATIONS"
    else:
        level, cmd = "low", "GO"

    return {
        "risk_score": score,
        "risk_level": level,
        "threat_factors": factors or ["No significant threats identified at current position"],
        "compound_threats": compounds,
        "electronic_warfare_assessment": "Probable EW activity" if (in_radar and comm != "strong") else "No EW indicators",
        "battery_egress_analysis": f"Battery {battery}% — {'INSUFFICIENT' if battery < 30 else 'adequate'} for standard RTB profile",
        "terrain_masking_opportunities": [],
        "recommendations": _generate_fallback_recommendations(features, score),
        "mission_success_probability": max(5, 100 - score),
        "commanders_recommendation": cmd,
        "reasoning": "Rule-based assessment (Nova AI unavailable). Compound threat methodology applied.",
        "source": "fallback_rule_engine",
    }


def _generate_fallback_recommendations(features: dict, score: int) -> list[str]:
    """Generate context-aware recommendations based on features."""
    recs = []
    if features.get("in_radar_zone"):
        recs.append("IMMEDIATE: Descend to terrain-masking altitude and egress radar zone on heading perpendicular to radar bearing")
    if features.get("battery", 100) < 40:
        recs.append(f"PRIORITY: Initiate RTB — battery {features.get('battery')}% does not support extended operations")
    if features.get("wind_speed_kmh", 0) > 25:
        recs.append("Reduce altitude to minimize wind exposure; increase ground speed to reduce time in threat area")
    if features.get("comm_status") == "critical":
        recs.append("Switch to backup comm frequency; if unable, follow lost-link procedures and execute autonomous RTB")
    if features.get("closest_radar_km", 100) < 5:
        recs.append(f"Maintain terrain masking between drone and radar site at {features.get('closest_radar_km', 0):.1f} km")
    if score >= 50:
        recs.append("Request EW support and coordinate SEAD assets if mission continuation is required")
    if not recs:
        recs.append("Continue mission as planned — environment within acceptable risk parameters")
        recs.append("Maintain standard sensor scan pattern and report any anomalies")
    return recs


# ---------------------------------------------------------------------------
# Route Recommendation
# ---------------------------------------------------------------------------

ROUTE_SYSTEM_PROMPT = """You are a SENIOR AIR FORCE MISSION PLANNER (Lt Colonel) specializing in
low-observable penetration routes, SEAD corridor planning, and combat search & rescue extraction
route design. You have planned routes for RQ-4, MQ-9, and MQ-25 platforms in contested airspace.

Your task: Given current position, destination, weather, terrain, and known threat zones,
plan an optimized route the way you would brief a mission planning cell.

PLANNING METHODOLOGY:
1. THREAT AVOIDANCE: Plot route to maximize distance from known radar/SAM sites.
   When avoidance is impossible, identify terrain-masking segments.
2. ALTITUDE MANAGEMENT: Assign segment-specific altitudes. Low for concealment,
   high for sensor coverage. Transition altitudes at geographic features, not arbitrary points.
3. INGRESS/EGRESS ASYMMETRY: Never use the same route in and out. If outbound is from
   the south, plan RTB from the east/north. Predictable routes get you shot down.
4. WEATHER EXPLOITATION: Use cloud layers for concealment. Avoid flying INTO headwinds
   on low-fuel return legs.
5. WAYPOINT RATIONALE: Every waypoint must have a tactical reason (threat avoidance,
   terrain masking, sensor coverage, comm relay LOS, etc.).

Respond in valid JSON:
{
  "recommended_waypoints": [
    {"lat": <float>, "lon": <float>, "altitude": <float>, "note": "<tactical rationale>",
     "segment_threat_level": "low|medium|high", "terrain_masking": true|false}
  ],
  "route_summary": "<senior planner brief>",
  "ingress_strategy": "<approach methodology>",
  "egress_strategy": "<exit plan>",
  "altitude_profile": "<altitude management description>",
  "estimated_risk_reduction": <int 0-100>,
  "fuel_impact": "<specific fuel consumption estimate vs direct route>",
  "contingency": "<what to do if primary route is compromised>"
}
"""


def recommend_route(current_pos: dict, destination: dict,
                    weather: dict, terrain: dict, radar_zones: list[dict]) -> dict:
    """Use Nova to recommend an optimized mission route."""
    # Build RAG-augmented context
    rag_query = f"drone route planning terrain masking radar avoidance altitude management threat zones ingress egress"
    rag_context = get_rag_context(rag_query)

    user_msg = f"""ROUTE PLANNING REQUEST — COMBAT MISSION

Plan a survivable drone route through the following threat environment.

CURRENT POSITION: {json.dumps(current_pos)}
TARGET / DESTINATION: {json.dumps(destination)}
WEATHER: {json.dumps(weather)}
TERRAIN: {json.dumps(terrain)}
KNOWN RADAR/THREAT ZONES: {json.dumps(radar_zones)}

CONSTRAINTS:
- Minimize time inside radar detection envelopes
- Maintain terrain masking where possible
- Every waypoint must have a tactical justification
- Plan asymmetric egress (different route out)
- Account for fuel consumption on deviation
{rag_context}

Deliver a route plan worthy of a wing-level mission brief."""

    try:
        raw = invoke_nova(ROUTE_SYSTEM_PROMPT, user_msg, max_tokens=4096)
    except ClientError as e:
        logger.warning("Nova unavailable for route planning: %s", e)
        return _fallback_route(current_pos, destination, radar_zones)

    result = parse_nova_json(raw)
    if result:
        return result
    return {
        "route_summary": raw,
        "recommended_waypoints": [],
        "estimated_risk_reduction": 0,
        "fuel_impact": "unknown",
        "contingency": "Unable to parse AI route plan — use direct route with caution",
    }


def _fallback_route(current_pos: dict, destination: dict, radar_zones: list[dict]) -> dict:
    """Generate a basic offset route avoiding radar zones when Nova is unavailable."""
    lat1, lon1 = current_pos.get("lat", 33.5), current_pos.get("lon", -112.0)
    lat2, lon2 = destination.get("lat", 33.55), destination.get("lon", -111.95)
    mid_lat, mid_lon = (lat1 + lat2) / 2, (lon1 + lon2) / 2

    # Offset midpoint away from radar zones
    offset = 0.02  # ~2 km
    if radar_zones:
        rz = radar_zones[0]
        if rz.get("lat", 0) > mid_lat:
            mid_lat -= offset
        else:
            mid_lat += offset

    return {
        "recommended_waypoints": [
            {"lat": lat1, "lon": lon1, "altitude": 150, "note": "DEPARTURE: Low altitude for radar avoidance", "segment_threat_level": "medium", "terrain_masking": False},
            {"lat": mid_lat, "lon": mid_lon, "altitude": 200, "note": "MIDPOINT: Offset from threat axis, terrain masking transition", "segment_threat_level": "low", "terrain_masking": True},
            {"lat": lat2, "lon": lon2, "altitude": 300, "note": "TARGET AREA: Climb for sensor coverage", "segment_threat_level": "medium", "terrain_masking": False},
        ],
        "route_summary": "Rule-based offset route (Nova AI unavailable). Three-waypoint path with radar offset at midpoint. Review manually before execution.",
        "ingress_strategy": "Low-altitude approach with midpoint offset from primary threat axis",
        "egress_strategy": "Reverse route not recommended — plan manual alternate",
        "altitude_profile": "150m departure → 200m cruise (terrain masked) → 300m target area",
        "estimated_risk_reduction": 15,
        "fuel_impact": "Approximately 8% additional fuel over direct route",
        "contingency": "If route compromised, descend to terrain masking altitude and egress perpendicular to threat bearing",
        "source": "fallback_rule_engine",
    }


# ---------------------------------------------------------------------------
# Scenario Simulation
# ---------------------------------------------------------------------------

SCENARIO_SYSTEM_PROMPT = """You are a SENIOR AIR OPERATIONS COMMANDER running mission rehearsal
scenarios. You have commanded composite strike packages and understand how variations in timing,
altitude, route, and force composition affect mission outcomes.

Your task: Given mission context, generate realistic mission execution scenarios that explore
different risk/reward trade-offs. Think like a wargame RED/BLUE cell director.

FOR EACH SCENARIO:
1. Assign a realistic operational name
2. Describe the execution profile (altitude, speed, timing, approach)
3. Identify what could go wrong (threat reactions, weather changes, equipment failure)
4. Calculate risk vs. reward honestly — don't present a "best" scenario that ignores real threats
5. Quantify tradeoffs: "Lower altitude reduces radar detection 40% but increases terrain
   collision risk 25% and fuel burn 15%"

Respond in valid JSON:
{
  "scenarios": [
    {
      "name": "<operational name>",
      "description": "<detailed execution profile>",
      "risk_score": <int 0-100>,
      "success_probability": <int 0-100>,
      "tradeoffs": "<specific quantified tradeoffs>",
      "threat_response": "<how adversary likely reacts>",
      "failure_modes": ["<what could go wrong>"],
      "required_support": ["<what additional assets/coordination needed>"]
    }
  ],
  "recommended_scenario": "<name of best scenario>",
  "reasoning": "<commander-level decision rationale>"
}
"""


def simulate_scenarios(mission_context: dict, num_scenarios: int = 3) -> dict:
    """Run multiple mission scenarios through Nova and pick the best."""
    # Build RAG-augmented context
    rag_query = f"mission scenario planning wargame threat response altitude timing approach abort criteria compound risk"
    rag_context = get_rag_context(rag_query)

    user_msg = f"""MISSION REHEARSAL — SCENARIO GENERATION

Generate {num_scenarios} realistic mission execution scenarios. Each must be
genuinely different, not just minor variations. Include at least one high-risk/
high-reward and one conservative option.

MISSION CONTEXT:
{json.dumps(mission_context, indent=2)}

SCENARIO REQUIREMENTS:
- Vary altitude profiles (NOE/low/medium/high)
- Vary timing (immediate/dawn/dusk/night)
- Vary approach vectors (direct/flanking/terrain-following)
- Quantify every tradeoff with numbers, not vague descriptions
- Include adversary probable response for each scenario
{rag_context}

Brief this like you're presenting to a 3-star general."""

    try:
        raw = invoke_nova(SCENARIO_SYSTEM_PROMPT, user_msg, max_tokens=4096)
    except ClientError as e:
        logger.warning("Nova unavailable for scenario simulation: %s", e)
        return _fallback_scenarios(mission_context)

    result = parse_nova_json(raw)
    if result:
        return result
    return {"scenarios": [], "recommended_scenario": "unknown", "reasoning": raw}


def _fallback_scenarios(context: dict) -> dict:
    """Rule-based tactical scenarios scaled to actual mission parameters."""
    alt = context.get("altitude", 300)
    battery = context.get("battery", context.get("riskParams", {}).get("battery", 70))
    speed = context.get("speed", context.get("riskParams", {}).get("speed", 50))
    priority = context.get("priority", "medium")
    name = context.get("name", "MISSION")
    drone_id = context.get("drone_id", "UAV-UNKNOWN")
    standoff_km = max(5, int(context.get("closest_radar_km", 8)))

    # --- Dynamic risk modifiers based on inputs ---
    battery_risk = max(0, (50 - battery) * 0.6)  # low battery = higher risk
    speed_risk = max(0, (speed - 60) * 0.3)       # high speed = more risk
    alt_risk = max(0, (alt - 300) * 0.04)          # higher alt = more detectable
    low_alt_risk = max(0, (200 - alt) * 0.08)      # very low alt = terrain collision risk
    priority_mult = {"low": 0.7, "medium": 1.0, "high": 1.15, "critical": 1.35}.get(priority, 1.0)

    base_risk_shadow = int(min(95, max(15, (30 + low_alt_risk + battery_risk + speed_risk) * priority_mult)))
    base_risk_high = int(min(95, max(20, (45 + alt_risk + battery_risk) * priority_mult)))
    base_risk_offset = int(min(90, max(10, (25 + battery_risk * 0.5 + speed_risk * 0.5) * priority_mult)))

    success_shadow = int(min(90, max(20, 75 - battery_risk - low_alt_risk * 0.5)))
    success_high = int(min(85, max(15, 60 - alt_risk - battery_risk)))
    success_offset = int(min(95, max(25, 80 - battery_risk * 0.5)))

    low_alt = max(50, alt - 200)
    high_alt = alt + 200
    fuel_penalty = f"{int(15 + battery_risk * 0.4)}%"
    radar_reduction = f"{int(max(15, 45 - alt * 0.04))}%"
    sensor_gain = f"{int(min(95, 60 + alt * 0.08))}%"
    loiter_bonus = f"{int(min(60, 20 + (100 - battery) * -0.3 + alt * 0.05))}%"

    is_emergency = battery < 30
    is_high_speed = speed > 65
    is_low_alt = alt < 180

    # --- Build failure modes dynamically ---
    shadow_failures = ["Terrain collision in degraded visibility"]
    if battery < 40:
        shadow_failures.append(f"Insufficient fuel reserve ({battery}% battery) for evasive maneuvers")
    else:
        shadow_failures.append("Insufficient fuel for evasive maneuvers if engaged")
    if is_high_speed:
        shadow_failures.append(f"High approach speed ({speed} km/h) reduces terrain-following reaction time")
    shadow_failures.append("Sensor coverage gaps at low altitude")

    high_failures = ["SAM engagement if within envelope"]
    high_failures.append("EW jamming of datalink at exposed altitude")
    if battery < 50:
        high_failures.append(f"Limited loiter time with {battery}% battery at high altitude")
    high_failures.append("Mission abort if fire control radar lock detected")

    offset_failures = ["Threat repositions to close standoff gap"]
    if battery < 40:
        offset_failures.append(f"Fuel exhaustion risk — {battery}% battery with {fuel_penalty} overhead for offset routing")
    offset_failures.append("Weather deterioration forces altitude change into threat envelope")

    # --- Build descriptions using actual mission data ---
    battery_caution = f"CAUTION: Low battery ({battery}%) limits abort options. " if is_emergency else ""
    timing_note = "Immediate execution required. " if is_emergency else "Night timing preferred. "
    shadow_desc = (
        f"Low-altitude terrain-following ingress at {low_alt}m AGL for {name} ({drone_id}). "
        f"Exploit terrain masking and reduced radar cross-section. "
        f"{battery_caution}"
        f"{timing_note}"
        f"Approach speed: {max(35, speed - 20)} km/h for terrain following."
    )

    high_battery_warn = f"WARNING: {battery}% battery limits high-altitude loiter to ~{int(battery * 0.4)} min. " if battery < 50 else ""
    high_desc = (
        f"High-altitude ISR pass at {high_alt}m AGL for {name} ({drone_id}). "
        f"Maximize sensor coverage and standoff distance. "
        f"Accept radar detection in exchange for {sensor_gain} collection coverage. "
        f"{high_battery_warn}"
        f"Speed: {speed} km/h at altitude."
    )

    offset_battery_note = f"Battery conservation mode active ({battery}%). " if battery < 50 else ""
    offset_desc = (
        f"Medium altitude ({alt}m AGL) offset racetrack for {name} ({drone_id}) "
        f"maintaining {standoff_km} km standoff from known threat. "
        f"Balanced risk/coverage approach with pre-planned egress corridors. "
        f"{offset_battery_note}"
        f"Pattern speed: {speed} km/h."
    )

    # --- Pick recommendation based on computed scores ---
    scenarios_data = [
        ("SHADOW APPROACH", base_risk_shadow, success_shadow),
        ("HIGH OVERWATCH", base_risk_high, success_high),
        ("OFFSET RACETRACK", base_risk_offset, success_offset),
    ]
    # Best = highest (success - risk)
    best = max(scenarios_data, key=lambda s: s[2] - s[1])
    recommended = best[0]

    reasoning_parts = [f"Rule-based assessment for {name} (Nova AI unavailable)."]
    if is_emergency:
        reasoning_parts.append(f"EMERGENCY: Battery at {battery}% — prioritize shortest/safest route.")
    if is_high_speed:
        reasoning_parts.append(f"High speed ({speed} km/h) increases risk for terrain-following approaches.")
    if is_low_alt:
        reasoning_parts.append(f"Low mission altitude ({alt}m) favors terrain masking but adds collision risk.")
    reasoning_parts.append(
        f"{recommended} selected with {best[2]}% success probability and {best[1]}% risk score."
    )

    return {
        "scenarios": [
            {
                "name": "SHADOW APPROACH",
                "description": shadow_desc,
                "risk_score": base_risk_shadow,
                "success_probability": success_shadow,
                "tradeoffs": f"{radar_reduction} lower radar detection vs {fuel_penalty} higher fuel burn and "
                             f"{int(10 + low_alt_risk)}% increased terrain collision risk. "
                             f"Reduced sensor coverage below 150m AGL. Battery impact: {'CRITICAL' if battery < 30 else 'moderate' if battery < 50 else 'nominal'}.",
                "threat_response": (
                    "Adversary unlikely to detect at low altitude; if detected, limited engagement window due to terrain masking"
                    if not is_emergency else
                    "Adversary unlikely to detect; however emergency battery state limits evasion options"
                ),
                "failure_modes": shadow_failures,
                "required_support": [
                    "Updated terrain elevation data",
                    "NOTAM check for obstacles",
                    "Weather update for low-level turbulence",
                    *(["Emergency recovery team on standby"] if is_emergency else []),
                ],
            },
            {
                "name": "HIGH OVERWATCH",
                "description": high_desc,
                "risk_score": base_risk_high,
                "success_probability": success_high,
                "tradeoffs": f"{sensor_gain} sensor coverage and {loiter_bonus} loiter time bonus vs fully exposed "
                             f"to radar detection at {high_alt}m. Subject to SAM engagement if within envelope. "
                             f"Battery endurance: ~{int(battery * 0.4)} min at altitude.",
                "threat_response": (
                    f"Adversary will likely track at {high_alt}m and may illuminate with fire control radar; "
                    f"SAM launch {'probable' if alt > 300 else 'possible'} if within range"
                ),
                "failure_modes": high_failures,
                "required_support": [
                    "EW support standby",
                    "SEAD assets on call",
                    "Alternate recovery site identified",
                    *(["Priority fuel reserve monitoring"] if battery < 50 else []),
                ],
            },
            {
                "name": "OFFSET RACETRACK",
                "description": offset_desc,
                "risk_score": base_risk_offset,
                "success_probability": success_offset,
                "tradeoffs": f"Moderate sensor coverage ({int(55 + alt * 0.05)}% of target area) with acceptable risk profile. "
                             f"{fuel_penalty} fuel overhead for offset routing at {standoff_km} km standoff. "
                             f"Some collection gaps on far side of target. "
                             f"Battery: {'conservation mode' if battery < 50 else 'sufficient for full pattern'}.",
                "threat_response": (
                    f"May be detected at range but outside engagement envelope at {standoff_km} km standoff; "
                    f"adversary likely to increase alert status"
                ),
                "failure_modes": offset_failures,
                "required_support": [
                    "Real-time threat position updates",
                    "Weather monitoring",
                    "Backup comm frequency",
                    *(["Fuel state relay every 5 min"] if battery < 50 else []),
                ],
            },
        ],
        "recommended_scenario": recommended,
        "reasoning": " ".join(reasoning_parts),
        "source": "fallback_rule_engine",
    }
