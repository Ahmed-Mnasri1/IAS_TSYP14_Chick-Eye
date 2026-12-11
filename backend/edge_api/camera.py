"""What the vision sees, for the app's Camera tab (D4 still open: the camera is not bought yet).

A CameraHub keeps the latest frame of one camera, the boxes to draw over it and the last 10 s of
frames (for the clip of a health alert). It serves, through the edge API:
    /zones/{z}/camera/stream.mjpg   live MJPEG for a phone on the farm network. Each part carries
                                    its boxes in an X-SPG-Detections header, so the app can show
                                    or hide them at once (overlay=1 burns them in, for VLC)
    /zones/{z}/camera/frame.jpg     one frame (same headers), for browsers that cannot stream
    /zones/{z}/camera/status        online, source, vision freshness and image quality, L3 mode
    /zones/{z}/camera/media/{id}    a health alert's frame and clip
and it publishes on the bus, for the bridge to put in Firestore (the phone away from the farm):
    zone/{z}/camera/snapshot   a small JPEG about every 5 min, and one at each health alert
    zone/{z}/camera/media      a health alert's frame (bird highlighted) and its clip, <= 10 s

Frame sources:
    synthetic   a drawn pen with the pilot's 5 chicks that move, huddle or spread, with exact boxes and
                track ids (demo mode, tests)
    video:PATH  a recording played in a loop as a fake live stream (Ahmed's recording). Its boxes come
                from the vision messages (contract v1), like a real camera
    device:N    a USB camera (OpenCV), or url:rtsp://... / url:http://.../stream.mjpg on the machine
                that runs the vision (D4: laptop or Pi)
"""
from __future__ import annotations

import base64
import io
import json
import math
import random
import threading
import time
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Iterator, Protocol

from PIL import Image, ImageDraw

from spg.timeutil import iso, parse_iso

BOUNDARY = "spgframe"
CLIP_S = 10.0           # health-alert clips are 10 s at most
CLIP_FPS = 2.0
MAX_DETECTIONS = 300    # keeps the per-frame header small
MAX_MEDIA_BYTES = 900_000   # a Firestore document holds 1 MiB
SOI, EOI = bytes([0xFF, 0xD8]), bytes([0xFF, 0xD9])   # JPEG start and end markers


@dataclass
class Frame:
    jpeg: bytes
    ts: float
    wh: tuple[int, int]
    detections: list[dict] | None = None    # None: the source has none (use the vision messages)


class FrameSource(Protocol):
    kind: str

    def read(self, now: float) -> Frame | None: ...


# ---------------------------------------------------------------------------------------------- sources
@dataclass
class _Chick:
    tid: int
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    still: bool = False


