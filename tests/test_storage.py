"""Tests for encrypted camera storage."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "reolink_uuid" / "app"
sys.path.insert(0, str(ROOT))

from reolink_uuid_addon.models import CameraRecord  # noqa: E402
from reolink_uuid_addon.security import load_or_create_fernet  # noqa: E402
from reolink_uuid_addon.storage import CameraStore  # noqa: E402


def test_encrypt_roundtrip(tmp_path: Path) -> None:
    fernet = load_or_create_fernet(tmp_path / "secret.key")
    store = CameraStore(tmp_path / "cameras.enc", fernet)
    record = CameraRecord(
        uid="95270002FF7BA73Y",
        name="Einfahrt",
        username="admin",
        password="super-secret",
        host="192.168.1.20",
    )
    store.save([record])
    raw = (tmp_path / "cameras.enc").read_bytes()
    assert b"super-secret" not in raw
    loaded = store.load()
    assert loaded[0].password == "super-secret"
    assert loaded[0].uid == "95270002FF7BA73Y"
