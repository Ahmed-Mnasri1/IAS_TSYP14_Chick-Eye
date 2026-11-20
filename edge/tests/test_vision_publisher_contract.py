"""Ahmed's live publisher (cv-feasibility/scripts/vision_publisher.py) speaks contract v1, so its messages reach
the edge's VisionIngest and the app's Camera tab without an adapter. Only its pure message builder is used:
OpenCV and YOLO are not needed for this check."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from spg.agent.vision_ingest import VisionIngest
from spg.config import Config
from spg.schemas import errors
from spg.timeutil import parse_iso

PUBLISHER = Path(__file__).resolve().parents[2] / "cv-feasibility/scripts/vision_publisher.py"


@pytest.fixture(scope="module")
def publisher():
    if not PUBLISHER.exists():
        pytest.skip("vision publisher not in this checkout")
    spec = importlib.util.spec_from_file_location("vision_publisher", PUBLISHER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def message(publisher, **kw):
    dets = [{"box": [100.0 + 60 * i, 200.0, 40.0, 40.0], "track_id": i + 1, "confidence": 0.9} for i in range(5)]
    args = dict(zone=1, model="yolo11n_multisource", frame_width=1920, frame_height=1080, detections=dets,
                quality={"ok": True, "reason": None}, activity=0.4)
    args.update(kw)
    return publisher.vision_message(**args)


def test_publisher_messages_pass_the_contract_schema(publisher):
    m = message(publisher)
    assert errors("vision", m) == []
    assert m["contract"] == "v1" and m["bird_count"] == 5 and m["tracked"] == 5 and m["frame_wh"] == [1920, 1080]


def test_bad_quality_is_flagged_and_still_valid(publisher):
    assert errors("vision", message(publisher, quality={"ok": False, "reason": "dark"})) == []
    with pytest.raises(ValueError):
        message(publisher, quality={"reason": "dark"})


def test_the_edge_computes_indices_from_it(publisher):
    cfg = Config.load()
    m = message(publisher)
    ingest = VisionIngest(cfg.agent["vision"], cfg.timing["vision_stale_s"], 5)
    now = parse_iso(m["ts"])
    assert ingest.update(m, now)
    snap = ingest.snapshot(now)
    assert snap["status"] == "ok" and snap["bird_count"] == 5
    assert snap["huddling_index"] is not None and snap["at_walls_ratio"] is not None
