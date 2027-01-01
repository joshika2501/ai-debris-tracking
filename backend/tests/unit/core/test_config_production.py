"""Tests for production configuration settings."""

from __future__ import annotations

from app.core.config import Settings


class TestProductionSettings:
    def test_database_url_default(self) -> None:
        s = Settings()
        assert s.database_url == "sqlite+aiosqlite://"

    def test_provider_max_retries_default(self) -> None:
        s = Settings()
        assert s.provider_max_retries == 3

    def test_max_request_body_bytes_default(self) -> None:
        s = Settings()
        assert s.max_request_body_bytes == 1_048_576

    def test_db_pool_size_default(self) -> None:
        s = Settings()
        assert s.db_pool_size == 5
