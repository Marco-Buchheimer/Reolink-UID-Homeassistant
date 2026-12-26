"""QR code decoding for uploaded images and camera frames."""

from __future__ import annotations

import io
import logging

from PIL import Image, ImageOps, UnidentifiedImageError

from .uid import UidValidationError, extract_uid_from_payload

_LOGGER = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 8 * 1024 * 1024


class QrDecodeError(ValueError):
    """Raised when an image cannot be decoded as a Reolink QR code."""


def _open_image(data: bytes) -> Image.Image:
    if not data:
        raise QrDecodeError("Es wurde kein Bild übermittelt.")
    if len(data) > MAX_IMAGE_BYTES:
        raise QrDecodeError("Das Bild ist größer als 8 MB.")
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except UnidentifiedImageError as err:
        raise QrDecodeError("Die Datei ist kein unterstütztes Bild.") from err
    except OSError as err:
        raise QrDecodeError("Das Bild konnte nicht gelesen werden.") from err
    return ImageOps.exif_transpose(image).convert("RGB")


def _decode_with_pyzbar(image: Image.Image) -> list[str]:
    try:
        from pyzbar.pyzbar import decode
    except Exception:  # noqa: BLE001 - zbar library may be missing
        _LOGGER.debug("pyzbar/zbar ist nicht verfügbar.")
        return []
    payloads: list[str] = []
    try:
        results = decode(image)
    except Exception:  # noqa: BLE001
        _LOGGER.debug("pyzbar konnte das Bild nicht dekodieren.", exc_info=False)
        return []
    for result in results:
        try:
            payloads.append(result.data.decode("utf-8"))
        except UnicodeDecodeError:
            payloads.append(result.data.decode("latin-1", errors="replace"))
    return payloads


def _decode_with_opencv(image: Image.Image) -> list[str]:
    try:
        import cv2
        import numpy as np
    except ImportError:
        return []
    array = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    detector = cv2.QRCodeDetector()
    payloads: list[str] = []
    try:
        ok, decoded, _points, _ = detector.detectAndDecodeMulti(array)
        if ok:
            payloads.extend([item for item in decoded if item])
    except Exception:  # noqa: BLE001
        value, _points, _ = detector.detectAndDecode(array)
        if value:
            payloads.append(value)
    if not payloads:
        value, _points, _ = detector.detectAndDecode(array)
        if value:
            payloads.append(value)
    return payloads


def _decode_with_pillow_fallback(image: Image.Image) -> list[str]:
    """Try a higher-contrast variant if the first decode failed."""
    gray = ImageOps.grayscale(image)
    boosted = ImageOps.autocontrast(gray)
    return _decode_with_pyzbar(boosted.convert("RGB"))


def decode_qr_payloads(data: bytes) -> list[str]:
    """Return all QR payloads found in an image."""
    image = _open_image(data)
    payloads = _decode_with_pyzbar(image)
    if not payloads:
        payloads = _decode_with_opencv(image)
    if not payloads:
        payloads = _decode_with_pillow_fallback(image)
    if not payloads:
        payloads = _decode_with_opencv(ImageOps.autocontrast(ImageOps.grayscale(image)).convert("RGB"))
    if not payloads:
        raise QrDecodeError(
            "Im Bild wurde kein QR-Code erkannt. "
            "Bitte den Code näher und scharf aufnehmen oder die UID manuell eingeben."
        )
    return payloads


def decode_reolink_qr(data: bytes) -> dict[str, str]:
    """Decode an image and extract the Reolink UID."""
    payloads = decode_qr_payloads(data)
    last_error = "Im QR-Code wurde keine gültige Reolink-UID gefunden."
    for payload in payloads:
        try:
            uid = extract_uid_from_payload(payload)
        except UidValidationError as err:
            last_error = str(err)
            continue
        return {"uid": uid, "payload": payload}
    raise QrDecodeError(last_error)
