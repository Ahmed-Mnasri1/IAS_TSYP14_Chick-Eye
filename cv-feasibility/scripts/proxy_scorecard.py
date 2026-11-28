"""20-Point Quantified Proxy Scorecard Engine.

Computes verifiable engineering proxy metrics replacing unprovable long-term
mortality claims for the IEEE TSYP14 Industry Applications Society (IAS) Challenge:
  1. MTTD (Mean Time to Detect): Seconds from anomaly onset to system alert (< 120s).
  2. CRT (Climate Recovery Time): Time from actuation to flock re-dispersion (< 8 min).
  3. TDH (Thermal Discomfort Hours): Integrated degree-hours outside comfort envelope.
  4. Energy Optimization (%): fan kWh of variable speed vs a single-speed fan moving the same air.

Every verdict in the report is computed from the data; a metric without data reads NOT MEASURED.
There is no invented baseline: TDH reduction needs a measured baseline series. The full
controller-vs-controller comparisons live in experiments/ (E1-E6, experiments/SCORECARD.md).

Innovation 5 in PoultryMind AI / SPG 2.0 blueprint (newideas.md).
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional


@dataclass
class ScorecardResult:
    mttd_s: Optional[float]
    pct_alerts_under_2min: Optional[float]
    mean_crt_s: Optional[float]
    crt_target_met_pct: Optional[float]
    total_tdh_hours: float
    baseline_tdh_hours: Optional[float]
    tdh_reduction_pct: Optional[float]
    fan_energy_kwh: float
    bang_bang_energy_kwh: float
    energy_savings_pct: float
    total_samples: int
    duration_hours: float


def _ts(v: Any) -> Optional[float]:
    """Epoch seconds from a number or an ISO-8601 string ('...Z' accepted). The previous
    version read every ISO string as 0.0, which made every latency 0 s."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