class SyntheticPen:
    """A top view of the pilot pen (80 x 60 cm, feeder and drinker) with chicks that move. The
    behaviour follows `mood`: normal, huddle (cold), spread (hot), odd_one (one bird still)."""
    kind = "synthetic"

    def __init__(self, birds: int = 5, size: tuple[int, int] = (640, 480), seed: int = 7):
        self.w, self.h = size
        self.rng = random.Random(seed)
        self.mood = "normal"
        self.birds = [_Chick(i + 1, self.rng.uniform(140, 500), self.rng.uniform(120, 380)) for i in range(birds)]
        self._last: float | None = None

    def _step(self, dt: float) -> None:
        cx, cy = self.w * 0.5, self.h * 0.55
        for i, b in enumerate(self.birds):
            b.still = self.mood == "odd_one" and i == 0
            if b.still:
                b.vx = b.vy = 0.0
                continue
            ax, ay = self.rng.gauss(0, 60), self.rng.gauss(0, 60)
            if self.mood == "huddle":
                ax += (cx - b.x) * 0.9
                ay += (cy - b.y) * 0.9
            elif self.mood == "spread":
                ax += (b.x - cx) * 0.5
                ay += (b.y - cy) * 0.5
            b.vx = max(-90.0, min(90.0, b.vx * 0.85 + ax * dt))
            b.vy = max(-90.0, min(90.0, b.vy * 0.85 + ay * dt))
            b.x = min(self.w - 70, max(70, b.x + b.vx * dt))
            b.y = min(self.h - 60, max(70, b.y + b.vy * dt))

    def read(self, now: float) -> Frame:
        dt = 0.25 if self._last is None else max(0.0, min(1.0, now - self._last))
        self._last = now
        self._step(dt)
        img = Image.new("RGB", (self.w, self.h), (214, 196, 160))           # wood shavings
        d = ImageDraw.Draw(img)
        for _ in range(220):                                                 # litter texture
            x, y = self.rng.randrange(self.w), self.rng.randrange(self.h)
            d.point((x, y), fill=(196, 176, 138))
        d.rectangle((40, 40, self.w - 40, self.h - 30), outline=(120, 96, 60), width=8)   # pen walls
        d.ellipse((self.w - 150, 60, self.w - 70, 140), fill=(150, 150, 160), outline=(90, 90, 100), width=3)
        d.text((self.w - 138, 145), "drinker", fill=(70, 60, 50))
        d.rectangle((70, self.h - 110, 210, self.h - 60), fill=(170, 120, 70), outline=(110, 80, 40), width=3)
        d.text((80, self.h - 128), "feeder", fill=(70, 60, 50))
        dets = []
        for b in self.birds:
            r = 22
            angle = math.atan2(b.vy, b.vx) if (b.vx or b.vy) else 0.0
            d.ellipse((b.x - r, b.y - r * 0.8, b.x + r, b.y + r * 0.8), fill=(250, 214, 72), outline=(205, 160, 30))
            hx, hy = b.x + math.cos(angle) * 18, b.y + math.sin(angle) * 14
            d.ellipse((hx - 10, hy - 10, hx + 10, hy + 10), fill=(252, 224, 96), outline=(205, 160, 30))
            d.polygon([(hx + math.cos(angle) * 9, hy + math.sin(angle) * 9),
                       (hx + math.cos(angle) * 16 - 3, hy + math.sin(angle) * 16),
                       (hx + math.cos(angle) * 9, hy + math.sin(angle) * 9 + 5)], fill=(230, 120, 30))
            x0, y0 = min(b.x - r, hx - 10), min(b.y - r * 0.8, hy - 10)
            x1, y1 = max(b.x + r, hx + 10), max(b.y + r * 0.8, hy + 10)
            dets.append({"box": [round(x0, 1), round(y0, 1), round(x1 - x0, 1), round(y1 - y0, 1)],
                         "track_id": b.tid, "confidence": round(0.86 + self.rng.random() * 0.1, 3)})
        return Frame(_jpeg(img, 80), now, (self.w, self.h), dets)

    def activity(self) -> float:
        """Mean speed in px/s: the activity index of contract v1, for the demo's vision messages."""
        return round(sum(math.hypot(b.vx, b.vy) for b in self.birds) / max(1, len(self.birds)), 2)


# USB camera modes to ask for, largest area first; at equal size the 16:9 one comes first. Many webcams
# give their small modes as a crop of the sensor (the "too zoomed in" look), so the largest mode the
# camera accepts is the full field of view. Frames are scaled down to `width` afterwards, never cropped.
DEVICE_MODES = [(1920, 1080), (1280, 960), (1280, 720), (1024, 768), (960, 540), (800, 600),
                (640, 480), (640, 360)]


def device_backend(cv2, platform: str) -> int:
    """DirectShow on Windows: it lists the same cameras as ffmpeg -f dshow, in the same order, and
    it honours the resolution asked for. Elsewhere, OpenCV's default (V4L2 on the Pi)."""
    return cv2.CAP_DSHOW if platform == "win32" else cv2.CAP_ANY


def open_widest(cap, cv2, modes=DEVICE_MODES) -> tuple[int, int]:
    """Ask for each mode, largest first, keep the first the camera really gives, and set the zoom to
    its minimum when the camera has a zoom control. Returns the frame size in use."""
    for w, h in modes:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        if (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))) == (w, h):
            break
    if cap.get(cv2.CAP_PROP_ZOOM) >= 0:     # -1: the camera has no zoom control
        cap.set(cv2.CAP_PROP_ZOOM, 0)       # the driver clamps to its minimum (widest)
    return int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))


