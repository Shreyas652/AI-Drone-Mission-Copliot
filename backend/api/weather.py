"""Real-time weather data API using Open-Meteo (free, no API key).

Provides wind grid data and RainViewer radar tile URLs for map overlay.
"""

import asyncio
import logging
import time
from typing import Optional

import httpx
from fastapi import APIRouter

router = APIRouter(prefix="/api/weather", tags=["weather"])
logger = logging.getLogger(__name__)

# Cache weather data for 10 minutes to avoid excessive API calls
_MAX_CACHE_ENTRIES = 200
_cache: dict = {}
_CACHE_TTL = 600  # seconds

# Reusable httpx client (created lazily, reuses TCP connections)
_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=15.0)
    return _http_client


async def _fetch_json(url: str, params: dict | None = None) -> dict | None:
    try:
        client = _get_http_client()
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.warning("Weather fetch failed (%s): %s", url, e)
        return None


@router.get("/wind-grid")
async def get_wind_grid(
    lat_min: float = 32.5,
    lat_max: float = 34.5,
    lon_min: float = -113.0,
    lon_max: float = -111.0,
    step: float = 0.25,
):
    """Fetch real-time wind data grid from Open-Meteo for the given bounding box.

    Uses Open-Meteo's multi-coordinate API to fetch all points in a single
    HTTP request instead of N+1 individual calls.
    """
    cache_key = f"wind:{lat_min}:{lat_max}:{lon_min}:{lon_max}:{step}"
    cached = _cache.get(cache_key)
    if cached and time.time() - cached["ts"] < _CACHE_TTL:
        return cached["data"]

    # Build latitude/longitude lists for the grid
    lats = []
    lat = lat_min
    while lat <= lat_max:
        lats.append(round(lat, 4))
        lat += step
    lons = []
    lon = lon_min
    while lon <= lon_max:
        lons.append(round(lon, 4))
        lon += step

    # Limit grid size to prevent abuse
    if len(lats) * len(lons) > 400:
        return {"error": "Grid too large. Reduce bounding box or increase step."}

    # Build all (lat, lon) pairs
    points = [(la, lo) for la in lats for lo in lons]

    # Open-Meteo supports comma-separated multi-location queries.
    # Batch into groups of up to 50 locations per request to stay within URL limits.
    results = []
    batch_size = 50
    client = _get_http_client()

    for i in range(0, len(points), batch_size):
        batch = points[i : i + batch_size]
        lat_csv = ",".join(str(p[0]) for p in batch)
        lon_csv = ",".join(str(p[1]) for p in batch)

        params = {
            "latitude": lat_csv,
            "longitude": lon_csv,
            "current": "wind_speed_10m,wind_direction_10m,wind_gusts_10m,precipitation,weather_code,temperature_2m,cloud_cover",
            "forecast_days": 1,
            "timezone": "auto",
        }

        try:
            resp = await client.get("https://api.open-meteo.com/v1/forecast", params=params)
            resp.raise_for_status()
            data_list = resp.json()
        except Exception as e:
            logger.warning("Wind grid batch fetch failed: %s", e)
            # Fill zeros for this batch
            for la, lo in batch:
                results.append({
                    "lat": la, "lon": lo,
                    "wind_speed_kmh": 0, "wind_direction": 0,
                    "wind_gusts_kmh": 0, "precipitation_mm": 0,
                    "weather_code": 0, "temperature_c": 0, "cloud_cover": 0,
                })
            continue

        # Open-Meteo returns an array for multi-location, or single object for 1 location
        if isinstance(data_list, list):
            responses = data_list
        else:
            responses = [data_list]

        for (la, lo), resp_item in zip(batch, responses):
            c = resp_item.get("current", {}) if isinstance(resp_item, dict) else {}
            results.append({
                "lat": la,
                "lon": lo,
                "wind_speed_kmh": c.get("wind_speed_10m", 0),
                "wind_direction": c.get("wind_direction_10m", 0),
                "wind_gusts_kmh": c.get("wind_gusts_10m", 0),
                "precipitation_mm": c.get("precipitation", 0),
                "weather_code": c.get("weather_code", 0),
                "temperature_c": c.get("temperature_2m", 0),
                "cloud_cover": c.get("cloud_cover", 0),
            })

        # Pad if response was shorter than batch (shouldn't happen, but safety)
        while len(results) < i + len(batch):
            la, lo = batch[len(results) - i]
            results.append({
                "lat": la, "lon": lo,
                "wind_speed_kmh": 0, "wind_direction": 0,
                "wind_gusts_kmh": 0, "precipitation_mm": 0,
                "weather_code": 0, "temperature_c": 0, "cloud_cover": 0,
            })

    data = {
        "grid": results,
        "bounds": {
            "lat_min": lat_min, "lat_max": lat_max,
            "lon_min": lon_min, "lon_max": lon_max,
        },
        "step": step,
        "point_count": len(results),
        "timestamp": time.time(),
    }
    _cache[cache_key] = {"data": data, "ts": time.time()}
    # Evict stale entries if cache grows too large
    if len(_cache) > _MAX_CACHE_ENTRIES:
        now = time.time()
        stale = [k for k, v in _cache.items() if now - v["ts"] > _CACHE_TTL]
        for k in stale:
            del _cache[k]
    return data


