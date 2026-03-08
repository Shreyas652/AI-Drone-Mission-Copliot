import React, { useEffect, useRef, useState, useCallback } from 'react';
import Header from './components/Header';
import DroneList from './components/DroneList';
import MapView from './components/MapView';
import RiskPanel from './components/RiskPanel';
import IntelligenceHub from './components/IntelligenceHub';
import KnowledgeBase from './components/KnowledgeBase';
import AgentDashboard from './components/AgentDashboard';
import MissionPlanner from './components/MissionPlanner';
import MCPPanel from './components/MCPPanel';
import MultiAgentDashboard from './components/MultiAgentDashboard';
import CommandCenter from './components/CommandCenter';
import GuidedDemo from './components/GuidedDemo';
import ErrorBoundary from './components/ErrorBoundary';
import { fetchDroneStatus, quickRiskAssessment, createTelemetryWebSocket, getMissionPDFUrl } from './api';

export default function App() {
  const [view, setView] = useState('planner');
  // views: planner | operations | intelligence | knowledge | agent | mcp | multi-agent | demo
  const [drones, setDrones] = useState([]);
  const [selectedDrone, setSelectedDrone] = useState(null);
  const [riskData, setRiskData] = useState(null);
  const [radarZones, setRadarZones] = useState([]);
  const [loading, setLoading] = useState(false);
  const wsRef = useRef(null);

  // Poll drone status
  useEffect(() => {
    const poll = async () => {
      try {
        const data = await fetchDroneStatus();
        setDrones(data.drones || []);
      } catch {
        // Backend not running — use simulated data
        setDrones(prev => prev.length ? prev : generateSimDrones());
      }
    };
    poll();
    const interval = setInterval(poll, 3000);
    return () => clearInterval(interval);
  }, []);

  // WebSocket for real-time telemetry
  useEffect(() => {
    try {
      wsRef.current = createTelemetryWebSocket((record) => {
        setDrones(prev => {
          const idx = prev.findIndex(d => d.drone_id === record.drone_id);
          if (idx >= 0) {
            const updated = [...prev];
            updated[idx] = record;
            return updated;
          }
          return [...prev, record];
        });
      });
    } catch { /* backend may not be running */ }
    return () => wsRef.current?.close();
  }, []);

  // Auto-select first drone
  useEffect(() => {
    if (!selectedDrone && drones.length > 0) {
      setSelectedDrone(drones[0].drone_id);
    }
  }, [drones, selectedDrone]);

  // Run risk assessment when a drone is selected
  const runRiskAssessment = useCallback(async (drone) => {
    setLoading(true);
    try {
      const result = await quickRiskAssessment({
        lat: drone.lat,
        lon: drone.lon,
        altitude: drone.altitude,
        speed: drone.speed,
        battery: drone.battery,
        drone_id: drone.drone_id,
      });
      setRiskData(result);
      setRadarZones(result.radar_zones || []);
    } catch {
      // Generate simulated risk when backend is down
      setRiskData(generateSimRisk(drone));
      setRadarZones(generateSimRadar(drone));
    }
    setLoading(false);
  }, []);

  // Only run risk assessment when selection changes, not on every telemetry tick
  useEffect(() => {
    const drone = drones.find(d => d.drone_id === selectedDrone);
    if (drone) runRiskAssessment(drone);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedDrone]);

  const activeDrone = drones.find(d => d.drone_id === selectedDrone);

  return (
    <div className={`app ${view !== 'operations' ? 'intel-view' : ''}`}>
      <Header droneCount={drones.length} view={view} onViewChange={setView} />
      <ErrorBoundary>
      {view === 'planner' ? (
        <MissionPlanner />
      ) : view === 'operations' ? (
        <>
          <DroneList
            drones={drones}
            selected={selectedDrone}
            onSelect={setSelectedDrone}
          />
          <MapView
            drones={drones}
            selectedDrone={selectedDrone}
            radarZones={radarZones}
          />
          <RiskPanel
            drone={activeDrone}
            riskData={riskData}
            loading={loading}
            onAnalyze={() => activeDrone && runRiskAssessment(activeDrone)}
            onDownloadPDF={() => window.open(getMissionPDFUrl(), '_blank')}
          />
        </>
      ) : view === 'intelligence' ? (
        <IntelligenceHub />
      ) : view === 'agent' ? (
        <AgentDashboard />
      ) : view === 'mcp' ? (
        <MCPPanel />
      ) : view === 'multi-agent' ? (
        <MultiAgentDashboard />
      ) : view === 'command' ? (
        <CommandCenter />
      ) : view === 'demo' ? (
        <GuidedDemo />
      ) : (
        <KnowledgeBase />
      )}
      </ErrorBoundary>
    </div>
  );
}

// --- Fallback simulation when backend is not running ---

function generateSimDrones() {
  return [
    { drone_id: 'UAV-A1B2C3', lat: 33.48, lon: -112.04, altitude: 320, speed: 55, heading: 45, battery: 82, status: 'active', anomalies: [] },
    { drone_id: 'UAV-D4E5F6', lat: 33.52, lon: -111.97, altitude: 410, speed: 38, heading: 190, battery: 64, status: 'active', anomalies: [] },
    { drone_id: 'UAV-G7H8I9', lat: 33.44, lon: -112.02, altitude: 180, speed: 72, heading: 310, battery: 23, status: 'active', anomalies: ['CRITICAL_BATTERY'] },
  ];
}

function generateSimRisk(drone) {
  const score = Math.round(30 + Math.random() * 40);
  return {
    risk: {
      risk_score: score,
      risk_level: score > 60 ? 'high' : score > 35 ? 'medium' : 'low',
      mission_success_probability: 100 - score,
      breakdown: {
        weather: Math.round(Math.random() * 60),
        terrain: Math.round(Math.random() * 50),
        battery: drone.battery < 30 ? 80 : Math.round(Math.random() * 30),
        radar: Math.round(Math.random() * 70),
        communication: Math.round(Math.random() * 40),
      },
      threat_factors: [
        'Moderate crosswinds detected',
        'Radar coverage in adjacent sector',
        'Communication signal degrading',
      ],
    },
  };
}

function generateSimRadar(drone) {
  return [
    { zone_id: 'RADAR-01', lat: drone.lat + 0.03, lon: drone.lon - 0.02, radius_km: 3, threat_level: 'high', type: 'SAM' },
    { zone_id: 'RADAR-02', lat: drone.lat - 0.05, lon: drone.lon + 0.04, radius_km: 5, threat_level: 'medium', type: 'radar' },
    { zone_id: 'RADAR-03', lat: drone.lat + 0.06, lon: drone.lon + 0.03, radius_km: 2, threat_level: 'low', type: 'EW_jammer' },
  ];
}
