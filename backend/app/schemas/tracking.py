"""Tracking endpoint schemas — matches frontend tracking contract."""

from __future__ import annotations

from pydantic import BaseModel


class TrackingObjectSchema(BaseModel):
    noradId: int
    name: str
    objectType: str = ""
    regime: str = ""
    status: str = "active"
    latitudeDeg: float | None = None
    longitudeDeg: float | None = None
    altitudeKm: float | None = None
    inclinationDeg: float
    raanDeg: float
    eccentricity: float
    meanMotionRevDay: float
    tleAgeHours: float
    covarianceStatus: str = "unavailable"
    epoch: str
    source: str


class TrackingSummary(BaseModel):
    totalObjects: int
    activeSatellites: int
    debrisObjects: int
    dataIntegrityPercent: float | None = None
    covarianceQualityPercent: float | None = None


class TrackingResponse(BaseModel):
    summary: TrackingSummary
    objects: list[TrackingObjectSchema]
