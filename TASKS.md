# TASKS — who does what

Shared reference between **Ala Jouili** and **Ahmed Mnasri**. Update it when a task is done or changes owner.
Detailed history and test results stay in [ROADMAP.md](ROADMAP.md).

| Person | Owns | Folders |
|---|---|---|
| **Ala** | Mobile app, plus the edge, cloud and firmware already built | `app/`, `backend/`, `edge/`, `firmware/`, `firebase/` |
| **Ahmed** | Computer vision model and its publisher | `cv-feasibility/` (and the future vision publisher) |
| **Both** | The interface between vision and control | `docs/vision-contract.md`, `shared/schemas/vision.schema.json`, `config/agent.yaml` (`vision`, `l3`) |

**Rule:** each person changes only their own folders. Shared files change only after both agree.

---

## Ahmed — computer vision

The camera has two jobs:
1. **Flock behaviour** (huddling, at the walls, activity, panting) → the edge corrects temperature and humidity.
2. **One chicken acting strangely** (still while others move, isolated, limping) → a red box and a short clip in the farmer's app. The farmer confirms or rejects it. Never name a disease.

### To do
- [ ] **Review and confirm vision contract v1** (`docs/vision-contract.md`, decision D7). Answer its 8 open points.
- [ ] **Build the live publisher**: one message about every 10 s per zone, MQTT topic `farm/{farm_id}/zone/{zone}/vision`, user `vision`, following `shared/schemas/vision.schema.json`.
- [ ] Send **`detections` (boxes) and `frame_wh`**, so that huddling and at-walls can be computed. Today's recording has no boxes.
- [ ] Set **`image_quality.ok`** in the publisher (lighting changes, auto-exposure). Today the adapter guesses it.
- [ ] Define the **unit and full scale of `activity`** (optical flow at 480 px).
- [ ] **Panting**: say whether and when the model can measure it. Until then, send `panting_fraction: null`.
- [ ] **Odd single chicken**: a relative, baselined rule (still while its zone is active, over 10–30 min), sent as `health_alerts`. Proposed: confidence ≥ 0.7, at most one alert per track per hour.
- [ ] **Clips**: ≤ 10 s, kept on the laptop or edge side, uploaded when the app asks.
- [ ] **Tracking**: IDs switch every few seconds with ~245 birds. Improve it (higher fps, re-ID, close-up camera), or keep single-bird claims for the small pilot pen.
- [ ] **Local data**: label about 200 frames from the pilot pen or the Zaghouan farm, split by day or by flock (never randomly), then fine-tune.
- [ ] **Pen layout**: draw the pen outline and the feeder and drinker areas once per camera. A bird at a feeder is not a bird escaping the heat.
- [ ] **Deployment (D4)**: choose the camera, run vision on the laptop, and keep its clock in sync with the Pi (messages more than 60 s off are ignored).

---

## Ala — mobile app (and the system already built)

### Mobile app
- [ ] Check the redesigned screens by hand on the phone with real data (haptics, touch tooltips).
- [ ] Sign in with the **farmer** account on a phone and test ack, manual control and the delivery report on the real project.
- [ ] **Show vision health alerts**: snapshot with the red box, the clip on demand, confirm or reject buttons.
- [ ] Update the bridge to send `error_c` and `band_c`, so that the app shows felt temperature and the correct band shading in history.

### Edge, cloud and hardware
- [ ] Check the Firestore database mode and location in the console.
- [ ] Compile the ESP32 target (`pio run -e esp32dev`) and replace the stub drivers.
- [ ] Move fan-stopped detection to the tachometer (HAL, firmware, vectors).
- [ ] Load real SMS numbers from `config/secrets.local.yaml`, and stop writing them into the committed firmware header.
- [ ] Decide GSM coverage (D10), buy the parts, run the Gate 1 bench test (`docs/bench_gate1.md`).
- [ ] Confirm D1, D2 and D3 (pen size, chick heating, fan) with the partner.
- [ ] Decide whether to keep or delete the stray `IAS_TSYP14/` clone.

---

## Together

- [ ] **Agree on the vision contract v1** (D7) and the deployment (D4), then mark them "decided" in `ROADMAP.md`.
- [ ] **First end-to-end run**: Ahmed's live publisher → Pi broker → edge (shadow mode) → app.
- [ ] **Health alert path**: camera flags one bird → event → push → farmer confirms or rejects in the app.
- [ ] **Gate 2**: annotate pilot video together and calibrate the `vision` and `l3` thresholds in `config/agent.yaml`.

---

## How we work

- Each person works on their own branch (`ala`, `ahmed`) and merges into `main` through a pull request.
- Pull `main` into your branch before opening a pull request.
- Tick a box here in the same pull request that finishes the task.
