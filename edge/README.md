# edge: agent, safety controller reference, simulator, KPIs

Python 3.10+. Everything runs on a simulated clock and needs no hardware. The MQTT runtime
(`spg/runtime/`) runs the same components over Mosquitto; its tests skip if Mosquitto is missing.

```bash
cd edge
py -3.11 -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev,mqtt]" # Linux/macOS: .venv/bin/python

.venv/Scripts/python -m pytest -q                     # ~17 min; MQTT tests need Mosquitto
SPG_MQTT_ALL=1 .venv/Scripts/python -m pytest -q      # + all 10 scenario replays over MQTT (~10 min more)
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
| `spg/runtime/bus.py` | bus interface: in-memory broker (tests) and paho-mqtt client (Mosquitto) |
| `spg/runtime/edge_main.py` | edge runtime on the bus: agent, monitor, events, heartbeat, alarm acks |
| `spg/runtime/esp32_sim_main.py` | simulated world on the bus: house + ESP32 controller + camera + farmer |
| `spg/runtime/serial_link.py` | UART framing (`<json>*CRC16`) + serial ↔ MQTT bridge for the ESP32 (D5) |
| `spg/runtime/replay.py` | replay a scenario over the in-memory bus or Mosquitto, with KPIs |
| `spg/multicam/` | multi-camera fusion: floor map, one id per bird, crowds across blind spots (`docs/multi-camera.md`) |
| `spg/runtime/fusion_main.py` | fusion service on the bus: `vision/cam/+` in, zone `vision` and `vision/map` out |
| `spg/sim/multicam.py` | simulated cameras with blind spots; `python -m spg.sim.multicam` runs the demo |

Scenarios (`scenarios/*.yaml`): winter brooding, warm-day regulation, heat wave (stress test),
fan failure, power cut with internet down, sensor faults, agent/edge crash, manual override,
farm-heater failure at night, cold with no farm heater (`house: {farm_heater: none}`). Faults: `fan_failure`, `power_cut`, `internet_down`, `edge_down`,
`agent_crash`, `heater_failure`, `gsm_down`, `tach_dead`,
`sensor_{dropout,stuck,spike,drift}`. Optional `battery: {start_v, drain_v_per_h, fan_sag_v}` adds the 3S pack voltage (battery-only pilot), for `battery_low` and `battery_critical`.

## MQTT runtime (Mosquitto)

Topics: `docs/architecture.md` §3, plus `farm/{id}/notify` (edge → bridge, push notifications).
Broker config and ACLs: `mosquitto/` (one user per device: `esp32-z1`, `edge`, `vision`, `bridge`;
`sim` only for development). Install Mosquitto (`winget install EclipseFoundation.Mosquitto`),
create `mosquitto/passwd` as described in `mosquitto/mosquitto.conf`, then:

```bash
cd mosquitto && mosquitto -c mosquitto.conf -v                       # terminal 1
.venv/Scripts/python -m spg.runtime.edge_main --sim-clock --password <edge pw>        # terminal 2
.venv/Scripts/python -m spg.runtime.esp32_sim_main scenarios/fan_failure.yaml \
    --esp32-password <esp32 pw> --sim-password <sim pw>              # terminal 3
```

`--sim-clock` makes the edge follow the simulator's clock (`sim/clock` / `sim/clock_ack`, lockstep),
so a 24 h scenario replays in about a minute. Without it the edge runs on the wall clock.
