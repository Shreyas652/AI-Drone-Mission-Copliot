"""Amazon Nova Vision & Intelligence Analysis.

Uses Nova Lite (multimodal) via Bedrock Converse API for:
- Drone image analysis (detect vehicles, positions, structures)
- Satellite imagery interpretation (terrain, installations, roads)
- Video frame analysis (movement, convoys, activity patterns)
- Sensor log anomaly detection
- Intelligence report generation

All prompts are calibrated to the perspective of a Senior Air Force
Intelligence Officer with operational IMINT, SIGINT, and all-source
analysis experience across CENTCOM, EUCOM, and INDOPACOM theaters.
"""

import base64
import json
import logging
from datetime import datetime, timezone
from typing import Any

from botocore.exceptions import ClientError

from backend.ai_models.bedrock_client import get_bedrock_client
from backend.config import config

logger = logging.getLogger(__name__)


def _get_client():
    return get_bedrock_client()


def _invoke_nova_vision(system_prompt: str, user_text: str,
                        image_bytes: bytes | None = None,
                        media_type: str = "image/jpeg",
                        max_tokens: int = 4096) -> str:
    """Call Nova Lite with optional image via Bedrock Converse API."""
    client = _get_client()
    content_blocks: list[dict] = []
    if image_bytes:
        content_blocks.append({
            "image": {
                "format": media_type.split("/")[-1],
                "source": {"bytes": image_bytes},
            }
        })
    content_blocks.append({"text": user_text})

    try:
        response = client.converse(
            modelId=config.aws.bedrock_model_id,
            system=[{"text": system_prompt}],
            messages=[{"role": "user", "content": content_blocks}],
            inferenceConfig={"maxTokens": max_tokens, "temperature": 0.15},
        )
        return response["output"]["message"]["content"][0]["text"]
    except ClientError as e:
        logger.error("Nova vision API error: %s", e)
        raise


def _parse_json_response(text: str) -> dict:
    """Extract JSON from response that may be wrapped in markdown code fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = lines[1:]  # remove opening fence
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return {"raw_analysis": text}


# ───────────────────────────────────────────────────────────
# 1) Drone Image Analysis
# ───────────────────────────────────────────────────────────

IMAGE_ANALYSIS_PROMPT = """You are a SENIOR IMAGERY INTELLIGENCE (IMINT) ANALYST at a
Combined Air Operations Center (CAOC), grade GS-15 / O-5 equivalent, with 20+ years
analyzing tactical and strategic imagery from MQ-9 Reaper, RQ-4 Global Hawk, and U-2
platforms. You have deployed to CENTCOM, EUCOM, and INDOPACOM.

ANALYZE THIS DRONE RECONNAISSANCE IMAGE USING STANDARD IMINT METHODOLOGY:

1. DETECTION: Identify every militarily relevant object. Do NOT skip partial or obscured items.
   If you see tracks, shadows, or thermal signatures — report them. A missed target gets people killed.

2. CLASSIFICATION: For each detected object, classify using NATO standard categories:
   - VEHICLE: Wheeled/tracked, armored/soft-skin, military/civilian, estimated type (e.g., T-72, HMMWV, technical)
   - STRUCTURE: Permanent/temporary, hardened/soft, purpose (C2, logistics, barracks, radar)
   - PERSONNEL: Count (minimum and maximum estimate), activity, armed/unarmed indicators
   - AIRCRAFT: Fixed-wing/rotary, on-ground/airborne, type if identifiable
   - DEFENSIVE POSITION: Dug-in/surface, crew-served weapons indicators, fields of fire
   - RADAR/EW: Antenna type, estimated frequency band, operational status indicators

3. TACTICAL SIGNIFICANCE: Rate each object's impact on friendly operations:
   - CRITICAL: Can shoot down our aircraft or deny airspace (SAM, AAA, fighter aircraft)
   - HIGH: Can affect mission success (C2 nodes, radar, EW systems, fuel/ammo depots)
   - MEDIUM: Affects tactical picture (troop concentrations, vehicle staging areas)
   - LOW: Contextual value (individual vehicles, routine activity)

4. TERRAIN & WEATHER ASSESSMENT: How do conditions affect BOTH friendly and adversary operations?

