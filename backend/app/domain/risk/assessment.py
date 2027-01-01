"""Risk assessment logic — geometric risk classification.

This module contains the pure assessment functions with no I/O or
framework dependencies.  It takes validated conjunction data and
produces risk classifications with full explanations.

Methodology: geometric-v1.0.0
    Classification is based on:
        1. Miss distance at TCA (primary indicator).
        2. Relative velocity at TCA (severity modifier).
        3. TLE epoch freshness (confidence modifier).
        4. Covariance availability (uncertainty status).

    The methodology does NOT compute Pc.  See the module docstring
    in models.py for the scientific rationale.
"""

from __future__ import annotations

from app.domain.conjunction.models import ConjunctionEvent
from app.domain.risk.models import (
    DataQualityFlag,
    RiskLevel,
    RiskMetrics,
    RiskThresholds,
    UncertaintyStatus,
)


def assess_data_quality(
    event: ConjunctionEvent,
    thresholds: RiskThresholds,
) -> list[DataQualityFlag]:
    """Evaluate data quality flags for a conjunction event."""
    flags: list[DataQualityFlag] = []

    primary_stale = event.primary_tle_epoch_age_hours > thresholds.stale_tle_hours
    secondary_stale = event.secondary_tle_epoch_age_hours > thresholds.stale_tle_hours

    if primary_stale and secondary_stale:
        flags.append(DataQualityFlag.STALE_BOTH_TLES)
    elif primary_stale:
        flags.append(DataQualityFlag.STALE_PRIMARY_TLE)
    elif secondary_stale:
        flags.append(DataQualityFlag.STALE_SECONDARY_TLE)

    if event.is_degraded:
        flags.append(DataQualityFlag.DEGRADED_PROPAGATION)

    if event.relative_velocity_km_s > thresholds.high_velocity_km_s:
        flags.append(DataQualityFlag.HIGH_RELATIVE_VELOCITY)

    if event.miss_distance_km < thresholds.emergency_km:
        flags.append(DataQualityFlag.VERY_LOW_MISS_DISTANCE)

    if not flags:
        flags.append(DataQualityFlag.NOMINAL)

    return flags


def determine_uncertainty_status(
    *,
    has_covariance: bool = False,
    covariance_validated: bool = False,
) -> UncertaintyStatus:
    """Determine the uncertainty status based on available data.

    For TLE-only data sources, covariance is never available.
    This function exists so that future data sources (SP ephemeris,
    owner/operator CDMs) can plug in cleanly.
    """
    if covariance_validated:
        return UncertaintyStatus.COVARIANCE_VALIDATED
    if has_covariance:
        return UncertaintyStatus.COVARIANCE_AVAILABLE
    return UncertaintyStatus.TLE_ONLY


def classify_risk(
    event: ConjunctionEvent,
    thresholds: RiskThresholds,
    data_quality_flags: list[DataQualityFlag],
) -> RiskLevel:
    """Classify risk level from geometric indicators and data quality.

    The base level comes from miss distance.  Data quality concerns
    can only INCREASE risk (never reduce it), reflecting the principle
    that uncertainty about a close approach is worse than certainty.
    """
    base_level = thresholds.classify_by_distance(event.miss_distance_km)

    has_stale = any(
        f
        in (
            DataQualityFlag.STALE_PRIMARY_TLE,
            DataQualityFlag.STALE_SECONDARY_TLE,
            DataQualityFlag.STALE_BOTH_TLES,
        )
        for f in data_quality_flags
    )

    if has_stale and base_level == RiskLevel.MINIMAL:
        return RiskLevel.INSUFFICIENT_DATA

    if has_stale and base_level in (RiskLevel.LOW, RiskLevel.MODERATE):
        return _escalate_one_level(base_level)

    return base_level


def build_explanation(
    risk_level: RiskLevel,
    metrics: RiskMetrics,
    data_quality_flags: list[DataQualityFlag],
    uncertainty_status: UncertaintyStatus,
) -> str:
    """Generate a human-readable explanation of the risk assessment."""
    parts: list[str] = []

    parts.append(
        f"Risk level: {risk_level.value.upper()}. "
        f"Miss distance: {metrics.miss_distance_km:.3f} km. "
        f"Relative velocity: {metrics.relative_velocity_km_s:.3f} km/s."
    )

    if risk_level == RiskLevel.INSUFFICIENT_DATA:
        parts.append(
            "Assessment confidence is LOW because TLE data is stale. "
            "The geometric indicators cannot be trusted without fresher data."
        )

    if uncertainty_status == UncertaintyStatus.TLE_ONLY:
        parts.append(
            "No covariance data is available. This assessment is based on "
            "geometric miss distance only and does NOT represent a collision "
            "probability."
        )
    elif uncertainty_status == UncertaintyStatus.NOT_AVAILABLE:
        parts.append(
            "Uncertainty information is not available. Assessment is geometric only."
        )

    quality_notes = []
    for flag in data_quality_flags:
        if flag == DataQualityFlag.STALE_PRIMARY_TLE:
            quality_notes.append(
                f"Primary TLE epoch is {metrics.primary_tle_age_hours:.0f} hours old."
            )
        elif flag == DataQualityFlag.STALE_SECONDARY_TLE:
            quality_notes.append(
                f"Secondary TLE epoch is {metrics.secondary_tle_age_hours:.0f} hours old."
            )
        elif flag == DataQualityFlag.STALE_BOTH_TLES:
            quality_notes.append("Both TLE epochs are stale.")
        elif flag == DataQualityFlag.HIGH_RELATIVE_VELOCITY:
            quality_notes.append(
                f"High relative velocity ({metrics.relative_velocity_km_s:.1f} km/s) "
                "indicates a crossing geometry with minimal warning time."
            )
        elif flag == DataQualityFlag.VERY_LOW_MISS_DISTANCE:
            quality_notes.append("Miss distance is below the emergency threshold.")
        elif flag == DataQualityFlag.DEGRADED_PROPAGATION:
            quality_notes.append("Propagation quality is degraded due to TLE age.")

    if quality_notes:
        parts.append("Data quality: " + " ".join(quality_notes))

    return " ".join(parts)


def _escalate_one_level(level: RiskLevel) -> RiskLevel:
    """Move a risk level one step higher (more severe)."""
    escalation = {
        RiskLevel.MINIMAL: RiskLevel.LOW,
        RiskLevel.LOW: RiskLevel.MODERATE,
        RiskLevel.MODERATE: RiskLevel.ELEVATED,
        RiskLevel.ELEVATED: RiskLevel.HIGH,
        RiskLevel.HIGH: RiskLevel.EMERGENCY,
    }
    return escalation.get(level, level)
