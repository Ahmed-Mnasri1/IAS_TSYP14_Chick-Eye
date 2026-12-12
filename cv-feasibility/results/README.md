# Vision results: what each folder holds

Every number in the vision part of the reports comes from a file in this folder. Folders are named
after the run that produced them; `_cooled` means the Raspberry Pi 4B had heatsinks and a fan.
Experiments on the control side (E1–E7) are in [`experiments/results/`](../../experiments/results/).

## Reports at the top of this folder

| File | What it is |
|---|---|
| [`behaviour_v1_report.md`](behaviour_v1_report.md) | Behaviour model: teacher, distilled student, AP per class |
| [`pi4_cooled_report.md`](pi4_cooled_report.md) · [`pi4_cooled_rerun_report.md`](pi4_cooled_rerun_report.md) | Pi 4 speed with cooling; the 8.9 h unattended run |
| [`multicam-fusion-mvbrotrack.md`](multicam-fusion-mvbrotrack.md) | Four cameras fused into one floor map |
| [`latest_replay_report.md`](latest_replay_report.md) | Latest live replay on the Pi |
| `eval_results.json` · `eval_log.txt` · `near_duplicate_check.txt` | First detector's evaluation and the near-duplicate check |
| `training_args.yaml` · `training_epochs.csv` · `training_log_summary.txt` | First detector's training run |
| `activity_index_speed.txt` | Speed of the activity index |

## Detector training and accuracy

| Folder | What it holds |
|---|---|
| `colab_30ep/` | 30-epoch YOLO11n / YOLO11s training on PIO, tracking demo |
| `multisource/` | Retraining on three datasets: before/after frames, confidence threshold |
| `bigbroiler_unseen/` | Big Broiler clips never seen in training, overhead and angled |
| `predictions_test2025/` | Detections on PIO "Test 2025" frames |

## Behaviour and panting models

| Folder | What it holds |
|---|---|
| `behaviour_v1/` · `behaviour_v1_no3/` | 10-behaviour student: AP per class, confusion matrix, test scores |
| `panting_v2/` · `panting_v3/` · `panting_v3b_strongaug/` · `panting_v3s/` | Panting model versions; `panting_v3/README.md` compares them and the INT8 check |

## Raspberry Pi 4 benchmarks

| Folder | What it holds |
|---|---|
| `pi4_benchmark/` · `pi4_benchmark_cooled/` | fps at 640 / 480 / 320 px, fanless and cooled |
| `pi4_stage_timing/` · `pi4_stage_timing_cooled/` | Time per stage: decode, inference, tracking |
| `pi_latest_480/` · `pi_latest_640/` · `pi_long_10min_480/` | Live runs at one input size |
| `pi_angled_10min_*` | 10-minute angled-camera runs at different rates and cooling |
| `pi_substream/` · `pi_identity_cooled/` · `pi_identity_replay/` | Same bird keeps its ID: camera substream vs main stream |
| `one_bird_quality/` | One bird at four frame qualities (Figure 8 of the extended report) |
| `pi_behaviour/` · `pi_panting_bench/` · `pi_clip_bench/` | Behaviour model, panting model and evidence clip on the Pi |
| `pi_virtual_camera_cooled/` · `pi_subsystem_cooled_1fps/` | Whole edge subsystem on a replayed camera, with alert clips |
| `pi_soak/` · `pi_soak_20261129_1829/` | Unattended runs (8.9 h) |
| `pi_camera_faults/` · `pi_power_cut/` | Camera reboot / freeze / outage, and power pulled |
| `pi_pilot_twin_run/` | Pilot bird twin on the Pi |

## Multiple cameras

| Folder | What it holds |
|---|---|
| `multicam_fusion_sample1_2cams/` · `multicam_fusion_sample1_4cams/` | Fusion replays, frames and summaries |
| `mvbrotrack_*` | Two cameras at once on the Pi, at different input sizes, cooled and soak runs |

## Bird twin and demo videos

| Folder | What it holds |
|---|---|
| `pilot_twin/` | Bird twin checks on real tracks; see its README |
| `twin_forecast/` | Synthetic check of the twin's forecast |
| `track35_review/` | Review of one tracked bird |
| `video_demo/` · `video_test/` | Annotated barn videos used in the pitch |

## Demo box (3D-printed chicks)

| Folder | What it holds |
|---|---|
| `pi_cam_prints/` | Pi camera snapshots of the demo pen: calibration, huddle, flipped chick, live view |

The pose classifier's training images are not results: they are in
[`../datasets/printed_chick_poses/`](../datasets/printed_chick_poses/).
