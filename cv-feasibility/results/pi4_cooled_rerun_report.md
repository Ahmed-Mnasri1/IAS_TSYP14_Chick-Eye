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

## Rerun with a camera substream (`pi_substream/`, `pi_substream_rerun.sh`)

**22:28-23:39.** The tests above spent most of the CPU decoding 1080p at 25 fps. IP cameras offer a second,
smaller stream, so the same tests were rerun on 640x360 copies of the same videos (25 fps, same frames;
`ffmpeg -vf scale=640:360`), and the network camera was served at 12.5 fps (`virtual_camera.py --fps 12.5`),
at 1280x720 and at 640x360. Boxes are scaled back to 1080p for scoring.

| Test, 480 px detection | 1080p source | 640x360 source |
|---|---|---|
| Live replay, 1 sample/s | 342 / 600, detection 1114 ms | **594 / 600**, detection 236 ms |
| Subsystem harness (tracking, twin, clip buffer, messages) | 298 / 600, 1251 ms | **597 / 600**, 264 ms; RAM drift 5 MiB, 2 playable clips |
| Peak temperature, whole rerun | 66.7 °C | 69.6 °C, never throttled |

Identity, tracker taking the newest frame from a 25-fps playback:

| | Overhead 091, 480 px | Overhead 091, 320 px | Angled 055, 480 px |
|---|---:|---:|---:|
| Tracking rate (1080p source) | 0.86 fps | 1.17 fps | 0.73 fps |
| **Tracking rate (360p source)** | **3.58 fps** | **6.64 fps** | **3.47 fps** |
| Visible labelled birds matched | 12868 / 13274 (97 %) | 24314 / 24600 (99 %) | 154 / 381 (40 %) |
| ID changes between consecutive updates | 2 / 12648 | 2 / 24094 | 0 / 135 |
| Same ID after 30 s | **43 / 43** | **44 / 44** | no eligible trial |
| Same ID after 60 s | **36 / 39** | **38 / 41** | no eligible trial |

The fanless run (different script, 1.4 fps) had 50/52 at 30 s and 36/48 at 60 s. With the substream, 60-s
retention rises from 75 % to 92-93 %.

Network camera (MVBroTrack camera 10, unseen farm), full per-bird pipeline at 480 px:

| Stream at 12.5 fps | Samples | Whole sample | Detection | Panting per bird | Peak | Windows > 0.5 |
|---|---:|---:|---:|---:|---:|---:|
| 1280x720 | 574 / 600 | 514 ms | 240 ms | 54 ms | 64.8 °C | 0 |
| 640x360 | 575 / 600 | 511 ms | 248 ms | 55 ms | 61.8 °C | **22 (all "red")** |

The 25 missing samples are start-up (model loading counts inside the 10 minutes). Neither run raised an
alert. The footage has no panting labels, but at 360p the panting model gave 22 windows of one bird a score
above 0.5, against none at 720p and none at 1080p/320 px: smaller bird crops push the scores up. **Use the
720p stream for panting.** Identity on these unmarked birds is still not meaningful (see above).

### What the substream settles

* **480 px fits at 1 sample/s** once the Pi decodes a small stream: 594-597 of 600 samples, detection about
  0.25 s instead of 1.1 s.
* **Overhead per-bird tracking runs at 3.6 fps (480 px) to 6.6 fps (320 px)**, with 43/43 and 44/44 birds
  keeping their ID after 30 s.
* **Recommended pilot camera setting: 1280x720 at 12.5 fps**, top view, 480 px detection. It keeps the
  panting crops large enough and leaves half of each second free.
* The angled view stays weak (40 % of visible birds matched) even at 3.5 fps.

## Robustness: camera faults, two cameras at 480 px, power cut (2026-11-29/30)

### Camera drop and recovery (`pi_camera_faults/`, `pi_camera_fault_test.sh`)

