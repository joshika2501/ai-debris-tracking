"""Tests for the risk assessment service."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.domain.conjunction.models import (
    ConjunctionClassification,
    ConjunctionEvent,
)
from app.domain.orbital.models import CoordinateFrame, Vector3
from app.domain.risk.models import (
    METHODOLOGY_VERSION,
    RiskLevel,
    RiskThresholds,
    UncertaintyStatus,
)
from app.services.risk.service import RiskAssessmentService


def _make_event(
    event_id: str = "evt-001",
    miss_distance_km: float = 5.0,
    relative_velocity_km_s: float = 7.5,
    primary_tle_age_hours: float = 24.0,
    secondary_tle_age_hours: float = 24.0,
) -> ConjunctionEvent:
    tca = datetime(2024, 6, 1, 12, 0, 0, tzinfo=UTC)
    epoch = datetime(2024, 5, 31, 12, 0, 0, tzinfo=UTC)
    return ConjunctionEvent(
        event_id=event_id,
        primary_norad_id=25544,
        secondary_norad_id=40967,
        tca=tca,
        miss_distance_km=miss_distance_km,
        relative_velocity_km_s=relative_velocity_km_s,
        relative_position_at_tca=Vector3(x=miss_distance_km, y=0, z=0, units="km"),
        relative_velocity_at_tca=Vector3(
            x=relative_velocity_km_s, y=0, z=0, units="km/s"
        ),
        classification=ConjunctionClassification.WARNING,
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


class TestRiskAssessmentService:
    """Service-level risk assessment."""

    def test_assess_event_returns_assessment(self) -> None:
        service = RiskAssessmentService()
        event = _make_event(miss_distance_km=3.0)
        assessment = service.assess_event(event)

        assert assessment.conjunction_event_id == event.event_id
        assert assessment.primary_norad_id == 25544
        assert assessment.secondary_norad_id == 40967
        assert assessment.methodology_version == METHODOLOGY_VERSION

    def test_emergency_risk(self) -> None:
        service = RiskAssessmentService()
        event = _make_event(miss_distance_km=0.05)
        assessment = service.assess_event(event)
        assert assessment.risk_level == RiskLevel.EMERGENCY

    def test_minimal_risk(self) -> None:
        service = RiskAssessmentService()
        event = _make_event(miss_distance_km=50.0)
        assessment = service.assess_event(event)
        assert assessment.risk_level == RiskLevel.MINIMAL

    def test_assessment_has_explanation(self) -> None:
        service = RiskAssessmentService()
        event = _make_event()
        assessment = service.assess_event(event)
        assert len(assessment.explanation) > 0

    def test_uncertainty_status_is_tle_only(self) -> None:
        service = RiskAssessmentService()
        event = _make_event()
        assessment = service.assess_event(event)
        assert assessment.uncertainty_status == UncertaintyStatus.TLE_ONLY

    def test_covariance_available_flag(self) -> None:
        service = RiskAssessmentService()
        event = _make_event()
        assessment = service.assess_event(event, has_covariance=True)
        assert assessment.uncertainty_status == UncertaintyStatus.COVARIANCE_AVAILABLE

    def test_assessment_time_override(self) -> None:
        service = RiskAssessmentService()
        event = _make_event()
        fixed_time = datetime(2024, 6, 1, 0, 0, 0, tzinfo=UTC)
        assessment = service.assess_event(event, assessment_time=fixed_time)
        assert assessment.assessed_at == fixed_time

    def test_time_to_tca_calculated(self) -> None:
        service = RiskAssessmentService()
        event = _make_event()
        assessment_time = datetime(2024, 6, 1, 0, 0, 0, tzinfo=UTC)
        assessment = service.assess_event(event, assessment_time=assessment_time)
        assert assessment.metrics.time_to_tca_hours == pytest.approx(12.0)

    def test_metrics_match_event(self) -> None:
        service = RiskAssessmentService()
        event = _make_event(miss_distance_km=3.5, relative_velocity_km_s=12.0)
        assessment = service.assess_event(event)
        assert assessment.metrics.miss_distance_km == pytest.approx(3.5)
        assert assessment.metrics.relative_velocity_km_s == pytest.approx(12.0)

    def test_is_actionable_for_high_risk(self) -> None:
        service = RiskAssessmentService()
        event = _make_event(miss_distance_km=0.5)
        assessment = service.assess_event(event)
        assert assessment.is_actionable is True

    def test_not_actionable_for_low_risk(self) -> None:
        service = RiskAssessmentService()
        event = _make_event(miss_distance_km=50.0)
        assessment = service.assess_event(event)
        assert assessment.is_actionable is False

    def test_data_quality_concerns_flagged(self) -> None:
        service = RiskAssessmentService()
        event = _make_event(miss_distance_km=5.0, primary_tle_age_hours=200.0)
        assessment = service.assess_event(event)
        assert assessment.has_data_quality_concerns is True

    def test_custom_thresholds(self) -> None:
        thresholds = RiskThresholds(emergency_km=10.0)
        service = RiskAssessmentService(thresholds=thresholds)
        event = _make_event(miss_distance_km=5.0)
        assessment = service.assess_event(event)
        assert assessment.risk_level == RiskLevel.EMERGENCY

    def test_per_event_threshold_override(self) -> None:
        service = RiskAssessmentService()
        event = _make_event(miss_distance_km=5.0)
        override = RiskThresholds(emergency_km=10.0)
        assessment = service.assess_event(event, thresholds=override)
        assert assessment.risk_level == RiskLevel.EMERGENCY

    def test_tca_stored(self) -> None:
        service = RiskAssessmentService()
        event = _make_event()
        assessment = service.assess_event(event)
        assert assessment.tca == event.tca


class TestBatchAssessment:
    """Batch risk assessment."""

    def test_batch_assesses_all_events(self) -> None:
        service = RiskAssessmentService()
        events = [
            _make_event(event_id="evt-001", miss_distance_km=0.05),
            _make_event(event_id="evt-002", miss_distance_km=5.0),
            _make_event(event_id="evt-003", miss_distance_km=50.0),
        ]
        result = service.assess_batch(events)

        assert result.total_assessed == 3
        assert result.methodology_version == METHODOLOGY_VERSION

    def test_batch_counts_actionable(self) -> None:
        service = RiskAssessmentService()
        events = [
            _make_event(event_id="evt-001", miss_distance_km=0.05),
            _make_event(event_id="evt-002", miss_distance_km=3.0),
            _make_event(event_id="evt-003", miss_distance_km=50.0),
        ]
        result = service.assess_batch(events)
        assert result.actionable_count == 2

    def test_batch_empty_list(self) -> None:
        service = RiskAssessmentService()
        result = service.assess_batch([])
        assert result.total_assessed == 0
        assert result.actionable_count == 0

    def test_batch_assessment_time_propagated(self) -> None:
        service = RiskAssessmentService()
        events = [_make_event()]
        fixed_time = datetime(2024, 6, 1, 0, 0, 0, tzinfo=UTC)
        result = service.assess_batch(events, assessment_time=fixed_time)
        assert result.assessments[0].assessed_at == fixed_time
