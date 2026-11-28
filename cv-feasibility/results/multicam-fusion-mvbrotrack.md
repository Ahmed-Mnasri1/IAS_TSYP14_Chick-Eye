# Multi-camera fusion on real footage: MVBroTrack sample 1

**2026-11-28. Laptop CPU replay. 4 synchronised cameras on one broiler pen, 130 birds, 30 s.**
Fusion design: [`docs/multi-camera.md`](../../docs/multi-camera.md). Script:
[`scripts/multicam_fusion_replay.py`](../scripts/multicam_fusion_replay.py).

Each camera ran what a real SPG camera runs: our `yolo11n_multisource.pt` (960 px, conf 0.25) with its
own ByteTrack, publishing contract v1 with its own local ids. The fusion (`edge/spg/multicam`) put the four
cameras on one floor map, 5 times per second. The dataset's ground-plane ground truth (every bird's true
position, in cm) scored the result.

## Results

| | 4 cameras (9, 10, 11, 12) | 2 cameras (10, 11) |
|---|---:|---:|
| Floor seen by at least one camera | 100 % | 87 % |
| Boxes from the cameras, summed (with duplicates) | 202.7 | 105.8 |
| **Unique birds after fusion** | **108.5** | **75.3** |
| Duplicates removed (same bird in two or more cameras) | 94.1 | 30.5 |
| Precision: fused birds that are a real bird within 25 cm | 94.1 % | 97.1 % |
| Recall: real birds in view that the fusion found | 78.5 % | 56.6 % |
| Mean position error on the floor | 7.0 cm | 8.2 cm |
| Global ids per real bird over 30 s | 1.54 | 1.46 |
| Id switches per real bird over 30 s | 1.9 | 1.9 |
| Pattern | spread (143/143 steps) | spread (143/143 steps) |
| Inference per camera frame (laptop CPU) | 69 ms | 72 ms |

Still frames: [4 cameras](multicam_fusion_sample1_4cams/fusion_frame_0350.jpg),
[2 cameras](multicam_fusion_sample1_2cams/fusion_frame_0350.jpg). Videos: `fusion_replay.mp4` in each
folder. A box's number and colour is its **global** id: the same chicken carries the same number in every
camera that sees it. Bottom panel: the floor map, fused birds (filled: seen by two cameras or more,
ring: one camera) next to the true positions (grey).

## What this shows

* **Duplicates are removed.** Summing the cameras counts ~203 "birds" in a pen of 130. The fusion gives
  ~108 unique birds, 94 % of them real, placed within 7 cm of their true position on average.
* **Cross-camera identity works at a given moment:** the same bird is one global id in every view that
  sees it (visible in the stills).
* **The pattern is right:** this footage is a normal afternoon pen, birds spread, and the fusion says
  `spread` at every step (largest crowd share 9 %, at the feeders).
* **Real-time on a laptop:** 4 cameras × 69 ms per frame, so one fused step every ~0.3 s on CPU.

## Limits found

* **Recall 78 %** comes from the detector, not the fusion: in tight groups (feeders) YOLO misses birds in
  every camera. Each camera alone sees 43 to 54 boxes.
* **Identity over time is the weak part:** 1.5 global ids per bird over 30 s. When a camera's tracker
  loses a bird in a group and re-finds it under a new local id, the fusion sometimes starts a new global
  track. Next steps: appearance features for re-identification, and tuning `missed_forget_s`
  and `reid_gate_max_m` on this footage.
* **Blind areas were not exercised:** no cold huddle in this clip, and over 30 s no bird walked into the
  13 % of floor the 2-camera setup does not see (0 hidden tracks). The blind-spot logic (hidden birds,
  crowds across a blind gap) is covered by the simulated tests (`edge/tests/test_multicam.py`) only.
* **Calibration** came from the dataset (`Calibrations/`, ground grid = world metres × 100). Its
  extrinsics give a negative depth in front of the cameras; the projection is still exact (checked by
  drawing the ground truth on the frames). On our farm the calibration comes from floor markers instead.

## Reproduce

```powershell
py -3.11 -m venv cv-feasibility/.venv
cv-feasibility/.venv/Scripts/python -m pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
cv-feasibility/.venv/Scripts/python -m pip install ultralytics opencv-python pyyaml jsonschema referencing
# sample_1 videos, Calibrations, Reprojection_Masks, gt_groundplane_sample_1.txt -> cv-feasibility/heldout/mvbrotrack
cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/multicam_fusion_replay.py cv-feasibility/heldout/mvbrotrack `
  --grid 0.01 0 0 --fps 5 --video --out cv-feasibility/results/multicam_fusion_sample1_4cams
```
