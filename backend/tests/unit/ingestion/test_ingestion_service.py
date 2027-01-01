"""Tests for the ingestion service with mocked provider."""

from __future__ import annotations

import pytest

from app.domain.orbital.models import TLERecord
from app.domain.orbital.tle import parse_tle
from app.infrastructure.cache import InMemoryTLECache
from app.services.ingestion.service import IngestionService
from tests.fixtures.tle.sample_tles import (
    ISS_LINE1,
    ISS_LINE2,
    ISS_NORAD_ID,
    SAT40967_LINE1,
    SAT40967_LINE2,
)


class FakeProvider:
    """Test double that returns controlled TLE data without network access."""

    def __init__(
        self, records: list[TLERecord] | None = None, error: Exception | None = None
    ):
        self._records = records or []
        self._error = error
        self.fetch_count = 0

    @property
    def name(self) -> str:
        return "fake"

    async def fetch_tle_group(self, group: str) -> list[TLERecord]:
        self.fetch_count += 1
        if self._error:
            raise self._error
        return self._records

    async def fetch_tle_by_norad_id(self, norad_id: int) -> TLERecord | None:
        self.fetch_count += 1
        if self._error:
            raise self._error
        for r in self._records:
            if r.norad_id == norad_id:
                return r
        return None


def _iss_tle() -> TLERecord:
    return parse_tle(ISS_LINE1, ISS_LINE2, name="ISS", source="fake:test")


def _sat40967_tle() -> TLERecord:
    return parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967", source="fake:test")


class TestIngestionService:
    """Ingestion service orchestration with mocked providers."""

    @pytest.mark.anyio
    async def test_ingest_group_stores_records_in_cache(self) -> None:
        provider = FakeProvider(records=[_iss_tle(), _sat40967_tle()])
        cache = InMemoryTLECache()
        service = IngestionService(provider, cache)

        result = await service.ingest_group("test")

        assert result.status == "ok"
        assert result.total_records == 2
        assert result.valid_records == 2
        assert cache.size() == 2

    @pytest.mark.anyio
    async def test_ingest_group_reports_provider_error(self) -> None:
        from app.core.exceptions import ProviderError

        provider = FakeProvider(error=ProviderError("offline"))
        cache = InMemoryTLECache()
        service = IngestionService(provider, cache)

        result = await service.ingest_group("test")

        assert result.status == "error"
        assert len(result.errors) > 0
        assert cache.size() == 0

    @pytest.mark.anyio
    async def test_ingest_empty_response(self) -> None:
        provider = FakeProvider(records=[])
        cache = InMemoryTLECache()
        service = IngestionService(provider, cache)

        result = await service.ingest_group("test")

        assert result.status == "ok"
        assert result.total_records == 0

    @pytest.mark.anyio
    async def test_ingest_single_caches_record(self) -> None:
        provider = FakeProvider(records=[_iss_tle()])
        cache = InMemoryTLECache()
        service = IngestionService(provider, cache)

        record = await service.ingest_single(ISS_NORAD_ID)

        assert record is not None
        assert record.norad_id == ISS_NORAD_ID
        assert cache.get(ISS_NORAD_ID) is not None

    @pytest.mark.anyio
    async def test_ingest_single_returns_none_for_missing(self) -> None:
        provider = FakeProvider(records=[])
        cache = InMemoryTLECache()
        service = IngestionService(provider, cache)

        record = await service.ingest_single(99999)

        assert record is None

    @pytest.mark.anyio
    async def test_duplicate_records_counted(self) -> None:
        iss = _iss_tle()
        provider = FakeProvider(records=[iss])
        cache = InMemoryTLECache()
        cache.put(iss)
        service = IngestionService(provider, cache)

        result = await service.ingest_group("test")

        assert result.duplicate_records == 1

    def test_get_cached_returns_stored_record(self) -> None:
        provider = FakeProvider()
        cache = InMemoryTLECache()
        cache.put(_iss_tle())
        service = IngestionService(provider, cache)

        record = service.get_cached(ISS_NORAD_ID)

        assert record is not None
        assert record.norad_id == ISS_NORAD_ID

    def test_get_all_cached(self) -> None:
        provider = FakeProvider()
        cache = InMemoryTLECache()
        cache.put_many([_iss_tle(), _sat40967_tle()])
        service = IngestionService(provider, cache)

        all_records = service.get_all_cached()

        assert len(all_records) == 2
