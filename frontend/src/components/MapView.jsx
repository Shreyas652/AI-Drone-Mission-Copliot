import React, { useEffect, useRef, useState, useCallback } from 'react';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { fetchWindGrid, fetchRadarTiles, fetchCurrentWeather, fetchRiskHeatmap, fetchThreatZones, fetchSatelliteLayers, fetchFireHotspots, fetchNaturalEvents } from '../api';

/* ── Tile sources (all free, no API key) ── */
const LAYER_STYLES = {
  tactical: {
    label: 'Tactical',
    tiles: ['https://basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png'],
    attr: '© OpenStreetMap © CARTO',
  },
  satellite: {
    label: 'Satellite',
    tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],
    attr: '© Esri, Maxar, Earthstar Geographics',
  },
  terrain: {
    label: 'Terrain',
    tiles: ['https://tiles.stadiamaps.com/tiles/stamen_terrain/{z}/{x}/{y}.png'],
    attr: '© Stamen © OpenStreetMap',
  },
  streets: {
    label: 'Streets',
    tiles: ['https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}@2x.png'],
    attr: '© OpenStreetMap © CARTO',
  },
};

function makeStyle(key) {
  const s = LAYER_STYLES[key];
  return {
    version: 8,
    name: s.label,
    sources: { base: { type: 'raster', tiles: s.tiles, tileSize: 256, attribution: s.attr } },
    layers: [{ id: 'base-layer', type: 'raster', source: 'base', minzoom: 0, maxzoom: 19 }],
  };
}

const MAP_CENTER = [-112.0, 33.5];
const MAP_ZOOM = 10.5;

function getThreatColor(level) {
  if (level === 'high') return '#ff3b3b';
  if (level === 'medium') return '#ffaa00';
  return '#00d4ff';
}
function getDroneColor(drone, isSelected) {
  if (isSelected) return '#00d4ff';
  if (drone.battery < 25) return '#ff3b3b';
  if (drone.anomalies?.length > 0) return '#ffaa00';
  return '#00d4ff';
}

function buildPopupHtml(drone) {
  const batColor = drone.battery > 60 ? '#00ff88' : drone.battery > 30 ? '#ffaa00' : '#ff3b3b';
  return `<div style="font-family:'Courier New',monospace;font-size:11px;color:#e0e8f0;background:#111827;padding:8px 10px;border-radius:4px;border:1px solid #1e3a5f;min-width:160px;">
    <div style="color:#00d4ff;font-weight:bold;margin-bottom:4px;font-size:12px;">${drone.drone_id}</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:2px;color:#8899aa;">
      <span>LAT: ${drone.lat?.toFixed(4)}</span><span>LON: ${drone.lon?.toFixed(4)}</span>
      <span>ALT: ${drone.altitude?.toFixed(0)}m</span><span>SPD: ${drone.speed?.toFixed(0)} km/h</span>
      <span>HDG: ${drone.heading?.toFixed(0)}&deg;</span><span style="color:${batColor}">BAT: ${drone.battery?.toFixed(0)}%</span>
    </div>
    ${drone.anomalies?.length ? `<div style="color:#ff3b3b;margin-top:4px;font-size:9px;">[!] ${drone.anomalies.join(', ')}</div>` : ''}
  </div>`;
}

function createCircleGeoJSON(centerLon, centerLat, radiusKm, points = 64) {
  const coords = [];
  for (let i = 0; i <= points; i++) {
    const angle = (i / points) * 2 * Math.PI;
    const dx = radiusKm * Math.cos(angle);
    const dy = radiusKm * Math.sin(angle);
    coords.push([
      centerLon + dx / (111.32 * Math.cos((centerLat * Math.PI) / 180)),
      centerLat + dy / 111.32,
    ]);
  }
  return { type: 'Feature', geometry: { type: 'Polygon', coordinates: [coords] }, properties: {} };
}

function updateMarkerEl(el, drone, isSelected, color, size) {
  Object.assign(el.style, {
    width: `${size}px`, height: `${size}px`, borderRadius: '50%',
    background: color, border: `2px solid ${isSelected ? '#fff' : 'rgba(0,212,255,0.4)'}`,
    boxShadow: isSelected ? `0 0 16px ${color}, 0 0 32px rgba(0,212,255,0.3)` : `0 0 6px ${color}80`,
    cursor: 'pointer', transition: 'all 0.3s ease',
  });
  el.title = `${drone.drone_id} | ALT: ${drone.altitude?.toFixed(0)}m | BAT: ${drone.battery?.toFixed(0)}%`;
}

/* ── Region presets for "Fly-To" ── */
const REGIONS = [
  { label: 'Phoenix AO', center: [-112.0, 33.5], zoom: 10.5 },
  { label: 'Washington DC', center: [-77.04, 38.9], zoom: 11 },
  { label: 'Persian Gulf', center: [51.5, 26.0], zoom: 7 },
  { label: 'Eastern Europe', center: [30.5, 50.4], zoom: 6 },
  { label: 'South China Sea', center: [114.0, 12.0], zoom: 5 },
  { label: 'Horn of Africa', center: [45.0, 10.0], zoom: 5.5 },
  { label: 'Korean DMZ', center: [127.0, 38.0], zoom: 8 },
  { label: 'Taiwan Strait', center: [119.5, 24.0], zoom: 7 },
];

/* ═══════════════════════════════════════════════════════════════
   WIND PARTICLE SYSTEM — Animated wind flow (like Windy.com)
   ═══════════════════════════════════════════════════════════════ */
const PARTICLE_COUNT = 3000;
const PARTICLE_LINE_WIDTH = 1.2;
const PARTICLE_MAX_AGE = 80;
const PARTICLE_SPEED_FACTOR = 0.25;
const FADE_OPACITY = 0.96;

class WindField {
  constructor(gridData) {
    if (!gridData?.grid?.length) { this.valid = false; return; }
    this.valid = true;
    const g = gridData.grid;
    const b = gridData.bounds;
    this.latMin = b.lat_min; this.latMax = b.lat_max;
    this.lonMin = b.lon_min; this.lonMax = b.lon_max;
    this.step = gridData.step;
    this.rows = Math.round((this.latMax - this.latMin) / this.step) + 1;
    this.cols = Math.round((this.lonMax - this.lonMin) / this.step) + 1;
    this.u = new Float32Array(this.rows * this.cols);
    this.v = new Float32Array(this.rows * this.cols);
    this.speed = new Float32Array(this.rows * this.cols);
    for (const pt of g) {
      const row = Math.round((pt.lat - this.latMin) / this.step);
      const col = Math.round((pt.lon - this.lonMin) / this.step);
      if (row >= 0 && row < this.rows && col >= 0 && col < this.cols) {
        const idx = row * this.cols + col;
        const rad = (pt.wind_direction * Math.PI) / 180;
        this.u[idx] = -pt.wind_speed_kmh * Math.sin(rad);
        this.v[idx] = -pt.wind_speed_kmh * Math.cos(rad);
        this.speed[idx] = pt.wind_speed_kmh;
      }
    }
  }

