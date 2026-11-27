# 🏗️ Smart Poultry Guardian: system architecture

*5 Nov 2026 · branch `ala` · IEEE IAS TSYP14 challenge, field partner: broiler farm in Zaghouan.*

This document describes the system as the repository shows it today. Every statement about status
points to a file. Anything that is a design proposal and not yet in the repository is marked
**(proposal)**. The pilot can show regulation quality, response time and alerting; no growth or
mortality gain is claimed anywhere.

**📚 Sources read for this document**
- Problem framing: `problem.md`, `overview.md`, `anomaly-detection-plan.md`.
- Posters: `poster/final.pdf`, plus the French project note in
  `poster/Régulation intelligente du climat d'un poulailler notre idée et notre projet.pdf`.
- Existing docs: `docs/architecture.md`, `docs/vision-contract.md`.
- Ahmed's vision work: `cv-feasibility/` (code and results).
- Ala's work: `config/`, `shared/schemas/`, `edge/` (code, tests, scenarios), and the READMEs in
  `backend/`, `app/` and `firmware/`.

**🏷️ Status legend**

| Status | Meaning |
|---|---|
| **Implemented** | Code exists in the repository and is covered by tests (on a simulated clock). |
| **Simulated** | The behaviour exists only as a simulator model that stands in for hardware or people. |
| **Planned** | Described in a repository document or README, with no code yet. |
| **Missing** | Required by the brief, the poster or this architecture, but neither coded nor planned in any repository file. |

> [!NOTE]
> 🕰️ The statuses in this document are as of **5 Nov 2026**. Many parts marked *planned* here were built and tested by 9 Nov (MQTT runtime, edge API, Firebase bridge, firmware, Flutter app, L2, L3). [ROADMAP.md](ROADMAP.md) §0–1 has the current state.

---

## 📦 1. Component status

### 🤝 1.1 Shared contract, configuration and documentation

| Component | Owner | Status | Proof (paths) | Notes |
|---|---|---|---|---|
| Problem, AS-IS, state of the art, alternatives | Team | Implemented (docs) | `problem.md`, `overview.md`, `anomaly-detection-plan.md`, `poster/final.pdf` | The poster selects "Approach C built on A" (behaviour-in-the-loop on top of age-curve control). |
| Project note: scope, modes A/C, validation gates, KPIs | Ala | Implemented (doc) | `poster/Régulation intelligente du climat d'un poulailler notre idée et notre projet.pdf` | Defines the A vs C comparison, the 3 gates and the "never deprive chicks of heat" rule. |
| Software architecture (previous version) | Ala | Implemented (doc) | `docs/architecture.md` | This file extends it; it does not replace it. |
| Vision ↔ control interface | Ala + Ahmed | Planned (draft contract) | `docs/vision-contract.md`, `shared/schemas/vision.schema.json` | Not yet agreed with Ahmed; 5 open questions. |
| Message schemas (JSON Schema 2020-12) | Ala | Implemented | `shared/schemas/*.schema.json` (11 files), `edge/spg/schemas.py`, `edge/tests/test_scenarios.py` | Every message produced in simulation is validated. The schemas are **fan-only** (see §3.0). |
| Farm, age curve, agent, safety, alarm config | Ala | Implemented, **placeholder values** | `config/farm.yaml`, `config/age_curve.yaml`, `config/agent.yaml`, `config/safety.yaml`, `config/alarms.yaml` | Age curve in the Ross shape, to replace with the partner's strain guide. SMS recipients are placeholders. |

### 🧠 1.2 Ala: control agent, safety layer and simulator

| Component | Owner | Status | Proof (paths) | Notes |
|---|---|---|---|---|
| Config loader, age-curve interpolation | Ala | Implemented | `edge/spg/config.py`, `edge/tests/test_climate_config.py` | |
| Psychrometrics, stress index (felt T, broiler THI) | Ala | Implemented | `edge/spg/climate.py` | Default `rh_adjusted`, with `apply_when_dry: false`. |
| Hardware abstraction layer (5 interfaces) | Ala | Implemented (interfaces only) | `edge/spg/controller/hal.py` | Interfaces: THSensor, Actuator (fan), Tachometer, PowerMonitor, SmsModem. Actuator registry: only the `fan` kind is supported; other kinds are rejected until they have safety rules (ROADMAP Step 1). |
| Safety controller, Python reference of the ESP32 logic | Ala | Implemented (runs in the simulator only) | `edge/spg/controller/safety.py`, `edge/tests/test_safety.py` | Sensor validation, modes, clamps, cold lockout, heat emergency, slew limit, fan and power supervision, SMS logic. |
| ESP32 firmware (C++ port of `safety.py`) | Ala | Planned | `firmware/README.md` | Waits for hardware. No PlatformIO project yet. |
| Real drivers: SHT31/DHT22, relay and PWM, tachometer, mains opto, SIM800L/A7670 | Ala | Planned | `firmware/README.md` (table), `docs/wiring/guide.md` | No part is confirmed. |
| Simulated HAL: sensor faults, fan, current, mains, SMS | Ala | Simulated | `edge/spg/sim/hal_sim.py` | |
| House thermal and moisture model, weather | Ala | Simulated, uncalibrated | `edge/spg/sim/house.py` | **Models a farm heater (8 kW, gas moisture).** This conflicts with the "no heater" constraint (§2.1). |
| Flock behaviour and vision message generator | Ala | Simulated | `edge/spg/sim/birds.py` | Publishes in the draft vision format. |
| Simulated farmer (delivery latency, ack, verdict) | Ala | Simulated | `edge/spg/sim/runner.py` | |
| Fault injection and 9 scenarios | Ala | Implemented (simulation) | `edge/scenarios/*.yaml`, `edge/spg/sim/runner.py`, `edge/spg/sim/run.py` | Includes `heater_failure_night`, which assumes a heater exists. |
| L1 rule agent (staged fans, hysteresis, dwell, cold and humidity rules) | Ala | Implemented | `edge/spg/agent/rules.py`, `edge/tests/test_agent.py` | `config/agent.yaml` `level: L1`. |
| Climate condition monitor (heat, cold, high and low humidity) | Ala | Implemented | `edge/spg/agent/monitor.py` | |
| L2 predictive agent | Ala | Planned | `docs/architecture.md` §2 table, `config/agent.yaml` (comment on `level`) | No design or code. |
| L3 behaviour agent ("mode C") | Ala | Planned | `docs/vision-contract.md`, `docs/architecture.md` §2 | Depends on `thermal_behaviour` from vision. |
| A vs C alternation (half-day schedule, transition exclusion) | Ala | **Missing** | Required by the project note (validation rules); not in the code or the docs | Needed for the core pilot comparison. |
| Event manager (ISA-18.2 states, flood control, escalation, feedback) | Ala | Implemented | `edge/spg/events.py`, `edge/tests/test_events.py` | |
| Pilot KPIs from logs | Ala | Implemented | `edge/spg/kpi.py` | |
| Independent reference thermometer as a KPI input | Ala | **Missing** | Required by the project note (KPI table); no field in `telemetry.schema.json` | Time-in-band must be measured on a probe that is not the control probe. |

### 📡 1.3 Ala: runtime, backend and app

| Component | Owner | Status | Proof (paths) | Notes |
|---|---|---|---|---|
| Mosquitto broker, ACLs, retained/LWT topics | Ala | Planned | `docs/architecture.md` §3 | No broker config in the repository. |
| Edge MQTT runtime (agent, events and a simulated ESP32 over a real broker) | Ala | Planned | `docs/architecture.md` §2; `edge/pyproject.toml` (optional `mqtt` extra, paho-mqtt) | No Python file imports paho-mqtt. |
| Edge API (FastAPI + SQLite) | Ala | Planned | `backend/README.md` | |
| Firebase bridge (Firestore, FCM, store-and-forward) | Ala | Planned | `backend/README.md` | |
| Cloud "farm offline" watchdog | Ala | Planned | `backend/README.md`, `docs/architecture.md` §7 | See the Spark-plan constraint in §3.3. |
| Firebase project, security rules, role model | Ala | **Missing** | none | Roles are named in `docs/architecture.md` §3; no rules exist. |
| Flutter app (live, history, alerts, control) | Ala | Planned | `app/README.md` | No Flutter project. |
| Clip storage and serving for health alerts | Ala + Ahmed | Planned (proposal stage) | `docs/vision-contract.md` (question 4) | |
| Deployment packaging (compose file, service units), CI | Ala | **Missing** | none | |