class OpenCvSource:
    """A recording in a loop (fake live, at its own frame rate), a USB camera or a network stream.
    A network stream that ends is reopened, so restarting the vision does not blind the Camera tab."""

    RETRY_S = 2.0

    def __init__(self, spec: str, width: int = 640):
        import sys

        import cv2  # optional dependency: opencv-python-headless

        self._cv2, self.width = cv2, width
        if spec.startswith("video:"):
            self.kind, target = "video", spec[6:]
        elif spec.startswith("device:"):
            self.kind, target = "device", int(spec[7:])
        elif spec.startswith("url:"):
            self.kind, target = "url", spec[4:]
        else:
            raise ValueError(f"unknown camera source {spec!r}")
        if self.kind == "device":
            self.cap = cv2.VideoCapture(target, device_backend(cv2, sys.platform))
        else:
            self.cap = cv2.VideoCapture(target)
        if not self.cap.isOpened():
            raise OSError(f"cannot open camera source {spec!r}")
        self.native_wh = open_widest(self.cap, cv2) if self.kind == "device" else None
        fps = self.cap.get(cv2.CAP_PROP_FPS) or 0.0
        self.period = 1.0 / fps if 1.0 <= fps <= 120.0 else 0.0
        self._next = 0.0
        self._last: Frame | None = None
        self._target, self._retry_at = target, 0.0

    def read(self, now: float) -> Frame | None:
        cv2 = self._cv2
        if self.kind == "video" and self.period and now < self._next and self._last is not None:
            return self._last                       # play the recording at its own speed
        ok, img = self.cap.read()
        if not ok and self.kind == "video":         # end of the recording: loop
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, img = self.cap.read()
        if not ok and self.kind == "url" and now >= self._retry_at:
            # the stream ended (the vision on the Pi restarted): reopen it, at most every RETRY_S
            self._retry_at = now + self.RETRY_S
            self.cap.release()
            self.cap = cv2.VideoCapture(self._target)
            ok, img = self.cap.read() if self.cap.isOpened() else (False, None)
        if not ok:
            return None
        h, w = img.shape[:2]
        if w > self.width:
            img = cv2.resize(img, (self.width, int(h * self.width / w)))
            h, w = img.shape[:2]
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 75])
        if not ok:
            return None
        self._next = now + self.period
        self._last = Frame(buf.tobytes(), now, (w, h), None)
        return self._last


def iter_jpegs(stream, chunk: int = 65536, max_buffer: int = 8_000_000) -> Iterator[bytes]:
    """The JPEG pictures of an MJPEG byte stream (multipart or bare), in order."""
    buf = b""
    while True:
        data = stream.read(chunk) if not hasattr(stream, "read1") else stream.read1(chunk)
        if not data:
            return
        buf += data
        while True:
            a = buf.find(SOI)
            if a < 0:
                buf = buf[-1:]
                break
            b = buf.find(EOI, a + 2)
            if b < 0:
                buf = buf[a:]
                if len(buf) > max_buffer:      # not a JPEG stream: start again
                    buf = b""
                break
            yield buf[a:b + 2]
            buf = buf[b + 2:]


class MjpegUrlSource:
    """An http MJPEG stream (the Pi camera's /raw.mjpg), read by its own thread at the stream's own
    pace, keeping only the newest picture. OpenCV read it only when the hub asked (4 fps) while the
    camera sends 8 fps: the rest queued up in the socket (2 MB seen) and the app's live view was
    seconds late. Here a picture is never older than one camera frame."""

    kind = "url"
    RETRY_S = 2.0

    def __init__(self, url: str, width: int = 640, opener: Callable = urllib.request.urlopen,
                 start: bool = True):
        self.url, self.width, self._open = url, width, opener
        self.native_wh = None
        self._jpeg: bytes | None = None
        self._seq = self._used = 0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.received = 0
        if start:
            threading.Thread(target=self._run, name="spg-mjpeg-in", daemon=True).start()

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.pump()
            except Exception:
                pass                            # the camera restarted: reopen
            self._stop.wait(self.RETRY_S)

    def pump(self) -> None:
        """Read the stream until it ends (blocking)."""
        with self._open(self.url, timeout=10) as r:
            for jpeg in iter_jpegs(r):
                with self._lock:
                    self._jpeg, self._seq = jpeg, self._seq + 1
                self.received += 1
                if self._stop.is_set():
                    return

    def close(self) -> None:
        self._stop.set()

    def read(self, now: float) -> Frame | None:
        with self._lock:
            jpeg, seq = self._jpeg, self._seq
        if jpeg is None or seq == self._used:
            return None                         # nothing new: the hub keeps its frame (and its age)
        self._used = seq
        img = Image.open(io.BytesIO(jpeg))
        if img.width > self.width:
            img.draft("RGB", (self.width, self.width))   # decode at a reduced scale: cheap on the Pi
            img = img.convert("RGB")
            if img.width > self.width:
                img = img.resize((self.width, round(img.height * self.width / img.width)))
            out = io.BytesIO()
            img.save(out, "JPEG", quality=75)    # no optimize pass: this runs at the live frame rate
            jpeg = out.getvalue()
        return Frame(jpeg, now, img.size, None)


