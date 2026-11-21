# backend: edge API (SQLite + FastAPI), then the Firebase bridge

## Edge API (`edge_api/`, done: ROADMAP Step 4)

Runs on the edge box next to Mosquitto and the edge runtime (`edge/spg/runtime`).

| Module | Role |
|---|---|
| `edge_api/db.py` | SQLite store (WAL): telemetry, decisions, alarms, commands, events (latest state), feedback, notifications, vision |
| `edge_api/ingest.py` | subscribes to every farm topic as the `edge` MQTT user and stores it |
| `edge_api/api.py` | FastAPI: state, history (raw or bucketed), events, KPIs; manual commands and feedback published as the `bridge` user |
| `edge_api/main.py` | runs ingest + uvicorn |
| `edge_api/camera.py` | Camera tab: frame sources (recording, USB, network, drawn pen), boxes from the vision messages, MJPEG with per-frame boxes, 10 s clip buffer, snapshots and alert media on the bus. Read-only camera token. See `docs/camera.md` |

Every route except `/health` needs `Authorization: Bearer $SPG_API_TOKEN` (≥ 16 characters).
Farmer accounts and roles come with Firebase Auth (Step 7).

| Route | |
|---|---|
| `GET /health` | row counts, ingest errors (open) |
| `GET /zones/{z}/state` | latest telemetry and decision, active events, telemetry age, online flag |
| `GET /zones/{z}/history?from&to&bucket_s=300` | min/mean/max T, RH, fan % per bucket; `bucket_s=0` gives raw telemetry |
| `GET /events?zone&active&from&to&limit` · `GET /events/{id}` | events (latest state) |
| `POST /events/{id}/feedback` | `{"action": "ack"\|"confirm"\|"reject", "user", "comment"?}` → edge; an ack stops the SMS escalation |
| `POST /zones/{z}/manual` | `{"mode": "MANUAL", "fan_pct", "user", "reason"?}` or `{"mode": "AUTO", "user"}` → ESP32. Applied when `/state` shows it (`telemetry.mode`, `fan_request_pct`) |
| `GET /zones/{z}/kpis?from&to` | pilot KPIs computed from SQLite (`sms_sent` is null: SMS leave from the ESP32 modem) |

```bash
cd backend
../edge/.venv/Scripts/python -m pip install -e ".[dev]"   # needs ../edge installed in the same venv
../edge/.venv/Scripts/python -m pytest -q                 # 20 tests, ~30 s, no broker needed

SPG_API_TOKEN=<random> ../edge/.venv/Scripts/python -m edge_api.main --db data/spg.sqlite \
    --edge-password <edge pw> --bridge-password <bridge pw>      # http://127.0.0.1:8080/docs
```

## Firebase bridge (`bridge/`, done on the emulator: ROADMAP Step 7)

Connects the farm to Firestore and FCM. No Cloud Functions (Spark plan). It uses the `bridge` MQTT user.

| Module | Role |
|---|---|
| `bridge/firebase_bridge.py` | mirror to Firestore, pushes, command handling, cloud reachability |
| `bridge/outbox.py` | durable SQLite queue (same key = latest only), FCM latency log |
| `bridge/cloud.py` | Firestore client, listener on pending commands, FCM sender, members' tokens by language |
| `bridge/push_text.py` | each push in the phone's language: English (the edge's text) or Arabic (`shared/i18n/alerts_ar.json`) |
| `bridge/main.py` | runs the bridge |
| `../firebase/firestore.rules` | roles and command validation |

| Firestore path | Written by | Content |
|---|---|---|
| `farms/{farm}` | admin only | `members: {uid: "farmer" \| "team"}` |
| `farms/{farm}/zones/{z}/state/current` | bridge | latest telemetry, last decision, `edge_seen_at`; about once a minute, at once on a mode or alarm change |
| `farms/{farm}/zones/{z}/history/{bucket}` | bridge | 5-minute min/mean/max T, RH, fan %, felt error |
| `farms/{farm}/events/{id}` | bridge | event, latest state |
| `farms/{farm}/commands/{id}` | app creates, bridge updates | manual commands and event feedback (one collection, so one listener) |
| `users/{uid}` | that user | `fcm_tokens` only |

| Role | Read | Confirm / reject | Acknowledge alert | Manual fan |
|---|---|---|---|---|
| `farmer` | yes | yes | yes | yes |
| `team` | yes | yes | no | no |

Command status: `pending` → `sent` → `applied` or `clamped` (only once telemetry shows it), or
`rejected`, `expired` (older than 60 s, never applied), `unconfirmed` (no telemetry after 30 s).

```bash
cd firebase && npm install        # first time; the emulator also needs Java
npm test                          # security rules on the emulator
npm run test:bridge               # bridge against the real Firestore client and emulator
cd ../backend && ../edge/.venv/Scripts/python -m pytest -q      # bridge logic and API, no emulator

# run against the emulator (no account needed)
FIRESTORE_EMULATOR_HOST=127.0.0.1:8085 ../edge/.venv/Scripts/python -m bridge.main --password <bridge pw>
```

**Secrets.** The service-account key stays in a git-ignored place (`secrets/`, `firebase-key*.json`,
`*service-account*.json`) and is passed with `--key` or `SPG_FIREBASE_KEY`.

**Not proven yet.** There is no FCM on the emulator, so `FcmMessenger` has never sent a real push.
That needs a real Firebase project and a phone (Step 8). Expired device tokens are not removed yet.

## Next

* **Farm-offline detection.** Without Cloud Functions (Spark plan), the app itself flags the farm as
  offline when `edge_seen_at` in Firestore is too old (`docs/architecture.md` §7). This gives an
  in-app banner only: no push when the app is closed.