5. PATTERN ANALYSIS: What does the arrangement of objects tell you? Dispersed vs concentrated
   forces indicate defensive vs offensive posture. Fresh tracks indicate recent movement.

6. RECOMMENDED COLLECTION: What follow-up imagery or SIGINT would confirm or deny your findings?

Respond ONLY with valid JSON matching this schema:
{
  "detected_objects": [{"type": "...", "confidence": 0-100, "description": "...",
    "military_significance": "none|low|medium|high|critical",
    "approximate_location": "...", "tactical_implications": "..."}],
  "terrain_assessment": "...",
  "weather_visibility": "...",
  "threat_level": "low|medium|high|critical",
  "force_posture_assessment": "offensive|defensive|transitional|unknown",
  "confidence_score": 0-100,
  "recommended_actions": ["..."],
  "collection_recommendations": ["..."],
  "summary": "..."
}"""


def analyze_drone_image(image_bytes: bytes, context: str = "",
                        media_type: str = "image/jpeg") -> dict:
    """Analyze a drone-captured image for military intelligence."""
    user_msg = ("PRIORITY IMINT REQUEST — Analyze this drone reconnaissance image. "
                "Apply full IMINT methodology. Miss nothing. Every object, every shadow, "
                "every track mark matters. Brief this like you're presenting to the CFACC.")
    if context:
        user_msg += f"\n\nOPERATIONAL CONTEXT: {context}"
    text = _invoke_nova_vision(IMAGE_ANALYSIS_PROMPT, user_msg, image_bytes, media_type)
    result = _parse_json_response(text)
    result["analysis_type"] = "drone_image"
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    return result


# ───────────────────────────────────────────────────────────
# 2) Satellite Imagery Analysis
# ───────────────────────────────────────────────────────────

SATELLITE_ANALYSIS_PROMPT = """You are a SENIOR STRATEGIC INTELLIGENCE ANALYST at the National
Geospatial-Intelligence Agency (NGA), GS-15, specializing in overhead imagery interpretation
for theater-level military operations. You have 20+ years analyzing satellite imagery for
CENTCOM, EUCOM, and INDOPACOM, including pre-strike target development and battle damage
assessment (BDA).

ANALYZE THIS SATELLITE/OVERHEAD IMAGE USING NGA STANDARDS:

1. INSTALLATION IDENTIFICATION: Military bases, airfields, naval facilities, radar sites,
   C2 bunkers. Note construction stage (operational, under construction, abandoned).
   Identify hardened vs soft targets. Estimate garrison size from facility footprint.

2. ORDER OF BATTLE (ORBAT) INDICATORS:
   - Count ALL vehicles. Differentiate armored, soft-skin, logistics, and specialty.
   - Estimate unit type and size from vehicle mix (e.g., 14 tanks + 20 BMPs = battalion task force)
   - Note staging patterns: vehicles in motor pool = garrison; vehicles dispersed = alert posture

3. AIR DEFENSE ASSESSMENT:
   - Identify SAM sites by characteristic deployment patterns (SA-2 Star of David, SA-6 triangle, etc.)
   - Locate AAA positions, particularly around high-value installations
   - Map radar installations and estimate coverage arcs
   - THIS IS LIFE-OR-DEATH FOR PILOTS — be thorough

4. INFRASTRUCTURE & LOGISTICS:
   - Roads, bridges, rail lines — capacity and condition
   - Supply depots, fuel storage, ammunition storage areas (ASAs)
   - Port facilities and anchorages
   - Power generation and distribution

5. CHANGE DETECTION: If previous context provided, identify ALL changes.
   New construction, vehicle movement, defensive hardening, capability upgrades.

6. CAMOUFLAGE, CONCEALMENT & DECEPTION (CC&D): Look for decoys, concealment nets,
   dummy positions. Anything that looks "too perfect" or "too exposed" may be a deception.

