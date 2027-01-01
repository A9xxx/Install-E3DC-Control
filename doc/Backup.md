# Backup-System

Die nachfolgenden Installer-Vollbackups und Wiederherstellungsbefehle gelten
für Bare-Metal-Installationen. Docker verwendet getrennte persistente Volumes
mit unterschiedlichen Eigentümern und Rechten. Vollständige Docker-Sicherungen
werden auf dem Host bei gestopptem Container erstellt; dabei numerische
Eigentümer und Dateirechte einschließlich des Laufzeitkontos erhalten.
Das Vollbackup-Menü innerhalb des Containers unterstützt diesen Datenbestand
nicht. Die regelmäßige Sicherung der Verbrauchshistorie bleibt verfügbar.
Die [Docker-Dokumentation](Docker_Dokumentation.md) beschreibt den Sicherungs-
und Rückfallweg.

Der Installer legt vor jedem Update und Rollback einen verifizierten
Sicherungspunkt an. Ein fehlendes, leeres, unvollständiges oder nicht lesbares
Backup bricht den Vorgang ab. Diese Sperre kann nicht umgangen werden.

Die Konsolenbeispiele verwenden den zuvor geprüften absoluten Produktpfad:

```bash
export E3DC_INSTALL_PATH="/absoluter/pfad/zur/installation"
test -f "$E3DC_INSTALL_PATH/e3dc-setup"
```

## Speicherort und Schutz

Der Standardpfad liegt außerhalb von Installations- und Benutzer-Home-Bäumen
im dafür vorgesehenen System-Backupbereich:

```text
/srv/e3dc-control-backups
```

Ein alternativer absoluter Pfad kann mit `E3DC_BACKUP_ROOT` festgelegt werden,
muss aber ein eigener Unterbaum namens `e3dc-control-backups` oder
`.e3dc-control-backups` sein. Root-, Home-, Installations-, System-, Symlink-
und bereits fremd belegte Verzeichnisse werden abgelehnt. Ein Marker bindet den
Backup-Root an genau eine Installation.

Backup-Verzeichnisse erhalten Modus `0700`, Dateien `0600`.

## Gesicherter Umfang

Vorhandene Quellen werden vollständig und ohne Dateiendungsfilter erfasst:

- der gesamte Installationsbaum ohne Versionsmetadaten, ausdrücklich lokal
  markierte Arbeitsverzeichnisse und Backup-Bäume;
- V4- und Legacy-Konfiguration, Statistiken und Datenbanken;
- Matter-Kopplungsdaten, Lernprofile, Manual-Locks und weitere Zustandsdaten;
- Web-Programmdateien und Web-Daten;
- `/var/lib/e3dc-control` und `/etc/e3dc-control`;
- alle katalogisierten systemd-Units samt ihren Drop-in-Verzeichnissen
  (`<Dienst>.service.d` unter `/etc/systemd/system`) sowie Watchdog- und
  Boot-Notify-Skripte;
- die vier Starter `/usr/local/sbin/e3dc-service-control`,
  `/usr/local/sbin/e3dc-web-update-launcher`,
  `/usr/local/sbin/e3dc-module-installer` und
  `/usr/local/sbin/e3dc-runtime-permissions-repair`;
- die Sudoers-Datei `/etc/sudoers.d/020_e3dc_services`;
- die HA-Laufzeitdateien unter `/usr/local/lib/e3dc-control-ha`;
- die Apache-Sicherheitskonfiguration
  `/etc/apache2/conf-available/e3dc-control-security.conf` und die
  tmpfiles-Konfiguration der Manager-Sperren
  `/etc/tmpfiles.d/e3dc-control-locks.conf`.

Direkt im Installationswurzelverzeichnis werden verborgene lokale
Arbeitsbereiche ausgelassen, deren Name auf `_local`, `_backup` oder
`_backups` endet beziehungsweise `stage` oder `staging` als eigenes
Namensegment trägt. Diese Bereiche bleiben auch bei einem Restore unangetastet.
Die Regel gilt nicht rekursiv: gleich benannte Verzeichnisse innerhalb eines
regulären Produkt- oder Datenpfads bleiben Teil des Backups. Dadurch werden
lokale Arbeitskopien und temporäre Austauschbäume nicht bei jedem Update
erneut vervielfacht, ohne den eigentlichen Systembestand zu verkleinern.

Fehlende optionale Quellen werden im Manifest vermerkt. Ist eine vorhandene
Quelle nur teilweise lesbar, gilt das gesamte Backup als fehlgeschlagen. Der
unvollständige, manifestlose Ordner bleibt als Quarantänebeleg liegen und
wird weder von der Retention gelöscht noch als Restore angeboten.

## Manifest, Restore und Retention

