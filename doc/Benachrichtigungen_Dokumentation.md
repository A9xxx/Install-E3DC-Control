# Dokumentation: Benachrichtigungs-Dienst (Notifier)

Der E3DC-Control Benachrichtigungs-Dienst (`e3dc-notifier.service`) ist ein
schlanker Python-Hintergrundprozess, der zeitbasierte Ereignisse und
Langzeitaufgaben des Systems koordiniert.

## 1. Warum ein eigener Dienst?

Ursprünglich wurden tägliche Nachrichten und Backups über Linux-Cronjobs
geregelt. Dies führte zu mehreren Problemen:

* Die Konfiguration von Uhrzeiten und Aktivierung war über das Web-Interface
  umständlich, weil PHP direkt in die `crontab` eingreifen musste.
* Bei Updates kam es oft zu Rechte- und Quoting-Konflikten.
* Watchdog und Telegram-Skripte mussten eigene Konfigurationsdaten parallel
  verwalten.

Mit dem **Notification Manager** entfällt das: Eine zentrale Stelle liest die
Einstellungen aus `e3dc_v4.json` und triggert Aufgaben nach Vorgabe des
Web-Interfaces.

## 2. Welche Aufgaben übernimmt der Dienst?

Der Daemon läuft in einer Endlosschleife und prüft regelmäßig:

1. **Boot-Benachrichtigung:** Einmalig beim Systemstart wird gemeldet, dass der
   Pi online ist.
2. **Täglicher Statusbericht:** Meldet zur konfigurierten Uhrzeit Laufzeit und
   CPU-Temperatur.
3. **Tägliche Statistik:** Sendet jeden Morgen eine Aufschlüsselung der
   Energieverteilung des Vortages inklusive kompakter Raspberry-Pi-Werte.
4. **Wöchentliche Statistik:** Sendet die aggregierten Statistiken der letzten
   sieben Tage.
5. **History-Backup:** Sichert täglich die E3DC-Livedaten für spätere
   Rückblicke.
6. **Datenbank-Archiv:** Schreibt die aggregierten Tageswerte
   ressourcenschonend in `e3dc_stats.db`.
7. **Live-Historie:** Speichert minütlich den aktuellen Anlagenstatus für die
   flüssige Darstellung der Diagramme.
8. **Update-Prüfung:** Vergleicht täglich zur Auto-Update-Uhrzeit
   (`auto_update_time`, Standard 23:00) die installierte Version mit dem
   veröffentlichten Release.
   * **Auto-Update an, Bare Metal:** Der Dienst startet bei einer neueren
     Version denselben Hintergrundauftrag wie **System Update** in der
     Weboberfläche, höchstens einmal am Tag. In Docker übernimmt das
     Watchtower.
   * **Auto-Update aus, Push-Meldung „Updates“ an (Standard):** Der Dienst
     meldet jede neue Version einmal an die registrierten Geräte.
   * Ist der Release nicht erreichbar oder die installierte Version nicht
     lesbar, gibt es weder Meldung noch Update. Die nächste Prüfung folgt am
     nächsten Tag.

## 3. Einrichtung und Konfiguration

`e3dc-notifier` ist ein Kerndienst aus dem Service-Katalog und wird bei
Installation, Update und Rechte-Reparatur mitgeprüft. Auf einem aktuellen
Bestand startet derselbe Hintergrundauftrag wie im Web:

```bash
sudo /usr/local/sbin/e3dc-web-update-launcher
```

Für einen heterogenen Altstand wird die veröffentlichte Datei
`e3dc-update-bootstrap` auf den Raspberry Pi kopiert und dort einmalig mit
`sudo /bin/sh ./e3dc-update-bootstrap` gestartet. Sie erkennt den
Installationsordner selbst.

Die Einrichtung erfolgt danach im **Config Editor**:

1. Öffne den Bereich **System › Benachrichtigungen**.
2. Trage `telegram_token` und `telegram_chat_id` ein.
3. Vergib einen Namen für dein System (`telegram_device_name`), z.B. "Mein Haus".
4. Aktiviere die gewünschten Berichte und stelle die Uhrzeiten ein.
5. Klicke auf **Alle Änderungen speichern**.

Der Dienst erkennt neue Einstellungen beim nächsten Durchlauf automatisch.

Zum vollständigen Abschalten am Feld „Bot Token“ „Wert löschen“ wählen und speichern.
Ein nur geleertes Feld behält den gespeicherten Token.
