# 🌍🐔 Multi-source retraining: teaching the detector more than one farm

*Chick-Eye · experiment report and next steps · 2026-11-11 · [experiments_colab.ipynb](../notebooks/experiments_colab.ipynb) Part 2 (Exp 5–8)*

## 📌 Summary

We retrained YOLO11n on three datasets instead of one (PIO + ChickenDet + Big Broiler). The new model is better than the PIO-only model on every held-out test and no worse on PIO. The biggest gain, on angled cameras, is real, but it comes from a camera setup the model saw during training. So it shows that **the data fix works, not yet that the model generalises to any new farm.**

- **Angled cameras: fixed on this setup.** mAP50 went from **0.378 to 0.974** on Big Broiler clips 092–101. On the 60 s demo clip, the old model saw 1 bird out of 10 and the new one sees 10 (mean count error 9.4 → 0.31).
- **Truly unseen house (ChickenDet F4): tighter boxes.** mAP50 was already 0.963 and is now 0.970, but **mAP50-95 rose from 0.635 to 0.779**. This is the cleanest generalisation result we have.
- **Overhead pen (clip 091): fewer misses, stable IDs.** Recall went from 0.851 to **0.998**, and tracking went from 37 IDs to **11 IDs** for about 8 birds, with a median track life of the **full 180 s** (was 7.4 s).
- **No forgetting on PIO.** mAP50 0.950 → 0.948 and mAP50-95 0.643 → 0.632, within noise.
- **Same speed.** It is the same YOLO11n network (5.3 MB), about 64 ms per sampled frame on the Colab GPU, faster than real time at 5 fps.

> [!IMPORTANT]
> ⚖️ **The honest limit.** Big Broiler test clips 092–101 are held out **by video, not by camera**. Training used clips 049–052 from the same angled setup (setup 2), and clips 086–089 from the same overhead setup as clip 091 (setup 3). A new angled camera in Zaghouan is still an untested case. Section 6 says how to test it properly.

```mermaid
xychart-beta
    title "mAP50 before (PIO only) vs after (multi-source)"
    x-axis ["PIO val", "ChickenDet F4", "BB overhead 091", "BB angled 092-101"]
    y-axis "mAP50" 0 --> 1
    bar [0.950, 0.963, 0.703, 0.378]
    bar [0.948, 0.970, 0.795, 0.974]
```

**How to read it:** each pair of bars is one test set; the first bar is the old PIO-only model, the second the new multi-source model. On PIO and F4 both are near the ceiling, so the bars barely move. On Big Broiler the old model was weak, and the new one closes most of the gap: a little on the overhead pen, almost completely on the angled pen.

---

## 🎯 1. Why we retrained

