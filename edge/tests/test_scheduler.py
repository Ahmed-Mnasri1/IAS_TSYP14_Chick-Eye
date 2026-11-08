"""A vs C trial schedule: half-days, order reversed each day, transitions excluded."""
from datetime import datetime, timedelta, timezone

import pytest

from spg.agent.scheduler import ModeScheduler

TZ = timezone(timedelta(hours=1))      # Africa/Tunis, no DST


def local(y, m, d, h, mi=0) -> float:
    return datetime(y, m, d, h, mi, tzinfo=TZ).timestamp()


CFG = {"enabled": True, "start_date": "2026-11-21", "days": 14, "half_day_start_h": [8, 20],
       "utc_offset_h": 1, "first_mode": "A", "transition_exclude_min": 30}


@pytest.fixture
def s():
    return ModeScheduler.from_config(CFG)


def test_fourteen_days_give_28_half_days_with_order_reversed_daily(s):
    ps = s.periods()
    assert len(ps) == 28
    modes = [p.mode for p in ps]
    for d in range(14):
        day, night = modes[2 * d], modes[2 * d + 1]
        assert day != night                               # both modes every day
        assert day == ("A" if d % 2 == 0 else "C")        # first mode alternates day by day
    assert modes[:6] == ["A", "C", "C", "A", "A", "C"]
    assert modes.count("A") == modes.count("C") == 14     # balanced
    # each mode gets as many daytime as night-time periods
    assert sum(1 for p in ps if p.mode == "A" and p.start_local_h == 8) == 7


def test_periods_are_contiguous_twelve_hours_from_8_and_20_local(s):
    ps = s.periods()
    assert ps[0].start == local(2026, 11, 21, 8)
    assert ps[-1].end == local(2026, 12, 5, 8)
    for a, b in zip(ps, ps[1:]):
        assert a.end == b.start and a.end - a.start == 12 * 3600


def test_mode_at_including_after_midnight(s):
    assert s.mode_at(local(2026, 11, 21, 9)) == "A"
    assert s.mode_at(local(2026, 11, 21, 21)) == "C"
    assert s.mode_at(local(2026, 11, 22, 3)) == "C"       # still day 0's night period
    assert s.mode_at(local(2026, 11, 22, 9)) == "C"       # day 1 starts with C
    assert s.mode_at(local(2026, 11, 22, 21)) == "A"


def test_outside_the_trial_there_is_no_mode(s):
    assert s.mode_at(local(2026, 11, 21, 7, 59)) is None
    assert s.mode_at(local(2026, 12, 5, 8)) is None
    assert s.period_at(local(2026, 11, 20, 12)) is None
    assert not s.in_transition(local(2026, 11, 20, 12))


def test_transition_only_where_the_mode_changes(s):
    ps = s.periods()
    changed = [p.transition_end > p.start for p in ps]
    # first period (from the thermostat), then every boundary where the mode really changes
    assert changed[:6] == [True, True, False, True, False, True]
    assert s.in_transition(local(2026, 11, 21, 8, 10))            # start of the trial
    assert s.in_transition(local(2026, 11, 21, 20, 29))           # A -> C
    assert not s.in_transition(local(2026, 11, 21, 20, 30))
    assert not s.in_transition(local(2026, 11, 22, 8, 10))        # C -> C: nothing to exclude
    assert s.in_transition(local(2026, 11, 22, 20, 5))            # C -> A


def test_label_for_logs(s):
    lab = s.label(local(2026, 11, 21, 20, 10))
    assert lab == {"ac_mode": "C", "ac_period": 1, "ac_transition": True}
    assert s.label(local(2026, 11, 1, 12)) == {"ac_mode": None, "ac_period": None, "ac_transition": False}


def test_disabled_or_missing_config_means_no_trial():
    for cfg in (None, {}, {**CFG, "enabled": False}):
        off = ModeScheduler.from_config(cfg)
        assert not off.enabled and off.periods() == [] and off.mode_at(local(2026, 11, 22, 9)) is None


@pytest.mark.parametrize("bad", [{"first_mode": "B"}, {"half_day_start_h": [8, 19]}, {"days": 0},
                                 {"transition_exclude_min": 720}, {"start_date": "21/11/2026"}])
def test_bad_config_is_rejected(bad):
    with pytest.raises(ValueError):
        ModeScheduler.from_config({**CFG, **bad})


def test_shipped_config_is_valid_and_disabled(cfg):
    s = ModeScheduler.from_config(cfg.agent.get("comparison"))
    assert not s.enabled          # placeholder dates: switched on with the partner (D9)
