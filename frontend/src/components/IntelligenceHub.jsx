import React, { useState } from 'react';
import ImageAnalysis from './intel/ImageAnalysis';
import VideoAnalysis from './intel/VideoAnalysis';
import LiveVideoFeed from './intel/LiveVideoFeed';
import SatelliteAnalysis from './intel/SatelliteAnalysis';
import SensorLogs from './intel/SensorLogs';
import IntelReports from './intel/IntelReports';

const TABS = [
  { id: 'drone-img', label: 'Drone Images', icon: 'IMG' },
  { id: 'video', label: 'Video Analysis', icon: 'VID' },
  { id: 'live-feed', label: 'Live Feed', icon: 'LIVE' },
  { id: 'satellite', label: 'Satellite', icon: 'SAT' },
  { id: 'sensor', label: 'Sensor Logs', icon: 'SEN' },
  { id: 'reports', label: 'Intel Reports', icon: 'RPT' },
];

export default function IntelligenceHub() {
  const [activeTab, setActiveTab] = useState('drone-img');

  return (
    <div className="intel-hub">
      <div className="intel-tabs">
        {TABS.map(t => (
          <button
            key={t.id}
            className={`intel-tab ${activeTab === t.id ? 'active' : ''}`}
            onClick={() => setActiveTab(t.id)}
          >
            <span className="tab-icon">{t.icon}</span>
            <span className="tab-label">{t.label}</span>
          </button>
        ))}
      </div>
      <div className="intel-content">
        {activeTab === 'drone-img' && <ImageAnalysis />}
        {activeTab === 'video' && <VideoAnalysis />}
        {activeTab === 'live-feed' && <LiveVideoFeed />}
        {activeTab === 'satellite' && <SatelliteAnalysis />}
        {activeTab === 'sensor' && <SensorLogs />}
        {activeTab === 'reports' && <IntelReports />}
      </div>
    </div>
  );
}
