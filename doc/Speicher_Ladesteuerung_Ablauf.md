# Speicher-Ladesteuerung - Systemablauf

## Anzeige der E3DC-Regelung

**E3DC führt: AUTO** bezeichnet den autonomen Freilauf ohne angeforderte
Speicherbegrenzung durch E3DC-Control. Bei aktivem DC-Laderahmen heißt die Anzeige
**E3DC führt: DC only**: E3DC regelt autonom, während E3DC-Control den Laderahmen
anhand der E3DC-PV-Leistung begrenzt.

Die Erläuterung unterscheidet eine bestätigte Ladegrenze von einer noch offenen
Geräterückmeldung. Fehlt eine gültige Aufteilung der PV-Leistung, wird das
ausdrücklich angezeigt. Eine Ladegrenze in Watt ist keine gemessene Ladeleistung.
„DC only“ beschreibt die Ladestrategie; der technische E3DC-Modus bleibt AUTO.
Die Anzeige ist kein messtechnischer Nachweis der Herkunft jedes geladenen Watts.

## Automatisches Netzladen bei zeitvariablem Tarif

Für normales preisabhängiges Speichernachladen müssen **Marktpfad öffnen**
und **Speicher-Netzladen** eingeschaltet sein. Der separate
Negativpreis-Boost und die früheren aWATTar-Optionen ersetzen diese Freigaben
nicht. Ein günstiges Zeitfenster allein startet noch keine Ladung: Prognose,
nutzbarer Speicherinhalt, Preisvorteil, Verluste und Mindestlademenge bestimmen
den Bedarf. Für einen freigegebenen Auftrag im geeigneten Fenster lädt der Speicher zuerst
einen Drittel-Puffer, hält danach und lädt den Rest als Hauptblock. Unterscheiden sich die
Preise im Fenster, lädt er den Auftrag stattdessen als einen Block in der billigsten Lage.

Die Deckungsprüfung beachtet die zeitliche Reihenfolge und die
Speicherkapazität. Erwartete PV am nächsten Nachmittag kann eine vorherige
Versorgungslücke in der Nacht nicht decken. Reichen Speicher und rechtzeitig
verfügbare PV aus, bleibt das normale Netzladen aus.

E3DC-Control beurteilt den Netzladebedarf bei jedem Planlauf und bei neuen
Preisen oder Prognosen mit den gerade vorliegenden Daten. Für laufende und
künftige Fenster gilt dieselbe Rechnung: Ein günstiges Fenster deckt den Bedarf
bis zur nächsten bekannten, innerhalb der eingestellten Preistoleranz mindestens
so günstigen Lademöglichkeit. Bei festen Zeittarifen stehen die Fenster im
Planhorizont fest; bei Börsentarifen zählen nur veröffentlichte Preise. Ohne
weiteres passendes Fenster reicht der Bedarf bis zum Ende der bekannten Preise.
E3DC-Control rechnet spätere Fenster mit ihrer Ladefähigkeit an: Leistung im
festen Anschlussrahmen abzüglich Ampere-Reserve mal verfügbarer Dauer und
Wirkungsgrad, höchstens bis zum freien Speicherraum. Die momentane Hauslast
verändert diese Vorausrechnung nicht; sie begrenzt die tatsächliche Ladung je
Phase. Reicht das spätere Fenster nicht aus, lädt das frühere den Rest.
Jedes Fenster bleibt an die eingestellten Wirtschaftlichkeitsgrenzen gebunden.
Ein angerechnetes Fenster kann deshalb später wegen Marge oder Mindestmenge
entfallen; daraus kann zusätzlicher Netzbezug entstehen. Fehlende oder ungültige
Preise und Prognosen geben keine Ladung frei.
Die für das laufende Fenster erwartete PV-Erzeugung wird zuerst
berücksichtigt; aus dem Netz wird nur der Rest geladen, der zum Fensterende
noch fehlt. Zuerst lädt der Speicher ein Drittel des anfänglichen Energiebedarfs mit voller
zulässiger Leistung; E3DC-Control rechnet den Energiezuwachs aus PV darauf an.
Dieser Drittel-Puffer wird bei sinkendem Restbedarf nicht kleiner. Danach hält der
Speicher ohne Entladung und PV lädt frei. Den Rest lädt der Speicher zum
berechneten spätesten Start als Hauptblock mit voller zulässiger Leistung;
bei bereits erreichtem spätestem Start beginnt er direkt damit. Ein
begonnener Hauptblock bleibt bis zum Ziel bestehen. E3DC-Control plant die Restladezeit
je Ladezustand und zehn Minuten Hochlaufreserve vor der Zielzeit ein. Während
des Wartens auf den Hauptblock rechnet die Planung mit der eingestellten
Ladeleistung; den tatsächlichen Start begrenzt der Regler weiterhin mit
frischen Phasenwerten.
Die Zielzeit liegt 30 Minuten vor Fensterende, bei Fenstern unter einer
Stunde gilt stattdessen die halbe Fensterdauer als Zeitpuffer.
Liegen die Abrechnungspreise der Viertelstunden, in denen der Auftrag laden kann (von jetzt bis zum Ende eines Blocks, der zum spätesten Start beginnt), um mehr als 0,5 ct/kWh auseinander (typisch bei Börsentarifen), entfällt der Drittel-Puffer: E3DC-Control lädt den ganzen Auftrag als einen Block in der billigsten Lage des Fensters, spätestens zum spätesten Start. Die Lage legt es bei Auftragsbeginn einmal fest (bis dahin zeigt die Vorschau die jeweils billigste Lage nach aktueller Prognose); es zählen nur bekannte Preise im Fenster, und ein Block reicht nicht über eine Preislücke. Kann der Block zur gewählten Lage nicht beginnen, etwa wegen des Hausanschlusses, beginnt er, sobald es geht. Liegen diese Preise höchstens 0,5 ct/kWh auseinander (gleicher Preis, etwa bei Octopus Heat oder Spezialtarif), bleibt es bei Drittel-Puffer, Halten und Hauptblock. Steht der Speicher bis zur gewählten Lage an der Notstromreserve, bleibt die Entladung gesperrt und die Lage gebunden; die Statuszeile nennt dann neben dem Hinweis auf die Notstromreserve die geplante Ladezeit („Netzladen geplant um HH:MM“).
Der Speicher nutzt PV vorrangig und nimmt sie oberhalb der Netzladerate ungedrosselt auf.
Die Prognose stellt Drittel-Puffer, Warten und Hauptblock beziehungsweise Warten und Block dar.
E3DC-Control hält Gerätegrenze, „Max. Laden“, Markt-Ladelimit und Hausanschluss ein.
E3DC-Control bestimmt den Anschlussrahmen aus der höchsten Phase nach Herausrechnen der eigenen
Akkuleistung; bereits enthaltene Verbraucher zieht es nicht erneut ab.
Ohne gültige frische Phasenwerte gibt E3DC-Control keinen Netzladestart frei.
Ladeziel und Job folgen dem
Sollbestand am Fensterende (Bedarf bis zum nächsten nutzbaren Fenster plus
Puffer) und bleiben im Fenster stabil; deckt der erwartete Bestand den
Sollbestand, bleibt das Netzladen aus. Für die Ladedauer wird die
tatsächlich beobachtete Ladeleistung des Speichers verwendet. Ist das Ziel
erreicht, wird im selben Fenster nicht erneut aus dem Netz geladen (Hysterese
1 %, `market_target_hysteresis_pct`). Bei Tariftypen mit festem Zeitfenster
(z. B. Octopus Heat) ist das konfigurierte Tarifzeitfenster die Regelgröße,
nicht der Börsenpreis. Hinweis: Eine negative Sicherheitskorrektur
(`market_safety_correction_ct_per_kwh`) kann auch Grundtarifstunden
rechnerisch lohnend machen und erhöht damit das Ladevolumen. Das Ladeprofil
(Wirtschaftlich / Ausgeglichen / Komfort / Eigene Einstellungen) bestimmt
Marge, Sicherheitskorrektur und Preislimit; Komfort ersetzt die
PV-Autarkie-Sperre durch das Zeitziel (siehe Börsenpreis-Optimierung,
Abschnitt „Ladeprofil“).

Bei **Octopus Heat** und einem konfigurierten **Spezialtarif** sind die täglich
wiederkehrenden Abrechnungspreise über den vollständigen Planungshorizont
bekannt. Fehlende morgige Börsenpreise verkürzen diese Tarifachse nicht.
Ohne Börsendaten veröffentlicht der Marktdienst auch beim Spezialtarif die lokale Tarifachse. Ein ungültiger Tagesplan oder ungültige Tarifstufen verhindern diese lokale Veröffentlichung, und Preis-Netzladen erhält keine Freigabe.
Börsenpreise für Direktvermarktung bleiben davon getrennt; aus einem
konfigurierten Kundentarif wird kein Börsenpreis abgeleitet.

## Speicher für teure Stunden halten

Mit **Speicher halten** kann der Haushalt in günstigeren Stunden Strom aus dem
Netz beziehen, während vorhandene Batterieenergie für spätere teure Stunden
verbleibt. Dafür muss der Marktpfad offen und Halten freigegeben sein. Die Planung
berücksichtigt auch den Verbrauch bis zur Preisspitze und rechtzeitige PV.
Füllt PV den Speicher vorher ohnehin wieder auf, entfällt dieser Haltevorteil.

Die Planung verteilt die verfügbare Batterieenergie über den zusammenhängend
bekannten Preisabschnitt. Sie berücksichtigt den prognostizierten Verbrauch,
rechtzeitig nutzbare PV, Speicherkapazität und Lade-/Entladeleistung. Dabei soll
vorhandene Energie möglichst viel Bedarf decken und bevorzugt teuren Netzbezug
vermeiden. Eine spätere günstigere Haltemöglichkeit wird mitbewertet.
Die Ladekurve ist dabei ein Ladeziel; sie wird nicht als zusätzliche harte
Entladereserve für die Hausversorgung verwendet. Die gebundene Schutzreserve
bleibt unangetastet.

Wird nur ein Teil der aktuellen Viertelstunde zum Halten benötigt, endet der
Halteauftrag entsprechend früher. Dieser Zeitanteil wird aus der prognostizierten
Last und möglichen Entladeleistung berechnet; er ist keine gemessene Wh-Abschaltung.
Neue Messwerte und Prognosen werden bei der Neuplanung berücksichtigt. Fehlende
oder ungültige Eingaben geben keinen Halteauftrag frei. Der Storage Manager prüft
weiterhin die aktuellen Schutzgrenzen und die Gültigkeit des Auftrags.

**Speicher-Netzladen** schließt die Freigabe **Speicher halten** automatisch ein.
Der Halten-Schalter erscheint eingeschaltet und lässt sich bei aktivem Netzladen
nicht ausschalten. Beim Speichern werden beide Freigaben übernommen. Auch ältere
Konfigurationen mit Netzladen an und Halten aus werden entsprechend ausgewertet.
Wird Netzladen ausgeschaltet, bleibt Halten separat wählbar und zunächst an;
für vollständig ausgeschaltete Markt-Speicherpfade beide Schalter ausschalten.
Dies ist eine Freigabe, kein dauerhafter Halteauftrag: Ohne zeitlichen Bedarf
und wirtschaftlichen Vorteil wird der Speicher nicht gehalten.

