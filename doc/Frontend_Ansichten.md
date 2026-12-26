# Frontend-Ansichten: Einfach und erweitert

## Dashboard-Layout

Für das Hauptdashboard stehen zwei produktive Layouts zur Verfügung:

- **Klassisch** nutzt die bewährte Anordnung.
- **Modern** nutzt die Grid-/Badge-Anordnung und hebt aktive Verbraucher sowie Netzbezug und Netzeinspeisung stärker hervor.

Die Auswahl wird als `frontend_variant=classic` oder `frontend_variant=modern` zentral gespeichert. Beide Layouts unterstützen die Informationsdichte `compact`, `normal` und `detail`. Ein Update darf eine bestehende Modern-Auswahl nicht auf Klassisch zurücksetzen.

Diese Layoutauswahl ist von den nachfolgend beschriebenen einfachen und erweiterten Bedienansichten zu unterscheiden.

E3DC-Control hat an den großen Bedienflächen zwei Ansichten:

- **Einfache Ansicht** für normale Einrichtung und täglichen Betrieb.
- **Erweiterte Ansicht** für alle Detailparameter, Diagnose- und Sonderfälle.

Die einfache Ansicht ist keine eigene Konfigurationsebene. Beide Ansichten schreiben in dieselbe zentrale Datei `data/e3dc_v4.json`. Die Umschaltung der Ansicht wird nur lokal im Browser gespeichert und ändert keine Anlagenlogik.

## Grundprinzip

Die einfache Ansicht zeigt nur Werte, die für einen stabilen Betrieb häufig gebraucht werden oder für technisch weniger versierte Nutzer verständlich sind. Alles, was tiefer in Geräteprotokolle, Hysterese, Dienstinstallation, MQTT, Speziallogik oder Diagnose eingreift, bleibt in der erweiterten Ansicht.

Die erweiterte Ansicht enthält die Suche, alle Parameter, Systemwerkzeuge und die detaillierten Assistenten. Sie ist in Bereiche gegliedert, die links in der Navigation stehen (auf dem Handy über „Bereich wählen“):

- **E3DC-Heimspeicher:** Verbindung und Leistungsmesser, Speicherdaten und Grenzen, Ladekurve und Tagesziele, Pre-Dump, Abregelschutz, Unwetterwächter, experimentelle Speicherregelung, manuelle Batteriesteuerung.
- **Peripherie › Erzeuger:** PV-Anlage (Dachflächen; Wechselrichter, Strings und Solcast) und Zusatzwechselrichter.
- **Peripherie › Verbraucher:** Wallbox, Fahrzeug, Wärmepumpe, Heizstab und Warmwasser-Wärmepumpe, Klimaanlage, Zusammenspiel und geplante Lasten.
- **Netz & Tarif:** Hausanschluss, Lastspitzenbegrenzung, Stromtarif, preisgesteuertes Laden, negative Strompreise, Einspeisevergütung, Direktvermarktung.
- **Standort & Prognose:** Standort, Wetter und Prognose.
- **System:** Sicherheit und Zugang, Oberfläche, Updates, Benachrichtigungen, Schnittstellen (MQTT, Home Assistant, Matter), Zweitsystem (Master/Slave, Shadow), Sicherung und Werkzeuge.

Jeder Bereich besteht aus aufklappbaren Kapiteln. Die Suche oben findet Feldnamen, Schlüssel, Hilfetexte und frühere Gruppennamen und springt direkt zum Feld. Ältere Links auf frühere Gruppen öffnen das passende Kapitel. „Alle Änderungen speichern“ in der Leiste am unteren Rand speichert immer alle Bereiche gemeinsam; die Leiste zählt ungespeicherte Änderungen.

## Config-Editor

Die einfache Config-Ansicht ist als Raster aufgebaut:

