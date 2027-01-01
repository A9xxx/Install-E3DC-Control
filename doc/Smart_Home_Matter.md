# Smart Home Matter Bridge

Die Matter-Bridge meldet fünf einfache Ein/Aus-Signale von E3DC-Control lokal an Apple Home, Google Home und andere Matter-fähige Smart-Home-Systeme. Sie ist eine lokale, nicht zertifizierte read-only Statusintegration und arbeitet ohne Cloud. Die Funktion ist experimentell und ab Werk ausgeschaltet.

Für Zahlenwerte wie Leistung, Ladestand oder Preis ist Home Assistant über MQTT der Hauptweg, siehe [Smart Home, MQTT und WebSockets](Smart_Home_Mqtt_Websockets.md).

## Datenfluss

```text
E3DC RSCP -> e3dc_live.py -> Ramdisk JSON -> Matter Bridge
```

Die Bridge nutzt die bestehenden Live-Daten aus der V4-Architektur. Sie liest keine Legacy-Config direkt.

## Aktivierung

Im Config-Editor „Matter Bridge aktivieren“ einschalten und speichern. Danach den Dienst über den Einrichtungsplan der
Installationszentrale einrichten, ersatzweise im Installer unter **7) Expertenmenü → 45) Smart Home Matter Bridge**. Die
Matter-Seite mit dem Kopplungscode öffnet sich anschließend über das Matter-Symbol im Dashboard. Gespeichert wird in:

```text
/var/www/html/data/e3dc_v4.json
```

Typische Parameter:

```ini
matter_bridge = 1
```

Die Bridge verwendet den festen Matter-Standardport `5540`. Dieser Port ist
derzeit nicht als Konfigurationsparameter freigegeben.

Matter ist ein optionales Modul. Das normale E3DC-Control-Update installiert
deshalb keine Node.js-, npm-, Avahi- oder D-Bus-Pakete. Erst die ausdrücklich
gestartete Matter-Installation prüft diese Paketgruppe gemeinsam und bricht bei
einem Solverfehler ab, ohne die Core-Aktualisierung zu blockieren.

Die Node-Abhängigkeiten sind vollständig in `package-lock.json` gebunden und
werden mit `npm ci --omit=dev --ignore-scripts` installiert. Die Bridge nutzt
Matter.js `0.12.6`; nicht benötigte QR- und TypeScript-Laufzeitpakete gehören
nicht zum installierten Produktionsbaum. Die Installation verlangt dafür
Node.js 18 oder neuer und bricht mit einer eindeutigen Meldung ab, wenn das
optionale Matter-Modul auf einem älteren System gestartet wird.

## Bestehende Kopplungen bei Aktualisierungen

Die Bridge verwendet den vorhandenen Matter-Speicher weiter. Bestehende
Kopplungen bleiben gültig; eine neue Kopplung ist nicht nötig.

Bis Version 5.6.7 erschienen drei Steckdosen („E3DC Wallbox aktiv“, „E3DC PV
produziert“, „E3DC Einspeisung aktiv“). Sie entfallen. An ihre Stelle treten
fünf Kontaktsensoren mit eigenem Namen. Automationen, die eine der alten
Steckdosen verwenden, bitte mit dem passenden Sensor neu anlegen:

| Bisher | Jetzt |
| --- | --- |
| E3DC Wallbox aktiv | Auto lädt |
| E3DC PV produziert | Sonne liefert |
| E3DC Einspeisung aktiv | Überschuss vorhanden |

Zeigt eine App die Sensoren nach dem Update nicht an, zuerst die App und die
Steuerzentrale (etwa HomePod, Nest Hub oder Echo) neu starten. Erst wenn das
nicht hilft, die Bridge in der App entfernen und neu koppeln.

Die Geräte-API von Matter.js `0.12.6` bleibt unverändert. Eine Aktualisierung löscht
keine Kopplungen und verlangt keinen Werksreset. Für einen bewusst gewünschten
Neustart der Kopplung verwende ausschließlich **Auf Kopplung zurücksetzen** auf
der Matter-Seite; lösche `matter-storage` oder die Pairingdatei nicht manuell.