Halten benötigt keine Mindestlademenge und gibt selbst kein Netzladen frei.
Reicht die vorhandene Energie trotz Halten nicht aus, wird zusätzliches
Netzladen nur mit eigener Freigabe und nach seinen Bedarfs- und Preisprüfungen
geplant. Geänderte Lasten oder Prognosen können die Planung im Betrieb ändern.

## Manuelles Laden aus PV und Netz

Ein bewusster manueller Ladeauftrag darf den Speicher auch an oder unterhalb
der Notstromreserve aufladen. Entladen und Export bleiben an dieser Grenze
gesperrt. Bei fehlenden gültigen Leistungsdaten oder fehlendem freien
Hausanschlussrahmen wartet der Auftrag. Inselbetrieb und ausgeschaltete
Speicherregelung geben kein manuelles Netzladen frei.

Bei erreichtem Ziel gibt E3DC-Control den Speicher sofort frei. Ein manueller Ladeauftrag endet auch dann
und der Speicher wird wieder freigegeben, wenn der SoC ab 95 % zehn Minuten
lang nicht um mindestens 1 Prozentpunkt steigt. Bei einem Anstieg um mindestens
1 Prozentpunkt zählt E3DC-Control die zehn Minuten neu. Ungültige oder veraltete Messwerte
wertet es nicht. Ziel-SoC und Ablaufzeit beenden den manuellen Auftrag weiterhin. Ein gespeicherter
Ladeauftrag beziehungsweise eine angeforderte Leistung bestätigt noch keine
physische Batterieladung; dafür ist die gemessene Batterieleistung maßgeblich.

## Beobachtete Wallbox und Speichergrenzen

Bei „Nur Beobachten, Wallbox regelt“ bleibt die Wallbox selbstständig. Ein
Preisfenster kann trotzdem die Batterieentladung für diese Last begrenzen.
Bei aktiver, erreichbarer Speicherladekurve wird die Ladegrenze dabei weiterhin
aus dem Kurvenbedarf berechnet. Der Beginn einer beobachteten Ladung öffnet
also nicht automatisch die maximale Batterieladeleistung.

Lade- und Entladegrenze bleiben unabhängig: notwendiges PV-Laden, harte Reserven
und Abregelschutz haben Vorrang; eine Entladesperre erteilt keine Netzladefreigabe.
Expliziter E3DC-Autobetrieb und Betrieb ohne gültiges Kurvenziel behalten ihre
bisherige Freigabe. Reservierte Kurvenladeleistung steht nicht zugleich als
zusätzliches Verbraucherbudget bereit.

Markt-Netzladen hat als vollständiger Ladeauftrag Vorrang vor dem Wallbox-Entladungsschutz.
Eine gültige Markt-Entladesperre begrenzt dort nur die Entladung auf 0 W;
die Ladung aus PV bleibt wie bisher. Ist der Preisplan kurz nicht lesbar,
gilt nach einem bereits aktiven Wallbox-Entladungsschutz bis zum nächsten
gültigen Plan wieder die normale Entladefreigabe für Haus und Wärmepumpe.
Beim ersten Übergang von der Preissteuerung zum Wallbox-Entladungsschutz
überbrückt noch die bestehende kurze Karenz den fehlenden Folgeplan.

## Speicherregelung ausschalten

In der Konfiguration steht oben der Schalter **Speicherregelung aktiv**, in
der einfachen und erweiterten Ansicht sowie auf dem Mobilgerät. Die Änderung
wird sofort gespeichert; der laufende Speicherregler übernimmt sie im nächsten
Zyklus. Bestehende Installationen sind ohne Änderung weiterhin eingeschaltet.

Beim Ausschalten gibt der laufende Regler seine Speicherlimits einmal frei.
Die Anzeige unterscheidet die gespeicherte Einstellung von der bestätigten
Limitfreigabe. Danach sendet E3DC-Control keine Speicherbefehle mehr. Auch
manuelles Laden und Entladen, Pre-Dump, preisgesteuertes Laden, Direktverkauf
aus der Batterie und die Speicherstützung für Verbraucher sind dann inaktiv.
Messwerte, Aufzeichnung, Prognose und Oberfläche laufen weiter. Die Ladekurve
bleibt eine Prognose; bei ausgeschalteter Speicherregelung wird der Speicher
nicht entlang dieser Kurve geregelt.

Wallbox, Wärme und die separate Steuerung eines Zusatzwechselrichters behalten
ihre eigenen Einstellungen. Der gemeinsame Verbraucherregler arbeitet weiter
mit gemessenem Überschuss und bereits laufenden Verbraucherlasten. Er fordert
dafür keine zusätzliche Batterieentladung an. Tatsächliche Batterieladung wird
nicht noch einmal als freies PV-Budget angeboten.

**Aus ist keine Batteriesperre:** Das E3DC beziehungsweise ein externer Regler
übernimmt die Speichersteuerung. Für eine Visualisierung des eigenen zweiten
S10 bleibt diese Instanz daher normal mit ihrem eigenen E3DC verbunden; eine
Shadow-Simulation mit Daten einer anderen Instanz ist dafür nicht erforderlich.

Vor dem Start eines externen Speicherreglers die bestätigte Limitfreigabe
abwarten. Ein früherer aktiver Leistungsbefehl kann noch bis zum geräteseitigen
Timeout nachwirken. Die Freigabebestätigung belegt die Rückgabe der Limits,
nicht eine bestimmte physische Lade- oder Entladeleistung.

Startet der Dienst bereits ausgeschaltet, sendet er auch keine Freigabebefehle:
Ein inzwischen übernehmender externer Regler bleibt unangetastet. Fehlt eine
frühere Bestätigung oder wurde die Freigabe unterbrochen, zeigt die Oberfläche
das ausdrücklich an. Eine unbestätigte Freigabe wird nicht automatisch
wiederholt; vorhandene Gerätevorgaben müssen vor einer externen Übernahme am
E3DC geprüft werden. Bei fehlender HA-Schreiberberechtigung erfolgt ebenfalls
kein Freigabebefehl.

Beim Wiedereinschalten gelten die aktuellen Einstellungen und frische
Gerätedaten. Alte manuelle Ladebefehle und Speicherlimits aus der Pause werden
nicht wieder aufgenommen. Technisch wird der Schalter als
`storage_regulation_enabled` (`1`/`0`, Standard `1`) gespeichert; der Web-Schalter
bindet die Übernahme mit `storage_regulation_changed_ts` an die aktuelle
Bedienaktion.

Auch beim geordneten Dienstende versucht der Storage Manager genau einmal,
seine flüchtigen Akkugrenzen freizugeben, bevor er den Prozessbesitz abgibt.
Voraussetzungen sind eine zuletzt aktive Speicherregelung, bestätigter
Geräte-Readback, gültige frische Live-Daten
und weiterhin gültiges HA-Schreibrecht. Bei aktiver oder unbekannter Notstromsperre sowie angewandtem
oder unbestätigtem Vorhaltungsdeckel bleiben die Grenzen erhalten. Auch bei
Inselversorgung, unlesbarem Notstromstatus oder unbekannter Ausgangsfreigabe
des letzten Zyklus wird nicht geschrieben. Nach einem Wechsel der Zugangsdaten
im laufenden Dienst bleibt der Rahmen beim Dienstende stehen.
Bei einem zuletzt aktiven SET_POWER-Modus (Netzladen,
Laden oder Entladen) bleiben die Grenzen beim Dienstende erhalten, damit
der Ladedeckel nicht vor dem geräteseitigen Rückfall entfällt. Eine bereits
ausgeschaltete oder unlesbare Speicherregelung erhält keinen weiteren Versuch.
Der Endzustand nennt die Freigabe als bestätigt, unbestätigt oder mit Grund
ausgelassen. Vor dem Versuch wird ein ausstehender Zustand gespeichert; ein
abgeschnittener Versuch bleibt diagnostisch ausstehend. Der nächste Start
prüft den Gerätestand wie bisher per Rücklesen. Der Freigabestatus dient
nur der Diagnose und ersetzt diese Prüfung nicht.

Bei einem Neustart oder geplanten HA-Wechsel mit gültigem Schreibrecht läuft
das E3DC nach bestätigter Freigabe kurz in freier Automatik. Der Nachfolger
bestätigt zuerst den aktuellen Geräte-Readback und setzt dann seine Grenzen
neu. Bei entzogener HA-Schreiberberechtigung erfolgt keine Freigabe. Ein
Absturz, hartes Prozessende oder Rechnerausfall kann die letzten Grenzen
zurücklassen. Das Notfall-Stillsetzen selbst sendet keine Hardwarebefehle.

Bleibt der Speicher-Manager nach einem Notfall-Stillsetzen gesperrt, nennt der
Watchdog-Hinweis in der Oberfläche und in der Benachrichtigung die zuletzt vom
E3DC gelesenen Akkugrenzen: „Akkugrenzen aktiv: Laden höchstens … W,
Entladen höchstens … W“, „keine aktiv“ oder „unbekannt“, wenn der Readback
fehlt, veraltet oder ungültig ist. Der Hinweis bleibt sichtbar, solange die
Sperre besteht. Rückweg: Ursache beheben und die Sperre als Root zurücksetzen
(`emergency_release.py --reset-latch --incident-id <ID>`; die ID steht in
`/var/lib/e3dc-control/emergency-quiesce/active-incident.json`) oder den E3DC
neu starten. Ein Neustart des E3DC setzt die Akkugrenzen auf die
Grundeinstellung.

> **Stand:** v5.6.8a
>
> **Dateien:** `Installer/storage_simulator.py`,
> `Installer/storage_manager.py`, `Installer/storage_parallel_regulator.py`
>
> **Dienste:** `e3dc-storage-simulator.service`,
> `e3dc-storage-manager.service`
>
> Die Änderungshistorie steht im `CHANGELOG.md`.

## Überblick

> Dieses Dokument beschreibt die bestehende Speicherregelung, die ab Werk führt. Ist „Neue
> Speicherregelung führt den Speicher (experimentell)“ eingeschaltet, sendet die neue Regelung
> die Akkubefehle und das Verbraucherbudget. Abweichungen nennen die gekennzeichneten Absätze und
> `V4_Konfiguration_und_Regelung.md`, Abschnitt „Neue Speicherregelung führt den Speicher
> (experimentell)“.

Die Speicherregelung besteht aus zwei Diensten:

```text
storage_simulator.py
  plant Ladekurve, adaptiven Headroom, Pre-Dump, Prognose, Zielanker
  schreibt /var/www/html/ramdisk/storage_plan.json

storage_manager.py
  liest Livewerte, Plan, Wallbox-/Wärme-/Preiszustände
  entscheidet genau einen Speicherauftrag pro Zyklus
  sendet RSCP/EMS an den E3DC
```

