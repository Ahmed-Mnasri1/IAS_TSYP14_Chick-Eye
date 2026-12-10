"""Camera tab, edge side: the camera hub (frames, boxes, clip), its HTTP routes (MJPEG on the farm
network, read-only camera token) and the bridge's mirroring to Firestore (remote view)."""
from __future__ import annotations

import base64
import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from bridge.firebase_bridge import FirebaseBridge, _blobs
from bridge.outbox import Outbox
from edge_api.api import create_app
from edge_api.camera import BOUNDARY, CameraHub, Frame, SyntheticPen, draw_overlay
from edge_api.db import Store
from spg.config import Config
from spg.runtime.bus import LocalBroker
from spg.runtime.topics import Topics
from spg.schemas import errors
from spg.timeutil import iso

from .test_bridge import F, FakeCloud, FakeMessenger

TOKEN = "test-token-0123456789"
CAM = "camera-token-9876543210"
T0 = 1_795_000_000.0
RECORDING = Topics("zaghouan-01")


class Clock:
    def __init__(self):
        self.now = T0

    def __call__(self):
        return self.now


class NoBoxes:
    """A recording or a camera: frames without boxes (they come from the vision messages)."""
    kind = "video"

    def read(self, now):
        img = Image.new("RGB", (1280, 720), (90, 90, 90))
        out = io.BytesIO()
        img.save(out, "JPEG")
        return Frame(out.getvalue(), now, (1280, 720), None)


def vision_msg(ts: float, boxes=((100, 100, 40, 40, 7),), quality=True) -> dict:
    return {"contract": "v1", "ts": iso(ts), "zone": 1, "model": "yolo11n", "bird_count": len(boxes), "tracked": len(boxes),
            "immobile": None, "image_quality": {"ok": quality, "reason": None if quality else "dark"},
            "activity": 0.3, "regions": None, "frame_wh": [1920, 1080],
            "detections": [{"box": [x, y, w, h], "track_id": tid, "confidence": 0.9} for x, y, w, h, tid in boxes],
            "panting_fraction": None, "health_alerts": []}


def health_event(eid="ev1", track=3) -> dict:
    return {"id": eid, "zone": 1, "type": "health_alert", "state": "ACTIVE_UNACK",
            "observed": {"track_id": track, "bird_box": [200, 200, 50, 50], "frame_wh": [640, 480], "confidence": 0.8}}


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def hub(clock):
    sent: list[tuple[str, dict]] = []
    h = CameraHub(SyntheticPen(), publish=lambda leaf, m: sent.append((leaf, m)), clock=clock, snapshot_period_s=300)
    h.sent = sent
    for i in range(24):                      # 6 s at 4 fps
        clock.now = T0 + i * 0.25
        h.tick()
    return h


def api(hub, cam_token=CAM):
    cfg = Config.load()
    app = create_app(Store(":memory:"), LocalBroker().client("bridge"), cfg, TOKEN, clock=hub.clock,
                     camera=hub, camera_token=cam_token)
    return TestClient(app)


# ------------------------------------------------------------------ the hub
def test_synthetic_pen_has_the_five_pilot_chicks_with_boxes_inside_the_frame(hub):
    f = hub.frame
    img = Image.open(io.BytesIO(f.jpeg))
    assert img.size == f.wh == (640, 480)
    dets, origin = hub.detections(f)
    assert origin == "source" and sorted(d["track_id"] for d in dets) == [1, 2, 3, 4, 5]
    for d in dets:
        x, y, w, h = d["box"]
        assert 0 <= x and 0 <= y and x + w <= 640 and y + h <= 480 and w > 0 and h > 0


def test_huddling_brings_the_chicks_together(clock):
    pen = SyntheticPen()

    def spread():
        xs = [b.x for b in pen.birds]
        ys = [b.y for b in pen.birds]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))
    pen.mood = "spread"
    for i in range(120):
        pen.read(T0 + i * 0.25)
    wide = spread()
    pen.mood = "huddle"
    for i in range(120, 280):
        pen.read(T0 + i * 0.25)
    assert spread() < wide * 0.7


