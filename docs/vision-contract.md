# Vision ↔ control interface (draft, to agree with Ahmed)

Schema: [`shared/schemas/vision.schema.json`](../shared/schemas/vision.schema.json).
Topic: `farm/{farm_id}/zone/{zone}/vision`, about every 10 s per zone, QoS 0.

```json
{
  "ts": "2026-11-20T02:14:30Z", "zone": 1, "model": "yolo11n-pio-v1", "bird_count": 293,
  "health_alerts": [
    {"bird_box": [812, 440, 38, 41], "track_id": 1042, "type": "inactive",
     "confidence": 0.82, "clip_url": "http://edge.local/clips/z1/1042.mp4"}
  ],
  "thermal_behaviour": {"huddling_index": 0.1, "at_walls_ratio": 0.4,
                        "panting_score": null, "activity_index": 0.3}
}
```

## What each side relies on

| Field | Used by | If missing |
|---|---|---|
| `bird_count` | app (live view), sanity check | required |
| `health_alerts[]` | event manager → app (with clip) → farmer confirms/rejects | send `[]` |
| `track_id` | dedupe: one Event per tracked bird, not one per frame | each message may raise a new Event |
| `clip_url` | app plays the clip; must be reachable from the backend | Event without clip |
| `thermal_behaviour` | agent L3 (later) | **agent runs on sensors only** |
| `panting_score` | agent L3 | `null` until the model can measure it |

## Open questions

1. **Who computes `thermal_behaviour`?** Proposal: Ahmed's pipeline publishes raw per-frame
   detections. A light layer on the control side computes the indices from the boxes:
   * huddling = spatial clustering
   * at_walls = share of birds within *d* px of the wall polygon
   * activity = mean track displacement

   The wall/heater/feeder polygons are drawn once per camera. The vision model then stays
   independent of the control logic. Ahmed decides whether he prefers to publish the indices himself.
2. **Feeders and drinkers.** Birds at the sides may be eating, not hot (see poster §7). The
   at_walls index must exclude feeder/drinker zones, and L3 never acts on behaviour alone:
   zone T/RH must agree.
3. **Health alert threshold and rate.** Which confidence is worth a push? Proposal: medium
   priority, ≥ 0.7, and at most one Event per track per hour.
4. **Clip storage.** Short clips (≤ 10 s) on the edge box, uploaded on demand (Firebase Storage
   free tier is limited).
5. **Timestamps** in UTC from the edge box clock (NTP), so the agent can match vision to telemetry.

The simulator (`edge/spg/sim/birds.py`) already publishes messages in this format, so the app and
the agent can be built before the real model is plugged in.
