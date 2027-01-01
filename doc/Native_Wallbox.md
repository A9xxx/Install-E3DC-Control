# Native Multi-Wallbox-Steuerung

Der V4-Wallbox-Manager ist ein eigenständiger Python-Dienst. Er regelt E3DC,
openWB/openWB Pro, go-e und reine Mess-Wallboxen über dieselbe Budget-,
Hysterese- und Schutzlogik, nutzt aber je Wallbox den passenden Treiber.
Die verbindlichen Grundsätze dahinter (harte Schranken, Ein-Entscheider je
Aktor, Anti-Flattern, Akkustützung nach Korridorlage) stehen in
`doc/V4_Konfiguration_und_Regelung.md`, Abschnitt „Regelungsphilosophie
(verbindlich)“.

## Was kann der Wallbox-Manager?

* **Multi-Wallbox:** WB1 und WB2 werden getrennt gelesen, angezeigt und
  budgetiert.
* **Klare Nutzer-Modi:** `Nur beobachten` (intern `Aus`), `PV-Kurve ruhig`, `Grundladung stabil`,
  `PV + Akku bis Untergrenze`, `Sofort bis Preislimit` und `Akku bis Abfahrt`.
* **Geplantes Netzladen:** Slotladen funktioniert in allen aktiven Modi außer
  `Akku bis Abfahrt` (dort bleibt Netzladen gesperrt, ein Ladeplan entfällt) und
  ignoriert das Wallbox-Preislimit, weil die Preislogik bereits in der
  Slot-Auswahl steckt. In `Nur beobachten` ist geplantes Laden gesperrt.
* **Fahrzeugzuordnung:** Pro Wallbox wird ein Fahrzeug automatisch gespeichert;
  der manuelle Start-SoC wird im Feld **Start-SoC** mit **Setzen** geschrieben.
* **Bestätigter Fahrzeug-SoC:** Ziel-SoC, Restladezeit und `Auto voll` nutzen
  nur SoC-Werte aus Wallbox/openWB, Bluelink/MQTT oder bewusster manueller
  Eingabe. Ein frisch beobachteter openWB-Wert kann ab 5.4.5a mit Quelle und
  Alter rein lesend erscheinen, bestätigt aber für sich allein keinen
  Regel-SoC. Andere unbestätigte Profil- oder Altwerte erscheinen als `-- SoC`;
  normales PV-/Budgetladen bleibt davon unberührt.
* **Stecker-/Schloss-Symbol:** Meldet die Wallbox ein Verriegelungsbit (E3DC-Wallbox),
  zeigt der Wallbox-Knoten ohne Fahrzeug kein Symbol, bei gestecktem, nicht
  verriegeltem Fahrzeug ein offenes Schloss und bei verriegeltem Fahrzeug ein
  gelbes Schloss. Ohne Verriegelungsbit (etwa openWB Pro) erscheint bei
  gestecktem Fahrzeug ein gelbes Stecker-Symbol, ohne Aussage zur Verriegelung.
  Bei ungültigem Wallboxstatus erscheint kein Symbol.
* **Phasen- und Mindestleistung:** openWB Pro, normale openWB, go-e und E3DC
  werden unterschiedlich angesprochen, aber mit derselben Schutzlogik geregelt.
* **openWB-Autoerkennung:** E3DC-Control liest openWB Software 2.x read-only
  aus und passt den Treiber an die erkannte Rolle an, ohne die openWB selbst
  umzustellen.
* **NaN-sichere Messwerte:** Externe MQTT-Werte wie
  `evcc/loadpoints/1/chargePower` werden als reale Wallboxleistung angenommen,
  aber `NaN`, `Infinity` und leere Payloads werden ignoriert.

## Modusübersicht

| Modus | Zweck |
|---|---|
| `Nur beobachten, E3DC regelt` bzw. `Nur beobachten, Wallbox regelt` (intern `Aus`) | E3DC-Control beobachtet nur; die Box bzw. der E3DC regelt selbst und kann weiter laden. Eine Standardfreigabe wird nur einmalig nach bewusstem Wechsel in diesen Modus gesendet. |
| `PV-Kurve ruhig` | E3DC-Control lädt aus PV-Überschuss entlang der Speicher-Ladekurve mit Hysterese. Der Hausspeicher ist keine Ladequelle für das Fahrzeug. Das Wolkenkontingent gilt nur unterhalb des Kurvenkorridors. Unter dem Korridor erhält die Wallbox den reinen PV-Überschuss. Details stehen in `V4_Konfiguration_und_Regelung.md`, Abschnitt „Akkustützung der Wallbox in `PV-Kurve ruhig` nach Korridorlage“. |
| `Grundladung stabil` | Hält eine ruhige Grundladung, solange das Speicherziel laut Planung erreichbar bleibt. |
| `PV + Akku bis Untergrenze` | Nutzt PV und oberhalb der Hausakku-Untergrenze zusätzlich den Speicher. In der Haltezone direkt über der Untergrenze folgt die Wallbox dem PV-Rahmen des Speichers; der Akku überbrückt bis zum normalen Unterdeckungsstopp ohne eigenes Energiekonto. Reicht die PV unter den Speicher- und belegten Fahrzeug-Leistungsgrenzen nicht für Akku und geeignete Fahrzeuge, endet die heutige PV-Kurve bei wbminSoC, auch bei Prognose auf 100%. Bedarf 0 lässt das normale Ziel bestehen; unbekannter Bedarf zählt nach bestätigter Ladung weiter, nur am selben Kurventag und in derselben Steck-Episode; nach 60 Minuten unter 300 W bei ausreichendem PV- und Stromangebot endet dieser Beleg. Unterbrechungen bis zwei Minuten pausieren die Uhr; längere setzen sie zurück. Das gilt für alle Wallboxen (geregelt und beobachtet), in `Nur beobachten` nur mit „PV + Akku (Speicher oberhalb Hausreserve)“. Zur normalen Kurve ab 110 %, zurück unter 100 %; jede Wahl hält etwa 15 Minuten. Bestätigtes Abstecken und Pause wirken ab dem nächsten Planlauf; relevante Änderungen lösen nach 60 Sekunden stabilem Zustand neu aus. Folgetage und Netzladeziele bleiben normal. Details stehen in `Ladekurve_Berechnung.md`, Abschnitt „Abendziel bei PV + Akku“. Ist die Untergrenze erreicht und trägt das PV-Budget dieser Wallbox die Mindestleistung der aktuellen Phasenzahl nicht, wird eine laufende Ladung bei dieser Phasenzahl auf den Mindeststrom gesetzt (ohne PV sofort, bei noch anliegendem PV nach 20 s Bestätigung) und nach einem Durchlauf des Wh-Kontos gestoppt; eine dreiphasig ladende openWB Pro wechselt stattdessen auf 1p, wenn das PV-Budget das 1p-Minimum trägt. Laden mehrere Wallboxen, wird diese Wallbox ohne Netzbezug zuerst abgesenkt, sofern sie selbst über ihrer Zuteilung lädt; deckt ihre Zuteilung die tatsächliche Ladeleistung, lädt sie weiter. Netzbezug und ein laufender Phasenwechsel einer anderen Wallbox haben Vorrang. |
| `Sofort bis Preislimit` | E3DC-Control bietet bei ausreichender Leistung sofort PV und Hausspeicher bis zur Hausakku-Untergrenze an. Das Preislimit gilt für spontanen Netzstrom. Ladepläne und bestätigte Marktfreigaben haben eine eigene Netzfreigabe. Mit der neuen Speicherregelung (experimentell) lädt die Wallbox außerhalb ihres Netzfensters beim Hausspeicher wie `PV-Kurve ruhig` (Sonne und Wolkenkontingent, kein Akkustart); bei zwei Wallboxen gilt das Akkurecht je Wallbox nach ihrem eigenen Modus. |
| `Akku bis Abfahrt` | Lädt im Freigabefenster vor der Abfahrtszeit aus PV und Hausspeicher bis zur Hausakku-Untergrenze `wbminsoc`; Netzladen bleibt gesperrt (Ausnahme: eigens eingeschalteter Negativpreis-Boost für die Wallbox), ein Netz-Ladeplan entfällt. Gestoppt wird bei erreichter Abfahrtszeit und bei vollem Fahrzeug; an der Untergrenze kann mit ausreichendem PV-Anteil weitergeladen werden. Abfahrtszeit `wb<n>_battery_departure_time` (Standard `06:30`), Fenster `wb<n>_battery_departure_window_h` (Standard 3 h, 1–36 h). |

## Phasenerkennung an einer festen Wallbox

Dieser Abschnitt gilt für feste E3DC-Wallboxen mit der
WBchar6-Kompatibilitätsregelung (im Config-Editor „E3/DC efy/Easy:
WBchar6-Kompatibilitätsregelung (empfohlen)“): Easy Connect und Multi Connect
ohne efy-Automatik und ohne eigene Phasenumschaltung. Nur dort verfolgt
E3DC-Control die Stecksitzung mit ihren gemessenen Phasen. An anderen
E3DC-Wallboxen rechnet E3DC-Control ohne Messbeleg und ohne einphasiges
Fahrzeugprofil dreiphasig.

E3DC-Control setzt vor der ersten Messung einer Stecksitzung die Phasenzahl
der festen E3DC-Wallbox an: drei Phasen. Bei einem gewählten Fahrzeugprofil
gilt der kleinere Wert aus Box und Profil. Ein PV-Start benötigt damit bei
6 A mindestens 4.140 W beziehungsweise 1.380 W bei einem einphasigen Profil.
Der einfache Regelkern entscheidet Start, Strom und Stopp mit seiner
bestehenden Hysterese. Eine eigene Erkennungsprobe gibt es nicht.

E3DC-Control übernimmt während der Ladung die gemessene Phasenzahl aus einer
frischen, vollständigen Messung aller drei Phasenleistungen. Eine Phase zählt
bei mehr als 250 W. Die Messung hat Vorrang vor dem Fahrzeugprofil, auch wenn
ein anderes Fahrzeug oder ein einphasiges Kabel angeschlossen ist. Eine
zusätzliche gemessene Phase erhöht die Zahl sofort. Reicht das Budget danach
nicht, entscheidet der Regelkern über Strom und Stopp.

E3DC-Control hält die höchste gemessene Zahl im Arbeitsspeicher bis zum
bestätigten Abstecken. Ladepausen, 0 W und Statusausfälle senken sie nicht.
Nach einem Dienstneustart gilt wieder die Annahme aus Box und Profil bis zur
nächsten vollständigen Messung. Die Beobachtung speichert keine eigene Datei
und sendet keine Hardwarebefehle. Nutzer-Aus, Reserve, Hausanschluss je Phase
und Datenvalidität bleiben vorrangig. Bei unbekannter Phasenlage berücksichtigt
der elektrische Rahmen alle drei möglichen Netzphasen.

Ein einphasiges Fahrzeug, ein einphasiges Kabel oder eine einphasig
angeschlossene Box ohne einphasiges Profil startet beim ersten
PV-Start der Sitzung erst ab 4,14 kW statt 1,38 kW. Nach der Messung regelt
E3DC-Control einphasig bis 1,38 kW und startet nach einer Pause in derselben
Stecksitzung wieder ab dieser Schwelle. Mit einem einphasigen Profil gilt die
kleinere Schwelle schon vor der ersten Ladung. Im Modus „Sofort bis Preislimit“
entfällt diese Komforteinbuße bei freigegebenem Netzladen.

Herstellereigene efy-Automatik, Multi Connect II mit eigener Phasenumschaltung,
go-e und openWB behalten ihre vorhandenen Phasen- und Startverträge. Die feste
Sitzungsbeobachtung öffnet
weder eine Quellenfreigabe noch ein Energiekonto und sperrt keine andere Box.

## Budget beim Ende der tatsächlichen Ladung

Eine bestätigte Wallboxleistung von 0 W bleibt auch in der Bilanz eine echte
Null. Liegt danach frische Einspeisung vor, kann die Regelung das weiterhin
zentral erlaubte Ladeangebot erhalten, ohne auf einen nachlaufenden Netzfilter
zu warten. Dafür verwendet sie ausschließlich den Rest aus Netzpunkt und
Batterie desselben frischen Messrahmens; Batterieentladung zählt nicht als
PV-Überschuss. Bei einer laufenden oder nicht eindeutig lesbaren Wallbox bleibt
die bisherige Bilanz unverändert. Die zentralen Leistungsgrenzen, Netz- und
Akku-Wh-Wächter sowie Start-, Stopp- und Phasenschutzzeiten gelten weiter.

Die kurze zentrale Reservierung nach einem Lastabfall verhindert weiterhin
Doppelvergaben. Bestätigt die Wallbox frische 0 W und bleibt ihre bisherige
Stecksessiongruppe zum Laden freigegeben, kann deren bereits finanzierter
Reserveanteil wieder in das eigene Ladeangebot eingehen. Dieser Anteil wird
gleichzeitig aus der nicht nutzbaren Reserve entfernt. Ein Fahrzeugwechsel,
fehlende Messwerte, `Aus` oder eine neue Schutzgrenze erlauben diese Umbuchung
nicht. Eine laufende Wärmepumpe verliert dadurch kein bereits gebundenes Budget.

Die Entscheidungsdiagnose trennt das ursprünglich vom Storage Manager gelesene
Budget vom wirksamen Wallboxbudget. Sie zeigt außerdem die verwendete
Bilanzquelle und deren Messzeiten. Diese Angaben erteilen keine Ladefreigabe.

## Netzbezug beim Laden: direkte Regelung und Netzbremse

Der Kern setzt den freigegebenen Anteil direkt um. Seine Netzbremse misst
den Netzpunkt abzüglich frischer gemessener Netzboxleistung. Zwei aufeinander-
folgende Regeltakte über 300 W begrenzen den Strom bis zum Mindeststrom;
ein Stopp aus gewöhnlichem Netzbezug erfolgt über den Sitzungsautomaten.
Nach Start, Anhebung oder Phasenwechsel einer Netzbox zählt ihr Einschwingen
bis zur Quittung nicht für andere Ladepunkte, nach eigenem Ausgang gilt dieselbe
Quittungsregel. Eine frische Probe nach dem Befehl genügt bei Annäherung an den
neuen Sollwert, spätestens nach 30 Sekunden auch bei geringerer Fahrzeugaufnahme.
Eine erneute Anhebung braucht nach der Gegenkorrektur 30 Sekunden unter 300 W.
Hausanschluss je Phase und Nutzer-Aus wirken sofort; an der Notstromreserve endet die Akkustützung.

Ein größerer Stromsprung kann während der Reaktionszeit des Speichers kurz
Netzenergie benötigen. Die Netzbremse und die elektrischen Grenzen begrenzen
ihn; ein Leistungsangebot ist noch keine gemessene Aufnahme des Fahrzeugs.
Eine bewusst aus dem Netz ladende Box verdrängt den PV-Anteil einer anderen
Box nicht. Fehlende oder mehr als 15 Sekunden alte Netzboxmessungen erlauben
keinen Leistungsabzug vom Netzwert. Details stehen unter „Wallbox-Regelkern“.

### Ungültige Liveprobe: kurzer Halt

Meldet die Plausibilitätsprüfung eine Liveprobe als ungültig (etwa eine
RSCP-Zeitüberschreitung oder leere bzw. unmögliche Werte), sind Netz-, Haus-
und PV-Werte dieser Probe nicht belastbar. Eine laufende Ladung wird deshalb
nicht aus diesen Werten gestoppt, sondern kurz gehalten. Das gilt für alle
geregelten Wallbox-Typen (openWB Pro, openWB, go-e, E3DC).
Weichen Netzwert des E3DC und Summe des Netzzählers voneinander ab, bleibt die Probe gültig; die Abweichung wird als Diagnose vermerkt. Die Abweichung verändert weder den Netzladerahmen noch die Quellenfreigabe. Für Netzladen müssen eine gültige Hausabsicherung und gültige, frische Phasenwerte des E3DC-Leistungsmessers vorliegen.

* Gehalten wird der zuletzt ausgeführte Strom, höchstens 10 s nach der
  letzten gültigen Probe (maßgeblich ist ihr Zeitstempel, nicht der
  Zeitpunkt der Auswertung). In dieser Zeit gibt es kein Anheben, keinen
  Neustart, keinen Phasenwechsel und keine neue Phasenreservierung; auch ein
  Stopp aus den ungültigen Werten wartet.
* Je Wallbox gilt zusätzlich ein Haltebudget: Alle Halte zusammen dauern in
  einem gleitenden Fenster von 60 s höchstens 10 s, jeweils ab der letzten
  gültigen Probe gerechnet. Wechseln gültige und ungültige Proben dauernd,
  endet der Halt so spätestens mit dem aufgebrauchten Budget; danach gilt das
  bisherige Verhalten.
* Voraussetzung sind Anker aus dem letzten gültigen Zyklus: ein frischer
  Status der Wallbox, die bestätigt lädt, ein gültiges Speicherbudget, das
  den laufenden Mindeststrom trägt, und eine gültige Probe mit Zeitstempel
  ohne Netzbezug über der Toleranz `wb_min_current_import_tolerance_w`. Fehlt
  ein Anker, gilt das bisherige Verhalten.
* Ist die Probe ungültig, ihr Netzwert aber ausdrücklich als gültig markiert
  und zeigt er Bezug über dieser Toleranz, gibt es keinen Halt.
* Sofort wirken weiter: Nutzer-`Aus`, Pause und Sperre, Notaus, Zwangsstopp
  des Speichers, Ende eines Ladefensters, erreichtes Ladeziel,
  Hausanschluss- und Phasenstromüberlast (auch aus der eigenen Strommessung
  der Wallbox).
* Absenkungen auf einen Strom unter dem gehaltenen, aber mindestens auf den
  Mindeststrom der Wallbox, laufen während des Halts durch (kein Schütz):
  etwa der Deckel des Hausanschlusses. Der Heartbeat läuft weiter, bei der
  openWB als Secondary
  auch ihr Heartbeat über den PV-Modus-Befehl, der keinen Strom setzt.
