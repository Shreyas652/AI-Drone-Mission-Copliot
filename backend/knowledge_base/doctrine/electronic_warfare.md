# Electronic Warfare Doctrine for UAS Operations

## EW Threat Environment Classification

### PERMISSIVE (GREEN)
- No detected jamming or spoofing.
- GPS signal strength nominal (>40 dB-Hz).
- All communication links functional with normal signal-to-noise ratio.
- Standard operating procedures apply. Maintain passive EW monitoring.

### CONTESTED (AMBER)
- Intermittent GPS degradation or satellite link noise.
- Possible radar warning receiver (RWR) activations indicating search radar illumination.
- Comms may experience increased latency or packet loss.
- Actions: Switch to backup navigation (INS/visual), increase telemetry reporting rate, prepare for lost-link procedures.

### DENIED (RED)
- Active GPS jamming confirmed (complete signal loss or position drift > 500m from INS reference).
- Multiple communication links degraded or lost.
- Active radar tracking confirmed (continuous RWR activation at specific frequency).
- Actions: Execute pre-planned autonomous route, switch to INS navigation, reduce altitude for terrain masking, prepare for emergency recovery.

## Common EW Signatures

### GPS Jamming
- **R-330Zh Zhitel**: Jams GPS L1/L2 at 25-30 km range. Signature: gradual position drift starting at operational boundary, increasing to 500m+ error at 15 km range.
- **R-330M1P Diabazol**: Broadband satellite communications jammer. Range 20 km. Also disrupts GPS. Signature: simultaneous loss of GPS AND satellite data link.
- **RP-377LA Lorandit**: Tactical GPS jammer, vehicle-mounted. Range 10 km. Signature: localized GPS denial in small area (1-2 km radius).

### Radar Threats
- **P-18 Spoon Rest**: VHF-band early warning radar. Range 250 km for medium-altitude targets, 160 km for low-altitude. PRF 300-375 Hz. Can detect even small drones at medium altitude. Countermeasures: fly below radar horizon, exploit terrain masking.
- **1L13 Nebo-SV**: VHF phased array. Specifically designed to detect stealth aircraft and small drones. Range 300 km. Very difficult to evade except by terrain masking.
- **76N6 Clam Shell**: Low-altitude detection radar. Specifically designed to fill gaps in SAM system coverage at low altitudes. Range 110 km for targets at 60m altitude.

### Communications Jamming
- **R-934UM**: Tactical communications jammer targeting VHF/UHF bands (30-500 MHz). Range 30 km. Signature: noise across command link frequencies.
- **RB-301B Borisoglebsk-2**: Integrated EW system combining direction-finding, jamming, and signal intelligence. Can locate and jam specific transmitters.

## EW Countermeasures for UAS

### Navigation Fallbacks
1. **INS Dead Reckoning**: Use inertial navigation when GPS is denied. Accuracy degrades at ~1 km/hour of flight. Acceptable for short-duration missions.
2. **Visual Navigation**: Use optical flow and landmark recognition. Requires pre-loaded reference imagery. Effective in clear weather over distinctive terrain.
3. **Celestial Navigation**: Available for high-altitude platforms. Uses star tracker for position fix. Not applicable to small tactical UAS.

### Communication Resilience
1. **Frequency Hopping**: Rapidly switch across wide frequency band (typically 256+ frequencies per second). Effective against narrowband jammers.
2. **Spread Spectrum**: Low probability of intercept/detection. Harder to jam but reduced data rate.
3. **Burst Transmission**: Buffer data and transmit in short high-power bursts. Reduces jamming window.
4. **Autonomous Operation**: Pre-program mission plan so UAS can continue without command link. Include trigger points for autonomous decisions.

### Radar Countermeasures
1. **Terrain Masking**: Most effective and simplest. Keep terrain features between UAS and radar. Requires accurate terrain database.
2. **Altitude Management**: Fly below radar horizon. For a radar at 30m height, radar horizon at target altitude of 50m is approximately 20 km.
3. **Speed Reduction**: Some radar systems filter slow-moving targets. Reducing speed to match wind speed can reduce radar cross-section in Doppler processing.
4. **Radar Warning**: Equip UAS with miniature RWR to detect when illuminated. Use to trigger evasive routing.