The 30-epoch PIO-only model was excellent on PIO (mAP50 0.95) but failed on other farms. On Big Broiler (Belgium) it showed four mistakes ([README](../README.md#-longer-training-and-unseen-farms-colab-9-nov-2026), [results/bigbroiler_unseen/](../results/bigbroiler_unseen/)):

1. **Angled cameras:** mAP50 0.38. PIO is filmed straight down; a camera on a wall sees birds from the side.
2. **Unusual-looking birds:** birds marked with coloured dye were missed.
3. **Birds cut by the frame edge** were missed.
4. **A new overhead farm** dropped from 0.95 to about 0.78.

A bigger model (YOLO11s) did not fix this, so the problem was the **training data, not the model size**. Part 2 adds data with those properties and checks the result on data kept out of training.

---

## 🧪 2. What we did

### 🗃️ 2.1 Data

```mermaid
flowchart LR
    subgraph TRAIN["🏋️ Training + validation"]
        P["PIO train/val<br/>Panama · overhead · dense"]
        C["ChickenDet Train/Val<br/>US farms · overhead<br/>(2,500 of 5,222 images)"]
        B["Big Broiler 049–053, 086–090<br/>Belgium · setup 2 angled + setup 3 overhead"]
    end
    subgraph TEST["🔒 Held-out tests"]
        F4["ChickenDet Test<br/>house F4<br/>✅ unseen house"]
        O["Big Broiler 091<br/>overhead<br/>⚠️ same setup as 086–089"]
        A["Big Broiler 092–101<br/>angled<br/>⚠️ same setup as 049–052"]
    end
    TRAIN --> M["📦 YOLO11n multi-source"]
    M --> F4
    M --> O
    M --> A
```

**How to read it:** the left box is everything the model learned from; the right box is what it was tested on. Only F4 is a house the model has never seen in any form. The two Big Broiler tests are new videos, but filmed by camera setups that also appear in training (⚠️).

| Source | Licence | Used for | What it adds |
| --- | --- | --- | --- |
| [PIO](https://doi.org/10.5281/zenodo.16686320) | CC BY 4.0 | train + val | Dense commercial houses (about 245 birds per image), overhead |
| [ChickenDet](https://zenodo.org/records/20672799) (ChickenVerse) | CC BY-NC-SA 4.0 | train + val; **house F4 = test** | Several US farms, other litter and lighting |
| [Big Broiler](https://datasets.ilabt.imec.be/broilertracking/) (imec / Ghent Univ.) | AGPL-3.0 | train + val by video; **091, 092–101 = test** | Dyed and older birds, angled views, edge-cut birds |

Only the **fully labelled** Big Broiler clips are used (the others label only a few focal birds), sampled at 1 frame in 75 for training. Boxes marked "Out_Of_Sight" are dropped. Splits are defined in [scripts/multisource_data.py](../scripts/multisource_data.py#L28-L38).

### ⚙️ 2.2 Training

| Setting | Value | Why |
| --- | --- | --- |
| Start from | [model/yolo11n_pio_30ep.pt](../model/yolo11n_pio_30ep.pt) | Keep what it learned on PIO |
| Epochs, batch, image size | 25, 16, 640 px | Fits one Colab session; training resumed once after a disconnect at epoch 19, with no visible effect |
| Optimizer | AdamW, lr0 0.002, 1 warm-up epoch | Ultralytics default choice for this run length |
| Colour jitter | `hsv_h 0.05, hsv_s 0.9, hsv_v 0.5` | Dyed and differently coloured birds |
| Scale, rotation, flip | `scale 0.6, degrees 10, flipud 0.5` | Chicks to adults; overhead orientation |
| Mosaic | on, off for the last 5 epochs | Creates birds cut by the image edge |
| Time | About 65 min on a Colab GPU | |

![Training curves](../results/multisource/training/results.png)

**How to read it:** the top row is training, the bottom row is the combined validation set (PIO + ChickenDet + Big Broiler). The drop in training losses at epoch 21 is the point where mosaic switches off, which is expected. Validation mAP50-95 was **still rising at epoch 25** (0.685): more epochs would probably still help a little.

---

## 📊 3. Results

### 🔍 3.1 Detection on held-out data

Same images, same settings (640 px, `max_det 1500`), old model vs new model ([results/multisource/multisource_comparison.json](../results/multisource/multisource_comparison.json)).

| Test set | Truly unseen? | Model | Precision | Recall | mAP50 | mAP50-95 |
| --- | :---: | --- | :---: | :---: | :---: | :---: |
| PIO val | no (seen type) | before | 0.928 | 0.895 | 0.950 | 0.643 |
| | | **after** | 0.927 | 0.894 | 0.948 | 0.632 |
| ChickenDet F4 | ✅ yes | before | 0.934 | 0.918 | 0.963 | 0.635 |
| | | **after** | 0.947 | 0.930 | **0.970** | **0.779** |
| Big Broiler overhead 091 | ⚠️ new video, seen setup | before | 0.693 | 0.851 | 0.703 | 0.455 |
| | | **after** | 0.746 | **0.998** | **0.795** | **0.667** |
| Big Broiler angled 092–101 | ⚠️ new videos, seen setup | before | 0.453 | 0.399 | 0.378 | 0.171 |
| | | **after** | **0.950** | **0.947** | **0.974** | **0.685** |

> [!NOTE]
> mAP50 counts a box as correct if it overlaps the true bird by 50 %. mAP50-95 averages stricter overlaps (50 % to 95 %), so it rewards **tight** boxes. Tight boxes matter for us: trackers match birds by box overlap, and counts suffer when one box covers two touching birds.

### 🎬 3.2 Tracking on video

Detection + ByteTrack at 5 fps, with the Big Broiler labels drawn for comparison ([scripts/video_demo.py](../scripts/video_demo.py)). Colours in the videos: **blue** = model box, **red** = flagged immobile, **green** = ground truth.

| Clip | Model | Birds per frame (median) | Truth (median) | Mean count error | Track IDs created | Median track life | Real-time factor |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |
| 091 overhead, 180 s | before | 5 | 6 | 2.14 | 37 | 7.4 s | 0.94 |
| | **after** | 8 | 6 | 1.66 | **11** | **180 s** | 0.92 |
| 092 angled, 60 s | before | 1 | 10 | 9.40 | 8 | 1.9 s | 0.66 |
| | **after** | **10** | 10 | **0.31** | 22 | **26 s** | 0.73 |

A real-time factor below 1 means faster than real time (0.92 = 180 s of video in 166 s, on the Colab GPU).

**Clip 092, angled, at 30 s.** Left: old model, 1 bird found. Right: new model, 10 of 10.

![Clip 092 before vs after](../results/multisource/frames/092_before_vs_after_30s.jpg)

**Clip 091, overhead, at 120 s.** Left: old model, 4 birds. Right: new model, 7 birds, while the labels say 5 (see 4.3).

![Clip 091 before vs after](../results/multisource/frames/091_before_vs_after_120s.jpg)

▶️ **Demo videos** (annotated, 1280 × 720, 5 fps):

| Clip | Before (PIO only) | After (multi-source) |
| --- | --- | --- |
| 091 overhead, 180 s | [annotated.mp4](../results/multisource/video_091_3_32_1920_008_0_10_before/annotated.mp4) | [annotated.mp4](../results/multisource/video_091_3_32_1920_008_0_10_after/annotated.mp4) |
| 092 angled, 60 s | [annotated.mp4](../results/multisource/video_092_2_20_1920_011_1_01_before/annotated.mp4) | [annotated.mp4](../results/multisource/video_092_2_20_1920_011_1_01_after/annotated.mp4) |

Each folder also holds `summary.json` and `timeseries.csv` (per-frame counts, immobility and zone activity).

### 🎚️ 3.3 Which confidence threshold gives the best count?

Mean absolute count error per image for the **new** model, on 200 images per test set ([results/multisource/conf_threshold_count_mae.json](../results/multisource/conf_threshold_count_mae.json)). Lower is better.

| Test set | conf 0.10 | 0.15 | 0.20 | 0.25 (current) | **0.35** |
| --- | :---: | :---: | :---: | :---: | :---: |
| ChickenDet F4 | 10.46 | 7.59 | 5.68 | 4.29 | **2.78** |
| Big Broiler overhead 091 | 2.12 | 2.10 | 2.08 | 2.06 | **1.99** |
| Big Broiler angled 092–101 | 1.41 | 1.05 | 0.83 | 0.72 | **0.58** |

The error falls at every step and is lowest at the highest value tested. The best threshold is **at least 0.35**, and we haven't tested above it yet.

---

## 🧠 4. What the results mean

### ✅ 4.1 What we can claim

- **The domain-gap diagnosis was right.** Adding varied data fixed the failures that a bigger model could not. On the angled setup the model went from unusable (mAP50 0.38) to as good as on PIO (0.97), with the same network size.
- **Better data helped on a truly unseen house.** On F4, recall and precision both rose and mAP50-95 jumped by 0.14. The old model already *found* F4's birds (mAP50 0.963); the new one draws **much tighter boxes** around them.
- **Better detection gives better tracks.** On the overhead pen, 8 birds were followed with 11 IDs over 3 minutes, most for the whole clip. That is the first time per-bird tracking has looked usable in our tests.
- **Nothing was lost.** PIO scores moved by 0.002 (mAP50) and 0.011 (mAP50-95), which is within run-to-run noise.

### ⚠️ 4.2 What we cannot claim yet

- **"Works on any angled camera."** The angled test shares its camera setup, pen and bird type with four training clips. The 0.974 measures *new recordings from a known camera*. This is the case a farm would face after a short local fine-tune, not a brand-new installation.
- **"Tracking is solved."** The tracking gains are on small pens (8 to 11 birds). On the angled clip, 22 IDs for about 10 birds in 60 s still means about one ID break per bird per minute. The dense case (PIO, about 245 birds per frame) has **not been re-run** with the new model.
- **"Per-bird tracking runs on the Pi."** On our **Raspberry Pi 4B** (measured 12 Nov 2026, [README](../README.md#-benchmark-on-our-raspberry-pi-4-model-b)), this model with ByteTrack runs at **1.12 fps** at 640 px on dense PIO video. That is enough for flock indices but not for the 5 fps our tracking results used, and it needs cooling for continuous use.

### 🔎 4.3 Clip 091: the "overcount" is mostly a labelling gap

On clip 091 the new model counts **more** birds than the labels in 786 of 901 frames, and **never fewer**. Its precision (0.746) is the lowest of all tests. We believe most of these "false positives" are real birds:

- The clip name seems to encode the number of birds in the pen: 091_3_32_1920_**008**_0_10 → **8 birds** (clip 092, named …_**011**_…, has 10 to 11 labelled birds). But the labels show a median of 6, and sometimes as few as 4.
- Big Broiler marks partly hidden birds as "Out_Of_Sight", and we drop those boxes. On the frames above, the extra boxes are on birds half hidden by the feeder or the frame edge: exactly the edge-cut birds we trained for.

So the true count error on 091 is probably **lower than 1.66**, and the precision probably higher. This is likely but not proven: it rests on a few frames checked by eye, not on a full re-labelling.

### 🛏️ 4.4 "Immobile" still doesn't mean "sick"

With better tracks, the naive 30 s immobility rule now flags **6 of about 8 birds** on clip 091, because broilers rest most of the time. This confirms the earlier lesson ([README](../README.md#-real-time-video-test-cctv-stream-not-still-images)): per-bird anomaly rules must be **relative** (immobile *while its zone is active*), over long windows (10 to 30 min), against age and hour baselines.

### 📏 4.5 Method caveats

- Every result is **one training run** (seed 0). Differences of 0.01 or less are within noise.
- Big Broiler test frames are sampled every second from continuous video, so they are strongly correlated. Clip 091 is a single 3-minute recording, so its scores carry wide uncertainty.
- The confidence sweep uses 200 images per set and only the new model.
- The model is trained partly on CC BY-NC-SA data. **Use it for research and the competition only**, not in a commercial product, unless we retrain without ChickenDet.

---

## 🗺️ 5. Decision for now

**Adopt [model/yolo11n_multisource.pt](../model/yolo11n_multisource.pt) as the default detector**, with `conf` raised from 0.25 to 0.35 until the higher thresholds are tested. It is better or equal on every test, with the same size and speed. Keep [model/yolo11n_pio_30ep.pt](../model/yolo11n_pio_30ep.pt) as the reference "before" model.

**On the poster:** lead with F4 (truly unseen house, mAP50-95 0.635 → 0.779) and show the 092 before/after frame as the picture. Say plainly that the angled test reuses a known camera setup.

---

## 🚀 6. Next steps

```mermaid
flowchart LR
    Q["① Quick checks<br/>conf sweep · PIO tracking<br/>· Pi 4B timing"] --> H["② Honest generalisation test<br/>leave one camera setup out"]
    H --> G{"Unseen angled<br/>mAP50 ≥ 0.80?"}
    G -->|yes| Z["④ Zaghouan pilot<br/>~200 local frames"]
    G -->|no| L["③ More angled data<br/>+ local fine-tune is mandatory"]
    L --> Z
    Q --> T["Tracking Phase B<br/>with the new detector"]
    Z --> D["Deployable detector<br/>for Chick-Eye"]
```

**How to read it:** ① costs a few hours and changes nothing in training. ② is the experiment that tells us whether a new farm needs local labels. Either way we end at the Zaghouan pilot; the gate only decides whether local fine-tuning is a nice-to-have or a must.

### ① Quick checks (about one day, no retraining)

| # | Task | How | Done when |
| --- | --- | --- | --- |
| 1a | Extend the confidence sweep | Re-run the Exp 8 cell with `conf` 0.35, 0.45, 0.55, 0.65 | Best `conf` per set known; set it in `video_demo.py` and on the edge node |
| 1b | Dense tracking with the new model | `video_test.py` on the same 180 s of PIO `0002.mp4` | Compare with 2,236 IDs (11n, 2 ep) and 896 IDs (11s, 30 ep); tracking report updated |
| 1c ✅ | **Raspberry Pi 4B timing** (our board). **Done 12 Nov: 1.12 fps at 640 px, 1.47 at 480 px, with tracking, 225 birds; flock indices on the Pi, per-bird tracking off the Pi** | [scripts/pi_benchmark.py](../scripts/pi_benchmark.py) with NCNN at 640 / 480 / 320 px, detection + ByteTrack, on dense PIO video ([README steps](../README.md#-benchmark-on-our-raspberry-pi-4-model-b)) | Our own fps, RAM and temperature replace the Pi 5 benchmark figure; decision D4 (vision on the Pi or on the laptop) is settled |
| 1d | Check the 091 labelling gap | Re-score 091 keeping "Out_Of_Sight" boxes, or ignoring them in scoring | Precision on 091 with and without them |

### ② Honest generalisation test (one Colab session, about 2 h)

**Leave-one-setup-out:** retrain exactly as in Part 2 but **remove all Big Broiler setup-2 clips (049–053)** from training, then test on 092–101 again. That clip set becomes a truly unseen angled camera.

- **Gate:** unseen-angled mAP50 ≥ 0.80.
- **If it passes:** varied overhead data alone is enough for new angled installs; local labels improve but are not required.
- **If it fails:** an angled camera needs its own labelled frames. Plan ~200 local frames per new camera angle, and add a public angled dataset if one exists.

### ③ Training improvements (only after ②)

| Idea | Why | Cost |
| --- | --- | --- |
| 40 to 50 epochs | mAP50-95 was still rising at epoch 25 | +1 h on Colab |
| All 5,222 ChickenDet images (not 2,500) | More farm variety | Longer epochs |
| Several seeds | Turn single numbers into a range | ×3 compute |
| YOLO11s multi-source | Only if the Pi timing (1c) leaves room | Slower on the edge |

### ④ Zaghouan pilot (with the farmer's consent)

1. Record 2 to 3 days with the final camera position.
2. Label about 200 frames **split by day** (random frame splits leak: 15 % of PIO val had a near-duplicate in train).
3. Put them in `/content/zaghouan/images` + `labels`; the notebook adds them to training automatically.
4. Report the before/after on the held-out day, the same way as this report.

### Tracking (in parallel)

Rerun **Phase B** of [tracking-experiments-report.md](tracking-experiments-report.md) with the multi-source detector as the B5 detector. The 091 result (11 IDs, full-clip track life) suggests that detection quality was the main cause of ID breaks on small pens. Step 1b tells us whether this also holds at 245 birds per frame.

---

## 📁 7. Files

```
cv-feasibility/
├── multisource-retraining-report.md        this report
├── model/
│   ├── yolo11n_multisource.pt              NEW detector (best epoch, 5.3 MB)
│   └── yolo11n_pio_30ep.pt                 "before" model (PIO only, 30 epochs)
└── results/multisource/
    ├── multisource_comparison.json         section 3.1
    ├── conf_threshold_count_mae.json       section 3.3
    ├── training/                           args.yaml, results.csv, curves, confusion matrix, val predictions
    ├── frames/                             before|after stills used above
    ├── video_091_3_32_1920_008_0_10_before/  annotated.mp4, summary.json, timeseries.csv
    ├── video_091_3_32_1920_008_0_10_after/
    ├── video_092_2_20_1920_011_1_01_before/
    └── video_092_2_20_1920_011_1_01_after/
```

**Reproduce:** open [experiments_colab.ipynb](../notebooks/experiments_colab.ipynb) on a Colab GPU, upload `model/yolo11n_pio_30ep.pt`, then *Run all* (Part 2 only; about 2 to 3 h including ~6 GB of downloads).

## 🙏 Attribution

Video frames and demo clips in `results/multisource/` are derived from **Big Broiler** (imec / Ghent University, AGPL-3.0). The detector was trained on **PIO** (Boniche et al., CC BY 4.0), **ChickenDet** from ChickenVerse (CC BY-NC-SA 4.0) and Big Broiler. Because of ChickenDet's licence, the multi-source model is for non-commercial use.
