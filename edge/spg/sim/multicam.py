"""SIMULATION ONLY: birds on a floor map, filmed by several calibrated cameras with blind spots.

Each simulated camera behaves like a real one running its own tracker: it reports only the birds in
its view, in its own pixels, with its own local track ids (a bird that leaves the view and comes
back gets a new local id, like ByteTrack). The fusion never sees the true ids.

    edge/.venv/Scripts/python -m spg.sim.multicam scenarios/multicam/house_seam_huddle.yaml
prints what each camera concludes on its own, then what the fusion concludes, with the floor map.
"""
from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

from ..config import load_yaml
from ..multicam.fusion import FusionEngine
from ..multicam.geometry import Point, dist
from ..multicam.layout import ZoneLayout, build_zone
from ..timeutil import iso


class SimCameras:
    def __init__(self, layout: ZoneLayout, bird_size_m: float = 0.2, miss_prob: float = 0.0,
                 px_noise: float = 0.0, seed: int = 1):
        self.layout, self.size = layout, bird_size_m
        self.miss, self.noise = miss_prob, px_noise
        self.rng = random.Random(seed)
        self.to_px = {cid: cam.to_floor.inverse() for cid, cam in layout.cameras.items()}
        self._local: dict[str, dict[int, int]] = {cid: {} for cid in layout.cameras}
        self._next = {cid: 1 + 1000 * (k + 1) for k, cid in enumerate(sorted(layout.cameras))}

    def frame(self, birds: dict[int, Point], ts: float, offline: set[str] = frozenset(),
              bad_quality: set[str] = frozenset()) -> list[dict]:
        """One contract v1 message per camera that is not offline."""
        out = []
        for cid, cam in sorted(self.layout.cameras.items()):
            if cid in offline:
                continue
            h = self.to_px[cid]
            dets, in_view = [], set()
            for true_id, p in sorted(birds.items()):
                if not cam.sees(p):
                    continue
                in_view.add(true_id)
                if self.rng.random() < self.miss:
                    continue
                local = self._local[cid].get(true_id)
                if local is None:
                    local = self._local[cid][true_id] = self._next[cid]
                    self._next[cid] += 1
                dets.append({"box": self._box(h, p, cam.anchor), "track_id": local, "confidence": 0.85})
            # birds that left the view lose their local id, as with a real tracker
            for true_id in [t for t in self._local[cid] if t not in in_view]:
                del self._local[cid][true_id]
            ok = cid not in bad_quality
            out.append({"contract": "v1", "ts": iso(ts), "zone": self.layout.zone, "camera": cid,
                        "model": "sim-yolo", "bird_count": len(dets), "tracked": len(dets),
                        "image_quality": {"ok": ok, "reason": None if ok else "dark"},
                        "activity": 0.3, "frame_wh": list(cam.frame_wh), "detections": dets,
                        "panting_fraction": None, "health_alerts": []})
        return out

    def _box(self, h, p: Point, anchor: str) -> list[float]:
        s = self.size / 2
        if anchor == "bottom":   # the floor point is the bottom centre of the box
            foot = h.apply(p)
            left, right = h.apply((p[0] - s, p[1])), h.apply((p[0] + s, p[1]))
            w = abs(right[0] - left[0])
            ht = w * 1.2
            x, y = foot[0] - w / 2, foot[1] - ht
        else:
            corners = [h.apply((p[0] + dx, p[1] + dy)) for dx in (-s, s) for dy in (-s, s)]
            xs, ys = [c[0] for c in corners], [c[1] for c in corners]
            w, ht = max(xs) - min(xs), max(ys) - min(ys)
            c = h.apply(p)
            x, y = c[0] - w / 2, c[1] - ht / 2
        n = self.noise
        if n:
            x += self.rng.gauss(0, n)
            y += self.rng.gauss(0, n)
        return [round(x, 1), round(y, 1), round(w, 1), round(ht, 1)]


# ---------------------------------------------------------------- flock placement
def huddle(rng: random.Random, centre: Point, radius: float, n: int, spacing: float, layout: ZoneLayout,
           start_id: int = 1) -> dict[int, Point]:
    """n birds packed in a disc (rejection sampling with a minimum spacing)."""
    pts: list[Point] = []
    tries = 0
    while len(pts) < n:
        tries += 1
        if tries > 200_000:
            raise ValueError("cannot pack that many birds in that disc: lower the spacing")
        a, r = rng.uniform(0, 2 * math.pi), radius * math.sqrt(rng.random())
        p = (centre[0] + r * math.cos(a), centre[1] + r * math.sin(a))
        if layout.on_floor(p) and all(dist(p, q) >= spacing for q in pts):
            pts.append(p)
    return {start_id + i: p for i, p in enumerate(pts)}


