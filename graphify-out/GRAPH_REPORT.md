# Graph Report - tsyp  (2026-11-03)

## Corpus Check
- Corpus is ~39,257 words - fits in a single context window. You may not need a graph.

## Summary
- 908 nodes · 1212 edges · 66 communities (54 shown, 12 thin omitted)
- Extraction: 83% EXTRACTED · 16% INFERRED · 1% AMBIGUOUS · INFERRED: 191 edges (avg confidence: 0.85)
- Token cost: 1,019,742 input · 0 output

## Community Hubs (Navigation)
- YOLO Training Hyperparameters
- Poster v3 PDF Vision T&RH
- Poster v1 Power Continuity
- TSYP14 Poster Approach Comparison
- Poster v2 Behaviour Supervisor
- Poster v1 Preview Render
- Poster v2 Preview Render
- Phase1 Preview Heat Stress
- CV Feasibility Scripts
- Poster v3 Preview Render
- TSYP14 Poster Preview Render
- Problem Statement Evolution
- YOLO11n PIO Feasibility
- French Project Doc Standards
- Grid-Cut Power Bridge Components
- Prototype Control Loop Budget
- Grid-Cut Bottlenecks
- Prototype Hardware & App
- Poster Plan & Problem Framing
- CV Feasibility Dependencies
- Health Monitoring Proposal B
- Selected Alternative A4 Gaps
- Diagnose & Response Tiers
- Control Safety Principles
- Behaviour-in-the-Loop Supervision
- Video Timeseries Chart
- L0-L3 Control Architecture
- Climate Control Bottlenecks
- Mode A vs Mode C Test
- Disease Detection Literature
- Video Tracking & Build Plan
- Poster Timeseries Asset
- v1 Decision Matrix Alternatives
- THVI & Time-to-Critical
- Edge Supervisor & Alarms
- Heat Stress Vision Literature
- See-Diagnose-Act-Verify Loop
- Merged A+B Impact Model
- Immobile Flags Frame
- v2 Decision Matrix Alternatives
- v3 Decision Matrix & Patents
- PIO Dataset Config
- Prediction Frame 81300
- Prediction Frame 75057
- Demo Tracking Frame
- Lighting Event Robustness
- Proposal A Backup Power
- Panting Detection Literature
- Tunisian Heat-Stress Crisis
- IAS Challenge Fit
- Prediction Frame 39038
- Prediction Frame 96829
- Test 2025 Detections Asset
- Degraded Mode & Validation
- BS 5502-52 Standard
- US 5,924,924 Patent
- Broiler-Net 2024
- Campbell 2024 Trajectory
- Phase1 Score Estimate
- ASABE EP270.5 Ref
- St-Pierre 2003 Ref
- UT D257 Generators Ref
- EP3616508A1 Patent
- NZ325522A Patent
- Massari 2022 Ref
- US 4,986,469 Patent

## God Nodes (most connected - your core abstractions)
1. `Smart Poultry Guardian Poster v3 A1 (TSYP14 IAS Phase 1)` - 64 edges
2. `Smart Poultry Guardian TSYP14 Phase 1 Poster` - 42 edges
3. `Behaviour-in-the-loop Ventilation Against Heat Stress (Phase 1 Poster preview)` - 39 edges
4. `Smart Poultry Guardian Poster v2 A1 (behaviour-in-the-loop)` - 30 edges
5. `Régulation intelligente du climat d'un poulailler : notre idée et notre projet` - 29 edges
6. `Smart Poultry Guardian Poster A1 (v1, power-continuity focus)` - 26 edges
7. `Smart Poultry Guardian poster v3 preview` - 16 edges
8. `Approach C: Vision-in-the-loop T & RH control` - 14 edges
9. `Approach C: Behaviour-in-the-loop supervised control (selected, 3.65)` - 13 edges
10. `Smart Poultry Guardian Phase 1 Poster Preview (v1)` - 13 edges

## Surprising Connections (you probably didn't know these)
- `Zone Activity Index (Farneback optical flow)` --implements--> `Flock Activity and Distribution Index (Behavioural Thermal-Comfort Sensor)`  [INFERRED]
  cv-feasibility/README.md → overview.md
- `Raspberry Pi 5 YOLO11n Benchmark (~11 fps)` --conceptually_related_to--> `YOLO11n Fine-Tuned on PIO (yolo11n_pio_epoch2.pt)`  [INFERRED]
  anomaly-detection-plan.md → cv-feasibility/README.md
- `Chicken Anomaly Detection Plan` --references--> `CV Feasibility Test: Broiler Detection on a Laptop`  [EXTRACTED]
  anomaly-detection-plan.md → cv-feasibility/README.md
- `Naive 30-s Immobility Flag` --rationale_for--> `Statistical Process Control Baselines (EWMA/CUSUM, age/hour)`  [INFERRED]
  cv-feasibility/README.md → anomaly-detection-plan.md
- `PIO Dataset (Boniche et al., Scientific Data 2026)` --shares_data_with--> `YOLO11n Fine-Tuned on PIO (yolo11n_pio_epoch2.pt)`  [EXTRACTED]
  anomaly-detection-plan.md → cv-feasibility/README.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Closed-loop behaviour-driven climate control** — problem_behaviour_driven_climate_control, anomaly_detection_plan_detect_diagnose_act_verify_log, anomaly_detection_plan_response_matrix, overview_activity_distribution_index, anomaly_detection_plan_ai_proposes_controller_disposes [INFERRED 0.85]
