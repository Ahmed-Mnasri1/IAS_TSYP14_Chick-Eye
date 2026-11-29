"""Tests for cv-feasibility/scripts/twin_forecast.py alert scoring (no data needed)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")
np = pytest.importorskip("numpy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from twin_forecast import _score_alerts  # noqa: E402


def table(onset=60, horizon=15, n=120):
    y = [1 if onset - horizon <= m < onset else 0 for m in range(n)]
    return pd.DataFrame({"bird": "red", "minute": range(n), "y": y, "day": 0})


def test_alert_before_onset_is_true_and_catches_it():
    t = table()
    p = np.zeros(120)
    p[50] = 0.9
    r = _score_alerts(t, p, 0.5, 15)
    assert (r["true_alerts"], r["false_alerts"], r["caught"], r["onsets"]) == (1, 0, 1, 1)
    assert r["leads"] == [10]


def test_always_on_model_pays_a_reminder_every_horizon():
    r = _score_alerts(table(), np.ones(120), 0.5, 15)
    assert r["true_alerts"] + r["false_alerts"] == 8           # minutes 0, 15, ..., 105
    assert r["false_alerts"] >= 6


def test_alert_after_onset_does_not_count():
    p = np.zeros(120)
    p[61] = 0.9
    r = _score_alerts(table(), p, 0.5, 15)
    assert r["caught"] == 0 and r["false_alerts"] == 1
