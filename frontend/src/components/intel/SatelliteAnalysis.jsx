import React, { useState, useRef } from 'react';

const API = '/api/intel';

export default function SatelliteAnalysis() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [region, setRegion] = useState('');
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
    form.append('region', region);
    try {
      const res = await fetch(`${API}/analyze/satellite`, { method: 'POST', body: form });
      setResult(await res.json());
    } catch { setResult({ error: 'Satellite analysis failed' }); }
    setLoading(false);
  };

  const analyzeTerrain = async () => {
    if (!file) return;
    setLoading(true);
    const form = new FormData();
    form.append('file', file);
    form.append('region', region);
    try {
      const res = await fetch(`${API}/analyze/terrain`, { method: 'POST', body: form });
      setResult(await res.json());
    } catch { setResult({ error: 'Terrain analysis failed' }); }
    setLoading(false);
  };

  return (
    <div className="intel-panel">
      <h3>Satellite & Terrain Imagery Analysis</h3>
      <p className="intel-desc">
        Upload satellite imagery or terrain maps for AI analysis of installations, vehicle concentrations, defensive positions, infrastructure, and terrain traversability.
      </p>

      <div className="upload-zone" onClick={() => fileRef.current?.click()}>
        {preview ? (
          <img src={preview} alt="preview" className="upload-preview" />
        ) : (
          <div className="upload-placeholder">
            <span className="upload-icon">[+]</span>
            <span>Upload satellite or terrain imagery</span>
            <span className="upload-hint">JPEG, PNG -- overhead / satellite view</span>
          </div>
        )}
        <input ref={fileRef} type="file" accept="image/*" onChange={handleFile} hidden />
      </div>

      <input
        className="intel-input"
        placeholder="Region identifier (e.g., 'Eastern Mediterranean', 'Sector 7-Alpha')"
        value={region}
        onChange={e => setRegion(e.target.value)}
      />

      <div className="intel-row">
        <button className="intel-btn" onClick={analyze} disabled={!file || loading}>
          {loading && <span className="spinner" />}
          {loading ? 'Analyzing...' : 'Satellite Analysis'}
        </button>
        <button className="intel-btn secondary" onClick={analyzeTerrain} disabled={!file || loading}>
          Terrain Analysis
        </button>
      </div>

      {result && <SatResult data={result} />}
    </div>
  );
}

function SatResult({ data }) {
  if (data.error) return <div className="intel-error">{data.error}</div>;
  const isTerrain = data.analysis_type === 'terrain_map';

  return (
    <div className="analysis-result">
      <div className="result-header">
        <span className={`threat-badge ${data.threat_level || 'low'}`}>
          {(data.threat_level || data.analysis_type)?.toUpperCase()}
        </span>
        {data.intelligence_value && <span className="confidence">INTEL VALUE: {data.intelligence_value}</span>}
      </div>

      {data.overall_assessment && <p className="result-summary">{data.overall_assessment}</p>}

      {data.installations?.length > 0 && (
        <div className="result-section">
          <h4>Installations ({data.installations.length})</h4>
          {data.installations.map((inst, i) => (
            <div key={i} className="detected-obj sig-high">
              <div className="obj-header">
                <span className="obj-type">{inst.type}</span>
                <span className={`sig-badge ${inst.significance}`}>{inst.significance}</span>
              </div>
              <p className="obj-desc">{inst.description}</p>
            </div>
          ))}
        </div>
      )}

      {data.vehicles?.length > 0 && (
        <div className="result-section">
          <h4>Vehicles</h4>
          {data.vehicles.map((v, i) => (
            <div key={i} className="detected-obj">
              <span className="obj-type">{v.type}</span> x {v.count} -- {v.activity}
              <p className="obj-desc">{v.description}</p>
            </div>
          ))}
        </div>
      )}

      {data.defensive_positions?.length > 0 && (
        <div className="result-section">
          <h4>Defensive Positions</h4>
          {data.defensive_positions.map((d, i) => (
            <div key={i} className={`detected-obj sig-${d.threat_level}`}>
              <span className="obj-type">{d.type}</span>
              <span className={`threat-badge ${d.threat_level}`}>{d.threat_level}</span>
              <p className="obj-desc">{d.description}</p>
            </div>
          ))}
        </div>
      )}

      {data.change_detection && (
        <div className="result-section">
          <h4>Change Detection</h4>
          <p>{data.change_detection}</p>
        </div>
      )}

      {isTerrain && data.key_features?.length > 0 && (
        <div className="result-section">
          <h4>Key Terrain Features</h4>
          {data.key_features.map((f, i) => (
            <div key={i} className="detected-obj">
              <span className="obj-type">{f.type}</span>
              <p className="obj-desc">{f.description}</p>
              <span className="obj-loc">{f.tactical_significance}</span>
            </div>
          ))}
        </div>
      )}

      {isTerrain && data.landing_zones?.length > 0 && (
        <div className="result-section">
          <h4>Landing Zones</h4>
          {data.landing_zones.map((lz, i) => (
            <div key={i} className="detected-obj">
              <span className="obj-type">{lz.designation}</span>
              <span className={`sig-badge ${lz.suitability === 'excellent' ? 'low' : lz.suitability === 'good' ? 'medium' : 'high'}`}>{lz.suitability}</span>
              <p className="obj-desc">{lz.description}</p>
            </div>
          ))}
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