- **CV sensing layer: detect, track, activity, immobility** — cv_feasibility_readme_yolo11n_pio_model, cv_feasibility_readme_bytetrack, cv_feasibility_readme_zone_activity_index, cv_feasibility_readme_immobility_flag, cv_feasibility_readme_video_test_pipeline [EXTRACTED 1.00]
- **Leakage-free evaluation discipline** — cv_feasibility_readme_leakage_free_validation, cv_feasibility_readme_dupcheck_script, cv_feasibility_results_near_duplicate_check_result, anomaly_detection_plan_zaghouan_collection_protocol [INFERRED 0.85]
- **v3 Vision-in-the-Loop Closed Loop** — poster_poster_v3_see_overhead_camera_yolo11n, poster_poster_v3_diagnose_indices_vs_baseline_zone_t_rh, poster_poster_v3_act_bounded_t_rh_actuation, poster_poster_v3_verify_with_the_same_camera, poster_poster_v3_l1_controller_esp32_plc [EXTRACTED 1.00]
- **v1 Grid-Cut Continuity Chain** — poster_poster_edge_controller_esp32, poster_poster_lifepo4_battery_bridge, poster_poster_interlocked_transfer_switch, poster_poster_petrol_genset, poster_poster_gsm_sms_call_escalation [EXTRACTED 1.00]
- **Poster Framing Evolution v1 -> v2 -> v3** — poster_poster_a4_proposed_hybrid_bridge, poster_poster_v2_a4_behaviour_in_the_loop_supervisory_layer, poster_poster_v3_a4_vision_in_the_loop_t_rh_control [INFERRED 0.85]
- **Sensors + camera -> stress score -> safety rules -> fan** — poster_régulation_intelligente_du_climat_d_un_poulailler_notre_idée_et_notre_projet_sht31, poster_régulation_intelligente_du_climat_d_un_poulailler_notre_idée_et_notre_projet_camera, poster_régulation_intelligente_du_climat_d_un_poulailler_notre_idée_et_notre_projet_stress_score, poster_régulation_intelligente_du_climat_d_un_poulailler_notre_idée_et_notre_projet_safety_rules, poster_régulation_intelligente_du_climat_d_un_poulailler_notre_idée_et_notre_projet_fan_12v [EXTRACTED 1.00]
- **TO-BE grid-cut response: sense -> edge controller -> bridge -> transfer -> notify** — poster_smart_poultry_guardian_poster_a1_sense_block, poster_smart_poultry_guardian_poster_a1_edge_controller, poster_smart_poultry_guardian_poster_a1_bridge_power, poster_smart_poultry_guardian_poster_a1_interlocked_transfer, poster_smart_poultry_guardian_poster_a1_notify_sms [EXTRACTED 1.00]
- **ISA-95 L0-L3 supervisory hierarchy** — poster_smart_poultry_guardian_poster_v2_a1_field_layer, poster_smart_poultry_guardian_poster_v2_a1_deterministic_controller, poster_smart_poultry_guardian_poster_v2_a1_edge_supervisor, poster_smart_poultry_guardian_poster_v2_a1_farm_l3 [EXTRACTED 1.00]
- **See-Diagnose-Act-Verify closed loop** — poster_smart_poultry_guardian_poster_v3_a1_see_stage, poster_smart_poultry_guardian_poster_v3_a1_diagnose_stage, poster_smart_poultry_guardian_poster_v3_a1_act_stage, poster_smart_poultry_guardian_poster_v3_a1_verify_stage, poster_smart_poultry_guardian_poster_v3_a1_l1_controller [EXTRACTED 1.00]
- **TO-BE integration: camera, edge PC, probes, fan current, ESP32/PLC relays** — poster_smart_poultry_guardian_tsyp14_poster_to_be_concept, poster_smart_poultry_guardian_tsyp14_poster_edge_pc, poster_smart_poultry_guardian_tsyp14_poster_th_probes, poster_smart_poultry_guardian_tsyp14_poster_fan_current, poster_smart_poultry_guardian_tsyp14_poster_esp32_plc_relays [EXTRACTED 1.00]
- **L0-L3 architecture: sensors, AI supervisor, deterministic controller, mobile app** — poster_tsyp14_ias_phase1_poster_preview_sht31_dht22, poster_tsyp14_ias_phase1_poster_preview_camera_1m, poster_tsyp14_ias_phase1_poster_preview_ai_supervisor_l2, poster_tsyp14_ias_phase1_poster_preview_deterministic_controller_l1, poster_tsyp14_ias_phase1_poster_preview_mobile_app_l3, poster_tsyp14_ias_phase1_poster_preview_fans_12v [EXTRACTED 1.00]
- **Camera feed -> detection -> tracking -> immobility flag** — cv_feasibility_results_video_test_demo_frame_camera_01, cv_feasibility_results_video_test_demo_frame_chicken_detection, cv_feasibility_results_video_test_demo_frame_multi_object_tracking, cv_feasibility_results_video_test_demo_frame_immobile_bird_flag [INFERRED 0.85]
- **Lighting-robustness video test** — cv_feasibility_results_video_test_lighting_event_frames_image, cv_feasibility_results_video_test_lighting_event_frames_lighting_change_event, cv_feasibility_results_video_test_lighting_event_frames_activity_index, cv_feasibility_results_video_test_lighting_event_frames_chicken_detection [INFERRED 0.75]
- **Detection-tracking-activity-immobility pipeline** — cv_feasibility_results_video_test_timeseries_yolo11n, cv_feasibility_results_video_test_timeseries_bytetrack, cv_feasibility_results_video_test_timeseries_zone_activity, cv_feasibility_results_video_test_timeseries_immobile_flags [INFERRED 0.85]
- **Co-occurring disturbance signature across all three panels** — cv_feasibility_results_video_test_timeseries_transient_disturbance, cv_feasibility_results_video_test_timeseries_bird_count, cv_feasibility_results_video_test_timeseries_zone_activity, cv_feasibility_results_video_test_timeseries_immobile_flags [EXTRACTED 1.00]
- **Vision-in-the-loop control chain (camera, probes, relays)** — poster_smart_poultry_guardian_tsyp14_poster_preview_camera_edge_pc, poster_smart_poultry_guardian_tsyp14_poster_preview_yolo11n_detector, poster_smart_poultry_guardian_tsyp14_poster_preview_t_rh_probes, poster_smart_poultry_guardian_tsyp14_poster_preview_esp32_plc_relays [INFERRED 0.85]
- **AS-IS bottlenecks B1-B4 removed by Approach C** — poster_smart_poultry_guardian_tsyp14_poster_preview_bottleneck_b1, poster_smart_poultry_guardian_tsyp14_poster_preview_bottleneck_b2, poster_smart_poultry_guardian_tsyp14_poster_preview_bottleneck_b3, poster_smart_poultry_guardian_tsyp14_poster_preview_bottleneck_b4, poster_smart_poultry_guardian_tsyp14_poster_preview_approach_c [EXTRACTED 1.00]
- **Three solution approaches compared** — poster_smart_poultry_guardian_tsyp14_poster_preview_approach_a, poster_smart_poultry_guardian_tsyp14_poster_preview_approach_b, poster_smart_poultry_guardian_tsyp14_poster_preview_approach_c, poster_smart_poultry_guardian_tsyp14_poster_preview_comparative_analysis [EXTRACTED 1.00]
- **Detection + tracking + zone activity + immobility pipeline** — poster_assets_video_timeseries_yolo11n, poster_assets_video_timeseries_bytetrack, poster_assets_video_timeseries_bird_count, poster_assets_video_timeseries_zone_activity, poster_assets_video_timeseries_immobile_flags [EXTRACTED 1.00]
- **TO-BE sense-decide-act-bridge-notify architecture** — poster_poster_preview_sense_layer, poster_poster_preview_edge_controller, poster_poster_preview_act_layer, poster_poster_preview_bridge_power, poster_poster_preview_notify [EXTRACTED 1.00]
- **Edge controller software modules** — poster_poster_preview_failsafe_rule_engine, poster_poster_preview_time_to_critical_model, poster_poster_preview_load_priority_manager, poster_poster_preview_event_loss_logger [EXTRACTED 1.00]
- **Grid cut to mass mortality failure chain** — poster_poster_preview_steg_load_shedding, poster_poster_preview_petrol_genset, poster_poster_preview_heat_stress, poster_poster_preview_bottlenecks [INFERRED 0.85]
- **TO-BE L0-L3 control hierarchy** — poster_poster_v2_preview_l0_field, poster_poster_v2_preview_l1_controller, poster_poster_v2_preview_l2_edge_supervisor, poster_poster_v2_preview_l3_dashboard [EXTRACTED 1.00]
- **Gap and comparative analysis lead to selecting A4** — poster_poster_v2_preview_gap, poster_poster_v2_preview_solution_exploration, poster_poster_v2_preview_comparative_analysis, poster_poster_v2_preview_a4 [INFERRED 0.85]
- **Closed loop See-Diagnose-Act-Verify** — poster_poster_v3_preview_see_camera, poster_poster_v3_preview_diagnose, poster_poster_v3_preview_act, poster_poster_v3_preview_verify, poster_poster_v3_preview_l1_controller [EXTRACTED 1.00]
- **AS-IS bottlenecks B1-B5** — poster_poster_v3_preview_b1_controller_blind, poster_poster_v3_preview_b2_humidity_not_in_loop, poster_poster_v3_preview_b3_behaviour_by_hand, poster_poster_v3_preview_b4_diagnosis_guesswork, poster_poster_v3_preview_b5_no_verification [EXTRACTED 1.00]
- **Standards bounding the design** — poster_poster_v3_preview_eu_dir_2007_43, poster_poster_v3_preview_eu_dir_98_58, poster_poster_v3_preview_isa_18_2, poster_poster_v3_preview_isa_95 [INFERRED 0.85]

