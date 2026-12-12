<div align="center">

# 🐣 Chick-Eye · Smart Poultry Guardian

**The birds tell us when they are too hot or too cold. We listen, and we act on the air.**

*Team Chick-Eye · IEEE TSYP14 IAS Technical Challenge · partner farm: Zaghouan, Tunisia 🇹🇳*

<img src="pitch/deck/public/media/hero_box.png" alt="The Chick-Eye demo box: a pen with chicks, a camera on top, and the Raspberry Pi, ESP32 and fan on the side" width="720" />

</div>

---

## 🌡️ The problem

A broiler house's thermostat reads **air temperature only**, and nobody watches thousands of birds between
the farmer's rounds. But birds feel humidity too. At 2.5 °C above target, they feel +2.5 °C in dry air and
**+8 °C at 85 % humidity**. By the time a farmer sees panting or a pile of chicks, the flock has already
lost weight, or birds have died.

## 💡 Our answer: a loop that watches the birds

```mermaid
flowchart LR
    A["👁️ SEE<br/>camera watches the flock"] --> B["🧠 EXPLAIN<br/>temperature + humidity<br/>= felt temperature"]
    B --> C["🌀 ACT<br/>Pi sets the fan speed"]
    C --> D["✅ CHECK<br/>camera confirms the birds recover"]
    D --> A
    B -. "anything odd" .-> E["📱 TELL<br/>app push · SMS with no internet"]
```

1. 👁️ **See.** A camera tracks every bird. It flags huddling (cold), birds at the walls and panting (heat),
   and a single bird acting strangely, such as one fallen on its back.
2. 🧠 **Explain.** Temperature and humidity give the *felt* temperature, the one the birds live in.
3. 🌀 **Act.** A Raspberry Pi agent sets the fan speed. The camera then checks that the birds settle.
4. 🛡️ **Stay safe.** A separate ESP32 safety layer never trusts the Pi. It keeps minimum ventilation, runs
   its own thermostat if the Pi goes silent, and texts the farmer through a phone, even with no internet.
5. 📱 **Tell the farmer.** An app in Arabic and English shows alerts, a red box on the odd bird with a short
   clip, and manual control. It never names a disease. It says *"please check"*.

## 🏗️ How it is built

```mermaid
flowchart TB
    subgraph FARM["🏠 On the farm"]
        CAM["📷 Camera"] --> PI["🍓 Raspberry Pi 4<br/>vision · agent · digital twin"]
        PI <-->|"UART, 9 ms"| ESP["🔌 ESP32 safety layer<br/>sensor · fan · LCD"]
        ESP --> FAN["🌀 Fan"]
    end
    PC["🖥️ Backup PC<br/>same agent, takes over"] -.->|"if the Pi stops"| ESP
    CAM -.-> PC
    PI --> CLOUD["☁️ Firebase<br/>alerts · photos · clips"]
    PC -.-> CLOUD
    CLOUD --> APP["📱 Farmer app<br/>Flutter · AR / EN"]
    ESP -->|"SMS, no internet needed"| PHONE["📞 Farmer's phone"]
```

| Layer | Runs on | Its job | If it fails |
|---|---|---|---|
| 👁️ **Vision** | Raspberry Pi 4 | Detects and tracks birds and reads flock behaviour | The edge marks the camera "no vision" and keeps controlling on temperature |
| 🧠 **Edge agent** | Raspberry Pi 4 | Felt-temperature control, behaviour rules, alerts, the house twin | The backup PC takes over; otherwise the ESP32 runs its own thermostat |
| 🛡️ **Safety layer** | ESP32 | Minimum ventilation, hard limits, SMS | A hardware watchdog restarts it within 10 s |
| ☁️ **Cloud + app** | Firebase + Android | Push alerts with photo and clip, history, manual control | Alerts still go by SMS |

All parts talk through MQTT messages with JSON contracts ([`shared/schemas/`](shared/schemas/)). The
thresholds live in one place ([`config/`](config/)), shared by the Python edge and the C++ firmware.

## 🆕 What is new in Phase 3

