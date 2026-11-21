"""Unit tests for Behavioral Psychrometrics, Closed-Loop Verification, and Proxy Scorecard.

Tests the innovations from PoultryMind AI / SPG 2.0 (newideas.md).
"""
from __future__ import annotations

import sys
from pathlib import Path
import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(ROOT_DIR))

from behavioral_psychrometrics import (
    BehavioralPsychrometrics,
    PsychrometricResult,
)
from closed_loop_verification import (
    ClosedLoopVerifier,
    VerificationStatus,
)
from proxy_scorecard import (
    ProxyScorecard,
    ScorecardResult,
)


# ---------------------------------------------------------------------------
# 1. Behavioral Psychrometrics Tests
# ---------------------------------------------------------------------------

def test_thi_calculation_comfort_and_heat_stress():
    bp = BehavioralPsychrometrics()

    # Moderate conditions (22 deg C, 50% RH)
    thi_comfort = bp.calculate_thi(22.0, 50.0)
    assert 65.0 < thi_comfort < 72.0

    # Acute heat conditions (35 deg C, 80% RH)
    thi_heat = bp.calculate_thi(35.0, 80.0)
    assert thi_heat > 85.0


def test_effective_stress_index_behavioral_penalty():
    bp = BehavioralPsychrometrics(alpha_sensor=0.5, beta_panting=0.3, gamma_huddling=0.1, delta_dispersion=0.1)

    # Moderate temperature (25 deg C, 50% RH) without behavioral anomalies
    res_calm = bp.evaluate(t_air_c=25.0, rh_pct=50.0, panting_score=0.0, at_walls_ratio=0.1)
    assert res_calm.category == "COMFORT"

    # Same moderate temperature, but birds are panting heavily (0.9) and fleeing to walls (0.8)
    res_stressed = bp.evaluate(t_air_c=25.0, rh_pct=50.0, panting_score=0.9, at_walls_ratio=0.8)
    assert res_stressed.esi > res_calm.esi
    assert res_stressed.behavioral_penalty > 0.25
    assert res_stressed.category in ("ALERT", "DANGER", "EMERGENCY")

    # Acute heat conditions (35 deg C, 75% RH) with heavy panting pushes into EMERGENCY
    res_emergency = bp.evaluate(t_air_c=35.0, rh_pct=75.0, panting_score=0.9, at_walls_ratio=0.8)
    assert res_emergency.category in ("DANGER", "EMERGENCY")


def test_tdh_accumulation():
    # 4 readings at 10s intervals: ESI values [0.1, 0.4, 0.5, 0.6] with threshold 0.25
    # Excess: [0, 0.15, 0.25, 0.35] = sum 0.75 * (10 / 3600) hours = 0.00208 hours
    esi_series = [0.1, 0.4, 0.5, 0.6]
    tdh = BehavioralPsychrometrics.calculate_tdh(esi_series, sample_period_s=10.0, comfort_threshold=0.25)
    assert 0.001 < tdh < 0.003


# ---------------------------------------------------------------------------
# 2. Closed-Loop Verification Protocol Tests
# ---------------------------------------------------------------------------

def test_closed_loop_recovery_happy_path():
    verifier = ClosedLoopVerifier(crt_target_s=480.0, max_timeout_s=600.0, consecutive_confirmations=2)
    t0 = 1000.0

    # Actuation engagement at t0
    event = verifier.on_actuation(
        action_id="act_001",
        stage_from=1,
        stage_to=3,
        timestamp=t0,
        trigger_reason="PANTING_BURST",
        target_metric="esi",
        recovery_threshold=0.25,
    )
    assert event.status == VerificationStatus.MONITORING

    # Step 1: Still distressed at t0 + 100s
    out1 = verifier.update({"esi": 0.55}, timestamp=t0 + 100.0)
    assert out1 is None
    assert verifier.active_event.status == VerificationStatus.MONITORING

    # Step 2: First comfortable reading at t0 + 200s (below threshold 0.25)
    out2 = verifier.update({"esi": 0.20}, timestamp=t0 + 200.0)
    assert out2 is None  # Needs 2 consecutive confirmations

    # Step 3: Second consecutive comfortable reading at t0 + 210s
    out3 = verifier.update({"esi": 0.18}, timestamp=t0 + 210.0)
    assert out3 is not None
    assert out3["type"] == "closed_loop_recovery_confirmed"
    assert out3["crt_s"] == 210.0
    assert out3["within_target"] is True
    assert verifier.active_event is None  # Completed

    # Verify history stats
    stats = verifier.get_summary_statistics()
    assert stats["total_actuations"] == 1
    assert stats["verified_recoveries"] == 1
    assert stats["failed_recoveries"] == 0
    assert stats["recovery_success_rate_pct"] == 100.0
    assert stats["mean_crt_s"] == 210.0


def test_closed_loop_timeout_failure_escalation():
    verifier = ClosedLoopVerifier(crt_target_s=480.0, max_timeout_s=600.0, consecutive_confirmations=2)
    t0 = 2000.0

    verifier.on_actuation(
        action_id="act_002",
        stage_from=1,
        stage_to=3,
        timestamp=t0,
        target_metric="esi",
        recovery_threshold=0.25,
    )

    # Step at t0 + 300s: still distressed
    verifier.update({"esi": 0.65}, timestamp=t0 + 300.0)

    # Step at t0 + 601s: exceeds max_timeout_s (600s)
    alert = verifier.update({"esi": 0.60}, timestamp=t0 + 601.0)
    assert alert is not None
    assert alert["type"] == "actuator_mechanical_failure_or_power_loss"
    assert alert["severity"] == "CRITICAL"
    assert alert["elapsed_s"] == 601.0

    # Verify stats
    stats = verifier.get_summary_statistics()
    assert stats["total_actuations"] == 1
    assert stats["verified_recoveries"] == 0
    assert stats["failed_recoveries"] == 1
    assert stats["recovery_success_rate_pct"] == 0.0


# ---------------------------------------------------------------------------
# 3. 20-Point Proxy Scorecard Tests
# ---------------------------------------------------------------------------

def test_proxy_scorecard_evaluation():
    scorecard = ProxyScorecard(mttd_target_s=120.0, crt_target_s=480.0)

    # 360 telemetry samples at 10s period (1.0 hour)
    # Stage 2 fan: fan_pct = 60.0
    telemetry = [{"fan_pct": 60.0} for _ in range(360)]

    # 1 event: detected at t=100.0, alerted at t=145.0 (latency = 45s < 120s)
    events = [{"onset_at": 100.0, "alerted_at": 145.0, "type": "heat_stress"}]

    # 2 CRT recovery events: 240s and 300s
    crts = [240.0, 300.0]

    # ESI values
    esi_series = [0.30] * 360
    baseline_esi = [0.45] * 360

    result = scorecard.evaluate(
        telemetry=telemetry,
        events=events,
        crt_records=crts,
        sample_period_s=10.0,
        esi_series=esi_series,
        baseline_esi_series=baseline_esi,
    )

    assert result.mttd_s == 45.0
    assert result.pct_alerts_under_2min == 100.0
    assert result.mean_crt_s == 270.0
    assert result.crt_target_met_pct == 100.0
    assert result.energy_savings_pct > 60.0   # (60% speed uses ~23% power -> >60% savings vs bang-bang)
    assert result.tdh_reduction_pct > 0.0

    report = scorecard.generate_markdown_report(result)
    assert "20-Point Quantified Proxy Scorecard" in report
    assert "MTTD" in report
    assert "CRT" in report
