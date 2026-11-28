"""Chicken Behavioral Digital Twin & Anomaly Scoring Engine.

Maintains rolling behavioral profiles for tracked chickens (track_id):
  A_i(t) = w1 * M_i(t) + w2 * F_i(t) + w3 * L_i(t) + w4 * S_i(t)

Where:
  M_i(t): Locomotion deficit relative to current zone activity
          (CRITICAL: suppressed when the zone is at rest to avoid false alarms)
  F_i(t): Resource ingestion latency (feeder/drinker distance if configured)
  L_i(t): Postural / aspect ratio irregularity (prolonged recumbency, abnormal eccentricity)
  S_i(t): Social dispersion / isolation index (distance to nearest flock neighbors)

Produces structured health_alerts conforming to shared/schemas/vision.schema.json.
"""

from __future__ import annotations

import math
import statistics
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class BirdProfile:
    track_id: int
    first_seen: float
    last_seen: float
    # rolling history: (timestamp, cx, cy, w, h)
    history: deque = field(default_factory=lambda: deque(maxlen=60))
    last_moved: float = 0.0
    still_duration_s: float = 0.0
    last_alert_time: float = -1e9
    consecutive_anomaly_count: int = 0
    recent_scores: deque = field(default_factory=lambda: deque(maxlen=10))
    # mode="relative" only: exponentially weighted speed and how long it has been observed
    ema_speed: float = 0.0
    evidence_s: float = 0.0
    above_since: float | None = None
    anchor: tuple[float, float, float] | None = None   # (t, cx, cy) start of the current speed sample