  interpolate(lon, lat) {
    if (!this.valid) return [0, 0, 0];
    const fi = (lat - this.latMin) / this.step;
    const fj = (lon - this.lonMin) / this.step;
    const i0 = Math.floor(fi), j0 = Math.floor(fj);
    if (i0 < 0 || i0 >= this.rows - 1 || j0 < 0 || j0 >= this.cols - 1) return [0, 0, 0];
    const di = fi - i0, dj = fj - j0;
    const idx00 = i0 * this.cols + j0;
    const idx01 = idx00 + 1;
    const idx10 = idx00 + this.cols;
    const idx11 = idx10 + 1;
    const u = (1-di)*(1-dj)*this.u[idx00] + (1-di)*dj*this.u[idx01] + di*(1-dj)*this.u[idx10] + di*dj*this.u[idx11];
    const v = (1-di)*(1-dj)*this.v[idx00] + (1-di)*dj*this.v[idx01] + di*(1-dj)*this.v[idx10] + di*dj*this.v[idx11];
    const s = (1-di)*(1-dj)*this.speed[idx00] + (1-di)*dj*this.speed[idx01] + di*(1-dj)*this.speed[idx10] + di*dj*this.speed[idx11];
    return [u, v, s];
  }
}

function windSpeedColor(speed) {
  if (speed < 5)  return `rgba(80, 180, 100, ${0.4 + speed * 0.06})`;
  if (speed < 15) return `rgba(${80 + (speed-5)*12}, ${180 + (speed-5)*4}, ${100 - (speed-5)*8}, 0.7)`;
  if (speed < 30) return `rgba(${200 + (speed-15)*3}, ${220 - (speed-15)*8}, ${20 + (speed-15)*2}, 0.8)`;
  if (speed < 50) return `rgba(${230 + Math.min(speed-30, 25)}, ${100 - (speed-30)*4}, 30, 0.85)`;
  return 'rgba(255, 50, 80, 0.9)';
}

class WindParticleRenderer {
  constructor(canvas, map, windField) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.map = map;
    this.field = windField;
    this.particles = [];
    this.running = false;
    this._resize();
    this._initParticles();
  }

  _resize() {
    const rect = this.canvas.parentElement.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    this.canvas.width = rect.width * dpr;
    this.canvas.height = rect.height * dpr;
    this.canvas.style.width = rect.width + 'px';
    this.canvas.style.height = rect.height + 'px';
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.w = rect.width;
    this.h = rect.height;
  }

  _randomPoint() { return { x: Math.random() * this.w, y: Math.random() * this.h }; }

  _initParticles() {
    this.particles = [];
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const p = this._randomPoint();
      this.particles.push({ ...p, age: Math.floor(Math.random() * PARTICLE_MAX_AGE), px: p.x, py: p.y });
    }
  }

  start() { this.running = true; this._animate(); }
  stop()  { this.running = false; }

  _animate() {
    if (!this.running) return;
    const ctx = this.ctx;
    const map = this.map;
    ctx.globalCompositeOperation = 'destination-in';
    ctx.fillStyle = `rgba(0, 0, 0, ${FADE_OPACITY})`;
    ctx.fillRect(0, 0, this.w, this.h);
    ctx.globalCompositeOperation = 'lighter';

    for (const p of this.particles) {
      p.age++;
      if (p.age > PARTICLE_MAX_AGE || p.x < 0 || p.x > this.w || p.y < 0 || p.y > this.h) {
        const np = this._randomPoint();
        p.x = np.x; p.y = np.y; p.px = p.x; p.py = p.y; p.age = 0;
        continue;
      }
      const lngLat = map.unproject([p.x, p.y]);
      const [u, v, speed] = this.field.interpolate(lngLat.lng, lngLat.lat);
      if (speed < 0.5) { p.age = PARTICLE_MAX_AGE; continue; }
      const zoom = map.getZoom();
      const scale = PARTICLE_SPEED_FACTOR * Math.pow(2, zoom - 6) / 10;
      p.px = p.x; p.py = p.y;
      p.x += u * scale;
      p.y -= v * scale;
      ctx.beginPath();
      ctx.moveTo(p.px, p.py);
      ctx.lineTo(p.x, p.y);
      ctx.strokeStyle = windSpeedColor(speed);
      ctx.lineWidth = PARTICLE_LINE_WIDTH;
      ctx.stroke();
    }
    requestAnimationFrame(() => this._animate());
  }

  destroy() { this.running = false; this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height); }
}

/* ═══════════════════════════════════════════════════════════════
   TEMPERATURE HEATMAP — Smooth canvas-based interpolation
   ═══════════════════════════════════════════════════════════════ */
function tempToColor(t) {
  if (t <= -10) return [30, 50, 180, 140];
  if (t <= 0)   { const f = (t+10)/10; return [30+f*20, 50+f*150, 180+f*40, 140]; }
  if (t <= 10)  { const f = t/10;      return [50+f*20, 200-f*30, 220-f*120, 130]; }
  if (t <= 20)  { const f = (t-10)/10; return [70+f*80, 170+f*50, 100-f*50, 120]; }
  if (t <= 30)  { const f = (t-20)/10; return [150+f*70, 220-f*80, 50-f*20, 120]; }
  if (t <= 40)  { const f = (t-30)/10; return [220+f*35, 140-f*80, 30-f*10, 130]; }
  return [255, 50, 20, 150];
}

function renderTempHeatmap(canvas, map, gridData) {
  if (!gridData?.grid?.length) return;
  const ctx = canvas.getContext('2d');
  const rect = canvas.parentElement.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  canvas.style.width = rect.width + 'px';
  canvas.style.height = rect.height + 'px';
  const w = canvas.width; const h = canvas.height;
  const imageData = ctx.createImageData(w, h);
  const data = imageData.data;
  const b = gridData.bounds;
  const step = gridData.step;
  const rows = Math.round((b.lat_max - b.lat_min) / step) + 1;
  const cols = Math.round((b.lon_max - b.lon_min) / step) + 1;
  const temps = new Float32Array(rows * cols);
  for (const pt of gridData.grid) {
    const row = Math.round((pt.lat - b.lat_min) / step);
    const col = Math.round((pt.lon - b.lon_min) / step);
    if (row >= 0 && row < rows && col >= 0 && col < cols) {
      temps[row * cols + col] = pt.temperature_c;
    }
  }
  const skip = Math.max(1, Math.floor(dpr * 2));
  for (let py = 0; py < h; py += skip) {
    for (let px = 0; px < w; px += skip) {
      const lngLat = map.unproject([px / dpr, py / dpr]);
      const fi = (lngLat.lat - b.lat_min) / step;
      const fj = (lngLat.lng - b.lon_min) / step;
      const i0 = Math.floor(fi), j0 = Math.floor(fj);
      if (i0 < 0 || i0 >= rows - 1 || j0 < 0 || j0 >= cols - 1) continue;
      const di = fi - i0, dj = fj - j0;
      const idx00 = i0 * cols + j0;
      const t = (1-di)*(1-dj)*temps[idx00] + (1-di)*dj*temps[idx00+1] + di*(1-dj)*temps[idx00+cols] + di*dj*temps[idx00+cols+1];
      const [r, g, bl, a] = tempToColor(t);
      for (let dy = 0; dy < skip && py+dy < h; dy++) {
        for (let dx = 0; dx < skip && px+dx < w; dx++) {
          const off = ((py+dy)*w + (px+dx)) * 4;
          data[off] = r; data[off+1] = g; data[off+2] = bl; data[off+3] = a;
        }
      }
    }
  }
  ctx.putImageData(imageData, 0, 0);
}

/* ═══════════════════════════════════════════════════════════════
   RISK HEATMAP — Canvas-based composite threat/terrain/weather risk
   ═══════════════════════════════════════════════════════════════ */
function riskToColor(score) {
  if (score <= 0)  return [0, 0, 0, 0];
  if (score <= 10) return [0, 200, 80, 60];         // Green — safe
  if (score <= 20) { const f = (score-10)/10; return [Math.round(f*120), 200, Math.round(80-f*40), 80]; }
  if (score <= 40) { const f = (score-20)/20; return [120+Math.round(f*100), Math.round(200-f*80), Math.round(40-f*40), 100]; }
  if (score <= 60) { const f = (score-40)/20; return [220+Math.round(f*35), Math.round(120-f*80), 0, 120]; }
  if (score <= 80) { const f = (score-60)/20; return [255, Math.round(40-f*40), 0, 140]; }
  return [255, 0, 20, 160]; // red — critical
}

