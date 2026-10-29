# Smart Poultry Guardian: project overview for the IEEE TSYP14 IAS Challenge

*v3, 29 Oct 2026. Rewritten to match [problem.md](problem.md): **the core is chicken behaviour → automatic temperature and humidity control. Power cuts are context.** This version also adds the farmer's mobile app (§5). Phase 1 deadline: **30 Oct 2026** (tomorrow).*

*Companions:*
- *[problem.md](problem.md): the problem in simple words and how it scores.*
- *[anomaly-detection-plan.md](anomaly-detection-plan.md): the industrial framing, vision feasibility and datasets.*
- *[cv-feasibility/](cv-feasibility/README.md): our detection and video tests.*

*Inputs:*
- *`IAS CHALLENGE — TSYP14.pdf`: the specification book.*
- *`Smart-Poultry-Guardian.pdf`: Rana Touati's proposal.*
- *`alaproposal.pdf`: Ala Jouili's proposal.*
- *Public sources, listed in §13.*

---

## 1. The project in one minute

**Our problem**
- In a poultry house, the climate (temperature + humidity) is controlled by a thermostat that never looks at the chickens.
- The chickens show discomfort first (panting, huddling, moving to the walls), but nobody sees it between the farmer's rounds or at night.
- So heat or cold stress is caught late and fixed by guessing, which costs growth and lives.

**Our solution**
- A camera detects abnormal chicken behaviour.
- Temperature + humidity sensors tell us why: too hot, too humid, too cold, draught, or not a climate problem.
- The system automatically adjusts fans, cooling or heating. The camera then checks that the chickens recovered.
- **A mobile app tells the farmer whenever the chickens behave abnormally, and keeps them updated on the farm's temperature, humidity and equipment** (§5).

```
  SEE              DIAGNOSE             ACT                     VERIFY               INFORM
  camera     →     T & RH give    →     bounded step on   →     camera checks   →    app: what was seen,
  (zone index      the cause            fans, pads, heater      the birds             why, what was done,
  off baseline)                         (L1 controller)         recovered             did it work
                                                                (else: alarm)
```

**Where power cuts fit**
- **Motivation and context:** summer 2026 combined heat, humidity and power cuts, and ≈13 % of national output was lost.
- **One cause of climate failure among others:** the system sees fans that don't respond and raises a critical alarm on the phone and by SMS.
- **Not the main subject:** power backup products already exist, and a power cut by itself doesn't involve the chickens.

**Why this fits IAS**
- **Closed-loop control:** the system automatically controls an industrial process, not just monitors it.
- **A full control chain:** sensors (camera + T/RH) → controller → actuators (fans, pads, heaters), with safety limits.
- **Core IAS topics:** alarm management (ISA-18.2), motor loads, energy use and supervision. The app is the supervision layer.

**In one sentence:** *we turn chicken behaviour into an automatic, safe correction of temperature and humidity, and keep the farmer informed on their phone.*

---

## 2. What the specification rewards

**Theme:** *Engineering Industry for a Dynamic Future.* Industrial systems facing changing demand, **unexpected disruptions**, **resource constraints** and operational challenges. Emphasis: Resilience · Efficiency · Sustainability · **Digitalisation**.

**Mandatory methodology:** Industrial Problem → AS-IS Process Mapping → Research & State of the Art → Solution Exploration → Comparative Analysis → Development → Validation → Impact Assessment.

| Phase | Deliverable | Points | What is graded |
|---|---|:---:|---|
| 1 · Selection (due **30 Oct**) | Technical poster (official template) | **25** | Problem & AS-IS **12** (clarity, industrial relevance, mapping accuracy, flows / resources / constraints / bottlenecks). Research & exploration **13** (literature, **standards**, **patents**, industrial practice, **2–3 alternatives**, **comparative methodology**). |
| 2 · Development | 5–7 page report + PoC + technical presentation | **45** | Report rigour 15 · PoC 15 · presentation 15. Must show AS-IS → TO-BE. |
| 3 · Final (due **12 Dec**) | MVP + pitch (English, 5 + 5 min) | **30** | MVP + **quantified** technical, economic and environmental impact 20 · pitch 10. Physical prototype, architecture, **user manual**, GitHub. |

**What this means for us:**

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

## 3. How we got here: two proposals, one project

