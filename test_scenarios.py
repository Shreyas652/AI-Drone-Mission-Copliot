import httpx

r1 = httpx.post('http://localhost:8000/api/missions/scenarios/simulate', json={
    'context': {
        'name': 'CONTESTED-ISR', 'drone_id': 'UAV-01',
        'altitude': 350, 'battery': 38, 'speed': 65, 'priority': 'high',
        'origin': {'lat': 33.45, 'lon': -112.07},
        'destination': {'lat': 33.55, 'lon': -111.95},
    },
    'num_scenarios': 3,
}, timeout=15.0)

r2 = httpx.post('http://localhost:8000/api/missions/scenarios/simulate', json={
    'context': {
        'name': 'EMERGENCY-RTB', 'drone_id': 'UAV-02',
        'altitude': 200, 'battery': 22, 'speed': 40, 'priority': 'critical',
        'origin': {'lat': 33.52, 'lon': -111.98},
        'destination': {'lat': 33.44, 'lon': -112.06},
    },
    'num_scenarios': 3,
}, timeout=15.0)

r3 = httpx.post('http://localhost:8000/api/missions/scenarios/simulate', json={
    'context': {
        'name': 'ROUTINE-PATROL', 'drone_id': 'UAV-05',
        'altitude': 400, 'battery': 92, 'speed': 45, 'priority': 'low',
        'origin': {'lat': 33.46, 'lon': -112.03},
        'destination': {'lat': 33.50, 'lon': -112.00},
    },
    'num_scenarios': 3,
}, timeout=15.0)

for label, r in [("CONTESTED ISR (bat=38 spd=65 alt=350 HIGH)", r1),
                 ("EMERGENCY RTB (bat=22 spd=40 alt=200 CRITICAL)", r2),
                 ("ROUTINE PATROL (bat=92 spd=45 alt=400 LOW)", r3)]:
    d = r.json()
    sim = d.get('simulation', d)
    print(f"=== {label} ===")
    for s in sim.get('scenarios', []):
        print(f"  {s['name']}: Risk={s['risk_score']}%  Success={s['success_probability']}%")
    print(f"  Recommended: {sim.get('recommended_scenario')}")
    print(f"  Source: {sim.get('source', 'unknown')}")
    print()