def test_status_goes_offline_when_frames_stop_and_flags_stale_vision(hub, clock):
    s = hub.status()
    assert s["online"] and s["source"] == "synthetic" and s["boxes"] == 5 and s["vision"] is None
    hub.on_vision("t", vision_msg(clock.now))
    assert hub.status()["vision"]["stale"] is False
    clock.now += 61
    s = hub.status()
    assert s["online"] is False and s["vision"]["stale"] is True


def test_a_recording_takes_its_boxes_from_fresh_vision_messages_scaled_to_the_frame(clock):
    h = CameraHub(NoBoxes(), clock=clock)
    h.tick()
    assert h.detections(h.frame) == ([], None)
    h.on_vision("t", vision_msg(clock.now, boxes=((960, 540, 96, 54, 11),)))
    dets, origin = h.detections(h.frame)
    assert origin == "vision" and dets[0]["track_id"] == 11
    assert dets[0]["box"] == pytest.approx([640, 360, 64, 36])        # 1920x1080 -> 1280x720
    clock.now += 61
    assert h.detections(h.frame) == ([], None)                         # stale: no boxes rather than wrong ones


def test_overlay_draws_without_changing_the_size(hub):
    out = draw_overlay(hub.frame.jpeg, hub.detections(hub.frame)[0], highlight=2, label="Bird #2")
    assert Image.open(io.BytesIO(out)).size == (640, 480)


def test_mjpeg_parts_carry_their_boxes(hub):
    parts = list(hub.mjpeg(max_frames=1))
    head, _, rest = parts[0].partition(b"\r\n\r\n")
    lines = head.decode().split("\r\n")
    assert lines[0] == f"--{BOUNDARY}"
    h = dict(line.split(": ", 1) for line in lines[1:])
    jpeg = rest[: int(h["Content-Length"])]
    assert jpeg[:2] == b"\xff\xd8" and Image.open(io.BytesIO(jpeg)).size == (640, 480)
    assert len(json.loads(h["X-SPG-Detections"])) == 5 and h["X-SPG-Frame"] == "640,480"


def test_a_snapshot_is_published_about_every_five_minutes(hub, clock):
    snaps = [m for leaf, m in hub.sent if leaf == "camera/snapshot"]
    assert len(snaps) == 1                                             # the first frame, then every 300 s
    for i in range(40):
        clock.now += 10
        hub.tick()
    snaps = [m for leaf, m in hub.sent if leaf == "camera/snapshot"]
    assert len(snaps) == 2
    m = snaps[-1]
    assert errors("camera_snapshot", m) == []
    assert len(m["jpeg_b64"]) < 120_000 and m["frame_wh"][0] <= 480    # small: Firestore, 1 write
    assert Image.open(io.BytesIO(base64.b64decode(m["jpeg_b64"]))).size == tuple(m["frame_wh"])


def test_a_health_alert_sends_its_frame_and_a_clip_of_at_most_ten_seconds(hub, clock):
    for i in range(80):                                                # 20 s more
        clock.now += 0.25
        hub.tick()
    hub.on_event("t", health_event())
    media = [m for leaf, m in hub.sent if leaf == "camera/media"]
    assert len(media) == 1
    m = media[0]
    assert errors("camera_media", m) == []
    assert m["event_id"] == "ev1" and m["track_id"] == 3
    assert 1 <= len(m["clip"]) <= 20 and m["clip_s"] <= 10
    assert len(json.dumps(m)) < 900_000                                 # fits one Firestore document
    alert_snaps = [s for leaf, s in hub.sent if leaf == "camera/snapshot" and s["reason"] == "alert"]
    assert alert_snaps and alert_snaps[0]["event_id"] == "ev1"
    hub.on_event("t", health_event())                                  # once per event
    assert len([1 for leaf, _ in hub.sent if leaf == "camera/media"]) == 1
    hub.on_event("t", {**health_event("ev2"), "type": "fan_stopped"})  # only vision alerts
    assert len([1 for leaf, _ in hub.sent if leaf == "camera/media"]) == 1


