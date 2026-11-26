"""Step 10: contract v1, staleness, the quality gate, shadow mode, on simulated and on recorded vision."""
import random
from pathlib import Path

import pytest

from spg.agent.vision_ingest import VisionIngest
from spg.runtime.bus import LocalBroker
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.topics import Topics
from spg.runtime.vision_csv_adapter import messages_from_csv
from spg.schemas import errors
from spg.sim.birds import SimFlock
from spg.sim.runner import Simulation, load_scenario
from spg.timeutil import iso

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "cv-feasibility" / "results" / "video_test" / "timeseries.csv"
SCEN = Path(__file__).resolve().parents[1] / "scenarios"
T0 = 1_796_000_000.0


@pytest.fixture
def ingest(cfg):
    return VisionIngest(cfg.agent["vision"], cfg.timing["vision_stale_s"], expected_birds=5)


def boxes(points):
    return [{"box": [x - 20, y - 20, 40, 40], "track_id": i, "confidence": 0.9} for i, (x, y) in enumerate(points)]


def msg(ts=T0, n=5, ok=True, points=None, **extra):
    points = points if points is not None else [(400 + 20 * i, 480) for i in range(n)]
    return {"contract": "v1", "ts": iso(ts), "zone": 1, "bird_count": n, "image_quality": {"ok": ok, "reason": None if ok else "dark"},
            "activity": 0.5, "frame_wh": [1296, 972], "detections": boxes(points), "panting_fraction": 0.2, **extra}


def test_a_good_message_gives_the_indices(ingest):
    assert errors("vision", msg()) == []
    ingest.update(msg(), T0)
    s = ingest.snapshot(T0 + 5)
    assert s["status"] == "ok" and s["age_s"] == 5
    assert s["huddling_index"] > 0.8            # 20 px apart
    assert s["at_walls_ratio"] == 0.0
    assert s["panting_score"] == 0.2 and s["activity_index"] == 0.5


def test_birds_along_the_walls_count_as_at_walls(ingest):
    ingest.update(msg(points=[(150, 200), (150, 500), (150, 800), (1150, 300), (1150, 700)]), T0)
    s = ingest.snapshot(T0)
    assert s["at_walls_ratio"] == 1.0 and s["huddling_index"] < 0.1       # 300 px apart, comfort is 324


@pytest.mark.parametrize("points, expected_ratio, expected_huddling", [
    ([(50, 500), (100, 300), (100, 500), (500, 400), (500, 700)], 0.5, 0.0),
    ([(50, 500), (100, 300), (100, 400), (500, 400), (500, 700)], 0.0, None),
    ([(50, 500), (100, 300), (100, 400), (500, 400), (800, 300)], None, None),
])
def test_spatial_indices_use_only_eligible_centres(cfg, points, expected_ratio, expected_huddling):
    vision = dict(cfg.agent["vision"], equipment_rois_frac=[[0.1, 0.2, 0.5, 0.4],
                                                            [0.8, 0.2, 0.9, 0.4]])
    ingest = VisionIngest(vision, 60, expected_birds=5)
    assert ingest.update(msg(points=points, frame_wh=[1000, 1000]), T0)
    result = ingest.snapshot(T0)
    assert result["bird_count"] == 5
    assert result["at_walls_ratio"] == expected_ratio
    assert result["huddling_index"] == expected_huddling


def test_stale_data_is_ignored(ingest, cfg):
    ingest.update(msg(), T0)
    limit = cfg.timing["vision_stale_s"]
    assert ingest.snapshot(T0 + limit)["status"] == "ok"
    s = ingest.snapshot(T0 + limit + 1)
    assert s["status"] == "stale" and s["huddling_index"] is None and s["activity_index"] is None


def test_a_timestamp_from_the_future_is_treated_as_stale(ingest):
    ingest.update(msg(ts=T0 + 300), T0)
    assert ingest.snapshot(T0)["status"] == "stale"


def test_no_message_yet(ingest):
    s = ingest.snapshot(T0)
    assert s["status"] == "no_data" and s["panting_score"] is None


@pytest.mark.parametrize("bad, status", [
    (dict(ok=False), "bad_quality"),
    (dict(n=9), "count_mismatch"),
])
def test_bad_data_suppresses_every_index(ingest, bad, status):
    ingest.update(msg(**bad), T0)
    s = ingest.snapshot(T0)
    assert s["status"] == status
    assert all(s[k] is None for k in ("huddling_index", "at_walls_ratio", "panting_score", "activity_index"))


def test_a_count_within_the_tolerance_is_accepted(ingest):
    ingest.update(msg(n=6), T0)
    assert ingest.snapshot(T0)["status"] == "ok"


@pytest.mark.parametrize("change", [{"contract": "v2"}, {"image_quality": None}, {"bird_count": "five"}])
def test_a_message_outside_the_contract_is_rejected(ingest, change):
    ingest.update({**msg(), **change}, T0)
    assert ingest.rejected == 1 and ingest.snapshot(T0)["status"] == "no_data"


def test_missing_measurements_give_null_indices_not_zeros(ingest):
    m = msg(panting_fraction=None, activity=None, detections=None, frame_wh=None)
    ingest.update(m, T0)
    s = ingest.snapshot(T0)
    assert s["status"] == "ok"
    assert s["huddling_index"] is None and s["at_walls_ratio"] is None
    assert s["panting_score"] is None and s["activity_index"] is None


