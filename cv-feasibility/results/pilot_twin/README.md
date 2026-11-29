# Per-bird twin for the pilot pen: first results

**2026-11-29.** Code: [`scripts/pilot_twin.py`](../../scripts/pilot_twin.py) (the twin) and
[`scripts/pilot_twin_markcheck.py`](../../scripts/pilot_twin_markcheck.py) (this check). Plan: `urgent.md`, plan A.

Each pilot chick carries a livestock-marker colour on its back. The colour is the bird's identity, so
the twin needs no re-identification model and no tracker. A bird hidden behind another keeps its
history when it reappears. Every second the twin logs each bird's position, speed over 60 s, zone
(feeder, drinker, other), time since it last fed and drank, distance to its nearest flock-mate, a
position-based state (feeding, drinking, moving, resting), the climate, and the relative-mode
behavioural alerts (inactive, isolated, posture compared with the other birds).

## Check on real farm video, before any chick is marked

**REAL VIDEO + synthetic marks.** MVBroTrack sample 1, camera 10: a real broiler pen, 30 s, 130 birds,
red and cyan lighting. Five real birds got a blotchy, partly transparent paint patch with pixel noise,
drawn from the dataset's ground-truth boxes. The real detector (yolo11n multisource, 960 px) and the
twin then ran at 5 frames/s, and the ground truth scored each colour assignment.

| Mark colour | Correct bird | Wrong bird | Missed |
|---|---:|---:|---:|
| blue | 140 | 0 | 0 |
| green | 98 | 0 | 0 |
| yellow | 7 | 0 | 0 |
| red | 0 | 1 | 0 |
| purple | 0 | 40 | 1 |
| **all** | **245 (85 %)** | 41 | 1 |

* **Blue, green and yellow: 245 of 245 correct** whenever the bird was detected.
* **Purple failed** because this farm already sprays pink-magenta marks on many of its own birds, and
  the purple range catches them. Red was almost never judged: that bird sat at the fisheye edge.
* Without our paint, the same frames still get 3.6 colour assignments per frame: those are the farm's
  own real marks (visible in `markcheck_default/markcheck_frame.jpg`).
* The detector found the painted birds in only 40 % of frames (60 % not detected). Most of them sat at
  the edge of a fisheye lens, seen at an angle. The pilot camera looks straight down on a 0.5 m2 pen;
  measure this again on the first pilot recording.
* A "robust" scoring (grey-world white balance, back minus rim) was tested and made things **worse**:
  30 % correct ([`markcheck_robust/`](markcheck_robust/markcheck.json)). A global white balance cannot
  remove a cast that differs from one side of the pen to the other. It stays an option, off by default.

Files: [`markcheck_default/markcheck.json`](markcheck_default/markcheck.json),
`markcheck_default/markcheck.mp4` (annotated replay), `markcheck_default/markcheck_frame.jpg`.

## Rules for the pilot, from this check

1. **Choose mark colours nothing else in the pen has**: no other marked birds, no coloured feeders or
   drinkers. Run `--calibrate` on an empty-pen recording first: any colour that already scores is out.
2. **White light.** A red heat lamp or a coloured LED tints whole birds. If the brooder lamp is red,
   use a white lamp during recordings or point the camera away from it.
3. **Five well-separated hues** for five birds; blue, green and yellow are proven here. Red and purple
   must be checked on the pilot (see 1).
4. **Re-spray every 3 to 4 days**: chicks grow new feathers and the mark fades.

## Run it on the pilot

```powershell
cv-feasibility/.venv/Scripts/python cv-feasibility/scripts/pilot_twin.py --source 0 --birds blue,green,yellow,red,purple --zones cv-feasibility/configs/pilot_zones.json --climate climate.csv --out cv-feasibility/results/pilot_twin/day1 --video-out
```

`--source` takes a file or a camera index. `zones.json` holds the feeder and drinker rectangles as frame
fractions: `{"feeder": [[x0, y0, x1, y1]], "drinker": [[...]]}`. `climate.csv` has columns
`ts,t_c,rh_pct`. Outputs: `timeline.csv` (one row per bird per second), `alerts.jsonl`, `summary.json`,
`annotated.mp4`.

Speed and state need 60 s of history; the first minute reads `warming_up`. `panting` stays empty
until the panting model exists (plan A, days 3 to 8).

Laptop CPU: 70 ms per frame at 640 px. On the Pi 4 the same model ran at 2.02 fps at 320 px
(`ERRATA.md`), enough for 1 sample per second.
