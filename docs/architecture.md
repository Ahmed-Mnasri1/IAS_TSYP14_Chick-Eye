# Smart Poultry Guardian: software architecture

*Control agent, safety layer, backend and app. The vision model is Ahmed's part; see
[vision-contract.md](vision-contract.md) for the interface.*

## 1. Principles

1. **The farm regulates on its own.** The ESP32 keeps the fans safe with no edge box, no agent,
   no internet. The edge box keeps the agent, logs and alarms running with no internet.
   The cloud and the app only display and relay commands.
2. **Safety is separate from intelligence and always wins.** The agent only *proposes* a fan %;
   the controller clamps it. Every agent level (L1 rules, L2 predictive, L3 behaviour) plugs in
   behind the same command and the same clamps.
3. **Everything is explainable and measured.** Every agent cycle logs a decision with its inputs
   and reasons; every notable situation is one Event; pilot KPIs are computed from those logs only.
4. **Numbers live in `config/`, not in code.** Age curve, thresholds, delays and limits are set with
   the farm partner. The age-curve values are placeholders until then.
5. **Claims stay within what the pilot measures:** regulation quality, response time, alerting.
   No growth or mortality claims.

## 2. Components

```
                 ┌─────────────────────────── farm (works offline) ───────────────────────────┐
  T/RH probes ──►│ ESP32 controller (firmware/, reference: edge/spg/controller/safety.py)     │
  fan current ──►│   sensor validation · mode (AUTO/MANUAL/FALLBACK) · hard limits            │
  mains sense ──►│   fallback thermostat · fan/power supervision · alarms · SMS via GSM ──────┼──► farmer's phone (SMS)
  fan relay/PWM ◄│                                                                            │
                 │        ▲ cmd/agent, cmd/manual, heartbeat, alarm_ack   │ telemetry, alarm   │
                 │        │                MQTT (Mosquitto on edge box)   ▼                    │
                 │ Edge box (Raspberry Pi / laptop)                                            │
                 │   agent (edge/spg/agent) · event manager · KPIs · local API + SQLite        │
                 │   vision model (Ahmed) ──► farm/…/vision                                    │
                 └───────────────┬────────────────────────────────────────────────────────────┘
                                 │ bridge: selected topics (store-and-forward when offline)
                                 ▼
                    Firebase (Auth, Firestore, FCM)  ◄──►  Flutter app (fl_chart)
```

| Part | Where | Status |
|---|---|---|
| Message schemas | `shared/schemas/` | done (draft contract) |
| Config | `config/` | done (placeholder values) |
| Safety controller, reference implementation + HAL | `edge/spg/controller/` | done, tested |
| L1 rule agent + climate monitor | `edge/spg/agent/` | done, tested |
| Event manager (ISA-18.2 states, flood control) | `edge/spg/events.py` | done, tested |
| KPIs | `edge/spg/kpi.py` | done, tested |
| Simulator (house, birds, HAL, faults, farmer) | `edge/spg/sim/` | done |
| MQTT runtime for the edge + simulated ESP32 | `edge/` | next phase |
| Edge API + Firebase bridge | `backend/` | next phase |
| Flutter app | `app/` | next phase |
| ESP32 firmware (port of safety.py) | `firmware/` | when hardware is confirmed |
| L2 predictive, L3 behaviour feedback | `edge/spg/agent/` | after the app |

## 3. MQTT topics

Root: `farm/{farm_id}`. Payloads are JSON and validated against `shared/schemas/<schema>.schema.json`.

