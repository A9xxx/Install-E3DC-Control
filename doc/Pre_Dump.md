# Pre-Dump und Hard-Pre-Dump

Pre-Dump ist ein vorbereitender Speicherpfad für sehr starke PV-Tage. Er schafft
vor der erwarteten PV-Spitze Platz im Hausspeicher, damit später weniger Energie
an Einspeise- oder Wechselrichtergrenzen abgeregelt wird.

Pre-Dump ist kein normales Nachtziel und kein Ersatz für den Morgenpuffer:

- `storage_predump_min_soc`: tiefste erlaubte Reserve für aktives
  Vorab-Entladen.
- `storage_morning_soc`: gewünschte Startreserve am Kurvenbeginn.
- `storage_target_soc` (Config-Editor: „Tagesziel (%)“): Tagesziel zum Freilauf,
  Standard 90 Prozent.

## Grundregel

Pre-Dump darf nur im Vorab-Fenster vor dem Kurvenstart aktiv entladen. Sobald
die Ladekurve gestartet ist, darf Pre-Dump keine zusätzliche Entladung mehr
auslösen. Ab dann führt nur noch die Ladekurve den Speicher: sie hält
Speicherplatz, begrenzt Ladung oder erlaubt Abregelschutz, startet aber keinen
nachträglichen Pre-Dump.

Während einer aktiven Vorab-Entladung ist das Laden des Speichers gesperrt;
PV-Leistung versorgt Haus und Verbraucher, der Rest wird eingespeist. Das
Vorab-Fenster endet spätestens mit der ersten Viertelstunde, für die die
Prognose mehr als 50 W PV erwartet, und mit Morgenpuffer spätestens zur
Morgenstunde. Rückt dieser Zeitpunkt nach der ersten Planung des Tages nach
vorn, endet das Fenster ebenfalls früher; ein späterer Zeitpunkt verlängert
das Fenster eines normalen Pre-Dump nicht.

Erreicht der Speicher das Pre-Dump-Minimum, wird nicht die normale
Batterieentladung für das Haus gesperrt. Die Untergrenze beendet nur die aktive
Vorab-Entladung. Freigegebene Verbraucher folgen danach ihren normalen
Lade- und Stoppregeln.

Bei aktivem Pre-Dump und freigegebener Wallbox gilt für die Akkustützung
der Wallbox der Pre-Dump-Boden statt `wbminsoc`, nie unter der Notstromreserve
oder einer gültigen E3DC-Wallbox-Untergrenze. Voraussetzung sind ein frisches,
gültiges Speicherbudget und die geöffnete Pre-Dump-Freigabe. Danach gilt im
selben Regelzyklus wieder `wbminsoc`; die Einstellung wird nicht verändert.
Läuft die Mindestladezeit noch, lädt das Auto mit Mindeststrom zu Ende und
stoppt über den normalen Unterdeckungsstopp. Der Akku kann dabei etwas unter
das wirtschaftliche Pre-Dump-Ziel fallen, nie unter die Notstromreserve.
Eine laufende Ladung folgt anschließend den normalen PV- und Stoppregeln.
Pause, Not-Aus und Ladepunktsperre stoppen weiterhin sofort.

Die Akkustützung nutzt die bestehende Hysterese des wbminSoC-Tors.

## Planung

Der Storage Simulator schreibt für den aktiven Plan explizit:

- geplante Pre-Dump-Energie in Wh,
- Start- und Endzeitfenster,
- Pre-Dump-Ziel-SoC,
- Begründung, warum Pre-Dump geplant oder nicht geplant ist.

Diese Werte werden in der Ladekurven-Anzeige als `Pre-Dump x kWh` und als Grund
sichtbar gemacht.

Seit 5.2.2a trennt die Anzeige drei Werte bewusst:

- `Adaptiver Headroom`: freier Speicherplatz und Reserve im späteren
  Abregel-Druckfenster. Das beschreibt die Kurven- und Diagnosebandbreite.
- `Headroom-Reserve max`: der größte Headroom, den die Kurve aus Rohdruck,
  historischen PV-Spitzen, Kaltwind-/Temperaturfaktor und Live-Cloud-Edge
  plausibel vorhalten kann. Das ist kein offener Entladeauftrag.
- `Pre-Dump-Bedarf`: die tatsächlich geplante Vorab-Entladeenergie bis zum
  Kurvenstart. Nur dieser Wert darf einen aktiven Pre-Dump auslösen. Der bis
  dahin erwartete Hausverbrauch leert den Akku ohnehin: Er zählt im Zielladestand
  genau einmal, auch wenn die Planung schon vor dem Entladefenster entsteht.

