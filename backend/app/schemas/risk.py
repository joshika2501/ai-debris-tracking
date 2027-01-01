"""Risk endpoint schemas — matches frontend risk contract.

collisionProbability is always null for geometric-only assessments.
riskScore is the ordinal risk level, not a probability.
"""

from __future__ import annotations

from pydantic import BaseModel


class RiskAssessmentSchema(BaseModel):
    eventId: str
    primaryName: str = ""
    secondaryName: str = ""
    riskScore: str
    collisionProbability: float | None = None
    missDistanceKm: float
    riskDriver: str
    tier: str
    covarianceStatus: str = "unavailable"
    recommendedAction: str = ""


class RiskSummary(BaseModel):
    totalAssessed: int
    actionableCount: int
    methodologyVersion: str
    riskScore: float | None = None
    auroc: float | None = None
    prAuc: float | None = None
    brierScore: float | None = None
    f1: float | None = None
    latencyMs: float | None = None
    inDistributionPercent: float | None = None
    operatorReliefPercent: float | None = None


class RiskResponse(BaseModel):
    summary: RiskSummary
    assessments: list[RiskAssessmentSchema]