| Topic | From → To | Schema | QoS / retain | Rate |
|---|---|---|---|---|
| `zone/{z}/telemetry` | ESP32 → edge | `telemetry` | 0 | 10 s |
| `zone/{z}/alarm` | ESP32 → edge | `alarm` | 1 | on change (replayed on reconnect) |
| `zone/{z}/status` | ESP32 → all | `{"online": bool}` | 1, retained, LWT | on change |
| `zone/{z}/cmd/agent` | edge agent → ESP32 | `agent_command` | 1 | 30 s, TTL 120 s |
| `zone/{z}/cmd/manual` | app → backend → edge → ESP32 | `manual_command` | 1 | on demand |
| `zone/{z}/alarm_ack` | edge → ESP32 | `alarm_ack` | 1 | on farmer ack |
| `zone/{z}/agent/decision` | edge agent → log/app | `decision` (with `why`: rule, temperature, band, stage for the app's "Why?") | 0 | 30 s |
| `zone/{z}/vision` | vision → edge | `vision` | 0 | ~10 s |
| `edge/heartbeat` | edge → ESP32 | `edge_heartbeat` | 1, retained, LWT | 10 s |
| `events` | edge → backend/app | `event` | 1 | on change |
| `events/{id}/feedback` | app → backend → edge | `event_feedback` | 1 | on farmer action |
| `weather` | edge → bridge → Firestore `weather/current` | tomorrow's min/max and heat/cold advisory (`spg/weather.py`), advisory only | 1, retained | every 3 h (Open-Meteo) |

Security: Mosquitto with per-device username/password and ACLs (the ESP32 may only publish its
zone's telemetry/alarm/status; only the edge bridge may publish `cmd/manual`). The app never talks
MQTT: manual commands go through Firebase Auth → backend → edge, which checks the user's role.

## 4. Safety layer (ESP32)

Order of decisions each tick (5 s):

1. **Sensors:** range, rate-of-change (vs last *valid* value), stale, stuck; fuse valid probes.
   One bad probe → `sensor_degraded` (after 60 s). None → `sensor_failure` (critical): hold the
   last output, never below minimum ventilation.
2. **Mode:** `MANUAL` (until an explicit AUTO), else `AUTO` if the agent command is fresh, else
   `FALLBACK` thermostat on air T with the age curve. Back to AUTO after 2 fresh commands.
3. **Hard limits:** clamp to `[min_vent_pct, max_fan_pct]` of the age → cold lockout
   (air < target − 1 °C: fans at minimum, also in manual) → heat emergency (air > target + 5 °C
   or > 35 °C: 100 %) → slew limit.
4. **Supervision:** fan commanded but no current for 20 s → `fan_stopped`; mains lost →
   `power_loss` (suppresses `fan_stopped`). `cold_emergency` at target − 4 °C (alarm only: the
   heater is on the farm thermostat).
5. **SMS** (critical alarms): if not acknowledged in 120 s, or after 30 s if the app is
   unreachable (edge down or edge reports no internet). Repeats every 30 min until acknowledged.

## 5. Agent L1 (edge)

* Stress index: `rh_adjusted` (default): felt T = T + 0.22 × (RH − 60 %), only when RH is above
  the reference, because fans cannot humidify or heat. `thi_broiler` is available, but it barely
  responds to RH (≈ 0.4 °C-eq from 60 to 80 % RH, against ≈ 4.4 °C-eq for the Aviagen-based correction).
* Stages 0–5. Stage 0 = minimum ventilation. Thresholds are fractions of the age band, so full
  ventilation is reached before the birds leave the band at any age. Hysteresis 0.4 °C, dwell
  180 s, ±1 stage per change.
* Cold (felt *or* air T below the band) → stage 0 at once. Humid → +1 stage only if not cold.
* Climate conditions → Events with on/off delays: `heat_stress`, `cold_stress` (high priority),
  `high_humidity` (medium), `low_humidity` (low, advisory only).

## 6. Events and KPIs

One Event per (zone, type, key) while active; a condition that comes back within 10 min reuses the
same Event. ISA-18.2 states `ACTIVE_UNACK → ACTIVE_ACK → CLOSED` or `→ RTN_UNACK → CLOSED`.
Low priority is not pushed; at most 3 pushes per zone per 10 min, with the rest sent as one summary.
Critical events are never held back. Events not recovered within 30 min escalate once.

KPIs (`edge/spg/kpi.py`, from logs only): % time felt T / air T / RH / both in band, mean and
mean-absolute error, detection→alert and alert→phone latency (median, p95, % < 2 min), events by
type, verdicts (false alarms = rejected), missed (farmer-reported), not-recovered events, SMS count,
fan run time, mean fan %, stage changes per hour, time per mode, fallback entries, manual
interventions. The simulator adds latency from the injected fault (ground truth) to detection,
alert, phone and SMS.

## 7. Known gaps (by design, for later phases)

* **A dead edge box is not reported to the farmer** until it comes back (the farm keeps
  regulating, and SMS still covers critical alarms). The cloud backend must raise "farm offline"
  when `edge/heartbeat` stops: backend phase.
* The simulator is not calibrated against the real house. Use it to test logic, not to predict
  pilot numbers.
* Dry air in heated brooding is reported (`low_humidity`) but not corrected: fans cannot fix it.
