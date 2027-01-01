"""Domain value objects for risk assessment.

Scientific boundaries — READ BEFORE MODIFYING:

    This module implements GEOMETRIC risk assessment based on
    conjunction screening outputs.  It classifies risk using
    miss distance, relative velocity, and data quality indicators.

    It does NOT compute collision probability (Pc).

    Pc computation requires:
        1. Validated covariance matrices for both objects.
        2. Combined hard-body radius.
        3. Encounter-plane projection (B-plane).
        4. Statistical integration (Foster 1992, Alfano 2005, Chan 2008).

    None of these inputs are available from TLE-only data sources.
    The module explicitly tracks what uncertainty information IS and
    IS NOT available, so that consumers never mistake a geometric
    indicator for a probabilistic one.

    If Pc computation is added in the future, it MUST:
        - Use a new methodology version identifier.
        - Document the mathematical methodology.
        - Validate against published test cases.
        - Never fabricate covariance data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

METHODOLOGY_VERSION = "geometric-v1.0.0"


class RiskLevel(str, Enum):
    """Risk classification level.

    These are operational triage levels based on geometric indicators,
    NOT collision probabilities.
    """

    EMERGENCY = "emergency"
    HIGH = "high"
    ELEVATED = "elevated"
    MODERATE = "moderate"
    LOW = "low"
    MINIMAL = "minimal"
    INSUFFICIENT_DATA = "insufficient_data"


class UncertaintyStatus(str, Enum):
    """Records what uncertainty information is available."""

    NOT_AVAILABLE = "not_available"
    TLE_ONLY = "tle_only"
    COVARIANCE_AVAILABLE = "covariance_available"
    COVARIANCE_VALIDATED = "covariance_validated"


class DataQualityFlag(str, Enum):
    """Flags on input data quality that affect assessment confidence."""

    NOMINAL = "nominal"
    STALE_PRIMARY_TLE = "stale_primary_tle"
    STALE_SECONDARY_TLE = "stale_secondary_tle"
    STALE_BOTH_TLES = "stale_both_tles"
    DEGRADED_PROPAGATION = "degraded_propagation"
    HIGH_RELATIVE_VELOCITY = "high_relative_velocity"
    VERY_LOW_MISS_DISTANCE = "very_low_miss_distance"


@dataclass(frozen=True)
class RiskThresholds:
    """Configurable thresholds for risk classification.

    Units:
        emergency_km    — miss distance below which risk is EMERGENCY
        high_km         — below which risk is HIGH
        elevated_km     — below which risk is ELEVATED
        moderate_km     — below which risk is MODERATE
        low_km          — below which risk is LOW
        stale_tle_hours — TLE epoch age above which data is flagged stale
        high_velocity_km_s — relative velocity above which a flag is raised
    """

    emergency_km: float = 0.1
    high_km: float = 1.0
    elevated_km: float = 5.0
    moderate_km: float = 10.0
    low_km: float = 25.0
    stale_tle_hours: float = 168.0
    high_velocity_km_s: float = 10.0

    def classify_by_distance(self, miss_distance_km: float) -> RiskLevel:
        if miss_distance_km < self.emergency_km:
            return RiskLevel.EMERGENCY
        if miss_distance_km < self.high_km:
            return RiskLevel.HIGH
        if miss_distance_km < self.elevated_km:
            return RiskLevel.ELEVATED
        if miss_distance_km < self.moderate_km:
            return RiskLevel.MODERATE
        if miss_distance_km < self.low_km:
            return RiskLevel.LOW
        return RiskLevel.MINIMAL


@dataclass(frozen=True)
class RiskMetrics:
    """Quantitative indicators supporting the risk assessment.

    Units:
        miss_distance_km       — closest approach distance in km
        relative_velocity_km_s — scalar relative speed at TCA in km/s
        primary_tle_age_hours  — hours since primary TLE epoch
        secondary_tle_age_hours — hours since secondary TLE epoch
        time_to_tca_hours      — hours from assessment time to TCA (negative = past)
    """

    miss_distance_km: float
    relative_velocity_km_s: float
    primary_tle_age_hours: float
    secondary_tle_age_hours: float
    time_to_tca_hours: float


@dataclass(frozen=True)
class RiskAssessment:
    """A complete risk assessment for one conjunction event.

    Every assessment carries:
        - Its methodology version (for traceability).
        - The uncertainty status (what data IS available).
        - Data quality flags (what concerns exist).
        - A human-readable explanation of the classification.
        - Provenance linking back to the conjunction event.
    """

    assessment_id: str
    conjunction_event_id: str
    assessed_at: datetime

    risk_level: RiskLevel
    metrics: RiskMetrics
    data_quality_flags: list[DataQualityFlag]
    uncertainty_status: UncertaintyStatus

    explanation: str

    methodology_version: str = METHODOLOGY_VERSION

    primary_norad_id: int = 0
    secondary_norad_id: int = 0
    tca: datetime | None = None

    @property
    def is_actionable(self) -> bool:
        """True if the risk level warrants operational attention."""
        return self.risk_level in (
            RiskLevel.EMERGENCY,
            RiskLevel.HIGH,
            RiskLevel.ELEVATED,
        )

    @property
    def has_data_quality_concerns(self) -> bool:
        return any(f != DataQualityFlag.NOMINAL for f in self.data_quality_flags)


@dataclass(frozen=True)
class BatchRiskResult:
    """The output of assessing risk for multiple conjunction events."""

    assessments: list[RiskAssessment]
    total_assessed: int
    actionable_count: int
    errors: list[str] = field(default_factory=list)
    methodology_version: str = METHODOLOGY_VERSION
