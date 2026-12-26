"""Tests for Reolink UID parsing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "reolink_uuid" / "app"
sys.path.insert(0, str(ROOT))

from reolink_uuid_addon.uid import (  # noqa: E402
    UidValidationError,
    extract_uid_from_payload,
    validate_uid,
)


def test_validate_typical_uid() -> None:
    assert validate_uid("95270002ff7ba73y") == "95270002FF7BA73Y"


def test_validate_legacy_uid() -> None:
    assert validate_uid("xcpt0123456789ab") == "XCPT0123456789AB"


def test_reject_short_uid() -> None:
    with pytest.raises(UidValidationError):
        validate_uid("9527")


def test_extract_from_qr_plain() -> None:
    assert extract_uid_from_payload("95270002FF7BA73Y") == "95270002FF7BA73Y"


def test_extract_from_url() -> None:
    payload = "https://reolink.example/add?uid=95270002FF7BA73Y"
    assert extract_uid_from_payload(payload) == "95270002FF7BA73Y"


def test_extract_from_json() -> None:
    assert extract_uid_from_payload('{"uid":"95270002FF7BA73Y"}') == "95270002FF7BA73Y"


def test_reject_wifi_qr() -> None:
    payload = "<QR><S>wlan</S><P>secret</P><C>A73Y</C></QR>"
    with pytest.raises(UidValidationError, match="WLAN"):
        extract_uid_from_payload(payload)