Respond ONLY with valid JSON:
{
  "installations": [{"type": "...", "description": "...", "coordinates_in_image": "...",
    "significance": "...", "operational_status": "...", "estimated_garrison": "..."}],
  "vehicles": [{"type": "...", "count": 0, "activity": "...", "description": "...",
    "unit_assessment": "..."}],
  "defensive_positions": [{"type": "...", "description": "...", "threat_level": "...",
    "engagement_envelope": "...", "priority_for_sead": "..."}],
  "infrastructure": [{"type": "...", "description": "...", "operational_impact": "...",
    "target_value": "..."}],
  "terrain_analysis": "...",
  "change_detection": "...",
  "cc_and_d_assessment": "...",
  "overall_assessment": "...",
  "threat_level": "low/medium/high/critical",
  "intelligence_value": "low/medium/high/critical",
  "recommended_actions": ["..."],
  "collection_gaps": ["..."]
}"""


def analyze_satellite_image(image_bytes: bytes, region: str = "",
                            prev_context: str = "",
                            media_type: str = "image/jpeg") -> dict:
    """Analyze satellite imagery for strategic intelligence."""
    user_msg = ("STRATEGIC IMINT REQUEST — Analyze this satellite imagery for theater-level "
                "intelligence. Apply NGA-standard methodology. Identify EVERY installation, "
                "vehicle, defensive position, and infrastructure element. Map the IADS. "
                "Brief this like you're updating the Joint Intelligence Preparation of the Operational Environment (JIPOE).")
    if region:
        user_msg += f"\nAREA OF OPERATIONS: {region}"
    if prev_context:
        user_msg += f"\nPREVIOUS ASSESSMENT (for change detection): {prev_context}"
    text = _invoke_nova_vision(SATELLITE_ANALYSIS_PROMPT, user_msg, image_bytes, media_type)
    result = _parse_json_response(text)
    result["analysis_type"] = "satellite_imagery"
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    return result


# ───────────────────────────────────────────────────────────
# 3) Video Frame Analysis
# ───────────────────────────────────────────────────────────

VIDEO_FRAME_PROMPT = """You are a SENIOR FULL MOTION VIDEO (FMV) ANALYST at a Distributed
Common Ground System (DCGS), with 15+ years of real-time FMV exploitation supporting
strike and ISR missions. You have provided kill-chain support for MQ-9 and AC-130 operations.

ANALYZE THIS SURVEILLANCE VIDEO FRAME WITH FMV EXPLOITATION STANDARDS:

1. MOVING OBJECTS — TRACK EVERYTHING:
   - Identify vehicle type, direction of travel, estimated speed
   - Note formation (convoy, staggered, single vehicle)
   - Is this tactical movement or routine traffic? Military vehicles on improved roads
     at night = tactical movement. Commercial trucks during daytime = likely routine.

