# Jury demo runbook (2026-12-03)

The circuit: [`wiring/final_circuit.png`](wiring/final_circuit.png) (source [`final_circuit.svg`](wiring/final_circuit.svg)).

Three moments, all automatic:

| Moment | Presenter does | What happens | Time |
|---|---|---|---|
| Huddle | Push the figures together in the middle of the pen, hand out of view | Fan drops to minimum (relay: on 1.2 s of every 6 s instead of 3.6 s), the app's fan % and **Why?** change | ~10–20 s |
| Odd chicken | Take one figure away from the others and lay it on its side, hand out | Red box **FLIPPED** on the live view, urgent push "A chick is down" with the frame (bird boxed in red) in **Alerts** | ~2 s after the hand leaves, + 2 s report, + cloud |
| Internet cut | `bash tools/demo_internet.sh off` on the Pi | The ESP32 texts every number in `secrets.local.yaml`: `SPG zone 1 CRITICAL internet_lost: farm box offline …`, the screen shows `!! internet_lost / No internet SMS on` | ~10 s (bridge) + ≤10 s (heartbeat) + 10 s = **20–30 s** |

Restore with `bash tools/demo_internet.sh on`. Acknowledge the bird alert in the app after each rehearsal.

## Why a new detector for the prints

The YOLO model was trained on real broilers; it misses the plastic prints. `pi_live_watch.py figures`
uses `cv-feasibility/scripts/figure_detector.py` instead: the figures are found by colour against the
floor (Lab distance), touching figures are split by size so a huddle still counts 5, and each figure
gets a stable id. Everything after it (huddling index, alerts, MQTT contract, app) is unchanged. Say
it honestly if asked: *the barn model is YOLO; the table exhibit uses a colour detector because plastic
chickens are not chickens*.

The odd-chicken rule (`posture_watch.py`): a figure **isolated** from a flock that stays together
(nearest neighbour ≥ 3× further than the others' and ≥ 2.5 figure sizes) **and** with a changed
silhouette (≥ 1.2× the learned standing size) → "fallen" after 2 s. A clearly larger silhouette alone (1.45× / 1.6×) →
"fallen" after 3 s. Isolated alone → "isolated" after 6 s. Nothing is judged while a hand is in view.

## Once: ESP32 with the SMS gateway

1. Gateway phone (Android, SIM with credit): install **SMS Gateway for Android**, *Local server* on,
   note port / user / password; turn on its Wi-Fi hotspot.
2. Copy `config/secrets.local.example.yaml` to `config/secrets.local.yaml`: the farmer's number(s), the
   hotspot name and password, the app's login. Never commit it.
3. On the PC:
   ```powershell
   edge\.venv\Scripts\python edge\tools\export_firmware_config.py
   edge\.venv\Scripts\pio run -d firmware -e esp32dev_lilygo_2wire_demo -t upload
   edge\.venv\Scripts\pio device monitor -b 115200
   ```
   Expect `SMS: phone gateway, 1 recipient(s)`, `HW: … battery=0 … link=uart2 (rx 13, tx 33)` and
   `FAN: relay on/off cycle 6000 ms, config DEMO`. If the screen shows `sms_unavailable`, the ESP32 is not
   on the hotspot or the gateway app is closed.

## Once: the pen

- Camera straight above the pen, figures fully in view. A **dark mat** under the figures is the safest
  floor; the light wood works (tested on the Pi photos) if nothing else is inside the ROI.
- ROI = the floor only, as frame fractions `x0,y0,x1,y1`. No cable, wall edge or paper inside it.
- Even light, no direct sun patch moving across the floor.

## Every time: start on the Pi (one terminal each, or services)

```bash
cd ~/chickeye
python -m spg.runtime.serial_link --port /dev/serial0 --mqtt-port 1883 --password "$ESP_MQTT_PASSWORD"
python -m spg.runtime.edge_main --demo --port 1883 --password "$EDGE_MQTT_PASSWORD"
python -m bridge.main --host 127.0.0.1 --port 1883 --key "$SPG_FIREBASE_KEY" --password "$SPG_BRIDGE_PASSWORD"
python cv-feasibility/scripts/pi_live_watch.py figures --demo --expected 5 --roi 0.1,0.1,0.9,0.9 \
    --mqtt-host 127.0.0.1 --mqtt-password "$SPG_VISION_PASSWORD" --bind 0.0.0.0
```

(`edge_main` and `bridge.main` from `edge/` and `backend/` as in [demo live.md](../demo%20live.md); for
the phone's live picture also start `edge_api.main --camera url:http://127.0.0.1:8090/raw.mjpg`.)

`--expected` must be the number of figures in the pen (the edge expects `bird_count: 5` from `config/farm.yaml`, ±2).

**Start with the figures standing apart for 3 s**: the detector learns one figure's size and colour
(`figures_calib.json`, kept for the next start). The console then prints
`n=5 … | #1:short 44 area 2500 …` every 2 s.

Live view for the jury: `http://<pi-ip>:8090/` (green boxes, red **FLIPPED** / **ISOLATED**).
`--bind 0.0.0.0` opens it on the LAN without a token: use it only on the demo network.

## Rehearse (3 times in a row)

On a laptop, with the Pi's feed (`ssh -L 8090:127.0.0.1:8090 pi@<pi-ip>` if bound to loopback):

```powershell
cv-feasibility\.venv\Scripts\python cv-feasibility\scripts\demo_calibrate.py figures http://127.0.0.1:8090/raw.mjpg --roi 0.1,0.1,0.9,0.9 --save calib.jpg --save-mask mask.png
```

It prints exactly what the edge computes: `huddling 0.0 spread` → `huddling 0.8 HUDDLED` (threshold
0.55), each figure's `short/area` ratio, `isolated [id]`, `HAND IN VIEW`. Check:

- spread: 5/5, huddling well under 0.55; huddled: still 5/5 (or ≥3), well over 0.55;
- the flipped figure: ratios ≥ 1.2 and `isolated` → red within ~2 s on the live view;
- `mask.png`: white figures on black, no floor texture. If the floor shows through, raise
  `--figure-thresh` (e.g. 20); if a figure is missing pieces, lower it (e.g. 10).

## If something fails on stage

- Fan does not move: the app's **Control** tab, manual %, then back to Automatic.
- No red box: lay the figure flatter and further away; the "isolated" rule still fires after 6 s.
- No push: the phone's internet; the alert is still in the Pi console (`SENT fallen #10 to the edge`).
- No SMS: the gateway phone's hotspot and app; the ESP32 screen says `SMS off` if no number was flashed.

## Not verified here

Built and tested on the PC: the detector and alert rule (synthetic overhead video + your Pi photos), the
edge/app path (unit tests), the `internet_lost` alarm (Python and C++ tests, both firmware builds
compile). **Not yet run on the box**: the real camera height and light, the relay cycle on the real
fan, the SMS through the gateway phone. Rehearse all three before the jury.
