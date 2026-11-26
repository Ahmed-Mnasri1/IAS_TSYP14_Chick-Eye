import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

# Add scripts directory
SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(ROOT_DIR))

from behavioral_digital_twin import BehavioralDigitalTwin
from incident_ring_buffer import IncidentRingBuffer
from edge.spg.schemas import validate
from vision_publisher import vision_message


class BehavioralDigitalTwinTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_missing_intermediate_id_breaks_stillness_and_expired_id_starts_fresh(self):
        twin = BehavioralDigitalTwin(track_expiry_s=60)
        det = [{"box": [20, 20, 40, 40], "track_id": 3}]
        twin.update(det, [100, 100], now=0)
        twin.observe_visible_ids(set(), 5)
        twin.update(det, [100, 100], now=20)
        self.assertEqual(twin.birds[3].still_duration_s, 0)
        twin.update(det, [100, 100], now=22)
        self.assertEqual(twin.birds[3].still_duration_s, 2)
        twin.update(det, [100, 100], now=100)
        self.assertEqual(twin.birds[3].first_seen, 100)

    def test_rest_suppression_prevents_false_alerts(self):
        """ALA'S CORE RULE: Rest must not become an alert!

        When zone_activity indicates the flock is at rest (e.g. collective sleeping),
        prolonged immobility should NOT trigger a health alert.
        """
        twin = BehavioralDigitalTwin(
            immobile_threshold_s=20.0,
            activity_rest_threshold=0.18,
            alert_score_threshold=0.65,
            sustain_detections=1,
            alert_cooldown_s=3600.0,
        )

        # Bird #10 sits still at (100, 100) for 40 seconds, but flock is sleeping (zone_activity = 0.05)
        det = [{"box": [100.0, 100.0, 50.0, 50.0], "track_id": 10, "confidence": 0.9}]

        twin.update(det, frame_wh=[1000, 1000], zone_activity=0.05, now=0.0)
        # 40 seconds later, still unmoved:
        alerts = twin.update(det, frame_wh=[1000, 1000], zone_activity=0.05, now=40.0)

        # Alert should be suppressed because zone is resting
        self.assertEqual(alerts, [])

    def test_inactive_alert_triggered_when_zone_is_active(self):
        """When zone is active (optical flow > threshold), a bird remaining still

        for longer than immobile_threshold_s triggers an 'inactive' alert.
        """
        twin = BehavioralDigitalTwin(
            immobile_threshold_s=20.0,
            activity_rest_threshold=0.18,
            alert_score_threshold=0.40,
            sustain_detections=1,
            alert_cooldown_s=3600.0,
        )

        det = [{"box": [100.0, 100.0, 50.0, 50.0], "track_id": 10, "confidence": 0.9}]

        # Frame 1: Bird starts at t=0
        twin.update(det, frame_wh=[1000, 1000], zone_activity=0.50, now=0.0)

        # Frame 2: 30 seconds later, bird has not moved at all while flock is active
        alerts = twin.update(det, frame_wh=[1000, 1000], zone_activity=0.50, now=30.0)

        self.assertEqual(len(alerts), 1)
        alert = alerts[0]
        self.assertEqual(alert["track_id"], 10)
        self.assertEqual(alert["type"], "inactive")
        self.assertGreaterEqual(alert["confidence"], 0.40)
        self.assertEqual(alert["bird_box"], [100.0, 100.0, 50.0, 50.0])

    def test_social_isolation_triggers_isolated_alert(self):
        """Bird stranded far away from the flock cluster triggers 'isolated'."""
        twin = BehavioralDigitalTwin(
            immobile_threshold_s=100.0,
            alert_score_threshold=0.30,
            sustain_detections=2,
            weights={"M": 0.10, "F": 0.10, "L": 0.10, "S": 0.70},
        )

        # Birds 1, 2, 3 cluster tightly at x ~ 200, y ~ 200 (nn distance ~ 20)
        # Bird 99 is far away in corner at x=950, y=950
        detections = [
            {"box": [200.0, 200.0, 40.0, 40.0], "track_id": 1, "confidence": 0.9},
            {"box": [220.0, 210.0, 40.0, 40.0], "track_id": 2, "confidence": 0.9},
            {"box": [190.0, 230.0, 40.0, 40.0], "track_id": 3, "confidence": 0.9},
            {"box": [950.0, 950.0, 40.0, 40.0], "track_id": 99, "confidence": 0.9},
        ]

        twin.update(detections, frame_wh=[1000, 1000], zone_activity=0.4, now=0.0)
        alerts = twin.update(detections, frame_wh=[1000, 1000], zone_activity=0.4, now=5.0)

        isolated_alerts = [a for a in alerts if a["track_id"] == 99]
        self.assertTrue(len(isolated_alerts) >= 1)
        self.assertEqual(isolated_alerts[0]["type"], "isolated")

    def test_alert_cooldown_prevents_spam(self):
        """Same bird track should not trigger repeated alerts within alert_cooldown_s."""
        twin = BehavioralDigitalTwin(
            immobile_threshold_s=10.0,
            alert_score_threshold=0.40,
            sustain_detections=1,
            alert_cooldown_s=600.0,  # 10 minute cooldown
        )

        det = [{"box": [100.0, 100.0, 50.0, 50.0], "track_id": 5, "confidence": 0.9}]
        twin.update(det, frame_wh=[1000, 1000], zone_activity=0.5, now=0.0)

        # Triggers first alert
        alerts1 = twin.update(det, frame_wh=[1000, 1000], zone_activity=0.5, now=20.0)
        self.assertEqual(len(alerts1), 1)

        # 1 minute later, still inactive, but cooldown active -> no duplicate alert
        alerts2 = twin.update(det, frame_wh=[1000, 1000], zone_activity=0.5, now=80.0)
        self.assertEqual(len(alerts2), 0)

        # Keep observing the track during cooldown, then check the next report.
        for now in range(90, 700, 10):
            twin.observe_visible_ids({5}, now)
        alerts3 = twin.update(det, frame_wh=[1000, 1000], zone_activity=0.5, now=700.0)
        self.assertEqual(len(alerts3), 1)

    def test_ring_buffer_exports_incident_clip_and_snapshot(self):
        """Ring buffer collects frames and exports MP4 clip and snapshot."""
        try:
            import cv2
            import numpy as np
        except ImportError:
            self.skipTest("cv2 and numpy required for ring buffer test")

        buf = IncidentRingBuffer(buffer_seconds=2.0)
        # Push 6 synthetic black frames
        for i in range(6):
            frame = np.zeros((240, 320, 3), dtype=np.uint8)
            buf.push(frame, timestamp=float(i))

        res = buf.export_incident(
            track_id=42,
            bird_box=[50, 50, 40, 40],
            alert_type="inactive",
            score=0.88,
            out_dir=self.tmp_dir,
            target_fps=5.0,
        )

        self.assertIsNotNone(res["clip_path"])
        self.assertIsNotNone(res["snapshot_path"])
        self.assertTrue(os.path.exists(res["snapshot_path"]))
        self.assertGreater(os.path.getsize(res["snapshot_path"]), 0)
        if res["clip_path"] and os.path.exists(res["clip_path"]):
            self.assertGreater(os.path.getsize(res["clip_path"]), 0)

    def test_vision_message_with_health_alerts_validates_against_schema(self):
        """Ensures the generated vision message with health_alerts passes schema validation."""
        health_alert = {
            "track_id": 12,
            "bird_box": [120.0, 140.0, 45.0, 50.0],
            "type": "inactive",
            "confidence": 0.88,
            "clip_url": "clips/incident_track_12_inactive_123456.mp4",
            "snapshot_url": "clips/incident_track_12_inactive_123456.jpg",
        }

        msg = vision_message(
            zone=1,
            model="yolo11n_multisource_480",
            frame_width=640,
            frame_height=480,
            detections=[
                {"box": [120.0, 140.0, 45.0, 50.0], "track_id": 12, "confidence": 0.92}
            ],
            quality={"ok": True, "reason": None},
            activity=0.42,
            timestamp="2026-11-21T21:00:00Z",
            health_alerts=[health_alert],
        )

        # Validate with official project validator
        validate("vision", msg)
        self.assertEqual(len(msg["health_alerts"]), 1)
        self.assertEqual(msg["health_alerts"][0]["type"], "inactive")


if __name__ == "__main__":
    unittest.main()