### 👁️ 1.4 Ahmed: computer vision

| Component | Owner | Status | Proof (paths) | Notes |
|---|---|---|---|---|
| YOLO11n broiler detector fine-tuned on PIO | Ahmed | Implemented (feasibility) | `cv-feasibility/model/yolo11n_pio_epoch2.pt`, `cv-feasibility/scripts/train_pio.py`, `cv-feasibility/results/eval_results.json` | mAP50 0.882 (0.888 leakage-free). 2 epochs. Counting error ≈ 19 %. |
| Detection + ByteTrack + 3-zone optical-flow activity + immobility flag on CCTV video | Ahmed | Implemented (feasibility script) | `cv-feasibility/scripts/video_test.py`, `cv-feasibility/results/video_test/summary.json`, `timeseries.csv` | 93 ms per sampled frame on a laptop. Median track life 5.8 s. |
| Publisher in the contract format (`farm/{farm}/zone/{z}/vision`) | Ahmed | **Missing** | none | The script writes CSV, MP4 and JSON files only. |
| `thermal_behaviour` indices (huddling, at_walls, panting, normalised activity) | Ahmed or Ala | **Missing** | Open question 1 in `docs/vision-contract.md` | The CSV has raw `activity_z1..3` and `count_z1..3`, not the contract fields. |
| `health_alerts` with `track_id` and `clip_url` | Ahmed | **Missing** | none | The immobility flag exists but is not baselined (the README shows it flagging resting birds). |
| Panting detection | Ahmed | **Missing** | Poster §5 and §8 list panting | `anomaly-detection-plan.md` §4.1 rates it "optional, needs a close camera". |
| Zaghouan dataset, local fine-tune, day-split evaluation | Ahmed + Ala | Planned | `anomaly-detection-plan.md` §5–6 | Needs filming consent. |
| Edge-board deployment (Raspberry Pi) | Ahmed | **Partial** | Raspberry Pi 4B 8 GB benchmarked on 12 Nov 2026 (`cv-feasibility/results/pi4_benchmark/`), plus 10-minute replays and a two-camera soak test (`cv-feasibility/results/latest_replay_report.md`) | Flock indices fit: 1.12 fps at 640 px with tracking, 570–770 MB of RAM. Per-bird tracking (about 5 fps) does not. Needs active cooling. The Pi is not yet set up as the permanent farm box (services at boot). |
| Image-quality gate (lighting jumps → suppress behaviour alarms) | Ahmed | **Missing** (recommended) | `cv-feasibility/README.md` ("Data-quality gating is required") | |

**Housekeeping.**
- `IAS_TSYP14/` is a nested git clone of the same history (poster, `cv-feasibility`, docs). It is
  staged as a gitlink (`AM IAS_TSYP14`). It duplicates the root folders and should be removed or
  made a proper submodule.
- `runs/` (simulation outputs) is git-ignored.

---

## 🗺️ 2. Overall architecture blueprint

### 📐 2.1 Scope, constraints and documented inconsistencies

**Problem (poster §1).** Heat and cold stress are detected too late. The farmer checks 2–4 times a
day, and the thermostat reads air temperature, not the birds' response.

**Selected approach (poster §7).** Approach C (behaviour-in-the-loop) built on Approach A (age-curve
climate control):
- **"AI proposes, the controller disposes"** (`anomaly-detection-plan.md` §2.1).
- Mode A runs inside C, both as the fallback and as the test baseline.

**Hard constraint for this architecture.** The farm has **one actuator: one ventilation fan**. It
has no heater and no cooling pads. The design must therefore:
- control only that fan;
- keep minimum ventilation in the cold (never chill the chicks);
- detect and alert on cold;
- accept future actuators without a redesign.

**The repository and the documents disagree in several places.** Each point is listed as an
unresolved decision in §4.3.

| Topic | Source A | Source B | Effect on the architecture |
|---|---|---|---|
| Heating | The poster (§1, §8) and the project note (version A) include a "regulated heat source with an independent backup thermostat". The simulator models an 8 kW farm heater (`edge/spg/sim/house.py`) and a `heater_failure_night` scenario. | **There is no heater.** | With no heat source, cold is the main winter risk, and the fan can only reduce heat loss. The system can only hold minimum ventilation and alert. The simulator's heater, the `heater_failure_night` scenario and the "check heater" alarm text in `safety.py` describe hardware that does not exist. |
| Pilot size | Project note and poster: **5 chicks, 0.5 m² pen, 2 weeks** | `config/farm.yaml`: **300 birds**, placement on 2026-11-16 | Changes the house model, the vision density, the fan sizing and the min-vent numbers. |
| Fans | Project note: "1 to 2 × 12 V exhaust fans" | Constraint: one fan | A single fan means one actuator channel and no redundancy. Whether it is 12 V DC or mains AC decides PWM vs relay (§3.2). |
| Edge hardware | Project note budget: Raspberry Pi 4 (2 GB). Alternative in the note: an ESP32 plus an existing PC. The team now uses a Raspberry Pi 4B **8 GB** (owned and benchmarked). | `docs/architecture.md`: ESP32 + edge box (Raspberry Pi or laptop) | The edge box must run Mosquitto, the agent, the API, the bridge and possibly YOLO: about 1.2–1.7 GB together (estimate; vision measured at 570–770 MB). The 8 GB Pi 4B has room. A 1 GB Raspberry Pi 5 was ruled out: it would need swap on the SD card. |
| "L1/L2/L3" naming | Poster §8 and anomaly plan: ISA-95 levels (L0 sensors, L1 deterministic controller, L2 AI supervisor, L3 app) | Brief and code: agent levels (L1 rules, L2 predictive, L3 behaviour) | The same labels mean different things. This document writes **"agent L1/L2/L3"** for intelligence levels and **"ISA-95 level n"** for the control hierarchy. |
| Disease and health | Project note: health signs are an extension, never a diagnosis | Brief: `health_alerts` with farmer confirm/reject | Consistent, as long as health alerts stay advisory events and never drive the fan. |

### 🧱 2.2 Layered view (ISA-95 levels)

```mermaid
flowchart TB
  subgraph L0["ISA-95 level 0: field devices (planned, simulated today)"]
    TH1["T/RH probe s1<br/>SHT31 or DHT22"]
    TH2["T/RH probe s2"]
    REF["Reference thermometer<br/>(KPI only, missing)"]
    CUR["Fan tachometer<br/>GPIO34, 2 pulses per turn"]
    MAINS["Mains sense<br/>opto-isolated"]
    FAN["Single 12 V 4-wire PWM fan<br/>behind a relay"]
    CAM["Camera ~1 m above pen<br/>(poster section 8)"]
    GSM["GSM modem<br/>SIM800L / A7670"]
  end

  subgraph L1["ISA-95 level 1: ESP32 safety controller (reference implemented in Python, firmware planned)"]
    SAFE["Sensor validation, modes, hard limits,<br/>fallback thermostat, supervision, SMS"]
  end

  subgraph L2["ISA-95 level 2: edge box (agent and events implemented, runtime planned)"]
    MQ["Mosquitto broker (planned)"]
    AG["Agent L1 rules (implemented)<br/>L2 predictive, L3 behaviour (planned)"]
    MON["Climate monitor + event manager<br/>(implemented)"]
    API["Edge API FastAPI + SQLite (planned)"]
    BR["Firebase bridge (planned)"]
    VIS["Vision pipeline YOLO11n + tracking<br/>(Ahmed, feasibility only)"]
  end

  subgraph L3["ISA-95 level 3: cloud and farmer (planned)"]
    FB["Firebase: Auth, Firestore, FCM"]
    APP["Flutter app (fl_chart)"]
    WD["Farm-offline watchdog"]
  end

  TH1 -- I2C --> SAFE
  TH2 -- I2C --> SAFE
  CUR -- ADC --> SAFE
  MAINS -- GPIO --> SAFE
  SAFE -- "GPIO relay / PWM" --> FAN
  SAFE -- "UART AT commands" --> GSM
  GSM -. SMS .-> PHONE["Farmer phone"]
  CAM -- "RTSP / CSI" --> VIS
  SAFE <-- "MQTT over Wi-Fi" --> MQ
  MQ <--> AG
  MQ <--> MON
  MQ <--> API
  VIS -- "MQTT vision" --> MQ
  API <--> BR
  BR <-- "HTTPS (Admin SDK)" --> FB
  FB <--> APP
  FB -. push .-> PHONE
  WD --- FB
  REF -.-> API
```