## Communities (66 total, 12 thin omitted)

### Community 0 - "YOLO Training Hyperparameters"
Cohesion: 0.02
Nodes (106): agnostic_nms, amp, augment, auto_augment, batch, bgr, box, cache (+98 more)

### Community 1 - "Poster v3 PDF Vision T&RH"
Cohesion: 0.06
Nodes (65): A0 Thermostat on T + walk-throughs (AS-IS), score 3.15, A2 Commercial camera monitoring, score 2.35, A3 Dense T/RH probe grid + THVI heat-stress index, score 3.30, A4 Vision-in-the-loop T&RH control (selected, score 3.90), ACT on T&RH: AI proposes, L1 disposes, Activity index via optical flow, immobility per zone, bird count, AS-IS swimlane process map of house climate control, B1 Controller blind to the birds (+57 more)

### Community 2 - "Poster v1 Power Continuity"
Cohesion: 0.06
Nodes (43): A0 AS-IS manual petrol genset, A1 Industrial AMF panel + ATS + diesel standby, A2 Battery/UPS for full house load, A3 Passive fail-safe ventilation, A4 Proposed hybrid (battery bridge + genset auto-start + load allocation + SMS), AS-IS process map: grid cut on small/medium farm, ASABE EP270.5 / EP282.2, Bottlenecks B1-B5 (detection latency, travel, manual start, no supervision, no data) (+35 more)

