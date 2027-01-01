"""Tests for the application lifespan lifecycle."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI

from app.core.lifespan import lifespan


class TestLifespan:
    @pytest.mark.anyio
    async def test_startup_initialises_engine(self) -> None:
        with (
            patch("app.infrastructure.persistence.database.init_engine") as mock_init,
            patch(
                "app.infrastructure.persistence.database.dispose_engine",
                new_callable=AsyncMock,
            ),
            patch("app.api.v1.providers.close_providers", new_callable=AsyncMock),
            patch("app.core.lifespan.setup_logging"),
        ):
            app = FastAPI()
            async with lifespan(app):
                mock_init.assert_called_once()
                kwargs = mock_init.call_args.kwargs
                assert "url" in kwargs
                assert "echo" in kwargs
                assert "pool_size" in kwargs

    @pytest.mark.anyio
    async def test_shutdown_disposes_resources(self) -> None:
        with (
            patch("app.infrastructure.persistence.database.init_engine"),
            patch(
                "app.infrastructure.persistence.database.dispose_engine",
                new_callable=AsyncMock,
            ) as mock_dispose,
            patch(
                "app.api.v1.providers.close_providers", new_callable=AsyncMock
            ) as mock_close,
            patch("app.core.lifespan.setup_logging"),
        ):
            app = FastAPI()
            async with lifespan(app):
                pass

            mock_close.assert_called_once()
            mock_dispose.assert_called_once()

    @pytest.mark.anyio
    async def test_dispose_runs_when_close_providers_fails(self) -> None:
        """Database cleanup must still run if provider cleanup raises."""
        with (
            patch("app.infrastructure.persistence.database.init_engine"),
            patch(
                "app.infrastructure.persistence.database.dispose_engine",
                new_callable=AsyncMock,
            ) as mock_dispose,
            patch(
                "app.api.v1.providers.close_providers",
                new_callable=AsyncMock,
                side_effect=RuntimeError("provider close failed"),
            ) as mock_close,
            patch("app.core.lifespan.setup_logging"),
            patch("app.core.lifespan.logger") as mock_logger,
        ):
            app = FastAPI()
            async with lifespan(app):
                pass

            mock_close.assert_called_once()
            mock_dispose.assert_called_once()
            mock_logger.exception.assert_called_once()
    @pytest.mark.anyio
    async def test_shutdown_runs_on_error(self) -> None:
        """Shutdown cleanup executes even when the app raises during its lifetime."""
        with (
            patch("app.infrastructure.persistence.database.init_engine"),
            patch(
                "app.infrastructure.persistence.database.dispose_engine",
                new_callable=AsyncMock,
            ) as mock_dispose,
            patch(
                "app.api.v1.providers.close_providers", new_callable=AsyncMock
            ) as mock_close,
            patch("app.core.lifespan.setup_logging"),
        ):
            app = FastAPI()
            with pytest.raises(RuntimeError, match="simulated"):
                async with lifespan(app):
                    raise RuntimeError("simulated")

            mock_close.assert_called_once()
            mock_dispose.assert_called_once()