**How to read it:** the four boxes are the four ISA-95 levels, from the field devices at the top to the farmer's phone at the bottom. Labels on the arrows are the physical link (I2C, UART, MQTT, HTTPS). Note the two dotted arrows into the farmer's phone: one by SMS straight from the ESP32's GSM modem, one by push through the cloud. The first works even if the edge box and the internet are both down.

**Principles.** These are taken from `docs/architecture.md` §1 and they hold for every component below.

1. **The farm regulates on its own.** The ESP32 keeps the fan safe with no edge box and no internet.
   The edge box keeps the agent, logs and alarms running with no internet.
2. **Safety is separate from intelligence and always wins.** The agent only proposes a fan %, and
   the controller clamps it.
3. **Everything is explainable and measured.** There is one decision record per agent cycle and one
   Event per situation, and the KPIs come from logs only.
4. **Numbers live in `config/`.**
5. **Claims stay within regulation quality, response time and alerting.**

### 👥 2.3 Responsibilities

| Area | Ala | Ahmed |
|---|---|---|
| Sensors, fan, current, mains, GSM (HAL + firmware) | ✔ | |
| Safety layer and fallback thermostat | ✔ | |
| Agent L1/L2/L3, climate monitor, events, KPIs | ✔ | |
| MQTT infrastructure, edge API, Firebase bridge | ✔ | |
| Flutter app | ✔ | |
| Detector, tracker, behaviour indices, health alerts, clips | interface only | ✔ |
| Vision → MQTT publisher in the agreed contract | interface only | ✔ |

**Ownership note.**
- The repository and the poster do not name Ahmed. The poster lists R. Touati, A. Jouili and two
  placeholders, and `anomaly-detection-plan.md` §6 assigns "vision" to Ala.
- The split above comes from the project brief, and it should be written into the repository
  (§4.3, D10).

### 🔌 2.4 Communication protocols

| Link | Protocol | Payload | Status |
|---|---|---|---|
| T/RH probes → ESP32 | I²C (SHT31, preferred) or DHT single-wire (DHT22) | raw T, RH | Planned |
| Fan tachometer → ESP32 | Pulses on GPIO34, 10 kΩ pull-up to 3V3 | rpm | Planned |
| Mains sense → ESP32 | GPIO through an opto-isolator | ok / lost | Planned |
| ESP32 → fan | PWM 25 kHz on GPIO25, relay on the 12 V line (GPIO26) | % → duty | Planned |
| ESP32 → GSM | UART AT commands | SMS text | Planned |
| ESP32 ↔ edge | MQTT 3.1.1/5 over Wi-Fi (LAN), JSON validated against `shared/schemas/` | telemetry, alarms, commands, heartbeat | Topics and schemas implemented; transport planned |
| Camera → vision | RTSP (IP camera) or the CSI ribbon (Raspberry Pi camera) | 1080p video, sampled at 1–5 fps | Feasibility only (`video_test.py` reads files; the RTSP URL form is documented) |
| Vision → edge | MQTT `zone/{z}/vision`, about every 10 s, QoS 0 | `vision.schema.json` | Contract drafted; publisher missing |
| Edge ↔ Firebase | HTTPS through the Firebase Admin SDK (Firestore writes, FCM sends) and Firestore listeners for commands and feedback | state, history, events, commands | Planned |
| Firebase → phone | FCM push | notification + event id | Planned |
| App ↔ Firebase | Firebase Auth (ID token) + Firestore SDK | reads, command and feedback writes | Planned |
| ESP32 → phone | SMS over GSM | critical alarm text | Logic implemented, modem simulated |

**MQTT topic map.** All topics sit under `farm/{farm_id}/`. This is the implemented contract from
`docs/architecture.md` §3.

| Topic | From → to | Schema | QoS / retain | Rate |
|---|---|---|---|---|
| `zone/{z}/telemetry` | ESP32 → edge | `telemetry` | 0 | 10 s |
| `zone/{z}/alarm` | ESP32 → edge | `alarm` | 1 | on change, replayed on reconnect |
| `zone/{z}/status` | ESP32 → all | `{"online": bool}` | 1, retained, LWT | on change |
| `zone/{z}/cmd/agent` | agent → ESP32 | `agent_command` | 1 | 30 s, TTL 120 s |
| `zone/{z}/cmd/manual` | app → backend → edge → ESP32 | `manual_command` | 1 | on demand |
| `zone/{z}/alarm_ack` | edge → ESP32 | `alarm_ack` | 1 | on farmer ack |
| `zone/{z}/agent/decision` | agent → log/app | `decision` | 0 | 30 s |
| `zone/{z}/vision` | vision → edge | `vision` | 0 | about 10 s |
| `edge/heartbeat` | edge → ESP32 | `edge_heartbeat` | 1, retained, LWT | 10 s |
| `events` | edge → backend/app | `event` | 1 | on change |
| `events/{id}/feedback` | app → backend → edge | `event_feedback` | 1 | on farmer action |

### 🔀 2.5 Data flows

**Normal control cycle.** The rates come from `config/farm.yaml` `timing`.

```mermaid
sequenceDiagram
  participant S as Sensors and fan current
  participant C as ESP32 safety controller
  participant B as Mosquitto
  participant A as Agent (edge)
  participant M as Monitor + Event manager
  participant BR as Firebase bridge
  participant P as App
  loop every 5 s (controller tick)
    S->>C: T/RH x2, amps, mains
    C->>C: validate, choose mode, clamp, supervise
  end
  C->>B: telemetry (every 10 s)
  B->>A: telemetry
  B->>M: telemetry
  A->>A: felt T, error, stage (every 30 s)
  A->>B: agent/decision (reasons + explanation)
  A->>B: cmd/agent {fan_pct, stage, seq, ttl 120 s}
  B->>C: cmd/agent
  C->>C: clamp to age limits, cold lockout, slew limit
  M->>B: events (on change)
  B->>BR: telemetry (downsampled), decisions, events
  BR->>P: Firestore documents + FCM for priority medium and above
```

**Critical alarm with fallback paths.** This is the fan-failure path, as implemented in `safety.py`
and `events.py` and exercised by `edge/scenarios/fan_failure.yaml`.

```mermaid
sequenceDiagram
  participant C as ESP32
  participant E as Edge (events)
  participant F as Firebase/FCM
  participant P as Farmer phone
  C->>C: fan commanded, current below 40 % of expected for 20 s
  C->>E: alarm fan_stopped (critical, QoS 1)
  E->>E: Event ACTIVE_UNACK, never held by flood control
  E->>F: event + push
  F->>P: notification
  alt farmer acks within 120 s
    P->>F: feedback ack
    F->>E: feedback
    E->>C: alarm_ack
  else no ack within 120 s, or app unreachable for 30 s
    C->>P: SMS through GSM (repeats every 30 min until acked)
  end
```

