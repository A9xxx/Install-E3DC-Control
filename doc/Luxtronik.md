# Wärmepumpen-Integration für E3DC-Control

> [!NOTE]
> Dieses System unterstützt mehrere native Integrationen:
> 1. **Luxtronik 2.0 / 2.1** (Diese Datei)
> 2. **[IDM Wärmepumpen (Modbus-TCP)](IDM_Integration.md)**
> 3. **[Stiebel Eltron ISG / WPM (Live-Daten, experimenteller SG-Ready-Ausgang)](Stiebel_Eltron_ISG.md)**

Dieses Modul erweitert **E3DC-Control** um eine intelligente Steuerung für Wärmepumpen mit **Luxtronik 2.0 / 2.1** Regler (z.B. Alpha Innotec, Novelan). Es nutzt freigegebenes Budget aus Storage Manager, Pre-Dump oder Preislogik, um Warmwasser oder Heizung gezielt anzuheben ("Boost") und so Energie thermisch zu speichern.

---

## 1. Funktionen

*   **Budgetgeführte PV-/Preis-Steuerung:** Aktiviert den Boost-Modus der Wärmepumpe, wenn der Storage Manager, Pre-Dump oder ein explizites Preisfenster genügend Leistung freigibt.
*   **Batterie-Schutz:** Berücksichtigt den Ladestand (SoC) des E3DC-Hauskraftwerks, um die Batterie nicht leerzuziehen.
*   **Web-Interface:** Integration in das E3DC-Webportal mit Live-Status, COP-Berechnung und manueller Steuerung.
*   **Smart-Home-Schnittstelle:** Nutzt Modbus TCP zur Kommunikation mit der Wärmepumpe.
*   **System-Integration:** Vollständig in den E3DC-Control Installer, Status-Check und Rechte-Management integriert.

> **Update 4.9.3:** Das Frontend ergänzt wichtige Livewerte wie Sole Ein/Aus,
> Vorlauf/Rücklauf-Soll, Warmwasser-Soll und Energiezähler jetzt robuster
> direkt aus den Luxtronik-Daten, wenn die WebSocket-Zwischendatei einzelne
> Felder nicht enthält.

---

### PV-Boost nach einem Update

Für den automatischen Luxtronik-PV-Boost (`wp_type=0`) gibt es zwei
Betriebsarten. **Messwertgeführt: Istaufnahme und Wh-Kontingente** verwendet eine plausible
Startleistung und danach die gemessene Aufnahme. **Vollständige
Vorreservierung** erhält die bisherige strenge Energiezusage. Bestehende
Konfigurationen bleiben beim Update in ihrer bisherigen Betriebsart. Der
Wechsel erfolgt ausdrücklich im Config Editor unter **Peripherie › Verbraucher › Wärmepumpe › PV-Überschuss →
Luxtronik: PV-Automatik und Wolkenüberbrückung**.

Akku und Netz dürfen nur mit ausdrücklich eingeräumter Leistung und Energie
überbrücken. Fehlende Deckung lässt neue optionale PV-Starts warten. Normale
Heizung, Warmwasser-Zeitfenster und deren Schutzfunktionen bleiben unabhängig.
Die Installation selbst wird dadurch nicht blockiert.

Eine ungenutzte Startfreigabe wird nicht als Ende des Wärmebedarfs behandelt.
Heizung und Warmwasser besitzen getrennt zugeordnete Aufträge und
Rückmeldungen. Ein berechtigter Warmwasser-Timer verriegelt deshalb keinen
neuen Heizungsauftrag. Die PV-Sollwerte stehen für den Boost-Zeitraum; den
Verdichterstart entscheidet die Anlage mit ihrer eigenen Hysterese
(`wp_pv_hz_hysteresis_k`, `wp_pv_ww_hysteresis_k`). Im Messwertbetrieb wird keine
Startleistung reserviert. `wp_pv_start_wait_s` dient nur der Diagnose; der
Sollwert bleibt bei ausreichender PV-Deckung stehen. Erst die gemessene
Istaufnahme bindet Leistung im Verbraucherbudget.
Ein nie ausgespielter Auftrag wird erst nach der Wiedereinschaltsperre erneut
angeboten. Ein bestätigter Sollwert allein beweist keinen Verdichterlauf.
Nimmt eine Schutzfunktion einen bereits ausgespielten PV-Auftrag zurück, zum
Beispiel wegen fehlender oder ungültiger Daten, der Notstromreserve oder der
Hausanschlussgrenze, wird ein neuer PV-Start ebenfalls erst nach der
Wiedereinschaltsperre (`wp_restart_block_min`) angeboten, mindestens aber nach
10 Minuten. So wiederholt ein Schutzgrund, der sich direkt nach jedem Start
zeigt, Start und Rücknahme nicht im Minutentakt. Eine Rücknahme wegen
fehlender PV-Deckung startet diese Sperre nicht, auch nicht, wenn danach im
Nachlauf des Verdichters ein Schutzgrund auftritt, ebenso wenig ein Neustart
des Energy Managers nach einer bereits abgeschlossenen Rücknahme.
Der Boost selbst ist ein Latch wie eine SG-Ready-Freigabe: Die Saison bestimmt
die Kanäle (Winter Heizung und Warmwasser, Sommer Warmwasser, sofern der
Komfort-Timer das Ziel nicht ohnehin hält). Im Messwertbetrieb wird er in der
Saison ohne thermischen Startbedarf angefordert: Sobald der Storage Manager die
PV-Deckung bestätigt, stehen die Sollwerte (Winter Heizung und Warmwasser, Sommer
Warmwasser), bis die PV-Deckung länger als `wp_pv_boost_release_s` fehlt oder
eine Schutzfunktion greift; im reservierten Betrieb startet ihn ein thermischer
Bedarf nach Anlagenhysterese. Die Luxtronik regelt Verdichterstart und -stopp
intern; E3DC-Control hält das Angebot bis zu den unten beschriebenen Rücknahmebedingungen.

Im Luxtronik-Messwertbetrieb bleibt der PV-Sollwert auch nach Erreichen des
Ziels stehen, solange die PV-Voraussetzungen erfüllt sind. Die Wärmepumpe
stoppt ihren Verdichter selbst. Eine beim Lauf vorgemerkte fehlende Deckung
wird beim Verdichterstopp erneut geprüft; das 24-Stunden-Konto bleibt erhalten.
Kurze Anforderungsunterbrechungen ohne anderen Kanalbesitzer werden 45 Sekunden
entprellt. Besitzerwechsel, Nutzer-Aus und benannte Schutzfunktionen bleiben wirksam.

Für das Netzende zählt nur der gemessene WP-Netzanteil, höchstens der Netzbezug
abzüglich 200 W. Lückenbuchungen, Neustartintervalle, unsichere Uhr und alte
Buchungen ohne Messherkunft schließen nur die Brücke; sie beenden keinen Auftrag.
Bei kurzen Quellenlücken begrenzen gültige WP- und Bilanzmessungen die Buchung.
Bei Neustart oder langer Lücke bleibt die konservative Buchung erhalten.
Die WP-Leistung zählt in der Bilanz genau einmal. Ein erschöpftes Akku-
Wh-Kontingent sperrt die Akkubrücke, beendet den Boost aber nicht selbst.
Ein verbrauchtes positives Netz-Wh-Kontingent merkt bei weiterem echten
WP-Netzbezug die Rücknahme vor.

Steht die Akku- oder Netzstützung auf 0, zählt ein Akku- oder Netzanteil der
laufenden WP wie fehlende Sonne: Er beendet den PV-Boost erst nach der normalen
Wolkenfrist (`wp_pv_boost_release_s`) und frühestens nach der Mindestlaufzeit.
Kurze Wolken kosten so etwas Akku- oder Netzenergie, aber keinen Verdichterstopp.
Nach 60 Sekunden durchgehender Deckung beginnt die Frist neu; bei leerem Akku
kann wechselnde Bewölkung deshalb wiederholt Netzstrom kosten.

**Im Messwertbetrieb schützt die Mindestlaufzeit den Verdichter beim Ende
des Wh-Kontingents und auch bei gesperrter Unterstützung aus Netz oder Akku
(0 W oder 0 Wh).** Das positive Netzkontingent beendet frühestens nach dieser
Laufzeit und der zehnminütigen Haltezeit des Sollwerts. Das ist keine pauschale
Zusage für alle Abschaltpfade. Inselbetrieb, Hausanschlussgrenze und Gerätefehler wirken sofort; die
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

Nutzer-Aus beendet manuelle Aufträge, Preis-, Pre-Dump-, PV- und Tarif-Aufträge
sofort. Ein bereits laufender Verdichter behält für Warmwasser und Heizung seine Mindestlaufzeit.
„AUTO AUS“ wird vom laufenden Dienst eingelesen. Fehlt der aktuelle
Gerätestatus oder die Verdichterbeobachtung, bleibt der Mindestlaufhalt für
eigene positive Aufträge höchstens 60 Sekunden ab der letzten gültigen Beobachtung
bestehen. Wiederholte Abfragen verlängern die Frist nicht; eine neue gültige Probe
erneuert den Beleg. Danach wird der Auftrag zurückgenommen. Gerätefehler,
EVU-Sperre, Inselbetrieb, Hausanschlussgrenze und Uhrfehler wirken weiterhin sofort.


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

Kanäle und Ziele bleiben an den laufenden Auftrag gebunden. Ein Saisonwechsel
und geänderte PV-Ziele gelten ab dem nächsten Auftrag; zum Beenden die Automatik ausschalten. Ein laufender Verdichter beendet
zum Schutz der Wärmepumpe noch seine Mindestlaufzeit, auch beim Dienstneustart. Ein Komfort-Timer mit mindestens dem PV-WW-Ziel
übernimmt den WW-Kanal mit einer Sollwertschreibung. In der Historie stehen
Rücknahmegrund, gemessene und nicht gemessene Wh, der gezählte Netzanteil,
das Band, „Wallbox im Netzhalt“ und „Mindestlaufzeit schützt den Verdichter“.

### Warmwasser sofort (Nutzerbefehl)

Die Schaltfläche **1x WARM WASSER** auf der Wärmepumpen-Seite ist ein
Nutzerbefehl: Die Luxtronik erhält den externen Warmwasser-Sollwert
(SHI-Modus 1) mit der Boost-Solltemperatur der Saison (`WWS` im Sommer,
`WWW` im Winter, nie unter einem aktiven Timer-Sollwert) für höchstens
120 Minuten. Der Befehl gilt unabhängig vom
PV-Überschuss und vom Speicherbudget; der Storage Manager erhält den Bedarf
als manuellen Warmwasserauftrag und entscheidet nur über die Stützung aus dem
Speicher. Er endet regulär, sobald die Warmwasser-Zieltemperatur erreicht und
der Warmwasser-Zyklus beendet ist: Es wird einmal Warmwasser bereitet, danach
übernimmt wieder die Automatik. Die 120 Minuten sind dabei nur die
Obergrenze. Ebenso endet er durch **WW-SOFORT STOPPEN** oder einen
Schutzgrund (Hardware-/Quellenschutz, länger als fünf
Minuten fehlende Live-Daten oder Ferien-/Frostschutzmodus, wiederholte
Modbus-Schreibfehler, nicht übernommener Sollwert). Eine geplante
Quellen-Erholungspause unterbricht den Befehl nicht mehr; sie wartet, bis er
beendet ist. Fehlen gültige Temperaturwerte oder wurde kein Warmwasser-Zyklus
gemessen – etwa weil der Speicher schon warm war –, läuft der Befehl
unverändert bis zum Ablauf der Dauer. Eine Rücklesung mit
Modus 0 innerhalb von 60 Sekunden nach dem eigenen Befehl gilt als
Verarbeitungszeit; danach wird der Sollwert genau einmal erneut gesetzt und
bei erneutem Verlust der Befehl mit Grund beendet. Die Seite zeigt
„WW-Sofort aktiv bis HH:MM“ beziehungsweise den Endegrund; das Protokoll des
Wärmepumpen-Managers enthält je Start, Ende und Abbruch eine Zeile.
Hält eine Sperre den Befehl zurück, etwa die Wiedereinschaltsperre nach einer
Rücknahme, bleibt er angefordert und meldet sich als „unterbrochen, Neustart ab
HH:MM“; das Protokoll enthält dazu je Unterbrechung eine Zeile. Endet die
Sperre erst mit oder nach dem Befehl, lautet die Meldung „kein Neustart vor
Ablauf des Befehls“.
Ist die Wärmepumpen-Automatik ausgeschaltet oder ein manueller
Wärmepumpen-Boost aktiv, wird der Befehl nicht ausgeführt; die Seite zeigt dann
„WW-Sofort angefordert“, bis die Automatik wieder übernimmt oder die Dauer
abläuft. Setzt ein anderer Regelpfad den Warmwasserkanal zurück, wird der
Sollwert einmal erneut gesetzt (Protokollzeile, kein Fehler).

### Ausschalten und Grundzustand

„Automatik darf steuern“ ausschalten hat Vorrang vor automatischen Boosts.
E3DC-Control nimmt die Anforderung zurück und prüft die Rückmeldung der
Luxtronik:

- **Heizung:** SHI-Modus 0 beendet die externe Beeinflussung. Ein noch
  angezeigter alter Heizungs-Sollwert ist dann ohne Wirkung; es gelten die in
  der Luxtronik hinterlegten Werte.
