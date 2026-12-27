"""Remote Reolink UID lookup through the public P2P discovery servers.

The first lookup only asks whether a UID is registered and which relay
servers currently serve it. The camera password is not required for this
step. The actual login happens later over the P2P session.
"""

from __future__ import annotations

import asyncio
import logging
import socket
from dataclasses import dataclass, field
from xml.etree import ElementTree as XML

from .discovery import _DiscoveryProtocol, build_udp_message, parse_udp_message
from .uid import validate_uid

_LOGGER = logging.getLogger(__name__)

P2P_PORT = 9999
P2P_HOSTNAMES = (
    "p2p.reolink.com",
    "p2p1.reolink.com",
    "p2p2.reolink.com",
    "p2p3.reolink.com",
    "p2p4.reolink.com",
    "p2p5.reolink.com",
    "p2p6.reolink.com",
    "p2p7.reolink.com",
    "p2p8.reolink.com",
    "p2p9.reolink.com",
    "p2p10.reolink.com",
    "p2p11.reolink.com",
    "p2p12.reolink.com",
    "p2p13.reolink.com",
    "p2p14.reolink.com",
    "p2p15.reolink.com",
    "p2p16.reolink.com",
)

C2M_Q_XML = """<P2P>
<C2M_Q>
<uid>{uid}</uid>
<p>MAC</p>
</C2M_Q>
</P2P>
"""


@dataclass
class RemoteUidLookup:
    uid: str
    registered: bool = False
    register: tuple[str, int] | None = None
    relay: tuple[str, int] | None = None
    servers: list[str] = field(default_factory=list)
    raw_xml: str | None = None

    def as_dict(self) -> dict:
        return {
            "uid": self.uid,
            "registered": self.registered,
            "register": f"{self.register[0]}:{self.register[1]}" if self.register else None,
            "relay": f"{self.relay[0]}:{self.relay[1]}" if self.relay else None,
            "servers": self.servers,
        }


def parse_lookup_xml(xml_text: str) -> RemoteUidLookup | None:
    """Parse an M2C_Q_R reply from a Reolink P2P server."""
    try:
        root = XML.fromstring(xml_text)
    except XML.ParseError:
        return None
    reply = root.find(".//M2C_Q_R")
    if reply is None:
        return None
    rsp = (reply.findtext("rsp") or "0").strip()
    register = _ip_port(reply.find("reg"))
    relay = _ip_port(reply.find("relay"))
    registered = rsp in {"0", ""} and register is not None and relay is not None
    lookup = RemoteUidLookup(uid="", registered=registered, register=register, relay=relay, raw_xml=xml_text)
    return lookup


def _ip_port(node: XML.Element | None) -> tuple[str, int] | None:
    if node is None:
        return None
    ip = (node.findtext("ip") or "").strip()
    port_text = (node.findtext("port") or "").strip()
    if not ip or not port_text:
        return None
    try:
        return ip, int(port_text)
    except ValueError:
        return None


async def resolve_p2p_servers() -> list[tuple[str, int]]:
    """Resolve Reolink P2P hostnames to IPv4 addresses."""
    loop = asyncio.get_running_loop()
    destinations: list[tuple[str, int]] = []
    seen: set[str] = set()

    def _resolve(hostname: str) -> list[str]:
        try:
            infos = socket.getaddrinfo(hostname, P2P_PORT, socket.AF_INET, socket.SOCK_DGRAM)
        except OSError:
            return []
        return [item[4][0] for item in infos]

    for hostname in P2P_HOSTNAMES:
        addresses = await loop.run_in_executor(None, _resolve, hostname)
        for address in addresses:
            if address not in seen:
                seen.add(address)
                destinations.append((address, P2P_PORT))
    return destinations


async def lookup_remote_uid(uid: str, timeout: float = 6.0) -> RemoteUidLookup:
    """Ask Reolink P2P servers whether a UID is registered for remote access."""
    target = validate_uid(uid)
    result = RemoteUidLookup(uid=target)
    destinations = await resolve_p2p_servers()
    if not destinations:
        _LOGGER.warning("Reolink-P2P-Server konnten nicht aufgelöst werden.")
        return result

    loop = asyncio.get_running_loop()
    transport, protocol = await loop.create_datagram_endpoint(
        _DiscoveryProtocol,
        local_addr=("0.0.0.0", 0),
        family=socket.AF_INET,
    )
    message, _ = build_udp_message(C2M_Q_XML.format(uid=target))
    try:
        for _ in range(3):
            for address in destinations:
                try:
                    transport.sendto(message, address)
                except OSError as err:
                    _LOGGER.debug("P2P-Anfrage an %s fehlgeschlagen: %s", address, err)
            await asyncio.sleep(0.15)

        deadline = loop.time() + timeout
        while loop.time() < deadline:
            remaining = deadline - loop.time()
            try:
                data, addr = await asyncio.wait_for(protocol.queue.get(), timeout=remaining)
            except TimeoutError:
                break
            xml_text = parse_udp_message(data)
            if not xml_text:
                continue
            parsed = parse_lookup_xml(xml_text)
            if parsed is None:
                continue
            result.servers.append(addr[0])
            result.raw_xml = xml_text
            if parsed.registered:
                result.registered = True
                result.register = parsed.register
                result.relay = parsed.relay
                break
    finally:
        transport.close()
    return result
