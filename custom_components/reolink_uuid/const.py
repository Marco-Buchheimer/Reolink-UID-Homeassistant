"""Constants for the Reolink UUID integration."""

from __future__ import annotations

DOMAIN = "reolink_uuid"
PLATFORMS = ["camera", "binary_sensor", "sensor"]

CONF_HOST = "host"
CONF_PORT = "port"
CONF_TOKEN = "token"
CONF_SSL = "ssl"

DEFAULT_PORT = 8099
DEFAULT_SCAN_INTERVAL = 10

ATTR_UID = "uid"
ATTR_MODEL = "model"
ATTR_HOST = "host"