### Community 3 - "TSYP14 Poster Approach Comparison"
Cohesion: 0.07
Nodes (43): A1 Integrated climate controller with T+RH curves, score 2.55, Approach A: Integrated T&RH climate controller (score 3.35), Approach B: Camera monitoring with farmer alerts (score 3.05), Approach C: Vision-in-the-loop T&RH control (selected, 4.15/5), B1 Controller blind to the birds, B2 Humidity not in the loop, B3 Behaviour checked by hand, B4 Cause guessed, fix not verified (+35 more)

### Community 4 - "Poster v2 Behaviour Supervisor"
Cohesion: 0.05
Nodes (41): Mode C: temperature + behaviour (panting, huddling, agitation), Patent US 10,321,665 (closest prior art to mode C), Partner farm الفيرمة, Zaghouan, Adebayo et al. 2023 — poultry vocalisation dataset, Alarm manager (ISA-18.2), A4 Behaviour-in-the-loop supervisory layer (selected, 3.85), AS-IS process map: how deviations are handled today, Bottlenecks B1-B5 (sampling interval, no cause disambiguation, sensor-only control, manual response, no evidence) (+33 more)

### Community 5 - "Poster v1 Preview Render"
Cohesion: 0.07
Nodes (41): A4 Proposed hybrid: battery(+PV) bridge on priority fans + genset auto-start + SMS, ACT: interlocked transfer, fan priority groups, genset start/stop relay, pad pump, AS-IS process mapping: grid cut on small/medium farm (swimlanes), Bottlenecks B1-B5 (detection latency, travel, manual start, no supervision, no data), BRIDGE POWER: LiFePO4 battery + inverter (+ optional PV), Edge controller (ESP32, works offline), Event & loss logger, Fail-safe rule engine (+33 more)

### Community 6 - "Poster v2 Preview Render"
Cohesion: 0.07
Nodes (40): A4: Behaviour-in-the-loop supervisory layer (selected), AI proposes, L1 disposes principle, Section 2: AS-IS process mapping (swimlanes: Flock, Equipment & climate, Thermostat, Farmer, Vet & records), Authors: Rana Touati, Ala Jouili, [Member 3], [Member 4]; IEEE IAS Chapter SUP'COM, Behaviour-in-the-loop anomaly detection and response, Bottlenecks B1-B5: sampling interval, no cause disambiguation, sensor-only control, manual response, no evidence, Real CCTV stream analysis: count, zone activity, immobility flags (YOLO11n + ByteTrack), Climate regulation (temperature / humidity / ventilation) (+32 more)

### Community 7 - "Phase1 Preview Heat Stress"
Cohesion: 0.08
Nodes (40): AI supervisor (L2): vision, fusion, bounded set-point proposal, Approach A: Age-curve climate control, sensors only (score 3.75), Approach B: Camera-only behaviour monitoring (score 3.10), Approach C: Behaviour-in-the-loop supervised control (selected, 3.65), B1 Flock signs unseen between visits, no night coverage, B2 Thermostat reads air only, fixed threshold, B3 Centralised manual decision and action, B4 Power/water cuts found late; no event log (+32 more)

### Community 8 - "CV Feasibility Scripts"
Cohesion: 0.10
Nodes (14): dupcheck.py (near-duplicate check), Leakage-Free Validation Subset, Zero-Shot COCO Baseline (0.1% birds found), Zone Activity Index (Farneback optical flow), Activity Index Speed Results (480px 41 fps, 960px 7 fps), Evaluation Log (mAP50 0.882 / clean 0.888, count MAPE 19.1%), Near-Duplicate Check (15% val within Hamming 10), dhash() (+6 more)

### Community 9 - "Poster v3 Preview Render"
Cohesion: 0.08
Nodes (36): Smart Poultry Guardian poster v3 preview, A3 Dense T/RH probe grid + THVI, A4 Vision-in-the-loop T & RH control (selected), ACT on temperature & humidity: AI proposes, L1 disposes, AS-IS process mapping of house climate control, B1 Controller blind to the birds, B2 Humidity not in the loop, B3 Behaviour sampled by hand (+28 more)

### Community 10 - "TSYP14 Poster Preview Render"
Cohesion: 0.11
Nodes (29): Approach A: Integrated T & RH climate controller (THVI, PLC), Approach B: Camera monitoring with farmer SMS alerts, Approach C: Vision-in-the-loop T & RH control, AS-IS swimlane process map (house climate, controller, flock, farmer), Baseline indicators: 74% of year indoor T optimal; 2 inspections/day, B1: controller blind to birds (one T probe, fixed setpoint), B2: humidity not in the loop, B3: behaviour checked by hand 2-3 rounds/day, none at night (+21 more)

### Community 11 - "Problem Statement Evolution"
Cohesion: 0.12
Nodes (14): IEEE Std 446 Orange Book, Malone Catastrophic Mortality Plan, Smart Poultry Guardian, STEG Load-Shedding, Summer 2026 Tunisian Poultry Crisis, Deviation Sources (Environment, Equipment, Health), Summer 2026 Tunisian Poultry Crisis, Time-to-Damage vs Walk-Through Detection (+6 more)