Ein Header wie `6,4 kWh frei / Reserve max 10,7 kWh` bedeutet daher nicht, dass
noch 4,3 kWh fehlen. Er bedeutet: aktuell sind 6,4 kWh Speicherplatz frei, und
die Tageslogik kann im Extremfall bis 10,7 kWh Headroom als Reserveband
berücksichtigen. Ob dafür aktiv vorab entladen wird, steht ausschließlich beim
separaten `Pre-Dump-Bedarf`.

Die Planung darf zukünftige Pre-Dump- oder Kurvenstartanker nicht einfach auf
den aktuellen SoC hochziehen. Nur bereits gestartete, aktive Tagesanker dürfen
an den aktuellen Verlauf geglättet werden. Dadurch bleibt ein geplanter
Pre-Dump-Startwert auch dann erhalten, wenn der Speicher am Vorabend noch höher
steht.

## Grundberechnung

Normaler Pre-Dump entlädt nicht den gesamten prognostizierten PV-Überschuss.
Zuerst wird geprüft, ob der Speicher im späteren Druckfenster ohnehin noch
genug sicheren Platz bis zum Tagesziel hat.

```text
Rohdruck = Summe(max(0, PV - sichere Verbraucher - Einspeiselimit))
Sicherer Headroom = (Ziel-SoC - erwarteter SoC beim ersten Druckfenster) * Speichergröße
Pre-Dump-Bedarf = max(0, Rohdruck - sicherer Headroom)
Pre-Dump-Ziel = Pre-Dump-Bedarf + kleiner Regelpuffer, begrenzt durch Pre-Dump-Minimum
```

Der Rohdruck ist also nur die potenziell gefährdete Energie. Er wird erst dann
zum aktiven Dump-Bedarf, wenn er nicht mehr in den sicheren Speicherplatz bis
zum Ziel-SoC passt. Als sichere Verbraucher rechnet das Druckmodell mit einer festen
Mindest-Hauslast von 300 Watt; Lastspitzen aus Prognose oder Messung zählen nicht.
Die prognostizierte Wärmepumpenleistung zählt nur dann als sichere Senke, wenn
`predump_trust_heatpump_forecast_as_sink` eingeschaltet ist (Standard: aus).

Grenzbeispiel mit genug Headroom:

- Speichergröße: 35 kWh
- Ziel-SoC: 95 %
- erwarteter SoC beim ersten Druckfenster: 80 %
- sicherer Headroom: 15 % von 35 kWh = 5,25 kWh
- Rohdruck: 3,0 kWh

```text
Pre-Dump-Bedarf = max(0, 3,0 kWh - 5,25 kWh) = 0,0 kWh
```

Obwohl PV zeitweise über Hausverbrauch plus Einspeiselimit liegt, ist kein
aktiver Pre-Dump nötig. Der Speicher kann den Druck aufnehmen, ohne das Tagesziel
zu überschreiten.

Grenzbeispiel mit echtem Pre-Dump-Bedarf:

- Speichergröße: 35 kWh
- Ziel-SoC: 95 %
- erwarteter SoC beim ersten Druckfenster: 92 %
- sicherer Headroom: 3 % von 35 kWh = 1,05 kWh
- Rohdruck: 6,0 kWh

```text
Pre-Dump-Bedarf = max(0, 6,0 kWh - 1,05 kWh) = 4,95 kWh
```

Hier reicht der vorhandene Headroom nicht. Pre-Dump schafft nur den fehlenden
Restplatz plus einen kleinen Regelpuffer, nicht pauschal den gesamten Rohdruck.

### Rechnung unter der neuen Speicherregelung (experimentell)

Ist die neue Speicherregelung eingeschaltet, schafft Pre-Dump bei jeder
Speichergröße nur den Platz, der für die erwartete Abregelung fehlt. Bei
eingeschalteter Direktvermarktung gilt das nur zusammen mit deren Testschalter.
Der Speicherplan prüft dafür jede Viertelstunde des Druckfensters:

```text
Rest = Rohdruck ab dieser Viertelstunde
geladen = Anteil der Tageskurve, der bis dahin schon geladen ist
Platz am Kurvenstart = größter Wert von Rest / (1 - geladen), höchstens 2 x Rohdruck
Pre-Dump-Bedarf = Platz am Kurvenstart - freier Platz nach dem Hausverbrauch der Nacht
```

