"""Integration test: full TLE→propagation→conjunction pipeline.

Verifies that the conjunction screening service correctly identifies
(or does not identify) geometric events when fed through the full
stack from TLE parsing to event classification.

Scientific note:
    These tests verify system behaviour, not astrophysical predictions.
    The ISS and NORAD 40967 fixture TLEs have different orbital planes
    (~51.6° vs ~97.4°), so their ground tracks cross but whether
    they produce close approaches within a given short window depends
    on the specific epoch and threshold.
"""

from __future__ import annotations

from datetime import timedelta

from app.domain.conjunction.models import (
    ConjunctionClassification,
    ScreeningThresholds,
)
from app.domain.orbital.tle import parse_tle
from app.services.conjunction.service import ConjunctionService
from tests.fixtures.tle.sample_tles import (
    ISS_LINE1,
    ISS_LINE2,
    SAT40967_LINE1,
    SAT40967_LINE2,
)


class TestFullScreeningPipeline:
    """End-to-end conjunction screening from TLE data."""

    def test_self_conjunction_zero_distance(self) -> None:
        """An object screened against itself should show zero miss distance."""
        iss = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")
        service = ConjunctionService()

        thresholds = ScreeningThresholds(
            distance_km=1.0,
            time_step_seconds=60.0,
        )

        events = service.screen_pair(
            iss,
            iss,
            iss.epoch,
            iss.epoch + timedelta(minutes=5),
            thresholds,
        )

        assert len(events) > 0
        for event in events:
            assert event.miss_distance_km < 0.001
            assert event.classification == ConjunctionClassification.CRITICAL

    def test_wide_threshold_captures_all_passes(self) -> None:
        """With a threshold larger than Earth diameter, every timestep is below threshold."""
        iss = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")
        noaa = parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")
        service = ConjunctionService()

        thresholds = ScreeningThresholds(
            distance_km=50000.0,
            time_step_seconds=60.0,
        )

        result = service.screen_all_pairs(
            [iss, noaa],
            iss.epoch,
            iss.epoch + timedelta(minutes=20),
            thresholds,
        )

        assert result.pairs_screened == 1
        assert result.events_after_refinement > 0

    def test_event_tca_within_screening_window(self) -> None:
        """Every event's TCA should fall within the screening window."""
        iss = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")
        noaa = parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")
        service = ConjunctionService()
        start = iss.epoch
        end = start + timedelta(minutes=30)

        thresholds = ScreeningThresholds(distance_km=50000.0)
        events = service.screen_pair(iss, noaa, start, end, thresholds)

        for event in events:
            assert start <= event.tca <= end + timedelta(seconds=120)

    def test_miss_distance_non_negative(self) -> None:
        """Miss distance should always be >= 0."""
        iss = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")
        noaa = parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")
        service = ConjunctionService()
        start = iss.epoch
        end = start + timedelta(minutes=20)

        thresholds = ScreeningThresholds(distance_km=50000.0)
        events = service.screen_pair(iss, noaa, start, end, thresholds)

        for event in events:
            assert event.miss_distance_km >= 0.0

    def test_event_frames_are_teme(self) -> None:
        """All events should report the TEME frame."""
        iss = parse_tle(ISS_LINE1, ISS_LINE2, name="ISS")
        noaa = parse_tle(SAT40967_LINE1, SAT40967_LINE2, name="NORAD 40967")
        service = ConjunctionService()
        start = iss.epoch
        end = start + timedelta(minutes=20)

        thresholds = ScreeningThresholds(distance_km=50000.0)
        events = service.screen_pair(iss, noaa, start, end, thresholds)

        from app.domain.orbital.models import CoordinateFrame

        for event in events:
            assert event.frame == CoordinateFrame.TEME
