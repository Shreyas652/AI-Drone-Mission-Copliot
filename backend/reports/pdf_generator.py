"""PDF Mission Report Generator.

Produces professional, military-style PDF mission briefings using ReportLab.
Includes risk assessment, weather conditions, drone telemetry, agent decisions,
and route information in a structured operations order format.
"""

import io
import logging
import time
from datetime import datetime, timezone
from typing import Any

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch, mm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

logger = logging.getLogger(__name__)


# ─── Color Scheme ───────────────────────────────────────────────────────────────

DARK_BG = colors.HexColor("#0d1117")
HEADER_BG = colors.HexColor("#161b22")
ACCENT = colors.HexColor("#58a6ff")
GREEN = colors.HexColor("#3fb950")
YELLOW = colors.HexColor("#d29922")
RED = colors.HexColor("#f85149")
TEXT = colors.HexColor("#e6edf3")
DIM = colors.HexColor("#8b949e")


def _risk_color(score: int):
    if score > 60:
        return RED
    elif score > 35:
        return YELLOW
    return GREEN


def _build_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        "MissionTitle", fontName="Helvetica-Bold", fontSize=18,
        textColor=ACCENT, spaceAfter=6,
    ))
    styles.add(ParagraphStyle(
        "SectionHead", fontName="Helvetica-Bold", fontSize=12,
        textColor=ACCENT, spaceBefore=14, spaceAfter=6,
        borderPadding=(0, 0, 2, 0),
    ))
    styles.add(ParagraphStyle(
        "BodyText2", fontName="Helvetica", fontSize=9,
        textColor=colors.black, leading=12,
    ))
    styles.add(ParagraphStyle(
        "SmallBold", fontName="Helvetica-Bold", fontSize=9,
        textColor=colors.black,
    ))
    styles.add(ParagraphStyle(
        "Classification", fontName="Helvetica-Bold", fontSize=8,
        textColor=RED, alignment=1,
    ))
    return styles


