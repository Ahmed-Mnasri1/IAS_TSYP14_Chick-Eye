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

## 0. Handoff (read this first; state on 2026-11-09)

**Where we are.** Steps 1, 3, 4, 5, 6, 7 are done and on branch `ala`, which `main` does not have yet (no pull request opened). **Step 8 (Flutter app) is done on the emulator and not committed yet; the real-project checks below still need a phone.** Next steps are blocked by decisions: Step 2 by D1, D2, D3 (and Step 9 by Step 2); Step 10 by D4, D7 and Ahmed's publisher.

**Firebase, project `smart-poultry-guardian` (Spark)**

| Item | Status | How we know |
|---|---|---|
| Service-account key at `secrets/firebase-key.json` | **Done**, git-ignored | `check_key` passed |
| Firestore database exists and the key can read it | **Done** | `check_key` passed |
| `farms/zaghouan-01` with `members` | **Done**: 2 members | `check_key` counts them; the role values were not read |
| Security rules deployed to the real project | **Done** 2026-11-09, `firebase/firestore.rules` as committed | `firebase deploy` reported "released rules" |
| `firebase login` on this PC | **Done** 2026-11-09 | `firebase login:list` |
| Email/Password sign-in enabled | Not verified (console step given to Ala) | Check in the console |
| FCM API (V1) enabled | Not verified (console step given to Ala) | Check in the console |
| Database mode and location | Not verified; the location cannot be changed later | Check in the console |
| Android app registered | **Done** 2026-11-09: `tn.tsyp.spg_guardian` | `flutterfire configure` reported it; debug APK builds with this config |
| App accounts match `members` | Not verified: each person's Firebase Auth UID must be a key in `farms/zaghouan-01.members`, with role `farmer` or `team` | Sign in on a phone |
| Real push to a phone | **Never tested**: `FcmMessenger` has not sent a real message, and the app's token registration has never run | Needs a phone |

Deploy the rules, only after Ala's go-ahead: `cd firebase; npx firebase deploy --only firestore:rules --project smart-poultry-guardian`. The default project in `firebase/.firebaserc` stays `demo-spg`, so nothing reaches production by accident. Tests always use the emulator.

Check the key at any time (prints no key material): `edge/.venv/Scripts/python -m bridge.check_key`. Never read, print or commit `secrets/`.

**Flutter status.** Flutter 3.47.9 at `C:\src\flutter`, Android SDK at `C:\Android\Sdk`, NDK 28.2 installed. No phone is connected and no Android virtual device exists. Visual Studio is absent, so there is no Windows desktop target: the emulator test runs in Chrome. To install SDK packages use `android.exe --sdk=C:\Android\Sdk sdk install "ndk/<version>"`: the `sdkmanager` wrapper breaks on `;` in package names.

**Open questions**

| Question | Owner | Blocks |
|---|---|---|
| D1 pilot size, D2 how the chicks are heated, D3 fan type | Ala, partner | Step 2 |
| D4 edge board (Pi 4 2 GB or laptop for vision) | Ala | Steps 10, 12 |
| D7 vision contract with Ahmed | Ala, Ahmed | Steps 10, 11 |
| D8 DS18B20 probes: **proposed**, confirm when parts are bought | Ala | Step 9, Step 12 |
| D9 tolerance and A/C success thresholds, real trial dates (`comparison.enabled` is false) | Ala, partner | Step 11, pilot |
| D10 GSM coverage (2G or 4G) | Ala | Step 12, buying parts |
| Merge `ala` into `main`? | Ala | Nothing technical |
| `IAS_TSYP14/` is a stray nested clone, never committed: keep or delete? | Ala | Nothing; do not `git add` it |