def make_source(spec: str) -> FrameSource:
    if spec == "synthetic":
        return SyntheticPen()
    if spec.startswith(("url:http://", "url:https://")):
        return MjpegUrlSource(spec[4:])
    return OpenCvSource(spec)


# ---------------------------------------------------------------------------------------------- drawing
def _jpeg(img: Image.Image, quality: int) -> bytes:
    out = io.BytesIO()
    img.save(out, "JPEG", quality=quality, optimize=True)
    return out.getvalue()


def scale_detections(dets: list[dict], src_wh, dst_wh) -> list[dict]:
    sx, sy = dst_wh[0] / src_wh[0], dst_wh[1] / src_wh[1]
    return [{**d, "box": [round(d["box"][0] * sx, 1), round(d["box"][1] * sy, 1),
                          round(d["box"][2] * sx, 1), round(d["box"][3] * sy, 1)]} for d in dets]


def draw_overlay(jpeg: bytes, dets: list[dict], *, highlight: int | None = None, label: str | None = None,
                 width: int | None = None, quality: int = 75) -> bytes:
    """Boxes and track ids over a frame. The highlighted track (or a box marked "hot") is red, the others green."""
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    src = img.size
    if width and img.width > width:
        img = img.resize((width, round(img.height * width / img.width)))
    dets = scale_detections(dets, src, img.size)
    d = ImageDraw.Draw(img)
    for det in dets:
        x, y, w, h = det["box"]
        hot = det.get("hot") or (highlight is not None and det.get("track_id") == highlight)
        color = (220, 38, 38) if hot else (34, 197, 94)
        d.rectangle((x, y, x + w, y + h), outline=color, width=4 if hot else 2)
        if det.get("track_id") is not None:
            t = f"#{det['track_id']}"
            d.rectangle((x, max(0, y - 14), x + 8 * len(t) + 4, max(0, y - 14) + 13), fill=color)
            d.text((x + 2, max(0, y - 14)), t, fill=(255, 255, 255))
    if label:
        d.rectangle((0, 0, img.width, 18), fill=(0, 0, 0))
        d.text((6, 3), label, fill=(255, 255, 255))
    return _jpeg(img, quality)


def resize_jpeg(jpeg: bytes, width: int, quality: int) -> tuple[bytes, tuple[int, int]]:
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    if img.width > width:
        img = img.resize((width, round(img.height * width / img.width)))
    return _jpeg(img, quality), img.size


# ---------------------------------------------------------------------------------------------- hub
@dataclass
class VisionState:
    msg: dict | None = None
    received: float | None = None