- **Warmwasser:** Der externe Boost wird auf den Grundzustand zurückgenommen.
  Das ist SHI-Modus 1 mit der konfigurierten Warmwasser-Untergrenze `ww_eco`,
  mit der auch der Software-Timer außerhalb seines Zeitfensters arbeitet
  (Standard 35 °C; ein bereits konfigurierter Wert bleibt maßgeblich). Die
  Untergrenze ist eine Temperatureinstellung, kein Verdichter-Aus-Befehl.

Eine Rücknahme braucht keine Bestätigung des vorherigen Auftrags. Weicht die
Rückmeldung ab, wird sie im Abstand von 60 Sekunden höchstens dreimal gesendet.
Bleibt der Grundzustand unbestätigt, erscheint auf der Wärmepumpenseite ein
Alarm; eingerichtete Benachrichtigungen melden ihn zusätzlich. Der Alarm
behauptet weder einen erfolgreichen Reset noch einen Verdichterstillstand.
Kommt beim Start eines Boosts nur der Modus an, aber nicht der Sollwert, wird
der Sollwert zurückgelesen und begrenzt erneut gesendet; bleibt er aus, wird
der Auftrag auf dieselbe Weise zurückgenommen.

Nach einem Schutzentzug gilt eine Wiedereinschaltsperre von mindestens zehn
Minuten. Nach zwei Entzügen aus demselben Geräteschutzgrund bleibt der
PV-Boost bis zum nächsten Tag gesperrt; der Grund wird angezeigt.
Automatik-Aus startet ebenfalls die konfigurierte Wiedereinschaltsperre.

E3DC-Control meldet die Wiedereinschaltsperre auf Informationsstufe nur,
wenn sie einen ansonsten freigegebenen PV-Boost-Start verzögert. Andernfalls
bleibt der Hinweis auf Debug-Stufe. Die Sperre beträgt ab Werk 20 Minuten
und ist konfigurierbar.

Die Wiedereinschaltsperre (`wp_restart_block_min`) zählt ab dem gemessenen
Verdichterstillstand, nicht ab der Rücknahme des Sollwerts. Das gilt für
PV-, Preis- und Nutzeraufträge gleich. Ist der Verdichterzustand nicht
messbar, zählt sie ab dem späteren Zeitpunkt aus bestätigter Rücknahme und
letztem bekanntem Stillstand. Nach einem Neustart des Energy Managers zählt
sie, bis wieder ein Stillstand gemessen ist, ab dem spätesten bekannten
Zeitpunkt aus Rücknahme und gespeichertem Stillstand; lief der Verdichter beim
Speichern, frühestens ab dem Speicherzeitpunkt. Zusätzlich sperrt jede Rücknahme den
Kanal ab ihrem Zeitpunkt für `wp_restart_block_min`, nach einem Schutzentzug
für mindestens zehn Minuten. Ein neuer Start wartet bis zum späteren der
beiden Enden.

### Aussetzer der E3DC-Livedaten

Fehlen die E3DC-Livedaten oder sind sie ungültig (Datei fehlt, älter als
15 Sekunden oder ohne gültigen RSCP-/Netzpunktvertrag), nimmt der Energy
Manager einen laufenden Auftrag nicht sofort zurück:

- Nutzeraufträge (**1x WARM WASSER**, manueller Boost) und der
  Warmwasser-Timer laufen bis zu fünf Minuten weiter.
- Automatische Aufträge aus freigegebenem Budget (PV-Überschuss, Preis,
  Pre-Dump) laufen bis zu 45 Sekunden weiter, so lange wie die Zusage der
  Speicherregelung gilt.

Die Frist beginnt mit dem ersten ungültigen Zyklus; ein gültiger Zyklus
beendet sie. Während der Lücke startet kein neuer Auftrag, und kein Sollwert
wird angehoben. Nach Ablauf der Frist wird der Auftrag wie bei jedem
Schutzentzug zurückgenommen (Grund `invalid_control_data`, danach gilt die
Wiedereinschaltsperre). Nach einem Neustart des Energy Managers oder dem Ende
eines Standbys als HA-Slave gilt die Frist erst wieder, wenn einmal gültige
Daten vorlagen; ein Neustart mitten in einer Lücke verlängert sie nicht.
Nutzer-Aus und Notstromreserve nehmen den PV-Auftrag zurück; der laufende
Verdichter behält seine Mindestlaufzeit. Eine gesperrte Quelle verhindert
weitere Unterstützung. Inselbetrieb, Hausanschlussgrenze, Gerätefehler, eine
gestörte Uhr und fehlende oder veraltete Luxtronik-Statusdaten wirken sofort. Die unabhängige
Sicherheitsabschaltung (Ladestand unter `min_soc` minus 5 Prozentpunkte oder
30 Sekunden zusammenhängend frischer WP-Netzanteil (ohne frische WP-Einzelmessung: gesamter Netzbezug abzüglich 200 W) über 2.500 W, im Tariffenster für Tarifaufträge und den
Tarifstart über dem eingetragenen elektrischen Profilwert, mindestens 2.500 W) greift,
sobald gültige Daten sie belegen; der SoC-Teil greift ohne Wartezeit, ein
laufender Verdichter behält bei aktivem Taktschutz aber seine Mindestlaufzeit;
ein fehlender Ladestand zählt nicht als 0 %. Für Tarifaufträge mit Beleg der
Speicherregelung gilt der SoC-Teil nicht (Abschnitt „Tariffenster-Heizen“). Die Fehlermeldung im Protokoll nennt den Grund: Datei fehlt, Alter in
Sekunden oder ungültiger Vertrag.

### Netzboost (experimentell)

Der Netzboost ist standardmäßig ausgeschaltet. Der Schalter `price_boost_enable`
heißt im Konfigurationseditor „Experimentellen Netzboost aktivieren“. Er
schaltet den vorhandenen **Negativpreis-Boost** für die Luxtronik frei.
Günstige, aber positive Preisfenster lösen keinen Boost aus. Der Schalter
allein startet nichts: Zusätzlich werden ein Börsentarif mit gültigem
Negativpreisfenster, Wärmebedarf und eine aktuelle Zusage der Speicherregelung
benötigt.

Für einen begleiteten Test:

1. Wärmepumpen-Automatik einschalten und die angezeigten Messwerte prüfen.
2. Im Tarifbereich den gemeinsamen Negativpreis-Boost und bei der Wärmepumpe
   „WP für Negativpreis-Boost freigeben“ einschalten.
3. „Experimentellen Netzboost aktivieren“ einschalten.
4. Während eines Negativpreisfensters Sollwert, SHI-Rückmeldung,
   Verdichterstatus und tatsächliche Leistung beobachten. Fehlender
   Wärmebedarf oder eine verweigerte Speicherzusage müssen einen Start
   verhindern.
5. Zum Beenden den Schalter wieder ausschalten; ein laufender Auftrag wird nach
   seiner geschützten Mindestzeit zurückgenommen. Sofort endet jede
   automatische Anforderung mit „Automatik darf steuern“ aus.

## 2. Voraussetzungen

*   **Wärmepumpe:** Luxtronik 2.0 oder 2.1 Steuerung.
*   **Netzwerk:** Die Wärmepumpe muss per LAN im selben Netzwerk wie der Raspberry Pi erreichbar sein.
*   **Modbus:** Das Modbus-Protokoll muss an der Wärmepumpe freigeschaltet sein (Standard-Port 502).
*   **E3DC-Control:** Eine funktionierende Installation von E3DC-Control.

---

## 3. Installation

Die Installation erfolgt bequem über den zentralen Installer.

1.  Starte den Installer auf dem Raspberry Pi:
    ```bash
    export E3DC_INSTALL_PATH="/absoluter/pfad/zur/installation"
    test -f "$E3DC_INSTALL_PATH/e3dc-setup"
    bash "$E3DC_INSTALL_PATH/e3dc-setup"
    ```

2.  Im Hauptmenü **7) Expertenmenü** öffnen und wählen:
    *   **41) Energy Manager (Wärmepumpe, Heizstab & Lademanagement)**, dort als Wärmepumpen-Typ **0) Luxtronik**

3.  Der Assistent führt dich durch die Einrichtung:
    *   Installation der Python-Abhängigkeiten (`luxtronik`, `requests`).
    *   Einrichtung des Systemdienstes (`energy_manager`).
    *   Abfrage der Konfigurationswerte (IP-Adresse, Grenzwerte).

---

## 4. Konfiguration

Die Konfiguration ist in V4 zentral in **`data/e3dc_v4.json`** gespeichert. Alte `config.lux.json` oder `e3dc.config.txt` Dateien werden beim Update/Migration nur noch als Quelle übernommen.

Die Bearbeitung erfolgt am einfachsten über das **Web-Interface** (Config Editor).

**Pfad:** `/var/www/html/data/e3dc_v4.json`

### Wichtige Parameter (in e3dc_v4.json)

| Parameter | Beschreibung | Standard |
| :--- | :--- | :--- |
| `luxtronik_ip` | IP-Adresse der Wärmepumpe im lokalen Netzwerk. | `0.0.0.0` (nicht konfiguriert) |
| `grid_start_limit` | Negativ eintragen (Einspeisung). Für die Zuteilung zählt der Betrag der benötigten Freigabe aus dem freien Verbraucherbudget nach Akkuladung, nicht die Einspeisung am Netzpunkt. Die Zuteilung benötigt mindestens 1500 W. Ein kleinerer Betrag ermöglicht keinen Start. Verbraucherprioritäten gelten weiterhin. Kein Ersatz für die maximale elektrische Geräteaufnahme. | `-3500` |
| `min_soc` | Mindest-Ladestand der Hausbatterie für neue Boost-Starts. Im Tariffenster gilt er nicht, solange die Speicherregelung belegt, dass der Akku die Wärmepumpe nicht speist (Abschnitt „Tariffenster-Heizen“). Die physische Notstromreserve wird zusätzlich geschützt; an ihr sperrt die Speicherregelung die Akkuentladung, ein Tarifauftrag läuft dann aus dem Netz. | `80` |
| `manual_boost_min_soc` | Mindest-Ladestand der Hausbatterie für den Start eines manuellen Boosts. Sinkt er während eines laufenden Boosts darunter, endet der Auftrag, und ein laufender Verdichter behält seine Mindestlaufzeit. Das gilt für Luxtronik (dort zusätzlich mit Signalhaltezeit) und ebenso für iDM, Dimplex, Stiebel-ISG und SG-Ready-Kontakte. Unter `min_soc` minus 5 Prozentpunkte gilt dieselbe Mindestlaufzeit. Sofort endet der Boost bei stehendem Verdichter, ohne frische Verdichtermessung, im Notstrom- oder Inselbetrieb, bei der Netzgrenze der Sicherheitsabschaltung und bei zu kalter Wärmequelle. Ein Start setzt einen Ladestand von mindestens `manual_boost_min_soc` und mindestens `min_soc` minus 5 Prozentpunkte voraus. Ein fehlender Ladestand zählt nicht als 0 %. | `25` |
| `heizgrenze_temp` | Außentemperatur-Grenze in °C zwischen Sommer- und Winterbetrieb. | `10.0` |
| `wws` | Warmwasser-Sollwert im Boost-Modus im Sommer. | `50.0` |
| `www` | Warmwasser-Sollwert im Boost-Modus im Winter. | `48.0` |
| `hz` | Absoluter Heizungs-Sollwert für den Rücklauf während des Boosts. | `32.0` |
| `luxtronik_pause_setpoint_c` | Rücklauf-Sollwert für die weiche SHI-Sollwertsperre. EMS-Sicherheitsbereich 15 bis 22 °C; keine echte EVU-/SG-Ready-Sperre. | `20.0` |

### PV-Automatik und Überbrückung

Für die normale Einrichtung genügt die Wahl **Messwertgeführt:
Istaufnahme und Wh-Kontingente**. Danach die erlaubten Quellen auswählen und eine
**Voreinstellung übernehmen**. Die Vorschau nennt vorab alle vier Werte,
die übernommen werden. Erst das Speichern aktiviert die Änderungen.
Das Öffnen der Seite, ein Betriebsartwechsel oder die Auswahl einer
Voreinstellung verändert vorhandene Quellenwerte nicht automatisch.

| Voreinstellung | Akkuenergie in 24 Stunden | Netzenergie in 24 Stunden |
| :--- | ---: | ---: |
| Kurz | 500 Wh | 50 Wh |
| Normal | 1.000 Wh | 100 Wh |
| Großzügig | 2.000 Wh | 200 Wh |

Nur ausdrücklich ausgewählte Quellen werden beim Übernehmen freigegeben.
Für den Akku schlägt die Bedienung den elektrischen Profilwert, ersatzweise
die Startleistung vor; für eine erlaubte Netzüberbrückung 1.000 W. Aktuelle
Speicher-, Reserve- und Hausanschlussgrenzen begrenzen diese Werte zusätzlich.
Die Voreinstellungen sind veränderbare Projektwerte, keine Hersteller- oder
Normvorgaben. Eine universell passende Energiemenge gibt es wegen
unterschiedlicher Anlagenleistung, Modulation und Laufzeit nicht.

**Feinabstimmung: Start, Quellen und Verdichterschutz** enthält die selten
benötigten Einzelwerte. Ein Wechsel zur messwertgeführten Regelung behält
die Werte bei, ändert aber bewusst die Bedeutung positiver Wh-Kontingente:
Sie können während einer bestätigten Mindestlaufzeit überschritten werden.
Wer eine absolute Energiezusage benötigt, behält die vollständige
Vorreservierung bei.

