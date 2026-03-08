import React, { useState, useEffect, useRef, useCallback } from 'react';
import { fetchDroneStatus, quickRiskAssessment, fetchAgentStatus, fetchMultiAgentBriefs, fetchMCPTools, callMCPTool } from '../api';

const DEMO_STEPS = [
  {
    id: 'welcome',
    title: 'AI UAV Mission Safety Platform',
    subtitle: 'Guided Demonstration',
    content: 'Welcome to the AI-powered UAV Mission Safety & Risk Intelligence Platform. This guided walkthrough demonstrates how Amazon Nova AI, MCP integration, multi-agent coordination, and autonomous OODA decision-making come together to protect drone operations in contested environments.',
    action: null,
    duration: 6000,
  },
  {
    id: 'drones',
    title: 'Live Drone Telemetry',
    subtitle: 'Step 1 of 8',
    content: 'The platform monitors multiple UAVs in real-time. Each drone reports position, altitude, speed, battery level, heading, and anomaly alerts every 2 seconds via WebSocket. The dashboard processes this telemtry through our feature engineering pipeline.',
    action: 'fetch_drones',
    duration: 5000,
  },
  {
    id: 'risk',
    title: 'AI Risk Assessment',
    subtitle: 'Step 2 of 8',
    content: 'Every drone position is evaluated against weather conditions, terrain data, radar threats, battery status, and communication quality. The risk engine produces a composite score (0-100) with individual factor breakdowns. Amazon Nova AI provides deep analysis for critical decisions.',
    action: 'run_risk',
    duration: 6000,
  },
  {
    id: 'ooda',
    title: 'OODA Loop Agent',
    subtitle: 'Step 3 of 8',
    content: 'The autonomous OODA Agent runs the military Observe-Orient-Decide-Act cycle every 5 seconds. It observes telemetry, orients by correlating threats, decides on GO/HOLD/ABORT actions, and acts by issuing autonomous commands. All decisions are logged to an immutable audit trail.',
    action: 'fetch_agent',
    duration: 6000,
  },
  {
    id: 'multi_agent',
    title: 'Multi-Agent Coordination',
    subtitle: 'Step 4 of 8',
    content: 'Four specialized agents — Weather, Threat Intel, Logistics, and Coordinator — collaborate through a shared message bus. Each agent owns a domain, publishes findings, and the Coordinator fuses all inputs into unified mission briefs with weighted composite scoring.',
    action: 'fetch_multi_agent',
    duration: 6000,
  },
  {
    id: 'mcp',
    title: 'MCP Tool Integration',
    subtitle: 'Step 5 of 8',
    content: 'The platform exposes 10 tools via the Model Context Protocol (MCP). Any MCP-compatible AI client can discover and invoke drone operations, risk analysis, weather queries, RAG knowledge base, and agent status — turning the entire platform into an AI-native service.',
    action: 'fetch_mcp',
    duration: 6000,
  },
  {
    id: 'mcp_demo',
    title: 'MCP Tool Execution',
    subtitle: 'Step 6 of 8',
    content: 'Executing an MCP tool call: get_drone_status — this is exactly how an external AI system (Claude, GPT, or any MCP client) would query our platform programmatically.',
    action: 'call_mcp_tool',
    duration: 6000,
  },
  {
    id: 'rag',
    title: 'RAG Knowledge Base',
    subtitle: 'Step 7 of 8',
    content: 'The platform includes a Retrieval-Augmented Generation system with military doctrine documents vectorized via FAISS and TF-IDF hybrid search. Queries are grounded in actual doctrine — UAV operations, SIGINT procedures, threat assessment frameworks, and rules of engagement.',
    action: null,
    duration: 5000,
  },
  {
    id: 'summary',
    title: 'Platform Summary',
    subtitle: 'Step 8 of 8',
    content: 'This platform combines: Real-time telemetry (WebSocket) | Amazon Nova AI (Bedrock) | OODA Autonomous Agent | Multi-Agent Coordination (4 agents) | MCP Protocol (10 tools) | RAG Knowledge Base (FAISS) | PDF Mission Reports | Weather Intelligence (Open-Meteo + RainViewer) — all in a production-grade FastAPI + React architecture.',
    action: null,
    duration: 7000,
  },
];

