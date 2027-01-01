# E3DC-Control Web-Portal & Installer

Ein hochperformantes, modulares Dashboard und Installations-System für die **native Python-Architektur** [A9xxx/Install-E3DC-Control](https://github.com/A9xxx/Install-E3DC-Control) <kbd>Version 5.6.8a</kbd>. Es verwandelt das System in ein intelligentes Smart-Home-Zentrum mit moderner Web-Oberfläche, eigenem Energy Manager und proaktivem Systemschutz.

![E3DC-Control Dashboard](html/app-icon-512.png)

> **Neu bei E3DC-Control?** Was vor dem ersten Befehl zu tun ist (Speicherkarte vorbereiten, vom PC verbinden, RSCP-Passwort und local.user-Passwort am E3DC vergeben), steht im Abschnitt [Vor der Installation](#vor-der-installation).

## Aktuelle Version und Update

Die aktuelle stabile Version ist **5.6.8a**. Hinweise zum Web-, Konsolen- und Docker-Update sowie zur Wiederherstellung stehen in [doc/Update.md](doc/Update.md). Die vollständigen Änderungen dokumentieren [RELEASE_NOTES.md](RELEASE_NOTES.md) und [CHANGELOG.md](CHANGELOG.md). Der sanitierte Root **v5.3.2b** bleibt ausschließlich als Docker-Rückfall-Image verfügbar. Ein Bare-Metal-Programm-Rückfall auf diesen Stand wird nicht angeboten; dort bleibt die Wiederherstellung aus einem verifizierten Datei-Backup der sichere Rückweg.

5.6.8a ist ein Korrekturupdate zu 5.6.8: Ist „Speicherregelung aktiv“ ausgeschaltet, laden Wallboxen wieder aus PV-Überschuss, und auch Heizstab, iDM- und SG-Ready-Wärmepumpen bekommen ihn wieder zugeteilt. Bei der experimentellen Speicherregelung hält eine kurze Messlücke die Ladung nicht mehr unnötig lange auf. Für alle anderen Anlagen ändert sich nichts. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.8 ist ein Funktions- und Korrekturupdate: Neu ist eine experimentelle Automatik für Toshiba-Klimaanlagen, ab Werk aus. Matter meldet fünf Kontaktsensoren statt drei Steckdosen, unter Ubuntu 26.04 funktionieren Update und Dienststeuerung über die Weboberfläche, und ein laufender Verdichter behält auch bei niedrigem Akkustand seine Mindestlaufzeit. Die neue Speicherregelung (experimentell) hält die Reihenfolge von Auto, Wärmepumpe und Heizstab auch im laufenden Betrieb ein. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.7 ist ein Korrektur- und Aufräumupdate: Push-Benachrichtigungen bleiben nach Updates und Neustarts erhalten, eine E3DC-Wallbox startet nach einem verspätet bestätigten Stopp wieder, und die neue Speicherregelung (experimentell) lädt das Auto nach Wolken wieder mit der Sonne. Wirkungslose Einstellungen und ungenutzte Programmteile sind entfernt. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.6 ist ein Funktions- und Korrekturupdate: Pause, Sperre und Not-Aus der Wallbox gelingen auch bei gestörter Ladeplanung, Ladepläne rechnen nach dem Anstecken und nach neuen Preisen richtig weiter, und von außen verlangt jede Seite mit Anlagendaten die Web-PIN. Neu sind experimentelle Funktionen für negative Börsenpreise und die Anzeige einer OVUM-Wärmepumpe und einer E3DC-Farm. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.5 ist ein Funktions- und Korrekturupdate: Fehlende Börsenpreise des Folgetags ergänzt E3DC-Control aus Energy-Charts, die PV-Einstellungen im Config-Editor sind übersichtlicher, und Auswertungen, Speicherplan und Anlagenbild lesen die Dachflächen aus derselben Einstellung wie die Prognose. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.4a ist ein Korrekturupdate zu 5.6.4: Der Config-Editor nennt beim Speichern jetzt das Feld, dessen Wert außerhalb des erlaubten Bereichs liegt, und öffnet dessen Bereich; bisher blieb „Alle Änderungen speichern“ in diesem Fall ohne Reaktion. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.4 ist ein Funktions- und Korrekturupdate: Die Marktplanung der Direktvermarktung lädt den Speicher jetzt in den billigsten Stunden mit PV-Überschuss und hält teurere Stunden davor für die Einspeisung frei, die SoC-Prognose zeichnet Halten und Nachladen in einem Ablauf, und die Verlaufsdiagramme zeigen keine Scheinlücken mehr. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.3 ist ein Funktions- und Korrekturupdate: Eine neue Installation fragt in der Konsole nur noch die Verbindung zum E3DC ab, die Lastspitzenkappung begrenzt die Wallboxen jetzt in der Regelung selbst, und ein Heizstab läuft ohne Sonne nur noch aus einem kleinen Wolkenpuffer des Akkus. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.2 ist ein Funktions- und Korrekturupdate: Der Negativpreis-Boost lädt jetzt über den Marktpfad, am Hausanschluss hebt die Wallbox den Ladestrom erst nach zwei bis drei Minuten Luft wieder an, und das Tariffenster-Heizen der Wärmepumpe nutzt das Fenster ab Beginn. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.1 ist ein Korrektur- und Funktionsupdate: Eine Wallboxleistung zählt nur noch mit einer frischen Messung der Box selbst, der Phasenschutz stoppt eine Wallbox, die einer Absenkung nicht folgt, und das Tariffenster-Heizen der Wärmepumpe startet auch bei ladendem oder gehaltenem Akku. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.6.0 ist ein Funktions- und Korrekturupdate: Die Wallbox-Regelung nutzt den Hausanschluss ohne den bisherigen Leistungsfaktor-Zuschlag und senkt die Wallboxen bei einem kleineren Rahmen auf den Mindeststrom, statt sofort zu stoppen, ein neuer Schneeschalter setzt die PV-Prognose je Dachfläche auf 0 und endet bei ausreichend Licht von selbst, und die Verbrauchsprognose lernt jede Nacht. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.5.9 ist ein Funktions- und Korrekturupdate: Der Zugriff über Domainnamen und öffentliche IP-Adressen verlangt jetzt eine Web-PIN (14 Tage Übergang, Heimnetz bleibt frei), mit Web-PIN ist das Dashboard im Heimnetz ohne Anmeldung sichtbar, der PV-Start der Wallbox kommt ohne Akkureservierung aus, und Config-Editor und Hilfeseite lassen sich vollständig durchsuchen. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken.

5.5.8 ist ein Funktions- und Korrekturupdate: Akku-Netzladen und geregelte Fahrzeuge teilen sich das Phasenbudget mit Vorrang für den Akku, das Markt-Netzladen lädt zuerst einen Puffer und den Rest so spät wie möglich, und in der Haltezone über der Akku-Untergrenze führt E3DC-Control die Wallbox nach dem PV-Rahmen des Speichers. Gespeicherte Passwörter, PINs und Token gehen nicht mehr als Feldwerte an den Browser. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; während des Updates kein Fahrzeug anstecken. Wer die Oberfläche ohne Web-PIN über einen Domainnamen öffnet, sieht einen Hinweis: Ab der nächsten Version ist dieser Zugriff nur noch mit Web-PIN möglich.

5.5.7 ist ein Funktions- und Korrekturupdate: Ein leeres Feld „Hausabsicherung/SLS“ verwendet jetzt die im E3DC hinterlegte Sicherungsstärke, „Sofort bis Preislimit“ arbeitet in beiden Ansichten ohne Ladeplan, und die Netzladeplanung kommt mit den bekannten Preisen aus. Fällt eine Prognosequelle aus, rechnet E3DC-Control mit den übrigen weiter. Die Dimplex-Außentemperatur wird nicht mehr zehnfach zu hoch gelesen. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; bitte danach die Hausabsicherung prüfen und während des Updates kein Fahrzeug anstecken. Der Docker-Host-Helfer benötigt Docker Compose ab 2.17.

5.5.6 ist ein Funktions- und Korrekturupdate: Alle geregelten Wallboxen nutzen einen gemeinsamen, einfacheren Regelkern mit Start nach 60 Sekunden ausreichendem Anteil, Stopp nach drei Minuten Unterdeckung und Abstieg auf eine Phase schon nach 60 Sekunden; der Hausanschluss je Phase folgt den Phasenwerten des E3DC-Leistungsmessers. Pause, Not-Aus und Ladepunktsperre stoppen sofort und bleiben über Neustarts erhalten. Netzladen im Marktfenster behält Vorrang, die Preisplanung bewertet die Frische der Livewerte zum Lesezeitpunkt, und die Wärmepumpe wartet nach einem Neustart nicht mehr pauschal 24 Stunden auf den PV-Boost. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig. Der E3DC-WebSocket-Dienst ist entfernt; für Smart-Home-Anbindungen steht der MQTT-Hub zur Verfügung.

5.5.5c ist ein Sicherheitsupdate zu 5.5.5b: Das Docker-Image enthält PHP 8.2.35 mit den Korrekturen für die kritischen Lücken CVE-2026-109618 und CVE-2026-109619 („PHP2Shell“); die Python-Bibliotheken im Image sind auf die Versionen von 5.5.5b festgelegt. Die Funktionen sind unverändert. Bei Installationen direkt auf dem Raspberry Pi stammt PHP aus dem Betriebssystem und wird mit `sudo apt update`, `sudo apt upgrade` und `sudo systemctl restart apache2` aktualisiert (behoben ab PHP 8.4.27 unter Debian 13 bzw. 8.2.35 unter Debian 12).

5.5.5b ist ein Korrekturupdate zu 5.5.5a: Wärmepumpe und Heizstab erhalten bei unbekanntem Ladezustand des Hausakkus keine neuen Freigaben mehr, eine von E3DC-Control eingeschaltete Wärmepumpe am Shelly-Pro3EM-Relais beendet dabei ihre Mindestlaufzeit statt sofort abzuschalten. Für die E3/DC Multi Connect II lässt sich im Config-Editor das Modell wählen; dann schaltet im Sonnenmodus nur die Wallbox die Phasen. Ohne eigenen Standort nutzt die PV-Prognose eine neutrale Vorgabe, und die Konfigurationsprüfung empfiehlt, den eigenen Standort einzutragen. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update. Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt; für Smart-Home-Anbindungen steht der MQTT-Hub zur Verfügung.

5.5.5a ist ein Korrekturupdate „Hardwareschutz“ zu 5.5.5: Die gewählte Strom-Schrittweite der Wallbox bleibt bis zum Strombefehl erhalten, eine laufende Ladung erreicht den freigegebenen Zielstrom nach bestätigter Deckung ohne 2-A-Treppe, und bei umschaltfähigen Wallboxen wird der einphasige Wiederanlauf geprüft. Ein Start-Stopp-Flattern der experimentellen zentralen PV-Aufteilung ist behoben. Native E3DC-Wallboxen erhalten einen wirksamen Schutzstopp auch bei selbständiger Ladung, brechen bei unbekanntem Stromdeckel nicht mehr ab, behalten die Phasenwechsel-Sperre nach einem Neustart und bilden die Sitzungsenergie aus der Ladeleistung. Speicherregler und Wärmepumpe erhalten zusätzliche Schutzfälle (Haltefrist bei ungültigen Messwerten, Vorrang eines gemeldeten Inselbetriebs, Beachtung fremder Sperren bei automatischen Wärmepumpen-Starts). Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig. Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt; für Smart-Home-Anbindungen steht der MQTT-Hub zur Verfügung.

5.5.5 verbessert das Zusammenspiel von Speicher, Wallbox und Wärmepumpe: Die Lastprognose lernt aus bis zu 30 Tagen Verlauf mit gemessener Außentemperatur, die eingestellte Verbraucherpriorität gilt auch beim Start, fehlende oder langsam gemeldete Wallboxdaten bremsen den Speicher nicht mehr allein wegen der Datenlücke, und automatische Wärmepumpen-Zusatzfreigaben beachten „Min SoC“. Neu sind die Anzeige einer MQTT-Wärmepumpe, zwei getrennte Klima-Messpunkte und die openWB-Anmeldung über verschlüsselte Verbindungen; zentrale PV-Aufteilung und Notstrom-Vorhaltung sind experimentell und standardmäßig aus. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig. Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt; für Smart-Home-Anbindungen steht der MQTT-Hub zur Verfügung.

5.5.4 bringt die Installationszentrale auf Bare Metal wieder in Betrieb (Module per Klick, Dienste im Python-venv, geprüfte Karten und Konsolenmenüs), ordnet Speicherführung und Abendziel bei Wallboxen neu, hält den PV-Boost der Wärmepumpe, lässt das globale „Automatik darf steuern“ auch auf den Heizstab wirken, bindet die Lade- und Entladegrenzen an die Gerätegrenzen und berechnet den Hausverbrauch der Tagesstatistik aus der Energiebilanz. Neu und experimentell (Standard aus) ist eine Kostenhistorie je Viertelstunde. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig.

5.5.3c ist ein Korrekturupdate: Bei einer Neuinstallation ließ sich der Energy Manager (Wärmepumpe, SG-Ready, Heizstab) nicht einrichten. Das ist behoben. Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig.

5.5.0a ist ein Sicherheitsupdate für die Web-PIN: Die Sperre nach Fehlversuchen gilt jetzt auch für den API-Zugriff per Header und lässt sich weder über einen wechselnden User-Agent noch über parallele Anfragen umgehen. Empfohlen wird eine Web-PIN mit mindestens 6 Zeichen; Einzelheiten stehen in der [API-Dokumentation](doc/API_Documentation.md).

Gegenüber 5.4.x bringt das Update außerdem an der openWB Pro ein Startfenster je Stecksession, einen messbasierten einphasigen Stromdeckel mit Software-Nachweis der Phasenzuordnung und die Phasenhochschaltung nach evcc/openWB-Muster; in `PV-Kurve ruhig` begrenzt ein Akku-Wh-Konto die Stützung der Wallbox aus dem Hausspeicher. Der Speicher lädt bei zeitvariablen Tarifen zeitgerichtet bis zum Fensterende mit wählbarem Ladeprofil, der Bluelink-Client meldet sich mit Benutzer und Passwort an, ein zusätzlicher Wechselrichter kann per Modbus TCP ausgelesen werden, und Docker aktualisiert über den Update-Knopf oder zur eingestellten Uhrzeit per Watchtower-Signal. Vor dem Update die Hinweise in den [Release Notes](RELEASE_NOTES.md) beachten (Hausabsicherung `grid_max_amps` ausdrücklich eintragen, Konfigurations-Backup); vor dem Docker-Upgrade die Hinweise zu Volume-Sicherung und Rückfall in der [Docker-Dokumentation](doc/Docker_Dokumentation.md).

Ein optionales Beispiel für einen zweiten Speicher liegt unter [E3DC-Slave](E3DC-Slave/README.md).

### Web-Update startet nicht? Einmaliger Rettungsweg

Normalerweise genügt **System Update** in der Weboberfläche. Bricht ein alter
oder beschädigter Web-Launcher bereits vor dem eigentlichen Update ab, lade den
aktuellen Bootstrap auf dem Raspberry Pi herunter und starte genau diese Datei:

```bash
curl -q -fsS --proto '=https' --tlsv1.2 \
  -o ./e3dc-update-bootstrap \
  https://raw.githubusercontent.com/A9xxx/Install-E3DC-Control/main/e3dc-update-bootstrap &&
sudo /bin/sh ./e3dc-update-bootstrap
```

Der Auftrag erkennt Installationsordner und Benutzer aus dem laufenden System,
erstellt vor dem Dateiaustausch ein Backup und arbeitet im Hintergrund weiter.
Die beim Start ausgegebenen Befehle zeigen Status und Protokoll. Die vorhandene
Installation und ihr `.git`-Zustand müssen vorher nicht manuell bereinigt
werden. Bei mehreren gleichrangigen laufenden Instanzen wird keine geraten,
sondern eine eindeutige Auswahl verlangt.

> [!WARNING]
> **⚠️ Achtung: Nutzung auf eigenes Risiko!**
> Diese Software greift aktiv in Energieflüsse, Speicher-, Wallbox-, Wärmepumpen- und Smart-Home-Logik ein. Installation und Betrieb setzen voraus, dass der Nutzer seine Anlage, Netzvorgaben und Leistungsgrenzen fachlich versteht. Ausführlicher Haftungsausschluss siehe unten.

## ✨ Highlights & Features

> **Aktueller Architekturstand:** Die zentrale Konfiguration liegt weiterhin in `data/e3dc_v4.json`. Der Dateiname bleibt aus Kompatibilitätsgründen bestehen. Eine alte `e3dc.config.txt` wird nur noch für Migration und Legacy-Fallbacks importiert. Details stehen in [doc/V4_Konfiguration_und_Regelung.md](doc/V4_Konfiguration_und_Regelung.md).

> **Config-Schutz:** Standardinstallationen speichern `data/e3dc_v4.json` und lokale Config-Backups mit `660` für Install-User und `www-data`, damit WebUI und Dienste weiter automatisch starten, die Datei aber nicht mehr weltlesbar ist. Der normale Config-Download „Einstellungen ohne Zugangsdaten“ enthält keine Zugangsdaten, aber weiterhin IP-Adressen und Gerätekennungen und ist nicht zum Teilen gedacht; der Raw-Download enthält Zugangsdaten und wird nur mit gesetzter Web-PIN und nach Bestätigung angeboten. Im Config-Editor und auf der Wallbox-Seite bleiben Geheimnisfelder leer; leer speichern erhält den Wert, eine neue Eingabe ersetzt ihn und „Wert löschen“ leert ihn ausdrücklich. Der Kompatibilitätsmodus (`664`) ist nur für eigene externe Leser gedacht. Import, Rollback und normales Speichern im Config-Editor prüfen die fertig zusammengeführte JSON-Datei auf höchstens 64 KiB; eine bestandene Rollenprüfung beweist keinen laufenden Regelbetrieb. Für HA-Sicherungen und Ersatzhardware gilt [Rolle und Rollenanker](doc/High_Availability_Dokumentation.md#rolle-und-rollenanker).

> **Bedienansichten:** Config-Editor und Wallbox-Seite unterscheiden zwischen einfacher Ansicht für Einrichtung und täglichen Betrieb sowie erweiterter Ansicht für alle Detailparameter. Die Logik und Abgrenzung sind in [doc/Frontend_Ansichten.md](doc/Frontend_Ansichten.md) dokumentiert.

> **Neu in 5.6.8a:** Bei ausgeschalteter Speicherregelung laden Wallboxen wieder aus PV-Überschuss, statt mit „Angehalten: Messwerte fehlen“ stehen zu bleiben. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.8:** Klimasteuerung für Toshiba (experimentell, ab Werk aus), fünf Matter-Signale für Automationen statt der bisherigen drei Steckdosen, Systemfunktionen der Weboberfläche unter Ubuntu 26.04, Mindestlaufzeit der Wärmepumpe auch bei niedrigem Akkustand, richtiger Ladestand nach einem Fahrzeugwechsel an der openWB sowie Verbraucherreihenfolge im laufenden Betrieb in der neuen Speicherregelung (experimentell). Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.7:** Push-Benachrichtigungen bleiben nach Updates und Neustarts erhalten, E3DC-Wallbox startet nach einem verspätet bestätigten Stopp wieder, weniger wirkungslose Felder im Config-Editor, berichtigte Anleitungen sowie Verbesserungen der neuen Speicherregelung (experimentell) nach Wolken, bei großen Speichern und beim Pre-Dump. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.6:** Verlässliches Ausschalten der Wallbox und bessere Ladepläne, Web-PIN für alle Anlagendaten bei Zugriff von außen, Ladekurve ohne Zwischenziele behält ihren Verlauf, Akkuplatz, Heizstab und Warmwasser für negative Börsenpreise (experimentell, ab Werk aus), eigener Außentemperaturfühler, Anzeige für OVUM-Wärmepumpe und E3DC-Farm sowie viele Verbesserungen der neuen Speicherregelung (experimentell). Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.5:** Börsenpreise des Folgetags aus Energy-Charts, wenn SMARD sie verspätet veröffentlicht, übersichtlichere PV-Einstellungen mit Solcast-Anleitung in der Hilfe, Gesamtleistung der PV-Anlage aus der Flächentabelle für Auswertungen und Speicherplan, Netzfrequenz im Anlagenbild und offene Ladegrenze im Markthalten der neuen Speicherregelung (experimentell). Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.4a:** Der Config-Editor nennt beim Speichern das Feld mit unzulässigem Wert und öffnet dessen Bereich; kWp-Werte der PV-Aufteilung sind mit beliebigen Nachkommastellen möglich. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.4:** Marktplanung der Direktvermarktung mit Ladezeitpunkt nach Preis und 12 Stunden Vorlauf, SoC-Prognose mit gemeinsamem Ablauf für Halten und Nachladen, Verlaufsdiagramme nach der 5-Minuten-Regel der Tageswerte, Schalter des Anlagenbilds unter „System › Oberfläche“ und neue Speicherregelung testweise auch bei Direktvermarktung (Standard aus). Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.3:** Kürzerer Installer mit Verbindungsprüfung, Lastspitzenkappung an der Wallbox in der Regelung, Heizstab mit Wolkenpuffer, Wegfall des Schalters der gemeinsamen Wärmeplanung, neue Speicherregelung zum Einschalten (experimentell) und Anlagenbild mit Phasenrichtung und Außentemperatur. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.2:** Negativpreis-Laden im Marktpfad, ruhiges Anheben am Hausanschluss, Tariffenster-Heizen ab Fensterbeginn, PV-Start für Wärmepumpen mit direktem Startbefehl (etwa iDM), Config-Editor nach Bereichen, Zielladen-Plan der openWB in der Prognose und Anlagenbild des Energieflusses (beide experimentell). Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.1:** Wallboxleistung nur aus einer frischen Messung der Box, Phasenschutz bei einer Box, die der Absenkung nicht folgt, sichere Start- und Stoppflanken der E3DC-Wallbox, Tariffenster-Heizen bei ladendem oder gehaltenem Akku, gelernte Netzladeleistung über Neustarts, verlängerbare Schneemeldung. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.6.0:** Hausanschluss ohne Leistungsfaktor-Zuschlag, Wallboxen sinken auf den Mindeststrom statt zu stoppen, ein volles Auto begrenzt die zweite Wallbox nicht mehr, Schneeschalter je Dachfläche mit automatischem Ende, nächtliches Training der Verbrauchsprognose, Netzladen bei Börsentarifen zum günstigsten Preis im Fenster, Preisbewertung heißt jetzt Börsenpreis-Index, Meldung bei Kontaktverlust im HA-Zweitsystem. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.9:** Web-PIN für den Zugriff von außen, Dashboard im Heimnetz ohne Anmeldung, einfacherer PV-Start der Wallbox, Start der E3DC-Wallbox mit Netzfreigabe ohne Phasenangabe, Netzladen mit Puffer und Pause auch auf langsameren Geräten, Suche in Einstellungen und Dokumentation, Einrichtungsstand, Marktpfad-Schalter mit Zustandszeile. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.8:** Gemeinsamer Anschlussrahmen für Akku-Netzladen und Fahrzeuge, Markt-Netzladen mit Puffer und spätem Hauptblock, Wallbox-Haltezone über der Akku-Untergrenze, Pre-Dump in die Wallbox, Rücknahme bei Wärmepumpen-Automatik-Aus, PV-Prognose nach Erzeugungsstunden, Lücken statt Nullwerten bei fehlenden Messwerten, geschützte Geheimnisfelder und Hinweis zum Domainzugriff ohne Web-PIN. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.7:** Hausabsicherung aus dem E3DC-Systemwert, „Sofort bis Preislimit“ ohne Ladeplan, Pause an der leeren Box bleibt bis „Fortsetzen“, wählbare Betriebsart für „Beobachten“ an E3DC-Wallboxen, Netzladeplanung mit bekannten Preisen, Prognose bei Quellenausfall, korrigierte Dimplex-Temperaturen, Anleitung zum Hardwareumzug. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.6:** Gemeinsamer Wallbox-Regelkern (Start nach 60 s, Stopp nach drei Minuten Unterdeckung, Abstieg auf eine Phase nach 60 s, Wolken-Kontingent über die ganze Ladeepisode), Hausanschluss je Phase aus den Phasenwerten des E3DC-Leistungsmessers, sofortiger und neustartfester Stopp bei Pause, Not-Aus und Ladepunktsperre, Vorrang für Netzladen im Marktfenster, Tarifvorschau mit Kostenvergleich, Wärmepumpen-PV-Boost ohne pauschale 24-Stunden-Sperre, Messwallbox per MQTT, WebSocket-Dienst entfernt. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.5c:** Sicherheitsupdate: Docker-Image mit PHP 8.2.35 (CVE-2026-109618 und CVE-2026-109619 geschlossen) und auf den Stand von 5.5.5b festgelegten Python-Bibliotheken; bei Installationen ohne Docker schließt ein Systemupdate die Lücken.

> **Neu in 5.5.5b:** Wärmepumpe und Heizstab ohne neue Freigaben bei unbekanntem Ladezustand des Hausakkus (laufende Wärmepumpe behält ihre Mindestlaufzeit), Modellauswahl für die E3/DC Multi Connect II mit Phasenumschaltung allein durch die Wallbox, neutrale Standortvorgabe für die PV-Prognose mit beratendem Hinweis.

> **Neu in 5.5.5a:** Korrekturupdate „Hardwareschutz“: feine Wallbox-Stromstufen bleiben erhalten, bestätigte Stromanhebung ohne 2-A-Treppe, gedeckter einphasiger Wiederanlauf, kein Start-Stopp-Flattern mehr bei der experimentellen zentralen PV-Aufteilung, native E3DC-Wallbox mit wirksamem Schutzstopp, neustartfester Phasenwechsel-Sperre und Sitzungsenergie aus der Ladeleistung, Haltefrist und Inselvorrang im Speicherregler, automatische Wärmepumpen-Starts beachten fremde Sperren. Keine neuen Einstellungen.

> **Neu in 5.5.5:** Lastprognose aus dem Verlauf mit gemessener Außentemperatur, Verbraucherpriorität auch beim Start, Wallbox-Statusproben bis 30 Sekunden frisch, Speicher ohne Bremse bei fehlenden Wallboxdaten, Wärmepumpen-Zusatzfreigaben ab „Min SoC“, MQTT-Wärmepumpe (nur Anzeige), zwei Klima-Messpunkte, openWB mit Benutzerkonto, experimentelle zentrale PV-Aufteilung und Notstrom-Vorhaltung (beide Standard aus). Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.4:** Installationszentrale mit Modul-Installation per Klick, Startknopf ohne Moduswechsel, Stop an der openWB gilt, openWB-Pro-Bereitschaft nur mit Budget, gehaltener Wärmepumpen-PV-Boost, globales „Automatik aus“ auch für den Heizstab, Lade-/Entladegrenzen an den Gerätegrenzen, freies Laden unterhalb der Korridor-Untergrenze, Hausverbrauch der Tagesstatistik aus der Energiebilanz, experimentelle Kostenhistorie (Standard aus), Korrekturen für 32-Bit-Systeme und die Web-PIN-Sperrseite. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.3c:** Der Energy Manager lässt sich bei einer Neuinstallation wieder einrichten. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.3:** Korrigierte Zeitbasis der E3/DC-Historie und Tagesbilanz je Kalendertag, behobene Stiebel-ISG-Startfreigabe, Vorrang der Lastspitzenkappung vor dem Tarif-Halt, experimentelles Tariffenster-Heizen (Standard Aus), Wärmepumpen-Vorschau mit Pumpensignalen und Hover-Texte im ganzen Config-Editor. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.0a:** Sicherheitskorrektur der Web-PIN. Die Sperre nach Fehlversuchen gilt auch für den API-Zugriff per Header (`X-API-PIN`), hängt nur noch von der Client-Adresse ab (IPv4-Adresse bzw. IPv6-/64-Netz) und zählt Fehlversuche auch bei parallelen Anfragen vollständig. `CF-Connecting-IP` wird nur bei einem lokal angebundenen Tunnel berücksichtigt. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.5.0:** Startfenster, messbasierter einphasiger Stromdeckel und Phasenhochschaltung an der openWB Pro, Akku-Wh-Konto für die Wallbox-Stützung in `PV-Kurve ruhig`, zeitgerichtetes Netzladen des Speichers mit Ladeprofil, saisonaler Luxtronik-PV-Boost und Warmwasser sofort als Nutzerbefehl, Bluelink-Anmeldung mit Benutzer und Passwort, Zusatzwechselrichter per Modbus TCP, je Datei komprimierte Backups und Docker-Update per Watchtower-Signal. Einzelheiten und Betriebsgrenzen stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.4.6d:** Eigene Compose-Dateien und Bind-Mounts, korrigiertes manuelles Speicherladen und zeitgerichtete Halteplanung, verständlichere Konfiguration sowie verbesserte Luxtronik-PV- und Warmwasserregelung. Einzelheiten und Betriebsgrenzen stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.4.5d:** Docker startet wieder mit bestehenden Datenvolumes im Standardschutzmodus `2770`. Startprüfung und Rechteverwaltung berücksichtigen denselben konfigurierten Datenschutzmodus. Die Korrektur gilt auch ohne Wallbox; unsichere Dateizustände bleiben gesperrt. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.4.5c:** Kleine Öffnungen der DC-first-Speicherladegrenze werden gesammelt; kleinere verbindliche Grenzen greifen weiterhin ohne zusätzliche Wartefrist. Die native E3/DC-Wallbox übernimmt JSON-Zugangsdaten vollständig und verwendet angemeldete Verbindungen erneut. Web-Update und Systemreparatur lesen den Status nach Verbindungsstörungen weiter und können denselben Auftrag nach dem Neuladen wiederfinden. Nach dem Update bitte die Seite neu laden. Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.4.5b:** Das Wartungsupdate verbessert die zeitliche Wallbox-Leistungsbilanz, die Phasenberechnung und den Fahrzeug-Ladestand aus openWB Pro oder passender Cloudquelle. Die Speicher- und DV-Vorschau trennt Wetterpotenzial, betriebliche PV-Annahme, gewählte Fenster und tatsächliche Ausführung. Reservefreigabe sowie PV- und Regelruhe-Diagnose werden nachvollziehbarer; Schutzgrenzen bleiben erhalten. Die bestehenden Update- und Docker-Reparaturen aus 5.4.5a sind weiterhin enthalten. Alle Einzelheiten und Modellgrenzen stehen in den [Release Notes](RELEASE_NOTES.md).

> **Neu in 5.4.5:** Die zentrale Wallbox-Regelung verteilt belegte Wattbudgets je Ladepunkt, führt Netzdefizit gruppenweit genau einmal und lässt Treiber nur noch den finalen Auftrag in das jeweilige Geräteprotokoll übersetzen. Schnelles Hochregeln, kontrolliertes Herunterregeln, Phasenwechsel und Stopp bleiben an frische Messwerte und die physische Kaskade gebunden. Das Dashboard zeigt keine alte Wallboxleistung künstlich weiter; WB1 und WB2 fließen getrennt in die Tagesstatistik ein. PV-Prognose, Speicher-SoC und die rein lesenden Luxtronik-Warmwasserstufen bleiben sichtbar. Eine reine Rechtereparatur arbeitet ohne Backup oder Dienstneustart, während Stable-Reparaturen lokale Inhaltsabweichungen vor dem Überschreiben genau benennen. Alle Einzelheiten stehen in den [Release Notes](RELEASE_NOTES.md).

### 📊 Modernes Live-Dashboard & Statistik
* **Echtzeit-Energiefluss:** Animierte Darstellung aller Energieflüsse (Haus, PV, Netz, Batterie, Wallbox, Wärmepumpe). Nodes können je Ansicht verschoben, farblich angepasst und per Standardlayout zurückgesetzt werden.
* **Smart-Home Visualisierung:** Automatische Einblendung eines Heizstabs (sofern konfiguriert) und eines pulsierenden, roten Warn-Banners bei einem E3DC-Notstrom-Einsatz.
* **Tagesstatistik:** Hochpräzise Echtzeit-Berechnung von **Autarkie** und **Eigenverbrauch** sowie detaillierte Aufschlüsselung der Energieverteilung in kWh und Prozent.
* **CO₂-Fußabdruck & Gamification:** Ein animierter CO₂-Baum wächst mit dem Autarkiegrad – vom Setzling 🌱 zum vollen Wald 🌲🌳🌲. Zeigt die täglich eingesparten kg CO₂ basierend auf dem deutschen Strommix (0,38 kg/kWh) an.
* **Energie-Quellen (Mix):** Ein interaktives Doughnut-Chart mit klickbarer Legende (PV, Einspeisung, Bezug, Batterie laden/entladen) und farbcodierten Energiebilanz-Badges auf dem Smartphone.
* **Langzeit-Archiv (SQLite):** Betrachte interaktive Balkendiagramme für die Bilanzen der letzten Tage, Monate oder Jahre inkl. Stromkosten-Mittelwert. Ein administrativer **Statistik-Editor** erlaubt zudem die rasche Korrektur von Messfehlern direkt in der Datenbank.
* **Aufgeräumtes Design:** Ein globales Auge-Icon in der Kopfleiste erlaubt es dir, detaillierte technische Parameter in Echtzeit aus dem Dashboard auszublenden, um eine wunderschön puristische und ablenkungsfreie Oberfläche zu schaffen.
* **Responsive & PWA:** Vollständig optimiert für Desktop und Mobile (Dark/Light Mode). Dank PWA-Support wie eine native App installierbar. Inklusive optionalem **PIN-Schutz**.
* **🧭 Batterie-Diagnostik (Vitals):** Ein dediziertes Batterie-Gesundheits-Dashboard zeigt SOH, Ladezyklen, Zelltemperaturen (Min/Max) und den Zell-Drift (Spannungs-Spread in mV) pro Pack in Echtzeit an. Basiert auf dem Open-Source-Projekt [RSCPGui von rxhan](https://github.com/rxhan/RSCPGui) via direktem RSCP-Zugang zum BMS der E3DC.

### ⚡ Smart Charging & Luxtronik Energy Manager
* **Multi-EV Support (Flotten-Management):** Das System unterstützt mehrere Fahrzeuge per Bluelink, MQTT, openWB-SoC oder manueller Vorlage. Auf der Wallbox-Seite werden Fahrzeuge direkt pro Wallbox zugeordnet, damit Akku, Ziel-SoC und Ladeleistung auch bei Wallboxen ohne Fahrzeugerkennung eindeutig passen.
* **Dynamische Ladezeit-Berechnung:** Das Dashboard (und das Backend) berechnet durchgängig anhand der aktuellen Ladeleistung vollautomatisch die geschätzte Restdauer bis zum Erreichen von 100% sowie zum Ziel-SoC.
* **Universal-Wallbox Integration:** Nativer, entkoppelter Python Wallbox Manager mit Dual-WB Support für E3DC, openWB/openWB Pro und go-e. openWB Pro wird direkt über `connect.php` als Aktuator geführt, normale openWB-Software bleibt sauber in Primary-/Secondary-Rollen getrennt. Die sichtbaren Modi sind `Nur beobachten`, `PV-Kurve ruhig`, `Grundladung stabil`, `PV + Akku bis Untergrenze`, `Sofort bis Preislimit` und `Akku bis Abfahrt`; geplantes Netzladen greift in allen aktiven Modi außer `Akku bis Abfahrt` und bleibt bei `Nur beobachten` gesperrt, spontane Marktfreigaben für Wallbox-Netzladen benötigen dagegen `Sofort bis Preislimit`. Im Beobachten-Modus kann der Storage Manager optional nur den Hausspeicher bis zur Untergrenze führen, ohne Wallbox-Befehle zu senden. An der openWB Pro hält ein Startfenster das erste Stromangebot über kurze Budget-Einbrüche hinweg stabil, ein messbasierter einphasiger Stromdeckel gibt mehr als 20 A erst nach dem Software-Nachweis der Phasenzuordnung frei, und geplante Ladefenster mit fester Startuhrzeit können täglich wiederholt werden. Details: [Native Wallbox](doc/Native_Wallbox.md).
* **V2H/V2G-Vorbereitung (read-only):** Bidirektionale Wallboxleistung und gemeldete Fähigkeitsdaten werden erkannt und angezeigt. Eine aktive V2H-/V2G-Steuerung oder SoC-Abschaltung ist derzeit nicht freigegeben. Details: [V2H/V2G-Status](doc/V2x_Dokumentation.md).
* **Intelligenter SoC- und Reichweiten-Sync:** Verzichtest du auf eine direkte Fahrzeuganbindung, kann der **SoC des Fahrzeugs am Dashboard manuell übermittelt werden**. Das System rechnet (interpoliert) ab dann vollautomatisch im Hintergrund die eingeladene Energie ein. Eine aktuell von openWB gemeldete Gesamtreichweite hat Vorrang; nur wenn dieser Wert fehlt, veraltet oder nicht zur aktuellen Fahrzeugidentität passt, berechnet E3DC-Control die Restreichweite aus Akku-Kapazität und hinterlegtem Verbrauch.
* **Universal Wärmepumpen-Integration:** Native Anbindung für **Luxtronik** (WebSocket), **IDM-Wärmepumpen** (Modbus-TCP) und **Stiebel Eltron ISG/WPM** (Live-Daten und optionaler experimenteller SG-Ready-Ausgang). IDM kann mit PV-Überschuss und konfigurierbarer Leistungsobergrenze ruhig als Grundlast laufen; Stiebel liefert Livewerte und nutzt optional einen externen Shelly-Leistungsmesser für die elektrische Live-Leistung in Dashboard/R5. SG-Ready per WLAN-Shelly bleibt als robuste Freigabe für andere Marken verfügbar. Details: [Stiebel-Eltron-ISG-Dokumentation](doc/Stiebel_Eltron_ISG.md).
* **Storage Simulator & adaptive Ladekurve:** Die Anlage plant vollautomatisch voraus. Wetterprognosen, saisonaler Nachtverbrauch, Strompreise und optionales Mittagsziel erzeugen eine geglättete Soll-SoC-Kurve. Der Storage Manager führt die Kurve weich über `iFc`, Kontroll-SoC und gedämpften Aufholbedarf; [Pre-Dump](doc/Pre_Dump.md) schafft vor Kurvenstart Platz gegen Abregelung. Die Abregelreserve hält an passenden Hochleistungs-/Cloud-Edge-Tagen Speicherplatz für PV-Spitzen frei, ohne echten Netz-/WR-Abregeldruck zu blockieren. Der optionale [Unwetterwächter](doc/Unwetterwaechter.md) kann DWD-Warnungen als Kurvenanker oder Nachtreserve berücksichtigen; Speicher-Netzladen und Speicher-Halten im normalen Marktpfad bleiben getrennte, standardmäßig ausgeschaltete Opt-ins und werden beim Ausführen erneut gegen die aktuelle Freigabe geprüft. Zusätzlich blockiert `PV-autark zuerst` den normalen Marktpfad, wenn Speicher plus erwartete PV den restlichen Horizont decken; fällt der SOC unter die Low-SOC-Schwelle, darf ein bewusst freigegebener Speicherpfad wieder wirtschaftlich prüfen. Live-PV und Netzexport haben beim normalen Markt-Netzladen Ausführungsvorrang: dann wartet der Marktpfad in AUTO, statt GRID vorzuziehen.
* **Dynamische Preisquellen:** SMARD bleibt die Standardquelle für Börsenstrompreise. Optional kann ein ENTSO-E-Token als 15-Minuten-Fallback hinterlegt werden; danach bleibt aWATTar der grobe Stundenfallback. Fehlen ab 14 Uhr nur die Preise für den nächsten Tag, ergänzt E3DC-Control sie ohne Token aus Energy-Charts (DE-LU). Einzelheiten zu den Quellen stehen in der Hilfe der Weboberfläche, zur Nutzung der Preise in der [Börsenpreis-Optimierung](doc/Boersenpreis_Optimierung.md).
* **E3/DC-PV-Ladebegrenzung:** Kurvenladung und DV-PV-Speichern können optional auf die frisch ermittelte E3/DC-PV-Leistung begrenzt werden. E3/DC bleibt dabei in AUTO, die Hausversorgung darf jederzeit entladen und zusätzliche AC-PV erhöht den flüchtigen Laderahmen nicht; nur bei gefährdetem Ladeziel darf der Speicher auch aus zusätzlicher AC-PV laden. Bei fehlendem gültigem PV-Split werden diese PV-basierten Ladepfade sicher auf 0 W begrenzt; Preis- und ausdrücklich freigegebenes Netzladen bleiben eigenständig.
* **Optionale AC-Speicherroute:** Energie eines zusätzlichen AC-Wechselrichters kann getrennt für Reserve oder wirtschaftliches Speichern freigegeben werden. Standard ist `Aus`; E3/DC-DC bleibt vorrangig, Netzladen wird nicht freigegeben und fehlende Topologie- oder Unterdeckungsnachweise sperren den Pfad.
* **Peak Shaving am Netzbezug:** Die optionale Lastspitzenbegrenzung schützt feste Zähler-Viertelstunden mit Sicherheitsabstand, Leistungs- und SoC-Hysterese, Messlückenkontrolle und einem Speicherpuffer oberhalb der Notstromreserve. Eine Netz-Nachladung dieses Puffers benötigt eine eigene ausdrückliche Freigabe.
* **PV-Prognosediagnose:** Ein standardmäßig ausgeschalteter, rein lesender Diagnosedienst kann E3/DC-DC-Prognosen mit abgeschlossenen nativen 15-Minuten-Historienslots vergleichen. Die Werte bleiben Diagnose, wirken weder auf Modelle noch Regelung zurück und liegen privat außerhalb des Webverzeichnisses. PV-Flächen, Wechselrichtergruppen und Provider-Bindungen werden als versionierter Topologievertrag verwaltet. Details: [PV-Prognose](doc/PV_Prognose_Berechnung.md).
* **Geplante Lastfenster:** Große, nicht direkt steuerbare Verbraucher können als enges Zeitfenster mit statischer Leistung hinterlegt werden. Der Simulator berücksichtigt die Last in der Prognose, der Manager schützt den Speicher aber erst, wenn die Last im Fenster plausibel sichtbar ist. Details: [Geplante Lastfenster](doc/Geplante_Lastfenster.md).

### 🚀 Maximale Performance & SD-Karten-Schutz
* **RAM-Disk für hochfrequente Laufzeitdaten:** Live-Werte und häufig wechselnde Energie-, Fahrzeug- und Wallboxzustände werden im Arbeitsspeicher gehalten. Dauerhafte Wiederanlaufstände entstehen nur bei fachlichen Änderungen, sicherheitsrelevanten Übergängen und zusätzlich höchstens alle zwei Minuten; das senkt die Schreibzugriffe auf SD-Karten deutlich. Bare-Metal-Dienste und Docker starten nur mit einem exakt gemounteten `tmpfs`; Diagnose und Reparatur beschreibt der [RAM-Disk-Betriebsvertrag](doc/RAM-Disk_Betrieb.md).
* **Native Python Live-API:** Der RSCP-Live-Dienst schreibt atomare JSON-Werte direkt in die RAM-Disk. Ungültige Werte wie `NaN` werden abgefangen, damit Dashboard, Historie und MQTT-Hub stabil weiterlaufen.
* **Ein Live-Snapshot für interne Verbraucher:** MQTT, Matter und Watchdog lesen den validierten RAM-Zustand direkt, statt fortlaufend Apache und PHP mit vollständigen Liveabfragen zu beschäftigen.
* **Begrenzte Persistenz:** Maschinenlesbare Formate ersetzen keine Aufbewahrungsgrenze. Produktlogs, Historien und Docker-Engine-Logs werden deshalb getrennt rotiert beziehungsweise begrenzt. Der automatisch verwaltete Zielbestand beträgt maximal drei Update-Backup-Familien und separat maximal drei Web-Installer-Sicherungen. Schutzbindungen dürfen diese Zielgrenzen vorübergehend überschreiten; fremde oder nicht verifizierbare Bestände werden niemals erzwungen gelöscht.
* **Klassisches und modernes Frontend:** Beide Dashboard-Layouts bleiben produktiv auswählbar und unterstützen die Detailstufen kompakt, normal und detailreich.
* **Frontend-Optimierung:** Statische Assets (JavaScript) werden automatisch komprimiert (minifiziert) und mit Cache-Busting-Mechanismen ausgeliefert, um die Ladezeiten des Dashboards zu minimieren.

### 🏠 Smart Home Integration
* **Apple Home / Google Home (lokale Matter Bridge, nicht zertifiziert):** Fünf Kontaktsensoren melden als Ein/Aus-Signale Überschuss, günstigen Strom, vollen Hausakku, Autoladung und Sonne (experimentell, nur lesend). Passcode und Discriminator werden installationsindividuell erzeugt, Kopplungsschlüssel bleiben privat im persistenten Matter-Storage, und bestehende Fabrics werden bei einem Update nicht gelöscht. Befehle aus Matter werden nicht an die Anlage weitergegeben. Details: [Matter Bridge](doc/Smart_Home_Matter.md).
* **Web-Push Benachrichtigungen:** Native Push-Nachrichten für Alarme (Notstrom, HA-Failover) und dynamische Statusmeldungen (Ziel-SoC erreicht, Erinnerungen) direkt auf das Smartphone; dafür ist keine Messenger-Integration erforderlich.
* **E3DC MQTT Hub (Auto-Discovery):** Das System pusht vollautomatisch alle Live-Werte (PV, Netz, WP, Wallbox, Strompreis) an deinen MQTT-Broker. Direkte evcc/openWB-Leistungstopics wie `evcc/loadpoints/1/chargePower` können ohne Home Assistant als reale Wallboxleistung eingebunden werden.
* **Entkoppelte Architektur:** Dedizierte Dienste lesen und schreiben JSON-Daten hocheffizient über die RAM-Disk und halten Netzwerk-, Web- und Regelungslogik voneinander getrennt.

### 🛡️ System-Stabilität & Watchdog
* **High Availability Cluster (HA):** Unterstützung für einen zweiten Raspberry Pi als Ausfall-Backup (Aktiv/Passiv) mit überwachten Heartbeats, Konfigurationsabgleich und kontrolliertem Rollenwechsel. Umschaltzeit und Wiederanlauf hängen von Installation und Dienstzustand ab.
  * **Langzeit-Sync:** Die gesamte Ladehistorie und SQLite-Datenbank wird in Echtzeit redundant auf dem Slave gespiegelt.
* **Shadow-Vergleichs-/Testinstanz:** Eine optionale zweite Instanz liest über einen eigenen Peer-Token ausschließlich positiv typisierte Betriebsprojektionen der aktiven Anlage und berechnet lokale Vergleichsentscheidungen. Fehlende, veraltete oder unvollständige Pflichtdaten halten die betroffene Auswertung pausiert. Sie erhält keine Anlagenzugangsdaten, sendet keine Hardwarebefehle und übernimmt niemals per Failover. Details: [Shadow-System](doc/Shadow_System_Konzept.md).
* **Systemd-Dienste:** Alle Kernmodule (`e3dc-live`, Storage Manager, Storage Simulator, Wallbox Manager, MQTT-Hub und optionale Verbraucher) laufen als robuste Hintergrunddienste mit Auto-Restart-Fähigkeit.
* **Piguard Watchdog:** Überwacht das Netzwerk, den SD-Karten-Speicher und Dateihänger. Startet bei Bedarf einzelne Dienste (oder den Raspberry Pi) intelligent neu.
* **Telegram-Benachrichtigungen:** Erhalte tägliche Statusberichte (Uptime, Temperatur), Tagesstatistiken zur Energieverteilung sowie einen detaillierten Wochenrückblick direkt auf dein Smartphone. Komfortabel über das Web-UI ohne lästige Cronjobs konfigurierbar.
* **Betriebswartung:** Log-Rotation sowie ein Zielbestand von maximal drei verifizierten Update-Backup-Familien und separat maximal drei Web-Installer-Sicherungen reduzieren den Speicherbedarf. Aktive Schutzbindungen können den Zielbestand vorübergehend überschreiten. Die reine Rechtereparatur korrigiert nur Besitzer, Gruppe und Modus bekannter Pfade; sie erstellt kein Backup, ersetzt keine Inhalte und startet keine Dienste. Systemzustand und freier Speicher bleiben zu überwachen.

### 🔄 Auto-Update & Rollback
* **Ein gemeinsamer Updateauftrag:** Web-Dashboard, Konsole und Installer-Menü starten denselben root-eigenen Hintergrundjob. Direkter Ziel-Updater und Installationszentrale verwenden `/run/lock/e3dc-control/update.lock`; sichere root-eigene Altmodi `0755`/`0644` werden vor jeder Mutation auf `0700`/`0600` normalisiert. Ein unsicherer Knoten bricht vor Produkt- und Dienständerungen kontrolliert ab, ein belegter Lock fordert zum Warten auf. Die automatische Updateprüfung (Config-Editor „Update-Hinweis“, `check_updates`) verwendet dieselbe Stable-Quelle und zeigt einen neuen Stand nur an; sie startet ihn nicht. Das **Auto-Update** (`auto_update_enable` mit `auto_update_time`) im Config-Editor führt ein gefundenes Update täglich zur eingestellten Uhrzeit aus: auf Bare Metal startet es denselben root-eigenen Hintergrundjob, in Docker gibt es dem Watchtower-Dienst das Signal für Pull und Neuerstellung (siehe unten „GHCR-Updates einspielen“). Auf Bare Metal wertet der Benachrichtigungsdienst (`e3dc-notifier`) diese Uhrzeit aus, unabhängig von einer Wärmepumpe. Er startet das Update nur, wenn der veröffentlichte Release neuer ist als die installierte Version, und höchstens einmal am Tag. Ist Auto-Update aus und die Push-Meldung „Updates“ an, meldet er jede neue Version einmal. Lokales Git ist keine Updateautorität; der Ziel-Updater vergleicht die tatsächlich betriebenen Produktinhalte jedoch rein lesend mit dem veröffentlichten Altstand. Würden lokale Änderungen überschrieben oder freigegebene Altdateien gelöscht, nennt er die genaue Liste und verlangt eine daran gebundene Bestätigung. Danach erstellt er das Backup, ersetzt den Programmstand und prüft den Wiederanlauf.
* **Ein-Datei-Bootstrap für Altinstallationen:** `e3dc-update-bootstrap` wird an einen beliebigen Ort auf den Raspberry Pi kopiert und mit `sudo /bin/sh ./e3dc-update-bootstrap` gestartet. Der veröffentlichte Updatepfad ermittelt Installationsordner, Installationsbenutzer und Rolle selbst, arbeitet als systemd-Auftrag im Hintergrund und führt den vorhandenen Alt-Updater nicht aus. Der genaue Ablauf und die verbleibenden echten Stop-Gründe stehen in [doc/Update.md](doc/Update.md).
* **Optionale Updateprüfung:** Das System kann nachts nach einem freigegebenen Stable-Stand suchen und ihn im Dashboard anzeigen.
* **Umgebungsgebundener Rückfall:** Docker kann über den Host-Helfer auf das in `UPDATE_POLICY.json` exakt gebundene Root-Image `v5.3.2b` zurückgesetzt werden; zwischen Runtime-Images, etwa von 5.5.0 zurück auf 5.4.6d, wird auf dem Host per `E3DC_IMAGE_TAG` gewechselt ([Rollback](doc/Rollback.md)). Bare-Metal-Installationen bieten für den Altstand `v5.3.2b` keinen Programm-Rückfall an; verifizierte Datei-Backups bleiben wiederherstellbar.

## 💬 Community & Support

Besuche unseren offiziellen Support-Thread im Photovoltaikforum für Fragen, Feedback und Updates:
👉 **[E3DC-Control (Native Python): KI-Prognose, dynamische Stromtarife & Wallbox-Steuerung](https://www.photovoltaikforum.com/thread/259876-e3dc-control-native-python-ki-prognose-dynamische-stromtarife-wallbox-steuerung/)**

---

## Haftungsausschluss (Disclaimer)

Die Software wird ohne Gewähr für Fehlerfreiheit, Verfügbarkeit, Wirtschaftlichkeit oder Eignung für einen bestimmten Zweck bereitgestellt. Soweit gesetzlich zulässig, übernehmen die Autoren und Beitragenden keine Haftung für direkte oder indirekte Schäden, Fehlsteuerungen, Energieverluste, Netzbezug, entgangene Einspeisevergütung, Hardwareverschleiß, Datenverlust oder Folgekosten, die durch Nutzung, Fehlkonfiguration, Updates oder Ausfall der Software entstehen. Sicherheitsrelevante Einstellungen des Herstellers, Elektroinstallation, Netzbetreiber-Vorgaben und gesetzliche Anforderungen haben immer Vorrang.

---

## Herkunft & Lizenz

E3DC-Control ist eine eigenständige Python-Implementierung. Die robuste Regelbasis ist fachlich vom C++-Projekt von Eberhard Mayer inspiriert und wurde mit dessen Zustimmung als Grundlage verstanden und eigenständig neu implementiert. Details stehen in [NOTICE.md](NOTICE.md).

Dieses Projekt steht unter der **GNU Affero General Public License v3.0 oder später (AGPL-3.0-or-later)**. Private Nutzung, Anpassung und Community-Weiterentwicklung sind ausdrücklich willkommen.

Wer das Projekt, abgeleitete Versionen oder darauf basierende Dienste öffentlich bereitstellt, verteilt oder kommerziell nutzt, muss die Bedingungen der AGPL einhalten und den vollständigen zugehörigen Quellcode offenlegen. Kommerzielle Sonderlizenzen oder Integrationen außerhalb der AGPL sind nur nach vorheriger schriftlicher Zustimmung möglich.

---

## 💻 Systemvoraussetzungen

E3DC-Control ist ein ressourcenschonendes System zur Steuerung und Optimierung des Energiemanagements. Es läuft auf klassischen Raspberry-Pi-Systemen ebenso wie in virtuellen Umgebungen wie Proxmox, Docker, ESXi oder auf kleinen Intel-/AMD-Hosts.

Für die klassische Installation ist **Python 3.10 oder neuer** erforderlich, etwa mit **Raspberry Pi OS Bookworm oder neuer**; ein **64-Bit-Betriebssystem** wird empfohlen. Ältere Systeme (Bullseye und älter) vor der Installation neu aufsetzen.

### Hardware-Anforderungen

Die folgenden Werte sind Richtwerte für einen stabilen Dauerbetrieb:

| Komponente | Minimal, z.B. Raspberry Pi 3 | Empfohlen, z.B. Raspberry Pi 4 / 5 |
| :--- | :--- | :--- |
| **CPU** | 1 bis 2 Cores | 2 Cores |
| **Arbeitsspeicher** | 1 GB RAM | 2 GB RAM |
| **Swap-Speicher** | mindestens 512 MB | 1 GB |
| **Speicherplatz** | 8 GB freier Speicher | 16 GB oder mehr |

Raspberry Pi Zero, Zero W und Zero 2 W haben nur 512 MB Arbeitsspeicher und liegen damit unter dem Minimum. Der Installer weist bei zu wenig Arbeitsspeicher darauf hin und fährt nach der Bestätigung fort.

> **Hinweis zu Speicherplatz und RAM-Disk:** Eine normale Installation kann inklusive Paketen, Webdateien, Python-Umgebung, Logs, Diagnose- und Backupdaten bereits mehr als 4 GB belegen. Unter 8 GB freiem Speicher wird der Betrieb schnell eng. Werden temporäre Daten und Logfiles in einer RAM-Disk gehalten, schont das SD-Karten und SSDs, belegt aber direkt physischen Arbeitsspeicher. Für RAM-Disk, Docker, ML-Prognose oder größere Diagnosepakete sind 2 GB RAM dringend empfohlen.
>
> **Docker benötigt ein 64-Bit-System:** Die veröffentlichten Images unterstützen
> ausschließlich `linux/arm64` und `linux/amd64`. `armhf` beziehungsweise
> `linux/arm/v7` wird nicht angeboten. Die Angabe „Raspberry Pi 3“ in der
> Minimalspalte beschreibt daher nur den klassischen Betrieb; für Docker sind
> ein 64-Bit-Betriebssystem und mindestens 2 GB RAM empfohlen.

### Betrieb in virtuellen Umgebungen

**LXC-Container, empfohlen für Proxmox:** LXC teilt sich den Kernel mit dem Host und arbeitet sehr effizient. Für E3DC-Control reichen in der Praxis meist 2 vCores, 1 GB RAM und 512 MB bis 1 GB Swap.

**Virtuelle Maschine, z.B. KVM/ESXi:** Eine VM bringt den Eigenbedarf des Gast-Betriebssystems mit. Plane 2 vCores, 1 bis 2 GB RAM und 1 GB Swap ein.

> **Wichtig:** Ein Betrieb ohne Swap wird in VMs nicht empfohlen. Bei Lastspitzen, etwa während `apt-get`-Updates oder Modulinstallationen, kann der Linux-Kernel sonst Prozesse über den Out-of-Memory-Killer beenden.

---

## Empfohlene E3/DC-Geräteeinstellungen

E3DC-Control ergänzt die Schutz- und Leistungsgrenzen des Hauskraftwerks, ersetzt
sie aber nicht. Für eine eindeutige Regelzuständigkeit gelten folgende
Grundeinstellungen:

| Bereich | Empfehlung | Begründung |
| :--- | :--- | :--- |
| **RSCP-Zugang** | Am E3/DC aktivieren und ein eigenes AES-Passwort setzen (Weg am Display unter [Vor der Installation](#vor-der-installation)); IP, Benutzer und Passwörter anschließend im Config-Editor von E3DC-Control hinterlegen. | Live-Daten, Speicherregelung und Vitals benötigen einen gültigen lokalen RSCP-Zugang. |
| **Wetterbasiertes Laden / Laden nach Wetterprognose im E3/DC** | Ausschalten, wenn E3DC-Control die Speicher-Ladekurve führt. Im reinen Beobachtungsbetrieb darf die E3/DC-Funktion aktiv bleiben. | Andernfalls arbeiten zwei Ladeplaner gegeneinander; das E3/DC kann Batterieladung zurückhalten, obwohl E3DC-Control bereits eine passende Ladeobergrenze vorgibt. |
| **Open-Meteo-/Forecast-Prognose in E3DC-Control** | Aktiv lassen und die Dachflächen korrekt konfigurieren. | Diese Prognose gehört zu E3DC-Control und arbeitet unabhängig von der abgeschalteten E3/DC-Wetterladung weiter. |
| **Notstromreserve** | Die physische Reserve am E3/DC beibehalten und die Untergrenzen in E3DC-Control niemals darunter setzen. | Die Herstellerreserve ist eine harte Schutzgrenze und hat Vorrang vor Preis-, Komfort- und Autarkieoptimierung. |
| **Netz-, Batterie- und Wechselrichtergrenzen** | Hersteller- und Netzbetreibergrenzen nicht abschalten oder erhöhen. | E3DC-Control berücksichtigt diese Grenzen, ersetzt aber weder Geräteschutz noch Elektroplanung. |
| **Weitere Speicher- oder Wallbox-Regler** | Pro Aktor genau einen aktiven Regler verwenden. Alte C++-Dienste, zweite EMS-Regler oder parallele Wallbox-Automationen dürfen nicht gleichzeitig Befehle senden. | Mehrere Entscheider können sich gegenseitig überschreiben und Regelunruhe oder ausbleibende Ladung verursachen. |
| **Systemzeit** | E3/DC- und Host-Zeit einschließlich Zeitzone und NTP korrekt halten. | Preisfenster, Forecast, 15-Minuten-Slots und Historie benötigen eine gemeinsame Zeitbasis. |

E3DC-Control verändert die E3/DC-Wettereinstellung bewusst nicht automatisch.
Wenn das Hauskraftwerk gleichzeitig `Laden gesperrt` und `Warten auf
Sonnenschein` meldet, wird dieses externe Veto diagnostisch angezeigt. Weitere
Details stehen unter [V4-Konfiguration und Regelung](doc/V4_Konfiguration_und_Regelung.md).

---

## Vor der Installation

Diese Schritte sind einmal nötig, bevor die eigentliche Installation beginnt. Wer schon einen Raspberry Pi mit Fernzugriff betreibt, beginnt bei Schritt 3.

### 1. Speicherkarte mit dem Raspberry Pi Imager vorbereiten

1. Das kostenlose Programm [Raspberry Pi Imager](https://www.raspberrypi.com/software/) auf dem PC installieren und starten.
2. Nacheinander das Raspberry-Pi-Modell, als Betriebssystem das aktuelle **Raspberry Pi OS in der 64-Bit-Fassung** und die Speicherkarte wählen.
3. Vor dem Schreiben bietet der Imager an, das System anzupassen. Dort einstellen:
   - einen Gerätenamen (Hostname), etwa `raspberrypi`,
   - Benutzername und Passwort; beides wird gleich zum Verbinden gebraucht,
   - WLAN-Name und WLAN-Passwort, falls der Raspberry Pi nicht per Netzwerkkabel angeschlossen wird,
   - den Fernzugriff per SSH mit Anmeldung per Passwort.

   Die Beschriftungen unterscheiden sich je nach Imager-Version; gemeint sind immer diese Angaben.
4. Die Speicherkarte schreiben lassen, in den Raspberry Pi stecken und ihn einschalten. Der erste Start dauert einige Minuten.

### 2. Vom PC aus verbinden

1. Unter Windows die Eingabeaufforderung öffnen (Windows-Taste drücken, `cmd` eintippen, Enter). Unter macOS und Linux das Programm „Terminal“ öffnen.
2. Diesen Befehl eingeben, dabei `benutzer` durch den Benutzernamen und `raspberrypi` durch den Gerätenamen aus dem Imager ersetzen:

   ```bash
   ssh benutzer@raspberrypi.local
   ```

3. Bei der ersten Verbindung fragt `ssh`, ob du dem Gerät vertraust: `yes` eintippen und mit Enter bestätigen. Danach das Passwort aus dem Imager eingeben; beim Tippen erscheinen keine Zeichen, das ist normal.
4. Findet der PC den Namen nicht, steht die Adresse des Raspberry Pi in der Geräteliste deines Routers. Dann diese Adresse statt `raspberrypi.local` nehmen: `ssh benutzer@<IP-Adresse>`.

Sobald die Verbindung steht, laufen alle eingegebenen Befehle auf dem Raspberry Pi. Hier werden später auch die Befehle der Installation eingefügt.

### 3. RSCP-Passwort und local.user-Passwort am E3DC vergeben

E3DC-Control liest und steuert das Hauskraftwerk über die lokale Schnittstelle RSCP. Dafür braucht es ein eigenes RSCP-Passwort und für die Anmeldung einen Benutzer mit Passwort; beides wird am Display des E3DC vergeben. Der Installer fragt das RSCP-Passwort als „RSCP-Passwort (AES-Passwort)“ ab, der Config-Editor nennt es „RSCP AES-Passwort“. Als Benutzer dient der Gerätebenutzer `local.user`, der sich ohne Zugangsdaten des E3DC-Portals anmeldet; Geräte ohne dieses Feld verwenden stattdessen E-Mail und Passwort des E3DC-Portals. Die Fotos zeigen den Weg an einem Gerät; je nach Modell und Softwarestand kann das Menü abweichen.

1. Auf der Startseite oben links auf **Hauptmenü** tippen.

   ![Kopfzeile der Startseite mit dem Knopf „Hauptmenü“](doc/images/e3dc-display-1-startseite.jpg)

2. **Personalisieren** wählen.

   ![Hauptmenü des E3DC-Displays mit „Personalisieren“ rechts in der zweiten Reihe](doc/images/e3dc-display-2-hauptmenue.jpg)

3. **Benutzerprofil** wählen.

   ![Menü „Personalisieren“ mit „Benutzerprofil“](doc/images/e3dc-display-3-personalisieren.jpg)

4. Die erste Seite zeigt Sprache, Bildschirmanzeigedauer, Bildschirmsperre und **Passwort**. Dieses Passwort gehört zur Bildschirmsperre und ist **nicht** das RSCP-Passwort. Mit dem Pfeil rechts unten auf die zweite Seite blättern.

   ![Benutzerprofil, erste Seite: „Passwort“ gehört zur Bildschirmsperre, der Pfeil rechts unten blättert weiter](doc/images/e3dc-display-4-benutzerprofil-seite1.jpg)

5. Unter **RSCP-Passwort (mind. 6 Zeichen)** ein eigenes Passwort eintragen und **übernehmen** tippen.
6. Auf derselben Seite darunter unter **Benutzerpasswort für den offline RSCP Benutzer (local.user)** ein zweites Passwort eintragen und ebenfalls **übernehmen** tippen.

   ![Benutzerprofil, zweite Seite mit den Feldern „RSCP-Passwort (mind. 6 Zeichen)“ und „Benutzerpasswort für den offline RSCP Benutzer (local.user)“](doc/images/e3dc-display-5-rscp-passwort.jpg)

Stolpersteine beim local.user-Passwort: nur Buchstaben und Ziffern verwenden, keine Punkte oder Sonderzeichen; damit gab es bei anderen Programmen Probleme. Die Bildschirmtastatur beginnt mit Großbuchstaben, deshalb beim Tippen auf Groß- und Kleinschreibung achten. Fehlt das Feld für `local.user`, bleibt es bei E-Mail und Passwort des E3DC-Portals.

Beide Passwörter notieren; der Installer fragt sie im nächsten Schritt ab.

### 4. Was der Installer abfragt

Bei einer neuen Installation fragt der Installer nach der Auswahl **„1 Installation / Update“** die Verbindung zum E3DC ab und zum Schluss, ob die Speicherregelung gleich arbeiten soll:

- IP-Adresse des E3DC (steht in der Geräteliste des Routers),
- E3DC-Benutzer (Vorschlag `local.user` in eckigen Klammern; Enter übernimmt ihn, ohne local.user-Feld die E-Mail des E3DC-Portals eintragen),
- Passwort dazu (das local.user-Passwort aus Schritt 3 bzw. das Passwort des E3DC-Portals),
- RSCP-Passwort (AES-Passwort) aus Schritt 3.

Die beiden Passwörter erscheinen bei der Eingabe nicht auf dem Bildschirm und sind Pflicht; ohne sie meldet sich E3DC-Control nicht am E3DC an. Danach prüft der Installer die Verbindung sofort und meldet, was nicht passt: Der E3DC ist unter der Adresse nicht erreichbar, das RSCP-Passwort passt nicht (die Meldung nennt den Weg am Display aus Schritt 3) oder der E3DC lehnt Benutzer oder Passwort ab (die Meldung nennt beide Wege, `local.user` und Portal). Abgefragt werden dann nur die betroffenen Angaben erneut.

Steht die Verbindung, liest der Installer Anlagenwerte aus dem E3DC und zeigt sie als Vorschlag: nutzbare Speichergröße, Wechselrichterleistung, Einspeisegrenze, installierte PV-Leistung und ob eine E3DC-Wallbox gemeldet ist. Übernommen werden sie nur nach Bestätigung; was der E3DC nicht oder nicht plausibel meldet, bleibt leer. Alle übrigen Einstellungen beginnen mit den Grundwerten. Ohne IP-Adresse geht es ohne Verbindung weiter.

Zum Schluss, vor dem Start der Dienste, fragt der Installer „Speicherregelung gleich einschalten? [J/n]“. Enter übernimmt J: E3DC-Control regelt den Speicher gleich nach dem Start. Mit „n“ beobachtet E3DC-Control den Speicher nur und sendet ihm nichts, bis die Speicherregelung im Browser eingeschaltet wird (Zahnrad, oben der Schalter „Speicherregelung aktiv“); die Abschlussmeldung nennt diesen Weg.

Nach der Installation im Browser oben rechts das Zahnrad (Konfiguration) öffnen und „Einfache Ansicht“ wählen: Dort lassen sich Speicher, Wallbox, Wärmepumpe und Tarif prüfen und einrichten. Bei Docker fragt kein Installer: Dort wird die Verbindung nach dem ersten Start im Config-Editor eingetragen (siehe „Installation (Via Docker)“).

Weiter geht es mit dem Abschnitt „Installation (Klassisch auf dem Raspberry Pi)“ direkt im Anschluss.

---

## 🛠️ Installation (Klassisch auf dem Raspberry Pi)

Die Installation erfordert einen Raspberry Pi oder ein Debian-basiertes System und einen normalen Benutzer mit `sudo`-Rechten. Gemeint ist **nicht**, dass du dich als Benutzer `root` anmelden sollst. Installiere aus einem eigenen Admin-Benutzer, z.B. `pi`, `admin` oder `e3dc`.

Falls noch kein geeigneter Benutzer vorhanden ist:

```bash
sudo adduser e3dc
sudo usermod -aG sudo e3dc
su - e3dc
```

Danach die Installation als dieser Benutzer starten. Der Installer fragt bei Bedarf das `sudo`-Passwort ab und richtet Systemdienste, Webrechte und Paketabhängigkeiten ein.

### Schritt 1: System vorbereiten & Klonen
```bash
sudo apt update && sudo apt install -y git
export E3DC_INSTALL_PATH="$HOME/Install"
git clone https://github.com/A9xxx/Install-E3DC-Control.git "$E3DC_INSTALL_PATH"
```

### Schritt 2: Installer starten
Wechsle in das neue Verzeichnis und starte das Setup-Skript. Es hebt nur die
Schritte mit Systemrechten selbst über `sudo` an; der Checkout bleibt im Besitz
deines normalen Benutzers:
```bash
cd "$E3DC_INSTALL_PATH"
bash ./e3dc-setup
```

Nach einem Abbruch E3DC-Control nicht neu herunterladen, sondern das Setup-Skript
im selben Ordner mit demselben Benutzer erneut starten.

`fix_bom.py` ist bei einem normalen Git-Clone nicht erforderlich. Nur wenn der
Quellbaum zuvor über Windows kopiert und dabei tatsächlich beschädigt wurde,
kannst du ihn als normaler Benutzer einmal mit `python3 fix_bom.py` prüfen.

### Schritt 3: Installation / Update starten
Wähle im interaktiven Menü für eine Ersteinrichtung die Option **"1 Installation / Update"**. Der Installer richtet die benötigten Pakete, Dienste, Webdateien, Rechte und die sichere Grundkonfiguration ein. Falls du aus älteren Anleitungen die Nummer `11` kennst: Diese Eingabe wird aus Kompatibilitätsgründen ebenfalls akzeptiert.

Das Konsolenmenü ist bewusst klein gehalten:

```text
1) Installation / Update
2) Systemstatus anzeigen
3) Rechte prüfen & korrigieren
4) Notfallmodus / System reparieren
5) Rollback auf freigegebenes Stable-Release
6) Backup erstellen / verwalten
7) Expertenmenü
8) Systempakete vorbereiten
9) Deinstallation
q) Beenden
```

Erweiterungen wie Docker, Energy Manager, native Wallbox, MQTT, Bluelink oder HA liegen gesammelt im **Expertenmenü**. Normale Konfigurationen erfolgen danach im WebUI.

Das Expertenmenü ist in 10er-Blöcke sortiert:

```text
Kernsystem & Update
  14) Rollback (Datei-Backup)
  15) PV-Wächter (Watchdog) einrichten / reparieren
Umgebung & Python
  21) Python venv neu aufbauen (Reparatur)
  22) Python venv Namen ändern
Docker Migration & Verwaltung
  31) Zu Docker wechseln (Auto-Install & Migration)
  32) Docker auflösen & zum lokalen System zurückkehren
Erweiterungen & Smart Home
  41) Energy Manager (Wärmepumpe, Heizstab & Lademanagement)
  42) Native Wallbox Manager (E3DC, openWB, go-e)
  43) Hyundai/Kia SoC-Abfrage (Bluelink)
  44) Benachrichtigungs-Dienst einrichten
  45) Smart Home Matter Bridge
  46) openWB MQTT Integration
  47) Lokalen MQTT-Broker (Mosquitto)
  48) Smart Home MQTT-Hub (HA/ioBroker)
  49) High Availability (Cluster)
```

---

## 🐳 Installation (Via Docker)
E3DC-Control kann alternativ komplett isoliert über Docker betrieben werden.
Das Image unterstützt ausschließlich 64-Bit-ARM (`linux/arm64`, Raspberry Pi)
und 64-Bit-x86 (`linux/amd64`, Intel/AMD, Synology, QNAP). Ein 32-Bit-
Raspberry-Pi-OS (`armhf`/`arm/v7`) kann dieses Image nicht laden.

> **Docker läuft ausschließlich als Standalone-System mit `ha_mode=off`.**
> HA-Master/-Slave und die read-only Shadow-Instanz bleiben Bare-Metal-
> Betriebsarten. Beim Wechsel einer laufenden nativen Installation verwende
> Menüpunkt **31**, damit Supervisoren und Host-Dienste vor dem Containerstart
> kontrolliert gestoppt und deaktiviert werden; starte nicht parallel manuell
> einen Container.

**Voraussetzung:** Docker muss installiert sein. Git wird im folgenden
Komfortweg nur benötigt, um die mitgelieferte `docker-compose.yml` zu beziehen;
der Anwendungscode stammt im Normalbetrieb aus dem veröffentlichten GHCR-Image.

### Schritt 1: Docker installieren
```bash
DOCKER_ARCH="$(dpkg --print-architecture)"
case "$DOCKER_ARCH" in
  arm64|amd64) ;;
  *) echo "Nicht unterstützte Docker-Architektur: $DOCKER_ARCH (benötigt: arm64 oder amd64)" >&2; exit 1 ;;
esac
if ! command -v docker >/dev/null 2>&1; then
  test ! -S /run/docker.sock
  if sudo test -e /var/lib/docker; then
    test -z "$(sudo find -P /var/lib/docker -mindepth 1 -maxdepth 1 -print -quit)" || {
      echo "Unbekannter Bestand unter /var/lib/docker; Docker-Installation abgebrochen." >&2
      exit 1
    }
  fi
fi
sudo apt-get update
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
. /etc/os-release
DOCKER_REPO=debian
DOCKER_CODENAME="${VERSION_CODENAME}"
if [ "${ID}" = "ubuntu" ] || echo "${ID_LIKE:-}" | grep -qw ubuntu; then
  DOCKER_REPO=ubuntu
  DOCKER_CODENAME="${UBUNTU_CODENAME:-$VERSION_CODENAME}"
fi
sudo curl -fsSL --proto '=https' --tlsv1.2 \
  "https://download.docker.com/linux/${DOCKER_REPO}/gpg" \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
printf 'Types: deb\nURIs: https://download.docker.com/linux/%s\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' \
  "$DOCKER_REPO" "$DOCKER_CODENAME" "$(dpkg --print-architecture)" | \
  sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
# Der Paketlauf kann den Daemon bereits gestartet haben. Fremde Container und
# Volumes bleiben unberührt; nur bestehender E3DC-Control-Bestand blockiert die
# frische Installation und gehört in den dokumentierten Updateweg.
E3DC_CONTAINER_CONFLICTS="$(
  sudo docker container ls -a \
    --format '{{.Names}}|{{.Image}}|{{.Label "com.docker.compose.service"}}' |
  awk -F '|' '$1 == "e3dc-control" || $2 ~ /(^|\/)(install-)?e3dc-control([:@]|$)/ || $3 == "e3dc-control" {print $1 " (" $2 ")"}'
)"
test -z "$E3DC_CONTAINER_CONFLICTS" || {
  echo "E3DC-Control-Container besteht bereits: $E3DC_CONTAINER_CONFLICTS" >&2
  exit 1
}
E3DC_VOLUME_CONFLICTS="$(
  sudo docker volume ls --format '{{.Name}}' |
  awk '$0 ~ /(^|_)(e3dc_data|e3dc_logs|e3dc_ml|e3dc_forecast_evidence|e3dc_instance_role)$/'
)"
test -z "$E3DC_VOLUME_CONFLICTS" || {
  echo "Verwalteter E3DC-Docker-Datenbestand besteht bereits: $E3DC_VOLUME_CONFLICTS" >&2
  exit 1
}
sudo usermod -aG docker "$USER"
```
Danach einmal ab- und wieder anmelden, damit die Docker-Gruppenrechte aktiv werden.

### Schritt 2: Compose-Datei aus dem Repository beziehen
```bash
export E3DC_DOCKER_PATH="$HOME/e3dc-docker"
git clone https://github.com/A9xxx/Install-E3DC-Control.git "$E3DC_DOCKER_PATH"
cd "$E3DC_DOCKER_PATH"
```

Der Checkout liefert hier nur die Compose-Datei und die Dokumentation. Der
folgende Normalstart baut **kein** lokales Image.

### Schritt 3: Container aus dem GHCR-Image starten
```bash
sudo docker compose up -d
sudo docker compose logs --tail=80 e3dc-control
```

Damit der Knopf **System Update** in der Weboberfläche und das Auto-Update im
Config-Editor funktionieren, einmalig den Watchtower-Dienst freischalten
(Token für beide Dienste in `.env`, Container mit Token neu erstellen,
Watchtower starten):

```bash
printf 'E3DC_WATCHTOWER_API_TOKEN=%s\n' "$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')" >> .env
sudo docker compose up -d
sudo docker compose --profile auto-update up -d watchtower
```

Die mitgelieferte Compose-Datei verwendet
`ghcr.io/a9xxx/install-e3dc-control:${E3DC_IMAGE_TAG:-latest}` und legt fünf
benannte Volumes an. Neue Installationen werden über den Config-Editor
eingerichtet. Fehlt bei einer Bestandsanlage die V4-Konfiguration, bleibt die
Weboberfläche fail-closed; stelle dann zuerst ein geprüftes Backup administrativ
wieder her.

Docker ist ausschließlich als eigenständige Instanz mit exakt `ha_mode=off`
freigegeben. Der Container projiziert dafür einen persistenten
Instanzrollenanker create-once auf `off`; HA- und Shadow-Betrieb starten dort
keinen Hardware-Writer. Beim Installer-Wechsel aus Bare Metal blockieren neben
systemd-Diensten auch manuell gestartete Hardware-Writer und Legacy-Screens aus
zwei stabilen `/proc`-Snapshots. Sie werden nicht automatisch beendet. Ein bei
der Erstmigration neu erzeugter Docker-Zielbaum wird nach jedem Fehlversuch erst
nach bestätigt gestopptem Kandidaten wieder entfernt beziehungsweise in seinen
vorher leeren Zustand versetzt.

Der Host-Helfer führt vor dem Start ausdrücklich `pull` aus und bindet das
gezogene Image an seine sha256-ID und OCI-Version. Danach prüft er den
Image-Healthcheck, die gestartete `VERSION` und zwei identische Folgesnapshots.
Scheitern Start, Wartephase, Identität, Version oder ein Snapshot, stoppt er den
Kandidaten und bestätigt dessen Stillstand; ein lokales Altimage gilt nie als
erfolgreiche Neuinstallation.

| Bereich | Zweck | Backup |
|---|---|---|
| `e3dc_data` | Konfiguration, SQLite-Historie, Betriebszustand und sichere Warmstartdaten | immer sichern |
| `e3dc_logs` | Laufzeitprotokolle und neu aufbaubare Auswertungsreihen | optional |
| `e3dc_ml` | privates lokales Lernmodell des Laufzeitkontos außerhalb des Webroots | empfohlen; sonst ist ein neues Training nötig |
| `e3dc_forecast_evidence` | optionale private Prognosediagnose des Laufzeitkontos mit rollierender Aufbewahrung bis zu 90 Tagen | optional; Verlust setzt nur die Diagnosehistorie zurück |
| `e3dc_instance_role` | root-privater create-once-Anker für exakt `ha_mode=off` | auf demselben Docker-Host erhalten; nicht zwischen Hosts kopieren |

Die Ramdisk bleibt absichtlich flüchtig und gehört nicht ins Backup. ML-Modell
und Prognosediagnose werden wegen ihres abweichenden Rechte- und
Sicherheitsvertrags nicht in die webschreibbaren Daten- oder Log-Volumes
verschoben. Persistente Produkt- und Apache-Logs werden im Container regelmäßig
mit festen Größen- und Aufbewahrungsgrenzen rotiert; der Healthcheck bindet den
Logrotate-Prozess und seinen frischen Ergebnisnachweis ein. Weitere Details,
einschließlich Migration und Bind-Mount-Variante,
stehen in der [Docker-Dokumentation](doc/Docker_Dokumentation.md).

Vollständige Docker-Sicherungen erfolgen auf dem Host bei gestopptem Container.
Dabei numerische Eigentümer und Dateirechte erhalten. Das allgemeine
Vollbackup-Menü innerhalb des Containers unterstützt die getrennten privaten
Laufzeitdaten nicht; die regelmäßige Sicherung der Verbrauchshistorie bleibt
verfügbar. Keine zusätzliche Compose-Option `user:` setzen: Der administrative
Start bereitet die Datenrechte vor und gibt erst danach die EMS-Rechte ab.

Container-Neuerstellungen bei beendeter Fahrzeugladung und ohne laufenden
Phasenwechsel durchführen. Private Wallbox-Steuerzustände überleben einen
Neustart desselben Containers, aber keine Neuerstellung. Bridge bleibt ein
bewusster Wechsel für kompatible Named-Volume-Installationen; standardmäßig
ist die Oberfläche dort nur am Docker-Host unter `127.0.0.1:8085` erreichbar.

### Optionaler lokaler Selbstbau für Entwickler

Docker Compose benötigt kein Registry-Image. Ein im lokalen Docker-Daemon
gebautes Image kann direkt verwendet werden, wenn der Compose-Image-Name exakt
dem lokalen Tag entspricht. Der vollständige Checkout ist dabei der
Build-Kontext:

```bash
cd "$E3DC_DOCKER_PATH"
docker build --pull -t e3dc-control:local .
```

Für den lokalen Start wird zusätzlich eine `docker-compose.local.yml` angelegt:

```yaml
services:
  e3dc-control:
    image: "e3dc-control:local"
    pull_policy: never
```

```bash
(
  set -euo pipefail
  E3DC_LOCAL_CANDIDATE_MAY_EXIST=0
  stop_local_candidate() {
    [ "$E3DC_LOCAL_CANDIDATE_MAY_EXIST" = 1 ] || return 0
    docker compose \
      -f docker-compose.yml \
      -f docker-compose.local.yml \
      stop --timeout 30 e3dc-control || true
    STOPPED_SNAPSHOT_1="$(docker compose \
      -f docker-compose.yml \
      -f docker-compose.local.yml \
      ps -q --status running e3dc-control)" || return 70
    sleep 1
    STOPPED_SNAPSHOT_2="$(docker compose \
      -f docker-compose.yml \
      -f docker-compose.local.yml \
      ps -q --status running e3dc-control)" || return 70
    [ -z "$STOPPED_SNAPSHOT_1" ] && [ -z "$STOPPED_SNAPSHOT_2" ] || return 70
  }
  trap 'rc=$?; if ! stop_local_candidate; then exit 70; fi; exit "$rc"' ERR
  docker compose \
    -f docker-compose.yml \
    -f docker-compose.local.yml \
    config --images e3dc-control
  E3DC_LOCAL_CANDIDATE_MAY_EXIST=1
  docker compose \
    -f docker-compose.yml \
    -f docker-compose.local.yml \
    up -d --force-recreate --wait --wait-timeout 300 e3dc-control
  docker_health_snapshot() {
    docker inspect e3dc-control --format '{{.Id}} {{.Image}} {{.RestartCount}} {{.State.StartedAt}} {{.State.Status}} {{.State.Health.Status}}'
  }
  HEALTH_SNAPSHOT_1="$(docker_health_snapshot)"
  sleep 2
  HEALTH_SNAPSHOT_2="$(docker_health_snapshot)"
  test "$HEALTH_SNAPSHOT_1" = "$HEALTH_SNAPSHOT_2"
  case "$HEALTH_SNAPSHOT_2" in
    *" running healthy") ;;
    *) echo "Container ist nicht stabil gesund: $HEALTH_SNAPSHOT_2" >&2; exit 1 ;;
  esac
  printf '%s\n' "$HEALTH_SNAPSHOT_2"
  E3DC_LOCAL_CANDIDATE_MAY_EXIST=0
  trap - ERR
)
```

`config --images` muss `e3dc-control:local` ausgeben.
`pull_policy: never` verhindert, dass Compose für diesen lokalen Tag eine
Registry kontaktiert. Der normale GHCR-Weg und dessen Updatebefehle bleiben
davon getrennt. Ein privates Registry-Image verwendet stattdessen dessen
vollständigen Namen, beispielsweise `registry.example/username/e3dc-control:tag`.

### GHCR-Updates einspielen

**Über die Weboberfläche:** Der Knopf **System Update** zeigt ein verfügbares
Release an und gibt Watchtower das Signal, das neue Image zu laden und den
Container neu zu erstellen; die Oberfläche lädt nach dem Start neu. Mit
**Auto-Update** im Config-Editor passiert dasselbe täglich zur eingestellten
Uhrzeit. Der Container steuert den Docker-Daemon dabei nie selbst; Watchtower
handelt ausschließlich auf dieses Signal und respektiert einen Pin in `.env`.
Voraussetzung ist die einmalige Freischaltung aus Schritt 3.

Der Knopf steht ab 5.5.0 zur Verfügung. Das Update von 5.4.x auf 5.5.0 erfolgt
noch über den Host-Weg; ab dem nächsten Release genügt der Knopf. Die Schritte
stehen in der [Docker-Dokumentation](doc/Docker_Dokumentation.md) unter
„Übergang von 5.4.x auf 5.5.0“. Der Knopf aktualisiert nur Container, deren
Image aus der Registry (`ghcr.io/a9xxx/install-e3dc-control`) gezogen wurde.
Ein selbst gebautes Image wird von Watchtower nicht geprüft; dann gelten die
Host-Befehle `docker compose pull` / `up -d` bzw. der eigene Build.

**Auf dem Docker-Host** (ohne Watchtower oder zur Kontrolle):

```bash
cd "${E3DC_DOCKER_PATH:-$HOME/e3dc-docker}"
sudo docker compose pull
sudo docker compose up -d
sudo docker compose logs --tail=80 e3dc-control
```
> Die mitgelieferte Compose-Datei verwendet
> `ghcr.io/a9xxx/install-e3dc-control:${E3DC_IMAGE_TAG:-latest}`. Ohne Eintrag
> folgt sie dem geprüften Stable-Tag `latest`. Ein fester Versions-Tag wechselt
> bei `pull` absichtlich nicht; für einen bewussten Pin oder Rückfall wird
> `E3DC_IMAGE_TAG=v5.6.8a` in `.env` gesetzt und `sudo docker compose up -d`
> ausgeführt. `config --images` zeigt vor dem Pull das tatsächlich gewählte
> Image.

**Geprüfter Weg mit automatischem Rückfall:** Der Host-Helfer
`Installer/docker_compose_update.py` prüft vor dem Pull mindestens 2 GiB
freien Platz, bindet Image-ID und OCI-Version, wartet auf den Healthcheck und
stellt bei jedem Fehler den bisherigen Stand wieder her. Er ist Pflicht für
5.3.2b-Altbestände (Compose-Migration auf die fünf Volumes) und für den
Rückfall von einem Runtime-Image auf ein älteres Root-Image (private
Rückmigration). Einen laufenden Watchtower vorher stoppen:
`sudo docker compose --profile auto-update stop watchtower`.

```bash
sudo python3 ./Installer/docker_compose_update.py --compose-dir . --sudo
```

**Watchtower:** Das ursprüngliche `containrrr/watchtower` ist seit Dezember
2025 archiviert; die Compose-Vorlage verwendet den gepflegten Fork
`ghcr.io/nicholas-fedor/watchtower:1`. Er läuft nur im Compose-Profil
`auto-update`, benötigt Zugriff auf den Docker-Socket des Hosts und prüft
Images nicht von sich aus: Ohne Signal aus E3DC-Control passiert nichts.
Wer den Container von Watchtower ausnehmen will, setzt
`E3DC_WATCHTOWER_ENABLE=false` in `.env` und erstellt ihn neu. Ein Watchtower
aus einer älteren Compose-Datei wird mit
`sudo docker compose --profile auto-update up -d watchtower` auf die neue
Vorlage gebracht oder mit
`sudo docker compose --profile auto-update stop watchtower && sudo docker compose --profile auto-update rm -f watchtower`
entfernt.

> **Wichtig bei zusätzlichen Code-Volumes:** Ein lokales Verzeichnis unter
> `/app/pi/Install` überschreibt den Release-Code aus dem Docker-Image. Für den
> regulären Betrieb werden deshalb nur `data`, `logs`, die Ramdisk sowie die
> getrennten privaten Volumes für ML-Modell und optionale Prognosediagnose
> eingebunden.

---

## Lokale Wiedergabe der neuen Speicherregelung

E3DC-Control zeichnet auf Wunsch die Eingänge und Entscheidungen des Vergleichsbetriebs auf. Das System zeichnet nur Takte auf, in denen der Vergleich zustande kommt. Der experimentelle Schlüssel `speicherkern_wiedergabe_enable` steht auf der obersten Ebene von `data/e3dc_v4.json`. Bis zum 31.03.2027 wird über die Fortführung oder das Entfernen der Funktion entschieden. Er ist standardmäßig aus. Der Wert `1` startet die Aufzeichnung, `0` beendet sie. Die Führung und die Gerätebefehle bleiben unverändert.

Die Datei `ramdisk/speicherkern.wds` enthält zeitgenaue Verbrauchsverläufe und bleibt vertraulich. Sie belegt auf der Ramdisk höchstens 8 MiB. Bei vollem Ring überschreibt das System die ältesten Sätze. Die Wiedergabe beginnt am ersten erhaltenen Stützpunkt. Jede neue Stunde und jeder Dienstneustart beginnen mit einem Stützpunkt. Beim Ausschalten bleibt die Datei bis zum Löschen oder Neustart des Systems erhalten. Ohne flüchtige Ramdisk (tmpfs) entfällt die Aufzeichnung.

## 🛠️ Wartung & Updates

Der Installer dient gleichzeitig als dein zentrales Wartungstool. Starte ihn jederzeit erneut mit `bash "$E3DC_INSTALL_PATH/e3dc-setup"`, um Updates einzuspielen, Berechtigungen zu reparieren, Modbus-Geräte nachzuinstallieren oder Backups zu verwalten.

Für automatisierte Abläufe stehen die Headless-Einstiege `bash "$E3DC_INSTALL_PATH/e3dc-setup" --update-e3dc`, `--fix-permissions` und `--check` zur Verfügung. `--unattended` allein führt nur die Vorprüfungen aus.
