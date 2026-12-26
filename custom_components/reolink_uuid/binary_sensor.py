"""Binary sensors for motion and AI detections."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ReolinkUuidCoordinator
from .entity import ReolinkUuidEntity

SENSORS = (
    ("motion", "motion", BinarySensorDeviceClass.MOTION),
    ("person", "person", BinarySensorDeviceClass.OCCUPANCY),
    ("vehicle", "vehicle", BinarySensorDeviceClass.MOTION),
    ("animal", "animal", BinarySensorDeviceClass.MOTION),
    ("doorbell", "doorbell", BinarySensorDeviceClass.OCCUPANCY),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ReolinkUuidCoordinator = hass.data[DOMAIN][entry.entry_id]
    known: set[str] = set()

    @callback
    def _sync_entities() -> None:
        new_entities: list[ReolinkUuidBinarySensor] = []
        for uid, camera in (coordinator.data or {}).items():
            channels = camera.get("channels") or [{"channel": 0}]
            capabilities = camera.get("capabilities") or {}
            features = camera.get("features") or {}
            for channel_info in channels:
                channel = int(channel_info.get("channel", 0))
                for key, feature, device_class in SENSORS:
                    if not capabilities.get(feature, key == "motion"):
                        continue
                    if features.get(feature, True) is False:
                        continue
                    unique = f"{uid}_{channel}_{key}"
                    if unique in known:
                        continue
                    known.add(unique)
                    new_entities.append(
                        ReolinkUuidBinarySensor(
                            coordinator, uid, channel, key, device_class
                        )
                    )
        if new_entities:
            async_add_entities(new_entities)

    _sync_entities()
    entry.async_on_unload(coordinator.async_add_listener(_sync_entities))


class ReolinkUuidBinarySensor(ReolinkUuidEntity, BinarySensorEntity):
    """Detection sensor backed by the add-on poll."""

    def __init__(
        self,
        coordinator: ReolinkUuidCoordinator,
        uid: str,
        channel: int,
        key: str,
        device_class: BinarySensorDeviceClass,
    ) -> None:
        super().__init__(coordinator, uid, channel, key)
        self._attr_translation_key = key
        self._attr_device_class = device_class

    @property
    def is_on(self) -> bool:
        channel = self.channel_data
        if self._key in channel:
            return bool(channel.get(self._key))
        return bool(self.camera.get(self._key))
