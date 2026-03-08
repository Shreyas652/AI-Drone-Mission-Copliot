"""Real-time satellite data API — NASA GIBS, FIRMS, and EONET.

All endpoints use free, publicly available NASA APIs (no API key required for
most endpoints; FIRMS uses the default FIRMS_MAP_KEY or the public demo key).

- **NASA GIBS** (Global Imagery Browse Services): Satellite tile layer URLs
  for MODIS, VIIRS true-color imagery, nighttime lights, cloud cover.
- **NASA FIRMS**: Fire Information for Resource Management System — real-time
  fire/thermal hotspot data from MODIS and VIIRS.
- **NASA EONET**: Earth Observatory Natural Event Tracker — storms, volcanoes,
  wildfires, earthquakes, icebergs.
"""

import logging
import time

import httpx
from fastapi import APIRouter

router = APIRouter(prefix="/api/satellite", tags=["satellite"])
logger = logging.getLogger(__name__)

_MAX_CACHE_ENTRIES = 100
_cache: dict = {}
_CACHE_TTL = 600  # 10-min cache

_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=20.0)
    return _http_client


async def _fetch_json(url: str, params: dict | None = None) -> dict | None:
    try:
        client = _get_http_client()
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.warning("Satellite fetch failed (%s): %s", url, e)
        return None


# ─── NASA GIBS Tile Layers ───────────────────────────────────────────

# NASA GIBS provides WMTS tile endpoints for various satellite products.
# All are free with no API key. Tile URL pattern:
#   https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/{layer}/default/{date}/{tileMatrixSet}/{z}/{y}/{x}.{format}

_GIBS_BASE = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best"

SATELLITE_LAYERS = {
    "modis_terra": {
        "id": "MODIS_Terra_CorrectedReflectance_TrueColor",
        "label": "MODIS Terra (True Color)",
        "format": "jpg",
        "matrix": "GoogleMapsCompatible_Level9",
        "max_zoom": 9,
        "description": "Daily true-color satellite imagery from NASA Terra",
    },
    "modis_aqua": {
        "id": "MODIS_Aqua_CorrectedReflectance_TrueColor",
        "label": "MODIS Aqua (True Color)",
        "format": "jpg",
        "matrix": "GoogleMapsCompatible_Level9",
        "max_zoom": 9,
        "description": "Daily true-color satellite imagery from NASA Aqua",
    },
    "viirs_snpp": {
        "id": "VIIRS_SNPP_CorrectedReflectance_TrueColor",
        "label": "VIIRS SNPP (True Color)",
        "format": "jpg",
        "matrix": "GoogleMapsCompatible_Level9",
        "max_zoom": 9,
        "description": "Daily true-color from VIIRS on Suomi NPP",
    },
    "viirs_nighttime": {
        "id": "VIIRS_SNPP_DayNightBand_AtSensor_M15",
        "label": "Nighttime Lights (VIIRS)",
        "format": "png",
        "matrix": "GoogleMapsCompatible_Level8",
        "max_zoom": 8,
        "description": "Nighttime visible/infrared imagery for covert ops planning",
    },
    "cloud_cover": {
        "id": "MODIS_Terra_Cloud_Top_Temp_Day",
        "label": "Cloud Top Temp (IR)",
        "format": "png",
        "matrix": "GoogleMapsCompatible_Level7",
        "max_zoom": 7,
        "description": "Cloud top temperature — ISR visibility assessment",
    },
    "thermal_anomalies": {
        "id": "MODIS_Terra_Thermal_Anomalies_Day",
        "label": "Thermal Anomalies (Fires)",
        "format": "png",
        "matrix": "GoogleMapsCompatible_Level7",
        "max_zoom": 7,
        "description": "Thermal hotspot detection — fire/explosion monitoring",
    },
    "dust_aerosol": {
        "id": "MODIS_Terra_Aerosol_Optical_Depth_3km",
        "label": "Aerosol / Dust",
        "format": "png",
        "matrix": "GoogleMapsCompatible_Level6",
        "max_zoom": 6,
        "description": "Dust/smoke plumes — visibility and sensor degradation",
    },
    "sea_surface_temp": {
        "id": "GHRSST_L4_MUR_Sea_Surface_Temperature",
        "label": "Sea Surface Temp",
        "format": "png",
        "matrix": "GoogleMapsCompatible_Level7",
        "max_zoom": 7,
        "description": "Sea surface temperature — maritime ops planning",
    },
}


def _today_str() -> str:
    """Return today's date as YYYY-MM-DD for GIBS daily imagery."""
    import datetime
    # GIBS imagery may lag 1-2 days;  use yesterday for reliability
    d = datetime.date.today() - datetime.timedelta(days=1)
    return d.isoformat()


@router.get("/layers")
async def get_satellite_layers(date: str | None = None):
    """Return available NASA GIBS satellite tile layer URLs.

    Each layer provides a tile URL template compatible with MapLibre GL raster sources.
    Set `date` param to YYYY-MM-DD for historical imagery, or omit for latest.
    """
    target_date = date or _today_str()
    layers = []
    for key, info in SATELLITE_LAYERS.items():
        tile_url = (
            f"{_GIBS_BASE}/{info['id']}/default/{target_date}/"
            f"{info['matrix']}/{{z}}/{{y}}/{{x}}.{info['format']}"
        )
        layers.append({
            "key": key,
            "label": info["label"],
            "description": info["description"],
            "tile_url": tile_url,
            "max_zoom": info["max_zoom"],
            "format": info["format"],
            "date": target_date,
        })
    return {"layers": layers, "date": target_date, "source": "NASA GIBS / Worldview"}


# ─── NASA FIRMS — Fire / Thermal Hotspots ────────────────────────────

