# Konfiguration und Regelung

Diese Datei beschreibt den aktuellen Stand der nativen Python-Architektur.

## Konfigurationsquelle

Die kanonische Konfiguration ist:

```text
/var/www/html/data/e3dc_v4.json
```

`e3dc.config.txt` ist nur noch ein Legacy-Import und Fallback für alte
Installationen, Migrationen und einzelne Debug-Werkzeuge. WebUI,
Dienste und Installer speichern ihre Einstellungen in `e3dc_v4.json`.

Wichtige Folgen:

- Der Config-Editor arbeitet direkt mit `e3dc_v4.json`.
- Python-Dienste lesen zuerst `e3dc_v4.json`.
- `e3dc.wallbox.txt` und `e3dc.wallbox.out` bleiben nur für Legacy-Importe,
  alte Debug-Werkzeuge und historische Ladepläne relevant.

## Aktive Dienste

| Dienst | Aufgabe | Primäre Datenquelle |
|---|---|---|
| `e3dc-live` / `e3dc_live.py` | Live-Daten aus RSCP in die Ramdisk schreiben | `e3dc_v4.json` |
| `e3dc-storage-simulator` / `storage_simulator.py` | PV-, Wetter-, Preis- und SoC-Plan für die Ladekurve berechnen | `e3dc_v4.json`, Ramdisk |
| `e3dc-storage-manager` / `storage_manager.py` | Batterie-EMS nach Ladekurve, Pre-Dump, Abregelgrenze und Preislogik führen | `storage_plan.json`, `storage_manager_state.json` |
| `e3dc-wallbox-manager` / `wallbox_manager.py` | Native und externe Wallboxen nach Budget, Modus und Hysterese regeln | `storage_manager_state.json`, `e3dc_v4.json` |
| `energy_manager` | Luxtronik, IDM, Stiebel/ISG, SG-Ready und Heizstab nach Budget steuern | `storage_manager_state.json`, `e3dc_v4.json` |
| `e3dc-epex-manager` / `epex_manager.py` | EPEX/SMARD/ENTSO-E/aWATTar-Preise, Nutzerpreis und Börsenpreis-Index liefern | `e3dc_v4.json` |
| `e3dc-bluelink` / `bluelink_client.py` | Hyundai/Kia SoC in `vehicles.json` schreiben | `e3dc_v4.json` |
| `e3dc-mqtt-hub` / `e3dc_mqtt_hub.py` | Livewerte publizieren und freigegebene MQTT-Messwerte annehmen | `e3dc_v4.json`, Ramdisk |

Der Live-Dienst kann zusätzlich einen zweiten, netzgekoppelten Wechselrichter
per Modbus TCP direkt auslesen (`ext_inverter_type`, `ext_inverter_ip`,
`ext_inverter_port`, `ext_inverter_unit_id`, `ext_inverter_poll_s`). Die Lesung
ist nur Diagnose und liefert Phasen- und String-Daten in `live_data_py.json`;
die Regelung nutzt weiterhin den E3DC-Messwert des externen Leistungsmessers.
Details: [Zusatzwechselrichter](Zusatzwechselrichter.md).

Bei einer E3DC-Farm liest der Live-Dienst auf Wunsch die einzelnen Geräte neben
dem Farm Controller (`farm_devices_config`, experimentell, nur Anzeige). Ihre
Werte stehen allein im Block `farm_devices` von `live_data_py.json` und gehen in
keine Summe, kein Budget und keine Bilanz ein; geregelt und gemessen wird über
den Farm Controller. Details: [Frontend-Ansichten](Frontend_Ansichten.md),
Abschnitt „E3DC-Farm im Energiefluss“.

Ein eigener Außentemperaturfühler (`wp_outdoor_sensor`, `wp_outdoor_sensor_ip`,
experimentell, ab Werk aus) ersetzt die Außentemperatur der Wärmepumpe in Regelung,
Prognose und Anzeige. Ohne brauchbaren Wert gilt nach 3 Stunden wieder die
Wärmepumpe; siehe `Luxtronik.md`.

