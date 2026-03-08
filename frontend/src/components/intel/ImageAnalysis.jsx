import React, { useState, useRef } from 'react';

const API = '/api/intel';

export default function ImageAnalysis() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [context, setContext] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const fileRef = useRef();

  const handleFile = (e) => {
    const f = e.target.files[0];
    if (!f) return;
    setFile(f);
    setPreview(URL.createObjectURL(f));
    setResult(null);
  };

  const analyze = async () => {
    if (!file) return;
    setLoading(true);
    const form = new FormData();
    form.append('file', file);
    form.append('context', context);
    try {
      const res = await fetch(`${API}/analyze/drone-image`, { method: 'POST', body: form });
      setResult(await res.json());
    } catch { setResult({ error: 'Analysis failed -- check backend connection' }); }
    setLoading(false);
  };

  return (
    <div className="intel-panel">
      <h3>Drone Image Intelligence Analysis</h3>
      <p className="intel-desc">Upload drone reconnaissance images for AI-powered detection of vehicles, radar stations, defensive positions, and terrain assessment.</p>

      <div className="upload-zone" onClick={() => fileRef.current?.click()}>
        {preview ? (
          <img src={preview} alt="preview" className="upload-preview" />
        ) : (
          <div className="upload-placeholder">
            <span className="upload-icon">[+]</span>
            <span>Click or drag drone image here</span>
            <span className="upload-hint">JPEG, PNG, WebP -- max 20 MB</span>
          </div>
        )}
        <input ref={fileRef} type="file" accept="image/*" onChange={handleFile} hidden />
      </div>

      <textarea
        className="intel-input"
        placeholder="Additional context (optional): mission area, known threats, time of capture..."
        value={context}
        onChange={e => setContext(e.target.value)}
        rows={2}
      />

      <button className="intel-btn" onClick={analyze} disabled={!file || loading}>
        {loading && <span className="spinner" />}
        {loading ? 'Analyzing...' : 'Analyze Image'}
      </button>

      {result && <AnalysisResult data={result} />}
    </div>
  );
}

function AnalysisResult({ data }) {
  if (data.error) return <div className="intel-error">{data.error}</div>;

  return (
    <div className="analysis-result">
      <div className="result-header">
        <span className={`threat-badge ${data.threat_level}`}>{data.threat_level?.toUpperCase()} THREAT</span>
        <span className="confidence">Confidence: {data.confidence_score}%</span>
      </div>

      {data.summary && <p className="result-summary">{data.summary}</p>}

      {data.detected_objects?.length > 0 && (
        <div className="result-section">
          <h4>Detected Objects ({data.detected_objects.length})</h4>
          {data.detected_objects.map((obj, i) => (
            <div key={i} className={`detected-obj sig-${obj.military_significance}`}>
              <div className="obj-header">
                <span className="obj-type">{obj.type.replace(/_/g, ' ')}</span>
                <span className="obj-conf">{obj.confidence}%</span>
                <span className={`sig-badge ${obj.military_significance}`}>{obj.military_significance}</span>
              </div>
              <p className="obj-desc">{obj.description}</p>
              <span className="obj-loc">{obj.approximate_location}</span>
            </div>
          ))}
        </div>
      )}

      {data.terrain_assessment && (
        <div className="result-section">
          <h4>Terrain Assessment</h4>
          <p>{data.terrain_assessment}</p>
        </div>
      )}

      {data.recommendations?.length > 0 && (
        <div className="result-section">
          <h4>Recommendations</h4>
          <ul>{data.recommendations.map((r, i) => <li key={i}>{r}</li>)}</ul>
        </div>
      )}
    </div>
  );
}
