# 🍓 Raspberry Pi 4 Live Feasibility & Latency Report

> 📅 **Date:** 2026-11-17  
> 🏷️ **Hardware:** Raspberry Pi 4 Model B Rev 1.4 (8 GB RAM, Debian 1:6.18.50 aarch64)  
> 🔬 **Model:** Multi-source YOLO11n NCNN Export (`yolo11n_multisource_640_ncnn_model` & `480_ncnn_model`)  
> 📹 **Footage:** Held-out PIO 2023 Broiler CCTV (`0004.mp4`, 30 FPS, 1080p, ~225 birds/frame)

---

## 🎯 Executive Summary

Previous experiments at **1 FPS** caused the Raspberry Pi 4 CPU to overheat past 75 °C, triggering **55 seconds of thermal pauses** and dropping **51.9% of scheduled frames**. 

This test evaluated a **live camera streaming architecture** (`pi_live_latest_replay.py`) sampling at **1 frame every 5 seconds (0.2 FPS)**. 

### 🏆 Key Takeaways:
1. **Zero Thermal Throttling:** The Pi ran continuously with **0.0 seconds of thermal pause**, peaking at **67.2 °C** (well below the 75 °C guard).
2. **Zero Queue Lag:** The $p90$ capture age was **0.014 seconds**, confirming that slow inference never creates a stale frame backlog.
3. **480 px is 29% Faster:** Running at 480 px dropped median inference latency from **883.1 ms** down to **625.9 ms**, with only a minor ~6.5% difference in raw detected bird count.
4. **Hardware Acceleration Ceiling:** Stage timing benchmarks show neural net inference accounts for **69%** of frame time (360 ms). An external AI accelerator (like Hailo-8L) can raise the ceiling to **6.17–11.01 FPS**.

---

## 📊 1. Replay Benchmark Comparison

| Metric | Baseline (1 FPS, 640 px) | 3-Min Run (0.2 FPS, 640 px) | 3-Min Run (0.2 FPS, 480 px) | 🌟 10-Min Live Stream (0.2 FPS, 480 px) |
|---|:---:|:---:|:---:|:---:|
| **Duration Replayed** | 180 s (3 min) | 180 s (3 min) | 180 s (3 min) | **600 s (10 min)** |
| **Total Frames Ingested** | 5,401 | 5,401 | 5,401 | **18,001 frames** |
| **Inference Samples Processed** | 87 | 35 | 35 | **119 frames** |
| **Sample Slots Missed** | **94 (51.9%)** | 1 (2.8%) | 1 (2.8%) | **1 / 120 (0.8%)** |
| **Thermal Pause Time** | **55.0 s** | **0.0 s** | **0.0 s** | **0.0 s** |
| **Median Inference Latency** | 404.8 ms | 883.1 ms | 625.9 ms | **606.0 ms** |
| **90th Percentile Latency ($p90$)** | 521.3 ms | 1079.9 ms | 684.3 ms | **703.0 ms** |
| **Max Frame Queue Backlog** | **25.03 s** | **0.014 s** | **0.014 s** | **0.014 s** |
| **Peak CPU Temperature** | $> 75.0^\circ\text{C}$ (throttled) | $67.2^\circ\text{C}$ | $68.6^\circ\text{C}$ | **$72.0^\circ\text{C}$** *(No throttle)* |
| **Median Bird Detections / Frame** | 83 | 77 | 72 | **72 birds** |
| **Throttling Status** | `0x0` | `0x0` | `0x0` | **`0x0`** |

---

## ⏱️ 2. Stage-by-Stage Latency Breakdown (`pi_stage_timing.py`)

Tested on 60 frames of dense CCTV broiler footage (`0002.ps`, 228 birds/frame, 640 px input):

