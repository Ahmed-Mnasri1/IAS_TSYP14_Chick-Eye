# Live jury scenario — Smart Poultry Guardian

On the table are the assembled box, 14 3D-printed chickens on a dark mat, a camera above the pen, the Raspberry Pi, the ESP32, the temperature display, the fan, and a phone running the installed Android app. The phone is unplugged. The Pi runs the software inside the exhibit in **demo mode** (`edge_main --demo`, `vision_publisher.py --demo`). Follow [the setup and rehearsal guide](demo%20live.md) before presenting.

The story: **the camera sees what the thermometer cannot.** Chicks that huddle feel cold, for example in a draught the probe never feels. The camera spots it and the box cuts ventilation by itself. The same camera also watches each bird and tells the farmer when one is down.

| Moment | Presenter action | What the jury can verify |
|---|---|---|
| 1. Baseline | Start with the 14 figures spread over the pen, all standing. Open **Live** on the phone. Read the air temperature on the box, then the temperature, fan output and RPM on the phone. | The display and the app show the same system. The fan runs at the demo baseline of **60 %**, or higher if the room is warm, and is clearly audible. Say the RPM aloud. |
| 2. The camera drives the fan | Say: “Chicks that feel cold huddle together. Watch the fan.” Ask a judge to push the 14 figures together in the middle, touching, each still visible from above. Take your hands out of view. | After about **10–20 s** the fan **audibly slows** to minimum ventilation, **20 %** (never lower: air quality). Nobody touched the phone. On **Live**, the fan output and RPM drop within the next telemetry update or two. **Why?** says the behaviour on camera set it. |
| 3. Spread out, back to normal | Ask the judge to spread the figures out again. | After about **10–20 s** the fan speeds back up to the baseline. The box closes the loop: camera → Pi agent → ESP32 → fan → tachometer. |
| 4. A chicken is down | Say: “Now one bird falls ill.” Lay **one** figure on its side, away from the others. Take your hand out of view. | After about **10–15 s** the phone gets a push notification, **“A chick is down”**. Open it in **Alerts** to show the bird's box on the frame and the clip. **Acknowledge** it: the farmer's answer goes back to the Pi. |
| 5. (Optional) Farmer override | In **Control**, set a manual percentage and confirm, then return to **Automatic**. | The fan follows the phone. In manual mode the camera no longer acts on the fan: the farmer always has the last word. |

**What exactly causes each change?**
- *Fan (moment 2):* the detector finds the figures; every 2 s the Pi computes a huddling index from their nearest-neighbour spacing. When it stays above the threshold for 10 s, the agent drops the fan to its lowest stage and sends that command to the ESP32. The ESP32 still enforces its own safety limits.
- *Fallen bird (moment 4):* the 14 figures are the same print, so each one is compared with the others. A figure whose silhouette is much deeper or larger for 8 s is reported. A figure that the detector stops seeing, where something still lies on the floor, is reported after 10 s. Picking a figure up and carrying it away does not count as a fall, and neither does a figure touching others in a huddle.

**Say this honestly if asked.** Demo mode cuts every delay from minutes to seconds. It also lets the camera act on huddling without the temperature's agreement: the box sits in a room, so the temperature never agrees. On a farm, the same layer needs the thermometer to agree, holds a behaviour for 5 minutes, and runs in shadow mode until it has been validated on real birds. The fallen-bird rule is calibrated on the printed figures. It shows the alert path (camera → Pi → cloud → phone). It is not a validated detector of sick birds. See `config/demo.yaml` and `cv-feasibility/scripts/posture_watch.py`.

**If a scene fails live:** the camera reading is visible in `demo_calibrate.py` output during rehearsal only. On stage, fall back to moment 5 (manual control) for the fan, and to the Camera tab's existing alerts for the farmer notification.
