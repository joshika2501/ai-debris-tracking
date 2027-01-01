"""Geometric conjunction screening — closest-approach detection.

Implements a two-phase approach:
    Phase 1 (coarse): Propagate both objects at a fixed time step,
        compute the Euclidean distance d(t) at each step, and flag
        intervals where d(t) drops below the screening threshold.
    Phase 2 (refine): Within each flagged interval, apply golden
        section search to find the time of closest approach (TCA)
        to sub-second precision.

Method rationale:
    SGP4 does not expose analytical derivatives of the distance
    function, and the function can be multi-modal (objects may pass
    each other multiple times in a screening window).  Golden section
    search is derivative-free, guaranteed to converge, and robust to
    the mild non-smoothness of SGP4 output.  It needs ~15 function
    evaluations (each = 2 SGP4 calls) per candidate to reach 0.1 s
    precision, which is negligible compared to the coarse sweep.

Accuracy limitations:
    - The minimum detectable TCA offset from the coarse grid is half
      the time step.  With a 60 s step, an event whose TCA falls
      exactly between two grid points has a maximum initial error of
      30 s before refinement.
    - If the distance function has two local minima within one time
      step, the shallower one may be missed.  Operational conjunction
      assessment uses steps of 10–60 s for LEO; this implementation
      defaults to 60 s.
    - All computations are in TEME.  States from different frames
      are rejected, not silently mixed.

This module is pure computation — no I/O, no framework dependencies.
"""

from __future__ import annotations

import math
from datetime import datetime

from app.domain.orbital.models import OrbitalState, Vector3


def compute_relative_state(
    primary: OrbitalState,
    secondary: OrbitalState,
) -> tuple[Vector3, Vector3, float, float]:
    """Compute relative position, velocity, range, and range rate.

    Both states must be in the same coordinate frame and at the same
    timestamp.

    Returns:
        (relative_position, relative_velocity, range_km, range_rate_km_s)

    The range rate is the scalar time derivative of range:
        dr/dt = (r_rel · v_rel) / |r_rel|
    Positive means the objects are separating.
    """
    if primary.frame != secondary.frame:
        raise ValueError(
            f"Frame mismatch: primary is {primary.frame.value}, "
            f"secondary is {secondary.frame.value}."
        )

    dx = secondary.position.x - primary.position.x
    dy = secondary.position.y - primary.position.y
    dz = secondary.position.z - primary.position.z

    dvx = secondary.velocity.x - primary.velocity.x
    dvy = secondary.velocity.y - primary.velocity.y
    dvz = secondary.velocity.z - primary.velocity.z

    range_km = math.sqrt(dx * dx + dy * dy + dz * dz)

    if range_km < 1e-12:
        range_rate = 0.0
    else:
        range_rate = (dx * dvx + dy * dvy + dz * dvz) / range_km

    rel_pos = Vector3(x=dx, y=dy, z=dz, units="km")
    rel_vel = Vector3(x=dvx, y=dvy, z=dvz, units="km/s")

    return rel_pos, rel_vel, range_km, range_rate


def relative_speed(
    primary: OrbitalState,
    secondary: OrbitalState,
) -> float:
    """Scalar relative speed (magnitude of velocity difference) in km/s."""
    dvx = secondary.velocity.x - primary.velocity.x
    dvy = secondary.velocity.y - primary.velocity.y
    dvz = secondary.velocity.z - primary.velocity.z
    return math.sqrt(dvx * dvx + dvy * dvy + dvz * dvz)


def find_candidate_windows(
    distances: list[tuple[datetime, float]],
    threshold_km: float,
) -> list[tuple[datetime, datetime, float]]:
    """Identify time intervals where the distance drops below threshold.

    Parameters
    ----------
    distances:
        Sorted list of (timestamp, distance_km) pairs from the coarse sweep.
    threshold_km:
        Screening distance threshold.

    Returns a list of (window_start, window_end, min_distance_in_window)
    tuples.  Adjacent below-threshold points are merged into a single
    window, padded by one step on each side to ensure the true minimum
    is bracketable.
    """
    if len(distances) < 2:
        return []

    windows: list[tuple[datetime, datetime, float]] = []
    in_window = False
    window_start_idx = 0
    window_min = float("inf")

    for i, (_, dist) in enumerate(distances):
        if dist < threshold_km:
            if not in_window:
                window_start_idx = max(0, i - 1)
                in_window = True
                window_min = dist
            else:
                window_min = min(window_min, dist)
        else:
            if in_window:
                window_end_idx = min(len(distances) - 1, i)
                windows.append(
                    (
                        distances[window_start_idx][0],
                        distances[window_end_idx][0],
                        window_min,
                    )
                )
                in_window = False
                window_min = float("inf")

    if in_window:
        windows.append(
            (
                distances[window_start_idx][0],
                distances[-1][0],
                window_min,
            )
        )

    return windows


def golden_section_minimize(
    f: callable,
    a: float,
    b: float,
    tol: float = 0.1,
) -> float:
    """Find the minimum of f on [a, b] via golden section search.

    Parameters
    ----------
    f:   Scalar function of one variable.
    a, b: Bracket endpoints.
    tol: Convergence tolerance (same units as a, b).

    Returns the x that minimizes f within the bracket.
    """
    gr = (math.sqrt(5.0) + 1.0) / 2.0

    c = b - (b - a) / gr
    d = a + (b - a) / gr

    while abs(b - a) > tol:
        if f(c) < f(d):
            b = d
        else:
            a = c

        c = b - (b - a) / gr
        d = a + (b - a) / gr

    return (a + b) / 2.0
