"""Propagation endpoint schemas — matches frontend propagation contract."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas.common import Vector3Schema


class PropagationPositionSchema(BaseModel):
    noradId: int
    timestamp: str
    latitudeDeg: float | None = None
    longitudeDeg: float | None = None
    altitudeKm: float | None = None
    positionKm: Vector3Schema
    velocityKmS: Vector3Schema
    eccentricity: float | None = None
    inclinationDeg: float | None = None
    regime: str = ""
    source: str = ""


class PropagationResponse(BaseModel):
    positions: list[PropagationPositionSchema]