| Parameter | Bedeutung | Standard |
| :--- | :--- | :--- |
| `wp_pv_control_mode` | `measured`: Istaufnahme und Wh-Kontingente; `reserved`: vollständige Vorreservierung. | `reserved` |
| `wp_pv_start_power_w` | Erwartete elektrische Startleistung. `0` übernimmt den Betrag von `grid_start_limit`, ersatzweise 3.500 W; ein positiver Profilwert begrenzt den Startwert. | `0` |
| `wp_pv_max_power_w` | Elektrischer Profilwert innerhalb der WP-Messgrenze. Im Messwertbetrieb optional; `0` bedeutet unbekannt. Bei Vorreservierung ist ein belegter Maximalwert erforderlich. | `0` |
| `wp_pv_battery_max_w` | Erlaubte Akku-Überbrückungsleistung in W. `0` gibt nichts frei; bei Wolken gilt nur die Wolkenfrist. | `0` |
| `wp_pv_battery_limit_wh` | Akkuenergie für PV-Überbrückung in den jeweils letzten 24 Stunden. `0` gibt nichts frei; bei Wolken gilt nur die Wolkenfrist. | `0` |
| `wp_pv_grid_max_w` | Erlaubte Netz-Überbrückungsleistung in W. `0` gibt nichts frei; bei Wolken gilt nur die Wolkenfrist. | `0` |
| `wp_pv_grid_limit_wh` | Netzenergie für PV-Überbrückung in den jeweils letzten 24 Stunden. `0` gibt nichts frei; bei Wolken gilt nur die Wolkenfrist. | `0` |
| `wp_min_runtime_min` | Geschützte Verdichterlaufzeit ab bestätigtem physischem Start. | `30` |
| `wp_restart_block_min` | Wiedereinschaltsperre ab dem gemessenen Verdichterstillstand, für alle Startwege gleich; nach einem Neustart bis zum nächsten gemessenen Stillstand ab dem spätesten bekannten Zeitpunkt aus Rücknahme und gespeichertem Stillstand; ohne messbaren Verdichterzustand ab dem späteren Zeitpunkt aus Rücknahme und letztem bekanntem Stillstand. Zusätzlich sperrt jede Rücknahme den Kanal ab ihrem Zeitpunkt für diese Dauer, nach einem Schutzentzug mindestens 10 Minuten, auch bei `0`. Maßgeblich ist das spätere Ende. | `20` |
| `pv_boost_delay` | Dauer der stabilen PV-Startqualifikation vor einer verbindlichen Startzuteilung in Sekunden. | `30` |
| `wp_pv_reaction_s` | Reaktionsfrist für Messung, Kommunikation und wirksame Lastanpassung in Sekunden. | `30` |
| `wp_pv_start_wait_s` | Diagnosefrist für den tatsächlichen Verdichterstart; mindestens 600 Sekunden. Im Messwertbetrieb keine Startreservierung und kein Entzug des gehaltenen Sollwerts durch Fristablauf. | `600` |
| `wp_pv_handoff_timeout_s` | Frist für die bestätigte Übergabe von Wallboxleistung in Sekunden; nur bei Wallbox-Vorrang eine Vorbedingung des Sollwerts. | `120` |
| `wp_pv_hz_hysteresis_k` | Schalthysterese der Anlage für die Heizung in Kelvin; Heizbedarf gilt ab Rücklauf unter PV-Sollwert minus Hysterese. | `3.5` |
| `wp_pv_ww_hysteresis_k` | Schalthysterese der Anlage für Warmwasser in Kelvin. | `8` |
| `wp_pv_boost_release_s` | Wolkenüberbrückung des PV-Boosts: Ohne Verdichterlauf muss die PV-Deckung die Startleistung tragen. Bei laufendem Verdichter genügt die Deckung ohne Netzbezug und Kurvendefizit. Beim Halten eines gesendeten Boosts, auch vor dem Verdichterstart, darf das Kurvendefizit entfallen, wenn die vorsichtige Restprognose Akkuziel und Wärmebedarf einschließlich Reserve deckt. Die Reserve umfasst auch die WP-Energie für die Überbrückung (höchstens 300 s). Erst 60 s durchgehende Deckung setzen die Defizitfrist zurück. Fehlt die jeweilige Voraussetzung länger als diese Frist, wird die Rücknahme angefordert; die Mindestlaufzeit bleibt wirksam. Verdichterstopp oder erreichte Temperatur beenden den Boost nicht. | `300` |

Der elektrische Profilwert ist keine thermische Heizleistung. Er beschreibt
die WP-Messgrenze einschließlich dort erfasster Pumpen und möglicher
Zusatzheizung. Nicht erfasste Pumpen verbleiben in der Hauslast; jede Leistung
wird genau einmal bilanziert. Im Messwertbetrieb toleriert die
Plausibilitätsprüfung Abweichungen bis zum größeren Wert aus 100 W und 5 %
des Profils. Das berücksichtigt begrenzte Messauflösung und einen gerundeten
Profilwert; es ist keine Herstellerfreigabe. Die Istaufnahme wird vollständig
gezählt und keine Hardware- oder Quellengrenze angehoben.

Eine bewusst niedrige Akku-Leistungsfreigabe kann eine zusätzliche
Leistungsreserve erfordern: Die freie E3DC-Automatik könnte bei einem
Lastsprung zunächst mehr Akkuenergie einsetzen als erlaubt. Wird sie deshalb
über den flüchtigen Speicherausgang begrenzt, darf die Regelung keine
zusätzliche sofortige Akkuantwort voraussetzen. In diesem Fall wartet ein
Start auf genügend freie Leistung; auch während des Betriebs kann weniger
Restleistung für die Wallbox verfügbar sein. Der Regler ändert dafür keine
permanenten E3DC-Leistungseinstellungen.

E3DC-Control behandelt die SHI-Vorgaben für Heizung (`10000/10001`),
Warmwasser (`10005/10006`) und Zirkulation (`10070`) als flüchtige
Betriebsvorgaben. Der Wärmepumpen-Manager schreibt sie über eine gemeinsame
Verbindung nacheinander. Für die Rücknahme der Heizungsanforderung sendet er
Modus 0.

#### Messwertgeführt mit Wh-Kontingenten

Vor dem Start muss ausreichend Überschuss für den Startwert qualifiziert
sein. Eine ausgeschaltete WP mit 0 W Aufnahme begründet keinen kostenlosen
Start. Zusätzlich prüft der Regler Quellenleistung und einen kurzen
Reaktionspuffer für die tatsächlich erlaubte Akku- und Netzunterstützung,
höchstens für den elektrischen Profilwert beziehungsweise Startwert. Die
verbleibenden Wh begrenzen die mögliche Quellenleistung während der
Reaktionsfrist. Dieser Puffer erzeugt keine zusätzliche Startschwelle:
Die eingestellte Startleistung muss über die Startverzögerung qualifiziert
und vollständig aus dem zugeteilten PV-Überschuss gedeckt sein. Auch ohne
freigegebene Überbrückung ist dieser PV-Start möglich. Akku oder Netz dürfen
fehlende PV-Startleistung nicht ersetzen.

Beispiel: Bei 5.500 W Profil, aktuell gesperrter Akkuhilfe, 1.000 W erlaubter
Netzhilfe und 60 Sekunden Reaktionsfrist beträgt der Quellenpuffer 16,7 Wh.
Bei 3.500 W eingestellter Startleistung benötigt der Start 3.500 W zugeteilten
PV-Überschuss nach der eingestellten Verzögerung. Bleiben beispielsweise nur
10 Wh Netzenergie, sinkt die erlaubte Netzhilfe für diese Frist auf 600 W.
Startverzögerung und Reaktionsfrist sind getrennte Einstellungen.

Das Budget ist keine unmittelbare Leistungsdrossel des Verdichters. Nach
einem PV-Einbruch wird die mögliche Hilfe aus aktuellen Quellen, Restenergie
und Leistungsgrenzen neu berechnet; Mindestlaufzeit und Quellenentzug
bleiben berücksichtigt. Der kurze Puffer ist keine Zusage, einen vollständigen
PV-Ausfall über die gesamte Mindestlaufzeit aus Akku und Netz zu versorgen.

Nach dem bestätigten Start bestimmt die tatsächliche Aufnahme das laufende
Budget. Beispielsweise verbleiben bei 2.000 W verfügbarer Leistung und
1.500 W WP-Aufnahme 500 W für nachrangige Verbraucher, soweit Quellenreaktion
und übrige Schutzgrenzen dies erlauben. Die Wh-Kontingente führen die
zugeordnete Akku- und Netzüberbrückung sowie gesondert erkennbare konservative
Lückenbuchungen: 300 W für zehn Minuten sind 50 Wh. Der zusätzliche gemessene
Anteil enthält nur belegte Entnahme; erwartete Leistung ist kein Messwert.

Im Messwertbetrieb schließt ein verbrauchtes Wh-Kontingent die betreffende
Brücke. Nur gemessener, weiter bestehender WP-Netzbezug kann bei verbrauchtem
positivem Netzkontingent das Ende nach Mindestlaufzeit und zehn Minuten Sollwerthalt auslösen;
das Akkukonto beendet nichts. Bei PV-Deckung bleibt das Sollwertangebot stehen.
Im Reservierungsbetrieb bleibt das bisherige Verhalten erhalten: Erreicht ein
positives Wh-Kontingent seine Grenze, wird das Boost-Ende vorgemerkt und nach
der geschützten Laufzeit ausgeführt. Die Wärmepumpe darf ihren Takt selbst beenden.
Eine Quelle auf `0 W` oder `0 Wh` gibt keine Unterstützung frei. Im
Messwertbetrieb endet der Boost bei fehlender Sonne dann nach der Wolkenfrist,
frühestens nach der Mindestlaufzeit.
Die bestehenden Nutzer-, Geräte-, Reserve-, Daten- und Leistungsgrenzen bleiben
unverändert. Insbesondere bleibt der entprellte Netzstopp über 2.500 W WP-Netzanteil (ohne frische WP-Einzelmessung: gesamter Netzbezug abzüglich 200 W) unabhängig. Ein fehlender bestätigter
Verdichterstart begründet keine unbegrenzte Verlängerung der Energiezusage.

Kommt nach einer Wolke ausreichend Überschuss zurück, kann eine allein
wetterbedingte Rücknahme entfallen. Ein bereits erreichtes Wh-Kontingent
wird dadurch nicht wieder frei. Die Rücknahme des Boost-Signals beweist
keinen physischen Verdichterstopp; ein weiterlaufender Verdichter und eine
noch ungeklärte Startwirkung bleiben berücksichtigt. Die normale
Wärmepumpenregelung entscheidet weiter über ihren Wärmebedarf.

#### Vollständige Vorreservierung

Diese Betriebsart reserviert vor einem optionalen Start Energie für die
maximale Geräteaufnahme während Mindestlaufzeit, Startwartefrist und
Reaktionsfrist. Die konfigurierten Quellen müssen diese Zusage auch bei
ausfallender PV tragen können. Erwarteter Sonnenschein ersetzt die Deckung
nicht. Ist sie unzureichend, wartet der zusätzliche PV-Start.

#### Anzeige und dauerhafte Energiekonten

Die rechnerische Konfigurationsprüfung zeigt den **zuletzt geprüften
gespeicherten Stand**, keine aktuelle Startfreigabe. Der erforderliche
Puffer hängt von der Betriebsart ab. Pro Quelle begrenzen sowohl das
Wh-Kontingent als auch die erlaubte Leistung während derselben Frist die
rechnerische Abdeckung. Aktuelle Quellenleistung, Reserve und bereits
verbrauchte oder gebundene Energie werden zur Laufzeit zusätzlich geprüft.
Nach einer Eingabeänderung wird die bisherige Aussage als noch nicht
aktualisiert gekennzeichnet. Nach dem Speichern die erneute Prüfung durch
die laufende Regelung abwarten und die Seite neu laden.

Im Messwertbetrieb ergänzt ein beim Laden frischer Stand der Wh-Kontingente den
Verbrauch, das Restkontingent, einen möglichen Überlauf und die verbleibende
Verdichterschutzzeit. Ohne frische, gültige Daten erscheinen keine erfundenen
Nullwerte. Für einen neuen Stand die Seite neu laden.

Spätere Einspeisung erstattet verbrauchte Wh nicht. Das rollierende
24-Stunden-Kontingent wird weder um Mitternacht noch durch Wolkenwechsel,
HZ-/WW-Wechsel, Betriebsartwechsel, Prioritätswechsel oder Dienstneustart
zurückgesetzt. Nach geklärtem Zyklusende wird nur ungenutzte Reservierung
freigegeben. Ungültige Messungen erzeugen keine kostenlose Energie.

Das Energiekonto und möglicherweise noch wirksame PV-Kanalaufträge werden
getrennt und privat gespeichert. Neue Zusagen werden vor ihrer Freigabe
gesichert. Nach einem Neustart wird das letzte gültige Energiekonto fortgeführt.
Unbekannte Ausfallzeiten werden mit getrennten konservativen Obergrenzen für
Akku- und Netzenergie gebucht. Fehlt ein vertrauenswürdiges Konto, gelten die
Wh-Kontingente zunächst als verbraucht. Es gibt kein zusätzliches Sperrfenster:
Mit der ersten gültigen Zeit- und Messprobe ist PV-Betrieb ohne Überbrückung
wieder möglich. Bei plausibler Systemuhr wird die tatsächlich vergangene Ausfallzeit gebucht,
auch im Docker-Container und unabhängig vom Zeitdienst. Die Wanduhr muss ab 2020
liegen und zur Bootzeit und monotonen Zeit passen; ein Rücksprung vor den
gespeicherten Zeitanker ist unzulässig. Ein Synchronisationsmarker ist nicht nötig.
Widersprüchliche Uhrdaten verhindern neue PV-Aufträge nur so lange, wie sie
widersprüchlich sind. Mindestlaufzeit und
Mindeststillstand bleiben erhalten. Normale Heizung und berechtigte
Warmwasser-Zeitfenster bleiben unabhängig. Private Kontodateien nicht als
vermeintliche Reparatur löschen.

