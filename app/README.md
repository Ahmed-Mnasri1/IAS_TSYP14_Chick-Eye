# app: Flutter farmer app

Flutter + fl_chart + Firebase (Auth, Firestore, FCM). The data contract is `backend/bridge` and
`firebase/firestore.rules`. Screens:
* **Live:** temperature, humidity, age target and band, fan % and mode, active alarms.
* **Alerts:** priority and diagnosis, acknowledge (farmer only), confirm or false alarm. Vision
  alerts show track confidence, the detection box on a supplied snapshot, and play an HTTPS clip.
  Simulator clip references are labelled as placeholders.
* **Control:** manual fan % and "back to automatic", each with a confirmation (farmer only).
* **Farm:** edge, climate sensor, fan and mains status from the latest telemetry. Camera status is
  explicitly pending until its health is mirrored to Firestore.
* **History:** temperature, humidity and fan over 6 h, 24 h or 7 days, with the target band shaded.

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

## Tests

* `flutter test`: unit and widget tests.
* `cd firebase; npm run test:app`: the real app in Chrome against the emulator, the real bridge and
  the simulated farm in real time (about 6 minutes). Writes the KPIs to `app/build/e2e_kpis.json`.
  Needs `CHROMEDRIVER` set to a chromedriver matching the installed Chrome:
  `npx @puppeteer/browsers install chromedriver@<chrome version>`.

* `$env:CHROMEDRIVER='...'; ./tool/screenshots.ps1`: every screen in light and dark, in Chrome at phone size, with
  demo data (no farm or Firebase needed). Writes to `build/screenshots/`.

The visual system (colours, type, spacing, screens) is in `design_system.md` §7.1.

## Real project

Android app `tn.tsyp.spg_guardian`, registered in `smart-poultry-guardian` by `flutterfire configure`
(`lib/firebase_options.dart`, `android/app/google-services.json`). Run it on a phone with
`flutter run` (no `SPG_EMULATOR`). The web build has no real-project config: it is for the emulator only.

To check the app by hand against live data, run a simulated farm on the real project (real bridge,
real pushes, your commands from the phone go through the real rules):
`cd backend; ../edge/.venv/Scripts/python -m tests.live_farm_rig`, then type `break`, `fix`,
`status` or `quit`. `--check` prints the members and their token counts only.
