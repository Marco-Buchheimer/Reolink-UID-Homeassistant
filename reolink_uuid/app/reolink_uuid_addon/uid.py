"""Reolink UID validation and extraction.

Reolink devices do not use RFC 4122 UUIDs. The identifier printed on the
camera is a UID: typically 16 alphanumeric characters, often starting with
9527. Older models may start with XCPTP. The QR code on the device encodes
this same UID and does not contain the password.
"""

from __future__ import annotations

import json
import re
from urllib.parse import parse_qs, urlparse

from .const import TYPICAL_UID_PREFIXES, UID_MAX_LENGTH, UID_MIN_LENGTH, UID_PATTERN

_UID_RE = re.compile(UID_PATTERN)
_EMBEDDED_UID_RE = re.compile(r"\b(9527[0-9A-Z]{8,16}|XCPTP[0-9A-Z]{7,15}|[0-9A-Z]{16})\b")
_WIFI_QR_RE = re.compile(r"<QR>.*<S>.*</S>.*<P>.*</P>", re.IGNORECASE | re.DOTALL)


class UidValidationError(ValueError):
    """Raised when a UID or QR payload is invalid."""


def normalize_uid(value: str) -> str:
    """Normalize user input to a comparable UID."""
    if value is None:
        raise UidValidationError("Es wurde keine UID angegeben.")
    cleaned = str(value).strip().upper().replace(" ", "").replace("-", "")
    if cleaned.startswith("UUID:"):
        cleaned = cleaned[5:]
    if cleaned.startswith("UID:"):
        cleaned = cleaned[4:]
    return cleaned


def validate_uid(value: str) -> str:
    """Validate and return a normalized Reolink UID."""
    uid = normalize_uid(value)
    if not uid:
        raise UidValidationError("Die UID darf nicht leer sein.")
    if len(uid) < UID_MIN_LENGTH or len(uid) > UID_MAX_LENGTH:
        raise UidValidationError(
            "Eine Reolink-UID besteht in der Regel aus 16 Zeichen. "
            f"Empfangen wurden {len(uid)} Zeichen."
        )
    if not _UID_RE.fullmatch(uid):
        raise UidValidationError(
            "Die UID darf nur Großbuchstaben und Ziffern enthalten."
        )
    return uid


def looks_like_wifi_qr(payload: str) -> bool:
    """Return True if the payload is a Reolink Wi-Fi configuration QR code."""
    return bool(_WIFI_QR_RE.search(payload or ""))


def extract_uid_from_payload(payload: str) -> str:
    """Extract a camera UID from a QR payload, URL, JSON object or raw UID."""
    if payload is None:
        raise UidValidationError("Der QR-Code enthält keine Daten.")
    text = str(payload).strip()
    if not text:
        raise UidValidationError("Der QR-Code ist leer.")
    if looks_like_wifi_qr(text):
        raise UidValidationError(
            "Dieser QR-Code konfiguriert das WLAN der Kamera. "
            "Zum Hinzufügen wird der Geräte-QR-Code mit der UID benötigt."
        )

    candidates: list[str] = []
    try:
        candidates.append(validate_uid(text))
    except UidValidationError:
        pass

    parsed = urlparse(text)
    if parsed.scheme and parsed.netloc:
        query = parse_qs(parsed.query)
        for key in ("uid", "UID", "uuid", "UUID", "id"):
            for item in query.get(key, []):
                candidates.append(item)
        if parsed.path:
            candidates.append(parsed.path.rsplit("/", 1)[-1])

    if text.startswith("{") and text.endswith("}"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            for key in ("uid", "UID", "uuid", "UUID", "id"):
                if key in data and data[key]:
                    candidates.append(str(data[key]))

    for match in _EMBEDDED_UID_RE.findall(text.upper()):
        candidates.append(match)

    errors: list[str] = []
    for candidate in candidates:
        try:
            uid = validate_uid(candidate)
        except UidValidationError as err:
            errors.append(str(err))
            continue
        return uid

    raise UidValidationError(
        "Im QR-Code wurde keine gültige Reolink-UID gefunden. "
        "Der Geräte-QR-Code enthält die 16-stellige UID, kein Passwort."
    )


def uid_hint(uid: str) -> str:
    """Return a short human-readable classification of the UID."""
    if uid.startswith(TYPICAL_UID_PREFIXES):
        return "typical"
    return "generic"
