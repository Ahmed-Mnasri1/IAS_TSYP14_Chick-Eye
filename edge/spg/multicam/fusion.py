"""Multi-camera fusion for one zone: per-camera vision messages in, one zone-level picture out.

Inputs: contract v1 messages, one per camera, each carrying `camera` (its id in config/cameras.yaml),
on farm/{farm}/zone/{z}/vision/cam/{camera}.

Outputs, every fusion step:
* a contract v1 message on farm/{farm}/zone/{z}/vision, as if one camera saw the whole floor from
  above: duplicates removed, one global track id per bird, hidden birds at their last position, in a
  floor frame of 1 px = 1 cm. The edge's VisionIngest and L3 use it unchanged (its `geometry` block
  tells VisionIngest the frame is the floor). Its `fusion` block carries the crowd analysis.
* a map message on farm/{farm}/zone/{z}/vision/map: birds, groups, coverage, for the app and the log.
"""
from __future__ import annotations

import logging
import math
from pathlib import Path

from ..config import DEFAULT_CONFIG_DIR, load_yaml
from ..schemas import errors
from ..timeutil import iso, parse_iso
from .association import GlobalTracker, Obs
from .crowding import CrowdAnalyser, Point2
from .layout import ZoneLayout, build_zone

log = logging.getLogger(__name__)
MODEL = "multicam-fusion-v1"


def load_layouts(config_dir: str | Path | None = None, farm: dict | None = None) -> tuple[dict, dict[int, ZoneLayout]]:
    """config/cameras.yaml -> (its multicam block, {zone: layout}). Flock sizes default to farm.yaml."""
    d = Path(config_dir or DEFAULT_CONFIG_DIR)
    mc = load_yaml(d / "cameras.yaml")["multicam"]
    flock = {z["id"]: z.get("bird_count") for z in (farm or {}).get("zones", [])}
    layouts = {int(z): build_zone(int(z), spec, flock.get(int(z))) for z, spec in (mc.get("zones") or {}).items()}
    return mc, layouts


def _weighted(pairs) -> float | None:
    pairs = [(v, w) for v, w in pairs if v is not None and w > 0]
    if not pairs:
        return None
    return round(sum(v * w for v, w in pairs) / sum(w for _, w in pairs), 4)


