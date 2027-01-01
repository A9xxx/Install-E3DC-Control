# Börsenpreis-Optimierung und Negativpreis-Boost

Diese Dokumentation trennt bewusst zwei Dinge, die in der Praxis oft vermischt
werden:

1. **Negativpreis-Boost:** Zusatz im Marktpfad für negative Gesamtpreise,
   explizit freigegeben durch den Nutzer.
2. **Normale Speicherstrategie:** Ladekurve, Prognose, Pre-Dump und Autonomie
   ohne Raten unbekannter Großlasten.

E3DC-Control öffnet über „Tarifvorschau“ in der Desktop-Navigation und im
Mobilmenü direkt die Vorschau unter „Netz & Tarif › Preisgesteuertes Laden“ (früher „Tarif & Strompreise“) im erweiterten
Config-Editor. Die gespeicherte Wahl der Editoransicht bleibt erhalten.

## 1. Marktpfad öffnen

Der Schalter **Marktpfad öffnen** (`grid_friendly_mode`, bis 5.5.8 „Netzdienlichen
Eco-Modus aktivieren“) gibt den normalen Marktpfad bei zeitvariablen Tarifen frei:
bei niedrigen Preisen laden oder den Speicher halten. Ohne freigegebenen
Verbraucher startet nichts; die Freigaben stehen im Config-Editor bei
„Preisbewusste Verbraucher“. Eine Zeile am Schalter zeigt, wofür der Marktpfad
offen ist und welche Freigaben ohne ihn nicht wirken. Bei Festpreis gibt es keinen
Marktpfad, der Schalter ist dort ausgeblendet.

Der Schalter ändert den angezeigten Vertragspreis nicht. Den Börsenpreis-Index
berechnet E3DC-Control aus den Börsenpreisen der nächsten 48 Stunden (100 =
niedrigster, 0 = höchster Börsenpreis; negative Börsenpreise ergeben 100). Bei
Festpreis und Zeittarifen zeigt das Dashboard ihn an, sobald Börsenpreise
vorliegen. Im Ladeplan der Wallbox nutzt ihn dort der Schalter **Niedrigen
Börsenpreis bevorzugen**. Bei dynamischem Tarif entfallen Anzeige und Schalter,
weil die Preiskurve dasselbe zeigt. Wärmepumpe und Heizstab folgen dem
Abrechnungspreis, der Speicher ebenso. Im Marktpfad gilt bei dynamischem Tarif eine
Viertelstunde zusätzlich als günstig, wenn ihr Abrechnungspreis im unteren Viertel der
Preisspanne des Planungszeitraums liegt, und im oberen Viertel als teuer.

## 2. Negativpreis-Boost

Der Negativpreis-Boost (`cheap_grid_boost_enable`) ist ein Zusatz im Marktpfad
für negative Gesamtpreise (Arbeitspreis einschließlich Netzentgelt, Umlagen und
Steuern). Er wirkt nur bei geöffnetem Marktpfad. Ist der Boost eingeschaltet und
der Marktpfad geschlossen, nennt die Konfigurationsprüfung das als Hinweis; der
Marktpfad öffnet sich nicht von selbst.

In jeder Viertelstunde mit negativem Gesamtpreis erzeugt der Marktplan einen
Auftrag „Negativpreis-Aufnahme“. Freigegebene Verbraucher nehmen dann zusätzlich
Netzstrom auf; jeder Verbraucher hat einen eigenen Schalter:

- **Speicher** (`cheap_grid_battery_enable`): lädt bis zum Speicherziel und hält
  danach. Das Speicherziel ist der kleinere Wert aus „Speicher max.“
  (`cheap_grid_battery_max_soc`) und Ladeziel minus erwarteter PV-Überschuss
  nach dem Fenster minus PV-Puffer (`cheap_grid_pv_buffer_pct`). Liegt der
  Ladestand schon darüber, hält der Speicher, ohne aus dem Netz zu laden. Ein
  neuer Netzladeauftrag beginnt erst, wenn der Ladestand um die Zielhysterese
  des Marktpfads unter das Ziel fällt. PV lädt beim Halten weiter.
- **Wallbox** (`cheap_grid_wallbox_enable`): lädt in allen geregelten
  Betriebsarten. Beobachten, Pause und die Ladepunktsperre bleiben unberührt.
- **Wärmepumpe** und **Heizstab** (`cheap_grid_heatpump_enable`,
  `cheap_grid_heater_enable`): einzeln freigebbar, ab Werk aus; ihre
  Mindestlaufzeiten gelten weiter. Einen Heizstab, der nur bei negativem
  Börsenpreis und nur mit eigenem Überschuss läuft, beschreibt
  `doc/V4_Konfiguration_und_Regelung.md`, „Heizstab nur bei negativem Börsenpreis“.

Notstromreserve, Hausanschluss je Phase und die Leistungsgrenzen gelten vor dem
Boost. Fehlen Preis, Ladestand oder Kapazität, gibt der Boost nichts frei: Bei
unbekanntem Speicherziel hält der Speicher, ohne aus dem Netz zu laden.

Dieser Block ist nicht die allgemeine Antwort auf unbekannte hohe Hauslasten.
Er arbeitet nur mit freigegebenen Verbrauchern.

