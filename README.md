# Smart Poultry Guardian

**Team Chick-Eye · IEEE TSYP14 IAS Technical Challenge · partner farm: Zaghouan, Tunisia**

A broiler house's thermostat looks at air temperature only, and nobody watches the birds between farmer
rounds. Smart Poultry Guardian closes that loop:

1. **A camera watches the flock**: huddling (cold), birds at the walls and panting (heat), activity, and a
   single bird acting strangely.
2. **Temperature and humidity explain why**: at 2.5 °C above target, birds feel +2.5 °C at 40 % humidity but
   +8 °C at 85 %, so the system regulates the *felt* temperature, not the air temperature.
3. **The system acts on ventilation**: a Raspberry Pi edge agent sets the fan speed, and the same camera
   checks that the birds recover.
4. **A separate safety layer never trusts the Pi**: an ESP32 keeps minimum ventilation, takes over with a
   plain thermostat if the Pi goes silent, and texts the farmer through a phone gateway, with no internet.
5. **The farmer gets an app in Arabic and English**: alerts, a red box and a short clip for an odd bird,
   confirm or reject, and manual control. The system never names a disease.

## Status (8 December 2026)

| Part | State |
|---|---|
| Vision (YOLO11n + ByteTrack, multi-camera fusion) | trained and tested on public farm data; measured on a cooled Raspberry Pi 4 (8.9 h run, no crash, no leak) |
| Per-bird behaviour model (10 classes) | trained (macro AP 0.514 on unseen videos); loses half its skill on an unseen camera setup, so panting keeps its own model |
| Edge agent, safety controller, simulator | built, 424 automated tests |
| ESP32 firmware | its C++ matches the Python reference tick by tick (51 native tests); **runs on the bench board** (LilyGO ESP32, DHT22, LCD, relay fan), linked to the Pi over UART |
| SMS without internet | **proven on hardware**: the ESP32 texts the farmer's phone through an Android SMS gateway for a bird down and for an internet cut |
| Farmer app (Flutter, EN/AR) and cloud bridge | built, 176 + 86 tests; live pushes with photo and clip, red box until the farmer acknowledges |
| Jury demo (Pi camera, 14 3D-printed chicks) | **rehearsed end to end with no PC**: huddle → fan slows + push; flipped chick → red box + push + SMS; internet cut → SMS. See [`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md) |
| Camera on real chicks, closed loop on a farm | **not yet run**: the demo uses printed figures, not live birds |

## What changed since the Phase 2 report (28 Nov → 8 Dec)

**Hardware and safety layer**
* The ESP32 safety controller now runs on a real board (LilyGO ESP32) wired to a DHT22, a 16×2 LCD and a
  relay-switched 12 V fan, powered by a 3S pack through a buck converter. Final circuit:
  [`docs/wiring/final_circuit.png`](docs/wiring/final_circuit.png).
* Pi ↔ ESP32 link over the GPIO UART (the Pi's USB ports are unusable): 42 frames, 0 bad, 12/12 commands
  acknowledged, 9 ms round trip.
* New `internet_lost` alarm: the bridge checks reachability every 5 s and the ESP32 texts the farmer
  (60 s on the farm, 10 s in the demo).
* New `bird_down` alarm: a fallen-bird camera alert travels in the edge heartbeat; the ESP32 texts it if
  the farmer has not acknowledged it in the app, or at once if the app is unreachable.
* A failed SMS is retried after 60 s instead of 30 min; a low phone battery no longer marks the SMS
  gateway as unavailable.
* After an edge restart, command numbering starts from the clock, so the ESP32 no longer ignores the edge.

**Vision on the Pi**
* Cooled Pi 4 (heatsinks + fan): 1.86 / 2.74 / 3.98 fps at 640 / 480 / 320 px with tracking, never
  throttled. Stage timing at 320 px: inference 41 %, tracking 27 %, decoding 26 %.
* Long run as a boot service: 8.9 h, 0.96 samples/s, no crash, memory flat (596–613 MiB), and the camera
  reconnected by itself after a 34 min network outage. Power-cut and camera-fault tests added.
* Recommended pilot stream: 1280×720 at 12.5 fps (decoding 1080p eats the CPU).
* Per-bird behaviour model (eat, drink, rest, walk, preen, forage, pant, peck, dust bathing, other):
  MobileNetV3-small distilled from EfficientNet-B0, 5.9 MB, macro AP 0.514. Report:
  [`cv-feasibility/results/behaviour_v1_report.md`](cv-feasibility/results/behaviour_v1_report.md).

**Jury demo on printed chicks**
* YOLO is trained on real broilers and misses 3D prints, so the exhibit uses a colour detector with
  perspective correction, size learning (a huddle still counts every bird) and mat detection.
* Flipped-chick detection: a pose classifier (MobileNetV3-small ONNX, run with OpenCV on the Pi) trained
  on 1,516 Pi crops, 100 % on held-out arrangements; live 14/14 figures tracked at about 8 fps.
* Huddle check on the camera drives the fan down and sends one push with photo and clip per episode.
* Faster alerts: the camera sends an alert with the next frame, the edge pushes it at once, the bridge
  sends pushes before uploads, and push titles say what was seen ("chick flipped", "flock huddling").
* The flagged bird stays red in the app's live view until acknowledged.
* `tools/demo_stack.sh` starts the whole Pi stack (broker, serial link, edge, bridge, camera, edge API)
  and runs at boot; `tools/deploy_to_pi.sh` deploys in one command.

**Pitch and documents**
* Phase 2 report (`livrable 2/`), 32-slide final deck with a Q&A loop video, 7-minute script, and Q&A
  preparation in [`pitch/QNA_PREP.md`](pitch/QNA_PREP.md).

What is measured, simulated or estimated is labelled everywhere: **REAL** (farm data or hardware),
**SIM** (our control code on a house model not yet calibrated on the farm), **EST** (estimate).

## Key numbers

The one table to quote is [`experiments/SCORECARD.md`](experiments/SCORECARD.md): each claim, its
measurement and a computed verdict. Corrections to the submitted poster and report are in
[`ERRATA.md`](ERRATA.md); the money in [`docs/economics.md`](docs/economics.md).

| | Result | Label |
|---|---|---|
| Bird detection | mAP50 0.888 on 329 leakage-free validation images; 0.970 on an unseen house | REAL |
| Pi 4 speed (heatsinks + fan) | 1.86 fps at 640 px, 3.98 at 320 px with tracking on ~225 birds; the five-bird pilot twin runs 1.35x real time, 1 h soak never throttled | REAL |
| Pi long run | 8.9 h as a boot service, no crash, memory flat, camera reconnected by itself | REAL |
| Behaviour model (10 classes) | macro AP 0.514 on unseen videos; 0.24 on an unseen camera setup | REAL |
| Flipped printed chick (demo) | pose classifier 100 % on held-out arrangements; 14/14 figures at ~8 fps on the Pi | REAL (printed figures) |
| SMS with no internet | bird down and internet cut texted to the farmer's phone by the ESP32 | REAL (bench) |
| Multi-camera fusion (4 cameras, 130 birds) | 94 % precision, 7 cm mean position error | REAL |
| Naive "still for 30 s" rule | flags 64 % of healthy birds, so single-bird alerts compare each bird with its flock | REAL |
| Pi crash | ESP32 in charge in ≤ 129 s, fan never below minimum (20/20 runs), SMS in ~91 s | SIM |
| Fan energy, variable speed vs on/off thermostat | −36 % at equal comfort; 3,000–4,100 TND and 4.1 t CO2 per 10,000-bird house per year | SIM + stated assumptions |
| Evidence clip (5 s, 640 px) | 2 MB RAM, 0.9 MB per alert | REAL video |

## Repository map

| Folder | What is inside | Start here |
|---|---|---|
| `cv-feasibility/` | vision: training, evaluation, Pi benchmarks, publisher, digital twin | [`cv-feasibility/README.md`](cv-feasibility/README.md) |
| `edge/` | edge agent, safety controller (Python reference), simulator, scenarios | [`edge/README.md`](edge/README.md) |
| `firmware/` | ESP32 safety controller (C++, PlatformIO) and bench tests | [`firmware/README.md`](firmware/README.md) |
| `app/` | Flutter farmer app (English, Arabic) | [`app/README.md`](app/README.md) |
| `backend/`, `firebase/` | edge API, cloud bridge, push, Firestore rules | [`backend/README.md`](backend/README.md) |
| `experiments/` | the newideas.md ideas tested: closed loop, energy, psychrometrics, twin, failover, clips | [`experiments/REPORT.md`](experiments/REPORT.md) |
| `config/` | farm, age curve, agent, safety, alarms (one source for edge and firmware) | |
| `shared/schemas/` | JSON contracts between vision, edge, ESP32 and app | [`docs/vision-contract.md`](docs/vision-contract.md) |
| `docs/` | architecture, wiring, bench tests, camera, economics, user manual, demo runbook | [`docs/architecture.md`](docs/architecture.md) |
| `tools/` | Pi deploy, demo stack, internet-cut demo | [`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md) |
| `poster/`, `livrable 2/`, `pitch/` | Phase 1 poster, Phase 2 report and deck, final pitch deck and video | |

