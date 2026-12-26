"""LAN discovery of Reolink devices by UID.

Discovery uses the local Baichuan UDP protocol on ports 2015 and 2018.
It works only inside the same Layer-2 broadcast domain. Reolink cloud P2P
is a proprietary remote protocol and is not used here. If a camera is not
found, the user can still enter the IP address manually.
"""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import random
import socket
import struct
from dataclasses import dataclass, field
from itertools import cycle
from xml.etree import ElementTree as XML

from .const import BAICHUAN_PORT, UDP_DISCOVERY_PORTS, UDP_KEY, UDP_MAGIC_CON
from .uid import UidValidationError, validate_uid

_LOGGER = logging.getLogger(__name__)

UDP_GET_UID_XML = """<P2P>
<C2D_S>
<to>
<port>{port}</port>
</to>
</C2D_S>
</P2P>
"""


@dataclass
class DiscoveredDevice:
    host: str
    uid: str | None = None
    source: str = "udp"
    open_ports: list[int] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "host": self.host,
            "uid": self.uid,
            "source": self.source,
            "open_ports": self.open_ports,
        }


def encrypt_udp_baichuan(payload: str, offset: int) -> bytes:
    key_bytes: list[int] = []
    for key_byte in UDP_KEY:
        shift = (key_byte + offset) & 0xFFFFFFFF
        key_bytes.extend(shift.to_bytes(4, "little"))
    return bytes(byte ^ key for byte, key in zip(payload.encode("utf-8"), cycle(key_bytes)))


def decrypt_udp_baichuan(payload: bytes, offset: int) -> bytes:
    key_bytes: list[int] = []
    for key_byte in UDP_KEY:
        shift = (key_byte + offset) & 0xFFFFFFFF
        key_bytes.extend(shift.to_bytes(4, "little"))
    return bytes(byte ^ key for byte, key in zip(payload, cycle(key_bytes)))


def calc_crc(data: bytes) -> bytes:
    crc = 0x00
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xEDB88320
            else:
                crc >>= 1
    return crc.to_bytes(4, byteorder="little")


def build_udp_message(body: str) -> tuple[bytes, int]:
    trans_id = random.randint(1000, 1_000_000)
    payload = encrypt_udp_baichuan(body, trans_id)
    header = (
        UDP_MAGIC_CON
        + len(payload).to_bytes(4, "little")
        + bytes.fromhex("01000000")
        + trans_id.to_bytes(4, "little")
        + calc_crc(payload)
    )
    return header + payload, trans_id


def parse_udp_message(packet: bytes) -> str | None:
    if len(packet) < 20 or packet[:4] != UDP_MAGIC_CON:
        return None
    payload_len = int.from_bytes(packet[4:8], "little")
    trans_id = int.from_bytes(packet[12:16], "little")
    payload = packet[20 : 20 + payload_len]
    if len(payload) != payload_len:
        return None
    try:
        return decrypt_udp_baichuan(payload, trans_id).decode("utf-8")
    except UnicodeDecodeError:
        return None


def extract_uid_from_xml(xml_text: str) -> str | None:
    try:
        root = XML.fromstring(xml_text)
    except XML.ParseError:
        return None
    node = root.find(".//uid")
    if node is None or not node.text:
        return None
    try:
        return validate_uid(node.text)
    except UidValidationError:
        return node.text.strip().upper()


def local_ipv4_networks() -> list[ipaddress.IPv4Network]:
    networks: list[ipaddress.IPv4Network] = []
    try:
        hostname = socket.gethostname()
        infos = socket.getaddrinfo(hostname, None, socket.AF_INET)
    except OSError:
        infos = []
    addresses = {item[4][0] for item in infos}
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))
        addresses.add(probe.getsockname()[0])
        probe.close()
    except OSError:
        pass

    for address in addresses:
        if address.startswith("127."):
            continue
        try:
            networks.append(ipaddress.IPv4Network(f"{address}/24", strict=False))
        except ValueError:
            continue
    unique: dict[str, ipaddress.IPv4Network] = {str(net): net for net in networks}
    return list(unique.values())


def broadcast_addresses() -> list[str]:
    addresses = {"255.255.255.255"}
    for network in local_ipv4_networks():
        addresses.add(str(network.broadcast_address))
    return sorted(addresses)