Preisgrenze, Mindestdauer und Hysterese des früheren Preis-Boosts
(`cheap_grid_price_limit_ct`, `cheap_grid_min_duration_min`,
`cheap_grid_soc_hysteresis_pct`) entfallen. Gespeicherte Werte haben keine
Wirkung mehr; die Konfigurationsprüfung nennt gespeicherte Werte, die bisher anders wirkten.

## 3. Preis-Mindestmarge / Mindest-Preisvorteil

Die **Preis-Mindestmarge** (`market_min_margin_pct`) ist der Mindest-Preisvorteil,
den eine Netzladung des Speichers nach Wirkungsgrad, Akkukosten und
Sicherheitskorrektur bringen muss. Der Wert verhindert, dass das System wegen
winziger Preisdifferenzen unnötige Ladezyklen erzeugt.

Faustregel:

- 10 Prozent (Standard und Vorgabe des Ladeprofils „Wirtschaftlich“) decken
  typische Lade-/Entladeverluste und kleine Preisunsicherheiten ab,
- höhere Werte bevorzugen nur die wirklich günstigsten Stunden,
- niedrigere Werte reagieren aggressiver auf kleinere Preisunterschiede; die
  Profile „Ausgeglichen“ und „Komfort“ setzen 0 Prozent.

Das Feld ist nur im Ladeprofil „Eigene Einstellungen“ frei; die übrigen Profile
setzen es fest (Abschnitt 5, „Ladeprofil“). Für Octopus-Heat- oder EPEX-Nutzer
ist dieser Wert zugleich die Preistoleranz dafür, ob nur der günstigste Bereich
genutzt wird oder auch angrenzende Stunden als Folgefenster mitlaufen dürfen.

Den älteren Schlüssel `awreserve` (Preis-Reserve) wertet E3DC-Control nicht aus.
Der Config-Editor zeigt ihn nicht an; ein gespeicherter Wert bleibt erhalten.

## 4. Was die Preislogik nicht errät

E3DC-Control versucht nicht, aus unbekanntem Hausverbrauch automatisch auf eine
externe Wallbox, eine Fritteuse, ein Kochfeld oder eine andere Großlast zu
schließen.

Das ist eine bewusste Regel:

- Eine 11-kW-Dauerlast kann ein BEV sein, muss es aber nicht.
- Ein großer Speicher kann solche Lasten mehrere Stunden stützen, ein kleiner
  Speicher nicht.
- Ohne bekanntes Ende der Last ist nicht sicher berechenbar, ob das Halten des
  Speichers besser ist als Eigenverbrauch.
- Ein automatisches "Akku schonen bei hoher Hauslast" würde echte
  Eigenverbrauchsvorteile zerstören und könnte im Alltag falschen Netzbezug
  erzeugen.

Wenn eine Last regelrelevant sein soll, muss sie eingebunden oder geplant sein:

- Wallbox über nativen Treiber, openWB/evcc-Messwert oder Ladeplan,
- Wärmepumpe über Energy Manager, SG-Ready, Hersteller-API oder Messwert,
- Heizstab/Shelly über eigene Freigabe.

## 5. Speicher und günstige Preisfenster

Der Storage Simulator gibt die Ladekurve vor. Der Storage Manager darf
Preisfenster berücksichtigen, wenn alle Bedingungen passen:

- Preis-/Boost-Funktion ist aktiviert,
- Preisvorteil reicht inklusive Mindest-Preisvorteil,
- Ziel-SoC oder Boost-Ziel ist noch nicht erreicht,
- keine höhere Schutzlogik blockiert den Eingriff,
- Ladung aus Netz ist ausdrücklich erlaubt.

Bei Tariftypen mit festem Zeitfenster (z. B. Octopus Heat) ist das konfigurierte
Tarifzeitfenster die Regelgröße, nicht der Börsenpreis. Ein preisbasierter
Netzladevertrag des Speichers gilt bis zum Ende des günstigen Fensters, nicht
nur bis zum Ende des laufenden 15-Minuten-Slots.
Im günstigen Fenster lädt E3DC-Control zuerst ein Drittel des anfänglichen Energiebedarfs
mit voller zulässiger Leistung. Danach hält der Speicher und PV lädt frei.
Den Rest lädt E3DC-Control zum berechneten spätesten Start als Hauptblock.
Unterscheiden sich die Preise im Fenster, lädt E3DC-Control den Auftrag stattdessen als einen
Block in der billigsten Lage (Einzelheiten unten).
Der Speicher nimmt PV-Überschuss dabei ungedrosselt auf; nur fehlende Leistung
ergänzt E3DC-Control aus dem Netz. Ist das Ziel erreicht (Hysterese 1 SoC-Punkt, `market_target_hysteresis_pct`; kleinere Werte
werden auf 1 angehoben), wird im selben Fenster nicht erneut aus dem Netz
geladen: Der Speicher bleibt bis zum Fensterende entladegesperrt, PV lädt
weiter. Für den Marktpfad freigegebene Verbraucher (Wallbox über
`market_wallbox_enable`, nur für Ladepunkte in `Sofort bis Preislimit`;
Heizstab über `market_heater_enable`) bleiben bis zum Fensterende
freigegeben. Die Wärmepumpe gibt der normale Marktpfad nicht frei; sie
behält ihre Prognose-, PV- und Pre-Dump-Führung mit Taktschutz. Nur der
Negativpreis-Boost (Abschnitt 2) kann sie gesondert freigeben.