* Kommt vor Ablauf der 10 s wieder eine gültige Probe, regelt der Manager
  normal weiter. Endet der Halt ohne gültige Probe, gilt das bisherige
  Verhalten, und das Startfenster der openWB Pro bricht erst dann ab (Grund
  `live_sample_invalid`).
* Diagnose: Haltevertrag `transient_grid_pm_output_hold` mit Grund
  `invalid_live_sample_no_write_hold`, zurückgestellte Befehle mit
  `invalid_live_sample_output_hold`.

## Haltezone an `wbminsoc`

Der Speicher veröffentlicht den Rahmen der Haltezone als Budget. Der Kern
liest daraus den PV-Anteil ohne erneuten Abzug des Speicher-Ladebedarfs und
schneidet den Strom auf ganze Ampere ab. Das geschlossene wbminSoC-Tor
verbietet die dauerhafte Akkustützung. Die Box folgt dem Rahmen im bestehenden
10-s-Takt. Der Akku deckt den Übergang und bei Unterdeckung bis zum bestehenden
Unterdeckungsstopp; im Band gibt es keine eigene Entladekappe und kein Wh-Konto.
Trägt PV die Mindestleistung, wird weitergeladen. Andernfalls entscheidet der
vorhandene Sitzungsautomat über den Stopp.
Strom und Phasen bleiben Entscheidungen des Wallbox Managers. Der
Speicherregler führt weiter seine Kurve, Quellenfreigabe und Haltezone.
Nutzer-Aus, Notstromreserve, Hausanschluss und Datenvalidität haben Vorrang.

## Phasenwahl bei mehreren Ladepunkten

Sind mehrere Ladepunkte aktiv geregelt, begrenzt die Gruppenverteilung den
ausführbaren Stromausgang bereits auf den Anteil des einzelnen Ladepunkts.
Die Phasenbewertung verwendet dieselbe Basis und nicht mehr das gemeinsame
Gruppenbudget. Ein Ladepunkt hält dadurch keine drei Phasen mehr, wenn seine
eigene Zuteilung das dreiphasige Mindestbudget gar nicht erreicht; er wechselt
stattdessen auf den einphasigen Startpfad, der bei knappem Budget für beide
Ladepunkte reicht.

Eine bereits hardwarebestätigte eigene Ladeleistung bleibt Teil dieser Basis.
Sie ist physisch gedeckt und löst durch diese Kante keinen zusätzlichen
Phasenrückwechsel aus. Die Regel kann das Budget der Phasenbewertung nur
absenken, nie anheben, und erteilt keine neue Leistungsfreigabe. Bei einer
einzelnen Wallbox ändert sich nichts. Mindestströme, Hardware-Sperrzeiten für
einen weiteren Phasenwechsel, CP-Schutz, Nutzer-`Aus` und die zentralen
Leistungsgrenzen bleiben unverändert.

## Konfiguration

Neue Systeme werden im Config-Editor in `data/e3dc_v4.json` konfiguriert.
Die Installationszentrale bietet „Installieren“ erst an, wenn der Schalter
„Native Wallbox-Regelung“ (`wb_native_enable=1`) im Config-Editor aktiviert ist.
Eine neue Anlage beginnt mit „Keine Wallbox“ und zeigt weder Wallbox noch
Wallbox-Warnung. Auch eine E3/DC-Wallbox wird einmal unter „Wallbox 1“ ausgewählt.
Gespeicherte Einstellungen bleiben unverändert. Läuft die Wallbox-Regelung schon
ohne gespeicherten Typ, schlägt der Config-Editor weiterhin „E3/DC automatisch“ vor.
Der ältere Eintrag „E3/DC“ aus früheren Versionen bleibt gültig und lädt wie
„automatisch“, auch aus dem Netz. Umstellen ist nicht nötig.

Wichtige Felder:

```ini
wb_native_enable = 1
wb_native_type = e3dc_auto   # Beispiel; neue Anlagen beginnen mit none. Werte wie in der Auswahlliste „Wallbox 1 Modell / API“ des Config-Editors:
                             # none | go-e | openwb | openwb_pro | e3dc_auto | e3dc_efy | e3dc_easy_connect | e3dc_multi | e3dc | dummy
                             # (goe wird als go-e verstanden)
wb_native_type2 = none       # zweite Wallbox, gleiche Werte; none oder leer = keine zweite Wallbox
wb_native_ip = 192.0.2.50
wb_native_mode = 0|1|2   # Dual-Wallbox-Priorität: 0=beide, 1=WB1, 2=WB2
wb1_mode = 0|2|3|4|5|12
wb2_mode = 0|2|3|4|5|12
wbminsoc = 70
wbmaxladestrom = 16   # Installationswert je Wallbox (Absicherung und Zuleitung); ab Werk Obergrenze 16 A, ohne eigenen Wert für Wallbox 1/2. Hausabsicherung bleibt harte Obergrenze; Fahrzeuge können weniger aufnehmen.
wb1_max_amp = 16
wb2_max_amp = 16
wb1_current_step_amp = 1.0
wb2_current_step_amp = 1.0
wb_openwb_auto_discovery = 1
wb_openwb_auto_role_enable = 1
wb_openwb_command_fail_limit = 3
wb_openwb_command_block_s = 300
openwb_pro_start_hold_s = 180    # openWB Pro Startfenster: 60..600 s, ungültig -> 180
wb_openwb_start_retry_s = 45     # openWB/openWB Pro: Mindestabstand für Start-Wiederholungen; wirksam mindestens 30 s.
openwb_pro_start_reject_timeout_s = 120  # openWB Pro: Mindestalter eines unbeantworteten Startangebots (wirksam mindestens 60 s); der Start-Reject-Latch verlangt zusätzlich eine vollständige Start-Episode und frischen SoC am Ziel.
openwb_pro_start_grace_s = 60    # openWB Pro: Annahmefrist eines frischen Startangebots; in dieser Zeit erzeugt ein Budget-Einbruch kein 0 A. Im haltenden Startfenster ohne zusätzliche Wirkung.
```

Eine alte `e3dc.config.txt` ist nur noch Migration und Legacy-Fallback. Neue
Einstellungen gehören in `e3dc_v4.json`.

Die Ladepriorität wird in der Wallbox-WebUI nur angezeigt, wenn WB1 und WB2
konfiguriert sind. Bei Ein-Wallbox-Anlagen bleibt die Verteilung automatisch
ausgeglichen und der Prioritätsschalter wird ausgeblendet.

### Ladeplan je Wallbox

```ini
wb1_plan_hours = 2          # manuelle Ladezeit im Preisfenster (0 = kein Plan, 1 bis 98 = Stundenplan)
wb1_wbvon = 00:00|now       # Frühestens ab: feste Uhrzeit oder rollender Jetzt-Anker
wb1_wbbis = 07:00           # Fertig bis
wb1_smart_wbhour_enable = 0 # 1 = Dauer aus Fahrzeug-SoC, Ziel-SoC und Ladeleistung
wb1_native_eco = 1          # Niedrigen Börsenpreis bevorzugen (nur bei Festpreis und Zeittarif)
wb1_plan_repeat = 0         # 1 = Täglich wiederholen (nur feste Startuhrzeit, manuelle Stunden)
```

„Niedrigen Börsenpreis bevorzugen“ (`wb{N}_native_eco`) verschiebt die Auswahl
bei Festpreis, Octopus Heat und Spezialtarif in Stunden mit niedrigem Börsenpreis;
ein hoher Börsenpreis zählt mit höchstens 5 ct/kWh Aufschlag. Bei dynamischem
Tarif bestimmt allein der Tarifpreis die Reihenfolge: Der Schalter ist dort
ausgeblendet, der gespeicherte Wert bleibt erhalten und hat keine Wirkung.

Der Plan wählt nur laufende und kommende Viertelstunden. Rechnet er während des
Ladens mit einem neuen Ladestand neu, verteilt er den Rest auf die verbleibende
Zeit bis „Fertig bis“, auch bei einer Uhrzeit mit Minuten.

Das Fenster 00:00 bis 23:59 gilt wie „Kein Zeitfenster“: Der Plan nimmt die
günstigsten Viertelstunden ohne feste Fertig-Uhrzeit, auch erst am nächsten Tag.
Soll das Auto zu einer bestimmten Zeit voll sein, gehört diese Uhrzeit in
„Fertig bis“. Mit „Täglich wiederholen“ bleibt es ein Fenster je Kalendertag.

In der einfachen Ansicht speichert die Fahrzeugauswahl sofort und übernimmt
Akkugröße, Ladeleistung und Ladeziel des gewählten Fahrzeugs.

„Sofort bis Preislimit“ legt in beiden Ansichten keinen Ladeplan an.
Ohne echten Ladeplan oder bestätigte Marktfreigabe ist Netzstrom nur bis zum
eingestellten aktuellen Preislimit erlaubt. Echte Ladepläne und bestätigte
Marktfreigaben bleiben davon unberührt und dürfen auch teurere Slots nutzen.

Das Umstellen der Betriebsart betrifft nur den Ladeplan der umgestellten Wallbox;
der Plan der anderen bleibt unverändert. Pause, Sperre, Not-Aus und das Umstellen auf
„Beobachten“ oder auf Laden ohne Netzstrom kommen ohne Ladeplanung und ohne
Strompreise aus. Pause und Sperre lassen den Ladeplan liegen, Not-Aus löscht alle
Ladepläne. Einen weiterhin eingestellten Plan rechnet E3DC-Control danach von selbst
neu, sobald Preise vorliegen.

Ein manueller Stundenplan ist ohne Wiederholung ein einmaliger Auftrag: Sind
alle geplanten Slots durchlaufen oder ist ein `now`-Fenster abgelaufen, setzt
der Planer `wb{N}_plan_hours` auf `0` („Plan verbraucht“), damit nicht jede
Nacht unbemerkt Netzstrom geladen wird. Mit `wb{N}_plan_repeat = 1` bleibt die
Stundenzahl erhalten: Der verbrauchte Plan bleibt bis zum Ende des laufenden
Fensters als Beleg liegen (kein zweites Laden im selben Fenster) und wird erst
für das nächste Fenster neu auf die günstigsten Slots gelegt. Liegen für den
Folgetag noch keine Preise vor, wartet der Planer ohne Reset. Reichen die
Preise eines dynamischen Tarifs zunächst nur bis Mitternacht, plant
E3DC-Control bis dahin und rechnet mit den Preisen des Folgetags neu, solange
noch kein Slot des Plans begonnen hat; ein begonnener Plan bleibt stehen.
`now` und das 24h-Rollfenster kennen keine Fensterinstanz; dort bleibt der
Schalter wirkungslos und die WebUI sperrt ihn.

`Sofort bis Preislimit` (Modus 5) wird für E3DC-, openWB- und go-e-Wallboxen als
gewöhnlicher Konfigurationscommit übernommen; die Preisfreigabe entscheidet der
Manager zyklisch. Nur openWB Pro erhält zusätzlich den typisierten, an die
Pro-Stecksession gebundenen Sofortauftrag (`wallbox_mode5_user_start_request.json`).

„Netz erlaubt + Fertig bis“ (Modus 5 mit `wb{N}_smart_wbhour_enable = 1`) ist
plan-gebunden, sobald ein bestätigter Fahrzeug-SoC vorliegt (manueller
Ist-SoC oder frischer Fahrzeugwert nach demselben Vertrag wie „Auto voll“):
Netzstrom fließt dann nur in den geplanten günstigen Slots bis „Fertig bis“,
außerhalb laden PV und Speicher. Ohne bestätigten SoC kann der Planer die
Dauer nicht bestimmen; die Wallbox lädt sofort bis Preislimit und das
Dashboard meldet `price_plan_soc_missing` als Warnung. Die Entscheidung steht
je Zyklus in `price_plan_bound_ids` / `price_plan_soc_missing_ids`.

Der Zielplan (`wb{N}_smart_wbhour_enable = 1`) mit `now` gilt ohne Umstellen
jeden Tag: Nach dem Anstecken plant E3DC-Control bis zur nächsten
Fertig-Uhrzeit. Ist sie vorbei, entsteht erst wieder ein Plan, wenn das Auto neu
angesteckt oder eine Einstellung gespeichert wird; bleibt es stecken, lädt es
mit bestätigtem Ladestand nur aus PV und Speicher weiter. Ohne bestätigten
Ladestand lädt es auch nach der Fertig-Uhrzeit aus dem Netz, solange der Preis
das Preislimit einhält; das gilt auch mit einem Ziel in kWh. Als neues
Anstecken zählt eine bestätigte Trennung (mindestens 10 Sekunden, openWB Pro
standardmäßig 120 Sekunden), nicht eine Statuslücke, ein Phasenwechsel oder ein
Dienstneustart. Bei der openWB Pro zählt auch ein zurückgesetzter
Sitzungszähler. Den Zeitpunkt zeigt `plugged_since_ts` je Wallbox im Status. Ist er unbekannt, etwa nach
einem Rechnerneustart, plant E3DC-Control einmal bis zur nächsten
Fertig-Uhrzeit. Mit fester Startuhrzeit gilt der Zielplan jeden Tag in seinem
Zeitfenster, auch ohne neues Anstecken.

## Sollstrom-Schrittweite

Der zentrale Wallbox-Manager entscheidet Budget, Netzfreigabe,
Hausakku-Untergrenze, Hysterese und Phasenfreigabe. Die konkrete Rundung des
Ampere-Sollwerts ist Treibervertrag:

* E3DC und go-e bleiben konservativ auf ganze Ampere gerundet.
* E3DC-Control setzt den Strom über `connect.php` bei openWB Pro in 0,1-A-Schritten. Im autonomen Betrieb bestimmt die Wallbox den Strom selbst.
* openWB Software im Secondary-Pfad bleibt standardmäßig bei 1,0 A; pro
  Wallbox kann `wb1_current_step_amp` bzw. `wb2_current_step_amp` auf `0.5`
  oder `0.1` gesetzt werden, wenn die konkrete openWB-/Firmware-Kombination
  diese Werte annimmt und an den Ladepunkt weitergibt.

Dadurch kann die zentrale Regelung Leistungsbudgets als Dezimal-Ampere bis zum
Treiber transportieren, ohne unsichere Hardwarepfade global feiner zu stellen.

## Fahrzeug-SoC-Vertrag

Die Fahrzeugauswahl und der Fahrzeug-SoC sind getrennte Informationen. Die
Auswahl sagt nur, welches Profil an welcher Wallbox steht. Ein SoC wird erst
zur Regelbasis, wenn er frisch bestätigt ist:

* die Wallbox oder openWB/openWB Pro meldet den SoC,
* Bluelink oder ein konfiguriertes MQTT-Topic liefert den Fahrzeug-SoC,
* der Nutzer trägt den aktuellen Wert im Feld **Start-SoC** ein und klickt **Setzen**.

Alte Startwerte, einfache Profilwerte und Werte aus einer beendeten Session
werden nicht als Regelwert fortgeschrieben. Ein frisch beobachteter openWB-SoC
kann mit Quelle und Alter rein lesend angezeigt werden, wenn aktuelle
Stecksession oder Fahrzeugprofil eindeutig passen. Dieser Anzeigeweg bleibt
von Ziel-SoC, `Auto voll`, Planung und Hardwareausgang getrennt. Nach Abstecken
wird die SoC-Regelsession geschlossen; nach erneutem Anstecken bleibt sie ohne
neue Bestätigung gesperrt. Laden nach PV, Mindestleistung, Preisfenster oder
kWh-Ziel bleibt möglich.

E3DC-Control verwendet bei gestecktem Fahrzeug den letzten gültigen
Cloud-Ladestand dieser Stecksitzung auch nach Ablauf der Abruffrist. Lädt das
Auto, rechnet E3DC-Control die geladene Energie mit der eingestellten
Akkukapazität und dem Lade-Wirkungsgrad dazu. Der Wert gilt für den Ladeplan
und für das Ladeziel. Das Protokoll nennt die Uhrzeit des Cloudwerts.

Die Schätzung wirkt bis 20 Prozentpunkte über dem letzten Cloudwert. Darüber
ist sie nur noch Anzeige, und der Ladestand gilt für die Regelung als
unbekannt, bis die Cloud einen neuen Wert meldet. Ohne eingestellte
Akkukapazität gilt der letzte Stand nur bis zum Ladebeginn.

Ein neuerer gültiger Cloudwert ersetzt die Schätzung, Abstecken beendet sie.
Ein ungültiger oder unplausibler Cloudwert (außerhalb von 0 bis 100 %) gilt
nie.

Ein von Hand eingetragener Ladestand gilt 36 Stunden. Lädt das Auto in dieser
Zeit, rechnet E3DC-Control die geladene Energie dazu.

Fehlt bei aktiver Zielplanung ein bestätigter Fahrzeug-SoC, plant der Ladeplaner
konservativ mit 0 % (volle Energiemenge bis zum Ziel). Die geplanten Ladefenster,
auch solche mit Netzbezug, bleiben dann bestehen, selbst wenn das Fahrzeug
bereits voll ist; die Regelung gibt in ihnen weiter frei. Für eine genaue
Planung den Fahrzeug-SoC eintragen oder übertragen lassen. Im Protokoll steht
dazu je Stecksession und Wallbox ein einzelner Hinweis.


## Zustandsmaschine und Ladeende

Der Wallbox-Manager verwendet eine explizite Zustandsmaschine. Die Diagnose zeigt diese Zustände:

| Zustand | Bedeutung |
|---|---|
| `idle` | Keine Ladeanforderung und kein bestätigter Energiefluss. |
| `offered` | Ein zulässiges Leistungsangebot liegt vor. |
| `starting` | Ein expliziter Startimpuls wurde gesendet; echte Ladung ist noch nicht bestätigt. |
| `charging` | Stromfluss und Ladestatus bestätigen die laufende Session. |
| `stopping` | Ein Stopimpuls wurde gesendet; Schutz- und Rücklesefrist laufen. |
| `ended` | Die Session ist fachlich beendet und bleibt bis zu einer benannten Freigabe gelatcht. |
| `rscp_error` | Antwort oder Rücklesung ist ungültig; es wird kein Erfolg vorgetäuscht. |