@router.get("/radar-tiles")
async def get_radar_tiles():
    """Fetch available rain radar tile layers from RainViewer (free, no API key).

    Returns tile URL templates for overlaying real-time precipitation radar on the map.
    """
    cache_key = "radar_tiles"
    cached = _cache.get(cache_key)
    if cached and time.time() - cached["ts"] < _CACHE_TTL:
        return cached["data"]

    rv = await _fetch_json("https://api.rainviewer.com/public/weather-maps.json")
    if not rv:
        return {
            "available": False,
            "radar_tiles": [],
            "satellite_tiles": [],
        }

    radar_frames = []
    for frame in rv.get("radar", {}).get("past", [])[-6:]:
        radar_frames.append({
            "time": frame["time"],
            "path": frame["path"],
            "tile_url": f"https://tilecache.rainviewer.com{frame['path']}/256/{{z}}/{{x}}/{{y}}/4/1_1.png",
        })
    # Include nowcast (forecast) frames if available
    for frame in rv.get("radar", {}).get("nowcast", [])[:3]:
        radar_frames.append({
            "time": frame["time"],
            "path": frame["path"],
            "tile_url": f"https://tilecache.rainviewer.com{frame['path']}/256/{{z}}/{{x}}/{{y}}/4/1_1.png",
            "forecast": True,
        })

    satellite_frames = []
    for frame in rv.get("satellite", {}).get("infrared", [])[-3:]:
        satellite_frames.append({
            "time": frame["time"],
            "path": frame["path"],
            "tile_url": f"https://tilecache.rainviewer.com{frame['path']}/256/{{z}}/{{x}}/{{y}}/0/0_0.png",
        })

    data = {
        "available": True,
        "radar_tiles": radar_frames,
        "satellite_tiles": satellite_frames,
        "generated": rv.get("generated", 0),
        "host": rv.get("host", ""),
    }
    _cache[cache_key] = {"data": data, "ts": time.time()}
    return data


@router.get("/current")
async def get_current_weather(lat: float = 33.5, lon: float = -112.0):
    """Get detailed current weather for a specific location."""
    cache_key = f"current:{lat:.2f}:{lon:.2f}"
    cached = _cache.get(cache_key)
    if cached and time.time() - cached["ts"] < _CACHE_TTL:
        return cached["data"]

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": (
            "temperature_2m,relative_humidity_2m,apparent_temperature,"
            "precipitation,rain,showers,snowfall,weather_code,"
            "cloud_cover,pressure_msl,surface_pressure,"
            "wind_speed_10m,wind_direction_10m,wind_gusts_10m"
        ),
        "timezone": "auto",
    }
    resp = await _fetch_json(url, params)
    if not resp or "current" not in resp:
        return {"available": False}

    c = resp["current"]
    wc = c.get("weather_code", 0)
    data = {
        "available": True,
        "lat": lat,
        "lon": lon,
        "temperature_c": c.get("temperature_2m"),
        "apparent_temperature_c": c.get("apparent_temperature"),
        "humidity_pct": c.get("relative_humidity_2m"),
        "precipitation_mm": c.get("precipitation", 0),
        "rain_mm": c.get("rain", 0),
        "showers_mm": c.get("showers", 0),
        "snowfall_cm": c.get("snowfall", 0),
        "weather_code": wc,
        "weather_description": _weather_code_desc(wc),
        "cloud_cover_pct": c.get("cloud_cover"),
        "pressure_hpa": c.get("pressure_msl"),
        "wind_speed_kmh": c.get("wind_speed_10m"),
        "wind_direction_deg": c.get("wind_direction_10m"),
        "wind_gusts_kmh": c.get("wind_gusts_10m"),
        "timestamp": time.time(),
    }
    _cache[cache_key] = {"data": data, "ts": time.time()}
    return data


def _weather_code_desc(code: int) -> str:
    """WMO weather code to description."""
    codes = {
        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
        45: "Fog", 48: "Depositing rime fog",
        51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
        56: "Light freezing drizzle", 57: "Dense freezing drizzle",
        61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
        66: "Light freezing rain", 67: "Heavy freezing rain",
        71: "Slight snowfall", 73: "Moderate snowfall", 75: "Heavy snowfall",
        77: "Snow grains",
        80: "Slight rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
        85: "Slight snow showers", 86: "Heavy snow showers",
        95: "Thunderstorm", 96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail",
    }
    return codes.get(code, f"Unknown ({code})")