Beim Halten werden nachweisbare Nachladungen in günstigen Preisfenstern
berücksichtigt, sobald sie nach Wirkungsgrad, Akkukosten und Sicherheitskorrektur
einschließlich Mindestabstand und Mindestmarge günstiger sind als der aktuelle
Bezug. Der Speicher wird dann nur so lange gehalten, bis Bestand und rechtzeitig
nachweisbares Nachladen den teuren Bedarf decken. Das gilt auch für die Profile
„Wirtschaftlich“ und „Ausgeglichen“ bei Börsentarifen mit Preisunterschieden sowie
für „Komfort“.
Bei der Anrechnung späterer Nachladungen nimmt E3DC-Control den Sollbestandspuffer aus;
im Komfortprofil zieht es dafür keinen Sollbestandspuffer ab. Dieser
Sollbestandspuffer unterscheidet sich vom anfänglichen Drittel-Puffer: Der Ablauf
mit Drittel-Puffer, Halten und Hauptblock oder mit einem Block in der billigsten Lage gilt auch im Komfortprofil.
Beispiel: Bei 85 % Wirkungsgrad,
4 ct/kWh Akkukosten und 24,91 ct/kWh im günstigen Fenster kostet nachgeladene
Energie rund 33,3 ct/kWh; liegt der aktuelle Bezugspreis darunter, wird das
Nachladen nicht angerechnet. Eine negative Sicherheitskorrektur senkt diese
Ersatzkosten rechnerisch und kann Umladen auch dann auslösen, wenn es tatsächlich
teurer ist. Ein Prognosefehler vor dem ersten Nachladen ist nicht abgedeckt. Wird
ein eingeplantes Nachladen nicht ausgeführt, etwa weil E3DC-Control oder die
Verbindung zum E3DC ausfällt, fehlt dieser Ersatz, und in teuren Stunden kann
Netzbezug entstehen.

