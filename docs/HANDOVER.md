# Handover: build, run, test, deploy and demo Smart Poultry Guardian

For Ala and Ahmed, to work on the project without an AI assistant. Every command is for **Windows
PowerShell**, run from the repository root unless a step says `cd`:

```powershell
cd "C:\Users\TUF GAMING\Desktop\tsyp"      # or wherever you cloned github.com/Ahmed-Mnasri1/IAS_TSYP14
```

Commands call programs by their path (`edge\.venv\Scripts\python`), so you never need to "activate" a
virtual environment. Longer explanations live in each part's README; this page is the short path.

| Part | Folder | Language | Detailed doc |
|---|---|---|---|
| Edge: agent, simulator, MQTT runtime | `edge/` | Python | `edge/README.md` |
| Edge API + Firebase bridge | `backend/` | Python | `backend/README.md` |
| ESP32 safety controller | `firmware/` | C++ (PlatformIO) | `firmware/README.md` |
| Farmer app | `app/` | Flutter | `app/README.md` |
| Firestore rules and emulator tests | `firebase/` | Node.js | `backend/README.md` (Firebase bridge) |
| Vision (Ahmed) | `cv-feasibility/` | Python | `cv-feasibility/README.md` |
| All settings | `config/` | YAML | comments in each file |
| Phase 2 report, slides, demo plan | `livrable 2/` | | `livrable 2/demo_plan.md` |

---

## 0. Never commit these

| What | Why |
|---|---|
| `config/secrets.local.yaml`, `firmware/include/spg_secrets_local.h` | real SMS numbers, hotspot and gateway passwords |
| `secrets/`, `firebase-key*.json`, `*service-account*.json` | the Firebase admin key |
| `edge/mosquitto/passwd` | MQTT passwords |
| `*.mp4` in `video/` and `livrable 2/` | too big (the video is rebuilt, see §7) |

All of them are in `.gitignore`. Before every commit, check what you are adding:

```powershell
git status --short
git diff --cached --name-only        # after git add: nothing from the table above may appear
```

Put phone numbers only in `config/secrets.local.yaml`, never in docs, code or tests.

---

## 1. Install the tools (once per PC)

| Tool | Version used | Check |
|---|---|---|
| Git | any recent | `git --version` |
| Python | 3.11 (3.10+ works) | `py -3.11 --version` |
| Flutter | 3.47 stable (in `C:\src\flutter`) | `flutter --version` |
| Android SDK | from Android Studio (`C:\Android\Sdk`) | `flutter doctor` |
| Node.js | 20+ | `node --version` |
| Java | 17+ (Temurin), for the Firebase emulators | `java -version` |
| MSYS2 with g++ (`C:\msys64\ucrt64\bin`) | for the firmware tests on the PC | `C:\msys64\ucrt64\bin\g++.exe --version` |
| Mosquitto | 2.x (`winget install EclipseFoundation.Mosquitto`) | `& "C:\Program Files\Mosquitto\mosquitto.exe" -h` |
| ffmpeg | only for the demo video | `ffmpeg -version` |

Then the project's own dependencies:

```powershell
# Python: one virtual environment for edge + backend + PlatformIO
py -3.11 -m venv edge\.venv
edge\.venv\Scripts\python -m pip install -e "edge[dev,mqtt]"
edge\.venv\Scripts\python -m pip install -e "backend[dev,bridge,camera]"   # bridge = Firebase, camera = Camera tab
edge\.venv\Scripts\python -m pip install platformio

# Firebase emulator tools
cd firebase; npm install; cd ..

# Flutter packages
cd app; flutter pub get; cd ..
```

If `py -3.11` fails with "Failed to launch ...python.exe", call Python by its full path instead, e.g.
`& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv edge\.venv`.

---

## 2. Test everything

Run all of this before every push to `main`. Times are on our laptop.

