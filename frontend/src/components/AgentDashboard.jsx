import React, { useEffect, useRef, useState } from 'react';
import { fetchAgentStatus, fetchAgentHistory, fetchAgentAlerts, createAgentWebSocket } from '../api';

const SEVERITY_COLORS = {
  info: '#4ade80',
  warning: '#facc15',
  critical: '#f87171',
  emergency: '#ef4444',
};

const ACTION_ICONS = {
  GO: 'GO',
  GO_WITH_MITIGATIONS: 'GO/M',
  HOLD: 'HOLD',
  ABORT: 'ABRT',
  ESCALATE: 'ESC',
  ALERT: 'ALRT',
  RECOMMEND: 'REC',
};

const PHASE_LABELS = {
  OBSERVE: { label: 'OBSERVE', color: '#60a5fa', desc: 'Scanning telemetry' },
  ORIENT: { label: 'ORIENT', color: '#a78bfa', desc: 'Analyzing threats' },
  DECIDE: { label: 'DECIDE', color: '#facc15', desc: 'Computing decision' },
  ACT: { label: 'ACT', color: '#f87171', desc: 'Executing action' },
  IDLE: { label: 'IDLE', color: '#6b7280', desc: 'Standby' },
};

export default function AgentDashboard() {
  const [status, setStatus] = useState(null);
  const [history, setHistory] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [liveActions, setLiveActions] = useState([]);
  const [tab, setTab] = useState('live'); // live | history | alerts
  const wsRef = useRef(null);

  // Poll agent status
  useEffect(() => {
    const poll = async () => {
      try {
        const s = await fetchAgentStatus();
        setStatus(s);
      } catch {
        setStatus({ running: false, phase: 'IDLE', cycle_count: 0, drones_monitored: 0, total_actions: 0, latest_decisions: {} });
      }
    };
    poll();
    const interval = setInterval(poll, 3000);
    return () => clearInterval(interval);
  }, []);

  // WebSocket for real-time agent decisions
  useEffect(() => {
    try {
      wsRef.current = createAgentWebSocket((msg) => {
        if (msg.type === 'agent_decision' || msg.type === 'agent_escalation') {
          setLiveActions(prev => [msg.action || msg, ...prev].slice(0, 100));
        }
        if (msg.type === 'agent_status') {
          setStatus(prev => ({ ...prev, ...msg.status }));
        }
        if (msg.type === 'cycle_complete') {
          setStatus(prev => prev ? { ...prev, cycle_count: msg.cycle } : prev);
        }
      });
    } catch { /* backend may not be running */ }
    return () => wsRef.current?.close();
  }, []);

  // Load history/alerts when switching tabs
  useEffect(() => {
    if (tab === 'history') {
      fetchAgentHistory(100).then(d => setHistory(d.actions || [])).catch(() => {});
    } else if (tab === 'alerts') {
      fetchAgentAlerts('warning').then(d => setAlerts(d.alerts || [])).catch(() => {});
    }
  }, [tab]);

  const phase = status?.phase || 'IDLE';
  const phaseInfo = PHASE_LABELS[phase] || PHASE_LABELS.IDLE;
  const decisions = status?.latest_decisions || {};

  return (
    <div className="agent-dashboard">
      {/* ── Status Bar ── */}
      <div className="agent-status-bar">
        <div className="agent-status-indicator">
          <span className={`agent-pulse ${status?.running ? 'active' : 'inactive'}`}></span>
          <span className="agent-label">OODA AGENT</span>
          <span className={`agent-running ${status?.running ? 'online' : 'offline'}`}>{status?.running ? 'AUTONOMOUS' : 'OFFLINE'}</span>
        </div>
        <div className="agent-phase-display">
          <span className="phase-label" style={{ color: phaseInfo.color }}>{phaseInfo.label}</span>
          <span className="phase-desc">{phaseInfo.desc}</span>
        </div>
        <div className="agent-stats">
          <div className="stat-item">
            <span className="stat-value">{status?.cycle_count || 0}</span>
            <span className="stat-label">Cycles</span>
          </div>
          <div className="stat-item">
            <span className="stat-value">{status?.drones_monitored || 0}</span>
            <span className="stat-label">Drones</span>
          </div>
          <div className="stat-item">
            <span className="stat-value">{status?.total_actions || 0}</span>
            <span className="stat-label">Actions</span>
          </div>
        </div>
      </div>

      {/* ── OODA Loop Visualization ── */}
      <div className="ooda-loop-viz">
        {['OBSERVE', 'ORIENT', 'DECIDE', 'ACT'].map(p => {
          const info = PHASE_LABELS[p];
          const isActive = phase === p;
          return (
            <div key={p} className={`ooda-phase ${isActive ? 'active' : ''}`} style={{ borderColor: isActive ? info.color : '#333' }}>
              <span className="ooda-phase-name" style={{ color: info.color }}>{info.label}</span>
              <span className="ooda-phase-desc">{info.desc}</span>
            </div>
          );
        })}
      </div>

      {/* ── Drone Decision Cards ── */}
      <div className="agent-drone-decisions">
        <h3>Live Drone Decisions</h3>
        <div className="decision-cards">
          {Object.entries(decisions).map(([droneId, dec]) => (
            <div key={droneId} className="decision-card" style={{ borderLeftColor: SEVERITY_COLORS[dec.severity] || '#666' }}>
              <div className="dc-header">
                <span className="dc-drone">{droneId}</span>
                <span className="dc-action" style={{ color: SEVERITY_COLORS[dec.severity] }}>
                  {ACTION_ICONS[dec.action_type] || '--'} {dec.action_type}
                </span>
              </div>
              <div className="dc-risk">
                <div className="risk-bar-bg">
                  <div className="risk-bar-fill" style={{ width: `${dec.risk_score || 0}%`, backgroundColor: (dec.risk_score || 0) > 60 ? '#ef4444' : (dec.risk_score || 0) > 35 ? '#facc15' : '#4ade80' }}></div>
                </div>
                <span className="risk-value">{dec.risk_score || 0}</span>
              </div>
              <div className="dc-factors">
                {(dec.threat_factors || []).slice(0, 3).map((f, i) => (
                  <span key={i} className="threat-tag">{f}</span>
                ))}
              </div>
              <div className="dc-meta">
                <span>BAT {dec.battery?.toFixed(0) || '?'}%</span>
                <span>COMM {dec.comm_status || '?'}</span>
                <span>RDR {dec.closest_radar_km?.toFixed(1) || '?'} km</span>
              </div>
            </div>
          ))}
          {Object.keys(decisions).length === 0 && (
            <div className="no-decisions">Agent initializing — waiting for first OODA cycle...</div>
          )}
        </div>
      </div>

      {/* ── Tab selector ── */}
      <div className="agent-tabs">
        <button className={tab === 'live' ? 'active' : ''} onClick={() => setTab('live')}>Live Feed</button>
        <button className={tab === 'history' ? 'active' : ''} onClick={() => setTab('history')}>Action History</button>
        <button className={tab === 'alerts' ? 'active' : ''} onClick={() => setTab('alerts')}>Alerts</button>
      </div>

      {/* ── Tab content ── */}
      <div className="agent-feed">
        {tab === 'live' && (
          <div className="action-list">
            {liveActions.length === 0 && <div className="no-actions">Waiting for agent decisions...</div>}
            {liveActions.map((a, i) => (
              <ActionRow key={a.action_id || i} action={a} />
            ))}
          </div>
        )}
        {tab === 'history' && (
          <div className="action-list">
            {history.length === 0 && <div className="no-actions">No action history yet.</div>}
            {history.slice().reverse().map((a, i) => (
              <ActionRow key={a.action_id || i} action={a} />
            ))}
          </div>
        )}
        {tab === 'alerts' && (
          <div className="action-list">
            {alerts.length === 0 && <div className="no-actions">No alerts.</div>}
            {alerts.slice().reverse().map((a, i) => (
              <ActionRow key={a.action_id || i} action={a} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function ActionRow({ action }) {
  const [expanded, setExpanded] = useState(false);
  const sevColor = SEVERITY_COLORS[action.severity] || '#666';
  const ts = action.timestamp ? new Date(action.timestamp * 1000).toLocaleTimeString() : '';

  return (
    <div className="action-row" style={{ borderLeftColor: sevColor }} onClick={() => setExpanded(e => !e)}>
      <div className="ar-header">
        <span className="ar-icon">{ACTION_ICONS[action.action_type] || '--'}</span>
        <span className="ar-title">{action.title || action.action_type}</span>
        <span className="ar-drone">{action.drone_id}</span>
        <span className="ar-risk" style={{ color: sevColor }}>RISK {action.risk_score}</span>
        <span className="ar-time">{ts}</span>
        <span className="ar-cycle">C{action.cycle}</span>
      </div>
      {expanded && (
        <div className="ar-detail">
          {action.detail && <div className="ar-factors"><strong>Factors:</strong> {action.detail}</div>}
          {action.reasoning && <div className="ar-reasoning"><strong>Reasoning:</strong> {action.reasoning}</div>}
        </div>
      )}
    </div>
  );
}
