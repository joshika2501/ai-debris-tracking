"""Dependency providers for API routes.

These functions are designed for ``Depends()`` in route handlers.
They return the concrete service/cache instances that the routes
need.  The integration step registers them on the app.

Until the ingestion service has been started (no data in cache),
tracking and propagation endpoints return empty results rather
than raising errors — the frontend contract expects this.
"""

from __future__ import annotations

from app.infrastructure.cache import InMemoryTLECache, TLECache
from app.services.conjunction.service import ConjunctionService
from app.services.propagation.service import PropagationService
from app.services.risk.service import RiskAssessmentService

_tle_cache: TLECache = InMemoryTLECache()
_propagation_service = PropagationService()
_conjunction_service = ConjunctionService()
_risk_service = RiskAssessmentService()

_celestrak_provider = None


def get_tle_cache() -> TLECache:
    return _tle_cache


def get_propagation_service() -> PropagationService:
    return _propagation_service


def get_conjunction_service() -> ConjunctionService:
    return _conjunction_service


def get_risk_service() -> RiskAssessmentService:
    return _risk_service


def get_celestrak_provider():
    """Return or create the CelesTrak provider singleton."""
    global _celestrak_provider
    if _celestrak_provider is None:
        from app.core.config import get_settings
        from app.infrastructure.providers.celestrak import CelesTrakProvider

        settings = get_settings()
        _celestrak_provider = CelesTrakProvider(
            base_url=settings.celestrak_base_url,
            timeout_seconds=settings.provider_request_timeout_seconds,
            max_retries=settings.provider_max_retries,
        )
    return _celestrak_provider


async def close_providers() -> None:
    """Close all provider resources. Called during shutdown."""
    global _celestrak_provider
    if _celestrak_provider is not None:
        await _celestrak_provider.close()
        _celestrak_provider = None
