# 🐣 Chick-Eye: the whole system on one page

How the parts fit together, how they talk to each other, and what happens when something fails. For the details behind each box, see [design/system-architecture.md](design/system-architecture.md), [docs/architecture.md](architecture.md) (MQTT and schemas) and [docs/vision-contract.md](vision-contract.md).

**The loop in one sentence:** the cameras see how the flock behaves, the sensors say whether temperature and humidity explain it, the system corrects the climate within safe limits, and the cameras check that the birds recover.

> The diagrams and tables below are the design as of 13 Nov 2026 (status marks: ✅ built and tested ·
> 🧪 built, tested in the simulator only · 🔧 written, not yet run on hardware · 📋 planned). The
> architecture, the MQTT topics and the failure logic are still the ones in the code. **What was built
> differs in the hardware** (December 2026):
>
> | Design below (13 Nov) | As built for the jury demo and the pilot |
> |---|---|
> | 2 × SHT31 + DS18B20 reference | One DHT22 (T + RH); the SHT31 build stays as an option (`esp32dev_sht31`) |
> | 12 V fan + PTC heater, relays | One 12 V fan, no heater: heating stays on the farm's own system |
> | 12 V power sense, ESP32 on a UPS | 3S Li-ion pack; no mains sense in the pilot build |
> | Pi ↔ ESP32 over USB serial | UART on the Pi's GPIO pins (same `<json>*CRC16` frames), 9 ms round trip |
> | 2 USB webcams | One Pi Camera at an angle above the demo pen (the Pi benchmarks replayed recorded barn video) |
> | Pi down → ESP32 thermostat only | Same, plus a backup PC that runs the same edge and takes over in 0.3 s ([`tools/backup_server.py`](../tools/backup_server.py)) |
>
> Current wiring: [`wiring/guide.md`](wiring/guide.md) (in French) and [`wiring/final_circuit.png`](wiring/final_circuit.png);
> firmware builds: [`firmware/README.md`](../firmware/README.md).

---

## 1. Architecture

Three diagrams, from far to close. The complete diagram is also saved as a large image: **[open it full size](diagrams/system-architecture.png)** ([SVG](diagrams/system-architecture.svg), sharp at any zoom).

### 1.1 The big picture

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 60}}}%%
flowchart LR
  CAM["📷 2 webcams"] -- "USB video" --> PI
  SENS["🌡️ Sensors<br/>T + RH"] --> ESP
  ESP["🛡️ ESP32<br/>safety layer"] -- "fan + heater" --> ACT["🌀 Fan<br/>🔥 Heater"]
  ESP <-- "USB serial" --> PI["🍓 Raspberry Pi<br/>vision + brain"]
  PI <-- "HTTPS" --> FB["☁️ Firebase"]
  FB -- "push" --> APP["📱 Farmer app"]
  ESP -. "Wi-Fi" .-> GW["📶 Phone<br/>SMS gateway"]
  GW -. "SMS" .-> FARMER["👩‍🌾 Farmer"]
  APP --> FARMER
```

### 1.2 Inside the farm: sensors, ESP32 and Raspberry Pi

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 60}}}%%
flowchart TB
  subgraph FIELD["🐔 Poultry house"]
    direction LR
    CAM["📷 Webcams 1 + 2"]
    SHT["🌡️ 2 × SHT31<br/>T + RH"]
    DS["DS18B20<br/>reference"]
    TACH["Fan<br/>tachometer"]
    PWR["12 V<br/>power sense"]
    FAN["🌀 12 V fan"]
    HEAT["🔥 PTC heater"]
  end

  SAFE["🛡️ ESP32 safety layer 🔧<br/>sensor checks · hard limits<br/>fallback thermostat"]

  subgraph EDGE["🍓 Raspberry Pi 4"]
    direction LR
    VIS["👁️ Vision 🧪<br/>YOLO11n + ByteTrack"]
    LINK["Serial ↔ MQTT<br/>bridge 🧪"]
    MQ(["Mosquitto<br/>MQTT broker"])
    RT["Agent + events 🧪"]
  end

  SHT -- "I²C" --> SAFE
  DS -- "1-Wire" --> SAFE
  TACH -- "pulses" --> SAFE
  PWR -- "GPIO" --> SAFE
  SAFE -- "PWM + relay" --> FAN
  SAFE -- "relay" --> HEAT
  CAM -- "USB, 1–5 fps" --> VIS
  SAFE <-- "USB serial" --> LINK
  LINK <--> MQ
  VIS -- "vision ~10 s" --> MQ
  MQ <--> RT
```

### 1.3 From the Raspberry Pi to the farmer

