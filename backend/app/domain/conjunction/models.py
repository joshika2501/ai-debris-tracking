"""Domain value objects for conjunction screening and analysis.

These are pure data containers with no framework dependencies.
Every object carries explicit units and provenance so that
consumers never have to guess what a number means.

IMPORTANT — scientific boundaries:
    This module supports geometric conjunction screening — identifying
    when two objects pass within a threshold distance.  It does NOT
    compute collision probability (Pc).  A small miss distance is a
    necessary condition for a collision, but not a sufficient one.
    Computing Pc requires covariance matrices, encounter-plane
    projection, and validated statistical methodology (e.g. Foster,
    Alfano, Chan methods) which are not implemented here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from app.domain.orbital.models import CoordinateFrame, Vector3


class ConjunctionClassification(str, Enum):
    """Screening-level classification of a conjunction event.

    These are geometric categories based on miss distance, not
    collision probabilities.
    """

    CRITICAL = "critical"
    WARNING = "warning"
    WATCH = "watch"
    NOMINAL = "nominal"


@dataclass(frozen=True)
class ScreeningThresholds:
    """Configurable thresholds for conjunction screening.

    Units:
        distance_km — screening volume radius in km
        critical_km — distance below which classification is CRITICAL
        warning_km  — distance below which classification is WARNING
        watch_km    — distance below which classification is WATCH
        time_step_seconds — coarse grid propagation step
        refinement_tolerance_seconds — TCA refinement accuracy target
    """

    distance_km: float = 25.0
    critical_km: float = 1.0
    warning_km: float = 5.0
    watch_km: float = 10.0
    time_step_seconds: float = 60.0
    refinement_tolerance_seconds: float = 0.1

    def classify(self, miss_distance_km: float) -> ConjunctionClassification:
        if miss_distance_km < self.critical_km:
            return ConjunctionClassification.CRITICAL
        if miss_distance_km < self.warning_km:
            return ConjunctionClassification.WARNING
        if miss_distance_km < self.watch_km:
            return ConjunctionClassification.WATCH
        return ConjunctionClassification.NOMINAL


@dataclass(frozen=True)
class RelativeState:
    """Relative position and velocity between two objects at one instant.

    Units:
        relative_position — km (same frame as source states)
        relative_velocity — km/s
        range_km          — Euclidean distance in km
        range_rate_km_s   — scalar range rate (positive = separating)
    """

    primary_norad_id: int
    secondary_norad_id: int
    timestamp: datetime
    relative_position: Vector3
    relative_velocity: Vector3
    range_km: float
    range_rate_km_s: float
    frame: CoordinateFrame


@dataclass(frozen=True)
class ConjunctionEvent:
    """A conjunction event identified by geometric screening.

    This is a screening result — it records when two objects were
    geometrically close.  It is NOT a collision probability assessment.

    Units:
        miss_distance_km      — closest approach distance in km
        relative_velocity_km_s — scalar relative speed at TCA in km/s
    """

    event_id: str
    primary_norad_id: int
    secondary_norad_id: int

    tca: datetime
    miss_distance_km: float
    relative_velocity_km_s: float

    relative_position_at_tca: Vector3
    relative_velocity_at_tca: Vector3

    classification: ConjunctionClassification
    frame: CoordinateFrame

    primary_tle_epoch: datetime
    secondary_tle_epoch: datetime
    primary_tle_epoch_age_hours: float
    secondary_tle_epoch_age_hours: float

    screening_start: datetime
    screening_end: datetime
    time_step_seconds: float
    refinement_tolerance_seconds: float

    @property
    def is_degraded(self) -> bool:
        """True if either TLE is >7 days old at TCA."""
        return (
            self.primary_tle_epoch_age_hours > 168.0
            or self.secondary_tle_epoch_age_hours > 168.0
        )


@dataclass(frozen=True)
class ScreeningResult:
    """The output of a conjunction screening run."""

    events: list[ConjunctionEvent]
    pairs_screened: int
    candidate_windows_found: int
    events_after_refinement: int
    screening_start: datetime
    screening_end: datetime
    thresholds: ScreeningThresholds
    errors: list[str] = field(default_factory=list)