| | **Rana's proposal** (Smart Poultry Guardian) | **Ala's proposal** (poultry health monitoring) |
|---|---|---|
| Idea | Battery bridge + generator auto-start during power cuts, with app and SMS alerts | Camera detects early signs of health problems and alerts the farmer, who confirms or rejects |
| **Kept** | The summer 2026 crisis figures (motivation) · app + SMS alerts | The camera pipeline, **re-aimed at thermal comfort** · the **Zaghouan farm partner** · evaluation rigour · control-safety rules · the farm questionnaire |
| **Dropped** | Power backup as the core: auto-start panels, transfer switches and UPS units already exist, and a cut by itself doesn't involve the birds · "AI predicts power cuts" · 13 features | Disease detection as the goal: it can't be validated by 12 Dec, and notifiable diseases are for a vet to diagnose |

**Why v3 reverses the v2 recommendation.** v2 put Rana's power continuity at the core and treated the camera as an add-on. Poster v2 showed what went wrong: the story drifted toward a crowded product category and away from what is new, which is **putting the birds in the control loop**. v3 puts behaviour → T/RH control at the core. The crisis stays as motivation, and power cuts are handled only as an alarm.

**The crisis in numbers (context only):**
- ≈2,100 t lost, about 13 % of output, by 22 July 2026.
- Expected September output ≈11 kt vs 16 kt planned.
- RH up to 100 % inside houses.
- Power cuts of 2–4 h.
- Up to 100 % mortality in some units in Nabeul and Zaghouan.

**What Ala's brief gives us, and judges reward:**
- **A real farm partner** in Zaghouan, one of the hardest-hit regions. The farmer offered a visit, an experiment and videos.
- **Rigour:**
  - observation is kept separate from diagnosis;
  - resting is not treated as an anomaly;
  - evaluation is per event, with **no leakage between train and test days or flocks**;
  - planned, done and validated features are reported separately.
- **Safe control principles** (§4.3).

---

## 4. The system

### 4.1 Control levels (ISA-95 / IEC 62264)

| Level | Role | Proposed hardware |
|---|---|---|
| **L0** sensors and actuators | Overhead camera per zone · T/RH probe per zone · current sensor on each fan · fans, pad pump, heater | IP camera (RTSP) · SHT3x-type probes · CT clamps · existing house equipment |
| **L1** deterministic controller | Age-based T/RH band, staged outputs, interlocks, **minimum ventilation always**, manual mode, safe fallback · GSM module for critical SMS | ESP32 or small PLC + relays |
| **L2** edge AI supervisor | Detection, zone indices vs age-and-hour baseline, cause diagnosis, requests for bounded actions, verification, event log | Mini PC or Raspberry Pi 5 |
| **L3** supervision | **Mobile app**: alerts, live status, history, farmer feedback | Farmer's phone + small backend |

**Golden rule: the AI proposes, L1 disposes.**
- The AI never drives a relay directly. It requests setpoint steps *inside farmer-approved limits*.
- L1 keeps working if L2, the network or the app fails.

### 4.2 Response matrix: what the MVP does

