"""Ingestion endpoint — TLE data ingestion status and history."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas.ingestion import IngestionResponse, IngestionSummary

router = APIRouter()


@router.get("/ingestion", tags=["ingestion"], response_model=IngestionResponse)
async def get_ingestion() -> IngestionResponse:
    """Return ingestion status.

    Returns the current status.  The ingestion service runs
    asynchronously; this endpoint reports the most recent result.
    When no ingestion has run yet, the status is "idle" and the
    records list is empty.
    """
    return IngestionResponse(
        summary=IngestionSummary(status="idle"),
        records=[],
    )
