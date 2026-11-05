"""CLI: run a scenario and print the KPI report.

    python -m spg.sim.run scenarios/winter_brooding.yaml [--hours 12] [--out ../runs]
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

from ..config import REPO_ROOT, Config
from .runner import Simulation, load_scenario


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenario", nargs="+")
    ap.add_argument("--hours", type=float, help="override duration_h")
    ap.add_argument("--out", default=str(REPO_ROOT / "runs"))
    ap.add_argument("--config", help="config directory (default: repo config/)")
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args(argv)
    cfg = Config.load(a.config)
    for path in a.scenario:
        sc = load_scenario(path)
        if a.hours:
            sc["duration_h"] = a.hours
        res = Simulation(sc, cfg).run()
        print(f"\n=== {sc['name']}  ({sc['duration_h']} h) ===")
        print(json.dumps(res.kpis, indent=2))
        if not a.no_save:
            out = res.save(Path(a.out) / f"{sc['name']}-{datetime.now():%Y%m%d-%H%M%S}")
            print(f"logs: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