function renderRiskHeatmap(canvas, map, gridData) {
  if (!gridData?.grid?.length) return;
  const ctx = canvas.getContext('2d');
  const rect = canvas.parentElement.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  canvas.style.width = rect.width + 'px';
  canvas.style.height = rect.height + 'px';
  const w = canvas.width; const h = canvas.height;
  const imageData = ctx.createImageData(w, h);
  const data = imageData.data;
  const b = gridData.bounds;
  const step = gridData.step;
  const rows = Math.round((b.lat_max - b.lat_min) / step) + 1;
  const cols = Math.round((b.lon_max - b.lon_min) / step) + 1;
  const risks = new Float32Array(rows * cols);
  for (const pt of gridData.grid) {
    const row = Math.round((pt.lat - b.lat_min) / step);
    const col = Math.round((pt.lon - b.lon_min) / step);
    if (row >= 0 && row < rows && col >= 0 && col < cols) {
      risks[row * cols + col] = pt.risk_score;
    }
  }
  const skip = Math.max(1, Math.floor(dpr * 2));
  for (let py = 0; py < h; py += skip) {
    for (let px = 0; px < w; px += skip) {
      const lngLat = map.unproject([px / dpr, py / dpr]);
      const fi = (lngLat.lat - b.lat_min) / step;
      const fj = (lngLat.lng - b.lon_min) / step;
      const i0 = Math.floor(fi), j0 = Math.floor(fj);
      if (i0 < 0 || i0 >= rows - 1 || j0 < 0 || j0 >= cols - 1) continue;
      const di = fi - i0, dj = fj - j0;
      const idx00 = i0 * cols + j0;
      const r = (1-di)*(1-dj)*risks[idx00] + (1-di)*dj*risks[idx00+1] + di*(1-dj)*risks[idx00+cols] + di*dj*risks[idx00+cols+1];
      const [cr, cg, cb, ca] = riskToColor(r);
      if (ca === 0) continue;
      for (let dy = 0; dy < skip && py+dy < h; dy++) {
        for (let dx = 0; dx < skip && px+dx < w; dx++) {
          const off = ((py+dy)*w + (px+dx)) * 4;
          data[off] = cr; data[off+1] = cg; data[off+2] = cb; data[off+3] = ca;
        }
      }
    }
  }
  ctx.putImageData(imageData, 0, 0);
}

/* ═══════════════════════════════════════════════════════════════
   THREAT RING HELPERS — Draw air defense engagement zones on the map
   ═══════════════════════════════════════════════════════════════ */
function threatLevelColor(level) {
  switch (level) {
    case 'critical': return '#ff2040';
    case 'high':     return '#ff6600';
    case 'medium':   return '#ffcc00';
    case 'low':      return '#00ccff';
    default:         return '#666';
  }
}

function applyThreatRings(map, threats, threatLayerIds) {
  // Remove old layers
  for (const id of threatLayerIds.current) {
    if (map.getLayer(id)) map.removeLayer(id);
    if (map.getLayer(id + '-border')) map.removeLayer(id + '-border');
    if (map.getLayer(id + '-label')) map.removeLayer(id + '-label');
    if (map.getSource(id)) map.removeSource(id);
    if (map.getSource(id + '-center')) map.removeSource(id + '-center');
  }
  threatLayerIds.current = [];

  if (!threats?.length) return;

  for (const t of threats) {
    const id = `threat-${t.id}`;
    const color = threatLevelColor(t.threat_level);
    const geo = createCircleGeoJSON(t.lon, t.lat, t.range_km);

    map.addSource(id, { type: 'geojson', data: geo });
    map.addLayer({
      id, type: 'fill', source: id,
      paint: { 'fill-color': color, 'fill-opacity': t.threat_level === 'critical' ? 0.12 : 0.08 },
    });
    map.addLayer({
      id: id + '-border', type: 'line', source: id,
      paint: {
        'line-color': color,
        'line-width': t.threat_level === 'critical' ? 2 : 1.2,
        'line-opacity': 0.6,
        'line-dasharray': [4, 3],
      },
    });

    // Center label
    map.addSource(id + '-center', {
      type: 'geojson',
      data: { type: 'Feature', geometry: { type: 'Point', coordinates: [t.lon, t.lat] }, properties: { label: `${t.system}\n${t.range_km}km` } },
    });
    map.addLayer({
      id: id + '-label', type: 'symbol', source: id + '-center',
      layout: {
        'text-field': ['get', 'label'],
        'text-size': 10,
        'text-font': ['Open Sans Regular'],
        'text-allow-overlap': true,
      },
      paint: {
        'text-color': color,
        'text-halo-color': '#000',
        'text-halo-width': 1,
      },
    });

    threatLayerIds.current.push(id);
  }
}

function removeThreatRings(map, threatLayerIds) {
  for (const id of threatLayerIds.current) {
    if (map.getLayer(id)) map.removeLayer(id);
    if (map.getLayer(id + '-border')) map.removeLayer(id + '-border');
    if (map.getLayer(id + '-label')) map.removeLayer(id + '-label');
    if (map.getSource(id)) map.removeSource(id);
    if (map.getSource(id + '-center')) map.removeSource(id + '-center');
  }
  threatLayerIds.current = [];
}

/* ═══════════════════════════════════════════════════════════════
   MAIN MAP COMPONENT
   ═══════════════════════════════════════════════════════════════ */