**Manual command path.** This path is planned. The ESP32 part is implemented.

```mermaid
sequenceDiagram
  participant P as App
  participant F as Firestore
  participant BR as Bridge (edge)
  participant B as Mosquitto
  participant C as ESP32
  P->>F: commands/{id} {mode MANUAL, fan_pct, uid} (Auth ID token)
  F->>BR: listener
  BR->>BR: check role, schema, expiry, rate limit
  BR->>B: zone/z/cmd/manual (user, reason)
  B->>C: cmd/manual
  C->>C: MANUAL holds until explicit AUTO, hard limits still apply (cold lockout too)
  C->>B: telemetry mode=MANUAL, overrides[]
  BR->>F: command status = applied / clamped
```

**Shared Event object.** This is `shared/schemas/event.schema.json`, and every KPI comes from it.
It records:
- what was seen (`observed`), the cause (`diagnosis`) and the actions taken (`actions[]`);
- recovery (`outcome`) and the farmer's verdict (`verdict`);
- the ISA-18.2 `state`;
- the timestamps `onset → detected → alerted → delivered → acked → cleared`, which give the latency KPIs.

### 🔧 2.6 Hardware

Nothing is confirmed. The list below is the planned bill of materials from `firmware/README.md` and
the project note.

| Function | Planned part | Notes |
|---|---|---|
| Controller | ESP32 (PlatformIO, Arduino framework) | Watchdog on. The relay defaults to minimum ventilation on reset. |
| T/RH | 2 × SHT31 (preferred) or DHT22 at bird height | Two probes allow fusion and disagreement checks (`max_disagreement_c` 2.0). |
| Reference T | Independent thermometer (project note) | Used for KPIs only. Missing from the schemas. |
| Fan driver | 12 V 4-wire PWM fan, relay on its 12 V line | Single fan (D3, decided 2026-11-12: 4-pin PWM with tach, 80 or 92 mm; model to be recorded when bought). |
| Fan feedback | Fan tachometer | The "relay on" signal proves nothing (`overview.md` §7). |
| Mains sense | Opto-isolated mains detector | |
| GSM | SIM800L or A7670 | Needs its own 2 A supply. Coverage at the farm is unverified. |
| Controller UPS | Small battery for the ESP32 and the modem | Otherwise the power-cut SMS cannot leave (project note). Not sized yet. |
| Edge box | Raspberry Pi 4/5, or a laptop | Runs Mosquitto, agent, API, bridge and possibly vision. |
| Camera | Raspberry Pi camera (5 MP) or a 1080p IP camera, about 1 m above the pen | Night and IR operation are not addressed. |

### 🔐 2.7 Security

| Layer | Measure | Status |
|---|---|---|
| MQTT | Per-device username and password, plus topic ACLs. The ESP32 may publish only its zone's telemetry, alarm and status. Only the bridge may publish `cmd/manual`. | Planned (`docs/architecture.md` §3) |
| MQTT transport | LAN only. No port is forwarded. TLS on the LAN (proposal). | Missing |
| Commands | Schema validation, `seq` monotonicity and a TTL on `cmd/agent`. The ESP32 enforces the hard limits whatever arrives. | Implemented in `safety.py` (seq, TTL, clamps) |
| App | Firebase Auth. The app never speaks MQTT. Manual commands are checked by role in the bridge. | Planned |
| Firestore | Security rules: a user reads only their own farm, and writes only to `commands` and `feedback`, with field validation. | Missing |
| Secrets | Firebase service-account key on the edge box only. SMS numbers in config. Never in the app. | Missing (no secrets handling yet) |
| Reference | IEC 62443, cited in the project note ("to confirm") | Not applied yet |
| Safety by design | The safety controller does not trust the agent, the app or the network. The worst that a compromised edge can do is choose a fan % inside `[min_vent, max_fan]`, and the cold lockout and heat emergency still apply. | Implemented (reference) |

### 📴 2.8 Offline operation

| Failure | What keeps running | Who tells the farmer | Status |
|---|---|---|---|
| Internet down | ESP32 + edge: agent, events and the local API all run. The bridge queues data. | SMS after 30 s for critical alarms (`cloud_ok=false` in the heartbeat) | Implemented in simulation (`power_cut_offline.yaml`) |
| Edge box down, or agent crash | The ESP32 drops to the FALLBACK thermostat after the command TTL (120 s) | The ESP32 sends SMS for critical alarms after 30 s. The edge-down state itself is not reported. | Implemented (sim). Watchdog missing. |
| Mains lost | The ESP32 and the modem, *if* they have a UPS (not sized). The fan stops. | `power_loss` (critical) → SMS | Logic implemented. UPS missing. |
| GSM down | Everything else | Push only | Simulated (`gsm_down` fault) |
| One probe bad | The other probe | `sensor_degraded` (medium) after 60 s | Implemented |
| Both probes bad | Hold the last output, never below minimum ventilation | `sensor_failure` (critical) → SMS | Implemented |
| Vision down or stale for more than 60 s | Agent L1 on sensors only | Nothing today. A "vision stale" advisory is proposed. | Contract only (`vision_stale_s` in `config/farm.yaml`) |
| Firebase quota exhausted | Local operation | SMS for critical alarms | Missing (no quota handling) |

---

## 🛠️ 3. Ala's detailed technical architecture

### 🌀 3.0 Fan-only design and future actuators

**Fan-only behaviour that already holds in the code:**
- **Above the band:** the agent steps the fan up (stages 1–5). Felt T includes humidity only when the
  air is humid.
- **Inside the band:** the agent holds the stage, with hysteresis and dwell.
- **Below the band,** meaning felt T below the band *or* air T below `t_low` (`rules.py`):
  - the agent drops straight to stage 0, which is minimum ventilation from the age curve;
  - the safety layer independently applies `COLD_LOCKOUT` (air below target − 1 °C → minimum, in
    manual mode too);
  - `cold_stress` (high priority) and `cold_emergency` (critical, target − 4 °C) **alert only**,
    because nothing can add heat.
- **Humid air:** +1 stage only if the birds are not on the cold side (`HUMID_BUT_COLD`).
- **Dry air:** a `low_humidity` advisory only. The fan cannot humidify.

**What has to change because there is no heater.** These items are text and simulator changes, not a
redesign:
- The diagnosis text "check heater" (`safety.py`, `monitor.py`) should become "no heat source:
  check the house and the birds".
- The heater model in `house.py` should default to off, and `heater_failure_night.yaml` should be
  reframed as "cold night, no heat".
- The cold scenarios are now the most important ones for a November–December pilot with young
  chicks.

**Minimum ventilation with one fan.**
- `min_vent_pct` (5–20 %) means a duty cycle **only if the fan can modulate**.
- If the fan is on/off (relay, AC), minimum ventilation has to be a **timer cycle**, for example
  ON for *x* s in every 5 min.
  - The `FanDriver` interface allows this ("A relay driver maps this to on/off (or stages)").
  - The cycle length and the effect on `fan_stopped` detection (current is expected only while the
    fan is ON) are **missing** and have to be designed when the fan is known (D3).

**Extensibility for future actuators.** The current hooks are thin:

| Element | Today | Needed for a heater or pads without a redesign **(proposal)** |
|---|---|---|
| HAL | `ControllerHal.extra: dict` (unused) | A generic `Actuator` protocol (`kind`, `set(value)`, `feedback()`) plus a registry, keeping `fan` as the first instance |
| Safety | Fan-specific clamps and supervision | Per-actuator limit sets and supervision in `safety.yaml`, plus **cross-actuator interlocks** (e.g. no pads below band, heater and fan-above-min-vent mutual rules, no heater when `sensor_failure`) |
| Agent | Stages map to fan % | The agent outputs an action vector; each level adds actuators through config, not code |
| Schemas | `agent_command.fan_pct`, `telemetry.fan_*` (required) | An additive optional `actuators: {fan:{…}, heater:{…}, pads:{…}}` object with a `schema_version` field. Keep the `fan_*` fields for compatibility. |
| App | Fan-only control screen | Render controls from `actuators` in the zone state |