Die Dienste kommunizieren über Dateien in der Ramdisk. Der Simulator plant, der
Manager regelt. Ein Zyklus hat genau einen Entscheider und genau einen
RSCP-Ausgang. Die verbindlichen Grundsätze dieser Regelung (harte Schranken vor
Optimierung, Ein-Entscheider je Aktor, Anti-Flattern, fehlende Daten sind keine
Freigabe, Akkustützung der Wallbox nach Korridorlage) stehen in
`doc/V4_Konfiguration_und_Regelung.md`, Abschnitt „Regelungsphilosophie
(verbindlich)“.

## 1. Planung

Der Simulator verarbeitet:

| Quelle | Datei | Inhalt |
|---|---|---|
| PV-Prognose | `pv_forecast.json` | Forecast.Solar, Open-Meteo, optional Solcast |
| Verbrauchsmodell | `ml_prediction.json` / Historie | Hausverbrauch, saisonaler Nachtverbrauch, Wärmepumpenbedarf |
| Preise | `epex_daten.json`, `eco_score.json` | Marktpreise, Nutzerpreis |
| Livewerte | `live_data_py.json` | SoC, PV, Netz, Batterie, E3DC-Grenzen |

Die Planung erzeugt:

- `target_timeline` als Soll-SoC-Kurve,
- Kurvenstart und Freilaufziel,
- optionale Zwischenziele,
- adaptiven Headroom mit freiem Speicherplatz, Reserve max, Quelle und
  Abregeldruck,
- Pre-Dump-Fenster und Pre-Dump-Energie,
- einen durchgehenden Direktvermarktungs-Tagesplan aus festen
  15-Minuten-Abschnitten, sofern Direktvermarktung aktiv ist,
- `can_reach_target` und Diagnosewerte.

Vergangene und aktive Anker werden eingefroren. Zukünftige Anker dürfen sich
bewegen, aber zukünftige Pre-Dump-/Startanker dürfen nicht durch den aktuellen
SoC nach oben gezogen werden.

Beginnt die erste Ladekurve erst am folgenden Kalendertag und liegt ihr
Start noch außerhalb des Vorhaltefensters (standardmäßig acht Stunden),
löst allein dieser morgige Startanker heute keine Ladepause aus. E3DC darf
Rest-PV autonom nutzen; kurzfristige Schwankungen von PV und Netzexport
wechseln diese Freigabe nicht. Die bestehende SoC-Obergrenze sowie Preis-,
Reserve-, Netz- und Abregelschutz gelten weiter. Innerhalb des
Vorhaltefensters übernimmt wieder die reguläre Vorstartentscheidung.
Auch bei der neuen Speicherregelung lädt der Speicher den heutigen
PV-Überschuss, solange die nächste Ladekurve erst an einem späteren
Kalendertag beginnt und ihr Start noch außerhalb des Vorhaltefensters liegt.
Die Anzeige nennt beim Startanker Datum und Uhrzeit.

### Effektive Direktvermarktungsprojektion

Die klassische Ladekurve bleibt eine Planung, solange Direktvermarktung den
aktuellen Slot führt. Für Diagnose und WebUI wird deshalb nur die tatsächlich
ausgewählte und bestätigte Wirkung projiziert:

- `PV_STORE` oder `PASSIVE_NORMAL` dürfen Zielkurve und Ladeleistung nur bei
  vollständig gebundener positiver Wirkung anzeigen.
- `CHARGE_BLOCK_WAIT`, `ECONOMIC_EXPORT` und `HEADROOM_EXPORT` ersetzen die
  klassische Ladeprojektion durch ihre bestätigte aktuelle Wirkung.
- Ein noch nicht ausgeführter, veralteter, unbekannter oder gemischter Zustand
  bleibt `PENDING` beziehungsweise `EVIDENCE_LIMIT`; Leistung, Zielwerte und
  `can_reach_target` bleiben dann leer.

Diese Projektion ist kein Entscheider. Sie übernimmt ausschließlich den
bereits vorhandenen Phase-5-Lebenszyklus und sendet keine RSCP-Kommandos.

## 2. Regelung

Der Manager läuft eng getaktet und bündelt alle Wächter. Notstrom, manuelle
Batteriekommandos, Datenvalidität und Hardwaregrenzen besitzen immer Vorrang.
Danach konkurrieren ausschließlich typisierte Kandidaten um denselben
Storage-Owner:

- Preis-/Unwetter-Netzladen mit expliziter Freigabe,
- gebundene Direktvermarktungs-Slots,
- Lastspitzenbegrenzung für die aktuelle Zähler-Viertelstunde,
- adaptiver Headroom, Pre-Dump und Abregelschutz,
- normale Ladekurve sowie Wallbox-/Wärmebudget,
- passiver Freilauf/AUTO.

Vor jedem Hardwareausgang werden Owner, Plan, Slot, Quellenfrische,
Notstromreserve und aktueller `POWER_SETTINGS`-Vertrag erneut geprüft.

### Wiederfreigabe nach Erreichen der Notstromreserve

An der Notstromreserve wird die Entladung weiterhin sofort gesperrt. Die
Wiederfreigabe erfolgt asymmetrisch: Standardmäßig muss der SoC mindestens
1,5 Prozentpunkte über der Reserve liegen und dort für 30 Sekunden mit
frischen, fortschreitenden Messungen bestätigt bleiben. Ein einzelner
SoC-Sprung genügt nicht. Eine vorhandene kleinere Hysterese wird auf mindestens
1,1 Prozentpunkte angehoben; die harte Reserve selbst wird nicht verändert.

Diese Werte sind konservative Reglereinstellungen, keine Herstellervorgabe.
Sie verhindern, dass eine in ganzen Prozentpunkten gelieferte SoC-Anzeige die
Entladesperre ständig löst und kurz darauf erneut setzt. Messlücken,
veraltete Daten und Uhrsprünge zählen nicht als bestätigte Erholung.

Ein Manager-Neustart übernimmt eine im vorhandenen Ramdisk-Zustand gespeicherte
Sperre, beginnt die Beobachtungszeit aber neu. Nach einem vollständigen Verlust
dieses Zustands kann eine frühere Sperre nicht rekonstruiert werden; der
aktuelle harte Reserveschutz bleibt davon unabhängig aktiv. Im Inselbetrieb
bleibt die bestehende E3DC-autonome Behandlung unverändert.

Im normalen PV-Betrieb bleibt der E3DC möglichst in `AUTO`. E3DC-Control setzt
dann nur EMS-Power-Settings:

```text
MAX_CHARGE_POWER
MAX_DISCHARGE_POWER
POWER_LIMITS_USED
```

Harte Modi wie `GRID`, `DISCH` oder `IDLE` sind Ausnahmen und müssen einen
sauberen Besitzer haben. Wenn ein harter Zustand ohne Besitzer entstehen würde,
wird auf AUTO mit freier Hausversorgung zurückgeführt.

## 3. Ladekurvenpfad

Die Ladekurve führt den Speicher entlang der Prognose. Der Manager berechnet:

- Grundbedarf `iFc`: mittlere nötige Ladeleistung bis zum nächsten Anker.
- Rückstand: wie weit der Speicher unter der Kurve liegt.
- verfügbare PV-/Exportreserve.
- harte Abregel- oder Wechselrichtergrenzen.

An und über der Kurve wird der Aufholbedarf geglättet und gedämpft. Dadurch soll der
Speicher ruhig entlang der Kurve laden, statt in Sägezähnen zwischen 0 W und
Vollgas zu springen.

Unterhalb der Untergrenze des Korridors bzw. hinter der Kurve bei Plänen
ohne Korridor setzt E3DC-Control keine EMS-Ladegrenze; E3DC nimmt
verfügbaren PV-Überschuss frei auf. Die Freigabe folgt der bestehenden
Kurvenhysterese; ein Abendziel-Rückstand allein hebt die Ladegrenze nicht
auf. Innerhalb des Korridors und darüber bleiben Dämpfung und Ladegrenzen
wirksam. Meldet die Planung das Tagesziel als mit der erwarteten PV nicht
erreichbar, folgt der Speicher nicht der Ladekurve, sondern nimmt den
PV-Überschuss frei auf (Zustand „auto“); die neue Speicherregelung verhält
sich ebenso.

Die Regelgröße ist der vom E3DC gemeldete SoC. Ein eigener integrierter
Regel-SoC und das Sprungveto entfallen. Auch nach einem SoC-Sprung rechnen
Kurve und Reserve mit dem gemeldeten Wert; „vermutete Kalibrierung“ ist nur
ein Hinweis. Eine aktive Reservesperre endet weiterhin erst nach bestätigter
Erholung mit mindestens drei frischen Proben über mindestens 30 Sekunden.
Fehlt die Live-Datei oder ist ihre Messzeit ungültig bzw. älter als zehn
Sekunden, gilt derselbe AUTO-Fehlerausgang wie bei einem echten RSCP-Fehler,
ungültigem Ladestand oder fehlendem/ungültigem Notstrom-Status. Netzladen
endet und Grenzen werden einmal freigegeben; eine bereits aktive
Reservesperre bleibt erhalten. Ohne vorherige Sperre greift die E3DC-Reserve.

Adaptive Headroom-Werte werden dabei nicht als direkter Entladeauftrag gelesen:

- `adaptive_headroom_available_wh`: aktuell freier Speicherplatz im späteren
  Druckfenster.
- `adaptive_headroom_required_wh`: rechnerischer Zusatzanteil der maximalen
  Headroom-Reserve.
- `headroom_reserve_pressure_wh`: historisch oder live plausibilisierte
  Reserve für mögliche PV-Spitzen.
- `curtailment_pressure_wh`: echter Abregeldruck, der die Reserve fachlich
  begründet.

Im Dashboard wird daraus `frei / Reserve max`. Ein Pre-Dump-Auftrag entsteht
erst, wenn `predump_dump_wh` beziehungsweise `Pre-Dump-Bedarf` größer null ist.

### Schreibbremse für die AUTO-Ladegrenze

Im Kurvenladebetrieb, im freien `AUTO` und in der Netzentlastung schreibt der
Manager die EMS-Ladegrenze (`MAX_CHARGE_POWER` mit `POWER_LIMITS_USED`) nicht
bei jeder kleinen Schwankung des Messrahmens neu:

- Nicht schützende Änderungen gehen höchstens alle 30 s hinaus, gezählt ab dem
  letzten Schreibvorgang der EMS-Power-Settings. Eine Absenkung und der
  Wechsel von der Freigabe auf eine Ladegrenze müssen zusätzlich 10 s lang
  gleich angefordert sein. Abweichungen unter 200 W bleiben stehen; besteht
  eine Abweichung länger als 300 s, schreibt der Manager den aktuellen Wert
  trotzdem.
- Schützende Absenkungen wirken im selben Zyklus: 0-W-Halt, Halten bei Kurve
  oberhalb oder vor dem Kurvenstart, Planwert 0, weiche Kurvengrenzen,
  Gleitpfad und Kurvenkante.