Ein Auto, das nicht lädt, behandelt E3DC-Control wie eine Box ohne gestecktes
Auto, an jedem Wallbox-Typ. Es erkennt kein „Fahrzeug voll“, sperrt nicht und
senkt das Angebot nicht ab. Zieht ein gestecktes Auto keinen Strom, etwa weil
es voll ist oder eine Pause macht, bleibt sein Angebot stehen, ohne Stopp,
Startimpuls, CP-Unterbrechung oder Phasenwechsel. Vom gemeinsamen
Hausanschluss belegt jede Box, was sie gerade misst; ohne frische Messung zählt
ihr Höchststrom. Vom Budget nimmt ein ruhendes Auto nichts, den Rest bekommen
die anderen Boxen. Als ruhend gilt es, sobald es 45 Sekunden unter 300 W
liegt; ein Wechsel um 0,5 kW verschiebt so keinen Anteil. Reicht das Budget
nicht einmal für den Mindeststrom, bleibt das Angebot stehen, solange das Auto
nichts zieht. Das gilt mit gültigen Phasenwerten, gültiger Aufteilung auf die
Boxen und solange schon der Hausanschluss ohne die Wallboxen den Mindeststrom
der Box trägt; sonst nimmt der Schutz am Hausanschluss das Angebot wie bisher
weg. Dass die anderen Boxen den Rest des Anschlusses nutzen, nimmt es nicht
weg.

Zieht das Auto wieder, etwa zum Vorklimatisieren, nach einem höher gesetzten
Ladeziel oder mit einem Auto-Timer, gelten die Regeln einer laufenden Ladung:
im jeweiligen Modus das Wh-Konto, ohne ausreichendes Budget der Stopp nach drei
Minuten Unterdeckung und der Mindestladezeit. Die Ruhezeit zählt nicht zur
Unterdeckung. Bei einer kurzen Pause unter 45 Sekunden läuft die Unterdeckung
weiter; nur ein fälliger Stopp wartet bis zur nächsten Abnahme. Das wieder
ziehende Auto sinkt im nächsten Regeltakt selbst auf seinen Rahmen. Liegt der
Hausanschluss dabei kurz über der Grenze, sinken die anderen Boxen im nächsten
Regeltakt, nie unter den Mindeststrom (Abschnitt „Hausanschluss je Phase“). Eine gespeicherte
Ladeende-Sperre oder Bereitschaft älterer Versionen sperrt nach dem Update
nichts mehr.

Ein Startablehnungs-Latch darf grundsätzlich durch einen bewussten UI-Wechsel
(`wallbox_php_limit_or_profile_change`) freigegeben werden. Eine vollständig belegte
3/3-Startablehnung der openWB Pro ist davon ausgenommen: Bloße Modus-, Limit-,
Ziel-SoC- oder Profiländerungen erhalten ihren Latch und die Wake-up-Evidenz.
Sie werden nur durch eine bestätigte neue Stecksession oder einen typisierten
Modus-5-Nutzerauftrag gelöst, der bereits bei Annahme exakt an Boot,
Stecksession, Konfigurationsstand, Preislimit und dieselbe persistierte
Latchgeneration gebunden wurde. Andere, nicht vollständige
Startablehnungs-Latches behalten den bisherigen bewussten
UI-Freigabevertrag. Stromrampen, Start-/Stopflanken und Startablehnung bleiben
getrennte Verträge; Manager, Treiber und Diagnose geben denselben Zustand aus.

## E3DC-native Regelvertrag

Die native E3/DC-Wallbox wird über die lokale RSCP-Verbindung des
Hauskraftwerks angesprochen. Maßgeblich sind dessen Serveradresse, Port,
Benutzer, Portalpasswort und RSCP-/AES-Passwort aus der gemeinsamen
Konfiguration. Eine im Wallboxbereich eingetragene Ladepunkt-IP ersetzt diese
Verbindung nicht. In JSON gespeicherte Zeichen wie `#`, `//` und Leerzeichen
innerhalb eines Passworts gehören unverändert zum Wert.

Für efy, Multi Connect und Easy Connect muss die bewusst gewählte
WBchar6-Kompatibilitätsregelung aktiviert sein, wenn die native Regelung
steuern soll. Bei ausgeschaltetem Kompatibilitätsmodus bleibt dieser Pfad
beobachtend. Eine erfolgreiche Anmeldung allein erteilt keine Steuerfreigabe.

Bei ausdrücklich ausgewählter **efy** oder **Multi Connect II** erkennt die
Regelung die vom Hersteller dokumentierte automatische 1-/3-Phasenumschaltung.
Ein zusätzlicher versteckter Nachweis-Schalter ist dafür nicht erforderlich.
Multi Connect II im Konfigurationseditor unter „Wallbox 1 Modell / API“ bzw.
„Wallbox 2 Modell / API“ als „E3/DC Multi Connect I/II“ auswählen und im Feld
„Modell“ ausdrücklich „Multi Connect II“ angeben. „Multi Connect I“ und
„nicht festgelegt“ behalten das bisherige Verhalten.
Im freigegebenen PV-Betrieb kann der vorhandene Sonnenmodus die Phasenwahl an
die E3/DC-Automatik übergeben. Die Diagnose unterscheidet diese Herstellerfähigkeit
von einem tatsächlich beobachteten Phasenwechsel. Die automatische
Phasenumschaltung muss auch am E3/DC-Gerät aktiviert sein.

Das freigegebene Budget bleibt dabei der Rahmen für die Energieabrechnung:
Gemessene Mehrleistung zählt auch im autonomen Sonnenmodus im Wh-Wächter.
Eine nur aus Phasenleistungen geschätzte Stromuntergrenze unter 6 A ist kein
Beweis für einen Ladestopp. Eine bestätigte reale Ladung bleibt überwacht;
aus dieser Schätzung entstehen keine positiven Strom- oder Phasenbefehle.

Diese Übergabe setzt frische, gültige Statusdaten und den aktivierten
Kompatibilitätspfad voraus. `Aus`, Stopps, Hausanschlussgrenzen, Wh-Wächter und
Speicherreserven bleiben wirksam. Die Stromvorgabe gilt je genutzter Phase;
ein Wattbudget ist in diesem Automatikpfad keine vom Gerät garantierte harte
Leistungsgrenze. Die elektrische Absicherung berücksichtigt deshalb weiterhin
die mögliche dreiphasige Last. Direkte Phasen-Schreibbefehle werden dadurch
nicht freigeschaltet. Easy Connect, nicht eindeutig bestimmte Geräte und die
Modellwahl Multi Connect ohne II erhalten diese Fähigkeit nicht automatisch.

**Experimenteller Direktvertrag für Phasenwechsel.** Der Schalter
`wb_e3dc_direct_phase_control_enable` (je Wallbox überschreibbar mit
`wb1_…`/`wb2_…`) ist standardmäßig aus. Eingeschaltet schaltet E3DC-Control bei
ausdrücklich gewählter efy oder Multi Connect die Phasen selbst: Je
Phasenwechsel schreibt die Regelung die Geräteeinstellungen Sonnenmodus,
automatische Phasenumschaltung und Phasenzahl und stellt Sonnenmodus und
automatische Phasenumschaltung bei der Rückgabe wieder her. Ob die Wallbox
diese Einstellungen dauerhaft speichert, ist nicht belegt; der Schalter ist
deshalb nicht für den Dauerbetrieb empfohlen, und die Konfigurationsprüfung
warnt, solange er eingeschaltet ist. Während der Direktvertrag eingeschaltet
ist, übergibt die Regelung die Phasenwahl nicht zusätzlich an die
E3/DC-Automatik (Sonnenmodus-Übergabe) – ein Regler je Wallbox. Fehlt dabei
die vollständige Rücklesung der Geräteeinstellungen, bleiben beide Wege
geschlossen und die Wallbox lädt mit fester Phasenzahl.

