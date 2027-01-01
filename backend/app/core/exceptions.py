"""Application exception hierarchy.

Every domain and service error inherits from ``DebrisAIError`` so that
API-layer error handlers can catch all application errors in one place
and translate them to the correct HTTP status code.

Each subclass carries a machine-readable ``code`` for structured logging
and a human-readable ``detail`` for API responses.  Internal context
(file paths, stack addresses, raw provider payloads) must never appear
in ``detail`` — it goes into the log record via ``context``.
"""

from __future__ import annotations


class DebrisAIError(Exception):
    """Base for all application-raised errors."""

    code: str = "internal_error"
    status_code: int = 500

    def __init__(
        self,
        detail: str = "An internal error occurred.",
        *,
        context: dict | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        self.context = context or {}


# --- Configuration ------------------------------------------------------------


class ConfigurationError(DebrisAIError):
    code = "configuration_error"
    status_code = 500


# --- Data ingestion -----------------------------------------------------------


class ProviderError(DebrisAIError):
    """An external data provider returned an error or was unreachable."""

    code = "provider_error"
    status_code = 502


class TLEParseError(DebrisAIError):
    """A TLE record could not be parsed or failed validation."""

    code = "tle_parse_error"
    status_code = 422


class StaleDataError(DebrisAIError):
    """Data is older than the acceptable freshness threshold."""

    code = "stale_data"
    status_code = 503


# --- Propagation --------------------------------------------------------------


class PropagationError(DebrisAIError):
    """SGP4 or another propagator returned an error for a given object."""

    code = "propagation_error"
    status_code = 422


# --- Conjunction screening ----------------------------------------------------


class ScreeningError(DebrisAIError):
    """Conjunction screening could not be completed."""

    code = "screening_error"
    status_code = 500


# --- ML / Risk ----------------------------------------------------------------


class ModelNotAvailableError(DebrisAIError):
    """The ML model file is missing or could not be loaded."""

    code = "model_not_available"
    status_code = 503


# --- Generic request ----------------------------------------------------------


class NotFoundError(DebrisAIError):
    """A requested resource does not exist."""

    code = "not_found"
    status_code = 404


class ValidationError(DebrisAIError):
    """Request parameters failed domain validation."""

    code = "validation_error"
    status_code = 422


class RequestTooLargeError(DebrisAIError):
    """Request body exceeds the maximum allowed size."""

    code = "request_too_large"
    status_code = 413