## Run it

Full instructions (install, test, run, deploy, demo): [`docs/HANDOVER.md`](docs/HANDOVER.md).
Fastest look, no hardware:

```powershell
cd edge; .venv\Scripts\python -m spg.sim.run scenarios\fan_failure.yaml
```

```powershell
cd app; flutter run -d chrome --dart-define=SPG_DEMO=true
```

On the Pi, the whole demo stack (Git Bash on the PC):

```bash
bash tools/deploy_to_pi.sh
```

**For the jury demo:** [`docs/DEMO_RUNBOOK.md`](docs/DEMO_RUNBOOK.md).
**For the farmer:** [`docs/USER_MANUAL.md`](docs/USER_MANUAL.md) (English and Arabic).

## Scope and limits

* The system manages climate through ventilation. Heating stays on the farm's own thermostat;
  evaporative cooling, ammonia and CO2 sensing are out of scope for the pilot.
* Single-bird alerts say "acting strangely, please check". They never name a disease.
* The house model is not yet calibrated on the Zaghouan farm, and no farm data has been logged yet.
  Every SIM number will be rerun once the pilot logs exist.
* The live demo runs on 3D-printed chicks with a colour detector and a pose classifier trained on those
  prints. It shows the full alert and safety chain, not the accuracy of the vision on real birds.
* The behaviour model is weak for panting (AP 0.10) and on camera setups it has not seen; the dedicated
  panting model stays in charge of heat stress.
