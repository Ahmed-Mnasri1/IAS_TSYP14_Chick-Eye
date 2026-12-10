"""Weather warning for tomorrow: advisory only.

Every `period_s` (3 h) the edge asks Open-Meteo (free, no API key) for the daily min/max at the
farm. If tomorrow's max reaches `heat_max_c` or its min falls to `cold_min_c`, the report carries an
advisory, and once per day, from `evening_hour` (local time) the evening before, a push goes to the
farmers through the bridge (farm/{id}/notify, kind "weather").

Nothing here touches the agent, the commands or the ESP32: it only informs the farmer.

No internet: the last forecast is kept (memory and a JSON cache on disk, so a restart keeps it too),
republished with its age (`fetched_at`, `stale`). Tomorrow is computed again from the cached days, so
yesterday's forecast still answers for tomorrow when it covers it.

Published, retained, on farm/{id}/weather (and mirrored by the bridge to farms/{id}/weather/current):
    {ts, source, lat, lon, fetched_at, stale, date, t_min_c, t_max_c, advisories: [heat|cold],
     heat_max_c, cold_min_c, text}
"""
from __future__ import annotations

import json
import logging
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from .runtime.bus import Bus
from .runtime.topics import Topics
from .timeutil import iso

log = logging.getLogger("spg.weather")

OPEN_METEO = "https://api.open-meteo.com/v1/forecast"


def fetch_open_meteo(lat: float, lon: float, timeout_s: float = 20.0) -> dict:
    """The raw Open-Meteo answer: daily min/max for 3 days, in the farm's own time zone."""
    q = urllib.parse.urlencode({
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 3,
        "daily": "temperature_2m_max,temperature_2m_min",
    })
    req = urllib.request.Request(f"{OPEN_METEO}?{q}", headers={"User-Agent": "spg-edge/1.0"})
    with urllib.request.urlopen(req, timeout=timeout_s) as r:
        return json.loads(r.read().decode("utf-8"))


def parse_forecast(raw: dict, fetched_at: float) -> dict:
    """Keeps what the advisory needs: {fetched_at, utc_offset_s, days: {YYYY-MM-DD: [min, max]}}."""
    d = raw["daily"]
    days = {}
    for day, lo, hi in zip(d["time"], d["temperature_2m_min"], d["temperature_2m_max"]):
        if lo is not None and hi is not None:
            days[str(day)] = [float(lo), float(hi)]
    if not days:
        raise ValueError("Open-Meteo answer without daily min/max")
    return {"fetched_at": fetched_at, "utc_offset_s": int(raw.get("utc_offset_seconds", 0)), "days": days}


