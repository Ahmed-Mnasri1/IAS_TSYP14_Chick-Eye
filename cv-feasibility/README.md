# Computer-vision feasibility test: broiler detection on a laptop

This folder backs up the claim in [../anomaly-detection-plan.md](../anomaly-detection-plan.md) §4.3: **real-time flock analytics is feasible on low-cost hardware once the detector is fine-tuned on poultry images**. Use these numbers in the Phase 1 poster's "preliminary validation" panel.

## Setup

| Item | Value |
|---|---|
| Hardware | Laptop, NVIDIA RTX 3050 6 GB laptop GPU, 16 GB RAM (most of it used by other apps) |
| Dataset | **PIO** (Boniche et al., *Scientific Data* 2026; [Zenodo 10.5281/zenodo.16686320](https://doi.org/10.5281/zenodo.16686320), CC-BY-4.0). Overhead 1080p images from a commercial and a prototype broiler house in Panama, weeks 1–6. Train 1,036 images / 253,430 birds; val 452 images / 73,859 birds; mean 245 birds per training image, max 1,151. |
| Model | YOLO11n (2.6 M parameters, 6.3 GFLOPs), COCO-pretrained, fine-tuned at 640 px, batch 4, AMP |
| Training | **2 epochs, about 3 minutes.** A 3rd epoch was stopped by Windows running out of committed memory (the other apps were using most of the 16 GB), so the epoch-2 checkpoint is reported. GPU never went above 54 °C (a guard pauses training at 83 °C). |
| Unseen test | PIO "Test 2025": 73 images of a **different flock recorded in 2025** (no labels, used for visual checks, counting and timing) |

## Results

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

## Real-time video test (CCTV stream, not still images)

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

**What the video adds beyond the image test:**
1. **Real time is confirmed on real CCTV footage.** The full stream-to-indices pipeline runs faster than real time on a laptop, at the sampling rate behaviour needs.
2. **Flock-level indices track real behaviour.** Activity rises and the immobility count falls when the flock wakes up after the light change (`timeseries.png`).
3. **Individual identity is the weak link.** With ~245 look-alike birds, IDs switch every few seconds. Individual-level claims ("this bird has been isolated for 20 min") need better tracking (higher fps, re-identification, or a close-up camera), or must stay zone-level.
4. **"Immobile" ≠ "sick".** Broilers rest most of the time, so a fixed 30-s rule flags half the flock (`demo_frame.jpg`). The anomaly rule must be **relative and baselined**: an individual immobile *while its zone is active*, over longer windows (10–30 min), against age/hour baselines. This is exactly Ala's "rest must not become an alert" rule.
5. **Data-quality gating is required.** Global brightness jumps (lights, auto-exposure) must suppress behaviour alarms for a few seconds (alarm suppression in ISA-18.2 terms). Logged separately, they also detect **lighting-programme faults**.

Files in `results/video_test/`:
- `summary.json`, `timeseries.csv`, `timeseries.png`;
- `demo_tracking.mp4`: 30 s annotated clip; red = flagged immobile;
- `demo_frame.jpg`;
- `lighting_event_frames.jpg`.

Run it:

```bash
# strip the 40-byte Hikvision IMKH header from a downloaded PIO video first (tail -c +41 in.mp4 > out.ps)
venv\Scripts\python scripts/video_test.py model/yolo11n_pio_epoch2.pt out.ps runs/video 180 5
# live camera: replace out.ps with rtsp://user:pass@<camera-ip>:554/Streaming/Channels/101
```

**Context from the literature:** the Ultralytics benchmark gives YOLO11n ≈ 88 ms per image on a **Raspberry Pi 5** (NCNN, 640 px), i.e. ≈ 11 fps. That is enough for 1–5 fps flock analytics on a ~100 € edge board.

## Files

```
cv-feasibility/
├── README.md                 this file
├── requirements.txt
├── configs/pio.yaml          dataset config (edit `path`)
├── scripts/
│   ├── train_pio.py          gentle fine-tune with GPU temperature guard
│   ├── evaluate.py           mAP, leakage-free mAP, counting error, zero-shot baseline, latency, example images
│   ├── dupcheck.py           near-duplicate check between train and val; writes val_clean.txt
│   ├── activity_speed.py     optical-flow / frame-difference activity index timing
│   └── video_test.py         real-time CCTV test: detect + track + zone activity + immobility flags
├── model/
│   └── yolo11n_pio_epoch2.pt fine-tuned broiler detector (5.5 MB)
└── results/
    ├── eval_results.json     all numbers above
    ├── eval_log.txt
    ├── training_epochs.csv   per-epoch losses and metrics
    ├── training_args.yaml
    ├── training_log_summary.txt
    ├── near_duplicate_check.txt
    ├── activity_index_speed.txt
    ├── predictions_test2025/ detections on the unseen 2025 flock (4 images)
    └── video_test/           real-time video results (summary, time series, plot, annotated clip)
```

## Reproduce (Windows)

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

## Limitations (say them on the poster)

- Only 2 epochs, and a single dataset from one country. A Tunisian house (camera height, lighting, dust, breed) will need local fine-tuning.
- Detection ≠ behaviour ≠ health. These tests prove the **sensing layer** and real-time operation on video. Immobility, huddling and heat-stress *anomaly rules* still have to be baselined and validated on video with event labels (Phase 2, Zaghouan footage). The naive 30-s immobility rule is deliberately shown failing.
- Timing is on a laptop. Edge-board timing is taken from the Ultralytics benchmark, not measured here.

## Attribution

Images in `results/predictions_test2025/` are derived from the PIO dataset (Boniche, Cruz, Rangel, Hidalgo-Rodríguez, Gómez-Donoso; CC-BY-4.0). The model in `model/` was fine-tuned on PIO.
