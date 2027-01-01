"""In-memory TLE cache with time-to-live.

Stores validated TLE records keyed by NORAD catalog number.  Entries
expire after a configurable TTL (default: 2 hours, matching CelesTrak's
update cycle).

The cache is behind a Protocol so it can be replaced with Redis or a
database-backed implementation without changing the service layer.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Protocol

from app.domain.orbital.models import TLERecord

logger = logging.getLogger(__name__)


class TLECache(Protocol):
    """Interface for TLE record caching."""

    def get(self, norad_id: int) -> TLERecord | None:
        """Return the cached TLE, or None if missing or expired."""
        ...

    def get_all(self) -> list[TLERecord]:
        """Return all non-expired cached TLEs."""
        ...

    def put(self, record: TLERecord) -> None:
        """Store or update a TLE record."""
        ...

    def put_many(self, records: list[TLERecord]) -> int:
        """Store multiple records. Returns the count of new/updated entries."""
        ...

    def size(self) -> int:
        """Number of non-expired entries."""
        ...

    def clear(self) -> None:
        """Remove all entries."""
        ...


class InMemoryTLECache:
    """Dict-backed TLE cache with per-entry TTL.

    Thread safety: not thread-safe.  For single-process uvicorn with
    async handlers this is fine.  A multi-worker deployment would need
    a shared cache (Redis).
    """

    def __init__(self, ttl_seconds: int = 7200) -> None:
        self._ttl_seconds = ttl_seconds
        self._store: dict[int, tuple[TLERecord, datetime]] = {}

    def get(self, norad_id: int) -> TLERecord | None:
        entry = self._store.get(norad_id)
        if entry is None:
            return None
        record, stored_at = entry
        if self._is_expired(stored_at):
            del self._store[norad_id]
            return None
        return record

    def get_all(self) -> list[TLERecord]:
        self._evict_expired()
        return [record for record, _ in self._store.values()]

    def put(self, record: TLERecord) -> None:
        self._store[record.norad_id] = (record, datetime.now(UTC))

    def put_many(self, records: list[TLERecord]) -> int:
        now = datetime.now(UTC)
        new_count = 0
        for record in records:
            existing = self._store.get(record.norad_id)
            if existing is None or existing[0].epoch < record.epoch:
                self._store[record.norad_id] = (record, now)
                new_count += 1
        return new_count

    def size(self) -> int:
        self._evict_expired()
        return len(self._store)

    def clear(self) -> None:
        self._store.clear()

    def _is_expired(self, stored_at: datetime) -> bool:
        age = (datetime.now(UTC) - stored_at).total_seconds()
        return age > self._ttl_seconds

    def _evict_expired(self) -> None:
        now = datetime.now(UTC)
        expired = [
            norad_id
            for norad_id, (_, stored_at) in self._store.items()
            if (now - stored_at).total_seconds() > self._ttl_seconds
        ]
        for norad_id in expired:
            del self._store[norad_id]
