"""Encrypted persistence of camera configuration."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from cryptography.fernet import Fernet

from .models import CameraRecord
from .security import decrypt_bytes, encrypt_bytes

_LOGGER = logging.getLogger(__name__)


class CameraStore:
    """Load and save camera records encrypted at rest."""

    def __init__(self, path: Path, fernet: Fernet) -> None:
        self._path = path
        self._fernet = fernet

    def load(self) -> list[CameraRecord]:
        if not self._path.is_file():
            return []
        try:
            raw = decrypt_bytes(self._fernet, self._path.read_bytes())
            payload = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError, json.JSONDecodeError) as err:
            _LOGGER.error("Kamerakonfiguration konnte nicht geladen werden: %s", err)
            raise
        cameras = payload.get("cameras", [])
        records: list[CameraRecord] = []
        for item in cameras:
            records.append(CameraRecord.model_validate(item))
        return records

    def save(self, cameras: list[CameraRecord]) -> None:
        payload = {
            "version": 1,
            "cameras": [camera.model_dump() for camera in cameras],
        }
        encrypted = encrypt_bytes(
            self._fernet, json.dumps(payload, ensure_ascii=False).encode("utf-8")
        )
        tmp = self._path.with_suffix(".tmp")
        tmp.write_bytes(encrypted)
        os.chmod(tmp, 0o600)
        tmp.replace(self._path)
        os.chmod(self._path, 0o600)
