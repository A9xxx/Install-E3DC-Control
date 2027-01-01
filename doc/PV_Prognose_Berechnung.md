# PV-Prognose im Betrieb

Die PV-Prognose liefert die erwartete Erzeugung für Dashboard, Ladekurve,
Pre-Dump und Direktvermarktung. Dieses Dokument beschreibt die für Betreiber
relevanten Datenquellen, Einstellungen, Anzeigen und Diagnosewege.

## Datenquellen

E3DC-Control kann je nach Konfiguration Wetter- und PV-Daten aus den im
Konfigurationseditor angebotenen Quellen verwenden. Zugangsdaten werden lokal
gespeichert und dürfen weder in Screenshots noch in Diagnosebeiträgen
veröffentlicht werden.

Für eine belastbare Prognose müssen mindestens folgende Angaben stimmen:

- Standort oder die vom gewählten Anbieter benötigte Anlagenkennung;
- installierte PV-Leistung;
- Ausrichtung und Neigung der belegten Dachflächen;
- Zeitzone und Systemzeit;
- optional getrennte Angaben für weitere PV-Flächen oder Zusatzwechselrichter.

Fehlt eine externe Quelle vorübergehend, verwendet das System nur die lokal
verfügbaren, als gültig bewerteten Daten. Fehlende Slots werden nicht als
bestätigte Erzeugung ausgegeben.

Eine Prognosequelle gilt als veraltet, wenn ihre letzte erfolgreiche Lieferung älter ist als zwei planmäßige Abrufabstände; ein einzelner fehlgeschlagener Abruf wird so überbrückt (Forecast.Solar und Open-Meteo tagsüber nach 2 h, nachts nach 4 h, Solcast nach dem doppelten Abrufabstand aus seinem Tageskontingent).
Fällt eine Quelle aus oder ist sie veraltet, rechnet E3DC-Control mit den übrigen frischen Quellen weiter; ohne frische Quelle gilt die Prognose als veraltet.

Bei nicht lesbaren Standortangaben erstellt E3DC-Control keine neue Prognose
mit Ersatzkoordinaten; das Protokoll nennt ausschließlich „Standort nicht lesbar“.
Vollständig fehlende Standortangaben sind davon zu unterscheiden: Für sie
verwendet E3DC-Control weiterhin die neutralen Vorgaben.

## Zeitbasis der Anbieterprognosen

Die Werte von Forecast.Solar, Open-Meteo und Solcast gelten für die Stunde,
in der die Energie erzeugt wird. Ladekurve, Netzladeplan und Verbraucherplanung
verwenden diese Zeitlage. Forecast.Solar wird aus der gemeldeten Energie je
Zeitraum berechnet, nicht aus Augenblickswerten; dadurch kann sich die
Tagessumme leicht ändern.

Nach dem Update auf diese Zeitbasis verwirft E3DC-Control einmalig die alten
zwischengespeicherten Anbieterwerte. Bei Solcast benötigt das je eingetragener
Site einen Abruf aus dem Tageskontingent. Die Prognosediagnose bewertet die
neue Zeitlage getrennt von der bisherigen.

Die PV-Prognose reicht bis zum Ende des Speicherplans des nächsten Tages.
E3DC-Control setzt die Plangrenze auf Ortsmitternacht. Open-Meteo liefert im
regulären Abruf sechs Kalendertage. E3DC-Control ordnet die Stunden anhand des
von Open-Meteo gelieferten UTC-Versatzes zu. Der Tag der Umstellung auf
Sommerzeit hat damit 23 Stunden, der Tag der Umstellung auf Winterzeit 25.
Die Prognoseanzeige zeigt weiterhin 72 Stunden.

E3DC-Control übernimmt eine Open-Meteo-Stunde nur mit Strahlungswerten für
alle konfigurierten Dachflächen im selben UTC-Intervall. Je Dach verteilt
E3DC-Control das Gewicht auf die verfügbaren Modelle. Ein belegter Wert
von 0 behält sein Gewicht. ICON-D2 fließt nur zusammen mit ECMWF ein. Die
Einzeldiagnose nennt die verwendeten Modelle für beide Stützstunden.
Fehlt ein Quellintervall im Speicherplan, veröffentlicht E3DC-Control den
PV-Punkt als `null` mit dem Gültigkeitsgrund `source_interval_missing`.

## PV-Flächen und Wechselrichtergruppen

Im Config-Editor „Erweiterte Ansicht“ → „Peripherie › Erzeuger › PV-Anlage“ (früher „Standort & PV-Prognose“) →
„Wechselrichter, Strings und Solcast“ → „M3 — Solcast (Satellit, optional)“ den Kasten „PV-Flächen und Wechselrichtergruppen“
öffnen. Der Kasten ist auch ohne Solcast nutzbar; Solcast-Zuordnungen sind dann
nicht erforderlich. Die vierte und jede weitere physische PV-Fläche wird nur
über diesen Kasten angelegt; „Dachflächen & PV-Ausrichtungen“ bietet drei Flächen.

Mit „Wechselrichtergruppe“ eine Gruppe anlegen, optional eine Bezeichnung vergeben
und unter „Kopplung“ „E3DC-DC“ oder „Externer AC-WR“ wählen. Die Kopplung gilt für
jede Fläche der Gruppe. Flächen unterschiedlicher Kopplung benötigen getrennte
Gruppen. Mit „Fläche hinzufügen“ weitere Flächen ergänzen und jeweils „Neigung °“,
„Ausrichtung °“ und „kWp“ eintragen. Für die Ausrichtung gilt: Süd = 0°, Ost = −90°,
West = +90°, Nord = ±180°; die Auswahl neben dem Winkel setzt die Himmelsrichtung,
freie Winkel bleiben möglich. Gruppen- und Flächenkennungen vergibt E3DC-Control;
sie stehen unter „Erweitert“ und bleiben beim Bearbeiten erhalten.
„Bestehende Flächen übernehmen“ bietet die Übernahme vorhandener Angaben an;
vor dem Speichern die Zuordnung kontrollieren.

Ist der Kasten mit mindestens einer Gruppe eingerichtet, rechnen Prognose,
Schneeschalter, Anlagenbild sowie Langzeit-, EEG- und Direktvermarktungsauswertung
nur mit ihm. Die Zeilen „forecast1“ bis „forecast3“ und FC1 bis FC4 wirken dann
nicht; der Config-Editor blendet sie aus und behält ihre Werte. Nach „Tabelle leeren“
und Speichern gelten sie wieder.

Eine leer gespeicherte Liste ohne Gruppe und ohne Solcast-Zuordnung gilt wie
keine Liste: Die Prognose rechnet dann mit den Flächen aus „Dachflächen &
PV-Ausrichtungen“, und der Kasten schlägt diese Flächen beim nächsten Öffnen
wieder vor. Eine fehlerhafte Liste bleibt dagegen ohne Flächenprognose, bis
sie korrigiert ist.

Sobald eine Gruppe „Externer AC-WR“ verwendet, im Feld „Externe AC-WR-Leistung (W)“
oberhalb des Kastens eine positive AC-Nennleistung bzw. das wirksame Ausgangslimit
eintragen. Dieser gemeinsame Wert gilt für alle externen AC-Wechselrichter
und deren Flächen zusammen, nicht je Fläche. W ist die AC-Leistungsgrenze;
kWp beschreibt die installierte Modulleistung der einzelnen Fläche.
Bei leerem Pflichtfeld zeigt das Speichern den vorhandenen Prüfgrund und
springt zum Leistungsfeld. Die Statuszeile wird bei jeder Eingabe neu berechnet.

Beispiel mit zwei Gruppen und vier Flächen (frei gewählte Werte):

| Gruppe | Kopplung | Fläche | Neigung ° | Ausrichtung ° | kWp |
|---|---|---|---:|---:|---:|
| Hauptdach | E3DC-DC | Süd | 30 | 0 | 6 |
| Hauptdach | E3DC-DC | Nord | 30 | 180 | 6 |
| Nebendach | Externer AC-WR | Ost | 20 | −90 | 2 |
| Nebendach | Externer AC-WR | West | 20 | +90 | 2 |

Bei einem externen Wechselrichter mit 4 000 W AC-Nennleistung einmal „4000“
in „Externe AC-WR-Leistung (W)“ eintragen, gemeinsam für Ost und West.
Die vierte Fläche mit „Fläche hinzufügen“ in der Gruppe „Nebendach“ ergänzen.
Bei Solcast-Nutzung die Resource ID mit Konto direkt im Feld „Solcast-Site“
eintragen: bei einer Gruppe mit einer Fläche neben der Kopplung, bei mehreren
Flächen an jeder Fläche. Ein leeres Feld heißt: keine Solcast-Site. Eine Resource
darf nur einmal vorkommen. Eine Site für eine ganze Gruppe mit mehreren Flächen
oder für mehrere Ziele mit Anteilen liegt unter „Erweitert“ („Solcast-Zuordnung“,
Allokationen als JSON, Anteile zusammen 1,0). Abschließend die Statuszeile prüfen
und „Speichern“ wählen. Die Schritt-für-Schritt-Anleitung für das Solcast-Konto
steht in der Hilfe unter „Solcast einrichten“.

E3DC-Control speichert zu jedem Flächenziel auch dessen Wechselrichtergruppe.
Bei Allokationen fasst es die Anteile für frühere Dienstversionen je Gruppe
zusammen. Verschiebt der Nutzer eine Solcast-Zuordnung innerhalb derselben
Gruppe, verwendet E3DC-Control die vorhandene Gruppenprognose weiter und
ordnet die zwischengespeicherten Solcast-Rohwerte den Flächen neu zu.

## Sichtbares Verhalten

Das Dashboard zeigt die erwartete PV-Leistung und die daraus abgeleitete
Energie über den Prognosezeitraum. Speicherziele und flexible Verbraucher
verwenden dieselbe freigegebene Prognosebasis. Korrekturen dürfen die
konfigurierten Anlagen- und Leistungsgrenzen nicht überschreiten.

Die Direktvermarktung hält Endkundentarif und Day-Ahead-Marktpreis getrennt.
Ein fehlender Marktpreis wird nicht durch einen Tarifwert ersetzt. Ohne
geeignete Markt- und Prognosedaten entsteht kein aktiver
Direktvermarktungsbefehl.

## Schneeschalter

Die Wettermodelle wissen nicht, ob Schnee auf den Modulen liegt. Bei Schnee
meldet der Nutzer das mit „Schnee melden“, auf dem Dashboard in der
Diagrammansicht „Nur Prognose“ oder in der mobilen Ansicht auf der Seite
„Prognose“, also dort, wo die Wirkung auf die Prognose sichtbar wird. Ab dem Einschalten rechnet die PV-Prognose für die betroffenen
Dachflächen mit 0 statt mit dem Wert der Wettermodelle; vergangene
Viertelstunden und die Linie „Prognose vs. Realität“ bleiben unverändert.
E3DC-Control beendet den PV-Tag nicht wegen der Schneemeldung und lädt tatsächlichen PV-Überschuss bis zur Akkugrenze in den Speicher.
Speicherplan, Netzladen, Ladekurve, Pre-Dump, Wallbox-Planung, Notstrom-Vorhaltung
und Anzeige sehen denselben Wert. Ist Netzladen eingerichtet (Markt- oder
Preis-Netzladen), lädt der Speicher deshalb nachts so viel aus dem Netz nach,
wie ohne PV nötig ist; ohne eingerichtetes Netzladen lädt er nicht aus dem
Netz. Die Notstrom-Vorhaltung hält morgens länger, weil die Prognose keine
Übernahme durch PV erwartet. Eine automatische Schnee- oder Nebelerkennung gibt
es nicht.

Die Stringauswahl steht im Config-Editor unter „Peripherie › Erzeuger › PV-Anlage“ bei
der jeweiligen Dachfläche. Beim Zusatzwechselrichter entspricht die
Stringnummer dem Eingang (MPPT) laut Typenschild.
E3DC-Control zeigt für jede Fläche mit zugeordneten Strings einen eigenen
Schalter, zum Beispiel „Hausdach · Südost 4 kWp“. Es zeigt die nächstliegende
von acht Himmelsrichtungen an, etwa Südost bei −50°. Liegt der Winkel genau
zwischen zwei Richtungen, verwendet E3DC-Control die Richtung zum größeren
Winkel. Bei einer Gruppe ohne Bezeichnung verwendet E3DC-Control den Namen
ihrer Quelle.

Ohne Wechselrichtergruppen steht die Auswahl in der jeweiligen FC-Zeile.

E3DC-Control verwendet für den Schneeschalter den Solcast-Beitrag einer
direkt zugeordneten Fläche. Einen Solcast-Beitrag für eine Gruppe verteilt
es je Viertelstunde auf die Flächen ohne eigenes Solcast-Ziel. Haben alle
Flächen ein eigenes Ziel, verteilt es den zusätzlichen Gruppenbeitrag
auf alle. Es verwendet das Verhältnis der gewichteten Flächenprognosen
von Forecast.Solar und Open-Meteo. Liegt dafür kein positiver Beitrag
vor, verwendet es das Verhältnis der installierten Leistung in kWp.
Ohne Schneemeldung rechnet die Planung mit derselben Gruppenprognose.

E3DC-Control fasst Flächen ohne Zuordnung je Quelle zusammen. Dafür zeigt es
„Schnee auf dem E3DC“ oder „Schnee auf dem Zusatzwechselrichter“ an. Der Nutzer
ordnet die Strings zu. E3DC-Control verwendet die Auswahl ohne
Plausibilitätsprüfung. Bei einer Änderung der Stringzuordnung berechnet
E3DC-Control die Prognose aus den vorhandenen Modelldaten neu.

E3DC-Control prüft das automatische Ende für jede abgeschlossene
Prognose-Viertelstunde einzeln. Die Meldung endet, sobald die mittlere
gemessene Leistung mindestens die Hälfte der veröffentlichten Prognose
ohne Schneeschalter für dieselbe Viertelstunde erreicht. Die Prognose muss
mindestens 15 % der installierten Leistung der Bezugsflächen und mindestens
300 W erwarten. E3DC-Control gewichtet die Leistung nach Messdauer. Ein
Messwert deckt höchstens eine Minute ab. Bei weniger als 7½ Minuten
gültiger Messwerte oder fehlender Prognose entscheidet die Viertelstunde
nichts. Die nächste Viertelstunde zählt für sich. Das Alter einer
veröffentlichten Prognose und eine Abregelung ändern die Regel nicht.

- Ein eigener Dachschalter vergleicht die Summe der zugeordneten Strings
  mit der Prognose seiner Dachfläche.
- Der gemeinsame E3DC-Schalter vergleicht die eigene PV-Leistung des E3DC
  mit der Prognose aller E3DC-Dächer. Der gemeinsame Schalter für den
  Zusatzwechselrichter vergleicht dessen Leistung mit der Prognose seiner
  Dächer. Bei offener Kopplung mit Zusatzwechselrichter vergleicht der
  gemeinsame E3DC-Schalter die gemessene Gesamtleistung mit der
  Anlagenprognose. E3DC-Control berücksichtigt auch Zusatz-PV, die allein
  der E3DC-Leistungsmesser erfasst. Sobald dieser Messweg Zusatz-Erzeugung
  belegt, bleibt die Gesamtleistung für die laufende Messung die Bezugsgröße.
  Eine Summe zählt nur, wenn beide Messzeiten in dieselbe Viertelstunde fallen.
  Ohne Zusatzwechselrichter ist die eigene PV-Leistung des E3DC die Gesamtleistung.
- Fehlt eine benötigte Messgröße, wartet E3DC-Control auf den nächsten
  Messwert. Nach einem Neustart des Prognosedienstes oder einem erneuten
  Einschalten beginnt die Messung neu.
- Spätestens 72 Stunden nach dem Einschalten endet die Meldung. Für
  Viertelstunden nach der Frist rechnet die Prognose bereits mit den
  Wettermodellen. „Schneemeldung beenden“ beendet die Meldung jederzeit
  von Hand, auch wenn die Flächenansicht gerade fehlt. Enthält die laufende Prognose
  noch geschaltete Viertelstunden, rechnet der Prognosedienst nach dem
  Handende auch bei fehlenden Metadaten aus den Modell-Caches neu. Einen
  eigenen Knopf zum Verlängern gibt es nicht. Zum Verlängern die Meldung
  beenden und gleich neu melden; die 72 Stunden zählen dann ab der neuen
  Meldung.

Den Zustand jedes Schalters (aktiv, spätestes Ende, Ende mit Grund) rechnet
allein der Prognosedienst; die Anzeige zeigt seinen veröffentlichten Stand.
Nach jedem Ein- oder Ausschalten und jedem Ende rechnet der Prognosedienst die
Prognose innerhalb von etwa einer Minute aus den vorhandenen Modelldaten neu,
ohne neuen Abruf und deshalb auch ohne Internetverbindung. Dabei bewertet er
die Modelle wie bei einem regulären Lauf: Modelldaten jenseits der Frischegrenze
gelten wie nach einem gescheiterten Abruf als nicht frisch, Solcast-Daten aus dem
geprüften Zwischenspeicher zählen wie im regulären Lauf. Bis dahin zeigt die Anzeige
„wird übernommen“. Jedes Ende steht mit Grund im Prognose-Log und in
der Anzeige. Die Prognose ohne Schalter bleibt in `pv_forecast.json` je
Viertelstunde erhalten (`pv_snow_unswitched_kwh`,
`pv_snow_unswitched_roof_w`); `pv_snow_switch_active` kennzeichnet die
Viertelstunden mit Schalter. Lässt sich der Anteil einer verschneiten
Dachfläche in einer Viertelstunde nicht belegen, erfindet E3DC-Control keinen
Anteil: Die ganze Viertelstunde rechnet mit 0, gekennzeichnet mit
`pv_snow_roof_share_unknown`. Liefern alle genutzten Prognosemodelle Werte je
Dachfläche, kommt das nicht vor. Der Tagesabgleich mit dem Ist-Ertrag und die
Prognoseauswertung lassen Tage bzw. Viertelstunden mit Schalter aus, damit Schnee
keine Korrektur der Wettermodelle auslöst.

Einschalten und Ausschalten sind nur per POST mit Anmeldung und CSRF-Schutz
möglich. Der Nutzerwunsch liegt in `/var/www/html/data/pv_snow_switches.json`,
das Ende mit Grund in `/var/www/html/data/pv_snow_switch_end.json`; beide
überdauern einen Neustart.

## Plausibilitätsgrenzen

- Negative PV-Erzeugung wird nicht als Prognose übernommen.
- Werte oberhalb der konfigurierten Anlagenleistung werden begrenzt oder als
  unplausibel verworfen.
- Veraltete Daten werden als solche gekennzeichnet und lösen keine neue aktive
  Regelentscheidung aus.
- Ein Prognosefehler hebt Reserve-, Netz-, Speicher- oder
  Verbraucher-Schutzgrenzen nicht auf.

## Vergleich mit der E3/DC-Historie

E3DC-Control kann Prognoseausgaben zusätzlich mit der nativen
15-Minuten-Historie des E3/DC-Systems vergleichen. Diese Funktion ist eine
reine Betriebsdiagnose und standardmäßig ausgeschaltet:

- Sie verändert weder Speicherbefehle noch Prognosemodelle oder Einstellungen.
- Ein eigener, niedrig priorisierter Dienst führt die Auswertung getrennt von
  Live-Daten, Prognoseerzeugung und Speicherregelung aus.
- Prognoseausgaben werden frühestens im Abstand von sechs Stunden archiviert.
  Die normale E3/DC-Historienanfrage umfasst höchstens 16 abgeschlossene
  15-Minuten-Slots.
- Der belegte RSCP-Historienvertrag enthält einen Platzhalter mit Graph-Index
  0 und danach die Nutzslots 1 bis N. Die Float32-Indizes werden mit enger
  Toleranz ausgewertet; zusätzlich muss der E3/DC-Summencontainer der über
  15 Minuten integrierten DC-Leistung entsprechen. Bei einer Abweichung bleibt
  der gesamte Abruf ungültig.
- Prognose- und Messzeilen sind unveränderlich und idempotent. Abgeschlossene
  Rohdaten außerhalb der letzten 90 UTC-Tage dürfen im Rahmen der
  Aufbewahrung gelöscht werden. Bei 256 MiB stoppt die Ablage fail-closed.
- Verglichen wird nur die prognostizierte E3/DC-DC-Erzeugung mit der
  E3/DC-DC-Historie. Ein externer AC-Wechselrichter wird ohne eigenen,
  ausdrücklich gebundenen Messnachweis nicht hinzugeschätzt.
- Messwert und Prognose müssen zur gleichen Topologie-Revision gehören.
- Ein Slot wird frühestens 60 Minuten nach seinem Ende ausgewertet. Dadurch
  werden noch nicht abgeschlossene oder noch nachlaufende Historienwerte nicht
  vorschnell bewertet.
- Zeitgrenzen werden als echte UTC-Zeitstempel gespeichert. Die lokale
  Gerätezeit wird für jede Anfrage mit `Europe/Berlin` umgerechnet,
  unabhängig von der Systemzeitzone. Viertelstunden-Anfragen werden vor
  Zeitumstellungen geteilt. Die übersprungene lokale Frühjahrsstunde wird
  nicht angefragt. Beide Ausprägungen der doppelten Herbststunde bleiben
  unbestätigt: Diese acht Viertelstunden bleiben `null`, sind ungültig und
  tragen den Grund `dst_local_hour_unverified`. Die UTC-Slotfolge bleibt
  eindeutig; vollständige gültige Messdaten für diesen Herbsttag gibt es
  deshalb nicht.
- Fehlende oder ungültige Werte bleiben `null`. Eine echte gemessene
  Nullerzeugung bleibt dagegen ein gültiger Messwert.
- Die zusammengefasste Auswertung entsteht höchstens einmal täglich. Das
  Webportal liest ausschließlich eine kleine, atomar veröffentlichte
  Zusammenfassung und niemals die private Rohdatenbank.

### Zeitbasis der E3/DC-Historie

Die E3/DC-Tageshistorie verwendet eine lokale Zeitachse: Der Anfragebeginn
entspricht der UTC-Epoche zuzüglich des für diesen Zeitpunkt geltenden
Versatzes in `Europe/Berlin`. Die Viertelstunden werden nach dem Lesen wieder
mit ihrem echten UTC-Beginn gespeichert.

Die korrigierte Quellenrevision heißt `e3dc_db_history_day_15m_v2`.
Kennzahlen, Vorlaufvergleiche, Tagesauswertungen und diagnostische
Kalibrierpaare verwenden ausschließlich diese Revision. Die bisherige Revision
bleibt unverändert gespeichert und wird nicht als korrigierter Messwert
ausgegeben. Tagesberichte der bisherigen Revision werden beim Wechsel neu
berechnet.

Bei eingeschalteter Prognosediagnose liest der Diagnoseprozess ältere UTC-Tage
ohne neue Revision nach. Er bearbeitet höchstens zwei Tage innerhalb rollender
15 Minuten, behält seinen Fortschritt über Neustarts und ergänzt ausschließlich
die Evidenzdatenbank. Bestehende Datenbanken erhalten die benötigte
Nachlesetabelle automatisch; vorhandene Messzeilen und deren
Unveränderlichkeitsschutz bleiben erhalten. Für 90 offene UTC-Tage dauert das
Nachlesen mindestens elf Stunden.

Tage ohne vollständige Viertelstundenauflösung werden als nicht verfügbar
vermerkt. Nach acht fehlgeschlagenen Leseversuchen je UTC-Tag bleibt ein Tag
mit `history_transport_retry_limit` nicht verfügbar. Eine fehlende oder
ungültige RSCP-Zugangskonfiguration verbraucht keine Leseversuche; die
Diagnose nennt den Grund. Alte Messzeilen werden weder umgeschrieben noch
durch nachgelesene Werte ersetzt. Die Aufbewahrungsfrist von 90 UTC-Tagen
bleibt bestehen.

Nachgelesene Beobachtungen tragen als Erfassungszeit die tatsächliche
Nachlesezeit. Für diese Zeiträume bleibt der Vergleich mit der Tagespersistenz
deshalb leer; Abweichungs- und Richtungskennzahlen werden dagegen berechnet.

Der Plausibilitätswächter prüft gültige E3/DC-Viertelstunden gegen die
Sonnenhöhe in der Slotmitte. Er warnt bei mehr als drei Slots eines UTC-Tags
mit jeweils mehr als 50 Wh und einer Sonnenhöhe unter −1°. Neue und alte
Revision werden getrennt geprüft. Der Hinweis ändert weder Zeitstempel noch
Regelungsbefehle.

Die Tagesbilanz für PV, Haus, Netz und Akku beginnt auf der lokalen
Gerätezeitachse um Mitternacht und umfasst an normalen Tagen 24 Stunden. An
Tagen mit 23 oder 25 Stunden werden die Geräte-Tageswerte nicht verwendet
(`null`, Grund `dst_day_unverified`); dann gelten die vorhandenen
statistischen Rückfallwege. Die stündliche Archivreparatur behält
gespeicherte PV-, Netz- und Akkuenergien, wenn keine gültigen Tageszähler
vorliegen, und berechnet Autarkie und Eigenverbrauch nur aus gültigen Werten
neu. Fehlen die Zeitzonendaten für `Europe/Berlin`, wird die Tagesbilanz mit
`history_timezone_unavailable` ungültig; der Live-Dienst läuft weiter.

Während des Nachlesens können die alle 15 Sekunden erfassten Proben des
Zusatzwechselrichters verzögert werden. Abstände über 45 Sekunden gehen nicht
in die Energieintegration ein.

Die Diagnose verwendet bewusst verständliche, projekteigene Bezeichnungen:

- **Trefferabweichung**: durchschnittliche Größe der
  Abweichung je ertragsrelevantem 15-Minuten-Slot;
- **Richtungsversatz**: zeigt, ob die Prognose im Mittel
  unter oder über der später gemessenen Energie lag; ein positiver Wert
  bedeutet mehr gemessene als prognostizierte Energie;
- **Energiegewichtete Gesamtabweichung**: Summe der absoluten
  Slotabweichungen im Verhältnis zur gemessenen Energie;
- **Vergleichsabdeckung**: Anteil der auswertbaren Prognoseslots mit
  gültigem E3/DC-Historienwert.

Die Anzeige nennt zusätzlich den Zeitraum, die tatsächlich ertragsrelevanten
Fenster, Ausschlussgründe, die quadratische Fehlergröße (RMSE) und den
Vergleich mit einer einfachen Referenz einschließlich der jeweiligen Fallzahl.
Ein Vergleichstag kann auch nur teilweise beobachtet sein. Eine hohe
Vergleichsabdeckung beweist deshalb noch keinen vollständig erfassten
Tageslichtzeitraum; fehlende Prognose- und Messabschnitte werden getrennt
ausgewiesen.

Bis mindestens 96 ertragsrelevante Slots aus mindestens sieben
Vergleichstagen vorliegen, kennzeichnet das System die Werte als
**vorläufig**. Unvollständige Vergleichsabdeckung bleibt ebenfalls vorläufig.
Die Bezeichnung **Evidenzsammlung** bedeutet Datensammlung, nicht automatisch
ein lernendes Modell. Auch danach bleiben die Werte Diagnosewerte. Es gibt
keine automatische Modellauswahl und keine Rückwirkung auf die Regelung.

### Getrennte Prognosestufen und Tagesenergie

Neu erfasste Ausgaben halten Rohmodelle, die Prognose vor der bestehenden
Bias-Korrektur, den korrigierten Wert und die endgültige Anzeige getrennt fest.
Ausgabezeit, Parameterstand und Zielgröße werden unveränderlich gebunden.
Eine spätere Korrektur überschreibt keine frühere Prognose. Alte Archive ohne
diese Stufen werden nicht nachträglich mit vermeintlich damaligen Werten gefüllt.
Die bereits vorhandene Bias-Korrektur des Prognoseproduzenten bleibt unverändert;
die Diagnose ergänzt keinen zweiten Regelkreis.

Der Tagesenergievergleich verwendet ausschließlich eine bereits vor Beginn des
UTC-Tages erzeugte und erfasste, vollständige Tagesprognose. Er setzt außerdem
vollständige Istwerte voraus. Nachträglich zusammengesetzte Viertelstunden aus
verschiedenen Prognoseausgaben gelten nicht als solche Tagesprognose.

### Zusatzwechselrichter und Messqualität

Der AC-Anteil bleibt vom E3/DC-DC-Vergleich getrennt. Bei passend gebundener
externer Livequelle werden vorhandene Leistungsmessungen zeitgewichtet im RAM
zu Viertelstundenenergie integriert. Es entstehen keine zusätzlichen
Geräteabfragen. Abgeschlossene Werte werden gesammelt mit dem regulären
Diagnosezyklus archiviert, nicht bei jeder Liveprobe auf den Datenträger
geschrieben. Fehlende oder zu weit auseinanderliegende Proben bleiben Lücken.

Die externe E3/DC-Leistungsmeldung ist keine unabhängig bestätigte
Bruttoerzeugungsmessung des Zusatzwechselrichters. Ohne entsprechende Nachweise
bleiben Abregelung, Clipping und Abschaltung unbekannt. Deskriptive Vergleiche
der tatsächlich gemessenen Energie sind trotzdem sichtbar; daraus folgt keine
Freigabe zur automatischen Kalibrierung. Eine Punktprognose wird dadurch auch
nicht zu einer belegten P50-Prognose.

## Konfiguration prüfen

1. Im Config-Editor unter „Peripherie › Erzeuger“ die Seiten „PV-Anlage: Dachflächen“ und
   „PV-Anlage: Wechselrichter, Strings und Solcast“ öffnen.
2. Anlagenleistung, Flächen und Datenquelle prüfen.
3. Im Dashboard Zeitstempel und Datenquelle kontrollieren.
4. Nach einer Änderung mindestens einen vollständigen Aktualisierungszyklus
   abwarten.

## Datenschutzgerechte Diagnose

Die PV-Prognosediagnose wird über den gleichnamigen Schalter in der Modul-Konfiguration oder im Config-Editor ausgeschaltet; der Dienst beendet sich danach selbst.

Für Supportfälle das redigierte Diagnosepaket der Installationszentrale
verwenden. Es enthält die Liste der PV-Flächen und Wechselrichtergruppen mit
pseudonymisierten Gruppen- und Flächenkennungen, ohne Solcast-Resource-IDs im
Klartext. Vor der Weitergabe insbesondere Standort, Anlagenkennungen,
Zugangsdaten, lokale Adressen und reale Messreihen prüfen. Rohe
Konfigurationen, Logs oder Datenbanken nicht öffentlich bereitstellen. Das gilt
auch für die privaten Rohdaten der Prognosediagnose unter
`/var/lib/e3dc-control/forecast-evidence/`, weil sie reale Erzeugungs- und
Prognoseverläufe enthält. Dieser Pfad liegt absichtlich außerhalb des
Webverzeichnisses.

Unter Docker wird derselbe Pfad als eigenes benanntes Volume eingebunden. Die
Diagnose bleibt auch dort standardmäßig ausgeschaltet. Erst nach
`forecast_diagnostics_enable=1` und einem Containerneustart beginnt der
niedrig priorisierte Diagnosedienst mit der rein lesenden Historienabfrage. Bei
`Aus` bleibt eine eventuell vorhandene private Datenbank unangetastet und die
Weboberfläche kennzeichnet die Diagnose ausdrücklich als ausgeschaltet.
Beim Wechsel zwischen Bare Metal und Docker werden diese privaten Rohdaten
nicht übertragen; die Diagnose beginnt im neuen Laufzeitmodell bewusst mit
einer frischen Vergleichshistorie.

Typische Prüfungen auf dem eigenen System:

```bash
systemctl status e3dc-weather-manager --no-pager
systemctl status e3dc-storage-simulator --no-pager
systemctl status e3dc-forecast-evidence --no-pager
```

Die Installationszentrale zeigt zusätzlich, ob Quelle, Zeitstempel und
Prognosedienst verfügbar sind. Ein Neustart oder eine Reparatur sollte erst
nach einem Backup und über den vorgesehenen Installerweg erfolgen.

## Getrennte Ist-Kalibrierung und begrenzte Erzeugung

Im Config-Editor lässt sich unter den PV-Flächen die **Ist-Messung des
Zusatzwechselrichters** bestätigen. Voraussetzung ist ein eigener
Erzeugungszähler direkt am Zusatz-WR, dessen Leistung als Generatoreingang
an E3DC gemeldet wird. Eine saldierte Hausmessung genügt nicht. Die Angabe
gilt ab Erfassung; ältere Messungen werden dadurch nicht nachträglich
aufgewertet. Bei mehreren Zusatzwechselrichtern betrifft sie deren gemeinsame
Messgrenze und das zugehörige gemeinsame AC-Limit.

Die zusätzliche Auswahl **ohne externe Abregelung oder Abschaltung** ist eine
Betreiberbestätigung der Anlagenverdrahtung und Steuerung. Sie passt nicht zu
Anlagen mit Schützabschaltung oder externer Leistungssteuerung. Ohne diese
Bestätigung müssen unabhängige, gültige Statusdaten für den Zusatz-WR
vorliegen. Fehlen diese, bleibt sein Begrenzungszustand unbekannt. Der
E3DC-Abregelstatus wird ausschließlich dem E3DC zugeordnet.

Die Diagnose trennt drei Grenzen: E3DC-DC-Eingang, E3DC-AC-Ausgang und
Netzeinspeisung. Die AC-Nennleistung stammt aus dem RSCP-Systemmerkmal
`maxAcPower`; vorhandene explizite AC-Einstellungen können zusätzlich
begrenzen. Das DC-Limit wird niemals als AC-Nennleistung verwendet. Der
direkte RSCP-GET für den Abregelstatus und die Systemmerkmale sind anhand
der [Herstellerdefinitionen](https://s10.e3dc.com/s10/js/rscpLibV0.9.3.min.js)
abgeglichen. Fehlende oder ungültige Antworten bleiben unbekannt. Die neuen
Diagnosefelder erteilen keine zusätzlichen Steuerfreigaben.

Ein Überschreiten der gepufferten Einspeiseschwelle bei gleichzeitiger
Batterieladung kann eine Aufnahme des Überschusses durch den Abregelschutz
anzeigen. Dafür wird der Schutz nicht ausgeschaltet. Es ist eine Abschätzung,
kein unabhängiger Nachweis verlorener oder geretteter Energie. PV-Leistung
einschließlich DC-Batterieladung wird nicht mit einer AC-Nennleistung
verglichen. Für möglichen AC-Clippingbetrieb zählt der gemessene AC-Ausgang;
ein Abstand zur Grenze von höchstens zwei Prozent beziehungsweise 100 W
gilt vorsorglich als Verdachtsbereich, nicht als sicherer Clippingnachweis.
Andere, nicht gemeldete interne Begrenzungen bleiben eine Nachweisgrenze.

Die laufende Diagnose integriert frische Live-Messungen zeitgewichtet in
Viertelstunden. Lücken über 45 Sekunden werden nicht extrapoliert. Nur
vollständig erfasste Viertelstunden mit unveränderter Messzuordnung und
bekanntem, unbegrenztem Zustand gehen in den gesonderten Kalibriervergleich
ein. Abregelung, Clipping-Verdacht, Abschaltung und unbekannte Zustände
werden ausgeschlossen. E3DC-Control markiert Prognosefenster mit aktivem
Schneeschalter im Stufenarchiv und lässt den zugehörigen Ortstag bei der
Faktorberechnung aus. Die archivierten Werte bleiben für die Diagnose
erhalten. Ein Wechsel innerhalb der Viertelstunde wird
vorsorglich dem schlechteren Zustand zugeordnet. Gesamtkennzahlen behalten
ihre bisherige Bedeutung und enthalten diese Zeiten weiterhin.

Je Quelle wird ein eigener Faktor aus dem Verhältnis von Ist-Energie und
Rohprognose berechnet. Voraussetzungen sind mindestens sieben UTC-Tage,
mindestens 64 Lernfenster und 32 Prüffenster. Die letzten drei Tage sind
ausschließlich Prüfdaten. Der Faktor muss zwischen 0,75 und 1,40 liegen,
mindestens zwei Prozent von eins abweichen und den mittleren absoluten
Fehler auf den späteren Tagen um mindestens fünf Prozent verbessern.
Diese Schwellen sind vorsichtige technische Auswahlregeln; sie beweisen
weder statistische Signifikanz noch eine P50-Prognose.

Die Anzeige unterscheidet fehlende Messzuordnung, Datensammlung, einen
geprüften Faktor und eine nicht ausreichend verbesserte Korrektur. **Die neue
Kalibrierung bleibt diagnostisch:** Sie verändert weder die bestehende
Prognosekorrektur noch automatisch die Ladekurve. Die getrennte Anwendung
auf die Regelung benötigt zunächst ausreichende Feldmessungen. Das Archiv,
die Auswahl und die Web-Ausgabe zeigen diese Grenze ausdrücklich.

Der aktuelle Mess- und Kalibriersammelstand wird getrennt von der gespeicherten
Prognosezusammenfassung aktualisiert und mit einem eigenen Zeitstand angezeigt.
Er berücksichtigt abgeschlossene Viertelstunden mit einer Stunde Abstand.
Eine neu bestätigte Messzuordnung wird deshalb erst sichtbar, wenn passende
vollständige Viertelstunden ausgewertet werden können. Für die Meldung
„Erzeugungszähler bestätigt, Kalibrierung sammelt Daten“ ist noch kein geprüfter
Korrekturfaktor erforderlich. Die genannten Mindestzahlen unabhängiger Tage
und Lern-/Prüffenster gelten erst für dessen Bewertung.

Ein älterer oder nicht verfügbarer Sammelstand wird als solcher gekennzeichnet.
Die gespeicherten Prognosekennzahlen behalten ihren eigenen Auswertungszeitpunkt;
ein aktueller Messstand wertet ältere Messungen oder Prognosen nicht nachträglich
auf. Nach einem Wechsel der Messzuordnung müssen neue passende Viertelstunden
gesammelt werden.
