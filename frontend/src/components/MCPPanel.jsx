import React, { useEffect, useState } from 'react';
import { fetchMCPInfo, fetchMCPTools, callMCPTool } from '../api';

const TOOL_ICONS = {
  get_drone_status: 'STATUS',
  assess_mission_risk: 'RISK',
  create_mission: 'MISSION',
  get_weather: 'WX',
  get_wind_grid: 'WIND',
  query_knowledge_base: 'RAG',
  get_agent_status: 'AGENT',
  get_agent_decisions: 'DECIDE',
  simulate_scenarios: 'SIM',
  recommend_route: 'ROUTE',
};

export default function MCPPanel() {
  const [info, setInfo] = useState(null);
  const [tools, setTools] = useState([]);
  const [selectedTool, setSelectedTool] = useState(null);
  const [args, setArgs] = useState({});
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchMCPInfo().then(setInfo).catch(() => setInfo({ server: { name: 'offline' }, tool_count: 0 }));
    fetchMCPTools().then(d => setTools(d.tools || [])).catch(() => setTools([]));
  }, []);

  const handleToolSelect = (tool) => {
    setSelectedTool(tool);
    setResult(null);
    setError(null);
    // Pre-fill default values
    const defaults = {};
    const props = tool.inputSchema?.properties || {};
    for (const [key, schema] of Object.entries(props)) {
      if (schema.default !== undefined) defaults[key] = schema.default;
    }
    setArgs(defaults);
  };

  const handleExecute = async () => {
    if (!selectedTool) return;
    setLoading(true);
    setError(null);
    try {
      const res = await callMCPTool(selectedTool.name, args);
      setResult(res);
    } catch (e) {
      setError(e.message);
    }
    setLoading(false);
  };

  const handleArgChange = (key, value, type) => {
    let parsed = value;
    if (type === 'number' || type === 'integer') parsed = value === '' ? '' : Number(value);
    setArgs(prev => ({ ...prev, [key]: parsed }));
  };

  return (
    <div className="mcp-panel">
      {/* Server Info Bar */}
      <div className="mcp-server-bar">
        <div className="mcp-server-info">
          <span className={`mcp-status-dot ${info?.tool_count > 0 ? 'online' : 'offline'}`}></span>
          <span className="mcp-server-name">MCP Server: {info?.server?.name || 'connecting...'}</span>
          <span className="mcp-protocol">Protocol v{info?.protocol_version || '—'}</span>
        </div>
        <div className="mcp-tool-count">{info?.tool_count || 0} Tools Available</div>
      </div>

      <div className="mcp-content">
        {/* Tool Registry */}
        <div className="mcp-tools-list">
          <h3 className="mcp-section-title">Tool Registry</h3>
          {tools.map(tool => (
            <div
              key={tool.name}
              className={`mcp-tool-card ${selectedTool?.name === tool.name ? 'selected' : ''}`}
              onClick={() => handleToolSelect(tool)}
            >
              <div className="mcp-tool-header">
                <span className="mcp-tool-icon">{TOOL_ICONS[tool.name] || 'TOOL'}</span>
                <span className="mcp-tool-name">{tool.name}</span>
              </div>
              <div className="mcp-tool-desc">{tool.description?.slice(0, 80)}...</div>
            </div>
          ))}
        </div>

        {/* Tool Execution Panel */}
        <div className="mcp-exec-panel">
          {selectedTool ? (
            <>
              <h3 className="mcp-section-title">{selectedTool.name}</h3>
              <p className="mcp-tool-full-desc">{selectedTool.description}</p>

              {/* Input Schema */}
              <div className="mcp-args-form">
                {Object.entries(selectedTool.inputSchema?.properties || {}).map(([key, schema]) => {
                  const isRequired = (selectedTool.inputSchema?.required || []).includes(key);
                  return (
                    <div key={key} className="mcp-arg-field">
                      <label className="mcp-arg-label">
                        {key} {isRequired && <span className="mcp-required">*</span>}
                        <span className="mcp-arg-type">{schema.type}</span>
                      </label>
                      {schema.enum ? (
                        <select
                          className="mcp-arg-input"
                          value={args[key] ?? ''}
                          onChange={e => handleArgChange(key, e.target.value, schema.type)}
                        >
                          <option value="">-- select --</option>
                          {schema.enum.map(v => <option key={v} value={v}>{v}</option>)}
                        </select>
                      ) : (
                        <input
                          className="mcp-arg-input"
                          type={schema.type === 'number' || schema.type === 'integer' ? 'number' : 'text'}
                          placeholder={schema.description || key}
                          value={args[key] ?? ''}
                          onChange={e => handleArgChange(key, e.target.value, schema.type)}
                          step={schema.type === 'number' ? 'any' : undefined}
                        />
                      )}
                    </div>
                  );
                })}
              </div>

              <button className="mcp-execute-btn" onClick={handleExecute} disabled={loading}>
                {loading ? 'Executing...' : 'Execute Tool'}
              </button>

              {/* Result */}
              {error && <div className="mcp-error">Error: {error}</div>}
              {result && (
                <div className="mcp-result">
                  <h4>Result {result.isError ? '(ERROR)' : ''}</h4>
                  <pre className="mcp-result-text">{result.result}</pre>
                </div>
              )}
            </>
          ) : (
            <div className="mcp-placeholder">
              <div className="mcp-placeholder-icon">MCP</div>
              <h3>Model Context Protocol</h3>
              <p>Select a tool from the registry to inspect its schema and execute it. Each tool connects to a platform capability — drones, risk analysis, weather, RAG knowledge base, or the autonomous OODA agent.</p>
              <div className="mcp-transport-info">
                <div className="mcp-transport-item">
                  <span className="mcp-transport-label">STDIO</span>
                  <span>python backend/mcp_server.py</span>
                </div>
                <div className="mcp-transport-item">
                  <span className="mcp-transport-label">REST</span>
                  <span>/api/mcp/call</span>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
