# newideas.md, built and tested: code, experiments, results

**Chick-Eye / Smart Poultry Guardian, TSYP14 IAS Challenge. 2026-11-28.**
Companion files: [SCORECARD.md](SCORECARD.md) (every claim against its measurement, verdicts computed),
[README.md](README.md) (how to rerun everything), `results/` (JSON, figures, logs).

`newideas.md` proposed five innovations and a set of numbers to quote to the jury. This folder turns
each idea into running code, then tests it with an experiment designed so that the idea can fail. The
jury's Phase 2 and 3 criteria reward exactly this: methodology, validation, and a quantified technical,
economic and environmental impact. A number we cannot defend in Q&A costs more than it earns, so this
report also says which `newideas.md` numbers the data does **not** support.

## 1. Results in one table

| # | newideas.md idea | What we measured | Data | Verdict |
|---|---|---|---|---|
| E1 | Closed-loop verification: never assume an actuation worked | A fan that spins but moves no air (broken belt, jammed shutter) is invisible to the tachometer (0 %). A physics "house twin" residual detects 83-92 % of severe cases with **0 false alarms in 16 test days**, but after a median 81-127 min, not 8-10 min | SIM | detector works; 8-10 min claim **not supported** |
| E2 | PWM ventilation saves 12-18 % vs bang-bang | **-36 % fan energy** (n = 2.5; -39 % at n = 3) at equal comfort, 8 700 kWh, **3 000-4 100 TND and 4.1 t CO2 per 10 000-bird house per year**, payback 0.8-2 years; 25 000 fan motor starts a year avoided | SIM + stated assumptions | **exceeds** the claim |
| E2 | Thermal Discomfort Hours -45 % | +1.4 % over a year (equal comfort); -6 % on humid warm days only | SIM | **not supported** |
| E3 | Temperature alone is deceptive (CV-adjusted THI) | A thermostat under-ventilates on **22.6 %** of the (T, RH) envelope; at target + 2.5 °C the birds feel +2.5 °C at 40 % RH but **+8 °C at 85 % RH** | analysis | supported |
| E4 | Behavioural digital twin A_i(t) finds the odd bird | On **real** tracks of 130 healthy broilers, the naive "immobile 30 s" rule flags **64 %** of them. The new relative-mode twin cuts false alerts **28x** (94 → 3.4 per 100 bird-h) and finds 63 % of abnormal birds (isolated 90 %, posture 100 %, **lethargy 0 %** at this operating point) | REAL + semi-synthetic | partial |
| E5 | ESP32 safety layer survives a Pi crash | 20 crash runs: ESP32 thermostat in charge after 101-129 s, **fan never below minimum ventilation (20/20)**, farmer told in 91-124 s (SMS when the edge is down), back to AUTO in 40 s | SIM of the firmware's reference code | supported |
| E6 | 5-second evidence clip instead of streaming | On real farm video: **2 MB RAM**, 1 ms/frame, 89 ms export at 640 px (JPEG in RAM); 0.9 MB per alert, **3 000x less data** than streaming for 5 alerts/day | REAL video | supported |
| E7 | House twin predicts time to danger before a failure (added 2026-12-10) | A twin that knows the pen to within **±30 %** catches **85-89 %** of the fan / heater / power failures that would harm the birds, timing them with a **median error of 2-2.5 min** on ~11-13 min countdowns; heat vs cold right in 100 %. With the exact house: 89-95 %, 0.5-1.5 min ([results](results/e7_time_to_danger/README.md)) | SIM vs SIM, wrong house | supported in SIM |
| - | Climate Recovery Time < 8 min | Not measurable honestly before real birds: the simulator's behaviour curves are invented | - | NOT MEASURED |
| - | Patent defence vs US 11,744,223 B2 | Checked on Google Patents (2026-11-28): Zhejiang University, *Self-adaptive precise ventilation system for livestock and poultry house*, granted 2023-09-05. A camera detects whether animals are present and standing or lying in each pen area and sets air-outlet valves; SPG differs by fusing T and RH into felt temperature, verifying the result, and the ESP32 safety layer | [patents.google.com](https://patents.google.com/patent/US11744223B2/en) | verified |

**Labels.** SIM = the project's real control code (`edge/spg`: ESP32 safety controller reference, edge agent,
event manager) running against `edge/spg/sim`, a lumped thermal model **not calibrated on the Zaghouan farm**.
REAL = public farm data (MVBroTrack, Ghent University). Semi-synthetic = a synthetic flock whose motion
statistics are fitted to the real data. Every chart in `results/` carries its label.