Die Fristen sind EMS-Einstellungen, keine garantierten Herstellerzeiten.
Die AIT-SHI-Anleitung empfiehlt für PV-Betrieb eine Ausschaltverzögerung.
Eine dort beschriebene weiche Leistungsbegrenzung kann bei entsprechender
Temperaturabweichung übergangen werden und ist daher keine harte elektrische
Obergrenze. Daraus folgt keine allgemeingültige Vorgabe für Wh-Kontingente.
[AIT-SHI-Anleitung, Seiten 5 und 16](https://files.ait-group.net/FILES/Alpha-InnoTec/Betriebsanleitungen/01%20Waermepumpen/05%20Regler/Zubehoer/83026900aDE_SHI.pdf)

---

## 5. Funktionsweise

### Der Hintergrunddienst (`energy_manager.py`)
Das Skript läuft als Systemd-Service (`energy_manager`) im Hintergrund.

1.  **Zyklus:** Der Energy Manager bewertet Wärmebudget und Gerätezustand in einem kurzen Regelzyklus. Live-Telemetrie kommt primär aus dem Luxtronik-WebSocket; die für Schutzentscheidungen nötigen physischen Zustände werden über dieselbe dauerhaft offene Modbus-Sitzung gelesen.
2.  **Entscheidung:**
    *   Liegt ein gültiger Besitzer vor, z.B. Pre-Dump, Preisfenster oder freigegebenes Wärmebudget aus dem Storage Manager?
    *   Sind Mindestlaufzeit, Komfortgrenzen, Warmwasser-/Heizgrenzen und Schutzwerte erfüllt?
    *   -> **Boost AN** (Warmwasser-Soll wird erhöht, ggf. Heizung angehoben).
3.  **PV-Freigabe und Rücknahme bei Luxtronik:**
    *   Bei WP-Vorrang erhält nutzbarer Wärmebedarf zuerst eine abgesicherte Freigabe; der Sollwert wartet nicht auf die Wallbox-Absenkung. Die Wallbox nutzt den tatsächlich nicht angenommenen Rest und passt ihren Ladestrom an. Führt die Wallbox den Speicherausgang (Ladegrenze), wird die Quellenbindung der WP als Entladegrenze in diesen Rahmen gelegt statt ihn durch einen IDLE-Ausgang zu verdrängen.
    *   Bei Wallbox-Vorrang beginnen neue optionale WP-Starts aus dem verbleibenden Rahmen. Ein bereits geschützter Verdichter behält seine gebundene Deckung.
    *   Fällt der Überschuss weg, tragen erlaubte Akku-/Netzquellen den geschützten Übergang. Die Rücknahme wartet auf das Ende der Mindestlaufzeit und der noch wirksamen Signalhaltezeit.
    *   Das Wh-Kontingentende beendet im Messwertbetrieb erst nach der Mindestlaufzeit; bei Unterstützung auf 0 gilt zusätzlich die Wolkenfrist. Nutzer-Aus und Notstromreserve nehmen den Auftrag zurück, während die Mindestlaufzeit zu Ende läuft. Inselbetrieb, Hausanschlussgrenze und Gerätefehler bleiben sofort wirksam; die SoC-Sicherheitsabschaltung greift nach der Mindestlaufzeit. Der Netzstopp verlangt 30 Sekunden zusammenhängend frischen WP-Netzanteil (ohne frische WP-Einzelmessung: gesamter Netzbezug abzüglich 200 W) über 2.500 W (siehe „Messwertgeführter PV-Boost“).

Heizung und Warmwasser teilen sich denselben Verdichter und werden elektrisch
nur einmal bilanziert. Ein zulässiges normales Warmwasser-Zeitfenster benötigt
keinen PV-Boost. Dessen Rückmeldung darf einen unabhängigen Heizungsauftrag
nicht als bereits ausgeführt bestätigen. Die interne Luxtronik darf ihren
Takt bei erreichtem Ziel selbst beenden; der Regler erhöht keine Temperaturen,
um eine Mindestlaufzeit künstlich zu erzwingen.

Nach einem Boost-Auftrag wartet der Regler auf die Rückmeldung des erhöhten
Sollwerts. Ein noch gemeldeter Normalwert bestätigt in dieser Phase keinen
externen Entzug. Erst nach bestätigter Übernahme gilt eine Rückkehr zum
Normalwert als externer Entzug; die Regelung stellt das Boost-Ziel dann
nicht selbstständig wieder her. Eine eigene Rücknahme bleibt auch ohne
vorherige Übernahmebestätigung möglich, etwa bei Nutzer-Aus oder nach
Ablauf der bestehenden Befehls- und Schutzfristen.
Ein bei Storage bereits bestätigter Abschluss desselben Auftrags wird nach
einem Neustart übernommen, auch wenn der Kanal inzwischen einer anderen
Steuerung gehört oder die gesicherte Rückmeldung aus einer älteren Version den
Entzug nicht enthält. Storage bestätigt den Abschluss erst nach einem mit
frischen Daten bestätigten Entzug und ruhendem Verdichter; solange Storage den
Zyklus noch besitzt, bleibt der Auftrag offen. Eine vorhandene externe
Startsperre bleibt dabei bestehen.
Ein bestätigter Entzug bleibt für denselben Auftrag bestätigt. Setzt danach
eine andere Steuerung den Kanal wieder auf den externen Sollwert, etwa
Preis-Boost, Pre-Dump oder Quell-Erholung, auch nach einem Neustart des Energy
Managers, gilt der PV-Auftrag nicht wieder als offen. Er hält dann weder das
Ende dieser Steuerung noch einen späteren PV-Boost auf.

Startqualifikation, Leistungsübergabe und Befehlsprüfung besitzen getrennte
Fristen. Die 25 Sekunden für die Befehlsprüfung beginnen erst mit dem
tatsächlich gesendeten WP-Auftrag. Vorher muss eine erforderliche Absenkung
der Wallboxleistung tatsächlich sichtbar sein. Ein Phasenwechsel bleibt im
eigenen Schutzablauf der Wallbox; seine Sperrzeit wird nicht auf jede
Ladestromanpassung übertragen. Nach einer Signalrücknahme bleiben eine noch
ungeklärte Startwirkung und ein weiterlaufender Verdichter berücksichtigt.

Der begrenzte Minutenpuffer in der RAM-Disk enthält die für Diagramme,
Tages-Min/Max, COP und Tages-Energiezähler gelesenen Datenfelder sowie den
vollständigen Status (`luxtronik_ramdisk_v3`). Fehlende Datenfelder bleiben
`null`; ältere volle Zeilen bleiben bis zur Begrenzung lesbar. Der aktuelle
Vollzustand steht weiterhin in `luxtronik.json`. Das persistente
Luxtronik-Betriebsarchiv behält alle Datenfelder einschließlich Fehlerhistorie
und Betriebsstunden (`luxtronik_archive_v2`), schreibt höchstens eine kompakte
Stützstelle je fünf Minuten und bewahrt die Tagesdateien sieben Tage auf.
Es ist ein kurzzeitiges Betriebsarchiv, kein Langzeit- oder Sicherungsarchiv.

### Das Web-Interface (`waermepumpe.php`)
Die PHP-Datei visualisiert die Daten:
*   **Live-Werte:** Temperaturen (Vorlauf, Rücklauf, WW, Außen), Leistung, COP (Wirkungsgrad).
*   **Status:** Zeigt an, ob Verdichter, Heizstab oder Pumpen laufen.
*   **Steuerung:** Manueller Boost über **BOOST (AKKU LEEREN)**, Ende über **BOOST STOPPEN** (z. B. um die Batterie vor dem Abend schnell zu leeren).

Zusätzlich zeigt die Oberfläche den rein lesenden Warmwasser-Betriebsfortschritt
als **WW angefordert**, **WW-Hydraulik aktiv**, **WW-Verdichter läuft**,
**40-Hz-Zwischenstufe** oder **WW-Ziellast erreicht**. BUP oder ZUP
belegen nur im separat bestätigten Warmwasserbetrieb die Hydraulik; sie beweisen
keinen Verdichterlauf. Die 40-Hz-Stufe benötigt eine gemessene Frequenz von
35 bis 45 Hz, die Ziellast eine darüberliegende und zur Anforderung passende
Frequenz. Fehlende oder veraltete Telemetrie bleibt `EVIDENCE_LIMIT`. Diese
Anzeige schätzt keine Leistung und verändert weder Budget noch Regelung.
Bei bestätigtem Verdichterlauf stehen vorhandene Ist- und Sollfrequenzen direkt
neben dem Status. Ohne Frequenzdaten erscheint „Frequenz nicht verfügbar“;
der bestätigte Lauf bleibt sichtbar, sein Hochlauf wird daraus nicht abgeleitet.
Der Live-Leser erneuert die Messwertzuordnung bei unbekannten Geräte-IDs
und spätestens alle fünf Minuten. Dadurch übernimmt er auch nach einem
Geräteupdate hinzugekommene oder geänderte Messwerte.
„WW angefordert“ benötigt einen frischen Warmwasserstatus des Geräts
(Anforderung oder Aktiv). Der externe SHI-Modus „Setpoint“ oder „Offset“
beschreibt nur die Sollwertvorgabe. Ein Eco-Sollwert bei stehendem Verdichter
und ohne Geräteanforderung wird daher als Standby angezeigt.

### Anzeige der Wärmepumpen-Vorschau

Die Vorschau zeigt die Stränge nach den gemeldeten Pumpenausgängen der
Luxtronik. Die Ausgänge belegen das gemeldete Pumpensignal, keine gemessene
Förderleistung. Die Anzeige ändert keine Regelung und sendet keine
Gerätebefehle.

- **Heizkreis:** Im Config-Editor wählt „Heizkreispumpe (neue Ansicht)“
  (`wp_heating_circuit_pump`) den passenden Ausgang: HUP (Standard), FUP 1, ZUP
  oder „Kein Pumpensignal“. Mit Pufferspeicher und ohne Signal bleibt der
  Heizkreis ruhig; ohne Puffer gilt bei „Kein Pumpensignal“ die bisherige
  Ableitung aus Verdichter und Heizbetrieb. Ungültige Handeinträge erzeugen
  eine beratende Warnung.
- **Warmwasser:** Der Strang folgt BUP. Aus hält ihn ruhig, auch wenn der
  Betriebszustand „Warmwasser“ meldet.
- **Wärmequelle:** Der Strang (bei Luft-Wärmepumpen der Ventilator) folgt
  Ventil.-BOSUP. Dessen Prozentwert erscheint nur im Hover-Text und muss
  zwischen 0 und 100 liegen.
- **Zirkulation:** ZIP Ein erscheint als „Zirkulation läuft“ im Hover-Text.
- **EVU:** Ein frisches EVU-Aus bedeutet Sperrzeit und hat in der Anzeige
  Vorrang vor Heizen, Warmwasser oder Abtauen. Ohne gültigen Eingang wird keine
  Sperre abgeleitet.
- **Durchfluss:** erscheint als Zahl in l/h am Primärstrang und schaltet keine
  Animation.

Die Signale stammen aus `waermepumpe.json` und gelten höchstens 120 Sekunden ab
deren Zeitstempel. Veraltete oder ungültige Signale halten die betroffenen
Animationen ruhig; der Hover-Text nennt den Grund. Bei anderen Herstellern
bleibt die bisherige Anzeige erhalten.

Doppelte Ausgangsnamen bleiben getrennt: `ZUP` und `Ventil.-BOSUP` enthalten
den Ein/Aus-Wert, `ZUP %` und `Ventil.-BOSUP %` den Prozentwert. **Hinweis für
Auswertungen älterer Archivzeilen:** Bis zu dieser Version stand bei
gleichnamigen Prozentkanälen der Prozentwert unter `ZUP` bzw.
`Ventil.-BOSUP`. Fehlt der Ein/Aus-Eintrag, bleibt der Wert unbekannt; der
Prozentkanal ist kein Ersatz.

### Quell-Erholung
Der Pausenmodus wird fachlich als **Quell-Erholung** geführt. Eine Pause soll
die Wärmepumpe nicht beliebig abschalten, sondern Quelle, Gebäude und
Speicherplanung in einen besseren Arbeitspunkt bringen. Sie braucht deshalb
immer einen Besitzer, eine Mindestlaufzeit, eine Wiedereinschaltsperre und
Komfortwächter für Warmwasser, Rücklauf und Außentemperatur.

Quell-Erholung läuft ausschließlich als Auftrag des Storage Managers. Der
Energy Manager setzt ihn über Luxtronik-Sollwerte oder SG-Ready-/Shelly-Aktoren
um und startet keine eigenen Pausen nach Prognose oder Strompreis.
Endet das Pausensignal an der Luxtronik vor dem Auftrag, setzt die Pause neu an,
wenn in den nächsten 1,5 Stunden eine PV-Spitze ab `pv_pause_watt` erwartet wird
und der Speicher mindestens `pv_pause_soc` erreicht hat.

Damit der Pausenmodus fachlich sauber bleibt, muss in der Konfiguration die
Wärmequelle gesetzt werden. Quell-Erholung ist nur für Sole/Erdreich, Grundwasser oder Direktverdampfung freigegeben.
Luft-Wärmepumpen und unbekannte Quellen werden nicht pausiert, weil dort keine
speichernde Quelle regenerieren kann und eine Pause eher Komfort- oder
Taktungsrisiken erzeugt.

Eine neue Quell-Erholung beginnt nur nach einer beobachteten realen
Verdichterlast. War der Verdichter vor dem geplanten Pausenbeginn bereits
mindestens so lange aus wie die geplante Pause, ist die Quelle ausreichend
erholt und der Auftrag wird verworfen. Eine laufende Quell-Erholung bleibt bis
zur prognostizierten PV-Kante verriegelt; kurzzeitige Wolken ändern diesen
Endpunkt nicht. Wärmebudget, WW-Schutz, Komfortgrenzen und Hardware-Schutz
können die Pause vorzeitig beenden. Danach verhindert eine
Wiedereinschaltsperre, dass dieselbe Prognosekante sofort eine neue Pause
startet.

Im Messwertbetrieb endet eine Quell-Erholung, wenn der vorhandene PV-Vertrag
die WP-Startleistung samt Startreserve über die normale Qualifizierungszeit
deckt. Die Quell-Erholung verzögert einen PV-Start damit nicht; die Prognose
der Ladekurve ist dafür keine Bedingung und erscheint nur in der Diagnose.
Die Freigabe nennt die Prognoseepisode im Entscheidungsdatensatz. Solange
diese Deckung besteht, beginnt für dieselbe Episode keine neue Pause; fällt
sie weg, gilt die bestehende Abkühlzeit vor einer erneuten Pause. Änderungen
der Prognosehöhe oder des Spitzenzeitpunkts beginnen bei durchgängiger
gültiger Deckung keine neue Qualifizierung. Ein einzelnes Messbild entzieht
einen bestehenden PV-Auftrag nicht: Quell-Erholung nutzt die vorhandene
zeitliche Rücknahmebestätigung. Schutzfälle und Nutzer-Aus wirken sofort.

Ohne ausreichenden gemessenen PV-Rahmen bleibt die
bisherige Pausenregel bestehen. Geplante Netz-, Preis-, Tarif- und
Pre-Dump-Fenster sowie „Warmwasser sofort“ behalten ihre bisherigen Regeln.
Nutzer-Aus, Notstrom, harter Quellenschutz, Verdichter-Mindestlaufzeit und
Wiedereinschaltsperre haben weiter Vorrang. Die WP-Leistung ist im
Vertragsrahmen bereits berücksichtigt und wird nicht ein zweites Mal abgezogen.

Bei Luxtronik wird diese Pause als `Mode 1 = Setpoint` mit einem abgesenkten,
konfigurierbaren Rücklauf-Sollwert umgesetzt. `Mode 0` beendet nur die externe
SHI-Beeinflussung und übergibt die Entscheidung wieder an die interne
Luxtronik-Regelung. Die physische Betriebsart und der Heiz-/WW-Status werden
separat aus den Input-Registern gelesen.

### Warmwasser und Verdichterschutz

Der 30-Minuten-Schutz beginnt erst mit einem physisch bestätigten
Warmwasserlauf, nicht bereits beim Senden eines Sollwerts. Er schützt einen
gestarteten Zyklus vor einem EMS-bedingten Abbruch. Er zwingt die Wärmepumpe
nicht zum Überheizen: Erreicht die Luxtronik den Zielwert und beendet den Lauf
selbst, wird der externe Auftrag freigegeben.

Ein zusätzlicher Warmwasser-Sollwert benötigt einen zugehörigen Auftrag aus
PV-Überschuss, Pre-Dump oder Preislogik. Beim Luxtronik-PV-Boost tragen die
getrennten Quellenkontingente die zugesagte Schutzfrist. Wird der zusätzliche
Auftrag danach zurückgenommen, gilt wieder der berechtigte Timerwert oder
die normale Luxtronik-Regelung. Ein Heiztakt gilt nicht als Warmwasserlauf;
beide Betriebsarten nutzen jedoch denselben physisch geschützten Verdichter.
Nach der Rücknahme benötigt ein neuer Boost erneut eine zur aktuellen
Wärmeanfrage gehörende Budgetentscheidung.

---

## 6. Dateistruktur

Die Dateien befinden sich unter `$E3DC_INSTALL_PATH/Installer/luxtronik/`:

*   `energy_manager.py`: Das Haupt-Steuerungsskript (Python).
*   `luxtronik.py`: Hilfsdatei für die Modbus-Kommunikation.
*   `set_manual_boost.py`: Skript für manuelle Web-Befehle.
*   `lux_live.py`: Live-Modul (Dienst `e3dc-lux-live`), liest die Livewerte ohne Schaltlogik.

Die gemeinsamen Wärmepumpen-Module liegen unter `$E3DC_INSTALL_PATH/Installer/`:
*   `heatpump_em_dispatch.py`: ein gemeinsamer Ausgang des Energy Managers für beide SHI-Kanäle.
*   `heatpump_channel_owner.py`: Auftrag und Rücknahme je SHI-Kanal.
*   `heatpump_pv_contract.py` und `heatpump_pv_state.py`: PV-Wärmevertrag und WP-Energiekonto, ohne eigenen Hardwareausgang.

Temporäre Daten (für das Web-Interface) liegen in der RAM-Disk:
*   `/var/www/html/ramdisk/luxtronik.json`: Aktueller Status (JSON).
*   `/var/www/html/ramdisk/waermepumpe.json`: Betriebsstatus der Wärmepumpe für die WebUI.
*   `/var/www/html/ramdisk/manual_boost.flag`: Marker für manuellen Boost.
*   `/var/www/html/ramdisk/manual_ww_boost.flag`: Marker für „Warmwasser sofort“.

---

## 7. Troubleshooting

### Dienst läuft nicht?
Status über den Installer (Hauptmenü 2) Systemstatus anzeigen) oder direkt prüfen:
```bash
sudo systemctl status energy_manager
```

