# 👁️🐔 Vision: from the feasibility test to the Chick-Eye camera pipeline

> [!NOTE]
> This folder began as the Phase 1 feasibility test (the first sections below) and now holds the whole
> vision subsystem: detector training, behaviour and panting models, Pi benchmarks, the live camera
> publisher and the printed-chick demo detector. It keeps its name because the Pi deploy and many
> scripts use the path. The map of the folder is in [📁 Files](#-files).

This folder backs up the claim on our poster ([`../poster/final.pdf`](../poster/final.pdf)): **real-time flock analytics is feasible on low-cost hardware once the detector is fine-tuned on poultry images**. The first sections are the Phase 1 numbers used on the poster; corrections to the poster are in [`../ERRATA.md`](../ERRATA.md).

> [!TIP]
> 📖 New to the code? [explainer.md](reports/explainer.md) walks through every script with diagrams. Tracking experiments are in [tracking-experiments-report.md](reports/tracking-experiments-report.md). Multi-source retraining results are in [multisource-retraining-report.md](reports/multisource-retraining-report.md).

```mermaid
flowchart LR
    PIO[("🗃️ PIO dataset<br/>1,036 train images")] --> TR["🏋️ train_pio.py<br/>fine-tune YOLO11n"]
    TR --> W["📦 model/*.pt"]
    W --> EV["📏 evaluate.py<br/>mAP · count · speed"]
    PIO --> DUP["🔍 dupcheck.py<br/>leakage check"] --> EV
    W --> VT["🎬 video_test.py<br/>detect + track + activity"]
    CCTV[("📹 CCTV video")] --> VT
    EV --> R["📊 results/"]
    VT --> R
```

**How to read it:** the dataset trains a model once; that model is then tested two ways. `evaluate.py` scores it on still images (with `dupcheck.py` removing near-duplicate frames so the score is fair), and `video_test.py` runs it on real CCTV footage to check speed and tracking. Every number below comes from `results/`.

## ⚙️ Setup

| Item | Value |
|---|---|
| Hardware | Laptop, NVIDIA RTX 3050 6 GB laptop GPU, 16 GB RAM (most of it used by other apps) |
| Dataset | **PIO** (Boniche et al., *Scientific Data* 2026; [Zenodo 10.5281/zenodo.16686320](https://doi.org/10.5281/zenodo.16686320), CC-BY-4.0). Overhead 1080p images from a commercial and a prototype broiler house in Panama, weeks 1–6. Train 1,036 images / 253,430 birds; val 452 images / 73,859 birds; mean 245 birds per training image, max 1,151. |
| Model | YOLO11n (2.6 M parameters, 6.3 GFLOPs), COCO-pretrained, fine-tuned at 640 px, batch 4, AMP |
| Training | **2 epochs, about 3 minutes.** A 3rd epoch was stopped by Windows running out of committed memory (the other apps were using most of the 16 GB), so the epoch-2 checkpoint is reported. GPU never went above 54 °C (a guard pauses training at 83 °C). |
| Unseen test | PIO "Test 2025": 73 images of a **different flock recorded in 2025** (no labels, used for visual checks, counting and timing) |

## 📊 Results

| Test | Result | What it means |
|---|---|---|
| Detection on PIO val (452 images) | **mAP50 = 0.882**, mAP50-95 = 0.528, precision 0.879, recall 0.805 | Good detector after only 2 epochs; more epochs would add a few points |
| Detection on the **leakage-free** val subset (329 images with no near-duplicate in train) | **mAP50 = 0.888**, mAP50-95 = 0.539 | Scores hold, so the result is not an artefact of duplicate frames |
| Near-duplicate check, official PIO split | 15 % of val images have a near-identical train image (difference-hash Hamming ≤ 10/256); 27 % within 30 | Random frame splits leak. **Split our own Zaghouan data by day or flock.** |
| Counting error per image | MAE 21.6 birds (commercial 26.5, prototype 14.5) for a mean of 163 birds per image → **19 % relative error** | Fine for zone-level trends (density, distribution, huddling); not an exact head-count |
| **Zero-shot COCO YOLO11n ("bird" class)** | **0.1 % of birds detected** | Off-the-shelf models are useless here. **Fine-tuning on poultry data is mandatory.** |
| Model inference time (GPU, inside validation, batch 2) | ≈ 18–21 ms per image | Raw network speed |
| End-to-end per 1080p image (JPEG decode + pre/post-processing + up to 1,500 boxes) | GPU 640 px: 87 ms · GPU 1280 px: 81 ms · **CPU 640 px: 65 ms** | ≈ 11–15 frames per second end-to-end, **even on CPU**. Behaviour analytics needs only 1–5 fps. |
| Zone activity index (Farneback optical flow, CPU) | 480 px: 25 ms per frame pair (≈ 40 fps); 960 px: 102 ms; frame differencing: 0.3 ms | Activity monitoring needs no GPU at all |
| Unseen 2025 flock | 292–346 birds detected per frame; visually almost all birds boxed, a few duplicate boxes in crowded corners | Generalises across flocks and years in the same house; a new farm (Zaghouan) still needs ~200 local labelled frames |

## 🎬 Real-time video test (CCTV stream, not still images)

**Source:** the first 120 MB of PIO's raw CCTV recording `0002.mp4`, from the same house type. It is real farm footage: a Hikvision 1080p, 30 fps H.265 stream in a proprietary "IMKH" wrapper. After stripping the 40-byte vendor header, OpenCV/FFmpeg reads it directly. A live camera would be read the same way through its RTSP URL.

**Pipeline** (`scripts/video_test.py`):
1. Sample the stream at 5 fps.
2. YOLO11n detection + **ByteTrack** multi-object tracking.
3. Optical-flow activity index in 3 zones.
4. An online "immobile bird" flag: centre moved < 25 % of the bird's size over 30 s.

| Measure (3 min of video, 245 birds per frame) | Result |
|---|---|
| H.265 decode alone (CPU) | **240 fps** (8× real time) |
| Full pipeline per sampled frame (decode + detect + track + flow) | **93 ms** → max ≈ **10.8 fps** sustained |
| 180 s of video processed in | **110–150 s** → **faster than real time** at 5 fps |
| Track identities created for ~245 birds in 3 min | 2,236; median track life **5.8 s**; only 11.5 % of tracks last > 60 s |
| Naive 30-s immobility flag | ~130–150 birds flagged during the resting phase, ~50 once the flock became active |
| Lighting events (t ≈ 104 s, 111 s) | Image washes out → detections drop and flow spikes in **all** zones at once; the flock is more active afterwards |

**🔎 What the video adds beyond the image test:**
1. **Real time is confirmed on real CCTV footage.** The full stream-to-indices pipeline runs faster than real time on a laptop, at the sampling rate behaviour needs.
2. **Flock-level indices track real behaviour.** Activity rises and the immobility count falls when the flock wakes up after the light change (`timeseries.png`).
3. **Individual identity is the weak link.** With ~245 look-alike birds, IDs switch every few seconds. Individual-level claims ("this bird has been isolated for 20 min") need better tracking (higher fps, re-identification, or a close-up camera), or must stay zone-level.
4. **"Immobile" ≠ "sick".** Broilers rest most of the time, so a fixed 30-s rule flags half the flock (`demo_frame.jpg`). The anomaly rule must be **relative and baselined**: an individual immobile *while its zone is active*, over longer windows (10–30 min), against age/hour baselines. This is exactly Ala's "rest must not become an alert" rule.
5. **Data-quality gating is required.** Global brightness jumps (lights, auto-exposure) must suppress behaviour alarms for a few seconds (alarm suppression in ISA-18.2 terms). Logged separately, they also detect **lighting-programme faults**.

📁 Files in `results/video_test/`:
- `summary.json`, `timeseries.csv`, `timeseries.png`;
- `demo_tracking.mp4`: 30 s annotated clip; red = flagged immobile;
- `demo_frame.jpg`;
- `lighting_event_frames.jpg`.

▶️ Run it:

```bash
# strip the 40-byte Hikvision IMKH header from a downloaded PIO video first (tail -c +41 in.mp4 > out.ps)
venv\Scripts\python scripts/video_test.py model/yolo11n_pio_epoch2.pt out.ps runs/video 180 5
# live camera: replace out.ps with rtsp://user:pass@<camera-ip>:554/Streaming/Channels/101
```

### Publish live vision messages

The live publisher sends contract-v1 messages every 10 seconds to
`farm/{farm_id}/zone/{zone}/vision`. It sends detections and `[x, y, w, h]` boxes,
frame dimensions, image-quality gating and optical-flow activity. It does not infer a disease
and leaves `panting_fraction` and `health_alerts` empty until a validated model and rule exist.

```bash
python scripts/vision_publisher.py model/yolo11n_multisource.pt rtsp://camera-url ^
  --host 192.168.1.10 --user vision --password "$SPG_VISION_PASSWORD" ^
  --farm-id zaghouan-01 --zone 1 --interval 10 --device cpu
```

**📚 Context from the literature:** the Ultralytics benchmark gives YOLO11n ≈ 88 ms per image on a **Raspberry Pi 5** (NCNN, 640 px), i.e. ≈ 11 fps. That is enough for 1–5 fps flock analytics on a ~100 € edge board.

## 🍓 Benchmark on our Raspberry Pi 4 Model B

We now have a **Raspberry Pi 4 Model B (8 GB)**, the board budgeted in [docs/design/pilot-pen-design.fr.md](../docs/design/pilot-pen-design.fr.md). The ≈ 11 fps above is for a **Pi 5**; [scripts/pi_benchmark.py](scripts/pi_benchmark.py) measured our own board on 12 Nov 2026.

> [!NOTE]
> This section is the first, fanless run. With heatsinks and a fan (29 Nov) the same test gives **1.86 / 2.74 / 3.98 fps** at 640 / 480 / 320 px, peak 53 °C: see [results/pi4_cooled_report.md](results/pi4_cooled_report.md) and the 8.9 h unattended run in [results/pi4_cooled_rerun_report.md](results/pi4_cooled_rerun_report.md). Those are the Pi 4 figures to quote.

### 📊 Result (12 Nov 2026, [results/pi4_benchmark/benchmark.json](results/pi4_benchmark/benchmark.json))

Multi-source YOLO11n in NCNN format, detection **+ ByteTrack**, on dense PIO CCTV (about 225 birds per frame, the worst case), CPU only, no fan.

| Image size | Detect + track | Video decode | **Frames per second** | Birds found per frame | RAM |
|---|:---:|:---:|:---:|:---:|:---:|
| 640 px | 816 ms (p90 865) | 76 ms | **1.12** | 225 | 768 MB |
| 480 px | 605 ms (p90 652) | 74 ms | **1.47** | 220 (−2 %) | 768 MB |
| 320 px | 425 ms (p90 490) | 69 ms | **2.02** | 192 (−15 %) | 768 MB |

```mermaid
xychart-beta
    title "Raspberry Pi 4: frames per second (detect + track, ~225 birds)"
    x-axis ["640 px", "480 px", "320 px"]
    y-axis "fps" 0 --> 5
    bar [1.12, 1.47, 2.02]
    line [1, 1, 1]
```

**How to read it:** each bar is one image size; the line at 1 fps is the minimum for flock indices. All three sizes clear it, none comes close to the 5 fps that our tracking tests used. Smaller images are faster but find fewer birds: 320 px misses about one bird in seven, so it is not worth the speed.

**🌡️ Heat (no fan):** the CPU reached the 75 °C guard limit after under a minute of full load, every time. The run paused 9 times (590 s in total, peak 76 °C); each cool-down to 65 °C took 45–95 s. The Pi was **never throttled or under-volted** (`0x0`), because the guard stopped before 80 °C. Without the guard, it would throttle and run slower.

**🧠 What it means:**

- ✅ **Flock-level vision runs on the Pi 4.** Counts, zone density, distribution and activity need 1 frame every 1 to 10 s; the Pi does about 1 per second at 640 px with 225 birds, using under 10 % of its RAM.
- ⚠️ **Per-bird tracking does not.** Our tracking results used 5 fps; at 1 fps, look-alike birds move too far between frames and IDs break. Tracking single chickens needs the laptop, a Pi 5 or an accelerator (Hailo AI HAT+).
- ⚠️ **Cooling is required for continuous use.** A heatsink case or small fan (a few euros) is needed in a warm poultry house; or vision runs in short bursts (for example 1 frame every 5 s), which leaves the CPU idle most of the time.
- 📌 **Settings for the Pi:** 640 px (or 480 px if a speed-up is needed: −2 % birds), NCNN, 1 frame every few seconds for flock indices.

### 🎞️ Simulated live replay on the Pi

[`scripts/pi_live_replay.py`](scripts/pi_live_replay.py) replays a **held-out video file** on the Pi at the video's recorded pace. It uses an exported NCNN model on CPU, samples frames at 1 fps by default, drops samples that are too late (as a live consumer would), and saves `timeseries.csv`, `summary.json`, and an annotated MP4. This does not require a camera or live birds. Use footage not included in the model's training or validation data for an honest unseen-video test.

Export the NCNN model on the Pi (or copy an existing exported model directory), then run:

```bash
python scripts/pi_live_replay.py model/yolo11n_multisource_640_ncnn_model path/to/held_out.mp4 results/pi_live_replay
```

Use the official Pi power supply and cooling. The temperature guard pauses inference at 75 °C and resumes below 65 °C; the replay clock continues, so frames missed during cooling are dropped and reported. ByteTrack is off by default because per-bird IDs are unreliable at low Pi 4 frame rates; `--track` is available for comparison. This tests paced video inference, not camera capture, actual farm lighting, or the real enclosure.

### Two synchronized camera views

[MVBroTrack](https://github.com/decide-ugent/Multi-View-Broiler-Tracking#mvbrotrack-dataset) provides synchronized recordings of the same pen. For a detection demo, use sample 1 cameras 9 and 12. On the Pi, from the vision checkout, fetch the two clips and resize them for lower decoding load:

```sh
sample=MVBroTrack/Multi-View-Tracking/sample_1/videos
suffix=2023-04-22_15_05_00_15_05_30
venv/bin/python scripts/fetch_mvbrotrack.py --output heldout/mvbrotrack_sample1 \
  "$sample/3_9_$suffix.mp4" "$sample/3_12_$suffix.mp4"
for camera in 9 12; do
  clip="heldout/mvbrotrack_sample1/3_${camera}_$suffix"
  ffmpeg -threads 2 -i "$clip.mp4" -an -vf 'scale=960:-2,fps=25' \
    -c:v libx264 -preset ultrafast -threads 2 "${clip}_960.mp4"
done
venv/bin/python scripts/pi_dual_camera_replay.py \
  model/yolo11n_multisource_640_ncnn_model \
  "heldout/mvbrotrack_sample1/3_12_${suffix}_960.mp4" \
  "heldout/mvbrotrack_sample1/3_9_${suffix}_960.mp4" \
  --imgsz 640 --sample-fps 0.2 --output results/mvbrotrack_sample1_dual_640
```

The replay releases aligned frame pairs at playback speed, keeps the latest pair available for inference, and shares one model across the two views. The result directory contains per-view counts and latency, frame timing, thermal readings, and two annotated stills. Counts are per camera and may include the same bird in both views.

For a 10-minute soak test, add `--loop --seconds 600` to the replay command and choose a separate output directory. Both views restart on the same frame at each loop boundary. The replay stops and saves a partial report if the CPU reaches the 72 °C default cutoff.

#### Latest-frame replay (recommended low-load comparison)

[`scripts/pi_live_latest_replay.py`](scripts/pi_live_latest_replay.py) more closely models a live camera consumer: video frames arrive at the recorded rate on a capture thread, while inference samples the newest frame on its own schedule. Slow inference does not create a backlog of old frames. It defaults to one inference every 5 seconds, keeps the model input at 640 px, and disables annotated-video writing to avoid adding unnecessary work. The thermal guard remains enabled.

Run the same held-out 180-second clip at the default settings:

```bash
python scripts/pi_live_latest_replay.py model/yolo11n_multisource_640_ncnn_model path/to/held_out.mp4 results/pi_latest_640
```

Then compare the faster, lower-resolution option:

```bash
python scripts/pi_live_latest_replay.py model/yolo11n_multisource_640_ncnn_model path/to/held_out.mp4 results/pi_latest_480 --imgsz 480
```

Both runs write `timeseries.csv` and `summary.json`; add `--save-video` only when an annotated output is needed. Compare the inference rate, missed sample slots, thermal pauses, and detection counts. The earlier Pi benchmark found 480 px faster than 640 px, with about 2% fewer birds found in its detection-plus-tracking test; 320 px missed about 15%. These are not accuracy measurements for this replay. **Lower resolution or a higher confidence threshold cannot be claimed to improve detection accuracy without labeled frames.** For a fair comparison, use the same video, model, `--sample-fps`, and confidence threshold, and evaluate against annotations.

**Caveats:** this is the densest case (225 birds); a smaller pen is faster, since tracking cost grows with the number of birds. Decode time is for H.265 CCTV video; a Pi camera on the CSI port avoids most of it. A background system process (`systemd-udevd`) used about a third of one core during the run, so the numbers may be slightly pessimistic.

### 🔁 How to re-run it

**1. Prepare the Pi** (Raspberry Pi OS **64-bit**; tested on Debian 13 with Python 3.13):

```bash
mkdir -p ~/chickeye && cd ~/chickeye      # copy scripts/pi_benchmark.py and model/yolo11n_multisource.pt here
python3 -m venv venv
# Install the CPU-only PyTorch FIRST. The default ARM64 wheel from PyPI is a CUDA build for NVIDIA ARM servers:
# it is 5 GB with its NVIDIA libraries and crashes on the Pi 4 with "Illegal instruction".
venv/bin/pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
venv/bin/pip install ultralytics
venv/bin/pip uninstall -y opencv-python && venv/bin/pip install opencv-python-headless   # no desktop libraries needed
```

On a 2 GB board, add 2 GB of swap first, or the NCNN export can run out of memory.

**2. Get a dense test clip** (the first 120 MB of PIO `0002.mp4`, about 245 birds per frame: the worst case):

```bash
curl -L -r 0-125829119 -o 0002.mp4 "https://zenodo.org/api/records/16686320/files/0002.mp4/content"
tail -c +41 0002.mp4 > 0002.ps            # strip the 40-byte Hikvision header
```

**3. Run the benchmark** (about 15–30 min, longer if it has to cool down; use the official 15 W supply, and stand the Pi upright in open air if it has no fan). A built-in **temperature guard** pauses between frames at 75 °C and resumes at 65 °C, which keeps a fanless Pi below its 80 °C throttling point. Pauses are not counted in the timings, and the report records the peak temperature and the number of pauses.

```bash
venv/bin/python scripts/pi_benchmark.py model/yolo11n_multisource.pt 0002.ps results/pi4_benchmark \
       --imgsz 640 480 320 --ncnn --track --n 60
```

It exports the model to NCNN at each size, then times detection + ByteTrack on 60 frames sampled at 5 fps. Results are saved to `results/pi4_benchmark/benchmark.json`. The full run took about 30 min, a third of it cooling down.

**The decision table used to read the result:**

| Result at 640 px, with tracking | Meaning for Chick-Eye |
|---|---|
| ≥ 5 fps | Everything runs on the Pi, including per-bird tracking |
| 1–5 fps | Flock indices (counts, zones, activity) run on the Pi; per-bird tracking runs at a lower rate or on the laptop |
| < 1 fps, or 480 / 320 px needed | Vision runs on the laptop (fallback already planned in the design docs, decision D4); the Pi keeps the broker, the log and the link to the ESP32 |

Also check the `throttled` line: anything other than `0x0` means the supply or the cooling is not enough. That matters more in a hot poultry house than on a desk. Smaller image sizes are faster but miss small chicks, so a speed gain at 320 px has to be checked against accuracy before it is used.

## 🚀 Longer training and unseen farms (Colab, 9 Nov 2026)

The 2-epoch laptop model above was retrained for **30 epochs on a Colab T4** ([experiments_colab.ipynb](notebooks/experiments_colab.ipynb), Part 1), then tested on **Big Broiler** clips from farms it never saw (Belgium, imec / Ghent Univ.).

| Model | PIO val mAP50 | PIO val mAP50-95 | Unseen overhead mAP50 | Unseen angled mAP50 |
|---|:---:|:---:|:---:|:---:|
| YOLO11n, 2 epochs (laptop) | 0.882 | 0.528 | 0.161 | 0.169 |
| **YOLO11n, 30 epochs** | **0.950** | 0.643 | **0.779** | **0.380** |
| YOLO11s, 30 epochs | 0.965 | 0.693 | 0.792 | 0.298 |

```mermaid
xychart-beta
    title "mAP50: same houses vs unseen farms (30-epoch models)"
    x-axis ["PIO val", "Unseen overhead", "Unseen angled"]
    y-axis "mAP50" 0 --> 1
    bar [0.95, 0.779, 0.38]
    bar [0.965, 0.792, 0.298]
```

**How to read it:** each group of two bars is one test set; the first bar is YOLO11n, the second YOLO11s. On PIO, the houses it trained on, both are near the ceiling. On a new farm filmed from above they lose about 0.17, and on a new farm filmed at an angle they lose more than half. The bigger 11s model doesn't fix this, so the problem is the **training data, not the model size**.

**🆔 Tracking also got better with the better detector.** The same 3 min of CCTV with YOLO11s (30 epochs) gave **896 track IDs** instead of 2,236, a **median track life of 15.1 s** instead of 5.8 s, and 28.3 % of tracks lasting over 60 s instead of 11.5 % (`results/colab_30ep/video_y11s_30ep/summary.json`). Speed on the Colab T4 is not comparable with the laptop numbers above.

## 🌍 Multi-source retraining (Colab, 11 Nov 2026)

YOLO11n was retrained from the 30-epoch model on **PIO + ChickenDet (US farms) + Big Broiler (Belgium)** ([experiments_colab.ipynb](notebooks/experiments_colab.ipynb), Part 2). Full write-up, demo videos and next steps: **[multisource-retraining-report.md](reports/multisource-retraining-report.md)**.

| Held-out test | mAP50 before → after | mAP50-95 before → after |
|---|:---:|:---:|
| PIO val (seen type) | 0.950 → 0.948 | 0.643 → 0.632 |
| ChickenDet house F4 (**truly unseen**) | 0.963 → **0.970** | 0.635 → **0.779** |
| Big Broiler overhead clip 091 | 0.703 → **0.795** | 0.455 → **0.667** |
| Big Broiler angled clips 092–101 | 0.378 → **0.974** | 0.171 → **0.685** |

> [!IMPORTANT]
> The Big Broiler test clips are new videos, but from **camera setups also used in training**. The angled result shows the data fix works; it does not yet prove the model handles a brand-new angled camera. Only F4 is a truly unseen house. The new default detector is [model/yolo11n_multisource.pt](model/yolo11n_multisource.pt) (same size and speed), with `conf` 0.35.

## 📁 Files

| Folder | What is inside |
|---|---|
| `configs/` | Dataset configs (`pio.yaml`: edit `path`; `pio_colab.yaml` for Colab) and the pilot zones |
| `model/` | Trained weights: YOLO11n/s detectors (`yolo11n_multisource.pt` is the default), behaviour and panting students (`.onnx` for the Pi), the track-anomaly reference (`chickeye_track_anomaly_v1.npz`). The printed-chick pose model is in [`../models/pose_cls/`](../models/pose_cls/) |
| `notebooks/` | Colab notebooks: training, behaviour, panting, individual anomaly, GPU tests. They run from the repository root, so their paths do not depend on where the notebook sits |
| `reports/` | Write-ups: [explainer](reports/explainer.md) (every early script, with diagrams), [tracking](reports/tracking-experiments-report.md), [multi-source retraining](reports/multisource-retraining-report.md), [one-bird alerts](reports/individual-anomaly-assessment.md), [Pi video replay](reports/pi-video-replay-2026-11-15.md) |
| `results/` | Every measured number: one folder per run (`pi_*` on the Raspberry Pi, `multisource/`, `panting_*`, `behaviour_*`, …), plus the Pi reports `pi4_cooled_report.md` and `latest_replay_report.md` |
| `scripts/` | The code, grouped below |
| `tests/` | `pytest` tests for the live-demo detectors, the twin, the publisher and the closed-loop engines |

**Scripts, by job**

| Job | Scripts |
|---|---|
| Train and score the detector | `train_pio.py`, `evaluate.py`, `dupcheck.py`, `multisource_data.py`, `bb_build_eval.py`, `bb_eval.py`, `bb_httpzip.py`, `fetch_mvbrotrack.py` |
| Per-bird models (panting, behaviour) | `panting_data.py`, `panting_train.py`, `panting_quantize.py`, `panting_compare_v2.py`, `behaviour_data.py`, `behaviour_train.py`, `label_windows.py` |
| Video and tracking | `video_test.py`, `video_demo.py`, `activity_speed.py`, `eval_identity.py`, `evaluate_redbox_recovery.py`, `evaluate_redbox_search.py`, `one_bird_quality.py`, `multicam_fusion_replay.py` |
| Live camera → edge | `vision_publisher.py` (vision contract v1), `virtual_camera.py` (a video served as an IP camera) |
| Per-bird twin on the Pi | `pilot_twin.py`, `pilot_twin_markcheck.py`, `twin_forecast.py`, `chickeye_twin_service.sh` + `chickeye-twin.service` (boot service) |
| Raspberry Pi benchmarks | `pi_benchmark.py`, `pi_stage_timing.py`, `pi_live_replay.py`, `pi_live_latest_replay.py`, `pi_dual_camera_replay.py`, `pi_identity_track.py`, `pi_panting_bench.py`, `pi_behaviour_bench.py`, `pi_clip_bench.py`, `pi_hardware_validation.py`, `pi_cam_snap_detect.py`, and the `pi_*.sh` batch runs (soak, camera faults, cooled reruns, substream) |
| Jury demo (printed chicks) | `pi_live_watch.py`, `figure_detector.py`, `pose_classifier.py`, `train_pose_classifier.py`, `posture_watch.py`, `huddle_watch.py`, `lens_watch.py`, `demo_calibrate.py` — runbook: [`../docs/DEMO_RUNBOOK.md`](../docs/DEMO_RUNBOOK.md) |
| Innovation engines (tested in [`../experiments/`](../experiments/REPORT.md)) | `behavioral_digital_twin.py`, `behavioral_psychrometrics.py`, `closed_loop_verification.py`, `incident_ring_buffer.py`, `proxy_scorecard.py` |

## 🔁 Reproduce (Windows)

```bash
python -m venv venv
venv\Scripts\pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cu121
venv\Scripts\pip install -r requirements.txt

# 1. Download data.rar (1.5 GB) and "Test 2025.rar" (71 MB) from Zenodo 16686320.
#    Extract with Windows' tar: C:\Windows\System32\tar.exe -xf data.rar -C pio
#    Delete labels/*.cache from the archive (Ultralytics rebuilds it; don't load caches from downloads).
#    Edit configs/pio.yaml -> path.

# 2. Train (pauses automatically if the GPU reaches 83 C)
venv\Scripts\python scripts/train_pio.py configs/pio.yaml runs yolo11n_pio 8

# 3. Leakage-free validation list, then evaluate
venv\Scripts\python scripts/dupcheck.py <pio>/data runs
#    create configs/pio_clean.yaml = pio.yaml with  val: <absolute path to runs/val_clean.txt>
venv\Scripts\python scripts/evaluate.py configs/pio.yaml <pio>/data/images/val <pio>/data/labels/val runs/yolo11n_pio/weights/best.pt "<pio>/Test 2025" runs/eval configs/pio_clean.yaml

# 4. Activity index timing on two frames of the same video
venv\Scripts\python scripts/activity_speed.py frameA.jpg frameB.jpg
```

**Gotchas we hit:**
- Windows needs `if __name__ == "__main__":` around training.
- Use `workers=0` when RAM is tight.
- Pin `numpy==2.2.6` for ultralytics 8.3.40.
- Set `max_det` above 1,000: PIO frames hold up to 1,151 birds, and the default of 300 silently caps recall.

## Limitations

- The Phase 1 model had only 2 epochs and a single dataset from one country. The multi-source model (three datasets, above) does better on a house it never saw, but a Tunisian house (camera height, lighting, dust, breed) will still need local fine-tuning.
- Detection ≠ behaviour ≠ health. These tests prove the **sensing layer** and real-time operation on video. Immobility, huddling and heat-stress *anomaly rules* still have to be baselined and validated on video with event labels (Phase 2, Zaghouan footage). The naive 30-s immobility rule is deliberately shown failing.
- The first timings were on a laptop. Our own Raspberry Pi 4 was measured afterwards (section above and `results/pi4_*`); the Pi 5 figure is Ultralytics', not ours.

## Attribution

Images in `results/predictions_test2025/` are derived from the PIO dataset (Boniche, Cruz, Rangel, Hidalgo-Rodríguez, Gómez-Donoso; CC-BY-4.0). The first model in `model/` was fine-tuned on PIO.

The multi-source detector was also trained on [ChickenDet](https://zenodo.org/records/20672799) (ChickenVerse, CC BY-NC-SA 4.0: non-commercial, share-alike) and [Big Broiler](https://datasets.ilabt.imec.be/broilertracking/) (imec / Ghent University, AGPL-3.0); the multi-camera tests use MVBroTrack from the same imec site. Frames shown from these datasets keep their licences. See [reports/multisource-retraining-report.md](reports/multisource-retraining-report.md).
