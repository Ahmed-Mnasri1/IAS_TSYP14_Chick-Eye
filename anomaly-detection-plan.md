# 🔍 Chicken anomaly detection: industrial framing, real-time feasibility, datasets and poster plan

*26 Oct 2026. Answers the team's questions after reading Ala's proposal:*
1. *"Controlling the whole farm" sounds unoriginal because such systems exist. Is that right?*
2. *If our core is detecting anomalies in chickens, how do we act on them so the project is industrial and automated?*
3. *Is real-time computer vision actually feasible?*
4. *What do the two ResearchGate papers and the available datasets really give us?*
5. *What exactly goes on the Phase 1 poster so it stays aligned with Phases 2–3?*

*Companion to [overview.md](overview.md). I checked every source cited here online or in the PDF itself, and ran the tests in §4 on this laptop.*

> [!NOTE]
> 🧭 **Written on 26 Oct, before the final framing.** Since 27 Oct the project's core is narrower: **the camera detects flock behaviour → zone T & RH give the cause → the system acts on T & RH → the camera verifies** ([problem.md](problem.md), [overview.md](overview.md)). The water, feed and power rows below are kept as background; power cuts only appear as an alarm. The feasibility tests (§4) and datasets (§5) are still current. Newer detector results (30 epochs, unseen farms) are in [cv-feasibility/](cv-feasibility/README.md).

---

## ⚡ 0. Short answers

| Question | Answer |
|---|---|
| "A controller for energy, temperature, humidity, vision, food and water" | **Correct instinct: don't pitch that.** Integrated climate controllers, camera monitoring (Fancom eYeNamic), ceiling robots (Faromatics ChickenBoy) and auto-start generator panels all exist. A "does everything" box has no defensible novelty and can't be finished by 12 Dec. |
| How to act on anomalies | Treat the flock as **the most sensitive sensor of the production process**. Every anomaly goes through **Detect → Diagnose (environment / equipment / health) → Act → Verify → Log**. Environment and equipment causes get **bounded automatic actions**: ventilation or heat step, backup fan or pump, water-line switchover. Health causes get a **tiered human escalation**: inspect, then vet, then biosecurity. Alarms follow the industrial alarm-management standard (ISA-18.2 / IEC 62682). This is what makes it industrial. |
| Novelty to claim | **Behaviour-in-the-loop supervision.** One low-cost camera per zone plus a few cheap sensors closes the loop between what the birds *do* and what the house equipment does. Commercial systems mainly display or alert; closing the loop and checking the result is the gap, especially for small farms without integrated controllers. |
| Real-time CV feasible? | **Yes, tested on images and on real CCTV video.** I fine-tuned YOLO11n on 1,036 real broiler-house images for 3 minutes on this laptop and got **mAP50 0.88** (0.89 on a leakage-free subset). On 3 minutes of raw 1080p H.265 farm footage, detection + tracking + zone activity ran **faster than real time** (≈ 93 ms per frame at 5 fps sampling; max ≈ 11 fps). Behaviour needs only 1–5 fps. Caveats found: individual IDs switch every few seconds in a dense flock, and a naive immobility rule flags resting birds, so anomaly rules must be zone-level and baselined. The off-the-shelf COCO model finds **0.1 %** of birds, so fine-tuning on poultry data is mandatory. **Disease diagnosis from an overhead camera is not feasible in our window**: no labelled data, and it can't be validated ethically or in time. Details in §4.3 and [cv-feasibility/](cv-feasibility/README.md). |
| The two papers | The Newcastle paper could not be retrieved (ResearchGate blocks it and I found no indexed copy). The closest verified work classifies **faecal photos or thermal close-ups**. That is diagnostic sampling, not continuous house monitoring, and shows red flags such as leakage risk and tiny Newcastle classes. The review (Sambo et al. 2025) is weak (§3.2): use it only as a pointer to primary papers, and don't cite it on the poster. |
| Best dataset for us | **PIO** (Scientific Data 2026, Zenodo, CC-BY-4.0). It has 1,487 overhead broiler images with 327k labelled birds, plus raw videos. I downloaded it and trained on it (§4). The **Zaghouan farm** footage Ala can collect is the dataset that will make our anomaly claims real. |

---

## 🚫 1. Why "a controller that controls everything" is the wrong pitch

What already exists and works:

| Layer | Existing industrial solutions | What that means for us |
|---|---|---|
| Climate (T, RH, ventilation stages, heaters, pads) | Integrated poultry climate controllers with alarms (Munters, Fancom, SKOV and others) | Don't reinvent the thermostat. Small Tunisian farms often run on manual or thermostat switching, so we need a **minimal deterministic L1 controller**, but it is not the innovation. |
| Camera monitoring | **Fancom eYeNamic**: camera-based activity and distribution indices for broilers, based on KU Leuven research (Kashiha et al. 2013) | Monitoring by camera exists. Displaying an activity index is not new. |
| Robots | **Faromatics ChickenBoy**: ceiling-rail robot with cameras, including thermal, that flags dead birds and health anomalies in EU houses | Dead-bird detection exists commercially. |
| Backup power | Auto-start generator panels (AMF) + automatic transfer switches | See [overview.md](overview.md) §3. |
| Feed and water | Auger controllers, water meters, medicators | Commodity equipment. |

