# Update-Prozess

Updates werden ausschließlich über den Installer ausgeführt. Ein manuelles
`git pull` ist kein unterstützter Updateweg. Das `.git`-Verzeichnis einer
Nutzerinstallation ist für den regulären Ziel-Updater weder Voraussetzung noch
Updateautorität.

Der aktuelle Stable-Stand ist `v5.6.8a`. Das Dashboard startet ausschließlich
den root-eigenen Systemjob ohne freie Argumente. Die einzige Ausnahme ist
die tokengebundene Driftfreigabe. Dieser installiert den neuesten
veröffentlichten Stable-Stand oder repariert dieselbe Version. Der
Stable-Versionscheck ist nur eine Anzeige und keine Startfreigabe. Freie Pfade,
Release-Tags, Neuinstallationen und Rückfälle bleiben im Web gesperrt.

5.6.8a ist ein Korrekturupdate zu 5.6.8 (Laden aus PV-Überschuss bei
ausgeschalteter Speicherregelung, kurze Messlücken bei der experimentellen
Speicherregelung). Bestehende Installationen aktualisieren wie gewohnt über
**System Update** bzw. das [Docker-Update](#docker-update). Während des Updates
kein Fahrzeug anstecken. Ein fester Docker-Pin wird bewusst auf
`E3DC_IMAGE_TAG=v5.6.8a` geändert. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md).

5.6.8 ist ein Funktions- und Korrekturupdate zu 5.6.7 (Klimasteuerung für
Toshiba, Matter-Signale, Ubuntu 26.04, Wärmepumpe, neue Speicherregelung).
Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw.
das [Docker-Update](#docker-update). Während des Updates kein Fahrzeug
anstecken. Unter Ubuntu 26.04 dieses Update einmal über die Konsole ausführen,
falls die Weboberfläche es nicht starten kann. Ein fester Docker-Pin wird
bewusst auf `E3DC_IMAGE_TAG=v5.6.8` geändert. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md).

5.6.7 ist ein Korrektur- und Aufräumupdate zu 5.6.6 (Push-Benachrichtigungen,
E3DC-Wallbox, neue Speicherregelung). Bestehende Installationen aktualisieren
wie gewohnt über **System Update** bzw. das [Docker-Update](#docker-update).
Während des Updates kein Fahrzeug anstecken. Ein fester Docker-Pin wird bewusst
auf `E3DC_IMAGE_TAG=v5.6.7` geändert. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md).

5.6.6 ist ein Funktions- und Korrekturupdate zu 5.6.5 (Wallbox, Ladepläne,
Web-PIN, negative Börsenpreise, neue Speicherregelung). Bestehende
Installationen aktualisieren wie gewohnt über **System Update** bzw. das
[Docker-Update](#docker-update). Während des Updates kein Fahrzeug anstecken.
Ein fester Docker-Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.6.6` geändert.
Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md).

5.6.5 ist ein Funktions- und Korrekturupdate zu 5.6.4a (Börsenpreise des
Folgetags, PV-Einstellungen, neue Speicherregelung). Bestehende Installationen
aktualisieren wie gewohnt über **System Update** bzw. das
[Docker-Update](#docker-update). Während des Updates kein Fahrzeug anstecken.
Ein fester Docker-Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.6.5` geändert.
Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md).

5.6.4a ist ein Korrekturupdate zu 5.6.4 (Speichern im Config-Editor). Bestehende
Installationen aktualisieren wie gewohnt über **System Update** bzw. das
[Docker-Update](#docker-update). Während des Updates kein Fahrzeug anstecken.
Ein fester Docker-Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.6.4a` geändert.
Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md).

5.6.4 ist ein Funktions- und Korrekturupdate zu 5.6.3 (Marktplanung der
Direktvermarktung, SoC-Prognose, Verlaufsdiagramme). Bestehende Installationen
aktualisieren wie gewohnt über **System Update** bzw. das
[Docker-Update](#docker-update). Während des Updates kein Fahrzeug anstecken.
Bei eingeschalteter Direktvermarktung lädt der Speicher jetzt in den billigsten
Stunden mit PV-Überschuss; trifft die Prognose nicht ein, wird er an diesem Tag
nicht ganz voll. Ein gespeicherter Standard von 240 Minuten für
„Preisfenster-Vorlauf“ wird auf 720 gesetzt. Ein fester Docker-Pin wird bewusst
auf `E3DC_IMAGE_TAG=v5.6.4` geändert. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md).

5.6.3 ist ein Funktions- und Korrekturupdate zu 5.6.2 (kürzerer Installer,
Lastspitzenkappung an der Wallbox, Heizstab mit Wolkenpuffer). Bestehende
Installationen aktualisieren wie gewohnt über **System Update** bzw. das
[Docker-Update](#docker-update). Während des Updates kein Fahrzeug anstecken.
Der experimentelle Schalter „Wärme in die Gesamtplanung einbeziehen“ entfällt;
Tariffenster-Heizen und Negativpreis-Netzboost hängen nur noch an ihrem eigenen
Schalter. Ein laufender Heizstab läuft ohne Sonne nur noch aus einem
Wolkenpuffer des Akkus. Ein fester Docker-Pin wird bewusst auf
`E3DC_IMAGE_TAG=v5.6.3` geändert. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md).

5.6.2 ist ein Funktions- und Korrekturupdate zu 5.6.1 (Negativpreis-Laden im
Marktpfad, ruhiges Anheben am Hausanschluss, Tariffenster-Heizen ab
Fensterbeginn). Bestehende Installationen aktualisieren wie gewohnt über
**System Update** bzw. das [Docker-Update](#docker-update). Während des Updates
kein Fahrzeug anstecken. Der Negativpreis-Boost wirkt ab 5.6.2 nur bei
geöffnetem Marktpfad und einem Börsentarif; seine bisherigen Felder Preisgrenze,
Mindestdauer und SoC-Hysterese entfallen. Ein fester Docker-Pin wird bewusst auf
`E3DC_IMAGE_TAG=v5.6.2` geändert. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md).

5.6.1 ist ein Korrektur- und Funktionsupdate zu 5.6.0 (Wallboxmessung nur aus
der Box, Phasenschutz bei nicht folgender Box, Tariffenster-Heizen bei ladendem
oder gehaltenem Akku). Bestehende Installationen aktualisieren wie gewohnt über
**System Update** bzw. das [Docker-Update](#docker-update). Während des Updates
kein Fahrzeug anstecken. Die Wallboxleistung aus einem Shelly-Zähler oder aus
Home Assistant zählt ab 5.6.1 nicht mehr; eine reine Messwallbox bleibt über
„Wallbox-Leistung per MQTT“ mit dem Wallbox-Typ „Keine“ möglich. Ein fester
Docker-Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.6.1` geändert. Einzelheiten
stehen in den [Release Notes](../RELEASE_NOTES.md).

5.6.0 ist ein Funktions- und Korrekturupdate zu 5.5.9 (Hausanschluss ohne
Leistungsfaktor-Zuschlag, Wallboxen sinken statt zu stoppen, Schneeschalter je
Dachfläche, nächtliches Prognosetraining, Netzladen zum günstigsten Preis).
Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw.
das [Docker-Update](#docker-update). Während des Updates kein Fahrzeug
anstecken. Die Einstellung „Leistungsfaktor-Reserve Fremdlast“ entfällt; der
unter „Hausabsicherung“ eingetragene Anschlussstrom gilt ab 5.6.0 ohne diesen
Abschlag. Ein HA-Ersatzrechner übernimmt die Regelung nicht automatisch, auch
nicht bei eingeschaltetem „Auto-Failover“. Ein fester Docker-Pin wird bewusst
auf `E3DC_IMAGE_TAG=v5.6.0` geändert. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md).

5.5.9 ist ein Funktions- und Korrekturupdate zu 5.5.8 (Zugriff von außen nur mit
Web-PIN, Dashboard im Heimnetz ohne Anmeldung, einfacherer Wallbox-Start, Suche
in Einstellungen und Dokumentation, Einrichtungsstand). Bestehende
Installationen aktualisieren wie gewohnt über **System Update** bzw. das
[Docker-Update](#docker-update). Während des Updates kein Fahrzeug anstecken.
Wer die Oberfläche ohne Web-PIN über einen Domainnamen oder eine öffentliche
IP-Adresse öffnet, hat ab dem ersten solchen Zugriff 14 Tage Zeit, im
Config-Editor unter „System › Sicherheit und Zugang“ (früher „Sicherheit, Webansicht & Updates“) die Web-PIN zu setzen
oder „Domainzugriff ohne Web-PIN“ bewusst einzustellen; danach ist der Zugriff
gesperrt, im Heimnetz bleibt er frei. Für einphasige Fahrzeuge an festen
E3DC-Wallboxen ohne eigene Phasenumschaltung ein einphasiges Fahrzeugprofil
wählen. Ein fester Docker-Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.5.9` geändert.
Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md).

5.5.8 ist ein Funktions- und Korrekturupdate zu 5.5.7 (gemeinsamer
Anschlussrahmen für Akku-Netzladen und Wallbox, Markt-Netzladen mit Puffer und
spätem Hauptblock, Wallbox-Haltezone, PV-Prognose nach Erzeugungsstunden,
geschützte Geheimnisfelder). Bestehende Installationen aktualisieren wie gewohnt
über **System Update** bzw. das [Docker-Update](#docker-update). Während des
Updates kein Fahrzeug anstecken. Wer die Oberfläche ohne Web-PIN über einen
Domainnamen öffnet, sieht einen Hinweis; ab der nächsten Version ist dieser
Zugriff nur noch mit Web-PIN möglich. Im Config-Editor unter „Sicherheit,
Webansicht & Updates“ lässt sich die Web-PIN setzen oder „Domainzugriff ohne
Web-PIN“ bewusst einstellen. Ein fester Docker-Pin wird bewusst auf
`E3DC_IMAGE_TAG=v5.5.8` geändert. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md).

5.5.7 ist ein Funktions- und Korrekturupdate zu 5.5.6 (Hausabsicherung aus dem
E3DC-Systemwert, „Sofort bis Preislimit“ ohne Ladeplan, Netzladeplanung mit
bekannten Preisen, Prognose bei Quellenausfall, Dimplex-Temperaturen).
Bestehende Installationen aktualisieren wie gewohnt über **System Update** bzw.
das [Docker-Update](#docker-update). Während des Updates kein Fahrzeug
anstecken. Danach im Config-Editor unter „Netz & Tarif › Hausanschluss“ (früher „Wallbox & Fahrzeug“) die
Hausabsicherung prüfen: Ohne eigenen Wert und ohne Systemwert ist kein Netzladen
möglich. Der Docker-Host-Helfer benötigt Docker Compose ab 2.17. Ein fester
Docker-Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.5.7` geändert. Einzelheiten
stehen in den [Release Notes](../RELEASE_NOTES.md).

5.5.6 ist ein Funktions- und Korrekturupdate zu 5.5.5c (gemeinsamer
Wallbox-Regelkern, Hausanschluss je Phase aus den Phasenwerten des
E3DC-Leistungsmessers, neustartfeste Pause, Not-Aus und Ladepunktsperre,
Speicher-Netzladen und Wärmepumpen-PV-Boost). Bestehende Installationen
aktualisieren wie gewohnt über **System Update** bzw. das
[Docker-Update](#docker-update); eine Konfigurationsänderung ist nicht nötig.
Die entfallenen Einstellfelder für Phasenwechsel bleiben in der Konfiguration
gespeichert, werden aber nicht mehr ausgewertet. Der E3DC-WebSocket-Dienst ist
entfernt: Bei Bare Metal stoppt und entfernt das Update ihn und die
mitgelieferte Apache-Weiterleitung `/ws` erst nach bestätigtem Start der neuen
Version; eigene Anwendungen vorher auf die MQTT-Topics des MQTT-Hubs umstellen.
Ein fester Docker-Pin wird bewusst auf `E3DC_IMAGE_TAG=v5.5.6` geändert.
Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md).

5.5.5c ist ein Sicherheitsupdate zu 5.5.5b: Das Docker-Image enthält PHP 8.2.35
mit den Korrekturen für die kritischen Lücken CVE-2026-109618 und
CVE-2026-109619; die Funktionen sind unverändert. Docker-Installationen
aktualisieren wie gewohnt über das [Docker-Update](#docker-update). Bei
Installationen direkt auf dem Raspberry Pi stammt PHP aus dem Betriebssystem:
Nach dem **System Update** zusätzlich `sudo apt update` und `sudo apt upgrade`
ausführen und danach `sudo systemctl restart apache2`; behoben ist die Lücke ab
PHP 8.4.27 (Debian 13) bzw. 8.2.35 (Debian 12). Meldet apt „dpkg was
interrupted“, vorher `sudo dpkg --configure -a` ausführen. Einzelheiten stehen
in den [Release Notes](../RELEASE_NOTES.md).

5.5.5b ist ein Korrekturupdate zu 5.5.5a (Wärmepumpe und Heizstab bei
unbekanntem Ladezustand des Hausakkus, Modellauswahl für die E3/DC Multi Connect
II, neutrale Standortvorgabe für die PV-Prognose). Bestehende Installationen
aktualisieren wie gewohnt über **System Update** bzw. das
[Docker-Update](#docker-update); eine Konfigurationsänderung ist nicht nötig.
Wer eine Multi Connect II betreibt, wählt danach im Config-Editor im Feld
„Modell“ „Multi Connect II“; ohne eigenen Standort unter „Standort &
PV-Prognose“ gilt die neutrale Vorgabe. Der bisherige E3DC-WebSocket-Dienst wird
mit Version 5.5.6 entfernt. Einzelheiten stehen in den [Release
Notes](../RELEASE_NOTES.md).

5.5.5a ist ein Korrekturupdate zu 5.5.5 (Wallbox-Stromregelung und einphasiger
Wiederanlauf, Flatter-Korrektur der experimentellen zentralen PV-Aufteilung,
native E3DC-Wallbox, Schutzfälle in Speicherregler und
Wärmepumpen-Energy-Manager). Bestehende Installationen aktualisieren wie gewohnt
über **System Update** bzw. das [Docker-Update](#docker-update); eine
Konfigurationsänderung ist nicht nötig, und es gibt keine neuen Einstellungen,
Dienste oder Dateiformate. Experimentelle Funktionen bleiben so eingestellt, wie
sie sind. Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt.
Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md).

5.5.5 ist ein Funktions- und Korrekturupdate (Lastprognose aus dem Verlauf,
Wallbox- und Wärmepumpenregelung, openWB mit Benutzerkonto, MQTT-Wärmepumpe,
zwei Klima-Messpunkte). Bestehende Installationen aktualisieren wie gewohnt über
**System Update** bzw. das [Docker-Update](#docker-update); eine
Konfigurationsänderung ist nicht nötig. Neue experimentelle Funktionen bleiben
ausgeschaltet. Die Lastprognose wird beim nächsten Prognoselauf mit dem neuen
Verfahren trainiert. Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6
entfernt. Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md).

5.5.4 ist ein Funktions- und Korrekturupdate (Installationszentrale, Wallbox-
und Wärmepumpenregelung, Heizstab, Tagesstatistik nach Energiebilanz,
experimentelle Kostenhistorie). Bestehende Installationen aktualisieren wie
gewohnt über **System Update** bzw. das [Docker-Update](#docker-update); eine
Konfigurationsänderung ist nicht nötig. Der Hausverbrauch der Tagesstatistik
wird ab dem Update nach der Energiebilanz berechnet; die Nachberechnung
vergangener Tage steht in `Statistik_Wartung.md`. Steht „Automatik darf steuern“
auf Aus, schaltet der Heizstab-Dienst nicht mehr. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md). Für ein Update von 5.5.3b oder älter
gelten zusätzlich die folgenden Hinweise zu 5.5.3c.

5.5.3c ist ein Korrekturupdate für die Einrichtung des Energy Managers bei einer
Neuinstallation. Bestehende Installationen aktualisieren wie gewohnt über
**System Update** bzw. das [Docker-Update](#docker-update); eine
Konfigurationsänderung ist nicht nötig. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md).

5.5.3b ist ein Korrekturupdate für die Neuinstallation auf Bare Metal (Bookworm
und Trixie). Bestehende Installationen aktualisieren wie gewohnt über
**System Update** bzw. das [Docker-Update](#docker-update); eine
Konfigurationsänderung ist nicht nötig. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md). Für ein Update von 5.5.3 oder älter gelten
zusätzlich die folgenden Hinweise zu 5.5.3a.

5.5.3a ist ein Korrekturupdate für Docker-Installationen mit
Wärmepumpen-Steuerung: Nach einem Neustart desselben Containers blieben die
Regeldienste gestoppt. Das Update läuft wie gewohnt über **System Update** bzw.
das [Docker-Update](#docker-update); eine Konfigurationsänderung ist nicht
nötig. Startet der Container bereits in einer Schleife mit „Private
Laufzeitdaten konnten nicht sicher migriert werden“, auf dem Host
`sudo docker compose pull` und danach `sudo docker compose up -d` ausführen.
Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md). Für ein Update
von 5.5.2 oder älter gelten zusätzlich die folgenden Hinweise zu 5.5.3.

5.5.3 korrigiert die Zeitbasis der E3/DC-Historie und die Tagesbilanz, behebt eine dauerhaft gesperrte Wärmepumpen-Startfreigabe bei Stiebel ISG mit SG-Ready und gibt der Lastspitzenkappung Vorrang vor dem Tarif-Halt. Neu sind das experimentelle Tariffenster-Heizen (Standard Aus), eine Wärmepumpen-Vorschau mit Pumpensignalen und Hover-Texte für alle Felder im Config-Editor. Das Update benötigt keine Konfigurationsänderung. Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md). Für ein Update von 5.4.x gelten zusätzlich die Hinweise zu 5.5.0a und 5.5.0 weiter unten.

5.5.0a ist ein Sicherheitsupdate für die Web-PIN: Die Sperre nach
Fehlversuchen gilt jetzt auch für den API-Zugriff per Header. Das Update läuft
wie gewohnt über **System Update** bzw. das [Docker-Update](#docker-update);
eine Konfigurationsänderung ist nicht nötig. Einzelheiten stehen in den
[Release Notes](../RELEASE_NOTES.md) und der
[API-Dokumentation](API_Documentation.md). Für ein Update von 5.4.x gelten
zusätzlich die folgenden Hinweise zu 5.5.0.

5.5.0 bringt unter anderem das Startfenster und den messbasierten einphasigen
Stromdeckel der openWB Pro, zeitgerichtetes Netzladen des Speichers mit
Ladeprofil, die Bluelink-Anmeldung mit Benutzer und Passwort sowie je Datei
komprimierte Backups. Bare-Metal-Installationen mit 5.4.4c bis 5.4.6d zeigen
den Hinweis auf 5.5.0 wegen eines Fehlers ihrer Update-Prüfung nicht an;
**System Update** startet das Update trotzdem. Eine Docker-Installation mit
5.4.x zeigt grundsätzlich keinen Versionshinweis; für den Wechsel auf 5.5.0
gilt der Abschnitt [Docker-Update](#docker-update). Rückfallhinweise stehen in
[Rollback](Rollback.md) und in den [Release Notes](../RELEASE_NOTES.md).

5.4.6c ergänzt die begrenzte Wallbox-Phasenerkennung und geschützte Luxtronik-PV-Aufträge. Vor optionalen PV-Boosts müssen das elektrische Leistungsprofil und die erlaubten Überbrückungskontingente im Config Editor eingetragen sein. Die [Luxtronik-Dokumentation](Luxtronik.md) erklärt die Einrichtung. Die Docker-Start- und Host-Updatekorrekturen sind weiterhin enthalten. Die seit 5.4.6 verwendete
unprivilegierte EMS-Laufzeit und der optionale Bridge-Betrieb bleiben erhalten. Vor dem Imagewechsel den tatsächlich verwendeten
Host-Updater aktualisieren, einschließlich einer gegebenenfalls direkt im
Compose-Ordner vorhandenen Kopie. Ein Containerimage ersetzt diese Hostdatei
nicht. Der aktuelle Helfer bereitet bei einem Rückfall auf ältere Root-Images
die privaten Daten vor. Aus Bridge zuerst dieselbe aktuelle Runtime-Version
im Hostprofil neu aufbauen und ihren gesunden Start prüfen; erst danach den
regulären Rückfall auf das ältere Root-Image durchführen.

Benötigte Docker-Volumes bei gestopptem Container mit erhaltenen numerischen
Eigentümern und Dateirechten auf dem Host sichern. Container-Neuerstellungen
bei beendeter Fahrzeugladung und ohne laufenden Phasenwechsel durchführen;
private Wallbox-Steuerzustände überleben weiterhin nur einen Neustart
desselben Containers. Einzelheiten stehen in der
[Docker-Dokumentation](Docker_Dokumentation.md) und den
[Release Notes](../RELEASE_NOTES.md).

Während der Webserver für den Dateiaustausch nicht erreichbar ist, zeigt die
Ansicht nur den letzten bestätigten Schritt. Ein unbekannter Abschluss bleibt
unbestätigt. Nach erfolgreichem Update bitte die Seite neu laden. Eine vorher
bereits geöffnete ältere Ansicht kann bis dahin noch die bisherige Statusmeldung
zeigen. Die vollständigen Änderungen stehen in den
[Release Notes](../RELEASE_NOTES.md).

Seit 5.4.5a verwendet der Simple-Stable-Updater vor einem neuen Backup oder
Dateiaustausch unter dem bereits gehaltenen systemweiten Update-Lock den
vollständigen, an die konkrete Installation gebundenen Recovery-Resolver.
Eine vollständig belegte Unterbrechung während der Vorbereitung vor
dem eigentlichen Updatejournal kann dadurch sicher abgeschlossen oder bereinigt
werden. Aus einem Dateinamen oder dem bloßen Vorhandensein eines Restes entsteht
keine Fortsetzungs- oder Löschautorität.

Ist der Zustand fremd, widersprüchlich, unvollständig oder bereits weiter
fortgeschritten, endet der neue Releasewechsel fail-closed vor seinem eigenen
Vollbackup und Dateiaustausch. Recovery-Dateien, Backups und
Startschutz-Einträge dürfen nicht manuell gelöscht werden. Starte den
offiziellen Stable-Updater erneut; bleibt er gesperrt, sichere die vollständige
Ausgabe und behebe ausschließlich die dort konkret genannte Ursache.

5.4.5 führt die reguläre Worker-Bereinigung noch innerhalb des aktiven
Funktionskontexts aus. Dadurch bleibt der erfolgreiche Abschluss unter
`set -u` frei von der nachgelagerten Meldung
`worker_cleanup_started: unbound variable`; frühe Fehler und Signale werden
weiterhin vom bestehenden EXIT-Trap behandelt.

5.4.4i setzt im Web-Launcher und im Community-Bootstrap vor allen steuernden
Dateitypprüfungen eine feste C-Locale. Der über `systemd-run` gestartete Worker
erhält dieselbe Umgebung ausdrücklich. Lokalisierte `stat`-Ausgaben können
zulässige root-kontrollierte Pfade damit nicht mehr fälschlich ablehnen;
Eigentümer-, Modus-, Symlink-, Hardlink- und Pfadprüfungen bleiben wirksam.

Der enthaltene Stand aus 5.4.4h bestätigt Dispatcher und Worker gegenseitig über aktive systemd-Unit,
MainPID, Prozess und root-kontrollierten Laufzeitstatus. Erst danach beginnen
Ziel-Updater und Produktpfad. Der installierte Dispatcher löst auch Release
und Download erst danach auf; der eigenständige Community-Bootstrap darf das
private Zielrelease vorab binden, führt es aber noch nicht aus. Bleibt die
Startbestätigung aus, nennt die Oberfläche den konkreten Grund und den
Reparaturweg. Nach bestätigtem Ausführungsbeginn wird ein harter Prozessverlust
nicht als unveränderte Anlage gemeldet; Protokoll, Backup, Rücklauf und
Abschlussstatus müssen dann vor einem erneuten Start geprüft werden.

Der enthaltene Stand aus 5.4.4g reduziert redundante I/O im weiterhin vollständig verifizierten
Backup- und Umschaltpfad. Die Oberfläche weist Sicherung, kurze kontrollierte
Unterbrechung, Dateiaustausch/Rechte und Wiederanlauf getrennt aus, toleriert
die erwartbare Apache-Unterbrechung beim Update und zeigt genau einen
abschließenden Erfolgsstatus. Nach dem bestätigten Wiederanlauf werden die
Grenzen von drei verifizierten System-Backup-Familien und drei Web-Sicherungen
erneut angewendet; unbekannte oder nicht verifizierbare Bestände werden nicht
gelöscht und eindeutig benannt.

## Normales Update

Der bevorzugte Weg ist der Update-Button der Weboberfläche. Weboberfläche,
Installer-Menü und Konsole starten denselben root-eigenen Hintergrundauftrag.
Der lokale Git-Stand ist keine Updateautorität. Vor Backup oder Dienststopp
vergleicht der Updater jedoch die tatsächlich betriebenen Produktdateien mit
einem belegten veröffentlichten Ausgangsstand und dem Zielrelease. Bereits
zielgleiche oder unveränderte Dateien laufen ohne Rückfrage weiter. Nur die
exakt benannten inhaltlichen Abweichungen benötigen eine bewusste Bestätigung;
ist kein verlässlicher Ausgangsstand belegbar, wird das ebenso klar benannt.
Unmittelbar vor dem Dateiaustausch erfolgt nach Writer-Ruhe derselbe Vergleich
erneut. Eine zwischenzeitlich veränderte Datei stoppt, statt still überschrieben
zu werden. Erst danach erstellt beziehungsweise verwendet der Ziel-Updater das
Vollbackup, sichert nach dem kurzen Dienststopp die nun ruhenden veränderlichen
Daten nach, tauscht Dateien, Rechte, Core-Units und Launcher aus und startet die
benötigten Dienste neu. Solange die Dienste stehen, regelt E3DC-Control keine
Wallbox; eine Box mit eigenem Ladestrom, etwa eine openWB Pro, kann ein in dieser
Zeit angestecktes Fahrzeug mit ihrem zuletzt gesetzten Strom laden. Während des
Updates deshalb kein Fahrzeug anstecken; das Update-Fenster nennt das ebenfalls.
Die unterschiedlichen Web-Launcher aus 5.4.4a, 5.4.4b
und 5.4.4c werden direkt unterstützt: Fehlen spätere Übergabeparameter, lädt der
commitgebundene Ziel-Bootstrap den vollständigen Releasebaum selbst und prüft
Tag und Commit erneut.

Nach einmaliger Installation des gemeinsamen Dispatchers kann der Auftrag auch
direkt auf der Konsole gestartet werden:

```bash
sudo /usr/local/sbin/e3dc-web-update-launcher
```

Der Befehl kehrt nach Annahme des Auftrags zurück. Status und Protokoll laufen
unabhängig vom SSH-Fenster weiter:

```bash
systemctl status --no-pager e3dc-web-update.service
journalctl -fu e3dc-web-update.service
```

Direkter Ziel-Updater, Weboberfläche, Konsole und Installer-Menü teilen den
Lock `/run/lock/e3dc-control/update.lock`. Sichere root-eigene Altbestände mit
Verzeichnismodus `0755` und Dateimodus `0644` werden vor jeder Produkt- oder
Dienständerung auf `0700`/`0600` normalisiert. Unsichere Verzeichnisse,
Symlinks, Mehrfachlinks oder fremd beschreibbare Knoten stoppen kontrolliert
vor der Mutation. Ist der Lock belegt, wartet E3DC-Control nicht in einer
Neustartschleife, sondern fordert dazu auf, den laufenden Update- oder
Backupauftrag zuerst abzuschließen.

Vor dem Vollbackup und erneut unmittelbar vor dem Dienststopp prüft der
Updater den freien Platz in `/run`. systemd lädt geänderte Dienstdefinitionen
(`systemctl daemon-reload`) nur, wenn dort mindestens 16 MB frei sind. Liegt der
freie Platz darunter, endet das Update mit `E3DC-UPD-RUN-SPACE-001`, bevor
Dienste gestoppt oder Dateien ersetzt werden; knapp darüber erscheint nur eine
Warnung. Abhilfe bis zum nächsten Neustart:

```bash
sudo mount -o remount,size=384M /run
```

Danach das Update erneut starten. npm-Abhängigkeiten optionaler Module wie der
Matter-Bridge bereitet der Updater auf der Festplatte unter
`/var/cache/e3dc-control/update-npm-staging` vor, nicht im heruntergeladenen
Release unter `/run`, und entfernt diesen Arbeitsbereich nach dem Update wieder.
Scheitert `systemctl daemon-reload`, versucht der Updater es nach kurzer
Wartezeit einmal erneut und nennt bei einem Abbruch die Ausgabe von systemctl.

### Ubuntu 26.04: abgeschotteter Webserver

Unter Ubuntu 26.04 sperrt der Apache-Dienst des Betriebssystems den Zugriff auf
sudo. Update, Rechte-Reparatur, Modulinstallation und Dienststeuerung über die
Weboberfläche scheitern dann, obwohl die Freigaben stimmen; die Regelung läuft
weiter. Installation und Update erkennen diese Sperre und legen die Zusatzdatei
`/etc/systemd/system/apache2.service.d/e3dc-control.conf` an. Sie gibt nur die
sudoers-Dateien, `/proc` und den Schreibzugriff auf den Installationsordner frei;
die übrige Abschottung und eigene Zusatzdateien bleiben bestehen. Auf Systemen
ohne diese Sperre entsteht keine Datei.

Ist die Sperre noch wirksam, das Update einmal über die Konsole ausführen (siehe
Rettungsweg unten). Danach funktioniert die Weboberfläche wieder.

### Rettungsweg für heterogene Altinstallationen

Für heterogene Altinstallationen wird genau **eine Datei** benötigt:
`e3dc-update-bootstrap`. Sie kann über den Community-Beitrag oder aus dem
offiziellen Repository heruntergeladen und anschließend an einen beliebigen Ort
auf den Raspberry Pi kopiert werden. Im Verzeichnis der Datei genügt:

```bash
sudo /bin/sh ./e3dc-update-bootstrap
```

Ein `chmod`, ein fester Installationspfad und weitere Argumente sind nicht
nötig. Der Aufruf startet den veröffentlichten Updatepfad in einem
root-kontrollierten Hintergrundauftrag. Dieser ermittelt Installationsordner,
Installationsbenutzer und Anlagenrolle aus dem laufenden System. Werden auf
einer Anlage in derselben maßgeblichen Evidenzstufe mehrere Installationen
gefunden, listet der Auftrag die Kandidaten auf und stoppt, statt eine davon zu
raten.

Der Start gibt die Befehle für Status und Protokoll aus; das Terminal kann
danach geschlossen werden. Die Community-Datei wird zuerst kopiert und dann
mit `sudo /bin/sh` gestartet; sie wird nicht über eine Pipe direkt aus dem
Netz als Root ausgeführt.

Der kleine Bootstrap ermittelt den aktuellen veröffentlichten Stable-Tag samt
Commit, lädt dessen Installer und führt **nicht** den vorhandenen Alt-Updater
aus. Ein sicherer kanonischer Rollenanker hat Vorrang; nur wenn er fehlt, wird
eine eindeutige vorhandene Konfiguration als Fallback verwendet. Ein
widersprüchlicher Rollen- oder Installationsbestand stoppt mit Diagnose.

Die vorhandene `.git`-Fläche ist dabei keine Eingangsbedingung. Der Ziel-Updater
liest weder ihre Rechte noch ihren Index oder ihre lokale Historie als
Updateautorität und muss sie für den Releasewechsel nicht neu aufbauen.
Gesichert werden die tatsächlich betriebenen Produkt-, Konfigurations- und
Betriebsdateien, nicht ein möglicherweise beschädigter Git-Zwischenspeicher.

Die Driftprüfung umfasst exakt die im Zielrelease ersetzten Produktdateien und
die veröffentlichte Löschliste. Eine bereits fehlende Altdatei ist kein Drift;
unbekannte Dateien außerhalb dieser Projektion bleiben unangetastet. Die
Bestätigung ist an Zielrelease, Ausgangsstand, konkrete Dateiliste und deren
Fingerabdrücke gebunden. Sie wird dem root-eigenen Auftrag einmalig über eine
geschützte Laufzeitdatei übergeben, nicht über Argumente, Umgebung oder Log.
Nach Writer-Ruhe wird die Liste unmittelbar vor dem Austausch nochmals
inhaltlich geprüft. Neue oder geänderte Abweichungen erfordern eine neue
Bestätigung.

`UPDATE_POLICY.json` behält für ältere Leser die Strategie
`local_product_changes: replace_after_backup`. Die ergänzenden Felder
`local_product_change_preflight` und `local_product_change_confirmation`
beschreiben den davor liegenden, rein lesenden und tokengebundenen
Driftvertrag ausdrücklich. Ohne dessen grünes Ergebnis beginnt weder das
Vollbackup noch der Dateiaustausch.

Der Ziel-Updater erstellt zuerst das Vollbackup bei laufenden Diensten. Danach
stoppt er die betroffenen Dienste genau einmal kurz, sichert die ruhenden
veränderlichen Daten nach, projiziert Release-Dateien, Rechte, Core-Units und
Launcher und startet die Dienste neu. Abweichende Besitzer oder Modi bekannter
Produktdateien sind zu reparierender Altbestand und kein eigener Abbruchgrund.
Eine mehrdeutige laufende Installation, ein fehlgeschlagenes Backup, ein nicht
verfügbarer Release, fehlende Root- oder Schreibrechte und ein nicht startender
Pflichtdienst bleiben klare Stopps mit konkreter Lösungsausgabe.

### Reine Rechtereparatur ohne Releasewechsel

„Rechte prüfen und reparieren“ ist ein eigener, eng begrenzter Auftrag. Er
erstellt kein Vollbackup, installiert kein Release und startet keine
Regelungsdienste neu. Unveränderte veröffentlichte Produktdateien werden sofort
auf ihren vorgesehenen Besitzer und Modus gebracht. Lokal inhaltlich geänderte
Produktdateien bleiben im ersten Lauf unangetastet und werden vollständig
aufgelistet. Die Bestätigung ist fünf Minuten gültig, einmalig und an den
root-eigenen Rechtevertrag, die exakte Pfadliste sowie alle relevanten
Datei-Fingerprints gebunden. Das Token wird ausschließlich über stdin an den
festen Bestätigungsmodus übergeben. Erst danach werden ausschließlich die
Metadaten dieser bestätigten Dateien repariert; ihr Inhalt bleibt unverändert.
Laufzeit-, Daten- und Ramdisk-Pfade folgen weiterhin ihren eigenen
Rechteverträgen.

### Aktiver Storage-Notfall-Latch

Ein aktiver Storage-Notfall-Latch ist monoton: Update, Rückfall und
Deinstallation dürfen den gestoppten Speicher-Writer nicht versehentlich wieder
starten. Ein root-eigener systemd-Startschutz außerhalb des Releasebaums bindet
dieses Veto auch für einen älteren Rückfallstand. Der Ziel- beziehungsweise
Rückfalldienstsatz wird unter aktivem Latch ohne Storage Manager geprüft; alle
anderen Pflichtdienste bleiben erforderlich. Die Schutzartefakte werden erst
nach einem bewusst bestätigten Latch-Reset und einem erneuten kontrollierten
Bereinigungslauf entfernt.

Ein vorhandener Altregler wird vor dem Dateiaustausch nur gestoppt. Erst nach
dem bestätigten Start des neuen, zur Anlagenrolle passenden Dienstsatzes wird
er deaktiviert. Scheitert der Wechsel nach begonnener Produktmutation, stellt
der Ziel-Updater zuerst das Vollbackup und danach die neuere ruhende
Daten-Nachsicherung wieder her; erst anschließend startet er den exakt zuvor
aktiven Dienstsatz. Ein bereits bestätigter Zielstand wird bei einem
späteren Bereinigungsfehler nicht zurückgesetzt. Bei HA startet ausschließlich
der HA-Manager die verwalteten
Dienste. Deren lokales systemd-Starttor akzeptiert im HA-Betrieb nur eine
gültige Owner-Lease. Standalone-Dienste erhalten weder dieses Starttor noch
eine Abhängigkeit vom HA-Dienst. Im Shadow-Betrieb bleiben lokale Regel- und Watchdog-Dienste
gestoppt.

Ein vorhandener alter `wp-manager.service` wird beim Wechsel vollständig auf
`energy_manager.service` übertragen: War die alte Unit aktiv, wird die neue
Unit projiziert, gestartet und als Pflichtdienst geprüft. War sie nur
aktiviert, wird die neue Unit ebenfalls nur aktiviert. Erst nach dem
bestätigten Zielstand wird die alte Unit deaktiviert.

**Übergang aus 5.4.4a bis 5.4.4c:** Die drei veröffentlichten Web-Launcher
reichen unterschiedliche Teilverträge weiter. 5.4.4d erkennt diese gebundenen,
root-privaten Einstiege und vervollständigt den Zielrelease selbst. Der
Ein-Datei-Bootstrap übernimmt bei älteren Bare-Metal-Installationen das
Update, wenn der Web-Launcher fehlt, beschädigt ist oder nicht starten kann.
Beim normalen Übergang aus 5.4.4a bis 5.4.4c startet der Web-Launcher das Update.

### Übergang aus älteren 5.4.2-Beständen

5.4.3i bindet den lokalen Installationsnutzer im Legacy-Zielübergang aus der
kanonischen Repository-Eigentümerstruktur, prüft Nutzer und Repository
unmittelbar vor dem Kindstart erneut und reicht die Bindung ausdrücklich an den
versiegelten Ziel-Finalizer weiter. Die lokale `installer_config.json` ist
bewusst kein Bestandteil dieses unveränderlichen Snapshots und muss dort nicht
vorhanden sein. Root, `www-data`, fremde Konten und ein ausgetauschtes
Repository bleiben harte Abbruchgründe.

5.4.3j schließt zusätzlich exakt den flaglosen, root-eigenen Ziel-Snapshot des
alten 5.4.2d-Aufrufers. Dieser Aufrufer entfernt `E3DC_BOOTSTRAP_USER`, bevor
der Ziel-Finalizer startet. Fehlt die Variable in diesem eng gebundenen
Altübergang, darf der Zielcode den Installationsnutzer erst nach dem Root-Lock
aus dem übereinstimmenden Eigentümer von Repository und `.git` ermitteln.
Beide Pfade und das lokale Benutzerkonto werden unmittelbar vor dem Finalizer
erneut geprüft. Ein bereits gesetzter Nutzerwert wird nicht ersetzt, muss aber
exakt dem gebundenen Repository-Eigentümer entsprechen. Root, `www-data`,
unterschiedliche oder fremde Eigentümer und ein abweichender Nutzerwert bleiben
gesperrt; nach dem Finalizer wird die Aufruferumgebung exakt auf ihren vorherigen
Zustand zurückgesetzt.

5.4.3k schließt zusätzlich den älteren nativen
`--target-updater-handoff`, der `E3DC_BOOTSTRAP_USER` ebenfalls vor seinem
root-eigenen Ziel-Snapshot entfernt. Dieser Einstieg und der bereits in
5.4.3j gebundene flaglose Snapshot dürfen den Installationsnutzer erst nach
dem Root-Lock aus demselben gültigen Nicht-Root-Eigentümer von Repository und
`.git` binden. Nach der Bindung des versiegelten Snapshots werden Repository,
`.git`, lokales Benutzerkonto und Nutzerwert unmittelbar vor dem ersten
Import aus dem Zielcode erneut geprüft. Die fail-closed Grenzen und alle
übrigen Härtungen aus 5.4.3j bleiben unverändert.

### 5.4.4f: PV-Kurvenstart, Backup-Grenze und klare Rechteprojektion

5.4.4f berücksichtigt im Modus `PV-Kurve ruhig` belegten physischen
PV-Überschuss bereits vor der sanften Anfahrrampe. Die Freigabe bleibt durch
Speicherbudget, physischen Überschuss, gemeinsames Wallboxbudget sowie
Hausanschluss-, Fahrzeug- und Hardwaregrenzen gedeckelt; Netzladen oder eine
zusätzliche Batterieentladung werden dadurch nicht freigegeben.

Die Weboberfläche leitet eine zweite Wallbox nicht mehr aus der Gerätefamilie
`Multi` oder einem veralteten Typ-Fallback ab. Dafür sind eine positive
Konfiguration oder frische Detaildaten mit Ladepunkt 2 nötig; ein ausdrücklich
konfiguriertes WB2-`Aus` gewinnt vor alten Detail-, Slot-, Typ- und
Prioritätswerten.
Fehlende, zu kurze, ungültige oder planfremde SoC-Prognosen werden benannt;
eine ersetzende Direktvermarktungsaktion erscheint als geplant, angefordert
oder bestätigt wirksam. Die bestätigte Wirkung verlangt einen kanonischen,
konsistenten Effektvertrag mit exakt derselben aktuellen Planrevision und
passendem Effektstatus; andernfalls bleibt sie unbelegt.

Nach der Releaseprojektion stellt der Ziel-Updater für eine beibehaltene
`external_pv_topology.json` den Installationsnutzer, die Webgruppe und den
gemeinsamen Lesemodus `0664` wieder her. Die übrigen Konfigurations- und
Geheimnisdateien behalten ihre strengeren Rechteverträge.

Auch Matter-Resettransaktionen bleiben von der Releaseprojektion getrennt:
Die festen Prepare-, Quarantäne- und Receipt-Namen sowie jeder Knoten unter dem
reservierten Präfix `.matter-storage-reset-stage-*` werden weder ersetzt noch
bereinigt oder durch die allgemeine Rechteprojektion verändert.

Der root-eigene private Downloadbereich bleibt während Download und Vorbereitung mit
`0700`/`0600` privat. Beim Cutover übernimmt der Ziel-Updater diese Quellmodi
nicht mehr in den betriebenen Produktbaum, sondern setzt dort einen expliziten
Live-Vertrag: Verzeichnisse `0755`, normale Produktdateien `0644` und echte
Startskripte mit Interpreterzeile `0755`, jeweils als Installationsnutzer und
Webgruppe. Danach
werden die spezielleren Metadatenverträge für Konfigurationen, Zugangsdaten und
Laufzeitdaten erneut angewendet.

Vor dem Dienststart müssen die PHP-Pfadauflösung und die Installer-Importkette
in einer bereinigten Umgebung als `www-data` exakt den gebundenen
Installationspfad lesen können. Die Webprobe verwendet auf Bare Metal wie die
Installationszentrale `/usr/bin/python3`; die private Service-Pythonumgebung
bleibt dem Installationsnutzer vorbehalten. Ein Fehler beendet den Cutover
nicht grün, sondern aktiviert den bestehenden Rücklauf aus Vollbackup und
ruhender Daten-Nachsicherung.

Liegt die Installation direkt oder verschachtelt unter einem privaten
Home-Pfad, prüft der direkte Bootstrap-Ziel-Updater bereits vor Vollbackup,
Dienststopp und Produktmutation, ob `www-data` alle echten Pfadvorfahren eng
traversieren kann. Owner-private, nicht-setgid Vorfahren bindet er erst nach
der Produktprojektion an die Webgruppe und ergänzt nur deren Traversierrecht;
bei einem Rückfall stellt er diese Metadaten wieder her. Der veröffentlichte
Legacy-Fullpfad führt dieselbe sichere Korrektur als eigenständige Vorstufe aus.
Eine bereits vorhandene gezielte POSIX-ACL für `www-data` wird in beiden Wegen
ohne Mutation akzeptiert. Gemeinsam genutzte oder setgid Vorfahren werden ohne
diese ACL vor der Produktmutation mit einer konkreten Anleitung gesperrt;
globales `Other-Execute`, Auflisten, Lesen und Schreiben werden nicht
freigegeben. Installationen außerhalb des Homes, insbesondere unter `/opt`,
ändern dafür keine Home-Rechte.

Der Zielbestand beträgt maximal drei automatisch verwaltete
System-Backup-Familien und separat maximal drei Web-Installer-Sicherungen. Die ruhende
Daten-Nachsicherung gehört zu ihrem Vollbackup. Das neue und ein aktuell für
den Rückfall gebundenes Backup zählen innerhalb der drei Plätze; nach
bestätigtem Update wird das nur noch für den Rücklauf benötigte Overlay sicher
entfernt. Mehrere geschützte Backups führen nicht zum Abbruch oder zu einer
erzwungenen Löschung und dürfen die Zielgrenzen vorübergehend überschreiten:
Ungeschützte Altbestände werden soweit sicher möglich entfernt, eine offene
Zielgrenze wird gemeldet und später erneut angewendet.

Im Vollbackup und in der ruhenden Daten-Nachsicherung liegen Dateien ab 4 KiB
aus Programmbaum und Datenverzeichnissen – darunter Historien,
Langzeitdatenbank, V4-Konfiguration und Matter-Storage – sowie die
Prognosebelege gzip-komprimiert; Units, `/etc/e3dc-control` und einzeln
gesicherte Dateien wie `e3dc.config.txt` bleiben unveränderte Kopien (siehe
`doc/Backup.md`).

Jeder Release-Wechsel legt seine Python-Abhängigkeiten in einem eigenen venv
`~/venv_e3dc_release_<version>` an; das bisherige venv bleibt für den Rückfall
unverändert. Nach dem bestätigten Start entfernt die Abschlussbereinigung ältere
Release-venvs mit Updater-Marker: Behalten werden insgesamt so viele
Release-venvs, wie Update-Backup-Familien aufbewahrt werden (Standard drei,
einschließlich des aktiven). Ein unmarkiertes Alt-venv wie `~/.venv_e3dc`
wird nur mit einem Hinweis zum manuellen Entfernen gemeldet. Ausgenommen ist
ein venv, mit dem der Watchdog (`piguard`) eingerichtet wurde: Es bleibt
erhalten und wird nicht als entfernbar gemeldet.

Ist `piguard` beim Systemstart aktiviert und nutzt er noch ein anderes venv,
bindet das Update ihn nach dem bestätigten Start mit demselben transaktionalen
Installer wie Menü 15 an das neue aktive venv; Router-IP und
Überwachungsdatei bleiben unverändert, der Benachrichtigungsdienst wird nicht
angefasst. Erfolg heißt: `piguard` läuft, und seine Hashliste bindet das neue
venv. Scheitert die Neubindung, rollt der Installer auf den vorherigen
Watchdog-Zustand zurück; gelingt auch das nicht, bleibt `piguard` gestoppt.
Das Update meldet in beiden Fällen eine Warnung mit dem aktuellen
`piguard`-Zustand, die neue Version bleibt aktiv, und das bisherige venv
bleibt erhalten. War `piguard` nur angehalten, aber beim Systemstart weiter
aktiviert, läuft er nach dem Update wieder. Ein beim Systemstart deaktivierter
Watchdog bleibt unverändert; sein venv bleibt erhalten. Manuelles Umrichten
auf die aktive Umgebung:
`e3dc-setup`, „7) Expertenmenü“ → „15) PV-Wächter (Watchdog) einrichten / reparieren“ →
„Komplett neu installieren / reparieren“. Die bei diesem
Wechsel geladenen apt-Pakete bleiben nicht im apt-Cache, pip arbeitet ohne
Download-Cache.

### 5.4.4e: RAM-Disk und verlässlicher Rücklauf

5.4.4e akzeptiert das exakt bestätigte `tmpfs` unter
`/var/www/html/ramdisk`, ohne den Schutz gegen andere fremde Mounts zu
lockern. Eine ausdrücklich in der Release-Löschliste benannte Altdatei wird
fd-gebunden über den eigenen Mountroot der bestätigten RAM-Disk entfernt.
Scheitert der Dateiaustausch nach dem Dienststopp, werden die
bekannten Webrechte vor dem Neustart des gesicherten Altstands normalisiert.
Master und Slave übergeben aktivierte Katalogdienste an den HA-Manager;
Shadow-Systeme sowie zuvor aktive, aber deaktivierte Dienste werden direkt
wiederhergestellt. Eine zusätzliche feste Zeitprüfung blockiert den Rücklauf
nicht. Die Regelung entspricht unverändert 5.4.4d.

### 5.4.4d: lösungsorientierter Ziel-Updater und bestätigte Webaktionen

5.4.4d führt Vollbackup, kurze ruhende Daten-Nachsicherung,
Releaseprojektion, Reparatur bekannter Rechte und Dienstneustart vollständig im
heruntergeladenen Ziel-Updater aus. Das Nutzer-`.git`, lokale
Produktänderungen, fehlende Produktdateien und historische Rechte sind keine
vorgelagerten Startbedingungen. Der Rechte-Button verwendet denselben
root-eigenen Backup-/Updateauftrag.

Kann der Auftrag wegen `ENOSPC`, `EROFS` oder `EACCES` nicht fortfahren, nennt
er den betroffenen Pfad und einen konkreten Prüf- beziehungsweise
Fortsetzungsbefehl. Werden mehrere gleichrangige Installationen gefunden,
werden dauerhafte, einzeln ausführbare Befehle für die Kandidaten ausgegeben;
der Updater rät keine Instanz.

Die hier beschriebenen Webaktionen für Update und Rechte-Reparatur
verlangen Anmeldung und CSRF-Schutz. E3DC-Control wertet den HTTP-Status, die
Antwort und die gemeldeten Teilergebnisse aus. Die Erfolgsmeldung bezieht sich
auf den jeweiligen Auftrag und seine Softwareprüfungen.

Der Modus-5-Datenvertrag akzeptiert den privaten Standard `02770` und den
ausdrücklich gewählten Kompatibilitätsmodus `02775`. HA-Leases werden nur bei
exakt passender Rolle und Peer-Bindung übernommen. Bluelink priorisiert
ausdrücklich vorhandene aktuelle Felder; ein bewusst leerer oberster Token wird
nicht durch einen älteren Fallback ersetzt und ein fehlender Token nur einmalig
als ruhige Information gemeldet.

### 5.4.4c: direkter, Git-unabhängiger Updatepfad

5.4.4c lädt den veröffentlichten Ziel-Updater und lässt diesen den betriebenen
Bestand sichern und ersetzen. Das Nutzer-`.git`, lokale Produktänderungen,
fehlende Produktdateien und historische Rechte blockieren den Start nicht. Die
Updateanzeige vergleicht nur die installierte `VERSION` mit dem neuesten
Stable-Release und bleibt vom eigentlichen Startpfad getrennt. Damit kann auch
dieselbe Version bewusst als Reparatur erneut installiert werden.

Das Vollbackup entsteht bei laufenden Diensten. Danach gibt es genau einen
kurzen Dienststopp: Zuerst werden veränderliche Daten im ruhenden Zustand
nachgesichert, anschließend Produkt- und Webdateien, Rechte, Core-Units und
root-eigene Launcher direkt aus dem Zielrelease projiziert. Nach dem Neustart
werden installierte Version und Pflichtdienste geprüft.

Der Normalpfad verwendet keinen alten Release-Finalizer, verlangt keinen
Ziel-Updater auf demselben Produkt-Dateisystem und setzt keinen persistenten
Recovery-Bootblock. Kann ein bereits installierter 5.4.4b-Launcher den neuen
Pfad noch nicht erreichen, bleibt `sudo /bin/sh ./e3dc-update-bootstrap` die
einmalige portable Brücke. 5.4.4c ändert gegenüber 5.4.4b keine EMS- oder
Hardwarelogik.

### 5.4.4b: universeller Ziel-Updater mit geringer Ausfallzeit

5.4.4b lädt für jeden normalen Einstieg zuerst den veröffentlichten
Ziel-Updater. Eine laufende Einzelinstanz liefert Installationsroot und
Installationsbenutzer unabhängig davon, ob sie unter `pi`, einem anderen
lokalen Konto oder in einem abweichenden Verzeichnis installiert wurde.
Pfade aus vorhandenen Metadatendateien dienen nur als Hinweise und müssen zum
laufenden Dienst passen. Werden mehrere gleichrangige Instanzen erkannt,
werden ihre Pfade ausgegeben und der Auftrag stoppt ohne Änderung.

Der alte Produktbaum entscheidet nicht, welche Daten gesichert werden. Der
neue Ziel-Updater inventarisiert Konfiguration, Betriebsdaten, Programmbaum,
Webdateien und privilegierte Releaseflächen nach seinem eigenen
Backupvertrag, erstellt das Backup und prüft Manifest sowie Digest. Dienste
und Hardware-Writer laufen während Download, Vorprüfung und Backup weiter.
Erst unmittelbar vor der atomaren Datei-, Rechte- und Unit-Projektion werden
sie gestoppt. Nach Dienststart, Healthcheck und stabilem Zielzustand wird der
transaktionsgebundene Startschutz entfernt.

Lokale Produktänderungen, fehlende Release-Dateien, frühere Besitzer oder
Modi und beschädigte Git-Metadaten sind deshalb keine vorgelagerte
Updateautorität. Sie werden gesichert und nach bestätigter Writer-Ruhe durch
den freigegebenen Releasebaum ersetzt. Echte Mehrdeutigkeit, Pfadflucht,
Symlinks, Spezialdateien, konkurrierende Writer oder ein nicht prüfbares
Backup bleiben harte Stopps.

Ein kontrollierter Abbruch enthält immer Fehlercode, Ursache, belegten
Systemzustand, Updateziel und genau den nächsten sicheren Diagnose- oder
Reparaturbefehl. Bereits `committed` markierte Sicherheitsreste aus 5.4.4 und
5.4.4a dürfen nur bei exakter Tag-, Commit-, Backup-, Drop-in- und
Instanzbindung bereinigt werden. Ein `pending`-Beleg wird nicht geraten oder
automatisch fortgesetzt; die Ausgabe verweist dann auf das gebundene Journal.

### 5.4.4a: ein gemeinsamer Ein-Datei-Updateeinstieg

5.4.4a macht `e3dc-update-bootstrap` zum portablen Community-Einstieg für
heterogene Altinstallationen. Der Aufruf
`sudo /bin/sh ./e3dc-update-bootstrap` benötigt weder einen fest codierten
Installationspfad noch ein vorgeschaltetes `chmod` oder Rollenargument. Der
damit gestartete veröffentlichte Updatepfad bindet Installationsroot,
Installationsbenutzer und Anlagenrolle eindeutig. Mehrere gleichrangige
Kandidaten oder eine widersprüchliche Rolle werden angezeigt und nicht geraten.

Weboberfläche, Konsole, Installer-Menü und automatische Updateprüfung starten
danach denselben root-eigenen systemd-Hintergrundauftrag. Der vorhandene
Alt-Updater, lokale Git-Metadaten, getrackte Änderungen und historische
Dateimodi sind keine vorgelagerte Updateautorität. Installer- und
Web-Pfadmetadaten werden auf den erkannten Bestand normalisiert und vom
Zielprozess ohne Bootstrap-Umgebung erneut geprüft.

Der eigentliche Zielvertrag bleibt unverändert: Backup erstellen und prüfen,
Writer und Dienste stoppen, veröffentlichte Dateien kopieren, Release-Rechte
setzen, Dienste starten und Gesundheit prüfen. Unsichere Pfade, Links oder
Spezialdateien, konkurrierende Writer und fehlgeschlagene Backup-, Start- oder
Healthchecks bleiben harte Stopps. EMS-, Direktvermarktungs-, Wallbox- und
Hardwarelogik entsprechen unverändert 5.4.4.

### 5.4.4: konsolidierter Ziel-Updater

5.4.4 führt Web- und Download-Update für heterogene Altanlagen in einem
gemeinsamen Zielstand zusammen. Der Webpfad startet den veröffentlichten
Ziel-Updater aus einem root-eigenen Ausführungssnapshot; der tatsächliche
Installationsroot bleibt davon getrennt und eindeutig gebunden. Der
vorhandene Alt-Updater liefert keine Updateautorität.

Der Ablauf bleibt bewusst kurz: Backup erstellen und prüfen, Dienste und
Writer stilllegen, Produktdateien kopieren, Zielrechte und eng bekannte alte
Dienstdarstellungen herstellen, Dienste starten und Healthcheck prüfen. Eine
benötigte Laufzeitumgebung darf im ausdrücklich gebundenen Downloadpfad
erstellt werden. Frühere Dateirechte oder ein redundanter kanonischer
Storage-Override blockieren das Update nicht allein. Pfadflucht, Symlinks,
Spezialdateien, nicht eindeutig gebundene Systemdateien, konkurrierende Writer
sowie ein fehlgeschlagenes Backup oder ein fehlgeschlagener Ziel-Healthcheck
bleiben harte Abbruchgründe.

### 5.4.3s: fehlender kanonischer Backup-Root

5.4.3s legt im administrativen Root-Download-Bootstrap einen wirklich
fehlenden kanonischen Backup-Root sicher an. Ein bereits vorhandener
unsicherer oder widersprüchlicher Pfad bleibt ein harter Abbruchgrund. Danach
bleibt der Ablauf unverändert: Backup erstellen und prüfen, Dienste stoppen,
Dateien und Rechte aktualisieren, Dienste starten und ihren Zustand prüfen.
EMS-, Direktvermarktungs-, Wallbox- und Hardwarelogik ändern sich nicht.

### 5.4.3r: HA-Rollenanker aus gebundener Rolle und Peer

5.4.3r darf beim ausdrücklich mit Rolle und Peer gebundenen
Download-Bootstrap einen wirklich fehlenden HA-Rollenanker aus dieser bereits
bestehenden Bindung erzeugen. Das geschieht erst nach verifiziertem Backup und
bestätigter Writer-Ruhe. Alle übrigen Update- und Sicherheitsverträge bleiben
unverändert; EMS-Regelung und Hardwareausgänge ändern sich nicht.

### 5.4.3q: absoluter visudo-Pfad im Bootstrap-Finalizer

5.4.3q verwendet im Finalizer des administrativen Download-Bootstraps den
absoluten Pfad `/usr/sbin/visudo`. Der Abschluss ist damit nicht von einem
verkürzten Root-`PATH` abhängig. Alle übrigen Update- und Sicherheitsverträge
bleiben unverändert; EMS-Regelung und Hardwareausgänge ändern sich nicht.

### 5.4.3p: Git-Metadaten beim Installationsbenutzer

5.4.3p erzeugt die vom administrativen Download-Bootstrap neu aufgebaute
`.git`-Fläche als den zuvor eindeutig gebundenen Installationsbenutzer. Der
anschließende Ziel-Updater erfüllt damit den regulären
Repository-Eigentümervertrag.

Verifiziertes Backup, bestätigte Writer-Ruhe und sämtliche Safety-Gates des
Rettungswegs bleiben unverändert verpflichtend. EMS-Regelung und
Hardwareausgänge ändern sich nicht.

### 5.4.3o: robuster Rettungsweg für heterogene Altinstallationen

5.4.3o führt `e3dc-update-bootstrap` als einheitlichen administrativen
Rettungsweg ein. Er ermittelt den veröffentlichten Stable-Tag samt Commit über
isolierten Git-Transport, lädt einen root-eigenen temporären Ziel-Checkout und
führt ausschließlich dessen Ziel-Updater aus. Der vorhandene Alt-Updater und
seine `.git`-Metadaten liefern keine Updateautorität.

Nach verifiziertem Backup und bestätigter Writer-Ruhe normalisiert der
Ziel-Updater bekannte Release-Dateien, Rechte und Units. Pfadflucht, Symlinks,
Spezialdateien, zusätzliche Hardlinks, konkurrierende Updates, nicht
stillgelegte Writer sowie ein ungültiges Backup oder fehlgeschlagener
Ziel-Healthcheck bleiben harte Stopps.

### 5.4.3n: pfadgenauer Rollenanker im Backup- und Recoveryvertrag

5.4.3n korrigiert ausschließlich die Metadatenprüfung der privilegierten
Restorequelle. Nur der kanonische Pfad
`/etc/e3dc-control/instance_role.json` wird mit dem vom Rollenmodell
vorgegebenen Vertrag `root:www-data 0640` akzeptiert. Die daraus erzeugte
private Backup-Payload bleibt `root:root 0600`.

Für alle anderen privilegierten Pfade gilt weiterhin der strengere
`root:root`-Vertrag. Ein falscher Pfad, eine andere Gruppe oder ein anderer
Modus sowie Symlinks, zusätzliche Hardlinks, ACLs, Attribute oder eine
Identitätsdrift brechen den Update-Rückweg weiterhin fail-closed ab. Die
EMS-Regelung, HA-, Wallbox-, Wärme- und Direktvermarktungsentscheidungen sowie
sämtliche Hardwareausgänge bleiben gegenüber 5.4.3m unverändert.

### 5.4.3m: vorwärtsgebundener Rollenanker und eindeutige Drop-ins

5.4.3m erlaubt ausschließlich dem vollständig versiegelten nativen
Ziel-Updater bei einem durch `git merge-base --is-ancestor` als echt
vorwärtsgerichtet belegten Releasewechsel, einen wirklich fehlenden
Instanzrollenanker einmalig auf `off` zu projizieren. Dafür müssen die
eingefrorene Rolle exakt `off` und die konfigurierte HA-Peer-Adresse leer sein.
Bootstrap, Reinstall, Rollback, ein identischer oder rückwärtsgerichteter
Commit und andere Aufrufpfade besitzen diese Autorität nicht.

Der Bedarf wird zunächst rein lesend geprüft. Die Erzeugung erfolgt erst nach
dem Root-Receipt-gebundenen Transaktionsbackup, einer gegebenenfalls nötigen
und vollständig bestätigten Storage-Manager-Unit-Promotion sowie der
nachgewiesenen Aktorruhe. Dadurch liegt die Projektion innerhalb derselben
Update- und Recovery-Transaktion. Fehlt der gebundene Recovery-Vertrag, bleibt
die Mutation gesperrt. Ein passender vorhandener Anker bleibt unverändert;
`master`, `slave`, `shadow`, ein konfigurierter Peer sowie ein vorhandener
fremder oder widersprüchlicher Anker bleiben harte Abbruchgründe.

Atomare Schreibvorgänge für Notifier-Drop-ins verwenden ihr privates
Transaktionsstaging ab 5.4.3m außerhalb des `*.service.d`-Verzeichnisses. Ein
vom älteren Writer zurückgelassener verschachtelter Staging-Ordner wird nur
dann entfernt, wenn er descriptorgebunden stabil, root-eigen, Modus `0700`,
exakt leer und frei von ACLs oder Attributen ist. Ein nichtleerer,
ausgetauschter oder fremder Bestand bleibt gesperrt.

Für eine optionale, nicht installierte Unit darf die On-Disk-Drop-in-Fläche
neben dem eigenen Recovery-Startschutz ausschließlich das byte- und
metadatengenau geprüfte kanonische RAM-Disk-Drop-in enthalten. Weitere Namen,
abweichende Bytes, Eigentümer, Modi, Links, ACLs oder Attribute bleiben
fail-closed. Dadurch ist eine bewusst optionale Unit nicht allein wegen ihres
kanonischen RAM-Disk-Schutzes mehrdeutig, ohne die Fremdflächenprüfung zu
lockern.

### 5.4.3l: updater-eigener Git-Rückweg

5.4.3l bindet den nativen Rückweg vor der ersten Dienstmutation an
Repository, `old_commit`, root-eigenes Transaktionsbackup und
Transaktionskennung. Der konfigurierte Backup-Root und seine Elternkette
müssen bereits root-kontrolliert und frei von unsicheren Links, ACLs oder
Attributen sein. Der Updater macht einen ungeeigneten Bestandsordner nicht
durch nachträgliche Rechteänderungen vertrauenswürdig.

Historisch war der damalige Web-Launcher davon getrennt und noch clean-only.
Der aktuelle gemeinsame Dispatcher verwendet diesen vorgelagerten Git- und
Dirty-Vertrag nicht mehr; Web, Konsole und automatische Prüfung starten
denselben Download-Zielpfad. Die hier beschriebene 5.4.3l-Recovery bleibt als
historischer Rückweg dokumentiert, ist aber keine Startbedingung des heutigen
Ein-Datei-Bootstraps.

Bei belegten, weiterhin vorhandenen Änderungen an getrackten Dateien stellt
dieser Rückweg die gesicherten Bytes wieder her und härtet den Dateimodus auf
den im gebundenen `old_commit` belegten Git-Modus. Unveränderte getrackte
Dateien folgen vollständig diesem Ausgangscommit. Staged Indexstände,
ungetrackte oder gelöschte Dateien sowie allgemeine manuelle, ZIP- und ältere
Restorepfade erhalten durch 5.4.3l keine neue Wiederherstellungszusage.

Eine eng freigegebene historische Familie der
`e3dc-storage-manager.service` wird, falls sie exakt passt, noch vor dem
ersten Dienststopp atomar in eine neue root-eigene Unit mit Modus `0644`
überführt. Danach müssen `daemon-reload` und der erneut gelesene effektive
Unit-Vertrag vollständig passen. Abweichende Units oder fremde Drop-ins
bleiben gesperrt. PiGuard mit dem exakten Zustand
`ActiveState=activating`/`SubState=auto-restart` wird als zuvor laufender
Wächter erfasst, vor den Writer-Diensten gestoppt und im Erfolgs- oder
belegten Rückweg wieder entsprechend hergestellt.

Scheitert der updater-eigene Rückweg synchron und nachweisbar, bleibt ein an
dieselbe Transaktion gebundener systemd-Startschutz für PiGuard und die
bekannten Writer bestehen. Ein vorhandener Marker oder ein nur teilweise
belegbarer Satz reservierter Startbedingungen blockiert den nächsten normalen
Updateversuch vor Backup und Dienstmutation. Der Startschutz ist keine
pauschale Garantie bei Stromausfall, `SIGKILL` oder einem Prozessabbruch
außerhalb dieses erkannten Fehlerpfads.

### 5.4.3m: persistenter Update-Sicherheitsbeleg

Der vollständig versiegelte Normalpfad persistiert nach dem verifizierten
Backup und vor der ersten Produktmutation einen ausstehenden
Update-Sicherheitsbeleg (`pending`). Er bindet Transaktionskennung, Zielstand,
Rolle, Backup, dynamische `00`-Bootblock-Inodes und den verwalteten
Finalizer-Dienst. Anschließend werden Marker und Startschutz armiert, Writer und
PiGuard gestoppt sowie Backup, Repository, privilegierte Konfiguration und
Dienstruhe unmittelbar vor der Mutation erneut geprüft.

`pending` bleibt fail-closed und ist ausdrücklich **kein Forward-Auto-Resume**.
Ein ausstehender, älterer, fremder, unvollständiger oder nicht mehr eindeutig
gebundener Vertrag verlangt einen separat geprüften manuellen Rückweg. Seine
Marker, Drop-ins und Belege werden weder adoptiert noch einzeln entfernt oder
durch einen neuen Updateversuch umgangen.

Erst wenn Zielstand, Dienststart, Gesundheit und Boot-Sanity vollständig
bestätigt sind, wird der Beleg dauerhaft auf `committed` gesetzt. Ab diesem
Punkt ist jeder Rückweg auf den Altstand verboten. Bei einem unterbrochenen
Abschluss ist ausschließlich das exakt gebundene Cleanup der eigenen Marker-,
`00`- und Receipt-Reste zulässig. Ein äußerer oder späterer Cleanup-Pfad darf
erst nach nachweislich inaktiver Finalizer-Lease eingreifen. Fremde oder
driftende Flächen bleiben unangetastet und fail-closed.

Erreicht ein abweichender oder noch älterer lokaler Updater diese gebundene
Kompatibilitätsbrücke nicht, gilt der oben beschriebene Download-Bootstrap als
einheitlicher Rettungsweg. Er prüft Installationsnutzer, Stable-Tag,
Commit-SHA, Zielpfad und Rolle im heruntergeladenen Zielstand erneut. Bei einem
Fehler bleibt das verifizierte Backup der Rückweg.

Die folgenden Absätze dokumentieren ausschließlich den historischen
Ziel-Updater-/Finalizer-Pfad bis 5.4.4b. Sie beschreiben nicht den normalen
Updateablauf ab 5.4.4c.

Ab dem damaligen Release mit Ziel-Updater-Handoff lud die laufende Version zunächst
ausschließlich die Git-Objekte des freigegebenen Zielstands. Sie bindet
Repository-Origin, volle Commit-SHA, annotierten Stable-Tag,
VERSION-/Policy-Zuordnung und die vorhandene Anlagenrolle. Danach startet sie
noch vor Backup und Dienststopp einen bytegenau versiegelten Ziel-Updater auf
demselben Dateisystem. Erst dieser Ziel-Updater interpretiert seine eigenen
Dienst-, Paket-, Lösch- und Wiederanlaufverträge und besitzt die vollständige
Transaktion einschließlich Backup, Aktorruhe, Finalisierung und
Wiederherstellung.

Dieser verifizierte Fetch ist die einzige beabsichtigte vorgelagerte
`.git`-Mutation: Er ergänzt Zielobjekte und den gebundenen Remote-Ref, verändert
aber weder Produktdateien noch globale oder repo-lokale Git-Konfiguration. Alle
anschließenden Git-Leseprüfungen laufen mit `GIT_OPTIONAL_LOCKS=0`, damit auch
Index-/Stat-Cache nicht beiläufig aktualisiert werden.

Der äußere Handoff besitzt kein hartes Zeitlimit für die Gesamttransaktion.
Eine wichtige Übergangsgrenze bleibt technisch unvermeidbar: Beim ersten
Sprung von einer Version ohne diesen Vertrag läuft zunächst noch deren alter
Updater. Insbesondere der in `v5.4.2d` veröffentlichte Außenprozess behält für
diesen ersten Sprung sein 900-Sekunden-Limit; Zielcode kann einen bereits
gestarteten Altprozess nicht rückwirkend ersetzen. Die Kompatibilitätsbrücke
begrenzt deshalb ihren gesamten lokalen Handoff auf zwölf Minuten. Ist dieses
Budget schon vor dem Mutationsstart erschöpft, startet sie keinen Zielprozess;
andernfalls beendet sie ihn spätestens an dieser Grenze als ganze Prozessgruppe,
erzwingt dies nach zehn weiteren Sekunden und meldet den Fehler erst nach dem
nachgewiesenen Prozessende an den Altprozess. Dessen Wiederherstellung kann
dadurch nicht parallel zu einem weiterlaufenden Ziel-Finalizer arbeiten. Nach
erfolgreicher Installation des neuen Vertrags verwenden alle folgenden Updates
den Ziel-Updater-Handoff.

Der damalige gemeinsame Update-Einstieg verwendete auch beim bereits aktuellen Bestand
den vollständigen Ziel-Updater-Vertrag: Backup erstellen und prüfen, Dienste
kontrolliert anhalten, den veröffentlichten Stand samt Rechten projizieren,
Dienste starten und ihren Zustand prüfen. Lokale Git-Metadaten, abweichende
Dateimodi oder regulär geänderte Produktdateien sperren diesen
administrativen Reparaturweg nicht mehr vorab. Unsichere Pfadobjekte, ein
fehlerhaftes Backup, unklare Rollen oder Installationswurzeln, konkurrierende
Schreiber und ein fehlgeschlagener Wiederanlauf bleiben harte Abbruchgründe.

`--reinstall-current` und ein gezielter Release-Tag bleiben eigenständige
administrative Vorgänge und dürfen nicht mit `--update-e3dc` kombiniert
werden.

Der versiegelte Release-Finalizer meldete seine Phasen und während langer
Arbeit alle 30 Sekunden einen Heartbeat. Für langsame Raspberry Pis gilt ein
hartes Gesamtzeitlimit von 30 Minuten ausschließlich für diese mutierende
Finalizer-Phase. Backup und verifizierte Wiederherstellung liegen außerhalb
dieses Zeitlimits. Wird es überschritten oder bleibt ein notwendiger Dienst
trotz begrenztem Konvergenzfenster nicht beweisbar
`loaded/enabled/active`, bricht die Finalizer-Phase ab und der Ziel-Updater
versucht die verifizierte Wiederherstellung des Ausgangszustands. Nur wenn
deren Dienst-, Rollen- und Gesundheitsnachweis vollständig gelingt, werden die
Writer wieder freigegeben; andernfalls bleiben sie fail-closed gestoppt. Das
Zeitlimit wird nicht durch stilles Weiterwarten oder ein schwächeres
Gesundheitsgate umgangen.

Seit 5.4.3l hinterlässt ein von diesem Ziel-Updater synchron erkannter und
nicht vollständig behebbarer Recoveryfehler zusätzlich den oben beschriebenen
persistenten Startschutz. Diese Aussage erweitert weder ältere noch manuelle
Restorepfade und setzt voraus, dass der laufende Fehlerpfad den Schutz selbst
belegen konnte.

Wenn `--check` eine fehlende Web-/sudo-Freigabe meldet:

```bash
bash "$E3DC_INSTALL_PATH/e3dc-setup" --fix-permissions
bash "$E3DC_INSTALL_PATH/e3dc-setup" --check
```

Ist bei einer Altinstallation der privilegierte Web-Launcher fehlend oder nicht
ausführbar, wird die veröffentlichte Datei `e3dc-update-bootstrap` auf den
Raspberry Pi kopiert. In der SSH-Konsole genügt unabhängig vom
Installationspfad:

```bash
sudo /bin/sh ./e3dc-update-bootstrap
```

Der Bootstrap startet das Update im Hintergrund und führt weder den alten
Web-Launcher noch den alten `installer_main.py`-Updatepfad aus. Eine
Passwortabfrage von `sudo` ist an der interaktiven SSH-Konsole normal. Meldet
der Bootstrap mehrere gleichrangige Installationen oder einen
widersprüchlichen Rollenbestand, bitte dort stoppen und die ausgegebenen
Kandidaten prüfen. Nach einem erfolgreichen Abschluss steht der reguläre
Web-Update-Pfad wieder zur Verfügung.

Python-Abhängigkeiten werden bei einem Release-Wechsel ausschließlich im
gebundenen Benutzer-venv installiert. Auf Debian-Systemen mit PEP 668 wird
deshalb kein System-`pip` und kein `--break-system-packages` verwendet. Fehlt
das Standard-venv, darf der heruntergeladene Ziel-Installer nach Installation
von `python3-venv` genau dieses venv im Home des Installationsbenutzers neu
anlegen. Der Ein-Datei-Bootstrap führt hierfür keinen alten lokalen
Installerprozess weiter. Abweichende oder mehrdeutige venv-Pfade brechen den
Updatevorgang weiterhin ab.

## Einmalige ML-Lock-Reparatur für Alt-Updater bis 5.4.1c

Diese Reparatur ist ausschließlich für einen Updateabbruch mit der exakten
Meldung `Unsicherer privater ML-Eintrag: .ml_model.lock` vorgesehen. Updater
bis einschließlich 5.4.1c prüfen das Backup, bevor sie die neuen Releasebytes
laden, und können diese Kante deshalb nicht selbst reparieren. Ab einem
erfolgreich installierten 5.4.1d-Stand normalisiert der Updater ausschließlich
einen eindeutig sicheren und unbelegten Alt-Lock selbst; alle anderen Fälle
bleiben fail-closed.

Der folgende Block muss in der SSH-Sitzung des normalen
Installationsbenutzers ausgeführt werden, nicht aus einer direkten Root-Shell.
Er verändert ausschließlich Eigentümer, Gruppe und Modus einer eindeutig
regulären, unverlinkten, größenbegrenzten und aktuell nicht belegten
Sperrdatei. Modell, Manifest und Konfiguration bleiben unverändert.

```bash
sudo /usr/bin/python3 - <<'PY'
import fcntl
import os
import pwd
import stat
import time
from pathlib import Path

store = Path("/var/lib/e3dc-control/ml")
lock_name = ".ml_model.lock"

def stop(message):
    raise SystemExit("ABBRUCH: " + message)

user = os.environ.get("SUDO_USER", "")
if not user or user == "root":
    stop("bitte direkt als Installationsbenutzer mit sudo ausführen")

account = pwd.getpwnam(user)

try:
    resolved = store.resolve(strict=True)
except FileNotFoundError:
    stop("privater ML-Store fehlt")

if resolved != store:
    stop("Symlink-Komponente im privaten ML-Store")

store_info = os.lstat(store)
if (
    not stat.S_ISDIR(store_info.st_mode)
    or stat.S_IMODE(store_info.st_mode) != 0o700
    or store_info.st_uid != account.pw_uid
):
    stop("ML-Store ist nicht das erwartete 0700-Verzeichnis des Installationsbenutzers")

directory_fd = os.open(
    store,
    os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0),
)

lock_fd = None
locked = False
try:
    opened_store = os.fstat(directory_fd)
    if (opened_store.st_dev, opened_store.st_ino) != (
        store_info.st_dev,
        store_info.st_ino,
    ):
        stop("ML-Store wurde beim Öffnen ausgetauscht")

    try:
        path_before = os.stat(
            lock_name,
            dir_fd=directory_fd,
            follow_symlinks=False,
        )
    except FileNotFoundError:
        print("OK: ML-Sperrdatei fehlt; keine Reparatur erforderlich")
        raise SystemExit(0)

    if (
        not stat.S_ISREG(path_before.st_mode)
        or path_before.st_nlink != 1
        or path_before.st_size > 64 * 1024
        or path_before.st_uid not in {0, account.pw_uid}
    ):
        stop("ML-Sperrdatei ist nicht sicher normalisierbar")

    lock_fd = os.open(
        lock_name,
        os.O_RDWR
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0),
        dir_fd=directory_fd,
    )

    opened_lock = os.fstat(lock_fd)
    if (opened_lock.st_dev, opened_lock.st_ino) != (
        path_before.st_dev,
        path_before.st_ino,
    ):
        stop("ML-Sperrdatei wurde beim Öffnen ausgetauscht")

    deadline = time.monotonic() + 10.0
    while True:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            locked = True
            break
        except BlockingIOError:
            if time.monotonic() >= deadline:
                stop("ML-Sperrdatei ist länger als 10 Sekunden belegt")
            time.sleep(0.1)

    before = os.fstat(lock_fd)
    try:
        path_locked = os.stat(
            lock_name,
            dir_fd=directory_fd,
            follow_symlinks=False,
        )
    except FileNotFoundError:
        stop("ML-Sperrdatei wurde während der Sperrprüfung entfernt")

    if (
        (path_locked.st_dev, path_locked.st_ino)
        != (before.st_dev, before.st_ino)
        or not stat.S_ISREG(before.st_mode)
        or before.st_nlink != 1
        or before.st_size > 64 * 1024
        or before.st_uid not in {0, account.pw_uid}
    ):
        stop("ML-Sperrdatei ist nach der Sperrprüfung nicht sicher normalisierbar")

    os.fchown(lock_fd, account.pw_uid, store_info.st_gid)
    os.fchmod(lock_fd, 0o600)
    os.fsync(lock_fd)
    after = os.fstat(lock_fd)

    if (
        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
        != (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
        or after.st_nlink != 1
        or after.st_uid != account.pw_uid
        or after.st_gid != store_info.st_gid
        or stat.S_IMODE(after.st_mode) != 0o600
    ):
        stop("Metadaten wurden nicht exakt normalisiert")

    path_after = os.stat(
        lock_name,
        dir_fd=directory_fd,
        follow_symlinks=False,
    )
    if (path_after.st_dev, path_after.st_ino) != (
        after.st_dev,
        after.st_ino,
    ):
        stop("Lockpfad wurde während der Reparatur ausgetauscht")

    print("OK: ausschließlich die Metadaten der ML-Sperrdatei wurden repariert")
finally:
    if lock_fd is not None:
        try:
            if locked:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
        finally:
            os.close(lock_fd)
    os.close(directory_fd)
PY
```

Nach einer `OK`-Meldung kann der normale Web- oder Konsolen-Updater erneut
gestartet werden, sobald der angebotene Zielstand mindestens **5.4.2** ist.
Dieser Stand enthält zusätzlich die Kompatibilitätsbrücke für den bereits vor
dem Git-Wechsel geladenen Backup-Validator aus 5.4.0a. Bei einem älteren
angebotenen Zielstand denselben Webupdate-Versuch nicht wiederholen. Bei
`ABBRUCH` nichts löschen und insbesondere `.ml_model.lock`, Modell und
Manifest nicht manuell entfernen.

Scheitert ein bereits separat gestarteter **v5.4.0b-Bootstrap** mit
`Target-Datei besitzt keine vertrauenswürdigen Eigentümer-/Schreibrechte`,
darf derselbe alte Zwischenrunner nicht erneut verwendet und der
Installationsbaum nicht pauschal rekursiv umgeschrieben werden. Nach
verifizierter Wiederherstellung wird stattdessen die aktuelle Datei
`e3dc-update-bootstrap` verwendet (Abschnitt „Rettungsweg für heterogene
Altinstallationen“): `sudo /bin/sh ./e3dc-update-bootstrap`. Der aktuelle Runner bindet den Zielbaum
bytegenau an diesen Commit und startet den privilegierten Finalizer
ausschließlich aus einem separaten root-eigenen, schreibgeschützten
Ausführungssnapshot. Fremde Eigentümer, schreibbare Komponenten, Hardlinks,
Symlinks und Inhaltsabweichungen bleiben harte Abbruchgründe; ein erneuter
Fehler nennt den relativen Pfad sowie UID, GID, Modus und Linkzahl. Der
Snapshot ist dabei ausschließlich die geprüfte Codeherkunft. Alle operativen
Pfade für Logs, Dienste, Rechte, Web-Wrapper und Sudoers werden gegen die
gebundene Produktinstallation aufgelöst.

In einer Docker-Installation führen weder Weboberfläche noch Konsole einen
Release-Wechsel im laufenden Container aus. Mit eingerichtetem Watchtower gibt
der Knopf **System Update** Watchtower das Signal, das neue Image zu laden und
den Container neu zu erstellen; ohne Watchtower zeigt er die Host-Befehle aus
dem Abschnitt [Docker-Update](#docker-update).

## Alte Installationen und unterstützte Plattform

Auch alte, veränderte oder unvollständige Bare-Metal-Installationen verwenden
heute ausschließlich den oben beschriebenen Ein-Datei-Rettungsweg. Ein
Zwischenschritt über 5.3.2b, ein manueller Git-Aufbau, ein selbst eingetragener
Commit oder der historische Target-Finalizer sind nicht mehr erforderlich und
sollen nicht mehr ausgeführt werden.

Der Ziel-Updater benötigt Python 3.10 oder neuer. Ist nur eine ältere
Python-Version vorhanden, endet der Auftrag vor jeder Änderung mit dem
Fehlercode `E3DC-UPD-PLATFORM-001`, bestätigt den unveränderten Systemzustand
und nennt die Lösung. Prüfe zunächst:

```bash
python3 --version
```

Aktualisiere ein zu altes Raspberry-Pi-/Debian-System auf eine unterstützte
Version mit Python 3.10 oder neuer und starte anschließend exakt denselben
Updatebefehl erneut. Der Updater versucht kein eigenmächtiges Betriebssystem-
Upgrade.

Der aktuelle Ablauf bleibt bewusst kurz: Zielrelease laden, Vollbackup bei
laufenden Diensten, Abhängigkeiten vorbereiten, einmaliger kurzer Dienststopp,
ruhende Daten nachsichern, Produkt/Web/Rechte/Units projizieren und die
benötigten Dienste neu starten. Das Nutzer-`.git` ist daran nicht beteiligt.
Scheitert der Austausch nach begonnener Produktänderung, werden das gebundene
Vollbackup und danach die neuere ruhende Daten-Nachsicherung wiederhergestellt,
bevor der vorherige Dienstsatz erneut gestartet wird.

## Gezielter Rückfall

`v5.4.2d` übernimmt unverändert den in `v5.4.2` veröffentlichten
Rückfallvertrag.

`v5.4.2` bietet den bereinigten Root `v5.3.2b` ausschließlich als
Docker-Rückfall-Image an. Dieser Root gibt selbst keinen älteren öffentlichen
Tag frei. Auf Bare Metal wird `v5.3.2b` nicht als Programm-Rückfall angeboten,
weil der Altstand keinen zielgebundenen Release-Finalizer enthält. Freie
Commit-Hashes oder ein manueller Checkout sind kein Ersatz; dort bleibt die
Wiederherstellung eines verifizierten Datei-Backups der sichere Rückweg.

## Docker-Update

Der Normalweg ist der Knopf **System Update** mit eingerichtetem Watchtower
(siehe unten) oder auf dem Docker-Host `sudo docker compose pull` und
`sudo docker compose up -d` im Compose-Ordner. Der Knopf steht ab 5.5.0 zur
Verfügung. Das Update von 5.4.x auf 5.5.0 erfolgt über den Host-Weg; ab
5.5.0 genügt der Knopf. Die Schritte stehen in der
[Docker-Dokumentation](Docker_Dokumentation.md) unter „Übergang von 5.4.x auf
5.5.0“. Der Host-Helfer bleibt der geprüfte Weg mit automatischem Rückfall und
ist Pflicht für 5.3.2b-Altbestände sowie für den Rückfall auf ein älteres
Root-Image:

```bash
(
  set -euo pipefail
  cd "${E3DC_DOCKER_PATH:-$HOME/e3dc-docker}"
  if [ -f ./docker_compose_update.py ]; then
    E3DC_DOCKER_HELPER=./docker_compose_update.py
  elif [ -f ./Installer/docker_compose_update.py ]; then
    E3DC_DOCKER_HELPER=./Installer/docker_compose_update.py
  else
    echo "docker_compose_update.py fehlt; aktuellen Release-Verwaltungsbaum bereitstellen." >&2
    exit 2
  fi
  sudo python3 "$E3DC_DOCKER_HELPER" --compose-dir . --sudo
  sudo docker compose logs --tail=80 e3dc-control
)
```

Der Image-Pull erhält auf langsamen Hosts standardmäßig mindestens 900
Sekunden; die getrennte Health-Wartezeit bleibt bei 300 Sekunden.
`--wait-timeout 1800` kann Pull und Kandidatenstart bewusst weiter verlängern,
verändert aber nicht die festen kurzen Docker-Informationsprüfungen. Bei
Zeitlimit oder Abbruch beendet der Helfer ausschließlich die eigene gebundene
Docker-/Compose-Clientprozessgruppe vollständig. Fremde Aufrufe und der
Docker-Daemon bleiben unangetastet.

Der Web-Updater erkennt den Containerkontext auch über den Marker des
offiziellen Images und zeigt ohne eingerichteten Watchtower diese Befehle an.
Er benötigt keinen Zugriff auf
den Docker-Socket und versucht bewusst nicht, den eigenen Container zu
ersetzen.

Der Watchtower-Dienst liegt im Compose-Profil `auto-update` und startet nicht
zusammen mit der Standardanwendung. Er wird einmalig freigeschaltet, damit
der Knopf **System Update** in der Weboberfläche und das **Auto-Update** im
Config-Editor funktionieren: Beide geben Watchtower über dessen lokale
HTTP-API (nur `127.0.0.1`, Token in `.env`) das Signal, das neue Image zu
laden und den Container neu zu erstellen. Watchtower prüft Images nicht von
sich aus, respektiert einen Pin `E3DC_IMAGE_TAG` in `.env` und benötigt für
Pull und Neuerstellung den Docker-Socket des Hosts:

```bash
printf 'E3DC_WATCHTOWER_API_TOKEN=%s\n' "$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')" >> .env
sudo docker compose up -d
sudo docker compose --profile auto-update up -d watchtower
```

Das Containerlabel `com.centurylinklabs.watchtower.enable` steht in der mitgelieferten Compose-Datei standardmäßig auf `true`.
Wer den Container von Watchtower ausnehmen will, setzt
`E3DC_WATCHTOWER_ENABLE=false` in `.env` und erstellt ihn mit
`sudo docker compose up -d` neu. Ein bereits aus einer älteren Compose-Datei
laufender Watchtower (Original-Image, tägliches Polling) wird mit
`sudo docker compose --profile auto-update up -d watchtower` auf die neue
Vorlage gebracht oder mit
`sudo docker compose --profile auto-update stop watchtower` und anschließend
`sudo docker compose --profile auto-update rm -f watchtower` entfernt. Vor
einem Lauf des Host-Helfers `docker_compose_update.py` wird Watchtower
gestoppt; der Helfer bricht bei einem parallel aktiven Watchtower ab.
Einzelheiten: [Docker-Dokumentation](Docker_Dokumentation.md), Abschnitt
„Updates: Weboberfläche, Host und Watchtower“.

Der Knopf aktualisiert nur Container, deren Image aus der Registry
(`ghcr.io/a9xxx/install-e3dc-control`) gezogen wurde. Ein selbst gebautes Image
wird von Watchtower nicht geprüft; dann gelten die Host-Befehle
`docker compose pull` / `up -d` bzw. der eigene Build.

Die mitgelieferte Compose-Datei verwendet standardmäßig
`ghcr.io/a9xxx/install-e3dc-control:${E3DC_IMAGE_TAG:-latest}`. Ein in der
Compose-Datei oder über `.env` fest eingestellter Versions-Tag bleibt bei
`pull` unverändert. `docker compose config --images` muss deshalb vor dem
Update den gewünschten Stable-Tag oder `latest` anzeigen.

Ein Docker-Rückfall verwendet ausschließlich einen Eintrag mit
`docker_supported: true`, dessen freigegebenen Image-Tag beziehungsweise den
verifizierten Digest. Der Container steuert den Host-Docker nicht selbst.
Diese Bindung gilt für den von Update-Policy und Weboberfläche angebotenen
Rückfall auf das Root-Image `v5.3.2b`, den der Host-Helfer mit Rückmigration
ausführt. Ein Wechsel zwischen Runtime-Images, etwa von 5.5.0 zurück auf
5.4.6d, erfolgt auf dem Host mit `E3DC_IMAGE_TAG` in `.env` und
`sudo docker compose up -d` (siehe [Rollback](Rollback.md)).