export default function MapView({ drones, selectedDrone, radarZones, onMapClick }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef({});
  const radarIdsRef = useRef([]);
  const windCanvasRef = useRef(null);
  const tempCanvasRef = useRef(null);
  const riskCanvasRef = useRef(null);
  const windRendererRef = useRef(null);
  const threatLayerIds = useRef([]);
  const [activeLayer, setActiveLayer] = useState('tactical');
  const [coords, setCoords] = useState(null);

  // Weather state
  const [weatherEnabled, setWeatherEnabled] = useState(false);
  const [windData, setWindData] = useState(null);
  const [radarData, setRadarData] = useState(null);
  const [currentWeather, setCurrentWeather] = useState(null);
  const [showWind, setShowWind] = useState(true);
  const [showRadar, setShowRadar] = useState(true);
  const [showTemp, setShowTemp] = useState(false);
  const [showRisk, setShowRisk] = useState(false);
  const [showThreats, setShowThreats] = useState(false);
  const [riskData, setRiskData] = useState(null);
  const [threatData, setThreatData] = useState(null);
  const [riskLoading, setRiskLoading] = useState(false);
  const [radarOpacity, setRadarOpacity] = useState(0.6);
  const [radarFrameIdx, setRadarFrameIdx] = useState(-1);
  const [radarAnimating, setRadarAnimating] = useState(false);
  const [weatherLoading, setWeatherLoading] = useState(false);
  const [weatherError, setWeatherError] = useState(null);
  const radarSourceIds = useRef([]);
  const radarAnimRef = useRef(null);

  // Satellite state
  const [satEnabled, setSatEnabled] = useState(false);
  const [satLayers, setSatLayers] = useState(null);
  const [satActiveLayers, setSatActiveLayers] = useState({});  // key -> boolean
  const [fireData, setFireData] = useState(null);
  const [eventData, setEventData] = useState(null);
  const [showFires, setShowFires] = useState(true);
  const [showEvents, setShowEvents] = useState(true);
  const [satLoading, setSatLoading] = useState(false);
  const satTileIds = useRef([]);
  const satMarkerIds = useRef([]);

  // Initialize map
  useEffect(() => {
    if (mapRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: makeStyle('tactical'),
      center: MAP_CENTER,
      zoom: MAP_ZOOM,
      attributionControl: false,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: true }), 'bottom-right');
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 150 }), 'bottom-left');
    map.addControl(new maplibregl.FullscreenControl(), 'bottom-right');
    map.on('mousemove', (e) => setCoords({ lat: e.lngLat.lat.toFixed(5), lon: e.lngLat.lng.toFixed(5) }));
    map.on('click', (e) => onMapClick?.({ lat: e.lngLat.lat, lon: e.lngLat.lng }));
    mapRef.current = map;
    return () => { map.remove(); mapRef.current = null; };
  }, []);

  // Switch layer
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.setStyle(makeStyle(activeLayer));
    map.once('styledata', () => {
      applyRadarZones(map, radarZones, radarIdsRef);
      if (weatherEnabled && showRadar && radarData) {
        applyRadarOverlay(map, radarData, radarFrameIdx, radarOpacity, radarSourceIds);
      }
      if (weatherEnabled && showThreats && threatData?.threats?.length) {
        applyThreatRings(map, threatData.threats, threatLayerIds);
      }
    });
  }, [activeLayer]);

  // Radar zones
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (map.isStyleLoaded()) applyRadarZones(map, radarZones, radarIdsRef);
    else map.once('load', () => applyRadarZones(map, radarZones, radarIdsRef));
  }, [radarZones]);

  // Drone markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const currentIds = new Set(drones.map(d => d.drone_id));
    for (const id of Object.keys(markersRef.current)) {
      if (!currentIds.has(id)) { markersRef.current[id].remove(); delete markersRef.current[id]; }
    }
    for (const drone of drones) {
      const isSelected = drone.drone_id === selectedDrone;
      const color = getDroneColor(drone, isSelected);
      const size = isSelected ? 18 : 12;
      if (markersRef.current[drone.drone_id]) {
        markersRef.current[drone.drone_id].setLngLat([drone.lon, drone.lat]);
        markersRef.current[drone.drone_id].getPopup()?.setHTML(buildPopupHtml(drone));
        updateMarkerEl(markersRef.current[drone.drone_id].getElement(), drone, isSelected, color, size);
      } else {
        const el = document.createElement('div');
        updateMarkerEl(el, drone, isSelected, color, size);
        const popup = new maplibregl.Popup({ offset: 20, closeButton: false, className: 'drone-popup' }).setHTML(buildPopupHtml(drone));
        markersRef.current[drone.drone_id] = new maplibregl.Marker({ element: el }).setLngLat([drone.lon, drone.lat]).setPopup(popup).addTo(map);
      }
    }
  }, [drones, selectedDrone]);

  // Fetch weather + risk data
  const loadWeather = useCallback(async () => {
    setWeatherLoading(true);
    setWeatherError(null);
    try {
      const map = mapRef.current;
      let bounds = {};
      if (map) {
        const b = map.getBounds();
        const latPad = (b.getNorth() - b.getSouth()) * 0.1;
        const lonPad = (b.getEast() - b.getWest()) * 0.1;
        bounds = {
          lat_min: (b.getSouth() - latPad).toFixed(2),
          lat_max: (b.getNorth() + latPad).toFixed(2),
          lon_min: (b.getWest() - lonPad).toFixed(2),
          lon_max: (b.getEast() + lonPad).toFixed(2),
          step: map.getZoom() > 9 ? 0.15 : map.getZoom() > 7 ? 0.35 : 0.75,
        };
      }
      const riskBounds = { ...bounds, step: map && map.getZoom() > 8 ? 0.3 : map && map.getZoom() > 6 ? 0.6 : 1.0 };
      const [wind, radar, current, risk, threats] = await Promise.all([
        fetchWindGrid(bounds).catch(() => null),
        fetchRadarTiles().catch(() => null),
        fetchCurrentWeather(
          map ? map.getCenter().lat : 33.5,
          map ? map.getCenter().lng : -112.0,
        ).catch(() => null),
        fetchRiskHeatmap(riskBounds).catch(() => null),
        fetchThreatZones(bounds).catch(() => null),
      ]);
      setWindData(wind);
      setRadarData(radar);
      setCurrentWeather(current);
      setRiskData(risk);
      setThreatData(threats);
    } catch (e) {
      setWeatherError('Failed to load weather data');
    }
    setWeatherLoading(false);
  }, []);

  // Load satellite data
  const loadSatellite = useCallback(async () => {
    setSatLoading(true);
    try {
      const map = mapRef.current;
      let bounds = {};
      if (map) {
        const b = map.getBounds();
        bounds = {
          lat_min: b.getSouth().toFixed(2),
          lat_max: b.getNorth().toFixed(2),
          lon_min: b.getWest().toFixed(2),
          lon_max: b.getEast().toFixed(2),
        };
      }
      const [layers, fires, events] = await Promise.all([
        fetchSatelliteLayers().catch(() => null),
        fetchFireHotspots(bounds).catch(() => null),
        fetchNaturalEvents(30).catch(() => null),
      ]);
      setSatLayers(layers);
      setFireData(fires);
      setEventData(events);
      // Default: enable MODIS Terra + Thermal Anomalies
      if (layers?.layers && Object.keys(satActiveLayers).length === 0) {
        setSatActiveLayers({ modis_terra: true, thermal_anomalies: true });
      }
    } catch (e) {
      console.error('Satellite load error:', e);
    }
    setSatLoading(false);
  }, [satActiveLayers]);

  // Toggle satellite on/off
  useEffect(() => {
    if (satEnabled) {
      loadSatellite();
    } else {
      removeSatOverlays(mapRef.current, satTileIds, satMarkerIds);
    }
  }, [satEnabled, loadSatellite]);

  // Satellite tile overlays
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !satEnabled || !satLayers?.layers) return;
    const apply = () => applySatTileLayers(map, satLayers.layers, satActiveLayers, satTileIds);
    if (map.isStyleLoaded()) apply();
    else map.once('load', apply);
  }, [satLayers, satActiveLayers, satEnabled]);

  // Fire hotspot markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !satEnabled) return;
    if (!showFires || !fireData?.fires?.length) {
      removeSatMarkerLayer(map, 'sat-fires', satMarkerIds);
      return;
    }
    const apply = () => applyFireMarkers(map, fireData.fires, satMarkerIds);
    if (map.isStyleLoaded()) apply();
    else map.once('load', apply);
    return () => removeSatMarkerLayer(map, 'sat-fires', satMarkerIds);
  }, [fireData, showFires, satEnabled]);

  // Natural event markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !satEnabled) return;
    if (!showEvents || !eventData?.events?.length) {
      removeSatMarkerLayer(map, 'sat-events', satMarkerIds);
      return;
    }
    const apply = () => applyEventMarkers(map, eventData.events, satMarkerIds);
    if (map.isStyleLoaded()) apply();
    else map.once('load', apply);
    return () => removeSatMarkerLayer(map, 'sat-events', satMarkerIds);
  }, [eventData, showEvents, satEnabled]);

  // Toggle weather on/off
  useEffect(() => {
    if (weatherEnabled) {
      loadWeather();
    } else {
      if (windRendererRef.current) { windRendererRef.current.destroy(); windRendererRef.current = null; }
      if (tempCanvasRef.current) {
        const ctx = tempCanvasRef.current.getContext('2d');
        ctx.clearRect(0, 0, tempCanvasRef.current.width, tempCanvasRef.current.height);
      }
      if (riskCanvasRef.current) {
        const ctx = riskCanvasRef.current.getContext('2d');
        ctx.clearRect(0, 0, riskCanvasRef.current.width, riskCanvasRef.current.height);
      }
      const map = mapRef.current;
      if (map) {
        removeRadarOverlay(map, radarSourceIds);
        removeThreatRings(map, threatLayerIds);
      }
      if (radarAnimRef.current) { clearInterval(radarAnimRef.current); radarAnimRef.current = null; }
    }
  }, [weatherEnabled, loadWeather]);

  // Wind particle animation (canvas overlay)
  useEffect(() => {
    if (!weatherEnabled || !showWind || !windData?.grid?.length) {
      if (windRendererRef.current) { windRendererRef.current.destroy(); windRendererRef.current = null; }
      return;
    }
    const map = mapRef.current;
    const canvas = windCanvasRef.current;
    if (!map || !canvas) return;
    if (windRendererRef.current) windRendererRef.current.destroy();
    const field = new WindField(windData);
    if (!field.valid) return;
    const renderer = new WindParticleRenderer(canvas, map, field);
    windRendererRef.current = renderer;
    renderer.start();
    const onMove = () => {
      if (windRendererRef.current) { windRendererRef.current._resize(); windRendererRef.current._initParticles(); }
    };
    map.on('moveend', onMove);
    map.on('zoomend', onMove);
    return () => { renderer.destroy(); windRendererRef.current = null; map.off('moveend', onMove); map.off('zoomend', onMove); };
  }, [windData, showWind, weatherEnabled]);

  // Temperature heatmap (canvas overlay)
  useEffect(() => {
    const canvas = tempCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!weatherEnabled || !showTemp || !windData?.grid?.length) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      return;
    }
    const map = mapRef.current;
    if (!map) return;
    renderTempHeatmap(canvas, map, windData);
    const onMove = () => { if (weatherEnabled && showTemp && windData) renderTempHeatmap(canvas, map, windData); };
    map.on('moveend', onMove);
    return () => map.off('moveend', onMove);
  }, [windData, showTemp, weatherEnabled]);

  // Risk heatmap (canvas overlay)
  useEffect(() => {
    const canvas = riskCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!weatherEnabled || !showRisk || !riskData?.grid?.length) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      return;
    }
    const map = mapRef.current;
    if (!map) return;
    renderRiskHeatmap(canvas, map, riskData);
    const onMove = () => { if (weatherEnabled && showRisk && riskData) renderRiskHeatmap(canvas, map, riskData); };
    map.on('moveend', onMove);
    return () => map.off('moveend', onMove);
  }, [riskData, showRisk, weatherEnabled]);

  // Threat rings (GeoJSON layers on map)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (!weatherEnabled || !showThreats || !threatData?.threats?.length) {
      removeThreatRings(map, threatLayerIds);
      return;
    }
    const doApply = () => applyThreatRings(map, threatData.threats, threatLayerIds);
    if (map.isStyleLoaded()) doApply();
    else map.once('load', doApply);
    return () => removeThreatRings(map, threatLayerIds);
  }, [threatData, showThreats, weatherEnabled]);

  // Rain radar tile overlay
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !weatherEnabled) return;
    if (showRadar && radarData?.available) {
      const doApply = () => applyRadarOverlay(map, radarData, radarFrameIdx, radarOpacity, radarSourceIds);
      if (map.isStyleLoaded()) doApply();
      else map.once('load', doApply);
    } else {
      removeRadarOverlay(map, radarSourceIds);
    }
  }, [radarData, showRadar, radarFrameIdx, radarOpacity, weatherEnabled]);

  // Auto-select latest radar frame
  useEffect(() => {
    if (radarData?.radar_tiles?.length && radarFrameIdx < 0) {
      const pastFrames = radarData.radar_tiles.filter(f => !f.forecast);
      setRadarFrameIdx(Math.max(0, pastFrames.length - 1));
    }
  }, [radarData, radarFrameIdx]);

  // Radar animation (cycle through frames)
  useEffect(() => {
    if (!radarAnimating || !radarData?.radar_tiles?.length) {
      if (radarAnimRef.current) { clearInterval(radarAnimRef.current); radarAnimRef.current = null; }
      return;
    }
    radarAnimRef.current = setInterval(() => {
      setRadarFrameIdx(prev => (prev + 1) % radarData.radar_tiles.length);
    }, 800);
    return () => { clearInterval(radarAnimRef.current); radarAnimRef.current = null; };
  }, [radarAnimating, radarData]);

  const flyTo = (r) => mapRef.current?.flyTo({ center: r.center, zoom: r.zoom, duration: 2000 });

  const windDir = currentWeather?.wind_direction_deg;
  const windSpd = currentWeather?.wind_speed_kmh;
  const activeRadarFrame = radarData?.radar_tiles?.[radarFrameIdx];
  const radarTime = activeRadarFrame ? new Date(activeRadarFrame.time * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '';

  return (
    <div className="map-container" style={{ position: 'relative' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />

      {/* Risk heatmap canvas */}
      {weatherEnabled && (
        <canvas ref={riskCanvasRef} className="wx-canvas" style={{ opacity: showRisk ? 0.55 : 0 }} />
      )}
      {/* Temperature heatmap canvas */}
      {weatherEnabled && (
        <canvas ref={tempCanvasRef} className="wx-canvas" style={{ opacity: showTemp ? 0.5 : 0 }} />
      )}
      {/* Wind particle canvas */}
      {weatherEnabled && (
        <canvas ref={windCanvasRef} className="wx-canvas" style={{ opacity: showWind ? 1 : 0 }} />
      )}

      {/* Layer switcher */}
      <div className="map-layer-switcher">
        {Object.entries(LAYER_STYLES).map(([k, v]) => (
          <button key={k} className={`layer-btn ${activeLayer === k ? 'active' : ''}`} onClick={() => setActiveLayer(k)}>
            {v.label}
          </button>
        ))}
      </div>

      {/* Region presets */}
      <div className="map-region-bar">
        {REGIONS.map(r => (
          <button key={r.label} className="region-btn" onClick={() => flyTo(r)}>{r.label}</button>
        ))}
      </div>

      {/* Coordinate readout */}
      {coords && (
        <div className="map-coords">
          {coords.lat}, {coords.lon}
        </div>
      )}

      {/* HUD overlay */}
      <div style={{ position: 'absolute', top: 8, right: 50, fontSize: 10, color: '#00d4ff', textTransform: 'uppercase', letterSpacing: 1.5, fontFamily: "'Courier New',monospace", fontWeight: 'bold', textShadow: '0 0 8px rgba(0,212,255,0.5)', pointerEvents: 'none', zIndex: 5 }}>
        Global ISR Tactical Map
      </div>
      <div style={{ position: 'absolute', top: 24, right: 50, fontSize: 9, color: '#556677', fontFamily: "'Courier New',monospace", pointerEvents: 'none', zIndex: 5 }}>
        DRONES: {drones.length} | THREATS: {radarZones?.length || 0} | LAYER: {activeLayer.toUpperCase()}
        {weatherEnabled && ' | WEATHER: ACTIVE'}
        {satEnabled && ' | SATELLITE: ACTIVE'}
        {showThreats && threatData?.count > 0 && ` | AD SYSTEMS: ${threatData.count}`}
        {showRisk && riskData?.risk_summary && ` | AVG RISK: ${riskData.risk_summary.avg_risk}`}
        {satEnabled && fireData?.count > 0 && ` | FIRES: ${fireData.count}`}
        {satEnabled && eventData?.count > 0 && ` | EVENTS: ${eventData.count}`}
      </div>

      {/* Weather & Satellite toggle buttons */}
      <div className="wx-toggle-container">
        <button
          className={`wx-toggle-btn ${weatherEnabled ? 'active' : ''}`}
          onClick={() => setWeatherEnabled(prev => !prev)}
        >
          {weatherLoading ? 'LOADING...' : weatherEnabled ? 'WEATHER ON' : 'WEATHER'}
        </button>
        <button
          className={`wx-toggle-btn ${satEnabled ? 'active' : ''}`}
          onClick={() => setSatEnabled(prev => !prev)}
          style={{ marginLeft: 6, background: satEnabled ? 'rgba(0, 200, 120, 0.25)' : undefined, borderColor: satEnabled ? '#00c878' : undefined }}
        >
          {satLoading ? 'LOADING...' : satEnabled ? 'SATELLITE ON' : 'SATELLITE'}
        </button>
      </div>

      {/* Weather control panel */}
      {weatherEnabled && (
        <div className="wx-panel">
          <div className="wx-panel-title">LIVE WEATHER</div>

          {weatherError && <div className="wx-error">{weatherError}</div>}

          {/* Current weather summary */}
          {currentWeather?.available && (
            <div className="wx-current">
              <div className="wx-current-main">
                <span className="wx-temp">{currentWeather.temperature_c?.toFixed(1)}&deg;C</span>
                <span className="wx-desc">{currentWeather.weather_description}</span>
              </div>
              <div className="wx-current-details">
                <span>Wind: {windSpd?.toFixed(0)} km/h @ {windDir}&deg;</span>
                <span>Gusts: {currentWeather.wind_gusts_kmh?.toFixed(0)} km/h</span>
                <span>Cloud: {currentWeather.cloud_cover_pct}%</span>
                <span>Humidity: {currentWeather.humidity_pct}%</span>
                <span>Pressure: {currentWeather.pressure_hpa} hPa</span>
                {currentWeather.precipitation_mm > 0 && (
                  <span className="wx-precip-active">Precip: {currentWeather.precipitation_mm} mm</span>
                )}
              </div>
            </div>
          )}

          {/* Risk summary */}
          {riskData?.risk_summary && (showRisk || showThreats) && (
            <div className="wx-current" style={{ borderLeftColor: riskData.risk_summary.critical_cells > 0 ? '#ff3040' : riskData.risk_summary.high_cells > 0 ? '#ff6600' : '#00c850' }}>
              <div className="wx-current-main">
                <span className="wx-temp" style={{ color: riskData.risk_summary.avg_risk > 50 ? '#ff3040' : riskData.risk_summary.avg_risk > 25 ? '#ffaa00' : '#00c850' }}>
                  {riskData.risk_summary.avg_risk}
                </span>
                <span className="wx-desc">AVG RISK SCORE</span>
              </div>
              <div className="wx-current-details">
                <span>Max Risk: {riskData.risk_summary.max_risk}</span>
                <span style={{ color: '#ff3040' }}>Critical Cells: {riskData.risk_summary.critical_cells}</span>
                <span style={{ color: '#ff6600' }}>High Cells: {riskData.risk_summary.high_cells}</span>
                {threatData?.count > 0 && <span style={{ color: '#ffcc00' }}>AD Systems: {threatData.count}</span>}
                <span>Grid Points: {riskData.point_count}</span>
              </div>
            </div>
          )}

          {/* Layer toggles */}
          <div className="wx-controls">
            <label className="wx-control-row">
              <input type="checkbox" checked={showWind} onChange={e => setShowWind(e.target.checked)} />
              <span>Wind Flow</span>
              {windData?.grid?.length > 0 && <span className="wx-badge">{windData.point_count} pts</span>}
            </label>
            <label className="wx-control-row">
              <input type="checkbox" checked={showRadar} onChange={e => setShowRadar(e.target.checked)} />
              <span>Rain Radar</span>
              {radarData?.available && <span className="wx-badge">LIVE</span>}
            </label>
            <label className="wx-control-row">
              <input type="checkbox" checked={showTemp} onChange={e => setShowTemp(e.target.checked)} />
              <span>Temperature</span>
            </label>
            <label className="wx-control-row">
              <input type="checkbox" checked={showRisk} onChange={e => setShowRisk(e.target.checked)} />
              <span>Risk Heatmap</span>
              {riskData?.risk_summary && <span className="wx-badge" style={{ background: riskData.risk_summary.critical_cells > 0 ? '#ff3040' : '#00aa44' }}>
                {riskData.risk_summary.critical_cells > 0 ? `${riskData.risk_summary.critical_cells} CRIT` : 'OK'}
              </span>}
            </label>
            <label className="wx-control-row">
              <input type="checkbox" checked={showThreats} onChange={e => setShowThreats(e.target.checked)} />
              <span>Air Defense Rings</span>
              {threatData?.count > 0 && <span className="wx-badge" style={{ background: '#ff6600' }}>{threatData.count} SYS</span>}
            </label>
          </div>

          {/* Radar timeline controls */}
          {showRadar && radarData?.available && radarData.radar_tiles?.length > 1 && (
            <div className="wx-radar-section">
              <div className="wx-radar-header">
                <span className="wx-section-label">RADAR TIMELINE</span>
                <button
                  className={`wx-anim-btn ${radarAnimating ? 'active' : ''}`}
                  onClick={() => setRadarAnimating(prev => !prev)}
                >
                  {radarAnimating ? 'STOP' : 'PLAY'}
                </button>
              </div>
              <div className="wx-timeline">
                <input
                  type="range" min="0" max={radarData.radar_tiles.length - 1}
                  value={radarFrameIdx >= 0 ? radarFrameIdx : 0}
                  onChange={e => { setRadarAnimating(false); setRadarFrameIdx(parseInt(e.target.value)); }}
                  className="wx-timeline-slider"
                />
                <div className="wx-timeline-labels">
                  <span>{radarData.radar_tiles[0] ? new Date(radarData.radar_tiles[0].time * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''}</span>
                  <span className="wx-timeline-current">{radarTime}{activeRadarFrame?.forecast ? ' (forecast)' : ''}</span>
                  <span>{radarData.radar_tiles[radarData.radar_tiles.length - 1] ? new Date(radarData.radar_tiles[radarData.radar_tiles.length - 1].time * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''}</span>
                </div>
              </div>
              <label className="wx-opacity-row">
                <span>Opacity</span>
                <input type="range" min="0.1" max="1" step="0.05" value={radarOpacity} onChange={e => setRadarOpacity(parseFloat(e.target.value))} />
                <span>{Math.round(radarOpacity * 100)}%</span>
              </label>
            </div>
          )}

          {/* Gradient legends */}
          <div className="wx-legends">
            {showWind && (
              <div className="wx-legend">
                <div className="wx-legend-title">WIND (km/h)</div>
                <div className="wx-gradient-bar wx-wind-gradient"></div>
                <div className="wx-gradient-labels"><span>0</span><span>15</span><span>30</span><span>50+</span></div>
              </div>
            )}
            {showTemp && (
              <div className="wx-legend">
                <div className="wx-legend-title">TEMP (&deg;C)</div>
                <div className="wx-gradient-bar wx-temp-gradient"></div>
                <div className="wx-gradient-labels"><span>-10</span><span>0</span><span>15</span><span>30</span><span>40+</span></div>
              </div>
            )}
            {showRadar && (
              <div className="wx-legend">
                <div className="wx-legend-title">PRECIPITATION</div>
                <div className="wx-gradient-bar wx-rain-gradient"></div>
                <div className="wx-gradient-labels"><span>Light</span><span>Moderate</span><span>Heavy</span><span>Extreme</span></div>
              </div>
            )}
            {showRisk && (
              <div className="wx-legend">
                <div className="wx-legend-title">RISK LEVEL</div>
                <div className="wx-gradient-bar" style={{ background: 'linear-gradient(to right, #00c850, #90c820, #dca000, #ff6600, #ff2020)' }}></div>
                <div className="wx-gradient-labels"><span>Safe</span><span>Low</span><span>Medium</span><span>High</span><span>Critical</span></div>
              </div>
            )}
            {showThreats && threatData?.count > 0 && (
              <div className="wx-legend">
                <div className="wx-legend-title">AIR DEFENSE</div>
                <div style={{ display: 'flex', gap: 8, fontSize: 9, marginTop: 4 }}>
                  <span style={{ color: '#ff2040' }}>● Critical</span>
                  <span style={{ color: '#ff6600' }}>● High</span>
                  <span style={{ color: '#ffcc00' }}>● Medium</span>
                  <span style={{ color: '#00ccff' }}>● Low</span>
                </div>
              </div>
            )}
          </div>

          {/* Refresh button */}
          <button className="wx-refresh-btn" onClick={loadWeather} disabled={weatherLoading}>
            {weatherLoading ? 'UPDATING...' : 'REFRESH WEATHER'}
          </button>
        </div>
      )}

      {/* Satellite control panel */}
      {satEnabled && (
        <div className="wx-panel" style={{ top: weatherEnabled ? 'auto' : 60, bottom: weatherEnabled ? 10 : 'auto', right: weatherEnabled ? 240 : 10, borderColor: 'rgba(0,200,120,0.3)' }}>
          <div className="wx-panel-title" style={{ color: '#00c878' }}>NASA SATELLITE</div>

          {satLayers?.date && (
            <div style={{ fontSize: 9, color: '#667', marginBottom: 6, fontFamily: "'Courier New',monospace" }}>
              Imagery date: {satLayers.date}
            </div>
          )}

          {/* Satellite layer toggles */}
          <div className="wx-controls">
            <div style={{ fontSize: 9, color: '#00c878', marginBottom: 4, textTransform: 'uppercase', letterSpacing: 1 }}>Tile Overlays</div>
            {satLayers?.layers?.map(layer => (
              <label key={layer.key} className="wx-control-row">
                <input
                  type="checkbox"
                  checked={!!satActiveLayers[layer.key]}
                  onChange={e => setSatActiveLayers(prev => ({ ...prev, [layer.key]: e.target.checked }))}
                />
                <span title={layer.description}>{layer.label}</span>
              </label>
            ))}
          </div>

          {/* Data layer toggles */}
          <div className="wx-controls" style={{ marginTop: 8 }}>
            <div style={{ fontSize: 9, color: '#00c878', marginBottom: 4, textTransform: 'uppercase', letterSpacing: 1 }}>Data Feeds</div>
            <label className="wx-control-row">
              <input type="checkbox" checked={showFires} onChange={e => setShowFires(e.target.checked)} />
              <span>Fire Hotspots</span>
              {fireData?.count > 0 && <span className="wx-badge" style={{ background: '#ff4400' }}>{fireData.count}</span>}
            </label>
            <label className="wx-control-row">
              <input type="checkbox" checked={showEvents} onChange={e => setShowEvents(e.target.checked)} />
              <span>Natural Events</span>
              {eventData?.count > 0 && <span className="wx-badge" style={{ background: '#aa44ff' }}>{eventData.count}</span>}
            </label>
          </div>

          {/* Event list */}
          {showEvents && eventData?.events?.length > 0 && (
            <div style={{ marginTop: 8, maxHeight: 120, overflowY: 'auto', fontSize: 9, color: '#aab' }}>
              <div style={{ fontSize: 9, color: '#00c878', marginBottom: 4, textTransform: 'uppercase', letterSpacing: 1 }}>Recent Events</div>
              {eventData.events.slice(0, 10).map(ev => (
                <div key={ev.id} style={{ padding: '2px 0', borderBottom: '1px solid rgba(255,255,255,0.05)' }}>
                  <span style={{ color: getEventColor(ev.categories) }}>&#9679;</span>{' '}
                  {ev.title}
                </div>
              ))}
            </div>
          )}

          {/* Legends */}
          <div className="wx-legends">
            {showFires && fireData?.count > 0 && (
              <div className="wx-legend">
                <div className="wx-legend-title">FIRE HOTSPOTS</div>
                <div style={{ display: 'flex', gap: 8, fontSize: 9, marginTop: 4 }}>
                  <span style={{ color: '#ff2200' }}>&#9679; High</span>
                  <span style={{ color: '#ff6600' }}>&#9679; Medium</span>
                  <span style={{ color: '#ffaa00' }}>&#9679; Low</span>
                </div>
              </div>
            )}
            {showEvents && eventData?.count > 0 && (
              <div className="wx-legend">
                <div className="wx-legend-title">EVENT TYPES</div>
                <div style={{ display: 'flex', gap: 8, fontSize: 9, marginTop: 4, flexWrap: 'wrap' }}>
                  <span style={{ color: '#ff4400' }}>&#9679; Wildfire</span>
                  <span style={{ color: '#ff2266' }}>&#9679; Volcano</span>
                  <span style={{ color: '#4488ff' }}>&#9679; Storm</span>
                  <span style={{ color: '#44ddff' }}>&#9679; Iceberg</span>
                  <span style={{ color: '#aaaa44' }}>&#9679; Other</span>
                </div>
              </div>
            )}
          </div>

          <button className="wx-refresh-btn" onClick={loadSatellite} disabled={satLoading} style={{ borderColor: 'rgba(0,200,120,0.4)' }}>
            {satLoading ? 'UPDATING...' : 'REFRESH SATELLITE'}
          </button>
        </div>
      )}
    </div>
  );
}

function applyRadarZones(map, radarZones, radarIdsRef) {
  for (const id of radarIdsRef.current) {
    if (map.getLayer(id)) map.removeLayer(id);
    if (map.getLayer(id + '-border')) map.removeLayer(id + '-border');
    if (map.getSource(id)) map.removeSource(id);
  }
  radarIdsRef.current = [];
  for (const zone of radarZones || []) {
    const id = `radar-${zone.zone_id}`;
    const color = getThreatColor(zone.threat_level);
    map.addSource(id, { type: 'geojson', data: createCircleGeoJSON(zone.lon, zone.lat, zone.radius_km) });
    map.addLayer({ id, type: 'fill', source: id, paint: { 'fill-color': color, 'fill-opacity': 0.15 } });
    map.addLayer({ id: id + '-border', type: 'line', source: id, paint: { 'line-color': color, 'line-width': 1.5, 'line-opacity': 0.7, 'line-dasharray': [3, 2] } });
    radarIdsRef.current.push(id);
  }
}

/* ── Rain radar tile overlay ── */
function applyRadarOverlay(map, radarData, frameIdx, opacity, radarSourceIds) {
  removeRadarOverlay(map, radarSourceIds);
  if (!radarData?.available || !radarData?.radar_tiles?.length) return;

  const idx = frameIdx >= 0 && frameIdx < radarData.radar_tiles.length
    ? frameIdx
    : radarData.radar_tiles.length - 1;
  const frame = radarData.radar_tiles[idx];
  if (!frame) return;

  const sourceId = 'wx-radar-tiles';
  const layerId = 'wx-radar-layer';

  map.addSource(sourceId, {
    type: 'raster',
    tiles: [frame.tile_url],
    tileSize: 256,
    attribution: '© RainViewer',
  });
  map.addLayer({
    id: layerId,
    type: 'raster',
    source: sourceId,
    paint: {
      'raster-opacity': opacity,
      'raster-fade-duration': 300,
    },
  });
  radarSourceIds.current = [{ sourceId, layerId }];
}

function removeRadarOverlay(map, radarSourceIds) {
  for (const { sourceId, layerId } of radarSourceIds.current) {
    if (map.getLayer(layerId)) map.removeLayer(layerId);
    if (map.getSource(sourceId)) map.removeSource(sourceId);
  }
  radarSourceIds.current = [];
}

/* ── Satellite tile overlays (NASA GIBS) ── */
function applySatTileLayers(map, layers, activeLayers, satTileIds) {
  // Remove old satellite tile layers
  for (const { sourceId, layerId } of satTileIds.current) {
    if (map.getLayer(layerId)) map.removeLayer(layerId);
    if (map.getSource(sourceId)) map.removeSource(sourceId);
  }
  satTileIds.current = [];

  // Add active satellite layers
  for (const layer of layers) {
    if (!activeLayers[layer.key]) continue;
    const sourceId = `sat-tile-${layer.key}`;
    const layerId = `sat-layer-${layer.key}`;
    try {
      map.addSource(sourceId, {
        type: 'raster',
        tiles: [layer.tile_url],
        tileSize: 256,
        maxzoom: layer.max_zoom || 9,
        attribution: '© NASA GIBS',
      });
      map.addLayer({
        id: layerId,
        type: 'raster',
        source: sourceId,
        paint: { 'raster-opacity': 0.7, 'raster-fade-duration': 300 },
      });
      satTileIds.current.push({ sourceId, layerId });
    } catch (e) {
      console.warn('Failed to add satellite layer:', layer.key, e);
    }
  }
}

/* ── Fire hotspot markers ── */
function applyFireMarkers(map, fires, satMarkerIds) {
  removeSatMarkerLayer(map, 'sat-fires', satMarkerIds);
  if (!fires?.length) return;

  const geojson = {
    type: 'FeatureCollection',
    features: fires.map((f, i) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [f.lon, f.lat] },
      properties: {
        id: `fire-${i}`,
        brightness: f.brightness || 0,
        confidence: f.confidence || 'n',
        date: f.date || '',
        title: f.title || `Fire (${f.brightness?.toFixed(0) || '?'}K)`,
        source: f.source || 'VIIRS',
      },
    })),
  };

  try {
    map.addSource('sat-fires', { type: 'geojson', data: geojson });
    map.addLayer({
      id: 'sat-fires-heat',
      type: 'circle',
      source: 'sat-fires',
      paint: {
        'circle-radius': ['interpolate', ['linear'], ['get', 'brightness'], 0, 4, 300, 6, 400, 10, 500, 14],
        'circle-color': ['interpolate', ['linear'], ['get', 'brightness'], 0, '#ffaa00', 300, '#ff6600', 400, '#ff2200', 500, '#ff0000'],
        'circle-opacity': 0.8,
        'circle-blur': 0.3,
        'circle-stroke-width': 1,
        'circle-stroke-color': '#ff4400',
        'circle-stroke-opacity': 0.5,
      },
    });
    satMarkerIds.current.push('sat-fires');

    // Popups for fire markers
    map.on('click', 'sat-fires-heat', (e) => {
      if (!e.features?.length) return;
      const p = e.features[0].properties;
      new maplibregl.Popup({ closeButton: true, closeOnClick: true })
        .setLngLat(e.lngLat)
        .setHTML(`<div style="font-size:11px;color:#ff6600"><strong>${p.source} Fire</strong><br/>Brightness: ${p.brightness}K<br/>Confidence: ${p.confidence}<br/>Date: ${p.date}</div>`)
        .addTo(map);
    });
    map.on('mouseenter', 'sat-fires-heat', () => { map.getCanvas().style.cursor = 'pointer'; });
    map.on('mouseleave', 'sat-fires-heat', () => { map.getCanvas().style.cursor = ''; });
  } catch (e) {
    console.warn('Failed to add fire markers:', e);
  }
}

/* ── Natural event markers (NASA EONET) ── */
function getEventColor(categories) {
  if (!categories?.length) return '#aaaa44';
  const cat = categories[0].toLowerCase();
  if (cat.includes('wildfire') || cat.includes('fire')) return '#ff4400';
  if (cat.includes('volcano')) return '#ff2266';
  if (cat.includes('storm') || cat.includes('cyclone') || cat.includes('hurricane')) return '#4488ff';
  if (cat.includes('ice') || cat.includes('iceberg')) return '#44ddff';
  if (cat.includes('earthquake')) return '#cc8800';
  if (cat.includes('flood')) return '#2266ff';
  if (cat.includes('drought')) return '#aa6600';
  return '#aaaa44';
}

function applyEventMarkers(map, events, satMarkerIds) {
  removeSatMarkerLayer(map, 'sat-events', satMarkerIds);
  if (!events?.length) return;

  const geojson = {
    type: 'FeatureCollection',
    features: events.map(ev => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [ev.latest_coords.lon, ev.latest_coords.lat] },
      properties: {
        id: ev.id,
        title: ev.title,
        categories: ev.categories.join(', '),
        color: getEventColor(ev.categories),
      },
    })),
  };

  try {
    map.addSource('sat-events', { type: 'geojson', data: geojson });
    map.addLayer({
      id: 'sat-events-circle',
      type: 'circle',
      source: 'sat-events',
      paint: {
        'circle-radius': 7,
        'circle-color': ['get', 'color'],
        'circle-opacity': 0.8,
        'circle-stroke-width': 1.5,
        'circle-stroke-color': '#ffffff',
        'circle-stroke-opacity': 0.6,
      },
    });
    satMarkerIds.current.push('sat-events');

    map.on('click', 'sat-events-circle', (e) => {
      if (!e.features?.length) return;
      const p = e.features[0].properties;
      new maplibregl.Popup({ closeButton: true, closeOnClick: true })
        .setLngLat(e.lngLat)
        .setHTML(`<div style="font-size:11px"><strong style="color:${p.color}">${p.title}</strong><br/><span style="color:#889">${p.categories}</span></div>`)
        .addTo(map);
    });
    map.on('mouseenter', 'sat-events-circle', () => { map.getCanvas().style.cursor = 'pointer'; });
    map.on('mouseleave', 'sat-events-circle', () => { map.getCanvas().style.cursor = ''; });
  } catch (e) {
    console.warn('Failed to add event markers:', e);
  }
}

/* ── Satellite cleanup helpers ── */
function removeSatMarkerLayer(map, prefix, satMarkerIds) {
  if (!map) return;
  const layerSuffixes = ['-heat', '-circle'];
  for (const suffix of layerSuffixes) {
    const layerId = prefix + suffix;
    if (map.getLayer(layerId)) map.removeLayer(layerId);
  }
  if (map.getSource(prefix)) map.removeSource(prefix);
  satMarkerIds.current = satMarkerIds.current.filter(id => id !== prefix);
}

function removeSatOverlays(map, satTileIds, satMarkerIds) {
  if (!map) return;
  for (const { sourceId, layerId } of satTileIds.current) {
    if (map.getLayer(layerId)) map.removeLayer(layerId);
    if (map.getSource(sourceId)) map.removeSource(sourceId);
  }
  satTileIds.current = [];
  removeSatMarkerLayer(map, 'sat-fires', satMarkerIds);
  removeSatMarkerLayer(map, 'sat-events', satMarkerIds);
}
