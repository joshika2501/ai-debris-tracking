"""Tests for application configuration."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_cors_origins, get_settings


class TestSettingsDefaults:
    """Verify that the default configuration is safe for local development."""

    def test_default_env_is_development(self) -> None:
        settings = Settings()
        assert settings.app_env == "development"

    def test_debug_is_off_by_default(self) -> None:
        settings = Settings()
        assert settings.debug is False

    def test_default_log_level(self) -> None:
        settings = Settings()
        assert settings.log_level == "INFO"

    def test_default_cors_includes_github_pages(self) -> None:
        settings = Settings()
        assert "https://joshika2501.github.io" in settings.get_cors_list()

    def test_default_cors_includes_localhost(self) -> None:
        settings = Settings()
        origins = settings.get_cors_list()
        assert "http://localhost:8000" in origins
        assert "http://127.0.0.1:8000" in origins

    def test_default_celestrak_url(self) -> None:
        settings = Settings()
        assert settings.celestrak_base_url == "https://celestrak.org"

    def test_default_cache_ttl(self) -> None:
        settings = Settings()
        assert settings.tle_cache_ttl_seconds == 7200

    def test_default_provider_timeout(self) -> None:
        settings = Settings()
        assert settings.provider_request_timeout_seconds == 30


class TestSettingsFromEnvironment:
    """Verify that environment variables override defaults."""

    def test_app_env_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("APP_ENV", "production")
        settings = Settings()
        assert settings.app_env == "production"

    def test_debug_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("DEBUG", "true")
        settings = Settings()
        assert settings.debug is True

    def test_log_level_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LOG_LEVEL", "DEBUG")
        settings = Settings()
        assert settings.log_level == "DEBUG"

    def test_cors_origins_from_comma_separated_string(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("CORS_ORIGINS", "https://a.example, https://b.example/")
        settings = Settings()
        assert settings.get_cors_list() == ["https://a.example", "https://b.example"]

    def test_cors_origins_strips_whitespace(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("CORS_ORIGINS", "  https://x.example  ")
        settings = Settings()
        assert settings.get_cors_list() == ["https://x.example"]

    def test_cors_origins_ignores_empty_entries(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("CORS_ORIGINS", "https://a.example,,, ,https://b.example")
        settings = Settings()
        assert settings.get_cors_list() == ["https://a.example", "https://b.example"]

    def test_api_port_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("API_PORT", "9000")
        settings = Settings()
        assert settings.api_port == 9000


class TestSettingsValidation:
    """Verify that invalid configuration is rejected at startup."""

    def test_invalid_app_env_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("APP_ENV", "staging")
        with pytest.raises(ValidationError):
            Settings()

    def test_invalid_log_level_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LOG_LEVEL", "TRACE")
        with pytest.raises(ValidationError):
            Settings()

    def test_invalid_log_format_rejected(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LOG_FORMAT", "xml")
        with pytest.raises(ValidationError):
            Settings()


class TestGetSettings:
    """Verify the caching singleton."""

    def test_returns_settings_instance(self) -> None:
        get_settings.cache_clear()
        settings = get_settings()
        assert isinstance(settings, Settings)

    def test_returns_same_instance(self) -> None:
        get_settings.cache_clear()
        a = get_settings()
        b = get_settings()
        assert a is b


class TestBackwardCompatibility:
    """The ``get_cors_origins`` function must keep working for main.py."""

    def test_get_cors_origins_returns_list(self) -> None:
        get_settings.cache_clear()
        origins = get_cors_origins()
        assert isinstance(origins, list)
        assert len(origins) > 0

    def test_get_cors_origins_matches_settings(self) -> None:
        get_settings.cache_clear()
        assert get_cors_origins() == get_settings().get_cors_list()