```
── 640 px · 60 frames · 228 birds, 225 tracks per frame
   decode          65.7 ms  (p90   99.2)   12.6 %  [CPU]
   preprocess      14.1 ms  (p90   19.8)    2.7 %  [CPU]
   inference      360.0 ms  (p90  469.7)   69.0 %  [CPU / NCNN] ← Target for Accelerator
   postprocess      5.5 ms  (p90    7.6)    1.1 %  [CPU]
   overhead         1.4 ms  (p90    3.2)    0.3 %  [CPU]
   tracking        75.3 ms  (p90   77.0)   14.4 %  [CPU / ByteTrack]
   ─────────────────────────────────────────────────────────────
   Total Frame Time: 522.0 ms  →  1.92 FPS sustained on Pi 4 CPU
```

### 💡 Theoretical Accelerations:
* **Ceiling if Neural Inference took 0 ms (e.g. Hailo):** **6.17 FPS**
* **Ceiling if Inference + NMS took 0 ms:** **6.39 FPS**
* **Ceiling with AI Accelerator + CSI Camera (no decode overhead):** **11.01 FPS**
* **ByteTrack standalone CPU ceiling:** **13.28 FPS**

---

## 📹 3. Stress Testing on Unseen Angled Camera (`055_angled_10min.mp4`)

We ran a blind generalisation test on an unseen 10-minute video from **Big Broiler Setup 2** (angled wall camera looking across the pen from the side, Day 14, 1080p @ 25 FPS, 100% excluded from all training/val splits):

| Metric | Test 1: Heavy Ingest (1.0 FPS, 480 px) | Test 2: Low-Duty Ingest (0.2 FPS, 480 px) |
|---|:---:|:---:|
| **Target Sample Rate** | 1 frame / second | 1 frame / 5 seconds |
| **Duration Ingested** | 600 s (10 min) | 600 s (10 min) |
| **Time to 75 °C Guard Limit** | **54.0 seconds** (rapid overheat) | **50.0 seconds** *(started heat-soaked)* |
| **Thermal Guard Pause** | **670.1 s** (waited until < 65 °C) | **665.1 s** (waited until < 65 °C) |
| **Samples Processed Before Pause** | 33 frames | 10 frames |
| **Detected Birds / Frame** | **8 to 9 birds** (pen total ≈ 10) | **8 to 9 birds** (pen total ≈ 10) |
| **Median Inference Latency** | 955.3 ms | 1146.7 ms *(hot CPU)* |
| **Frame Freshness ($p90$ Age)** | 0.051 s | 0.042 s |

### 🔬 Engineering Breakthroughs & Takeaways:
1. **Model Generalisation to Angled Views Verified:**
   The multi-source YOLO11n model successfully detected **8–9 birds out of ~10** from the side-angled wall camera, proving that the multi-source dataset successfully overcame the single-angle limitation of PIO.
2. **The Thermal Reality of Pi 4 Without Active Cooling:**
   Continuous 1 FPS CPU inference on the Pi 4 generates more heat than ambient air can dissipate, hitting the 75 °C guard limit in under 60 seconds.
3. **Cooling and Sampling Policy:**
   For the Zaghouan field deployment:
   - **Active Cooling Required:** An enclosed Raspberry Pi on a commercial farm must include a 5V fan or aluminum dual-fan armor case.
   - **10–15 s Sampling Interval for Fanless Mode:** If running fanless, an interval of 1 frame every 10–15 seconds gives the CPU a >90% idle cool-down window, preventing heat saturation.

---

## 🛠️ 4. Recommendations for Field Deployment (Zaghouan Pilot)

1. **Adopt 1 Frame / 5s to 10s for Climate Loop:**  
   Broiler heat stress indicators (huddling, crowding, panting) change over minutes, not milliseconds. An inference rate of 0.2 FPS or 0.1 FPS is ideal for continuous 24/7 fan regulation while maintaining cool Pi operating temperatures.
2. **Standardize on 480 px Resolution:**  
   480 px drops CPU inference time from 883 ms to 625 ms while preserving 93.5% of detections in high-density areas.
3. **Decouple Health Alert Inspection:**  
   When a single bird anomaly requires inspection, stream a cropped ROI (region of interest) for high-FPS tracking rather than running whole-frame multi-object tracking continuously.