### Community 12 - "YOLO11n PIO Feasibility"
Cohesion: 0.13
Nodes (10): 1.2-1.6x Real-Time Throughput, Counting Error 19%, EWMA Age/Hour Baselines, mAP50 0.88, Off-the-Shelf Model 0.1% Recall, PIO Dataset, YOLO11n Feasibility Test, mAP50 0.88 (+2 more)

### Community 13 - "French Project Doc Standards"
Cohesion: 0.14
Nodes (14): ASABE EP270.5, ASABE EP282.2, Big Dutchman Vento III controller, Directive 2007/43/CE, Régulation intelligente du climat d'un poulailler : notre idée et notre projet, El Melki et al. 2024 — climate change impact on broilers, northern Tunisia, Extensions: activity drop, walking difficulty, feeding behaviour, disease signs (not validated), ISO 13849-1 / IEC 60364 (+6 more)

### Community 14 - "Grid-Cut Power Bridge Components"
Cohesion: 0.15
Nodes (13): Edge Controller ESP32, EU Directive 98/58/EC, Event and Loss Logger, Fail-Safe Rule Engine, GSM SMS Call Escalation, IEC 60947-6-1 / ISO 8528 / IEC 62040-3, Interlocked Transfer Switch, Lara and Rostagno 2013 (+5 more)

### Community 15 - "Prototype Control Loop Budget"
Cohesion: 0.23
Nodes (12): Prototype budget 495-615 TND, Camera ~1 m above pen (5 MP, 32 TND), DHT22 sensor (prototype, 15-25 TND), ESP32 (sensors + control variant), Journal des événements et alertes, KPI: simulated power-cut detection (upper bound ~3/n), Power-cut alert module (battery + mobile connection), Raspberry Pi 4 2GB (338 TND, 55-68% of budget) (+4 more)

### Community 16 - "Grid-Cut Bottlenecks"
Cohesion: 0.20
Nodes (11): AS-IS Grid Cut Swimlane, Bottleneck B1 Detection Latency, Bottleneck B2 Travel and Diagnosis, Bottleneck B4 No Genset Supervision, Bottleneck B5 No Loss Data, GIPAC Loss Declaration, Impact and Roadmap v1, KPI Airflow Gap < 1 s (+3 more)

### Community 17 - "Prototype Hardware & App"
Cohesion: 0.18
Nodes (11): 12 V extraction fans (1-2), IEC 62443 (cybersecurity), Internet des objets brick (T/RH sensors + fan controller by age), Mode manuel prioritaire, Application mobile (real-time, alerts, history, manual takeover), Prototype: 5 chicks, 2 weeks, partner farm Zaghouan (الفيرمة), Relay or MOSFET fan driver, SHT31 temperature/humidity sensor (preferred) (+3 more)

### Community 18 - "Poster Plan & Problem Framing"
Cohesion: 0.20
Nodes (10): Alternatives A0-A4, Three-Timescale Detection-Latency Problem, KPI Set (latency, precision/recall, false alarms/hour, energy), Patents NZ325522A / EP3616508A1 / US 5,924,924, Poster Plan (sections 1-8), EU Directive 98/58/EC, Malone, U. Delaware catastrophic mortality plan, Smart-Poultry-Guardian Poster A1 (+2 more)

### Community 19 - "CV Feasibility Dependencies"
Cohesion: 0.29
Nodes (10): PIO Dataset (Boniche et al., Scientific Data 2026), Raspberry Pi 5 YOLO11n Benchmark (~11 fps), CV Feasibility Test: Broiler Detection on a Laptop, CV Feasibility Limitations, train_pio.py (fine-tune with GPU temperature guard), YOLO11n Fine-Tuned on PIO (yolo11n_pio_epoch2.pt), CV Feasibility Python Dependencies, numpy==2.2.6 pin (+2 more)

### Community 20 - "Health Monitoring Proposal B"
Cohesion: 0.22
Nodes (10): Zaghouan Data Collection Protocol, Aviagen Arbor Acres Broiler Management Handbook, Carpentier et al. 2019 (sound-based sneeze detection), Fancom eYeNamic, Merged Farm Checklist, Kashiha et al. 2013 (KU Leuven activity/distribution early warning), Liu et al. 2021 (dead-chicken YOLOv4), Proposal B: Poultry Health Monitoring (Ala Jouili) (+2 more)

### Community 21 - "Selected Alternative A4 Gaps"
Cohesion: 0.20
Nodes (7): A4 Proposed Hybrid Bridge, Industrial Climate Controllers (Munters, Fancom, SKOV), A4 Behaviour-in-the-Loop Supervisory Layer, Fancom eYeNamic, Kashiha et al 2013 Early Warning Vision, Fancom eYeNamic, Kashiha et al 2013 Early Warning Vision

### Community 22 - "Diagnose & Response Tiers"
Cohesion: 0.22
Nodes (10): LiFePO4 Battery Bridge, TO-BE Grid Cut Sequence, AUTO/SEMI/HUMAN Response Tiers, Battery Bridge / Generator, Cause Classifier (Rules First), WOAH-Listed Diseases, AUTO/SEMI/HUMAN Response Tiers, Bench House Replay Loop (+2 more)

### Community 23 - "Control Safety Principles"
Cohesion: 0.22
Nodes (7): L0-L3 Control Hierarchy (ISA-95), OM-YOLO open-mouth panting detection (Animals 2025), Response Matrix (rows 1-7), Three Loops: Comfort, Equipment, Health, WOAH Notifiable Diseases (Newcastle, HPAI), Instant Battery Bridge for Priority Fans, Fan-State Feedback via Current Sensing

