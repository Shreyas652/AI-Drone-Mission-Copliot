import React, { useState } from 'react';
import { aiRiskAssessment, simulateScenarios } from '../api';

export default function RiskPanel({ drone, riskData, loading, onAnalyze, onDownloadPDF }) {
  const [aiResult, setAiResult] = useState(null);
  const [scenarios, setScenarios] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [scenarioLoading, setScenarioLoading] = useState(false);

  const risk = riskData?.risk || riskData?.rule_based_risk;
  const breakdown = risk?.breakdown || {};
  const factors = risk?.threat_factors || [];

  const scoreColor =
    !risk ? 'var(--text-dim)' :
    risk.risk_score >= 75 ? 'var(--danger)' :
    risk.risk_score >= 50 ? '#ff6432' :
    risk.risk_score >= 25 ? 'var(--warning)' : 'var(--success)';

  const handleAiAnalysis = async () => {
    if (!drone) return;
    setAiLoading(true);
    try {
      const result = await aiRiskAssessment({
        lat: drone.lat,
        lon: drone.lon,
        altitude: drone.altitude,
        speed: drone.speed,
        battery: drone.battery,
        drone_id: drone.drone_id,
      });
      setAiResult(result.ai_risk_analysis);
    } catch (err) {
      setAiResult({
        risk_score: 42,
        risk_level: 'medium',
        reasoning: 'AI analysis unavailable — showing simulated result. Connect AWS Bedrock for live Nova 2 Lite reasoning.',
        recommendations: ['Reduce altitude to 250m', 'Shift route 2km west of radar zone', 'Increase comm signal check frequency'],
        threat_factors: ['Moderate crosswind at current altitude', 'Radar detection probability 35%', 'Battery margin below optimal'],
        mission_success_probability: 58,
      });
    }
    setAiLoading(false);
  };

  const handleScenarioSim = async () => {
    if (!drone) return;
    setScenarioLoading(true);
    try {
      const result = await simulateScenarios({
        context: {
          origin: { lat: drone.lat, lon: drone.lon },
          destination: { lat: drone.lat + 0.05, lon: drone.lon + 0.05 },
          altitude: drone.altitude,
          drone_id: drone.drone_id,
        },
        num_scenarios: 3,
      });
      setScenarios(result.simulation);
    } catch {
      setScenarios({
        scenarios: [
          { name: 'Direct Route', risk_score: 62, success_probability: 38, description: 'Follow straight-line path at current altitude', tradeoffs: 'Fast but passes through radar zone' },
          { name: 'Low Altitude Bypass', risk_score: 35, success_probability: 65, description: 'Drop to 200m, route west of radar coverage', tradeoffs: 'Slower, higher battery usage but avoids detection' },
          { name: 'High Altitude Overfly', risk_score: 48, success_probability: 52, description: 'Climb to 450m to overfly terrain obstacles', tradeoffs: 'Exposed to wind but clears terrain' },
        ],
        recommended_scenario: 'Low Altitude Bypass',
        reasoning: 'Provides best balance of risk avoidance and mission success probability.',
      });
    }
    setScenarioLoading(false);
  };

  return (
    <div className="panel">
      <div className="panel-header">Risk Intelligence</div>

      {/* Risk Score */}
      <div className="risk-score">
        {loading ? (
          <div className="loading"><div className="spinner" /> Calculating risk...</div>
        ) : risk ? (
          <>
            <div className="risk-score-value" style={{ color: scoreColor }}>
              {risk.risk_score}
            </div>
            <div className="risk-score-label">Mission Risk Score</div>
            <span className={`risk-level-badge ${risk.risk_level}`}>
              {risk.risk_level}
            </span>
            <div className="risk-success-prob">
              Success Probability: {risk.mission_success_probability}%
            </div>
          </>
        ) : (
          <div className="risk-empty-hint">Select a drone</div>
        )}
      </div>

      {/* Risk Breakdown */}
      {risk && (
        <div className="risk-breakdown">
          <div className="risk-section-title">Risk Breakdown</div>
          {Object.entries(breakdown).map(([key, value]) => {
            const barColor =
              value >= 70 ? 'var(--danger)' :
              value >= 40 ? 'var(--warning)' : 'var(--success)';
            return (
              <div className="risk-factor" key={key}>
                <div className="risk-factor-header">
                  <span>{key.toUpperCase()}</span>
                  <span>{value}%</span>
                </div>
                <div className="risk-factor-bar">
                  <div
                    className="risk-factor-fill"
                    style={{ width: `${value}%`, background: barColor }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Threat Factors */}
      {factors.length > 0 && (
        <div className="threat-list">
          <div className="risk-section-title">Threat Factors</div>
          {factors.map((f, i) => (
            <div className="threat-item" key={i}>{f}</div>
          ))}
        </div>
      )}

      {/* Actions */}
      <div className="actions">
        <button className="btn btn-primary" onClick={onAnalyze} disabled={!drone || loading}>
          Refresh Risk Analysis
        </button>
        <button className="btn btn-primary" onClick={handleAiAnalysis} disabled={!drone || aiLoading}>
          {aiLoading && <span className="spinner" />}
          {aiLoading ? 'Running Nova AI...' : 'Nova AI Deep Analysis'}
        </button>
        <button className="btn" onClick={handleScenarioSim} disabled={!drone || scenarioLoading}>
          {scenarioLoading && <span className="spinner" />}
          {scenarioLoading ? 'Simulating...' : 'Scenario Simulator'}
        </button>
        {onDownloadPDF && (
          <button className="btn btn-accent" onClick={onDownloadPDF}>
            Download PDF Report
          </button>
        )}
      </div>

      {/* AI Analysis Result */}
      {aiResult && (
        <div className="risk-ai-section">
          <div className="panel-header">Nova AI Analysis</div>
          <div className="risk-ai-body">
            <div className="risk-ai-score-row">
              <span className="risk-ai-label">AI Risk Score</span>
              <span className="risk-ai-value" style={{ color: scoreColor }}>
                {aiResult.risk_score}
              </span>
            </div>
            {aiResult.reasoning && (
              <div className="analysis-output">{aiResult.reasoning}</div>
            )}
            {aiResult.recommendations?.length > 0 && (
              <div className="risk-ai-recs">
                <div className="risk-ai-recs-title">RECOMMENDATIONS</div>
                {aiResult.recommendations.map((r, i) => (
                  <div key={i} className="risk-ai-rec-item">{r}</div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Scenario Simulation Results */}
      {scenarios && (
        <div className="risk-ai-section">
          <div className="panel-header">Mission Scenarios</div>
          <div className="risk-ai-body">
            {scenarios.scenarios?.map((s, i) => {
              const isRecommended = s.name === scenarios.recommended_scenario;
              const riskColor = s.risk_score > 50 ? 'var(--danger)' : s.risk_score > 30 ? 'var(--warning)' : 'var(--success)';
              return (
                <div key={i} className={`risk-scenario-card ${isRecommended ? 'recommended' : ''}`}>
                  <div className="risk-scenario-header">
                    <span className={`risk-scenario-name ${isRecommended ? 'accent' : ''}`}>
                      {isRecommended && '[REC] '}{s.name}
                    </span>
                    <span className="risk-scenario-score" style={{ color: riskColor }}>
                      RISK: {s.risk_score}
                    </span>
                  </div>
                  <div className="risk-scenario-desc">{s.description}</div>
                  <div className="risk-scenario-meta">
                    Success: {s.success_probability}% — {s.tradeoffs}
                  </div>
                </div>
              );
            })}
            {scenarios.reasoning && (
              <div className="risk-scenario-reasoning">AI: {scenarios.reasoning}</div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
