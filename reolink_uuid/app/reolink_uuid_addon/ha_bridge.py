"""Publish connection details for the Home Assistant custom integration."""

from __future__ import annotations

import json
import logging
import os
import socket
from pathlib import Path

import aiohttp

from .settings import Settings

_LOGGER = logging.getLogger(__name__)


def detect_host_ip() -> str:
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))
        address = probe.getsockname()[0]
        probe.close()
        if address and not address.startswith("127."):
            return address
    except OSError:
        pass
    hostname = socket.gethostname()
    try:
        return socket.gethostbyname(hostname)
    except OSError:
        return "127.0.0.1"


def write_connection_file(settings: Settings, token: str) -> dict:
    payload = {
        "host": detect_host_ip(),
        "port": settings.ingress_port,
        "token": token,
        "ssl": False,
        "addon": "reolink_uuid",
    }
    settings.share_dir.mkdir(parents=True, exist_ok=True)
    path = settings.connection_file
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    os.chmod(path, 0o600)
    return payload


async def publish_discovery(settings: Settings, token: str) -> str | None:
    """Tell Home Assistant that this add-on is ready."""
    if not settings.supervisor_token:
        _LOGGER.info("Supervisor-Token fehlt, Discovery wird übersprungen.")
        return None
    payload = {
        "service": "reolink_uuid",
        "config": {
            "host": detect_host_ip(),
            "port": settings.ingress_port,
            "token": token,
            "ssl": False,
        },
    }
    headers = {
        "Authorization": f"Bearer {settings.supervisor_token}",
        "Content-Type": "application/json",
    }
    try:
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                "http://supervisor/discovery", json=payload, headers=headers
            ) as response:
                body = await response.json(content_type=None)
                if response.status >= 400:
                    _LOGGER.warning("Discovery an Home Assistant fehlgeschlagen: %s", body)
                    return None
                uuid = (body.get("data") or {}).get("uuid")
                _LOGGER.info("Discovery an Home Assistant gesendet.")
                return uuid
    except aiohttp.ClientError as err:
        _LOGGER.warning("Discovery an Home Assistant nicht möglich: %s", err)
        return None


def read_connection_file(path: Path) -> dict | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
