import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from pi_live_latest_replay import advance_deadline, capture_frames


class FakeCapture:
    def __init__(self):
        self.frame_index = 0

    def read(self):
        frame = self.frame_index
        self.frame_index += 1
        return True, frame


class LatestFrameReplayTests(unittest.TestCase):
    def test_deadline_skips_overdue_samples(self):
        next_due, missed = advance_deadline(5.0, 12.0, 5.0)

        self.assertEqual(next_due, 15.0)
        self.assertEqual(missed, 2)

    def test_capture_paces_video_and_keeps_latest_frame(self):
        latest = {
            "frame": None,
            "frame_index": -1,
            "video_time_s": 0.0,
            "captured_at": 0.0,
            "frames_read": 0,
            "done": False,
            "capture_error": None,
        }
        lock = threading.Lock()
        stop_event = threading.Event()
        start = time.monotonic()
        thread = threading.Thread(
            target=capture_frames,
            args=(FakeCapture(), 10.0, 0.1, start, latest, lock, stop_event),
        )

        thread.start()
        thread.join(timeout=2.0)

        self.assertFalse(thread.is_alive())
        self.assertTrue(latest["done"])
        self.assertEqual(latest["frame_index"], 1)
        self.assertEqual(latest["frames_read"], 2)
        self.assertIsNone(latest["capture_error"])

    def test_live_stream_mode_time_monotonic(self):
        latest = {
            "frame": None,
            "frame_index": -1,
            "video_time_s": 0.0,
            "captured_at": 0.0,
            "frames_read": 0,
            "done": False,
            "capture_error": None,
        }
        lock = threading.Lock()
        stop_event = threading.Event()
        start = time.monotonic()
        thread = threading.Thread(
            target=capture_frames,
            args=(
                FakeCapture(),
                10.0,
                0.05,
                start,
                latest,
                lock,
                stop_event,
                False,
                True,
            ),
        )
        thread.start()
        thread.join(timeout=2.0)

        self.assertFalse(thread.is_alive())
        self.assertTrue(latest["done"])
        self.assertGreater(latest["frames_read"], 0)


if __name__ == "__main__":
    unittest.main()
