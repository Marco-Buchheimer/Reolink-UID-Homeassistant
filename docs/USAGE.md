# Bedienung

## Dashboard

Das Dashboard zeigt alle registrierten Kameras mit:

- Online-/Offline-Status
- Name, UID, Modell und Verbindungsweg
- Snapshot, sofern die Kamera erreichbar ist
- erkannten und aktivierten Funktionen

**LAN scannen** listet Reolink-Geräte im lokalen Netz.

## Kamera per UID hinzufügen

1. **Kamera hinzufügen** öffnen.
2. **UID eingeben** wählen.
3. Die 16-stellige UID vom Aufkleber unter dem QR-Code eintragen.
4. Benutzername und Gerätepasswort eingeben.
5. Optional Name und IP-Adresse setzen.
6. **Kamera registrieren** wählen.

Wenn keine IP angegeben ist, sucht das Add-on die UID zuerst im LAN und danach über die Reolink-Fernverbindung. So lassen sich auch Kameras an einem anderen Standort hinzufügen. Nach erfolgreicher Anmeldung werden Modell und Funktionen erkannt.

## Kamera per QR-Code hinzufügen

### Mit der Smartphone-Kamera

1. Die Weboberfläche auf dem Smartphone öffnen.
2. **QR-Code scannen** wählen und den Kamerazugriff erlauben.
3. Den Geräte-QR-Code auf dem Kameragehäuse scannen.
4. Passwort eingeben und registrieren.

Der Browser muss Kamerazugriff erlauben. Unter Ingress funktioniert das in der Home-Assistant-App und in aktuellen Browsern.

### Mit einem QR-Bild

1. **QR-Bild hochladen** wählen.
2. Foto oder Screenshot des Geräte-QR-Codes auswählen.
3. Die erkannte UID prüfen, Passwort eingeben und registrieren.

Nicht den selbst erzeugten WLAN-QR-Code verwenden. Dieser enthält SSID und WLAN-Passwort, aber keine Kamera-UID.

## Kamera konfigurieren

Im Dashboard **Konfigurieren** öffnen:

- Namen ändern
- IP-Adresse, Benutzername und Passwort anpassen
- Funktionen aktivieren oder deaktivieren
- Verbindung testen
- Diagnose ausführen
- Kamera entfernen

## Darstellung in Home Assistant

Nach der Einrichtung der Integration erscheinen die Kameras unter **Geräte & Dienste → Reolink UID**.

Typische Entitäten:

- `camera.<name>_fluessig` bzw. Fluent-Stream
- `camera.<name>_klar` bzw. Clear-Stream, standardmäßig deaktiviert
- `binary_sensor.<name>_bewegung`
- `binary_sensor.<name>_person`, sofern das Modell Personenerkennung unterstützt
- `sensor.<name>_status`
- `sensor.<name>_wlan_signal`, sofern verfügbar

Diese Entitäten können in Automationen und Skripten verwendet werden, zum Beispiel:

```yaml
automation:
  - alias: Licht bei Person an der Einfahrt
    triggers:
      - trigger: state
        entity_id: binary_sensor.einfahrt_person
        to: "on"
    actions:
      - action: light.turn_on
        target:
          entity_id: light.einfahrt
```

Wird dieselbe UID erneut hinzugefügt, lehnt das Add-on die doppelte Registrierung ab. Die Integration verwendet stabile Unique-IDs auf Basis der UID.

## Mehrere Kameras

Jede Kamera wird einzeln registriert. Das Dashboard und die Integration verwalten alle Geräte gemeinsam. Ein NVR erscheint als Host; die Integration legt für belegte Kanäle eigene Geräte an.
