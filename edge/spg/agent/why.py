"""The "Why?" of each fan decision, in figures the app can put into one short sentence.

Read-only: it looks at the decision the agent already made (and at the agent's thresholds for the
current age) and never changes the decision, the command or the agent. The app builds the sentence
in the farmer's language from these fields, for example (French for the idea):
    "60 % car ressenti 29.4 °C > max de la bande 27.1 °C (âge 12 j)".

Fields (all figures rounded for display):
    rule          the one rule that explains the output, from the decision's reasons (RULES below)
    t_air_c       air temperature;  felt_c: felt temperature (what the stages act on)
    rh_pct, rh_max_pct
    band_c        [low, high] of the age band;  age_days
    prev_stage, stage, fan_pct
    threshold_c   the felt temperature the rule compared with (stage threshold or release point),
                  null when the rule does not use one
    dwell_s       minimum time between two stage changes (for DWELL_HOLD)
    manual        manual mode: the decision is advice only
"""
from __future__ import annotations

# In priority order: the first one found in the decision's reasons is the rule shown.
RULES = (
    "NO_VALID_SENSOR",
    "COLD_MIN_VENT",
    "L3_BEHAVIOUR",            # set here when the behaviour layer moved the stage
    "DWELL_HOLD",              # only when the stage did not change
    "L2_PREDICTED_RISE",
    "L2_PREDICTED_FALL",
    "FELT_T_ABOVE_THRESHOLD",
    "FELT_T_BELOW_THRESHOLD",
    "HUMIDITY_EXTRA_VENT",
    "IN_BAND_HOLD",
    "HOLD",
)


def _r(v, n: int = 1):
    return None if v is None else round(float(v), n)


def rule_of(dec: dict) -> str:
    reasons = set(dec.get("reasons") or [])
    l3 = dec.get("l3") or {}
    if l3.get("applied") and l3.get("correction"):
        reasons.add("L3_BEHAVIOUR")
    if dec.get("changed"):
        reasons.discard("DWELL_HOLD")
    for r in RULES:
        if r in reasons:
            return r
    return "HOLD"


def explain(dec: dict, agent, prev_stage: int) -> dict:
    """The why record of `dec`. `agent` is read only: its thresholds (degC of error, current age)."""
    inputs = dec.get("inputs") or {}
    target, err = dec.get("target_c"), dec.get("error_c")
    felt = None if target is None or err is None else target + err
    rule = rule_of(dec)
    up = list(getattr(agent, "up", []) or [])
    hyst = float(getattr(agent, "hyst", 0.0) or 0.0)
    threshold = None
    if target is not None:
        if rule in ("FELT_T_ABOVE_THRESHOLD", "L2_PREDICTED_RISE") and 0 <= prev_stage < len(up):
            threshold = target + up[prev_stage]
        elif rule in ("FELT_T_BELOW_THRESHOLD", "L2_PREDICTED_FALL") and 1 <= prev_stage <= len(up):
            threshold = target + up[prev_stage - 1] - hyst
    band = dec.get("band_c") or [None, None]
    rh_band = dec.get("rh_band_pct") or [None, None]
    return {
        "rule": rule,
        "t_air_c": _r(inputs.get("t_air_c")),
        "felt_c": _r(felt),
        "rh_pct": _r(inputs.get("rh_pct"), 0),
        "rh_max_pct": _r(rh_band[1], 0),
        "band_c": [_r(band[0]), _r(band[1])],
        "age_days": _r(dec.get("age_days")),
        "prev_stage": int(prev_stage),
        "stage": dec.get("stage"),
        "fan_pct": _r(dec.get("fan_pct"), 0),
        "threshold_c": _r(threshold),
        "dwell_s": _r(getattr(agent, "dwell", None), 0),
        "manual": inputs.get("controller_mode") == "MANUAL",
    }