1. **E3DC Verbindung**
   IP-Adresse, RSCP-Port und Zugangsdaten.
   Gespeicherte Passwörter, PINs, Token und Schlüssel werden als „gesetzt“ oder „nicht gesetzt“ angezeigt;
   die Eingabefelder bleiben leer. Leer lassen erhält den vorhandenen Wert, eine neue Eingabe ersetzt ihn.
   Zum Leeren eines Werts „Wert löschen“ am betreffenden Feld wählen und speichern.
   Verbindungstests verwenden bei leerem Feld den gespeicherten Wert auf dem Server.
   Beim Import und Wiederherstellen bleiben leere Geheimnisse unverändert. Der Download „Einstellungen ohne
   Zugangsdaten“ enthält keine Zugangsdaten; der „Raw Download“ mit Zugangsdaten steht nur mit gesetzter
   Web-PIN und nach Bestätigung zur Verfügung.

2. **Speicherbetrieb**
   Speichergröße, Hausreserve, Ladeleistung, Einspeiselimit, PV-Kurve und Pre-Dump.

3. **Wallbox**
   Aktivierung, Wallbox-Typen und IP-Adressen der Ladepunkte. Ladeprofile, Phasen, Zeitverhalten und Treiberdetails bleiben in der erweiterten Ansicht und auf der Wallbox-Seite.

4. **Wärmepumpe / Verbraucher**
   Aktivierung, Automatik, erkannter Typ und IP-Adresse. Wenn bereits eine native Wärmepumpe konfiguriert ist, zeigt die einfache Ansicht den erkannten Typ und die IP an, zum Beispiel `Luxtronik · 192.0.2.88`.

5. **Tarif**
   Fester Tarif, EPEX, Tibber, Octopus Heat oder Spezialtarif. ENTSO-E kann als 15-Minuten-Fallback für SMARD hinterlegt werden. Spezialtarife werden direkt in der normalen Config gespeichert, nicht mehr in einer separaten `e3dc.strompreise.txt`.

6. **Standort & PV**
   Standort und erste PV-Fläche für die Prognose.

## Voraussetzungen von Einstellungen

Der Config-Editor kennzeichnet abhängige Einstellungen grau, wenn eine benötigte
Freigabe oder ein passendes Profil fehlt. Direkt am Feld steht, welche
Voraussetzung fehlt. Beispielsweise benötigt **Speicher-Netzladen** auch den
geöffneten **Marktpfad** und einen unterstützten zeitvariablen Tarif.
Aktivierte, dadurch unwirksame Markteinstellungen erscheinen zusätzlich in
einem Hinweis oberhalb der Konfiguration, auch in der einfachen Ansicht.

Die Auswahl bleibt bearbeitbar und wird beim Speichern erhalten. So lassen
sich Werte für einen späteren Profilwechsel vorbereiten. Die Hinweise folgen
der aktuellen Formularauswahl; wirksam werden Änderungen erst nach dem
Speichern. Erfüllte Voraussetzungen bestätigen noch keine laufende Ladung:
Bedarf, Messdaten, Geräteverbindung und Schutzgrenzen prüft die Regelung
zusätzlich. Die vorhandene Prüfung der wirksamen Konfiguration bleibt für
konkrete Profilüberschreibungen maßgeblich.

## Wärmepumpe, BWWP und Heizstab

Die WP-Freigaben für Netzstrom stehen zusammen unter **Peripherie › Verbraucher › Wärmepumpe ›
Preis und Netzstrom** (früher „Smart Home & Verbrauchsprognose“). **Netzboost und Preise** in der einfachen Ansicht
öffnet diesen Bereich direkt. Im Tarifbereich führt ein kurzer Verweis dorthin.

- **Preisabhängigen Netzboost vormerken** (`price_boost_enable`) speichert die
  gewünschte allgemeine Preisverschiebung. Diese plant derzeit nur und löst
  noch keinen zusätzlichen Netzboost aus.
- **WP für Negativpreis-Boost freigeben** (`cheap_grid_heatpump_enable`) ist eine
  eigene Freigabe. Sie benötigt außerdem den gemeinsamen Negativpreis-Boost im
  Tarifbereich sowie passende Preise, Betriebsfreigaben und Schutzbedingungen.
- Der historische `market_heatpump_enable` ist wirkungslos. Wenn er noch aktiv
  gespeichert ist, nennt das Warnfeld die Variable und bietet **Jetzt deaktivieren**.
  Dieser Knopf speichert ausschließlich `market_heatpump_enable = 0`.
  Andere offene Formularänderungen deshalb vorher speichern.

PV-Boost und seine Überbrückungs-/Schutzwerte bleiben im selben WP-Bereich.

