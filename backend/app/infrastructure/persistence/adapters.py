"""SQLAlchemy async repository implementations.

Each adapter accepts an ``AsyncSession`` and implements the
corresponding repository Protocol from ``repositories.py``.
"""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.conjunction.models import ConjunctionEvent
from app.domain.orbital.models import IngestionRecord, TLERecord
from app.domain.risk.models import RiskAssessment, RiskLevel
from app.infrastructure.persistence.mappers import (
    conjunction_event_to_row,
    ingestion_record_to_row,
    risk_assessment_to_row,
    row_to_conjunction_event,
    row_to_ingestion_record,
    row_to_risk_assessment,
    row_to_tle_record,
    tle_record_to_row,
)
from app.infrastructure.persistence.tables import (
    ConjunctionEventRow,
    IngestionBatchRow,
    RiskAssessmentRow,
    TLERecordRow,
)

logger = logging.getLogger(__name__)

_ACTIONABLE_LEVELS = [
    RiskLevel.EMERGENCY.value,
    RiskLevel.HIGH.value,
    RiskLevel.ELEVATED.value,
]


class SQLAlchemyTLERepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, record: TLERecord, *, batch_id: str | None = None) -> str:
        row = tle_record_to_row(record, batch_id=batch_id)
        try:
            async with self._session.begin_nested():
                self._session.add(row)
                await self._session.flush()
        except IntegrityError:
            logger.debug(
                "Duplicate TLE skipped: norad_id=%d epoch=%s",
                record.norad_id,
                record.epoch,
            )
            return ""
        return row.id

    async def save_batch(
        self, records: list[TLERecord], *, batch_id: str | None = None
    ) -> int:
        saved = 0
        for record in records:
            row = tle_record_to_row(record, batch_id=batch_id)
            try:
                async with self._session.begin_nested():
                    self._session.add(row)
                    await self._session.flush()
                saved += 1
            except IntegrityError:
                logger.debug(
                    "Duplicate TLE skipped in batch: norad_id=%d epoch=%s",
                    record.norad_id,
                    record.epoch,
                )
        return saved

    async def get_latest(self, norad_id: int) -> TLERecord | None:
        stmt = (
            select(TLERecordRow)
            .where(TLERecordRow.norad_id == norad_id)
            .order_by(TLERecordRow.epoch.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_tle_record(row) if row else None

    async def get_by_epoch(self, norad_id: int, epoch: datetime) -> TLERecord | None:
        stmt = select(TLERecordRow).where(
            TLERecordRow.norad_id == norad_id,
            TLERecordRow.epoch == epoch,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_tle_record(row) if row else None

    async def list_by_object(
        self, norad_id: int, *, limit: int = 100
    ) -> list[TLERecord]:
        stmt = (
            select(TLERecordRow)
            .where(TLERecordRow.norad_id == norad_id)
            .order_by(TLERecordRow.epoch.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return [row_to_tle_record(r) for r in result.scalars().all()]


class SQLAlchemyIngestionBatchRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, record: IngestionRecord) -> str:
        row = ingestion_record_to_row(record)
        self._session.add(row)
        await self._session.flush()
        return row.id

    async def list_recent(self, *, limit: int = 20) -> list[IngestionRecord]:
        stmt = (
            select(IngestionBatchRow)
            .order_by(IngestionBatchRow.retrieved_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return [row_to_ingestion_record(r) for r in result.scalars().all()]


class SQLAlchemyConjunctionEventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, event: ConjunctionEvent) -> str:
        row = conjunction_event_to_row(event)
        try:
            async with self._session.begin_nested():
                self._session.add(row)
                await self._session.flush()
        except IntegrityError:
            logger.debug("Duplicate conjunction event skipped: %s", event.event_id)
            return ""
        return row.id

    async def get_by_event_id(self, event_id: str) -> ConjunctionEvent | None:
        stmt = select(ConjunctionEventRow).where(
            ConjunctionEventRow.event_id == event_id
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_conjunction_event(row) if row else None

    async def list_by_object(
        self,
        norad_id: int,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 100,
    ) -> list[ConjunctionEvent]:
        stmt = select(ConjunctionEventRow).where(
            (ConjunctionEventRow.primary_norad_id == norad_id)
            | (ConjunctionEventRow.secondary_norad_id == norad_id)
        )
        if start is not None:
            stmt = stmt.where(ConjunctionEventRow.tca >= start)
        if end is not None:
            stmt = stmt.where(ConjunctionEventRow.tca <= end)
        stmt = stmt.order_by(ConjunctionEventRow.tca.desc()).limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_conjunction_event(r) for r in result.scalars().all()]

    async def list_by_time_window(
        self, start: datetime, end: datetime, *, limit: int = 500
    ) -> list[ConjunctionEvent]:
        stmt = (
            select(ConjunctionEventRow)
            .where(
                ConjunctionEventRow.tca >= start,
                ConjunctionEventRow.tca <= end,
            )
            .order_by(ConjunctionEventRow.tca)
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return [row_to_conjunction_event(r) for r in result.scalars().all()]


class SQLAlchemyRiskAssessmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, assessment: RiskAssessment) -> str:
        row = risk_assessment_to_row(assessment)
        try:
            async with self._session.begin_nested():
                self._session.add(row)
                await self._session.flush()
        except IntegrityError:
            logger.debug(
                "Duplicate risk assessment skipped: %s", assessment.assessment_id
            )
            return ""
        return row.id

    async def get_by_assessment_id(self, assessment_id: str) -> RiskAssessment | None:
        stmt = select(RiskAssessmentRow).where(
            RiskAssessmentRow.assessment_id == assessment_id
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_risk_assessment(row) if row else None

    async def list_by_event(
        self, conjunction_event_id: str, *, limit: int = 50
    ) -> list[RiskAssessment]:
        stmt = (
            select(RiskAssessmentRow)
            .where(RiskAssessmentRow.conjunction_event_id == conjunction_event_id)
            .order_by(RiskAssessmentRow.assessed_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return [row_to_risk_assessment(r) for r in result.scalars().all()]

    async def list_actionable(
        self,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 100,
    ) -> list[RiskAssessment]:
        stmt = select(RiskAssessmentRow).where(
            RiskAssessmentRow.risk_level.in_(_ACTIONABLE_LEVELS)
        )
        if start is not None:
            stmt = stmt.where(RiskAssessmentRow.assessed_at >= start)
        if end is not None:
            stmt = stmt.where(RiskAssessmentRow.assessed_at <= end)
        stmt = stmt.order_by(RiskAssessmentRow.assessed_at.desc()).limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_risk_assessment(r) for r in result.scalars().all()]
