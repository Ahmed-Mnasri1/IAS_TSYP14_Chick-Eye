# Poultry project: fit analysis for the IEEE TSYP14 IAS Challenge

*v2, 26 Oct 2026. This version adds Ala Jouili's proposal (`alaproposal.pdf`, 13 Oct 2026). Phase 1 deadline: **30 Oct 2026** (4 days left).*

*Inputs:*
- *`IAS CHALLENGE — TSYP14.pdf`: the specification book.*
- *`Smart-Poultry-Guardian.pdf`: Rana Touati's proposal, called **A** below.*
- *`alaproposal.pdf`: Ala Jouili's proposal, called **B** below.*
- *A check of public sources, listed at the end.*

---

## 1. Verdict in one minute

| Dimension | **A** · Smart Poultry Guardian (Rana) | **B** · Poultry health monitoring (Ala) | **A + B merged** (recommended) |
|---|:---:|:---:|:---:|
| Relevant to the IAS theme | 9 | 5 | **9** |
| Good (quality, novelty) | 7 | 7 | **8** |
| Practical | 7 | 6 | **7.5** |
| Reachable by 12 Dec | 8 if scoped | 6 | **7** with strict scope |
| Winnable | 7 | 4 | **8** |
| **Overall /10** | **7.6** | **5.6** | **≈ 7.9** |
| Phase 1, proposal submitted as-is | ≈ 8.5 / 25 | ≈ 7 / 25 | n/a |
| Phase 1, proper poster | ≈ 20 / 25 (current poster) | ≈ 14 / 25 at best | **≈ 22–23 / 25** (poster updated + farm visit) |

**Recommendation: merge the two, with A as the core and B as the field partner and digital layer.**

**What A brings:**
- An industrial problem that is quantified, recent and IAS-flavoured: power cuts during heat waves killing whole flocks.
- A clear engineering solution: an instant battery bridge, plus automatic start and supervision of the generator.

**What B brings:**
- **The single most valuable asset of either proposal: a real broiler farmer in Zaghouan who offered a visit, an experiment and videos.** Zaghouan is one of the two regions where press reports put mortality at up to 100 % this summer. The spec prefers a case "from a real industrial environment". This farm is exactly that.
- Exemplary scientific honesty and evaluation discipline.
- Safe control principles that A's controller should adopt.

**What should not survive the merge:**
- Disease detection as the headline goal. It can't be validated by 12 Dec (§4.3), and it is weak on IAS relevance.
- Keep Ala's camera pipeline, but aim it at **flock behaviour as a thermal-comfort sensor** (activity, distribution, clustering, panting). Health anomalies move to "Later".

---

## 2. What the specification rewards

**Theme:** *Engineering Industry for a Dynamic Future.* Industrial systems facing changing demand, **unexpected disruptions**, **resource constraints** and operational challenges. Emphasis: Resilience · Efficiency · Sustainability · Digitalisation.

**Mandatory methodology:** Industrial Problem → AS-IS Process Mapping → Research & State of the Art → Solution Exploration → Comparative Analysis → Development → Validation → Impact Assessment.

| Phase | Deliverable | Points | What is graded |
|---|---|:---:|---|
| 1 · Selection (due **30 Oct**) | Technical poster | **25** | Problem & AS-IS **12** (clarity, industrial relevance, mapping accuracy, flows / resources / constraints / bottlenecks). Research & exploration **13** (literature, **standards**, **patents**, industrial practice, **2–3 alternatives**, **comparative methodology**). |
| 2 · Development | 5–7 page report + PoC + technical presentation | **45** | Report rigour 15 · PoC 15 · presentation 15. Must show AS-IS → TO-BE. |
| 3 · Final (due **12 Dec**) | MVP + pitch (English, 5 + 5 min) | **30** | MVP + **quantified** technical, economic and environmental impact 20 · pitch 10. Physical prototype, architecture, user manual, GitHub. |

**Two consequences for our choice:**