Eine native Wärmepumpe und ein Zusatzverbraucher sind fachlich getrennt:

- **WP-Assistent**
  Öffnet die erweiterte Wärmepumpen-Gruppe. Dort wird eine vorhandene Wärmepumpe geprüft, aktiviert oder der Typ gewechselt. Das betrifft Luxtronik, IDM, Stiebel ISG oder Dimplex.

- **BWWP/Heizstab**
  Öffnet direkt den Zusatzverbraucher-Bereich. Dort wird ein Heizstab oder eine Brauchwasser-Wärmepumpe ergänzt, ohne die vorhandene native Wärmepumpe zu ersetzen.

- **Dienste**
  Öffnet die Installationszentrale. Sie prüft, ob der passende Dienst fehlt, gestoppt oder wegen geänderter Konfiguration neu gestartet werden muss.

Wichtig: Eine vorhandene native Wärmepumpe darf beim Hinzufügen eines Heizstabs oder einer BWWP nicht überschrieben werden. Der Heizstab ist ein Zusatzverbraucher.

## Wallbox-Seite

Die einfache Wallbox-Ansicht reduziert die Bedienung auf drei Entscheidungen:

- **Energiequelle**
  `PV`, `PV + Akku` oder `Netz erlaubt`.

- **Ladeabsicht**
  `Überschuss`, `Fertig bis`, `Sofort` oder `Beobachten`.

- **Ziel**
  Ziel-SoC oder direkte Lademenge in kWh. Nutzer ohne Fahrzeug-SoC-Auslesung
  können einen manuell bestätigten Start-SoC setzen oder ein kWh-Ziel verwenden.
  Ohne bestätigten Regel-SoC nutzt die Wallbox keine SoC-basierte Abschaltung.
  Ein frisch beobachteter openWB-Wert kann ab 5.4.5a mit Quelle und Alter als
  reine Anzeige erscheinen, wenn aktuelle Stecksession oder Fahrzeugprofil
  eindeutig passen. Er öffnet weder Planung noch Hardwarebefehl; andere
  unbestätigte Werte bleiben als `-- SoC` sichtbar. Eine Fortschreibung aus
  einem Cloudwert derselben Stecksession erscheint als „~NN % (geschätzt)“,
  solange sie regelwirksam ist, und darüber als „~NN % geschätzt, unbestätigt“
  mit Warnsymbol.

Die Bedeutungen sind:

- **PV**
  Die PV-Kurve und der Hausspeicher bleiben führend. Die Wallbox nutzt stabilen Überschuss mit Hysterese.

- **PV + Akku**
  Das Auto darf PV und Hausspeicher bis zur sichtbaren Hausakku-Reserve nutzen. Bis zu dieser Untergrenze lädt das Auto normal; Netz bleibt aus. Unterhalb der Reserve stützt der Akku nur Hausverbrauch und Wärmepumpe.

- **Netz erlaubt**
  Netzstrom ist erlaubt. In `Fertig bis` wird preisorientiert geplant, in `Sofort` wird bewusst direkt geladen. `Überschuss` bleibt ein PV-/PV+Akku-Pfad und wird in der Oberfläche nicht mit `Netz erlaubt` kombiniert.

- **Überschuss**
  Lädt nur mit freiem PV-Überschuss. Bei `PV + Akku` darf der Hausspeicher bis zur sichtbaren Hausakku-Reserve stützen.

- **Fertig bis**
  Speichert Ziel und Zielzeit. Mit `Netz erlaubt` entsteht daraus ein preisorientierter Ladeplan; mit `PV + Akku` wird der bestehende Modus `Akku bis Abfahrt` genutzt. Der Ladeplan gilt ohne Umstellen jeden Tag: Nach dem Anstecken wird bis zur nächsten Zielzeit geplant, danach erst wieder nach neuem Anstecken.