### 🤖 3.1 Intelligent fan-control agent (agent L1 / L2 / L3)

```mermaid
flowchart LR
  TEL["telemetry<br/>T, RH, mode, fan %, sensor status"] --> IDX["Stress index<br/>felt T = T + 0.22 (RH - 60) if RH above 60"]
  CURVE["age_curve.yaml<br/>target, band, RH band,<br/>min_vent, max_fan"] --> IDX
  IDX --> ERR["error = index(T,RH) - index(target, 60 %)"]
  ERR --> L1["Agent L1 rules<br/>stages 0-5, band-fraction thresholds,<br/>hysteresis 0.4 C, dwell 180 s, max step 1"]
  PRED["Agent L2 predictive<br/>(planned)"] -. "earlier step up/down" .-> L1
  BEH["Agent L3 behaviour<br/>(planned, mode C)"] -. "bounded +/-1 stage, needs T/RH agreement" .-> L1
  VISMSG["vision thermal_behaviour"] -.-> BEH
  L1 --> CMD["cmd/agent<br/>fan_pct, stage, seq, ttl"]
  L1 --> DEC["agent/decision<br/>inputs, reasons, explanation"]
  CMD --> SAFE["ESP32 clamps<br/>(always wins)"]
```

**How to read it:** follow the solid line from left to right. Temperature and humidity become one *felt temperature*, its gap to today's target becomes an *error*, and the L1 rules turn that error into a fan stage. The dotted inputs (L2 prediction, L3 behaviour) can only nudge L1, never replace it. Every cycle ends in two outputs: a command, which the ESP32 may still clamp, and a decision record that explains why.

**🔁 Common to all levels.**
- **Output:** one `agent_command` (the fan % for a stage) plus one `decision` record per cycle
  (30 s).
- **Explainability:** every decision carries reason codes (`FELT_T_ABOVE_THRESHOLD`,
  `COLD_MIN_VENT`, `HUMIDITY_EXTRA_VENT`, `HUMID_BUT_COLD`, `DWELL_HOLD`, `IN_BAND_HOLD`,
  `MANUAL_ACTIVE`, `NO_VALID_SENSOR`, …) and a plain-language explanation.
- **Shared rules:**
  - A higher level may only **shift the L1 stage within ±1** and only inside the age limits.
  - It can never act when the birds are on the cold side.
  - If its inputs are stale, it falls back to L1.
  - The `level` field in `decision.schema.json` already accepts `L1-rules | L2-predictive | L3-behaviour`.

| | **Agent L1: rules** | **Agent L2: predictive** | **Agent L3: behaviour (mode C)** |
|---|---|---|---|
| Status | **Implemented, tested** (`edge/spg/agent/rules.py`, `monitor.py`, `config/agent.yaml`) | **Planned**, not designed in the repository | **Planned** (`docs/vision-contract.md`) |
| Technology | Python 3.11, pure functions on telemetry | Python. Short-horizon model **(proposal)**: a first-order or ARX fit of felt-T error on fan %, recent trend and outdoor T, refitted daily from the SQLite history | Python rules over `thermal_behaviour`, gated by T/RH |
| Responsibility | Keep felt T inside the age band with few fan changes | Act earlier: step up when the predicted error crosses the next threshold within *H* min, and step down early when it is falling | Use the birds as a second sensor: confirm or question the climate decision |
| Inputs | `telemetry`, `age_curve.yaml`, `agent.yaml` | L1 inputs + error history + **outdoor T (no sensor or source exists: missing)** | L1 inputs + `vision.thermal_behaviour` (huddling, at_walls, panting, activity) + `vision_stale_s` |
| Outputs | stage 0–5 → fan %, decision record | The same, with the prediction in `reasons` | The same, with the behaviour evidence in `inputs.behaviour` and `reasons`; `behaviour_not_climate` events (low priority, already in `config/alarms.yaml`) |
| Guard rails | Cold → stage 0 at once. Humidity +1 only if not cold. Dwell 180 s, 1 step per change. | Same clamps. The prediction cannot override the cold rule. Disabled if the model fit is poor (proposal: residual threshold in config). | Never acts on behaviour alone. Huddling or cold-side evidence can only **lower** ventilation to stage 0, never raise it. At_walls must exclude feeder and drinker zones (vision-contract question 2). |
| Validation | 59 tests and 9 scenarios. warm_day: 99.9 % felt T in band, 0.42 stage changes/h | Replay against the simulator first, then against real logs | **A vs C comparison** (project note): alternate per half-day with the order reversed daily, exclude transitions, compare the error to the age target, and fix success thresholds before the trials. **Scheduler missing.** |
| Dependencies | `config/`, `climate.py` | SQLite history (edge API), an outdoor T source | Ahmed's publisher, the agreed contract, annotated videos to calibrate the indices (project note, gate 2) |

**A vs C operation (missing, proposal).**
- An `agent.yaml` key such as `mode_schedule` would alternate `L1` and `L3` per half-day and stamp
  the active mode into each `decision`, so that `kpi.py` can split the KPIs by mode.
- `kpi.py` would also need a "transition exclusion" window.
- KPIs should use the **reference thermometer** when it is present.

### 🛡️ 3.2 ESP32 safety layer

**📍 Status.**
- The logic is implemented and tested in `edge/spg/controller/safety.py`. It is the reference for
  the firmware.
- The firmware itself is planned (`firmware/README.md`): a PlatformIO port with the same five HAL
  interfaces, and the scenarios replayed as native test vectors so that the C++ code and the Python
  code agree.

**⏱️ Tick order (5 s).**

```mermaid
flowchart TB
  A["1. Sensor validation per probe<br/>range, jump vs last VALID value (3 C/min),<br/>stale 60 s, stuck 900 s; fuse valid probes;<br/>spread above 2 C = degraded"] --> B{"valid probe?"}
  B -- none --> H["sensor_failure (critical)<br/>hold last output, never below min_vent"]
  B -- yes --> M["2. Mode<br/>MANUAL until explicit AUTO;<br/>AUTO if agent cmd fresh (TTL 120 s);<br/>else FALLBACK thermostat"]
  H --> M
  M --> R["requested fan %"]
  R --> C1["3a. Clamp to age limits<br/>[min_vent_pct, max_fan_pct]"]
  C1 --> C2["3b. Cold lockout<br/>air below target - 1 C -> min_vent (also in MANUAL)"]
  C2 --> C3["3c. Heat emergency<br/>air above target + 5 C or above 35 C -> 100 %"]
  C3 --> C4["3d. Slew limit 30 %/min"]
  C4 --> OUT["FanDriver.set_pct"]
  OUT --> S["4. Supervision<br/>fan_stopped: current below 40 % of expected for 20 s<br/>fan_stuck_on: above 0.3 A when off<br/>power_loss: mains lost 2 s (suppresses fan_stopped)<br/>cold_emergency: target - 4 C (alarm only)"]
  S --> SMS["5. SMS for critical alarms<br/>unacked 120 s, or app unreachable 30 s;<br/>repeat every 30 min"]
```

**How to read it:** this runs top to bottom every 5 s. Steps 3a–3d are a chain of filters on the requested fan %: whatever the agent or the farmer asked for, the value that reaches the fan has passed the age limits, the cold lockout, the heat emergency and the slew limit, in that order. Supervision then checks that the fan really did what it was told.

**🔄 Modes.**

