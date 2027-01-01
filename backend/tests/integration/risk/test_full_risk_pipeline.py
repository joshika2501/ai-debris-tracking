"""Integration test: conjunction→risk assessment pipeline.

Verifies that the risk assessment service correctly processes
real conjunction events produced by the screening module fed
with actual TLE data.
"""

from __future__ import annotations

from datetime import timedelta

from app.domain.conjunction.models import ScreeningThresholds
from app.domain.orbital.tle import parse_tle
from app.domain.risk.models import (
    METHODOLOGY_VERSION,
    RiskLevel,
    UncertaintyStatus,
)
from app.services.conjunction.service import ConjunctionService
from app.services.risk.service import RiskAssessmentService
from tests.fixtures.tle.sample_tles import (
    ISS_LINE1,
    ISS_LINE2,
    SAT40967_LINE1,
    SAT40967_LINE2,
)


class TestFullRiskPipeline:
    """End-to-end conjunction screening → risk assessment."""

    def test_self_conjunction_produces_emergency_risk(self) -> None:
        iss = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")
        conj_service = ConjunctionService()
        risk_service = RiskAssessmentService()

        thresholds = ScreeningThresholds(distance_km=1.0, time_step_seconds=60.0)
        events = conj_service.screen_pair(
            iss,
            iss,
            iss.epoch,
            iss.epoch + timedelta(minutes=5),
            thresholds,
        )

        assert len(events) > 0

        for event in events:
            assessment = risk_service.assess_event(event)
            assert assessment.risk_level == RiskLevel.EMERGENCY
            assert assessment.is_actionable is True
            assert assessment.methodology_version == METHODOLOGY_VERSION

    def test_wide_screening_produces_assessments(self) -> None:
        iss = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")
        noaa = parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")
        conj_service = ConjunctionService()
        risk_service = RiskAssessmentService()

        thresholds = ScreeningThresholds(distance_km=50000.0, time_step_seconds=60.0)
        events = conj_service.screen_pair(
            iss,
            noaa,
            iss.epoch,
            iss.epoch + timedelta(minutes=20),
            thresholds,
        )

        result = risk_service.assess_batch(events)

        assert result.total_assessed > 0
        for assessment in result.assessments:
            assert assessment.uncertainty_status == UncertaintyStatus.TLE_ONLY
            assert len(assessment.explanation) > 0
            assert assessment.conjunction_event_id != ""

    def test_every_assessment_has_provenance(self) -> None:
        iss = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")
        noaa = parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")
        conj_service = ConjunctionService()
        risk_service = RiskAssessmentService()

        thresholds = ScreeningThresholds(distance_km=50000.0, time_step_seconds=60.0)
        events = conj_service.screen_pair(
            iss,
            noaa,
            iss.epoch,
            iss.epoch + timedelta(minutes=10),
            thresholds,
        )

        for event in events:
            assessment = risk_service.assess_event(event)
            assert assessment.primary_norad_id == iss.norad_id
            assert assessment.secondary_norad_id == noaa.norad_id
            assert assessment.tca == event.tca
            assert assessment.metrics.miss_distance_km == event.miss_distance_km

    def test_no_assessment_claims_collision_probability(self) -> None:
        """Every assessment with TLE-only data must NOT claim Pc."""
        iss = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")
        conj_service = ConjunctionService()
        risk_service = RiskAssessmentService()

        thresholds = ScreeningThresholds(distance_km=1.0, time_step_seconds=60.0)
        events = conj_service.screen_pair(
            iss,
            iss,
            iss.epoch,
            iss.epoch + timedelta(minutes=5),
            thresholds,
        )

        for event in events:
            assessment = risk_service.assess_event(event)
            assert assessment.uncertainty_status == UncertaintyStatus.TLE_ONLY
            assert "NOT" in assessment.explanation
