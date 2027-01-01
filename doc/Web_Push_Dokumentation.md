# Web-Push Benachrichtigungen

E3DC-Control kann als PWA native Push-Nachrichten an Browser und Smartphones senden. Das ersetzt Telegram nicht zwingend, ist aber für lokale Statusmeldungen und Warnungen sehr praktisch.

## Konfiguration

Die VAPID-Schlüssel und Push-Optionen liegen in:

```text
/var/www/html/data/e3dc_v4.json
```

Wichtige Keys:

```ini
push_vapid_public = ...
push_vapid_private = ...
```

Die Schlüssel erzeugt und speichert die Weboberfläche automatisch. Welche Ereignisse gemeldet werden, stellt der Config-Editor unter „System › Benachrichtigungen“ ein (`push_notify_…`).

## Ablauf

1. Browser registriert den Service Worker `sw.js`.
2. Browser erzeugt ein Push-Abonnement.
3. `webpush_api.php` speichert das Abonnement in der SQLite-Datenbank. Endpunkte müssen HTTPS und einen öffentlichen Dienstnamen mit Punkt verwenden; IP-Literale und nicht auflösbare Namen sind ungültig. Alle aufgelösten IPv4- und IPv6-Adressen müssen außerhalb von Loopback, unbestimmten Adressen, Link-local, privaten Netzen, CGNAT, IPv6-ULA und Multicast liegen. Dieselbe Prüfung läuft vor jedem Versand; ungültige Einträge werden übersprungen und gezählt.
4. Backend-Dienste senden bei Ereignissen Push-Nachrichten.

## Typische Ereignisse

- Fahrzeug angesteckt, Ziel-SoC erreicht, Fahrzeug trotz Ladeplan nicht angesteckt (nur bei laufendem Wärmepumpen-Manager, Dienst `energy_manager`)
- Netzausfall und Netzrückkehr (nur bei laufendem Wärmepumpen-Manager)
- Update verfügbar
- Systemwarnung
- Kontaktwarnung des HA-Ersatzrechners bei unerreichbarem Hauptrechner

## Fehlerbehebung

- Browser muss Benachrichtigungen erlauben.
- PWA sollte einmal neu geladen werden, wenn VAPID-Keys geändert wurden.
- Kommen keine Nachrichten mehr an, das Gerät im Config-Editor bei den Push-Benachrichtigungen einmal mit „Dieses Gerät registrieren“ neu anmelden. Das ist auch nötig, wenn sich die Schlüssel geändert haben.
- Bei Docker nach Aktivierung einmal den Container neu starten.
- Logs liegen unter `/var/www/html/logs/`.
