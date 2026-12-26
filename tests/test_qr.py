"""Tests for QR image decoding."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / "reolink_uuid" / "app"
sys.path.insert(0, str(ROOT))

from reolink_uuid_addon.qr import QrDecodeError, decode_reolink_qr  # noqa: E402


def _qr_png(payload: str) -> bytes:
    qrcode = pytest.importorskip("qrcode")
    image = qrcode.make(payload)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_decode_reolink_qr() -> None:
    result = decode_reolink_qr(_qr_png("95270002FF7BA73Y"))
    assert result["uid"] == "95270002FF7BA73Y"


def test_decode_rejects_non_image() -> None:
    with pytest.raises(QrDecodeError):
        decode_reolink_qr(b"not-an-image")


def test_decode_rejects_image_without_qr() -> None:
    image = Image.new("RGB", (120, 120), "white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    with pytest.raises(QrDecodeError):
        decode_reolink_qr(buffer.getvalue())
