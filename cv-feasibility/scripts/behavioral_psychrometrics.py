"""Dynamic Behavioral Psychrometrics (CV-Adjusted THI) Engine.

Fuses multi-modal environmental sensors (Temperature, Relative Humidity) with
overhead computer vision behavioral indicators (Panting, Huddling, Wall Dispersion)
to compute the broiler Effective Stress Index (ESI) and cumulative Thermal Discomfort
Hours (TDH).

Innovation 4 in PoultryMind AI / SPG 2.0 blueprint (newideas.md).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class PsychrometricResult:
    thi: float                     # Raw Temperature-Humidity Index
    thi_norm: float                # Normalized [0.0, 1.0] relative to broiler physiological limits
    esi: float                     # Composite Effective Stress Index [0.0, 1.0]
    category: str                  # "COMFORT", "ALERT", "DANGER", "EMERGENCY"
    behavioral_penalty: float      # Additional stress added by vision behavioral evidence
    recommendation: str            # Actionable feedback for edge staging / farmer


class BehavioralPsychrometrics:
    """Computes CV-adjusted psychrometric stress index for broilers."""

    # Physiological THI thresholds for commercial broilers (Ross 308 standard)
    THI_COMFORT = 70.0
    THI_ALERT = 75.0
    THI_DANGER = 80.0
    THI_EMERGENCY = 85.0

    def __init__(
        self,
        alpha_sensor: float = 0.55,
        beta_panting: float = 0.25,
        gamma_huddling: float = 0.10,
        delta_dispersion: float = 0.10,
    ) -> None:
        """Initialize weighting coefficients for composite ESI.

        Sum of weights is normalized to 1.0.
        """
        total = alpha_sensor + beta_panting + gamma_huddling + delta_dispersion
        self.alpha = alpha_sensor / total
        self.beta = beta_panting / total
        self.gamma = gamma_huddling / total
        self.delta = delta_dispersion / total

    @staticmethod
    def calculate_thi(t_air_c: float, rh_pct: float) -> float:
        """Broiler Temperature-Humidity Index (Thom / NRC formulation).

        THI = 0.8 * T_air + (RH / 100) * (T_air - 14.4) + 46.4
        """
        rh_frac = max(0.0, min(100.0, rh_pct)) / 100.0
        return 0.8 * t_air_c + rh_frac * (t_air_c - 14.4) + 46.4

    @staticmethod
    def normalize_thi(thi: float) -> float:
        """Normalizes THI to [0.0, 1.0] scale.

        Maps:
          <= 70.0 -> 0.0 (Comfort)
             75.0 -> 0.33
             80.0 -> 0.67
          >= 85.0 -> 1.0 (Lethal Emergency)
        """
        if thi <= BehavioralPsychrometrics.THI_COMFORT:
            return 0.0
        if thi >= BehavioralPsychrometrics.THI_EMERGENCY:
            return 1.0
        return (thi - BehavioralPsychrometrics.THI_COMFORT) / (
            BehavioralPsychrometrics.THI_EMERGENCY - BehavioralPsychrometrics.THI_COMFORT
        )

    def evaluate(
        self,
        t_air_c: float,
        rh_pct: float,
        panting_score: Optional[float] = None,
        huddling_index: Optional[float] = None,
        at_walls_ratio: Optional[float] = None,
    ) -> PsychrometricResult:
        """Fuses sensor THI with vision behavioral metrics into Effective Stress Index (ESI).

        Args:
            t_air_c: Ambient dry-bulb temperature (deg C).
            rh_pct: Ambient relative humidity (%).
            panting_score: Fraction of flock exhibiting panting [0.0, 1.0] (None if unavailable).
            huddling_index: Flock spatial clustering index [0.0, 1.0] (None if unavailable).
            at_walls_ratio: Ratio of birds dispersed to cooler walls [0.0, 1.0] (None if unavailable).

        Returns:
            PsychrometricResult containing THI, ESI, stress category, and recommendation.
        """
        thi = self.calculate_thi(t_air_c, rh_pct)
        thi_norm = self.normalize_thi(thi)

        p_val = max(0.0, min(1.0, panting_score)) if panting_score is not None else 0.0
        h_val = max(0.0, min(1.0, huddling_index)) if huddling_index is not None else 0.0
        d_val = max(0.0, min(1.0, at_walls_ratio)) if at_walls_ratio is not None else 0.0

        behavioral_stress = (
            self.beta * p_val +
            self.gamma * h_val +
            self.delta * d_val
        )

        esi = min(1.0, max(0.0, self.alpha * thi_norm + behavioral_stress))

        # Categorize overall stress
        if esi >= 0.75:
            category = "EMERGENCY"
            recommendation = "Immediate maximum ventilation (Stage 3+) and evaporative cooling."
        elif esi >= 0.50:
            category = "DANGER"
            recommendation = "Engage high-speed ventilation; alert manager of acute thermal stress."
        elif esi >= 0.25:
            category = "ALERT"
            recommendation = "Increase airflow; verify drinker line pressure and bird distribution."
        else:
            category = "COMFORT"
            recommendation = "Flock microclimate within thermal-neutral comfort zone."

        return PsychrometricResult(
            thi=round(thi, 2),
            thi_norm=round(thi_norm, 3),
            esi=round(esi, 3),
            category=category,
            behavioral_penalty=round(behavioral_stress, 3),
            recommendation=recommendation,
        )

    @staticmethod
    def calculate_tdh(
        esi_history: list[float],
        sample_period_s: float,
        comfort_threshold: float = 0.25,
    ) -> float:
        """Calculates cumulative Thermal Discomfort Hours (TDH).

        TDH = sum(max(0, ESI_i - comfort_threshold) * delta_t_hours)
        """
        if not esi_history:
            return 0.0
        dt_hours = sample_period_s / 3600.0
        return round(
            sum(max(0.0, esi - comfort_threshold) * dt_hours for esi in esi_history),
            3,
        )
