"""Psychrometrics and the heat-stress index used by the agent."""
from __future__ import annotations

import math

P_ATM_KPA = 101.325


def sat_vp_kpa(t_c: float) -> float:
    """Saturation vapour pressure (Tetens/Magnus), kPa."""
    return 0.6108 * math.exp(17.27 * t_c / (t_c + 237.3))


def abs_humidity(t_c: float, rh_pct: float, p_kpa: float = P_ATM_KPA) -> float:
    """Humidity ratio, kg water per kg dry air."""
    e = rh_pct / 100.0 * sat_vp_kpa(t_c)
    return 0.622 * e / (p_kpa - e)


def rh_from_abs(t_c: float, w: float, p_kpa: float = P_ATM_KPA) -> float:
    e = w * p_kpa / (0.622 + w)
    return max(0.0, min(100.0, 100.0 * e / sat_vp_kpa(t_c)))


def wet_bulb_stull(t_c: float, rh_pct: float) -> float:
    """Wet-bulb temperature (Stull 2011), valid ~5-99 % RH, -20..50 degC."""
    rh = max(5.0, min(99.0, rh_pct))
    return (t_c * math.atan(0.151977 * math.sqrt(rh + 8.313659))
            + math.atan(t_c + rh) - math.atan(rh - 1.676331)
            + 0.00391838 * rh ** 1.5 * math.atan(0.023101 * rh) - 4.686035)


class StressIndex:
    """Turns (T, RH) into an index and an error in degC-equivalent around the age target.

    error_c = index(T, RH) - index(target_c, reference RH), so error_c = 0 means
    "the birds feel the target temperature".
    """

    METHODS = ("rh_adjusted", "thi_broiler")

    def __init__(self, cfg: dict, reference_rh_pct: float):
        self.method = cfg["method"]
        if self.method not in self.METHODS:
            raise ValueError(f"stress_index.method must be one of {self.METHODS}")
        self.ref_rh = reference_rh_pct
        if self.method == "rh_adjusted":
            p = cfg["rh_adjusted"]
            self.k = float(p["k_c_per_pct_rh"])
            self.rh_lo, self.rh_hi = p["rh_clamp_pct"]
            self.apply_when_dry = bool(p.get("apply_when_dry", False))

    def index(self, t_c: float, rh_pct: float) -> float:
        if self.method == "rh_adjusted":
            rh = max(self.rh_lo, min(self.rh_hi, rh_pct))
            if not self.apply_when_dry:
                rh = max(rh, self.ref_rh)
            return t_c + self.k * (rh - self.ref_rh)
        return 0.85 * t_c + 0.15 * wet_bulb_stull(t_c, rh_pct)

    def error(self, t_c: float, rh_pct: float, target_c: float) -> tuple[float, float]:
        idx = self.index(t_c, rh_pct)
        ref = self.index(target_c, self.ref_rh)
        err = idx - ref
        if self.method == "thi_broiler":
            # THI moves ~0.85-0.9 per degC of dry bulb; rescale so error stays in degC-equivalent.
            slope = self.index(target_c + 0.5, self.ref_rh) - self.index(target_c - 0.5, self.ref_rh)
            err /= slope
        return idx, err