- Die Ladekurve füllt einen Teil des Platzes wieder auf, bevor die Abregelung
  beginnt und während sie läuft. Dieser Anteil ist eingerechnet.
- Gerechnet wird höchstens doppelt so viel Platz, wie der Rohdruck braucht. Das
  wirkt, wenn die Ladekurve bis dahin schon mehr als die Hälfte des Platzes wieder
  gefüllt hat, meist bei später Abregelung. Mehr Entladung in der Nacht würde dann
  wenig Sonne retten, und bei weniger Sonne als vorhergesagt fehlte der Strom am
  Abend. Ein Teil der Abregelung kann deshalb bestehen bleiben.
- Der Hausverbrauch bis zum Ende des Entladefensters zählt genau einmal: Er leert
  den Speicher ohnehin.
- Dazu kommt der Regelpuffer von 2 % der Speichergröße
  (`eco_dump_regelbuffer_pct`).
- Eine feste Untergrenze von 80 % für große Speicher gibt es beim Pre-Dump dann
  nicht. Es gelten das Pre-Dump-Minimum und die Notstromreserve.
- Ein Bedarf unter 300 Wh löst keinen Pre-Dump aus. Beginnt der Druck erst nach
  dem Ende der Ladekurve, bleibt der Pre-Dump ebenfalls aus.

Beispiel: 20 kWh Speicher, Tagesziel 95 %, Rohdruck 4 kWh, die Tageskurve hat zu
Beginn des Drucks 20 % ihrer Ladung erledigt, und diese Viertelstunde ist die
engste. Am Kurvenstart sind 4 kWh / 0,8 = 5 kWh Platz nötig. Mit Regelpuffer
entlädt der Pre-Dump bis rund 67,5 %.

Hard-Pre-Dump, das Entladen vor negativen Börsenpreisen und die Ladekurve selbst
bleiben dabei unverändert. Die Rechnung folgt dem Schalter der neuen
Speicherregelung: Führt nach einem Rückweg die bestehende Regelung, gilt sie bis
zum Ausschalten weiter. Ohne den Schalter gilt die Grundberechnung oben.

## Headroom ist nicht automatisch Pre-Dump

Headroom ist zuerst ein Speicherplatz- und Kurvenband. Die Regelung versucht ihn
in dieser Reihenfolge zu halten:

1. Ladekurve und Oberkante so setzen, dass der Speicher nicht unnötig früh voll
   wird.
2. Ladegrenzen im E3DC-AUTO-Betrieb reduzieren, wenn der Speicher oberhalb des
   Zielkorridors liegt.
3. Nur vor Kurvenstart und nur bei echtem `Pre-Dump-Bedarf` aktiv entladen.
4. Nach Kurvenstart optional kurze Headroom-DISCH-Impulse nutzen, wenn der neue
   Headroom-Schalter das erlaubt.

Die Begriffe `Bedarf`, `fehlt` und `nötig` sollen deshalb nur noch für echte
Regelaufträge verwendet werden. Eine maximale Headroom-Reserve ist dagegen ein
Diagnosewert für den ungünstigsten plausiblen Tagesverlauf, nicht automatisch
Energie, die morgens heraus muss.

Das Freihalten vor negativen Börsenpreisen (experimentell, ab Werk aus) senkt nur
die Ladekurve. Es erzeugt weder Abregeldruck noch Pre-Dump-Bedarf. Erst der eigene
Schalter „Dafür vorher ins Netz entladen“ (experimentell, ab Werk aus) lässt den
Pre-Dump den dort fehlenden Platz schaffen, mit denselben Grenzen wie beim
Abregelschutz.

## Punktlandung statt Pulver verschießen

Der Manager entlädt nicht am Anfang des erlaubten Fensters sofort mit maximaler
Leistung. Er berechnet eine Trajektorie zum Kurvenstart:

```text
Restenergie bis Ziel / Restzeit bis Kurvenstart = nötige mittlere Entladung
```

Daraus entsteht ein gerundetes Verbraucher- oder Entladebudget. Wenn ein
Verbraucher erst später sinnvoll gestartet werden kann, wird der Start so weit
wie möglich nach hinten geschoben, solange das Ziel rechnerisch noch erreichbar
bleibt.

## Wiedereintrittssperre

Endet eine laufende Vorab-Entladung, sperrt das System eine neue Vorab-Entladung
für `predump_reopen_block_s` (Standard 900 Sekunden). Das verhindert, dass der
SoC an der Zielkante durch Rundung flattert und die Vorab-Entladung ständig neu
anläuft. Als Zielkante gilt das Pre-Dump-Ziel; lief ein Verbraucher mit Landeband,
gilt dessen Unterkante.