- **Sofort-Preislimit**
  Dieses Limit gilt nur für spontanes Netzladen im Modus `Sofort`. Geplante Ladungen und automatisch berechnete Ladefenster werden dadurch nicht gekürzt, blockiert oder gelöscht.

  Jeder bewusst neu gespeicherte Sofortauftrag wird als eigene, einmalig
  quittierte Nutzerintention an den Wallbox Manager übergeben. Bei einer
  openWB Pro darf sie ausschließlich eine vollständig verbrauchte
  Startversuchs-Episode derselben aktuellen Stecksession neu öffnen. Sie
  umgeht weder das eingestellte Preislimit noch Nutzer-`Aus`, Not-Aus,
  Speicherreserve, Netzpunkt-, Phasen- oder Hardwaregrenzen.

- **Statuszeile**
  Die einfache Wallbox-Ansicht trennt bewusst zwischen Betriebsart und Planwerten. Bei `Überschuss` steht nur die aktive Betriebsart. Bei `PV + Akku` nennt sie die Hausakku-Reserve und den Hinweis, dass unterhalb davon nur Hausverbrauch und Wärmepumpe aus dem Akku gestützt werden. Bei `Fertig bis` werden Zielwert und Zielzeit angezeigt. Bei `Sofort` wird nur das Sofort-Preislimit angezeigt, wenn Netzstrom erlaubt ist.

- **Beobachten**
  E3DC-Control beobachtet nur und sendet keine Ladebefehle. Mit `PV` folgt der Speicher seiner normalen Ladekurve. Mit `PV + Akku` führt nur der Storage Manager den Speicher bis zur Hausakku-Reserve; wenn das Auto nicht mehr erkannt wird, gilt wieder die normale Ladekurve.

Beide Ansichten verwenden beim Beobachten dieselben Namen: „PV (Speicher folgt Ladekurve)“ und „PV + Akku (Speicher oberhalb Hausreserve)“. „Netz erlaubt“ ist dabei deaktiviert: Beim Beobachten regelt E3DC; Netzladen steuert E3DC-Control dabei nicht. Die gespeicherten Speicherpolitiken bleiben `curve` und `reserve`.

Jeder konfigurierte, nicht deaktivierte Ladepunkt verwendet denselben
Regelkern. Seine Betriebsart bleibt je Ladepunkt wählbar. Die Seite
„Wallbox“ zeigt auch in der mobilen Ansicht eine kurze Meldung je Ladepunkt,
wenn dessen Status einen Fehler, eine elektrische Grenze oder ein nicht
angenommenes Ladeangebot meldet. Fehlt allein die PV-Aufteilung, zeigt die
Seite „Wartet auf PV-Aufteilung“. Beide Ansichten zeigen eine gespeicherte
Pause und die Ladepunktsperre bereits beim Öffnen. Die Speicherkarte zeigt
den Hinweis auf die Notstromreserve.
Die Ladekurvenkarte nennt den „WB-Entladungsschutz“ sowohl bei gesetzter
Entladegrenze als auch beim gleichzeitigen Laden des Hausspeichers mit PV.
Die Diagnose zeigt den ausführlichen Entscheidungssatz mit Anteil, Strom,
Phasen und Grund.

Im Not-Aus bleiben gemessene Leistung und Ladezustand sichtbar; ungültige Gesamtleistung bleibt unbekannt. Start und Pause sind deaktiviert. **Not-Aus aktiv – Freigabe über den Ein/Aus-Schalter (Power-Symbol) der Ladepunktkarte in der erweiterten Ansicht auf der Seite „Wallbox“.** Das Speichern einer Betriebsart hebt den Not-Aus nicht auf. Ein echter Datenausfall wird weiterhin gemeldet.

Die erweiterte Wallbox-Ansicht enthält weiterhin alle bisherigen Details wie Modi, Phasen, Schützschutz, Verzögerungen, Fahrzeugdaten und Treiberoptionen.

## Warum die Ansicht nicht global gesetzt wird

Die Ansicht ist bewusst browserlokal:

- Ein erfahrener Nutzer kann auf seinem Gerät die erweiterte Ansicht offen lassen.
- Ein anderer Nutzer sieht auf seinem Tablet oder Smartphone die einfache Ansicht.
- Es gibt keine versteckte globale Anlagenumschaltung nur durch UI-Navigation.

Die eigentliche Anlagenlogik hängt ausschließlich an den gespeicherten Config-Werten, nicht an der sichtbaren Ansicht.
## Batterie-Vitalverlauf

Der periodische Storage-Simulator prüft höchstens einmal täglich, ob der rein diagnostische Monatsstand je Schrank und Modul unter `data/battery_vitals_history.json` bereits vorhanden ist. Nur die nach bestehendem HA-Vertrag schreibberechtigte Instanz startet die zeitlich begrenzte Aufzeichnung; die Vitals-Seite liest den Verlauf lediglich. Enthalten sind SoH, Zyklen, Kapazitätsangaben, Temperaturgrenzen und Zellspannungsspreizung sowie – nur bei vollständiger Tageshistorie – die Lade- und Entladeenergie des Vormonats. Fehlende Werte bleiben `null` und erhalten einen Qualitätsgrund. Die Historie beeinflusst keine Regelentscheidung und wird auf 240 Monatsstände begrenzt.


## Neue Wärmepumpenansicht (experimentell)

`wp_page_preview_enable` ist standardmäßig `0` (aus). Die neue Ansicht zeigt
Anlagenbild und Betriebszustand aus Messwerten, auch auf Mobilgeräten. Die
Ansichtswahl wird gemerkt; Boost, Warmwasser und Automatik verwenden dieselben
Bedienaktionen wie die bisherige Seite. `wp_buffer_sensor` steht standardmäßig
auf `none`; ein bewusst gewählter Pufferfühler beeinflusst nur die Anzeige.

Die Register über dem Anlagenbild öffnen die zugehörigen Einstellungen direkt
auf der Seite: **Warmwasser & Zeitprogramm**, **Tarifheizen**, **PV-Boost**,
**Quelle & Schutz** und **Anbindung**. Jedes Register zeigt das passende
Kapitel der Konfiguration und speichert genauso wie der Config-Editor; es gibt
keine zweite Ablage. „In der Konfiguration öffnen“ springt zum selben Kapitel im
Config-Editor. Das gewählte Register bleibt beim Aktualisieren der Seite stehen.

### Kurze Testanleitung

1. Im Config-Editor unter „System › Oberfläche“
   **Neue Ansichten mit Anlagenbild (Vorschau)**
   einschalten (`wp_page_preview_enable = 1`) und speichern. Der Schalter ist
   auch ohne eingerichtete Wärmepumpe erreichbar. Auf der
   Wärmepumpenseite **Neue Ansicht (Vorschau)** öffnen.
2. Temperaturen, Leistungswerte und Verdichterstatus mit der bisherigen
   Ansicht vergleichen. Fehlende Messwerte müssen als unbekannt erscheinen;
   ein Sollwert oder eine Freigabe allein belegt keinen Verdichterlauf.
   Die Ansicht auch auf einem Mobilgerät öffnen und nach erneutem Seitenaufruf
   die gemerkte Ansicht prüfen.
3. Bei Problemen zur bisherigen Ansicht wechseln oder den Schalter auf `0`
   setzen. Betroffene Ansicht, erwartetes und beobachtetes Verhalten nennen
   und ein **Diagnosepaket aus der Installationszentrale** beifügen; das Paket
   vor dem Teilen prüfen.

## E3DC-Farm im Energiefluss (experimentell)

Eine E3DC-Farm besteht aus mehreren E3DC-Geräten hinter einem Farm Controller.
E3DC-Control regelt und misst über den Farm Controller. Zusätzlich zeigt das
Dashboard auf Wunsch jedes einzelne Gerät.

**Einschalten:** Im Config-Editor unter „E3DC-Heimspeicher › Verbindung und
Leistungsmesser“ die Liste „Weitere E3DC der Farm (nur Anzeige)“ füllen: je Gerät
Name und IP-Adresse. Benutzer und Passwörter des Farm Controllers gelten mit;
gelesen wird immer über Port 5033, auch wenn der Farm Controller einen anderen
Port nutzt. Die Änderung wirkt ohne Neustart; die Kreise erscheinen beim nächsten Laden
der Seite. Eine leere Liste schaltet die Anzeige aus.

**Anzeige:**

- Anstelle des einen PV-Kreises steht je Gerät ein eigener Kreis mit PV-Leistung,
  Namen und Ladestand. Der Kreis „Farm“ zeigt die PV-Leistung des Farm
  Controllers, nicht die Summe der einzelnen Kreise. Beide werden zu
  unterschiedlichen Zeitpunkten gelesen und können deshalb leicht abweichen.