**To remember**
- ESP32 target never compiled (`pio run -e esp32dev`, large download): do it before Step 12. `firmware/src/main.cpp` still has stub drivers.
- Before Step 12: real SMS numbers come from `config/secrets.local.yaml`, and `export_firmware_config.py` must stop writing recipients into its committed header. Everyone is texted at once (decided).
- The chicks need a heat source: this is P9 in `design_system.md` and must be settled with the partner before they arrive.
- `config/farm.yaml` still says 300 birds until D1.

**This PC**
- Python: use `edge/.venv/Scripts/python` (the system `py`/`python` launcher is broken). `backend` is installed in the same venv.
- Native firmware tests need MSYS2 `ucrt64/bin` (`C:/msys64/ucrt64/bin`) on PATH, and `edge/tools/export_vectors.py` run first (the output is git-ignored).
- MQTT tests start their own broker. Mosquitto also runs as a Windows service: never kill `mosquitto.exe` by name.
- Firestore emulator port 8085, needs Java (installed).
- PlatformIO and `firebase-admin` are in the venv; Firebase tools are in `firebase/node_modules` (`npm install` if missing).

---

## 1. DONE

All passing. Edge and firmware last run on 2026-11-08 (no edge or firmware code changed since); the rest on 2026-11-09:
- `cd edge && .venv/Scripts/python -m pytest -q` -> **131 passed** (5 min). `SPG_MQTT_ALL=1` adds the replays of all 11 scenarios over Mosquitto (139 passed, 13 min; last full run was just before the project-id commit).
- `cd backend && ../edge/.venv/Scripts/python -m pytest -q` -> **56 passed, 4 skipped** (the 4 need the emulator).
- `cd firebase && npm test` -> **7 passed** (security rules). `npm run test:bridge` -> **4 passed** (bridge on the emulator). `npm run test:app` -> **passed** (real app in Chrome, 6 min, needs `CHROMEDRIVER`, see `app/README.md`).
- `cd app && flutter test` -> **51 passed**.
- `cd firmware && pio test -e native` (after `edge/tools/export_vectors.py`) -> **32 passed**.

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
| MQTT runtime: bus interface (in-memory broker + paho-mqtt), edge runtime (agent, monitor, events, heartbeat, alarm acks, `notify` topic for pushes), simulated world (house + ESP32 + camera + farmer) in lockstep with the edge (`sim/clock`), ESP32 alarm outbox + re-send on edge reconnect, replay harness | `edge/spg/runtime/{topics,bus,edge_main,esp32_sim_main,replay}.py` | `edge/tests/test_runtime_local.py` — 17 ✔ (10 scenarios match in-process KPIs) (Step 3) |
| Mosquitto config + ACLs, one user per device (`esp32-z1`, `edge`, `vision`, `bridge`; `sim` dev only) | `edge/mosquitto/{mosquitto.conf,acl}` | `edge/tests/test_mqtt_runtime.py` — 4 ACL/auth + 3 replays ✔ by default, 10 replays with `SPG_MQTT_ALL=1` (Step 3) |
| Edge storage + local API: SQLite store (WAL), ingest of every farm topic (`edge` user), FastAPI with bearer token: state, history (raw/bucketed), events, KPIs from SQLite, manual commands and feedback published as `bridge` | `backend/edge_api/{db,ingest,api,main}.py` | `backend/tests/test_api.py` — 20 ✔ (Step 4) |
| A vs C trial schedule: half-days from 08:00/20:00 local (UTC+1), order reversed daily, transition excluded only where the mode really changes. Labels decisions (`ac_mode`, `ac_period`, `ac_transition`). Config placeholder, disabled | `edge/spg/agent/scheduler.py`, `config/agent.yaml` (`comparison`) | `edge/tests/test_scheduler.py` — 13 ✔ (Step 5) |
| Optional KPI probes (proposed D8: DS18B20): `t_ref_c` (chick level) and `t_out_c` (outdoor) in telemetry, null when absent or invalid (85.0 C reset value rejected), never used to regulate. KPIs use `t_ref_c` when present and report the source. Per-mode KPIs with per-half-day lines and outdoor T. API: `GET /zones/{z}/kpis?by_mode=true` | `controller/hal.py`, `controller/safety.py`, `kpi.py`, `sim/hal_sim.py`, `scenarios/ac_comparison.yaml`, `shared/schemas/{telemetry,decision}.schema.json`, `backend/edge_api/api.py` | `edge/tests/test_kpi_modes.py` — 11 ✔, `backend/tests/test_api.py` +2 (Step 5) |
| ESP32 safety firmware (C++, PlatformIO): 1:1 port of `safety.py`, config + age curve from generated JSON, HAL, UART framing with CRC16 (D5), `Node` (dispatch, ticks, telemetry, heartbeat clock sync, alarm outbox), boot to min ventilation, loop + hardware watchdog. `main.cpp` with stub drivers (not compiled for ESP32 yet) | `firmware/lib/spg_safety/src/*`, `firmware/src/main.cpp`, `firmware/platformio.ini`, `edge/tools/{export_vectors,export_firmware_config}.py` | `firmware/test/*` — 32 native ✔ (11 scenarios agree tick by tick with Python); `edge/tests/test_firmware_config.py` ✔ (Step 6) |
| Serial ↔ MQTT bridge on the Pi (D5): same framing and golden values as the firmware, speaks as `esp32-z1` | `edge/spg/runtime/serial_link.py` | `edge/tests/test_serial_link.py` — 13 ✔ (Step 6) |
| Firebase bridge (emulator only, `demo-spg`): state about 1/min, 5-min history, events, FCM pushes with alert → FCM latency log, durable outbox, commands from Firestore with a role check, 60 s expiry, `applied`/`clamped` only on telemetry confirmation, `bridge/status` to the edge | `backend/bridge/{firebase_bridge,outbox,cloud,main}.py`, `config/farm.yaml` (`cloud`), `spg/runtime/{topics,edge_main}.py`, `edge/mosquitto/acl` | `backend/tests/test_bridge.py` — 27 ✔, `test_bridge_emulator.py` — 4 ✔ (Step 7) |
| Firestore security rules: farmer and team roles, immutable validated commands, no client write to farm data | `firebase/firestore.rules`, `firebase/firebase.json` | `firebase/tests/rules.test.js` — 7 ✔ (Step 7) |
| Design docs | `architecture.md`, `docs/architecture.md`, `docs/vision-contract.md`, `design_system.md` | — |
| Flutter app: live, alerts (ack, confirm/false alarm), manual and back to automatic, history; offline banner; commands online-only; delivery report for the alert → phone KPI; FCM token registration | `app/lib/{screens,models,services,widgets}/`, `backend/tests/app_e2e_rig.py`, `firebase/tests/run_app_e2e.mjs` | `app/test/*` — 51 ✔, `app/integration_test/app_e2e_test.dart` ✔ (Step 8) |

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

