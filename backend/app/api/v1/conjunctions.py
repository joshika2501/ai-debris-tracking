"""Conjunctions endpoint — geometric conjunction screening results.

collisionProbability is always null: Pc is not computed by
this module.  See domain/conjunction/models.py for scientific scope.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.v1.providers import get_conjunction_service, get_tle_cache
from app.infrastructure.cache import TLECache
from app.schemas.conjunctions import (
    ConjunctionEventSchema,
    ConjunctionsResponse,
    ConjunctionsSummary,
)
from app.services.conjunction.service import ConjunctionService

router = APIRouter()

CacheDep = Annotated[TLECache, Depends(get_tle_cache)]
ConjDep = Annotated[ConjunctionService, Depends(get_conjunction_service)]


@router.get(
    "/conjunctions", tags=["conjunctions"], response_model=ConjunctionsResponse
)
async def get_conjunctions(
    cache: CacheDep,
    conj: ConjDep,
    hours: Annotated[float, Query(ge=0.1, le=168)] = 24,
) -> ConjunctionsResponse:
    """Screen all cached objects for conjunctions over a time window."""
    tles = cache.get_all()

    if len(tles) < 2:
        return ConjunctionsResponse(
            summary=ConjunctionsSummary(
                totalEvents=0, screenedPairs=0, closeApproaches=0, criticalCount=0
            ),
            events=[],
        )

    now = datetime.now(UTC)
    result = conj.screen_all_pairs(tles, now, now + timedelta(hours=hours))

    events = [
        ConjunctionEventSchema(
            eventId=e.event_id,
            primaryObject=e.primary_norad_id,
            secondaryObject=e.secondary_norad_id,
            tca=e.tca.isoformat(),
            missDistanceKm=e.miss_distance_km,
            relativeVelocityKmS=e.relative_velocity_km_s,
            tier=e.classification.value,
            relativePositionKm=e.miss_distance_km,
        )
        for e in result.events
    ]

    critical = sum(1 for e in result.events if e.classification.value == "critical")

    return ConjunctionsResponse(
        summary=ConjunctionsSummary(
            totalEvents=len(events),
            screenedPairs=result.pairs_screened,
            closeApproaches=len(events),
            criticalCount=critical,
        ),
        events=events,
    )
