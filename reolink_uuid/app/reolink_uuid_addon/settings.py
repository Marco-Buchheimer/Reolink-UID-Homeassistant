"""Runtime settings loaded from environment and add-on options."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .const import (
    DEFAULT_DISCOVERY_INTERVAL,
    DEFAULT_INGRESS_PORT,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_USERNAME,
)


def _read_options() -> dict:
    options_path = Path("/data/options.json")
    if not options_path.is_file():
        return {}
    try:
        return json.loads(options_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _as_int(value: object, default: int) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    """Process configuration."""

    data_dir: Path
    share_dir: Path
    ingress_port: int
    log_level: str
    poll_interval: int
    discovery_interval: int
    default_username: str
    supervisor_token: str | None
    allow_local_dev: bool

    @property
    def cameras_file(self) -> Path:
        return self.data_dir / "cameras.enc"

    @property
    def key_file(self) -> Path:
        return self.data_dir / "secret.key"

    @property
    def token_file(self) -> Path:
        return self.data_dir / "api_token"

    @property
    def connection_file(self) -> Path:
        return self.share_dir / "connection.json"


def load_settings() -> Settings:
    """Load settings from Home Assistant add-on environment variables."""
    options = _read_options()
    data_dir = Path(os.environ.get("REOLINK_UUID_DATA", "/data"))
    share_dir = Path(os.environ.get("REOLINK_UUID_SHARE", "/share/reolink_uuid"))
    data_dir.mkdir(parents=True, exist_ok=True)
    try:
        share_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        share_dir = data_dir / "share"
        share_dir.mkdir(parents=True, exist_ok=True)

    ingress_port = _as_int(
        os.environ.get("REOLINK_UUID_INGRESS_PORT")
        or os.environ.get("INGRESS_PORT")
        or DEFAULT_INGRESS_PORT,
        DEFAULT_INGRESS_PORT,
    )
    log_level = str(
        os.environ.get("REOLINK_UUID_LOG_LEVEL")
        or options.get("log_level")
        or "info"
    )
    poll_interval = _as_int(
        os.environ.get("REOLINK_UUID_POLL_INTERVAL") or options.get("poll_interval"),
        DEFAULT_POLL_INTERVAL,
    )
    discovery_interval = _as_int(
        os.environ.get("REOLINK_UUID_DISCOVERY_INTERVAL")
        or options.get("discovery_interval"),
        DEFAULT_DISCOVERY_INTERVAL,
    )
    default_username = str(
        os.environ.get("REOLINK_UUID_DEFAULT_USERNAME")
        or options.get("default_username")
        or DEFAULT_USERNAME
    )
    supervisor_token = os.environ.get("SUPERVISOR_TOKEN")
    allow_local_dev = os.environ.get("REOLINK_UUID_DEV", "").lower() in {
        "1",
        "true",
        "yes",
    } or not supervisor_token

    return Settings(
        data_dir=data_dir,
        share_dir=share_dir,
        ingress_port=ingress_port,
        log_level=log_level,
        poll_interval=max(5, poll_interval),
        discovery_interval=max(60, discovery_interval),
        default_username=default_username or DEFAULT_USERNAME,
        supervisor_token=supervisor_token,
        allow_local_dev=allow_local_dev,
    )
