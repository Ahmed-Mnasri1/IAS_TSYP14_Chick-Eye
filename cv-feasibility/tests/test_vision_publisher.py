import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from vision_publisher import vision_message


class VisionPublisherTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
