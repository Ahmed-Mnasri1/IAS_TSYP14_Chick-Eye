# 🐔 Smart Poultry Guardian: project overview for the IEEE TSYP14 IAS Challenge

*v4, 29 Oct 2026. Matches [problem.md](problem.md): **the core is chicken behaviour → automatic temperature and humidity control. Power cuts are context.** v3 added the farmer's mobile app (§5). v4 aligns everything with the **final Phase 1 poster**, which merges the team's three drafts (§3.1, §7). Phase 1 deadline: **30 Oct 2026** (tomorrow).*

*Companions:*
- *[problem.md](problem.md): the problem in simple words and how it scores.*
- *[anomaly-detection-plan.md](anomaly-detection-plan.md): the industrial framing, vision feasibility and datasets.*
- *[cv-feasibility/](cv-feasibility/README.md): our detection and video tests.*

*Inputs:*
- *`IAS CHALLENGE — TSYP14.pdf`: the specification book.*
- *`Smart-Poultry-Guardian.pdf`: Rana Touati's proposal.*
- *`alaproposal.pdf`: Ala Jouili's proposal.*
- *Ala's Phase 1 poster and project note, in [poster/](poster/) (with an English translation of the note).*
- *`poster/Smart_Poultry_Guardian_Phase1_Poster_v2.pptx`: a third poster draft.*
- *[comparing.md](comparing.md): honest comparison of the three drafts.*
- *Public sources, listed in §13.*

---

## ⏱️ 1. The project in one minute

**😟 Our problem**
- In a poultry house, the climate (temperature + humidity) is controlled by a thermostat that never looks at the chickens.
- The chickens show discomfort first (panting, huddling, moving to the walls), but nobody sees it between the farmer's rounds or at night.
- So heat or cold stress is caught late and fixed by guessing, which costs growth and lives.

**💡 Our solution**
- A camera detects abnormal chicken behaviour.
- Temperature + humidity sensors tell us why: too hot, too humid, too cold, draught, or not a climate problem.
- The system automatically adjusts fans, cooling or heating. The camera then checks that the chickens recovered.
- **A mobile app tells the farmer whenever the chickens behave abnormally, and keeps them updated on the farm's temperature, humidity and equipment** (§5).
- **The same camera also watches single chickens.** Collective behaviour (huddling, crowding at the walls) triggers a temperature or humidity correction. A **single chicken acting strangely** (staying still while the others move, sitting apart from the group, limping, beak open while the air is fine) gets a red box, and the app sends the farmer a short video clip. It may be sick: the farmer checks, the vet decides, and the system never names a disease (§4.5).

```mermaid
flowchart LR
    SEE["📷 SEE<br/>zone index<br/>off baseline"] --> DIAG["🌡️ DIAGNOSE<br/>T & RH give<br/>the cause"]
    DIAG --> ACT["🌀 ACT<br/>bounded step on fans,<br/>pads, heater (L1)"]
    ACT --> VER{"✅ VERIFY<br/>birds<br/>recovered?"}
    VER -- yes --> INF["📱 INFORM<br/>seen · why · done<br/>· did it work"]
    VER -- no --> ALM["🚨 Critical alarm<br/>push + SMS"]
    SEE -. "one odd chicken" .-> CLIP["🟥 Red box + clip<br/>farmer confirms"]
```

**How to read it:** the top row is the flock loop, the core of the project. Each step answers one question: *is something wrong, why, what do we change, did it work, what does the farmer need to know.* The dotted branch is the camera's second job: a single chicken acting strangely never changes the climate, it only goes to the farmer's app.

**⚡ Where power cuts fit**
- **Motivation and context:** summer 2026 combined heat, humidity and power cuts, and ≈13 % of national output was lost.
- **One cause of climate failure among others:** the system sees fans that don't respond and raises a critical alarm on the phone and by SMS.
- **Not the main subject:** power backup products already exist, and a power cut by itself doesn't involve the chickens.

**🏭 Why this fits IAS**
- **Closed-loop control:** the system automatically controls an industrial process, not just monitors it.
- **A full control chain:** sensors (camera + T/RH) → controller → actuators (fans, pads, heaters), with safety limits.
- **Core IAS topics:** alarm management (ISA-18.2), motor loads, energy use and supervision. The app is the supervision layer.

> [!NOTE]
> **In one sentence:** *we turn chicken behaviour into an automatic, safe correction of temperature and humidity, and keep the farmer informed on their phone.*

---

## 📜 2. What the specification rewards

**Theme:** *Engineering Industry for a Dynamic Future.* Industrial systems facing changing demand, **unexpected disruptions**, **resource constraints** and operational challenges. Emphasis: Resilience · Efficiency · Sustainability · **Digitalisation**.

**Mandatory methodology:** Industrial Problem → AS-IS Process Mapping → Research & State of the Art → Solution Exploration → Comparative Analysis → Development → Validation → Impact Assessment.

| Phase | Deliverable | Points | What is graded |
|---|---|:---:|---|
| 1 · Selection (due **30 Oct**) | Technical poster (official template) | **25** | Problem & AS-IS **12** (clarity, industrial relevance, mapping accuracy, flows / resources / constraints / bottlenecks). Research & exploration **13** (literature, **standards**, **patents**, industrial practice, **2–3 alternatives**, **comparative methodology**). |
| 2 · Development | 5–7 page report + PoC + technical presentation | **45** | Report rigour 15 · PoC 15 · presentation 15. Must show AS-IS → TO-BE. |
| 3 · Final (due **12 Dec**) | MVP + pitch (English, 5 + 5 min) | **30** | MVP + **quantified** technical, economic and environmental impact 20 · pitch 10. Physical prototype, architecture, **user manual**, GitHub. |

**🧠 What this means for us:**

1. **Phase 1 awards no points to the solution itself.** It grades the problem, the AS-IS map and the research. So the poster leads with those.
2. **Phase 3 rewards quantified impact (20 pts).** We can't prove fewer deaths by December. So we measure what we can, which the app also logs:
   - detection time;
   - response time;
   - time in the target band;
   - false alarms;
   - energy.

   Avoided losses are estimated with formulas (§8).
3. **Phase 3 asks for a user manual.** The app is the part of the MVP the farmer actually uses, so the manual is mostly about the app.