class ProxyScorecard:
    """Computes the 20-Point Quantified Scorecard metrics."""

    AFFINITY_EXPONENT = 2.8

    def __init__(
        self,
        mttd_target_s: float = 120.0,
        crt_target_s: float = 480.0,
        fan_rated_power_kw: float = 0.75,     # Typical 750W tunnel ventilation fan
    ) -> None:
        self.mttd_target_s = mttd_target_s
        self.crt_target_s = crt_target_s
        self.fan_rated_power_kw = fan_rated_power_kw

    def evaluate(
        self,
        telemetry: list[dict[str, Any]],
        events: list[dict[str, Any]],
        crt_records: list[float],
        sample_period_s: float = 10.0,
        esi_series: Optional[list[float]] = None,
        baseline_esi_series: Optional[list[float]] = None,
    ) -> ScorecardResult:
        """Evaluates telemetry, events, and recovery logs.

        Args:
            telemetry: list of telemetry dicts with "fan_pct"
            events: list of events with onset and alert timestamps (epoch seconds or ISO strings)
            crt_records: list of CRT recovery times in seconds
            sample_period_s: seconds between telemetry readings
            esi_series: Effective Stress Index values of the run being scored
            baseline_esi_series: ESI values of a MEASURED baseline run (same weather), if any
        """
        n_samples = len(telemetry)
        duration_hours = (n_samples * sample_period_s) / 3600.0 if n_samples > 0 else 0.0
        dt_h = sample_period_s / 3600.0

        # 1. MTTD (Mean Time to Detect)
        detection_latencies = []
        for e in events:
            t0 = _ts(e["onset_at"] if e.get("onset_at") is not None else e.get("detected_at"))
            t1 = _ts(e.get("alerted_at"))
            if t0 is not None and t1 is not None:
                detection_latencies.append(max(0.0, t1 - t0))
        mean_mttd = round(statistics.fmean(detection_latencies), 1) if detection_latencies else None
        pct_under_2m = (
            round(100.0 * sum(1 for x in detection_latencies if x <= self.mttd_target_s) / len(detection_latencies), 1)
            if detection_latencies else None
        )

        # 2. CRT (Climate Recovery Time)
        valid_crts = [c for c in crt_records if c is not None and c > 0]
        mean_crt = round(statistics.fmean(valid_crts), 1) if valid_crts else None
        crt_met_pct = (
            round(100.0 * sum(1 for c in valid_crts if c <= self.crt_target_s) / len(valid_crts), 1)
            if valid_crts else None
        )

        # 3. TDH (Thermal Discomfort Hours), no invented baseline
        comfort_thresh = 0.25
        tdh_smart = sum(max(0.0, s - comfort_thresh) * dt_h for s in esi_series) if esi_series else 0.0
        tdh_baseline = (sum(max(0.0, s - comfort_thresh) * dt_h for s in baseline_esi_series)
                        if baseline_esi_series else None)
        tdh_reduction = (round(100.0 * (tdh_baseline - tdh_smart) / tdh_baseline, 1)
                         if tdh_baseline else None)

        # 4. Energy: variable speed vs a single-speed fan delivering the SAME mean airflow by
        # switching on/off (duty = fan_pct). Affinity law P = P_rated * speed^2.8 for the PWM fan,
        # P_rated * duty for the on/off fan. (The previous version compared against "100 % whenever
        # the PWM fan runs", crediting the PWM fan with air it never moved.)
        fan_kwh_smart = 0.0
        fan_kwh_bang_bang = 0.0
        for t in telemetry:
            ratio = max(0.0, min(100.0, float(t.get("fan_pct", 0.0)))) / 100.0
            fan_kwh_smart += self.fan_rated_power_kw * (ratio ** self.AFFINITY_EXPONENT) * dt_h
            fan_kwh_bang_bang += self.fan_rated_power_kw * ratio * dt_h
        energy_savings = (round(100.0 * (fan_kwh_bang_bang - fan_kwh_smart) / fan_kwh_bang_bang, 1)
                          if fan_kwh_bang_bang > 0 else 0.0)

        return ScorecardResult(
            mttd_s=mean_mttd,
            pct_alerts_under_2min=pct_under_2m,
            mean_crt_s=mean_crt,
            crt_target_met_pct=crt_met_pct,
            total_tdh_hours=round(tdh_smart, 2),
            baseline_tdh_hours=None if tdh_baseline is None else round(tdh_baseline, 2),
            tdh_reduction_pct=tdh_reduction,
            fan_energy_kwh=round(fan_kwh_smart, 2),
            bang_bang_energy_kwh=round(fan_kwh_bang_bang, 2),
            energy_savings_pct=energy_savings,
            total_samples=n_samples,
            duration_hours=round(duration_hours, 2),
        )

    def generate_markdown_report(self, res: ScorecardResult) -> str:
        """Jury-ready table. Verdicts are computed from the numbers."""
        def verdict(value, ok) -> str:
            if value is None:
                return "NOT MEASURED"
            return "PASS" if ok(value) else "FAIL"

        def fmt(v, unit=""):
            return "n/a" if v is None else f"{v}{unit}"

        tdh_v = verdict(res.tdh_reduction_pct, lambda v: v > 0.0)
        if res.tdh_reduction_pct is not None:
            tdh_v += f" ({res.tdh_reduction_pct:+.1f} %)"
        rows = [
            ("MTTD (Mean Time to Detect)", fmt(res.mttd_s, " s"),
             f"<= {self.mttd_target_s:.0f} s (manual rounds: 2-6 h)",
             verdict(res.mttd_s, lambda v: v <= self.mttd_target_s)),
            ("Alerts delivered < 2 min", fmt(res.pct_alerts_under_2min, " %"), ">= 90 %",
             verdict(res.pct_alerts_under_2min, lambda v: v >= 90.0)),
            ("CRT (Climate Recovery Time)", fmt(res.mean_crt_s, " s"), f"<= {self.crt_target_s:.0f} s",
             verdict(res.mean_crt_s, lambda v: v <= self.crt_target_s)),
            ("Recoveries within CRT target", fmt(res.crt_target_met_pct, " %"), ">= 95 %",
             verdict(res.crt_target_met_pct, lambda v: v >= 95.0)),
            ("TDH (Thermal Discomfort Hours)", f"{res.total_tdh_hours} h",
             f"baseline {fmt(res.baseline_tdh_hours, ' h')}", tdh_v),
            ("Fan energy vs equal-airflow on/off", f"{res.fan_energy_kwh} kWh",
             f"{res.bang_bang_energy_kwh} kWh on/off",
             verdict(res.energy_savings_pct, lambda v: v > 0.0) + f" (-{res.energy_savings_pct} %)"),
        ]
        lines = [
            "# PoultryMind AI: 20-Point Quantified Proxy Scorecard",
            "",
            f"> {res.total_samples} samples, {res.duration_hours} h. Verdicts are computed, not asserted.",
            "",
            "| Engineering proxy metric | Measured | Target / baseline | Verdict |",
            "|---|---|---|:---:|",
        ]
        lines += [f"| **{a}** | `{b}` | {c} | {d} |" for a, b, c, d in rows]
        lines += [
            "",
            "- No medical claim: the metrics are latency, microclimate recovery and electrical energy.",
            "- Energy uses the fan affinity law (exponent 2.8) against a single-speed fan moving the same air.",
        ]
        return "\n".join(lines)
