# edge: agent, safety controller reference, simulator, KPIs

Python 3.10+. Everything runs on a simulated clock; no hardware and no MQTT broker needed yet.

```bash
cd edge
py -3.11 -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"      # Linux/macOS: .venv/bin/python

.venv/Scripts/python -m pytest -q                     # 66 tests, ~1 min
.venv/Scripts/python -m spg.sim.run scenarios/warm_day_regulation.yaml
.venv/Scripts/python -m spg.sim.run scenarios/*.yaml --no-save
```

Each run writes `runs/<scenario>-<time>/` at the repo root: `telemetry.jsonl`, `decisions.jsonl`
(every agent decision with its reasons), `events.json` (final Event records),
`event_updates.jsonl`, `notifications.jsonl`, `sms.jsonl`, `alarms.jsonl`, `vision.jsonl`,
and `kpi.json`.

| Module | Role |
|---|---|
| `spg/config.py` | loads `../config/*.yaml`, age curve interpolation |
| `spg/climate.py` | psychrometrics, stress index (RH-adjusted felt T, or broiler THI) |
| `spg/controller/hal.py` | hardware interfaces: T/RH sensor, actuators (fan only), current, mains, SMS |
| `spg/controller/safety.py` | ESP32 logic: validation, modes, limits, supervision, alarms, SMS |
| `spg/agent/rules.py` | L1 agent: stages with hysteresis, dwell, cold/humidity rules |
| `spg/agent/monitor.py` | heat/cold/humidity conditions with on/off delays |
| `spg/events.py` | Event records, ISA-18.2 states, flood control, recovery, feedback |
| `spg/kpi.py` | pilot KPIs from logs |
| `spg/schemas.py` | validation against `../shared/schemas` |
| `spg/sim/` | house physics, flock/vision, simulated HAL, faults, farmer, runner |

Scenarios (`scenarios/*.yaml`): winter brooding, warm-day regulation, heat wave (stress test),
fan failure, power cut with internet down, sensor faults, agent/edge crash, manual override,
farm-heater failure at night, cold with no farm heater (`house: {farm_heater: none}`). Faults: `fan_failure`, `power_cut`, `internet_down`, `edge_down`,
`agent_crash`, `heater_failure`, `gsm_down`, `current_sensor_dead`,
`sensor_{dropout,stuck,spike,drift}`.