- In beide Richtungen ohne Wartezeit, also auch beim Anheben, führen wie
  bisher: Abregel- und Exportdruck an einer Einspeisegrenze, Vorgaben der
  Direktvermarktung (Preiskurve, Reservierung, Nachlauf), die Führung einer
  ladenden Wallbox in `PV-Kurve ruhig`, die Wallbox-Reserve, die kontrollierte
  Wallbox-Grenze und die Zielkorridor-Schnellladung.
- Keine Freigabe wird verzögert, die Netzbezug verhindern kann: Bei Netzbezug
  geht die Freigabe einer gehaltenen Ladegrenze sofort hinaus, denn eine
  gehaltene Ladegrenze begrenzt die Entladung auf die Entladegrenze der
  EMS-Power-Settings. Ebenso geht eine Öffnung sofort hinaus, wenn die
  Einspeisung schon innerhalb des Abregelpuffers (`abregel_puffer_w`) unter
  der Einspeisegrenze liegt. In `AUTO` lädt der Speicher nicht aus dem Netz;
  eine gehaltene Ladegrenze verschiebt nur PV-Leistung zwischen Speicher und
  Einspeisung.
- Ein eigener, per Rücklesen bestätigter Schreibvorgang gilt 4,5 s lang als
  Nachweis für denselben Wert; ein älterer Live-Wert aus dem laufenden
  Lesezyklus löst in dieser Zeit keinen zweiten Schreibvorgang mit diesem Wert
  aus. Ein neuer Wert, der nur innerhalb der Rücklesetoleranz vom letzten
  abweicht, wird wie bisher gegen den Live-Wert geprüft.
- Außerhalb der Bremse arbeiten wie bisher Nutzer-`Aus`, Notstromreserve,
  ungültige Messdaten, der Abregelpfad, die Reservierung für späteres
  Direktvermarktungs-Speichern, die E3/DC-PV-Ladebegrenzung (3.1), die
  PV-only-Entladegrenze der Wallbox, der Start vor der Kurve bei hohem Bedarf
  und harte Lademodi. Die Entscheidungshistorie zählt die Schreibvorgänge je
  Pfad (`write_brake`).
- Jeder gesendete `POWER_SETTINGS`-Schreibvorgang wird im Log des
  Speicherreglers gezählt, auch wenn ihn erst der nächste Live-Readback
  bestätigt oder er fehlschlägt. Ein Wechsel in die Grenzklasse „Entladen
  0 W“ (Entladung gesperrt) oder aus ihr heraus steht immer mit den Sollwerten
  in einer eigenen Zeile („RSCP POWER_SETTINGS: Grenzklasse A -> B …“), auch
  ein kurzer. Andere Wechsel der Grenzklasse (Grenzen aus; Laden 0 W oder
  begrenzt; Entladen begrenzt oder frei) gegenüber der zuletzt protokollierten
  Klasse bekommen höchstens alle 10 s eine eigene Zeile, also höchstens sechs
  je Minute; ein so zurückgestellter Wechsel steht spätestens in der nächsten
  Sammelzeile („…, Grenzklasse A -> B“). Alle übrigen Schreibvorgänge fasst
  eine Sammelzeile zusammen
  („RSCP POWER_SETTINGS: N SET seit HH:MM:SS …, letzter Sollwert …“),
  spätestens 60 s nach dem ersten noch nicht protokollierten Schreibvorgang
  und beim Beenden des Speicherreglers. Bei 13–17 Schreibvorgängen je Minute
  (etwa Kurvenladung bei laufender Wallbox) sind das eine Sammelzeile je
  Minute plus die Klassenwechsel; nicht schützende Änderungen des Laderahmens
  schreibt die Regelung ohnehin höchstens alle 30 s. Fehler und unbestätigte
  SET-Antworten eines gesendeten Schreibvorgangs haben eigene Warn- und
  Fehlerzeilen mit der RSCP-Antwort des E3DC („RSCP-Antwort …“), die die
  Dämpfung wiederholter Meldungen nicht zurückhält; gleichlautende
  Wiederholungen derselben Ursache (gleiche Meldung, gleiche RSCP-Antwort)
  erscheinen höchstens einmal je Minute, die übrigen zählt die Sammelzeile
  („… gleichlautende Fehler/Warnungen ohne eigene Zeile“). Ein nicht gesendeter Versuch zählt
  nicht als Schreibvorgang und bleibt der normalen Dämpfung unterworfen. Die
  Diagnose `rscp_power_settings` zeigt `set_log_pending` und
  `set_log_summary_lines`.
- Die PV-only-Entladegrenze der Wallbox gilt nur, solange eine Wallbox
  tatsächlich lädt: ein ab 500 W sofort, ebenso bei ungültiger, veralteter
  oder unvollständiger Messung; aus erst, wenn jeder gesteckte Ladepunkt 45 s
  ohne Unterbrechung gültig und frisch unter 300 W misst (Zustand
  `wallbox_pv_only_discharge_cap_latch`). In Stufe 1 setzt E3DC-Control
  die Entladegrenze auf den höheren Wert aus gemeldetem Hausbedarf plus 200 W
  und der konfigurierten Mindestgrundlast (Standard 1.500 W, mindestens 300 W).
  Die wirksame Speichergrenze begrenzt den Wert nach oben. E3DC-Control führt
  ihn erst ab einer Änderung von 200 W nach (Totband, Zustand
  `wallbox_pv_only_discharge_deadband`). Eine Senkung durch eine harte Grenze
  wirkt sofort; für nur beobachtete oder extern geführte Wallboxen gilt das
  Totband nicht.

Die Grenze „höchstens alle 30 s“ gilt nur für nicht schützende Änderungen.
Schützende Absenkungen, Freigaben bei Netzbezug, die in beide Richtungen
sofort wirkenden Vorgaben und die Pfade außerhalb der Bremse können öfter
schreiben. Unter wechselnder Bewölkung oder Last tastet die Bremse den
Messrahmen nur alle 30 s ab. Die Ladegrenze folgt dann verzögert; einzelne
Abschnitte speisen dadurch mehr ein, andere weniger.

### 3.1 Optionale E3/DC-PV-Ladebegrenzung

`storage_dc_first_charge_limit_enable = 1` begrenzt Kurvenladung und
DV-PV-Speichern zusätzlich auf die frisch ermittelte E3/DC-PV-Leistung:

```text
wirksame Ladegrenze =
  min(Storage-Simulator-Obergrenze, frische E3/DC-PV-Leistung)
```

Die E3/DC-PV-Leistung wird aus dem gültigen, topologiegebundenen Split zwischen
gesamter PV und zusätzlicher AC-PV ermittelt. Ein externer AC-Wechselrichter
erhöht diesen Laderahmen nicht. Fehlt der frische Split, bleiben diese
PV-basierten Ladepfade mit 0 W fail-closed.

Der Manager setzt dafür einen `MAX_CHARGE_POWER`-Rahmen über
`EMS_REQ_SET_POWER_SETTINGS`. Die E3DC setzt diese Einstellung bei einem
Neustart zurück; die Regelung schreibt sie trotzdem nur bei
echter Änderung. Sie ist nicht mit der temporären Leistungsvorgabe
`EMS_REQ_SET_POWER` gleichzusetzen.
E3/DC bleibt in AUTO und die Entladung für wechselnden Hausverbrauch
bleibt offen. Die Funktion ist deshalb DC-first, aber keine physikalische
Garantie für einen ausschließlich internen DC/DC-Energiepfad. Preis- und
ausdrücklich freigegebenes Netzladen besitzen eigenständige Verträge.

Die Beobachtung bleibt schnell, kleine Öffnungen des Laderahmens werden jedoch
gesammelt. Eine zeitbezogene Nachführung vergleicht den gewünschten Verlauf mit
dem frisch bestätigten Gerätewert. Nicht jeder intern berechnete Zwischenwert
erzeugt einen neuen Geräteauftrag. Eine kleinere verbindliche Plan-, Quellen-
oder Schutzgrenze wirkt ohne zusätzliche Wartefrist; auch Nutzer-Aus, Plan-0
und ungültige Quelldaten behalten ihren Vorrang.

Ein kleiner verbleibender Abstand zum Ladeziel wird nicht unbegrenzt im Totband
gehalten. Die Abschlussregel berücksichtigt eine begrenzte Wartezeit, während
die vorhandene Protokolltoleranz erhalten bleibt. Berechneter Wunsch, offener
Auftrag und bestätigter Laderahmen sind getrennte Zustände. Ein unterdrückter
Wunsch ist kein neuer Gerätewert. Die tatsächliche Batterieladung kann wegen
Hauslast oder Gerätebegrenzungen weiterhin unter dem oberen Rahmen liegen.

Bei Dringlichkeit öffnet der Laderahmen schneller: Liegt der Speicher unter
der Korridor-Untergrenze der Ladekurve, muss ein Abendziel-Rückstand aufgeholt
werden, ist der späteste Ladebeginn erreicht, fehlt Energie bis zu einem
harten Kurvenanker oder steht die Kurvengrenze unter hartem Einspeisedruck,
öffnet der Rahmen mit mindestens 125 W/s (250 W je 2-s-Regelzyklus) statt mit
der ruhigen Rampe. Ohne Dringlichkeit bleibt die ruhige Öffnung aktiv.

Fällt das E3/DC-PV-Angebot unter die Einschaltschwelle von 300 W (bei
laufendem Rahmen unter die Ausschaltschwelle von 150 W), gilt:

- Ohne nennenswerte Zusatz-AC-PV (unter 150 W, nach einer Freigabe unter
  300 W) wird ein laufender Rahmen bei kurzen Einbrüchen, etwa durch Wolken,
  bis zu 600 s gehalten. Dauert der
  Einbruch länger oder läuft noch kein Rahmen, etwa morgens, gibt der Manager
  den Rahmen frei: E3/DC-AUTO ohne Ladegrenze und ohne Heartbeat. Die
  Rückkehr verlangt ein Angebot von mindestens 300 W über 60 s und startet
  direkt am Ziel. Haltezeit und Rückkehrzeit sind fest.
- Liefert der Zusatz-Wechselrichter selbst Leistung, gilt DC-first: Der Rahmen
  wird ohne Haltezeit auf 0 W gekappt und nicht freigegeben, weil ein
  gehaltener oder freigegebener Rahmen den Speicher aus Zusatz-AC-PV laden
  würde.
- Vorrang hat ein volles Ladeziel: Ist das Ladeziel gefährdet (Rückstand unter
  der Korridor-Untergrenze, Abendziel-Rückstand, spätester Ladebeginn erreicht
  oder ein harter Kurvenanker bereits verfehlt), bleiben Halten und Freigabe
  auch mit Zusatz-AC-PV wirksam; der Speicher darf dann auch aus dem
  Zusatz-Wechselrichter laden. Hoher Einspeisedruck allein zählt nicht dazu,
  ebenso wenig das planmäßige Laden vor einem noch nicht erreichten
  Kurvenanker. Beginnt die Gefährdung während einer Kappung, gibt der Manager
  ohne Wartezeit frei. Endet sie, bleibt der Vorrang noch 600 s wirksam, damit der Rahmen nicht
  zwischen Freigabe und Kappung pendelt; erst danach gilt wieder DC-first.