Eine OVUM-Wärmepumpe mit MIRA-Regler (`wp_type=8`, `ovum_ip`, experimentell, nur
Anzeige) liest ebenfalls der Live-Dienst. Die Werte stehen allein im Block
`ovum_heatpump` von `live_data_py.json`. Anzeige, Verlauf, Tageswerte und
Verbrauchsprognose führen die Wärmepumpe getrennt vom Haus. Speicher- und
Wallboxregelung verwenden den Block nicht: Die Wärmepumpe bleibt für sie Teil des
gemessenen Hausverbrauchs und wird nicht noch einmal abgezogen. Optional misst ein
Shelly Pro 3EM ihren Gesamtverbrauch (`wp_power_meter_ip`, experimentell, ab Werk leer,
nur gelesen); seine Summe steht im selben Block unter `meter` und gilt dann als
Leistung der Wärmepumpe.
Details: [Wärmepumpe](Luxtronik.md#ovum-mit-mira-regler-nur-anzeige-experimentell).

## Regelungsphilosophie (verbindlich)

Dieser Abschnitt beschreibt die Grundsätze, nach denen E3DC-Control Speicher,
Wallboxen und Wärmeerzeuger regelt. Alle Betriebsarten folgen
diesen Regeln. Wo eine Regel im Code an einem Konfigurationsschlüssel oder Zustand
hängt, ist er genannt; die Detailabläufe stehen in `doc/Native_Wallbox.md`,
`doc/Speicher_Ladesteuerung_Ablauf.md` und `doc/Pre_Dump.md`.

### Oberste Regelziele

E3DC-Control regelt auf die Messwerte des E3DC. Messgrößen werden nicht gegeneinander geprüft; eine Abweichung zwischen Netzwert und Phasenwerten erscheint erst nach 5 Minuten durchgehender Abweichung als Hinweis.

Geregelt wird so, wie es eingestellt ist; Einstellungen haben Vorrang in der
Regelung, Schutzfunktionen gehen vor. Die Verbraucherpriorität
(`consumer_priority_order`) gilt auch beim Start: Ein frisch qualifizierter
Start eines vorrangigen Verbrauchers erhält seinen Anteil vor rücknehmbaren
nachrangigen Lasten. Während der Startqualifizierung bleibt deren Budget
erhalten. Erst die verbindliche Startzuteilung senkt ihren Anteil. Die Wallbox
setzt ihren verbleibenden Rahmen mit Stromsenkung, Mindesthalt, Phasenwechsel
oder Stop und ihrem vorhandenen Wiederanlaufschutz um. Die Istleistung bleibt
während dieses Übergangs in der Bilanz enthalten. Die Akkuaufteilung bei
„Kurve zuerst“ und die Schutzzeiten der Geräte gelten weiterhin.

Harte Schutzschranken stehen vor jeder Optimierung. Nutzer-`Aus`, ausdrückliche
Freigaben, Hardwarelimits, Hausanschlussgrenzen (`grid_max_amps`), Notstrom- und
Hausreserve (E3DC-Livereserve, Rückfall `ep_reserve_pct`), Datenvalidität und
sichere Rückfallpfade schlagen Autarkie, Ertrag und Komfort. Innerhalb dieser
Schranken gilt die folgende Rangfolge:

1. **Minimaler Netzbezug, maximale Autarkie.** PV wird zuerst im Haus, im
   Speicher, im Fahrzeug, in der Wärme oder in anderen steuerbaren Verbrauchern
   genutzt, bevor eingespeist oder abgeregelt wird.
2. **Ertrag und Kosten.** Spotmarkt (EPEX/aWATTar/Octopus), Preisfenster und
   Direktvermarktung werden wirtschaftlich bewertet: günstig laden, teuer
   verkaufen, Abregelung vermeiden. Preislogik ist Opt-in und ersetzt keine
   Schutzschranke.
3. **Netzdienlichkeit.** Lastspitzen vermeiden (Peak Shaving), harte Netz- und
   Hausanschlussgrenzen einhalten.
4. **Bedarfsgerechte Steuerung.** So viel wie nötig, nicht mehr. Komfortgrenzen
   wie die Mindesttemperatur der Wärmepumpe, die Hausreserve, `wbminsoc` und der
   Fahrzeug-Ziel-SoC werden eingehalten, aber nicht sinnlos übererfüllt.
5. **Maximale Energieausbeute.** Prognosen für PV, Hausverbrauch, Wärmebedarf,
   Fahrprofile und Preise dienen dazu, Abregelung und unnötige Einspeisung zu
   minimieren.
6. **Ein Entscheider je Aktor.** Pro Zyklus und Aktor gibt es genau einen
   fachlichen Entscheider und genau einen Hardware-Ausgang: Der Storage Manager
   entscheidet über Speicher und RSCP, die zentrale Wallbox-Policy mit dem
   Wallbox Manager über die Wallboxen, der Energy Manager über Wärmepumpe,
   SG-Ready und Heizstab. Treiber, Wächter und Diagnosepfade liefern Eingaben
   und Anzeigen, senden aber keine konkurrierenden Kommandos.
7. **Physik und Praxis vor reiner Softwarelogik.** Jede Regel und jede
   Parameterprüfung muss zur physischen Realität der Anlage passen:
   - *Nutzer-Pragmatismus vor harten Grenzen.* Werte, die aus dem Alltag
     kommen (zum Beispiel ein tiefes `wbminsoc` für die morgendliche
     Reichweite), werden nicht mit einem Abbruch blockiert, sondern mit einer
     beratenden Warnung des Konfigurationsvalidators begleitet.
   - *Eiserne Hardware-Limits.* Eine Konfiguration, die die Notstromreserve des
     Speichers antastet, wird als harter Fehler abgewiesen; der Validator lehnt
     zum Beispiel ein `wbminsoc` unterhalb der wirksamen Notstromreserve ab.
   - *Elektromechanischer Schutz der Aktorik.* Ein Phasenwechsel an der openWB
     Pro verwendet nur die kurze, vom Gerät benötigte CP-Unterbrechung. Nach
     einer bestätigten Umschaltung sperrt eine feste, nicht konfigurierbare
     Hardware-Sperre von mindestens 480 s ausschließlich einen weiteren
     Phasenwechsel. Sie blockiert weder den bestätigten Wiederanlauf noch die
     laufende Ladung. Der Regelkern steigt nach 60 Sekunden ausreichender
     Deckung des dreiphasigen Mindeststroms durch den zugeteilten Leistungsanteil
     auf und nach 60 Sekunden geeigneter Unterdeckung ab. Fahrzeug, Wallbox, Hausanschluss
     und Phasenfreigabe müssen den Wechsel erlauben; nach jedem Wechsel gilt
     die feste Phasensperre von 480 Sekunden.
     Auch ein 16-A-Ladepunkt kann bei ausreichendem gemeinsam zugeteiltem Anteil auf drei Phasen wechseln; maßgeblich ist die Deckung des dreiphasigen Mindeststroms.
   - *Anti-Flattern.* Hysterese, Deadband, Zeitbedingungen und Energiewächter
     werden gemeinsam aus Messrauschen, realen Leistungsstufen und dem Verhalten
     der Aktorik ausgelegt. Jede Kante bekommt ihre eigene, passende Schwelle
     (etwa die 60 Sekunden Deckung für die Hochschaltung 1p→3p); es gibt keine
     pauschale Leistungsdifferenz für alle Ein- und Ausschaltschwellen.

### Ladeprofil und bekannte Preise

Preisbasiertes Netzladen plant mit den bekannten Preisen. Stunden ohne Preis
sperren keinen Auftrag und begründen keinen zusätzlichen Energiebedarf. Neue
Preise führen zur normalen Neuplanung. Der vollständige Preis des laufenden
Slots, frische Quellen, der erforderliche Energiehorizont und der lückenlose
Preisvergleich für die gewählte Aktion bleiben Voraussetzung. Interne
Preislücken werden nicht durch angenommene Preise geschlossen.

E3DC-Control berechnet laufende und künftige günstige Fenster nach derselben
Bedarfsregel. Ein Fenster lädt den Bedarf bis zur nächsten bekannten, innerhalb
der eingestellten Preistoleranz mindestens so günstigen Lademöglichkeit. Die
Ladefähigkeit des späteren Fensters zählt mit Leistung im festen Anschlussrahmen
abzüglich Ampere-Reserve, verfügbarer Dauer, Wirkungsgrad und freiem Speicherraum.
Einen verbleibenden Bedarf übernimmt das frühere Fenster. Feste Zeittarife zählen
innerhalb des Planhorizonts, Börsenpreise nur bis zum Ende der veröffentlichten
Preisdaten. Neue Preise und Prognosen führen ebenso wie der regelmäßige Planlauf
zu einer neuen Lagebeurteilung. Jedes Fenster muss weiterhin die eingestellte
Wirtschaftlichkeit und Mindestmenge erfüllen; ein später entfallendes Fenster
kann zusätzlichen Netzbezug verursachen. Die momentane Phasenlast begrenzt die
tatsächliche Ladung, nicht die vorausberechnete Ladefähigkeit.

Das Ladeprofil bestimmt die Menge: Wirtschaftlich berücksichtigt Bedarf,
PV-Prognose und Mindestmarge, Ausgeglichen den Bedarf ohne Margenaufschlag.
Komfort lädt im günstigen Preisfenster bis zum eingestellten Ziel, auch wenn
am Folgetag viel PV erwartet wird. Eigene Einstellungen verwenden die
gespeicherten Profilwerte. Haus und enthaltene Verbraucher zählen genau einmal.
Der Hausanschluss geht vor; im gemeinsamen Rahmen erhält der Hausspeicher
seine Ladeleistung vor den Fahrzeugen.

E3DC-Control löst die eigene gemessene Akkuleistung und frisch gemessene,
selbst geregelte Fahrzeuganteile jeweils einmal aus den Phasenwerten des
E3DC-Leistungsmessers. Die höchste verbleibende Grundlastphase bestimmt den
gemeinsamen Netzladerahmen; der ausführbare Akkuauftrag erhält Vorrang vor den Fahrzeugen.
Für einen dreiphasigen Speicher gilt je Phase
`Grundlast in W = Phasenleistung in W − Akkuleistung in W / 3 − geregelter Fahrzeuganteil dieser Phase in W`.
Der Rahmen beträgt `max(0, 3 × (230 V × (Hausanschluss − Reserve) − max(0, höchste Grundlast in W)))`.
Nur wenn die gemeldete maximale AC-Phasenzahl des PVI gültig und gleich 1 ist,
gilt dieselbe Rechnung mit dem Faktor 1 und der gesamten Akkuleistung statt einem Drittel je Phase. Fehlt die Phasenzahl oder ist sie ungültig,
bleibt die dreiphasige Rechnung bestehen. Für einphasige Speicher ohne gültig
gemeldete Phasenzahl ist die dreiphasige Rechnung kein Nachweis eines passenden
Netzladerahmens. Die Live-Daten nennen Wert, Gültigkeit
und Quelle; ein unbekannter Wert wird nicht durch eine Phasenzahl ersetzt.
Enthaltene Verbraucher werden nicht zusätzlich abgezogen. Ohne vollständige,
gültige und höchstens zehn Sekunden alte Phasenwerte beginnt kein Netzladen.
Bei ungültiger Akkuleistung geht ein laufender Marktauftrag in AUTO,
PV lädt frei und die Entladung bleibt gesperrt. Im ersten gültigen Takt darf der
gebundene Auftrag wieder Netzladen; die Modusuhr wird durch den Datenstopp nicht
neu gestartet. Ein fehlender oder ungültiger Netzwert unterbricht weder
marktgeführtes noch manuelles Netzladen, solange gültige Phasenwerte vorliegen;
der Netzwert dient der Bilanz, nicht dem Hausanschluss. Die Neuberechnung erfolgt im Managertakt. Ein Lastsprung darf bis
zum nächsten Takt plus Messfrist und Gerätewirkzeit überschreiten; der schnelle
Phasenschutz der Wallboxen bleibt bestehen.

Die Linie „SoC-Prognose mit Marktplan“ stellt ein nachgewiesenes späteres
Nachladen mit der gesamten Akkuladeleistung einschließlich PV und dem Ziel dar.
Die veröffentlichte Netzenergiemenge ist kein laufender Energiezähler. Im
Ladefenster kommt der Hausbedarf aus dem Netz, der Akku wird nicht entladen.
Die Legende kennzeichnet diese Fenster als „Nachladen bei günstigem Preis“.
Ein neuer Plan beginnt beim dann gemessenen SoC.

### Regelungstechnik und Hardware-Schutz

- Reale Relais, Schütze, Wechselrichter und Wallboxen dürfen nicht flattern.
  Jede Schwelle hat eine passende Hysterese, ein Deadband, eine Mindestlaufzeit,
  eine Wiedereinschaltverzögerung oder eine Entprellung. Beispiele:
  `wb_soc_hysterese_pct` an `wbminsoc`, die Beharrungszeiten des
  Phasenwechsels mit je 60 Sekunden für Auf- und Abstieg, 60 Sekunden
  PV-Startqualifizierung, drei Minuten Unterdeckung bis zum Stopp und fünf Minuten Mindestladezeit. Bei freigegebener Netzquelle
  entfällt die PV-Startqualifizierung; die harten Schranken bleiben wirksam.
- Zustandsautomaten haben saubere Übergänge. `Aus` heißt `Aus`: Deaktivierte
  Systeme werden beobachtet, aber nicht aktiv angesteuert.
- Fehlende oder unplausible Messwerte werden nie als echte `0` geschrieben,
  wenn eine `0` später als Messwert gelesen werden könnte. Stattdessen `null`
  plus Gültigkeit und Quelle (`*_valid`, `*_source`). Fehlende Daten sind keine
  Freigabe: Ohne frische, gültige Live-Werte bleiben Budgets geschlossen,
  Konten eingefroren und Aktoren im sicheren Zustand.
- Notstromschutz: An der Notstromreserve wird die Entladung sofort gesperrt. Ab 5.5.6 entfällt nur die zusätzliche EMS-Entladegrenze, wenn das Reservefeld leer oder 0 ist, die Gerätereserve frisch und gültig gelesen wird und sie den wirksamen Boden bildet: Der E3DC hält die Reserve selbst; eigene Entlade-, Verkaufs- und Exportbefehle bleiben bis zur bestehenden SoC-Erholung gesperrt. Leer bedeutet weiterhin 8 % Rückfallreserve; liegt diese über der Gerätereserve, bleibt die 0-W-Grenze aktiv. Ein gespeicherter Wert, auch 8,0, zählt als eigene Reserve. Für den Freilauf das Feld leeren oder 0 eintragen. Nach ungültigen oder veralteten Daten bleibt die 0-W-Grenze bis Reserve + 1,5 Prozentpunkte und 30 Sekunden stabilen Messwerten bestehen. Die Reserve sperrt nur die Akkuentladung: Laden aus PV und vom Speicherplan angeforderte Netzladungen bleiben möglich, Wallbox und Wärmepumpe werden weiter aus dem Netz versorgt, der Hausanschluss je Phase geht vor. Eine eigene Reserve über der Gerätereserve lädt E3DC-Control ohne Reserve-Netzladen (siehe Notstrom-Vorhaltung) nicht nach: Ohne PV-Überschuss oder Netzladefenster sinkt der Akku durch den Eigenverbrauch des Speichers langsam darunter. Dauerhaft hält nur die Notstromreserve im E3DC, die der E3DC selbst nachlädt; für eine sichere Notstromreserve wird sie im Gerät eingestellt. Die Unwetter-Vorladung und das Komfort-Netzladen in günstigen Preisfenstern starten an der Reserve nicht.
  Ein Export- oder Verkaufsbefehl (`FORCE_EXPORT`) endet an dieser Grenze
  beziehungsweise am Reserveboden der Direktvermarktung; der Speicher fällt in
  den normalen Betrieb zurück, unabhängig davon, was Preis- oder
  Direktvermarktungslogik verlangt.
- **Freiwillige Notstrom-Vorhaltung (experimentell, Standard aus).**
  `storage_backup_hold_enable` hat die Stufen 0 (Aus), 1 (Beobachten) und
  2 (Halten). Bisherige boolesche Werte bleiben Aus beziehungsweise Beobachten.
  Die Eingabe ist Speicherinhalt in kWh zur einstellbaren abendlichen Bezugszeit.
  „Versorgung mindestens bis“ kalibriert eine konstante rechnerische Ersatzlast;
  eine frühere bestätigte PV-Übernahme verkürzt die Aufgabe. Verluste,
  AC-Reichweite und Notstromfähigkeit werden nicht geprüft oder garantiert.
  Der Boden nimmt nachts mit der Restzeit ab und berücksichtigt tagsüber den
  Wiederaufbau des nächsten Abendziels. Eine chronologische Bilanz enthält auch
  spätere Wolkenlücken, Ladeleistung und Speichersättigung. Fehlt eine frische
  vollständige Prognose oder der Plan, bleibt die volle konfigurierte Energie,
  mindestens die Gerätereserve, auch über die eingestellte Uhrzeit hinaus stehen.
  Ist ein externer AC-Wechselrichter bekannt (über „Externer AC-WR“ in der Kopplungsauswahl der Flächen, den Kasten „PV-Flächen und Wechselrichtergruppen“, „Externe AC-WR-Leistung (W)“, AC-Speicherroute, Shelly-IP oder zentrale Steuerung des Zusatz-WR eingetragen), hält die Notstrom-Vorhaltung die volle Energie, bis alle Flächen eingetragen sind. Ohne bekannten externen AC-Wechselrichter gilt eine offene Fläche
  wie eine E3DC-Fläche; die Vorhaltung nutzt die Gesamtprognose wie bei einer E3DC-Anlage.
  Bei „Speicherladung auf E3DC-DC begrenzen“ oder aktivem Sicherheitsveto
  „ausschließlich E3DC-DC-PV“ der Direktvermarktung bleibt ohne gebundene Aufteilung
  die volle Energie stehen.
  Ist ein externer AC-Wechselrichter nicht eingetragen und läuft er im Inselbetrieb nicht,
  kann die Gesamtprognose die morgendliche Deckung rechnerisch zu früh anzeigen.
  Freigabe nach prognostizierter Übernahme verlangt zusätzlich 120 s lückenlose
  gemessene PV-Deckung des Hauses und der angenommenen Ersatzlast: Die PV muss
  mindestens den größeren dieser beiden Werte decken. Beide Messwerte müssen gültig
  sein; 0 W Hausverbrauch bei 0 W PV bestätigt keine Übernahme. Ein Wh-Puffer aus 1 % Kapazitätsauflösung
  und 35 s maximaler Entladung sowie ein eigener Wh-Abstand beruhigen Übergänge.
  Diese Reaktionszeit ist eine konservative Regelannahme, kein Feldnachweis.
  Der bestehende Speicherregler begrenzt flüchtig die Entladung und erhält den
  bereits zulässigen PV-Laderahmen. Bei veralteten Livedaten zieht die freiwillige
  Notstrom-Vorhaltung ihre eigene Entladegrenze zurück. Die Notstromreserve hält
  der E3DC weiterhin selbst ein. Verbraucher und wirtschaftlicher Verkauf,
  Export, Headroom und Pre-Dump nutzen nur Energie oberhalb der wirksamen Böden.
  Hausverbrauch und darin enthaltene Verbraucher zählen weiterhin genau einmal.
  Harte Anschlussgrenzen haben Vorrang; gewöhnliche Netzbezugsvermeidung öffnet
  den Boden nicht. Manuelle Batterieaufträge setzen die freiwillige Vorhaltung
  aus, die Gerätereserve bleibt. Inselbetrieb, globales Aus, externe Quellenbindung
  und fehlende Masterautorität behalten Vorrang. Beim Eintritt in den Inselbetrieb
  nimmt der gemeinsame Speicherausgang genau einmal einen zuvor eigenen
  Halteanteil zurück; unabhängige Leistungsgrenzen bleiben bestehen. Ohne eigenen
  Halt sowie in allen folgenden Inselzyklen erfolgen keine Schreibbefehle.
  Bei ungültigem oder mindestens
  30 s altem SoC entfallen ausschließlich Halten und Reserve-Netzladen;
  unabhängige Schutzsperren bleiben erhalten. Autonome Rückgabe wird erst nach
  bestätigtem Readback als erfolgt angezeigt. Ein Neustart öffnet kein Restkonto.
  `storage_backup_grid_charge_enable` ist ein eigener Opt-in, Standard aus.
  Nur bei Stufe 2 darf der bestehende Preis-Ladepfad das verbleibende Defizit
  bis zur Bezugszeit ergänzen. Alle Tarifmodelle verwenden dieselbe Tarifachse,
  feste Tarife eingeschlossen. Der vollständige Bezugspreis muss streng unter
  `storage_backup_grid_price_limit_ct` liegen; bei Gleichpreis gilt die frühere
  Zeit. Nur für diesen Reservegrund entfallen Arbitrage-, Low-SoC- und
  5-%-Mindestmengenbedingungen. Fehlende Preise erlauben keine Netzladung.
  Das Nachladen beginnt erst, wenn mindestens 3 % der Speicherkapazität fehlen,
  und läuft dann bis zum Ziel; bis zu diesem Betrag kann der Vorhalt also
  unterschritten sein. „Höchste Ladeleistung beim Reserve-Netzladen (W)“
  (`storage_backup_grid_max_w`) begrenzt die Leistung, leer oder 0 bedeutet volle
  Ladeleistung, kleinster Wert 500 W. Die Preisauswahl rechnet mit derselben
  Grenze und belegt bei kleinerer Leistung mehr Viertelstunden.
  Dieselbe Ladung zählt für normale und Reserveaufträge einmal; Netzladung
  erzeugt kein PV-Wiederaufladekontingent. Quellenverbote werden nicht übergangen.
  **Kosten:** Halten bedeutet nachts mehr Netzbezug; Reserve-Netzladen kostet
  den Bezugspreis und verspricht keine Arbitrageersparnis.
  Anzeige und Diagnose trennen Sollboden, angeforderte Entladegrenze,
  bestätigten Readback und gemessene Leistung. Unterdeckung heißt Aufbau/Defizit.
  Eine SET-Antwort beweist keine physische Nichtunterschreitung.
- Flash-Schreibschutz: E3DC-Control nutzt flüchtige RSCP-Vorgaben für
  kurzzeitige Leistung (`EMS_REQ_SET_POWER`) und für den Laderahmen im AUTO-Betrieb
  (`EMS_REQ_SET_POWER_SETTINGS`). Nach dem Neustart galt an der geprüften
  Anlage mit der dort eingesetzten Firmware wieder die Grundeinstellung.
  E3DC-Control schreibt nur bei echter Änderung, Änderungen des Laderahmens
  außerhalb der Schutzpfade höchstens alle
  30 s, bestätigt jeden Schreibvorgang per Rücklesen und zählt jeden
  gesendeten Schreibvorgang im Protokoll des Speicherreglers, auch wenn ihn
  erst der nächste Live-Readback bestätigt: Ein Wechsel in die Grenzklasse
  „Entladen 0 W“ (Entladung gesperrt) oder aus ihr heraus steht immer mit den
  Sollwerten in einer eigenen Zeile, auch ein kurzer. Andere Wechsel der
  Grenzklasse (Grenzen aus; Laden 0 W oder begrenzt; Entladen begrenzt oder
  frei) gegenüber der zuletzt protokollierten Klasse bekommen höchstens alle
  10 s eine eigene Zeile; ein so zurückgestellter Wechsel steht spätestens in
  der nächsten Sammelzeile. Alle übrigen Schreibvorgänge fasst eine Sammelzeile
  mit Zähler, Startzeit und letztem Sollwert zusammen; sie erscheint
  spätestens 60 s nach dem ersten noch nicht protokollierten Schreibvorgang,
  auch wenn danach keiner mehr folgt, und beim Beenden des Speicherreglers.
  Fehler und unbestätigte SET-Antworten eines gesendeten Schreibvorgangs haben
  eigene Warn- und Fehlerzeilen mit der RSCP-Antwort des E3DC, die die Dämpfung
  wiederholter Meldungen nicht zurückhält; gleichlautende Wiederholungen
  derselben Ursache (gleiche Meldung, gleiche RSCP-Antwort) erscheinen
  höchstens einmal je Minute und zählen sonst in der Sammelzeile.
  Einstellungen, die der E3DC nachweislich dauerhaft speichert, schreibt die
  Regelung nie zyklisch.
  Lade- und Entladegrenzen werden gegen gültige Gerätemaxima geprüft. Zu hohe,
  leere oder unplausible Eingaben verwenden das Gerätemaximum mit Hinweis;
  bewusste Drosselungen ab 300 W bleiben erhalten. Herstellerempfehlungen für
  Mindestleistungen sind beratend. Bei unbekannter Gerätegrenze bleibt der
  bisherige Rückfall wirksam. Ein abgelehntes oder unbestätigtes unverändertes
  Ziel wird frühestens nach 30 s erneut gesendet; weitere Fehlschläge verlängern
  den Abstand bis auf 5 min. Frische Istwerte heben diese Sperre nicht auf.
  Andere Ziele können sofort folgen. Der Schutzwechsel „Entladen 0 W“ bleibt
  sofort wirksam; seine eigenen Fehlschläge werden weiterhin nach 10 s versucht.
- Diagnose-Reihenfolge bei unerklärlichem Verhalten: zuerst Messwertqualität,
  physikalische Glitches, Netzwerk-/API-Latenz, veraltete Daten, Phasenmessung
  und Hardwaregrenzen prüfen, bevor Einstellungen oder Regeln geändert werden.
- **Reaktionszeit des Speichers.** Der Kern setzt den Budgetanteil direkt
  mit 1-A-Totband um. Die Netzbremse zählt zwei Takte über 300 W; solange ein
  eigener Ausgang oder Start, Anhebung oder Phasenwechsel einer Netzbox noch
  nicht quittiert ist, zählt der Takt nicht mit. Nur frische gemessene
  Netzboxleistung wird einmal vom Netzpunkt abgezogen. Nach einer Korrektur
  braucht eine Anhebung 30 s unter 300 W. Elektrische Grenzen und Nutzer-Aus wirken sofort.
- **Ungültige Liveprobe.** Eine einzelne ungültige Probe stoppt keine laufende
  Ladung: Bei allen geregelten Wallbox-Typen bleibt der zuletzt ausgeführte
  Strom höchstens 10 s nach der letzten gültigen Probe (ihrem Zeitstempel)
  stehen, ohne Anheben, Neustart oder Phasenwechsel; je Wallbox dauern alle
  solchen Halte in 60 s zusammen höchstens 10 s. Voraussetzung ist der letzte
  gültige Zyklus: frischer Status der ladenden Wallbox, gültiges Budget für den
  laufenden Mindeststrom und kein Netzbezug über der Toleranz; ein als gültig
  markierter Netzwert mit Bezug in der ungültigen Probe verhindert den Halt
  ebenfalls. Sonst gilt das bisherige Verhalten. Nutzer-`Aus`, Pause, Sperre,
  Notaus, Zwangsstopp, Ladefensterende, erreichtes Ladeziel sowie
  Hausanschluss- und Phasenstromüberlast wirken sofort; Absenkungen bis
  hinunter zum Mindeststrom (ohne Schütz) laufen durch. Details:
  `doc/Native_Wallbox.md`, Abschnitt „Ungültige Liveprobe: kurzer Halt“.
- **Eine Stellgröße je Regelkreis.** Innerhalb eines Regelkreises verändert die
  Regelung nach Möglichkeit nur eine Größe, damit sich Regler nicht gegenseitig
  aufschaukeln. Speicher und Verbraucher sind über das Budget entkoppelt; jede
  Seite hat genau eine eigene Stellgröße.
  1. **Speicher – Laderahmen.** Die Speicherladung ist das obere Stellglied.
     Liefert der Speicherplan eine Ladekurve, ist `iFc` der Laderahmen: die
     durchschnittlich nötige Ladeleistung bis zum nächsten Kurvenanker,
     einschließlich gedämpftem Aufhol- und Abregelschutzbedarf. Ohne Ladekurve
     (Kurvenlage `no_curve`) oder beim Halten für ein Hochpreisfenster ist das
     Laden frei; eine PV-Spitze nimmt der Speicher dann ohne zusätzliche
     Regelung auf. Verbraucher verstellen diesen Rahmen nicht.
  2. **Speicher – Entladegrenze.** Sie wird nicht gegen den Netzpunkt
     geregelt, sondern legt fest, wen der Speicher versorgt, etwa Hausverbrauch
     und Wärmepumpe, aber nicht das Auto. Darf der Speicher keinen Verbraucher
     versorgen, ist sie 0, und alle Verbraucher beziehen aus dem Netz. Die
     Grenze der PV-only-Klasse unter dem Kurvenkorridor (Akkustützung nach
     Korridorlage, Punkt 3) gilt nur, solange eine Wallbox tatsächlich lädt
     (Ein- und Aus-Kante dort), und folgt dabei dem Hausbedarf; nachgeführt
     wird sie erst ab einer Änderung von 200 W (Totband), eine Senkung durch
     eine harte Grenze (Gerätegrenze, Notstromreserve, 0 W eines
     Schutz- oder Haltezustands) wirkt sofort. Von E3DC-Control geregelte
     Wallboxen senkt zuerst der Wallbox Manager im Strom ab, und das
     Akku-Wh-Konto stoppt sie an seiner Schwelle; die Entladegrenze ist für
     sie nur eine zusätzliche Begrenzung. Wallboxen, die E3DC-Control nur misst
     und nicht selbst regelt (zum Beispiel eine openWB mit eigener Regelung
     oder eine andere Wallbox mit Leistungsmessung), begrenzt es über die
     Entladegrenze des Speichers entsprechend dem gewählten Modus; der normale
     Laderahmen bleibt dabei erhalten (siehe „Beobachtete Wallboxen“). Das
     Totband der PV-only-Klasse gilt dort nicht, und Senkungen wirken sofort.
     Läuft eine von E3DC-Control geregelte Wallbox-Ladung bereits, darf der Speicher sie
     auch unter dem Kurvenkorridor im Rahmen des Wh-Kontingents an der
     Untergrenze stützen, damit kurze PV-Lücken nicht zu Schützschalten führen;
     ist es aufgebraucht, übernimmt die reguläre Halte-, Phasen- und
     Stop-Politik.
  3. **Verbraucher.** Was nach dem Laderahmen an PV übrig bleibt, geht als
     Budget an die Verbraucher. Jeder Verbraucher regelt nur seine eigene
     Leistung am Budget, die Wallbox zum Beispiel ihren Ladestrom. Die
     Budgetbildung verwendet die gültige Einzelmessung der Wallbox aus dem
     gemeinsamen Messbeleg direkt; ein zeitversetzter E3DC-Hauswert
     entscheidet nicht über die Messwertwahl, und die Wallboxleistung zählt
     genau einmal.
  4. **`PV + Akku bis Untergrenze`.** Die Stellgröße ist der Ladestrom der
     Wallbox. Reicht die PV für Hausakku und Auto nicht belegt aus, endet
     die normale Ladekurve bei `wbminsoc` (siehe Wallbox-Grundregeln).
     Der Speicher lädt weiter nach der Ladekurve mit `iFc` als
     Laderahmen, der PV-Rest geht als Budget an die Wallbox. Der Modus schaltet
     den Speicher unterhalb
     der Haltezone nicht in den freien Automatikbetrieb. Oberhalb der Haltezone darf der
     Speicher die Wallbox bei Akku-Bezug unabhängig von der Kurvenlage bis
     `wbminsoc` stützen. In der Haltezone direkt über `wbminsoc` bekommt die
     Wallbox den batterieneutralen PV-Rahmen ohne erneuten Abzug des
     Speicher-Ladebedarfs (Akkustützung, Punkt 5). Der veröffentlichte PV-Anteil
     ist dieser Rahmen; im Band gibt es keinen vorrangigen Kurvenbedarf.
     Die Wallbox folgt im bestehenden 10-s-Takt. Der Akku deckt Übergänge und
     bei Unterdeckung bis zum bestehenden Unterdeckungsstopp; die Haltezone
     setzt keine eigene Entladekappe und führt kein Wh-Konto.
     Unterhalb von `wbminsoc` verhält sich der Modus wie `PV-Kurve ruhig`; an
     der Untergrenze senkt beziehungsweise stoppt der Wallbox Manager die
     Ladung. Bei Akkustützung bleibt die Ladegrenze der Ladekurve
     erhalten; nur die Entladeseite
     wird im zulässigen Rahmen freigegeben. Nötige Ladung zur Vermeidung von
     Abregelung hat weiterhin Vorrang. Eine geregelte Wallbox wird zuerst
     abgesenkt, und unterhalb der Untergrenze schaltet das Akku-Wh-Konto
     (Akkustützung, Punkt 4) sie bei
     Überschreiten seines Budgets ab. Die Notstromreserve bleibt vorrangig.

### Beobachtete Wallboxen

Eine openWB Software 2.x als Primary in `PV-Kurve ruhig` oder `PV + Akku`
sowie ein konfigurierter Ladepunkt im Modus `Aus` mit ausdrücklich gesetzter
Beobachtungspolitik wird über den Speicher berücksichtigt. Rolle, Modus und
Netz-, Preis- oder Pre-Dump-Auftrag gelten je Ladepunkt. Andere geregelte
Ladepunkte behalten ihre Budgets. Ohne Beobachtungspolitik bleibt Modus `Aus`
unverändert. Deaktivierte oder für diesen Dienst gesperrte Ladepunkte lösen
keine Beobachtungspolitik aus.

Die Speicherladung folgt dem normalen Kurvenregler. Bei aktivem abgesenktem
Abendziel gilt die unten beschriebene Ausnahme für den nicht nutzbaren
Fahrzeugüberschuss bis zur Korridorobergrenze. Eine beobachtete Wallbox
fordert keine feste Speicherladung an.
Ihre Leistung zählt in der Energiebilanz genau einmal; externe Wallboxen sind
bereits im gemessenen Hausverbrauch enthalten und bleiben für die Kurvenladung
Hauslast. In `PV-Kurve ruhig` und bei Politik `curve` deckelt E3DC-Control die
Entladung auf das Defizit von Haus und Wärmepumpe. Der Deckel wird ab 500 W
aktiv und endet erst nach 45 Sekunden durchgehend gültig gemessener Leistung
unter 300 W. Ohne gültige Messung setzt die Wallbox keinen Deckel; der
Speicher regelt dann wie ohne sie. Unabhängig davon bleibt unter dem
Kurvenkorridor für eine E3DC-Wallbox ohne gültige Messung die Entladegrenze
auf die Hausgrundlast aus der Akkustützung nach Korridorlage bestehen; eine
Messlücke gibt dort keine Akkuentladung frei. Senkungen wirken sofort; Erhöhungen des
gemessenen Defizitdeckels gedämpft und frühestens nach 30 Sekunden. Ein kleiner anhaltender
Hausbedarfssprung wird nach 30 Sekunden ebenfalls übernommen.

In `PV + Akku bis Untergrenze` und bei der Auswahl „PV + Akku (Speicher oberhalb Hausreserve)“
im Feld „Speicher bei Beobachten“ der Wallbox-Seite ist die Entladung oberhalb der wirksamen
`wbminsoc`-Untergrenze mit Hysterese frei. Am Boden gilt der Haus-/WP-Deckel.
Die Beobachtung hebt die Kurve auch dort nicht an: Das aktive Planziel führt
die Ladekurve, einschließlich eines gültigen Rückfallziels bei `wbminsoc`.
Ohne gültige Kurve entsteht daraus kein fester Ladeauftrag. Echte Preis-,
Slot- und Unwetterfenster bleiben wirksam; die beobachtete Leistung allein
löst sie nicht aus. Notstromreserve, Peak-Shaving, Hausanschluss und
Datenwächter behalten Vorrang.

### Zentrale Wallbox-Policy

- Die fachliche Wallbox-Entscheidung liegt zentral in den Policy-/Decision-
  Modulen unter `Installer/Wallbox/`, nicht in den einzelnen Treibern.
- Für alle aktiv geregelten Wallbox-Typen (E3DC, openWB, openWB Pro, go-e)
  gelten dieselben Grundentscheidungen: Laden, Halten, Reduzieren, Stoppen,
  nicht anfassen, Budget, Zielstrom, Netzfreigabe, Speicherstützung,
  `wbminsoc`-Grenzen, Pre-Dump, Preisfenster, Ladefenster und Hausabsicherung.
  Es gibt keine eigene Ladephilosophie je Wallbox-Typ.
- Treiber enthalten nur Gerätefähigkeiten, Messwert-Normalisierung und
  Befehlsübersetzung. Unterschiede wie 1p/3p, Umschaltfähigkeit, Fahrzeug nur
  einphasig, Mindeststrom, Weckverhalten oder fehlende Steuerfähigkeit sind
  Fähigkeits-Eingaben der zentralen Policy, keine eigenen Regelwelten.
  Messprotokoll und Steuerautorität sind zwei verschiedene Dinge.
- Pause, Not-Aus und Ladepunktsperre beenden eine laufende Ladung sofort mit quittiertem Stopp, auch in „Beobachten“. Anti-Flattern und Mindestladezeit verzögern diesen Stopp nicht. Das Abbruchbit der Box zeigt, ob die Box eine Ladung freigibt oder gesperrt hat. Native E3DC-Wallboxen erhalten einen Stoppimpuls nur, wenn sie frisch „nicht abgebrochen“ melden, auch ohne Leistungsbezug. „Abgebrochen“ quittiert den Stopp ohne weitere Flanke. Fehlt die Abbruchmeldung der Box über mehrere Proben, ist genau ein Stopp mit frischem Ladebeleg zulässig; die Anzeige meldet „Zustand der Box nicht lesbar“. Andere Typen nehmen auch ein stehendes Angebot zurück. Bleibt nach einer nativen Stoppflanke der Bitwechsel 30 Sekunden aus, entsteht ein Fehler. Im Fehlerzustand „Box reagiert nicht auf den Stopp“ erhalten Pause, Ladepunktsperre, Not-Aus und Hausanschluss gemeinsam genau eine zusätzliche Stoppflanke: frühestens 60 Sekunden nach dem letzten Stoppversuch, bei frischer Probe mit „nicht abgebrochen“ oder unbekanntem Bit und nur mit frischem Ladebeleg. Die Fehleranzeige erscheint ab Fehlerbeginn. Die zusätzliche Einmalflanke ist höchstens einmal je Stecksession und Dienstlauf zulässig; ist sie verbraucht oder für den Stoppgrund nicht berechtigt, bittet die Oberfläche, den Ladepunkt zu prüfen. Nach einem Neustart des Dienstes steht sie einmal neu zur Verfügung. Eine Stecksession endet erst mit bestätigtem Abstecken: mindestens drei aufeinanderfolgende frische Proben ohne gestecktes Fahrzeug über mindestens zehn Sekunden. Insgesamt sind höchstens drei Versuche je Ereignis zulässig; eine bereits verbrauchte Einmalflanke wird durch einen späteren Nutzer-Stopp nicht erneuert. Ein beobachteter externer Neustart wird bei Nutzer-Aus, Schutzgründen, Ladefensterende, Ziel erreicht, Abfahrt oder Budget-Zeitlimit erneut gestoppt, frühestens 30 Sekunden nach der letzten Flanke. Bei Unterdeckung übernimmt der Regelkern die externe Ladung und beendet sie nach seinen normalen Sitzungsregeln. Sperre, Pause und Not-Aus bleiben nach Dienst- und Host-Neustart sowie Containerstart bestehen. Die Ladepunktsperre gilt als Nutzer-Aus. Die Ladepunktsperre über den Schalter mit dem Power-Symbol des jeweiligen Ladepunkts aufheben. Nach Not-Aus bleibt die Freigabe in der erweiterten Ansicht auf der Seite „Wallbox“. Moduswahl, Abstecken und Speichern in der einfachen Ansicht heben die Sperre nicht auf. Fortsetzen, ein bewusster Moduswechsel, Sofortstart oder externes Fortsetzen an einer openWB Primary heben nur die Pause auf. Eine Pause an einer leeren Box bleibt bis „Fortsetzen“. Abstecken beendet sie nur, wenn E3DC-Control das Fahrzeug während der Pause gesteckt gelesen hat. Konnte die Box in dieser Zeit nicht gelesen werden (Statuslücke, Neustart), bleibt die Pause nach dem Abziehen bestehen und endet mit „Fortsetzen“. Fehlt der eingestellte Ladepunkt in der openWB-Antwort, zeigt die Diagnose dessen Nummer; die Ladepunktnummer im Config-Editor prüfen. In den PV-Modi kehrt eine Primary nach Freigabe eines eigenen Stopp- oder Sofortauftrags, bewusstem Moduswechsel oder aufgehobener importierter Fremdpause genau einmal auf PV zurück; dies gilt auch nach Abstecken und Wiederanstecken. Während Pause, Not-Aus oder Ladepunktsperre gibt es keine PV-Rückgabe. Eine Nutzerwahl an der openWB ohne solche Aktion bleibt bestehen. Bleibt „Beobachten“ eingestellt, wird beim Fortsetzen oder Freigeben einmalig die Grundeinstellung freigegeben und anschließend wieder beobachtet. Bei nativen Boxen hebt Fortsetzen in „Beobachten“ nur die eigene Pause oder Ladepunktsperre derselben Stecksession genau einmal auf, wenn die Box frisch „abgebrochen“ meldet. Diese Übergabe benötigt kein Regelbudget. Eine in der E3DC-App gesetzte Sperre hebt „Beobachten“ nicht auf. Nach Not-Aus erfolgt in „Beobachten“ keine automatische Freigabe; die Box bleibt bis zur App-Freigabe gesperrt. Endet eine Pause in „Beobachten“ durch bestätigtes Abstecken, bleibt eine native Box gesperrt, bis sie in der E3DC-App freigegeben oder ein Regelmodus gewählt wird. In einem Regelmodus ist eine App-Sperre kein dauerhaftes Aus: Die Box erhält Start und Stopp über denselben Umschaltbefehl, deshalb hebt der nächste reguläre Start der Regelung eine vor dem Start in der App gesetzte Sperre auf. Für ein dauerhaftes Aus die Ladepunktsperre (Schalter mit dem Power-Symbol) verwenden. Die bewusste Freigabe über den Schalter der Ladepunktsperre gibt die Box genau einmal frei, auch ohne gestecktes Fahrzeug, solange seit der Sperre weder eine Pause noch ein neues Anstecken dazwischenlag.
- `Aus` ist der bewusste Beobachtungsmodus: keine Regelbefehle, keine
  Auto-Erkennung. Nur beim bewussten Wechsel auf `Aus` in der WebUI wird einmalig
  die Wallbox-Grundeinstellung freigegeben; zusätzlich einmal beim Fortsetzen
  einer Pause in diesem Modus, nicht bei Reconnect oder Neustart.
  Beim bewussten Wechsel auf „Beobachten“ und beim Fortsetzen einer Pause in diesem Modus setzt E3DC-Control eine E3DC-Wallbox einmalig auf die gewählte Betriebsart und den eingestellten Maximalstrom, begrenzt auf Hausanschluss minus Reserve. Die gemeinsame Einstellung „Betriebsart für Beobachten wählen“ im Config-Editor bietet Sonnenmodus (Werkseinstellung) und Mischmodus. Ein fehlender oder unbekannter Wert bedeutet Sonnenmodus. Änderungen wirken erst beim nächsten bewussten Wechsel oder Fortsetzen, nicht während „Beobachten“. Der Rahmen ändert die Start-/Stoppfreigabe nicht. Ohne PV-Überschuss kann die Box im Sonnenmodus trotzdem aufhören zu laden. Im Mischmodus kann die Box je nach E3DC-Einstellung auch Netz und Hausakku nutzen; dies entspricht derselben Einstellung im E3DC-Portal. Danach regelt der E3DC selbst.
  Deaktivierte Wallboxen werden weder erkannt noch gesteuert.

### Akkustützung der Wallbox in `PV-Kurve ruhig` nach Korridorlage

1. **Grundsatz.** In `PV-Kurve ruhig` lädt die Wallbox aus PV-Überschuss. Der
   Hausspeicher ist keine Ladequelle für das Fahrzeug und gibt der Wallbox
   keine Akkuquelle für Anhebungen. Ob und wie viel er Wolken überbrückt,
   entscheidet die Speicher-Ladekurve, nicht ein fester SoC-Wert; nur
   unterhalb des Kurvenkorridors begrenzt E3DC-Control diese Stützung durch
   das Wolkenkontingent (Punkt 4).
   Akkuladen des Fahrzeugs bis zu einer Untergrenze gibt es ausschließlich in
   `PV + Akku bis Untergrenze` (Untergrenze `wbminsoc`). Auch bei dieser
   Akkustützung bleibt die Ladegrenze der Ladekurve bestehen; freigegeben
   wird nur die Entladeseite im zulässigen Rahmen.
2. **Bezugsgröße.** Die Lage des Speicher-SoC zum Kurvenkorridor zwischen
   Untergrenze (`soc_min_curve`) und Obergrenze (`soc_ceiling_curve`) des
   Speicherplans: `above_ceiling`, `inside_band`, `below_floor` oder `no_curve`
   (Feld `adaptive_curve_relation` im Storage-Zustand).
3. **PV-Anteil und Wolkenstützung.** Der Speicher veröffentlicht
   `budget_pv_w` nach festen Lasten und seinem eigenen Ladeanspruch sowie
   `budget_battery_w` als Rest des Gesamtbudgets. In AUTO-Freilauf beträgt
   dieser Ladeanspruch 0 W. Keine Momentanbilanz der Akkuleistung vergrößert
   den PV-Anteil. Eine PV-Box erhält nur den verbleibenden PV-Anteil nach
   den Akkuboxen. Die Korridorlage gibt ihr keine Akkuquelle für Anhebungen.
4. **Kurzes Halten.** Das Wolken-Kontingent gilt nur in der PV-Kurve unter dem
   Korridor; unter `wbminsoc` trägt die neue Speicherregelung (experimentell)
   eine laufende Ladung ohne Kontingent (Punkt 5). Es heißt
   `wb_curve_floor_support_wh` und beträgt automatisch 0,5 % der Kapazität,
   mindestens 50 Wh; ein Handwert gilt absolut, ebenfalls mindestens 50 Wh.
   Es zählt nur den tatsächlich aus dem Akku gestützten Anteil der PV-Boxen.
   Die Akkuquelle einer anderen Box hebt die Kontingentgrenze nicht auf.
   Bei geeigneter Unterdeckung erfolgt nach 60 Sekunden der Abstieg auf
   eine Phase. Das verbrauchte Kontingent bleibt auch über eine längere
   Nullpause der Phasensequenz erhalten und steht danach mit seinem Rest
   für weitere Wolken bereit. Unterdeckung hält höchstens den Mindeststrom; nach drei Minuten und
   mindestens fünf Minuten Ladung folgt der reguläre Stopp. Fehlt die
   Stützungsfreigabe, gilt dieselbe Unterdeckungsregel. Nach Ende des
   Wolken-Kontingents kann der Akku deshalb bis zu 180 Sekunden weiter stützen.
   Nach einem Phasenwechsel hält die Box bei Unterdeckung in den ersten
   480 Sekunden der bestehenden Phasensperre Mindeststrom; Schutzstopps wirken
   sofort. Die Wiederherstellung der Sperre erhält auch diese Haltezeit.
   Ohne gesetzte Phasensperre erzeugt ein selbst ausgeführter Wechsel keinen
   zusätzlichen Halt.
5. **`wbminsoc`.** Die Untergrenze begrenzt nur Akkustützung. Ein ausreichender
   veröffentlichter PV-Anteil erlaubt weiterhin Laden. Die bestehende
   SoC-Hysterese und Speicher-Haltezone bleiben erhalten. Netzladen im
   freigegebenen Netzfenster und Netzangebote bleiben an der Notstromreserve
   zulässig; der Speicherregler sperrt die Akkuentladung, die Akkustützung
   der Wallbox endet an der Reserve. In `PV-Kurve ruhig` trägt der Akku unter
   der neuen Speicherregelung (experimentell) eine laufende Ladung unter
   `wbminsoc` bei Wolken ohne Kontingent bis zum regulären Unterdeckungsstopp
   der Box (Punkt 4); die Notstromreserve geht vor. Der Wallbox-Dienst meldet
   dort kein „nur PV“. Mit der bestehenden Speicherregelung nutzt die Wallbox
   in `PV-Kurve ruhig` unter `wbminsoc` nur den PV-Anteil. „PV + Akku bis
   Untergrenze“, „Sofort bis Preislimit“ ohne Netzfenster und „Akku bis Abfahrt“
   im Abfahrtsfenster nutzen oberhalb der offenen Untergrenze das Gesamtbudget;
   darunter nur den PV-Anteil. Mit der neuen Speicherregelung lädt „Sofort bis
   Preislimit“ ohne Netzfenster dagegen wie `PV-Kurve ruhig` (Punkt 9). „Grundladung stabil“ hält Mindeststrom nur,
   solange seine bestehende Grundladungsbedingung gilt. Keine fehlende
   SoC-Messung öffnet eine Akkuquelle.
6. **Ein Entscheider.** Der Haltezonenvertrag führt keine Brücke. Ob und wie viel
   Stützung erlaubt ist, entscheidet der
   Storage Manager je Zyklus auf Basis des Wallbox-Intents. Der Wallbox-Intent
   meldet die Kurvenklasse der Wallbox (`battery_support_authorized`,
   `battery_support_reason` mit den Werten `curve_above_target`,
   `curve_within_corridor`, `curve_floor_wh_guard`,
   `curve_below_target_pv_only` und `wbminsoc_runtime_raise`, in den Modi mit
   Akkuladen bis zur Untergrenze `wbminsoc_floor_open` und
   `wbminsoc_floor_closed`). Sperrt die Entscheidung des Speichers die
   Stützung, schreibt er Freigabe und Grund im selben Zyklus in den
   Wallbox-Rahmen: `false` mit `curve_below_target_pv_only` (PV-only-Klasse),
   `wbminsoc_hold_zone` (Haltezone, Punkt 5; der Haltezonenvertrag
   `wallbox_wbminsoc_hold_zone` steht zusätzlich im Rahmen) oder
   `wbminsoc_runtime_raise`. Ohne solche Sperre stehen beide Felder nicht im
   Rahmen; der Wallbox Manager nutzt dann seine eigene Kurvenklasse. In den
   Modi mit Akkuladen bis zur Untergrenze wertet die Speicherseite direkt das
   wbminSoC-Tor (`wbminsoc_gate_open` im Wallbox-Intent) aus.
   Der Wallbox Manager fordert keine Stützung an; er
   regelt innerhalb des Rahmens und ist seinerseits alleiniger Entscheider für
   Strom, Phasen und Stop der Wallbox.
7. **Harte Schranken unberührt.** Nutzer-`Aus`, Notstromreserve, Hausanschluss,
   Pre-Dump, Preisfenster und `Sofort bis Preislimit` behalten ihre Regeln.
8. **Anzeige.** Die Wallbox-Seite zeigt kurze Meldungen zu Störungen, Grenzen und Wartegründen je Ladepunkt.
   Die Diagnose nennt im Entscheidungssatz Anteil, Strom, Phasen und Grund.
   Das Wolken-Kontingent und die gemessene Wirkung bleiben von einer bloßen
   Freigabe unterscheidbar. Fehlende Quellen erscheinen als
   `null` mit Gültigkeit und Quelle. Fehlt nur der gültige PV-Teil, erhalten
   PV-Boxen weder Start noch Anhebung; ein gültiges Gesamtbudget bleibt für
   Akkuboxen nutzbar.
9. **Akkurecht je Box (neue Speicherregelung, experimentell).** Führt die neue
   Speicherregelung, gilt das Akkurecht jeder Box nach ihrem eigenen Modus. Eine
   Box in „Sofort bis Preislimit“ ohne eigenes Netzrecht (kein offenes
   Preisfenster, kein Ladeplan-Slot, keine Marktfreigabe, kein Boost) lädt beim
   Akku wie `PV-Kurve ruhig`: kein Akkustart, auch nicht über der
   Korridor-Oberkante, in der Wolke unter dem Korridor das Wolkenkontingent,
   im und über dem Korridor trägt der Akku eine laufende Ladung wie in
   `PV-Kurve ruhig`, abends ohne gültige
   Ladekurve kein Akku, unter `wbminsoc` wie Punkt 5. Im Netzfenster, am
   Fensterende, bei Ladeplänen, Marktfreigaben, Boost und Pre-Dump bleibt
   alles wie beschrieben. Neben einer Box in „PV + Akku bis Untergrenze“ oder
   „Akku bis Abfahrt“ behält diese ihr Akkurecht bis `wbminsoc`, die Box in
   `PV-Kurve ruhig` bzw. „Sofort bis Preislimit“ ohne Netzrecht lädt aus PV
   und dem Wolkenkontingent; jede Box zählt in Budget und Bilanz genau
   einmal. Haltezone und Korridorrest gelten für die Anlage; sie lesen
   `PV-Kurve ruhig` nur, wenn alle gesteckten geregelten Boxen so laden.
   Fehlt die Modus- oder Netzrechtsangabe einer Box, gilt das bisherige
   Verhalten. Mit der bestehenden Speicherregelung bleibt alles wie bisher:
   „Sofort bis Preislimit“ ohne Netzfenster nutzt Akku bis `wbminsoc`, das
   Akkurecht gilt für die Gruppe.

### Wallbox-Grundregeln

- Ein Auto, das nicht lädt, gilt wie eine Box ohne gestecktes Auto, an jedem
  Wallbox-Typ: E3DC-Control erkennt kein „Fahrzeug voll“, sperrt nicht und senkt
  das Angebot nicht ab. Vom gemeinsamen Hausanschluss belegt jede Box, was sie
  gerade misst; ohne frische Messung zählt ihr Höchststrom. Vom Budget nimmt ein
  ruhendes Auto nichts (ruhend nach 45 Sekunden unter 300 W), den Rest bekommen
  die anderen Boxen. Das Angebot bleibt nur mit gültigen Phasenwerten, gültiger
  Aufteilung auf die Boxen und solange der Hausanschluss ohne die Wallboxen den
  Mindeststrom der Box trägt; sonst nimmt es der Schutz am Hausanschluss wie
  bisher weg. Zieht das Auto wieder, gelten die Regeln einer laufenden
  Ladung: im Modus das Wh-Konto, ohne Budget der Stopp nach drei Minuten
  Unterdeckung und der Mindestladezeit; die Ruhezeit zählt nicht mit. Bei einer
  kurzen Pause unter 45 Sekunden läuft die Unterdeckung weiter, nur ein fälliger
  Stopp wartet bis zur nächsten Abnahme. Das wieder ziehende Auto sinkt im
  nächsten Regeltakt selbst auf seinen Rahmen. Liegt der Hausanschluss dabei
  kurz über der Grenze, sinken die anderen Boxen im nächsten Regeltakt, nie
  unter den Mindeststrom (Abschnitt „Wallbox-Regelkern“).

- Bei klassischer openWB wird die tatsächliche Rolle unterschieden: Secondary
  mit Sollstrom und Heartbeat, Primary-PV mit eigener PV-/Ladepunktlogik oder
  ausdrücklich aktivierter Primary-Direktpfad. Eine Rolle folgt nie aus dem
  Produktnamen oder einem MQTT-Messwert. Direkte Phasenbefehle an eine
  klassische openWB gibt es nicht; Herstellerregler und lokale Grenzen bleiben
  bestehen, und es gibt keine pauschalen Lademodus-Kommandos für alle Rollen.
  Anzeige und Diagnose passen zur tatsächlichen Rolle und Befehlsautorität.
- openWB Pro wird im Standalone-Betrieb ausschließlich über `connect.php`
  gesteuert: Lesen per `GET`, Sollstrom `ampere` (0 oder 6,0–32,0), Phasenziel
  `phasetarget` 1 oder 3, Weckruf `cp_interrupt=true`, Heartbeat `heartbeatenabled`.
  `update=1` löst das Firmware-Update der Box aus und gehört nicht zur Regelung;
  E3DC-Control sendet es nur auf Klick auf den Knopf „Pro-Update“ der Seite „Wallbox“.
  Regelmäßiges Lesen und Steuern hält den Heartbeat aktiv.
- openWB-Serien- und native MQTT-Wallboxen liefern reale Zählerwerte, wenn
  vorhanden. Langzeitberechnung und Hausverbrauch rechnen mit echten
  Wallbox-Messwerten, nicht mit interpolierten Sollwerten.
- Die Mindestladezeit ist einstellbar und beträgt mindestens fünf Minuten; es
  gibt keine universelle Herstellergrenze. Nach einem Stopp startet die Ladung
  erst nach erneuter Startqualifizierung und frühestens nach dem Mindestabstand
  des Geräteprofils (45 bis 180 s). Die Sperre für einen weiteren Phasenwechsel ist von der
  CP-Unterbrechung getrennt und beträgt beim gebundenen Vertrag mindestens
  480 s.
- Phasenfähigkeit der Wallbox, erlaubtes Schaltziel und tatsächlich vom
  Fahrzeug genutzte Phasen werden getrennt geführt. Eine Ladepause oder
  fehlende Leistung belegt keinen Phasenverlust. E3DC-Control startet eine
  feste E3DC-Wallbox vor der ersten Messung mit drei Phasen, bei einem
  gewählten Profil mit dem kleineren Wert. Danach gilt die höchste vollständig
  und frisch gemessene Phasenzahl bis zum bestätigten Abstecken. Nach einem
  Dienstneustart misst das System neu. Start, Strom und Stopp entscheidet allein
  der Regelkern (siehe `doc/Native_Wallbox.md`, „Phasenerkennung an einer festen
  Wallbox“).
- Geplante Ladefenster starten mit der maximal erlaubten Leistung unter
  Beachtung der Hausabsicherung und enden hart mit 0 W.
- `wbminsoc` begrenzt die Unterstützung der Wallbox aus dem Hausakku. Echter
  freier PV-Überschuss darf auch darunter Laden ermöglichen, sofern die
  übrigen Schutzgrenzen eingehalten sind. Eine pauschale PV-Ladesperre folgt
  daraus nicht. In `PV + Akku bis Untergrenze` führt der Planer das Abendziel
  abhängig vom gemeinsamen Energiebedarf von Hausakku und Fahrzeugen:

  Für alle Wallboxen (geregelt und beobachtet) gilt dieselbe Zielwahl:
  In `PV + Akku bis Untergrenze` sowie in `Aus` mit der Auswahl
  „PV + Akku (Speicher oberhalb Hausreserve)“ im Feld „Speicher bei Beobachten“ der Wallbox-Seite prüft der
  Planer Akku, Fahrzeug und Gesamtbedarf getrennt. Mit „PV (Speicher folgt Ladekurve)“ bleibt das normale Abendziel unverändert.

  Der Akku-Anteil ist auf seine Ladeleistung begrenzt. Fahrzeugenergie zählt
  nur in Slots, deren Überschuss die Fahrzeug-Mindestleistung erreicht.
  Jedes Fahrzeug wird einzeln gegen seinen Bedarf geprüft; ein kleines
  Ladeziel kann die fehlende Lademöglichkeit eines anderen Autos nicht decken.
  Bei aktivem Rückfallziel nimmt der Speicher im Kurvenkorridor Überschuss
  auf, den das Fahrzeug nicht nutzen kann: unter seiner kleinsten gültigen
  Mindestleistung oder als Rest, wenn alle ladenden Fahrzeuge ihre Höchstleistung
  erreichen. Dafür muss die frische Fahrzeugleistung höchstens 200 W unter der
  gültigen Höchstleistung liegen oder das Stromziel am Höchststrom stehen.
  Aus dem Null-Halt beginnt die Ladung nach 60 Sekunden durchgehend gültigem
  Rest mindestens 200 W unter dem Fahrzeugminimum beziehungsweise mindestens
  200 W Rest bei Höchstleistung. Im Zwischenband bleibt der bisherige Zustand;
  ungültige Proben oder Lücken setzen die Eintrittszeit zurück. Eine bereits
  laufende Akkuladung aus einem höchstens 10 Sekunden alten Vorzyklus setzt
  sich ohne neue Wartezeit fort. Die Ladegrenze ist das kleinere von Geräte-
  Maximalleistung und gemessenem Rest, ohne Begrenzung durch die Kurvensteigung.
  Ladegrenzen unter 300 W werden wie sonst auf 0 W geklemmt. Eine Lastspitze
  beendet den Zustand erst nach 60 Sekunden durchgehend fehlendem Rest;
  das aktuelle Ladeangebot wird sofort auf den gemessenen Rest begrenzt.
  An `soc_ceiling_curve` endet diese Ausnahme hart; dort gilt die normale Kurve.
  Der bestehende Abregel-/Einspeiseschutz und AUTO-Freilauf bleiben wirksam.
  Hausanschluss-/Einspeisereserve, Abendfreigabe, Halt vor Kurvenstart, Pre-Dump,
  Preis-/Slotfenster und Schutzzustände haben Vorrang.
  Der Rest ist der gemessene Saldo `max(0, Akkuladung − Netzbezug)`, mit
  negativem Netzbezug bei Einspeisung und negativer Akkuladung bei Entladung.
  Haus, Wärmepumpe und jede Wallbox zählen dabei genau einmal.
  Der Wallbox Manager berücksichtigt die veröffentlichte Korridorladung bei
  seiner eigenen Startprüfung genau einmal: Der Speicher veröffentlicht den
  Rest aus einem gemeinsamen Netz-/Akkuprobenpaar. Rest und gefilterter
  Exportraum werden alternativ verwendet, niemals addiert.
  Sobald er starten oder höher regeln
  will, gibt der Speicher frei. Strom, Phasen und Stop entscheidet die Wallboxregelung.
  Kann keines der geeigneten Fahrzeuge an irgendeinem Zeitpunkt aus PV laden,
  gilt die normale Kurve (`vehicle_cannot_use_pv`). Unbekannte Leistungsgrenzen
  sind kein Beleg fehlender PV-Lademöglichkeit.

  Die Leistungsgrenzen verwenden mögliche Phasen sowie Geräte- und
  Fahrzeuggrenzen. Der Mindeststrom ist mindestens 6 A, mindestens der
  konfigurierte Wert und bei gemeldetem Gerätewert der höhere. Die Herkunft
  von Mindeststrom, Höchststrom und Phasen wird getrennt ausgewiesen.
  Nennwerte sind keine Messung. Fehlen Grenzen, vergrößert das Fahrzeug
  den nutzbaren PV-Anteil nicht. Phasenstufen werden für die Prognose als
  Leistungsbereich angenähert; der Gerätepfad prüft die ausführbare Stufe.
  Nur die Bedarfsbilanz beginnt am aktuellen 15-Minuten-Slot; der übrige
  Planerzeitstrahl beginnt an der vollen Stunde. Fahrzeugbedarf und geplante
  Lasten der Art `external_wallbox` zählen genau einmal. Eine geplante
  Wallboxlast wird im Vergleich bei aktivem Fahrzeugbedarf oder bestätigter
  Ladung mit unbekanntem Bedarf zurückgebucht, ohne Zuordnung zu einer
  bestimmten Wallbox und ohne Änderung der Slotbilanz.

  Reicht die PV nicht für Akku und Fahrzeug, endet die heutige PV-Kurve bei
  der Hausakku-Untergrenze (`effective_wb_floor_soc`), auch bei „Prognose auf
  100%“. Bekannter Nullbedarf lässt das normale Ziel bestehen. Der Bedarf
  stammt aus bestätigtem SoC, Ziel und Fahrzeugkapazität oder dem restlichen
  kWh-Sitzungsziel einschließlich Ladeverlusten. Ein unbekanntes eigenes
  openWB-Ziel wird nicht als E3DC-Control-Ziel angenommen.

  Der Messbeleg schaltet ab 500 W ein und nach 45 Sekunden gültig unter
  300 W aus; genau 300 bis unter 500 W halten den bisherigen Zustand.
  Bei externen Wallboxen löscht eine fehlende gültige Messung den Ladebeleg ohne Nachhaltezeit. Unterbrechungen setzen den
  45-Sekunden-Timer zurück; negative Leistung bleibt ungültig, niemals 0 W.
  Bei der E3DC-Wallbox bleibt die bisherige Nachhaltung bis zu 600 Sekunden
  ab der letzten gültigen Bestätigung erhalten. Die fehlende aktuelle Leistung
  bleibt dabei unbekannt.
  Der getrennte Beleg „Auto hat geladen“ hält bei unbekanntem Bedarf das
  Rückfallziel nur am Tag der letzten Bestätigung ab 500 W und nur innerhalb
  derselben Steck-Episode. Bei externen Wallboxen endet damit auch der Tagesbeleg bei Datenverlust. Er endet bei Pause, Vollmeldung, bestätigtem Abstecken oder
  nach 60 Minuten gültig unter 300 W, während genügend PV-Überschuss und ein
  Stromangebot mindestens in Höhe des Fahrzeugminimums vorhanden sind.
  Kurze Wolken, fehlendes Angebot und einzelne unbestätigte
  Absteckmeldungen bis einschließlich zwei Minuten halten die Verfallsuhr nur an;
  sie zählen nicht als Angebotszeit. Eine längere Unterbrechung setzt sie zurück.
  Das Angebot verwendet den vorhandenen geglätteten Netzwert. Normale Akkuladung
  ist kein Fahrzeugangebot: Für diese Uhr zählen Einspeisung und belegter
  Mindeststrom. Ohne belegte Leistungsgrenzen oder Stromangebot läuft die Uhr
  nicht; der Diagnosegrund bleibt sichtbar. Der Tagesbeleg liegt im Dienstspeicher
  und benötigt nach dessen Neustart eine neue Bestätigung ab 500 W.
  Bei fehlender gültiger Messung einer externen Wallbox nach der
  15-Sekunden-Frischegrenze entfällt
  der Wallbox-Einfluss ohne Nachhaltezeit: kein Entladedeckel und keine
  Budgetreservierung. Gültig gemessene weitere Ladepunkte bleiben wirksam.
  Der Hausverbrauch einschließlich externer Wallbox bleibt vollständig in
  der Bilanz. Mit der Rückkehr gilt die aktuelle Messung ohne alte Latches.

  Ohne gültige Messung einer konfigurierten externen Wallbox bleibt ihre
  unbekannte Leistung im gemessenen Hausverbrauch enthalten. Diese Zeitabschnitte
  werden als „Haus inkl. Wallbox (unbekannt)“ gekennzeichnet und nicht zum Lernen
  der Hausverbrauchsprognose oder ihrer historischen Profile verwendet. Die
  Energiesummen und die Regelung am Netzpunkt bleiben erhalten; es gibt keinen
  zusätzlichen Leistungsabzug. Die E3DC-Wallbox mit eigenem Messpunkt ist davon
  nicht betroffen.

  Zur normalen Kurve geht es ab 110 % Deckung aller drei Energieprüfungen,
  zurück unter 100 %. Jede Wahl hält etwa 15 Minuten (30 Sekunden Toleranz
  für den Planlauftakt). Entfallener Ladebeleg, fehlende PV-Lademöglichkeit,
  Pause und bestätigtes Abstecken lassen die normale Wahl sofort zu.
  Der Übergang nutzt die frisch berechnete Kurve mit einem gespeicherten
  abklingenden Versatz, höchstens eine Stunde. Prognoseänderungen wirken
  weiter; der Sprung je Planlauf bleibt auf eine maximale 15-Minuten-Ladung
  begrenzt. Eine bloße Unwetterwarnung beendet die Überbrückung nicht; ein aktiver
  Unwettereingriff, ein geändertes Ziel oder eine geänderte Reserve beenden sie.
  Auch Entscheidungswechsel, Tageswechsel und Ablauf der Stunde beenden den
  Übergang. Die Begrenzung gilt am aktuellen Kurvenpunkt; die Rampe danach
  kann steiler sein, am Kurventagesende gilt unmittelbar das normale Ziel.
  Eine relevante Intent-Änderung muss 60 Sekunden stabil bleiben.

  Bei aktivem Rückfallziel darf die Unwetter-Vorladung die PV-Zielkurve bis
  zum höheren Unwetterziel anheben, einschließlich des Endankers, aber nur
  bis zum Warnende. Danach gilt wieder das PV-Ziel. Ohne aktives Rückfallziel
  bleibt die Unwetterkurve auf das normale Speicherziel begrenzt.

  `active_target_soc` und `can_reach_target` beziehen sich auf das wirksame
  PV-Kurvenziel. `normal_target_soc` und `normal_target_can_reach` beschreiben
  das normale Speicherziel separat. Pre-Dump und Preis-Netzladen behalten
  ihr normales Ziel. Unwetter-Vorladeanker werden nicht auf das Rückfallziel
  begrenzt. Bei aktivem Rückfallziel bleibt die Schlechtwetterreserve aus;
  nach Kurvenende und für die Folgetagskurve gilt sie wieder. Der Folgetag
  veröffentlicht eine normale Zielwahl. Notstromreserve, Nutzer-Aus und
  andere Schutzgrenzen behalten Vorrang.
- Wärmepumpe und Wallbox: Die Priorität berücksichtigt die tatsächliche
  Aufnahme und den geschützten Verdichterbetrieb. Auch im Messwertbetrieb
  kann ein höher priorisierter Start einmalig eine befristete Startreserve
  erhalten. Sobald die Wärmepumpe Leistung aufnimmt, ersetzt ihre gemessene
  Istleistung die Startreserve. Läuft die Frist ohne Start ab, wird die
  Reserve frei; derselbe Bedarf verdrängt die Wallbox nicht erneut.
  Nicht angenommene freigegebene Leistung kann die Wallbox erhalten.
  Führt die neue Speicherregelung (experimentell) den Speicher, gibt es keine
  Startreserve: Eine stehende Wärmepumpe bucht nichts, eine laufende nur ihre
  gemessene Leistung. Steht sie in der Reihenfolge vor der Wallbox, gilt die
  Leistung eines ladenden Autos für sie als frei.
  Mindestlaufzeiten werden nur durch benannte Schutzfälle verkürzt; ein
  gewöhnlicher Budget- oder Prioritätswechsel genügt nicht. Im Luxtronik-
  Messwertbetrieb schützt die Mindestlaufzeit auch beim Wh-Kontingentende
  und bei gesperrter Netz- oder Akkuunterstützung (0 W/0 Wh).
  Inselbetrieb, Hausanschlussgrenze und Gerätefehler wirken sofort; die
  SoC-Sicherheitsabschaltung wartet die Mindestlaufzeit eines laufenden Verdichters ab. Der Netzstopp verlangt 30 Sekunden zusammenhängend frischen
  WP-Netzanteil über 2.500 W, begrenzt auf min(WP-Leistung, Netzbezug minus 200 W). Im Tariffenster gilt für Tarifaufträge und den Tarifstart stattdessen der eingetragene elektrische Profilwert, mindestens 2.500 W. Ohne frische WP-Einzelmessung (fehlend, ungültig oder älter als 45 Sekunden) zählt der gesamte Netzbezug abzüglich 200 W. Die Frist beträgt auch dann 30 Sekunden zusammenhängend mit frischen Netzwerten; ein Wechsel der Messgrundlage beginnt sie neu. Nutzer-Aus
  und Notstromreserve nehmen den PV-Auftrag zurück; ein laufender Verdichter
  beendet seine Mindestlaufzeit, für Heizung und Warmwasser gleich. An der
  Notstromreserve sperrt der Speicher die Entladung; die Restlaufzeit kommt aus
  dem Netz. Die SoC-Sicherheitsabschaltung gilt auch bei Preis- und Negativpreis-Boosts. Tarif-Aufträge
  mit aktivem Tarif-Halt behalten die Mindestlaufzeit. Der Speicherregler muss dazu
  im aktuellen Zyklus nachweislich die Entladung um die gemessene WP-Leistung
  begrenzen. Bei fehlendem oder veraltetem Beleg und bei Vorrang der
  Lastspitzenkappung gilt der SoC-Schutz wie bei den übrigen Aufträgen: Ende
  nach der Mindestlaufzeit.
  
  Nutzer-Aus beendet manuelle Aufträge, Preis-, Pre-Dump-, PV- und Tarif-Aufträge sofort. Bei allen gesteuerten WP-Ausgängen
  behält ein passend belegter laufender Verdichter für Warmwasser und Heizung seine allgemeine Mindestlaufzeit.
  „AUTO AUS“ wird ohne Dienstneustart im laufenden Dienst eingelesen. Fehlt der aktuelle
  Gerätestatus oder die Verdichterbeobachtung, bleibt der Mindestlaufhalt für
  eigene positive Aufträge höchstens 60 Sekunden ab der letzten gültigen Beobachtung
  bestehen. Wiederholte Abfragen verlängern die Frist nicht; eine neue gültige Probe
  erneuert den Beleg. Danach wird der Auftrag zurückgenommen. Gerätefehler,
  EVU-Sperre, Inselbetrieb, Hausanschlussgrenze, eine zu kalte Wärmequelle und Uhrfehler wirken weiterhin sofort.
  Es gelten die
  gerätespezifischen elektrischen Leistungsprofile, keine erfundenen
  Solltemperaturen.
- Bei Vorrang der Wärmepumpe zählt für den Defizittimer eines bereits
  ausgespielten PV-Boosts auch die aktuell gemessene Leistung nachrangiger
  Wallboxen. Die Bewertung rechnet diese Last einmal aus der gemessenen Netz-
  und Akkubilanz heraus: zuerst wird der Netzbezug entlastet, anschließend
  jede gemessene Akkuentladung bis zur verbleibenden gemessenen
  Wallboxleistung. Ein Defizit liegt erst vor, wenn ohne diese Wallboxlast
  noch Netzbezug oder Akkuentladung über dem bestehenden Toleranzband bliebe.
  Starts behalten ihre bisherige Qualifikation. Nimmt die Wärmepumpe Strom
  auf, verteilt der bestehende Verbraucherregler die Leistung neu und
  begrenzt die nachrangige Wallbox; die Defizitbewertung sendet keinen
  zusätzlichen Wallbox-Befehl. Bestehende Quellen-, Kontingent- und
  Schutzgrenzen gelten weiter. Bei Vorrang der Wallbox bleibt die bisherige
  Bewertung bestehen.
- `Sofort bis Preislimit`: Das Netzpreislimit (`dvcarlimit`) gilt nur für diesen Modus. Die normale Ladeplanung wird
  nicht durch das globale Preislimit blockiert.

### Pre-Dump-Grundregeln

- Pre-Dump bleibt abschaltbar (`predump_enable`).
- Ein Punktlandungsfenster `pd_max_hours = 0` darf die Ladekurve nicht
  versteckt aushebeln.
- Pre-Dump-Untergrenze (`storage_predump_min_soc`) und Startfenster gehören in
  denselben Bedienblock wie der Pre-Dump-Schalter.
- Deaktivierter Pre-Dump wird weder als aktiver Entladepfad angezeigt noch
  geplant; die Kurve fällt dann nicht zur Pre-Dump-Untergrenze ab.
- Die Pre-Dump-Untergrenze ist nur die Untergrenze der aktiven
  Vorab-Entladung, kein normales Nachtziel.
- Nachts darf der Speicher grundsätzlich bis zur Notstromreserve
  beziehungsweise entlang eines sinnvollen Nachtpfads entladen; morgens wird
  mit PV Richtung Morgenpuffer geladen.

## Speicher und Ladekurve

Die Ladekurve ist eine Soll-SoC-Trajektorie für den Speicher. Sie wird vom
`storage_simulator.py` mit Wetterprognose, Verbrauchsmodell, Strompreisen,
saisonalem Nachtverbrauch und optionalem Mittagsziel erstellt.

Aktueller Stand:

- vergangene und aktive Stützpunkte werden eingefroren,
- kommende Punkte werden rollierend geglättet,
- zukünftige Pre-Dump-/Startanker werden nicht auf den aktuellen SoC
  hochgezogen,
- Pre-Dump schafft vor Kurvenstart gezielt Platz gegen Abregelung,
- im Zielkurven-Modus „Prognose auf 100%“ werden 100 Prozent nur dann erst kurz
  vor dem PV-Ende geplant, wenn ein Grund vorliegt (Einspeiselimit,
  Abregeldruck, Direktvermarktung oder Pre-Dump); sonst endet die Kurve am
  letzten nutzbaren Überschuss (Details in `Ladekurve_Berechnung.md`, Freilauf),
- Pre-Dump kann freigegebene Verbraucher über ein gemeinsames Budget nutzen,
- Wärmepumpenleistung wird als eigener Verbraucher geführt und nicht doppelt im
  Hausverbrauch gezählt,
- der Manager führt die Kurve weich über `iFc`, gemeldeten SoC und geglätteten
  Aufholbedarf,
- abends wird nicht mehr zwanghaft auf die Kurve entladen, weil das Haus den
  Speicher ohnehin natürlich nutzt.

Jede Verbraucherleistung zählt in Budget und Bilanz genau einmal. Eine
E3DC-Wallbox wird vom E3DC getrennt vom Hausverbrauch gemessen; externe
Wallboxen stecken im Hausverbrauch. In einer gemischten Messung wird deshalb
nur der externe Anteil aus dem Hauswert entfernt. Die Wärmepumpe mit
E3DC-Leistungsmesser (WP-Typ 6) ist in der aufbereiteten Hausleistung bereits
herausgerechnet und wird am allgemeinen Leistungsdeckel nicht nochmals
abgezogen. Fehlende Einzelmessungen eingebetteter Lasten erzeugen keinen
zusätzlichen Verbrauchsabzug. Die kurze Entprellung eines frisch gemessenen
Leistungsabfalls bleibt erhalten.

Wenn E3DC-Control diese Ladekurve führt, sollte das wetterbasierte Laden im
E3/DC-Hauskraftwerk deaktiviert sein. Die E3/DC-Funktion ist ein eigener
Ladeplaner und kann die Batterieladung trotz einer von E3DC-Control gesetzten
AUTO-Ladeobergrenze zurückhalten. Die Open-Meteo-/Forecast-Prognose von
E3DC-Control arbeitet davon unabhängig weiter. Erkennt E3DC-Control gleichzeitig
die E3/DC-Statussignale `Laden gesperrt` und `Warten auf Sonnenschein`, wird die
Kurvenladung als extern zurückgehalten angezeigt. Die Geräteeinstellung wird
weder automatisch noch zyklisch über RSCP verändert.

### Akkuplatz vor negativen Börsenpreisen (experimentell)

Neuere Photovoltaikanlagen erhalten für eingespeisten Strom keine Vergütung,
solange der Börsenpreis negativ ist. Der Schalter „Akkuplatz vor negativen
Börsenpreisen freihalten“ (`storage_negative_price_hold_enable`, ab Werk aus)
schiebt das Laden des Speichers in diese Zeiten. Er steht im Config-Editor bei
der Ladekurve.

- Der Speicherplan zählt die kommenden Viertelstunden mit negativem Börsenpreis
  und den dort erwarteten PV-Überschuss, höchstens die Ladeleistung des
  Speichers. Um diese Energie senkt er davor die Ladekurve. Mit dem Beginn des
  Fensters gilt wieder die normale Kurve.
- Das Tagesziel, ein selbst eingestelltes Zwischenziel bis zu seiner Uhrzeit und
  der erste Punkt der Ladekurve bleiben bestehen. Der Schalter entlädt den
  Speicher nicht; ist er morgens schon voll, entsteht kein zusätzlicher Platz.
- Beide Speicherregelungen lesen dieselbe Ladekurve. Notstromreserve,
  Hausanschluss, Einspeisegrenze und Pre-Dump ändern sich nicht.
- Der Schalter wirkt nur, wenn die Vergütung nach den Angaben unter „Netz &
  Tarif › Einspeisevergütung (EEG)“ bei negativem Börsenpreis für mindestens
  einen Teil der Anlage entfällt. Unvollständige Angaben meldet der
  Config-Editor.
- Ein fehlender oder veralteter Börsenpreis gilt nicht als negativ. Null ist
  nicht negativ.
- Bei eingeschalteter Direktvermarktung bleibt der Schalter ohne Wirkung; sie
  plant den Akkuplatz selbst.
- Vorrang haben Unwetterschutz, Schlechtwetterreserve und ein manueller
  Ladeanker. Ohne verlässliche PV-Prognose oder bei einem laut Prognose nicht
  erreichbaren Tagesziel bleibt die normale Kurve.

Der zweite Schalter „Dafür vorher ins Netz entladen“
(`storage_negative_price_grid_discharge_enable`, ab Werk aus) erscheint, wenn der
erste eingeschaltet ist. Fehlt trotz der gesenkten Ladekurve Platz, entlädt der
Pre-Dump den Speicher vorher bis zu diesem Platz.

- Der fehlende Platz ist die im Fenster ladbare Energie abzüglich des Platzes,
  der bis zum Ende des Entladefensters ohnehin frei ist; der bis dahin erwartete
  Hausverbrauch zählt genau einmal mit. Verlangt der Abregelschutz mehr, gilt
  dessen Bedarf; beide werden nicht addiert.
- Es gelten die Pre-Dump-Regeln: Untergrenze, Startfenster, Ende vor dem
  Kurvenstart, Morgenpuffer, Notstromreserve und Einspeisegrenze. Statt des
  ersten Kurvenpunkts begrenzen Pre-Dump-Untergrenze und Morgenpuffer die
  gesenkte Ladekurve.
- Entladen wird nur, wenn der Börsenpreis im ganzen Entladefenster bekannt und
  nicht negativ ist.
- Erlaubt eine Einstellung das Laden des Speichers aus dem Netz (Marktladen,
  Negativpreis-Boost für den Speicher, Netzladen des Unwetterschutzes,
  Reserve-Netzladen der Notstrom-Vorhaltung, Nachladen der
  Lastspitzenbegrenzung), entfällt das vorherige Entladen. Entladene Energie wird so nicht mit Netzstrom ersetzt.

Jede zusätzliche Entladung lässt den Akku altern. Scheint die Sonne schwächer als
vorhergesagt, fehlt die entladene Energie abends und wird aus dem Netz bezogen.

Statuszeile, Speicherplan und Log nennen Grund und Zeit, zum Beispiel
„Ladekurve hält Platz für negativen Börsenpreis 11:00–15:00“. Fällt die Sonne im
Fenster schwächer aus als vorhergesagt, kann abends Ladung fehlen. Lädt täglich
ein Auto mit Sonnenstrom, vermeidet das Freihalten geschätzt nur etwa die Hälfte
der Einspeisung wie ohne Auto, weil das Auto einen Teil davon selbst aufnimmt.
Wartet mit der neuen Speicherregelung ein Auto in `PV-Kurve ruhig`, ohne schon zu
laden, lädt der Akku bis zum Beginn des Fensters trotzdem nur nach der Ladekurve,
auch wenn sie ohne Absenkung genug Platz lässt. Der übrige Überschuss steht dem
Auto zu oder geht ins Netz.

### Heizstab nur bei negativem Börsenpreis (experimentell)

Das Feld „PV-Auto“ des Heizstabs (`hs_auto_mode`) kennt drei Werte. Es steht im
Config-Editor unter „Peripherie › Verbraucher › Heizstab und
Warmwasser-Wärmepumpe“. Ist der Heizstab als Wärmepumpen-Typ eingetragen, steht
es bei der Wärmepumpe unter „Anbindung“ und heißt „PV-Auto-Modus“.

| Auswahl | Verhalten |
|---|---|
| `Aktiviert` (1, ab Werk) | Der Heizstab nutzt überschüssigen Solarstrom, sobald er reicht. |
| `Manuell` (0) | Die Automatik schaltet den Heizstab nie ein. |
| `Nur bei negativem Börsenpreis` (2) | Bei negativem Börsenpreis wie `Aktiviert`, sonst wie `Manuell`. |

- Die Zeiten stehen im Speicherplan. Eine Viertelstunde zählt nur, wenn ihr
  Börsenpreis bekannt und negativ ist und an diesem Tag für mindestens einen Teil
  der Anlage die Einspeisevergütung entfällt. Maßgeblich sind die Angaben unter
  „Netz & Tarif › Einspeisevergütung (EEG)“.
- Ist die ganze Anlage betroffen, kostet der Strom für den Heizstab in dieser Zeit
  keine Vergütung. Ist nur ein Teil betroffen, entgeht für den anderen Teil weiter
  Vergütung. Unter 100 kW gilt die Regel erst ab dem 1. Januar nach dem Einbau des
  intelligenten Messsystems.
- Der Heizstab nutzt nur eigenen Überschuss. Die Auswahl gibt keinen zusätzlichen
  Netz- oder Akkustrom frei; Wolkenpuffer, Reihenfolge der Verbraucher,
  Mindestüberschuss, Mindest-SoC, Notstromreserve und Hausanschluss gelten wie bei
  `Aktiviert`.
- Am Ende der Zeit schaltet der Heizstab-Dienst mit seinem nächsten Regeltakt aus.
  Fehlt der Speicherplan oder ist er älter als 30 Minuten, bleibt der Heizstab aus.
- Die Auswahl gilt für ELWA, Modbus-Heizstäbe und Shelly-Relais. So lässt sich auch
  ohne unterstützte Wärmepumpe ein eigener Heizstab nutzen.
- Ein manuelles Vollgas führt der Heizstab-Dienst unabhängig davon aus. Die globale
  Automatik geht immer vor.
- Auf der Heizstab-Seite stehen dieselben drei Werte im Auswahlfeld: „PV-AUTO AN“,
  „PV-AUTO AUS“ und „NUR BEI NEGATIVPREIS“ (nur bei negativem Börsenpreis).

Außerhalb dieser Zeiten nennt der Status des Heizstabs den Grund, zum Beispiel
„Wartet auf negativen Börsenpreis - Heizstab aus, nächster ab 11:00“.

## Wallbox-Regelung

Die Wallbox-Regelung arbeitet pro Wallbox mit Modus, Mindest-SoC, Budget und
Hysterese. Die sichtbaren Nutzer-Modi sind bewusst klein gehalten:

| UI-Modus | Bedeutung |
|---|---|
| `Beobachten` (intern `Aus`) | E3DC-Control beobachtet, die Wallbox bzw. der E3DC regelt selbst. Beim bewussten Wechsel und beim Fortsetzen einer Pause in diesem Modus wird einmalig die Grundeinstellung freigegeben. Pause und Not-Aus stoppen weiterhin sofort. Geplantes Netzladen bleibt gesperrt. |
| `PV-Kurve ruhig` | E3DC-Control lädt aus PV-Überschuss entlang der Speicher-Ladekurve mit Hysterese. Das Wolkenkontingent gilt nur unterhalb des Kurvenkorridors. Unter dem Korridor erhält die Wallbox den reinen PV-Überschuss (Abschnitt „Akkustützung der Wallbox in `PV-Kurve ruhig` nach Korridorlage“). |
| `Grundladung stabil` | Wie PV-Kurve ruhig, aber mit stabiler 1p/3p-Grundladung, solange `wbminSoc` laut Planung erreichbar bleibt. |
| `PV + Akku bis Untergrenze` | Das Auto darf PV plus Hausspeicher oberhalb der Hausakku-Untergrenze nutzen. In der Haltezone direkt über der Untergrenze folgt die Wallbox dem PV-Rahmen des Speichers; der Akku überbrückt bis zum normalen Unterdeckungsstopp ohne eigenes Energiekonto. Oberhalb der Haltezone ist die Entladestützung freigegeben; die Ladegrenze folgt weiter der Ladekurve, einschließlich nötiger Ladung zur Vermeidung von Abregelung. Unterhalb der Grenze lädt das Auto wie in `PV-Kurve ruhig` nur aus PV-Überschuss, der Speicher stützt nur Hausverbrauch und Wärmepumpe, Netz bleibt außen vor. |
| `Sofort bis Preislimit` | E3DC-Control bietet bei ausreichender Leistung sofort PV und Hausspeicher bis zur Hausakku-Untergrenze an. Der aktuelle Preis begrenzt spontanen Netzstrom. Echte Ladepläne und bestätigte Marktfreigaben können Netzstrom unabhängig davon freigeben. Mit der neuen Speicherregelung (experimentell) lädt die Box außerhalb ihres Netzfensters beim Hausspeicher wie `PV-Kurve ruhig` (nur PV und Wolkenkontingent, kein Akkustart); im Netzfenster und mit der bestehenden Speicherregelung bleibt es wie beschrieben (Abschnitt „Akkustützung der Wallbox in `PV-Kurve ruhig` nach Korridorlage“, Punkt 9). |
| `Akku bis Abfahrt` | Lädt im Freigabefenster vor der Abfahrtszeit aus PV und Hausspeicher bis zur Hausakku-Untergrenze `wbminsoc`; Netzladen bleibt gesperrt (Ausnahme: eigens eingeschalteter Negativpreis-Boost für die Wallbox), ein Netz-Ladeplan entfällt. Außerhalb des Fensters, zur Abfahrtszeit und bei erreichtem Fahrzeugziel wird gestoppt; an der Untergrenze kann mit ausreichendem PV-Anteil weitergeladen werden (`wb<n>_battery_departure_time`, `wb<n>_battery_departure_window_h`). |

Geplantes Netzladen per Zeitfenster/Slot darf in allen aktiven Modi außer `Akku bis Abfahrt` laden und
ignoriert bewusst das globale Wallbox-Preislimit, weil die Preislogik bereits
bei der Slot-Auswahl steckt.

Wichtige Schutzlogik:

- Schwellen wie `wbminsoc` arbeiten mit Hysterese.
- Die Netzbremse prüft Netzpunkt minus frisch gemessene Netzboxleistung.
  Zwei Regeltakte über 300 W senken den Strom bis zum Mindeststrom.
  Nach Start, Anhebung oder Phasenwechsel wartet sie auf eine frische
  Messquittung: Annäherung an den neuen Sollwert, spätestens nach 30 Sekunden.
  Eine erneute Anhebung braucht nach der Gegenkorrektur 30 Sekunden unter 300 W.
  Netzboxen haben keine Netzbremse. Hausanschlussgrenzen wirken sofort.
  Details: `doc/Native_Wallbox.md`, „Netzbezug beim Laden: direkte Regelung
  und Netzbremse“.

- Liegt der Speicher in `PV-Kurve ruhig` unter seinem Zielkorridor und ist das
  Wh-Stützkontingent der Wallbox-Ladung verbraucht (Akkustützung nach Korridorlage,
  PV-only), begrenzt der Speicher-Manager, solange eine Wallbox tatsächlich
  lädt (ein ab 500 W, aus erst nach 45 s gültig unter 300 W; Akkustützung,
  Punkt 3), die Entladung auf Hauslast plus
  Wärmepumpe minus PV zuzüglich der Reserve `wb_curve_pv_only_house_reserve_w`
  (Standard 300 W, Mindestwert 300 W; Config-Editor, „Peripherie › Verbraucher › Wallbox › Laderegelung“ → „Regelung:
  PV-Überschuss und Hausakku“, Feld „Reserve unter der Kurve“). Die Wallboxen
  erhalten dann nur echten PV-Überschuss; die Reserve fängt Lastsprünge bis zum
  nächsten Heartbeat ab.
- Fehlende, nicht endliche oder mit einem RSCP-Tagfehler gemeldete Kernwerte
  erscheinen in den Live-Daten als `null`, mit Gültigkeit und Quelle. Ein frischer
  Messwert von 0 W bleibt ein Messwert. Ein Hauswert unter −100 W ist ungültig.
  Abweichungen zwischen Haus und Leistungsbilanz oder zwischen Netz und
  Phasensumme sowie 0 W PV bei hoher Stringspannung sind Hinweise und ändern
  die Messwerte nicht. Abschnittsfehler außerhalb des Leistungsabrufs entwerten
  nicht die gesamte Probe. Fehlt PV oder Haus, stellt der Speicher für Verbraucher
  0 W mit dem Grund `pv_or_home_missing` bereit; daraus entsteht kein Akkuangebot.
  Die bestehenden Speichergrenzen und die Netzladeentscheidung werden dadurch
  nicht pauschal freigegeben. Die Notstromreserve bleibt wirksam.
- Für die Speicherregelung gilt eine Messfrist von zehn Sekunden ab der
  Messzeit `_ts`. Diese gemeinsame Frist gilt auch für den kanonischen
  POWER_SETTINGS-Readback und dessen Bestätigungsnachweis. Bestätigungsstatus,
  Werteprüfung und Befehlsvertrag bleiben erforderlich.
  Die Abrufdauer zählt zum Messalter: Bei dauerhaft langsamen Abrufen kann
  die Probe bereits vor der nächsten Veröffentlichung veralten. Bei Abrufdauer
  D und Veröffentlichungsabstand I gilt ideal D + I > 10 Sekunden;
  Leserzeitpunkt und Zeitstempelrundung können die Grenze vorziehen. Das Alter der Live-Daten zählt ab der Messung der
  Leistungsprobe, auch wenn spätere Abrufe die Veröffentlichung verzögern.
  Eine fehlende Live-Datei, fehlende oder ungültige Messzeit
  sowie ältere Messwerte benutzen denselben Fehlerausgang wie ein echter
  RSCP-Fehler des Leistungsabrufs, ein ungültiger Ladestand oder ein fehlender
  bzw. ungültiger Notstrom-Status: Netzladen endet, das Verbraucherbudget ist
  0 W und aktive Speichergrenzen werden einmal freigegeben. Bis zur ersten
  gültigen Probe entsteht keine neue aktive Vorgabe; anschließend stellt der
  vorhandene Readback-Abgleich die benötigten Grenzen wieder her.
  Die Statuswerte 0 (nicht möglich) und 3 (nicht verfügbar) sind gültig.
  Gültiger Inselbetrieb (1 oder 4) hat Vorrang und sperrt externe Budgets.
  Fehlende PV- oder Hausmessung allein ist kein Auslöser dieses Ausgangs.
  Wechseln gültige und ungültige Proben im Zwei-Sekunden-Takt, können
  Freigabe und Wiederherstellung in jedem Zyklus einen flüchtigen
  POWER_SETTINGS-Vertrag schreiben. Diese erklärte Ausnahme folgt aus der
  sofortigen Rückgabe und Rückkehr; es gibt keine zusätzliche Entprellung.
  Zusammenhängende Ausfälle geben dagegen nur einmal frei. Wie häufig
  solche Wechsel im Feld auftreten, ist noch nicht gemessen.
- Ohne vorherige Reservesperre übernimmt bei Messausfall die E3DC-eigene
  Reserve. Eine bereits aktive Reservesperre bleibt erhalten. Ein Sprung des
  Ladestands nach oben hebt sie erst nach der vorhandenen Erholungsbedingung
  auf: mindestens Reserve + 1,5 Prozentpunkte, mindestens 30 Sekunden und
  mindestens drei frische gültige Proben.
  Die Reserve sperrt ausschließlich die Akkuentladung. Laden aus Netz
  und PV bleibt bei gültigen Daten nach den bestehenden Regeln möglich.
- Kurve und Reserve rechnen mit dem vom E3DC gemeldeten Ladestand.
  SoC-Sprünge erscheinen nur als Hinweis „vermutete Kalibrierung“ und lösen
  weder ein Veto noch einen eigenen Regel-Ladestand aus. Alte Einstellungen
  zur Messfrist, Sprungprüfung und zum Regel-Ladestand werden nicht mehr
  ausgewertet; der Konfigurationsvalidator weist darauf hin.
- Eine gemeldete PV von 0 W ist ein Messwert; die Speicherregelung kann für
  einige Sekunden ihre Ladegrenze anpassen. Bei einer zehn Sekunden langen
  echten PV-Null trotz Stringspannung kann sie kurz von Kurvenhaltung zu
  AUTO wechseln und den Ladedeckel beispielsweise von 0 auf 1000 und zurück
  auf 0 W ändern. Daraus folgt kein Wallbox-Stopp oder Phasenbefehl.
- Ob die Wärmepumpenleistung im E3DC-Hauswert steckt, legt
  `storage_home_wp_split` fest (Config-Editor unter „Peripherie › Verbraucher › Wallbox › Laderegelung“, früher „Speicher & Konfiguration“,
  Feld „Wärmepumpe im Hauswert“): `include` bedeutet im Hausverbrauch enthalten,
  `separate` bedeutet eigener Zähler außerhalb des Hauswerts. Altwert `auto`,
  leere und unbekannte Angaben gelten beim Lesen als `include`; eine
  automatische Schreibmigration findet nicht statt. Bei bekannter WP-Leistung
  wird diese für die getrennte Darstellung aus dem Hauswert herausgerechnet.
  Ohne Einzelmessung bleibt der Hauswert einschließlich Wärmepumpe erhalten.
  In Budget und Bilanz zählt jede Leistung genau einmal.
- Die Netzphasen stammen aus dem eindeutigen Leistungsmesser mit ROOT-Rolle
  (`PM_TYPE = 1`). `wurzelzaehler` von 1 bis 65535 übersteuert die Rolle;
  0 und ungültige Einträge verwenden die Gerätezuordnung. Ohne eindeutigen
  ROOT bleiben die Phasen unbekannt. Gültige 0 W bleiben Messwerte. Der
  Speicher verwendet weiterhin den EMS-Netzwert. Rollen werden nach Dienststart höchstens alle 60 Sekunden gelesen,
  bis genau ein Wurzelzähler feststeht; danach erst beim nächsten Dienststart.
- Einphasiges Laden an einer openWB Pro darf über 20 A hinaus nur nach
  Messung freigegeben werden: `wb_pcc_phase_basis` (Standard
  `e3dc_pm_active_power` = Netzbezug je Phase vom E3DC-Wurzelzähler ÷
  Wechselrichter-Spannung plus gemessener Wallbox-Strom; `off` = fest 20 A) und
  `grid_pcc_imbalance_max_a` (Schieflast-Wächter, 10–32 A, Standard 20 A ≙
  4,6 kVA) stehen im Config-Editor unter „Netz & Tarif › Hausanschluss“ (früher „Wallbox & Fahrzeug“)
  → „Einphasiger Deckel openWB Pro (Messbasis)“. Voraussetzungen: eine einphasige Obergrenze über 20 A im Feld
  „WB1 openWB Pro 1p Max. (A)“ bzw. „WB2 openWB Pro 1p Max. (A)“ (`wb<n>_openwb_pro_1p_max_amp`, leer = 20 A), eine
  gültige Hausabsicherung aus dem E3DC oder der Nutzereingabe und die Zuordnung
  „WB1 lokale L1 liegt auf Netzphase“ bzw. „WB2 …“ (`wb<n>_grid_phase`). Beide Felder stehen bei der Wallbox im
  Kapitel „Wallbox: Ströme, Phasen und Zeiten“; der 35-A-Ersatzrahmen für PV-Laden zählt nicht. Ein höherer
  Nutzerwert überschreibt den E3DC-Wert erst nach ausdrücklicher Bestätigung.
  Ohne beide Werte ist Netzladen nicht möglich; der
  automatische Software-Nachweis dieser Zuordnung beim Laden ist nur ein Hinweis (Dashboard:
  „Zuordnung bestätigt“); ohne frische Messwerte (10 s) gilt sofort wieder
  20 A. Anhebung +1 A je Regelschritt, Absenkung sofort. Details:
  `doc/Native_Wallbox.md`, Abschnitt „Einphasiger Stromdeckel aus
  Netzphasenmessung“.
- openWB Pro, schneller Ladestart: Nach bestätigtem Abstecken stellt die
  Einstellung „Nach dem Abstecken: Schneller Start (6 A)“ einmalig das konfigurierte Angebot von
  6 A her. Das gilt unabhängig vom PV-Budget, denn eine leere Box zieht
  keine Ladeleistung. Ein bereits passendes Angebot löst keinen Befehl aus;
  fehlt die Bestätigung, bleiben die begrenzten Readback-Wiederholungen aktiv.
  Nutzer-`Aus`, Notstromreserve, Hausanschluss- und Hardwareschutz gelten
  weiterhin. Nach dem Anstecken übernimmt die Regelung eine bereits laufende
  Ladung; Akku-Wh-Kontingent und Defizitkaskade begrenzen sie wie üblich.
  Das kann ohne ausreichendes Budget kurze Ladefenster und zusätzliche
  Schützschaltungen verursachen und ist eine bewusste Komfortwahl.
  Die Alternative „Sicherheitsvariante (0 A)“ lässt die Box ohne positives Angebot stehen:
  Laden beginnt erst bei ausreichendem Budget. Nach einem Managerneustart
  bleiben bis zum ersten gültigen Budget Starts und Anhebungen gesperrt.
  Typisierte Absenkungen, Stops, Schutz-Null und Not-Aus bleiben erlaubt.
  Allein das oben beschriebene Angebot an die frisch bestätigte leere Box
  ist von der reinen Budgetsperre ausgenommen. Erzwungener Stop, Pre-Dump-Halt,
  Laufzeitsperre und Budget-Timeout sperren auch dieses Angebot.
- Beendet das Fahrzeug an der openWB Pro selbst die Ladung, bleibt ihr Angebot
  stehen wie an jeder anderen Box (Wallbox-Grundregeln): kein `ampere=0`, keine
  CP-, Phasen- oder Startwiederholung. Ein 15 bis unter 45 Sekunden alter
  Budgetdatensatz hält ein stehendes Angebot unverändert; er erlaubt keine
  Anhebung und keinen neuen Ausgang. Für den Hausanschluss zählen bis zur
  Quittung eines Starts oder einer Erhöhung Istleistung und Zuteilung derselben
  Box einmal mit dem höheren Wert, danach die Messung. Ungültige eigene Status-
  und Live-Daten sowie Gruppen-, Hausanschluss- und andere harte Schutzgrenzen
  wirken sofort.
- Start und Phasen folgen dem gemeinsamen Regelkern. Ein gültiger Anteil
  über der Mindestleistung qualifiziert den Start nach 60 Sekunden; eine freigegebene Netzquelle startet ohne diese Wartezeit. Bleibt
  das Fahrzeug im Standby oder folgt seinem eigenen Ladeplan, wird der
  Start nicht wiederholt; nach spätestens 30 Sekunden nennt der
  Entscheidungssatz den fehlenden Ladebeginn. Ein später selbst ladendes
  Fahrzeug wird ohne neue Startflanke übernommen.
- Die Phasenentscheidung nutzt den eigenen Quellenanteil: aufwärts nach
  60 Sekunden, abwärts nach 60 Sekunden geeigneter Unterdeckung. Elektrische Reservierung,
  Speicherfreigabe, bestätigter Phasenreadback und die vorhandene
  Gerätesequenz bleiben nötig. Die mindestens 480 Sekunden nach einem
  Wechsel sperren weitere Phasenwechsel, nicht den bestätigten
  Wiederanlauf. Ein Export-Wh-Konto und ein zusätzlicher Vorlauf entfallen.

- openWB Pro mit einphasig hinterlegtem Fahrzeug: Die Phasen der Box werden
  nicht umgeschaltet; Mindestleistung und Budget folgen dem Fahrzeug
  (1,38 kW), der einphasige Stromdeckel den gemessenen aktiven Phasen.
  Details: `doc/Native_Wallbox.md`, Abschnitt „openWB Pro als reiner Aktuator“.
- openWB Pro wird direkt über `connect.php` gesteuert, wenn E3DC-Control Master
  sein soll.
- openWB Software 2.x als `primary` bleibt eigener Energiemanager; E3DC-Control
  darf nur per bewusst aktiviertem Primary-Pfad Modus/Stop/Sofortladen über
  simpleAPI setzen.
- openWB Software 2.x als `secondary` muss in openWB selbst auf
  `Steuerungsmodus: secondary` und `Steuerung über Modbus als secondary: An`
  stehen. Dann setzt E3DC-Control Sollstrom plus Heartbeat.
- Eine reine Messwallbox lässt sich über ein MQTT-Leistungstopic wie
  `evcc/loadpoints/1/chargePower` ohne gesteuerten Wallbox-Typ einbinden.
  E3DC-Control zeigt ihre Leistung in Übersicht, Verlauf und Statistik als
  Wallbox und steuert sie nicht; Prognose und Regelung verwenden weiter den
  Hausverbrauch einschließlich dieser Wallbox.

## Wärmepumpen

Bei SG-Ready-Ausgängen sperrt die Heizgrenze die automatische Freigabe nicht.
Bedarf besteht, wenn mindestens eine gültige, frische Warmwasser- oder
Rücklauftemperatur unter ihrem Maximum abzüglich Totzone liegt. Fehlende
Kanäle zählen nicht; ohne gültige Temperaturdaten gibt es keine automatische
Freigabe. Das Temperaturziel ist erst erreicht, wenn alle gültigen Kanäle
ihr Ziel erreicht haben. Signalhalt, Mindestlaufzeit und Wiedereinschaltsperre
bleiben wirksam. Luxtronik und iDM behalten ihre Sommer-/Winter-Umschaltung
über die Heizgrenze und ihre bisherige Saisonanzeige.

Eine Wärmepumpe mit direktem Startweg (etwa iDM) erhält für einen PV-Start
ihre Startzuteilung erst, wenn der Überschuss über die Startverzögerung
`pv_boost_delay` qualifiziert ist, auch wenn gerade kein nachrangiger
Verbraucher läuft. Die Zuteilung gilt danach für die kurze Startfrist bis zur
Verdichterannahme; anschließend zählt die gemessene Aufnahme. SG Ready behält
sein Startfenster von mindestens 150 Sekunden.

Im Luxtronik-Messwertbetrieb (`wp_pv_control_mode=measured`) bietet der
Energy Manager den PV-Boost bei qualifiziertem Überschuss an. Die Startkante
benötigt die WP-Startleistung plus das bestehende 500-W-Schaltband. Bei Vorrang
„WP vor Wallbox“ zählt auch der Überschuss, den die Wallbox gerade verbraucht;
ihr Haltebudget erzeugt kein künstliches PV-Defizit. Ein aktiver Wallbox-Start-Halt
sperrt trotzdem neue WP-Starts. Beginnt er erst nach dem Versand, bleibt der
gemessene WP-Verbrauch im Budget sichtbar.

Automatische Zusatzfreigaben für PV, Preis/Markt und Tariffenster beginnen
nur mit gültigem Akkustand ab `min_soc`. Unter `max(5, min_soc − 5)` endet
die Freigabe. Bei aktivem Taktschutz (Mindestlaufzeit oder Wiedereinschaltsperre
gesetzt) gilt zuvor die belegte Verdichter-Mindestlaufzeit und der zehnminütige
Signalhalt. Beide Fristen laufen parallel; danach folgt keine zusätzliche
Stoppverzögerung. Ohne bestätigten Verdichterstart gilt nur der belegte Signalhalt.
Ohne Taktschutz endet die Freigabe sofort unter dieser Stoppschwelle. Netz-, Hardware-, Quellen- und andere Schutzschranken
bleiben vorrangig. Die Eigenregelung der Wärmepumpe, Nutzeraufträge und die
eigene Pre-Dump-Planfreigabe behalten ihre bisherigen Bedingungen.

Die Laufzeitgrenze bleibt während einer laufenden Episode auch bei einem Besitzerwechsel oder einer Konfigurationsänderung fest. Nach einem Neustart gilt die kürzere Dauer aus dem gespeicherten Wert und der aktuellen Mindestlaufzeit der ursprünglich gespeicherten Klasse (Pre-Dump oder allgemein). Eine Erhöhung verlängert die Episode nie; eine Verringerung verkürzt sie nur nach einem Neustart auf den aktuellen Nutzerwert, sofern die gespeicherte Dauer nicht schon kürzer war. So bleibt der eingestellte Taktschutz erhalten, ohne zusätzliche Laufzeit mit möglichem Netzbezug oder Akkuentladung unter Min SoC zu erzeugen.

Der PV-Boost reserviert keine Leistung und keine Energie, auch nicht beim
Versand. Die Voraussetzung ist die frische E3DC-Bilanz: Einspeisung abzüglich
des noch nicht erfüllten Kurvenladebedarfs. Bereits gemessene Akkuladung und
Verbraucher werden nicht nochmals abgezogen. Die geplante Akkuladung behält
Vorrang. Beim Halten eines gesendeten Boosts, auch vor dem Verdichterstart, darf der momentane
Kurvenbedarf zurückstehen, wenn P10 (ersatzweise 70 % von P50 oder 70 % der
frischen Punktprognose) bis zum heutigen Ladeende nach Haus und Wallbox den
restlichen Akkubedarf am wirksamen Kurvenziel und die Wärme deckt. Haus und
Wallbox gehen mit P50 oder ihrer gültigen Punktprognose ohne Abschlag ein, der
Wärmebedarf wird nicht zusätzlich von der PV-Deckung abgezogen. Je Abschnitt
zählt höchstens die Leistung, die Akku (laut bestehender Ladegrenze) und
Wärmepumpe zusammen aufnehmen können. Eine noch nicht erneuerte Plandatei gilt
dafür bis höchstens fünf Minuten nach ihrem Slotende; die maximale Planalterung
von 30 Minuten bleibt. Für diese Halteprüfung zählt die gemessene
Akkuladung genau einmal zum verfügbaren PV-Rahmen; eine Entladung bleibt
über die bestehende 200-W-Bandprüfung ausgeschlossen.
Ohne temperaturgebundene Restlaufschätzung gilt für den Boost eine volle
Mindestlaufzeit mit mindestens der konfigurierten Start-/Maximalleistung;
eine höhere Wärmeprognose ersetzt diesen Ansatz, sie wird nicht addiert.
Zusätzlich bleiben 10 % des Gesamtbedarfs, mindestens 0,5 kWh, sowie die
WP-Energie für die Wolkenüberbrückung (höchstens 300 s) als Reserve.
Ein einzelner deckender Messpunkt setzt die Defizitfrist nicht zurück;
dazu sind mindestens 60 s durchgehende Deckung nötig.
Fehlende, veraltete oder unplausible Prognosen lassen den Kurvenvorrang bestehen.
Echter Netzbezug oder Akkuentladung für die WP bleibt ein Rücknahmegrund nach
der Wolkenüberbrückung. Mindestlaufzeit und Schutzzeiten bleiben vorrangig.
Die Ausnahme gibt keinen neuen Start frei und ändert keinen Speicher-Ausgang.
Der Haltegrund `measured_pv_offer_held_forecast_covers_curve` und
`curve_forecast` zeigen Entscheidung und Rechengrößen.
Der Storage Manager zählt die gemessene WP-Aufnahme genau einmal;
ohne Aufnahme bleibt das Budget für andere Verbraucher verfügbar.
`wp_pv_start_wait_s` bleibt im Messwertbetrieb eine Diagnosefrist und beendet
weder das Sollwertangebot noch eine Reservierung. Fehlende oder veraltete
Messwerte behandelt der folgende Abschnitt.

Der gesendete Sollwert bleibt bei ausreichendem Überschuss stehen, auch wenn
der Verdichter nicht startet oder die Zieltemperatur erreicht wird. Die Anlage
entscheidet ihren Verdichterstart selbst. Ein bereits erreichtes Boost-Ziel
öffnet keinen neuen Auftrag. Erst anhaltendes PV-Defizit über
`wp_pv_boost_release_s`, Schutz, Nutzer-Aus, ein Besitzerwechsel oder das Ende
der bestehenden Freigabe beendet den Boost. Im direkten Luxtronik-Messwertbetrieb
zählen für ein Ende durch das positive Netz-Wh-Kontingent nur gemessene,
zugeordnete WP-Anteile, höchstens Netzbezug minus 200 W. Nicht gemessene
Buchungen und das Akkukonto sperren nur die jeweilige Brücke. Ein verbrauchtes
Netzkontingent beendet bei weiterem WP-Netzbezug erst nach Mindestlaufzeit und
der zehnminütigen Haltezeit des Sollwerts. Auch bei gesperrter Unterstützung
(0 W/0 Wh) bleibt dieser Mindestlaufhalt im Messwertbetrieb bestehen. Der
unabhängige Netzstopp bei mehr als 2.500 W WP-Netzanteil (ohne frische WP-Einzelmessung: gesamter Netzbezug abzüglich 200 W) über 30 Sekunden kann früher eingreifen.
Inselbetrieb, Hausanschlussgrenze und Gerätefehler wirken sofort; die
SoC-Sicherheitsabschaltung wartet die Mindestlaufzeit eines laufenden Verdichters ab. Der Netzstopp verlangt 30 Sekunden zusammenhängend frischen
WP-Netzanteil über 2.500 W, begrenzt auf min(WP-Leistung, Netzbezug minus 200 W). Im Tariffenster gilt für Tarifaufträge und den Tarifstart stattdessen der eingetragene elektrische Profilwert, mindestens 2.500 W. Ohne frische WP-Einzelmessung (fehlend, ungültig oder älter als 45 Sekunden) zählt der gesamte Netzbezug abzüglich 200 W. Die Frist beträgt auch dann 30 Sekunden zusammenhängend mit frischen Netzwerten; ein Wechsel der Messgrundlage beginnt sie neu. Nutzer-Aus
und Notstromreserve nehmen den PV-Auftrag zurück; ein laufender Verdichter
beendet seine Mindestlaufzeit, für Heizung und Warmwasser gleich. An der
Notstromreserve sperrt der Speicher die Entladung; die Restlaufzeit kommt aus
dem Netz. Die SoC-Sicherheitsabschaltung gilt auch bei Preis- und Negativpreis-Boosts. Tarif-Aufträge
mit aktivem Tarif-Halt behalten die Mindestlaufzeit. Der Speicherregler muss dazu
im aktuellen Zyklus nachweislich die Entladung um die gemessene WP-Leistung
begrenzen. Bei fehlendem oder veraltetem Beleg und bei Vorrang der
Lastspitzenkappung gilt der SoC-Schutz wie bei den übrigen Aufträgen: Ende
nach der Mindestlaufzeit.

Nutzer-Aus beendet manuelle Aufträge, Preis-, Pre-Dump-, PV- und Tarif-Aufträge sofort. Bei allen gesteuerten WP-Ausgängen
behält ein passend belegter laufender Verdichter für Warmwasser und Heizung seine allgemeine Mindestlaufzeit.
„AUTO AUS“ wird ohne Dienstneustart im laufenden Dienst eingelesen. Fehlt der aktuelle
Gerätestatus oder die Verdichterbeobachtung, bleibt der Mindestlaufhalt für
eigene positive Aufträge höchstens 60 Sekunden ab der letzten gültigen Beobachtung
bestehen. Wiederholte Abfragen verlängern die Frist nicht; eine neue gültige Probe
erneuert den Beleg. Danach wird der Auftrag zurückgenommen. Gerätefehler,
EVU-Sperre, Inselbetrieb, Hausanschlussgrenze, eine zu kalte Wärmequelle und Uhrfehler wirken weiterhin sofort.

Im Inselbetrieb werden alle Kanalbesitzer sofort zurückgenommen, auch Preis- und
Prognosepausen; die Wärmepumpe übernimmt wieder ihre eigene Regelung.

Steht die Akku- oder Netzstützung auf 0, zählt ein Akku- oder Netzanteil der
laufenden WP wie fehlende Sonne: Er beendet den PV-Boost erst nach der normalen
Wolkenfrist (`wp_pv_boost_release_s`) und frühestens nach der Mindestlaufzeit.
Kurze Wolken kosten so etwas Akku- oder Netzenergie, aber keinen Verdichterstopp.
Nach 60 Sekunden durchgehender Deckung beginnt die Frist neu; bei leerem Akku
kann wechselnde Bewölkung deshalb wiederholt Netzstrom kosten.

Lädt eine von E3DC-Control geregelte Wallbox aus Sonne und kommt mehr als
200 W Strom aus dem Netz, zählt der Netzanteil der WP zuerst bei der Wallbox:
Sie nimmt mit ihrer eigenen Regelung zurück (Strom absenken, bei zu wenig
Leistung nach drei Minuten und nach der Mindestladezeit stoppen). So lange
läuft der PV-Boost weiter, und das Netz-Wh-Konto der WP bleibt stehen; jede
Wattstunde zählt genau einmal. Danach zählt das Konto der WP.
Das gilt unabhängig von der Verbraucherrangfolge, auch bei Netzunterstützung auf 0.
Das Warten gilt auch, wenn der Akku einen Teil trägt; zusätzliche
Stützung wird dadurch nicht frei. Die Wolkenfrist der WP ruht
während dieses Wartens. Das Warten endet spätestens nach zusammen 30 Minuten je
Ladevorgang; bei höchstens 2.500 W dauerndem WP-Netzanteil sind das höchstens
1,25 kWh je Ladevorgang. Nur ein belegtes Ladeende erlaubt eine neue Frist
desselben Ladepunkts, weder ein Phasenwechsel noch ein neuer WP-Auftrag. Zwei
Ladepunkte werden getrennt verfolgt. Ein bestätigter Ladestopp beendet das
Warten mit der nächsten frischen Statusprobe. Fehlt der frische Wallbox-Beleg,
zählt der Netzanteil sofort im Konto der WP; der Boost bleibt dann noch
höchstens 60 Sekunden stehen. Belegt eine frische Messung das Ende von Ladung
oder Netzbezug, gibt es diesen Nachlauf nicht. Ein Wechsel des Auftrags, etwa
durch den Komfort-Timer, wartet nie auf die Wallbox.
Als Ladung gilt eine Wallbox-Aufnahme über 200 W; Standby zählt nicht.
Wallboxen mit eigener Ladeentscheidung (etwa openWB als Hauptregler) sowie
Sofort-, Netz- und Preisladung begründen kein Warten. Fehlt eine
Einzelmessung, entsteht kein gemessenes Netzende; ohne gültigen Wallbox-Beleg
gelten Bilanz und normale Wolkenfrist.

Bei Luxtronik im Messwertbetrieb kann der PV-Boost eine bereits laufende
Warmwasserbereitung übernehmen und ihr Ziel anheben. Voraussetzung sind eine
frische Verdichterbeobachtung im Betriebszustand Warmwasser, gemessener
Netzbezug höchstens 200 W und keine Akkuentladung. Das Startbudget ist
Einspeisung plus aktuelle gemessene WP-Leistung, genau einmal gezählt.
Da kein neuer Verdichterstart erfolgt, gelten für diese Übernahme weder
Startpuffer noch Wiedereinschaltsperre. Danach gelten Mindestlaufzeit,
Wallbox-Vorrang beim Netzende und das gemessene Netzkonto unverändert.
Bei Heizbetrieb oder fehlenden frischen Daten gilt die normale Startprüfung.
Eine unterbrochene oder veraltete Messreihe setzt die 30-s-Netzfrist zurück;
fehlende Werte werden nicht als 0 W verwendet.

Ein verbrauchtes gemessenes Netzkontingent ist keine Tagesobergrenze und keine
Startsperre. Ein neuer PV-Start braucht dann zusätzlich 500 W Überschuss zum
normalen Startpuffer von 500 W: bei 3.500 W Startleistung also mindestens 4.500 W.
Das verlangt mehr PV-Deckung, reserviert aber keine zusätzliche Last. Ein
erneuter selbstständiger Start der Wärmepumpe bei weiter stehendem PV-Sollwert
erhält die volle Mindestlaufzeit. Bei 2 kW und 30 Minuten können so je Lauf bis
zu 1 kWh zusätzlicher Netzbezug entstehen.
Preis- und Prognosepausen warten bei einem PV-gedeckten Boost bis zum Auftragsende;
ihr eigenes Ende nimmt den PV-Sollwert nicht zurück. Wird im Pausenzyklus ein
WP-Netzanteil oberhalb der Zählschwelle gemessen, endet der Boost nach seiner
Mindestlaufzeit.
Positive Anforderungen wie Warmwasser sofort, manueller Boost, Preis-Boost und
Pre-Dump behalten ihren Vorrang.
Anforderungsflackern ohne anderen Besitzer wird 45 Sekunden entprellt.
Das erreichte Ziel beendet den Auftrag nicht; die WP stoppt selbst.
Reservierungsbetrieb und andere Wärmepumpentypen behalten ihre Regeln.
Mindestlaufzeit und
Wiedereinschaltsperre bleiben wirksam. Der normale WW-Timer ist die
Rückkehrstellung. Erreicht sein Ziel mindestens das PV-WW-Ziel, übernimmt er
den Kanal mit einer Sollwertschreibung.

Bei `ww_circ_boost=1` übersteuert der Boost den normalen Zirkulationszeitplan
nur während frisch bestätigter Warmwasserbereitung mit laufendem Verdichter.
Die Einschaltung wartet 10 Sekunden auf einen stabilen Nachweis. Bei frisch
bestätigtem Ende gilt sofort wieder der normale Zeitplan. Fehlt lediglich eine
frische Rücklesung, bleibt die bereits eingeschaltete Boost-Zirkulation noch
höchstens 30 Sekunden bestehen. Wiederholte Leselücken verlängern diese Frist
nicht. Ein gehaltener Boost-Sollwert allein startet keine Zirkulation.

### Fehlende Leistungsmessung der Wärmepumpe

Im Messwertbetrieb steckt die tatsächliche WP-Leistung bei fehlender separater
WP-Messung bereits im gemessenen Hausverbrauch und in der E3DC-Bilanz. Es geht
nur die Aufteilung zwischen Haus und Wärmepumpe verloren. Ein alter WP-Wert
oder ein geschätzter Anteil aus dem Hausverbrauch wird nicht zusätzlich vom
Verbraucherbudget abgezogen.

Die Wallbox erhält den Rahmen aus der gemessenen Bilanz. Startfenster,
Hysteresen, Rampen sowie Netz- und Akkuwächter gelten weiterhin. Es gibt keine
Startreservierung für den PV-Boost. Der Storage Manager verteilt Leistung,
der Wallbox Manager entscheidet über Strom, Phasen und Stop.

Ohne gültige WP-Leistungsmessung wird kein neuer Boost gestartet. Ein bereits
gesendeter Boost kann bei frischen, gültigen Netz- und Akkuwerten bestehen
bleiben. Anhaltender Netzbezug oder Akkuentladung oberhalb des bestehenden
200-W-Defizitbands lässt den Defizittimer weiterlaufen. Nach
`wp_pv_boost_release_s` wird die Rücknahme angefordert; die bestehenden
Signalhalte- und Mindestlaufzeitregeln bestimmen weiterhin ihre Ausführung.
Fehlen auch gültige Bilanzdaten, bleibt die bestehende Schutzlogik wirksam.

Dieselbe Prioritätsregel gilt bei fehlender WP-Einzelmessung, solange Netz-
und Akkubilanz sowie die zurückgerechnete Wallboxleistung frisch und gültig
sind. Ein Sollstrom, Startangebot oder Altwert ersetzt keine gemessene
Wallboxleistung. Ist die Wärmepumpe bereits im Hausverbrauch enthalten, wird
für ihre Messlücke keine zusätzliche alte Verbraucherleistung vom Restbudget
abgezogen. Liegt ihre Messung außerhalb des Hausverbrauchs, bleibt die
erforderliche Rückhaltereserve erhalten.

Der letzte gültige WP-Leistungswert wird mit Quelle und ursprünglichem Alter
höchstens 300 Sekunden beziehungsweise bis zur kürzeren Defizitfrist angezeigt.
Er beeinflusst die Budgetverteilung nicht. Ein aus Hausverbrauch, bekanntem
Wallboxanteil und konfigurierter Grundlast gebildeter Näherungswert dient
ebenfalls ausschließlich der Diagnose. Unbekannte Messwerte bleiben `null`
mit Begründung. Reservierter Betrieb und Schutzpfade bleiben unverändert.

Der Luxtronik-Warmwasser-Timer wirkt wie ein eingebauter WP-Timer:
Bei aktiviertem Timer gilt im Zeitfenster `ww_normal`, außerhalb `ww_eco`.
Bei ausgeschaltetem Timer gilt ganztägig `ww_eco` als Voreinstellung.
Dieser Grund-Sollwert bleibt auch bei niedrigem SoC, Notstromreserve,
Nutzer-`Aus` und wirtschaftlichen Sperren erhalten. Geschrieben wird nur bei
Änderung oder abweichender gültiger Rücklesung.

#### Warmwasser bei negativem Börsenpreis (experimentell)

Die Auswahl „Warmwasser bei negativem Börsenpreis“ (`ww_negative_price_mode`, ab
Werk „Wie gewohnt“) steht im Config-Editor bei der Warmwasserzeit und gilt für
alle Wärmepumpen, die diese Warmwasserzeit nutzen.

- „Wärmepumpe wartet auf das Fenster“ (`1`): Liegt an einem Tag ein Fenster mit
  negativem Börsenpreis in der Warmwasserzeit, beginnt die Warmwasserzeit erst
  mit dem Fenster. Bis dahin gilt `ww_eco`, und der PV-Boost für Warmwasser
  wartet mit. Beginnt die Warmwasserzeit früh am Morgen, ist das Wasser an
  solchen Tagen auch morgens kühler.
- Ab dem Fensterbeginn gilt `ww_normal` wie gewohnt bis `wwbis`, auch wenn das
  Fenster nicht reicht. Ändert sich der Plan danach, springt der Beginn nicht
  zurück, auch nicht nach einem Neustart.
- Eine schon laufende Warmwasserladung und die Mindestlaufzeit bleiben erhalten.
  „Warmwasser sofort“ hat Vorrang. Heizung, Pre-Dump und Preis-Boost ändern sich
  nicht.
- Im Winter heizt der PV-Boost anderer Wärmepumpen als Luxtronik Heizung und
  Warmwasser mit einem gemeinsamen Signal; er wartet dann nicht.
- Lücken bis zu einer Stunde, in denen der Börsenpreis nicht negativ ist, zählen
  zum Fenster. Das gilt auch für den Heizstab mit „Nur bei negativem
  Börsenpreis“: Er schaltet dafür nicht aus und wieder ein.
- Ein Fenster zählt nur bei bekanntem negativem Börsenpreis und nur, wenn die
  Vergütung nach den Angaben unter „Netz & Tarif › Einspeisevergütung (EEG)“ für
  mindestens einen Teil der Anlage entfällt. Ohne Fenster, ohne Speicherplan der
  letzten 30 Minuten, bei ausgeschaltetem Software-Timer und bei ausgeschalteter
  Automatik gilt die eingestellte Warmwasserzeit.
- Das Fenster gibt weder Netzstrom noch Akkustrom frei.
- „Heizstab der Wärmepumpe heizt im Fenster“ (`2`, nur Luxtronik): Zusätzlich
  heizt im Fenster der Heizstab der Wärmepumpe, siehe `doc/Luxtronik.md`,
  Abschnitt „Heizstab bei negativem Börsenpreis“. Bei anderen Wärmepumpen wirkt
  die Auswahl wie `1`.

Welche Auswahl passt:

| Anlage | Auswahl |
|---|---|
| Vergütung entfällt für die ganze Anlage | „Heizstab der Wärmepumpe heizt im Fenster“ (nur Luxtronik): Er kostet im Fenster keine Vergütung und spart Verdichterläufe. |
| Vergütung entfällt nur für einen Teil | „Wärmepumpe wartet“ ist günstiger, weil der ältere Teil weiter vergütet wird. |
| Regel gilt noch nicht (kein intelligentes Messsystem oder erstes Kalenderjahr) | „Wie gewohnt“: Jede kWh wird voll vergütet; der Heizstab kostet entsprechend mehr. |
| Wärmepumpe ohne Luxtronik | Eigener schaltbarer Heizstab mit „Nur bei negativem Börsenpreis“. |

Auch während einer E3DC-Datenlücke folgt der Warmwasser-Grundwert dem
Timerfenster. Voraussetzung ist eine frische, gültige Rücklesung der
Wärmepumpe; ohne sie wird nichts geschrieben, und die Diagnose meldet
`ww_baseline_suppressed_reason=e3dc_live_gap`. Eine in der Lücke geschriebene
Grundstellung zeigt `ww_baseline_written_in_gap=true`. Ferien- und
Frostschutzmodus, Uhrprüfung, Takt- und Schreibschutz sowie Hardware- und
Wärmequellenschutz bleiben wirksam; kommt ein Wert nicht an, gelten die
normalen Wiederholungsabstände, Versuchsgrenzen und Alarme.

Ein PV-Boost setzt seinen höheren Sollwert darüber, solange seine
Voraussetzungen erfüllt sind. Entfällt eine Voraussetzung, auch bei
Nutzer-`Aus` oder erreichter Notstromreserve, wird ein in diesem Boost
nachweislich laufender Verdichter bis `wp_min_runtime_min` gehalten.
Danach gilt sofort der Grund-Sollwert der aktuellen Uhrzeit. Läuft der
Verdichter nicht, fehlt ein gültiger Laufbeleg oder ist die Mindestlaufzeit
bereits erfüllt, erfolgt die Rücknahme sofort. EVU-/Fremdsperren sind kein
Haltegrund. Hardware- und Hausanschlussschutz behalten Vorrang.
Die Wiedereinschaltsperre und die Regelung des Heizkanals bleiben bestehen.

Fallen die Angaben des Speicherreglers vollständig aus (weder Speicherbudget
noch Speicherzustand lesbar), ist auch der Stand der Notstromreserve unbekannt.
Ein in einem eigenen Warmwasser- oder PV-Auftrag nachweislich laufender
Verdichter wird dann zum Schutz des Verdichters bis zum Ende seiner
Warmwasser-, Signalhalte- und Mindestlaufzeit gehalten; neue Starts und
Sollwertanhebungen gibt es in dieser Lage nicht. Ein dadurch kurzzeitig
höherer Netzbezug wird bewusst in Kauf genommen.

Der an der Wärmepumpe gewählte Ferien-, Urlaubs- oder Frostschutzmodus hat
Vorrang. E3DC-Control startet darin keine neuen Boosts und schreibt keine
Timer- oder Eco-Grundstellung auf Kanäle ohne eigene Wirkung. Ein bereits
eigener Warmwasser-Boost wird auf den letzten gültig gelesenen Sollwert vor
dem Boostversand zurückgenommen. Dieser Wert wird mit dem Startauftrag
gesichert und bleibt auch nach einem Neustart des Energy Managers erhalten.
Ist er unbekannt, wird der gültige Wert `ww_eco` verwendet; fehlt auch dieser,
erfolgt keine Schreibung, und die Diagnose meldet das fehlende Rückkehrziel.
Läuft der Verdichter noch innerhalb von `wp_min_runtime_min`, bleibt der
eigene Boost bis zum Fristende bestehen; fehlende Statusdaten und harte
Schutzbedingungen erlauben keine Verlängerung. Entspricht eine frische
Rücklesung bereits dem Rückkehrziel, entfällt der Schreibbefehl. Nach dem
Verlassen des Modus gilt wieder die Warmwasser-Grundstellung. Die Diagnose
`heatpump_channel_dispatch` nennt `ww_baseline_suppressed_reason=wp_holiday_mode`
sowie `ww_boost_return_target_c` und `ww_boost_return_source`
(`pre_boost_readback`, `ww_eco_fallback` oder `none`).

Luxtronik, IDM, Stiebel/ISG, SG-Ready und Heizstab arbeiten nicht als
Nebenregler am Speicher vorbei. Sie erhalten Budget, Freigabe und
Mindestlaufzeiten aus dem Energy Manager beziehungsweise dem Storage Manager.
Der experimentelle SG-Ready-Ausgang über das Stiebel-ISG
(`stiebel_isg_sg_ready_write`, Standard aus) ist nur ein weiterer Ausgang
derselben Entscheidung: Er schreibt ausschließlich SG-Ready-Eingang 1 bei
Zustandswechseln und nimmt nur den selbst gesetzten Eingang zurück; Einzelheiten
stehen in `doc/Stiebel_Eltron_ISG.md`.

Fehlende E3DC-Livedaten sind keine Freigabe: Während einer Datenlücke startet
kein neuer Wärmepumpenauftrag, und kein Boost-Sollwert wird angehoben. Die feste
Warmwasser-Grundstellung folgt weiter dem Timerfenster (siehe oben). Ein bereits
laufender Luxtronik-Auftrag und ein laufender manueller Boost jeder anderen
Wärmepumpe (iDM, Dimplex, SG-Ready) werden erst nach einer begrenzten Frist
zurückgenommen, damit ein einzelner Aussetzer keinen Verdichter abbricht und
keine Wiedereinschaltsperre auslöst: Nutzeraufträge und der
budgetgebundene Timer-Aufträge anderer Wärmepumpen nach fünf Minuten,
automatische Aufträge aus freigegebenem
Budget nach 45 Sekunden. Der Nutzerauftrag selbst bleibt dabei bestehen.
Für den Luxtronik-WW-Grundwert und die Rücknahme seines PV-Boosts gelten die
oben beschriebenen Timer- und Mindestlaufzeitregeln. Für die übrigen
Aufträge wirken Nutzer-Aus, Hardware- und Quellenschutz sofort. Die unabhängige
Sicherheitsabschaltung (Ladestand unter `min_soc` minus 5 Prozentpunkte oder
30 Sekunden zusammenhängend frischer WP-Netzanteil (ohne frische WP-Einzelmessung: gesamter Netzbezug abzüglich 200 W) über 2.500 W; im Tariffenster für Tarifaufträge und
den Tarifstart über dem eingetragenen elektrischen Profilwert, mindestens 2.500 W) nimmt auch
einen laufenden manuellen Boost zurück. Die Netzgrenze wirkt sofort, der SoC-Teil erst nach der Mindestlaufzeit eines
laufenden Verdichters; der Auftrag bleibt bestehen. Im Notstrom- oder Inselbetrieb endet der Boost bei iDM, Dimplex und
SG-Ready sofort. Fällt der Ladestand unter `manual_boost_min_soc`, ist der Auftrag beendet; auch dann behält ein
laufender Verdichter bei jeder Wärmepumpe seine Mindestlaufzeit.

An der Notstromreserve gibt der Speicher keine Akkuentladung für die Wärmepumpe
frei. Nutzerbefehle wie „Warmwasser sofort“ und der manuelle Boost laufen dann
aus dem Netz, solange der eingestellte Mindest-Ladestand, die oben beschriebene
Sicherheitsabschaltung und der Hausanschluss es erlauben. Ohne frische
WP-Einzelmessung zählt die Sicherheitsabschaltung den gesamten Netzbezug;
weil der Akku an der Reserve nichts deckt, kann sie einen Nutzerbefehl dann
schon bei üblicher Hauslast nach 30 Sekunden beenden.
Ein PV-Auftrag endet an der Reserve; ein laufender Verdichter behält seine
Mindestlaufzeit.

Die Wiedereinschaltsperre (`wp_restart_block_min`) zählt ab dem gemessenen
Verdichterstillstand und gilt für alle Startwege, auch für den manuellen Boost
von iDM, Dimplex und SG-Ready und für den Warmwasser-Timer. An einem
SG-Ready-Kontakt (Stiebel-ISG, Shelly, Dimplex) schreibt der Warmwasser-Timer
nicht selbst; seine Nachfrage startet über den zentralen Startweg und endet
über die zentrale Rücknahme. Bei iDM schreibt er den Warmwasserkanal nur als
alleiniger Besitzer und erst nach Ablauf der Sperre; solange ein Preis-,
Pre-Dump-, PV- oder manueller Auftrag, eine Pause oder Warmwasser sofort
läuft, gehört der Aktor diesem Auftrag. „Warmwasser sofort“ startet an
SG-Ready-Kontakten und bei iDM ohne PV-Überschuss und unabhängig von der
Budgethöhe über den zentralen Startweg und endet über die zentrale Rücknahme,
frühestens nach dem Signalhalt von 10 Minuten. Wie der PV- und Preis-Boost
braucht der Start ein frisches Budget des Storage Managers; fehlt es, wartet
der Befehl (`storage_budget_stale`). Es gelten die Wiedereinschaltsperre und,
wie beim manuellen Boost, nach jeder Rücknahme mindestens zehn Minuten
beziehungsweise `wp_restart_block_min` bis zum nächsten Start. In einer
E3DC-Datenlücke und wenn das Speicher-Budget nicht mehr frisch ist, hält
der Manager das Signal höchstens fünf Minuten; im Notstrom- oder Inselbetrieb
startet und hält der Knopf nicht. An der Notstromreserve läuft er aus dem
Netz, solange Mindest-Ladestand, Sicherheitsabschaltung und Hausanschluss es
erlauben. Eine fremde
Sperre (von außen ausgeschalteter Pause-Kontakt, Dimplex „Rot“) überschreibt
er nicht. Nutzer-Aus, Hardware- und Quellenschutz und das erreichte Ziel
beenden den Befehl. Bei SG Ready bewirkt der Knopf den verstärkten Betrieb der
ganzen Anlage; das Warmwasser regelt der Wärmepumpenregler selbst. Nach einem
Neustart zählt die Wiedereinschaltsperre, bis wieder ein
Stillstand gemessen ist, ab dem spätesten bekannten Zeitpunkt aus Rücknahme und
gespeichertem Stillstand. Zusätzlich sperrt jede schutzbedingte Rücknahme ab
ihrem Zeitpunkt mindestens zehn Minuten beziehungsweise
`wp_restart_block_min`, bei der Luxtronik jede Rücknahme den betroffenen Kanal;
maßgeblich ist das spätere Ende. So flattert kein Kontakt, wenn eine
Schutzbedingung kurz auftritt und wieder verschwindet. Einzelheiten stehen in
`doc/Luxtronik.md`.

Der Storage Manager kann die echte elektrische Wärmepumpenleistung aus
`energy_decision_latest.json` übernehmen. Diese Leistung wird als `WP_Power`
geführt und aus dem Hausverbrauch bereinigt, wenn der Zähler sie dort bereits
enthält. Ob das der Fall ist, steuert `storage_home_wp_split` (siehe
Wallbox-Regelung, Schutzlogik).

### Tariffenster und Negativpreis-Netzboost

Tariffenster-Heizen ist eine eigene, standardmäßig ausgeschaltete Luxtronik-
Funktion. Im Schattenbetrieb entsteht nur Diagnose. Aktiv darf sie bei belegtem
Wärmerestbedarf und frischer Speicherfreigabe günstige Octopus-Heat-Zeiten nutzen.
Fehlt `heat_tariff_shift_windows`, gelten 02:00–06:00 und 12:00–16:00 als
Laufzeitstandard. Ausdrücklich leere oder ungültige Fenster sperren. Frühere
Negativpreisfenster werden nicht übernommen. Die normalen Komforttimer bleiben
Grundstellung; hohe Preise sperren sie nicht.

Das Wärmeziel `heat_price_boost_scope` gilt für Tarif- und Negativpreis-Boost:
nur WW, nur Heizung oder beides. Ungültige Werte sperren beide Pfade.
Im Tariffenster läuft immer nur ein Auftrag. Bei „beides“ heizt die Wärmepumpe ab
Fensterbeginn; kurz vor Fensterende wechselt der Auftrag auf Warmwasser, damit es
mit seiner erwarteten Dauer vor Fensterende fertig wird. `price_min_duration` ist
die Mindest-Angebotszeit für neue Heizaufträge im verbleibenden Fenster. Ein
laufender Boost endet dadurch nicht vorzeitig. `price_max_daily` begrenzt die
Tages-Auftragszeit der Heizaufträge; Warmwasser zählt nicht, und es zählen nur
Minuten mit laufendem Verdichter.

Der Negativpreis-Netzboost arbeitet ausschließlich mit aktueller expliziter
Negativpreisfreigabe. Er hat keine konfigurierbaren Zeitfenster und ignoriert
`heat_price_boost_windows`, erhält aber dessen gespeicherten Wert. Im Sommer
bietet er nur WW an, sofern das Wärmeziel WW erlaubt. Im Winter bietet er
WW und/oder Heizung im Rahmen des Wärmeziels an. Mindest-Angebotszeit und Tarif-
Tagesmaximum wirken hier nicht und bleiben beim Tarifwechsel gespeichert.

Für beide Funktionen startet HZ nur unter der mittleren Außentemperaturgrenze
`heat_grid_boost_max_outdoor_c` (Standard 10 °C, leer ohne Grenze). Ein laufendes
HZ-Angebot bleibt bis 1 K darüber freigegeben, um Flattern zu verhindern. Die
bestehende Heizgrenze bleibt zusätzlich wirksam. Fehlende oder ungültige
Mitteltemperatur sperrt HZ; Warmwasser bleibt ausgenommen. Der Installer fügt
weder diese Grenze noch die Fenster in bestehende Konfigurationen ein.

Der Akku-Halt nutzt ausschließlich frisch gemessene WP-Leistung im vorhandenen
AUTO-Vertrag. Die übrige Hauslast darf der Akku weiter versorgen, auch wenn die
WP 0 W misst. Verbraucher werden in Bilanz und Budget genau einmal gezählt.
Nutzer-Aus, Notstromreserve, Quellen- und Hausanschlussgrenzen bleiben vorrangig.
Der lesende Tagesexport `heat_tariff_diagnostics.php` liefert ausschließlich
freigegebene Diagnosefelder. Details stehen in [Luxtronik](Luxtronik.md).

### Wärmepumpe im Winter

E3DC-Control zeigt im Wärmediagnose-Export unter `wp_winter_night`, wie viele
belegte Verdichterläufe in der Nacht aus dem Netz versorgt werden, wenn der
Speicher am vorherigen Tag unter seiner Ladekurve liegt. Der Export steht
auch bei ausgeschaltetem Tariffenster-Heizen zur Verfügung. Die Nacht reicht
von Sonnenuntergang bis Sonnenaufgang und trägt das Datum ihres Morgens.

E3DC-Control zählt jeden bestätigten Verdichterstart in diesem Zeitraum
höchstens einmal. Netzbezug am Hausanschluss allein belegt die Versorgung der
Wärmepumpe noch nicht. Der Zähler verlangt eine zeitlich passende
Verdichtermessung, genügend gemessenen Netzbezug und eine Messung ohne
gleichzeitige PV-Erzeugung, Akkuentladung oder Fahrzeugrückspeisung. Eine
Anlage ohne frische Verdichter- und Leistungsmessung kann deshalb eine unklare
Nacht melden. Bei lückenhaften Daten zeigt der Export eine belegte Teilzahl
oder `null` mit Grund. Eine vollständige Null steht für eine Nacht ohne
belegpflichtigen Lauf oder einen Vortag mit vollständig beobachteter Kurve
ohne Unterschreitung. Archivtage zeigen die Diagnose in der Tagesstatistik,
soweit die Verlaufsmessungen des Vortags und der Nacht vorliegen.


## Preislogik

Der Marktpfad und der Negativpreis-Boost als sein Zusatz sind Opt-in-Pfade.
Unbekannte externe Dauerlasten werden nicht geraten. Wenn ein BEV, eine
Wärmepumpe oder ein anderer großer Verbraucher regelrelevant sein soll, muss
seine Leistung eingebunden oder geplant sein.

Die Außentemperaturgrenze betrifft ausschließlich HZ-Boost-Angebote.
Die Quell-Erholung mit abgesenktem Sollwert bleibt davon unberührt.

### Zeitbezug der Speicherprognose und Anzeige „Jetzt“

Der Plan beginnt an der vollen Stunde, bilanziert aber ausschließlich die
Zeit ab seiner Erzeugung. Vergangene Slots behalten den Live-SoC des
Planlaufs; der laufende Slot wird anteilig gerechnet. Start- und End-SoC
werden getrennt veröffentlicht und zeitrichtig dargestellt. Die
Ladeverteilung und die ergänzenden Speicherprojektionen verwenden denselben
Zeitbezug. Verbraucherenergie wird dabei jeweils einmal bilanziert.

Karte, Desktop-Kopfzeile, Mobilansicht und Diagramm lesen die aktuelle
Korridorlage und Regelart aus dem Zustand des Speicher-Managers. Die
Regelart beschreibt den finalen Ausgang: freie Regelung, Kurvenführung,
Vorab-Entladung, Direktvermarktung, Entladesperre, manuelle Vorgabe,
aktive Grenze, Preis- oder Reserve-Halt, Netzladen oder Notstrom-/Schutzfall.
Kurvenführung bezeichnet ausschließlich einen Zustand der Ladekurvenregelung;
andere Grenzen übernehmen die Bezeichnung ihres bestehenden Zustands. „E3DC regelt
frei“ erscheint nur bei freigegebenen EMS-Grenzen. Unterhalb des Bands
steht „Regelziel … (Unterkante)“ nur bei Kurvenführung; bei anderen
Regelarten bleibt die Unterkante eine Lageangabe. Fehlende Ausgangsnachweise
ergeben „Regelart unbekannt“, fehlende oder veraltete Korridordaten
„Kein Regelziel verfügbar“. Die Gültigkeit verwendet das Serveralter und
die seit dem Abruf verstrichene Dauer. Die Sollkurve bleibt separat sichtbar.


### Zwei Klimaanlagen messen

Optional einen zweiten Shelly-Zähler unter Klima eintragen: Anzeigenamen,
Adresse, Zählertyp und Phase beziehungsweise Kanal festlegen
(`climate_meter2_name`, `climate_meter2_ip`, `climate_meter2_type`,
`climate_meter2_phase`). Die Adresse leer oder auf `0.0.0.0` lassen, um nur den
bisherigen Zähler zu verwenden. Die Aktivierung bleibt an Klima-Messung und
Zähler 1 gebunden. Für einen EM Mini Gen4 wird immer `em1:0` gelesen; beim
Shelly EM Gen1 Kanal 0, Kanal 1 oder Summe wählen. Bei derselben Adresse
überlappende Messkanäle vermeiden; der Validator weist beratend darauf hin.

Die Klima-Seite holt neue Werte alle 5 Sekunden von selbst; bei ungespeicherten
Einstellungen wartet sie damit. Infozeichen erklären die einzelnen Angaben.

Dashboard, mobile Ansicht und Klima-Seite zeigen die Gesamtleistung „Klima“
und die Messwerte beider Anlagen mit ihren Namen. Leistung und Energie werden
getrennt geprüft. Bei einem fehlenden oder veralteten Leistungswert ist die
Summe unbekannt; der andere Zähler bleibt sichtbar. Der Hausanteil enthält dann
Klima („Haus inkl. Klima“), die Aufteilung ist unvollständig. Klimaleistung
steckt bereits im gemessenen Hausverbrauch und wird im Regelungsbudget nicht
erneut abgezogen. Für die getrennte Anzeige wird die gültige Summe einmal aus
dem Hauswert herausgelöst.

Nur messen: Der zweite Zähler erhält keine Steuerfunktion. Der
Toshiba-Status zeigt als Leistung weiterhin ausschließlich Zähler 1, auch beim
Ausfall des zweiten Zählers. Die Klimasteuerung braucht keinen Zähler.
Elektrische Details und die Frequenz bleiben je Messpunkt;
eine Frequenz-Ersatzquelle stammt weiterhin allein von Zähler 1.

Tagesenergie pro Messpunkt aus dessen Dauerzähler ab dem ersten gültigen Stand
des Tages bestimmen, dann summieren. Bestehende Tagesbasen bleiben erhalten.
Bei Neustart, Deaktivieren und erneutem Aktivieren am selben Tag bleibt die
Basis desselben Messziels erhalten; der Dauerzähler erfasst auch den Verbrauch
während der Unterbrechung. Ein neues Messziel oder ein zurückgesetzter Zähler
beginnt mit einer neuen Basis, ebenso der erste gültige Wert nach Mitternacht.
Alte Dauerzählerstände niemals als heutigen Verbrauch übernehmen. Fehlende
Energie bei gültiger Leistung als unbekannt anzeigen. Beim Entfernen von
Zähler 2 wieder ausschließlich Zähler 1 anzeigen.

Die Live-Historie speichert neue Zeilen zusätzlich mit der Aufteilung je
Anlage und ihrer Gültigkeit; die Klima-Verlaufansicht zeigt beide Anlagen als
eigene Kurven. Alte Zeilen behalten ihren bisherigen Gesamtwert und bleiben
unverändert. Die Statistikdatenbank speichert neue Tagesaufteilungen je
Zähleridentität mit dem damaligen Anzeigenamen und Qualitätsgrund. Monate und
Jahre werden daraus gebildet; die Langzeitansicht zeigt bei eingerichtetem
zweiten Zähler zusätzliche Zeilen je Anlage. Der Gesamtverbrauch bleibt für
Hausbilanz und Kosten maßgeblich. Telegram und Kostenansicht führen weiterhin
nur die Summe.

Nach Mitternacht ergänzt das Archiv die Einzelaufteilung aller noch offenen
Messtage in zeitlicher Reihenfolge. Die bestehenden Haus-, Kosten- und
Summenwerte werden dabei nicht neu berechnet. Nur ein gültiger Zählerstand aus
den letzten zwei Minuten vor Tagesende bestätigt den endgültigen Abschluss.
Unvollständige Tage bleiben für verspätet gespeicherte Messungen offen; ihre
bestätigte Teilenergie wird dabei nicht verringert. Nach Ablauf der
JSONL-Aufbewahrung von 90 Tagen werden sie als unvollständig verriegelt.
Vollständige Tage bleiben unverändert. Fehlende Einzelenergie bleibt unbekannt. Neue Messzeilen speichern einen eindeutigen Zeitanker für die
Zeitumstellung. Das Entfernen aller Zähler wird als Konfigurationsunterbrechung
festgehalten; eine Wiederaktivierung macht diesen Tag nicht vollständig.

Ein umbenannter Zähler behält seine Identität; abgeschlossene Tage behalten
ihren gespeicherten Namen. Ein anderer Messkanal oder eine andere Zähleradresse
beginnt eine neue Reihe. Angebrochene Messtage zeigen die gemessene Teilmenge
mit Kennzeichnung. Ein Zählerreset oder Entfernen und Wiederaktivieren während
eines Tages macht dessen Einzelenergie unbekannt; sie wird nicht aus der Summe
rekonstruiert. Historische Zeiträume ohne Einzelmessungen bleiben unbekannt,
insbesondere die zweite Anlage vor ihrer Einrichtung. Die JSONL-Aufbewahrung
bleibt auf 90 Tage begrenzt; dauerhafte Monate benötigen diese Dateien nicht.


### Klimasteuerung mit Toshiba (experimentell)

**Ab Werk aus. Geschaltet wird nur, wenn „Klimasteuerung“ auf „Steuern“ und das
Innengerät auf „Automatik“ steht.** Mit „Nur anzeigen“ liest E3DC-Control den
Toshiba-Status und zeigt je Innengerät, was die Automatik tun würde. Ein Update
stellt nie auf „Steuern“ um. Über Standard oder Rückbau wird spätestens am
31.12.2027 entschieden.

**Regel:** Ist der Raum ein Grad zu kalt oder zu warm, bleibt nach der
Hausversorgung eigener Strom übrig und versorgt sich das Haus gerade
überwiegend selbst (oder ist, falls erlaubt, das günstige Fenster offen), läuft
das Gerät; sonst ist es aus.

**Einschalten:** Im Config-Editor unter „Peripherie › Verbraucher › Klimaanlage“ zuerst
„Klimaanlage als gemessener Zusatzverbraucher“ auf „aktiv“ stellen; erst dann
erscheinen die weiteren Felder. Danach den Schalter „Toshiba Status und Klimasteuerung (experimentell)“ einschalten, „Cloud“
auf „Ein“ stellen und Toshiba Benutzer und Toshiba Passwort eintragen. Alle
drei sind ab Werk aus; ohne sie liest und schaltet E3DC-Control nichts. Nach
dem Speichern den Einrichtungsplan der Installationszentrale ausführen.

**Raumtemperatur:** E3DC-Control verwendet den Fühler im Innengerät. Ein
ausgeschaltetes Innengerät kann deutlich zu warme Werte melden, besonders wenn ein
anderes Innengerät am selben Außengerät heizt. Die Automatik schaltet die Heizung
dort dann später ein, als es der Raum bräuchte.

Weitere Einstellungen an derselben Stelle:

| Einstellung | Vorgabe | Schlüssel |
|---|---|---|
| Klimasteuerung: Aus / Nur anzeigen / Steuern | Aus | `climate_control_mode` (`off`, `preview`, `switch`) |
| Stromquelle: Autark / Autark, im günstigen Fenster auch Netz | Autark | `climate_power_source` (`own`, `tariff`) |

Einstellungen je Innengerät auf der Klima-Seite unter „Einstellungen“:

| Einstellung | Vorgabe |
|---|---|
| Heizen bis | 21 °C, möglich 18 bis 25 °C |
| Kühlen bis | 24 °C, möglich 18 bis 26 °C, unabhängig von „Heizen bis“ |
| Ruhezeit von / bis | 22:00 / 06:00, jeden Tag gleich, auch über Mitternacht |
| In der Ruhezeit: Aus / Leise und Eco / Wie am Tag | Leise und Eco |
| Außengerät: keine Angabe / 1 / 2 / 3 | keine Angabe |

Gespeicherte Werte gelten ab sofort. Eine am Gerät gewählte Temperatur ersetzen
sie im laufenden Betrieb nur, wenn dabei „Heizen bis“ oder „Kühlen bis“ geändert
wird. Speichern ist kein Klick auf „Automatik“. Die
früheren hausweiten Felder für Temperaturen, Nacht und Außengeräte entfallen;
ihre Werte wirken nicht mehr.

„Automatik“ oder „Beobachten“ wird je Innengerät auf der Klima-Seite gewählt,
Vorgabe ist „Beobachten“: E3DC-Control schaltet dort nichts von selbst, nur auf einen
Klick im Bedienfenster. Eine Wahl aus der reinen Anzeige schaltet nach dem Umstellen
auf „Steuern“ nichts; dafür ist ein neuer Klick auf „Automatik“ nötig. Die
früheren Werte `schedule` und `control` gelten als „Nur anzeigen“.

**Bedienung von Hand:** Steht die Klimasteuerung auf „Steuern“, öffnet ein Klick auf
den Namen eines Innengeräts das Bedienfenster mit Ein und Aus, Temperatur von 18 bis
26 °C, Heizen oder Kühlen, Lüfter, Laufzeit und bei Geräten mit dieser Funktion dem
Zusatz Eco oder „Hohe Leistung“.

- Läuft das Gerät, sendet E3DC-Control Änderungen rund drei Sekunden nach der letzten
  Eingabe zusammen in einem Befehl; Schließen sendet sofort. Ist es aus, lässt sich in
  Ruhe einstellen, gesendet wird erst mit „Einschalten“.
- Jede Eingabe geht höchstens einmal hinaus. Das Fenster zeigt, ob sie gesendet und vom
  Gerät bestätigt ist; die Bestätigung dauert meist ein bis zwei Minuten. Ist Toshiba
  länger als elf Minuten nicht verbunden, verfällt die Eingabe.
- Unter „Läuft“ schaltet E3DC-Control das Gerät nach 1, 2, 4 oder 8 Stunden aus. War
  Toshiba zu dieser Zeit nicht verbunden, holt es das bis zu vier Stunden lang nach.
- Bei „Automatik“ gelten Temperatur, Betriebsart und Lüfter bis zu ihrem nächsten
  Einschalten. Eine Laufzeit gibt es dort für ein von Hand eingeschaltetes Gerät: Übernimmt
  die Automatik es nicht vorher, schaltet E3DC-Control es danach aus. Die Automatik bleibt
  gewählt und schaltet frühestens nach 60 Minuten wieder ein. Läuft das Gerät schon mit der
  Automatik, gibt es keine Laufzeit. „Ausschalten“ beendet die Automatik.
- Meldet der E3DC Notstrombetrieb, schaltet E3DC-Control auch von Hand nichts ein. Nach einem
  abgewiesenen Schaltbefehl ist auch das Einschalten von Hand 24 Stunden gesperrt.

**Registrierung im Toshiba-Konto:** Zum Schalten registriert sich E3DC-Control
beim ersten Befehl als weiteres Gerät im Toshiba-Konto, mit einer eigenen
zufälligen Kennung. Unter dem Namen „E3DC-Control“ und mit dieser Kennung meldet es
sich auch zum Lesen an; ohne Kennung weist Toshiba die Anmeldung ab. Für die Registrierung gibt es genau einen Versuch. Der Geräteplatz bleibt
belegt, und die Toshiba-App kann danach eine neue Anmeldung verlangen; deshalb
dort nachsehen. Nach einem Dienstneustart gilt dieselbe Kennung weiter. Scheitert
der Versuch, schaltet E3DC-Control nichts; ein neuer ist möglich, nachdem
„Klimasteuerung“ zwei Minuten auf „Nur anzeigen“ stand. Die Kennung liegt in
`/var/www/html/data/climate_device.json`, nur für den Dienst lesbar. Anmeldung
und Zugangsschlüssel stehen nur im Arbeitsspeicher. Dasselbe Toshiba-Konto darf
nur eine E3DC-Control-Installation auf „Steuern“ haben.

**Senden:** Vor jedem Befehl außer „Aus“ liest E3DC-Control den Gerätezustand noch
einmal. Hat sich Ein/Aus, Betriebsart oder Solltemperatur gerade geändert, reinigt
sich das Gerät oder hält es 8 °C, geht nichts hinaus. Außerhalb von 18 bis 26 °C
wird nichts gesendet, „Heizen“ nur an Geräte, die heizen können, und Eco nur an
Modelle, die es kennen. Ein nicht gesendetes Einschalten wird frühestens nach 60
Minuten neu entschieden. Fehlt das Programmpaket `paho-mqtt`, nennt die
Klima-Seite das; es kommt mit dem Systemupdate.

**Eigener Strom übrig** ist der niedrigste geplante Akkustand der nächsten
24 Stunden, abzüglich der Notstromreserve. Wird der Akku laut Plan bis zum Morgen
leer, startet abends also nichts aus dem Akku; im günstigen Fenster läuft die
Klimaanlage mit der zweiten Stromquelle weiter. Steht die Notstrom-Vorhaltung auf „Halten“, zählt höchstens, was
der Akku bis zu ihrem Boden gerade noch abgeben darf; ist diese Angabe unbekannt
oder älter als 5 Minuten, beginnt nichts aus eigenem Strom. Der Speicherplan enthält Haus und Wärmepumpe. Die Klimaanlage
steckt ohne eigenen Zähler im Hausverbrauch; mit Zähler steht sie nur bei
eingeschalteter Klima-Prognose (`climate_forecast_enable`) im Plan, sonst zeigt
sich ihr Verbrauch im gemessenen Akkustand und im nächsten Speicherplan. Die
Klimaleistung wird nicht noch einmal abgezogen. Ein Start braucht mindestens 2 kWh,
unter 0,5 kWh endet der Betrieb. Fehlt der Plan, hat er Lücken oder ist er älter
als 30 Minuten, ist der Wert unbekannt und es beginnt nichts aus eigenem Strom.

**Netzanteil des Hauses:** Haus, Wärmepumpe und Klimaanlage gelten als ein
Verbraucher, das Auto zählt getrennt. E3DC-Control bildet je Minute zwei Werte
und mittelt sie über 15 Minuten:

- Netzrest = Netzbezug − Ladeleistung aller Wallboxen
- Verbrauch ohne Auto = Netzbezug + PV gesamt − Akkuladung − Ladeleistung aller Wallboxen

Ein Start braucht einen Netzrest von höchstens 25 % des Verbrauchs, über 50 %
endet der Betrieb nach der Mindestlaufzeit. Warum der Akku gerade nicht liefert,
spielt keine Rolle. Lädt das Auto aus dem Netz, während der Akku das Haus
versorgt, läuft die Klimaanlage; hält der Akku und bezieht auch das Haus aus dem
Netz, bleibt sie aus. Jede Wallbox wird genau einmal abgezogen, die
E3DC-Wallbox wie eine externe. Die Klima-Seite zeigt den Wert als „Haus aus dem
Netz, ohne Auto“ und höchstens 100 %; lädt zusätzlich der Akku mit Netzstrom, steht
das darunter.

Das Mittel braucht mindestens 10 Messungen, es steht also etwa 10 Minuten nach dem Start
des Klimadienstes fest. Bis dahin beginnt nichts aus eigenem Strom, ein laufendes
Gerät läuft weiter. Bleibt das Mittel 15 Minuten lang unbekannt, endet der
Betrieb. Eine Messung zählt nur mit frischen, gültigen Werten für Netz, PV, Akku
und E3DC-Wallbox. Fehlt die Ladeleistung einer externen Wallbox mit
angestecktem Auto, zählt sie nicht; ohne Auto bleibt die Wallbox Teil des
Verbrauchs.

**Günstiges Fenster:** Im offenen Fenster zählt der Netzanteil nicht. Es gelten die Zeitfenster der Wärmepumpe
(`heat_tariff_shift_windows`) und nur der Tarif Octopus Heat. Ein Start im
Fenster braucht mindestens 60 Minuten Restzeit. Auch dort entscheidet der E3DC,
ob der Strom aus PV, Akku oder Netz kommt. Sind Tarif, Preise oder Zeitfenster
ungültig, gilt „Autark“.

Je Innengerät gilt der oberste zutreffende Rang:

| Rang | Lage | Auftrag |
|---|---|---|
| 1 | „Beobachten“, oder keine frische Meldung von Toshiba | keiner |
| 2 | Notstrombetrieb | Aus, sofort |
| 3 | letztes Ein- oder Ausschalten vor weniger als 60 Minuten | unverändert |
| 4 | Ruhezeit „Aus“, kein Strom frei, Haus überwiegend aus dem Netz oder keine gültigen E3DC-Werte | Aus |
| 5 | Raum ein Grad über „Heizen bis“ oder ein Grad unter „Kühlen bis“ | Aus |
| 6 | Richtung Heizen, Raum mindestens ein Grad unter „Heizen bis“, Strom frei, noch 60 Minuten bis zu einer Ruhezeit „Aus“ | Heizen |
| 7 | wie Rang 6, aber Richtung Kühlen, Raum mindestens ein Grad über „Kühlen bis“ und keine Heizzeit | Kühlen |
| 8 | sonst | unverändert |

- Die Automatik schaltet nur ab, was sie selbst eingeschaltet oder mit dem Klick
  auf „Automatik“ übernommen hat.
- Temperatur, Betriebsart und Lüfter lassen sich im laufenden Betrieb am Gerät oder
  in der Toshiba-App ändern. Das gilt bis zum nächsten Einschalten durch die
  Automatik, auch über einen Neustart; dann gelten wieder die Einstellungen der
  Klima-Seite. Ein- und Ausschalten bleibt bei der Automatik.
- Nach jedem Ausschalten von Hand steht das Innengerät auf
  „Beobachten“, bis auf der Klima-Seite wieder „Automatik“ gewählt wird.
- Schaltet jemand das Gerät ein, während die Automatik es auslässt, läuft es mit
  den Werten vom Gerät, bis die Automatik selbst einschalten würde. Dann übernimmt
  sie es ohne Aus und Ein mit ihren Einstellungen. Bis dahin schaltet sie es nicht
  aus, auch nicht im Notstrombetrieb: Dort verbraucht es weiter Akku, die
  Klima-Seite weist darauf hin. Eine Gegenrichtung, etwa Heizen von Hand und Kühlbedarf, löst
  keine Übernahme aus.
- Der Klick auf „Automatik“ übernimmt ein laufendes Gerät sofort: Es gelten die
  Einstellungen der Klima-Seite, und die 60 Minuten zählen ab dem Klick. Läuft es
  entgegen der Richtung, stellt der Klick es um. Steht die Richtung noch nicht fest
  oder ist sie gerade gesperrt, läuft es wie von Hand eingeschaltet weiter. Neustart
  oder Rückkehr der Toshiba-Meldungen allein übernehmen kein laufendes Gerät.
- „Ausschalten“ auf der Klima-Seite schaltet ohne Mindestlaufzeit aus; danach gilt
  „Beobachten“. Die Taste gibt es nur mit „Steuern“.
- **Richtung:** Die mittlere Außentemperatur des Kalendertags entscheidet fürs ganze
  Haus. Unter 15 °C heizt die Automatik nur, über 18 °C kühlt sie nur, von 15 bis
  18 °C bleibt die letzte Richtung; sie übersteht einen Neustart. „Heizen bis“ und
  „Kühlen bis“ dürfen deshalb gleich sein oder sich überschneiden, zum Beispiel
  Heizen bis 25 und Kühlen bis 23 °C. Die Werte kommen aus der stündlichen
  Wettervorhersage von Open-Meteo, die E3DC-Control schon für PV- und
  Verbrauchsprognose abruft (`openmeteo`, ab Werk ein). Fehlt sie, ist sie älter als
  24 Stunden oder für den Tag unvollständig, bleibt die letzte Richtung. Gibt es noch
  keine, beginnt nichts, und die Klima-Seite nennt den Grund.
- Ein Richtungswechsel beendet keinen Lauf: Das Gerät endet nach den Rängen 2 bis 5,
  erst der nächste Start folgt der neuen Richtung. Von Hand ist jede Betriebsart
  jederzeit möglich.
- In der Heizzeit der Wärmepumpe beginnt kein Kühlen, auch nicht, wenn diese
  Angabe fehlt oder älter als 15 Minuten ist. Ohne Wärmepumpe entfällt das.
- Läuft am selben Außengerät die Gegenrichtung, beginnt nichts. Innengeräte ohne
  Angabe zum Außengerät gelten als zusammengehörig.
- „Leise und Eco“ stellt zu Beginn der Ruhezeit einmal leisen Lüfter und Eco ein,
  an ihrem Ende gelten wieder die gemerkten Werte. Ist das Gerät aus, geht die
  Einstellung mit dem nächsten Einschalten mit. Es zählt die Ortszeit.
- Ein Wochenplan oder Timer der Toshiba-App wirkt wie eine Bedienung von Hand;
  Zeitpläne dort ausschalten.
- Nach jedem Befehl liest E3DC-Control den Zustand nach ein und bei Bedarf nach
  zwei Minuten. Ein Aus wird höchstens zweimal wiederholt. Ein Einschalten wird
  nicht wiederholt: Bleibt es zehn Minuten unbestätigt, gilt „Beobachten“, denn das
  Gerät kann auch gleich danach von Hand ausgeschaltet worden sein. Es kann aber auch
  laufen; die Klima-Seite bittet dann, am Gerät nachzusehen.

**Abschalten der Klimasteuerung:** Steht „Klimasteuerung“ auf „Aus“ oder „Nur
anzeigen“, ist „Cloud“ (in der Installationszentrale
„Toshiba Cloud lesen“) aus oder der Klimadienst in der
Konfiguration abgeschaltet, schaltet E3DC-Control ein selbst eingeschaltetes
oder übernommenes Gerät aus und liest den Toshiba-Status bis zur Bestätigung
weiter. Bleibt sie aus, steht der Hinweis auf der Klima-Seite. Von Hand
eingeschaltete Geräte bleiben an. Wird der Dienst dagegen angehalten oder der
Container beendet, bevor das Aus bestätigt ist, läuft das Gerät weiter.

**Ausfall der Toshiba-Cloud:** Ein laufendes Gerät läuft mit seinem letzten
Auftrag weiter, auch bei leerem Akku und im Notstrombetrieb. E3DC-Control kann es
dann nicht ausschalten; das geht nur am Gerät oder in der Toshiba-App. Die
Klima-Seite weist darauf hin. Sobald Toshiba wieder antwortet, folgt ein fälliges
Aus, sofern das Gerät inzwischen nicht von Hand bedient wurde.

E3DC-Control liest den Toshiba-Status alle fünf Minuten, nach einem Befehl und
nach einem Klick auf „Automatik“ früher. Ohne Verbindung wartet ein Klick auf den
nächsten regulären Abruf.

**Sofortige Rückmeldung:** Steht die Klimasteuerung auf „Steuern“ und ist E3DC-Control
im Toshiba-Konto registriert, hält der Klimadienst eine Verbindung zum Nachrichtendienst
von Toshiba. Wird ein Innengerät mit der Fernbedienung oder in der Toshiba-App ein- oder
ausgeschaltet oder werden Betriebsart, Temperatur oder Lüfter geändert, liest
E3DC-Control den Status gleich statt erst beim nächsten Abruf. Die Meldung selbst
schaltet nichts. Während ein eigener Befehl auf seine Bestätigung wartet, bleibt es beim
Abruf je Minute. Fehlt die Verbindung, gilt weiter der Abruf alle fünf Minuten; ein neuer
Verbindungsversuch folgt frühestens nach fünf Minuten, nach einer Abweisung oder ohne
gültigen Zugang nach einer Stunde. Das Schalten sperrt eine solche Abweisung nicht.
Solange Toshiba das Schalten gesperrt hat, baut E3DC-Control keine neue Verbindung auf.

Schon einmal gelesene Innengeräte bleiben dann auf der
Klima-Seite mit dem Hinweis „Zurzeit nicht verbunden“, auch nach einem Dienststart;
Wahl und Einstellungen lassen sich speichern. Ist die letzte Meldung älter als elf
Minuten, sind Raumtemperatur und Betrieb unbekannt. Geschaltet wird erst, wenn der
Status wieder gelesen wurde. Ein einzelnes HTTP 403 beim
Lesen gilt als gewöhnlicher Lesefehler: Der nächste Abruf nach fünf Minuten versucht es
mit derselben Anmeldung noch einmal. Beim zweiten in Folge verwirft E3DC-Control die
Anmeldung und meldet sich nach einer Stunde neu an. Bei HTTP 429 folgt der nächste
Versuch erst nach einer Stunde, die Anmeldung bleibt erhalten. Nennt Toshiba eine
längere Wartezeit, gilt diese. Sobald die Anmeldung
gilt und der Status wieder gelesen wird, darf E3DC-Control wieder schalten. Lehnt
Toshiba dagegen einen Schaltbefehl oder die Registrierung ab, schaltet es 24 Stunden
lang nichts ein; ausschalten darf es, sobald der Status wieder gelesen wird. Lehnt Toshiba die Anmeldung ab
(HTTP 401), folgt der nächste Versuch ebenfalls nach einer Stunde, mit geänderten
Zugangsdaten oder nach einem Neustart des Klimadienstes sofort; die Klima-Seite nennt das.
Die Anmeldung bleibt über einen Neustart des Klimadienstes erhalten. Sie liegt dafür ohne
Passwort in `/run/e3dc-control/climate/`, also nur im Arbeitsspeicher und nur für den
Dienst lesbar; ein Rechnerneustart, andere Zugangsdaten, das Abschalten oder ein zweites
HTTP 403 in Folge löschen sie. In Docker meldet sich E3DC-Control nach einem Containerneustart neu an.
Fehlertexte von Toshiba erscheinen weder dort noch im Diagnosepaket, nur die
angefragte Adresse und der Zahlencode.
Die Merker der Automatik liegen in `/var/www/html/data/climate_state.json`, die
Auswahl und Einstellungen von der Klima-Seite in `/var/www/html/data/climate_choice.json`; beide
werden nur bei einem Wechsel geschrieben.


### Ausfall einer externen Wallbox

Fehlt die gültige Wallboxmessung (Frischegrenze 10 Sekunden ab der Messzeit), regelt der
Speicher wie ohne diese Wallbox: ohne Wallbox-Entladedeckel, Budgetreservierung
oder Übernahme alter Lade-Latches. Der gemessene Hausverbrauch enthält die
externe Wallbox weiterhin vollständig und wird nicht nochmals abgezogen.
Andere gültige Wallboxen und alle übrigen Schutzgrenzen bleiben wirksam.
Bei gültiger Rückkehr beginnt die normale Wallbox-Logik mit der aktuellen
Messung. Ausgefallene Ladepunkte erhalten keine gewöhnlichen Steuerbefehle. Schutzbefehle
für Nutzer-Aus, Hausanschluss-Überlast, Notstrom und das Ladefensterende bleiben
bei antwortendem Schreibkanal wirksam und ausdrücklich als Schutz gekennzeichnet.
Als Störung gilt eine Wallboxmessung erst über 110 % des Höchststroms von 32 A,
also über 35,2 A bzw. 9 152 W je Phase; darunter geht sie unverändert in Rahmen
und Budget ein.
E3DC-Control wendet diese Messgrenze auch auf die nativen
E3DC-Ladepunkte an. Es bildet die native Einzelmessung aus den vollständigen
Kanälen einer Antwort; fehlende Kanäle werden nicht als Null gemessen.
Auch bei Not-Aus belegt nur eine Leistungsmessung die gemeldete Ladeleistung;
ein aktueller Ladezustand reicht dafür nicht aus.

Kachel, Dashboard-Kopf und Wallbox-Seite nennen je Ladepunkt in einem Satz, warum
das Auto lädt oder nicht, zum Beispiel „Wartet auf Sonne: 0,9 kW frei, 1,4 kW
nötig“ oder „Strom zu teuer: jetzt 28 ct, Grenze 20 ct“, und wenn nötig, was zu
tun ist. Der Satz folgt dem Grund, nach dem die Regelung gerade entscheidet, und
ändert an der Regelung nichts. Eine Uhrzeit erscheint nur, wenn sie im Ladeplan
steht. Der technische Grund bleibt in der Diagnose.

Dashboard-Badge und Wallbox-Kachel kennzeichnen die Wallboxmessung spätestens
zehn Sekunden nach ihrer Originalzeit als unbekannt und warnen bis zur Rückkehr
gültiger Daten.
Den Hinweis, dass der Speicher eine Wallbox mit Datenausfall herausrechnet, liefert
der Regler, der den Speicher führt; führt die neue Speicherregelung, stammt er aus
ihrer eigenen Erfassung. Ist diese Erfassung gestört, fehlt der Hinweis.
Ohne angeschlossenes Fahrzeug, im Modus „Beobachten“ und während „Akku bis
Abfahrt“ fragt E3DC-Control die Wallbox im Ruhetakt mit höchstens vier Sekunden
Pause ab; eine gültige Messung läuft deshalb zwischen zwei Abfragen nicht ab,
auch nicht im Dashboard.
Bei reduzierter Bewegung bleibt die Hervorhebung ohne Animation sichtbar.
Externe Lasten können im Config-Editor unter **Peripherie › Verbraucher › Zusammenspiel und geplante Lasten →
Geplante Lastfenster** (früher „Tarif & Strompreise“) abgesichert werden. Fehlt die Messung einer externen Wallbox,
zählt das Lastfenster deren Leistung zum Hausverbrauch und greift wie ohne
Wallbox.

### Wallbox-Regelkern

Jeder konfigurierte, nicht deaktivierte Ladepunkt verwendet denselben
Regelkern. Die Betriebsart bleibt je Ladepunkt eingestellt; eine zusätzliche
Reglerauswahl gibt es nicht. Der Rückweg nach einem Update ist das Backup.

Der Speicher veröffentlicht das absolute Gruppenbudget in zwei Teilen:
`budget_pv_w` aus PV nach festen Lasten und seinem eigenen Ladeanspruch sowie
`budget_battery_w` als Rest von `budget_w`. Laufende Akkuladung und die eigene
Wallboxleistung werden davon nicht erneut abgezogen. Externe Wallboxen stecken
im Hauswert, native E3DC-Wallboxen haben einen eigenen Messpunkt.

Die Hausbasis der Speicherregelung (Abzug externer Wallboxen, Rückfall bei
unbekanntem Typ oder ungültiger Messung) beschreibt
`doc/Speicher_Ladesteuerung_Ablauf.md`, Abschnitt „4. Verbraucherbudget“.

Je Ladepunkt und Zyklus gilt eine Anteilsquelle: Netz bei ausdrücklicher
Netzfreigabe; Akku in „PV + Akku bis Untergrenze“, außerhalb des Netzfensters
in „Sofort bis Preislimit“ und im Abfahrtsfenster in „Akku bis Abfahrt“, jeweils
mit gültigem SoC, offener Untergrenze und Speicherautorisierung; sonst PV.
Führt die neue Speicherregelung, ist die Anteilsquelle von „Sofort bis
Preislimit“ außerhalb des Netzfensters PV, außer im Pre-Dump (Akkurecht je Box,
Abschnitt Akkustützung nach Korridorlage, Punkt 9).
Netzboxen erhalten ihren zulässigen Höchststrom ohne Verbrauch des
Speicherbudgets. Die frisch gemessene Netzboxleistung wird genau einmal vom Gesamtbudget
abgezogen. Bei unbekannter oder mehr als 15 Sekunden alter Netzboxmessung
erhalten Akkuboxen höchstens den PV-Teil. Der PV-Rahmen bleibt unverändert.
Akkuboxen teilen zuerst das so bereinigte Gesamtbudget; PV-Boxen bekommen
den PV-Rest nach diesen Anteilen. Innerhalb einer Quelle gilt die eingestellte
Verteilpriorität. Reicht der Anteil nur für eine bereits ladende Box, behält
die Vorrangbox, sonst die länger ladende Sitzung ihren Anteil. Ein Rest unter
der Mindestleistung geht an den nächsten geeigneten Ladepunkt.

Der elektrische Zuteiler prüft danach Geräte- und Fahrzeuggrenzen,
Phasenlage und Hausanschluss je Phase. Im 10-Sekunden-Takt folgt der Strom
direkt dem Anteil, abwärts auf das Geräteraster gerundet. Ein Totband von 1 A
verhindert Änderungen bei kleinen Budgetschwankungen; es gibt keine
Anhebungstreppe und keine zusätzliche Bestätigungszeit.

Ein PV- oder Akkustart braucht 60 Sekunden ausreichenden Anteil; führt die neue Speicherregelung (experimentell), braucht ein Start aus Sonne mindestens das 1,1-Fache der Mindestladeleistung (liegt der Höchststrom der Wallbox darunter, genügt ihre Höchstleistung). Eine freigegebene Netzquelle startet ohne diese Wartezeit. Kurze Unterdeckung führt
zum Mindeststrom, solange Stützung autorisiert ist: bei „PV-Kurve ruhig“
unter dem Korridor nur aus dem Wolken-Kontingent, bei „Grundladung stabil“ nur solange die bestehende
Grundladungsbedingung gilt, bei Akkubetriebsarten nur oberhalb der Untergrenze.
Haltestützung erlaubt keinen Start aus fehlender Quelle. Nach drei Minuten
Unterdeckung und mindestens fünf Minuten Ladung endet die Sitzung regulär;
danach benötigt ein neuer PV- oder Akkustart erneut 60 Sekunden ausreichenden Anteil. Diese Unterdeckungsregel gilt
auch ohne Stützungsfreigabe. Nutzer-Aus und Schutzstopps wirken sofort.

Die Netzbremse zählt nur unerlaubten Bezug: Netzpunkt minus frisch gemessene
Leistung der Netzboxen. Fehlt eine Messung oder ist sie älter als 15 Sekunden,
gilt der rohe Netzwert. Zwei Regeltakte über 300 W senken den Strom ab.
Solange eine Netzbox nach Start, Anhebung oder Phasenwechsel noch nicht
quittiert ist, zählt ihr Einschwingen für die anderen Boxen nicht als
Bezugstakt; nach eigenem Ausgang gilt dieselbe Quittungsregel. Netzboxen selbst
haben keine Netzbremse. Nach einer Korrektur
braucht eine erneute Anhebung 30 Sekunden Beruhigung unter 300 W.

Die Regelung wählt die Phasen aller Ladepunkte gemeinsam. Je Netzphase darf
die Summe der Wallboxströme höchstens Hausanschluss minus Wallbox-Reserve
betragen: 50 A mit 10 A Reserve ergeben 40 A. Die Hauslast wird zusätzlich
am Netzpunkt berücksichtigt: Die gemessenen Boxleistungen werden abgezogen,
die verbleibende Hauslast geht ohne Zuschlag ein. Für den Hausanschluss zählen ausschließlich die drei frischen, gültigen Phasenwerte des E3DC-Leistungsmessers. Darin sind Haus, Akku, Wärmepumpe und Wallboxen bereits enthalten. Die eigenen gemessenen Wallboxanteile werden genau einmal abgezogen; eine Leistungsfaktor-Marge gibt es nicht. Die Reserve begrenzt nur die Wallboxsumme: Der Rahmen ist der kleinere Wert aus Anschluss minus Reserve minus unbekannten Boxanteilen und Anschluss minus positiver gehaltener Hauslast. Die eingetragene Netzphase gilt wie eingetragen; eine abweichende Messung erscheint als Hinweis. Netzwert und Phasensumme werden für diesen Rahmen nicht gegeneinander geprüft.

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
sofort, auf volle Ampere unter dem Rahmen. Die Wallboxen halten für einen
Akku-Netzladeauftrag nichts vor: Sie regeln auf die gemessene Phasenlast, in der
die tatsächlich fließende Akkuleistung steckt, und nutzen den Rest. Ein stehender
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
Trägt der Rahmen den Mindeststrom, regelt E3DC-Control die Box auf den Rahmen
und stoppt sie nicht nach Zeit. Ein Stopp folgt nur, wenn die Box einer
Absenkung nicht folgt, also ihre Messung sich nicht dem neuen Sollstrom
nähert: nach 30 Sekunden ab dem Absenkbefehl, wenn ihre Phase weiter über dem
Anschluss liegt, oder nach 20 Sekunden, wenn sie über dem 1,3-fachen
Anschlussstrom liegt, jeweils genau einmal. Liegt die Phase zwischendurch
wieder am oder unter dem Anschluss, ist die Überschreitung beendet; eine
spätere beginnt mit einer neuen Absenkung von vorn. Meldet eine openWB Pro
oder go-e einen anderen Sollstrom als vorgegeben, etwa nach einer Einstellung in der
Hersteller-App, sendet E3DC-Control seine Vorgabe erneut, statt zu stoppen.
Alle Fristen am Anschluss zählen nach der Messzeit des E3DC-Leistungsmessers:
Eine unveränderte Probe ist keine neue Messung und verlängert keine
Überschreitung. Rechenwerte in Watt durch 230 V können bei höherer
Netzspannung knapp über dem Anschluss liegen, obwohl der echte Strom darunter
liegt. Ob eine Box folgt, bewertet E3DC-Control deshalb auch an der Änderung
ihrer Messung seit dem Befehl: Hat sie sich um mehr als den halben
Befehlsschritt in Befehlsrichtung bewegt, ist die Box gefolgt und stoppt nicht.
Fehlt bei einer externen Wallbox die frische Boxmessung, stoppt E3DC-Control
sie, sobald eine ihrer eigenen Phasen über dem Anschluss liegt (eingetragene
Netzphase, sonst alle drei). Fremde Phasen, die Reserve und der Netzwert
lösen diesen Stopp nicht aus; fehlt der Phasenwert, bleibt die Box bis zur
nächsten Messung unverändert.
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

Auch eine auf 16 A begrenzte Wallbox kann bei ausreichendem dreiphasigem
Anteil aufsteigen. Die vorhandenen Gerätesequenzen, Reservierungen und
frischen Rücklesebelege bleiben verbindlich. Nutzer-Aus, Notstromreserve,
Hausanschluss, Datenvalidität und sichere Hardwarekommandos haben Vorrang.
Eine native Stoppflanke braucht den frischen Zustand „nicht abgebrochen“. Fehlt das Bit, gilt der einmalige Rückfall mit frischem Ladebeleg. Im Fehlerzustand „Box reagiert nicht auf den Stopp“ erhalten Pause, Ladepunktsperre, Not-Aus und Hausanschluss gemeinsam genau eine zusätzliche Stoppflanke: frühestens 60 Sekunden nach dem letzten Stoppversuch, bei frischer Probe mit „nicht abgebrochen“ oder unbekanntem Bit und nur mit frischem Ladebeleg. Die Fehleranzeige erscheint ab Fehlerbeginn. Die zusätzliche Einmalflanke ist höchstens einmal je Stecksession und Dienstlauf zulässig; ist sie verbraucht oder für den Stoppgrund nicht berechtigt, bittet die Oberfläche, den Ladepunkt zu prüfen. Nach einem Neustart des Dienstes steht sie einmal neu zur Verfügung. Eine Stecksession endet erst mit bestätigtem Abstecken: mindestens drei aufeinanderfolgende frische Proben ohne gestecktes Fahrzeug über mindestens zehn Sekunden. Insgesamt sind höchstens drei Versuche je Ereignis zulässig; eine bereits verbrauchte Einmalflanke wird durch einen späteren Nutzer-Stopp nicht erneuert.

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
nur PV: Die Box startet dann nicht aus dem Hausspeicher und erhält bei Wolken dieselbe Akkuhilfe
wie `PV-Kurve ruhig` (unter dem Korridor nur das Wolkenkontingent). Mit der bestehenden Speicherregelung bleibt der Hausspeicher bis zur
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

Der Kaltstart im freien AUTO-Betrieb nimmt Überschuss während der
60-Sekunden-Startqualifizierung im Speicher auf. Im Kurvenladezustand bleibt
die gewollte Kurven-Ladegrenze wirksam: Bis zum Ladebeginn kann ein Teil
des Überschusses deshalb ins Netz gehen.

### Lastspitzenbegrenzung und Wallbox

Bei eingeschalteter Lastspitzenbegrenzung begrenzt der Rest der laufenden
Zähler-Viertelstunde auch die Wallboxen, ebenso beim Laden aus dem Netz. Eine
laufende Ladung wird darauf gesenkt. Reicht der Rest nicht für den Mindeststrom,
hält die Wallbox den Mindeststrom und beendet die Ladung nach drei Minuten,
frühestens nach der Mindestladezeit. Sie startet wieder, sobald der Rest den
Mindeststrom trägt.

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

Die Rollenaufnahme läuft am Zyklusende. Die erste Leistungsprobe nach einem
Dienstneustart enthält ohne eingetragenen Wurzelzähler noch keine Netzphasen
(Quelle `no_root_meter`). Neue Wallboxstarts warten auf vollständige Phasen;
laufende Ladungen verwenden die bestehende Datenfrist. Rollen werden nicht
über einen Dienstneustart gespeichert.

Nach dem Dienststart liest E3DC-Control die Rollen höchstens alle 60 Sekunden,
bis genau ein Wurzelzähler feststeht, und danach nicht mehr bis zum nächsten
Dienststart. Ein eingetragener Wurzelzähler ändert diese Regel nicht.
Ein Transportfehler beendet die Aufnahme sofort; Fehlerantworten bedeuten
an diesem Index keine Rolle. Die Phasenmessung erfolgt weiterhin frisch am
zugeordneten Index. Fehler stehen in `pm_role_sources`.

Eine Änderung der Zählerzuordnung im E3DC wirkt nach einem Neustart des
Live-Dienstes; jedes Update startet ihn neu. Auch ein geänderter Eintrag unter
„Wurzelzähler / PM-Index“ wird beim Start des Live-Dienstes geladen und benötigt
dessen Neustart. Liefert der bisherige Index keine Phasen mehr, bleiben diese
unbekannt: Neue Wallboxstarts warten, laufende Ladungen nutzen die bestehende
Datenfrist. Die Zuordnung lässt sich im Config-Editor unter
„Wurzelzähler / PM-Index“ prüfen. Liefert der bisherige Index andere Zählerwerte,
werden diese bis zum Neustart weiter verwendet.

### Gemeinsame Messfrist der Verbraucher

Für Wallbox und Wärmepumpe gilt dieselbe Messfrist wie für die
Speicherregelung (Abschnitt „Speicher und Ladekurve“). Für den Heizstab wertet
die neue Speicherregelung die Messung bis 30 s nach der Messzeit: Der
Heizstab-Dienst misst alle 15 s, und so zählt ein laufender Heizstab zwischen
zwei Messungen nicht als fremde Hauslast. Danach ist auch sein Wert unbekannt.
Fällt die Messung einer getrennt gemessenen Wärmepumpe aus, rechnet die neue
Speicherregelung bis zu 60 s mit ihrem letzten gültigen Wert weiter.
Eine frische Datei ersetzt keinen fehlenden oder alten Messzeitstempel. Die
alten Fristparameter bleiben lesbar, haben aber keine Wirkung. Rücklesungen der
Geräte, Budgetverträge und Watchdogs behalten ihre eigenen Fristen.

Unbekannte Kernmesswerte bleiben `null`. Ohne gültigen Ladestand gibt es keine
Akkustützung oder Entscheidung an der Wallbox-Untergrenze und keine automatische
Wärmefreigabe. Fehlt PV oder Haus, stammt das Wallboxbudget ausschließlich aus dem
Speichervertrag; ein eigener Überschuss wird nicht errechnet. Ohne Netzwert zählt
kein Netzanteil; die Phasenmessung begrenzt weiterhin den Hausanschluss.
Bei einer einzelnen Messlücke kann der bestehende Datenentzug Ausgänge zurücknehmen;
eine gültige Probe erlaubt die Rückkehr über die bestehenden Verträge.
Im Inselbetrieb (gültiger Notstromstatus 1 oder 4) gibt es kein Netz. Außerhalb der
Insel sperrt das Notstromreserve-Veto ausschließlich die Akkuentladung.

### Netzladen: Energiepuffer und spätester Start

Zu Beginn eines Netzladeauftrags wird ein Drittel des anfänglichen speicherseitigen Energiebedarfs als fester Puffer gebunden. Bei 2 kWh Bedarf sind das rund 667 Wh, bei 6 kWh genau 2 kWh. Die Phase endet nach diesem Energiezuwachs im Akku, unabhängig von Leistung und Hochlauf. Deckt PV inzwischen den ganzen Auftrag, ist kein weiteres Netzladen nötig.

Danach hält der Speicher ohne Entladung; PV lädt frei. Der Rest lädt mit voller aktuell zulässiger Leistung: Gerätegrenze beziehungsweise „Max. Laden“, Hausanschlussrahmen und „Speicher max.“ begrenzen gemeinsam. Das gelernte Profil je SoC-Band bestimmt die Ladedauer. E3DC-Control erhält die gelernte Netzladeleistung bei Updates und Dienstneustarts, solange die Messung je Band höchstens sieben Tage alt ist. Nach einem Geräteneustart beginnt es wieder mit den Startwerten. Ziel bleiben 30 Minuten vor Fensterende (bei kurzen Fenstern höchstens das halbe Fenster), zusätzlich werden zehn Minuten Hochlauf eingeplant. PV senkt den Restbedarf und verschiebt den spätesten Start nach hinten; weniger zulässige Leistung zieht ihn vor. Ein begonnener Hauptblock kehrt nicht ins Warten zurück. Nutzer-Aus, Notstromreserve, Messwertgültigkeit und Hausanschluss wirken weiter unmittelbar.

Liegen die Abrechnungspreise der Viertelstunden, in denen der Auftrag laden kann (von jetzt bis zum Ende eines Blocks, der zum spätesten Start beginnt), um mehr als 0,5 ct/kWh auseinander (typisch bei Börsentarifen), entfällt der Drittel-Puffer: E3DC-Control lädt den ganzen Auftrag als einen Block in der billigsten Lage des Fensters, spätestens zum spätesten Start. Die Lage legt es bei Auftragsbeginn einmal fest (bis dahin zeigt die Vorschau die jeweils billigste Lage nach aktueller Prognose); es zählen nur bekannte Preise im Fenster, und ein Block reicht nicht über eine Preislücke. Kann der Block zur gewählten Lage nicht beginnen, etwa wegen des Hausanschlusses, beginnt er, sobald es geht. Liegen diese Preise höchstens 0,5 ct/kWh auseinander (gleicher Preis, etwa bei Octopus Heat oder Spezialtarif), bleibt es bei Drittel-Puffer, Halten und Hauptblock. Steht der Speicher bis zur gewählten Lage an der Notstromreserve, bleibt die Entladung gesperrt und die Lage gebunden; die Statuszeile nennt dann neben dem Hinweis auf die Notstromreserve die geplante Ladezeit („Netzladen geplant um HH:MM“).

### Rücknahme nach Nutzer-Aus

Für alle gesteuerten Wärmepumpen gilt nach Nutzer-Aus derselbe Restlaufvertrag.
Nur ein passender Laufbeleg erhält die allgemeine Mindestlaufzeit. Ein niedriger
Akkustand verkürzt diesen Restlauf nicht. Beim Pro3EM
belegen nur gemeinsam gespeicherter eigener Besitz, Einschaltzeit und Boot-Kennung
den Relaisstart, keinen gemessenen Verdichterstart. Ohne vollständigen eigenen
Eintrag schaltet Nutzer-Aus ein eingeschaltetes Pro3EM-Relais sicherheitshalber aus,
auch bei möglicher Handschaltung. Im Normalbetrieb wird ein fremd eingeschaltetes
Relais nicht übernommen. Nach einem Reboot wird die Restfrist aus der gespeicherten
Startzeit weitergerechnet, solange die verstrichene Wandzeit zwischen null und der
Mindestlaufzeit liegt; sie wächst nie über den gespeicherten Rest. Für E3DC- und Gerätedaten gilt jeweils dieselbe Grenze von
60 Sekunden ab der letzten gültigen Quellenprobe. Wiederlesen derselben Datei
verlängert diese Grenze nicht. Ein Heizstab wird sofort zurückgenommen und hat
keinen Mindestlauf nach Aus. Seine Schalt-Hysterese im Normalbetrieb bleibt erhalten.

Je Ausgang gibt es höchstens drei Rücknahmeversuche mit mindestens 60 Sekunden
Abstand. Bei erschöpftem Budget oder nach 900 Sekunden ohne ausführbare Rücknahme
erscheint einmal eine Warnung. Der Zustand bleibt unbestätigt. Nur bei belegt
flüchtigen Zielen wie Register 74 und Relais folgt höchstens alle 15 Minuten ein
weiterer Versuch. Bei nichtflüchtigen oder unbelegten Zielen gibt es nach der
Warnung keine zyklischen Schreibvorgänge. Zeigt eine frische Rücklesung bei
Gerätewiederkehr den eigenen Wert noch gesetzt, folgt genau ein weiterer Versuch
je Wiederkehr. Danach bleibt die Rücknahme gegebenenfalls unbestätigt. Eine echte
Bestätigung schließt die Episode ab; eine neue eigene Freigabe beendet den alten
Aus-Resthalt ohne erzwungenen Stopp.

Ein selbst eingeschaltetes Pro3EM-Relais behält seinen dauerhaft gesicherten Startbeleg über einen Neustart und wird nach der regulären Mindestlaufzeit wieder ausgeschaltet, wenn keine Freigabe mehr besteht; eine Aus-Rücklesung verwirft den Beleg.


### Neue Speicherregelung im Vergleichsbetrieb

E3DC-Control berechnet auf jeder Anlage parallel zur bestehenden Speicherregelung
einen Vorschlag mit denselben eingefrorenen Zykluseingängen. Solange der
Schalter „Neue Speicherregelung führt den Speicher (experimentell)“ aus ist,
steuert die neue Regelung keine Geräte. Die bestehende Regelung sendet weiterhin sämtliche Befehle
und versorgt Wallbox und Wärme mit ihren bisherigen Budgets.

Der Vergleich betrachtet Speichermodus, Lade- und Entladegrenze, Netzladesoll,
Verbraucherbudget sowie gesendete und hypothetische Teilvorgaben. Den
Speichermodus leitet er auf beiden Seiten aus den wirksamen Grenzen ab: Eine
freie Vorgabe mit gesperrter Entladung zählt wie bei der bestehenden Regelung
als Halten, etwa an der Notstromreserve. Alle Reservezustände der bestehenden
Regelung gelten als Reserveschutz, außer der E3DC hält die Reserve selbst.
Die Klassen bedeuten:

- **gleich:** Die verglichenen Werte liegen innerhalb der Toleranz.
- **U:** Der Zyklus ist mit genanntem Grund unvergleichbar, etwa bei Neustart,
  fehlender Funktionsabdeckung (mit der nicht abgedeckten Funktion), Datenfehler im Vergleich oder verbrauchtem Zeitbudget.
- **A0:** Eine vorab benannte gewollte Abweichung trifft zu, etwa das gröbere Zeitraster.
- **A1:** Eine geringe Abweichung oder ein strengerer Vorschlag liegt vor.
- **A2:** Eine funktionale oder länger andauernde Abweichung liegt vor.
- **A3:** Der Vorschlag enthält einen Schrankenkonflikt. Bei fehlenden Messdaten
  zählt nur ein Lade-, Entlade- oder Netzbefehl; die Rückgabe der Grenzen an das
  Gerät und eine gehaltene Entladesperre sind der vorgesehene Rückfall.
- **A4:** Der Vergleich erkennt einen tatsächlichen Schreibweg und legt sich bis
  zum Dienstneustart still.

Ein U-Zyklus nennt seine Ursache als festen Code (etwa Neustart, nicht gebundener
Eingang oder die nicht abgedeckte Funktion) und zählt fehlende Teilfunktionen
einzeln. Ein Schrankenkonflikt, der in einem U-Zyklus auftritt, bleibt als
verdeckter Konflikt sichtbar.

Die neue Regelung rechnet ihre Vorgaben aus Eingängen, die vor der Entscheidung
der bestehenden Regelung gebunden sind, und übernimmt keine Ergebnisse der
bestehenden Regelung. Sie berechnet selbst:

- **Direktvermarktung:** Ladesperre und Platzhalten bis zu einem Exportfenster,
  Batterieeinspeisung mit dem Exportbudget als Obergrenze und derselben
  Mindesteinspeisung am Netzpunkt (deckt das Budget den Hausbedarf nicht, endet
  die Einspeisung), PV-Speichern ohne festen Ladebefehl, Preisformung der
  Kurvenladung. Ohne vollständige Lage gibt sie nichts frei.
- **PV speichern der Direktvermarktung:** Bis zum Ziel öffnet die neue Regelung
  die Ladegrenze mindestens bis zur Ladeleistung des Fensters, und der E3DC lädt
  selbst aus dem Überschuss, nie aus dem Netz. Eine höhere Ladegrenze der
  normalen Regelung bleibt bestehen. Bei einer harten Exportgrenze öffnet sie
  bis zur Gerätegrenze. Ist für das PV-Speichern nur die E3/DC-PV zugelassen,
  öffnet sie höchstens bis zum Überschuss der E3/DC-PV; „Speicherladung auf
  E3DC-DC begrenzen“ gilt zusätzlich wie bei jeder Ladung. Der Speicher geht in
  dieser Zeit mit der Ladeleistung des Fensters den Verbrauchern vor. Eine
  Akkufreigabe für Wallbox oder Wärmepumpe und die Haltezone der Wallbox an
  ihrer Untergrenze ruhen so lange; eine Wärmepumpe ohne eigene Akkufreigabe
  zählt weiter zum Haus. Nimmt ein nicht geregelter Verbraucher den Überschuss,
  lädt der Speicher in dieser Zeit nicht.
- **Pre-Dump-Netzrückfall:** Wartezeit des Verbraucherpfads, späteste Startzeit
  des Fahrzeugs, Exportgrenze, Komfortgrenze und Anhebung in Schritten; an der
  Notstromreserve und ohne gültige Netzmessung beginnt kein Rückfall. Ein
  Pre-Dump, den die Reserve zurückhält, lässt die erlaubte PV-Ladung frei.
- **Platzschaffen:** Boden aus Notstromreserve, Kurve, Planziel und hartem Boden,
  Ein- und Halteabstand, Kühlzeit, Druck, Zielplateau, Leistung mit Rampe,
  Restenergie je Plan und Planslot sowie Tagesgrenze je Kalendertag.
- **Handaufträge:** Laden und Entladen bis zum Ziel; Laden endet zusätzlich, wenn
  der Speicher ab 95 % zehn Minuten nicht um einen Prozentpunkt steigt. Ein
  Auftrag ohne gültiges Ziel löst keine Aktion aus.
- **Lastspitzen:** eigene abrechnungsfeste Viertelstunde, Entladekappe ohne
  Einspeisung, Pufferhalten und Nachladen aus dem Netz im Anschlussrahmen.
- **Negativpreis-Boost** aus dem Marktvertrag des Plans und **geplante Lasten**
  als Entladekappe der normalen Regelung.
- **Notstromreserve:** Die Vergleichsrechnung setzt die Entladegrenze auf 0 W,
  wenn E3DC-Control die Reserve hält. Eine alleinige Gerätereserve hält der
  E3DC selbst. Erlaubtes PV- und Netzladen bleiben verfügbar.
  Nach Hausverbrauch und erlaubtem Akkuladen kann E3DC-Control freien
  PV-Überschuss der Wärme zuteilen.
- **Verbraucherbudget:** Betriebsrecht und Zusatzbudget getrennt (laufende Wärme
  ohne eigenen Akkuvertrag darf weiterlaufen, bekommt aber kein zweites Budget),
  freie Leistung für den Start der Wärmepumpe ohne Buchung, Wärme-Nachlauf nach
  einem Prioritätswechsel auf monotoner Uhr, Phasenumschaltungen und
  Datenausfälle der Wallbox mit eigenem Gedächtnis. Bei „Automatik aus“ zieht
  die Vergleichsrechnung die automatische Wärmefreigabe zurück. Die
  bestehende WP-Steuerung hält die Mindestlaufzeit des Verdichters ein.
- **Diagnose:** Smart-Charge-Sperre aus dem eigenen Ladeangebot.

Abweichungen dieser Teile zur bestehenden Regelung zählen als Diagnose oder
Klasse, nicht als Wirkung.

Die Installationszentrale zeigt Stand, letzten Vergleich, Tagesanteile mit den
Ursachen unvergleichbarer Zyklen, Schrankenkonflikte und Schreibwege,
Funktionsabdeckung und Laufzeit. E3DC-Control
speichert den Vergleichszustand ausschließlich in der Ramdisk. Ein Bootwechsel
beginnt ohne altes Reservegedächtnis. Stunden- und Tageswerte bleiben höchstens
vierzehn Tage erhalten. Feste Stundenzeilen enthalten Klassen, Abdeckung,
Laufzeit, unerklärte Episoden, verdeckte Schrankenkonflikte, fehlende
Teilfunktionen und Diagnosezähler; Zähler ersetzen einzelne Ereignisse.
Gedächtnisse der neuen Regelung (Viertelstunde der Lastspitzen, Nachlauf,
Datenausfall) bleiben bei einem Dienstneustart im selben Boot erhalten.
Die Diagnose enthält keine dauerhafte Aufzeichnung einzelner Regelzyklen.

Das Diagnosepaket „Forum kompakt“ enthält den Vergleichsstand
(`speicherkern_schatten.json`) und, sobald sie vorliegt, die bereinigte
Stundentabelle (`speicherkern_schatten_aggregate.json`) mit bis zu 336 Stunden.

Der Vergleich beschreibt Entscheidungen und keine gemessene Wirkung der neuen
Regelung. Nicht abgedeckte Anforderungen bleiben sichtbar unvergleichbar. Im
Vergleichsbetrieb lesen die Verbraucher ausschließlich das Budget der bestehenden
Regelung. Der Vergleich selbst schaltet nie um; die Führung übernimmt die neue
Regelung nur über den Schalter im folgenden Abschnitt. Die Wirkzeit am Anschluss
ist noch ungemessen. Überschreitet die Berechnung das Zeitbudget, verwirft E3DC-Control das Vergleichsergebnis. Die Berechnung läuft im Speicherdienst und kann dessen nächsten Zyklus verzögern.

### Neue Speicherregelung führt den Speicher (experimentell)

Der Schalter „Neue Speicherregelung führt den Speicher (experimentell)“
(`speicherkern_fuehrung_enable`, Config-Editor › E3DC-Heimspeicher ›
Experimentelle Speicherregelung) ist standardmäßig aus. Eingeschaltet sendet die
neue Regelung die Akkubefehle und schreibt das Verbraucherbudget für Wallbox,
Wärmepumpe und Heizstab. Die bestehende Regelung rechnet jeden Zyklus mit und
ist der Rückweg; je Zyklus gibt es einen Entscheider und einen Ausgang.

- **Übernahme nur beim Dienststart:** Die neue Regelung übernimmt die Führung
  nur im ersten Zyklus nach einem Start des Speicherdienstes. Ein im Betrieb
  eingeschalteter Schalter wirkt erst nach dem nächsten Neustart; der
  Einrichtungsplan der Installationszentrale bietet ihn nach dem Speichern an.
  Unter Docker ist dafür der Container neu zu starten.
- **Rückweg bis zum Neustart:** Die bestehende Regelung übernimmt wieder, wenn
  der Schalter ausgeschaltet wird, die Direktvermarktung eingeschaltet wird, eine
  angeforderte Funktion von der neuen Regelung nicht abgedeckt ist oder ihre
  Rechnung scheitert (Fehler, ungültige Vorgabe, fehlende Eingangsdaten). Der
  Rückweg rastet bis zum nächsten Neustart des Speicherdienstes ein; ein
  Zurückschalten im laufenden Betrieb gibt es nicht. Im Zyklus einer nicht
  abgedeckten Funktion oder eines Fehlers sendet E3DC-Control keinen Akkubefehl;
  ab dem nächsten Zyklus führt die bestehende Regelung über eine neue
  Verbindung. Eine aktive Sperre der Notstromreserve geht dabei mit, der Akku
  entlädt im Erholungsband nicht. Das Verbraucherbudget zählt im Übergang genau
  einmal: Im Rückwegzyklus gilt das Budget der bestehenden Regelung.
- **Direktvermarktung:** Bei eingeschalteter Direktvermarktung führt die neue
  Regelung ohne den Testschalter nicht, auch nicht nach einem Neustart; sie
  rechnet dann nur im Vergleich mit. Die Lastspitzenkappung schließt die
  Führung nicht aus.
- **Direktvermarktung im Testbetrieb:** Mit dem zusätzlichen Schalter „Neue
  Speicherregelung auch bei Direktvermarktung (Test)“
  (`speicherkern_fuehrung_dv_test_enable`, Standard aus, an derselben Stelle im
  Config-Editor) führt die neue Regelung auch bei eingeschalteter
  Direktvermarktung. Der Schalter wirkt nur zusammen mit dem Schalter der neuen
  Speicherregelung und erst nach einem Neustart des Speicherdienstes;
  Ausschalten wirkt sofort über den Rückweg. Die neue Regelung führt aus, was
  der Marktplan freigibt: PV speichern, Ladesperre und Einspeisen aus dem
  Speicher. Eine Vorgabe des Marktplans ohne Freigabe sperrt im laufenden
  Planabschnitt nur das Laden; die Hausversorgung aus dem Speicher bleibt frei.
  Notstromreserve, Einspeisegrenze und Hausanschluss gelten unverändert. Die
  Funktion ist für Feldtests gedacht und im Feld noch nicht belegt; Ablauf und
  Rückweg des Tests stehen in `EMS_DIREKTVERMARKTUNG_DOKUMENTATION.md`,
  Abschnitt „Testbetrieb mit der neuen Speicherregelung“.
- **Speicherladung auf E3DC-DC begrenzen:** Mit dieser Einstellung begrenzt die
  neue Regelung jede Speicherladung außer Netzladen auf die E3/DC-PV-Leistung,
  nicht nur Kurvenladung und DV-PV-Speichern; Einzelheiten in
  `Speicher_Ladesteuerung_Ablauf.md`, Abschnitt 3.1.
- **Auto lädt gewollt aus dem Netz:** Lädt eine Wallbox im freigegebenen
  Netzfenster aus dem Netz, entlädt der Speicher so lange nicht, weder ins Auto
  noch ins Haus. Das gilt über und unter der Untergrenze der Wallbox
  (`wbminSoC`); darüber geht ein Pre-Dump bis zum Ende seines Zeitfensters vor.
  Liegt der Speicher dabei
  hinter seiner Ladekurve und liefert die PV mehr, als das Haus braucht, lädt die
  neue Regelung den Kurvenbedarf mit einem festen Ladebefehl weiter: höchstens
  die normale Ladegrenze der Kurve, höchstens die PV-Leistung nach dem
  Hausverbrauch ohne Wallbox und höchstens der freie Rahmen des Hausanschlusses
  je Phase. Die Wallbox zählt dabei genau einmal. Ist eine Netzphase knapp,
  geht die Speicherladung wie beim Netzladen des Speichers dem Auto vor; die
  Wallbox senkt dann den Ladestrom des Autos. Der Wert wird alle 30 Sekunden
  aus eingeschwungenen Messwerten neu bestimmt und bleibt dazwischen stehen;
  bricht die PV in dieser Zeit ein, lädt der Speicher bis zum nächsten Wert aus
  dem Netz weiter. Geladen wird ab 500 W und bis hinunter zu 300 W. Hat der
  Speicher sein Kurvenziel erreicht oder liegt er am oberen Rand des Korridors,
  lädt er nur noch, was sonst abgeregelt würde. Ohne PV nach Haus, ohne gültige
  Ladekurve, ohne gültige Messung der Wallbox oder der Netzphasen, ohne
  hinterlegte oder ausgelesene Hausabsicherung und bei aktiver
  Lastspitzenkappung hält der Speicher ohne Ladebefehl. Eine eigene Einstellung
  gibt es dafür
  nicht.
- **Halten rund ums Netzladen nach Börsenpreis:** Wartet der Speicher im
  Preisfenster auf das Netzladen, hat er das Netzladeziel erreicht oder hält er
  im Negativpreis, ist die Entladung gesperrt und die Ladegrenze bis zur
  Gerätegrenze offen, wie bei der bestehenden Regelung („PV lädt weiter“).
  Netzladen heißt, dass die PV laut Plan nicht reicht; die PV lädt dann auch über
  das Ladeziel und den Korridor der Ladekurve hinaus. Hält der Speicher Energie
  für ein späteres teureres Preisfenster zurück (Markt-Entladesperre), lädt die
  PV nur innerhalb der Ladekurve. „Speicherladung auf E3DC-DC begrenzen“ gilt in
  beiden Fällen.
- **Tagesziel laut Prognose nicht erreichbar:** Meldet die Planung, dass das
  Tagesziel mit der erwarteten PV nicht erreichbar ist, lädt der Speicher, was
  die Sonne bringt: Die Ladegrenze ist bis zur Gerätegrenze offen, auch über dem
  Korridor der Ladekurve, wie bei der bestehenden Regelung. Die Aufteilung mit
  der Wallbox bleibt wie eingestellt: Vom PV-Budget der Verbraucher zieht der
  Speicher weiter nur den Bedarf der Ladekurve ab, PV, die das Auto nicht nimmt,
  lädt den Akku statt ins Netz zu gehen. Unverändert gelten Halte- und
  Ladeaufträge (auch der feste Ladewert, während das Auto gewollt aus dem Netz
  lädt), die Ladesperre, die Ladereservierung der Direktvermarktung und
  „Speicherladung auf E3DC-DC begrenzen“; mit dieser Einstellung bleibt es bei
  der Ladekurve.
- **Komfort-Untergrenze großer Speicher:** Ab 25 kWh hebt die Planung die
  Untergrenze der Ladekurve auf 80 % an, soweit kein Platz für eine erwartete
  Abregelung gebraucht wird. Vorrang vor Wallbox, Wärmepumpe und Heizstab hat der
  Speicher nur bis zur Tageskurve, also bis zum Kurvenverlauf ohne diese
  Anhebung. Darüber bekommen die Verbraucher den Überschuss zuerst; was sie nicht
  nehmen, lädt der Speicher bis zur Komfort-Untergrenze, statt es einzuspeisen.
  Ladegrenze, Notstromreserve, Ladesperre und das Freihalten von Akkuplatz vor
  negativen Börsenpreisen bleiben gleich. Ein Ladeanker von Hand gilt für beides.
- **Pre-Dump nur für fehlenden Platz:** Vor einer erwarteten Abregelung entlädt
  der Speicher bei jeder Größe nur so weit, dass in jeder Viertelstunde des
  Druckfensters der restliche Druck noch hineinpasst. Was die Tageskurve bis dahin
  lädt, ist eingerechnet, der Hausverbrauch der Nacht zählt genau einmal. Gerechnet
  wird höchstens doppelt so viel Platz, wie der Druck braucht; vor allem bei
  später Abregelung kann deshalb ein Teil davon bestehen bleiben.
  Hard-Pre-Dump und das Entladen vor negativen Börsenpreisen bleiben unverändert.
  Der Speicherplan folgt dem Schalter: Nach einem Rückweg gilt diese Rechnung bis
  zum Ausschalten weiter. Einzelheiten in `Pre_Dump.md`, Abschnitt „Rechnung unter
  der neuen Speicherregelung“.
- **Nach dem Ende der Ladekurve:** Das Tagesziel ist ein Mindeststand. Ist das
  Ende der Ladekurve vorbei, begrenzt sie das Laden nicht mehr: Der Speicher lädt
  mit der restlichen Sonne bis zur Gerätegrenze, auch über das Tagesziel hinaus,
  wie bei der bestehenden Regelung im Freilauf. Ein ladendes Auto behält seinen
  Anteil; der Speicher nimmt, was Haus und Verbraucher übrig lassen. Unverändert
  gelten die Notstromreserve, Halte- und Ladeaufträge, die Ladesperre, die
  Ladereservierung der Direktvermarktung, „Speicherladung auf E3DC-DC begrenzen“
  (dann höchstens die E3/DC-PV-Leistung) und das Freihalten von Akkuplatz vor
  einem noch kommenden Fenster mit negativem Börsenpreis. Hält der Speicher
  Energie für ein teureres Preisfenster zurück, gilt die Ladekurve, bis ihre
  Punkte eine Stunde nach dem Ende auslaufen.
- **Wartendes Auto in „PV-Kurve ruhig“ (Korridorrest):** Steht an einer
  geregelten Wallbox ein gestecktes Auto, das laden darf, aber nicht lädt (auch
  ein volles), und liegt der Speicher im Korridor der Ladekurve, lädt der
  Speicher den Überschuss frei bis zur Korridor-Obergrenze, statt ihn ins Netz
  zu speisen. Vom PV-Budget des Autos zieht er in dieser Zeit die Steigung der
  Korridor-Untergrenze ab, unabhängig vom Ladestand; das Auto startet nach der
  Startschwelle der neuen Regelung (nächster Punkt).
  Mit dem Start des Autos, am Deckel oder beim Verlassen des Korridors gilt
  wieder die Ladekurve; der Wechsel folgt der vorhandenen Zeit- und
  Energiehysterese des Speichers. Ausgenommen sind beobachtete oder unbekannte
  Wallboxen an der Anlage, jedes Ausschalten durch den Nutzer (Pause, Not-Aus,
  Sperre des Ladepunkts, Modus „Beobachten“), die aktive Notstromreserve,
  veraltete Messwerte (Wallbox, PV oder Hausverbrauch), Aufträge an den Speicher,
  die Ladereservierung der Direktvermarktung und das Freihalten von Akkuplatz vor
  negativen Börsenpreisen bis zum Beginn des Fensters. „Speicherladung auf E3DC-DC
  begrenzen“ gilt weiter. Die bestehende Speicherregelung bleibt unverändert.
- **Startschwelle der Wallbox:** Führt die neue Speicherregelung, startet ein
  Auto aus Sonne erst, wenn sein Budget 60 Sekunden lang das 1,1-Fache der
  Mindestladeleistung trägt (liegt der Höchststrom der Wallbox darunter, genügt
  ihre Höchstleistung); gestoppt wird weiter erst unter dem einfachen, nach drei
  Minuten Unterdeckung und der Mindestladezeit. Die Lücke dazwischen verhindert,
  dass das Auto bei knapper Sonne mehrmals in der Stunde startet und stoppt.
  Starts mit Netzfreigabe (Netzladen, Ladepläne, das freigegebene Netzfenster
  von „Sofort bis Preislimit“) und Starts mit Akkuanteil (Pre-Dump, „PV + Akku“)
  starten beim einfachen Wert; startet ein Modus aus Sonne, etwa „Sofort bis
  Preislimit“ außerhalb des Netzfensters, gilt die Schwelle. Die Wallbox erkennt die Führung am frischen
  Budget der neuen Regelung; fehlt es oder ist es nicht frisch, gilt wie unter
  der bestehenden Speicherregelung der einfache Wert.
- **Anzeige und Diagnose:** Die Installationszentrale zeigt unter „Neue
  Speicherregelung“, welche Regelung führt, Code und Satz des letzten Schritts,
  nach einem Rückweg den Grund im Klartext mit Zeitpunkt und festem Code (etwa
  „Funktion nicht abgedeckt: Lastspitzenkappung“) sowie die Führungsstunden der
  letzten vierzehn Tage. Die Stundentabelle des Vergleichs zählt die Zyklen unter
  Führung und jeden Rückweg je Grund als feste Codes, die nicht abgedeckte
  Funktion im Fehlstellenzähler; das Diagnosepaket „Forum kompakt“ enthält sie
  ohne freie Texte. Das Log nennt bei einem Rechenfehler nur dessen Art.

Zum Ausprobieren den Schalter einschalten, speichern, den angebotenen Neustart
des Speicherdienstes bestätigen und die Karte „Neue Speicherregelung“ in der
Installationszentrale beobachten. Zum Beenden den Schalter ausschalten; die
bestehende Regelung führt sofort, ein Neustart des Speicherdienstes beendet auch
die Rückweganzeige.
