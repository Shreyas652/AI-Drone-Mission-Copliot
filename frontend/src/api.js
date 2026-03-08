const API_BASE = '/api';

// Read API key from environment (set VITE_API_KEY when auth is enabled)
const API_KEY = import.meta.env.VITE_API_KEY || '';

function authHeaders(extra = {}) {
  const headers = { ...extra };
  if (API_KEY) headers['X-API-Key'] = API_KEY;
  return headers;
}

export async function fetchDroneStatus() {
  const res = await fetch(`${API_BASE}/drones/status`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch drone status');
  return res.json();
}

export async function fetchTelemetrySummary() {
  const res = await fetch(`${API_BASE}/drones/telemetry/summary`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch telemetry summary');
  return res.json();
}

export async function quickRiskAssessment(params) {
  const res = await fetch(`${API_BASE}/risk/quick`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error('Risk assessment failed');
  return res.json();
}

export async function aiRiskAssessment(params) {
  const res = await fetch(`${API_BASE}/risk/ai`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error('AI risk assessment failed');
  return res.json();
}

export async function createMission(mission) {
  const res = await fetch(`${API_BASE}/missions/create`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(mission),
  });
  if (!res.ok) throw new Error('Failed to create mission');
  return res.json();
}

export async function analyzeMission(missionId) {
  const res = await fetch(`${API_BASE}/missions/${encodeURIComponent(missionId)}/analyze`, {
    method: 'POST',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error('Mission analysis failed');
  return res.json();
}

export async function simulateScenarios(params) {
  const res = await fetch(`${API_BASE}/missions/scenarios/simulate`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error('Scenario simulation failed');
  return res.json();
}

export async function recommendRoute(params) {
  const res = await fetch(`${API_BASE}/missions/route/recommend`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error('Route recommendation failed');
  return res.json();
}

export function createTelemetryWebSocket(onMessage) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const url = `${protocol}//${window.location.host}/api/drones/ws/telemetry`;

  let ws = null;
  let reconnectAttempts = 0;
  const maxReconnect = 10;
  let closed = false;

  function connect() {
    ws = new WebSocket(url);
    ws.onopen = () => {
      reconnectAttempts = 0;
      console.log('WebSocket connected');
    };
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      onMessage(data);
    };
    ws.onerror = (err) => console.error('WebSocket error:', err);
    ws.onclose = () => {
      if (closed) return;
      if (reconnectAttempts < maxReconnect) {
        const delay = Math.min(1000 * Math.pow(2, reconnectAttempts), 30000);
        reconnectAttempts++;
        console.log(`WebSocket reconnecting in ${delay}ms (attempt ${reconnectAttempts}/${maxReconnect})`);
        setTimeout(connect, delay);
      } else {
        console.warn('WebSocket max reconnection attempts reached');
      }
    };
  }

  connect();

  // Return close function to cleanly shut down
  return {
    close: () => { closed = true; if (ws) ws.close(); },
    get readyState() { return ws ? ws.readyState : WebSocket.CLOSED },
  };
}

// ── Intelligence API ──

export async function analyzeImage(file, context = '') {
  const form = new FormData();
  form.append('file', file);
  form.append('context', context);
  const res = await fetch(`${API_BASE}/intel/analyze/drone-image`, { method: 'POST', headers: authHeaders(), body: form });
  if (!res.ok) throw new Error('Image analysis failed');
  return res.json();
}

export async function analyzeSatellite(file, region = '') {
  const form = new FormData();
  form.append('file', file);
  form.append('region', region);
  const res = await fetch(`${API_BASE}/intel/analyze/satellite`, { method: 'POST', headers: authHeaders(), body: form });
  if (!res.ok) throw new Error('Satellite analysis failed');
  return res.json();
}

export async function analyzeVideoFrame(file, frameNumber = 0, totalFrames = 1) {
  const form = new FormData();
  form.append('file', file);
  form.append('frame_number', String(frameNumber));
  form.append('total_frames', String(totalFrames));
  const res = await fetch(`${API_BASE}/intel/analyze/video-frame`, { method: 'POST', headers: authHeaders(), body: form });
  if (!res.ok) throw new Error('Video frame analysis failed');
  return res.json();
}

export async function analyzeSensorLogs(logData, sensorTypes = []) {
  const res = await fetch(`${API_BASE}/intel/analyze/sensor-logs`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ log_data: logData, sensor_types: sensorTypes }),
  });
  if (!res.ok) throw new Error('Sensor log analysis failed');
  return res.json();
}

export async function generateIntelReport(analysisIds = [], missionContext = '') {
  const res = await fetch(`${API_BASE}/intel/report/generate`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ analysis_ids: analysisIds, mission_context: missionContext }),
  });
  if (!res.ok) throw new Error('Report generation failed');
  return res.json();
}

