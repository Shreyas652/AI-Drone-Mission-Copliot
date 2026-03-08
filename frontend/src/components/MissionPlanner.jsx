import React, { useState } from 'react';
import {
  createMission,
  analyzeMission,
  recommendRoute,
  simulateScenarios,
  aiRiskAssessment,
  ragQuery,
} from '../api';

const DEMO_SCENARIOS = [
  {
    id: 'contested-recon',
    name: 'Contested ISR Mission',
    description: 'Reconnaissance drone flying through SA-8 Gecko engagement envelope with degrading comms. Tests compound threat detection (radar + EW jamming).',
    category: 'HIGH RISK',
    inputs: {
      name: 'CONTESTED-ISR-ALPHA',
      drone_id: 'UAV-RECON-01',
      origin: { lat: 33.45, lon: -112.07 },
      destination: { lat: 33.55, lon: -111.95 },
      altitude: 350,
      priority: 'high',
      riskParams: { lat: 33.50, lon: -112.01, altitude: 350, speed: 65, battery: 38, drone_id: 'UAV-RECON-01' },
      ragQuestion: 'What are the SA-8 Gecko engagement envelope parameters and recommended countermeasures for UAV operations?',
    },
  },
  {
    id: 'low-battery-rtb',
    name: 'Low Battery Return-to-Base',
    description: 'Drone at 22% battery, 18km from base, mountainous terrain with high winds. Tests ABORT threshold logic and egress route planning.',
    category: 'EMERGENCY',
    inputs: {
      name: 'EMERGENCY-RTB-BRAVO',
      drone_id: 'UAV-STRIKE-02',
      origin: { lat: 33.52, lon: -111.98 },
      destination: { lat: 33.44, lon: -112.06 },
      altitude: 200,
      priority: 'critical',
      riskParams: { lat: 33.52, lon: -111.98, altitude: 200, speed: 40, battery: 22, drone_id: 'UAV-STRIKE-02' },
      ragQuestion: 'What are emergency return-to-base procedures for UAVs with critical battery in mountainous terrain?',
    },
  },
  {
    id: 'terrain-masking',
    name: 'Terrain Masking Penetration',
    description: 'Low-altitude ingress using terrain features to avoid radar detection. Tests route planning with terrain masking and altitude management.',
    category: 'TACTICAL',
    inputs: {
      name: 'SHADOW-PENETRATION-CHARLIE',
      drone_id: 'UAV-SHADOW-03',
      origin: { lat: 33.40, lon: -112.10 },
      destination: { lat: 33.56, lon: -111.92 },
      altitude: 120,
      priority: 'high',
      riskParams: { lat: 33.48, lon: -112.01, altitude: 120, speed: 75, battery: 71, drone_id: 'UAV-SHADOW-03' },
      ragQuestion: 'How should UAVs use terrain masking for low-altitude penetration to avoid SAM radar detection?',
    },
  },
  {
    id: 'multi-threat',
    name: 'Multi-Threat Environment',
    description: 'Mission through area with overlapping SAM, EW jammer, and radar coverage. Tests the OODA agent escalation and compound threat scoring.',
    category: 'HIGH RISK',
    inputs: {
      name: 'MULTI-THREAT-DELTA',
      drone_id: 'UAV-ISR-04',
      origin: { lat: 33.42, lon: -112.05 },
      destination: { lat: 33.58, lon: -111.90 },
      altitude: 280,
      priority: 'critical',
      riskParams: { lat: 33.50, lon: -111.97, altitude: 280, speed: 55, battery: 56, drone_id: 'UAV-ISR-04' },
      ragQuestion: 'What is the recommended approach for UAV operations in a multi-layered air defense environment with overlapping SAM and EW coverage?',
    },
  },
  {
    id: 'safe-patrol',
    name: 'Permissive Environment Patrol',
    description: 'Routine patrol in clear weather with no threats. Baseline scenario showing GO recommendation. Compare against high-risk scenarios.',
    category: 'LOW RISK',
    inputs: {
      name: 'ROUTINE-PATROL-ECHO',
      drone_id: 'UAV-PATROL-05',
      origin: { lat: 33.46, lon: -112.03 },
      destination: { lat: 33.50, lon: -112.00 },
      altitude: 400,
      priority: 'low',
      riskParams: { lat: 33.48, lon: -112.01, altitude: 400, speed: 45, battery: 92, drone_id: 'UAV-PATROL-05' },
      ragQuestion: 'What are standard operating procedures for routine UAV patrol missions in permissive airspace?',
    },
  },
];

