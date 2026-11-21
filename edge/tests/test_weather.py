"""Tomorrow's heat/cold warning (spg/weather.py): Open-Meteo every 3 h, advisory only."""
from datetime import datetime, timezone

import pytest

from spg.runtime.bus import LocalBroker
from spg.runtime.topics import Topics
from spg.weather import WeatherService, parse_forecast

FARM = "zaghouan-01"
TUNIS = 3600


def at(h, m=0, day=21):
    """Epoch of 2026-11-{day} h:m in Tunis (UTC+1)."""
    return datetime(2026, 11, day, h, m, tzinfo=timezone.utc).timestamp() - TUNIS


def answer(tomorrow=(14.0, 36.2), today=(12.0, 22.0)):
    return {"utc_offset_seconds": TUNIS, "timezone": "Africa/Tunis",
            "daily": {"time": ["2026-11-21", "2026-11-22", "2026-11-23"],
                      "temperature_2m_min": [today[0], tomorrow[0], 11.0],
                      "temperature_2m_max": [today[1], tomorrow[1], 20.0]}}


class Net:
    def __init__(self, raw):
        self.raw, self.online, self.calls = raw, True, 0

    def __call__(self, lat, lon):
        self.calls += 1
        assert (lat, lon) == (36.40, 10.14)
        if not self.online:
            raise OSError("no internet")
        return self.raw


class Rig:
    def __init__(self, cfg, raw=None, cache=None):
        self.broker = LocalBroker()
        self.t = Topics(FARM)
        self.reports, self.pushes = [], []
        sub = self.broker.client("bridge")
        sub.subscribe(self.t.weather, lambda _t, m: self.reports.append(m))
        sub.subscribe(self.t.notify, lambda _t, m: self.pushes.append(m))
        self.net = Net(raw or answer())
        self.svc = WeatherService(self.broker.client("edge"), FARM, cfg.farm["weather"], 1, cache, self.net)


def test_config_is_zaghouan_every_3_h(cfg):
    w = cfg.farm["weather"]
    assert (w["latitude"], w["longitude"], w["period_s"]) == (36.40, 10.14, 10800)
    assert (w["heat_max_c"], w["cold_min_c"]) == (35.0, 10.0)


def test_hot_tomorrow_gives_a_heat_advisory(cfg):
    r = Rig(cfg)
    rep = r.svc.step(at(9))
    assert rep["date"] == "2026-11-22" and rep["t_max_c"] == 36.2 and rep["t_min_c"] == 14.0
    assert rep["advisories"] == ["heat"] and "36 °C" in rep["text"] and rep["stale"] is False
    assert r.reports == [rep]


@pytest.mark.parametrize("tomorrow, adv", [((10.0, 18.0), ["cold"]), ((9.5, 35.0), ["heat", "cold"]),
                                           ((10.1, 34.9), [])])
def test_thresholds_are_inclusive(cfg, tomorrow, adv):
    assert Rig(cfg, answer(tomorrow)).svc.step(at(9))["advisories"] == adv


def test_fetches_every_3_h_and_retries_sooner_after_a_failure(cfg):
    r = Rig(cfg)
    r.svc.step(at(9))
    r.svc.step(at(11, 59))
    assert r.net.calls == 1
    r.net.online = False
    r.svc.step(at(12))
    assert r.net.calls == 2
    r.svc.step(at(12, 5))
    assert r.net.calls == 2                          # retry_s later, not every minute
    r.svc.step(at(12, 10))
    assert r.net.calls == 3


def test_no_internet_keeps_the_last_forecast_and_says_its_age(cfg, tmp_path):
    cache = tmp_path / "weather.json"
    r = Rig(cfg, cache=cache)
    r.svc.step(at(9))
    r.net.online = False
    rep = r.svc.step(at(16))
    assert rep["t_max_c"] == 36.2 and rep["fetched_at"] == "2026-11-21T08:00:00Z" and rep["stale"] is True
    # a restart without internet still has it
    r2 = Rig(cfg, cache=cache)
    r2.net.online = False
    rep2 = r2.svc.step(at(17))
    assert rep2["t_max_c"] == 36.2 and rep2["fetched_at"] == "2026-11-21T08:00:00Z"


def test_tomorrow_moves_with_the_local_date(cfg):
    r = Rig(cfg)
    r.svc.step(at(9))
    r.net.online = False
    rep = r.svc.step(at(23, 59, day=21) + 120)        # 00:01 on the 22nd in Tunis
    assert rep["date"] == "2026-11-23" and rep["t_max_c"] == 20.0 and rep["advisories"] == []


def test_push_the_evening_before_once(cfg, tmp_path):
    cache = tmp_path / "w.json"
    r = Rig(cfg, cache=cache)
    r.svc.step(at(9))
    r.svc.step(at(17, 59))
    assert r.pushes == []                            # not before the evening
    r.svc.step(at(18, 0))
    assert len(r.pushes) == 1
    p = r.pushes[0]
    assert p["kind"] == "weather" and p["weather"] == ["heat"] and p["date"] == "2026-11-22"
    assert p["t_max_c"] == 36.2 and p["event_ids"] == [] and "36 °C" in p["body"]
    r.svc.step(at(19))
    r.svc.step(at(21, 30))
    assert len(r.pushes) == 1                        # once per day
    r2 = Rig(cfg, cache=cache)                       # not again after a restart
    r2.svc.step(at(22))
    assert r2.pushes == []


def test_no_push_without_an_advisory(cfg):
    r = Rig(cfg, answer((15.0, 25.0)))
    r.svc.step(at(19))
    assert r.pushes == [] and r.reports[0]["advisories"] == []


def test_nothing_before_the_first_forecast(cfg):
    r = Rig(cfg)
    r.net.online = False
    assert r.svc.step(at(9)) is None and r.reports == []


def test_bad_answers_are_refused():
    with pytest.raises((KeyError, ValueError)):
        parse_forecast({"daily": {"time": [], "temperature_2m_min": [], "temperature_2m_max": []}}, 0)
    with pytest.raises(KeyError):
        parse_forecast({"error": True}, 0)