## 2. What was built

| newideas.md item | Code | Status |
|---|---|---|
| 1. Closed-loop verification | `cv-feasibility/scripts/closed_loop_verification.py` (existing) + **house-twin residual detector** (`experiments/e1_closed_loop_faults.py`: mis-calibrated physics model, 15 min moving horizon, CUSUM) | E1 |
| 2. 5-s evidence clip | `cv-feasibility/scripts/incident_ring_buffer.py`: **fixed** a crash-prone `math` import, **added** JPEG-in-RAM mode (8x less RAM) and `memory_bytes()` | E6, unit test |
| 3. Pi + ESP32 dual tier | existing firmware + `edge/spg/controller/safety.py`; new fault-injection campaign | E5 |
| 4. CV-adjusted THI / ESI | `cv-feasibility/scripts/behavioral_psychrometrics.py` (existing), `edge/spg/climate.py` | E3 |
| 5. Proxy scorecard | `cv-feasibility/scripts/proxy_scorecard.py`: **removed** the hard-coded "✅ PASSED" and the invented 1.8x baseline, **fixed** ISO timestamps read as 0 s (every latency was 0) and a falsy-zero onset bug, energy now compared at equal airflow; `experiments/build_scorecard.py` computes the project scorecard | SCORECARD.md, unit tests |
| §3 Digital twin A_i(t) | `cv-feasibility/scripts/behavioral_digital_twin.py`: **new `mode="relative"`** (flock-relative locomotion from 60 s displacements, k-NN isolation, sustained-60 s alerts, single-symptom trigger), **`gap_tolerance_s`** (one missed detection no longer erases the bird's history). Default (`legacy`) behaviour unchanged | E4, unit tests |
| Energy / economics / CO2 | `experiments/e2_energy_economics.py`, bang-bang farm controller hook in `experiments/common.py` | E2 |

No file of `edge/`, `firmware/` or `app/` was changed: variants (degraded fan, farm bang-bang
thermostat, sampled camera) are made by wrapping simulator objects at run time (`experiments/common.py`).

Tests: `cv-feasibility/tests/test_newideas_upgrades.py` (9 tests), all 26 vision tests and the edge
closed-loop test pass.

## 3. Method rules applied everywhere

1. **Same conditions for every variant**: same seed, weather, house and faults; only the controller or
   detector changes.
2. **Development vs test split**: thresholds are tuned on development seeds and reported on unseen test
   seeds (E1: CUSUM calibrated on 12 fault-free days, scored on 12 others + 4 hot days + 36 faulty days;
   E4: operating point chosen on seeds 101-102, reported on 111-115).
3. **Assumptions in one place** (`experiments/common.py` `ASSUMPTIONS`), with their source, and a
   sensitivity range where they drive the conclusion (fan affinity exponent 2.5 and 3.0; two tariffs).
4. **Comfort next to energy**: an energy saving only counts if discomfort does not rise.

## 4. Experiments

### E1. Closed-loop verification under tachometer-blind faults (SIMULATION)

**Question.** The ESP32 already detects a stopped fan with its tachometer in 20 s. What about a fan whose
motor spins but which moves little or no air: a snapped belt on a belt-driven fan (tach on the motor),
a jammed shutter, a clogged guard?

**Method.** Commercial-house section (1000 birds, ventilation-dominated; the 5-bird pilot pen follows the
outside air and its fan has almost no cooling authority, so the fault is invisible there). The fault
(airflow x0.05, x0.25, x0.5) starts at a random time between 10:00 and 14:00 on a random spring/autumn
day and lasts 3 h. Four detectors: D1 tachometer, D2 the edge's climate alarms, D3 the behaviour
closed-loop verifier (armed at each fan stage-up, expects the flock heat-behaviour score to fall within
10 min), D4 a house twin: a second copy of the thermal model with every parameter off by up to ±15 %,
driven by the measured fan command and outdoor temperature over 15-min horizons; a one-sided CUSUM on
"measured - predicted" raises "ventilation not delivering".

| Fault | D1 tach | D2 climate alarm | D3 behaviour CL | D4 house twin |
|---|---|---|---|---|
| belt snap (x0.05) | 0 % | 83 %, 61 min | 25 %, 30 min | **83 %, 81 min** |
| severe (x0.25) | 0 % | 50 %, 89 min | 50 %, 48 min | **92 %, 127 min** |
| partial (x0.5) | 0 % | 67 %, 61 min | 17 %, 72 min | 0 % |
| **False alarms**, 12 mild days | 0 | 10 | 9 | **0** |
| **False alarms**, 4 hot days (fans saturated) | 0 | 8 | 1 | **0** |

(detected within 3 h, median time to detect). Manual rounds every 2-6 h detect after 2 h on average.

![E1](results/e1_closed_loop/e1_detection.png)

**Reading.** D2 and D3 react to *heat*, whatever its cause: they fire on most fault-free warm afternoons,
so they cannot say "equipment fault". D4 is the only detector that separates "the fan is not delivering"
from "it is just hot" (0 false alarms in 16 test days, including heat-wave days where the fans are
already at 100 %). Its cost is speed: a house has hours of thermal inertia, so the evidence builds
slowly; at minimum ventilation a broken belt changes almost nothing for an hour. **The 8-10 minute
figure in newideas.md is not supported** for a ventilation fault; what is supported is "detected without
false alarms, usually before the next farmer round". Faster detection needs either an active test
(step the fan and watch the response) or an airflow/differential-pressure sensor (a few dinars).

### E2. Energy, cost and CO2 vs the farm's bang-bang thermostat (SIMULATION)

**Method.** Same commercial section, five day types (cool, mild, warm, humid warm, hot) with an assumed
share of the 252 production days, two seeds each, 24 h. Four controllers: `farm` (single-speed fans,
ON at target + 1 °C, OFF at target, minimum ventilation by a 10-min cycle timer), `staged` (SPG's own
ESP32 fallback, 5 PWM stages), `spg` (edge agent L1, felt temperature from T and RH), `spg+L3`
(behaviour layer applied). Power = P_rated x speed^n.

| Day type (per 1000 birds) | farm kWh | spg kWh | farm TDH | spg TDH | farm in band | spg in band |
|---|---:|---:|---:|---:|---:|---:|
| cool | 3.96 | 0.38 | 1.2 | 3.2 | 97.7 % | 94.8 % |
| mild | 6.41 | 0.96 | 0.3 | 0.5 | 99.0 % | 98.4 % |
| warm | 12.09 | 9.03 | 21.8 | 21.8 | 62.3 % | 62.4 % |
| humid warm (80 % RH) | 12.08 | **16.68** | 54.3 | **50.9** | 23.7 % | **29.9 %** |
| hot | 19.57 | 17.00 | 124.5 | 124.6 | 24.4 % | 24.3 % |

Per 10 000-bird house and year: farm 23 880 kWh, spg 15 179 kWh (**-36.4 %**, -39.2 % at n = 3),
discomfort +1.4 % (equal). **8 700 kWh, 2 970-4 110 TND, 4.1 t CO2 saved per year**, payback 0.8-2.0
years on a 2 500-6 000 TND retrofit. The farm controller also starts its motors ~25 000 times a year.

![E2](results/e2_energy/e2_energy_comfort.png)

**Reading.** Most of the saving comes from minimum ventilation: moving 20 % of the air with a fan at
20 % speed costs ~2 % of its power, against 20 % with an on/off timer. SPG spends *more* energy on humid
warm days, on purpose: it ventilates for the felt temperature, and gets 6 points more time in band.
The ESP32 fallback (`staged`) saves even more (-56 %) but is 2.8 % less comfortable: L1 buys comfort
in humid heat with part of the saving. **The TDH -45 % figure is not supported**: on the same weather,
SPG matches the farm's comfort, it does not halve its discomfort (hot days are beyond what fans alone
can do; cooling pads are out of scope). On cool days the farm controller looks more comfortable because
its timer is capped by the cold lockout, i.e. it under-ventilates; air quality (NH3, CO2) is not modelled.