export default function GuidedDemo() {
  const [running, setRunning] = useState(false);
  const [currentStep, setCurrentStep] = useState(0);
  const [stepData, setStepData] = useState(null);
  const [progress, setProgress] = useState(0);
  const timerRef = useRef(null);
  const progressRef = useRef(null);

  const executeStepAction = useCallback(async (action) => {
    try {
      if (action === 'fetch_drones') {
        const data = await fetchDroneStatus();
        setStepData({ type: 'drones', data: data.drones || [] });
      } else if (action === 'run_risk') {
        const drones = await fetchDroneStatus();
        const d = (drones.drones || [])[0];
        if (d) {
          const risk = await quickRiskAssessment({
            lat: d.lat, lon: d.lon, altitude: d.altitude,
            speed: d.speed, battery: d.battery, drone_id: d.drone_id,
          });
          setStepData({ type: 'risk', data: risk });
        }
      } else if (action === 'fetch_agent') {
        const data = await fetchAgentStatus();
        setStepData({ type: 'agent', data });
      } else if (action === 'fetch_multi_agent') {
        const data = await fetchMultiAgentBriefs();
        setStepData({ type: 'briefs', data: data.briefs || {} });
      } else if (action === 'fetch_mcp') {
        const data = await fetchMCPTools();
        setStepData({ type: 'tools', data: data.tools || [] });
      } else if (action === 'call_mcp_tool') {
        const data = await callMCPTool('get_drone_status', {});
        setStepData({ type: 'mcp_result', data });
      }
    } catch {
      setStepData({ type: 'error', data: 'Backend unavailable — using simulated data' });
    }
  }, []);

  const startDemo = useCallback(() => {
    setRunning(true);
    setCurrentStep(0);
    setStepData(null);
    setProgress(0);
  }, []);

  const stopDemo = useCallback(() => {
    setRunning(false);
    clearTimeout(timerRef.current);
    clearInterval(progressRef.current);
  }, []);

  useEffect(() => {
    if (!running) return;
    const step = DEMO_STEPS[currentStep];
    if (!step) {
      setRunning(false);
      return;
    }

    setStepData(null);
    setProgress(0);

    if (step.action) {
      executeStepAction(step.action);
    }

    // Progress bar animation
    const startTime = Date.now();
    progressRef.current = setInterval(() => {
      const elapsed = Date.now() - startTime;
      setProgress(Math.min(100, (elapsed / step.duration) * 100));
    }, 50);

    timerRef.current = setTimeout(() => {
      clearInterval(progressRef.current);
      if (currentStep < DEMO_STEPS.length - 1) {
        setCurrentStep(prev => prev + 1);
      } else {
        setRunning(false);
      }
    }, step.duration);

    return () => {
      clearTimeout(timerRef.current);
      clearInterval(progressRef.current);
    };
  }, [running, currentStep, executeStepAction]);

  const step = DEMO_STEPS[currentStep] || DEMO_STEPS[0];

  return (
    <div className="guided-demo">
      {!running ? (
        <div className="demo-start-screen">
          <div className="demo-start-icon">DEMO</div>
          <h2>Guided Platform Demonstration</h2>
          <p>Walk through all platform capabilities in an automated 8-step sequence. This demo will query live data from the backend, invoke MCP tools, check agent status, and demonstrate all AI features.</p>
          <button className="demo-start-btn" onClick={startDemo}>Start Demo</button>
          <div className="demo-step-preview">
            {DEMO_STEPS.map((s, i) => (
              <div key={s.id} className="demo-preview-step">
                <span className="demo-preview-num">{i + 1}</span>
                <span className="demo-preview-title">{s.title}</span>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="demo-active">
          {/* Progress bar */}
          <div className="demo-progress-bar">
            <div className="demo-progress-fill" style={{ width: `${((currentStep) / DEMO_STEPS.length) * 100 + (progress / DEMO_STEPS.length)}%` }}></div>
          </div>

          {/* Step indicator */}
          <div className="demo-step-indicator">
            {DEMO_STEPS.map((s, i) => (
              <div key={s.id} className={`demo-step-dot ${i === currentStep ? 'active' : i < currentStep ? 'done' : ''}`}>
                {i + 1}
              </div>
            ))}
          </div>

          {/* Main content */}
          <div className="demo-main">
            <div className="demo-header">
              <span className="demo-subtitle">{step.subtitle}</span>
              <h2 className="demo-title">{step.title}</h2>
            </div>
            <p className="demo-content">{step.content}</p>

            {/* Live data display */}
            {stepData && (
              <div className="demo-data-panel">
                {stepData.type === 'drones' && (
                  <div className="demo-data-grid">
                    {stepData.data.map(d => (
                      <div key={d.drone_id} className="demo-data-card">
                        <div className="demo-data-title">{d.drone_id}</div>
                        <div className="demo-data-row">Pos: {d.lat?.toFixed(4)}, {d.lon?.toFixed(4)}</div>
                        <div className="demo-data-row">Alt: {d.altitude?.toFixed(0)}m | Spd: {d.speed?.toFixed(0)} km/h</div>
                        <div className="demo-data-row">Battery: {d.battery?.toFixed(0)}% | Hdg: {d.heading?.toFixed(0)}deg</div>
                      </div>
                    ))}
                  </div>
                )}
                {stepData.type === 'risk' && (
                  <div className="demo-data-card demo-data-wide">
                    <div className="demo-data-title">Risk Assessment</div>
                    <div className="demo-data-row">Score: {stepData.data.risk?.composite_risk || stepData.data.risk?.risk_score || '?'}/100</div>
                    <div className="demo-data-row">Level: {stepData.data.risk?.risk_level || '?'}</div>
                    <div className="demo-data-row">Decision: {stepData.data.risk?.recommendation || stepData.data.risk?.decision || '?'}</div>
                  </div>
                )}
                {stepData.type === 'agent' && (
                  <div className="demo-data-card demo-data-wide">
                    <div className="demo-data-title">OODA Agent</div>
                    <div className="demo-data-row">Phase: {stepData.data.phase} | Cycles: {stepData.data.cycle_count}</div>
                    <div className="demo-data-row">Running: {stepData.data.running ? 'YES' : 'NO'} | Drones: {stepData.data.drones_monitored}</div>
                  </div>
                )}
                {stepData.type === 'briefs' && (
                  <div className="demo-data-grid">
                    {Object.entries(stepData.data).map(([id, b]) => (
                      <div key={id} className="demo-data-card">
                        <div className="demo-data-title">{id}</div>
                        <div className="demo-data-row" style={{ color: b.recommendation === 'ABORT' ? '#f85149' : b.recommendation === 'HOLD' ? '#facc15' : '#3fb950' }}>
                          {b.recommendation} — Risk {b.composite_risk}/100
                        </div>
                      </div>
                    ))}
                  </div>
                )}
                {stepData.type === 'tools' && (
                  <div className="demo-data-grid">
                    {stepData.data.slice(0, 5).map(t => (
                      <div key={t.name} className="demo-data-card">
                        <div className="demo-data-title">{t.name}</div>
                        <div className="demo-data-row">{t.description?.slice(0, 60)}...</div>
                      </div>
                    ))}
                    <div className="demo-data-card"><div className="demo-data-title">+{Math.max(0, stepData.data.length - 5)} more tools</div></div>
                  </div>
                )}
                {stepData.type === 'mcp_result' && (
                  <div className="demo-data-card demo-data-wide">
                    <div className="demo-data-title">MCP Tool Result: get_drone_status</div>
                    <pre className="demo-data-pre">{stepData.data.result?.slice(0, 300)}</pre>
                  </div>
                )}
                {stepData.type === 'error' && (
                  <div className="demo-data-card demo-data-wide">
                    <div className="demo-data-row">{stepData.data}</div>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="demo-controls">
            <button className="demo-stop-btn" onClick={stopDemo}>Stop Demo</button>
            {currentStep < DEMO_STEPS.length - 1 && (
              <button className="demo-skip-btn" onClick={() => { clearTimeout(timerRef.current); clearInterval(progressRef.current); setCurrentStep(prev => prev + 1); }}>
                Next Step
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
