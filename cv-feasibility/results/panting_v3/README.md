# Panting detection v3: results on held-out Big Broiler videos

**2026-11-29. Trained on the laptop GPU (RTX 3050), 83 min.** Code: [`scripts/panting_data.py`](../../scripts/panting_data.py)
(dataset), [`scripts/panting_train.py`](../../scripts/panting_train.py) (teacher, distilled student, evaluation),
[`scripts/panting_compare_v2.py`](../../scripts/panting_compare_v2.py) (v2 on the same test windows).

## Data

Big Broiler (AGPL-3.0) labels each bird's behaviour in every frame; panting is one of 23 behaviours.
A window is one bird over 0.84 s (8 crops, every 3 frames). Split **by video**:

| Split | Videos | Windows | Panting windows |
|---|---:|---:|---:|
| train | 10 (setups 2 and 3) | 16,885 | 3,384 |
| validation | 2 | 1,100 | 54 |
| test | 5: three from setup 2, two from camera **setup 3** | 5,056 | 341 |

v2 used 4 training videos. Setup 3's panting birds never appear in v3 training (setup 3 contributes
one panting-free video).

## Results (test videos, never used for training or tuning)

Average precision (AP) is threshold-free: 1.0 is perfect, "chance" is the share of panting windows.

| Test videos | Chance | v2 | v3 teacher (EfficientNet-B0) | **v3 student (MobileNetV3-small)** |
|---|---:|---:|---:|---:|
| Same camera setup as training (080, 081, 101) | 0.13 | 0.13 | 0.23 | **0.29** (0.24 on a rerun) |
| New camera setup 3 (087, 091) | 0.02 | 0.25 * | 0.05 | 0.02 |
| Videos v2 never saw (081, 091, 101) | 0.04 | 0.08 | 0.17 | 0.15 |
| Precision at 50 % recall, same setup | | 0.14 | 0.27 | **0.29** |

\* v2 was **trained** on video 087, so its setup-3 score is not a test.

![PR curves](pr_curves.png)

**What this shows.**

1. **On the camera setup it was trained on, v3 ranks panting about twice as well as v2.** v2 was no
   better than chance on these videos (AP 0.13 = chance 0.13). The student reaches 0.24 to 0.29 (two runs).
2. **On a new camera setup, v3 is at chance.** A change of camera height, angle and lighting is
   enough to break it. This is the most important result for the pilot: **a model trained on public
   farms will not detect panting in our pen until it is fine-tuned on labelled footage of our pen.**
3. **It is not good enough for farmer alerts.** Even on the familiar setup, at 50 % recall about 7 of
   10 flags are wrong.
4. **The alert threshold chosen on the validation videos (54 panting windows) does not transfer.** At
   those thresholds (0.97 student, 0.99 teacher) the test recall is 7 % and 1 %. Choose the threshold
   on pilot data instead.
5. **The distilled student beats its teacher** on the familiar setup (0.29 vs 0.23). The teacher
   overfits: its training loss fell to 0.11 while its validation AP stalled at about 0.35. A larger
   teacher needs more varied data, not more epochs.
6. **The student is light enough for the Pi**: 2.8 ms per bird window on the laptop CPU in ONNX
   (5.7 MB, matches PyTorch to 2e-6). Even 5x slower on a Pi 4, five birds take under 0.1 s per second.
   Not measured on the Pi.

False alarms per behaviour at the validation threshold stayed at or below 1.6 % (inactive, drinking,
short leg moves), but only because that threshold lets almost nothing through.

## Run-to-run variation, and the augmentation experiment

Two extra student runs with the same teacher and split (results in
[`../panting_v3s/`](../panting_v3s/results.json) and [`../panting_v3b_strongaug/`](../panting_v3b_strongaug/results.json)):

| Test videos | Chance | v3 student | v3s: same recipe, rerun | Strong augmentation |
|---|---:|---:|---:|---:|
| Same camera setup (080, 081, 101) | 0.13 | 0.29 | 0.24 | 0.21 |
| New camera setup 3 (087, 091) | 0.024 | 0.024 | 0.015 | 0.024 |

* **Identical runs differ by about 0.05 AP** on the familiar setup (0.29 vs 0.24): quote v3 as
  **0.24 to 0.29**, still about twice v2 (0.13).
* **Camera-change augmentation** (colour cast, exposure, blur, lower resolution, noise, grey;
  `--aug strong`) gives 0.21, close to that spread: no evidence it helps, weak evidence it hurts.
* **Every run is at chance on the new camera setup.** What changes between setups is the view itself
  (height, angle, bird size and orientation), which augmentation does not reproduce. Only labelled footage
  from the pilot camera will fix it: that is what `pilot_twin.py --save-windows`, `label_windows.py` and
  `panting_train.py --finetune` are for.
* Fine-tuning starts from `model/panting_student_mnv3s_96_v3s.pt` (the v3 recipe with saved PyTorch weights;
  the first v3 run was only exported to ONNX). `model/panting_student_mnv3s_96.onnx` (v3) stays the model for
  `pilot_twin.py --panting-model`.

## Files

* `results.json` (full metrics, per video, per behaviour, events), `comparison.json` (table above),
  `v2_on_v3_test.json`, `test_scores.npz`, `v2_test_scores.npy`, `pr_curves.png`
* `model/panting_student_mnv3s_96.onnx` (student, for `pilot_twin.py --panting-model`),
  `model/panting_teacher_effnet_b0.pt` (teacher weights)
* Windows and videos are in `heldout/bigbroiler/` (git-ignored, rebuilt by `panting_data.py`).

## Next step

Label pilot footage (the team's pilot plan, days 6–10), fine-tune the student on it starting from these
weights, and choose the threshold on pilot validation days. Reproduce:

```powershell
cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/panting_data.py
```

```powershell
cv-feasibility/.venv-gpu/Scripts/python cv-feasibility/scripts/panting_train.py
```

```powershell
cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/panting_compare_v2.py
```
