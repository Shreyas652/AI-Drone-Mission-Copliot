"""Global air-defense and radar threat database.

Publicly available data sourced from IISS Military Balance, SIPRI databases,
CSIS Missile Defense Project, and open-source intelligence (OSINT).
All data reflects publicly disclosed positions and estimated capability rings.
Positions are approximate and may not reflect current operational deployments.

This is demonstration data for hackathon purposes.
"""

from __future__ import annotations

# ── Known SAM / Air-Defense system types with threat parameters ──
SAM_SYSTEMS = {
    "S-400":    {"range_km": 250, "altitude_max_m": 30000, "threat_level": "critical", "description": "S-400 Triumf long-range SAM"},
    "S-300":    {"range_km": 150, "altitude_max_m": 25000, "threat_level": "critical", "description": "S-300 long-range SAM"},
    "Patriot":  {"range_km": 160, "altitude_max_m": 24000, "threat_level": "critical", "description": "MIM-104 Patriot"},
    "THAAD":    {"range_km": 200, "altitude_max_m": 150000, "threat_level": "critical", "description": "Terminal High Altitude Area Defense"},
    "Iron Dome":{"range_km": 70,  "altitude_max_m": 10000, "threat_level": "high",     "description": "Iron Dome short-range defense"},
    "NASAMS":   {"range_km": 25,  "altitude_max_m": 16000, "threat_level": "high",     "description": "NASAMS medium-range SAM"},
    "Pantsir":  {"range_km": 20,  "altitude_max_m": 15000, "threat_level": "high",     "description": "Pantsir-S1 SHORAD"},
    "Hawk":     {"range_km": 45,  "altitude_max_m": 18000, "threat_level": "high",     "description": "MIM-23 Hawk medium-range SAM"},
    "SA-8":     {"range_km": 12,  "altitude_max_m": 6000,  "threat_level": "medium",   "description": "SA-8 Gecko tactical SAM"},
    "Tor":      {"range_km": 16,  "altitude_max_m": 10000, "threat_level": "medium",   "description": "Tor-M2 short-range SAM"},
    "Buk":      {"range_km": 50,  "altitude_max_m": 25000, "threat_level": "high",     "description": "Buk-M2/M3 medium-range SAM"},
    "HQ-9":     {"range_km": 200, "altitude_max_m": 30000, "threat_level": "critical", "description": "HQ-9 long-range SAM (Chinese)"},
    "HQ-22":    {"range_km": 100, "altitude_max_m": 25000, "threat_level": "high",     "description": "HQ-22 medium-range SAM"},
    "Crotale":  {"range_km": 11,  "altitude_max_m": 6000,  "threat_level": "medium",   "description": "Crotale short-range SAM"},
    "Radar":    {"range_km": 80,  "altitude_max_m": 30000, "threat_level": "low",      "description": "Surveillance radar (no engagement)"},
    "EW":       {"range_km": 100, "altitude_max_m": 50000, "threat_level": "medium",   "description": "Electronic warfare / jammer"},
}