Der Netzladebedarf wird zeitgerichtet bestimmt: Er reicht nur bis zum nächsten
nutzbaren günstigen Preisfenster (gleicher Tarifpreis oder höchstens um die
Mindestmarge teurer); was dieses Fenster physisch liefern kann, wird
angerechnet. Die für das laufende Fenster erwartete PV-Erzeugung wird zuerst
berücksichtigt; aus dem Netz wird nur der Rest geladen, der zum Fensterende
noch fehlt, gedeckelt auf den freien Raum bis zum Ladeziel.
Für das Netzladen verwendet E3DC-Control einen gemeinsamen Ablauf: Der Speicher lädt ein Drittel des bei
Auftragsbeginn gebundenen Energiebedarfs mit voller zulässiger Leistung.
E3DC-Control behält den einmal bestimmten Drittel-Puffer bei sinkendem Restbedarf bei und
rechnet auch den Energiezuwachs aus PV darauf an. Anschließend verhindert es die Entladung
und PV lädt frei. Den Rest lädt der Speicher zum spätesten Start als
Hauptblock mit voller zulässiger Leistung; ein begonnener Hauptblock
kehrt nicht wieder in die Wartephase zurück. Für den spätesten Start plant E3DC-Control die
prognostizierte Restladezeit und zehn Minuten Hochlaufreserve vor der Zielzeit
ein. Die Zielzeit liegt 30 Minuten vor Fensterende; bei Fenstern unter
einer Stunde gilt stattdessen die halbe Fensterdauer als Zeitpuffer.
Liegen die Abrechnungspreise der Viertelstunden, in denen der Auftrag laden kann (von jetzt bis zum Ende eines Blocks, der zum spätesten Start beginnt), um mehr als 0,5 ct/kWh auseinander (typisch bei Börsentarifen), entfällt der Drittel-Puffer: E3DC-Control lädt den ganzen Auftrag als einen Block in der billigsten Lage des Fensters, spätestens zum spätesten Start. Die Lage legt es bei Auftragsbeginn einmal fest (bis dahin zeigt die Vorschau die jeweils billigste Lage nach aktueller Prognose); es zählen nur bekannte Preise im Fenster, und ein Block reicht nicht über eine Preislücke. Kann der Block zur gewählten Lage nicht beginnen, etwa wegen des Hausanschlusses, beginnt er, sobald es geht. Liegen diese Preise höchstens 0,5 ct/kWh auseinander (gleicher Preis, etwa bei Octopus Heat oder Spezialtarif), bleibt es bei Drittel-Puffer, Halten und Hauptblock. Steht der Speicher bis zur gewählten Lage an der Notstromreserve, bleibt die Entladung gesperrt und die Lage gebunden; die Statuszeile nennt dann neben dem Hinweis auf die Notstromreserve die geplante Ladezeit („Netzladen geplant um HH:MM“).
Der Speicher nutzt PV zuerst und lädt bei Überschuss oberhalb der zulässigen Netzladerate
ungedrosselt im Automatikmodus. Bei bereits erreichtem spätestem Start
beginnt direkt der Hauptblock. Ladeziel und Netzladejob leiten sich aus dem Sollbestand am
Fensterende ab: dem Bedarf bis zum nächsten nutzbaren Fenster zuzüglich der
Puffer. Beide bleiben während des Fensters stabil, auch wenn der Speicher
zwischenzeitlich aus PV oder Netz lädt; deckt der erwartete Bestand den
Sollbestand, wird nicht aus dem Netz geladen. Während des laufenden Fensters
wird die Hauslast nicht vom Speicherbestand abgezogen, weil der Speicher dort
nicht entlädt. Für die Ladedauer wird die gemessene Ladeleistung je Ladezustand verwendet.
E3DC-Control übernimmt Messungen nach Anlauf und Rampe der angeforderten Ladeleistung,
frühestens nach vier Minuten mit gleichem Netzladebefehl und
weniger als 200 W PV-Leistung. Sanfte Laderaten mit weniger als 300 W
Unterlieferung senken die Prognose nicht. Mindestens 300 W weniger als
angefordert oder eine Akkuantwort oberhalb der bisherigen Prognose liefern
neue Erkenntnisse über die Ladefähigkeit. Die gelernte Ladeleistung bleibt
bei einem Neustart des Dienstes erhalten und verfällt nach sieben Tagen.
Nach einem Neustart des Geräts rechnet E3DC-Control wieder mit den Startwerten der Ladeprognose.
Für die Restladezeit berücksichtigt es die gelernte Ladeleistung je Ladezustand einschließlich der
Drosselung kurz vor voll. Die
Prognose stellt Drittel-Puffer, Warten und Hauptblock beziehungsweise Warten und Block dar.
Für ein noch nicht begonnenes Netzladefenster und für die Wartezeit eines laufenden Fensters vor dem Hauptblock plant E3DC-Control mit der eingestellten Ladeleistung; der Restblock bleibt so in der Marktprognose sichtbar, auch wenn der Anschlussrahmen vorübergehend nicht nutzbar ist. Beim laufenden Laden begrenzt der frisch berechnete Anschlussrahmen die Leistung; veraltete oder fehlende Phasenwerte geben kein Netzladen frei.
Fehlen im laufenden Fenster beim Lesen der Messwerte nur die Phasenwerte oder die Akkuleistung, plant E3DC-Control ebenfalls mit der eingestellten Ladeleistung; außerhalb der Wartezeit wirkt ein gültiger Rahmen, auch ein kleiner. Ist die gesamte Messung ungültig oder zu alt, plant E3DC-Control bis zum nächsten Planlauf kein Netzladen.
Gerätegrenze, „Max. Laden“, Markt-Ladelimit und
Hausanschluss begrenzen die Ladeleistung. E3DC-Control löst die eigene gemessene
Akkuleistung und frisch gemessene geregelte Fahrzeuganteile jeweils einmal aus
den Phasenwerten. Die höchste verbleibende Grundlastphase begrenzt das
Akku-Netzladen; der ausführbare Akkuauftrag erhält Vorrang vor den Fahrzeugen.
Andere bereits enthaltene Verbraucher zieht E3DC-Control nicht erneut ab. Ohne gültige frische
Phasenwerte gibt E3DC-Control keinen Netzladestart frei.
Es zählt nur die Fehlmenge, deren späterer Bezugspreis
mindestens die effektiven Ladekosten erreicht (mittlerer Preis des Fensters
durch Wirkungsgrad plus Akkukosten plus Sicherheitskorrektur); als günstiges
Folgefenster gelten nur vom Ladeprofil erkannte, ausführbare Ladefenster, deren
Preis höchstens um die Mindestmarge über dem mittleren Preis des laufenden
Fensters liegt. Eine Gutschrift setzt vollständige Prognosen und Preise,
Ladefreigabe, verfügbare Leistung, freien Speicherraum und ausreichende Restzeit
einschließlich Sicherheitszeit voraus. Der spätere Auftrag muss seinen Bedarf
unabhängig von seiner eigenen Gutschrift belegen und das Startminimum an
Netzenergie erreichen. Ein positiver Rest unter dem Minimum bleibt als kleiner
Auftrag sichtbar und bedeutet keine vollständige Bedarfsdeckung. Für das
Ladeziel wird zusätzlich der notwendige Bestand ohne anfänglichen Vorrat
berechnet. Diese Vergleichsrechnung und die aus dem tatsächlichen Vorrat
geplante spätere Netzladung werden getrennt ausgewiesen; ein bereits höherer
Ladezustand verschiebt dadurch nicht das Ziel. Ein frisch nachgewiesener,
laufender Auftrag darf im selben Fenster auch unter dem Startminimum bis zum
Ziel weiterlaufen, spätestens bis zum Fensterende. Die Sicherheitszeit wird
für neue Starts und für die Zukunftsgutschrift abgezogen. Sie begrenzt die
als lieferbar angerechnete Energie zusätzlich zum Zielpuffer von 30 Minuten;
die Zeitabstände werden für die Zielzeit nicht addiert. Dieser mittlere Preis wird beim
ersten Plan im Fenster über alle zusammenhängenden Fensterslots gebildet und
bis zum Fensterende beibehalten; er wandert bei Börsentarifen nicht mit den
ablaufenden Slots, sodass Ladeziel und Netzladejob im Fenster stabil bleiben.
Nach erreichtem Ziel löst der bloße Verlust des Folgefensters (die
Bedarfsspur springt ohne neue Preisdaten zu einem späteren Fenster) keinen
zweiten Netzladestart im selben Fenster aus; wächst dagegen die Preisliste
(neu veröffentlichte Börsenpreise) und damit der echte Bedarf bis zum
nächsten günstigen Fenster, darf im laufenden Fenster nachgeladen werden.
Hinweis: Eine negative
Sicherheitskorrektur (`market_safety_correction_ct_per_kwh`) kann auch
Grundtarifstunden rechnerisch lohnend machen und erhöht damit das
Ladevolumen. Reicht das Ziel bis 100 %, weil der Bedarf bis zum nächsten
Fenster groß ist, kann danach PV eingespeist werden – das ist physikalisch
unvermeidbar. Solange der Speicher im Fenster gehalten wird, bezieht das Haus
seinen Verbrauch zum günstigen Preis aus dem Netz statt aus dem Speicher.