class FusionEngine:
    def __init__(self, layout: ZoneLayout, mc: dict):
        self.layout = layout
        f = mc.get("fusion") or {}
        self.camera_stale_s = float(f.get("camera_stale_s", 30))
        self.min_cameras = int(f.get("min_cameras_online", 1))
        self.floor_margin = float(f.get("floor_margin_m", 0.1))
        idx = mc.get("fused_indices") or {}
        self.wall_margin_m = float(idx.get("wall_margin_m", 0.05 * layout.width_m))
        self.comfort_nn_m = float(idx.get("comfort_nn_m", 0.2 * math.hypot(layout.width_m, layout.length_m)))
        self.tracker = GlobalTracker(layout, {**f, "count_tolerance": f.get("count_tolerance", 1)})
        self.crowd = CrowdAnalyser(layout, mc.get("crowding") or {})
        self.latest: dict[str, dict] = {}
        self.rejected = 0
        self.last_fusion_ts: float | None = None
        self.last: dict | None = None

    # ------------------------------------------------------------------ input
    def on_camera(self, msg: dict) -> bool:
        problems = errors("vision", msg)
        cam = msg.get("camera")
        if not problems and cam not in self.layout.cameras:
            problems = [f"camera {cam!r} is not in config/cameras.yaml for zone {self.layout.zone}"]
        if not problems and msg["zone"] != self.layout.zone:
            problems = [f"zone {msg['zone']} sent to the fusion of zone {self.layout.zone}"]
        if problems:
            self.rejected += 1
            log.warning("camera message rejected: %s", problems[0])
            return False
        prev = self.latest.get(cam)
        if prev is None or parse_iso(msg["ts"]) >= parse_iso(prev["ts"]):
            self.latest[cam] = msg
        return True

    def camera_states(self, now: float) -> dict[str, dict]:
        out = {}
        for cid in self.layout.cameras:
            m = self.latest.get(cid)
            if m is None:
                out[cid] = {"online": False, "reason": "no_data", "age_s": None, "birds": None}
                continue
            age = now - parse_iso(m["ts"])
            reason = None
            if abs(age) > self.camera_stale_s:
                reason = "stale"
            elif not m["image_quality"]["ok"]:
                reason = m["image_quality"].get("reason") or "bad_quality"
            elif m.get("detections") is None:
                reason = "no_detections_field"     # a count alone cannot be put on the map
            out[cid] = {"online": reason is None, "reason": reason, "age_s": round(age, 1), "birds": m["bird_count"]}
        return out

    def ready(self) -> bool:
        """True when every camera of the zone has sent a frame newer than the last fusion. A camera
        that is silent or late does not block the others: the service's timer fuses without it."""
        for cid in self.layout.cameras:
            m = self.latest.get(cid)
            if m is None:
                return False
            if self.last_fusion_ts is not None and parse_iso(m["ts"]) <= self.last_fusion_ts:
                return False
        return True

    # ------------------------------------------------------------------ one step
    def _observations(self, online: set[str]) -> tuple[list[Obs], dict[str, list]]:
        obs, per_cam = [], {}
        for cid in sorted(online):
            m, cam = self.latest[cid], self.layout.cameras[cid]
            sx = cam.frame_wh[0] / m["frame_wh"][0] if m.get("frame_wh") else 1.0
            sy = cam.frame_wh[1] / m["frame_wh"][1] if m.get("frame_wh") else 1.0
            t = parse_iso(m["ts"])
            pts = []
            for d in m.get("detections") or []:
                x, y, w, h = d["box"]
                p = cam.floor_point((x * sx, y * sy, w * sx, h * sy))
                if p is None or not self.layout.on_floor(p, self.floor_margin):
                    continue
                p = self.layout.clamp(p)
                pts.append(p)
                obs.append(Obs(cid, d.get("track_id"), p, t, d.get("confidence"), d["box"], cam.pos_sigma_m))
            per_cam[cid] = pts
        return obs, per_cam

    def fuse(self, now: float) -> dict:
        states = self.camera_states(now)
        online = {c for c, s in states.items() if s["online"]}
        coverage = self.layout.coverage(online)
        observations, per_cam = self._observations(online)
        seen = self.tracker.update(observations, now, online)
        hidden = self.tracker.hidden()
        points = [Point2(t.gid, t.xy, frozenset(t.cams)) for t in seen] + \
                 [Point2(t.gid, t.xy, frozenset(), hidden=True) for t in hidden]
        crowd = self.crowd.analyse(points, coverage, per_cam)
        self.last_fusion_ts = now
        hidden_estimate = sum(c["blind_estimate"] for c in crowd["clusters"])
        fusion = {
            "cameras": states,
            "cameras_online": sorted(online),
            "coverage_frac": coverage["covered_frac"], "blind_area_frac": coverage["blind_frac"],
            "overlap_frac": coverage["overlap_frac"],
            "birds_seen": len(seen), "detections_in": len(observations),
            "duplicates_removed": len(observations) - len(seen),
            "hidden_tracks": len(hidden), "hidden_estimate": hidden_estimate,
            **crowd,
        }
        self.last = {"vision": self._vision_msg(now, seen, hidden, states, online, coverage, fusion),
                     "map": self._map_msg(now, seen, hidden, states, coverage, crowd)}
        return self.last

    # ------------------------------------------------------------------ outputs
    def _vision_msg(self, now, seen, hidden, states, online, coverage, fusion) -> dict:
        lay = self.layout
        W, L = lay.width_m * 100, lay.length_m * 100
        msgs = [self.latest[c] for c in sorted(online)]
        weights = [len(m.get("detections") or []) for m in msgs]

        def det(tr, hidden_flag):
            x, y = tr.xy[0] * 100, tr.xy[1] * 100
            confs = [o.conf for o in tr.obs if o.conf is not None]
            return {"box": [round(x - 5, 1), round(y - 5, 1), 10, 10], "track_id": tr.gid,
                    "confidence": round(max(confs), 3) if confs else None,
                    "cameras": sorted(tr.cams), "hidden": hidden_flag}

        ok = len(online) >= self.min_cameras and coverage["covered_frac"] >= self.crowd.min_coverage
        reason = None
        if not ok:
            reason = "no_camera_online" if not online else "coverage_low"
        equipment = [[min(p[0] for p in r.polygon) / lay.width_m, min(p[1] for p in r.polygon) / lay.length_m,
                      max(p[0] for p in r.polygon) / lay.width_m, max(p[1] for p in r.polygon) / lay.length_m]
                     for r in lay.equipment()]
        return {
            "contract": "v1", "ts": iso(now), "zone": lay.zone,
            "model": MODEL + "(" + ",".join(sorted({m.get("model", "?") for m in msgs})) + ")",
            "bird_count": len(seen) + len(hidden), "tracked": len(seen),
            "immobile": None, "image_quality": {"ok": ok, "reason": reason},
            "activity": _weighted((m.get("activity"), w) for m, w in zip(msgs, weights)),
            "frame_wh": [W, L],
            "detections": [det(t, False) for t in seen] + [det(t, True) for t in hidden],
            "panting_fraction": _weighted((m.get("panting_fraction"), w) for m, w in zip(msgs, weights)),
            "health_alerts": self._health_alerts(msgs),
            "geometry": {"frame": "floor_cm", "pen_roi_frac": [0.0, 0.0, 1.0, 1.0],
                         "equipment_rois_frac": [[round(v, 4) for v in e] for e in equipment],
                         "wall_margin_frac": round(self.wall_margin_m / lay.width_m, 4),
                         "comfort_nn_frac": round(self.comfort_nn_m / math.hypot(lay.width_m, lay.length_m), 4)},
            "fusion": fusion,
        }

    def _health_alerts(self, msgs: list[dict]) -> list[dict]:
        """The same bird flagged by two cameras is one alert, under its global id."""
        out, done = [], set()
        for m in msgs:
            for ha in m.get("health_alerts") or []:
                gid = self.tracker._by_link.get((m["camera"], ha.get("track_id")))
                key = (gid if gid is not None else (m["camera"], ha.get("track_id")), ha["type"])
                if key in done:
                    continue
                done.add(key)
                out.append({**ha, "track_id": gid if gid is not None else ha.get("track_id"),
                            "camera": m["camera"], "camera_track_id": ha.get("track_id"),
                            "frame_wh": m.get("frame_wh")})
        return out

    def _map_msg(self, now, seen, hidden, states, coverage, crowd) -> dict:
        lay, g = self.layout, self.layout.grid
        rows = []
        for j in range(g.ny):
            rows.append("".join("." if (i, j) in coverage["blind"] else str(min(9, coverage["seen_by"][(i, j)]))
                                for i in range(g.nx)))
        return {
            "ts": iso(now), "zone": lay.zone, "floor_m": [lay.width_m, lay.length_m], "cell_m": g.cell_m,
            "coverage_grid": rows,          # '.' no camera, '1' one camera, '2' an overlap, ...
            "cameras": {cid: {**states[cid], "coverage_m": [[round(x, 3), round(y, 3)] for x, y in cam.coverage]}
                        for cid, cam in lay.cameras.items()},
            "birds": [{"id": t.gid, "xy_m": [round(t.xy[0], 3), round(t.xy[1], 3)], "cameras": sorted(t.cams),
                       "links": dict(sorted(t.links.items())), "state": "seen"} for t in seen] +
                     [{"id": t.gid, "xy_m": [round(t.xy[0], 3), round(t.xy[1], 3)], "cameras": [],
                       "links": dict(sorted(t.links.items())), "state": "hidden",
                       "unseen_s": round(now - t.t, 1)} for t in hidden],
            "pattern": crowd["pattern"], "likely_cause": crowd["likely_cause"],
            "gathering_share": crowd["gathering_share"], "clusters": crowd["clusters"],
            "single_camera_views": crowd["single_camera_views"],
        }