1. **Phase 1 awards zero points to the solution itself.** It grades the problem, the AS-IS map and the research. Whatever we pick, the poster must lead with those.
2. **Phase 3 rewards quantified impact (20 pts).** The project must produce measurable numbers by December. A can do this on a test bench. B depends on sick-bird events that may never occur in the window.

---

## 3. Proposal A: Smart Poultry Guardian (Rana)

**Idea:** a box that closes the deadly minutes between a grid cut and restored ventilation. It detects the cut instantly, bridges priority fans on battery or solar, auto-starts and verifies the farm's generator, and sends app and SMS alerts. It adds AI-based heat prediction and many extra sensors.

**Strengths:**
- **The problem is verified and national-scale:**
  - ≈2,100 t lost, about 13 % of output, by 22 July.
  - Expected September output ≈11 kt vs 16 kt planned.
  - Peak demand ≈6,000 MW vs 4,400 MW STEG supply.
  - Cuts of 2–4 h, repeated within a day.
  - Up to 100 % mortality in some units in Nabeul and Zaghouan.
  - Hatching-egg imports planned.
  - Petrol gensets jumped from 3,000 to 7,000 TND and overheated on long runs.
- **The core insight is backed by extension literature.** Heat stress starts within ~10 min without ventilation, and a sealed house can be lost in under 15 min. Power outage is the #1 cause of catastrophic mortality. Even industrial auto-start takes "less than a minute" and fails for mundane reasons.
- **It is IAS-native:** standby power, automatic transfer, motor loads, storage, IEEE Std 446.
- **It is easy to demo:** pull the plug on a scale-model house and watch the curves.

**Weaknesses:**
- No literature, standards or patents.
- The AS-IS map is only a 4-row table.
- The novelty is under-argued: auto-start generator panels (AMF), ATS and UPS units already exist.
- 13 features (scope creep).
- Facebook videos used as sources.

**Errors to correct:**
- **"Chicks first" is contestable.** Heavy end-of-cycle flocks reach danger fastest because each near-market bird releases ≈29 W. Priority should follow heat load and time-to-critical.
- **"AI predicts power cuts" is not credible.** STEG announces its cuts. Use the schedule plus the forecast as a risk score.
- **"Zero gap" needs inverter surge sizing** for motor inrush.
- **Generator types differ.** Recoil-start units cannot be auto-started.
- **Grid back-feed** must be prevented by an interlock.

*(The poster delivered in v1 already applies these fixes; see §10.)*

---

## 4. Proposal B: Poultry health monitoring (Ala)

### 4.1 What it proposes

A prototype that **detects early, observable signs compatible with a health problem**: low activity, prolonged immobility, isolation from the group, changes in eating and drinking, respiratory signs. It **localises** the bird (red box) or the zone, and **alerts** the farmer with a video clip and the climate context. The farmer confirms, rejects or marks each alert as undetermined. A veterinary diagnosis, if any, is stored separately.

- **Core:** camera + temperature/RH + behaviour analysis + alerts + human validation.
- **Complements:** microphone, water/feed flow.
- **Extensions:** supervised ventilation control, then a solar "smart poultry house" with energy monitoring.

It is written as a scoping brief for an AI assistant and for the team.

### 4.2 Strengths (worth keeping in any version)

1. **A real farm partner in Zaghouan.** The farmer described the symptoms he watches for, and offered to host an experiment and supply or record videos. Nothing is organised yet, and his name and address were not shared. Even so, this is the best answer to the spec's "real industrial environment" preference that either proposal has.
2. **Rigorous, honest methodology:**
   - No disease names, accuracy or economic gains claimed without validation.
   - Observation is kept separate from diagnosis.
   - "Tracking lost" is shown instead of a faked identity.
   - Rest and sleep are not treated as anomalies.
   - Rules come first; a learned model is added only if the data justify it.
   - Evaluation is per event, with **no leakage between train and test videos, days or flocks**.
   - Phased "lots" with an honest minimum deliverable.

   Judges who check rigour (15 pts in Phase 2) will like this.
