# ✅ TASKS: who does what

> Shared reference between **Ala Jouili** and **Ahmed Mnasri**. Update it when a task is done or changes owner.
> Detailed history and test results stay in [ROADMAP.md](ROADMAP.md).

## 👥 Owners

| | Person | Owns | Folders |
|:---:|---|---|---|
| 📱 | **Ala** | Mobile app, plus the edge, cloud and firmware already built | `app/`, `backend/`, `edge/`, `firmware/`, `firebase/` |
| 👁️ | **Ahmed** | Computer vision model and its publisher | `cv-feasibility/` (and the future vision publisher) |
| 🤝 | **Both** | The interface between vision and control | `docs/vision-contract.md`, `shared/schemas/vision.schema.json`, `config/agent.yaml` (`vision`, `l3`) |

> [!IMPORTANT]
> **Rule:** each person changes only their own folders. Shared files change only after both agree.

### 🗺️ How the two halves meet

```mermaid
flowchart LR
    subgraph A["👁️ Ahmed: vision (laptop)"]
        CAM["📷 Camera"] --> CV["🧠 Detector + tracker"]
        CV --> PUB["📤 Vision publisher"]
    end
    subgraph S["🤝 Shared contract"]
        C["📄 vision-contract.md<br/>vision.schema.json"]
    end
    subgraph B["📱 Ala: control and app"]
        BRK["📡 MQTT broker (Pi)"] --> EDGE["⚙️ Edge agent<br/>(shadow mode)"]
        EDGE --> FB["☁️ Firebase"] --> APP["📱 Farmer app"]
        EDGE --> ESP["🔌 ESP32 safety layer<br/>fans"]
    end
    PUB -- "farm/{id}/zone/{z}/vision<br/>every ~10 s" --> BRK
    C -. "defines the message" .- PUB
    C -. "defines the message" .- EDGE
```

**How to read it:** everything on the left is Ahmed's, everything on the right is Ala's. The only thing that crosses the line is one MQTT message per zone about every 10 s. Its shape is fixed by the shared contract in the middle, so either side can change its internals without breaking the other.

---

## 👁️ Ahmed: computer vision

The camera has **two jobs**:

| | Job | Seen by the camera | What happens |
|:---:|---|---|---|
| 🐥🐥🐥 | **1. Flock behaviour** | Huddling, at the walls, activity, panting | The edge corrects temperature and humidity |
| 🐔❗ | **2. One chicken acting strangely** | Still while others move, isolated, limping | A red box and a short clip in the farmer's app; the farmer confirms or rejects it. **Never name a disease.** |

### 📋 To do

- [ ] 📄 **Review and confirm vision contract v1** (`docs/vision-contract.md`, decision D7). Answer its 8 open points.
- [x] 📤 **Build the live publisher**: one message about every 10 s per zone, MQTT topic `farm/{farm_id}/zone/{zone}/vision`, user `vision`, following `shared/schemas/vision.schema.json`. Done (`cv-feasibility/scripts/vision_publisher.py`): its messages pass the contract v1 schema (`edge/tests/test_vision_publisher_contract.py`, 2026-11-20). Run it with `--track` so that boxes carry track ids.
- [x] 📦 Send **`detections` (boxes) and `frame_wh`**, so that huddling and at-walls can be computed. The publisher sends them; the app's Camera tab draws them.
- [x] 💡 Set **`image_quality.ok`** in the publisher (lighting changes, auto-exposure). Done (`dark`, `lighting_event`); thresholds to tune at Gate 2.
- [ ] 🌊 Define the **unit and full scale of `activity`** (optical flow at 480 px).
- [ ] 😮‍💨 **Panting**: say whether and when the model can measure it. Until then, send `panting_fraction: null`.
- [ ] 🐔 **Odd single chicken**: a relative, baselined rule (still while its zone is active, over 10–30 min), sent as `health_alerts`. Proposed: confidence ≥ 0.7, at most one alert per track per hour.
- [ ] 🎬 **Clips**: done on the edge side (the camera hub keeps the last 10 s and sends a frame + clip with each `health_alert`, `docs/camera.md`). Left for Ahmed: send `health_alerts` with `track_id` and `bird_box` from the publisher.
- [ ] 🆔 **Tracking**: IDs switch every few seconds with ~245 birds. Improve it (higher fps, re-ID, close-up camera), or keep single-bird claims for the small pilot pen.
- [ ] 🏷️ **Local data**: label about 200 frames from the pilot pen or the Zaghouan farm, split by day or by flock (never randomly), then fine-tune.
- [ ] 🗺️ **Pen layout**: draw the pen outline and the feeder and drinker areas once per camera. A bird at a feeder is not a bird escaping the heat.
- [ ] 💻 **Deployment (D4)**: choose the camera, run vision on the laptop, and keep its clock in sync with the Pi (messages more than 60 s off are ignored).

