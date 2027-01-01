"""Conjunction endpoint schemas — matches frontend conjunctions contract.

Fields that require covariance data (collisionProbability,
combinedHbrM, bPlanePositionKm) are always null/omitted for
TLE-only assessments.  The API never fabricates these values.
"""

from __future__ import annotations

from pydantic import BaseModel


class ConjunctionEventSchema(BaseModel):
    eventId: str
    primaryName: str = ""
    secondaryName: str = ""
    primaryObject: int
    secondaryObject: int
    tca: str
    missDistanceKm: float
    relativeVelocityKmS: float
    combinedHbrM: float | None = None
    collisionProbability: float | None = None
    tier: str
    status: str = "active"
    covarianceStatus: str = "unavailable"
    relativePositionKm: float | None = None


class ConjunctionsSummary(BaseModel):
    totalEvents: int
    screenedPairs: int
    closeApproaches: int
    criticalCount: int


class ConjunctionsResponse(BaseModel):
    summary: ConjunctionsSummary
    events: list[ConjunctionEventSchema]