- Ohne gültigen PV-Split gibt es weder Halten noch Freigabe; der Rahmen bleibt
  bei 0 W.

Grenzen dieser Regel: Nach einer Kappung wegen Zusatz-AC-PV gibt der Manager
frei, sobald die Zusatz-AC-PV unter 150 W fällt, ohne erneute Haltezeit. Nach
einer Freigabe bleibt Zusatz-AC-PV bis 299 W zulässig. Während der
Rückkehrprüfung (bis 60 s) bleibt der Rahmen freigegeben und kann in dieser
Zeit auch Zusatz-AC-PV aufnehmen. Oberhalb der Schwelle bleibt der Rahmen
auch bei gefährdetem Ladeziel auf die E3/DC-PV-Leistung begrenzt; nur der
unterhalb der Schwelle gehaltene oder freigegebene Rahmen nimmt dann auch
Zusatz-AC-PV auf.

Führt die experimentelle neue Speicherregelung den Speicher (Abschnitt „Neue
Speicherregelung führt den Speicher (experimentell)“ in
`V4_Konfiguration_und_Regelung.md`), gilt die Begrenzung für jede
Speicherladung außer Netzladen, also auch im Freilauf ohne Kurvenladung. Der
Laderahmen ist dort höchstens die frisch gemessene E3/DC-PV-Leistung, ohne
gültigen PV-Split 0 W. Halten bei kurzen Einbrüchen, Freigabe und den Vorrang
eines gefährdeten Ladeziels gibt es dort nicht. Soll der Speicher auch Leistung
eines Zusatz-Wechselrichters aufnehmen, ist die Begrenzung auszuschalten. Im
Vergleichsbetrieb zählt dieser Unterschied als gewollte Abweichung (Klasse A0),
solange die bestehende Regelung den Laderahmen im selben Zyklus nicht
behandelt.

### 3.2 Ladefreigabe bei Kurvenrückstand

Seit 5.4.2a gilt ein `EMS_USER_CHARGE_LIMIT`-Readback aus frischen, validen
`POWER_SETTINGS` nur dann als reflektierter Laderahmen, wenn
`maximumladeleistung` ausdrücklich konfiguriert ist und
`EMS_USER_CHARGE_LIMIT` sowie `EMS_MAX_CHARGE_POWER` strikt weniger als 50 W
voneinander abweichen. Fehlt eine dieser Bedingungen oder ist ein Wert
veraltet, invalid beziehungsweise abweichend, bleibt `EMS_USER_CHARGE_LIMIT`
als USER-Grenze wirksam.

Liegt der Speicher hinter der Ladekurve, öffnet der Manager den Laderahmen in
`AUTO` nur bei positiver, frischer E3/DC-only-Evidenz bis
`MAX_CHARGE_POWER`. Eine unbekannte oder veraltete Pfadzuordnung genügt dafür
nicht und bleibt fail-closed. Das ist kein aktiver Ladeauftrag:

- Entladen für den Hausverbrauch bleibt offen.
- Bei belegter zusätzlicher AC-PV wird der Laderahmen weiterhin sanft
  nachgeführt und DC-first auf die frisch belegte interne E3/DC-PV-Leistung
  begrenzt.
- Der Pfad erteilt keine Netzladefreigabe und fordert weder `GRID` noch einen
  anderen aktiven Ladebefehl an.

## 4. Verbraucherbudget

Der Storage Manager veröffentlicht ein Budget für andere Dienste:

| Verbraucher | Verhalten |
|---|---|
| Wallbox | nutzt Budget, Modus, Mindeststrom, Phasenlogik und Hysterese |
| Wärmepumpe | nutzt Budget und Mindestlaufzeiten über den Energy Manager |
| Heizstab | nutzt Budget nur bei expliziter Freigabe |

Ein Heizstab läuft mit Sonne plus Wolkenpuffer. Im Budget zählt weiter seine
gemessene Istleistung (genau einmal); nur sein Befehl folgt dem Sonnenanteil,
also PV nach dem Haus ohne Heizstab (der bisherige Regler zählt dazu auch die
PV, die gerade in eine gemessene Wallbox fließt). Liefert die Sonne weniger als
der Heizstab braucht, trägt der Akku die Lücke aus einem Wolkenpuffer von
0,5 % der Speicherkapazität, mindestens 50 Wh (bei 20 kWh 100 Wh, wie das
Wolkenkontingent der Wallbox). Der Puffer ist ein Konto: Akkuenergie über den
Sonnenanteil hinaus belastet es, Sonne über dem Bedarf des Heizstabs zahlt es
zurück, auch während der Heizstab steht. Ist der Puffer aufgebraucht, bekommt
ein Shelly-Relais den Befehl 0 und schaltet über den gewohnten Stopp aus, sobald
die Sonne unter seiner Istleistung liegt; ein stufenloser Heizstab (etwa ELWA)
folgt dem Sonnenanteil. Ein stehender Heizstab startet erst wieder, wenn die
Sonne das Konto ganz zurückgezahlt hat; danach steht der volle Puffer wieder
bereit. Manuelles Vollgas belastet das Konto nicht; ein schon belastetes Konto
bleibt währenddessen stehen. Unter dem Mindest-SoC des Heizstabs (`hs_min_soc`)
gibt es keinen Puffer, an der Notstromreserve ist der Befehl der Automatik 0. Eine
Pre-Dump-Freigabe für den Heizstab entlädt den Akku bewusst und bleibt ohne
diese Grenze. Kontostand und Grund stehen im Budget unter
`heater_cloud_buffer` und im Heizstab-Status unter `hs_cloud_buffer`.

Unter der neuen Speicherregelung (experimentell) bekommt ein stehender
Heizstab erst ab derselben Schwelle eine Zuteilung, ab der ihn der
Heizstab-Dienst einschaltet: ein stufenloser Heizstab (ELWA, Generic-Modbus) ab
dem Mindestüberschuss für den Heizstab (`hs_min_surplus_w`, mindestens 500 W),
ein Shelly-Relais ab seiner Nennleistung (`shelly_heiz_w`); sind beide Ausgänge
eingerichtet, gilt die Nennleistung des Shelly. Darunter gibt es kein
Teilangebot. Ein stufenloser Heizstab startet so schon bei Teilsonne, die
bestehende Speicherregelung startet einen stehenden Heizstab erst, wenn seine
volle Nennleistung frei ist. Ein laufender Heizstab behält in beiden Regelungen
seine Istleistung.

Unter der neuen Speicherregelung ist der Heizstab Teil des Hausverbrauchs. Das
Budget braucht er nur zum Start: Ein stehender Heizstab bekommt seinen Anteil
in der eingestellten Verbraucherreihenfolge, bis der Heizstab-Dienst nach dem
Einschalten zum ersten Mal meldet. Danach zählt nur seine gemessene Leistung,
genau einmal im Hausverbrauch; die Wallbox bekommt den gemessenen Rest, auch
wenn der Heizstab vor ihr in der Reihenfolge steht. Es gibt kein Startangebot
mit Frist und kein erneutes Anbieten.

Das gilt auch, wenn ein laufender Heizstab weniger aufnimmt als seine
Höchstleistung, etwa kurz vor der Solltemperatur: Gebucht ist nur die
gemessene Leistung. Ein stufenloser Heizstab (ELWA, Generic-Modbus) bekommt
als Sollwert den Sonnenanteil nach dem Ladeanspruch des Akkus, höchstens seine
Höchstleistung, damit er mehr aufnimmt, sobald er kann; der Hausverbrauch
steigt dann, und die Wallbox regelt im nächsten Takt auf den gemessenen Rest
herunter. Der Sollwert nimmt dem Akku seinen Ladeanspruch (Ladekurve, „PV
speichern“) nicht. Ein laufendes Shelly-Relais behält den Befehl seiner
Nennleistung.

Für ein angestecktes Auto gilt unter der neuen Speicherregelung dasselbe: Das
Budget zählt nur für den Start. Nimmt das Auto länger als 30 Sekunden weniger,
als die Wallbox ihm anbietet, belegt es nur noch seine gemessene Leistung; ein
volles Auto belegt nichts. Der Rest geht an den nächsten Verbraucher der
Reihenfolge. Angebot und Ladestrom der Wallbox bleiben bestehen: Will das Auto
wieder laden, beginnt es sofort. Reicht die Sonne dann nicht für alle laufenden
Verbraucher, senkt die Wallbox den Strom und stoppt nach der normalen Regel für
Unterdeckung; eine laufende Wärmepumpe läuft weiter. Fehlt die Messung der
Wallbox oder ist sie veraltet, bleibt es bei der vollen Buchung.

Ein eingeschalteter Heizstab, der bei heißem Wasser nichts zieht, bucht 0 W.
Sein Relais bzw. Sollwert bleibt auf der Startschwelle eingeschaltet, solange
die Sonne nach dem Haus einen Anteil für ihn liefert. Schließt das Thermostat
nach dem Abkühlen, heizt er sofort weiter; der Hausverbrauch steigt, und die
Wallbox regelt im nächsten Takt auf den gemessenen Rest herunter. Öffnet das
Thermostat wieder, regelt die Wallbox hoch. Als eingeschaltet gilt der Heizstab
nur mit gültiger, frischer Heizstab-Messung und einem eingeschalteten Relais
oder einem bestätigten Sollwert über 0 W. Reicht die Sonne beim Schließen des
Thermostats nicht für die Nennleistung eines Shelly-Relais, schaltet das Relais
über die gewohnte Ausschaltlogik aus.

Ein laufender Heizstab weicht dem Gerät, das in der Verbraucherreihenfolge vor
ihm steht, aber nur so weit dieses wirklich Leistung nimmt. Steht die Wallbox
vor ihm, gilt seine Leistung aus Sonne für das Auto als frei: Das Auto bekommt
sein Angebot und startet nach der gewohnten Wartezeit, während der Heizstab noch
läuft. Ab dann zieht E3DC-Control die gemessene Ladeleistung vom Sonnenanteil
des Heizstabs ab. Ein stufenloser Heizstab regelt nach dem Wolkenpuffer
herunter, ein Shelly-Relais schaltet einmal aus. Ein volles oder wartendes Auto
nimmt nichts, der Heizstab läuft dann weiter. Ebenso kann die Wärmepumpe neben
einem laufenden Heizstab starten, wenn sie vor ihm steht. Steht der Heizstab
vor dem Auto, sinkt das Auto bis auf den Mindeststrom oder pausiert nach der
gewohnten Stopplogik. In der Handstellung „Voll“ und mit einer
Pre-Dump-Freigabe weicht der Heizstab nicht; das Auto bekommt dann nur, was
neben ihm übrig bleibt.

Die Freigabe endet über die gewohnte Ausschaltlogik: wenn der Überschuss nicht
mehr reicht (Sonnenanteil plus Wolkenpuffer; ein Heizstab ohne Last ohne
Sonnenanteil sofort), an der Notstromreserve und bei Nutzer-Aus. Unter dem
Mindest-SoC des Heizstabs bekommt ein laufender Heizstab keinen Wolkenpuffer
aus dem Akku. Die bestehende Speicherregelung bleibt unverändert.

