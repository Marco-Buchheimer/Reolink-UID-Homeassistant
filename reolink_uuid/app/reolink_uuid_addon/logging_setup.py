"""Logging helpers that keep secrets out of log records."""

from __future__ import annotations

import logging
import re
from typing import Any

from .const import REDACT_KEYS

_PASSWORD_IN_URL = re.compile(r"(://[^:/?#]+):([^@/?#]+)@", re.IGNORECASE)
_KEY_VALUE = re.compile(
    r"(?i)\b(" + "|".join(sorted(REDACT_KEYS)) + r")\b(\s*[=:]\s*)([^\s,;]+)"
)


def redact_text(value: str) -> str:
    """Remove credentials from a log string."""
    redacted = _PASSWORD_IN_URL.sub(r"\1:***@", value)
    return _KEY_VALUE.sub(r"\1\2***", redacted)


def redact_data(value: Any) -> Any:
    """Return a copy of nested data with secret fields replaced."""
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            if str(key).lower() in REDACT_KEYS:
                cleaned[key] = "***"
            else:
                cleaned[key] = redact_data(item)
        return cleaned
    if isinstance(value, list):
        return [redact_data(item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


class RedactingFilter(logging.Filter):
    """Filter that redacts secrets from log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = redact_data(record.args)
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    redact_text(arg) if isinstance(arg, str) else arg for arg in record.args
                )
        return True


def setup_logging(level: str = "info") -> None:
    """Configure application logging."""
    numeric = getattr(logging, level.upper(), logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
    )
    handler.addFilter(RedactingFilter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(numeric)
    logging.getLogger("reolink_aio").setLevel(max(numeric, logging.WARNING))
    logging.getLogger("uvicorn.access").setLevel(max(numeric, logging.INFO))