<table>
<tr>
<td width="50%"><img src="docs/demo_frames/flip1.jpg" alt="Live camera view: 14 printed chicks tracked, one red box on a flipped chick, a blue outline around the huddle" /></td>
<td>

**🔩 From simulation to hardware**
* ESP32 safety layer on a real board: DHT22 sensor, LCD and PWM fan. Its C++ matches the Python reference
  tick by tick.
* Pi ↔ ESP32 serial link: 0 bad frames, 9 ms round trip.
* 📵 **SMS with no internet**, proven on the bench for a fallen bird and an internet cut.
* 🐥 **A fallen chick in seconds**: red box, push and SMS. It stays red until the farmer acknowledges it.

</td>
</tr>
</table>

* 🖥️ **The Pi crashes, the birds never notice.** A cheap PC runs the same agent and takes over. Measured on
  the bench: the camera and ESP32 switch **0.3 s** after the Pi stops, the farmer gets a
  *"backup in charge"* push in **8 s**, and everything returns to the Pi by itself.
  → [`tools/backup_server.py`](tools/backup_server.py)
* ⏱️ **Time to danger: a digital twin of the house.** Every minute, the edge replays the house model from
  the live reading: *what if the fan, the heater or the power failed now?* A real fan alarm then says
  *"heat stress in about 13 min if not fixed"*. Tested on 900 simulated failures in a house the twin
  gets wrong by up to ±30 %: it saw **85–89 %** of the dangerous ones coming, with a median timing error
  of **2 min** (SIM). → [`edge/spg/agent/outlook.py`](edge/spg/agent/outlook.py),
  [E7 results](experiments/results/e7_time_to_danger/README.md)
* 🙈 **Camera covered or dusty?** "No vision" alert in 8 s on the app and the LCD, cleared when the lens
  is clean.
* 📺 **Jury screen** at `/jury`: live video, fan, felt temperature, the twin's countdown and who is in
  charge (Pi or backup), on one big page.
* ✅ **Preflight**: `bash tools/demo_stack.sh check` tests the broker, camera, ESP32, cloud and backup
  server, then says READY.

## 📊 Key numbers

Every number carries a label. **🟢 REAL** = hardware or farm data. **🟡 SIM** = our code on a house model
not yet fitted to a real farm. **🔵 EST** = estimate. The full table, with each claim and its check, is
[`experiments/SCORECARD.md`](experiments/SCORECARD.md).

| | Result | Label |
|---|---|:---:|
| 🎯 Bird detection | mAP50 **0.97** on a barn never seen in training (YOLO11n, 5.3 MB) | 🟢 REAL |
| ⚡ Pi 4 speed | **3.98 fps** detection + tracking on ~225 birds at 320 px, no accelerator | 🟢 REAL |
| 🎥 Multi-camera fusion | **94 %** precision, 7 cm mean position error (4 cameras, 130 birds) | 🟢 REAL |
| 🕗 Unattended run | **8.9 h** as a boot service, no crash, memory flat, camera back alone after a 34 min outage | 🟢 REAL |
| 🐥 Fallen printed chick | 100 % on held-out layouts; 14/14 figures tracked at ~8 fps on the Pi | 🟢 REAL (printed) |
| 🖥️ Backup takeover | switch 0.3 s, push 8.4 s, back to the Pi ~10 s after it returns | 🟢 REAL (bench) |
| 📵 SMS with no internet | fallen bird and internet cut texted by the ESP32 | 🟢 REAL (bench) |
| ⏱️ Time to danger | 85–89 % of dangerous failures foreseen, ±2 min median error | 🟡 SIM |
| 🛡️ Pi crash, ESP32 alone | in charge in ≤ 129 s, fan never below minimum (20/20 runs) | 🟡 SIM |
| 💸 Fan energy | **−36 %** vs an on/off thermostat at equal comfort | 🟡 SIM |
| 🧪 Automated tests | about 780: edge 454, firmware 51, app 176, backend 95 | code |

Corrections to the submitted poster and report: [`ERRATA.md`](ERRATA.md). Costs and payback:
[`docs/economics.md`](docs/economics.md).

## 🗺️ Repository map

