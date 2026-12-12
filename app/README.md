# app: Flutter farmer app

Flutter + fl_chart + Firebase (Auth, Firestore, FCM). The data contract is `backend/bridge` and
`firebase/firestore.rules`. Tabs:
* **Live:** felt temperature dial, air and humidity with their trend, age target and band, fan % and rpm,
  **why the fan is at this %** in plain words (the agent's reason and every safety rule that changed it),
  the flock from the camera, battery or mains and sensors. An alarm strip opens the alerts.
* **Camera:** live MJPEG from the edge on the farm network, or the latest photo from Firestore away from it,
  with the boxes and track ids drawn by the app (a button hides them), full screen with pinch zoom; the
  flock's behaviour with 6 h trends; L3 shadow or active; the camera's health alerts. Explains camera
  offline, vision stale (> 60 s) and bad image quality. See [`docs/camera.md`](../docs/camera.md).
* **Alerts:** filters (needs you, all, climate, camera), priority and diagnosis, acknowledge (farmer only),
  confirm or false alarm. A tap opens the **event timeline** (onset, detection, push, delivery, actions,
  acknowledgement, clearing, recovery) and, for a camera alert, its frame with the bird in red and its clip.
* **History:** temperature, humidity, fan and flock behaviour over 6 h, 24 h or 7 days, with the target band
  shaded, time in band, min / average / max, pinch or button zoom, pan, touch tooltips.
* **Control:** manual fan % with presets and "back to automatic", each with a confirmation (farmer only),
  requested against applied and why.
* **Farm status** (app bar): edge, sensors, fan, battery or mains, camera.

Menu: **language (العربية / English)**, light, dark or phone theme, demo mode, sign out. **Demo mode** (login screen or menu) plays a
compressed day on a drawn pen, with a fan failure, an alert, its acknowledgement and recovery, and a camera
alert; nothing touches the real farm (`lib/services/demo_farm.dart`, `--dart-define=SPG_DEMO=true` starts in it).

## Languages: English and Arabic

For farmers who read neither French nor English, the whole app is in simple Modern Standard Arabic,
right to left, with the bundled Tajawal font (`assets/fonts/tajawal/`, SIL OFL), so it works offline in the barn.
* **Switch:** the menu (each language under its own name) or the button at the top of the sign-in screen.
  The choice is kept on the phone (`lib/services/language_prefs.dart`); on first start the app follows the
  phone's language (Arabic phone: Arabic, any other: English).
* **Texts:** `lib/l10n/app_en.arb` (template) and `app_ar.arb`, generated into `app_localizations*.dart` by
  `flutter gen-l10n` (also at build time). Arabic plurals (1, 2, 3 to 10, 11+) are ICU plurals.
  `lib/l10n/l10n.dart` turns the farm's data into words: alert types, states, durations, timeline steps, dates
  (always with the digits 0-9). `test/l10n_test.dart` checks that every message is translated with the same
  figures, and renders every screen in Arabic to check that no English word is left.
* **The farm box writes in English** (diagnosis, the agent's explanation, action reasons). In Arabic the app
  says the same from the data: the meaning and the advice of each alert type, "why the fan is at X %" from the
  felt temperature against the age band, the known actions (fan stage, SMS) in the timeline.
* **Pushes** follow the language too: the app saves it next to the phone's push token (`users/{uid}.lang`),
  and the bridge sends each phone its push in its language (`backend/bridge/push_text.py`, with the app's own
  words from `shared/i18n/alerts_ar.json`). This needs the updated rules deployed
  (`firebase deploy --only firestore:rules`); until then the token is saved alone and pushes stay in English.
* **Not translated:** the SMS from the controller (`firmware/`) stay in English. The name under the launcher
  icon follows the phone's language, not the app's (`android/app/src/main/res/values-ar/strings.xml`).
* **Adding a text:** add it to both `.arb` files; for an alert type also to `shared/i18n/alerts_ar.json`
  (the backend and app tests fail until they agree). A new alarm type also needs its "What should I do now?"
  steps in `config/assistant.yaml`, then `python tools/assistant_config.py` (the edge test fails until then).

**Assistant tab** (read only): preset questions answered from the farm's data already on screen, the fixed
advice of `config/assistant.yaml` (bundled as `assets/assistant.json`) and a read-aloud button using the
phone's own voice (`flutter_tts`; Arabic needs an Arabic text-to-speech voice installed on the phone). It is
given the data, not the repository, so it cannot send a command.

A banner shows when the farm or the phone is offline, and commands are disabled meanwhile.
Commands are sent in a Firestore transaction so that one made offline fails instead of being
queued and moving the fan later.

## Run against the emulator (no account needed)

```
cd firebase
npx firebase emulators:start --only firestore,auth --project demo-spg
cd ../app
flutter run -d chrome --dart-define=SPG_EMULATOR=true
```

For a preview without a Firebase account or emulator, run
`flutter run -d chrome --dart-define=SPG_DEMO=true` from `app/`.
Choose **العربية** in the menu. The simulated camera alert appears at 15:10 on the farm clock
(about 80 seconds after opening the demo). Open that alert to play or scrub its clip.

To test sign-in against the emulators, start the simulated farm from `backend/` in another
terminal after the emulators are ready (PowerShell):

```powershell
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8085'
../edge/.venv/Scripts/python.exe -m tests.app_e2e_rig
```

Wait for `RIG READY` and sign in with `farmer@spg.test` / `farmer-pass-1` in the
`SPG_EMULATOR` build. This account only exists in the local emulator.

## Tests

* `flutter test`: unit and widget tests.
* `cd firebase; npm run test:app`: the real app in Chrome against the emulator, the real bridge and
  the simulated farm in real time (about 6 minutes). Writes the KPIs to `app/build/e2e_kpis.json`.
  Needs `CHROMEDRIVER` set to a chromedriver matching the installed Chrome:
  `npx @puppeteer/browsers install chromedriver@<chrome version>`.

* `$env:CHROMEDRIVER='...'; ./tool/screenshots.ps1`: 16 screens in light and dark (32 images), plus 13 screens
  in Arabic in light and dark (26 images, `ar_*`), in Chrome at phone size, on the demo farm frozen at telling moments or a fake database (no farm or Firebase needed). Writes to
  `build/screenshots/`.

The visual system (colours, type, spacing, screens) is in `docs/design/pilot-pen-design.fr.md` §7.1.

## Real project

Android app `tn.tsyp.spg_guardian`, registered in `smart-poultry-guardian` by `flutterfire configure`
(`lib/firebase_options.dart`, `android/app/google-services.json`). Run it on a phone with
`flutter run` (no `SPG_EMULATOR`). The web build has no real-project config: it is for the emulator only.

To check the app by hand against live data, run a simulated farm on the real project (real bridge,
real pushes, your commands from the phone go through the real rules):
`cd backend; ../edge/.venv/Scripts/python -m tests.live_farm_rig`, then type `break`, `fix`,
`status` or `quit`. `--check` prints the members and their token counts only.
