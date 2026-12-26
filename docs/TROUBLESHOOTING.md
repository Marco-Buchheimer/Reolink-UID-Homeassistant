# Fehlerdiagnose

## Kamera wird per UID nicht gefunden

Mögliche Ursachen:

- Kamera und Home Assistant sind nicht im selben LAN/VLAN.
- Die Kamera ist ausgeschaltet oder eine Akkukamera schläft.
- UDP-Broadcasts werden im Netz blockiert.
- Das Add-on läuft ohne Host-Netzwerk.

Vorgehen:

1. Im Dashboard **LAN scannen**.
2. In der Kamerakonfiguration **Diagnose** starten.
3. Die IP-Adresse manuell eintragen.
4. Akkukamera wecken und erneut suchen.

## Anmeldung fehlgeschlagen

Das Passwort ist das Gerätepasswort der Kamera. Das Reolink-Cloud-Konto wird nicht verwendet. Der Standardbenutzername ist bei vielen Modellen `admin`.

## QR-Code wird nicht erkannt

- Den Geräte-QR-Code verwenden, nicht den WLAN-Einrichtungs-QR-Code.
- Bild scharf und nah aufnehmen.
- Alternativ die UID unter dem QR-Code manuell eingeben.

## Keine Entitäten in Home Assistant

1. Prüfen, ob das Add-on läuft.
2. Home Assistant neu starten, nachdem die Integration kopiert wurde.
3. Unter **Geräte & Dienste** die Integration **Reolink UUID** einrichten.
4. Add-on-Protokoll auf Discovery-Fehler prüfen.

## Doppelte Geräte

Die offizielle Reolink-Integration und diese Integration nicht gleichzeitig für dieselben Kameras verwenden.

## Protokolle

Add-on-Protokolle stehen auf der Add-on-Seite. Passwörter und Tokens werden vor dem Schreiben unkenntlich gemacht.

## Verbindung bricht ab

Das Add-on prüft die Kameras regelmäßig und sucht offline Geräte erneut im LAN. Nach einem DHCP-Wechsel sollte die neue IP automatisch übernommen werden, sobald die UID wieder gefunden wird.