Jeder gültige Sicherungspunkt enthält `backup-manifest.json` und
`backup-manifest.sha256`. Das Manifest führt Dateisatz, Größe, Besitzer,
Gruppe, Modus, Verzeichnisstruktur, Kategorie, Restore-Ziel und SHA-256 auf.
SQLite wird über die Online-Backup-Schnittstelle konsistent gesichert.

Update-Backups und manuell angelegte Sicherungspunkte legen Dateien ab 4 KiB
je Datei gzip-komprimiert ab, sofern sie nicht bereits komprimiert sind (etwa
Bilder, Schriften oder Archive). Das betrifft Installationsbaum und
Web-Programm, das Datenverzeichnis mit den Tageshistorien unter
`data/history_backups`, der Klima-Historie, dem Luxtronik-Archiv, der
Langzeitdatenbank `e3dc_stats.db`, der V4-Konfiguration `e3dc_v4.json`, den
automatischen Konfigurationssicherungen unter `data/config_backups` und dem
Matter-Storage sowie die Prognosebelege unter
`/var/lib/e3dc-control/forecast-evidence`. Solche Einträge liegen als
`<name>.gz` im Sicherungspunkt; das Manifest führt sie mit `encoding: gzip`,
der Größe und SHA-256 des Originalinhalts sowie Größe und SHA-256 der
gespeicherten Bytes. Unveränderte Kopien bleiben Units, `/etc/e3dc-control`,
der übrige Systemzustand unter `/var/lib/e3dc-control` samt privatem
ML-Modell und einzeln gesicherte Dateien, etwa `e3dc.config.txt` im
Update-Backup oder die Starter unter `/usr/local/sbin`. Beim Restore werden
komprimierte Einträge entpackt und gegen die Inhalts-SHA-256 geprüft; für
einen manuellen Blick genügt `zcat <name>.gz`.
Ein älterer Stand ohne diese Erweiterung weist ein solches Backup bei der
Verifikation ab, statt es falsch zu lesen.

Beim Restore wird zuerst der gesamte Satz geprüft und vorbereitet. Alle Ziele
bilden eine Transaktion: Scheitert ein Austausch, werden bereits ersetzte
Dateien exakt zurückgesetzt und neu angelegte Ziele entfernt. Die Retention
löscht nur verifizierte direkte Kindverzeichnisse des passenden Backup-Typs;
fremde Dateien, Symlinks, unvollständige Ordner und der gerade ausgewählte
Rollback-Sicherungspunkt bleiben unangetastet.

Nach der Verifikation des neuen Backups gelten zwei getrennte Zielgrenzen des
automatisch verwalteten Bestands: maximal drei System-Backup-Familien und
maximal drei Web-Installer-Sicherungen. Eine ruhende Daten-Nachsicherung gehört zu ihrem
Vollbackup und belegt keinen zusätzlichen Familienplatz. Das frisch erzeugte
Backup sowie ein für den Rollback ausgewähltes Backup zählen innerhalb der
drei Plätze, bleiben während ihrer Schutzbindung aber immer erhalten.

Bei einem aktiven Update- oder Recovery-Beleg bleibt die gesamte Retention ein
mutationsfreier Sicherheitsstopp. Sind in einem ansonsten freien
Wartungslauf ausnahmsweise mehr als drei gültige Familien gleichzeitig
geschützt, wird der Vorgang nicht abgebrochen: Ungeschützte Altbestände werden
soweit sicher möglich entfernt, die noch offene Grenze wird sichtbar gemeldet
und bei der nächsten sicheren Backup-Bereinigung erneut angewendet. Nicht
verifizierbare, fremde oder quarantänisierte Verzeichnisse werden niemals zur
Einhaltung einer bloßen Zahl zwangsweise gelöscht.

Die Drei-Generationen-Grenze reduziert den dauerhaften Speicherbedarf. Vor
einem Update wird weiterhin ein vollständiges neues Backup geschrieben; die
Grenze allein reduziert daher nicht die Schreibmenge dieses einzelnen Updates.

## Manuelles Backup

```bash
bash "$E3DC_INSTALL_PATH/e3dc-setup"
```

Wähle **`6) Backup erstellen / verwalten`**.

Das Untermenü „Backup-Verwaltung“ bietet vier Punkte:

- `1 = Vollständiges Backup erstellen` legt einen neuen verifizierten
  Sicherungspunkt an.
- `2 = Backup wiederherstellen` listet die vorhandenen verifizierten
  Sicherungspunkte zur Auswahl und startet danach den Rollback-Ablauf.
- `3 = Backup löschen` entfernt den gewählten Sicherungspunkt nach Bestätigung
  mit `ja`, einschließlich einer zugehörigen ruhenden Daten-Nachsicherung.