```mermaid
%%{init: {"themeVariables": {"fontSize": "22px"}, "flowchart": {"nodeSpacing": 40, "rankSpacing": 60}}}%%
flowchart LR
  subgraph EDGE["🍓 Raspberry Pi 4"]
    direction TB
    MQ(["Mosquitto<br/>MQTT broker"])
    API["Edge API ✅<br/>FastAPI + SQLite"]
    BR["Firebase bridge ✅<br/>offline outbox"]
    MQ <--> API
    API <--> BR
  end

  subgraph CLOUD["☁️ Firebase ✅"]
    direction TB
    FS[("Firestore")]
    FCM["Push<br/>messaging"]
    AUTH["Auth"]
  end

  subgraph PEOPLE["👩‍🌾 Farmer"]
    direction TB
    APP["📱 Flutter app ✅"]
    GW["📶 Phone SMS<br/>gateway ✅"]
  end

  ESP["🛡️ ESP32"]
  BR <-- "HTTPS" --> FS
  BR --> FCM
  FS <--> APP
  FCM -. "push" .-> APP
  AUTH --- APP
  ESP -. "Wi-Fi + HTTP" .-> GW
```

**How to read it:** data flows from the poultry house at the top to the farmer at the bottom. The ESP32 is the only part that touches the fan and the heater. Everything on the Pi talks through the MQTT broker, so each service can stop or restart without the others noticing. Two separate paths reach the farmer: app pushes through the cloud, and SMS through a phone the ESP32 reaches directly over Wi-Fi, which still works when the Pi and the internet are both down.

**Where vision runs (decision D4):** on the Pi. Without cooling it measured 1.12 fps at 640 px with tracking (12 Nov); with heatsinks and a fan, 1.86 / 2.74 / 3.98 fps at 640 / 480 / 320 px on about 225 birds ([`../cv-feasibility/results/pi4_cooled_report.md`](../cv-feasibility/results/pi4_cooled_report.md)). That is enough for flock indices. Following single chicks in a dense barn needs about 5 fps: a laptop, or later a Raspberry Pi 5 with an accelerator. Either way it publishes the same MQTT message.

---

## 2. Links and protocols

| Link | Protocol | What travels | How often |
|---|---|---|---|
| Webcams → vision | USB (UVC); RTSP for IP cameras | video frames | sampled at 1–5 fps |
| SHT31 × 2 → ESP32 | I²C, addresses 0x44 and 0x45 | temperature, humidity | every few seconds |
| DS18B20 → ESP32 | 1-Wire | reference temperature (KPIs only) | every few seconds |
| Fan tachometer → ESP32 | pulses on GPIO34 | fan speed (rpm) | continuous |
| 12 V sense → ESP32 | voltage divider on GPIO33 | power present / cut | continuous |
| ESP32 → fan, heater | PWM 25 kHz on GPIO25, relays on GPIO26 / GPIO27 | fan %, on/off | on each decision |
| ESP32 ↔ Pi | USB serial, one JSON frame per line with a CRC16 | telemetry, alarms, commands, heartbeat | 10 s telemetry |
| Vision → broker | MQTT, topic `zone/{z}/vision`, QoS 0 | bird count, boxes, activity, image quality | about every 10 s |
| Services on the Pi | MQTT through Mosquitto, JSON checked against `shared/schemas/` | see the topic map below | — |
| Bridge ↔ Firebase | HTTPS (Firebase Admin SDK), Firestore listeners | state, history, events, commands, feedback | state ~1 per minute, events on change |
| Firebase → phone | FCM push | notification + event id | on events of medium priority or higher |
| App ↔ Firebase | Firebase Auth + Firestore SDK | reads, manual commands, farmer feedback | on use |
| ESP32 → SMS gateway | Wi-Fi to the phone's hotspot, HTTP to the SMS Gateway app | alarm text | on critical alarms |

### MQTT topics

All topics start with `farm/{farm_id}/`.

| Topic | From → to | What | Rate |
|---|---|---|---|
| `zone/{z}/telemetry` | ESP32 → edge | T, RH, fan %, fan rpm, mode | 10 s |
| `zone/{z}/alarm` | ESP32 → edge | safety alarms | on change |
| `zone/{z}/status` | ESP32 → all | online / offline (retained, last will) | on change |
| `zone/{z}/vision` | vision → edge | per-zone detections and quality | ~10 s |
| `zone/{z}/cmd/agent` | agent → ESP32 | proposed fan %, expires after 120 s | 30 s |
| `zone/{z}/cmd/manual` | app → bridge → ESP32 | farmer's manual command | on demand |
| `zone/{z}/agent/decision` | agent → log, app | why the agent chose this | 30 s |
| `zone/{z}/alarm_ack` | edge → ESP32 | farmer acknowledged, stop SMS escalation | on ack |
| `edge/heartbeat` | edge → ESP32 | edge alive, cloud reachable (retained, last will) | 10 s |
| `events` | edge → bridge, app | one record per situation | on change |
| `events/{id}/feedback` | app → bridge → edge | farmer confirms or rejects an alert | on action |

---

## 3. One control cycle

