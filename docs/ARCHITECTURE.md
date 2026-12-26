# Architektur

Das Projekt besteht aus zwei klar getrennten Teilen.

## Add-on `reolink_uuid`

Das Add-on läuft als Container neben Home Assistant. Es stellt bereit:

- Ingress-Weboberfläche
- REST-API für Oberfläche und Integration
- UID-Validierung und QR-Dekodierung
- LAN-Erkennung über Baichuan-UDP und Portscan
- Kamerakommunikation über `reolink-aio`
- verschlüsselte Speicherung unter `/data`

Ein Add-on kann selbst keine Home-Assistant-Entitäten anlegen.

## Custom Integration `reolink_uuid`

Die Integration läuft in Home Assistant Core. Sie liest den Kamerabestand vom Add-on und erzeugt:

- `camera`-Entitäten mit Live-Stream und Snapshot
- `binary_sensor`-Entitäten für Bewegung, Person, Fahrzeug, Tier und Klingel
- `sensor`-Entitäten für Online-Status und WLAN-Signal

Die Unique-IDs basieren auf UID, Kanal und Entitätstyp. Ein erneutes Hinzufügen derselben UID erzeugt keine Duplikate.

## Warum UID und nicht UUID

Reolink verwendet keine RFC-4122-UUID. Auf dem Gerät steht eine UID, in der Regel 16 alphanumerische Zeichen, oft beginnend mit `9527`. Der QR-Code enthält dieselbe UID.

## Grenzen

- Cloud-P2P von Reolink ist proprietär und wird nicht verwendet.
- Die UID-Suche funktioniert im selben LAN/VLAN.
- Das Passwort steht nicht im QR-Code und muss eingegeben werden.
- NVR-Kit-Kameras ohne eigene UID werden über die NVR-UID und deren Kanäle abgebildet, sobald der NVR per UID oder IP erreichbar ist.
