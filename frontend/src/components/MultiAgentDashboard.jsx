import React, { useEffect, useState } from 'react';
import { fetchMultiAgentStatus, fetchMultiAgentBriefs, fetchMultiAgentAssessments, fetchBusHistory } from '../api';

const AGENT_COLORS = {
  weather: '#60a5fa',
  threat: '#f87171',
  logistics: '#facc15',
  coordinator: '#a78bfa',
};

const REC_COLORS = {
  GO: '#3fb950',
  GO_MITIGATIONS: '#d29922',
  HOLD: '#facc15',
  ABORT: '#f85149',
};

export default function MultiAgentDashboard() {
  const [status, setStatus] = useState(null);
  const [briefs, setBriefs] = useState({});
  const [assessments, setAssessments] = useState({});
  const [busMessages, setBusMessages] = useState([]);
  const [tab, setTab] = useState('briefs');

  useEffect(() => {
    const poll = async () => {
      try {
        const [s, b, a] = await Promise.all([
          fetchMultiAgentStatus(),
          fetchMultiAgentBriefs(),
          fetchMultiAgentAssessments(),
        ]);
        setStatus(s);
        setBriefs(b.briefs || {});
        setAssessments(a.assessments || {});
      } catch {
        setStatus(null);
      }
    };
    poll();
    const interval = setInterval(poll, 5000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (tab === 'bus') {
      fetchBusHistory(null, 80).then(d => setBusMessages(d.messages || [])).catch(() => {});
    }
  }, [tab]);

  const agents = status?.agents || {};

  return (
    <div className="multi-agent-dashboard">
      {/* Agent Status Grid */}
      <div className="ma-agent-grid">
        {Object.entries(agents).map(([name, agent]) => (
          <div key={name} className="ma-agent-card" style={{ borderTopColor: AGENT_COLORS[name] || '#666' }}>
            <div className="ma-agent-header">
              <span className={`ma-agent-dot ${agent.running ? 'online' : 'offline'}`}></span>
              <span className="ma-agent-name">{name.toUpperCase()}</span>
              <span className="ma-agent-cycles">C{agent.cycle_count}</span>
            </div>
            <div className="ma-agent-status">{agent.running ? 'ACTIVE' : 'OFFLINE'}</div>
          </div>
        ))}
        <div className="ma-agent-card ma-bus-card">
          <div className="ma-agent-header">
            <span className="ma-agent-dot online"></span>
            <span className="ma-agent-name">MESSAGE BUS</span>
          </div>
          <div className="ma-agent-status">{status?.bus_messages || 0} messages</div>
        </div>
      </div>

      {/* Tab selector */}
      <div className="ma-tabs">
        <button className={tab === 'briefs' ? 'active' : ''} onClick={() => setTab('briefs')}>Mission Briefs</button>
        <button className={tab === 'assessments' ? 'active' : ''} onClick={() => setTab('assessments')}>Agent Assessments</button>
        <button className={tab === 'bus' ? 'active' : ''} onClick={() => setTab('bus')}>Message Bus</button>
      </div>

      {/* Briefs Tab */}
      {tab === 'briefs' && (
        <div className="ma-briefs">
          {Object.entries(briefs).map(([droneId, brief]) => (
            <div key={droneId} className="ma-brief-card" style={{ borderLeftColor: REC_COLORS[brief.recommendation] || '#666' }}>
              <div className="ma-brief-header">
                <span className="ma-brief-drone">{droneId}</span>
                <span className="ma-brief-rec" style={{ color: REC_COLORS[brief.recommendation] }}>
                  {brief.recommendation}
                </span>
                <span className="ma-brief-score">Risk: {brief.composite_risk}/100</span>
              </div>
              <div className="ma-risk-bars">
                <div className="ma-risk-row">
                  <span className="ma-risk-label">Weather</span>
                  <div className="ma-risk-bar-bg"><div className="ma-risk-bar-fill" style={{ width: `${brief.weather_risk || 0}%`, backgroundColor: AGENT_COLORS.weather }}></div></div>
                  <span className="ma-risk-val">{brief.weather_risk || 0}</span>
                </div>
                <div className="ma-risk-row">
                  <span className="ma-risk-label">Threat</span>
                  <div className="ma-risk-bar-bg"><div className="ma-risk-bar-fill" style={{ width: `${brief.threat_risk || 0}%`, backgroundColor: AGENT_COLORS.threat }}></div></div>
                  <span className="ma-risk-val">{brief.threat_risk || 0}</span>
                </div>
                <div className="ma-risk-row">
                  <span className="ma-risk-label">Logistics</span>
                  <div className="ma-risk-bar-bg"><div className="ma-risk-bar-fill" style={{ width: `${brief.logistics_risk || 0}%`, backgroundColor: AGENT_COLORS.logistics }}></div></div>
                  <span className="ma-risk-val">{brief.logistics_risk || 0}</span>
                </div>
              </div>
              <div className="ma-brief-advisories">
                {brief.weather_advisory && <div className="ma-advisory"><span className="ma-adv-tag" style={{ color: AGENT_COLORS.weather }}>WX</span> {brief.weather_advisory}</div>}
                {brief.threat_advisory && <div className="ma-advisory"><span className="ma-adv-tag" style={{ color: AGENT_COLORS.threat }}>THR</span> {brief.threat_advisory}</div>}
                {brief.logistics_advisory && <div className="ma-advisory"><span className="ma-adv-tag" style={{ color: AGENT_COLORS.logistics }}>LOG</span> {brief.logistics_advisory}</div>}
              </div>
              <div className="ma-brief-footer">
                <span>BAT {brief.battery_pct?.toFixed(0) || '?'}%</span>
                <span>Endurance: {brief.minutes_remaining?.toFixed(0) || '?'} min</span>
                <span>WX: {brief.weather_severity}</span>
                <span>Threat: {brief.threat_level}</span>
              </div>
            </div>
          ))}
          {Object.keys(briefs).length === 0 && <div className="ma-empty">Coordinator agent initializing — waiting for first brief cycle...</div>}
        </div>
      )}

      {/* Assessments Tab */}
      {tab === 'assessments' && (
        <div className="ma-assessments">
          {Object.entries(assessments).map(([domain, data]) => (
            <div key={domain} className="ma-assess-section">
              <h4 className="ma-assess-title" style={{ color: AGENT_COLORS[domain] || '#ccc' }}>{domain.toUpperCase()} AGENT</h4>
              {Object.entries(data || {}).map(([droneId, info]) => (
                <div key={droneId} className="ma-assess-item">
                  <span className="ma-assess-drone">{droneId}</span>
                  <pre className="ma-assess-data">{JSON.stringify(info, null, 2)}</pre>
                </div>
              ))}
              {(!data || Object.keys(data).length === 0) && <div className="ma-empty">No data yet</div>}
            </div>
          ))}
        </div>
      )}

      {/* Bus messages Tab */}
      {tab === 'bus' && (
        <div className="ma-bus-feed">
          {busMessages.length === 0 && <div className="ma-empty">No bus messages yet.</div>}
          {busMessages.slice().reverse().map((msg, i) => (
            <div key={msg.msg_id || i} className="ma-bus-msg" style={{ borderLeftColor: AGENT_COLORS[msg.source] || '#666' }}>
              <div className="ma-bus-header">
                <span className="ma-bus-source" style={{ color: AGENT_COLORS[msg.source] }}>{msg.source?.toUpperCase()}</span>
                <span className="ma-bus-type">{msg.msg_type}</span>
                <span className="ma-bus-pri">P{msg.priority}</span>
                <span className="ma-bus-time">{new Date(msg.timestamp * 1000).toLocaleTimeString()}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
