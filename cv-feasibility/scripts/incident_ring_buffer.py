"""In-Memory 5-Second Video Incident Ring Buffer.

Buffers recent camera frames in RAM and dumps lightweight 5-second MP4 evidence
clips with red highlight bounding boxes whenever a bird anomaly is triggered.
Matches shared/schemas/vision.schema.json health_alerts requirements.
"""

from __future__ import annotations

import math
import time
from collections import deque
from pathlib import Path
from typing import Any


class IncidentRingBuffer:
    """Maintains a rolling RAM buffer of video frames and exports incident clips.

    jpeg_quality=None keeps raw frames (fastest export, ~6 MB per 1080p frame);
    jpeg_quality=80 keeps each frame JPEG-encoded in RAM (~20-40x smaller, costs one encode
    per pushed frame). Measured in experiments/e6_evidence_clip_benchmark.py.
    """

    def __init__(self, buffer_seconds: float = 5.0, max_fps: float = 10.0, jpeg_quality: int | None = None):
        self.buffer_seconds = float(buffer_seconds)
        self.max_frames = max(10, int(math.ceil(self.buffer_seconds * max_fps)))
        self.jpeg_quality = jpeg_quality
        # deque stores: (timestamp, frame or JPEG bytes)
        self.frames: deque[tuple[float, Any]] = deque(maxlen=self.max_frames)

    def push(self, frame: Any, timestamp: float | None = None) -> None:
        """Add a frame to the circular buffer."""
        now = time.monotonic() if timestamp is None else float(timestamp)
        if self.jpeg_quality is not None:
            import cv2
            ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, int(self.jpeg_quality)])
            item = buf.tobytes() if ok else frame
        else:
            item = frame
        self.frames.append((now, item))
        # prune frames older than buffer_seconds
        cutoff = now - self.buffer_seconds
        while self.frames and self.frames[0][0] < cutoff:
            self.frames.popleft()

    def memory_bytes(self) -> int:
        """RAM held by the buffered frames (payload only)."""
        return sum(len(f) if isinstance(f, (bytes, bytearray)) else int(getattr(f, "nbytes", 0))
                   for _, f in self.frames)

    @staticmethod
    def _decode(item: Any) -> Any:
        if isinstance(item, (bytes, bytearray)):
            import cv2
            import numpy as np
            return cv2.imdecode(np.frombuffer(item, np.uint8), cv2.IMREAD_COLOR)
        return item

    def export_incident(
        self,
        *,
        track_id: int | None,
        bird_box: list[float] | tuple[float, float, float, float],
        alert_type: str,
        score: float = 0.8,
        out_dir: str | Path = "clips",
        prefix: str = "incident",
        target_fps: float = 5.0,
    ) -> dict[str, str | None]:
        """Export the past 5 seconds into an MP4 clip and a JPEG snapshot.

        Returns:
            Dict containing 'clip_path', 'snapshot_path', 'clip_url', 'snapshot_url'.
        """
        try:
            import cv2
        except ImportError:
            return {"clip_path": None, "snapshot_path": None, "clip_url": None, "snapshot_url": None}

        out_path = Path(out_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        now_ts = int(time.time())
        tid_str = f"track_{track_id}" if track_id is not None else "unknown"
        base_name = f"{prefix}_{tid_str}_{alert_type}_{now_ts}"

        clip_filename = f"{base_name}.mp4"
        snap_filename = f"{base_name}.jpg"

        clip_full_path = out_path / clip_filename
        snap_full_path = out_path / snap_filename

        if not self.frames:
            return {"clip_path": None, "snapshot_path": None, "clip_url": None, "snapshot_url": None}

        # Snapshot from the latest frame
        latest_frame = self._decode(self.frames[-1][1])
        snap_img = latest_frame.copy()
        self._draw_overlay(snap_img, bird_box, track_id, alert_type, score)
        cv2.imwrite(str(snap_full_path), snap_img, [cv2.IMWRITE_JPEG_QUALITY, 88])

        # Video clip from all buffered frames
        h, w = latest_frame.shape[:2]
        writer = None
        for tag in ["mp4v", "avc1", "XVID", "MJPG"]:
            fourcc = cv2.VideoWriter_fourcc(*tag)
            candidate = cv2.VideoWriter(str(clip_full_path), fourcc, target_fps, (w, h))
            if candidate.isOpened():
                writer = candidate
                break

        if writer is not None and writer.isOpened():
            for _, f in self.frames:
                frame_draw = self._decode(f).copy()
                self._draw_overlay(frame_draw, bird_box, track_id, alert_type, score)
                writer.write(frame_draw)
            writer.release()
            clip_res = str(clip_full_path)
            clip_url = f"clips/{clip_filename}"
        else:
            clip_res = None
            clip_url = None

        return {
            "clip_path": clip_res,
            "snapshot_path": str(snap_full_path),
            "clip_url": clip_url,
            "snapshot_url": f"clips/{snap_filename}",
        }

    @staticmethod
    def _draw_overlay(
        img: Any,
        box: list[float] | tuple[float, float, float, float],
        track_id: int | None,
        alert_type: str,
        score: float,
    ) -> None:
        import cv2

        x, y, bw, bh = [int(v) for v in box]
        # Draw prominent red alert box
        cv2.rectangle(img, (x, y), (x + bw, y + bh), (0, 0, 255), 3)

        # Label text above box
        label = f"BIRD #{track_id or '?'} [{alert_type.upper()}] A_i={score:.2f}"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.55
        thickness = 2
        (tw, th), baseline = cv2.getTextSize(label, font, font_scale, thickness)

        top_y = max(th + 6, y - 6)
        cv2.rectangle(img, (x, top_y - th - 4), (x + tw + 6, top_y + baseline - 2), (0, 0, 255), -1)
        cv2.putText(img, label, (x + 3, top_y - 2), font, font_scale, (255, 255, 255), thickness)