| Suite | Command | Expected (26 Nov 2026) | Time |
|---|---|---|---|
| Edge | `cd edge; .venv\Scripts\python -m pytest -q; cd ..` | 371 passed | ~17 min |
| Backend | `edge\.venv\Scripts\python -m pytest -q backend\tests` | 86 passed, 5 skipped | ~4 min |
| App | `cd app; flutter analyze; flutter test; cd ..` | no issues, 176 passed | ~2 min |
| Firestore rules | `cd firebase; npm test; cd ..` | exit 0, 10 tests | ~1 min |
| Firmware (PC) | see below | 51 test cases pass | ~2 min |
| Firmware (ESP32 build) | see below | `SUCCESS` for each env | ~1 min each |
| Vision (Ahmed) | `edge\.venv\Scripts\python -m pytest -q cv-feasibility\tests` | 19 passed | seconds |

Firmware tests need test vectors made by the Python reference first (once, and again after changing
the safety logic or a scenario):

```powershell
cd edge; .venv\Scripts\python tools\export_vectors.py; cd ..      # ~45 s, ~110 MB, git-ignored
cd firmware
$env:PATH = "C:\msys64\ucrt64\bin;$env:PATH"                     # host g++ for the native tests
..\edge\.venv\Scripts\python -m platformio test -e native          # C++ = Python, tick by tick
..\edge\.venv\Scripts\python -m platformio run -e esp32dev         # the pilot firmware builds
cd ..
```

Other build envs: `esp32dev_uart2`, `esp32dev_minimal`, `esp32dev_full`, `esp32dev_sim800l`
(`firmware/README.md` says when to use each).

Optional, slower:

```powershell
$env:SPG_MQTT_ALL = "1"; cd edge; .venv\Scripts\python -m pytest -q; cd ..; Remove-Item Env:SPG_MQTT_ALL   # + scenario replays over Mosquitto
cd firebase; npm run test:bridge; cd ..        # the bridge against the Firestore emulator
cd firebase; npm run test:app; cd ..           # the real app in Chrome, end to end (needs $env:CHROMEDRIVER)
```

If a test fails: read the first failure, not the last line. `-x` stops at the first one
(`.venv\Scripts\python -m pytest -q -x`), `-k name` runs only matching tests.

---

## 3. Run the system on one PC (no hardware)

### 3.1 One simulated scenario (fastest)

```powershell
cd edge
.venv\Scripts\python -m spg.sim.run scenarios\fan_failure.yaml
```

