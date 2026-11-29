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

## Status (28 November 2026)

| Part | State |
|---|---|
| Vision (YOLO11n + ByteTrack, multi-camera fusion) | trained and tested on public farm data; measured on a Raspberry Pi 4 |
| Edge agent, safety controller, simulator | built, 371 automated tests |
| ESP32 firmware | builds; its C++ matches the Python reference tick by tick (51 native tests); **not yet run on the board** |
| Farmer app (Flutter, EN/AR) and cloud bridge | built, 176 + 86 tests; demo mode |
| Pilot pen (5 chicks, 80 mm PWM fan, battery) | parts listed in `materiels/`; **bench test Gate 1 not yet run** |
| Camera on real chicks, closed loop end to end | **not yet run** |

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
| `docs/` | architecture, wiring, bench tests, camera, economics, user manual | [`docs/architecture.md`](docs/architecture.md) |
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

**For the farmer:** [`docs/USER_MANUAL.md`](docs/USER_MANUAL.md) (English and Arabic).

## Scope and limits

* The system manages climate through ventilation. Heating stays on the farm's own thermostat;
  evaporative cooling, ammonia and CO2 sensing are out of scope for the pilot.
* Single-bird alerts say "acting strangely, please check". They never name a disease.
* The house model is not yet calibrated on the Zaghouan farm, and no farm data has been logged yet.
  Every SIM number will be rerun once the pilot logs exist.