### [x] Step 3 — MQTT runtime (done 2026-11-07)
- **Goal**: the edge runtime (agent + monitor + events) runs against Mosquitto with ACLs. A simulated ESP32 process talks over the broker, so all 9 scenarios replay end to end.
- **Files**: `edge/spg/runtime/{bus.py,edge_main.py,esp32_sim_main.py}`, `edge/mosquitto/mosquitto.conf`, `acl`, `edge/tests/test_mqtt_runtime.py`.
- **Tests**:
  - KPIs over MQTT match the in-process KPIs within tolerance for each scenario.
  - The ESP32 falls back to FALLBACK when the agent stops publishing (TTL 120 s).
  - The test is skipped cleanly if no broker is installed.
  - **Result**: all 10 scenarios match in-process KPIs over the in-memory bus and over Mosquitto (tolerance: ±2 points time-in-band and mean fan %, ±0.5 stage changes/h, same fault and climate event types, ≤ 30 s extra alert/SMS latency). ACLs tested: wrong password refused, ESP32 cannot send manual commands, camera cannot command the fan, ESP32 cannot read other zones or events. Edge and ESP32 also run as two separate processes (`edge_main --sim-clock` + `esp32_sim_main`).
  - **Known limits**: an alarm transition that both starts and ends in the ≤ 25 s before the ESP32 notices the edge is gone is not replayed (active alarms are). The broker listens on 127.0.0.1 only; open it to the LAN with TLS in Step 12.
