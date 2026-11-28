"""Check the camera calibration of config/cameras.yaml before enabling the fusion (docs/multi-camera.md).

    edge/.venv/Scripts/python edge/tools/calibrate_cameras.py [path/to/cameras.yaml]

For each zone: every camera's reprojection error on its floor markers, its floor area, how much each
pair of cameras overlaps (an overlap is where one bird is seen twice, and how ids are handed over),
which named areas are blind, and a coverage map. Re-measure any marker whose error is above 3 cm.
"""
from __future__ import annotations

import argparse
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from spg.config import DEFAULT_CONFIG_DIR, load_yaml  # noqa: E402
from spg.multicam.layout import build_zone  # noqa: E402
from spg.multicam.geometry import dist  # noqa: E402

MAX_ERROR_M = 0.03


def report(path: Path) -> int:
    mc = load_yaml(path)["multicam"]
    bad = 0
    for z, spec in mc["zones"].items():
        lay = build_zone(int(z), spec)
        g = lay.grid
        print(f"zone {z}: floor {lay.width_m} x {lay.length_m} m, grid {g.cell_m} m, {len(lay.cameras)} cameras")
        for cid, cam in lay.cameras.items():
            area = len(lay.visible_cells[cid]) * g.cell_area
            worst = max(dist(cam.to_floor.apply(tuple(p["px"])), tuple(p["floor_m"])) for p in
                        next(c for c in spec["cameras"] if str(c["id"]) == cid)["calibration"])
            flag = "  <-- re-measure the markers" if worst > MAX_ERROR_M else ""
            bad += bool(flag)
            print(f"  camera {cid}: sees {area:6.2f} m2 ({area / lay.area_m2:5.1%}), "
                  f"marker error rms {cam.reprojection_m * 100:.1f} cm, worst {worst * 100:.1f} cm{flag}")
        for a, b in combinations(sorted(lay.cameras), 2):
            shared = len(lay.visible_cells[a] & lay.visible_cells[b]) * g.cell_area
            if shared:
                print(f"  overlap {a}-{b}: {shared:.2f} m2")
        cov = lay.coverage(set(lay.cameras))
        print(f"  covered {cov['covered_frac']:.1%}, blind {cov['blind_frac']:.1%}, seen twice {cov['overlap_frac']:.1%}")
        for r in lay.regions:
            cells = [c for c, centre in g.centres() if r.contains(centre)]
            blind = sum(1 for c in cells if c in cov["blind"])
            if cells and blind:
                print(f"    blind: {blind / len(cells):5.1%} of {r.name} ({r.kind})")
        step = max(1, int(round(max(g.nx, g.ny) / 60)))
        print("  map (' ' blind, '.' one camera, ':' two or more):")
        for j in range(0, g.ny, step):
            row = "".join(" " if (i, j) in cov["blind"] else ("." if cov["seen_by"][(i, j)] == 1 else ":")
                          for i in range(0, g.nx, step))
            print(f"   |{row}|")
    return 1 if bad else 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", nargs="?", default=str(DEFAULT_CONFIG_DIR / "cameras.yaml"))
    sys.exit(report(Path(ap.parse_args().path)))


if __name__ == "__main__":
    main()