def test_a_recording_is_played_in_a_loop(tmp_path, clock):
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    from edge_api.camera import OpenCvSource

    path = tmp_path / "rec.avi"
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 240))
    for i in range(5):
        w.write(np.full((240, 320, 3), i * 40, np.uint8))
    w.release()
    src = OpenCvSource(f"video:{path}")
    frames = [src.read(T0 + i * 0.1) for i in range(12)]               # more frames than the file has
    assert all(f is not None and f.wh == (320, 240) and f.detections is None for f in frames)


class _FakeCv2:
    CAP_PROP_FRAME_WIDTH, CAP_PROP_FRAME_HEIGHT, CAP_PROP_ZOOM = 3, 4, 27
    CAP_DSHOW, CAP_ANY = 700, 0


class _FakeCap:
    """A webcam with a fixed list of modes; any other size leaves the current one."""

    def __init__(self, modes, zoom=-1.0):
        self.modes, self.wh, self.zoom, self.asked = modes, (640, 480), zoom, [0, 0]

    def set(self, prop, value):
        if prop == _FakeCv2.CAP_PROP_ZOOM:
            self.zoom = max(100.0, value)           # a driver clamps to its minimum
            return True
        self.asked[0 if prop == _FakeCv2.CAP_PROP_FRAME_WIDTH else 1] = int(value)
        if tuple(self.asked) in self.modes:
            self.wh = tuple(self.asked)
        return True

    def get(self, prop):
        return {_FakeCv2.CAP_PROP_FRAME_WIDTH: self.wh[0], _FakeCv2.CAP_PROP_FRAME_HEIGHT: self.wh[1],
                _FakeCv2.CAP_PROP_ZOOM: self.zoom}[prop]


def test_a_usb_camera_opens_at_its_largest_mode_not_a_crop():
    from edge_api.camera import open_widest

    hd = _FakeCap({(1280, 720), (640, 480), (640, 360)})              # the laptop's HD UVC WebCam
    assert open_widest(hd, _FakeCv2) == (1280, 720)
    pc = _FakeCap({(640, 480), (352, 288), (320, 240)})               # the USB2.0 PC CAMERA: 4:3 only
    assert open_widest(pc, _FakeCv2) == (640, 480)


def test_the_zoom_goes_to_its_minimum_only_when_the_camera_has_one():
    from edge_api.camera import open_widest

    zoomed = _FakeCap({(640, 480)}, zoom=300.0)
    open_widest(zoomed, _FakeCv2)
    assert zoomed.zoom == 100.0
    none = _FakeCap({(640, 480)})
    open_widest(none, _FakeCv2)
    assert none.zoom == -1.0                                           # never touched


def test_usb_cameras_use_directshow_on_windows_only():
    from edge_api.camera import device_backend

    assert device_backend(_FakeCv2, "win32") == _FakeCv2.CAP_DSHOW
    assert device_backend(_FakeCv2, "linux") == _FakeCv2.CAP_ANY


# ------------------------------------------------------------------ HTTP (the phone on the farm network)
def test_camera_routes_need_a_token_and_the_camera_token_opens_only_them(hub):
    http = api(hub)
    assert http.get("/zones/1/camera/status").status_code == 401
    assert http.get("/zones/1/camera/status", params={"token": "wrong-token-000000000"}).status_code == 401
    assert http.get("/zones/1/camera/status", params={"token": CAM}).status_code == 200
    assert http.get("/zones/1/camera/status", headers={"Authorization": f"Bearer {TOKEN}"}).status_code == 200
    assert http.get("/zones/1/state", headers={"Authorization": f"Bearer {CAM}"}).status_code == 401
    assert http.get("/zones/2/camera/status", params={"token": CAM}).status_code == 404


