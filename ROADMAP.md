# ROADMAP — Smart Poultry Guardian (Ala's part)

**How to use this file.** Each session:
1. Read this file first.
2. Work on the **first unchecked step** only.
3. Run its tests.
4. Tick its box and update DONE.

Steps are in order. A step can start only when the steps and decisions it depends on are done.

**Fixed decisions**
- **Actuator**: one fan only, no heater, no cooling pads. In the cold: minimum ventilation plus alerts. The actuator layer stays extensible.
- **Hardware**: everything is simulated behind the HAL (`edge/spg/controller/hal.py`). Real hardware comes last.
- **Agent levels**:
  - L1: rules. Done. It is the baseline and the fallback.
  - L2: adaptive and predictive.
  - L3: behaviour. At most ±1 stage, never alone, never cools cold birds.
  - RL: optional, later.
- **Comparison**: A vs C by half-day, with the order reversed each day and transitions excluded. A reference thermometer is used for KPIs only.
- **Stack**:
  - Edge: Python, FastAPI + SQLite + Mosquitto.
  - Cloud: Firebase Spark (Firestore, Auth, FCM sent from the edge, no Cloud Functions).
  - App: Flutter + fl_chart.
  - SMS fallback: SIM800L.

---

## 1. DONE

Tests last run on 2026-11-07: `cd edge && .venv/Scripts/python -m pytest -q` → **66 passed** (60 s).

| What | Files | Tests |
|---|---|---|
| Farm, age curve, agent, safety and alarm config | `config/farm.yaml`, `age_curve.yaml`, `agent.yaml`, `safety.yaml`, `alarms.yaml` | `edge/tests/test_climate_config.py` — 8 ✔ |
| MQTT/JSON contract (11 schemas) | `shared/schemas/*.schema.json`, `edge/spg/schemas.py` | Validated in the scenario tests ✔ |
| Psychrometrics and stress index (RH-adjusted felt T, broiler THI) | `edge/spg/climate.py`, `edge/spg/config.py` | `test_climate_config.py` ✔ |
| Hardware abstraction layer (T/RH, actuators, current, mains, SMS). Actuator registry: `fan` is the only kind; other kinds are rejected until they have safety rules. Safety drives every registered fan (1 or 2) | `edge/spg/controller/hal.py`, `controller/safety.py` | `edge/tests/test_actuators.py` — 6 ✔ (Step 1) |
| Safety controller reference (future ESP32 logic): sensor validation, modes MANUAL/AUTO/FALLBACK, hard limits, cold lockout, fan and power supervision, SMS | `edge/spg/controller/safety.py` | `edge/tests/test_safety.py` — 18 ✔ |
| L1 rules agent: stages, hysteresis, dwell, cold and humidity rules | `edge/spg/agent/rules.py` | `edge/tests/test_agent.py` — 12 ✔ |
| Heat, cold and humidity monitor (on/off delays) | `edge/spg/agent/monitor.py` | `test_agent.py` ✔ |
| Events: ISA-18.2 states, flood control, recovery, feedback | `edge/spg/events.py` | `edge/tests/test_events.py` — 7 ✔ |
| Pilot KPIs from logs | `edge/spg/kpi.py` | `test_scenarios.py` ✔ |
| Simulator: house physics, flock and vision, simulated HAL, faults, farmer | `edge/spg/sim/*.py` | — |
| 10 scenarios (winter brooding, warm day, heat wave, fan failure, power cut offline, sensor faults, agent crash, manual override, farm-heater failure at night, cold with no farm heater). Farm heater in the simulator is optional (`house: {farm_heater: none | thermostat}`) and outside our system | `edge/scenarios/*.yaml`, `edge/spg/sim/house.py` | `edge/tests/test_scenarios.py` — 13 ✔ |
| Design docs | `architecture.md`, `docs/architecture.md`, `docs/vision-contract.md`, `design_system.md` | — |
| Placeholders only (no code yet) | `firmware/README.md`, `backend/README.md`, `app/README.md` | — |

---

## 2. NEXT

### [x] Step 1 — Actuator layer + fans-only cleanup (done 2026-11-07)
- **Goal**: make "one fan, extensible" explicit in code.
  - Generic `Actuator` interface, with the fan as the only registered actuator.
  - Remove wording that tells the farmer to "check the heater" from our system. Say "farm heating (outside our system)" instead.
  - In the simulator, the farm heater becomes optional (`farm_heater: none | thermostat`).
- **Files**: `edge/spg/controller/hal.py`, `controller/safety.py`, `agent/monitor.py`, `sim/house.py`, `sim/runner.py`, `config/farm.yaml`, new `edge/scenarios/cold_no_heater.yaml`, new `edge/tests/test_actuators.py`.
- **Tests**:
  - `test_actuators.py`: the fan is registered, an unknown actuator is rejected, and safety only drives registered actuators.
  - `cold_no_heater`: the fan stays at minimum the whole time, and `cold_emergency` is raised with an SMS.
  - All 59 existing tests still pass. **Result: 66 passed.**