3. **Sound control-safety principles** (§15–16 of B). These transfer directly to A's controller:
   - The AI is only a decision aid; limits stay in deterministic logic.
   - Two thresholds plus a minimum time between switches, so fans don't flap on and off.
   - **Minimum ventilation is always maintained.**
   - **The fan's actual state is verified**, not just the command sent.
   - Manual mode and a command log.
   - Safe local fallback on sensor, network or reboot failure.
4. **A cautious solar extension.** It never assumes full autonomy, sizes for start-up currents, and keeps essential ventilation as the priority. It is fully consistent with A's PV bridge.
5. **A good first-visit questionnaire:** production type, age and size of the flock, building, feeders and drinkers, lighting, ventilation and heating, electricity, connectivity, disease history, vet access, permission to film.

### 4.3 Weaknesses against this specification

| # | Issue | Impact on score |
|---|---|---|
| B1 | **Weak industrial and IAS relevance.** It is framed as farm health monitoring by computer vision, with no disruption, energy or industrial-process angle and almost no power-engineering content. IAS judges may read it as an AI/veterinary project. | Industrial relevance (Phase 1), "technical, economic & environmental performance" (Phase 3) |
| B2 | **The problem is not characterised or quantified.** "A farmer can't watch every chicken" is true but generic. There are no Tunisian figures on disease losses and no AS-IS map. | Clarity & characterisation, AS-IS (6 pts) |
| B3 | **Crowded state of the art.** A commercial camera system already does this: Fancom eYeNamic tracks broiler activity and distribution. KU Leuven showed in 2013 that activity and distribution deviations work as an early-warning system (Kashiha et al.). Sound-based sneeze detection exists (Carpentier et al. 2019), and so does dead-bird detection with YOLO (Liu et al. 2021). | Novelty: hard to defend in Q&A |
| B4 | **It cannot be validated in time.** Confirmed sick-bird events are rare and unpredictable, and Ala rightly refuses to induce them. Between November and 12 December there may be **zero confirmed cases**. The honest fallback, "abnormal behaviour detected, not validated clinically", gives no quantified impact. | MVP + quantified impact (20 pts) |
| B5 | **Individual tracking in dense broiler flocks is hard.** Birds look identical and block each other. Ala acknowledges this, but the red-box-on-one-bird feature may degrade to zone alerts. | Demo strength |
| B6 | **Only one reference** (the Aviagen handbook): no standards, patents or alternatives comparison. | Research block (13 pts) |
| B7 | **Season.** Nov–Dec has no heat stress and fewer cuts, so the climate-context half of B is hard to exercise in the field. *This also limits A's field validation; see §8.* | Validation |
| B8 | **Written in French.** The poster and pitch must be in English. | Minor; translation needed |

### 4.4 Phase 1 score of B as-is

| Criterion | Max | B as-is |
|---|:---:|:---:|
| Clarity & characterisation | 3 | 2 |
| Industrial relevance | 3 | 1.25 |
| AS-IS mapping accuracy | 3 | 0.75 |
| Flows, resources, constraints, bottlenecks | 3 | 0.75 |
| Literature | 2.17 | 0.5 |
| Standards | 2.17 | 0 |
| Patents | 2.17 | 0 |
| Industrial practice | 2.17 | 0.5 |
| 2–3 alternatives | 2.17 | 0.75 (sensor options weighed, not system alternatives) |
| Comparative methodology | 2.17 | 0.5 |
| **Total** | **25** | **≈ 7** |

**Even with a perfect poster, B tops out around 14/25.** Relevance and the industrial framing cap Block A; the crowded state of the art caps the novelty argument.

---

## 5. Head-to-head and the merged project

| Criterion | A | B | Merged |
|---|---|---|---|
| Fit with "unexpected disruptions / resource constraints" | Direct | Indirect | Direct |
| IAS technical depth (power, transfer, motors) | High | Low | High |
| Quantified industrial problem | Yes (press + extension data) | No | Yes |
| Real industrial environment | No partner yet | **Zaghouan farm offered** | **Yes** |
| Room for novelty | Medium (must argue against AMF/UPS) | Low (eYeNamic, KU Leuven) | **Medium-high** (combination below) |
| Quantified results by 12 Dec | Yes, on a bench | Unlikely | Yes |
| Methodological rigour | Medium | **High** | High |
| Scope risk | High (13 features) | Medium | **Must be managed** (MoSCoW below) |