Die Sperre endet vorzeitig, wenn der SoC über die Zielkante plus Wiedereintrittsabstand
steigt (`predump_reopen_soc_margin_pct`; Standard: Trajektorien-Hysterese
`pd_traj_hyst` von 0,7 Prozentpunkten plus 1,0 Prozentpunkte, mindestens aber
0,8 Prozentpunkte) oder wenn sich das Pre-Dump-Ziel um mehr als 0,7 Prozentpunkte
ändert (`predump_reopen_target_change_pct`). Ein Wert von 0 für
`predump_reopen_block_s` schaltet die Sperre ab.

## Verbraucherbudget

Freigegebene Verbraucher wie Wallbox, Wärmepumpe oder Heizstab können
Pre-Dump-Energie aufnehmen. Das Budget beschreibt dabei nicht "Leistung der
Wärmepumpe", sondern die gewünschte Entnahme aus dem Speicher. Wenn die Sonne
den Verbraucher bereits deckt, kann das reale Speicher-Entladen deutlich
kleiner sein als das angebotene Budget.

Aktuell gilt:

- Wallbox: Mindestleistung, Phasen und Fahrzeugfähigkeit werden beachtet. Ein
  BEV mit hoher Mindestleistung wird eher kurz und passend gestartet als über
  Stunden am unteren Rand getaktet. Pre-Dump in eine freigegebene Wallbox folgt
  der Einstellung und wird ausgeführt, auch wenn die Regelung den Zweck nicht
  kennt. Energetisch lohnt er sich vor allem, wenn das Fahrzeug vor der
  erwarteten PV-Spitze abfährt oder die Energie sonst aus dem Netz laden würde.
  Bleibt das Fahrzeug angesteckt und würde es die Mittagsspitze ohnehin direkt
  aus PV aufnehmen, verschiebt Pre-Dump nur Energie vom Hausspeicher ins
  Fahrzeug. Beim Entladen und späteren Wiederaufladen des Speichers gehen dabei
  zusammen grob 10 % verloren, und der Speicher durchläuft einen zusätzlichen
  Teilzyklus.
  Führt die neue Speicherregelung (experimentell) den Speicher, lädt das Auto
  im Pre-Dump mit vollem Strom: Sein Akkuanteil ist die maximale
  Entladeleistung abzüglich des Hausbedarfs, nicht die geplante mittlere
  Entladung. Das Pre-Dump-Ziel bleibt gleich und wird früher erreicht; es geht
  mehr Energie ins Auto und weniger ins Netz. Wärmepumpe, Heizstab und die
  Entladung ins Netz folgen weiter der geplanten Leistung. Unter der
  bestehenden Speicherregelung bleibt das Budget unverändert.
- Wärmepumpe: Der Energy Manager meldet die echte elektrische Leistung in die
  Ramdisk. Der Storage Manager übernimmt diese Leistung als `WP_Power` und
  zieht sie aus dem reinen Hausverbrauch heraus, damit sie im Pre-Dump nicht
  doppelt gezählt wird.
- Heizstab/Shelly: wird nur genutzt, wenn er ausdrücklich als Pre-Dump-Senke
  freigegeben ist.

Eine prognostizierte Wärmepumpe wird nicht als garantierter Verbraucher
angenommen. Gerade im Sommer läuft häufig nur Warmwasser, und der tatsächliche
Bedarf kann wegfallen.

### Landeband für laufende Verbraucher

Die Vorab-Entladung endet normalerweise am Pre-Dump-Ziel zuzüglich der
Trajektorien-Hysterese (`pd_traj_hyst`). Ist unter „Pre-Dump: freigegebene
Verbraucher“ mindestens ein Verbraucher (Wallbox, Wärmepumpe, Heizstab)
freigegeben und läuft er bereits (Last von mindestens 250 Watt,
`predump_consumer_active_w`, oder Verbraucherbetrieb im Zyklus davor), darf er bis
zu einer Unterkante unterhalb des Ziels weiterlaufen. Sie liegt höchstens
0,5 Prozentpunkte beziehungsweise 300 Wh unter dem Ziel
(`predump_consumer_landing_under_pct`, `predump_consumer_landing_under_wh`; es
gilt der kleinere Wert). Die Unterkante dieses zusätzlichen Pre-Dump-Budgets
liegt nie unter dem Pre-Dump-Minimum oder der Notstromreserve. An der
Unterkante endet die zusätzliche Pre-Dump-Zuteilung. Die Wallbox folgt ihren
vorhandenen Mindestlade- und Unterdeckungszeiten; dadurch kann der Akku noch
etwas unter die wirtschaftliche Landekante fallen, nie unter die Notstromreserve.