### Community 24 - "Behaviour-in-the-Loop Supervision"
Cohesion: 0.25
Nodes (6): Detect-Diagnose-Act-Verify-Log Pipeline, Faromatics ChickenBoy Robot, IJAI 2025 Behaviour Indices vs THI, ISA-18.2 / IEC 62682 Alarm Management, Root-Cause Disambiguation (environment/equipment/health), Image-Quality Gate / Lighting-Event Alarm Suppression

### Community 25 - "Video Timeseries Chart"
Cohesion: 0.33
Nodes (9): Bird count (detections vs tracked, ~225-275 birds), ByteTrack tracker, Video test timeseries chart (PIO CCTV stream: detection + tracking + zone activity + immobility), Immobile bird flags, ~30 s immobility window warm-up, PIO CCTV stream (data source), Transient disturbance events (~104 s and ~110-112 s), YOLO11n detector (+1 more)

### Community 26 - "L0-L3 Control Architecture"
Cohesion: 0.28
Nodes (7): Deterministic Controller ESP32/PLC, ISA-95 / IEC 62264, L0-L3 Architecture, ACT: Bounded T & RH Actuation, EU Directive 2007/43/EC, ISA-95 / IEC 62264, L1 Controller ESP32/PLC

### Community 27 - "Climate Control Bottlenecks"
Cohesion: 0.28
Nodes (9): AS-IS Deviation Handling Swimlane, Bottleneck B1 Sampling Interval, Bottleneck B2 No Cause Disambiguation, Bottleneck B3 Sensor-Only Control, AS-IS Climate Control Swimlane, Bottleneck B1 Controller Blind to Birds, Bottleneck B3 Behaviour Sampled by Hand, Bottleneck B4 Diagnosis by Guesswork (+1 more)

### Community 28 - "Mode A vs Mode C Test"
Cohesion: 0.22
Nodes (8): Age-based target temperature table (Aviagen 2007 / Kenchic), KPI: detection latency (well below 2-6 h), KPI: false/missed alerts (C fewer than A), KPI: time in target range (C not inferior to A), Mode A: temperature only (age target temperature + THI), Independent reference thermometer, Metric: THI max > 30.6 linked to high mortality, Vale et al. 2010 — heat waves and broiler mortality

### Community 29 - "Disease Detection Literature"
Cohesion: 0.25
Nodes (8): Broiler-Net (Ehsan & Mohtavipour 2024), Campbell et al. 2024 (trajectory activity monitoring), Machuve et al. 2022 (faecal photo classification), ML Newcastle Disease Detection Paper (ResearchGate 415634157), Sambo et al. 2025 Review (Poultry Disease Detection ML), Thermal Newcastle/AI Detection, Animals 2025, Umar et al. 2026 (explainable SVM faecal images), Poultry Vocalisation Signal Dataset (Adebayo 2023)

### Community 30 - "Video Tracking & Build Plan"
Cohesion: 0.25
Nodes (8): Build Plan Nov-Dec, Shadow Mode Commissioning, Statistical Process Control Baselines (EWMA/CUSUM, age/hour), ByteTrack Multi-Object Tracking, Individual Identity Tracking Weakness, Naive 30-s Immobility Flag, Real-Time CCTV Video Test Pipeline (video_test.py), Bench Scale-Model House PoC

### Community 31 - "Poster Timeseries Asset"
Cohesion: 0.39
Nodes (8): Bird count (detections vs tracked), ByteTrack tracker, Disturbance/glitch event at ~104 s and ~110-112 s, video_timeseries.png - PIO CCTV stream time-series (detection, tracking, zone activity, immobility), Immobile flags (immobile bird count), PIO CCTV stream, YOLO11n detector, Zone activity (optical flow px), zones 1-3

### Community 32 - "v1 Decision Matrix Alternatives"
Cohesion: 0.25
Nodes (8): A1 Industrial AMF Panel + ATS + Diesel Standby, A2 Full-House Battery/UPS, A3 Passive Fail-Safe Ventilation, Bottleneck B3 Manual Start and Changeover, MSU IS1952 Backup Generator Reliability, Bottleneck B4 Manual Response, Ventilation Failure Patents (US 4,428,278, 5,205,785, 5,325,813), Weighted Decision Matrix v1

### Community 33 - "THVI & Time-to-Critical"
Cohesion: 0.29
Nodes (8): House Heat Balance Equation, Tao and Xin 2003, THVI Temperature-Humidity-Velocity Index, Time-to-Critical Model, Time-to-Critical t_crit, Bottleneck B2 Humidity Not in the Loop, Tao and Xin 2003, THVI Temperature-Humidity-Velocity Index

### Community 34 - "Edge Supervisor & Alarms"
Cohesion: 0.25
Nodes (6): Liu et al 2021 Dead Chicken Detection YOLOv4, Alarm Manager, Edge Supervisor, ISA-18.2 / IEC 62682 Alarm Management, Vision Detect and Track, ISA-18.2 / IEC 62682 Alarm Management

### Community 35 - "Heat Stress Vision Literature"
Cohesion: 0.25
Nodes (8): Agung et al 2025 Heat Stress Vision, OM-YOLO Panting Detection 2025, Agung et al 2025 Heat Stress Vision, Aviagen Arbor Acres Hot Weather Bulletin 2016, Behaviour Readings (Huddled / Even / Walls), Equal-Comfort Temperature vs RH Chart, OM-YOLO Panting Detection 2025, SEE: Overhead Camera + YOLO11n