### E3. The (T, RH) decision map (analysis)

![E3](results/e3_psychrometrics/e3_psychrometric_map.png)

At day 35 (target 20 °C), over 16-32 °C × 25-95 % RH, a temperature-only thermostat picks a *lower*
fan stage than the felt temperature asks for on **22.6 %** of the map, all of it humid (> 60 % RH),
close to the target, where heat stress starts unseen. The same air at target + 2.5 °C feels +2.5 °C
at 40 % RH and +8 °C at 85 % RH. On the THI map, 30 °C goes from THI 77 (alert) at 40 % to THI 84
(near emergency) at 85 %; above 75 % RH evaporative cooling must stay off (Aviagen 2016). The ESI adds
the camera: at the same 30 °C / 40 % air, a flock fully panting and at the walls moves from COMFORT
(0.24) to DANGER (0.59).

### E4. Behavioural digital twin (REAL + semi-synthetic)

**Part A, real data.** MVBroTrack sample 1: ground-truth floor positions of 130 healthy broilers, 30 s.
Birds move in only **7.9 %** of 1-s steps; **64 %** never leave a 5-cm disc for 30 s, 82 % for 5 s.
The "immobile 30 s" rule therefore flags most of a healthy flock (the 6-of-8 problem we first saw
on our own recording). Any single-bird rule must be *relative* to the flock.