| Folder | What is inside | Start here |
|---|---|---|
| 👁️ [`cv-feasibility/`](cv-feasibility/) | Vision: training, evaluation, Pi benchmarks, camera publisher, demo detector | [README](cv-feasibility/README.md) |
| 🧩 [`models/`](models/) | The printed-chick pose classifier used by the live demo | |
| 🧠 [`edge/`](edge/) | Edge agent, digital twin, safety reference, house simulator, scenarios | [README](edge/README.md) |
| 🔌 [`firmware/`](firmware/) | ESP32 safety controller (C++, PlatformIO) and bench tests | [README](firmware/README.md) |
| 📱 [`app/`](app/) | Flutter farmer app (Arabic, English) | [README](app/README.md) |
| ☁️ [`backend/`](backend/), [`firebase/`](firebase/) | Edge API, cloud bridge, push, Firestore rules, jury screen | [README](backend/README.md) |
| 🧪 [`experiments/`](experiments/) | E1–E7: closed loop, energy, psychrometrics, twins, failover, time to danger | [REPORT](experiments/REPORT.md) |
| ⚙️ [`config/`](config/) | Farm, age curve, agent, safety, alarms, demo: one source for edge and firmware | |
| 📜 [`shared/schemas/`](shared/schemas/) | JSON contracts between vision, edge, ESP32 and app | [vision contract](docs/vision-contract.md) |
| 📚 [`docs/`](docs/) | System overview, architecture, hardware and wiring, demo runbook, user manual, design history | [index](docs/README.md) |
| 🧰 [`tools/`](tools/) | Pi deploy, demo stack, backup server, preflight | [demo runbook](docs/DEMO_RUNBOOK.md) |
| 🎤 [`poster/`](poster/) · [`phase2/`](phase2/) · [`pitch/`](pitch/) | The deliverables: Phase 1 poster, Phase 2 report and slides, Phase 3 final deck | [pitch](pitch/README.md) |

Design documents: [`docs/system-overview.md`](docs/system-overview.md) (the whole system on one page),
[`docs/architecture.md`](docs/architecture.md) (MQTT topics and schemas) and, for the history of the design,
[`docs/design/`](docs/design/) (the first system architecture, the pilot pen design in French, the innovation
brainstorm).

## 🚀 Run it

**No hardware, in two minutes:**

```powershell
cd edge; .venv\Scripts\python -m spg.sim.run scenarios\fan_failure.yaml
```

```powershell
cd app; flutter run -d chrome --dart-define=SPG_DEMO=true
```

**On the Raspberry Pi** (from Git Bash on the PC): deploy, then check before going on stage.

```bash
bash tools/deploy_to_pi.sh
ssh <pi> 'bash ~/spg/tools/demo_stack.sh check'
```

* 🔧 Full install, test and deploy guide: [`docs/HANDOVER.md`](docs/HANDOVER.md)
* 🎬 Jury demo, step by step: [`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md)
* 👨‍🌾 Farmer's manual, in English and Arabic: [`docs/USER_MANUAL.md`](docs/USER_MANUAL.md)
* 🪛 Wiring: [`docs/wiring/guide.md`](docs/wiring/guide.md)

## ⚖️ Scope and honest limits

* 🌀 The system manages climate **through ventilation**. Heating stays on the farm's own thermostat.
  Evaporative cooling, ammonia and CO2 are out of scope for the pilot.
* 🩺 Single-bird alerts say *"acting strangely, please check"*. They never name a disease.
* 🏠 The house model is **not yet fitted to the Zaghouan farm**. Every 🟡 SIM number, including the twin's
  countdowns, will be measured again with the pilot's logs.
* 🐥 The live demo runs on **3D-printed chicks** with a colour detector and a pose classifier trained on
  those prints. It shows the whole alert and safety chain, not the vision's accuracy on live birds.
* 🐔 The 10-behaviour model is weak for panting (AP 0.10) and on camera setups it has not seen, so the
  dedicated panting model stays in charge of heat stress.

---

<div align="center">

🐣 **Team Chick-Eye** · IEEE IAS SUP'COM Student Branch Chapter · TSYP14

</div>
