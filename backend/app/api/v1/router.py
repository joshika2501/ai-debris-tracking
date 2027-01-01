"""Aggregated v1 API router.

The integration step adds this single import to main.py:

    from app.api.v1.router import api_v1_router
    app.include_router(api_v1_router, prefix="/api/v1")

This file is owned by the integration branch per the
API module integration rule.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.conjunctions import router as conjunctions_router
from app.api.v1.health import router as health_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.propagation import router as propagation_router
from app.api.v1.risk import router as risk_router
from app.api.v1.tracking import router as tracking_router

api_v1_router = APIRouter()

api_v1_router.include_router(health_router)
api_v1_router.include_router(tracking_router)
api_v1_router.include_router(propagation_router)
api_v1_router.include_router(conjunctions_router)
api_v1_router.include_router(risk_router)
api_v1_router.include_router(ingestion_router)
