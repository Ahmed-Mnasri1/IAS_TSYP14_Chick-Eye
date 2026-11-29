# Raspberry Pi 4 with heatsinks and fan: full validation

**2026-11-29. Raspberry Pi 4 Model B, 8 GB, Debian 13, Python 3.13, over SSH. No accelerator.** Every
number below was measured on the Pi; the result files are next to this report.

## Summary

| Test | Fanless (2026-11-12) | With heatsinks + fan |
|---|---|---|
| Detection + ByteTrack, ~225 birds, 640 / 480 / 320 px | 1.12 / 1.47 / 2.02 fps, 75 °C | **1.86 / 2.74 / 3.98 fps**, peak 53 °C |
| Full per-bird pipeline (`pilot_twin.py`, 320 px, panting) | not run | **1.35x faster than real time** |
| 1-hour soak of that pipeline | not run | **124 runs, peak 60.3 °C, never throttled, CPU at 1.8 GHz throughout** |
| Panting model, per bird (float ONNX, 4 threads) | not run | **33 ms** |
| 5-s evidence clip at 640 px, JPEG in RAM | not run | **1.6 MB RAM, 0.27 s export** |

The fanless Pi started its runs hot (71.6 °C), and its speed suffered for it. With cooling, the same model
on the same video runs 1.7 to 2.0 times faster.

## 1. Detection + tracking ([`pi4_benchmark_cooled/benchmark.json`](pi4_benchmark_cooled/benchmark.json))

YOLO11n multi-source, NCNN, ByteTrack, 60 frames of dense PIO footage (`0002.ps`, about 225 birds):

| Input | Model | Decode | fps | Temperature |
|---|---:|---:|---:|---|
| 640 px | 470 ms | 67 ms | 1.86 | 43.8 → 52.1 °C |
| 480 px | 300 ms | 65 ms | 2.74 | 50.6 → 51.6 °C |
| 320 px | 178 ms | 74 ms | 3.98 | 51.6 → 52.6 °C |

## 2. Where the time goes ([`pi4_stage_timing_cooled/stage_timing.json`](pi4_stage_timing_cooled/stage_timing.json))

| Input | Decode | Detection | Tracking | Total | fps |
|---|---:|---:|---:|---:|---:|
| 640 px | 67 ms | 361 ms | 77 ms | 527 ms | 1.90 |
| 320 px | 64 ms | 100 ms | 66 ms | 242 ms | 4.13 |

At 320 px detection is 41 % of the time, tracking 27 % and video decoding 26 %. The script also prints
"ceilings" (the speed if detection took no time: 6-7 fps; also without video decoding, as with a CSI camera:
10-13 fps). **Those are projections, not measurements**: no accelerator was used.

## 3. The per-bird pipeline ([`pi_pilot_twin_run/summary.json`](pi_pilot_twin_run/summary.json))

`pilot_twin.py` on a real 1080p farm clip (MVBroTrack camera 12, 30 s, 716 frames): every frame read (the
panting model needs the last 0.84 s), one sample per second with detection at 320 px, colour identity, the
twin, panting scores per bird, and the windows saved for labelling.

| Stage | Median |
|---|---:|
| Read one 1080p frame | 10.7 ms |
| Detection (320 px, NCNN) | 105 ms per sample |
| Panting model | 46 ms per bird (default threads, sharing the CPU with detection) |
| Saving the bird windows | 8.5 ms per sample |
| Whole sample (2 birds) | 232 ms |
| **30-s clip end to end** | **21.3 s** |

## 4. One-hour soak ([`pi_soak_20261129_1829/`](pi_soak_20261129_1829/soak_summary.json))

The same pipeline, back to back for 60 minutes, all five mark colours enabled. Files are processed as fast
as the Pi can, a harder load than a live camera at one sample per second.

![soak](pi_soak_20261129_1829/soak.png)

| | Result |
|---|---|
| Runs | 124 (each a full 30-s clip) |
| Temperature | median 56.9 °C, peak **60.3 °C**, last 10 min 57.7 °C (the Pi 4 throttles at 80 °C) |
| CPU clock | 1800 MHz at every 10-s sample |
| Throttle flags | `0x0` at every sample: never throttled, never under-volted |
| Time per 30-s clip | 21.7 s (first 10 runs) → 23.3 s (last 10): **still 1.29x real time at the end** |
| Detection | 113 → 131 ms; panting 48 → 57 ms per bird |

Runs slowed by about 7 % over the hour although the clock and the temperature were steady. The cause was
not found (memory, SD card, background processes are candidates); it does not threaten real time, but a
24-hour run on the pilot should log it.

## 5. Panting model: float vs INT8 ([`pi_panting_bench/bench.json`](pi_panting_bench/bench.json), [`panting_v3/int8_check.json`](panting_v3/int8_check.json))

| Per bird | 1 thread | 2 threads | 4 threads |
|---|---:|---:|---:|
| Float (5.9 MB) | 80 ms | 47 ms | **33 ms** |
| INT8 (post-training, static, QDQ) | 46 ms | 33 ms | 29 ms |

INT8 halves the accuracy on the held-out test videos (AP 0.295 → 0.16-0.17, two quantization attempts) for
10 % more speed at 4 threads. **The float model stays.** Quantization-aware training would be needed for INT8.

## 6. Evidence clip ([`pi_clip_bench/bench.json`](pi_clip_bench/bench.json))

5 s at 5 frames/s of the same farm video, `incident_ring_buffer.py`:

| Frames | Storage | RAM | Per frame | Export (clip + snapshot) | Clip |
|---|---|---:|---:|---:|---:|
| 1920x1080 | raw | 156 MB | 0.02 ms | 1.70 s | 4.4 MB |
| 1920x1080 | JPEG q80 | 13.7 MB | 29 ms | 2.23 s | 4.8 MB |
| 640x360 | raw | 17.3 MB | 0.02 ms | 0.17 s | 0.37 MB |
| **640x360** | **JPEG q80** | **1.6 MB** | **3.6 ms** | **0.27 s** | **0.52 MB** |

## What this settles for the pilot

* **The Pi 4 alone can run the five-bird twin in real time** at one sample per second: about 365 ms of
  processing per second for five birds (detection 105 ms, panting 5 x 46 ms, the rest 30 ms), plus about
  270 ms of frame reading, with a third of the time to spare. Decision D4 can be "Pi 4 for the pilot pen".
* **Cooling is required.** Fanless, the Pi reached 75 °C within a minute and ran 1.7-2x slower.
* Per-bird tracking for a whole commercial house (hundreds of birds, about 5 fps) is still out of reach:
  3.98 fps at 320 px on 225 birds, with tracking and decoding taking half the time.

Not tested here: a live camera (the Pi has none yet), night or infrared video, and a 24-hour run.
