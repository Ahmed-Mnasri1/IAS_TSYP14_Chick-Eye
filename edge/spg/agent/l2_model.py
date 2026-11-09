"""L2 model: first-order response of the felt temperature to the fan, fitted from the telemetry log.

    dI/dt = (k0 + k1 * u) * (Ia - I)

I is the felt temperature index, u the fan speed (0..1) and Ia the air around the pen. No probe measures
Ia (D8). Over a step h with a steady fan and a steady Ia, the changes of I shrink by a constant factor:

    I[n+1] - I[n] = a(u) * (I[n] - I[n-1]),   a(u) = exp(-(k0 + k1 * u) * h)

so Ia cancels out, and a(u) comes from a plain least-squares fit of a straight line in u. A slowly
drifting Ia makes a(u) look closer to 1: that is the wanted prediction there, the trend carries on.

The farm's heater is invisible to us and would look like a large unexplained heat input, so only
samples above the target are used: the farm thermostat is off there.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..climate import StressIndex
from ..config import AgeCurve
from ..timeutil import parse_iso


@dataclass(frozen=True)
class L2Model:
    k0_per_s: float
    k1_per_s: float
    r2: float
    pairs: int

    def rate(self, u: float) -> float:
        return max(0.0, self.k0_per_s + self.k1_per_s * u)

    def lead_c(self, slope_c_per_s: float, u: float, horizon_s: float) -> float:
        """How far the index will have moved after horizon_s at this fan speed, given its recent slope."""
        k = self.rate(u)
        if k * horizon_s < 1e-6:
            return slope_c_per_s * horizon_s
        return slope_c_per_s / k * (1.0 - math.exp(-k * horizon_s))


def _bins(telemetry: list[dict], stress: StressIndex, curve: AgeCurve, c: dict) -> dict[int, tuple[float, float]]:
    """Mean (I, u) of each complete time bin in which every sample is above the target."""
    sample_s, floor = float(c["sample_s"]), float(c["min_fit_error_c"])
    raw: dict[int, list[tuple[float, float] | None]] = {}
    for m in telemetry:
        t, rh, fan, age = m.get("t_air_c"), m.get("rh_pct"), m.get("fan_pct"), m.get("age_days")
        if t is None or rh is None or fan is None or age is None:
            continue
        target = curve.at(age).target_c
        idx, e = stress.error(t, rh, target)
        ok = e >= floor and t >= target + floor
        raw.setdefault(int(parse_iso(m["ts"]) // sample_s), []).append((idx, fan / 100.0) if ok else None)
    return {b: (sum(r[0] for r in rows) / len(rows), sum(r[1] for r in rows) / len(rows))
            for b, rows in raw.items()
            if len(rows) >= c["min_samples_per_bin"] and all(r is not None for r in rows)}


def _triples(bins: dict[int, tuple[float, float]], c: dict) -> list[tuple[float, float, float]]:
    """(previous change of I, next change of I, u) over three consecutive bins with a steady fan."""
    out = []
    for b in sorted(bins):
        if b + 1 in bins and b + 2 in bins:
            (i0, u0), (i1, u1), (i2, u2) = bins[b], bins[b + 1], bins[b + 2]
            if max(u0, u1, u2) - min(u0, u1, u2) <= c["max_fan_change"]:
                out.append((i1 - i0, i2 - i1, (u0 + u1 + u2) / 3))
    return out


def _least_squares(rows: list[tuple[float, float, float]]) -> tuple[float, float] | None:
    """(a0, a1) of  next = (a0 + a1 * u) * previous."""
    s00 = s01 = s11 = r0 = r1 = 0.0
    for prev, nxt, u in rows:
        x0, x1 = prev, prev * u
        s00 += x0 * x0
        s01 += x0 * x1
        s11 += x1 * x1
        r0 += x0 * nxt
        r1 += x1 * nxt
    det = s00 * s11 - s01 * s01
    if det <= 1e-12 * max(s00 * s11, 1e-30):
        return None
    return (r0 * s11 - r1 * s01) / det, (r1 * s00 - r0 * s01) / det


def _residual(row: tuple[float, float, float], a0: float, a1: float) -> float:
    prev, nxt, u = row
    return nxt - (a0 + a1 * u) * prev


def fit_model(telemetry: list[dict], stress: StressIndex, curve: AgeCurve, c: dict) -> L2Model | None:
    """The best model of this log, or None when the log cannot support one: the agent then stays on L1."""
    rows = _triples(_bins(telemetry, stress, curve, c), c)
    if len(rows) < c["min_pairs"]:
        return None
    fans = [r[2] for r in rows]
    if max(fans) - min(fans) < c["min_fan_span"]:
        return None
    first = _least_squares(rows)
    if first is None:
        return None
    # a sudden change of the surroundings (door, lamp) is not the pen's own response
    ranked = sorted(rows, key=lambda r: abs(_residual(r, *first)))
    kept = ranked[:max(c["min_pairs"], int(len(ranked) * (1.0 - c["trim_fraction"])))]
    fitted = _least_squares(kept)
    if fitted is None:
        return None
    a0, a1 = fitted

    total = sum(r[1] ** 2 for r in kept)
    if total <= 0.0:
        return None
    r2 = 1.0 - sum(_residual(r, a0, a1) ** 2 for r in kept) / total
    if r2 < c["min_r2"]:
        return None
    # a(u) must be a decay over the fan speeds actually seen, within the tolerance of drifting surroundings
    limit = c["max_decay_ratio"]
    h = float(c["sample_s"])
    u_low, u_high = min(fans), max(fans)
    a_low, a_high = a0 + a1 * u_low, a0 + a1 * u_high
    if not (0.0 < a_low <= limit and 0.0 < a_high <= limit):
        return None
    k_low, k_high = max(0.0, -math.log(a_low) / h), max(0.0, -math.log(a_high) / h)
    k1 = (k_high - k_low) / (u_high - u_low)
    return L2Model(k0_per_s=k_low - k1 * u_low, k1_per_s=k1, r2=round(r2, 3), pairs=len(kept))
