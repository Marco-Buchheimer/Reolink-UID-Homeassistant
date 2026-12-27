"""Connection diagnostics with actionable German error messages."""

from __future__ import annotations

from typing import Any

from .camera_client import CameraClient, CameraClientError
from .const import BAICHUAN_PORT
from .discovery import find_host_for_uid, tcp_port_open, udp_query_host
from .models import CameraRecord
from .p2p import lookup_remote_uid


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
                "ok": record.connection == "p2p",
                "detail": (
                    "Die Kamera ist per UID-Fernzugriff verbunden."
                    if record.connection == "p2p"
                    else "Es ist noch keine IP-Adresse gespeichert."
                ),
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
                "detail": "Die UID wurde im lokalen Netz nicht gefunden. Als Nächstes wird der Fernzugriff per UID geprüft.",
            }
        )

    lookup = await lookup_remote_uid(record.uid)
    steps.append(
        {
            "check": "p2p_lookup",
            "ok": lookup.registered,
            "detail": (
                "Die UID ist bei den Reolink-P2P-Servern registriert und kann aus der Ferne angesprochen werden."
                if lookup.registered
                else "Die UID wurde bei den Reolink-P2P-Servern nicht gefunden. Die Kamera braucht Internetzugang und aktiviertes UID/P2P."
            ),
        }
    )

    login_ok = False
    login_detail = "Anmeldung wurde nicht geprüft."
    target_host = discovered_host or host
    probe = client or CameraClient(record)
    try:
        if target_host:
            await probe.connect(target_host)
        else:
            await probe.connect_p2p()
        login_ok = True
        mode = "UID-Fernzugriff" if probe.connection_mode == "p2p" else f"Adresse {probe.record.host}"
        login_detail = f"Anmeldung und Modellabfrage erfolgreich über {mode}."
    except CameraClientError as err:
        login_detail = str(err)
    finally:
        if client is None:
            await probe.close()
    steps.append({"check": "login", "ok": login_ok, "detail": login_detail})

    recommendations: list[str] = []
    if not login_ok:
        recommendations.append("Benutzername und Passwort der Kamera prüfen, nicht das Reolink-Cloud-Konto.")
        recommendations.append("Prüfen, ob die Kamera eingeschaltet ist und Internetzugang hat.")
        recommendations.append("In der Reolink-App UID/P2P bzw. Fernzugriff aktivieren.")
        recommendations.append("Bei Akkukameras die Kamera wecken und die Diagnose erneut starten.")
        recommendations.append("Wenn die Kamera im selben Netz ist, kann die IP-Adresse zusätzlich eingetragen werden.")
    if record.host and discovered_host and record.host != discovered_host:
        recommendations.append(
            f"Die gespeicherte IP {record.host} weicht von der gefundenen IP {discovered_host} ab. "
            "Ein Verbindungstest aktualisiert die Adresse."
        )

    return {
        "uid": record.uid,
        "host": record.host,
        "connection": record.connection,
        "discovered_host": discovered_host,
        "p2p_registered": lookup.registered,
        "ok": login_ok,
        "steps": steps,
        "recommendations": recommendations,
    }
