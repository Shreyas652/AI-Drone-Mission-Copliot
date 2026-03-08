import React, { useState, useEffect } from 'react';

const API = '/api/intel';

export default function IntelReports() {
  const [analyses, setAnalyses] = useState([]);
  const [reports, setReports] = useState([]);
  const [missionCtx, setMissionCtx] = useState('');
  const [loading, setLoading] = useState(false);
  const [activeReport, setActiveReport] = useState(null);

  useEffect(() => {
    (async () => {
      try {
        const [aRes, rRes] = await Promise.all([
          fetch(`${API}/analyses`).then(r => r.json()),
          fetch(`${API}/reports`).then(r => r.json()),
        ]);
        setAnalyses(aRes.analyses || []);
        setReports(rRes.reports || []);
      } catch {}
    })();
  }, []);

  const generateReport = async () => {
    setLoading(true);
    try {
      const ids = analyses.map(a => a.id).filter(Boolean);
      const res = await fetch(`${API}/report/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ analysis_ids: ids, mission_context: missionCtx }),
      });
      const report = await res.json();
      setReports(prev => [...prev, report]);
      setActiveReport(report);
    } catch { setActiveReport({ error: 'Report generation failed' }); }
    setLoading(false);
  };

  const refreshData = async () => {
    try {
      const [aRes, rRes] = await Promise.all([
        fetch(`${API}/analyses`).then(r => r.json()),
        fetch(`${API}/reports`).then(r => r.json()),
      ]);
      setAnalyses(aRes.analyses || []);
      setReports(rRes.reports || []);
    } catch {}
  };

  return (
    <div className="intel-panel">
      <h3>Intelligence Report Generator</h3>
      <p className="intel-desc">
        Compile all analyses into a structured military intelligence report. Reports follow INTSUM format with executive summary, threat assessment, key findings, and recommendations.
      </p>

      <div className="report-source-summary">
        <div className="source-header">
          <span>Available Analyses: {analyses.length}</span>
          <button className="intel-btn small" onClick={refreshData}>Refresh</button>
        </div>
        {analyses.length > 0 ? (
          <div className="source-chips">
            {analyses.map((a, i) => (
              <span key={i} className="source-chip">
                {a.analysis_type?.replace(/_/g, ' ')} ({a.id})
              </span>
            ))}
          </div>
        ) : (
          <p className="intel-hint">Run image, video, satellite, or sensor analyses first to generate reports.</p>
        )}
      </div>

      <textarea
        className="intel-input"
        placeholder="Mission context (optional): area of operations, objectives, known enemy disposition..."
        value={missionCtx}
        onChange={e => setMissionCtx(e.target.value)}
        rows={3}
      />

      <button className="intel-btn" onClick={generateReport} disabled={analyses.length === 0 || loading}>
        {loading && <span className="spinner" />}
        {loading ? 'Generating...' : 'Generate Intelligence Report'}
      </button>

      {reports.length > 0 && (
        <div className="report-list">
          <h4>Reports ({reports.length})</h4>
          {reports.map((r, i) => (
            <button
              key={i}
              className={`report-item ${activeReport?.report_id === r.report_id ? 'active' : ''}`}
              onClick={() => setActiveReport(r)}
            >
              <span className="report-id">{r.report_id || `REPORT-${i + 1}`}</span>
              <span className="report-meta">{r.source_count} sources | {r.confidence_level}</span>
            </button>
          ))}
        </div>
      )}

      {activeReport && <ReportViewer report={activeReport} />}
    </div>
  );
}

function ReportViewer({ report }) {
  if (report.error) return <div className="intel-error">{report.error}</div>;

  return (
    <div className="intel-report-view">
      <div className="report-banner">
        <div className="report-classification">{report.classification}</div>
        <h3>{report.title || 'Intelligence Summary'}</h3>
        <div className="report-meta-line">
          ID: {report.report_id} | Sources: {report.source_count} | Confidence: {report.confidence_level?.toUpperCase()}
        </div>
      </div>

      <div className="report-body">
        <section>
          <h4>1. EXECUTIVE SUMMARY</h4>
          <p>{report.executive_summary}</p>
        </section>

        <section>
          <h4>2. SITUATION OVERVIEW</h4>
          <p>{report.situation_overview}</p>
        </section>

        <section>
          <h4>3. THREAT ASSESSMENT</h4>
          <div className={`threat-badge ${report.threat_assessment?.level}`} style={{ display: 'inline-block', marginBottom: 8 }}>
            {report.threat_assessment?.level?.toUpperCase()}
          </div>
          <p>{report.threat_assessment?.details}</p>
        </section>

        {report.key_findings?.length > 0 && (
          <section>
            <h4>4. KEY FINDINGS</h4>
            <ul>{report.key_findings.map((f, i) => <li key={i}>{f}</li>)}</ul>
          </section>
        )}

        <section>
          <h4>5. ANALYSIS</h4>
          <p>{report.analysis}</p>
        </section>

        {report.recommendations?.length > 0 && (
          <section>
            <h4>6. RECOMMENDATIONS</h4>
            <ol>{report.recommendations.map((r, i) => <li key={i}>{r}</li>)}</ol>
          </section>
        )}
      </div>
    </div>
  );
}