```mermaid
stateDiagram-v2
  [*] --> FALLBACK: boot
  FALLBACK --> AUTO: 2 fresh agent commands
  AUTO --> FALLBACK: no fresh command for 120 s (TTL)
  AUTO --> MANUAL: cmd/manual MANUAL
  FALLBACK --> MANUAL: cmd/manual MANUAL
  MANUAL --> AUTO: cmd/manual AUTO (explicit)
  note right of MANUAL
    Hard limits still apply,
    including the cold lockout
  end note
  note right of FALLBACK
    Thermostat on air T: stage k
    when T above target + [1,2,3,4,5] C,
    hysteresis 1 C
  end note
```

**How to read it:** the controller always boots into FALLBACK, its own simple thermostat. It moves to AUTO only after hearing from the agent twice, and drops back by itself if the agent goes quiet for 120 s. MANUAL is only left by an explicit AUTO command, so a farmer's choice is never undone silently.

| Aspect | Specification |
|---|---|
| Technologies | Reference: Python (`safety.py`). Target: ESP32, C++ (Arduino/PlatformIO), PubSubClient or ESP-MQTT, NVS for the last good config, hardware watchdog. |
| Responsibilities | Sensor validation and fusion · the AUTO/MANUAL/FALLBACK modes · hard limits (min vent, max fan, cold lockout, heat emergency, slew) · fan and power supervision · critical alarms · SMS · fallback thermostat · ignoring stale, foreign-zone or out-of-order commands (`seq`) |
| Inputs | 2 × T/RH, fan current, mains state; MQTT `cmd/agent`, `cmd/manual`, `edge/heartbeat` (`alive`, `cloud_ok`), `alarm_ack`; config subset (`safety.yaml`, `age_curve.yaml`, `timing`) |
| Outputs | Fan % (relay or PWM); MQTT `telemetry` (with `fan_request_pct` against the applied `fan_pct`, plus `overrides[]`), `alarm`, `status` (LWT); SMS |
| Protocols | I²C/single-wire, ADC, GPIO, UART (AT), MQTT over Wi-Fi |
| Dependencies | Only its own config. It does **not** depend on the edge, the cloud or the agent. |
| Status | Logic **implemented** (reference). Firmware, drivers, config-over-MQTT (retained, versioned) and the UPS are **planned or missing**. |
| Integration requirements | (1) The same alarm types and override codes as the schemas. (2) Config converted to a header at build time and updatable over MQTT (`firmware/README.md`). (3) Replay the 9 scenarios as test vectors. (4) Single-fan duty-cycle minimum ventilation if the fan is relay-driven (§3.0). (5) A UPS for the ESP32 and the modem. (6) Remove the "check heater" wording. |

**Known gaps in the safety layer.**
- The edge-down state is not reported unless a critical alarm is active (`docs/architecture.md` §7).
- There is no "fan should be off but the house is cold and the fan is running" interlock beyond
  `fan_stuck_on`.
- The `fan_stopped` logic assumes speed is proportional to % (`rpm_per_pct` 30). This must be
  recalibrated for the real fan at Gate 1, test 9.

### ☁️ 3.3 Backend: MQTT infrastructure, edge API and Firebase integration

**Status: planned** (`backend/README.md`, `docs/architecture.md` §2–3). None of these components
has code yet.

```mermaid
flowchart LR
  subgraph EDGE["Edge box (planned runtime)"]
    MQ["Mosquitto<br/>ACLs, retained, LWT"]
    RT["Edge runtime<br/>agent + monitor + event manager<br/>(existing modules wired to MQTT)"]
    ING["Ingest service<br/>validate schemas, write SQLite"]
    DB[("SQLite<br/>telemetry, decisions, events,<br/>feedback, commands, sms log")]
    API["FastAPI<br/>history, KPIs, events, feedback,<br/>manual command (LAN)"]
    BR["Firebase bridge<br/>outbox + store-and-forward"]
    HB["Heartbeat publisher<br/>alive, cloud_ok"]
  end
  subgraph CLOUD["Firebase (Spark plan)"]
    AUTH["Auth"]
    FS[("Firestore")]
    FCM["FCM"]
  end
  MQ <--> RT
  MQ --> ING --> DB
  API --> DB
  API --> MQ
  DB --> BR
  BR --> FS
  BR --> FCM
  FS -- "commands, feedback listeners" --> BR
  BR --> MQ
  HB --> MQ
  BR -. "cloud reachability" .-> HB
```

**How to read it:** Mosquitto is the hub of the edge box; every service talks through it. Data goes down into SQLite first and only then up to Firebase through the bridge's outbox, so an internet cut delays the cloud copy but loses nothing. Commands from the app come back the other way: Firestore → bridge → MQTT.

| Component | Technologies | Responsibilities | Inputs → outputs | Status |
|---|---|---|---|---|
| Broker | Mosquitto 2.x | Pub/sub, per-device credentials, ACLs, retained `status` and `edge/heartbeat`, LWT | MQTT ↔ MQTT | Planned |
| Edge runtime | Python, paho-mqtt (the optional `mqtt` extra in `edge/pyproject.toml`) | Run `RuleAgent`, `ClimateMonitor` and `EventManager` on live topics. Publish `cmd/agent`, `agent/decision`, `events` and `alarm_ack`. Run a **simulated ESP32** (`SafetyController` + simulated HAL) as a separate process for broker-level tests. | telemetry, alarm, vision, feedback → commands, decisions, events | Planned (next phase) |
| Ingest + SQLite | Python, SQLite (WAL) | Validate every message against `shared/schemas`, store it, and keep it for at least the pilot length. This is the source for `kpi.py`. | MQTT → tables | Planned |
| Edge API | FastAPI, Uvicorn | LAN endpoints: current state, history (downsampled), events, KPIs (`compute_kpis`), farmer feedback, manual commands. Used when the farm has no internet and as the bridge's data source. | HTTP ↔ SQLite / MQTT | Planned |
| Firebase bridge | Python, `firebase-admin` | Push current state (about 1 per minute), events (on change) and downsampled history. Send FCM for priority ≥ medium, respecting the event manager's flood control. Listen to `commands` and `feedback`, check the role, the schema and the expiry, then forward to MQTT. Keep an **outbox** while offline. Report `cloud_ok` to the heartbeat. | SQLite/MQTT ↔ Firestore/FCM | Planned |
| Farm-offline watchdog | See the constraint below | Raise "farm offline" when the edge heartbeat in Firestore is older than N minutes | Firestore → push | Planned; design open |

**Firestore data model (proposal)**

| Path | Content | Write rate (one zone) |
|---|---|---|
| `farms/{farm}` | name, zones, members `{uid: role}` | rare |
| `farms/{farm}/zones/{z}/state/current` | latest telemetry, mode, active alarms, last decision explanation, `edge_seen_at` | about 1/min → about 1,440/day |
| `farms/{farm}/zones/{z}/history/{bucket}` | 5-minute aggregates (min/mean/max T, RH, felt T, fan %) | about 288/day |
| `farms/{farm}/events/{id}` | the Event object | per change |
| `farms/{farm}/commands/{id}` | manual command plus status (`pending` / `applied` / `clamped` / `rejected` / `expired`) | per action |
| `farms/{farm}/events/{id}/feedback/{fid}` | ack, confirm or reject, and a comment | per action |
| `users/{uid}` | FCM tokens, phone, role per farm | rare |

**Spark-plan constraints.** These need to be confirmed against the current Firebase documentation.
- **Free quotas are about 20k writes/day and 50k reads/day.** Raw 10-second telemetry (8,640
  writes/day per zone) must therefore never be mirrored. The bridge downsamples. The proposed model
  stays under about 2k writes/day per zone.
- **Cloud Functions, and therefore scheduled functions, need the Blaze plan.** A server-side
  watchdog is not possible on Spark. The options are:
  - (a) the app checks `edge_seen_at` itself, which gives an in-app banner but no push when the app
    is closed;
  - (b) upgrade to Blaze and stay within the free tier;
  - (c) an external scheduled job.

  This is decision D6.
- **Cloud Storage for Firebase may also require Blaze** for new buckets. Clips stay on the edge box
  (`docs/vision-contract.md` question 4), and the app fetches them only when it can reach the edge,
  or the bridge uploads them on demand.