def generate_mission_report(
    mission: dict[str, Any] | None = None,
    drones: list[dict[str, Any]] | None = None,
    risk: dict[str, Any] | None = None,
    weather: dict[str, Any] | None = None,
    agent_decisions: dict[str, Any] | None = None,
    multi_agent_briefs: dict[str, Any] | None = None,
) -> bytes:
    """Generate a PDF mission report and return it as bytes."""
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("reportlab is not installed. Run: pip install reportlab")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        topMargin=20 * mm, bottomMargin=20 * mm,
        leftMargin=15 * mm, rightMargin=15 * mm,
    )
    styles = _build_styles()
    story = []

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")

    # ── Classification Banner ──
    story.append(Paragraph("UNCLASSIFIED // FOR EXERCISE USE ONLY", styles["Classification"]))
    story.append(Spacer(1, 6))

    # ── Title ──
    title = (mission or {}).get("name", "MISSION REPORT")
    story.append(Paragraph(f"MISSION BRIEFING: {title}", styles["MissionTitle"]))
    story.append(Paragraph(f"Generated: {now} | AI UAV Mission Safety Platform", styles["BodyText2"]))
    story.append(Spacer(1, 10))

    # ── Mission Summary ──
    if mission:
        story.append(Paragraph("1. MISSION SUMMARY", styles["SectionHead"]))
        mission_data = [
            ["Parameter", "Value"],
            ["Mission ID", str(mission.get("mission_id", "N/A"))],
            ["Priority", str(mission.get("priority", "medium")).upper()],
            ["Status", str(mission.get("status", "planned")).upper()],
            ["Origin", f"{mission.get('origin', {}).get('lat', 'N/A')}, {mission.get('origin', {}).get('lon', 'N/A')}"],
            ["Destination", f"{mission.get('destination', {}).get('lat', 'N/A')}, {mission.get('destination', {}).get('lon', 'N/A')}"],
            ["Altitude", f"{mission.get('altitude', 300)}m"],
        ]
        t = Table(mission_data, colWidths=[120, 350])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), TEXT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, DIM),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(t)
        story.append(Spacer(1, 8))

    # ── Drone Status ──
    if drones:
        story.append(Paragraph("2. DRONE STATUS", styles["SectionHead"]))
        drone_data = [["Drone ID", "Position", "Alt (m)", "Speed (km/h)", "Battery", "Status"]]
        for d in drones:
            bat = d.get("battery", 0)
            bat_str = f"{bat:.0f}%"
            drone_data.append([
                d.get("drone_id", "?"),
                f"{d.get('lat', 0):.4f}, {d.get('lon', 0):.4f}",
                f"{d.get('altitude', 0):.0f}",
                f"{d.get('speed', 0):.0f}",
                bat_str,
                d.get("status", "unknown").upper(),
            ])
        t = Table(drone_data, colWidths=[80, 110, 50, 70, 55, 60])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), TEXT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, DIM),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(t)
        story.append(Spacer(1, 8))

    # ── Risk Assessment ──
    if risk:
        story.append(Paragraph("3. RISK ASSESSMENT", styles["SectionHead"]))
        r = risk.get("risk", risk)
        score = r.get("composite_risk", r.get("risk_score", 0))
        level = r.get("risk_level", "N/A")
        risk_info = [
            ["Metric", "Value"],
            ["Composite Risk Score", f"{score}/100"],
            ["Risk Level", level.upper()],
            ["Decision", str(r.get("recommendation", r.get("decision", "N/A")))],
        ]
        breakdown = r.get("breakdown", {})
        if breakdown:
            for key, val in breakdown.items():
                risk_info.append([key.title(), f"{val}/100"])

        t = Table(risk_info, colWidths=[150, 320])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), TEXT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, DIM),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(t)

        factors = r.get("threat_factors", r.get("factors", []))
        if factors:
            story.append(Spacer(1, 4))
            story.append(Paragraph("<b>Threat Factors:</b>", styles["SmallBold"]))
            for f in factors[:8]:
                story.append(Paragraph(f"  - {f}", styles["BodyText2"]))
        story.append(Spacer(1, 8))

    # ── Weather Conditions ──
    if weather:
        story.append(Paragraph("4. WEATHER CONDITIONS", styles["SectionHead"]))
        wx_data = [
            ["Parameter", "Value"],
            ["Temperature", f"{weather.get('temperature_c', weather.get('temperature', 'N/A'))}°C"],
            ["Wind Speed", f"{weather.get('wind_speed_kmh', weather.get('wind_speed', 0))} km/h"],
            ["Wind Gusts", f"{weather.get('wind_gusts_kmh', weather.get('gusts', 0))} km/h"],
            ["Visibility", f"{weather.get('visibility', weather.get('visibility_km', 'N/A'))} km"],
            ["Cloud Cover", f"{weather.get('cloud_cover_pct', weather.get('cloud_cover', 0))}%"],
            ["Precipitation", f"{weather.get('precipitation_mm', weather.get('precipitation', 0))} mm"],
            ["Condition", str(weather.get("weather_description", weather.get("condition", "N/A")))],
        ]
        t = Table(wx_data, colWidths=[150, 320])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), TEXT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, DIM),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(t)
        story.append(Spacer(1, 8))

    # ── Agent Decisions (OODA) ──
    if agent_decisions:
        story.append(Paragraph("5. OODA AGENT DECISIONS", styles["SectionHead"]))
        decisions = agent_decisions if isinstance(agent_decisions, dict) else {}
        for drone_id, dec in decisions.items():
            story.append(Paragraph(
                f"<b>{drone_id}</b>: {dec.get('action_type', 'N/A')} "
                f"({dec.get('severity', 'N/A')}) — Risk {dec.get('risk_score', 0)}/100",
                styles["BodyText2"],
            ))
            if dec.get("reasoning"):
                story.append(Paragraph(f"  Reasoning: {dec['reasoning']}", styles["BodyText2"]))
        if not decisions:
            story.append(Paragraph("No active agent decisions.", styles["BodyText2"]))
        story.append(Spacer(1, 8))

    # ── Multi-Agent Coordination Brief ──
    if multi_agent_briefs:
        story.append(Paragraph("6. MULTI-AGENT COORDINATION BRIEF", styles["SectionHead"]))
        for drone_id, brief in multi_agent_briefs.items():
            rec = brief.get("recommendation", "N/A")
            composite = brief.get("composite_risk", 0)
            story.append(Paragraph(
                f"<b>{drone_id}</b>: {rec} — Composite Risk {composite}/100 "
                f"(Weather: {brief.get('weather_risk', 0)}, Threat: {brief.get('threat_risk', 0)}, "
                f"Logistics: {brief.get('logistics_risk', 0)})",
                styles["BodyText2"],
            ))
            for key in ["weather_advisory", "threat_advisory", "logistics_advisory"]:
                if brief.get(key):
                    story.append(Paragraph(f"  {key.replace('_', ' ').title()}: {brief[key]}", styles["BodyText2"]))
        story.append(Spacer(1, 8))

    # ── Footer ──
    story.append(Spacer(1, 20))
    story.append(Paragraph("--- END OF REPORT ---", styles["Classification"]))
    story.append(Paragraph(
        "This report was generated by the AI UAV Mission Safety & Risk Intelligence Platform "
        "using Amazon Nova AI. All assessments are AI-assisted and should be validated by qualified personnel.",
        styles["BodyText2"],
    ))

    doc.build(story)
    return buf.getvalue()