def spread(rng: random.Random, n: int, layout: ZoneLayout, avoid: list[tuple[Point, float]], spacing: float,
           start_id: int) -> dict[int, Point]:
    pts: list[Point] = []
    while len(pts) < n:
        p = (rng.uniform(0.1, layout.width_m - 0.1), rng.uniform(0.1, layout.length_m - 0.1))
        if all(dist(p, c) > r for c, r in avoid) and all(dist(p, q) >= spacing for q in pts):
            pts.append(p)
    return {start_id + i: p for i, p in enumerate(pts)}


def load_scenario(path: str | Path) -> tuple[dict, ZoneLayout, dict]:
    doc = load_yaml(Path(path))
    mc = doc["multicam"]
    (zone, spec), = mc["zones"].items()
    return mc, build_zone(int(zone), spec), doc.get("flock", {})


def place_flock(layout: ZoneLayout, flock: dict, seed: int = 7) -> dict[int, Point]:
    rng = random.Random(seed)
    birds: dict[int, Point] = {}
    avoid = []
    for h in flock.get("huddles", []):
        birds.update(huddle(rng, tuple(h["centre_m"]), h["radius_m"], h["birds"], flock.get("spacing_m", 0.18),
                            layout, start_id=len(birds) + 1))
        avoid.append((tuple(h["centre_m"]), h["radius_m"] + 0.5))
    rest = (layout.expected_birds or 0) - len(birds)
    birds.update(spread(rng, max(0, rest), layout, avoid, 0.4, start_id=len(birds) + 1))
    return birds


# ---------------------------------------------------------------- CLI demo
def _ascii_map(layout: ZoneLayout, fused_map: dict, scale: int = 3) -> str:
    g = layout.grid
    rows = [list(r[::scale]) for r in fused_map["coverage_grid"][::scale]]
    for r in rows:
        for i, ch in enumerate(r):
            r[i] = " " if ch == "." else ("." if ch == "1" else ":")
    for b in fused_map["birds"]:
        i, j = g.cell_of(tuple(b["xy_m"]))
        i, j = min(len(rows[0]) - 1, i // scale), min(len(rows) - 1, j // scale)
        rows[j][i] = "h" if b["state"] == "hidden" else ("D" if len(b["cameras"]) > 1 else "o")
    return "\n".join("|" + "".join(r) + "|" for r in rows)


def main() -> None:
    ap = argparse.ArgumentParser(description="multi-camera fusion demo on a simulated flock")
    ap.add_argument("scenario", nargs="?", default=str(Path(__file__).resolve().parents[2] / "scenarios" / "multicam" / "house_seam_huddle.yaml"))
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    mc, layout, flock = load_scenario(a.scenario)
    birds = place_flock(layout, flock, a.seed)
    cams = SimCameras(layout, bird_size_m=flock.get("bird_size_m", 0.2), seed=a.seed)
    eng = FusionEngine(layout, mc)
    t0 = 1_800_000_000.0
    out = None
    for k in range(3):          # a few frames: merges need several in a row
        for m in cams.frame(birds, t0 + 10 * k):
            eng.on_camera(m)
        out = eng.fuse(t0 + 10 * k + 1)
    f = out["vision"]["fusion"]
    print(f"truth: {len(birds)} birds, {sum(h['birds'] for h in flock.get('huddles', []))} of them huddled\n")
    print("each camera alone (no map, no other camera):")
    for cid, v in f["single_camera_views"].items():
        print(f"  {cid}: sees {v['birds']:3d} birds, largest group {v['largest_group']:3d}, "
              f"share in crowds {v['gathering_share']:.2f} -> {'GATHERING' if v['sees_gathering'] else 'no gathering'}")
    print(f"\nfused: {f['detections_in']} detections -> {f['birds_seen']} unique birds "
          f"({f['duplicates_removed']} duplicates seen by two cameras), {f['hidden_tracks']} hidden tracks, "
          f"~{f['hidden_estimate']} estimated in blind areas; coverage {f['coverage_frac']:.0%}")
    for c in f["clusters"]:
        if c["crowd"]:
            print(f"  crowd of ~{c['birds']} at {c['region']} {c['centre_m']}: {c['birds_seen']} seen "
                  f"(per camera {c['cameras']}), {c['blind_estimate']} estimated in {c['blind_area_m2']} m2 blind")
    print(f"  pattern: {f['pattern']}, share {f['gathering_share']:.2f}, likely cause: {f['likely_cause']}")
    print("\nfloor map ('o' one camera, 'D' seen by two = one bird, ' ' blind, '.' covered, ':' overlap):")
    print(_ascii_map(layout, out["map"]))


if __name__ == "__main__":
    main()
