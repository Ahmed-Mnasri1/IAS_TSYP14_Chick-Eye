"""Turns a recorded vision run (cv-feasibility/scripts/video_test.py) into contract v1 messages.

Lets the edge be tested on Ahmed's real output before his publisher exists. To confirm at merge:
the recording has no boxes (so no huddling or at-walls) and no quality flag (inferred here from a
sudden drop in detections, which is how the recorded lighting events show).

    python -m spg.runtime.vision_csv_adapter --csv ../cv-feasibility/results/video_test/timeseries.csv \
        --host 127.0.0.1 --password <vision pw> [--speed 10]
"""
from __future__ import annotations

import argparse
import csv
import statistics
import time
from pathlib import Path

from ..config import Config
from ..timeutil import iso
from .bus import MqttBus
from .topics import Topics

REGIONS = 3
WINDOW_S = 10.0
MODEL = "yolo11n-pio-epoch2 (recorded)"
DROP_RATIO = 0.8            # a frame below this share of its window's median: the picture was lost


def _quality(detections: list[int]) -> dict:
    ok = min(detections) >= DROP_RATIO * statistics.median(detections)
    return {"ok": ok, "reason": None if ok else "lighting_event"}


def _message(rows: list[dict], ts: float, zone: int) -> dict:
    detections = [int(r["detections"]) for r in rows]
    regions = [{"id": i,
                "bird_count": round(statistics.fmean(float(r[f"count_z{i}"]) for r in rows), 1),
                "activity": round(statistics.fmean(float(r[f"activity_z{i}"]) for r in rows), 3)}
               for i in range(1, REGIONS + 1)]
    return {"contract": "v1", "ts": iso(ts), "zone": zone, "model": MODEL,
            "bird_count": int(statistics.median(detections)),
            "tracked": int(statistics.median(int(r["tracked"]) for r in rows)),
            "immobile": int(statistics.median(int(r["immobile_flags"]) for r in rows)),
            "image_quality": _quality(detections),
            "activity": round(statistics.fmean(reg["activity"] for reg in regions), 3),
            "regions": regions, "frame_wh": None, "detections": None, "panting_fraction": None, "health_alerts": []}


def messages_from_csv(path: str | Path, start_ts: float, zone: int = 1) -> list[dict]:
    """One message per complete 10 s window, stamped at the end of that window."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    windows: dict[int, list[dict]] = {}
    for r in rows:
        windows.setdefault(int(float(r["t_s"]) // WINDOW_S), []).append(r)
    expected = max(len(w) for w in windows.values())
    return [_message(windows[w], start_ts + (w + 1) * WINDOW_S, zone)
            for w in sorted(windows) if len(windows[w]) >= expected / 2]


def main() -> None:
    ap = argparse.ArgumentParser(description="Publish a recorded vision run as contract v1")
    ap.add_argument("--csv", required=True)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--user", default="vision")
    ap.add_argument("--password", default=None)
    ap.add_argument("--zone", type=int, default=1)
    ap.add_argument("--speed", type=float, default=1.0, help="replay speed; timestamps stay current")
    a = ap.parse_args()
    t = Topics(Config.load().farm["farm_id"])
    bus = MqttBus("spg-vision-replay", a.host, a.port, a.user, a.password)
    start = time.time()
    for i, m in enumerate(messages_from_csv(a.csv, start, a.zone)):
        time.sleep(max(0.0, start + (i + 1) * WINDOW_S / a.speed - time.time()))
        bus.publish(t.vision(a.zone), {**m, "ts": iso(time.time())})
    bus.close()


if __name__ == "__main__":
    main()
