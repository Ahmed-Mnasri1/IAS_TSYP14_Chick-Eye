"""Shared helpers for the newideas.md experiments (SIMULATION + real-track benchmarks).

Every experiment in this folder imports the edge stack (edge/spg) and the vision scripts
(cv-feasibility/scripts) READ-ONLY: nothing here changes how the edge or the firmware behave.
Variants (a degraded fan, a bang-bang farm thermostat) are made by wrapping simulator objects
at run time, never by editing edge code.

Run with the vision venv (it has numpy, matplotlib, OpenCV and PyYAML):
    cv-feasibility/.venv/Scripts/python experiments/<script>.py
"""
from __future__ import annotations

import copy
import dataclasses
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "edge", ROOT / "cv-feasibility" / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from spg.config import Config  # noqa: E402
from spg.sim.runner import Simulation, load_scenario  # noqa: E402
from spg.timeutil import parse_iso  # noqa: E402

SCEN_DIR = ROOT / "edge" / "scenarios"
RESULTS = Path(__file__).resolve().parent / "results"

# ----------------------------------------------------------------------------- assumptions
# Every number below that is not measured is an ASSUMPTION, stated once, used everywhere,
# and varied in a sensitivity analysis where it drives a conclusion.
ASSUMPTIONS = {
    # Fan affinity law: shaft power ~ speed^3 for a fan on a fixed duct system. Real PWM/EC
    # fans lose some of that at low speed (drive and motor losses): we use n = 2.5 as the
    # conservative value and report n = 3.0 as the ideal one.
    "affinity_exponent_conservative": 2.5,
    "affinity_exponent_ideal": 3.0,
    # Tunisian grid carbon intensity, 2024: 467 gCO2eq/kWh (lowcarbonpower.org/region/Tunisia;
    # an IEA screening average gives 0.468). About 85 % of the power is from natural gas.
    "grid_kgco2_per_kwh": 0.467,
    # Electricity price. STEG low-voltage tier ~0.341 TND/kWh (webdo.tn, undated); the national
    # average production cost was ~0.472 TND/kWh in 2025 (AllAfrica, July 2025). Replace with
    # the farm's bill. Both are shown.
    "tariff_tnd_per_kwh_low": 0.341,
    "tariff_tnd_per_kwh_cost": 0.472,
    # Commercial house used to scale the pilot results (stated, not measured):
    # 10 000 broilers, 8 x 1.1 kW single-speed tunnel/side fans at full rating.
    "house_birds": 10_000,
    "house_fans": 8,
    "house_fan_kw": 1.1,
    "house_flocks_per_year": 6,
    "house_days_per_flock": 42,
    # Retrofit cost of SPG per house (8 PWM/VFD drive channels + Pi + ESP32 + sensors + camera),
    # an estimate from docs/hardware/shopping_list.md scaled to 8 fans. Only used for a payback range.
    "retrofit_cost_tnd": [2500.0, 6000.0],
    # Farmer walk-through interval on a conventional farm (newideas.md: "2-6 hours").
    "manual_round_interval_h": [2.0, 6.0],
}


def load_cfg() -> Config:
    return Config.load()


def scenario(name: str, **overrides) -> dict:
    sc = load_scenario(SCEN_DIR / f"{name}.yaml")
    sc = copy.deepcopy(sc)
    for k, v in overrides.items():
        sc[k] = v
    return sc


# ----------------------------------------------------------------------------- commercial house
# The pilot pen (5 birds, 0.24 m3, an 80 mm fan) follows the outside air: its birds make almost
# no heat, so its fan has little cooling authority and airflow faults barely show. A commercial
# house is ventilation-dominated (birds make ~5 W each). This section of a house, scaled per
# 1000 birds, is an ASSUMED but physically plausible parameter set (not calibrated):
COMMERCIAL_PER_1000 = {"volume_m3": 360.0, "ua_w_per_k": 350.0, "fan_max_flow_m3s": 6.0,
                       "infiltration_m3s": 0.05, "heater_w": 30000.0}


def commercial(sc: dict, birds: int = 1000, mass_factor: float = 25.0) -> dict:
    """Turn a pilot scenario into a commercial-house section of `birds` birds."""
    s = copy.deepcopy(sc)
    k = birds / 1000.0
    s["birds"] = birds
    s["house"] = {**{n: v * k for n, v in COMMERCIAL_PER_1000.items()}, "mass_factor": mass_factor,
                  "fan_tau_s": 5.0, "farm_heater": "thermostat", "heater_moisture_g_per_kwh": 127.0}
    return s


def make_sim(sc: dict, cfg: Config, camera_birds: int = 20) -> Simulation:
    """Simulation whose camera sees `camera_birds` of the flock (one camera covers part of a
    house; it also keeps the synthetic vision fast)."""
    sim = Simulation(sc, cfg)
    sim.flock.n = camera_birds
    sim.vision_ingest.expected = camera_birds
    return sim


# ----------------------------------------------------------------------------- simulator hooks
def add_airflow_degradation(sim: Simulation, at_h: float, until_h: float, flow_factor: float) -> None:
    """A fan that SPINS (tachometer reads normal rpm) but moves less air: clogged inlet/outlet
    shutter, dust-loaded guard, slipping belt on a belt-drive fan, a door left open short-
    circuiting the airflow. The tachometer cannot see this fault; only its effect on the air and
    on the birds shows it."""
    house = sim.house
    nominal = house.p.fan_max_flow_m3s
    orig_step = house.step

    def step(dt, **kw):
        house.p.fan_max_flow_m3s = nominal * (flow_factor if at_h <= sim.run_h < until_h else 1.0)
        return orig_step(dt, **kw)

    house.step = step