### Fehler im Log?
Zeige die letzten Log-Meldungen an:
```bash
journalctl -u energy_manager -e
```
Häufige Fehler sind falsche IP-Adressen oder nicht erreichbare Modbus-Schnittstellen.

### ⚠️ Fehlermeldung: „Unerwarteter Boost-Status"
Diese Meldung stammt aus älteren Ständen, die SHI-Auftrag und physischen
Betriebszustand vermischt haben. Aktuell werden Holding-Register als
`SHI_HZ_Mode` und `SHI_WW_Mode` getrennt von Verdichter, Betriebsart sowie
Heiz-/WW-Status ausgewertet. `Mode 1` bedeutet deshalb nur externer Setpoint
und beweist keinen laufenden Verdichter. In HA-Setups muss der Slave denselben
Release-Stand besitzen und im Standby alle Regel- und Modbus-Dienste gestoppt
halten.

### Modbus-Verbindungsverhalten

Die Luxtronik-SHI-Schnittstelle reagiert empfindlich auf konkurrierende
Verbindungen und Schreibfolgen; einen zweiten Schreiber lässt sie nicht zu,
gleichzeitige Zugriffe führen zu Fehlermeldungen. Deshalb gilt:

- **Nur der Energy Manager schreibt** die SHI-Register, über genau einen
  Treiber. Andere Dienste und die Weboberfläche schreiben nicht selbst; ein
  manueller Befehl aus der Weboberfläche wird als Auftrag an den Energy Manager
  übergeben. Zusätzliche Programme, die dieselben SHI-Register schreiben (zum
  Beispiel eigene Automationen), werden nicht unterstützt.
- **Eine Sitzung, keine zusätzlichen Verbindungen:** Alle Lese- und
  Schreibzugriffe des Energy Managers laufen serialisiert über dessen bestehende
  TCP-Sitzung. Der physische Status und die Rückmeldung der SHI-Register
  werden nicht über eine zweite Verbindung gelesen.
- **Wiederholungen nur begrenzt:** Schlägt der Modus-Schreibschritt fehl, wird
  der zugehörige Setpoint nicht mehr geschrieben. Derselbe fehlgeschlagene
  Zielbefehl wird für 60 Sekunden nicht erneut auf den Bus gegeben. Rücknahmen
  und nicht übernommene Sollwerte werden nach Rücklesen höchstens dreimal im
  60-Sekunden-Abstand gesendet (siehe „Ausschalten und Grundzustand“). Die
  bewährte Reihenfolge und die Wartezeiten zwischen Modus und Setpoint bleiben
  unverändert.

Die offiziellen FC04-Input-Adressen bilden keinen lückenlosen Block:
`10000` enthält die Verdichter-/ZWE-Bitmaske, `10002..10004` enthalten
Betriebsart sowie Heiz- und Warmwasserstatus. Die unbelegten Adressen `10001`
und `10005` werden deshalb nicht mitgelesen. Der Treiber sendet pro
Regelabfrage zwei serialisierte Requests für die dokumentierten Bereiche.

Die Modbus-Sitzung bleibt auch im Zustand `NORMAL` offen.
Das ist reine Verbindungsverwaltung und keine zusätzliche Regelwirkung:
`Mode 0` bleibt ohne externe SHI-Beeinflussung, und die dauerhafte Sitzung
erzeugt weder zusätzliche Sollwerte noch zusätzliche FC06-Schreibbefehle.

### Warmwasser-Sollwerte des Software-Timers

Die Zeitfenster für Warmwasser und Zirkulation stehen als Uhrzeit in der Konfiguration (z. B. 05:30). Das Ende 00:00 bedeutet Mitternacht am Tagesende. Beginnt das Fenster später, als es endet, gilt es über Mitternacht.

Bei aktiviertem Software-Timer gilt innerhalb des Zeitfensters der Normal-Sollwert und außerhalb der Eco-Sollwert. Der Timer hält seinen Sollwert auch nach Erreichen der Temperatur aufrecht; die Wärmepumpe entscheidet mit ihrer eigenen Regelung über den Verdichterbetrieb. Ein freigegebener Boost kann den Sollwert vorübergehend anheben. Anschließend gilt wieder der zum Zeitfenster passende Timer-Sollwert. Eine Absenkung wartet bei einem noch laufenden Warmwasserzyklus auf dessen bestätigtes Ende; Schutzabschaltungen bleiben vorrangig.

### Heizstab bei negativem Börsenpreis (experimentell)

Mit „Warmwasser bei negativem Börsenpreis“ = „Heizstab der Wärmepumpe heizt im
Fenster“ (`ww_negative_price_mode=2`) heizt E3DC-Control das Warmwasser im
Preisfenster mit dem eingebauten Heizstab. Ab Werk ist die Auswahl aus.

- **Schaltweg:** E3DC-Control stellt die Betriebsart Warmwasser am Regler von
  „Automatik“ auf „zweiter Wärmeerzeuger“ und danach zurück. Der Hersteller
  dokumentiert diesen Weg (Port 8889) nicht; eine neue Reglersoftware kann ihn
  ändern.
- **Dauerspeicher:** Der Regler speichert die Betriebsart dauerhaft.
  E3DC-Control schaltet deshalb höchstens einmal je Tag ein und einmal zurück.
  Bei Fehlern folgen Wiederholungen, zusammen höchstens sieben
  Schreibvorgänge je Tag. Der Zähler steht auf der Wärmepumpenseite.
- **Start:** Das Fenster und die Warmwasserzeit sind offen,
  `ww_heater_power_w` ist eingetragen, der Verdichter steht, das Wasser liegt um
  `wp_pv_ww_hysteresis_k` unter `ww_normal`, die gemessene Einspeisung deckt
  `pv_boost_delay` lang die eingetragene Leistung, und am Regler steht
  „Automatik“. Akkuentladung zählt nicht als Überschuss, und der Heizstab
  verdrängt beim Start weder die Akkuladung noch die Wallbox. Bis dahin gilt
  `ww_eco`. Ist das Wasser weniger weit abgekühlt, startet er nicht. Ist die
  Warmwasserzeit höchstens zwei Stunden lang, kommt er nie zum Einsatz.
- **Betrieb:** Der Heizstab steckt im gemessenen Hausverbrauch und wird nirgends
  zusätzlich abgezogen. Bei Wolken laden zuerst Akku und Wallbox langsamer. Eine
  Lücke bis `wp_pv_boost_release_s` überbrücken Akku oder Netz wie bei jedem
  Hausverbrauch.
- **Ende:** Das Wasser ist warm, das Fenster oder die Warmwasserzeit endet, der
  Überschuss oder die Messwerte fehlen länger als `wp_pv_boost_release_s`, die
  Automatik oder die Auswahl wird ausgeschaltet, „Warmwasser sofort“ oder ein
  Boost wird angefordert, oder Notstrombetrieb beginnt.
- **Danach:** Ist das Wasser nicht warm, lädt sofort die Wärmepumpe bis `wwbis`.
  Läuft der Heizstab zwei Stunden vor `wwbis` noch nicht, übernimmt sie ebenfalls.
  Ist das Wasser warm, gilt der PV-Boost für Warmwasser wieder wie eingestellt.
- **Fremde Einstellung:** Steht am Regler eine andere Betriebsart als
  „Automatik“ (etwa Party, Ferien oder Aus) oder ändert jemand sie während des
  Betriebs, ändert E3DC-Control sie nicht.