# ── Global threat zones — Publicly known approximate positions ──
# Sources: IISS Military Balance, CSIS, OSINT satellite imagery analysis
# NOTE: These are approximate demonstration positions for educational/hackathon use.
GLOBAL_THREAT_ZONES: list[dict] = [
    # --- Eastern Europe / Ukraine theater ---
    {"id": "RU-S400-KALININGRAD", "lat": 54.71, "lon": 20.51, "system": "S-400", "country": "Russia", "region": "Eastern Europe", "notes": "Kaliningrad exclave — covers Baltic approaches"},
    {"id": "RU-S400-CRIMEA", "lat": 44.95, "lon": 33.77, "system": "S-400", "country": "Russia", "region": "Eastern Europe", "notes": "Crimea — covers Black Sea"},
    {"id": "RU-S300-MOSCOW", "lat": 55.75, "lon": 37.62, "system": "S-300", "country": "Russia", "region": "Eastern Europe", "notes": "Moscow air defense ring"},
    {"id": "RU-PANTSIR-HMEIMIM", "lat": 35.41, "lon": 35.95, "system": "Pantsir", "country": "Russia", "region": "Middle East", "notes": "Hmeimim airbase, Syria"},
    {"id": "UA-NASAMS-KYIV", "lat": 50.45, "lon": 30.52, "system": "NASAMS", "country": "Ukraine", "region": "Eastern Europe", "notes": "Kyiv area defense"},
    {"id": "UA-PATRIOT-KYIV", "lat": 50.40, "lon": 30.60, "system": "Patriot", "country": "Ukraine", "region": "Eastern Europe", "notes": "Donated Patriot systems"},
    {"id": "PL-PATRIOT-RZESZOW", "lat": 50.03, "lon": 22.00, "system": "Patriot", "country": "Poland", "region": "Eastern Europe", "notes": "NATO eastern flank"},
    {"id": "RO-PATRIOT-DEVESELU", "lat": 43.76, "lon": 24.27, "system": "Patriot", "country": "Romania", "region": "Eastern Europe", "notes": "Aegis Ashore site"},

    # --- Middle East ---
    {"id": "SA-PATRIOT-RIYADH", "lat": 24.77, "lon": 46.74, "system": "Patriot", "country": "Saudi Arabia", "region": "Middle East", "notes": "Capital defense"},
    {"id": "SA-PATRIOT-DHAHRAN", "lat": 26.27, "lon": 50.21, "system": "Patriot", "country": "Saudi Arabia", "region": "Middle East", "notes": "Eastern Province oil facilities"},
    {"id": "SA-HAWK-YANBU", "lat": 24.09, "lon": 38.06, "system": "Hawk", "country": "Saudi Arabia", "region": "Middle East", "notes": "Red Sea coast defense"},
    {"id": "AE-THAAD-ABUDHABI", "lat": 24.45, "lon": 54.65, "system": "THAAD", "country": "UAE", "region": "Middle East", "notes": "Abu Dhabi THAAD battery"},
    {"id": "AE-PATRIOT-ALJAFRA", "lat": 23.93, "lon": 55.18, "system": "Patriot", "country": "UAE", "region": "Middle East", "notes": "Al Dhafra Air Base"},
    {"id": "IL-IRONDOME-SDEROT", "lat": 31.52, "lon": 34.60, "system": "Iron Dome", "country": "Israel", "region": "Middle East", "notes": "Gaza border defense"},
    {"id": "IL-IRONDOME-ASHKELON", "lat": 31.67, "lon": 34.57, "system": "Iron Dome", "country": "Israel", "region": "Middle East", "notes": "Southern Israel"},
    {"id": "IL-PATRIOT-HAIFA", "lat": 32.80, "lon": 35.00, "system": "Patriot", "country": "Israel", "region": "Middle East", "notes": "Northern defense"},
    {"id": "IR-S300-ISFAHAN", "lat": 32.65, "lon": 51.68, "system": "S-300", "country": "Iran", "region": "Middle East", "notes": "Nuclear facility defense"},
    {"id": "IR-S300-BUSHEHR", "lat": 28.97, "lon": 50.83, "system": "S-300", "country": "Iran", "region": "Middle East", "notes": "Bushehr nuclear plant"},
    {"id": "IR-RADAR-BANDAR", "lat": 27.19, "lon": 56.28, "system": "Radar", "country": "Iran", "region": "Middle East", "notes": "Strait of Hormuz surveillance"},
    {"id": "SY-S300-MASYAF", "lat": 35.06, "lon": 36.34, "system": "S-300", "country": "Syria", "region": "Middle East", "notes": "Russian-supplied S-300"},

    # --- East Asia / Pacific ---
    {"id": "CN-HQ9-HAINAN", "lat": 18.25, "lon": 109.50, "system": "HQ-9", "country": "China", "region": "East Asia", "notes": "South China Sea — Hainan Island"},
    {"id": "CN-HQ9-WOODY", "lat": 16.83, "lon": 112.33, "system": "HQ-9", "country": "China", "region": "East Asia", "notes": "Woody Island, Paracel Islands"},
    {"id": "CN-HQ22-FUJIAN", "lat": 25.00, "lon": 118.50, "system": "HQ-22", "country": "China", "region": "East Asia", "notes": "Fujian — Taiwan Strait coverage"},
    {"id": "CN-RADAR-FIERY", "lat": 9.89, "lon": 114.08, "system": "Radar", "country": "China", "region": "East Asia", "notes": "Fiery Cross Reef surveillance radar"},
    {"id": "CN-EW-MISCHIEF", "lat": 9.90, "lon": 115.53, "system": "EW", "country": "China", "region": "East Asia", "notes": "Mischief Reef EW installation"},
    {"id": "TW-PATRIOT-TAIPEI", "lat": 25.03, "lon": 121.57, "system": "Patriot", "country": "Taiwan", "region": "East Asia", "notes": "Capital defense"},
    {"id": "TW-HAWK-HUALIEN", "lat": 23.97, "lon": 121.60, "system": "Hawk", "country": "Taiwan", "region": "East Asia", "notes": "Eastern coast defense"},
    {"id": "JP-PATRIOT-OKINAWA", "lat": 26.35, "lon": 127.77, "system": "Patriot", "country": "Japan", "region": "East Asia", "notes": "Kadena Air Base"},
    {"id": "JP-PATRIOT-TOKYO", "lat": 35.69, "lon": 139.69, "system": "Patriot", "country": "Japan", "region": "East Asia", "notes": "Tokyo metropolitan defense"},
    {"id": "KR-THAAD-SEONGJU", "lat": 35.60, "lon": 128.16, "system": "THAAD", "country": "South Korea", "region": "East Asia", "notes": "THAAD battery Seongju"},
    {"id": "KR-PATRIOT-OSAN", "lat": 37.09, "lon": 127.03, "system": "Patriot", "country": "South Korea", "region": "East Asia", "notes": "Osan Air Base"},

    # --- Korean DMZ ---
    {"id": "KP-S300-PYONGYANG", "lat": 39.02, "lon": 125.75, "system": "S-300", "country": "North Korea", "region": "East Asia", "notes": "Pyongyang air defense"},
    {"id": "KP-SA8-DMZ", "lat": 38.32, "lon": 126.70, "system": "SA-8", "country": "North Korea", "region": "East Asia", "notes": "Forward-deployed tactical SAMs"},
    {"id": "KP-RADAR-WONSAN", "lat": 39.17, "lon": 127.44, "system": "Radar", "country": "North Korea", "region": "East Asia", "notes": "East coast surveillance"},

    # --- Horn of Africa / Red Sea ---
    {"id": "DJ-US-LEMONNIER", "lat": 11.55, "lon": 43.14, "system": "Patriot", "country": "USA (Djibouti)", "region": "Horn of Africa", "notes": "Camp Lemonnier"},
    {"id": "YE-RADAR-HODEIDAH", "lat": 14.80, "lon": 42.95, "system": "Radar", "country": "Yemen (Houthi)", "region": "Horn of Africa", "notes": "Red Sea monitoring"},
    {"id": "YE-SA8-SANAA", "lat": 15.35, "lon": 44.21, "system": "SA-8", "country": "Yemen (Houthi)", "region": "Horn of Africa", "notes": "Captured SAM systems"},

    # --- NATO / Western Europe ---
    {"id": "TR-S400-ANKARA", "lat": 39.93, "lon": 32.86, "system": "S-400", "country": "Turkey", "region": "NATO", "notes": "Controversial S-400 purchase"},
    {"id": "GR-PATRIOT-CRETE", "lat": 35.41, "lon": 24.47, "system": "Patriot", "country": "Greece", "region": "NATO", "notes": "Eastern Mediterranean coverage"},
    {"id": "GR-CROTALE-ATHENS", "lat": 37.90, "lon": 23.73, "system": "Crotale", "country": "Greece", "region": "NATO", "notes": "Athens point defense"},
    {"id": "DE-PATRIOT-RAMSTEIN", "lat": 49.44, "lon": 7.60, "system": "Patriot", "country": "Germany", "region": "NATO", "notes": "Ramstein Air Base"},
    {"id": "NL-PATRIOT-EYGELSHOVEN", "lat": 50.92, "lon": 6.02, "system": "Patriot", "country": "Netherlands", "region": "NATO", "notes": "NATO integrated air defense"},

    # --- US CONUS ---
    {"id": "US-THAAD-GUAM", "lat": 13.44, "lon": 144.80, "system": "THAAD", "country": "USA", "region": "Pacific", "notes": "Andersen AFB, Guam"},
    {"id": "US-PATRIOT-FT-SILL", "lat": 34.65, "lon": -98.40, "system": "Patriot", "country": "USA", "region": "CONUS", "notes": "Ft. Sill training site"},
]