**Part B, semi-synthetic.** 50 birds, 120 min at 1 frame/s (the Pi 4 rate), real density (nearest
neighbour 18.5 cm vs 21.7 cm real), motion fitted to Part A, a 15-min collective rest, 2 px detector
jitter, 5 % missed detections, tracker id switches. Six birds become abnormal at a random time (2
lethargic, 2 isolated, 2 lying-stretched posture). Five test seeds.

| Detector | Abnormal birds found | Alert precision | False alerts / 100 bird-h |
|---|---:|---:|---:|
| N1 still > 30 s | 100 % (flags everyone) | 6 % | 94 |
| N2 still > 10 min | 27 % | 5 % | 31 |
| T0 twin, legacy mode | 33 % (posture only) | 100 % | 0 |
| **T1 twin, relative mode** | **63 %** (isolated 90 %, posture 100 %, lethargic 0 %) | 65 % | **3.4** |

![E4](results/e4_digital_twin/e4_digital_twin.png)

**Reading.** T1 keeps the alarm budget low (28x fewer false alerts than N1) and finds isolated and
posture anomalies; with id switches as frequent as on our 4-camera fusion (≈ 4 per bird per minute) it
still finds 57 %, thanks to the gap tolerance. Two honest gaps: (1) the legacy twin **cannot** alert on
inactivity at all (with its weights, M alone tops at 0.45 < 0.70), which `newideas.md` did not notice;
(2) lethargy is the hardest symptom in a species that rests 90 % of the time: T1 finds it only at a
looser threshold (0.75: 87 % of all abnormal birds, but 13 false alerts / 100 bird-h; see the operating
curve). The next step is a longer baseline per bird (hours, which needs stable identities) and the
feeder/drinker visit term F_i, which needs the pen layout.

### E5. Pi crash, ESP32 takes over (SIMULATION of the firmware reference)

20 runs on the pilot pen: the agent (10) or the whole edge box (10) dies at a random time for 1-3 h.

| | Result |
|---|---|
| Crash → ESP32 thermostat in charge | median 113 s, max 129 s (command TTL 120 s) |
| Fan below minimum ventilation | never (20/20 runs) |
| Farmer told | agent crash: median 109 s (app); edge box down: median 91 s (**SMS from the ESP32**) |
| Back to AUTO after recovery | median 40 s |
| Felt T in band during the outage | 65 % vs 76 % on the same days without crash |

![E5](results/e5_watchdog/e5_failover.png)

**Reading.** The safety claim holds: the birds keep their ventilation, the farmer is told within two
minutes, and the system recovers by itself. Comfort drops during the outage because the fallback is a
temperature-only thermostat (E3 explains why), which is the price of keeping the safety layer simple.

### E6. Evidence clip on real farm video (REAL VIDEO, laptop CPU)