Referenzen: [E3/DC-Wallboxen](https://www.e3dc.com/produkte/wallbox-ii/),
[Herstellerdaten Multi Connect / Multi Connect II](https://www.e3dc.com/ch/wp-content/uploads/sites/4/2022/09/E3DC_TDB_wallbox-multi-connect.pdf).

Bei wiederholt fehlgeschlagener RSCP-Anmeldung werden die Verbindungsversuche
mit wachsendem Abstand bis höchstens 30 Sekunden wiederholt. Fehlgeschlagene
Verbindungen werden geschlossen; eine erfolgreiche Sitzung wird für weitere
Abfragen wiederverwendet. Bei einer Authentifizierungsmeldung zunächst die
gemeinsamen RSCP-Einstellungen lokal prüfen. Zugangsdaten gehören nicht in
öffentliche Diagnoseauszüge oder Supportnachrichten.

Die native E3DC-Wallbox wird anders behandelt als openWB, openWB Pro oder go-e.
Die E3DC-RSCP-Schnittstelle arbeitet als Flankensteuerung mit
Messwert-Rückmeldung und nicht als absoluter Start-/Stop-Schalter:

* `WB_REQ_SET_EXTERN` setzt den Betriebsmodus und den Stromdeckel. `WBchar6[1]`
  ist der gewünschte Amperewert.
* `WBchar6[4]` ist ein Umschaltimpuls. Stromvorgaben und Heartbeats setzen
  dieses Bit nie; Start und Stopp benutzen dasselbe Bit.
* Stopp: Das Abbruchbit der Box zeigt, ob die Box eine Ladung freigibt oder gesperrt hat. Ein Stoppimpuls erfolgt nur bei frischem `abort_active=False` („Box freigegeben“).
  `abort_active=True` („Box gesperrt“) quittiert den Stopp ohne weitere Flanke,
  auch wenn die Ladeleistung noch nachläuft. Das gilt auch für Pause, Sperre
  und Not-Aus sowie für eine freigegebene Box ohne Leistungsbezug.
* Start: nur bei frischem `abort_active=True`; der Wechsel auf `False`
  bestätigt die Freigabe. Die Easy Connect behält bis zu drei Startimpulse
  je Stopp-Episode mit mindestens 60 Sekunden Abstand, jeder mit erneutem
  frischem Abbruchbit der Box. Andere Familien erhalten genau einen Startimpuls.
* Frisch heißt: gültige Probe höchstens 15 Sekunden alt, angefragt nach
  Dienststart und nach der letzten eigenen oder mehrdeutig übertragenen Flanke.
  Widersprechen sich ALG-Bit 0x40 und `WB_ABORT_CHARGING`, ist der Zustand unbekannt.
  Fehlt eine frische eindeutige Bitprobe, wartet E3DC-Control mit gespeichertem
  Stoppwunsch auf die nächste Probe („Zustand der Box nicht lesbar“).
  Auch ein frischer Ladebeleg erlaubt dann weder eine Stopp- noch eine
  Startflanke. Den Stopp sendet E3DC-Control im ersten Takt mit frisch
  bestätigtem „nicht abgebrochen“; Verzögerungen führen zu längerem Warten,
  nicht zu ersatzweisem Umschalten. Bei einem bereits fälligen Hausanschluss-Stopp
  senkt E3DC-Control die frisch gemessene laufende Ladung während der Bitlücke
  auf den Mindeststrom, ohne die Box freizugeben oder den Stopp zu quittieren.
  Reicht der Rahmen weiterhin nicht, bleibt der Stopp trotz der nach der
  Absenkung wieder greifenden Überschreitungstoleranz fällig. Die Meldung
  nennt den unbestätigten Stopp und die nicht vollständig eingehaltene Grenze.
  Erst ein gültiger wieder tragender Rahmen oder das Ende der Steckepisode
  verwirft diesen Auftrag.
* Eine Stoppflanke ohne Wire-Quittung darf genau einmal wiederholt werden,
  wenn eine mindestens 30 Sekunden später angefragte frische Probe weiter
  „nicht abgebrochen“ zeigt. Bei Wire-Quittung ohne Bitwechsel nach 30 Sekunden
  folgt ein Fehler: bei 0 W „Zustand der Box nicht lesbar“,
  sonst „Box reagiert nicht auf den Stopp“. In diesem Fehlerzustand erhalten Pause, Ladepunktsperre, Not-Aus und Hausanschluss gemeinsam genau eine zusätzliche Stoppflanke: frühestens 60 Sekunden nach dem letzten Stoppversuch, bei frischer Probe mit „nicht abgebrochen“ und nur mit frischem Ladebeleg. Die Fehleranzeige erscheint ab Fehlerbeginn. Die zusätzliche Einmalflanke ist höchstens einmal je Stecksession und Dienstlauf zulässig; ist sie verbraucht oder für den Stoppgrund nicht berechtigt, bittet die Oberfläche, den Ladepunkt zu prüfen. Nach einem Neustart des Dienstes steht sie einmal neu zur Verfügung. Eine Stecksession endet erst mit bestätigtem Abstecken: mindestens drei aufeinanderfolgende frische Proben ohne gestecktes Fahrzeug über mindestens zehn Sekunden. Insgesamt sind höchstens drei Versuche je Ereignis zulässig; eine bereits verbrauchte Einmalflanke wird durch einen späteren Nutzer-Stopp nicht erneuert.
* Bei „Box gesperrt“ und frischer Leistung über 500 W länger als 30 Sekunden
  lautet der Fehler „Box gesperrt, lädt aber“. Eine weitere Flanke wäre eine
  Freigabe und bleibt aus.
* Ein externer Neustart ist nur der beobachtete Wechsel True → False nach
  einem eigenen bestätigten Stopp derselben Stecksession. Bei Nutzer-Aus,
  Hausanschluss, Datenfrist, Ladefensterende, Ziel erreicht,
  Abfahrt oder Budget-Zeitlimit wird frühestens nach 30 Sekunden erneut gestoppt.
  Bei Unterdeckung übernimmt der Regelkern die externe Ladung und beendet sie
  über Mindestladezeit und Unterdeckung. An der
  Pre-Dump-Untergrenze bleibt die vorhandene Stoppregel wirksam.

Bei nativen Boxen hebt Fortsetzen in „Beobachten“ nur die eigene Pause oder Ladepunktsperre derselben Stecksession genau einmal auf, wenn die Box frisch „abgebrochen“ meldet. Diese Übergabe benötigt kein Regelbudget. Bei einer Bitlücke hält E3DC-Control den Fortsetzen-Auftrag an die eigene Pause und dieselbe Steckepisode gebunden und wartet mit der Übergabe auf die eindeutige Probe. Die Rückgabe des Grundrahmens allein bestätigt keine Freigabe; E3DC-Control wartet auf das frisch gemeldete freigegebene Bit, ohne eine bereits versuchte Flanke zu wiederholen. Eine neue Pause, Ladepunktsperre, Not-Aus, ein Moduswechsel oder eine erst während des Wartens bestätigte Trennung bzw. neue Steckepisode verwirft den wartenden Auftrag. Eine in der E3DC-App gesetzte Sperre hebt „Beobachten“ nicht auf. Nach Not-Aus erfolgt in „Beobachten“ keine automatische Freigabe; die Box bleibt bis zur App-Freigabe gesperrt. Endet eine Pause in „Beobachten“ durch bestätigtes Abstecken, bleibt eine native Box gesperrt, bis sie in der E3DC-App freigegeben oder ein Regelmodus gewählt wird. In einem Regelmodus ist eine App-Sperre kein dauerhaftes Aus: Die Box erhält Start und Stopp über denselben Umschaltbefehl, deshalb hebt der nächste reguläre Start der Regelung eine vor dem Start in der App gesetzte Sperre auf. Für ein dauerhaftes Aus die Ladepunktsperre (Schalter mit dem Power-Symbol) verwenden. Die bewusste Freigabe über den Schalter der Ladepunktsperre gibt die Box genau einmal frei, auch ohne gestecktes Fahrzeug, solange seit der Sperre weder eine Pause noch ein neues Anstecken dazwischenlag.

Die Regelung glaubt einer Startfreigabe nicht blind. Eine E3DC-Ladung gilt erst
als echt, wenn mindestens einer dieser Nachweise vorhanden ist:

* `TAG_WB_EXTERN_DATA_ALG` meldet Laden bzw. Start über die E3DC-Statusbits.
* Die Phasenleistungen `TAG_WB_PM_POWER_L1/L2/L3` ergeben eine plausible
  verifizierte Wallboxleistung.

Zustände wie `Startfreigabe`, `freigegeben`, `Start wartet`,
`Wartet Mindestleistung` oder `Warte auf Sonne` sind nur angebotene Leistung.
Sie dürfen im Frontend und in der Budgetrechnung nicht als echte Ladung
fortgeschrieben werden, solange keine verifizierte Phasenleistung oder aktive
Ladebestätigung vorliegt. Beim Ladeende muss die angezeigte Wallboxleistung
sofort auf `0 W` fallen, damit Phantomladen nicht wieder Hausverbrauch,
Langzeitwerte oder Folgeregelungen verfälscht.

Ein Fahrzeug, das von sich aus nicht mehr lädt, sperrt keinen Neustart: Das
Angebot bleibt stehen, und zieht das Auto wieder, lädt es. Ein erreichtes
Ladeziel (Energiemenge oder Abfahrtsziel) blockiert erneute Autostarts bis zu
einem klaren Ereignis. Gültige Ausnahmen sind Umstecken oder Fahrzeugwechsel
sowie bewusste Änderungen in `Wallbox.php` an Modus, Maximalstrom, Ziel-SoC oder
Fahrzeugprofil. Ein geänderter Stromdeckel ist dabei nur die
Freigabe für einen neuen Versuch; er beweist niemals aktive Ladung.

## openWB richtig einordnen

openWB muss nach Betriebsart unterschieden werden. Die Begriffe klingen ähnlich,
führen technisch aber in verschiedene Schnittstellen. Wichtig ist: Es darf nur
einen aktiven Regler geben. Wenn openWB Software 2.x selbst regelt, darf
E3DC-Control nicht gleichzeitig denselben Ladepunkt über den Secondary-Pfad
überfahren.

Die Autoerkennung reduziert hier Fehlkonfigurationen: E3DC-Control ruft
`simpleAPI.php?get_chargepoint_all` und, wenn erreichbar, das V1-Config-Topic
`openWB/chargepoint/<id>/config` read-only ab. Wird ein interner openWB-
Ladepunkt mit `type=internal_openwb` oder `configuration.mode=series` erkannt,
behandelt der Treiber diese Wallbox als openWB-Primary und nutzt den
Primary-simpleAPI-Pfad. Ist in E3DC-Control ausdrücklich Modbus Secondary oder
Primary konfiguriert, bleibt diese Betreiberentscheidung sichtbar und wird nur
mit der erkannten openWB-Rolle abgeglichen.

Ab 5.4.5a ergänzt ein strikt lesender SoC-Abonnent den bisherigen openWB-
Statuspfad. Er zeigt einen frischen Beobachtungswert nur mit passender Session-
oder Fahrzeugbindung und, soweit vorhanden, mit echtem Quellalter. Der
Abonnent veröffentlicht keine MQTT-Befehle und übernimmt keine Leistung,
Steckzustände oder Schaltzustände. Auch ein sichtbarer Wert erteilt keine
Regelautorität; dafür gilt weiterhin der getrennte bestätigte SoC-Vertrag.

Bei einer openWB-Software mit zwei Ladepunkten kann die Erkennung WB2 zur
Laufzeit ergänzen, wenn WB1 als openWB Controller konfiguriert ist, dieselbe
IP beide Ladepunkte meldet und WB2 noch leer ist. Das schreibt keine neue
Konfiguration, sondern verhindert nur, dass ein vorhandener zweiter Ladepunkt
unsichtbar bleibt.

Wenn drei Schreibbefehle hintereinander nicht bestätigt werden, pausiert
E3DC-Control weitere openWB-Schreibbefehle kurz und meldet den Zustand im
Frontend als `openWB-Befehle nicht angenommen`. Stopps bleiben möglich:
Nutzer-Aus, Pause, Ladepunktsperre und Not-Aus warten nicht auf das Ende
dieser Fehlerpause. Ungültige oder nicht endliche Stromwerte lösen keinen
Befehl aus. Fehlgeschlagene Stopps verlängern eine laufende Pause nicht. Damit wird eine falsche
Primary/Secondary-Annahme sichtbar, statt still weiter Befehle zu senden.

| Aufbau | Einstellung in openWB | Auswahl in E3DC-Control | Bemerkung |
|---|---|---|---|
| **openWB Pro standalone** | Keine openWB-Software-Rolle nötig. Die Pro wird direkt angesprochen. | `openWB Pro (connect.php)` mit IP der Pro | Empfohlener Masterpfad, wenn E3DC-Control regeln soll. E3DC-Control setzt `ampere`, `phasetarget` und bei Bedarf `cp_interrupt`. |
| **openWB Software 2.x als Primary mit Pro/Satellit/Fremdwallbox** | `Einstellungen -> Allgemein -> Steuerungsmodus: primary`; Ladepunkt in openWB einrichten. | `openWB Controller`, `openWB Primary` bewusst aktiv | openWB regelt selbst. E3DC-Control wertet reale Leistung aus und kann den openWB-Lademodus per simpleAPI umschalten. Aktive Stromvorgaben laufen im Primary-Direktpfad über openWB-Sofortladen (`chargecurrent`); openWB-SoC- und Energiemengenlimits bleiben wirksam. |
| **openWB Software 2.x als Secondary** | `Steuerungsmodus: secondary`; `Steuerung über Modbus als secondary: An`; danach openWB neu starten. | `openWB Controller`, Secondary/Modbus aktiv, Port `1502`, Slave-ID `1` | E3DC-Control gibt Sollstrom plus Heartbeat vor; openWB stoppt nach mehr als 80 s ohne Heartbeat (Sollstrom 0 A). |
| **Nur Messwerte aus evcc/openWB** | Keine Steuerfreigabe nötig; nur MQTT-Leistungstopic bereitstellen. | Observe-only per MQTT-Leistungstopic | Keine Steuerbefehle; Leistung wird für Dashboard, Historie und Hausverbrauchsbereinigung genutzt. |

Bei `openWB Primary` gibt es deshalb zwei bewusst benannte Rollen: **Primary
PV-geführt** heißt, openWB führt den Ladepunkt; E3DC-Control hält den normalen
Speicher-Laderahmen und begrenzt bei laufender Ladung nur die Entladeseite.
In `PV-Kurve ruhig` versorgt der Akku höchstens das Haus-/WP-Defizit. In
`PV + Akku bis Untergrenze` ist die Entladung oberhalb von `wbminsoc` frei,
am Boden gilt wieder der Haus-/WP-Deckel. Die Untergrenze hebt die Kurve nicht
zusätzlich an. Das aktive Planziel und der normale Kurvenregler bestimmen
die Speicherladung.

Empfohlen ist auf der openWB die Ladepriorität **Speicher**, damit ihre
Überschussregelung die Speicherladung nach Ladekurve berücksichtigt. Bei
Ladepriorität **Fahrzeuge** zählt die openWB auch die Speicherladung als
verfügbaren Überschuss. Jede Speicherentladung zieht sie grundsätzlich vom
Überschuss ab: Akkustrom für das Auto in `PV + Akku` muss deshalb zusätzlich
in der openWB selbst erlaubt sein. Die Entladefreigabe von E3DC-Control allein
erzwingt keine Fahrzeugladung.

Neuere Versionen der openWB Software 2.x bringen eine eigene aktive
Speichersteuerung mit. Sind dort die RSCP-Zugangsdaten des E3DC hinterlegt,
kann die openWB den Speicher selbst laden, entladen oder sperren. E3DC-Control
regelt denselben Speicher über seine Lade- und Entladegrenzen. Wenn
E3DC-Control den Speicher regelt, bleibt die aktive Speichersteuerung der
openWB deshalb ausgeschaltet. Sonst geben zwei Systeme dem Speicher
gleichzeitig Vorgaben, und Ladekurve, Netzladen und Notstromreserve von
E3DC-Control lassen sich nicht mehr verlässlich einhalten. Die Ladepriorität
der openWB ist davon unabhängig und bleibt wie oben empfohlen eingestellt.

Ein bewusster Wechsel in E3DC-Control auf `PV-Kurve ruhig` oder `PV + Akku bis
Untergrenze` setzt die openWB einmal auf PV. Eine direkt an der openWB gewählte
Einstellung `Sofort` oder `Stop` bleibt danach auch über einen Manager-Neustart
bestehen; der Speicher folgt weiter dem E3DC-Control-Modus. Einen selbst
vorher gesendeten Stop oder Sofortauftrag nimmt E3DC-Control nur mit einem
gespeicherten Eigenbefehl-Beleg zurück. Er bleibt bei Neustart und
Konfigurationsänderung höchstens sieben Tage erhalten. In `Aus` erfolgt
keine Modusrücknahme. Meldet die openWB einen anderen Modus,
entfällt die Rücknahme. Eine Handpause sendet einmal Stop; beim Aufheben
erfolgt die Rücknahme über denselben Beleg. Scheitert ein bewusster
PV-Moduswechsel, wird er höchstens alle 30 Sekunden für fünf Minuten
wiederholt. **Primary-Direktpfad**
heißt, E3DC-Control setzt Strom über den dokumentierten openWB-Sofortladen-Strom
`chargecurrent`; openWB zeigt dann Sofortladen und Sofortladen-Limits wie
Ziel-SoC oder Energiemenge können die Ladung beenden. Wer eine aktive
E3DC-Control-Stromführung ohne diesen openWB-Sofortladen-Pfad möchte, betreibt
die openWB Software als Secondary oder eine openWB Pro direkt über `connect.php`.
Wenn openWB für die simpleAPI mit `401 Unauthorized` antwortet, verlangt die
openWB-HTTP-Seite eine Anmeldung. In diesem Fall nutzt E3DC-Control die
bestehenden Wallbox-Zugangsdaten `wb_user`/`wb_pass` als Basic Auth; ohne
gesetzten Benutzer wird kein Auth-Header gesendet.

### openWB Pro als reiner Aktuator

Für den reibungslosen Betrieb einer openWB Pro mit E3DC-Control hat sich dieser
Pfad bewährt:

* **Direkte HTTP-API:** Die Pro wird über ihre Hardware-IP und `connect.php`
  angesprochen. Eine zusätzliche openWB-Software-2-Instanz als Vermittler führt
  leicht zu Ping-Pong, weil die SW2 ihre eigene Regellogik gegen die Vorgaben
  von E3DC-Control setzt.
* **Firmware-Update der Box:** Ist eine Wallbox als „openWB Pro (connect.php)“ mit
  gültiger IP eingetragen, zeigt die Seite „Wallbox“ oben den Knopf **Pro-Update**
  (bei zwei Pro-Boxen je Box „Pro-Update WB1“ bzw. „WB2“). Nach einer Rückfrage
  sendet E3DC-Control `update=1` an die Box, die dann ihr Firmware-Update startet
  und währenddessen neu starten kann; der Vorgang wird im Befehlsprotokoll der
  Wallbox vermerkt. Das geschieht nur auf Klick, nie automatisch, und gehört nicht
  zur Regelung.
* **Klare Stromvorgaben:** E3DC-Control trennt hart zwischen `0 A` als Stop und
  dem normgerechten Startbereich ab `6 A`. Beendet das Fahrzeug selbst die
  Ladung, bleibt das Angebot stehen wie an einer Box ohne gestecktes Auto
  (Abschnitt „Zustandsmaschine und Ladeende“): kein Stopp, keine Sperre, keine
  Absenkung, keine wiederkehrenden Startimpulse, CP-Unterbrechungen oder
  Phasenwechsel. Das Fahrzeug kann damit selbst wieder laden oder Energie für
  die Vorklimatisierung beziehen; dann gelten die Regeln einer laufenden Ladung.
  Das stehende Angebot bedeutet weder einen bestätigten Fahrzeug-SoC von 100 %
  noch dauerhaft geschlossene Leistungsschütze. Bei der Pro ist `ampere=0`
  bereits der Stopbefehl; ein zusätzlicher CP-Reset wird für eine Budgetpause
  nicht gesendet. `6 A` an drei Phasen benötigen rund `4,14 kW`; eine
  Nullmessung wird nicht als einphasiges Fahrzeug behandelt.
* **Budget und Hausanschluss:** Das PV-Budget folgt der bestehenden Bilanz aus
  Netzpunkt und Wallboxlast, ohne Akkuentladung als PV zu verbuchen. Die externe
  Wallbox steckt im gemessenen Hausverbrauch; ihre Leistung wird nicht
  zusätzlich abgezogen. Netz und Akku zählen nur mit den Freigaben und Grenzen
  des aktiven Modus. Ein ruhendes Auto erhält keinen Budgetanteil. Für den
  Hausanschluss gilt bis zur Quittung eines Starts oder einer Erhöhung:
  Istleistung und Zuteilung derselben Box werden
  einmal berücksichtigt, der höhere Wert gilt. Danach belegt die Box, was sie
  misst. Nutzer- und Schutzgrenzen wirken weiterhin sofort; `Aus` bleibt
  beobachtend.
* **Phasenwechsel mit Haltezeit:** E3DC-Control setzt über `connect.php` nur das
  Ziel (`phasetarget=1` oder `phasetarget=3`). Die Hardware der Pro übernimmt
  Schütz-Trennung und CP-Ablauf. Nach der kurzen sicheren 0-A-/CP-Beruhigung
  darf der Strom wieder anlaufen. Der persistente Schutz von mindestens
  `480 s` beginnt erst mit dem bestätigten Wire-Receipt dieses realen
  Phasenausgangs. Eine reine Budgetreservierung erzeugt keinen Cooldown. Die
  Sperre schützt ausschließlich vor einem weiteren Phasenwechsel; sie
  blockiert weder den bestätigten Wiederanlauf noch die laufende Stromregelung.
  Wechselt die Box ohne laufende Ladung, etwa vor dem Start auf eine Phase,
  bietet das Startfenster nach dem frisch bestätigten neuen Ziel 6 A auf den
  Zielphasen an; Startfenster und Phasenwahrheit der Stecksession warten dafür
  nicht auf Ladeleistung. Die Phasenreservierung endet erst, wenn die
  Zielphasen unter Last bestätigt sind (mindestens drei Messungen über 500 W,
  stabil über mindestens 10 s). Das gilt auch nach Ablauf der
  Reservierungsfrist, nach einem Neustart des Managers sowie nach einem
  Force-Start oder einem Wechsel auf `Aus` und zurück; eine mehrdeutige
  Ausgangslage bleibt gesperrt, bis der Recovery-Pfad sie klärt (siehe
  „Recovery vor neuem Budget“). Schaltet der Nutzer dagegen auf `Aus`, bevor
  das Phasenziel gesendet ist (etwa nach dem 0-A-Schritt einer
  Kaskadensequenz), endet der Phasenwechsel sofort und ohne weiteren Ausgang:
  Die Reservierung wird freigegeben, und nach der Rückkehr entscheidet die
  Regelung neu, ohne die alte Phasenentscheidung.
* **Phasenbeharrung 3p→1p:** Der Regelkern steigt nach 60 Sekunden
  Unterdeckung ab. Nach einem bestätigten Phasenwechsel gilt eine
  feste Phasensperre von 480 Sekunden. Beide Zeiten sind nicht konfigurierbar.
* **Hochschaltung 1p→3p:** Der zugeteilte Leistungsanteil muss den
  dreiphasigen Mindeststrom über 60 Sekunden decken. Fahrzeug, Wallbox,
  Hausanschluss und Phasenfreigabe müssen den Wechsel erlauben.
  Als Budget zählt die für genau diesen Ladepunkt zugeteilte Leistung; sie
  enthält die laufende Ladeleistung bereits und wird nicht zusätzlich addiert.
  Ein Export-Wh-Konto, Referenzstrom oder zusätzlicher Leistungspuffer ist dafür nicht erforderlich.
  Auch ein 16-A-Ladepunkt kann bei ausreichendem gemeinsam zugeteiltem Anteil auf drei Phasen wechseln; maßgeblich ist die Deckung des dreiphasigen Mindeststroms.
* **Recovery vor neuem Budget:** Eine mögliche ältere Ausgangsgeneration wird
  vor einem neuen Storage-Grant und vor jeder Supersession ausgewertet. Ein
  gestrandeter 0-A-Intent darf nur anhand seines eigenen Intent-/ACK-Paars und
  eines frischen, zeitlich nachfolgenden 0-A-/0-W-Gerätereadbacks geschlossen
  werden. Dieser Recoverypfad sendet keinen neuen Hardwarebefehl. Mehrdeutige
  oder fremde Generationen bleiben gesperrt.
* **Phasen für das Budget:** Eine fehlende oder gesperrte Umschaltfreigabe
  bedeutet nicht, dass einphasig geladen wird. Strom und Mindestleistung
  werden mit der belegten Phasenzahl berechnet; ohne passende Evidenz bleibt
  die Berechnung konservativ. Drei Phasen benötigen bei 6 A und nominell
  230 V etwa 4,14 kW, nicht 1,38 kW. Ein bekannter einphasiger Fahrzeuglader
  oder eine bestätigte einphasige Last wird weiterhin einphasig behandelt.
  Zwei tatsächlich genutzte Phasen werden nicht auf eine Phase reduziert.
  Ein Auftrag, die Phasen unverändert zu lassen, löst keine Umschaltung aus.
* **Einphasig hinterlegte Fahrzeuge:** Ist für den Ladepunkt ein Fahrzeug mit
  einer Phase hinterlegt, schaltet E3DC-Control die Phasen der openWB Pro
  nicht um. Das Fahrzeug nutzt ohnehin nur eine Phase; ein Wechsel änderte
  seine Ladeleistung nicht, unterbräche aber die Verhandlung mit dem Fahrzeug
  und sperrte den nächsten Wechsel für 480 s. Die Box behält ihre Einstellung
  (eine oder drei Phasen). Mindestleistung und Budget richten sich nach dem
  Fahrzeug (6 A × 230 V = 1,38 kW), auch wenn die Box auf drei Phasen steht.
  Der einphasige Stromdeckel greift nach den gemessenen aktiven Phasen, also
  auch an einer Box im 3p-Modus. Ein einphasiges Fahrzeug an einem 3p-Ziel
  gilt nicht als laufender Phasenwechsel. Misst die Box dagegen drei aktive
  Phasen, etwa bei einem falsch hinterlegten Profil, gelten nach zwei
  Messungen für den Rest der Stecksession drei Phasen für Mindestleistung,
  Budget und Stromdeckel; reicht das Budget dafür nicht, endet die Ladung
  nach den Nullbudget-Regeln des Startfensters. Das Fahrzeugprofil sollte
  deshalb die tatsächliche Phasenzahl tragen.
* **Kein Weckimpuls beim Start:** Der Regelkern bietet den Strom an und hält
  das Angebot. Er sendet beim Start keine CP-Unterbrechung und wiederholt das
  Angebot nicht. Nimmt das Fahrzeug nicht an, nennt der Entscheidungssatz den
  fehlenden Ladebeginn; ein volles Fahrzeug oder ein eigener Ladeplan sehen
  genauso aus. Die Einstellungen `openwb_pro_automatic_start_cp_enable`,
  `openwb_pro_start_cp_grace_s`, `openwb_pro_start_wakeup_delay_s`,
  `openwb_pro_start_retry_cycle_s` und `wb_openwb_start_cp_retries` bleiben
  gespeichert, wirken aber nicht und stehen nicht mehr im Config-Editor. Die kurze CP-Unterbrechung gehört
  nur zur Gerätesequenz des Phasenwechsels.
* **Neustart der openWB Pro:** Startet die openWB Pro selbst neu, etwa nach
  einem Stromausfall oder einem manuellen Neustart, gilt bis zur ersten
  erfolgreichen Abfrage durch das EMS allein die Einstellung der Wallbox. Je
  nach Konfiguration beginnt sie sofort mit ihrem eigenen Ladestrom; im
  Werkszustand lädt sie laut Hersteller mit maximaler Leistung. Mit aktivem
  Heartbeat pausiert sie dagegen, bis sie wieder regelmäßig abgefragt wird.
  Das EMS sendet in dieser Zeit keine Befehle. Sobald es den Status wieder
  liest, übernimmt es eine laufende Ladung und regelt sie auf das aktuelle
  Budget. Kurzer Netzbezug oder Akkuentladung direkt nach einem Neustart der
  Wallbox geht deshalb auf die Wallbox zurück, nicht auf die Regelung. Die
  Absenkung auf das Budget (ab 6 A) folgt mit dem ersten frischen Status, auch
  während des Startfensters.

#### Phasenwechsel: Anteil, Freigabe und Wiederanlauf

Die Regelung wählt die Phasen aller Ladepunkte gemeinsam. Je Netzphase darf
die Summe der Wallboxströme höchstens Hausanschluss minus Wallbox-Reserve
betragen: 50 A mit 10 A Reserve ergeben 40 A. Die Hauslast wird zusätzlich
am Netzpunkt berücksichtigt: Die gemessenen Boxleistungen werden abgezogen,
die verbleibende Hauslast geht ohne Zuschlag ein. Für den Hausanschluss zählen ausschließlich die drei frischen, gültigen Phasenwerte des E3DC-Leistungsmessers. Darin sind Haus, Akku, Wärmepumpe und Wallboxen bereits enthalten. Die eigenen gemessenen Wallboxanteile werden genau einmal abgezogen; eine Leistungsfaktor-Marge gibt es nicht. Die Reserve begrenzt nur die Wallboxsumme: Der Rahmen ist der kleinere Wert aus Anschluss minus Reserve minus unbekannten Boxanteilen und Anschluss minus positiver gehaltener Hauslast. Die eingetragene Netzphase gilt wie eingetragen; eine abweichende Messung erscheint als Hinweis. Netzwert und Phasensumme werden für diesen Rahmen nicht gegeneinander geprüft.

Bei gleichzeitigem Akku-Netzladen und Fahrzeugladen hat der Hausspeicher Vorrang. Der Speicher bemisst seinen Netzladerahmen ohne die Fahrzeuge: Aus den Phasenwerten werden die gemessene Akkuleistung und die frisch gemessenen, selbst geregelten Fahrzeuganteile jeweils einmal gelöst, und die höchste verbleibende Phase bestimmt die Akkugrenze. Die Wallboxen erhalten keinen Anteil des Akkuauftrags vorgehalten. Sie regeln auf die tatsächlich gemessene Phasenlast, in der die gerade fließende Akkuleistung enthalten ist, und nutzen den Rest des Anschlussrahmens. Steigt die Akkuleistung, wächst die gemessene Last, und die Wallboxen senken im nächsten Regeltakt ab; die Absenkung zielt auf volle Ampere unter dem Rahmen. Lädt der Akku weniger als beauftragt, bleibt der freie Rahmen für die Fahrzeuge nutzbar. Fehlt eine Einzelmessung, bleibt der betreffende Verbraucher im Gesamtwert enthalten.

Die Wallbox-Karte unterscheidet bei einer Stromabsenkung zwei Ursachen:

- **Hausanschluss:** „Lädt, begrenzt durch den Hausanschluss“. Der gemessene Phasenrahmen verlangt eine Absenkung. Lädt der Akku dabei gemessen mit mindestens 300 W, steht darunter „Der Akku lädt mit Vorrang aus dem Netz“. Ein elektrischer Stopp am Rahmen bleibt immer ein Schutzstopp am Hausanschluss; die Karte zeigt dann „Angehalten: Hausanschluss ausgelastet“.
- **Begrenzung:** „Lädt mit der höchsten erlaubten Leistung“. Die Grenze von Wallbox, Kabel oder Fahrzeugprofil bestimmt den Sollstrom; dies ist kein Schutzstopp.

Im Log stehen die gehaltene Hauslast je Phase (einschließlich des tatsächlich fließenden Akkustroms) und die gemessene Akkuleistung. Bei fehlendem Ursachennachweis steht „Lädt, die Leistung ist gerade begrenzt“.

Ohne gültige Phasenwerte warten neue Starts, Sofortladen, Fortsetzen und Phasenwechsel. Eine laufende Ladung nutzt während der vorhandenen Datenfrist den letzten gemessenen Hauswert unverändert und hält sofort Mindeststrom; nach 60 Sekunden endet sie. Nach dem Nullsetzen einer Phasenfolge bleibt die Box ohne gültige Phasenwerte auf 0 A. Elektrische Grenzen und Nutzerstopps wirken weiterhin sofort. Falsche, aber frische und gültige Zählerwerte oder eine falsch eingetragene Netzphase können zu einer dauerhaften Überschreitung führen. Ein fremder Lastsprung in der Datenlücke bleibt bis zum Fristende unbemerkt.

Meldet eine Wallbox keine Phasenströme, rechnet E3DC-Control ihren Strom aus der gemessenen Wirkleistung je Phase bei 230 V. Derselbe Wert gilt bei der Verteilung des Zielstroms, damit der verfügbare Raum beim Start gleich bleibt.

Vom gemeinsamen Hausanschluss belegt jede Box, was sie gerade misst. Ein
gesendeter Start oder eine gesendete Erhöhung zählt mit dem gesendeten Strom,
bis die Box ihn quittiert (Messung näher am neuen Wert, spätestens nach
30 Sekunden); eine Absenkung zählt erst, wenn die Messung gesunken ist. Ein
Angebot, das ein Auto nicht nimmt, belegt nichts. Erhöht wird nur im so
gemessenen Rahmen und höchstens bis zum kleinsten Rahmen der letzten zwei
Minuten, damit eine schwankende Last im Haus oder ein Akku, der seine
Netzladeleistung nachführt, den Sollstrom nicht pendeln lässt; ein kurzer
Lastsprung erlaubt die Anhebung also erst nach zwei Minuten Luft. Abgesenkt wird
sofort, auf volle Ampere unter dem Rahmen. Ein stehender
Sollstrom bleibt bis zur gemeinsamen Zuteilung; so sinkt bei einer
Überschreitung die nachrangige Box.

Steigt eine andere Last im Haus sprunghaft, zieht ein ruhendes Auto wieder oder
wird eine weitere Box angesteckt, wird der Rahmen kleiner, und E3DC-Control
senkt die Wallboxen im nächsten Regeltakt ab. Reicht der gemessene Rahmen einer
laufenden Box nicht einmal für ihren Mindeststrom, sinkt sie auf den
Mindeststrom statt zu stoppen. Eine dabei verbleibende Überschreitung am
Hausanschluss bis 30 Sekunden und bis zum 1,3-fachen Anschlussstrom je Phase ist
getragen; dauert sie länger oder liegt sie höher, stoppt der Phasenschutz die
Box auf dem Mindeststrom wie bisher. Ohne gültige Phasenwerte, bei ungültigen
Budget- oder Boxdaten und bei einem Ausfall der Aufteilung auf die Boxen
stoppt er sofort.

Verändert eine Einstellung an der Wallbox selbst das bestätigte Stromangebot,
stellt E3DC-Control seine weiterhin freigegebene Vorgabe wieder her. Eine
dadurch verursachte Überschreitung trägt E3DC-Control bis zur Rückstellung ohne
Stopp. Die native E3DC-Wallbox erhält die Vorgabe über den Heartbeat, openWB Pro
und go-e über den Stromauftrag des Regelkerns. Bei verzögerter Gerätewirkung
wartet E3DC-Control bei derselben Sollstromabweichung die vorhandene
Quittungsfrist von 30 Sekunden ab. Eine neue bestätigte Abweichung kann eine
weitere Rückgabe auslösen. Im Modus „Beobachten“ sendet E3DC-Control keine Vorgabe.

Je Phase gilt:
`Haus = (Netzwirkleistung − eigene Boxwirkleistung) / 230 V` und
`Rahmen = min(Hausanschluss − Reserve − U, Hausanschluss − max(0, Haus))`.
`U` ist der Hardwarehöchststrom veralteter Boxen, deren Leistung im Hauswert
bleibt. Bis zur Stromquittung bleibt der höhere Hauswert erhalten.
Ist die Netzphase einer ein- oder zweiphasig ladenden Wallbox nicht
eingetragen, belegt E3DC-Control ihren Strom auf allen möglichen Phasen.
Sobald eine Phase die Grenze erreicht, wird die Box abgesenkt. Mit
eingetragener Netzphase wird nur die Wallbox auf der betroffenen Phase
abgesenkt; mit eigener Phasenstrommessung werden Sicherung und Hausanschluss voll genutzt.
Auf dem Dashboard und auf der Seite „Wallbox“
erscheint bei fehlender Netzphase ein Hinweis mit dem Feldnamen im
Config-Editor. Der Hinweis verschwindet, sobald die Zuordnung eingetragen
ist oder die Box nicht mehr ein- oder zweiphasig lädt.
Ein neues Aufstiegsziel muss 60 Sekunden, ein Abstiegsziel 60 Sekunden
bestehen; nach einem Wechsel gelten mindestens 480 Sekunden Sperre.
Laden zwei Boxen einphasig auf derselben oder einer unbekannten Netzphase,
teilen sie deren Leistung entsprechend dem eingestellten Vorrang. Bei
bekannter gleicher Netzphase beschreibt die Meldung diese Aufteilung.


Die gemeinsame Wahl bewertet die energetisch und elektrisch nutzbaren Anteile aller Ladepunkte.
Auch eine auf 16 A begrenzte Wallbox kann bei ausreichendem dreiphasigem
Anteil aufsteigen. Der elektrische Zuteiler reserviert die
betroffenen Netzphasen. Die bestehende Freigabe des Speicherreglers und die
Hardware-Sequenz bleiben erforderlich: Strom auf 0 A, bestätigtes Phasenziel,
Wiederanlauf auf der bestätigten Zielphase. Ein nicht ausführbarer oder
unbestätigter Auftrag gibt keinen Strom frei.

Die openWB Pro erhält ausschließlich die bestehenden Befehle über
`connect.php`. Die CP-Unterbrechung bleibt Teil der Gerätesequenz. Nach einem
bestätigten Wechsel sperrt die vorhandene Hardwarefrist von mindestens
480 Sekunden einen weiteren Wechsel; sie ist keine zusätzliche Wartefrist
für das bestätigte Fortsetzen auf derselben Phase. Fahrzeug- und
Gerätefähigkeiten begrenzen die zulässigen Ziele.

#### Start und Fahrzeugbereitschaft

Nach 60 Sekunden ausreichendem, gültigem PV-Anteil folgt genau ein
Startangebot. Eine freigegebene Netzquelle startet ohne diese Wartezeit. Ein eigener Ladeplan oder Standby des Fahrzeugs erzeugt keine
wiederholten Startbefehle. Spätestens 30 Sekunden danach nennt der
Entscheidungssatz den fehlenden Ladebeginn. Beginnt das Fahrzeug später
selbst zu laden, wird dieselbe Sitzung übernommen. Bei fortgesetzter
Unterdeckung gilt der Sitzungsautomat mit autorisierter kurzer Stützung,
drei Minuten Unterdeckung und mindestens fünf Minuten Ladezeit. Nach einem
regulären Stopp benötigt ein neuer Start erneut 60 Sekunden ausreichenden Anteil. Harte Schranken
wirken sofort; ein Ladefenster endet im ersten folgenden Zyklus mit 0 W.
Ein zusätzlicher Anhebungsvorlauf, ein Export-Wh-Konto und ein wiederholtes
Wecken gehören nicht zu diesem Ablauf.

#### Verhalten nach dem Abstecken

„Sicherheitsvariante“ (`safe`, Standard) setzt beim ersten frischen,
widerspruchsfreien Absteckbeleg 0 A. Beim Anstecken beginnt die Ladung erst nach einer Freigabe.

„Schneller Start“ (`fast_start`) hält 6 A bereit, solange der gewählte Modus
gerade einen Start erlaubt: Netzladen ist freigegeben oder das verbleibende
Budget nach den zugeteilten Fahrzeugen trägt den Mindeststrom seit 60 Sekunden.
Der Hausanschluss muss auf jeder benötigten Phase ausreichend Raum bieten;
Messdaten und Reservefreigabe müssen gültig sein. Sonst gilt 0 A. Das Angebot
kann über den Tag wechseln. Bei Budgetunterdeckung wird es nach den vorhandenen
180 Sekunden zurückgenommen; Datenfehler, Hausanschlussgrenze, Aus, Pause,
Sperre nehmen eine Freigabe sofort zurück; an der Reserve endet nur eine
Freigabe aus PV- oder Akkuquellen. Im Beobachtungsmodus
erfolgt keine aktive Freigabe.

Die Regelung setzt das elektrische Ziel schon beim ersten frischen,
widerspruchsfreien Absteckbeleg über den bestehenden Befehlsweg mit Rückmeldung.
Die längere Bestätigung des Sitzungsendes bleibt davon unabhängig.
Das quittierte elektrische Angebot beendet die vorherige Ladeepisode.
Beim Wiederanstecken ohne positives Angebot gilt die normale neue
Startqualifizierung, statt die alte Ladung fortzusetzen. Bis zum
ersten frischen Frame kann ein sofort wieder angestecktes Fahrzeug noch den
alten Sollstrom sehen. Eine bereits laufende Ladung übernimmt der Kern im
nächsten Takt und begrenzt sie auf den gültigen Rahmen.
Not-Aus, Pause und Ladepunktsperre nehmen ein stehendes positives Angebot
sofort zurück; eine frühere Nullquittung gilt nach einem positiven Ausgang
nicht mehr. Das Angebot belegt elektrischen Raum gemeinsam mit den neuen
Fahrstromzielen desselben Takts. Es erhält keinen Energieanteil.
An der Notstromreserve ist die Akkuentladung gesperrt (durch den Speicherregler, bei leerem Reservefeld und lesbarer Gerätereserve durch den E3DC selbst). Netzladen im freigegebenen Netzfenster und Netzangebote laufen weiter aus dem Netz; die Akkustützung der Wallbox endet an der Reserve.
Ein unverändertes, zurückgemeldetes Ziel erzeugt
keinen weiteren Strombefehl. Eine abweichende Rückmeldung wird frühestens nach
20 Sekunden erneut geprüft; je Box und Zyklus gibt es höchstens einen Befehl.
Es gibt dabei keine Phasenbefehle und keine CP-Unterbrechung.

Liegt beim Anstecken das 6-A-Angebot an, wird die laufende Ladung im folgenden
Takt übernommen: „Schneller Start nach dem Anstecken“. Eine zweite
Startqualifizierung entfällt. Bei 0 A gilt der normale Startpfad.
Der Schlüssel `wb<n>_openwb_pro_unplug_offer` bleibt erhalten. Fehlende oder
ungültige Werte bedeuten `safe`. Nach einem Dienstneustart wird zuerst die
Rückmeldung der Box geprüft.

- Diagnose: `wb_details[].openwb_pro_unplug_offer` mit `mode`, `target_amp`,
  `stage`, `sends`, `sent`, `confirmed`, `reported_amp` und `reason`.

#### Einphasiger Stromdeckel aus Netzphasenmessung

Ohne phasenaufgelöste Strommessung am Netzpunkt bleibt einphasiges Laden an
einer openWB Pro fest auf 20 A gedeckelt. Freigegebene Messbasis für einen
höheren Deckel ist der Bezugsstrom je Netzphase aus dem Netzzähler des E3DC (Wurzelzähler):
Wirkleistung je Phase (`grid_p1..3`, nur Bezug, Einspeisung zählt nie als
Spielraum) geteilt durch die vom Wechselrichter gemessene Phasenspannung
(`ac0..2_v`, plausibel 180–260 V und jünger als 10 s, sonst 230 V) plus der
von der openWB Pro gemessene Wallbox-Strom.

* **Gemeinsamer Phasenrahmen:** Vom Netzpunktwert wird zuerst die gemessene
  Wirkleistung aller frischen Boxen abgezogen; die verbleibende Hauslast geht
  ohne Zuschlag ein. Der Pro-Deckel liest denselben Rest und zieht die
  gemessenen Ströme der frischen anderen Boxen ab, bis zur Quittung eines Starts
  oder einer Erhöhung deren gesendeten Strom. Unbekannte Phasenlagen belegen alle
  möglichen Phasen. Veraltete Boxen bleiben konservativ mit ihrem
  Hardwaremaximum im Rahmen berücksichtigt.
* **Harte Schranken:** Nutzergrenze `wb<n>_openwb_pro_1p_max_amp`,
  Wallboxgrenze und physischer Phasenrest. Die gemeinsame Boxsumme bleibt
  außerdem unter Hausabsicherung minus Reserve. Ganze Ampere, unter 6 A
  → 0 A (Wallbox pausiert, Grund `phase_headroom_exhausted`).
* **Schieflast-Wächter** (k = zugeordnete Netzphase, m = Bezug je Phase in A,
  I_wb = gemessener Wallbox-Strom): `cap_imb = max(20 A, I_wb + (grid_pcc_imbalance_max_a −
  (m_k − min_{j≠k} m_j)))` (Standard 20 A ≙ 4,6 kVA). Bewertet wird die
  Differenz der Bezugsströme am Netzpunkt, Einspeisung zählt als 0 A – nicht
  die vorzeichenbehaftete Differenz der Phasenleistungen. Ohne jeden Ausgleich
  (leerer Akku, keine PV) bleibt es bei 20 A. Entlädt oder speist das E3DC
  dagegen symmetrisch über alle drei Phasen, sinkt der Bezug der Ladephase,
  während die einspeisenden Nachbarphasen mit 0 A zählen: Der Deckel steigt
  dann nachts auf etwa 28–29 A und tagsüber je nach Einspeisung bis zur
  eingestellten Grenze. Mehr als 20 A entstehen auch, wenn beide
  Nachbarphasen mehr Bezug haben als die Ladephase ohne Wallbox-Strom
  (einphasige Verbraucher). Gleichmäßige dreiphasige Last (3p-Wallbox,
  Wärmepumpe) hebt den Deckel nicht an, solange die Ladephase Bezug hat;
  speisen die Nachbarphasen ein, kann sie ihn sogar senken. Wer einphasig
  strikt bei 20 A bleiben muss, lässt `wb<n>_openwb_pro_1p_max_amp` leer.
* **Fail-closed (20 A bzw. Nutzer-/Wallboxgrenze darunter):** Messbasis
  `wb_pcc_phase_basis = off`, fehlende/widersprüchliche Zuordnung, nur der
  PV-Ersatzrahmen ohne hinterlegte Hausabsicherung (`grid_limit_not_explicit`),
  ungültiges Limit/Reserve, ungültige oder
  über 10 s alte Netzphasen-Messung (`_ts`), ungültiger/über 10 s alter
  openWB-Status, kein Live-Snapshot im Zyklus (`pcc_measurement_basis_missing`),
  Ausnahme im Vertrag (`contract_exception`).
* **Rampe:** Anhebung +1 A je Regelschritt (`wb_stable_follow_hold_s`,
  mindestens 4 s) und nur bei Headroom ≥ 1,5 A; Absenkung sofort, danach
  dreifacher Nachlauf ohne Anhebung. Neue Stecksession, bestätigter
  Phasenwechsel und jeder Fail-closed-Zyklus starten wieder bei 20 A
  (20 → 32 A in rund 48–60 s).
* **Software-Nachweis der Zuordnung:** Die eingetragene Netzphase gilt wie eingetragen. Der Software-Nachweis und eine Abweichung zwischen Netzwert und Phasensumme liefern Hinweise; sie begrenzen den Strom nicht. E3DC-Control prüft
  `wb<n>_grid_phase` beim einphasigen Laden zur Diagnose. Aus Plateaus des
  Wallbox-Stroms (≥ 3 Stichproben über ≥ 10 s, Spannweite ≤ 0,5 A) prüft es
  statisch `P_load_k / (I_wb · U_k) ≥ 0,8` (ab 8 A) und an Stromsprüngen
  ≥ 3 A, ob die Laständerung `ΔP_j / (ΔI · U_j)` auf der zugeordneten Phase
  erscheint (0,6–1,4) und auf den anderen nicht (< 0,5). Ladestart/-stopp
  (Sprung ≥ 10 A) zählt doppelt. `verified` verlangt Statik ok und Sprünge
  mit Gewicht ≥ 2 (mehr als das Doppelte der Widersprüche); `unverified`
  entsteht nur aus Widersprüchen auf ein und derselben Fremdphase (Gewicht ≥ 2
  oder ein Widerspruch plus 60 s Statik-Fehlschlag mit Trägerphase) und
  bleibt bis zu einer Konfigurationsänderung bestehen (Hinweis auf Dashboard und Seite „Wallbox“:
  „Eingetragene Netzphase passt nicht zur Messung – Zuordnung prüfen“; den Strom begrenzt er nicht). Ein reiner
  Statik-Fehlschlag (z. B. externer AC-Zusatz-Wechselrichter auf der Phase)
  bleibt `pending`. Der Nachweis liegt in
  `data/wallbox_phase_mapping_state.json` (Schema
  `wallbox_phase_mapping_proof_v1`, höchstens fünf Sprünge, überlebt Neustart
  und neue Stecksession); Ändern von `wb<n>_grid_phase`/`_rotation` oder
  Löschen der Datei setzt ihn zurück. Die Phasenlast ist die signierte Bilanz
  `max(0, grid_p_j + ac_j_w)`, damit Einspeisung auf einer Fremdphase keinen
  falschen Nachweis liefert.
* **Geltung im 3p-Modus:** Der Deckel gilt für jeden 1p-Sollwert und
  zusätzlich, wenn der Treiber nur eine aktive Phase meldet (einphasiges
  Fahrzeug an einer Box im 3p-Modus). Drei gemessene und aktive Phasen heben
  ihn auf.
* **Energie-Phasenpolitik:** Der laufende Strom und die Phasenbewertung
  folgen dem zugeteilten Leistungsanteil und dem wirksamen Geräte- und
  Fahrzeugdeckel. Aufwärts gelten 60 Sekunden Deckung, abwärts 60 Sekunden
  Unterdeckung und nach einem Wechsel 480 Sekunden Phasensperre.
* **Gruppenverteiler:** Der Zuteilungs-Slot eines 1p-only-Fahrzeugs an einer
  openWB Pro ist höchstens der wirksame Deckel (20 A → 4,6 kW statt 7,36 kW);
  phasenfähige Fahrzeuge bleiben unverändert.
* **Diagnose:** `wb_details[].openwb_pro_one_phase_cap_contract` (Deckel,
  Rohdeckel, Grund, Bezugsvektor, Spannungen, Fremdlast, Headroom, Schieflast,
  Rampe, Frische, Zuordnung), `openwb_pro_phase_mapping_proof` (Zustand,
  Statik, Sprünge, Evidenz), `openwb_pro_one_phase_cap_ramp` und
  `phase_energy_policy.one_phase_max_source` in `ramdisk/wallbox_native.json`
  und `wallbox_decision_latest.json`; Dashboard-Kurzzeile je Slot, z. B.
  „1p 27 A · L3 bestätigt“ (während der Rampe „1p 26 A → 32 A · L3
  bestätigt“, am Schieflast-Wächter „1p 20 A · Schieflast · L3 bestätigt“,
  Zuordnung „wird geprüft“ oder rot „widerlegt“). Die Einzelheiten stehen im
  Tooltip der Zeile mit Messbasis, Spannung, Zuordnung und Schieflast.
  Hauslast und Wallbox-Reserve werden im gemeinsamen Phasenrahmen
  berücksichtigt; die Reserve wird nicht zusätzlich von der Hauslast abgezogen.
* **Konfiguration:** `wb_pcc_phase_basis` (Standard `e3dc_pm_active_power`,
  `off` = fest 20 A), `grid_pcc_imbalance_max_a` (10–32 A, Standard 20) im Config-Editor unter
  Wallbox → „Hausanschluss & gemeinsame Grenzen“ → „Einphasiger Deckel openWB
  Pro (Messbasis)“; Voraussetzung ist eine gültige Hausabsicherung aus dem E3DC
  oder eine ausdrückliche Nutzereingabe. Leere Phasenfelder
  `grid_max_amps_l<k>` / `grid_wallbox_reserve_amps_l<k>` (der Editor
  speichert sie als leeren Text) gelten wie beim Validator als nicht gesetzt
  – der Skalar gilt; nur ein nicht numerischer Eintrag sperrt den Deckel
  (`grid_contract_invalid`).

### openWB Software 2.x als Primary

Wenn die openWB Software selbst eine Pro, einen Satelliten oder eine
Fremdwallbox als Primary regelt, bleibt openWB der Energiemanager. E3DC-Control
liest Leistung und Status, bereinigt den Hausverbrauch und kann mit bewusst
aktiviertem `openWB Primary` nur den openWB-eigenen Modus wechseln:

```text
Moduswechsel / eigener Auftrag beendet / Fremdpause aufgehoben -> set_chargemode=pv
Aktiver Eingriff -> chargecurrent=<Ampere>, set_chargemode=instant
Schutz/Stop      -> set_chargemode=stop
```

In den PV-Modi setzt E3DC-Control PV genau einmal beim bewussten Moduswechsel,
bei der Rücknahme eines eigenen Stopp-/Sofortauftrags oder nach aufgehobener
importierter Fremdpause, auch nach Abstecken und Wiederanstecken. Während
Pause, Not-Aus oder Ladepunktsperre erfolgt keine PV-Rückgabe. Eine Nutzerwahl
an der openWB ohne solche Aktion bleibt bestehen. Der Speicher hält seinen Kurvenrahmen; seine
Entladegrenze schützt in `PV-Kurve ruhig` Haus und Wärmepumpe und gibt in
`PV + Akku` oberhalb von `wbminsoc` Akkustützung frei. Die Ladepriorität
**Speicher** auf der openWB berücksichtigt die Ladekurve. Akkustrom für das
Auto muss die openWB selbst erlauben, da sie Speicherentladung vom Überschuss
abzieht. Für volle Stromregelung durch E3DC-Control ist die openWB Software
als **Secondary** einzurichten.

Dieser Pfad ist ein Opt-in und kein automatischer Default. Besonders bei einer
extern eingebundenen openWB Pro ist er nicht als Pro-Fernsteuerung gedacht. Wenn
E3DC-Control die Pro wirklich führen soll, die Pro direkt als
`openWB Pro (connect.php)` konfigurieren.

Die openWB-Karte zeigt den von openWB gemeldeten Lademodus und ihre
Statusmeldung mit dem Alter seit dem letzten Lesen. Fehlende Statusmeldungen
bleiben leer. Steht E3DC-Control auf „PV-Kurve ruhig“ oder „PV + Akku bis Untergrenze“
und meldet die openWB „Sofort“ oder „Stop“, zeigt die Karte beide Modi nebeneinander.
Aus der Rückmeldung lässt sich nicht ableiten, wer den Modus gewählt hat:
Auch E3DC-Control kann im Primary-Betrieb „Stop“ oder „Sofort“ setzen.
Bei ausgefallener Statusabfrage bleibt der gemeldete Lademodus unbekannt.
Die Anzeige ist keine zusätzliche Ladefreigabe und sendet keine Befehle.

Unter „Ladepriorität und openWB-Details“ stehen die gelesene Ladepriorität,
Softwareversion und Abschaltverzögerung, soweit verfügbar. Die Empfangszeit der
Ladepriorität ist kein Änderungszeitpunkt: Nach einer Verbindung kann ein
gespeicherter Stand erneut geliefert werden. Unbekannte Werte werden nicht geschätzt.

Als Primary mit Ladepriorität „Fahrzeuge“ zählt die openWB auch die Leistung,
mit der der Hausakku lädt, als Überschuss für das Auto. In „PV-Kurve ruhig“ und
„PV + Akku bis Untergrenze“ erscheint deshalb ein beratender Hinweis: Die Ladekurve des Akkus
kann so nicht gehalten werden. Empfehlung: In den Einstellungen der openWB die
Ladepriorität „Speicher“ wählen. Bei „Nach SoC des Speichers“ weist die Karte auf
die eigenen SoC-Schwellen der openWB hin. Bei unbekannter Ladepriorität gibt es
keine Warnung. E3DC-Control liest diese Einstellung ausschließlich und schreibt
sie niemals; die Hinweise sperren nichts und ändern die Regelung nicht.

Bei belegter Primary-Rolle und „PV-Kurve ruhig“ ergänzt die Karte einen Hinweis,
wenn die openWB „Nach SoC des Speichers“ sowie eine aktivierte Fahrzeugentladung
mit positiver Leistung meldet. Die obere SoC-Schwelle eröffnet die Entladung;
nach Erreichen dieser Schwelle kann sie bis zur unteren SoC-Schwelle gelten.
Die Karte nennt beide Schwellen und die konfigurierte Leistung, keine gemessene
Entladung. Empfehlung: Ladepriorität „Speicher“. Bei gewünschter Akkustützung
kommt „PV + Akku bis Untergrenze“ infrage; Untergrenze und Schutzgrenzen gelten weiter.

Meldet das aktuell gebundene Ladeprofil „Sofort“ oder „Zielladen“, erscheint bei
einer frisch beobachteten, stabilen Ansteckepisode einmal ein Hinweis auf die
selbstständige Ladung der Primary-openWB. E3DC-Control stellt beim bewussten
Moduswechsel, bei der Rücknahme eigener Stopp- bzw. Sofortaufträge oder nach
aufgehobener importierter Fremdpause auf PV um, auch nach Abstecken und Wiederanstecken.
Reload und Reconnect erzeugen keine neue Episode. Beim Dienststart mit bereits
gestecktem Fahrzeug wird kein Anstecken angenommen. „Aus“, fehlende Daten,
Profil-/Fahrzeugwechsel und veraltete Daten entfernen den Hinweis.

Die Hinweise stehen auch unter „Ladepriorität und openWB-Details“. Der Profilhinweis
wird beim Reload gemeinsam mit dem Warnkasten unterdrückt; das Ladeprofil kann dort
weiterhin neutral als Zustand erscheinen.

Messwerte müssen jünger als 30 Sekunden sein. Einstellungen und Fahrzeugzuordnung
zählen als aktueller Stand, wenn sie innerhalb der ununterbrochenen MQTT-Sitzung
empfangen wurden und vollständig sowie widerspruchsfrei sind. Gespeicherte
Wiederzustellungen zählen ebenfalls; ein Sitzungsabbruch verwirft den Stand bis zur
Wiederzustellung. Zusätzlich muss ein vom openWB-Regelkern nach jeder Berechnung
erzeugter Wert jünger als 30 Sekunden sein. Die Erreichbarkeit des Brokers allein
genügt nicht. Beim Anstecken zählt auch der bereits davor empfangene aktuelle Stand.
Neuanstecken desselben Fahrzeugs mit unverändertem Profil beginnt eine neue Episode.
Ältere openWB-Versionen ohne die benannten Themen liefern keinen solchen Hinweis.

### Zielladen der openWB in der Prognose (experimentell)

Mit dem Schalter „Zielladen der openWB in der Prognose zeigen (experimentell)“
(`wb_openwb_plan_forecast_enable`, Standard aus) im Config-Editor unter
„Peripherie › Verbraucher › Wallbox › Wallbox: Geräte und Betriebsart“, Block
„openWB Software 2.x Rolle“, zeigt die Prognose einen
an der openWB eingestellten Zielladen-Plan als eigene Markierung, auf dem Desktop
und mobil:

* Die Markierung reicht von jetzt bis zum nächsten Zieltermin. Der Text lautet
  etwa „Auto: Zielladen bis 08:59 auf 100 % (nach Strompreis)“, bei einer
  Mengenvorgabe „… auf 30 kWh“. Liegt der Termin mehr als einen Tag entfernt,
  steht der Wochentag davor. Sind mehrere Pläne aktiv, nennt der Text die Zahl
  („1 von 2 Plänen“).
* Quelle ist allein die Ladevorlage am Ladepunkt der openWB
  (`openWB/chargepoint/<Ladepunkt>/set/charge_template`), nicht die gespeicherte
  Fahrzeugvorlage; bei einer vorübergehend geänderten Vorlage weichen beide ab.
  Meldet die openWB einen aktuellen Plan, gilt er, sonst der aktive Plan mit dem
  nächsten Termin. Den Termin rechnet E3DC-Control aus Uhrzeit und Wiederholung
  (täglich, wöchentlich, einmalig) in deutscher Ortszeit.
* Gezeigt wird nur, wenn die openWB Zielladen als Lademodus meldet, das Auto
  angesteckt ist und die MQTT-Verbindung besteht. Fehlt eine Angabe, ist der Plan
  unvollständig oder älter als 30 Sekunden, erscheint keine Markierung.
* Gezeigt wird nur der Plan, nicht die einzelnen Ladezeiten: Wann die openWB
  innerhalb des Zeitraums lädt, zeigt sie in ihrer Statusmeldung. Speicherplan,
  Hauslast, Netzladen und Wallbox-Regelung bleiben unverändert, E3DC-Control
  sendet dafür keine Befehle. Plannamen und Fahrzeugdaten werden nicht übernommen.
* Das Diagnosepaket enthält den gelesenen Plan mit Grund im openWB-Status
  (`openwb_scheduled_plan`, `openwb_scheduled_plan_valid`,
  `openwb_scheduled_plan_reason`), auch bei ausgeschaltetem Schalter.

Kurze Testanleitung: Schalter einschalten und speichern. An der openWB Zielladen
wählen, einen Plan aktivieren und das Auto anstecken. Die Prognose zeigt nach
spätestens einer Minute die Markierung mit Zielzeit und Ziel. Nach dem Abstecken
oder dem Wechsel in einen anderen Lademodus verschwindet sie mit der nächsten
Aktualisierung. Für eine Rückmeldung das Diagnosepaket „Wallbox“ anhängen.

### openWB Software 2.x als Secondary

Für openWB Software 2.x im Secondary-Betrieb gilt der offizielle Secondary-Pfad.
Die Modbus-Dokumentation nennt Port `1502`, Slave-ID `1`, `10171` für den
LP1-Sollstrom und `10190` für den Heartbeat:

```text
openWB/set/internal_chargepoint/global_data
openWB/set/internal_chargepoint/<duo_num>/data/set_current
```

Der Heartbeat muss zyklisch geschrieben werden; nach mehr als 80 s ohne Heartbeat
setzt openWB den Sollstrom auf 0 A und stoppt die Ladung.
`duo_num` ist die lokale Nummer des internen Ladepunkts, nicht zwingend die
sichtbare `chargepoint/<id>`-Nummer im openWB-Primary-System.

Quellen zur Einordnung:

- evcc dokumentiert openWB Software 2.x mit `Steuerungsmodus: secondary` und
  `Steuerung über Modbus als secondary: An`:
  <https://docs.evcc.io/docs/devices/chargers>
- openWB beschreibt `primary` als steuerndes System und `secondary` als
  gesteuertes System:
  <https://wiki.openwb.de/doku.php?id=openwb%3Avc%3A2.1.9%3Asoftware%3Aeinstell-konfig%3Aeinstellungen%3Aallgemein>
- Die openWB simpleAPI dokumentiert Lademodus-Setzen (`instant`, `pv`, `eco`,
  `stop`, `target`) und Sofortladestrom:
  <https://wiki.openwb.de/doku.php?id=openwb%3Avc%3A2.2.0%3Asimpleapi>
- Die openWB-Modbus-Rev2.0-Dokumentation nennt Sollstrom, Phasen, Heartbeat und
  Port `1502`:
  <https://openwb.de/main/wp-content/uploads/2023/10/ModbusTCP-openWB-series2-Pro-1.pdf>

Direkte evcc/openWB-Messwerte können zusätzlich über den MQTT-Hub eingetragen
werden:

```ini
wb_ip = 192.0.2.126:1883
wb_topic = evcc/loadpoints/1/chargePower
```

## go-e

Die go-e Wallbox wird direkt über die HTTP-API v2 gelesen und gesteuert:

```text
http://<ip>/api/status
```

In der go-e App muss **HTTP-API (v2) erlaubt** sein.

## Hausverbrauch und Statistik

Externe Wallboxleistung wird vom reinen Hausverbrauch abgezogen. Dadurch landen
evcc/openWB/go-e-Leistungen nicht doppelt als Hausverbrauch und Wallboxverbrauch
in Dashboard, Historie und Planung. Bei zwei Wallboxen werden WB1 und WB2
getrennt ausgewiesen.

Die Anzeige des Hausverbrauchs verrechnet den E3DC-Hauswert nur mit einer
zeitgleichen Messung der Fremd-Wallbox: Die Wallboxleistung muss über den
ganzen E3DC-Messzyklus belegt gleich gewesen sein. Direkt nach einer
Leistungsänderung der Wallbox bleibt der letzte zeitgleich gebildete Wert
stehen (höchstens 60 Sekunden), statt einen Wert aus Messungen verschiedener
Zeitpunkte zu zeigen. Liefert die Wallbox keine gültige Messung mit
Zeitstempel, bleibt es bei der bisherigen Verrechnung. Die Regelung ist davon
nicht betroffen.

Die Hausbasis der Speicherregelung (Abzug externer Wallboxen, Rückfall bei
unbekanntem Typ oder ungültiger Messung) beschreibt
`doc/Speicher_Ladesteuerung_Ablauf.md`, Abschnitt „4. Verbraucherbudget“.

## Docker

Im Docker startet der Wallbox-Manager mit dem Container. Wenn
Wallbox-Funktionen nachträglich aktiviert oder deaktiviert werden, den Container
mit dem vorhandenen Image neu erstellen und vollständig prüfen:

```bash
cd "${E3DC_DOCKER_PATH:-$HOME/e3dc-docker}"
sudo python3 ./Installer/docker_compose_update.py \
  --compose-dir . --sudo --recreate-current
sudo docker compose logs --tail=80 e3dc-control
```

Für ein Image-Update wird derselbe Host-Helfer ohne `--recreate-current`
aufgerufen. Er zieht und bindet dann zuerst das neue Image.

## Troubleshooting

### Wallbox wird nicht angezeigt

Die UI blendet deaktivierte Wallboxen aus. Setze einen Wallbox-Typ, eine IP
oder ein direktes MQTT-Leistungstopic.

### evcc-Leistung kommt per MQTT, Dashboard zeigt aber 0 W

Prüfe, ob das Leistungs-Topic im Bereich **Wallbox-Leistung per MQTT** steht:

```text
wb_topic = evcc/loadpoints/1/chargePower
```

`chargePower` gehört nicht in `mqtt_hub_sub_soc_topic`.

### E3DC steht nach `Aus` noch auf 6 A

Beim bewussten Wechsel auf „Beobachten“ und beim Fortsetzen einer Pause in diesem Modus setzt E3DC-Control eine E3DC-Wallbox einmalig auf die gewählte Betriebsart und den eingestellten Maximalstrom, begrenzt auf Hausanschluss minus Reserve. Die gemeinsame Einstellung „Betriebsart für Beobachten wählen“ im Config-Editor bietet Sonnenmodus (Werkseinstellung) und Mischmodus. Ein fehlender oder unbekannter Wert bedeutet Sonnenmodus. Änderungen wirken erst beim nächsten bewussten Wechsel oder Fortsetzen, nicht während „Beobachten“. Der Rahmen ändert die Start-/Stoppfreigabe nicht. Ohne PV-Überschuss kann die Box im Sonnenmodus trotzdem aufhören zu laden. Im Mischmodus kann die Box je nach E3DC-Einstellung auch Netz und Hausakku nutzen; dies entspricht derselben Einstellung im E3DC-Portal. Danach regelt der E3DC selbst. Ein Neustart, ein kurzer Verbindungsverlust oder „kein Fahrzeug verbunden“ löst keine erneute Freigabe aus.

### Logzeilen im Wallbox-Manager lesen

| Meldung | Bedeutung | Handlung |
|---|---|---|
| `WB1 START: 0A -> 6A` / `Deckel: 6A -> 32A` | Freigabe gesendet, Stromdeckel gesetzt. | Keine; echtes Laden zeigt erst der Status „Lädt“ mit Leistung. |
| `Strombefehl wiederholt: 32A bei 0W` | Freigabe steht, das Fahrzeug nimmt keinen Strom an. | Fahrzeug schläft oder hat die Session beendet; E3DC kennt keinen CP-Interrupt über RSCP, meist hilft nur Neustecken. |
| `Netzladefenster beendet: Wallbox gestoppt` | Geplanter Slot vorbei, Stop-Toggle gesendet. | Keine. |
| `Netzladefenster beendet: Fahrzeug hat im Fenster nicht geladen …` | Freigabe stand, es wurde nie geladen; Freigabe auf Mindeststrom ohne Toggle zurückgenommen. | Keine; ein schlafendes Fahrzeug wird nicht angestoßen. |
| `Flankengate: stop_toggle_downgraded` | Stopp angefordert; ohne frischen freigegebenen Boxzustand bleibt die Flanke aus. | Zustand und Verbindung der Box prüfen. |
| `wb_pv_budget.json veraltet (Ns) – drossle WB auf 6A` | Storage Manager hat 15–45 s nichts geschrieben. | Storage-Manager-Journal prüfen, wenn es sich häuft. |
| `wb_pv_budget.json Timeout (Ns) – Ladung endet mit der Datenfrist` | Storage Manager > 45 s ohne Budgetdatei; eine laufende Ladung hält den Mindeststrom und endet rund 75 Sekunden nach dem letzten Budget (15 Sekunden bis zur Ungültigkeit plus 60-Sekunden-Datenfrist). | Storage Manager läuft nicht oder hängt; Dienst prüfen. |
| `wb_pv_budget.json Lesefehler überbrückt (…)` | Lesezugriff traf den atomaren Austausch; der letzte gültige Stand zählt weiter. | Keine; nur die Häufigkeit ist ein Hinweis auf stark ausgelastete SD-Karte/CPU. |
| `wb_pv_budget.json nicht lesbar und kein gültiger Vorstand` | Datei seit Prozessstart nie gültig gelesen. | Ramdisk und Storage Manager prüfen. |
| `Plan verbraucht` / `Ladeplanung auf 0 gesetzt` | Manueller Ladeplan ohne Wiederholung ist abgearbeitet. | Bei täglichem Bedarf „Täglich wiederholen“ einschalten. |

Der Eigenbefehl-Beleg bleibt auch über Ab- und Wiederanstecken erhalten,
höchstens sieben Tage und solange die openWB den eigenen Modus meldet.
Eine leere, beschädigte oder schemafremde Belegdatei wird mit Warnung in
Quarantäne verschoben. Ohne gültigen Beleg erfolgt kein Eingriff; andere
Ladepunkte werden dadurch nicht gesperrt. Die Rücknahme auf PV erfolgt
auch ohne Fahrzeug, aber niemals im Modus `Aus`. Bestätigtes PV oder eine fremde Moduswahl beendet den
Beleg; die persistente Datei wird nur bei Änderungen geschrieben.

Die Korridorrest- und Entladeschutzregeln stehen im Abschnitt „Abendziel bei
PV + Akku“ in [Ladekurve_Berechnung.md](Ladekurve_Berechnung.md).


## Startknopf und Wiederanlauf

Der Startknopf erhält den gewählten Lademodus und betrifft nur die
ausgewählte Wallbox. Bei „Nur beobachten“ entsteht kein Startbefehl. Ein
angenommener Start bestätigt die Anforderung; die Ladung beginnt erst mit
gültigen Messwerten, ausreichendem zugeteiltem Quellenanteil und den
Freigaben der Box. Eigene Ladeende- und Untergrenzenanker werden nur in
derselben Stecksession gelöst. Fremde oder geschützte Stopps bleiben erhalten.

Pause und Ladepunktsperre gelten auch dann weiter, wenn E3DC-Control die
Konfigurationsdatei gerade nicht lesen kann: Es gilt der letzte gültig gelesene
Stand, bis die Datei wieder lesbar geändert ist. Ein Formfehler in einer anderen
Einstellung hebt Pause und Ladepunktsperre ebenfalls nicht auf.

Ein PV- oder Akkustart benötigt 60 Sekunden ausreichenden, gültigen
Quellenanteil. Eine freigegebene Netzquelle startet ohne diese Wartezeit.
Führt die neue Speicherregelung (experimentell), braucht ein Start aus Sonne
mindestens das 1,1-Fache der Mindestladeleistung (liegt der Höchststrom der
Wallbox darunter, genügt ihre Höchstleistung); gestoppt wird weiter erst unter
dem einfachen.
Pause, Ladepunktsperre, Not-Aus, Hausanschluss,
Messwertgültigkeit und Wh-Konten gelten weiter. Ein reguläres Sitzungsende
folgt der Unterdeckungs- und Mindestladeregel; eine neue Ladung benötigt
danach erneut die Startqualifizierung. Eine zusätzliche Wartefrist aus der
früheren Kaskadensteuerung gibt es nicht. Der Startknopf verkürzt keine
laufende Halte- oder Gerätefrist: Die Startflanke bleibt mindestens
60 Sekunden und mindestens bis zum wirksamen Start-/Stop-Abstand des
Geräteprofils zuzüglich eines Regelzyklus verfügbar.

Die Oberfläche unterscheidet gespeicherte, angenommene und abgelehnte
Startanforderungen. Eine Ablehnung nennt ihren Grund und verbraucht die
Anforderung nicht. Eine noch ausstehende Prüfung wird als solche gemeldet.
Die Anforderung wird höchstens 60 Sekunden aufbewahrt. Das Dashboard
fragt während dieser Zeit begrenzt nach und zeigt das Ergebnis. Eine Annahme
bestätigt die Entsperrung, nicht bereits die physische Fahrzeugladung.
Das globale Abbruchflag der automatischen SoC-Planung bleibt beim Einzelstart
erhalten. Sofortladen wird für die jeweilige Wallbox über den Modus
„Sofort bis Preislimit“ gewählt; die andere Wallbox bleibt unverändert.
Die Konfigurationsvariablen `wbhour`, `wbvon` und `wbbis` bleiben
für die Ladeplanung verfügbar. Veraltete Direktsteuerungsformulare ändern
keine Einstellungen.

### Stromauflösung und Phasenfortsetzung

Das Geräteraster (`wb1_current_step_amp`, `wb2_current_step_amp`) bleibt bis zum
Befehl erhalten; alle elektrischen Deckel werden abwärts gerundet. Der Kern
setzt den Anteil mit 1-A-Totband direkt um. Nach einer Umschaltung wird dieselbe
Sitzung erst mit frischem Phasenreadback und bestehender Sequenz fortgesetzt.
Leases, Sessionbindung und Geräte-Cooldowns bleiben erhalten.

## Wallbox-Regelkern

Jeder konfigurierte, nicht deaktivierte Ladepunkt verwendet denselben
Regelkern. Die Betriebsart bleibt je Ladepunkt eingestellt; eine zusätzliche
Reglerauswahl gibt es nicht. Der Rückweg nach einem Update ist das Backup.

Der Speicher veröffentlicht das absolute Gruppenbudget in zwei Teilen:
`budget_pv_w` aus PV nach festen Lasten und seinem eigenen Ladeanspruch sowie
`budget_battery_w` als Rest von `budget_w`. Laufende Akkuladung und die eigene
Wallboxleistung werden davon nicht erneut abgezogen. Externe Wallboxen stecken
im Hauswert, native E3DC-Wallboxen haben einen eigenen Messpunkt.

Der Speicher-Ladeanspruch wird auch vor dem Wallboxstart und während einer
leistungsfreien Phasenumschaltung berücksichtigt. Er folgt dem tatsächlich
vorgesehenen Laderahmen einschließlich dessen Mindest- und Nullregeln;
oberhalb des Speicherziels ist er ohne weiteren Ladebedarf 0 W. Fehlende
Speicherdaten ergeben einen unbekannten PV-Teil mit Begründung. Erst wenn der
verbleibende PV-Anteil die Mindestleistung erreicht, kann eine PV-Box starten.
Ein echter Wechsel des Laderahmens darf den Strom über das bestehende
1-A-Totband nachführen; die eigene Wallboxlast erzeugt keinen neuen Anspruch.

Je Ladepunkt und Zyklus gilt eine Anteilsquelle: Netz bei ausdrücklicher
Netzfreigabe; Akku in „PV + Akku bis Untergrenze“, außerhalb des Netzfensters
in „Sofort bis Preislimit“ und im Abfahrtsfenster in „Akku bis Abfahrt“, jeweils
mit gültigem SoC, offener Untergrenze und Speicherautorisierung; sonst PV.
Netzboxen erhalten ihren zulässigen Höchststrom ohne Verbrauch des
Speicherbudgets. Akkuboxen teilen zuerst das Gesamtbudget; PV-Boxen bekommen
den PV-Rest nach diesen Anteilen. Innerhalb einer Quelle gilt die eingestellte
Verteilpriorität. Reicht der Anteil nur für eine bereits ladende Box, behält
die Vorrangbox, sonst die länger ladende Sitzung ihren Anteil. Ein Rest unter
der Mindestleistung geht an den nächsten geeigneten Ladepunkt.

Der elektrische Zuteiler prüft danach Geräte- und Fahrzeuggrenzen,
Phasenlage und Hausanschluss je Phase. Im 10-Sekunden-Takt folgt der Strom
direkt dem Anteil, abwärts auf das Geräteraster gerundet. Ein Totband von 1 A
verhindert Änderungen bei kleinen Budgetschwankungen; es gibt keine
Anhebungstreppe und keine zusätzliche Bestätigungszeit.

Ein PV-Start braucht 60 Sekunden ausreichenden Anteil. Eine freigegebene
Netzquelle startet ohne diese Wartezeit; gültige Daten, Hausanschluss,
Nutzer-Aus gelten weiterhin vorrangig; die Reserve begrenzt die Akkustützung. Kurze Unterdeckung führt
zum Mindeststrom, solange Stützung autorisiert ist: bei „PV-Kurve ruhig“ nur
aus dem Wolken-Kontingent, bei „Grundladung stabil“ nur solange die bestehende
Grundladungsbedingung gilt, bei Akkubetriebsarten nur oberhalb der Untergrenze.
Haltestützung erlaubt keinen Start aus fehlender Quelle. Ist das
Wolken-Kontingent aufgebraucht, entfällt die Akkustützung; Mindestladezeit und
Unterdeckungsprüfung können eine junge Ladung dennoch fortsetzen, dabei kann
Netzenergie anfallen. Notstromreserve und
elektrische Grenzen bleiben verbindlich. Nach drei Minuten
Unterdeckung und mindestens fünf Minuten Ladung endet die Sitzung regulär;
danach benötigt ein PV-Start erneut 60 Sekunden ausreichenden Anteil.
Eine freigegebene Netzquelle startet ohne diese Wartezeit. Diese Unterdeckungsregel gilt
auch ohne Stützungsfreigabe. Für alle Ladungen zählt die Mindestladezeit ab
der ersten gültigen Ladeprobe und läuft über kurze Fahrzeugpausen weiter.
Sitzungsende, quittierter Start oder Stopp und eine Fahrzeugruhe von mindestens
der wirksamen Mindestladezeit beenden diesen Anker. Nutzer-Aus und Schutzstopps
wirken sofort.

Die Netzbremse zählt nur unerlaubten Bezug: Netzpunkt minus frisch gemessene
Leistung der Netzboxen. Fehlt eine Messung oder ist sie älter als 15 Sekunden,
gilt der rohe Netzwert. Zwei Regeltakte über 300 W senken den Strom ab.
Solange eine Netzbox nach Start, Anhebung oder Phasenwechsel noch nicht
quittiert ist, zählt ihr Einschwingen für die anderen Boxen nicht als
Bezugstakt; nach eigenem Ausgang gilt dieselbe Quittungsregel. Netzboxen selbst
haben keine Netzbremse. Nach einer Korrektur
braucht eine erneute Anhebung 30 Sekunden Beruhigung unter 300 W.

Der Hausanschlussrahmen folgt den Phasenwerten des E3DC-Leistungsmessers und der beschriebenen gemeinsamen Verteilung. Eine frische Boxprobe nach dem Befehl quittiert den Ausgang, wenn ihr Phasenvektor näher am neuen als am zuletzt quittierten Stand liegt; nach 30 Sekunden genügt eine frische Meldung auch bei geringerer Fahrzeugaufnahme. Der gehaltene Hauswert steigt sofort. Er sinkt erst nach Quittung aller Boxen auf dieser Phase und mit einer Zählerprobe, die jünger ist als die quittierte Boxprobe. Während der Datenfrist bleibt er eingefroren. Ohne frische Einzelmessung bleibt die Box im Haus inklusive Verbraucher und belegt zusätzlich ihren Hardwarehöchststrom im konservativen Wallboxrahmen. Status und Entscheidungssatz zeigen Hauswert und Quittungsstände.

Bei einer einzelnen phasenschaltfähigen Box mit belegter dreiphasiger
Fahrzeugfähigkeit qualifizieren sich Phasenwahl und Start im Leerlauf gemeinsam
60 Sekunden lang gegen die Mindestleistung der Zielphase. Führt die neue
Speicherregelung, verlangt der Start deren 1,1-Faches; die Phasenwahl rechnet
weiter mit der einfachen Mindestleistung. Bei etwa 4,1 bis 4,6 kW Überschuss
wählt die Box deshalb drei Phasen und wartet mit dem Start, bis der Überschuss
steigt oder so weit sinkt, dass sie eine Phase wählt. Ein ausreichender
einphasiger Anteil kann so auch nach einem quittierten Stopp einphasig starten.
Nach der Gerätesequenz folgt keine zweite Startqualifizierung. Fällt das Budget
nach dem gesendeten Phasenbefehl, bleibt die Box ohne Start auf einer Phase.
Vor diesem Befehl bleibt die bestehende Gerätefreigabe erforderlich. Unbekannte
Fähigkeiten und Gruppen behalten die bisherige Startprüfung. Die
480-Sekunden-Phasensperre bleibt auch bei einem Nutzerstart verbindlich. Ausgangslose Phasenreservierungen bleiben im Prozessspeicher
und werden beim Neustart verworfen. Erst ein gesendeter Phasenauftrag wird
gespeichert. Bereits gesendete Phasenaufträge werden nicht verworfen.

Fällt der Anteil während einer dreiphasigen Ladung unter die dreiphasige
Mindestleistung, deckt aber eine Phase, hält die Box bei freier Phasenumschaltung
60 Sekunden Mindeststrom und steigt dann auf eine Phase ab.
Das bisher verbrauchte Wolkenkontingent bleibt über die gesamte
Phasensequenz erhalten, auch bei einer Nullpause über 60 Sekunden.
Eine weitere Wolke auf einer Phase nutzt nur den verbleibenden Rest.
In den ersten 480 Sekunden nach einem wirksamen Phasenwechsel hält die Box
bei Unterdeckung den Mindeststrom; Schutzstopps wirken sofort. Diese
Mindesthaltezeit zählt die ersten 480 Sekunden der vorhandenen Phasensperre,
auch wenn die Gerätesperre gegen einen weiteren Wechsel länger dauert.
Sie wird zusammen mit der Sperre wiederhergestellt. Ein Warte-Timeout ohne
bestätigten Wechsel beginnt keine neue Haltezeit. Bei selbst ausgeführten
Wechseln ohne eine von der Regelung gesetzte Phasensperre entsteht kein
zusätzlicher Halt. Danach gelten drei Minuten Unterdeckung
und die Mindestladezeit. Endet die Akkustützung, gilt dieselbe Unterdeckungsregel;
die Ladung endet dadurch nicht sofort. Ein kurzer Datenhalt samt Erholung
behält den bisherigen Ausgang; danach folgt der Mindeststrom.

Eine Box ohne Fahrzeug erhält keinen Energieanteil. Nach einem Dienstneustart
ohne Phasenwerte fehlt der vorher gehaltene Hauswert: Bis zum Ende der
Datenfrist wird kein Hausabzug angesetzt, und eine übernommene laufende Box
hält den Mindeststrom. Neue Starts bleiben bis zu gültigen Phasenwerten gesperrt.

Ein Zuteilungsfehler macht den Anteil unbekannt. Fehlt die elektrische
Gruppenzuteilung, gilt für jede Box der elektrische Nulldeckel, und laufende
Boxen stoppen sofort. Für andere fehlende Live-, Box- oder Anteilsdaten sowie
gesperrte Budgets gilt die vorhandene 60-Sekunden-Datenfrist
mit Mindeststrom; danach stoppt die Ladung. Das gilt auch, wenn der Speicherregler kein neues Budget liefert: Nach 15 Sekunden gilt das Budget als ungültig, die Ladung hält den Mindeststrom und endet nach der 60-Sekunden-Datenfrist; eine eigene, kürzere Budgetfrist gibt es nicht. Die Datenfrist wird erst nach zehn
Sekunden durchgehend gültiger Daten zurückgesetzt. Läuft diese Erholung beim
Ablauf der 60 Sekunden noch, endet die Ladung erst mit der nächsten
ungültigen Probe, höchstens rund zehn Sekunden später; bis dahin bleibt der
Strom unverändert. Eine laufende Ladung, deren Erholung gelingt, setzt
E3DC-Control ohne erneuten Stopp durch die alte Frist fort. Ein gültiges Nullbudget ist kein
Datenfehler; dafür gilt die Unterdeckungsregel. Kurze ungültige Liveproben halten den
Ausgang zunächst zehn Sekunden unverändert; bei länger ungültigen Proben gilt
Mindeststrom. Auch während der folgenden zehn Sekunden Erholung bleibt der
Ausgang unverändert: Es gibt keinen Start und keine Stromänderung außer durch Schutzgründe;
Hausanschlussgrenze, Pause, Not-Aus, Ladepunktsperre und das Ende eines
Ladefensters wirken sofort. Häufig
wiederkehrende Aussetzer mit weniger als zehn Sekunden gültigen Daten dazwischen
lassen die Datenfrist weiterlaufen und führen nach 60 Sekunden zum Datenstopp.
Auch unbekannte Grenzen teilen diese Frist; ein Wechsel der Fehlerart verlängert sie nicht.
Beobachtete Boxen bleiben beobachtet. Eine unbekannte Quelle beendet kein
Netzfenster. Der Netzsitzungsmerker gilt für dieselbe bestätigte Stecksession;
eine einzelne flackernde Steckprobe beendet sie nicht.

An der Notstromreserve ist die Akkuentladung gesperrt (durch den Speicherregler, bei leerem Reservefeld und lesbarer Gerätereserve durch den E3DC selbst). Netzladen im freigegebenen Netzfenster und Netzangebote laufen weiter aus dem Netz; die Akkustützung der Wallbox endet an der Reserve.
Unbekannte,
veraltete oder ungültige Live-, SoC- oder Akkuwerte laufen über die vorhandene
60-Sekunden-Datenfrist. Der Speicher fordert im Hauptlauf keinen Wallbox-Stopp.
Das Notstromsignal des Speicherbudgets sperrt Speicherentladung; allein
sperrt es keine Netzladung.

Die vorhandenen Gerätesequenzen,
Cooldowns, Reservierungen und frischen Rücklesebelege bleiben verbindlich.
Nutzer-Aus, Notstromreserve, Hausanschluss, Datenvalidität und sichere
Hardwarekommandos haben Vorrang.
Eine native Stoppflanke braucht den frischen Zustand „nicht abgebrochen“. Fehlt eine frische eindeutige Bitprobe, behält E3DC-Control den Stoppwunsch und wartet ohne Flanke; auch ein Ladebeleg ersetzt das Bit nicht. Im Fehlerzustand „Box reagiert nicht auf den Stopp“ erhalten Pause, Ladepunktsperre, Not-Aus und Hausanschluss gemeinsam genau eine zusätzliche Stoppflanke: frühestens 60 Sekunden nach dem letzten Stoppversuch, bei frischer Probe mit „nicht abgebrochen“ und nur mit frischem Ladebeleg. Die Fehleranzeige erscheint ab Fehlerbeginn. Die zusätzliche Einmalflanke ist höchstens einmal je Stecksession und Dienstlauf zulässig; ist sie verbraucht oder für den Stoppgrund nicht berechtigt, bittet die Oberfläche, den Ladepunkt zu prüfen. Nach einem Neustart des Dienstes steht sie einmal neu zur Verfügung. Eine Stecksession endet erst mit bestätigtem Abstecken: mindestens drei aufeinanderfolgende frische Proben ohne gestecktes Fahrzeug über mindestens zehn Sekunden. Insgesamt sind höchstens drei Versuche je Ereignis zulässig; eine bereits verbrauchte Einmalflanke wird durch einen späteren Nutzer-Stopp nicht erneuert.

„Beobachten“, reine Messquellen und extern geführte openWB-Primary-PV-Rollen
erhalten keine Start- oder Strombefehle. Pause, Sperre und Not-Aus bleiben
auch dort wirksam. Die Primary-Direktregelung verwendet denselben Kern.

Fehlt nur der gültige PV-Teil, halten PV-Boxen höchstens den Mindeststrom,
ohne Start oder Anhebung; Akkuboxen nutzen das gültige Gesamtbudget weiter.
Veraltetes Gesamtbudget führt zum Mindeststrom und rund 75 Sekunden nach dem letzten Budget zum Stopp (15 Sekunden bis zur Ungültigkeit plus 60-Sekunden-Datenfrist).
Bei ungültigen Livewerten gelten zunächst zehn Sekunden Halt, danach
Mindeststrom und nach 60 Sekunden ein Stopp über den bestehenden Befehlsweg.

„Sofort bis Preislimit“ startet im freigegebenen Netzfenster ohne Wartezeit. Das Ende des
Netzfensters stoppt im ersten Zyklus. Ein späterer Start mit anderer freigegebener Quelle benötigt erneut 60 Sekunden ausreichenden Anteil.
Mit der neuen Speicherregelung (experimentell) ist diese andere Quelle außerhalb des Netzfensters
nur PV: Die Wallbox startet dann nicht aus dem Hausspeicher und erhält wie `PV-Kurve ruhig` nur das
Wolkenkontingent. Mit der bestehenden Speicherregelung bleibt der Hausspeicher bis zur
Untergrenze als Quelle.
„Akku bis Abfahrt“ startet nur im Abfahrtsfenster, stoppt am Fensterende,
zur Abfahrtszeit und bei erreichtem Fahrzeugziel. An der Hausakku-Untergrenze
kann es mit ausreichendem PV-Anteil weiterladen. Die Speicherentscheidung bei
Netzladung bleibt bestehen: Ein freigegebener Preis-/Slot-Halt kann die
Entladung sperren; AUTO-Freilauf allein garantiert keine Entladesperre.

Die Seite „Wallbox“ zeigt auch in der mobilen Ansicht kurze Meldungen zu
Fehlern, elektrischen Grenzen und Wartegründen mit unmittelbarer Wirkung.
Bleibt der Ladebeginn nach bestätigter Freigabe aus, zeigt E3DC-Control nach
30 Sekunden den Wartegrund und hält das Ladeangebot aufrecht. Beginnt das
Fahrzeug selbst zu laden, übernimmt der Regler die laufende Sitzung.
Die Diagnose zeigt den Entscheidungssatz mit Anteil, Strom, Phasen und Grund.
Die Diagnosefelder `simple_core_grid_corrections_1h` und
`simple_core_grid_import_wh_1h` zeigen die letzte Stunde seit Managerstart.
Ungültige Messungen und Lücken über 15 Sekunden werden ausgelassen.
Simulationen ersetzen keinen Feldnachweis der konkreten Geräte und Fahrzeuge.

Eine fest verdrahtete openWB Pro ohne einphasiges Fahrzeugprofil startet aus
der Ruhe erst, wenn ihre Phase belegt ist. Ein bloßes Phasenziel genügt nicht.

Fällt die elektrische Gruppenzuteilung aus, stoppen laufende Wallboxen über
die bestehende Hausanschlussbegrenzung. Es gibt während des Ausfalls keine
Startversuche. Danach gilt die Startqualifizierung von 60 Sekunden. Eine freigegebene, noch nicht
ladende native E3DC-Wallbox erhält beim Fehlerbeginn ebenfalls einmal einen
Stoppbefehl, auch ohne gestecktes Fahrzeug. Danach bleibt sie bis zum nächsten
qualifizierten Start gesperrt.

Kurze Fahrzeugpausen behalten Ladeanker und Mindestladezeit. Eine
Fahrzeugruhe von mindestens der wirksamen Mindestladezeit (mindestens
300 Sekunden) beendet die Ladeepisode. Beim nächsten Ladebeginn beginnt die
Mindestladezeit neu. Ein quittierter Start setzt den bisherigen Ladeanker
zurück. Die Unterdeckungszeit läuft durch Fahrzeugpausen weiter; beginnt
die Unterdeckung erst in der Pause, zählt diese Zeit mit. Auch ein während
der Pause gedeckter Anteil unterbricht diese Uhr nicht. Phasenumschaltung
und Wiederanlauf bis zum quittierten Wiederanlaufstrom zählen nicht als
Fahrzeugruhe. Ungültige Statusdaten verwerfen die Ruheuhr.

Wiederkehrende Ausfälle der Gruppenzuteilung können die Ladung nach erneuter Startqualifizierung wiederholt stoppen. Der elektrische Schutzstopp hat Vorrang; eine zusätzliche Startsperre gibt es nicht.


### Speicherentladung während des Wallbox-Netzladens

Unterhalb der Hausakku-Untergrenze der Wallbox bleibt die Entladung für das
Fahrzeug begrenzt. Der Speicher darf weiterhin das gemessene Haus- und
Wärmepumpendefizit decken. Externe Wallboxen sind bereits im Hausverbrauch
enthalten; ihre Leistung wird für diese Grenze genau einmal herausgerechnet.
Fehlt die Messung einer Wallbox, setzt sie keine Grenze: Der Speicher regelt
wie ohne diese Wallbox, die Notstromreserve bleibt geschützt. Ohne Messwert
lässt sich die Wallbox nicht regeln; lädt das Fahrzeug weiter, kann es den
Speicher bis zur Notstromreserve nutzen. Meldet eine geregelte Wallbox gültige
Messwerte, aber keinen aktuellen Ladeauftrag, gilt das gemessene Haus- und
Wärmepumpendefizit. In Budgets und Bilanzen bleibt der gemessene
Hausverbrauch einschließlich unbekannter Verbraucher erhalten.

Während eine Wallbox unterhalb der Hausakku-Untergrenze aus dem Netz lädt,
bleibt die Wallbox-Entladegrenze vor einem Markt-Netzladeauftrag wirksam.

Ohne Fahrzeug beeinflusst eine ausgefallene Wallbox die Speicherregelung nicht.
Bei der openWB Pro belegt der fortschreitende Quellenzeitstempel die Frische.
Fehlt er bei älterer Firmware, gilt der erfolgreiche Abruf als Frischebeleg.
Jeder Leser behält seine engere Altersgrenze; im Speicherpfad sind es 30 Sekunden.
Ein Uhrversatz zur Steuerung entwertet die Messung nicht. Bleibt die Box-Uhr
über die vorhandene Datenfrist stehen oder läuft sie rückwärts, erscheint
die Messung als ungültig. Angezeigter Angebotsstrom ist die Rücklesung der
Wallbox; ein gesendeter Sollstrom bestätigt weder seine Übernahme noch die
physische Ladeleistung des Fahrzeugs.

### Wallbox ausschließlich per MQTT messen

Bei „Deaktiviert / Keine Wallbox 1“ bzw. „Deaktiviert / keine Wallbox 2“
(„Keine zweite Wallbox“) können Broker und Leistungs-Topic weiterhin zur Messung
verwendet werden. Die Messwallbox erscheint in Übersicht, Verlauf, Tagesstatistik und Kosten getrennt; Langzeitansicht und Telegram-Berichte zeigen vollständig archivierte Messwerte ebenfalls getrennt; bei unvollständigen Messwerten bleibt die bisherige Aufteilung erhalten. Die Box bietet keine Steuerung und
benötigt keinen Wallbox-Dienst. Ohne gültigen Messwert entfällt die Kachel.
Verbrauchsprognose und Regelung verwenden weiterhin den Hausverbrauch
einschließlich dieser Wallbox. Als Thema der Messwallbox nicht das Ausgabethema der eigenen Wallboxregelung eintragen.

### Hausabsicherung und Netzladen

E3DC-Control übernimmt die native Einzelmessung aus den drei gültigen
Phasenkanälen einer Antwort des E3DC. Fehlt ein Kanal, bleibt die Einzelmessung
unbekannt. Die Messgrenze beträgt 9 152 W je Phase; das zulässige
Stromangebot bleibt auf höchstens 32 A begrenzt.
Ein frischer Ladezustand allein belegt im Not-Aus keine Leistungsmessung.

Die Regelung liest die Hausabsicherung aus dem E3DC und vergleicht sie mit der
Nutzereingabe. Ein niedrigerer Nutzerwert begrenzt das Laden weiter. Ein höherer
Nutzerwert gilt erst nach ausdrücklicher Bestätigung; bis dahin gilt der
E3DC-Wert. Phasengrenzen bleiben bis zu dieser Bestätigung auf den E3DC-Wert
begrenzt. Eine Bestätigung gilt nur für den dabei bestätigten Nutzerwert.

Fehlen beide Werte, ist Netzladen von Speicher und Wallbox nicht möglich.
PV-Laden bleibt mit dem bisherigen Ersatzrahmen von 35 A je Phase möglich;
dieser Ersatzrahmen gibt einphasiges Laden über 20 A nicht frei. Ungültige
Nutzereingaben sperren das gesteuerte Laden. Der E3DC-Wert wird dauerhaft
gespeichert und gilt auch nach einem Dienstneustart sofort. Gelegentliche
Abfragen übernehmen Änderungen des Anschlusses; Lesefehler verändern den
gespeicherten Wert nicht. Meldet der E3DC keinen hinterlegten Anschluss mehr,
wird der gespeicherte Wert entfernt. Scheitert das Speichern oder Entfernen,
gilt trotzdem die neue Antwort des E3DC; die Diagnose meldet den Speicherfehler.
Antwortet der E3DC mit „nicht hinterlegt“, fragt die Regelung ebenfalls nur
gelegentlich erneut. Zusatzsicherungen und Reserven für andere
Hausverbraucher bleiben eigene Nutzereinstellungen.

Die Netzphasen werden über die eindeutige ROOT-Rolle des E3DC-Leistungsmessers
zugeordnet. Im Config-Editor unter „E3DC-Heimspeicher › Verbindung und Leistungsmesser“ (früher „E3DC System-Verbindung“) wählt
„Wurzelzähler / PM-Index“ (`wurzelzaehler`) mit 0 die Gerätezuordnung;
ein gültiger Index von 1 bis 65535 übersteuert sie.
Bei falschen Phasenwerten ist die Zuordnung unter „Wurzelzähler / PM-Index“
maßgeblich.

Fehlt eine Phase oder die eindeutige Rolle, meldet E3DC-Control
„Keine Phasenwerte vom E3DC-Leistungsmesser“ mit der Quelle. Neue Starts,
Fortsetzen und Phasenwechsel warten; eine laufende Ladung wird auf den
Mindeststrom begrenzt und endet nach der Datenfrist von 60 Sekunden.
Dann „Wurzelzähler / PM-Index“ prüfen; eine Änderung wirkt nach einem
Neustart des Live-Dienstes.
Aus Netzsaldo oder Hausverbrauch werden keine Phasenwerte ersetzt.
Der Speicher regelt weiterhin mit dem EMS-Netzwert.

Die Rollenaufnahme läuft am Zyklusende nach Dienststart höchstens alle 60 Sekunden, bis genau ein Wurzelzähler feststeht; danach erst beim nächsten Dienststart.
Die vollständige Regel einschließlich Fehlerbehandlung steht in [Konfiguration und Regelung](V4_Konfiguration_und_Regelung.md).