## Kopplung zurücksetzen

Der Rücksetzknopf verlangt eine angemeldete Websitzung, den gültigen
CSRF-Beleg und eine zusätzliche Browserbestätigung. Der Webserver erhält dabei
keinen allgemeinen Zugriff auf Fabric-, Session- oder Schlüsseldateien:

- Auf Bare Metal führt nur die einzelne freigegebene Wrapper-Aktion den Reset
  als Root aus. Sie startet einen vorher aktiven Dienst erst nach einem
  erneuten Binden von Konfiguration, Unit-Zustand sowie Eigentümer- und
  Gruppenvertrag. `matter_bridge` muss aktuell aktiviert, die Unit aktiviert
  beziehungsweise laufzeitaktiviert, startbar und weiterhin `inactive/dead`
  sein. Nutzer-`Aus` gewinnt; jeder Resetfehler nach dem Stop lässt Matter
  gestoppt. Eine ungültige oder widersprüchliche Konfiguration stoppt vor jeder
  Storage-Änderung.
- In Docker schreibt die Weboberfläche einen privaten versionierten Auftrag
  und löst den vorgesehenen Container-Neustart aus. Erst der root-eigene
  Startwächter des neuen Images darf diesen Auftrag vor dem Matter-Worker
  verbrauchen. Ein älteres Image ohne diese Fähigkeit lässt den Auftrag liegen
  und folgt weiter seinem bisherigen Startvertrag. Die Matter-Seite zeigt in
  diesem Kontext den Auftrag und Container-Neustart, aber keine
  Bare-Metal-systemd- oder Installationsmeldung.
- Der Root-Marker wird vollständig in einer zufälligen privaten
  `.matter-storage-reset-stage-<32 Kleinhexzeichen>` geschrieben und das
  Stage-Verzeichnis synchronisiert. Erst die atomare Veröffentlichung ohne
  Überschreiben als feste `.matter-storage-reset-quarantine.prepare` macht ihn
  autoritativ. Danach folgen nur die festen Prepare-, Quarantäne- und
  Receipt-Namen. Das Parent-Receipt entsteht WAL-artig als zweiter Hardlink
  desselben Marker-Inodes; nach dem Parent-`fsync` wird der interne Name
  entfernt und die Quarantäne synchronisiert. Nur die exakt belegte
  Dual-Link-Phase mit zwei Namen ist wiederaufnehmbar; zusätzliche Links sind
  eine Kollision.
- Zufällige Stage-Reste bleiben unabhängig von Inhalt oder Marker immer
  unverbindlicher Scratch. Sie werden nie gesucht, adoptiert, fortgesetzt oder
  gelöscht und blockieren einen neuen Versuch nicht. Der reservierte
  Namensraum aus Stage-Präfix sowie festen Prepare-, Quarantäne- und
  Receipt-Namen wird von allgemeinen Update-, Rechte- und HA-Läufen weder
  synchronisiert noch rekursiv normalisiert. Eine
  unmarkierte oder fremd markierte Datei beziehungsweise Quarantäne wird nicht
  gelöscht, umbenannt, auf einen anderen Eigentümer gesetzt oder in ihren Modi
  verändert. Fremde Mounts, ausgetauschte Roots, Symlinks und Identitätsdrift
  bleiben ebenfalls vor einer ungebundenen Mutation gesperrt.
- Historische Besitz- oder Modusfehler werden nicht durch den Reset geraten
  oder pauschal repariert. Im Docker-Container darf nur der ohnehin
  vorgeschaltete Startup-Preflight einen vollständig bindbaren regulären Baum
  auf den vorgesehenen Besitzer und die privaten Modi normalisieren. Alle
  anderen Fälle benötigen weiterhin die reguläre Update- beziehungsweise
  Rechte-Reparatur und danach einen erneut bewusst ausgelösten Reset.
