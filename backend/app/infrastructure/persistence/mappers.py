"""Bidirectional mapping between domain dataclasses and ORM rows.

The domain layer stays persistence-independent: these functions
are the only place that knows both the domain types and the ORM.
"""

from __future__ import annotations

from datetime import UTC, datetime


def _ensure_utc(dt: datetime) -> datetime:
    """Re-attach UTC if the backend (e.g. SQLite) stripped tzinfo."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


def _ensure_utc_or_none(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return _ensure_utc(dt)


from app.domain.conjunction.models import (
    ConjunctionClassification,
    ConjunctionEvent,
)
from app.domain.orbital.models import (
    CoordinateFrame,
    IngestionRecord,
    TLERecord,
    Vector3,
)
from app.domain.risk.models import (
    DataQualityFlag,
    RiskAssessment,
    RiskLevel,
    RiskMetrics,
    UncertaintyStatus,
)
from app.infrastructure.persistence.tables import (
    ConjunctionEventRow,
    IngestionBatchRow,
    RiskAssessmentRow,
    TLERecordRow,
)

# -- TLERecord ----------------------------------------------------------------


def tle_record_to_row(
    record: TLERecord, *, batch_id: str | None = None
) -> TLERecordRow:
    return TLERecordRow(
        norad_id=record.norad_id,
        batch_id=batch_id,
        epoch=record.epoch,
        line1=record.line1,
        line2=record.line2,
        name=record.name,
        inclination_deg=record.inclination_deg,
        raan_deg=record.raan_deg,
        eccentricity=record.eccentricity,
        arg_perigee_deg=record.arg_perigee_deg,
        mean_anomaly_deg=record.mean_anomaly_deg,
        mean_motion_rev_day=record.mean_motion_rev_day,
        bstar=record.bstar,
        mean_motion_dot=record.mean_motion_dot,
        mean_motion_ddot=record.mean_motion_ddot,
        ephemeris_type=record.ephemeris_type,
        element_set_number=record.element_set_number,
        revolution_number=record.revolution_number,
        classification=record.classification,
        intl_designator=record.intl_designator,
        source=record.source,
        retrieved_at=record.retrieved_at,
    )


def row_to_tle_record(row: TLERecordRow) -> TLERecord:
    return TLERecord(
        norad_id=row.norad_id,
        classification=row.classification,
        intl_designator=row.intl_designator,
        epoch=_ensure_utc(row.epoch),
        mean_motion_dot=row.mean_motion_dot,
        mean_motion_ddot=row.mean_motion_ddot,
        bstar=row.bstar,
        ephemeris_type=row.ephemeris_type,
        element_set_number=row.element_set_number,
        inclination_deg=row.inclination_deg,
        raan_deg=row.raan_deg,
        eccentricity=row.eccentricity,
        arg_perigee_deg=row.arg_perigee_deg,
        mean_anomaly_deg=row.mean_anomaly_deg,
        mean_motion_rev_day=row.mean_motion_rev_day,
        revolution_number=row.revolution_number,
        line1=row.line1,
        line2=row.line2,
        name=row.name,
        source=row.source,
        retrieved_at=_ensure_utc(row.retrieved_at),
    )


# -- IngestionBatch ------------------------------------------------------------


def ingestion_record_to_row(record: IngestionRecord) -> IngestionBatchRow:
    return IngestionBatchRow(
        source=record.source,
        retrieved_at=record.retrieved_at,
        total_records=record.total_records,
        valid_records=record.valid_records,
        rejected_records=record.rejected_records,
        stale_records=record.stale_records,
        duplicate_records=record.duplicate_records,
        status=record.status,
        errors=record.errors,
    )


def row_to_ingestion_record(row: IngestionBatchRow) -> IngestionRecord:
    return IngestionRecord(
        source=row.source,
        retrieved_at=_ensure_utc(row.retrieved_at),
        total_records=row.total_records,
        valid_records=row.valid_records,
        rejected_records=row.rejected_records,
        stale_records=row.stale_records,
        duplicate_records=row.duplicate_records,
        status=row.status,
        errors=row.errors if isinstance(row.errors, list) else [],
    )


# -- ConjunctionEvent ---------------------------------------------------------


def conjunction_event_to_row(event: ConjunctionEvent) -> ConjunctionEventRow:
    return ConjunctionEventRow(
        event_id=event.event_id,
        primary_norad_id=event.primary_norad_id,
        secondary_norad_id=event.secondary_norad_id,
        tca=event.tca,
        miss_distance_km=event.miss_distance_km,
        relative_velocity_km_s=event.relative_velocity_km_s,
        rel_pos_x=event.relative_position_at_tca.x,
        rel_pos_y=event.relative_position_at_tca.y,
        rel_pos_z=event.relative_position_at_tca.z,
        rel_vel_x=event.relative_velocity_at_tca.x,
        rel_vel_y=event.relative_velocity_at_tca.y,
        rel_vel_z=event.relative_velocity_at_tca.z,
        classification=event.classification.value,
        frame=event.frame.value,
        primary_tle_epoch=event.primary_tle_epoch,
        secondary_tle_epoch=event.secondary_tle_epoch,
        primary_tle_epoch_age_hours=event.primary_tle_epoch_age_hours,
        secondary_tle_epoch_age_hours=event.secondary_tle_epoch_age_hours,
        screening_start=event.screening_start,
        screening_end=event.screening_end,
        time_step_seconds=event.time_step_seconds,
        refinement_tolerance_seconds=event.refinement_tolerance_seconds,
    )


def row_to_conjunction_event(row: ConjunctionEventRow) -> ConjunctionEvent:
    return ConjunctionEvent(
        event_id=row.event_id,
        primary_norad_id=row.primary_norad_id,
        secondary_norad_id=row.secondary_norad_id,
        tca=_ensure_utc(row.tca),
        miss_distance_km=row.miss_distance_km,
        relative_velocity_km_s=row.relative_velocity_km_s,
        relative_position_at_tca=Vector3(
            x=row.rel_pos_x, y=row.rel_pos_y, z=row.rel_pos_z, units="km"
        ),
        relative_velocity_at_tca=Vector3(
            x=row.rel_vel_x, y=row.rel_vel_y, z=row.rel_vel_z, units="km/s"
        ),
        classification=ConjunctionClassification(row.classification),
        frame=CoordinateFrame(row.frame),
        primary_tle_epoch=_ensure_utc(row.primary_tle_epoch),
        secondary_tle_epoch=_ensure_utc(row.secondary_tle_epoch),
        primary_tle_epoch_age_hours=row.primary_tle_epoch_age_hours,
        secondary_tle_epoch_age_hours=row.secondary_tle_epoch_age_hours,
        screening_start=_ensure_utc(row.screening_start),
        screening_end=_ensure_utc(row.screening_end),
        time_step_seconds=row.time_step_seconds,
        refinement_tolerance_seconds=row.refinement_tolerance_seconds,
    )


# -- RiskAssessment ------------------------------------------------------------


def risk_assessment_to_row(assessment: RiskAssessment) -> RiskAssessmentRow:
    return RiskAssessmentRow(
        assessment_id=assessment.assessment_id,
        conjunction_event_id=assessment.conjunction_event_id,
        primary_norad_id=assessment.primary_norad_id,
        secondary_norad_id=assessment.secondary_norad_id,
        assessed_at=assessment.assessed_at,
        risk_level=assessment.risk_level.value,
        miss_distance_km=assessment.metrics.miss_distance_km,
        relative_velocity_km_s=assessment.metrics.relative_velocity_km_s,
        primary_tle_age_hours=assessment.metrics.primary_tle_age_hours,
        secondary_tle_age_hours=assessment.metrics.secondary_tle_age_hours,
        time_to_tca_hours=assessment.metrics.time_to_tca_hours,
        data_quality_flags=[f.value for f in assessment.data_quality_flags],
        uncertainty_status=assessment.uncertainty_status.value,
        explanation=assessment.explanation,
        methodology_version=assessment.methodology_version,
        tca=assessment.tca,
    )


def row_to_risk_assessment(row: RiskAssessmentRow) -> RiskAssessment:
    flags_raw = (
        row.data_quality_flags if isinstance(row.data_quality_flags, list) else []
    )
    return RiskAssessment(
        assessment_id=row.assessment_id,
        conjunction_event_id=row.conjunction_event_id,
        assessed_at=_ensure_utc(row.assessed_at),
        risk_level=RiskLevel(row.risk_level),
        metrics=RiskMetrics(
            miss_distance_km=row.miss_distance_km,
            relative_velocity_km_s=row.relative_velocity_km_s,
            primary_tle_age_hours=row.primary_tle_age_hours,
            secondary_tle_age_hours=row.secondary_tle_age_hours,
            time_to_tca_hours=row.time_to_tca_hours,
        ),
        data_quality_flags=[DataQualityFlag(f) for f in flags_raw],
        uncertainty_status=UncertaintyStatus(row.uncertainty_status),
        explanation=row.explanation,
        methodology_version=row.methodology_version,
        primary_norad_id=row.primary_norad_id,
        secondary_norad_id=row.secondary_norad_id,
        tca=_ensure_utc_or_none(row.tca),
    )