@dataclass
class CameraHub:
    """The latest frame, its boxes, a 10 s ring buffer, and the publishing of snapshots and alert
    media. `tick(now)` grabs a frame; run it in a thread with `start()`, or by hand in tests."""
    source: FrameSource
    zone: int = 1
    publish: Callable[[str, dict], None] | None = None   # (leaf under zone/{z}/, message)
    clock: Callable[[], float] = time.time
    fps: float = 4.0
    snapshot_period_s: float = 300.0
    stale_s: float = 60.0                     # vision messages older than this are stale (contract v1)
    offline_after_s: float = 5.0
    l3_mode: str = "shadow"
    served_by: str = "edge"                   # "backup": the backup server serves the camera (app badge)
    frame: Frame | None = None
    vision: VisionState = field(default_factory=VisionState)
    clip: deque = field(default_factory=lambda: deque(maxlen=int(CLIP_S * CLIP_FPS)))
    _last_clip: float = -1e18
    _last_snapshot: float = -1e18
    _media_done: set = field(default_factory=set)
    media: dict = field(default_factory=dict)   # event id -> alert media, the last 20, for the LAN
    acked_tracks: set = field(default_factory=set)   # flagged birds the farmer acknowledged: drawn green
    _stop: threading.Event = field(default_factory=threading.Event)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    errors: list = field(default_factory=list)

    # ------------------------------------------------------------------ inputs
    def on_vision(self, _topic: str, msg: dict) -> None:
        if msg.get("zone") != self.zone:
            return
        with self._lock:
            self.vision = VisionState(msg, self.clock())
            # a bird no longer flagged is forgotten: flagged again later (flipped again), it is red again
            hot = {d.get("track_id") for d in msg.get("detections") or [] if d.get("hot")}
            self.acked_tracks &= hot

    def on_event(self, _topic: str, ev: dict) -> None:
        """A health alert from the vision: send its frame and clip once. Acknowledged: its bird is
        drawn green again in the live view (the farmer has seen it)."""
        if ev.get("type") != "health_alert" or ev.get("zone") != self.zone:
            return
        track = (ev.get("observed") or {}).get("track_id")
        if ev.get("state") in ("ACTIVE_ACK", "CLOSED") and track is not None:
            with self._lock:
                self.acked_tracks.add(track)
        if ev["id"] in self._media_done:
            return
        if ev.get("state") not in ("ACTIVE_UNACK", "ACTIVE_ACK"):
            return
        try:
            self.publish_media(ev)
            self._media_done.add(ev["id"])
        except Exception as exc:            # a bad frame must never stop the camera
            self.errors.append(("media", repr(exc)))

    # ------------------------------------------------------------------ frames
    def tick(self, now: float | None = None) -> Frame | None:
        now = self.clock() if now is None else now
        try:
            f = self.source.read(now)
        except Exception as exc:
            self.errors.append(("source", repr(exc)))
            f = None
        if f is None:
            return None
        with self._lock:
            self.frame = f
            if now - self._last_clip >= 1.0 / CLIP_FPS:
                self._last_clip = now
                self.clip.append(f)
        if self.publish and now - self._last_snapshot >= self.snapshot_period_s:
            self._last_snapshot = now
            try:
                self.publish("camera/snapshot", self.snapshot_message(reason="periodic"))
            except Exception as exc:
                self.errors.append(("snapshot", repr(exc)))
        return f

    def start(self) -> threading.Thread:
        def run():
            while not self._stop.is_set():
                self.tick()
                self._stop.wait(1.0 / self.fps)
        th = threading.Thread(target=run, name="spg-camera", daemon=True)
        th.start()
        return th

    def stop(self) -> None:
        self._stop.set()

    def detections(self, f: Frame) -> tuple[list[dict], str | None]:
        """The boxes for this frame: the source's own, or the latest fresh vision message's."""
        if f.detections is not None:
            return f.detections[:MAX_DETECTIONS], "source"
        v = self.vision.msg
        # A multi-camera fused message is a top-down map of the floor (docs/multi-camera.md):
        # its boxes do not belong on this camera's picture.
        on_floor = (v or {}).get("geometry", {}) and v["geometry"].get("frame") == "floor_cm"
        if v and v.get("detections") and v.get("frame_wh") and not on_floor and not self._vision_stale():
            dets = [{**d, "hot": False} if d.get("hot") and d.get("track_id") in self.acked_tracks else d
                    for d in v["detections"][:MAX_DETECTIONS]]
            return scale_detections(dets, v["frame_wh"], f.wh), "vision"
        return [], None

    def _vision_stale(self) -> bool:
        v = self.vision.msg
        if v is None:
            return True
        ts = parse_iso(v["ts"])
        return ts is None or abs(self.clock() - ts) > self.stale_s

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        now = self.clock()
        f, v = self.frame, self.vision.msg
        age = None if f is None else round(now - f.ts, 1)
        vision = None
        if v is not None:
            v_age = now - (parse_iso(v["ts"]) or now)
            vision = {"ts": v["ts"], "age_s": round(v_age, 1), "stale": abs(v_age) > self.stale_s,
                      "bird_count": v.get("bird_count"), "image_quality": v.get("image_quality"),
                      "activity": v.get("activity"), "model": v.get("model")}
        dets, origin = self.detections(f) if f else ([], None)
        return {"zone": self.zone, "source": self.source.kind, "online": age is not None and age <= self.offline_after_s,
                "frame_ts": None if f is None else iso(f.ts), "frame_age_s": age,
                "frame_wh": None if f is None else list(f.wh), "boxes": len(dets), "boxes_from": origin,
                "vision": vision, "l3_mode": self.l3_mode, "fps": self.fps,
                "snapshot_period_s": self.snapshot_period_s, "served_by": self.served_by}

    # ------------------------------------------------------------------ HTTP
    def part_headers(self, f: Frame) -> dict[str, str]:
        dets, origin = self.detections(f)
        return {"X-SPG-Ts": iso(f.ts), "X-SPG-Frame": f"{f.wh[0]},{f.wh[1]}",
                "X-SPG-Detections": json.dumps(dets, separators=(",", ":")), "X-SPG-Boxes-From": origin or "none"}

    def frame_bytes(self, overlay: bool) -> tuple[bytes, dict[str, str]] | None:
        f = self.frame
        if f is None:
            return None
        headers = self.part_headers(f)
        jpeg = draw_overlay(f.jpeg, json.loads(headers["X-SPG-Detections"])) if overlay else f.jpeg
        return jpeg, headers

    def mjpeg(self, overlay: bool = False, max_frames: int | None = None) -> Iterator[bytes]:
        sent, last = 0, None
        while max_frames is None or sent < max_frames:
            f = self.frame
            if f is None or f is last:
                if self._stop.wait(0.05):
                    return
                continue
            last = f
            out = self.frame_bytes(overlay)
            if out is None:
                continue
            jpeg, headers = out
            head = "".join(f"{k}: {v}\r\n" for k, v in headers.items())
            yield (f"--{BOUNDARY}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(jpeg)}\r\n{head}\r\n"
                   .encode() + jpeg + b"\r\n")
            sent += 1

    # ------------------------------------------------------------------ remote (bus -> bridge -> Firestore)
    def snapshot_message(self, reason: str, event_id: str | None = None) -> dict:
        f = self.frame
        if f is None:
            raise RuntimeError("no frame yet")
        small, wh = resize_jpeg(f.jpeg, 480, 60)        # about 25-45 kB: 1 write every 5 min
        dets, origin = self.detections(f)
        v = self.vision.msg or {}
        return {"ts": iso(f.ts), "zone": self.zone, "reason": reason, "event_id": event_id,
                "source": self.source.kind, "frame_wh": list(wh),
                "detections": scale_detections(dets, f.wh, wh), "boxes_from": origin,
                "bird_count": v.get("bird_count", len(dets) if origin == "source" else None),
                "image_quality": v.get("image_quality"), "jpeg_b64": base64.b64encode(small).decode()}

    def publish_media(self, ev: dict) -> dict:
        """The frame with the bird highlighted and up to 10 s of clip, in one message under 900 kB."""
        obs = ev.get("observed") or {}
        track = obs.get("track_id")
        with self._lock:
            last = self.frame
            frames = list(self.clip)
        if last is None:
            raise RuntimeError("no frame yet")
        frames = [f for f in frames if last.ts - CLIP_S < f.ts <= last.ts] or [last]
        dets, _ = self.detections(last)
        box = obs.get("bird_box")
        flock = obs.get("alert_type") == "huddling"      # the whole flock framed, not one bird
        label = "FLOCK HUDDLING" if flock else None
        extra = []
        if box and obs.get("frame_wh") and (flock or not any(d.get("track_id") == track for d in dets)):
            scaled = scale_detections([{"box": box}], obs["frame_wh"], last.wh)[0]["box"]
            extra = [{"box": scaled, "hot": True} if flock else
                     {"box": scaled, "track_id": track, "confidence": obs.get("confidence")}]
        highlight = draw_overlay(last.jpeg, dets + extra, highlight=track, label=label, width=640, quality=70)
        clip = []
        for f in frames:
            fd, _ = self.detections(f)
            clip.append({"ts": iso(f.ts), "jpeg_b64": base64.b64encode(
                draw_overlay(f.jpeg, fd + (extra if flock else []), highlight=track, label=label,
                             width=320, quality=55)).decode()})
        msg = {"ts": iso(last.ts), "zone": self.zone, "event_id": ev["id"], "track_id": track,
               "frame_wh": list(Image.open(io.BytesIO(highlight)).size),
               "frame_b64": base64.b64encode(highlight).decode(), "clip": clip,
               "clip_fps": CLIP_FPS, "clip_s": round(len(clip) / CLIP_FPS, 1)}
        while len(json.dumps(msg)) > MAX_MEDIA_BYTES and msg["clip"]:
            msg["clip"] = msg["clip"][1:]                     # drop the oldest frames first
            msg["clip_s"] = round(len(msg["clip"]) / CLIP_FPS, 1)
        self.media[ev["id"]] = msg
        while len(self.media) > 20:
            self.media.pop(next(iter(self.media)))
        if self.publish:
            self.publish("camera/media", msg)
            self.publish("camera/snapshot", {**self.snapshot_message(reason="alert", event_id=ev["id"])})
        return msg
