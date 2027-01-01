"""Propagation endpoint — propagate cached TLEs to requested timestamps."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.v1.providers import get_propagation_service, get_tle_cache
from app.infrastructure.cache import TLECache
from app.schemas.common import Vector3Schema
from app.schemas.propagation import PropagationPositionSchema, PropagationResponse
from app.services.propagation.service import PropagationService

router = APIRouter()

CacheDep = Annotated[TLECache, Depends(get_tle_cache)]
PropDep = Annotated[PropagationService, Depends(get_propagation_service)]


@router.get(
    "/propagation", tags=["propagation"], response_model=PropagationResponse
)
async def get_propagation(
    cache: CacheDep,
    prop: PropDep,
    norad_id: Annotated[int | None, Query(alias="noradId")] = None,
    timestamp: Annotated[str | None, Query()] = None,
) -> PropagationResponse:
    """Propagate cached objects to the requested (or current) timestamp."""
    if timestamp:
        target = datetime.fromisoformat(timestamp)
        if target.tzinfo is None:
            target = target.replace(tzinfo=UTC)
    else:
        target = datetime.now(UTC)

    if norad_id is not None:
        tle = cache.get(norad_id)
        tles = [tle] if tle else []
    else:
        tles = cache.get_all()

    positions: list[PropagationPositionSchema] = []
    for tle in tles:
        try:
            state, geo = prop.propagate_single(tle, target)
        except (ValueError, ArithmeticError):
            continue

        positions.append(
            PropagationPositionSchema(
                noradId=tle.norad_id,
                timestamp=state.timestamp.isoformat(),
                latitudeDeg=geo.latitude_deg if geo else None,
                longitudeDeg=geo.longitude_deg if geo else None,
                altitudeKm=geo.altitude_km if geo else None,
                positionKm=Vector3Schema(
                    x=state.position.x,
                    y=state.position.y,
                    z=state.position.z,
                ),
                velocityKmS=Vector3Schema(
                    x=state.velocity.x,
                    y=state.velocity.y,
                    z=state.velocity.z,
                ),
                eccentricity=tle.eccentricity,
                inclinationDeg=tle.inclination_deg,
                source=tle.source,
            )
        )

    return PropagationResponse(positions=positions)
