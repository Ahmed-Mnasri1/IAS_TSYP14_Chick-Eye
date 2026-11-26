# 🗺️ ROADMAP: Smart Poultry Guardian (Ala's part)

**📖 How to use this file.** Each session:
1. Read this file first.
2. Work on the **first unchecked step** only.
3. Run its tests.
4. Tick its box and update DONE.

Steps are in order. A step can start only when the steps and decisions it depends on are done.

**📌 Fixed decisions**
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
  - SMS fallback: an Android phone as SMS gateway (D10). A SIM800L stays a later option in the code only.
- **Pilot hardware** (bought 2026-11-20, `materiels/`): 3S Li-ion 12 V pack + BMS, 3 A fuse, 12 V 4-pin PWM fan (no relay), buck 12 V → 5 V, ESP32-DevKitC V4, one SHT31 + one DHT22, Raspberry Pi 4 on a 5 V / 3 A power bank, USB link. No mains, no PC817, no DS18B20, no SIM800L.

---

## 🤝 0. Handoff (read this first; state on 2026-11-20)

**2026-11-20: software finished for the bought parts; only the wiring is left.**
- `main` (Ahmed's 14 commits: vision publisher, Pi replays, Flutter alert and farm screens, prototype box) was merged into `ala` with no conflict (fast-forward). His app work is kept: the vision evidence in the alert card, the clip dialog, the farm screen (now opened from the app bar).
- **Hardware matched to `materiels/`** (differences, fixes and electrical warnings in `docs/wiring/guide.md` section 0): DHT22 driver (fused with the SHT31 as two probes), battery voltage on GPIO39 (47 k / 10 k) with `battery_low` (11.1 V, push), `battery_critical` (10.5 V, SMS) and `power_loss` when the 12 V line is lost; mains sense, relay and DS18B20 optional (`firmware/include/spg_hardware.h`); fan PWM through an NPN stage. Five ESP32 builds (`esp32dev` = the pilot, `_full`, `_minimal`, `_uart2`, `_sim800l` later option). SMS: phone gateway is the default backend (`config/safety.yaml` `sms.backend`).
- **App**: Camera tab (live MJPEG on the farm network, latest photo from Firestore away from it, behaviour panel, health-alert clips, offline / stale / bad-quality states, members-only images: `docs/camera.md`), event timeline per alert, interactive charts, plain-words "why the fan is at X %", theme menu, **demo mode for the jury**. 32 screenshots: `app/tool/screenshots.ps1`.
- **Arabic (2026-11-20)**: the whole app in simple Modern Standard Arabic, right to left, bundled Tajawal font, language switch in the menu and on the sign-in screen; pushes in each phone's language (bridge). SMS stay in English. `app/README.md` "Languages".
- **Next**: buy the additions of `docs/shopping_list.md` (3S charger, NPN, resistors, 3 A fuse), wire step by step (`docs/wiring/guide.md`), then Gate 1. Deploy the Firestore rules for Arabic pushes.

**Where we are.** Steps 1, 3, 4, 5, 6, 7 are done. `ala` was merged into `main` through a pull request on 2026-11-09, together with Ahmed's detection work in `cv-feasibility/`. **Step 8 (Flutter app) is committed and has run on a real phone against the real project, with real pushes (2026-11-09).** **Step 2 (pilot pen model, on provisional D1, D2, D3), Step 9 (L2 agent, no gain over L1 in the pen, L1 stays the default), Step 10 (vision in shadow mode) and Step 11 (L3, off by default) are done in the simulator and on Ahmed's recording, on a provisional vision contract.** Step 12 is prepared without hardware (shopping list, step-by-step wiring guide in `docs/wiring/guide.md`, bench sketches in `firmware/tests_bench/`, Gate 1 procedure). Fan-stopped detection now uses the tachometer. D3 (fan) and D10 (SMS through the phone gateway) are decided (2026-11-12); it waits for the parts.

**App redesign (2026-11-09).** New look, light and dark, described in `design_system.md` §7.1. All tests pass. The release build is installed on the Xiaomi over the old one. Not yet checked by hand on the phone: the new screens against real data, haptics and touch tooltips. The felt temperature and the band shading of old history points need the updated bridge (`error_c`, `band_c`); without them the app shows the air temperature and the current band. The 7-day chart samples every 30 min (336 reads instead of 2,016).

**To confirm at merge with Ahmed** (none of this has been agreed with him yet):
- D7: contract v1 in `docs/vision-contract.md`: raw per-zone data, and the rate and topic. The list of open points is in that file.
- D4: vision on a laptop, edge on the Pi, and the choice of camera. Ahmed's Pi 4B benchmark (2026-11-12, `cv-feasibility/results/pi4_benchmark/`): 1.12 / 1.47 / 2.02 fps at 640 / 480 / 320 px with tracking, so flock indices fit on the Pi but per-bird tracking does not.
- His publisher does not exist. Only `edge/spg/runtime/vision_csv_adapter.py` feeds his recording in.
- His recording has no boxes, so huddling and at-walls have never run on his real data, and no quality flag (the adapter infers it from a drop in detections).
- Panting: the model cannot measure it, so `panting_fraction` is null on real data.
- `config/agent.yaml` `vision` and `l3` thresholds: calibrate at Gate 2 on annotated video.

**🔥 Firebase, project `smart-poultry-guardian` (Spark)**

| Item | Status | How we know |
|---|---|---|
| Service-account key at `secrets/firebase-key.json` | **Done**, git-ignored | `check_key` passed |
| Firestore database exists and the key can read it | **Done** | `check_key` passed |
| `farms/zaghouan-01` with `members` | **Done**: 2 members, one `farmer` and one `team` | `real_push_rig --check` (prints roles and token counts only) |
| Security rules deployed to the real project | **Done** 2026-11-09, `firebase/firestore.rules` as committed | `firebase deploy` reported "released rules" |
| `firebase login` on this PC | **Done** 2026-11-09 | `firebase login:list` |
| Email/Password sign-in enabled | **Done** | A real sign-in on the phone, 2026-11-09 |
| FCM API (V1) enabled | **Done** | FCM accepted all 20 test pushes, 2026-11-09 |
| Database mode and location | Not verified; the location cannot be changed later | Check in the console |
| Android app registered | **Done** 2026-11-09: `tn.tsyp.spg_guardian` | `flutterfire configure` reported it; debug APK builds with this config |
| App accounts match `members` | **Half done**: the `team` account signed in on a phone and registered its token. The `farmer` account has no phone registered, so ack and manual control have not run on the real project | Sign in as the farmer on a phone |
| Real push to a phone | **Done** 2026-11-09: 20 of 20 received on a Xiaomi 21121119SG (Android 13) | `backend/tests/real_push_rig.py`, Step 8 |

Deploy the rules, only after Ala's go-ahead: `cd firebase; npx firebase deploy --only firestore:rules --project smart-poultry-guardian`. The default project in `firebase/.firebaserc` stays `demo-spg`, so nothing reaches production by accident. Tests always use the emulator.

Check the key at any time (prints no key material): `edge/.venv/Scripts/python -m bridge.check_key`. Never read, print or commit `secrets/`.

**Flutter status.** Flutter 3.47.9 at `C:\src\flutter`, Android SDK at `C:\Android\Sdk`, NDK 28.2 installed. Phone for tests: Xiaomi `88b403e40701` over USB. To update it without losing the sign-in: `flutter build apk --release`, then `adb -s 88b403e40701 install -r build/app/outputs/flutter-apk/app-release.apk` (same PC, same signing key). No Android virtual device exists. Visual Studio is absent, so there is no Windows desktop target: the emulator test runs in Chrome. To install SDK packages use `android.exe --sdk=C:\Android\Sdk sdk install "ndk/<version>"`: the `sdkmanager` wrapper breaks on `;` in package names.

**❓ Open questions**

| Question | Owner | Blocks |
|---|---|---|
| D1 pilot size, D2 how the chicks are heated: **provisional**, confirm with the partner. D3 is decided, but the exact fan model is recorded only when bought. The pen's height and the chicks' weights are also assumed | Ala, partner | Step 12, pilot |
| D4 **provisional**: vision on a laptop, edge on the Pi. To confirm at merge | Ala, Ahmed | Step 12 |
| D7 **provisional**: vision contract v1. To confirm at merge | Ala, Ahmed | Merge, Gate 2 |
| D8 reference DS18B20 at chick level: **proposed**, confirm when parts are bought. No probe for the surrounding air (decided) | Ala | Step 12 |
| Real A/C trial dates (`comparison.enabled` is false). D9 thresholds are fixed, see section 3 | Ala, partner | Pilot |
| `IAS_TSYP14/` is a stray nested clone, never committed: keep or delete? | Ala | Nothing; do not `git add` it |

**🧠 To remember**
- The ESP32 target and every bench sketch compile (`pio run -e esp32dev`, 2026-11-09). None has run on real hardware. `firmware/src/main.cpp` has real drivers since 2026-11-12 (not run on hardware), and SMS go through an Android phone as gateway for the pilot (D10, `docs/bench_pc_bringup.md`). Gateway checked on 2026-11-12 from the PC on the phone's hotspot: `/health` OK, test SMS Delivered in about 1.5 s (not yet from the ESP32). Calibrate `fan_monitor.rpm_per_pct` at Gate 1.
- The power and link design changed on 2026-11-09: buck 12 V to 5 V feeding the TP4056, ESP32 to Pi over USB, no ACS712, no MOSFET. The USB link needs checking on the real board: the DTR/RTS lines can reset the ESP32 when the Pi opens the port (`firmware/tests_bench/pi_usb_check.py`).
- Real SMS numbers (done 2026-11-12): copy `config/secrets.local.example.yaml` to `config/secrets.local.yaml` (git-ignored), then run `export_firmware_config.py`. It writes them only into the git-ignored `firmware/include/spg_secrets_local.h`; the committed header keeps the placeholder and the tool refuses a real number in `config/safety.yaml`. Without the file the ESP32 sends no SMS. Everyone is texted at once (decided).
- The chicks need a heat source: this is P9 in `design_system.md` and must be settled with the partner before they arrive.
- `config/farm.yaml` still says 300 birds until D1.

**💻 This PC**
- Python: use `edge/.venv/Scripts/python` (the system `py`/`python` launcher is broken). `backend` is installed in the same venv.
- Native firmware tests need MSYS2 `ucrt64/bin` (`C:/msys64/ucrt64/bin`) on PATH, and `edge/tools/export_vectors.py` run first (the output is git-ignored).
- MQTT tests start their own broker. Mosquitto also runs as a Windows service: never kill `mosquitto.exe` by name.
- Firestore emulator port 8085, needs Java (installed).
- PlatformIO and `firebase-admin` are in the venv; Firebase tools are in `firebase/node_modules` (`npm install` if missing).

---

## ✅ 1. DONE

All passing, last run on 2026-11-20:
- `cd edge && .venv/Scripts/python -m pytest -q` -> **333 passed** (13 min). `SPG_MQTT_ALL=1` adds the replays of all 11 scenarios over Mosquitto (not re-run since the pen model).
- `cd backend && ../edge/.venv/Scripts/python -m pytest -q` -> **74 passed, 4 skipped** (the 4 need the emulator). Needs `pillow` and `opencv-python-headless` (camera).
- `cd firebase && npm test` -> **8 passed** (security rules). `npm run test:bridge` -> **5 passed** (bridge on the emulator). `npm run test:app` -> **passed** (real app in Chrome, 6 min, needs `CHROMEDRIVER`, see `app/README.md`).
- `cd app && flutter test` -> **119 passed**; `flutter analyze` clean; `tool/screenshots.ps1` -> 32 screenshots.
- `cd firmware && pio test -e native` (after `edge/tools/export_vectors.py`) -> **51 passed**. `pio run -e esp32dev`, `esp32dev_full`, `esp32dev_minimal`, `esp32dev_uart2`, `esp32dev_sim800l` and all 10 bench sketches compile.

```mermaid
pie showData
    title "Passing tests per part (2026-11-20)"
    "Edge (Python)" : 333
    "App (Flutter)" : 119
    "Backend" : 74
    "Firmware (native)" : 51
    "Firebase rules + bridge" : 13
```

**How to read it:** each slice is the number of passing automated tests in one part, from the list above (590 in all). The edge is the biggest slice because it holds the agent, the safety reference and the 10 simulated scenarios; the 4 skipped backend tests and the app's end-to-end run are not counted.

| What | Files | Tests |
|---|---|---|
| Farm, age curve, agent, safety and alarm config | `config/farm.yaml`, `age_curve.yaml`, `agent.yaml`, `safety.yaml`, `alarms.yaml` | `edge/tests/test_climate_config.py` — 8 ✔ |
| Pilot pen: 5 chicks, 0.24 m³, farm lamp on its own thermostat, 80 mm PWM fan, minimum ventilation 20 % | `config/farm.yaml`, `config/age_curve.yaml`, `edge/spg/sim/runner.py` | `edge/tests/test_pen_model.py` — 48 ✔ (Step 2) |
| L2 agent: L1 rules acting on the error expected 7 min ahead, daily refit from the telemetry log, L1 on any doubt. Off by default (`level: L1`) | `edge/spg/agent/{l2,l2_model}.py`, `config/agent.yaml` | `edge/tests/test_l2.py` — 21 ✔ (Step 9) |
| Vision contract v1, indices on the edge, staleness and quality gate, adapter for Ahmed's recording | `docs/vision-contract.md`, `edge/spg/agent/vision_ingest.py`, `edge/spg/runtime/vision_csv_adapter.py` | `edge/tests/test_vision_ingest.py` ✔ (Step 10) |
| L3 behaviour layer: at most ±1 stage, C half-days only, shadow by default | `edge/spg/agent/l3.py`, `config/agent.yaml`, 3 scenarios | `edge/tests/test_l3.py` ✔ (Step 11) |
| MQTT/JSON contract (11 schemas) | `shared/schemas/*.schema.json`, `edge/spg/schemas.py` | Validated in the scenario tests ✔ |
| Psychrometrics and stress index (RH-adjusted felt T, broiler THI) | `edge/spg/climate.py`, `edge/spg/config.py` | `test_climate_config.py` ✔ |
| Hardware abstraction layer (T/RH, actuators, tachometer, mains, SMS). Actuator registry: `fan` is the only kind; other kinds are rejected until they have safety rules. Safety drives every registered fan (1 or 2) | `edge/spg/controller/hal.py`, `controller/safety.py` | `edge/tests/test_actuators.py` — 6 ✔ (Step 1) |
| Safety controller reference (future ESP32 logic): sensor validation, modes MANUAL/AUTO/FALLBACK, hard limits, cold lockout, fan and power supervision, SMS | `edge/spg/controller/safety.py` | `edge/tests/test_safety.py` — 27 ✔ |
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
| ESP32 safety firmware (C++, PlatformIO): 1:1 port of `safety.py`, config + age curve from generated JSON, HAL, UART framing with CRC16 (D5), `Node` (dispatch, ticks, telemetry, heartbeat clock sync, alarm outbox), boot to min ventilation, loop + hardware watchdog. `main.cpp` with stub drivers (compiles for the ESP32, no real driver yet) | `firmware/lib/spg_safety/src/*`, `firmware/src/main.cpp`, `firmware/platformio.ini`, `edge/tools/{export_vectors,export_firmware_config}.py` | `firmware/test/*` — 32 native ✔ (11 scenarios agree tick by tick with Python); `edge/tests/test_firmware_config.py` ✔ (Step 6) |
| Serial ↔ MQTT bridge on the Pi (D5): same framing and golden values as the firmware, speaks as `esp32-z1` | `edge/spg/runtime/serial_link.py` | `edge/tests/test_serial_link.py` — 13 ✔ (Step 6) |
| Firebase bridge (emulator only, `demo-spg`): state about 1/min, 5-min history, events, FCM pushes with alert → FCM latency log, durable outbox, commands from Firestore with a role check, 60 s expiry, `applied`/`clamped` only on telemetry confirmation, `bridge/status` to the edge | `backend/bridge/{firebase_bridge,outbox,cloud,main}.py`, `config/farm.yaml` (`cloud`), `spg/runtime/{topics,edge_main}.py`, `edge/mosquitto/acl` | `backend/tests/test_bridge.py` — 27 ✔, `test_bridge_emulator.py` — 4 ✔ (Step 7) |
| Firestore security rules: farmer and team roles, immutable validated commands, no client write to farm data | `firebase/firestore.rules`, `firebase/firebase.json` | `firebase/tests/rules.test.js` — 7 ✔ (Step 7) |
| Wiring guide in French with 8 diagrams (SVG, PNG), PDF, Wokwi project, one bench sketch per subsystem | `docs/wiring/`, `firmware/tests_bench/` | `edge/tests/test_wiring_docs.py` — 31 ✔; all sketches compile for the ESP32, none has run on hardware; Wokwi not run |
| Design docs | `architecture.md`, `docs/architecture.md`, `docs/vision-contract.md`, `design_system.md` | — |
| Flutter app: live, alerts (ack, confirm/false alarm), manual and back to automatic, history; offline banner; commands online-only; delivery report for the alert → phone KPI; FCM token registration | `app/lib/{screens,models,services,widgets}/`, `backend/tests/app_e2e_rig.py`, `firebase/tests/run_app_e2e.mjs` | `app/test/*` — 95 ✔, `app/integration_test/app_e2e_test.dart` ✔ (Step 8, redesign) |
| App visual system: Material 3 teal theme, status colours, light and dark, bundled Manrope, felt-temperature dial, animated fan, skeletons, empty states, offline banner, screenshot run | `app/lib/theme/`, `app/lib/widgets/`, `app/lib/screens/`, `app/tool/screenshots.ps1`, `design_system.md` §7.1 | `app/test/ui_logic_test.dart`, `app/test/screens_test.dart` ✔ |
| Pilot hardware (`materiels/`, 2026-11-20): DHT22 driver, battery voltage (`BatteryMonitor`, `battery_low`, `battery_critical`, `power_loss` from the 12 V line), mains sense, relay and DS18B20 optional, NPN PWM stage, UART2 link option, phone gateway default SMS backend, SIM800L later option only. Python reference and C++ port agree | `edge/spg/controller/{hal,safety}.py`, `firmware/lib/spg_safety/src/{hal.h,safety.*,dht22.h}`, `firmware/include/spg_hardware.h`, `firmware/src/*`, `config/{safety,alarms}.yaml`, `shared/schemas/*` | `edge/tests/test_battery_build.py` 6 ✔, `firmware/test/test_safety_unit` +5 ✔, `test_sms_secrets.py` ✔ |
| Wiring guide (French) and docs for the bought parts: electrical review (section 0), 8 diagrams, corrected wiring map, pin map, shopping list, Gate 1, PC bring-up, Wokwi, bench sketches (`dht22`, `battery` for 12 V) | `docs/wiring/`, `materiels/`, `firmware/README.md`, `docs/{shopping_list,bench_gate1,bench_pc_bringup}.md`, `firmware/tests_bench/` | `edge/tests/test_wiring_docs.py` ✔ |
| Camera tab, edge side: camera hub (recording as fake live stream, USB, network, drawn pen), MJPEG with per-frame boxes, read-only camera token, 10 s clip buffer, snapshots every 5 min and alert media on the bus, bridge mirrors them to Firestore as bytes (288 writes/day), behaviour and L3 in the state document | `backend/edge_api/{camera,api,main}.py`, `backend/bridge/*`, `shared/schemas/camera_*.schema.json`, `edge/mosquitto/acl`, `firebase/firestore.rules`, `docs/camera.md` | `backend/tests/test_camera.py` 18 ✔, `test_bridge_emulator.py` +1 ✔, `rules.test.js` +1 ✔, `edge/tests/test_vision_publisher_contract.py` 3 ✔ |
| App: Camera tab (live / latest photo, boxes toggle, full screen, behaviour panel with trends, L3 chip, offline / stale / quality states, health-alert clips), event timeline, alert filters, interactive charts (zoom, pan, time in band), "why the fan is at X %", theme menu, control presets, demo mode | `app/lib/{screens,services,models,widgets}/` | `app/test/camera_test.dart` 20 ✔, `screens_test.dart` ✔, 32 screenshots |
| App in Arabic (2026-11-20): every screen, alert and message in simple Modern Standard Arabic, right to left, Tajawal font, menu and sign-in switch kept on the phone; Arabic pushes per phone (`users/{uid}.lang`, bridge `push_text.py`) | `app/lib/l10n/`, `app/assets/fonts/tajawal/`, `backend/bridge/{push_text,cloud,firebase_bridge}.py`, `shared/i18n/alerts_ar.json`, `edge/spg/events.py` (`types`), `firebase/firestore.rules` | `app/test/l10n_test.dart` 17 ✔, `backend/tests/test_push_text.py` 7 ✔, `rules.test.js` +1 ✔, 26 Arabic screenshots |
| Advisory features (2026-11-21), no change to the ESP32 or the L1 logic: (1) weather warning — the edge reads Open-Meteo for Zaghouan every 3 h, advisory if tomorrow's max ≥ 35 °C or min ≤ 10 °C, `farm/{id}/weather` + Firestore `weather/current`, push the evening before (18:00, once), last forecast kept offline with its age; Live-tab weather card. (2) "Why?" — each decision carries `why` (rule, temperature, band, stage), shown as one sentence from the Control tab and each History fan change. EN + AR, in the demo | `edge/spg/{weather,agent/why}.py`, `config/farm.yaml` (`weather`), `backend/bridge/{firebase_bridge,push_text}.py`, `shared/i18n/alerts_ar.json`, `firebase/firestore.rules`, `app/lib/{models/{weather,decision_why},widgets/why_sheet}.dart` | `edge/tests/test_{weather,why}.py`, `backend/tests/test_{bridge,push_text}.py` +5, `rules.test.js` +1, `app/test/why_weather_test.dart` 15 ✔ |
| Assistant tab (2026-11-26), read only, EN + AR: five preset questions (current temperature, fan status, active alerts, "what should I do now?", tomorrow's weather) answered only from the farm's data already in the app (state, events, weather); no free AI text. "What should I do now?" = fixed steps per alarm type plus `too_hot`, `too_cold`, `no_data`, `all_clear`, most urgent first; with no live data it never says "all clear". Read-aloud with the phone's text-to-speech (`flutter_tts`, Arabic or English voice). The screen gets data, not the repository: it cannot send a command. Works in the demo. Next step (not started): voice questions in Tunisian Arabic | `config/assistant.yaml` → `app/assets/assistant.json` (`tools/assistant_config.py`), `app/lib/{models/assistant,screens/assistant_screen,services/speaker}.dart`, `home_screen.dart`, `AndroidManifest.xml` (TTS query), `livrable 2/` (report §6.5 and §9, slides 8 and 10, demo plan) | `app/test/assistant_test.dart` 23 ✔, `edge/tests/test_assistant_config.py` 9 ✔ |

---

## ⏭️ 2. NEXT

```mermaid
flowchart LR
    S1["✅ 1 · Actuators"] --> S2["✅ 2 · Pen model"]
    S1 --> S3["✅ 3 · MQTT runtime"]
    S3 --> S4["✅ 4 · Storage + API"]
    S3 --> S6["✅ 6 · ESP32 firmware"]
    S4 --> S5["✅ 5 · A/C scheduler"]
    S4 --> S7["✅ 7 · Firebase bridge"]
    S7 --> S8["✅ 8 · Flutter app"]
    S2 & S4 --> S9["✅ 9 · L2 agent"]
    S4 --> S10["✅ 10 · Vision (shadow)"]
    S5 & S10 --> S11["✅ 11 · L3 behaviour"]
    S6 --> S12["⬜ 12 · Hardware, Gate 1"]
    S2 & S9 --> S13["⬜ 13 · RL (optional)"]
    D["⚖️ D4<br/>+ parts bought"] -.-> S12
    classDef done fill:#d1fae5,stroke:#059669,color:#064e3b
    classDef todo fill:#fef3c7,stroke:#d97706,color:#78350f
    class S1,S2,S3,S4,S5,S6,S7,S8,S9,S10,S11 done
    class S12,S13 todo
```

**How to read it:** an arrow means "needs". Green steps are done, amber are open. Everything software-side is finished; the only real blocker left is **Step 12**, which waits on decision D4 and on buying the parts (dotted arrow). D3 and D10 are decided. Step 13 is optional.

### ✅ [x] Step 1: Actuator layer + fans-only cleanup (done 2026-11-07)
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

### ✅ [x] Step 2: Pilot pen model (done 2026-11-09, on provisional D1, D2, D3)
- **Goal**: config and simulator describe the real pilot (5 chicks in 0.5 m² if D1 = pen): bird heat, pen volume, fan airflow and minimum ventilation.
- **Files**: `config/farm.yaml`, `config/age_curve.yaml`, `edge/spg/sim/runner.py`, `firmware/include/spg_config_json.h` (generated), `edge/tests/test_pen_model.py`.
- **Tests**: `test_scenarios.py` passes with the pen parameters. A new test checks that the minimum-ventilation airflow is within the pen's limits.
- **Depends on**: Step 1, **D1**, **D2**, **D3**.
  - **Result**: edge 179 passed (48 new), backend 56 passed and 4 skipped, firmware 32 passed on vectors exported again. Minimum ventilation at 20 % gives 8.1 m³/h: 0.40 m³/h is needed on day 0 and 2.33 on day 14 (Aviagen 2018 table). Mean air speed 0.0075 m/s, limit 0.15. The old 5 % would give 2.0 m³/h, too little by day 14, and may stall the fan.
  - **Simulated behaviour**: winter brooding, 100 % of the time in the air-temperature band, 0.04 stage changes per hour, RH down to 23 % (advisory only). Heat wave, fan at 100 % but up to 41.4 °C: in a pen this light the air follows the surroundings, and fans cannot cool below them. No heater: down to 7.4 °C, cold emergency and SMS.
  - **Not proven**: every pen parameter is an assumption (height 0.5 m, 40 m³/h, UA, thermal mass, 250 W lamp, infiltration, chick weights) until calibrated on the empty pen. Air speed is the pen's average: the jet at the fan and inlet is not modelled, so "no direct draught" and the 20 % stall limit still need the bench test in Gate 1. Not run: Mosquitto replays (`SPG_MQTT_ALL=1`).
  - **Changes outside the plan**: minimum ventilation raised to 20 % at all ages in `config/age_curve.yaml` (the fan's limit, `PWM_min` in `design_system.md`), and that changes the firmware config. `config/safety.yaml` and `sim/birds.py` left unchanged: bird heat per chick still applies, and fan monitoring moves to the tachometer before Step 12.

### ✅ [x] Step 3: MQTT runtime (done 2026-11-07)
- **Goal**: the edge runtime (agent + monitor + events) runs against Mosquitto with ACLs. A simulated ESP32 process talks over the broker, so all 9 scenarios replay end to end.
- **Files**: `edge/spg/runtime/{bus.py,edge_main.py,esp32_sim_main.py}`, `edge/mosquitto/mosquitto.conf`, `acl`, `edge/tests/test_mqtt_runtime.py`.
- **Tests**:
  - KPIs over MQTT match the in-process KPIs within tolerance for each scenario.
  - The ESP32 falls back to FALLBACK when the agent stops publishing (TTL 120 s).
  - The test is skipped cleanly if no broker is installed.
  - **Result**: all 10 scenarios match in-process KPIs over the in-memory bus and over Mosquitto (tolerance: ±2 points time-in-band and mean fan %, ±0.5 stage changes/h, same fault and climate event types, ≤ 30 s extra alert/SMS latency). ACLs tested: wrong password refused, ESP32 cannot send manual commands, camera cannot command the fan, ESP32 cannot read other zones or events. Edge and ESP32 also run as two separate processes (`edge_main --sim-clock` + `esp32_sim_main`).
  - **Known limits**: an alarm transition that both starts and ends in the ≤ 25 s before the ESP32 notices the edge is gone is not replayed (active alarms are). The broker listens on 127.0.0.1 only; open it to the LAN with TLS in Step 12.
- **Depends on**: Step 1.

### ✅ [x] Step 4: Edge storage + API (done 2026-11-07)
- **Goal**: ingest everything into SQLite. The FastAPI service serves state, history, events, KPIs, manual commands and event feedback.
- **Files**: `backend/edge_api/{db.py,ingest.py,api.py}`, `backend/tests/test_api.py`, `backend/README.md`.
- **Tests** (FastAPI TestClient on a replayed scenario):
  - History matches the JSONL logs.
  - A manual command reaches the simulated ESP32 and is acknowledged.
  - KPIs are computed from SQLite.
  - **Result**: 20 tests. Raw history equals the published telemetry; bucketed history aggregates correctly; events equal the edge event manager; KPIs from SQLite equal the replay KPIs (except `sms_sent`, null: SMS do not cross the bus). A manual command through the API reaches the simulated ESP32 (telemetry shows MANUAL, 70 %) and AUTO brings it back. An ack through the API stops the SMS escalation (control: without it the SMS goes out). Token required on every route; bad commands give 422. Also checked with the real service: uvicorn + Mosquitto + ACL, manual command ingested back through the broker.
  - **Changes outside the plan**: `SimWorld.steps()` (step-by-step simulation for live API tests); ACL: the `edge` user may now read commands, decisions, events and `notify` (for the ingest), covered by a new MQTT test.
- **Depends on**: Step 3.

### ✅ [x] Step 5: A/C scheduler + reference thermometer + KPIs per mode (done 2026-11-07)
- **Goal**: alternate A and C by half-day, reverse the order each day, mark transitions, and add a reference-T input. KPIs are computed per mode, with transitions excluded and on the reference probe.
- **Files**: `edge/spg/agent/scheduler.py`, `shared/schemas/telemetry.schema.json` (add `t_ref`), `edge/spg/kpi.py`, `edge/tests/test_scheduler.py`, `test_kpi_modes.py`.
- **Tests**:
  - The 14-day schedule is correct (order reversed daily).
  - Transition minutes are excluded.
  - KPIs use `t_ref` when present.
  - **Result**: 13 scheduler tests (14-day schedule, 28 half-days, A/C balanced, each mode as many days as nights; transitions only on real mode changes: A C | C A gives no exclusion at C→C), 11 KPI tests (KPIs on `t_ref_c`, fallback to the control probe, per-mode split with exact sample counts, events in transitions excluded, outdoor T per half-day, probes never change the fan, bad DS18B20 readings → null), +2 API tests. New 2-day scenario `ac_comparison` (A, C, C, A): A 82.6 % vs C 80.1 % in band — the same within noise, as expected while C = A (L3 is Step 11). Daytime half-days score ~63 %, nights 100 %: this is why the daily reversal is needed.
  - **Placeholders**: trial dates in `config/agent.yaml` (`comparison.enabled: false`, start 2026-11-21, 10 days, 30 min exclusion) until D9. Probe model per D8 (proposed).
- **Depends on**: Step 4, **D8**.

### ✅ [x] Step 6: ESP32 safety firmware (native, no hardware) (done 2026-11-07)
- **Goal**: port `safety.py` to C++ (PlatformIO). Use the same HAL as C++ interfaces, with simulated drivers. JSON contract over the link chosen in D5.
- **Files**: `firmware/platformio.ini`, `firmware/src/{safety.cpp,hal.h,link.cpp,sms.cpp,main.cpp}`, `firmware/test/test_vectors/`, `edge/tools/export_vectors.py`.
- **Tests**: `pio test -e native` gives 100 % agreement with the Python safety outputs on vectors exported from the 9 scenarios. Watchdog and boot-to-minimum-ventilation are unit-tested.
  - **Result**: 32 native test cases. `test_vectors`: 11 scenarios, about 220,000 ticks, agree tick by tick with the Python reference. Floats are exchanged as hex strings, so the comparison is exact. A mutation test (a planted 0.1 °C hysteresis bug) is caught in 3 scenarios, then reverted. Boot goes to minimum ventilation before any reading. The loop watchdog and the hardware task watchdog are wired; only the loop watchdog is unit-tested. With D5 = UART: `<json>*CRC16
` framing in C++ and Python with shared golden frames, plus a serial ↔ MQTT bridge on the Pi (13 tests). The firmware config header is generated from `config/*.yaml`, and a test fails if it goes stale.
  - **Not done**: the ESP32 build (`pio run -e esp32dev`) was not compiled: the toolchain is a large download. Do it before Step 12. `main.cpp` uses stub drivers (no reading, so it holds minimum ventilation and raises sensor_failure). Config update over the link is still open.
- **Depends on**: Step 3, **D5**.

### ✅ [x] Step 7: Firebase bridge (done on the emulator 2026-11-08)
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

### ✅ [x] Step 8: Flutter app (minimal) (done on the emulator 2026-11-09)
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
  - **Real push, 2026-11-09** (`backend/tests/real_push_rig.py`): release build on a Xiaomi 21121119SG, Android 13, real project, real FCM, real bridge and edge logic on the simulated farm, phone locked, autostart on and battery "No restrictions". Time from the edge publishing the alert to the phone posting the notification (`notification_enqueue` read over adb, timed on the PC's clock). Fan fault → alert adds a further 21–25 s of detection.
    | | Wi-Fi | Mobile data (LTE) |
    |---|---|---|
    | Received | 10 of 10 | 10 of 10 |
    | All trials: median (min–max) | **1.14 s** (0.32–2.82) | **0.98 s** (0.36–3.07) |
    | App in background | 1.00 s, n = 5 | 0.90 s, n = 4 |
    | App process stopped | 1.21 s, n = 5 | 1.14 s, n = 6 |
    | FCM accepted → phone, median | 0.27 s | 0.28 s |
  - **Not proven**: the phone stayed on USB, so it never entered Doze: these are best-case figures for a phone idle on battery. One phone, one place, one afternoon. Only the PC side's network is fixed: the edge's uplink here is the development PC's, not the farm's. `notification_enqueue` is when the phone posts the notification, not when someone sees it. The `farmer` account has not signed in on a phone, so ack, manual control and the `delivered` report have not run on the real project. A process killed with `am kill` is not the same as a swipe from recents on MIUI, which was not tested.
  - **Decisions made here**: English UI, like the edge's alert text. `getToken` kept although deprecated: its replacement returns an installation ID and the bridge sends to registration tokens; change both sides together. "Farm offline" after 180 s of silence (3 missed state updates).
  - **Changes outside the plan**: Auth emulator on port 9099 in `firebase/firebase.json`; `npm run test:app`.
- **Depends on**: Step 7.

### ✅ [x] Step 9: L2 adaptive and predictive agent (done 2026-11-09: works, no gain over L1 in the pen)
- **Goal**: a first-order or ARX model of felt-T response to fan %, recent trend and outdoor T. It is refitted daily from the SQLite logs and predicts 5–10 min ahead to change stage earlier. L1 stays as the fallback.
- **Files**: `edge/spg/agent/l2_model.py`, `agent/l2.py`, `config/agent.yaml`, `edge/tests/test_l2.py`.
- **Tests**:
  - The fit recovers the simulator's parameters.
  - On simulator replay, L2 matches or beats L1 on time-in-band with no more stage changes per hour.
  - If the fit is bad or data is missing, it falls back to L1.
- **Depends on**: Steps 2, 4, **D8**.
  - **Result**: edge 200 passed (21 new), backend 56 passed and 4 skipped. On an open-loop run the fit recovers the pen's two rates within 25 %.
  - **Replay, L1 against L2** (felt T in band, stage changes per hour, identical for both): warm day 100 %, 0.29. A/C comparison 86.9 %, 0.46. Fan failure 59.3 %, 1.25. Young chicks on warm days 58.1 %, 0.42. **L2 never beat L1**, even when active 39 % of the time with looser gates. Above the target the farm's heater is off and the pen follows the air around it, so changing stage earlier barely moves the temperature, and fans cannot cool below that air. L1 therefore stays the default.
  - **Not proven**: closed-loop logs mostly fail the quality gates (the fitted decay is above 1 at low fan speed: the surroundings' drift, not the pen's response), so L2 was active only in the young-chicks replay (14 % of decisions). Only the simulator was used. L2 with the real SQLite log on the running edge box was not run, only the loader against a test database. Mosquitto replays not run. Firmware tests not re-run (its config did not change).
  - **Decisions made here**: `min_fit_error_c` 0: the fit uses only samples above the target, because the farm's heater is invisible to us. No external library: the fit is a two-parameter least squares in plain Python. The prediction is never used on the cold side, in manual mode, or with a model over 72 h old.
  - **Changes outside the plan**: `RuleAgent` gained a small hook for the error it acts on (no change for L1), `edge_main.py` a `--db` option, and the heartbeat now reports the level in use.

### ✅ [x] Step 10: Vision integration (shadow mode) (done 2026-11-09, without Ahmed's publisher: to confirm at merge)
- **Goal**: consume Ahmed's vision messages (huddling, at walls, panting, quality), handle staleness and the image-quality gate. The L3 output is logged but **not applied**.
- **Files**: `docs/vision-contract.md` (agreed version), `shared/schemas/vision.schema.json`, `edge/spg/agent/vision_ingest.py`, `edge/tests/test_vision_ingest.py`.
- **Tests**:
  - Stale data (> 60 s) is ignored.
  - Bad quality suppresses the indices.
  - Shadow decisions are logged without changing the fan.
  - The test runs on simulator vision and on one of Ahmed's recorded clips.
- **Depends on**: Step 4, **D7**, Ahmed's publisher.
  - **Result**: edge 244 passed. On Ahmed's recording (`cv-feasibility/results/video_test/timeseries.csv`, 180 s, about 245 birds), 18 contract v1 messages. His two lighting events (100–120 s) are flagged and suppressed, and the other 16 windows pass. The activity rise after the light change comes through (0.13 before, 0.49 at its peak). Stale data (> 60 s) is ignored. In shadow mode the fan commands are identical to a run with no vision.
  - **Not proven, to confirm at merge**: no publisher exists. The recording is a commercial house, not the pen, so the flock-size check is switched off for it. It has no boxes (huddling and at-walls stay null on real data) and no quality flag (inferred by the adapter). Only the in-memory bus was used for the recording: the adapter's MQTT publishing was not run.

### ✅ [x] Step 11: L3 behaviour agent (mode C active) (done 2026-11-09 in the simulator; shadow by default until Gate 2)
- **Goal**: vision indices are cross-checked with T/RH. The agent gives at most ±1 stage around L1/L2, never acts on behaviour alone, and never adds ventilation when birds are cold. It is active only in C half-days.
- **Files**: `edge/spg/agent/l3.py`, `config/agent.yaml`, new scenarios `heat_panting.yaml`, `false_panting.yaml`, `huddle_cold.yaml`, `edge/tests/test_l3.py`.
- **Tests**:
  - Property test: |L3 − base| ≤ 1 stage.
  - No +1 stage when T is below the band.
  - Behaviour without T confirmation produces only an observation event.
  - The 3 new scenarios pass.
- **Depends on**: Steps 5, 10, **D9** (thresholds fixed before trials).
  - **Result**: all four tests pass, including a random property test of the ±1 stage limit over 30 runs. `heat_panting`: one extra stage in 119 of 1,201 decisions; felt T in band 24.0 % against 23.2 % in shadow, with more stage changes (1.3 against 0.5 per hour). `false_panting`: no correction, one low-priority observation, nothing pushed. `huddle_cold`: never adds ventilation.
  - **Not proven, to confirm at merge**: the gain above is 0.8 point on a simulated flock whose behaviour curves are invented, so it is no evidence for real birds. On real data today only activity exists, which is not enough evidence for any correction. Weights and thresholds are the proposals of `design_system.md` §5.3, to calibrate at Gate 2 on annotated video. L3 acts through the edge's command, and is not ported to the ESP32 as the design proposed (`correction_c`). The Mosquitto replays were not run.
  - **Changes outside the plan**: the simulator publishes contract v1 and accepts behaviour overrides. `RuleAgent` is unchanged. The test suite went from 5 to 14 min.

### ⬜ [ ] Step 12: Real hardware bring-up (Gate 1)
- **BEFORE STARTING** (done 2026-11-12): the real SMS numbers come from the git-ignored `config/secrets.local.yaml` (template: `config/secrets.local.example.yaml`), not from `config/safety.yaml`. Recipients, in list order: farmer, a helper on the farm, a team member. `edge/tools/export_firmware_config.py` writes them only into the git-ignored `firmware/include/spg_secrets_local.h` (`edge/tests/test_sms_secrets.py`, 3 firmware unit tests). **Decided 2026-11-08: text everyone at once for the pilot** (the current behaviour): if the fan stops, the chicks suffer within about 10 minutes, so nobody should wait for someone else to answer.
- **Goal**: replace the simulated HAL with real drivers (SHT31 + DHT22, PWM fan + tachometer, battery voltage, SMS through the phone gateway) and prove safety on the bench before the chicks arrive.
- **Files**: `firmware/src/drivers/*.cpp`, `firmware/README.md` (wiring), `docs/bench_gate1.md` (results).
- **Tests** (on the bench, results recorded with n):
  - 12 V supply cuts are all detected (power_loss), battery alarms fire at 11.1 V and 10.5 V, with the SMS delay recorded.
  - A blocked fan triggers an SMS.
  - Unplugging the probe or the Pi makes the system fall back to mode A.
  - Boot goes to minimum ventilation.
- **Depends on**: Step 6, D3 (decided), **D4**, D10 (decided), parts bought.
  - **Prepared without hardware, 2026-11-09**: `docs/shopping_list.md`, wiring diagram and pin map in `firmware/README.md`, `docs/bench_gate1.md` ready to fill in. Nothing has been wired or run on an ESP32.
  - **Done 2026-11-09**: `Tachometer` in the HAL, fan-stopped and stuck-on detection from the speed in Python, C++, config, schema (`fan_rpm`) and vectors. No GSM module for the pilot (D10).
  - **Done 2026-11-20 (software)**: every driver for the parts bought (`materiels/`), five ESP32 builds, bench sketches, wiring guide with electrical review, Gate 1 tables for a battery-powered pilot. **Only the physical wiring and the bench tests are left.**

### ⬜ [ ] Step 13 (optional): RL agent in the simulator
- **Goal**: train an RL policy in the simulator, behind the safety layer, and compare it with L1.
- **Files**: `edge/spg/agent/rl/`, `edge/tests/test_rl_safety.py`.
- **Tests**: the safety layer clamps every RL action. RL vs L1 KPIs are reported on all scenarios.
- **Depends on**: Steps 2, 9.

---

## ⚖️ 3. Decisions to take

| # | Decision | Blocks | Needed by |
|---|---|---|---|
| D1 | **Provisional 2026-11-09**: 5-chick pen, project note version A. To confirm with the partner | Steps 9 and 13 | Before the pilot |
| D2 | **Provisional 2026-11-09**: the farm provides a regulated lamp or brooder on its own independent thermostat, outside our system. We only monitor and alert on cold. To confirm with the partner | The start of the pilot | Before the chicks arrive |
| D3 | **Decided 2026-11-12 by the team**: one 12 V DC 4-wire PWM exhaust fan with tachometer (4-pin PWM with tach, 80 or 92 mm), no direct draught on the chicks. **2026-11-20: no relay on the pilot** (PWM through an NPN stage; the safety layer never asks for less than 20 %). Model to be recorded when bought | Step 12 | Done (model when bought) |
| D4 | **Provisional 2026-11-09**: vision runs on a laptop, the edge on the Raspberry Pi. To confirm at merge with Ahmed | Step 12 | At merge |
| D5 | **Wired serial** (decided 2026-11-07; moved to the ESP32's USB port on 2026-11-09: 115200 8N1, JSON lines + CRC16, serial ↔ MQTT bridge on the Pi) | — | Done |
| D6 | **Decided 2026-11-08**: tests on the emulator (`demo-spg`); real Spark project `smart-poultry-guardian` (key in a git-ignored file). Roles: farmer (read, ack, confirm/reject, manual fan) and team (read, confirm/reject). SMS numbers from `config/secrets.local.yaml` **before Step 12**: farmer, farm helper, team member, all texted at once | Step 8 (real project), Step 12 (numbers) | See left |
| D7 | **Provisional 2026-11-09**: contract v1 frozen on our side. Ahmed publishes raw per-zone data (bird count, detections or tracks, activity, image-quality flag), and the edge computes the indices. To confirm at merge | Merge, Gate 2 | At merge |
| D8 | **2026-11-20: no DS18B20 bought for the pilot** (optional, `esp32dev_full`; KPIs then use the control probes and say so). **Decided 2026-11-09: no probe for the surrounding air** (L2 infers it from the trend; `t_out_c` stays null). **Proposed** (to confirm when parts are bought): reference = DS18B20 waterproof probe at chick level, separate from the control probe, KPIs only, optional (`t_ref_c` may be null) | Step 12 (wiring) | Before buying parts |
| D9 | **Decided 2026-11-09, before any trial**: time in band uses the age-curve band, on the reference probe. C is not inferior if C ≥ A − 5 percentage points. False alerts: C ≤ A, counts shown. Fan running time: C at most +10 % over A. Results described without statistical tests. The weights and thresholds of mode C are separate, fixed at Gate 2 | The closed-loop pilot | Done |
| D10 | **Decided 2026-11-12 for the pilot**: SMS through an Android phone as gateway (SMSGate, local-server mode, ESP32 on the phone's hotspot), no GSM module. Gateway test: `/health` OK, test SMS Delivered in about 1.5 s. GSM coverage at the farm was not checked; SIM800L (2G) or A7670E (4G) stay later options (`sms.backend: sim800l`) | Step 12 | Done |

---

## 💡 4. Possible later improvements

- **Surrounding-air probe for L2**: buy a DS18B20 beside the pen (D8 option 1), feed it to the L2 fit as the measured air around the pen (`t_out_c`), and re-run the Step 9 comparison. Closed-loop logs mostly failed the fit's quality gates because that air was not measured. **L2 stays disabled by default (`level: L1`) until it beats L1** on time in band with no more stage changes per hour. Caution: a better fit may not be enough. L2 also tied L1 when it was active (39 % of the time with looser gates), because above the target the pen follows the surrounding air and fans cannot cool below it. So this comparison should also include conditions where the fan has real leverage.
- **Later check on `edge_silent`** (added 2026-11-09: SMS after 90 s without a message from the Pi, masked during a power cut): measure on the bench how long the Pi really takes to boot after a power cut. It must stay under 90 s, or an unneeded SMS goes out.
- **SMS escalation** (text the next person only if nobody acknowledges). Not for the pilot: a stopped fan harms the chicks within about 10 minutes, so everyone is texted at once. It would need new logic in `safety.py` and the firmware.