# FIRMS provides a public API for recent fire detections.
# The MAP_KEY below is the publicly documented demo key.
_FIRMS_MAP_KEY = "FIRMS_MAP_KEY_PLACEHOLDER"
_FIRMS_BASE = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"


@router.get("/fires")
async def get_fire_hotspots(
    lat_min: float = -90,
    lat_max: float = 90,
    lon_min: float = -180,
    lon_max: float = 180,
    days: int = 2,
):
    """Fetch recent fire/thermal hotspots from NASA FIRMS (VIIRS/MODIS).

    Returns GeoJSON-compatible points with brightness, confidence, and timestamp.
    Falls back to NASA EONET fire events if FIRMS direct API is unavailable.
    """
    cache_key = f"fires:{lat_min}:{lat_max}:{lon_min}:{lon_max}:{days}"
    cached = _cache.get(cache_key)
    if cached and time.time() - cached["ts"] < _CACHE_TTL:
        return cached["data"]

    # Try FIRMS NRT (Near-Real-Time) GeoJSON API (no key required for small requests)
    fires = []
    try:
        client = _get_http_client()
        # Use the open FIRMS GeoJSON endpoint
        url = "https://firms.modaps.eosdis.nasa.gov/api/country/csv/VIIRS_SNPP_NRT/world/2"
        resp = await client.get(url, timeout=15.0)
        if resp.status_code == 200:
            lines = resp.text.strip().split("\n")
            if len(lines) > 1:
                headers = lines[0].split(",")
                lat_idx = headers.index("latitude") if "latitude" in headers else None
                lon_idx = headers.index("longitude") if "longitude" in headers else None
                bright_idx = headers.index("bright_ti4") if "bright_ti4" in headers else None
                conf_idx = headers.index("confidence") if "confidence" in headers else None
                date_idx = headers.index("acq_date") if "acq_date" in headers else None

                if lat_idx is not None and lon_idx is not None:
                    for line in lines[1:500]:  # Limit to 500 points
                        cols = line.split(",")
                        try:
                            flat = float(cols[lat_idx])
                            flon = float(cols[lon_idx])
                            if flat < lat_min or flat > lat_max or flon < lon_min or flon > lon_max:
                                continue
                            fires.append({
                                "lat": flat,
                                "lon": flon,
                                "brightness": float(cols[bright_idx]) if bright_idx and cols[bright_idx] else 0,
                                "confidence": cols[conf_idx] if conf_idx else "n",
                                "date": cols[date_idx] if date_idx else "",
                                "source": "VIIRS_SNPP",
                            })
                        except (ValueError, IndexError):
                            continue
    except Exception as e:
        logger.warning("FIRMS fetch failed: %s", e)

    # Fallback: use EONET wildfire events
    if not fires:
        eonet = await _fetch_json(
            "https://eonet.gsfc.nasa.gov/api/v3/events",
            params={"category": "wildfires", "days": days, "limit": 50},
        )
        if eonet and "events" in eonet:
            for ev in eonet["events"]:
                for geo in ev.get("geometry", []):
                    coords = geo.get("coordinates", [])
                    if len(coords) >= 2:
                        flon, flat = coords[0], coords[1]
                        if lat_min <= flat <= lat_max and lon_min <= flon <= lon_max:
                            fires.append({
                                "lat": flat,
                                "lon": flon,
                                "brightness": 0,
                                "confidence": "n",
                                "date": geo.get("date", ""),
                                "title": ev.get("title", ""),
                                "source": "EONET",
                            })

    data = {
        "fires": fires,
        "count": len(fires),
        "source": "NASA FIRMS / EONET",
        "bounds": {"lat_min": lat_min, "lat_max": lat_max, "lon_min": lon_min, "lon_max": lon_max},
    }
    _cache[cache_key] = {"data": data, "ts": time.time()}
    return data


# ─── NASA EONET — Natural Events ─────────────────────────────────────

@router.get("/events")
async def get_natural_events(days: int = 30, limit: int = 50):
    """Fetch recent natural events from NASA EONET (free, no API key).

    Returns volcanoes, storms, earthquakes, wildfires, floods, icebergs etc.
    Each event includes GeoJSON geometries for map plotting.
    """
    cache_key = f"eonet:{days}:{limit}"
    cached = _cache.get(cache_key)
    if cached and time.time() - cached["ts"] < _CACHE_TTL:
        return cached["data"]

    eonet = await _fetch_json(
        "https://eonet.gsfc.nasa.gov/api/v3/events",
        params={"days": days, "limit": limit, "status": "open"},
    )
    if not eonet or "events" not in eonet:
        return {"events": [], "count": 0, "source": "NASA EONET (unavailable)"}

    events = []
    for ev in eonet["events"]:
        cats = [c.get("title", "") for c in ev.get("categories", [])]
        geometries = []
        for geo in ev.get("geometry", []):
            coords = geo.get("coordinates", [])
            if len(coords) >= 2:
                geometries.append({
                    "lon": coords[0],
                    "lat": coords[1],
                    "date": geo.get("date", ""),
                    "type": geo.get("type", "Point"),
                })
        if geometries:
            events.append({
                "id": ev.get("id", ""),
                "title": ev.get("title", ""),
                "categories": cats,
                "sources": [s.get("url", "") for s in ev.get("sources", [])],
                "geometries": geometries,
                "latest_coords": {"lat": geometries[-1]["lat"], "lon": geometries[-1]["lon"]},
            })

    data = {"events": events, "count": len(events), "source": "NASA EONET"}
    _cache[cache_key] = {"data": data, "ts": time.time()}
    if len(_cache) > _MAX_CACHE_ENTRIES:
        now = time.time()
        for k in [k for k, v in _cache.items() if now - v["ts"] > _CACHE_TTL]:
            del _cache[k]
    return data
