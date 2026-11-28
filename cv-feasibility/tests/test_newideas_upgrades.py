"""Tests for the newideas.md upgrades: relative-mode digital twin, JPEG ring buffer, honest
scorecard, and the experiment simulator hooks (experiments/common.py)."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "cv-feasibility" / "scripts", ROOT / "experiments", ROOT / "edge"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from behavioral_digital_twin import BehavioralDigitalTwin  # noqa: E402
from proxy_scorecard import ProxyScorecard  # noqa: E402


def _flock(t, still_id=None, walk=True):
    dets = []
    for i in range(12):
        walking = walk and i != still_id
        x = 100 + (i % 4) * 60 + (25 * math.sin(2 * math.pi * t / 47 + i) if walking else 0)
        y = 100 + (i // 4) * 60
        dets.append({"box": [x, y, 30, 30], "track_id": i + 1, "confidence": 0.9})
    return dets


def test_legacy_mode_cannot_alert_on_inactivity_alone():
    """Documented limitation: with the default weights M alone tops at 0.45 < 0.70."""
    tw = BehavioralDigitalTwin()
    alerts = []
    for t in range(0, 600, 1):
        alerts += tw.update(_flock(t, still_id=0), [800, 600], zone_activity=1.0, now=float(t))
    assert not [a for a in alerts if a["track_id"] == 1]


def test_relative_mode_flags_the_one_still_bird_and_not_the_others():
    tw = BehavioralDigitalTwin(mode="relative", window_s=300.0, sustain_s=30.0, component_threshold=0.85)
    alerts = []
    for t in range(0, 900):
        alerts += tw.update(_flock(t, still_id=0), [800, 600], zone_activity=1.0, now=float(t))
    ids = {a["track_id"] for a in alerts}
    assert 1 in ids
    assert ids == {1}
    assert alerts[0]["type"] == "inactive"


def test_relative_mode_suppressed_when_the_zone_rests():
    tw = BehavioralDigitalTwin(mode="relative", window_s=300.0, sustain_s=30.0)
    alerts = []
    for t in range(0, 900):
        alerts += tw.update(_flock(t, still_id=0), [800, 600], zone_activity=0.05, now=float(t))
    assert not [a for a in alerts if a["type"] == "inactive"]


def test_gap_tolerance_keeps_evidence_over_a_missed_detection():
    tw = BehavioralDigitalTwin(mode="relative", window_s=300.0, gap_tolerance_s=5.0)
    for t in range(0, 200):
        dets = _flock(t)
        if t == 150:
            dets = dets[1:]                 # bird 1 missed for one frame
        tw.update(dets, [800, 600], zone_activity=1.0, now=float(t))
    assert tw.birds[1].evidence_s >= 120.0


def test_ring_buffer_jpeg_mode_is_smaller_and_exports(tmp_path):
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    from incident_ring_buffer import IncidentRingBuffer
    raw = IncidentRingBuffer(buffer_seconds=2.0, max_fps=5.0)
    jpg = IncidentRingBuffer(buffer_seconds=2.0, max_fps=5.0, jpeg_quality=80)
    for i in range(10):
        f = np.full((120, 160, 3), 40 + i, np.uint8)
        raw.push(f, i * 0.2)
        jpg.push(f, i * 0.2)
    assert jpg.memory_bytes() < raw.memory_bytes() / 5
    out = jpg.export_incident(track_id=3, bird_box=[10, 10, 30, 30], alert_type="inactive", out_dir=tmp_path)
    assert out["snapshot_path"] and Path(out["snapshot_path"]).exists()


def test_scorecard_parses_iso_timestamps_and_never_invents_a_baseline():
    sc = ProxyScorecard()
    res = sc.evaluate(telemetry=[{"fan_pct": 50.0}] * 36,
                      events=[{"onset_at": "2026-12-01T10:00:00Z", "alerted_at": "2026-12-01T10:01:30Z"}],
                      crt_records=[], esi_series=[0.4] * 36)
    assert res.mttd_s == 90.0
    assert res.baseline_tdh_hours is None and res.tdh_reduction_pct is None
    assert res.mean_crt_s is None
    report = sc.generate_markdown_report(res)
    assert "NOT MEASURED" in report
    assert "PASSED" not in report


def test_scorecard_fails_when_target_missed():
    sc = ProxyScorecard(mttd_target_s=60.0)
    res = sc.evaluate(telemetry=[{"fan_pct": 50.0}], events=[{"onset_at": 0.0, "alerted_at": 300.0}], crt_records=[])
    assert "| **MTTD (Mean Time to Detect)** | `300.0 s` |" in sc.generate_markdown_report(res)
    assert "FAIL" in sc.generate_markdown_report(res)


def test_experiment_hooks_degrade_airflow_but_not_rpm():
    common = pytest.importorskip("common")
    cfg = common.load_cfg()
    sc = common.commercial(common.scenario("fan_failure"))
    sc.update(faults=[], duration_h=0.5)
    sim = common.make_sim(sc, cfg)
    common.add_airflow_degradation(sim, 0.0, 1.0, 0.1)
    house = common.record_house(sim)
    r = sim.run()
    assert all(h["flow"] < 0.15 * sim.house.p.fan_max_flow_m3s / 0.1 + 0.06 for h in house[10:])
    assert not [e for e in r.events.values() if e["type"] == "fan_stopped"]   # the tachometer is blind to it


def test_bang_bang_runs_fans_at_0_or_100():
    common = pytest.importorskip("common")
    cfg = common.load_cfg()
    sc = common.commercial(common.scenario("warm_day_regulation"))
    sc.update(duration_h=2.0, faults=[{"kind": "agent_crash", "at_h": 0.0}])
    sim = common.make_sim(sc, cfg)
    common.make_bang_bang(sim)
    r = sim.run()
    later = [t["fan_pct"] for t in r.telemetry[30:]]
    assert set(round(x) for x in later) <= {0, 100}
