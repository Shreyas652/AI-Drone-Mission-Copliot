import React, { useState, useRef } from 'react';

const API = '/api/intel';

export default function VideoAnalysis() {
  const [frames, setFrames] = useState([]);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);
  const fileRef = useRef();

  const handleFiles = (e) => {
    const files = Array.from(e.target.files);
    const newFrames = files.map(f => ({ file: f, preview: URL.createObjectURL(f) }));
    setFrames(newFrames);
    setResults([]);
    setActiveIdx(0);
  };

  const analyzeAll = async () => {
    setLoading(true);
    const all = [];
    for (let i = 0; i < frames.length; i++) {
      const form = new FormData();
      form.append('file', frames[i].file);
      form.append('frame_number', String(i + 1));
      form.append('total_frames', String(frames.length));
      try {
        const res = await fetch(`${API}/analyze/video-frame`, { method: 'POST', body: form });
        all.push(await res.json());
      } catch {
        all.push({ error: `Frame ${i + 1} analysis failed` });
      }
    }
    setResults(all);
    setLoading(false);
  };

  return (
    <div className="intel-panel">
      <h3>Drone Video Intelligence Analysis</h3>
      <p className="intel-desc">
        Upload video frames (extracted from drone footage) for AI movement tracking, convoy detection, and activity pattern analysis.
        Select multiple images representing key video frames.
      </p>

      <div className="upload-zone" onClick={() => fileRef.current?.click()}>
        {frames.length > 0 ? (
          <div className="frame-strip">
            {frames.map((f, i) => (
              <img
                key={i}
                src={f.preview}
                alt={`frame-${i}`}
                className={`frame-thumb ${activeIdx === i ? 'active' : ''}`}
                onClick={(e) => { e.stopPropagation(); setActiveIdx(i); }}
              />
            ))}
          </div>
        ) : (
          <div className="upload-placeholder">
            <span className="upload-icon">[+]</span>
            <span>Select video frames (multiple images)</span>
            <span className="upload-hint">Select 3-10 key frames from drone video</span>
          </div>
        )}
        <input ref={fileRef} type="file" accept="image/*" multiple onChange={handleFiles} hidden />
      </div>

      <div className="intel-row">
        <span className="frame-count">{frames.length} frames selected</span>
        <button className="intel-btn" onClick={analyzeAll} disabled={frames.length === 0 || loading}>
          {loading && <span className="spinner" />}
          {loading ? `Analyzing ${frames.length} frames...` : `Analyze All Frames`}
        </button>
      </div>

      {frames.length > 0 && (
        <div className="video-viewer">
          <img src={frames[activeIdx]?.preview} alt="active frame" className="video-main" />
          <div className="frame-nav">
            <button disabled={activeIdx === 0} onClick={() => setActiveIdx(i => i - 1)}>PREV</button>
            <span>Frame {activeIdx + 1} / {frames.length}</span>
            <button disabled={activeIdx === frames.length - 1} onClick={() => setActiveIdx(i => i + 1)}>NEXT</button>
          </div>
        </div>
      )}

      {results[activeIdx] && <FrameResult data={results[activeIdx]} />}
    </div>
  );
}

function FrameResult({ data }) {
  if (data.error) return <div className="intel-error">{data.error}</div>;
  return (
    <div className="analysis-result">
      <div className="result-header">
        <span className={`threat-badge ${data.threat_level}`}>{data.threat_level?.toUpperCase()}</span>
        <span className="confidence">Frame {data.frame_number}</span>
      </div>
      {data.summary && <p className="result-summary">{data.summary}</p>}

      {data.moving_objects?.length > 0 && (
        <div className="result-section">
          <h4>Moving Objects</h4>
          {data.moving_objects.map((obj, i) => (
            <div key={i} className="detected-obj">
              <span className="obj-type">{obj.type}</span> -- {obj.direction} @ {obj.speed_estimate}
              <p className="obj-desc">{obj.description}</p>
            </div>
          ))}
        </div>
      )}

      {data.threat_indicators?.length > 0 && (
        <div className="result-section">
          <h4>Threat Indicators</h4>
          <ul>{data.threat_indicators.map((t, i) => <li key={i}>{t}</li>)}</ul>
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