def flock_indices(cfg, error_c, seed=4):
    flock = SimFlock(1, 5, random.Random(seed), vision_cfg=cfg.agent["vision"], start=T0)
    ingest = VisionIngest(cfg.agent["vision"], 60, expected_birds=5)
    out = []
    for i in range(30):
        m = flock.observe(T0 + 10 * i, error_c, 10)
        assert errors("vision", m) == []
        ingest.update(m, T0 + 10 * i)
        out.append(ingest.snapshot(T0 + 10 * i))
    return out


def mean(rows, key):
    values = [r[key] for r in rows if r["status"] == "ok"]        # a wrong simulated count is suppressed, as it should be
    assert len(values) >= 20
    return sum(values) / len(values)


def test_simulated_vision_reflects_the_climate(cfg):
    cold, comfy, hot = flock_indices(cfg, -3.0), flock_indices(cfg, 0.0), flock_indices(cfg, 3.0)
    assert mean(cold, "huddling_index") > 0.6 > mean(comfy, "huddling_index")
    assert mean(hot, "at_walls_ratio") > 0.6 > mean(comfy, "at_walls_ratio")


# ---------------------------------------------------------------- Ahmed's recorded run
@pytest.fixture(scope="module")
def recorded():
    return messages_from_csv(CSV, start_ts=T0, zone=1)


def test_the_recording_becomes_contract_v1(recorded):
    assert len(recorded) == 18              # 180 s in 10 s messages
    assert all(errors("vision", m) == [] for m in recorded)
    assert 220 <= recorded[0]["bird_count"] <= 250
    assert len(recorded[0]["regions"]) == 3
    assert recorded[0]["detections"] is None and recorded[0]["panting_fraction"] is None


def test_the_recorded_lighting_events_are_flagged_and_nothing_else(recorded):
    bad = [i * 10 for i, m in enumerate(recorded) if not m["image_quality"]["ok"]]
    assert bad == [100, 110]


def test_the_recording_goes_through_the_quality_gate(cfg, recorded):
    ing = VisionIngest(cfg.agent["vision"], cfg.timing["vision_stale_s"], expected_birds=None)
    statuses, activity = [], []
    for i, m in enumerate(recorded):
        ing.update(m, T0 + 10 * i)
        s = ing.snapshot(T0 + 10 * i)
        statuses.append(s["status"])
        activity.append(s["activity_index"])
    assert statuses.count("bad_quality") == 2 and statuses.count("ok") == 16
    assert activity[10] is None and activity[11] is None
    assert activity[15] > activity[3]        # the flock is more active after the light change
    assert ing.snapshot(T0 + 180 + 61)["status"] == "stale"


def tel(ts, t=24.0):
    return {"ts": iso(ts), "zone": 1, "t_air_c": t, "rh_pct": 50.0, "fan_pct": 30.0, "mode": "AUTO", "age_days": 21.0,
            "sensor_status": "ok", "overrides": []}


def edge_run(cfg, vision):
    broker = LocalBroker()
    rt = EdgeRuntime(broker.client("edge"), cfg, 1, vision_any_count=True)
    rt.timing = {**rt.timing, "agent_period_s": 10}     # one decision per message, so that none is skipped
    t = Topics(cfg.farm["farm_id"])
    cam, esp = broker.client("vision"), broker.client("esp32-z1")
    for i, m in enumerate(vision):
        now = T0 + 10 * i
        cam.publish(t.vision(1), m)
        esp.publish(t.telemetry(1), tel(now, 24.0 + 0.02 * i))
        rt.step(now)
    pick = lambda topic: [p for _, tp, p in broker.log if tp == topic]   # noqa: E731
    return pick(t.decision(1)), pick(t.cmd_agent(1))


def test_shadow_mode_logs_the_recording_without_changing_the_fan(cfg, recorded):
    with_vision, with_cmds = edge_run(cfg, recorded)
    assert with_vision and with_cmds
    assert with_vision[0]["inputs"]["behaviour"]["status"] == "ok"
    assert any(d["inputs"]["behaviour"]["status"] == "bad_quality" for d in with_vision)
    assert all(d["l3"]["applied"] is False for d in with_vision)


def test_shadow_mode_commands_match_a_run_with_no_vision(cfg, recorded):
    shadow_decisions, shadow_cmds = edge_run(cfg, recorded)
    empty = [{"contract": "x"}] * len(recorded)        # rejected: the edge sees no vision at all
    _, plain_cmds = edge_run(cfg, empty)
    assert [(c["stage"], c["fan_pct"]) for c in shadow_cmds] == [(c["stage"], c["fan_pct"]) for c in plain_cmds]


def test_shadow_decisions_are_logged_on_simulated_vision_and_leave_the_fan_alone(cfg):
    sc = load_scenario(SCEN / "warm_day_regulation.yaml")
    r = Simulation({**sc, "duration_h": 6}, cfg).run()
    plain = Simulation({**sc, "duration_h": 6, "vision": {"enabled": False}}, cfg).run()
    assert all(d["l3"]["applied"] is False for d in r.decisions)
    assert {d["inputs"]["behaviour"]["status"] for d in r.decisions} - {"no_data"} <= {"ok", "count_mismatch"}
    assert any(d["inputs"]["behaviour"]["status"] == "ok" for d in r.decisions)
    assert [(c["stage"], c["fan_pct"]) for c in r.commands] == [(c["stage"], c["fan_pct"]) for c in plain.commands]
