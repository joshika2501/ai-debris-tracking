"""Repository Protocol interfaces for persistence.

Each protocol defines the contract that the service layer depends on.
Implementations are in ``adapters.py``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from app.domain.conjunction.models import ConjunctionEvent
from app.domain.orbital.models import IngestionRecord, TLERecord
from app.domain.risk.models import RiskAssessment


class TLERepository(Protocol):
    async def save(self, record: TLERecord, *, batch_id: str | None = None) -> str:
        """Persist a TLE record. Returns the row id. Skips duplicates."""
        ...

    async def save_batch(
        self, records: list[TLERecord], *, batch_id: str | None = None
    ) -> int:
        """Persist multiple TLE records. Returns count of new rows."""
        ...

    async def get_latest(self, norad_id: int) -> TLERecord | None:
        """Return the most recent TLE for the given NORAD ID."""
        ...

    async def get_by_epoch(self, norad_id: int, epoch: datetime) -> TLERecord | None:
        """Return a specific TLE by NORAD ID and epoch."""
        ...

    async def list_by_object(
        self, norad_id: int, *, limit: int = 100
    ) -> list[TLERecord]:
        """Return recent TLEs for an object, newest epoch first."""
        ...


class IngestionBatchRepository(Protocol):
    async def save(self, record: IngestionRecord) -> str:
        """Persist an ingestion batch record. Returns the row id."""
        ...

    async def list_recent(self, *, limit: int = 20) -> list[IngestionRecord]:
        """Return recent ingestion batches, newest first."""
        ...


class ConjunctionEventRepository(Protocol):
    async def save(self, event: ConjunctionEvent) -> str:
        """Persist a conjunction event. Returns the row id. Skips duplicates."""
        ...

    async def get_by_event_id(self, event_id: str) -> ConjunctionEvent | None:
        """Return a conjunction event by its domain event_id."""
        ...

    async def list_by_object(
        self,
        norad_id: int,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 100,
    ) -> list[ConjunctionEvent]:
        """Return events involving this NORAD ID, optionally filtered by TCA window."""
        ...

    async def list_by_time_window(
        self, start: datetime, end: datetime, *, limit: int = 500
    ) -> list[ConjunctionEvent]:
        """Return events within a TCA window."""
        ...


class RiskAssessmentRepository(Protocol):
    async def save(self, assessment: RiskAssessment) -> str:
        """Persist a risk assessment. Returns the row id. Skips duplicates."""
        ...

    async def get_by_assessment_id(self, assessment_id: str) -> RiskAssessment | None:
        """Return an assessment by its domain assessment_id."""
        ...

    async def list_by_event(
        self, conjunction_event_id: str, *, limit: int = 50
    ) -> list[RiskAssessment]:
        """Return assessments for a conjunction event."""
        ...

    async def list_actionable(
        self,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 100,
    ) -> list[RiskAssessment]:
        """Return actionable assessments (EMERGENCY, HIGH, ELEVATED)."""
        ...
