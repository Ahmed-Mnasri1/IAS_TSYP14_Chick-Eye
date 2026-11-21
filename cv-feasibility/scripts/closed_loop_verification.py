"""Closed-Loop Verification Protocol & Climate Recovery Time (CRT) Engine.

An actuator action (fan increase, heater pulse) is never assumed to have worked.
This supervisory engine tracks flock behavioral response (dispersion, huddling,
activity, or composite Effective Stress Index) after an actuation event.

If the flock fails to return to the thermal comfort zone within the target
Climate Recovery Time (CRT_target = 8-10 min), the system recognizes mechanical
failure, belt slippage, power loss, or severe microclimate collapse and escalates
to a critical alarm.

Innovation 1 in PoultryMind AI / SPG 2.0 blueprint (newideas.md).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

log = logging.getLogger(__name__)


class VerificationStatus(str, Enum):
    IDLE = "IDLE"
    MONITORING = "MONITORING"
    RECOVERED = "RECOVERED"
    TIMEOUT_FAILED = "TIMEOUT_FAILED"


@dataclass
class ActuationEvent:
    action_id: str
    stage_from: int
    stage_to: int
    actuated_at: float
    trigger_reason: str
    target_metric: str                  # e.g. "esi", "at_walls_ratio", "huddling_index"
    recovery_threshold: float           # target value indicating flock has recovered
    status: VerificationStatus = VerificationStatus.MONITORING
    recovered_at: Optional[float] = None
    crt_seconds: Optional[float] = None
    escalation_alert: Optional[dict[str, Any]] = None


class ClosedLoopVerifier:
    """Industrial closed-loop verification supervisor for poultry climate actuation."""

    def __init__(
        self,
        crt_target_s: float = 480.0,       # 8 minutes target CRT
        max_timeout_s: float = 600.0,      # 10 minutes max timeout before critical escalation
        consecutive_confirmations: int = 2, # consecutive comfortable frames to confirm recovery
    ) -> None:
        self.crt_target_s = crt_target_s
        self.max_timeout_s = max_timeout_s
        self.consecutive_confirmations = consecutive_confirmations

        self.active_event: Optional[ActuationEvent] = None
        self._history: list[ActuationEvent] = []
        self._consecutive_ok_count: int = 0

    @property
    def history(self) -> list[ActuationEvent]:
        return list(self._history)

    def on_actuation(
        self,
        action_id: str,
        stage_from: int,
        stage_to: int,
        timestamp: float,
        trigger_reason: str = "HEAT_STRESS_RESPONSE",
        target_metric: str = "esi",
        recovery_threshold: float = 0.25,
    ) -> ActuationEvent:
        """Called when an actuator is engaged or stepped up."""
        # Archive prior active event if unclosed
        if self.active_event and self.active_event.status == VerificationStatus.MONITORING:
            self.active_event.status = VerificationStatus.TIMEOUT_FAILED
            self._history.append(self.active_event)

        event = ActuationEvent(
            action_id=action_id,
            stage_from=stage_from,
            stage_to=stage_to,
            actuated_at=timestamp,
            trigger_reason=trigger_reason,
            target_metric=target_metric,
            recovery_threshold=recovery_threshold,
            status=VerificationStatus.MONITORING,
        )
        self.active_event = event
        self._consecutive_ok_count = 0
        log.info(
            "Closed-loop verification initiated for action %s (stage %d -> %d) at t=%.1f",
            action_id, stage_from, stage_to, timestamp
        )
        return event

    def update(
        self,
        current_metrics: dict[str, float],
        timestamp: float,
    ) -> Optional[dict[str, Any]]:
        """Processes current flock metrics and updates closed-loop recovery state.

        Args:
            current_metrics: dictionary containing keys like "esi", "at_walls_ratio", "huddling_index", etc.
            timestamp: epoch timestamp in seconds.

        Returns:
            Alert dictionary if verification fails (timeout), or verification event upon recovery, else None.
        """
        if not self.active_event or self.active_event.status != VerificationStatus.MONITORING:
            return None

        event = self.active_event
        metric_val = current_metrics.get(event.target_metric)

        # Check if metric recovered below threshold
        is_recovered = metric_val is not None and metric_val <= event.recovery_threshold

        if is_recovered:
            self._consecutive_ok_count += 1
            if self._consecutive_ok_count >= self.consecutive_confirmations:
                # Recovery verified!
                event.status = VerificationStatus.RECOVERED
                event.recovered_at = timestamp
                event.crt_seconds = round(timestamp - event.actuated_at, 1)
                self._history.append(event)
                self.active_event = None
                log.info(
                    "Closed-loop recovery CONFIRMED for %s: CRT=%.1fs (Target: <=%.1fs)",
                    event.action_id, event.crt_seconds, self.crt_target_s
                )
                return {
                    "type": "closed_loop_recovery_confirmed",
                    "action_id": event.action_id,
                    "crt_s": event.crt_seconds,
                    "target_s": self.crt_target_s,
                    "status": "RECOVERED",
                    "within_target": event.crt_seconds <= self.crt_target_s,
                }
        else:
            self._consecutive_ok_count = 0

        # Check for timeout failure
        elapsed = timestamp - event.actuated_at
        if elapsed >= self.max_timeout_s:
            event.status = VerificationStatus.TIMEOUT_FAILED
            alert = {
                "type": "actuator_mechanical_failure_or_power_loss",
                "severity": "CRITICAL",
                "action_id": event.action_id,
                "elapsed_s": round(elapsed, 1),
                "target_metric": event.target_metric,
                "current_metric_value": metric_val,
                "recovery_threshold": event.recovery_threshold,
                "reasons": [
                    f"Actuator engaged {round(elapsed/60, 1)}m ago but flock failed to recover.",
                    f"Current {event.target_metric}={metric_val} exceeds threshold {event.recovery_threshold}.",
                    "Suspected equipment fault: fan belt slip, shutter obstruction, or power loss.",
                ],
            }
            event.escalation_alert = alert
            self._history.append(event)
            self.active_event = None
            log.error("Closed-loop verification TIMEOUT FAILURE: %s", alert)
            return alert

        return None

    def get_summary_statistics(self) -> dict[str, Any]:
        """Calculates aggregate closed-loop verification metrics."""
        completed = [e for e in self._history if e.status in (VerificationStatus.RECOVERED, VerificationStatus.TIMEOUT_FAILED)]
        if not completed:
            return {
                "total_actuations": 0,
                "verified_recoveries": 0,
                "failed_recoveries": 0,
                "recovery_success_rate_pct": 0.0,
                "mean_crt_s": None,
                "p95_crt_s": None,
            }

        recovered = [e for e in completed if e.status == VerificationStatus.RECOVERED and e.crt_seconds is not None]
        crts = sorted(e.crt_seconds for e in recovered)
        mean_crt = round(sum(crts) / len(crts), 1) if crts else None
        p95_crt = crts[min(len(crts) - 1, int(round(0.95 * (len(crts) - 1))))] if crts else None

        return {
            "total_actuations": len(completed),
            "verified_recoveries": len(recovered),
            "failed_recoveries": len(completed) - len(recovered),
            "recovery_success_rate_pct": round(100.0 * len(recovered) / len(completed), 1),
            "mean_crt_s": mean_crt,
            "p95_crt_s": p95_crt,
        }
