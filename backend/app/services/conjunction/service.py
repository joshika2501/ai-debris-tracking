"""Conjunction screening service — orchestrates pairwise closest-approach analysis.

Consumes propagated OrbitalState objects (in TEME frame) from the
propagation layer and produces conjunction events with explicit
provenance and classification.

Scientific scope:
    This service performs GEOMETRIC screening only.  It identifies
    when two objects pass within a configurable miss distance.  It
    does NOT compute collision probability (Pc), which requires
    covariance data and encounter-plane statistical methods that
    are not implemented in this module.

    The classification levels (critical/warning/watch/nominal) are
    threshold-based labels for operational prioritisation.  They
    should not be interpreted as probabilistic risk assessments.
"""

from __future__ import annotations

import logging
import math
import uuid
from datetime import UTC, datetime, timedelta

from app.core.exceptions import ScreeningError
from app.domain.conjunction.models import (
    ConjunctionEvent,
    RelativeState,
    ScreeningResult,
    ScreeningThresholds,
)
from app.domain.conjunction.screening import (
    compute_relative_state,
    find_candidate_windows,
    golden_section_minimize,
    relative_speed,
)
from app.domain.orbital.models import TLERecord
from app.domain.orbital.propagation import propagate_at

logger = logging.getLogger(__name__)