```mermaid
sequenceDiagram
  autonumber
  participant S as Sensors
  participant E as ESP32
  participant P as Pi broker
  participant V as Vision
  participant A as Agent + events
  participant C as Firebase
  participant F as Farmer app

  loop every 10 s
    S->>E: T, RH, fan rpm
    E->>P: zone/1/telemetry
    V->>P: zone/1/vision (birds, boxes, quality)
  end
  P->>A: latest telemetry + vision
  Note over A: rules (L1) + behaviour (L3):<br/>huddling + cold → less air<br/>spreading + heat → more air
  A->>P: cmd/agent: fan 100 %, valid 120 s
  P->>E: cmd/agent
  Note over E: clamps to the safe range,<br/>ignores expired commands
  E->>S: PWM / relay
  A->>P: event "heat stress" + decision record
  P->>C: bridge mirrors state and event
  C-->>F: push notification
  F->>C: farmer confirms or rejects
  C->>P: events/{id}/feedback
  Note over V,A: next cycles: vision checks the birds spread back out = recovery
```

---

## 4. The two jobs of the camera

```mermaid
flowchart TB
  FR["Frame from webcam 1 or 2"] --> DET["Detect chicks<br/>YOLO11n"]
  DET --> TRK["Track between frames<br/>ByteTrack"]
  TRK --> FLOCK["Job 1: the flock<br/>density · huddling · at the walls · activity"]
  TRK --> ONE["Job 2: one chick<br/>alone · still while others move"]
  FLOCK --> MSG["MQTT zone/z/vision"]
  ONE --> MSG
  MSG --> IDX["Edge computes behaviour indices"]
  IDX --> AG["Agent: bounded climate correction,<br/>only if T and RH agree"]
  IDX --> EV["Event: red box + clip on the app,<br/>farmer confirms or rejects"]
  AG --> CLIM["Fan / heater through the ESP32"]
  EV --> APPX["📱 Farmer"]
```

The camera never acts alone. A flock pattern changes the climate only when the temperature and humidity point the same way; otherwise the farmer gets an alert ("behaviour not explained by the climate"). A single odd chick is never diagnosed: the farmer decides.

---

## 5. When something fails

```mermaid
stateDiagram-v2
  [*] --> Normal
  Normal: Normal<br/>vision + sensors + agent
  NoVision: Climate only<br/>agent runs on T and RH
  NoEdge: Fallback thermostat<br/>ESP32 alone
  NoCloud: Local only<br/>bridge keeps an outbox
  PowerCut: Power cut<br/>ESP32 on UPS, SMS sent

  Normal --> NoVision: camera lost or image bad
  NoVision --> Normal: camera back
  Normal --> NoCloud: internet down
  NoCloud --> Normal: internet back, outbox flushed
  Normal --> NoEdge: Pi down, heartbeat missing
  NoEdge --> Normal: heartbeat back
  Normal --> PowerCut: 12 V lost
  PowerCut --> Normal: power back
```

| What fails | What keeps working | Who is told |
|---|---|---|
| One camera | The overlapping camera covers its zone | App: camera fault |
| All vision | Climate control on T and RH only | App |
| Raspberry Pi | ESP32 runs its own thermostat with hard limits | SMS through the phone gateway |
| Internet | Everything on the farm; the bridge queues data and sends it later | Nobody needs to act |
| Power | ESP32 and the SMS path on a small UPS; the fan stops | SMS to everyone at once |

---

## 6. From the demo box to a barn

```mermaid
flowchart LR
  subgraph BOX["Demo box (TSYP stand)"]
    B1["2 USB webcams"] --> B2["Pi 4"]
    B3["ESP32 + 12 V fan + PTC heater"] --- B2
  end
  subgraph BARN["Real barn"]
    C1["IP cameras with infrared, PoE<br/>or the farm's existing CCTV"] --> C2["Pi 4 per ~4 cameras<br/>Pi 5 + Hailo for tracking"]
    C3["ESP32 → contactors<br/>or the farm's own climate controller"] --- C2
  end
  BOX -. "same software,<br/>same MQTT contract" .-> BARN
```

The demo box runs the same software and messages as the barn, with toy chicks and a 12 V fan instead of birds and barn fans. Interactive 3D model of the proposed box: [`prototype/web/index.html`](prototype/web/index.html) (download it and open it in a browser) · parts list: [prototype/parts-list.md](prototype/parts-list.md).

---

## 7. Where each part lives in the repo

| Part | Folder |
|---|---|
| ESP32 firmware (safety layer, drivers, serial link) | [firmware/](../firmware/) |
| Edge runtime: agent, monitor, events, simulator, serial bridge | [edge/spg/](../edge/spg/) |
| Edge API and Firebase bridge | [backend/](../backend/) |
| MQTT message schemas | [shared/schemas/](../shared/schemas/) |
| Settings: thresholds, timing, farm | [config/](../config/) |
| Firestore security rules | [firebase/](../firebase/) |
| Flutter app | [app/](../app/) |
| Vision: detector, tracking, Pi benchmarks | [cv-feasibility/](../cv-feasibility/) |
| Wiring guide and Wokwi projects | [docs/wiring/](wiring/) |
| Demo box: 3D model, video | [docs/prototype/](prototype/) |
