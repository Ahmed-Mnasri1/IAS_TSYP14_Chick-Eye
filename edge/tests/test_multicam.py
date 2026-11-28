"""Multi-camera fusion (docs/multi-camera.md): one floor map, one id per bird, crowds across blind spots."""
from pathlib import Path

import pytest

from spg.agent.vision_ingest import VisionIngest
from spg.multicam import FusionEngine, load_layouts
from spg.multicam.association import assign
from spg.multicam.geometry import Homography
from spg.runtime.bus import LocalBroker
from spg.runtime.edge_main import EdgeRuntime
from spg.runtime.fusion_main import FusionService
from spg.runtime.topics import Topics
from spg.schemas import errors
from spg.sim.multicam import SimCameras, load_scenario, place_flock

SEAM = Path(__file__).resolve().parents[1] / "scenarios" / "multicam" / "house_seam_huddle.yaml"
T0 = 1_800_000_000.0


@pytest.fixture
def house():
    mc, layout, flock = load_scenario(SEAM)
    return mc, layout, flock


def run(engine, cams, birds, frames=3, t0=T0, offline=frozenset()):
    out = None
    for k in range(frames):
        for m in cams.frame(birds, t0 + 10 * k, offline=offline):
            assert engine.on_camera(m)
        out = engine.fuse(t0 + 10 * k + 1)
    return out


# ---------------------------------------------------------------- geometry
def test_homography_fits_a_perspective_view_and_inverts():
    src = [(0, 0), (1280, 0), (1280, 960), (0, 960), (640, 480)]
    truth = Homography([[0.004, 0.001, 1.0], [0.0002, 0.006, 4.0], [0.00001, 0.0004, 1.0]])
    dst = [truth.apply(p) for p in src]
    h = Homography.from_points(src, dst)
    assert h.reprojection_error(src, dst) < 1e-6
    back = h.inverse().apply(h.apply((300, 700)))
    assert back == pytest.approx((300, 700), abs=1e-6)


def test_collinear_calibration_points_are_refused():
    with pytest.raises(ValueError):
        Homography.from_points([(0, 0), (1, 1), (2, 2), (3, 3)], [(0, 0), (1, 0), (2, 0), (3, 0)])


def test_hungarian_assignment_is_optimal():
    cost = [[4, 1, 3], [2, 0, 5], [3, 2, 2]]
    pairs = assign(cost)
    assert sum(cost[r][c] for r, c in pairs) == 5


# ---------------------------------------------------------------- the map
def test_layout_knows_overlaps_and_blind_areas(house):
    _, lay, _ = house
    assert lay.cameras_seeing((6.0, 2.0)) == {"A", "B"}          # the A | B overlap
    assert lay.cameras_seeing((6.0, 4.4)) == set()               # the blind strip
    assert lay.cameras_seeing((11.5, 0.5)) == set()              # behind B's heater hood
    assert lay.cameras_seeing((6.0, 6.0)) == {"C"}
    cov = lay.coverage({"A", "B", "C"})
    assert 0.7 < cov["covered_frac"] < 0.9 and cov["overlap_frac"] >= 0.05
    assert lay.region_of((6.0, 4.3)).name == "center" and lay.region_of((11.5, 0.5)).kind == "heat_source"


def test_the_pilot_config_loads(cfg):
    mc, layouts = load_layouts(cfg.config_dir, cfg.farm)
    lay = layouts[1]
    assert set(lay.cameras) == {"A", "B", "C"} and lay.expected_birds == 5
    assert all(c.reprojection_m < 1e-6 for c in lay.cameras.values())


# ---------------------------------------------------------------- the user's case
def test_a_huddle_split_across_cameras_and_a_blind_strip_is_found_only_by_fusion(house):
    mc, lay, flock = house
    birds = place_flock(lay, flock)
    out = run(FusionEngine(lay, mc), SimCameras(lay), birds)
    f = out["vision"]["fusion"]
    # no camera alone sees a gathering: each has a few birds at the edge of its frame
    assert not any(v["sees_gathering"] for v in f["single_camera_views"].values())
    # on the shared map they are one crowd, in the centre, most of it in the blind strip
    assert f["pattern"] == "gathering_center" and f["likely_cause"] == "cold"
    crowd = max(f["clusters"], key=lambda c: c["birds"])
    assert crowd["extends_into_blind"] and crowd["blind_estimate"] > 0
    assert set(crowd["cameras"]) == {"A", "B", "C"}
    assert errors("vision", out["vision"]) == []