### 5.1 How to merge (concrete)

- **Problem, AS-IS and impact:** A's heat-wave and power-cut crisis, **validated at the Zaghouan partner farm.** Interview the farmer on what happened this summer and survey the house: fans, generator, transfer, who is on site at night.
- **Core engineering (IAS):** A's continuity chain: cut detection → instant bridge on priority fans → generator auto-start + V/f verification → interlocked transfer → alerts → event log.
- **Controller safety:** adopt B §15–16 wholesale:
  - deterministic limits;
  - two thresholds plus minimum switching time;
  - minimum ventilation always;
  - **fan-state feedback from current sensing**;
  - manual mode;
  - safe fallback;
  - the existing system and independent protections stay in place during trials.
- **Digital layer (from B, re-aimed):** one camera on one zone producing a **flock activity and distribution index** as a *behavioural thermal-comfort sensor*, which works in any season. Chicks under brooders spread out when warm and huddle when cold; broilers in heat pant, spread their wings and move away from walls. The index:
  1. adds evidence to climate alerts;
  2. later helps fit A's time-to-critical model;
  3. builds the baseline dataset B needs for future health work.
- **Evaluation:** B's protocol applied to alerts: event-level hits, misses and false alarms per monitored hour; no train/test leakage; planned, done and validated features kept separate.
- **Energy:** B's solar plus energy monitoring is the same component as A's PV-charged bridge.

**Merged novelty claim (for the poster and pitch):**
> *A low-cost retrofit that keeps priority ventilation running through the minutes between a grid cut and the generator taking over, and supervises the small generator a farm already owns. It decides where scarce power goes using each house's time-to-critical, informed by both climate sensors and the birds' own behaviour. Developed and baselined with a partner farm in Zaghouan.*

### 5.2 Merged scope (MoSCoW)

| Priority | Features | Owner suggestion |
|---|---|---|
| **Must** (PoC, Phase 2) | Cut detection · instant bridge · generator start + verification · interlocked transfer · fan-state feedback · SMS alerts · event log · B's safe fallback rules | Power/firmware |
| **Should** (MVP, Phase 3) | Time-to-critical model · load-priority manager · **camera activity/distribution index on one zone** · dashboard (video + T/RH + alerts + confirm/reject) | Modelling + Ala (vision/data) |
| **Could** | PV charging and energy monitoring · STEG-schedule + forecast pre-cooling · water/feed flow · NH₃/CO₂ | |
| **Later** (after the challenge) | Health-anomaly alerts (isolation, immobility, respiratory signs) · microphone · any disease classification, which needs confirmed cases | Ala |

---

## 6. Phase 1 scoring: all options

Equal sub-weights are assumed, because the spec doesn't split points within each block.

| Criterion | Max | A as-is | B as-is | A poster (v1) | **Merged poster + farm visit** |
|---|:---:|:---:|:---:|:---:|:---:|
| Clarity & characterisation | 3 | 2.5 | 2 | 2.75 | **3** |
| Industrial relevance | 3 | 2.5 | 1.25 | 2.75 | **3** (real farm in a hit region) |
| AS-IS mapping accuracy | 3 | 1 | 0.75 | 2.25 | **2.75** (measured, not estimated) |
| Flows, resources, constraints, bottlenecks | 3 | 1 | 0.75 | 2.5 | **2.75** |
| Literature | 2.17 | 0 | 0.5 | 1.5 | **1.9** (+ KU Leuven, Carpentier, Aviagen) |
| Standards | 2.17 | 0 | 0 | 2 | **2** |
| Patents | 2.17 | 0 | 0 | 1.25 | **1.75** (after an Espacenet search) |
| Industrial practice | 2.17 | 0.25 | 0.5 | 1.75 | **2** (+ eYeNamic-type monitoring) |
| 2–3 alternatives | 2.17 | 0.75 | 0.75 | 2 | **2** |
| Comparative methodology | 2.17 | 0.5 | 0.5 | 1.75 | **1.9** |
| **Total** | **25** | **≈ 8.5** | **≈ 7** | **≈ 20.5** | **≈ 23** |

