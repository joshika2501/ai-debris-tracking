"""Application lifecycle management.

Provides a FastAPI lifespan context manager that:
  - Initialises structured logging on startup.
  - Initialises the database engine with configured settings.
  - Cleans up resources (DB, HTTP clients) on shutdown.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.logging import setup_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Startup and shutdown lifecycle for the FastAPI app."""
    settings = get_settings()
    setup_logging(level=settings.log_level, fmt=settings.log_format)
    logger.info(
        "Debris AI starting (env=%s, debug=%s)",
        settings.app_env,
        settings.debug,
    )

    from app.api.v1.providers import close_providers
    from app.infrastructure.persistence.database import dispose_engine, init_engine

    init_engine(
        url=settings.database_url,
        echo=settings.db_echo,
        pool_size=settings.db_pool_size,
    )

    try:
        yield
    finally:
        logger.info("Debris AI shutting down — releasing resources")
        try:
            await close_providers()
        except Exception:
            logger.exception("Error closing providers during shutdown")
        try:
            await dispose_engine()
        except Exception:
            logger.exception("Error disposing database engine during shutdown")
        logger.info("Shutdown complete")
