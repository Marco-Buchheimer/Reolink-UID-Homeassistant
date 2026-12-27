"""Shared constants for the add-on."""

from __future__ import annotations

DOMAIN = "reolink_uuid"
ADDON_NAME = "Reolink UID"
DEFAULT_USERNAME = "admin"
DEFAULT_POLL_INTERVAL = 10
DEFAULT_DISCOVERY_INTERVAL = 300
DEFAULT_INGRESS_PORT = 8099
INGRESS_PROXY_IP = "172.30.32.2"
LOCAL_DEV_HOSTS = {"127.0.0.1", "::1", "localhost"}

# Reolink UIDs are 16 alphanumeric characters. Older devices use XCPTP prefixes.
UID_MIN_LENGTH = 12
UID_MAX_LENGTH = 20
UID_PATTERN = r"^[0-9A-Z]{12,20}$"
TYPICAL_UID_PREFIXES = ("9527", "XCPTP")

BAICHUAN_PORT = 9000
P2P_STREAM_HOST = "127.0.0.1"
P2P_STREAM_PORT = 18554
UDP_DISCOVERY_PORTS = (2015, 2018)
UDP_MAGIC_CON = bytes.fromhex("3acf872a")
UDP_KEY = (
    0x1F2D3C4B,
    0x5A6C7F8D,
    0x38172E4B,
    0x8271635A,
    0x863F1A2B,
    0xA5C6F7D8,
    0x8371E1B4,
    0x17F2D3A5,
)

FEATURE_KEYS = (
    "stream",
    "snapshot",
    "motion",
    "person",
    "vehicle",
    "animal",
    "doorbell",
    "wifi",
)

REDACT_KEYS = {
    "password",
    "passwd",
    "token",
    "api_token",
    "secret",
    "authorization",
    "rtsp_url",
    "stream_url",
}