**Projected full-challenge total for the merged project:** Phase 1 ≈ 21–23, Phase 2 ≈ 34–40, Phase 3 ≈ 23–27, so **≈ 78–88 / 100**. That is a strong top-3 contender, and first place is realistic if the farm data and the live demo land.

---

## 7. Engineering points judges will probe

1. **"Isn't this an AMF panel + UPS?"** Those are priced for integrators, still leave a 10–60 s gap, and fail silently. We bridge instantly, supervise a *small existing* generator, and allocate power by time-to-critical.
2. **Inrush.** Fan motors draw several times their rated current at start. Stagger the starts or use a soft-starter, and size the inverter for surge.
3. **Generator tiers:**
   - (a) AMF-ready: full auto-start.
   - (b) Key/electric start: relay retrofit.
   - (c) Recoil start: no auto-start, so the bridge must last through human response time. Battery size depends on the tier.
4. **Back-feed.** Mechanical + electrical interlock, break-before-make (IEC 60947-6-1); never parallel with STEG.
5. **Battery realism.** A full house for 2–4 h needs 20–40 kWh, which is unaffordable. Size only the priority group, and only for the generator-start or human-response time. Illustration, to replace with Zaghouan data: 3 fans + pump ≈ 4 kW, so 30 min ≈ 2 kWh. **Inverter power dominates the cost, not energy.**
6. **Fan feedback.** Verify the fan is actually running (current sensing), as B requires. A relay "on" signal proves nothing.
7. **AI honesty.** No outage prediction claims. The model estimates minutes-to-danger (heat balance + THVI) and uses behaviour as evidence; it never outputs a diagnosis.

---

## 8. Phases 2–3: reachability, with the farm in the loop

**Season caveat (applies to both proposals).** November and December bring neither heat waves nor summer load-shedding, so failure scenarios must be validated **on the bench**. The farm provides real parameters, baselines and a controlled drill.

| Where | What | Output |
|---|---|---|
| **Bench (PoC)** | Insulated scale-model house, heater as bird heat load, 2–3 × 12 V fans in priority groups, ESP32, SHT3x sensors, mains-sense module, GSM, interlocked relays, small LiFePO₄ + inverter, "generator" emulated with a start delay and a failure mode | AS-IS vs TO-BE temperature curves, gap time, alert latency, generator-failure handling, load shedding |
| **Zaghouan farm** | Interview + electrical survey (fan kW, generator kVA and start type, transfer); **timed generator-start drill** with the farmer's agreement; T/RH and mains logging; camera baseline on one zone (B, Lot 1–2) | Real AS-IS timings, sizing inputs, activity/distribution baseline, demo footage |
| **MVP** | Packaged controller, dashboard, time-to-critical model fitted on bench and farm logs, activity index shown live | Quantified impact using the formulas below |

**Impact formulas:**
- Avoided loss per event = N_birds × Δmortality × value per bird.
- Payback = kit cost ÷ (cuts per year × avoided loss).
- Environmental: avoided carcasses, plus the feed, water and energy embodied in them; generator fuel and runtime saved.
- Fill these with the farmer's summer-2026 figures where he can share them.

**Team split (4 members max):** power and transfer hardware · firmware and comms · **Ala: farm partnership, data protocol, vision** · report, poster and pitch.

---

## 9. Likely judge questions