- `4 = Backup-Limit jetzt anwenden` wendet die Aufbewahrungsgrenzen (maximal drei
  System-Backup-Familien und drei Web-Installer-Sicherungen) sofort an und meldet,
  wie viele alte Sicherungen entfernt wurden.

## Konfigurationsstände und Tageshistorien

Die Minutenhistorie wird stündlich gesichert. Bei einem Neustart gehen höchstens die Sätze seit der letzten erfolgreichen Sicherung verloren. Eine Tagesdatei wächst durch Anhängen neuer Zeitpunkte und wird niemals durch eine kürzere Ramdisk-Historie ersetzt. Ein abgebrochener letzter Satz wird vor dem Ergänzen entfernt. Fehlt der Tagesanfang um mindestens eine Stunde, bleiben integrierte Tageswerte unbekannt statt 0; gültige Tageszähler bleiben erhalten.

Zusätzlich zu den vollständigen Update-Sicherungen führt das Webportal kleine
Konfigurationsstände und detaillierte Tageshistorien. Für diese Daten gelten
eigene Grenzen:

- Das Webportal legt vor jeder Speicherung, die die Konfiguration tatsächlich
  ändert, automatisch einen Konfigurationsstand unter
  `/var/www/html/data/config_backups` an. Dasselbe gilt vor einem Import
  („Upload“, im Rollback-Dialog als „Vor Import“ gekennzeichnet), vor einem
  Rollback („Vor Rollback“) und vor dem Anlegen oder Löschen zusätzlicher
  Parameter. Der Dialog „Konfigurations-Rollback“ listet diese Stände zur Auswahl.
- Die neuesten 20 eindeutig als automatisch erzeugt erkannten
  Konfigurationsstände bleiben erhalten. Ältere automatische Stände werden
  anhand des Datums im Dateinamen bereinigt; ein durch Update oder Restore
  veränderter Datei-Zeitstempel beeinflusst die Reihenfolge nicht. Ist die
  Bereinigung nach einer bestätigten Sicherung nur teilweise möglich, bleibt
  die Sicherung gültig und das Webportal zeigt den offenen Altbestand als
  Hinweis an.
- Mit **„Dauerhaft lokal sichern“** angelegte Konfigurationsstände werden nicht
  automatisch gelöscht. Dasselbe gilt für Migrationssicherungen, unbekannte
  Altnamen, Links und nicht sicher gebundene Dateien.
- Unter „System › Sicherung und Werkzeuge“, Karte „Konfigurationssicherung“ stehen zwei Downloads:
  „Einstellungen ohne Zugangsdaten“ entfernt Passwörter, Tokens, Standort und
  RSCP-Zugangsdaten, enthält aber weiterhin IP-Adressen und Gerätekennungen und
  ist nicht zum Teilen gedacht; für Forum und Support dient das Diagnosepaket der
  Installationszentrale. „Raw Download“ enthält alle Zugangsdaten, ist nur mit
  gesetzter Web-PIN verfügbar („Raw Download gesperrt“, solange keine PIN gesetzt
  ist) und verlangt eine Bestätigung. Beide Downloads liegen außerhalb dieser
  lokalen Rotation.
- Detaillierte Tagesdateien bleiben für 30 Kalendertage direkt auswählbar.
  Ein neu angelegtes Tagesarchiv wird ohne Überschreiben veröffentlicht. Ist
  der Tag bereits vorhanden, werden unter Dateisperre nur Sätze mit späterem
  Zeitpunkt angehängt. Bereits gesicherte Zeitpunkte bleiben erhalten; fehlende
  ältere Sätze werden nicht nachträglich eingefügt. Ein kürzerer oder währenddessen
  ausgetauschter Bestand ersetzt niemals die Tagesdatei.
  Ein älterer Tag wird nur gelöscht, wenn sein Datum gültig aus dem Dateinamen
  gelesen wurde und genau dieser Tag in `e3dc_stats.db` bestätigt vorhanden
  ist. Fehlt die Datenbank, die Tabellenzeile oder eine sichere Dateibindung,
  bleibt die Tagesdatei unverändert erhalten.

Die Langzeitansicht verwendet weiterhin die kompakten Tageswerte aus
`e3dc_stats.db`. Die minutengenaue Kurve eines einzelnen Tages ist nach Ablauf
der 30 Tage dagegen bewusst nicht mehr Teil des direkt vorgehaltenen Bestands.

## Umzug auf neue Hardware

Das Vollbackup ist an die Installation gebunden und kein Umzugsweg. Den Wechsel
auf ein anderes Gerät mit Konfiguration, Statistik, Historien und Lernmodell
beschreibt [Umzug auf neue Hardware](Umzug_neue_Hardware.md).
