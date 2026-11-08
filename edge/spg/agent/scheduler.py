"""A vs C trial schedule (project note, "Règles de la comparaison A contre C"):

  * modes alternate by half-day (two 12 h periods starting at fixed local hours, 08:00 and 20:00);
  * the order is reversed every day, so time of day and weather do not favour one mode:
        day 0: A, C   day 1: C, A   day 2: A, C ...   (each mode gets as many days as nights);
  * the minutes after a real mode change are excluded from the comparison (transition).
    With the daily reversal only every other boundary changes mode (A C | C A | A C ...),
    so only those, and the very first period (from the thermostat), get a transition.

Pure function of time: the edge labels its decisions with it, and the KPIs label each
telemetry sample with it afterwards. Tunisia has used UTC+1 with no DST since 2009, so a fixed
offset is enough (and ports as-is to the ESP32).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

MODES = ("A", "C")


@dataclass(frozen=True)
class Period:
    index: int
    day: int
    mode: str
    start: float           # epoch seconds
    end: float
    transition_end: float  # == start when this period follows the same mode
    start_local_h: int


class ModeScheduler:
    def __init__(self, *, enabled: bool, start_date: date | None = None, days: int = 0,
                 half_day_start_h: tuple[int, int] = (8, 20), utc_offset_h: float = 1.0,
                 first_mode: str = "A", transition_exclude_min: float = 30.0):
        self.enabled = enabled
        self._periods: list[Period] = []
        if not enabled:
            return
        h0, h1 = half_day_start_h
        if not (0 <= h0 < 24 and h1 == h0 + 12):
            raise ValueError("half_day_start_h must be two hours 12 h apart, e.g. [8, 20]")
        if first_mode not in MODES:
            raise ValueError(f"first_mode must be one of {MODES}")
        if days < 1:
            raise ValueError("days must be >= 1")
        if not (0 <= transition_exclude_min < 12 * 60):
            raise ValueError("transition_exclude_min must be in [0, 720)")
        tz = timezone(timedelta(hours=utc_offset_h))
        other = {"A": "C", "C": "A"}
        prev_mode = None
        for d in range(days):
            day0 = datetime.combine(start_date + timedelta(days=d), datetime.min.time(), tz)
            first = first_mode if d % 2 == 0 else other[first_mode]
            for k, mode in enumerate((first, other[first])):
                start = (day0 + timedelta(hours=h0 + 12 * k)).timestamp()
                trans = start + transition_exclude_min * 60 if mode != prev_mode else start
                self._periods.append(Period(len(self._periods), d, mode, start, start + 12 * 3600, trans,
                                            (h0 + 12 * k) % 24))
                prev_mode = mode

    @classmethod
    def from_config(cls, cfg: dict | None) -> "ModeScheduler":
        if not cfg or not cfg.get("enabled"):
            return cls(enabled=False)
        try:
            start = date.fromisoformat(str(cfg["start_date"]))
        except ValueError as exc:
            raise ValueError(f"start_date must be YYYY-MM-DD: {exc}") from exc
        return cls(enabled=True, start_date=start, days=int(cfg["days"]),
                   half_day_start_h=tuple(cfg.get("half_day_start_h", (8, 20))),
                   utc_offset_h=float(cfg.get("utc_offset_h", 1)), first_mode=cfg.get("first_mode", "A"),
                   transition_exclude_min=float(cfg.get("transition_exclude_min", 30)))

    def periods(self) -> list[Period]:
        return list(self._periods)

    def period_at(self, ts: float) -> Period | None:
        if not self._periods or ts < self._periods[0].start or ts >= self._periods[-1].end:
            return None
        return self._periods[int((ts - self._periods[0].start) // (12 * 3600))]

    def mode_at(self, ts: float) -> str | None:
        p = self.period_at(ts)
        return p.mode if p else None

    def in_transition(self, ts: float) -> bool:
        p = self.period_at(ts)
        return p is not None and ts < p.transition_end

    def label(self, ts: float) -> dict:
        p = self.period_at(ts)
        return {"ac_mode": p.mode if p else None, "ac_period": p.index if p else None,
                "ac_transition": p is not None and ts < p.transition_end}