**Integration requirements.**
1. Reuse the existing modules unchanged. The runtime is wiring only.
2. Validate all messages with `spg.schemas`.
3. Log `alerted_at` when the push is sent and `delivered_at` when the app confirms receipt, for the
   alert→phone KPI.
4. Translate a farmer ack into an MQTT `alarm_ack` so that the ESP32 stops the SMS escalation.
5. Make the bridge idempotent (event `id` and command `id`).

### 📱 3.4 Flutter mobile application

**Status: planned** (`app/README.md`). There is no Flutter project. The stack (Flutter, fl_chart,
Firebase Auth, Firestore, FCM) was decided with the user.

```mermaid
flowchart TB
  subgraph APP["Flutter app (planned)"]
    AUTHUI["Sign-in<br/>firebase_auth"]
    LIVE["Live<br/>T, RH, felt T, age target/band,<br/>fan % and mode, active alarms,<br/>last decision explanation"]
    HIST["History<br/>fl_chart: T/RH/fan with age band;<br/>event log"]
    ALR["Alerts<br/>priority, ack, confirm/reject,<br/>clip (when reachable)"]
    CTRL["Control<br/>manual fan %, explicit back-to-AUTO,<br/>confirmation dialog; role-restricted"]
    REPO["Repository layer<br/>cloud_firestore streams"]
    MSG["firebase_messaging<br/>push, delivered receipt"]
  end
  AUTHUI --> REPO
  LIVE --> REPO
  HIST --> REPO
  ALR --> REPO
  CTRL --> REPO
  MSG --> ALR
  REPO <--> FS[("Firestore")]
  MSG <--> FCM["FCM"]
```

**How to read it:** the five screens never talk to Firebase directly; they all go through one repository layer. Push notifications take a separate path (FCM) straight to the Alerts screen, which is why an alert can arrive while the app is closed.

| Aspect | Specification |
|---|---|
| Technologies | Flutter (Android first), `fl_chart`, `firebase_core`, `firebase_auth`, `cloud_firestore`, `firebase_messaging`. The state-management library is not chosen (D8). |
| Responsibilities | Live view · history · alert handling following ISA-18.2 (the app shows states; it does not compute them) · confirm/reject stored as labelled data · manual override with an explicit return to AUTO · show clamps (`overrides[]`) so the farmer sees when safety changed the request · a "farm offline" banner computed from `edge_seen_at` |
| Inputs | Firestore `state/current`, `history`, `events`; FCM messages |
| Outputs | `commands/{id}`, `feedback`, FCM delivered receipts (written as `delivered_at`) |
| Protocols | HTTPS/gRPC through the Firebase SDKs only. **No MQTT and no direct edge access**, except optional LAN clip fetches. |
| Dependencies | The bridge, the Firestore rules, the role model |
| Offline | The Firestore offline cache shows the last state with its age. Commands queued while offline must **expire** (TTL), not replay later. |
| Integration requirements | (1) Show the decision explanation text as produced by the agent. (2) A manual command needs a confirmation step and shows the applied value from telemetry, not the requested one. (3) No push for low priority; summaries for flood-held alerts. (4) SMS remains the fallback, outside the app. |

**Not covered yet.**
- Localisation: the farmer's language is unknown. French and Arabic are likely, given the project
  note.
- Accessibility.
- The phone-number / SMS-recipient UI.

### 👁️ 3.5 Integration with Ahmed's computer-vision model

**What exists on Ahmed's side** (`cv-feasibility/`):
- A YOLO11n detector fine-tuned for 2 epochs on PIO: mAP50 0.882, counting error ≈ 19 %.
- A video pipeline at 5 fps:
  - detection;
  - ByteTrack tracking (median track life 5.8 s with about 245 birds);
  - optical-flow activity in 3 fixed zones;
  - a naive 30-second immobility flag that flags resting birds.
- Outputs are files only: `timeseries.csv` with `t_s, detections, tracked, immobile_flags,
  count_z1..3, activity_z1..3`, plus `summary.json` and an annotated MP4.
- Timing was measured on a laptop with an RTX 3050 (93 ms per sampled frame).

**Not in the repository:**
- an MQTT publisher;
- huddling, at_walls and panting outputs;
- baselined health alerts;
- clips per alert;
- an edge-board build;
- a Zaghouan dataset;
- night operation.

**What Ala's side expects.** This is the contract: `shared/schemas/vision.schema.json` and
`docs/vision-contract.md`.

```mermaid
flowchart LR
  CAM["Camera"] --> DET["YOLO11n detect<br/>(exists)"]
  DET --> TRK["ByteTrack<br/>(exists)"]
  TRK --> IDX["Behaviour indices<br/>huddling, at_walls, activity 0-1<br/>(missing; owner open)"]
  TRK --> HA["Health alerts<br/>baselined immobility, track_id, clip<br/>(missing)"]
  DET --> QG["Image-quality gate<br/>(missing)"]
  IDX --> PUB["MQTT publisher<br/>zone/z/vision, about 10 s<br/>(missing)"]
  HA --> PUB
  QG --> PUB
  PUB --> AG["Agent L3<br/>(planned)"]
  PUB --> EV["Event manager<br/>health_alert, medium"]
  EV --> APPX["App: clip, confirm/reject"]
```

**How to read it:** detection and tracking already exist; everything marked *missing* is Ahmed's next work. The MQTT publisher is the single exit point, and from it the path splits in two: behaviour indices go to the L3 agent (the flock job), health alerts go to the event manager and the app (the single-chicken job). Since 9 Nov the edge computes the indices itself from raw boxes (contract v1, [docs/vision-contract.md](docs/vision-contract.md)).

| Field | Required | Used by | If missing |
|---|---|---|---|
| `ts` (UTC, NTP-synchronised edge clock), `zone`, `bird_count` | yes | app, sanity check, time alignment with telemetry | message rejected |
| `model` | no | traceability in the decision records | — |
| `health_alerts[]`: `type`, `confidence`, `bird_box`, `track_id`, `clip_url` | array is optional | event manager → app → farmer verdict | send `[]` |
| `thermal_behaviour.{huddling_index, at_walls_ratio, activity_index}` (0–1) | optional | agent L3 | **agent runs L1 on sensors only** |
| `thermal_behaviour.panting_score` | nullable | agent L3 | `null` until measurable |

**Integration requirements and open points.** Points 1–5 are from `docs/vision-contract.md`; 6–9
are added here.
1. **Who computes the indices.** The proposal: Ahmed publishes raw detections and tracks, and a
   light layer on the control side computes the indices using per-camera polygons for walls,
   feeders and drinkers.
2. **At_walls must exclude feeders and drinkers.** L3 never acts on behaviour alone.
3. **Health-alert threshold.** Proposal: confidence ≥ 0.7, medium priority, at most one Event per
   track per hour.
   - Because track IDs switch every few seconds (`cv-feasibility/README.md`), `track_id`
     deduplication is weak.
   - The event key should probably be a zone cell plus a time window instead.
4. **Clips** of at most 10 s, kept on the edge box.
5. **UTC timestamps** from the NTP-synchronised edge clock.
6. **Staleness.** If there is no vision message for `vision_stale_s` (60 s), L3 is disabled and the
   decision records say why.
7. **Quality gate.** A lighting or exposure jump suppresses behaviour-based events for a short
   window (ISA-18.2 suppression), as recommended in `cv-feasibility/README.md`.
8. **Scale.** The pilot pen size (5 chicks or 300 birds) changes everything on the vision side.
   - 5 chicks: counts and huddling become trivial, while tracking and statistics become weak.
   - 300 birds: closer to the PIO density.
9. **Compute budget.** Measured on the actual board, the Raspberry Pi 4B 8 GB (12 Nov 2026,
   `cv-feasibility/results/pi4_benchmark/`): vision alone takes 1.12 fps at 640 px with tracking
   and 570–770 MB of RAM. Running it next to the broker, the API and the bridge has not been measured
   yet; the RAM estimate for the whole stack is 1.2–1.7 GB.

