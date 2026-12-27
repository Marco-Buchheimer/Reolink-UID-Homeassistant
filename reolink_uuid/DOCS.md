# Reolink UID für Home Assistant

Dieses Add-on stellt die Weboberfläche, die UID-/QR-Einrichtung und die Kamerakommunikation bereit.
Die Home-Assistant-Entitäten erzeugt die mitgelieferte Custom Integration `reolink_uuid`.

Repository: https://github.com/Marco-Buchheimer/Reolink-UID-Homeassistant

## Installation

1. Dieses Repository unter **Einstellungen → Apps → App-Store → Repositories** hinzufügen:

```text
https://github.com/Marco-Buchheimer/Reolink-UID-Homeassistant
```

2. Das Add-on **Reolink UID** installieren und starten.
3. Home Assistant neu starten, damit die kopierte Custom Integration geladen wird.
4. Unter **Einstellungen → Geräte & Dienste** die erkannte Integration **Reolink UID** bestätigen.

## Kameras hinzufügen

- **UID:** 16-stellige Kennung vom Kameragehäuse eingeben, Passwort ergänzen.
- **QR-Code:** Geräte-QR-Code scannen oder als Bild hochladen. Der Code enthält die UID, nicht das Passwort.

Ohne IP-Adresse sucht das Add-on die Kamera zuerst im lokalen Netz und danach per UID über die Reolink-Fernverbindung.

## Entitäten

Nach dem Hinzufügen erscheinen Kameras, Bewegungs- und Personensensoren sowie Statussensoren in Home Assistant.
Dieselbe UID wird nicht zweimal registriert.

## Diagnose, Updates, Backups

Die Oberfläche bietet Verbindungstest und Diagnose. Updates erfolgen über den App-Store.
Backups von Home Assistant enthalten `/data` des Add-ons inklusive der verschlüsselten Kamerakonfiguration.