class WeatherService:
    def __init__(self, bus: Bus, farm_id: str, cfg: dict, zone: int = 1, cache_path: str | Path | None = None,
                 fetch: Callable[[float, float], dict] | None = None):
        self.bus, self.zone = bus, zone
        self.t = Topics(farm_id)
        self.lat, self.lon = float(cfg["latitude"]), float(cfg["longitude"])
        self.period = float(cfg["period_s"])
        self.retry = float(cfg.get("retry_s", 600))
        self.heat = float(cfg["heat_max_c"])
        self.cold = float(cfg["cold_min_c"])
        self.evening = int(cfg["evening_hour"])
        self.stale_after = float(cfg.get("stale_after_s", 2 * self.period))
        self.fetch = fetch or fetch_open_meteo
        self.cache = Path(cache_path) if cache_path else None
        self.forecast: dict | None = None
        self.notified_for: str | None = None
        self.next_fetch = -1e18
        self._load()

    # ------------------------------------------------------------------ cache
    def _load(self) -> None:
        if not self.cache or not self.cache.exists():
            return
        try:
            data = json.loads(self.cache.read_text(encoding="utf-8"))
            self.forecast = data.get("forecast")
            self.notified_for = data.get("notified_for")
        except (OSError, ValueError) as exc:
            log.warning("weather cache unreadable (%s): starting without it", exc)

    def _save(self) -> None:
        if not self.cache:
            return
        try:
            self.cache.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache.with_suffix(".tmp")
            tmp.write_text(json.dumps({"forecast": self.forecast, "notified_for": self.notified_for}), encoding="utf-8")
            tmp.replace(self.cache)
        except OSError as exc:
            log.warning("weather cache not written: %s", exc)

    # ------------------------------------------------------------------ report
    def _local(self, now: float) -> datetime:
        off = (self.forecast or {}).get("utc_offset_s", 0)
        return datetime.fromtimestamp(now, tz=timezone(timedelta(seconds=off)))

    def outside_now(self, now: float) -> float | None:
        """The air outside at this hour from today's forecast min/max (the time-to-danger twin's input)."""
        f = self.forecast
        if not f:
            return None
        local = self._local(now)
        lo_hi = f["days"].get(local.date().isoformat())
        if not lo_hi or None in lo_hi:
            return None
        from .agent.outlook import outside_from_forecast

        return outside_from_forecast(lo_hi[0], lo_hi[1], local.hour + local.minute / 60.0)

    def report(self, now: float) -> dict | None:
        """Tomorrow's forecast and advisory, from the last forecast (None before the first one)."""
        f = self.forecast
        if not f:
            return None
        tomorrow = (self._local(now).date() + timedelta(days=1)).isoformat()
        lo_hi = f["days"].get(tomorrow)
        lo, hi = (lo_hi if lo_hi else (None, None))
        adv = []
        if hi is not None and hi >= self.heat:
            adv.append("heat")
        if lo is not None and lo <= self.cold:
            adv.append("cold")
        return {
            "ts": iso(now), "zone": self.zone, "source": "open-meteo", "lat": self.lat, "lon": self.lon,
            "fetched_at": iso(f["fetched_at"]), "stale": now - f["fetched_at"] > self.stale_after,
            "date": tomorrow, "t_min_c": None if lo is None else round(lo, 1),
            "t_max_c": None if hi is None else round(hi, 1),
            "advisories": adv, "heat_max_c": self.heat, "cold_min_c": self.cold,
            "text": self.text(adv, lo, hi),
        }

    def text(self, adv: list[str], lo: float | None, hi: float | None) -> str:
        parts = []
        if "heat" in adv:
            parts.append(f"Tomorrow up to {hi:.0f} °C: heat risk. Check the fan and keep the drinkers full "
                         "early in the day.")
        if "cold" in adv:
            parts.append(f"Tomorrow down to {lo:.0f} °C: cold night. Check the farm heater and close the "
                         "draughts this evening.")
        return " ".join(parts) if parts else "No heat or cold warning for tomorrow."

    # ------------------------------------------------------------------ one step
    def step(self, now: float) -> dict | None:
        """Fetches and publishes when due (every period, or retry_s after a failure); checks the
        evening push at every call. Returns the report when one was published."""
        published = None
        if now >= self.next_fetch:
            try:
                self.forecast = parse_forecast(self.fetch(self.lat, self.lon), now)
                self.next_fetch = now + self.period
                self._save()
            except Exception as exc:     # no internet, DNS, bad answer: keep the last forecast
                log.warning("weather fetch failed (%s): keeping the forecast of %s", exc,
                            iso(self.forecast["fetched_at"]) if self.forecast else "never")
                self.next_fetch = now + min(self.retry, self.period)
            published = self.report(now)
            if published is not None:
                self.bus.publish(self.t.weather, published, qos=1, retain=True)
        rep = published or self.report(now)
        if rep is not None:
            self._maybe_notify(rep, now)
        return published

    def _maybe_notify(self, rep: dict, now: float) -> None:
        if not rep["advisories"] or self.notified_for == rep["date"]:
            return
        if self._local(now).hour < self.evening:
            return
        self.bus.publish(self.t.notify, {
            "ts": iso(now), "kind": "weather", "priority": "medium", "zone": self.zone,
            "event_ids": [], "types": [], "weather": rep["advisories"],
            "t_min_c": rep["t_min_c"], "t_max_c": rep["t_max_c"], "date": rep["date"],
            "title": "Weather warning for tomorrow", "body": rep["text"],
        }, qos=1)
        self.notified_for = rep["date"]
        self._save()

    def run_forever(self, tick_s: float = 60.0) -> None:
        while True:
            try:
                self.step(time.time())
            except Exception:          # never let the weather take the edge down
                log.exception("weather step failed")
            time.sleep(tick_s)
