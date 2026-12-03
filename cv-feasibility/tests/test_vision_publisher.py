import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from pi_live_watch import vision_message_for_detections
from vision_publisher import main, vision_message


class VisionPublisherTests(unittest.TestCase):
    def test_tracking_and_reporting_cadences(self):
        for tracking, expected_calls in [(True, 5), (False, 2)]:
            with self.subTest(tracking=tracking):
                cv, mqtt, yolo = MagicMock(), MagicMock(), MagicMock()
                frame = SimpleNamespace(shape=(480, 640, 3))
                cv.VideoCapture.return_value.read.side_effect = [(True, frame)] * 5 + [(False, None)]
                model = yolo.YOLO.return_value
                model.track.return_value = [SimpleNamespace(boxes=None)]
                modules = {"cv2": cv, "numpy": MagicMock(), "ultralytics": yolo,
                           "paho.mqtt": SimpleNamespace(client=mqtt)}
                argv = ["publisher", "model.pt", "0", "--interval", "1", "--track-fps", "4"]
                if tracking:
                    argv.append("--track")
                with patch.dict(sys.modules, modules), patch.object(sys, "argv", argv), \
                     patch("vision_publisher.time.monotonic", side_effect=[0, 0, .25, .5, .75, 1]), \
                     patch("vision_publisher.image_quality", return_value={"ok": True}), patch("builtins.print"):
                    main()
                self.assertEqual(model.track.call_count, expected_calls)
                self.assertEqual(mqtt.Client.return_value.publish.call_count, 2)

    def test_message_uses_contract_v1_shape_and_xywh_boxes(self):
        message = vision_message(
            zone=1,
            model="test-model",
            frame_width=640,
            frame_height=480,
            detections=[
                {"box": [10.0, 20.0, 30.0, 40.0], "track_id": 7, "confidence": 0.8}
            ],
            quality={"ok": True, "reason": None},
            activity=0.31,
            timestamp="2026-11-20T12:00:00Z",
        )

        self.assertEqual(message["contract"], "v1")
        self.assertEqual(message["frame_wh"], [640, 480])
        self.assertEqual(message["bird_count"], 1)
        self.assertEqual(message["detections"][0]["box"][2:], [30.0, 40.0])
        self.assertIsNone(message["panting_fraction"])
        self.assertEqual(message["health_alerts"], [])

    def test_message_rejects_no_quality_data(self):
        with self.assertRaises(Exception):
            vision_message(
                zone=1,
                model="test-model",
                frame_width=640,
                frame_height=480,
                detections=[],
                quality=None,
                activity=None,
            )

    def test_pi_camera_detections_are_published_as_contract_v1_xywh(self):
        message = vision_message_for_detections(
            [{"box": [10.0, 20.0, 30.0, 40.0], "track_id": 7, "conf": 0.8}],
            width=1280,
            height=960,
            model_name="printed-chickens",
            zone=1,
            quality={"ok": True, "reason": None},
        )

        self.assertEqual(message["contract"], "v1")
        self.assertEqual(message["frame_wh"], [1280, 960])
        self.assertEqual(message["bird_count"], 1)
        self.assertEqual(message["tracked"], 1)
        self.assertEqual(message["detections"][0], {
            "box": [10.0, 20.0, 30.0, 40.0],
            "track_id": 7,
            "confidence": 0.8,
        })


if __name__ == "__main__":
    unittest.main()