class _DiscoveryProtocol(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.queue: asyncio.Queue[tuple[bytes, tuple[str, int]]] = asyncio.Queue()

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self.queue.put_nowait((data, addr))


async def udp_discover(timeout: float = 3.0) -> list[DiscoveredDevice]:
    """Broadcast a UID query and collect answering cameras."""
    loop = asyncio.get_running_loop()
    transport, protocol = await loop.create_datagram_endpoint(
        _DiscoveryProtocol,
        local_addr=("0.0.0.0", 0),
        family=socket.AF_INET,
    )
    sock = transport.get_extra_info("socket")
    if sock is not None:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        except OSError:
            pass
    local_port = transport.get_extra_info("sockname")[1]
    message, _ = build_udp_message(UDP_GET_UID_XML.format(port=local_port))
    devices: dict[str, DiscoveredDevice] = {}
    try:
        for _ in range(3):
            for address in broadcast_addresses():
                for port in UDP_DISCOVERY_PORTS:
                    try:
                        transport.sendto(message, (address, port))
                    except OSError as err:
                        _LOGGER.debug("UDP-Broadcast an %s:%s fehlgeschlagen: %s", address, port, err)
            await asyncio.sleep(0.2)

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
            uid = extract_uid_from_xml(xml_text)
            host = addr[0]
            current = devices.get(host) or DiscoveredDevice(host=host, source="udp")
            if uid:
                current.uid = uid
            devices[host] = current
    finally:
        transport.close()
    return list(devices.values())


async def udp_query_host(host: str, timeout: float = 1.5) -> str | None:
    """Ask a known host for its UID over Baichuan UDP."""
    loop = asyncio.get_running_loop()
    transport, protocol = await loop.create_datagram_endpoint(
        _DiscoveryProtocol,
        local_addr=("0.0.0.0", 0),
        family=socket.AF_INET,
    )
    local_port = transport.get_extra_info("sockname")[1]
    message, _ = build_udp_message(UDP_GET_UID_XML.format(port=local_port))
    try:
        for port in UDP_DISCOVERY_PORTS:
            transport.sendto(message, (host, port))
        deadline = loop.time() + timeout
        while loop.time() < deadline:
            remaining = deadline - loop.time()
            try:
                data, addr = await asyncio.wait_for(protocol.queue.get(), timeout=remaining)
            except TimeoutError:
                break
            if addr[0] != host:
                continue
            xml_text = parse_udp_message(data)
            if xml_text:
                return extract_uid_from_xml(xml_text)
    except OSError as err:
        _LOGGER.debug("UID-Abfrage von %s fehlgeschlagen: %s", host, err)
    finally:
        transport.close()
    return None


async def tcp_port_open(host: str, port: int, timeout: float = 0.35) -> bool:
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=timeout
        )
    except (OSError, TimeoutError, asyncio.TimeoutError):
        return False
    writer.close()
    try:
        await writer.wait_closed()
    except OSError:
        pass
    del reader
    return True


async def scan_subnet(timeout_per_host: float = 0.35) -> list[DiscoveredDevice]:
    """Scan local /24 networks for Baichuan port 9000."""
    hosts: list[str] = []
    own_addresses: set[str] = set()
    for network in local_ipv4_networks():
        for ip in network.hosts():
            hosts.append(str(ip))
        own_addresses.add(str(network.network_address))

    semaphore = asyncio.Semaphore(64)
    found: list[DiscoveredDevice] = []

    async def probe(host: str) -> None:
        async with semaphore:
            if await tcp_port_open(host, BAICHUAN_PORT, timeout_per_host):
                uid = await udp_query_host(host)
                found.append(
                    DiscoveredDevice(
                        host=host,
                        uid=uid,
                        source="tcp",
                        open_ports=[BAICHUAN_PORT],
                    )
                )

    await asyncio.gather(*(probe(host) for host in hosts))
    return found


async def discover_devices(include_subnet_scan: bool = True) -> list[DiscoveredDevice]:
    """Discover Reolink devices using UDP broadcast and optional subnet scan."""
    devices: dict[str, DiscoveredDevice] = {}
    try:
        for device in await udp_discover():
            devices[device.host] = device
    except OSError as err:
        _LOGGER.warning("UDP-Suche fehlgeschlagen: %s", err)

    if include_subnet_scan:
        try:
            for device in await scan_subnet():
                existing = devices.get(device.host)
                if existing:
                    existing.uid = existing.uid or device.uid
                    existing.open_ports = sorted(set(existing.open_ports + device.open_ports))
                    existing.source = f"{existing.source}+{device.source}"
                else:
                    devices[device.host] = device
        except OSError as err:
            _LOGGER.warning("Subnetz-Scan fehlgeschlagen: %s", err)

    return sorted(devices.values(), key=lambda item: item.host)


async def find_host_for_uid(uid: str, include_subnet_scan: bool = True) -> DiscoveredDevice | None:
    """Find the LAN address that currently belongs to a UID."""
    target = validate_uid(uid)
    for device in await discover_devices(include_subnet_scan=include_subnet_scan):
        if device.uid and device.uid.upper().startswith(target):
            return device
        if device.uid is None:
            queried = await udp_query_host(device.host)
            if queried and queried.upper().startswith(target):
                device.uid = queried
                return device
    return None