---

## 📱 Ala: mobile app (and the system already built)

### 📲 Mobile app

- [ ] 👆 Check the redesigned screens by hand on the phone with real data (haptics, touch tooltips).
- [ ] 🧑‍🌾 Sign in with the **farmer** account on a phone and test ack, manual control and the delivery report on the real project.
- [x] 🟥 **Show vision health alerts**: frame with the bird in red, the clip (10 s), confirm or reject, and the event timeline (2026-11-20).
- [x] 📷 **Camera tab**: live MJPEG on the farm network with boxes and track ids (toggle), latest photo from Firestore away from the farm (Spark has no video), behaviour panel with trends, L3 shadow/active, camera offline / vision stale / bad quality states, members-only images (2026-11-20, `docs/camera.md`).
- [x] 🎬 **Demo mode for the jury**: a compressed day with a fan failure, an alert, its acknowledgement and recovery, and a camera alert, on no real data (2026-11-20).
- [x] 🌍 **Arabic for farmers who read neither French nor English**: the whole app in simple Modern Standard Arabic, right to left, bundled font, switch in the menu and on the sign-in screen, pushes in each phone's language (2026-11-20). Left: deploy the Firestore rules (`firebase deploy --only firestore:rules`) so that the phone can save its push language; have a native speaker on the farm read the texts.
- [x] ✨ **Polished frontend**: plain-words explanation of the fan and the safety overrides, interactive charts (zoom, pan, tooltips, time in band), alert filters, theme menu, presets, screenshots of every screen (2026-11-20).
- [ ] 🌡️ Update the bridge to send `error_c` and `band_c`, so that the app shows felt temperature and the correct band shading in history.

### 🔧 Edge, cloud and hardware

- [ ] ☁️ Check the Firestore database mode and location in the console.
- [x] 🔌 Compile the ESP32 target (`pio run -e esp32dev`) and replace the stub drivers.
- [x] 🌀 Move fan-stopped detection to the tachometer (HAL, firmware, vectors).
- [x] 🔐 Load real SMS numbers from `config/secrets.local.yaml`, and stop writing them into the committed firmware header.
- [x] 📶 Decide the pilot's SMS path (D10): the phone SMS gateway, no GSM module. Gateway tested: health OK, test SMS Delivered in about 1.5 s.
- [x] 🌀 Decide the fan (D3): one 12 V 4-wire PWM fan with tachometer. Record the model when bought. No relay on the pilot (2026-11-20, `materiels/`).
- [x] 🔋 **Match the software to the parts we buy** (`materiels/`, 2026-11-20): 3S Li-ion pack + BMS, SHT31 + DHT22, fan PWM through an NPN stage, battery voltage alarms, no mains sense, no relay, no DS18B20, no SIM800L. Firmware builds for every configuration; wiring guide, pin map, shopping list, Gate 1 and diagrams updated, electrical review in `docs/wiring/guide.md` section 0.
- [ ] 🛒 Buy the parts (with the additions of `docs/shopping_list.md`: 3S charger, NPN, resistors, 3 A fuse), wire them (`docs/wiring/guide.md`) and run the Gate 1 bench test (`docs/bench_pc_bringup.md`, `docs/bench_gate1.md`).
- [ ] 🐣 Confirm D1 and D2 (pen size, chick heating) with the partner.
- [ ] 🗑️ Decide whether to keep or delete the stray `IAS_TSYP14/` clone.

---

## 🤝 Together

```mermaid
flowchart LR
    D["📄 Agree contract D7<br/>+ deployment D4"] --> E2E["🔁 First end-to-end run"]
    E2E --> H["🐔 Health alert path"]
    E2E --> G2["🎯 Gate 2: calibrate<br/>thresholds"]
```

**How to read it:** the contract comes first, because both the end-to-end run and the alert path depend on the message format. Gate 2 needs real data flowing end to end before thresholds can be tuned.

- [ ] 📄 **Agree on the vision contract v1** (D7) and the deployment (D4), then mark them "decided" in `ROADMAP.md`.
- [ ] 🔁 **First end-to-end run**: Ahmed's live publisher → Pi broker → edge (shadow mode) → app. Software ready on both sides; needs the camera (D4).
- [ ] 🐔 **Health alert path**: camera flags one bird → event → push → farmer confirms or rejects in the app.
- [ ] 🎯 **Gate 2**: annotate pilot video together and calibrate the `vision` and `l3` thresholds in `config/agent.yaml`.

---

## 🛠️ How we work

- 🌿 Each person works on their own branch (`ala`, `Mnasri`) and merges into `main` through a pull request.
- 🔄 Pull `main` into your branch before opening a pull request.
- ☑️ Tick a box here in the same pull request that finishes the task.
