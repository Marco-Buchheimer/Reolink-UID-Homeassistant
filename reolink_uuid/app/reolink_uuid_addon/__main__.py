"""Add-on entry point."""

from __future__ import annotations

import asyncio
import logging

import uvicorn

from .api import create_app
from .camera_manager import CameraManager
from .ha_bridge import publish_discovery, write_connection_file
from .install_integration import install_custom_integration
from .logging_setup import setup_logging
from .security import load_or_create_fernet, load_or_create_token
from .settings import load_settings
from .storage import CameraStore

_LOGGER = logging.getLogger(__name__)


async def _run() -> None:
    settings = load_settings()
    setup_logging(settings.log_level)
    install_custom_integration()
    fernet = load_or_create_fernet(settings.key_file)
    token = load_or_create_token(settings.token_file)
    store = CameraStore(settings.cameras_file, fernet)
    manager = CameraManager(
        store,
        settings.poll_interval,
        settings.discovery_interval,
        data_dir=settings.data_dir,
    )
    await manager.start()
    write_connection_file(settings, token)
    await publish_discovery(settings, token)

    app = create_app(settings, manager, token)
    config = uvicorn.Config(
        app,
        host="0.0.0.0",
        port=settings.ingress_port,
        log_level=settings.log_level,
        # Ingress auth uses the TCP peer. Trusting X-Forwarded-For would replace
        # the Supervisor address 172.30.32.2 with the browser IP and return 403.
        proxy_headers=False,
    )
    server = uvicorn.Server(config)
    _LOGGER.info("Reolink UID lauscht auf Port %s", settings.ingress_port)
    try:
        await server.serve()
    finally:
        await manager.stop()


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()