2. PERSONNEL ACTIVITY — BEHAVIOR ANALYSIS:
   - Count with MIN/MAX estimates (not exact — you're looking at pixels)
   - Activity classification: static/patrolling/emplacing/loading-unloading/fleeing
   - Armed indicators: long objects near personnel, crew-served weapon silhouettes
   - Hostile indicators: coordinated movement, security posture, checkpoint operations

3. PATTERN OF LIFE vs ANOMALY:
   - Is this normal activity for the area/time? Or is this unusual?
   - Sudden displacement = reacting to something (our collection? an event?)
   - Empty area that should have activity = possible IED/ambush setup

4. ENGAGEMENT ASSESSMENT (if applicable):
   - Are there collateral damage concerns (civilians, structures, vehicles)?
   - Can you achieve positive identification (PID) from this frame?
   - What additional frames/angles needed to confirm PID?

5. CONTINUITY: This is frame {frame_num} of {total}. Note what changed from
   previous frames (if multi-frame collection).

Respond ONLY with valid JSON:
{
  "moving_objects": [{"type": "...", "direction": "...", "speed_estimate": "...",
    "description": "...", "military_assessment": "..."}],
  "personnel": [{"count": "min-max", "activity": "...", "threat_assessment": "...",
    "armed_indicators": "...", "pid_status": "confirmed|probable|unable"}],
  "activity_pattern": "...",
  "pattern_of_life_assessment": "normal|anomalous|insufficient_data",
  "threat_indicators": ["..."],
  "threat_level": "low/medium/high/critical",
  "collateral_concerns": "...",
  "tracking_recommendations": ["..."],
  "additional_collection_needed": ["..."],
  "summary": "..."
}"""


def analyze_video_frame(frame_bytes: bytes, frame_number: int = 0,
                        total_frames: int = 0,
                        media_type: str = "image/jpeg") -> dict:
    """Analyze a single video frame for intelligence."""
    prompt = VIDEO_FRAME_PROMPT.replace("{frame_num}", str(frame_number)).replace("{total}", str(total_frames))
    user_msg = (f"FMV EXPLOITATION — Frame {frame_number}/{total_frames}. "
                "Apply full FMV analysis methodology. Track every mover. "
                "Assess every personnel grouping. If you can't achieve PID, say so — "
                "don't guess. Lives depend on your accuracy.")
    text = _invoke_nova_vision(prompt, user_msg, frame_bytes, media_type)
    result = _parse_json_response(text)
    result["analysis_type"] = "video_frame"
    result["frame_number"] = frame_number
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    return result


# ───────────────────────────────────────────────────────────
# 4) Sensor Log Analysis (text-only)
# ───────────────────────────────────────────────────────────

SENSOR_LOG_PROMPT = """You are a SENIOR ELECTRONIC WARFARE OFFICER (EWO) and SIGINT analyst,
O-5 grade, with 18+ years experience in tactical electronic warfare, signals intelligence,
and electromagnetic spectrum operations. You have served in EC-130H Compass Call, EA-18G
Growler, and ground-based EW units.

ANALYZE THESE SENSOR LOGS WITH EW/SIGINT EXPERTISE:

1. GPS ANALYSIS:
   - Position drift patterns: Is this multipath, ionospheric, or DELIBERATE JAMMING?
   - GPS jamming has characteristic signatures: sudden onset, uniform degradation across
     all channels, correlation with RF spectrum anomalies in L1/L2 bands
   - GPS spoofing: gradual drift, position jumps to implausible locations

2. RF SPECTRUM ANALYSIS:
   - Classify emitters: radar (pulsed), communications (continuous), jamming (broadband/spot)
   - Known threat emitter libraries: SA-2 Fan Song (E/F band), SA-6 Straight Flush (H band),
     SA-8 Land Roll (J band), SA-11 Fire Dome (H/I band)
   - New/unknown emitters: characterize PRF, pulse width, scan rate

3. ELECTROMAGNETIC ORDER OF BATTLE (EOB):
   - Correlate sensor readings to build a picture of adversary EW/radar deployment
   - Identify command radar vs fire control radar — fire control means targeting

4. EQUIPMENT HEALTH:
   - Distinguish between equipment malfunction and adversary-induced degradation
   - If GPS and compass both degrade simultaneously, it's probably jamming, not hardware

5. OPERATIONAL IMPACT:
   - How do these readings affect mission survivability?
   - What mode changes or countermeasures should the pilot employ?
   - Is the drone still effective in this EW environment?

Respond ONLY with valid JSON:
{
  "anomalies": [{"sensor": "...", "reading": "...", "severity": "low|medium|high|critical",
    "probable_cause": "...", "confidence": 0-100, "ew_assessment": "..."}],
  "threat_indicators": [{"type": "...", "confidence": 0-100, "description": "...",
    "threat_system_assessment": "...", "engagement_risk": "..."}],
  "electromagnetic_order_of_battle": [{"emitter_type": "...", "estimated_location": "...",
    "threat_level": "...", "countermeasure": "..."}],
  "equipment_status": [{"sensor": "...", "status": "nominal|degraded|failed",
    "cause": "hardware|environmental|adversary_action", "recommendation": "..."}],
  "environmental_factors": ["..."],
  "overall_assessment": "...",
  "ew_environment_classification": "permissive|contested|denied",
  "alert_level": "normal/elevated/high/critical",
  "recommended_actions": ["..."],
  "countermeasures": ["..."]
}"""


def analyze_sensor_logs(log_data: str, sensor_types: list[str] | None = None) -> dict:
    """Analyze sensor log data for anomalies and threats."""
    user_msg = (f"EW/SIGINT ANALYSIS REQUEST — Analyze these sensor logs for threat indicators, "
                f"jamming signatures, and electromagnetic order of battle development.\n\n"
                f"SENSOR DATA:\n{log_data}")
    if sensor_types:
        user_msg += f"\nACTIVE SENSOR TYPES: {', '.join(sensor_types)}"
    user_msg += ("\n\nPRIORITY: Determine if this is an EW-contested environment. "
                 "If jamming is detected, recommend countermeasures IMMEDIATELY.")
    text = _invoke_nova_vision(SENSOR_LOG_PROMPT, user_msg)
    result = _parse_json_response(text)
    result["analysis_type"] = "sensor_logs"
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    return result


# ───────────────────────────────────────────────────────────
# 5) Intelligence Report Generation
# ───────────────────────────────────────────────────────────

REPORT_PROMPT = """You are a SENIOR ALL-SOURCE INTELLIGENCE ANALYST (O-6 / GS-15) at a
Joint Intelligence Center, responsible for producing the Commander's Daily Intelligence
Brief and Intelligence Summaries (INTSUMs) for a Joint Task Force Commander (3-star).

You have 25 years of all-source analysis experience across HUMINT, SIGINT, IMINT, MASINT,
and OSINT disciplines. You've written INTSUMs for CENTCOM, AFRICOM, and INDOPACOM operations.

GENERATE AN INTELLIGENCE SUMMARY FOLLOWING JOINT PUBLICATION 2-01 STANDARDS:

1. EXECUTIVE SUMMARY: 3-4 sentences. Commander reads ONLY this if short on time.
   Lead with the most significant threat or change. No jargon — clear, direct language.

2. SITUATION OVERVIEW: Current operational picture based on ALL available intelligence.
   What is the adversary doing? What do their actions indicate about their intent?

3. THREAT ASSESSMENT: Prioritized by immediacy and lethality.
   - AIR THREATS: SAMs, AAA, fighter aircraft, EW systems (affects drone operations directly)
   - GROUND THREATS: Force dispositions, defensive preparations, offensive indicators
   - EW/CYBER: Jamming, spoofing, cyber threats to our C2 systems
   Rate each: CRITICAL / HIGH / MEDIUM / LOW with specific basis for rating.

4. KEY FINDINGS: Numbered list. Each finding must be:
   - Source-attributed (IMINT, SIGINT, sensor data, etc.)
   - Time-stamped (when observed)
   - Assessed for confidence (HIGH: multiple corroborating sources / MEDIUM: single reliable source / LOW: uncorroborated)

5. ANALYSIS: What do the findings MEAN for the commander's decision space?
   Connect the dots between different INT sources. A radar installation (IMINT) + GPS jamming
   (sensor data) + increased comm chatter (SIGINT) = INTEGRATED AIR DEFENSE SYSTEM ACTIVATION.

6. RECOMMENDATIONS: Specific, actionable steps. Not "increase monitoring" — instead:
   "Task MQ-9 orbit over grid XX for 24-hour coverage of SAM battery relocation activity"

7. COLLECTION GAPS: What we DON'T know and how to fill those gaps.

Respond ONLY with valid JSON:
{
  "report_id": "...",
  "classification": "UNCLASSIFIED//FOR OFFICIAL USE ONLY",
  "title": "...",
  "executive_summary": "...",
  "situation_overview": "...",
  "threat_assessment": {"air_threats": "...", "ground_threats": "...", "ew_cyber_threats": "...",
    "overall_level": "...", "details": "..."},
  "key_findings": [{"finding": "...", "source": "...", "confidence": "high|medium|low", "timestamp": "..."}],
  "analysis": "...",
  "adversary_intent_assessment": "...",
  "recommendations": [{"action": "...", "priority": "immediate|short_term|long_term", "rationale": "..."}],
  "collection_gaps": [{"gap": "...", "recommended_collection": "...", "priority": "..."}],
  "confidence_level": "low/medium/high"
}"""


def generate_intel_report(analyses: list[dict], mission_context: str = "") -> dict:
    """Generate a compiled intelligence report from multiple analyses."""
    data_summary = json.dumps(analyses, indent=2, default=str)
    user_msg = (f"INTSUM REQUEST — Compile an intelligence summary from these {len(analyses)} "
                f"multi-source analysis products.\n\nANALYSIS DATA:\n{data_summary}")
    if mission_context:
        user_msg += f"\n\nMISSION CONTEXT: {mission_context}"
    user_msg += ("\n\nThis INTSUM will be briefed to the JTF Commander in 30 minutes. "
                 "Correlate sources. Identify adversary intent. Be decisive in your assessments.")
    text = _invoke_nova_vision(REPORT_PROMPT, user_msg)
    result = _parse_json_response(text)
    result["analysis_type"] = "intel_report"
    result["source_count"] = len(analyses)
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    return result


# ───────────────────────────────────────────────────────────
# 6) Terrain Map Analysis
# ───────────────────────────────────────────────────────────

TERRAIN_PROMPT = """You are a SENIOR TERRAIN ANALYST at the Army Geospatial Center with
20+ years supporting operational planning for airborne, air assault, and UAS operations.
You are the go-to expert for OAKOC analysis (Observation, Avenues of Approach, Key terrain,
Obstacles, Cover & concealment).

ANALYZE THIS TERRAIN/TOPOGRAPHIC MAP USING MILITARY TERRAIN ANALYSIS STANDARDS:

1. OAKOC ANALYSIS:
   - OBSERVATION & FIELDS OF FIRE: Where can the adversary see and shoot from?
     Where are dead space and blind spots that friendly forces can exploit?
   - AVENUES OF APPROACH: Ground and air corridors. Rate as mobility corridors for
     wheeled, tracked, and dismounted. Identify air avenues for drone ingress/egress.
   - KEY TERRAIN: Terrain that provides a marked advantage to whoever controls it.
     Hilltops, pass entrances, bridge sites, road junctions.
   - OBSTACLES: Natural (rivers, steep slopes, dense vegetation) and man-made.
     Can they be bypassed? What engineer assets needed to breach?
   - COVER & CONCEALMENT: Where can forces hide from observation (concealment)
     and from fire (cover)? Rate concealment quality for different platforms.

2. LANDING ZONE / DROP ZONE ASSESSMENT:
   - Size, slope, surface, surroundings, obstacles (5 S's)
   - Approach and departure axis considering prevailing winds
   - Security considerations (can the LZ be observed/fired upon?)

3. DRONE OPERATION IMPACT:
   - Turbulence zones (lee side of ridges, canyon effects)
   - Radar masking opportunities (terrain between drone and known threats)
   - Communication dead zones (terrain blocking line-of-sight to GCS)
   - Emergency landing options

4. ELEVATION PROFILE:
   - Minimum safe altitude for terrain clearance
   - Transition altitudes at terrain features
   - Impact on fuel consumption (climbing vs terrain-following)

Respond ONLY with valid JSON:
{
  "terrain_type": "...",
  "oakoc_analysis": {"observation": "...", "avenues_of_approach": "...",
    "key_terrain": ["..."], "obstacles": ["..."], "cover_concealment": "..."},
  "traversability": {"ground_wheeled": "...", "ground_tracked": "...",
    "ground_dismounted": "...", "air": "..."},
  "key_features": [{"type": "...", "description": "...", "tactical_significance": "...",
    "who_benefits": "friendly|adversary|both"}],
  "landing_zones": [{"location": "...", "suitability": "...", "size_estimate": "...",
    "approach_axis": "...", "hazards": ["..."], "security_assessment": "..."}],
  "concealment_areas": ["..."],
  "obstacles": ["..."],
  "elevation_assessment": "...",
  "drone_operation_impact": {"turbulence_zones": "...", "radar_masking": "...",
    "comm_dead_zones": "...", "emergency_landing": "..."},
  "recommended_routes": ["..."],
  "minimum_safe_altitude": "...",
  "overall_assessment": "..."
}"""


def analyze_terrain_map(image_bytes: bytes, region: str = "",
                        media_type: str = "image/jpeg") -> dict:
    """Analyze a terrain/topographic map image."""
    user_msg = ("TERRAIN ANALYSIS REQUEST — Conduct full OAKOC analysis of this terrain map "
                "for drone and air operations planning. Identify every feature that affects "
                "mission survivability. This will be used for route planning and LZ selection.")
    if region:
        user_msg += f"\nAREA OF OPERATIONS: {region}"
    text = _invoke_nova_vision(TERRAIN_PROMPT, user_msg, image_bytes, media_type)
    result = _parse_json_response(text)
    result["analysis_type"] = "terrain_map"
    result["timestamp"] = datetime.now(timezone.utc).isoformat()
    return result
