"""Where the flock gathers, on the shared floor map, aware of what no camera can see.

Why this is done on the fused map and not per camera: a huddle that sits where two views meet
looks like "a few birds at the edge of the picture" to each camera, and neither calls it a crowd.
On the floor map their birds land on the same spot, duplicates removed, and the crowd appears.

Blind areas are unknown, never empty:
* birds that walked into one are kept as hidden tracks at their last position (association.py);
* two groups facing each other across a blind gap no wider than `blind_bridge_m` count as one group
  (nothing proves the gap between them is empty);
* a group's density is measured on the part of its disc that a camera sees, and the blind part of
  the disc is assumed filled at `blind_fill_frac` of that density: that is the hidden estimate.
A camera that sees an empty area is evidence too: those birds are *not* there.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from .geometry import Point, dist
from .layout import ZoneLayout

# What a dense group in each kind of place most often means. Editable in config/cameras.yaml.
DEFAULT_CAUSES = {
    "corner": "cold_or_draught",
    "wall": "draught_or_disturbance",
    "center": "cold",
    "heat_source": "cold",
    "equipment": "feeding_or_drinking",
    "floor": "cold",
}


@dataclass
class Point2:
    gid: int
    xy: Point
    cams: frozenset
    hidden: bool = False


def dbscan(points: list[Point], eps: float, min_pts: int,
           bridge: Callable[[int, int], bool] | None = None, bridge_m: float = 0.0) -> list[list[int]]:
    """Clusters of point indices (noise left out). Grid-hashed neighour search: fine for thousands.

    `bridge(i, j)` may declare two points further apart than eps (up to bridge_m) neighbours."""
    cells: dict[tuple[int, int], list[int]] = {}
    for i, (x, y) in enumerate(points):
        cells.setdefault((int(x // eps), int(y // eps)), []).append(i)
    reach = 1 + (int(math.ceil(bridge_m / eps)) if bridge else 0)

    def neighbours(i: int) -> list[int]:
        x, y = points[i]
        cx, cy = int(x // eps), int(y // eps)
        out = []
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                for j in cells.get((cx + dx, cy + dy), ()):
                    d = dist(points[i], points[j])
                    if d <= eps or (bridge is not None and d <= bridge_m and bridge(i, j)):
                        out.append(j)
        return out

    label: list[int | None] = [None] * len(points)      # None unvisited, -1 noise, k cluster
    clusters: list[list[int]] = []
    for i in range(len(points)):
        if label[i] is not None:
            continue
        nb = neighbours(i)                                # includes i itself
        if len(nb) < min_pts:
            label[i] = -1
            continue
        k = len(clusters)
        label[i], members = k, [i]
        queue = [j for j in nb if j != i]
        while queue:
            j = queue.pop()
            if label[j] == -1:                            # border point: joins, is not expanded
                label[j] = k
                members.append(j)
                continue
            if label[j] is not None:
                continue
            label[j] = k
            members.append(j)
            nbj = neighbours(j)
            if len(nbj) >= min_pts:
                queue.extend(nbj)
        clusters.append(sorted(members))
    return clusters


class CrowdAnalyser:
    def __init__(self, layout: ZoneLayout, c: dict):
        self.layout = layout
        self.eps = float(c.get("cluster_eps_m", 0.3))
        self.min_birds = int(c.get("min_cluster_birds", 5))
        self.density_ratio_on = float(c.get("density_ratio_on", 3.0))
        self.share_on = float(c.get("gathering_share_on", 0.4))
        self.bridge_m = float(c.get("blind_bridge_m", 1.0))
        self.blind_fill = float(c.get("blind_fill_frac", 0.8))
        self.min_coverage = float(c.get("min_coverage_frac", 0.5))
        self.causes = {**DEFAULT_CAUSES, **(c.get("causes") or {})}

    # ------------------------------------------------------------------ helpers
    def _flock(self, n_points: int) -> int:
        return self.layout.expected_birds or n_points

    def _is_crowd(self, n: float, density: float, flock: int) -> bool:
        mean_density = max(flock, 1) / self.layout.area_m2
        return n >= self.min_birds and density >= self.density_ratio_on * mean_density

    def _cell_centre(self, cell) -> Point:
        s = self.layout.grid.cell_m
        return ((cell[0] + 0.5) * s, (cell[1] + 0.5) * s)

    def _disc_cells(self, centre: Point, radius: float):
        g = self.layout.grid
        i0, j0 = g.cell_of((centre[0] - radius, centre[1] - radius))
        i1, j1 = g.cell_of((centre[0] + radius, centre[1] + radius))
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                if dist(self._cell_centre((i, j)), centre) <= radius:
                    yield (i, j)

    def _bridge_fn(self, points: list[Point2], blind: set) -> Callable[[int, int], bool]:
        g = self.layout.grid

        def bridge(i: int, j: int) -> bool:
            a, b = points[i].xy, points[j].xy
            d = dist(a, b)
            steps = max(2, int(d / (g.cell_m / 2)))
            inner = 0
            for k in range(1, steps):
                p = (a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps)
                if dist(p, a) <= self.eps or dist(p, b) <= self.eps:
                    continue          # the visible stretch next to each bird may be empty
                inner += 1
                if g.cell_of(p) not in blind:
                    return False      # a camera sees part of the gap, and it is empty
            return inner > 0
        return bridge

    # ------------------------------------------------------------------ the fused verdict
    def analyse(self, points: list[Point2], coverage: dict, cam_obs: dict[str, list[Point]]) -> dict:
        flock = self._flock(len(points))
        grid, blind = self.layout.grid, coverage["blind"]
        seen_n = sum(1 for p in points if not p.hidden)
        unaccounted = max(0, flock - len(points)) if self.layout.expected_birds else 0

        raw = dbscan([p.xy for p in points], self.eps, self.min_birds,
                     self._bridge_fn(points, blind) if blind else None, self.bridge_m) if points else []
        clusters = []
        for idx in raw:
            mem = [points[i] for i in idx]
            cx = sum(p.xy[0] for p in mem) / len(mem)
            cy = sum(p.xy[1] for p in mem) / len(mem)
            rms = math.sqrt(sum(dist(p.xy, (cx, cy)) ** 2 for p in mem) / len(mem))
            radius = max(self.eps / 2, rms * math.sqrt(2))         # rms of a uniform disc is R / sqrt(2)
            disc = list(self._disc_cells((cx, cy), radius))
            blind_cells = [c for c in disc if c in blind]
            visible_area = max((len(disc) - len(blind_cells)) * grid.cell_area, grid.cell_area)
            blind_area = len(blind_cells) * grid.cell_area
            density = len(mem) / visible_area if blind_cells else len(mem) / (math.pi * radius ** 2)
            region = self.layout.region_of((cx, cy))
            clusters.append({
                "birds_seen": sum(1 for p in mem if not p.hidden),
                "birds_hidden": sum(1 for p in mem if p.hidden),
                "blind_estimate": blind_area * density * self.blind_fill,    # capped below
                "centre_m": [round(cx, 3), round(cy, 3)],
                "radius_m": round(radius, 3), "density_per_m2": round(density, 1),
                "region": region.name, "region_kind": region.kind,
                "cameras": {cam: sum(1 for p in mem if cam in p.cams)
                            for cam in sorted({c for p in mem for c in p.cams})},
                "extends_into_blind": bool(blind_cells),
                "blind_area_m2": round(blind_area, 3),
                "track_ids": sorted(p.gid for p in mem),
            })
        # birds nobody tracked into the blind area: share out what the flock size leaves unaccounted
        clusters.sort(key=lambda c: -(c["birds_seen"] + c["birds_hidden"]))
        for c in clusters:
            est = min(unaccounted, int(round(c["blind_estimate"])))
            unaccounted -= est
            c["blind_estimate"] = est
            c["birds"] = c["birds_seen"] + c["birds_hidden"] + est
            c["crowd"] = self._is_crowd(c["birds"], c["density_per_m2"], flock)
            c["likely_cause"] = self.causes.get(c["region_kind"], "unknown") if c["crowd"] else None

        crowds = [c for c in clusters if c["crowd"]]
        share = round(sum(c["birds"] for c in crowds) / max(flock, 1), 3)
        if coverage["covered_frac"] < self.min_coverage:
            pattern, cause = "unknown", None
        elif share >= self.share_on and crowds:
            top = max(crowds, key=lambda c: c["birds"])
            pattern, cause = f"gathering_{top['region_kind']}", top["likely_cause"]
        else:
            pattern, cause = "spread", None
        return {"pattern": pattern, "likely_cause": cause, "gathering_share": share,
                "flock": flock, "birds_seen_total": seen_n, "clusters": clusters,
                "single_camera_views": self._single_camera_views(cam_obs, flock)}

    def _single_camera_views(self, cam_obs: dict[str, list[Point]], flock: int) -> dict:
        """What each camera would conclude on its own, with the same rule but no map, no other camera
        and no blind-area reasoning. Shown in the 'why' so the farmer sees what fusion adds."""
        out = {}
        for cam, pts in sorted(cam_obs.items()):
            groups = dbscan(pts, self.eps, self.min_birds) if pts else []
            in_crowds = 0
            for g in groups:
                cx = sum(pts[i][0] for i in g) / len(g)
                cy = sum(pts[i][1] for i in g) / len(g)
                rms = math.sqrt(sum(dist(pts[i], (cx, cy)) ** 2 for i in g) / len(g))
                r = max(self.eps / 2, rms * math.sqrt(2))
                if self._is_crowd(len(g), len(g) / (math.pi * r * r), flock):
                    in_crowds += len(g)
            share = round(in_crowds / max(flock, 1), 3)
            out[cam] = {"birds": len(pts), "largest_group": max((len(g) for g in groups), default=0),
                        "gathering_share": share, "sees_gathering": share >= self.share_on}
        return out
