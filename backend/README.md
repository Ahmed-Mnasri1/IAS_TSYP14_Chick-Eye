# backend: edge API + Firebase bridge (next phase)

Planned:
* **Edge service** (FastAPI + SQLite on the edge box). It subscribes to all farm topics, stores
  telemetry, decisions and events, serves history and KPIs locally, and accepts farmer feedback
  and manual commands.
* **Firebase bridge.** It pushes current state, events and downsampled history to Firestore and
  sends FCM pushes for notifications. It reads manual commands and feedback written by the app,
  after Firebase Auth and a role check. It stores and forwards while offline.
* **Cloud watchdog** (Firestore rule / scheduled function). It raises "farm offline" when the edge
  heartbeat stops, which is the gap noted in `docs/architecture.md` §7.