- **Depends on**: Step 1.

### [x] Step 4 — Edge storage + API (done 2026-11-07)
- **Goal**: ingest everything into SQLite. The FastAPI service serves state, history, events, KPIs, manual commands and event feedback.
- **Files**: `backend/edge_api/{db.py,ingest.py,api.py}`, `backend/tests/test_api.py`, `backend/README.md`.
- **Tests** (FastAPI TestClient on a replayed scenario):
  - History matches the JSONL logs.
  - A manual command reaches the simulated ESP32 and is acknowledged.
  - KPIs are computed from SQLite.
  - **Result**: 20 tests. Raw history equals the published telemetry; bucketed history aggregates correctly; events equal the edge event manager; KPIs from SQLite equal the replay KPIs (except `sms_sent`, null: SMS do not cross the bus). A manual command through the API reaches the simulated ESP32 (telemetry shows MANUAL, 70 %) and AUTO brings it back. An ack through the API stops the SMS escalation (control: without it the SMS goes out). Token required on every route; bad commands give 422. Also checked with the real service: uvicorn + Mosquitto + ACL, manual command ingested back through the broker.
  - **Changes outside the plan**: `SimWorld.steps()` (step-by-step simulation for live API tests); ACL: the `edge` user may now read commands, decisions, events and `notify` (for the ingest), covered by a new MQTT test.
- **Depends on**: Step 3.

### [x] Step 5 — A/C scheduler + reference thermometer + KPIs per mode (done 2026-11-07)
- **Goal**: alternate A and C by half-day, reverse the order each day, mark transitions, and add a reference-T input. KPIs are computed per mode, with transitions excluded and on the reference probe.
- **Files**: `edge/spg/agent/scheduler.py`, `shared/schemas/telemetry.schema.json` (add `t_ref`), `edge/spg/kpi.py`, `edge/tests/test_scheduler.py`, `test_kpi_modes.py`.
- **Tests**:
  - The 14-day schedule is correct (order reversed daily).
  - Transition minutes are excluded.
  - KPIs use `t_ref` when present.
  - **Result**: 13 scheduler tests (14-day schedule, 28 half-days, A/C balanced, each mode as many days as nights; transitions only on real mode changes: A C | C A gives no exclusion at C→C), 11 KPI tests (KPIs on `t_ref_c`, fallback to the control probe, per-mode split with exact sample counts, events in transitions excluded, outdoor T per half-day, probes never change the fan, bad DS18B20 readings → null), +2 API tests. New 2-day scenario `ac_comparison` (A, C, C, A): A 82.6 % vs C 80.1 % in band — the same within noise, as expected while C = A (L3 is Step 11). Daytime half-days score ~63 %, nights 100 %: this is why the daily reversal is needed.
  - **Placeholders**: trial dates in `config/agent.yaml` (`comparison.enabled: false`, start 2026-11-21, 10 days, 30 min exclusion) until D9. Probe model per D8 (proposed).
- **Depends on**: Step 4, **D8**.

