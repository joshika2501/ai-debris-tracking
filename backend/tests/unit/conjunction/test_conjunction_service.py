"""Tests for the conjunction screening service with real TLE propagation.

Uses the ISS and NORAD 40967 test fixtures.  Since these two objects
are in different orbital planes (ISS at 51.6° inclination, NORAD 40967
at 97.4°), their trajectories cross.  Whether they produce conjunction
events within a given window depends on the screening threshold and
window selection.

The tests are designed to verify service behaviour, not to predict
specific conjunction events.  We test:
    - Objects that are always far apart (threshold too tight).
    - Objects that may pass close (wide threshold, broad window).
    - Invalid inputs (end before start, missing data).
    - Classification thresholds.
    - Provenance fields.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.core.exceptions import ScreeningError
from app.domain.conjunction.models import (
    ConjunctionClassification,
    ScreeningThresholds,
)
from app.domain.orbital.models import CoordinateFrame
from app.domain.orbital.tle import parse_tle
from app.services.conjunction.service import ConjunctionService
from tests.fixtures.tle.sample_tles import (
    ISS_LINE1,
    ISS_LINE2,
    SAT40967_LINE1,
    SAT40967_LINE2,
)


def _iss_tle():
    return parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")


def _sat40967_tle():
    return parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")


class TestScreenPair:
    """Pairwise screening between two objects."""

    def test_no_events_with_tight_threshold(self) -> None:
        service = ConjunctionService()
        iss = _iss_tle()
        noaa = _sat40967_tle()
        start = iss.epoch
        end = start + timedelta(minutes=10)

        thresholds = ScreeningThresholds(
            distance_km=0.001,
            time_step_seconds=60.0,
        )
        events = service.screen_pair(iss, noaa, start, end, thresholds)
        assert len(events) == 0

    def test_events_with_very_wide_threshold(self) -> None:
        service = ConjunctionService()
        iss = _iss_tle()
        noaa = _sat40967_tle()
        start = iss.epoch
        end = start + timedelta(minutes=30)

        thresholds = ScreeningThresholds(
            distance_km=50000.0,
            time_step_seconds=60.0,
        )
        events = service.screen_pair(iss, noaa, start, end, thresholds)
        assert len(events) > 0

    def test_events_have_provenance(self) -> None:
        service = ConjunctionService()
        iss = _iss_tle()
        noaa = _sat40967_tle()
        start = iss.epoch
        end = start + timedelta(minutes=30)

        thresholds = ScreeningThresholds(distance_km=50000.0)
        events = service.screen_pair(iss, noaa, start, end, thresholds)

        for event in events:
            assert event.primary_norad_id == iss.norad_id
            assert event.secondary_norad_id == noaa.norad_id
            assert event.screening_start == start
            assert event.screening_end == end
            assert event.time_step_seconds == thresholds.time_step_seconds
            assert event.primary_tle_epoch == iss.epoch
            assert event.secondary_tle_epoch == noaa.epoch

    def test_end_before_start_raises(self) -> None:
        service = ConjunctionService()
        iss = _iss_tle()
        noaa = _sat40967_tle()
        start = iss.epoch
        end = start - timedelta(hours=1)

        with pytest.raises(ScreeningError, match="after start"):
            service.screen_pair(iss, noaa, start, end)

    def test_equal_start_end_raises(self) -> None:
        service = ConjunctionService()
        iss = _iss_tle()
        noaa = _sat40967_tle()
        t = iss.epoch

        with pytest.raises(ScreeningError, match="after start"):
            service.screen_pair(iss, noaa, t, t)

    def test_naive_timestamps_treated_as_utc(self) -> None:
        service = ConjunctionService()
        iss = _iss_tle()
        noaa = _sat40967_tle()
        start = iss.epoch.replace(tzinfo=None)
        end = start + timedelta(minutes=10)

        thresholds = ScreeningThresholds(distance_km=0.001)
        events = service.screen_pair(iss, noaa, start, end, thresholds)
        assert isinstance(events, list)


class TestScreenAllPairs:
    """Multi-object screening."""

    def test_single_pair(self) -> None:
        service = ConjunctionService()
        tles = [_iss_tle(), _sat40967_tle()]
        start = tles[0].epoch
        end = start + timedelta(minutes=10)

        thresholds = ScreeningThresholds(distance_km=0.001)
        result = service.screen_all_pairs(tles, start, end, thresholds)

        assert result.pairs_screened == 1
        assert result.screening_start == start
        assert result.screening_end == end

    def test_three_objects_gives_three_pairs(self) -> None:
        service = ConjunctionService()
        iss = _iss_tle()
        noaa = _sat40967_tle()
        iss2 = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS-clone")

        tles = [iss, noaa, iss2]
        start = iss.epoch
        end = start + timedelta(minutes=5)

        thresholds = ScreeningThresholds(distance_km=0.001)
        result = service.screen_all_pairs(tles, start, end, thresholds)

        assert result.pairs_screened == 3

    def test_empty_list(self) -> None:
        service = ConjunctionService()
        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = start + timedelta(hours=1)

        result = service.screen_all_pairs([], start, end)

        assert result.pairs_screened == 0
        assert len(result.events) == 0


class TestClassification:
    """Screening threshold classification."""

    def test_critical(self) -> None:
        t = ScreeningThresholds(critical_km=1.0, warning_km=5.0, watch_km=10.0)
        assert t.classify(0.5) == ConjunctionClassification.CRITICAL

    def test_warning(self) -> None:
        t = ScreeningThresholds(critical_km=1.0, warning_km=5.0, watch_km=10.0)
        assert t.classify(3.0) == ConjunctionClassification.WARNING

    def test_watch(self) -> None:
        t = ScreeningThresholds(critical_km=1.0, warning_km=5.0, watch_km=10.0)
        assert t.classify(7.0) == ConjunctionClassification.WATCH

    def test_nominal(self) -> None:
        t = ScreeningThresholds(critical_km=1.0, warning_km=5.0, watch_km=10.0)
        assert t.classify(15.0) == ConjunctionClassification.NOMINAL

    def test_exactly_at_boundary_is_next_level(self) -> None:
        t = ScreeningThresholds(critical_km=1.0, warning_km=5.0, watch_km=10.0)
        assert t.classify(1.0) == ConjunctionClassification.WARNING
        assert t.classify(5.0) == ConjunctionClassification.WATCH
        assert t.classify(10.0) == ConjunctionClassification.NOMINAL


class TestComputeRelativeStateAt:
    """Service-level relative state computation."""

    def test_returns_relative_state(self) -> None:
        service = ConjunctionService()
        iss = _iss_tle()
        noaa = _sat40967_tle()

        rel = service.compute_relative_state_at(iss, noaa, iss.epoch)

        assert rel.primary_norad_id == iss.norad_id
        assert rel.secondary_norad_id == noaa.norad_id
        assert rel.range_km > 0.0
        assert rel.frame == CoordinateFrame.TEME

    def test_same_object_gives_zero_range(self) -> None:
        service = ConjunctionService()
        iss = _iss_tle()

        rel = service.compute_relative_state_at(iss, iss, iss.epoch)

        assert rel.range_km == pytest.approx(0.0, abs=1e-6)
