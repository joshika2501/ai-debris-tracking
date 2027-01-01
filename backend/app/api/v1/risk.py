"""Risk assessment endpoint — geometric risk classification.

collisionProbability is always null for geometric-only assessments.
riskScore is an ordinal risk level, not a probability.
See domain/risk/models.py for scientific boundaries.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.v1.providers import (
    get_conjunction_service,
    get_risk_service,
    get_tle_cache,
)
from app.infrastructure.cache import TLECache
from app.schemas.risk import RiskAssessmentSchema, RiskResponse, RiskSummary
from app.services.conjunction.service import ConjunctionService
from app.services.risk.service import RiskAssessmentService

router = APIRouter()

CacheDep = Annotated[TLECache, Depends(get_tle_cache)]
ConjDep = Annotated[ConjunctionService, Depends(get_conjunction_service)]
RiskDep = Annotated[RiskAssessmentService, Depends(get_risk_service)]


@router.get("/risk", tags=["risk"], response_model=RiskResponse)
async def get_risk(
    cache: CacheDep,
    conj: ConjDep,
    risk_svc: RiskDep,
    hours: Annotated[float, Query(ge=0.1, le=168)] = 24,
) -> RiskResponse:
    """Assess risk for all conjunction events in the time window."""
    tles = cache.get_all()

    if len(tles) < 2:
        return RiskResponse(
            summary=RiskSummary(
                totalAssessed=0,
                actionableCount=0,
                methodologyVersion="geometric-v1.0.0",
            ),
            assessments=[],
        )

    now = datetime.now(UTC)
    screening = conj.screen_all_pairs(tles, now, now + timedelta(hours=hours))
    batch = risk_svc.assess_batch(screening.events, assessment_time=now)

    assessments = [
        RiskAssessmentSchema(
            eventId=a.conjunction_event_id,
            riskScore=a.risk_level.value,
            missDistanceKm=a.metrics.miss_distance_km,
            riskDriver=a.explanation.split(".")[0] if a.explanation else "",
            tier=a.risk_level.value,
        )
        for a in batch.assessments
    ]

    return RiskResponse(
        summary=RiskSummary(
            totalAssessed=batch.total_assessed,
            actionableCount=batch.actionable_count,
            methodologyVersion=batch.methodology_version,
        ),
        assessments=assessments,
    )
