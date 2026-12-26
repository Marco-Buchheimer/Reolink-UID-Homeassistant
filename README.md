# Reolink UUID für Home Assistant

Vollständiges Home-Assistant-Add-on plus Custom Integration, um Reolink-IP-Kameras per UID oder QR-Code hinzuzufügen, zu verwalten und als Entitäten bereitzustellen.

## Projektstruktur

```text
.
├── README.md
├── LICENSE
├── repository.yaml
├── hacs.json
├── docs/
│   ├── ARCHITECTURE.md
│   ├── INSTALLATION.md
│   ├── USAGE.md
│   └── TROUBLESHOOTING.md
├── examples/
│   ├── addon-options.yaml
│   └── camera-add.json
├── tests/
│   ├── test_api.py
│   ├── test_discovery.py
│   ├── test_logging.py
│   ├── test_storage.py
│   └── test_uid.py
├── custom_components/reolink_uuid/     # Home-Assistant-Integration
│   ├── __init__.py
│   ├── api.py
│   ├── binary_sensor.py
│   ├── camera.py
│   ├── config_flow.py
│   ├── const.py
│   ├── coordinator.py
│   ├── entity.py
│   ├── manifest.json
│   ├── sensor.py
│   ├── strings.json
│   └── translations/
└── reolink_uuid/                       # Home-Assistant-Add-on
    ├── config.yaml
    ├── Dockerfile
    ├── DOCS.md
    ├── CHANGELOG.md
    ├── icon.png
    ├── logo.png
    ├── translations/
    ├── custom_components/reolink_uuid/
    ├── rootfs/etc/s6-overlay/
    └── app/
        ├── requirements.txt
        └── reolink_uuid_addon/
            ├── api.py
            ├── camera_client.py
            ├── camera_manager.py
            ├── diagnostics.py
            ├── discovery.py
            ├── ha_bridge.py
            ├── qr.py
            ├── storage.py
            ├── uid.py
            └── static/
```

## Technische Einordnung

Reolink-Kameras verwenden eine **UID**, keine UUID. Der QR-Code auf dem Gehäuse enthält diese UID. Benutzername und Passwort sind darin nicht enthalten.

Das Add-on übernimmt Einrichtung, Oberfläche, Erkennung und Kamerakommunikation. Die Custom Integration erzeugt die Home-Assistant-Entitäten. Beim Start kopiert das Add-on die Integration nach `/homeassistant/custom_components/reolink_uuid`.

Eine Verbindung allein über die UID ohne lokales Netz und ohne Reolink-Cloud-P2P ist mit offenen Schnittstellen nicht möglich. Als Alternative sucht das Add-on die Kamera per UID im LAN und erlaubt optional die manuelle IP-Eingabe.

Die offizielle Reolink-Integration sollte dieselben Kameras nicht parallel einbinden, sonst entstehen doppelte Geräte.

## Installation

Siehe [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Bedienung

Siehe [docs/USAGE.md](docs/USAGE.md).

## Fehlerdiagnose

Siehe [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r reolink_uuid/app/requirements.txt pytest httpx
pytest -q
```