| Seen in a zone (vs baseline) | T & RH say | Probable cause | Automatic action (bounded) | Farmer, via the app | Verification |
|---|---|---|---|---|---|
| Birds pant, spread to the walls, activity drops | T above the age band | Heat | +1 ventilation stage; pads on if RH allows | Info | Distribution and activity back to baseline within N min |
| Same | T near the band, RH high | Humid heat (birds can't lose heat by evaporation) | More air speed; pads **off** | Info | Same |
| Chicks huddle under the heater | T below the band | Cold | Heater +1; ventilation down to minimum, never below | Info | Dispersal rises |
| Birds avoid one area | Local T low or air speed high | Draught | None (inlet trim later) | Warning "inspect zone" + clip | Area re-occupied |
| Any stress pattern | Fans commanded but drawing no current | Fan failure or power cut | Standby fan if there is one | **Critical**: push + SMS | Fan current and behaviour recover |
| Stress persists after the action | — | Action not enough | Hold at the limit; no further steps | **Critical** | — |
| Immobile group, empty patch, crowding at a drinker | T & RH normal | Not climate | None | Warning + clip; confirm or reject | The farmer's answer is logged |

**Tested indices:**
- bird count;
- activity (optical flow);
- immobility per zone.

**Planned indices:**
- cluster index;
- distance to the walls and the heater;
- drinker crowding.

### 4.3 Safety rules (from Ala's brief)

- **Deterministic limits** in L1; the AI only requests steps inside them.
- **Two thresholds plus a minimum time between switches**, so fans don't flap on and off.
- **Minimum ventilation is always maintained.**
- **The fan's actual state is verified** by current sensing, not just the command sent.
- **Manual mode, a command log, and a safe local fallback** on sensor, network or reboot failure.
- **An image-quality gate:** when the lights change or the camera fails, actions are held and the event is logged.
- **Shadow mode first.** On the farm, the system only proposes while the farmer acts. It gets bounded AUTO on one zone only after that.

### 4.4 What is already proven

Full details in [anomaly-detection-plan.md](anomaly-detection-plan.md) §4 and [cv-feasibility/](cv-feasibility/README.md).

**Proven:**
- **Detection:** YOLO11n fine-tuned on the PIO dataset in 3 minutes reaches **mAP50 0.88** (0.89 on a leakage-free subset).
- **Speed:** **65 ms per frame on CPU**.
- **Real time on real footage:** the pipeline ran faster than real time on CCTV video.
- **Fine-tuning is mandatory:** the off-the-shelf model finds only 0.1 % of the birds.

**Limits found:**
- Counting error is ≈19 %.
- In a dense flock, individual track IDs last ≈6 s.
- So the claims stay **zone-level and baselined**.

---

## 5. The mobile app (new)

The app is the farmer's window into the house from anywhere. It is the L3 supervision layer, and **it is not in the control path**: if the phone, the internet or the app fails, the house keeps running safely on L1, and critical alarms still go out by SMS.

On the poster's maps, the app is how the TO-BE farmer lane works:
- **B3 (behaviour checked by hand, none at night):** the camera watches all the time, and the app pushes an alert at any hour.
- **B4 (cause guessed, fix not verified):** every alert carries the cause, the action and whether it worked.

### 5.1 Job 1: signal abnormal chicken behaviour

Alerts follow industrial alarm management (ISA-18.2 / IEC 62682). Every alert has a priority, a cause and an expected response.

| Priority | When | How it reaches the farmer | Example |
|---|---|---|---|
| **Critical** | Birds not back to baseline after the action · fans not responding (power cut, fan failure) · T or RH outside the safe limits | Push with sound + **SMS from the controller's GSM module** (works without internet) · repeats until acknowledged | "Zone 2: birds still at the walls 10 min after +1 fan stage. Fan 3 draws no current." |
| **Warning** | Abnormal behaviour with no climate cause: immobile group, empty patch, crowding at a drinker | Push with a 10-s clip, the zone, and current T/RH · "Inspect zone 2" | "Zone 1: group immobile for 25 min while the zone is active. T and RH normal." |
| **Info** | Automatic correction done and verified | Silent entry in the event feed + daily summary | "06:12 chicks huddling, T 2 °C under the band → heater +1 → spread again at 06:21." |

**Every alert answers four questions, then asks one:**
1. **What was seen:** the zone, the behaviour, and a snapshot or clip.
2. **Why:** T and RH against the target band for today's bird age.
3. **What the system did.**
4. **Did it work.**
5. **The question:** buttons for **Confirm / Reject / Not sure**. These answers measure false alarms and grow our labelled dataset (Ala's protocol).

**Alarm discipline:**
- One alert per event, not per frame.
- Deadbands and a minimum time between repeats.
- Info alerts make no sound.
- Alerts are suppressed during lighting changes, or when the farmer marks "I'm in the house".

A farmer who gets 30 notifications a night turns the app off. Few alerts, each worth reading, is the goal.

### 5.2 Job 2: keep the farmer updated on the farm

| Screen | What it shows |
|---|---|
| **Home** | One status per zone (OK / watching / acting / alarm) · current T and RH against today's target band · time of the last update |
| **Zone** | Snapshot on demand · T, RH and a heat-stress index · flock activity and distribution against their baseline · 24-h charts |
| **Equipment** | Fan stage, pads, heater: **commanded vs actually running** (current sensing) · camera and sensor health |
| **Events** | Timeline of detections, actions, checks, alarms and the farmer's answers · export for the vet or technician |
| **Flock** | Bird age · daily mortality entry (replaces the paper log, today's only KPI in the AS-IS) · daily summary: time in band, events, corrections |
| **Mode** | Auto / Advise only (shadow) / Manual |

### 5.3 What the farmer can and can't do from the phone

- **Can:**
  - acknowledge alarms;
  - switch mode;
  - approve an action the system proposes in Advise-only mode.
- **Can't:**
  - drive a relay directly;
  - go outside the L1 limits;
  - switch off minimum ventilation.

  Every remote command passes through L1, which checks interlocks first. A phone on a weak rural network is the least reliable link in the chain, so it must never be able to put the flock at risk.

### 5.4 Design constraints for a Tunisian farm

- **Weak coverage:**
  - text and small JPEG snapshots, no video streams;
  - SMS fallback for Critical alarms;
  - "last update hh:mm" always shown, so old data is never mistaken for live.
- **Language:** the app is in French and Arabic, with colours and icons readable at a glance. The poster and pitch stay in English.
- **Privacy:**
  - video stays on the edge box; only alert clips and snapshots leave the farm;
  - filming needs the farmer's consent (checklist, §11).
- **Several users (optional):** the farmer, a worker, and the vet (read-only events).

### 5.5 How we build it (recommendation)

- **Phase 2 PoC:** alerts through a **Telegram bot + SMS**. It works in a day, needs no app store, and is enough to measure alert latency.
- **Phase 3 MVP:** a **Flutter app** (Android first) with the screens in §5.2.
  - Data path: the edge box publishes status and events over **MQTT** to a small backend, which sends push notifications (Firebase Cloud Messaging).
  - The farmer uses the app during the shadow-mode trial.

**Scope warning:** the app is a *Should*, while the loop in §4 is the *Must*. The app must not eat the time the loop needs.

### 5.6 What the app adds to the score

- **Digitalisation**, one of the four theme emphases.
- **The user manual and the visible MVP** for Phase 3.
- **Impact KPIs logged automatically:**
  - alert latency (behaviour onset → phone);
  - time to acknowledge;
  - false alarms per monitored hour;
  - share of alerts the farmer confirms;
  - time in the target band.

---

## 6. Scope (MoSCoW)

| Priority | Features |
|---|---|
| **Must** (PoC, Phase 2) | Camera detection + zone indices (activity, distribution) with age-and-hour baselines · T/RH per zone · cause rules (heat / humid / cold / not climate) · L1 controller with bounded steps on fans, pads, heater (bench) · camera verification · fan-state feedback · alerts to the phone (Telegram bot) + critical SMS · event log · safe fallback |
| **Should** (MVP, Phase 3) | **Mobile app** (alerts with clip and cause, live T/RH and equipment status, confirm/reject, daily summary, mortality entry) · farm shadow mode, then bounded AUTO on one zone · cluster index, distance to walls and heater, drinker crowding · energy metering |
| **Could** | Close camera for panting · NH₃/CO₂ · water meter · pre-cooling from the STEG schedule + weather forecast |
| **Won't** (this challenge) | Disease diagnosis · power backup / battery bridge (alarm only) · any automatic medication or culling |

---

## 7. Phase 1: where we stand

**The poster is done** on the official TSYP14 template and is **anonymous**: no team or member names, and metadata scrubbed. Files are listed in §12.

**Our score estimate: ≈ 20–22 / 25** (ours, not official; details in [problem.md](problem.md) §2).

**Strengths:**
- ✅ One clear problem.
- ✅ Industrial relevance.
- ✅ Standards (EU 2007/43/EC, ISA-18.2 / IEC 62682).
- ✅ Three distinct approaches.
- ✅ Weighted matrix with sensitivity: C 4.15 vs A 3.35 and B 3.05. C stays first when any single weight is scaled from 0× to 3×.

**Weak spots:**
- ⚠️ **AS-IS accuracy.** The map rests on assumptions (one temperature probe, pads on a timer) until the farmer confirms it.
- ⚠️ **Patents.** US 11,744,223 B2 is close to our idea. That patent uses a camera to see presence and standing/lying per pen, then steers air outlets. Our difference:
  - zone T/RH diagnoses the cause;
  - we act on fans, pads and heater within L1 limits;
  - the camera verifies the result;
  - it is a low-cost retrofit for a floor broiler house.

**The app on the poster.** The poster doesn't name the app yet. Its farmer lane already shows "alert + clip to farmer" and "confirm or reject", so it is consistent. One line could be added to section 7 or 8 if there is room.

---

## 8. Phases 2–3: validation and impact

**Season.** November and December have no heat waves, which works for us in two ways:
- **Cold cases are real:** chicks huddling under heaters during winter brooding give us real cold-stress events to test safely.
- **Heat cases are on the bench:** heat and humidity scenarios are run on the bench.

| Where | What | Output |
|---|---|---|
| **Zaghouan farm** | Interview + survey · synced video and zone T/RH · farmer labels each zone cold / comfortable / hot · test split by day | Real AS-IS, local labels, baselines |
| **Bench** | Scale-model house: a heater stands in for the birds' heat, plus fans, a humidifier and T/RH probes. Replayed video drives detection → diagnosis; the controller acts and recovery is logged | AS-IS vs TO-BE curves, response time, time in band |
| **Farm, MVP** | Shadow mode in winter brooding: the system proposes, and the farmer confirms in the app. Then bounded AUTO on one zone | Detection time, false alarms per hour, confirm rate, alert latency |

**Impact formulas:**
- Avoided loss = birds per year × baseline mortality × reduction × live weight × price.
- **Poster estimate:**
  - 10,000 birds × 5 flocks per year;
  - 5 % baseline mortality;
  - 16.5 % reduction, as in Daniel et al. 2024;
  - 2 kg per bird;
  - 5.3 TND/kg.
- **Result:** **≈ 825 kg/yr** of live weight, worth **≈ 4,400 TND/yr**.
- Replace the farm figures with the Zaghouan farmer's real numbers.
- **Environmental:** the live weight no longer lost, with the feed, water and energy it used. Ventilation and heat are driven by actual comfort, and energy is measured if a meter is fitted.

**Team split (4 members max):**
- vision and data, including the farm partnership and data protocol (Ala);
- L1 controller and bench hardware;
- app and backend;
- report, poster and pitch.

---

## 9. Likely judge questions

| Question | Answer |
|---|---|
| "Isn't this Fancom eYeNamic?" | eYeNamic measures activity and distribution and shows them. We close the loop: behaviour + zone T/RH → bounded action on fans, pads, heater → camera checks the birds recovered. And we do it as a low-cost retrofit for small farms. |
| "Isn't this a climate controller?" | Controllers act on air temperature (sometimes RH) from one probe. They never see the birds. We add the birds' response as feedback and as the check. |
| "What if the camera is wrong?" | The AI only requests steps inside L1 limits, and minimum ventilation is always kept. There is an image-quality gate. We run shadow mode before AUTO. False alarms are measured per monitored hour. |
| "Resting birds look immobile." | Correct, and our video test showed it. Rules are zone-level, relative ("immobile while the zone is active") and baselined by age and hour. |
| "What about power cuts?" | When fans are commanded but draw no current, the system raises a critical alarm by push and SMS. Backup power is out of scope, and existing generators stay in place. |
| "Why an app, not just SMS?" | SMS carries critical alarms only, and works without internet. The app carries the clip, the cause, the action and whether it worked, plus live T/RH and equipment status. The farmer's confirm/reject answers measure our accuracy. |
| "What if there is no internet?" | Control runs locally on L1. Critical alarms go out by SMS. The app shows the time of the last update. |
| "Can you detect disease?" | We don't claim to. Abnormal behaviour with no climate cause becomes a warning with a clip for the farmer, and the vet decides. |
| "Real data?" | Public PIO dataset now, plus the Zaghouan partner farm from November. *(Only say "partner farm" with the farmer's consent.)* |

---

## 10. Next steps

| When | Task |
|---|---|
| **29–30 Oct** | Fill in the TSYP code. **Submit the PDF**, not a re-saved .pptx, to keep it anonymous. If Ala reaches the farmer before then, update the AS-IS line. |
| **Early Nov** | Farm visit (checklist §11) · Espacenet search for 1–2 more patents · start the Telegram bot alert prototype |
| **Nov** | Farm video + T/RH data · comfort indices and baselines · L1 bench · replay loop · Phase 2 report + PoC |
| **By 12 Dec** | Flutter app · shadow mode, then bounded AUTO on one zone · impact numbers · user manual · pitch |

---

## 11. Farm checklist (first visit or call)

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

## 12. Poster files

**Submission, on the official template:**
- [poster/Smart-Poultry-Guardian_TSYP14_Poster.pdf](poster/Smart-Poultry-Guardian_TSYP14_Poster.pdf): submit this one.
- [poster/Smart-Poultry-Guardian_TSYP14_Poster.pptx](poster/Smart-Poultry-Guardian_TSYP14_Poster.pptx): editable. Re-saving it in PowerPoint writes your name into the metadata.
- [poster/Smart-Poultry-Guardian_TSYP14_Poster_preview.png](poster/Smart-Poultry-Guardian_TSYP14_Poster_preview.png): preview.

**Earlier A1 portrait version** (same framing, more detail, 21 references): [poster/poster_v3.html](poster/poster_v3.html) → [poster/Smart-Poultry-Guardian_Poster_v3_A1.pdf](poster/Smart-Poultry-Guardian_Poster_v3_A1.pdf).

---

## 13. Sources

**Cited on the template poster:**

1. I. Nouira, *Business News*, 25 Aug 2026: ≈13 % of output lost by 22 July, RH up to 100 %, cuts of 2–4 h.
2. W. Belhaj, *Webdo*, 8 Sep 2026: 16 → 11 kt, up to 100 % mortality in some units, Zaghouan named.
3. Aviagen, *Arbor Acres Service Bulletin: Broiler Management in Hot Weather*, 2016: at 80 % RH day-old chicks need air 9 °C cooler than at 40 %; behaviour is the first stress sign.
4. K. F. Daniel et al., *Animals* 14(23):3430, 2024: better ventilation control, mortality −16.5 %, temperature optimal only 74 % of the time.
5. Council Directive 2007/43/EC, Annexes I–II.
6. L. J. Lara, M. H. Rostagno, *Animals* 3:356–369, 2013.
7. M. Kashiha et al., *Biosyst. Eng.* 116:36–45, 2013.
8. T. Z. Ehsan, S. M. Mohtavipour, Broiler-Net, arXiv:2401.12176, 2024.
9. M. I. A. Agung et al., *IAES IJ-AI* 14(4), 2025: behaviour indices alone can't separate high and low THI.
10. US 11,744,223 B2 (Zhejiang Univ., 2023) · US 10,321,665 B2 (Agrieosip, 2019).
11. Fancom eYeNamic (product documentation).
12. ANSI/ISA-18.2 and IEC 62682 (alarm management).
13. Z. Zhou et al., *Poult. Sci.* 104(8):105371, 2025: panting-graded ventilation, panting −65 %.
14. K. Boniche et al., PIO dataset, *Scientific Data* 13, 2026, plus our test in [cv-feasibility/](cv-feasibility/README.md).
15. *Webdo*, 19 Aug 2026: poultry price ceilings.

**Also used:**
- La Presse, 7 Sep 2026.
- Kapitalis, 31 Aug 2026.
- Tao & Xin 2003 (THVI).
- Massari et al. 2022 (vision indices).
- Campbell et al. 2024.
- Ma et al. 2025 (OM-YOLO).
- ISA-95 / IEC 62264.
- Malone (U. Delaware): heat stress starts within ~10 min without ventilation.

**Caveat:** the 2026 figures are press-reported estimates from professional bodies, not final statistics. The AS-IS map is to be confirmed at the farm.

Links:
[Business News](https://businessnews.com.tn/2026/08/25/chaleur-et-coupures-de-courant-le-cri-de-detresse-des-eleveurs-de-volailles/1415446/) ·
[Webdo crisis](https://www.webdo.tn/fr/actualite/national/canicule-coupures-delectricite-et-mortalite-laviculture-tunisienne-face-a-une-crise-sans-precedent/403690/) ·
[Webdo price ceiling](https://www.webdo.tn/fr/actualite/national/poulet-le-prix-plafond-passe-a-8950-dt-le-kilo/402766/) ·
[La Presse](https://www.lapresse.tn/2026/09/07/elevage-avicole-jusqua-100-de-mortalite-dans-certaines-unites-apres-la-vague-de-chaleur) ·
[Kapitalis](https://kapitalis.com/tunisie/2026/08/31/coupures-electriques-grosses-pertes-chez-les-industriels-de-la-volaille/) ·
[Lara & Rostagno 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC4494392/) ·
[Kashiha 2013 (KU Leuven)](https://lirias.kuleuven.be/retrieve/546170) ·
[Broiler-Net](https://arxiv.org/abs/2401.12176) ·
[Agung et al. 2025](https://ijai.iaescore.com/index.php/IJAI/article/view/26431) ·
[Massari et al. 2022](https://www2.mdpi.com/2076-2615/12/7/846) ·
[OM-YOLO](https://www.mdpi.com/2076-2615/15/18/2732) ·
[PIO paper](https://www.nature.com/articles/s41597-026-07114-5) ·
[PIO data](https://doi.org/10.5281/zenodo.16686320) ·
[Tao & Xin 2003](https://agris.fao.org/search/en/records/65df49616eef00c2cea25a05) ·
[Malone, U. Delaware](https://www.udel.edu/content/dam/udelImages/canr/pdfs/extension/factsheets/Developing-a-Catastrophic-Mortality-Plan-for-Broiler-Farms-B.-Malone.pdf) ·
[US 11,744,223 B2](https://patents.google.com/patent/US11744223B2) ·
[US 10,321,665 B2](https://patents.google.com/patent/US10321665B2)
