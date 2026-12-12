# tools/video: the "simulation réelle" video

Builds `video/simulation_reelle.mp4` (1080p, 3 min, English subtitles burned in and as a soft track
`video/simulation_reelle.en.srt`) from a **live run of our own software**. Nothing in the video is scripted
by hand except the camera moves, the cards and the subtitles: every number, alarm, MQTT message, SMS and
app screen comes from the run.

## What runs

| Part | What it is |
|---|---|
| Mosquitto (port 1886) | the repo's ACL (`edge/mosquitto/acl`), one throw-away password per run |
| `spg.runtime.edge_main --sim-clock` | the edge runtime: agent L1, climate monitor, events, alarm acks |
| `edge_api_farm_clock.py --camera video:...demo_tracking.mp4` | SQLite log + camera hub on Ahmed's recording. Only **his** detections (YOLO11n + ByteTrack, burned into the recording) are shown: the hub draws no boxes from the simulated pen's vision messages |
| `live_run.py` | the simulated world (`SimWorld`: house, ESP32 safety controller, flock, faults), paced on the wall clock; the real Firebase bridge on the Firestore emulator; a recorder of every MQTT message, world state and SMS |
| Firebase emulators | Firestore + Auth, project `demo-spg` (never the real project) |
| The app | the real Flutter app (web build, emulator), in Chromium at phone size, driven by Playwright |

The story is `scenario_video.yaml`: day-10 chicks, a warm day, the fan breaks at 14:00 (repaired 14:15),
the 3S pack reaches 11.1 V in the evening, and at 18:00 the weather warning for tomorrow's cold night is pushed.
At 13:25 the farmer taps "Why?" in the Control tab after the fan goes up to 60 %. The simulated farmer is off:
**the acknowledgement is a tap in the real app**. SMS are simulated (`SimSms`): no real SMS is sent.

Weather: `live_run.py` runs the edge's real `WeatherService` on the farm clock with a **simulated forecast**
(`video.weather` in the scenario; no Open-Meteo call). FCM is not reachable from the emulator, so the 18:00 push is
drawn over the phone from the run's own `notify` message (title and body as sent).

Clocks: the farm runs on simulated time (×8 to ×200). The bridge uses the farm's clock, each app command's
`created_at` (stamped by the emulator in wall time) is moved onto it by its real delay, and the browser's clock
is set to the farm's time (Playwright `clock.setFixedTime`), so the app's "2 min ago" and offline banner are right.

Only the bought parts are drawn (`docs/hardware/`, `docs/hardware/shopping_list.md`). The 3D scene is procedural (Three.js,
no downloaded models). `assets/logo.svg` is a placeholder mark: replace it with the real logo if there is one.

## Regenerate

```bash
# once
cd tools/video && npm install && npx playwright install chromium && cd ../..
cd app && flutter build web --release --no-web-resources-cdn --dart-define=SPG_EMULATOR=true \
    --dart-define=SPG_FIRESTORE_PORT=8085 -o "$(pwd)/../tools/video/work/web" && cd ..   # absolute -o path

node tools/video/record_live.mjs            # ~12 min: the live run -> tools/video/work/live/
node tools/video/render.mjs --stills 20,85,92   # check frames -> tools/video/work/stills/
node tools/video/render.mjs                 # the video -> video/simulation_reelle.mp4 (+ .en.srt)
node tools/video/render.mjs --from 77 --to 107  # a part only -> tools/video/work/preview.mp4
```

Needs: Mosquitto (`MOSQUITTO_DIR`, default `C:\Program Files\mosquitto`), Java (emulators), ffmpeg, the
`edge/.venv` with `edge` and `backend` installed, Flutter. Ports 1886, 8085, 9099, 8090, 8096-8098 free.

| File | Role |
|---|---|
| `scenario_video.yaml` | the story, plus the wall-clock pacing of the live run (`video:`) |
| `live_run.py` | farm side of the live run (world, bridge, recorder, `/status` for the browser) |
| `record_live.mjs` | starts everything, records the app (CDP screencast, each frame tagged with farm time) |
| `render/story.js` | video time → farm time, cards, subtitles, camera shots, part callouts |
| `render/main.js`, `render/index.html` | the 3D pen and the screen layout, one frame per `renderAt(t)` |
| `render.mjs` | logs → `work/data.json`, renders every frame, ffmpeg |
