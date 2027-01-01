"""Tests for conjunction screening geometry — relative state and window detection."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import pytest

from app.domain.conjunction.screening import (
    compute_relative_state,
    find_candidate_windows,
    golden_section_minimize,
    relative_speed,
)
from app.domain.orbital.models import CoordinateFrame, OrbitalState, Vector3


def _make_state(
    norad_id: int,
    px: float,
    py: float,
    pz: float,
    vx: float = 0.0,
    vy: float = 0.0,
    vz: float = 0.0,
    timestamp: datetime | None = None,
    frame: CoordinateFrame = CoordinateFrame.TEME,
) -> OrbitalState:
    ts = timestamp or datetime(2024, 6, 1, 12, 0, 0, tzinfo=UTC)
    return OrbitalState(
        norad_id=norad_id,
        timestamp=ts,
        position=Vector3(x=px, y=py, z=pz, units="km"),
        velocity=Vector3(x=vx, y=vy, z=vz, units="km/s"),
        frame=frame,
        tle_epoch=ts,
        tle_epoch_age_hours=0.0,
    )


class TestComputeRelativeState:
    """Relative position and velocity computation."""

    def test_identical_positions_give_zero_range(self) -> None:
        a = _make_state(1, 7000.0, 0.0, 0.0)
        b = _make_state(2, 7000.0, 0.0, 0.0)
        _, _, range_km, _ = compute_relative_state(a, b)
        assert range_km == pytest.approx(0.0, abs=1e-10)

    def test_known_distance(self) -> None:
        a = _make_state(1, 7000.0, 0.0, 0.0)
        b = _make_state(2, 7003.0, 4.0, 0.0)
        _, _, range_km, _ = compute_relative_state(a, b)
        expected = math.sqrt(9.0 + 16.0)
        assert range_km == pytest.approx(expected)

    def test_relative_position_direction(self) -> None:
        a = _make_state(1, 7000.0, 0.0, 0.0)
        b = _make_state(2, 7010.0, 0.0, 0.0)
        rel_pos, _, _, _ = compute_relative_state(a, b)
        assert rel_pos.x == pytest.approx(10.0)
        assert rel_pos.y == pytest.approx(0.0)
        assert rel_pos.z == pytest.approx(0.0)

    def test_relative_velocity(self) -> None:
        a = _make_state(1, 7000.0, 0.0, 0.0, vx=7.5, vy=0.0)
        b = _make_state(2, 7010.0, 0.0, 0.0, vx=7.0, vy=1.0)
        _, rel_vel, _, _ = compute_relative_state(a, b)
        assert rel_vel.x == pytest.approx(-0.5)
        assert rel_vel.y == pytest.approx(1.0)

    def test_range_rate_approaching(self) -> None:
        a = _make_state(1, 7000.0, 0.0, 0.0, vx=0.0)
        b = _make_state(2, 7010.0, 0.0, 0.0, vx=-1.0)
        _, _, _, range_rate = compute_relative_state(a, b)
        assert range_rate < 0.0

    def test_range_rate_separating(self) -> None:
        a = _make_state(1, 7000.0, 0.0, 0.0, vx=0.0)
        b = _make_state(2, 7010.0, 0.0, 0.0, vx=1.0)
        _, _, _, range_rate = compute_relative_state(a, b)
        assert range_rate > 0.0

    def test_frame_mismatch_raises(self) -> None:
        a = _make_state(1, 7000.0, 0.0, 0.0, frame=CoordinateFrame.TEME)
        b = _make_state(2, 7000.0, 0.0, 0.0, frame=CoordinateFrame.GEODETIC)
        with pytest.raises(ValueError, match="Frame mismatch"):
            compute_relative_state(a, b)

    def test_units_on_outputs(self) -> None:
        a = _make_state(1, 7000.0, 0.0, 0.0)
        b = _make_state(2, 7010.0, 0.0, 0.0)
        rel_pos, rel_vel, _, _ = compute_relative_state(a, b)
        assert rel_pos.units == "km"
        assert rel_vel.units == "km/s"


class TestRelativeSpeed:
    """Scalar relative speed calculation."""

    def test_known_speed(self) -> None:
        a = _make_state(1, 0, 0, 0, vx=3.0, vy=0.0, vz=0.0)
        b = _make_state(2, 0, 0, 0, vx=0.0, vy=4.0, vz=0.0)
        speed = relative_speed(a, b)
        assert speed == pytest.approx(5.0)

    def test_same_velocity_gives_zero(self) -> None:
        a = _make_state(1, 0, 0, 0, vx=7.5, vy=0.0)
        b = _make_state(2, 100, 0, 0, vx=7.5, vy=0.0)
        speed = relative_speed(a, b)
        assert speed == pytest.approx(0.0, abs=1e-12)


class TestFindCandidateWindows:
    """Window detection from distance time series."""

    def test_no_below_threshold(self) -> None:
        t0 = datetime(2024, 1, 1, tzinfo=UTC)
        distances = [(t0 + timedelta(seconds=i * 60), 100.0) for i in range(10)]
        windows = find_candidate_windows(distances, 25.0)
        assert len(windows) == 0

    def test_single_window(self) -> None:
        t0 = datetime(2024, 1, 1, tzinfo=UTC)
        distances = [
            (t0 + timedelta(seconds=0), 100.0),
            (t0 + timedelta(seconds=60), 20.0),
            (t0 + timedelta(seconds=120), 15.0),
            (t0 + timedelta(seconds=180), 20.0),
            (t0 + timedelta(seconds=240), 100.0),
        ]
        windows = find_candidate_windows(distances, 25.0)
        assert len(windows) == 1
        assert windows[0][2] == pytest.approx(15.0)

    def test_two_separate_windows(self) -> None:
        t0 = datetime(2024, 1, 1, tzinfo=UTC)
        distances = [
            (t0 + timedelta(seconds=0), 100.0),
            (t0 + timedelta(seconds=60), 10.0),
            (t0 + timedelta(seconds=120), 100.0),
            (t0 + timedelta(seconds=180), 100.0),
            (t0 + timedelta(seconds=240), 5.0),
            (t0 + timedelta(seconds=300), 100.0),
        ]
        windows = find_candidate_windows(distances, 25.0)
        assert len(windows) == 2

    def test_window_at_end_of_series(self) -> None:
        t0 = datetime(2024, 1, 1, tzinfo=UTC)
        distances = [
            (t0 + timedelta(seconds=0), 100.0),
            (t0 + timedelta(seconds=60), 100.0),
            (t0 + timedelta(seconds=120), 10.0),
        ]
        windows = find_candidate_windows(distances, 25.0)
        assert len(windows) == 1

    def test_empty_input(self) -> None:
        assert find_candidate_windows([], 25.0) == []

    def test_single_point(self) -> None:
        t0 = datetime(2024, 1, 1, tzinfo=UTC)
        assert find_candidate_windows([(t0, 5.0)], 25.0) == []


class TestGoldenSectionMinimize:
    """Golden section search convergence."""

    def test_finds_minimum_of_parabola(self) -> None:
        f = lambda x: (x - 3.0) ** 2
        x_min = golden_section_minimize(f, 0.0, 10.0, tol=0.01)
        assert x_min == pytest.approx(3.0, abs=0.02)

    def test_finds_minimum_of_cosine(self) -> None:
        f = lambda x: -math.cos(x)
        x_min = golden_section_minimize(f, -1.0, 1.0, tol=0.001)
        assert x_min == pytest.approx(0.0, abs=0.002)

    def test_narrow_bracket(self) -> None:
        f = lambda x: (x - 5.0) ** 2
        x_min = golden_section_minimize(f, 4.9, 5.1, tol=0.001)
        assert x_min == pytest.approx(5.0, abs=0.002)
