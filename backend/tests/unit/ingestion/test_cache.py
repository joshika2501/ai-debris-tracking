"""Tests for the in-memory TLE cache."""

from __future__ import annotations

from app.domain.orbital.tle import parse_tle
from app.infrastructure.cache import InMemoryTLECache
from tests.fixtures.tle.sample_tles import (
    ISS_LINE1,
    ISS_LINE2,
    ISS_NORAD_ID,
    SAT40967_LINE1,
    SAT40967_LINE2,
    SAT40967_NORAD_ID,
)


def _make_iss_tle():
    return parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")


def _make_sat40967_tle():
    return parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")


class TestInMemoryTLECache:
    """In-memory cache stores and retrieves TLE records."""

    def test_put_and_get(self) -> None:
        cache = InMemoryTLECache(ttl_seconds=3600)
        tle = _make_iss_tle()
        cache.put(tle)
        assert cache.get(ISS_NORAD_ID) is not None
        assert cache.get(ISS_NORAD_ID).norad_id == ISS_NORAD_ID

    def test_get_returns_none_for_missing(self) -> None:
        cache = InMemoryTLECache()
        assert cache.get(99999) is None

    def test_put_many_counts_new_records(self) -> None:
        cache = InMemoryTLECache()
        tles = [_make_iss_tle(), _make_sat40967_tle()]
        new_count = cache.put_many(tles)
        assert new_count == 2

    def test_put_many_deduplicates(self) -> None:
        cache = InMemoryTLECache()
        tle = _make_iss_tle()
        cache.put_many([tle])
        new_count = cache.put_many([tle])
        assert new_count == 0

    def test_get_all_returns_all_entries(self) -> None:
        cache = InMemoryTLECache()
        cache.put_many([_make_iss_tle(), _make_sat40967_tle()])
        all_records = cache.get_all()
        norad_ids = {r.norad_id for r in all_records}
        assert norad_ids == {ISS_NORAD_ID, SAT40967_NORAD_ID}

    def test_size_reflects_entries(self) -> None:
        cache = InMemoryTLECache()
        assert cache.size() == 0
        cache.put(_make_iss_tle())
        assert cache.size() == 1

    def test_clear_empties_cache(self) -> None:
        cache = InMemoryTLECache()
        cache.put(_make_iss_tle())
        cache.clear()
        assert cache.size() == 0
        assert cache.get(ISS_NORAD_ID) is None

    def test_expired_entry_returns_none(self) -> None:
        cache = InMemoryTLECache(ttl_seconds=-1)
        cache.put(_make_iss_tle())
        assert cache.get(ISS_NORAD_ID) is None