Writes `runs\<scenario>-<time>\` at the repo root: telemetry, every agent decision with its reasons,
events, SMS and `kpi.json`. Other scenarios are in `edge\scenarios\`.

### 3.2 The full stack over MQTT (edge + simulated ESP32 + app)

Once: create the MQTT users (choose the passwords; the file is git-ignored).

```powershell
cd edge\mosquitto
$mp = "C:\Program Files\Mosquitto\mosquitto_passwd.exe"
& $mp -c -b passwd edge   <edge pw>
& $mp -b passwd esp32-z1 <esp32 pw>
& $mp -b passwd bridge   <bridge pw>
& $mp -b passwd sim      <sim pw>
cd ..\..
```

Then one PowerShell window each:

```powershell
# 1. broker
cd edge\mosquitto; & "C:\Program Files\Mosquitto\mosquitto.exe" -c mosquitto.conf -v
# 2. edge runtime, following the simulator's clock
cd edge; .venv\Scripts\python -m spg.runtime.edge_main --sim-clock --password <edge pw>
# 3. the simulated world: pen, ESP32 controller, camera, farmer
cd edge; .venv\Scripts\python -m spg.runtime.esp32_sim_main scenarios\fan_failure.yaml --esp32-password <esp32 pw> --sim-password <sim pw>
```

If the Mosquitto Windows service already holds port 1883, use the bench broker on 1884 instead
(`bench_pc.conf`, and add `--port 1884` to each Python command).

### 3.3 The app against the Firebase emulator (no account)

```powershell
# window 1
cd firebase; npx firebase emulators:start --only firestore,auth --project demo-spg
# window 2: the bridge copies the farm into the emulator
cd backend; $env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8085"; ..\edge\.venv\Scripts\python -m bridge.main --password <bridge pw>
# window 3
cd app; flutter run -d chrome --dart-define=SPG_EMULATOR=true
```

### 3.4 The app alone, in demo mode (no farm, no Firebase)

```powershell
cd app; flutter run -d chrome --dart-define=SPG_DEMO=true
```

On a phone, tap **Try the demo farm** on the sign-in screen. The demo is a simulated day computed
on the phone; it touches no real data and says so in a banner.

---

## 4. The phone app

### 4.1 Build and install

```powershell
cd app
flutter build apk --release                     # -> build\app\outputs\flutter-apk\app-release.apk
$adb = "C:\Android\Sdk\platform-tools\adb.exe"
& $adb devices -l                                # the phone must show "device" (USB debugging on)
& $adb install -r build\app\outputs\flutter-apk\app-release.apk   # -r: update, keeps the app's data
```

With two phones plugged in, add `-s <serial>` (from `adb devices`) after `& $adb`.

**Signing.** The release build is signed with the PC's own debug key (`%USERPROFILE%\.android\debug.keystore`).
An app installed from one PC cannot be updated from another PC: `adb install -r` then fails with
`INSTALL_FAILED_UPDATE_INCOMPATIBLE`. Either build on the PC that installed it, copy that
`debug.keystore` to the other PC, or uninstall first (`& $adb uninstall tn.tsyp.spg_guardian`),
which deletes the app's data (sign-in, language).

**Read-aloud (Assistant tab).** The phone needs an Arabic text-to-speech voice: Settings →
text-to-speech → Google (or Samsung) → install voice data → Arabic. If it is missing, the app says
"This phone has no voice for this language".

### 4.2 Change a text, an alert or the Assistant's advice

| To change | Edit | Then |
|---|---|---|
| Any app text | both `app\lib\l10n\app_en.arb` and `app_ar.arb` | `cd app; flutter gen-l10n; flutter test` |
| An alert's Arabic push text | `shared\i18n\alerts_ar.json` too | backend + app tests |
| "What should I do now?" steps | `config\assistant.yaml` (English and Arabic, same number of steps) | `edge\.venv\Scripts\python tools\assistant_config.py`, then the edge and app tests |
| A new alarm type | `config\alarms.yaml`, the two `.arb` files, `alerts_ar.json`, `assistant.yaml` | all the tests: each one names what is missing |

The Assistant is read only on purpose: it answers from the farm's data and the fixed advice, and it
has no way to command the fan. Keep it that way.

---

## 5. Deploy

### 5.1 Firestore security rules (real project)

```powershell
cd firebase
npx firebase login                                        # once, with the project owner's Google account
npm test                                                  # rules tests on the emulator first
npx firebase deploy --only firestore:rules --project smart-poultry-guardian
```

### 5.2 The real Firebase bridge

Needs the service-account key in `secrets\firebase-key.json` (git-ignored; ask the project owner).
A simulated farm on the real project, to check the app with real pushes:

```powershell
cd backend; ..\edge\.venv\Scripts\python -m tests.live_farm_rig      # then type: break, fix, status, quit
```

### 5.3 The ESP32 (real firmware)

1. SMS settings, once: copy `config\secrets.local.example.yaml` to `config\secrets.local.yaml`,
   put the real numbers (1 to 5, `"+216XXXXXXXX"` in quotes) and the phone-gateway settings
   (`docs/bench_pc_bringup.md` §1). On the bench, list only your own number.
2. Generate the firmware's config, build and flash (`COM5` = the ESP32's port, from
   `edge\.venv\Scripts\python -m platformio device list`):

```powershell
edge\.venv\Scripts\python edge\tools\export_firmware_config.py   # must print: wrote ...spg_secrets_local.h (N recipients, phone_gateway)
cd firmware
..\edge\.venv\Scripts\python -m platformio run -e esp32dev -t upload --upload-port COM5
..\edge\.venv\Scripts\python -m platformio device monitor -b 115200 -p COM5     # Ctrl+C to quit
```

Run `export_firmware_config.py` again after any change in `config\*.yaml`.

### 5.4 The PC as the farm box, with the real ESP32 (bench, before the Pi)

Follow `docs/bench_pc_bringup.md` §4: broker on 1884, `spg.runtime.serial_link` on the ESP32's COM
port, `spg.runtime.edge_main`, and optionally the bridge to the real project. Gate 1 (the safety tests
on the bench) is `docs/bench_gate1.md`. **Not done yet**: nothing has run on the real board.

### 5.5 The Raspberry Pi

The edge runs the same Python code on the Pi (Linux paths: `.venv/bin/python` instead of
`.venv\Scripts\python`). The vision benchmarks on the Pi are in `cv-feasibility/README.md` and
`docs/pi_subsystem_validation.md`. The Pi as the permanent farm box (services that start at boot) is
not set up yet; until then use the PC (§5.4).

### 5.6 Vision publisher (Ahmed)

```powershell
cd cv-feasibility
venv\Scripts\python scripts\vision_publisher.py model\yolo11n_multisource.pt <rtsp or video> --host <broker ip> --user vision --password <vision pw> --farm-id zaghouan-01 --zone 1 --interval 10 --device cpu
```

The message format is `docs/vision-contract.md`; the edge checks it (`edge\tests\test_vision_*`).

---

## 6. Demo for the jury

The full script, timings, checklist and backup plans are in **`livrable 2/demo_plan.md`**. In short:

1. Install the release APK on two phones (§4.1). Arabic voice installed, battery > 80 %, Do Not Disturb.
2. Mirror the phone to the projector (USB-C to HDMI, or `scrcpy` over USB).
3. On stage: **Try the demo farm** → fan failure at 13:00 → Alerts → acknowledge → Control → **Why?**
   → Live (recovery, weather card) → Camera alert → menu → **العربية** → **Assistant** →
   "What should I do now?" → speaker button.
4. Backup: `livrable 2/simulation_reelle_share.mp4` from 1:18 to 2:24 (not in git: keep it on the
   laptop and a USB stick).

Slides: `livrable 2/pitch_phase2.pptx` (speaker notes give the timing, 7:00 in total).
Report: `livrable 2/rapport_phase2.docx` and `.pdf` (limit 5 to 7 pages: check the page count
after any change, File → Export → PDF in Word).

---

## 7. Regenerate results and media

```powershell
# D9 comparison (report Annex B and Figure 6) -> livrable 2\data\
edge\.venv\Scripts\python edge\tools\compare_modes.py

