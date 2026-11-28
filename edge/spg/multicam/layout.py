"""The logical map of one zone: its floor, its named areas, and what each camera sees of it.

Floor frame: metres, origin at the north-west corner, x towards the east wall, y towards the south
wall (the same orientation as a top-down picture). Everything the fusion reasons about lives here,
so cameras that never see each other still share one map.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .geometry import Homography, Point, Polygon, as_polygon, point_in_polygon, rect

CORNERS = ("corner_NW", "corner_NE", "corner_SE", "corner_SW")
WALLS = ("wall_N", "wall_E", "wall_S", "wall_W")


@dataclass
class Region:
    name: str
    kind: str            # corner | wall | center | floor | heat_source | equipment | door | inlet | ...
    polygon: Polygon

    def contains(self, p: Point) -> bool:
        return point_in_polygon(p, self.polygon)


@dataclass
class Camera:
    id: str
    frame_wh: tuple[float, float]
    to_floor: Homography
    coverage: Polygon
    occlusions: list[Polygon]
    anchor: str = "bottom"          # which point of the box touches the floor: bottom | center
    pos_sigma_m: float = 0.05       # position uncertainty of one detection on the floor
    reprojection_m: float | None = None

    def floor_point(self, box) -> Point | None:
        x, y, w, h = box
        px = (x + w / 2, y + h if self.anchor == "bottom" else y + h / 2)
        return self.to_floor.try_apply(px)

    def sees(self, p: Point) -> bool:
        return point_in_polygon(p, self.coverage) and not any(point_in_polygon(p, o) for o in self.occlusions)


@dataclass
class Grid:
    cell_m: float
    nx: int
    ny: int

    def centres(self):
        for j in range(self.ny):
            for i in range(self.nx):
                yield (i, j), ((i + 0.5) * self.cell_m, (j + 0.5) * self.cell_m)

    def cell_of(self, p: Point) -> tuple[int, int]:
        return (min(self.nx - 1, max(0, int(p[0] / self.cell_m))),
                min(self.ny - 1, max(0, int(p[1] / self.cell_m))))

    @property
    def cell_area(self) -> float:
        return self.cell_m ** 2


@dataclass
class ZoneLayout:
    zone: int
    width_m: float
    length_m: float
    cameras: dict[str, Camera]
    regions: list[Region]                  # named areas first, then corners, walls, centre
    grid: Grid
    expected_birds: int | None = None
    visible_cells: dict[str, frozenset] = field(default_factory=dict)   # camera -> cells it sees

    @property
    def floor(self) -> Polygon:
        return rect(0, 0, self.width_m, self.length_m)

    @property
    def area_m2(self) -> float:
        return self.width_m * self.length_m

    def on_floor(self, p: Point, margin: float = 0.0) -> bool:
        return -margin <= p[0] <= self.width_m + margin and -margin <= p[1] <= self.length_m + margin

    def clamp(self, p: Point) -> Point:
        return (min(self.width_m, max(0.0, p[0])), min(self.length_m, max(0.0, p[1])))

    def region_of(self, p: Point) -> Region:
        for r in self.regions:
            if r.contains(p):
                return r
        return Region("floor", "floor", self.floor)

    def equipment(self) -> list[Region]:
        return [r for r in self.regions if r.kind == "equipment"]

    def cameras_seeing(self, p: Point, online: set[str] | None = None) -> set[str]:
        return {c.id for c in self.cameras.values() if (online is None or c.id in online) and c.sees(p)}

    def coverage(self, online: set[str]) -> dict:
        """Which cells are seen, by how many cameras, and which are blind for the cameras online now."""
        seen_by: dict[tuple[int, int], int] = {}
        for cid in online:
            for cell in self.visible_cells.get(cid, ()):
                seen_by[cell] = seen_by.get(cell, 0) + 1
        total = self.grid.nx * self.grid.ny
        blind = {cell for cell, _ in self.grid.centres() if cell not in seen_by}
        overlap = sum(1 for n in seen_by.values() if n >= 2)
        return {"seen_by": seen_by, "blind": blind,
                "covered_frac": round(len(seen_by) / total, 3),
                "blind_frac": round(len(blind) / total, 3),
                "overlap_frac": round(overlap / total, 3)}


# ---------------------------------------------------------------- building from config
def _auto_regions(w: float, l: float, c: dict) -> list[Region]:
    corner = float(c.get("corner_size_m", 0.25 * min(w, l)))
    band = float(c.get("wall_band_m", 0.15 * min(w, l)))
    centre = float(c.get("center_frac", 0.4))
    cx0, cx1 = w * (1 - centre) / 2, w * (1 + centre) / 2
    cy0, cy1 = l * (1 - centre) / 2, l * (1 + centre) / 2
    return [
        Region("corner_NW", "corner", rect(0, 0, corner, corner)),
        Region("corner_NE", "corner", rect(w - corner, 0, w, corner)),
        Region("corner_SE", "corner", rect(w - corner, l - corner, w, l)),
        Region("corner_SW", "corner", rect(0, l - corner, corner, l)),
        Region("wall_N", "wall", rect(corner, 0, w - corner, band)),
        Region("wall_E", "wall", rect(w - band, corner, w, l - corner)),
        Region("wall_S", "wall", rect(corner, l - band, w - corner, l)),
        Region("wall_W", "wall", rect(0, corner, band, l - corner)),
        Region("center", "center", rect(cx0, cy0, cx1, cy1)),
    ]


def build_camera(spec: dict, layout_w: float, layout_l: float) -> Camera:
    cal = spec["calibration"]
    src = [tuple(map(float, p["px"])) for p in cal]
    dst = [tuple(map(float, p["floor_m"])) for p in cal]
    h = Homography.from_points(src, dst)
    fw, fh = map(float, spec["frame_wh"])
    if spec.get("coverage_m"):
        coverage = as_polygon(spec["coverage_m"])
    else:
        corners = [h.try_apply(p) for p in ((0, 0), (fw, 0), (fw, fh), (0, fh))]
        if any(p is None for p in corners):
            raise ValueError(f"camera {spec['id']}: part of the frame is above the horizon; "
                             "give its floor footprint as coverage_m")
        coverage = corners
    return Camera(id=str(spec["id"]), frame_wh=(fw, fh), to_floor=h, coverage=coverage,
                  occlusions=[as_polygon(o) for o in spec.get("occlusions_m", [])],
                  anchor=spec.get("anchor", "bottom"), pos_sigma_m=float(spec.get("pos_sigma_m", 0.05)),
                  reprojection_m=h.reprojection_error(src, dst))


def build_zone(zone: int, spec: dict, expected_birds: int | None = None) -> ZoneLayout:
    w, l = float(spec["floor"]["width_m"]), float(spec["floor"]["length_m"])
    cams = {}
    for cs in spec["cameras"]:
        cam = build_camera(cs, w, l)
        if cam.id in cams:
            raise ValueError(f"zone {zone}: camera id {cam.id} used twice")
        cams[cam.id] = cam
    named = [Region(r["name"], r.get("kind", "equipment"), as_polygon(r.get("polygon_m") or {"rect": r["rect_m"]}))
             for r in spec.get("regions", [])]
    cell = float(spec.get("grid_cell_m", max(w, l) / 40))
    grid = Grid(cell, max(1, math.ceil(w / cell)), max(1, math.ceil(l / cell)))
    layout = ZoneLayout(zone=zone, width_m=w, length_m=l, cameras=cams,
                        regions=named + _auto_regions(w, l, spec.get("auto_regions", {})), grid=grid,
                        expected_birds=spec.get("expected_birds", expected_birds))
    layout.visible_cells = {cid: frozenset(cell for cell, c in grid.centres() if cam.sees(c))
                            for cid, cam in cams.items()}
    return layout
