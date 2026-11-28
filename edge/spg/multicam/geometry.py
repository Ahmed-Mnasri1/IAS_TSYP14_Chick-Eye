"""Floor geometry for multi-camera fusion. Pure Python: the Pi's edge environment has no numpy.

Every camera is calibrated once with a homography H that maps its image pixels to the zone's floor,
in metres. Birds stand on the floor, so a planar homography is exact for the point where a bird
touches it (overhead camera: the box centre; angled camera: the bottom centre of the box).
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

Point = tuple[float, float]
Polygon = list[Point]


# ---------------------------------------------------------------- small linear algebra
def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting. Raises ValueError on a singular system."""
    n = len(a)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            raise ValueError("singular system: the calibration points are degenerate (collinear?)")
        m[col], m[piv] = m[piv], m[col]
        for r in range(col + 1, n):
            f = m[r][col] / m[col][col]
            if f:
                for c in range(col, n + 1):
                    m[r][c] -= f * m[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))) / m[r][r]
    return x


def _inverse3(h: Sequence[Sequence[float]]) -> list[list[float]]:
    (a, b, c), (d, e, f), (g, i, j) = h
    det = a * (e * j - f * i) - b * (d * j - f * g) + c * (d * i - e * g)
    if abs(det) < 1e-15:
        raise ValueError("homography is not invertible")
    inv = [[e * j - f * i, c * i - b * j, b * f - c * e],
           [f * g - d * j, a * j - c * g, c * d - a * f],
           [d * i - e * g, b * g - a * i, a * e - b * d]]
    return [[v / det for v in row] for row in inv]


class Homography:
    """3x3 projective map. `from_points` fits it to >= 4 correspondences (least squares, h33 = 1)."""

    def __init__(self, h: Sequence[Sequence[float]]):
        self.h = [list(map(float, row)) for row in h]

    @classmethod
    def from_points(cls, src: Sequence[Point], dst: Sequence[Point]) -> "Homography":
        if len(src) != len(dst) or len(src) < 4:
            raise ValueError("a homography needs at least 4 point pairs")
        # Normalise both point sets (Hartley) so pixel and metre scales do not ruin the conditioning.
        ts, tsi = _normaliser(src)
        td, tdi = _normaliser(dst)
        s = [_apply(ts, p) for p in src]
        d = [_apply(td, p) for p in dst]
        rows, rhs = [], []
        for (x, y), (u, v) in zip(s, d):
            rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); rhs.append(u)
            rows.append([0, 0, 0, x, y, 1, -v * x, -v * y]); rhs.append(v)
        # normal equations: (A^T A) h = A^T b
        ata = [[sum(r[i] * r[j] for r in rows) for j in range(8)] for i in range(8)]
        atb = [sum(r[i] * b for r, b in zip(rows, rhs)) for i in range(8)]
        p = _solve(ata, atb)
        hn = [[p[0], p[1], p[2]], [p[3], p[4], p[5]], [p[6], p[7], 1.0]]
        h = _matmul(tdi, _matmul(hn, ts))
        k = h[2][2]
        return cls([[v / k for v in row] for row in h])

    def apply(self, p: Point) -> Point:
        out = _apply(self.h, p)
        if out is None:
            raise ValueError(f"point {p} projects behind the camera (beyond the horizon)")
        return out

    def try_apply(self, p: Point) -> Point | None:
        return _apply(self.h, p)

    def inverse(self) -> "Homography":
        return Homography(_inverse3(self.h))

    def reprojection_error(self, src: Sequence[Point], dst: Sequence[Point]) -> float:
        """Root mean square distance, in destination units (metres for image -> floor)."""
        errs = [dist(self.apply(s), d) ** 2 for s, d in zip(src, dst)]
        return math.sqrt(sum(errs) / len(errs))


def _apply(h, p: Point) -> Point | None:
    x, y = p
    w = h[2][0] * x + h[2][1] * y + h[2][2]
    if w <= 1e-12:
        return None
    return ((h[0][0] * x + h[0][1] * y + h[0][2]) / w, (h[1][0] * x + h[1][1] * y + h[1][2]) / w)


def _matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _normaliser(pts: Sequence[Point]):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    mean_d = sum(math.hypot(p[0] - cx, p[1] - cy) for p in pts) / len(pts) or 1.0
    s = math.sqrt(2) / mean_d
    t = [[s, 0, -s * cx], [0, s, -s * cy], [0, 0, 1]]
    ti = [[1 / s, 0, cx], [0, 1 / s, cy], [0, 0, 1]]
    return t, ti


# ---------------------------------------------------------------- polygons
def dist(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def point_in_polygon(p: Point, poly: Sequence[Point]) -> bool:
    """Even-odd rule; points on an edge count as inside."""
    x, y = p
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        # on the edge?
        cross = (x - x1) * (y2 - y1) - (y - y1) * (x2 - x1)
        if abs(cross) < 1e-9 and min(x1, x2) - 1e-9 <= x <= max(x1, x2) + 1e-9 \
                and min(y1, y2) - 1e-9 <= y <= max(y1, y2) + 1e-9:
            return True
        if (y1 > y) != (y2 > y):
            xi = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xi:
                inside = not inside
    return inside


def polygon_area(poly: Sequence[Point]) -> float:
    n = len(poly)
    return abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))) / 2


def rect(x0: float, y0: float, x1: float, y1: float) -> Polygon:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def as_polygon(spec: Iterable) -> Polygon:
    """Accepts [[x, y], ...] or a rectangle {rect: [x0, y0, x1, y1]}."""
    if isinstance(spec, dict):
        return rect(*spec["rect"])
    return [(float(p[0]), float(p[1])) for p in spec]