# Assistant advice copy for the app (after editing config\assistant.yaml)
edge\.venv\Scripts\python tools\assistant_config.py

# The demo video (~15 min; needs Mosquitto, Java, ffmpeg, Node). Steps: tools\video\README.md
cd tools\video; npm install; npx playwright install chromium; cd ..\..
```

---

## 8. Work with git

```powershell
git pull                                   # before starting: get the other person's work
# ... change, then run the tests of what you touched (§2)
git status --short                         # check: no secrets, no .mp4 (§0)
git add <files>
git commit -m "What changed and why"
git pull                                   # again: if git says CONFLICT, edit the files, keep both people's work, git add, git commit
git push origin main
```

Rule of thumb: Ahmed changes `cv-feasibility/` and `docs/vision-contract.md`; Ala changes `edge/`,
`backend/`, `firmware/`, `app/`, `firebase/`. Shared: `config/`, `shared/schemas/`, `docs/`. Tell each
other before changing a shared file or the vision contract.

---

## 9. Where things are decided

| Question | Look in |
|---|---|
| What is done, what is next, open decisions D1–D10 | `ROADMAP.md` |
| Architecture, MQTT topics, data flow | `docs/architecture.md`, `docs/system-overview.md` |
| Hardware bought, wiring, pins | `materiels/`, `docs/wiring/guide.md`, `firmware/include/spg_hardware.h` |
| Alarm priorities | `config/alarms.yaml` |
| Safety limits | `config/safety.yaml` (never weaken them without the bench tests) |
| Age curve, targets | `config/age_curve.yaml` |
| Full explanation in French | `docs/EXPLICATION_COMPLETE.md` |
