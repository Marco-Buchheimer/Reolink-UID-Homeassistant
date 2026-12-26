"""Tests for secret redaction."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "reolink_uuid" / "app"
sys.path.insert(0, str(ROOT))

from reolink_uuid_addon.logging_setup import redact_data, redact_text  # noqa: E402


def test_redact_password_field() -> None:
    assert "secret" not in redact_text("password=secret")
    assert "***" in redact_text("password=secret")


def test_redact_rtsp_url() -> None:
    text = redact_text("rtsp://admin:secret@192.168.1.20:554/stream")
    assert "secret" not in text
    assert "admin:***@" in text


def test_redact_nested_dict() -> None:
    cleaned = redact_data({"username": "admin", "password": "secret", "nested": {"token": "abc"}})
    assert cleaned["password"] == "***"
    assert cleaned["nested"]["token"] == "***"
    assert cleaned["username"] == "admin"