---

## 🧭 4. Roadmap, risks and unresolved decisions

### 📋 4.1 Prioritised roadmap

The dates follow `config/farm.yaml` (placement 2026-11-16, provisional) and the challenge calendar
in `overview.md` (final on 12 Dec 2026). The project note's gate 1 ("safety tested before the
chicks arrive: backup thermostat, power-cut alert") drives priorities P0–P3.

| Priority | Work | Done when | Depends on |
|---|---|---|---|
| **P0** | Resolve D1–D5: pilot size, heat source, fan type, edge board, network coverage. Update `config/` and the simulator: no heater, the real fan and pen. Remove "check heater" wording. | Config and scenarios describe the real pen; tests pass | Partner visit |
| **P1** | MQTT runtime: Mosquitto with ACLs, the edge runtime wiring the existing agent, monitor and events, and a simulated ESP32 process over the broker. Replay the 9 scenarios end to end. | Scenario KPIs over MQTT match the in-process results | — |
| **P2** | ESP32 firmware port of `safety.py` with the HAL drivers. Native test vectors from the scenarios. Single-fan minimum-ventilation cycling. GSM + UPS. | Gate 1: fallback thermostat, power-cut SMS and fan-stop SMS demonstrated on the bench | Hardware (D3, D4) |
| **P3** | Edge ingest + SQLite + FastAPI (history, KPIs, events, feedback, manual) | KPIs computed from SQLite | P1 |
| **P4** | Firebase bridge: state, history, events, FCM, commands, feedback, outbox. Firestore rules and roles. Offline detection (D6). | Push latency measured; manual round trip works; rules tested | P3, Firebase project |
| **P5** | Minimal Flutter app: live, alerts (ack, confirm/reject), manual + back to AUTO, then history | The project note's minimal app KPIs: alert→phone latency, manual→auto test, network-cut test | P4 |
| **P6** | Reference thermometer input and the A/C mode scheduler, plus mode-split KPIs in `kpi.py` | KPI report per mode, with transitions excluded | P3 |
| **P7** | Vision integration: agree the contract (D9), Ahmed's publisher, index layer, quality gate, staleness handling; L3 in **shadow mode** first (logged, not applied) | Gate 2: indices calibrated on annotated video, success thresholds fixed | Ahmed, filming consent |
| **P8** | Agent L3 active in mode C, alternating with A | Gate 3: A vs C results | P6, P7 |
| **P9** | Agent L2 predictive (needs an outdoor T source) | It beats L1 on simulator replay without more stage changes | P3, outdoor T |
| Later | Generic actuator model (§3.0) for a heater or pads; CI; packaging | — | A new actuator is decided |

### ⚠️ 4.2 Risks

| # | Risk | Impact | Mitigation |
|---|---|---|---|
| R1 | **No heat source for chicks in Nov–Dec**, and fans cannot warm | Cold stress the system can only report. The cold KPIs cannot improve through control. | Make cold alerting fast and reliable. Confirm with the partner how the chicks are kept warm (D2). Stop criteria from the project note: return to the thermostat and a human if T leaves the safe range. |
| R2 | **Hardware not confirmed** 11 days before the provisional placement date | Gate 1 is not met, so the pilot starts on simulation only | Order the parts now. The HAL keeps the software ready. Keep the bench test separate from the chicks. |
| R3 | Single fan, so no redundancy | A fan failure means no ventilation | `fan_stopped` → critical + SMS (implemented). The farmer response plan is part of the pilot protocol. |
| R4 | Power cut takes down the ESP32 and the modem | The power-cut SMS never leaves | A UPS for the ESP32 and the modem (not sized) |
| R5 | GSM or Wi-Fi coverage at the farm unknown | No SMS or no remote app | A site survey (project note). A local buzzer could be added (proposal). |
| R6 | Firebase Spark limits: quotas, no Functions, Storage | No server-side offline watchdog; quota stalls | Downsample. Decide D6. Clips on the edge. |
| R7 | Pilot size inconsistent (5 chicks vs 300 birds) | Wrong model, thresholds and vision expectations | D1 before P0 is closed |
| R8 | Behaviour indices unreliable (resting birds, ID switches, lighting, feeders and drinkers) | False alarms or wrong L3 actions | L3 bounded to ±1 stage, never alone, never on the cold side. Shadow mode first. Quality gate. |
| R9 | Vision compute on the Raspberry Pi 4B (8 GB) alongside the broker, API and bridge | Missed deadlines, overheating | **Measured**: flock indices fit at 480 px, one frame every 5–10 s, with no throttling; RAM is not the limit. Active cooling required. Per-bird tracking falls back to the laptop (option in the project note). |
| R10 | Simulator uncalibrated, placeholder age curve | Thresholds tuned to a model, not to the pen | Recalibrate from the first days of observation-only logs (project note phase "days 1–4"). Use the strain guide. |
| R11 | Remote fan command is a safety-relevant attack surface | Misuse of manual mode | Roles, Firestore rules, command TTL, and ESP32 hard limits (cold lockout in manual) |
| R12 | Only 5 birds and 2 weeks (if D1 = pen) | No statistical claims | Already accepted in the project note: describe the results without statistical tests. Report n next to every rate. |

### ⚖️ 4.3 Unresolved decisions

| # | Decision | Options | Who | Blocks |
|---|---|---|---|---|
| D1 | Pilot scale | 5-chick pen (project note, poster) vs 300 birds (`config/farm.yaml`) | Ala + partner | P0, house model, vision |
| D2 | How chicks are kept warm when the project has no heater | Partner's existing brooder or thermostat (outside our control), or the project adds a heater later (§3.0) | Partner | Cold safety, scenarios |
| D3 | Fan type | **Decided 2026-11-12**: one 12 V DC 4-wire PWM fan with tachometer (80 or 92 mm), relay on its 12 V line. Model to be recorded when bought | Ala | Firmware, min-vent logic |
| D4 | Edge board | Board: **Raspberry Pi 4B 8 GB** (owned and benchmarked; a 1 GB Raspberry Pi 5 lacks RAM for the full stack). Still open: vision on the same board or on the laptop | Ala + Ahmed | P1, P7 |
| D5 | Connectivity | Farm Wi-Fi or 4G router. Pilot SMS: **decided 2026-11-12**, an Android phone as SMS gateway (SMSGate, local server, ESP32 on its hotspot), no GSM module; SIM800L or A7670E later (D10 in `ROADMAP.md`) | Partner | SMS, app |
| D6 | Farm-offline detection | App-side banner only / Blaze plan / external scheduler | Ala | P4 |
| D7 | Firebase role model | owner / operator / viewer; who may use manual control | Ala + partner | Rules, app |
| D8 | Flutter state management and app languages | e.g. Provider vs Riverpod vs Bloc; FR/AR/EN | Ala | P5 |
| D9 | Vision contract | Who computes `thermal_behaviour`; health-alert threshold and dedupe key; clip storage; rates | Ala + Ahmed | P7 |
| D10 | Team ownership recorded in the repository | The poster and the anomaly plan assign vision to Ala; the brief assigns it to Ahmed | Team | Clarity for the judges |
| D11 | Target band and tolerance, success thresholds for A vs C | Fixed **before** the trials (project note) | Ala + partner | P6, P8 |
| D12 | Age curve values | Strain guide of the partner's breed (Aviagen and Kenchic differ by 3–4 °C at day 0) | Partner | Everything that uses `age_curve.yaml` |
| D13 | Outdoor temperature source for L2 | Third probe outside / weather API (needs internet) / none | Ala | P9 |
| D14 | SMS recipients and escalation list | Farmer, helper, team member | Partner | Go-live |
| D15 | Nested `IAS_TSYP14/` copy | Remove, or make a submodule | Ala | Repository hygiene |