Bei Spezialtarifen mit Tagesplan und bei Octopus Heat werden günstige
Fenster aus den vollständig konfigurierten Tarifstufen bestimmt. Bei zwei
Stufen ist nur die untere günstig; Zwischenstufen zählen nur dann dazu, wenn
der Abstand zur höchsten späteren Stufe Wirkungsgrad, Akkukosten,
Sicherheitskorrektur und Mindestmarge deckt. Ein einheitlicher Tarif erzeugt
kein künstliches Preisfenster. Fehlende, ungültige oder widersprüchliche
Stufen geben keine Netzladung frei. Fensterende und Referenzpreis bleiben
innerhalb des Tarifsegments gebunden; eine Tarifänderung bindet die Referenz
neu. Prognosebedarf, Zielhysterese und Schutzgrenzen gelten weiterhin.
Börsentarife und die Verkaufspreisbewertung der Direktvermarktung behalten
ihre eigene Klassifikation. Die Entscheidungsvorschau liest beim Spezialtarif
den Tagesplan; leere Preisfelder gelten als nicht gesetzt. Alle Zwischenstufen
werden in der Vorschau einzeln bewertet. Ungültige Spezialtarif-Zeitpreise
oder fehlende Octopus-Pflichtpreise erzeugen eine beratende Warnung beim
betroffenen Feld; die Eingaben bleiben erhalten. Bei negativen Börsenpreisen
bildet die Entscheidungsvorschau die Regelung nur näherungsweise ab und weist
im Vorschauzeitraum darauf hin; der gesonderte Negativpreis-Boost ist nicht
enthalten. Für eine Tarifart, die der Marktpfad nicht unterstützt, zeigt sie
keine Entscheidung. Im Komfortprofil beendet
jeder Preiswechsel das bisherige Tarifsegment, auch wenn die nächste Stufe
noch unter dem Preislimit liegt. Dort wird ein eigener Ladejob mit neuem
Fensterende und eigenem Referenzpreis berechnet; das Komfortziel bleibt gleich.

Ohne belegte physische Ladeleistung entsteht kein Netzladeauftrag. Die
Marktobergrenze begrenzt eine frische Geräte-, BMS- oder eingestellte Nutzergrenze
nur nach oben. Die Mindestmarge wird am gewichteten Nutzen der tatsächlich
versorgten Defizitslots geprüft; ein einzelner Spitzenpreis reicht nicht.
Ein reiner Zielpuffer ohne belegten Mengennutzen eröffnet keinen neuen Auftrag.
Die Preisplanung bewertet die Frische des Livebilds und seiner Gerätegrenzen
zum Lesezeitpunkt. Ihre anschließende Rechenzeit zählt nicht zum Messalter;
bereits beim Lesen veraltete oder ungültige Proben geben keine Netzladung frei.
Die bestehenden Altersgrenzen und die Toleranz für Uhrabweichungen bleiben gleich.
Frisch nachgewiesene laufende Aufträge behalten ihren Fortsetzungsvertrag.
Schließt die Mengenprüfung einen Rest nach bereits erfolgter Netzladung, bleibt
der Speicher im selben Fenster gehalten; daraus entsteht kein neuer Start.

### Kosten und Mindestmenge der Speicher-Netzladung

Im Config-Editor unter **Netz & Tarif › Preisgesteuertes Laden → Details zur Speicher-Netzladung**
sind folgende profilunabhängige Werte einstellbar. Die Mindestmenge beträgt
standardmäßig 5 % der nutzbaren Kapazität ohne festen Sockel: bei 11,7 kWh
585 Wh, bei 35 kWh 1 750 Wh. Gespeicherte eigene Werte bleiben erhalten:

| Parameter | Schlüssel | Standard ohne Bestandswert | Sinnvoller Bereich |
|---|---|---|---|
| Akkuverschleiß | `market_degradation_ct_per_kwh` | 4 ct/kWh | mindestens 0 |
| Speicher-Wirkungsgrad (Laden und Entladen zusammen) | `market_roundtrip_efficiency_pct` | 85 % | 1 bis 100 % |
| Mindestmenge je Netzladeauftrag | `market_grid_charge_min_job_wh` | 0 Wh | mindestens 0 |
| Kapazitätsanteil der Mindestmenge | `market_grid_charge_min_job_pct` | 5 % | 0 bis 100 % |

Die Verschleißkosten je nutzbarer Kilowattstunde entsprechen den
Ersatzkosten geteilt durch die erwarteten Vollzyklen bis zum Lebensende und
durch die nutzbare Akkukapazität. Beispiel: 4.000 € ÷ (10.000 Vollzyklen ×
10 kWh) = 0,04 €/kWh, also 4 ct/kWh.

Fehlende oder leere Werte für Verschleiß und Wirkungsgrad verwenden weiterhin
`direct_marketing_degradation_ct_per_kwh` beziehungsweise
`direct_marketing_roundtrip_efficiency_pct`, sofern dort ein Wert gesetzt ist,
sonst den Standard. Ausdrückliche Werte einschließlich 0 bleiben erhalten;
0 % Wirkungsgrad wird in der Planung auf 1 % begrenzt. Leere Eingabefelder
zeigen den wirksamen Wert und seine Herkunft. Bloßes Öffnen oder Speichern
anderer Felder trägt keine abweichenden Standards ein. Bereinigung und Import
erhalten die vier Parameter. Unplausible Werte erzeugen beratende Warnungen,
keine Speichersperre; die Planung begrenzt Werte außerhalb ihres Bereichs.

**Mindestmenge = max(Wh-Wert, Kapazität × Prozent/100).** Kleinere Ladeaufträge
werden nicht ausgeführt. Es gilt die **aus dem Netz bezogene Energie je Auftrag**,
nicht die nach Wandlungsverlusten gespeicherte Menge. Bei 40 kWh Kapazität und
5 % beträgt das Minimum 2 000 Wh, auch bei einer Wh-Mindestmenge von 0.
Nur wenn beide Mindestwerte 0 sind, ist das Minimum aufgehoben. Die Schwelle
vermeidet kleine Ladeaufträge; ihre Einstellung löst selbst keine Ladung aus.

Die Ladekosten je später nutzbarer Kilowattstunde berücksichtigen den
Bezugspreis geteilt durch den Wirkungsgrad, zuzüglich Akkuverschleiß und
Sicherheitskorrektur. Die Mindestmarge kommt anschließend hinzu. Diese
Parameter ändern keine Freigaben oder Schutzgrenzen. Alle vier bleiben bei
jedem Profilwechsel unverändert; die bestehende Profilwirkung auf Marge,
Sicherheit, Mindestpreisabstand, Autarkie und Komfort bleibt erhalten.
Speichern ändert nur die Konfiguration. Die Parameter starten oder installieren
keinen Dienst; Einrichtung erfolgt über die Installationszentrale.

### Ladeprofil

Das Ladeprofil (`market_charge_profile`) legt fest, wie viel Netzstrom der
Speicher in günstigen Preisfenstern aufnehmen darf. **Wirtschaftlich** lädt
nur, wenn die Prognose ein Defizit zeigt und der spätere Bezug mindestens 10 %
teurer ist als die Ladekosten (Preis durch Wirkungsgrad plus Akkukosten).
**Ausgeglichen** lädt bei Defizit ohne Margenaufschlag. **Komfort** lädt im
Preisfenster bis zum Zielstand (höchstens „Speicher max.“), sobald der
Abrechnungspreis unter dem Komfort-Preislimit (`market_price_limit_ct`) liegt –
auch ohne Defizit; erwartete PV bis zum Fensterende wird zuerst angerechnet,
aus dem Netz kommt nur der Rest, und zwar am Ende des Fensters. Ohne eigenes
Limit gilt der Mittelpreis des Tarifs (Octopus Heat aus den festen
Tarifzeiten) beziehungsweise des gebundenen Preishorizonts. **Eigene
Einstellungen** gibt Marge und Sicherheitskorrektur frei. In jedem Profil
gelten Notstromreserve, Hausanschlussgrenze, Reserven und das Ladeziel;
fehlende Preis- oder Prognosedaten führen nie zu einer Freigabe. Beim Update
wird das Profil aus den vorhandenen Werten gesetzt: Standardwerte →
Wirtschaftlich, abweichende Werte → Eigene Einstellungen; das Verhalten ändert
sich dadurch nicht. Das Speicherziel des Negativpreis-Boosts bleibt davon
getrennt.

Wirksame Schlüssel:

| Schlüssel | Wirkung |
|---|---|
| `market_charge_profile` | Ladeprofil: `economic`, `balanced`, `comfort`, `custom` |
| `market_price_limit_ct` | Komfort-Preislimit in ct/kWh; leer = Mittelpreis des Tarifs |
| `market_comfort_max_soc_pct` | Komfort-Ziel „Speicher max.“; leer = Wert von `cheap_grid_battery_max_soc` (Standard 80 %). Ein länger hoher Ladestand beschleunigt die kalendarische Alterung. |
| `cheap_grid_battery_max_soc` | Obergrenze des Speicherziels im Negativpreis-Boost (Standard 80 %) |
| `market_min_margin_pct` | Mindestmarge (vom Profil gesetzt, frei bei Eigene Einstellungen) und Preistoleranz für das nächste Fenster |
| `market_safety_correction_ct_per_kwh` | Sicherheitskorrektur (vom Profil gesetzt, frei bei Eigene Einstellungen) |
| `market_autarky_horizon_buffer_wh` | Prognosepuffer im Sollbestand am Fensterende und in der Autarkieprüfung (Standard 500 Wh) |
| `market_target_hysteresis_pct` | Zielhysterese, mindestens 1 SoC-Punkt |
| `market_late_fill_safety_min` | E3DC-Control kürzt für neue Aufträge und die Anrechnung späterer Nachladungen die verfügbare Zeit vor Fensterende (Standard 15 min, mindestens 0); das begrenzt die lieferbare Energie. Bei einem bereits laufenden Auftrag im selben Fenster entfällt dieser Abzug. Der Wert stellt weder den Zielzeitpuffer von bis zu 30 min noch die zehn Minuten Hochlaufreserve ein. |
| `market_late_fill_buffer_pct` | E3DC-Control berücksichtigt einen zusätzlichen Sollbestandspuffer in Prozent der Speicherkapazität (Standard 3 %, begrenzt auf 0–20 %), zusammen mit `market_autarky_horizon_buffer_wh`. Dieser Puffer zählt im Sollbestand und wird nicht nochmals auf den Auftrag aufgeschlagen. Der Wert stellt nicht den anfänglichen Drittel-Puffer ein. Im Komfortprofil verwendet E3DC-Control stattdessen den freien Raum bis zum Komfortziel als Auftrag. |
| `maximumladeleistung` / `cheap_grid_battery_max_w` | Obergrenze für den Ladebefehl; die Planung berücksichtigt die gelernte Ladefähigkeit je Ladezustand und holt bei Bedarf bis zur Grenze auf |

Netzladen wird also nicht durch den Morgenpuffer allein ausgelöst. Der
Morgenpuffer ist eine PV-/Autonomiegröße. Netzladen bleibt ein eigener
Preis-, Unwetter- oder manueller Pfad.

Die Strompreislinie im Verlaufsdiagramm wird slotgenau dargestellt: Ein neuer
15-Minuten-Preis beginnt exakt am Slotanfang. Zwischen zwei Preiswerten wird
kein Zwischenpreis interpoliert; der Hover zeigt deshalb nur echte Slotpreise.

## 6. Eigenverbrauch statt Netz-Arbitrage

Reine Arbitrage - günstig laden und teuer einspeisen - ist bei Heimspeichern
selten attraktiv, weil Netzentgelte, Steuern, Ladeverluste und Batteriealterung
den Spread auffressen.

Der wirtschaftlichere Fall ist meist:

```text
günstig laden -> später teuren Netzbezug vermeiden
```

Dabei spart der Nutzer nicht nur den Börsenpreis, sondern auch die Nebenkosten
des teuren Bezugs. Trotzdem bleibt es ein Opt-in, weil nicht jede Anlage und
nicht jeder Tarif davon profitiert.

## 7. Winter und schlechte Prognose

Bei schlechter PV-Prognose darf das System den Speicher weniger stark bremsen
und günstige Preisfenster gezielt nutzen. Aber auch hier gilt:

- bekannte geplante Verbraucher dürfen berücksichtigt werden,
- unbekannte Dauerlast wird nicht geraten,
- Notstromreserve und harte Schutzgrenzen bleiben vorrangig,
- teures Netzladen in der Nacht wird nicht durch einen vorherigen, unklaren
  Hauslastfall automatisch provoziert.

## 8. Diagnose

Relevante Dateien:

| Datei | Bedeutung |
|---|---|
| `epex_daten.json` | Rohpreise und Zeitfenster |
| `eco_score.json` | Nutzerpreis, Marktpreis, Börsenpreis-Index |
| `storage_manager_state.json` | aktueller Preis-/Speicherzustand |
| `storage_plan.json` | Speicherplan des Storage Simulators mit Marktplan (`market_plan`), Netzladejob und Fensterdiagnose (`grid_charge_window_fill`) |
| Wallbox-Entscheidungen | Preisfreigabe, Ladeplan, Netzfreigabe |

Wenn ein System bei günstigem Preis nicht lädt, zuerst prüfen:

1. Ist der Negativpreis-Boost eingeschaltet, der Marktpfad geöffnet und der Gesamtpreis negativ?
2. Ist Speicherladen als freigegebener Verbraucher aktiv?
3. Ist das Speicherziel bereits erreicht?
4. Blockiert Pre-Dump, Notreserve, Abregelschutz oder ein manueller Zustand?
5. Wird der aktuelle Nutzerpreis oder nur der Rohmarktpreis betrachtet?

### Übergang zum nächsten Marktplan

