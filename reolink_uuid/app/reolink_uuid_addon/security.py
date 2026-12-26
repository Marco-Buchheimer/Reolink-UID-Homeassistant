"""Credential encryption and API token handling."""

from __future__ import annotations

import hmac
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


def _write_private(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    os.chmod(path, 0o600)


def load_or_create_fernet(key_file: Path) -> Fernet:
    """Load the Fernet key or create a new one with restricted permissions."""
    if key_file.is_file():
        key = key_file.read_bytes().strip()
        return Fernet(key)
    key = Fernet.generate_key()
    _write_private(key_file, key)
    return Fernet(key)


def load_or_create_token(token_file: Path) -> str:
    """Load the integration API token or create a new one."""
    if token_file.is_file():
        token = token_file.read_text(encoding="utf-8").strip()
        if token:
            return token
    token = secrets.token_urlsafe(32)
    _write_private(token_file, token.encode("utf-8"))
    return token


def encrypt_bytes(fernet: Fernet, payload: bytes) -> bytes:
    return fernet.encrypt(payload)


def decrypt_bytes(fernet: Fernet, payload: bytes) -> bytes:
    try:
        return fernet.decrypt(payload)
    except InvalidToken as err:
        raise ValueError("Gespeicherte Kameradaten konnten nicht entschlüsselt werden.") from err


def tokens_match(expected: str, provided: str | None) -> bool:
    if not provided:
        return False
    return hmac.compare_digest(expected.encode("utf-8"), provided.encode("utf-8"))