- **Regelmäßiger Verdichterlauf:** Lief der Verdichter
  `ww_heater_wp_max_idle_days` Tage nicht (Vorgabe 30, `0` = aus, Heizen zählt
  mit), lädt in diesem Fenster die Wärmepumpe. Ein unbekannter letzter Lauf zählt
  als fällig; bekannt ist er, sobald der Verdichter nach dem Einschalten der
  Auswahl einmal lief.
  Braucht das Wasser keine Wärme, gibt es keinen erzwungenen Lauf.
- **Neustart und Ausfall:** Beim Beenden und beim Start des Dienstes stellt
  E3DC-Control die eigene Betriebsart zurück. Nach einem Neustart im Betrieb
  bleibt der Heizstab für diesen Tag aus, und die Wärmepumpe lädt. Fällt der ganze Rechner im Fenster
  aus, bleibt der Heizstab für Warmwasser gewählt. Der Sollwert von E3DC-Control
  verfällt dann, und es gilt die am Regler eingestellte Warmwassertemperatur; ein
  niedriger Wert dort begrenzt die Folge.
- **Störung:** Gelingt das Zurückstellen fünfmal nicht, zeigt die
  Wärmepumpenseite eine Störung. E3DC-Control liest den Regler weiter jede
  Minute und schreibt innerhalb der Tagesgrenze.
  Dann am Regler die Betriebsart Warmwasser auf „Automatik“ stellen.
- **Rückkehr zu einer älteren Version:** Vorher die Auswahl auf „Wie gewohnt“
  stellen. Eine Version ohne diese Funktion stellt die Betriebsart nicht zurück.


## Tariffenster-Heizen (experimentell)

Tariffenster-Heizen ist eine Funktion für Luxtronik. Standard
ist **Aus**. **Schatten** zeigt die Entscheidung ohne Tarif-Schreibauftrag und ohne
Akku-Halt. **Aktiv** darf einen belegten Wärmebedarf in günstige Octopus-Heat-
Fenster verschieben. Die Automatik muss eingeschaltet sein. Die normale Komfortregelung bleibt zuständig; teure Zeiten werden nicht
gesperrt. Der Negativpreis-Netzboost bleibt eine getrennte Funktion.

Die erlaubten günstigen Zeitfenster werden im Config-Editor festgelegt:
`HH:MM-HH:MM`, eine Zeile je Fenster, in Europe/Berlin. Die Vorbelegung für
Octopus Heat lautet `02:00-06:00` und `12:00-16:00`. Über Mitternacht ist möglich.
Bei Sommerzeit entfällt die übersprungene Stunde, bei Winterzeit zählen beide
wiederholten Stunden. Die Zeiten müssen zum gebuchten günstigen Tarif passen;
der Konfigurationseintrag legt die Freigabe fest. Leere oder ungültige Fenster
sperren das Tariffenster-Heizen. Preise müssen vollständig konfiguriert sein;
der günstige Preis muss unter Basis- und Hochpreis liegen.
Fehlt der Eintrag, gilt die Octopus-Vorbelegung ausschließlich als Laufzeit-
und Editorstandard. Der Installer schreibt sie nicht in Bestandskonfigurationen.
Bisherige Negativpreisfenster werden nicht übernommen. Ein ausdrücklich leerer
Eintrag bleibt leer und sperrt. Das aktiviert die Funktion nicht.

Der Editor zeigt für Octopus Heat den Tariffenster-Block, für Börsenpreistarife
mit Negativpreis-Slots den Negativpreis-Block. Spezialtarife und fehlende Tarife
zeigen keinen dieser Blöcke. Das Wärmeziel steht in beiden passenden Blöcken,
Mindest-Angebotszeit und Tagesmaximum nur im Tariffenster-Block. Verborgene Werte bleiben beim Speichern erhalten.
Der Negativpreis-Boost hat keine eigenen Zeitfenster. Der bisherige Wert
`heat_price_boost_windows` bleibt gespeichert, wird dort aber nicht ausgewertet.
Das Wärmeziel gilt auch beim Negativpreis-Boost: Im Sommer nur WW, sofern
freigegeben; im Winter WW und/oder Heizung gemäß Wärmeziel. Ungültige Ziele
sperren Tarif- und Negativpreis-Boost.
Die mittlere Außentemperatur und die vorhandene Heizgrenze bestimmen die Saison.

Gespeicherte Tarifaufträge können auch von älteren Versionen als Preisauftrag
sicher zurückgenommen werden. Nach deren Speicherung wird beim erneuten Update
kein veralteter Tarifbesitz wiederhergestellt.

Die Planung verwendet die vorsichtige PV-Prognose P10, ersatzweise 70 % von P50
oder 70 % der frischen Punktprognose. Hausgrundlast, Wallbox und Wärme gehen mit
P50 oder ihrer gültigen Punktprognose ohne Abschlag ein, jeweils genau einmal.
Eine noch nicht erneuerte Plandatei gilt bis höchstens fünf Minuten nach ihrem
Slotende; die maximale Planalterung von 30 Minuten bleibt. Ein Fehler im
optionalen Prognoseleser macht gültige E3DC-Livedaten nicht ungültig.
Bis zum nächsten prognostizierten Abschnitt mit verbleibendem PV-Überschuss wird
der erwartete elektrische Wärmebedarf ermittelt. Der Überschuss dieses Abschnitts
wird angerechnet. Ohne einen solchen Abschnitt gilt höchstens ein 24-Stunden-
Horizont. Nur die fehlende Energiemenge kommt für einen Tarifauftrag infrage.
Heizaufträge zehren sie auf: E3DC-Control zieht die am selben Tag gezählte
Energie der Tarifaufträge ab, und ein neuer Heizauftrag startet nur, wenn der
Rest bei der eingetragenen Wärmepumpen-Höchstleistung für seine Mindestdauer
reicht. Warmwasser liegt wie beim Tagesmaximum außerhalb dieses Kontos: Es
startet, solange die Prognose überhaupt eine fehlende Energiemenge zeigt. Deckt
die PV den Bedarf, startet auch kein Warmwasser.
Fehlen frische, zusammengehörende Prognosedaten, bleibt der Tarifstart gesperrt.
Diese Prognose ersetzt keine Komfort- oder Frostschutzregelung.

Das Wärmeziel erlaubt nur WW, nur Heizung oder beides. Im Fenster läuft immer
nur ein Tarifauftrag. Bei beidem heizt die Wärmepumpe ab Fensterbeginn; kurz vor
Fensterende wechselt der Auftrag auf Warmwasser. Die Wechselzeit liegt so, dass
Warmwasser mit seiner erwarteten Dauer vor Fensterende fertig wird; die Energie
des Heizblocks davor sperrt diesen Auftrag nicht. Liegt Warmwasser schon über
seinem Ziel, läuft die Heizung bis Fensterende.
Sinkt Warmwasser während der Heizung unter sein Ziel, folgt es zur geplanten
Wechselzeit, nicht sofort. Warmwasser verwendet das vorhandene WW-Boost-Ziel der
Saison. Die Planung berücksichtigt die letzten acht vollständig beobachteten,
am Sollwert abgeschlossenen WW-Läufe. Ab drei Läufen gilt deren oberes Quartil.
Bis dahin gilt der einstellbare Vorlauf von 90 Minuten; dieser vorsichtige
Ausgangswert ist an die tatsächliche Anlage anzupassen. Zusätzlich bleiben zehn
Minuten Reserve vor Fensterende. Der späteste WW-Start lässt bis Fensterende
Platz für die erwartete Dauer plus Reserve, mindestens aber für die
Verdichter-Mindestlaufzeit, damit ein Warmwasser-Auftrag nicht über das
Fensterende hinaus gehalten wird. Die Wechselzeit liegt zehn Minuten vor diesem
spätesten Zeitpunkt, damit ihn ein Regeltakt sicher trifft. Ein verspäteter
WW-Start, bei dem die erwartete Dauer nicht mehr passt, ist gesperrt; dann
bereitet die Wärmepumpe Warmwasser im Normalbetrieb. Eine tatsächliche
Fertigstellung kann die Prognose nicht garantieren.

Heizen nutzt das vorhandene Heizungs-Boost-Ziel. Die bestehende Sommergrenze
gilt: oberhalb der Heizgrenze gibt es keinen Heizungsboost. Es wird keine
zusätzliche Temperatur-Anhebung konfiguriert. Mindestdauer und Tagesmaximum
verwenden die bestehenden Felder `price_min_duration` (Standard 60 Minuten) und
`price_max_daily` (180 Minuten). Die Mindestdauer gilt für Heizaufträge: Ein
neuer Heizauftrag startet nur, wenn bis zur Wechselzeit (bei Warmwasserbedarf)
bzw. bis Fensterende mindestens diese Zeit bleibt. Mit dem Standard (60 Minuten,
länger als die Verdichter-Mindestlaufzeit) endet die Heizung so zur Wechselzeit
nach ihrer Mindestlaufzeit. Ein laufender Auftrag wird wegen kürzer werdender
Restzeit nicht beendet. Ist das Warmwasser fertig, startet im selben Fenster
nur noch ein Heizauftrag, für den bis Fensterende die Mindestdauer bleibt und
den Tagesmaximum und Restbedarf zulassen. Mit beobachteten WW-Läufen bleibt
dafür in der Regel keine Zeit; solange der vorsichtige Vorlauf gilt, kommt es
vor, wenn das Warmwasser früher fertig ist. Das Tagesmaximum zählt nur die
Zeit der Heizaufträge;
Warmwasser zählt nicht. Tagesmaximum und gezählte Energie berücksichtigen nur
Minuten mit laufendem Verdichter und dessen gemessene Leistungsaufnahme; steht
der Verdichter laut gültiger Messung still, etwa bis die Wärmepumpe nach ihrer
eigenen Hysterese anläuft, zählt beides nichts. Ist der Verdichterzustand
unbekannt, fehlt die Leistungsmessung oder liegt ein Dienstneustart dazwischen,
zählt E3DC-Control vorsichtig die Auftragszeit und die eingetragene
Wärmepumpen-Höchstleistung. Nach einer Unterbrechung darf ein Neustart jeden
Rest nutzen; die Verdichter-Mindestlaufzeit kann das Tagesmaximum dabei je
Unterbrechung um höchstens ihre Dauer überschreiten. Beide Felder wirken nicht
beim Negativpreis-Boost.

Für Anlagen ohne Warmwasser-Zeitprogramm (Timer aus) stellt E3DC-Control beim
Ende des Heizauftrags die Warmwasser-Grundstellung her. Diese Rücknahme ohne
eigene Wirkung setzt keine Haltezeit am Warmwasser-Kanal; der Warmwasser-Auftrag
folgt deshalb auch ohne Timer zur Wechselzeit.

Für HZ-Angebote beider Netz-/Tarifboost-Funktionen gilt zusätzlich
`heat_grid_boost_max_outdoor_c`: Standard 10 °C, leer ohne Temperaturgrenze.
Maßgeblich ist die mittlere Außentemperatur der Heizgrenze. Ein neuer HZ-Boost
startet unterhalb der Grenze, ein laufendes HZ-Angebot bleibt bis 1 K darüber
freigegeben. Dieses Hystereseband verhindert Flattern um die Grenze; vorhandene
Mindestlaufzeiten und Schutzvorgaben bleiben wirksam. Bei fehlender oder
ungültiger mittlerer Außentemperatur startet kein HZ-Boost, auch bei leerer Grenze.
Warmwasser ist ausgenommen. Fehlende neue Werte gelten als Laufzeitstandard und
werden durch die Installer-Startdefaults nicht nachträglich persistiert.
Der normale WW-Timer bleibt die Grundstellung. Schutzbedingungen, Nutzer-Aus,
Ferienmodus, Quellentemperatur, Notstromreserve, Hausanschluss und
Wiedereinschaltsperre haben Vorrang. Die Wiedereinschaltsperre zählt ab dem
gemessenen Verdichterstillstand; läuft der Verdichter laut frischer Beobachtung,
wartet ein Auftragswechsel nicht auf sie. Nach einem Schutzstopp, etwa durch
den Quellenschutz, endet der Auftrag sofort; ein Folgeauftrag wartet die
Wiedereinschaltsperre ab, und das Tarifprotokoll nennt den Haltegrund. Ausnahme
an der Notstromreserve: Ist sie
in E3DC-Control eingetragen, sperrt die Speicherregelung dort nur die
Akkuentladung, und ein Tarifauftrag startet und läuft aus dem Netz (siehe
unten). Hält der E3DC die Reserve selbst, endet der Tarifauftrag an der
Reserve wie bisher.

Der Speicher kann im aktiven Auftrag seine Entladung für die frisch gemessene
WP-Leistung begrenzen. Der Tarifboost hängt nicht von der Lastspitzenkappung ab
und benötigt keinen freien Kopfraum. Bei aktiver Kappung kappt der Akku
Viertelstundenspitzen auch während des Boosts. Er fordert durch den Tarif-Halt
kein zusätzliches Akku-Netzladen an. Fehlt die
Einzelmessung, bleibt die E3/DC-Bilanz maßgeblich; es wird kein Ersatzwert für den
Akku-Halt angesetzt. Ein passender PV-Boost kann das identische, bestätigte
Tarifziel ohne erneute Sollwertschreibung übernehmen.