Nach einem zuvor bestätigten aktiven Halte- oder Netzladevertrag gilt bei jeder
Unterbrechung der Planquelle eine Karenz von höchstens 20 Sekunden ab dem ersten
Befund. Das umfasst abgelaufene Slots, Neuplanung mitten im Slot, fehlende oder
nicht lesbare Pläne, unvollständige oder ungebundene Planqualität und Schemafehler.
Wiederholte Befunde verlängern die Frist nicht. Währenddessen erscheint
„Folgeplan wird gelesen“. Aktuelle Messwerte, Netzladeziel, Nutzerfreigaben,
Notstromreserve und bekannte vorrangige Regelungen wirken weiter. Entzogene
Befugnisse aus Konfiguration und Zustand beenden die Karenz sofort; ein erst im
nicht lesbaren Folgeplan erkennbarer Besitzerwechsel bleibt höchstens 20 Sekunden
unsichtbar. Das gilt auch für einen Direktvermarkter-Besitz.
Netzladeverträge und anteilige Halte enden an ihrem Vertragsende. Nur ein Halt mit
auf Viertelstunden ausgerichtetem Beginn und Ende darf bis höchstens 20 Sekunden
über sein Ende hinaus bestehen. Ein gültiger Folgeplan entscheidet sofort über
Halten, Netzladen oder Freigabe.

Bei Simulatorausfall bleibt ein noch gültiger Planslot zunächst gültig. Jede
anschließende Planunterbrechung wird höchstens 20 Sekunden überbrückt. Nach einem
Neustart gibt es keine Karenz aus einem früheren Vertrag. Planqualität und
tatsächlich aktive Steuerung werden getrennt angezeigt.

## Prognosegrafik

Die Standard-SoC-Prognose rechnet ohne Halten und ohne Nachladen und endet an der wirksamen Notstromreserve. Liegt der gemessene Startwert bereits unter der Reserve, bleibt die Linie mindestens beim Startwert; eine Reserve-Rückgewinnung durch Netzladung wird hier nicht prognostiziert. Ist keine gültige Reserve im Plan enthalten, bleibt der prognostizierte Verlauf sichtbar.

Die SoC-Prognose mit Marktplan zeichnet einen gemeinsamen Ablauf der Marktplanung ab: Halten, Akkuversorgung und belegte Nachladefenster in einer Rechnung. Der Speicher wird bis zum nächsten belegten Nachladefenster gehalten, das Fenster lädt vom dann gehaltenen Bestand, und danach läuft der Ablauf mit dem Bestand nach dem Laden weiter. Gerechnet wird mit den heute bekannten Preisen der jeweiligen Stunde; fehlt ein Preis, endet der Ablauf dort, und die Linie folgt danach dem Standardverlauf. „Speicher halten“ erscheint nur bei mehr als 0,5 Wh oberhalb der Notstromreserve. Der Ablauf dient nur der Anzeige; die Marktentscheidung fällt weiterhin jede Viertelstunde neu. Schätzt die Marktplanung ein späteres Fenster vorab kleiner, als sie es am Fensterbeginn tatsächlich ausführt, zeigt die Linie dort weniger Nachladung als später stattfindet. Die Wartephase eines ausgewählten Netzladeauftrags bleibt davon getrennt. PV-Überschüsse laden wie im Standardverlauf; anschließend folgt die Prognose wieder dem Standardverlauf mit Reserveboden. Netzladen zeigt die Linie für den laufenden Ladeauftrag und für jedes spätere Ladefenster mit belegtem Ladeauftrag, jeweils bis zum Ziel des Auftrags. Zeigen Prognose und Hybrid diese Linie, stammen auch Batterie- und Netzleistung aus dem Marktplan, einschließlich Ladeverlust beim Netzladen. Die gestrichelte Linie „Planungsende“ markiert das Ende des Planungszeitraums; Ladefenster, die danach enden, plant E3DC-Control erst ein, sobald sie im Planungszeitraum liegen. Die Linie ist geplant, wird jede Viertelstunde neu bestätigt und ist keine Zusage eines durchgehenden Betriebszustands. Ohne gültige Halteplanung oder bei einer anderen aktuellen Marktaktion gilt die Anzeige ausgewählter Marktaktionen. Plant der Marktteil ohne aktuelle Marktaktion ein späteres Halten, zeigt E3DC-Control dessen Beginn und Verlauf in der SoC-Prognose; bis dahin gilt die geplante Hausversorgung. Hält der Speicherregler den Akku nach dem Netzladen, zeigt E3DC-Control in der SoC-Prognose den Halt bis zum Fensterende (PV-Überschüsse laden weiter) und danach den Plan.

E3DC-Control zeichnet den geplanten Anstieg mit der angesetzten Ladeleistung ab dem berechneten Ladebeginn.
Der Hinweis an den Netzladepunkten erklärt den tatsächlichen Anlauf. Nachts startet der Akku aus der Ruhe
und erreicht die volle Ladeleistung nach einigen Minuten. Mit PV lädt der Akku sofort mit voller Ladeleistung.

E3DC-Control lädt die offene Prognose und Hybridansicht sofort nach, wenn die Live-Daten eine neue Plan-ID melden. Die Anzeige verwirft verspätete Antworten sowie Antworten mit einer Planrevision, die älter ist als der bereits gemeldete Plan.