- Läuft das gemeinsame Zeitbudget ab oder tritt ein Teilfehler auf, bindet nur
  ein Marker an einem festen Transaktionsnamen den erreichten Zustand für einen
  sicheren erneuten Versuch. Zufällige Stage-Reste, Pairingdatei und
  Docker-Auftrag autorisieren niemals das Löschen eines vorhandenen
  reservierten Namensraums.

Meldet die Seite eine unmarkierte Namenskollision, prüfe und sichere zuerst den
genau genannten Pfad. Benenne ausschließlich diesen Pfad anschließend
reversibel und ohne Überschreiben um, beispielsweise:

```bash
sudo mv --no-clobber -- "<gemeldeter-pfad>" "<gemeldeter-pfad>.admin-YYYYMMDD-HHMMSS"
```

Lösche den Bestand nicht und ändere Eigentümer oder Modi nicht auf Verdacht.
Löse nach der Umbenennung den bestätigten Reset erneut aus.

Solange die Bridge nicht gekoppelt ist, zeigt die Matter-Seite einen QR-Code und
den manuellen Code. Den QR-Code zeichnet die Bridge selbst; der Kopplungscode
wird nicht ins Internet übertragen. Fehlt der QR-Code, genügt der manuelle Code.

Die Matter-Seite liest den sichtbaren Kopplungsstatus begrenzt und ohne
Symlink-Folge. Eine fehlende, zu große oder schematisch ungültige Pairingdatei
wird nicht als gültige Kopplung dargestellt und blockiert die Seite nicht.
Nur ein wirklich unsicherer reservierter Auftragsknoten oder eine fremde
Mount-/Rootidentität benötigt noch die konkret angezeigte, eng begrenzte
Admin-Reparatur; normale Altinstallationen sollen daran nicht hängen bleiben.

In einem HA-Verbund bleiben dieser private Storage, der reservierte
Transaktionsnamensraum einschließlich Stage-Präfix, Prepare, Quarantäne und
Parent-Receipt, die Pairingdatei
`/var/www/html/ramdisk/matter_pairing.json` und ihre temporäre Schreibdatei
knotenlokal. Sie werden nicht über den allgemeinen Datensync übertragen oder
von dessen anschließender Rechteprojektion verändert. Ein Standby-Knoten
benötigt daher bei Bedarf eine eigene Matter-Kopplung; ein transparentes
Fabric-Failover ist derzeit nicht Bestandteil des HA-Vertrags.

Im Docker-Container prüft ein root-eigener Descriptorwächter den persistenten
Matter-Storage vor der startseitigen Härtung. Er folgt keinen Symlinks und lässt nur
Verzeichnisse sowie reguläre Einzel-Link-Dateien innerhalb derselben
Dateisystem- und Mountgrenze zu. Sonderdateien, Mehrfachidentitäten, ein
ausgetauschter Root oder ein veränderter Namenssatz stoppen den Container. Erst
danach werden gebundene Verzeichnisse auf `0700` und Dateien auf `0600`
gehärtet; unmittelbar vor Node.js muss dieselbe Rootidentität noch einmal
vollständig grün sein. Der Matter-Worker setzt zusätzlich `umask 077`, sodass
auch neue Fabric-, Endpoint-, Event- und Sessiondateien während der Laufzeit
höchstens mit `0600` entstehen. Matter-Protokoll, Pairing und mDNS-Verhalten
ändern sich dadurch nicht.

Der HA-Abgleich arbeitet ohne `--delete`. Neue Ausschlüsse entfernen deshalb
keine Matter-Dateien, die eine frühere Version bereits auf den Partner kopiert
hat. Wenn HA schon vor 5.4.3i aktiv war, prüfe beide Knoten. Entferne eine alte
Kopie erst nach eindeutiger Zuordnung und Sicherung des weiterhin benötigten
Originals; war Pairing- oder Fabric-Material auf dem anderen Knoten vorhanden,
kopple Matter bei Bedarf neu.

