"""Ingestion service — orchestrates TLE retrieval, validation and caching.

This service coordinates the provider adapter, TLE validation, and cache
without containing any scientific computation or HTTP-specific logic.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from app.core.exceptions import DebrisAIError
from app.domain.orbital.models import IngestionRecord, TLERecord
from app.infrastructure.cache import TLECache
from app.infrastructure.providers.base import TLEProvider

logger = logging.getLogger(__name__)


class IngestionService:
    """Orchestrates TLE ingestion from external providers into the cache."""

    def __init__(self, provider: TLEProvider, cache: TLECache) -> None:
        self._provider = provider
        self._cache = cache

    async def ingest_group(
        self,
        group: str,
        *,
        stale_threshold_hours: float = 168.0,
    ) -> IngestionRecord:
        """Fetch, validate and cache TLE records for a satellite group.

        Parameters
        ----------
        group:
            Provider-specific group name (e.g. ``"stations"``).
        stale_threshold_hours:
            TLEs with epochs older than this are counted as stale but
            still cached (they may be the best available data).

        Returns an ``IngestionRecord`` summarising the operation.
        """
        errors: list[str] = []
        retrieved_at = datetime.now(UTC)

        try:
            records = await self._provider.fetch_tle_group(group)
        except (DebrisAIError, OSError, ValueError) as exc:
            logger.error(
                "Provider '%s' failed for group '%s': %s",
                self._provider.name,
                group,
                exc,
            )
            return IngestionRecord(
                source=f"{self._provider.name}:{group}",
                retrieved_at=retrieved_at,
                total_records=0,
                valid_records=0,
                rejected_records=0,
                stale_records=0,
                duplicate_records=0,
                errors=[str(exc)],
                status="error",
            )

        stale_count = sum(
            1 for r in records if r.epoch_age_hours > stale_threshold_hours
        )
        new_count = self._cache.put_many(records)
        duplicate_count = len(records) - new_count

        if stale_count > 0:
            logger.warning(
                "%d of %d records from '%s:%s' have stale epochs (>%.0f hours).",
                stale_count,
                len(records),
                self._provider.name,
                group,
                stale_threshold_hours,
            )

        logger.info(
            "Ingested %d records from '%s:%s' (%d new, %d duplicates, %d stale).",
            len(records),
            self._provider.name,
            group,
            new_count,
            duplicate_count,
            stale_count,
        )

        return IngestionRecord(
            source=f"{self._provider.name}:{group}",
            retrieved_at=retrieved_at,
            total_records=len(records),
            valid_records=len(records),
            rejected_records=0,
            stale_records=stale_count,
            duplicate_records=duplicate_count,
            errors=errors,
            status="ok",
        )

    async def ingest_single(self, norad_id: int) -> TLERecord | None:
        """Fetch and cache a single TLE by NORAD ID.

        Returns the TLERecord if found, None otherwise.
        """
        record = await self._provider.fetch_tle_by_norad_id(norad_id)
        if record is not None:
            self._cache.put(record)
        return record

    def get_cached(self, norad_id: int) -> TLERecord | None:
        """Retrieve a TLE from cache without hitting the provider."""
        return self._cache.get(norad_id)

    def get_all_cached(self) -> list[TLERecord]:
        """Return all non-expired cached TLEs."""
        return self._cache.get_all()

    def cache_size(self) -> int:
        """Number of cached TLE records."""
        return self._cache.size()
