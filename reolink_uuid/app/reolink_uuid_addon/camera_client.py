"""High-level wrapper around reolink-aio for one camera or NVR."""

from __future__ import annotations

import logging
from typing import Any

from reolink_aio.api import Host
from reolink_aio.exceptions import (
    ApiError,
    CredentialsInvalidError,
    ReolinkConnectionError,
    ReolinkError,
)

from .models import CameraRecord

_LOGGER = logging.getLogger(__name__)

UNKNOWN = "unknown"


class CameraClientError(RuntimeError):
    """Raised when a camera operation fails."""

    def __init__(self, message: str, code: str = "camera_error") -> None:
        super().__init__(message)
        self.code = code


def _safe_call(func, default=None):
    try:
        return func()
    except Exception:  # noqa: BLE001 - library getters raise when data is missing
        return default


class CameraClient:
    """Maintain a logged-in reolink-aio session for one stored camera."""

    def __init__(self, record: CameraRecord) -> None:
        self.record = record
        self.host: Host | None = None
        self.last_error: str | None = None
        self.last_error_code: str | None = None

    async def connect(self, host_ip: str | None = None) -> Host:
        target = host_ip or self.record.host
        if not target:
            raise CameraClientError(
                "Für diese Kamera ist keine IP-Adresse bekannt.",
                code="host_unknown",
            )
        await self.close()
        api = Host(
            target,
            self.record.username,
            self.record.password,
            uid=self.record.uid,
        )
        try:
            await api.get_host_data()
            await api.get_states()
        except CredentialsInvalidError as err:
            await self._logout_quietly(api)
            raise CameraClientError(
                "Anmeldung fehlgeschlagen. Benutzername oder Passwort sind ungültig.",
                code="invalid_credentials",
            ) from err
        except ReolinkConnectionError as err:
            await self._logout_quietly(api)
            raise CameraClientError(
                f"Die Kamera unter {target} ist nicht erreichbar.",
                code="unreachable",
            ) from err
        except (ApiError, ReolinkError) as err:
            await self._logout_quietly(api)
            raise CameraClientError(
                f"Die Kamera hat die Verbindung abgelehnt: {err}",
                code="api_error",
            ) from err
        except Exception as err:  # noqa: BLE001
            await self._logout_quietly(api)
            raise CameraClientError(
                f"Unerwarteter Verbindungsfehler: {err}",
                code="unexpected",
            ) from err

        reported_uid = str(_safe_call(lambda: api.uid, UNKNOWN) or UNKNOWN).upper()
        if reported_uid and reported_uid != UNKNOWN.upper():
            host_matches = reported_uid.startswith(self.record.uid) or self.record.uid.startswith(reported_uid)
            if not host_matches:
                channels = _safe_call(lambda: list(api.channels), []) or []
                channel_uids = [
                    str(_safe_call(lambda ch=channel: api.camera_uid(ch), "") or "").upper()
                    for channel in channels
                ]
                channel_matches = any(
                    uid.startswith(self.record.uid) or self.record.uid.startswith(uid)
                    for uid in channel_uids
                    if uid
                )
                if not channel_matches:
                    await self._logout_quietly(api)
                    raise CameraClientError(
                        "Die gefundene Kamera hat eine andere UID als angegeben.",
                        code="uid_mismatch",
                    )

        self.host = api
        self.record.host = target
        self.last_error = None
        self.last_error_code = None
        return api

    async def refresh(self) -> None:
        if self.host is None:
            await self.connect()
            return
        try:
            await self.host.get_states()
            self.last_error = None
            self.last_error_code = None
        except CredentialsInvalidError as err:
            self.last_error = "Anmeldung fehlgeschlagen. Benutzername oder Passwort sind ungültig."
            self.last_error_code = "invalid_credentials"
            raise CameraClientError(self.last_error, self.last_error_code) from err
        except (ReolinkConnectionError, ReolinkError, OSError) as err:
            self.last_error = "Verbindung zur Kamera unterbrochen."
            self.last_error_code = "unreachable"
            raise CameraClientError(self.last_error, self.last_error_code) from err

    async def close(self) -> None:
        if self.host is None:
            return
        await self._logout_quietly(self.host)
        self.host = None

    @staticmethod
    async def _logout_quietly(api: Host) -> None:
        try:
            await api.logout()
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Abmelden der Kamera ist fehlgeschlagen.", exc_info=False)

    def snapshot_channels(self) -> list[int]:
        if self.host is None:
            return [0]
        channels = _safe_call(lambda: list(self.host.stream_channels), None)
        if not channels:
            channels = _safe_call(lambda: list(self.host.channels), [0])
        return channels or [0]

    async def get_snapshot(self, channel: int | None = None) -> bytes | None:
        if self.host is None:
            await self.connect()
        assert self.host is not None
        target_channel = 0 if channel is None else channel
        try:
            return await self.host.get_snapshot(target_channel)
        except Exception as err:  # noqa: BLE001
            raise CameraClientError(
                "Snapshot konnte nicht geladen werden.",
                code="snapshot_failed",
            ) from err

    async def get_stream_url(self, channel: int = 0, stream: str = "sub") -> str | None:
        if self.host is None:
            await self.connect()
        assert self.host is not None
        try:
            return await self.host.get_stream_source(channel, None, stream, False)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Stream-URL konnte nicht ermittelt werden.", exc_info=False)
            return None

    def capabilities(self) -> dict[str, bool]:
        api = self.host
        if api is None:
            return {key: False for key in ("stream", "snapshot", "motion", "person", "vehicle", "animal", "doorbell", "wifi")}
        channel = 0
        channels = self.snapshot_channels()
        if channels:
            channel = channels[0]
        ai_types = [item.lower() for item in (_safe_call(lambda: api.ai_supported_types(channel), []) or [])]
        return {
            "stream": bool(_safe_call(lambda: api.supported(channel, "stream"), True)),
            "snapshot": bool(_safe_call(lambda: api.supported(channel, "snapshot"), True)),
            "motion": True,
            "person": "people" in ai_types or "person" in ai_types or bool(_safe_call(lambda: api.supported(channel, "ai_people"), False)),
            "vehicle": "vehicle" in ai_types or bool(_safe_call(lambda: api.supported(channel, "ai_vehicle"), False)),
            "animal": "dog_cat" in ai_types or "animal" in ai_types or bool(_safe_call(lambda: api.supported(channel, "ai_dog_cat"), False)),
            "doorbell": bool(_safe_call(lambda: api.is_doorbell(channel), False)),
            "wifi": _safe_call(lambda: api.wifi_signal(channel), None) is not None,
            "ptz": bool(_safe_call(lambda: api.supported(channel, "ptz"), False)),
            "battery": bool(_safe_call(lambda: api.is_battery, False)),
            "nvr": bool(_safe_call(lambda: api.is_nvr, False)),
        }

    def status_payload(self) -> dict[str, Any]:
        api = self.host
        online = api is not None and self.last_error is None
        channels_payload: list[dict[str, Any]] = []
        capabilities = self.capabilities()
        if api is not None:
            for channel in self.snapshot_channels():
                ai_person = bool(
                    _safe_call(lambda ch=channel: api.ai_detected("people", ch), False)
                    or _safe_call(lambda ch=channel: api.ai_detected("person", ch), False)
                )
                channels_payload.append(
                    {
                        "channel": channel,
                        "name": _safe_call(lambda ch=channel: api.camera_name(ch), self.record.name),
                        "uid": _safe_call(lambda ch=channel: api.camera_uid(ch), self.record.uid),
                        "model": _safe_call(lambda ch=channel: api.camera_model(ch), None)
                        or _safe_call(lambda: api.model, UNKNOWN),
                        "motion": bool(_safe_call(lambda ch=channel: api.motion_detected(ch), False)),
                        "person": ai_person,
                        "vehicle": bool(_safe_call(lambda ch=channel: api.ai_detected("vehicle", ch), False)),
                        "animal": bool(
                            _safe_call(lambda ch=channel: api.ai_detected("dog_cat", ch), False)
                            or _safe_call(lambda ch=channel: api.ai_detected("animal", ch), False)
                        ),
                        "doorbell": bool(_safe_call(lambda ch=channel: api.visitor_detected(ch), False)),
                        "wifi_signal": _safe_call(lambda ch=channel: api.wifi_signal(ch), None),
                    }
                )
        model = None
        firmware = None
        mac = None
        serial = None
        hardware = None
        reported_uid = self.record.uid
        if api is not None:
            model = _safe_call(lambda: api.model, None)
            firmware = _safe_call(lambda: api.sw_version, None)
            mac = _safe_call(lambda: api.mac_address, None)
            serial = _safe_call(lambda: api.serial(), None)
            hardware = _safe_call(lambda: api.hardware_version, None)
            reported_uid = _safe_call(lambda: api.uid, self.record.uid) or self.record.uid
        primary = channels_payload[0] if channels_payload else {}
        return {
            "uid": self.record.uid,
            "reported_uid": reported_uid,
            "name": self.record.name,
            "host": self.record.host,
            "online": online,
            "model": model or primary.get("model"),
            "firmware": firmware,
            "hardware": hardware,
            "mac": mac,
            "serial": serial,
            "capabilities": capabilities,
            "features": self.record.features.model_dump(),
            "channels": channels_payload,
            "motion": bool(primary.get("motion")),
            "person": bool(primary.get("person")),
            "vehicle": bool(primary.get("vehicle")),
            "animal": bool(primary.get("animal")),
            "doorbell": bool(primary.get("doorbell")),
            "wifi_signal": primary.get("wifi_signal"),
            "last_error": self.last_error,
            "last_error_code": self.last_error_code,
        }
