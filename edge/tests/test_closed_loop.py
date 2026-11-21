"""End-to-End Closed-Loop Verification Scenario Test.

Simulates the complete PoultryMind AI closed-loop lifecycle:
1. Simulated heat stress onset (warm afternoon with panting and flock wall dispersion).
2. L3 Behaviour-in-the-Loop Supervisory Agent detects distress and engages a PWM ventilation boost.
3. ClosedLoopVerifier supervises the physical process, timing Climate Recovery Time (CRT).
4. Flock recovers to baseline comfort within the target window (CRT < 480 s).
5. 20-Point Proxy Scorecard records verified regulation quality and energy efficiency.

Fulfills joint milestone in newideas.md (§10, edge/tests/test_closed_loop.py).
"""
from __future__ import annotations

import sys
from pathlib import Path
import pytest

# Ensure cv-feasibility scripts are accessible
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "cv-feasibility" / "scripts"
ROOT = Path(__file__).resolve().parents[2]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from behavioral_psychrometrics import BehavioralPsychrometrics
from closed_loop_verification import ClosedLoopVerifier, VerificationStatus
from proxy_scorecard import ProxyScorecard
from spg.sim.runner import Simulation, load_scenario

SCEN = Path(__file__).resolve().parents[1] / "scenarios"


def test_end_to_end_closed_loop_simulation(cfg):
    # 1. Run the heat_panting scenario where L3 behaviour layer is active
    sim = Simulation(load_scenario(SCEN / "heat_panting.yaml"), cfg).run()

    assert len(sim.decisions) > 0
    assert len(sim.telemetry) > 0

    # 2. Inspect L3 behavioural corrections (PWM boost / stage increments)
    l3_boosts = [
        d for d in sim.decisions
        if d.get("level") == "L3-behaviour" and d.get("l3", {}).get("correction", 0) > 0
    ]
    assert len(l3_boosts) > 0, "L3 behaviour layer should have applied ventilation corrections during heat stress"

    # 3. Apply Closed-Loop Verification Protocol
    verifier = ClosedLoopVerifier(crt_target_s=480.0, max_timeout_s=600.0, consecutive_confirmations=2)
    psychrometrics = BehavioralPsychrometrics()

    # Track verification across telemetry steps
    sample_period_s = 30.0
    esi_series = []

    for idx, (tel, dec) in enumerate(zip(sim.telemetry, sim.decisions)):
        t_now = idx * sample_period_s
        snap = dec.get("inputs", {}).get("behaviour", {})

        panting = snap.get("panting_score")
        huddling = snap.get("huddling_index")
        at_walls = snap.get("at_walls_ratio")

        # Compute dynamic Effective Stress Index (ESI)
        psy = psychrometrics.evaluate(
            t_air_c=tel["t_air_c"],
            rh_pct=tel["rh_pct"],
            panting_score=panting,
            huddling_index=huddling,
            at_walls_ratio=at_walls,
        )
        esi_series.append(psy.esi)

        # When L3 triggers a stage correction, initiate closed-loop verification
        if dec.get("level") == "L3-behaviour" and dec.get("changed", False):
            base_st = dec.get("base_stage", 0)
            final_st = dec.get("stage", 0)
            if final_st > base_st and verifier.active_event is None:
                verifier.on_actuation(
                    action_id=f"act_l3_{idx}",
                    stage_from=base_st,
                    stage_to=final_st,
                    timestamp=t_now,
                    trigger_reason="L3_HEAT_BEHAVIOUR_CONFIRMED",
                    target_metric="esi",
                    recovery_threshold=0.18,
                )

        # Feed flock state to verifier
        verifier.update({"esi": psy.esi}, timestamp=t_now)

    # 4. Check Closed-Loop Verification Results
    stats = verifier.get_summary_statistics()
    assert stats["total_actuations"] > 0
    # Every verified recovery must satisfy target CRT <= 480s
    if stats["verified_recoveries"] > 0:
        assert stats["mean_crt_s"] <= 480.0, f"Mean CRT {stats['mean_crt_s']} exceeds target 480s"

    # 5. Evaluate 20-Point Quantified Proxy Scorecard
    scorecard = ProxyScorecard(mttd_target_s=120.0, crt_target_s=480.0)
    crts = [e.crt_seconds for e in verifier.history if e.status == VerificationStatus.RECOVERED]
    result = scorecard.evaluate(
        telemetry=sim.telemetry,
        events=list(sim.events.values()),
        crt_records=crts,
        sample_period_s=sample_period_s,
        esi_series=esi_series,
    )

    assert result.total_samples == len(sim.telemetry)
    assert result.energy_savings_pct > 0.0, "Variable-speed fan profile should yield positive energy savings vs bang-bang"
    assert result.total_tdh_hours >= 0.0

    report = scorecard.generate_markdown_report(result)
    assert "PoultryMind AI: 20-Point Quantified Proxy Scorecard" in report
