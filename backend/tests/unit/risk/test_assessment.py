"""Tests for risk assessment domain logic."""

from __future__ import annotations

from datetime import UTC, datetime

from app.domain.conjunction.models import (
    ConjunctionClassification,
    ConjunctionEvent,
)
from app.domain.orbital.models import CoordinateFrame, Vector3
from app.domain.risk.assessment import (
    assess_data_quality,
    build_explanation,
    classify_risk,
    determine_uncertainty_status,
)
from app.domain.risk.models import (
    DataQualityFlag,
    RiskLevel,
    RiskMetrics,
    RiskThresholds,
    UncertaintyStatus,
)


def _make_event(
    miss_distance_km: float = 5.0,
    relative_velocity_km_s: float = 7.5,
    primary_tle_age_hours: float = 24.0,
    secondary_tle_age_hours: float = 24.0,
    classification: ConjunctionClassification = ConjunctionClassification.WARNING,
) -> ConjunctionEvent:
    tca = datetime(2024, 6, 1, 12, 0, 0, tzinfo=UTC)
    epoch = datetime(2024, 5, 31, 12, 0, 0, tzinfo=UTC)
    return ConjunctionEvent(
        event_id="test-event-001",
        primary_norad_id=25544,
        secondary_norad_id=40967,
        tca=tca,
        miss_distance_km=miss_distance_km,
        relative_velocity_km_s=relative_velocity_km_s,
        relative_position_at_tca=Vector3(x=miss_distance_km, y=0, z=0, units="km"),
        relative_velocity_at_tca=Vector3(
            x=relative_velocity_km_s, y=0, z=0, units="km/s"
        ),
        classification=classification,
        frame=CoordinateFrame.TEME,
        primary_tle_epoch=epoch,
        secondary_tle_epoch=epoch,
        primary_tle_epoch_age_hours=primary_tle_age_hours,
        secondary_tle_epoch_age_hours=secondary_tle_age_hours,
        screening_start=datetime(2024, 6, 1, 0, 0, 0, tzinfo=UTC),
        screening_end=datetime(2024, 6, 2, 0, 0, 0, tzinfo=UTC),
        time_step_seconds=60.0,
        refinement_tolerance_seconds=0.1,
    )


class TestAssessDataQuality:
    """Data quality flag determination."""

    def test_nominal_flags_for_fresh_data(self) -> None:
        event = _make_event(
            miss_distance_km=5.0,
            relative_velocity_km_s=5.0,
            primary_tle_age_hours=12.0,
            secondary_tle_age_hours=12.0,
        )
        flags = assess_data_quality(event, RiskThresholds())
        assert DataQualityFlag.NOMINAL in flags

    def test_stale_primary_tle(self) -> None:
        event = _make_event(primary_tle_age_hours=200.0, secondary_tle_age_hours=12.0)
        flags = assess_data_quality(event, RiskThresholds())
        assert DataQualityFlag.STALE_PRIMARY_TLE in flags

    def test_stale_secondary_tle(self) -> None:
        event = _make_event(primary_tle_age_hours=12.0, secondary_tle_age_hours=200.0)
        flags = assess_data_quality(event, RiskThresholds())
        assert DataQualityFlag.STALE_SECONDARY_TLE in flags

    def test_stale_both_tles(self) -> None:
        event = _make_event(primary_tle_age_hours=200.0, secondary_tle_age_hours=200.0)
        flags = assess_data_quality(event, RiskThresholds())
        assert DataQualityFlag.STALE_BOTH_TLES in flags

    def test_high_relative_velocity(self) -> None:
        event = _make_event(relative_velocity_km_s=15.0)
        flags = assess_data_quality(event, RiskThresholds())
        assert DataQualityFlag.HIGH_RELATIVE_VELOCITY in flags

    def test_very_low_miss_distance(self) -> None:
        event = _make_event(miss_distance_km=0.05)
        flags = assess_data_quality(event, RiskThresholds())
        assert DataQualityFlag.VERY_LOW_MISS_DISTANCE in flags

    def test_multiple_flags_can_coexist(self) -> None:
        event = _make_event(
            miss_distance_km=0.05,
            relative_velocity_km_s=15.0,
            primary_tle_age_hours=200.0,
            secondary_tle_age_hours=200.0,
        )
        flags = assess_data_quality(event, RiskThresholds())
        assert len(flags) >= 3


class TestDetermineUncertaintyStatus:
    """Uncertainty status determination."""

    def test_tle_only_default(self) -> None:
        status = determine_uncertainty_status()
        assert status == UncertaintyStatus.TLE_ONLY

    def test_covariance_available(self) -> None:
        status = determine_uncertainty_status(has_covariance=True)
        assert status == UncertaintyStatus.COVARIANCE_AVAILABLE

    def test_covariance_validated(self) -> None:
        status = determine_uncertainty_status(
            has_covariance=True, covariance_validated=True
        )
        assert status == UncertaintyStatus.COVARIANCE_VALIDATED

    def test_validated_without_available_still_validated(self) -> None:
        status = determine_uncertainty_status(covariance_validated=True)
        assert status == UncertaintyStatus.COVARIANCE_VALIDATED