Auch die Wärmepumpe zählt unter der neuen Speicherregelung nur mit ihrer
gemessenen Leistung, genau einmal. Solange sie steht, hält E3DC-Control für sie
nichts zurück: Wallbox, Heizstab und Akku nutzen die Leistung weiter, auch im
Pre-Dump. Die Wärmepumpe bekommt nur mitgeteilt, wie viel Leistung nach der
eingestellten Verbraucherreihenfolge für sie frei ist. Ob und wann sie damit
startet, entscheidet der Energy Manager mit seinen Temperaturen, Wartezeiten
und Mindestlaufzeiten. Es gibt kein Startangebot mit Frist und keine Wartezeit
nach einem nicht genutzten Angebot.

Steht die Wärmepumpe in der Reihenfolge vor der Wallbox, gilt die Leistung
eines ladenden Autos für sie als frei. Läuft sie an, steigt der gemessene
Verbrauch, und die Wallbox regelt auf den Rest herunter: Das Auto lädt
langsamer oder pausiert nach der gewohnten Stopplogik. Steht die Wallbox davor,
ist für die Wärmepumpe nur frei, was das Auto übrig lässt. Während einer
Phasenumschaltung der Wallbox beginnt kein neuer Start der Wärmepumpe.

Die Startseite zeigt diese Leistung als „Frei“. Sie ist nicht reserviert und
kann gleichzeitig von einem anderen Verbraucher genutzt werden.

Nach einem eigenen Schaltbefehl, der den letzten eigenen Befehl ändert (Relais
ein oder aus, Sollwert um mindestens 100 W), wartet der Heizstab-Dienst 1,5 s,
misst im selben Zyklus einmal nach und schreibt seinen Status erst mit dieser
Messung. So sieht der Speicher die eigene Last des Heizstabs gleich im nächsten
Takt als laufend und nicht als fremde Hauslast. Scheitert die Nachmessung,
bleibt die Messung ungültig; ein Sollwert zählt nie als Istleistung. Ein
wiederholter Befehl (etwa das Lebenszeichen der ELWA, auch bei heißem Wasser)
misst nicht nach.

Das Wallbox-Potenzial, das der Storage Manager als Anforderung des
Wallboxanteils im Verbraucherbudget ansetzt (`possible_power_w`), ist die Summe über alle aktiven Ladepunkte
(angesteckt, ladend, Sollstrom > 0 oder Leistung > 250 W): je Ladepunkt
max(6, min(32, Maximalstrom)) · 230 V · Phasen. Eine phasenumschaltfähige
Box zählt mit ihrem 3p-Potenzial, auch wenn sie gerade einphasig lädt, damit
das Budget eine spätere Hochschaltung nicht vorab deckelt; eine ausdrücklich
einphasige Versorgung oder ein einphasiges Fahrzeug aus dem Phasenvertrag
zählt einphasig. Fehlende Daten werden nicht erfunden: ein Ladepunkt ohne
Sollstrom zählt nicht; ohne Phasenmeldung gilt an einer festen Box eine
Phase, an einer umschaltfähigen Box ihr 3p-Potenzial.
Schieflast-, Hausanschluss- und Deckelgrenzen setzt der Wallbox-Manager
anschließend je Ladepunkt; den einphasigen Deckel mit Schieflast-Wächter
gibt es dabei nur an der openWB Pro.

Die Hausbasis ohne Wallbox bildet der Speicherregler aus dem E3DC-Hauswert,
indem er die frisch gemessene Leistung der externen Ladepunkte (openWB, go-e)
abzieht. Den Typ eines Ladepunkts übernimmt er aus der Konfiguration, bei
leerem oder fehlendem Eintrag aus der Veröffentlichung des Wallbox-Managers
(auch für eine automatisch erkannte zweite openWB). E3DC-Wallboxen haben einen
eigenen Messpunkt und werden nie vom Hauswert abgezogen, auch nicht bei mehreren
Boxen, vertauschten Plätzen oder einem aussetzenden E3DC-Wert. Eine Differenz
zwischen zwei Messwerten ersetzt keine Einzelmessung. Ist der Typ eines ladenden
Ladepunkts unbekannt oder die Messung eines externen Ladepunkts ungültig, wird
nichts abgezogen: Die Ladeleistung zählt dann zum Hausverbrauch, und der
Hausakku kann sie wie Hauslast decken, auch unterhalb von `wbminsoc`. Ein nicht
erkannter Ladepunkt ohne Ladung ändert nichts. Der Speicherzustand zeigt den
abgezogenen Anteil und den Grund.

Der Speicherregler verwendet die gültige Wallboxprobe aus dem gemeinsamen
Messbeleg direkt; ein zeitversetzter Hauswert entscheidet nicht über die
Messwertwahl. Meldet eine einzelne Probe weniger Leistung, folgt das
Wallbox-Budget im selben Zyklus.

In `PV + Akku bis Untergrenze` und in `Sofort bis Preislimit` ohne Preis- oder
Netzfenster gilt direkt über `wbminsoc` die Haltezone
(`doc/V4_Konfiguration_und_Regelung.md`, Akkustützung, Punkt 5), nicht in
`Akku bis Abfahrt`. Mit der neuen Speicherregelung (experimentell) lädt eine
Wallbox in `Sofort bis Preislimit` ohne eigenes Netzrecht beim Akku wie
`PV-Kurve ruhig`; laden alle gesteckten geregelten Wallboxen so, gilt keine
Haltezone (Punkt 9 dort).
Das Restbudget ist dort weiterhin PV minus alle laufenden Verbraucher ohne Abzug des
Kurvenbedarfs, der Stütz- und Startrahmen aus dem Akku entfällt, und die
laufende Wallbox wird höchstens mit ihrem batterieneutralen PV-Rahmen
gehalten; kurze Schwankungen überbrückt das Wolken-Kontingent. Den
Laderahmen des Speichers verändert die Haltezone nicht. Der Vertrag
`wallbox_wbminsoc_hold_zone` im Wallbox-Rahmen nennt das PV-Budget der
Wallboxgruppe im Band (`budget_w`, gültig solange `active` gilt und `ts`
höchstens `max_age_s` = 15 s alt ist); der Wallbox Manager regelt im Band
einschließlich der Untergrenze danach und rechnet dort kein eigenes Budget.
Diagnose: `wallbox_wbminsoc_hold_zone` im Budget.

Setzt die Entscheidung eines Zyklus die Akkustützung der Wallbox – in der
Haltezone, in der PV-only-Klasse unter dem Kurvenkorridor oder nach einer
Anhebung von `wbminsoc` während der Ladung, jeweils nicht autorisiert –,
stehen Freigabe und Grund (`battery_support_authorized`,
`battery_support_reason`) im selben Zyklus im veröffentlichten Wallbox-Rahmen.
Ohne solche Setzung fehlen beide Felder; der Wallbox Manager nutzt dann seine
eigene Kurvenklasse.

Wärmepumpenleistung wird aus `energy_decision_latest.json` übernommen und in den
Livewerten als `WP_Power` geführt. Wenn der Hausverbrauch die WP bereits enthält,
wird `Home_Power_Raw` behalten und `Home_Power` bereinigt. Dadurch erkennt der
Storage Manager Pre-Dump- und Kurvenlasten, ohne die Wärmepumpe doppelt zu
zählen.

### Wallbox-Budget, Netzbezug und Ausgang

Ein zentraler Wattvertrag bindet die je Wallbox finanzierte Quelle, das
physische Stromquant und den finalen Aktorauftrag. Echter Netzbezug wird pro
frischem Netzpunkt-Snapshot gruppenweit genau einmal in den Wh-Wächter
übernommen; ohne Netzbezug kann nur eine frisch belegte Überschreitung des
autorisierten Wallboxbudgets zählen. Die Abregelung folgt Stromstärke,
gegebenenfalls Phasenwechsel und erst zuletzt Stopp. Treiber übersetzen den
finalen Auftrag, treffen aber keine eigene Lade- oder Speicherentscheidung.
Eine fehlende oder veraltete Messung erzeugt weder Zusatzbudget noch eine
erfundene Leistung.

Eine zentrale Prioritäts- oder Schutz-Null versiegelt den Strom- und
Phasenausgang für den Zyklus. EFY-Herstellerautonomie, direkt kommandierbare
Phasen und elektrische Phasenreserve bleiben getrennt; eine physisch bestätigte
einphasige EFY-Umschaltung wird nicht behauptet. Nachgelagerte Legacy- oder
Treiberrampen begrenzen ein bereits zentral entschiedenes Ziel nicht erneut.
Eine Erhöhung bleibt an frischen Gerätezustand, verfügbares Budget und
Schutzgrenzen gebunden. Reale flexible Verbraucherlast, gebundener Startvorgang
und bloßer Startwunsch werden getrennt bilanziert, damit eine inaktive
Wärmepumpe nicht dauerhaft Wallboxbudget reserviert.

Wird ein einzelner unplausibler Messwertsatz aus Sicherheitsgründen verworfen,
kann das Wallboxbudget kurz `0 kW` anzeigen. Das ist nicht automatisch ein
Ladeabbruch; mit dem nächsten gültigen Messwertsatz wird neu geregelt.
Wiederholte Nullwerte bleiben ein Diagnosehinweis.

### Hausanschluss und Wallbox-Budget

Das gemeinsame Wallboxziel wird in allen von E3DC-Control geführten Lademodi
durch die konfigurierte Hausabsicherung abzüglich Wallbox-Reserve begrenzt.
In `Aus / autonom` muss dieselbe Grenze in der Wallbox beziehungsweise im
Ladeprofil hinterlegt sein, weil E3DC-Control dort nach der Übergabe keine
Strombefehle mehr sendet. Optionale Grenz- und Reservewerte je Phase werden
phasenbezogen angewendet; bei unbekannter einphasiger Zuordnung gilt der
ungünstigste Fall. Die Reserve bildet den statisch konfigurierten Abstand für
andere Verbraucher. Für den Gruppen-Phasenclamp bleibt eine aus Wirkleistung
durch `P/230` abgeleitete Stromangabe rein diagnostisch; nur der einphasige
Deckel der openWB Pro nutzt den Bezug je Netzphase aus dem Netzzähler des E3DC (Wurzelzähler)
geteilt durch die Wechselrichter-Spannung als freigegebene Messbasis (siehe
`doc/Native_Wallbox.md`). Das Speicherbudget bleibt für die Wallbox bindend;
die eigene, im Hauswert nachlaufende Ladeleistung kann es für einige Zyklen
einbrechen lassen, weil die Speicherseite die Wallboxleistung erst mit dem
nächsten Messrahmen aus dem Hauswert herausrechnet. Das Startfenster des
Wallbox-Managers hält das Stromangebot der openWB Pro über solche Einbrüche
hinweg (kein 0 A aus Budgetgründen im Fenster).

Die Hausabsicherung stammt aus dem E3DC oder aus der Nutzereingabe. Ein
niedrigerer Nutzerwert gilt unmittelbar; ein höherer Wert überschreibt den
E3DC-Wert erst nach ausdrücklicher Bestätigung. Fehlen beide Werte, ist
Netzladen nicht möglich. Für PV-Laden der Wallbox bleiben 35 A je Phase als
Ersatzrahmen; dieser gibt einphasiges Laden über 20 A nicht frei. Auch ohne
Nachladen bleibt die Notstromreserve gegen Entladung geschützt. Netzladen des
Speichers richtet sich allein nach den Phasenwerten des E3DC-Leistungsmessers;
ein fehlender oder ungültiger Netzwert verhindert es nicht, und eine Abweichung
zwischen Netzwert und Zählersumme bleibt ein Hinweis ohne Regelwirkung.
Mehrere Ladepunkte teilen diesen Phasenrahmen ohne pauschale Gleichteilung. Ein
gebundenes einphasiges Fahrzeugprofil bestimmt die reale Lastphase; ohne
Fahrzeugbeleg bleibt die feste Wallboxtopologie maßgeblich.

Wird `wbminsoc` während der Ladung über den aktuellen Speicher-SoC angehoben,
endet die Akku-Unterstützung im selben Zyklus. Nur das batterieneutrale
PV-Budget darf die Ladung weiterführen; unterhalb der phasenabhängigen
Mindestleistung wird gestoppt. E3DC-Control ergänzt das Wallboxbudget nicht
durch einen allgemeinen Start-Hold; für den Start gelten der vorhandene
Quellenrahmen und die bestehende Verbraucherzuteilung.

### Pre-Dump, Direktvermarktung und Zusatzwechselrichter

Im bisherigen Sonnenmodus bleibt der batterieneutrale PV-Überschuss ein
Wallbox-Mindestrahmen. Das Storage-Budget autorisiert ausschließlich darüber
hinausgehende Leistung; Pre-Dump liefert diese Batterieentladung als
typisierten, frischen `predump_discharge_add_contract_v1`, damit PV-Anteil und
Entladezusatz nicht doppelt gezählt werden. Die Verbraucherpriorität weist einen
nicht vollständig finanzierbaren Wärmepumpen-Startwunsch samt tatsächlichem
nachrangigem Empfänger aus.

Eine unvollständige oder rein beschreibende Direktvermarktungstrajektorie
verdrängt die Standard-PV-, Standard-SoC- und kWh-Prognose nicht. E3/DC-only
verwendet Erzeugung eines Zusatzwechselrichters ohne ausdrücklich freigegebene
AC-Speicherroute nicht als internen DC-Laderahmen. Bei aktiver
Direktvermarktung verlangt der WB-Entladungsschutz zugleich frische gemessene
Fahrzeuglast; Netzladen der Wallbox benötigt eine eigene aktuelle Freigabe.
Weder Anzeige noch Wallboxfreigabe erzeugen einen zweiten RSCP-Ausgang.

## 5. Pre-Dump

Pre-Dump entlädt nicht sofort am Fensteranfang mit maximaler Leistung. Der
Manager berechnet aus Restenergie und Restzeit eine Zielrampe bis zum
Kurvenstart:

```text
nötige Entladung = verbleibende Pre-Dump-Energie / verbleibende Zeit
```

Lokale Verbraucher haben Vorrang. Netz-Dump wird nur als Fallback genutzt, wenn
das Ziel sonst nicht mehr erreichbar ist und die Einspeisegrenze noch Luft hat.
Am Pre-Dump-Minimum wird keine normale Hausversorgung blockiert.
Führt die neue Speicherregelung (experimentell) den Speicher, begrenzt die
Zielrampe Wärmepumpe, Heizstab und Netz-Dump, nicht das Auto: Eine freigegebene
Wallbox lädt bis zum Ziel mit vollem Strom (`Pre_Dump.md`, Verbraucherbudget).

## 6. Headroom nach Kurvenstart

Nach Kurvenstart ist Pre-Dump beendet. Der Headroom-Pfad darf dann weiter
Speicherplatz sichern, aber zuerst über Kurvenunterkante, Oberkante und
EMS-Ladegrenzen. Aktive `DISCH`-Impulse sind ein eigener, begrenzter Pfad:

- `storage_headroom_discharge_enable = 0` verbietet aktive
  Headroom-Entladung.
- `storage_headroom_discharge_daily_limit_pct` begrenzt die Tagesenergie.
- `storage_headroom_discharge_cooldown_min` erzwingt eine Mindestpause zwischen
  Impulsen.

Der aktive Zustand heißt `parallel_headroom_discharge`. Er ist nur erlaubt,
wenn PV läuft, Exportraum vorhanden ist, der SoC oberhalb der aktuellen
Kurven-Unterkante liegt und kein stärkerer Besitzer wie Abregelschutz,
Wallboxladung oder Kurvenladung Vorrang hat.

## 7. Abregelschutz

Abregelschutz greift bei echtem Druck:

- Einspeisung über Zielkante,
- live gemeldetes E3DC-Derating,
- DC-Leistung oberhalb der Wechselrichterleistung,
- physikalisch nicht nutzbarer Überschuss.

Der Zielwert ist die konservative Kante: konfiguriertes Einspeiselimit,
E3DC-Livewert und Puffer. Wenn kein Druck mehr besteht, fällt der Manager zurück
auf ruhige Kurvenführung.

## 8. Preislogik

Preislogik ist bewusst getrennt:

- Der Negativpreis-Boost ist ein Zusatz im Marktpfad und startet nur mit
  expliziter Freigabe bei negativem Gesamtpreis und geöffnetem Marktpfad.
- Wallbox-Slots werden durch den Wallbox-Scheduler geplant.
- Unbekannte externe Dauerlasten werden nicht geraten. Wenn eine Wallbox,
  Wärmepumpe oder ein großer Verbraucher regelrelevant sein soll, muss seine
  Leistung eingebunden oder geplant sein.

## 9. Direktvermarktungs-Tagesplan

Bei aktiver Direktvermarktung besitzt jeder 15-Minuten-Abschnitt des Tages eine
Planbedeutung:

- **PV-Speichern** erlaubt ausschließlich den zum Slotvertrag passenden
  Ladepfad.
- **Speicherplatz halten** setzt einen Ladeblock mit 0 W; Entladen für
  Hausverbrauch bleibt offen.
- **Verkaufen** darf nur mit wirtschaftlicher Freigabe, verfügbarer Energie,
  gültigem Netzpunktvertrag und SoC oberhalb der Notstromreserve wirken.
- **Hausversorgung / NORMAL** ist ein passiver AUTO-Abschnitt ohne
  Speicherbremse.

Nach dem letzten PV-Speicherabschnitt bleibt ein künftiges Verkaufsfenster
allein kein Grund, den Speicher zu halten. Andere Storage-Manager-Entscheider
wie Pre-Dump, Preis-Netzladen oder Lastspitzenbegrenzung können weiterhin
Vorrang erhalten. Ein nicht freigegebener Kandidat bleibt Diagnose und erzeugt
keinen RSCP-Ausgang.

## 10. Peak Shaving am Netzbezug

`peak_shaving_enable = 1` schützt den mittleren Netzbezug in festen
Zähler-Viertelstunden. Der reine Policy-Baustein integriert nur frische,
lückenlose Netzpunktmessungen und liefert einen Kandidaten an den zentralen
Storage Manager.

- Beim Begrenzen und Halten bleibt E3/DC in AUTO; die Regelung setzt einen
  Lade- oder Entladerahmen und fordert keine Netzeinspeisung an. Für dessen
  Schreibweise über `POWER_SETTINGS` gilt Abschnitt 3.1.
- Unterhalb der Speicherschwelle rechnet E3DC-Control alle 30 Sekunden genau
  eine Zahl aus dem Netzbezug der laufenden Viertelstunde: bisherige Grenze plus
  mittlerer Netzbezug des Takts minus zulässiger Restbezug, beim Nachladen
  zusätzlich minus wirksame Ladeleistung. Ab 300 W ist sie die Entladegrenze,
  darunter hält 0 W den Puffer, negativ ist sie der Spielraum für die
  freigegebene Netz-Nachladung. Die gemessene Akkuleistung geht in die
  Entladegrenze nicht ein.
- Maßgeblich ist der Mittelwert der Viertelstunde. Der momentane Netzbezug darf
  deshalb zeitweise über der Grenze liegen, solange die Viertelstunde reicht;
  der Speicherstatus nennt den Stand. Ein Lastsprung wirkt bis zum nächsten
  Takt ungekappt und wird, außer im letzten Takt, in derselben Viertelstunde
  ausgeglichen. Nach der Spitze sinkt die Entladegrenze je Takt um höchstens
  den zulässigen Restbezug.
- Die Leistungshysterese ist die kleinste Änderung der Entladegrenze, die
  SoC-Hysterese hält die Pufferzone ruhig. Der Sicherheitsabstand deckt
  Messabweichungen und einen Lastsprung im letzten Takt der Viertelstunde.
- Halten und Begrenzen haben denselben Vorrang: Sie gelten vor jeder anderen
  Entladung. Laden, Netzladen, Notstrom- und Reserveschutz, die
  Speicheruntergrenze der Wallbox, das Warten auf Unwetter-Netzladen sowie
  Handaufträge gehen vor, eine strengere bestehende Entladegrenze bleibt
  erhalten. E3DC-Control wendet im Vergleichsbetrieb denselben Vorrang auch
  bei Pre-Dump, Direktvermarktung und bestätigter geplanter Last an. Eine
  strengere Preisstütze oder ein Markt-Halt mit 0 W bleibt bindend.
- Der Lastspitzenpuffer liegt oberhalb der physischen Notstromreserve.
- Oberhalb der Speicherschwelle entlädt E3/DC in AUTO frei. Für lange Spitzen
  mit mehr Akkureserve die Speicherschwelle höher setzen.
- Bei einer zu großen Messlücke begrenzt der Pfad nicht; unterhalb der
  Speicherschwelle bleibt der Puffer stehen. Er beginnt erst an einer neuen
  festen Viertelstundengrenze.
- Netz-Nachladung des Puffers benötigt
  `peak_shaving_grid_recharge_enable = 1`, verwendet vorübergehend den
  angeforderten Netzlademodus und bleibt zusätzlich an lückenlose Historie,
  Viertelstundenraum, Hausanschluss und Hardwarelimit gebunden.

`peak_shaving_enable = 0` ist neutral und erhält keine Regelhoheit.

## 11. Ausgabedateien

| Datei | Inhalt |
|---|---|
| `storage_plan.json` | Plan, Zielkurve, Headroom, Pre-Dump, Prognosewerte |
| `storage_manager_state.json` | aktueller Speicherzustand, Auftrag, Diagnosewerte |
| `peak_shaving_interval_state.json` | aktueller Viertelstundenstand, Messabdeckung und Lastspitzenkandidat |
| `direct_marketing_daily_report.json` | zusammengefasster Direktvermarktungs-Tagesplan und Ausführungsstatus |
| `predump_consumer_plan.json` | Pre-Dump-Verbraucherbudget |
| `energy_decision_latest.json` | Wärmepumpen-/Heizstabentscheidung |
| `wallbox_native.json` | Wallboxstatus, Budget, Modus, Messwerte |
| `storage_decisions*.jsonl.gz` | komprimierte Entscheidungsdiagnose |