### Community 36 - "See-Diagnose-Act-Verify Loop"
Cohesion: 0.29
Nodes (5): KPIs and Roadmap v2, Shadow Mode Validation, Smart Poultry Guardian, Zaghouan Field Partner Farm, Smart Poultry Guardian

### Community 37 - "Merged A+B Impact Model"
Cohesion: 0.33
Nodes (7): Flock Activity and Distribution Index (Behavioural Thermal-Comfort Sensor), Impact Formulas (Avoided Loss, Payback), Merged A+B Project, Merged MoSCoW Scope, Tao & Xin 2003 (THVI), Time-to-Critical Model, Quantified Impact Risk (20 pts)

### Community 38 - "Immobile Flags Frame"
Cohesion: 0.38
Nodes (7): Bird count overlay (birds=253), Per-bird bounding-box detection, Camera 01 (overhead poultry-house CCTV), Video frame: immobile bird flags (t=89.2s, birds=253, immobile=154), Immobility flag (red box), Multi-object tracking over video, Smart Poultry Guardian

### Community 39 - "v2 Decision Matrix Alternatives"
Cohesion: 0.29
Nodes (7): A2 Commercial Camera or Robot, A3 Disease Classifiers on Samples, Adebayo et al 2023 Vocalisation Dataset, Faromatics ChickenBoy, Machuve et al 2022 Disease Diagnostics, Thermal Imaging Avian Influenza / Newcastle 2025, Weighted Decision Matrix v2

### Community 40 - "v3 Decision Matrix & Patents"
Cohesion: 0.33
Nodes (6): A3 Dense T/RH Probe Grid + THVI, A4 Vision-in-the-Loop T & RH Control, US 10,321,665 B2 Sound-Driven Ventilation, US 11,744,223 B2 Camera-Steered Air Outlets, Weighted Decision Matrix v3, Zhou et al 2025 Panting-Driven Ventilation Layer Houses

### Community 41 - "PIO Dataset Config"
Cohesion: 0.33
Nodes (5): names, nc, path, train, val

### Community 42 - "Prediction Frame 81300"
Cohesion: 0.40
Nodes (6): Camera 01 (house D02), Chicken bounding-box detection, High-density broiler flock (crowding), Prediction frame: D02 2025-01-24 frame 81300 (test2025), Overlapping/duplicate boxes in dense clusters, test2025 split

### Community 43 - "Prediction Frame 75057"
Cohesion: 0.47
Nodes (6): Camera 01 (overhead poultry house camera), Chicken detection (bounding boxes), Duplicate / overlapping detections in dense regions, Flock density / edge clustering, Prediction frame pred_5 (2025 D02, frame 75057), Test 2025 split (D02)

### Community 44 - "Demo Tracking Frame"
Cohesion: 0.60
Nodes (6): Bird count (birds=253), Camera 01 poultry-house CCTV feed, Chicken bounding-box detection, demo_frame.jpg - video tracking test frame (t=89.2s, 253 birds, 154 immobile), Immobile bird flag (immobile=154, red boxes), Multi-object tracking over video

### Community 45 - "Lighting Event Robustness"
Cohesion: 0.40
Nodes (6): Activity index robustness to lighting, Broiler flock on litter with feeders and drinker lines, Camera 01 (overhead CCTV feed), Chicken detection under exposure change, Lighting Event Frames (2x2 video test grid), Sudden lighting change / overexposure event

### Community 46 - "Proposal A Backup Power"
Cohesion: 0.33
Nodes (6): AMF Panels / ATS / UPS (Existing Backup Power), Generator Auto-Start and V/f Verification, IEC 60947-6-1 Interlocked Transfer, IEEE Std 446, Proposal A: Smart Poultry Guardian (Rana Touati), STEG (Tunisian utility) load-shedding schedule

### Community 47 - "Panting Detection Literature"
Cohesion: 0.33
Nodes (6): Agung et al. 2025 — broiler heat stress via computer vision, Guo et al. 2026 — dynamic calibration of broiler apparent temperature via panting rate, Ma et al. 2025 — OM-YOLO open-mouth respiration detection, Vision par ordinateur brick (behaviour analysis), Estimating broiler heat stress via CV (IAES 2025), OM-YOLO open-mouth panting detection (Animals 2025)

### Community 48 - "Tunisian Heat-Stress Crisis"
Cohesion: 0.33
Nodes (5): Business News, 22 July 2026, La Presse de Tunisie, 7 Sept 2026, Metric: ~13% national production lost (2,100 t) by 22 July 2026, Vale et al. 2008 — data mining broiler mortality heat wave, Webdo, 4 Sept 2026

### Community 49 - "IAS Challenge Fit"
Cohesion: 0.50
Nodes (5): Chicken Anomaly Detection Plan, Poultry Project Fit Analysis for TSYP14 IAS Challenge, IAS Challenge TSYP14 Specification, Mandatory Methodology (Problem to Impact), Problem: Chicken Anomalies Drive Climate Correction

### Community 50 - "Prediction Frame 39038"
Cohesion: 0.40
Nodes (5): Camera 01 (overhead poultry-house CCTV), Chicken bounding-box detection, Duplicate/overlapping boxes in dense clusters, Prediction frame: 2025 D02 frame39038 (test split), Test 2025 split

