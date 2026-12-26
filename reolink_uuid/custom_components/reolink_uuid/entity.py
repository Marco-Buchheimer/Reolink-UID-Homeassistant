"""Base entity for Reolink UUID devices."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ReolinkUuidCoordinator


class ReolinkUuidEntity(CoordinatorEntity[ReolinkUuidCoordinator]):
    """Common device info and availability."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ReolinkUuidCoordinator,
        uid: str,
        channel: int,
        key: str,
    ) -> None:
        super().__init__(coordinator)
        self._uid = uid
        self._channel = channel
        self._key = key
        self._attr_unique_id = f"{uid}_{channel}_{key}"

    @property
    def camera(self) -> dict[str, Any]:
        return self.coordinator.data.get(self._uid, {})

    @property
    def channel_data(self) -> dict[str, Any]:
        for item in self.camera.get("channels") or []:
            if int(item.get("channel", 0)) == self._channel:
                return item
        return {}

    @property
    def available(self) -> bool:
        return super().available and bool(self.camera.get("online"))

    @property
    def device_info(self) -> DeviceInfo:
        camera = self.camera
        channel = self.channel_data
        name = channel.get("name") or camera.get("name") or self._uid
        if self._channel:
            name = f"{name} {self._channel + 1}"
        return DeviceInfo(
            identifiers={(DOMAIN, f"{self._uid}_{self._channel}")},
            name=name,
            manufacturer="Reolink",
            model=channel.get("model") or camera.get("model"),
            sw_version=camera.get("firmware"),
            hw_version=camera.get("hardware"),
            serial_number=camera.get("serial") or self._uid,
            configuration_url=None,
        )

    def feature_enabled(self, feature: str) -> bool:
        features = self.camera.get("features") or {}
        capabilities = self.camera.get("capabilities") or {}
        return bool(features.get(feature, True) and capabilities.get(feature, True))
