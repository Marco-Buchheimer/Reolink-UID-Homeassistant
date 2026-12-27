# Fehlerdiagnose

## Kamera wird per UID nicht gefunden

Mögliche Ursachen:

- Die Kamera ist ausgeschaltet oder eine Akkukamera schläft.
- Die Kamera hat keinen Internetzugang, deshalb scheitert der UID-Fernzugriff.
- UID/P2P bzw. Fernzugriff ist in der Kamera deaktiviert.
- UDP-Broadcasts werden im lokalen Netz blockiert.
- Das Add-on läuft ohne Host-Netzwerk.

Vorgehen:

1. UID und Gerätepasswort prüfen.
2. In der Kamerakonfiguration **Diagnose** starten.
3. Prüfen, ob die Kamera in der Reolink-App per UID aus der Ferne erreichbar ist.
4. Optional die IP-Adresse manuell eintragen, wenn die Kamera im selben Netz ist.
5. Akkukamera wecken und erneut suchen.

## Anmeldung fehlgeschlagen

Das Passwort ist das Gerätepasswort der Kamera. Das Reolink-Cloud-Konto wird nicht verwendet. Der Standardbenutzername ist bei vielen Modellen `admin`.

## QR-Code wird nicht erkannt

- Den Geräte-QR-Code verwenden, nicht den WLAN-Einrichtungs-QR-Code.
- Bild scharf und nah aufnehmen.
- Alternativ die UID unter dem QR-Code manuell eingeben.

## Zugriff verweigert im Add-on-Panel

Die Oberfläche darf nur über Home Assistant Ingress geöffnet werden. Wenn das Panel **Zugriff verweigert** zeigt:

1. Das Add-on auf Version 1.0.1 oder neuer aktualisieren und neu starten.
2. Das Panel über **Im Seitenpanel anzeigen** oder **Web-UI öffnen** nutzen, nicht über die direkte Host-Adresse.
3. Im Add-on-Protokoll prüfen, ob `UI-Zugriff verweigert` erscheint.

## Keine Entitäten in Home Assistant

1. Prüfen, ob das Add-on läuft.
2. Home Assistant neu starten, nachdem die Integration kopiert wurde.
3. Unter **Geräte & Dienste** die Integration **Reolink UID** einrichten.
4. Add-on-Protokoll auf Discovery-Fehler prüfen.

## Doppelte Geräte

Die offizielle Reolink-Integration und diese Integration nicht gleichzeitig für dieselben Kameras verwenden.

## Protokolle

Add-on-Protokolle stehen auf der Add-on-Seite. Passwörter und Tokens werden vor dem Schreiben unkenntlich gemacht.

## Verbindung bricht ab

Das Add-on prüft die Kameras regelmäßig, sucht offline Geräte erneut im LAN und verbindet entfernte Kameras wieder per UID. Nach einem DHCP-Wechsel sollte die neue IP automatisch übernommen werden, sobald die UID wieder gefunden wird.
