"""Tests for the structured logging configuration."""

from __future__ import annotations

import json
import logging

from app.core.logging import _JSONFormatter, _TextFormatter, get_logger, setup_logging


class TestJSONFormatter:
    """The JSON formatter emits parseable, single-line JSON."""

    def test_output_is_valid_json(self) -> None:
        formatter = _JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="hello",
            args=(),
            exc_info=None,
        )
        line = formatter.format(record)
        parsed = json.loads(line)
        assert parsed["message"] == "hello"
        assert parsed["level"] == "INFO"
        assert parsed["logger"] == "test"
        assert "timestamp" in parsed

    def test_includes_exception_info(self) -> None:
        formatter = _JSONFormatter()
        try:
            raise ValueError("boom")
        except ValueError:
            import sys

            record = logging.LogRecord(
                name="test",
                level=logging.ERROR,
                pathname="",
                lineno=0,
                msg="failed",
                args=(),
                exc_info=sys.exc_info(),
            )
        line = formatter.format(record)
        parsed = json.loads(line)
        assert "exception" in parsed
        assert "ValueError" in parsed["exception"]

    def test_includes_extra_fields(self) -> None:
        formatter = _JSONFormatter()
        record = logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="context test",
            args=(),
            exc_info=None,
        )
        record.extra_fields = {"provider": "celestrak", "ttl": 7200}  # type: ignore[attr-defined]
        line = formatter.format(record)
        parsed = json.loads(line)
        assert parsed["context"]["provider"] == "celestrak"


class TestTextFormatter:
    """The text formatter produces readable lines for development."""

    def test_includes_level_and_message(self) -> None:
        formatter = _TextFormatter()
        record = logging.LogRecord(
            name="test.module",
            level=logging.WARNING,
            pathname="",
            lineno=0,
            msg="something happened",
            args=(),
            exc_info=None,
        )
        line = formatter.format(record)
        assert "WARNING" in line
        assert "something happened" in line
        assert "test.module" in line


class TestSetupLogging:
    """setup_logging configures the root logger."""

    def test_does_not_add_duplicate_handlers(self) -> None:
        root = logging.getLogger()
        original_count = len(root.handlers)
        setup_logging(level="INFO", fmt="text")
        setup_logging(level="INFO", fmt="text")
        assert len(root.handlers) <= original_count + 1

    def test_cleanup(self) -> None:
        """Remove handlers added by tests so other tests are not affected."""
        root = logging.getLogger()
        root.handlers.clear()


class TestGetLogger:
    """get_logger returns a named logger."""

    def test_returns_named_logger(self) -> None:
        log = get_logger("debris_ai.core.test")
        assert log.name == "debris_ai.core.test"
        assert isinstance(log, logging.Logger)
