import React, { useState, useRef, useEffect, useCallback } from 'react';

const API = '/api/video-feed';

export default function LiveVideoFeed() {
  const [mode, setMode] = useState('idle'); // idle | webcam | file
  const [streaming, setStreaming] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [frameCount, setFrameCount] = useState(0);
  const [detections, setDetections] = useState(null);
  const [history, setHistory] = useState([]);
  const [captureInterval, setCaptureInterval] = useState(3); // seconds between captures
  const [error, setError] = useState(null);
  const [stats, setStats] = useState({ threats: 0, civilians: 0, total: 0 });

  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const intervalRef = useRef(null);
  const fileVideoRef = useRef(null);
  const fileInputRef = useRef(null);

  // Start webcam
  const startWebcam = async () => {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: 1280, height: 720, facingMode: 'environment' }
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setMode('webcam');
    } catch (e) {
      setError('Camera access denied or unavailable. Check browser permissions.');
    }
  };

  // Handle video file upload
  const handleFileUpload = (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setError(null);
    const url = URL.createObjectURL(file);
    if (fileVideoRef.current) {
      fileVideoRef.current.src = url;
      fileVideoRef.current.play();
    }
    setMode('file');
  };

  // Capture a frame from the active video element
  const captureFrame = useCallback(() => {
    const video = mode === 'webcam' ? videoRef.current : fileVideoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || video.paused || video.ended) return null;

    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0);
    return canvas.toDataURL('image/jpeg', 0.85);
  }, [mode]);

  // Send frame to backend for analysis
  const analyzeFrame = useCallback(async (frameDataUrl, frameNum) => {
    // Convert data URL to Blob
    const res = await fetch(frameDataUrl);
    const blob = await res.blob();

    const form = new FormData();
    form.append('file', blob, `frame_${frameNum}.jpg`);
    form.append('session_id', sessionId || '');
    form.append('frame_number', String(frameNum));

    try {
      const resp = await fetch(`${API}/analyze-frame`, { method: 'POST', body: form });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const result = await resp.json();

      if (!sessionId && result.session_id) {
        setSessionId(result.session_id);
      }

      setDetections(result);
      setHistory(prev => [...prev.slice(-49), result]);
      setStats(prev => ({
        threats: prev.threats + (result.threat_count || 0),
        civilians: prev.civilians + (result.civilian_count || 0),
        total: prev.total + (result.detections?.length || 0),
      }));

      return result;
    } catch (e) {
      console.error('Frame analysis error:', e);
      return null;
    }
  }, [sessionId]);

  // Start continuous streaming analysis
  const startStreaming = useCallback(async () => {
    // Create session first
    try {
      const resp = await fetch(`${API}/start-session`, { method: 'POST' });
      const data = await resp.json();
      setSessionId(data.session_id);
    } catch { /* session will be auto-created on first frame */ }

    setStreaming(true);
    setFrameCount(0);
    setHistory([]);
    setStats({ threats: 0, civilians: 0, total: 0 });

    let count = 0;
    intervalRef.current = setInterval(async () => {
      const frame = captureFrame();
      if (frame) {
        count++;
        setFrameCount(count);
        await analyzeFrame(frame, count);
      }
    }, captureInterval * 1000);
  }, [captureFrame, analyzeFrame, captureInterval]);

  // Stop streaming
  const stopStreaming = useCallback(() => {
    setStreaming(false);
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  }, []);

  // Single frame capture & analyze
  const captureSingle = async () => {
    const frame = captureFrame();
    if (frame) {
      setFrameCount(prev => prev + 1);
      await analyzeFrame(frame, frameCount + 1);
    }
  };

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(t => t.stop());
      }
    };
  }, []);

  // Stop camera when leaving
  const stopCamera = () => {
    stopStreaming();
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(t => t.stop());
      streamRef.current = null;
    }
    setMode('idle');
    setDetections(null);
  };

  const threatColor = (level) => {
    const colors = { critical: '#ff1744', high: '#ff5252', medium: '#ffa726', low: '#66bb6a', clear: '#4caf50', none: '#888' };
    return colors[level] || colors.none;
  };

  return (
    <div className="intel-panel live-video-feed">
      <h3>Live Video Feed Analysis</h3>
      <p className="intel-desc">
        Stream live drone camera feed for real-time AI object detection, target classification,
        and movement tracking powered by Amazon Nova.
      </p>

      {error && <div className="feed-error">{error}</div>}

      {/* Source Selection */}
      {mode === 'idle' && (
        <div className="feed-source-select">
          <button className="feed-source-btn" onClick={startWebcam}>
            <span className="source-icon">📹</span>
            <span className="source-label">Live Camera</span>
            <span className="source-desc">Use webcam or drone camera feed</span>
          </button>
          <button className="feed-source-btn" onClick={() => fileInputRef.current?.click()}>
            <span className="source-icon">📁</span>
            <span className="source-label">Video File</span>
            <span className="source-desc">Upload recorded drone footage</span>
          </button>
          <input ref={fileInputRef} type="file" accept="video/*" onChange={handleFileUpload} hidden />
        </div>
      )}

      {/* Video Display */}
      {mode !== 'idle' && (
        <div className="feed-container">
          <div className="feed-video-section">
            <div className="feed-video-wrapper">
              {mode === 'webcam' && (
                <video ref={videoRef} autoPlay playsInline muted className="feed-video" />
              )}
              {mode === 'file' && (
                <video ref={fileVideoRef} autoPlay playsInline controls className="feed-video" />
              )}
              {/* Detection overlay */}
              {detections && (
                <div className="feed-overlay">
                  <div className="overlay-status" style={{ borderColor: threatColor(detections.overall_threat) }}>
                    <span className="overlay-threat" style={{ color: threatColor(detections.overall_threat) }}>
                      {(detections.overall_threat || 'SCANNING').toUpperCase()}
                    </span>
                    <span className="overlay-count">{detections.detections?.length || 0} objects</span>
                  </div>
                  {detections.engagement_recommendation && (
                    <div className={`overlay-engagement ${detections.engagement_recommendation.replace(/_/g, '-')}`}>
                      {detections.engagement_recommendation.replace(/_/g, ' ').toUpperCase()}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Controls */}
            <div className="feed-controls">
              <div className="feed-ctrl-row">
                <label className="interval-label">
                  Capture every:
                  <select value={captureInterval} onChange={e => setCaptureInterval(Number(e.target.value))}
                    disabled={streaming}>
                    <option value={1}>1s (fast)</option>
                    <option value={2}>2s</option>
                    <option value={3}>3s (default)</option>
                    <option value={5}>5s</option>
                    <option value={10}>10s (slow)</option>
                  </select>
                </label>
                {!streaming ? (
                  <>
                    <button className="feed-btn primary" onClick={startStreaming} disabled={mode === 'idle'}>
                      ▶ START LIVE ANALYSIS
                    </button>
                    <button className="feed-btn secondary" onClick={captureSingle} disabled={mode === 'idle'}>
                      📸 Single Frame
                    </button>
                  </>
                ) : (
                  <button className="feed-btn danger" onClick={stopStreaming}>
                    ⏹ STOP
                  </button>
                )}
                <button className="feed-btn" onClick={stopCamera}>✕ Close</button>
              </div>
              <div className="feed-stats">
                <span>Session: <strong>{sessionId || '—'}</strong></span>
                <span>Frames: <strong>{frameCount}</strong></span>
                <span>Detections: <strong>{stats.total}</strong></span>
                <span style={{ color: '#ff5252' }}>Threats: <strong>{stats.threats}</strong></span>
                <span style={{ color: '#66bb6a' }}>Civilian: <strong>{stats.civilians}</strong></span>
                {streaming && <span className="live-indicator">● LIVE</span>}
              </div>
            </div>
          </div>

          {/* Detection Results Panel */}
          <div className="feed-results-section">
            {detections ? (
              <DetectionPanel data={detections} />
            ) : (
              <div className="feed-waiting">
                <p>Waiting for frame capture...</p>
                <p className="feed-hint">Click "START LIVE ANALYSIS" or "Single Frame" to begin</p>
              </div>
            )}

            {/* Detection History Timeline */}
            {history.length > 1 && (
              <div className="feed-timeline">
                <h4>Detection Timeline</h4>
                <div className="timeline-strip">
                  {history.slice(-10).map((h, i) => (
                    <div key={i} className="timeline-item" onClick={() => setDetections(h)}
                      style={{ borderLeftColor: threatColor(h.overall_threat) }}>
                      <span className="tl-frame">F{h.frame_number}</span>
                      <span className="tl-threat" style={{ color: threatColor(h.overall_threat) }}>
                        {h.overall_threat?.toUpperCase()}
                      </span>
                      <span className="tl-count">{h.detections?.length || 0} det</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Hidden canvas for frame capture */}
      <canvas ref={canvasRef} style={{ display: 'none' }} />
    </div>
  );
}

/* ── Detection Results sub-component ── */

function DetectionPanel({ data }) {
  const threatColor = (level) => {
    const colors = { critical: '#ff1744', high: '#ff5252', medium: '#ffa726', low: '#66bb6a', clear: '#4caf50', none: '#888' };
    return colors[level] || colors.none;
  };

  return (
    <div className="detection-panel">
      <div className="det-header">
        <span className="det-threat-badge" style={{
          background: threatColor(data.overall_threat),
          color: '#fff',
          padding: '2px 12px',
          borderRadius: '4px',
          fontWeight: 'bold',
          fontSize: '13px'
        }}>
          THREAT: {(data.overall_threat || 'UNKNOWN').toUpperCase()}
        </span>
        <span className="det-frame">Frame #{data.frame_number}</span>
        <span className="det-source" style={{ opacity: 0.6, fontSize: '11px' }}>{data.source}</span>
      </div>

      {data.scene_summary && <p className="det-summary">{data.scene_summary}</p>}

      {/* Detections Table */}
      {data.detections?.length > 0 && (
        <div className="det-table-wrap">
          <table className="det-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Type</th>
                <th>Classification</th>
                <th>PID</th>
                <th>Movement</th>
                <th>Threat</th>
                <th>Conf</th>
              </tr>
            </thead>
            <tbody>
              {data.detections.map((d, i) => (
                <tr key={i} className={`det-row ${d.military_classification}`}>
                  <td className="det-id">{d.id}</td>
                  <td>
                    <span className="det-type">{d.type}</span>
                    {d.subtype && <span className="det-subtype">{d.subtype}</span>}
                  </td>
                  <td>
                    <span className={`class-badge ${d.military_classification}`}>
                      {d.military_classification?.toUpperCase()}
                    </span>
                  </td>
                  <td className={`pid-${d.pid_status}`}>{d.pid_status?.toUpperCase()}</td>
                  <td>
                    <span className="det-movement">{d.movement}</span>
                    <span className="det-speed">{d.speed}</span>
                  </td>
                  <td style={{ color: threatColor(d.threat_level) }}>{d.threat_level?.toUpperCase()}</td>
                  <td>{d.confidence}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Engagement & Collateral */}
      <div className="det-footer">
        {data.engagement_recommendation && (
          <div className={`engagement-box ${data.engagement_recommendation}`}>
            <strong>ENGAGEMENT:</strong> {data.engagement_recommendation.replace(/_/g, ' ').toUpperCase()}
          </div>
        )}
        {data.collateral_risk && (
          <div className="collateral-box">
            <strong>COLLATERAL RISK:</strong> {data.collateral_risk.toUpperCase()}
          </div>
        )}
      </div>

      {/* Recommended Actions */}
      {data.recommended_actions?.length > 0 && (
        <div className="det-actions">
          <h4>Recommended Actions</h4>
          <ul>{data.recommended_actions.map((a, i) => <li key={i}>{a}</li>)}</ul>
        </div>
      )}

      {/* Tracking Notes */}
      {data.tracking_notes && (
        <div className="det-tracking">
          <strong>Tracking:</strong> {data.tracking_notes}
        </div>
      )}
    </div>
  );
}
