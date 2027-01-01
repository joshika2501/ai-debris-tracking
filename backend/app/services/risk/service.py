"""Risk assessment service — orchestrates conjunction risk analysis.

Consumes validated ConjunctionEvent objects from the conjunction
screening module and produces risk assessments with full provenance,
data quality indicators, and human-readable explanations.

Scientific scope:
    This service performs GEOMETRIC risk assessment.  It classifies
    conjunction events by miss distance, relative velocity, and data
    quality.  It does NOT compute collision probability (Pc).

    Every assessment carries:
        - methodology_version: identifies the classification algorithm
        - uncertainty_status: transparently states what data is available
        - explanation: human-readable rationale for the classification

    See domain/risk/models.py for full scientific boundaries.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from app.domain.conjunction.models import ConjunctionEvent
from app.domain.risk.assessment import (
    assess_data_quality,
    build_explanation,
    classify_risk,
    determine_uncertainty_status,
)
from app.domain.risk.models import (
    METHODOLOGY_VERSION,
    BatchRiskResult,
    RiskAssessment,
    RiskMetrics,
    RiskThresholds,
)

logger = logging.getLogger(__name__)


class RiskAssessmentService:
    """Produces risk assessments from conjunction events."""

    def __init__(
        self,
        thresholds: RiskThresholds | None = None,
    ) -> None:
        self._thresholds = thresholds or RiskThresholds()

    def assess_event(
        self,
        event: ConjunctionEvent,
        *,
        thresholds: RiskThresholds | None = None,
        has_covariance: bool = False,
        covariance_validated: bool = False,
        assessment_time: datetime | None = None,
    ) -> RiskAssessment:
        """Produce a risk assessment for a single conjunction event.

        Parameters
        ----------
        event:
            A validated ConjunctionEvent from the screening module.
        thresholds:
            Optional override for risk classification thresholds.
        has_covariance:
            Whether covariance data is available for this event.
            For TLE-only sources, this is always False.
        covariance_validated:
            Whether available covariance has been validated.
        assessment_time:
            Override for the assessment timestamp (for testing).
        """
        thresholds = thresholds or self._thresholds
        now = assessment_time or datetime.now(UTC)

        data_quality_flags = assess_data_quality(event, thresholds)

        uncertainty_status = determine_uncertainty_status(
            has_covariance=has_covariance,
            covariance_validated=covariance_validated,
        )

        risk_level = classify_risk(event, thresholds, data_quality_flags)

        time_to_tca = (event.tca - now).total_seconds() / 3600.0

        metrics = RiskMetrics(
            miss_distance_km=event.miss_distance_km,
            relative_velocity_km_s=event.relative_velocity_km_s,
            primary_tle_age_hours=event.primary_tle_epoch_age_hours,
            secondary_tle_age_hours=event.secondary_tle_epoch_age_hours,
            time_to_tca_hours=time_to_tca,
        )

        explanation = build_explanation(
            risk_level, metrics, data_quality_flags, uncertainty_status
        )

        return RiskAssessment(
            assessment_id=str(uuid.uuid4()),
            conjunction_event_id=event.event_id,
            assessed_at=now,
            risk_level=risk_level,
            metrics=metrics,
            data_quality_flags=data_quality_flags,
            uncertainty_status=uncertainty_status,
            explanation=explanation,
            methodology_version=METHODOLOGY_VERSION,
            primary_norad_id=event.primary_norad_id,
            secondary_norad_id=event.secondary_norad_id,
            tca=event.tca,
        )

    def assess_batch(
        self,
        events: list[ConjunctionEvent],
        *,
        thresholds: RiskThresholds | None = None,
        assessment_time: datetime | None = None,
    ) -> BatchRiskResult:
        """Assess risk for multiple conjunction events.

        Failures on individual events do not stop assessment of others.
        """
        thresholds = thresholds or self._thresholds
        assessments: list[RiskAssessment] = []
        errors: list[str] = []

        for event in events:
            try:
                assessment = self.assess_event(
                    event,
                    thresholds=thresholds,
                    assessment_time=assessment_time,
                )
                assessments.append(assessment)
            except (ValueError, TypeError) as exc:
                errors.append(f"Event {event.event_id}: {exc}")

        actionable_count = sum(1 for a in assessments if a.is_actionable)

        return BatchRiskResult(
            assessments=assessments,
            total_assessed=len(assessments),
            actionable_count=actionable_count,
            errors=errors,
            methodology_version=METHODOLOGY_VERSION,
        )