def test_the_camera_token_must_differ_from_the_api_token(hub):
    with pytest.raises(ValueError):
        api(hub, cam_token=TOKEN)
    with pytest.raises(ValueError):
        api(hub, cam_token="short")


def test_frame_and_stream_over_http(hub):
    http = api(hub)
    r = http.get("/zones/1/camera/frame.jpg", params={"token": CAM})
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert len(json.loads(r.headers["x-spg-detections"])) == 5 and r.headers["cache-control"] == "no-store"
    r = http.get("/zones/1/camera/frame.jpg", params={"token": CAM, "overlay": "true"})
    assert r.status_code == 200 and r.content != hub.frame.jpeg
    r = http.get("/zones/1/camera/stream.mjpg", params={"token": CAM, "frames": 1})
    assert r.status_code == 200 and r.headers["content-type"].startswith("multipart/x-mixed-replace")
    assert r.content.startswith(f"--{BOUNDARY}".encode())


def test_no_frame_yet_is_camera_offline(clock):
    h = CameraHub(SyntheticPen(), clock=clock)
    http = api(h)
    assert http.get("/zones/1/camera/frame.jpg", params={"token": CAM}).status_code == 503
    assert http.get("/zones/1/camera/status", params={"token": CAM}).json()["online"] is False


def test_alert_media_is_served_on_the_farm_network(hub):
    hub.on_event("t", health_event("ev9"))
    http = api(hub)
    r = http.get("/zones/1/camera/media/ev9", params={"token": CAM})
    assert r.status_code == 200 and r.json()["event_id"] == "ev9"
    assert http.get("/zones/1/camera/media/nope", params={"token": CAM}).status_code == 404


# ------------------------------------------------------------------ bridge (remote view)
class BridgeRig:
    def __init__(self):
        self.cfg = Config.load()
        self.broker = LocalBroker()
        self.clock = Clock()
        self.cloud = FakeCloud()
        self.edge = self.broker.client("edge")
        self.bridge = FirebaseBridge(self.broker.client("bridge"), self.cloud, FakeMessenger(self.cloud), Outbox(),
                                     self.cfg, clock=self.clock, edge_lan={"base_url": "http://192.168.43.10:8080",
                                                                           "camera_token": CAM})


def test_bridge_limits_periodic_snapshots_and_stores_bytes(hub, clock):
    rig = BridgeRig()
    t = RECORDING
    snap = hub.snapshot_message("periodic")
    rig.edge.publish(t.zone(1, "camera/snapshot"), snap)
    rig.clock.now += 60
    rig.edge.publish(t.zone(1, "camera/snapshot"), {**snap, "ts": iso(T0 + 60)})   # too soon: dropped
    rig.bridge.step()
    doc = rig.cloud.docs[f"{F}/zones/1/camera/latest"]
    assert isinstance(doc["jpeg"], bytes) and doc["jpeg"][:2] == b"\xff\xd8" and "jpeg_b64" not in doc
    assert doc["ts"] == snap["ts"]
    rig.edge.publish(t.zone(1, "camera/snapshot"), {**hub.snapshot_message("alert", "ev1"), "ts": iso(T0 + 61)})
    rig.bridge.step()
    assert rig.cloud.docs[f"{F}/zones/1/camera/latest"]["reason"] == "alert"       # alerts always go
    assert rig.cloud.docs[f"{F}/private/edge_lan"]["camera_token"] == CAM


def test_bridge_writes_alert_media_as_bytes(hub):
    rig = BridgeRig()
    m = hub.publish_media(health_event("ev5"))
    rig.edge.publish(RECORDING.zone(1, "camera/media"), m)
    rig.bridge.step()
    doc = rig.cloud.docs[f"{F}/zones/1/media/ev5"]
    assert isinstance(doc["frame"], bytes) and all(isinstance(c["jpeg"], bytes) for c in doc["clip"])