| Question | Answer |
|---|---|
| "Why not a bigger generator?" | It still needs someone (or an AMF panel) to start it, still leaves a gap, and still fails silently. Generator prices have also doubled. |
| "How do you predict cuts?" | We don't. STEG's schedule + the forecast give a risk score for pre-cooling. The intelligence is in minutes-to-danger. |
| "Back-feed?" | Interlocked, break-before-make transfer, per IEC 60947-6-1. |
| "Is poultry 'industry'?" | It is a continuous production process with a critical utility and a national supply chain. The press calls the sector *industriels de la volaille*. |
| "Why a camera?" | Behaviour is the birds' own thermometer. It confirms or questions what the sensors say, at zone level. It's evidence for alerts, not a diagnosis. |
| "Can you detect disease?" | Not yet, and we don't claim it. Health anomalies need confirmed cases; our protocol (from Ala's brief) keeps observation and diagnosis separate. |
| "Chicks first?" | Heat load first. Heavy flocks reach danger fastest; chicks have the narrowest margin. The model handles both. |
| "Real data?" | Yes: partner farm in Zaghouan, one of the hardest-hit regions in 2026. *(Only say this once the visit has happened.)* |

---

## 10. Plan for the next 4 days (to 30 Oct)

| Day | Task | Output |
|---|---|---|
| **Mon 27** | **Ala calls the Zaghouan farmer.** Use the merged checklist below. Ask for consent to name "a partner farm in Zaghouan" on the poster and to visit this week or next. Confirm the 4-member team roster. | Real AS-IS facts; consent |
| **Tue 28** | Patent search on Espacenet: CPC H02J 9/06 × A01K 31 / A01K 29, plus vision monitoring (A01K 29/005, G06V). Verify the EU 98/58/EC Annex text and the current status of IEEE Std 446. Update the poster (see §11). | Patents and standards verified; poster v2 draft |
| **Wed 29** | Team re-scores the decision matrix together. Translate any French content to English. Proofread against §6. Export the PDF. | Final poster PDF |
| **Thu 30** | Submit early. Ask ias.tn@ieee.org if the format, size or hour is unclear. | Submitted |

