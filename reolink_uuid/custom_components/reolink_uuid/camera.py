"""Camera entities for Reolink UUID."""

from __future__ import annotations

from homeassistant.components.camera import Camera, CameraEntityFeature
from homeassistant.config_entries import ConfigEntry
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
    """Set up camera entities and keep them in sync with the add-on."""
    coordinator: ReolinkUuidCoordinator = hass.data[DOMAIN][entry.entry_id]
    known: set[str] = set()

    @callback
    def _sync_entities() -> None:
        new_entities: list[ReolinkUuidCamera] = []
        for uid, camera in (coordinator.data or {}).items():
            if not (camera.get("features") or {}).get("stream", True):
                continue
            channels = camera.get("channels") or [{"channel": 0}]
            for channel_info in channels:
                channel = int(channel_info.get("channel", 0))
                for stream in ("sub", "main"):
                    unique = f"{uid}_{channel}_camera_{stream}"
                    if unique in known:
                        continue
                    known.add(unique)
                    new_entities.append(
                        ReolinkUuidCamera(coordinator, uid, channel, stream)
                    )
        if new_entities:
            async_add_entities(new_entities)

    _sync_entities()
    entry.async_on_unload(coordinator.async_add_listener(_sync_entities))


class ReolinkUuidCamera(ReolinkUuidEntity, Camera):
    """Live camera stream provided through the add-on."""

    _attr_supported_features = CameraEntityFeature.STREAM

    def __init__(
        self,
        coordinator: ReolinkUuidCoordinator,
        uid: str,
        channel: int,
        stream: str,
    ) -> None:
        ReolinkUuidEntity.__init__(self, coordinator, uid, channel, f"camera_{stream}")
        Camera.__init__(self)
        self._stream = stream
        self._attr_translation_key = stream
        self._attr_entity_registry_enabled_default = stream == "sub"

    def _stream_url(self) -> str | None:
        for item in self.camera.get("streams") or []:
            if int(item.get("channel", 0)) == self._channel and item.get("stream") == self._stream:
                return item.get("url")
        return None

    async def stream_source(self) -> str | None:
        if not self.feature_enabled("stream"):
            return None
        return self._stream_url()

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        if not self.feature_enabled("snapshot"):
            return None
        try:
            return await self.coordinator.api.async_get_snapshot(self._uid, self._channel)
        except Exception:  # noqa: BLE001
            return None

    @property
    def extra_state_attributes(self) -> dict[str, str | int | None]:
        camera = self.camera
        return {
            "uid": self._uid,
            "host": camera.get("host"),
            "model": camera.get("model"),
            "firmware": camera.get("firmware"),
            "channel": self._channel,
            "stream": self._stream,
        }