- **Depends on**: —

### [ ] Step 2 — Pilot pen model
- **Goal**: config and simulator describe the real pilot (5 chicks in 0.5 m² if D1 = pen): bird heat, pen volume, fan airflow and minimum ventilation.
- **Files**: `config/farm.yaml`, `config/safety.yaml`, `edge/spg/sim/house.py`, `sim/birds.py`, scenario parameters.
- **Tests**: `test_scenarios.py` passes with the pen parameters. A new test checks that the minimum-ventilation airflow is within the pen's limits.
- **Depends on**: Step 1, **D1**, **D2**, **D3**.

### [ ] Step 3 — MQTT runtime
- **Goal**: the edge runtime (agent + monitor + events) runs against Mosquitto with ACLs. A simulated ESP32 process talks over the broker, so all 9 scenarios replay end to end.
- **Files**: `edge/spg/runtime/{bus.py,edge_main.py,esp32_sim_main.py}`, `edge/mosquitto/mosquitto.conf`, `acl`, `edge/tests/test_mqtt_runtime.py`.
- **Tests**:
  - KPIs over MQTT match the in-process KPIs within tolerance for each scenario.
  - The ESP32 falls back to FALLBACK when the agent stops publishing (TTL 120 s).
  - The test is skipped cleanly if no broker is installed.
- **Depends on**: Step 1.

### [ ] Step 4 — Edge storage + API
- **Goal**: ingest everything into SQLite. The FastAPI service serves state, history, events, KPIs, manual commands and event feedback.
- **Files**: `backend/edge_api/{db.py,ingest.py,api.py}`, `backend/tests/test_api.py`, `backend/README.md`.
- **Tests** (FastAPI TestClient on a replayed scenario):
  - History matches the JSONL logs.
  - A manual command reaches the simulated ESP32 and is acknowledged.
  - KPIs are computed from SQLite.
- **Depends on**: Step 3.

### [ ] Step 5 — A/C scheduler + reference thermometer + KPIs per mode
- **Goal**: alternate A and C by half-day, reverse the order each day, mark transitions, and add a reference-T input. KPIs are computed per mode, with transitions excluded and on the reference probe.
- **Files**: `edge/spg/agent/scheduler.py`, `shared/schemas/telemetry.schema.json` (add `t_ref`), `edge/spg/kpi.py`, `edge/tests/test_scheduler.py`, `test_kpi_modes.py`.
- **Tests**:
  - The 14-day schedule is correct (order reversed daily).
  - Transition minutes are excluded.
  - KPIs use `t_ref` when present.
- **Depends on**: Step 4, **D8**.

### [ ] Step 6 — ESP32 safety firmware (native, no hardware)
- **Goal**: port `safety.py` to C++ (PlatformIO). Use the same HAL as C++ interfaces, with simulated drivers. JSON contract over the link chosen in D5.
- **Files**: `firmware/platformio.ini`, `firmware/src/{safety.cpp,hal.h,link.cpp,sms.cpp,main.cpp}`, `firmware/test/test_vectors/`, `edge/tools/export_vectors.py`.
- **Tests**: `pio test -e native` gives 100 % agreement with the Python safety outputs on vectors exported from the 9 scenarios. Watchdog and boot-to-minimum-ventilation are unit-tested.
- **Depends on**: Step 3, **D5**.

### [ ] Step 7 — Firebase bridge
- **Goal**: the edge pushes state, 5-min history and events to Firestore, and sends FCM from the edge (HTTP v1, service account). It listens for manual and ack commands. An outbox holds data while offline. Firestore rules use roles (farmer, team). No Cloud Functions.
- **Files**: `backend/bridge/{firebase_bridge.py,outbox.py}`, `firebase/firestore.rules`, `firebase/firebase.json`, `backend/tests/test_bridge.py`, `firebase/tests/rules.test.js`.
- **Tests** (Firebase emulator):
  - The rules deny writes by non-members.
  - The outbox flushes after an internet cut.
  - The manual round trip works.
  - Alert → FCM latency is logged.
- **Depends on**: Step 4, **D6**.

### [ ] Step 8 — Flutter app (minimal)
- **Goal**: screens for live data, alerts (ack, confirm/reject), manual control with return to AUTO, and history (fl_chart). An "offline since…" banner is shown, and commands are disabled while offline.
- **Files**: `app/` (Flutter project), `app/lib/{screens,models,services}/`, `app/test/`.
- **Tests**:
  - `flutter test`: widget tests pass.
  - Against the emulator: the 3 KPIs from the note (alert → phone latency, manual → auto, network cut → fans keep running) are measured and recorded here.
- **Depends on**: Step 7.

