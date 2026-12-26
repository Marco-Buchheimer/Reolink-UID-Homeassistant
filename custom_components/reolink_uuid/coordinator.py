"""Data coordinator for cameras published by the add-on."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ReolinkUuidApi, ReolinkUuidApiError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class ReolinkUuidCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Fetch camera state from the add-on."""

    def __init__(self, hass: HomeAssistant, api: ReolinkUuidApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.api = api

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            cameras = await self.api.async_get_cameras()
        except ReolinkUuidApiError as err:
            raise UpdateFailed(str(err)) from err
        return {camera["uid"]: camera for camera in cameras if camera.get("uid")}
