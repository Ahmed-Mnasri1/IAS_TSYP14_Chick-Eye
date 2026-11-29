# Pi 4 with heatsinks and fan: rerun of the tests that heat held back

**2026-11-29, 19:45-21:27. Raspberry Pi 4 Model B 8 GB, no accelerator.** Same scripts, models and videos as
the fanless runs; the sample rate went up to 1 per second. All footage is unseen by the models: Big Broiler
055 and 091 are held-out videos (their camera setups appear in training), MVBroTrack is another farm and
another dataset. Scripts: `pi_rerun_cooled.sh`, `pi_identity_batch.sh`, `pi_virtual_camera_test.sh`.

## Summary

| Test | Fanless | With heatsinks + fan |
|---|---|---|
| Live replay, 1 sample/s, 480 px (`pi_angled_10min_1fps_cooled`) | 33 / 600 samples, 670 s paused for heat | **342 / 600**, no pause, 58.4 °C at the end |
| Same at 320 px (`pi_angled_10min_1fps_320_cooled`) | not run | **581 / 600** |
| Two cameras, 640 px (`mvbrotrack_sample1_dual_640_1fps_cooled`) | 1 pair every 5 s, 71.6 °C | **1 pair every 2 s** (300 / 600 slots), 58.9 °C |
| Two cameras, 320 px (`mvbrotrack_sample1_dual_320_1fps_cooled`) | not run | **600 / 600 pairs, 1 pair per second**, 55.5 °C |
| Subsystem harness: replay + ByteTrack + twin + clip buffer + messages, 480 px (`pi_subsystem_cooled_1fps`) | 0.2 samples/s, 73.5 °C, 30 s paused | **0.5 samples/s** (298 / 600), 64.3 °C, no pause, 2 playable clips, RAM flat (6 MiB drift) |
| Throttling, every run | flagged before cooling | `0x0` throughout, peak 66.7 °C |

**Cooling removed every thermal pause.** The Pi never throttled and stayed at or below 66.7 °C in 1 h 40 min
of back-to-back load.

## Why 480 px misses half the 1-s slots

In these live replays a separate thread decodes the **1080p video at the full 25 fps**, as a camera would
deliver it, so detection shares the four cores with decoding. Detection at 480 px then takes a median
1.1 s (subsystem with tracking: 1.25 s) instead of the 0.30 s measured with decoding alone in the
benchmark. At 320 px it takes 0.70 s and fits in one second. **For the pilot: 320 px, or a camera stream
at lower resolution or frame rate.** A CSI camera or an IP camera's substream would remove most of the
decoding cost; that is not measured yet.

## Tracking identity (`pi_identity_cooled/`, scored with `eval_identity.py`)

The tracker takes the newest frame each time it is free, while the 1080p video plays at 25 fps in a
separate thread. Matches are against the Big Broiler reference labels (IoU ≥ 0.5, Hungarian).

| | Overhead 091, 480 px | Overhead 091, 320 px | Angled 055, 480 px | Angled 055, 320 px |
|---|---:|---:|---:|---:|
| Tracking rate | 0.86 fps | 1.17 fps | 0.73 fps | 1.04 fps |
| Visible labelled birds matched | 3062 / 3160 (97 %) | 4255 / 4328 (98 %) | 48 / 80 | 16 / 113 |
| ID changes between consecutive updates | 1 / 2893 | **0 / 4064** | 3 / 34 | 0 / 13 |
| Same ID after 30 s | 40 / 45 | **41 / 43** | no eligible trial | no eligible trial |
| Same ID after 60 s | 29 / 36 | 29 / 37 | no eligible trial | no eligible trial |
| Peak temperature | 66.2 °C | 66.7 °C | 66.7 °C | 66.7 °C |

The fanless run (`pi_identity_replay/`, a different script, the publisher with a 5 fps target) reached
1.4 fps, 50/52 at 30 s and 36/48 at 60 s, but hit 83.7 °C. These new runs are slower although the Pi is
cooler: this script decodes every 1080p frame, the old one did not. That is a harness difference,
not a regression from cooling. Their rates are not comparable.

* **Overhead (marked birds, top view): identity holds.** At 320 px: 0 ID changes in 4064 consecutive
  pairs, 95 % of birds keep their ID over 30 s and 78 % over 60 s, at about 1 update per second.
* **Angled: not usable at 1 fps.** Only 16 of 113 visible birds matched at 320 px (48/80 at 480 px), and
  the labelled segments are too short for any 30/60-s check. Small, overlapping birds seen from the side
  need 480 px or more, and a higher rate than the Pi gives with full decoding.

## Virtual network camera (`pi_virtual_camera_cooled/`)

The laptop served MVBroTrack sample 1, camera 10 (a farm and dataset the models never saw) as a live MJPEG
stream at 25 fps, 1280x720, over the Ethernet link (`virtual_camera.py`, looping). The Pi ran the full
per-bird pipeline on `http://192.168.137.1:8090/stream.mjpg` for 10 minutes: `pilot_twin.py`, 320 px, all
five mark colours, panting model, windows saved for labelling. Frames the Pi was too slow for were lost,
as with a real camera.

| | Result |
|---|---|
| Samples, at 1 per second | **591 / 600** |
| Whole sample (detection + identity + twin + panting + saving) | median 806 ms |
| Detection | median 382 ms (decoding the stream shares the CPU) |
| Panting model | median 96 ms per bird |
| Frames read from the stream | 7907 of about 15000 sent (13 fps) |
| Temperature | peak 65.7 °C, never throttled |
| Bird windows saved for labelling | 1966 panting scores, 105 MB |
| Alerts | none; highest panting score 0.42 (threshold 0.5) |

**The pipeline keeps real time on a network camera.** Two caveats:

* **Identity is not meaningful on this footage.** These birds carry no Chick-Eye colour marks. Only
  "purple" matched well (median colour score 0.81). Red, blue and green were the nearest colour matches to
  unmarked birds (scores 0.03-0.22), and yellow was never seen. The per-bird timeline shows the pipeline
  runs; it does not show identity. That needs the marked pilot birds.
* The Pi read 13 of the 25 frames per second, so a 0.84-s panting window holds about 11 frames instead of
  21. The model was trained on 25-fps windows. Requesting 12.5 fps from the camera would make the windows
  consistent.

## What this changes

* The full per-bird pipeline also keeps real time on a live network stream (591 / 600 samples).
* Decision D4 holds: **a cooled Pi 4 runs the pilot pen at 1 sample/s at 320 px**, with one camera or
  two, without pauses or throttling.
* 480 px at 1 sample/s does not fit while the Pi also decodes 1080p at 25 fps. Use a lower-resolution
  stream, or sample every 2 s.
* Per-bird identity over minutes is credible from a **top-view camera on marked birds**, not from an
  angled view.

Not measured yet: a real camera, night or IR footage, a 24-hour run, and decoding cost with a camera
substream.