- Zeigen oder Antippen eines Gerätekreises öffnet die Einzelheiten: Strings,
  Ladestand, Akkuleistung, erlaubter Ladestrom und Zelltemperatur. Auf dem Handy
  stehen sie unter dem Bild.
- Ein Klick auf den Kreis „Farm“ öffnet die Farm-Karte mit allen Geräten
  nebeneinander, auf dem Handy untereinander. Dort führt auch „PV-Verlauf“ zum
  Tagesverlauf.
- Der PV-Verlauf zeigt neben der Gesamtleistung die Strings jedes Geräts, benannt
  wie sein Kreis. Aufgezeichnet wird ab dem Eintragen der Geräte; für die Zeit
  davor und bei Ausfall eines Geräts bleibt eine Lücke. Strings ohne Leistung im
  gewählten Zeitraum erscheinen nicht.
- Ein „!“ am Kreis meldet einen Ladestand unter der eingestellten Hausreserve.
  Das ist ein Hinweis; die Reserve gilt weiterhin für den Speicher der Farm.
- Namen, Farben und Positionen lassen sich wie bei den anderen Kreisen im
  Bearbeitungsmodus ändern. War vorher schon ein eigenes Layout gespeichert,
  ordnet „Standardlayout“ die Kreise neu an.

**Datenweg:** Der Live-Dienst liest jedes Gerät alle 15 Sekunden in einem eigenen
Hintergrundthread per RSCP, ausschließlich lesend; der Takt der Regelung wartet
nie darauf. Der Block `farm_devices` in `live_data_py.json` enthält je Gerät
`valid`, `age_s` und die Messwerte. Antwortet ein Gerät länger als 40 Sekunden
nicht, sind seine Messwerte `null`, und sein Kreis zeigt „keine Daten“. Die
anderen Geräte und die Regelung laufen weiter.

## Energiefluss als Anlagenbild (experimentell)

Derselbe Schalter `wp_page_preview_enable` (Standard `0`, aus) zeigt im
Energiefluss des Dashboards den Link **Anlagenbild**. Die Ansicht zeichnet PV
mit den Dachflächen, Netzanschluss mit Zähler, Hauskraftwerk mit Akku, Haus
und die konfigurierten Verbraucher (Wärmepumpe nach eingestellter Wärmequelle,
Heizstab, Klima, Wallboxen mit Fahrzeug, Zusatzwechselrichter) als Bild. Die
Ansicht hat keine Bedienung.

- Die Werte stammen aus derselben Live-Abfrage wie das Dashboard, mit
  derselben Messfrist der Wallboxen; es gibt keine eigene Abfrage.
- Wertekarten im Bild und Kacheln darunter zeigen dieselben Zahlen. Fehlt ein
  Messwert, steht „--“; der Grund steht im Tooltip. Es erscheint nie ein
  Ersatzwert wie 0.
- Laufende Punkte zeigen gemessenen Fluss ab 15 W, beim Klimalüfter ab 50 W.
- Jeder Verbraucher zählt genau einmal. Fehlt seine Einzelmessung, steckt er
  im Hausverbrauch; Bild, Energiefluss und Ring der Mobilansicht schreiben
  dann dieselbe Beschriftung „Haus inkl. …“, etwa „Haus inkl. WP“ oder
  „Haus inkl. Wallbox (unbekannt)“. Beim E3DC-Leistungsmesser als WP-Quelle
  entscheidet die eingestellte Aufteilung des Hausverbrauchs, ob die WP im
  Hauswert steckt; das gilt auch, wenn ihre Messung gerade ungültig ist.
- Verteiler und „Verbrauch gesamt“ erscheinen nur bei mehr als einem
  Verbraucher. Zwei Fahrzeuge stehen hintereinander am Stellplatz.
- Die Wärmequelle „Sole – Erdsonde“ oder „Sole – Flachkollektor“ wählt nur das
  Bild; die Regelung behandelt beide als Sole.
