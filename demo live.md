# Standalone box and wireless Android phone

Use [the presenter’s scenario](scenario.md) with the physical controller and the normal Android release app. The Firebase-backed route needs internet on the Pi and phone. No laptop, USB debugging, emulator or PC-to-phone connection is needed at the venue.

## 1. Prepare the box

The camera feeds the Pi. A separate USB serial link carries commands and telemetry between the Pi and ESP32. The ESP32 reads the temperature probes, drives the display and fan PWM, and reads the fan tachometer. The fan uses its own specified 12 V supply. Have the team member responsible for the assembled hardware verify the approved [wiring](docs/wiring/guide.md) and perform the [bench tests](docs/bench_gate1.md). Check temperature and RPM on the physical box before connecting the app.

## 2. Prepare the phone once

On a build computer, install Flutter and the Android SDK, including SDK Platform 36, Platform-Tools, Build-Tools and Command-line Tools. Complete Android SDK setup and verify the Android toolchain with `flutter doctor -v`. From the project’s app directory run:

```powershell
flutter pub get
flutter build apk --release
```

On the current Windows machine Flutter is at `C:\Users\ahmed\flutter_sdk\bin\flutter.bat`. Transfer `app/build/app/outputs/flutter-apk/app-release.apk` to the handset using a trusted private file transfer. Open the APK, allow installation for that source if Android asks, and launch it. A team member with an Android build environment can supply the APK ahead of time. The phone itself needs only the installed app and network access.

## 3. Configure accounts and network

- Use the existing Firebase project `smart-poultry-guardian`. The Android client configuration is already in the repository. No AI API key is needed.
- The project owner must provide the Pi’s Firebase bridge credential through a private channel. Store it on the Pi outside Git, readable by the bridge account, and set `SPG_FIREBASE_KEY` to its path. The expected local file `secrets/firebase-key.json` was absent on the reviewed PC. Keep the admin credential off the phone.
- Enable email/password authentication, verify the project’s Firestore rules, and give the presenter’s Firebase UID the `farmer` role in the existing `farms/zaghouan-01` membership map. Preserve existing members. Sign in on the phone with this account. Use the ordinary sign-in screen for live data.
- Put the Pi and phone on a rehearsed internet-connected network. A small router or hotspot works if devices can reach each other. Firestore carries state and controls. The live camera picture additionally needs a reachable Pi LAN address. A router with a reserved Pi address makes that reproducible.

## 4. Start the real services on the Raspberry Pi

Install the repository, its Python edge and backend packages (including MQTT, pyserial and Firebase Admin), the vision runtime and model, and Mosquitto with the project MQTT users and ACLs. Configure each process under a service manager to start at boot, with its working directory, Python environment, credentials and restart policy. The following are process entry points, each running independently. Substitute the actual serial device, camera index and installed model path. Run from the repo root with its packages installed. Keep one broker port consistent across all services (1883 below).

```bash
python -m spg.runtime.serial_link --port "$ESP_SERIAL" --mqtt-port 1883 --password "$ESP_MQTT_PASSWORD"
python -m spg.runtime.edge_main --demo --port 1883 --password "$EDGE_MQTT_PASSWORD"
python cv-feasibility/scripts/vision_publisher.py "$VISION_MODEL" 0 --demo --host 127.0.0.1 --user vision --password "$SPG_VISION_PASSWORD" --farm-id zaghouan-01 --zone 1 --imgsz 320 --device cpu
python -m bridge.main --host 127.0.0.1 --port 1883 --key "$SPG_FIREBASE_KEY" --password "$SPG_BRIDGE_PASSWORD"
```

`--demo` on both processes is what lets the camera drive the fan and flag a fallen figure (see [the scenario](scenario.md)). The edge prints `DEMO MODE` at start. It merges `config/demo.yaml`: camera acts on huddling alone, decision every 3 s, 10 s holds, fan baseline 60 %. The publisher reports every 2 s with tracking and the fallen-bird watch. Remove `--demo` for anything other than the jury demo. Use the real project configuration and wall clock. Clear emulator environment variables. For a live picture on the phone, configure the edge camera API and the bridge’s `SPG_CAMERA_LAN_URL` and `SPG_CAMERA_TOKEN` using the [camera guide](docs/camera.md). Verify the phone opens the stream. If vision and streaming both need the same USB camera, arrange one capture source with a feed both processes can consume, and test them together. A recent cloud snapshot alone does not prove live video.

## 5. Qualify the exact exhibit

1. Cold-boot the box with the laptop disconnected. Verify the display, fresh phone telemetry, and automatic mode. Compare **air temperature** on both displays, rather than comparing air temperature with the app’s felt-temperature estimate.
2. With the exact print material, background, camera height and jury lighting, stop the publisher and run `python cv-feasibility/scripts/demo_calibrate.py "$VISION_MODEL" 0 --imgsz 320`. Repeat spread → huddle → spread. All five figures must be counted when spread, and "spread" must read well under `huddling_on` (0.55), "huddled" well over. Tune `agent.vision.comfort_nn_frac` and `agent.l3.huddling_on` in `config/demo.yaml` until both hold with margin. The model was validated on real birds, not plastic figures. If the count collapses when figures touch, leave a small gap and retest. Then lay one figure on its side, away from the others. Its `short/area` ratios should rise above 1.45 / 1.6 while the standing figures stay near 1.0, *or* the count should drop to 4 with the fallen figure still on the floor. A floor that contrasts with the figures helps both.
3. Restart the publisher with `--demo`. Play moments 2–4 of the scenario three times in a row. Time each fan change and each phone notification. The firmware sends telemetry every 10 s, so the phone shows the new RPM 10–20 s after the fan audibly changes. Acknowledge each "A chick is down" alert on the phone, otherwise the next fall on the same figure is not pushed again. The "A chick is down" title needs an APK built from this commit. An older APK shows "A chick looks unusual".
4. Request a different fan setting on the phone. Verify requested and applied values, physical rotation, and a corresponding RPM change. Return to Automatic. Repeat with the phone unplugged. An applied percentage is a control output. RPM is the independent speed measurement.
5. Time the display updates. The configured telemetry period is 10 seconds. Mode, alarm and running-state changes bypass routine cloud throttling once sampled. Fan-percentage changes are coalesced over about 10 seconds, and routine temperature updates can take about 60 seconds plus network delay. Record actual timing in rehearsal before promising a response time.
6. If the screen stays stale, check in order: local display → ESP32 serial telemetry → Pi broker and bridge → internet and Firebase project → signed-in farm membership. If values update but commands are disabled, verify the farmer role and online state. If only RPM is missing, verify the tachometer on the bench.

The assembled box, recognition of the printed figures, installed handset and full wireless path require hands-on verification. A successful rehearsal ends with the box recovering after a power cycle and the phone displaying a new physical RPM without any PC present.