Eine spätere Umstellung auf die neue native `ServerNode`-API wird getrennt
angekündigt: Deren Storageformat ist laut Matter.js-Migrationsvertrag nicht mit
der bisherigen Geräte-API kompatibel und erfordert eine neue Kopplung.

## Dienst

Bare Metal:

```bash
sudo systemctl restart e3dc-matter-bridge
sudo systemctl status e3dc-matter-bridge
```

Docker:

```bash
docker restart e3dc-control
docker exec e3dc-control tail -f /var/www/html/logs/matter_bridge.log
```

## Signale

Jedes Signal ist ein eigener Kontaktsensor hinter der Bridge. **Offen** heißt:
Das Signal ist an. **Geschlossen** heißt: Das Signal ist aus. Kontaktsensoren
lassen sich nicht schalten und erzeugen keinen Befehl an die Anlage.

| Signal | Bedeutung | An ab | Aus bis |
| --- | --- | --- | --- |
| Überschuss vorhanden | Sonnenstrom ist übrig, nachdem Haus und Hausakku laut Ladeplan versorgt sind. | 500 W | 200 W |
| Strom günstig | Der Strompreis ist im Vergleich zu den bekannten Stunden niedrig. | günstige Stunde beginnt | günstige Stunde endet |
| Hausakku voll | Der Hausakku ist fast ganz geladen. | 98 % | 95 % |
| Auto lädt | An der Wallbox wird geladen. | 500 W | 100 W |
| Sonne liefert | Die PV-Anlage erzeugt Strom. | 500 W | 300 W |

- **Ruhiges Schalten:** Ein Signal wechselt erst, wenn der neue Zustand fünf
  Minuten ohne Unterbrechung anhält. Eine kurze Wolke schaltet also nichts um.
  Nur direkt nach dem Start der Bridge gilt der erste Messwert sofort.
- **Fehlende Werte:** Ohne aktuelle Werte behält ein Signal seinen Zustand eine
  Minute lang. Danach steht es auf „geschlossen“, und die App zeigt den Sensor
  als nicht erreichbar.
- **Überschuss vorhanden** ist für kleine Verbraucher bis etwa 300 W gedacht.
  Größere brauchen den Überschuss selbst auf und schalten dann häufig. Das
  Signal verwendet die Werte, die der MQTT-Hub als „Freigabe Verbraucher“ und
  „Verfügbarer Überschuss“ an Home Assistant meldet; der kleinere von beiden
  zählt. Der MQTT-Hub muss dafür nicht eingeschaltet sein.
- **Strom günstig** ist an, wenn der aktuelle Preis zum günstigsten Viertel der
  bekannten Stunden gehört oder nahe am Tagestief liegt. Bei Tarifen mit festen
  Stufen gilt die günstige Stufe. Der Vergleich ist relativ: Auch an einem
  teuren Tag gibt es günstige Stunden. Bei Festpreis und bei nur einer
  Tarifstufe bleibt das Signal aus. Es unterscheidet sich von „Preisfenster
  aktiv“ in Home Assistant, das nur den Negativpreis-Boost meldet.

Leistung, Ladestand und Preise überträgt die Bridge nicht. Dafür ist Home
Assistant über MQTT vorgesehen.

### Beispiel: Lüfter bei Überschuss

Voraussetzung ist eine Steuerzentrale der jeweiligen Plattform, etwa ein
HomePod, Nest Hub oder Echo. In der Smart-Home-App zwei Automationen anlegen:

1. Wenn der Sensor „Überschuss vorhanden“ **öffnet**, den Lüfter einschalten.
2. Wenn der Sensor „Überschuss vorhanden“ **schließt**, den Lüfter ausschalten.

Nicht jede Plattform bietet Kontaktsensoren in
jeder App-Version als Auslöser an.

## Hinweise

- Matter ist lokal und reagiert empfindlich auf mDNS/IPv6/Firewall-Probleme.
- Wenn ein Gerät nicht auftaucht, zuerst `avahi-daemon` und den Matter-Dienst prüfen.
- Für Home Assistant ist die MQTT-Integration der Hauptweg.