---

## 🧭 3. How we got here: two proposals, one project

| | **Rana's proposal** (Smart Poultry Guardian) | **Ala's proposal** (poultry health monitoring) |
|---|---|---|
| Idea | Battery bridge + generator auto-start during power cuts, with app and SMS alerts | Camera detects early signs of health problems and alerts the farmer, who confirms or rejects |
| **Kept** | The summer 2026 crisis figures (motivation) · app + SMS alerts | The camera pipeline, **re-aimed at thermal comfort** · the **Zaghouan farm partner** · evaluation rigour · control-safety rules · the farm questionnaire |
| **Dropped** | Power backup as the core: auto-start panels, transfer switches and UPS units already exist, and a cut by itself doesn't involve the birds · "AI predicts power cuts" · 13 features | Disease detection as the *goal*: it can't be validated by 12 Dec, and notifiable diseases are for a vet to diagnose. (Spotting single chickens acting strangely came back on 30 Oct as a second camera job with app alerts, §4.5.) |

**Why v3 reverses the v2 recommendation.** v2 put Rana's power continuity at the core and treated the camera as an add-on. Poster v2 showed what went wrong: the story drifted toward a crowded product category and away from what is new, which is **putting the birds in the control loop**. v3 puts behaviour → T/RH control at the core. The crisis stays as motivation, and power cuts are handled only as an alarm.

**📉 The crisis in numbers (context only):**
- ≈2,100 t lost, about 13 % of output, by 22 July 2026.
- Expected September output ≈11 kt vs 16 kt planned.
- RH up to 100 % inside houses.
- Power cuts of 2–4 h.
- Up to 100 % mortality in some units in Nabeul and Zaghouan.

**🎁 What Ala's brief gives us, and judges reward:**
- **A real farm partner** in Zaghouan, one of the hardest-hit regions. The farmer offered a visit, an experiment and videos.
- **Rigour:**
  - observation is kept separate from diagnosis;
  - resting is not treated as an anomaly;
  - evaluation is per event, with **no leakage between train and test days or flocks**;
  - planned, done and validated features are reported separately.
- **Safe control principles** (§4.3).

### 🖼️ 3.1 Three Phase 1 drafts, one final poster (29 Oct)

Three posters were drafted on the official template. The final poster keeps the best of each; [comparing.md](comparing.md) has the detailed review.

| Draft | Kept in the final poster | Left out |
|---|---|---|
| **Ahmed's template poster** | Base layout and method · AS-IS and TO-BE as swimlanes in the same notation · our detector results · impact in numbers · humidity as its own bottleneck · anonymity | The literature-only baselines (74 %, EU 2-per-day minimum) |
| **Ala's poster and note** | The farmer's baselines (**2–4 checks a day, none at night; 2–6 h to react**) · WOAH ch. 7.10 · Guo et al. 2026 · the fail-safe ("C is built on A; with the AI off, A still runs") · the pen pilot as step 1 · the app as the top layer | The matrix whose winner wasn't selected · the "heat stress only" title · names and affiliation (not anonymous) · the wrong reading of US 11,744,223 B2 |
| **v2 pptx** | Plain-language title and problem ("the thermostat never looks at the chickens") · simple approaches A/B/C · honest matrix where C scores **lower** on safety · decision rule (hot + panting → cool; cold + huddling → heat; else alert) · power cut as one cause, detected when fans don't respond · US 11,350,610 B2 · Malone's "~10 min" | "[Team Name]", the reference naming a member, overflowing text, impact without numbers, an architecture diagram in place of a TO-BE map |
| **Poster v3 (A1, earlier)** | The computer-vision figures: the **chick-distribution panels** (huddled = too cold, spread = comfortable, at the walls = too hot) and our **detector on a real, unseen flock** | The A1 portrait format |

---

## ⚙️ 4. The system

### 🏗️ 4.1 Control levels (ISA-95 / IEC 62264)

| Level | Role | Proposed hardware |
|---|---|---|
| **L0** sensors and actuators | Overhead camera per zone · T/RH probe per zone · current sensor on each fan · fans, pad pump, heater | IP camera (RTSP) · SHT3x-type probes · CT clamps · existing house equipment |
| **L1** deterministic controller | Age-based T/RH band, staged outputs, interlocks, **minimum ventilation always**, manual mode, safe fallback · GSM module for critical SMS | ESP32 or small PLC + relays |
| **L2** edge AI supervisor | Detection, zone indices vs age-and-hour baseline, cause diagnosis, requests for bounded actions, verification, single-chicken alerts, event log | **Raspberry Pi 5 (8 GB)**, one per camera: YOLO11n runs at ≈ 7 frames/s (Ultralytics benchmark, ONNX, 640 px), and behaviour needs 1–5. Add the **Raspberry Pi AI HAT+** (Hailo accelerator) only if single-chicken tracking needs more frames per second. Training stays on the laptop. |
| **L3** supervision | **Mobile app**: alerts, live status, history, farmer feedback | Farmer's phone + small backend |

```mermaid
flowchart TB
    L3["📱 L3 · Supervision<br/>mobile app + backend"]
    L2["🧠 L2 · Edge AI supervisor<br/>Raspberry Pi 5: detect, diagnose, verify"]
    L1["🔌 L1 · Deterministic controller<br/>ESP32 / PLC: limits, interlocks, min. ventilation"]
    L0["📷🌡️🌀 L0 · Sensors and actuators<br/>camera, T/RH probes, fans, pads, heater"]
    L0 -- "images, T, RH, fan current" --> L2
    L0 -- "T, RH, fan current" --> L1
    L2 -- "request a bounded step" --> L1
    L1 -- "relay commands" --> L0
    L2 -- "events, clips, status" --> L3
    L3 -- "ack, mode, approve" --> L1
    L1 -- "critical SMS (GSM)" --> F["🧑‍🌾 Farmer"]
```

**How to read it:** only **L1** ever touches a relay. L2 and the app can only *ask* L1 for a change, and L1 checks every request against its limits first. Cut any line above L1 (the AI, the network, the phone) and the house still runs safely on L1, which can still text the farmer by itself.

> [!IMPORTANT]
> **Golden rule: the AI proposes, L1 disposes.**
> - The AI never drives a relay directly. It requests setpoint steps *inside farmer-approved limits*.
> - L1 keeps working if L2, the network or the app fails.