### [ ] Step 9 — L2 adaptive and predictive agent
- **Goal**: a first-order or ARX model of felt-T response to fan %, recent trend and outdoor T. It is refitted daily from the SQLite logs and predicts 5–10 min ahead to change stage earlier. L1 stays as the fallback.
- **Files**: `edge/spg/agent/l2_model.py`, `agent/l2.py`, `config/agent.yaml`, `edge/tests/test_l2.py`.
- **Tests**:
  - The fit recovers the simulator's parameters.
  - On simulator replay, L2 matches or beats L1 on time-in-band with no more stage changes per hour.
  - If the fit is bad or data is missing, it falls back to L1.
- **Depends on**: Steps 2, 4, **D8**.

### [ ] Step 10 — Vision integration (shadow mode)
- **Goal**: consume Ahmed's vision messages (huddling, at walls, panting, quality), handle staleness and the image-quality gate. The L3 output is logged but **not applied**.
- **Files**: `docs/vision-contract.md` (agreed version), `shared/schemas/vision.schema.json`, `edge/spg/agent/vision_ingest.py`, `edge/tests/test_vision_ingest.py`.
- **Tests**:
  - Stale data (> 60 s) is ignored.
  - Bad quality suppresses the indices.
  - Shadow decisions are logged without changing the fan.
  - The test runs on simulator vision and on one of Ahmed's recorded clips.
- **Depends on**: Step 4, **D7**, Ahmed's publisher.

### [ ] Step 11 — L3 behaviour agent (mode C active)
- **Goal**: vision indices are cross-checked with T/RH. The agent gives at most ±1 stage around L1/L2, never acts on behaviour alone, and never adds ventilation when birds are cold. It is active only in C half-days.
- **Files**: `edge/spg/agent/l3.py`, `config/agent.yaml`, new scenarios `heat_panting.yaml`, `false_panting.yaml`, `huddle_cold.yaml`, `edge/tests/test_l3.py`.
- **Tests**:
  - Property test: |L3 − base| ≤ 1 stage.
  - No +1 stage when T is below the band.
  - Behaviour without T confirmation produces only an observation event.
  - The 3 new scenarios pass.
- **Depends on**: Steps 5, 10, **D9** (thresholds fixed before trials).

### [ ] Step 12 — Real hardware bring-up (Gate 1)
- **Goal**: replace the simulated HAL with real drivers (SHT31/DHT22, PWM fan + tachometer, ACS712, PC817, SIM800L) and prove safety on the bench before the chicks arrive.
- **Files**: `firmware/src/drivers/*.cpp`, `firmware/README.md` (wiring), `docs/bench_gate1.md` (results).
- **Tests** (on the bench, results recorded with n):
  - Simulated power cuts are all detected, with the SMS delay recorded.
  - A blocked fan triggers an SMS.
  - Unplugging the probe or the Pi makes the system fall back to mode A.
  - Boot goes to minimum ventilation.
- **Depends on**: Step 6, **D3**, **D4**, **D10**, parts bought.

### [ ] Step 13 (optional) — RL agent in the simulator
- **Goal**: train an RL policy in the simulator, behind the safety layer, and compare it with L1.
- **Files**: `edge/spg/agent/rl/`, `edge/tests/test_rl_safety.py`.
- **Tests**: the safety layer clamps every RL action. RL vs L1 KPIs are reported on all scenarios.
- **Depends on**: Steps 2, 9.

---

## 3. Decisions to take

| # | Decision | Blocks | Needed by |
|---|---|---|---|
| D1 | Pilot size: 5-chick pen (note) or 300 birds (`config/farm.yaml`) | Step 2, then 9 and 13 | Before Step 2 |
| D2 | How the chicks are heated (farm heater? none?) — the system has no heater | Step 2 (simulator), and the start of the pilot | Before Step 2, and before the chicks arrive |
| D3 | Fan type: 12 V DC 4-wire PWM, or AC with relay | Steps 2 and 12 | Before Step 2 |
| D4 | Edge board: Raspberry Pi 4 (2 GB), or a laptop for vision | Steps 10 and 12 | Before Step 10 |
| D5 | ESP32 ↔ edge link: wired UART, or Wi-Fi MQTT | Step 6 | Before Step 6 |
| D6 | Firebase project owner, users and roles, SMS recipients | Steps 7 and 8 | Before Step 7 |
| D7 | Vision contract with Ahmed: indices, rate, quality flag | Steps 10 and 11 | Before Step 10 |
| D8 | Reference thermometer model, and outdoor-T source | Steps 5 and 9 | Before Step 5 |
| D9 | Target-band tolerance and A/C success thresholds (fixed **before** trials) | Step 11, and the closed-loop pilot | Before Step 11 |
| D10 | GSM coverage at the farm: 2G (SIM800L) or 4G (A7670E) | Step 12 | Before ordering parts |