# ── Regions for quick lookup ──
REGIONS = sorted(set(z["region"] for z in GLOBAL_THREAT_ZONES))


def get_threats_in_bounds(lat_min: float, lat_max: float,
                          lon_min: float, lon_max: float,
                          buffer_km: float = 300) -> list[dict]:
    """Return all threat zones whose coverage ring intersects the given bounds.

    The buffer adds tolerance for long-range systems whose center is outside
    the viewport but whose engagement ring may still overlap.
    """
    buffer_deg = buffer_km / 111.0  # rough km->deg conversion
    results = []
    for zone in GLOBAL_THREAT_ZONES:
        sys_info = SAM_SYSTEMS.get(zone["system"], {})
        range_km = sys_info.get("range_km", 20)
        range_deg = range_km / 111.0

        # Check if the threat ring could overlap the viewport
        if (zone["lat"] + range_deg + buffer_deg >= lat_min and
            zone["lat"] - range_deg - buffer_deg <= lat_max and
            zone["lon"] + range_deg + buffer_deg >= lon_min and
            zone["lon"] - range_deg - buffer_deg <= lon_max):
            results.append({
                **zone,
                "range_km": range_km,
                "altitude_max_m": sys_info.get("altitude_max_m", 10000),
                "threat_level": sys_info.get("threat_level", "medium"),
                "description": sys_info.get("description", zone["system"]),
            })
    return results