def test_a_bird_in_an_overlap_is_one_bird(house):
    mc, lay, flock = house
    birds = place_flock(lay, flock)
    out = run(FusionEngine(lay, mc), SimCameras(lay), birds)
    f = out["vision"]["fusion"]
    visible = [p for p in birds.values() if lay.cameras_seeing(p)]
    twice = [p for p in visible if len(lay.cameras_seeing(p)) == 2]
    assert f["birds_seen"] == len(visible)
    assert f["duplicates_removed"] == len(twice) > 0
    both = [b for b in out["map"]["birds"] if b["cameras"] == ["A", "B"]]
    assert len(both) == len(twice) and all(set(b["links"]) == {"A", "B"} for b in both)


def test_a_spread_flock_is_not_a_gathering(house):
    mc, lay, _ = house
    birds = place_flock(lay, {"huddles": []})
    out = run(FusionEngine(lay, mc), SimCameras(lay), birds)
    assert out["vision"]["fusion"]["pattern"] == "spread"


# ---------------------------------------------------------------- identity over time
def walk(engine, cams, path, others=None, t0=T0):
    gids = []
    for k, p in enumerate(path):
        for m in cams.frame({999: p, **(others or {})}, t0 + 2 * k):
            engine.on_camera(m)
        out = engine.fuse(t0 + 2 * k + 0.5)
        mine = [b for b in out["map"]["birds"] if abs(b["xy_m"][0] - p[0]) < 0.2 and abs(b["xy_m"][1] - p[1]) < 0.2]
        gids.append((mine[0]["id"], mine[0]["state"]) if mine else (None, None))
    return gids, out


def test_a_bird_keeps_its_id_from_camera_a_to_camera_b(house):
    mc, lay, _ = house
    path = [(4.0 + 0.2 * k, 1.0) for k in range(20)]         # 4.0 -> 7.8 m: A only, overlap, B only
    gids, out = walk(FusionEngine(lay, mc), SimCameras(lay), path)
    assert len({g for g, _ in gids}) == 1


def test_a_bird_that_crosses_a_blind_strip_is_hidden_then_found_again(house):
    mc, lay, _ = house
    path = [(3.0, 3.4 + 0.2 * k) for k in range(10)]         # 3.4 -> 5.2 m: A, the blind strip, C
    eng = FusionEngine(lay, mc)
    gids, _ = walk(eng, SimCameras(lay), path)
    seen = [g for g, s in gids if s == "seen"]
    assert len(set(seen)) == 1
    assert any(len(lay.cameras_seeing(p)) == 0 for p in path)
    assert len(eng.tracker.tracks) == 1


def test_a_camera_that_stops_turns_its_area_blind_not_empty(house):
    mc, lay, _ = house
    birds = {1: (9.0, 2.0), 2: (9.5, 2.5), 3: (2.0, 2.0)}     # 1, 2: B only; 3: A only
    eng, cams = FusionEngine(lay, mc), SimCameras(lay)
    run(eng, cams, birds, frames=2)
    out = run(eng, cams, birds, frames=1, t0=T0 + 60, offline={"B"})   # B silent for a minute
    f = out["vision"]["fusion"]
    assert f["cameras_online"] == ["A", "C"] and f["cameras"]["B"]["reason"] == "stale"
    assert f["hidden_tracks"] == 2 and out["vision"]["bird_count"] == 3


