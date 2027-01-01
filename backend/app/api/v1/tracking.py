"""Tracking endpoint — cached orbital objects with geodetic positions."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.v1.providers import get_tle_cache
from app.domain.orbital.coordinates import teme_to_geodetic
from app.domain.orbital.propagation import propagate_at
from app.infrastructure.cache import TLECache
from app.schemas.tracking import (
    TrackingObjectSchema,
    TrackingResponse,
    TrackingSummary,
)

router = APIRouter()

CacheDep = Annotated[TLECache, Depends(get_tle_cache)]


def _utc_now() -> datetime:
    return datetime.now(UTC)


@router.get("/tracking", tags=["tracking"], response_model=TrackingResponse)
async def get_tracking(cache: CacheDep) -> TrackingResponse:
    """Return all cached orbital objects with their latest positions."""
    now = _utc_now()
    records = cache.get_all()
    objects: list[TrackingObjectSchema] = []

    for tle in records:
        lat: float | None = None
        lon: float | None = None
        alt: float | None = None

        try:
            state = propagate_at(tle, now)
            geo = teme_to_geodetic(state)
            lat = geo.latitude_deg
            lon = geo.longitude_deg
            alt = geo.altitude_km
        except (ValueError, ArithmeticError):
            pass

        objects.append(
            TrackingObjectSchema(
                noradId=tle.norad_id,
                name=tle.name,
                inclinationDeg=tle.inclination_deg,
                raanDeg=tle.raan_deg,
                eccentricity=tle.eccentricity,
                meanMotionRevDay=tle.mean_motion_rev_day,
                tleAgeHours=tle.epoch_age_hours,
                epoch=tle.epoch.isoformat(),
                source=tle.source,
                latitudeDeg=lat,
                longitudeDeg=lon,
                altitudeKm=alt,
            )
        )

    return TrackingResponse(
        summary=TrackingSummary(
            totalObjects=len(objects),
            activeSatellites=len(objects),
            debrisObjects=0,
        ),
        objects=objects,
    )