class BehavioralDigitalTwin:
    """Maintains individual bird behavioral baselines and scores anomalies."""

    def __init__(
        self,
        *,
        immobile_threshold_s: float = 30.0,
        activity_rest_threshold: float = 0.18,
        alert_score_threshold: float = 0.70,
        sustain_detections: int = 2,
        alert_cooldown_s: float = 3600.0,
        track_expiry_s: float = 120.0,
        weights: dict[str, float] | None = None,
        mode: str = "legacy",
        window_s: float = 900.0,
        sustain_s: float = 60.0,
        component_threshold: float = 0.8,
        knn_k: int = 3,
        gap_tolerance_s: float = 0.0,
        isolation_ratio_range: tuple[float, float] = (2.0, 4.0),
    ):
        """mode="legacy": the original rule (still-duration locomotion term, nearest neighbour,
        alert when the weighted sum stays >= alert_score_threshold for `sustain_detections`
        updates). With the default weights no single symptom can reach 0.70 on its own.

        mode="relative" (newideas.md section 3, tested in experiments/e4_digital_twin_benchmark.py):
          M_i = max(0, 1 - v_i / V_flock), v_i an exponentially weighted speed over `window_s`
                and V_flock the flock's median; only once the bird has `window_s / 2` of
                continuous evidence, and suppressed while the zone rests
          S_i = d_k(i) / median d_k, k = `knn_k` nearest neighbours
          alert when the weighted sum >= alert_score_threshold OR any single symptom >=
          `component_threshold`, continuously for `sustain_s` seconds.
        gap_tolerance_s: evidence survives a track missing for up to this long (both modes)."""
        if mode not in ("legacy", "relative"):
            raise ValueError("mode must be 'legacy' or 'relative'")
        self.mode = mode
        self.window_s = float(window_s)
        self.sustain_s = float(sustain_s)
        self.component_threshold = float(component_threshold)
        self.knn_k = int(knn_k)
        # a track missing for at most this long keeps its evidence (one missed detection should
        # not erase 15 min of history); 0 = the original behaviour, any gap resets it
        self.gap_tolerance_s = float(gap_tolerance_s)
        self.iso_lo, self.iso_hi = (float(v) for v in isolation_ratio_range)
        self.immobile_threshold_s = immobile_threshold_s
        self.activity_rest_threshold = activity_rest_threshold
        self.alert_score_threshold = alert_score_threshold
        self.sustain_detections = sustain_detections
        self.alert_cooldown_s = alert_cooldown_s
        self.track_expiry_s = track_expiry_s

        # Weights: M (movement), F (feeding), L (locomotion/posture), S (social isolation)
        self.w = weights or {"M": 0.45, "F": 0.10, "L": 0.25, "S": 0.20}
        total_w = sum(self.w.values())
        self.w = {k: v / total_w for k, v in self.w.items()}

        self.birds: dict[int, BirdProfile] = {}

    def observe_visible_ids(self, visible_ids: set[int], now: float) -> None:
        """Break continuous behavioural evidence whenever the tracker loses sight of an ID."""
        for track_id, profile in list(self.birds.items()):
            if now - profile.last_seen > self.track_expiry_s:
                del self.birds[track_id]
            elif track_id in visible_ids:
                profile.last_seen = now
            elif profile.history and now - profile.last_seen > self.gap_tolerance_s:
                profile.history.clear()
                profile.recent_scores.clear()
                profile.still_duration_s = 0.0
                profile.consecutive_anomaly_count = 0
                profile.evidence_s = 0.0
                profile.ema_speed = 0.0
                profile.above_since = None
                profile.anchor = None

    def update(
        self,
        detections: list[dict[str, Any]],
        frame_wh: list[int | float] | None,
        zone_activity: float | None = None,
        now: float | None = None,
    ) -> list[dict[str, Any]]:
        """Update profiles and return newly triggered health alerts.

        Args:
            detections: List of dicts with 'box': [x, y, w, h], 'track_id': int, 'confidence': float.
            frame_wh: [width, height] of the frame.
            zone_activity: Optical flow magnitude of the zone (or None).
            now: Current timestamp (seconds).
        """
        now = time.monotonic() if now is None else float(now)
        if self.mode == "relative":
            return self._update_relative(detections, now, zone_activity)
        frame_w = float(frame_wh[0]) if frame_wh else 1920.0
        frame_h = float(frame_wh[1]) if frame_wh else 1080.0
        frame_diag = math.hypot(frame_w, frame_h)

        # 1. Update detections and centroids
        tracked_entries: list[tuple[dict[str, Any], BirdProfile, float, float, float, float]] = []
        centroids: list[tuple[float, float]] = []

        self.observe_visible_ids({det["track_id"] for det in detections if det.get("track_id") is not None}, now)
        for det in detections:
            track_id = det.get("track_id")
            if track_id is None:
                continue
            x, y, w, h = det["box"]
            cx = x + w / 2.0
            cy = y + h / 2.0
            centroids.append((cx, cy))

            if track_id not in self.birds:
                profile = BirdProfile(
                    track_id=track_id,
                    first_seen=now,
                    last_seen=now,
                    last_moved=now,
                )
                self.birds[track_id] = profile
            else:
                profile = self.birds[track_id]

            profile.last_seen = now
            tracked_entries.append((det, profile, cx, cy, w, h))

        # 3. Compute flock-level spacing for social isolation baseline
        mean_nn_dist = frame_diag * 0.15
        if len(centroids) >= 2:
            nn_distances = []
            for i, (cx, cy) in enumerate(centroids):
                dists = [math.hypot(cx - ox, cy - oy) for j, (ox, oy) in enumerate(centroids) if i != j]
                if dists:
                    nn_distances.append(min(dists))
            if nn_distances:
                mean_nn_dist = max(10.0, statistics.median(nn_distances))

        # Check if the flock/zone is currently at rest (lights out or collective sleeping)
        zone_is_resting = zone_activity is not None and zone_activity < self.activity_rest_threshold

        alerts: list[dict[str, Any]] = []

        # 4. Score each bird
        for det, profile, cx, cy, w, h in tracked_entries:
            # Check displacement from previous position
            if profile.history:
                prev_t, prev_cx, prev_cy, prev_w, prev_h = profile.history[-1]
                displacement = math.hypot(cx - prev_cx, cy - prev_cy)
                min_step = max(5.0, 0.20 * math.hypot(w, h))

                if displacement >= min_step:
                    profile.last_moved = now
                    profile.still_duration_s = 0.0
                else:
                    profile.still_duration_s = now - profile.last_moved
            else:
                profile.last_moved = now
                profile.still_duration_s = 0.0

            profile.history.append((now, cx, cy, w, h))

            # --- M_i: Locomotion Deficit ---
            raw_immobile_ratio = min(1.0, profile.still_duration_s / max(1.0, self.immobile_threshold_s))
            if zone_is_resting:
                # ALA'S CORE RULE: Rest must not become an alert!
                # If the entire zone is asleep, downscale movement deficit to near zero
                m_score = raw_immobile_ratio * 0.10
            else:
                m_score = raw_immobile_ratio

            # --- L_i: Posture & Aspect Ratio Irregularity ---
            # Normal standing broiler aspect ratio (w/h) is typically 0.8 - 1.25.
            # Extreme recumbency, panting wing-spread, or lying flat stretches aspect ratio.
            aspect_ratio = w / max(1.0, h)
            if aspect_ratio > 1.8 or aspect_ratio < 0.5:
                l_score = min(1.0, abs(aspect_ratio - 1.0) / 1.5)
            else:
                l_score = 0.0

            # --- S_i: Social Isolation ---
            # Compare bird's distance to nearest neighbour against flock baseline
            other_centroids = [(ox, oy) for (ox, oy) in centroids if (ox, oy) != (cx, cy)]
            if other_centroids:
                nearest_dist = min(math.hypot(cx - ox, cy - oy) for ox, oy in other_centroids)
                # If bird is isolated > 2.5x normal nearest-neighbour distance
                isolation_ratio = nearest_dist / mean_nn_dist
                s_score = min(1.0, max(0.0, (isolation_ratio - 1.5) / 2.0))
            else:
                s_score = 0.0

            # --- F_i: Feeding latency (default neutral 0.0 without pen zones) ---
            f_score = 0.0

            # Composite Anomaly Score A_i
            a_i = (
                self.w["M"] * m_score
                + self.w["F"] * f_score
                + self.w["L"] * l_score
                + self.w["S"] * s_score
            )
            profile.recent_scores.append(a_i)

            # Determine anomaly classification and debouncing
            if a_i >= self.alert_score_threshold:
                profile.consecutive_anomaly_count += 1
            else:
                profile.consecutive_anomaly_count = 0

            # Trigger alert condition: sustained anomaly + cooldown expired
            can_alert = (
                profile.consecutive_anomaly_count >= self.sustain_detections
                and (now - profile.last_alert_time) >= self.alert_cooldown_s
            )

            if can_alert:
                profile.last_alert_time = now

                # Primary symptom determination
                if m_score >= l_score and m_score >= s_score:
                    anomaly_type = "inactive"
                elif s_score >= l_score:
                    anomaly_type = "isolated"
                else:
                    anomaly_type = "abnormal_posture"

                alert = {
                    "track_id": profile.track_id,
                    "bird_box": [round(float(v), 1) for v in det["box"]],
                    "type": anomaly_type,
                    "confidence": round(min(0.99, max(0.50, a_i)), 3),
                    "clip_url": None,
                    "snapshot_url": None,
                    "_score": round(a_i, 3),
                    "_still_s": round(profile.still_duration_s, 1),
                }
                alerts.append(alert)

        return alerts

    # ------------------------------------------------------------------ mode="relative"
    def _update_relative(
        self,
        detections: list[dict[str, Any]],
        now: float,
        zone_activity: float | None,
    ) -> list[dict[str, Any]]:
        visible = {det["track_id"] for det in detections if det.get("track_id") is not None}
        self.observe_visible_ids(visible, now)
        entries = []
        for det in detections:
            tid = det.get("track_id")
            if tid is None:
                continue
            x, y, w, h = det["box"]
            cx, cy = x + w / 2.0, y + h / 2.0
            prof = self.birds.get(tid)
            if prof is None:
                prof = self.birds[tid] = BirdProfile(track_id=tid, first_seen=now, last_seen=now, last_moved=now)
            prof.last_seen = now
            # speed from the displacement over >= 60 s, not frame to frame: a resting broiler's box
            # jitters by a few pixels every frame, which would read as walking
            if prof.anchor is None:
                prof.anchor = (now, cx, cy)
            elif now - prof.anchor[0] >= 60.0:
                dt = now - prof.anchor[0]
                v = math.hypot(cx - prof.anchor[1], cy - prof.anchor[2]) / dt
                a = min(1.0, dt / self.window_s)
                prof.ema_speed = v if prof.evidence_s == 0.0 else (1 - a) * prof.ema_speed + a * v
                prof.evidence_s += dt
                prof.anchor = (now, cx, cy)
            prof.history.append((now, cx, cy, w, h))
            entries.append((det, prof, cx, cy, w, h))

        speeds = [p.ema_speed for _, p, *_ in entries if p.evidence_s >= self.window_s / 2]
        v_flock = statistics.median(speeds) if len(speeds) >= 3 else None
        pts = [(cx, cy) for _, _, cx, cy, _, _ in entries]
        k = max(1, min(self.knn_k, len(pts) - 1))
        dk = []
        for i, (cx, cy) in enumerate(pts):
            ds = sorted(math.hypot(cx - ox, cy - oy) for j, (ox, oy) in enumerate(pts) if j != i)
            dk.append(ds[k - 1] if len(ds) >= k else None)
        valid_dk = [d for d in dk if d is not None]
        dk_med = statistics.median(valid_dk) if valid_dk else None
        resting = zone_activity is not None and zone_activity < self.activity_rest_threshold

        alerts = []
        for (det, prof, cx, cy, w, h), d in zip(entries, dk):
            m = 0.0
            if v_flock and prof.evidence_s >= self.window_s / 2 and not resting:
                m = max(0.0, 1.0 - prof.ema_speed / max(1e-6, v_flock))
            s = 0.0
            if d is not None and dk_med:
                # 0 at iso_lo x the median k-NN spacing, 1 at iso_hi x
                s = min(1.0, max(0.0, (d / dk_med - self.iso_lo) / (self.iso_hi - self.iso_lo)))
            ar = max(w, h) / max(1.0, min(w, h))
            l_score = min(1.0, max(0.0, (ar - 1.9) / 0.6))            # elongation beyond a walking bird
            comp = {"M": m, "S": s, "L": l_score}
            a_i = self.w["M"] * m + self.w["L"] * l_score + self.w["S"] * s
            prof.recent_scores.append(a_i)
            hot = a_i >= self.alert_score_threshold or max(comp.values()) >= self.component_threshold
            if not hot:
                prof.above_since = None
                continue
            if prof.above_since is None:
                prof.above_since = now
            if now - prof.above_since >= self.sustain_s and now - prof.last_alert_time >= self.alert_cooldown_s:
                prof.last_alert_time = now
                kind = {"M": "inactive", "S": "isolated", "L": "abnormal_posture"}[max(comp, key=comp.get)]
                alerts.append({
                    "track_id": prof.track_id,
                    "bird_box": [round(float(v), 1) for v in det["box"]],
                    "type": kind,
                    "confidence": round(min(0.99, max(0.50, max(a_i, max(comp.values())))), 3),
                    "clip_url": None,
                    "snapshot_url": None,
                    "_score": round(a_i, 3),
                    "_components": {k2: round(v2, 3) for k2, v2 in comp.items()},
                })
        return alerts
