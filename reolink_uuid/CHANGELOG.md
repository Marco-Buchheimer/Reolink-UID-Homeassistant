# Changelog

## 1.1.0

- Kameras per UID auch außerhalb des lokalen Netzes über Reolink-P2P erreichen
- Ohne IP-Adresse zuerst LAN-Suche, danach Fernzugriff per UID
- Snapshots, Status und Live-Streams auch für entfernte Kameras
- Diagnose prüft zusätzlich die Registrierung der UID bei den Reolink-P2P-Servern

## 1.0.1

- Ingress-Oberfläche bleibt erreichbar, auch wenn Home Assistant die Browser-IP weiterleitet
- Anzeigename auf Reolink UID vereinheitlicht

## 1.0.0

- Erste produktionsreife Version
- Kameras per UID und QR-Code hinzufügen
- LAN-Erkennung ohne manuelle IP-Eingabe
- Verschlüsselte Speicherung der Zugangsdaten
- Ingress-Weboberfläche
- Custom Integration für Kamera-, Sensor- und Binärsensor-Entitäten
