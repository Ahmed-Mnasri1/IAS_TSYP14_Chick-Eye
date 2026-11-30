# Per-bird behaviour model v1 (Big Broiler, 10 classes)

Trained on Colab (T4) on 2026-11-30 with `scripts/behaviour_train.py`, using data from `scripts/behaviour_data.py`.
Main run 77.5 min; new-setup run 73 min. Raw numbers: `behaviour_v1/results.json` and `behaviour_v1_no3/results.json`.

## What it does

The input is one tracked bird: 8 crops over 0.84 s. This is the same input as the panting model, so it replaces
that model on the Pi at the same cost. The output is one of 10 behaviours:

- eat, drink, rest, walk, preen, forage
- **pant** (heat stress)
- **peck** (feather pecking, injurious)
- **dust** (dust bathing, a welfare-positive comfort behaviour)
- other

The deployed model is a MobileNetV3-small student at 96 px, distilled from an EfficientNet-B0 teacher at 112 px.
The ONNX file is `model/behaviour_student_mnv3s_96_v1.onnx` (5.9 MB, logits [B, 10]). It runs at 4.8 ms per bird
on a Colab CPU and 2.2 ms on the laptop. The student matches or beats its teacher: macro AP 0.514 against 0.498.

Data:

- 36 Big Broiler videos, split by whole video: 24 for training, 5 for validation and 7 for testing.
- The test set has 8,192 windows from videos never used in training.
- Each class is capped at 300 windows per video.

## Results on unseen videos from known camera setups (student)

Average precision (AP) is shown against chance, which is the class's share of the test set.

| Behaviour | Test windows | AP | Chance | × chance | Precision | Recall |
|---|---|---|---|---|---|---|
| eat | 1420 | **0.84** | 0.17 | 4.8 | 0.83 | 0.74 |
| drink | 1071 | **0.83** | 0.13 | 6.3 | 0.74 | 0.83 |
| walk | 817 | **0.69** | 0.10 | 6.9 | 0.56 | 0.72 |
| dust bathing | 71 | **0.62** | 0.009 | 71 | 0.46 | 0.80 |
| rest | 1951 | 0.54 | 0.24 | 2.2 | 0.53 | 0.57 |
| forage | 1234 | 0.48 | 0.15 | 3.2 | 0.45 | 0.43 |
| preen | 969 | 0.46 | 0.12 | 3.9 | 0.48 | 0.37 |
| feather pecking | 171 | 0.32 | 0.021 | 15 | 0.35 | 0.36 |
| other | 347 | 0.27 | 0.042 | 6.3 | 0.49 | 0.22 |
| panting | 141 | 0.10 | 0.017 | 6.1 | 0.23 | 0.28 |
| **Macro** | 8192 | **0.514** | ~0.10 | | accuracy 0.58, balanced accuracy 0.53 | |

By camera setup, macro AP is 0.42 for setup 1, 0.50 for setup 2 and 0.53 for setup 3. Setup 1's test videos
contain almost no panting, pecking or "other", which pulls its macro AP down.

Main confusions:

- rest, preen and forage are mixed up with each other: 359 preen windows were called rest, and 272 rest windows
  were called forage. All three are slow head and body movements, and the ground truth is a judgement call too.
- walk and forage are also confused with each other.
- eat and drink are clean.

Panting is weak in this model (AP 0.10). The dedicated panting model stays the better choice for heat stress
until the behaviour model has more panting data: only 1,047 training windows, almost all from setup 2.

## New camera setup (setup 3 never seen in training or validation)

| | Setup 3 seen in training | Setup 3 never seen |
|---|---|---|
| Setup 3 macro AP | 0.53 | **0.24** |
| eat | 0.89 | 0.36 |
| drink | 0.94 | 0.54 |
| walk | 0.67 | 0.36 |
| feather pecking | 0.38 | 0.11 |
| dust bathing | 0.62 | 0.02 (chance) |
| Setups 1 and 2 macro AP | 0.42 / 0.50 | 0.40 / 0.52 (unchanged) |

On a camera setup it has never seen, the model loses more than half its skill. It is still above chance for
eat, drink and walk, but is useless for dust bathing, because nearly all dust bathing in the data comes from setup 3.

This is the same failure the panting model had. It means a new farm needs a few labelled videos from its own
camera before the per-bird behaviour output can be trusted. Three setup-3 videos, 5,112 windows, were enough to
go from 0.24 to 0.53. The pilot labelling loop (`pilot_label_*`) is the way to collect them.

## What can be claimed

- "Per-bird behaviour recognition, 10 classes, macro AP 0.51 against about 0.10 chance, on unseen videos of known
  camera setups. Eat and drink AP 0.83 to 0.84. Feather pecking is detected at 15 times chance and dust bathing
  at 71 times chance. The model runs at 2 to 5 ms per bird on a CPU."
- "On a new camera setup, accuracy halves (macro AP 0.24). A few labelled videos from the farm's own camera
  restore it, which is why the pilot includes a labelling step."
- Do not claim reliable panting from this model, or any figure for a new farm without its labels.

## Not done yet

- Not timed on the Pi. It is the same architecture and input size as the panting student, which is already
  timed there.
- Not integrated into `pilot_twin.py`.
- Single run, no seeds repeated.
- Per-class thresholds not tuned.