class _NoMinVentCurve:
    """Age curve proxy with min ventilation removed (a single-speed fan cannot run at 20 %:
    the bang-bang farm controller does minimum ventilation with a cycle timer instead)."""

    def __init__(self, curve):
        self._c = curve

    def at(self, day):
        return dataclasses.replace(self._c.at(day), min_vent_pct=0.0)

    def __getattr__(self, k):
        return getattr(self._c, k)


def make_bang_bang(sim: Simulation, on_above_c: float = 1.0, hyst_c: float = 1.0,
                   timer_cycle_s: float = 600.0) -> None:
    """Replace the controller's fallback thermostat with what most farms have: single-speed
    fans, ON at target + on_above_c, OFF at target + on_above_c - hyst_c, and a minimum-
    ventilation cycle timer (ON for min_vent % of each cycle) when the thermostat is off.
    Used with an agent_crash fault over the whole run, so the controller is in FALLBACK."""
    ctl = sim.controller
    real_curve = ctl.curve
    ctl.curve = _NoMinVentCurve(real_curve)
    ctl.cfg = copy.deepcopy(ctl.cfg)
    ctl.cfg["limits"]["slew_pct_per_min"] = 100000.0       # relay: no slew
    state = {"on": False}

    def thermostat(t_air, tgt):
        e = t_air - tgt.target_c
        if not state["on"] and e > on_above_c:
            state["on"] = True
        elif state["on"] and e < on_above_c - hyst_c:
            state["on"] = False
        if state["on"]:
            return 100.0
        duty = real_curve.at(tgt.day).min_vent_pct / 100.0
        phase = (sim.run_h * 3600.0) % timer_cycle_s
        return 100.0 if phase < duty * timer_cycle_s else 0.0

    ctl._thermostat = thermostat


def record_vision(sim: Simulation) -> list[dict]:
    """Capture the edge's vision snapshot (huddling, at_walls, panting, activity) after every
    vision message, i.e. what the edge itself sees every 10 s."""
    log: list[dict] = []
    vi = sim.vision_ingest
    orig = vi.update

    def update(msg, now):
        ok = orig(msg, now)
        s = vi.snapshot(now)
        log.append({"t": now, **{k: s.get(k) for k in ("huddling_index", "at_walls_ratio", "panting_score",
                                                         "activity_index", "status")}})
        return ok

    vi.update = update
    return log


def record_house(sim: Simulation) -> list[dict]:
    """True house state every controller tick that lands on a 10 s boundary (ground truth)."""
    log: list[dict] = []
    house = sim.house
    orig = house.step

    def step(dt, **kw):
        r = orig(dt, **kw)
        t = sim.run_h * 3600.0
        if abs(t / 10.0 - round(t / 10.0)) < 1e-6:
            log.append({"run_s": t, "t": house.t, "rh": house.rh, "fan_speed": house.fan_speed,
                        "flow": house.p.fan_max_flow_m3s * house.fan_speed + house.p.infiltration_m3s,
                        "t_out": kw["t_out"], "rh_out": kw["rh_out"]})
        return r

    house.step = step
    return log


# ----------------------------------------------------------------------------- metrics
def fan_energy_kwh(fan_pct: list[float], dt_s: float, rated_kw: float, exponent: float) -> float:
    return sum(rated_kw * (max(0.0, p) / 100.0) ** exponent for p in fan_pct) * dt_s / 3600.0


def discomfort_degree_hours(telemetry: list[dict], stress, curve, dt_s: float) -> float:
    """Thermal Discomfort Degree-Hours: integral of how far the FELT temperature (T and RH) is
    outside the age band, in degC-equivalent x hours. 0 = always in band."""
    tdh = 0.0
    for t in telemetry:
        if t.get("t_air_c") is None or t.get("rh_pct") is None:
            continue
        temp = t["t_ref_c"] if t.get("t_ref_c") is not None else t["t_air_c"]
        tgt = curve.at(t["age_days"])
        _, e = stress.error(temp, t["rh_pct"], tgt.target_c)
        out = max(0.0, e - tgt.band_high_c) + max(0.0, -tgt.band_low_c - e)
        tdh += out * dt_s / 3600.0
    return tdh


def summary(xs: list[float]) -> dict:
    xs = [x for x in xs if x is not None]
    if not xs:
        return {"n": 0}
    s = sorted(xs)
    q = lambda f: s[min(len(s) - 1, int(round(f * (len(s) - 1))))]  # noqa: E731
    return {"n": len(s), "mean": round(statistics.fmean(s), 2), "median": round(statistics.median(s), 2),
            "p05": round(q(0.05), 2), "p95": round(q(0.95), 2), "min": round(s[0], 2), "max": round(s[-1], 2)}


def save_json(obj: Any, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, default=float), encoding="utf-8")
    return path


def mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "figure.dpi": 150, "savefig.bbox": "tight"})
    return plt


COLORS = {"farm": "#9CA3AF", "staged": "#64748B", "spg": "#0F766E", "spg_l3": "#F59E0B",
          "bad": "#DC2626", "ok": "#16A34A", "accent": "#2563EB"}
