# Reolink Home Assistant Add-on: Kameras per UID und QR-Code einbinden

**Reolink UID** ist ein Home-Assistant-Add-on plus Custom Integration, mit dem sich Reolink-IP-Kameras per **UID** oder **QR-Code** hinzufügen, verwalten und als Entitäten nutzen lassen.

Suchbegriffe, unter denen dieses Projekt gefunden werden soll: Reolink Home Assistant, Reolink Add-on, Reolink UID, Reolink QR-Code, Reolink Kamera einbinden, Reolink IP-Kamera, Home Assistant Kamera Integration.

- Repository: [github.com/Marco-Buchheimer/Reolink-UID-Homeassistant](https://github.com/Marco-Buchheimer/Reolink-UID-Homeassistant)
- Dokumentation: [marco-buchheimer.github.io/Reolink-UID-Homeassistant](https://marco-buchheimer.github.io/Reolink-UID-Homeassistant/)
- Add-on-Store-URL: `https://github.com/Marco-Buchheimer/Reolink-UID-Homeassistant`

## Was das Add-on leistet

- Reolink-Kameras per UID hinzufügen
- Reolink-Kameras per QR-Code scannen oder QR-Bild hochladen
- Kameras im lokalen Netz und per UID aus der Ferne finden
- Mehrere Kameras zentral verwalten
- Live-Streams, Snapshots, Bewegung, Person, Fahrzeug, Tier und Klingel in Home Assistant
- Moderne Oberfläche für Desktop, Tablet und Smartphone

Reolink verwendet eine **UID**, keine UUID. Die UID steht unter dem QR-Code auf der Kamera und hat in der Regel 16 Zeichen, oft beginnend mit `9527`. Der QR-Code enthält die UID, nicht das Passwort.

## Installation in Home Assistant

1. **Einstellungen → Apps → App-Store → Repositories** öffnen  
   In älteren Versionen: **Einstellungen → Add-ons → Add-on Store**.
2. Diese URL eintragen:

```text
https://github.com/Marco-Buchheimer/Reolink-UID-Homeassistant
```

3. Das Add-on **Reolink UID** installieren und starten.
4. Home Assistant neu starten.
5. Unter **Geräte & Dienste** die Integration **Reolink UID** bestätigen.

Ausführliche Schritte: [docs/INSTALLATION.md](docs/INSTALLATION.md)

## English summary

**Reolink UID for Home Assistant** is a Home Assistant add-on and custom integration for adding Reolink IP cameras by UID or QR code. It discovers cameras on the local network or remotely by UID, stores credentials securely, and exposes camera, motion, person, vehicle, animal, and doorbell entities.

Add this repository in the Home Assistant app store:

```text
https://github.com/Marco-Buchheimer/Reolink-UID-Homeassistant
```

Reolink devices use a 16-character UID, not an RFC UUID. The sticker QR code contains that UID. The camera password is still required.

## Häufige Fragen

### Wie binde ich eine Reolink-Kamera in Home Assistant ein?

Add-on installieren, Kamera per UID oder QR-Code hinzufügen, Gerätepasswort eingeben. Danach erscheinen Stream und Sensoren in Home Assistant.

### Wo finde ich die UID einer Reolink-Kamera?

Auf dem Aufkleber unter dem QR-Code, in der Reolink-App unter Geräteinfo oder in der Weboberfläche der Kamera.

### Funktioniert das ohne IP-Adresse?

Ja. Das Add-on sucht die UID zuerst im LAN und verbindet die Kamera sonst über die Reolink-Fernverbindung. Die Kamera braucht dafür Internetzugang und das Gerätepasswort.

### Unterschied zur offiziellen Reolink-Integration?

Die offizielle Integration verbindet Kameras in der Regel über Host bzw. IP. Dieses Add-on ergänzt die Einrichtung per UID und QR-Code. Dieselben Kameras sollten nicht parallel in beiden Integrationen laufen.

## Dokumentation

- [Installation](docs/INSTALLATION.md)
- [Bedienung](docs/USAGE.md)
- [Fehlerdiagnose](docs/TROUBLESHOOTING.md)
- [Architektur](docs/ARCHITECTURE.md)

## Projektstruktur

```text
.
├── README.md
├── repository.yaml
├── docs/                  # GitHub-Pages-Landingpage und Anleitungen
├── custom_components/     # Home-Assistant-Integration
└── reolink_uuid/          # Home-Assistant-Add-on
```

## Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r reolink_uuid/app/requirements.txt pytest httpx qrcode
pytest -q
```

## Lizenz

MIT
