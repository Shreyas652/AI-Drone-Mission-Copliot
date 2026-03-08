import React from 'react';

export default function Header({ droneCount, view, onViewChange }) {
  const now = new Date();
  const timeStr = now.toISOString().replace('T', ' ').slice(0, 19) + 'Z';

  return (
    <header className="header">
      <div className="header-brand">
        <div className="header-logo"></div>
        <span className="header-title">AI UAV Mission Safety & Risk Intelligence Platform</span>
      </div>
      <div className="header-nav">
        <button
          className={`nav-btn ${view === 'planner' ? 'active' : ''}`}
          onClick={() => onViewChange('planner')}
        >
          Mission Planner
        </button>
        <button
          className={`nav-btn ${view === 'operations' ? 'active' : ''}`}
          onClick={() => onViewChange('operations')}
        >
          Operations
        </button>
        <button
          className={`nav-btn ${view === 'intelligence' ? 'active' : ''}`}
          onClick={() => onViewChange('intelligence')}
        >
          Intelligence Hub
        </button>
        <button
          className={`nav-btn ${view === 'knowledge' ? 'active' : ''}`}
          onClick={() => onViewChange('knowledge')}
        >
          Knowledge Base
        </button>
        <button
          className={`nav-btn ${view === 'agent' ? 'active' : ''}`}
          onClick={() => onViewChange('agent')}
        >
          OODA Agent
        </button>
        <button
          className={`nav-btn ${view === 'multi-agent' ? 'active' : ''}`}
          onClick={() => onViewChange('multi-agent')}
        >
          Multi-Agent
        </button>
        <button
          className={`nav-btn command-btn ${view === 'command' ? 'active' : ''}`}
          onClick={() => onViewChange('command')}
        >
          Command Center
        </button>
        <button
          className={`nav-btn ${view === 'mcp' ? 'active' : ''}`}
          onClick={() => onViewChange('mcp')}
        >
          MCP Tools
        </button>
        <button
          className={`nav-btn demo-btn ${view === 'demo' ? 'active' : ''}`}
          onClick={() => onViewChange('demo')}
        >
          Demo
        </button>
      </div>
      <div className="header-status">
        <span>{timeStr}</span>
        <span>DRONES: {droneCount}</span>
        <span className="status-indicator">
          <span className="status-dot"></span>
          SYSTEM ONLINE
        </span>
      </div>
    </header>
  );
}
