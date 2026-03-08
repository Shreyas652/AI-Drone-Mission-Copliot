import React from 'react';

export default function DroneList({ drones, selected, onSelect }) {
  return (
    <div className="panel">
      <div className="panel-header">Drone Fleet Status</div>
      {drones.length === 0 && (
        <div className="drone-empty-hint">
          No drones detected. Waiting for telemetry...
        </div>
      )}
      {drones.map(drone => {
        const batteryColor =
          drone.battery > 60 ? 'var(--success)' :
          drone.battery > 30 ? 'var(--warning)' : 'var(--danger)';

        return (
          <div
            key={drone.drone_id}
            className={`drone-card${selected === drone.drone_id ? ' active' : ''}`}
            onClick={() => onSelect(drone.drone_id)}
          >
            <div className="drone-id">
              {drone.drone_id}
              <span className={`drone-status-tag ${drone.status === 'active' ? 'active' : 'inactive'}`}>
                {drone.status === 'active' ? 'ACTIVE' : (drone.status || '').toUpperCase()}
              </span>
            </div>
            <div className="drone-meta">
              <span>LAT: {drone.lat?.toFixed(4)}</span>
              <span>LON: {drone.lon?.toFixed(4)}</span>
              <span>ALT: {drone.altitude?.toFixed(0)}m</span>
              <span>SPD: {drone.speed?.toFixed(0)} km/h</span>
              <span>HDG: {drone.heading?.toFixed(0)}deg</span>
              <span>BAT: {drone.battery?.toFixed(0)}%</span>
            </div>
            <div className="battery-bar">
              <div
                className="battery-fill"
                style={{ width: `${drone.battery}%`, background: batteryColor }}
              />
            </div>
            {drone.anomalies && drone.anomalies.length > 0 && (
              <div className="anomaly-tags">
                {drone.anomalies.map((a, i) => (
                  <span key={i} className="anomaly-tag">{a}</span>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
