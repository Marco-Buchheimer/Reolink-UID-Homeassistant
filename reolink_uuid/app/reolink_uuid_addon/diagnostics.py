"""Connection diagnostics with actionable German error messages."""

from __future__ import annotations

from typing import Any

from .camera_client import CameraClient, CameraClientError
from .discovery import find_host_for_uid, tcp_port_open, udp_query_host
from .models import CameraRecord
from .const import BAICHUAN_PORT


async def diagnose_camera(record: CameraRecord, client: CameraClient | None = None) -> dict[str, Any]:
    """Collect reachability information for one camera."""
    steps: list[dict[str, Any]] = []
    host = record.host
    discovered_host = None

    if host:
        baichuan_open = await tcp_port_open(host, BAICHUAN_PORT, timeout=1.0)
        steps.append(
            {
                "check": "baichuan_port",
                "ok": baichuan_open,
                "detail": (
                    f"Port {BAICHUAN_PORT} auf {host} ist erreichbar."
                    if baichuan_open
                    else f"Port {BAICHUAN_PORT} auf {host} ist nicht erreichbar."
                ),
            }
        )
        queried_uid = await udp_query_host(host)
        steps.append(
            {
                "check": "uid_query",
                "ok": bool(queried_uid),
                "detail": (
                    f"UID-Abfrage erfolgreich: {queried_uid}"
                    if queried_uid
                    else "Die Kamera hat auf die lokale UID-Abfrage nicht geantwortet."
                ),
            }
        )
        if queried_uid and not queried_uid.upper().startswith(record.uid) and not record.uid.startswith(queried_uid.upper()):
            steps.append(
                {
                    "check": "uid_match",
                    "ok": False,
                    "detail": "Unter dieser IP antwortet ein anderes Reolink-Gerät.",
                }
            )
    else:
        steps.append(
            {
                "check": "host_known",
                "ok": False,
                "detail": "Es ist noch keine IP-Adresse gespeichert.",
            }
        )

    found = await find_host_for_uid(record.uid, include_subnet_scan=True)
    if found:
        discovered_host = found.host
        steps.append(
            {
                "check": "lan_discovery",
                "ok": True,
                "detail": f"Die UID wurde im lokalen Netz unter {found.host} gefunden.",
            }
        )
    else:
        steps.append(
            {
                "check": "lan_discovery",
                "ok": False,
                "detail": (
                    "Die UID wurde im lokalen Netz nicht gefunden. "
                    "Die Kamera muss im selben LAN/VLAN sein. "
                    "Akkukameras können schlafen. "
                    "Alternativ die IP-Adresse manuell eintragen."
                ),
            }
        )

    login_ok = False
    login_detail = "Anmeldung wurde nicht geprüft."
    target_host = discovered_host or host
    probe = client or CameraClient(record)
    if target_host:
        try:
            await probe.connect(target_host)
            login_ok = True
            login_detail = "Anmeldung und Modellabfrage erfolgreich."
        except CameraClientError as err:
            login_detail = str(err)
        finally:
            if client is None:
                await probe.close()
    steps.append({"check": "login", "ok": login_ok, "detail": login_detail})

    recommendations: list[str] = []
    if not login_ok:
        recommendations.append("Benutzername und Passwort der Kamera prüfen, nicht das Reolink-Cloud-Konto.")
        recommendations.append("Prüfen, ob HTTP/HTTPS oder der Baichuan-Port 9000 in der Kamera aktiv ist.")
        recommendations.append("Bei Akkukameras die Kamera wecken und die Diagnose erneut starten.")
        recommendations.append("Wenn die Kamera in einem anderen VLAN liegt, die IP-Adresse manuell angeben.")
    if record.host and discovered_host and record.host != discovered_host:
        recommendations.append(
            f"Die gespeicherte IP {record.host} weicht von der gefundenen IP {discovered_host} ab. "
            "Ein Verbindungstest aktualisiert die Adresse."
        )

    return {
        "uid": record.uid,
        "host": record.host,
        "discovered_host": discovered_host,
        "ok": login_ok,
        "steps": steps,
        "recommendations": recommendations,
    }
