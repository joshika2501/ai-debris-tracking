"""Structured logging configuration.

Call ``setup_logging`` once at application startup.  In *development* mode
the formatter emits human-readable lines; in *production* it emits
newline-delimited JSON that log aggregators (CloudWatch, Datadog, etc.)
can parse without a custom parser.

The module uses only the standard library ``logging`` package so it adds
no external dependency.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Literal


def _get_request_id() -> str:
    from app.core.middleware import request_id_ctx

    return request_id_ctx.get("")


class _JSONFormatter(logging.Formatter):
    """Emit one JSON object per log record."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        rid = _get_request_id()
        if rid:
            payload["request_id"] = rid
        if record.exc_info and record.exc_info[1] is not None:
            payload["exception"] = self.formatException(record.exc_info)
        extra = getattr(record, "extra_fields", None)
        if extra:
            payload["context"] = extra
        return json.dumps(payload, default=str)


class _TextFormatter(logging.Formatter):
    """Human-readable lines for local development."""

    fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    datefmt = "%H:%M:%S"

    def __init__(self) -> None:
        super().__init__(fmt=self.fmt, datefmt=self.datefmt)


def setup_logging(
    level: str = "INFO",
    fmt: Literal["json", "text"] = "text",
) -> None:
    """Configure the root logger once.

    Parameters
    ----------
    level:
        Root log level name (DEBUG, INFO, WARNING, ERROR, CRITICAL).
    fmt:
        ``"json"`` for structured output, ``"text"`` for development.
    """
    root = logging.getLogger()

    if root.handlers:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JSONFormatter() if fmt == "json" else _TextFormatter())

    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.addHandler(handler)

    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger for the calling module."""
    return logging.getLogger(name)
