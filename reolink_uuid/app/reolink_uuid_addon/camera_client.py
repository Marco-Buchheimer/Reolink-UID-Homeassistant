"""High-level camera session for LAN access and remote UID/P2P access."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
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


def _walk_values(payload: Any) -> list[tuple[str, Any]]:
    items: list[tuple[str, Any]] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            items.append((str(key), value))
            items.extend(_walk_values(value))
    elif isinstance(payload, list):
        for value in payload:
            items.extend(_walk_values(value))
    return items


def _find_first(payload: Any, *names: str) -> str | None:
    wanted = {name.lower() for name in names}
    for key, value in _walk_values(payload):
        if key.lower() in wanted and value not in (None, "", [], {}):
            if isinstance(value, (dict, list)):
                continue
            return str(value)
    return None


class CameraClient:
    """Maintain a logged-in session for one stored camera."""

    def __init__(self, record: CameraRecord, storage_dir: Path | None = None) -> None:
        self.record = record
        self.storage_dir = storage_dir
        self.host: Host | None = None
        self.p2p = None
        self.connection_mode = record.connection or "lan"
        self.last_error: str | None = None
        self.last_error_code: str | None = None
        self._p2p_status: dict[str, Any] = {}
        self._lock = asyncio.Lock()

    @property
    def connected(self) -> bool:
        return self.host is not None or self.p2p is not None

    async def connect(self, host_ip: str | None = None) -> Host | None:
        target = host_ip or self.record.host
        if target:
            try:
                return await self._connect_direct(target)
            except CameraClientError as err:
                if err.code == "invalid_credentials":
                    raise
                _LOGGER.info(
                    "Direkte Verbindung zu %s fehlgeschlagen, versuche UID-Fernzugriff: %s",
                    target,
                    err,
                )
        return await self.connect_p2p()

    async def connect_p2p(self) -> None:
        await self.close()
        async with self._lock:
            try:
                camera = await asyncio.to_thread(self._open_p2p_camera)
            except CameraClientError:
                raise
            except Exception as err:  # noqa: BLE001
                raise self._map_p2p_error(err) from err
            self.p2p = camera
            self.connection_mode = "p2p"
            self.record.connection = "p2p"
            self.last_error = None
            self.last_error_code = None
            await self._refresh_p2p_status()
        return None

    async def _connect_direct(self, target: str) -> Host:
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
        self.record.connection = "lan"
        self.connection_mode = "lan"
        self.last_error = None
        self.last_error_code = None
        return api

    def _open_p2p_camera(self):
        try:
            from pyneolink import Camera
            from pyneolink.core.bc import ProtocolError
            from pyneolink.errors import CameraConnectionError
        except ImportError as err:
            raise CameraClientError(
                "Der UID-Fernzugriff ist in dieser Installation nicht verfügbar.",
                code="p2p_unavailable",
            ) from err

        storage_dir = self.storage_dir
        if storage_dir is not None:
            storage_dir.mkdir(parents=True, exist_ok=True)
        camera = Camera(
            uid=self.record.uid,
            username=self.record.username,
            password=self.record.password,
            name=self.record.uid,
            discovery="relay",
            timeout=20.0,
            storage_dir=storage_dir,
        )
        try:
            camera.connect()
            camera.login()
            camera.start_dispatcher()
            wait_ready = getattr(camera, "_wait_for_session_ready", None)
            if callable(wait_ready):
                wait_ready()
        except ProtocolError as err:
            camera.close()
            message = str(err).lower()
            if "login" in message or "password" in message or "401" in message:
                raise CameraClientError(
                    "Anmeldung fehlgeschlagen. Benutzername oder Passwort sind ungültig.",
                    code="invalid_credentials",
                ) from err
            raise CameraClientError(
                f"Die UID-Fernverbindung wurde abgelehnt: {err}",
                code="api_error",
            ) from err
        except (CameraConnectionError, TimeoutError, OSError, ConnectionError) as err:
            camera.close()
            raise CameraClientError(
                "Die Kamera ist über die UID-Fernverbindung nicht erreichbar.",
                code="unreachable",
            ) from err
        except Exception:
            camera.close()
            raise
        reported = str(camera.get_uid() or self.record.uid).upper()
        if reported and not (
            reported.startswith(self.record.uid) or self.record.uid.startswith(reported)
        ):
            camera.close()
            raise CameraClientError(
                "Die gefundene Kamera hat eine andere UID als angegeben.",
                code="uid_mismatch",
            )
        return camera

    def _map_p2p_error(self, err: Exception) -> CameraClientError:
        text = str(err).lower()
        if "login" in text or "password" in text or "credential" in text:
            return CameraClientError(
                "Anmeldung fehlgeschlagen. Benutzername oder Passwort sind ungültig.",
                code="invalid_credentials",
            )
        return CameraClientError(
            "Die Kamera ist über die UID weder im lokalen Netz noch aus der Ferne erreichbar.",
            code="unreachable",
        )

    async def refresh(self) -> None:
        if not self.connected:
            await self.connect()
            return
        if self.p2p is not None:
            try:
                await self._refresh_p2p_status()
                self.last_error = None
                self.last_error_code = None
            except CameraClientError:
                raise
            except Exception as err:  # noqa: BLE001
                self.last_error = "Verbindung zur Kamera unterbrochen."
                self.last_error_code = "unreachable"
                raise CameraClientError(self.last_error, self.last_error_code) from err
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
        if self.p2p is not None:
            camera = self.p2p
            self.p2p = None
            try:
                await asyncio.to_thread(camera.close)
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Schließen der UID-Fernverbindung ist fehlgeschlagen.", exc_info=False)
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
        if self.p2p is not None:
            return [0]
        if self.host is None:
            return [0]
        channels = _safe_call(lambda: list(self.host.stream_channels), None)
        if not channels:
            channels = _safe_call(lambda: list(self.host.channels), [0])
        return channels or [0]

    async def get_snapshot(self, channel: int | None = None) -> bytes | None:
        if not self.connected:
            await self.connect()
        if self.p2p is not None:
            try:
                image = await asyncio.to_thread(self.p2p.snapshot)
            except Exception as err:  # noqa: BLE001
                raise CameraClientError(
                    "Snapshot konnte nicht geladen werden.",
                    code="snapshot_failed",
                ) from err
            if isinstance(image, (bytes, bytearray)):
                return bytes(image)
            return None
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
        if not self.connected:
            await self.connect()
        if self.p2p is not None:
            quality = "sub" if stream == "sub" else "main"
            return f"p2p:{quality}"
        assert self.host is not None
        try:
            return await self.host.get_stream_source(channel, None, stream, False)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Stream-URL konnte nicht ermittelt werden.", exc_info=False)
            return None

    async def _refresh_p2p_status(self) -> None:
        if self.p2p is None:
            return
        info = await asyncio.to_thread(self.p2p.info)
        motion: dict[str, Any] = {}
        try:
            motion = await asyncio.to_thread(self.p2p.motion_status)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Bewegungsstatus über UID-Fernzugriff nicht lesbar.", exc_info=False)
        device = info.get("device") if isinstance(info, dict) else {}
        event_type = str(motion.get("type") or "")
        active = bool(motion.get("active"))
        self._p2p_status = {
            "name": _find_first(device, "name", "devName") or info.get("name") or self.record.name,
            "model": _find_first(device, "model", "type") or UNKNOWN,
            "firmware": _find_first(device, "firmVersion", "firmware", "firmwareVersion"),
            "hardware": _find_first(device, "hardwareVersion", "hardware"),
            "mac": _find_first(device, "mac", "macAddress"),
            "serial": _find_first(device, "serial", "serialNumber"),
            "uid": str(info.get("uid") or self.record.uid),
            "connected_address": info.get("connected_address"),
            "motion": active and event_type in {"motion", "human", "vehicle", "unknown"},
            "person": active and event_type == "human",
            "vehicle": active and event_type == "vehicle",
            "animal": False,
            "doorbell": False,
        }

    def capabilities(self) -> dict[str, bool]:
        if self.p2p is not None:
            return {
                "stream": True,
                "snapshot": True,
                "motion": True,
                "person": True,
                "vehicle": True,
                "animal": False,
                "doorbell": False,
                "wifi": False,
                "ptz": False,
                "battery": False,
                "nvr": False,
            }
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
        online = self.connected and self.last_error is None
        channels_payload: list[dict[str, Any]] = []
        capabilities = self.capabilities()
        if self.p2p is not None:
            status = self._p2p_status
            channels_payload.append(
                {
                    "channel": 0,
                    "name": status.get("name") or self.record.name,
                    "uid": status.get("uid") or self.record.uid,
                    "model": status.get("model") or UNKNOWN,
                    "motion": bool(status.get("motion")),
                    "person": bool(status.get("person")),
                    "vehicle": bool(status.get("vehicle")),
                    "animal": bool(status.get("animal")),
                    "doorbell": bool(status.get("doorbell")),
                    "wifi_signal": None,
                }
            )
            primary = channels_payload[0]
            return {
                "uid": self.record.uid,
                "reported_uid": status.get("uid") or self.record.uid,
                "name": self.record.name,
                "host": self.record.host,
                "connection": "p2p",
                "online": online,
                "model": status.get("model"),
                "firmware": status.get("firmware"),
                "hardware": status.get("hardware"),
                "mac": status.get("mac"),
                "serial": status.get("serial"),
                "capabilities": capabilities,
                "features": self.record.features.model_dump(),
                "channels": channels_payload,
                "motion": bool(primary.get("motion")),
                "person": bool(primary.get("person")),
                "vehicle": bool(primary.get("vehicle")),
                "animal": bool(primary.get("animal")),
                "doorbell": bool(primary.get("doorbell")),
                "wifi_signal": None,
                "last_error": self.last_error,
                "last_error_code": self.last_error_code,
            }

        api = self.host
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
            "connection": self.record.connection or "lan",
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