def test_snapshot_writes_stay_far_under_the_spark_quota(hub):
    """5-min snapshots: 288 writes a day, on top of the bridge's ~1,730 (Step 7): about 10 % of 20k."""
    rig = BridgeRig()
    snap = hub.snapshot_message("periodic")
    for i in range(24 * 60):                 # a snapshot every minute for a day (the hub sends one per 5 min)
        rig.clock.now = T0 + i * 60
        rig.edge.publish(RECORDING.zone(1, "camera/snapshot"), snap)
        rig.bridge.step()
    assert rig.cloud.writes <= 24 * 60 * 60 / 240 + 2      # +1 edge_lan, +1 the first


def test_blobs_converts_nested_base64():
    out = _blobs({"a_b64": base64.b64encode(b"xy").decode(), "clip": [{"jpeg_b64": base64.b64encode(b"z").decode()}],
                  "n": 1})
    assert out == {"a": b"xy", "clip": [{"jpeg": b"z"}], "n": 1}


def test_a_flagged_bird_is_red_until_the_farmer_acknowledges_then_red_again_if_flagged_anew(clock):
    """Demo (2026-12-04): the flipped chick is a red box in the app's live view; acknowledged in the
    app, it turns green; stood up and flipped again, red again."""
    h = CameraHub(NoBoxes(), clock=clock, publish=lambda leaf, m: None)
    h.tick()

    def hot_of(track):
        return next(d.get("hot", False) for d in h.detections(h.frame)[0] if d["track_id"] == track)

    flagged = vision_msg(clock.now, boxes=((100, 100, 40, 40, 5), (300, 100, 40, 40, 6)))
    flagged["detections"][0]["hot"] = True
    h.on_vision("t", flagged)
    assert hot_of(5) is True and hot_of(6) is False
    h.on_event("t", {**health_event("ev9", track=5), "state": "ACTIVE_ACK"})
    assert hot_of(5) is False                                   # the farmer has seen it
    h.on_vision("t", flagged)
    assert hot_of(5) is False                                   # still flipped, still acknowledged
    h.on_vision("t", vision_msg(clock.now, boxes=((100, 100, 40, 40, 5),)))   # stood up
    h.on_vision("t", flagged)                                   # flipped again
    assert hot_of(5) is True


# ---------------------------------------------------------------------------------- live MJPEG input
def _jpeg_bytes(w, h, shade):
    import io as _io

    from PIL import Image as _Image

    out = _io.BytesIO()
    _Image.new("RGB", (w, h), (shade, shade, shade)).save(out, "JPEG")
    return out.getvalue()


def test_mjpeg_url_source_keeps_only_the_newest_frame():
    """The camera sends faster than the hub reads: the app must get the newest picture, not a queue."""
    import io as _io
    from contextlib import nullcontext

    from edge_api.camera import MjpegUrlSource, iter_jpegs

    frames = [_jpeg_bytes(1280, 960, 10 * k) for k in range(12)]
    body = b"".join(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(j) + j + b"\r\n"
                    for j in frames)
    assert list(iter_jpegs(_io.BytesIO(body), chunk=1000)) == frames

    src = MjpegUrlSource("http://pi:8090/raw.mjpg", opener=lambda url, timeout: nullcontext(_io.BytesIO(body)),
                         start=False)
    assert src.read(0.0) is None
    src.pump()                                  # 12 pictures arrive between two reads
    f = src.read(1.0)
    assert f.wh == (640, 480) and src.received == 12
    from PIL import Image as _Image
    assert _Image.open(_io.BytesIO(f.jpeg)).getpixel((5, 5))[0] >= 105   # the 12th (shade 110), not the 1st
    assert src.read(1.2) is None                # nothing new since: the hub keeps its frame and its age


def test_url_specs_use_the_latest_frame_reader():
    from edge_api.camera import MjpegUrlSource, make_source

    src = make_source("url:http://127.0.0.1:9/raw.mjpg")
    try:
        assert isinstance(src, MjpegUrlSource) and src.kind == "url"
    finally:
        src.close()
