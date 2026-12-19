# Jury demo runbook (2026-12-03)

The circuit: [`wiring/final_circuit.png`](wiring/final_circuit.png) (source [`final_circuit.svg`](wiring/final_circuit.svg)).

Three moments, all automatic:

| Moment | Presenter does | What happens | Time |
|---|---|---|---|
| Huddle | Push the figures together in the middle of the pen, hand out of view | Fan drops to minimum (relay: on 1.2 s of every 6 s instead of 3.6 s), the app's fan % and **Why?** change | ~10–20 s |
| Too hot | Push the figures against the edges of the mat (at least 10 of 14), hands out | Fan to **100 %**; the app's and the jury screen's **Why?** say "birds press against the walls". Back on the mat: 60 % again. Thresholds are first guesses: calibrate on the exhibit (`dispersion_on`, `wall_margin_frac` in `config/demo.yaml`) | 4 s + 10 s dwell |
| Odd chicken | Take one figure away from the others and lay it on its side, hand out | Red box **FLIPPED** on the live view, urgent push "A chick is down" with the frame (bird boxed in red) in **Alerts** | ~2 s after the hand leaves, + 2 s report, + cloud |
| Phone offline | Turn the farmer phone's **mobile data and Wi-Fi off** (keep the SIM on: no airplane mode), flip a chicken | No push can arrive, so nobody acknowledges it: the ESP32 texts `SPG zone 1 CRITICAL bird_down: chick down (flipped) …`. Acknowledged in the app within 20 s = no SMS | 2 s + 20 s + gateway ≈ **25 s** |
| Internet cut | `bash tools/demo_internet.sh off` on the Pi | The ESP32 texts every number in `secrets.local.yaml`: `SPG zone 1 CRITICAL internet_lost: farm box offline …`, the screen shows `!! internet_lost / No internet SMS on` | ~10 s (bridge) + ≤10 s (heartbeat) + 10 s = **20–30 s** |
| Camera blocked | Cover the lens with a hand or a cap (or a strip of matte tape for "dusty") for 10 s | Red banner **NO VISION** on the live view, push "Camera blocked" (high), the LCD shows `NO VISION: covered` / `clean / check camera` every 12 s. Uncover: `Camera sees again` | **8 s** of blocked view + report |
| Pi brain down | On the PC: the backup server is running (below). On the Pi: `bash ~/spg/tools/demo_stack.sh brain-down` | Camera and ESP32 link switch to the PC: LCD `BACKUP SERVER ON / Pi edge offline`, critical push "Backup in charge", the app's Camera tab now plays from the PC, boxes and red flipped chick still work. `brain-up`: they go back to the Pi, and the alert turns to "returned" in the app (~20 s) | switch **≤ 3 s** after the broker stops (at once if only the edge dies) + bridge start ≈ 10–15 s for the push |

Restore with `bash tools/demo_internet.sh on`. A chick flipped while the Pi has no internet is texted after 5 s.

The room temperature is shown on the ESP32 screen only: in the demo build it never moves the fan (no cold lockout, no heat/cold emergency) and the app logs temperature alerts without pushing them. Only two alerts are texted: `bird_down` and `internet_lost`. Acknowledge the bird alert in the app after each rehearsal.

## Why a new detector for the prints

The YOLO model was trained on real broilers; it misses the plastic prints. `pi_live_watch.py figures`
uses `cv-feasibility/scripts/figure_detector.py` instead: the figures are found by colour against the
floor (Lab distance), touching figures are split by size so a huddle still counts 5, and each figure
gets a stable id. Everything after it (huddling index, alerts, MQTT contract, app) is unchanged. Say
it honestly if asked: *the barn model is YOLO; the table exhibit uses a colour detector because plastic
chickens are not chickens*.

The odd-chicken rule (`posture_watch.py`, demo mode), two ways to turn red:

