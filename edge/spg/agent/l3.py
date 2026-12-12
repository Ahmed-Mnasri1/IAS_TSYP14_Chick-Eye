"""L3 behaviour layer (docs/design/pilot-pen-design.fr.md, 5.3): at most one stage around the base agent, in C half-days.

The camera never decides alone: a correction needs the temperature's agreement, and behaviour
without it only produces an observation event. It never adds ventilation on the cold side.
In shadow mode the proposal is logged and nothing else happens.

Jury demo (`l3.demo.enabled`, set by `edge_main --demo` from config/demo.yaml): the five printed
figures in a box at room temperature cannot give the temperature's agreement, so the demo lets the
camera act alone on huddling. The fan holds a demo baseline stage while the flock is spread out,
and drops to minimum ventilation (never below) while the camera sees the flock huddle. It does not
need an A/C half-day. Every demo decision carries the reason DEMO_VISION_ONLY.
"""
from __future__ import annotations

from ..config import AgeCurve, ConfigError
from .monitor import ConditionChange, Debounce
from .rules import RuleAgent

MODES = ("shadow", "active")


def _clip(x: float, low: float, high: float) -> float:
    return max(low, min(high, x))


class BehaviourLayer:
    def __init__(self, agent_cfg: dict, curve: AgeCurve, mode: str | None = None):
        self.c, self.curve = agent_cfg["l3"], curve
        self.dwell = float(agent_cfg["staging"]["min_dwell_s"])
        self.mode = mode or self.c["mode"]
        if self.mode not in MODES:
            raise ConfigError(f"agent.l3.mode must be one of {MODES}, not {self.mode!r}")
        self.observation = Debounce(0.0, self.c["observation_off_s"])
        self.proposal = 0
        self.proposed_at: float | None = None
        self.final_stage: int | None = None
        self.demo = dict(self.c.get("demo") or {})
        self.demo_on = bool(self.demo.get("enabled"))
        if self.demo_on and self.mode != "active":
            raise ConfigError("agent.l3.demo needs agent.l3.mode: active")
        self._reset()

    def _reset(self) -> None:
        c = self.c
        self.panting = Debounce(c["sustain_s"], c["panting_off_s"])
        dispersion_s = c.get("dispersion_sustain_s") or c["sustain_s"]
        self.dispersed = Debounce(dispersion_s, dispersion_s)
        self.huddled = Debounce(c["huddling_sustain_s"], c["sustain_s"])

    def _desired(self, s: dict, e: float, t: float, t_low: float, now: float) -> tuple[int, dict, list[str], str | None]:
        """(wanted correction, scores, reasons, what an observation event would say)"""
        c = self.c
        p, d, h, a = s["panting_score"], s["at_walls_ratio"], s["huddling_index"], s["activity_index"]
        limit = c["panting_on"] if not self.panting.active else c["panting_off"]
        self.panting.update(p is not None and p >= limit, now)
        self.dispersed.update(d is not None and d >= c["dispersion_on"], now)
        self.huddled.update(h is not None and h >= c["huddling_on"], now)
        w = c["weights"]
        s_t = _clip(e / c["error_full_scale_c"], -1.0, 1.0)
        s_c = _clip(w["panting"] * (p or 0.0) + w["dispersion"] * (d or 0.0) + w["activity"] * (a or 0.0), 0.0, 1.0)
        score = c["score_temperature_weight"] * max(s_t, 0.0) + (1.0 - c["score_temperature_weight"]) * s_c
        scores = {"s_t": round(s_t, 3), "s_c": round(s_c, 3), "s_f": h, "score": round(score, 3)}

        heat_seen = self.panting.active or self.dispersed.active
        cold_side = e < -c["temperature_margin_c"] or t < t_low
        if heat_seen:
            if self.dispersed.active and self.demo_on and not self.demo.get("require_temperature", True)                     and int(self.demo.get("spread_stages", 0)) > 0:
                return int(self.demo["spread_stages"]), scores, ["L3_SPREAD_SEEN", "DEMO_VISION_ONLY"], None
            if score >= c["score_on"] and not cold_side:
                return 1, scores, ["L3_HEAT_BEHAVIOUR_CONFIRMED"], None
            return 0, scores, ["L3_BEHAVIOUR_NOT_CONFIRMED"], "Birds behave as if hot, but the temperature does not confirm it."
        if self.huddled.active:
            if self.demo_on and not self.demo.get("require_temperature", True):
                return -int(self.demo.get("huddle_stages", 1)), scores, ["L3_HUDDLING_SEEN", "DEMO_VISION_ONLY"], None
            if e <= c["temperature_margin_c"]:
                return -1, scores, ["L3_HUDDLING_CONFIRMED"], None
            return 0, scores, ["L3_BEHAVIOUR_NOT_CONFIRMED"], "Birds huddle as if cold, but the temperature does not confirm it."
        return 0, scores, [], None

    def step(self, dec: dict, cmd: dict | None, tel: dict, snapshot: dict, agent: RuleAgent, now: float) -> list[ConditionChange]:
        """Adds the behaviour evidence to the decision and, when allowed, corrects it and the command."""
        dec["inputs"]["behaviour"] = snapshot
        base = dec["stage"]
        in_c = dec.get("ac_mode") == "C" or self.demo_on
        allowed = self.mode == "active" and in_c and tel.get("mode") != "MANUAL"
        info = {"mode": self.mode, "applied": False, "proposed": 0, "correction": 0, "scores": None, "reasons": []}
        if self.demo_on:
            info["demo"] = True
        dec["l3"] = info
        if cmd is None or dec["error_c"] is None:
            self._reset()
            self.proposal = 0
            return []

        tgt = self.curve.at(tel["age_days"])
        e, t = float(dec["error_c"]), float(tel["t_air_c"])
        note = None
        floor = int(self.demo.get("base_stage_floor", 0)) if self.demo_on and allowed else 0
        if base < floor:        # demo baseline: an audible fan the camera can then slow down
            pct = agent.stage_to_pct(floor, tgt)
            dec.update(stage=floor, fan_pct=pct)
            cmd.update(stage=floor, fan_pct=pct)
            dec["reasons"].append("DEMO_BASELINE")
            dec["explanation"] += f" Demo: the fan holds stage {floor} ({pct:.0f} %) while the flock looks normal."
            base = floor
        if snapshot["status"] != "ok" or tel.get("mode") == "MANUAL":
            self._reset()
            wanted, scores, reasons = 0, None, [f"L3_VISION_{snapshot['status'].upper()}"] if snapshot["status"] != "ok" else []
        else:
            wanted, scores, reasons, note = self._desired(snapshot, e, t, tgt.t_low, now)

        turning_on = wanted != 0 and wanted != self.proposal
        if turning_on and self.proposed_at is not None and now - self.proposed_at < self.dwell:
            wanted = self.proposal                  # no flip-flop; removing a correction is always immediate
        if wanted != self.proposal:
            self.proposal, self.proposed_at = wanted, now

        final = int(_clip(base + self.proposal, 0, agent.n_stages)) if allowed else base
        info.update(applied=allowed, proposed=self.proposal, correction=final - base, scores=scores, reasons=reasons)
        dec["reasons"].extend(reasons)
        if not allowed and self.proposal:
            dec["reasons"].append("L3_SHADOW" if self.mode == "shadow" else "L3_NOT_IN_C_PERIOD")
        if allowed and final != base:
            pct = agent.stage_to_pct(final, tgt)
            dec.update(base_stage=base, stage=final, fan_pct=pct, level="L3-behaviour")
            cmd.update(stage=final, fan_pct=pct)
            if "L3_SPREAD_SEEN" in reasons:
                dec["explanation"] += (f" Camera: the birds press against the walls, escaping heat, so ventilation"
                                       f" rises to stage {final} ({pct:.0f} %).")
            elif "DEMO_VISION_ONLY" in reasons:
                dec["explanation"] += (f" Camera: the flock is huddling, so ventilation drops to stage {final}"
                                       f" ({pct:.0f} %), never below minimum ventilation.")
            else:
                dec["explanation"] += f" Behaviour agrees with the temperature: stage {base} -> {final} ({pct:.0f} %)."
        if allowed and self.final_stage is not None:
            dec["changed"] = final != self.final_stage
        self.final_stage = final

        if not allowed:
            return []
        edge = self.observation.update(note is not None, now)
        if edge is None:
            return []
        active = edge == "activated"
        return [ConditionChange("behaviour_not_climate", active, now, self.observation.onset,
                                {"t_air_c": t, "error_c": e, "behaviour": snapshot}, "behaviour_not_climate",
                                note or "Behaviour back to normal.")]
