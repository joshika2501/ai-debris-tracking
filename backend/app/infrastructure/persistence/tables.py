"""SQLAlchemy ORM table definitions.

Maps to the five persistent entities approved in the ER design:
    orbital_objects, tle_records, ingestion_batches,
    conjunction_events, risk_assessments.

model_versions is defined but left unpopulated until Phase 6.

Each table uses UUID primary keys, TIMESTAMPTZ for all temporal
columns, and explicit constraints to prevent duplicates.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

BigJSON = postgresql.JSONB().with_variant(sqlite.JSON(), "sqlite")


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class OrbitalObjectRow(Base):
    __tablename__ = "orbital_objects"

    norad_id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=False
    )
    name: Mapped[str] = mapped_column(String(128), default="")
    intl_designator: Mapped[str] = mapped_column(String(16), default="")
    classification: Mapped[str] = mapped_column(String(1), default="U")
    object_type: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )


class TLERecordRow(Base):
    __tablename__ = "tle_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    norad_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    batch_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    epoch: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    line1: Mapped[str] = mapped_column(Text, nullable=False)
    line2: Mapped[str] = mapped_column(Text, nullable=False)
    name: Mapped[str] = mapped_column(String(128), default="")
    inclination_deg: Mapped[float] = mapped_column(Float, nullable=False)
    raan_deg: Mapped[float] = mapped_column(Float, nullable=False)
    eccentricity: Mapped[float] = mapped_column(Float, nullable=False)
    arg_perigee_deg: Mapped[float] = mapped_column(Float, nullable=False)
    mean_anomaly_deg: Mapped[float] = mapped_column(Float, nullable=False)
    mean_motion_rev_day: Mapped[float] = mapped_column(Float, nullable=False)
    bstar: Mapped[float] = mapped_column(Float, nullable=False)
    mean_motion_dot: Mapped[float] = mapped_column(Float, default=0.0)
    mean_motion_ddot: Mapped[float] = mapped_column(Float, default=0.0)
    ephemeris_type: Mapped[int] = mapped_column(Integer, default=0)
    element_set_number: Mapped[int] = mapped_column(Integer, default=0)
    revolution_number: Mapped[int] = mapped_column(Integer, default=0)
    classification: Mapped[str] = mapped_column(String(1), default="U")
    intl_designator: Mapped[str] = mapped_column(String(16), default="")
    source: Mapped[str] = mapped_column(String(64), default="")
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    __table_args__ = (
        UniqueConstraint("norad_id", "epoch", name="uq_tle_norad_epoch"),
        Index("ix_tle_norad_epoch_desc", "norad_id", epoch.desc()),
    )


class IngestionBatchRow(Base):
    __tablename__ = "ingestion_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source: Mapped[str] = mapped_column(String(128), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    total_records: Mapped[int] = mapped_column(Integer, default=0)
    valid_records: Mapped[int] = mapped_column(Integer, default=0)
    rejected_records: Mapped[int] = mapped_column(Integer, default=0)
    stale_records: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_records: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="ok")
    errors: Mapped[dict] = mapped_column(BigJSON, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )


class ConjunctionEventRow(Base):
    __tablename__ = "conjunction_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    event_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    primary_norad_id: Mapped[int] = mapped_column(Integer, nullable=False)
    secondary_norad_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tca: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    miss_distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    relative_velocity_km_s: Mapped[float] = mapped_column(Float, nullable=False)
    rel_pos_x: Mapped[float] = mapped_column(Float, nullable=False)
    rel_pos_y: Mapped[float] = mapped_column(Float, nullable=False)
    rel_pos_z: Mapped[float] = mapped_column(Float, nullable=False)
    rel_vel_x: Mapped[float] = mapped_column(Float, nullable=False)
    rel_vel_y: Mapped[float] = mapped_column(Float, nullable=False)
    rel_vel_z: Mapped[float] = mapped_column(Float, nullable=False)
    classification: Mapped[str] = mapped_column(String(16), nullable=False)
    frame: Mapped[str] = mapped_column(String(16), nullable=False)
    primary_tle_epoch: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    secondary_tle_epoch: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    primary_tle_epoch_age_hours: Mapped[float] = mapped_column(Float, nullable=False)
    secondary_tle_epoch_age_hours: Mapped[float] = mapped_column(Float, nullable=False)
    screening_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    screening_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    time_step_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    refinement_tolerance_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    __table_args__ = (
        Index("ix_conj_primary_tca", "primary_norad_id", "tca"),
        Index("ix_conj_secondary_tca", "secondary_norad_id", "tca"),
        Index("ix_conj_tca", "tca"),
        Index("ix_conj_miss_distance", "miss_distance_km"),
    )


class RiskAssessmentRow(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    assessment_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    conjunction_event_id: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )
    primary_norad_id: Mapped[int] = mapped_column(Integer, default=0)
    secondary_norad_id: Mapped[int] = mapped_column(Integer, default=0)
    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    risk_level: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    miss_distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    relative_velocity_km_s: Mapped[float] = mapped_column(Float, nullable=False)
    primary_tle_age_hours: Mapped[float] = mapped_column(Float, nullable=False)
    secondary_tle_age_hours: Mapped[float] = mapped_column(Float, nullable=False)
    time_to_tca_hours: Mapped[float] = mapped_column(Float, nullable=False)
    data_quality_flags: Mapped[dict] = mapped_column(BigJSON, nullable=False)
    uncertainty_status: Mapped[str] = mapped_column(String(32), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    methodology_version: Mapped[str] = mapped_column(String(32), nullable=False)
    tca: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    __table_args__ = (Index("ix_risk_assessed_at", "assessed_at"),)


class ModelVersionRow(Base):
    __tablename__ = "model_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    framework: Mapped[str] = mapped_column(String(32), default="")
    metrics: Mapped[dict] = mapped_column(BigJSON, default=dict)
    feature_names: Mapped[dict] = mapped_column(BigJSON, default=list)
    artifact_path: Mapped[str] = mapped_column(String(256), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    trained_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )
