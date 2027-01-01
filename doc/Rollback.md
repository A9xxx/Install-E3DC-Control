# Rollback

Ein Rollback besteht aus zwei getrennten Teilen: Ein Docker-Programmstand wird
auf dem Host über den Image-Tag gewechselt; persistente Betriebsdaten einer
Bare-Metal-Installation können aus einem manifestierten Sicherungspunkt
wiederhergestellt werden. Als Docker-Rückfall-Image gibt `UPDATE_POLICY.json`
den Rollback-Root `v5.3.2b` frei; der Wechsel auf dieses ältere Root-Image
läuft über den Host-Helfer mit Rückmigration. Ein Wechsel zwischen
Runtime-Images, etwa von 5.5.0 zurück auf 5.4.6d, erfolgt auf dem Host per
`E3DC_IMAGE_TAG` (siehe „Rückfall von 5.5.0 auf 5.4.x“).

Die Konsolenbeispiele verwenden den zuvor geprüften absoluten Produktpfad:

```bash
export E3DC_INSTALL_PATH="/absoluter/pfad/zur/installation"
test -f "$E3DC_INSTALL_PATH/e3dc-setup"
```

## Rückfall von 5.6.8a auf 5.6.8

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.8` setzen und `sudo
docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Wallbox:** Unter 5.6.8 lädt das Auto bei ausgeschalteter Speicherregelung
wieder nicht aus PV-Überschuss. Abhilfe ist, „Speicherregelung aktiv“
einzuschalten.

**Daten und Dienste:** 5.6.8a ändert keine Datenbankstruktur und führt keine
neuen Dienste ein.

## Rückfall von 5.6.8 auf 5.6.7

**Vor dem Rückfall umstellen:** Steht die Klimasteuerung auf „Steuern“, sie im
Config-Editor zuerst auf „Aus“ stellen und warten, bis die Klima-Seite das
Ausschalten nicht mehr als offen zeigt. 5.6.7 schaltet keine Klimaanlage; ein
laufendes Gerät liefe sonst mit dem letzten Auftrag weiter und ließe sich nur am
Gerät oder in der Toshiba-App ausschalten.

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.7` setzen und `sudo
docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben erhalten.
Beim Start bereinigt 5.6.7 die Konfiguration und entfernt die in 5.6.8 neuen
Einstellungen „Shelly für den Gesamtverbrauch“ der OVUM-Wärmepumpe und
„Stromquelle“ der Klimasteuerung. Nach einer erneuten
Aktualisierung sind sie im Config-Editor wieder einzutragen.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern. Unter Ubuntu 26.04 kann die
Zusatzdatei `/etc/systemd/system/apache2.service.d/e3dc-control.conf` bestehen
bleiben; sie hält die Systemfunktionen der Weboberfläche auch unter 5.6.7 frei.

**Wallbox:** An der E3DC-Wallbox rechnet 5.6.7 den Ladestand aus der
Fahrzeug-Cloud beim Laden nicht weiter; ohne neuen Cloudwert kann das Ladeziel
in Prozent wieder überschritten werden.

**Matter:** 5.6.7 meldet wieder die drei früheren Steckdosen statt der fünf
Kontaktsensoren. Automationen mit den neuen Signalen sind anzupassen.

**Uhrzeiten:** Warmwasser, Zirkulation und Ladekurve zeigt 5.6.7 wieder als
Dezimalzahl an. Die gespeicherten Zeiten bleiben gleich.

**Daten und Dienste:** 5.6.8 ergänzt in der Tagesstatistik eine Merkspalte, die
5.6.7 nicht stört, und führt keine neuen systemd-Units ein.

## Rückfall von 5.6.7 auf 5.6.6

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.6` setzen und `sudo
docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben erhalten.
Beim Start bereinigt 5.6.6 die Konfiguration und löscht dabei wieder die
Schlüssel der Push-Benachrichtigungen und die Adresse des openWB-Hauptgeräts.
Nach einer erneuten Aktualisierung sind die Geräte neu zu registrieren und die
Adresse neu einzutragen.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern. „Rechte reparieren“ unter 5.6.6 löscht
die Schlüssel der Push-Benachrichtigungen und die Adresse des
openWB-Hauptgeräts ebenfalls; danach gilt dasselbe wie bei Docker.

**Config-Editor:** 5.6.6 zeigt die in 5.6.7 ausgeblendeten Felder wieder an.
Ihre gespeicherten Werte sind noch vorhanden, wirken aber auch dort nicht auf
die Regelung.

**Daten und Dienste:** 5.6.7 ändert keine Datenbankstruktur und führt keine
neuen systemd-Units ein.

## Rückfall von 5.6.6 auf 5.6.5

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.5` setzen und `sudo
docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben erhalten.
Beim Start bereinigt 5.6.5 die Konfiguration und entfernt die in 5.6.6 neuen
Einstellungen, etwa zu negativen Börsenpreisen, zweiter Einspeisevergütung,
Farm-Geräten, OVUM, Außenfühler und Ladeleistung beim Reserve-Netzladen. Nach
einer erneuten Aktualisierung sind sie im Config-Editor wieder einzutragen.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern. Beim Wechsel über den Installer kann
eine Rückfrage zur übrig gebliebenen Datei des früheren Speicherreglers
erscheinen; sie darf ersetzt werden.

**Vor dem Rückfall umstellen:** 5.6.5 kennt die Auswahl „nur bei negativem
Börsenpreis“ des Heizstabs nicht und heizt damit nicht mehr selbständig; vorher
„Aktiviert“ oder „Manuell“ wählen. Auch den Wärmepumpen-Typ OVUM kennt 5.6.5
nicht, die Anzeige entfällt. Heizt der Heizstab der Wärmepumpe gerade im
Preisfenster, das Ende abwarten, damit E3DC-Control die Betriebsart Warmwasser
am Regler zurückstellt.

**Wallbox:** Unter 5.6.5 können Pause, Sperre und Not-Aus bei fehlenden Preisen
oder gestörter Ladeplanung wieder mit einer Fehlermeldung scheitern, und ein
eingestellter Mindeststrom fällt bei Update und Rechtewartung wieder auf 6 A
zurück.

**Web-PIN:** Einzelne Seiten mit Anlagendaten sind unter 5.6.5 bei Zugriff von
außen wieder ohne Anmeldung lesbar.

**Daten und Dienste:** 5.6.6 ändert keine Datenbankstruktur und führt keine
neuen systemd-Units ein. Zusätzliche Felder in Zustandsdateien wertet 5.6.5
nicht aus.

## Rückfall von 5.6.5 auf 5.6.4a

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.4a` setzen und `sudo
docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Preise und Auswertungen:** Unter 5.6.4a fehlen verspätet veröffentlichte
SMARD-Preise des Folgetags wieder bis zu ihrer Veröffentlichung. Langzeit- und
EEG-Auswertung, Sonnenstandkurve und Speicherplan lesen die kWp wieder nur aus
den Dachflächen-Zeilen.

**Speicher:** Die neue Speicherregelung begrenzt im Halten rund ums Netzladen
wieder auf die Ladekurve.

**Oberfläche:** Der Config-Editor zeigt die PV-Einstellungen wieder in der
bisherigen Form; Einträge im Kasten „PV-Flächen und Wechselrichtergruppen“
bleiben gespeichert. Das Anlagenbild liest die Dachflächen wieder nur aus den
Zeilen.

**Daten und Dienste:** 5.6.5 ändert keine Datenbankstruktur und führt keine
neuen Dienste ein. Zusätzliche Felder in Zustandsdateien wertet 5.6.4a nicht
aus.

## Rückfall von 5.6.4a auf 5.6.4

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.4` setzen und `sudo
docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Config-Editor:** Unter 5.6.4 bleibt „Alle Änderungen speichern“ wieder ohne
Reaktion, wenn ein Feld in einem zugeklappten Bereich einen unzulässigen Wert
enthält.

**Daten und Dienste:** 5.6.4a ändert keine Datenbankstruktur und führt keine
neuen Dienste ein.

## Rückfall von 5.6.4 auf 5.6.3

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.3` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Direktvermarktung:** Unter 5.6.3 sieht die Marktplanung für das Freihalten
vor einem günstigen Fenster wieder nur den eingestellten Vorlauf voraus und
bildet wieder Fenster „PV speichern“ auch bei günstigen positiven Preisen; der
Verkauf aus dem Speicher vor einem sonnigen Tag entfällt. Hat das Update den
„Preisfenster-Vorlauf“ von 240 auf 720 Minuten angehoben, bleibt bei einem
Rückfall ohne Backup der Wert 720 gespeichert; den Wert im Config-Editor
prüfen.

**Speicher:** Unter 5.6.3 führt bei eingeschalteter Direktvermarktung die
bestehende Speicherregelung; der Schalter „Neue Speicherregelung auch bei
Direktvermarktung (Test)“ bleibt dort ohne Wirkung. Die neue Speicherregelung
gibt zur Viertelstunde wieder kurz die Leistungsgrenzen frei und richtet sich
am Nachmittag wieder nach der Ladekurve des Folgetags.

**Oberfläche:** Die SoC-Prognose zeigt bei Halten mit späterem Nachladen
wieder eine Entladung bis zum Nachladen, und das Feld „Nachladen bei günstigem
Preis“ reicht wieder über das ganze Fenster. Das Wallbox-Diagramm kann während
einer Ladung wieder Lücken zeigen. Der Schalter „Neue Ansichten mit
Anlagenbild (Vorschau)“ steht wieder im Abschnitt der Wärmepumpe.

**Daten und Dienste:** 5.6.4 ändert keine Datenbankstruktur und führt keine
neuen Dienste ein. Zusätzliche Felder in Status- und Zustandsdateien und neue
Einstellungen wertet 5.6.3 nicht aus.

## Rückfall von 5.6.3 auf 5.6.2

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.2` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Speicher:** Unter 5.6.2 führt die bisherige Speicherregelung; der Schalter
„Neue Speicherregelung führt den Speicher (experimentell)“ bleibt dort ohne
Wirkung, die neue Regelung rechnet nur im Vergleich mit.

**Wallbox:** Die Lastspitzenkappung wirkt wieder nur auf Befehle, die ohnehin
gesendet werden, und senkt eine laufende Ladung nicht. Eine E3DC-Wallbox ohne
Fahrzeug bekommt bei einer Abschaltung wieder das Start-/Stopp-Umschaltsignal;
beim nächsten Anstecken kann wieder „Stoppwirkung prüfen“ erscheinen. Die
Statuszeile zeigt wieder „Wallbox führt autonom“.

**Wärmepumpe und Heizstab:** Unter 5.6.2 gibt es den Schalter „Wärme in die
Gesamtplanung einbeziehen“ wieder; ohne ihn bleiben Tariffenster-Heizen und
Negativpreis-Netzboost wirkungslos. Den Schalter nach dem Rückfall im
Config-Editor prüfen. Ein laufender Heizstab läuft ohne Sonne wieder aus dem
Akku weiter, und die Ausschalt-Schwelle „Mindestüberschuss minus 500 W“
gilt wieder. Ein Pro3EM-Wärmepumpenrelais schaltet knapp unter der
Ladestandsgrenze wieder sofort ab; „Vollgas 2h“ pausiert im Inselbetrieb
nicht.

**Oberfläche:** Das Anlagenbild zeigt den Phasenstrom wieder ohne Richtung und
ohne Außentemperatur. Die Speicherkarte kann bei aktiver Notstrom-Vorhaltung
wieder zwischen dem vollständigen Text und „Reglerstatus fehlt oder ist zu
alt“ wechseln.

**Daten und Dienste:** 5.6.3 ändert keine Datenbankstruktur und führt keine
neuen Dienste ein. Zusätzliche Felder in Status- und Zustandsdateien und neue
Einstellungen wertet 5.6.2 nicht aus.

## Rückfall von 5.6.2 auf 5.6.1

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.1` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Speicher:** Unter 5.6.1 gilt wieder der eigene Preis-Boost-Weg mit
Preisgrenze, Mindestdauer und SoC-Hysterese, auch ohne Marktpfad; diese Felder
nach dem Rückfall im Config-Editor prüfen. „Komfort-Ziel: Speicher max.“ folgt
wieder dem Höchst-SoC des Negativpreis-Boosts.

**Wallbox:** Beim Netzladen des Akkus hält die Wallbox wieder einen Anteil für
den Akku frei („Vorrang Akku-Netzladen“). Am Hausanschluss hebt sie den
Ladestrom wieder schon bei 0,5 A Abstand an. Ohne neues Budget endet eine PV-
oder Akkuladung wieder nach 45 Sekunden.

**Wärmepumpe:** Im Tariffenster wartet das Heizen wieder auf das Warmwasser,
und Warmwasser zählt wieder zum Energiekonto. Bei
Wärmepumpen mit direktem Startbefehl (etwa iDM) kommt der PV-Start wieder nicht
zustande. Bei Luxtronik kann ein Wechsel zwischen Heizung und Warmwasser nach
einem Dienststart wieder bis zum Ende der Wiedereinschaltsperre warten. Die
Auswahl „Sole – Flachkollektor“ erscheint als „Sole / Erdreich“; die Regelung
bleibt gleich.

**Oberfläche:** Der Config-Editor zeigt wieder die bisherige Gliederung. Der
Zielladen-Plan in der Prognose und das Anlagenbild des Energieflusses
entfallen; die Wärmepumpen-Ansicht hinter demselben Schalter bleibt. Der
Hinweis bei einem Datenausfall einer Wallbox fehlt im Dashboard wieder.

**Daten und Dienste:** 5.6.2 ändert keine Datenbankstruktur und führt keine
neuen Dienste ein. Zusätzliche Felder in Status- und Zustandsdateien und neue
Einstellungen wertet 5.6.1 nicht aus.

## Rückfall von 5.6.1 auf 5.6.0

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.6.0` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Wallbox:** Unter 5.6.0 gilt eine fehlende Wallboxmessung wieder als 0 W, und
die Leistung aus einem Shelly-Zähler oder aus Home Assistant zählt wieder. Fehlt
die Messung, begrenzt die Messlückenregel die Entladung unterhalb der
Hausakku-Untergrenze der Wallbox wieder auf eine feste Hausgrundlast plus
Wärmepumpe. Folgt eine Wallbox einer Absenkung nicht, bleibt sie wieder in
Betrieb, solange der Rahmen ihren Mindeststrom trägt. Fehlen die Phasenwerte des
E3DC-Leistungsmessers, endet eine laufende Ladung wieder erst nach fünf
Minuten. Bei der nativen E3DC-Wallbox gilt für die Phasenleistung wieder die
Grenze von 8 320 W je Phase.

**Wärmepumpe:** Das Tariffenster-Heizen startet wieder nicht, solange ein
anderer Speicherauftrag läuft, und der Mindest-Ladestand für Boosts gilt wieder
im Fenster. Der Netzbezug-Stopp gilt wieder ab 2,5 kW, auch im Tariffenster. Ist
nur Warmwasser zu bereiten, findet die Planung wieder keinen Start im Fenster.

**Speicher und Prognose:** Die gelernte Netzladeleistung geht bei Updates und
Dienstneustarts wieder verloren. Eine leer gespeicherte Liste „PV-Flächen und
Wechselrichtergruppen“ schaltet die PV-Prognose wieder ab; dann den Kasten
einmal öffnen und die Flächen übernehmen. Eine Schneemeldung beendet den PV-Tag
wieder; PV-Überschuss wird dann an der Ladekurve zurückgehalten.

**Daten und Dienste:** 5.6.1 ändert keine Datenbankstruktur und führt keine
neuen Dienste ein. Zusätzliche Felder in Status- und Zustandsdateien wertet
5.6.0 nicht aus.

## Rückfall von 5.6.0 auf 5.5.9

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.9` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Wallbox:** Unter 5.5.9 rechnet der Rahmen je Phase wieder mit der
Leistungsfaktor-Reserve (Standard 0,9). Bei einem kleineren Rahmen endet die
Ladung wieder, statt auf den Mindeststrom zu sinken, und eine Wallboxmessung
knapp über 32 A gilt wieder als Störung. Ein volles Auto begrenzt eine zweite
Wallbox wieder. Ist der Cloud-Ladestand abgelaufen, rechnet der Ladeplan
wieder mit 0 %.

**Schneeschalter und Prognose:** Den Schneeschalter gibt es unter 5.5.9 nicht;
eine laufende Schneemeldung endet mit dem Rückfall, und die gespeicherten
Schalter bleiben ohne Wirkung. Solcast-Anlagen, die einer einzelnen Dachfläche
zugeordnet sind, rechnet 5.5.9 für die ganze Gruppe. Nach einer erneuten
Aktualisierung kann die Stringzuordnung je Dachfläche fehlen; dann im
Config-Editor neu zuordnen. Das Training der Verbrauchsprognose läuft wieder
einmal je Woche am Sonntag.

**Speicher und Einstellungen:** Beim Netzladen mit Börsentarif lädt der
Speicher wieder zuerst ein Drittel am Fensteranfang. Der Börsenpreis-Index
trägt wieder seinen früheren Namen, und der Schalter „Eco“ im Ladeplan wirkt
wieder bei jedem Tarif. „nur Prognose-Defizit“ beim Heizstab-Netzboost
erscheint wieder; ein gespeicherter Wert gilt wieder.

**HA-Zweitsystem:** Unter 5.5.9 gelten wieder die dortigen Einstellungen
„Auto-Failover“ und Ausfall-Timeout.

**Daten und Dienste:** 5.6.0 ändert keine Datenbankstruktur und führt keine
neuen Dienste ein. Die Dateien des Schneeschalters unter `data/` wertet 5.5.9
nicht aus.

## Rückfall von 5.5.9 auf 5.5.8

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.8` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Zugriff und Web-PIN:** 5.5.8 sperrt den Zugriff von außen ohne Web-PIN nicht,
sondern zeigt nur einen Hinweis. Mit gesetzter Web-PIN verlangt 5.5.8 auch im
Heimnetz für das Dashboard die Anmeldung.

**Wallbox:** Die frühere 6-A-Phasenerkennung an festen E3DC-Wallboxen und der
Start-Hold mit Akkureservierung wirken unter 5.5.8 wieder. Eine feste
E3DC-Wallbox mit höchstens 17 A und Ruhemeldung „eine Phase“ startet unter 5.5.8
mit Netzfreigabe nur mit einphasigem Fahrzeugprofil. Mit 5.5.9 gewählte
Fahrzeugprofile bleiben gespeichert und gültig.

**Speicher und Prognose:** Ohne aktive Einspeisegrenze wertet 5.5.8 Export
wieder als Abregeldruck. Auf langsameren Geräten kann das Netzladen wieder ohne
Pause beginnen. Der Korrekturfaktor der ML-Verbrauchsprognose rechnet wieder
gegen die korrigierte Prognose; zusätzlich gespeicherte Vergleichswerte wertet
5.5.8 nicht aus. „Freigabe-Entprellung“ der Lastspitzenkappung gilt wieder,
soweit der Wert noch gespeichert ist.

**Einstellungen:** Der Marktpfad-Schalter heißt unter 5.5.8 wieder
„Netzdienlichen Eco-Modus aktivieren“; der gespeicherte Wert gilt unverändert.
Ausgeblendete Werte erscheinen wieder.

**Daten und Dienste:** 5.5.9 ändert keine Datenbankstruktur und führt keine
neuen Dienste ein. Der Zeitpunkt des ersten Zugriffs von außen liegt unter
`data/`; 5.5.8 wertet ihn nicht aus.

## Rückfall von 5.5.8 auf 5.5.7

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.7` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Web-PIN und Zugangsdaten:** 5.5.7 wertet „Domainzugriff ohne Web-PIN“ nicht
aus und zeigt keinen Hinweis. Config-Editor und Seite „Wallbox“ liefern
gespeicherte Geheimnisse unter 5.5.7 wieder als Feldwerte an den Browser.

**Phasenwerte und Wärmepumpe:** Ein gespeicherter Wert für „Phasen invertieren“
kann unter 5.5.7 wieder wirken; nach dem Rückfall unter „E3DC
System-Verbindung“ prüfen. Für „Wärmepumpe im Hauswert“ bietet 5.5.7 wieder die
automatische Auswahl; den gespeicherten Wert prüfen.

**Speicher und Messfristen:** Markt-Netzladen und Halten folgen wieder dem
Ablauf von 5.5.7 mit gleichmäßiger Kleinladerate. Einstellungen, die 5.5.8 nicht
mehr auswertet, gelten unter 5.5.7 wieder, soweit sie noch gespeichert sind.

**PV-Prognose und Leistungsverlauf:** 5.5.7 verwendet den
Solcast-Zwischenspeicher von 5.5.8 nicht; ein erfolgreicher Neuabruf benötigt je
Site einen Abruf aus dem Tageskontingent. Lücken im Leistungsverlauf aus der
Zeit mit 5.5.8 zeigt 5.5.7 als Nullwerte an.

**Daten und Dienste:** 5.5.8 ändert keine Datenbankstruktur und führt keine
neuen Dienste ein. Die Vergleichsdaten der neuen Speicherregelung liegen nur in
der Ramdisk; 5.5.7 wertet sie nicht aus.

## Rückfall von 5.5.7 auf 5.5.6

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.6` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern.

**Hausabsicherung:** 5.5.6 verwendet den im E3DC hinterlegten Systemwert nicht.
Nach dem Rückfall den Eintrag unter „Wallbox & Fahrzeug“ prüfen und bei Bedarf
die tatsächliche Absicherung eintragen. Die Bestätigung „Systemwert
überschreiben“ und die „Betriebsart für Beobachten“ wertet 5.5.6 nicht aus.

**Pause, Not-Aus und Ladepunktsperre:** Nach dem Rückfall den Zustand jedes
Ladepunkts auf der Seite „Wallbox“ prüfen. Eine Pause an einer leeren Box wird
unter 5.5.6 wieder sofort aufgehoben.

**Sofort bis Preislimit:** Unter 5.5.7 entfernte 99-Stunden-Sofortpläne kommen
nicht zurück. Die Betriebsart folgt wieder den bisherigen Regeln von 5.5.6.

**Daten und Dienste:** 5.5.7 ändert keine Datenbankstruktur und führt keine neuen
Dienste ein. Die in 5.5.7 entfernten wirkungslosen Einstellfelder bleiben,
soweit gespeichert, ohne Wirkung in der Konfiguration.

## Rückfall von 5.5.6 auf 5.5.5c

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.5c` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten. Das Image von 5.5.5c startet seinen E3DC-WebSocket-Dienst wieder
selbst; dafür ist nichts einzurichten. Beim Start bereinigt 5.5.5c die
Konfiguration und entfernt dabei gespeicherte Pausen und Ladepunktsperren.
Eine unter 5.5.6 gesetzte Pause oder Sperre gilt danach nicht mehr.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Es stellt Programmstand,
Konfiguration und die darin gesicherten Betriebsdaten von vor dem Update
wieder her, einschließlich der Dienst-Unit des E3DC-WebSocket-Dienstes und der
Apache-Site mit der Weiterleitung `/ws`. Nach dem Update geänderte
Einstellungen und hinzugekommene Statistik- und Diagnosedaten sind darin nicht
enthalten und vorher gesondert zu sichern. Pause und Ladepunktsperre stehen
danach wieder auf dem Stand vor dem Update.

**Pause, Not-Aus und Ladepunktsperre:** Nach dem Rückfall den Zustand jedes
Ladepunkts auf der Seite „Wallbox“ prüfen und Pause, Sperre oder Not-Aus bei
Bedarf neu setzen. Unter 5.5.5c bleiben sie nicht in jedem Fall über einen
Neustart oder Containerstart erhalten, und es gelten die bisherigen
Stopp- und Freigaberegeln.

**Konfiguration:** 5.5.6 führt keine neuen Einstellfelder ein. Die in 5.5.6
entfallenen Felder „Beharrung 3p→1p (s)“, „Vorlauf 1p→3p (s)“,
„Export-Wh 1p→3p (Wh)“, „Symmetrie-Klausel 1p→3p“ und „Phasen-Halt (s)“
bleiben mit ihren gespeicherten Werten in der Konfiguration und gelten unter
5.5.5c wieder; ohne eigenen Wert gelten die Standardwerte von 5.5.5c. Ein
leeres oder auf 0 gesetztes Reservefeld („Hausreserve (%)“ bzw.
„Fallback-Reserve (%)“) bleibt erhalten; unter 5.5.5c sperrt E3DC-Control an
der Notstromreserve die Entladung wieder selbst.

**Daten:** Statistikdatenbank, Minutenhistorie und Tagesarchive bleiben
erhalten. 5.5.5c ignoriert die neuen Spalten für Minuten ohne Wallbox-Messwert
und für die nur per MQTT gemessene Wallbox; diese Wallbox erscheint dann
wieder im Hausverbrauch, und fehlende Tageswerte können wieder als 0
erscheinen. Die stündliche Sicherung der Minutenhistorie entfällt; es gilt
wieder die tägliche Sicherung. Zusätzliche Felder in Status- und
Zustandsdateien, etwa die gelernte Ladeleistung je Ladezustand oder Angaben
des Wallbox-Regelkerns, wertet 5.5.5c nicht aus und kann sie beim nächsten
Speichern entfernen.

**Verhalten unter 5.5.5c:** Die Wallboxen regeln wieder mit der bisherigen
Regelung einschließlich Einschwingfrist, Anhebungstreppe, Grid-Wächter und
der Phasenzeiten aus der Konfiguration; ein gesperrtes Budget
beendet eine Ladung dann nicht nach der Datenfrist. Die Preisplanung bewertet
die Livewerte wieder nach ihrer Rechenzeit, sodass auf langsamen Geräten
Netzladefenster mit „Livewerte nicht nutzbar“ entfallen können. Eine
Unterbrechung der Planquelle wird wieder bis zu 15 Minuten überbrückt. Fehlt
der Wärmepumpe ein vertrauenswürdiges Energiekonto, warten neue optionale
PV-Starts wieder bis zu 24 Stunden.

**Dienste:** 5.5.6 führt keine neuen Dienste oder systemd-Units ein und
entfernt den E3DC-WebSocket-Dienst. Nach dem Rückfall läuft er wieder; eine
erneute Aktualisierung auf 5.5.6 entfernt ihn erneut.

## Rückfall von 5.5.5c auf 5.5.5b

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.5b` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten. Das Image von 5.5.5b enthält PHP 8.2.34 und damit die mit 5.5.5c
geschlossenen Lücken CVE-2026-109618 und CVE-2026-109619; ein Rückfall ist
deshalb nur für eine kurze Diagnose sinnvoll.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). 5.5.5c ändert hier nur die
Versionsangabe; das PHP des Betriebssystems bleibt beim Rückfall auf dem
installierten Stand.

**Konfiguration und Betriebsdaten:** 5.5.5c ändert weder Konfiguration noch
Betriebsdaten.

**Dienste:** 5.5.5c führt keine neuen Dienste oder systemd-Units ein.

## Rückfall von 5.5.5b auf 5.5.5a

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.5a` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Es stellt Programmstand,
Konfiguration und die darin gesicherten Betriebsdaten von vor dem Update
wieder her; nach dem Update geänderte Einstellungen und hinzugekommene
Statistik- und Diagnosedaten sind darin nicht enthalten und vorher gesondert zu
sichern.

**Konfiguration:** 5.5.5b führt das Feld „Modell“ für die E3/DC Multi Connect
ein. Ein dort gespeicherter Wert bleibt beim Rückfall in der Konfiguration
stehen; 5.5.5a wertet ihn für die Phasenumschaltung nicht vollständig aus, die
eigene 6-A-Phasenerkennung läuft dann wieder parallel zur Wallbox. Nach einem
erneuten Update gilt die gespeicherte Auswahl wieder. Eigene Standortwerte
bleiben unverändert; ohne eigenen Standort nutzt 5.5.5a wieder seine bisherige
Vorgabe.

**Betriebsdaten:** 5.5.5b ergänzt den Zustand des Heizstab-Managers um einen
Laufzeitbeleg für das Wärmepumpen-Relais am Shelly Pro3EM. 5.5.5a wertet ihn
nicht aus und kann ihn beim nächsten Speichern entfernen. Nach einem erneuten
Update beginnt bei fehlendem Beleg einmalig der konservative Mindestlaufhalt.

**Verhalten unter 5.5.5a:** Die Korrekturen von 5.5.5b stehen dort nicht zur
Verfügung: Ein fehlender Ladezustand des Hausakkus wird im Heizstab-Manager
wieder als 0 % gelesen, eine Wärmepumpe am Shelly-Pro3EM-Relais kann dann ohne
Mindestlaufzeit abgeschaltet werden, und bei „Mindest-SOC (%)“ = 0 kann ein
unbekannter Wert wieder eine Freigabe ergeben.

**Dienste:** 5.5.5b führt keine neuen Dienste oder systemd-Units ein.

## Rückfall von 5.5.5a auf 5.5.5

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.5` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Es stellt Programmstand,
Konfiguration und die darin gesicherten Betriebsdaten von vor dem Update
wieder her; nach dem Update geänderte Einstellungen und hinzugekommene
Statistik- und Diagnosedaten sind darin nicht enthalten und vorher gesondert zu
sichern.

**Konfiguration:** 5.5.5a führt keine neuen Einstellungen ein. Es entfallen
deshalb keine Einstellungen beim Rückfall, und nach einer erneuten
Aktualisierung müssen keine Werte neu eingetragen werden.

**Betriebsdaten:** 5.5.5a ergänzt vorhandene Statusdateien um optionale Felder
(Phasenwechsel-Sperre und Sitzungsenergie nativer E3DC-Wallboxen, Haltezeitpunkt
des Speicherreglers, offene SG-Rücknahme und Wiederanlauffrist der
Wärmepumpe). Die Statusdateien und ihre Schemakennungen bleiben kompatibel; ein
Rückfall auf 5.5.5 und ein späteres erneutes Update auf 5.5.5a sind möglich.
5.5.5 wertet die zusätzlichen Felder nicht aus und kann sie beim nächsten
Speichern entfernen. Diese Schutzfristen und Sitzungsenergiedetails bleiben über
einen Rückfall deshalb nicht zuverlässig erhalten; währenddessen gilt das
bisherige Verhalten von 5.5.5. Nach dem erneuten Update prüft 5.5.5a fehlende
Angaben neu; eine unbekannte Sitzungsenergie gilt nicht als bestätigte 0 kWh.

**Verhalten unter 5.5.5:** Die Korrekturen von 5.5.5a stehen dort nicht zur
Verfügung: Die Strom-Schrittweite kann im allgemeinen Regelpfad wieder auf ganze
Ampere gerundet werden, die zentrale PV-Aufteilung kann wieder das beschriebene
Start-Stopp-Flattern zeigen, die Phasenwechsel-Sperre einer nativen
E3DC-Wallbox entfällt nach einem Neustart, ein unbekannter Stromdeckel kann den
Regelzyklus einer nativen E3DC-Wallbox abbrechen, und automatische
Wärmepumpen-Starts prüfen keine fremde Sperre. Wer die zentrale PV-Aufteilung
eingeschaltet hat, schaltet sie vor dem Rückfall im Config-Editor unter
„E3DC-Heimspeicher“ (früher „Speicher & Konfiguration“) → „Experimentelle Speicherregelung“ →
„Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“ auf „Aus (Standard)“.

**Dienste:** 5.5.5a führt keine neuen Dienste oder systemd-Units ein.