class ConjunctionService:
    """Screens object pairs for geometric conjunction events."""

    def __init__(
        self,
        thresholds: ScreeningThresholds | None = None,
    ) -> None:
        self._thresholds = thresholds or ScreeningThresholds()

    def screen_pair(
        self,
        primary_tle: TLERecord,
        secondary_tle: TLERecord,
        start: datetime,
        end: datetime,
        thresholds: ScreeningThresholds | None = None,
    ) -> list[ConjunctionEvent]:
        """Screen one object pair over a time window.

        Phase 1: Propagate both objects at ``time_step_seconds``
            intervals and compute the Euclidean distance at each step.
        Phase 2: For each interval where the distance drops below
            ``distance_km``, refine the TCA using golden section search
            to ``refinement_tolerance_seconds`` precision.

        Returns a list of ConjunctionEvent objects (may be empty).
        """
        thresholds = thresholds or self._thresholds

        if start.tzinfo is None:
            start = start.replace(tzinfo=UTC)
        if end.tzinfo is None:
            end = end.replace(tzinfo=UTC)

        if end <= start:
            raise ScreeningError(
                "Screening end time must be after start time.",
                context={"start": start.isoformat(), "end": end.isoformat()},
            )

        step = timedelta(seconds=thresholds.time_step_seconds)
        distances: list[tuple[datetime, float]] = []

        current = start
        while current <= end:
            try:
                p_state = propagate_at(primary_tle, current)
                s_state = propagate_at(secondary_tle, current)
                _, _, range_km, _ = compute_relative_state(p_state, s_state)
                distances.append((current, range_km))
            except (ValueError, ArithmeticError) as exc:
                logger.debug(
                    "Propagation failed at %s for pair (%d, %d): %s",
                    current.isoformat(),
                    primary_tle.norad_id,
                    secondary_tle.norad_id,
                    exc,
                )
            current += step

        windows = find_candidate_windows(distances, thresholds.distance_km)

        events: list[ConjunctionEvent] = []
        for w_start, w_end, _ in windows:
            event = self._refine_tca(
                primary_tle,
                secondary_tle,
                w_start,
                w_end,
                thresholds,
                screening_start=start,
                screening_end=end,
            )
            if event is not None:
                events.append(event)

        return events

    def screen_all_pairs(
        self,
        tles: list[TLERecord],
        start: datetime,
        end: datetime,
        thresholds: ScreeningThresholds | None = None,
    ) -> ScreeningResult:
        """Screen all unique pairs from a list of TLEs.

        Generates C(n,2) pairs and screens each one.
        """
        thresholds = thresholds or self._thresholds
        all_events: list[ConjunctionEvent] = []
        all_errors: list[str] = []
        total_windows = 0
        pairs_screened = 0

        for i in range(len(tles)):
            for j in range(i + 1, len(tles)):
                pairs_screened += 1
                try:
                    pair_events = self.screen_pair(
                        tles[i], tles[j], start, end, thresholds
                    )
                    total_windows += len(pair_events)
                    all_events.extend(pair_events)
                except (ValueError, ArithmeticError, ScreeningError) as exc:
                    all_errors.append(
                        f"Pair ({tles[i].norad_id}, {tles[j].norad_id}): {exc}"
                    )

        return ScreeningResult(
            events=all_events,
            pairs_screened=pairs_screened,
            candidate_windows_found=total_windows,
            events_after_refinement=len(all_events),
            screening_start=start,
            screening_end=end,
            thresholds=thresholds,
            errors=all_errors,
        )

    def compute_relative_state_at(
        self,
        primary_tle: TLERecord,
        secondary_tle: TLERecord,
        timestamp: datetime,
    ) -> RelativeState:
        """Compute the relative state between two objects at one instant."""
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=UTC)

        p_state = propagate_at(primary_tle, timestamp)
        s_state = propagate_at(secondary_tle, timestamp)

        rel_pos, rel_vel, range_km, range_rate = compute_relative_state(
            p_state, s_state
        )

        return RelativeState(
            primary_norad_id=primary_tle.norad_id,
            secondary_norad_id=secondary_tle.norad_id,
            timestamp=timestamp,
            relative_position=rel_pos,
            relative_velocity=rel_vel,
            range_km=range_km,
            range_rate_km_s=range_rate,
            frame=p_state.frame,
        )

    def _refine_tca(
        self,
        primary_tle: TLERecord,
        secondary_tle: TLERecord,
        window_start: datetime,
        window_end: datetime,
        thresholds: ScreeningThresholds,
        *,
        screening_start: datetime,
        screening_end: datetime,
    ) -> ConjunctionEvent | None:
        """Refine TCA within a candidate window via golden section search."""
        ref_epoch = window_start
        span_seconds = (window_end - window_start).total_seconds()

        if span_seconds < 1e-6:
            span_seconds = thresholds.time_step_seconds
            window_start = window_start - timedelta(
                seconds=thresholds.time_step_seconds / 2
            )
            window_end = window_start + timedelta(seconds=span_seconds)
            ref_epoch = window_start

        def distance_at_offset(offset_seconds: float) -> float:
            ts = ref_epoch + timedelta(seconds=offset_seconds)
            try:
                p = propagate_at(primary_tle, ts)
                s = propagate_at(secondary_tle, ts)
                dx = s.position.x - p.position.x
                dy = s.position.y - p.position.y
                dz = s.position.z - p.position.z
                return math.sqrt(dx * dx + dy * dy + dz * dz)
            except (ValueError, ArithmeticError):
                return float("inf")

        tca_offset = golden_section_minimize(
            distance_at_offset,
            0.0,
            span_seconds,
            tol=thresholds.refinement_tolerance_seconds,
        )

        tca = ref_epoch + timedelta(seconds=tca_offset)

        try:
            p_state = propagate_at(primary_tle, tca)
            s_state = propagate_at(secondary_tle, tca)
        except (ValueError, ArithmeticError) as exc:
            logger.warning("Propagation at refined TCA failed: %s", exc)
            return None

        rel_pos, rel_vel, miss_distance, _ = compute_relative_state(p_state, s_state)
        rel_speed = relative_speed(p_state, s_state)

        if miss_distance > thresholds.distance_km:
            return None

        classification = thresholds.classify(miss_distance)

        p_epoch_age = (tca - primary_tle.epoch).total_seconds() / 3600.0
        s_epoch_age = (tca - secondary_tle.epoch).total_seconds() / 3600.0

        return ConjunctionEvent(
            event_id=str(uuid.uuid4()),
            primary_norad_id=primary_tle.norad_id,
            secondary_norad_id=secondary_tle.norad_id,
            tca=tca,
            miss_distance_km=miss_distance,
            relative_velocity_km_s=rel_speed,
            relative_position_at_tca=rel_pos,
            relative_velocity_at_tca=rel_vel,
            classification=classification,
            frame=p_state.frame,
            primary_tle_epoch=primary_tle.epoch,
            secondary_tle_epoch=secondary_tle.epoch,
            primary_tle_epoch_age_hours=abs(p_epoch_age),
            secondary_tle_epoch_age_hours=abs(s_epoch_age),
            screening_start=screening_start,
            screening_end=screening_end,
            time_step_seconds=thresholds.time_step_seconds,
            refinement_tolerance_seconds=thresholds.refinement_tolerance_seconds,
        )