### [x] Step 6 — ESP32 safety firmware (native, no hardware) (done 2026-11-07)
- **Goal**: port `safety.py` to C++ (PlatformIO). Use the same HAL as C++ interfaces, with simulated drivers. JSON contract over the link chosen in D5.
- **Files**: `firmware/platformio.ini`, `firmware/src/{safety.cpp,hal.h,link.cpp,sms.cpp,main.cpp}`, `firmware/test/test_vectors/`, `edge/tools/export_vectors.py`.
- **Tests**: `pio test -e native` gives 100 % agreement with the Python safety outputs on vectors exported from the 9 scenarios. Watchdog and boot-to-minimum-ventilation are unit-tested.
  - **Result**: 32 native test cases. `test_vectors`: 11 scenarios, about 220,000 ticks, agree tick by tick with the Python reference. Floats are exchanged as hex strings, so the comparison is exact. A mutation test (a planted 0.1 °C hysteresis bug) is caught in 3 scenarios, then reverted. Boot goes to minimum ventilation before any reading. The loop watchdog and the hardware task watchdog are wired; only the loop watchdog is unit-tested. With D5 = UART: `<json>*CRC16
` framing in C++ and Python with shared golden frames, plus a serial ↔ MQTT bridge on the Pi (13 tests). The firmware config header is generated from `config/*.yaml`, and a test fails if it goes stale.
  - **Not done**: the ESP32 build (`pio run -e esp32dev`) was not compiled: the toolchain is a large download. Do it before Step 12. `main.cpp` uses stub drivers (no reading, so it holds minimum ventilation and raises sensor_failure). Config update over the link is still open.
- **Depends on**: Step 3, **D5**.

### [x] Step 7 — Firebase bridge (done on the emulator 2026-11-08)
- **Goal**: the edge pushes state, 5-min history and events to Firestore, and sends FCM from the edge (HTTP v1, service account). It listens for manual and ack commands. An outbox holds data while offline. Firestore rules use roles (farmer, team). No Cloud Functions.
- **Files**: `backend/bridge/{firebase_bridge.py,outbox.py}`, `firebase/firestore.rules`, `firebase/firebase.json`, `backend/tests/test_bridge.py`, `firebase/tests/rules.test.js`.
- **Tests** (Firebase emulator):
  - The rules deny writes by non-members.
  - The outbox flushes after an internet cut.
  - The manual round trip works.
  - Alert → FCM latency is logged.
  - **Result**: 7 rule tests, 27 logic tests, 4 tests on the real Firestore client and emulator (live listener). About 1,729 Firestore writes for a simulated day (Spark free quota: 20k). An internet cut loses nothing: the outbox delivers after it, and the alert → FCM delay is on record. A command older than 60 s is expired and never moves the fan. Only the farmer's ack stops the SMS (control: the team's ack is rejected and the SMS goes out).
  - **Changes outside the plan**: manual commands and event feedback share `commands/{id}` (one listener, not the `events/{id}/feedback` proposed in `architecture.md`). New topic `bridge/status`, writable only by the `bridge` user. In production the edge now assumes the cloud is unreachable until the bridge says otherwise, so SMS escalation starts early.
  - **Not proven**: the emulator has no FCM, so no real push has been sent (`FcmMessenger` is untested). Expired device tokens are not removed. Farm-offline is an in-app banner only (no push when the app is closed, Spark plan).
  - **Seen while testing**: `sensor_status` flickers to `degraded` on single-sample noise (simulated noise at 5 s ticks can exceed the 3 °C/min plausibility limit). The 60 s alarm delay filters it. Check against real SHT31 noise in Step 12.
- **Depends on**: Step 4, **D6**.