Belegt die Speicherregelung, dass der Akku die Wärmepumpe nicht speist, gilt
der Mindest-Ladestand `min_soc` für den Tarifauftrag nicht, weder beim Start
noch während des Laufs. Belege sind ein Akku, der lädt, ruht oder mit einer
Entladegrenze von 0 W gehalten wird (`storage_holds_battery`), der Reserve-Halt
an der Notstromreserve (`reserve_discharge_locked`, siehe unten) und eine frisch
gemessene WP-Leistung im Fenster (`measured_heatpump_hold`). Dieser Beleg gilt
schon vor dem Start; ab dem Start nimmt der Tarif-Halt die gemessene Leistung
aus der Akkuentladung heraus. Der Beleg ist höchstens 30 Sekunden alt; die Diagnose der Tarifentscheidung zeigt
ihn als `battery_not_feeding`. Fehlt er, etwa ohne WP-Einzelmessung, wenn die
Lastspitzenkappung den Akku führt oder ihr aktueller Kontext fehlt, gilt
`min_soc` wie bei den übrigen Boost-Arten: kein neuer Start unter `min_soc`;
unter `min_soc` minus 5 Prozentpunkte endet ein laufender Auftrag nach der
Mindestlaufzeit des Verdichters. Endet der Beleg während des Laufs, gilt
dasselbe. Inselbetrieb, Hausanschluss, die Netzbezugsgrenze
der Sicherheitsabschaltung und Nutzer-Aus bleiben unverändert wirksam.
PV-Boost, Preis-Boost, Timer, manueller Boost und Netzboost behalten die
Schwelle.

An der Notstromreserve sperrt die Speicherregelung die Akkuentladung mit einer
Entladegrenze von 0 W. Für einen Tarifauftrag ist dieser Reserve-Halt der
Beleg, dass der Akku die Wärmepumpe nicht speist (`reserve_discharge_locked`):
Die Wärmepumpe startet und läuft im Fenster aus dem Netz und aus PV. Der
Reserve-Halt bleibt unverändert bestehen; der Tarifauftrag ändert die
Entladegrenze nicht. Steigt der Ladestand über die Freigabeschwelle der
Reserve, gelten die übrigen Belege. Der Reserve-Halt gilt nur als Beleg, wenn
die Notstromreserve in E3DC-Control eingetragen ist (`ep_reserve_pct`). Hält
der E3DC die Reserve mit seiner eigenen Notstromreserve selbst (Feld leer oder
0), gibt E3DC-Control die Entladegrenze frei; dann fehlt dieser Beleg: An der
Reserve startet wie bisher kein Tarifauftrag, und ein laufender Auftrag endet
beim Erreichen der Reserve wie bisher. Inselbetrieb nimmt den Auftrag sofort
zurück.

Im Tariffenster läuft die Wärmepumpe gewollt aus dem Netz. Die Grenze des
Netzbezug-Stopps liegt deshalb beim eingetragenen elektrischen Profilwert
(`wp_pv_max_power_w`), mindestens bei 2.500 W, solange ausschließlich
Tarifaufträge die Wärmepumpe führen. Dasselbe gilt im offenen Fenster mit
Tarifmodus `active`, solange noch kein Auftrag die Wärmepumpe führt: Läuft die
Wärmepumpe bei Fensterbeginn schon von sich aus mit mehr als 2,5 kW aus dem
Netz, sperrt der Netzbezug-Stopp den Tarifstart erst oberhalb des Profilwerts.
Außerhalb des Fensters, im Modus `shadow` oder `off`, ohne gültigen Profilwert
und sobald ein anderer Auftrag die Wärmepumpe allein oder mit führt, bleibt die
Grenze bei 2.500 W. E3DC-Control bestimmt sie in jedem Zyklus aus den
wirksamen Aufträgen und dem Fenster; der Netzbezug-Stopp greift erst, wenn der
gezählte WP-Netzanteil 30 Sekunden zusammenhängend darüber liegt. Endet das
Fenster bei laufendem Tarifauftrag, gilt die höhere Grenze bis zur Rücknahme
weiter, und der Verdichter behält seine Mindestlaufzeit. Die
Hausanschlussgrenze wirkt als Summe und je Phase unverändert sofort.

### Einstellungen

| Einstellung | Bedeutung |
| --- | --- |
| `heat_tariff_shift_mode` | `off`, `shadow` oder `active`; Standard `off` |
| `heat_tariff_shift_windows` | Erlaubte günstige Zeitfenster; leer oder ungültig sperrt |
| `heat_tariff_shift_ww_lead_min` | WW-Vorlauf ohne belastbare Historie; Standard 90 Minuten |
| `heat_price_boost_scope` | Wärmeziel für Tarif- und Negativpreis-Boost: WW, Heizung oder beides |
| `heat_grid_boost_max_outdoor_c` | Mittlere Außentemperaturgrenze für HZ; Standard 10 °C, leer ohne Grenze |
| `price_min_duration` | Mindest-Angebotszeit eines neuen Tarifauftrags |
| `price_max_daily` | Maximale Tarif-Auftragszeit pro lokalem Kalendertag |

### Schattenbetrieb prüfen

1. Im Bereich **Wärmepumpe: Netzstrom und Preissteuerung** den eigenen Block
   **Tariffenster-Heizen (experimentell)** öffnen und **Schatten** wählen.
2. Preise, erlaubte Zeiten, Mindestdauer, Tagesmaximum und WW-Vorlauf prüfen.
3. Mindestens einen sonnigen und einen trüben Tag einschließlich Nacht- und
   Mittagsfenster beobachten. Der Schattenbetrieb selbst startet keinen Boost.
4. Den **Tagesexport** über `heat_tariff_diagnostics.php` im selben Block herunterladen. Er enthält Entscheidung,
   Sperrgründe, Ziel, Startzeit, PV-Bewertung und Restbudget ohne Anlagenkennungen.
5. Bei einer Abweichung Datum, Uhrzeit, gewählten Modus, beobachtete Temperatur
   und den Tagesexport melden. Erwarteten Start und tatsächlichen Verdichterlauf
   getrennt beschreiben. Ein angezeigtes Sollziel beweist keinen Verdichterlauf.

Bei fehlenden Daten oder einer angezeigten Sperre zunächst den Grund prüfen.
Der Wechsel auf Aktiv ersetzt diese Prüfung nicht. Nach Änderungen an den
Prognosen oder Gerätebedingungen ist ein erneuter Schattenvergleich sinnvoll.

Die **Lastspitzenkappung** (`peak_shaving_enable`) begrenzt den Netzbezug über
das Viertelstundenintervall mit dem Akku. Ihre aktuelle Entladeforderung hat
Vorrang vor dem Tarif-Halt, begrenzt durch die bestehende Kappungs- und
Hardwaregrenze. Ein fehlender oder zu kleiner Kopfraum sperrt den Tarifstart
nicht. Fehlt der aktuelle Kappungskontext bei eingeschalteter Kappung, entfällt
der Tarif-Halt; der bestehende Speichervertrag bleibt erhalten. Es gibt keine
zusätzliche Leistungsobergrenze für die Wärmepumpe.
Ist die Kappung selbst der geschützte Speicherbesitzer, bleibt der Tarifboost
freigegeben; nur der Tarif-Halt entfällt (`peak_shaving_owner`). Lädt oder
ruht der Akku nach der Speicherentscheidung, oder hält sie ihn mit einer
Entladegrenze von 0 W (etwa Preis-Netzladen oder Halten nach dem Netzladen),
speist der Akku die Wärmepumpe nicht. Der Tarifboost bleibt dann unabhängig
vom Speicherbesitzer freigegeben; die Speicherentscheidung bleibt unverändert,
es entfällt nur der Tarif-Halt (`storage_holds_battery`). Ein anderer
geschützter Speicherbesitzer, der den Akku entladen darf, sperrt neue
Tarifaufträge weiterhin. Die Wärmepumpe zählt beim Akku-Netzladen wie jede
Hauslast zur gemessenen Phasenlast; der Hausanschluss je Phase bleibt
maßgeblich. Eine reine
Speicherbelegung beendet einen laufenden Auftrag erst nach dem bestehenden
Mindestlaufzeitschutz; Nutzer-Aus nimmt den Auftrag sofort zurück, ein laufender
Verdichter behält dabei seine Mindestlaufzeit. Inselbetrieb, Hausanschlussgrenze
und Gerätefehler bleiben sofort wirksam. An der Notstromreserve gilt der Reserve-Halt als Beleg (siehe
oben).
Der Kappungskontext gehört zur selben Live-Stichprobe, ist höchstens zehn
Sekunden alt und gehört zum Viertelstundenintervall dieser Stichprobe. Ein
Zyklus unmittelbar nach der Intervallgrenze verwendet daher noch denselben
frischen Kontext, bis die erste Stichprobe des neuen Intervalls vorliegt.
Die Restzeit wird ebenfalls aus der Stichprobe bestimmt und beträgt mindestens
eine Sekunde. Die Anhebung beachtet zusätzlich bestehende Entladegrenzen, den bilanzierten Bezug und die
über die Intervallrestzeit verfügbare Energie oberhalb der physischen Reserve.

Der Halt ist eine Begrenzung der zulässigen Entladeleistung im bestehenden
AUTO-Vertrag, keine Garantie eines physisch ruhenden Akkus. Die übrige Hauslast
darf weiterhin aus dem Akku versorgt werden. Er benötigt einen frischen Auftrag
und eine frische WP-Messung; bei fehlendem Auftrag, Messlücke oder Fensterende
entfällt ausschließlich diese zusätzliche Begrenzung. Vorhandene Schutzgrenzen
bleiben erhalten. Änderungen der Tarifgrenze verwenden das 200-W-Totband und
die 30-s-Schreibbremse. Eine für die Kappung nötige Anhebung wirkt sofort,
auch innerhalb dieser Bremse und des Totbands. Der Vertrag zeigt die
berücksichtigte Kappungsforderung als `peak_priority_w` und bei einer Anhebung
den Grund `peak_shaving_priority`. Bei gemessenen 0 W wird die bisherige Entladegrenze
nicht abgesenkt, darf für zusätzliche Hauslast jedoch steigen. Strengere
Schutzgrenzen bleiben maßgeblich; Lasten werden nicht zusätzlich abgezogen.
Ein Neustart erteilt ohne erneut gültige Belege keine Freigabe.

Die Außentemperaturgrenze betrifft ausschließlich HZ-Boost-Angebote.
Die Quell-Erholung mit abgesenktem Sollwert bleibt davon unberührt.

### Saisonanzeige

Sommer, wenn der Mittelwert über der Heizgrenze liegt; bei Gleichstand Winter.
Dashboard, Wärmepumpenseite und Vorschau zeigen vorrangig die Saisonentscheidung des Energy Managers mit den dazugehörigen Temperaturen, etwa „gemittelt 15,0 °C, Heizgrenze 15 °C“.
Ist die Entscheidung älter als 15 Minuten oder ungültig, berechnet die Anzeige die Saison mit derselben Regel aus den Wärmepumpendaten und der konfigurierten Heizgrenze. Der Mittelwert hat Vorrang; fehlt er, wird der vorhandene Momentanwert verwendet und als „Außen“ bezeichnet. Ohne gültige Temperatur oder Heizgrenze bleibt das Saisonabzeichen ausgeblendet. Die Regelung bleibt unverändert.

## Eigener Außentemperaturfühler (experimentell)

Bei Luft-Wasser-Wärmepumpen sitzt der Außenfühler oft am Außengerät. Beim Abtauen
misst er falsch, und die Heizgrenze kann dadurch zwischen Sommer und Winter
umspringen. E3DC-Control kann die Außentemperatur deshalb von einem eigenen Fühler
nehmen. Ohne Eintrag bleibt alles wie bisher.

Einrichten im Config-Editor unter „Peripherie › Verbraucher › Wärmepumpe ›
Anbindung“, Feld „Eigener Außenfühler“ (`wp_outdoor_sensor`):

- **Shelly mit Temperaturfühler:** zusätzlich die IP-Adresse des Shelly eintragen
  (`wp_outdoor_sensor_ip`). Geeignet sind Geräte mit angeschlossenem
  Temperaturfühler. Sind mehrere angeschlossen, gilt der mit der kleinsten Nummer.
  Die Temperatur im Inneren eines Shelly verwendet E3DC-Control nicht. Ein Shelly
  mit Passwort wird nicht gelesen.
- **MQTT:** den Messwert in °C als Zahl an `e3dc/in/heatpump/outside_temp` senden
  (`e3dc` ist das eingestellte Basis-Thema des MQTT-Hubs). Mindestens einmal je
  Stunde senden, auch wenn sich der Wert nicht ändert. Ein im Broker gespeicherter
  alter Wert zählt nicht. Batteriefühler schlafen meist und lassen sich nur auf
  diesem Weg nutzen, zum Beispiel über Home Assistant oder ioBroker.

**Einbauort:** im Schatten, am besten an der Nordseite, mit Abstand zu Fenstern und
Lüftungen und nicht im Luftstrom des Außengeräts.

Der Fühler gilt überall, wo sonst die Außentemperatur der Wärmepumpe steht:
Sommer/Winter, Grenzen für Netz- und Tarifboost und für die Kühlung, Pausen,
Verbrauchsprognose, Verlauf und Anzeige. Vorlauf, Rücklauf und Speicher kommen
weiter von der Wärmepumpe, und deren eigene Heizkurve bleibt unberührt. Bei
Wärmepumpen, deren Regler E3DC-Control nicht ausliest (zum Beispiel nur
SG-Ready-Schaltung oder Leistungsmessung), wirkt der Fühler nur auf Anzeige,
Verlauf und Prognose.

E3DC-Control liest den Fühler einmal je Minute und bildet daraus ein gleitendes
Mittel über rund 24 Stunden. Es beginnt mit dem Mittel der Wärmepumpe; liefert sie
keines, mit dem ersten Messwert. Einen Neustart übersteht es. Nach einer Umstellung
folgt das Mittel dem neuen Fühler im Lauf von ein bis zwei Tagen.