### Community 51 - "Prediction Frame 96829"
Cohesion: 0.50
Nodes (5): Camera 01 (house D02 overhead camera), Chicken bounding-box detection, Crowding / occlusion failure mode (duplicate and missed boxes), Prediction frame 5: D02 2025-01-24 frame96829 (dense broiler detection), Test 2025 split

### Community 52 - "Test 2025 Detections Asset"
Cohesion: 0.50
Nodes (5): Camera 01 (overhead CCTV), Chicken Bounding-Box Detection, High Flock Density / Crowding, Detections on 2025 Test Frame (Camera 01), 2025 Test Set

### Community 53 - "Degraded Mode & Validation"
Cohesion: 0.50
Nodes (3): Ammonia sensor (future, to disambiguate air-quality panting), Thermostat de secours (takes over on failure), Validation calendar: 4 phases, 3 gates

## Ambiguous Edges - Review These
- `Prediction frame: 2025 D02 frame39038 (test split)` → `Duplicate/overlapping boxes in dense clusters`  [AMBIGUOUS]
  cv-feasibility/results/predictions_test2025/pred_5_2025_D02_20250124075509_frame39038.jpg · relation: references
- `Prediction frame: D02 2025-01-24 frame 81300 (test2025)` → `Overlapping/duplicate boxes in dense clusters`  [AMBIGUOUS]
  cv-feasibility/results/predictions_test2025/pred_5_2025_D02_20250124212959_frame81300.jpg · relation: references
- `Prediction frame pred_5 (2025 D02, frame 75057)` → `Duplicate / overlapping detections in dense regions`  [AMBIGUOUS]
  cv-feasibility/results/predictions_test2025/pred_5_2025_D02_20250125194702_frame75057.jpg · relation: references
- `Sudden lighting change / overexposure event` → `Camera 01 (overhead CCTV feed)`  [AMBIGUOUS]
  cv-feasibility/results/video_test/lighting_event_frames.jpg · relation: conceptually_related_to
- `Zone activity index (optical flow px, zones 1-3)` → `Transient disturbance events (~104 s and ~110-112 s)`  [AMBIGUOUS]
  cv-feasibility/results/video_test/timeseries.png · relation: conceptually_related_to
- `ISA-18.2 / IEC 62682 alarm management` → `TO-BE concept: detect -> diagnose -> bounded act -> camera verify, else alarm`  [AMBIGUOUS]
  poster/Smart-Poultry-Guardian_TSYP14_Poster_preview.png · relation: conceptually_related_to
- `Immobility flag (red box)` → `Bird count overlay (birds=253)`  [AMBIGUOUS]
  poster/assets/video_immobile_flags.jpg · relation: conceptually_related_to
- `Bird count (detections vs tracked)` → `Disturbance/glitch event at ~104 s and ~110-112 s`  [AMBIGUOUS]
  poster/assets/video_timeseries.png · relation: conceptually_related_to
- `Zone activity (optical flow px), zones 1-3` → `Disturbance/glitch event at ~104 s and ~110-112 s`  [AMBIGUOUS]
  poster/assets/video_timeseries.png · relation: conceptually_related_to
- `Smart Poultry Guardian` → `YOLOv4 dead-chicken detection (Liu et al. 2021) - vision optional Phase 3`  [AMBIGUOUS]
  poster/poster_preview.png · relation: conceptually_related_to
- `Field partner: broiler farm, Zaghouan (asterisked - planned visit)` → `Validation plan: Done / Phase 2 (Zaghouan baseline, replay bench) / Phase 3 (shadow mode)`  [AMBIGUOUS]
  poster/poster_v2_preview.png · relation: references
- `Smart Poultry Guardian poster v3 preview` → `Field partner: broiler farm, Zaghouan`  [AMBIGUOUS]
  poster/poster_v3_preview.png · relation: references

## Knowledge Gaps
- **239 isolated node(s):** `Phase 1 Score Estimate (20-22/25)`, `Patent US 11,744,223 B2`, `Quantified Impact Risk (20 pts)`, `Quick Wins Before 30 Oct`, `Mandatory Methodology (Problem to Impact)` (+234 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 364 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **12 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Smart Poultry Guardian Poster v2 A1 (behaviour-in-the-loop)` connect `Poster v2 Behaviour Supervisor` to `Poster v1 Power Continuity`, `Panting Detection Literature`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **What connects `Phase 1 Score Estimate (20-22/25)`, `Patent US 11,744,223 B2`, `Quantified Impact Risk (20 pts)` to the rest of the system?**
  _239 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `YOLO Training Hyperparameters` be split into smaller, more focused modules?**
  _Cohesion score 0.018691588785046728 - nodes in this community are weakly interconnected._
- **Why does `Smart Poultry Guardian Poster v3 A1 (TSYP14 IAS Phase 1)` connect `Poster v3 PDF Vision T&RH` to `TSYP14 Poster Approach Comparison`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Should `Poster v3 PDF Vision T&RH` be split into smaller, more focused modules?**
  _Cohesion score 0.05673076923076923 - nodes in this community are weakly interconnected._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `Prediction frame: 2025 D02 frame39038 (test split)` and `Duplicate/overlapping boxes in dense clusters`?**
  _Edge tagged AMBIGUOUS (relation: references) - confidence is low._
- **What is the exact relationship between `Prediction frame: D02 2025-01-24 frame 81300 (test2025)` and `Overlapping/duplicate boxes in dense clusters`?**
  _Edge tagged AMBIGUOUS (relation: references) - confidence is low._