- Das Bild ist für breite Bildschirme ausgelegt (Monitor, Fernseher im
  16:9-Format, Tablet als Daueranzeige). Kompakte Wertekarten stehen an ihren
  Geräten: das Netz im Boden zwischen den Netzleitungen, Hauskraftwerk unter
  E3DC und Akku, „Verbrauch gesamt“ am Verteiler, die Wärmepumpe in derselben
  Reihe unter dem Verdichter, die Klimaanlage unter dem Innengerät, die
  Wallboxen unter ihrer Box, der Zusatzwechselrichter auf dem Dach des
  Stellplatzes. Das Display des Hauskraftwerks zeigt die Akkuleistung, der Akku
  daneben den Ladestand, das Display des Zusatzwechselrichters seine Leistung.
  Der Speicher zeigt seine Temperatur als Zahl. Die Anzeige am Innengerät der
  Wärmepumpe leuchtet grün, solange der Verdichter läuft; Sole- und
  Brunnenleitungen führen rechts durch die Außenwand in den Boden.
- Wallboxen tragen im Bild den Anzeigenamen, der beim Bearbeiten des
  Energieflusses vergeben ist, sonst „WB 1“ und „WB 2“; den Typ der Wallbox
  nennen Kachel und Tooltip. Der Zusatzwechselrichter erscheint mit seiner
  Gesamtleistung. Neigung und Nennleistung der Dachflächen zeigt das Bild
  nicht.
- Die Dachflächen kommen aus derselben Einstellung wie Prognose und
  Schneeschalter: Ist die Tabelle „PV-Flächen und Wechselrichtergruppen“
  eingerichtet, gilt sie (Kopplung der Gruppe, Strings je Fläche, Bezeichnung
  der Gruppe als Name, etwa „Hausdach · Ost“), sonst gelten die Zeilen der
  Dachflächen. Sind die beiden E3DC-Flächen je einem eigenen String
  zugeordnet, zeigt das Bild ihre Leistung einzeln.
- Die Netzkarte nennt die Netzfrequenz, etwa „Netz · 50,01 Hz“, aus derselben
  Quelle wie die Netzanzeige des Dashboards (Messwert des Netzes, sonst des
  Wechselrichters). Ohne gültigen Wert zwischen 45 und 55 Hz steht keine Zahl.
- Unter dem Strom der drei Phasen steht in der Computeransicht die Netzspannung
  je Phase. Strom und Spannung kommen vom E3DC-Leistungsmesser am
  Netzanschluss. Fehlt ein Spannungswert, entfällt die Zeile.
- Die Taste **Vollbild** zeigt nur das Bild über den ganzen Bildschirm; Esc
  oder dieselbe Taste beendet es. Sie erscheint nur, wo der Browser Vollbild
  für Webseiten erlaubt (auf dem iPhone nicht).
- Auf schmalen Bildschirmen teilt sich das Bild in zwei Streifen. Himmel,
  Sonnenstand und Wetter der aktuellen Stunde folgen dem gerundeten Standort
  der Konfiguration; ohne gültige Wetterdaten bleibt der Himmel neutral.
- Links oben im Himmel steht die Außentemperatur, sofern die Anlage einen
  gültigen Wert meldet (etwa vom Außenfühler der Wärmepumpe): Messwert, die
  gemittelte Außentemperatur („Ø“) und die Jahreszeit wie auf der
  Wärmepumpenseite. Ohne gültigen Wert bleibt die Zeile weg.

### Kurze Testanleitung

1. Den Schalter wie oben einschalten. Im Dashboard den Energiefluss öffnen
   und **Anlagenbild** wählen.
2. Die Werte mit dem Energiefluss des Dashboards vergleichen, auch die
   Beschriftung „Haus inkl. …“. Nicht konfigurierte Geräte dürfen nicht
   erscheinen.
3. Bei Problemen den Schalter auf `0` setzen, erwartetes und beobachtetes
   Bild beschreiben (am besten mit Bildschirmfoto) und ein
   **Diagnosepaket aus der Installationszentrale** beifügen; das Paket vor
   dem Teilen prüfen.

## Kopfzeile der Prognosegrafik

Bei „Heute“ zeigt der PV-Wert die **Tagesprognose** für den ganzen Tag, auch am Abend. Der Hausverbrauch daneben ist die **Restprognose Verbrauch ab jetzt**. Beschriftung und Tooltip kennzeichnen die unterschiedlichen Zeiträume.