Kommt länger als 3 Stunden kein brauchbarer Wert, gilt wieder die Wärmepumpe. Die
Wärmepumpenseite nennt die Quelle und bei einem Ausfall den Grund. Zum Abschalten
„Keiner“ wählen.

## OVUM mit MIRA-Regler (nur Anzeige, experimentell)

E3DC-Control liest eine OVUM-Wärmepumpe mit MIRA-Regler und zeigt ihre Messwerte
an. Es sendet keine Befehle an die Wärmepumpe und verändert keine ihrer Einstellungen.

**Voraussetzungen an der Wärmepumpe:**

- MIRA-Regler ab Softwarestand 1.1.3, im selben Netzwerk erreichbar
- Modbus TCP am Display unter „Einstellungen › Netzwerk“ eingeschaltet (ab Werk aus)
- Modbus-Login-Code am Display ausgeschaltet. E3DC-Control fragt keinen Code ab
  und speichert keinen; mit eingeschaltetem Code bleiben die Werte leer.

**Einrichten:** Im Config-Editor unter „Peripherie › Verbraucher › Wärmepumpe ›
Anbindung“ (oder in der einfachen Ansicht unter „Wärmepumpe“) den Typ „OVUM MIRA
(nur Anzeige)“ wählen, speichern und die IP-Adresse eintragen. Ein weiterer Dienst
ist nicht nötig, ein Neustart ebenfalls nicht. Fehlt die Typauswahl in der vollen
Ansicht, zuerst unter „Grundschalter und Automatik“ das WP-Logging einschalten.

**Angezeigt werden:**

| Wert | Hinweis |
|---|---|
| Status | zum Beispiel Bereit, Heizen, Warmwasser, Abtauen, Sperrzeit, Störung, Inverter offline |
| Leistung | elektrische Leistung **ohne Heizstab**; mit eigenem Shelly zusätzlich der Gesamtverbrauch |
| Wärmeleistung, Leistungszahl | vom Regler **berechnet, nicht geeicht** |
| Vorlauf, Rücklauf, Warmwasser oben und Soll, Heizungspuffer unten, Außentemperatur | in °C |
| Betriebszeit des Verdichters | in Stunden |
| PV-Vorgabe | zeigt, ob ein anderes System die Wärmepumpe gerade zu mehr oder weniger Leistung auffordert |

**Hausverbrauch:** Die Wärmepumpe steckt bereits im Hausverbrauch, den der E3DC
misst. E3DC-Control rechnet ihre Leistung genau einmal heraus und führt sie wie bei
jeder anderen Wärmepumpe getrennt: in der Anzeige, im Verlauf, in den Tageswerten und
in der Verbrauchsprognose. Haus und Wärmepumpe ergeben zusammen immer den gemessenen
Verbrauch. Speicher- und Wallboxregelung rechnen weiter mit diesem gemessenen
Gesamtverbrauch und ziehen die Wärmepumpe nicht noch einmal ab.

**Heizstab:** Die Leistung der OVUM enthält den Heizstab nicht. Ohne eigenen Shelly
bleibt sein Verbrauch deshalb Teil des Hausverbrauchs, auch im Verlauf und in den
Tageswerten.

**Gesamtverbrauch mit einem Shelly (optional, experimentell):** Ein Shelly Pro 3EM im
dreiphasigen Profil kann den gesamten Strom der Wärmepumpe messen, samt Heizstab,
wenn dieser dahinter angeschlossen ist. Seine Adresse steht im Feld „Shelly für den
Gesamtverbrauch“ (`wp_power_meter_ip`) unter der Adresse der OVUM. Dann gilt:

- Die Summe des Shelly ist die Leistung der Wärmepumpe in Anzeige, Verlauf,
  Tageswerten, Verbrauchsprognose und Home Assistant. Sie wird wie bisher genau
  einmal aus dem Hausverbrauch herausgerechnet.
- Status, Temperaturen, Wärmeleistung und „Leistung ohne Heizstab“ kommen weiter vom
  Regler. Die Leistungszahl rechnet weiter mit der Leistung ohne Heizstab, weil auch
  die Wärmeleistung ohne ihn gilt.
- Beide Quellen gelten getrennt. Fällt der Regler aus, zählt der Shelly weiter.
  Liefert der Shelly keinen Wert, ist die Leistung der Wärmepumpe unbekannt; die
  Leistung ohne Heizstab ersetzt sie nicht.
- E3DC-Control liest den Shelly alle 10 Sekunden und schaltet ihn nie. Ein Shelly mit
  Passwort wird nicht gelesen.

Hinter dem Shelly darf kein Verbraucher hängen, den E3DC-Control schon einzeln misst,
etwa eine Klimaanlage mit eigenem Zähler oder ein eingerichteter Heizstab. Sonst zählt
er doppelt, und der Hausverbrauch erscheint zu klein. Bleibt das Feld leer, ändert
sich nichts.

**Ohne gültige Leistung** steht in der Anzeige „Haus inkl. Wärmepumpe“, und der
Verbrauch bleibt für diese Zeit vollständig beim Haus. Mit einer in E3DC-Control
eingerichteten Wallbox fällt der Tageswert der Wärmepumpe an solchen Tagen kleiner aus;
fehlt die Leistung länger als fünf Minuten, bleiben für diesen Tag auch die Aufteilung
nach Sonne, Speicher und Netz und der Autarkiewert leer. Ohne eingerichtete Wallbox
fehlt der Tageswert der Wärmepumpe, und der Verbrauch des Tages steht beim Haus.

**Die ersten vier Wochen:** Bis zum Umstieg kennt die Verbrauchsprognose nur den
gemeinsamen Verbrauch. Sie lernt die Aufteilung in Haus und Wärmepumpe in rund vier
Wochen; so lange zeigt sie der Wärmepumpe zu wenig und dem Haus zu viel zu. Die Summe,
mit der der Speicherplan rechnet, passt in dieser Zeit weitgehend, kann an einzelnen
Tagen aber um bis zu etwa ein Viertel danebenliegen. War die Wärmepumpe schon vorher über
einen eigenen Zähler getrennt erfasst, entfällt diese Lernzeit.

**Fehlende Werte:** E3DC-Control fragt alle 10 Sekunden ab, nach wiederholten
Störungen in wachsenden Abständen bis 5 Minuten. Werte, die älter als 45 Sekunden
sind, erscheinen als „unbekannt“ mit Grund, nie als 0. Meldet der Regler „Inverter
offline“, bleiben Leistung und Wärmeleistung ebenfalls unbekannt.

**Grenzen:** Die Auswahl „Warmwasser/Heizstab bei negativem Börsenpreis“, der
PV-Boost und das Tariffenster wirken für diese Wärmepumpe nicht. Ein eigens
eingerichteter SG-Ready-Kontakt über einen Shelly bleibt davon unberührt und
schaltet weiter nach seinen eigenen Einstellungen.

## MQTT-Wärmepumpe (nur Anzeige)

`wp_type=7` zeigt eine extern betriebene Wärmepumpe dauerhaft in Kachel,
Energiefluss und beiden Detailansichten. Ohne Messung erscheint „unbekannt“.
Die Auswahl aktiviert keinen Herstellertreiber und sendet keine MQTT-Steuerbefehle.
Eine bestehende Steuerung über SG-Ready/Shelly bleibt wie bei „Keine Wärmepumpe“
erhalten. Der reine Wechsel zwischen −1 und 7 benötigt keine Dienstaktion;
der Wechsel von einer nativen Anbindung nutzt den bisherigen bewussten Dienstwechsel.

Der vorhandene MQTT-Hub nimmt bei aktiviertem Eingang unter `<Basis>/in/heatpump/`
folgende einzelne Rohwerte an (keine JSON-Objekte):

| Topic-Ende | Einheit / Typ |
|---|---|
| `power_w` | elektrische Leistung ohne Zusatzheizung in W, Vorrang für die Leistungsanzeige |
| `electric_w` | elektrische Leistung ohne Zusatzheizung in W, Eingang für COP |
| `heat_kw` | Heizleistung in kW |
| `state`, `mode` | Status und Modus als Text, ohne abgeleitete Verdichterfreigabe |
| `boost_active` | Wahrheitswert `true`/`false` oder `1`/`0` |
| `ww_temp`, `ww_target_temp` | Warmwasser Ist / Soll in °C |
| `flow_temp`, `return_temp`, `outside_temp` | Vorlauf / Rücklauf / Außentemperatur in °C |

Die elektrische Leistung unter `in/heatpump/power_w` bzw. `electric_w` umfasst die
Wärmepumpe **ohne Zusatzheizung**. Eine elektrische Zusatzheizung (Heizstab) wird
getrennt unter `<Basis>/in/heater/power_w` in W gesendet. Beide Werte werden für die
Anzeige jeweils genau einmal aus dem gemessenen Hausverbrauch herausgerechnet;
die Summe aus Haus, Wärmepumpe und Heizstab bleibt gleich.

Liefert die Quelle nur die Summe aus Wärmepumpe und Zusatzheizung, wird diese
**nur als `in/heatpump/power_w`** gesendet. `electric_w` und `in/heater/power_w`
bleiben dann aus. Die Aufteilung fehlt, die Gesamtbilanz bleibt richtig; aus der
Summenleistung wird kein COP berechnet.
**`heat_kw` ist die thermische Heizleistung in kW, nicht in W**:
3200 W Heizleistung werden als `3.2` gesendet.

Bei Typ 7 speist ein gesetztes `wp_power_topic` ausschließlich die Leistungsanzeige
und Bilanz (`power_w`). Es ersetzt den festen Eingang `in/heatpump/power_w`.
`electric_w` bleibt ohne eigene Nachricht unter `in/heatpump/electric_w` unbekannt,
mit Grund; aus der Summenquelle wird kein COP berechnet. Ein getrenntes frisches
`electric_w` bleibt der COP-Eingang. Temperaturen, Heizleistung und Status bleiben
auf den festen Topics. Andere WP-Typen behalten ihre bisherige Quellenwahl.
MQTT-Eingang und Broker werden über die vorhandene MQTT-Einrichtung aktiviert;
ein zusätzlicher Wärmepumpendienst ist für die Anzeige nicht erforderlich.

Bei Typ 7 sind negative Leistungswerte ungültig und bleiben `null`; die bisherigen
Normalisierungsregeln anderer WP-Typen bleiben erhalten.
Jedes Feld benötigt einen endlichen, typgültigen Wert, passende Herkunft sowie
Datei- und Feldalter jeweils **unter 180 Sekunden**. Exakt 180 Sekunden sind alt.
Neue Leistung verjüngt keine alte Temperatur. Ungültige, fehlende, alte oder
abgeschaltete Daten ergeben `null` mit Grund; gültige 0 und `false` bleiben erhalten.
Alter und Herkunft stehen je Wert auf der Detailseite. COP ist ausschließlich
`heat_kw * 1000 / electric_w`, mit beiden Eingängen frisch und `electric_w > 0`.
Es gibt keinen Schätz-COP und keine JAZ aus fremden Herstellerarchiven.
Die Ansichten enthalten keine Bedienelemente; Steuer-POSTs werden abgewiesen.

Die WP steckt im gemessenen Hausverbrauch. Nur die Darstellung teilt eine gültige
WP-Messung einmal ab; das Verbrauchsbudget erhält keinen zusätzlichen Abzug.
Ohne Einzelmessung bleibt der Hauswert einschließlich WP stehen.
Im Diagnose-Export enthält `mqtt_ha_inbound.json` zusätzlich `heatpump_display`
mit Typ, Frische, Gültigkeit und Gründen. Freie Status-/Modustexte sind ausgelassen,
Topics werden wie bisher bereinigt.

### Eigene Gerätewerte bei ausgeschalteter Automatik

Nach dem Ende eines laufenden Mindestlaufs nimmt E3DC-Control eigene
Heizungsangebote einmal geordnet zurück. Werte, die E3DC-Control nicht selbst
gesetzt hat, bleiben bei ausgeschalteter Automatik unverändert. Eine spätere
fremde Änderung löst keine erneute Heizungsrücknahme aus. Die konfigurierte
Warmwasser-Grundstellung bleibt die dokumentierte Ausnahme und wird weiterhin
über denselben Warmwasser-Ausgang gepflegt. Gerätefehler, Inselbetrieb und
Hausanschlussgrenzen sowie eine zu kalte Wärmequelle können einen laufenden
Restlauf weiterhin verkürzen. Nach Nutzer-Aus gilt für alle Besitzer die
allgemeine Verdichter-Mindestlaufzeit (`wp_min_runtime_min`), nicht die
Pre-Dump-Haltefrist. Eine Verringerung wird übernommen. Eine Erhöhung verlängert
den begonnenen Restlauf nicht. Wiederholtes Aus und ein Dienstneustart verlängern ihn ebenfalls nicht.


Der gemeinsame Vertrag für Restlauf, Rücknahme und Gerätewiederkehr steht in
[V4: Rücknahme nach Nutzer-Aus](V4_Konfiguration_und_Regelung.md#rücknahme-nach-nutzer-aus).

Beim Dienstende schaltet der Heizstab-Manager ausschließlich selbst
übernommene Heizstab- und Shelly-Ausgänge aus. Global eingeschaltete Automatik ersetzt keinen
eigenen Besitz; insbesondere bleibt bei lokal ausgeschaltetem Heizstab ein
fremd gesetzter Ausgang unverändert.
