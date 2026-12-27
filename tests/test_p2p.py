"""Tests for remote UID lookup helpers."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "reolink_uuid" / "app"
sys.path.insert(0, str(ROOT))

from reolink_uuid_addon.p2p import parse_lookup_xml  # noqa: E402


def test_parse_registered_uid_reply() -> None:
    xml = """
    <P2P>
      <M2C_Q_R>
        <reg><ip>104.105.13.96</ip><port>58200</port></reg>
        <relay><ip>104.105.13.96</ip><port>58100</port></relay>
        <rsp>0</rsp>
      </M2C_Q_R>
    </P2P>
    """
    parsed = parse_lookup_xml(xml)
    assert parsed is not None
    assert parsed.registered is True
    assert parsed.register == ("104.105.13.96", 58200)
    assert parsed.relay == ("104.105.13.96", 58100)


def test_parse_unknown_uid_reply() -> None:
    xml = """
    <P2P>
      <M2C_Q_R>
        <devinfo><type/><mac/><bat>0</bat><qr>0</qr></devinfo>
        <rsp>-3</rsp>
      </M2C_Q_R>
    </P2P>
    """
    parsed = parse_lookup_xml(xml)
    assert parsed is not None
    assert parsed.registered is False
