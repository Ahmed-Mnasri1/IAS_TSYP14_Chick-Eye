# Vision ↔ control interface, contract v1

**Status: frozen on the control side on 2026-11-09, provisional. To confirm at merge with Ahmed.**

> **Update (December 2026):** the contract was adopted as written. The vision publishers
> (`cv-feasibility/scripts/vision_publisher.py` and, on the Pi, `pi_live_watch.py`) send `detections`,
> `frame_wh` and `image_quality`, and vision runs on the Pi rather than on a laptop. The "to confirm
> at merge" list below is kept as the record of the open points at that date; `panting_fraction` is
> still sent as null.

Vision sends only what it measures, per zone. The edge computes the behaviour indices. The vision
model therefore stays independent of the control logic.

Schema: [`shared/schemas/vision.schema.json`](../shared/schemas/vision.schema.json).
Topic: `farm/{farm_id}/zone/{zone}/vision`, one message about every 10 s per zone, QoS 0.

Deployment (D4, provisional, to confirm with Ahmed): vision runs on a laptop and the edge on the
Raspberry Pi. The laptop publishes to the Pi's broker with the MQTT user `vision`. Timestamps are
UTC, and the laptop's clock must be synchronised with the Pi's: a message more than 60 s away
from the edge's clock is ignored.

```json
{
  "contract": "v1", "ts": "2026-11-20T02:14:30Z", "zone": 1, "model": "yolo11n-pio-v1",
  "bird_count": 5, "tracked": 5, "immobile": 1,
  "image_quality": {"ok": true, "reason": null},
  "activity": 0.31,
  "regions": [{"id": 1, "bird_count": 2, "activity": 0.2}, {"id": 2, "bird_count": 3, "activity": 0.4}],
  "frame_wh": [1296, 972],
  "detections": [{"box": [812, 440, 38, 41], "track_id": 1042, "confidence": 0.82}],
  "panting_fraction": null,
  "health_alerts": []
}
```

## Several cameras

With more than one camera per zone, each camera publishes contract v1 with a `camera` id on
`farm/{farm_id}/zone/{zone}/vision/cam/{camera}`, and the fusion service on the Pi publishes the zone's
message on the topic above, in a floor frame (`geometry`, `fusion` blocks). See
[`multi-camera.md`](multi-camera.md).

## Fields

| Field | Required | Used for | If missing or null |
|---|---|---|---|
| `contract` | yes, `"v1"` | rejects other versions | the message is ignored |
| `ts`, `zone`, `bird_count` | yes | staleness, routing, count check | the message is ignored |
| `image_quality.ok` | yes | quality gate | the message is ignored |
| `detections` with `frame_wh` | no | huddling, at walls | those two indices are null |
| `activity` | no | activity index | that index is null |
| `panting_fraction` | no | panting evidence | no panting evidence |
| `tracked`, `immobile`, `regions`, `model` | no | log only for now | nothing |
| `health_alerts` | no | event manager, then the app | no health event |

Any index that is null counts as no evidence. The agent never acts on what it cannot see.

## What the edge computes (`edge/spg/agent/vision_ingest.py`)

Thresholds are in `config/agent.yaml` under `vision`, and are provisional until the calibration at Gate 2.

* **Huddling:** `1 − median nearest-neighbour distance / comfort distance`, between 0 and 1.
* **At walls:** the share of eligible bird centres within the wall margin. For both spatial indices, a centre must be inside or on the pen outline and outside every feeder/drinker rectangle (including its boundary). Configure `pen_roi_frac` and `equipment_rois_frac` in `config/agent.yaml` using full-frame fractions in left, top, right, bottom order. With no eligible centres both spatial indices are null. One eligible centre is enough for the wall ratio. The message's bird count still covers the whole frame.
* **Activity:** `activity / full scale`, between 0 and 1.
* **Panting:** `panting_fraction` as sent.

The indices are suppressed when the data is older than 60 s, when `image_quality.ok` is false, or
when `bird_count` differs from the flock size by more than the tolerance. The agent then runs on sensors only.

## To confirm at merge

With `vision_publisher.py --track`, `--track-fps` sets the target frequency for ByteTrack
updates (default 5 Hz). MQTT reports and behavioural scoring use `--interval` (default 10 s).
Inference speed and available camera frames limit the actual tracking rate. When an ID disappears
from a processed frame, the twin breaks its continuous stillness and anomaly evidence.
Identity switches during a crossing still require evaluation against labelled footage.

1. Ahmed agrees to publish these raw fields, at this rate, on this topic.
2. His publisher sends `detections` and `frame_wh`. His recorded output has neither, so huddling
   and at walls have never been computed on his real data.
3. His publisher sets `image_quality`. His recorded output has no such flag, so the adapter infers it
   from a sudden drop in detections.
4. The unit of `activity` (optical flow at 480 px, from his `video_test.py`) and its full scale.
5. Whether and when the model can measure panting. Until then `panting_fraction` is null.
6. The zone's outline and the feeders and drinkers. A bird at a feeder is not a bird escaping the heat
   (poster §7): the at-walls index must exclude those areas.
7. Health alerts: proposed medium priority, confidence ≥ 0.7, at most one event per track per hour.
8. Clips: short (≤ 10 s), kept on the edge side and uploaded on demand. The event may include an
   HTTPS `clip_url`; an optional `snapshot_url` points to the still frame used for the bounding-box
   overlay. If no snapshot is available, the app shows the coordinates without presenting a
   synthetic image as camera evidence.

## Testing without Ahmed

* **Simulator:** `edge/spg/sim/birds.py` publishes contract v1.
* **His recorded run:** `python -m spg.runtime.vision_csv_adapter` converts
  `cv-feasibility/results/video_test/timeseries.csv` to contract v1. That recording shows about 245 birds
  in a commercial house, in 3 vertical image strips, so the flock-size check is switched off for it.
