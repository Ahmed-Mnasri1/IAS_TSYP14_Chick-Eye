import copy

import pytest

from spg.climate import StressIndex, abs_humidity, rh_from_abs, wet_bulb_stull
from spg.config import AgeCurve, ConfigError


def test_psychrometrics_roundtrip():
    for t, rh in [(10, 80), (25, 60), (35, 30)]:
        assert rh_from_abs(t, abs_humidity(t, rh)) == pytest.approx(rh, abs=0.01)


def test_wet_bulb_reference_value():
    # Stull (2011) reference: 20 C, 50 % RH -> Twb ~ 13.7 C
    assert wet_bulb_stull(20, 50) == pytest.approx(13.7, abs=0.1)


def test_rh_adjusted_index_humid_air_feels_hotter(stress):
    _, e_ref = stress.error(25, 60, 25)
    _, e_humid = stress.error(25, 80, 25)
    assert e_ref == pytest.approx(0)
    assert e_humid == pytest.approx(0.22 * 20)


def test_dry_air_not_counted_as_cold_by_default(stress):
    _, e_dry = stress.error(25, 30, 25)
    assert e_dry == pytest.approx(0)


def test_dry_air_correction_can_be_enabled(cfg):
    c = copy.deepcopy(cfg.agent["stress_index"])
    c["rh_adjusted"]["apply_when_dry"] = True
    s = StressIndex(c, 60)
    assert s.error(25, 30, 25)[1] < -5


def test_thi_error_is_in_degc_equivalent(cfg):
    s = StressIndex({"method": "thi_broiler"}, 60)
    assert s.error(26, 60, 25)[1] == pytest.approx(1.0, abs=0.05)
    # THI is far less sensitive to RH than Aviagen's correction (~0.4 vs ~4.4 C-eq for 60->80 %)
    assert 0.3 < s.error(25, 80, 25)[1] < 1.0


def test_age_curve_interpolates_and_holds(cfg):
    c = cfg.age_curve
    a, b = c.at(0), c.at(3)
    mid = c.at(1.5)
    assert mid.target_c == pytest.approx((a.target_c + b.target_c) / 2)
    assert c.at(100).target_c == c.at(42).target_c
    assert c.at(-1).target_c == a.target_c


def test_age_curve_rejects_bad_config():
    good = {"day": 0, "target_c": 30, "band_low_c": 1, "band_high_c": 1, "rh_min": 60, "rh_max": 70,
            "min_vent_pct": 5, "max_fan_pct": 30}
    with pytest.raises(ConfigError):
        AgeCurve([good, {**good, "day": 0}], 60)                      # duplicate day
    with pytest.raises(ConfigError):
        AgeCurve([{**good, "min_vent_pct": 50}], 60)                  # min > max
    with pytest.raises(ConfigError):
        AgeCurve([{k: v for k, v in good.items() if k != "rh_max"}], 60)
