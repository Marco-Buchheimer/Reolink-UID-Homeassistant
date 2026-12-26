"""Tests for Baichuan UDP packet helpers."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "reolink_uuid" / "app"
sys.path.insert(0, str(ROOT))

from reolink_uuid_addon.discovery import (  # noqa: E402
    build_udp_message,
    extract_uid_from_xml,
    parse_udp_message,
)


def test_udp_roundtrip() -> None:
    body = "<P2P><C2D_S><to><port>12345</port></to></C2D_S></P2P>"
    packet, _trans_id = build_udp_message(body)
    decoded = parse_udp_message(packet)
    assert decoded == body


def test_extract_uid_from_xml() -> None:
    xml = "<P2P><D2C_S><uid>95270002FF7BA73Y</uid></D2C_S></P2P>"
    assert extract_uid_from_xml(xml) == "95270002FF7BA73Y"