1. **Flipped, anywhere** (in the flock, touching another, or alone): from above a print on its back or
   upside down is a compact, wide blob, elongation < 1.45 and short side ≥ 1.35× a standing print
   (measured 1.21–1.38 / ×1.48–1.78), unlike any standing print (≥ 1.55 side-on, ≥ 1.98 facing the
   camera) → "fallen" after 2 s.
2. **Away from the flock and odd-shaped** (nearest neighbour ≥ 2× the others' spacing and ≥ 2.5
   figure sizes; wider, larger or lying across the image) → "fallen" after 2 s. This catches a print
   lying **on its side** along a diagonal, which stays long and thin like a standing one turned that way.

A figure standing far apart (≥ 3× the others' spacing) → "isolated" after 6 s. Nothing is judged
while a hand is in view. On stage: flip the figure onto its back for a sure red box; laid on its side,
move it two hand-widths away from the others.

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

## Every time: the battery pack (3 × 18650 in series, no BMS)

Nothing in the pack protects each cell, and the three cells are not a matched set. So:

- Charge **each cell alone** in a single-cell charger (4.1–4.2 V). Never charge the pack through its two wires.
- Before and after each rehearsal, measure each cell: recharge any cell under **3.3 V**; stop when the pack is under **10.5 V**.
- The 3 A fuse sits right on the pack's + wire, before anything else. Tape any torn cell wrapper (the metal can is −).
- Don't leave it powered without someone watching it. The 2S BMS board (HX-2S-D20) must **not** be fitted to these 3 cells.

## Once: the pen

- Tested setup (2026-12-03): **14 figures on a dark mat**, Pi Camera fixed at an angle above the pen,
  ROI `0.1,0.18,0.95,0.98`. The light plywood alone does **not** work: the cream PLA is the same colour.
  The camera must not move once the ROI is set (tape or clamp it).
- An angled camera is fine: sizes are corrected for perspective, and a figure on its side is caught by
  its tilt (standing 1–7° from vertical in the image, lying 50–60°; `--tilt-deg 30`). For a camera
  straight overhead pass `--tilt-deg 0`, since standing figures then face any direction.
- ROI = the floor only, as frame fractions `x0,y0,x1,y1`. No cable, wall edge or paper inside it.
- Even light, no direct sun patch moving across the floor.

## Every time: start on the Pi (one terminal each, or services)

One command starts everything in the background (broker, serial link, edge `--demo`, bridge, camera
watch, edge API on :8080 for the app's Camera tab and the bird-alert clips), one log per process in
`~/spg/logs/`. The fan only follows the camera when the DHT22 reads: with no temperature the ESP32
holds minimum ventilation (`NO_SENSOR_HOLD`) whatever the edge asks. Passwords come from `~/spg/secrets.env`; the camera's
outline and count from `DEMO_ROI` / `DEMO_EXPECTED` (default `0.03,0.1,0.97,0.97` and 14):

```bash
bash ~/spg/tools/demo_stack.sh up        # down | status
```

The Pi runs it by itself 30 s after every boot (user crontab: `@reboot sleep 30 && … demo_stack.sh up`,
output in `~/spg/logs/stack.log`), so powering the box on is enough. `crontab -r` removes it.

The Pi needs internet for the app (the bridge queues alerts until it is back) and for its clock: with
no internet its clock drifts, and Firebase refuses a wrong clock. The same processes by hand:

```bash
cd ~/chickeye
python -m spg.runtime.serial_link --port /dev/serial0 --mqtt-port 1883 --password "$ESP_MQTT_PASSWORD"
python -m spg.runtime.edge_main --demo --port 1883 --password "$EDGE_MQTT_PASSWORD"
python -m bridge.main --host 127.0.0.1 --port 1883 --key "$SPG_FIREBASE_KEY" --password "$SPG_BRIDGE_PASSWORD"
python cv-feasibility/scripts/pi_live_watch.py figures --demo --expected 14 --roi 0.1,0.18,0.95,0.98 \
    --mqtt-host 127.0.0.1 --mqtt-password "$SPG_VISION_PASSWORD" --bind 0.0.0.0
```

(`edge_main` and `bridge.main` from `edge/` and `backend/` as `tools/demo_stack.sh` starts them; for
the phone's live picture also start `edge_api.main --camera url:http://127.0.0.1:8090/raw.mjpg`.)

`--expected` must be the number of figures in the pen (the edge expects `agent.vision.expected_birds: 14` from `config/demo.yaml`, ±2; `farm.yaml` keeps 5 for the simulator).

**Start with the figures standing apart for 3 s**, none touching: the detector learns one figure's size,
colour and the perspective (`figures_calib.json`, kept for the next start; delete it if the camera
moves). The console then prints `n=14 … | #1:short 55 area 4900 …` every 2 s.

Live view for the jury: `http://<pi-ip>:8090/` (green boxes, red **FLIPPED** / **ISOLATED**).
`--bind 0.0.0.0` opens it on the LAN without a token: use it only on the demo network.

## Before going on stage: check, reset, jury screen (added 2026-12-10)

- `bash ~/spg/tools/demo_stack.sh check` (9 s): broker, edge, cloud, ESP32, vision (figures counted),
  camera API, backup server and internet, each OK / WARN / FAIL with what to do. `READY` = go.
- `bash ~/spg/tools/demo_stack.sh reset` (~1 min) between rehearsals: a fresh stack (no flagged bird,
  no huddle memory, fan back to the baseline), then the check.
- Jury screen, on the projector: open
  `http://<Pi Wi-Fi IP>:8080/jury#api=<SPG_API_TOKEN>&pi=<Pi Wi-Fi IP>:8080&backup=<PC hotspot IP>:8080`
  (the token stays in the browser: the part after `#` is never sent). Live video with boxes, fan,
  air and felt temperature, the decision's reason, birds counted, alerts of the last 3 hours, and
  who is in charge. On `brain-down` it moves to the backup server by itself, and back after `brain-up`.

## Backup server on the PC (failover demo, added and rehearsed 2026-12-10)

The Pi keeps its camera and its wire to the ESP32 (they cannot move), so "the Pi is down" means its
**brain** stops: broker, edge, cloud bridge and camera API (`brain-down`). The camera program and the
ESP32 link stay up, follow the edge's heartbeat (`edge/spg/runtime/failover.py`) and switch to the
backup server's broker on the PC; the PC runs the same edge in backup role, the bridge and the API.

Once on the PC:
1. Install Mosquitto for Windows (mosquitto.org/download). The script starts its own broker on port
   1884 (the "Mosquitto Broker" Windows service may keep 1883).
2. `scp interstellar@192.168.137.192:spg/secrets.env secrets/backup.env` (same passwords as the Pi).
3. Allow port 1884 (MQTT from the Pi) and 8080 (the app's camera) through the Windows firewall for
   Python and Mosquitto, on the network the phone uses.

Every time, in a PC terminal at the repository root (keep it open):

```powershell
edge/.venv/Scripts/python tools/backup_server.py --pi 192.168.137.192 --lan-url http://<PC address the phone reaches>:8080
```

It prints `BACKUP SERVER standby`. Then `brain-down` on the Pi prints `TAKEOVER` here within seconds;
`brain-up` on the Pi, and ~20 s later `Pi back`. Add `--sms --sms-host <phone IP>` to also text the
farmer from the PC (only when the PC is on the gateway phone's hotspot).

The Pi must run the stack deployed on 2026-12-10 or later (`bash tools/deploy_to_pi.sh`): the camera and
the link get `--mqtt-backup-host` / `--backup-host 192.168.137.1` from `demo_stack.sh`
(`BACKUP_HOST=` empty turns failover off). The ESP32 needs the firmware of the same day for the LCD
messages (env `esp32dev_lilygo_2wire_demo`); with the old firmware everything works but the LCD
keeps its usual pages.

## The three-step story, with no PC (rehearsed 2026-12-04)

Power: phone hotspot "OPPO Reno5" on with SMS Gateway open, then the Pi (power bank) and the circuit.
The Pi starts the stack by itself (`@reboot` crontab, about 30 s) and joins the hotspot; the app shows
data after about 1.5 min. The Ethernet cable is SSH only (no gateway on eth0).

1. **Huddle.** Start with the 14 figures spread (fan 60 %), then push them into one tight group in the
   middle. After 4 s of huddling (`huddling_sustain_s`): a huddling push with photo, and the fan drops
   to 20 % (measured about 10-15 s from huddle to slow fan).
2. **Flipped chick.** Take one figure out, put it on its back a hand's width away from the group. Within
   about 2 s: "chick down" push, red box in the app's camera screen. Acknowledge in the app: the box
   turns green and no SMS leaves. A flip inside a tight huddle is not judged (the crops hold
   neighbours: false alarms).
3. **No internet.** Turn off mobile data (hotspot stays on): "internet lost" SMS within about 20 s.
   Stand the flipped chick up for 5 s and flip it again: "chick down" SMS about 5 s after the alert,
   since the app cannot be reached.

Camera rules: do not move it once calibrated (`~/chickeye/figures_calib.json`, one figure about
5,000 px). Moved: spread the 14 figures, none touching, all inside the grey frame, for about 20 s; it
learns again. Keep figures out of the dark bottom strip of the mat (a figure in shadow is not seen).
Check from the phone on the hotspot: `http://<pi>:8090` shows the boxes and "chickens 14/14".

## Rehearse (3 times in a row)

On a laptop, with the Pi's feed (`ssh -L 8090:127.0.0.1:8090 pi@<pi-ip>` if bound to loopback):

```powershell
cv-feasibility\.venv\Scripts\python cv-feasibility\scripts\demo_calibrate.py figures http://127.0.0.1:8090/raw.mjpg --roi 0.1,0.18,0.95,0.98 --save calib.jpg --save-mask mask.png
```

It prints exactly what the edge computes: `huddling 0.0 spread` → `huddling 0.8 HUDDLED` (threshold
0.55), each figure's `short/area` ratio, `isolated [id]`, `HAND IN VIEW`. Check:

- spread: 14/14, huddling well under 0.55 (measured 0.33); huddled: still 14/14 (≥12), over 0.55
  (measured 0.66, `comfort_nn_frac: 0.12` in `config/demo.yaml`);
- the flipped figure, apart from the others: red within ~3 s on the live view (a figure lying
  against another reads as huddling, by design);
- `mask.png`: white figures on black, no floor texture. If the floor shows through, raise
  `--figure-thresh` (e.g. 20); if a figure is missing pieces, lower it (e.g. 10).

## If something fails on stage

- Fan does not move: the app's **Control** tab, manual %, then back to Automatic.
- No red box: lay the figure flatter and further away; the "isolated" rule still fires after 6 s.
- No push: the phone's internet; the alert is still in the Pi console (`SENT fallen #10 to the edge`).
- No SMS: the gateway phone's hotspot and app; the ESP32 screen says `SMS off` if no number was flashed.

## What was verified, and where

First built and tested on the PC: the detector and alert rule (synthetic overhead video and photos
from the Pi), the edge/app path (unit tests), the `internet_lost` alarm (Python and C++ tests, both
firmware builds compile). Then run on the box: the camera, the three-step story and both SMS
(`bird_down`, `internet_lost`) on 2026-12-04; the Pi crash with a flipped chick during the backup
server's takeover on 2026-12-10. This is a table exhibit with printed figures: it shows the alert and
safety chain, not the vision's accuracy on live birds.

The fan can also run on an IBT-2 (BTS7960) H-bridge instead of the relay, for real speed control:
env `esp32dev_lilygo_ibt2_demo` (wiring in the comment above it in `firmware/platformio.ini`). Its
minimum duty (`SPG_FAN_MIN_DUTY`, 25 %) is a default until the fan's stall point is measured.
