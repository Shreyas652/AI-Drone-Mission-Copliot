import React, { useState } from 'react';

const API = '/api/intel';

const SAMPLE_LOGS = `[2026-03-06T14:22:01Z] GPS: lat=33.4812 lon=-112.0341 alt=320m hdop=1.2 sats=11
[2026-03-06T14:22:03Z] GPS: lat=33.4814 lon=-112.0343 alt=321m hdop=1.1 sats=11
[2026-03-06T14:22:05Z] GPS: lat=33.4830 lon=-112.0360 alt=319m hdop=4.8 sats=6   <- drift
[2026-03-06T14:22:07Z] GPS: lat=33.4855 lon=-112.0401 alt=325m hdop=8.2 sats=3   <- JAMMING?
[2026-03-06T14:22:01Z] RF_SPECTRUM: 2400MHz=-82dBm 5800MHz=-75dBm (normal)
[2026-03-06T14:22:05Z] RF_SPECTRUM: 2400MHz=-40dBm 5800MHz=-76dBm  <- 2.4GHz burst
[2026-03-06T14:22:06Z] RF_SPECTRUM: 2400MHz=-38dBm 5800MHz=-44dBm  <- wideband spike
[2026-03-06T14:22:01Z] MAGNETOMETER: heading=045 field=48.2uT
[2026-03-06T14:22:05Z] MAGNETOMETER: heading=043 field=50.7uT  <- fluctuation
[2026-03-06T14:22:01Z] IR_SENSOR: ambient=35.2C target_max=42.1C
[2026-03-06T14:22:05Z] IR_SENSOR: ambient=35.1C target_max=78.4C  <- heat source
[2026-03-06T14:22:01Z] LIDAR: range=450m points=12400 quality=0.92
[2026-03-06T14:22:05Z] LIDAR: range=280m points=7200 quality=0.55  <- dust degradation`;

const SENSOR_TYPES = ['GPS', 'RF_SPECTRUM', 'MAGNETOMETER', 'IR_SENSOR', 'LIDAR', 'RADAR', 'ACOUSTIC', 'CHEMICAL'];

export default function SensorLogs() {
  const [logData, setLogData] = useState('');
  const [selectedSensors, setSelectedSensors] = useState([]);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const toggleSensor = (s) => {
    setSelectedSensors(prev => prev.includes(s) ? prev.filter(x => x !== s) : [...prev, s]);
  };

  const analyze = async () => {
    if (!logData.trim()) return;
    setLoading(true);
    try {
      const res = await fetch(`${API}/analyze/sensor-logs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ log_data: logData, sensor_types: selectedSensors }),
      });
      setResult(await res.json());
    } catch { setResult({ error: 'Sensor log analysis failed' }); }
    setLoading(false);
  };

  return (
    <div className="intel-panel">
      <h3>Sensor Log Analysis</h3>
      <p className="intel-desc">
        Paste or input sensor log data from drones and field sensors. AI will detect anomalies, jamming, spoofing, equipment degradation, and threat indicators.
      </p>

      <div className="sensor-type-bar">
        {SENSOR_TYPES.map(s => (
          <button
            key={s}
            className={`sensor-chip ${selectedSensors.includes(s) ? 'active' : ''}`}
            onClick={() => toggleSensor(s)}
          >
            {s}
          </button>
        ))}
      </div>

      <textarea
        className="intel-input sensor-log-input"
        placeholder="Paste sensor log data here..."
        value={logData}
        onChange={e => setLogData(e.target.value)}
        rows={10}
        spellCheck={false}
      />

      <div className="intel-row">
        <button className="intel-btn secondary" onClick={() => setLogData(SAMPLE_LOGS)}>
          Load Sample Logs
        </button>
        <button className="intel-btn" onClick={analyze} disabled={!logData.trim() || loading}>
          {loading && <span className="spinner" />}
          {loading ? 'Analyzing...' : 'Analyze Logs'}
        </button>
      </div>

      {result && <SensorResult data={result} />}
    </div>
  );
}

function SensorResult({ data }) {
  if (data.error) return <div className="intel-error">{data.error}</div>;

  const alertColor = { normal: '#38a169', elevated: '#d69e2e', high: '#dd6b20', critical: '#e53e3e' };

  return (
    <div className="analysis-result">
      <div className="result-header">
        <span className="threat-badge" style={{ background: alertColor[data.alert_level] || '#3b9eff', color: '#000' }}>
          ALERT: {data.alert_level?.toUpperCase()}
        </span>
      </div>

      {data.overall_assessment && <p className="result-summary">{data.overall_assessment}</p>}

      {data.anomalies?.length > 0 && (
        <div className="result-section">
          <h4>Anomalies ({data.anomalies.length})</h4>
          {data.anomalies.map((a, i) => (
            <div key={i} className={`detected-obj sig-${a.severity === 'high' ? 'high' : a.severity === 'medium' ? 'medium' : 'low'}`}>
              <div className="obj-header">
                <span className="obj-type">{a.sensor}</span>
                <span className={`sig-badge ${a.severity}`}>{a.severity}</span>
              </div>
              <p className="obj-desc">{a.reading}</p>
              <span className="obj-loc">Cause: {a.probable_cause}</span>
            </div>
          ))}
        </div>
      )}

      {data.threat_indicators?.length > 0 && (
        <div className="result-section">
          <h4>Threat Indicators</h4>
          {data.threat_indicators.map((t, i) => (
            <div key={i} className="detected-obj">
              <div className="obj-header">
                <span className="obj-type">{t.type}</span>
                <span className="obj-conf">{t.confidence}%</span>
              </div>
              <p className="obj-desc">{t.description}</p>
            </div>
          ))}
        </div>
      )}

      {data.equipment_status?.length > 0 && (
        <div className="result-section">
          <h4>Equipment Status</h4>
          {data.equipment_status.map((eq, i) => (
            <div key={i} className="detected-obj">
              <div className="obj-header">
                <span className="obj-type">{eq.sensor}</span>
                <span className={`sig-badge ${eq.status === 'operational' ? 'low' : eq.status === 'degraded' ? 'medium' : 'high'}`}>{eq.status}</span>
              </div>
              <p className="obj-desc">{eq.details}</p>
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
