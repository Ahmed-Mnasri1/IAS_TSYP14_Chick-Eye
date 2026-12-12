# Errata: poster (Phase 1) and technical report (Phase 2)

The submitted files are not edited: `poster/final.pdf` and `phase2/rapport_phase2.pdf` stay as
submitted. This page lists what in them is wrong, ambiguous or superseded, with the figure to use
from now on (in the final report, the pitch and the Q&A). Checked 2026-11-28.

| # | Where | Submitted text | Correction | Source |
|---|---|---|---|---|
| 1 | Poster §8 (key figures) | "0.88 mAP50 on 452 **test** images" | 452 **validation** images (PIO val split), model trained 2 epochs. A near-duplicate check found ~15 % of these images close to training images; on the 329 clean images mAP50 is 0.888. The Phase 2 report already says "validation". | `cv-feasibility/README.md`, `cv-feasibility/results/eval_results.json` |
| 2 | Poster §8 | "≈ 7 fps, same model on a Raspberry Pi 5 [18]" | This is the figure published by Ultralytics [18] for a Pi 5, not our measurement. **Our measurement, Raspberry Pi 4B, NCNN, detection + ByteTrack on ~225 birds:** 1.12 / 1.47 / 2.02 fps at 640 / 480 / 320 px fanless (start at 71.6 °C), **1.86 / 2.74 / 3.98 fps with heatsinks and a fan** (2026-11-29). A later stage-timing run at 640 px gave 1.92 fps (inference 360 ms vs 816 ms). Per-bird tracking needs about 5 fps, so on a Pi 4 we run flock indices only and sample at 0.2 fps to stay below the thermal limit. See "Pi 4 speed" below. | `cv-feasibility/results/pi4_benchmark/benchmark.json`, `results/pi4_stage_timing/stage_timing.json`, `docs/pi_subsystem_validation.md` |
| 3 | Poster §6, report §4 (comparative matrix) | Option C scores 4.15 (poster), 4.00 (report) | Both are correct for their date. The report lowered C's "feasible by Dec 2026" score from 4 to 3 after the Pi 4 benchmark (item 2) showed per-bird tracking does not run in real time on the pilot hardware. C still ranks first under every weight tripled. | report §4 |
| 4 | Poster §9 / report §8 (impact) | "≈ 4,400 TND/yr saved", "≈ 1,100 kg/yr" (poster), "≈ 825 kg/yr" (report) | These are **estimates transferred from the literature**, not measurements: a 16.5 % mortality cut from [11] applied to a 10,000-bird farm. 1,100 kg (poster) is feed not wasted on birds that would die; 825 kg (report) is live weight not lost; they measure different things. Energy savings are a separate, simulated benefit: see [`docs/economics.md`](docs/economics.md). | `docs/economics.md` |
| 5 | Poster §3 / report §3 (patents) | "Closest: US 11,744,223 B2 steers air outlets from the posture a camera sees" | **Correct**, verified on [Google Patents](https://patents.google.com/patent/US11744223B2/en): Zhejiang University, *Self-adaptive precise ventilation system for livestock and poultry house*, granted 2023-09-05. Its cameras detect presence and standing/lying per pen area and set the air-outlet valves. Our difference: T and RH fused into felt temperature, the same camera verifies the result, an independent ESP32 safety layer with SMS, and single-bird alerts to the farmer. | Google Patents |
| 6 | Poster §9 | "< 2 min: time to spot heat or cold stress" | Measured in simulation for equipment faults through the controller (fan stop 20 s, power cut 5 s) and for climate alarms. Not yet measured for camera-detected behaviour on real birds. | `experiments/SCORECARD.md` |

## Pi 4 speed: one set of numbers

Since 2026-11-29 the Pi has heatsinks and a fan ([`cv-feasibility/results/pi4_cooled_report.md`](cv-feasibility/results/pi4_cooled_report.md)).

| Figure | What it is | Use it for |
|---|---|---|
| **1.86 / 2.74 / 3.98 fps** at 640 / 480 / 320 px | detection + tracking on ~225 birds, Pi 4 with heatsinks + fan, peak 53 °C | **the headline Pi 4 figures** |
| 1.35x real time | the five-bird pilot twin (detection at 320 px, identity, panting) on a 1080p clip; 1 h soak, peak 60 °C, never throttled | pilot pen feasibility |
| 1.12 / 1.47 / 2.02 fps | same as the first row, fanless, 75 °C (2026-11-12) | "before cooling" only |
| 1.92 fps at 640 px | an earlier fanless stage-timing run | superseded |
| 0.2 fps | the sampling rate chosen on the fanless Pi to avoid throttling | superseded |
| 6-7 fps | stage-timing projection if detection cost nothing (no accelerator was tested) | never as a measurement |
| ≈ 7 fps | Ultralytics' published Pi 5 figure [18] | literature only, never as ours |

## Withdrawn

[`docs/design/newideas.md`](docs/design/newideas.md) (2026-11-17) was a brainstorm. Several of its numbers are not supported by our
experiments (TDH −45 %, fault detection in 8–10 min, "SIL-1"). Use [`experiments/SCORECARD.md`](experiments/SCORECARD.md) instead.