**🎯 Still open (what we can own):**
1. **Closing the loop with behaviour.** Use what the flock does (dispersal to walls, huddling, zone avoidance, immobility, crowding at a dry drinker line) as a **feedback signal** that triggers and then *verifies* an equipment response. Research shows behaviour indices correlate with heat load but are not reliable alone (IJAI 2025, Mask R-CNN tracking study), so the defensible design is **behaviour + simple sensors fused**.
2. **Root-cause disambiguation.** The same behaviour can mean heat, a broken fan, a dry drinker line or illness. Separating *environment vs equipment vs health* is what turns an alert into an action.
3. **Industrial alarm discipline for small farms:** priorities, deadbands, flood suppression, and false-alarm KPIs instead of a stream of "AI says something is wrong".
4. **Low cost and retrofit:** one camera per zone, an ESP32 + relays, a mini PC or edge board.

---

## 🏭 2. How to act on anomalies (the industrial and automated part)

### 🔗 2.1 The industrial analogy judges will recognise

| Industrial concept | Poultry-house equivalent |
|---|---|
| Process + product in process | Broiler house + flock during its ~6-week cycle |
| Condition monitoring / fault detection & diagnosis (FDD) | Behaviour + sensor deviations → which subsystem failed (climate, ventilation, water, feed, power, flock health)? |
| Statistical process control (EWMA / CUSUM charts) | Activity, distribution, water intake and mortality compared with **age- and hour-specific baselines**, not fixed thresholds |
| Alarm management (ISA-18.2 / IEC 62682) | Each alarm has a cause, a priority, a required response, a deadband and a shelving rule. Track false alarms per monitored hour (also Ala's metric). |
| Control hierarchy (ISA-95 / IEC 62264 levels) | L0 sensors and actuators → L1 deterministic controller with interlocks → L2 edge AI supervision → L3 farm dashboard, records, vet |
| "Shadow mode" commissioning | The system first only **recommends** while the farmer acts. Compare before granting any automatic action. |

> [!IMPORTANT]
> **Golden rule (from Ala's brief, standard in industry): the AI proposes, the deterministic controller disposes.**
> - The AI never drives an actuator directly. It changes setpoints or requests actions *inside farmer-approved limits*.
> - The L1 controller keeps minimum ventilation, interlocks, a manual mode and a safe fallback.

```mermaid
flowchart LR
    DET["🔍 Detect<br/>behaviour or sensor<br/>off baseline"] --> DIA{"🩺 Diagnose"}
    DIA -- "🌡️ environment" --> AUTO["🤖 Bounded automatic action<br/>ventilation / heat step"]
    DIA -- "🔧 equipment" --> SEMI["⚙️ Safe switchover<br/>backup fan, pump"]
    DIA -- "🐔 health" --> HUM["🧑‍🌾 Human escalation<br/>inspect → vet → biosecurity"]
    AUTO & SEMI --> VER["✅ Verify<br/>behaviour back to baseline"]
    HUM --> LOG
    VER --> LOG["📝 Log + KPIs"]
```

**How to read it:** every anomaly takes the same path, and the diagnosis decides *who* acts. The machine may act on its own only for the environment and for safe equipment switchovers. Anything about bird health always goes to a human, and the machine never names a disease.

### ⏳ 2.2 Three loops, three timescales

| Loop | Timescale | Typical anomalies | Response | Automation level |
|---|---|---|---|---|
| **1 · Comfort & ventilation** | seconds–minutes | Heat-stress pattern (birds dispersed to walls or inlets, low activity, panting if visible); cold huddling under brooders; ventilation or power failure | Step ventilation, pads or heat within the age band; switch to a backup fan or power; critical alarm | **Automatic** within bounds; verified by behaviour returning to baseline |
| **2 · Equipment** | minutes–hours | Crowding at a dry drinker line + water meter flat; crowding at feeders + auger current 0; zone avoidance near a leaking drinker or draughty inlet; lights off outside the programme | Switch to the backup pump or tank, restore a relay, adjust an inlet; work order for the technician | **Semi-automatic**: safe switchovers automatic, the rest as alarms with a video clip |
| **3 · Health & welfare** | hours–days | Immobile individual (stationary track while neighbours move); flock activity falling below the age-baseline; water intake drop; mortality uptick | Tiered: inspect bird at (x, y) → farmer checklist → vet → biosecurity protocol. Records ready for the vet or authority. | **Human-in-the-loop only.** Never auto-medicate, never auto-cull, never "declare a disease". Newcastle disease and HPAI are WOAH-listed notifiable diseases; suspicion goes to the veterinary services. |

```mermaid
flowchart LR
    subgraph L1["🌀 Loop 1 · Comfort · seconds–minutes"]
        a1["Automatic within bounds"]
    end
    subgraph L2["🔧 Loop 2 · Equipment · minutes–hours"]
        a2["Semi-automatic"]
    end
    subgraph L3["🐔 Loop 3 · Health · hours–days"]
        a3["Human-in-the-loop only"]
    end
    L1 --> L2 --> L3
```

**How to read it:** from left to right, problems get slower and the machine's freedom shrinks. A fan stopping kills within minutes, so the machine must act alone. A disease builds up over days, so there is always time for a human, and only a human (and a vet) decides.

### 🧩 2.3 Response matrix: what the MVP should actually do

| # | What the system sees | Fused evidence | Probable cause | Automatic action (bounded) | Human action | Verification |
|---|---|---|---|---|---|---|
| 1 | Flock disperses to walls and inlets, activity drops | THI ↑, fan current normal | Ventilation stage too low | +1 ventilation stage / pads on | — | Distribution + THI back to baseline in N min |
| 2 | Same as 1 | Fan current = 0 or mains lost | Fan or power failure | Standby fan or battery bridge / generator start ([overview.md](overview.md)) | **Critical** alarm by SMS + call | Fan current + behaviour recover |
| 3 | Chicks huddle tightly under a brooder | T below the age band | Heat too low / heater fault | Raise brooder heat within the band; check heater status | Alarm if heater status is faulty | Dispersal index rises |
| 4 | Persistent empty patch in one zone | Local T/RH; drinker line nearby | Draught, wet litter or leak | — (or inlet trim if a draught is confirmed) | "Inspect zone B" + clip | Patch re-occupied |
| 5 | Crowding at drinkers | Water meter flat | Water supply failure | Switch to the backup pump or tank | Technician alarm | Flow restored, crowding clears |
| 6 | One bird stationary > T min while neighbours move | Track stable, zone active | Sick, injured or dead bird | — | "Remove/inspect bird at (x, y)" + clip; mortality log | Farmer confirms or rejects (feedback for re-training) |
| 7 | Flock activity below age-baseline for hours | Water intake ↓, mortality ↑ | Possible disease | — | Escalation: checklist → vet; biosecurity; notifiable-disease protocol if signs match | Vet diagnosis stored **separately** from observations (Ala's rule) |

Rows 1–3 and 5 make the project **automated and industrial**. Rows 6–7 make it **useful and honest**. Disease is handled as an escalation, never as an automatic diagnosis.

### 🌍 2.4 How this fits the IAS theme and our crisis story

- **Problem statement for the poster:** *"Deviations in a broiler house develop faster than humans detect them. Ventilation failure kills in 10–15 min. Water-line and equipment faults harm the flock within hours. Disease spreads over days. Yet detection relies on walk-through inspections a few times a day."*
- **The summer 2026 crisis is the extreme case of this latency** (100 % mortality in some Zaghouan and Nabeul units). It keeps the national-scale numbers on our side.
- **Focus areas:**
  - *Resilient*: fast detection and automatic response to disruptions.
  - *Digitalised*: vision, sensing, edge AI, records.
  - *Efficient & sustainable*: ventilation and heat driven by actual bird comfort instead of fixed setpoints, which saves energy (to be measured); fewer lost birds.

---

## 📄 3. The resources you sent: what they really say

### 3.1 "Machine Learning Based Model for Detecting and Diagnosing Newcastle Disease in Poultry Farms" (ResearchGate 415634157)

- **Access:** ResearchGate returns 403 to automated access, and an exact-title search found no indexed copy (Google-indexed journals, arXiv, PubMed). **Please download the PDF from ResearchGate manually and drop it in this folder; I will analyse it properly.**
- **Closest verified Newcastle-detection work** (what such a paper almost certainly builds on):

| Study | Data | Result | Relevance to us |
|---|---|---|---|
| Machuve et al. 2022, *Frontiers in AI* | **Faecal photos**, Tanzania (layers, cross-breeds, indigenous birds); classes healthy / coccidiosis / salmonella / Newcastle; PCR-verified version on Zenodo | MobileNetV2 / Xception ≈ 98 % accuracy | Diagnostic photo of droppings, **not** continuous monitoring. **Newcastle class is tiny** (PCR set: `pcrncd.zip` 140 MB vs 1.1–1.8 GB for the other classes). |
| Umar et al. 2026, *NOUN-IJCEA* | Machuve subset, **200 images per class**; 24 hand-crafted colour and texture features | SVM 96.9 % test, SHAP/LIME explanations | **Red flag:** the paper says Newcastle images (376) were "augmented prior to class balancing" and only then split 80/20. Augmented copies of the same image can land in both train and test, which inflates the result. A later sentence claims augmentation was training-only; the two statements contradict each other. |
| Thermal-imaging study, *Animals* 2025 (doi 10.3390/ani15081114) | Thermal images of **experimentally infected** birds; YOLOv8 isolates head and legs, then an SVM | > 90 % accuracy within 8 h of infection; better for Newcastle than avian influenza | Lab trial with controlled infection. Shows physiology is visible, but it is not a farm-ready dataset. |
| Hybrid chromaticity-morphological model, *Comput. Electron. Agric.* 2025 | Experimentally infected chickens | Newcastle detection within 36 h post-infection (claimed first) | Same: experimental setting. |

- **Takeaway:**
  - Newcastle "detection" papers are **lab or sampling diagnostics** with small, balanced, single-source datasets and accuracy-only reporting.
  - They are useful in our state-of-the-art section to show that disease-specific diagnosis exists under controlled conditions while continuous on-farm monitoring remains open.
  - They are **not** a model we can deploy on a house camera.
  - Optional later module: a smartphone "dropping photo → screening suggestion → vet" tool trained on Machuve (CC-BY-4.0). It suffers domain shift (Tanzanian layers vs Tunisian broilers on litter), so it is a *Could*, not a core feature.

### 3.2 "Poultry Disease Detection Using Machine Learning: A Review" (Sambo, Zira, Yahaya, Dantata; *J. Scientific Development Research* 8(9), May 2025; doi 10.70382/hujsdr.v8i9.005)

I read the full 10 pages. Quality assessment:

| Aspect | Finding |
|---|---|
| Scope | About 9 primary studies discussed. Claims a "systematic approach", but gives no search strings, counts, PRISMA flow or inclusion statistics. |
| Metrics | Reports accuracy almost exclusively. No discussion of leakage, class imbalance or event-level evaluation. |
| Citation accuracy | **Mismatches between text and reference list.** The thermal Newcastle/avian-influenza result (97.2 % / 100 % within 24 h) is attributed to "Cakic et al. 2023", whose listed reference is an *Edge-AI computer-vision* paper. "Adebayo et al. 2023" is described as Faster R-CNN on droppings, but the reference is a **vocalisation dataset**. Campbell is "2019" in the text and 2024 in the references. |
| Venue | Small, weakly indexed journal; many language errors. |
| Still useful as pointers | **Broiler-Net** (Ehsan & Mohtavipour 2024: real-time detection + tracking + inactivity and huddling alerts; code on GitHub, dataset **not** public) · Tong et al. 2024 (Edge-AI FCOS-Lite chicken health detection) · Cakic et al. 2023 (Edge-AI CV for poultry farms) · Campbell et al. 2024 (trajectory-based activity monitoring) · Machuve 2022 · Adebayo 2023 (vocalisation dataset) |

**Recommendation:** don't cite this review on the poster. Cite the primary works above (they are better, verifiable and closer to our design).

### 💡 3.3 What the literature implies for our design

1. **Behaviour from overhead video is the mature and continuous signal:** activity, distribution, inactivity, huddling, immobile birds (Kashiha 2013; Broiler-Net 2024; Campbell 2024; PIO 2026).
2. **Heat-stress behaviour is detectable but fragile alone:**
   - Open-mouth panting needs small-object detection (OM-YOLO, *Animals* 2025).
   - Group indices correlate with THI but don't separate conditions reliably alone (IJAI 2025).
   - So: **fuse with T/RH**.
3. **Disease-specific diagnosis needs samples (droppings, thermal close-ups, sound) and confirmed labels.** It is a later extension; during the challenge, disease appears only as an escalation.
4. **Public datasets are scarce and dataset quality is the main bottleneck**: the review's one solid point, confirmed by PIO's authors and Broiler-Net. That is exactly why **Ala's Zaghouan data protocol is an asset**.

---

## 🎥 4. Is real-time computer vision feasible? (evidence + our own test)

### ⏱️ 4.1 What "real time" needs to mean for each task

| Task | Needed rate | Resolution / view | Difficulty | Status for us |
|---|---|---|---|---|
| Bird detection + count per zone | 0.2–1 fps | Overhead 1080p | Medium (density up to ~500 birds per frame, occlusion) | ✅ Tested (§4.3) |
| Zone activity index (pixel change / optical flow) | 1–5 fps | Any | Low: no deep learning needed | ✅ Trivial on CPU |
| Distribution / huddling / zone-avoidance index | 0.2–1 fps | Overhead | Low–medium (built on detections) | ✅ From detections |
| Immobile-bird flag (stationary track > T min) | 2–5 fps for tracking | Overhead | Medium-high (tested: median track life 5.8 s with ~245 birds; resting birds look "immobile") | 🟡 Runs in real time; rule must be relative and baselined, and IDs need re-ID or a close camera |
| Panting / open beak | ≥ 5 fps, **close-up** | Close camera at drinker or feeder | High (small target) | 🟠 Optional, one close camera |
| Disease diagnosis from overhead video | n/a | n/a | No labelled data; can't be validated in time | ❌ Out of scope |

### 📟 4.2 Published edge numbers

- **Raspberry Pi 5**: YOLO11n at 640 px ≈ **88 ms per image with NCNN** (≈ 11 fps) per the Ultralytics benchmark page; community reports 70–100 ms.
- **PIO dataset paper**: YOLOv10n/s/m trained on an RTX 4060. The companion repository is named for an **Orange Pi 5** edge deployment. A related MDPI *Poultry* paper (2025) describes a lightweight broiler-monitoring model on an edge-AI platform.

So 1–5 fps behaviour analytics is well inside edge hardware budgets.

### 💻 4.3 Our test on this laptop (RTX 3050 6 GB laptop GPU, CPU, PIO dataset)

The code, the trained model, logs and example images are in **[cv-feasibility/](cv-feasibility/README.md)**.

**⚙️ Setup:**
- YOLO11n (2.6 M parameters), COCO-pretrained, fine-tuned on PIO at 640 px.
- **Only 2 epochs (~3 min).** A 3rd epoch was stopped when Windows ran out of committed memory with the other apps open. The GPU never exceeded 54 °C (a guard pauses at 83 °C).

| Test | Result | Meaning for the project |
|---|---|---|
| Detection, PIO val (452 images, 73,859 birds) | **mAP50 0.882**, mAP50-95 0.528, P 0.879, R 0.805 | A usable broiler detector after minutes of training |
| Detection, **leakage-free** val subset (329 images, no near-duplicate in train) | **mAP50 0.888**, mAP50-95 0.539 | Not inflated by duplicate frames |
| Near-duplicates in PIO's official split | 15 % of val images have a near-identical train image (27 % within a looser threshold) | Random frame splits leak, so **split Zaghouan data by day or flock** (Ala was right) |
| Counting error | MAE 21.6 birds per image for a mean of 163 → **≈ 19 %** | Good for zone trends (density, distribution, huddling); not a census |
| **Zero-shot COCO model** ("bird" class) | **0.1 %** of birds found | Off-the-shelf models fail here. **Fine-tuning is mandatory.** That is also why poultry datasets matter. |
| Network inference (GPU) | ≈ 18–21 ms per image | — |
| End-to-end per 1080p frame (decode + inference + up to 1,500 boxes) | GPU 87 ms · **CPU 65 ms** | **≈ 11–15 fps even on CPU**, vs 1–5 fps needed |
| Zone activity index (optical flow, CPU, 480 px) | 25 ms per frame pair (≈ 40 fps); frame differencing 0.3 ms | Activity monitoring needs no GPU |
| Unseen 2025 flock | 292–346 birds per frame; nearly every bird boxed, a few duplicates in crowded corners | Generalises across flocks and years in the same house; a new house needs ~200 local labelled frames |

**Video test on real CCTV footage** (the first 3 min of PIO's raw Hikvision recording: 1080p, 30 fps, H.265; `cv-feasibility/scripts/video_test.py`). The pipeline samples at 5 fps, then runs detection, ByteTrack tracking, the 3-zone activity index and an online immobility flag.

| Measure | Result | Lesson |
|---|---|---|
| Decode alone (CPU) | 240 fps | The stream is not a bottleneck. A live camera is read through RTSP the same way. |
| Full pipeline per sampled frame | 93 ms → max ≈ 10.8 fps | **3 min of video processed in 110–150 s: faster than real time** |
| Identity tracking (~245 birds) | 2,236 IDs in 3 min, median track life 5.8 s | **Individual identity is the weak link**; keep claims zone-level, or add a close camera / re-ID |
| Naive 30-s immobility rule | ~150 birds flagged while resting, ~50 once active | **Resting ≠ sick.** Anomaly rules must be relative (immobile *while the zone is active*), longer (10–30 min) and baselined by age and hour |
| Lighting events (lights / auto-exposure) | Detections drop, flow spikes in all zones at once; flock more active afterwards | Needs an **image-quality gate with alarm suppression**; also detects lighting-programme faults. Flock indices clearly track the behaviour change. |

```mermaid
xychart-beta
    title "Frames per second: what we measured vs what behaviour needs"
    x-axis ["Needed (max)", "Full video pipeline", "CPU detection", "Pi 5 (benchmark)", "Optical flow"]
    y-axis "frames per second" 0 --> 45
    bar [5, 10.8, 15, 11, 40]
```

**How to read it:** the first bar is the most behaviour analytics needs (5 fps). Every other bar is a speed we measured on this laptop, or (Pi 5) took from the Ultralytics benchmark. All of them clear the first bar, so speed is not what limits the project; tracking and labelled local data are.

> [!TIP]
> **Verdict:** the sensing layer (detect, count, activity, distribution) is **already feasible in real time on cheap hardware, on real video, not only stills**. The Raspberry Pi 5 runs YOLO11n at ≈ 11 fps per the Ultralytics benchmark.

**🔜 What remains to prove in Phase 2:**
- the **behaviour indices** and **anomaly events** on labelled video;
- the closed-loop response.

Disease diagnosis stays out of scope.

### 🧗 4.4 Hard parts and mitigations

| Risk | Mitigation |
|---|---|
| Density and occlusion (up to ~500 birds per frame) | Zone-level indices instead of per-bird diagnosis; tiling at 1080p; fine-tune on PIO + ~200 Zaghouan frames |
| Domain shift (Panama → Tunisia; camera height; lighting; dust) | Collect and label a small local set; augment brightness, blur and haze; clean lenses as a maintenance task |
| Night / IR footage | Check the farm's lighting programme; IR cameras; separate night baselines |
| Identity switches | Short tracks only; "tracking lost" instead of fake identities (Ala's rule) |
| Rare true events (sick birds, failures) | Event-level evaluation; **recorded-video replay** + bench fault injection; shadow mode at the farm |
| False alarms | Persistence windows, age/hour baselines, ISA-18.2 rationalisation, KPI: false alarms per monitored hour |
| Lighting changes / auto-exposure (seen in the video test) | Image-quality gate (global brightness jump) → suppress behaviour alarms for a few seconds; log as a "lighting event" |
| Resting birds look immobile (seen in the video test) | Flag only individuals immobile while their zone is active; windows of 10–30 min; age/hour baselines |

---

## 🗃️ 5. Datasets: verified catalogue

| Dataset | Modality | Content | Size / licence | Use for us |
|---|---|---|---|---|
| **PIO** (Boniche et al., *Scientific Data* 2026; Zenodo 10.5281/zenodo.16686320) | Overhead RGB, 1080p, 2 m height, week 1–6, commercial + prototype houses, Panama | 1,487 images, **327,289 boxes** (YOLO format) + **raw 24/7 videos** + a 2025 test set | data.rar 1.5 GB; videos 5.3 GB; **CC-BY-4.0** | **Detector training and our feasibility test; videos to develop activity, immobility and huddling indices** |
| Machuve et al. PCR-annotated (Zenodo 5801834; v2 4628934) | Faecal photos, Tanzania | 4 classes; Newcastle under-represented (≈376 images) | ≈ 4.4 GB; CC-BY-4.0 | Optional smartphone dropping-screening module (*Could*) |
| Poultry Vocalisation Signal Dataset (Adebayo et al., *Data in Brief* 2023; Mendeley zp4nf2dxbh) | Audio, 96 kHz, Nigeria (Bowen Univ.) | 346 wav: 139 healthy / 121 unhealthy / 86 noise | CC-BY-4.0 | Optional audio (*Later*). Small; sessions overlap, so split by recording day to avoid leakage |
| Elmessery et al. 2023 (*Agriculture* 13(8):1527) | Visual + thermal | ~10k images, pathology classes (e.g. lethargy, slipped tendon) | Availability unclear | Literature reference |
| Broiler-Net (arXiv 2401.12176) | Video | Inactivity and huddling pipeline | **Dataset not public**; code on GitHub | Method reference |
| Roboflow Universe broiler sets | RGB | Various | Licences and quality vary; unverified | Avoid as primary evidence |
| **Zaghouan farm (to collect)** | Overhead video + T/RH + water + farmer annotations | Our own baseline and events | Consent needed | **The dataset that makes our anomaly claims real** |

**Zaghouan collection protocol** (aligned with Ala's §12–13):
1. One zone, one overhead camera (1080p, 2–3 m).
2. 2–3 T/RH sensors at bird height.
3. A water meter on the line if possible.
4. Record **normal operation** at several hours and light phases first.
5. Log flock age, interventions, feed times and lighting.
6. The farmer marks events in a simple form (time, zone, what he saw).
7. Split train/test **by day or flock**, never by neighbouring frames.
8. Never induce stress or disease.

**Winter is an advantage here:** young chicks under brooders show cold-huddling vs dispersal clearly, which tests loop 1 (comfort) safely in Nov–Dec.

---

## 🛠️ 6. Exactly how to tackle it: build plan

| Phase | Module | Deliverable | Done when |
|---|---|---|---|
| **Now → 30 Oct** | Poster (§7) | Problem + AS-IS + state of the art + alternatives + method + **preliminary feasibility test** | Submitted |
| **Nov wk 1** | Data | Zaghouan visit; consent; camera + sensors installed in one zone; baseline recording starts | First 3 days of synchronised video + T/RH |
| **Nov wk 1–2** | Vision core | Detector (fine-tuned PIO → adapted with ~200 local frames); per-zone indices: count, activity, distribution, huddling, immobile birds | Indices plotted over 24 h; detection metrics on a **day-separated** test split |
| **Nov wk 2–3** | Baselines + alarms | Age/hour baselines (robust z-score / EWMA); rules for matrix rows 1–7; alarm priorities and deadbands (ISA-18.2) | Event list with clips; false alarms per hour measured on replayed footage |
| **Nov wk 2–3** | L1 controller (bench) | ESP32 + relays: fan stages, heater, pump, fan-current feedback, manual mode, safe fallback; bounded setpoint interface for the AI | Bench scale-model house responds; interlocks tested |
| **Nov wk 3–4** | Closed loop (HIL) | **Recorded-video replay** (huddling vs normal, heat-stress footage) drives the L2 supervisor → L1 actions on the bench | Loop 1 and loop 2 demos with logged response and verification |
| **Phase 2 report** | Report + PoC | AS-IS → TO-BE, methodology, PoC results | 5–7 pages + demo video |
| **Dec** | MVP + field shadow mode | System runs at Zaghouan in **recommend-only** mode; the farmer confirms or rejects | Event-level precision/recall, detection latency vs walk-through, farmer feedback; energy if fans are driven |
| **12 Dec** | Final | MVP, impact (technical, economic, environmental), pitch | — |

**👥 Team split (4):**
- **Ala**: data protocol, farm, vision.
- **Vision/ML**: detector, indices, baselines.
- **Controls/embedded**: L1 controller, bench, power layer.
- **Systems/report/pitch**: alarm design, dashboard, impact, poster.

---

## 🖼️ 7. What to put on the poster (aligned with Phases 2–3)

**Title suggestion:** *Smart Poultry Guardian: behaviour-in-the-loop anomaly detection and response for climate-controlled poultry houses*
**Subtitle:** *Detect → Diagnose → Act → Verify: closing the loop between flock behaviour, climate equipment and the farmer*

| Poster section | Exact content | Figure | Becomes in Phase 2 | Measured in Phase 3 |
|---|---|---|---|---|
| Header + key figures | 2026 crisis numbers (13 % output lost, 16 → 11 kt, up to 100 % mortality in Zaghouan/Nabeul, < 15 min to lose a house) | 5 stat tiles | Report intro | — |
| **1 · Industrial problem** | Broiler house as a continuous process; **three deviation timescales** (ventilation minutes / equipment hours / disease days) vs **detection by walk-through a few times a day**; problem statement "detection latency ≫ time-to-damage" | Timescale bar chart: time-to-damage vs detection latency | Problem characterisation | Detection latency AS-IS vs TO-BE |
| **2 · AS-IS mapping** | Swimlane: house process → farmer walk-through → judgement → manual action → paper records. The **behaviour → nobody** flow is drawn as *missing*. Bottlenecks: sampling interval, subjectivity, no cause disambiguation, no night coverage, no evidence. Resources and constraints. | Swimlane (reuse style of current poster) | Validated with the Zaghouan interview | Baseline for KPIs |
| **3 · State of the art** | Literature: Kashiha 2013, Broiler-Net 2024, Campbell 2024, OM-YOLO 2025, IJAI 2025 (indices ≠ sufficient alone), PIO 2026; disease diagnostics (Machuve 2022, thermal Newcastle 2025) = lab/sampling. **Standards:** ISA-18.2 / IEC 62682 (alarms), ISA-95 / IEC 62264 (levels), EU 98/58/EC (ventilation backup + alarm), BS 5502-52. **Patents:** NZ325522A (activity measurement to detect discomfort or disease), EP3616508A1 (monitoring animals), US 5,924,924 (ventilation monitoring + alarm); search CPC A01K 29/005, A01K 31/00. **Practice:** eYeNamic, ChickenBoy, climate controllers. **Gap box.** | Small table + gap callout | Report §SotA | — |
| **4 · Alternatives** | A0 manual inspection + thermostat · A1 integrated climate controller (sensor-only) · A2 commercial camera monitoring (display/alert only) · A3 disease classifiers on samples (faeces, audio, thermal) · **A4 proposed** behaviour-in-the-loop supervisory layer | Cards | — | — |
| **5 · Comparative analysis** | Weighted matrix: detection latency, cause disambiguation, automation level, cost for a small farm, data feasibility by Dec, explainability, retrofit. Plus a sensitivity note. | Matrix | Re-scored with real data | — |
| **6 · TO-BE concept** | L0–L3 architecture ("AI proposes, L1 disposes"); **response matrix** (rows 1–7 condensed); 3 loops | Block diagram + matrix | PoC architecture | MVP architecture + user manual |
| **7 · Methodology validation** | **Preliminary test panel** (from [cv-feasibility/](cv-feasibility/README.md)): YOLO11n fine-tuned on PIO in 3 min → mAP50 0.88 (0.89 leakage-free), count error ≈ 19 %, ≈ 11–15 fps on CPU, zero-shot COCO 0.1 %. Validation plan: PIO + Zaghouan day-split, replay-HIL bench, shadow mode; KPIs | `results/predictions_test2025/` image + 4-number panel + KPI table | PoC results | MVP results |
| **8 · Impact + roadmap** | KPIs to measure: detection latency, event precision/recall, false alarms per hour, response time, energy (kWh) under behaviour-driven ventilation, avoided-loss formula | KPI table + timeline | — | Impact assessment |

**📏 KPI set to print (so Phases 2–3 just fill the numbers):**

| KPI | AS-IS | TO-BE target | Measured how |
|---|---|---|---|
| Detection latency for ventilation/heat deviations | minutes–hours (walk-through) | < 2 min | Bench fault injection + replay |
| Detection latency for equipment faults (water, feed) | hours | < 15 min | Replay + bench |
| Immobile-bird alert lead vs walk-through | next inspection | before next inspection | Shadow mode log |
| Event-level precision / recall | n/a | report honestly | Day-split footage |
| False alarms per monitored hour | n/a | ≤ 1 per 8 h | ISA-18.2-style KPI |
| Detector mAP@50 / count error (day-separated test) | n/a | ≥ 0.88 / ≤ 20 % (PIO baseline, §4.3) on Zaghouan frames | PIO + Zaghouan |
| Energy per day for ventilation/heating | baseline | measured | Relay logs × rated power |

**What changes from the current poster** ([poster/poster.html](poster/poster.html)):
- Keep the header stats, the style and the power-cut story as **the extreme case**.
- Replace the single "power-cut gap" problem with the **three-timescale detection-latency problem**.
- Swap the alternatives and matrix for the A0–A4 set above.
- Add the **response matrix** and the **preliminary CV test** panel.
- Keep the generator/battery bridge as **row 2** of the response matrix, a strong IAS-flavoured automatic action, not the whole project.

---

## 📚 8. Sources

Verified online or in the PDF, 26 Oct 2026:

- Sambo et al., "Poultry Disease Detection Using Machine Learning: A Review", *JSDR* 8(9), 2025: [PDF](https://hummingbirdjournals.com/jsdr/article/download/394/405/797)
- Umar, Jiya, Yecho, "An Explainable AI Approach for Poultry Disease Detection Using Faecal Image Analysis", *NOUN-IJCEA* 1(1), 2026: [PDF](https://ijcea.nou.edu.ng/index.php/ijcea/article/download/11/1/98)
- Machuve et al. 2022, *Frontiers in AI*: [article](https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2022.733345/full) · datasets [Zenodo 5801834](https://zenodo.org/records/5801834), [Zenodo 4628934](https://zenodo.org/records/4628934)
- Thermal Newcastle / avian-influenza detection, *Animals* 2025: [PMC12024292](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12024292/)
- Hybrid chromaticity-morphological Newcastle detection, *Comput. Electron. Agric.* 2025: [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0168169925003540)
- PIO dataset, *Scientific Data* 2026: [article](https://www.nature.com/articles/s41597-026-07114-5) · [Zenodo 16686320](https://doi.org/10.5281/zenodo.16686320)
- Broiler-Net, arXiv 2401.12176: [abstract](https://arxiv.org/abs/2401.12176) · [code](https://github.com/TaherehZarratEhsan/Chicken-Behavior-Analysis)
- Poultry vocalisation dataset: [Mendeley zp4nf2dxbh](https://data.mendeley.com/datasets/zp4nf2dxbh/1) · [Data in Brief paper](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10477058/)
- Kashiha et al. 2013 / eYeNamic context: [KU Leuven](https://lirias.kuleuven.be/retrieve/546170)
- OM-YOLO open-mouth (panting) detection, *Animals* 2025: [MDPI](https://www.mdpi.com/2076-2615/15/18/2732)
- Behaviour indices vs THI, IJAI 2025: [article](https://ijai.iaescore.com/index.php/IJAI/article/view/26431)
- Heat-stress behaviour, Cascade R-CNN, *Agriculture* 2023: [DOAJ](https://doaj.org/article/02497defd21b46478299bec376cde3d2)
- Elmessery et al. 2023, *Agriculture* 13(8):1527: [MDPI](https://www.mdpi.com/2077-0472/13/8/1527)
- Faromatics ChickenBoy: [WATTPoultry](https://www.wattagnet.com/articles/35898-a-robot-that-watches-over-and-analyzes-broiler-houses)
- Ultralytics Raspberry Pi benchmark: [docs](https://docs.ultralytics.com/guides/raspberry-pi)
- Water intake as an early indicator: [Poultry Science Assoc. summary](https://www.poultryscience.org/viewdocument/broiler-water-use-update) · [Oxford ORA, optical flow vs water/mortality](https://ora.ox.ac.uk/objects/uuid:050d5b67-6b41-4ef1-be4a-ab5464a43519)
- Patents: [NZ325522A](https://patents.google.com/patent/NZ325522A/en) · [EP3616508A1](https://data.epo.org/gpi/EP3616508A1) · [US 5,924,924](https://patents.google.com/patent/US5924924)
- EU 2007/43/EC (mortality records, Annex III): [legislation.gov.uk](https://www.legislation.gov.uk/eudr/2007/43/annex/III?view=plain)

**Cited from knowledge, to verify:**
- ISA-18.2 / IEC 62682 and ISA-95 / IEC 62264 (standard titles are well established; cite the exact editions).
- WOAH listing of Newcastle disease and HPAI.
- The twice-daily inspection wording in 2007/43/EC.