### 🧩 4.2 Response matrix: what the MVP does

| Seen in a zone (vs baseline) | T & RH say | Probable cause | Automatic action (bounded) | Farmer, via the app | Verification |
|---|---|---|---|---|---|
| Birds pant, spread to the walls, activity drops | T above the age band | Heat | +1 ventilation stage; pads on if RH allows | Info | Distribution and activity back to baseline within N min |
| Same | T near the band, RH high | Humid heat (birds can't lose heat by evaporation) | More air speed; pads **off** | Info | Same |
| Chicks huddle under the heater | T below the band | Cold | Heater +1; ventilation down to minimum, never below | Info | Dispersal rises |
| Birds avoid one area | Local T low or air speed high | Draught | None (inlet trim later) | Warning "inspect zone" + clip | Area re-occupied |
| Any stress pattern | Fans commanded but drawing no current | Fan failure or power cut | Standby fan if there is one | **Critical**: push + SMS | Fan current and behaviour recover |
| Stress persists after the action | — | Action not enough | Hold at the limit; no further steps | **Critical** | — |
| **One chicken acting strangely:** still while its zone is active, apart from the group, limping, beak open in normal air · also: immobile group, empty patch, crowding at a drinker | T & RH normal | Not climate (may be illness) | None | Warning + clip with a red box; farmer confirms, rejects or marks "not sure" | The answer is logged and becomes a training label |

```mermaid
flowchart TD
    B["📷 Abnormal behaviour<br/>in a zone"] --> FAN{"🌀 Fans commanded<br/>but no current?"}
    FAN -- yes --> PC["🚨 Fan failure / power cut<br/>Critical: push + SMS"]
    FAN -- no --> T{"🌡️ T vs age band"}
    T -- "above" --> HEAT["🔥 Heat<br/>+1 ventilation stage<br/>pads if RH allows"]
    T -- "near, RH high" --> HUM["💧 Humid heat<br/>more air speed, pads OFF"]
    T -- "below" --> COLD["❄️ Cold<br/>heater +1, ventilation to minimum"]
    T -- "normal" --> NC["🟥 Not climate<br/>Warning + clip to farmer"]
    HEAT & HUM & COLD --> CHK{"✅ Back to baseline<br/>within N min?"}
    CHK -- yes --> OK["ℹ️ Info: logged"]
    CHK -- no --> HOLD["🚨 Hold at limit<br/>Critical alarm"]
```

**How to read it:** the table above as a decision tree. The fan-current check comes first, because no climate correction helps if the fans aren't turning. Then T and RH pick *one* bounded action. Every automatic action is followed by the same camera check, and a failed check stops further steps and calls the farmer. The draught row (inspect only, no action) is left out to keep the tree readable.

**✅ Tested indices:**
- bird count;
- activity (optical flow);
- immobility per zone.

**🔜 Planned indices:**
- cluster index;
- distance to the walls and the heater;
- drinker crowding.

### 🛡️ 4.3 Safety rules (from Ala's brief)

- **Deterministic limits** in L1; the AI only requests steps inside them.
- **Two thresholds plus a minimum time between switches**, so fans don't flap on and off.
- **Minimum ventilation is always maintained.**
- **The fan's actual state is verified** by current sensing, not just the command sent.
- **Manual mode, a command log, and a safe local fallback** on sensor, network or reboot failure.
- **An image-quality gate:** when the lights change or the camera fails, actions are held and the event is logged.
- **Shadow mode first.** On the farm, the system only proposes while the farmer acts. It gets bounded AUTO on one zone only after that.

### 🧪 4.4 What is already proven

Full details in [anomaly-detection-plan.md](anomaly-detection-plan.md) §4 and [cv-feasibility/](cv-feasibility/README.md).

**✅ Proven:**
- **Detection:** YOLO11n fine-tuned on the PIO dataset in 3 minutes reaches **mAP50 0.88** (0.89 on a leakage-free subset).
- **Speed:** **65 ms per frame on CPU**.
- **Real time on real footage:** the pipeline ran faster than real time on CCTV video.
- **Fine-tuning is mandatory:** the off-the-shelf model finds only 0.1 % of the birds.

**⚠️ Limits found:**
- Counting error is ≈19 %.
- In a dense flock, individual track IDs last ≈6 s.
- So the claims stay **zone-level and baselined**.

### 🟥 4.5 Single-chicken anomaly alerts (added 30 Oct)

The camera has **two jobs**:
1. **The flock (the core):** collective behaviour such as huddling or crowding at the walls is diagnosed with zone T & RH and corrected automatically (§4.2).
2. **Single chickens (the second job):** a chicken that behaves strangely on its own gets a **red box** and a **short video clip on the farmer's app**. It never changes the climate.

This comes from Ala's proposal (`alaproposal.pdf`, §4, §5, §8 and §10) and from what the Zaghouan farmer told Ala. When a chicken is ill, the farmer sees lower activity, long immobility, isolation from the group, less eating and drinking, and open-beak or noisy breathing.

- **What it flags** (each compared with that zone's normal behaviour for the birds' age and the time of day, so resting is not an alert):
  - how long a bird stays still while the rest of its zone is active;
  - distance from the group (isolation);
  - limping or abnormal posture, and an open beak while T & RH are normal, if the image quality allows reliable labels;
  - visits to the drinker and feeder.
- **What the alert shows:**
  - a red box if the bird is still tracked, otherwise the zone;
  - the clip, how long it has lasted, and the local T & RH;
  - buttons: Confirm / Reject / Not sure.

  Example: *"Zone B: low activity and isolation for 25 min. Inspection recommended."*
- **What it doesn't do:** name a disease. A behaviour confirmed by the farmer is not a confirmed illness. Any vet diagnosis is recorded separately, and notifiable diseases (avian flu, Newcastle) go through the vet.
- **Closest paper:** Broiler-Net (Ehsan & Mohtavipour 2024) uses the same three blocks: detect the chickens, track individuals across frames, flag abnormal behaviour such as inactivity. It's on the poster as [8].
- **Training and test data:**
  - our PIO-trained detector, which already finds the birds;
  - public posture labels (Elmessery et al. 2023: lethargic, lame, open beak…; access to be requested);
  - the farmer's own answers in the app, which become local labels;
  - testing at the partner farm, split by day.
  - Could: a droppings-photo check with the Machuve Zenodo dataset.
- **Honest limits from our own video test:**
  - in a dense flock, a track ID lasts about 6 s, so following one bird for 25 min needs a higher frame rate, re-identification or a closer camera;
  - otherwise the alert falls back to the zone.
  - A simple "not moving for 30 s" rule flagged half the flock while resting, so the rules must be relative and baselined.
  - Few birds get sick in a healthy flock, so by 12 Dec we report the cases we actually see.

---

## 📱 5. The mobile app (new)

The app is the farmer's window into the house from anywhere. It is the L3 supervision layer, and **it is not in the control path**: if the phone, the internet or the app fails, the house keeps running safely on L1, and critical alarms still go out by SMS.

On the poster's maps, the app is how the TO-BE farmer lane works:
- **B3 (behaviour checked by hand, none at night):** the camera watches all the time, and the app pushes an alert at any hour.
- **B4 (cause guessed, fix not verified):** every alert carries the cause, the action and whether it worked.

### 🚨 5.1 Job 1: signal abnormal chicken behaviour

Alerts follow industrial alarm management (ISA-18.2 / IEC 62682). Every alert has a priority, a cause and an expected response.

| Priority | When | How it reaches the farmer | Example |
|---|---|---|---|
| **Critical** | Birds not back to baseline after the action · fans not responding (power cut, fan failure) · T or RH outside the safe limits | Push with sound + **SMS from the controller's GSM module** (works without internet) · repeats until acknowledged | "Zone 2: birds still at the walls 10 min after +1 fan stage. Fan 3 draws no current." |
| **Warning** | One chicken acting strangely · abnormal behaviour with no climate cause: immobile group, empty patch, crowding at a drinker | Push with a 10-s clip (red box on the bird), the zone, and current T/RH · "Inspect zone 2" | "Zone B: one chicken has stayed still and apart from the group for 25 min while the zone is active. T and RH normal. Inspection recommended." |
| **Info** | Automatic correction done and verified | Silent entry in the event feed + daily summary | "06:12 chicks huddling, T 2 °C under the band → heater +1 → spread again at 06:21." |

**❓ Every alert answers four questions, then asks one:**
1. **What was seen:** the zone, the behaviour, and a snapshot or clip.
2. **Why:** T and RH against the target band for today's bird age.
3. **What the system did.**
4. **Did it work.**
5. **The question:** buttons for **Confirm / Reject / Not sure**. These answers measure false alarms and grow our labelled dataset (Ala's protocol).

**🔕 Alarm discipline:**
- One alert per event, not per frame.
- Deadbands and a minimum time between repeats.
- Info alerts make no sound.
- Alerts are suppressed during lighting changes, or when the farmer marks "I'm in the house".

> [!TIP]
> A farmer who gets 30 notifications a night turns the app off. Few alerts, each worth reading, is the goal.

```mermaid
sequenceDiagram
    autonumber
    participant C as 📷 Camera (L2)
    participant L1 as 🔌 Controller (L1)
    participant B as ☁️ Backend
    participant P as 📱 Farmer's phone
    C->>C: zone index off baseline
    C->>L1: request +1 ventilation stage
    L1->>L1: check limits and interlocks
    L1-->>C: step applied
    C->>C: wait N min, check birds
    alt birds recovered
        C->>B: Info event (silent)
        B->>P: entry in the event feed
    else no recovery
        C->>B: Critical event + clip
        B->>P: push with sound, repeats until ack
        L1->>P: SMS via GSM (no internet needed)
        P-->>B: Confirm / Reject / Not sure
    end
```

**How to read it:** time runs downwards. A successful correction never wakes the farmer up; it only adds a line to the feed. Only a failed correction makes noise, and it does so twice: by push through the internet, and by SMS straight from the controller in case the internet is down.

### 📊 5.2 Job 2: keep the farmer updated on the farm

| Screen | What it shows |
|---|---|
| **Home** | One status per zone (OK / watching / acting / alarm) · current T and RH against today's target band · time of the last update |
| **Zone** | Snapshot on demand · T, RH and a heat-stress index · flock activity and distribution against their baseline · 24-h charts |
| **Equipment** | Fan stage, pads, heater: **commanded vs actually running** (current sensing) · camera and sensor health |
| **Events** | Timeline of detections, actions, checks, alarms and the farmer's answers · export for the vet or technician |
| **Flock** | Bird age · daily mortality entry (replaces the paper log, today's only KPI in the AS-IS) · daily summary: time in band, events, corrections |
| **Mode** | Auto / Advise only (shadow) / Manual |

### 🔐 5.3 What the farmer can and can't do from the phone

- **Can:**
  - acknowledge alarms;
  - switch mode;
  - approve an action the system proposes in Advise-only mode.
- **Can't:**
  - drive a relay directly;
  - go outside the L1 limits;
  - switch off minimum ventilation.

  Every remote command passes through L1, which checks interlocks first. A phone on a weak rural network is the least reliable link in the chain, so it must never be able to put the flock at risk.

### 🇹🇳 5.4 Design constraints for a Tunisian farm

- **Weak coverage:**
  - text and small JPEG snapshots, no video streams;
  - SMS fallback for Critical alarms;
  - "last update hh:mm" always shown, so old data is never mistaken for live.
- **Language:** the app is in French and Arabic, with colours and icons readable at a glance. The poster and pitch stay in English.
- **Privacy:**
  - video stays on the edge box; only alert clips and snapshots leave the farm;
  - filming needs the farmer's consent (checklist, §11).
- **Several users (optional):** the farmer, a worker, and the vet (read-only events).

### 🛠️ 5.5 How we build it (recommendation)

- **Phase 2 PoC:** alerts through a **Telegram bot + SMS**. It works in a day, needs no app store, and is enough to measure alert latency.
- **Phase 3 MVP:** a **Flutter app** (Android first) with the screens in §5.2.
  - Data path: the edge box publishes status and events over **MQTT** to a small backend, which sends push notifications (Firebase Cloud Messaging).
  - The farmer uses the app during the shadow-mode trial.

> [!WARNING]
> **Scope warning:** the app is a *Should*, while the loop in §4 is the *Must*. The app must not eat the time the loop needs.

### 🏆 5.6 What the app adds to the score

- **Digitalisation**, one of the four theme emphases.
- **The user manual and the visible MVP** for Phase 3.
- **Impact KPIs logged automatically:**
  - alert latency (behaviour onset → phone);
  - time to acknowledge;
  - false alarms per monitored hour;
  - share of alerts the farmer confirms;
  - time in the target band.

---

## 🎯 6. Scope (MoSCoW)

| Priority | Features |
|---|---|
| **Must** (PoC, Phase 2) | Camera detection + zone indices (activity, distribution) with age-and-hour baselines · T/RH per zone · cause rules (heat / humid / cold / not climate) · L1 controller with bounded steps on fans, pads, heater (bench) · camera verification · fan-state feedback · alerts to the phone (Telegram bot) + critical SMS · event log · safe fallback |
| **Should** (MVP, Phase 3) | **Single-chicken anomaly alerts** with red box and clip (§4.5) · **Mobile app** (alerts with clip and cause, live T/RH and equipment status, confirm/reject, daily summary, mortality entry) · farm shadow mode, then bounded AUTO on one zone · cluster index, distance to walls and heater, drinker crowding · energy metering |
| **Could** | Close camera for panting · droppings photo in the app, screened with the public PCR-labelled dataset [Machuve] · NH₃/CO₂ · water meter · pre-cooling from the STEG schedule + weather forecast |
| **Won't** (this challenge) | Naming a disease (the vet does that) · power backup / battery bridge (alarm only) · any automatic medication or culling |

---

## 📍 7. Phase 1: where we stand

**The final poster is done** on the official TSYP14 template: [poster/final.pdf](poster/final.pdf). It shows the team name **Chick-Eye** (added 30 Oct) but **no member names**; the footer QR code (added 30 Oct, from poster/qrcode_….png) opens the Google Drive folder "IAS_Challenge_1st_phase_submissionQRcode" through the me-qr.com link q.me-qr.com/usakpneg and is also clickable in the PDF; no TSYP code was issued, and the file metadata is scrubbed. Under each section title, the template's grey instructions to authors ("Which process you improve…") were replaced by our own one-line key message in the same grey italic style (30 Oct); the References line "Every source cited on this poster, IEEE style" stays. Files are listed in §12.

**🧾 What each section now says, in one line:**

| § | Content |
|---|---|
| 1 Problem | Written so anyone can follow it: what a broiler house is, then "the thermostat reads the air temperature but never looks at the chickens". A 3-panel figure is titled *"In all three houses the thermostat reads 26 °C and says OK. The chickens disagree"*: too cold (squeeze under the heater), just right (spread out), too hot (move to the walls and pant). Our question, in a box: *can a camera watch the chickens all the time, see when they are uncomfortable, and make the fans, cooling and heaters fix the air, safely?* Scope: small pen → part of a real house. |
| 2 Context | Plain sentences: how the Zaghouan farm works today · why it matters (summer 2026, ≈13 % of poultry production lost) · where it goes wrong (humid air misleads the thermometer, 10 min to suffer if fans stop, nobody at night) · **baselines from the farmer: 2–4 checks/day, never at night; 2–6 h until someone reacts**. T and RH are spelled out here. |
| 3 AS-IS | Swimlane (house · controller · flock · farmer) with KPIs and B1–B4: blind controller, humidity out of the loop, checks by eye, cause guessed and power cut found late |
| 4 Research | Literature (Lara, Ma, Kashiha, Guo 2026, Agung) · 3 patents (US 11,744,223 B2 closest, US 11,350,610 B2, US 10,321,665 B2) · EU 2007/43/EC + 98/58/EC · **WOAH 7.10: huddling, panting, wing spreading = thermal discomfort** · ISA-18.2 · gap statement |
| 5 Approaches | A smarter controller · B camera that alerts · C closed loop, each with a ✓/✗ line: *sees the birds · fixes T & RH itself · checks birds recover* |
| 6 Matrix | Criteria tied to B1–B4: **C 4.15, B 3.45, A 3.25**. C is scored *lower* on safety (3 vs 4) and on cost (3). Its feasibility by Dec 2026 was raised from 3 to **4** on 30 Oct: the public datasets and our trained detector let us pre-test before the farm. It stays below A (5), because C needs everything A needs plus the camera. Sensitivity: C stays first with any weight tripled, equal weights (4.00 vs 3.60) or safety doubled; A wins only if seeing the birds weighs < 10 %. |
| 7 Solution | C selected · fail-safe: "C is built on A, so with the AI off, A still runs" · **our detector on an unseen flock** (293 birds boxed, share per zone ≈ 30/15/15/40 %) + tiles: mAP50 0.88, 65 ms/frame CPU, ≈19 % count error |
| 8 TO-BE | Swimlane in the AS-IS notation with a camera lane and a "farmer + app" lane · decision table (camera sees + T/RH → cause → bounded action) · farmer app line |
| 9 Impact | < 2 min to detect (today 2–6 hours) · ≈ 4,400 TND/yr (of ≈ 26,500 lost today) · ≈ 1,100 kg feed/yr not wasted [20] · 24/7 watch (today 2–4 checks a day) · labelled as estimates, plus the pilot target ≥ 90 % of time in band |

**Our score estimate: ≈ 21–23 / 25** (ours, not official; [problem.md](problem.md) §2 has the scoring logic). It moved up because the AS-IS now uses the farmer's numbers, the standards include WOAH, and three patents are described correctly.

**🩹 Remaining weak spots:**
- ⚠️ **The farmer's numbers are estimates**, labelled "to confirm on site". The farm visit must document them.
- ⚠️ **US 11,744,223 B2 is close prior art.** It uses a camera to see presence and standing/lying per pen, then steers air outlets. Our difference:
  - zone T/RH diagnoses the cause;
  - we act on fans, pads and heater within L1 limits;
  - the camera verifies the result;
  - it is a low-cost retrofit for a floor broiler house.
- ⚠️ **Impact numbers borrow a 16.5 % mortality cut from another study.** They are labelled as estimates on the poster.
- ⚠️ **The TO-BE map's text is small** (≈12 pt when printed). Readable at 1 m, but not from further away.

**The zone shares on the detector photo** (≈ 30 / 15 / 15 / 40 %) come from 249 of the 293 boxes, recovered from the saved prediction image. They are rounded, and the caption asks the honest question: *heat, or just the feeders? Zone T & RH decide.*

---

## 🔬 8. Phases 2–3: validation and impact

**Season.** November and December have no heat waves, which works for us in two ways:
- **Cold cases are real:** chicks huddling under heaters during winter brooding give us real cold-stress events to test safely.
- **Heat cases are on the bench:** heat and humidity scenarios are run on the bench.

**📈 Scale-up path shown on the poster:**

```mermaid
flowchart LR
    P["🐣 Small pen<br/>~5 chicks, 0.5 m²<br/>prove the loop safely"] --> Z["🏠 One house zone<br/>shadow mode, then<br/>bounded AUTO"] --> H["🏭 Whole house<br/>one camera per zone"]
```

**How to read it:** each step only starts once the previous one has shown the loop is safe. This answers the judge question "five chicks isn't industrial": the pen is step 1, not the goal.

| Where | What | Output |
|---|---|---|
| **Zaghouan farm** | Interview + survey · synced video and zone T/RH · farmer labels each zone cold / comfortable / hot · test split by day | Real AS-IS, local labels, baselines |
| **Pen pilot** (Ala's plan, agreed with the farm) | About 5 chicks in a 0.5 m² pen for 2 weeks · approach A alone vs C on the same pen | First closed-loop data · time in band (target ≥ 90 %) · detection latency · manual interventions, A vs C |
| **Bench** | Scale-model house: a heater stands in for the birds' heat, plus fans, a humidifier and T/RH probes. Replayed video drives detection → diagnosis; the controller acts and recovery is logged | AS-IS vs TO-BE curves, response time, time in band |
| **Farm, MVP** | Shadow mode in winter brooding: the system proposes, and the farmer confirms in the app. Then bounded AUTO on one zone | Detection time, false alarms per hour, confirm rate, alert latency |
| **Farm, single-chicken alerts** | Every alert is confirmed, rejected or marked "not sure" by the farmer in the app; any vet diagnosis is recorded separately | Events found, missed and false alarms per monitored hour; the answers become local training labels |

**🧮 Impact formulas:**
- Avoided loss = birds per year × baseline mortality × reduction × live weight × price.
- **Poster estimate:**
  - 10,000 birds × 5 flocks per year;
  - 5 % baseline mortality;
  - 16.5 % reduction, as in Daniel et al. 2024;
  - 2 kg per bird;
  - 5.3 TND/kg.
- **Result:** ≈ 410 birds kept alive, **≈ 825 kg/yr** of live weight, worth **≈ 4,400 TND/yr**, out of **≈ 26,500 TND/yr** lost to deaths today (2,500 birds × 2 kg × 5.3 TND/kg).
- Every saved bird is counted at the full 2 kg, so this is an upper estimate for deaths that happen early in the flock.
- Replace the farm figures with the Zaghouan farmer's real numbers.
- **Environmental (poster, 30 Oct):** feed no longer wasted on birds that die: ≈ 410 birds × 2.7 kg = **≈ 1,100 kg feed/yr**. 2.7 kg is the feed a Ross 308 eats to reach 2 kg (day 32: 1,999 g, cumulative feed 2,684 g, FCR 1.343, Aviagen 2022 objectives [20]); real farms use more, so this is conservative. It replaced the old "825 kg live weight" row, which counted the same benefit as the economic row. Ventilation and heat are driven by actual comfort, and energy is measured if a meter is fitted.

**👥 Team split (4 members max):**
- vision and data, including the farm partnership and data protocol (Ala);
- L1 controller and bench hardware;
- app and backend;
- report, poster and pitch.

---

## 🎤 9. Likely judge questions

| Question | Answer |
|---|---|
| "Isn't this Fancom eYeNamic?" | eYeNamic measures activity and distribution and shows them. We close the loop: behaviour + zone T/RH → bounded action on fans, pads, heater → camera checks the birds recovered. And we do it as a low-cost retrofit for small farms. |
| "Isn't this a climate controller?" | Controllers act on air temperature (sometimes RH) from one probe. They never see the birds. We add the birds' response as feedback and as the check. |
| "What if the camera is wrong?" | The AI only requests steps inside L1 limits, and minimum ventilation is always kept. There is an image-quality gate. We run shadow mode before AUTO. False alarms are measured per monitored hour. |
| "Resting birds look immobile." | Correct, and our video test showed it. Rules are zone-level, relative ("immobile while the zone is active") and baselined by age and hour. |
| "What about power cuts?" | When fans are commanded but draw no current, the system raises a critical alarm by push and SMS. Backup power is out of scope, and existing generators stay in place. |
| "Why an app, not just SMS?" | SMS carries critical alarms only, and works without internet. The app carries the clip, the cause, the action and whether it worked, plus live T/RH and equipment status. The farmer's confirm/reject answers measure our accuracy. |
| "What if there is no internet?" | Control runs locally on L1. Critical alarms go out by SMS. The app shows the time of the last update. |
| "Can you detect sick chickens?" | We spot **single chickens acting strangely** (still while the others move, apart from the group, limping, beak open in normal air), which is what the farmer told us sick birds do. The app sends a clip with a red box. We train on public data and test at the partner farm. We don't name the disease: that's the vet's job, and some diseases must be reported by law. |
| "Real data?" | Public PIO dataset now, plus the Zaghouan partner farm from November. *(Only say "partner farm" with the farmer's consent.)* |
| "Isn't US 11,744,223 B2 the same thing?" | It uses a camera to see presence and standing/lying per pen, then steers air outlets. It doesn't use zone T/RH to find the cause, doesn't choose between air, cooling and heating, and doesn't check that the birds recovered. Ours is also a low-cost retrofit with deterministic limits. |
| "Why does C score lower on safety?" | Because a new loop is unproven. That's why C is built on A: with the AI off, the controller still runs A, and the existing thermostat stays as backup. Shadow mode comes before AUTO. |
| "Five chicks in a pen isn't industrial." | Agreed. The pen is step 1 to prove the loop safely; then one zone of a real house, then the whole house. |
| "Your detector photo shows birds at the sides. Is that heat stress?" | Not necessarily: feeders and drinkers also attract birds. That's exactly why the camera alone doesn't decide; zone T & RH give the cause. |

---

## 🗓️ 10. Next steps

| When | Task |
|---|---|
| **29–30 Oct** | Team check of the final poster (§12). Fill in the TSYP code. **Submit the PDF**, not a re-saved .pptx, to keep it anonymous. If the farmer confirms the AS-IS before then, drop "to confirm on site". |
| **Early Nov** | Farm visit (checklist §11) · Espacenet search for 1–2 more patents · start the Telegram bot alert prototype |
| **Nov** | Farm video + T/RH data · comfort indices and baselines · L1 bench · replay loop · Phase 2 report + PoC |
| **By 12 Dec** | Flutter app · shadow mode, then bounded AUTO on one zone · impact numbers · user manual · pitch |

```mermaid
gantt
    title Chick-Eye timeline to the final
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    section Phase 1
    Final poster check and submit     :done, p1, 2026-10-29, 2d
    section Phase 2
    Farm visit, patents, Telegram bot :f1, 2026-11-01, 10d
    Farm data, indices, L1 bench      :f2, 2026-11-05, 20d
    Report + PoC                      :f3, 2026-11-15, 15d
    section Phase 3
    App, shadow mode, bounded AUTO    :m1, 2026-11-20, 20d
    Impact numbers, manual, pitch     :m2, 2026-12-01, 11d
    Final                             :milestone, 2026-12-12, 0d
```

**How to read it:** each bar is one row of the table above, placed on the calendar. The bars overlap on purpose: farm data starts while the bench is still being built, and the app is built while the Phase 2 report is written. Exact Phase 2 dates are our planning guess, not the official deadlines.

---

## 📋 11. Farm checklist (first visit or call)

1. **Production:** flock size and age, house dimensions, closed or open house.
2. **Climate equipment:**
   - which controller, and how many sensors;
   - is humidity measured;
   - pads or foggers, and what switches them;
   - fans (number and kW), heaters, inlets.
3. **Monitoring today:**
   - who checks the birds, and how often;
   - **who checks at night**;
   - how mortality is recorded.
4. **Summer 2026:** what happened, losses by age, power cuts and how the fans recovered.
5. **Phone and connectivity:**
   - 3G/4G coverage in the house;
   - Android or iPhone;
   - French or Arabic;
   - whether the farmer would use an app or prefers SMS.
6. **Permissions:**
   - filming and data logging;
   - a shadow-mode trial;
   - naming "a partner farm in Zaghouan" in our material.
7. **Value:** what price the farmer would pay for a kit that does this.

---

## 📁 12. Poster files

**🏁 Final submission, on the official template:**
- [poster/final.pdf](poster/final.pdf): **submit this one**.
- [poster/Smart-Poultry-Guardian_TSYP14_Poster_final.pptx](poster/Smart-Poultry-Guardian_TSYP14_Poster_final.pptx): editable. Re-saving it in PowerPoint writes your name into the metadata, so clear it (File → Info → Inspect Document) before exporting again.
- [poster/Smart-Poultry-Guardian_TSYP14_Poster_final_preview.png](poster/Smart-Poultry-Guardian_TSYP14_Poster_final_preview.png): preview.

**Earlier drafts** (kept for reference; don't submit):
- Ahmed's first template version: [poster/Smart-Poultry-Guardian_TSYP14_Poster.pdf](poster/Smart-Poultry-Guardian_TSYP14_Poster.pdf) (+ .pptx, preview).
- Ala's version: [poster/TSYP14_IAS_Phase1_Poster_preview.pdf](poster/TSYP14_IAS_Phase1_Poster_preview.pdf) (not anonymous).
- The v2 pptx: [poster/Smart_Poultry_Guardian_Phase1_Poster_v2.pptx](poster/Smart_Poultry_Guardian_Phase1_Poster_v2.pptx) (still has "[Team Name]" and a reference naming a member).
- A1 portrait version (more detail, 21 references): [poster/poster_v3.html](poster/poster_v3.html) → [poster/Smart-Poultry-Guardian_Poster_v3_A1.pdf](poster/Smart-Poultry-Guardian_Poster_v3_A1.pdf).

---

## 📚 13. Sources

**Cited on the final poster** (same numbers as on the poster). In [poster/final.pdf](poster/final.pdf), every [n] in the text jumps to the reference list, and each reference links to the source online:

1. Aviagen, *Ross Broiler Management Handbook*, 2025 ([PDF](https://aviagen.com/assets/Tech_Center/Ross_Broiler/Aviagen-ROSS-Broiler-Handbook-EN.pdf); chick distribution while brooding: huddled, spread, at the walls) and *Arbor Acres Service Bulletin: Broiler Management in Hot Weather*, 2016 (at 80 % RH day-old chicks need air 9 °C cooler than at 40 %; behaviour is the first stress sign).
2. I. Nouira, *Business News*, 25 Aug 2026: ≈13 % of output lost by 22 July, RH up to 100 %, cuts of 2–4 h.
3. W. Belhaj, *Webdo*, 8 Sep 2026: 16 → 11 kt, up to 100 % mortality in some units, Zaghouan named.
4. B. Malone, *Developing a catastrophic mortality plan for broiler farms*, Univ. of Delaware: heat stress starts within ~10 min without ventilation.
5. Interview with the partner farmer, Zaghouan, Oct 2026 (Ala): 2–4 checks a day, none at night; 2–6 h from stress onset to reaction. *Estimates, to be documented at the visit.*
6. L. J. Lara, M. H. Rostagno, *Animals* 3:356–369, 2013.
7. Y. Ma et al., *Animals* 15(18):2732, 2025: open-mouth (panting) detection · W. M. Elmessery et al., *Agriculture* 13(8):1527, 2023: YOLO on 10,000 visual and thermal images labelled lethargic, slipped tendon, diseased eyes, open beak, pendulous crop or healthy.
8. M. Kashiha et al., *Biosyst. Eng.* 116:36–45, 2013 · T. Z. Ehsan, S. M. Mohtavipour, Broiler-Net, arXiv:2401.12176, 2024: detects broilers, **tracks individuals across frames and flags abnormal behaviour (inactivity, huddling)** as a sign of health problems. Reviewed in Sambo et al. 2025 (`Poultry_Disease_Detection_Using_Machine_Learning_A.pdf` in the repo).
9. Y. Guo et al., *J. Agric. Eng.* 57(3):2110, 2026: panting rate corrects apparent temperature.
10. M. I. A. Agung et al., *IAES IJ-AI* 14(4), 2025: behaviour indices alone can't separate high and low THI.
11. K. F. Daniel et al., *Animals* 14(23):3430, 2024: better ventilation control, mortality −16.5 %.
12. Patents, checked on Google Patents on 29 Oct:
    - US 11,744,223 B2 (Zhejiang Univ., 2023): a camera sees presence and standing/lying per pen and steers air outlets. **Closest prior art.**
    - US 11,350,610 B2 (LG Innotek, 2022): a camera compares behaviour with normal-state images, then zooms on the abnormal area. No T/RH loop in the claim.
    - US 10,321,665 B2 (Agrieosip, 2019, expired): claim 1 is temperature-driven vents and fans; sound-based stress analysis is in dependent claim 3.
13. Big Dutchman, Vento III; Fancom, eYeNamic (product documentation).
14. Council Directive 2007/43/EC, Annexes I–II (NH₃ ≤ 20 ppm, CO₂ ≤ 3,000 ppm, inside T ≤ outside + 3 °C above 30 °C); Directive 98/58/EC, Annex §13 (backup and alarm for artificial ventilation).
15. WOAH, *Terrestrial Animal Health Code*, ch. 7.10: "changes in the spatial distribution (e.g. huddling) of the birds may indicate thermal discomfort"; "excessive panting and wing spreading indicates heat stress"; backup power and alarm for artificial ventilation.
16. ANSI/ISA-18.2 and IEC 62682 (alarm management).
17. Z. Zhou et al., *Poult. Sci.* 104(8):105371, 2025: panting-graded ventilation, panting −65 %.
18. K. Boniche et al., PIO dataset, *Scientific Data* 13, 2026, plus our test in [cv-feasibility/](cv-feasibility/README.md).
19. *Webdo*, 19 Aug 2026: poultry price ceilings.
20. Aviagen, *Ross 308/308 FF Broiler Performance Objectives*, 2022: as-hatched, day 32, 1,999 g, cumulative feed 2,684 g. [PDF](https://aviagen.com/assets/Tech_Center/Ross_Broiler/RossxRoss308-BroilerPerformanceObjectives2022-EN.pdf)

**➕ Also used:**
- La Presse, 7 Sep 2026.
- Kapitalis, 31 Aug 2026.
- Tao & Xin 2003 (THVI).
- Massari et al. 2022 (vision indices).
- Campbell et al. 2024.
- D. Machuve et al., *Machine Learning Dataset for Poultry Diseases Diagnostics*, Zenodo, 2021 (doi 10.5281/zenodo.4628934): droppings images, PCR-labelled.
- ISA-95 / IEC 62264.

> [!CAUTION]
> **Caveat:** the 2026 figures are press-reported estimates from professional bodies, not final statistics. The AS-IS map and the farmer's numbers are to be confirmed at the farm.

Links:
[Business News](https://businessnews.com.tn/2026/08/25/chaleur-et-coupures-de-courant-le-cri-de-detresse-des-eleveurs-de-volailles/1415446/) ·
[Webdo crisis](https://www.webdo.tn/fr/actualite/national/canicule-coupures-delectricite-et-mortalite-laviculture-tunisienne-face-a-une-crise-sans-precedent/403690/) ·
[Webdo price ceiling](https://www.webdo.tn/fr/actualite/national/poulet-le-prix-plafond-passe-a-8950-dt-le-kilo/402766/) ·
[La Presse](https://www.lapresse.tn/2026/09/07/elevage-avicole-jusqua-100-de-mortalite-dans-certaines-unites-apres-la-vague-de-chaleur) ·
[Kapitalis](https://kapitalis.com/tunisie/2026/08/31/coupures-electriques-grosses-pertes-chez-les-industriels-de-la-volaille/) ·
[Malone, U. Delaware](https://www.udel.edu/content/dam/udelImages/canr/pdfs/extension/factsheets/Developing-a-Catastrophic-Mortality-Plan-for-Broiler-Farms-B.-Malone.pdf) ·
[Lara & Rostagno 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC4494392/) ·
[Ma et al. 2025 (OM-YOLO)](https://www.mdpi.com/2076-2615/15/18/2732) ·
[Elmessery et al. 2023](https://doaj.org/article/fd5ad39b0b374e5a9786e8d2a40119f8) ·
[Machuve droppings dataset](https://doi.org/10.5281/zenodo.4628934) ·
[Kashiha 2013 (KU Leuven)](https://lirias.kuleuven.be/retrieve/546170) ·
[Guo et al. 2026](https://www.agroengineering.org/jae/article/view/2110) ·
[Agung et al. 2025](https://ijai.iaescore.com/index.php/IJAI/article/view/26431) ·
[US 11,744,223 B2](https://patents.google.com/patent/US11744223B2) ·
[US 11,350,610 B2](https://patents.google.com/patent/US11350610B2) ·
[US 10,321,665 B2](https://patents.google.com/patent/US10321665B2) ·
[Big Dutchman Vento III](https://cdn.bigdutchman.com/fileadmin/content/egg-poultry-pig/products/en/Poultry-production-Pig-production-Climate-control-Vento-Big-Dutchman-en.pdf) ·
[Directive 2007/43/EC annexes](https://legislation.gov.uk/eudr/2007/43/annexes/data.xht) ·
[WOAH ch. 7.10](https://www.woah.org/fileadmin/Home/eng/Health_standards/tahc/current/en_chapitre_aw_broiler_chicken.htm) ·
[PIO paper](https://www.nature.com/articles/s41597-026-07114-5) ·
[PIO data](https://doi.org/10.5281/zenodo.16686320) ·
[Massari et al. 2022](https://www2.mdpi.com/2076-2615/12/7/846) ·
[Broiler-Net](https://arxiv.org/abs/2401.12176) ·
[Tao & Xin 2003](https://agris.fao.org/search/en/records/65df49616eef00c2cea25a05)