| Resolution | Storage | RAM (5 s at 5 fps) | Push / frame | Export clip + snapshot | Clip |
|---|---|---:|---:|---:|---:|
| 1920x1080 | raw | 156 MB | 0.5 ms | 0.49 s | 6.6 MB |
| 1920x1080 | JPEG q80 | 19 MB | 8.5 ms | 0.78 s | 7.0 MB |
| 640x360 | raw | 17 MB | 0.01 ms | 0.05 s | 0.65 MB |
| **640x360** | **JPEG q80** | **2 MB** | **1.0 ms** | **0.09 s** | **0.80 MB** |

0.9 MB per alert (clip + snapshot); streaming the same picture all day would be 13.8 GB, i.e. 3 000x
more than 5 alerts a day. Example: `results/e6_evidence_clip/example_incident_clip.mp4` (a real, healthy
bird boxed to show the format, not a diagnosis). Pi 4 timings are expected 4-6x slower; still far
below one frame period.

## 5. What to say, and not say, to the jury

| Say | Do not say |
|---|---|
| "PWM ventilation cut fan energy by about a third in simulation, at equal comfort: ~3 000-4 000 TND and ~4 t CO2 per 10 000-bird house per year" | "12-18 %" (our own data says more, with assumptions stated) |
| "Our house twin finds a broken fan belt the tachometer cannot see, with no false alarms over 16 test days, typically within 1.5-2 h, before the next farmer round" | "detected within 8-10 minutes" |
| "Comfort matches the farm's thermostat; in humid heat, SPG ventilates more and stays in band longer" | "thermal discomfort -45 %" |
| "On real tracks, 64 % of healthy broilers stand still for 30 s, so our twin compares each bird with its flock: 28x fewer false alerts" | "we detect sick birds" / any disease name |
| "If the Pi dies, the ESP32 takes over in 2 min and texts the farmer" | "SIL-1 certified" (no certification was done) |
| CRT and mortality: "measured at the pilot" | any CRT or mortality number today |

US 11,744,223 B2 is real and correctly described on the poster (checked on [Google Patents](https://patents.google.com/patent/US11744223B2/en), 2026-11-28). Show its link if asked; an earlier note in this report that it could not be found was wrong.

## 6. Impact assessment (Phase 3 inputs)

* **Technical**: tach-blind ventilation faults detected without false alarms (E1); 2-min safe failover
  with SMS (E5); 28x fewer single-bird false alerts (E4); evidence clips at 2 MB RAM and 0.9 MB per alert
  (E6).
* **Economic** (per 10 000-bird house, 6 flocks/yr): 8 700 kWh, 2 970-4 110 TND a year, payback
  0.8-2.0 years; 25 000 fewer motor starts (contactor and motor wear, not costed).
* **Environmental**: 4.1 t CO2 a year per house at 0.467 kg CO2/kWh (Tunisian grid 2024). Scaled to
  the stated assumptions only; the farm's own bill and fan nameplates replace them at the pilot.

## 7. Limits and next steps

1. The house model is not calibrated: Gate 1/2 should fit `HouseParams` on logged pilot data, then rerun
   E1/E2 unchanged (the scripts take the parameters from the scenario).
2. Bird behaviour in the simulator is invented; E1 D3 and CRT need the pilot. E4's anomalies are
   assumptions about what "acting strangely" looks like from above.
3. Faster ventilation-fault detection: add a differential-pressure or airflow sensor, or an active
   fan-step test, and repeat E1.
4. Rerun E6 on the Pi 4 (`--video`) for deployment timings.

## Sources for assumptions

* Tunisian grid intensity 467 gCO2eq/kWh (2024): [lowcarbonpower.org/region/Tunisia](https://lowcarbonpower.org/region/Tunisia); IEA screening value 0.468 in [EPIC Deploy Tunisia report](https://epic-deploy.energy-base.org/wp-content/uploads/2026/07/Tunisia-Final-report-2.pdf).
* Electricity price: STEG low-voltage tier ~0.341 TND/kWh ([webdo.tn](https://www.webdo.tn/fr/actualite/national/la-steg-augmente-ses-tarifs/132560/), undated); average cost ~0.472 TND/kWh ([AllAfrica, July 2025](https://fr.allafrica.com/stories/202507020137.html)).
* Real tracks and video: MVBroTrack sample 1 (`cv-feasibility/heldout/mvbrotrack`).
* Aviagen, *Broiler Management in Hot Weather* (2016): no evaporative cooling above 75 % RH.