export async function fetchAnalyses(limit = 50) {
  const res = await fetch(`${API_BASE}/intel/analyses?limit=${limit}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch analyses');
  return res.json();
}

export async function fetchReports(limit = 20) {
  const res = await fetch(`${API_BASE}/intel/reports?limit=${limit}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch reports');
  return res.json();
}

// ── RAG Knowledge Base API ──

export async function ragQuery(query, useNova = true, topK = 5) {
  const res = await fetch(`${API_BASE}/rag/query`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ query, use_nova: useNova, top_k: topK }),
  });
  if (!res.ok) throw new Error('RAG query failed');
  return res.json();
}

export async function ragSearch(query, topK = 5) {
  const res = await fetch(`${API_BASE}/rag/search`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ query, top_k: topK }),
  });
  if (!res.ok) throw new Error('RAG search failed');
  return res.json();
}

export async function ragStats() {
  const res = await fetch(`${API_BASE}/rag/stats`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch RAG stats');
  return res.json();
}

// ── Agent API ──

export async function fetchAgentStatus() {
  const res = await fetch(`${API_BASE}/agent/status`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch agent status');
  return res.json();
}

export async function fetchAgentHistory(limit = 50) {
  const res = await fetch(`${API_BASE}/agent/history?limit=${limit}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch agent history');
  return res.json();
}

export async function fetchAgentAlerts(severity = 'warning') {
  const res = await fetch(`${API_BASE}/agent/alerts?severity=${encodeURIComponent(severity)}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch agent alerts');
  return res.json();
}

export async function fetchAgentDecisions() {
  const res = await fetch(`${API_BASE}/agent/decisions`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch agent decisions');
  return res.json();
}

export function createAgentWebSocket(onMessage) {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const url = `${protocol}//${window.location.host}/api/agent/ws`;

  let ws = null;
  let reconnectAttempts = 0;
  const maxReconnect = 10;
  let closed = false;

  function connect() {
    ws = new WebSocket(url);
    ws.onopen = () => { reconnectAttempts = 0; };
    ws.onmessage = (event) => { onMessage(JSON.parse(event.data)); };
    ws.onerror = () => {};
    ws.onclose = () => {
      if (closed) return;
      if (reconnectAttempts < maxReconnect) {
        const delay = Math.min(1000 * Math.pow(2, reconnectAttempts), 30000);
        reconnectAttempts++;
        setTimeout(connect, delay);
      }
    };
  }
  connect();
  return { close: () => { closed = true; if (ws) ws.close(); } };
}

// ── MCP API ──

export async function fetchMCPInfo() {
  const res = await fetch(`${API_BASE}/mcp/info`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch MCP info');
  return res.json();
}

export async function fetchMCPTools() {
  const res = await fetch(`${API_BASE}/mcp/tools`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch MCP tools');
  return res.json();
}

export async function callMCPTool(name, args = {}) {
  const res = await fetch(`${API_BASE}/mcp/call`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ name, arguments: args }),
  });
  if (!res.ok) throw new Error('MCP tool call failed');
  return res.json();
}

// ── Multi-Agent API ──

export async function fetchMultiAgentStatus() {
  const res = await fetch(`${API_BASE}/agents/status`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch multi-agent status');
  return res.json();
}

export async function fetchMultiAgentBriefs() {
  const res = await fetch(`${API_BASE}/agents/briefs`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch multi-agent briefs');
  return res.json();
}

export async function fetchMultiAgentAssessments() {
  const res = await fetch(`${API_BASE}/agents/assessments`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch multi-agent assessments');
  return res.json();
}

export async function fetchBusHistory(msgType = null, limit = 50) {
  const params = new URLSearchParams({ limit });
  if (msgType) params.set('msg_type', msgType);
  const res = await fetch(`${API_BASE}/agents/bus/history?${params}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch bus history');
  return res.json();
}

// ── PDF Reports ──

export function getMissionPDFUrl() {
  return `${API_BASE}/reports/mission-pdf`;
}

// ── Weather API ──

export async function fetchWindGrid(bounds = {}) {
  const params = new URLSearchParams();
  if (bounds.lat_min != null) params.set('lat_min', bounds.lat_min);
  if (bounds.lat_max != null) params.set('lat_max', bounds.lat_max);
  if (bounds.lon_min != null) params.set('lon_min', bounds.lon_min);
  if (bounds.lon_max != null) params.set('lon_max', bounds.lon_max);
  if (bounds.step != null) params.set('step', bounds.step);
  const qs = params.toString();
  const res = await fetch(`${API_BASE}/weather/wind-grid${qs ? '?' + qs : ''}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch wind grid');
  return res.json();
}

export async function fetchRadarTiles() {
  const res = await fetch(`${API_BASE}/weather/radar-tiles`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch radar tiles');
  return res.json();
}

export async function fetchCurrentWeather(lat = 33.5, lon = -112.0) {
  const res = await fetch(`${API_BASE}/weather/current?lat=${lat}&lon=${lon}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch current weather');
  return res.json();
}

// ── Terrain & Threat API ──

export async function fetchRiskHeatmap(bounds = {}, droneAltitude = 300) {
  const params = new URLSearchParams();
  if (bounds.lat_min != null) params.set('lat_min', bounds.lat_min);
  if (bounds.lat_max != null) params.set('lat_max', bounds.lat_max);
  if (bounds.lon_min != null) params.set('lon_min', bounds.lon_min);
  if (bounds.lon_max != null) params.set('lon_max', bounds.lon_max);
  if (bounds.step != null) params.set('step', bounds.step);
  params.set('drone_altitude', droneAltitude);
  const qs = params.toString();
  const res = await fetch(`${API_BASE}/terrain/risk-heatmap${qs ? '?' + qs : ''}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch risk heatmap');
  return res.json();
}

export async function fetchThreatZones(bounds = {}) {
  const params = new URLSearchParams();
  if (bounds.lat_min != null) params.set('lat_min', bounds.lat_min);
  if (bounds.lat_max != null) params.set('lat_max', bounds.lat_max);
  if (bounds.lon_min != null) params.set('lon_min', bounds.lon_min);
  if (bounds.lon_max != null) params.set('lon_max', bounds.lon_max);
  const qs = params.toString();
  const res = await fetch(`${API_BASE}/terrain/threats${qs ? '?' + qs : ''}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch threat zones');
  return res.json();
}

export async function fetchElevationGrid(bounds = {}) {
  const params = new URLSearchParams();
  if (bounds.lat_min != null) params.set('lat_min', bounds.lat_min);
  if (bounds.lat_max != null) params.set('lat_max', bounds.lat_max);
  if (bounds.lon_min != null) params.set('lon_min', bounds.lon_min);
  if (bounds.lon_max != null) params.set('lon_max', bounds.lon_max);
  if (bounds.step != null) params.set('step', bounds.step);
  const qs = params.toString();
  const res = await fetch(`${API_BASE}/terrain/elevation-grid${qs ? '?' + qs : ''}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch elevation grid');
  return res.json();
}

/* ── Satellite Data (NASA GIBS / FIRMS / EONET) ───────────────────── */

export async function fetchSatelliteLayers(date) {
  const params = date ? `?date=${date}` : '';
  const res = await fetch(`${API_BASE}/satellite/layers${params}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch satellite layers');
  return res.json();
}

export async function fetchFireHotspots(bounds = {}) {
  const params = new URLSearchParams();
  if (bounds.lat_min != null) params.set('lat_min', bounds.lat_min);
  if (bounds.lat_max != null) params.set('lat_max', bounds.lat_max);
  if (bounds.lon_min != null) params.set('lon_min', bounds.lon_min);
  if (bounds.lon_max != null) params.set('lon_max', bounds.lon_max);
  const qs = params.toString();
  const res = await fetch(`${API_BASE}/satellite/fires${qs ? '?' + qs : ''}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch fire hotspots');
  return res.json();
}

export async function fetchNaturalEvents(days = 30) {
  const res = await fetch(`${API_BASE}/satellite/events?days=${days}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch natural events');
  return res.json();
}

/* ── Command Center (Live Drone → AI → Army Alerts) ───────────────── */

export async function fetchCommandStatus() {
  const res = await fetch(`${API_BASE}/command/status`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch command status');
  return res.json();
}

export async function fetchCommandAlerts(precedence) {
  const params = precedence ? `?precedence=${precedence}` : '';
  const res = await fetch(`${API_BASE}/command/alerts${params}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch command alerts');
  return res.json();
}

export async function fetchCommandDecisions(limit = 50) {
  const res = await fetch(`${API_BASE}/command/decisions?limit=${limit}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch command decisions');
  return res.json();
}

export async function fetchLiveDrones() {
  const res = await fetch(`${API_BASE}/command/live-drones`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch live drones');
  return res.json();
}

export async function acknowledgeAlert(alertId) {
  const res = await fetch(`${API_BASE}/command/alerts/${alertId}/acknowledge`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
  });
  if (!res.ok) throw new Error('Failed to acknowledge alert');
  return res.json();
}

export async function ingestDroneTelemetry(telemetry) {
  const res = await fetch(`${API_BASE}/command/ingest`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(telemetry),
  });
  if (!res.ok) throw new Error('Failed to ingest telemetry');
  return res.json();
}

// ── Live Video Feed API ──

export async function startVideoSession() {
  const res = await fetch(`${API_BASE}/video-feed/start-session`, { method: 'POST', headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to start video session');
  return res.json();
}

export async function analyzeVideoLiveFrame(file, sessionId = '', frameNumber = 0) {
  const form = new FormData();
  form.append('file', file);
  form.append('session_id', sessionId);
  form.append('frame_number', String(frameNumber));
  const res = await fetch(`${API_BASE}/video-feed/analyze-frame`, { method: 'POST', headers: authHeaders(), body: form });
  if (!res.ok) throw new Error('Live frame analysis failed');
  return res.json();
}

export async function fetchVideoSessionStatus(sessionId) {
  const res = await fetch(`${API_BASE}/video-feed/session/${sessionId}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch session status');
  return res.json();
}

export async function fetchRecentDetections(limit = 50) {
  const res = await fetch(`${API_BASE}/video-feed/detections?limit=${limit}`, { headers: authHeaders() });
  if (!res.ok) throw new Error('Failed to fetch detections');
  return res.json();
}

export function createVideoFeedWebSocket(onMessage) {
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsHost = window.location.hostname;
  const wsPort = '8000';
  const wsUrl = `${wsProtocol}//${wsHost}:${wsPort}/api/video-feed/ws/stream`;

  const ws = new WebSocket(wsUrl);
  ws.onmessage = (event) => {
    try { onMessage(JSON.parse(event.data)); } catch {}
  };
  return ws;
}

export function createCommandWebSocket(onMessage) {
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsHost = window.location.hostname;
  const wsPort = '8000';
  const wsUrl = `${wsProtocol}//${wsHost}:${wsPort}/api/command/ws/alerts`;

  let ws;
  let reconnectAttempts = 0;
  const maxReconnectAttempts = 10;

  function connect() {
    ws = new WebSocket(wsUrl);
    ws.onopen = () => { reconnectAttempts = 0; };
    ws.onmessage = (event) => {
      try { onMessage(JSON.parse(event.data)); } catch {}
    };
    ws.onclose = () => {
      if (reconnectAttempts < maxReconnectAttempts) {
        const delay = Math.min(1000 * Math.pow(2, reconnectAttempts), 30000);
        reconnectAttempts++;
        setTimeout(connect, delay);
      }
    };
    ws.onerror = () => {};
  }

  connect();
  return { close: () => { reconnectAttempts = maxReconnectAttempts; ws?.close(); } };
}