## Netzschutz während Pre-Dump

Während Pre-Dump verhindert ein Netzschutz vermeidbaren Netzbezug. Misst das System
mehr Netzbezug als den Totbereich `predump_pause_grid_guard_w` (Standard 120 Watt;
0 entfernt den Totbereich), fordert es mindestens den Netzbezug oberhalb des
Totbereichs plus 350 Watt als Entladeleistung an, höchstens bis zur maximalen
Entladeleistung. Der Totbereich pausiert Pre-Dump nicht. `predump_grid_guard_w`
stammt vom früheren Pre-Dump-Regler und wird im aktuellen Regler nicht ausgewertet.

## Abregelschutz: Netz-Dump ist integriert

Beim normalen Abregelschutz-Pre-Dump ist aktives Entladen ins Netz ein
integrierter Schutzpfad. Lokale Verbraucher haben Vorrang, aber wenn der
berechnete Restbedarf sonst nicht erreichbar ist, darf der Speicher als
Fallback ins Netz entladen. Das ist keine Komfortentscheidung, sondern Teil des
Abregelschutzes.

Der Netz-Dump ist begrenzt durch:

- verbleibende Zeit bis Kurvenstart,
- verbleibende Pre-Dump-Energie,
- maximale Entladeleistung,
- konfiguriertes Einspeiselimit und Abregelpuffer,
- live erkennbare Einspeisung und Batterieentladung.

Wenn das Netz bereits nahe an der Einspeisegrenze ist, darf Pre-Dump nicht
blind zusätzliche Leistung ins Netz drücken. Dann bleibt nur lokaler Verbrauch
oder ein späterer, kleinerer Fallback.

## Komfort-/Fixziel-Pre-Dump

Hard-Pre-Dump ist der optionale Komfort- beziehungsweise Fixziel-Modus für
Nutzer, die den Speicher bewusst bis zu einem festen Wert entladen wollen. Das
ist strenger als der normale dynamische Pre-Dump und dient nicht automatisch dem
Abregelschutz.

- Normaler Pre-Dump berechnet den nötigen Platz aus Prognose, Speicherstand,
  PV-Spitze, sicherem Headroom und Verbraucherannahme. Netz-Dump ist dort als
  Abregelschutz-Fallback integriert.
- Komfort-/Fixziel-Pre-Dump setzt ein festes Ziel und lässt die gewünschten
  Senken bewusst wählen: Wärmepumpe, Wallbox, Heizstab und optional Netz.
- Netz-Fallback im Komfortpfad ist eine Betreiberentscheidung. Ist er nicht
  erlaubt, wartet der Komfort-Dump auf freigegebene Verbraucher oder normalen
  Hausverbrauch und entlädt nicht aktiv ins Netz.

Typische Konstellationen:

- Warmwasser morgens aus Akkuenergie: Im Sommer soll die Wärmepumpe vor dem
  PV-Tag einmal bewusst laufen, damit morgens warmes Wasser bereitsteht. Dafür
  wird Wärmepumpe als Senke aktiviert und ein realistischer Ziel-SoC gesetzt,
  zum Beispiel nicht bis zum Pre-Dump-Minimum, sondern nur so weit, wie die
  Warmwasserladung voraussichtlich braucht.
- Auto morgens aus dem Akku nachladen: Wenn tagsüber keine Lademöglichkeit
  besteht oder das Auto vor der PV-Spitze wegfährt, kann die Wallbox als
  Komfort-Senke freigegeben werden. Das ist dann kein Abregelschutz, sondern
  eine bewusste Verschiebung von Akkuenergie ins Fahrzeug.
- Heizstab oder andere lokale Last nutzen: Wenn ein Betreiber elektrische Wärme
  bewusst bevorzugt, kann der Heizstab/Shelly als Senke dienen. Sinnvoll ist das
  nur mit einem Ziel-SoC, der die Nacht- und Notreserve respektiert.
- Netz als bewusster letzter Ausweg: Wer auch ohne lokale Last aktiv entladen
  will, kann im Komfortpfad Netz-Fallback erlauben. Das kann wirtschaftlich
  schlechter sein und sollte deshalb nicht automatisch aus einer Komfortabsicht
  folgen.