**Merged farm checklist (Ala's §6 + ours):**

1. Production type (broiler/layer), flock age and size, house dimensions, closed or open house.
2. Ventilation: number and kW of fans, pads and pumps, inlets, heating, any controller or alarm.
3. Electricity: generator kVA, fuel, start type (recoil / key / electric / auto), transfer switch, who is on site at night.
4. **Summer 2026:** number and length of cuts, how he learned of each, **minutes until fans ran again**, losses per event and by age, GIPAC declaration.
5. Feeders and drinkers layout, lighting, connectivity (GSM/4G), documented diseases, vet access.
6. **Permissions:** filming, data logging, a timed generator-start drill, and naming the region or farm in our material.
7. What price he would pay for a kit that does X.

---

## 11. The poster

**Current files:** the A-only version from v1.
- [poster/Smart-Poultry-Guardian_Poster_A1.pdf](poster/Smart-Poultry-Guardian_Poster_A1.pdf): A1, vector.
- [poster/poster.html](poster/poster.html): editable source.
- [poster/poster_preview.png](poster/poster_preview.png): preview.

**Changes needed to reflect the merge:**

1. **Header:** add Ala Jouili and the other members; remove the placeholders.
2. **§1 Problem:** add "Partner farm: Zaghouan (one of the hardest-hit regions)", **only with the farmer's consent**.
3. **§2 AS-IS:** replace the "est." timings with the farmer's summer-2026 account.
4. **§3 State of the art:** add precision livestock farming: Kashiha et al. 2013 (activity and distribution early warning), Fancom eYeNamic (commercial camera monitoring), Carpentier et al. 2019 (sound-based sneeze detection), and the Aviagen Arbor Acres handbook (Ala's R1, for ventilation and minimum ventilation).
5. **§6 TO-BE:** add a "Behaviour sensor: camera → activity and distribution index" block to SENSE, and a "fan-state feedback" line.
6. **§5 MoSCoW:** use the merged table from §5.2.
7. **§7 Validation:** add "Partner-farm baseline + timed generator drill" and B's event-level evaluation metrics.

---

## 12. Sources

**Verified online on 26 Oct 2026:**

- Business News (25 Aug 2026): 6,000 vs 4,400 MW, cuts of 2–4 h, ≈13 % / 2,100 t lost, RH up to 100 %, 15-h generator runs.
- Webdo (8 Sep 2026): 16 → 11 kt, 100 % mortality in some units, Zaghouan named, hatching-egg imports, GIPAC survey.
- Kapitalis (31 Aug 2026): generators 3,000 → 7,000 TND, overheating.
- La Presse headline (7 Sep 2026).
- Malone (U. Delaware): heat stress within 10 min; outage is the #1 cause of catastrophic mortality.
- UT Extension D257: < 15 min; ≈4 MBTU/h per 40,000 birds.
- MSU IS1952: auto-start < 1 min; failure causes.
- Tao & Xin 2003 (THVI).
- Lara & Rostagno 2013.
- Liu et al. 2021 (dead-chicken YOLOv4).
- Kashiha et al. 2013, *Biosystems Engineering* 116(1):36–45.
- Fancom eYeNamic (camera-based activity and distribution monitoring).
- Carpentier et al. 2019, *Computers and Electronics in Agriculture* 162:573–581.
- BS 5502-52:1991; ASABE EP270.5 and EP282.2.
- US patents 4,428,278 · 5,205,785 · 5,924,924 · 5,325,813.

**To verify before submission:**

- Wording of 98/58/EC Annex §13.
- Current status of IEEE Std 446.
- Aviagen *Arbor Acres Broiler Management Handbook* (2025), as cited by Ala; link in his PDF.
- Patent claim status.

**Caveat:** the 2026 figures are press-reported estimates from professional bodies, not final statistics. The farmer's input in B is a second-hand summary, and nothing has been recorded or tested yet.

Links:
[Business News](https://businessnews.com.tn/2026/08/25/chaleur-et-coupures-de-courant-le-cri-de-detresse-des-eleveurs-de-volailles/1415446/) ·
[Webdo](https://www.webdo.tn/fr/actualite/national/canicule-coupures-delectricite-et-mortalite-laviculture-tunisienne-face-a-une-crise-sans-precedent/403690/) ·
[La Presse](https://www.lapresse.tn/2026/09/07/elevage-avicole-jusqua-100-de-mortalite-dans-certaines-unites-apres-la-vague-de-chaleur) ·
[Kapitalis](https://kapitalis.com/tunisie/2026/08/31/coupures-electriques-grosses-pertes-chez-les-industriels-de-la-volaille/) ·
[Malone, U. Delaware](https://www.udel.edu/content/dam/udelImages/canr/pdfs/extension/factsheets/Developing-a-Catastrophic-Mortality-Plan-for-Broiler-Farms-B.-Malone.pdf) ·
[UT Extension D257](https://utia-dev.tennessee.edu/resources/publication/D257) ·
[MSU IS1952](https://extension.msstate.edu/publications/maintenance-critical-backup-generator-reliability) ·
[Tao & Xin 2003](https://agris.fao.org/search/en/records/65df49616eef00c2cea25a05) ·
[Lara & Rostagno 2013](https://pmc.ncbi.nlm.nih.gov/articles/PMC4494392/) ·
[Liu et al. 2021](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8196783/) ·
[KU Leuven (Kashiha 2013 / eYeNamic context)](https://lirias.kuleuven.be/retrieve/546170) ·
[Broiler vision indexes (MDPI)](https://www2.mdpi.com/2076-2615/12/7/846) ·
[Carpentier et al. 2019](https://lirias.kuleuven.be/retrieve/564242) ·
[BS 5502-52](https://standards.nimonik.com/products/bsi/bs-5502-52/) ·
[ASABE EP270.5](https://standards.globalspec.com/std/14577805/ep270-5) ·
[ASABE EP282.2](https://standards.globalspec.com/std/14648929/ep282-2) ·
[US 4,428,278](https://patents.google.com/patent/US4428278) ·
[US 5,205,785](https://patents.google.com/patent/US5205785) ·
[US 5,924,924](https://patents.google.com/patent/US5924924)