## Rückfall von 5.5.5 auf 5.5.4

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.4` setzen und
`sudo docker compose up -d` ausführen; die vorhandenen Daten-Volumes bleiben
erhalten. Beim Start bereinigt 5.5.4 die Konfiguration und entfernt die in
5.5.5 neuen Einstellungen. Die vorher angelegte Sicherung unter
`data/config_backups/` enthält sie weiterhin. Automatische
Konfigurationssicherungen werden auf die 20 neuesten begrenzt; die benötigte
Sicherung deshalb rechtzeitig außerhalb dieses Ordners aufbewahren. Nach einer
erneuten Aktualisierung auf 5.5.5 die zuvor verwendeten Werte im Config-Editor
wieder einstellen:

- „Notstrom-Vorhaltung“, „Notstrom-Vorhalt am Abend (kWh Speicherinhalt)“,
  „Bezugszeit (Ortszeit)“, „Versorgung mindestens bis (bestätigte Ortszeit)“,
  „Reserve-Netzladen (bei Halten)“ und „Höchster Bezugspreis (ct/kWh)“;
- „Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“;
- „Name Anlage 2“, „Zweiter Shelly-Zähler IP“, „Phase / Kanal“ und
  „Zählertyp Anlage 2“ der zweiten Klimaanlage;
- „Haus-Tagesreferenz für ML (kWh)“ und „Bisheriges ML-Training verwenden“;
- „Werte zyklisch wiederholen (s)“, „WP-Leistungs-Topic (optional)“ und
  „MQTT-Fahrzeug-Freigabeliste (optional)“;
- „openWB Benutzer“ und „openWB Passwort“ je Wallbox; die Zertifikatsbindung
  über „Zertifikat prüfen und bestätigen“ erneut herstellen, ein
  Konfigurationsimport ersetzt diese lokale Bestätigung nicht;
- „Akkuverschleiß“, „Speicher-Wirkungsgrad“, „Mindestmenge je
  Netzladeauftrag“ und „Kapazitätsanteil der Mindestmenge“.

Nicht zuvor verwendete Optionen müssen nicht eingeschaltet werden.

**openWB mit Benutzerverwaltung:** 5.5.4 kennt den angemeldeten HTTPS- und
MQTT-Lesezugang von 5.5.5 nicht und liest den Status über die bisherige
unverschlüsselte Schnittstelle. Ist an der openWB die Benutzerverwaltung oder
HTTPS-Zwang aktiv, fällt die Anbindung einschließlich Status- und
Fahrzeugdaten unter 5.5.4 aus. Soll der bisherige Zugang wieder genutzt
werden, Benutzerverwaltung und HTTPS-Zwang vor dem Rückfall an der openWB
abschalten. Eine direkt angebundene openWB Pro nutzt einen eigenen Treiber und
ist davon nicht betroffen.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Es stellt Programmstand,
Konfiguration und die darin gesicherten Betriebsdaten von vor dem Update
wieder her; nach dem Update geänderte Einstellungen und hinzugekommene
Statistik- und Diagnosedaten sind darin nicht enthalten und vorher gesondert zu
sichern. Der private ML-Store ist vom Update-Backup ausgenommen; ein früheres
ML-Modell stellt es deshalb nicht wieder her.

**Daten:** Beim Docker-Imagewechsel bleiben Statistikdatenbank,
Klima-Historie, Prognosediagnose und ML-Store in ihren Volumes erhalten;
5.5.4 ignoriert die neuen Spalten und Tabellen. Neue
Klima-Messungen verwenden wieder nur den ersten Zähler, die Aufteilung auf zwei
Anlagen wird nicht fortgeführt, und unbekannte Klima-Werte können wieder als 0
erscheinen. Die Archive je PV-Fläche und MPPT wertet 5.5.4 nicht aus; die
normale Löschung alter Prognoserohdaten läuft weiter. Ein unter 5.5.5
trainiertes ML-Modell lädt 5.5.4 weiter; erst ein neues Training nutzt wieder
das Verfahren von 5.5.4.

Der „Marktverlauf“ ist eine Ergänzung des Speicherplans ohne eigenes Archiv;
5.5.4 ersetzt den Plan beim nächsten Planlauf. Die Netzladeplanung verwendet
unter 5.5.4 wieder 1500 Wh festen Sockel und 5 % Kapazitätsanteil als
Mindestmenge, 5.5.5 ohne eigene Werte 0 Wh und 5 %. „Notstrom-Vorhaltung“ und
„Reserve-Netzladen (bei Halten)“ gibt es unter 5.5.4 nicht; die bisherige
Notstromreserve bleibt davon unberührt. Die Auswahl „MQTT-Wärmepumpe (nur
Anzeige)“ kennt 5.5.4 nicht; bei ihrer Verwendung vor dem Rückfall einen
unter 5.5.4 vorhandenen Wärmepumpentyp auswählen.

**Dienste:** 5.5.5 führt keine neuen Dienste oder systemd-Units ein.

## Rückfall von 5.5.4 auf 5.5.3c

**Docker:** Auf dem Host in `.env` `E3DC_IMAGE_TAG=v5.5.3c` setzen und
`sudo docker compose up -d` ausführen. Beim Start bereinigt 5.5.3c die
Konfiguration und entfernt dabei den in 5.5.4 neuen Schalter
„Kostenansicht je Viertelstunde“. Die vorher angelegte Sicherung unter
`data/config_backups/` enthält ihn weiterhin; nach einer erneuten
Aktualisierung auf 5.5.4 den Schalter im Config-Editor unter
Tarif & Strompreise wieder einschalten.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Es stellt Programmstand und
Konfiguration von vor dem Update wieder her; nach dem Update geänderte
Einstellungen sind darin nicht enthalten.

**Daten:** Die Tabellen der Kostenhistorie bleiben in der Statistikdatenbank;
5.5.3c ignoriert sie. Tage, die 5.5.4 mit dem Hausverbrauch nach der
Energiebilanz archiviert hat, bleiben erhalten; ab dem Rückfall archiviert
5.5.3c neue Tage wieder nach dem bisherigen Verfahren. Wurde unter 5.5.4 die
Nachberechnung der Tagesstatistik angewendet und soll sie zurückgenommen
werden, den Rückweg aus `doc/Statistik_Wartung.md` vor dem Rückfall
ausführen; 5.5.3c kennt diesen Befehl nicht.

## Rückfall von 5.5.0 auf 5.4.x

**Docker:** Ein Rückfall auf 5.4.6d erfolgt auf dem Host mit
`E3DC_IMAGE_TAG=v5.4.6d` in `.env` und `sudo docker compose up -d`; ein
Rückfall auf ein älteres Root-Image bleibt dem Host-Helfer vorbehalten (siehe
[Docker-Dokumentation](Docker_Dokumentation.md)). Beim Rückfall auf 5.4.x
entfernt die Konfigurationsbereinigung der älteren Version die in 5.5.0 neuen
Einstellungen (u. a. Bluelink-Zugang, Zusatzwechselrichter, Marktprofil, neue
Wallbox-Phasenparameter). Die beim Start angelegte Sicherung unter
`data/config_backups/` enthält sie weiterhin; nach einer erneuten
Aktualisierung auf 5.5.0 die Werte dort nachsehen und neu eintragen. Die
Bluelink-Anbindung von 5.4.x benötigt ihren bisherigen Refresh-Token, den 5.5.0
aus der Konfiguration entfernt hat; er steht in der vor dieser Bereinigung
angelegten Sicherung unter `data/config_backups/` und muss nach dem Rückfall
wieder eingetragen werden. Automatische Sicherungen in diesem Ordner werden
auf die 20 neuesten gekürzt; neue entstehen bei jedem Containerstart und beim
Speichern im Konfigurationseditor. Die benötigte Sicherung deshalb rechtzeitig
an einen anderen Ort kopieren: die mit dem Refresh-Token direkt nach dem
Update auf 5.5.0, die mit den neuen Werten direkt nach dem Rückfall.

**Bare Metal:** Der Rückweg ist das beim Update angelegte verifizierte Backup
(siehe „Betriebsdaten wiederherstellen“). Es stellt Programmstand und
Konfiguration von vor dem Update wieder her; unter 5.5.0 neu eingetragene
Werte wie Bluelink-Zugang oder Zusatzwechselrichter sind darin nicht enthalten.
Sicherungspunkte werden ab 5.5.0 je Datei komprimiert, Update-Backups ebenso
wie manuell angelegte (siehe [Backup](Backup.md)); ältere Versionen lesen
dieses Format nicht. Nach dem Rückfall auf 5.4.x lassen sich die unter 5.5.0
angelegten Sicherungspunkte deshalb erst nach einer erneuten Aktualisierung
auf 5.5.0 wiederherstellen.

## Gebundene Recovery in 5.4.5a

Der Simple-Stable-Updater verwendet vor einem neuen Backup oder Dateiaustausch
unter demselben systemweiten Update-Lock den vollständigen Recovery-Resolver
des regulären Updaters. Nur eine vollständig an Installation, Vorbereitung,
Backup und Updatejournal gebundene frühe Unterbrechung darf abgeschlossen oder
bereinigt werden. Unklare, fremde, widersprüchliche oder bereits weiter
fortgeschrittene Zustände bleiben fail-closed; die neue Release-Transaktion
beginnt dann nicht.

Recovery-Dateien, Backups und Startschutz-Einträge niemals einzeln löschen oder
verschieben. Starte stattdessen den offiziellen Stable-Updater erneut und
behebe ausschließlich die dort konkret genannte Ursache. Ein bloß vorhandener
Rest ist weder ein Rückfallbeleg noch eine Löschfreigabe.

## Start- und Rückfallwahrheit in 5.4.4i

5.4.4i bindet alle steuernden Dateitypprüfungen von Web-Launcher und
Community-Bootstrap an die C-Locale und übergibt dieselbe Umgebung ausdrücklich
an den systemd-Worker. Lokalisierte `stat`-Ausgaben können zulässige
root-kontrollierte Pfade damit nicht fälschlich ablehnen. Eigentümer-, Modus-,
Symlink-, Hardlink- und Pfadschutz bleiben erhalten.

Der enthaltene Stand aus 5.4.4h beginnt Ziel-Updater und Produktpfad erst nach der beidseitigen
Bestätigung des laufenden Systemjobs. Der installierte Dispatcher löst auch
Release und Download erst danach auf; der eigenständige Community-Bootstrap
darf das private Zielrelease vorab binden, führt es aber noch nicht aus. Scheitert diese
Bestätigung, bleibt der Produktzustand nachweislich unverändert. Geht der
Prozess erst nach bestätigtem Ausführungsbeginn verloren, ist der erreichte
Zustand nicht allein aus dem Laufzeitmarker ableitbar: Protokoll, verifiziertes
Backup, möglicher Rücklauf und Abschlussstatus sind vor einem erneuten Start zu
prüfen.

## Backup und Rückweg seit 5.4.4g

5.4.4g lässt den heruntergeladenen Ziel-Updater das Vollbackup bei laufenden
Diensten erstellen. Erst für die ruhende Daten-Nachsicherung, Releaseprojektion
und Rechte-Reparatur werden die betroffenen Dienste kurz gestoppt; danach
startet der benötigte Dienstsatz neu. Das Nutzer-`.git` ist weder Update- noch
Rückfallautorität. Ein kontrollierter Abbruch vor dem Zielzustand verwendet den
vom aktuellen Ziel-Updater gebundenen Sicherungspunkt.

Die exakt bestätigte produktive RAM-Disk bleibt vom Dateiaustausch
ausgenommen. Eine ausdrücklich benannte Altdatei wird fd-gebunden über ihren
eigenen bestätigten Mountroot entfernt. Nach einem Rücklauf normalisiert der Ziel-Updater die bekannten
Webrechte vor dem Neustart. Master und Slave übergeben aktivierte
Regelungsdienste an HA; Shadow und zuvor aktive, aber deaktivierte Dienste
werden direkt gestartet, ohne zusätzliches festes Zeit-Endgate.

Nach der Projektion stellt der Ziel-Updater für eine beibehaltene
`external_pv_topology.json` den Installationsnutzer, die Webgruppe und den
gemeinsamen Lesemodus `0664` wieder her. Die übrigen Konfigurations- und
Geheimnisdateien behalten ihre strengeren Rechteverträge.

Der private Release-Checkout bleibt `0700`/`0600`; der Live-Produktbaum wird
mit definierten Lese- und Ausführungsrechten veröffentlicht. Kann `www-data`
danach den gebundenen Pfadresolver oder die Installer-Importkette nicht lesen,
gilt der Zielzustand als unbestätigt und der Updater stellt Vollbackup und
ruhende Daten-Nachsicherung wieder her, bevor der alte Dienstsatz startet.

Die ruhende Nachsicherung gehört während dieses Fensters zur Familie ihres
Vollbackups. Nach bestätigtem Zielstand wird sie sicher entfernt. Dauerhaft
gilt ein Zielbestand von maximal drei automatisch verwalteten
System-Backup-Familien und separat maximal drei Web-Installer-Sicherungen.
Schutzbindungen dürfen diese Zielgrenzen vorübergehend überschreiten; ein
aktuell geschützter Rückfallstand wird niemals erzwungen gelöscht.

`ENOSPC`, `EROFS`, `EACCES` und mehrere gleichrangige Installationen werden mit
einer konkreten Prüf- und Fortsetzungsanweisung ausgegeben. Bei mehreren
Instanzen bleibt der Bestand unverändert, bis ein eindeutiges Ziel gewählt
wurde.

## Backup und direkter Updateweg in 5.4.4c

5.4.4c erstellt das Vollbackup bei laufenden Diensten und ergänzt nach genau
einem kurzen Dienststopp die Nachsicherung der nun ruhenden veränderlichen
Daten. Erst danach werden Produktdateien, Webdateien, Rechte, Core-Units und
Launcher direkt aus dem Zielrelease ausgetauscht und die benötigten Dienste neu
gestartet. Der Backup-Pfad bleibt in der Ausgabe sichtbar und ist der
Wiederherstellungspunkt für Betriebsdaten.

Der Normalpfad verwendet weder den alten Release-Finalizer noch dessen
Same-Filesystem-Bedingung oder den persistenten Recovery-Bootblock. Das
Nutzer-`.git` ist keine Update- oder Rückfallautorität. Ein erneut gestarteter
Same-Version-Lauf dient der Reparatur des installierten Releasebestands. Kann
ein defekter 5.4.4b-Launcher den Ziel-Updater noch nicht erreichen, ist einmalig
`sudo /bin/sh ./e3dc-update-bootstrap` nötig. EMS- und Hardwarelogik bleiben
gegenüber 5.4.4b unverändert.

## Kurze Updateunterbrechung und gebundener Rückweg in 5.4.4b

5.4.4b lässt Dienste und Hardware-Writer während Download, Zielprüfung und
vollständigem Backup weiterlaufen. Der neue Ziel-Updater stoppt sie erst für
die abschließende Produkt-, Rechte- und Unit-Projektion. Der Rückweg ist an
genau dieses geprüfte Backup, die Instanz, den Ausgangsstand und die laufende
Transaktion gebunden. Erst ein bestätigter Dienst- und Health-Endzustand
schließt die Transaktion ab.

Ein unterbrochener Abschluss wird nicht durch einen neuen Updateversuch
überfahren. Ein exakt als `committed` belegter Sicherheitsrest aus 5.4.4 oder
5.4.4a darf ohne erneute Produktmutation bereinigt werden, wenn Receipt,
Backup, Marker, Drop-ins und Instanz weiterhin identisch gebunden sind. Ein
`pending`, gemischter oder widersprüchlicher Zustand bleibt fail-closed; die
Ausgabe nennt das zu prüfende Journal und den nächsten sicheren Befehl.

Für Docker bindet der Host-Helfer Ausgangsimage und Kandidat getrennt. Ein
fehlgeschlagener Kandidat wird gestoppt und der belegte Ausgangsstand wieder
gestartet. Der öffentliche parentlose Rollback-Root `v5.3.2b` und sein Digest
bleiben unverändert. Er ist weiterhin kein Bare-Metal-Programm-Rückfall.

## Ein-Datei-Update und Rückweg in 5.4.4a

5.4.4a macht `e3dc-update-bootstrap` zum portablen vorwärtsgerichteten
Updateeinstieg für heterogene Altinstallationen. Der damit gestartete
veröffentlichte Updatepfad erkennt Installationsroot, Installationsbenutzer und
Anlagenrolle eindeutig und arbeitet als gemeinsamer root-eigener
Hintergrundauftrag. Der vorhandene Alt-Updater,
lokale Git-Metadaten, Dirty-Status und historische Dateimodi sind keine
vorgelagerte Rückfall- oder Updateautorität. Mehrdeutige Installationen oder
Rollen bleiben gesperrt.

Der Rückweg bleibt an das vor jeder Produktmutation erstellte und geprüfte
Backup sowie die konkrete Transaktion gebunden. Erst danach werden Writer und
Dienste gestoppt, Dateien und Rechte projiziert und Dienststart sowie
Gesundheit geprüft. Der Ein-Datei-Bootstrap ist kein freier Programm-Rollback;
freie Commits und nicht gebundene Zielstände bleiben ausgeschlossen. EMS-,
Direktvermarktungs-, Wallbox- und Hardwarelogik entsprechen unverändert 5.4.4.

## Konsolidierter Update- und Rückweg in 5.4.4

5.4.4 führt den gebundenen Rückfallvertrag fort. Der Web-Updater führt den
veröffentlichten Zielcode aus einem root-eigenen Snapshot aus, hält den
tatsächlichen Installationsroot aber getrennt gebunden. Erst nach erstelltem
und geprüftem Backup und bestätigter Writer-Ruhe werden Dateien, Rechte und
eng bekannte historische Dienstdarstellungen auf den Zielstand gebracht.
Scheitern Kopie, Rechteprojektion, Dienststart oder Healthcheck, bleibt der
Rückweg an genau diese Sicherung und Transaktion gebunden.

Frühere Dateirechte, ein redundanter alter Storage-Override oder eine neu
benötigte Laufzeitumgebung sind im ausdrücklich gestarteten Downloadpfad kein
eigenständiger Rückfallgrund. Unsichere Pfade, Links, nicht eindeutig
gebundene Systemdateien, konkurrierende Writer und ein ungültiges Backup
werden dadurch nicht freigegeben.

## Fehlender Backup-Root im Download-Bootstrap in 5.4.3s

5.4.3s legt im administrativen Root-Download-Bootstrap einen wirklich
fehlenden kanonischen Backup-Root sicher an. Danach bleibt der Update- und
Rückfallablauf unverändert: Backup erstellen und prüfen, Dienste stoppen,
Dateien und Rechte aktualisieren, Dienste starten und ihren Zustand prüfen.
Ein bereits vorhandener unsicherer oder widersprüchlicher Pfad bleibt
gesperrt; EMS-, Direktvermarktungs-, Wallbox- und Hardwarelogik ändern sich
nicht.

## HA-Rollenanker im Download-Bootstrap in 5.4.3r

5.4.3r darf beim ausdrücklich mit Rolle und Peer gebundenen
Download-Bootstrap einen wirklich fehlenden HA-Rollenanker aus dieser bereits
bestehenden Bindung erzeugen. Die Erzeugung erfolgt erst nach verifiziertem
Backup und bestätigter Writer-Ruhe. Der Rückfallvertrag bleibt unverändert;
EMS-Regelung und Hardwareausgänge ändern sich nicht.

## Bootstrap-Finalizer in 5.4.3q

5.4.3q ruft `visudo` im Finalizer des administrativen Download-Bootstraps über
den absoluten Pfad `/usr/sbin/visudo` auf. Der Rückfallvertrag sowie sämtliche
übrigen Update- und Sicherheitsgrenzen bleiben unverändert; EMS-Regelung und
Hardwareausgänge ändern sich nicht.

## Rettungsupdate in 5.4.3o

Der Download-Bootstrap von 5.4.3o ist ein vorwärtsgerichteter administrativer
Rettungsweg, kein freier Programm-Rollback. Er erstellt und verifiziert zuerst
das externe Backup, stoppt die Writer und projiziert anschließend den
veröffentlichten Zielstand. Ein Fehler führt weiterhin ausschließlich über das
gebundene Backup zurück; freie Commits und ein Rückfall über den beschädigten
Alt-Updater bleiben ausgeschlossen.

## Bootstrap-Eigentümer in 5.4.3p

5.4.3p erzeugt die neue `.git`-Fläche des Download-Bootstraps als den zuvor
eindeutig gebundenen Installationsbenutzer. Der Rückfallvertrag ändert sich
nicht: Verifiziertes Backup, bestätigte Writer-Ruhe und sämtliche Safety-Gates
bleiben verpflichtend; EMS-Regelung und Hardwareausgänge bleiben unverändert.

## Rollenanker-Restoregrenze in 5.4.3n

5.4.3n akzeptiert ausschließlich den kanonischen Pfad
`/etc/e3dc-control/instance_role.json` mit `root:www-data 0640` als
privilegierte Restorequelle. Die private Backup-Payload bleibt
`root:root 0600`. Für alle anderen privilegierten Systempfade gilt weiterhin
der strenge `root:root`-Vertrag; ein falscher Pfad, eine abweichende Gruppe
oder ein anderer Modus sowie Symlinks, zusätzliche Hardlinks, ACLs, Attribute
oder Identitätsdrift bleiben harte Abbruchgründe. Regelungsentscheidungen und
Hardwareausgänge ändern sich gegenüber 5.4.3m nicht.

## Rollenanker-Grenze in 5.4.3m

5.4.3m erweitert ausschließlich den normalen vorwärtsgerichteten,
vollständig versiegelten Ziel-Updater: Ein wirklich fehlender Rollenanker darf
für den exakt gebundenen `off`-Einzelknoten ohne konfigurierten Peer erst nach
Root-Receipt-gebundenem Backup, abgeschlossener gegebenenfalls nötiger
Storage-Manager-Unit-Promotion und Aktorruhe einmalig erzeugt werden. Rollback
und Reinstall besitzen diese Autorität ausdrücklich nicht. Vorhandene fremde
oder widersprüchliche Anker sowie HA- und Shadow-Rollen bleiben gesperrt und
werden nicht repariert.

## Updateeigener Rückweg in 5.4.3l

Der in 5.4.3l ergänzte Byte- und Modivertrag gehört ausschließlich zum
nativen Git-basierten Ziel-Updater: Er bindet Repository, `old_commit`,
root-eigenes Transaktionsbackup und Update-Transaktion vor der ersten
Dienstmutation. Bei belegten, weiterhin vorhandenen Änderungen an getrackten
Dateien stellt dieser Rückweg die gesicherten Bytes wieder her und härtet den
Dateimodus auf den im gebundenen `old_commit` belegten Git-Modus.
Unveränderte getrackte Dateien folgen vollständig diesem Ausgangscommit.

Staged Indexstände, ungetrackte oder gelöschte Dateien sowie die unten
beschriebene manuelle Backup-Wiederherstellung erhalten durch diesen neuen
Vertrag keine zusätzliche Vollständigkeitszusage. Auch die privilegierte
Unit-Ausnahme bleibt eng: Nur eine exakt freigegebene historische Familie der
`e3dc-storage-manager.service` darf atomar in den root-eigenen Unit-Vertrag
überführt werden; abweichende Units und Drop-ins bleiben gesperrt.

Scheitert dieser updater-eigene Rückweg synchron und nachweisbar, bleibt ein
transaktionsgebundener systemd-Startschutz für PiGuard und die bekannten
Writer bestehen. Der Schutz wird erst nach vollständig verifiziertem Rückweg
entfernt. Das ist keine pauschale Absicherung gegen Stromausfall, `SIGKILL`
oder einen Prozessabbruch außerhalb des erkannten Fehlerpfads.

## Programmstand zurücksetzen

Der aktuelle Stable-Stand ist `v5.6.8a`.

Beim Rücklauf wird der tatsächliche Dateisystemzustand einer Unit weiterhin
streng gegen reguläre Unit-Datei, kanonische `/dev/null`-Maske, unerwarteten
Link oder fehlenden optionalen Zustand geprüft. Eine nicht installierte
optionale Unit darf den Rücklauf nicht allein wegen einer abweichenden
systemd-Textausgabe verwerfen; echte Maskenabweichungen bleiben blockierend.

`v5.4.2` bietet den öffentlichen Rollback-Root `v5.3.2b` ausschließlich als
Docker-Image an. Dieser Root enthält keinen älteren öffentlichen Tag. Auf Bare
Metal wird er nicht als Programm-Rückfall angeboten, weil ihm der mit 5.4.4c
eingeführte Git-unabhängige Ziel-Updater und dessen aktueller
Projektionsvertrag fehlen.

Freie Commit-Hashes und Zwischencommits sind keine Rückfallversionen. Sie
können weder im Konsolenmenü noch über den Installer ausgeführt werden.
Jeder angebotene Docker-Tag ist in der verifizierten HEAD-Policy an genau einen
vollständigen Commit-SHA und ein Image gebunden. Ein freier Bare-Metal-Checkout
auf den Altstand ist kein unterstützter Rückweg. Der Legacy-Dienst
`e3dc.service` wird nie neu gestartet.

## Betriebsdaten wiederherstellen

```bash
bash "$E3DC_INSTALL_PATH/e3dc-setup"
```

Wähle im sichtbaren Hauptmenü **`6) Backup erstellen / verwalten`** und den gewünschten
Sicherungspunkt. Backups ohne gültiges Manifest und Manifest-Digest werden
nicht angeboten. Vor dem Überschreiben wird ein neues Sicherheits-Backup
erstellt; der ausgewählte Sicherungspunkt ist dabei von der Retention
ausdrücklich geschützt.

Konfiguration, Statistiken, Matter-Kopplungsdaten, Manual-Locks, Programmbaum,
Webdateien, Units und Watchdog-Pfade werden als eine Transaktion
wiederhergestellt. Dienste starten nur nach vollständigem Restore. Im HA-
Slave- oder Shadow-Modus bleiben die durch die Rolle gesperrten Dienste aus.

## Fehlerfall

Scheitert Sicherheits-Backup, Aktorruhe, Restore, Rollenvergleich, Dienst-,
HTTP- oder Boot-Gate, wird kein Erfolg gemeldet. Bereits ersetzte Dateien werden
innerhalb der Restore-Transaktion zurückgesetzt. Scheitert ein späteres Gate,
wird automatisch das unmittelbar zuvor erzeugte Sicherheits-Backup
wiederhergestellt. Ist auch dies nicht beweisbar, bleiben Writer gestoppt.
