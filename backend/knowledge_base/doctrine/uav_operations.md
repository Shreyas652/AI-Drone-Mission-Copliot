# UAV Operations Doctrine — Joint Publication 3-30 (Air Operations)

## Unmanned Aerial System (UAS) Employment Principles

### Mission Planning
- All UAS missions require a formal risk assessment (Operational Risk Management — ORM) before launch.
- Mission planning must account for: weather minimums, airspace deconfliction, communication link budget, fuel/battery endurance with 20% reserve, and recovery options.
- The mission commander must approve any deviation from the planned route that increases exposure to known threats.

### Altitude Management
- Low altitude (below 500 ft AGL): Provides terrain masking against radar but increases collision risk and degrades sensor performance. Recommended when operating within 5 km of known air defense sites.
- Medium altitude (500-5000 ft AGL): Standard ISR collection altitude. Provides good sensor resolution while maintaining standoff from small arms. Vulnerable to MANPADS (Man-Portable Air Defense Systems) at this altitude band.
- High altitude (above 5000 ft AGL): Reduces most ground-based threats but increases detection by search radars and degrades EO/IR sensor resolution unless using telephoto optics.

### Threat Avoidance
- When operating near known SA-2 (Fan Song) sites, maintain minimum 40 km standoff or operate below radar horizon using terrain masking.
- SA-8 (Gecko/Land Roll) is a mobile short-range system with engagement envelope 1.5-12 km range, 25-6000m altitude. Its radar operates at X-band (8-12 GHz) with PRF 3000 Hz.
- SA-11 (Buk/Fire Dome) has engagement range 3-25 km, altitude 15m-22000m. Semi-active radar homing. The firing battery deploys in a characteristic triangle formation with the TELAR vehicles.
- When compound threats are detected (radar + EW jamming), assume coordinated air defense and treat as high-threat environment regardless of individual system threat levels.

### Battery/Fuel Management
- Critical battery threshold: 25% remaining. At this level, the UAS must initiate RTB (Return to Base) immediately.
- Warning threshold: 40% remaining. Limit mission scope to current area, no further penetration into threat zones.
- Always calculate battery needed for egress including headwind component and altitude changes. Rule of thumb: add 15% to calculated RTB fuel for wind uncertainty.
- If battery drops below 15% and UAS is more than 5 km from recovery point, initiate emergency landing procedures.

### Communication Link
- Primary link: C-band (4-8 GHz) line-of-sight data link, range 150-200 km depending on altitude.
- Backup link: Ku-band satellite relay for beyond-line-of-sight (BLOS) operations.
- Lost-link procedures: If communication is lost for more than 30 seconds, the UAS executes pre-programmed lost-link profile (typically: orbit current position for 5 minutes, then RTB on pre-planned route).
- GPS jamming indicators: Navigation solution degradation, position drift, altitude jumps. Russian R-330Zh Zhitel systems can jam GPS at 25-30 km range.