def test_the_same_bird_flagged_by_two_cameras_is_one_alert(house):
    mc, lay, _ = house
    eng, cams = FusionEngine(lay, mc), SimCameras(lay)
    birds = {1: (6.0, 2.0)}
    run(eng, cams, birds, frames=1)
    msgs = cams.frame(birds, T0 + 10)
    for m in msgs:
        if m["detections"]:
            m["health_alerts"] = [{"type": "inactive", "confidence": 0.8, "track_id": m["detections"][0]["track_id"],
                                   "bird_box": m["detections"][0]["box"]}]
        eng.on_camera(m)
    out = eng.fuse(T0 + 11)
    alerts = out["vision"]["health_alerts"]
    assert len(alerts) == 1 and alerts[0]["camera"] in ("A", "B") and alerts[0]["frame_wh"] == [1280, 960]


def test_unknown_cameras_are_rejected(house):
    mc, lay, _ = house
    eng = FusionEngine(lay, mc)
    m = SimCameras(lay).frame({1: (2.0, 2.0)}, T0)[0]
    assert not eng.on_camera({**m, "camera": "Z"})


# ---------------------------------------------------------------- into the existing agent
def test_the_fused_message_feeds_the_edge_unchanged(house, cfg):
    mc, lay, flock = house
    out = run(FusionEngine(lay, mc), SimCameras(lay), place_flock(lay, flock))
    ingest = VisionIngest(cfg.agent["vision"], 60, expected_birds=60)
    assert ingest.update(out["vision"], T0 + 25)
    s = ingest.snapshot(T0 + 25)
    assert s["status"] == "ok", s
    assert s["huddling_index"] is not None and s["gathering"]["pattern"] == "gathering_center"


def test_too_many_fused_birds_is_still_a_wrong_picture(house, cfg):
    mc, lay, flock = house
    out = run(FusionEngine(lay, mc), SimCameras(lay), place_flock(lay, flock))
    ingest = VisionIngest(cfg.agent["vision"], 60, expected_birds=20)
    ingest.update(out["vision"], T0 + 25)
    assert ingest.snapshot(T0 + 25)["status"] == "count_mismatch"


def test_fusion_service_on_the_bus_reaches_the_edge_runtime(cfg):
    broker = LocalBroker()
    now = [T0]
    _, layouts = load_layouts(cfg.config_dir, cfg.farm)
    svc = FusionService(broker.client("fusion"), cfg, 1, clock=lambda: now[0])
    edge = EdgeRuntime(broker.client("edge"), cfg, 1)
    t = Topics(cfg.farm["farm_id"])
    cams = SimCameras(layouts[1], bird_size_m=0.05)
    chicks = {1: (0.38, 0.1), 2: (0.40, 0.15), 3: (0.42, 0.12), 4: (0.1, 0.5), 5: (0.7, 0.5)}
    cam_bus = broker.client("vision")
    for m in cams.frame(chicks, now[0]):
        cam_bus.publish(t.vision_cam(1, m["camera"]), m)
    fused = [p for c, topic, p in broker.log if topic == t.vision(1)]
    assert len(fused) == 1 and fused[0]["fusion"]["cameras_online"] == ["A", "B", "C"]
    assert edge.vision_ingest.latest is fused[0]
    assert any(topic == t.vision_map(1) for _, topic, _ in broker.log)


def test_a_silent_camera_does_not_stop_the_fusion(cfg):
    broker = LocalBroker()
    now = [T0]
    _, layouts = load_layouts(cfg.config_dir, cfg.farm)
    svc = FusionService(broker.client("fusion"), cfg, 1, period_s=10, clock=lambda: now[0])
    t = Topics(cfg.farm["farm_id"])
    cams = SimCameras(layouts[1], bird_size_m=0.05)
    for m in cams.frame({1: (0.2, 0.2)}, now[0], offline={"C"}):
        broker.client("vision").publish(t.vision_cam(1, m["camera"]), m)
    assert not [p for _, topic, p in broker.log if topic == t.vision(1)]     # waits for C ...
    now[0] += 10
    svc.tick()                                                                # ... until the timer
    fused = [p for _, topic, p in broker.log if topic == t.vision(1)]
    assert len(fused) == 1 and fused[0]["fusion"]["cameras"]["C"]["reason"] == "no_data"
