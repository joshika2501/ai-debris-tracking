"""Application configuration loaded from environment variables.

Uses Pydantic Settings so that every value is validated at startup.  An
invalid or missing required variable raises immediately rather than failing
at request time.

The ``get_settings`` function returns a cached singleton; tests can
override it via ``get_settings.cache_clear()`` after patching env vars.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings

_DEFAULT_CORS: str = (
    "https://joshika2501.github.io,http://localhost:8000,http://127.0.0.1:8000"
)


def _parse_origins(raw: str) -> list[str]:
    """Split a comma-separated origin string, strip whitespace and trailing slashes."""
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


class Settings(BaseSettings):
    """Central, validated application settings.

    Every field maps to an environment variable of the same name
    (case-insensitive).  Pydantic coerces types and applies validators
    before the application can read the value.
    """

    # --- deployment -----------------------------------------------------------
    app_env: Literal["development", "testing", "production"] = "development"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["json", "text"] = "text"

    # --- networking -----------------------------------------------------------
    cors_origins: str = _DEFAULT_CORS
    api_port: int = 8000

    # --- ingestion (Phase 2 will use these) -----------------------------------
    celestrak_base_url: str = "https://celestrak.org"
    tle_cache_ttl_seconds: int = 7200  # 2 hours
    provider_request_timeout_seconds: int = 30
    provider_max_retries: int = 3

    # --- database -------------------------------------------------------------
    database_url: str = "sqlite+aiosqlite://"
    db_pool_size: int = 5
    db_echo: bool = False

    # --- ML (Phase 6 will use these) ------------------------------------------
    model_path: str = "collision_risk_model.joblib"

    # --- security -------------------------------------------------------------
    allowed_hosts: str = ""
    max_request_body_bytes: int = 1_048_576  # 1 MiB

    model_config = {"env_prefix": "", "env_file": ".env", "extra": "ignore"}

    def get_cors_list(self) -> list[str]:
        """Parse the comma-separated CORS origins into a list."""
        return _parse_origins(self.cors_origins)

    def get_allowed_hosts_list(self) -> list[str]:
        """Parse comma-separated allowed hosts into a list."""
        if not self.allowed_hosts.strip():
            return []
        return [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the validated, cached application settings."""
    return Settings()


def get_cors_origins() -> list[str]:
    """Public helper preserved for backward compatibility with main.py."""
    return get_settings().get_cors_list()
