"""L2 agent: the L1 rules, fed with the felt-temperature error expected a few minutes ahead.

L1 stays in charge of everything else (bands, hysteresis, dwell, cold side, humidity), and takes over
completely whenever the prediction cannot be trusted. The safety controller clamps every command anyway.
"""
from __future__ import annotations

import json
import logging
import sqlite3
from collections import deque
from pathlib import Path
from typing import Callable

from ..climate import StressIndex
from ..config import AgeCurve, AgeTarget, ConfigError
from .l2_model import L2Model, fit_model
from .rules import RuleAgent

log = logging.getLogger(__name__)

TelemetryLoader = Callable[[float, float], list]


def sqlite_loader(path: str, zone: int) -> TelemetryLoader:
    """Reads the edge box's telemetry log, read-only."""
    uri = Path(path).resolve().as_uri() + "?mode=ro"

    def load(start: float, end: float) -> list[dict]:
        db = sqlite3.connect(uri, uri=True)
        try:
            cur = db.execute("SELECT json FROM telemetry WHERE zone=? AND ts>=? AND ts<=? ORDER BY ts", (zone, start, end))
            return [json.loads(r[0]) for r in cur]
        finally:
            db.close()
    return load


class PredictiveAgent(RuleAgent):
    def __init__(self, zone: int, agent_cfg: dict, curve: AgeCurve, stress: StressIndex, ttl_s: float,
                 load_telemetry: TelemetryLoader | None = None):
        super().__init__(zone, agent_cfg, curve, stress, ttl_s)
        self.c = agent_cfg["l2"]
        self.load_telemetry = load_telemetry or (lambda start, end: [])
        self.model: L2Model | None = None
        self.model_at: float | None = None
        self.last_refit: float | None = None
        self.trend: deque[tuple[float, float]] = deque()

    def refit(self, now: float) -> None:
        self.last_refit = now
        try:
            data = self.load_telemetry(now - self.c["fit_window_h"] * 3600.0, now)
            self.model = fit_model(data, self.stress, self.curve, self.c)
        except Exception:   # a broken log must never stop the agent: it only loses the prediction
            log.exception("L2 refit failed")
            self.model = None
        self.model_at = now if self.model else None
        log.info("L2 refit: %s", self.model)

    def step(self, tel: dict, now: float) -> tuple[dict, dict | None]:
        self.LEVEL = RuleAgent.LEVEL
        if self.last_refit is None or now - self.last_refit >= self.c["refit_every_h"] * 3600.0:
            self.refit(now)
        return super().step(tel, now)

    def _slope(self, idx: float, now: float) -> float | None:
        window = float(self.c["trend_window_s"])
        self.trend.append((now, idx))
        while self.trend and now - self.trend[0][0] > window:
            self.trend.popleft()
        if now - self.trend[0][0] < window * 0.5:
            return None
        n = len(self.trend)
        mean_t = sum(p[0] for p in self.trend) / n
        mean_i = sum(p[1] for p in self.trend) / n
        den = sum((p[0] - mean_t) ** 2 for p in self.trend)
        return sum((p[0] - mean_t) * (p[1] - mean_i) for p in self.trend) / den if den > 0 else None

    def _control_error(self, e: float, idx: float, t: float, tel: dict, tgt: AgeTarget, now: float,
                       reasons: list[str], why: list[str]) -> float:
        slope = self._slope(idx, now)
        fresh = (self.model is not None and self.model_at is not None
                 and now - self.model_at <= self.c["max_model_age_h"] * 3600.0)
        problem = ("no valid model" if not fresh else "manual mode" if tel.get("mode") == "MANUAL"
                   else "trend not known yet" if slope is None else None)
        if problem:
            reasons.append("L2_FALLBACK_L1")
            why.append(f"prediction not used ({problem}), rules only")
            return e
        floor = float(self.c["min_fit_error_c"])
        if e < floor or t < tgt.target_c + floor:
            return e                    # the model knows nothing of this side: the farm's heater may be on
        self.LEVEL = "L2-predictive"
        horizon = float(self.c["horizon_s"])
        limit = float(self.c["max_lead_c"])
        lead = max(-limit, min(limit, self.model.lead_c(slope, tel["fan_pct"] / 100.0, horizon)))
        why.append(f"expected error in {horizon / 60:.0f} min {e + lead:+.1f} C")
        return e + lead


def make_agent(zone: int, agent_cfg: dict, curve: AgeCurve, stress: StressIndex, ttl_s: float,
               load_telemetry: TelemetryLoader | None = None) -> RuleAgent:
    level = agent_cfg.get("level", "L1")
    if level == "L1":
        return RuleAgent(zone, agent_cfg, curve, stress, ttl_s)
    if level == "L2":
        return PredictiveAgent(zone, agent_cfg, curve, stress, ttl_s, load_telemetry)
    raise ConfigError(f"agent.level must be L1 or L2, not {level!r}")