## 12. Diagnosefragen

Bei Auffälligkeiten zuerst diese Reihenfolge prüfen:

1. Welcher Besitzer steht im Storage-Entscheidungslog?
2. Wurde ein harter Modus (`GRID`, `DISCH`, `IDLE`) sauber begründet?
3. Stimmen `Home_Power_Raw`, `Home_Power`, `WP_Power` und Wallboxleistung?
4. Ist die Kurve selbst gewandert oder nur der EMS-Auftrag?
5. Reagiert der E3DC sichtbar auf gesetzte EMS-Grenzen oder lädt er autonom?
6. Ist `Headroom-Reserve max` nur ein Diagnoseband, oder gibt es wirklich
   `Pre-Dump-Bedarf` beziehungsweise `parallel_headroom_discharge`?
7. Ist ein Direktvermarktungsabschnitt aktiv und freigegeben oder nur ein
   künftiger beziehungsweise diagnostischer Kandidat?
8. Ist die Lastspitzen-Viertelstunde lückenlos belegt und liegt der Puffer
   oberhalb der Notstromreserve?

### Trainingsbasis der Verbrauchsprognose

Das Verbrauchsmodell lernt aus den vollständigen Minutenhistorien der letzten
30 Tage und ergänzt sie um den laufenden Tag aus der RAM-Disk. Das entspricht
der Aufbewahrung der Tagesdateien und enthält bei vollständiger Historie jeden
Wochentag mindestens viermal. Unvollständige Tage, größere Messlücken, grobe
Leistungsausreißer und Abschnitte mit unbekanntem Wallboxanteil werden verworfen.
Gemessene Leistungen werden genau einmal integriert. Fehlt das bereinigte
Hausfeld, wird das Intervall als `home_missing` verworfen. Der Hausrohwert
ersetzt es nicht. Zeitplätze folgen dem tatsächlichen Zeitpunkt; beide Stunden
der Winterzeitumstellung bleiben getrennt, das Stundenmerkmal bleibt lokal.

Als Temperaturmerkmal dienen gemessene Außentemperaturen aus der Historie oder
dem Wärmepumpenarchiv sowie tatsächlich vorhandene Temperaturmessungen der
Klima-Historie. Liegen für weniger als 80 % der gültigen Intervalle Messungen vor,
fehlt ein gelernter Wochentag in diesen Messungen oder ist die Temperatur ohne
Variation, lernt das gesamte Modell ohne Temperaturmerkmal. Fehlende Werte
werden nicht durch eine konstante Temperatur ersetzt. Künftige Wetterwerte
werden ausschließlich für die Vorhersage verwendet. Das Training ist jede Nacht
ab 03:00 Uhr Ortszeit fällig. E3DC-Control prüft die Fälligkeit zu jeder vollen
Stunde am Trainingszeitpunkt des geprüften Modells und holt ein verpasstes
Training zur nächsten vollen Stunde nach; ein Dienstneustart wiederholt ein
erledigtes Training nicht. Fehlt ein prüfbares Modell, ist sein
Trainingszeitpunkt unlesbar oder liegt er mehr als einen Tag in der Zukunft, ist
das Training sofort fällig. Im HA-Standby startet das nächtliche Training
nicht. Nach jedem erfolgreichen Training, nächtlich oder ausdrücklich gestartet,
rechnet E3DC-Control die Verbrauchsprognose sofort mit dem neuen Modell neu.
Scheitert diese Neuberechnung, bleibt das Training gültig; die Ausgabe des
Trainings nennt das, und der nächste Prognoselauf rechnet neu. Ein vorhandenes
älteres Modell ohne diese Trainingsdiagnose wird bei der nächsten Prognose neu
trainiert. Ein Modell mit noch unvollständigen Wochentagen erneuert das
nächtliche Training. Ein fehlgeschlagenes Neutraining wird als
ausstehend diagnostiziert. Nach einem fehlgeschlagenen oder abgebrochenen Versuch
aus der Prognose oder dem nächtlichen Training ist ein neuer Versuch frühestens
nach sechs Stunden möglich; beide teilen diese Sperre. Scheitert ein Training,
bleibt die Verbrauchsprognose erhalten, solange das bisherige Modell nutzbar ist.
Ohne nutzbares Modell entfernt E3DC-Control sie; nach einem Versuch des
nächtlichen Trainings veröffentlicht es das Historienprofil sofort wieder,
wenn genügend Verlauf vorliegt.
Gleichzeitige Prognoseprozesse prüfen die Identität des veröffentlichten Modells
und reservieren den Versuch unter derselben Dateisperre. Der Versuchszustand liegt
flüchtig unter `/var/www/html/ramdisk/ml_training_attempt.json` und gehört nicht zum
Modellstore oder Backup. Nach einem Neustart fehlt die Datei; ein neuer Versuch ist
dann erlaubt. Beschädigte Inhalte sperren nicht. Spezialdateien bleiben unverändert
und werden als `attempt_state_unusable` diagnostiziert. Ein erfolgreiches Training
löscht den regulären Versuchszustand erst nach sicherer Veröffentlichung;
ein ausdrücklich gestartetes Training bleibt jederzeit möglich.

Bei Temperaturmodellen verwendet jeder Vorhersageplatz zuerst die vorhandene
Wetterprognose, bei Lücken das beim Training gemessene Mittel derselben lokalen
Stunde. Fehlt ein Stundenmittel, gilt das gemessene Gesamtmittel des Trainings.
Quelle und Anzahl dieser Messwerte sind im hashgeschützten Modell gespeichert.
`forecast_temp_source` weist die verwendete Quelle je Platz aus.
`temperature_diagnostics` zählt die Quellen und nennt einen Rückfallgrund.
Betroffene Haus-, Wärmepumpen- und Klimaprognosen tragen dann das
Qualitätskennzeichen `model_temperature_fallback`; die Modellquelle bleibt
`verified_ml_model`. Ein unvollständiges älteres Temperaturmodell wird erneuert;
bis dahin ist nur ein vorhandenes gemessenes Gesamtmittel oder der ausgewiesene
Historienrückfall zulässig.

Die Plausibilitätsprüfung begrenzt grobe Ausreißer der Haus-Modellausgabe vor
der Bias-Korrektur. E3DC-Control berechnet den Bias aus Ist-Verbrauch und
Tagessumme unmittelbar vor dem Bias: beim Haus im Standardpfad nach der
Plausibilitätsprüfung, im bisherigen Pfad davor, bei der Wärmepumpe vor der
Korrektur. Das Bewertungslog enthält diese Bezugsgrößen zusätzlich zur
weiterhin bewerteten ausgegebenen Prognose. Bis drei gültige neue Tage je
Verbrauchsart vorliegen, verwendet das System das bisherige Verhältnis.
Die Wärmepumpen-Plausibilitätsprüfung bleibt
unverändert. Die Grenze `ml_home_daily_cap_kwh` (Standard 24 kWh) beschreibt
die Obergrenze der Referenzbasis, keine Grenze der ausgegebenen Prognose und
keine Leistungs- oder Schutzgrenze des Speichers. Der Validator berät bei Werten
unter 8 oder über 80 kWh, ohne sie zu sperren.

Im Config-Editor stellt „Bisheriges ML-Training verwenden“
(`ml_training_legacy_source=1`, Standard aus) Trainingsquelle, Temperaturbehandlung
und Reihenfolge der Haus-Korrekturen auf das bisherige Verhalten zurück. Ein
Wechsel trainiert das Modell bei der nächsten Prognose neu.
`ml_prediction.json` und `ml_consumption_eval.json` enthalten unter
`training_diagnostics` das Fenster, die Wochentage (0 = Montag bis 6 = Sonntag)
sowie Quelle und Abdeckung der Temperatur. `ml_prediction.json` nennt außerdem
Trainingszeitpunkt (`model_trained_at`, Ortszeit) und Kennung (`model_identity`,
SHA-256 des geprüften Manifests) des geladenen Modells; ohne geprüftes Modell sind
beide `null`. `retraining` zeigt einen offenen oder fehlgeschlagenen
Trainingsversuch (`running`, `failed`, frühester nächster Versuch) sowie eine
Nachschulung während derselben Prognose (`success`); leere Felder bedeuten, dass
kein Versuch offen oder fehlgeschlagen ist. Unter `corrections` sind Bias,
Hausdeckel und Reihenfolge getrennt sichtbar. Der Diagnose-Export „Prognose“
enthält beide Dateien. Notstromreserve, Hausanschluss und Gerätefreigaben
werden durch diese Prognoseeinstellungen nicht verändert.

### Netzphasen und Wärmepumpenlage

Die Netzphasen werden über die eindeutige ROOT-Rolle des E3DC-Leistungsmessers
zugeordnet. Ein gültiger Wurzelzähler-Eintrag übersteuert diese Rolle.
Fehlt eine Phase oder die eindeutige Rolle, startet keine neue Wallboxladung;
eine laufende Ladung nutzt die vorhandene Datenfrist von 60 Sekunden.
Der Hinweis nennt die Quelle. Aus Netzsaldo oder Hausverbrauch werden keine
Phasenwerte ersetzt. Der Speicher regelt weiterhin mit dem EMS-Netzwert.
Die Wärmepumpenlage ist mit `storage_home_wp_split` festgelegt: `include`
zählt sie im Hauswert, `separate` über einen eigenen Zähler außerhalb des
Hauswerts. Altwert `auto`, leer und unbekannt gelten als `include`. Ohne
WP-Einzelmessung bleibt der Hauswert einschließlich WP erhalten.

### Wallbox unter wbminSoC (neue Speicherregelung)

Ein stehendes und ein
ladendes Auto bekommen den verfügbaren Sonnenanteil, also PV nach dem Haus und
dem Ladeanspruch des Akkus; die eigene Ladeleistung zählt dabei genau einmal.
Nach einer Wolke steigt der Ladestrom wieder mit der Sonne. Der Akku lädt
dadurch langsamer, als wenn das Auto auf seiner bisherigen Leistung bliebe.
Dasselbe gilt in `PV-Kurve ruhig` unter dem Korridor, wenn das
Wolken-Kontingent verbraucht ist. Das Auto startet aus Sonne nach
60 Sekunden tragendem Budget mit dem 1,1-Fachen seiner Mindestladeleistung.
Der Kern gibt unter wbminSoC keinen regulären Akkuanteil frei; die
Übergangshysterese und die Entladesperre an der Notstromreserve bleiben.
Beim Herunterregeln sendet die Wallbox-Regelung einen neuen Strom, sobald
das Ziel um mindestens eine ganze Ampere-Stufe sinkt (oder die Netzkorrektur
über 300 W greift). Einen kleineren Rückgang trägt kurz der Hausakku, auch
unter wbminSoC; das hält den Ladestrom bei knappem Budget ruhig.
