import React, { useEffect, useState, useRef, useCallback } from 'react';
import {
  fetchCommandStatus,
  fetchCommandAlerts,
  fetchCommandDecisions,
  fetchLiveDrones,
  acknowledgeAlert,
  ingestDroneTelemetry,
  createCommandWebSocket,
} from '../api';

/* ── Color scheme ── */
const PREC_COLORS = {
  FLASH: '#ff1744',
  IMMEDIATE: '#ff6d00',
  PRIORITY: '#ffd600',
  ROUTINE: '#00c853',
};
const PREC_ICONS = {
  FLASH: '⚠',
  IMMEDIATE: '🔴',
  PRIORITY: '🟡',
  ROUTINE: '🟢',
};
const ACTION_COLORS = {
  ABORT: '#ff1744',
  HOLD: '#ff6d00',
  ESCALATE: '#d500f9',
  GO_WITH_MITIGATIONS: '#ffd600',
  GO: '#00c853',
};

export default function CommandCenter() {
  const [status, setStatus] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [decisions, setDecisions] = useState([]);
  const [liveDrones, setLiveDrones] = useState([]);
  const [tab, setTab] = useState('alerts');
  const [filterPrecedence, setFilterPrecedence] = useState(null);
  const [expandedAlert, setExpandedAlert] = useState(null);
  const [expandedDecision, setExpandedDecision] = useState(null);
  const [connectionStatus, setConnectionStatus] = useState('connecting');
  const [newAlertFlash, setNewAlertFlash] = useState(false);
  const wsRef = useRef(null);
  const audioRef = useRef(null);

  // Simulate drone connection form
  const [showIngest, setShowIngest] = useState(false);
  const [ingestForm, setIngestForm] = useState({
    drone_id: 'UAV-FIELD-001',
    lat: 33.50,
    lon: -112.05,
    altitude: 350,
    speed: 45,
    heading: 90,
    battery: 78,
    status: 'active',
  });

  // Poll REST endpoints
  const fetchAll = useCallback(async () => {
    try {
      const [s, a, d, l] = await Promise.all([
        fetchCommandStatus().catch(() => null),
        fetchCommandAlerts(filterPrecedence).catch(() => null),
        fetchCommandDecisions(30).catch(() => null),
        fetchLiveDrones().catch(() => null),
      ]);
      if (s) setStatus(s);
      if (a) setAlerts(a.alerts || []);
      if (d) setDecisions(d.decisions || []);
      if (l) setLiveDrones(l.drones || []);
      setConnectionStatus('connected');
    } catch {
      setConnectionStatus('error');
    }
  }, [filterPrecedence]);

  useEffect(() => {
    fetchAll();
    const interval = setInterval(fetchAll, 5000);
    return () => clearInterval(interval);
  }, [fetchAll]);

  // WebSocket for real-time alerts
  useEffect(() => {
    wsRef.current = createCommandWebSocket((msg) => {
      if (msg.type === 'initial_state') {
        setAlerts(msg.pending_alerts || []);
        setConnectionStatus('connected');
      } else if (msg.type === 'command_alert') {
        const alert = msg.alert;
        setAlerts(prev => [...prev, alert].slice(-100));
        // Flash notification for FLASH/IMMEDIATE
        if (alert.precedence === 'FLASH' || alert.precedence === 'IMMEDIATE') {
          setNewAlertFlash(true);
          setTimeout(() => setNewAlertFlash(false), 3000);
          // Play alert sound
          try {
            audioRef.current?.play().catch(() => {});
          } catch {}
        }
      } else if (msg.type === 'alert_acknowledged') {
        setAlerts(prev =>
          prev.map(a =>
            a.alert_id === msg.alert_id ? { ...a, acknowledged: true } : a
          )
        );
      }
    });
    return () => wsRef.current?.close();
  }, []);

  const handleAcknowledge = async (alertId) => {
    try {
      await acknowledgeAlert(alertId);
      setAlerts(prev =>
        prev.map(a => (a.alert_id === alertId ? { ...a, acknowledged: true } : a))
      );
    } catch (e) {
      console.error('Failed to acknowledge:', e);
    }
  };

  const handleIngestSubmit = async () => {
    try {
      await ingestDroneTelemetry(ingestForm);
      setShowIngest(false);
    } catch (e) {
      console.error('Ingest error:', e);
    }
  };

  const unackedFlash = alerts.filter(a => a.precedence === 'FLASH' && !a.acknowledged).length;
  const unackedImm = alerts.filter(a => a.precedence === 'IMMEDIATE' && !a.acknowledged).length;
  const unackedPri = alerts.filter(a => a.precedence === 'PRIORITY' && !a.acknowledged).length;

  return (
    <div className="command-center">
      {/* Hidden audio for alert sounds */}
      <audio ref={audioRef} preload="auto">
        <source src="data:audio/wav;base64,UklGRigAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQQAAAA=" type="audio/wav" />
      </audio>

      {/* Alert flash overlay */}
      {newAlertFlash && (
        <div className="cmd-flash-overlay" />
      )}

      {/* Top status bar */}
      <div className="cmd-status-bar">
        <div className="cmd-status-left">
          <span className={`cmd-status-dot ${connectionStatus}`} />
          <span className="cmd-status-label">COMMAND CENTER</span>
          <span className="cmd-status-tag">
            {status?.engine_running ? 'AI ENGINE ACTIVE' : 'AI ENGINE OFFLINE'}
          </span>
        </div>
        <div className="cmd-status-center">
          {unackedFlash > 0 && (
            <span className="cmd-counter flash">⚠ {unackedFlash} FLASH</span>
          )}
          {unackedImm > 0 && (
            <span className="cmd-counter immediate">🔴 {unackedImm} IMMEDIATE</span>
          )}
          {unackedPri > 0 && (
            <span className="cmd-counter priority">🟡 {unackedPri} PRIORITY</span>
          )}
        </div>
        <div className="cmd-status-right">
          <span>DRONES: {status?.simulated_drones || 0} SIM + {status?.live_drones || 0} LIVE</span>
          <span>DECISIONS: {status?.total_decisions || 0}</span>
          <button className="cmd-ingest-btn" onClick={() => setShowIngest(!showIngest)}>
            + CONNECT DRONE
          </button>
        </div>
      </div>

      {/* Main content */}
      <div className="cmd-content">
        {/* Left: Decision feed */}
        <div className="cmd-left-panel">
          <div className="cmd-section-header">
            <span>AI DRONE DECISIONS</span>
            <span className="cmd-badge">{decisions.length}</span>
          </div>
          <div className="cmd-decision-feed">
            {decisions.length === 0 && (
              <div className="cmd-empty">Waiting for AI decisions...</div>
            )}
            {[...decisions].reverse().map((d, i) => (
              <div
                key={d.decision_id || i}
                className={`cmd-decision-card ${expandedDecision === i ? 'expanded' : ''}`}
                onClick={() => setExpandedDecision(expandedDecision === i ? null : i)}
                style={{ borderLeftColor: ACTION_COLORS[d.action_type] || '#556' }}
              >
                <div className="cmd-decision-top">
                  <span className="cmd-decision-action" style={{ color: ACTION_COLORS[d.action_type] || '#fff' }}>
                    {d.action_type}
                  </span>
                  <span className="cmd-decision-drone">{d.drone_id}</span>
                  <span className="cmd-decision-risk" style={{
                    color: d.risk_score >= 60 ? '#ff1744' : d.risk_score >= 35 ? '#ffd600' : '#00c853'
                  }}>
                    RISK: {d.risk_score}
                  </span>
                  <span className="cmd-decision-prec" style={{ color: PREC_COLORS[d.precedence] }}>
                    {d.precedence}
                  </span>
                </div>
                <div className="cmd-decision-rec">{d.recommendation}</div>
                {expandedDecision === i && (
                  <div className="cmd-decision-details">
                    {d.reasoning && <div className="cmd-detail-row"><strong>Reasoning:</strong> {d.reasoning}</div>}
                    {d.threat_factors?.length > 0 && (
                      <div className="cmd-detail-row">
                        <strong>Threat Factors:</strong>
                        {d.threat_factors.map((f, j) => (
                          <span key={j} className="cmd-factor-tag">{f}</span>
                        ))}
                      </div>
                    )}
                    {d.multi_agent_brief && (
                      <div className="cmd-multi-brief">
                        <strong>Multi-Agent Assessment:</strong>
                        <div className="cmd-brief-bars">
                          <div className="cmd-brief-bar">
                            <span>Weather</span>
                            <div className="cmd-bar-track"><div className="cmd-bar-fill" style={{ width: `${d.multi_agent_brief.weather_risk}%`, background: '#4488ff' }} /></div>
                            <span>{d.multi_agent_brief.weather_risk}%</span>
                          </div>
                          <div className="cmd-brief-bar">
                            <span>Threat</span>
                            <div className="cmd-bar-track"><div className="cmd-bar-fill" style={{ width: `${d.multi_agent_brief.threat_score}%`, background: '#ff4400' }} /></div>
                            <span>{d.multi_agent_brief.threat_score}%</span>
                          </div>
                          <div className="cmd-brief-bar">
                            <span>Logistics</span>
                            <div className="cmd-bar-track"><div className="cmd-bar-fill" style={{ width: `${d.multi_agent_brief.logistics_risk}%`, background: '#ffaa00' }} /></div>
                            <span>{d.multi_agent_brief.logistics_risk}%</span>
                          </div>
                        </div>
                        {d.multi_agent_brief.advisories?.map((a, j) => (
                          <div key={j} className="cmd-advisory">{a}</div>
                        ))}
                      </div>
                    )}
                    <div className="cmd-decision-time">
                      {d.timestamp ? new Date(d.timestamp * 1000).toLocaleTimeString() : ''}
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Center: Alert feed */}
        <div className="cmd-center-panel">
          <div className="cmd-section-header">
            <div className="cmd-tab-row">
              <button className={`cmd-tab ${tab === 'alerts' ? 'active' : ''}`} onClick={() => setTab('alerts')}>
                ALERTS {alerts.length > 0 && <span className="cmd-tab-count">{alerts.length}</span>}
              </button>
              <button className={`cmd-tab ${tab === 'live' ? 'active' : ''}`} onClick={() => setTab('live')}>
                LIVE DRONES
              </button>
            </div>
            {tab === 'alerts' && (
              <div className="cmd-filter-row">
                <button className={`cmd-filter ${!filterPrecedence ? 'active' : ''}`} onClick={() => setFilterPrecedence(null)}>ALL</button>
                <button className={`cmd-filter ${filterPrecedence === 'FLASH' ? 'active' : ''}`} onClick={() => setFilterPrecedence('FLASH')} style={{ color: PREC_COLORS.FLASH }}>FLASH</button>
                <button className={`cmd-filter ${filterPrecedence === 'IMMEDIATE' ? 'active' : ''}`} onClick={() => setFilterPrecedence('IMMEDIATE')} style={{ color: PREC_COLORS.IMMEDIATE }}>IMMEDIATE</button>
                <button className={`cmd-filter ${filterPrecedence === 'PRIORITY' ? 'active' : ''}`} onClick={() => setFilterPrecedence('PRIORITY')} style={{ color: PREC_COLORS.PRIORITY }}>PRIORITY</button>
              </div>
            )}
          </div>

          {tab === 'alerts' ? (
            <div className="cmd-alert-feed">
              {alerts.length === 0 && (
                <div className="cmd-empty">No alerts — all systems nominal</div>
              )}
              {[...alerts].reverse().map((a, i) => (
                <div
                  key={a.alert_id || i}
                  className={`cmd-alert-card ${a.acknowledged ? 'acked' : ''} ${expandedAlert === i ? 'expanded' : ''}`}
                  style={{ borderLeftColor: PREC_COLORS[a.precedence] || '#556' }}
                  onClick={() => setExpandedAlert(expandedAlert === i ? null : i)}
                >
                  <div className="cmd-alert-top">
                    <span className="cmd-alert-icon">{PREC_ICONS[a.precedence] || '●'}</span>
                    <span className="cmd-alert-prec" style={{ color: PREC_COLORS[a.precedence] }}>{a.precedence}</span>
                    <span className="cmd-alert-title">{a.title}</span>
                    <span className="cmd-alert-risk" style={{
                      color: a.risk_score >= 60 ? '#ff1744' : a.risk_score >= 35 ? '#ffd600' : '#00c853'
                    }}>
                      {a.risk_score}
                    </span>
                    {!a.acknowledged && a.requires_action && (
                      <button
                        className="cmd-ack-btn"
                        onClick={(e) => { e.stopPropagation(); handleAcknowledge(a.alert_id); }}
                      >
                        ACK
                      </button>
                    )}
                    {a.acknowledged && <span className="cmd-acked-tag">✓ ACKNOWLEDGED</span>}
                  </div>
                  {a.ai_recommendation && (
                    <div className="cmd-alert-rec">{a.ai_recommendation}</div>
                  )}
                  {expandedAlert === i && (
                    <div className="cmd-alert-details">
                      {a.detail && <div className="cmd-detail-row">{a.detail}</div>}
                      {a.threat_factors?.length > 0 && (
                        <div className="cmd-detail-row">
                          {a.threat_factors.map((f, j) => (
                            <span key={j} className="cmd-factor-tag">{f}</span>
                          ))}
                        </div>
                      )}
                      <div className="cmd-alert-meta">
                        <span>Source: {a.source}</span>
                        <span>Drone: {a.drone_id}</span>
                        <span>{a.timestamp ? new Date(a.timestamp * 1000).toLocaleTimeString() : ''}</span>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="cmd-live-feed">
              {liveDrones.length === 0 && (
                <div className="cmd-empty">
                  No live drones connected.<br />
                  Use "CONNECT DRONE" or POST to /api/command/ingest to send telemetry.
                </div>
              )}
              {liveDrones.map((d, i) => (
                <div key={d.drone_id || i} className="cmd-live-card">
                  <div className="cmd-live-top">
                    <span className={`cmd-live-dot ${d.status === 'active' ? 'online' : 'offline'}`} />
                    <span className="cmd-live-id">{d.drone_id}</span>
                    <span className="cmd-live-status">{d.status?.toUpperCase()}</span>
                  </div>
                  <div className="cmd-live-data">
                    <span>LAT: {d.lat?.toFixed(4)}</span>
                    <span>LON: {d.lon?.toFixed(4)}</span>
                    <span>ALT: {d.altitude}m</span>
                    <span>SPD: {d.speed} km/h</span>
                    <span>BAT: {d.battery}%</span>
                    <span>HDG: {d.heading}°</span>
                  </div>
                  {d.source && <div className="cmd-live-source">Source: {d.source}</div>}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right: Architecture diagram */}
        <div className="cmd-right-panel">
          <div className="cmd-section-header"><span>SYSTEM ARCHITECTURE</span></div>
          <div className="cmd-architecture">
            <div className="cmd-arch-box drone-box">
              <div className="cmd-arch-title">DRONE FLEET</div>
              <div className="cmd-arch-desc">
                {status?.simulated_drones || 0} simulated + {status?.live_drones || 0} live
              </div>
              <div className="cmd-arch-detail">REST POST / WebSocket → /api/command/ingest</div>
            </div>
            <div className="cmd-arch-arrow">↓ Telemetry</div>
            <div className="cmd-arch-box ai-box">
              <div className="cmd-arch-title">AI DECISION ENGINE</div>
              <div className="cmd-arch-desc">OODA Loop + Multi-Agent + Nova AI</div>
              <div className="cmd-arch-detail">
                Observe → Orient → Decide → Act<br />
                Weather + Threat + Logistics → Coordinator
              </div>
            </div>
            <div className="cmd-arch-arrow">↓ Analysis</div>
            <div className="cmd-arch-box cmd-box">
              <div className="cmd-arch-title">COMMAND CENTER</div>
              <div className="cmd-arch-desc">Alert Classification &amp; Broadcast</div>
              <div className="cmd-arch-detail">
                FLASH → IMMEDIATE → PRIORITY → ROUTINE<br />
                NATO precedence, auto-escalation
              </div>
            </div>
            <div className="cmd-arch-arrow">↓ Alerts + Decisions</div>
            <div className="cmd-arch-box army-box">
              <div className="cmd-arch-title">ARMY COMMAND</div>
              <div className="cmd-arch-desc">Field Commanders &amp; Decision Makers</div>
              <div className="cmd-arch-detail">
                Real-time WebSocket alerts<br />
                Acknowledge / Override / Action
              </div>
            </div>
          </div>

          {/* Integration guide */}
          <div className="cmd-section-header" style={{ marginTop: 16 }}><span>DRONE INTEGRATION</span></div>
          <div className="cmd-integration">
            <div className="cmd-integ-method">
              <div className="cmd-integ-title">REST API</div>
              <code className="cmd-integ-code">
                POST /api/command/ingest<br />
                {`{"drone_id":"UAV-001","lat":33.5,"lon":-112.0,"altitude":300,"battery":85}`}
              </code>
            </div>
            <div className="cmd-integ-method">
              <div className="cmd-integ-title">WebSocket</div>
              <code className="cmd-integ-code">
                WS /api/command/ws/ingest<br />
                Stream JSON frames → auto-analyzed by AI
              </code>
            </div>
            <div className="cmd-integ-method">
              <div className="cmd-integ-title">Alert Feed</div>
              <code className="cmd-integ-code">
                WS /api/command/ws/alerts<br />
                Receive: FLASH / IMMEDIATE / PRIORITY / ROUTINE
              </code>
            </div>
          </div>
        </div>
      </div>

      {/* Drone ingestion modal */}
      {showIngest && (
        <div className="cmd-modal-overlay" onClick={() => setShowIngest(false)}>
          <div className="cmd-modal" onClick={e => e.stopPropagation()}>
            <div className="cmd-modal-title">CONNECT LIVE DRONE</div>
            <div className="cmd-modal-desc">
              Simulate sending telemetry from a field drone into the AI command pipeline.
              In production, real drones POST to <code>/api/command/ingest</code> or stream via WebSocket.
            </div>
            <div className="cmd-form">
              {Object.entries(ingestForm).map(([key, val]) => (
                <label key={key} className="cmd-form-row">
                  <span>{key.replace('_', ' ').toUpperCase()}</span>
                  <input
                    type={typeof val === 'number' ? 'number' : 'text'}
                    value={val}
                    onChange={e => setIngestForm(prev => ({
                      ...prev,
                      [key]: typeof val === 'number' ? parseFloat(e.target.value) || 0 : e.target.value
                    }))}
                  />
                </label>
              ))}
            </div>
            <div className="cmd-modal-actions">
              <button className="cmd-modal-send" onClick={handleIngestSubmit}>
                SEND TELEMETRY
              </button>
              <button className="cmd-modal-cancel" onClick={() => setShowIngest(false)}>
                CANCEL
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