def get_threats_by_region(region: str) -> list[dict]:
    """Return all threat zones in a given region."""
    results = []
    for zone in GLOBAL_THREAT_ZONES:
        if zone["region"].lower() == region.lower():
            sys_info = SAM_SYSTEMS.get(zone["system"], {})
            results.append({
                **zone,
                "range_km": sys_info.get("range_km", 20),
                "altitude_max_m": sys_info.get("altitude_max_m", 10000),
                "threat_level": sys_info.get("threat_level", "medium"),
                "description": sys_info.get("description", zone["system"]),
            })
    return results


def compute_threat_at_point(lat: float, lon: float, altitude_m: float = 300) -> dict:
    """Compute aggregate threat level at a specific point.

    Returns threat score (0-100), list of covering systems, and dominant threat.
    """
    import math
    covering_systems = []
    max_threat_score = 0

    threat_weights = {"critical": 40, "high": 25, "medium": 15, "low": 5}

    for zone in GLOBAL_THREAT_ZONES:
        sys_info = SAM_SYSTEMS.get(zone["system"], {})
        range_km = sys_info.get("range_km", 20)
        alt_max = sys_info.get("altitude_max_m", 10000)
        level = sys_info.get("threat_level", "medium")

        # Haversine distance
        dlat = math.radians(zone["lat"] - lat)
        dlon = math.radians(zone["lon"] - lon)
        a = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(lat)) * math.cos(math.radians(zone["lat"])) *
             math.sin(dlon / 2) ** 2)
        dist_km = 6371 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        if dist_km <= range_km and altitude_m <= alt_max:
            # Threat intensity increases closer to center
            proximity_factor = 1 - (dist_km / range_km)
            base_score = threat_weights.get(level, 10)
            score = base_score * (0.5 + 0.5 * proximity_factor)
            covering_systems.append({
                "id": zone["id"],
                "system": zone["system"],
                "country": zone["country"],
                "distance_km": round(dist_km, 1),
                "range_km": range_km,
                "threat_level": level,
                "proximity_factor": round(proximity_factor, 2),
                "score": round(score, 1),
            })
            max_threat_score += score

    threat_score = min(100, max_threat_score)
    dominant = None
    if covering_systems:
        dominant = max(covering_systems, key=lambda s: s["score"])

    if threat_score >= 70:
        level = "critical"
    elif threat_score >= 40:
        level = "high"
    elif threat_score >= 15:
        level = "medium"
    elif threat_score > 0:
        level = "low"
    else:
        level = "none"

    return {
        "lat": lat,
        "lon": lon,
        "altitude_m": altitude_m,
        "threat_score": round(threat_score, 1),
        "threat_level": level,
        "covering_systems": covering_systems,
        "dominant_threat": dominant,
        "system_count": len(covering_systems),
    }
