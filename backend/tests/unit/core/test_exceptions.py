"""Tests for the application exception hierarchy."""

from __future__ import annotations

from app.core.exceptions import (
    ConfigurationError,
    DebrisAIError,
    ModelNotAvailableError,
    NotFoundError,
    PropagationError,
    ProviderError,
    ScreeningError,
    StaleDataError,
    TLEParseError,
    ValidationError,
)


class TestExceptionHierarchy:
    """Every application exception must inherit from DebrisAIError."""

    def test_all_subclasses_inherit_from_base(self) -> None:
        subclasses = [
            ConfigurationError,
            ProviderError,
            TLEParseError,
            StaleDataError,
            PropagationError,
            ScreeningError,
            ModelNotAvailableError,
            NotFoundError,
            ValidationError,
        ]
        for cls in subclasses:
            assert issubclass(cls, DebrisAIError), (
                f"{cls.__name__} must inherit DebrisAIError"
            )

    def test_base_is_exception(self) -> None:
        assert issubclass(DebrisAIError, Exception)


class TestExceptionAttributes:
    """Exceptions carry code, detail and context for structured handling."""

    def test_default_detail(self) -> None:
        err = DebrisAIError()
        assert err.detail == "An internal error occurred."

    def test_custom_detail(self) -> None:
        err = ProviderError("CelesTrak returned HTTP 503")
        assert err.detail == "CelesTrak returned HTTP 503"
        assert str(err) == "CelesTrak returned HTTP 503"

    def test_code_attribute(self) -> None:
        assert ProviderError.code == "provider_error"
        assert TLEParseError.code == "tle_parse_error"
        assert NotFoundError.code == "not_found"

    def test_status_code_attribute(self) -> None:
        assert ProviderError.status_code == 502
        assert TLEParseError.status_code == 422
        assert NotFoundError.status_code == 404
        assert StaleDataError.status_code == 503

    def test_context_defaults_to_empty_dict(self) -> None:
        err = DebrisAIError("test")
        assert err.context == {}

    def test_context_carries_internal_data(self) -> None:
        err = ProviderError(
            "Provider unreachable",
            context={"url": "https://celestrak.org/NORAD", "timeout": 30},
        )
        assert err.context["url"] == "https://celestrak.org/NORAD"
        assert err.context["timeout"] == 30


class TestExceptionCatchability:
    """Catching DebrisAIError catches all subclasses."""

    def test_catch_base_catches_provider_error(self) -> None:
        try:
            raise ProviderError("offline")
        except DebrisAIError as exc:
            assert exc.code == "provider_error"

    def test_catch_base_catches_propagation_error(self) -> None:
        try:
            raise PropagationError("SGP4 error code 6")
        except DebrisAIError as exc:
            assert exc.code == "propagation_error"