`pilot_twin.py` at 480 px on the laptop's 720p, 12.5-fps network camera. `virtual_camera.py` now takes
`/control?drop=N` (the camera reboots: connections closed and refused for N s) and `/control?freeze=N` (the
connection stays open but no frame comes).

| | Result |
|---|---|
| **Before the fix**: 30-s camera reboot | **the pipeline stopped for good** after 55 s, with exit code 0 (so even a "restart on failure" service would not restart it) |
| After: 30-s reboot | lost at once, back **within 1 s** of the camera returning |
| After: 30-s freeze | detected after 5.7 s (new 5-s read timeout), back when the camera returned |
| After: 2-minute outage | back within 1 s |
| Whole 8-minute run | 286 samples, 534 ms per sample, memory flat (595-604 MiB) |

The fix: network sources open with 5-s open/read timeouts; on a lost source the pipeline retries every 2 s,
records each outage, and clears the panting buffer so no window mixes frames from both sides of a gap.
`--status-every N` writes a heartbeat line (samples, time per sample, temperature, memory, outages).

### Two cameras at 480 px (`mvbrotrack_sample1_dual_480_1fps_cooled/`)

MVBroTrack cameras 12 and 9 at 960x540: **601 / 600 pairs at 1 pair per second**, peak 64.3 °C, never
throttled. (1080p input at 640 px had given 1 pair every 2 s.)

### Boot service and power cut (`pi_power_cut/`, `chickeye-twin.service`, `chickeye_twin_service.sh`)

The pipeline runs as a systemd user service (lingering, so no login and no root needed), restarts on
failure, waits for the camera, and writes each start to its own folder. The Pi was then unplugged without
shutting down and plugged back in 10 s later.

| | Result |
|---|---|
| SSH reachable after power came back | 51 s |
| Service started | **by itself, 18.5 s after boot**; camera reached 6 s later |
| Files of the run that was cut | last ~15 s of the timeline lost; the status and temperature logs ended in a block of zero bytes. The SD card and system were fine |
| **Found: wrong clock after a cold boot** | the Pi has no battery clock and booted 3.5 min in the past; NTP then corrected it, and the pipeline saw a 3.5-min jump (223 s for 1 sample) |

Fixes: the pipeline now times everything with the monotonic clock from its start time, and the service
waits up to 2 minutes for the clock to synchronise (it goes on without it offline, and notes it). On the
pilot, offline, the twin's absolute times would still be off after a power cut: a battery RTC (on the Pi
5, or a module for the Pi 4) or the ESP32's time would solve it. Data should be flushed more often or sent
off the Pi, so a power cut loses seconds, not minutes.

### Long run (stopped at 8.9 h of a planned 24 h)

Started 2026-11-30 00:19 as the boot service (480 px, 720p 12.5-fps network camera, panting, heartbeat
every minute) and stopped by hand at 09:11 when Pi testing ended; results in `pi_soak/`.

| | Result |
|---|---|
| Run time | 31,919 s (8.9 h), no crash, no restart |
| Samples | 28,814 = 0.96 per second outside the outage (target 1) |
| Camera outage | 1, 05:28 to 06:02 (34 min, laptop network unreachable); reconnected by itself |
| Memory (RSS) | 596 to 613 MiB, first hour 600, last hour 606: no leak |
| Temperature | 51 to 77.4 °C (median 72.5); throttle flags 0x0, ARM clock 1.8 GHz throughout |
| Time per sample | 430 ms at start, rising to about 970 ms after 2 h, then flat to the end |

The time per sample doubled over the first two hours while the Pi warmed from 58 to 71 °C, with no
throttling reported, and the frames read fell from 12.5 to about 2.4 per second as the loop got busier.
The 1-sample-per-second target was still met, but with almost no headroom. The cause was not
isolated (laptop stream, growing per-bird state and heat are all possible); a pilot should run 320 px
or a lower sample rate until it is. Not tested: the full 24 h, and a real camera instead of the laptop
stream.
