"""Copy the custom integration into the Home Assistant config directory."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

_LOGGER = logging.getLogger(__name__)

SOURCE_CANDIDATES = (
    Path("/opt/reolink_uuid/custom_components/reolink_uuid"),
    Path(__file__).resolve().parents[2] / "custom_components" / "reolink_uuid",
    Path(__file__).resolve().parents[3] / "custom_components" / "reolink_uuid",
)
TARGET = Path("/homeassistant/custom_components/reolink_uuid")


def install_custom_integration() -> bool:
    """Install or update the bundled custom integration if HA config is mapped."""
    source = next((path for path in SOURCE_CANDIDATES if path.is_dir()), None)
    if source is None:
        _LOGGER.debug("Keine gebündelte Custom Integration gefunden.")
        return False
    if not Path("/homeassistant").is_dir():
        _LOGGER.info("Home-Assistant-Konfiguration ist nicht eingebunden, Integration wird nicht kopiert.")
        return False
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    if TARGET.exists():
        shutil.rmtree(TARGET)
    shutil.copytree(source, TARGET)
    _LOGGER.info("Custom Integration nach %s kopiert. Home Assistant danach neu starten.", TARGET)
    return True
