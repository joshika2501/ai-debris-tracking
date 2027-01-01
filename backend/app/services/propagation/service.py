"""Propagation service — orchestrates TLE-based orbit propagation.

Consumes validated TLERecords (from the ingestion cache or directly)
and produces propagated orbital states with explicit coordinate frames.

This service does not access external providers. It operates on
already-validated TLE data.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from app.core.exceptions import DebrisAIError
from app.domain.orbital.coordinates import teme_to_geodetic
from app.domain.orbital.models import (
    GeodeticPosition,
    OrbitalState,
    PropagationResult,
    TLERecord,
)
from app.domain.orbital.models import PropagationError as PropagationErrorRecord
from app.domain.orbital.propagation import propagate_at, propagate_range

logger = logging.getLogger(__name__)


class PropagationService:
    """Propagates TLE records to requested timestamps."""

    def propagate_single(
        self,
        tle: TLERecord,
        timestamp: datetime,
        *,
        include_geodetic: bool = True,
    ) -> tuple[OrbitalState, GeodeticPosition | None]:
        """Propagate one TLE to one timestamp.

        Returns the TEME orbital state and optionally the geodetic
        position.  Raises ``PropagationError`` on SGP4 failure.
        """
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=UTC)

        state = propagate_at(tle, timestamp)
        geodetic = teme_to_geodetic(state) if include_geodetic else None

        if state.tle_epoch_age_hours > 168.0:
            logger.warning(
                "NORAD %d: propagation %.1f hours from epoch (>7 days). "
                "Results are degraded.",
                tle.norad_id,
                state.tle_epoch_age_hours,
            )

        return state, geodetic

    def propagate_over_range(
        self,
        tle: TLERecord,
        start: datetime,
        end: datetime,
        step_minutes: float = 1.0,
        *,
        include_geodetic: bool = True,
    ) -> PropagationResult:
        """Propagate one TLE over an evenly spaced time range.

        Parameters
        ----------
        tle:
            Validated TLE record.
        start, end:
            UTC time range (inclusive at start, exclusive at end).
        step_minutes:
            Interval between propagation points.
        include_geodetic:
            If True, convert each state to geodetic coordinates.

        Returns a ``PropagationResult`` with all successful states,
        geodetic conversions, and any per-timestamp errors.
        """
        if start.tzinfo is None:
            start = start.replace(tzinfo=UTC)
        if end.tzinfo is None:
            end = end.replace(tzinfo=UTC)

        timestamps: list[datetime] = []
        current = start
        step = timedelta(minutes=step_minutes)
        while current < end:
            timestamps.append(current)
            current += step

        states, errors = propagate_range(tle, timestamps)

        geodetic: list[GeodeticPosition] = []
        if include_geodetic:
            for state in states:
                try:
                    geodetic.append(teme_to_geodetic(state))
                except (ValueError, ArithmeticError) as exc:
                    logger.warning(
                        "Geodetic conversion failed for NORAD %d at %s: %s",
                        state.norad_id,
                        state.timestamp.isoformat(),
                        exc,
                    )

        return PropagationResult(
            states=states,
            geodetic=geodetic,
            errors=errors,
            propagated_count=len(states),
            failed_count=len(errors),
        )

    def propagate_batch(
        self,
        tles: list[TLERecord],
        timestamp: datetime,
        *,
        include_geodetic: bool = True,
    ) -> PropagationResult:
        """Propagate multiple TLEs to a single timestamp.

        Failures for individual objects do not stop propagation of
        other objects.
        """
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=UTC)

        all_states: list[OrbitalState] = []
        all_geodetic: list[GeodeticPosition] = []
        all_errors: list[PropagationErrorRecord] = []

        for tle in tles:
            try:
                state = propagate_at(tle, timestamp)
                all_states.append(state)
                if include_geodetic:
                    all_geodetic.append(teme_to_geodetic(state))
            except (DebrisAIError, ValueError, ArithmeticError) as exc:
                all_errors.append(
                    PropagationErrorRecord(
                        norad_id=tle.norad_id,
                        timestamp=timestamp,
                        sgp4_error_code=-1,
                        message=str(exc),
                    )
                )

        return PropagationResult(
            states=all_states,
            geodetic=all_geodetic,
            errors=all_errors,
            propagated_count=len(all_states),
            failed_count=len(all_errors),
        )