function CategoryBadge({ category }) {
  const cls = category === 'EMERGENCY' ? 'mp-badge-emergency'
    : category === 'HIGH RISK' ? 'mp-badge-high'
    : category === 'TACTICAL' ? 'mp-badge-tactical'
    : 'mp-badge-low';
  return <span className={`mp-badge ${cls}`}>{category}</span>;
}

export default function MissionPlanner() {
  const [activeTab, setActiveTab] = useState('scenarios');
  const [selectedScenario, setSelectedScenario] = useState(null);
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState({});
  const [customMission, setCustomMission] = useState({
    name: '',
    drone_id: '',
    origin_lat: '',
    origin_lon: '',
    dest_lat: '',
    dest_lon: '',
    altitude: '',
    speed: '',
    battery: '',
    priority: 'medium',
  });

  const setLoadingKey = (key, val) => setLoading(prev => ({ ...prev, [key]: val }));

  async function runFullAnalysis(inputs) {
    setResults(null);
    const output = {};

    // 1. Create Mission
    setLoadingKey('mission', true);
    try {
      const missionResult = await createMission({
        name: inputs.name,
        drone_id: inputs.drone_id,
        origin: inputs.origin,
        destination: inputs.destination,
        altitude: inputs.altitude,
        priority: inputs.priority,
      });
      output.mission = missionResult;

      // 2. Analyze Mission Risk
      if (missionResult.mission?.mission_id) {
        const analysis = await analyzeMission(missionResult.mission.mission_id);
        output.missionAnalysis = analysis;
      }
    } catch (e) {
      output.missionError = e.message;
    }
    setLoadingKey('mission', false);

    // 3. AI Risk Assessment
    setLoadingKey('risk', true);
    try {
      const risk = await aiRiskAssessment(inputs.riskParams);
      output.riskAssessment = risk;
    } catch (e) {
      output.riskError = e.message;
    }
    setLoadingKey('risk', false);

    // 4. Route Recommendation
    setLoadingKey('route', true);
    try {
      const route = await recommendRoute({
        origin: inputs.origin,
        destination: inputs.destination,
        altitude: inputs.altitude,
      });
      output.routeRecommendation = route;
    } catch (e) {
      output.routeError = e.message;
    }
    setLoadingKey('route', false);

    // 5. Scenario Simulation
    setLoadingKey('scenarios', true);
    try {
      const scenarios = await simulateScenarios({
        context: {
          name: inputs.name,
          drone_id: inputs.drone_id,
          origin: inputs.origin,
          destination: inputs.destination,
          altitude: inputs.altitude,
          battery: inputs.riskParams?.battery,
          speed: inputs.riskParams?.speed,
          priority: inputs.priority,
        },
        num_scenarios: 3,
      });
      output.scenarioSimulation = scenarios;
    } catch (e) {
      output.scenarioError = e.message;
    }
    setLoadingKey('scenarios', false);

    // 6. Doctrine Query (RAG)
    setLoadingKey('rag', true);
    try {
      const rag = await ragQuery(inputs.ragQuestion, true, 5);
      output.doctrineAnswer = rag;
    } catch (e) {
      output.ragError = e.message;
    }
    setLoadingKey('rag', false);

    setResults(output);
  }

  async function runCustomMission() {
    const m = customMission;
    if (!m.name || !m.origin_lat || !m.origin_lon || !m.dest_lat || !m.dest_lon) {
      alert('Please fill in all required fields: Name, Origin, and Destination.');
      return;
    }
    const inputs = {
      name: m.name,
      drone_id: m.drone_id || `UAV-CUSTOM-${Date.now().toString(36).toUpperCase()}`,
      origin: { lat: parseFloat(m.origin_lat), lon: parseFloat(m.origin_lon) },
      destination: { lat: parseFloat(m.dest_lat), lon: parseFloat(m.dest_lon) },
      altitude: parseFloat(m.altitude) || 300,
      priority: m.priority,
      riskParams: {
        lat: parseFloat(m.origin_lat),
        lon: parseFloat(m.origin_lon),
        altitude: parseFloat(m.altitude) || 300,
        speed: parseFloat(m.speed) || 50,
        battery: parseFloat(m.battery) || 80,
        drone_id: m.drone_id || 'UAV-CUSTOM',
      },
      ragQuestion: `What mission risk factors should be considered for a UAV mission at ${m.altitude || 300}m altitude with ${m.battery || 80}% battery?`,
    };
    await runFullAnalysis(inputs);
  }

  const DEFAULT_INPUTS = DEMO_SCENARIOS[0].inputs;

  async function runQuickRiskAssessment() {
    setResults(null);
    setLoadingKey('risk', true);
    try {
      const risk = await aiRiskAssessment(DEFAULT_INPUTS.riskParams);
      setResults({ riskAssessment: risk });
    } catch (e) {
      setResults({ riskError: e.message });
    }
    setLoadingKey('risk', false);
  }

  async function runQuickRoute() {
    setResults(null);
    setLoadingKey('route', true);
    try {
      const route = await recommendRoute({
        origin: DEFAULT_INPUTS.origin,
        destination: DEFAULT_INPUTS.destination,
        altitude: DEFAULT_INPUTS.altitude,
      });
      setResults({ routeRecommendation: route });
    } catch (e) {
      setResults({ routeError: e.message });
    }
    setLoadingKey('route', false);
  }

  async function runQuickScenarios() {
    setResults(null);
    setLoadingKey('scenarios', true);
    try {
      const scenarios = await simulateScenarios({
        context: {
          name: DEFAULT_INPUTS.name,
          drone_id: DEFAULT_INPUTS.drone_id,
          origin: DEFAULT_INPUTS.origin,
          destination: DEFAULT_INPUTS.destination,
          altitude: DEFAULT_INPUTS.altitude,
          battery: DEFAULT_INPUTS.riskParams?.battery,
          speed: DEFAULT_INPUTS.riskParams?.speed,
          priority: DEFAULT_INPUTS.priority,
        },
        num_scenarios: 3,
      });
      setResults({ scenarioSimulation: scenarios });
    } catch (e) {
      setResults({ scenarioError: e.message });
    }
    setLoadingKey('scenarios', false);
  }

  async function runQuickDoctrine() {
    setResults(null);
    setLoadingKey('rag', true);
    try {
      const rag = await ragQuery(DEFAULT_INPUTS.ragQuestion, true, 5);
      setResults({ doctrineAnswer: rag });
    } catch (e) {
      setResults({ ragError: e.message });
    }
    setLoadingKey('rag', false);
  }

  const isAnyLoading = Object.values(loading).some(Boolean);

  return (
    <div className="mp-container">
      <div className="mp-header">
        <h2 className="mp-title">MISSION PLANNER</h2>
        <p className="mp-subtitle">Plan, analyze, and test UAV missions with AI-powered risk assessment</p>
        <div className="mp-tabs">
          <button
            className={`mp-tab ${activeTab === 'scenarios' ? 'active' : ''}`}
            onClick={() => setActiveTab('scenarios')}
          >
            DEMO SCENARIOS
          </button>
          <button
            className={`mp-tab ${activeTab === 'custom' ? 'active' : ''}`}
            onClick={() => setActiveTab('custom')}
          >
            CUSTOM MISSION
          </button>
        </div>
      </div>

      <div className="mp-body">
        <div className="mp-input-panel">
          {activeTab === 'scenarios' ? (
            <div className="mp-scenario-list">
              <div className="mp-section-label">SELECT A TEST SCENARIO</div>
              {DEMO_SCENARIOS.map(sc => (
                <button
                  key={sc.id}
                  className={`mp-scenario-card ${selectedScenario?.id === sc.id ? 'active' : ''}`}
                  onClick={() => setSelectedScenario(sc)}
                >
                  <div className="mp-scenario-head">
                    <span className="mp-scenario-name">{sc.name}</span>
                    <CategoryBadge category={sc.category} />
                  </div>
                  <p className="mp-scenario-desc">{sc.description}</p>
                  <div className="mp-scenario-params">
                    <span>ALT: {sc.inputs.altitude}m</span>
                    <span>BAT: {sc.inputs.riskParams.battery}%</span>
                    <span>SPD: {sc.inputs.riskParams.speed} km/h</span>
                  </div>
                </button>
              ))}
              {selectedScenario && (
                <button
                  className="mp-run-btn"
                  onClick={() => runFullAnalysis(selectedScenario.inputs)}
                  disabled={isAnyLoading}
                >
                  {isAnyLoading ? (
                    <><span className="mp-spinner"></span> ANALYZING...</>
                  ) : (
                    'RUN FULL ANALYSIS'
                  )}
                </button>
              )}
            </div>
          ) : (
            <div className="mp-custom-form">
              <div className="mp-section-label">DEFINE YOUR MISSION</div>
              <div className="mp-form-grid">
                <label className="mp-field">
                  <span className="mp-field-label">Mission Name *</span>
                  <input type="text" value={customMission.name}
                    onChange={e => setCustomMission(p => ({ ...p, name: e.target.value }))}
                    placeholder="e.g. ISR-ALPHA-01" className="mp-input" />
                </label>
                <label className="mp-field">
                  <span className="mp-field-label">Drone ID</span>
                  <input type="text" value={customMission.drone_id}
                    onChange={e => setCustomMission(p => ({ ...p, drone_id: e.target.value }))}
                    placeholder="e.g. UAV-RECON-01" className="mp-input" />
                </label>
                <label className="mp-field">
                  <span className="mp-field-label">Origin Lat *</span>
                  <input type="number" step="0.01" value={customMission.origin_lat}
                    onChange={e => setCustomMission(p => ({ ...p, origin_lat: e.target.value }))}
                    placeholder="33.45" className="mp-input" />
                </label>
                <label className="mp-field">
                  <span className="mp-field-label">Origin Lon *</span>
                  <input type="number" step="0.01" value={customMission.origin_lon}
                    onChange={e => setCustomMission(p => ({ ...p, origin_lon: e.target.value }))}
                    placeholder="-112.07" className="mp-input" />
                </label>
                <label className="mp-field">
                  <span className="mp-field-label">Destination Lat *</span>
                  <input type="number" step="0.01" value={customMission.dest_lat}
                    onChange={e => setCustomMission(p => ({ ...p, dest_lat: e.target.value }))}
                    placeholder="33.55" className="mp-input" />
                </label>
                <label className="mp-field">
                  <span className="mp-field-label">Destination Lon *</span>
                  <input type="number" step="0.01" value={customMission.dest_lon}
                    onChange={e => setCustomMission(p => ({ ...p, dest_lon: e.target.value }))}
                    placeholder="-111.95" className="mp-input" />
                </label>
                <label className="mp-field">
                  <span className="mp-field-label">Altitude (m)</span>
                  <input type="number" value={customMission.altitude}
                    onChange={e => setCustomMission(p => ({ ...p, altitude: e.target.value }))}
                    placeholder="300" className="mp-input" />
                </label>
                <label className="mp-field">
                  <span className="mp-field-label">Speed (km/h)</span>
                  <input type="number" value={customMission.speed}
                    onChange={e => setCustomMission(p => ({ ...p, speed: e.target.value }))}
                    placeholder="50" className="mp-input" />
                </label>
                <label className="mp-field">
                  <span className="mp-field-label">Battery (%)</span>
                  <input type="number" min="0" max="100" value={customMission.battery}
                    onChange={e => setCustomMission(p => ({ ...p, battery: e.target.value }))}
                    placeholder="80" className="mp-input" />
                </label>
                <label className="mp-field">
                  <span className="mp-field-label">Priority</span>
                  <select value={customMission.priority}
                    onChange={e => setCustomMission(p => ({ ...p, priority: e.target.value }))}
                    className="mp-input">
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                  </select>
                </label>
              </div>
              <button
                className="mp-run-btn"
                onClick={runCustomMission}
                disabled={isAnyLoading}
              >
                {isAnyLoading ? (
                  <><span className="mp-spinner"></span> ANALYZING...</>
                ) : (
                  'PLAN AND ANALYZE MISSION'
                )}
              </button>
            </div>
          )}
        </div>

        <div className="mp-results-panel">
          {!results && !isAnyLoading && (
            <div className="mp-empty-state">
              <div className="mp-empty-icon"></div>
              <p className="mp-empty-title">No Analysis Running</p>
              <p className="mp-empty-desc">
                Select a demo scenario or define a custom mission, then click the analysis button to see AI-powered mission planning results.
              </p>
              <p className="mp-empty-hint">Or quick-run an individual analysis below:</p>
              <div className="mp-empty-features">
                <button className="mp-feature mp-feature-btn" onClick={runQuickRiskAssessment} disabled={isAnyLoading}>
                  <span className="mp-feature-label">Risk Assessment</span>
                  <span className="mp-feature-desc">Compound threat detection with Senior Colonel AI reasoning</span>
                </button>
                <button className="mp-feature mp-feature-btn" onClick={runQuickRoute} disabled={isAnyLoading}>
                  <span className="mp-feature-label">Route Planning</span>
                  <span className="mp-feature-desc">Terrain-masking waypoints with ingress/egress strategies</span>
                </button>
                <button className="mp-feature mp-feature-btn" onClick={runQuickScenarios} disabled={isAnyLoading}>
                  <span className="mp-feature-label">Scenario Wargaming</span>
                  <span className="mp-feature-desc">3 tactical approaches compared with tradeoff analysis</span>
                </button>
                <button className="mp-feature mp-feature-btn" onClick={runQuickDoctrine} disabled={isAnyLoading}>
                  <span className="mp-feature-label">Doctrine Query</span>
                  <span className="mp-feature-desc">RAG-powered answers from military doctrine documents</span>
                </button>
              </div>
            </div>
          )}

          {isAnyLoading && !results && (
            <div className="mp-loading-state">
              <span className="mp-spinner-large"></span>
              <p className="mp-loading-title">Running Full Mission Analysis</p>
              <div className="mp-loading-steps">
                <div className={`mp-step ${loading.mission ? 'active' : results?.mission ? 'done' : ''}`}>
                  Creating Mission Plan
                </div>
                <div className={`mp-step ${loading.risk ? 'active' : results?.riskAssessment ? 'done' : ''}`}>
                  AI Risk Assessment
                </div>
                <div className={`mp-step ${loading.route ? 'active' : results?.routeRecommendation ? 'done' : ''}`}>
                  Route Recommendation
                </div>
                <div className={`mp-step ${loading.scenarios ? 'active' : results?.scenarioSimulation ? 'done' : ''}`}>
                  Scenario Wargaming
                </div>
                <div className={`mp-step ${loading.rag ? 'active' : results?.doctrineAnswer ? 'done' : ''}`}>
                  Doctrine Knowledge Retrieval
                </div>
              </div>
            </div>
          )}

          {results && <ResultsDisplay results={results} />}
        </div>
      </div>
    </div>
  );
}

