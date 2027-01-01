"""Health and readiness endpoints.

``/health`` — lightweight liveness probe (always 200 if the process runs).
``/ready``  — readiness probe: checks cache accessibility and reports
              component status.  Returns 503 when a critical component is
              unavailable; returns 200 otherwise (even when the cache is
              empty, since an empty cache means data has not been ingested
              yet, not that the component is broken).
"""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.api.v1.providers import get_tle_cache
from app.infrastructure.cache import TLECache

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Liveness probe — always 200 when the process is running."""
    return {
        "status": "ok",
        "service": "debris-ai-api",
        "version": "0.1.0",
    }


@router.get("/ready", tags=["health"])
async def readiness_check(
    cache: Annotated[TLECache, Depends(get_tle_cache)],
) -> JSONResponse:
    """Readiness probe — reports component status.

    Returns 200 with component health details when all dependencies are
    accessible.  Returns 503 when a critical component is unavailable.
    An empty cache (``cache_populated: false``) is normal before the first
    ingestion run and does not indicate a failure.
    """
    components: dict = {}
    healthy = True

    try:
        cache_size = cache.size()
        components["cache"] = {"status": "ok", "entries": cache_size}
        components["cache_populated"] = cache_size > 0
    except Exception:
        logger.exception("Readiness check: cache unavailable")
        components["cache"] = {"status": "unavailable"}
        healthy = False

    status = "ok" if healthy else "degraded"
    return JSONResponse(
        status_code=200 if healthy else 503,
        content={
            "status": status,
            "service": "debris-ai-api",
            "version": "0.1.0",
            "components": components,
        },
    )
