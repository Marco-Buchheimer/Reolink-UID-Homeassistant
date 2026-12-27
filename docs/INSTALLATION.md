# Installation

## Voraussetzungen

- Home Assistant OS oder Supervised mit App-/Add-on-Store
- Reolink-Kameras mit UID, lokal oder an einem anderen Standort mit Internetzugang
- Gerätepasswort der Kamera
- Kamera bereits initialisiert, zum Beispiel mit der Reolink-App

Home Assistant Container ohne Supervisor kann das Add-on nicht ausführen. Die Custom Integration allein reicht nicht, weil die Verwaltung im Add-on liegt.

## Add-on installieren

1. In Home Assistant **Einstellungen → Apps** öffnen. In älteren Versionen heißt der Bereich **Add-ons**.
2. Oben rechts das Menü öffnen und **Repositories** wählen.
3. Diese Repository-URL eintragen und hinzufügen:

```text
https://github.com/Marco-Buchheimer/Reolink-UID-Homeassistant
```
4. Das Add-on **Reolink UID** installieren.
5. Optional die Add-on-Optionen anpassen, siehe `examples/addon-options.yaml`.
6. Das Add-on starten und **Im Seitenpanel anzeigen** aktivieren.

Das Add-on verwendet das Host-Netzwerk, damit die lokale UID-Suche und der P2P-Fernzugriff funktionieren.

## Integration aktivieren

Beim Start kopiert das Add-on die Custom Integration nach `/homeassistant/custom_components/reolink_uuid`.

1. Home Assistant neu starten.
2. **Einstellungen → Geräte & Dienste** öffnen.
3. Die erkannte Integration **Reolink UID** bestätigen.

Falls die Erkennung ausbleibt:

1. **Integration hinzufügen → Reolink UID**
2. Host, Port und Token aus `/share/reolink_uuid/connection.json` übernehmen.

## Manuelle Installation der Integration

Falls die automatische Kopie nicht greift, den Ordner `custom_components/reolink_uuid` nach `/config/custom_components/reolink_uuid` kopieren und Home Assistant neu starten.

## Updates

Add-on-Updates erscheinen im App-Store. Nach einem Update das Add-on starten und Home Assistant neu starten, damit die aktualisierte Integration geladen wird.

## Backups

Home-Assistant-Backups sichern das Add-on inklusive `/data`. Darin liegen:

- `cameras.enc` – verschlüsselte Kamerakonfiguration
- `secret.key` – Schlüssel für die Verschlüsselung
- `api_token` – Token für die Integration

Ohne `secret.key` kann die Kamerakonfiguration nicht wiederhergestellt werden. Deshalb vollständige Backups verwenden.