class TestClassifyRisk:
    """Risk classification from geometric indicators."""

    def test_emergency_for_very_close(self) -> None:
        event = _make_event(miss_distance_km=0.05)
        flags = [DataQualityFlag.NOMINAL]
        level = classify_risk(event, RiskThresholds(), flags)
        assert level == RiskLevel.EMERGENCY

    def test_high_for_close(self) -> None:
        event = _make_event(miss_distance_km=0.5)
        flags = [DataQualityFlag.NOMINAL]
        level = classify_risk(event, RiskThresholds(), flags)
        assert level == RiskLevel.HIGH

    def test_elevated(self) -> None:
        event = _make_event(miss_distance_km=3.0)
        flags = [DataQualityFlag.NOMINAL]
        level = classify_risk(event, RiskThresholds(), flags)
        assert level == RiskLevel.ELEVATED

    def test_moderate(self) -> None:
        event = _make_event(miss_distance_km=7.0)
        flags = [DataQualityFlag.NOMINAL]
        level = classify_risk(event, RiskThresholds(), flags)
        assert level == RiskLevel.MODERATE

    def test_low(self) -> None:
        event = _make_event(miss_distance_km=15.0)
        flags = [DataQualityFlag.NOMINAL]
        level = classify_risk(event, RiskThresholds(), flags)
        assert level == RiskLevel.LOW

    def test_minimal(self) -> None:
        event = _make_event(miss_distance_km=50.0)
        flags = [DataQualityFlag.NOMINAL]
        level = classify_risk(event, RiskThresholds(), flags)
        assert level == RiskLevel.MINIMAL

    def test_stale_data_escalates_low_to_moderate(self) -> None:
        event = _make_event(miss_distance_km=15.0)
        flags = [DataQualityFlag.STALE_PRIMARY_TLE]
        level = classify_risk(event, RiskThresholds(), flags)
        assert level == RiskLevel.MODERATE

    def test_stale_data_escalates_moderate_to_elevated(self) -> None:
        event = _make_event(miss_distance_km=7.0)
        flags = [DataQualityFlag.STALE_BOTH_TLES]
        level = classify_risk(event, RiskThresholds(), flags)
        assert level == RiskLevel.ELEVATED

    def test_stale_minimal_becomes_insufficient_data(self) -> None:
        event = _make_event(miss_distance_km=50.0)
        flags = [DataQualityFlag.STALE_PRIMARY_TLE]
        level = classify_risk(event, RiskThresholds(), flags)
        assert level == RiskLevel.INSUFFICIENT_DATA

    def test_boundary_at_emergency_threshold(self) -> None:
        t = RiskThresholds(emergency_km=0.1)
        event_below = _make_event(miss_distance_km=0.099)
        event_at = _make_event(miss_distance_km=0.1)
        flags = [DataQualityFlag.NOMINAL]
        assert classify_risk(event_below, t, flags) == RiskLevel.EMERGENCY
        assert classify_risk(event_at, t, flags) == RiskLevel.HIGH

    def test_boundary_at_high_threshold(self) -> None:
        t = RiskThresholds(high_km=1.0)
        event_below = _make_event(miss_distance_km=0.999)
        event_at = _make_event(miss_distance_km=1.0)
        flags = [DataQualityFlag.NOMINAL]
        assert classify_risk(event_below, t, flags) == RiskLevel.HIGH
        assert classify_risk(event_at, t, flags) == RiskLevel.ELEVATED

    def test_custom_thresholds(self) -> None:
        t = RiskThresholds(emergency_km=0.5, high_km=2.0, elevated_km=10.0)
        event = _make_event(miss_distance_km=1.0)
        flags = [DataQualityFlag.NOMINAL]
        level = classify_risk(event, t, flags)
        assert level == RiskLevel.HIGH


class TestBuildExplanation:
    """Explanation generation."""

    def test_contains_miss_distance(self) -> None:
        metrics = RiskMetrics(
            miss_distance_km=5.0,
            relative_velocity_km_s=7.5,
            primary_tle_age_hours=24.0,
            secondary_tle_age_hours=24.0,
            time_to_tca_hours=12.0,
        )
        explanation = build_explanation(
            RiskLevel.ELEVATED,
            metrics,
            [DataQualityFlag.NOMINAL],
            UncertaintyStatus.TLE_ONLY,
        )
        assert "5.000 km" in explanation

    def test_tle_only_disclaimer(self) -> None:
        metrics = RiskMetrics(5.0, 7.5, 24.0, 24.0, 12.0)
        explanation = build_explanation(
            RiskLevel.ELEVATED,
            metrics,
            [DataQualityFlag.NOMINAL],
            UncertaintyStatus.TLE_ONLY,
        )
        assert "collision probability" in explanation.lower()
        assert "NOT" in explanation

    def test_insufficient_data_note(self) -> None:
        metrics = RiskMetrics(50.0, 7.5, 200.0, 200.0, 12.0)
        explanation = build_explanation(
            RiskLevel.INSUFFICIENT_DATA,
            metrics,
            [DataQualityFlag.STALE_BOTH_TLES],
            UncertaintyStatus.TLE_ONLY,
        )
        assert "stale" in explanation.lower()

    def test_high_velocity_noted(self) -> None:
        metrics = RiskMetrics(5.0, 15.0, 24.0, 24.0, 12.0)
        explanation = build_explanation(
            RiskLevel.ELEVATED,
            metrics,
            [DataQualityFlag.HIGH_RELATIVE_VELOCITY],
            UncertaintyStatus.TLE_ONLY,
        )
        assert "velocity" in explanation.lower()