function ResultsDisplay({ results }) {
  const [openSection, setOpenSection] = useState('risk');

  const risk = results.riskAssessment;
  const route = results.routeRecommendation;
  const scenarios = results.scenarioSimulation;
  const doctrine = results.doctrineAnswer;
  const mission = results.missionAnalysis || results.mission;

  const aiRisk = risk?.ai_risk_analysis || risk?.rule_based_risk || risk?.risk || {};
  const riskScore = aiRisk.risk_score ?? 0;
  const riskLevel = aiRisk.risk_level || 'unknown';
  const recommendation = aiRisk.commanders_recommendation || 'N/A';

  return (
    <div className="mp-results">
      {/* Commander's Decision Banner */}
      <div className={`mp-decision-banner mp-decision-${recommendation.toLowerCase().replace(/_/g, '-')}`}>
        <div className="mp-decision-label">COMMANDER'S RECOMMENDATION</div>
        <div className="mp-decision-value">{recommendation}</div>
        <div className="mp-decision-meta">
          <span>Risk Score: {riskScore}/100</span>
          <span>Level: {riskLevel.toUpperCase()}</span>
          <span>Success: {aiRisk.mission_success_probability ?? 'N/A'}%</span>
        </div>
      </div>

      {/* Collapsible Sections */}
      <ResultSection
        title="RISK ASSESSMENT"
        id="risk"
        open={openSection === 'risk'}
        onToggle={() => setOpenSection(openSection === 'risk' ? null : 'risk')}
        error={results.riskError}
      >
        {aiRisk.reasoning && (
          <div className="mp-reasoning">{aiRisk.reasoning}</div>
        )}
        {aiRisk.threat_factors?.length > 0 && (
          <div className="mp-section-block">
            <div className="mp-block-label">THREAT FACTORS</div>
            <ul className="mp-threat-list">
              {aiRisk.threat_factors.map((t, i) => <li key={i}>{t}</li>)}
            </ul>
          </div>
        )}
        {aiRisk.compound_threats?.length > 0 && (
          <div className="mp-section-block">
            <div className="mp-block-label">COMPOUND THREATS</div>
            <ul className="mp-threat-list mp-compound">
              {aiRisk.compound_threats.map((t, i) => <li key={i}>{t}</li>)}
            </ul>
          </div>
        )}
        {aiRisk.electronic_warfare_assessment && (
          <div className="mp-section-block">
            <div className="mp-block-label">EW ASSESSMENT</div>
            <p>{aiRisk.electronic_warfare_assessment}</p>
          </div>
        )}
        {aiRisk.battery_egress_analysis && (
          <div className="mp-section-block">
            <div className="mp-block-label">BATTERY / EGRESS ANALYSIS</div>
            <p>{aiRisk.battery_egress_analysis}</p>
          </div>
        )}
        {aiRisk.terrain_masking_opportunities?.length > 0 && (
          <div className="mp-section-block">
            <div className="mp-block-label">TERRAIN MASKING OPPORTUNITIES</div>
            <ul className="mp-list">{aiRisk.terrain_masking_opportunities.map((t, i) => <li key={i}>{t}</li>)}</ul>
          </div>
        )}
        {aiRisk.recommendations?.length > 0 && (
          <div className="mp-section-block">
            <div className="mp-block-label">RECOMMENDATIONS</div>
            <ul className="mp-list mp-recs">{aiRisk.recommendations.map((r, i) => <li key={i}>{r}</li>)}</ul>
          </div>
        )}
      </ResultSection>

      <ResultSection
        title="ROUTE RECOMMENDATION"
        id="route"
        open={openSection === 'route'}
        onToggle={() => setOpenSection(openSection === 'route' ? null : 'route')}
        error={results.routeError}
      >
        {route?.recommendation ? (
          <>
            {route.recommendation.route_summary && (
              <div className="mp-reasoning">{route.recommendation.route_summary}</div>
            )}
            {route.recommendation.ingress_strategy && (
              <div className="mp-section-block">
                <div className="mp-block-label">INGRESS STRATEGY</div>
                <p>{route.recommendation.ingress_strategy}</p>
              </div>
            )}
            {route.recommendation.egress_strategy && (
              <div className="mp-section-block">
                <div className="mp-block-label">EGRESS STRATEGY</div>
                <p>{route.recommendation.egress_strategy}</p>
              </div>
            )}
            {route.recommendation.altitude_profile && (
              <div className="mp-section-block">
                <div className="mp-block-label">ALTITUDE PROFILE</div>
                <p>{route.recommendation.altitude_profile}</p>
              </div>
            )}
            {route.recommendation.waypoints?.length > 0 && (
              <div className="mp-section-block">
                <div className="mp-block-label">WAYPOINTS</div>
                <div className="mp-waypoints">
                  {route.recommendation.waypoints.map((wp, i) => (
                    <div key={i} className="mp-waypoint">
                      <span className="mp-wp-num">{i + 1}</span>
                      <div className="mp-wp-info">
                        <span className="mp-wp-coords">{wp.lat?.toFixed(4)}, {wp.lon?.toFixed(4)} @ {wp.altitude}m</span>
                        {wp.note && <span className="mp-wp-note">{wp.note}</span>}
                        {wp.segment_threat_level && (
                          <span className={`mp-wp-threat mp-threat-${wp.segment_threat_level}`}>
                            THREAT: {wp.segment_threat_level.toUpperCase()}
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
            {route.recommendation.contingency && (
              <div className="mp-section-block">
                <div className="mp-block-label">CONTINGENCY PLAN</div>
                <p>{route.recommendation.contingency}</p>
              </div>
            )}
            <div className="mp-meta-row">
              {route.recommendation.risk_reduction != null && (
                <span className="mp-meta-item">Risk Reduction: {route.recommendation.risk_reduction}%</span>
              )}
              {route.recommendation.fuel_impact && (
                <span className="mp-meta-item">Fuel Impact: {route.recommendation.fuel_impact}</span>
              )}
            </div>
          </>
        ) : (
          <p className="mp-no-data">No route data returned.</p>
        )}
      </ResultSection>

      <ResultSection
        title="SCENARIO WARGAMING"
        id="scenarios"
        open={openSection === 'scenarios'}
        onToggle={() => setOpenSection(openSection === 'scenarios' ? null : 'scenarios')}
        error={results.scenarioError}
      >
        {scenarios?.simulation ? (
          <>
            {scenarios.simulation.scenarios?.map((sc, i) => (
              <div key={i} className={`mp-wargame-card ${scenarios.simulation.recommended_scenario === sc.name ? 'recommended' : ''}`}>
                <div className="mp-wargame-head">
                  <span className="mp-wargame-name">{sc.name}</span>
                  {scenarios.simulation.recommended_scenario === sc.name && (
                    <span className="mp-wargame-rec">RECOMMENDED</span>
                  )}
                </div>
                <p className="mp-wargame-desc">{sc.description}</p>
                <div className="mp-wargame-stats">
                  <div className="mp-stat">
                    <span className="mp-stat-label">Risk</span>
                    <span className={`mp-stat-value ${sc.risk_score > 60 ? 'danger' : sc.risk_score > 35 ? 'warning' : 'success'}`}>
                      {sc.risk_score}%
                    </span>
                  </div>
                  <div className="mp-stat">
                    <span className="mp-stat-label">Success</span>
                    <span className={`mp-stat-value ${sc.success_probability >= 70 ? 'success' : sc.success_probability >= 50 ? 'warning' : 'danger'}`}>
                      {sc.success_probability}%
                    </span>
                  </div>
                </div>
                {sc.tradeoffs && <p className="mp-wargame-trade"><strong>Tradeoffs:</strong> {sc.tradeoffs}</p>}
                {sc.threat_response && <p className="mp-wargame-threat"><strong>Adversary Response:</strong> {sc.threat_response}</p>}
                {sc.failure_modes?.length > 0 && (
                  <div className="mp-wargame-failures">
                    <strong>Failure Modes:</strong>
                    <ul>{sc.failure_modes.map((f, j) => <li key={j}>{f}</li>)}</ul>
                  </div>
                )}
              </div>
            ))}
            {scenarios.simulation.reasoning && (
              <div className="mp-section-block">
                <div className="mp-block-label">COMMANDER'S REASONING</div>
                <p>{scenarios.simulation.reasoning}</p>
              </div>
            )}
          </>
        ) : (
          <p className="mp-no-data">No scenario data returned.</p>
        )}
      </ResultSection>

      <ResultSection
        title="DOCTRINE KNOWLEDGE (RAG)"
        id="doctrine"
        open={openSection === 'doctrine'}
        onToggle={() => setOpenSection(openSection === 'doctrine' ? null : 'doctrine')}
        error={results.ragError}
      >
        {doctrine ? (
          <>
            <div className="mp-doctrine-q">
              <div className="mp-block-label">QUERY</div>
              <p>{doctrine.query}</p>
            </div>
            <div className="mp-doctrine-a">
              <div className="mp-block-label">ANSWER</div>
              <div className="mp-doctrine-text">{doctrine.answer}</div>
            </div>
            {doctrine.sources?.length > 0 && (
              <div className="mp-doctrine-sources">
                <div className="mp-block-label">SOURCES ({doctrine.sources.length})</div>
                {doctrine.sources.map((s, i) => (
                  <div key={i} className="mp-source">
                    <span className="mp-source-name">{s.source}</span>
                    {s.heading && <span className="mp-source-heading">{s.heading}</span>}
                    <span className="mp-source-score">Relevance: {(s.score * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
            )}
            <div className="mp-nova-status">
              {doctrine.nova_used ? 'Nova AI synthesis applied' : 'TF-IDF retrieval (Nova unavailable)'}
            </div>
          </>
        ) : (
          <p className="mp-no-data">No doctrine data returned.</p>
        )}
      </ResultSection>
    </div>
  );
}

function ResultSection({ title, id, open, onToggle, error, children }) {
  return (
    <div className={`mp-result-section ${open ? 'open' : ''}`}>
      <button className="mp-result-header" onClick={onToggle}>
        <span className="mp-result-title">{title}</span>
        <span className="mp-result-toggle">{open ? '\u2212' : '+'}</span>
      </button>
      {open && (
        <div className="mp-result-body">
          {error ? (
            <div className="mp-error">Error: {error}</div>
          ) : (
            children
          )}
        </div>
      )}
    </div>
  );
}
