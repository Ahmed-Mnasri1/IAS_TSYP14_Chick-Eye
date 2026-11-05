"""Time helpers. Internally all times are float seconds since the Unix epoch (UTC)."""
from __future__ import annotations

from datetime import date, datetime, timezone

DAY_S = 86400.0


def iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_iso(s: str | None) -> float | None:
    if s is None:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def epoch_of(d: str | date) -> float:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()


def age_days(placement_ts: float, now: float) -> float:
    return max(0.0, (now - placement_ts) / DAY_S)
