"""Lifecycle management for all configured cameras."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from .camera_client import CameraClient, CameraClientError
from .discovery import discover_devices, find_host_for_uid
from .models import (
    CameraCreateRequest,
    CameraRecord,
    CameraUpdateRequest,
    default_features_from_capabilities,
    utcnow,
)
from .storage import CameraStore
from .uid import validate_uid

_LOGGER = logging.getLogger(__name__)


class DuplicateCameraError(ValueError):
    """Raised when a UID is already registered."""


class CameraNotFoundError(KeyError):
    """Raised when a UID is unknown."""


class CameraManager:
    """Own camera records, sessions, polling and rediscovery."""

    def __init__(self, store: CameraStore, poll_interval: int, discovery_interval: int) -> None:
        self._store = store
        self._poll_interval = poll_interval
        self._discovery_interval = discovery_interval
        self._records: dict[str, CameraRecord] = {}
        self._clients: dict[str, CameraClient] = {}
        self._lock = asyncio.Lock()
        self._tasks: list[asyncio.Task] = []
        self._last_discovery: list[dict[str, Any]] = []
        self._running = False

    async def start(self) -> None:
        records = self._store.load()
        for record in records:
            self._records[record.uid] = record
            self._clients[record.uid] = CameraClient(record)
        self._running = True
        self._tasks = [
            asyncio.create_task(self._poll_loop(), name="camera-poll"),
            asyncio.create_task(self._discovery_loop(), name="camera-discovery"),
        ]
        await self.refresh_all()

    async def stop(self) -> None:
        self._running = False
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
        for client in self._clients.values():
            await client.close()

    def list_public(self) -> list[dict[str, Any]]:
        items = []
        for uid, record in sorted(self._records.items(), key=lambda item: item[1].name.lower()):
            payload = record.public_dict()
            payload.update(self._clients[uid].status_payload())
            payload["username"] = record.username
            items.append(payload)
        return items

    def get_record(self, uid: str) -> CameraRecord:
        normalized = validate_uid(uid)
        record = self._records.get(normalized)
        if record is None:
            raise CameraNotFoundError(normalized)
        return record

    def get_client(self, uid: str) -> CameraClient:
        record = self.get_record(uid)
        return self._clients[record.uid]

    def get_public(self, uid: str) -> dict[str, Any]:
        record = self.get_record(uid)
        payload = record.public_dict()
        payload.update(self._clients[record.uid].status_payload())
        payload["username"] = record.username
        return payload

    async def add_camera(self, request: CameraCreateRequest) -> dict[str, Any]:
        uid = validate_uid(request.uid)
        async with self._lock:
            if uid in self._records:
                raise DuplicateCameraError(
                    "Diese Kamera ist bereits registriert. "
                    "Es wird kein zweites Gerät angelegt."
                )

        host = request.host
        discovery_notes: list[str] = []
        if not host:
            host = await self._resolve_host(uid, request.username, request.password)
            if host:
                discovery_notes.append(f"Kamera im LAN unter {host} gefunden.")
            else:
                raise CameraClientError(
                    "Die Kamera wurde im lokalen Netz nicht gefunden. "
                    "Bitte prüfen, ob sie eingeschaltet und im selben Netz ist, "
                    "oder die IP-Adresse manuell angeben.",
                    code="not_discovered",
                )

        record = CameraRecord(
            uid=uid,
            name=request.name or f"Reolink {uid[-4:]}",
            username=request.username,
            password=request.password,
            host=host,
        )
        client = CameraClient(record)
        await client.connect(host)
        capabilities = client.capabilities()
        record.features = default_features_from_capabilities(capabilities)
        if not request.name:
            detected_name = client.status_payload().get("name")
            if detected_name and detected_name != "unknown":
                record.name = str(detected_name)
        record.updated_at = utcnow()

        async with self._lock:
            if uid in self._records:
                await client.close()
                raise DuplicateCameraError(
                    "Diese Kamera ist bereits registriert. "
                    "Es wird kein zweites Gerät angelegt."
                )
            self._records[uid] = record
            self._clients[uid] = client
            self._persist()

        payload = self.get_public(uid)
        payload["setup_notes"] = discovery_notes
        return payload

    async def update_camera(self, uid: str, request: CameraUpdateRequest) -> dict[str, Any]:
        async with self._lock:
            record = self.get_record(uid)
            reconnect = False
            if request.name:
                record.name = request.name
            if request.username:
                record.username = request.username
                reconnect = True
            if request.password:
                record.password = request.password
                reconnect = True
            if request.host is not None:
                record.host = request.host or None
                reconnect = True
            if request.features is not None:
                record.features = request.features
            record.updated_at = utcnow()
            client = self._clients[record.uid]
            client.record = record
            self._persist()

        if reconnect:
            await self.test_camera(uid)
        return self.get_public(uid)

    async def remove_camera(self, uid: str) -> None:
        async with self._lock:
            record = self.get_record(uid)
            client = self._clients.pop(record.uid)
            self._records.pop(record.uid)
            self._persist()
        await client.close()

    async def test_camera(self, uid: str) -> dict[str, Any]:
        record = self.get_record(uid)
        client = self._clients[record.uid]
        host = record.host
        if not host:
            found = await find_host_for_uid(record.uid, include_subnet_scan=True)
            if not found:
                raise CameraClientError(
                    "Die Kamera wurde im lokalen Netz nicht gefunden.",
                    code="not_discovered",
                )
            host = found.host
        try:
            await client.connect(host)
        except CameraClientError:
            found = await find_host_for_uid(record.uid, include_subnet_scan=True)
            if found and found.host != host:
                await client.connect(found.host)
                host = found.host
            else:
                raise
        async with self._lock:
            record.host = host
            record.updated_at = utcnow()
            self._persist()
        return self.get_public(uid)

    async def refresh_all(self) -> None:
        await asyncio.gather(
            *(self._refresh_one(uid) for uid in list(self._clients)),
            return_exceptions=True,
        )

    async def _resolve_host(self, uid: str, username: str, password: str) -> str | None:
        found = await find_host_for_uid(uid, include_subnet_scan=True)
        if found:
            return found.host
        devices = await discover_devices(include_subnet_scan=True)
        for device in devices:
            probe = CameraRecord(
                uid=uid,
                name=uid,
                username=username,
                password=password,
                host=device.host,
            )
            client = CameraClient(probe)
            try:
                await client.connect(device.host)
                reported = str(client.status_payload().get("reported_uid") or "").upper()
                channel_uids = [
                    str(item.get("uid") or "").upper()
                    for item in client.status_payload().get("channels") or []
                ]
                if reported.startswith(uid) or uid.startswith(reported) or any(
                    item.startswith(uid) or uid.startswith(item) for item in channel_uids if item
                ):
                    return device.host
            except CameraClientError:
                continue
            finally:
                await client.close()
        return None

    async def scan(self) -> list[dict[str, Any]]:
        devices = await discover_devices(include_subnet_scan=True)
        payload = []
        known = set(self._records)
        for device in devices:
            item = device.as_dict()
            item["already_added"] = bool(device.uid and device.uid in known)
            payload.append(item)
        self._last_discovery = payload
        return payload

    def last_scan(self) -> list[dict[str, Any]]:
        return list(self._last_discovery)

    async def integration_payload(self) -> dict[str, Any]:
        cameras = []
        for uid, record in self._records.items():
            client = self._clients[uid]
            status = client.status_payload()
            streams = []
            if record.features.stream and client.host is not None:
                for channel_info in status.get("channels") or [{"channel": 0}]:
                    channel = int(channel_info.get("channel", 0))
                    for stream_name in ("sub", "main"):
                        url = await client.get_stream_url(channel, stream_name)
                        if url:
                            streams.append(
                                {
                                    "channel": channel,
                                    "stream": stream_name,
                                    "url": url,
                                }
                            )
            cameras.append(
                {
                    **record.public_dict(),
                    **status,
                    "username": record.username,
                    "streams": streams,
                }
            )
        return {"cameras": cameras}

    async def _refresh_one(self, uid: str) -> None:
        client = self._clients.get(uid)
        record = self._records.get(uid)
        if client is None or record is None:
            return
        try:
            if client.host is None:
                host = record.host
                if not host:
                    found = await find_host_for_uid(record.uid, include_subnet_scan=False)
                    if found:
                        host = found.host
                if not host:
                    client.last_error = "Keine IP-Adresse bekannt."
                    client.last_error_code = "host_unknown"
                    return
                await client.connect(host)
                if record.host != host:
                    async with self._lock:
                        record.host = host
                        record.updated_at = utcnow()
                        self._persist()
            else:
                await client.refresh()
        except CameraClientError as err:
            client.last_error = str(err)
            client.last_error_code = err.code
            await client.close()
            _LOGGER.warning("Kamera %s ist derzeit nicht erreichbar: %s", uid, err)

    async def _poll_loop(self) -> None:
        while self._running:
            try:
                await self.refresh_all()
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Statusaktualisierung fehlgeschlagen.")
            await asyncio.sleep(self._poll_interval)

    async def _discovery_loop(self) -> None:
        while self._running:
            await asyncio.sleep(self._discovery_interval)
            try:
                await self._rediscover_offline()
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Automatische Wiedererkennung fehlgeschlagen.")

    async def _rediscover_offline(self) -> None:
        offline = [
            uid
            for uid, client in self._clients.items()
            if client.host is None or client.last_error
        ]
        if not offline:
            return
        devices = await discover_devices(include_subnet_scan=True)
        by_uid = {device.uid: device for device in devices if device.uid}
        for uid in offline:
            device = by_uid.get(uid)
            if device is None:
                continue
            record = self._records[uid]
            client = self._clients[uid]
            try:
                await client.connect(device.host)
                async with self._lock:
                    record.host = device.host
                    record.updated_at = utcnow()
                    self._persist()
                _LOGGER.info("Kamera %s nach Adresswechsel unter %s wiederverbunden.", uid, device.host)
            except CameraClientError as err:
                _LOGGER.debug("Wiederverbindung von %s fehlgeschlagen: %s", uid, err)

    def _persist(self) -> None:
        self._store.save(list(self._records.values()))