### [x] Step 8 — Flutter app (minimal) (done on the emulator 2026-11-09)
- **Goal**: screens for live data, alerts (ack, confirm/reject), manual control with return to AUTO, and history (fl_chart). An "offline since…" banner is shown, and commands are disabled while offline.
- **Files**: `app/` (Flutter project), `app/lib/{screens,models,services}/`, `app/test/`.
- **Tests**:
  - `flutter test`: widget tests pass. **Result: 51 passed.**
  - Against the emulator: the 3 KPIs from the note (alert → phone latency, manual → auto, network cut → fans keep running) are measured and recorded here.
  - **KPIs, one run on 2026-11-09** (n = 1 each): the real app in headless Chrome, Firebase emulator with the real rules, real bridge, simulated farm in real time with production timings, all on one PC.
    | KPI | Result |
    |---|---|
    | Alert → app | **0.7 s** from the edge publishing the alert to the card on screen, with no FCM. Round trip recorded by the edge (`delivered_at − alerted_at`): 5 s, whole seconds, and it includes the 5 s simulated tick. Fan fault → card on screen: 22.6 s |
    | Manual → auto | Manual applied 4.4 s after the tap. Back to automatic: **10.0 s** from the tap until the app shows AUTO (includes the confirmation dialog and the 10 s telemetry period) |
    | Network cut → fan keeps running | Internet cut for 183.7 s: **fan running in all 18 telemetry samples**, steady at 7.8 %, mode AUTO. Banner 183.7 s after the cut (limit 180 s), gone 1.5 s after the link returned, commands disabled meanwhile |
  - Also proven: a command sent while the phone has no connection fails, and is still absent from the server after reconnection (`repo.sendManual(77)` over a cut TCP proxy).
  - **Not proven**: the "alert → phone" figure has no FCM or mobile network in it, so the real figure is still to be measured. The app has not run on Android (the debug APK builds only), against the real project, or with a real push. It was not tested with the app closed: `delivered` is reported only once the app is open, so background alerts will show a longer latency than the real push delivery.
  - **Decisions made here**: English UI, like the edge's alert text. `getToken` kept although deprecated: its replacement returns an installation ID and the bridge sends to registration tokens; change both after a real push test. "Farm offline" after 180 s of silence (3 missed state updates).
  - **Changes outside the plan**: Auth emulator on port 9099 in `firebase/firebase.json`; `npm run test:app`.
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
- **BEFORE STARTING**: load the real SMS numbers from a git-ignored local file (`config/secrets.local.yaml`, already ignored), not from `config/safety.yaml`. Recipients, in list order: farmer, a helper on the farm, a team member. `edge/tools/export_firmware_config.py` writes the recipients into a committed header, so it must stop doing that first. **Decided 2026-11-08: text everyone at once for the pilot** (the current behaviour): if the fan stops, the chicks suffer within about 10 minutes, so nobody should wait for someone else to answer.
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
| D5 | **Decided 2026-11-07: wired UART** (115200 8N1, ESP32 GPIO19/23, JSON lines + CRC16, serial ↔ MQTT bridge on the Pi) | — | Done |
| D6 | **Decided 2026-11-08**: tests on the emulator (`demo-spg`); real Spark project `smart-poultry-guardian` (key in a git-ignored file). Roles: farmer (read, ack, confirm/reject, manual fan) and team (read, confirm/reject). SMS numbers from `config/secrets.local.yaml` **before Step 12**: farmer, farm helper, team member, all texted at once | Step 8 (real project), Step 12 (numbers) | See left |
| D7 | Vision contract with Ahmed: indices, rate, quality flag | Steps 10 and 11 | Before Step 10 |
| D8 | **Proposed** (to confirm when parts are bought): reference = DS18B20 waterproof probe at chick level, separate from the control probe, KPIs only; outdoor T = a second DS18B20 outside in the shade, same 1-Wire bus. Both optional (`t_ref_c`, `t_out_c` may be null) | Step 9 (outdoor T for L2), Step 12 (wiring) | Before buying parts |
| D9 | Target-band tolerance and A/C success thresholds (fixed **before** trials) | Step 11, and the closed-loop pilot | Before Step 11 |
| D10 | GSM coverage at the farm: 2G (SIM800L) or 4G (A7670E) | Step 12 | Before ordering parts |

---

## 4. Possible later improvements

- **SMS escalation** (text the next person only if nobody acknowledges). Not for the pilot: a stopped fan harms the chicks within about 10 minutes, so everyone is texted at once. It would need new logic in `safety.py` and the firmware.
