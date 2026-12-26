"""Diagnostic sensors for Reolink UUID cameras."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT, EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import ReolinkUuidCoordinator
from .entity import ReolinkUuidEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: ReolinkUuidCoordinator = hass.data[DOMAIN][entry.entry_id]
    known: set[str] = set()

    @callback
    def _sync_entities() -> None:
        new_entities: list[SensorEntity] = []
        for uid, camera in (coordinator.data or {}).items():
            channels = camera.get("channels") or [{"channel": 0}]
            for channel_info in channels:
                channel = int(channel_info.get("channel", 0))
                unique_status = f"{uid}_{channel}_online"
                if unique_status not in known:
                    known.add(unique_status)
                    new_entities.append(ReolinkUuidOnlineSensor(coordinator, uid, channel))
                if (camera.get("capabilities") or {}).get("wifi") and (camera.get("features") or {}).get("wifi", True):
                    unique_wifi = f"{uid}_{channel}_wifi"
                    if unique_wifi not in known:
                        known.add(unique_wifi)
                        new_entities.append(ReolinkUuidWifiSensor(coordinator, uid, channel))
        if new_entities:
            async_add_entities(new_entities)

    _sync_entities()
    entry.async_on_unload(coordinator.async_add_listener(_sync_entities))


class ReolinkUuidOnlineSensor(ReolinkUuidEntity, SensorEntity):
    """Online/offline state as a diagnostic sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "online"

    def __init__(self, coordinator: ReolinkUuidCoordinator, uid: str, channel: int) -> None:
        super().__init__(coordinator, uid, channel, "online")

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success and self._uid in (self.coordinator.data or {})

    @property
    def native_value(self) -> str:
        return "online" if self.camera.get("online") else "offline"

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        return {
            "uid": self._uid,
            "host": self.camera.get("host"),
            "model": self.camera.get("model"),
            "last_error": self.camera.get("last_error"),
        }


class ReolinkUuidWifiSensor(ReolinkUuidEntity, SensorEntity):
    """Wi-Fi signal strength."""

    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "wifi_signal"

    def __init__(self, coordinator: ReolinkUuidCoordinator, uid: str, channel: int) -> None:
        super().__init__(coordinator, uid, channel, "wifi")

    @property
    def native_value(self) -> int | None:
        value = self.channel_data.get("wifi_signal", self.camera.get("wifi_signal"))
        return int(value) if value is not None else None
