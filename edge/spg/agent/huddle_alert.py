"""Huddle alert for the jury demo (agent.l3.demo.huddle_alert): one push, with the camera's photo and
clip, each time the flock starts huddling.

It reads the same huddling index and thresholds as the behaviour layer (l3.py): the index at or above
`huddling_on` for `huddling_sustain_s` opens the alert, below it for `sustain_s` closes it, so the next
huddle is a new alert and a new push. It goes out as a vision health alert (type `health_alert`,
`alert_type` "huddling", key "flock"), the path the app already shows with a photo and a clip; the
camera service frames the whole flock in the picture. A report the edge cannot use (stale, bad image,
wrong bird count: a hand in the box) changes nothing.
"""
from __future__ import annotations

from .monitor import Debounce

KEY = "flock"


def flock_box(msg: dict) -> list[float] | None:
    """The box around every detection of a vision message, in its frame's pixels."""
    boxes = [d["box"] for d in msg.get("detections") or []]
    if not boxes:
        return None
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    return [round(x0, 1), round(y0, 1), round(x1 - x0, 1), round(y1 - y0, 1)]


class HuddleAlert:
    def __init__(self, l3_cfg: dict):
        demo = l3_cfg.get("demo") or {}
        self.enabled = bool(demo.get("enabled")) and bool(demo.get("huddle_alert"))
        self.on = float(l3_cfg["huddling_on"])
        self.huddled = Debounce(float(l3_cfg["huddling_sustain_s"]), float(l3_cfg["sustain_s"]))
        self.index: float | None = None

    @property
    def active(self) -> bool:
        return self.huddled.active

    def update(self, snapshot: dict, now: float) -> str | None:
        """'activated', 'cleared' or None."""
        if not self.enabled or snapshot.get("status") != "ok" or snapshot.get("huddling_index") is None:
            return None
        self.index = float(snapshot["huddling_index"])
        return self.huddled.update(self.index >= self.on, now)

    def observed(self, msg: dict, dec: dict, tel: dict) -> dict:
        return {"alert_type": "huddling", "track_id": None, "confidence": round(self.index or 0.0, 3),
                "huddling_index": self.index, "bird_count": msg.get("bird_count"),
                "bird_box": flock_box(msg), "frame_wh": msg.get("frame_wh"), "camera": None,
                "fan_pct": dec.get("fan_pct") if dec.get("fan_pct") is not None else tel.get("fan_pct"),
                "t_air_c": tel.get("t_air_c"), "rh_pct": tel.get("rh_pct")}

    def text(self, msg: dict, dec: dict) -> str:
        n = msg.get("bird_count")
        head = (f"The camera sees the flock huddling ({n} birds, huddling index {self.index:.2f}) "
                f"for {self.huddled.on_delay:.0f} s.")
        l3 = dec.get("l3") or {}
        if l3.get("applied") and "L3_HUDDLING_SEEN" in (l3.get("reasons") or []) and dec.get("fan_pct") is not None:
            return f"{head} Ventilation lowered to {dec['fan_pct']:.0f} % (minimum). Check the clip."
        if dec.get("error_c") is None:
            return f"{head} Ventilation unchanged: no temperature reading. Check the clip."
        return f"{head} Check the clip."
