"""Application configuration for the Debris AI API."""
from __future__ import annotations

import os


DEFAULT_CORS_ORIGINS = (
    "https://joshika2501.github.io",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
)


def get_cors_origins() -> list[str]:
    """Read allowed browser origins from CORS_ORIGINS.

    Set CORS_ORIGINS to a comma-separated list when deploying. The GitHub
    Pages origin and local development origins are used by default.
    """
    configured = os.getenv("CORS_ORIGINS")
    if not configured:
        return list(DEFAULT_CORS_ORIGINS)

    return [origin.strip().rstrip("/") for origin in configured.split(",") if origin.strip()]