Komfort-/Fixziel-Pre-Dump ist für klare Betreiberwünsche gedacht, nicht als
Standardautomatik. Ein realistischer Ziel-SoC ist wichtiger als ein möglichst
tiefer Zielwert.

## Abregelschutz nach Pre-Dump

Nach Kurvenstart übernimmt der Abregelschutz, wenn tatsächlich Einspeise- oder
Wechselrichterdruck entsteht. Er ist ein harter Schutzpfad, aber nicht klebend:

- Die wirksame Grenze ist die konservativere aus konfiguriertem Einspeiselimit
  und live gemeldetem Derating-Limit.
- DC-Leistung oberhalb der Wechselrichterleistung zählt zum physikalischen
  Abregeldruck, wenn sie ohne Speicher nicht nutzbar wäre.
- Ohne echten Druck fällt die Regelung zur ruhigen Kurvenführung zurück.

Bei großen Verbrauchern wie einem 11-kW-BEV wird die reale Wallboxleistung
einbezogen. Wenn das BEV die AC-Leistung bereits aufnimmt, muss der Speicher
nicht zusätzlich dieselbe Leistung laden. Nur echte Exportgefahr,
Wechselrichterdruck oder Ladekurvenbedarf rechtfertigen eine Speicheranforderung.

## Aktive Headroom-Entladung nach Kurvenstart

Headroom-Entladung ist nicht Pre-Dump. Sie gehört zur laufenden
Kurven-/Abregelreserve und kann nach Kurvenstart kurze `DISCH`-Impulse setzen,
wenn alle Schutzbedingungen erfüllt sind:

- PV läuft bereits und es gibt Exportraum am Netzpunkt.
- Der SoC liegt oberhalb der aktuellen Kurven-Unterkante.
- Headroom-Reserve ist aktiv, aber echter Abregeldruck blockiert den Impuls
  nicht.
- Keine Wallbox- oder Kurvenladung hat Vorrang.
- Tageslimit und Mindestpause lassen einen weiteren Impuls zu.

Die sichtbaren Schalter und Grenzen sind:

- `storage_headroom_discharge_enable`: erlaubt oder verbietet aktive
  Headroom-DISCH-Impulse.
- `storage_headroom_discharge_daily_limit_pct`: Tageslimit in Prozent der
  Speicherkapazität. `10` bedeutet maximal 10 Prozent Batterieenergie pro Tag
  nur für Headroom-DISCH.
- `storage_headroom_discharge_cooldown_min`: Mindestpause nach einem aktiven
  Headroom-Impuls.

Wenn `storage_headroom_discharge_enable = 0` ist, darf Headroom weiter über
Ladegrenzen, Kurvenunterkante und Oberkante wirken. Es wird dann aber kein
aktiver Headroom-DISCH-Befehl mehr gesendet. Auf älteren 5.2.2-Systemen war
Pre-Dump aus noch nicht gleichbedeutend mit Headroom-Entladung aus; seit 5.2.2a
ist dieser Pfad deshalb separat konfigurierbar.

## Diagnose

Wenn ein Pre-Dump-Tag auffällig ist, sind diese Felder wichtig:

- `storage_plan.json`: `predump_dump_wh`, `predump_start_ts`,
  `predump_end_ts`, `predump_reason`
- `target_curve_meta`: `adaptive_headroom_available_wh`,
  `adaptive_headroom_required_wh`, `adaptive_headroom_buffer_wh`,
  `headroom_reserve_pressure_wh`, `headroom_reserve_source`,
  `curtailment_pressure_wh`, `curtailment_unavoidable_wh`
- Ladekurven-Modal: `frei / Reserve max`, `Pre-Dump x kWh` und Begründung
- Storage-Entscheidungen/R5: Regelbesitzer, Kurvenabstand, EMS-Limits,
  Verbraucherbudget, Netz-Dump-Fallback, `parallel_headroom_discharge`
- Wallbox-R5: echte Wallboxleistung, Budget, Stop-Grund
- Energy-R5: Wärmepumpenleistung und Mindesthaltezeit
- Config: `storage_headroom_discharge_enable`,
  `storage_headroom_discharge_daily_limit_pct`,
  `storage_headroom_discharge_cooldown_min`

Eine plausible Kurve endet morgens nicht am Pre-Dump-Minimum, sondern am
Kurvenstart/Morgenpuffer. Das Pre-Dump-Minimum ist nur die tiefste erlaubte
Reserve für aktive Vorab-Entladung.
