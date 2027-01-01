# 📘 Changelog

Dieser Changelog dokumentiert die nutzerrelevante Produktgeschichte aller veröffentlichten Versionen. Personen-, Anlagen- und interne Entwicklungsbezüge wurden eng anonymisiert; technische Änderungen und ihre Nutzerwirkung bleiben erhalten.

## 🙏 Danksagung

Danke an die Community für Rückmeldungen, Praxiserfahrungen und die gemeinsame Weiterentwicklung. Historische Einzelzuordnungen werden in diesem bereinigten Changelog nicht geführt.

## [5.6.8a] – 2027-01-01

Korrekturupdate zu 5.6.8 für Anlagen, bei denen „Speicherregelung aktiv“ ausgeschaltet oder die „Experimentelle Speicherregelung“ eingeschaltet ist. Für alle anderen Anlagen ändert sich nichts.

### Behoben

- Wallbox bei ausgeschalteter Speicherregelung: Das Auto lädt wieder aus PV-Überschuss. Bisher galt das Ladebudget in diesem Fall dauerhaft als ungültig. Eine laufende Ladung endete, eine neue begann nicht, und die Wallbox-Anzeige meldete „Angehalten: Messwerte fehlen“, obwohl alle Messwerte vorlagen. Seit 5.5.6 endete die Ladung in diesem Fall nach fünf Minuten, seit 5.6.1 nach einer Minute.
- Wärmepumpe und Heizstab bei ausgeschalteter Speicherregelung: Heizstab, iDM-Wärmepumpen und Wärmepumpen über SG Ready bekommen wieder gemessenen PV-Überschuss zugeteilt. Bisher stand ihnen dafür keine Leistung zur Verfügung. Für Luxtronik-Wärmepumpen gilt das noch nicht. Bei Direktvermarktung darf ein über Shelly geschalteter Zusatzwechselrichter auch bei negativem Preis wieder für hohen Eigenverbrauch einschalten, wenn die Lastfreigabe eingestellt ist.
- Experimentelle Speicherregelung: Fehlt der Wallbox-Messwert nur kurz, gilt das Ladebudget wieder, sobald die Messung da ist. Bisher blieb es dann bis zu 30 Sekunden ungültig; zwei solche Lücken hintereinander konnten die Ladung mit „Angehalten: Messwerte fehlen“ beenden.
- Experimentelle Speicherregelung: Reicht die Sonne nicht für die Mindestleistung, zählt ihr Anteil an der Ladung wieder als Sonnen- und nicht als Akkustrom. Die Ladung selbst war davon nicht betroffen.
- Unverändert gilt: Bei ausgeschalteter Speicherregelung sendet E3DC-Control keine Speicherbefehle. Strom aus dem Akku zählt nicht als PV-Überschuss.

## [5.6.8] – 2027-01-01

Funktions- und Korrekturupdate zu 5.6.7. Neu ist eine experimentelle Automatik für Toshiba-Klimaanlagen, ab Werk aus. Die Matter-Anbindung meldet fünf Kontaktsensoren statt drei Steckdosen, und unter Ubuntu 26.04 funktionieren Update und Dienststeuerung über die Weboberfläche. Ein laufender Verdichter behält auch bei niedrigem Akkustand seine Mindestlaufzeit.

### Neu

- Klimasteuerung für Toshiba (experimentell, ab Werk aus): E3DC-Control heizt oder kühlt über die Toshiba-Cloud, wenn der Raum ein Grad zu kalt oder zu warm ist, der Akku laut Speicherplan die nächsten 24 Stunden fürs Haus reicht und dabei immer mindestens 2 kWh übrig bleiben und das Haus sich überwiegend selbst versorgt. Auf Wunsch läuft die Klimaanlage auch im günstigen Fenster von Octopus Heat mit Netzstrom. Jedes Ein- und Ausschalten durch die Automatik gilt mindestens 60 Minuten; Notstrombetrieb und „Ausschalten“ auf der Klima-Seite wirken sofort. Ob geheizt oder gekühlt wird, entscheidet die mittlere Außentemperatur des Tages.
- Einzustellen ist die Klimasteuerung im Config-Editor unter „Peripherie › Verbraucher › Klimaanlage“ mit „Aus“, „Nur anzeigen“ oder „Steuern“. Die Automatik schaltet nur Innengeräte, die auf der Klima-Seite auf „Automatik“ stehen; Vorgabe ist „Beobachten“: Dort schaltet E3DC-Control nichts von selbst. Temperaturen und Ruhezeit stehen dort je Innengerät. Wird ein Gerät in der Toshiba-App oder mit der Fernbedienung ausgeschaltet, gilt „Beobachten“, bis wieder „Automatik“ gewählt wird.
- Klimaanlage von Hand bedienen: Ein Klick auf den Namen eines Innengeräts öffnet ein Bedienfenster mit Ein und Aus, Temperatur von 18 bis 26 °C, Heizen oder Kühlen, Lüfter und Laufzeit. Läuft das Gerät, werden Änderungen rund drei Sekunden nach der letzten Eingabe gesendet. Bei „Automatik“ gelten sie bis zum nächsten Einschalten durch die Automatik; mit einer Laufzeit endet ein von Hand gestarteter Lauf spätestens dann, und die Automatik bleibt gewählt. Voraussetzung ist „Steuern“.
- Klimaanlage, sofortige Rückmeldung: Wird ein Innengerät mit der Fernbedienung oder in der Toshiba-App bedient, liest E3DC-Control den neuen Stand gleich, statt bis zu fünf Minuten darauf zu warten. Das gilt bei „Steuern“ nach dem ersten Schaltbefehl. Fällt die Verbindung zu Toshiba aus, bleibt es beim Abruf alle fünf Minuten.
- Grenzen der Klimasteuerung: Toshiba weist Anmeldungen und Abfragen zeitweise ab. E3DC-Control versucht es dann meist erst nach einer Stunde wieder; nach einem abgewiesenen Schaltbefehl schaltet es 24 Stunden nichts ein. Ein laufendes Gerät läuft währenddessen mit dem letzten Auftrag weiter, auch bei leerem Akku und im Notstrombetrieb, und lässt sich nur am Gerät oder in der Toshiba-App ausschalten. Beim ersten Schaltbefehl registriert sich E3DC-Control als weiteres Gerät im Toshiba-Konto; die Toshiba-App kann danach eine neue Anmeldung verlangen.
- OVUM-Wärmepumpe (experimentell): Ein Shelly Pro 3EM kann den gesamten Stromverbrauch samt Heizstab messen. Seine Adresse steht im neuen Feld „Shelly für den Gesamtverbrauch“. E3DC-Control liest ihn nur. Hinter dem Shelly darf kein Verbraucher hängen, der schon einzeln gemessen wird. Bleibt das Feld leer, ändert sich nichts.
- Ubuntu 26.04: Der Webserver sperrt dort den Weg, über den die Weboberfläche Updates, Rechte-Reparatur, Modulinstallation und Dienststeuerung startet. Installation und Update erkennen die Sperre und geben nur das Nötige frei. Ist die Sperre auf einer bestehenden Anlage schon wirksam, dieses Update einmal über die Konsole ausführen; der Rettungsweg steht in der Update-Anleitung. Die Weboberfläche nennt jetzt den Grund, statt nur einen Fehlschlag zu melden. Andere Systeme bleiben unverändert.

### Behoben

- Rechteprüfung und Rückfall auf eine Sicherung: Ausgeschaltete Zusatzdienste wie die PV-Prognosediagnose werden nicht mehr gestartet. Bisher konnte ein solcher Startversuch als Fehler zählen und die Wiederherstellung abbrechen; der vorherige Stand blieb dabei in Betrieb.
- Wärmepumpe bei niedrigem Akkustand: Fällt der Akku unter den Mindest-Ladestand für den manuellen Boost, endet der Auftrag, ein laufender Verdichter behält aber seine Mindestlaufzeit. Bei iDM, Dimplex, Stiebel-ISG und SG-Ready schaltete er bisher sofort ab, bei Luxtronik nicht. Auch nach „Aus“ verkürzt ein niedriger Akkustand den Restlauf nicht mehr. Der Akku gibt dadurch in diesem Fall etwas mehr Energie ab. Notstrombetrieb, Hausanschlussgrenze und Geräteschutz wirken weiterhin sofort.
- openWB, Ladestand: Steckte nach einem Auto ein anderes an derselben openWB, konnte die Anzeige den Ladestand des vorigen Autos zeigen. Die Kennung der Wallbox gilt jetzt nicht mehr als Fahrzeug und lässt sich auch nicht mehr als Fahrzeug auswählen.
- openWB Pro und E3DC-Wallbox: Meldet die Fahrzeug-Cloud beim Anstecken genau 0 %, fragt E3DC-Control den Ladestand einmal neu an und weckt damit das Auto. Bisher galt die 0 als echter Wert. Voraussetzung ist ein zugeordnetes Fahrzeug mit Cloud-Anbindung. Kommt die 0 bei gestecktem Auto erst nach einem echten Ladestand, rechnet E3DC-Control mit diesem weiter. Eine 0 bei mindestens 100 km gemeldeter Reichweite gilt als unbekannt. An E3DC-Wallboxen gilt der Cloud-Ladestand jetzt auch für Fahrzeugprofile, die das Cloud-Auto nur über die Zuordnung nennen.
- E3DC-Wallbox mit dem älteren Eintrag „E3/DC“ als Modell: Sie lädt im günstigen Netzfenster, im Ladeplan und nach „Ladung sofort starten“ jetzt auch ohne Sonne aus dem Netz. Bisher bekam sie dafür den Sonnenmodus und wartete auf PV-Überschuss. Der Eintrag kann bleiben, er verhält sich jetzt wie „E3/DC automatisch“. Das gilt auch, wenn kein Modell eingetragen ist.
- Startseite: Ein langer Fahrzeugtext, etwa bei älterem Ladestand, ragt nicht mehr über den Rand der Wallbox-Kachel hinaus.
- E3DC-Wallbox, Ladeziel: Der Ladestand aus der Fahrzeug-Cloud rechnet beim Laden jetzt mit der geladenen Energie weiter, höchstens 20 Prozentpunkte über dem letzten Cloudwert. Bisher verfiel er nach dem Ladebeginn, wenn kein neuer Wert kam. Dann fehlte der Ladeplan, und die Ladung konnte über das Ziel hinauslaufen, zum Beispiel wenn das Auto erst nach dem Anstecken ausgewählt wurde. Voraussetzung ist eine eingetragene Akkukapazität. Meldet die Cloud länger nichts, gilt der Ladestand oberhalb der 20 Prozentpunkte wieder als unbekannt.
- Ersteinrichtung vereinfacht: Der Installer fragt nicht mehr nach dem Port und nur dann nach einer vorhandenen `e3dc.config.txt`, wenn es eine gibt. Die einfache Ansicht des Config-Editors zeigt Adresse, Wallbox 2, Wärmepumpen-Schalter und EEG-Angaben erst, wenn das Gerät oder der Schalter gewählt ist. In der Installationszentrale stehen nicht genutzte Module zugeklappt unter „Weitere Module“ statt rot als „fehlt“. Bestehende Anlagen behalten ihre Einstellungen.
- Config-Editor: Neun Felder ohne Wirkung sind ausgeblendet (vier Weckimpuls-Einstellungen der openWB Pro, Abrechnungsleistung und zwei Ausgleichskosten-Felder, Morgen-Ziel und „Auto/V2X Entladung“ der Direktvermarktung). Gespeicherte Werte bleiben erhalten, an der Regelung ändert sich nichts.
- Klartext an der Wallbox: Startseite und Wallbox-Seite nennen jetzt in einem Satz, warum das Auto lädt oder nicht, zum Beispiel „Wartet auf Sonne: 0,9 kW frei, 1,4 kW nötig“ oder „Strom zu teuer: jetzt 28 ct, Grenze 20 ct“. Bei Bedarf steht darunter, was zu tun ist. Bisher standen dort kurze technische Meldungen; diese bleiben in der Diagnose. Am Laden selbst ändert sich nichts.
- Config-Editor: Der Hilfetext zu „Nebenkosten (ct/kWh)“ sagt jetzt, dass der Wert einschließlich Mehrwertsteuer gilt und Netzentgelte, Umlagen, Stromsteuer und Aufschlag des Anbieters enthält. An der Berechnung ändert sich nichts.
- Klima-Prognose: Der geschätzte Verbrauch der Klimaanlage richtet sich jetzt nach der gemessenen Leistung bei ähnlicher Außentemperatur, beim Heizen wie beim Kühlen. Zeiten, in denen die Anlage aus war, zählen mit; Messausfälle zählen nicht als 0 W. Bisher wurde nur bei Wärme ein Verbrauch geschätzt. Die Klima-Prognose bleibt ab Werk aus und braucht eine gemessene Außentemperatur.

- Ladeplan der Wallbox: Bereits vergangene Viertelstunden werden nicht mehr eingeplant, und die Fertig-Uhrzeit gilt auf die Minute. Ein von Hand eingetragener Ladestand gilt beim Laden weiter.
- Wallbox, Ladefenster: 00:00 bis 23:59 gilt jetzt wie „Kein Zeitfenster“. Bisher endete der Ladeplan um Mitternacht.
- Wallbox, einfache Ansicht: Die Auswahl des Autos wird sofort gespeichert.
- Ladeplan des Speichers: Ein eingetragenes Einspeiselimit gilt auch dann, wenn der E3DC ein größeres meldet.
- Heizstab: Als Grund nennt die Anzeige jetzt auch Pre-Dump und negative Strompreise.
- go-e-Wallbox: Ein Ladeziel in kWh stoppt die Ladung jetzt.
- Standort: Ein Komma statt eines Punkts in den Koordinaten legt die PV-Prognose nicht mehr still.
- Notstrom: Bei einem Netzausfall erscheint das rote Warnfeld, und die Nachricht „Netz ist zurück“ kommt zuverlässig.
- Tagesstatistik: Der erste Stundenlauf des Folgetags ergänzt die letzten Minuten des Vortags. Von Hand geänderte Tage bleiben unverändert.
- Update-Hinweis und automatisches Update laufen im Benachrichtigungsdienst und vergleichen die installierte Version mit dem veröffentlichten Release. Eine Wärmepumpe ist dafür nicht mehr nötig. Nach einem gescheiterten Versuch folgt der nächste am nächsten Tag.
- Diagnosepaket: Auf Bare Metal enthält es die aktuellen Protokolle der Dienste, die ins Systemjournal schreiben. Zugangsdaten in Adressen, Telegram-Token und der Matter-Kopplungscode werden zusätzlich unkenntlich gemacht.
- MQTT: Die Wallboxleistung kommt nach einem Neustart des Brokers wieder an, und „Wallbox lädt“ geht in Home Assistant nach dem Laden wieder aus.
- Telegram: „System gestartet“ kommt nach jedem Neustart des Rechners genau einmal, auch wenn das Netz beim Start noch fehlt.

### Neue Speicherregelung (experimentell, ab Werk aus)

Diese Punkte gelten nur, wenn die neue Speicherregelung eingeschaltet ist.

- Getrennt gemessene Wärmepumpe (Einstellung „Wärmepumpe getrennt gemessen“): Ihre Leistung zählt jetzt zum Verbrauch. Bisher bekam das Auto diese Leistung zusätzlich und lud dafür zeitweise aus Netz oder Akku. Fällt die Messung aus, gilt der letzte Wert bis zu 60 Sekunden weiter.
- „Grundladung stabil“: Bei einer Wolke trägt der Akku die Ladung oberhalb der Akku-Untergrenze. Bisher kam der Strom dafür aus dem Netz.
- Vorentladen (Pre-Dump): Wärmepumpe und Heizstab warten nicht mehr auf die Startzeit der Wallbox, und ihre Freigabe bleibt bis zum Ende des Vorentladens bestehen.
- Akku neben dem ladenden Auto: Lädt das Auto günstig aus dem Netz, lädt der Akku aus übriger Sonne jetzt auch oberhalb der Akku-Untergrenze nach seiner Ladekurve. Bisher galt das nur darunter.
- Auto nimmt weniger als angeboten: Nimmt ein angestecktes Auto länger als 30 Sekunden weniger Leistung, als die Wallbox anbietet, geht der Rest an den nächsten Verbraucher der Reihenfolge. Ein volles Auto belegt nichts mehr. Das Angebot der Wallbox bleibt bestehen, das Auto kann also jederzeit wieder mehr laden. Bisher blieb die volle Leistung für das Auto belegt, und Heizstab oder Wärmepumpe starteten später oder gar nicht.
- Reihenfolge der Verbraucher im laufenden Betrieb: Ein laufender Heizstab weicht jetzt dem Auto oder der Wärmepumpe, wenn sie in der Reihenfolge vor ihm stehen, aber nur so weit sie wirklich Leistung nehmen. Ein stufenloser Heizstab regelt herunter, ein Shelly-Relais schaltet einmal aus. Als frei zählt nur sein Anteil aus PV-Strom. Bisher galt die Reihenfolge nur beim Start. In der Stellung „Voll“ und bei Pre-Dump weicht der Heizstab nicht.

### Geändert

- Wallbox, „Akku bis Abfahrt“: In dieser Betriebsart gibt es keinen Netz-Ladeplan mehr. Ein vorhandener Plan entfällt beim Umstellen, gespeicherte Planstunden bleiben für andere Betriebsarten erhalten. Bisher konnte ein Ladeplan das Auto trotz „Netzladen bleibt gesperrt“ aus dem Netz laden. Reichen Sonne und Akku nicht, ist das Auto zur Abfahrt weniger voll. Wer Netzstunden planen möchte, wählt „Sofort bis Preislimit“. Ausnahme bleibt der eigens eingeschaltete Negativpreis-Boost für die Wallbox.
- Update-Hinweis: Er kommt jetzt auch auf Anlagen ohne Wärmepumpe und in Docker, sofern Benachrichtigungen eingerichtet sind. Abschalten lässt er sich wie bisher bei den Benachrichtigungen. Ein eingeschaltetes automatisches Update wirkt auf Bare Metal jetzt auch ohne Wärmepumpe.
- Matter: Zum Koppeln zeigt die Matter-Seite wieder einen QR-Code. Er entsteht auf dem eigenen Gerät, der Kopplungscode geht nicht ins Internet.
- Matter (experimentell): Statt der Steckdosen gibt es fünf Kontaktsensoren: „Überschuss vorhanden“, „Strom günstig“, „Hausakku voll“, „Auto lädt“ und „Sonne liefert“. „Offen“ heißt, das Signal ist an. Ein Signal wechselt erst, wenn der neue Zustand fünf Minuten anhält. Ohne aktuelle Werte zeigt die App den Sensor nach einer Minute als nicht erreichbar. Die Kopplung bleibt gültig.
- Konfiguration: Uhrzeiten stehen jetzt als echte Uhrzeit statt als Dezimalzahl da, etwa 05:30 statt 5,5: Beginn und Ende von Warmwasser und Zirkulation, Morgen-Zeit der Ladekurve und die Zeiten der beiden Zwischenziele. Vorhandene Einstellungen bleiben unverändert.
- Wärmepumpenseite: In den Einstellungen erscheinen die Erklärungen zu den Feldern jetzt wie im Config-Editor.
- Negative Börsenpreise: Entfällt die Vergütung erst ab dem nächsten 1. Januar, nennt der Hinweis bei Warmwasser, Heizstab und Akkuplatz jetzt diesen Tag. Ab dann wirkt die Einstellung ohne weiteres Zutun.
- Konfiguration: Beim Aufräumen entsteht nur noch dann eine Sicherung, wenn sich wirklich etwas ändert. Entfallene Einstellungen kommen aus einer alten Textkonfiguration nicht mehr zurück.

### Entfallen

- Matter: Die drei Steckdosen „E3DC Wallbox aktiv“, „E3DC PV produziert“ und „E3DC Einspeisung aktiv“. Automationen, die sie verwenden, mit „Auto lädt“, „Sonne liefert“ oder „Überschuss vorhanden“ neu anlegen.
- Klimaanlage: die Betriebsarten „Manuell“ und „Zeitprofil“ sowie die Felder für Tag- und Nachttemperatur, Nachtzeiten, Eco, Leise, High Power und Abfrageintervall. Sie haben nie etwas geschaltet. Alte Werte wirken nicht mehr.
- Wallbox: der experimentelle Zusatzschalter „10-Minuten-Fenster“ für den Wechsel auf drei Phasen. Er hatte keine Wirkung mehr; am Laden ändert sich nichts.
- Wärmepumpe: alte eigene Pausen nach PV-Prognose und Strompreis, die seit Version 5 ab Werk gesperrt waren. Die Quell-Erholung läuft wie bisher als Auftrag des Speicherreglers.

### Dokumentation

- Anleitungen und Hilfeseite sind an das Programm angeglichen: Menünamen, Vorgabewerte und Abläufe stimmen wieder, Beschreibungen nicht vorhandener Funktionen sind entfernt.
- Werte, die sich nicht dauerhaft einstellen ließen, stehen in den Anleitungen zu Ladekurve, Pre-Dump, Direktvermarktung und Speicher jetzt als feste Werte.
- Neu beschrieben sind Klimasteuerung, Klima-Prognose, Matter-Signale, Ubuntu 26.04 und der Shelly an der OVUM-Wärmepumpe. Die Angaben zur Mindestlaufzeit der Wärmepumpe sind berichtigt.

## [5.6.7] – 2026-12-28

Korrektur- und Aufräumupdate zu 5.6.6. Push-Benachrichtigungen verlieren ihre Schlüssel nicht mehr, und eine E3DC-Wallbox, die einen Stopp erst verspätet bestätigt, startet danach wieder. Die neue Speicherregelung (experimentell) lädt das Auto nach einer Wolke wieder mit der Sonne. Einstellungen ohne Wirkung und ungenutzte Programmteile sind entfernt.

### Behoben

- Push-Benachrichtigungen kamen nach einem Update, einem Neustart des Docker-Containers oder nach „Rechte reparieren“ nicht mehr an: Das Aufräumen der Konfiguration löschte dabei die Schlüssel, mit denen E3DC-Control die Nachrichten absendet. Sie bleiben jetzt erhalten. Sind sie schon verloren, das Gerät im Config-Editor bei den Push-Benachrichtigungen einmal mit „Dieses Gerät registrieren“ neu anmelden. Diese Neuanmeldung scheiterte bisher, solange der Browser noch die alte Anmeldung gespeichert hatte.
- Docker mit Bridge-Netzwerk und openWB als Secondary: Die eingetragene Adresse des openWB-Hauptgeräts (`wb_openwb_parent_ip`) ging beim Start des Containers verloren und bleibt jetzt erhalten. Fehlt sie, bitte einmal neu eintragen.
- E3DC-Wallbox: Bestätigte die Box einen Stopp erst, nachdem das Laden schon wieder freigegeben war, blieb die Ladung bis zum Abstecken aus. Jetzt endet die alte Ladung mit der Bestätigung, und die Wallbox startet nach den gewohnten Regeln neu. Ein Stopp direkt an der Box startet weiterhin nichts von selbst.
- Ladegrenze 0 W: Meldete der E3DC noch eine kleine frühere Ladegrenze zurück, sendete E3DC-Control die 0 nicht, und der Speicher durfte in kleinem Umfang weiterladen. Die 0 wird jetzt bei jedem Wechsel einmal gesendet.
- Config-Editor, Ablaufbild der Wallbox: Wartezeiten vor dem Start und bei Wolken stehen dort jetzt so, wie die Regelung sie anwendet (60 Sekunden bis zum Start, 180 Sekunden bis zum Stopp, mindestens die Mindestladezeit).

### Neue Speicherregelung (experimentell, ab Werk aus)

Diese Punkte gelten nur, wenn die neue Speicherregelung eingeschaltet ist.

- Auto nach einer Wolke: Unter dem Mindest-SoC der Wallbox und unter der Ladekurve folgt der Ladestrom eines ladenden Autos wieder der Sonne. Bisher blieb er nach einer Wolke am Mindeststrom, und die Ladung stoppte öfter als nötig. Der Speicher lädt dadurch etwas langsamer. Lädt ein dreiphasiges Auto weniger, als ihm zusteht, startet ein Heizstab oder eine Wärmepumpe, die in der Reihenfolge hinter dem Auto steht, später oder gar nicht.
- Speicher ab 25 kWh: Der Speicher hat vor Auto, Wärmepumpe und Heizstab nur noch bis zur Tageskurve Vorrang. Darüber bekommen die Verbraucher die Sonne zuerst; was sie nicht nehmen, lädt der Speicher weiter bis 80 %. Bisher ging der Speicher bis 80 % vor.
- Pre-Dump vor erwarteter Abregelung: Der Speicher entlädt bei jeder Größe nur noch so weit, wie Platz für die erwartete Abregelung fehlt, gerechnet je Viertelstunde und mit dem Hausverbrauch der Nacht. Die feste Grenze von 80 % für große Speicher entfällt dabei; es gelten das Pre-Dump-Minimum und die Notstromreserve. Mehr als das Doppelte des nötigen Platzes wird nicht entladen; bei später Abregelung kann deshalb ein Teil davon bestehen bleiben. Hard-Pre-Dump und das Entladen vor negativen Börsenpreisen bleiben unverändert.

### Geändert

- Die Mindestladezeit der Wallbox zeigt der Config-Editor jetzt mit mindestens 300 Sekunden an. Damit rechnet die Regelung schon länger; kleinere Werte wirkten nicht. Beim nächsten Speichern wird aus einem kleineren Wert 300.

### Entfallen

- Felder im Config-Editor, die auf die Regelung keinen Einfluss mehr hatten: bei der Wallbox „PV-Netzziel“, „PV-Totbereich“, „Wiedereinschalten“, „Wolken-Halt“, „PV-only Halt-Freigabe“, „PV-only Halt-Gnadenfrist“, „Einschwingfrist Netzbezug“ und „E3DC Floor-Wiederanlauf“, dazu „Preis-Reserve“, „Mindest-Notbremse“ und die Push-Meldung „Automatischer Start“. Gespeicherte Werte bleiben erhalten; einzustellen ist nichts.
- Ungenutzte Programmteile: zwei alte Einrichtungsassistenten für die Kommandozeile, ein altes Luxtronik-Leseprogramm und die Vorlagen im Ordner `Tunnel`. Auf bestehenden Anlagen können die Dateien liegen bleiben; sie werden nicht mehr aufgerufen. Ein bereits eingerichteter Tunnel läuft unverändert weiter.

### Dokumentation

- Die Anleitung für sehr alte Anlagen nennt jetzt den richtigen Befehl für das Update und Python 3.10 als Voraussetzung.
- API, iDM-Wärmepumpe, MQTT, Pre-Dump und Mindestladezeit sind an das tatsächliche Verhalten angepasst.

## [5.6.6] – 2026-12-26

Funktions- und Korrekturupdate zu 5.6.5. Pause, Sperre und Not-Aus der Wallbox gelingen auch bei gestörter Ladeplanung, Ladepläne rechnen nach dem Anstecken und nach neuen Preisen richtig weiter, und von außen verlangt jede Seite mit Anlagendaten die Web-PIN. Neu sind experimentelle Funktionen für negative Börsenpreise, die Anzeige einer OVUM-Wärmepumpe und einer E3DC-Farm. Die neue Speicherregelung (experimentell) regelt Auto, Wärmepumpe und Heizstab ruhiger und nutzt mehr Sonne.

### Neu

- OVUM-Wärmepumpe mit MIRA-Regler (experimentell, nur Anzeige): Im Config-Editor lässt sich der Wärmepumpen-Typ „OVUM MIRA (nur Anzeige)“ mit IP-Adresse wählen. E3DC-Control zeigt dann Status, Leistung ohne Heizstab, berechnete Wärmeleistung und Temperaturen und steuert die Wärmepumpe nicht. Verlauf, Tageswerte und Verbrauchsprognose führen die Wärmepumpe wie jede andere getrennt vom Hausverbrauch; ihr Heizstab bleibt Teil des Hausverbrauchs. Voraussetzung sind ein MIRA-Regler ab Softwarestand 1.1.3, eingeschaltetes Modbus TCP und ein ausgeschalteter Modbus-Login-Code am Display der Wärmepumpe.
- Eigener Außentemperaturfühler für die Wärmepumpe (experimentell, ab Werk aus): Bei Luft-Wasser-Wärmepumpen misst der Fühler am Außengerät beim Abtauen oft falsch. Im Config-Editor lässt sich bei der Anbindung der Wärmepumpe ein Shelly mit Temperaturfühler oder ein MQTT-Wert wählen. Er ersetzt die Außentemperatur der Wärmepumpe für Sommer/Winter, die Temperaturgrenzen, die Verbrauchsprognose und die Anzeige. Fällt er aus, gilt nach 3 Stunden wieder die Wärmepumpe.
- E3DC-Farm im Energiefluss (experimentell, nur Anzeige): Wer mehrere E3DC hinter einem Farm Controller betreibt, kann die einzelnen Geräte im Config-Editor unter „E3DC-Heimspeicher › Verbindung und Leistungsmesser“ mit Name und IP-Adresse eintragen. Das Dashboard zeigt dann je Gerät einen Kreis mit PV-Leistung und Ladestand; ein Klick auf den Kreis „Farm“ öffnet eine Karte mit Strings, Akku, erlaubtem Ladestrom und Zelltemperatur aller Geräte, und der PV-Verlauf zeigt die Strings je Gerät. Die Geräte werden nur gelesen. Summen und Regelung bleiben beim Farm Controller. Ohne eingetragene Geräte ändert sich nichts.
- Akkuplatz vor negativen Börsenpreisen freihalten (experimentell, ab Werk aus): Entfällt die Einspeisevergütung bei negativem Börsenpreis, schiebt die Ladekurve das Laden des Speichers in diese Zeiten. Das Tagesziel bleibt bestehen, der Speicher wird dafür nicht entladen. Statuszeile, Speicherplan und Log nennen Grund und Zeit. Mit der neuen Speicherregelung bleibt der Platz auch frei, wenn ein angestecktes Auto in „PV-Kurve ruhig“ wartet, ohne zu laden. Voraussetzung sind die Angaben unter „Netz & Tarif › Einspeisevergütung (EEG)“ und ein bekannter Börsenpreis; bei eingeschalteter Direktvermarktung bleibt der Schalter ohne Wirkung. Scheint die Sonne schwächer als vorhergesagt, kann abends Ladung fehlen.
- Dafür vorher ins Netz entladen (experimentell, ab Werk aus, nur zusammen mit dem Freihalten): Fehlt vor einem negativen Börsenpreis trotzdem Platz, entlädt der Pre-Dump den Speicher vorher bis zum fehlenden Platz. Untergrenze, Startfenster, Notstromreserve und Einspeisegrenze gelten unverändert. Bei unbekanntem oder negativem Preis im Entladefenster und bei erlaubtem Netzladen des Speichers wird nicht entladen. Jede zusätzliche Entladung lässt den Akku altern; scheint die Sonne schwächer als vorhergesagt, fehlt die Energie abends.
- Heizstab nur bei negativem Börsenpreis (experimentell): Das Feld „PV-Auto“ des Heizstabs hat neben „Aktiviert“ und „Manuell“ eine dritte Auswahl. Damit nutzt der Heizstab, auch an einem Shelly-Relais, überschüssigen Solarstrom nur, solange der Börsenpreis negativ ist und dafür für mindestens einen Teil der Anlage die Einspeisevergütung entfällt; sonst bleibt er aus. Zusätzlicher Netzstrom wird nicht freigegeben, Mindest-SoC und Notstromreserve gelten unverändert. Voraussetzung sind die Angaben unter „Netz & Tarif › Einspeisevergütung (EEG)“.
- Warmwasser bei negativem Börsenpreis (experimentell, ab Werk „Wie gewohnt“): Mit „Wärmepumpe wartet auf das Fenster“ beginnt die Warmwasserzeit an Tagen mit negativem Börsenpreis erst mit dem Preisfenster; bis dahin gilt „Temp Eco“, und der PV-Boost für Warmwasser wartet mit. Danach läuft alles wie gewohnt bis zum Ende der Warmwasserzeit. Eine laufende Ladung, die Heizung und „Warmwasser sofort“ bleiben unberührt. Die Auswahl steht im Config-Editor bei der Warmwasserzeit.
- Bei Luxtronik-Wärmepumpen heizt mit „Heizstab der Wärmepumpe heizt im Fenster“ (experimentell) der eingebaute Heizstab das Warmwasser im Preisfenster, sobald die gemessene Einspeisung seine eingetragene Leistung deckt. E3DC-Control schaltet dafür die Betriebsart Warmwasser am Regler höchstens einmal je Tag um und wieder zurück. Dieser Weg ist vom Hersteller nicht dokumentiert. Schafft es der Heizstab nicht oder lief der Verdichter 30 Tage nicht, lädt die Wärmepumpe.
- Kostenhistorie: Bei negativen Börsenpreisen zeigt sie die Einspeisung, die ausgesetzte Vergütung und den geschätzten Gewinn durch freigehaltenen Akkuplatz. Der Config-Editor erfasst dafür eine zweite Einspeisevergütung, das intelligente Messsystem und den monatlichen Grundpreis für Strombezug. Die Anzeige selbst ändert die Ladesteuerung nicht.
- Das Anlagenbild zeigt in der Computeransicht unter den drei Phasen am Netzanschluss zusätzlich die Netzspannung je Phase, gemessen vom E3DC-Leistungsmesser am Netzanschluss.

### Entfallen

- Die Option „Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“. Sie war ab Werk ausgeschaltet. War sie an, gilt nach dem Update die normale Speicher- und Wallbox-Regelung; einzustellen ist nichts. Das angezeigte Wallbox-Budget kann unter der Ladekurve höher ausfallen als bisher.
- Der seit Langem stillgelegte frühere Speicherregler gehört nicht mehr zum Programm. Auf bestehenden Anlagen kann seine Datei liegen bleiben; sie wird nicht mehr gestartet. Bei einer Rückkehr auf eine ältere Version kann das Update deshalb einmal nachfragen.

### Geändert

- Ladekurve ohne Zwischenziele: Sind beide Zwischenziele auf 0 gestellt (Vorgabe) und ist „Prognose auf 100 %“ nicht gewählt, behält die Ladekurve ihren Verlauf über den Tag. Bisher berechnete E3DC-Control sie bis 14 Uhr immer wieder neu, zur vollen Stunde fiel sie auf den Morgenwert zurück, und der Speicher lud vormittags zeitweise gebremst oder gar nicht, während Solarstrom ins Netz ging. Spürbar war das vor allem bei kleineren Speichern. Verschiebt eine neue Prognose den Beginn der Sonnenstunden um mehr als 15 Minuten nach vorn, passt sich die Ladekurve bis zu ihrem Beginn weiter an.
- Notstrom-Vorhaltung mit Reserve-Netzladen (experimentell, ab Werk aus): Das Nachladen aus dem Netz beginnt erst, wenn mindestens 3 % der Speicherkapazität fehlen, und läuft dann bis zum Ziel. Bisher lud es schon beim kleinsten Fehlbetrag und damit oft in kurzen Stößen. Neu ist das Feld „Höchste Ladeleistung beim Reserve-Netzladen (W)“ für schonendes Laden; bleibt es leer, gilt wie bisher die volle Ladeleistung.
- Messwertgeführter PV-Boost der Luxtronik-Wärmepumpe bei Wolken: Ist die Akku- oder Netzstützung der Wärmepumpe auf 0 gestellt, läuft der Boost bei einer kurzen Wolke weiter und endet nach der Mindestlaufzeit erst, wenn die Sonne länger als die eingestellte Wolkenüberbrückung fehlt (Vorgabe fünf Minuten); bisher endete er dann schon bei der kleinsten Akkuentladung oder beim kleinsten Netzbezug. Eine fünfminütige Wolke kostet bei 2,5 kW Wärmepumpenleistung höchstens rund 0,2 kWh aus dem Akku oder, bei leerem Akku, aus dem Netz.
- Einspeisevergütung: Die amtlichen Sätze für Inbetriebnahmen vom 01.08.2026 bis 31.12.2026 sind hinterlegt. Bisher endete die Tabelle am 31.07.2026, und die Vergütung einer später in Betrieb genommenen Anlage oder Erweiterung blieb leer. Fehlt für ein Datum die Tabelle, nennt der Config-Editor jetzt diesen Grund.
- Verbrauchsprognose nach neu eingerichteter Wärmepumpenmessung: Wird eine Wärmepumpe erstmals getrennt vom Haus gemessen, bleibt die vorhergesagte Summe aus Haus und Wärmepumpe weitgehend erhalten. Bisher lag sie rund drei Wochen lang bei etwa der Hälfte oder weniger und danach einige Tage zu hoch. Die Aufteilung in Haus und Wärmepumpe lernt die Prognose weiterhin in rund vier Wochen. Die Nachtgrenze des Speicherplans lässt einer getrennt gemessenen Wärmepumpe zusätzlich den Anteil, den die Hausprognose unter ihrer Grenze frei lässt.
- Ladestand-Vorschau beim Halten für teurere Stunden: Die Vorschau entscheidet jetzt für jede Viertelstunde neu, ob der Akku hält. Das ändert nur die gezeichnete Linie, nicht die Steuerung.
- Installer, wenig Arbeitsspeicher: Hat das Gerät deutlich weniger als 1 GB Arbeitsspeicher (etwa ein Raspberry Pi Zero), weist die Komplettinstallation vor der Abschlussfrage darauf hin. Sie wird dadurch nicht gesperrt.
- Installer, langsames Internet: Für die Systempakete wartet die Installation jetzt bis zu 30 statt 5 Minuten und bis zu 10 Minuten auf eine gerade belegte Paketverwaltung. Bisher brach sie bei langsamem Internet ab, während die Pakete im Hintergrund weiter installiert wurden, und jeder neue Versuch scheiterte sofort. Vorher werden die Paketlisten aufgefrischt, und scheitert ein Paketschritt, nennt die Zusammenfassung den Grund. Wurde eine Paketinstallation mittendrin unterbrochen, etwa durch einen Stromausfall, führt der Installer sie beim nächsten Start zuerst zu Ende; bisher war dafür `sudo dpkg --configure -a` von Hand nötig.

### Neue Speicherregelung (experimentell, ab Werk aus)

Diese Punkte gelten nur, wenn die neue Speicherregelung eingeschaltet ist und den Speicher führt. Die bestehende Speicherregelung bleibt darin unverändert.

- Start der Wärmepumpe: Die Wärmepumpe bekommt mitgeteilt, wie viel Leistung nach der Verbraucherreihenfolge für sie frei ist, und startet nach ihren eigenen Warte- und Mindestlaufzeiten; ab dem Anlaufen zählt ihre gemessene Leistung genau einmal. Bisher galt ein Startangebot nur kurz, und Wärmepumpen mit längerer Einschaltverzögerung kamen nicht zum Start. Steht die Wärmepumpe in der Reihenfolge vor der Wallbox, startet sie jetzt auch neben einem ladenden Auto; das Auto lädt dann langsamer oder pausiert, bei wenig Sonne öfter als bisher. Die Startseite zeigt die Leistung für die Wärmepumpe als „Frei“ statt als „Budget“.
- Heizstab, Start: Ein stehender Heizstab bekommt erst ab der Schwelle eine Zuteilung, ab der ihn der Heizstab-Dienst einschaltet: ein stufenloser Heizstab (ELWA, Generic-Modbus) ab dem eingestellten Mindestüberschuss (mindestens 500 Watt), ein Shelly-Relais ab seiner Nennleistung.
- Heizstab, Betrieb: Der Heizstab bleibt eingeschaltet, solange die Sonne einen Anteil für ihn liefert, auch wenn er bei heißem Wasser gerade nichts zieht; bisher schaltete ein Shelly-Relais dabei etwa alle 40 Sekunden. Es zählt nur noch, was der Heizstab wirklich verbraucht; den Rest bekommt das Auto (etwa 16 statt 6 Ampere). Nimmt der Heizstab wieder mehr auf, regelt die Wallbox herunter, auch wenn sie in der Reihenfolge vor dem Heizstab steht: Bei wenig Sonne sinkt das Auto dann bis auf den Mindeststrom oder pausiert nach der gewohnten Stopplogik. Unter dem Mindest-SoC des Heizstabs bekommt ein laufender Heizstab keinen Wolkenpuffer aus dem Akku.
- Wallbox, Start aus Sonne: Das Auto startet erst, wenn sein Budget 60 Sekunden lang das 1,1-Fache der Mindestladeleistung trägt; gestoppt wird weiterhin erst unter der einfachen Mindestladeleistung (nach 180 Sekunden und der Mindestladezeit). Bisher lagen beide Schwellen gleich hoch, und bei knapper Sonne startete und stoppte das Auto mehrmals in der Stunde. Starts mit Netzfreigabe oder Akkuanteil und „Schneller Start (6 A)“ bleiben unverändert.
- Wallbox, Start unter dem Mindest-SoC: Ein stehendes Auto startet auch dann, wenn der Sonnenanteil die Startschwelle nur knapp trägt. Bisher war sein Budget schon vor dem Start wie bei einer laufenden Ladung begrenzt.
- Wallbox nach einer Wolke: Der Sonnenanteil des Wallbox-Budgets steigt nach dem Wolkenende innerhalb von 10 Sekunden wieder. Bisher stieg er erst mit der nächsten Rechnung im 30-Sekunden-Takt, und die Ladung konnte kurz nach dem Wolkenende mit „Zu wenig Ladeleistung“ stoppen.
- „PV-Kurve ruhig“ mit wartendem Auto: Steht ein gestecktes Auto, das laden darf, aber nicht lädt (auch ein volles), lädt der Akku den Überschuss bis zur Korridor-Obergrenze der Ladekurve, statt ihn ins Netz zu speisen. Mit dem Start des Autos gilt wieder die Ladekurve.
- „PV-Kurve ruhig“ unter dem Mindest-SoC der Wallbox: Eine laufende Ladung trägt der Hausakku bei Wolken, bis die gewohnte Unterdeckungsregel sie stoppt (Mindeststrom, Stopp nach drei Minuten und erreichter Mindestladezeit). Der Wallbox-Dienst meldet dort jetzt nicht mehr „nur PV“. Die Notstromreserve geht vor.
- „PV-Kurve ruhig“ an der Korridor-Untergrenze: Fällt der Speicher bei einer Wolke unter den Korridor, unterstützt er das Auto ohne Unterbrechung mit dem Wolkenkontingent weiter. Bisher sperrte die Regelung die Entladung an dieser Stelle für etwa zwei Sekunden.
- „Sofort bis Preislimit“ außerhalb des Netzfensters: Ohne offenes Preisfenster, Ladeplan, Marktfreigabe oder Boost lädt die Wallbox wie in „PV-Kurve ruhig“ aus Sonne und Wolkenkontingent und startet nicht aus dem Akku. Bisher nutzte sie dort den Hausakku bis zum Mindest-SoC, auch abends und morgens ohne Sonne.
- Zwei Wallboxen: Ob eine Wallbox den Akku nutzen darf, richtet sich nach ihrem eigenen Modus. Eine Wallbox in „PV + Akku bis Untergrenze“ behält ihren Akku bis zum Mindest-SoC, die andere lädt aus Sonne und Wolkenkontingent. Bekannte Grenze: Steht das Netzfenster der einen offen, bekommt die andere in „PV + Akku bis Untergrenze“ weiterhin keinen Akku.
- Auto im Pre-Dump: Ist die Wallbox für den Pre-Dump freigegeben, lädt das Auto bis zum Pre-Dump-Ziel mit vollem Strom (maximale Entladeleistung abzüglich des Hausbedarfs). Bisher lud es langsamer, und der Rest ging ins Netz. Pre-Dump-Ziel und Notstromreserve bleiben gleich.
- Tagesziel laut Prognose nicht erreichbar: Der Speicher lädt dann, was die Sonne bringt, wie die bestehende Regelung. Bisher lud er auch dann nur mit der Geschwindigkeit der Ladekurve, und überschüssige PV ging ins Netz.
- Laden nach dem Ende der Ladekurve: Das Tagesziel ist ein Mindeststand. Ist die Ladekurve des Tages zu Ende, lädt der Speicher mit der restlichen Sonne weiter; ein ladendes Auto geht weiter vor. Bisher hielt er danach noch bis zu eine Stunde, und der Überschuss ging ins Netz.

### Behoben

- Wallbox, Pause, Sperre und Not-Aus: Trifft der Klick auf ein gleichzeitiges Speichern, versucht E3DC-Control das Ausschalten sofort ein zweites Mal. Bisher ging es mit einer Fehlermeldung verloren, und die Ladung lief weiter, bis erneut geklickt wurde.
- Wallbox bei gestörter Ladeplanung: Pause, Sperre, Not-Aus und das Umstellen auf „Beobachten“ oder auf Laden ohne Netzstrom gelingen unabhängig von Strompreisen und Ladeplanung und werden schneller übernommen, auch bei einem täglich wiederholten Ladeplan. Bisher wurden sie mit einer Fehlermeldung abgelehnt, wenn die Planung ausfiel, die Preise für den Ladeplan fehlten oder der Plan verbraucht war, und die Ladung lief weiter.
- Zwei Wallboxen, Ladeplan: Wird die Betriebsart einer Wallbox umgestellt, bleibt der Ladeplan der anderen unverändert. Bisher löschte das Umstellen auch deren Plan, und das Auto wurde nicht wie geplant geladen. Not-Aus und das bewusste Löschen des Ladeplans wirken wie bisher.
- Zwei Wallboxen, Startseite: Die Kacheln WB 1 und WB 2 zeigen den eingestellten Lademodus der jeweiligen Wallbox; sind die Modi verschieden, steht bei „Wallbox Regelung“ „Modus je Wallbox“. Bisher zeigte die Karte nur einen Modus, als gelte er für beide Wallboxen.
- Wallbox, „Fertig bis“ mit erlaubtem Netz und Ladeplan „Frühestens ab: Jetzt“ mit „Ziel-SoC berechnet Dauer“: Jedes Anstecken plant ohne Umstellen bis zur nächsten Fertig-Uhrzeit, auch mit den günstigen Stunden am Tag und am Abend; bisher begann der nächste Plan erst um Mitternacht. Nach der Uhrzeit plant E3DC-Control erst wieder, wenn das Auto neu angesteckt wird; bleibt es stecken, lädt es bei bekanntem Ladestand nur aus Sonne und Akku weiter. Ohne bekannten Ladestand gilt wie bisher das Preislimit.
- Wallbox, Ladeplan über Mitternacht bei dynamischem Tarif: Kommen am Nachmittag die Preise des Folgetags, rechnet E3DC-Control den Plan neu, solange noch kein geplanter Abschnitt begonnen hat. Bisher blieb es beim ersten Plan, und „3 Stunden zwischen 22 und 6 Uhr“ lud nur bis Mitternacht.
- Wallbox, Mindeststrom je Ladepunkt: Ein eingestellter Mindeststrom bleibt bei Updates und bei der Rechtewartung erhalten. Bisher fiel er dabei auf 6 A zurück.
- Wallbox, Start aus Sonne auf langsamen Geräten: Das Auto startet auch, wenn ein Regeldurchlauf länger als üblich dauert. Bisher begann die Wartezeit von 60 Sekunden dabei immer wieder von vorn.
- Neue Anlagen ohne Wallbox: Der Config-Editor hatte bei Wallbox 1 „E3/DC automatisch“ vorausgewählt und beim ersten Speichern übernommen. Das Dashboard zeigte dann eine Wallbox mit „Wallboxmessung unbekannt“. Neue Anlagen beginnen jetzt mit „Keine Wallbox“; eine vorhandene Wallbox, auch von E3/DC, wird einmal ausgewählt. Bestehende Einstellungen bleiben unverändert; wer keine Wallbox hat und die Warnung sieht, stellt Wallbox 1 einmal auf „Keine Wallbox“.
- Luxtronik-Wärmepumpe und ladendes Auto: Lädt eine von E3DC-Control geregelte Wallbox aus Sonne und fehlt durch eine Wolke Strom, nimmt wieder zuerst die Wallbox zurück, und der messwertgeführte PV-Boost der Wärmepumpe läuft so lange weiter, höchstens 30 Minuten je Ladevorgang; bisher gab die Wärmepumpe zuerst auf.
- iDM-Wärmepumpe nach einem Neustart: Startet der Dienst neu, während E3DC-Control Warmwasser oder Heizung angefordert hat, führt er seine Anforderung ohne neuen Schreibbefehl weiter und nimmt sie am Ende wie gewohnt zurück; die Mindestlaufzeit bleibt erhalten. Bisher konnte die Anforderung stehen bleiben, und die Wärmepumpe heizte ohne Überschuss weiter.
- Pre-Dump gegen Abregeln: Plante E3DC-Control das Entladen schon vor dem Entladefenster, fehlte im Zielladestand der Hausverbrauch bis zum Fensterende. Das Ziel lag dadurch zu hoch, und bei fester Tagesplanung blieb im Akku zu wenig Platz. Der Verbrauch zählt jetzt genau einmal. Vor sonnigen Tagen mit Abregelung entlädt der Akku nachts deshalb tiefer als bisher, und es geht mehr Strom ins Netz. Pre-Dump-Untergrenze und Notstromreserve gelten unverändert.
- Börsenpreise fehlten für den Rest des Tages, wenn SMARD einen ganzen Tag ausließ und danach schon den Folgetag lieferte. Deckt eine Preisquelle die aktuelle Zeit nicht ab, obwohl ihre Werte schon vorher beginnen, nimmt E3DC-Control jetzt den vorhandenen Rückfall (ENTSO-E, aWATTar) und vermerkt „keine Werte für die aktuelle Zeit“ im Log.
- Strompreise und Speicherplan bei Störungen: Scheitert ein Preisabruf, gelten die schon geladenen Preise weiter, solange sie die aktuelle Zeit abdecken; bisher konnten Preisanzeige und Planung sofort leer sein. Kann der Speicherplan nicht berechnet werden, etwa ohne gültigen Ladestand, folgt der nächste Versuch nach 30 Sekunden statt ohne Pause.
- Aktueller Strompreis bei eingestelltem Zeittarif (Octopus Heat, Sondertarif) ohne Börsenpreise: Die Live-Anzeige fiel auf den Grundpreis zurück, statt den Preis der aktuellen Tarifzeit zu nehmen; Preisverlauf und Kostenbuchung zeigten dann im günstigen Fenster zu viel und im teuren zu wenig. Börsentarife sind nicht betroffen.
- Strompreis auf der Startseite: Bei wechselnden Preisen fehlten Tiefst- und Höchstpreis mit Uhrzeit, die Preisstufe (günstig, mittel, teuer) stand auf „unknown“, und die Farben der Preiskachel griffen nicht. Preispfeil und Preiskurve lagen außerdem um ein bis zwei Stunden daneben. Alles zeigt jetzt die richtigen Werte. Bei Festpreis entfällt die Preisstufe.
- Startseite, Minimal-Ansicht: Bei wenigen Verbrauchern, etwa nur einer Wallbox, lag die Ladekurven-Karte über den Kacheln für Speicher, Haus und Netz und über dem Hinweis auf eine fehlende Wallboxmessung. Beide haben jetzt immer ihren eigenen Platz über der Ladekurve.
- Web-PIN bei Zugriff von außen: Jetzt verlangt jede Seite mit Anlagendaten die Anmeldung, auch beim Aufruf über localhost oder eine eigene Domain. Bisher waren einzelne Seiten und der Quelltext der Anmeldeseite mit Anlagendaten wie Standort, PV-Flächen, Speichergröße und Langzeitwerten ohne Anmeldung lesbar. Schalten ließ sich darüber nichts. Beim direkten Aufruf im Heimnetz über die IP-Adresse ändert sich nichts.
- Rückweg aus einem Backup (ohne Docker): Nach einem Update lässt sich das dabei angelegte Backup über das Hauptmenü wieder einspielen; es gelten dann die Einstellungen aus dem Backup. Bisher brach das mit „Betriebskonfiguration wurde während Release-Wechsel verändert“ ab, und die neue Version lief weiter.
- Installer nach einem abgebrochenen Versuch: Startet der Installer aus einem anderen Ordner als beim ersten Versuch, nennt die Meldung jetzt beide Ordner und den Weg weiter: im eingetragenen Ordner mit demselben Benutzer erneut starten.

## [5.6.5] – 2026-12-19

Funktions- und Korrekturupdate zu 5.6.4a. Fehlen bei SMARD die Börsenpreise des Folgetags, ergänzt E3DC-Control sie aus Energy-Charts. Die PV-Einstellungen im Config-Editor sind übersichtlicher; Auswertungen, Speicherplan und Anlagenbild lesen die Dachflächen aus derselben Einstellung wie die Prognose. Die neue Speicherregelung lässt die PV im Halten rund ums Netzladen weiterladen.

### Behoben

- Börsenpreise für den nächsten Tag fehlten, wenn SMARD sie verspätet veröffentlichte: Planung und Preisanzeige sahen abends nur bis Mitternacht. Fehlen ab 14 Uhr die Preise des Folgetags, ergänzt E3DC-Control die fehlenden Viertelstunden jetzt aus Energy-Charts (DE-LU, ohne Token) und vermerkt das als Warnung im Log. Vorhandene SMARD-Werte bleiben unverändert; Tibber, aWATTar und ENTSO-E als gewählte Quelle sind nicht betroffen.

### Geändert

- Neue Speicherregelung (experimentell), Halten rund ums Netzladen nach Börsenpreis: Nach erreichtem Netzladeziel, beim Warten auf das Netzladen und im Negativpreis-Halten lässt die neue Regelung die Ladegrenze offen wie die bestehende Regelung; die PV lädt weiter. Bisher galt dort die Ladegrenze der Ladekurve, über dem Ladeziel 0 W, und überschüssige PV ging ins Netz. Die Markt-Entladesperre für ein späteres teureres Preisfenster lädt weiter nur innerhalb der Ladekurve.

### Anzeige

- Config-Editor, PV-Anlage übersichtlicher: Der Kasten „PV-Flächen und Wechselrichtergruppen“ zeigt keine Kennungen mehr (sie stehen unter „Erweitert“). Die Solcast-Site steht mit ihrem Konto direkt bei der Gruppe bzw. bei jeder Fläche; eine Site für eine ganze Gruppe mit mehreren Flächen oder eine Aufteilung mit Anteilen liegt unter „Erweitert“. Neben dem Winkel der Ausrichtung gibt es eine Auswahl der Himmelsrichtung, freie Winkel bleiben möglich. Ist der Kasten eingerichtet, sind die Zeilen „forecast1“ bis „forecast3“ und FC1 bis FC4 ausgeblendet, weil sie dann nicht wirken; ihre Werte bleiben erhalten. Die Abrufe am Tag stehen direkt beim jeweiligen API-Schlüssel, die Schritt-für-Schritt-Anleitung für das Solcast-Konto steht in der Hilfe („Solcast einrichten“).
- Gesamtleistung der PV-Anlage: Langzeit- und EEG-Auswertung, die theoretische PV-Leistung nach Sonnenstand im Dashboard sowie der Speicherplan nehmen die kWp bei eingerichteter Tabelle „PV-Flächen und Wechselrichtergruppen“ aus der Tabelle, sonst aus den Dachflächen-Zeilen, wie Prognose und Direktvermarktung. Bisher lasen sie nur die Zeilen. Der Speicherplan fand die kWp der Zeilen zudem nie, wenn die Anlage keine Spitzenleistung meldete, und schätzte die Leistung aus der Ladeleistung.
- Anlagenbild (experimentell): Die Dachflächen kommen jetzt aus derselben Einstellung wie Prognose und Schneeschalter. Mit eingerichteter Tabelle „PV-Flächen und Wechselrichtergruppen“ zeigt das Bild die Flächen mit der Bezeichnung der Gruppe und, wenn die E3DC-Flächen je einem String zugeordnet sind, ihre Leistung einzeln. Bisher las das Bild nur die alten Dachflächen-Zeilen und meldete trotz Zuordnung in der Tabelle „Aufteilung je Fläche nicht zugeordnet“.
- Anlagenbild (experimentell): Die Netzkarte nennt die Netzfrequenz, etwa „Netz · 50,01 Hz“, aus derselben Quelle wie die Netzanzeige des Dashboards. Ohne gültigen Wert steht keine Zahl.
- Installationszentrale, Karte der neuen Speicherregelung: Führt die neue Regelung bei aktiver Notstromreserve, beginnt die Zeile „Führung“ mit „Notstromreserve hält“. Die Zeile der Schrankenbefunde nennt, wann der jüngste Befund war („zuletzt heute“ oder Tag und Stunde); sie zählt weiterhin die letzten 14 Tage. Nach einem Update beginnt der Tageszähler „Heute“ neu und nennt seinen Beginn, etwa „(seit 07:45)“; bisher zählte er am Updatetag die Zyklen der vorigen Version mit.
- Vergleichsbetrieb der neuen Speicherregelung: Gibt die neue Regelung bei fehlenden Messdaten (etwa einem kurzen Verbindungsausfall zum E3DC) die Grenzen an das Gerät zurück oder hält sie eine aktive Entladesperre, zählt das nicht mehr als Schrankenbefund „DATEN“ (A3). Das ist der vorgesehene Rückfall; bisher erschien dafür eine rote Zeile. Ein Lade-, Entlade- oder Netzbefehl bei fehlenden Messdaten zählt weiter als Befund. Am Verhalten beider Regelungen ändert sich nichts.

## [5.6.4a] – 2026-12-18

Korrekturupdate zu 5.6.4 für das Speichern im Config-Editor. An der Regelung ändert sich nichts.

### Behoben

- Config-Editor, „Alle Änderungen speichern“ ohne Reaktion: Lag der Wert eines Feldes außerhalb des erlaubten Bereichs und war dessen Bereich zugeklappt, sendete der Browser die Seite nicht ab und zeigte keinen Hinweis. Betroffen waren auch Werte, die schon länger gespeichert waren. Der Config-Editor öffnet jetzt den Bereich, zeigt das Feld und nennt Feld und Grund neben dem Speichern-Knopf, etwa „Nicht gespeichert: ‚Max SoC (%)‘ – Wert muss größer als oder gleich 50 sein.“
- PV-Aufteilung, kWp einer Fläche: Das Feld nimmt jetzt beliebige Nachkommastellen an. Bisher waren nur zwei erlaubt; ein gespeicherter Wert wie 7,565 kWp verhinderte das Speichern der ganzen Seite.

## [5.6.4] – 2026-12-18

Funktions- und Korrekturupdate zu 5.6.3. Die Marktplanung der Direktvermarktung lädt den Speicher in den billigsten Stunden mit PV-Überschuss und sieht dafür 12 Stunden voraus. Die SoC-Prognose zeichnet Halten und Nachladen in einem gemeinsamen Ablauf. Die Verlaufsdiagramme zeigen keine Scheinlücken mehr. Die neue Speicherregelung lässt sich testweise auch bei eingeschalteter Direktvermarktung einschalten.

### Anzeige

- Config-Editor: Der Schalter „Neue Ansichten mit Anlagenbild (Vorschau)“ steht jetzt unter „System › Oberfläche“. Bisher lag er im Abschnitt der Wärmepumpe und war ohne eingerichtete Wärmepumpe nicht erreichbar, obwohl das Anlagenbild des Energieflusses keine Wärmepumpe braucht. Eine gespeicherte Einstellung bleibt erhalten; Pufferfühler und Heizkreispumpe der neuen Wärmepumpen-Ansicht bleiben bei der Wärmepumpe.
- Verlaufsdiagramme (Wallbox und Hausverbrauch): Eine einzelne Probe ohne gültigen Messwert leert nicht mehr den ganzen Diagrammpunkt. Je Punkt (2 bis 15 Minuten, je nach Zeitraum) zählen nur die Proben mit gültigem Messwert; leer bleibt der Punkt erst, wenn keine gültige Probe darin liegt, und er wird nie als 0 W gezeichnet. Eine Unterbrechung der Aufzeichnung erscheint jetzt wie in den Tageswerten erst ab mehr als 5 Minuten als Lücke (bisher ab 2 Minuten). Bisher zeigte das Wallbox-Diagramm während einer laufenden Ladung Lücken von bis zu 15 Minuten, obwohl die Tageswerte denselben Zeitraum vollständig zählten.
- Leistungsverlauf: E3DC-Control schreibt wieder zuverlässig eine Verlaufszeile je Minute. Bisher konnte eine Minute ausfallen, wenn der minütliche Anstoß weniger als 60 Sekunden nach der letzten Zeile kam; die nächste Zeile folgte dann erst nach rund zwei Minuten (auf einzelnen Anlagen etwa jede sechste Minute). Der Mindestabstand zweier Verlaufszeilen beträgt jetzt 45 Sekunden; eine doppelte Zeile derselben Minute bleibt ausgeschlossen.

- SoC-Prognose, Nachladen bei günstigem Preis: Das blaue Feld „Nachladen bei günstigem Preis“ endet jetzt dort, wo die Linie das Ladeziel erreicht. Der Rest des günstigen Fensters erscheint als „Speicher halten“, weil der Speicher dort nicht mehr lädt, sondern bis zum Fensterende gehalten wird. Der Verlauf der Linie und die Regelung bleiben unverändert.
- SoC-Prognose, Hinweis zum Halten: Beginnt ein geplantes Halten nicht am heutigen Tag, nennt der Hinweis den Tag, etwa „Speicher halten ab morgen etwa 08:30 für teurere Stunden“.
- SoC-Prognose, Halten und Nachladen in einer Rechnung: Hält der Speicher für teurere Stunden und ist ein späteres Nachladen geplant, zeigte die Linie bisher das Halten nur bis zum Ende der laufenden Viertelstunde und danach eine Entladung bis zum Nachladen, obwohl der Speicher weiter gehalten wurde. Ursache waren zwei getrennte Vorschauen der Marktplanung (Halten und Nachladen), die einander nicht berücksichtigten. Die Marktplanung schreibt jetzt einen gemeinsamen Ablauf, den die Linie abzeichnet: Halten bis zum Nachladefenster, Laden vom gehaltenen Bestand, danach weiter mit dem Bestand nach dem Laden. Die Regelung selbst bleibt unverändert. Bekannte Grenze: Führt die Marktplanung ein späteres Fenster größer aus, als sie es vorab eingeplant hat, zeigt die Linie dort noch zu wenig Nachladung; daran wird weiter gearbeitet.

### Direktvermarktung

- Marktplanung, Ladezeitpunkt nach Preis: Füllt die Prognose den Speicher ohnehin bis zum Ladeziel, lädt er jetzt in den billigsten Viertelstunden mit PV-Überschuss. Abschnitte davor, deren Verkaufspreis über dem höchsten Preis dieser Ladezeit liegt, werden freigehalten: Das Laden des Speichers ist gesperrt, die PV wird eingespeist, die Hausversorgung aus dem Speicher bleibt möglich. Bisher sah die Marktplanung dafür nur vier Stunden voraus und lud den Speicher oft schon in teureren Stunden. Deckt die Prognose den Füllbedarf nicht, fehlt sie oder liegt der Speicher unter der wirksamen Untergrenze, wird nicht freigehalten. Trifft die Prognose nicht ein, wird der Speicher an diesem Tag nicht ganz voll.
- Marktplanung, Fenster „PV speichern“: Ein ausdrückliches Fenster „PV speichern“ entsteht nur noch bei negativen Preisen. In günstigen Stunden mit positivem Preis lädt der Speicher im Normalbetrieb.
- Marktplanung, Vorlauf: Der Standard von „Preisfenster-Vorlauf“ im Config-Editor beträgt jetzt 720 Minuten (bisher 240). Ein gespeicherter früherer Standard 240 wird beim Update auf 720 gesetzt; andere Werte bleiben unverändert.
- Marktplanung, Einspeisen aus dem Speicher vor einem sonnigen Tag: Füllt die Prognose den Speicher an einem kommenden Tag wieder ganz (der prognostizierte Überschuss deckt den Bereich von der Untergrenze bis voll mit 30 % Aufschlag), endet der Preisvergleich für den Speicherinhalt an der billigsten Überschussstunde dieses Tages. Die teuersten Abschnitte davor dürfen den Inhalt über der Untergrenze verkaufen, auch wenn nach dem Auffüllen noch höhere Preise folgen; bisher wartete der Speicherinhalt auf die teuersten Stunden des ganzen Preiszeitraums. Verkauft wird nur, wenn der Erlös nach Wirkungsgrad und Verschleiß über dem Verkaufspreis der billigsten Überschussstunde des Ladetags liegt. Notstrom-, Haus- und Nachtreserve gelten unverändert. Einzelheiten stehen in der Dokumentation der Direktvermarktung, Abschnitt „Ladezeitpunkt nach Preis und Sonnenzyklus“.

### Speicher

- Neue Speicherregelung bei Direktvermarktung (Test, Standard aus): Mit dem neuen Schalter „Neue Speicherregelung auch bei Direktvermarktung (Test)“ im Config-Editor unter „E3DC-Heimspeicher › Experimentelle Speicherregelung“ führt die neue Speicherregelung den Speicher auch bei eingeschalteter Direktvermarktung. Ohne den Schalter bleibt es wie bisher: Dann führt die bestehende Regelung. Der Schalter wirkt nur zusammen mit „Neue Speicherregelung führt den Speicher (experimentell)“ und nach einem Neustart des Speicherdienstes; Ausschalten wirkt sofort. Die Funktion ist für Feldtests gedacht und im Feld noch nicht belegt; Ablauf, Rückweg und bekannte Eigenheiten stehen in der Dokumentation der Direktvermarktung, Abschnitt „Testbetrieb mit der neuen Speicherregelung“.
- Neue Speicherregelung (experimentell), Planwechsel zur Viertelstunde: Die Ladekurve gilt jetzt wie der Marktplan noch 20 Sekunden über die Viertelstunde, bis der Folgeplan vorliegt. Bisher galt sie genau bis zur Viertelstunde; die neue Speicherregelung gab deshalb zu jeder Viertelstunde die Leistungsgrenzen des Speichers für einige Sekunden frei und setzte sie mit dem Folgeplan wieder (zwei Befehle je Viertelstunde, im Halten kurz eine offene Ladegrenze). Bleibt der Folgeplan länger als 20 Sekunden aus, gilt die Kurve wie bisher nicht mehr. Die bestehende Regelung bleibt unverändert.
- Neue Speicherregelung (experimentell), PV-Überschuss vor der nächsten Ladekurve: Beginnt die nächste Ladekurve erst an einem späteren Kalendertag und liegt ihr Start noch außerhalb des Vorhaltefensters (Standard 8 Stunden), lädt der Speicher den heutigen PV-Überschuss wie bei der bestehenden Regelung. Bisher richtete sich die neue Speicherregelung in dieser Lage schon nach der Kurve des Folgetags und ließ die Ladegrenze geschlossen; der restliche Überschuss des Nachmittags wurde eingespeist. Eine heutige, nahe oder laufende Kurve gilt unverändert.
- Vergleichsbetrieb der neuen Speicherregelung, Aufzeichnung (experimentell, Standard aus): Mit dem Schlüssel `speicherkern_wiedergabe_enable` in der Konfigurationsdatei zeichnet E3DC-Control die Eingangswerte und Entscheidungen des Vergleichsbetriebs im flüchtigen Speicher auf (höchstens 8 MiB, die ältesten Sätze werden überschrieben). Die Datei bleibt auf dem Gerät und gehört in kein Diagnosepaket; sie enthält zeitgenaue Verbrauchsverläufe. Regelung und Gerätebefehle bleiben unverändert; führt die neue Speicherregelung, wird nicht aufgezeichnet. Einzelheiten stehen in der README, Abschnitt „Lokale Wiedergabe der neuen Speicherregelung“.
- Vergleichsbetrieb der neuen Speicherregelung, Diagnose: Der Vergleich hält je Abweichung zusätzlich fest, worauf sie wirkt (keine Wirkung, Budget, Grenze, Modus oder Leistung), und zählt das je Stunde und Tag. Der Diagnose-Export des Vergleichs enthält diese Zählung. Die Regelung bleibt unverändert.
- Neue Speicherregelung, Einspeisen aus dem Speicher in der Direktvermarktung: Fehlt im Marktplan die Untergrenze für den Verkauf, gibt die neue Speicherregelung keinen Verkaufsauftrag mehr. Bisher rechnete sie in diesem Fall mit der Untergrenze 0 % und hätte bis zur Notstromreserve verkauft.
- Neue Speicherregelung (experimentell), Auto lädt gewollt aus dem Netz: Liegt der Speicher hinter seiner Ladekurve und liefert die PV mehr, als das Haus braucht, lädt er seinen Kurvenbedarf jetzt aus der PV weiter, während die Wallbox im freigegebenen Netzfenster aus dem Netz lädt. Bisher hielt der Speicher in dieser Lage und fiel hinter die Ladekurve zurück. Der Ladewert ist höchstens die PV-Leistung nach dem Hausverbrauch ohne Wallbox und höchstens der freie Rahmen des Hausanschlusses je Phase; er wird alle 30 Sekunden neu bestimmt. Ins Auto entlädt der Speicher weiterhin nicht; ohne gültige Messung der Wallbox oder der Netzphasen und bei aktiver Lastspitzenkappung hält er wie bisher. Die bestehende Regelung bleibt unverändert.
- Neue Speicherregelung (experimentell), PV speichern der Direktvermarktung: Die neue Speicherregelung sendet für „PV speichern“ keinen festen Ladebefehl mehr. Bis zum Ziel öffnet sie die Ladegrenze, und der E3DC lädt selbst aus dem Überschuss; Netzbezugswächter, Rampe, Haltezeit und Mindestüberschuss dieses Auftrags entfallen dort. Bei einer harten Exportgrenze öffnet sie bis zur Gerätegrenze; ist für das PV-Speichern nur die E3/DC-PV zugelassen, höchstens bis zum Überschuss der E3/DC-PV. Eine höhere Ladegrenze der normalen Regelung bleibt bestehen. Der Speicher geht in dieser Zeit den Verbrauchern vor; eine Akkufreigabe für Wallbox oder Wärmepumpe ruht so lange, eine Wärmepumpe ohne eigene Akkufreigabe zählt weiter zum Haus. Nimmt ein nicht geregelter Verbraucher den Überschuss, lädt der Speicher in dieser Zeit nicht. Die bestehende Regelung bleibt unverändert und führt bei eingeschalteter Direktvermarktung weiter; der Vergleichsbetrieb führt den Unterschied als gewollte Abweichung.
- Neue Speicherregelung und „Speicherladung auf E3DC-DC begrenzen“: Die neue Speicherregelung wendet diese Begrenzung auf jede Speicherladung außer Netzladen an, die bestehende Regelung nur auf Kurvenladung und DV-PV-Speichern. Hilfetext, Hilfeseite und Dokumentation nennen den Unterschied jetzt. Der Vergleichsbetrieb führt ihn als gewollte Abweichung (Klasse A0), solange die bestehende Regelung den Laderahmen im selben Zyklus nicht behandelt; bisher meldete er dort durchgehend eine funktionale Abweichung (A2), auf Anlagen mit dieser Einstellung etwa in jeder Nachtstunde. Am Verhalten beider Regelungen ändert sich nichts.

## [5.6.3] – 2026-12-14

Funktions- und Korrekturupdate zu 5.6.2. Eine neue Installation fragt in der Konsole nur noch die Verbindung zum E3DC ab und richtet den Rest im Browser ein. Die Lastspitzenkappung begrenzt die Wallboxen jetzt in der Regelung selbst. Ein Heizstab läuft ohne Sonne nur noch aus einem kleinen Wolkenpuffer des Akkus, und der Schalter der gemeinsamen Wärmeplanung entfällt. Die neue Speicherregelung lässt sich als experimentelle Funktion einschalten.

### Installation

- Kürzerer Installer: Eine neue Installation fragt in der Konsole nur noch die Verbindung zum E3DC ab (IP-Adresse, Port, E3DC-Benutzer mit Passwort, RSCP-Passwort) und zum Schluss nach der Speicherregelung; beide Passwörter sind Pflicht und erscheinen bei der Eingabe nicht. Als Benutzer schlägt der Installer den Gerätebenutzer `local.user` vor, der sich ohne Zugangsdaten des E3DC-Portals anmeldet; Geräte ohne dieses Feld verwenden weiter E-Mail und Passwort des E3DC-Portals. Der Installer prüft die Verbindung sofort und meldet, ob der E3DC nicht erreichbar ist, das RSCP-Passwort nicht passt oder Benutzer oder Passwort abgelehnt werden; abgefragt werden dann nur die betroffenen Angaben erneut.
- Anleitung: Der Abschnitt „Vor der Installation“ zeigt zusätzlich, wie das Passwort für `local.user` am Display gesetzt wird (zweite Seite des Benutzerprofils, unter dem RSCP-Passwort). Bestehende Installationen behalten ihre Anmeldung.
- Mit bestehender Verbindung liest der Installer nutzbare Speichergröße, Wechselrichterleistung, Einspeisegrenze, installierte PV-Leistung und eine gemeldete E3DC-Wallbox aus dem E3DC und übernimmt sie nur nach Bestätigung. Nicht oder nicht plausibel gemeldete Werte bleiben leer; auf den E3DC schreibt der Installer nichts.
- Die übrigen 62 Fragen der Konsole entfallen, darunter Strompreise, Wärmepumpe, Wallbox und der Name der Python-Umgebung; sie beginnen mit den Grundwerten und werden im Browser über das Zahnrad › „Einfache Ansicht“ eingerichtet. Vorhandene Dienste für Wärmepumpe und Wallbox erneuert der Installer weiter ohne Rückfrage. Die unbeaufsichtigte Installation und das Update bleiben unverändert.
- Speicherregelung bei einer neuen Installation: Zum Schluss fragt der Installer „Speicherregelung gleich einschalten? [J/n]“. Mit J (Enter) regelt E3DC-Control den Speicher gleich nach dem Start mit Grundwerten (bisher begann die Regelung nach einer Installation über die Konsole erst, wenn die Verbindung im Browser eingetragen war); mit „n“ startet die Speicherregelung ausgeschaltet, E3DC-Control beobachtet nur und sendet dem Speicher nichts, und die Abschlussmeldung nennt den Schalter „Speicherregelung aktiv“ im Browser. Bestehende Installationen, das Update und die unbeaufsichtigte Installation bleiben unverändert.
- Die in der Konsole eingegebene Verbindung steht jetzt auch in der Web-Konfiguration, solange dort noch keine eingetragen ist; bisher blieb sie nach einer neuen Installation dort leer.
- Config-Editor: Die Felder heißen „E3DC-Benutzer (local.user oder Portal-E-Mail)“ und „E3DC-Passwort (local.user oder Portal)“. Der Hinweis „optional“ am Passwort entfällt, und „RSCP konfiguriert“ erscheint erst mit gesetztem Passwort, denn ohne Passwort meldet sich E3DC-Control nicht am E3DC an.

### Wallbox

- Lastspitzenkappung: Der Rest der laufenden Zähler-Viertelstunde begrenzt die Wallboxen jetzt in der Regelung selbst, wie der Hausanschluss und auch beim Laden aus dem Netz; eine laufende Ladung wird darauf gesenkt. Reicht er nicht für den Mindeststrom, hält die Wallbox den Mindeststrom und beendet die Ladung nach drei Minuten, frühestens nach der Mindestladezeit; sie startet wieder, sobald der Rest den Mindeststrom trägt. Bisher wirkte die Kappung nur auf Befehle, die ohnehin gesendet wurden, senkte eine laufende Ladung nicht und konnte eine Absenkung am Hausanschluss zurückhalten. Die eigene Viertelstundenprüfung am Ausgang entfällt.
- Statuszeile der Wallbox (Ersatztext der Dashboard-Karte, Live-Daten und Wallbox-Entscheidungsverlauf): Führt E3DC-Control eine Ladung, nennt die Zeile die Ladefreigabe mit dem angebotenen Strom (etwa „Ladefreigabe 32 A“, bei zwei Wallboxen je Ladepunkt) statt „Wallbox führt autonom“. Sie folgt dem stehenden Angebot und wechselt nicht mehr, wenn das Fahrzeug gegen Ladeende zwischendurch keine Ladung meldet; bisher sprang sie dabei zwischen „Wallbox führt autonom“ und „Warte auf Sonne...“. „Negativpreis-Boost: Wallbox freigegeben“ erscheint nur noch bei negativem Preis; im günstigen Marktfenster ohne negativen Preis steht „Marktfenster: Wallbox freigegeben“. In „Beobachten“ bleibt die Zeile unverändert. Befehle und Regelung ändern sich nicht.
- E3DC-Wallbox ohne Fahrzeug: Steht eine Abschaltung aus der Regelung an (Ende des Ladefensters, fehlende Daten, Fahrzeug abgesteckt), während die Box frisch „kein Fahrzeug“ und keine Leistung meldet, stellt E3DC-Control die Box nur auf den Mindeststrom von 6 A und sendet kein Start-/Stopp-Umschaltsignal mehr, denn an der leeren Box wirkt es nicht. Die Abschaltung gilt damit als ausgeführt, und die Fehlerzeile „Stoppwirkung prüfen“ bzw. „Box reagiert nicht auf den Stopp“ beim nächsten Anstecken entfällt. Ein angestecktes Fahrzeug beginnt so mit 6 A statt mit dem zuletzt eingestellten Strom; ab dem nächsten Regeltakt gilt wieder die Regelung. Auch bei gesperrtem Ladebudget des Speichers ist nur dieses Absenken auf den Mindeststrom erlaubt, Anheben oder Starten ohne Budget bleibt gesperrt. Grenzen: Steht die Box nach dem letzten Befehl von E3DC-Control schon auf 6 A, geht kein weiterer Befehl hinaus; ist kein eigener Befehl bekannt (etwa nach einem Neustart des Dienstes), werden einmal 6 A gesetzt. Nimmt die Box den Befehl nicht an, gilt beim Anstecken bis zum nächsten Regeltakt der zuletzt eingestellte Strom. Pause, Not-Aus und die Ladepunktsperre stoppen unverändert mit Umschaltsignal, und eine laufende Ladung endet am Fensterende, bei fehlenden Daten oder am Hausanschluss weiter mit einem quittierten Stopp. openWB, openWB Pro und go-e sind nicht betroffen.

### Speicher

- Neue Speicherregelung als experimentelle Funktion (Standard aus): Der Schalter „Neue Speicherregelung führt den Speicher (experimentell)“ im Config-Editor unter „E3DC-Heimspeicher › Experimentelle Speicherregelung“ lässt die neue Regelung Akku und Verbraucherbudget steuern; die bestehende Regelung rechnet als Rückweg mit. Zum Testen den Schalter einschalten, speichern, den angebotenen Neustart des Speicherdienstes bestätigen (Docker: Container neu starten), die Karte „Neue Speicherregelung“ in der Installationszentrale beobachten und das Diagnosepaket „Forum kompakt“ senden; es enthält Führungsstunden und Rückweggründe als feste Codes. Rückweg: den Schalter ausschalten; die bestehende Regelung führt sofort, bis zum nächsten Neustart des Speicherdienstes. Grenzen: Bei eingeschalteter Direktvermarktung führt die neue Regelung nicht. Verlangt eine Funktion, die sie nicht abdeckt, oder scheitert ihre Rechnung, führt bis zum nächsten Neustart wieder die bestehende Regelung; die Karte nennt den Grund im Klartext, etwa „Funktion nicht abgedeckt: Lastspitzenkappung“.
- Führt die neue Speicherregelung den Speicher, nennen Dashboard, Installationszentrale und Diagnosepaket sie mit Code und Satz ihres letzten Schritts; das Dashboard zeigt als Zustand ein lesbares Etikett wie „Ladekurve“, „Notstromreserve“ oder „Netzladen“ statt des Codes. Nach einem Rückweg zum bisherigen Regler zeigt die Installationszentrale die Rückweg-Meldung. Hinweis auf eine Wallbox mit Datenausfall, frei verfügbares Verbraucherbudget (MQTT-Freigaben für Wärmepumpe und Heizstab) und die Leistung der laufenden Wärmepumpe kommen dann aus der neuen Regelung.
- Vergleichsbetrieb der neuen Speicherregelung: Hält der bisherige Regler die Entladung wegen der Notstrom-Vorhaltung, zählt eine gleich strenge neue Regelung nicht mehr als Abweichung „strenger“. Ein Zeitraum, in dem die neue Regelung nur dem Etikett nach „strenger“ ist und die Werte gleich sind, zählt nicht mehr zur Dauer einer Abweichung; ein späterer kurzer Übergang gilt deshalb nicht mehr als dauerhafte Abweichung. Die Anteile A1 und A2 in der Installationszentrale können dadurch sinken.
- Vergleichsbetrieb der neuen Speicherregelung bei Direktvermarktung mit Steuerung im Feldbetrieb: Die neue Regelung rechnet die Direktvermarktung dort jetzt mit, statt jeden Zyklus als „Direktvermarktung nicht abgedeckt“ zu zählen; die Karte der Installationszentrale zeigt damit echte Abweichungen. Zyklen, in denen die Direktvermarktungs-Steuerung die Entscheidung selbst stellt, zählt der Vergleich getrennt. Führen kann die neue Regelung bei eingeschalteter Direktvermarktung nicht, auch nicht nach einem Neustart oder wenn die Direktvermarktung im Betrieb eingeschaltet wird.

### Wärmepumpe

- Der experimentelle Schalter „Wärme in die Gesamtplanung einbeziehen“ (gemeinsame Wärmeplanung) entfällt. Die gemeinsame Wärmeplanung hat selbst nie etwas freigegeben; war der Schalter eingeschaltet, starteten PV-Pause, Quell-Erholung und der Wärmepumpenstart bei Pre-Dump nicht mehr, und iDM, Stiebel, Dimplex und SG-Ready kamen nicht zum PV-Start. Diese Funktionen arbeiten jetzt immer wie bisher bei ausgeschaltetem Schalter; für Anlagen mit ausgeschaltetem Schalter (Standard) ändert sich an ihnen nichts. Ein gespeicherter Wert bleibt ohne Wirkung, der Config-Editor zeigt das Feld nicht mehr, und die Konfigurationsbereinigung entfernt den Eintrag.
- Tariffenster-Heizen und Negativpreis-Netzboost brauchen den Schalter nicht mehr; es gelten ihr eigener Schalter (Standard aus) und ihre übrigen Voraussetzungen. Bisher blieben beide ohne den Schalter wirkungslos. Während einer Quell-Erholung startet der Negativpreis-Netzboost nicht.
- Heizstab: Das Marktbudget gilt wie bisher bei ausgeschaltetem Schalter, und die Wärmeplanung sperrt den PV-Betrieb nicht mehr. Die Felder des Heizstab-Netzboosts wirken wie bisher bei ausgeschaltetem Schalter nur in der Diagnose.
- Die Entscheidung der Wärmeplanung steht weiter in den Wärmepumpen- und Heizstabdaten der Diagnose; die eigene Diagnosedatei dafür entfällt.
- Wärmepumpe am Shelly-Pro3EM-Relais: Sie folgt jetzt denselben Ladestandsgrenzen wie die anderen Wärmepumpen. Das Relais startet weiter erst ab dem Mindest-SoC des Heizstabs (`hs_min_soc`); eine laufende Wärmepumpe stoppt erst mehr als 5 Punkte darunter (Stoppschwelle nie unter 5 %, unter ihr startet sie auch nicht) und auch dann erst nach ihrer Mindestlaufzeit. Bisher schaltete ein Ladestand knapp unter der Grenze sofort ab, auch nach wenigen Minuten Laufzeit. Sofort aus schaltet das Relais jetzt im Inselbetrieb (Notstromstatus 1 oder 4), auch bei „AUTO AUS“; ohne Notstromstatus gibt es keine Abschaltung, ohne gültigen Ladestand weiter keinen Start. Der Akku stützt eine laufende Wärmepumpe dadurch bis zum Ende der Mindestlaufzeit, die Notstromreserve bleibt geschützt.
- Heizstab mit Sonne plus Wolkenpuffer: Ein laufender Heizstab lief bisher ohne Sonne unbegrenzt aus dem Akku weiter, weil ihm die Speicherregelung immer seine gemessene Leistung zuteilte. Jetzt folgt sein Befehl dem Sonnenanteil; den Rest trägt der Akku nur aus einem Wolkenpuffer von 0,5 % der Speicherkapazität, mindestens 50 Wh (bei 20 kWh 100 Wh). Der Puffer ist ein Konto, das Sonne über dem Bedarf zurückzahlt, auch während der Heizstab steht. Ist er aufgebraucht, schaltet ein Shelly-Heizstab über den gewohnten Stopp aus, eine ELWA folgt dem Sonnenanteil; wieder starten darf der Heizstab erst, wenn die Sonne das Konto zurückgezahlt hat. Manuelles Vollgas belastet den Puffer nicht. Unter dem Mindest-SoC des Heizstabs gibt es keinen Puffer, an der Notstromreserve bekommt der Heizstab in der Solarautomatik nichts; der Akku entlädt dort auch bei Vollgas nicht. Im Budget zählt weiter seine Istleistung genau einmal. Bei wechselhaftem Wetter kann das Warmwasser abends dadurch weniger heiß sein; eine Pre-Dump-Freigabe bleibt unverändert.
- Heizstab-Dienst: Nach einem eigenen Schaltbefehl wartet er 1,5 s, misst im selben Zyklus nach und schreibt den Status erst mit dieser Messung. Bisher stand bis zum nächsten Zyklus die Leistung vor dem Schalten im Status; die Speicherregelung zählte die eigene Last dann als fremde Hauslast, und ein Shelly-Heizstab konnte beim Start aus dem Stand im Takt des Dienstes ein- und ausschalten. Die Ausschalt-Schwelle (Mindestüberschuss minus 500 W, beim Standardwert 500 W wirkungslos) entfällt: Ein laufender Heizstab folgt allein seiner Zuteilung; eine ELWA mit höherem Mindestüberschuss folgt damit dem Sonnenanteil, statt schon früher auszuschalten. Die neue Speicherregelung wertet die Heizstab-Messung bis 30 s nach der Messzeit (bisher 10 s) und verliert einen laufenden Heizstab so nicht mehr zwischen zwei Messungen.
- Diagnosepaket: „Forum kompakt“ enthält bei eingerichtetem Heizstab dessen Status mit den letzten 20 Ein- und Ausschaltvorgängen (Zeit, Ausgang, Soll- und Istleistung vor und nach dem Schalten, Abstand der Nachmessung, Zuteilung, Modus und Wolkenpuffer), ohne Geräteadressen.
- Heizstab „Vollgas 2h“: Im Inselbetrieb pausiert Vollgas sofort (0 W), der Auftrag bleibt bestehen und läuft nach der Rückkehr des Netzes bis zu seinem Ablauf weiter; die Wärmepumpenseite zeigt dann „Vollgas pausiert (Inselbetrieb)“. Während Vollgas steuert E3DC-Control ein Pro3EM-Wärmepumpenrelais jetzt weiter; bisher blieb es bis zu zwei Stunden unverändert, auch bei Budgetende oder EVU-Sperrkontakt aus.

### Oberfläche

- Anlagenbild (experimentell): Die Netzkarte zeigt den Strom je Phase jetzt mit Richtung. Einspeisung steht mit Minuszeichen (z. B. „L1 −3,8 A“), Bezug ohne. Der Balken zeigt weiter den Betrag als Auslastung der Hausabsicherung, weil die Sicherung Einspeisung und Bezug gleich trägt.
- Anlagenbild (experimentell): Links oben im Himmel steht die Außentemperatur als eine Zeile, z. B. „Außen 3,0 °C · Ø 0,6 °C · Winter“. Quelle, gemittelte Außentemperatur und Jahreszeit sind dieselben wie in der Kopfzeile und auf der Wärmepumpenseite. Ohne gültigen Messwert bleibt die Zeile weg.
- Speicherkarte im Dashboard: Bei aktiver Notstrom-Vorhaltung wechselte der Text laufend zwischen dem vollständigen Stand und „Reglerstatus fehlt oder ist zu alt“, weil ein Status aus derselben Sekunde als künftig galt. Die Altersprüfung rechnet jetzt mit Bruchteilen von Sekunden, die Grenze bleibt 10 s. Im Statustext steht kein leeres Feld mehr zwischen zwei Trennpunkten.

### Dokumentation

- Neuer Abschnitt „Vor der Installation“ in der README und in `doc/Quickstart.md`: Speicherkarte mit dem Raspberry Pi Imager vorbereiten (64-Bit-System, Benutzer, WLAN, Fernzugriff per SSH), vom PC per `ssh` verbinden, RSCP-Passwort am Display des E3DC vergeben (mit Fotos des Menüwegs „Personalisieren › Benutzerprofil“) und was der Installer bei einer neuen Installation abfragt. Die README verweist ganz oben darauf.
- `doc/Quickstart.md` spricht durchgehend mit „du“ an; das Beispiel zum Herunterladen nutzt wie die README den Ordner `$HOME/Install`.

## [5.6.2] – 2026-12-12

Funktions- und Korrekturupdate zu 5.6.1. Der Negativpreis-Boost ist ein Zusatz im Marktpfad und lädt bei negativem Gesamtpreis bis zum Speicherziel; am Hausanschluss hebt die Wallbox den Ladestrom erst an, wenn der Rahmen ihn zwei bis drei Minuten lang trägt. Das Tariffenster-Heizen der Wärmepumpe heizt ab Fensterbeginn und bereitet Warmwasser zum Fensterende; Wärmepumpen mit direktem Startbefehl (etwa iDM) kommen jetzt zum PV-Start. Der Config-Editor ist nach Bereichen gegliedert. Neu und experimentell sind der Zielladen-Plan einer openWB in der Prognose und das Anlagenbild des Energieflusses.

### Speicher

- Die Option „Gleitender Prognosehorizont“ im Zielkurven-Modus „Prognose auf 100%“ entfällt. Sie wirkte seit 5.4.3 nicht mehr, weil die Prognose den dafür nötigen vollständigen Ladbarkeitsnachweis nicht liefert; das Verhalten ändert sich nicht. Ein gespeicherter Wert bleibt ohne Wirkung, der Config-Editor zeigt das Feld nicht mehr, und die Konfigurationsbereinigung entfernt den Eintrag.
- Negativpreis-Boost: Er ist jetzt ein Zusatz im Marktpfad und wirkt nur bei geöffnetem Marktpfad und einem Börsentarif mit echten Preisen. Bei negativem Gesamtpreis lädt der Speicher aus dem Netz bis zum Speicherziel und hält danach ohne Entladung. Das Speicherziel ist der kleinere Wert aus „Speicher max.“ und dem Ladeziel abzüglich der nach dem Negativfenster erwarteten PV und des PV-Puffers; liegt der Ladestand schon darüber, hält der Speicher, ohne aus dem Netz zu laden. Die Freigabe gilt bis zum Ende des zusammenhängenden Negativfensters, auch über die Viertelstundengrenze hinweg. Ist der Boost eingeschaltet, der Marktpfad aber geschlossen oder kein Börsentarif eingestellt, weist die Konfigurationsprüfung darauf hin.
- Negativpreis-Boost: Der bisherige eigene Preis-Boost-Weg entfällt, ebenso das parallele Netzladen nach Preis. Die Felder Preisgrenze, Mindestdauer und SoC-Hysterese des Preis-Boosts entfallen; gespeicherte Werte bleiben ohne Wirkung, und die Konfigurationsprüfung nennt einen gespeicherten Wert, der bisher anders wirkte. Der Boost gilt bei jedem negativen Gesamtpreis.
- „Komfort-Ziel: Speicher max.“ des Ladeprofils „Komfort“ hat einen eigenen Wert. Ist er leer, gilt wie bisher der Höchst-SoC des Negativpreis-Boosts (Standard 80 %).
- Die neue Speicherregelung ist weiter ausgebaut (Verbraucherbudget, Akkustützung der Wallbox, Wärmepumpe). In dieser Version rechnet sie weiterhin nur im Vergleichsbetrieb mit und gibt keine Gerätebefehle; es führt die bestehende Speicherregelung. Die im Vergleich angezeigten Abweichungen können sich dadurch ändern.

### Wallbox

- Beim Netzladen des Akkus hält die Wallbox keinen Anteil für den Akku mehr frei. Ihr Rahmen am Hausanschluss kommt allein aus den gemessenen Phasenwerten des E3DC, in denen die tatsächliche Akkuleistung steckt; der Akku behält seinen Vorrang über den eigenen Netzladerahmen, der die Fahrzeuge nicht mitrechnet. Die Meldung „Vorrang Akku-Netzladen“ entfällt: Begrenzt der Hausanschluss, während der Akku aus dem Netz lädt, nennt die Hausanschluss-Meldung das als Zusatz.
- Am Hausanschluss senkt die Wallbox den Ladestrom weiter sofort, jetzt auf ganze Ampere. Angehoben wird erst, wenn der Rahmen den höheren Strom zwei bis drei Minuten lang trägt; bisher genügte ein Abstand von 0,5 A. Kurz taktende Verbraucher wie ein Induktionskochfeld lassen den Ladestrom so nicht mehr pendeln.
- Liefert der Speicherregler kein neues Budget, hält eine laufende PV- oder Akkuladung den Mindeststrom und endet rund 75 Sekunden nach dem letzten Budget (nach 15 Sekunden gilt es als ungültig, dann läuft die gemeinsame 60-Sekunden-Datenfrist); die eigene, kürzere Frist von 45 Sekunden für das Budget entfällt.
- Im Negativpreis-Boost laden alle freigegebenen Ladepunkte in jeder geregelten Betriebsart aus dem Netz. Beobachten, Pause und Ladepunktsperre bleiben unberührt, und die Grenze des Hausanschlusses je Phase gilt weiter.
- Im Datenhalt zeigt eine Box, die nicht lädt, „Veraltete Daten: kein Ladestart“ statt „Mindeststrom halten“. Status, Befehl und Strom bleiben unverändert.
- Dokumentation: Hinweis, die aktive Speichersteuerung der openWB ausgeschaltet zu lassen, wenn E3DC-Control den E3DC-Speicher regelt.
- Trifft das Lesen der Live-Daten genau auf das Erneuern der Datei durch den Live-Dienst, liest E3DC-Control sofort erneut, statt die Wallbox-Regelung einen Zyklus mit dem Hinweis „Keine frischen Live-Daten“ anzuhalten.

### Wärmepumpe

- Tariffenster-Heizen (experimentell): Bei Wärmeziel „beides“ heizt die Wärmepumpe ab Fensterbeginn; kurz vor Fensterende wechselt der Auftrag auf Warmwasser. Die Wechselzeit liegt so, dass Warmwasser mit seiner erwarteten Dauer vor Fensterende fertig wird. Bisher wartete die Heizung, bis das Warmwasser fertig war, und der Fensteranfang blieb ungenutzt. Liegt Warmwasser über seinem Ziel, läuft die Heizung bis Fensterende.
- Tariffenster-Heizen (experimentell): Der späteste Warmwasser-Start richtet sich nach der beobachteten Dauer plus 10 Minuten Reserve, mindestens nach der Verdichter-Mindestlaufzeit. Die Mindest-Angebotszeit gilt nur noch für Heizaufträge.
- Tariffenster-Heizen (experimentell): Warmwasser liegt wie beim Tagesmaximum auch außerhalb des Energiekontos. Die Energie eines vorangegangenen Heizblocks und ein kleiner Restbedarf sperren den Warmwasser-Auftrag nicht mehr; deckt die PV-Prognose den Bedarf, startet er weiterhin nicht. Heizaufträge zehren den Restbedarf wie bisher auf.
- Tariffenster-Heizen (experimentell): Das Tagesmaximum zählt nur Heizaufträge, Warmwasser zählt nicht. Nach einer Unterbrechung darf ein Neustart jeden Rest nutzen; die Verdichter-Mindestlaufzeit kann das Maximum je Unterbrechung um höchstens ihre Dauer überschreiten.
- Tariffenster-Heizen (experimentell): Tagesmaximum und gezählte Energie berücksichtigen nur Minuten mit laufendem Verdichter und dessen gemessene Leistungsaufnahme. Bisher zählte das Konto ab dem Auftrag mit der eingetragenen Höchstleistung, auch solange die Wärmepumpe nach ihrer eigenen Hysterese noch nicht angelaufen war. Ist der Verdichterzustand unbekannt, zählt E3DC-Control weiterhin vorsichtig Auftragszeit und Höchstleistung.
- Wärmepumpe (Luxtronik): Läuft der Verdichter laut frischer Beobachtung, wartet ein Wechsel zwischen Heizung und Warmwasser nicht mehr auf die Wiedereinschaltsperre. Bisher konnte ein Auftragswechsel nach einem Dienststart bis zur vollen Sperrzeit warten, obwohl der Verdichter durchlief. Nach einem gemessenen Stillstand gilt die Sperre unverändert.
- Wärmepumpe (Luxtronik): Stellt E3DC-Control nur die Warmwasser-Grundstellung her, ohne vorher selbst etwas eingeschaltet zu haben, setzt das keine Haltezeit mehr am Warmwasser-Kanal. Anlagen ohne Warmwasser-Zeitprogramm bereiten Warmwasser im Tariffenster dadurch wieder zur geplanten Zeit.
- Diagnose: Das Tarifprotokoll nennt den Haltegrund des Kanalreglers (etwa die Wiedereinschaltsperre nach einem Schutzstopp) mit Endzeit. Die Rücknahmezeile im Wärmepumpen-Log nennt die zurückgenommenen Kanäle mit Besitzer und die genaue Ursache, etwa „Quellenschutz“; ein Quellenschutz erscheint im Tarifprotokoll nur noch als ein Sperrgrund.
- Wärmepumpe (iDM und andere Anlagen mit direktem Startbefehl): Die Startleistung wird erst reserviert, wenn die Startwartezeit erfüllt ist. Bisher lief die Reservierung ab, bevor der Energiemanager die Startbedingung bestätigte, und der PV-Start kam nie zustande; das galt auch bei der Reihenfolge „Wallbox zuerst“. SG Ready und Luxtronik bleiben unverändert.
- Wärmepumpe: Die Wärmequelle „Sole“ lässt sich als „Sole – Erdsonde“ oder „Sole – Flachkollektor“ wählen; die Regelung behandelt beide weiter als Sole. Die Auswahl bestimmt nur das Bild in der Anlagenansicht.
- Wärmepumpe (Sole) mit PV-Pause: Reicht der gemessene PV-Überschuss für den Start, endet die Quell-Erholung, ohne zusätzlich auf eine deckende Tagesprognose zu warten. Die Prognose erscheint nur noch in der Diagnose; Quellenschutz, Verdichter-Mindestlaufzeit und Wiedereinschaltsperre bleiben unverändert.

### Oberfläche

- Prognose (experimentell): Ist an einer beobachteten openWB (Software 2.x) Zielladen eingestellt, kann die Prognose den Plan anzeigen – von jetzt bis zur Zielzeit, mit Ziel-Ladestand oder Energiemenge und dem Hinweis „nach Strompreis“. Gezeigt wird nur bei angestecktem Auto, Lademodus Zielladen und bestehender Verbindung zur openWB. Schalter „Zielladen der openWB in der Prognose zeigen (experimentell)“ im Config-Editor, Standard aus. Reine Anzeige: Speicherplan, Hauslast und Wallbox-Regelung bleiben unverändert; die einzelnen Ladezeiten bestimmt weiter die openWB.
- Die Erklärung der Speicherregelung im Dashboard und in der Wallbox-Statuszeile kennt den entfallenen Preis-Boost nicht mehr. Logzeilen früherer Versionen dazu erscheinen dort unübersetzt.
- Der Config-Editor gliedert die Einstellungen in Bereiche (E3DC-Heimspeicher, Peripherie mit Erzeugern und Verbrauchern, Netz & Tarif, Standort & Prognose, System) mit Kapiteln als Karten. Die Suche findet Felder mit Pfad und auch unter den bisherigen Gruppennamen; alte Links werden umgelenkt. Schlüssel und Speicherweg bleiben unverändert.
- Die Register der Wärmepumpenseite zeigen das passende Kapitel der Konfiguration und speichern über denselben Weg mit denselben Prüfungen. Die Wärmepumpen-Kachel zeigt Warmwasser und Rücklauf als Markierungen; fehlende iDM-Temperaturen erscheinen als unbekannt statt als 0 °C; Klimazeilen je Gerät erscheinen nur in der ausführlichen Ansicht.
- Das Feld „Deadband kW“ (Register 74) der iDM-Anbindung nimmt den Standard 0,1 an. Bisher sperrte das Eingabefeld bei iDM-Anlagen mit Automatik das Speichern der ganzen Seite.
- Energiefluss als Anlagenbild (experimentell, Standard aus): Der Link „Anlagenbild“ an der Energiefluss-Karte zeigt PV, Netz, Speicher, Haus, Wallboxen, Wärmepumpe, Heizstab und Klima aus den Livedaten, am Handy in zwei Bildstreifen, auf breiten Bildschirmen mit kompakten Wertekarten an den Geräten und einer Taste für Vollbild. Unbekannte Werte erscheinen als „--“ mit Grund, nie als 0. Dashboard, Handy-Ring und Anlagenbild beschriften den Hausverbrauch einheitlich als „Haus inkl. …“; die Zahlen bleiben gleich.
- Vor der Meldung „Wallboxmessung unbekannt“ fragt das Dashboard einmal neu nach. Sie erscheint erst, wenn auch die neue Antwort die Messung als veraltet meldet oder zwei Sekunden lang keine Antwort kommt. Frist und Regelung bleiben unverändert.
- Liefert eine Wallbox keine Messwerte mehr und rechnet die Speicherregelung sie deshalb heraus, zeigt das Dashboard jetzt den zugehörigen Hinweis. Bisher fehlte er, weil die Speicherregelung diese Angabe nicht in ihre Zustandsdatei übernahm, aus der das Dashboard liest. Die Regelung selbst bleibt unverändert.

### Laufzeitdaten

- Weniger Schreib- und Rechenlast: Der Wallbox-Manager schreibt seine Phasendatei nur noch bei einer inhaltlichen Änderung, der Energiemanager liest den Speicherplan nur nach einer Änderung der Datei neu ein, und die Dienste schreiben ihre Zustandsdateien in einem Schreibvorgang. Inhalt und Verhalten bleiben gleich.
- Scheitert die Vergleichsaufnahme der Notstrom-Vorhaltung dauerhaft, nennt das Speicherprotokoll die ersten drei Fehler sofort und danach höchstens eine Zeile je Minute mit der Zahl der Fehler in Folge.

## [5.6.1] – 2026-12-07

Korrektur- und Funktionsupdate zu 5.6.0. Eine Wallboxleistung zählt nur noch mit einer frischen Messung der Box selbst, der Phasenschutz am Hausanschluss stoppt nur eine Wallbox, die einer Absenkung nicht folgt, und die native E3DC-Wallbox sendet Start und Stopp nur bei eindeutig gemeldetem Zustand. Das Tariffenster-Heizen der Wärmepumpe startet jetzt auch beim Netzladen des Akkus, bei gehaltenem Akku und an der Notstromreserve und nutzt im Fenster die eingetragene Wärmepumpenleistung als Grenze für den Netzbezug-Stopp. Die gelernte Netzladeleistung bleibt über Updates und Dienstneustarts erhalten.

### Laufzeitdaten

- E3DC-Control liest die Live-Datei bei einem gleichzeitigen Austausch sofort erneut. So entfällt die seltene Meldung „live_data_py.json nicht lesbar“ bei einem kurzen Dateiaustausch.

### Wärmepumpe

- Tariffenster-Heizen (experimentell): Lädt der Akku im günstigen Fenster aus dem Netz, ruht er oder hält ihn die Speicherregelung nach dem Netzladen mit gesperrter Entladung fest, startet die Wärmepumpe jetzt trotzdem; der Akku speist sie in diesen Fällen nicht. Bisher sperrte jeder andere Speicherauftrag den Tarifstart, sodass das Tariffenster-Heizen in Nächten mit Preis-Netzladen nicht lief. Entlädt der Akku, bleibt der Start wie bisher gesperrt.
- Tariffenster-Heizen (experimentell): Belegt die Speicherregelung, dass der Akku die Wärmepumpe nicht speist (er lädt, ruht oder ist mit gesperrter Entladung gehalten, oder die gemessene Wärmepumpenleistung kommt aus dem Netz), gilt der Mindest-Ladestand für Boosts im Fenster nicht mehr, weder beim Start noch während des Laufs. Bisher blieb die Wärmepumpe bei leerem Akku im günstigen Nachtfenster aus oder endete vorzeitig, obwohl sie nur Netzstrom genutzt hätte. Fehlt dieser Beleg, gilt der Mindest-Ladestand wie bisher; die übrigen Boost-Arten behalten ihn unverändert.
- Tariffenster-Heizen (experimentell): An der Notstromreserve startet und läuft die Wärmepumpe im Fenster jetzt aus dem Netz. Die Speicherregelung sperrt dort die Akkuentladung; das gilt als Beleg, dass der Akku die Wärmepumpe nicht speist. Bisher blieb die Wärmepumpe bei leerem Akku im günstigen Fenster aus. Das gilt, wenn die Notstromreserve in E3DC-Control eingetragen ist. Die Reserve bleibt unverändert geschützt; Inselbetrieb beendet den Auftrag sofort. Hält der E3DC die Reserve selbst, bleibt der Start an der Reserve wie bisher gesperrt, und ein laufender Auftrag endet dort wie bisher.
- Tariffenster-Heizen (experimentell): Im Tariffenster nutzt der Netzbezug-Stopp den eingetragenen elektrischen Profilwert der Wärmepumpe als Grenze, mindestens 2.500 W, solange Tarifaufträge die Wärmepumpe führen oder noch kein Auftrag sie führt. Das gilt auch für den Tarifstart, wenn die Wärmepumpe bei Fensterbeginn schon läuft. Bisher beendete der Netzbezug-Stopp einen Tarifauftrag nach 30 Sekunden, sobald eine Wärmepumpe mit mehr als 2,5 kW aus dem Netz lief, und sperrte in diesem Fall auch den Tarifstart, obwohl der Netzbezug im günstigen Fenster gewollt ist. Außerhalb des Fensters und für alle anderen Boost-Arten bleibt die Grenze bei 2.500 W; die Hausanschlussgrenze wirkt als Summe und je Phase unverändert sofort.
- Tariffenster-Heizen (experimentell): Ist nur Warmwasser zu bereiten, findet die Planung wieder einen Startzeitpunkt im Fenster. Bisher lag der geplante Start so spät, dass die Mindest-Angebotszeit nicht mehr ins Fenster passte, und Warmwasser allein startete nie. Der Start liegt jetzt zehn Minuten vor dem spätesten passenden Zeitpunkt. Mit Heizbedarf beginnt Warmwasser dadurch bis zu 40 Minuten früher, und die Heizung hat danach mehr Zeit im Fenster.
- Shelly-Pro3EM-Relais der Wärmepumpe: Startet der Rechner neu, bevor seine Uhr gestellt ist, behält E3DC-Control die eigene Freigabe und nimmt das Relais im normalen Ablauf wieder zurück. Bisher blieb ein selbst eingeschaltetes Relais in diesem Fall an, bis es von Hand oder von außen ausgeschaltet wurde.

### Konfiguration

- Hilfe und Hinweis zur Fallback-Reserve sagen, dass die eigene Reserve nur die Entladung sperrt und nicht nachlädt. Ohne PV-Überschuss sinkt der Akku durch den Eigenverbrauch des Speichers langsam darunter; dauerhaft hält nur die Notstromreserve im E3DC.

### Prognose

- Eine leer gespeicherte Liste im Kasten „PV-Flächen und Wechselrichtergruppen“ schaltet die PV-Prognose nicht mehr ab. Sie gilt wie keine Liste; es gelten wieder die Flächen aus „Dachflächen & PV-Ausrichtungen“, und der Kasten schlägt sie beim nächsten Öffnen wieder vor. Bisher rechnete die Prognose danach ohne Flächen, der Marktplan blieb unvollständig, und ein geplantes Netzladen in der Nacht konnte entfallen. Eine fehlerhafte Liste bleibt wie bisher ohne Flächenprognose, bis sie korrigiert ist.
- Schneemeldung verlängern: die Meldung beenden und gleich neu melden; die 72 Stunden zählen dann ab der neuen Meldung. Bis die Prognose die neue Meldung übernommen hat, zeigt die Karte „Schnee neu gemeldet, wird übernommen“ statt der alten Frist. Bisher stand dort bis zur Übernahme noch die alte Endzeit. Hilfe und Doku nennen den Weg.

### Anzeige

- Tagesstatistik: Eine Unterbrechung des Verlaufs bis fünf Minuten (Update, Neustart, kurzer Verbindungsausfall) überbrückt E3DC-Control für alle Werte vom Wert davor zum Wert danach, ohne Hinweis. Bei längeren Ausfällen kommt der Hausverbrauch aus den E3DC-Tageszählern; was Wallbox, Wärmepumpe oder Klimaanlage in der Lücke bezogen, zählt dann zum Haus. Die Kachel nennt kurz die Minuten, etwa „Haus (12 Min. Lücke)“; der volle Hinweis steht im Tooltip.

### Diagnose

- Das Diagnosepaket enthält die Liste der PV-Flächen und Wechselrichtergruppen, bereinigt wie die übrige Konfiguration: Gruppen- und Flächenkennungen pseudonymisiert, Solcast-Resource-IDs nicht im Klartext.

### Speicher

- Die SoC-Prognose zeigt ein bereits geplantes späteres Halten des Speichers für teurere Stunden mit dem voraussichtlichen Beginn, auch wenn der Akku das Haus noch versorgt. Nach erreichtem Netzladeauftrag zeigt sie auch den vom Speicherregler gesetzten Halt bis zum Fensterende. Die Regelung bleibt unverändert.
- Hält der Speicher in der laufenden Viertelstunde und ist später ein Netzladen geplant, rechnet die SoC-Prognose nach dieser Viertelstunde genauso wie ohne Halten. Bisher zeigte sie in einer solchen Viertelstunde ein Halten über Nacht und im Ladefenster eine Wartephase mit anschließendem Block statt des Polsters am Fensteranfang; ab der nächsten Viertelstunde stimmte das Bild wieder. Ohne geplantes Nachladen bleibt die Anzeige des Haltens über Nacht. Die Regelung bleibt unverändert.
- E3DC-Control beendet den PV-Tag nicht mehr durch eine Schneemeldung: Tatsächlicher PV-Überschuss lädt den Akku statt an der Ladekurve zurückgehalten zu werden. Die Energieplanung rechnet weiterhin ohne den Ertrag der gemeldeten Dachflächen.
- Netzladen: E3DC-Control behält die gelernte Ladeleistung je Ladezustand bei Updates und Dienstneustarts. Bisher ging sie dabei verloren; die ersten Nächte danach planten mit Startwerten und konnten bei hohem Ladeziel etwa eine halbe Stunde später fertig werden. Nach einem Geräteneustart gelten wieder die Startwerte. Beim Update auf diese Version beginnt die gelernte Ladeleistung noch einmal mit Startwerten.
- Der Hausverbrauch ohne Auto behält sein Vorzeichen (ein Balkonkraftwerk kann ihn negativ machen). Wo ein Recht entsteht (PV-Überschuss, Rahmen für steuerbare Verbraucher, PV-Rahmen der Wallbox), rechnet E3DC-Control mit einer Hauslast, die nie unter 0 sinkt. Ein kurzer Zeitversatz zwischen Boxmessung und E3DC-Werten täuscht so keinen PV-Überschuss vor.

### Wallbox

- Die Wallbox-Karte unterscheidet jetzt eine Absenkung am Hausanschluss, den Vorrang des Akku-Netzladens und den Höchststrom der Ladestation. Im Log stehen gemessene Hauslast und freigehaltener Akku-Anteil je Phase getrennt. Die Laderegelung bleibt unverändert.
- Native E3DC-Wallbox: E3DC-Control sendet eine Stoppflanke nur bei frisch bestätigtem „nicht abgebrochen“ und eine Startflanke nur bei frisch bestätigtem „abgebrochen“. Fehlt das eindeutige Bit, bleibt der Stoppwunsch erhalten, bis die Box ihren Zustand eindeutig meldet. So kann ein Stopp eine bereits gesperrte Box nicht versehentlich wieder freigeben. Ist am Hausanschluss ein Stopp fällig, senkt E3DC-Control während der Bitlücke den laufenden Ladestrom auf den Mindeststrom. Der Stopp bleibt fällig, bis die Box ihn bestätigt oder der Anschlussrahmen den Mindeststrom wieder trägt. Auch beim Fortsetzen einer eigenen Pause in „Beobachten“ bleibt der Freigabeauftrag bis zur eindeutigen Rückmeldung erhalten.
- E3DC-Control akzeptiert native E3DC-Phasenmessungen bis 9 152 W und bildet die Einzelmessung nur aus vollständigen Kanälen einer Antwort. Fehlende Kanäle ergeben keine gemessene Nullleistung. Das Stromangebot bleibt auf 32 A begrenzt.
- E3DC-Control kennzeichnet bei Not-Aus fehlende Ladeleistung als unbekannt, auch wenn der Wallbox-Ladezustand aktuell ist.
- Dashboard und Wallbox-Seite zeigen eine Wallboxmessung nur, solange sie frisch ist (zehn Sekunden ab der Messung). Danach steht dort „Wallboxmessung unbekannt“, mit der Ursache, wenn sie bekannt ist, sonst mit dem Tipp „Verbindung bzw. Sicherung der Wallbox prüfen“. Die Frist gilt nach der Uhr der Anlage; eine falsch gehende Uhr am Handy oder PC macht eine frische Messung nicht ungültig.
- Jede Wallboxleistung zählt nur mit einer frischen Messung der Box selbst (welche Box, wann gemessen, zehn Sekunden gültig). Fehlt sie, gilt die Leistung als unbekannt statt 0 W: Der Hausverbrauch heißt dann „Haus inkl. Wallbox (unbekannt)“, und diese Zeiten fließen nicht in das Lernen der Verbrauchsprognose ein.
- Ohne angeschlossenes Fahrzeug, im Modus „Beobachten“ und während „Akku bis Abfahrt“ fragt E3DC-Control die Wallbox im normalen Ruhetakt ab, mit höchstens vier Sekunden Pause statt fest zehn Sekunden; die Wallboxmessung läuft dort zwischen zwei Abfragen nicht mehr ab.
- Fehlt die Messung einer Wallbox, regelt der Hausakku wie ohne diese Wallbox; die Notstromreserve bleibt geschützt. Bisher begrenzte E3DC-Control die Entladung unterhalb der Hausakku-Untergrenze der Wallbox dann auf eine feste Hausgrundlast plus Wärmepumpe (Messlückenregel). Eine Wallbox ohne Messwerte lässt sich nicht regeln: Lädt das Auto während der Lücke weiter, kann es den Hausakku bis zur Notstromreserve nutzen; ein geplantes Lastfenster mit Speicherschutz zählt die Wallbox dann zum Hausverbrauch und greift wie ohne Wallbox. Meldet eine geregelte Wallbox gültige Messwerte ohne aktuellen Ladeauftrag, deckt der Hausakku unterhalb der Untergrenze weiter nur Haus und Wärmepumpe, jetzt nach dem gemessenen Bedarf. Der Hinweis auf der Wallbox-Karte nennt das.
- Je Ladepunkt zählt genau ein Leistungswert. Weichen E3DC-Gesamtsumme und Einzelmessung der Box voneinander ab, etwa durch Zeitversatz, ist das nur ein Hinweis in der Diagnose. Die Wallboxleistung aus einem Shelly-Zähler (`shelly_wb_ip`) und aus Home Assistant (`e3dc/in/wallbox/power_w`) zählt nicht mehr; eine reine Messwallbox bleibt über „Wallbox-Leistung per MQTT“ mit dem Wallbox-Typ „Keine“ möglich. Doku und MQTT-Assistent nennen diesen Weg.
- Bei der E3/DC Multi Connect rechnet die Hausanzeige wie bei allen E3DC-Wallboxen: Die Ladeleistung steckt nicht im E3DC-Hausverbrauch und wird nicht abgezogen. Die bisherige Schätzung aus dem Vergleich von Hauswert und Bilanz entfällt.
- Fehlen bei laufender Ladung die Phasenwerte des E3DC-Leistungsmessers, hält die Box den Mindeststrom, und die Ladung endet nach 60 Sekunden statt nach fünf Minuten.
- Phasenschutz am Hausanschluss: Folgt eine Wallbox einer Absenkung nicht, stoppt E3DC-Control sie genau einmal: 30 Sekunden nach der Absenkung, wenn ihre Phase dann noch über dem Anschluss liegt, oder 20 Sekunden danach, wenn sie über dem 1,3-fachen Anschlussstrom liegt. Bisher blieb sie in diesem Fall weiter in Betrieb, solange der Rahmen ihren Mindeststrom trug. Eine Box, die der Absenkung folgt, stoppt weiterhin nicht; das gilt auch für Wallboxen, die nur ihre Leistung melden, bei höherer Netzspannung. Eine abweichende Einstellung in der Hersteller-App (openWB Pro, go-e) stellt E3DC-Control zurück statt zu stoppen. Die Fristen zählen nach der Messzeit des E3DC-Leistungsmessers; eine unveränderte Probe verlängert keine Überschreitung mehr.
- Fehlt bei einer externen Wallbox die frische Messung, stoppt der Phasenschutz sie nur noch, wenn eine ihrer eigenen Phasen über dem Anschluss liegt. Bisher reichten eine fremde Phase, das Erreichen von Anschluss minus Reserve oder ein hoher Netzwert bei fehlendem Phasenwert.
- Wallbox-Seite, Fahrzeugzuordnung und manueller Start-SoC („Setzen“): Scheitert das Speichern, weil gerade ein anderer Speichervorgang lief, wiederholt die Seite es nach etwa zweieinhalb Sekunden genau einmal mit denselben Werten. Scheitert auch der zweite Versuch, nennen Abzeichen und Dialog „Gerade wurde gleichzeitig gespeichert. Bitte in einigen Sekunden erneut versuchen.“ statt eines Fehlercodes. Andere Fehler werden nicht wiederholt. Jeder gescheiterte Speichervorgang steht jetzt auch hier im Fehlerjournal des Diagnosepakets. Start, Stopp, Pause, Not-Aus und Ladepunktsperre bleiben unverändert.

## [5.6.0] – 2026-12-02

Funktions- und Korrekturupdate zu 5.5.9. Die Wallbox-Regelung rechnet den Hausanschluss ohne den bisherigen Leistungsfaktor-Zuschlag und senkt die Wallboxen bei einem kleineren Rahmen auf den Mindeststrom, statt sofort zu stoppen; ein volles oder pausierendes Auto begrenzt eine zweite Wallbox nicht mehr. Ein neuer Schneeschalter setzt die PV-Prognose je Dachfläche auf 0 und endet bei ausreichend Licht von selbst, die Verbrauchsprognose lernt jede Nacht, und das Netzladen bei Börsentarifen lädt zum günstigsten Preis im Fenster. Der Eco-Score heißt jetzt Börsenpreis-Index.

### Wärmepumpe

- Dimplex: E3DC-Control erkennt den Verdichterstatus bei eingestellter 0-basierter Adresse wieder richtig und liest die Betriebsstunden passend dazu.
- Shelly-SG-Ready-Wärmepumpe mit separatem EVU-Pausekontakt: Ein EVU-Aus, das E3DC-Control nicht selbst gesetzt hat, bleibt bestehen; ein Boost startet dann nicht, ebenso ohne gültige Rücklesung des Kontakts. Eine eigene EVU-Pause hebt E3DC-Control wieder auf.

### HA-Zweitsystem

- Der Ersatzrechner meldet erkannten Kontaktverlust zum Hauptrechner einmal je Unterbrechung über die eingerichteten Kanäle für Systemwarnungen. Er bleibt auch nach einem Neustart im Warm Standby. Das Web-Update bestätigt den Standby auch bei einem zuvor regelnden Ersatzrechner.

### Heizstab

- Die Einstellung „nur Prognose-Defizit“ beim Heizstab-Netzboost entfällt. Der Netzboost war unabhängig davon immer auf den vorhergesagten fehlenden Wärmebedarf begrenzt; am Verhalten ändert sich nichts. Ein gespeicherter Wert bleibt ohne Wirkung.

- Der schaltende Dienst prüft einen separaten Shelly-EVU-Kontakt im selben Zyklus. Bei bestätigtem Aus oder fehlender gültiger Rücklesung sperrt der Dienst den Start. Bei laufendem eigenem Pro3EM-Auftrag hält der Heizstab-Dienst die Freigabe bei einer EVU-Datenlücke bis zu 45 Sekunden und nimmt sie bei bestätigtem EVU-Aus sofort zurück. Der Energy Manager schließt eine eigene EVU-Pause erst nach bestätigter Rücklesung ab. Geänderte Kontaktzuordnungen gelten nach dem Dienstneustart. Bei „Automatik aus“ nimmt der Heizstab-Dienst ein beim Start eingeschaltet vorgefundenes Pro3EM-Relais ohne eigenen Startbeleg sofort zurück. Das gilt auch beim späteren Wechsel auf „Automatik aus“, solange noch keine Aus-Rücklesung vorliegt.

### Speicher

- Im Vergleichsbetrieb haben Lastspitzenkappe und Pufferhalten denselben Vorrang. Das Viertelstundenkonto begrenzt die Entladung auch bei Pre-Dump, Direktvermarktung und bestätigter geplanter Last. Strengere Entladegrenzen und laufende Ladeaufträge gehen vor.
- Im Vergleichsbetrieb setzt E3DC-Control die Entladegrenze auf genau 0 W, wenn es die Notstromreserve selbst hält. Die Wärme-Zuteilung nutzt dort den aktuellen PV-Überschuss nach Hausverbrauch und Akkuladen. Bei „Automatik aus“ endet die automatische Freigabe in der Vergleichsrechnung sofort.

- E3DC-Control kennzeichnet fehlende RSCP-Werte für Akkugrenzen, Reserveenergie, Abregelung und Heizstableistung als unbekannt. Die Wallbox-Regelung rechnet eine Einschwingreserve nur aus einer belegten Entladegrenze. Für die Phasenzahl aus der nativen Wallbox-Messung braucht sie alle drei Messwerte. Gemessene 0 W bleiben gültig. Ohne frische BMS-Ladegrenze oder konfiguriertes Limit plant der Speicher keine Akkuladung ein. Bei fehlender Entladegrenze beruht der Wallbox-Rahmen allein auf der verfügbaren PV-Leistung.
- E3DC-Control zählt den Freilauf an der vom Gerät gehaltenen Notstromreserve im Vergleichsbetrieb als Übereinstimmung, wenn beide Speicherregelungen dieselben Grenzen nutzen.
- E3DC-Control zeigt bei 0 % Fallback-Reserve und frisch gelesener Gerätereserve einen Hinweis zur Reserve des E3DC. Liegt die eigene Reserve deutlich höher, zeigt die Batterie-Karte den Hinweis zum Angleichen der Gerätereserve.
- Pre-Dump: Rückt der Beginn der PV-Erzeugung nach der ersten Planung des Tages nach vorn, endet das Vorab-Fenster jetzt ebenfalls früher. Bisher konnte der Speicher bis zum zuerst geplanten Ende weiter entladen, obwohl die Ladekurve schon begonnen hatte. Ein späterer Beginn verlängert das Fenster nicht.
- Der Marktpfad stuft Viertelstunden bei dynamischem Tarif allein nach dem Abrechnungspreis als günstig oder teuer ein; der Börsenpreis-Index der Anzeige zählt nicht mehr mit. Ein negativer Börsenpreis macht eine Viertelstunde damit nicht mehr von selbst günstig, es zählt ihr Abrechnungspreis im Vergleich zu den übrigen bekannten Preisen.
- Die Viertelstunden im Speicherplan (`storage_plan.json`) enthalten die Felder `optimization_score`, `pure_eco_score` und `eco_score_available` nicht mehr.
- Netzladen bei Börsentarifen: Unterscheiden sich die Preise im günstigen Fenster, lädt der Speicher den Auftrag als einen Block in der billigsten Lage, statt zuerst ein Drittel am Fensteranfang und den Rest so spät wie möglich zu laden. Der Fensteranfang ist bei Börsentarifen oft der teuerste günstige Slot. Bei gleichem Preis im Fenster (Octopus Heat, Spezialtarif) bleibt der bisherige Ablauf. Die Statuszeile nennt den Beginn „zum günstigsten Preis im Fenster“; steht der Speicher bis dahin an der Notstromreserve, nennt sie neben dem Hinweis auf die Notstromreserve die geplante Ladezeit.

### Prognose

- E3DC-Control erklärt an den Netzladepunkten der SoC-Prognose den Anlauf des Akkus. Nachts erreicht der Akku die volle Ladeleistung nach einigen Minuten, mit PV sofort.
- E3DC-Control kennzeichnet Schneefenster im Archiv der PV-Diagnose und lässt belegte Schneetage bei der Faktorberechnung aus. Die Anzeige benennt den E3DC-DC-Vergleich und unterscheidet eine verworfene Korrektur von der Datensammlung.
- E3DC-Control verwirft in Prognose und Hybridansicht Antworten mit einem älteren Marktplan, sobald die Ansicht einen neueren Plan über die Live-Daten kennt.
- E3DC-Control übernimmt Open-Meteo-Stunden mit Strahlungswerten für alle Dachflächen und gewichtet je Fläche die verfügbaren Wettermodelle. Fehlt ein Quellintervall im Speicherplan, bleibt der PV-Punkt unbekannt. Nach dem Update ruft E3DC-Control Open-Meteo neu ab, wenn der Zwischenspeicher aus einem älteren Rechenstand stammt. Bei DNS-Ausfällen bewertet E3DC-Control die Frische der Wetterquellen wie bei fehlgeschlagenen Anbieterabrufen.
- E3DC-Control ordnet die Prognosestunden von Open-Meteo auch über die Zeitumstellung hinweg richtig zu. Speicherplan und Marktlinie bleiben mit einer gültigen Prognose verfügbar.
- Prognose: Nach Mitternacht fehlte bis zum nächsten Prognoseabruf die letzte Planstunde. Die Anzeige zeigte deshalb bis zu zwei Stunden „Marktplan nicht verfügbar“. Die PV-Prognose reicht jetzt bis zum Planende des nächsten Tages.
- E3DC-Control bietet einen Schneeschalter für die PV-Prognose. Mit „Schnee melden“ (Dashboard-Ansicht „Nur Prognose“, mobil auf der Seite „Prognose“) rechnet die PV-Prognose für die betroffenen Dachflächen mit 0; Speicherplan, Netzladen, Ladekurve, Pre-Dump und Wallbox-Planung sehen denselben Wert. Die Strings je Dachfläche werden im Config-Editor unter „Standort & PV-Prognose“ zugeordnet, auch für mehrere Flächen am selben Wechselrichter; Flächen ohne Zuordnung teilen sich einen Schalter je Wechselrichter. Solcast-Anlagen lassen sich einer Gruppe oder einer einzelnen Fläche zuordnen. Die Schneekarte zeigt je Fläche die nächstliegende von acht Himmelsrichtungen.
- Die Schneemeldung endet bei ausreichend Licht von selbst, wenn die mittlere Leistung einer Prognose-Viertelstunde mindestens die Hälfte der Prognose ohne Schnee erreicht. Mindestens die Hälfte der Viertelstunde muss mit gültigen Messwerten abgedeckt sein. Eigene Dachschalter vergleichen ihre Strings, gemeinsame Schalter die Leistung des jeweiligen Wechselrichters. Spätestens nach 72 Stunden endet die Meldung; „Schneemeldung beenden“ beendet sie jederzeit von Hand, im Dashboard und mobil.
- Das Training der Verbrauchsprognose ist jede Nacht ab 03:00 Uhr fällig statt einmal je Woche am Sonntag; ein verpasstes Training holt E3DC-Control wie bisher zur nächsten vollen Stunde nach. Neue Tage, etwa ein besonders kalter, stehen damit schon am nächsten Morgen im Modell. Das zusätzliche Nachtraining aus der Prognose bei noch unvollständiger Trainingswoche entfällt, weil das nächtliche Training es abdeckt.
- Nach jedem erfolgreichen Training rechnet E3DC-Control die Verbrauchsprognose sofort mit dem neuen Modell neu; bisher wirkte ein neues Modell erst mit dem nächsten Prognoselauf, bis zu zwei Stunden später. `ml_prediction.json` nennt dazu Trainingszeitpunkt (`model_trained_at`) und Kennung (`model_identity`) des geladenen Modells. Leere Felder unter `retraining` bedeuten, dass kein Trainingsversuch offen oder fehlgeschlagen ist.

### Direktvermarktung

- E3DC-Control berechnet den Preis-Score der Direktvermarktung immer selbst aus den Marktpreisen des Planungszeitraums. Der Rückfall auf den Börsenpreis-Index, etwa kurz nach dem Einschalten der Direktvermarktung, entfällt. Im laufenden Betrieb ändert sich dadurch nichts.

### Anzeige

- E3DC-Control öffnet über „Tarifvorschau“ in der Desktop-Navigation und im Mobilmenü direkt die Vorschau im Config-Editor.

- E3DC-Control zeigt auf der Wallbox-Seite kurze Meldungen bei Fehlern, elektrischen Grenzen oder wenn ein Fahrzeug trotz Freigabe nicht lädt. Fehlt die PV-Aufteilung, erscheint ein eigener Wartehinweis. Pause, Ladepunktsperre und Not-Aus sind in beiden Wallbox-Ansichten erkennbar. Die Speicherkarte zeigt den Hinweis auf die Notstromreserve. Die Diagnose zeigt den ausführlichen Entscheidungssatz. Die Ladekurvenkarte nennt den „WB-Entladungsschutz“ auch während der PV-Ladung des Hausspeichers.

- Der Eco-Score heißt jetzt Börsenpreis-Index (100 = niedrigster, 0 = höchster Börsenpreis der nächsten 48 Stunden). Kopfzeile, Netzkarte und Preis-Diagramm zeigen ihn nur noch bei Festpreis, Octopus Heat und Spezialtarif; bei dynamischem Tarif zeigt die Preiskurve dasselbe. Ohne Börsenpreise bleibt die Anzeige leer, bisher stand dort ein Festwert. Wer die Linie im Preis-Diagramm ausgeblendet hatte, muss sie einmal neu ausblenden.
- Hinweistexte in Konfiguration, Hilfe und Speicherzustand sowie zwei Meldungen des Installers sprechen neutral an statt mit „Du“.

### Wallbox

- Die Dokumentation erklärt die getrennten Netz- und PV-Aufträge zweier Wallboxen und die Wahl eines einzigen Systems für die Akkugrenzen bei Betrieb mit evcc.
- Der Schalter „Eco“ im Ladeplan heißt jetzt „Niedrigen Börsenpreis bevorzugen“ und steht nur noch bei Festpreis, Octopus Heat und Spezialtarif zur Wahl. Bei dynamischem Tarif bestimmt allein der Tarifpreis die geplanten Stunden; der gespeicherte Wert bleibt erhalten.
- Die laufende Wallbox-Regelung liest den Index nicht mehr; am Laden ändert sich nichts. Das Feld `eco_score` in `wallbox_native.json` entfällt.
- Auto lädt nicht: Ein gestecktes Auto, das keinen Strom zieht, etwa weil es voll ist oder eine Pause macht, behandelt E3DC-Control wie eine Box ohne Auto. Das Angebot bleibt stehen, ohne Stopp, Sperre oder Absenkung; vom Hausanschluss belegt die Box nur, was sie misst, und vom Budget nimmt sie nichts. Eine zweite Wallbox am selben Hausanschluss bekommt den Rest; seit 5.5.6 blieb sie neben einem vollen Auto begrenzt. Zieht das Auto wieder, etwa zum Vorklimatisieren, gelten die Regeln einer laufenden Ladung. Ohne gültige Phasenwerte, bei einem Ausfall der Aufteilung auf die Boxen oder wenn schon der Hausanschluss ohne die Wallboxen den Mindeststrom nicht trägt, greift der Schutz am Hausanschluss wie bisher. Gilt für alle Wallbox-Typen; eine gespeicherte Ladeende-Sperre älterer Versionen sperrt nicht mehr.
- Hausanschluss ohne Marge: Gemessene Hauslast und Wallboxströme gehen ohne den bisherigen Leistungsfaktor-Zuschlag (Faktor 0,9) in den Rahmen je Phase ein. Die Einstellung „Leistungsfaktor-Reserve Fremdlast“ entfällt; ein gespeicherter Wert wird ignoriert.
- Boxen sinken statt Stopp: Wird der Rahmen je Phase kleiner, etwa durch einen Lastsprung im Haus, ein wieder ladendes Auto oder eine weitere angesteckte Box, sinken die Wallboxen auf den Mindeststrom, statt sofort zu stoppen. Eine dabei verbleibende Überschreitung am Hausanschluss bis 30 Sekunden und bis zum 1,3-fachen Anschlussstrom ist zulässig; länger oder höher stoppt der Phasenschutz wie bisher. Eine Erhöhung braucht einen halben Ampere Abstand zum Deckel, damit der Sollstrom nicht pendelt.
- Messgrenze der Wallbox-Messung: Eine Wallboxmessung gilt erst über 110 % des Höchststroms von 32 A, also über 35,2 A bzw. 9 152 W je Phase, als Störung; darunter geht sie unverändert in Rahmen und Budget ein. Bisher galt schon ein Wert knapp über 32 A als ungültig, etwa 32,4 A an einer openWB Pro mit 32 A; die Box lief dann ohne gültige Messung, und ihr Strom zählte als Hauslast.
- Steckt das Auto und lädt nicht, rechnet der Ladeplan mit dem letzten Cloud-Ladestand dieser Stecksitzung weiter, auch wenn der Abruf älter als die Frist ist (bei Bluelink bisher 35 Minuten bei 30 Minuten Abrufabstand). Bisher fiel er dann auf 0 % zurück und plante für fast die ganze Nacht Ladefenster zu hohen Preisen. Das Protokoll nennt den Stand mit Uhrzeit. E3DC-Control beendet das Halten beim Ladebeginn, beim Abstecken und mit dem nächsten Cloudwert. Bei der nativen E3DC-Wallbox erkennt E3DC-Control den Ladebeginn auch am bestätigten Zuwachs der Sitzungsenergie, wenn Ladebit und Leistung noch keine Ladung melden.
- Laden zwei Wallboxen einphasig auf derselben eingetragenen Netzphase, nennt der Hinweis jetzt auch die Abhilfe: eine Box auf eine andere Netzphase drehen lassen.
- Ladeplanung „Frühestens ab: Jetzt“: Eine Fertig-Uhrzeit, die beim Speichern schon vorbei ist, gilt wie beschrieben für den nächsten Tag. Bisher verwarf E3DC-Control eine abends gespeicherte Planung „Jetzt, fertig bis 7:00“ sofort als abgelaufen; das Auto lud dann nicht nach Plan. Das betraf auch die einfache Ansicht „Fertig bis“. Ein abgelaufenes Fenster ohne spätere Änderung der Einstellungen bleibt verbraucht.

### Hilfe und Dokumentation

- E3DC-Control formuliert die Hinweise in Matter, Webansicht, Update und Konfiguration neutral. Die Hilfe erklärt die Wallbox-Betriebsarten, den Akkuverschleiß, den Prognoseaufschlag für manuelle Speicherziele und das Zyklenlimit der Direktvermarktung.

- Die Docker-Anleitung erklärt, wie sich ein angeforderter Web-Neustart anhand von Startzeit und Gesundheitsstatus bestätigen lässt. Die Anleitung zum Hardwareumzug zeigt, welche Archive optional sind und wie sich übernommene Statistik, Verlauf, Kosten und Lernmodell prüfen lassen.

### Diagnose

- Das Diagnosepaket „Forum kompakt“ enthält automatisch die bereinigte Stundentabelle des Vergleichsbetriebs, sobald sie vorliegt. Sie zeigt bis zu 336 Stunden.
- E3DC-Control zählt in der Wärmediagnose belegte nächtliche Verdichterläufe aus dem Netz, wenn der Akku am vorherigen Tag unter seiner Ladekurve liegt. Datenlücken bleiben erkennbar.

## [5.5.9] – 2026-11-25

Funktions- und Korrekturupdate zu 5.5.8. E3DC-Control verlangt für den Zugriff von außen eine Web-PIN und zeigt das Dashboard im Heimnetz mit Web-PIN ohne Anmeldung. Der Wallbox-Start ist einfacher, Speicher, Direktvermarktung und Lastspitzenkappung regeln ruhiger, das Netzladen folgt auch auf langsameren Geräten Puffer, Pause und Hauptblock, und Einstellungen und Dokumentation lassen sich vollständig durchsuchen.

### Prognose

- E3DC-Control berechnet den Korrekturfaktor der ML-Verbrauchsprognose für Haus und Wärmepumpe gegen die Prognose vor der Korrektur und gleicht dauerhafte Abweichungen dadurch vollständig aus.

- E3DC-Control holt ein verpasstes wöchentliches Training der Verbrauchsprognose nach: Es ist sonntags um 03:00 Uhr fällig und wird nach einem Ausfall oder Neustart zu diesem Zeitpunkt an jedem Wochentag zur nächsten vollen Stunde nachgeholt; ohne prüfbares Modell wartet es nicht bis Sonntag. Nach einem Fehlschlag folgt der nächste Versuch frühestens nach sechs Stunden. Scheitert ein Training, bleibt die Verbrauchsprognose erhalten, solange das bisherige Modell nutzbar ist; bisher wurde sie gelöscht, und der Speicherplan rechnete bis zur nächsten Prognose mit festen Ersatzwerten.

### Wallbox

- E3DC-Control übernimmt an festen E3DC-Wallboxen mit der WBchar6-Kompatibilitätsregelung (Easy Connect und Multi Connect ohne efy-Automatik und ohne eigene Phasenumschaltung) die gemessenen Phasen bis zum Abstecken; vor der ersten Messung gelten Box und Fahrzeugprofil, während Start, Strom und Stopp allein dem Regelkern folgen. Die bisherige 6-A-Phasenerkennung mit eigenem Energiekonto entfällt. Ein einphasiges Fahrzeug ohne einphasiges Profil startet im PV-Modus deshalb erst ab dem dreiphasigen Mindestwert von 4,14 kW. An anderen E3DC-Wallboxen rechnet E3DC-Control ohne Messbeleg und ohne einphasiges Profil weiterhin dreiphasig.

- Eine fest dreiphasige Wallbox startet im PV-Modus auch dann, wenn sie in Ruhe eine Phase meldet.

- Eine feste E3DC-Wallbox mit WBchar6-Kompatibilitätsregelung beginnt die Ladung mit Netzfreigabe, etwa im Ladeplan oder unter dem Preislimit, auch dann, wenn sie in Ruhe eine Phase meldet, höchstens 17 A zulässt und das Fahrzeug keine Phasenangabe hat. Bisher verwarf E3DC-Control den Startbefehl, und die Ladung begann erst nach einem Start am E3DC.

- Kommen nach einer Datenstörung wieder gültige Werte, setzt E3DC-Control eine laufende Wallboxladung nach zehn Sekunden durchgehend gültiger Daten fort, ohne dass eine alte Fehlerfrist sie erneut stoppt. Läuft diese Erholung beim Ablauf der 300-Sekunden-Datenfrist noch, endet die Ladung erst mit der nächsten ungültigen Probe, höchstens rund zehn Sekunden später; bis dahin bleibt der Strom unverändert.

- E3DC-Control verwendet keinen allgemeinen Start-Hold mit zusätzlicher Akkureservierung mehr. Ein PV-Start wartet auf 60 Sekunden ausreichendes Budget aus dem normalen Quellen- und Verbraucherrahmen; eine laufende Ladung folgt der bestehenden Mindestladezeit und der Unterdeckungsprüfung. Das eigenständige Startfenster der openWB Pro hält ein bestätigtes Stromangebot nur, wenn dieses Fenster eröffnet ist, und reserviert dafür keinen Akku. Pause, Ladepunktsperre und Not-Aus wirken unverändert sofort.

- openWB Pro mit „Nach dem Abstecken: Schneller Start (6 A)“: Auch ab der zweiten Stecksitzung beginnt E3DC-Control die Ladung als neue Ladeepisode. Fehlt die Energiequelle, endet sie nach Mindestladezeit und Unterdeckung wie jede andere Ladung. Bisher lief eine solche Ladung ab der zweiten Stecksitzung ohne diese Grenzen weiter und konnte im PV-Modus Strom aus dem Netz beziehen.

- Solange die Ladekurve erst später beginnt, etwa nachts, gilt der PV-Anteil des Wallbox-Budgets nicht mehr als ungültig. Startet ein Fahrzeug nachts ohne Freigabe selbst, endet die Ladung nach der Mindestladezeit mit „Zu wenig Ladeleistung“ statt mit „Messdaten oder Ladebudget fehlen“; an leeren E3DC-Wallboxen entstehen nach einer Ladung dadurch keine Stoppbefehle mehr.

- Hausabsicherung: Die Ladeleistung einer Wallbox wird nach ihren gemessenen Phasenleistungen auf die Netzphasen verteilt, sofern die Box sie meldet; bei der openWB Pro gilt eine Phase außerdem als belegt, solange die Box auf ihr Strom oder Leistung meldet. Fiel an einer openWB Pro in einer einzelnen Messung der Strom einer Phase kurz auf 0 A, während die Leistung weiter gemessen wurde, erschien bisher eine Netzphase für einen Regeltakt freier, als sie war; eine zweite Wallbox auf dieser Phase konnte dadurch kurz über den Rahmen angehoben werden, und der Phasenschutz beendete danach die Ladung der openWB Pro für einige Sekunden.

- Hausabsicherung: Meldet eine openWB Pro beim Anlaufen kurz eine oder zwei Phasen, zählt E3DC-Control nach einem eigenen Start weiter die bestätigte Phasenzahl, bis die Box Strom liefert, höchstens 30 Sekunden ab dem letzten Strombefehl. Bisher konnte eine zweite Wallbox in diesen Sekunden zu viel Strom erhalten, und der Phasenschutz beendete danach eine der beiden Ladungen. Beginnt ein Fahrzeug später oder von selbst zu laden, gilt weiterhin die Meldung der Box.

- Pause und Ladepunktsperre gelten auch, wenn E3DC-Control die Konfigurationsdatei gerade nicht lesen kann: Es gilt der letzte gültig gelesene Stand, bis die Datei wieder lesbar geändert ist. Ein Formfehler in einer anderen Einstellung hebt Pause und Ladepunktsperre ebenfalls nicht auf. Bisher konnte sich der Wallbox-Manager bei unlesbarer Datei beenden oder eine pausierte Ladung wieder aufnehmen.

### Speicher

- E3DC-Control plant spätere Netzladefenster und die Wartezeit eines laufenden Fensters mit der eingestellten Ladeleistung. Dadurch bleibt der Restblock in der Marktprognose auch bei einem vorübergehend unbrauchbaren Anschlussrahmen sichtbar; beim tatsächlichen Laden begrenzt weiterhin der frisch berechnete Phasenrahmen.

- E3DC-Control bewertet die Phasenwerte für die Netzladeplanung mit ihrem Alter beim Lesen; die Rechenzeit nach dem Lesen macht sie nicht mehr ungültig. Fehlen nur Phasenwerte oder Akkuleistung, zählt der Anschlussrahmen in der Planung nicht mehr als 0 W, sondern es gilt die eingestellte Ladeleistung. Bisher konnte der Speicher auf langsameren Geräten zu Beginn eines Preisfensters ohne die vorgesehene Pause bis zum Ziel durchladen; dort gelten Puffer, Pause und Hauptblock jetzt wie auf schnelleren Geräten. Beim Laden begrenzt weiterhin der frisch berechnete Phasenrahmen; ohne gültige Phasenwerte beginnt kein Netzladen. Ein Fenster, das beim Update schon durchgehend lädt, läuft zu Ende.

- Ohne aktive Einspeisegrenze (weder im Config-Editor eingetragen noch vom E3DC gemeldet) wertet E3DC-Control Export oberhalb der Ladekurve nicht mehr als Abregeldruck: Der Speicher hält im Automatikmodus mit Ladegrenze 0 W, und der PV-Überschuss steht Wallbox und Einspeisung zur Verfügung. Den notwendigen Ladeanteil aus PV-Leistung oberhalb der AC-Grenze des Wechselrichters lädt der Speicher weiterhin. Bisher konnte die Ladegrenze in diesem Fall zwischen Laden und Halten pendeln, und mit ihr schwankte das Wallbox-Budget.

- Fehlen Ziel-, Freigabe- und Gerätegrenze der Abregelung, etwa bei ausgeschalteter Speicherregelung, bleiben sie in der Zustandsdatei des Speichers leer statt 0 W; als Quelle steht dann „none“.

- E3DC-Control lernt die Netzladeleistung erst nach Anlauf und Rampe des laufenden Ladebefehls, frühestens nach vier Minuten.

- E3DC-Control setzt marktgeführtes und manuelles Netzladen des Speichers auch bei fehlendem Netzwert fort, solange gültige, frische Phasenwerte des E3DC-Leistungsmessers vorliegen; ohne Phasenwerte beginnt oder läuft kein Netzladen.

- Direktvermarktung: Der Akku verkauft, solange die geplante Entladeleistung den Bedarf des Hauses nach PV deckt (mit der vorhandenen Defizit-Marge); für den Beginn gilt ein kleiner Abstand von rund 6 % der geplanten Leistung. Netzbezug allein beendet den Verkauf nicht mehr. Bisher konnte der Speicher zwischen Verkauf und Automatik pendeln, wenn die Hauslast nach PV über der geplanten Entladeleistung lag. Ist der Hauswert unbekannt, beginnt kein Verkauf.

- Lastspitzenkappung: Unterhalb der Speicherschwelle rechnet E3DC-Control die Entladegrenze einmal je 30 Sekunden aus dem Netzbezug der laufenden Viertelstunde statt in jedem Messtakt aus der Momentanleistung. Die Grenze bleibt bei gleichbleibender Last ruhig, der Akku deckt nur den Anteil oberhalb der eingestellten Grenze, und kleine dauerhafte Überschreitungen werden in derselben Viertelstunde ausgeglichen; der momentane Netzbezug darf dabei zeitweise über der Grenze liegen. Oberhalb der Speicherschwelle entlädt der E3DC frei. Die Netz-Nachladung des Puffers nutzt denselben Takt und hält die Viertelstundengrenze auch bei verzögerter Akkumeldung ein. Die Einstellung „Freigabe-Entprellung“ entfällt. Bisher schrieb E3DC-Control die Grenze bei Dauerlast fast in jedem Messtakt neu, entlud den Puffer teils unnötig, und beim Nachladen konnte die Viertelstunde über der Grenze enden.

### Wärmepumpe

- Dimplex: E3DC-Control liest den Ausgang „Verdichter 1“ des Wärmepumpenmanagers und nutzt ihn als Verdichterstatus. Ist er nicht lesbar oder der Softwarestand unbekannt, gilt wie bisher die elektrische Leistung ab 150 W. Die Wärmepumpen-Seite zeigt den Status mit seiner Quelle und die Betriebsstunden des Verdichters; nicht gelesene Werte bleiben leer. E3DC-Control schreibt dabei nichts in den Wärmepumpenmanager.

### Anzeige

- Die Suche im Config-Editor findet Einstellungen auch über Hilfetext und Hinweiszeile, verknüpft mehrere Suchwörter und markiert die Treffer.
- Die Hilfeseite durchsucht neben den häufigen Fragen die gesamte mitgelieferte Dokumentation, auch ohne Internetverbindung, und zeigt die gefundenen Abschnitte direkt an, Befehle wörtlich mit ihren Zeilenumbrüchen. Überschriften der häufigen Fragen ohne Treffer werden während der Suche ausgeblendet; eine Zeile unter dem Suchfeld führt zu den Treffern in der Dokumentation.
- Die Installationszentrale zeigt oben den „Einrichtungsstand“: was eingerichtet ist, was fehlt und was auffällt, mit Sprung zum passenden Feld oder zur Modulkarte. Ein Haken an einem Dienst heißt „Dienst läuft, Lebenszeichen vor …“; über die Messwerte oder Konten dahinter sagt er nichts. Fehlt das Lebenszeichen, ist es alt oder widersprechen sich die Quellen, steht dort „unbekannt“. Die Hinweise zur Wartung sind verständlicher formuliert („System reparieren“ spielt die neueste veröffentlichte Version ein, auch dieselbe erneut); die Werkzeuge für die Fehlersuche stehen eingeklappt.
- Die Konfigurationsprüfung warnt vor der ausgeschalteten Begrenzung „nur Prognose-Defizit“ nur noch, wenn zusätzliches Heizstabheizen mit Netzstrom eingeschaltet ist; bisher erschien diese Warnung auch ohne Wirkung dauerhaft. Ohne gespeicherten Wert zeigt der Config-Editor den Schalter eingeschaltet, wie E3DC-Control ihn anwendet; bisher erschien er ausgeschaltet und wurde beim ersten Speichern ausgeschaltet. Ein gespeicherter Wert bleibt unverändert.
- Die Konfigurationsprüfung warnt bei Wärmepumpen mit direkter Sollwertvorgabe (Luxtronik, iDM, Stiebel-ISG ohne SG Ready) nicht mehr vor der Start-Verzögerung; bisher erschien diese Warnung schon bei der Grundeinstellung von 30 Sekunden. Bei SG Ready bleibt der Hinweis ab 150 Sekunden.
- Ebenso zeigt der Config-Editor ohne gespeicherten Wert bei der Direktvermarktung die Schalter „PV speichern“, „Kein Verkauf bei Negativpreis“, „Kein Verkauf bei Billigpreis“, „Headroom vor Negativpreis“ und „Headroom vor Billigpreis“ sowie bei der openWB „Autoerkennung“ und „Rolle automatisch“ eingeschaltet, wie E3DC-Control sie anwendet; bisher erschienen sie ausgeschaltet und wurden beim ersten Speichern ausgeschaltet. Gespeicherte Werte bleiben unverändert; auf bestehenden Anlagen mit Direktvermarktung oder openWB lohnt daher ein Blick auf diese Schalter.
- Beim Einschalten der Direktvermarktung und beim Wechsel der Strategie nennt der Config-Editor die ausgeschalteten Zusatzschalter, die in der Grundeinstellung an sind, mit Sprung zum Schalter. Der Hinweis erscheint nur in diesem Moment und ändert keinen Wert.
- Der Schalter „Netzdienlichen Eco-Modus aktivieren“ heißt jetzt „Marktpfad öffnen: bei niedrigen Preisen laden (netzdienlich)“. Eine Zeile darunter zeigt, wofür der Marktpfad offen ist und welche Freigaben ohne ihn nicht wirken; bei Festpreis ist der Schalter ausgeblendet. Die Texte zum Preis-Boost bei negativen Preisen nennen, welche Verbraucher dafür den geöffneten Marktpfad brauchen und wo die Preisgrenze gilt. Die Regelung bleibt unverändert.
- Der Config-Editor zeigt den Heizstab-Netzboost nur noch, wenn ein Heizstab aktiv, der Wärmepumpentyp „Heizstab“ gewählt oder der Netzboost noch eingeschaltet ist. Gespeicherte Werte bleiben erhalten.
- Der Config-Editor zeigt „Vollgas Eco-Min“ und „Pause Eco-Max“ beim Pre-Dump nicht mehr an; die Speicherregelung wertet beide Werte nicht aus. Gespeicherte Werte bleiben erhalten.
- Neuinstallationen speichern beim ersten Anlegen der Konfiguration den geschlossenen Marktpfad und den ausgeschalteten Speicher im Preis-Boost; bisher galten beide ohne gespeicherten Wert in der Regelung als eingeschaltet, im Config-Editor als ausgeschaltet. Bestehende Anlagen behalten ihre Einstellung.
- E3DC-Control berücksichtigt in der Tarifvorschau die Ladefähigkeit späterer günstiger Fenster und zeigt dadurch den Bedarf früherer Netzladungen wie die Marktregelung.
- Beim regulären Planwechsel zur Viertelstunde zeigt die Ladekurve in der ersten Minute neutral „Plan wird aktualisiert.“; bisher erschien dabei kurz rot „Planrevision ist abgelaufen“ bzw. gelb „Runtime gehört zu einer anderen Planrevision“. Bleibt der neue Plan länger aus, erscheint wie bisher die Fehlermeldung.
- Die SoC-Prognose mit Marktplan zeigt belegte spätere Nachladefenster auch dann, wenn gerade keine Speicheraktion ansteht; bisher fehlte die Linie in diesem Fall, etwa abends vor einem nächtlichen Ladefenster.
- Die SoC-Prognose mit Marktplan erscheint auch, wenn der Ladestand knapp unter der Reserve liegt, etwa wenn der Akku auf der Reserve des E3DC steht. Die Linie beginnt am gemessenen Ladestand und sinkt nicht darunter; bisher meldete die Anzeige in diesem Fall „Marktplan nicht verfügbar“.
- Die Ansichten „Prognose“ und „Hybrid“ laden bei einem neuen Marktplan sofort nach; bisher fehlte die Marktlinie nach einem Planwechsel bis zum nächsten Abruf, also bis zu einer Minute.
- Läuft der bestätigte Marktplan an der Viertelstunde ab, zeigt die Prognose bis zum nächsten Abruf neutral „Plan wird aktualisiert“ statt „Marktplan veraltet“. Die Leiste mit den Tagessummen bleibt beim minütlichen Abruf stehen und flackert nicht mehr. Nach einem gescheiterten oder leeren Abruf lädt die Ansicht im Minutentakt weiter; bisher blieb der Takt dann stehen.

### Diagnose

- Der Vergleichsbetrieb der neuen Speicherregelung wertet den Halt an der Notstromreserve nach den wirksamen Grenzen: Halten bestehende und neue Regelung dieselben Grenzen, gilt der Zyklus als gleich; bisher erschien er als Abweichung. Bei nicht abgedeckten Funktionen nennt der Vergleich die fehlende Funktion, etwa Direktvermarktung.

- Lädt der Akku nach Marktplan aus dem Netz, während ein Fahrzeug nach Ladeplan oder im Preisfenster aus dem Netz lädt, lässt die neue Speicherregelung im Vergleichsbetrieb das Akku-Netzladen stehen. Bisher hielt sie den Akku, und der Vergleich zeigte eine Abweichung. Wie bei der bestehenden Regelung kommt das Akku-Netzladen vor den Fahrzeugen.

- Ändert sich bei einem laufenden Netzladeauftrag des Akkus nur die Ladeleistung, etwa durch einen neuen Marktplan, übernimmt die neue Speicherregelung im Vergleichsbetrieb die neue Leistung erst in ihrem nächsten Regeltakt (höchstens 30 s). Ein neues Ende, ein neues Ziel oder ein anderer Auftrag wirken weiterhin sofort. Dieselbe Regel galt bisher nur für das Nachladen des Lastspitzenpuffers.

- Die neue Speicherregelung im Vergleichsbetrieb berechnet Direktvermarktung, Pre-Dump-Netzrückfall, Platzschaffen, Handaufträge, Lastspitzen, Preis-Boost, geplante Lasten und das Verbraucherbudget jetzt selbst aus den vor der Entscheidung gebundenen Eingängen und übernimmt keine Ergebnisse der bestehenden Regelung mehr. Dadurch werden diese Zeiten vergleichbar; bisher erschienen sie als unvergleichbar oder spiegelten nur die bestehende Regelung. Die neue Regelung steuert weiterhin keine Geräte.

- Unvergleichbare Zyklen nennen im Vergleichsbetrieb ihre Ursache und die fehlenden Teilfunktionen; die Installationszentrale zeigt die häufigsten Ursachen des Tages. Ein Schrankenkonflikt in einem unvergleichbaren Zyklus bleibt als verdeckter Konflikt sichtbar.

- Die Regelruhe meldet den Entladungsschutz der Wallbox (Wallbox-Untergrenze) nicht mehr als Konflikt im Speicher-Entscheidungspfad. Seine Entladegrenze zählt jetzt zum Schutz selbst; bisher erschien „storage_path_veto_required“ jedes Mal, wenn dieser Schutz griff, etwa bei einer kurzen Messlücke der Wallbox. Die Regelung bleibt unverändert, Konflikte mit anderen Quellen meldet die Regelruhe weiterhin.

### Sicherheit und Datenschutz

- **Dashboard im Heimnetz mit Web-PIN:** E3DC-Control zeigt Live-Daten, Diagramme, Prognose und Tagesstatistik einschließlich Archivtagen ohne Anmeldung mit denselben vollständigen Daten wie ohne PIN; Kostenhistorie, geschützte Ansichten und Schaltfunktionen benötigen weiterhin die Anmeldung. E3DC-Control verlangt auch für einen Proxy oder Tunnel auf demselben Gerät die Anmeldung, wenn dieser die Anlage über `127.0.0.1`/`localhost` anspricht und der Zugriff mit einer solchen Absenderadresse ankommt. Ein Ziel über die Heimnetz-Adresse fällt bei lokalem Namen und Heimnetz-Absender unter die Ausnahme. Für eine Anzeige direkt am Gerät das Dashboard über dessen Heimnetz-Adresse öffnen; über `localhost` verlangt E3DC-Control die Anmeldung. E3DC-Control schützt bei gesetzter Web-PIN Einstellungen und Schaltfunktionen auch bei Zugriffen aus dem Internet. Für eine Internetfreigabe eine Web-PIN setzen. Über den dokumentierten Cloudflare-Tunnel schützt die PIN auch das Dashboard, weil der Tunnel den öffentlichen Namen durchreicht. Ersetzt ein Reverse-Proxy oder eine Docker-Portweiterleitung den Absender durch eine interne Adresse und den aufgerufenen Namen durch einen lokalen Namen, kann E3DC-Control den Zugriff von außen nicht erkennen; die Dashboard-Daten bleiben dann trotz PIN ohne Anmeldung sichtbar. In diesem Fall den öffentlichen Namen durchreichen lassen oder ein VPN nutzen.

- **Zugriff über Domainnamen und öffentliche IP-Adressen nur mit Web-PIN:** Ist keine Web-PIN gesetzt, weist E3DC-Control den Zugriff über Domainnamen (eigene Domain, DynDNS, MyFRITZ, Reverse-Proxy) und über öffentliche IP-Adressen (Portfreigabe) ab und zeigt „Web-PIN erforderlich“ mit dem Weg zum Freischalten. Die Sperre greift erst 14 Tage nach dem ersten solchen Zugriff; bis dahin zeigt die Oberfläche oben einen Hinweis mit dem Datum, auch nach einem Update über mehrere Versionen. Private IP-Adressen, lokale Namen (etwa „.local“, „.fritz.box“, „.lan“) und Tailscale (Adressen und Namen unter „.ts.net“) bleiben frei. Kommt eine Anfrage von außerhalb des Heimnetzes, etwa über eine Portfreigabe, gilt die Sperre auch bei einem lokalen Namen. Die Sperre ersetzt keine Web-PIN: Ein Reverse-Proxy oder eine Docker-Portweiterleitung, die den Absender durch eine interne Adresse ersetzt, ist für E3DC-Control nicht als Zugriff von außen erkennbar; wer die Oberfläche aus dem Internet erreichbar macht, setzt eine Web-PIN oder nutzt ein VPN. Zum Freischalten die Oberfläche im Heimnetz über die IP-Adresse der Anlage oder einen lokalen Namen öffnen und im Config-Editor unter „Sicherheit, Webansicht & Updates“ im Bereich „Sicherheit“ die Web-PIN setzen oder „Domainzugriff ohne Web-PIN“ bewusst auf „Ja, bewusst ohne Web-PIN“ stellen.

## [5.5.8] – 2026-11-18

Funktions- und Korrekturupdate zu 5.5.7. E3DC-Control teilt das Phasenbudget zwischen Akku-Netzladen und geregelten Fahrzeugen auf, ordnet das Markt-Netzladen neu und verbessert Wallbox-Haltezone, Wärmepumpen-Rücknahme, PV-Prognose, Anzeige und den Schutz gespeicherter Zugangsdaten.

### Hausabsicherung und Netzladen

- **Gemeinsamer Anschlussrahmen:** E3DC-Control teilt das Phasenbudget zwischen Akku-Netzladen und geregelten Fahrzeugen mit Akkuvorrang auf. Es berechnet den Rahmen aus der höchsten Grundlastphase nach einmaligem Herausrechnen der eigenen Akkuleistung und frisch gemessener geregelter Fahrzeuganteile. Bei gültig gemeldeter einphasiger Speicheranbindung rechnet das System einphasig. Ohne gültige frische Phasenwerte beginnt kein Netzladen.
- **Phasenquelle und Anzeige:** E3DC-Control verwendet die eindeutige Netzzählerrolle des E3DC für die Phasenwerte. Ein gültiger „Wurzelzähler / PM-Index“ übersteuert diese Zuordnung. Ohne eindeutige Quelle bleiben die Phasenwerte unbekannt; Netzsaldo und Hausverbrauch ersetzen sie nicht. Die Option „Phasen invertieren“ entfällt; E3DC-Control übernimmt die gemessenen Vorzeichen unverändert und ignoriert alte Invertierungswerte.

### Wallbox

- **Kurze Messlücke einer externen Wallbox:** Fehlt die Statusmeldung einer externen Wallbox für einen Takt, wertet E3DC-Control das wie eine ungültige Messung. Bei gesperrter Speicherentladung für die Wallbox bleibt die Sperre dann über die Messlückenregel bestehen, statt für einige Sekunden aufgehoben zu werden. Oberhalb der Untergrenze in der PV-Kurve gilt während der Lücke wie bisher bei ungültiger Messung keine Entladegrenze für die Wallbox.
- **Sollstrom in der Wallbox-Karte:** Nach einem Stopp zeigt die Karte den Sollstrom des Regelkerns (0 A) statt eines nachlaufenden Rücklesewerts der Box. Im Modus „Beobachten“ zeigt sie weiter den Strom der Box.
- **Haltezone:** In „PV + Akku bis Untergrenze“ und in „Sofort bis Preislimit“ ohne Preisfenster führt E3DC-Control die Wallbox in der Haltezone direkt über der Hausakku-Untergrenze im bisherigen Regeltakt nach dem PV-Rahmen des Speichers. Der Akku überbrückt Übergänge bis zum normalen Unterdeckungsstopp ohne zusätzliche Entladegrenze oder eigenes Energiekonto. Das Wolkenkontingent gilt in „PV-Kurve ruhig“ nur unterhalb des Kurvenkorridors.
- **Mindeststrom:** E3DC-Control senkt eine frisch gemessene laufende Wallboxladung bei Bedarf auf den Mindeststrom ab, ohne dass eine zusätzliche Haltebindung die Absenkung verzögert.
- **Unterdeckungsstopp und Phasenwechsel:** Ein wiederholt angebotener Phasenwechsel, den die Wallbox nicht ausführt, verzögert den regulären Stopp nach drei Minuten Unterdeckung nicht mehr. Eine laufende Phasensequenz, die Sperre nach einem Phasenwechsel und die Mindestladezeit bleiben unverändert.
- **Beobachten während eines Phasenwechsels (openWB Pro):** Wechselt der Nutzer nach dem 0-A-Schritt und vor dem Senden des neuen Phasenziels auf „Beobachten“, verwirft E3DC-Control die noch nicht gesendete Phasenentscheidung. Nach der Rückkehr entscheidet die Regelung aus dem aktuellen Zustand neu. Ein bereits gesendeter oder nicht bestätigter Befehl bleibt in der Wiederherstellung; Pause, Ladepunktsperre und Not-Aus wirken unverändert.
- **openWB als Secondary:** E3DC-Control gibt Regel- und Stoppbefehlen Vorrang vor dem Heartbeat. Dieser nutzt erst danach einen freien Befehlsplatz.
- **Fahrzeugvorlagen:** Auf der Seite „Wallbox“ speichert E3DC-Control unter „Eigene Fahrzeug-Vorlagen“ die geänderte Ladeleistung und übernimmt sie für zugeordnete Ladepunkte. Beim Verknüpfen eines erkannten Fahrzeugs bleiben Name und technische Werte der Vorlage erhalten. Bei der Zuordnung haben Kennungen Vorrang vor Namen; Platzhalter gelten nicht als Fahrzeugkennung. Der Hinweis zur Phasenzahl erscheint bei unbekannter Phasenzahl im Erkennungsformular über die volle Breite.
- **Pre-Dump in die Wallbox:** Bei wirksamem Pre-Dump verwendet E3DC-Control für freigegebene Wallboxen dessen Boden als Akku-Untergrenze, begrenzt durch Notstromreserve und eine gültige Geräteuntergrenze. Danach gilt wieder die unveränderte Wallbox-Einstellung. Eine noch laufende Mindestladezeit endet mit Mindeststrom über den normalen Unterdeckungsstopp. Ohne Pre-Dump-Anteil bleibt die normale Akkustützung erhalten. Die bisherige separate Bodenprüfung entfällt. Pre-Dump ins Fahrzeug lohnt sich vor allem bei Abfahrt vor der PV-Spitze; bleibt es angeschlossen, entstehen zusätzliche Umwandlungsverluste. Der Schalter „Wallbox“ im Bereich Pre-Dump ist ab Werk ausgeschaltet.

### Speicher und Preissteuerung

Die Änderungen am Markt-Netzladen und Halten gelten bei eingeschaltetem „Speicher-Netzladen“ beziehungsweise „Speicher halten“; beide Schalter sind ab Werk ausgeschaltet.

- **Netzladeablauf und Vorschau:** E3DC-Control lädt zunächst bis zu ein Drittel des anfänglichen Energiebedarfs mit voller zulässiger Leistung und hält danach den Speicher; PV lädt frei. Der Hauptblock lädt den Rest so spät wie möglich mit bis zu 30 Minuten Zielpuffer, bei Fenstern unter einer Stunde mit der halben Fensterdauer, sowie zehn Minuten Hochlaufreserve. Ist der späteste Start bereits erreicht, beginnt direkt der Hauptblock. Ein engerer Anschlussrahmen zieht den Start vor; PV kann ihn bis zum Beginn des Hauptblocks verschieben. Ein gestarteter Hauptblock bleibt aktiv. Vorschau und Regler verwenden dieselbe Berechnung des spätesten Starts; auch ein eingeplantes späteres Nachladen zeigt Puffer, Wartezeit und Hauptblock. Die bisherige gleichmäßige Kleinladerate entfällt. Nach einem Datenstopp darf ein laufender Netzladeauftrag im ersten wieder gültigen Takt fortfahren.
- **Lagebeurteilung beim Netzladen:** E3DC-Control berechnet den Netzladebedarf für laufende und künftige günstige Fenster nach derselben Regel. Ein Fenster lädt nur den Bedarf bis zur nächsten bekannten, innerhalb der eingestellten Preistoleranz mindestens so günstigen Lademöglichkeit. Ein späteres Fenster zählt mit seiner Ladefähigkeit: Leistung im festen Anschlussrahmen abzüglich Ampere-Reserve, verfügbare Dauer, Wirkungsgrad und freier Speicherraum. Bisher rechnete E3DC-Control für ein künftiges Fenster den Bedarf bis zum Ende der Preisdaten; am Abend erschien deshalb ein deutlich größerer Nachladeauftrag, der erst zu Fensterbeginn auf die tatsächlich benötigte Menge schrumpfte. Jeder Planlauf, neue Preise und neue Prognosen führen zu einer neuen Beurteilung; die eingestellten Wirtschaftlichkeitsgrenzen bleiben unverändert.
- **Klimaanlage im Netzladebedarf:** Bei eingebundener Klimaanlage zählt E3DC-Control deren erwarteten Verbrauch im Netzladebedarf, in der Haltebewertung und in der Halteverteilung genau einmal mit. Bisher fehlte er dort: Ein Nachladeauftrag fiel um den Klimaverbrauch bis zur nächsten Lademöglichkeit zu klein aus, und die SoC-Prognose mit Marktplan zeigte in Haltezeiten Netzbezug in Höhe der Klimaleistung. Ohne Klimaanlage bleibt die Rechnung unverändert.
- **Halten nach erreichtem Netzladeziel:** Der Wechsel des Preisplans an der Viertelstundengrenze hebt die Entladesperre bis zum Fensterende nicht mehr für einige Sekunden auf. Bleibt der neue Plan länger als 20 Sekunden aus, gibt E3DC-Control den Speicher wie bisher frei.
- **Halten bei Netzladung des Autos und Preisreserve:** Lädt das Auto in einem geplanten Netzladefenster aus dem Netz und hält E3DC-Control den Speicher zugleich für ein späteres teureres Preisfenster zurück, hebt der Wechsel des Preisplans an der Viertelstundengrenze die Entladesperre nicht mehr für einige Sekunden auf. Bleibt der neue Plan länger als 20 Sekunden aus, deckt der Speicher wie bisher nur das Defizit von Haus und Wärmepumpe.
- **Akkuladen während der Netzladung des Autos:** Lädt das Auto in einem geplanten Netzladefenster aus dem Netz und ist die Speicherentladung für die Wallbox gesperrt, lädt der Speicher den PV-Überschuss nach Haus und Wärmepumpe. E3DC-Control führt diese Ladeleistung in halben Schritten nach. Bisher konnten Ladeleistung und Netzbezug im Zwei-Sekunden-Takt zwischen Laden und Halten wechseln, weil der Hausverbrauch des E3DC die Akkuleistung einen Takt verspätet enthält. Echten PV-Änderungen folgt die Ladeleistung weiterhin innerhalb von etwa 15 Sekunden.
- **Entladegrenze für Haus und Wärmepumpe bei gesperrter Wallbox-Entladung:** Ist die Speicherentladung für die Wallbox gesperrt, deckt der Speicher nur das Defizit von Haus und Wärmepumpe. E3DC-Control führt diese Entladegrenze jetzt in beide Richtungen in halben Schritten nach. Bisher sank sie sofort und stieg in Schritten bis 1000 W; dadurch konnte sie im Zwei-Sekunden-Takt zwischen zwei Werten springen und den Speicher entsprechend oft neu begrenzen. Kleine Anstiege bis 800 W hält E3DC-Control weiterhin zurück. Sinkt die Hauslast plötzlich, kann der Speicher für einige Sekunden etwas mehr entladen als das verbliebene Defizit. Fehlen die Messwerte der Wallbox, folgt die Grenze ohne halbe Schritte, weil sie dann nicht aus dem Hausverbrauch berechnet wird.
- **Zusätzliches Haltefenster:** Die Marktprognose zeigt ein zusätzliches Haltefenster aus dem reinen Haltehorizont nur bei mehr als 0,5 Wh oberhalb der Notstromreserve. Die Wartephase eines ausgewählten Netzladeauftrags bleibt davon getrennt.
- **Manueller Ladeauftrag:** E3DC-Control gibt den Speicher bei erreichtem Ladeziel wieder frei. Ab 95 % endet ein manueller Ladeauftrag außerdem, wenn der Ladestand zehn Minuten lang nicht um mindestens einen Prozentpunkt steigt.
- **Notstrom-Vorhaltung:** Die experimentelle, ab Werk ausgeschaltete „Notstrom-Vorhaltung“ verwendet auch bei leerem eigenen Reservefeld die wirksame Notstromreserve in der Prognose. E3DC-Control bestätigt die prognostizierte PV-Übernahme erst nach 120 Sekunden gemessener Deckung sowohl des Hauses als auch der angenommenen Ersatzlast.
- **Marktwert Solar:** Der experimentelle, ab Werk ausgeschaltete Monitor berechnet einen vorläufigen Monatsmarktwert aus der Solar-Hochrechnung von Netztransparenz und den Day-Ahead-Preisen DE/LU von SMARD. Fehlt zu einem vorhandenen Solarintervall der Preis oder scheitert der Abruf, bleibt der vorläufige Wert unbekannt mit Grund. Maßgeblich bleibt der amtliche Monatsmarktwert.
- **Geplante Akkuladung:** E3DC-Control verteilt die geplante Akkuladung stetig auf den PV-Überschuss: Jede Viertelstunde erhält ihren Anteil am noch erwarteten Überschuss mit 50 % Reserve für Wolken; reicht der Überschuss nur knapp, nimmt sie ihn ganz. Die Ladeleistung in Speicherplan und Prognosekurve springt dadurch nicht mehr zwischen hoher und niedriger Leistung hin und her. Mittags plant E3DC-Control etwas früher mehr Ladung ein; der geplante Tageshöchststand des Akkus bleibt gleich.

### Wärmepumpe

- **Messanordnung:** E3DC-Control verwendet für „Wärmepumpe im Hauswert“ eine feste Messanordnung. Die bisherige automatische Auswahl sowie leere oder unbekannte Werte gelten als „Wärmepumpe steckt im Hauswert“. Ohne Einzelmessung bleibt der Hauswert einschließlich Wärmepumpe erhalten; die Leistung zählt genau einmal.
- **Automatik-Aus und Rücknahme:** Beim Ausschalten der Automatik beendet E3DC-Control eigene Wärmeaufträge im laufenden Dienst. Ein belegter Verdichterrestlauf verlängert sich weder durch erneutes Aus noch durch eine höhere Mindestlaufzeit oder einen Dienstneustart. E3DC-Control gibt eigene Ausgänge anschließend mit begrenzten Rücknahmeversuchen frei; Fremdwerte bleiben nach den dokumentierten Geräteausnahmen erhalten. Der Heizstab hat nach Aus keinen Mindestlauf. Beim Dienstende schaltet der Heizstab-Manager ausschließlich selbst übernommene Ausgänge aus.
- **Stiebel mit Shelly-SG-Kontakt:** E3DC-Control hält auch bei der Bereinigung abgelaufener Aufträge den eigenen Kontakt bis zum Ende der belegten Verdichter-Mindestlaufzeit.
- **Wiedereinschaltsperre:** E3DC-Control protokolliert die Sperre auf Informationsstufe nur, wenn sie einen ansonsten freigegebenen PV-Boost-Start verzögert; andernfalls bleibt die Meldung auf Debug-Stufe. Die Sperre beträgt ab Werk 20 Minuten und ist konfigurierbar.

### Anzeige, Statistik und Diagnose

- **Neue Speicherregelung im Vergleichsbetrieb:** E3DC-Control vergleicht auf jeder Anlage Speichervorschläge ohne Gerätebefehle und zeigt Stand, Abweichungen, Abdeckung und Laufzeit in der Installationszentrale; das Diagnosepaket stellt die Vergleichsdateien bereit.
- **Messwerte:** E3DC-Control verwendet für Speichermesswerte und die E3DC-Messdaten von Wallbox, Wärmepumpe und Heizstab dieselbe feste Frist von zehn Sekunden ab dem Messzeitstempel. Die bisherige einstellbare Wallbox-Messfrist wirkt nicht mehr; eigenständige Sitzungs- und Datenhaltefristen bleiben davon getrennt. Fehlen gültige Kern- oder Statusdaten, endet Akku-Netzladen, und E3DC-Control gibt eigene Grenzen einmal an die Eigenregelung des E3DC zurück. Eine aktive Reservesperre bleibt bis zur bestätigten Erholung bestehen. Kurve und Reserve verwenden den gemeldeten Ladestand; Sprünge bleiben Hinweise. Bisherige Einstellungen zu Speichermessfrist, Sprungprüfung und Regel-Ladestand wirken nicht mehr.
- **Unbekannte Kernwerte:** E3DC-Control zeigt fehlende oder fehlerhafte RSCP-Kernwerte als unbekannt mit Herkunft an. Messabweichungen bleiben Hinweise, gültige Nullwerte bleiben erhalten. Ohne gültige PV- oder Hausmessung stellt der Speicher kein Verbraucherbudget bereit.
- **Leistungsverlauf:** E3DC-Control speichert die Messzeit und die einzelnen gültigen Messwerte. Fehlende Werte bleiben Lücken statt Null- oder Ersatzwerten; Diagramme und Auswertungen berücksichtigen diese Lücken. Eine unveränderte Probe wird nicht nochmals gespeichert.
- **Marktplan bei nachgehender Geräteuhr:** Ging die Uhr des anzeigenden PCs oder Handys einige Sekunden nach, erschien die SoC-Prognose mit Marktplan in Diagramm und Ladekurve nur kurz und verschwand mit „Marktplan veraltet“. Den Zeitstempel des Ladestands prüft E3DC-Control mit der Uhr der Anlage; die Anzeige wertet nur noch aus, ob die letzte Bestätigung älter als fünf Minuten ist.
- **Prognoseansicht:** Die Ansicht „Prognose“ lädt wie Live, Hybrid und Preis jede Minute neu. Bisher verschwand die SoC-Prognose mit Marktplan bei geöffneter Ansicht nach fünf Minuten mit „Marktplan veraltet“, obwohl der Plan weiter galt.
- **Haltefenster im Diagramm:** Prognose und Ladekurve zeigen aufeinanderfolgende Haltefenster derselben Art als einen Block, wie beim Nachladen. Bisher erschien jede Viertelstunde als eigener Streifen.
- **Hinweisfeld im Diagramm:** In Verlauf und Prognose steht das Hinweisfeld wie in Hybrid und Kosten oben auf der vom Mauszeiger abgewandten Seite. Bisher erschien es direkt am Zeiger und verdeckte die Kurven.
- **Ende der Marktlinie:** In Prognose und Hybrid endet die SoC-Prognose mit Marktplan zusammen mit der übrigen Prognose. Bisher lief sie bis zum Ende des Marktplans weiter, obwohl Sonne, Verbrauch und Standard-SoC-Prognose dort schon endeten.
- **Marktlinie bis zum Auftragsende:** In der SoC-Prognose mit Marktplan lädt ein künftiges Nachladefenster nur bis zum Ziel seines Auftrags. Bisher stieg die Linie dort bis zum Ladeziel des Speichers, meist 100 %, obwohl der Auftrag früher endete.
- **Batterie und Netz zur Marktlinie:** Zeigen Prognose und Hybrid die SoC-Prognose mit Marktplan, stammen Batterie- und Netzleistung aus demselben Plan, einschließlich Halten, Nachladen und Ladeverlust beim Netzladen. Bisher kamen sie aus der Standardrechnung ohne Halten und Nachladen; abends erschien dann etwa Netzbezug ohne Akkuentladung, obwohl der Ladestand der Marktlinie sank. Ohne gültige Marktlinie zeigen beide Ansichten wie bisher die Standardwerte.
- **Spätere Nachladefenster:** Die SoC-Prognose mit Marktplan zeigt jedes spätere Nachladefenster mit belegtem Ladeauftrag, auch während ein Fenster läuft oder nachdem es sein Ziel vor Fensterende erreicht hat. Bisher zeigte sie während eines laufenden Fensters nur dieses und nach erreichtem Ziel bis zum Ende des Preisfensters keine späteren Ladungen.
- **Planungsende:** Prognose und Hybrid markieren das Ende des Planungszeitraums mit einer gestrichelten Linie „Planungsende“. Ladefenster, die danach enden, plant E3DC-Control erst ein, sobald sie im Planungszeitraum liegen; bis dahin zeigt die Marktlinie dort keine Ladung.
- **Live- und Prognoseabruf:** E3DC-Control liefert im häufigen Liveabruf nur die Kurzform des Marktplans. Eigene API-Leser erhalten die vollständigen Vertrags- und Prognosereihen einschließlich Halteplan im Prognoseabruf über `get_forecast_data.php`.
- **PV-Prognose:** E3DC-Control ordnet Forecast.Solar, Open-Meteo und Solcast den zugehörigen Erzeugungsstunden zu. Forecast.Solar verwendet die gemeldeten Periodenenergien; die Tagessumme kann sich ändern. Ladekurve, Netzladeplan und Verbraucherplanung verwenden diese Zeitbasis. Nach dem Update verwirft das System einmalig inkompatible Anbieter-Caches; ein erfolgreicher Solcast-Neuabruf benötigt je Site einen Abruf aus dem Tageskontingent. Nach fehlgeschlagenen Solcast-Abrufen hält E3DC-Control den vorgesehenen Abrufabstand auch ohne verwendbaren Cache ein. Die optionale „PV-Prognosediagnose“ ist ab Werk ausgeschaltet und bewertet den neuen Methodenstand getrennt.
- **Unlesbarer Standort:** Bei nicht lesbaren Standortangaben meldet E3DC-Control nur „Standort nicht lesbar“ und erstellt keine neue Prognose mit einem Ersatzstandort.
- **Verbrauchsprognose:** Installationszentrale und Config-Editor zeigen Quelle und Trainingswochentage der Verbrauchsprognose sowie fehlende oder veraltete Daten. „Modelldatei geprüft“ bestätigt ausschließlich die Integrität der Datei.
- **Wetterabzeichen:** E3DC-Control zeigt amtliche Frostwarnungen als Winterwarnung und die erste Gewitterwarnung mit dem Gewittersymbol, auch bei zusätzlichen Sturmböen oder Starkregen. Ortsnamen beeinflussen die Symbolauswahl nicht. Eine Dauerregenwarnung zeigt „Regen“; „Flut“ erscheint nur, wenn die Warnung selbst Hochwasser oder Überflutung meldet. Bisher genügte dafür der Gefahrenhinweis „Überflutungen von Straßen“ im Warntext. Die Warnung und die Regelung bleiben unverändert.
- **Diagnosepakete:** Die IPv6-Pseudonymisierung erfasst zusätzliche Schreibweisen, auch nach Wörtern und vor Ports; unbestimmte Adressen, Loopback und Link-local bleiben wie dokumentiert lesbar. Home-Pfade erhalten auch bei Kontonamen mit Umlauten oder anderen nicht-ASCII-Zeichen vollständige Kontopseudonyme. Das Paket „Forum kompakt“ enthält auch den bereinigten Auszug des PV-Prognose-Logs aus höchstens etwa 90 kB Quelldaten.
- **Config-Editor:** E3DC-Control erhält die örtlichen Installationsmetadaten beim Speichern und Importieren. Web-PIN, Domainzugriff ohne Web-PIN und Config-Schutz stehen jetzt in einem eigenen Bereich „Sicherheit“; die Gruppe heißt „Sicherheit, Webansicht & Updates“.

### Sicherheit und Datenschutz

- **Geheimnisfelder:** E3DC-Control liefert gespeicherte Passwörter, PINs, Token und Schlüssel im Config-Editor und auf der Wallbox-Seite nicht mehr als Feldwerte an den Browser aus. Nicht als Geheimnis eingestufte Kontonamen bleiben lesbar und bearbeitbar. Ein leeres Geheimnisfeld erhält den Wert; „Wert löschen“ entfernt ihn ausdrücklich. „Raw Download“ bleibt mit gesetzter Web-PIN und Bestätigung verfügbar.
- **Domainzugriff ohne Web-PIN (Übergang):** Ist keine Web-PIN gesetzt und wird die Oberfläche über einen Domainnamen geöffnet (eigene Domain, DynDNS, MyFRITZ, Reverse-Proxy), zeigt E3DC-Control oben einen Hinweis. Ab der nächsten Version ist dieser Zugriff nur noch mit Web-PIN möglich. IP-Adressen, lokale Namen (etwa „.local“, „.fritz.box“, „.lan“) und Namen unter „.ts.net“ bleiben immer frei. Die Web-PIN steht im Config-Editor unter „Sicherheit, Webansicht & Updates“ im Bereich „Sicherheit“. Wer bewusst ohne Web-PIN weiterarbeiten will, stellt dort „Domainzugriff ohne Web-PIN“ auf „Ja, bewusst ohne Web-PIN“; dann entfallen Hinweis und spätere Sperre. Mit Web-PIN fragt die Oberfläche nach einer Pause ohne Aufruf (meist 24 Minuten) oder nach dem Schließen von Browser bzw. App erneut nach der PIN.
- **WebPush:** E3DC-Control akzeptiert nur HTTPS-Endpunkte mit auflösbarem Dienstnamen und prüft sämtliche aufgelösten Adressen beim Speichern und vor jedem Versand gegen die dokumentierten gesperrten Netzbereiche.

### Installation und Docker

- **Voraussetzungen:** E3DC-Control benötigt für die klassische Installation Python 3.10 oder neuer, beispielsweise Raspberry Pi OS Bookworm oder neuer. Ein 64-Bit-Betriebssystem wird empfohlen.
- **Dienstneustarts:** Ein über die Weboberfläche angeforderter Dienstneustart startet in Docker den gesamten Container und damit alle Dienste neu. E3DC-Control weist auf die Unterbrechung hin; auf der Wärmepumpenseite betrifft dies auch das Einschalten der Automatik. Bei Bare Metal meldet die Installationszentrale einen Neustart erst nach Prozessbestätigung; ist diese nicht lesbar, zeigt sie dies ausdrücklich an.
- **Leistungsverlauf in Docker:** E3DC-Control schreibt den Verlauf auch ohne geöffnetes Dashboard minütlich weiter, wenn der Webserver die gemeinsame Sperrdatei zuerst angelegt hat.
- **Optionaler PiGuard:** Ein eingerichteter Host-PiGuard startet den laufenden Docker-Container nur bei einem lesbar bestätigten Hänger neu und versucht dies einmal je Hängerepisode. Fehlende, gestoppte oder nicht prüfbare Container werden nur gemeldet; alte Hostdateien lösen keinen Neustart aus. PiGuard schreibt seine Webdateien mit den Rechten des Webservers.

## [5.5.7] – 2026-11-07

Funktions- und Korrekturupdate zu 5.5.6. E3DC-Control berücksichtigt die im E3DC hinterlegte Hausabsicherung, korrigiert „Sofort bis Preislimit“ und verbessert Speicherplanung, Wärmepumpen, Diagnose und Bedienung.

### Hausabsicherung und Netzladen

- **Systemwert aus dem E3DC:** Ein leeres Feld „Hausabsicherung/SLS (A je Phase)“ unter „Wallbox & Fahrzeug“ verwendet die im E3DC hinterlegte Sicherungsstärke. Ein niedrigerer Nutzerwert gilt unmittelbar; ein höherer erst nach Bestätigung über „Systemwert überschreiben“. Die Bestätigung gilt nur für den jeweiligen Wert und wird beim Konfigurationsimport nicht übernommen. Anzeige und Diagnose nennen Herkunft und wirksamen Wert; neu gelesene Systemwerte gelten auch, wenn ihre Speicherung fehlschlägt.
- **Ohne Hausabsicherung kein Netzladen:** Fehlen Nutzer- und Systemwert, warten Netzladungen von Speicher und Wallbox sowie Netzfreigaben für die Wärmepumpe. Reines PV-Laden bleibt mit einem Ersatzrahmen von 35 A je Phase abzüglich Reserve möglich; ausdrücklich ungültige Grenzwerte sperren das gesteuerte Laden. Die Oberfläche erklärt die fehlende Eingabe und verweist auf das Feld. Eine Abweichung zwischen Netzwert und Phasensumme ist kein zusätzlicher Wartegrund.
- **Notstromreserve:** Die mit 5.5.6 eingeführte Wallbox-Stoppregel bei mehr als 100 W Akkuentladung an der Reserve entfällt. Freigegebenes Netzladen und Netzangebote laufen an der Reserve weiter; die Akkuentladung begrenzt der Speicher. Ein alter gespeicherter Sperrzustand verhindert keinen Netzstart mehr. Die Akkustützung der Wallbox endet weiterhin an der Reserve.

### Wallbox

- **„Sofort bis Preislimit“:** Beide Ansichten verwenden dafür keinen Ladeplan mehr; alte 99-Stunden-Sofortpläne werden entfernt. Ohne bestätigte Freigabe durch die Preissteuerung lädt die einfache Ansicht oberhalb des Preislimits nicht mehr aus dem Netz. Echte Stunden- und Zielpläne sowie bestätigte Freigaben der Preissteuerung können weiterhin teurere Zeitabschnitte nutzen. An der openWB Pro lässt sich die Betriebsart auch ohne gestecktes Fahrzeug speichern.
- **Preislimit und Sperrschalter:** Das Preislimit wird erst beim Verlassen des Feldes gespeichert; ein geleertes Feld behält den gespeicherten Wert. Die erweiterte Ansicht zeigt den Speicherstatus. Der Sperrschalter ist auch auf den einfachen Ladepunktkarten verfügbar; bei Not-Aus bleibt er gesperrt. Not-Aus wird weiterhin in der erweiterten Ansicht aufgehoben.
- **Pause:** Eine Pause ohne gestecktes Fahrzeug bleibt bis „Fortsetzen“ erhalten. Abstecken beendet sie nur, wenn E3DC-Control während dieser Pause ein gestecktes Fahrzeug gelesen hat. Nach einer Statuslücke oder einem Neustart kann deshalb „Fortsetzen“ nötig sein.
- **E3DC-Wallbox in „Beobachten“:** Beim bewussten Wechsel und beim Fortsetzen einer eigenen Pause übergibt E3DC-Control einmalig die gewählte Betriebsart und den eingestellten Maximalstrom, begrenzt auf Hausabsicherung abzüglich Reserve. Ohne gültige Absicherung entfällt diese Übergabe. „Betriebsart für Beobachten wählen“ unter „Wallbox & Fahrzeug“ bietet für alle E3DC-Wallboxen gemeinsam „Sonnenmodus“ als Werkseinstellung und „Mischmodus“. Änderungen wirken erst beim nächsten bewussten Wechsel oder Fortsetzen. Die Übergabe selbst schaltet die Ladefreigabe nicht um; im Sonnenmodus kann die Ladung ohne Überschuss enden.
- **go-e und openWB:** Eine ruhende go-e meldet ihren Startbedarf mit der passenden Phasenzahl und kann nach einer Wolke wieder einphasig starten. Bei openWB werden Stopps auch während einer vorübergehenden Befehlspause versucht; fehlgeschlagene Stopps verlängern diese Pause nicht ständig. Ein in der Antwort fehlender Ladepunkt wird mit seiner Nummer gemeldet, statt einen anderen Ladepunkt zu verwenden; ein fehlender Steckstatus gilt nicht als gültige Rückmeldung. Die openWB Pro nimmt den Startknopf auch nach einem eigenen Stopp wegen zu wenig Ladeleistung oder beendeter Akkustützung an.
- **openWB Pro, Einstellungen:** Die Sperre nach einem Phasenwechsel beträgt fest 480 Sekunden; „Pro Phasen-Cooldown (s)“ entfällt. Hilfetexte beschreiben den bereits bestehenden Start ohne automatischen Weckimpuls; die zugehörigen Einstellungen sind als derzeit wirkungslos gekennzeichnet. Die Scheinleistung erscheint nur bei vollständigen Strom- und Spannungsmessungen der aktiven Phasen.
- **Dokumentation:** Die Beschreibung der Netzbremse orientiert sich an bestätigten Gerätebefehlen statt an einer pauschalen Einschwingfrist. Startknopf und Sperren aus der E3DC-App werden entsprechend dem bestehenden Verhalten erklärt.

### Speicher und Preissteuerung

- **Akku für spätere teure Stunden reservieren:** Eine gültige Entladesperre der Preissteuerung gilt auch bei aktivem Wallbox-Entladungsschutz für Haus und Wärmepumpe. PV-Laden bleibt möglich; die Anzeige erklärt die Reservierung.
- **Hausverbrauch ohne Wallbox:** E3DC-Control zieht ausschließlich frisch gemessene externe Ladepunkte vom Hauswert ab. E3DC-Wallboxen werden nicht nochmals abgezogen; auch eine automatisch erkannte zweite openWB wird berücksichtigt. Bei unbekanntem Typ oder ungültiger Einzelmessung bleibt die Last im Hausverbrauch und kann vom Hausakku gedeckt werden. Die Diagnose nennt den abgezogenen Anteil und den Grund.
- **Netzladen mit bekannten Preisen:** Ein späteres Ende der bekannten Preise verhindert keine ansonsten gültige Ladeplanung mehr. Unbekannte Preise begründen keinen zusätzlichen Kauf; interne Preislücken werden nicht ergänzt. „Komfort“ lädt im günstigen Fenster bis zum Ziel, auch bei viel erwarteter PV am Folgetag. Die Ladezustandsprognose stellt geplantes Nachladen einschließlich PV und Ziel so dar, wie die Speicherregelung es ausführt. Gedrosselte Laderaten senken den gelernten Leistungswert nur bei deutlicher Unterlieferung; ausgeführte Speicherbefehle bleiben im Protokoll sichtbar.
- **Ausfall einer Prognosequelle:** E3DC-Control rechnet mit den übrigen frischen Quellen weiter und nimmt ausgefallene oder veraltete Quellen aus der Gewichtung. Ein einzelner Fehlabruf wird bis zur Grenze von zwei planmäßigen Abrufabständen überbrückt. Ohne frische Quelle bleibt die Prognose veraltet; ein unlesbarer Zeitstempel bricht den Prognoselauf nicht ab.

### Wärmepumpe

- **Nach einem Neustart:** Eine plausible Systemuhr genügt, um belegte Ausfallzeiten im Energiekonto fortzuführen, auch in Docker und unabhängig vom verwendeten Zeitdienst. Ohne belegte Historie gelten die Akku- und Netzkontingente zunächst als verbraucht; reiner PV-Betrieb bleibt bei gültigen Daten möglich. Ungenutzte Zusatzangaben im Speicherplan verhindern die Prognoseauswertung nicht mehr.
- **An der Notstromreserve:** „Warmwasser sofort“ und manueller Boost dürfen aus dem Netz laufen, solange Mindest-Ladestand, Sicherheitsabschaltung und Hausanschluss es erlauben. Der Speicher gibt dafür keine Akkuentladung frei. Bei iDM, Dimplex und SG-Ready behält ein laufender Verdichter seine Mindestlaufzeit, wenn ein Auftrag endet. PV-Aufträge enden weiterhin an der Reserve.
- **Dimplex:** Außentemperatur und Warmwasser-Isttemperatur aus der Datenpunktliste werden in der automatischen Skalierung als Zehntelgrad gelesen. Damit entfallen zehnfach zu hohe Außentemperaturen zwischen −6 und +10 °C und deren Einfluss auf die Sommer-/Winter-Erkennung. Eigene Register ab 5000 behalten die bisherige Werterkennung; für Anlagen mit ganzen Grad lässt sich „Temp.-Skalierung“ auf 1 setzen.

### Anzeige, Statistik und Diagnose

- **Tarifvorschau:** Bei Börsentarifen rechnet die Vorschau ab der nächsten Viertelstunde nur mit zusammenhängend bekannten Preisen und endet gegebenenfalls früher mit der eigenen Prognose. Sie nennt Zeitraum und gerechnete Stunden. Vor dem Abruf der Preise für morgen reicht sie höchstens bis Mitternacht; für weniger als zwei Stunden wird keine Vorschau erstellt. Fehlende oder ungültige Daten erhalten einen eigenen Hinweis. Die Diagrammlegende nennt jede Art von Preisfenster nur einmal; Linien und Legende verwenden die im Energiefluss eingestellten Farben.
- **Ladekurve:** Die Werte eines Zeitpunkts stehen jetzt unter dem Diagramm, Nachlade- und Haltefenster sind deutlich besser zu sehen.
- **Bedienung:** Die Tarifvorschau wird erst beim Öffnen von „Tarif & Strompreise“ berechnet; Größen- und Farbwechsel zeichnen das vorhandene Ergebnis neu. In der mobilen Konfigurationsansicht pausiert der Liveabruf; Live- und Prognosedaten können komprimiert übertragen werden. Das Preislimit erscheint mit Dezimalkomma, neutrale Statustexte sind in der hellen Ansicht besser lesbar, lange Speicherhinweise werden mobil umbrochen. Die Fußzeile zeigt Version und Veröffentlichungsdatum. Die PV-Prognosediagnose steht nur noch in der Installationszentrale.
- **Config-Editor:** Veraltete, wirkungslose Einstellungen zur Kurvenführung und zum zusätzlichen Laden bei PV-Überschuss entfallen. Ab 5 % Abweichung schlägt die Prüfung für „Kapazität (kWh)“ den nutzbaren Gerätewert vor, ohne die Eingabe zu ändern. Zwischenziele über dem Tagesziel erhalten einen Hinweis. Die bereits nicht wählbare Zusatzladeoption wird ausgeblendet; Konfigurationsprüfung und Erläuterungen zur Speicherung aus einem Zusatzwechselrichter und zur Preisplanung sind verständlicher.
- **Archiv und Telegram:** Vollständig archivierte Messwallbox-Verbräuche und Kosten erscheinen getrennt vom Haus. Unvollständige Tage behalten ihre bisherige Aufteilung; gemischte Zeiträume nennen deren Anzahl. Der Statistik-Editor bearbeitet weiterhin die Lernwerte, Wochenberichte berücksichtigen beide Wallboxen.
- **Diagnose:** Der Hinweis auf abweichende Netz- und Phasenwerte erscheint erst nach fünf Minuten durchgehender Abweichung. Die Wallbox-Diagnose unterscheidet Befehlsergebnis, Stoppbestätigung und Stromrückmeldung und nennt den verfügbaren Strom je Phase sowie Begrenzung und anteilige Kürzung der Ladepunkte. Bei fehlenden Eingangswerten heißt es „Messdaten oder Ladebudget fehlen“. Eine fehlende Wechselrichtertemperatur bleibt unbekannt. Protokolle und Benachrichtigungen geben Umlaute zuverlässig aus.
- **Diagnosepaket und Hilfe:** Das gewählte Ereignisfenster gilt auch für den Ereignisverlauf. Große Speicherpläne und große einzeilige Datendateien werden als bereinigte, gekennzeichnete Auszüge exportiert; Kennungen der PV-Flächen werden zusätzlich anonymisiert. Hinweise auf fehlende Zusatzwechselrichter-Messungen erscheinen nur bei einer entsprechend bekannten Anlage. Der Zustand „Energiesparen“ des E3DC wird lesend erfasst; die Hilfe erläutert mögliche Probleme nach Ruhephasen. Eine neue Anleitung beschreibt den Umzug einer Einzelanlage auf andere Hardware mit Statistik, Historien und Lernmodell.

### Oberfläche, Installation und Docker

- **Update:** Der Hinweis auf eine neue Version erscheint spätestens nach 30 Minuten. Update-Fenster und Update-Anleitung weisen darauf hin, während des Updates kein Fahrzeug anzustecken.
- **Ausgabeabsicherung:** Seitennamen aus der Adresse und gespeicherte Fahrzeugdaten werden für die Einbettung in die Oberfläche abgesichert. Die Standortprüfung erkennt nur noch neutrale Vorgaben.
- **Stabilität:** Alte Apache-Prozessmarkierungen verhindern den Docker-Start nicht mehr. Neue Protokolldateien bleiben für den Webdienst lesbar; das Diagnosepaket unterscheidet fehlende und unlesbare Dateien. Fehler der Protokollrotation werden gemeldet und beenden den Container nicht mehr. Der Docker-Host-Helfer prüft vor Änderungen die benötigten Compose-Funktionen; nötig ist Docker Compose ab 2.17. Die Watchdog-Installation scheitert nicht mehr an eindeutig fremden Dienstmeldungen; eigene und unklare Fehler bleiben Abbruchgründe.

## [5.5.6] – 2026-10-31

Funktions- und Korrekturupdate zu 5.5.5c. Alle geregelten Wallboxen nutzen einen gemeinsamen, einfacheren Regelkern; der Hausanschluss je Phase folgt den Phasenwerten des E3DC-Leistungsmessers. Pause, Not-Aus und Ladepunktsperre stoppen sofort und bleiben über Neustarts erhalten. Der E3DC-WebSocket-Dienst ist entfernt.

### Wallbox: gemeinsamer Regelkern

- **Ein Regelkern für alle Ladepunkte:** Jeder konfigurierte, nicht deaktivierte Ladepunkt nutzt denselben Regelkern; die Betriebsart bleibt je Ladepunkt wählbar, eine zusätzliche Reglerauswahl gibt es nicht. Der Speicher stellt das Wallbox-Budget getrennt nach PV-Anteil und Akkuanteil bereit. Je Ladepunkt und Regeltakt gilt eine Quelle: Netz bei ausdrücklicher Netzfreigabe, Akku in den Akku-Betriebsarten oberhalb der offenen Hausakku-Untergrenze, sonst PV. Innerhalb einer Quelle gilt die eingestellte Verteilpriorität; ein Ladepunkt ohne gestecktes Fahrzeug erhält keinen Anteil. Im 10-Sekunden-Takt folgt der Strom direkt dem Anteil, abwärts auf das Geräteraster gerundet und mit 1 A Totband. Die bisherige Anhebungstreppe mit Bestätigungszeit entfällt.
- **Start:** Eine PV- oder Akkuladung startet nach 60 Sekunden ausreichendem, gültigem Anteil mit genau einem Startangebot; eine freigegebene Netzquelle startet ohne diese Wartezeit. Folgt das Fahrzeug einem eigenen Ladeplan oder bleibt im Standby, wird der Start nicht wiederholt; der Entscheidungssatz nennt den fehlenden Ladebeginn spätestens nach 30 Sekunden. Beginnt das Fahrzeug später selbst zu laden, wird die Ladung übernommen. Wiederholtes Wecken gehört nicht mehr zum Startablauf.
- **Unterdeckung und Stopp:** Bei Unterdeckung hält eine laufende Ladung den Mindeststrom. Nach drei Minuten Unterdeckung und mindestens fünf Minuten Ladezeit endet sie regulär. Endet die Akkustützung, gilt dieselbe Regel statt eines Sofortstopps. Die zusätzliche Wiederanlaufsperre entfällt; ein neuer PV-Start braucht wieder 60 Sekunden ausreichenden Anteil. Kurze Fahrzeugpausen behalten Ladebeginn und Mindestladezeit.
- **Phasenwechsel:** Aufgestiegen wird, wenn der zugeteilte Anteil den dreiphasigen Mindeststrom 60 Sekunden deckt. Abgestiegen wird bei Unterdeckung schon nach 60 Sekunden, wenn eine Phase gedeckt ist; ein Stopp folgt weiterhin erst nach drei Minuten Unterdeckung. Nach einem bestätigten Wechsel sperrt eine feste Frist von mindestens 480 Sekunden weitere Wechsel, ohne Wiederanlauf oder Ladung zu blockieren; in diesen 480 Sekunden hält die Box bei Unterdeckung den Mindeststrom. Auch eine auf 16 A begrenzte Wallbox kann bei ausreichendem Anteil auf drei Phasen wechseln. Die Felder „Beharrung 3p→1p (s)“, „Vorlauf 1p→3p (s)“, „Export-Wh 1p→3p (Wh)“, „Symmetrie-Klausel 1p→3p“ und „Phasen-Halt (s)“ (auch je Wallbox) entfallen im Config-Editor; die Zeiten sind fest. Gerätesequenz, Phasenreservierung, Freigabe des Speicherreglers und frische Rücklesung bleiben Voraussetzung.
- **Wolken-Kontingent über die ganze Ladeepisode:** Das Kontingent der Akkustützung in „PV-Kurve ruhig“ (automatisch 0,5 % der Speicherkapazität, mindestens 50 Wh) zählt nur den tatsächlich aus dem Akku gestützten Anteil und gilt für die gesamte Ladeepisode. Der verbrauchte Stand bleibt über einen Phasenwechsel einschließlich einer längeren Pause ohne Strom erhalten; eine weitere Wolke nutzt nur den Rest. Nach dem Ende des Kontingents kann der Akku bis zum regulären Stopp nach drei Minuten Unterdeckung weiter stützen.
- **Netzbremse:** Maßgeblich ist der Netzpunkt abzüglich der frisch gemessenen Leistung von Wallboxen, die bewusst aus dem Netz laden. Zwei Regeltakte über 300 W begrenzen den Strom bis zum Mindeststrom; eine erneute Anhebung braucht danach 30 Sekunden unter 300 W. Das Einschwingen einer aus dem Netz ladenden Wallbox nach Start, Anhebung oder Phasenwechsel zählt bis zu ihrer Quittung nicht für andere Ladepunkte. Die bisherige Einschwingfrist, die 2-A-Anhebung und der Grid-Wächter entfallen.
- **Betriebsarten:** „Sofort bis Preislimit“ lädt im freigegebenen Preisfenster mit dem zulässigen Höchststrom und stoppt mit dem Fensterende im ersten Regeltakt; außerhalb des Fensters gilt das Verhalten von „PV + Akku bis Untergrenze“. „Akku bis Abfahrt“ startet nur im Abfahrtsfenster, stoppt am Fensterende, zur Abfahrtszeit und bei erreichtem Fahrzeugziel; an der Hausakku-Untergrenze lädt es mit ausreichendem PV-Anteil weiter, statt zu stoppen. In „PV + Akku bis Untergrenze“ bleibt die Ladegrenze der Speicher-Ladekurve bestehen; freigegeben wird nur die Entladeseite, nötige Ladung gegen Abregelung hat weiter Vorrang.
- **openWB Pro nach dem Abstecken:** „Nach dem Abstecken: Schneller Start (6 A)“ hält 6 A nur bereit, solange die Betriebsart gerade einen Start erlaubt (Netzladen freigegeben oder das Budget trägt den Mindeststrom seit 60 Sekunden), der Hausanschluss auf jeder benötigten Phase Raum bietet und die Daten gültig sind; sonst gilt 0 A. Liegen beim Anstecken 6 A an, wird die Ladung ohne zweite Startqualifizierung übernommen. Pause, Not-Aus, Ladepunktsperre und Notstromreserve nehmen das Angebot sofort zurück. „Nach dem Abstecken: Sicherheitsvariante (0 A)“ bleibt Standard.
- **openWB Primary:** In den PV-Modi kehrt eine openWB Primary auch nach einer aufgehobenen, von der openWB übernommenen Pause genau einmal auf PV zurück, auch nach Abstecken und Wiederanstecken. Während Pause, Not-Aus oder Ladepunktsperre gibt es keine Rückgabe.
- **Fehlende Daten:** Fehlen Live-, Box- oder Anteilsdaten oder bleibt das Budget des Speicherreglers gesperrt, gilt die vorhandene 300-Sekunden-Datenfrist mit Mindeststrom; danach stoppt die Ladung und startet erst nach Erholung der Daten neu. Bisher konnte die Ladung bei gesperrtem Budget unbefristet mit Mindeststrom weiterlaufen. Liefert der Speicherregler 45 Sekunden lang kein neues Budget, endet eine PV- oder Akkuladung bereits dann. Die Frist wird erst nach zehn Sekunden durchgehend gültiger Daten zurückgesetzt; sehr häufige kurze Aussetzer (Abstand unter zehn Sekunden) führen deshalb ebenfalls nach 300 Sekunden zum Datenstopp. Einzelne kurze Aussetzer ändern den Strom nicht, auch nicht in den zehn Sekunden danach. Ein gültiges Nullbudget ist kein Datenfehler. Fehlt die elektrische Gruppenzuteilung, stoppen laufende Wallboxen sofort; eine freigegebene, noch nicht ladende native E3DC-Wallbox erhält dabei einmal einen Stoppbefehl. Hausanschlussgrenze, Notstromreserve, Pause, Not-Aus, Ladepunktsperre und Ladefensterende wirken immer sofort.
- **Netzladung an der Notstromreserve:** Eine Netzladung der Wallbox bleibt an der Notstromreserve zulässig, solange der Hausakku ruht oder lädt. Nur eine frische, gültige Messung mit mehr als 100 W Entladung an oder unter der wirksamen Reserve führt sofort zum Schutzstopp.

### Wallbox: Hausanschluss je Phase

- **Phasenwerte des E3DC-Leistungsmessers:** Für den Hausanschluss zählen ausschließlich die drei frischen, gültigen Phasenwerte des E3DC-Leistungsmessers; Haus, Akku, Wärmepumpe und Wallboxen sind darin enthalten. Die gemessenen Anteile der eigenen Wallboxen werden genau einmal abgezogen, auf die verbleibende Hauslast wirkt die Leistungsfaktor-Marge. „Reserve für übrige Hausverbraucher (A)“ begrenzt nur die Summe der Wallboxströme: Bei „Hausabsicherung/SLS (A je Phase)“ 50 A und 10 A Reserve bleiben höchstens 40 A je Phase für alle Wallboxen. Netzwert und Phasensumme werden dafür nicht gegeneinander geprüft.
- **Netzphase nicht eingetragen:** Ist bei einer ein- oder zweiphasig ladenden Wallbox nicht eingetragen, auf welcher Netzphase sie liegt („WB1 lokale L1 liegt auf Netzphase“ bzw. „WB2 lokale L1 liegt auf Netzphase“ unter „Wallbox & Fahrzeug“), rechnet E3DC-Control mit Sicherheitsabstand auf allen möglichen Phasen. Bei einseitig hoher Hauslast startet die Ladung dann nicht oder mit weniger Strom; Dashboard und Seite „Wallbox“ nennen das Feld. Mit eingetragener Netzphase nutzt die Box den tatsächlich freien Raum; die eingetragene Phase gilt wie eingetragen, eine abweichende Messung erscheint als Hinweis. Bisher wurde auf eine gemessene Überschreitung gewartet.
- **Ohne gültige Phasenwerte:** Neue Starts, Sofortladen, Fortsetzen und Phasenwechsel warten. Eine laufende Ladung hält sofort den Mindeststrom, nutzt den zuletzt gemessenen Hauswert und endet nach der 300-Sekunden-Datenfrist. Status und Entscheidungssatz melden „Keine Phasenwerte vom E3DC-Leistungsmesser“; dann im Config-Editor unter „E3DC System-Verbindung“ die Felder „Wurzelzähler / PM-Index“ (0 = automatische Suche) und „Phasen invertieren“ prüfen. Diese Felder bestimmen jetzt die Phasenwerte für den Hausanschluss und sind keine reine Diagnose mehr.
- **Abweichung zwischen Netzwert und Zählersumme:** Die Liveprobe bleibt gültig; die Abweichung erscheint als Diagnose und Hinweis. Netzladen des Hausspeichers und Netzanteile von Speicher und Wärmepumpe warten in diesem Moment, weil der freie Rahmen am Hausanschluss nicht sicher bestimmbar ist.

### Wallbox: Pause, Not-Aus und Ladepunktsperre

- **Sofortiger, quittierter Stopp:** Pause, Not-Aus und Ladepunktsperre beenden eine laufende Ladung sofort mit quittiertem Stopp, auch in „Beobachten“. Anti-Flattern und Mindestladezeit verzögern diesen Stopp nicht. Sperre, Pause und Not-Aus bleiben nach Dienst- und Rechnerneustart sowie Containerstart bestehen; die Ladepunktsperre gilt als Nutzer-Aus.
- **Freigabe nur über den Schalter:** Ladepunktsperre und Not-Aus lassen sich nur über den Schalter mit dem Power-Symbol des jeweiligen Ladepunkts in der erweiterten Ansicht der Seite „Wallbox“ aufheben. Moduswahl, Abstecken und Speichern in der einfachen Ansicht heben die Sperre nicht auf; ein Sofortstart wird bei Sperre oder Not-Aus abgelehnt. Fortsetzen, ein bewusster Moduswechsel, Sofortstart oder Abstecken heben nur die Pause auf.
- **Native E3DC-Wallbox:** Das Abbruchbit der Box zeigt, ob sie eine Ladung freigibt oder gesperrt hat. Ein Stoppimpuls erfolgt nur bei frischer Meldung „nicht abgebrochen“, auch ohne Leistungsbezug; „abgebrochen“ quittiert den Stopp ohne weitere Flanke. Fehlt die Meldung über mehrere Proben, ist genau ein Stopp mit frischem Ladebeleg zulässig, und die Anzeige meldet „Zustand der Box nicht lesbar“. Bleibt der Bitwechsel nach einer Stoppflanke 30 Sekunden aus, meldet die Anzeige „Box reagiert nicht auf den Stopp“; Pause, Ladepunktsperre, Not-Aus, Notstromreserve und Hausanschluss erhalten dann gemeinsam höchstens eine zusätzliche Stoppflanke je Stecksession und Dienstlauf, frühestens 60 Sekunden nach dem letzten Versuch. Ein beobachteter fremder Neustart wird bei Nutzer-Aus und Schutzgründen frühestens nach 30 Sekunden erneut gestoppt.
- **Beobachten:** Beim bewussten Wechsel auf „Beobachten“ sowie beim Fortsetzen oder Freigeben in dieser Betriebsart gibt E3DC-Control einmalig die Grundeinstellung frei und beobachtet danach wieder. Netzladen ist in der einfachen Ansicht bei „Beobachten“ nicht wählbar, weil dabei der E3DC regelt. Die Speicherauswahl heißt dort „PV (Speicher folgt Ladekurve)“ bzw. „PV + Akku (Speicher oberhalb Hausreserve)“.
- **Bedienanfragen:** Anfragen für eine andere Ladepunktnummer als 1 oder 2 werden abgelehnt. Bisher konnten sie Pause, Sperre, Start oder den manuellen Fahrzeug-SoC von Wallbox 2 ändern.

### Wallbox nur per MQTT messen

- Eine nur per MQTT gemessene Wallbox (Wallbox-Modell „Deaktiviert / Keine Wallbox 1“ bzw. „Deaktiviert / keine Wallbox 2“ mit eingetragenem Broker und Leistungs-Topic) erscheint in Übersicht, Verlauf, Tagesstatistik und Kosten getrennt vom Hausverbrauch; Langzeitansicht und Telegram-Berichte zeigen den Hausverbrauch einschließlich dieser Wallbox. E3DC-Control steuert diese Box nicht. Prognose und Regelung bleiben unverändert und verwenden den Hausverbrauch einschließlich dieser Wallbox.

### Speicher und Preissteuerung

- **Netzladen im Marktfenster behält Vorrang:** Ein gültiges Markt-Netzladen hält die Speicherentladung bereits gesperrt und wird nicht mehr durch den Entladungsschutz für eine Wallbox unterhalb der Hausakku-Untergrenze verdrängt. Beginnt das Netzladefenster bei laufender Wallbox, regelt die Hausanschlussbegrenzung die Wallbox im nächsten Regeltakt herunter. Harte Schranken bleiben vorrangig.
- **Netzladen gleichmäßig verteilt:** Über die gewählten günstigen Zeitfenster verteilt der Speicher die nötige Energie gleichmäßig und erreicht das Ziel etwa 30 Minuten vor Fensterende; bei Fenstern unter einer Stunde bleibt die halbe verfügbare Zeit als Puffer. PV-Überschuss lädt ungedrosselt, das Netz ergänzt nur die nötige Laderate. Die Planung lernt die tatsächliche Ladeleistung je Ladezustand, auch die Drosselung kurz vor voll; der Lernwert bleibt über einen Dienstneustart erhalten und verfällt nach sieben Tagen. Liegt die Ladung zurück, steigt die Leistung bis zur Gerätegrenze; „Max. Laden“, Hausanschluss und die übrigen Grenzen bleiben wirksam.
- **Halten mit Nachladen:** Beim Halten werden nachweisbare Nachladungen in günstigen Preisfenstern angerechnet, sobald sie nach Wirkungsgrad, Akkukosten, Sicherheitskorrektur, Mindestabstand und Mindestmarge günstiger sind als der aktuelle Bezug. Der Speicher wird dann nur so lange gehalten, bis Bestand und rechtzeitig nachweisbares Nachladen den teuren Bedarf decken. Das gilt für die Profile „Wirtschaftlich“ und „Ausgeglichen“ bei Börsentarifen mit Preisunterschieden sowie für „Komfort“.
- **Übergang zum nächsten Marktplan:** Nach einem bestätigten Halten oder Netzladen überbrückt E3DC-Control jede Unterbrechung der Planquelle höchstens 20 Sekunden ab dem ersten Befund (bisher bis zu 15 Minuten); währenddessen erscheint „Folgeplan wird gelesen“. Wiederholte Befunde verlängern die Frist nicht, und nach einem Neustart gibt es keine Überbrückung aus einem früheren Plan. Ein gültiger Folgeplan entscheidet sofort.
- **Frische der Livewerte:** Die Preisplanung bewertet das Alter des Livebilds und seiner Gerätegrenzen zum Lesezeitpunkt. Die anschließende Rechenzeit der Planung zählt nicht mehr zum Messalter. Auf langsamen Geräten mit großem Archiv entfiel dadurch bisher Netzladen in günstigen Fenstern mit „Livewerte nicht nutzbar“. Bereits beim Lesen veraltete oder ungültige Werte geben weiterhin keine Netzladung frei; Altersgrenzen und Uhrtoleranz bleiben gleich.
- **Notstromreserve aus dem Gerät:** Ist das Reservefeld („Hausreserve (%)“ in der einfachen Ansicht, „Fallback-Reserve (%)“ unter „Speicher & Konfiguration“) leer oder 0 und bildet die frisch und gültig gelesene Gerätereserve den wirksamen Boden, setzt E3DC-Control an der Reserve keine zusätzliche eigene Entladegrenze; der E3DC hält die Reserve selbst. Eigene Entlade-, Verkaufs- und Exportbefehle bleiben bis zur bestehenden Erholung des Ladezustands gesperrt, erlaubtes Netzladen bleibt möglich. Leer bedeutet weiterhin 8 % Rückfallreserve; liegt diese über der Gerätereserve, bleibt die eigene Grenze aktiv. Ein eingetragener Wert, auch 8, gilt weiter als eigene Reserve. Nach ungültigen oder veralteten Daten bleibt die eigene Grenze bis Reserve plus 1,5 Prozentpunkte und 30 Sekunden stabile Messwerte bestehen. Neue Installationen starten mit leerem Feld.
- **Akkugrenzen beim Dienstende:** Beim geordneten Beenden versucht der Speicherregler genau einmal, seine flüchtigen Akkugrenzen freizugeben, wenn die Regelung zuletzt aktiv war, Gerätewerte und Livedaten frisch und gültig sind und das Schreibrecht besteht. Bei aktiver oder unbekannter Notstromsperre, Inselbetrieb, aktivem Vorhaltungsdeckel oder einem zuletzt aktiven Lade-, Entlade- oder Netzladebefehl bleiben die Grenzen erhalten. Ein Absturz, ein hartes Prozessende oder ein Rechnerausfall kann die letzten Grenzen zurücklassen.
- **Watchdog-Hinweis:** Bleibt der Speicherregler nach einem Notfall-Stillsetzen gesperrt, nennen Hinweis und Benachrichtigung die zuletzt vom E3DC gelesenen Akkugrenzen („Akkugrenzen aktiv: …“, „keine aktiv“ oder „unbekannt“) und den Rückweg. Der Hinweis bleibt sichtbar, solange die Sperre besteht.
- **Notstrom-Vorhaltung und PV-Kopplung (experimentell):** Bei eingeschalteter Notstrom-Vorhaltung hält eine Anlage mit offener PV-Fläche nach dem Update die volle Vorhaltung, bis die nächste PV-Prognose vorliegt. Ist ein Zusatzwechselrichter bekannt, bleibt die volle Vorhaltung danach bestehen, bis alle PV-Flächen einer Kopplung zugeordnet sind. Ohne Kopplungseintrag gilt eine Anlage ohne bekannten Zusatzwechselrichter wie eine E3DC-Anlage (Gesamtprognose für Preisplanung und Vorhaltung). Ein Zusatzwechselrichter gilt als bekannt, wenn eine Fläche „Externer AC-WR“ ist oder „Externe AC-WR-Leistung (W)“, Speicherung aus dem Zusatzwechselrichter oder eine Shelly-Steuerung des Zusatzwechselrichters eingetragen ist. Bei veralteten Livedaten nimmt die Vorhaltung ihre eigene Entladegrenze zurück; die Notstromreserve hält der E3DC weiterhin selbst.
- **Zusatzleistung ohne Zusatzwechselrichter:** Misst der E3DC eine Zusatzleistung, ohne dass ein Zusatzwechselrichter eingetragen ist, weist die Konfigurationsprüfung darauf hin, sobald die Leistung die eingestellte Toleranz der Direktvermarktung (Standard 100 W) überschreitet.

### Wärmepumpe

- **Keine pauschale 24-Stunden-Sperre nach Neustart:** Nach einem Neustart wird das letzte gültige PV-Energiekonto fortgeführt; unbekannte Ausfallzeiten werden mit getrennten konservativen Obergrenzen für Akku- und Netzenergie gebucht. Fehlt ein vertrauenswürdiges Konto, gelten die Akku- und Netzkontingente zunächst als verbraucht; reiner PV-Boost ist mit der ersten gültigen Zeit- und Messprobe wieder möglich, auch bei gestecktem Fahrzeug. Widersprüchliche Uhrdaten verhindern neue PV-Starts nur, solange sie widersprüchlich sind. Mindestlaufzeit und Mindeststillstand bleiben erhalten.
- **Aus bei direkt angesteuerten Wärmepumpen:** Bei SG-Ready über Shelly oder Stiebel ISG sowie bei iDM und Dimplex beenden Automatik-Aus, manuelles Aus und Ablauf die Anforderung von E3DC-Control sofort; ein laufender Verdichter behält seine Mindestlaufzeit, danach wird der eigene Ausgang zurückgenommen. Bei iDM liest E3DC-Control dafür nach einem Neustart die Anforderungsregister, ohne neue Schreibzugriffe.

### Anzeige und Bedienung

- **Entscheidungssatz:** Die Seite „Wallbox“ zeigt je Ladepunkt den Entscheidungssatz mit Anteil, Strom, Phasen und Wartegrund, auch ohne gestecktes Fahrzeug und auch in der mobilen Ansicht; das Dashboard zeigt ihn nicht. Die Entscheidungsansicht nennt Kernsatz, Kernbudget, erkannte Phasen und einen vorbereiteten Phasenwechsel. Fehlt nachts oder in der Dämmerung die PV-Aufteilung, steht dort „Wartet auf PV-Aufteilung“ statt „Schutzstopp“. Eine Pause erscheint als „Nutzer-Aus: Ladung angehalten“.
- **Not-Aus-Anzeige:** Gemessene Leistung und Ladezustand bleiben sichtbar, eine ungültige Gesamtleistung bleibt unbekannt; Start und Pause sind deaktiviert, und der Hinweis nennt den Weg zur Freigabe.
- **Wallbox-Seite:** Sperrschalter und Power-Symbol bilden in der erweiterten Ansicht ein gemeinsames Bedienelement. „Eigene Fahrzeug-Vorlagen“ und „Fahrzeug Cloud-Integration (Auto SoC)“ stehen untereinander in voller Breite, damit alle Tabellenspalten lesbar sind. Das Preislimit wird auch in der erweiterten Ansicht bei der Eingabe automatisch gespeichert. Die Statuskarte im Dashboard bricht auf schmalen Bildschirmen um, statt Inhalte abzuschneiden.
- **Cloud-SoC:** Ein Cloud-SoC gilt bis zum eingestellten Abfrage-Intervall plus 5 Minuten als aktuell (mindestens 15 Minuten); danach zeigt die Fahrzeuganzeige ein Warnzeichen. Bisher ersetzte nach 15 Minuten eine als veraltet markierte Kopie den gültigen Wert.
- **Tarifvorschau:** Die Entscheidungsvorschau unter „Tarif & Strompreise“ enthält eine Beispielrechnung für einen zweiten Rechentag mit Leistungs- und Ladezustandsverlauf sowie Kostenvergleich; „Datenbasis“ wählt zwischen „Typischer trüber Wintertag“ und „Eigene Prognose (nächste 24 h)“, die Auswahl wird nicht gespeichert. Bei negativen Börsenpreisen weist die Vorschau darauf hin, dass sie die Regelung nur näherungsweise abbildet; für eine nicht unterstützte Tarifart zeigt sie keine Entscheidung. Die Vorschauen lesen das Feld der aktiven Editoransicht. Bei Octopus Heat heißen die Stufen „Günstig (LT)“, „Normal (HT)“ und „Teuer (UHT)“.
- **Prognosegrafik:** Bei „Heute“ zeigt der PV-Wert die Tagesprognose für den ganzen Tag, der Hausverbrauch daneben die Restprognose ab jetzt. Die Standard-SoC-Prognose rechnet ohne Halten und Nachladen und endet an der wirksamen Notstromreserve. Die SoC-Prognose mit Marktplan übernimmt eine vollständige gültige Halteplanung; sie ist geplant, wird jede Viertelstunde neu bestätigt und ist keine Zusage.
- **Konfigurationsprüfung:** Hinweise sind allgemeinverständlich formuliert und nennen den Ort im Config-Editor. Neu ist unter anderem der Hinweis, wenn der Wallbox-Mindestladestand unter der Notstromreserve liegt. Die Abweichung zwischen Netzwert und Zählersumme ist nur noch ein Hinweis.
- **PV-Flächen und Wechselrichtergruppen:** Fehlt beim Speichern eine nötige „Externe AC-WR-Leistung (W)“, nennt eine Meldung den Grund und springt zum Feld; die Statuszeile wird bei jeder Eingabe neu berechnet. Die Hilfe beschreibt das Anlegen einer vierten und weiterer Flächen mit Beispiel.
- **Fußzeile:** Ein vorhandenes Git, dessen Stand älter ist als das installierte Release, liefert keinen Hash mehr; angezeigt werden Version und Datum.

### Statistik, Telegram und Diagnose

- **Minutenhistorie stündlich gesichert:** Bei einem Neustart gehen höchstens die Sätze seit der letzten erfolgreichen Sicherung verloren. Eine vorhandene Tagesdatei wird nur um spätere Zeitpunkte ergänzt und nie durch eine kürzere Historie ersetzt. Fehlt der Tagesanfang um mindestens eine Stunde, bleiben integrierte Tageswerte unbekannt statt 0.
- **Unbekannt statt 0:** Fehlende Tageswerte erscheinen in Langzeitansicht und Telegram-Berichten als unbekannt; unvollständige Zeiträume sind gekennzeichnet, der Wochenbericht nennt Tage ohne Wert. Der Tagesbericht enthält eine eigene Zeile für Wallbox 2. „Haus inkl. Wallbox (unbekannt)“ nennt die Minuten ohne Messwert; nach dem Update trägt die erste Nachberechnung diesen Hinweis für bis zu 30 abgeschlossene Tage nach.
- **Ruhigere Logs:** Der Entscheidungssatz entsteht im Regeltakt, das Wallbox-Log schreibt den Kernzustand nur bei einem Wechsel, und der Benachrichtigungsdienst protokolliert erfolgreiche Routineläufe nicht mehr einzeln. Sperren und Freigeben eines Ladepunkts stehen immer im Log.
- **Livewerte im 2-Sekunden-Takt:** Der Live-Dienst liest den E3DC alle 2 statt 3 Sekunden.

### Installation, Update und Docker

- **WebSocket-Dienst entfernt:** Der bis 5.5.5c ausgelieferte E3DC-WebSocket-Dienst ist entfernt; die Weboberfläche nutzte ihn nicht. Externe Smart-Home-Anbindungen verwenden den MQTT-Hub mit den dokumentierten Topics, das Webportal arbeitet weiter mit HTTP-Abfragen. Die Luxtronik-Anbindung ist nicht betroffen. Bei Bare Metal stoppt, deaktiviert und entfernt das Update den Dienst erst nach bestätigtem Start der neuen Version und entfernt die mitgelieferte Apache-Weiterleitung `/ws`; eine fremde `/ws`-Regel bleibt mit Warnung erhalten. Im Docker-Image entfallen der Dienst, die Apache-Weiterleitung und das zugehörige Python-Paket. Eine Bare-Metal-Installation hat damit sechs Pflichtdienste; die Installationszentrale führt den Dienst nicht mehr.
- **Backup:** Das Update-Backup enthält zusätzlich die Apache-Site und die bisherige WebSocket-Unit, damit ein Rückfall den Stand vor dem Update vollständig wiederherstellt.
- **Apache:** Das Update startet einen vorher nicht laufenden Apache nicht mehr selbst.
- **Hochverfügbarkeit:** Die Synchronisierung lässt Sperrdateien aus und protokolliert Fehler der Übertragung mit ihrer Ursache.

### Grenzen

- **Pause ohne Fahrzeug:** Eine Pause an einer Wallbox ohne gestecktes Fahrzeug wird sofort wieder aufgehoben, weil Abstecken eine Pause beendet. Für „nicht laden“ ohne Fahrzeug die Ladepunktsperre verwenden.
- **Akkustützung im kurzen Datenhalt:** Entfällt die Akkustützung genau in einem kurzen Datenhalt oder in der Erholung danach, läuft die Box bis zu deren Ende mit dem bisherigen Strom weiter und folgt dann mit Mindeststrom der Unterdeckungsregel, statt sofort zu stoppen. Nach einem Dienststopp mit Aussetzer kurz davor und langer Ausfallzeit, etwa bei einem Update, kann die erste Ladung sofort durch die Datenfrist stoppen.
- **Wärmepumpe ohne bestätigte Zeitsynchronisation:** Bis 5.5.7 gilt auf Anlagen ohne bestätigte Zeitsynchronisation nach einem Neustart bis zu 24 Stunden nur reiner PV-Boost ohne Akku- oder Netzüberbrückung.
- **Hausanschluss:** Steigt eine andere Last sprunghaft, wird die Wallbox im nächsten Regeltakt abgesenkt; für diesen Takt kann der Strom je Phase über dem eingestellten Hausanschluss liegen. Falsche, aber frische und gültige Zählerwerte oder eine falsch eingetragene Netzphase können zu einer dauerhaften Überschreitung führen. Ein fremder Lastsprung während einer Datenlücke bleibt bis zum Ende der Datenfrist unbemerkt.
- **Native E3DC-Wallbox in „Beobachten“:** Eine in der E3DC-App gesetzte Sperre hebt E3DC-Control nicht auf. Nach Not-Aus folgt in „Beobachten“ keine automatische Freigabe; endet eine Pause dort durch Abstecken, bleibt die Box gesperrt, bis sie in der E3DC-App freigegeben oder eine Regelbetriebsart gewählt wird.
- **Startqualifizierung:** Während der 60 Sekunden vor einem PV-Start bleibt im Kurvenladezustand die Ladegrenze der Speicher-Ladekurve wirksam; bis zum Ladebeginn kann deshalb Überschuss ins Netz gehen.
- **Ausfälle der Gruppenzuteilung:** Wiederkehrende Ausfälle können eine Ladung nach erneuter Startqualifizierung wiederholt stoppen; der elektrische Schutzstopp hat Vorrang.
- **Halten mit Nachladen:** Ein Prognosefehler vor dem ersten Nachladen ist nicht abgedeckt. Wird ein eingeplantes Nachladen nicht ausgeführt, etwa bei einem Ausfall von E3DC-Control oder der Verbindung zum E3DC, kann in teuren Stunden Netzbezug entstehen. Eine negative Sicherheitskorrektur kann Umladen auch dann auslösen, wenn es tatsächlich teurer ist.
- **Notstrom-Vorhaltung:** Ist ein externer AC-Wechselrichter nicht eingetragen und läuft er im Inselbetrieb nicht, kann die Gesamtprognose die morgendliche Deckung rechnerisch zu früh anzeigen.
- **Akkugrenzen:** Nach einem Absturz, einem harten Prozessende oder einem Rechnerausfall können die zuletzt gesetzten flüchtigen Akkugrenzen bestehen bleiben, bis der Speicherregler wieder regelt oder der E3DC neu startet.
- **Feldnachweis:** Die neue Wallbox-Regelung ersetzt keinen Feldnachweis der konkreten Geräte und Fahrzeuge. Bei unerwartetem Verhalten ein Diagnosepaket aus der Installationszentrale beifügen und vor dem Teilen prüfen.

### Hinweise zum Update

- Eine Konfigurationsänderung ist nicht nötig. Die entfallenen Phasenfelder bleiben in der Konfiguration gespeichert, werden aber nicht mehr ausgewertet.
- Eigene Anwendungen, die den E3DC-WebSocket-Dienst genutzt haben, vor dem Update auf die MQTT-Topics des MQTT-Hubs umstellen.
- Bei Wallboxen, die ein- oder zweiphasig laden, „WB1 lokale L1 liegt auf Netzphase“ bzw. „WB2 lokale L1 liegt auf Netzphase“ eintragen, damit der freie Raum am Hausanschluss voll genutzt wird.
- Starten Wallboxen nach dem Update nicht und meldet die Seite „Wallbox“ „Keine Phasenwerte vom E3DC-Leistungsmesser“, unter „E3DC System-Verbindung“ „Wurzelzähler / PM-Index“ und „Phasen invertieren“ prüfen.

## [5.5.5c] – 2026-10-23

Sicherheitsupdate zu 5.5.5b für das Docker-Image. Die Funktionen von E3DC-Control sind gegenüber 5.5.5b unverändert.

### Docker-Image: PHP-Sicherheitsupdate

- Das Docker-Image enthält PHP 8.2.35 aus den Debian-Sicherheitsupdates. Damit sind die kritischen PHP-Lücken CVE-2026-109618 und CVE-2026-109619 („PHP2Shell“) im Image geschlossen; über sie konnte ein Angreifer ohne Anmeldung Programmcode auf dem Webserver ausführen. Das Image von 5.5.5b enthält noch PHP 8.2.34.
- Die Python-Bibliotheken im Image sind auf die Versionen von 5.5.5b festgelegt. Ein Neubau des Images übernimmt dadurch nur die Sicherheitsupdates des Betriebssystems und ändert die Bibliotheken nicht unbemerkt.

### Installation direkt auf dem Raspberry Pi

- Bei Installationen ohne Docker stammt PHP aus dem Betriebssystem und wird nicht durch E3DC-Control aktualisiert. Die Lücken schließt ein Systemupdate: `sudo apt update` und `sudo apt upgrade`, danach `sudo systemctl restart apache2`. Behoben sind sie ab PHP 8.4.27 (Debian 13) bzw. 8.2.35 (Debian 12); prüfen lässt sich das mit `php -v`. Meldet apt „dpkg was interrupted“, vorher `sudo dpkg --configure -a` ausführen.
- Das Update auf 5.5.5c ändert bei diesen Installationen nur die Versionsangabe.

### Grenzen

- Keine funktionale Änderung gegenüber 5.5.5b; die dort und in 5.5.5a genannten Grenzen gelten weiter.

## [5.5.5b] – 2026-10-19

Korrekturupdate zu 5.5.5a: Wärmepumpe und Heizstab bei unbekanntem Ladezustand des Hausakkus, Modellauswahl für die E3/DC Multi Connect II und eine neutrale Standortvorgabe für die PV-Prognose.

### Wärmepumpe und Heizstab: unbekannter Ladezustand des Hausakkus

- **Unbekannt gibt nichts frei:** Fehlen die Livedaten des Speichers, sind sie beschädigt oder veraltet, oder ist der Ladezustand fehlend, ausdrücklich ungültig oder unplausibel, erteilt der automatische Regelpfad des Heizstab-Managers keine neuen Starts und keine Leistungs-, Boost-, Markt- oder Vorab-Entladefreigaben. Bisher wurde ein fehlender Wert als 0 % gelesen; bei „Mindest-SOC (%)“ = 0 konnte daraus sogar eine Freigabe entstehen. Ein gültig gemessener Wert von 0 % bleibt ein Messwert.
- **Wärmepumpe am Shelly-Pro3EM-Relais:** Eine von E3DC-Control eingeschaltete, laufende Wärmepumpe wird bei unbekanntem Ladezustand nicht mehr sofort abgeschaltet. Sie beendet ihre eingestellte Mindestlaufzeit und erhält danach einen Aus-Auftrag, auch wenn noch Budget vorhanden ist oder gerade eine Wallbox umschaltet. Ohne Bestätigung bleibt der Auftrag offen. Kehrt vorher ein gültiger Ladezustand zurück, gelten wieder die normalen Regeln; nach bestätigtem Aus gilt die Wiedereinschaltsperre.
- **Laufzeit über Neustarts:** Der Laufzeitbeleg des Relais bleibt über Dienstneustarts erhalten. Fehlt das Einschaltalter, gilt einmalig der konservative Mindestlaufhalt. Nach einem Neustart des Rechners lässt sich das Alter einer Lauf- oder Ausschaltphase nicht aus der Systemuhr belegen: Eine laufende eigene Wärmepumpe behält dann ab dem Neustart ihre volle Mindestlaufzeit, und eine schon abgelaufene Wiedereinschaltsperre beginnt erneut. Ein Start kann sich dadurch nach einem Neustart um bis zu diese Sperrzeit verzögern.
- **Heizstab:** Ein unabhängiger, automatisch geregelter Heizstab (ELWA, generisch per Modbus oder Shelly) wird bei unbekanntem Ladezustand ohne Verdichter-Mindestlaufhalt zurückgenommen; Markt-, Vorab-Entlade- und Preisbudgets geben dabei keine neue Leistung frei. Fremde Ausgänge werden nicht geschaltet. Der manuelle Vollgasauftrag hat einen eigenen Regelpfad und ist nicht betroffen.
- **Unverändert:** Ein gültig gemessener Ladezustand unter „Mindest-SOC (%)“ stoppt wie bisher sofort. Nutzer-Aus nimmt die Freigabe zurück; eine laufende eigene Wärmepumpe behält dabei ihre Mindestlaufzeit.

### Wallbox: E3/DC Multi Connect II

- **Neue Auswahl „Modell“:** Bei „Wallbox 1 Modell / API“ beziehungsweise „Wallbox 2 Modell / API“ = „E3/DC Multi Connect I/II“ gibt es das Feld „Modell“ mit der Auswahl „nicht festgelegt“, „Multi Connect I“ und „Multi Connect II“. „nicht festgelegt“ ist der Standard und behält das bisherige Verhalten. Bei anderen Wallbox-Typen ist das Feld gesperrt; ein vorhandener Wert bleibt dort unverändert gespeichert.
- **Ein Entscheider für die Phasen:** Bei ausdrücklich gewählter „Multi Connect II“ übernimmt die Wallbox im Sonnenmodus die Phasenumschaltung selbst. E3DC-Control führt dann keine eigene 6-A-Phasenerkennung und keinen festen Sitzungsvertrag parallel dazu. Bisher konnten beide gleichzeitig wirken. Die Modellwahl wird nie aus dem Gerätenamen oder dem gemeldeten Typ abgeleitet.
- **Wechsel der Modellwahl:** Eine geänderte Modellwahl wird wie ein Wechsel des Wallbox-Typs übernommen: Der Wallbox-Manager startet einmal neu und baut den Treiber mit der neuen Auswahl auf; im Docker-Betrieb startet dabei wie bisher der Container einmal neu. Eine zusätzliche Aktion in der Installationszentrale ist nicht nötig. Die andere Wallbox behält ihre Einstellung.
- **Diagnose:** Die Konfigurationsprüfung zeigt je Ladepunkt den Eintrag „E3/DC-Modell“ mit der wirksamen Modellwahl; ein unbekannter Wert erscheint als Warnung.

### PV-Prognose: neutrale Standortvorgabe

- Ist unter „Standort & PV-Prognose“ kein eigener Breiten- und Längengrad eingetragen, nutzen Einrichtungsassistent, Konfigurationsvorlage, PV-Prognose und Speichersimulation eine neutrale Vorgabe (Mitte Deutschlands). Wer bisher ohne eigenen Standort gearbeitet hat, erhält dadurch eine andere Prognose; für eine passende Prognose den eigenen Standort eintragen.
- Die Konfigurationsprüfung weist beratend darauf hin, wenn der Standort fehlt, nicht lesbar ist oder noch einer Vorgabe entspricht („Standort für die PV-Prognose prüfen“). Sie blockiert nichts und gibt keine Koordinaten im Diagnosepaket aus. Gespeicherte eigene Werte bleiben unverändert.

### Grenzen

- Die Änderungen sind mit Simulationen, Gerätemodellen und Regressionstests geprüft. Ein Praxisnachweis auf mehreren Anlagen liegt noch nicht vor; die Multi Connect II ist noch auf keiner realen Anlage erprobt.
- Die in 5.5.5a genannten bekannten Grenzen der Wallbox-Regelung bestehen weiter.

## [5.5.5a] – 2026-10-18

Korrekturupdate „Hardwareschutz“ für Wallbox, Speicherregler und Wärmepumpe. Neue Konfigurationseinstellungen, Dienste oder Dateiformate gibt es nicht.

### Wallbox: Stromregelung und Phasen

- **Feine Stromstufen bleiben erhalten:** Die unter „Wallbox & Fahrzeug“ → „Ladepunkte: Ströme und Phasen (optional)“ gewählte Schrittweite („WB1 Strom-Schritt“ beziehungsweise „WB2 Strom-Schritt“, Auswahl „1 A“, „0,5 A“ oder „0,1 A“) gilt jetzt bis zum Strombefehl auch im allgemeinen Regelpfad. Zuvor konnte der Sollstrom dort auf ganze Ampere gerundet werden. Sicherheitsgrenzen werden immer auf die Gerätestufe abgerundet, nie aufgerundet. Der gemeldete Ladestrom der Treiber behält eine Nachkommastelle. Eine feinere Stufe als 1 A sollte nur gewählt werden, wenn Wallbox und Firmware Dezimal-Ampere tatsächlich umsetzen.
- **Gemeinsame, bestätigte Stromanhebung:** Der direkte und der allgemeine Regelpfad entscheiden gemeinsam über eine Anhebung. Eine laufende Ladung erhält den freigegebenen Zielstrom, wenn die Deckung mindestens 45 Sekunden kohärent bestand und sich die Messwerte in verschiedenen frischen Messzyklen bestätigt haben; eine weitere Treppe in 2-A-Schritten entfällt. Der Netzpunkt muss den zusätzlichen Strom tragen; Akkuladung allein gilt nicht als Beleg. Ungültige Daten, Netzbezug über der Toleranz, ein offenes Defizitkonto oder ein gesunkener Leistungsrahmen setzen die Bestätigung zurück. Absenkungen warten nicht auf diese Bestätigung. Watt-, Hausanschluss-, Phasen- und Startfenstergrenzen bleiben bindend.
- **Kurze ungültige Messproben setzen die Bestätigung nicht zurück:** Eine laufende Bestätigung einer Stromanhebung bleibt erhalten, wenn einzelne Wallbox-Proben kurz ungültig sind, solange die Lücke höchstens 15 Sekunden beträgt. Während der ungültigen Probe wird kein Strombefehl gesendet und kein ungültiger Wert als Ziel übernommen. Bei längerer Lücke beginnt die Bestätigung neu.
- **Gedeckter Wiederanlauf auf einer Phase:** Bei Wallboxen, die zwischen drei und einer Phase umschalten können, prüft E3DC-Control im selben Verbrauchervertrag die einphasige Fortsetzung, wenn der individuelle Anteil für das dreiphasige Mindestangebot nicht reicht. Erforderlich sind der eingestellte Mindeststrom mal 230 V plus eine Deckungsreserve; die Reserve ist eine Bedingung und wird nicht zusätzlich abgezogen. Die bestehende 600-Sekunden-Prognosebeobachtung vor dem Abstieg und die Sperre von mindestens 480 Sekunden nach einem Phasenwechsel der openWB Pro bleiben unverändert; ein früherer Abstieg folgt daraus nicht. Ein Nullauftrag, fehlende Quellen und Nutzer-Aus geben weder Reserve noch Start oder Phasenwechsel frei.
- **Phasen und Stecksitzung:** Gemessene Phasen gelten auch bei noch unbekanntem Schaltziel. Ein Ladepunkt mit ungültigen Daten erhält keine Phasenfreigabe; andere gültige Ladepunkte werden weiter einzeln geprüft. Eine neue Stecksitzung beginnt mit einer eigenen Startfreigabe; die Fortführung einer Umschaltung bleibt an dieselbe Sitzung und Transaktion gebunden.
- **Externe Wallbox im Hausverbrauch:** Die Ladeleistung einer externen Wallbox (zum Beispiel go-e) wird nicht ein zweites Mal vom Budget abgezogen, weil sie bereits im gemessenen Hausverbrauch enthalten ist. Dadurch entfällt ein Pendeln des Sollstroms nach einem Lastsprung.
- **Diagnose:** Die Wallbox-Diagnose enthält je Ladepunkt den Block `fine_regulation` mit Dauer und Einspeisung im Zustand „drei Phasen, 0 A, einphasig gedeckt“, individuellem Anteil, Mindestangebot, Freigabegrund, Phasenbeleg mit Frist und Herkunft des letzten Stromausgangs. Fehlende Quellen stehen als `null` mit Grund.
- **Hilfetext zum Phasenabstieg:** Unter „Phasenwechsel (openWB Pro und E3DC-Direktvertrag)“ erklärt der Hilfetext zu „Beharrung 3p→1p (s)“, dass der bestehende Prognosepfad die Beobachtung bei erreichbarem Speicherziel auf mindestens 600 Sekunden verlängert.

### Zentrale PV-Aufteilung: Start-Stopp-Wechsel behoben

- **Kein Flattern mehr beim Start (nur bei eingeschalteter Option):** Mit „Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“ konnte eine Wallbox im Modus „PV-Kurve ruhig“ starten, nach wenigen Sekunden wieder gestoppt werden und das im Abstand von wenigen Minuten wiederholen. Ursache war, dass die Aufteilung erst bei ladender Box gerechnet wurde; vor dem Start ergab sich ein anderes Budget als danach. E3DC-Control rechnet die Aufteilung jetzt, sobald ein geregeltes Fahrzeug gesteckt ist. Reicht der Rahmen nicht für die Mindestleistung, bleibt die Box ohne zusätzliche Akkugrenze stehen. Nur ein ausreichender Kandidat darf den Akku zur Bestätigung des Startangebots begrenzen; bestätigte leistungslose Bereitschaft oder Startablehnung beendet diese Begrenzung. Der Stopp wegen der Speicherprognose läuft bei aktivem zentralem Rahmen über das begrenzte Energiekonto; Verteilungs- und Prioritätsstopps sowie Schutzstopps (zum Beispiel Nutzer-Aus, Untergrenze „wbminSoC“) bleiben sofort wirksam. Bei ausgeschalteter Aufteilung (Standard) bleibt das Verhalten unverändert.

### Wallbox: native E3DC-Wallbox

- **Schutzstopp erreicht eine selbständig ladende Box:** Begann eine native E3DC-Wallbox nach einer Freigabe selbständig mit hohem Strom zu laden, konnte ein Stopp wegen der Untergrenze „wbminSoC“ verloren gehen: Er wurde beim ersten Versuch mangels laufender Ladung auf den Mindeststrom herabgestuft, und die folgenden Strombefehle wurden bei einer Zuteilung von 0 W nicht ausgegeben. Das Fahrzeug lud dann im Modus „PV-Kurve ruhig“ ohne PV weiter aus dem Akku. E3DC-Control verfolgt einen fälligen Schutzstopp jetzt weiter, auch wenn der erste Versuch herabgestuft wurde, und prüft ihn in jedem Regelzyklus neu. Sobald ein frischer Wallbox-Status (höchstens 15 Sekunden alt) eine laufende Ladung belegt, wird der Stopp gesendet, nach dem bestehenden Wirkungsfenster von 30 Sekunden einmal erneut. Gibt eine neue Entscheidung die Ladung wieder frei, entfällt der Stopp. Weil ein Stoppbefehl die native E3DC-Wallbox umschaltet, erhält eine Box ohne belegte laufende Ladung keinen Stoppbefehl, und zwei Stoppbefehle folgen höchstens dann kurz aufeinander, wenn ein Status nach dem ersten Befehl weiterhin Ladung zeigt. Eine Pause über die Oberfläche wirkt dadurch nach wenigen Sekunden, ohne eine gerade gestoppte Box wieder zu starten. Der Fehler bestand bereits in 5.5.5 und älteren Versionen.

- **Unbekannte Stromquittung bricht den Regelzyklus nicht mehr ab:** Ist bei einer nativen E3DC-Wallbox der rückgemeldete Stromdeckel noch unbekannt, brach der gesamte Regelzyklus mit einem Fehler ab. Der unbekannte Wert bleibt jetzt unbekannt und erteilt keine Startfreigabe.
- **Phasenwechsel-Sperre überlebt einen Neustart:** Die Sperre von mindestens 480 Sekunden nach einem Phasenwechsel einer nativen E3DC-Wallbox wird gespeichert und nach einem Dienstneustart wiederhergestellt, an Gerät und Stecksitzung gebunden. Nach einem Rechnerneustart oder Uhrsprung gilt sie konservativ mit mindestens 480 Sekunden; die Restzeit läuft zusätzlich monoton und lässt sich nicht durch einen Sprung der Systemuhr verkürzen. Ohne früheren Phasenwechsel entsteht keine neue Sperre.
- **Sitzungsenergie und Ladeziel „Lademenge“:** E3DC-Control bildet die Sitzungsenergie nativer E3DC-Wallboxen aus der gemeldeten Ladeleistung (Rechteckregel), wenn der Gerätezähler fehlt oder bei laufender Leistung 0 meldet. Lücken über 15 Sekunden, ungültige oder rückläufige Proben werden nicht ersetzt; die Energie sinkt innerhalb einer Sitzung nicht und bleibt bei Lücken als Untergrenze gekennzeichnet. Sie wird für beide nativen Ladepunkte neustartfest gesichert und im Dashboard angezeigt; unbekannte Energie erscheint nicht als 0. Das Ladeziel „Lademenge“ (unter „Wallbox & Fahrzeug“ → „Fahrzeug und Ladeziel“ → „Ladeziel festlegen als“ → „Lademenge“, Feld „Gewünschte Lademenge“) und die Fahrzeug-SoC-Schätzung nutzen diese Energie.

### Speicherregler und Wärmepumpe: Schutz

- **Haltefrist bei ungültigen Messwerten:** Der Halt eines geschützten Entlade- oder Lademodus bei einem unplausiblen Messwert wird ab dem letzten gültigen Messzeitpunkt gerechnet und nicht ab dem ständig erneuerten Entscheidungszeitpunkt. Er endet dadurch nach der eingestellten Haltefrist (Standard 20 Sekunden), statt sich bei jedem Folgewert zu verlängern. Ein Rücksprung der Systemuhr verlängert den Halt nicht. Gültige Daten setzen die Frist neu.
- **Gemeldeter Inselbetrieb:** Die Notstromentscheidung hat auch bei einem unplausiblen Messwert Vorrang. Als Inselmeldung zählen nur die ganzzahligen Codes 1 und 4; gerundete oder nicht ganzzahlige Werte erhalten keinen Vorrang.
- **Automatische Wärmepumpen-Starts beachten fremde Sperren:** PV-Überschuss-, Preis-/Markt- und Vorab-Entladestart sowie die Erneuerung eines positiven Signals alle 25 Sekunden prüfen jetzt dieselbe fremde Sperre wie der Knopf „WW sofort“: ein von außen ausgeschalteter Pause-Kontakt am Shelly („EVU-Pause Shelly IP (Sperre)“) oder das Dimplex-Signal „Rot“. Automatisch gilt zusätzlich: Ist die Rücklesung unbekannt oder älter als 90 Sekunden, bleibt der Start gesperrt. Ein Pause-Kontakt ohne eingerichteten SG-Kontakt behält das bisherige Verhalten, weil dort keine zyklische Rücklesung vorliegt. Bei einer erkannten fremden Sperre nimmt E3DC-Control ein selbst gesetztes SG-Ready-Angebot („SG-Ready Shelly IP (Boost)“) einmal zurück und schreibt den fremden Pause-Kontakt nicht. Nach dem Ende der Sperre gelten die Wiederanlaufsperre und eine neue PV-Qualifikation. Eine noch nicht bestätigte Rücknahme bleibt auch über einen Neustart des Energy Managers offen und hält automatische Starts zurück, bis ein frisches SG-Aus gelesen wird. Mindestlaufzeit eines laufenden Verdichters, Nutzer-Aus, Reserven und Datenvalidität bleiben unverändert; der angenommene Wattrahmen eines laufenden Boosts wird dadurch nicht auf 0 gesetzt und nicht doppelt abgezogen.

### Grenzen

- Die Änderungen sind mit Simulationen, Gerätemodellen und Regressionstests geprüft. Ein Praxisnachweis auf mehreren Anlagen liegt noch nicht vor.
- Die automatische Fremdsperren-Erkennung der Wärmepumpe gilt für Shelly-Pausekontakte mit eingerichtetem SG-Kontakt und für Dimplex-SG; andere Stopp-Wege der Wärmepumpe sind nicht umgebaut.
- Nach dem Start erhöht die Wallbox den Strom in bestätigten Schritten. Bis der freigegebene Strom erreicht ist, kann PV-Leistung ins Netz gehen.
- Bei einer kurzen Wolke kann eine Ladung in Einzelfällen stoppen und nach der Wiedereinschaltverzögerung neu starten.
- Bei eingeschalteter „Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“ kann die Ladegrenze des Akkus auch ohne ladende Wallbox häufig wechseln und PV für einen noch nicht gestarteten Ladevorgang zurückhalten; dabei geht Leistung ins Netz. Die Option ist standardmäßig aus und bleibt experimentell.

## [5.5.5] – 2026-10-17

### Speicher, Wallbox und Verbraucherpriorität

- **Zentrale PV-Aufteilung Akku/Wallbox:** E3DC-Control kann zuerst den Ladebedarf der Speicher-Ladekurve berücksichtigen und den verbleibenden PV-Überschuss an geregelte Wallboxen verteilen. Eine bereits laufende Mindestladung darf diesen Rahmen nur mit begrenztem Energiekonto überbrücken; danach folgt ein ausreichend gedeckter Wechsel auf eine Phase oder ein Stopp. Der Wiederanlauf verlangt wieder einen stabil ausreichenden Leistungsrahmen. Experimentell und standardmäßig aus: im Config-Editor unter „Speicher & Konfiguration“ → „Experimentelle Speicherregelung“ → „Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“, Auswahl „Aus (Standard)“ oder „Ein“.
- **Verbraucherpriorität beim Start:** Die eingestellte Reihenfolge gilt auch, wenn ein höher priorisierter Verbraucher neu starten soll. Eine Wärmepumpe kann dafür einmalig eine befristete Startreserve erhalten; ihre tatsächliche Leistungsaufnahme ersetzt diese Reserve. Bleibt der Start aus, wird die Reserve wieder frei. Mindestlaufzeiten und Schutzgrenzen bleiben vorrangig. Die Reihenfolge steht im Config-Editor im Feld „PV-/Kurven-Budget zuerst an“, beispielsweise mit der Auswahl „Wärmepumpe vor Wallbox vor Heizstab“.
- **Verbraucher nur einmal berücksichtigen:** Die zentrale PV-Aufteilung unterscheidet auch beim zweiten Ladepunkt zwischen einer separat gemessenen E3DC-Wallbox und externen Wallboxen, die bereits im Hausverbrauch enthalten sind. Deren Leistung wird nicht erneut vom verfügbaren Budget abgezogen.
- **Wallbox ohne gültige Messdaten:** E3DC-Control regelt den Speicher ohne den Einfluss des ausgefallenen Ladepunkts weiter. Ein allein durch die Datenlücke verursachter Entladedeckel oder eine Wallbox-Budgetreservierung entfällt. Andere gültige Ladepunkte und Schutzgrenzen bleiben wirksam. Dashboard-Badge und Wallbox-Kachel warnen bis zur Rückkehr gültiger Daten; bei reduzierter Bewegung ohne Blinken. Für bekannte, zeitlich planbare Lasten steht im Config-Editor „Tarif & Strompreise“ → „Geplante Lastfenster“ zur Verfügung.
- **Hausverbrauch bei ausgefallener externer Wallbox:** Die unbekannte Wallboxleistung bleibt im gemessenen Hausverbrauch enthalten. Diese Abschnitte heißen „Haus inkl. Wallbox (unbekannt)“ und werden vom Lernen der Hausverbrauchsprognose ausgeschlossen. Die gemessenen Energiesummen bleiben erhalten. Frische Laufzeitdaten werden außerdem nicht mehr allein deshalb als ausgefallen bewertet, weil sie bis zu zwei Sekunden nach Beginn eines Regelzyklus geschrieben wurden.
- **Schutzbefehle bei fehlendem Wallboxstatus:** Gewöhnliche Steuerbefehle setzen gültigen Status voraus. Nutzer-Aus, Notstrom, Hausanschluss-Überlast und Ladefensterende können bei antwortendem Schreibkanal weiterhin einen Schutzbefehl auslösen. Bei einer openWB als Primary kann ein fehlgeschlagener HTTP-Lesezugriff den Schutz-Stopp nicht mehr allein verhindern; eine Weiterleitung erlaubt diesen Rückfall nicht.
- **Wiederanlauf und kurze Messwertlücken:** Nach einem erfolgreich ausgeführten Direktstopp einer tatsächlich laufenden Ladung beachtet auch dieser Pfad den bestehenden, geräte- und konfigurationsabhängigen Wiederanlauf-Abstand. Bei nur kurz unplausiblen Messwerten kann ein bereits bestätigtes Angebot unter engen Bedingungen ohne neuen Schreibbefehl gehalten werden, höchstens zehn Sekunden innerhalb von 60 Sekunden. Daraus entsteht keine neue Leistungsfreigabe; bei längerem Ausfall folgt der bestehende Stopp. Schutzstopps und Nutzer-Aus bleiben unmittelbar wirksam.
- **Wallbox-Statusproben bis 30 Sekunden frisch:** Speicherregelung und Live-Anzeige akzeptieren gültige Wallbox-Statusproben bis zu einem Alter von 30 Sekunden. Dadurch lösen langsam antwortende openWB-Boxen innerhalb dieses Zeitraums kein Umschalten der Entladesperre und keine falsche Meldung „Wallbox ohne Daten“ mehr allein wegen des Probenalters aus. Die Frischegrenze für E3DC-Livedaten in diesen Belegen bleibt bei 15 Sekunden. Ausdrücklich ungültige Messungen werden dadurch nicht gültig.

### openWB und Fahrzeuganzeige

- **openWB mit Benutzerverwaltung:** E3DC-Control unterstützt verschlüsselte HTTP- und MQTT-Verbindungen mit einem eigenen Konto je Wallbox. Unter „Wallbox & Fahrzeug“ → „Wallbox 1 – openWB Benutzerverwaltung“ beziehungsweise „Wallbox 2 – openWB Benutzerverwaltung“ stehen „openWB Benutzer“, „openWB Passwort“ und „Zertifikat prüfen und bestätigen“. Ein selbst signiertes Zertifikat benötigt eine bewusste Bestätigung nach unabhängigem Vergleich des Fingerabdrucks. Geänderte oder abgelaufene Zertifikate werden nicht automatisch übernommen. Mit Konto oder Zertifikatsbindung ist HTTPS verbindlich; eine bloße Adresse ohne diese Einstellungen bleibt für unverschlüsselte Bestandsanlagen nutzbar.
- **openWB-Status über MQTT:** Bei einer verschlüsselten Verbindung mit Benutzerkonto wird der aktuelle Status bevorzugt über MQTT gelesen; die SimpleAPI bleibt Rückfall und dient weiterhin den erforderlichen Rücklesungen. Änderungen an Konto, Ziel oder Zertifikat bauen die Verbindung neu auf. Fehlende Einzelwerte bleiben unbekannt; ein alter vollständiger Status ersetzt keine ausgefallene aktuelle Messung. Hinweise nennen Verbindungs-, Anmelde- und Zertifikatsprobleme getrennt.
- **openWB-Modus und Ladeprofil:** Die Wallbox-Seite zeigt den gemeldeten openWB-Modus und den Modus von E3DC-Control neutral nebeneinander. Bei fehlender Rückmeldung bleibt der openWB-Modus unbekannt. Hinweise zu Ladepriorität, eingestellter Fahrzeugentladung und „Sofort“-/„Zielladen“-Profilen verwenden nur belegte aktuelle Angaben; die konfigurierte Entladeleistung ist keine gemessene Entladung. Die Hinweise ändern keine Einstellung der openWB.
- **Fahrzeug-Ladezustand:** In der Anzeige erhält die laufende Stecksession Vorrang vor älteren Absteckwerten und zwischengespeicherten Anzeigen. Die gültige Zuordnung zu Fahrzeug und Ladepunkt bleibt Voraussetzung. Die Änderung erteilt keine zusätzliche Ladefreigabe.
- **Bluelink und Cloud-Anzeige:** Nach einer serverseitigen Kontoabmeldung pausiert E3DC-Control automatische Anmeldeversuche für sechs Stunden. Weitere Anmelde-, Bestätigungs- und Ratenfehler führen zu gestaffelten Pausen; ein Dienstneustart hebt sie nicht auf. Veraltete oder fehlgeschlagene Cloud-Abfragen werden am Fahrzeug-Badge mit Warnsymbol und Alter sichtbar.
- **Wallbox-Startmeldungen:** Erfolgsmeldungen verschwinden nach 20 Sekunden, Fehler- und Zeitüberschreitungsmeldungen nach 60 Sekunden oder früher beim Ladebeginn. Ein wiederholter Strombefehl wird als solcher bezeichnet; er belegt kein Aufwecken des Fahrzeugs.
- **Warnfarbe beim Fahrzeug-SoC:** Warnfarbe und Warnzeichen folgen derselben Warnbedingung, auch bei zwischengespeicherten, veralteten Schätzwerten und Warnungen des Cloud-Abrufs. Beim Rückfall auf den gespiegelten Wallbox-SoC bleibt keine Warnfarbe des zuvor angezeigten Fahrzeugs zurück. Die Änderung betrifft die Anzeige.

### Notstrom-Vorhaltung und Preissteuerung

- **Notstrom-Vorhaltung:** E3DC-Control kann einen eingestellten Speicherinhalt für den Abend und die folgende Versorgungsdauer vorhalten. Im Config-Editor unter „Speicher & Konfiguration“ → „Experimentelle Speicherregelung“ stehen „Notstrom-Vorhaltung“ mit „Aus (Standard)“, „Beobachten (keine Speicherbefehle)“ und „Halten“ sowie „Notstrom-Vorhalt am Abend (kWh Speicherinhalt)“, „Bezugszeit (Ortszeit)“ und „Versorgung mindestens bis (bestätigte Ortszeit)“. Die Vorhaltung ist experimentell und standardmäßig aus. Sie ersetzt weder die Geräte-Notstromreserve noch eine Prüfung der Notstromfähigkeit oder der Verluste der Anlage.
- **Reserve aus dem Netz nachladen:** „Reserve-Netzladen (bei Halten)“ ist ein eigener, standardmäßig ausgeschalteter Schalter. Unterhalb des eingestellten „Höchster Bezugspreis (ct/kWh)“ kann E3DC-Control die noch fehlende Reservemenge im vorhandenen Ladeweg einplanen, auch bei festen Zeitfenstertarifen. In „Beobachten“ erfolgt nur eine Rechnung. Halten kann mehr Netzbezug verursachen; Nachladen verursacht Bezugskosten. Eine fehlende Preisgrundlage erlaubt kein Reserve-Netzladen.
- **Grenzen der Vorhaltung:** Ohne gültige Prognose wird die volle eingestellte Vorhaltung bis zu einer bestätigten Freigabe gehalten. Fehlt ein gültiger aktueller Akkustand, nehmen sich Halten und Reserve-Netzladen zurück; andere Schutzsperren bleiben erhalten. Manuelle Batteriebefehle setzen die Vorhaltung mit Hinweis aus. Hausanschluss, Geräte-Notstromreserve und externe Steuerungsrechte bleiben vorrangig. Die Vorhaltung wird nicht für wirtschaftlichen Verkauf freigegeben, soweit kein belegtes Wiederaufladen aus PV dafür vorhanden ist.
- **Netzladung nach tatsächlichem Bedarf:** Neue wirtschaftliche Netzladeaufträge benötigen eine belegte Ladeleistung und einen ausreichenden Nutzen für die tatsächlich versorgte Energiemenge. Ein einzelner späterer Spitzenpreis oder ein reiner Zielpuffer genügt nicht. Künftige günstige Ladefenster zählen nur, wenn sie tatsächlich ausführbar sind. Bereits laufende Aufträge können im selben Fenster bis zum Ziel weiterlaufen; ein mengenbedingt geschlossener Rest führt nach erfolgter Ladung nicht sofort wieder zur Entladung.
- **Kosten und Mindestmenge:** Im Config-Editor unter „Tarif & Strompreise“ → „Details zur Speicher-Netzladung“ sind „Akkuverschleiß“, „Speicher-Wirkungsgrad“, „Mindestmenge je Netzladeauftrag“ und „Kapazitätsanteil der Mindestmenge“ einstellbar. Der Wirkungsgrad gilt für Laden und Entladen zusammen. Ohne eigene Bestandswerte gilt für die Mindestmenge der größere Wert aus 0 Wh und 5 % der nutzbaren Speicherkapazität, bezogen auf die Netzenergie je Auftrag. Eigene gespeicherte Werte bleiben erhalten. Erst beide Mindestwerte auf 0 heben das Minimum auf.
- **Übergang zwischen Preisplänen:** Bei einer vorübergehenden Planlücke kann ausschließlich eine bereits gültige, die ganze Viertelstunde umfassende marktbedingte Entladesperre bis zum erwarteten Folgeplan mit 20 Sekunden Übergangsfrist weitergelten, insgesamt höchstens 15 Minuten ab der ersten ungeklärten Lücke. Wiederholte Fehler verlängern diese Frist nicht. Ein gültiger beendeter Auftrag, Nutzer-Aus und vorrangige Schutzgründe wirken ohne diese Überbrückung. Planqualität und tatsächlich aktive Steuerung werden getrennt angezeigt.
- **Externe Direktvermarktungssteuerung:** Bei einem verbindlichen externen Luox-Steuerungsrecht beginnt E3DC-Control weder eine automatische Markt-Netzladung noch eine Reserve-Netzladung. Eine allgemeine Erlaubnis zum Netzladen hebt dieses Steuerungsrecht nicht auf. Manuelle Netzladebefehle bleiben mit einem sichtbaren Hinweis möglich.
- **Spezialtarif und Octopus Heat:** Preisvorschau und lokale Tagespreisachse verwenden den eingerichteten Tarifplan auch ohne erreichbare Börsenquelle und ohne Börsen-Cache. Die Spezialtarif-Vorschau setzt den Tagesplan bis zu den nächsten veröffentlichten Preisen fort. Ungültige Tarifstufen erlauben keine lokale Veröffentlichung und keine Preis-Netzladefreigabe. Die Prüfung des Komfort-Preislimits vergleicht beim Spezialtarif die tatsächlichen Planpreise.
- **Marktverlauf im Diagramm:** Ein bestätigter Ladezustandsverlauf mit Preissteuerung wird in den Speicherdiagrammen angezeigt; größere Ansichten ergänzen Vergleichslinie und Zeitfenster. Fehlt die Bestätigung, verschwindet die Marktanzeige mit einem Hinweis. Eine verspätete Antwort kann einen inzwischen ungültigen Verlauf nicht wieder einblenden. Die Anzeige ändert keine Gerätebefehle.

### Wärmepumpe und Heizstab

- **MQTT-Wärmepumpe (nur Anzeige):** Im Config-Editor im Wärmepumpenbereich bietet „Wärmepumpen Typ“ die zusätzliche Auswahl „MQTT-Wärmepumpe (nur Anzeige)“. E3DC-Control zeigt damit MQTT-Leistung, Heizleistung, Temperaturen, Status und einen aus frischen Einzelwerten berechneten COP; eine native Gerätesteuerung entsteht daraus nicht. Eine vorhandene SG-Ready-Ansteuerung über Shelly bleibt separat möglich. `in/heatpump/power_w` und `in/heatpump/electric_w` enthalten die elektrische Wärmepumpenleistung ohne Zusatzheizung in W, `in/heater/power_w` die getrennte Zusatzheizung. Liefert die Quelle nur die Summe, wird ausschließlich `in/heatpump/power_w` gesendet; der getrennte Heizstabwert und `electric_w` bleiben aus. So zählt die Zusatzheizung einmal; aus der Summe wird kein COP berechnet. `heat_kw` erwartet kW. Bei dieser Auswahl versorgt ein eigenes „WP-Leistungs-Topic (optional)“ ausschließlich Leistungsanzeige und Bilanz; der getrennte Eingang `electric_w` bleibt für den COP erhalten. Die Auswahl wird nicht automatisch aktiviert.
- **Automatische Zusatzfreigaben ab Min SoC:** PV-, Preis- und Tariffenster-Zusatzfreigaben starten nur bei gültigem Akkustand ab „Min SoC (%)“. Das Feld steht im Config-Editor unter „PV-Überschuss-Boost“ → „Freigabe und Saison“. Unter Min SoC minus fünf Prozentpunkten, mindestens 5 %, endet die Freigabe. Bei aktivem Taktschutz laufen zuvor die belegte Verdichter-Mindestlaufzeit und der mindestens zehnminütige Signalhalt ab; beide Fristen laufen parallel. Das kann vorübergehend Netzbezug oder eine Entladung unter Min SoC bedeuten. Netz-, Hardware-, Quellen- und andere Schutzgrenzen bleiben vorrangig; die Eigenregelung der Wärmepumpe bleibt unabhängig.
- **Mindestlaufzeit und Datenlücken:** Ein bestehender eigener Warmwasser- oder PV-Auftrag kann bei fehlender Budgetzusage innerhalb seiner belegten Haltefristen bestehen bleiben; daraus entstehen keine neuen Starts oder Sollwertanhebungen. Fallen Speicherbudget und Speicherzustand vollständig aus, wird ein nachweislich laufender Verdichter innerhalb dieser Fristen weiter geschützt, obwohl der Reservezustand unbekannt ist. Die Laufzeit wird bei einem Besitzerwechsel nicht neu begonnen. Nach einem Neustart gilt die kürzere Dauer aus gespeichertem Wert und aktuell eingestellter Mindestlaufzeit der ursprünglichen Laufzeitklasse.
- **PV-Energiekonto der Wärmepumpe:** Ein gültiges Konto kann nach einem Neustart mit bestätigter Uhr fortgeführt werden. Eine frische Rücklesung kann einen bereits beendeten eigenen Luxtronik-Auftrag abschließen; normale Antwortlatenz führt nicht mehr zu einem fälschlich ungültigen Abschluss. Ein ungültiger Abschlussbeleg verwirft nicht das bestehende Energiekonto.
- **Boost-Einstellungen:** „PV-Überschuss-Boost“ bündelt „Boost-Zieltemperaturen“ und „Freigabe und Saison“. Die Hilfetexte erklären die Verwendung als Sollwert oder als Bedarfsschwelle für SG-Ready, abhängig vom Wärmepumpentyp.
- **Stiebel-Eltron ISG:** Vorlauf und Quellentemperatur verwenden Istwerte; Soll- und Mindestwerte werden nicht mehr ersatzweise als gemessene Temperatur angezeigt. Verdichterdrehzahl und direkte WPM-G-Phasenleistung bleiben ohne belegte Reglerzuordnung deaktiviert. Unvollständige Shelly-Dreiphasenmessungen liefern keine scheinbar vollständige Summenleistung. Fehlende Werte bleiben unbekannt; Schätzleistung belegt keinen Verdichterlauf. Dadurch können bisher angezeigte Werte nach dem Update entfallen.
- **Luxtronik-Historie:** Neue Kurzzeit-Historienzeilen enthalten gezielt die für Diagramme und Tagesauswertung benötigten Werte und benötigen dadurch weniger Platz. Der aktuelle Vollzustand und das bestehende Tagesarchiv bleiben verfügbar; ältere Historienzeilen werden nicht umgeschrieben.

### Klima, MQTT und Prognosediagnose

- **Lastprognose aus dem Verlauf:** E3DC-Control trainiert die Haus- und Wärmepumpenprognose aus bis zu 30 Tagen gesicherter Minutenhistorie aller Wochentage und ergänzt den laufenden Tag. Unvollständige Tage, größere Messlücken und Abschnitte mit unbekanntem Wallboxanteil werden ausgeschlossen. Gemessene Außentemperaturen fließen nur bei ausreichender Abdeckung und Schwankung ein; andernfalls lernt das Modell ohne Temperaturmerkmal. Für die Vorhersage gilt zuerst die Wetterprognose, bei Lücken das gemessene Trainingsmittel derselben Ortszeitstunde, ersatzweise das gemessene Gesamtmittel.
- **Plausibilität und Wiederholschutz der Lastprognose:** Die Haus-Plausibilitätsprüfung begrenzt grobe Modellausreißer vor der Korrektur anhand früherer Prognoseabweichungen. Die ausgegebene Prognose erhält dadurch keine feste Tagesobergrenze. Ein fehlgeschlagenes oder abgebrochenes automatisches Nachtraining aus der Prognose wird frühestens nach sechs Stunden erneut versucht; der Wiederholschutz ist flüchtig und endet bei einem Neustart. Unter „Standort & PV-Prognose“ → „Haus-Tagesreferenz für ML (kWh)“ steht die Obergrenze der Referenzbasis, Standard 24 kWh. Der Validator weist bei weniger als 8 oder mehr als 80 kWh beratend auf die Plausibilität hin. Der Rückweg unter „Bisheriges ML-Training verwenden“ → „Ein“ stellt Trainingsquelle und Korrekturreihenfolge zurück; Standard „Aus“ verwendet das neue Verfahren. Beim Wechsel wird das Modell bei der nächsten Prognose neu trainiert.
- **Zwei Klimaanlagen getrennt messen:** Im Klima-Bereich des Config-Editors lässt sich ein zweiter Messpunkt über „Name Anlage 2“, „Zweiter Shelly-Zähler IP“, „Zählertyp Anlage 2“ und „Phase / Kanal“ einrichten. Ohne zweiten Zähler bleibt die bisherige Messung. Energiefluss und mobile Ringanzeige zeigen die Summe; Hover, Kachel und aufklappbare mobile Details ergänzen die Einzelwerte. Der zweite Zähler dient nur der Messung. Fehlt ein Summand, bleibt die Summe unbekannt und der Hauswert heißt „Haus inkl. Klima“.
- **Klima-Verlauf und Langzeitwerte:** Neue Messungen speichern die Aufteilung je Anlage auch für Verlauf, Tages-, Monats- und Jahreswerte. Alte Zeiträume ohne Einzelmessungen werden nicht nachträglich aufgeteilt. Unvollständige Tage bleiben für verspätete Messungen innerhalb der bestehenden 90-Tage-Aufbewahrung ergänzbar; unveränderte Rohdaten werden nicht wiederholt vollständig gelesen. Bestehende Haus-, Kosten- und Summenwerte werden dabei nicht neu berechnet.
- **MQTT-Werte zyklisch senden:** Im Config-Editor unter „Schnittstellen & MQTT“ ergänzt „Werte zyklisch wiederholen (s)“ das bisherige Senden bei Änderungen. Standard 0 bedeutet aus; eingeschaltet sind 10 bis 3600 Sekunden wirksam. Änderungen werden weiter unmittelbar gesendet. Mit eingeschalteter Wiederholung stammen Budgetwerte und Freigaben ausschließlich aus der höchstens 60 Sekunden alten Budgetdatei; wiederholtes Senden macht alte Messdaten nicht frisch. Preisfenstersignale folgen dem aktuellen Beginn und Ende des Fensters.
- **Eigenes MQTT-Topic für die Wärmepumpenleistung:** Unter „Schnittstellen & MQTT“ → „WP-Leistungs-Topic (optional)“ kann ein genaues Topic mit einer rohen Zahl in W eingetragen werden; leer bleibt das bisherige Verhalten. Eine Home-Assistant-Entity-ID ist kein MQTT-Topic. Die Leistungsquelle wird für Anzeige und Aufteilung nachvollziehbar gebunden; der konfigurierte E3DC-Leistungsmesser behält seinen Vorrang. Einrichtungsbedingte Neustarts laufen über die Installationszentrale.
- **MQTT-Fahrzeuge eingrenzen:** „Schnittstellen & MQTT“ → „MQTT-Fahrzeug-Freigabeliste (optional)“ begrenzt generische Fahrzeugnachrichten auf die exakt eingetragenen, kommagetrennten Namen. Leer bleibt der Eingang wie bisher offen. Dedizierte SoC-Topics, Bluelink und native openWB-Fahrzeugdaten bleiben außerhalb dieser Liste. Ausgeschlossene und noch nicht eindeutig zugeordnete alte MQTT-Werte gelten nicht als bestätigter SoC. Bei aktiver Zielplanung wird dann mit 0 % geplant; bestehende Ladefenster können damit weiterhin Netzladung vorsehen. Einstellungs- und Diagnoseexporte schützen die betreffenden Kennungen und Topics.
- **PV-Prognosediagnose je Fläche und Tracker:** Die Option „PV-Prognosediagnose“ unter „Standort & PV-Prognose“ ist standardmäßig aus. Die Diagnose archiviert zusätzlich Einzelprognosen je Fläche beziehungsweise Anbieterressource und gemessene MPPT-Energie. Sie zeigt Quellenalter bei Ausgabe, Zeitbezug, Auswahlgrund und Messlücken. Fachlich vergleichbare Auswertungen können über ein Update hinweg fortgeführt werden; ein früherer Bericht bleibt als solcher sichtbar. Unvollständige Messungen werden nicht zu 0 ergänzt. Die Zusatzdaten ändern weder Prognosewerte noch Planung oder Regelung. Die Aufbewahrung der Einzelreihen ist auf höchstens 45 Tage und ihren begrenzten Speicheranteil beschränkt.

### Installation, Hochverfügbarkeit und Webportal

- **Dienstaktionen nach einem Web-Update:** Die Prüfung der Dienststeuerung verwendet vorrangig den zur Installation gehörenden, root-eigenen Modul-Vertrag. Ein alter Git-Stand allein sperrt dadurch keine passende Dienststeuerung mehr. Bei einer echten Abweichung nennt die Oberfläche „System reparieren (Backup + Stable-Abgleich)“ als nächsten Schritt.
- **PiGuard und Dateirechte:** Das Update erneuert eine fehlerhafte PiGuard-Prüfsummenbindung auch bei unveränderter Python-Umgebung und bei einem fehlgeschlagenen Dienst. Scheitert die Reparatur, erscheint eine Warnung mit Verweis auf das Wächter-Menü. Die Rechte-Reparatur berücksichtigt zusätzliche ausgelieferte Webdateien.
- **Hochverfügbarkeits-Synchronisierung:** Temporäre Austauschdateien werden ausgelassen. Während der Übertragung verschwundene Dateien lösen einen unmittelbaren Wiederholungsversuch aus; ein weiterhin unvollständiger Abgleich wird nicht als erfolgreicher vollständiger Abgleich gemeldet.
- **Lesbare Rückmeldungen:** Ungültige Zeichen aus Prozessausgaben verhindern nicht mehr die JSON-Antwort von Dienstaktionen, Einrichtungsplan und Installationszentrale. Erfolg und Fehler bleiben unterscheidbar. Diagnose-Auswahlkästchen behalten ihre Breite; Hinweise zu Zeitüberschreitung, Sicherungsbestand, Dienstkonflikten und Rückfall sind präzisiert.

### Hinweise zum Update

- **WebSocket-Dienst:** Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt. Für externe Smart-Home-Anbindungen steht der MQTT-Hub mit den dokumentierten Topics zur Verfügung; das Webportal nutzt weiterhin HTTP-Abfragen. Die Luxtronik-Anbindung bleibt unverändert.

## [5.5.4] – 2026-10-12

### Installation und Installationszentrale

- Module per Klick: Die Installationszentrale installiert und entfernt Module auf Bare Metal wieder über einen festen, root-eigenen Launcher mit root-eigener Freigabeliste (`install`/`remove`; `enable` über den vorhandenen Service-Wrapper). Der Auftrag läuft als zeitlich begrenzter systemd-Dienst (höchstens 30 Minuten), nur eine Ausführung gleichzeitig, mit Backup-Snapshot vorher unter `/srv/e3dc-control-backups/web_installer/<Zeit>-<Aktion>-<Modul>` und einer lesbaren Statusdatei ohne Geheimnisse. Hochverfügbarkeits- und Shadow-Rollen sind ausgeschlossen; die Bindung erfolgt an den freigegebenen Stand, nicht an das Nutzer-Git, sodass ein reguläres Update den Launcher nicht sperrt. Nach einem Raw-Import werden die Auto-Install-Regeln wie beim normalen Speichern ausgewertet; „Blockiert“ erscheint nur mit konkretem Grund. Ohne Web-PIN gibt es einen Hinweis, keine Sperre. In Docker wird kein Launcher eingerichtet; die Oberfläche verweist auf den Compose-Weg.
- Einrichtung aus dem Config-Editor: Der Config-Editor speichert die Konfiguration, eingerichtet wird in der Installationszentrale. Nach „Speichern und in der Installationszentrale einrichten“ arbeitet sie einen Einrichtungsplan selbst ab. Der Server bildet ihn aus dem gespeicherten Stand: höchstens die im Dialog bestätigten, tatsächlich geänderten Module, Abhängigkeiten zuerst (etwa Luxtronik Live vor dem Wärmepumpen Manager), Zustand und Grund je Schritt. Bisher liefen die Aufträge ohne Rücksicht auf Abhängigkeiten, und ein abhängiger Dienst konnte vor seiner Datenquelle starten. Eine installierte, inaktive Abhängigkeit wartet bis zu 60 s, eine fehlende blockiert sofort. Ein Fehler überspringt nur abhängige Schritte; „Erneut versuchen“ wiederholt nur fehlgeschlagene, blockierte und übersprungene Schritte. Der Plan ist an Konfiguration und Sitzung gebunden, verfällt ungestartet nach 30 Minuten und hält bei erneuter Speicherung an. Ein begonnener Plan läuft nach dem Neuladen und beim Aufruf über das Menü weiter; liegt der letzte Schritt mehr als 30 Minuten zurück, erst nach „Einrichtung fortsetzen“. Dienstschritte nutzen dieselbe Schutzschicht wie die Dienstkarten: Kerndienste werden nach einer Konfigurationsänderung nur neu gestartet, ein Start gilt erst mit aktivem Dienst als erfolgreich, und bei nicht erreichtem Zielzustand nennt die Meldung genau das. Für Hochverfügbarkeit, Shadow und Docker gibt es keinen Plan, sondern den Hinweis auf Konsole 49, das Systemupdate bzw. den Compose-Weg.
- Python-Pakete: `pyserial` wird zusammen mit `pymodbus` installiert, auch im Docker-Image und beim Update. `pymodbus` ab 3.16 ließ sich ohne `pyserial` nicht laden; frische Installationen und neu gebaute Images starteten deshalb den Heizstab-Dienst nicht. Betroffen ist jeder Dienstteil, der `pymodbus` lädt (Heizstab, iDM, Dimplex, Modbus-Pfade des Energy Managers).
- Erstinstallation: Sie richtet den Rechte-Reparatur-Starter und den Rechtevertrag mit derselben Inventur wie das Update ein, sodass „Rechte reparieren“ direkt nach der Erstinstallation verfügbar ist; bisher erst nach dem ersten Systemupdate. Gelingt das nicht, hält sie mit „Erstinstallation angehalten: Web-Dienststeuerung und Rechte-Reparatur konnten nicht vollständig eingerichtet und geprüft werden.“ und dem konkreten Fehler an.
- Optionale Python-Dienste (Wallbox, Wärmepumpe, Luxtronik-/iDM-/Stiebel-/Dimplex-Live, Heizstab, Klima, MQTT, Bluelink) werden auf Bare Metal mit dem gebundenen Python-venv der Installation eingerichtet, nicht mehr mit dem System-Python; ihre Abhängigkeiten werden in dieses venv installiert und nicht per Paketmanager ins System. Ohne vertrauenswürdig gebundenes venv lehnt die Einrichtung mit Grund ab. Docker behält seine Container-Laufzeit. Ein optionales Modul darf eingerichtet und aktiviert werden, sobald der Kerndienst installiert und aktiv ist; „gesund“ ist nur noch Anzeige und Warnung. Bisher scheiterte die Erstinstallation ohne E3DC-Zugangsdaten an dieser Sperre.
- Konsolenmenü des Energy Managers: Wärmepumpentyp und Adressen werden in die aktive Konfiguration `data/e3dc_v4.json` geschrieben. Bisher landeten sie nur in der Altdatei, der Dienst meldete „Kein Heizstab/Shelly/BWWP-Zusatzverbraucher konfiguriert“ und startete alle 30 s neu. Die Einrichtung setzt eine ausgeschaltete Automatik („Automatik darf steuern“) nicht mehr auf Ein. Ein eigener Dienst im Zustand „failed“ oder in einer Neustartschleife blockiert die Einrichtung nicht mehr; fremde oder unklare Zustände bleiben gesperrt. Der Matter-npm-Pfad wird ermittelt statt fest auf `/usr/bin/npm` gesetzt.
- Konsole 41 (Energy Manager): Die Typauswahl ist vollständig wie im Config-Editor (−1, 0 bis 6 mit denselben Bezeichnungen); ohne Auswahl gibt es keinen stillen Standard. Gestoppt und deaktiviert werden nur Dienste, die der gewählte Typ tatsächlich ausschließt (der Heizstab-Dienst nicht pauschal, bei Typ 2 nicht der Energy Manager). Bei einem Typ, der den Energy Manager braucht, wird die Luxtronik-Freigabe wie im Config-Editor gesetzt; das Abschlusslabel stimmt auch für Typ 3 und 6. Fehlt der Wärmepumpentyp, überspringt nur die Headless-Komplettinstallation den Schritt mit Meldung; der direkte Konsolenaufruf endet mit einem verständlichen Fehler und nächstem Schritt.
- Installationszentrale, Karten und Zustände: Für Hochverfügbarkeit, Shadow und PV-Prognosediagnose gibt es kein „Installieren“; die Karten nennen den Weg (Hochverfügbarkeit über Konsole 49, Shadow über das Systemupdate, beides nur Bare Metal). Die HA-Rolle ist im Modul-Dialog und im Config-Editor nur lesbar; eine abweichende Rolle wird beim Speichern mit dem Hinweis „Rollenwechsel nur über Konsole 49“ abgelehnt, weil ein stiller Rollenwechsel auf einer Einzelanlage die Regelung anhält. Eine installierte, aber inaktive oder deaktivierte Unit heißt „Installiert, nicht aktiv“ und bietet Start und Aktivieren statt „Installieren“. Mehrere Blockergründe werden mit „(+N weitere)“ und „Blocker anzeigen“ gezeigt; Karte, Blockertext und Konfigurationsdialog verwenden die Beschriftungen des Config-Editors statt roher Schlüssel. Der Systemupdate-Blocker greift nur bei fehlender Unit; Installieren und Entfernen erscheinen nur mit vorliegender Bereitschaftsantwort. Fehlt eine Kern-Unit, nennen Blockertext und Tooltip „Konsole 1) Installation / Update“.
- Installationszentrale, Meldungen: Läuft bereits ein Systemjob, erscheint „Ein Systemjob läuft bereits; Status wird übernommen.“ statt eines Lesefehlers; mehrzeilige Meldungen bleiben lesbar; „Letzter Job“ zeigt den jüngeren Eintrag (Modulauftrag oder Job-Test). Der Begriff „Launcher bereit“ wird einheitlich verwendet, der dauerhaft deaktivierte Knopf „Wrapper-Webzugang gesperrt“ ist entfernt. Die Rechtereparatur-Texte sind neutral formuliert („die Rechtereparatur erneut starten“). In Docker ist „System reparieren“ deaktiviert und zeigt den Docker-Hinweis.
- Dienstüberwachung: Der MQTT-Hub schreibt alle 30 s ein Lebenszeichen ohne Zugangsdaten in die RAM-Disk; die Installationszentrale wertet es mit 120 s Frist aus, sodass der laufende Hub in Docker nicht mehr nach etwa einer Stunde als „inaktiv“ oder „fehlt“ erscheint. Die Matter-Bridge schreibt alle 60 s ein Lebenszeichen, auch ungepaart. Die WebSocket-Karte nutzt einen eigenen Prozessnachweis statt der Datei des Live-Dienstes. Gestoppte Dienste mit Container-Zuordnung zeigen in Docker „inaktiv“ mit Start statt „fehlt“; die Klima-Dienste haben eine Zuordnung. Nach Start oder Neustart auf Bare Metal wird der Zustand nach 2 s erneut gelesen. Frischegrenzen mit Reserve über dem Schreibtakt: Speicherplaner 1200 s, PV-Prognose 9000 s, Fahrzeugdienst 1800 s; der Notifier wird ohne Lebenszeichendatei bewertet, Luxtronik Live über seine Wärmepumpendatei.
- Modul-Konfiguration: Zugangsdaten werden im Dialog nicht angezeigt („Zugangsdaten werden nicht angezeigt. Leer lassen = unverändert.“). Wärmepumpentyp 6 ist wählbar; eine unbekannte Auswahl bleibt sichtbar und wird beim Speichern abgewiesen. Die PV-Fläche trägt den Geometrie-Hilfetext des Config-Editors. Wärmepumpentyp und Shelly-3EM-Felder liegen im Heizstab-Dialog, der iDM-Port nur im Live-Dialog; Heizstab-Begleiter sind Luxtronik, iDM, Stiebel und Dimplex. E3/DC-, Prognose- und Telegram-Felder haben Beschriftungen; Zugangsdaten erscheinen nie als Wert. Die PV-Prognosekarte bietet Einrichten und den speicherbaren Schalter „PV-Prognosediagnose“; in Docker zeigt sie das Badge „Containerstart“.
- Matter-Web-Installation: Fehlen node, npm oder avahi-publish-service, blockiert die Vorprüfung mit Hinweis auf Konsole 45; scheitert die npm-Vorbereitung, wird die Unit weder geschrieben noch aktiviert. Konsole 45 führt `npm ci` als Installationsbenutzer aus (ohne äußere Shell, 600 s Zeitgrenze).
- Diagnosepaket und Backup: `data:`-Kandidaten im Diagnose-ZIP laufen über denselben Maskierer; das Diagnose-Modal nennt pseudonymisierte LAN-IPs. Der öffentliche Backup-Status enthält feste Codes und neutrale Texte ohne Pfade; Details stehen nur im root-eigenen Protokoll. Backup-Plan und Dokumentation nennen den Modul-Launcher als vierten gesicherten Starter. Das Backup-Menü gibt Fehler jedes Schritts weiter; ein Abbruch bleibt ein Abbruch.
- Konsole allgemein: Hauptmenü 2 prüft den Storage Manager lesend; ein stehender Regler ist ein Befund. Menüpunkt 5 heißt „Rollback auf freigegebenes Stable-Release“. Reparaturverweise zeigen auf Menü 3, Installation/Update bzw. Expertenmenü 15. Das Wächter-Menü 15 nennt seine tatsächliche Aktion (keine Telegram-Zusage) und liest nur das Vorhandensein von Telegram-Daten. Der venv-Wechsel erklärt den alten Dienstinterpreter und die Reihenfolge „Update, dann alten Ordner löschen“. Konsole 46 nennt den richtigen Zieldienst (MQTT-Hub). Konsole 47 weist beim Einrichten von Mosquitto auf den anonymen Zugang im Netz hin. Konsole 48 schreibt MQTT-Benutzer und -Passwort nur noch in die aktive Konfiguration und liest das Passwort verdeckt. Fehlt der root-eigene Update-Dispatcher, melden `e3dc-setup`, Konsole und Wrapper Exit 127 mit dem nächsten Schritt (Bootstrap aus dem Release). README und Quickstart nennen die Konsolenpunkte 42 bis 49 und die echten Headless-Einstiege.
- Vollentfernung: Ohne Docker-Kommandozeile bricht sie auf Bare Metal nicht mehr ab; alle Prüfungen, die zum Abbruch führen können, laufen vor dem Stoppen und Löschen der Units. Bleiben die Daten erhalten, bleiben auch alle persistenten Webdateien. Der Shadow-Sync-Dienst wird mit entfernt. Der Rollenanker `/etc/e3dc-control/instance_role.json` wird nach bestandenem Regler-Nachweis und Unit-Entfernung gebunden entfernt (Hinweis, wenn die Rolle nicht „off“ ist; ein laufender Regler verhindert die Entfernung); Fehler dabei sind Warnungen mit Pfad und genau einem Prüfschritt. Die Optionen 2 bis 6 fragen zurück, Option 5 nennt den Stopp aller Regler. Die Cron-Bereinigung meldet ihr tatsächliches Ergebnis.
- Notfallmodus und Rollback: Auf Hochverfügbarkeits-Slave im Standby und auf Shadow wird der Dienstneustart mit Hinweis übersprungen (ein Slave im Failover startet neu); der Rückgabecode wird geprüft und der Text nennt die drei neu gestarteten Dienste; `__pycache__` wird erst nach Rückfrage gelöscht; der Hinweis zum Altkonflikt stoppt nur den Altdienst `e3dc`, nicht den WebSocket-Dienst; Tipps verweisen auf „1) Installation / Update“ statt auf nicht vorhandene Dateien. Der Notifier-Standby gilt auch auf einem Slave. Rollback-Texte nennen bei leerer Liste den Grund und den Rückweg, unterscheiden einen Lesefehler von „keine Freigabe“ und nennen Sicherungspfad und genau einen nächsten Schritt. Der Docker-Rückwechsel fragt bei fehlgeschlagenem Stopp nach, startet den Altdienst nicht und reicht Rechtefehler durch.
- WebSocket-Dienst: Er ist Pflichtdienst des Kernsystems; die Installationszentrale bietet kein „Entfernen“ mehr an. Karte, Katalog und Dokumentation sagen, dass die Weboberfläche ihn derzeit nicht nutzt und ihre Daten über regelmäßige HTTP-Abfragen aktualisiert. Die sieben Pflichtdienste stehen in `doc/Installationszentrale.md`.

### Wallbox

- Beobachtete Wallboxen (openWB 2.x als Primary, Modus `Aus`) öffnen die Ladeseite des Speichers nicht mehr über das hinaus, was der normale Kurvenregler für dieselbe Kurve ausgibt; es gibt kein Automatik-Laden mit Maximalgrenze und keinen festen Ladebefehl wegen der Wallbox mehr. Ihre einzige Wirkung liegt auf der Entladeseite: In `PV-Kurve ruhig` wird die Speicherentladung während einer laufenden Ladung auf das Haus-/Wärmepumpen-Defizit gedeckelt; in `PV + Akku bis Untergrenze` ist sie oberhalb von `wbminsoc` frei und darunter gedeckelt. `wbminsoc` hebt in `PV-Kurve ruhig` die Ladekurve nicht mehr an.
- openWB 2.x: Ladepriorität („Fahrzeuge“, „Speicher“, „nach SoC des Speichers“), eigener Lademodus, Softwareversion und Abschaltverzögerung werden rein lesend ausgewertet, auf der Wallbox-Seite angezeigt und beratend bewertet; an der openWB wird nichts geschrieben. Empfohlen ist die Ladepriorität „Speicher“, damit die openWB die Speicherladung nach Ladekurve berücksichtigt.
- `PV + Akku bis Untergrenze`, alle Wallboxen (geregelt und beobachtet; in `Aus` nur mit „Nur beobachten, Speicher oberhalb Hausreserve freigegeben“): Reicht die PV-Restprognose unter den Speicher- und belegten Fahrzeug-Leistungsgrenzen nicht für Akku und aktives Fahrzeug, endet die heutige Ladekurve bei `wbminsoc` statt beim normalen Abendziel, auch bei Prognose auf 100 %; geregelt wird wie bei der normalen Speicherladung. Bedarf 0 lässt das normale Ziel bestehen; unbekannter Bedarf zählt nach bestätigter Ladung nur am selben Kurventag und in derselben Steck-Episode weiter und endet nach 60 Minuten unter 300 W bei ausreichendem Angebot. Zur normalen Kurve ab 110 % Deckung, zurück unter 100 %; jede Wahl hält etwa 15 Minuten. Folgetage und Netzladeziele bleiben normal.
- openWB Pro: Ein bestätigtes Abstecken gilt jetzt auch für die Pro als „nicht gesteckt“. Bisher blieb der Steckzustand unbekannt, und der Speicher hielt dauerhaft einen Lückendeckel, der Netzbezug trotz freiem Speicher verursachte.
- openWB 2.x als Primary: Ein an der openWB gesetzter Stop gilt als Nutzerpause und wird nicht mehr nach Sekunden auf PV zurückgestellt; die Pause endet beim Abstecken oder bei einer neuen Wahl in E3DC-Control oder an der openWB. Erkannt wird nur eine beobachtete Umschaltung eines zuvor eigenen Modus; eigene Stop-Befehle und veraltete Statusdaten erzeugen keine Pause. Ein Stop unbekannter Herkunft erscheint als Statusgrund „Stop an der openWB: Herkunft unbekannt“ und wird nicht zurückgestellt. Ein an der openWB gewähltes „Sofort“ bleibt ebenfalls stehen.
- Akkustützung in `PV-Kurve ruhig` nur bei bekannter Korridorlage: Fehlt die Korridorlage im Budget oder ist sie unbekannt, gibt der Speicher keine Stützung frei (nur PV). Ohne Kurve, etwa nachts, bleibt die Freigabe wie bisher; die Untergrenzen-Modi sind unverändert.
- Startknopf (Dashboard und Wallbox-Seite): Er ändert den Lademodus nicht mehr; bisher setzte er `PV-Kurve ruhig` bzw. die Schnellaktion beide Wallboxen um. Er löst Nutzerpause, Abbruchmerker, die Wiederanlaufsperre nach einem Kaskaden-Stop (alle Kaskaden-Gründe), den Ladeende-Merker und den Nullanker der Untergrenze und weckt das Fahrzeug je Gerätefähigkeit, nur für die angeklickte Wallbox. Schutzstopps und fremde Nullanker (etwa Budget 0, Prioritätsstopp, Pre-Dump-Freigabe) hebt er nicht auf; die Anforderung bleibt dann mit ehrlicher Meldung stehen. Steht die Wallbox auf `Aus` bzw. autonom, sendet er keinen Befehl und meldet „Wallbox steht auf Aus – bitte zuerst einen Lademodus wählen“. Die Rückmeldung zeigt bis zu 60 s den tatsächlichen Stand; die Sitzung wird während des Wartens freigegeben. Ein bewusster Wechsel in einen Modus mit Akkustützung hebt die Wiederanlaufsperre ebenfalls auf; ein Wechsel in `PV-Kurve ruhig` oder `Grundladung stabil` nicht.
- Die Karte „Ladedauer (Stunden)“ der alten Wallbox-Ansicht (sichtbar nur ohne native Wallbox-Regelung) ist entfernt; sie setzte beide Wallboxen auf `Sofort`. Ihre Formularwege werden mit dem Hinweis „Es wurde nichts geändert“ abgewiesen. Ein Neuladen der Wallbox-Seite erhält temporäre Stopps, solange der Modus unverändert bleibt. Sofortladen erfolgt je Wallbox über den Modus `Sofort bis Preislimit`.
- openWB Pro, Bereitschaft nach Fahrzeug-Ladeende: Das Mindestangebot bleibt nur stehen, solange das Quellenbudget des aktiven Modus die Mindestleistung der gehaltenen Phasenzahl trägt (PV; in Modi mit Netz- oder Akkufreigabe auch diese Quellen; das Wolken-Kontingent zählt nicht als Quelle). Fehlt das Budget länger als die Startfenster-Haltezeit (Standard 180 s), setzt die Regelung einmal 0 A und sendet danach keine weiteren Befehle. Kommt Budget zurück, bietet sie den Mindeststrom mit einem einzigen Strombefehl wieder an, ohne CP-Unterbrechung, Weckimpuls oder Phasenwechsel. Ein kurz veraltetes Budget oder ein kurz fehlender Status einer anderen Wallbox lässt ein stehendes Angebot höchstens bis zum Ende des Live-Hold-Fensters (45 s nach dem letzten gültigen Beleg) stehen, hebt es aber nie an und bietet nichts neu an; ein Hausdeckel unter dem Angebot wirkt sofort. Bei mehreren Wallboxen gilt: PV und zulässiger Netz-/Akkurahmen sind alternative Budgets, die fremde Verpflichtung (Istleistung, zugeteilter Ausgang oder höher priorisierte Mindestbereitschaft, nicht deren Summe) wird genau einmal abgezogen; ein zugeteilter, noch nicht ziehender Ladepunkt reserviert seinen Anteil. Die Statusgründe heißen neutral „Fahrzeuggrenze erreicht.“ bzw. „Schutzstopp bleibt aktiv.“. Der schnelle Start nach dem Abstecken, Startfenster, Nutzer-`Aus`, Pause, Sperre und Notaus bleiben unverändert.

### Speicher und Tarif

- Doppelzählungen im Speicherregler behoben: (1) Der Bilanzrückfall für das Haus ohne Wallbox zog die bereits herausgerechnete Wärmepumpe nochmals ab (etwa 2200 statt 200 W Hausgrundlast); (2) der Haus-/Wärmepumpen-Deckel setzte ohne Wärmepumpe den Heizstab als Ersatz ein; (3) die Pre-Dump-Lokallast addierte eine im Haus enthaltene externe Wallbox und den Heizstab doppelt; (4) das Hybriddiagramm zog Wärmepumpe und Heizstab doppelt ab, obwohl der Historywert den Heizstab schon enthält. Haus samt Wärmepumpe ohne Wallbox kommt jetzt aus einer gemeinsamen Hilfsfunktion; Messpunkte bleiben wie bisher (E3DC-Wallbox separat, externer Anteil im Haus); gespeicherte Historywerte ändern sich nicht.
- Tarif-Halt beim Netzboost der Wärmepumpe: Läuft der Netzboost (Freigabe in der Konfiguration und frisches Netzboost-Signal), begrenzt der Speicher seine Entladung auf den Hausrest ohne Wärmepumpe, unabhängig vom Tariffenster-Heizen. Fehlendes oder altes Signal, fehlende Wärmepumpen-Einzelmessung oder ein Heizstab-Netzboost ergeben keinen Halt; Notstromreserve und Lastspitzenkappung bleiben vorrangig.
- Lade- und Entladegrenze an den Gerätegrenzen: Die wirksame Grenze je Richtung berücksichtigt das Gerätemaximum des Speichers (bevorzugt aus dessen Systemdaten). Liegt der konfigurierte Wert darüber oder ist er leer bzw. unter 300 W, gilt der Gerätewert, und die Konfigurationsprüfung meldet es („Eingetragen sind X W, der Speicher erlaubt höchstens Y W. Verwendet werden Y W.“ bzw. „Keine plausible Eingabe; verwendet werden Y W aus dem Speicher.“). Werte zwischen 300 W und dem Gerätemaximum bleiben als bewusste Drosselung; unter der E3DC-Empfehlung gibt es nur einen Hinweis. Gerätewerte unter 300 W gelten als ungültig, dann bleibt die Nutzereingabe wirksam. Vom Speicher abgelehnte Leistungsvorgaben werden nicht mehr in jedem Zyklus wiederholt: Erneut gesendet wird gestaffelt (30 s bis höchstens 300 s) nur nach einer beantworteten Ablehnung; Übertragungsfehler ohne Antwort behalten den 10-s-Abstand, und ein um weniger als 50 W driftendes Ziel löst keine neue Vorgabe aus. Die Konfigurationsprüfung lädt dafür nicht mehr den Speicher-Manager, sodass ein Dienststopp sauber endet.
- Planer: Die Speicher-Simulation beginnt beim aktuellen Zeitpunkt statt an der vollen Stunde; bereits vergangene Viertelstunden werden nicht mehr als künftige Ladung addiert. Die Erreichbarkeit des Tagesziels kippt dadurch nicht mehr stündlich. Die Ladeverteilung ist auf den tatsächlichen Überschuss gekappt. Das Planformat ist nur ergänzt; alte Pläne bleiben lesbar.
- Feste Tarife (Spezialtarif-Tagesplan, Octopus-Stufen): „günstig“ wird aus den Tarifstufen abgeleitet, nicht mehr aus dem 25-%-Quantil des Tages. Bei einem kurzen günstigen Fenster (unter einem Viertel des Tages) galt bisher der ganze Horizont als günstig, und der Netzlade-Auftrag kippte kurz vor dem spätesten Ladestart auf „halten“; jetzt bleibt das Fenster gebunden und der Speicher lädt bis zum Ziel oder Fensterende. Bei mehr als zwei Stufen ist eine Zwischenstufe nur günstig, wenn sie nach der bestehenden Kostenformel wirtschaftlich ist; ein einheitlicher Tarif erzeugt kein künstliches Fenster; fehlende oder widersprüchliche Stufen geben kein Netzladen frei. Dynamische Tarife und die Direktvermarktung sind unverändert. Die Entscheidungsvorschau im Config-Editor liest den Tagesplan, zeigt leere Preisfelder als „nicht gesetzt“ statt 0, warnt beratend bei Freitext im Tagesplan und läuft auch auf älteren Safari-Versionen.
- Keine Ladegrenze unterhalb der Korridor-Untergrenze: Liegt der Speicher unter der Untergrenze seines Korridors (bzw. ohne Korridor hinter der Kurve), setzt der Speicher-Manager keine Ladegrenze mehr unter den verfügbaren PV-Überschuss; E3DC lädt frei. Bisher konnte der Nachholpfad die Ladegrenze schrittweise bis auf wenige hundert Watt absenken, obwohl der Speicher weit hinter der Kurve lag. Die Freigabe folgt der bestehenden Hysterese (Abstand größer 0,5 Punkte), damit der Regler an der Untergrenze nicht zwischen freiem AUTO und Halt wechselt; „Ziel unerreichbar“ oder „Abendziel-Rückstand“ allein heben die Ladegrenze nicht auf. Innerhalb des Korridors bleibt die Ladegrenze mit Abstand (Platz für die Mittagsspitze, Abregelschutz).

### Wärmepumpe und Heizstab

- Energy Manager ohne Wärmepumpendaten: War die Wärmepumpe nicht erreichbar, endete jeder Zyklus mit einer Logik-Ausnahme, und die Regeln für fehlende Daten liefen nie. Jetzt starten Warmwasser-Zeitfenster, Kühlfreigabe und Kühlmodus in jedem Zyklus aus; ohne gültige Daten gibt es keine neue Freigabe, und ein laufender Auftrag behält seine Mindestlaufzeit. Schwellen und Regeln sind unverändert.
- PV-Boost (Luxtronik, Messwertbetrieb): Eine kurze Messlücke bucht keine pauschale Leistung mehr auf das Akku- und Netzkontingent; bisher erschöpfte das das Netzkontingent innerhalb von Minuten. Der feste Takt „Start, 10 Minuten, Rücknahme, 20 Minuten Sperre“ entfällt. Ein Saisonwechsel beendet einen laufenden, PV-gedeckten Auftrag nicht mehr.
- Ein erreichtes Ziel ist kein Ende: Der PV-Sollwert bleibt stehen, solange die PV-Voraussetzungen erfüllt sind; den Verdichter stoppt die Wärmepumpe selbst. Für das Netzende zählt nur der gemessene Netzanteil der Wärmepumpe (höchstens der Netzbezug). Die Mindestlaufzeit bleibt als Hardwareschutz bestehen.
- Nutzer-`Aus` an der Wärmepumpe nimmt den Auftrag sofort zurück; ein laufender Verdichter behält seine Mindestlaufzeit. Die Wärmepumpen-Seite weist beim Klick auf `Aus` darauf hin.
- Haltevertrag ohne Akku- und Netzbrücke (Brücke 0): Eine vorgemerkte Rücknahme wird nur dann endgültig, wenn ein gültiges Messintervall einen gezählten Netzanteil über dem Band zeigt; ein einzelner kleiner Anteil oder eine PV-Rückkehr vor dem Mindestlaufende beendet nicht. Eine kurze Quellen-, Bilanz- oder Messlücke beendet ein belegtes Warten auf die Wallbox nicht.
- Tarif-Aufträge: Die SoC-Sicherheitsabschaltung (Mindest-SoC minus 5 %) beendet einen laufenden Tarif-Auftrag nicht innerhalb der Mindestlaufzeit, solange der Tarif-Halt des Speichers nachweislich aktiv ist; im Tarif-Halt speist der Speicher die Wärmepumpe nicht. Fehlt der Halt, greift der SoC-Schutz sofort. Fehlen Status oder Verdichterbeobachtung der Luxtronik, endet der Mindestlaufhalt erst nach einer Haltefrist von 60 s.
- Netzbezug-Stopp der Wärmefreigabe: Er greift nur bei anhaltendem Bezug über 2.500 W (30 s zusammenhängend, frisch gemessen) und zählt den der Wärmepumpe zugeordneten Anteil (höchstens die Wärmepumpenleistung, höchstens Netzbezug minus 200 W); Haushaltsspitzen und Anlaufstöße beenden nicht mehr. Ohne frische Einzelmessung der Wärmepumpe zählt der gesamte Netzbezug abzüglich 200 W mit derselben Entprellung. Eine konfigurierte Hausanschlussgrenze wirkt weiterhin sofort.
- Boost-Übernahme (Luxtronik direkt): Läuft der Verdichter nachweislich schon für die eigene Warmwasserbereitung, darf ein PV-Boost das Warmwasserziel anheben, wenn PV die aktuelle Leistung der Wärmepumpe deckt.
- SG-Ready (Stiebel ISG, Shelly, Dimplex): Die Heizgrenze sperrt die Freigabe nicht mehr. Warmwasser und Rücklauf werden unabhängig von der Heizgrenze geprüft; Bedarf besteht, wenn mindestens ein Kanal mit gültiger, frischer Temperatur unter seinem Maximum liegt. Ohne gültige Temperatur gibt es kein Signal.
- Quell-Erholung: Sie bremst einen PV-Boost im Messwertbetrieb nicht mehr, wenn gerade deutlich eingespeist wird (PV deckt Startleistung plus Reserve über die bestehende Qualifizierungszeit) und die Prognose Ladekurve und Wärme deckt. Eine laufende Pause endet dann als gewöhnliche, über mindestens 45 s bestätigte Rücknahme; neue Pausen sind danach gesperrt. Geplante Fenster (Netz-, Preis-, Tarif-Boost, Pre-Dump, „Warmwasser sofort“) behalten die Quell-Erholung wie bisher; Schutzgründe und Nutzer-`Aus` wirken sofort. Der Speicher-Manager erfährt die Freigabe und führt seine Anforderung nicht weiter.
- Saisonanzeige: Der Energy Manager veröffentlicht die Saison, mit der er regelt (Mittelwert der Außentemperatur gegen die Heizgrenze, Gleichstand ist Winter). Dashboard, Wärmepumpen-Seite und Vorschau zeigen genau diese Entscheidung mit dem Hinweis „gemittelt …, Heizgrenze …“. Bisher konnten Anzeige und Regelung widersprechen. Die Regelung selbst ist unverändert.
- Eine Rücknahme-Vormerkung aus einer einzelnen Zykluslücke heilt, wenn dieselbe Anforderung innerhalb von 45 s ohne Schutzgrund zurückkehrt; bisher beendete sie den Boost nach Ablauf der Mindestlaufzeit trotz Einspeisung. Eine spätere Lücke stuft eine gespeicherte Rücknahmeklasse nicht mehr still herab. Die Ursache der Rücknahme steht in der Diagnose.
- Config-Editor und Wärmepumpen-Seite zeigen die Wh-Kontingente von Akku und Netz mit Istwerten (verbraucht/verbleibend) und die Betriebsart „Messwertgeführt: Istaufnahme und Wh-Kontingente (empfohlen)“; die alten Texte zum „Wh-Wächter“ sind ersetzt.
- Heizstab und Pro3EM-Relais: Das globale „Automatik darf steuern“ wirkt jetzt auch auf den Heizstab-Dienst. Steht es auf Aus, sendet der Dienst keine Schaltbefehle an Heizstab, ELWA, Shelly-Heizlüfter oder das Wärmepumpen-Relais; Messen und Anzeige laufen weiter, ein laufender eigener Sollwert wird einmal sicher zurückgenommen, die Hand-Anforderung „Vollgas“ ist gesperrt und eine liegende Anforderung lässt sich abbrechen. Ein zugeordnetes Wärmepumpen-Relais, das beim ersten Lesen nach dem Dienststart eingeschaltet ist, gilt als eigenes; es läuft seine Mindestlaufzeit zu Ende und wird dann einmal bestätigt ausgeschaltet. Ein später von Hand, per App, Zeitplan oder Home Assistant eingeschaltetes Relais bleibt unberührt. Ist der Speicher-SoC unbekannt, hält das Relais im globalen Aus die Mindestlaufzeit; nur ein gemessener niedriger SoC verkürzt. Das lokale „PV-Auto“ des Heizstabs bleibt zusätzlich wirksam; fehlt der globale Schlüssel, gilt wie bisher „Ein“.
- ELWA (my-PV über Modbus TCP): Status lesen, Zeitgrenze und Sollwert schreiben laufen je Zyklus über eine Verbindung statt mit einer Verbindung je Register; die Zeitgrenze (Register 1004) wird nach Fehlern höchstens einmal je Stunde neu geschrieben und erst vor dem tatsächlichen Geräteaufruf vorgemerkt. Bestätigt die ELWA sie nicht, bleiben Sollwerte erlaubt, die Karte warnt („Gerätetimeout (Register 1004) nicht bestätigt“), und die 0-W-Rücknahme wird nie gesperrt. Eine Geräteablehnung wird von einer Zeitüberschreitung unterschieden. Die installierte pymodbus-Version wird auf Kompatibilität geprüft und erscheint im Status und Diagnosepaket. Die Heizstab-Karte zeigt bei bekanntem Grund den Grund und den nächsten Versuch („ELWA antwortet nicht – nächster Versuch in … s“) statt des Spinners; ein unbestätigtes Timeout erscheint gelb, ein fehlender SoC als „unbekannt“ statt „0 %“. Der Dienst beendet sich auf SIGTERM sauber.
- Gemeinsames Shelly-Relais: Zeigen die Pro3EM-Relaissteuerung des Heizstab-Dienstes und ein Shelly-Kontakt des Energy Managers (SG-Ready oder EVU-Pause) auf dieselbe Adresse und dasselbe Relais, warnen Config-Editor (Konfigurationsprüfung) und Installationszentrale: „Beide Dienste können dasselbe Shelly-Relais schalten. Eine der beiden Zuordnungen sollte entfernt werden.“ Die Warnung ist beratend, die Konfiguration bleibt speicherbar, das Schaltverhalten beider Dienste ist unverändert.

### Statistik und Kosten

- Hausverbrauch der Tagesstatistik aus der Energiebilanz: PV (einschließlich externer PV) + Netzbezug − Einspeisung + Akkuentladung − Akkuladung, abzüglich jedes einzeln gemessenen Verbrauchers genau einmal, unabhängig davon, was der E3DC-Hauszähler enthält. Bisher wurden Verbraucher abgezogen, die der Zähler gar nicht enthielt (auf Anlagen mit Wärmepumpe mehrere kWh je Tag zu wenig). Der stündliche Archivlauf verwendet dieselbe Bilanz. Vergangene Tage ändern sich nicht automatisch; die letzten 30 abgeschlossenen Tage lassen sich mit `python3 -B Installer/sqlite_archiver.py --nachberechnen` (Trockenlauf) bzw. `--anwenden` (mit geprüftem Backup und Rückweg) nachberechnen, siehe `doc/Statistik_Wartung.md`.
- Kostenhistorie je Viertelstunde (experimentell, Standard aus): Der Schalter „Kostenansicht je Viertelstunde“ im Config-Editor unter Tarif & Strompreise schaltet im Verlauf eine Kostenansicht mit festgeschriebenen Preisen frei (Bezug, Einspeisung, DV-Marktpreis). Zeitraum Tag, Woche, Monat oder Jahr mit Kalenderwahl (Start immer heute), aufklappbar bis zur Viertelstunde, feste Zeile „Gesamt seit …“ und CSV-Export. Der Hausverbrauch kommt aus derselben Energiebilanz wie die Tagesstatistik; Akkustrom wird mit dem Mischpreis des Akkuinhalts bewertet, der Startwert aus den letzten 30 Tagen hergeleitet; der Erlös bei Direktvermarktung ist eine gekennzeichnete Näherung. Fehlende Werte bleiben leer mit Grund, nie 0. Nach dem Einschalten ergänzt der Archivlauf fehlende Viertelstunden der letzten 30 Tage einmalig und schonend (höchstens ein Tag oder 60 s je Lauf); bestehende Werte bleiben unverändert. Die Ansicht liest streamend und bleibt auch bei großen Zeiträumen unter der PHP-Speichergrenze. Auf Telefonbreite sind Netzbezug und Einspeiseerlös ausgeblendet. Die Kennung der doppelten Herbststunde erscheint nur an Umstelltagen; künftige Tage werden nicht angezeigt. Details in `doc/Kostenhistorie.md`.
- Hybriddiagramm: Das Hinweisfeld steht oben auf der dem Zeiger abgewandten Seite und wechselt die Seite erst, wenn der Zeiger ihm nahe kommt (mindestens ein Fünftel der Diagrammbreite); es verdeckt die Kurven am Zeiger nicht mehr. Bei Direktvermarktung erscheint der Marktpreis auch für die vergangenen Viertelstunden des Tages; fehlende Werte bleiben Lücke.
- Preisreihe im Diagramm für vergangene Zeiträume: Jeder Punkt trägt den Preis der Viertelstunde, in der er liegt. Bisher mischte die Rundung auf den nächsten Punkt zwei Preisfenster und zeigte an Preiswechseln eine Zwischenstufe. Leistungs- und SoC-Reihen sind unverändert.
- 32-Bit-Systeme: Millisekunden-Zeitstempel werden in PHP 32-Bit-fest geführt. Die SoC-Prognose zeigte dort eine Achse über mehrere Jahre, die Planbindung und Direktvermarktungs-Prüfungen scheiterten, und die Kostenabrechnung ordnete einen Preis ohne Beginn falsch zu. Ungültige Zeitstempel ergeben jetzt leere Werte statt falscher Zahlen.

### Anzeige und Webportal

- Web-PIN: Die Sperrseite lud sich ständig neu, weil der Live-Abruf dort ohne Anmeldung abgewiesen und auf dieselbe Seite umgeleitet wurde. Die Sperrseite startet keinen Live-Abruf mehr, und die Umleitung unterbleibt, wenn das Anmeldeformular bereits angezeigt wird. Nach erfolgreicher Anmeldung geht es auf die ursprünglich angeforderte Seite zurück, sonst zum Dashboard, ausschließlich innerhalb der Anwendung (Positivliste; der bisherige Rücksprung über den Referer ist geschlossen). Bei bestehender Anmeldung oder ohne PIN leitet die Sperrseite zum Dashboard; das mobile Abmelden landet nicht mehr auf einer leeren Seite. Die Seiten Matter und Systemmetriken zeigen mit gesetzter PIN die Sperrseite statt einer abgebrochenen Seite. PIN-Prüfung, Fehlversuchssperre, CSRF-Schutz und Sitzungsdauer sind unverändert.
- „Jetzt“ aus einer Quelle: Der Speicher-Manager veröffentlicht je Zyklus Korridorlage (Unterkante, Oberkante, Lage, Regelbezug) und die tatsächlich wirksame Regelart mit Zeitstempel und Gültigkeit. Karte, Diagramm (Jetzt-Punkt), Mobilansicht, Desktop-Kopfzeile und Shadow lesen genau diesen Wert. Texte: „Korridor 80–100 % · E3DC regelt frei“ nur bei tatsächlich freier Regelung, „Regelziel 80 % (Unterkante)“ und „Kurvenführung“ nur bei echter Kurvenregelung, sonst „Vorab-Entladung“, „Direktvermarktung“, „Manuelle Vorgabe“, „Entladesperre“ oder „Grenze aktiv“; ein Schutzfall geht vor; fehlende Daten ergeben „unbekannt“ bzw. „Kein Regelziel verfügbar“. Die Gültigkeit folgt dem vom Server gelieferten Alter, nicht der Browseruhr; Karte und Statuszeile formatieren gleich; die Mobilansicht zeigt Direktvermarktungs-Halt und Freilauf wieder. Verhaltensänderung: Ein begrenzter Zustand mit Grenzen 0/0 außerhalb von Preis- und Reserve-Halt heißt „Grenze aktiv“ statt „Halt“.
- Regelruhe-Diagnose: In Docker ist „neuester Lauf“ vorgewählt; der Fehlertext bei fehlendem systemd nennt den nächsten Schritt. Die Analyse läuft per POST mit CSRF-Schutz; ein GET schreibt nichts. Das Owner/State-Fenster bleibt bei der Auswahl 600 s sichtbar. Ein Diagnose-ZIP darf höchstens 30 MB groß sein. Die Dokumentation hat einen Bedienungsabschnitt mit den tatsächlichen Quellpfaden.
- Oberflächentexte ohne Du-Form (Sperrseite, Fahrzeugdialoge, Wärmepumpen- und Wallbox-Seite, Reparatur der Wallbox-Historie, Docker-Hinweis, Rechte-Reparatur, Rollback- und Backup-Texte der Konsole).

### Dokumentation

- Neu: `doc/Kostenhistorie.md` (experimentelle Kostenhistorie, Wartungsbefehle) und `doc/Statistik_Wartung.md` (Tagesstatistik nachberechnen).
- `doc/Quickstart.md` ohne die alten Zwischenstände einzelner Versionen; Änderungen stehen in Release Notes und Changelog. Hinweis ergänzt, dass der Wallbox-Dienst nur mit „Wallbox-Regelung aktiv“ läuft; der Block „Erweiterungen & Smart Home“ nennt die Konsolenpunkte 42 bis 49.
- `doc/Speicher_Ladesteuerung_Ablauf.md`: Der Altblock mit Release-Hinweisen ist auf Stand, Dateien und Dienste gekürzt; die nur dort beschriebenen Verfahren stehen jetzt unter „4. Verbraucherbudget“; die Freigabe unterhalb der Korridor-Untergrenze ist beschrieben.
- `doc/Installationszentrale.md`: Abschnitte „Einrichtung nach dem Speichern im Config-Editor“ (Einrichtungsplan), „Service-Katalog und Pflichtdienste“ (sieben Pflichtdienste), „Rechte und Systemreparatur“ (drei Stufen), „Zugriffsschutz“, Wärmepumpen- und Heizungsmodule einschließlich Dimplex und Heizstab, Modul-Launcher und Backup-Ablageort, Diagnose-ZIP. `doc/Backup.md` nennt alle vier gesicherten Starter. `doc/Mobile_Dashboard.md` nennt alle gesperrten Seiten. `doc/Smart_Home_Mqtt_Websockets.md` beschreibt die regelmäßigen HTTP-Abfragen und den WebSocket-Dienst ehrlich. `doc/Shelly_3EM_WP_Anleitung.md` beschreibt Warnung bei gemeinsamem Relais, Startbesitz, Mindestlaufzeit und SoC-Ausnahme und verweist für die Unit auf Installationszentrale bzw. Konsole.
- Hilfeseite, `doc/Native_Wallbox.md`, `doc/Lademanagement_Dokumentation.md` und `doc/Boersenpreis_Optimierung.md` sind gegen den Code geprüft und bereinigt (Wallbox-Modi, Schalter „Native Python-Regelung aktivieren“, Wurzelzähler, Morgen-Boost als Altfunktion, Preis-Mindestmarge statt „Preis-Reserve“, Negativpreis-Boost erst unter 0 ct/kWh, `storage_plan.json` als Diagnosedatei). `doc/Luxtronik.md` beschreibt die Dateistruktur (Live-Dienst, gemeinsame Wärmepumpen-Module, RAM-Disk-Dateien).
- Aktualisiert zu den Änderungen dieser Version: `doc/V4_Konfiguration_und_Regelung.md` (Regelungsphilosophie, Regelart-Bezeichnungen, Leistungsgrenzen, Bereitschaft), `doc/Ladekurve_Berechnung.md` („Abendziel bei PV + Akku“, Planer), `doc/Stiebel_Eltron_ISG.md`, `doc/Pre_Dump.md`, `doc/Fahrzeug_Integration.md`, `doc/PV_Prognose_Berechnung.md`, `doc/Venv.md`, `doc/Installer.md`.

## [5.5.3c] – 2026-10-09

### Installation

- Energy Manager (Wärmepumpe, SG-Ready, Heizstab): Die Einrichtung verwarf den Python-Interpreter des Programm-venv, weil er eine Verknüpfung ist, und brach mit „Pflichtpfad ist nicht eindeutig systemd-tauglich“ ab. In einem normalen venv ist der Interpreter immer eine Verknüpfung; deren Kette prüft die venv-Bindung bereits (Eigentümer, Schreibrechte, Ausführbarkeit, venv-Prefix). Die Einrichtung akzeptiert den Interpreter jetzt; die Skriptpfade der Dienste bleiben ohne Verknüpfung. Betroffen waren Neueinrichtungen; laufende Installationen nicht.

## [5.5.3b] – 2026-10-09

### Installation

- Neuinstallation auf Bare Metal: Die Einrichtung von Web-Wrapper und sudoers verlangte seit 5.4.5 einen bereits installierten Stable-Updater; eine Neuinstallation brach deshalb in Schritt 1 ab. Bei einer Neuinstallation werden Wrapper und sudoers jetzt einmalig aus dem geklonten Stand eingerichtet, gebunden an dessen Git-Commit und nur, solange keine dieser Dateien und keine E3DC-eigene sudoers-Zeile existiert. Sind sie bereits byte-gleich vorhanden, bleibt alles unverändert; sonst gilt weiter die Prüfung über den Stable-Updater.
- Debian 13 (Raspberry Pi OS Trixie) setzt für normale Benutzer umask 0002. Vor Schritt 1 verlieren die von Git geführten Programmdateien das Gruppen- und Fremdschreibrecht; Befehle als Installationsbenutzer (venv, Python-Pakete) laufen mit umask 022, ein zu offenes venv wird bereinigt. Rechte werden dabei nur entzogen, nie erweitert.
- systemd 252 (Debian 12): Meldet `systemctl is-enabled` einen nicht vorhandenen Dienst nur als „Failed to get unit file state … No such file or directory“, gilt er als nicht vorhanden; vorher brach die Watchdog-Einrichtung auf Bookworm ab.
- systemd 257: Fehlt bei einem nicht vorhandenen Dienst nur `ExecStart`, gilt das wie früher als leer. Ein noch nicht geladener Dienst darf ausschließlich den byte-genau geprüften RAM-Disk-Drop-in besitzen. Die Watchdog-Einrichtung akzeptiert vor der Installation ihres Guard-Skripts genau den Befund „Command … is not executable“ für dieses Skript; die vollständige Prüfung folgt nach der Installation.
- Webportal: Die Laufzeitschutzprobe akzeptiert HTTP 404 für die Ordner `data`, `logs`, `ramdisk`, `tmp` und `history_backups` nur, solange der Ordner nicht existiert.
- Erneuter Installationslauf: Ein in den Installer-Metadaten gespeichertes, aber noch nicht angelegtes venv gilt als „noch kein venv“ statt als Fehler.

## [5.5.3a] – 2026-10-05

### Docker

- Nach einem Neustart desselben Containers (Neustart des Rechners, `docker compose restart` oder `docker compose up -d` auf einen bestehenden Container) blieben die EMS-Dienste gestoppt, sobald die Wärmepumpen-Steuerung ihren Zustand im privaten Steuerordner abgelegt hatte (`private_store_unknown_entry`). Die Startprüfung kennt jetzt die drei Zustandsdateien der Wärmepumpen-Steuerung samt ihrer temporären Dateien und erlaubt für sie bis 1 MiB. Unbekannte Einträge sperren weiterhin; die Meldung nennt jetzt Art des Speichers und Dateinamen. Beim Rückweg zum Root-Betrieb bleiben die Wärmepumpen-Zustände im Laufzeitordner.

## [5.5.3] – 2026-10-04

### Wallbox

- In `PV-Kurve ruhig` gilt unter dem Kurvenkorridor ein Wolken-Kontingent (automatisch 0,5 % der Speicherkapazität, mindestens 50 Wh, oder Handwert). Am Kontingentende folgt im selben Zyklus einmalig Weiterladen aus PV, ein getragener 1p-Abstieg oder Stop; der Speicher stützt bis zur Bestätigung höchstens 30 s. Bei ausdrücklich erlaubter Stützung zählt das Kontingent nicht.
- Nach einem Kaskadenabstieg von 3p auf 1p startet die openWB Pro mit dem konfigurierten Mindeststrom statt fest mit 6 A. Ein nicht begonnener Abstieg verfällt nach 30 s ohne fortbestehendes Netz- oder Akkudefizit, die Phasenreservierung wird freigegeben.
- Stammt der externe Hausverbrauchsanteil aus einem Altwert oder ersatzweise aus einer Statusdatei, startet keine externe Wallbox und erhöht weder Ladestrom noch Phasenzahl. Stromabsenkungen, Phasenabstiege und Schutzabschaltungen bleiben sofort wirksam.

### Speicher

- Batterie-Vitals nutzt den BMS-Wert `BAT_ASOC` als gekennzeichnete SoH-Näherung je Schrank, wenn Modul-SoH-Werte fehlen. System-SoH und Verschleißprognose werden als Näherung ausgewiesen; der Monatsverlauf speichert Schrankwert, Qualität und Quelle.
- Verbraucherleistungen zählen in Budget und Bilanz genau einmal. In gemischten Installationen mit E3/DC- und externen Wallboxen wird nur der im Hausverbrauch enthaltene externe Anteil herausgerechnet; fehlende Messwerte erzeugen keinen zusätzlichen Abzug.
- Im aktiven Tariffenster-Auftrag kann der Speicher seine Entladung für die gemessene Wärmepumpenleistung begrenzen (Tarif-Halt). Eine aktive Lastspitzenkappung (`peak_shaving_enable`) hat Vorrang: Sie kappt Viertelstundenspitzen mit dem Akku auch während eines Boosts und sperrt den Tarifstart nicht.

### Wärmepumpe

- Tariffenster-Heizen (experimentell, Standard Aus): `heat_tariff_shift_mode` (`off`, `shadow`, `active`) verschiebt bei Octopus Heat belegte Wärmebedarfe in günstige Zeitfenster (`heat_tariff_shift_windows`). Im Schattenbetrieb entsteht nur eine Diagnoseauswertung ohne Steuerbefehl.
- `heat_price_boost_scope` (Warmwasser, Heizung oder beides) gilt einheitlich für Tarif- und Negativpreis-Boost. `heat_grid_boost_max_outdoor_c` (Standard 10 °C, leer = ohne Grenze) begrenzt Heizungs-Boosts mit 1 K Hysterese; der Negativpreis-Boost nutzt keine Zeitfenster mehr.
- Im Luxtronik-Messwertbetrieb reserviert der PV-Boost keine feste Leistung oder Energie. Ein gehaltener Boost darf bei Speicher-Kurvenbedarf weiterlaufen, wenn die Restprognose Akkuziel und Wärme deckt.
- Die Warmwasser-Grundstellung folgt dem Timerfenster auch während E3DC-Datenlücken, sofern eine frische Rücklesung der Wärmepumpe vorliegt. Ein an der Wärmepumpe aktivierter Ferien- oder Frostschutzmodus sperrt neue Boosts und setzt laufende Warmwasser-Boosts auf das Ziel vor dem Boost zurück.
- `ww_circ_boost = 1` schaltet die Zirkulationspumpe beim Boost nur während bestätigter Warmwasserbereitung mit laufendem Verdichter ein.
- Fehlt eine eigene Leistungsmessung der Wärmepumpe, steckt deren Verbrauch im gemessenen Hausverbrauch; es wird kein Altwert zusätzlich abgezogen. Ohne Leistungsmessung startet kein neuer Boost.
- Stiebel ISG mit SG-Ready-Schreiben: Die Startfreigabe lief bisher ab, bevor der Energy Manager schreiben konnte, und blieb danach gesperrt. Speicher- und Energy Manager verwenden jetzt dieselbe Startsemantik mit mindestens 150 s (bzw. `pv_boost_delay` plus 120 s). Nach einer abgelaufenen Freigabe wird für alle Typen wieder entsperrt; die Leerlaufgrenze folgt `stiebel_isg_standby_w`.
- `grid_start_limit` vergleicht den Betrag mit dem freien Verbraucherbudget nach der Akkuladung. Liegt er unter der Mindestleistung der Wärmepumpe von 1500 W, warnt die Konfigurationsprüfung.

### Prognose und Statistik

- Die E3/DC-Tageshistorie wird in lokaler Gerätezeit (`Europe/Berlin`) angefragt und mit echten UTC-Zeitstempeln gespeichert. Bisher lagen die Viertelstunden um eine bzw. zwei Stunden zu spät. Bei eingeschalteter Prognosediagnose werden ältere Tage unter der neuen Quellenrevision automatisch nachgelesen; alte Messzeilen bleiben unverändert.
- Ein Plausibilitätswächter meldet Tage mit mehr als drei Viertelstunden über 50 Wh bei einer Sonnenhöhe unter −1°.
- Die Tagesbilanz für Haus, Netz und Akku umfasst jetzt den lokalen Kalendertag; bisher lief sie in der Sommerzeit von 22 bis 22 Uhr. Tageswerte ab dem Update können deshalb von früheren abweichen. An Umstellungstagen werden die Geräte-Tageswerte nicht verwendet, und die stündliche Archivreparatur setzt fehlende Zählerwerte nicht mehr auf 0.

### Webportal

- Die Wärmepumpen-Vorschau zeigt die Pumpensignale HUP, BUP, BOSUP, ZIP, EVU und den Durchfluss. `wp_heating_circuit_pump` (Standard `hup`) wählt das Heizkreispumpensignal. Doppelte Ausgangsnamen bleiben getrennt: `ZUP` und `Ventil.-BOSUP` enthalten Ein/Aus, `… %` den Prozentwert.
- Der Config-Editor hat Hover-Texte für alle Felder; die Empfehlung für die Web-PIN ist wieder enthalten.

### Diagnose

- `heat_tariff_diagnostics.php` stellt einen lesenden Tagesexport für das Tariffenster-Heizen bereit, mit Entscheidungen, Sperrgründen, Prognosen und Restbudgets ohne Identifikationsmerkmale.
- Konfigurationsausgaben und Protokolle maskieren Passwörter, Tokens, Anmeldenamen und Fahrgestellnummern.

### Update

- Der Docker-Host-Helfer ergänzt fehlende Watchtower-Einträge (`E3DC_WATCHTOWER_API_URL`, `E3DC_WATCHTOWER_API_TOKEN`) im E3DC-Dienst, wenn ein lokaler Watchtower mit HTTP-API und Token in `.env` vorliegt. Ein laufender Watchtower, der denselben Container ersetzen kann, muss vor dem Helferaufruf gestoppt werden.
- Der Docker-Rückfall stellt gesicherte Container-Sicherheitsoptionen (`security_opt`) nur bei tatsächlicher Abweichung und nur in der maßgeblichen Compose-Datei wieder her.

## [5.5.2] – 2026-09-30

### Wallbox

- Ein gemeinsamer Strombeschluss je Regelzyklus und Ladepunkt gilt jetzt auch für schnelle Netzbegrenzung, Keepalive und Startwiederholung. Ein fälliger Grid-Wächter reserviert seine Obergrenze vor der normalen Regelung; er senkt ausschließlich gemessen ladende Wallboxen mit einem Angebot über 6 A auf 6 A, erhöht keinen Strom und startet keine Ladung.
- openWB Pro: Wiederanlauf nach einem Phasenwechsel und Start-Weckimpuls greifen wieder über den gemeinsamen Befehlsweg. Der neue Schlüssel `wb<n>_openwb_pro_unplug_offer` bestimmt je Ladepunkt das einmalige Angebot nach erkanntem Abstecken: `safe` (Standard, auch bei ungültigem Wert) setzt 0 A; `fast_start` setzt 6 A für einen schnelleren Start beim nächsten Anstecken. Danach übernimmt die normale Regelung; Nutzer-`Aus` bleibt maßgeblich.
- Die Defizitkaskade führt einen erforderlichen Phasenabstieg auch im Startfenster vollständig aus. Ob der Speicher das Startfenster stützen kann, ergibt sich aus seiner wirksamen Entladereichweite, Hausverbrauch und PV-Leistung; unbekannte Speicherdaten geben keine Stützung frei.
- `wb_grid_import_settle_s` (Standard 10 s, 0 = aus, höchstens 30 s) gibt dem Speicher nach neuem Netzbezug und einer Stromanhebung Zeit zum Ausgleichen. Das gilt nur innerhalb seiner belegten Reichweite; Hausanschlussgrenzen, Nutzer-`Aus`, Notstromreserve und fehlende Stützungsfreigabe wirken sofort.
- Bei einzelnen ungültigen Liveproben bleibt der zuletzt ausgeführte Strom höchstens 10 s nach der letzten gültigen Probe stehen, je Ladepunkt insgesamt höchstens 10 s in 60 s und nur mit geeignetem vorherigem Messbeleg. Es gibt dabei keine Anhebung; harte Schutzgrenzen wirken sofort.
- In `PV + Akku bis Untergrenze` und `Sofort bis Preislimit` ohne Preis-/Netzfenster verwendet die Haltezone an `wbminsoc` den veröffentlichten PV-Rahmen des Speicherreglers. Unter der Untergrenze entsteht daraus keine neue Akkustützung. Die Abrundung auf zulässige Stromstufen berücksichtigt kleine numerische Abweichungen.
- Die Steckeranzeige leitet eine Verriegelung nur noch aus einem tatsächlich gemeldeten Verriegelungsbit ab; ein gestecktes Kabel allein zeigt kein geschlossenes Schloss.

### Fahrzeug-SoC

- Die Hochrechnung läuft innerhalb derselben bestätigten Stecksession auch mit älterem Cloudanker weiter. Bis 20 Prozentpunkte über dem bestätigten Fahrzeugwert darf sie regeln; darüber bleibt sie als „geschätzt, unbestätigt“ reine Anzeige. Eine fehlende Bestätigung durch den Wallbox-Dienst nach fünf Minuten sperrt die Regelwirkung ebenfalls.
- Neuere Cloudwerte werden am Messzeitpunkt verankert und gegen die seitdem geladene Energie geprüft. Widersprüchliche Korrekturen sperren die Schätzung der Stecksession. Eine nicht ausreichend eingrenzbare Lücke im Zählerverlauf bleibt reine Anzeige (`soc_anchor_history_incomplete`), statt ein Ladeziel freizugeben.

### Speicher

- Die Stützungsfreigabe der Wallbox (`battery_support_authorized`, `battery_support_reason`) steht bei einer ausdrücklichen Entscheidung im selben Zyklus im veröffentlichten Wallbox-Rahmen. Haus- und Wallboxverbrauch werden anhand zeitlich zusammengehöriger Messungen abgeglichen, damit einzelne verzögerte Messwerte kein doppeltes Budget erzeugen.
- Die PV-only-Entladebegrenzung erhält eine Zustandsverriegelung mit 500-W-Einschaltgrenze und einem bestätigten Leerlauf aller gesteckten Ladepunkte unter 300 W über 45 s zum Lösen. Ein Totband von 200 W beruhigt die Nachführung; harte Begrenzungen wirken sofort, ungültige Messwerte belegen keinen Leerlauf.
- Eine Wärmepumpen-PV-Freigabe lässt den bestehenden Speicherausgang unverändert. Sie erzeugt keinen eigenen `IDLE`-/`DISCH`-Befehl und keine zusätzliche Entladegrenze.
- Die Vitals-Seite zeigt einen monatlichen Batterie-Vitalverlauf mit SoH, Zyklen, Kapazität, Temperaturen und Zellspannungsspreizung. Bei vollständiger Tageshistorie kommt die Lade-/Entladeenergie des Vormonats hinzu. Die Aufzeichnung unter `data/battery_vitals_history.json` ist rein diagnostisch, auf 240 Monatsstände begrenzt und hat keine Regelwirkung; fehlende Werte bleiben `null` mit Qualitätsgrund.

### Wärmepumpe

- Im Messwertbetrieb beendet ein Verdichter, der wegen der Anlagenhysterese noch nicht startet, den PV-Boost nicht mehr über die allgemeine Nachfrageprüfung. Ein gesetzter Sollwert gilt weiterhin nicht als Nachweis eines Verdichterlaufs.
- Der Luxtronik-Warmwasser-Komforttimer stellt die Grundstellung ohne positive Boost-Haltezeit ein. Am SG-Ready-Ausgang läuft eine Timer-Nachfrage weiterhin über den zentralen Startweg mit Budget, Signalhalt und Wiedereinschaltsperre.
- Kurze E3DC-Datenlücken brechen laufende Aufträge nicht sofort ab: automatische PV-, Preis- und Pre-Dump-Aufträge werden bis zu 45 s, Nutzeraufträge und der Warmwasser-Timer bis zu 300 s überbrückt. Währenddessen startet kein neuer Auftrag und kein Sollwert steigt. Unbekannte Lückendauer und unabhängige Schutzgründe erlauben keine verlängerte Freigabe.
- Die Wiedereinschaltsperre `wp_restart_block_min` (Standard 20 min) zählt ab gemessenem Verdichterstillstand; die zusätzliche Sperre nach einer Rücknahme bleibt bestehen, maßgeblich ist das spätere Ende. Ohne messbaren Stillstand verwendet die Regelung die vorhandenen Rücknahme- und Stillstandsbelege konservativ.
- `manual_boost_min_soc` (Standard 25 %) ist die Startschwelle für den manuellen Boost. Ein späteres Unterschreiten beendet ihn regulär nach Mindestlaufzeit und Signalhalt, nicht sofort; die unabhängige Sicherheitsabschaltung unter `min_soc` minus 5 Prozentpunkten bleibt wirksam. iDM, Dimplex und SG Ready folgen denselben Regeln für Datenlücken und manuellen Boost.
- Stiebel ISG kann mit `stiebel_isg_sg_ready_write = 1` experimentell SG-Ready-Eingang 1 schreiben (Standard `0`, aus). Der Ausgang folgt der zentralen Entscheidung, schreibt bei Zustandswechseln und liest zurück. Ein konfigurierter Shelly-SG-/EVU-Kontakt hat Vorrang. Voraussetzungen, Grenzen bei Verbindungsverlust und Testanleitung stehen in der [Stiebel-Dokumentation](doc/Stiebel_Eltron_ISG.md).
- Shelly-SG-Relais an Stiebel werden anhand ihres tatsächlichen Relaiszustands bewertet; eigener Heizbetrieb der Wärmepumpe gilt nicht als fremder SG-Befehl. Wiederholtes fremdes Einschalten wird diagnostiziert und nicht fortlaufend überschrieben.
- „Warmwasser sofort“ benötigt an SG-Kontakten und iDM keinen PV-Überschuss und keine positive Budgethöhe, aber weiterhin ein frisches Speicher-Budget und die bestehenden Start- und Schutzfreigaben. Nutzer-`Aus` räumt zugehörige Anforderungsmerker auf; unterbrochene Befehle zeigen ihren Haltegrund.
- Warmwasser-Befehle außerhalb von „Warmwasser sofort“ brechen bei Nicht-Luxtronik-Wärmepumpen (iDM, Dimplex, Shelly-SG) den Regelzyklus nicht mehr wegen einer unbelegten internen Variable ab.

### Webportal

- Neue experimentelle Wärmepumpenansicht mit Anlagenbild aus Messwerten, Mobilansicht und gemerkter Ansicht. `wp_page_preview_enable = 1` schaltet sie frei (Standard `0`, aus); die Bedienaktionen bleiben dieselben. `wp_buffer_sensor` (Standard `none`) wählt optional einen Pufferfühler ausschließlich für die Anzeige. Die [Ansichten-Dokumentation](doc/Frontend_Ansichten.md) enthält eine kurze Testanleitung.
- Der Zwischenspeicher der Hausanzeige ist für die HA-Synchronisierung lesbar.

### Diagnose

- Der Live-Dienst schreibt den E3DC-Anmeldenamen nicht mehr ins Log; Host und Port bleiben sichtbar. Auch die Duplikatbereinigung und die Migration alter Luxtronik-Konfigurationen maskieren Anmeldenamen. Die RSCP-Diagnose blendet Authentifizierungsdaten und den Schlüssel aus.
- `luxtronik.json` enthält den Haltegrund je Wärmepumpenkanal, Haltegrund und Haltentscheidung des PV-Boosts (`heatpump_pv_hold_reason`, `heatpump_pv_hold_decision`) sowie die zuletzt angenommene Rücknahme des Boost-Signals (`heatpump_pv_last_signal_release`).
- Das Speicherprotokoll zählt jeden gesendeten `POWER_SETTINGS`-SET und fasst wiederholte Ausgaben zusammen. Eine Sammelzeile erscheint spätestens nach 60 s; Wechsel in oder aus „Entladen 0 W“ bleiben einzeln sichtbar, andere Grenzklassenwechsel erhalten höchstens alle 10 s eine eigene Zeile.

### Update

- Die Gesundheitsprüfung des Containers wertet einen normalen Zustandswechsel laufender Prozesse nicht mehr als Fehler. Auf langsamen Systemen brach das Update über den Host-Helfer dadurch bisher gelegentlich ab.
- Die Rechte-Reparatur überspringt zwischenzeitlich verschwundene oder ersetzte Laufzeitdateien, statt deswegen die gesamte Reparatur abzubrechen.
- Aufbewahrte Belege früherer abgebrochener Updates werden verständlich gemeldet.
- Installierte Dienste aus dem Dienstkatalog werden beim Update an das aktive venv gebunden. Ein Hinweis zum manuellen Löschen eines alten venv erscheint erst, wenn keine Dienstdefinition mehr darauf verweist.

## [5.5.1] – 2026-09-28

### Anzeige

- Bei der Wärmequelle „Automatisch“ zeigt E3DC-Control COP und Arbeitszahl ohne Effizienzfarbe an.

### Wallbox

- Hochschaltung 1p→3p an der openWB Pro und am E3DC-Direktvertrag: Der Speicherregler reserviert jetzt die bisher laufende Leistung beziehungsweise den Wiederanlauf mit 6 A je Phase, nicht mehr den bisherigen einphasigen Strom auf drei Phasen umgerechnet. Ein Auftrag ohne Geräteausgang bricht nach 90 s ohne ausreichende Freigabe, 90 s nach einer ungenutzten Freigabe oder wenn die Regelung die Hochschaltung zwei Zyklen lang nicht mehr anfordert. Danach folgt der nächste Versuch frühestens nach `wb_phase_retry_block_s` (Standard 900 s); Vorlauf, Export-Wh-Konto und das 10-min-Fenster werden neu verdient. Nach dem Wechsel begrenzt die Regelung jeden Strom auf die freigegebene Reservierung, bis der Wiederanlauf unter Last bestätigt ist (mindestens drei Messungen über 500 W, stabil über 10 s); bis zum Ende der Reservierung bleibt die Umrechnung dreiphasig, ein zwei- oder einphasig ladendes Fahrzeug erreicht in dieser Zeit deshalb höchstens etwa zwei Drittel beziehungsweise ein Drittel des Budgets. Bei mehreren Wallboxen bleibt die Stromzuteilung zum Schutz des Hausanschlusses weiterhin dreiphasig. Diese Grenzen sind bekannte Einschränkungen, kein Regelungsziel.
- Neues experimentelles 10-min-Fenster 1p→3p (`wb_phase_up_window_enable`, Standard aus, nur mit eingeschalteter Energie-Phasenpolitik): Trägt der verfügbare Überschuss im 10-Minuten-Mittel das 3p-Minimum plus 15 % ohne Einbruch in den letzten 2 Minuten, schaltet eine laufende einphasige Ladung ohne Vorlauf, Export-Wh-Konto und die Bedingung „eine Phase ausgereizt“ auf drei Phasen; eine neue Ladung mit dreiphasigem Fahrzeugprofil startet dann direkt dreiphasig. Sperre nach jedem Wechsel, Netzbezugssperre, einphasige Fahrzeuge und die Freigabe durch den Speicherregler gelten unverändert.
- `PV + Akku bis Untergrenze`, `Sofort bis Preislimit` und `Akku bis Abfahrt`: Bei offenem wbminSoC-Tor stützt der Speicher die Wallbox jetzt unabhängig von der Kurvenlage (Grund `wbminsoc_floor_open`) und lädt dabei weiter nach der Ladekurve mit `iFc` als Laderahmen; unterhalb von `wbminsoc` verhalten sich diese Modi wie `PV-Kurve ruhig`.
- Fehlende, ungültige oder veraltete Wallbox-Messwerte liefern jetzt `null` statt einer echten Nullmessung `0` (`wb`/`wb2`, `wb_observation`/`wb2_observation` mit `valid`, `reason`, `sample_ts`, `age_s`, `missing_fields`). Dashboard und Wallbox-Seite zeigen dafür „–“ bzw. „unbekannt“ statt 0 W und kennzeichnen eine von der Box nur gemeldete statt gemessene Phasenzahl als „(gemeldet)“.
- Die Haltezeit nach einem Schützwechsel gilt jetzt einheitlich für jeden Wallbox-Typ, auch am E3DC-Direktvertrag; das experimentelle 10-min-Fenster beginnt in dieser Sperre ebenfalls neu.

### Speicher

- Börsenpreis-Optimierung: Hält die Preisregelung vorhandene Akkuenergie für spätere teure Stunden zurück („Speicher halten“), sperrt sie nur noch die Entladung. Das Laden aus PV-Überschuss bleibt im Rahmen der Ladekurve frei; bisher wurde während des Haltens auch das PV-Laden gesperrt und der Überschuss eingespeist.
- Wärmepumpen-Brücke: Führt ein Schutzwächter den Speicher gerade im Automatikbetrieb, überschreibt die Übersetzung einer Wärmepumpen-Freigabe diesen Zustand nicht mehr mit einer eigenen Speichervorgabe.
- Neuer Grundsatz „Eine Stellgröße je Regelkreis“: Der Laderahmen (`iFc`) ist die obere Stellgröße der Speicherladung, die Entladegrenze legt nur fest, wen der Speicher versorgen darf, und Verbraucher regeln ausschließlich am verbleibenden PV-Budget. In `PV + Akku bis Untergrenze` bleibt der Laderahmen dabei aktiv, statt den Speicher in den freien Automatikbetrieb zu schalten.
- Flash-Schreibschutz erweitert: E3DC-Control schreibt den AUTO-Laderahmen (`EMS_REQ_SET_POWER_SETTINGS`) nur bei echter Änderung und bestätigt ihn per Rücklesen. Änderungen außerhalb der Schutzpfade erfolgen höchstens alle 30 s. An der geprüften Anlage galt nach dem E3DC-Neustart wieder die Grundeinstellung.
- Backup-Prüfung gehärtet: Die Manifest-Liste der Backup-Kodierungen muss jetzt genau zu den tatsächlich verwendeten Kodierungen der Dateieinträge passen (keine Doppelnennung, keine zusätzliche oder fehlende Kodierung), sonst gilt das Backup als ungültig.

### Wärmepumpe (Luxtronik)

- Ausschalten und Grundzustand: „Automatik darf steuern“ aus nimmt einen laufenden PV-Boost jetzt geordnet zurück – Heizung über SHI-Modus 0, Warmwasser über einen Reset auf die konfigurierte Untergrenze `ww_eco`. Weicht die Rückmeldung ab, wird die Rücknahme bis zu dreimal im 60-Sekunden-Abstand gesendet; bleibt der Grundzustand unbestätigt, erscheint auf der Wärmepumpenseite ein Alarm, der zusätzlich per Push gemeldet wird.
- Die Wiedereinschaltsperre (`wp_restart_block_min`) gilt jetzt auch nach der schutzbedingten Rücknahme eines bereits ausgespielten PV-Auftrags, dann mindestens 10 Minuten, auch bei einem eingestellten Wert von 0. Nach zwei Entzügen aus demselben Geräteschutzgrund bleibt der PV-Boost bis zum nächsten Tag gesperrt.
- Ein bei Storage bereits bestätigter Abschluss desselben Auftrags wird nach einem Neustart auch dann übernommen, wenn der SHI-Kanal inzwischen einer anderen Steuerung gehört oder die gesicherte Rückmeldung den Entzug nicht mehr enthält. Ein einmal bestätigter Entzug bleibt für denselben Auftrag bestätigt, auch wenn danach eine andere Steuerung (Preis-Boost, Pre-Dump, Preis-Pause) den Kanal wieder auf den externen Sollwert setzt.
- Der SHI-Status wird nur noch aus den belegten Registerbereichen gelesen. Das bisherige Blocklesen über einen Bereich, den manche Regler mit einem Modbus-Fehler (Exception 2) beantworten, entfällt.
- Nur der Energy Manager schreibt die SHI-Register, über genau einen Treiber und eine serialisierte TCP-Sitzung; andere Dienste und die Weboberfläche übergeben eigene Befehle als Auftrag an den Energy Manager.
- Neuer experimenteller Netzboost (`price_boost_enable`, Konfigurationseditor „Experimentellen Netzboost aktivieren“, Standard aus): Schaltet den vorhandenen Negativpreis-Boost für die Luxtronik frei. Bisher blieb diese Auswahl fail-closed und wirkungslos (reine Candidate/Shadow-Diagnose); jetzt kann die Wärmepumpe bei einem echten Negativpreisfenster, Wärmebedarf und einer aktuellen Zusage der Speicherregelung tatsächlich boosten. Günstige, aber positive Preisfenster lösen weiterhin keinen Boost aus.

### Webportal

- Die Kennzeichnung prognosebasierter Abschnitte der Ladekurve verwendet einen sauber definierten lokalen Tagesbeginn; die bisherige PHP-Warnung beim Laden der Live-Daten entfällt.

### Installationszentrale und Diagnose

- Das Diagnosepaket pseudonymisiert jetzt IP-Adressen, Hostname, MQTT-Topics, Fahrzeugnamen sowie Seriennummern von Speicher, Wallbox und Zähler, MAC-Adressen, RFID-Tags, Fahrzeug-IDs und FIN, Klimageräte-IDs und Anlagen-IDs von Tarif- und Prognosediensten; Kontonamen von Geräte- und Dienstkonten sowie Fahrzeugpositionen werden maskiert. Gleiche Kennungen erhalten in allen Paketen einer Anlage dasselbe Pseudonym, damit sich Pakete vergleichen lassen; der dafür nötige Schlüssel liegt ausschließlich lokal auf der Anlage und wird nie mitgeliefert. Modellbezeichnungen, Firmwarestände, Dienstnamen und Messwerte bleiben wie bisher enthalten.
- Der Konfigurations-Download „Einstellungen ohne Zugangsdaten“ maskiert jetzt zusätzlich Standort- und RSCP-Zugangsdaten; er enthält weiterhin IP-Adressen und Gerätekennungen und ist deshalb nicht zum Teilen gedacht.

### High Availability

- Die Dokumentation stellt jetzt klar, dass Rolle und Partner eines HA-Knotens ausschließlich über den Installer eingerichtet werden (`e3dc-setup`, Hauptmenü „7) Expertenmenü“ → „49) High Availability (Cluster)“); das Rollenfeld im Config-Editor ändert nur die Konfiguration, nicht die im System hinterlegte Rolle. Import und Rollback behalten Rolle, Partner und Gerätenamen eines Knotens bei. Eine neue Tabelle in der [HA-Dokumentation](doc/High_Availability_Dokumentation.md) beschreibt den sicheren Weg für Ersatzhardware, einen ausgefallenen Partner sowie einen fehlenden oder beschädigten Rollenanker.

### API

- Der API-Schlüssel kann jetzt gleichwertig per `X-API-PIN` oder `Authorization: Bearer` gesendet werden; bisher wurde `Authorization: Bearer` mit HTTP `403` abgewiesen. Beide Wege teilen sich Prüfung und Sperre nach Fehlversuchen. Sendet ein Client beide Header, gilt der Wert aus `Authorization: Bearer`. Ein vorgeschalteter Proxy oder Anmeldedienst, der einen eigenen `Authorization: Bearer`-Header durchreicht, löst dadurch bei jeder Anfrage einen Fehlversuch aus und kann die eigene Adresse sperren; der Proxy sollte diesen Header deshalb nicht weiterreichen.

### Update

- Vor dem Vollbackup und erneut unmittelbar vor dem Dienststopp prüft der Updater den freien Platz in `/run`. Sind dort weniger als 16 MB frei, bricht das Update mit `E3DC-UPD-RUN-SPACE-001` ab, bevor Dienste gestoppt oder Dateien ersetzt werden, statt erst nach dem Dienststopp an einem fehlschlagenden `systemctl daemon-reload` zu scheitern; knapp über der Reserve erscheint nur eine Warnung. npm-Abhängigkeiten optionaler Module wie der Matter-Bridge werden jetzt auf der Festplatte vorbereitet, nicht im heruntergeladenen Release unter `/run`. Ein fehlgeschlagenes `systemctl daemon-reload` wird einmal automatisch wiederholt.
- Ein vor dem Update aktiver `piguard`-Watchdog, der noch ein anderes venv nutzt, wird nach dem bestätigten Start des Updates automatisch an das neue aktive venv gebunden; scheitert die Neubindung, rollt der Installer auf den vorherigen Watchdog-Zustand zurück und meldet eine Warnung, ohne die neue Version zurückzunehmen.

## [5.5.0a] – 2026-09-25

### Sicherheit

- Web-PIN: Die Sperre nach Fehlversuchen (5 falsche Versuche, danach 10 Minuten Sperre) gilt jetzt auch für den API-Zugriff per Header (`X-API-PIN`). Bisher ließ sich die PIN über diesen Header ohne Sperre durchprobieren. Während einer Sperre wird auch die richtige PIN abgewiesen; eine erfolgreiche Anmeldung setzt den Zähler zurück.
- Der Sperrschlüssel hängt nur noch von der Client-Adresse ab (IPv4-Adresse bzw. IPv6-/64-Netz). Ein wechselnder User-Agent umgeht die Sperre nicht mehr. Ein Widget mit veralteter PIN sperrt deshalb auch die Browser-Anmeldung vom selben Gerät bzw. Netz.
- `CF-Connecting-IP` wird nur bei Verbindungen von `127.0.0.1` bzw. `::1` ausgewertet, also bei einem lokal angebundenen Tunnel; bei allen anderen Verbindungen wird der Header ignoriert. Andere Weiterleitungs-Header wie `X-Forwarded-For` werden nicht ausgewertet.
- Parallele Anfragen können die Sperre nicht mehr überholen; Fehlversuche werden auch unter Last vollständig gezählt.
- Der Konfigurationseditor empfiehlt für `web_pin` jetzt mindestens 6 Zeichen; Buchstaben und Ziffern sind erlaubt.
- Die [API-Dokumentation](doc/API_Documentation.md) beschreibt Sperre, PIN-Empfehlung und den Betrieb hinter einem weiteren lokalen Reverse-Proxy. Sie nennt außerdem korrekt, dass Cross-Origin-Browserzugriffe (CORS-Preflight) abgewiesen werden; dieses Verhalten ist unverändert.

### Update

- Normales Web-Systemupdate bzw. Docker-Update wie gewohnt; eine Konfigurationsänderung ist nicht nötig. Wallbox-, Speicher-, Wärmepumpen- und Hardwarelogik entsprechen unverändert 5.5.0.

## [5.5.0] – 2026-09-25

### Wallbox

- openWB Pro: Nach dem Anstecken gilt je Stecksession ein Startfenster. Der Manager bietet 6 A an oder übernimmt ein bereits stehendes Angebot der Box und hält es mindestens `openwb_pro_start_hold_s` (Standard 180 s) ohne 0 A, auch bei kurzen Budgeteinbrüchen; eine Absenkung ab 6 A unter das zurückgemeldete Angebot der Box, etwa nach einem Neustart der Box, folgt sofort. Nimmt das Fahrzeug nicht an, folgt je Wiederholzyklus (`openwb_pro_start_retry_cycle_s`, Standard 300 s) höchstens ein Weckimpuls; nach drei Zyklen bleibt das Angebot ohne weitere Weckversuche stehen, und das Dashboard meldet „Fahrzeug lädt trotz Freigabe nicht“. Harte Gründe wie Nutzer-`Aus`, Hausanschlussgrenze oder das Ende eines geplanten Ladefensters beenden das Angebot weiterhin sofort. Eine laufende Ladung wird nach einem Neustart des Wallbox-Managers übernommen.
- openWB Pro: Nach einem eigenen Stopp beginnt die nächste Freigabe wieder mit dem 6-A-Startfenster statt mit einem Sprung auf den Budgetstrom. Fehlt nach bestätigter Ladung das Budget, wird zunächst höchstens auf den Mindeststrom abgesenkt; 0 A folgt erst nach 60 s durchgehendem Budgetmangel oder 100 Wh Netzbezug in dieser Episode.
- openWB Pro: Nach einem Phasenwechsel ohne laufende Ladung läuft die Box wieder an, auch nach Force-Start, Aus/Ein, Ablauf der Wartefrist und einem Neustart des Wallbox-Managers; zur Ausnahme bei einem schon vor dem Wechsel angebotenen Startstrom siehe „Bekannte Einschränkungen“ in den [Release Notes](RELEASE_NOTES.md).
- openWB Pro: Einphasiges Laden über 20 A ist jetzt möglich. Der Deckel folgt dem Bezugsstrom je Netzphase aus dem E3DC-Wurzelzähler (`wb_pcc_phase_basis`) mit Leistungsfaktor-Reserve (`wb_pcc_power_factor_margin`) und Schieflast-Wächter (`grid_pcc_imbalance_max_a`, Standard 20 A). Voraussetzungen sind eine einphasige Obergrenze über 20 A (`wb<n>_openwb_pro_1p_max_amp`, leer = 20 A), eine ausdrücklich eingetragene Hausabsicherung (`grid_max_amps`), die Netzphase des Ladepunkts (`wb<n>_grid_phase`) und ein beim Laden automatisch erbrachter Nachweis dieser Zuordnung. Fehlt eine Voraussetzung oder sind die Messwerte älter als 10 s, gilt weiterhin der feste Deckel von 20 A. Angehoben wird um 1 A je Regelschritt, abgesenkt sofort; das Dashboard zeigt Deckel und Zuordnungsstatus am Ladepunkt.
- openWB Pro: Beendet das Fahrzeug die Ladung selbst, bleibt bei ausreichendem Budget der Mindeststrom angeboten, zum Beispiel für eine Vorklimatisierung. Dabei entstehen keine wiederkehrenden Startimpulse und keine Phasenwechsel.
- openWB Pro: Für ein einphasig hinterlegtes Fahrzeug schaltet der Manager die Phasen der Box nicht mehr um; bisher schaltete er vor dem Start auf eine Phase. Die Box behält ihre Einstellung. Mindestleistung und Budget richten sich nach dem Fahrzeug (6 A × 230 V = 1,38 kW), auch wenn die Box auf drei Phasen steht; der einphasige Stromdeckel greift nach den gemessenen aktiven Phasen. Misst die Box drei aktive Phasen, gelten für den Rest der Stecksession drei Phasen.
- Phasenwechsel: Der Abstieg von drei auf eine Phase verlangt an der openWB Pro jetzt 480 s dauerhaft zu wenig Budget für drei Phasen statt 60 s (`wb_phase_down_delay_s`); Schutzgründe wie Netzbezug über der Schwelle, die Hausakku-Untergrenze oder nicht freigegebene Akkustützung verkürzen auf 60 s.
- Phasenwechsel an der openWB Pro und bei eingeschalteter E3DC-Direktphasensteuerung: Die Hochschaltung von einer auf drei Phasen bewertet den verfügbaren Überschuss als 30-s-Mittel und berücksichtigt ein frisches Budget des Speicherreglers. Als „einphasig ausgereizt“ gilt bei phasenschaltfähigem Fahrzeug und Wallbox der Referenzstrom aus dreiphasigem Mindeststrom plus Puffer (an der openWB Pro etwa 20 A); die Hochschaltung wartet also nicht, bis die einphasige Ladung den höheren dynamischen Deckel erreicht. Eine leckende Uhr (Vorlauf `wb_phase_up_forecast_hold_s`, dort Standard 60 s) oder ein volles Export-Wh-Konto (`wb_phase_up_export_wh`, Standard 120 Wh) löst den Wechsel aus. Kurze Wolkenlücken setzen den Vorlauf nicht mehr zurück, Netzbezug sperrt erst nach 30 s, und das Startfenster hält eine fällige Hochschaltung bei bestätigter Ladung nicht mehr auf. Nach jedem Wechsel bleibt dort die Sperre von 480 s; an anderen Wallboxen gilt der eingestellte Phasen-Halt. Optional bewertet `wb_phase_up_symmetry_enable` (Standard aus) eine einphasige Ladung ab dem Schieflastwert als ausgereizt.
- `PV-Kurve ruhig`: Der Hausspeicher stützt eine laufende Fahrzeugladung nur noch mit einem begrenzten Wh-Kontingent (0,5 % der Speicherkapazität, mindestens 50 Wh; `wb_curve_floor_support_wh`). Ein eigenes Akku-Wh-Konto im Defizitregler zählt die tatsächlich aus dem Speicher in die Wallbox fließende Energie und beendet die Stützung über Absenken, Phasenwechsel und Stopp. Netz-, Akku- und Budgetkonto werden getrennt geführt (Rangfolge Netz vor Akku vor Budget); das Budgetkonto ruht, solange der Netzpunkt stabil einspeist und der Speicher nicht entlädt. Nach einem solchen Stopp startet die Wallbox in derselben Stecksession erst wieder, wenn der PV-Überschuss die Mindestleistung 120 s lang deckt (`wb_pv_only_release_hold_s`). In `PV + Akku bis Untergrenze` und `Grundladung stabil` bleibt die Stützung wie bisher.
- `PV-Kurve ruhig`: Liegt der Speicher unter seinem Kurvenkorridor, erhält die Wallbox nur PV-Überschuss; der Speicher begrenzt seine Entladung auf Hauslast plus Wärmepumpe zuzüglich einer Reserve (`wb_curve_pv_only_house_reserve_w`, Standard 300 W).
- `PV + Akku bis Untergrenze` und `Sofort bis Preislimit` ohne Preis- oder Netzfenster: Ist die Hausakku-Untergrenze `wbminsoc` erreicht und trägt das batterieneutrale PV-Budget der Wallbox (der kleinere Wert aus Gruppen-PV und ihrer Zuteilung) die Mindestleistung der aktuellen Phasenzahl nicht, setzt die Regelung eine laufende Ladung direkt auf den Mindeststrom – ohne PV sofort, bei noch anliegender PV nach `wb_floor_pv_only_phase_down_hold_s` (Standard 20 s). Das Wh-Konto läuft danach ohne Neubeginn genau einmal bis zu seiner Schwelle (`wb_min_current_import_stop_wh`, Standard 40 Wh), dann folgt der Stopp (`minimum_current_energy_reached`); eine dreiphasig ladende openWB Pro wechselt stattdessen auf eine Phase, wenn ihr PV-Budget das einphasige Minimum trägt. Bisher senkte die Kaskade dort schrittweise ab, und das Konto begann bei jeder Stufe neu. An der geschlossenen Untergrenze meldet der Wallbox-Intent keine Akkustützung mehr (`wbminsoc_floor_closed`); sie öffnet erst oberhalb der Untergrenze plus Hysterese. Laden mehrere Wallboxen, wird eine Wallbox an der Untergrenze ohne Netzbezug zuerst abgesenkt, sofern sie selbst über ihrer Zuteilung lädt; Netzbezug hat Vorrang. Der Wiederanlauf in derselben Stecksession folgt unverändert dem Tor nach einem Kaskaden-Stopp.
- Mehrere Ladepunkte: Zuteilung und Phasenbewertung verwenden den Anteil des einzelnen Ladepunkts statt des Gruppenbudgets. Ein Ladepunkt hält keine drei Phasen mehr, wenn seine eigene Zuteilung das dreiphasige Minimum nicht erreicht. Eine reine PV-Ladung unterhalb ihrer Zuteilung läuft mit Mindeststrom weiter (Freigabe nach 120 s, Gnadenfrist 45 s bei veralteten Daten), statt zwischen Stopp und Start zu pendeln. Ein einphasiges Fahrzeug an einer openWB Pro erhält höchstens den wirksamen einphasigen Deckel als Zuteilung.
- Die frische Ladeleistung von openWB, openWB Pro und go-e wird unabhängig von einer E3DC-Wallbox immer vom Hauswert abgezogen.
- „Netz erlaubt + Fertig bis“ bindet den Netzbezug an die geplanten günstigen Abschnitte, sobald ein bestätigter Fahrzeug-SoC vorliegt. Ohne bestätigten SoC lädt die Wallbox wie „Sofort bis Preislimit“, und das Dashboard zeigt einen Hinweis.
- Ladeplan: Ein manueller Plan mit fester Startuhrzeit kann täglich wiederholt werden; ein abgearbeiteter Plan bleibt bis zum Ende seines Fensters liegen, sodass im selben Fenster nicht erneut geladen wird. Der Ladeplan zeigt einen Zeitstrahl. Fehlt der Fahrzeug-SoC, plant der Planer weiterhin konservativ mit 0 %; das Protokoll enthält dazu nur noch einen Hinweis je Stecksession und Wallbox statt einer Warnung alle zehn Minuten.
- Wallbox-Seite: Die Phasenzahl eines gespeicherten Fahrzeugprofils ist direkt änderbar. Schnell aufeinanderfolgende Moduswechsel warten auf den laufenden Speichervorgang; ein fehlgeschlagener Speichervorgang nennt den Grund und wird ohne Zugangsdaten auf der RAM-Disk protokolliert (auch im Diagnosepaket).
- Ein manuell eingetragener Fahrzeug-SoC an der openWB Pro bleibt nach einem Neustart des Wallbox-Managers in derselben Stecksession gültig; in eine neue Stecksession wird er nicht übernommen.
- Feste E3DC-Wallboxen erkennen die genutzten Phasen auch bei einer später stabil höheren Stromvorgabe, wenn das kurze 6-A-Startfenster nicht ausgewertet werden konnte.
- Kurzzeitige Lesefehler der Budgetdatei des Speicherreglers werden mit dem letzten gültigen Stand überbrückt. Hat ein Fahrzeug in einem geplanten Netzladefenster nie geladen, nimmt die Regelung die Freigabe am Fensterende ohne zusätzlichen Stoppbefehl zurück.
- E3DC efy/Multi Connect: Der experimentelle Schalter `wb_e3dc_direct_phase_control_enable` (Standard aus) lässt E3DC-Control bei ausdrücklich gewählter efy oder Multi Connect die Phasen selbst schalten. Er schreibt dabei Geräteeinstellungen der Wallbox, ist nicht für den Dauerbetrieb empfohlen, und die Konfigurationsprüfung warnt, solange er eingeschaltet ist.

### Speicher und Netzladen

- Preisbasiertes Netzladen plant den Bedarf zeitgerichtet bis zum nächsten nutzbaren günstigen Preisfenster statt über eine pauschale 48-Stunden-Fehlmenge. Erwartete PV bis zum Fensterende wird zuerst angerechnet; aus dem Netz wird nur der verbleibende Rest geladen, und zwar am Ende des Fensters ab dem spätesten Ladestart. Ladeziel und Netzladejob folgen dem Sollbestand am Fensterende und bleiben im Fenster stabil. Ein erreichtes Ziel löst im selben Fenster keinen zweiten Netzladestart aus (Zielhysterese mindestens 1 SoC-Punkt).
- Der Netzladevertrag gilt bis zum Ende des günstigen Fensters statt nur bis zum Ende des laufenden 15-Minuten-Abschnitts. Bei Tarifen mit festem Zeitfenster, etwa Octopus Heat, ist das Tarifzeitfenster die Regelgröße. Der mittlere Preis des Fensters wird beim ersten Plan gebildet und bis zum Fensterende beibehalten; er wandert bei Börsentarifen nicht mit den ablaufenden Abschnitten.
- Neues Ladeprofil `market_charge_profile`: Wirtschaftlich, Ausgeglichen, Komfort oder Eigene Einstellungen. Das Profil setzt Marge und Sicherheitskorrektur. Komfort lädt im Preisfenster mit PV-Vorrang bis zum Zielstand „Speicher max.“, solange der Preis unter dem Komfort-Preislimit liegt (`market_price_limit_ct`, leer = Mittelpreis des Tarifs). Beim Update wird das Profil aus den vorhandenen Werten gesetzt: Standardwerte ergeben Wirtschaftlich, abweichende Marge oder Sicherheitskorrektur ergeben Eigene Einstellungen. Das Verhalten ändert sich dadurch nicht.
- Für die Ladedauer zählt die tatsächlich beobachtete Ladeleistung des Speichers. Gemessen wird erst, wenn der Netzladebefehl eine Minute mit gleichem Sollwert ansteht; eine höhere Leistung hebt den Wert sofort an, abgesenkt wird er nur an der Ladegrenze oder bei Unterlieferung, und nach sieben Tagen verfällt er. Begrenzt er die Planung, prüft eine kurze Anhebeprobe je Viertelstunde, ob der Speicher wieder mehr aufnimmt.
- Liegt der Speicher unter dem Reserveboden der Notstromreserve, bleibt das Ladeziel in allen Profilen rechnerisch konstant und wandert nicht mehr mit dem aktuellen Ladezustand.
- Zielkurve „Prognose auf 100%“: Der späte Vollstand kurz vor dem PV-Ende wird nur noch mit Grund geplant, also bei bindendem Einspeiselimit, Abregeldruck, aktiver Direktvermarktung oder Pre-Dump. Sonst endet die Kurve am letzten nutzbaren Überschuss minus Kurvenende-Puffer (`storage_curve_end_guard_min`, Standard 45 min), sodass PV-Überschuss am Mittag in den Speicher statt ins Netz geht. Der Schalter `storage_forecast100_late_full_guard_enable` („Später Vollstand nur mit Grund“) steht im Konfigurationseditor; die Plan-Diagnose nennt den Grund.
- DC-first mit Zusatz-Wechselrichter: Fällt das E3/DC-PV-Angebot kurz unter die Einschaltschwelle, hält der Manager einen laufenden Laderahmen bis zu 600 s; dauert der Einbruch länger, gibt er den Rahmen frei (E3/DC-AUTO ohne Ladegrenze). Liefert der Zusatz-Wechselrichter dabei selbst Leistung, wird wie bisher sofort gekappt, weil Zusatz-AC-PV den Laderahmen nicht erhöht. Ausnahme bei gefährdetem Ladeziel (Rückstand unter der Korridor-Untergrenze, Abendziel-Rückstand, spätester Ladebeginn erreicht oder harter Kurvenanker verfehlt): Dann bleiben Halten und Freigabe auch bei Leistung des Zusatz-Wechselrichters wirksam, und der Speicher kann aus Zusatz-AC-PV laden – aber nur, solange das E3/DC-PV-Angebot unter der Einschaltschwelle liegt. Liefert die E3/DC-PV mehr, begrenzt der Laderahmen die Ladung weiter auf die E3/DC-PV-Leistung. Bei Dringlichkeit öffnet der Laderahmen mit mindestens 125 W/s.
- Ruhigere EMS-Ladegrenze: Im Kurvenladebetrieb, im freien AUTO und in der Netzentlastung schreibt der Manager nicht schützende Änderungen der AUTO-Ladegrenze höchstens alle 30 s; eine Absenkung erst nach 10 s gleichbleibender Anforderung, Abweichungen unter 200 W bleiben stehen. Schützende Absenkungen wie 0-W-Halt, Kurve oberhalb und Planwert 0 wirken sofort, ebenso die Freigabe bei Netzbezug und eine Öffnung nahe der Einspeisegrenze. Abregelung und Einspeisegrenze, Direktvermarktung, eine ladende Wallbox in `PV-Kurve ruhig` und die Zielkorridor-Schnellladung führen die Ladegrenze wie bisher in beide Richtungen ohne Wartezeit. Ein eigener, per Rücklesen bestätigter Schreibvorgang gilt 4,5 s lang als Nachweis für denselben Wert; ein älterer Live-Wert, der noch den vorherigen Wert zeigt, löst in dieser Zeit keinen zweiten Schreibvorgang mit diesem Wert aus. Einzelheiten: [Speicher](doc/Speicher_Ladesteuerung_Ablauf.md).
- Ob die Wärmepumpenleistung im Hauswert steckt, ist im Konfigurationseditor wählbar (`storage_home_wp_split`: automatisch, enthalten, getrennt). Bisher nur intern gelesene Kurven-, Komfort- und Wallbox-Schlüssel bleiben beim Update erhalten.

### Wärmepumpe (Luxtronik)

- Der PV-Boost arbeitet als gehaltene Freigabe mit Saisonkanälen: im Winter Heizung und Warmwasser, im Sommer Warmwasser. Den Verdichterstart entscheidet die Anlage mit ihrer eigenen, jetzt einstellbaren Hysterese (`wp_pv_hz_hysteresis_k` 3,5 K, `wp_pv_ww_hysteresis_k` 8 K). Ein Verdichterstopp oder eine erreichte Temperatur beenden den Boost nicht; fehlt die PV-Deckung, werden die Sollwerte erst nach der Wolkenüberbrückung zurückgenommen (`wp_pv_boost_release_s`, Standard 300 s). Im Messwertbetrieb wird der Boost in der Saison auch ohne thermischen Startbedarf angefordert.
- Die Startleistung ist nur für `wp_pv_start_wait_s` reserviert. Läuft der Verdichter bis dahin nicht an, geht die Reservierung an nachrangige Verbraucher; der Sollwert bleibt stehen. Mit eingeschaltetem Zirkulations-Boost läuft die Zirkulationspumpe auch während eines gehaltenen PV-Warmwasserauftrags.
- Warmwasser sofort („1x WARM WASSER“) ist ein Nutzerbefehl: Er setzt unabhängig von PV-Überschuss und Speicherbudget die Warmwasser-Boost-Solltemperatur der Saison für höchstens 120 Minuten und endet regulär, sobald die Zieltemperatur erreicht und der Warmwasser-Zyklus beendet ist. Eine geplante Quell-Erholungspause unterbricht ihn nicht mehr, sondern wartet sein Ende ab; Schutzgründe beenden ihn weiterhin. Die Seite zeigt „WW-Sofort aktiv bis HH:MM“ beziehungsweise den Endegrund.
- Die Wärmepumpen-Seite zeigt den laufenden Warmwasser-Verdichter mit Ist- und Sollfrequenz. Der Live-Leser erneuert die Messwertzuordnung bei unbekannten Geräte-IDs und spätestens alle fünf Minuten, sodass nach einem Geräteupdate neue oder geänderte Messwerte übernommen werden.

### Fahrzeuge (Bluelink)

- Die Hyundai-/Kia-Anbindung meldet sich mit Benutzer (E-Mail), Passwort, optionaler PIN und Marke an; der bisherige Refresh-Token entfällt und wird bei der Konfigurationsbereinigung entfernt. Die Zugangsdaten werden im Konfigurationseditor oder auf der Wallbox-Seite eingetragen, nur lokal gespeichert und in Protokollen, Diagnosepaketen sowie Cluster- und Shadow-Übertragungen redigiert. Die Anmeldung wird im Dienst gehalten und nur bei Ablauf erneuert.
- Fehlerzustände wie abgewiesene Anmeldung, geforderter Einmalcode (Zwei-Faktor-Anmeldung wird nicht unterstützt), erforderliche Zustimmung im Konto, zu viele Anfragen oder Zeitüberschreitung werden benannt angezeigt. Ein laufender Dienst ohne vollständige Zugangsdaten wartet auf die Konfiguration, statt sich wiederholt neu zu starten. Wurde die Anbindung bisher nur mit Refresh-Token betrieben, bleibt der Dienst nach dem Update aus, bis Benutzer und Passwort eingetragen sind.

### Zusatzwechselrichter

- Ein zweiter, netzgekoppelter Sungrow-String-Wechselrichter (SG-Serie) kann rein lesend per Modbus TCP eingebunden werden (Editor-Gruppe „Zusatzwechselrichter“, `ext_inverter_*`). Dashboard und Diagramme zeigen Phasen-, String- und Diagnosedaten getrennt vom E3DC-Messwert; die Regelung nutzt weiterhin den Messwert des externen Leistungsmessers am E3DC. Fehlende oder veraltete Lesungen gelten als ungültig. Änderungen im Editor wirken ohne Neustart von `e3dc-live`. Einzelheiten: [Zusatzwechselrichter](doc/Zusatzwechselrichter.md).

### Docker

- Der Knopf **System Update** in der Weboberfläche und das **Auto-Update** im Config-Editor geben in Docker dem Watchtower-Dienst über dessen lokale HTTP-API das Signal, das neue Image zu laden und den Container neu zu erstellen. Watchtower prüft nicht von sich aus, respektiert einen Pin in `.env` und wird einmalig mit einem Token freigeschaltet; die Docker-Einrichtung im Installer bietet das gleich mit an. Die Compose-Vorlage verwendet den gepflegten Fork `ghcr.io/nicholas-fedor/watchtower:1` im Profil `auto-update`; das Watchtower-Label des E3DC-Containers steht standardmäßig auf `true`. Ohne Watchtower zeigt der Knopf die Host-Befehle. Der Host-Helfer bleibt der geprüfte Weg mit automatischem Rückfall.
- Die Rechteprüfung im Installationscenter verwendet im Container ein eigenes Erwartungsmodell mit den Klassen „Containerstart“ und „Image prüfen“; gewollte Container-Rechte erzeugen keine Befunde mehr.
- Die Compose-Vorlage mountet die RAM-Disk mit 64 MB. Ältere Compose-Dateien mit 32 MB meldet der Container beim Start als Hinweis.

### Wartung

- Backups: Update-Backups und manuell angelegte Sicherungspunkte legen Dateien ab 4 KiB aus Installationsbaum, Web-Programm und Datenverzeichnis (u. a. Historien, Langzeitdatenbank, V4-Konfiguration, automatische Konfigurationssicherungen und Matter-Storage) sowie die Prognosebelege je Datei gzip-komprimiert ab; das Manifest führt Größe und SHA-256 von Originalinhalt und gespeicherten Bytes. Units, `/etc/e3dc-control`, der übrige Systemzustand samt ML-Modell, einzeln gesicherte Dateien und bereits komprimierte Formate bleiben unveränderte Kopien. Ältere Versionen lesen dieses Format nicht, siehe Rückfallhinweise in den [Release Notes](RELEASE_NOTES.md).
- Bare Metal: Das Update hebt die eigene RAM-Disk von 32 auf 64 MB an (fstab und Live-Remount). Jeder Release-Wechsel nutzt ein eigenes venv; nach bestätigtem Start werden ältere, vom Updater markierte Release-venvs entfernt. Behalten werden insgesamt so viele, wie Update-Backup-Familien aufbewahrt werden (Standard drei, einschließlich des aktiven); ein venv, das der Watchdog noch nutzt, bleibt immer erhalten. apt- und pip-Downloads bleiben nicht im Cache.
- Tagesdateien der Klima-Historie werden nach 90 Tagen entfernt.

### Oberfläche und Editor

- Die Wallbox-Konfiguration im Config-Editor ist in thematische Gruppen mit „Wenn → dann“-Karten gegliedert, die die eingetragenen Werte nachvollziehbar machen; Tooltips wurden verständlicher formuliert. Neue Felder gibt es unter anderem für Startfenster, einphasigen Deckel, Phasenwechsel, Mindesthalt, Reserve unter der Kurve, Wärmepumpe im Hauswert, Wärmepumpen-Hysterese und Wolkenüberbrückung.
- Das Dashboard zeigt am Ladepunkt das laufende Wh-Kontingent („Akku“ beziehungsweise „PV-only“), das Export-Wh-Konto bis zum Phasenwechsel und den wirksamen einphasigen Deckel mit Zuordnungsstatus.
- Die wirkungslose Checkbox „Auskommentieren“ über den Editorfeldern ist entfernt; das Speichern ist unverändert. Dokumentationsverweise in Editor und Hilfe öffnen die veröffentlichte Dokumentation.

### Behoben

- Die Update-Prüfung der Weboberfläche meldete seit 5.4.4c immer, GitHub sei nicht erreichbar; der Hinweis auf eine neue Version erscheint wieder.
- Die Werte im Config-Editor unter „Fahrzeug und Ladeziel“ (Fahrzeugakku, Ladeziel als Ziel-Ladestand oder Lademenge, oberer Ladestand, übliche Ladeleistung) bleiben jetzt erhalten. Bisher hat die Konfigurationsbereinigung sie beim Containerstart sowie bei Reparatur, Installation und Rückfall gelöscht. Sie gelten als globale Fahrzeugwerte für jede Wallbox ohne eigene Werte. Auch der Energy Manager nutzt für die Abstimmung von Wärmepumpe und Fahrzeugladung (PV-Pause/Boost, Meldung „Ladeziel erreicht“) ohne laufende Ladesitzung diesen globalen Ziel-Ladestand. Ein leeres Feld gilt als nicht gesetzt; dann gilt für Ladedauerplanung und Wallbox-Seite ein noch vorhandener Wert aus einer älteren `e3dc.config.txt`, sonst der Standardwert (72 kWh, 80 %, 11 kW). Die automatische Ladedauerplanung plant damit auch bei leeren Feldern, statt still keine Ladedauer zu planen. Aus einer älteren `e3dc.config.txt` werden diese Werte nicht in die Konfiguration übernommen.
- Der automatische SoC-Abruf, der Docker-Start des Bluelink-Dienstes und der Knopf „Fahrzeug aufwecken“ setzen jetzt Benutzer und Passwort voraus – wie die Anmeldung selbst.
- „Sofort bis Preislimit“ lässt sich an E3DC-, openWB- und go-e-Wallboxen wieder speichern; bisher meldete die Wallbox-Seite „Speichern fehlgeschlagen“.
- Docker: Anlegen und Löschen unter „Weitere Parameter“ im Konfigurationseditor funktioniert im Container. Bisher blockierte die Bare-Metal-Regel „Installationsbenutzer in www-data“ diesen Weg.
- Speicher: Ein Nachschwingen zwischen Halten und Automatikbetrieb an Viertelstundengrenzen ist behoben; ein laufender Haltevorgang wird bis zum Folgeplan überbrückt.
- Luxtronik: Die RAM-Disk-Historie speichert nur noch Messwerte im kompakten Format; der Minutenpuffer reicht dadurch für 24 Stunden. Bisher füllten vollständige Reglerzustände ihn nach rund fünf Stunden.

Betriebsgrenzen, Updatehinweise und Rückfall stehen in den [Release Notes](RELEASE_NOTES.md).

## [5.4.6d] – 2026-09-14

- Docker: eigene Compose-Dateien und Ergänzungen, Instanzwahl und Bind-Mounts; gezielte Vorbereitung leerer Datenordner, Erhalt bestehender Hostidentität und korrekte Meldung eines gestoppten Rückfalls.
- Speicher: manuelles Laden an der Notstromreserve, gekoppelte Freigabe von Netzladen und Halten sowie zeitgerichtete Energieverteilung über bekannte Preisfenster.
- Luxtronik: dauerhafter Normal-/Eco-Sollwert bei aktivem Warmwasser-Timer; bewusst wählbare PV-Regelung nach Istaufnahme mit Wh-Wächtern und Mindestlaufzeitschutz.
- Bedienung: Voraussetzungen unwirksamer Einstellungen, gemeinsame WP-Gruppe und funktionierende Timer-Tooltips; leere optionale Wallbox-Modi verhindern das Speichern nicht mehr.
- Wallbox: stabilere Sonnenmodus-Übergabe für efy/Multi Connect II und vollständigeres Wh-Konto bei gemessener Ladung. Ein zuverlässiger einphasiger efy-Wiederanlauf bei kleinem Budget ist noch nicht bestätigt.
- Allgemeine aktive WP-Preisverschiebung und direkte externe efy-/Multi-II-Phasensteuerung sind nicht enthalten. Betriebsgrenzen und Updatehinweise stehen in den [Release Notes](RELEASE_NOTES.md).

## [5.4.6c] – 2026-09-12

### Wallboxen und Phasenerkennung

- Begrenzter 6-A-Erkennungsstart für feste Python-E3DC-Wallboxen, belastbare 1/2/3-Phasenmessung und Erhalt der Phasenkenntnis über Ladepausen. Gemeinsames privates Konto mit höchstens 40 Wh und 30 Sekunden; fehlende Messungen oder Schutzgrenzen beenden die Probe.
- Korrigierte Zuteilung bei mehreren Wallboxen und nicht mehr angenommener Fahrzeugleistung. Laufende Ladungen, Erkennungsprobe, Phasenwechsel und CP-Wiederanlauf erhalten gegenseitig gebundene Leistungsfreigaben. Ein rein lesender Backendmodus erzeugt keine Probe.
- Eigene verbrauchte Defizitstopps erlauben einen späteren normalen PV-Wiederanlauf; Nutzer-Aus, fremde Stopps und Phasenwechselschutz bleiben wirksam.

### Wärmepumpe

- Getrennte Luxtronik-Aufträge für Heizung und Warmwasser verhindern unberechtigte optionale Boosts und verlorene Heizungsfreigaben. Verbraucherpriorität und Wallboxrest folgen der tatsächlich angenommenen Leistung.
- Physische Verdichter-Mindestlaufzeit, kontrollierte Leistungsübergabe und dauerhaft gespeicherte Akku-/Netz-Wh-Grenzen schützen optionale PV-Starts.

### Docker und Updatehinweise

- Bekannte Compose-Altvorlagen dürfen den Standardwert `external: false` ausdrücklich ausgeben. Ältere Kernel können den Privilegienschutz ohne das spätere proc-Statusfeld nachweisen; die erforderliche Containerbeschränkung bleibt verbindlich.
- Luxtronik-Nutzer hinterlegen vor optionalem PV-Boost das elektrische Leistungsprofil und erlaubte Überbrückungskontingente. Docker-Nutzer aktualisieren zuerst den Host-Updater und beachten Sicherung und Wartungsfenster. Details in den [Release Notes](RELEASE_NOTES.md).

## [5.4.6b] – 2026-09-11

### Docker-Korrekturupdate

- Enthält die unten beschriebenen Korrekturen für den Docker-Start, ältere Compose-Dateien und den sicheren Rückfallstopp.
- Die Imageprüfung akzeptiert wiederholt referenzierte Layer, wie sie bei reinen Build-Prüfschritten entstehen. Alle Layer werden weiterhin auf portable Dateieigentümer geprüft; mehrdeutige oder nicht reguläre Archivdateien werden abgewiesen.

Docker-Nutzer aktualisieren zuerst den Host-Updater und verwenden anschließend den dokumentierten Updateweg. Das stabile Docker-Image für dieses Korrekturupdate ist `v5.4.6b`; für `v5.4.6a` wurde kein stabiles Image freigegeben. Die [Docker-Dokumentation](doc/Docker_Dokumentation.md) erklärt Sicherung, Migration und Rückfall.

## [5.4.6a] – 2026-09-11

### Docker-Korrekturen

- Behebt den Startabbruch beim Zugriff auf das interne Laufzeitmodul nach dem Wechsel auf das unprivilegierte Konto. Verzeichnisrechte und tatsächlicher Privilegienwechsel werden bereits beim Imagebau geprüft.
- Der Host-Updater übernimmt die bekannte alte Named-Volume-Vorlage mit festem latest, zwei oder fünf Standardvolumes und gültigen direkt eingetragenen Web-Einstellungen. Vorhandene Daten, Port und Bindadresse bleiben erhalten; unbekannte Privilegien und abweichende Volumezuordnungen bleiben gesperrt.
- Ein fehlgeschlagener Rückstart des vorherigen Images führt zu einem zusätzlichen, eindeutig gebundenen Containerstopp. Nicht bestätigter Stillstand wird als Sicherheitsfehler gemeldet.

### Updatehinweise

Docker-Nutzer aktualisieren zuerst den Host-Helfer und sichern die benötigten Volumes bei gestopptem Container. Danach den dokumentierten Host-Updateweg verwenden. Ein fester Image-Pin benötigt v5.4.6a. Unsichere Dateirechte der einzelnen Compose-Datei, etwa 0777, müssen auf dem Host korrigiert werden. Wartungsfenster und Rückfallgrenzen bleiben bestehen; Details stehen in der [Docker-Dokumentation](doc/Docker_Dokumentation.md).

## [5.4.6] – 2026-09-10

### Sicherheit und Docker

- EMS-Python-Dienste laufen unter einem eigenen unprivilegierten Konto. Start und Healthcheck prüfen die tatsächlichen Prozessrechte; private Modell- und Prognosedaten werden vor dem Dienststart sicher übernommen. Der aktuelle Host-Updater führt auch die erforderliche Rückmigration für ältere Root-Images aus.
- Fahrzeugnamen und Meldungen des E3/DC-Leistungsmessertests werden als Text dargestellt. Kartenlinks entstehen nur aus gültigen Koordinaten.
- Neue optionale Bridge-Vorlage mit Start- und Imageprüfung. Hostnetz bleibt Standard; Matter/mDNS und Host-Loopback-Abhängigkeiten benötigen den bisherigen Betriebsweg.

### Speicheranzeige und Ladekurven

- AUTO, DC only und DC + Zusatz-PV sind in der Speicheranzeige unterscheidbar. Bestätigte und noch angeforderte Ladegrenzen werden getrennt benannt.
- Die kleine Vorschau zeigt eine gültige, unabhängig gebundene Sollkurve auch bei fehlender SoC-Prognose. Ungültige oder veraltete Pläne werden weiterhin ausgeblendet. Der Prognosestart erhält eine eindeutige Beschriftung.
- Die Ladekurvenprojektion vermeidet den Integerüberlauf bei Millisekunden-Zeitstempeln unter 32-Bit-PHP.

### Updatehinweise

Dashboard neu laden. Docker-Nutzer aktualisieren vor dem Upgrade auch den verwendeten Host-Updater und sichern die benötigten Volumes bei gestopptem Container mit erhaltenen Eigentümern und Rechten. Container-Neuerstellungen bei beendeter Fahrzeugladung durchführen; private Wallbox-Steuerzustände überleben weiterhin nur den Neustart desselben Containers. Rückfälle auf ältere Root-Images benötigen den aktuellen Host-Updater. Details stehen in der [Docker-Dokumentation](doc/Docker_Dokumentation.md).

Aus Bridge zuerst dieselbe aktuelle Runtime-Version im Hostprofil wiederherstellen und den gesunden Start prüfen; erst danach auf ein älteres Root-Image zurückfallen.

## [5.4.5f] – 2026-09-09

### Speicher, Direktvermarktung und Wärme

- **Preisabhängige PV-Ladung:** Die PV-Ladeleistung in Eco+ berücksichtigt günstige Verkaufspreise auch ohne Verkaufs- oder Negativpreisfenster. Die bestehende Sicherheitsladekurve, DC-Quellentrennung, Reserven und Abregelschutz bleiben bindend. Ein vollständiger Ladeaufschub bis zur billigsten Stunde ist nicht enthalten.
- Preisbedingter Entladeschutz erhält eine unabhängig berechnete Speicherladegrenze. Der Start einer nur beobachteten Wallbox öffnet dadurch nicht mehr allein die maximale Batterieladeleistung.
- Eine erst am Folgetag beginnende Ladekurve verursacht außerhalb ihres Vorhaltefensters keine wechselnden Ladepausen durch schwankende Rest-PV. Die Anzeige nennt den Kurvenbeginn mit Datum.
- Nach einer ungenutzten Wärmepumpen-Startfreigabe kann bei bestätigtem Stillstand erneut ein Budget angefragt werden. Nutzersperren und die zentrale Freigabe bleiben maßgeblich.

### Verbindungen und Docker

- Der native RSCP-Client empfängt vollständige TCP-Frames und prüft angekündigte Prüfsummen korrekt. Unvollständige oder beschädigte Antworten entwerten die Verbindung; unbestätigte Schreibaufträge werden nicht automatisch wiederholt.
- Native E3DC-Wallboxen übernehmen geänderte RSCP-Verbindungseinstellungen über den bestehenden Dienstneustart.
- Das eigenständige Skript im Ordner E3DC-Slave verwendet eine gemeinsame RSCP-Verbindung, begrenzte Lesewiederholungen und eine datensparsame Fehlerdiagnose. Ein Wiederanlauf benötigt frische Master-Daten und bestätigte Gerätegrenzen. Die 100-W-Entladestartschwelle bleibt erhalten; das Skript wird nicht automatisch installiert.
- Docker-Updates berücksichtigen erkannte Neustartphasen des alten Containers. Start und Konfigurationsmigration stellen bei sicher gebundenen Dateien die benötigten Rechte für das Speichern her. Unzulässige Dateieigentümer und Verknüpfungen bleiben gesperrt.

### Anzeige und Bedienung

- Vitals unterscheidet konfigurierte Nutzkapazität und BMS-Werte. Ein doppelter SOH-Abschlag und pauschale Ableitungen der Neuzustandskapazität entfallen; Schätzwerte bleiben gekennzeichnet.
- Die PV-Diagnose zeigt den aktuellen Kalibriersammelstand mit eigener Zeitbasis. Historische Kennzahlen bleiben erhalten. Automatische Ladekurvenkorrektur und eine statistisch belegte P50-Aussage sind weiterhin nicht enthalten.
- Zeitachsen und Tooltips werden bei Ansichtswechseln neu gebunden. Verlauf und Prognose erhalten feste Uhrzeitraster und hervorgehobene Tageswechsel. DV-Hybrid und geglättete Planverläufe erhalten Datenlücken und echte Abschaltkanten.
- Der Speicherschalter erhält seine bestätigte Regler-Rückmeldung über einen geschützten Statuszugang.

### Updatehinweise

Nach dem Update das Dashboard neu laden. Docker-Nutzer aktualisieren auch den Host-Helfer `Installer/docker_compose_update.py`; ein Containerimage ersetzt diese Hostdatei nicht. Der dokumentierte Updateweg und die bestehenden Rückfallgrenzen bleiben bestehen.

Für das eigenständige Slave-Skript die zusammengehörigen Python-Dateien aktualisieren und die eigene Konfiguration erhalten. Der Master muss weiterhin aktuelle MQTT-Daten liefern. Die Meldung `RSCP_ERR_ALREADY_IN_USE` allein beweist weder einen fremden Regler noch eine durch dieses Update bereits beseitigte Gerätebelegung.


## [5.4.5e] – 2026-09-08



- Neuer Schalter **Speicherregelung aktiv** oben in der Konfiguration. Die Speicherregelung gibt beim Ausschalten ihre Begrenzungen einmalig mit Bestätigungsprüfung frei. Datenerfassung, Anzeige und Prognose laufen weiter.
- Ein bereits ausgeschalteter Speicherregler startet ohne Hardwarebefehle. Manuelle Batterieaktionen sind gesperrt; beim Wiedereinschalten wird der aktuelle Gerätezustand neu geprüft.

### Zweiter S10 und ruhige Ladepause

- Eine ausdrücklich geplante Ladepause vor Kurvenbeginn bleibt erhalten, wenn ein nachgelagerter Verbraucher den PV-Überschuss nutzt. Ein kleiner werdendes Restangebot allein gibt die Batterie nicht mehr zur autonomen Ladung frei. Bestehende Schutzpfade und die Freigabe heutiger Rest-PV vor einer erst morgen beginnenden Kurve behalten ihren Vorrang.
- Optionales, anonymes Beispiel im Ordner **E3DC-Slave**: eigenständiger Testregler mit 100-W-Entladestart, Rückleseprüfung, Hysterese und optionaler Nachtverteilung. Beobachtung ist die Vorgabe; aktive Befehle benötigen `--execute`. Das Beispiel wird nicht automatisch installiert.

### Preise, PV-Diagnose und Bedienung

- **Energy-Charts** ergänzt die Ersatzquellen für fehlende Börsenpreise in der Direktvermarktung. Vorhandene Preis- und Wirtschaftlichkeitsprüfungen bleiben maßgeblich.
- Die PV-Diagnose kann einen getrennten Generatorzähler des Zusatzwechselrichters berücksichtigen. Neue Messfenster werden nach Messqualität, Abregelhinweisen und möglicher AC-Begrenzung eingeordnet. Geprüfte Korrekturfaktoren erscheinen zunächst nur diagnostisch; eine automatische Ladekurvenkorrektur ist noch nicht enthalten.
- Die Installationszentrale steht oben neben System Update. Ihr Rückweg zur Konfiguration bleibt beim Scrollen sichtbar. Desktop und Mobilansicht verwenden dieselbe Navigation.
- Die Regelruhe-Anzeige trennt einen unauffälligen Befund von eingeschränkter Beurteilbarkeit. Nachweisgrenzen stehen als Fußnote; belegte Warnungen bleiben sichtbar.
- Das Wallbox-Startprotokoll unterscheidet konfigurierte Wallboxen von einer tatsächlich bestätigten Verbindung.


## [5.4.5d] – 2026-09-08

### 🐳 Docker-Datenrechte und Containerstart

- **Bestehende Datenvolumes starten wieder:** Die Startprüfung akzeptiert den regulären Standardschutz `2770` und stimmt die anschließende Rechteverwaltung darauf ab. Der konfigurierte Kompatibilitätsmodus verwendet weiterhin `2775`.
- **Sichere Übergänge:** Bekannte sichere Altmodi werden nach Eigentümer-, Gruppen- und Dateiprüfung angepasst. Unsichere Dateien oder Verknüpfungen bleiben ein Startabbruch; fehlende Wallbox-Anforderungsdateien sind zulässig.
- **Verständlichere Fehlermeldung:** Die Prüfung benennt den gemeinsamen Datenordner und mögliche Modus-5-Anforderungsdateien. Sie gilt auch ohne Wallbox. Der dokumentierte Host-Updateweg und die getrennten persistenten Volumes bleiben erhalten.

## [5.4.5c] – 2026-09-07

### 🔋 Ruhigere DC-first-Ladegrenzen

- **Kleine Öffnungen gesammelt:** Die obere Speicher-Ladegrenze steigt anhand der verstrichenen Zeit und frischer Geräterückmeldungen. Kleine Zwischenschritte werden gebündelt, statt jeden davon einzeln anzufordern. Ein verbleibender nutzbarer Abstand zur gewünschten Grenze wird nach begrenzter Wartezeit freigegeben.
- **Harte Absenkungen bleiben sofort wirksam:** Kleinere Plan-, Quellen- und Schutzgrenzen erhalten keine zusätzliche Wartefrist. Nutzer-`Aus`, ein Ladeplan mit 0 W und ungültige Quelldaten behalten ihren Vorrang. Der DC-first-Rahmen verwendet weiterhin nur die dafür freigegebene E3/DC-PV-Leistung; Zusatzwechselrichter erhalten keine neue Speicherfreigabe.
- **Bestätigung vor weiterer Öffnung:** Offene Geräteaufträge werden nicht als bereits wirksame Ladegrenze behandelt. Ein vom Gerät nicht bestätigbarer kleiner Rahmen kann die spätere Öffnung nicht dauerhaft blockieren. Die tatsächliche Batterieladung kann wegen Hauslast oder Gerätebegrenzungen unter der oberen Ladegrenze liegen.

### 🚗 Native E3/DC-Wallbox

- **Zugangsdaten vollständig übernehmen:** In der JSON-Konfiguration gespeicherte Passwörter behalten Zeichen wie `#`, `//` und zugehörige Leerzeichen. Solche Zeichen werden nicht mehr versehentlich als Kommentar oder überflüssiger Abstand entfernt.
- **Angemeldete Verbindung wiederverwenden:** Eine bestehende RSCP-Sitzung wird für weitere Abfragen genutzt. Fehlgeschlagene Verbindungen werden geschlossen; erneute Anmeldeversuche folgen mit wachsendem Abstand bis höchstens 30 Sekunden. Eine erfolgreiche Anmeldung ersetzt keine erforderliche Wallbox-Freigabe.

### 🖥️ Web-Update und Systemreparatur

- **Status nach Unterbrechungen weiterlesen:** Ein kurzer Verbindungsfehler nach einer längeren Sicherung beendet die Statusbeobachtung nicht mehr vorzeitig. Bei länger fehlender Verbindung fragt die Oberfläche langsamer weiter und unterscheidet Verbindungs-, Anmelde- und Antwortfehler.
- **Bestehenden Auftrag wiederfinden:** Nach dem Neuladen kann derselbe Auftrag innerhalb der ursprünglichen Beobachtungsfrist in derselben Browsersitzung weiterverfolgt werden. Auch eine unklare Startantwort löst keinen zweiten Startauftrag aus.
- **Bestätigte Schritte verständlich anzeigen:** Sicherung, Dateiaustausch, Dienststart und Abschluss erscheinen als kurze Statusmeldungen. Während die Weboberfläche nicht erreichbar ist, bleibt nur der letzte bestätigte Schritt sichtbar. Ein unbekannter Abschluss wird weder als Erfolg noch als bestätigter Updatefehler ausgegeben; das Ende der Statusbeobachtung beendet keinen laufenden Systemauftrag.

## [5.4.5b] – 2026-09-06

### 🚗 Wallbox-Budget und Fahrzeug-Ladestand

- **Zeitlich passende Leistungsbilanz:** Nach einer frisch bestätigten Wallboxleistung von 0 W darf ein nachlaufender Netzfilter die weiterhin zentral freigegebene PV-Leistung nicht künstlich verdecken. Die Korrektur verwendet Netzpunkt und Batterie aus demselben frischen Messrahmen; Batterieentladung wird nicht als PV-Überschuss angerechnet. Laufende oder unbekannte Wallboxzustände behalten die bisherige Bilanz.
- **Keine doppelte Reservierung:** Ein bereits finanzierter, kurzfristig zurückgehaltener Wallboxanteil kann für dieselbe weiterhin freigegebene Stecksession wieder zum eigenen Ladeangebot werden. Dieser Anteil entfällt gleichzeitig aus der nicht nutzbaren Reserve. Andere Verbraucher erhalten dadurch weder weniger bereits zugeteilte Leistung noch eine zusätzliche Batteriequelle.
- **Phasen nicht aus einer Sperre ableiten:** Eine fehlende Umschaltfreigabe, etwa während zusätzlicher Fahrzeugkommunikation der openWB Pro, ist kein Nachweis für einphasiges Laden. Mindestleistung und Stromberechnung berücksichtigen die belegte Phasenzahl. Das unveränderte Phasenziel löst keine neue Umschaltung aus.
- **SoC während der Ladung fortschreiben:** Ein bestätigter und eindeutig zugeordneter Cloud-Ladestand kann eine openWB-Pro-Stecksession verankern. Die anschließende Hochrechnung nutzt gemessene Ladeenergie, Fahrzeugkapazität und Wirkungsgrad innerhalb der bestehenden Acht-Stunden-Grenze. Quelle und ursprünglicher Quellzeitpunkt bleiben erhalten; die Hochrechnung ist keine neue Fahrzeugmessung.
- **Gezielter Cloudabruf beim Anstecken:** Fehlt ein brauchbarer Pro-SoC und ist die Bluelink-Zuordnung eingerichtet, kann die aktiv geregelte Wallbox einmal je Stecksession genau das zugeordnete Cloudfahrzeug abfragen. Cloudintervall, Nutzer-`Aus`, manuelle Pause, Abstecken und Fahrzeugwechsel bleiben wirksam. Es gibt keine Wiederholungsschleife und keinen kontoweiten Ersatzabruf.

### 🔋 Speicherplanung und Direktvermarktungsanzeige

- **Ruhigere Freigabe oberhalb der Notstromreserve:** Die Entladesperre greift weiterhin sofort an der Reserve. Die Wiederfreigabe benötigt einen ausreichenden SoC-Abstand und eine bestätigte Erholungszeit mit frischen Messungen. Messlücken und einzelne SoC-Sprünge heben die Sperre nicht auf; die harte Reserve bleibt unverändert.
- **Basisplan statt Kandidatenlücke:** Wird ein Verkaufskandidat verworfen, bleibt die normale Hausversorgung als eigene Planaktion erhalten. Kandidat und Ablehnungsgrund werden getrennt angezeigt. Ein geplanter AUTO-Zeitraum behauptet keine bereits bestätigte Hardwareausführung.
- **Zeitlich konsistente Speicheraufnahme:** Hausbedarf, ausgewählte Nachladung und tatsächlich ausgewählte Verkaufsfenster werden in zeitlicher Reihenfolge bilanziert. Günstige spätere Ladefenster behalten ihren vorgesehenen Speicherplatz. Ein abgelehnter oder erst später liegender Verkauf schafft keinen vorzeitig nutzbaren Platz; Preisprofile und Schutzgrenzen bleiben erhalten.
- **PV-Potenzial und nutzbare PV getrennt:** Wetterprognose und betriebliche PV-Annahme sind in der DV-Vorschau getrennt. Bekannte feste Abschaltregeln können als Planannahme eingehen; unbekannte zukünftige Preise oder Abregelvorgaben bleiben gekennzeichnet. Eine Einspeisegrenze von 0 W bedeutet nicht, dass die E3/DC-DC-Erzeugung für Haus und Akku ebenfalls 0 W beträgt.
- **Nur verbleibende Slotenergie:** Im bereits begonnenen Viertelstundenslot werden SoC und Reserve-Leistungsdeckel aus derselben Restdauer berechnet. Die gemeinsame Projektion hält gewählte Aktion, Quellenaufteilung und angezeigten Speicherverlauf zusammen. Die Prognose erteilt keine zusätzliche Lade- oder Verkaufsfreigabe und führt keine neuen E3/DC-Befehle ein.

### 📊 Aussagekräftigere Diagnose ohne zusätzlichen Regler

- **Regelruhe trennt Entscheidung und Wirkung:** Bestätigte Ausgänge, echte Ausgangswechsel, neue Ausgabetransaktionen und unveränderte Rücklesungen werden getrennt gezählt. Zusammengefasste oder unvollständige Historien bleiben als solche erkennbar; ihre Lücken werden nicht nachträglich als bestätigte Ausführung aufgefüllt.
- **Wallboxbudget nachvollziehbar:** Die vorhandene Entscheidungsdiagnose zeigt ursprüngliches und wirksames Budget sowie Quelle und Messzeiten einer Bilanzkorrektur. Sie ergänzt keinen Hardwareausgang und keine zusätzliche Protokollierungsfrequenz.
- **PV-Vergleich mit klaren Grenzen:** Zeitraum, Fallzahl, Vergleichsabdeckung, Ausschlussgründe und Prognosestufen werden differenzierter dargestellt. Vollständige Tagesvergleiche verwenden eine bereits vor Tagesbeginn vorliegende Prognose. Externe PV-Messungen bleiben vom E3/DC-Vergleich getrennt; nicht belegte Abregelung und fehlende Messabschnitte werden nicht als bestätigter Wetterfehler ausgegeben. Die Diagnose wählt kein Modell und ändert die Regelung nicht.
- **Gemeinsame Datenrechte erhalten:** Die Statistikarchivierung erhält den vorgesehenen Gruppen- und Verzeichnismodus des gemeinsamen Datenverzeichnisses, statt ihn später wieder auf einen abweichenden Modus zurückzusetzen.

## [5.4.5a] – 2026-09-04

### 🚗 Frischer openWB-Fahrzeug-SoC bleibt reine Anzeige

- **Quelle und Alter sichtbar:** Ein frisch beobachteter Fahrzeug-SoC aus openWB kann im Dashboard mit seiner Quelle und seinem tatsächlichen Alter erscheinen. Ein Wert ohne belastbaren Quellzeitpunkt wird nur innerhalb seines kurzen, ausdrücklich begrenzten Anzeigefensters verwendet.
- **Bindung vor Regelautorität:** Die Anzeige wird an die aktuelle Stecksession oder ein eindeutig passendes Fahrzeugprofil gebunden. Sie bestätigt für sich allein weder Ziel-SoC noch `Auto voll` und erteilt keine Lade-, Planungs- oder Hardwarefreigabe; dafür gelten weiterhin die getrennten bestätigten SoC-Verträge.
- **Lesepfad bleibt lesend:** Der ergänzende openWB-SoC-Pfad sendet keine MQTT-Befehle. Leistung, Steckzustand und Steuerung bleiben beim bisherigen Gerätevertrag; veraltete, widersprüchliche oder nicht eindeutig zuordenbare Beobachtungen bleiben geschlossen.
- **Autoerkannter Ladepunkt wird nachgebunden:** Erkennt die SimpleAPI die Ladepunktnummer erst im laufenden Betrieb, wechseln auch die rein lesenden MQTT-Abonnements auf genau diese Nummer. Angefangene SoC-Paare und Anzeigen aus dem vorherigen Namespace werden verworfen, statt unter der neuen Ladepunkt-ID weiterzulaufen.

### 🔄 Unterbrochene Update-Vorbereitung wird sicher aufgelöst

- **Ein vollständiger Recovery-Vertrag:** Der Simple-Stable-Updater verwendet vor einem neuen Backup oder Dateiaustausch unter demselben systemweiten Update-Lock den vollständigen, an die konkrete Installation gebundenen Recovery-Resolver.
- **Nur eindeutige Altzustände werden fortgesetzt:** Eine vollständig belegte Unterbrechung während der Vorbereitung vor dem eigentlichen Updatejournal darf sicher abgeschlossen oder bereinigt werden. Unklare, fremde, widersprüchliche oder bereits weiter fortgeschrittene Zustände stoppen weiterhin fail-closed, bevor eine neue Release-Transaktion beginnt.
- **Nichts manuell löschen:** Recovery-Dateien, Backups oder Startschutz-Einträge dürfen nicht einzeln entfernt werden. Der offizielle Stable-Updater wird erneut gestartet; bleibt der Zustand gesperrt, ist ausschließlich die konkret ausgegebene Ursache zu prüfen und zu beheben.

### 🐳 Docker-Update bleibt auch auf langsamen Systemen eindeutig

- **Mehr Zeit für den Image-Pull:** Der Host-Helfer gewährt dem Image-Download standardmäßig mindestens 900 Sekunden. Die getrennte Health-Wartezeit bleibt bei 300 Sekunden; `--wait-timeout` kann beide langen Phasen weiterhin bewusst verlängern.
- **Keine verwaisten Compose-Clients:** Jeder Docker-/Compose-Aufruf erhält eine eigene Prozessgruppe. Bei Zeitlimit oder Abbruch wird ausschließlich diese gebundene Gruppe zuerst mit `TERM` und nötigenfalls mit `KILL` beendet und vollständig eingesammelt, bevor der Helfer zurückkehrt.
- **Keine pauschale Prozesssuche:** Fremde Docker-/Compose-Aufrufe und der Docker-Daemon bleiben unangetastet. Der sichere Gruppenstopp gilt für die vom Helfer gestartete Client-Prozessgruppe und behauptet keine Kontrolle über interne Arbeiten des Daemons.

## [5.4.5] – 2026-09-04

### 🚗 Ein zentraler Wallbox-Entscheid bis zum Geräteausgang

- **Wattvertrag vor Treiberübersetzung:** Die zentrale Wallbox-Regelung bindet je Ladepunkt verfügbare Quelle, physischen Stromschritt, Fahrzeug- und Infrastrukturgrenzen sowie den endgültigen Aktorauftrag. Der Treiber übersetzt diesen Auftrag in das jeweilige Geräteprotokoll und trifft keine zweite Lade- oder Preisentscheidung.
- **Schnell hoch, kontrolliert herunter:** Ein vollständig finanziertes höheres Stromziel wird nicht durch eine zweite nachgelagerte 1-A-Rampe verzögert. Bei Unterdeckung folgt die Kaskade weiterhin der Physik: erst Strom reduzieren, bei einer dafür belegten umschaltbaren Wallbox gegebenenfalls die Phase wechseln und erst am einphasigen Mindeststrom stoppen.
- **Gerätefähigkeiten werden nicht geraten:** Direkt kommandierbare Phasen, autonome Herstellerumschaltung, feste Topologie, Stromgrenzen und frische Istwerte bleiben getrennte Belege. Ein unbekannter Wert erzeugt weder eine erfundene Fähigkeit noch zusätzliche Ladeleistung.
- **openWB Pro behält die Gerätefolge:** Der Phasenwechsel folgt `0 A`, frischem Ruhenachweis, Phasenziel, kurzer Ziel-/Wiederanlaufwartezeit und erst danach erneuter Stromfreigabe. Das Gerätekommando für das Phasenziel übernimmt die fahrzeugseitige Pause. CP-Wake-up bleibt ein getrenntes, fahrzeugprofilgebundenes Startverfahren und ist standardmäßig aus. Die 480-Sekunden-Frist sperrt nur den nächsten Phasenwechsel, nicht die laufende Ladung.
- **Nativer E3/DC-Status bleibt lesend gebunden:** Frische, im RSCP-Client definierte Wallboxwerte liefern Stecker- und Statusbelege, die aktuelle Phasenkonfiguration, typbestätigte Leistung sowie rohe Diagnosefelder. Aus `NUMBER_PHASES` oder `PARAM_1` werden weder Umschaltfähigkeit noch bestätigter Ladestrom erfunden. Ein Diagnose- oder Altpfad sendet keinen konkurrierenden Hardwarebefehl.

### ⚡ Netzdefizit und Energiequellen werden genau einmal bewertet

- **Ein Netz-Wh-Konto für die Wallboxgruppe:** Derselbe frische Netzpunkt-Snapshot wird gruppenweit genau einmal integriert. Echter Netzbezug hat Vorrang; eine gleichzeitige Budgetüberziehung bleibt dann Diagnose und beschleunigt den Zähler nicht zusätzlich.
- **PV-Kurve und PV + Akku bleiben getrennt:** Jede Wallbox erhält nur den zu ihrem Modus gehörenden Quellenrahmen. Batterieneutrale PV-Leistung kann keine Akkuentladung autorisieren; die ausdrücklich freigegebene Akkuunterstützung bleibt an ihre SoC-Untergrenze und Schutzgrenzen gebunden.
- **Kurvenladung gewinnt am Kurvenstart:** Sobald der aktuelle Speicher-SoC unter dem wirksamen Kurvenziel liegt, endet der Pre-Dump-Vorrang. Der Speicher darf den nachfolgenden PV-Ertrag wieder für seine normale Kurvenladung nutzen, statt ihn weiter für eine bereits abgelaufene Entladephase freizuhalten.
- **Pre-Dump-Pause erhält PV-Laden:** Eine geschlossene oder pausierte Pre-Dump-Akkufreigabe sperrt ausschließlich zusätzliche Batterieunterstützung. Frisch belegte batterieneutrale PV-Leistung bleibt für eine angeschlossene Wallbox nutzbar und erzeugt weder Netz- noch Akkuentladefreigabe.
- **Keine Scheinreservierung flexibler Verbraucher:** Nur reale Last und ein tatsächlich gebundener Startvorgang belegen Leistung. Ein bloßer Wärmepumpen-Startwunsch hält kein dauerhaftes Wallboxbudget zurück.
- **Wallboxbudget bleibt bei der Wallbox:** Eine ausschließlich für Fahrzeugladung freigegebene Batteriequelle darf keinen neuen Wärmepumpen- oder Heizstabstart finanzieren. Bereits laufende Lasten und ein zuvor vollständig gebundener Wärmepumpenstart behalten ihren Schutzvorrang vor einer neuen Wallboxzuteilung.
- **Frische Messgeneration statt geratenem Nullwert:** JSON-Snapshots werden nach dem Lesen gegen dieselbe Dateigeneration bestätigt. Ein Austausch während des Lesens, ein Last-Good-Wert oder ein veralteter Zustand darf weder neues Budget noch einen Hardwareentscheid erzeugen.

### 🔋 E3/DC-DC-Leistung bleibt bei offener Hausversorgung nutzbar

- **DC-first auch nach einer alten Begrenzung:** Ist die Speicherentladung offen und liegt eine frische, gültige E3/DC-DC-Leistung vor, darf eine zuvor bestätigte niedrige Ladegrenze kontrolliert bis zu diesem internen DC-Rahmen gelöst werden. Leistung eines zusätzlichen AC-Wechselrichters wird dabei nicht als E3/DC-DC-Leistung umgedeutet.
- **Kein blindes Öffnen:** Ungültige oder veraltete Livewerte, widersprüchliche POWER_SETTINGS-Rückmeldungen, Netzbezug und harte Speichergrenzen verhindern die Freigabe. Preis-, Direktvermarktungs- und ausdrücklich freigegebene Netzladeverträge bleiben eigenständig.

### 📊 Ehrliche Wallbox- und Prognoseanzeige

- **Kein künstliches Nachlaufen der Ladeleistung:** Das Dashboard projiziert nur eine frische kanonische Leistungsmessung. Stecker, Verriegelung, Sollstrom, Phasensumme oder ein alter Cache halten nach einem bestätigten Stopp keine frühere kW-Leistung mehr sichtbar.
- **Keine Startfreigabe ohne Fahrzeug:** Eine alte Start- oder Budgetprojektion bleibt nach dem Abstecken nicht als aktuelle Ladefreigabe sichtbar. Fehlender Stecker, tatsächlicher Ausgang und Messleistung gewinnen vor einem veralteten Sollzustand.
- **Beide Wallboxen in der Tagesstatistik:** WB1 und WB2 führen getrennte Sitzungs- und Tageszähler. Mitternacht, Abstecken und Zählerreset werden pro Ladepunkt gebunden; die Tagesansicht summiert beide Wallboxen, ohne eine laufende Sitzung doppelt zu zählen.
- **PV-Prognosediagnose auf allen Oberflächen:** Die rein lesende Auswertung wird aus einer gemeinsamen Quelle in Installationszentrale, Desktop- und Mobilansicht dargestellt. Verfügbar, deaktiviert und noch ohne abgeschlossene Evidenz sind eindeutige Zustände; Diagnosewerte greifen nicht in Modell oder Regelung ein.
- **Planidentische SoC-Projektion:** Die Standard-SoC-Prognose stammt ausschließlich aus `projection.soc_pct` des aktuellen kanonischen Plans und seiner Slots. Ziel-, Unter-/Oberkurve und Zwischenanker werden nicht als Prognose umgedeutet. Fehlen beim selben Plan Projektionswerte, bleiben diese Zielhilfen sichtbar; bei einer neuen Planrevision wechselt das Frontend das gesamte Kurvenbündel atomar, ohne alte und neue Slots zu mischen.
- **Simulator-Tagesgrenze bleibt vollständig:** Liefert ein kompatibler Speicherplan eine ausdrückliche, von Mitternacht abweichende Anzeigegrenze, umfasst die Kurve ab dort den vollständigen folgenden lokalen Tag. Eine verschobene Grenze kann die SoC- und Ertragsprojektion nicht mehr auf die verbleibenden Stunden bis Mitternacht verkürzen.
- **Regelruhe und Datenqualität getrennt:** Reine Entscheidungsweg- oder Sollwertwechsel gelten nicht als Takten. Ein Speicherausgang zählt erst mit einem kohärenten, bestätigten RSCP-Write samt frischem POWER_SETTINGS-Readback oder einem eindeutig beibehaltenen kanonischen Readback. Unterdrückte Sollwechsel und unbestätigte Teil-Writes bleiben `EVIDENCE_LIMIT`; echte Ausgangswechsel sowie Veto-/Pfadkonflikte bleiben sichtbar. Ein kurzer einzelner Plausibilitäts-Guard erscheint nur als Datenqualitätshinweis.
- **Historie respektiert die Leistungs-Deadband:** Ein fachlicher Wechsel der Speicher-Ausführungsklasse bleibt sofort sichtbar. Kleine Sollwertschritte innerhalb der bestehenden 500-W-Grenze erzeugen dagegen keinen zusätzlichen persistenten Historieneintrag; bestätigte reale Ausgangswechsel werden weiterhin unabhängig erfasst.
- **Ein Frontendvertrag:** Quell- und minifizierte JavaScript-Datei werden gemeinsam geprüft und über den regulären Update- und Rechteumfang ausgeliefert.

### ♨️ Luxtronik-Warmwasserstatus folgt dem realen Ablauf

- **Anforderung, Hydraulik und Verdichter getrennt:** Die Anzeige unterscheidet eine Warmwasseranforderung, bestätigte BUP-/WW-gebundene ZUP-Hydraulik, den gestarteten Verdichter, die gemessene 40-Hz-Zwischenstufe und das Erreichen der angeforderten Verdichter-Ziellast.
- **Keine Leistung aus Pumpensignalen erfunden:** BUP oder ZUP allein beweisen weder einen Verdichterstart noch volle Leistung. Fehlende, veraltete oder widersprüchliche Werte bleiben unbekannt. Die neue Stufenanzeige ist rein lesend und verändert weder Wärmebudget noch Sollwerte oder Schutzzeiten.

### 🔄 Erfolgreiches Update endet ohne nachgelagerten Shellfehler

- **Worker-Scope bleibt bis zur Bereinigung gültig:** Der reguläre Abschluss ruft die Bereinigung noch innerhalb der laufenden Funktion auf. Unter `set -u` entsteht danach keine Meldung `worker_cleanup_started: unbound variable` mehr.
- **Fehler- und Signalpfad bleibt erhalten:** Frühere Fehler und Signale werden weiterhin durch den bestehenden EXIT-Trap verarbeitet; Backup-, Rechte-, Rückfall- und Dienstprüfungen werden nicht gelockert.
- **Config-Lock bleibt nach Update und Speichern gültig:** Stable-Updater, Rechteprüfung und Web-Publisher verwenden für den festen Konfigurations-Lock denselben Eigentümer- und Modusvertrag. Wiederholtes Speichern von Ankerkurve, Heizstab-Automatik oder anderen V4-Werten endet dadurch nicht mehr nach einem ersten erfolgreichen Schreibvorgang mit `lock_metadata_invalid`.
- **Prüfen und Reparieren sind eindeutig getrennt:** „Nur Rechte prüfen“ liest ausschließlich. „System reparieren“ benennt vor dem Start ausdrücklich Backup, vollständigen Stable-Abgleich, Rechteprojektion, Dienstneustart und die mögliche erneute Installation derselben Version.
- **Lokales Git ist keine Root-Autorität:** Die Konsolen-Rechteprüfung darf Abweichungen der Checkout-Wrapper nur diagnostizieren. Root-eigene Launcher und `sudoers` werden ausschließlich innerhalb einer commitgebundenen Release-Transaktion ersetzt; außerhalb davon verweist die Prüfung auf Stable-Systemreparatur oder, bei defektem Root-Launcher, auf den veröffentlichten Bootstrap.
- **Web-Neustart ist kein Updatefehler:** Während der kontrollierten Apache-Unterbrechung zeigt die Oberfläche einmalig einen verständlichen Betriebsstatus statt wiederholter HTTP-502-Zähler. Der Installationscenter-Poller wartet wie das Dashboard bis zu zwei Minuten auf die Rückkehr und erklärt danach einen unbekannten Anzeigestatus, ohne den unabhängigen Systemjob fälschlich als fehlgeschlagen zu melden.
- **Abschluss gehört zum gestarteten Lauf:** Der root-eigene Dispatcher veröffentlicht für jeden neuen Systemjob erst nach vorbereitetem Protokoll und eindeutigem Startstatus eine zufällige Laufkennung. Dashboard und Installationszentrale akzeptieren Erfolg oder Fehler nur für genau diesen Lauf; ein alter globaler Abschluss kann nicht mehr als Ergebnis eines neuen Klicks erscheinen. Wechselt die Kennung während einer Statusabfrage, wird der gemischte Zwischenstand verworfen. Auch der erste Lauf ohne vorhandene Ausgangskennung bleibt eindeutig zuordenbar. Jede einzelne Statusanfrage besitzt zusätzlich ein festes Zeitlimit.
- **Root-Launcher bleibt vom Checkout getrennt:** Außerhalb des Release-Updaters prüft die Rechteprüfung den bereits installierten Service-Launcher ausschließlich auf root-eigene Metadaten sowie seine feste Aktions- und Dienstliste. Ein lokaler Entwicklungsstand kann weder einen falschen Root-Fehler erzeugen noch privilegierte Inhalte vorgeben.
- **Heizstab-Speichern meldet die wirkliche Phase:** Scheitert die Heizstab-Automatik bereits am Config-Lock, nennt die Oberfläche Fehlercode und unveränderten Bestand ausdrücklich; ein solcher Speicherfehler wird nicht als Defekt der eigentlichen Heizstabregelung ausgegeben.
- **Heizstab-Automatik liest kompatible Wahrheitswerte:** Manager, Heizstabseite und Konfigurationseditor unterscheiden echte JSON-Wahrheitswerte sowie die bereits projektweit zulässigen textuellen Ein-/Aus-Formen einheitlich. Eine manuell erzeugte, gültige V4-Konfiguration schaltet die Automatik dadurch weder unbeabsichtigt aus noch übergeht sie ein ausdrücklich gespeichertes `false`.
- **Reine Rechtereparatur ohne Update:** Die Installationszentrale kann Besitzer, Gruppe und Modus ausschließlich für die versiegelte Liste bekannter Produkt- und Laufzeitpfade korrigieren. Dieser Weg erstellt kein Vollbackup, ersetzt keine Inhalte und startet keine Dienste neu; unbekannte Dateien bleiben unangetastet.
- **Lokale Inhaltsänderungen werden vollständig gebunden:** Die reine Rechtereparatur korrigiert releasegleiche Einträge sofort und lässt lokal veränderte Dateien zunächst unangetastet. Deren vollständige Pfadliste wird mit Vertrags-Digest und Fingerprints an ein fünf Minuten gültiges Einmal-Token gebunden, das nur über stdin bestätigt werden kann. Die Stable-Systemreparatur besitzt unabhängig davon ihre eigene Zielrelease-, Dateilisten- und Fingerprintbindung und prüft sie nach Writer-Ruhe unmittelbar vor dem Dateiaustausch erneut.
- **Emergency-Latch bleibt über Update und Rückfall wirksam:** Ein aktiver Storage-Notfall-Latch hält den Storage Writer auch bei Zielstart, fehlgeschlagenem Update, Rücklauf auf eine ältere Unit und Neustart gesperrt. Der root-eigene systemd-Startschutz wird versionsunabhängig projiziert; ohne aktiven Latch bleibt der normale Startpfad unverändert.

## [5.4.4i] – 2026-08-31

### 🔄 Updateeinstieg bleibt auch unter lokalisierter Systemumgebung eindeutig

- **Locale-feste Sicherheitsprüfung:** Web-Launcher und Community-Bootstrap setzen vor allen steuernden Dateitypprüfungen eine feste C-Locale. Der über `systemd-run` gestartete Worker erhält dieselbe Umgebung ausdrücklich mit. Deutsch oder anders lokalisierte Ausgaben von `stat` können zulässige root-kontrollierte Dateien und Verzeichnisse dadurch nicht mehr fälschlich ablehnen.
- **Schutzgrenzen bleiben erhalten:** Eigentümer, Modus, Symlink-, Hardlink- und Pfadprüfungen werden nicht gelockert. Nicht reguläre, verknüpfte oder fremd kontrollierte Knoten bleiben vor dem Produktpfad gesperrt.
- **README bleibt Einstieg statt Versionsarchiv:** Die Startseite zeigt nur noch den aktuellen Releaseüberblick und verweist für die vollständige Historie auf Release Notes und Changelog. Der kopierbare Rettungsbefehl startet den Bootstrap nur, wenn der neue Download erfolgreich war.

### 🔋 Manuell erfasster Fahrzeug-SoC bleibt an Quelle und Profil gebunden

- **Echte Quellzeit statt Warnzustand:** Ein manuell gespeicherter Fahrzeug-SoC transportiert seinen ursprünglichen Aktionszeitpunkt und die kanonische Profilbindung bis in Live-Daten und Webanzeige. Er wird nicht durch Datei-, Abruf- oder Anzeigezeit künstlich verjüngt.
- **Eindeutigkeit vor Komfort:** Die Übernahme setzt genau ein passendes gespeichertes Profil sowie den aktuellen Wallbox- und Steckkontext voraus. Mehrdeutige, ungebundene, widersprüchliche oder nicht angeschlossene Zustände werden weiterhin nicht geraten. Eine eng gebundene Reparatur bekannter Altwerte erfindet weder Profil noch Zeit.
- **Nur Anzeige und Planung:** Die SoC-Korrektur liefert Lesewahrheit für Oberfläche und Planung; sie erzeugt keinen Lade- oder sonstigen Hardwarebefehl.

### 🚗 Wallbox-Ausgänge folgen wieder einem eindeutigen Vertrag

- **PV-Kurve hält das physische Minimum:** Eine bereits laufende Ladung in `PV-Kurve ruhig` wird bei einem kleinen Leistungsdefizit nicht allein durch die Watt-Schwelle beendet. Sie bleibt am physischen Mindeststrom, bis der bestehende Energiezähler den konfigurierten Wh-Rahmen verbraucht. Eindeutiger Netzbezug und harte Schutzgrenzen bleiben vorrangig.
- **Stopp ist am Ausgang endgültig:** Eine zentrale Prioritäts- oder Schutzentscheidung mit 0 A versiegelt Strom- und Phasenausgang für diesen Zyklus. Nachgelagerte Rampen, alte Phasenabsichten oder Treiberzustände können keinen positiven Restwert wiederherstellen.
- **EFY-Übergabe ohne erfundene Phasenbestätigung:** Die autonome Herstellerregelung wird getrennt von einem direkt kommandierbaren Phasenwechsel behandelt. Leistungsbilanz und elektrische Phasenreserve bleiben auseinandergehalten; eine physisch bestätigte einphasige Umschaltung wird nicht behauptet.
- **Ein Besitzer für die Stromstabilisierung:** Die zentrale Wallbox-Regelung führt den je Ladepunkt gebundenen Stromzustand. Nachgelagerte Legacy- oder Treiberrampen begrenzen ein bereits zentral entschiedenes Ziel nicht ein zweites Mal. Eine Erhöhung benötigt weiterhin frischen Gerätezustand, verfügbares Budget und alle Fahrzeug-, Netz- und Hardwaregrenzen.
- **Veraltete openWB-Phasenfolgen starten nicht neu:** Wird ein älterer Phasenwunsch durch eine aktuelle Stopp- oder Schutzentscheidung überholt, endet seine Sequenz sicher, ohne den Ausgang erneut zu öffnen. Die 480-Sekunden-Frist schützt weiterhin ausschließlich vor einem weiteren Phasenwechsel.

### ⚡ Flexible Verbraucher reservieren nur belegte Leistung

- **Laufende Last und Startwunsch getrennt:** Physisch laufende Verbraucher, ein gebundener Startvorgang und ein bloßer Startwunsch werden nicht mehr als dieselbe Dauerlast verrechnet. Eine inaktive Wärmepumpe reserviert dadurch nicht unbegrenzt Wallboxbudget.
- **Bestehender Schutz bleibt wirksam:** Reale Verbraucherleistung und ein aktuell gebundener Startvorgang bleiben geschützt. Speicher- und Wallboxpfad verwenden denselben zentralen Eigentümervertrag, statt dieselbe Leistung mehrfach zu reservieren oder freizugeben.
- **Pumpenvorlauf korrekt bilanziert:** Eine real gemessene Vorlaufleistung der Wärmepumpe zählt als aktuelle, nicht kommandierbare Last. Sie wird genau einmal vom verfügbaren Rahmen abgezogen, ohne daraus eine neue Startfreigabe abzuleiten.
- **Wärmepumpenstart nur vollständig finanziert:** Die zentrale positive Startfreigabe entsteht ausschließlich, wenn die gesamte erforderliche Startleistung zugewiesen ist. Signal- und Mindestlaufhaltezeiten bleiben davon getrennt im jeweiligen Wärmepumpenpfad erhalten.
- **Bestätigtes Signal überlebt den Prozessneustart:** Ein frischer positiver Aktor-Readback stellt ausschließlich die bereits laufende lokale Signalhaltezeit wieder her. Er sendet keinen neuen Befehl, ersetzt kein Wattbudget und bleibt dem Safety-Veto untergeordnet.
- **Wallbox-Unterdeckung bleibt steuerbar:** Reicht der gemeinsame Rahmen für eine laufende Wallbox zeitweise nicht aus, bleibt die Unterdeckung als eindeutiger Restbedarf sichtbar. Der Wallboxpfad kann dadurch weiterhin geordnet über Mindeststrom, Wh-Wächter, Phasenwechsel und erst zuletzt Stopp reagieren.

## [5.4.4h] – 2026-08-31

### 🔄 Update-Systemjob startet nachweisbar und meldet verständlich

- **Beidseitige Startbestätigung:** Dispatcher und Worker binden den Auftrag an dieselbe aktive systemd-Unit und MainPID. Ziel-Updater und Produktpfad beginnen erst, wenn beide Seiten den laufenden Job bestätigt haben. Der installierte Dispatcher löst auch Release und Download erst danach auf; der eigenständige Community-Bootstrap darf das private Zielrelease bereits vorher binden, führt es aber noch nicht aus.
- **Kein scheinbarer Erfolg nach bloßem Einreihen:** Der Aufruf wartet auf die tatsächliche Ausführung des Workers. Ein fehlgeschlagener oder nie angelaufener Systemjob wird mit konkretem Grund beendet, statt später pauschal „ohne eindeutige Erfolgsmeldung“ zu erscheinen.
- **Dauerhafte Frühfehler:** Ausgaben aus der frühen Worker-Phase landen von Prozessbeginn an im Updateprotokoll. Strukturierte Statuswerte bleiben mit den bisherigen numerischen Abschlusswerten kompatibel.
- **Start und Ausführung sauber getrennt:** Vor der beidseitigen Bestätigung gilt ein Abbruch nachweislich als unveränderter Startfehler. Nach Beginn der Ausführung behauptet die Oberfläche bei Signal, Prozessverlust oder unvollständigem Abschluss keinen unveränderten Zustand, sondern fordert ausdrücklich die Prüfung von Protokoll, Backup, Rücklauf und Abschlussstatus.
- **Regelung unverändert:** EMS-, Speicher-, Wallbox-, Wärme- und Direktvermarktungslogik erhalten durch dieses Wartungsrelease keine neue Entscheidung oder Hardwarewirkung.

## [5.4.4g] – 2026-08-31

### 💾 Schnellerer, verständlicherer und sicherer Updateweg

- **Keine redundanten Vollprüfungen:** Das verifizierte Vollbackup und seine ruhende Daten-Nachsicherung werden weiterhin vollständig geprüft, aber nicht mehr unmittelbar mehrfach über denselben Datei- und SHA-256-Bestand gelesen. Manifest, Backup-ID, Installationspfad und Dateigeneration bleiben bis zum Dateiaustausch gebunden.
- **Klare Betriebsphasen:** Weboberfläche und Protokoll unterscheiden Sicherung bei weiterlaufender Anlage, kurze kontrollierte Unterbrechung, Dateiaustausch/Rechte sowie Neustart/Funktionsprüfung. Gesamt- und Unterbrechungsdauer werden ausgewiesen; technische Details bleiben einsehbar, erscheinen aber nicht mehr als verwirrende doppelte Abschlussmeldungen.
- **Robustes Browser-Polling:** Eine erwartbare Apache-Unterbrechung bis 120 Sekunden beendet die Updatebeobachtung nicht. Der Updateauftrag läuft unabhängig vom Browser weiter und die Oberfläche öffnet Rohdetails automatisch nur bei einem Fehler.
- **Zielbestand drei plus drei:** Nach bestätigtem Wiederanlauf werden ungeschützte verifizierte Bestände auf höchstens drei System-Backup-Familien und drei Web-Sicherungen reduziert. Aktive Schutz- oder Recovery-Bindungen dürfen diese Zielgrenze vorübergehend überschreiten, ohne Updateabbruch oder erzwungene Löschung. Nicht verifizierbare oder unbekannte Bestände bleiben außerhalb der Rotation erhalten und werden eindeutig benannt.
- **Keine rekursiven lokalen Arbeitskopien:** Eindeutig verborgene lokale Backup- und Staging-Arbeitsverzeichnisse direkt im Installationswurzelverzeichnis bleiben auf dem System erhalten, werden aber weder in jedes Vollbackup kopiert noch bei einem Restore entfernt. Reguläre Produkt-, Konfigurations- und Datenpfade sowie gleich benannte Unterverzeichnisse bleiben vollständig im Sicherungsvertrag.

### 🗂️ Aufbewahrung von Konfiguration und Tageshistorie

- **Automatische Config-Snapshots begrenzt:** Die neuesten 20 eindeutig automatisch erzeugten kleinen Konfigurationsstände bleiben erhalten. Über **„Dauerhaft lokal sichern“** markierte, Migrations-, unbekannte und nicht sicher gebundene Bestände bleiben außerhalb dieser Rotation erhalten; eine offene Bereinigung wird im Konfigurationseditor sichtbar gemeldet.
- **30 Tage Detailhistorie mit Langzeit-Veto:** Minutengenaue Tagesdateien werden nur dann nach 30 Tagen entfernt, wenn genau dieses Datum bereits in der Langzeitdatenbank bestätigt ist. Fehlt dieser Nachweis, bleibt die Datei erhalten.
- **Kein Überschreiben vollständiger Tagesarchive:** Ein vorhandenes Archiv wird unter Dateisperre nur um eine bytegenaue Fortsetzung ergänzt. Identische oder vollständigere Bestände bleiben unverändert; kürzere, abweichende oder konkurrierend ausgetauschte Dateien werden nie ersetzt.

### 🚗 openWB Pro startet und wechselt Phasen wieder eindeutig

- **Strom zuerst, Phase bestätigt danach:** Ein positives Ladeangebot wird in der gerätekonformen Reihenfolge materialisiert. Nach bestätigtem Phasenziel und kurzer Geräteunterbrechung darf der Mindeststrom wieder angeboten werden; die persistente 480-Sekunden-Frist sperrt ausschließlich einen weiteren Phasenwechsel.
- **Wiederanlauf ohne alten Nullanker:** Ein manager-eigener temporärer 0-A-Anker, ein veralteter interner Stromshadow und eine nach Prozessneustart bereits bestätigte Phasengeneration können den nächsten sicheren 6-A-Start nicht mehr zirkulär blockieren. Stecksession, Zielphase, frischer Geräte-Readback, Budget und harte Schutzgrenzen müssen weiterhin zusammenpassen.
- **Begrenztes Fahrzeug-Wake-up:** Ein startbereites, aber noch stromloses Fahrzeug erhält bei unverändertem Stromangebot nur die eng begrenzten CP-Wake-up-Versuche. Ein alter Energiezähler oder Lademarker gilt nicht als aktuelle Ladeannahme; erst frischer Ladestatus beziehungsweise reale Leistung bestätigt den Start.
- **Manueller WB2-Start bleibt lokal:** Die Webaktion ändert nur Pause und Modus der gewählten Wallbox. Sie verlangt keinen leeren WB1-Plan mehr und zeigt typisierte Backendfehler statt der pauschalen Meldung „Network error“.
- **Phasenwahrheiten bleiben getrennt:** Zielphase, unter Last tatsächlich genutzte Phasen, laufende Umschaltsequenz und Restschutzzeit werden nicht miteinander verwechselt. Ein bereits bestätigtes identisches Ziel ist ein No-op.
- **Dreiphasiger PV-Start ohne falsches Zwischenziel:** Ein frisch und vollständig zentral finanziertes dreiphasiges PV-Budget darf unmittelbar das physische 3p-Mindestangebot tragen. Der normale Puffer für einen späteren Phasenwechsel erzeugt davor kein künstliches 1p-Ziel.
- **PV-Angebot bleibt batterieneutral verfügbar:** Ein zentral belegter, batterieneutraler PV-Sink bleibt trotz Prognose-Akkuvorrang für das Fahrzeug nutzbar; daraus entsteht weder Netz- noch Akkuentladefreigabe. Der Start-Hold gilt nur für das vollständig finanzierte physische 6-A-Minimum bei 1p oder 3p und erzeugt kein Zusatzbudget.
- **Einzelne Messwertstörung stoppt nicht hektisch:** Ein einzelner Grid-/PM-Glitch darf einen bereits bestätigten positiven Ausgang höchstens zehn Sekunden ohne neuen Hardwarebefehl halten. Eindeutiger Netzbezug, Schutz-Null oder eine anhaltende Störung gewinnen sofort beziehungsweise nach dem bestehenden Schutzvertrag.

### 🔋 Quellengebundener Fahrzeug-SoC

- **Messzeit statt Datei- oder Abrufzeit:** Bluelink, MQTT, Standard-openWB und openWB Pro transportieren den echten Fahrzeug-/Ereignisanker. Ein Timeout, Retain, Statusheartbeat oder erneutes Speichern verjüngt keinen alten SoC.
- **Ein Vertrag in allen Verbrauchern:** Planner, SoC-Tracker, Wallbox-Manager, Wärmemanager und Weboberfläche lehnen abgelaufene, falsch gebundene, explizit gesperrte oder unbestätigte Maschinenwerte gemeinsam ab. Fahrzeug-, Wallbox-, Steck- und Profilbindung müssen eindeutig sein.
- **Kompatibel ohne Truthiness-Fallen:** Ein echter Wert von 0 bis 100 Prozent bleibt gültig. Boolesche Werte, `NaN`, `Infinity`, Sentinelwerte und Werte außerhalb des Bereichs werden nicht als Prozentwert behandelt. Bekannte manuelle Altquellen bleiben nur mit expliziter Quelle, echtem Aktionszeitpunkt und ohne Veto kompatibel.
- **Mehrfahrzeugbetrieb bleibt eindeutig:** Fallbacks über Namen oder alte Sessions greifen nur bei genau einer passenden Identität. Gleiche Namen und ungebundene Mehrfachprofile werden nicht geraten.

### 📈 Standardprognose und Direktvermarktung bleiben gemeinsam lesbar

- **Standardkurven verschwinden nicht:** Eine unvollständige, `actions_only`- oder fail-closed DV-Trajektorie blendet Standard-PV, Standard-SoC und die PV-kWh-Tagessummen weder im Hauptdiagramm noch im Ladekurvenfenster aus. Nur eine vollständige kanonische DV-Trajektorie darf die DV-SoC-Linie übernehmen.
- **Kanonische Headroom-Bindung:** Speicherplatzfenster verwenden eine aus Aktion, Start, Ende und Grund gebildete Policyfenster-ID. Preisplateau- oder Marktfensterkennungen bleiben Provenienz und können die Regelbindung nicht ersetzen.
- **Richtige Timeline-Struktur:** Forecast- und Tagesaggregation lesen Timeline und Planmetadaten aus ihren kanonischen Strukturen. Die DV-SoC-Anzeige bleibt eine reine Backend-Projektion ohne Browserentscheidung oder zusätzlichen Hardwarebefehl.
- **E3/DC-DC bleibt getrennt von Zusatz-AC:** Ein E3DC-only-Ladeziel verwendet ohne eigene ausdrücklich freigegebene AC-Speicherroute keine Erzeugung eines Zusatzwechselrichters als internen DC-Laderahmen.

## [5.4.4f] – 2026-08-29

### 🚗 PV-Kurve startet mit belegtem Überschuss

- **Einphasige Fahrzeuge starten ohne unnötige Verzögerung:** Im Modus `PV-Kurve ruhig` wird belegter physischer PV-Überschuss bereits vor der sanften Anfahrrampe berücksichtigt. Ein startbereites einphasiges Fahrzeug bleibt dadurch nicht allein wegen dieser Rampe unter seiner Mindestleistung.
- **Batterieneutraler PV-Anteil bleibt erhalten:** Der separat belegte batterieneutrale PV-Anteil wird in der ruhigen PV-Kurve nicht erneut durch einen bereits von der Speicheraufnahme beeinflussten Netzpunktwert verkleinert. Eine zentral freigegebene einphasige Ladung wird dadurch nicht allein von diesem zusätzlichen Filter unter die Mindestleistung gedrückt.
- **Schutzdeckel bleiben unverändert:** Speicherbudget, physischer Überschuss, gemeinsames Wallboxbudget sowie Hausanschluss-, Fahrzeug- und Hardwaregrenzen begrenzen die Freigabe weiterhin. Die Korrektur erzeugt weder eine Netzladefreigabe noch eine zusätzliche Batterieentladefreigabe.
- **Kein falscher 0-kW-Zwischenstand:** Der Manager bindet das sichtbare Wallboxbudget an Regelzyklus, Modus und Revision. Ein unvollständiger Übergangssatz erscheint als `--` statt als reale Null; ein bestätigtes Sicherheits-, Stopp- oder Regelbudget von `0 kW` bleibt dagegen sofort sichtbar. Alte Payloads ohne den neuen Vertrag bleiben darstellbar und blenden höchstens den ersten unerklärten Nullsatz nach einem positiven Budget aus.

### 🖥️ Eindeutige Wallbox- und Speicheranzeige

- **Keine erfundene zweite Wallbox:** Die Gerätefamilie `Multi` gilt nicht mehr als Beleg für zwei Ladepunkte. Ein vorhandenes leeres oder ausdrücklich abgeschaltetes WB2-Typfeld verhindert jetzt auch intern Discovery, Instanziierung, Planung und Speicheranrechnung der zweiten Wallbox. Fehlt das Feld in einer echten Altinstallation vollständig, bleibt die bisherige Dual-openWB-Autoerkennung kompatibel erhalten.
- **Legacy-Erkennung bleibt eindeutig und flüchtig:** Die Autoerkennung bindet WB2 nur bei genau zwei verschiedenen positiven Ladepunkt-IDs, frischer direkter Bestätigung und zwei verschiedenen physischen Ausgängen. Drei oder mehr Ladepunkte bleiben als mehrdeutig gesperrt. Der bestätigte Runtime-Vertrag erreicht Speicherregelung und Plantransaktion, wird aber niemals in die Anlagenkonfiguration geschrieben.
- **Keine doppelte Leistungsanrechnung:** Meldungen mit derselben gebundenen physischen Ausgangsidentität werden nur einmal gezählt. Verschiedene reale Ausgänge bleiben auch bei einer beobachtenden zweiten Rolle vollständig in der gemessenen Gesamtleistung enthalten.
- **Veralteter Fallback bleibt topologieneutral:** Während eines kurzen Anzeige-Rückfalls dürfen zuletzt plausible Messwerte weiter sichtbar bleiben, aber ein zwischengespeicherter Typ erzeugt keine zusätzliche Wallboxkarte.
- **Speicherplan und Direktvermarktung klar getrennt:** Fehlende, zu kurze, ungültige oder nicht zum aktuellen Plan passende SoC-Prognosen werden als solche benannt und nicht als scheinbar gültige Kurve dargestellt. Wenn die Direktvermarktung die klassische Prognose bewusst ersetzt, zeigt die Oberfläche den geplanten, angeforderten oder bestätigten Zustand der Aktion. „Bestätigt wirksam“ setzt einen kanonischen, konsistenten Effektvertrag mit exakt derselben aktuellen Planrevision und passendem Effektstatus voraus; sonst bleibt die Wirkung unbelegt.

### ☀️ Solarerzeugung vollständig summiert

- **Summenpunkt auf Desktop und Mobil:** Der gemeinsame Energiefluss rendert den Erzeugungs-Summenknoten samt Leitungen immer als verborgenes Skeleton. Sobald Konfiguration, persistierte Topologie oder frische Live-Evidenz einen Zusatzwechselrichter belegt, wird er ohne Seitenneuladen in beiden Ansichten eingeblendet.
- **Kompatible Alt-Payloads ohne Doppelzählung:** Fehlt das neue Validitätsfeld, gilt eine externe Erzeugung nur bei einer kohärenten positiven Bilanz `Gesamt = E3/DC-PV + Zusatz-WR` als Topologieevidenz. Die Summe verwendet den bereits gelieferten Gesamtwert und addiert den externen Anteil nicht ein zweites Mal.
- **Layouts bleiben stabil:** Dynamische Direkt- und Aggregatpositionen verhindern Überlagerungen. Bereits gespeicherte Nutzerpositionen werden nicht überschrieben; ein verborgenes optionales Skeleton beeinflusst die automatische Verteilung nicht.

### 🔄 Rechte der erhaltenen PV-Topologie

- **Gemeinsame Lesbarkeit bleibt erhalten:** Der Ziel-Updater normalisiert die beibehaltene Datei `external_pv_topology.json` auf den Installationsnutzer, die Webgruppe und den Modus `0664`. Die übrigen Rechteverträge werden dadurch nicht gelockert.

### 🔄 Lesbarer Live-Produktbaum

- **Privates Staging bleibt privat:** Der heruntergeladene Release-Checkout bleibt während der Vorbereitung `root`-eigen und mit `0700`/`0600` geschützt. Beim Dateiaustausch werden diese privaten Quellmodi nicht mehr in den betriebenen Produktbaum übernommen.
- **Ein gemeinsamer Update-Lock ohne Altbestandsfalle:** Direkter Ziel-Updater und Installationszentrale verwenden `/run/lock/e3dc-control/update.lock`. Sichere root-eigene Altmodi `0755`/`0644` werden vor jeder Produkt- oder Dienständerung auf `0700`/`0600` normalisiert. Unsichere Knoten stoppen kontrolliert vor der Mutation; ist der Lock belegt, fordert die Oberfläche zum Warten auf.
- **Explizite Live-Rechte:** Produktverzeichnisse werden als Installationsnutzer und Webgruppe mit `0755` veröffentlicht, normale Produktdateien mit `0644` und Startskripte mit Interpreterzeile mit `0755`. Die spezielleren Rechte für Konfigurationen, Zugangsdaten und Laufzeitdaten werden anschließend unverändert wiederhergestellt.
- **Installationszentrale real geprüft:** Vor dem Dienststart müssen die PHP-Pfadauflösung und die Installer-Importkette in einer bereinigten Umgebung als `www-data` exakt den gebundenen Installationspfad lesen können. Ein Fehler führt kontrolliert in den bestehenden Rücklauf statt zu einem scheinbar erfolgreichen Update mit unlesbarer Installationszentrale.
- **Alte Pfadvarianten bleiben ohne globale Rechteöffnung unterstützt:** Direkte und verschachtelte Home-Installationen sowie `/opt`-Installationen bleiben zulässig. Owner-private, nicht-setgid Vorfahren bindet der Zielcode eng an die Webgruppe und ergänzt nur deren Traversierrecht; eine vorhandene gezielte POSIX-ACL für `www-data` wird akzeptiert. Gemeinsam genutzte oder setgid Vorfahren werden ohne diese ACL vor der Produktmutation mit konkreter Anleitung gesperrt; `Other-Execute` wird nie automatisch gesetzt.

### 💾 Zielbestand von drei Backup-Generationen

- **Drei Systemfamilien und drei Web-Sicherungen:** Der Zielbestand beträgt maximal drei automatisch verwaltete System-Backup-Familien und separat maximal drei Web-Installer-Sicherungen. Eine ruhende Daten-Nachsicherung gehört zu ihrem Vollbackup und belegt keinen zusätzlichen Familienplatz.
- **Schutz zählt innerhalb der Grenze:** Das neue Backup und ein aktuell gebundener Rückfallstand zählen zu den drei Plätzen und werden niemals erzwungen gelöscht. Nach einem bestätigten Update wird die nur für den Rücklauf benötigte ruhende Nachsicherung sicher und vollständig gebunden entfernt.
- **Kein Abbruch wegen mehrerer Schutzbackups:** Schutzbindungen dürfen den Zielbestand vorübergehend überschreiten. Ungeschützte Altbestände werden soweit sicher möglich entfernt; die offene Zielgrenze bleibt sichtbar und wird beim nächsten sicheren Wartungslauf erneut angewendet. Fremde, unvollständige oder nicht verifizierbare Verzeichnisse bleiben unangetastet.
- **Rückweg vor erzwungener Bereinigung:** Kann die ruhende Nachsicherung nach dem bestätigten Update nicht erneut eindeutig zugeordnet und entfernt werden, bleibt sie erhalten und der Abschluss meldet eine Warnung. Die Drei-Generationen-Grenze senkt den dauerhaften Speicherbedarf, nicht die vollständige Schreibmenge eines einzelnen Updates.

### ♻️ Luxtronik-Warmwasser bleibt am Budget gebunden

- **55-°C-Freigabe endet nach Budgetverlust:** Ein direkter PV-, Pre-Dump- oder Preis-Boost bleibt während der bestehenden Signalhaltezeit und der konfigurierten Defizitfrist stabil. Fehlt danach weiterhin ein startfähiges Budget, wird ausschließlich das Warmwasserziel auf den aktiven Timerwert beziehungsweise die normale Luxtronik-Regelung zurückgegeben.
- **Heiztakt ist kein Warmwasserlauf:** Nur physisch belegte Warmwasser-Evidenz schützt einen begonnenen WW-Zyklus. Ein laufender Heizverdichter verlängert die 55-°C-Freigabe nicht; unbekannte oder widersprüchliche Zustände werden konservativ nicht blind beendet.
- **Kein Wiederanlauf aus einer alten Entscheidung:** Nach einer bestätigten Rücknahme öffnet erst ein frisches, zur aktuellen Wärmeanfrage gehörendes Folgebudget den direkten Boost erneut.

### 🏠 Matter-Kopplung transaktionsgebunden zurücksetzen

- **Ein bestätigter Webweg für Bare Metal und Docker:** Eine bestehende Matter-Kopplung kann in der Matter-Seite ausdrücklich zurückgesetzt werden. Die Weboberfläche löscht keine privaten Fabric-Daten selbst, sondern übergibt einen eng gebundenen Auftrag an den vorhandenen privilegierten Wrapper beziehungsweise den Container-Startwächter.
- **Wiederanlauf nur nach aktueller Freigabe:** Bare Metal startet den zuvor aktiven Dienst erst nach einem erneuten Binden von Konfiguration, Unit-Zustand sowie Eigentümer- und Gruppenvertrag. `matter_bridge` muss weiterhin aktiv, die Unit aktiviert beziehungsweise laufzeitaktiviert, startbar und noch `inactive/dead` sein. Nutzer-`Aus` gewinnt; jeder Resetfehler nach dem Stop lässt Matter gestoppt.
- **Reservierter Namensraum bleibt privat:** Ein vollständig geschriebener Marker wird zuerst in einer zufälligen privaten `.matter-storage-reset-stage-<32 Kleinhexzeichen>` vorbereitet und erst dann ohne Überschreiben als feste Prepare-Phase veröffentlicht. Zufällige Stage-Reste sind unverbindlich und werden niemals gesucht, fortgesetzt oder gelöscht. Nur feste Prepare-, Quarantäne- und Receipt-Namen sind markergebundene Transaktionsautorität; das Parent-Receipt wird WAL-artig als zweiter Name desselben Marker-Inodes veröffentlicht. Allgemeine Update-, Rechte- und HA-Läufe schützen auch den reservierten Stage-Präfix. Symlinks, fremde Mounts, Rootaustausch und Identitätsdrift bleiben fail-closed.
- **Nur eigene Transaktionen werden fortgesetzt:** Ausschließlich ein passender Marker autorisiert einen weiteren Löschschritt. Eine unmarkierte oder fremd markierte Namenskollision bleibt vollständig unangetastet und wird mit einer konkreten Prüf- und reversiblen Umbenennungsanweisung gemeldet.
- **Keine geratene Rechte-Reparatur:** Der Reset verändert keine beliebigen historischen Besitz- oder Modusfehler. Solche Bestände werden zuerst über das reguläre Update beziehungsweise die Rechte-Reparatur normalisiert und erst danach bewusst zurückgesetzt.
- **Sicher wiederholbar statt halb gelöscht:** Nur der Marker an einem festen Transaktionsnamen bindet den erreichten Stand. Bei Zeitlimit, Neustart oder Teilfehler setzt ein weiterer bestätigter Versuch ausschließlich diesen belegten privaten Vertrag fort; zufällige Stage-Reste, Pairingdatei und Docker-Auftrag gelten nicht als Löschfreigabe.
- **Plattformgerechte Anzeige:** Im Docker-Kontext zeigt die Matter-Seite den Auftrag und den Container-Neustart, aber keine widersprüchliche Bare-Metal-systemd- oder Installationsmeldung.
- **Docker bleibt altkompatibel:** Ein versionierter Resetauftrag wird nur von einem dazu fähigen Image verarbeitet. Ältere Images ohne diesen Vertrag starten weiter mit ihrer bisherigen Storage-Härtung und verbrauchen den neuen Auftrag nicht versehentlich.

### 🚗 Netzbezug ohne unnötigen Wallbox-Stopp

- **Regelträgheit wird gedämpft:** Gewöhnlicher Netzbezug führt zuerst zu einer zügigen Absenkung auf den physischen Mindeststrom. Erst der gemeinsame Wh-Integralvertrag darf anschließend einen Phasenwechsel von drei auf eine Phase beziehungsweise einen Stopp freigeben.
- **Kein direkter 0-A-Nebenweg:** Ein errechnetes Ziel unterhalb des Mindeststroms darf die Mindeststrom-/Wh-Sequenz nicht mehr über einen zweiten Treiberpfad umgehen. Nutzer-`Aus`, Hausanschluss-, Reserve-, Daten- und Hardware-Schutzgrenzen bleiben davon getrennt und wirken weiterhin sofort.
- **Akku-Unterstützung bleibt budgetgebunden:** Ein kurzer Leistungsfehlbetrag beendet eine laufende PV-Kurvenladung nicht allein, wenn der zentrale Speichervertrag diesen Anteil aktuell freigibt. Ohne belegtes Budget wird keine Batterieentladung erfunden.

### 📈 Lückenloser, rein lesender DV-Fahrplan

- **Zusammenhängende Zeiträume statt Viertelstundenflut:** Semantisch gleiche, direkt angrenzende Hausversorgungs- und Marktzeiträume werden in der Anzeige verbunden. Preis-, Verkaufs-, Reserve-, Budget- und Vertragsgrenzen bleiben als echte Trenner sichtbar.
- **Planlücken bleiben sichtbar:** Fehlende, überlappende oder nicht freigegebene Aktionsverträge werden als `EVIDENCE_LIMIT` ausgewiesen und nicht still als Hausversorgung ergänzt. Nicht freigegebene Verkaufskandidaten erzeugen keinen Hardwarebefehl.
- **Standardprognose bleibt erhalten:** PV-Ertrag, Standard-SoC und Tagessummen werden auch bei aktiver Direktvermarktung weiter angezeigt. Die zusätzliche DV-SoC-Linie ist ausschließlich eine Backend-Projektion geplanter Fenster; Browser und PHP berechnen keine eigene Speicherwirkung.
- **Exakte Restdauer im laufenden Slot:** Wird die Projektion im aktuellen Viertelstundenfenster am Live-SoC neu gebunden, integriert sie nur vom Erzeugungszeitpunkt bis zum Slotende. Zukünftige Slots bleiben exakt 900 Sekunden lang. Auswahl, Ausführbarkeit, Befehlsfreigabe und Hardwarewirkung bleiben für diese Anzeige aus.

## [5.4.4e] – 2026-08-26

### 🔄 Webupdate auf Systemen mit RAM-Disk

- **Produktive RAM-Disk korrekt erkannt:** Das Webupdate akzeptiert das exakt bestätigte `tmpfs` unter `/var/www/html/ramdisk`. Eine ausdrücklich in der Release-Löschliste benannte Altdatei wird fd-gebunden innerhalb dieses eigenen Mounts entfernt. Andere fremde oder nicht bestätigte Mounts bleiben weiterhin vom Dateiaustausch ausgeschlossen.
- **Verlässlicher Rücklauf nach einem Projektionsfehler:** Schlägt der Releasewechsel nach dem Dienststopp fehl, werden die bekannten Rechte von `data`, `logs`, `tmp` und `ramdisk` vor dem Neustart des vorherigen Dienstsatzes wiederhergestellt.
- **Kein zusätzliches Zeit-Endgate:** Master und Slave übergeben zuvor aktive und aktivierte Regelungsdienste wieder an den HA-Manager. Shadow-Systeme sowie zuvor aktive, aber deaktivierte Dienste werden direkt wiederhergestellt. Eine feste 30-Sekunden-Frist blockiert den Rücklauf nicht.
- **Regelung unverändert:** Gegenüber 5.4.4d wurden ausschließlich der Ziel-Updater und die Versions-/Betriebsdokumentation geändert.

## [5.4.4d] – 2026-08-25

### 🔄 Git-unabhängiges Update mit kurzer Unterbrechung

- **Der Ziel-Updater führt den gesamten Wechsel aus:** Vollbackup, kurze ruhende Daten-Nachsicherung, Releaseprojektion, Reparatur bekannter Rechte und Dienstneustart stammen aus dem heruntergeladenen Zielrelease. Nutzer-`.git`, lokale Produktänderungen, fehlende Produktdateien und historische Rechte sind keine vorgelagerten Updateblocker.
- **Web-Übergang aus 5.4.4a bis 5.4.4c:** Auch ältere Launcher, die nur den commitgebundenen Einzel-Bootstrap und noch nicht alle späteren Übergabeparameter liefern, erreichen den aktuellen Ziel-Updater. Dieser lädt und bestätigt den vollständigen Releasebaum selbst; der bisherige manuelle Rettungsbefehl ist für diese drei veröffentlichten Web-Einstiege nicht mehr nötig.
- **Abhängigkeiten vor dem Stopp:** Eine neue Ziel-Pythonumgebung und ausgewählte optionale Paketabhängigkeiten werden bei laufenden Diensten vorbereitet. Das bisherige `venv` bleibt unangetastet; Konflikte fremder System-Python-Pakete blockieren das Update nicht.
- **Abbrüche führen zur Lösung:** `ENOSPC`, `EROFS`, `EACCES` und mehrere gleichrangige Installationen nennen eine konkrete Prüf- und Fortsetzungsanweisung. Bei mehreren Instanzen wird keine geraten.
- **Kein grüner Abschluss mit gestopptem Zusatzdienst:** Kann ein vor dem Wechsel aktiver, an diese Installation gebundener Beobachterdienst anschließend nicht wieder starten, bleibt der bestätigte neue Release installiert, aber der Auftrag endet mit Dienstname und konkretem `journalctl`-Befehl statt mit einer falschen Erfolgsmeldung.
- **Rechte-Reparatur folgt demselben Vertrag:** Der sichtbare Rechte-Button startet den root-eigenen Backup-/Updateauftrag. Modus 5 akzeptiert den privaten Standard `02770` und den ausdrücklich gewählten Kompatibilitätsmodus `02775`.

### 🖥️ Bestätigte WebUI-Aktionen

- **Keine falschen Erfolgsmeldungen:** Alle sichtbaren zustandsändernden Webaktionen verlangen Anmeldung und CSRF-Schutz und werten HTTP-Status, Antwortinhalt und Teilfehler aus. Ein blinder Reload kann einen Fehler nicht als Erfolg verdecken.
- **Konfiguration atomar bestätigt:** Hauptspeichern, Import, Rückfall, Schnellschalter, Energiefluss und Wallbox-/Fahrzeugwerte verwenden einen gemeinsamen Backup-, Schreib-, Readback- und Cachevertrag. Ein fehlgeschlagenes Backup oder Schreiben verändert die Konfiguration nicht; ein nachträglicher Cachefehler wird zurückgerollt und nie grün gemeldet.
- **Erweiterte Wallbox-Ansicht repariert:** Die doppelte, fehlerhaft verschachtelte Fahrzeugzuordnung aus 5.4.4c wurde entfernt. Reserve, Fahrzeugprofile und Ladeplanung stehen wieder in genau einer balancierten Karte, ohne kollabierende oder überlagerte Felder.
- **Klare Beweisgrenze:** Geprüft ist der Softwarevertrag dieser Aktionen; das Release behauptet nicht, dass jeder erreichbare physische Aktor im Feld betätigt wurde.

### 🏠 HA und Bluelink

- **HA-Lease nur bei exakter Identität:** Ein Neustart übernimmt eine bestehende Lease nur bei passender Knotenrolle und passender Peer-Bindung. Abweichende oder mehrdeutige Kontexte bleiben gesperrt.
- **Eindeutige Bluelink-Konfiguration:** Ausdrücklich vorhandene aktuelle Felder haben Vorrang; ein bewusst leerer oberster Token wird nicht durch einen älteren Fallback ersetzt. Ein fehlender Token erzeugt nur eine einmalige ruhige Information.

### 🚗 Statische Hausanschlussgrenze der Wallboxen

- **Gemeinsames Limit in allen managergeführten Modi:** Hausabsicherung und Wallbox-Reserve begrenzen das gemeinsame Ladeziel phasenbezogen. Optionale Phasenwerte werden berücksichtigt; bei unbekannter einphasiger Zuordnung gilt der ungünstigste Fall. In `Aus / autonom` muss die Wallbox- oder Fahrzeugprofilgrenze den Hausanschluss absichern, weil E3DC-Control dort keine Strombefehle mehr sendet.
- **35 A als konservativer Standard:** Fehlt `grid_max_amps` oder ist der Wert leer, gelten 35 A je Phase. Ein ausdrücklich ungültiger Wert wird nicht still ersetzt, sondern sperrt die aktive Wallboxregelung mit einer konkreten Korrekturanweisung.
- **Phasenvektor statt Gleichteilung:** Mehrere Ladepunkte teilen den tatsächlich konfigurierten Phasenrahmen. Bei 40 A verfügbarem Budget können eine 16-A- und eine 32-A-Wallbox beispielsweise 16 A und 24 A erhalten; eine allein aktive 32-A-Wallbox bleibt nicht künstlich halbiert.
- **Keine erfundene dynamische Stromreserve:** Die konfigurierte Reserve deckt andere Verbraucher statisch ab. Mangels echter PCC-Phasen-RMS-Messung bleibt `P/230` rein diagnostisch und darf keine zusätzliche Wallboxleistung autorisieren.
- **Fahrzeugprofil bindet die Lastphasen:** Ein ausdrücklich ausgewähltes einphasiges Fahrzeug wie der Honda e wird auch an einer festen dreiphasigen E3/DC-Wallbox mit einer einphasigen Mindestleistung von 1.380 W geführt. Ein bloßer Zahlenwert, eine Zielphase oder ein unbekanntes Fahrzeug erzeugen dagegen keine 1p-Freigabe; dann gilt konservativ die Wallboxtopologie.
- **Anhebung von `wbminsoc` wirkt während der Ladung:** Wird der Mindest-SoC über den aktuellen Speicher-SoC angehoben, endet die Akku-Unterstützung im selben Regelzyklus. Eine laufende Ladung darf nur mit dem batterieneutralen PV-Budget weiterlaufen, wird nötigenfalls abgesenkt und unterhalb der physikalischen Mindestleistung gestoppt; alte Holds dürfen sie nicht wieder öffnen.
- **Kein Strom ohne autorisiertes Leistungsbudget:** Preisfenster, Grundlademodus, Priorität und Hausanschluss-Phasenvektor steuern nur Reihenfolge und Obergrenzen. Bei 0 W autorisiertem Gruppenbudget bleibt jeder aktiv geregelte Ladepunkt bei 0 A; weder 6-A-Mindeststrom noch Maximalstrom werden aus einem Modusflag erzeugt.
- **Start-Hold nur vollständig finanziert:** Ein kurzer Fehlbetrag zur Mindestleistung darf ausschließlich aus gleichzeitig verringerter Speicherladung oder einer ausdrücklichen Batterie-Freigabe stammen. Teilfinanzierte oder nur behauptete Holds starten keine Wallbox.

## [5.4.4c] – 2026-08-25

### 🔄 Git-unabhängiges Update und Same-Version-Reparatur

- **Der veröffentlichte Ziel-Updater entscheidet:** Der vorhandene Produktbaum und sein `.git`-Verzeichnis sind keine Updateautorität mehr. Lokale Produktänderungen, fehlende Dateien, falsche Rechte und eine alte oder beschädigte Git-Fläche werden nach dem Backup durch den Releasebestand ersetzt beziehungsweise repariert.
- **Vollbackup und ruhende Daten-Nachsicherung:** Das vollständige Backup entsteht bei laufenden Diensten. Anschließend werden die betroffenen Dienste genau einmal kurz gestoppt und die nun ruhenden, während des Backups noch veränderlichen Daten nachgesichert, bevor Produktdateien, Rechte, Core-Units und die root-eigenen Launcher direkt ausgetauscht werden.
- **Keine alte Finalizer- und Bootblock-Kette:** Der normale Updatepfad benötigt weder einen Ziel-Updater auf demselben Produkt-Dateisystem noch den bisherigen Release-Finalizer oder einen persistenten Recovery-Bootblock. Nach dem Austausch werden die benötigten Dienste neu gestartet und der installierte Stand geprüft.
- **Kein gemischter Fehlerstand:** Ein alter C++-Regler oder ein belegter abgelöster Hardware-Writer wird beim kurzen Dateiaustausch zunächst nur gestoppt und erst nach bestätigtem Zielstand deaktiviert. Scheitert der Wechsel vor der ersten Produktmutation, startet der exakt zuvor aktive Dienstsatz wieder. Scheitert er nach begonnener Produktmutation, stellt der Updater zuerst das Vollbackup und anschließend die neuere ruhende Daten-Nachsicherung wieder her; erst danach wird ebenfalls exakt dieser Vorzustand gestartet. Nach bestätigtem Zielstand gibt es keinen verspäteten Rückfall.
- **Keine HA-Zusatzbedingung im Einzelbetrieb:** Normale Standalone-Dienste erhalten weder ein HA-Starttor noch eine Abhängigkeit von `e3dc-ha.service`. Nur Master, Slave und Shadow erhalten den zu ihrer Rolle gehörenden Owner-Lease-Schutz. Eine aus dem Release neu angelegte Rollenunit wird rebootfest aktiviert, eine bereits vorhandene und bewusst deaktivierte Rollenunit bleibt aus.
- **HA-Neustart ohne Lease-Wartezeit:** Beim Releasewechsel wird der Rollenmanager vor seinen verwalteten Diensten gestoppt. Sobald die exklusive lokale Sperre den alten HA-Prozess sicher ausschließt, darf sein Nachfolger die noch nicht abgelaufene Lease desselben Knotens, derselben Rolle und desselben Peers unmittelbar übernehmen – auch wenn der Peer während dieses kurzen Neustarts nicht erreichbar ist. Das gilt ebenso für die Fortsetzung eines bereits aktiven Slave-Failovers; ein inzwischen aktiver Peer stoppt die lokalen Schreiber weiterhin sofort. Fremde, abgelaufene oder abweichende Kontexte bleiben fail-closed. Ein zuvor aktiver Master gilt erst bei gültiger Schreiberfreigabe und nach dem stabilen Wiederanlauf seines bisherigen Dienstsatzes als aktualisiert.
- **HA-Sync mit privatem Datenverzeichnis:** Die Modus-5-Schutzprüfung folgt dem tatsächlich konfigurierten Datenverzeichnis-Modus. Der sichere Standard `2770` wird ebenso korrekt akzeptiert wie der bewusst gewählte Kompatibilitätsmodus `2775`; ein passender Altmodus ohne Setgid-Bit wird gezielt auf den jeweiligen Sollmodus angehoben. Unsichere Besitzer, Gruppen, Links oder Dateimodi bleiben gesperrt.
- **Alte Wärmepumpen-Unit wird vollständig übernommen:** Ein zuvor aktiver oder aktivierter `wp-manager.service` wird auf `energy_manager.service` migriert. Der neue Dienst wird projiziert und übernimmt den bisherigen Start-/Enable-Zustand; erst nach bestätigtem Zielstand wird die alte Unit deaktiviert.
- **Downloadfehler mit direkter Lösung:** Fehler beim Anlegen des privaten Releaseordners oder beim einzigen GitHub-Download nennen den unveränderten Systemzustand und einen kopierbaren Prüf- beziehungsweise Wiederholungsbefehl.
- **Reparatur auch ohne neue Version:** Derselbe Stable-Stand kann erneut installiert werden. Die Updateanzeige vergleicht ausschließlich die installierte `VERSION` mit dem neuesten Stable-Release und ist rein informativ; ein fehlgeschlagener Check oder dieselbe Version blockiert den Start nicht.
- **Einmalige Brücke für einen defekten Alt-Launcher:** Kann ein bereits installiertes 5.4.4b-System den neuen Ziel-Updater noch nicht erreichen, genügt einmalig die portable Datei `e3dc-update-bootstrap` mit `sudo /bin/sh ./e3dc-update-bootstrap`. Danach ist der neue Launcher Bestandteil der Installation.

### ⚡ Unveränderte Regelung

- 5.4.4c ändert gegenüber 5.4.4b keine EMS-, Speicher-, Wallbox-, Wärmepumpen-, Direktvermarktungs- oder Hardwarelogik.

## [5.4.4b] – 2026-08-24

### 🔄 Universelles Update mit kurzer Betriebsunterbrechung

- **Ein gemeinsamer Einstieg für alte und veränderte Installationen:** Weboberfläche, Konsole, Installer-Menü und die einzelne Community-Datei `e3dc-update-bootstrap` starten denselben aktuellen Ziel-Updater. Eine laufende Einzelinstanz wird aus ihrem Dienst gebunden; ein abweichender Benutzername, Installationsordner, fehlende Dateien, frühere Rechte oder lokale Produktänderungen sind keine vorgelagerte Updateautorität mehr. Mehrere gleichrangige Instanzen werden angezeigt und nicht geraten.
- **Backup vor dem kurzen Dienststopp:** Der Zielstand und die tatsächlich zu sichernden Produkt-, Konfigurations- und Betriebsdaten werden zuerst geprüft und gesichert. Erst für die abschließende Datei-, Rechte- und Unit-Projektion werden die Writer gestoppt; nach Healthcheck und bestätigtem Wiederanlauf wird der Startschutz entfernt.
- **Belegter Rückweg statt unverständlichem Abbruch:** 5.4.4b erkennt exakt gebundene, bereits abgeschlossene Sicherheitsreste aus 5.4.4 und 5.4.4a und darf nur deren eigenen Rest bereinigen. Ein ausstehender, fremder oder widersprüchlicher Zustand bleibt fail-closed. Abbrüche nennen Ursache, Systemzustand, Ziel und genau den nächsten sicheren Diagnose- oder Reparaturbefehl.

### 🐳 Docker-Update und Rückfall

- **Bestehende Docker-Installationen werden auf dem Host aktualisiert:** Der Compose-Helfer unterstützt den gebundenen Wechsel älterer Images auf 5.4.4b, prüft Image-ID, OCI-Version und Laufzeitgesundheit und hält persistente Volumes unverändert.
- **Kandidat und Rückfall bleiben getrennt:** Scheitert Download, Start oder Healthcheck, wird der fehlerhafte Kandidat gestoppt und der belegte Ausgangsstand wiederhergestellt. Der veröffentlichte Docker-Rollback-Root `v5.3.2b` samt festem Digest bleibt unverändert.

### 🚗 Wallbox, PV-Überschuss und Pre-Dump

- **PV-Überschuss bleibt vollständig für das Fahrzeug verfügbar:** Ein kleineres Storage-Budget deckelt im Sonnenmodus nicht länger den batterieneutralen PV-Anteil. Pre-Dump übergibt ausschließlich eine typisierte zusätzliche Batterieentladung; PV-Anteil und Entladezusatz werden nicht doppelt gezählt.
- **0,1-A-Regelung in gemischten Anlagen:** Ist nur eine frische, verbundene und kommandierbare Wallbox mit 0,1-A-Unterstützung aktiv, wird ihre Feinregelung nicht länger durch eine ausgesteckte zweite Wallbox auf 1 A vergröbert. Unklare oder veraltete Statusdaten bleiben konservativ bei 1 A.
- **Laufende Ladung bleibt beim Phasenentscheid erhalten:** Eine noch ausstehende Phasenempfehlung führt ohne aktive Übergangsreservierung nicht mehr unnötig zu 0 A beziehungsweise STOP. Der mindestens 480 Sekunden lange Cooldown sperrt weiterhin nur einen weiteren Phasenwechsel.

### ♨️ Wärmepumpe, Speicher und Direktvermarktung

- **E3DC-Leistungsmesser als Wärmepumpenquelle:** `wp_type = 6` liest einen konfigurierbaren E3DC-PM-Index mit vollständigen Phasenwerten. Ein Erzeuger- oder Rückspeisewert wird strikt als ungültig abgewiesen und niemals als 0-W-Verbrauch in die Regelung übernommen.
- **PV-Boost bleibt auch im Warmwasser-Zeitfenster nutzbar:** Bei aktivem Automatikmodus und thermischem PV-Potenzial hat `pv_surplus` mit dem Boost-Sollwert Vorrang vor dem statischen Komfort-Zeitplan. Die Timer-Klassen bleiben gültige Startnachfragen; nach einer abgelaufenen, nicht rollierend verlängerten Retry-Sperre kann bei fortbestehendem Überschuss sofort ein frisches Startbudget angeboten werden.
- **Ladekurve und Wallbox bleiben gekoppelt:** Bei aktiver Wallbox führt der Storage-Regler den Speicher im E3DC-AUTO-Modus am berechneten `iFc`-Laderahmen; die Entladestützung des Hauses bleibt frei. Pre-Curve-Holds ohne reales Ladeangebot erzeugen keine unnötige 0-W-Grenze.
- **Preisqualität der Direktvermarktung bleibt eindeutig:** Endkundentarife werden auch über die ergänzten Quellenfelder als solche erkannt und nicht als belastbarer Direktvermarktungs-Marktpreis verwendet. Ungeeignete Preisslots öffnen kein wirtschaftliches DV-Fenster.
- **Aktive Direktvermarktung wird als solche dargestellt:** Ein ausgegebener RSCP-Auftrag mit bestätigtem Hardware-Effekt gilt auch ohne synchrones ACK als wirksam. Das Fahrplan-Diagramm kennzeichnet diesen Zustand mit `DV-Export aktiv`, statt ihn fälschlich als nicht freigegeben darzustellen.

### 🖥️ Diagnose und Frontend

- **Wärmepumpen-Warteursache statt leerem Budget:** Das Dashboard zeigt angeforderte Startleistung, tatsächlich autorisiertes Budget und den nachrangigen Empfänger eines nicht nutzbaren Restbudgets.
- **Messwerte können vor der Freigabe geprüft werden:** Der Konfigurationsdialog testet den E3DC-PM-Index und kennzeichnet Verbraucher, Erzeuger sowie fehlende Phasen eindeutig. Wallbox-Status, PV-Budget und Ladeführung werden mit der tatsächlich kommandierbaren Box dargestellt.
- **Klimatagesverbrauch ohne Doppelanzeige:** Der Tageswert bleibt auf der eigenen Klima-Karte sichtbar; das redundante zusätzliche Badge in der Haus-Kachel entfällt.

## [5.4.4a] – 2026-08-19

### 🚗 Wallbox-Regelung & Phasenwechsel

- **Robuster Phasenwechsel und verlässlicher Wiederanlauf:** Ein potenzieller Parameterfehler (`started_ts`) im Wire-Cooldown nach Phasenwechseln wurde behoben. Telemetrie und physische Zielphasen-Readbacks werden vor der Lease-Ablaufprüfung ausgewertet, sodass bestätigte Umschaltungen ohne Verzögerung oder Deadlock direkt in die Freigabe des Ladestroms übergehen.
- **Saubere Recovery-Autorisierung bei Dienstneustarts:** Startet der Wallbox Manager während oder kurz nach einem Phasenwechsel neu, wird der Zustand anhand des bestätigten Hardware-Readbacks sofort wiederhergestellt, anstatt den Ladestrom fälschlicherweise in einer Dauersperre zu halten.
- **Entstörung der Start- und Haltezustände:** Im Hold-Current-Enforcement-Vertrag wurde ein Deadlock behoben, bei dem ein ruhendes Fahrzeug während der PV-Startvorbereitung fälschlicherweise gestoppt und das Startintegral zyklisch gelöscht wurde. Wiederholte Starts im selben Steckzyklus werden nach erfolgreicher Ladung nicht mehr fälschlicherweise als Startablehnung gewertet.
- **Zuverlässige E3DC- und openWB-Aktorik:** Die Stop-Verriegelung für E3DC-Wallboxen wurde entprellt, sodass neue Start-Toggles bei anliegendem Budget sofort übertragen werden. Das Speichern von openWB-Parametern über die Web-Oberfläche schlägt nicht mehr durch redundante Dateirechte-Prüfungen auf gemeinsamen Lockdateien fehl.
- **Stabilität auf der Wallbox-Bedienseite:** Dienstneustarts aus `Wallbox.php` werden zuverlässig quittiert und unnötige Dateisystemzugriffe auf geschützte Konfigurationsdateien unterbunden.

### 🔋 Speicher- und Ladekurvenführung

- **Beseitigung des 3-Minuten-Taktens bei aktiver Ladekurve:** In der Ladekurven-Haltefunktion (`parallel_curve_auto_hold`) wurde ein fehlerhafter Freilauf-Timeout behoben. Hält die Ladekurve den Speicher am Vormittag auf 0 W, bleibt diese EMS-Ladegrenze zustandstreu aktiv und kippt nicht mehr nach 90 Sekunden unbegründet in einen 3-kW-Freilauf.
- **Ruhige Batterieladung bei laufender Fahrzeugladung:** Die Drossellogik für DC-gekoppelte Speicher wurde geglättet, um sprunghafte Schwingungen zwischen Speicherladung und Netzeinspeisung bei schnellen Lastwechseln zuverlässig zu verhindern.

### 📊 Live-Verbrauch & Visualisierung

- **Glitch-Schutz für die Hausverbrauchsberechnung:** Fällt der berechnete Hausverbrauch durch sporadische 0-W-RSCP-Frames oder Messwert-Glitches kurzzeitig unter 50 W, hält die Visualisierung den letzten plausiblen Realverbrauch, um unruhige Ausschläge im Dashboard zu glätten.

### ☀️ Direktvermarktung & Ertragsberechnung

- **1:1 Zeitachsen-Kopplung im Fahrplan-Modal:** Das Direktvermarktungs-Diagramm ist nun exakt auf dasselbe 15-Minuten-Tagesraster (00:00–24:00 Uhr) wie die Standard-Ladekurve synchronisiert.
- **Konsistente Ertragsbewertung bei Negativpreisen:** Bei negativen Strompreisen (≤ 0 ct/kWh) wird nur noch der tatsächlich im Haus oder Speicher genutzte PV-Ertrag in die wirtschaftliche Ertragsanzeige einbezogen.


## [5.4.4] – 2026-08-17

### 🔄 Konsolidiertes Update für heterogene Altanlagen

- **Der Web-Updater startet den veröffentlichten Ziel-Updater aus seinem root-eigenen Snapshot:** Ausführungsort und tatsächlicher Installationsroot bleiben dabei eindeutig getrennt. Nach geprüftem Backup und stillgelegten Diensten werden Produktdateien, Rechte und bekannte alte Dienstdarstellungen auf den Zielstand gebracht; anschließend folgen Dienststart und Healthcheck.
- **Historischer Bestand ist keine unnötige Updatehürde:** Abweichende frühere Dateirechte, ein redundanter alter Storage-Override oder eine neu anzulegende Laufzeitumgebung dürfen im ausdrücklich gestarteten und sicher gebundenen Downloadpfad normalisiert werden. Pfadflucht, Links, nicht eindeutig gebundene Systemdateien, konkurrierende Writer und fehlgeschlagene Sicherungs- oder Gesundheitsprüfungen bleiben harte Stopps.

### 🚗 Wallbox-Regelung

- **Start, Wiederanlauf und Phasenwechsel kommen nachvollziehbar weiter:** E3DC-Multi-Connect hält den bestätigten Stromsollwert für den erforderlichen Heartbeat. Ein vor dem Hardwareausgang unterbrochener openWB-Pro-Phasenwechsel wird nach einem frischen Geräte-Readback ohne parallelen Phasenauftrag eindeutig abgeschlossen oder neu bewertet.
- **Netzladen benötigt eine eigene aktuelle Freigabe:** Preis- oder Modusflags allein öffnen kein Ladebudget. Nutzer-`Aus`, aktuelle Speicher- und Netzpunktgrenzen, manuelle Pausen, Not-Aus und Datenfrische bleiben vorrangig.
- **Kein falscher WB-Entladungsschutz ohne Fahrzeuglast:** Der Speicher begrenzt seine Entladung nur noch bei frischer, gemessener Wallboxleistung. Ein alter Intent, ein Ladebit oder ein früherer Hold allein kann dadurch keinen unnötigen Netzbezug halten.

### ☀️ Effektiver Direktvermarktungsplan

- **Planung und bestätigte Wirkung werden nicht mehr vermischt:** Die Oberfläche zeigt bei aktiver Direktvermarktung nur den an Plan, Slot, Aktion, Owner und Phase-5-Lebenszyklus gebundenen effektiven Speicherplan. Bei ausstehender, veralteter oder widersprüchlicher Evidenz werden Leistung, Zielkurve und Erreichbarkeitsversprechen geleert, statt einen klassischen 100-%-Pfad zu behaupten.
- **Ein Entscheider und ein Hardwareausgang bleiben erhalten:** Die Projektion dient ausschließlich Diagnose und Anzeige; sie erzeugt keinen zusätzlichen RSCP-Schreibpfad.

## [5.4.3s] – 2026-08-17

### 🔄 Fehlender Backup-Root im Download-Bootstrap

- **Der administrative Root-Bootstrap kann den ersten Sicherungspfad selbst vorbereiten:** Ein wirklich fehlender kanonischer Backup-Root wird sicher angelegt. Ein bereits vorhandener unsicherer oder widersprüchlicher Pfad bleibt ein harter Abbruchgrund.
- **Der Updateablauf bleibt einfach und eindeutig:** Danach wird das Backup unverändert erstellt und geprüft. Erst anschließend werden Dienste gestoppt, Dateien und Rechte aktualisiert, Dienste gestartet und ihr Zustand geprüft. EMS-, Direktvermarktungs-, Wallbox- und Hardwarelogik ändern sich nicht.

## [5.4.3r] – 2026-08-17

### 🔄 HA-Rollenanker im Download-Bootstrap

- **Der gebundene HA-Verbund bleibt updatefähig:** Beim ausdrücklich mit Rolle und Peer gebundenen Download-Bootstrap darf ein wirklich fehlender HA-Rollenanker aus dieser bereits bestehenden Bindung erzeugt werden.
- **Erst nach sicherem Vorlauf:** Die Erzeugung erfolgt erst nach verifiziertem Backup und bestätigter Writer-Ruhe. EMS-Regelung und Hardwareausgänge ändern sich nicht.

## [5.4.3q] – 2026-08-17

### 🔄 Absoluter visudo-Pfad im Download-Bootstrap

- **Der Bootstrap-Finalizer ruft `visudo` eindeutig auf:** Der administrative Download-Bootstrap verwendet den absoluten Pfad `/usr/sbin/visudo` und ist damit nicht von einem verkürzten Root-`PATH` abhängig.
- **Keine Regelungsänderung:** EMS-Regelung und Hardwareausgänge bleiben unverändert.

## [5.4.3p] – 2026-08-17

### 🔄 Git-Metadaten beim Installationsbenutzer

- **Der Download-Bootstrap erzeugt die neue `.git`-Fläche als gebundener Installationsbenutzer:** Dadurch erfüllt der anschließende Ziel-Updater den normalen Repository-Eigentümervertrag auch dann, wenn der Bootstrap administrativ mit Root-Rechten gestartet wurde.
- **Der Sicherheitsvertrag bleibt unverändert:** Verifiziertes Backup, bestätigte Writer-Ruhe und sämtliche Safety-Gates bleiben Pflicht. EMS-Regelung und Hardwareausgänge ändern sich nicht.

## [5.4.3o] – 2026-08-17

### 🔄 Robuster Rettungsweg für heterogene Altinstallationen

- **Der neue Download-Bootstrap verwendet ausschließlich den veröffentlichten Zielstand:** `e3dc-update-bootstrap` ermittelt den aktuellen Stable-Tag samt Commit über isolierten Git-Transport und führt den Installer aus einem root-eigenen temporären Ziel-Checkout aus. Der vorhandene Alt-Updater und seine möglicherweise beschädigte `.git`-Fläche liefern keine Autorität.
- **Historische Metadaten werden nach dem Sicherheitsbackup normalisiert:** Abweichende Besitzer, Modi, Attribute und bekannte alte Dienstdarstellungen blockieren den ausdrücklich gestarteten Rettungsweg nicht mehr allein. Nach verifiziertem Backup und bestätigter Writer-Ruhe projiziert Root die bekannten Release-Dateien, Rechte und Units auf den Zielzustand.
- **Echte Gefahren bleiben harte Stopps:** Pfadflucht, Symlinks, Spezialdateien, zusätzliche Hardlinks, ein konkurrierender Updater, nicht stillgelegte Writer, ein ungültiges Backup oder ein fehlgeschlagener Ziel-Healthcheck brechen weiterhin fail-closed ab.

### ⚡ Kandidatloser passiver DV-Ladeblock

- **Der sichere 0-W-Ladeblock hängt nicht von einem diagnostischen Kandidaten ab:** In einem vollständig gebundenen passiven Direktvermarktungsslot bleiben Plan, Slot, DV-Owner und der tatsächlich übersetzte sichere Ausgang maßgeblich. Ein absichtlich fehlender Plankandidat verhindert deshalb nicht mehr den autorisierten Laufzeitvertrag `CHARGE_BLOCK_WAIT`.
- **Keine zusätzliche Speicheraktion:** Der Kandidat bleibt rein diagnostisch. Die Änderung öffnet weder Laden noch Entladen und erzeugt keinen konkurrierenden Hardwarepfad; Reserve-, Netzpunkt-, Daten- und Ausgangsgrenzen bleiben unverändert vorrangig.

## [5.4.3n] – 2026-08-17

### 🔐 Pfadgenauer Rollenanker im Update-Rückweg

- **Der kanonische Rollenanker ist wieder sicher backupfähig:** Der privilegierte Backup- und Recovery-Vertrag akzeptiert ausschließlich `/etc/e3dc-control/instance_role.json` mit den bereits vom Rollenmodell vorgeschriebenen Metadaten `root:www-data 0640`. Die private Backup-Payload bleibt `root:root 0600`.
- **Keine allgemeine Eigentümerlockerung:** Andere privilegierte Systemkonfigurationen bleiben `root:root`. Falscher Pfad, Gruppe oder Modus, zusätzliche Hardlinks, Symlinks, ACLs, Attribute und jede Identitätsdrift bleiben harte Abbruchgründe.
- **Keine Regelungsänderung:** EMS-, HA-, Wallbox-, Wärme- und Direktvermarktungsentscheidungen sowie Hardwareausgänge entsprechen unverändert 5.4.3m.

## [5.4.3m] – 2026-08-17

### 🔐 Update- und Recovery-Vertrag

- **Der normale Ziel-Updater darf einen wirklich fehlenden `off`-Anker einmalig erzeugen:** Die neue Autorität gilt ausschließlich beim vollständig versiegelten und über Git-Ancestry als echt vorwärtsgerichtet belegten Releasewechsel für einen eindeutig gebundenen Einzelknoten mit `ha_mode=off` und ohne konfigurierten HA-Peer. Bootstrap, Reinstall, Rollback und andere Aufrufpfade bleiben davon ausgeschlossen.
- **Notifier-Drop-ins hinterlassen keine eigene Fremdfläche mehr:** Atomare Schreibvorgänge verwenden ihr privates Staging außerhalb des `*.service.d`-Verzeichnisses. Ein Altbestand wird nur dann migriert, wenn der verschachtelte Ordner stabil gebunden, root-eigen, exakt leer und frei von ACLs oder Attributen ist; jede Abweichung bleibt fail-closed.
- **Optionale Units bleiben beim Startschutz eindeutig:** Bei einer nicht installierten optionalen Unit akzeptiert der Recoveryvertrag neben seinem eigenen Startschutz ausschließlich das byte- und metadatengenau geprüfte kanonische RAM-Disk-Drop-in. Weitere Namen oder Abweichungen sperren die Wiederherstellung weiterhin.
- **Der Update-Sicherheitsbeleg bleibt über Prozessgrenzen eindeutig:** Nach verifiziertem Backup und vor der ersten Produktmutation persistiert der versiegelte Normalpfad einen txid-, ziel-, rollen-, backup-, bootblock- und servicegebundenen ausstehenden Beleg (`pending`) samt Marker und dynamischem `00`-Startschutz. `pending` bleibt fail-closed und ist kein Forward-Auto-Resume. Erst der vollständig bestätigte Ziel-, Dienst-, Gesundheits- und Bootvertrag wird dauerhaft `committed`; danach ist jeder Altstand-Rollback verboten und bei einem unterbrochenen Abschluss nur das exakt gebundene Cleanup eigener Reste zulässig. Ein äußerer oder späterer Cleanup-Pfad greift erst bei inaktiver Finalizer-Lease ein. Ältere, fremde, unvollständige oder nicht mehr eindeutig gebundene Recoveryflächen bleiben manuell zu prüfen und werden weder adoptiert noch einzeln entfernt.

### 🚗 openWB Pro

- **Die 480-Sekunden-Sperre beginnt erst am realen Phasenausgang:** Eine reine Budgetreservierung erzeugt keinen Cooldown. Die Sperre wird erst aus einem exakt generationgebundenen, bestätigten `send_phase`-Wire-Receipt abgeleitet und schützt ausschließlich vor einem weiteren Phasenwechsel.
- **Ein Recovery-Hold überlebt Budgetmangel, Lease-Ablauf und Manager-Neustart:** Der Manager wertet die alte Ausgangsgeneration vor Supersession und vor dem Storage-Grant-Veto aus. Ein gestrandeter älterer 0-A-Intent darf ohne neuen Hardwarebefehl nur aus seinem eigenen Intent-/ACK-Paar und einem frischen post-intent 0-A-/0-W-Readback geschlossen werden.
- **Ein neuer Sofortauftrag ist eine eigene Nutzerintention:** Der zentrale WebUI-Transaktionspfad übergibt einen typisierten, einmalig quittierten Modus-5-Auftrag an den Manager. Nur eine vollständig belegte 3/3-Startablehnung derselben aktuellen Stecksession wird für genau diesen neuen Auftrag zurückgesetzt. Preislimit, Nutzer-`Aus`, Not-Aus, Budget-, Reserve-, Phasen- und Hardwaregrenzen bleiben unverändert vorrangig.

## [5.4.3l] – 2026-08-16

### 🔄 Git-gebundener Update-Rückweg

- **Der Ziel-Updater besitzt einen beleggebundenen Rückweg:** Repository, Ausgangscommit, root-eigenes Transaktionsbackup und Update-Transaktion werden vor der ersten Dienstmutation gemeinsam gebunden. Ein unsicherer oder ausgetauschter Sicherungspfad bleibt ein harter Abbruchgrund und wird nicht durch eine nachträgliche Rechteänderung vertrauenswürdig gemacht.
- **Lokale getrackte Änderungen bleiben im belegten Umfang erhalten:** Bei weiterhin vorhandenen, geänderten Git-Dateien stellt der Rückweg die gesicherten Bytes wieder her und härtet den Dateimodus auf den im gebundenen `old_commit` belegten Git-Modus. Unveränderte getrackte Dateien folgen vollständig diesem Ausgangscommit. Staged Indexstände, ungetrackte oder gelöschte Dateien und allgemeine manuelle Restorepfade sind keine neue Zusage dieses Vertrags.
- **Das Web-Update bleibt absichtlich clean-only:** Lokale Änderungen an getrackten Produktdateien werden vom Web-Launcher weiterhin vor dem Aufruf des Ziel-Updaters abgelehnt. Die Dirty-Recovery gehört ausschließlich zum regulären Konsolen-/nativen Root-Updaterpfad und lockert dieses Web-Gate nicht. 5.4.3l korrigiert im Web-Launcher nur den EXIT-Cleanup: Ein früher Abbruch behält seine primäre Fehlermeldung und seinen Exitstatus, während ein bereits angelegter root-eigener Ausführungssnapshot unter `/run` entfernt wird.

### 🛡️ Kernunits und erkannter Recoveryfehler

- **Eine bekannte historische Storage-Unit wird vor dem Dienststopp sicher migriert:** Ausschließlich die exakt freigegebene ältere `e3dc-storage-manager.service`-Familie darf atomar durch eine neue root-eigene Unit mit Modus `0644` ersetzt werden. Inhalt, Eigentümer, Dateityp, Links, ACLs, Attribute und effektive Drop-ins werden eng geprüft; abweichende Bestände bleiben fail-closed gesperrt.
- **PiGuard im Auto-Restart bleibt als laufender Wächter erhalten:** Der exakte systemd-Zustand `activating/auto-restart` wird als voraktiver Zustand erfasst, vor den Hardware-Writer-Diensten gestoppt und nach einem erfolgreichen Update oder Rückweg wieder entsprechend hergestellt. Mehrdeutige Zustände werden nicht als aktiv geraten.
- **Ein synchron erkannter Recoveryfehler hinterlässt einen persistenten Startschutz:** Ein transaktionsgebundener Marker und eng geprüfte systemd-Drop-ins verhindern, dass PiGuard oder bekannte Writer nach einem Neustart unbeabsichtigt anlaufen. Ein vorhandener oder nur teilweise nachweisbarer Schutz blockiert den nächsten normalen Updateversuch vor Backup und Dienstmutation.

### 📏 Belegte Reichweite

- **Kein pauschaler Schutz bei Prozess- oder Stromverlust:** Der persistente Startschutz gilt für einen vom laufenden Ziel-Updater synchron erkannten Wiederherstellungsfehler. Stromausfall, `SIGKILL`, ein Abbruch außerhalb dieses Fehlerpfads sowie allgemeine manuelle, ZIP- oder ältere Restoreabläufe erhalten durch 5.4.3l keine neue Vollständigkeitszusage.
- **Keine EMS-Regelungsänderung:** HA-, Wallbox-, Speicher-, Wärme- und Direktvermarktungsentscheidungen sowie Hardwareausgänge entsprechen unverändert 5.4.3k.

## [5.4.3k] – 2026-08-16

### 🔄 Native Alt-Updater-Handoffs

- **Auch der ältere native Ziel-Updater-Handoff bleibt updatefähig:** Der Aufruf mit `--target-updater-handoff` entfernt `E3DC_BOOTSTRAP_USER`, bevor er den root-eigenen Ziel-Snapshot startet. 5.4.3k schließt diesen zweiten unterstützten Altübergang zusätzlich zum bereits in 5.4.3j gebundenen flaglosen Snapshot.
- **Beide Snapshot-Einstiege verwenden denselben engen Nutzervertrag:** Erst nach dem Root-Lock darf der lokale Installationsnutzer aus dem übereinstimmenden Eigentümer von Repository und `.git` gebunden werden. Nach der Bindung des versiegelten Snapshots werden Repository, `.git`, Nutzerkonto und Nutzerwert unmittelbar vor dem ersten Import aus dem Zielcode erneut geprüft.
- **Die Härtungen aus 5.4.3j bleiben unverändert:** Root, `www-data`, unterschiedliche oder fremde Eigentümer, ein abweichender Nutzerwert und ein ausgetauschtes Repository bleiben gesperrt. Der private Docker-Matter-Storage, die Worker-Umask sowie HA-, Wallbox-, Speicher-, Wärme- und Direktvermarktungslogik ändern sich nicht.

## [5.4.3j] – 2026-08-16

### 🔄 Update aus älteren Bare-Metal-Beständen

- **Der flaglose 5.4.2d-Ziel-Snapshot bleibt updatefähig:** Der alte Aufrufer entfernt vor dem root-eigenen Ziel-Finalizer die Variable `E3DC_BOOTSTRAP_USER`. Fehlt sie genau in diesem gebundenen Altübergang, darf 5.4.3j den lokalen Installationsnutzer erst nach dem Root-Lock aus dem übereinstimmenden Eigentümer von Repository und `.git` ermitteln.
- **Die Ersatzbindung bleibt eng und fail-closed:** Repository, `.git` und lokales Benutzerkonto werden unmittelbar vor dem Finalizer erneut geprüft. Ein bereits gesetzter Nutzerwert bleibt unverändert, muss aber exakt dem gebundenen Repository-Eigentümer entsprechen. Root, `www-data`, unterschiedliche oder fremde Eigentümer, ein abweichender Nutzerwert sowie ein ausgetauschtes Repository bleiben gesperrt. Nach dem Finalizer wird die Aufruferumgebung exakt auf ihren vorherigen Zustand zurückgesetzt.

### 🏠 Docker und Matter

- **Der persistente Matter-Storage wird fail-closed gebunden:** Vor der startseitigen Härtung akzeptiert der Container ausschließlich nofollow geöffnete Verzeichnisse sowie reguläre Dateien mit genau einem Hardlink auf derselben Dateisystem- und Mountgrenze. Symlinks, Sonderdateien, Mehrfachidentitäten, ein ausgetauschter Root oder ein driftender Namenssatz brechen den Start ab. Eigentümer und Modi werden nur über die gebundenen Deskriptoren gesetzt und unmittelbar vor dem Workerstart gegen dieselbe Rootidentität erneut geprüft.
- **Neue Matter-Storage-Dateien bleiben privat:** Der als `www-data` gestartete Matter-Worker setzt vor Node.js zwingend `umask 077`. Sicher gebundene Bestandsverzeichnisse werden auf `0700` und Dateien auf `0600` gehärtet; neu während der Laufzeit erzeugte Fabric-, Endpoint- und Sessiondateien entstehen ebenfalls höchstens mit `0600`.
- **Die EMS-Regelung bleibt unverändert:** Gegenüber 5.4.3i ändern sich keine HA-, Wallbox-, Speicher-, Wärme- oder Direktvermarktungsentscheidungen. Matter-Protokoll, Kopplung und mDNS-Verhalten bleiben unverändert; ausschließlich der persistente Docker-Matter-Dateivertrag einschließlich Worker-Umask wird verschärft.

## [5.4.3i] – 2026-08-16

### 🔄 Update und HA-Synchronisation

- **Ältere Bare-Metal-Systeme erreichen den Ziel-Updater wieder:** Beim ersten Releasewechsel aus einem älteren 5.4.2-Bestand wird der lokale Installationsnutzer aus der kanonischen Repository-Eigentümerstruktur gebunden, unmittelbar vor dem Kindstart erneut geprüft und ausdrücklich an den versiegelten Ziel-Finalizer übergeben. Eine fehlende lokale `installer_config.json` im unveränderlichen Snapshot führt dadurch nicht mehr zum Abbruch „Installationsbenutzer ist nicht lokal gebunden“; Root, `www-data`, fremde Konten und ein ausgetauschtes Repository bleiben gesperrt.
- **Konfigurations- und Matter-Geheimnisse bleiben knotenlokal:** Matter-Pairingdatei samt temporärer Schreibdatei, Matter-Storage, Config-Backups, eine alte `e3dc.config.txt`, temporäre beziehungsweise gesicherte V4-Konfigurationen und der V4-Laufzeitcache samt atomarer Schreibdatei werden weder übertragen noch durch die allgemeine Rechteprojektion verändert. Auch die Web-PIN wird aus der gefilterten HA-Konfiguration entfernt. Der Cache folgt dem gewählten Config-Schutz mit `0660` im Standard- oder `0664` im Kompatibilitätsmodus.
- **Weitere lokale Zustände blockieren den HA-Sync nicht mehr:** Analysezustand, Update-Pause und -Nachlauf sowie Wallbox-Planertransaktionen bleiben ebenfalls lokal. Pull-Härtungen folgen keinen Symlinks und überschreiten keine Dateisystemgrenze. Die gemeinsam geführte Statistikdatenbank einschließlich WebPush-Abonnements wird dagegen weiterhin bewusst repliziert; die Lokalitätszusage gilt deshalb ausdrücklich für Konfigurations- und Matter-Geheimnisse.
- **Altbestände benötigen eine einmalige Prüfung:** Der HA-Abgleich arbeitet weiterhin ohne `--delete`. Neue Ausschlüsse verhindern daher weitere Übertragungen, entfernen aber keine früher auf den Partner kopierten Dateien. Wer HA bereits vor 5.4.3i genutzt hat, prüft beide Knoten und rotiert betroffene Zugangsdaten, Web-PIN oder Matter-Kopplung, wenn vertrauliche Kopien auf dem jeweils anderen Knoten lagen.

### 🚗 openWB Pro

- **Startablehnung folgt exakt der konfigurierten Wake-up-Episode:** Ein bis drei Versuche sind zulässig; Standard sind drei. Bei bewusst konfiguriertem Wert `1` darf bereits der erste vollständig belegte Versuch weitere automatische Starts derselben Stecksession sperren. Boolesche, nicht endliche und nicht ganzzahlige Werte sind ungültig und fallen in beiden Entscheidungspfaden einheitlich auf drei Versuche zurück. Receipt, Stecksession, aktuelle Stromfreigabe und Zeitkette müssen zusammenpassen.
- **Schutzgrenzen bleiben unverändert:** Die kurze sichere 0-A-/CP-Beruhigung wird eingehalten. Nach bestätigtem Phasenziel darf der Strom wieder anlaufen; die 480-Sekunden-Sperre schützt ausschließlich vor einem weiteren Phasenwechsel. Nutzer-`Aus`, Budget-, Reserve- und Hardwaregrenzen bleiben vorrangig. Status- und Detailansichten entfernen veraltete Episodendiagnose auch im Mischbetrieb.
- **Andere EMS-Domänen bleiben unverändert:** Das Release ändert keine Preisfenster, Speicherreserve, RSCP-Leistungsbefehle, Wärme- oder Direktvermarktungsentscheidungen.

## [5.4.3h] – 2026-08-16

### 🧰 Update bestehender Python-Umgebungen

- **Vertrauenswürdiger Root-Besitz blockiert das Update nicht mehr:** Historisch mit `sudo pip` in ein eindeutig gebundenes Benutzer-venv installierte Paketpfade dürfen Root oder dem bestätigten Installationsnutzer gehören. Die Härtung verändert keinen Eigentümer und entfernt ausschließlich Schreibrechte einer nachweislich privaten Gruppe; welt- oder fremd beschreibbare Pfade werden nicht nachträglich als sicher eingestuft.
- **Fremde venv-Inhalte bleiben gesperrt:** Jede andere UID, fremde beschreibbare Gruppe, erweiterte ACL, Sonderdatei, mehrfach verlinkte reguläre Datei oder nicht freigegebene Symlink-Kante beendet den Releasewechsel weiterhin fail-closed. Geänderte Modi werden am nofollow-gebundenen Objekt ausgeführt und vor sowie nach der Änderung erneut geprüft. Ein abgebrochener Updateversuch stellt den vorherigen Produkt- und Dienststand verifiziert wieder her.
- **Web-Update und Matter-Härtung aus 5.4.3g bleiben enthalten:** Der argumentlose Root-Launcher, die versiegelte Zielausführung, die 5.4.2-Kompatibilitätsbrücke und Matter 0.12.6 werden unverändert fortgeführt.

## [5.4.3g] – 2026-08-16

### 🔐 Web-Update und Python-Umgebung

- **System-Update kehrt eng ins Dashboard zurück:** Die Weboberfläche darf ausschließlich einen argumentlosen, root-eigenen Systemjob starten. Der Launcher bindet Installationspfad, Installationsnutzer, unveränderten Ausgangscommit und dessen veröffentlichten Stable-Tag, führt den Installer aus einem versiegelten Snapshot aus und akzeptiert keine freien Aktionen, Pfade, Tags, Reparaturen, Neuinstallationen oder Rückfälle.
- **Erster Wechsel aus 5.4.2 bleibt transaktional:** Die Kompatibilitätsbrücke beendet einen zu lange laufenden Ziel-Finalizer samt Kindprozessen sicher vor dem unveränderbaren 900-Sekunden-Limit des alten Updaters. Erst nach dem bestätigten Prozessende darf dessen Wiederherstellung beginnen; Installation und Rückweg können dadurch nicht gleichzeitig schreiben.
- **Jeder Zielstand erneuert den gebundenen Root-Launcher:** Eine verifizierte Release-Policy darf den Rechte- und Launcher-Lauf nicht auslassen. Dadurch kann ein erfolgreicher Versionswechsel keinen Launcher mit der Commitbindung des Vorgängerstands zurücklassen.
- **Debian-venv bleibt updatefähig:** Der übliche relative Python-venv-Link `lib64 -> lib` wird nur dann akzeptiert, wenn Ziel, Eigentümer und ACL-Vertrag exakt zum selben gebundenen venv passen. Absolute, fremde, mehrdeutige oder manipulierte Linkziele bleiben fail-closed gesperrt.

### 🏠 Matter

- **Matter-Laufzeit ohne bekannte npm-Schwachstelle:** Die Bridge wechselt von der alten `matter-node.js`-Kette auf die offizielle Kompatibilitätsschicht `0.12.6`. Nicht benötigte Laufzeitpakete entfallen; der Installer verwendet die gebundene Lockdatei reproduzierbar mit `npm ci --omit=dev --ignore-scripts` und verlangt Node.js ab Version 18.
- **Bestehende Kopplungen bleiben erhalten:** Die Kompatibilitätsschicht liest den bisherigen Matter-Storage weiter. Ein Wechsel auf das inkompatible neue `ServerNode`-Storageformat ist ausdrücklich nicht Bestandteil dieses Releases.
- **Matter-mDNS startet im Bookworm-Container belegbar:** Der Entrypoint startet D-Bus und den vorhandenen Avahi-Daemon direkt, überwacht dessen Prozess und verlangt einen begrenzten Bereitschaftsnachweis, bevor die Bridge läuft. Ein fehlender oder früh beendeter Discovery-Dienst stoppt den Container fail-closed.

### 🐳 Docker

- **Produktcode bleibt auch bei lokalen Windows-/WSL-Builds unveränderlich:** Nach dem Kopieren wird der gesamte Produktbaum root-eigen gebunden und verliert Schreibrechte für Gruppe und Andere. Die erforderlichen Start- und Installerdateien bleiben ausführbar; persistente Laufzeitdaten liegen weiterhin ausschließlich in den vorgesehenen Volumes.

## [5.4.3f] – 2026-08-15

### 🧰 Installation und Update

- **Bestehende Python-Umgebungen werden eng repariert:** Der Releasewechsel entfernt an einem eindeutig gebundenen Benutzer-venv ausschließlich Schreibrechte für Gruppe und Andere. Eigentümer, Pfad, Inodes, Links und ACLs werden vor der Änderung geprüft; anschließend muss der vollständige venv-Vertrag erneut gelten. Damit können ältere Installationen mit historischen `0775`-/`0664`-Rechten wieder sicher aktualisiert werden.
- **Logrotate-Konfiguration wird atomar korrigiert:** Bare-Metal-Updates projizieren die mitgelieferte Konfiguration als reines LF-UTF-8 nach `/etc/logrotate.d/e3dc-control`. Der echte Systemparser prüft Stagingdatei und Endstand; bei einem Fehler wird das gebundene Preimage wiederhergestellt.
- **Frische Bookworm-Webroots blockieren die Paketphase nicht mehr:** Der HTTP-Nachweis der geschützten Apache-Laufzeitpfade erfolgt erst nach der atomaren Veröffentlichung des Webbaums. Paket-, Modul- und Apache-Konfiguration bleiben zuvor weiterhin zwingend.

### 🚗 Wallbox und Speicherplanung

- **Ein neuer Automatikstart verwendet keine alte Startablehnung:** Beim bewussten Wechsel auf `Aus / autonom` wird ausschließlich die Evidenz des vorherigen openWB-Pro-Startversuchs verworfen und persistiert. Stecksession, Ladeende-Latch, Manager-Nullanker und Phasenreservation bleiben unverändert geschützt.
- **DV-Tagesbudget bleibt am lokalen Markttag:** Geplante Speicherverkäufe werden je `Europe/Berlin`-Kalendertag begrenzt. Ein Preisplateau über Mitternacht wird an der Tagesgrenze getrennt, sodass weder der Verbrauch des alten Tages den neuen Tag sperrt noch das neue Tagesbudget rückwirkend doppelt verwendet wird.
- **DV-Ausführung wird belegbar archiviert:** Die kompakte Speicherhistorie hält `selected`, `requested`, `issued` und `hardware_effect` als getrennte, typisierte Ausführungsstufen fest. Fehlende Evidenz bleibt unbekannt und wird nicht als negative Ausführung ausgelegt.

## [5.4.3e] – 2026-08-11

### 🔐 Bootstrap und Update-Rückweg

- **Installationsnutzer bleibt eindeutig gebunden:** Der offizielle Bootstrap reicht den bestätigten lokalen Installationsnutzer ausdrücklich durch den privilegierten Prozesswechsel. Der versiegelte Ziel-Updater muss die Rolle dadurch nicht aus einer fehlenden lokalen Konfigurationsdatei erraten.
- **Fehlender Einzelknoten-Rollenanker wird eng migriert:** Nur ein explizit an Stable-Tag, Commit-SHA und Rolle `off` gebundener Bootstrap ohne HA-Peer darf einen fehlenden Rollenanker erzeugen. Die Mutation erfolgt erst nach Nutzerfreigabe, verifiziertem Backup und Aktorruhe; HA- und Shadow-Rollen bleiben ohne passenden Anker gesperrt.
- **Rückweg akzeptiert legitime fehlende Units:** Eine intern freigegebene, nicht maskierte Kompatibilitäts-Unit darf als `not-found` bestätigt werden. Erwartete Masken, fremde Pfade und widersprüchliche systemd-Zustände bleiben fail-closed.
- **Restriktive Unit-Rechte bleiben erhalten:** Vertrauenswürdige root-eigene systemd-Dateien mit `0600`, `0640` oder `0644` können transaktional aktualisiert werden. Der Rückfall stellt ihren ursprünglichen Modus byte- und metadatentreu wieder her; Gruppen- oder Weltschreibrechte bleiben unzulässig.

### 🐳 Docker-Veröffentlichung

- **Stable-Tag `latest` wird wieder fortgeschrieben:** Nach vollständig grünem Build-, Start-, Digest-, SBOM- und Provenance-Gate befördert die Releasepipeline `v5.4.3e` wieder auf den allgemeinen Stable-Tag `latest`.

## [5.4.3d] – 2026-08-11

### 🐳 Docker-Start

- **Containerrolle wieder eindeutig gebunden:** Der Production-Container erhält einen eigenen Installationsnutzervertrag für Root innerhalb des exakt gebundenen Docker-Produktpfads. Dadurch kann die V4-Konfiguration wieder gesichert und migriert werden; der strenge Bare-Metal-Rollenvertrag bleibt unverändert.
- **Echter Starttest vor der Veröffentlichung:** Die OCI-Releasepipeline startet den gebauten AMD64-Kandidaten künftig mit echter RAM-Disk und verlangt, dass er die Konfigurationsmigration erfolgreich verlässt. Ein Image, das nur statisch korrekt gebaut wurde, aber beim Entrypoint scheitert, wird nicht mehr auf `latest` befördert.

## [5.4.3c] – 2026-08-10

### 🔔 Notifier-Transaktion

- **Eigener Startblock wird korrekt versiegelt:** Der Notifier-Installer bindet sein vorübergehendes systemd-Start-Drop-in mit demselben Unit-Snapshotvertrag wie alle übrigen Drop-ins. Dadurch wird der eigene Schutzblock nicht mehr fälschlich als fremder Drift bewertet; Installation, Commit und eindeutiger Rückfall bleiben fail-closed.

## [5.4.3b] – 2026-08-10

### 🔐 Debian-Lockroot

- **Standardkonformer `/run/lock`-Vertrag:** Der root-eigene, mit Sticky-Bit geschützte Debian-Lockroot `1777` wird als sicherer gemeinsamer Namensraum akzeptiert. Transaktionsdateien bleiben regulär, root-eigen, einfach verlinkt, `0600`, nofollow-gebunden und exklusiv gesperrt; ein weltbeschreibbarer Lockroot ohne Sticky-Bit bleibt fail-closed.

## [5.4.3a] – 2026-08-10

### 🔐 Bare-Metal-Update

- **Installationsrolle bleibt über beide versiegelten Prozesswechsel gebunden:** Der bereits lokal geprüfte Installationsbenutzer wird sowohl an den Ziel-Updater als auch an den nachgelagerten Target-Finalizer weitergegeben. Dadurch kann eine bestehende Bare-Metal-Installation den veröffentlichten Zielstand vollständig sichern, projizieren und prüfen, obwohl die lokale `installer_config.json` bewusst nicht Teil des unveränderlichen Ausführungssnapshots ist.
- **Keine Lockerung der Schutzprüfungen:** Nutzerkonto, lokale Rollenmetadaten, Ziel-Commit, Stable-Tag, HA-Rolle, Backup, Aktorruhe, Dienstzustand und HTTP-Gesundheit bleiben unverändert zwingend. Eine fehlende oder widersprüchliche lokale Benutzerbindung wird weiterhin vor einer Produktprojektion abgewiesen.

## [5.4.3] – 2026-08-10

### 📦 Update, Reparatur und langsame Systeme

- 🔒 **Privilegierter Web-Installer fail-closed:** Der frühere gemeinsame `www-data`-/sudo-Pfad für Installer, Rechte-Reparatur, Update und Rückfall ist deaktiviert und wird aus der Ziel-sudoers entfernt. Frühe Sperren in allen kompatiblen Installer-Einstiegen neutralisieren auch noch vorhandene Altfreigaben; im Web verbleibt nur der getrennte, fest erlaubte Service-Wrapper. Bis ein root-kontrollierter, aktionsgebundener und race-freier Launcher vollständig geprüft ist, benötigen Produktmutationen eine administrative Konsole.
- 🔐 **Verifizierter Ziel-Updater:** Der laufende Stand lädt und bindet vor Backup und Dienststopp den freigegebenen Ziel-Commit, den annotierten Stable-Tag, Version, Updatepolicy, Repository-Ursprung und Anlagenrolle. Der Ziel-Updater wird bytegenau versiegelt auf demselben Dateisystem gestartet und besitzt anschließend die vollständige Transaktion aus Backup, Aktorruhe, Finalisierung, Gesundheitstest und Rückweg. Ein Zielstand ohne nativen Handoff wird ausschließlich über einen getrennten SHA-gebundenen Kompatibilitätsrunner ausgeführt.
- 🔁 **Bewusste Neuinstallation derselben Version:** Ein exakt passender, vollständig belegter Release endet beim normalen Update ohne Backup und Dienstunterbrechung. Abweichende getrackte Produkt- oder Webdateien liefern dagegen `REPAIR_REQUIRED` ohne Mutation; erst die ausdrückliche Webbestätigung oder `--reinstall-current` startet die vollständige Reparatur mit verifiziertem Rückweg. Update, Neuinstallation und gezielter Rückfall sind gegenseitig ausgeschlossen.
- 🐢 **Nachvollziehbar auf langsamen Raspberry Pis:** Der äußere Ziel-Updater-Handoff besitzt kein hartes Gesamtzeitlimit. Der mutierende Finalizer meldet seine Phase und alle 30 Sekunden ein Lebenszeichen; nur diese Phase hat ein 30-Minuten-Limit. Backup und Wiederherstellung liegen außerhalb dieses Limits, und Dienste werden nach einem Timeout anhand ihres tatsächlichen systemd-Endzustands nachgeprüft.
- 🧭 **Einmalige Übergangsgrenze:** Der erste Wechsel aus 5.4.2d startet technisch noch mit dessen bereits laufendem Außenprozess und dessen 900-Sekunden-Grenze. Erst nach erfolgreicher Installation des neuen Vertrags verwenden weitere Updates vollständig den Ziel-Updater-Handoff.
- 🛡️ **Isolierter Releasepfad:** Releasewechsel laufen mit dem root-kontrollierten System-Python ab Version 3.10 im isolierten, ungepufferten Modus. Ein systemweiter Update-Lock verhindert parallele Releasewechsel; Signale, Kindprozesse und Exitcodes werden eindeutig weitergereicht. Die BOM-Prüfung verändert vor dem verifizierten Backup keine Produktdatei.
- ♻️ **Beweisbarer Rückweg:** Vor dem Stop werden die tatsächlich aktiven Dienste erfasst und bei einem Abbruch exakt auf diesen Zustand zurückgeführt. Ein abgerissener Web- oder Terminal-Ausgabekanal beendet die Wiederherstellung nicht; kann Rolle, Dienstzustand oder Gesundheit nicht vollständig bestätigt werden, bleiben Writer und Aktoren fail-closed gestoppt.
- 🔒 **Ein Storage-Writer auch nach Update und Rückfall:** Bekannte alte `storage_manager_next.py`-/`storage_manager_legacy.py`-Overrides werden auf den kanonischen Manager migriert. Prozess- und ExecStart-Prüfung erkennen beide historischen Namen; Autodiscovery, Rechteprüfung, Updatefinalizer und beide Rückwege blockieren jeden Dienststart bei fremdem ExecStart, Legacy-/Doppelprozess oder unlesbarem Zustand. Die dafür verwendeten Prüfhelfer werden vor dem Datei-Restore an den Vorzustand gebunden.
- 🧹 **Git-Prüfung ohne Konfigurationsdrift:** Repository- und Updateprüfungen verwenden aufrufgebundene Git-Optionen und `GIT_OPTIONAL_LOCKS=0`. Sie verändern weder globale noch repo-lokale Git-Konfiguration und aktualisieren bei reinen Leseprüfungen keinen Index- oder Stat-Cache.
- 🖥️ **Web-Update bleibt beobachtbar:** Die Weboberfläche bindet volle lokale und entfernte Commit-SHAs. Ihr begrenztes Polling beendet nur die Anzeige, nicht einen weiterhin laufenden Ziel-Updater; Watchdog und Statusprüfung erkennen Finalizer und Neuinstallation weiterhin als aktiven Releasewechsel.
- ⏱️ **Dienstspezifische Wiederanlaufzeiten bleiben wirksam:** Der gemeinsame RAMdisk-Startwächter prüft weiterhin den echten tmpfs-Mount und begrenzt Fehlstarts, überschreibt aber nicht mehr die Neustartzeit jeder Unit pauschal mit 30 Sekunden. Dadurch greift insbesondere die bewusst auf fünf Sekunden gehärtete Storage-Manager-Wiederanlaufzeit tatsächlich, während andere Dienste ihre eigenen Schonzeiten behalten.
- 🍓 **Frische Bookworm-Installation:** Paket-, Apache-, Konfigurations-, RAM-Disk-, Webportal- und Dienstschritte werden in einer festen Reihenfolge geprüft. Ein Fehler beendet die Installation verständlich und fail-closed; ein bereits funktionierender Vorzustand wird gebunden zurückgestellt, statt eine unvollständige Installation als erfolgreich zu melden.
- 🐳 **Docker-Aktionen gehören auf den Host:** Installation und Update erkennen Containerkontext, Anlagenrolle, Prozessorarchitektur, vorhandene Instanzen und konkurrierende Hostdienste vor jeder Mutation. Der bereitgestellte Host-Helfer zieht und bindet das Zielimage, wartet auf die wirklichen Kern- und gewählten Zusatzdienste und stoppt einen fehlerhaften Kandidaten wieder.
- 🔄 **Sicheres Docker-Bestandsupdate:** Unveränderte offizielle Compose-Dateien aus 5.4.2 bis 5.4.2d sowie die bekannte Installer-Variante werden vor dem Imagewechsel atomar auf den neuen Pflichtvertrag gebracht. `.env` sowie Daten-, Log-, ML- und Forecast-Speicherorte bleiben erhalten; ein alter Watchtower wird vorher bestätigt gestoppt. Ältere, angepasste oder per Override ergänzte Stände werden nicht geraten und verlangen eine manuelle Prüfung.
- 📦 **Docker-Image auch für rootless Laufzeiten entpackbar:** Dateien aus dem Matter-Paketbaum werden im Image auf gültige Besitzer normalisiert und bereits in den OCI-Schichten geprüft. Unterstützt bleiben 64-Bit-ARM und AMD64; 32-Bit-ARM wird vor dem Download verständlich abgelehnt.

### 🔋 Speicher- und Marktplanung

- 🌞 **Netzladen nur bei belegter Gesamtunterdeckung:** Reguläres Markt-Netzladen wird ausschließlich aus einer vollständigen, frischen, slotweise simulierten Energieunterdeckung des gesamten Entscheidungshorizonts abgeleitet. Ein bloßer Abstand zur Sollkurve, eine günstige Preisverschiebung oder ein später durch PV gedeckter Bedarf reichen nicht.
- 🧮 **Harte Reserve und Sollkurve getrennt:** Die Simulation bilanziert verfügbare Speicherenergie, Hausverbrauch und PV je Slot. Ein regulärer Netzladejob benötigt mindestens 1,5 kWh beziehungsweise fünf Prozent der Speicherkapazität; kleinere oder unvollständige Jobs fallen auf passive Hausversorgung in E3/DC-AUTO zurück.
- ⚡ **Bedarfsgerechte Ladeleistung:** Energiemenge, Ladeleistung und spätester Start werden aus dem belegten Fehlbedarf und dem nutzbaren Preisfenster berechnet. Ein kleiner Fehlbetrag erzeugt keinen pauschalen Vollgasauftrag.
- 🕒 **Energie- und Preishorizont getrennt:** Der Energievertrag bleibt über den vollständigen deklarierten 48-Stunden-Horizont geschlossen. Preise werden ohne Imputation als frischer, lückenloser Prefix gebunden; der Prefix muss mindestens bis zum letzten ungedeckten Verbrauchsslot reichen. Ein regulär noch unveröffentlichter Preisschwanz nach dem relevanten Fenster blockiert nicht, interne Lücken, veraltete Quellen oder fehlende Abrechnungspreise dagegen schon.
- 🛡️ **Sicherer EMS-Budget-Anlauf:** Ein noch fehlender zentraler Budget-Readback blockiert flexible Verbraucherbudgets, ersetzt aber nicht mehr einen bereits sicher entschiedenen Speicherrahmen durch AUTO-Freilauf. Dadurch entstehen nach Dienststart oder kurzzeitig fehlendem Ack keine unbeabsichtigten Lade- oder Entladefreigaben.
- 🛡️ **Wallboxbudget an bestätigten Speicherrahmen gebunden:** Bei geführter Wallboxladung bleibt die Batterie auf dem vom Storage Manager vorgegebenen iFc-Rahmen begrenzt. Flexible Wallboxleistung wird erst freigegeben, wenn ein frischer `POWER_SETTINGS`-Readback die angeforderten Lade-, Entlade- und Startgrenzen bestätigt; fehlende, alte oder abweichende Rückmeldungen setzen ausschließlich das Wallboxbudget fail-closed auf 0 W, während sicher typisierte Stopps erreichbar bleiben.
- 🧭 **Ein gemeinsamer Speicher-Ownervertrag:** Storage Manager und kanonischer Ausführungspfad verwenden dieselbe vollständige Liste kompatibler, konkurrierender und stärkerer Primärpfade. Unbekannte oder nicht ausdrücklich kompatible Pfade bleiben fail-closed; Schutz-, manuelle, Wallbox- und Pre-Dump-Owner können nicht durch eine spätere DV-Übersetzung verdrängt werden.
- 🏠 **Hausversorgung bleibt eine passive AUTO-Wirkung:** `HOUSE_SUPPLY` fordert keine feste Batterieentladung an. Der Storage Manager setzt ausschließlich den flüchtigen Laderahmen auf 0 W und erhält die reserve- und hardwaregebundene Entladegrenze; ein aktiver Leistungs- oder Befehlsanspruch unter diesem Namen wird verworfen.
- ♨️ **Diagnosefallback erteilt keine Wärmefreigabe:** Wärmebudgets und Pausenaufträge werden erst nach vollständiger Producer-, Entscheidungs- und Gesamtrevisionsprüfung übernommen. Der ältere Storage-State-v1-Fallback bleibt reine Diagnose mit `EVIDENCE_LIMIT`; weder passende IDs noch manipulierte Wattwerte oder ein behauptetes `VALID` können daraus eine Verbraucherprojektion oder einen automatischen Wärmepumpen-/Heizaktorausgang erzeugen.
- 🔌 **Passiv beobachtete Wallbox am Speicherboden:** Bei einer extern geregelten Wallbox erzeugt der passive Kurvenpfad am Wallbox-Mindest-SoC keinen eigenen `CHRG`-Auftrag mehr. E3/DC bleibt in AUTO, echte PV-Überschüsse können weiterhin gespeichert werden und nur die Speicherentladung zugunsten der fremdgesteuerten Wallbox wird begrenzt.
- 🧹 **Nachwirkenden Ladeauftrag neutralisieren:** Ein einmaliges `AUTO/0` löst in diesem eng begrenzten passiven Kurvenfall einen noch im Gerät wirkenden früheren Ladeauftrag. Anschließend bleiben nur die bestätigten flüchtigen `POWER_SETTINGS` wirksam; aktive Wallboxmodi, geplante Netzladefenster und der getrennte Reservepfad bleiben unverändert.
- 🔀 **Dreistufige Ladequellenwahl:** Ohne neue Auswahl bleibt die bisherige Regelung unverändert. Wahlweise begrenzt die Prognose-100-Ladekurve ihre Speicherladung ausschließlich auf E3/DC-DC-PV oder merkt eine spätere Zusatz-AC-Route vor. Wirksam bleibt `E3DC_DC_ONLY`, bis eine historisch kalibrierte gemeinsame Horizontverteilung der tatsächlich speicherbaren DC-Energie, die vollständige Topologie-/Plan-/Slot-/Action-Bindung und eine fachlich beschlossene Risikoschwelle vorliegen. Ein alter 80-Prozent-Punktwert bleibt reine Diagnose ohne Steuerwirkung; fehlende oder schlechte Daten gelten nicht als Minderertrag, und Netzladen wird dadurch nie freigegeben.
- 📈 **Kein Hoffnungs-Hold unter der Prognose-100-Kurve:** Unterhalb der unteren Sollkurvenkante dürfen gleitender Prognosehorizont und Ziel-Lande-Hold keinen 0-W-Aufschub mehr erzeugen. Bei sicherem realem PV-Überschuss lädt der Speicher entlang der Kurve; fehlt er, wird E3/DC in AUTO ohne künstliche 0-W-Ladegrenze freigegeben. Klassische Anker und ihre Hysterese bleiben unverändert.

### 💶 Tarife und Direktvermarktung

- 📈 **PV speichern nur bei belegtem späterem Mehrerlös:** Bei positiven Börsenpreisen wird jeder Viertelstunden-Slot einzeln gegen tatsächlich noch freie spätere Verkaufsenergie bewertet. Freigegeben wird nur, wenn derselbe Nettoerlösvertrag unter Berücksichtigung von Wirkungsgrad, Batteriealterung/LCOS, Sicherheitsaufschlag, Reserve-, Last- und Tagesbudget sowie den eingestellten Mindestwerten einen positiven Grenzerlös belegt; negative Rohpreise bleiben davon als eigene harte Schutzkante getrennt.
- 🔋 **Aktiver DV-Plan als positive Ladefreigabe:** Im aktiven Feldbetrieb öffnet ausschließlich ein aktuell gültiger, vollständig kanonisch gebundener `PV_STORE`-Slot die Speicherladung. Jeder andere Viertelstunden-Slot setzt die flüchtige maximale Ladeleistung auf 0 W; die Entladung für Hausversorgung bleibt möglich. Planwechsel, ein kurz fehlender Folgeslot, unbekannte Aktionen und Übersetzungsfehler können dadurch nicht mehr auf einen permissiven E3/DC-AUTO-Ladepfad zurückfallen.
- ☀️ **DC-only-Fortsetzung im Negativpreisfenster:** Fehlt innerhalb eines bereits gültig begonnenen `PV_STORE`-Fensters vorübergehend die aufgeteilte Quellenprognose, öffnet der aktuelle Slot ausschließlich einen flüchtigen E3/DC-AUTO-Laderahmen. Er sendet keinen CHRG- oder Netzladebefehl; Zusatz-AC und Netzladen bleiben gesperrt. Die aktuell sichtbare DC-Leistung begrenzt diese Erlaubnis nicht vorab, weil eine externe 0-W-Regelung die PV bei geschlossenem Laderahmen selbst auf den Hausbedarf reduzieren kann. Jeder Viertelstunden-Slot bindet Rohpreis, Preisrevision, Ziel-SoC, Marktfenster, 0-W-Exportvertrag, frische Messqualität und externen E3/DC-Regler erneut. Die angezeigte Restdauer „bis voll“ ist keine feste Abschaltzeit. Ziel-SoC, ein Rohpreis ab 0 ct/kWh, das Marktfensterende oder ein Schutzveto beenden die Freigabe.
- 🧭 **Eine gemeinsame DV-Aktionsmatrix:** Planer, Slotprojektion, Arbitrierung, Laufzeitbindung und Executor beziehen Aktion, Quelle, Modus, Leistungsbudget und Freigabestatus aus demselben Vertrag. Quellaktion und Modus gelten nur als ausdrücklich freigegebenes Paar; kanonischer Slot, Policy sowie Auswahl-, Ausführungs- und Planfenster müssen exakt dieselbe Quellaktion tragen. Eine noch nicht freigegebene oder neu kombinierte Aktion erscheint weder als ausgewählt noch als ausführbar und bleibt bis zu ihrem vollständigen Wirkungsnachweis fail-closed. Eine geplante Speicherplatzreserve sperrt bereits das Laden, erzwingt aber ohne vollständig gebundene Reserve-, Energie- und Netzpunktprüfung noch keine Entladung.
- 📉 **Echter Negativpreisvertrag:** Negativpreis-Freigaben gelten ausschließlich für Tarife mit echten Spotmarktpreisen und nur bei einem Abrechnungspreis kleiner 0 ct/kWh. Exakt 0 ist nicht negativ; ein negativer Nutzergrenzwert kann die Schwelle nur weiter verschärfen.
- 🧭 **Tarifwechsel hebt Altverträge auf:** Ein aktiver Speicher- oder Verbraucherpfad prüft Tarifidentität, Preisrevision und aktuellen Slot erneut. Fehlende Identität, `future_unknown`, statische Tarife, wiederkehrende Spezialtarife und Octopus Heat können keinen alten Spotmarktvertrag weiterführen.
- 🌤️ **Rohpreis und Erlös getrennt:** Die Direktvermarktungsanzeige unterscheidet Rohbörsenpreis, Abrechnungspreis und Netto-Verkaufserlös einschließlich Quelle und zeitlicher Auflösung. Ein positiver Nettoerlös wird dadurch nicht mehr als positiver Rohbörsenpreis missverstanden.
- 🔀 **Getrennte Ausführungseigentümer:** Ein externer E3/DC-Regler wird nur durch eine ausdrückliche interne Topologiebindung zum Eigentümer der E3/DC-Abregelung. In einem so gebundenen harten Exportlimit setzt der Storage Manager ausschließlich den flüchtigen Batterie- und Entladerahmen und sendet keinen konkurrierenden `SET_POWER`- oder AUTO-Auftrag. Ohne gültige Bindung bleibt der Storage Manager der sichere Standard.
- ☀️ **Zusatzwechselrichter nur aus aktuellem Rohslot:** Aktorwirksam ist ausschließlich der aktuell gültige originale DV-Rohbörsenslot; der Plan dient nur der Diagnose. Exakt 0 ist nicht negativ und fordert keine Abschaltung an. Fehlender, veralteter, ungültiger oder widersprüchlicher Rohpreis wird nicht aus Plan, Endkundenpreis, Gebühren oder Nettoerlös ersetzt und erzeugt keinen neuen Schaltbefehl; Provenienz und Planabweichung bleiben sichtbar. Bestehende Schalt- und Hysteresesperren gelten weiter.
- ✅ **Shelly-Schaltzustand wird bestätigt:** Ein erfolgreicher Schaltaufruf allein gilt nicht mehr als ausgeführter Relaiszustand. Die zentrale Zusatzwechselrichter-Steuerung liest vor einem unsicheren Übergang und nach jedem Befehl den strikt booleschen Shelly-Istwert zurück; Fehler oder Abweichungen bleiben sichtbar unbestätigt, werden begrenzt erneut geprüft und durch eine persistente 600-Sekunden-Gegenschaltsperre gegen Flattern geschützt.
- 🔎 **Owner-Vertrag bis zum RSCP-Ausgang:** Planer, Fenstergruppierung, DC-first-Begrenzung, Phase 5 und der unmittelbare Vor-Sende-Recheck erhalten denselben Ausführungseigentümer und dieselbe Entladegrenze. Ein alter oder lediglich beobachteter Live-Marker kann keine Eigentümerrechte selbst erzeugen; Diagnosefelder trennen erwarteten, bestätigten und unterdrückten Ausgang.
- 🧭 **Owner-Diagnose bleibt eigentümerspezifisch:** `hard_export_owner_unconfirmed` gilt ausschließlich, wenn der Plan ausdrücklich den externen E3/DC-/Luox-Owner erwartet. Der legitime lokale Storage-Manager-Owner erzeugt keinen falschen externen Owner-Blocker.
- 🗣️ **DV-Haltebetrieb verständlich angezeigt:** Aktiver Ladeblock und beide Schutz-Fallbacks erscheinen in Desktop- und Mobilansicht als „Speicherplatz halten“ statt mit internen englischen Aktionsnamen. Die Begründung beschreibt den auf 0 W gesetzten Laderahmen als Sollvertrag und stellt klar, dass Hausversorgung nur innerhalb der weiterhin vorrangigen Schutzgrenzen aus dem Speicher erfolgen darf.
- 🧭 **Ein eindeutiger Speicherstatus im Dashboard:** Status, Titel und angezeigter Ausführungseigentümer stammen gemeinsam aus dem finalen Storage-Manager-Zyklus. Ein älteres Wallboxbudget darf diese Anzeige nicht mehr teilweise überschreiben; echte Wechsel zwischen DV-Slot und E3/DC-AUTO bleiben dagegen als fachlicher Zustandswechsel sichtbar.
- 🧾 **DV-Plan und tatsächliche Wirkung getrennt:** Ein wirtschaftlich geplanter `PV_STORE`-Kandidat bleibt im zugehörigen Viertelstundenfenster nachvollziehbar, erscheint bei einem gebundenen Ausführungsblock jedoch grau als „aktuell nicht ausgeführt“. Ausgewählte Aktion, Freigabeflags und Wirkung werden atomar aus demselben Registry-Vertrag projiziert; der abgelehnte Kandidat bleibt getrennt und kann keine Flags oder Wirkung erben. Die Runtimewirkung „Laderahmen 0 W“ wird nur bei exakt plan-, slot- und fenstergebundenem Ladeblock samt frischem bestätigtem Readback ausgewiesen. Fensterenergie, Verbraucherbudget und tatsächlicher Speicherrahmen bleiben getrennt; veraltete oder fremde Laufzeitdaten dürfen den Plan nicht umdeuten.
- 🏠 **Zusatzwechselrichter für Hausversorgung getrennt vorbereitet:** Neben `Aus`, reiner Reservestützung und wirtschaftlicher Nutzung existiert eine eigene Auswahl für prognostizierte Hausversorgung. Standard bleibt `Aus`; bis zum vollständigen konservativen Quellen-, Bedarfs- und Terminvertrag bleibt die Auswahl sichtbar als nicht entscheidungsfähig gesperrt und kann insbesondere eine bestehende hohe Einspeisevergütung nicht still opfern.

### 🔎 DV-Shadow-Diagnose

- 🔁 **Aktive Eco+-Basisregel und Shadow sauber getrennt:** Die aktive Regelung begrenzt einen gebundenen passiven Eco+-Normalabschnitt in geeigneten, ungeschützten AUTO-Zuständen auf 0 W Ladeleistung. Dem Prognose-Shadow fehlt dieser spätere Runtimezustand; er weist die 0-W-Kante deshalb als bedingten Kandidaten mit `EVIDENCE_LIMIT` aus, statt allgemeine Parität oder eine sichere Zukunftswirkung zu behaupten.
- 🔗 **0-W-Pilot an Action und Planslot gebunden:** Die anlagenspezifische Eco+-Ladebegrenzung ist standardmäßig aus. Nach ausdrücklicher Freigabe greift sie nur bei aktuell aktivierter Direktvermarktung im Modus Eco+, exakt gebundenem Storage-Manager- und Plan-Owner, typisiertem Vertragsstand und noch gültigem Plan. Der hashvalidierte aktuelle kanonische Slot, genau ein über das vollständige Slotintervall passiver Timeline-Vertrag und die aktuelle Policy müssen dieselbe Hausversorgungsaktion und dieselben Zeitgrenzen belegen; fehlende, alte, mehrdeutige, überlappende oder aktive Slots bleiben wirkungslos.
- 🧷 **Aktive Wirkung vollständig identifiziert:** Owner, Controller, Vertragsversion, Aktiv-/Shadow-Zustand, zulässige Befehle, Zeitfenster, Policy und Action werden gemeinsam bis zum Laufzeitpfad gebunden. Eine wirtschaftliche Headroom-Exportaktion darf den Hausversorgungsvertrag nicht wiederverwenden und bleibt ohne eigenen kanonischen Wirkungsvertrag fail-closed.
- 🌞 **Punktprognose bleibt Diagnose, keine Zukunftsfreigabe:** Eine deterministische Punktprognose allein begründet keinen zusätzlichen Ladeblock für ein späteres PV-Fenster. Der befehlsfreie Shadow weist diese Empfehlung als unzureichende Evidenz aus; eine spätere prognosebasierte Entscheidung benötigt quellengetrennte, konservativ kalibrierte PV-/Lastszenarien, eine vollständige Topologie und einen konkreten Bedarfstermin.
- 📊 **FIELD-Quantile strikt gebunden:** Eine spätere FIELD-Aktivierung akzeptiert P10/P50/P90 für PV und Last nur vollständig, frisch, quellen- und revisionsgebunden sowie mit ausdrücklich deklarierter CDF- oder Überschreitungs-Konvention und gültiger Reihenfolge. Für Regelwirkung müssen zusätzlich Ausgabezeit und Vorlaufklasse, Kalibriermethode, -revision und -fenster, mindestens 96 Stichproben an sieben Tagen sowie die ausdrückliche Nutzungsfreigabe für E3/DC-DC, Zusatz-AC und Last gemeinsam gebunden sein. Punktwerte werden nicht als P50 ergänzt; jede Lücke bleibt `EVIDENCE_LIMIT`.
- 🧮 **Reserveklassen statt vermischter Sollwerte:** Physische Notstromreserve, geschützter Haus-/Nachtbedarf und weiches Ladeziel sind getrennt. Eine bereits vorhandene Bedarfsreserve darf ohne Zukunftsbehauptung bewahrt werden; fehlt sie, bleibt der Shadow bis zu einem typisierten Wiederbefüllungspfad wirkungslos. Auch ein Wirtschafts-Export kann den höheren Schutzboden nicht durch ein kleineres Slotbudget absenken.
- 🕒 **Viertelstündliche Planhistorie:** Eingabe, Plan und Begründungen des Shadows werden in einer privaten, unveränderlichen und begrenzten Historie gespeichert. Plan- und Begründungsrevisionen machen nachträgliche Änderungen sichtbar; identische Viertelstunden werden nicht mehrfach archiviert und fehlende Historie wird nicht erfunden.
- 🛡️ **Weiterhin ohne Hardwarewirkung:** Jeder Historieneintrag muss den befehlsfreien Vertrag, den Storage Manager als einzigen Runtime-Owner und genau einen RSCP-Ausgang bestätigen. Ungültige, unvollständige oder zu große Datensätze werden verworfen; der Shadow verändert weder Konfiguration noch Hardwareausgänge.
- 🔐 **Authentisierter Snapshot-Transport:** Master und Shadow müssen dasselbe bewusst gesetzte 64-stellige Peer-Geheimnis besitzen. Ohne gültiges Token bleibt der Shadow vor jedem Netzwerkzugriff pausiert; der Master prüft es konstantzeitlich, bevor eine Betriebsressource geöffnet wird. Übertragen werden ausschließlich feste, positiv typisierte Projektionen ohne Anlagenkennungen, Zugangsdaten oder freie Kommandofelder. Fehlende, veraltete oder unvollständige Pflichtdaten erzeugen keine neue Vergleichsentscheidung und alte Preimages erscheinen nicht als frisch.

### 📈 Prognoseevidenz

- 🧭 **Vorlaufzeiten getrennt bewertet:** Die optionale PV-Diagnose trennt Forecast-/Ist-Vergleiche in 0–2, 2–6, 6–24, 24–48 und 48–72 Stunden. Bewertet wird ausschließlich eine vor dem Zielslot veröffentlichte, revisions- und quellengebundene Prognose; alte Sidecar-Erfassungszeiten werden nicht rückwirkend als echte Ausgabezeit umgedeutet.
- 📐 **Punktprognose bleibt Punktprognose:** Der sichtbare E3/DC-DC-Wert ist ausdrücklich als deterministische, nachbearbeitete Punktprognose gekennzeichnet. Ohne deklariertes Quantilniveau und eindeutige CDF-/Überschreitungs-Konvention wird weder P50 noch eine probabilistische Güte behauptet.
- 🗺️ **Flächenzuordnung zuverlässig speicherbar:** Der Konfigurationseditor serialisiert die sichtbare PV-Topologie auch beim Speichern eines einzelnen Abschnitts. Vollständige alte FC-Flächen und ihre vorhandenen Solcast-Zuordnungen werden ohne erfundene gemeinsame Wechselrichtergruppe vorbefüllt; bereits gültige, historisch als JSON-Text gespeicherte Topologien werden beim Lesen normalisiert und erst beim nächsten bewussten Speichern migriert. Zielgruppe und Allokationsliste können sich nicht mehr widersprechen, und Validierungsfehler werden nicht pauschal als Rechteproblem ausgegeben.
- 🧪 **Vollständigkeit vor Gütesiegel:** „Diagnostisch“ setzt neben 96 ertragsrelevanten Viertelstunden und sieben Vergleichstagen eine vollständige Forecast-/Ist-Abdeckung voraus. Selektiv fehlende Historie bleibt vorläufig und kann die Kennzahlen nicht still als belastbar erscheinen lassen.
- 📏 **Prognose gegen Historienreferenz:** Zusätzlich zu Bias und WAPE zeigt die Diagnose RMSE und den Skill gegenüber der bei Ausgabe bereits bekannten Tagespersistenz, getrennt nach Vorlaufzeit. Die Referenz verwendet denselben UTC-Slot des Vortags, ist damit frei von Zukunftswissen und bleibt reine Diagnose.
- 🔗 **Unveränderliche Prognoseausgabe:** Die Diagnose bindet echte Producer-Ausgabezeit, lokale Methoden- und Nachbearbeitungsrevision, Topologie, Quellenkomposition und sämtliche UTC-Zielslots an eine gemeinsame Issue-ID. Der vollständige Vertrag steht nur einmal im Forecast; jeder Slot trägt dieselbe ID. Eine unbekannte externe Modellversion bleibt ausdrücklich `EVIDENCE_LIMIT`, und Datei- oder Erfassungszeit werden nicht als Producer-Zeit umgedeutet.
- 🧾 **Kohortenwechsel ohne scheinbaren Datenverlust:** Nach einem Producer-Vertrags-, Methoden- oder Topologiewechsel zeigt die Diagnose aktuelle und zuvor erhaltene Vergleichstage getrennt an. Alte Rohdaten bleiben unverändert, werden aber niemals mit der neuen revisionsgebundenen Kohorte vermischt. Der Methodenstand wird beim Prozessstart gebunden, die Prognosedatei atomar in der RAM-Disk ersetzt und ein fehlender Producer-Vertrag erscheint mit seinem konkreten `EVIDENCE_LIMIT`-Grund.
- 🔎 **Evidenzgrenzen sichtbar:** Nur E3/DC-DC-PV besitzt derzeit ein gültiges Forecast-/Ist-Paar. Zusatzwechselrichter, Haus, Wärme und Wallbox sowie Abregel-, Clipping- und externe Abschaltfilter bleiben ausdrücklich `EVIDENCE_LIMIT`.
- 🔐 **Diagnoseaktivierung als gebundene Transaktion:** Die Webauswahl meldet „aktiv“ erst nach erfolgreichem Speichern, vorhandener Unit sowie belegtem Enable und Start. Schlägt ein Schritt fehl, werden Konfiguration und Dienstzustand auf den zuvor gebundenen Stand zurückgeführt; ein unprivilegierter oder unvollständiger Aufruf bleibt wirkungslos.
- 🛡️ **Keine Regelwirkung:** Die Diagnose darf weder eine Speicher-, Wärme-, Wallbox- oder Direktvermarktungsentscheidung freigeben noch Modell oder Konfiguration automatisch ändern.

### ♨️ Wärme-Shadow

- 🔎 **Veröffentlichbarer Diagnosevertrag:** Der revisionsgebundene Wärme-Intent ist strikt befehlsfrei, schreibgeschützt und nicht ausführbar. Er kann konservative Wärmebedarfs- und PV-Quantile vergleichen, besitzt aber keinen Treiber- oder Hardwareausgang.
- 🛡️ **Hochpreisfenster ohne Freigabe wirkungslos:** Der allgemeine Hochpreis-Kandidat darf weder eine Wärmepumpenpause noch einen Warmwasserabbruch auslösen. Dafür wäre zusätzlich zum zentralen Heat-Runtime-Schalter ein eigener ausdrücklicher Aktivierungsvertrag erforderlich; der echte Negativpreis-Sonderpfad bleibt davon getrennt.

### ❄️ Klima-Cloud

- 🕒 **Toshiba-Login schont die Ratenbegrenzung:** Ein gültiges Sitzungstoken wird ausschließlich im Prozess-RAM wiederverwendet. Erst ein bestätigter HTTP 401 erlaubt genau eine neue Anmeldung; HTTP 429 übernimmt `Retry-After` oder fällt auf einen begrenzten stufenweisen Rücksetzzeitraum zurück, der über einen Dienstneustart in der vorhandenen RAM-Statusdatei erhalten bleibt. Die Oberfläche zeigt Ratenbegrenzung und nächsten Versuch getrennt an, ohne Token zu speichern oder Klimakommandos freizugeben.

### 🔌 Wallboxen, Fahrzeuge und Lastspitzen

- 🚙 **Neue Stecksession vor jeder Regelpause erkannt:** Eine frische physische Ab-/Ansteckfolge der openWB Pro wird jetzt bereits beim Statusreadback verarbeitet und nicht mehr durch `Aus`, manuelle Pause oder Pre-Dump-Wartepfade übersprungen. Der erste Startauftrag einer neuen Sitzung ist dadurch wieder immer der Sollstrom; CP-Wake-ups folgen erst nach erfolgloser Wartezeit.
- 🧾 **CP-Versuche nur mit freiem Hardwareausgang gezählt:** Ein belegter Ausgangsslot verschiebt den Wake-up auf den nächsten Managerzyklus, ohne das begrenzte CP-Budget zu verbrauchen. Ab der tatsächlichen Ausgangskante bleibt ein unbestätigter Versuch dagegen bewusst fail-closed gezählt und wird eindeutig diagnostiziert.
- 🔒 **Direkter openWB-Webausgang stillgelegt:** Der frühere Web-Proxy nimmt keine Stellwerte mehr an und baut keine Wallboxverbindung auf; nach Authentifizierung und CSRF-Prüfung antwortet er mit HTTP 410. Nur zentrale Wallbox-Policy und Wallbox-Manager senden Hardwarebefehle.
- 🔐 **Genau ein Wallbox-Manager-Prozess:** Vor Hardwareerkennung und Treiberaufbau erwirbt der Manager exklusiv eine Sperre in der RAM-Disk. Ein zweiter Prozess beendet sich fail-closed, bevor er eine Wallbox entdecken oder ansteuern kann. Der frühere Web-Schreibpfad über `e3dc.wallbox.txt` ist ebenfalls wirkungslos; der getrennte Firmware-Wartungspfad bleibt erhalten.
- 🧘 **Ruhiger Speicher-Owner:** Wallbox-Sollstrom, Batteriehinweis, gestecktes Fahrzeug und autorisierter Start beanspruchen den Speicher-Owner nicht mehr. Erst frische, valide reale Fahrzeugleistung ab der physikalischen Mindestleistung öffnet den Wallbox-Freilauf; fällt sie weg, übernimmt die Speicherführung trotz laufender Haltezeit sofort wieder die Ladekurve. Startbudget und Wh-Puffer bleiben davon unberührt beim Wallbox Manager.
- 🚦 **Frischer Wallboxstart ohne Altpfad:** Eine aktuell verbundene, steuerbare Wallbox erhält ihre Startleistung direkt aus dem zentralen Gesamtwattrahmen. Ein früherer Nebenpfad darf weder ein 0-W-Startangebot vortäuschen noch Leistung zusätzlich erzeugen; nicht angenommene Freigabe wird im Folgezyklus anhand des frischen Istwerts wieder verteilt.
- 🚗 **Fahrzeug an die Stecksession gebunden:** Statische Wallboxzuordnung, Cloud- oder SoC-Profil dürfen nicht mehr beweisen, welches Fahrzeug aktuell angeschlossen ist. Eine kurz gelatchte Identität wird nur innerhalb derselben exakt passenden Stecksession wiederverwendet.
- 🛣️ **openWB-Reichweite bleibt maßgeblich:** Eine frische, zur aktuellen Stecksession und zum Fahrzeug passende Gesamtreichweite der openWB wird direkt angezeigt. Die Profilrechnung dient nur noch als Rückfall bei fehlender, veralteter oder identitätsfremder Quelle; geladene und gesamte Reichweite bleiben getrennte Werte.
- ⚡ **Phasenabhängige OBC-Grenzen:** Bestätigte Fahrzeuggrenzen für ein-, zwei- und dreiphasiges Laden werden erst nach sicherer Sessionzuordnung und nach der physisch wirksamen beziehungsweise gewählten Phase unmittelbar am einzigen Hardwareausgang angewendet. Ohne bestätigten Match bleibt die Wallbox- und Hardwaregrenze maßgeblich.
- 📉 **Wallboxen in der Lastspitzenbegrenzung:** Flexible Wallboxleistung erhält nur den belegten Restspielraum der laufenden Zähler-Viertelstunde nach Grundlast und bisherigem Netzbezug. PV-Überschuss wird nicht als Lastspitze behandelt; Mindestleistung, Hausanschluss- und Gerätegrenzen bleiben erhalten.
- 🛡️ **Keine erfundene Viertelstundenreserve:** Ist die Messhistorie lückenhaft, veraltet oder ungültig, erzeugt die zentrale Wallbox-Policy kein Lastspitzenbudget. Ein Rahmen unterhalb der physikalischen Mindestleistung führt zu einem sauberen Stopp statt zu einer instabilen Kleinstleistung.
- 👻 **Keine deaktivierten Phantom-Wallboxen:** Explizit ausgeschaltete oder nicht konfigurierte Wallbox-Slots werden vor Session-, MQTT-/HA-, Historien- und Peak-Bildung entfernt. Alte Cache-, Enable- oder Messwerte können insbesondere eine deaktivierte zweite Wallbox nicht wieder einblenden.
- 🧾 **Optionale Wallboxfelder ohne PHP-Warnschleife:** Fehlt ein deaktivierter Ladepunkt in der Live-Projektion, übernimmt die Verlaufserfassung neutrale Phasenwerte und einen unbekannten Verriegelungsstatus. Dadurch entstehen weder falsche Messwerte noch minütliche Apache-Fehlerlogeinträge.
- ⚡ **Wattbudget eindeutig je Wallbox übersetzt:** Das verfügbare Leistungsbudget wird anhand der frischen Phasenzahl und der jeweiligen Gerätegrenze in Ampere je Phase übersetzt. Eine unbekannte Phasenlage oder ein Budget unterhalb der physikalischen Mindestleistung bleibt bei 0 A; laufende Wallboxen und Prioritäten werden reihenfolgeunabhängig berücksichtigt.
- 🔒 **Stromangebot überschreitet das kW-Budget nicht:** Für die harte Amperefreigabe zählt immer die nominal mögliche Leistung von 230 V je aktiver Phase. Eine vorübergehend oder dauerhaft geringere Fahrzeugabnahme bleibt Diagnose und kann das gemeinsame Leistungsbudget weder in mehr Ampere umrechnen noch nach einem späteren Hochrampen überziehen.
- 🧮 **Gemeinsames Gruppenbudget ohne Doppelbelegung:** Das absolute Wattbudget reserviert eine real laufende, extern beobachtete, pausierte oder kurzzeitig statusgestörte Wallbox genau einmal, bevor der Rest verteilt wird. Ungültige, veraltete, degradierte oder glitch-behaftete Statuswerte erhalten keine neue Zuteilung; eine Strom-mal-Phasen-Schätzung ist nur mit einem höchstens 15 Sekunden alten bestätigten Ausgangsbeleg zulässig.
- 🔐 **Wallboxanteil exakt versiegelt:** Der Wallbox Manager übernimmt ausschließlich den für Wallboxen autorisierten Wattanteil der aktuellen Storage-Entscheidung. Widersprüchliche doppelte Allokationsflächen, nachträglich neu versiegelte Fremdansprüche oder eine nur teilweise passende Entscheidungsgeneration ergeben 0 W statt eines permissiven Ersatzbudgets.
- 🛟 **Ein gemeinsames 40-Wh-Gruppenkonto:** Der Start-/Mindestleistungswächter gilt einmal am Netzanschlusspunkt und wird bei zwei Wallboxen nicht verdoppelt. Seine 180-Sekunden-/40-Wh-Stützung beginnt erst nach belegtem Hardwareausgang und bleibt an die aktuelle Stecksession gebunden; reicht das Restbudget nicht für beide, erhält gemäß Gleichverteilung oder Priorität wenigstens eine laufende Ladung den Mindestbedarf, soweit harte Grenzen es erlauben.
- 🖥️ **Leistung statt mehrdeutiger Gruppenampere:** Die gemeinsame Obergrenze wird als kW-Cap angezeigt. Ampere, wirksame Phasenzahl, kW und kVA erscheinen je Ladepunkt in dessen eigener Zeile, damit ein- und dreiphasige Werte nicht verwechselt oder dem falschen Fahrzeug zugeordnet werden.
- ℹ️ **Minderabnahme neutral diagnostiziert:** Erst wenn ein unverändertes Stromangebot mindestens 45 Sekunden anliegt und die reale Ladeleistung deutlich darunter bleibt, erscheint der neutrale Hinweis „Abnahme unter Stromangebot“. Er unterscheidet zulässige Stromobergrenze und tatsächliche Fahrzeugabnahme, ohne vorschnell einen Fahrzeugfehler zu behaupten oder steuernd einzugreifen.
- 🧾 **Sendebeleg und physische Wirkung getrennt:** Nur ein tatsächlich ausgegebener Befehl gilt als Sendebeleg; blockierte oder gedrosselte Ausgänge melden keinen Scheinerfolg. Ein bestätigter Stoppbefehl setzt die gemessene Last erst nach einem frischen 0-W-/Nicht-Laden-Readback auf null. Bei einer kurzen Statusstörung bleibt die zuletzt belegte reale Leistung reserviert, bevor Restleistung verteilt wird.
- 🧩 **Kurzer 0-W-Status beendet keine openWB-Ladung:** Ein vermeintliches Fahrzeugladeende muss innerhalb derselben Stecksession durch mindestens drei frische, zeitlich getrennte Rückmeldungen während mindestens 45 Sekunden bestätigt werden. Während der Prüfung hält der Manager das bereits freigegebene Stromangebot ohne CP-Unterbrechung oder Startwiederholung; veraltete, unklare oder sitzungsfremde Werte verwerfen den Kandidaten.
- 🚦 **Start-Retry hat Vorrang vor Keepalive:** Solange eine openWB Pro nach der Stromfreigabe noch keine reale Ladeleistung meldet, sendet der Manager keinen allgemeinen Aufwärts-Keepalive. Der einzige Hardwareausgang bleibt dadurch für den zeitlich begrenzten kanonischen Start-/Wake-up-Retry frei; eine sichere Absenkung eines noch zu hohen physischen Angebots bleibt vorrangig möglich, und erst eine physisch laufende Ladung darf ein verlorenes Stromangebot per Keepalive erneuern.
- ⏱️ **Startantwortfrist strikt an die Stecksession gebunden:** Eine ältere Startzeit darf eine zuvor real ladende oder neu angesteckte openWB Pro bei einem späteren 0-W-Fenster nicht sofort als abgelehnten Start stoppen. Die Frist beginnt ausschließlich nach einem in derselben frischen Stecksession tatsächlich ausgegebenen positiven Stromangebot; veraltete, degradierte, sitzungsfremde oder nur vorgemerkte Starts zählen nicht. Phasen-/Wake-up-Warten pausiert die Frist, und die Ladeende-Entprellung erhält zuerst ihre vollständige Prüfzeit.
- 🧱 **Aktive Haltezustände halten auch das aktuelle Cap ein:** Liegt ein früheres Stromangebot oberhalb des neuen Leistungsbudgets, senkt der einzige Wallbox-Ausgang es noch im selben Zyklus ab. Ein Halt darf das Angebot niemals erhöhen; fällt die zulässige Leistung unter die physikalische Mindestleistung, wird stattdessen ein typisierter Stopp ausgeführt.
- 🔁 **openWB-Pro-Phasenwechsel an echte Rückmeldungen gebunden:** Settle- und Sperrzeiten beginnen erst mit dem erfolgreichen Phasenbefehl, und der Wiederanlauf benötigt anschließend einen frischen Geräte-Readback. Die mindestens 480 Sekunden lange Schutzzeit sperrt ausschließlich einen weiteren Phasenwechsel, nicht die bestätigte Wiederaufnahme der Ladung.
- 💾 **Auto-Save nicht durch RAM-Cache blockiert:** Wallbox-Einstellungen binden weiterhin Konfiguration, Pläne, Fahrzeugprofile und Schutzflags gegen echte Paralleländerungen. Der jederzeit neu erzeugbare Konfigurationscache in der RAM-Disk ist dagegen keine Transaktionsautorität mehr und kann einen legitimen Speichervorgang nicht als vermeintliche Paralleländerung abweisen.

### ♨️ Flexible Wärmeverbraucher

- 🧮 **Ein summenerhaltender Gesamtwattrahmen:** Wallboxen, Wärmepumpe und Heizstab erhalten disjunkte Teilbudgets aus genau einem verfügbaren Leistungsrahmen nach der konfigurierten Verbraucherpriorität. Eine Safety-Kürzung darf nur den betroffenen Ausgang reduzieren und die frei gewordene Leistung nicht innerhalb derselben Entscheidungsgeneration heimlich neu vergeben.
- 🔄 **Nicht angenommene Leistung wird wieder frei:** Eine Startbereitschaft reserviert Leistung nur befristet. Danach bindet ausschließlich frische gemessene Leistungsaufnahme den tatsächlich genutzten Anteil; der übrige Rahmen steht im nächsten Zyklus wieder den anderen Verbrauchern zur Verfügung. Bereits laufende, unter ihre Startschwelle modulierende Geräte bleiben mit ihrer exakten Istleistung bilanziert.
- ⏱️ **Luxtronik-Anlauf physikalisch abgebildet:** Die Wärmepumpe erhält ein absolutes 150-Sekunden-Anlauffenster für Signalerkennung, Pumpenvorlauf und Verdichterstart. Eine geringe Pumpenaufnahme um 150 W gilt als belegter Vorlauf, aber noch nicht als Verdichterannahme und verlängert die Frist nicht rollierend. Danach bindet auch ein weiterhin bestätigtes SG-/Relais-Signal keine volle Startreserve mehr: Nur die tatsächlich gemessene Leistungsaufnahme bleibt bilanziert, der Rest wird im nächsten Zyklus neu verteilt; ein später anlaufender Verdichter wird mit seiner frischen Istleistung übernommen. Die SG-/Boost-Freigabe selbst bleibt dabei bestehen, solange der fachliche Wärmebedarf gilt; nur ihr ungenutztes Leistungsbudget wird freigegeben.
- 🔐 **Pro3EM als typisierter Wärmepumpen-Owner:** Der Shelly-Pro3EM-Pfad liest Messung und Relaiszustand in jedem Zyklus strikt zurück und bindet Schema, Provider, Aktor-Owner, innere Messzeit, Leistung sowie Signal- und Rücknahmesemantik. Fehlende, veraltete, widersprüchliche oder konkurrierende Quellen erzeugen keinen neuen Start. Im reinen Beobachtungsmodus wird eine frische Istleistung bilanziert, aber kein Relaisbefehl freigegeben.
- 🕰️ **Schutzzeiten über Neustart und Uhrsprung:** Anlauflease, 40-Wh-Wächter, Mindestlaufzeit und Phasenwechsel verwenden monotone, persistierbare Zeitverträge. Ein Prozessneustart oder eine vor- beziehungsweise zurückspringende Systemuhr kann diese Schutzzeiten weder verkürzen noch unbemerkt neu beginnen lassen. Gespeichertes Wärmepumpen-Signalbookkeeping wird nach einem Neustart erst durch einen frischen, typisierten Aktor-Readback wieder zur laufenden Halteinformation; Sollcache oder alte Statusdatei allein erzeugen weder Reserve noch Ausgang.

### 📊 Ladekurve, Diagramme und Live-Daten

- 🧭 **Nur die passende Prognose:** Bei aktiver Direktvermarktung zeigt das Dashboard ausschließlich den gebundenen DV-Fahrplan; ohne Direktvermarktung ausschließlich die Standardprognose. Auch im Ladekurvenfenster erscheint nur noch die zum Betriebsmodus passende Kurve statt zweier widersprüchlicher Diagramme.
- 🔋 **Aktueller SoC bleibt ein Messwert:** Der aktuelle Hausbatterie-SoC wird als eigener Punkt gezeigt und verändert keine geplante Kurve. Er benötigt einen frischen, zeitlich widerspruchsfreien Messvertrag; fehlt dieser, bleibt der Punkt leer, statt einen alten Verlaufs- oder Planwert als aktuell auszugeben.
- ⚡ **Schnellere und lesbarere Prognose:** Plan-, DV- und Diagnoseverträge werden je Anfrage einmal gebunden und über einen Zeitindex den Diagrammpunkten zugeordnet. Wenige Achsenmarken, sichtbare Tageswechsel und vollständige Datumsangaben im Tooltip machen Prognose und Ladekurve auch über mehrere Tage übersichtlich.
- 📱 **Livewerte nach PWA-Standby sofort aktuell:** Beim Zurückkehren über Sichtbarkeit, `pageshow`, Fokus oder Netzwerk-Wiederkehr wird eine hängende alte Liveabfrage abgebrochen und genau eine neue Request-Generation gestartet. Verspätete Antworten können keine jüngeren Werte mehr überschreiben; abgelaufene CSRF-Sitzungen werden einmalig neu gebunden und eine erforderliche PIN führt in den Sperrbildschirm statt in einen dauerhaften Offline-Zustand.
- 🐛 **Partielle WebSocket-Daten erhalten den Plan:** Reine Messwerttelegramme leeren vollständige Soll-, Zielkorridor-, PV- und Direktvermarktungskurven nicht mehr. Desktop und Mobilansicht verwenden denselben zusammenführenden Cache; erst ein belegter Planwechsel verwirft die alten Kurven.
- 🧭 **Kurve aus gültigen Ankern:** Fehlt in einem partiellen Snapshot die slotweise Zielprojektion, kann die Oberfläche den sichtbaren Sollpfad aus den gültigen eingefrorenen Kurvenankern rekonstruieren. Die Regelentscheidung selbst wird dadurch nicht verändert.
- ⚡ **Schneller erster Diagrammaufbau:** Die SoC-Historie wird über einen engen Verlaufspfad nachgeladen und blockiert nicht mehr die erste sichtbare Darstellung.
- 🔄 **Keine verspäteten oder übernommenen Diagrammzustände:** Live-, Prognose-, Hybrid- und Preisdiagramme besitzen getrennte Request-Generationen. Ein Moduswechsel entwertet alte Antworten und Auto-Refresh-Timer sofort und baut den Diagrammkontext neu auf. Dadurch übernimmt weder die 72-Stunden-Prognose Achse oder Tooltip eines vorherigen Verlaufs noch ein anschließend gewähltes Verlaufsfeld die Datumsachse der Prognose.
- 🗓️ **DV-Planfenster mit eindeutigem Tagesbezug:** Der wirksame Plan zeigt heutige Slots weiterhin kompakt, kennzeichnet morgige Fenster mit „Morgen“ und spätere Fenster mit Datum. Dadurch sehen korrekt nach vollständigem Timestamp sortierte Folgetagsslots nicht mehr wie rückwärts einsortierte Uhrzeiten aus; Mitternacht und Zeitumstellung bleiben eindeutig.
- 🔥 **Pre-Dump verständlich benannt:** Die Oberfläche weist ausdrücklich darauf hin, dass ein freigegebener Heizstab-Pre-Dump Speicherenergie in Wärme verschieben kann. Die Funktion bleibt standardmäßig ausgeschaltet.

### 🚀 Performance und Datenträgerschonung

- 🧠 **Ein gebundener Planobjektgraph:** Der Storage-Plan wird je Dateigeneration nur einmal validiert, eingefroren und im Prozess geteilt. Unveränderte Abrufe öffnen und hashen die mehrere Megabyte große Plandatei nicht erneut; ein Austausch mit gleicher Größe und Zeitstempel wird weiterhin über die Dateigeneration erkannt.
- 🔄 **Eingangsgebundene Neuplanung:** Ändern sich Konfiguration oder semantisch relevante Wetterdaten während einer Berechnung, wird genau einmal auf dem neuen Eingangssatz nachgerechnet. Reine Diagnosefelder lösen keine teure Neuplanung aus; dauernd wechselnde Eingänge führen nicht in eine Endlosschleife.
- 🧩 **Interne Verbraucher ohne PHP-Schleife:** WebSocket, MQTT, Matter und Watchdog lesen einen begrenzten, validierten RAM-Snapshot direkt. Sie erzeugen nicht mehr im Hintergrund fortlaufend vollständige Apache-/PHP-Liveabfragen; ungültige oder veraltete Eingangsdaten bleiben fail-closed.
- 🌐 **Gebündelte Web-Liveabfrage:** Eine Dashboard-Seite teilt einen laufenden Live-Request und verteilt dessen Ergebnis an ihre Ansichten. Die breite Live-Erzeugung ist eine authentifizierte POST-Operation; parallele Aufrufe warten begrenzt auf denselben RAM-Cache statt mehrere teure PHP-Prozesse aufzubauen.
- 🧹 **Erfolgreiche Liveabfragen ohne Access-Log-Schreibsturm:** Ausschließlich erfolgreiche 2xx-Antworten des gebündelten Live-POSTs, des read-only Wallbox-Snapshots und des read-only Watchdog-Status werden nicht mehr dauerhaft protokolliert. Fehler, Umleitungen, Authentifizierung, Installation, Administration und alle anderen Endpunkte bleiben vollständig im Apache-Accesslog sichtbar.
- 🌡️ **Klima-Historie mit gebündelten Schreibzugriffen:** Das einstellbare Erfassungsintervall und alle maschinenlesbaren Messpunkte bleiben erhalten, werden aber im RAM gesammelt und spätestens alle fünf Minuten beziehungsweise beim geordneten Dienstende tageweise angehängt. Ein harter Stromausfall kann dadurch höchstens die noch nicht geschriebenen fünf Minuten verlieren; bestehende Historien, ML-Auswertung und Aufbewahrung bleiben unverändert.
- 💾 **Laufzeitstatus zuerst in der RAM-Disk:** Häufig wechselnde Energie-, Fahrzeug-, Wallbox- und Rettungszustände werden flüchtig aktualisiert. Für den Wiederanlauf werden semantische Änderungen und sicherheitsrelevante Übergänge sofort, aktive Zustände höchstens alle zwei Minuten und verbundene ruhende Fahrzeugsitzungen höchstens alle 15 Minuten dauerhaft gesichert. Ein bestätigtes Sitzungsende erzeugt genau eine Abschlusskante und danach keinen Heartbeat; unkritische letzte Minuten können nach einem harten Stromausfall bewusst fehlen.
- 🛡️ **RAM-Disk bleibt zwingend flüchtig:** Bare-Metal-Dienste erhalten eine direkte systemd-Startsperre auf den exakten `tmpfs`-Mount; Docker prüft denselben Vertrag vor Apache und den Laufzeitdiensten. Ein fehlender Mount, Root-Dateisystem-Fallback oder falscher Dateisystemtyp stoppt die betroffenen Produktdienste fail-closed, während Reparatur- und Wächterpfade erreichbar bleiben.
- 📉 **Plausibilitätsereignisse statt Schreibsturm:** Gleichbleibende Messwertfehler werden als gewichtete Fenster mit Übergang, 15-Minuten-Heartbeat und sauberem Abschluss geführt. Abgeschlossene Tageslogs werden inhaltlich geprüft, atomar komprimiert und nach 30 Tagen begrenzt; Recovery und dünne Messfenster verfälschen weder Ereigniszahlen noch Burst-Diagnosen.
- ♨️ **Luxtronik-Minutenwerte im RAM, kompaktes Archiv:** Der vollständige Minutenverlauf bleibt für Liveauswertung und ML in der RAM-Disk. Persistent entsteht höchstens ein kompakter Datensatz je fünf Minuten; partielle letzte Zeilen nach Stromausfall werden beim Wiederanlauf sicher getrennt und der RAM-Puffer bleibt auch unterhalb des Byte-Limits hart begrenzt. Das kompakte Betriebsarchiv besitzt einen eindeutigen Aufbewahrungsvertrag von sieben Tagen.
- 📚 **Wallbox-Historie ohne Vollscan pro Takt:** Tageswerte werden je Dateigeneration einmal streaming-basiert ermittelt und im RAM wiederverwendet. Die Webansicht hält nur die neuesten Einträge für die Darstellung, während Summen über die vollständige Datei korrekt bleiben.
- 🗜️ **Entscheidungsverläufe gebündelt:** Normale Speicher-, EMS-, Wallbox- und Energie-Manager-Bewegungen werden im RAM zusammengefasst und höchstens alle fünf Minuten komprimiert geschrieben; bestätigte Aktor-, Readback-, Schutz-, Stale- und Kontextwechsel bleiben sofort sichtbar. Reine Empfehlungen lösen keine kritische Persistenz aus. Ein nicht beweisbarer Gzip-Anhang sperrt den Pfad, statt die Historie still zu beschädigen.
- 🗃️ **SQLite ohne stündliche No-op-Schreibvorgänge:** Tages- und Trainingswerte verwenden änderungssensitive UPSERTs; identische Zeilen werden nicht erneut geschrieben. Reguläre Stundenarbeiten teilen eine Transaktion, Schemaänderungen laufen nur bei tatsächlich fehlenden Spalten und Dateirechte werden nur bei einer realen Abweichung gesetzt.
- 🐳 **Begrenzte Docker-Engine-Logs:** Die Compose-Vorgabe rotiert das Engine-Log des Hauptcontainers bei 10 MiB mit drei Dateien und das Watchtower-Log bei 5 MiB mit zwei Dateien. Produkt-, Diagnose- und Historienaufbewahrung behalten ihre getrennten Verträge.

### ♨️ Stiebel-Eltron

- 🐛 **Dokumentierte Statusbits:** Das Statusregister 2501 verwendet B4 für Heizen, B5 für Warmwasser, B6 für den Verdichter, B7 für Sommerbetrieb und B8 für Kühlen.
- 🚿 **Keine Warmwasser-Scheinaktivität:** Betriebsmodus 5 allein wird nicht mehr als aktiver Warmwasserbedarf interpretiert.
- 🛡️ **Frische Herstellerbindung:** Dashboard und Wärmepumpenseite akzeptieren nur erfolgreiche, frische und eindeutig Stiebel-Eltron zugeordnete Livedaten. Veraltete oder fremde Cachewerte werden als veraltet beziehungsweise nicht verfügbar angezeigt statt als scheinbar aktuelle Anlage.

## [5.4.2d] – 2026-07-28

### 📦 Dienst-Wiederanlauf

- 🐛 **Endzustand statt Zwischen-Rückgabecode:** Der Updater bewertet einen erforderlichen Dienst nach `enable` und `restart` anhand des nachweisbaren systemd-Endzustands. Ein zwischenzeitlicher Rückgabecode allein verwirft keinen tatsächlich aktivierten und laufenden Dienst mehr.
- 🔎 **Präzise Fehlerursache:** Bleibt ein erforderlicher Dienst deaktiviert oder inaktiv, enthält das Updateprotokoll den konkreten Enable-, Restart- und Endzustand. Echte Startfehler brechen den Releasewechsel weiterhin fail-closed ab.

### 🔐 Verifizierter Maskenrücklauf

- 🐛 **Optionale fehlende Units:** Eine auf dem Zielsystem nicht installierte optionale systemd-Unit wird beim Maskenrücklauf als legitimer fehlender Zustand behandelt und löst nicht mehr allein durch eine abweichende systemd-Textausgabe einen unbeweisbaren Rollback aus.
- 🛡️ **Maskenschutz bleibt strikt:** Reguläre Unit-Dateien, kanonische `/dev/null`-Masken, unerwartete Links und unlesbare Zustände bleiben getrennt geprüft. Reale Masken- oder Wiederherstellungsabweichungen halten Writer und Aktoren weiterhin sicher gestoppt.

### 📦 Releaseumfang

- 🧹 **Browser-Cache:** Der Service-Worker verwendet die 5.4.2d-Kennung.
- 🛡️ **Keine EMS-Änderung:** Speicher-, Direktvermarktungs-, Wallbox-, Wärme-, Prognose- und Hardwareverträge entsprechen unverändert 5.4.2c.

## [5.4.2c] – 2026-07-27

### 🔌 Wallbox-Netzladeslot

- 🐛 **Wirtschaftlicher Floor blockiert keinen gültigen Slot:** Ein frischer, ausdrücklich gültiger Modus-5-Netzladeslot wird nach bestandenen harten Schutzprüfungen nicht mehr durch `price_plan_storage_protect` beziehungsweise den Pre-Dump-Floor auf 0 A gesetzt.
- 🛡️ **Speicher finanziert das Fahrzeug nicht:** Der Slot hält den Speicher in einem geschützten AUTO-Rahmen. Batterieentladung bleibt auf den nicht durch PV gedeckten Haus- und Wärmepumpenbedarf begrenzt; Wallboxleistung wird nicht als Speicherbedarf eingerechnet.
- 🔐 **Harte Vorränge unverändert:** Nutzer-`Aus`, manuelle und Abort-Sperren, Notstromreserve, Hardware- und Netzlimits, Datenvalidität sowie fehlende oder veraltete Slots bleiben fail-closed. Ohne gültigen Slot bleibt der bisherige Pre-Dump-Stopp wirksam.

### ♨️ Octopus Heat

- 🕒 **Feste Niedrigtariffenster ohne Eco-Zwang:** Die Zeitfenster 02:00–06:00 und 12:00–16:00 werden über eine gemeinsame lokale Tarifzeitachse in `Europe/Berlin` materialisiert und funktionieren unabhängig vom netzdienlichen Eco-Modus.
- 🧭 **Einheitlicher Tarifvertrag:** Wallbox-, EPEX- und Wärmepumpenpfad verwenden dieselbe neutrale Auflösung für wiederkehrende Tarife, ohne einen lokalen Tarif als Börsenpreis umzudeuten.
- 🛡️ **Aktuelle Freigaben bleiben Pflicht:** Wärmepumpen-Automatik, Billigstrom- und Verbraucherfreigabe werden im aktuellen Zyklus erneut geprüft. Fehlerhafte, veraltete oder nach einem Tarifwechsel unpassende Planartefakte schließen sofort fail-closed.

### 🐳 Docker und Release

- 📖 **GHCR und Selbstbau getrennt:** Das veröffentlichte GHCR-Image bleibt der Normalweg. Ein lokaler Entwickler-Build verwendet einen vollständigen Checkout, den lokalen Tag `e3dc-control:local` und einen Compose-Override mit `pull_policy: never`; eine Registry ist dafür nicht erforderlich.
- 🗄️ **Volume-Verträge erklärt:** Daten, Logs, root-private ML-Modelle und optionale Prognosebelege behalten getrennte Rechte-, Aufbewahrungs- und Backupverträge. Es findet keine stille Volume-Migration statt.
- 🧹 **Browser-Cache:** Der Service-Worker verwendet die 5.4.2c-Kennung.

## [5.4.2b] – 2026-07-27

### 📦 Updater-Kompatibilität

- 🐛 **Direkter Alt-Updater-Übergang:** Ein bereits vor dem Zielwechsel gestarteter Updater kann den neuen Finalizer in dem eng gebundenen Kompatibilitätsfall noch aus dem Produktpfad erreichen. Installationswurzel, Ziel-Commit, Version, Tag und Finalizer-Dateien werden vor jeder privilegierten Fortsetzung erneut geprüft.
- 🔐 **Versiegelte Weitergabe:** Der Finalizer wird anschließend einmalig aus einem privaten, root-eigenen und schreibgeschützten Snapshot ausgeführt. Nur ein eindeutiger SHA-/Tag-Erfolgsmarker gilt als Erfolg; der Snapshot wird danach entfernt.
- 🧹 **Erfolg bleibt eindeutig:** Schlägt ausschließlich die abschließende Snapshot-Bereinigung nach einem bereits erfolgreichen Finalizerlauf fehl, bleibt der gebundene Erfolg erhalten und löst keinen falschen Rollback aus. Die Bereinigungsabweichung bleibt sichtbar protokolliert.
- 🛡️ **Keine aufgeweichten Schutzgrenzen:** Symlink-, Hardlink-, Eigentümer-, Modus-, Byte-, Commit-, Versions- oder Bootstrap-Abweichungen bleiben harte Abbruchgründe.

### 📦 Releaseumfang

- 🧹 **Browser-Cache:** Der Service-Worker verwendet die 5.4.2b-Kennung.
- 🛡️ **Keine Regelungsänderung:** Speicher-, Direktvermarktungs-, Wallbox-, Wärme-, Prognose- und Hardwareverträge entsprechen unverändert 5.4.2a.

## [5.4.2a] – 2026-07-27

### 🔋 Speicher-Ladefreigabe

- 🐛 **Keine Selbst-Rückkopplung:** Ein `EMS_USER_CHARGE_LIMIT`-Readback aus frischen, validen `POWER_SETTINGS` gilt nur dann als reflektierter flüchtiger Laderahmen, wenn `maximumladeleistung` ausdrücklich konfiguriert ist und `EMS_USER_CHARGE_LIMIT` sowie `EMS_MAX_CHARGE_POWER` strikt weniger als 50 W voneinander abweichen. Bei fehlenden, veralteten, invaliden oder abweichenden Werten bleibt die USER-Grenze wirksam.
- 🌞 **Kurvenrückstand mit belegtem E3/DC-Pfad:** Liegt der Speicher hinter seiner Ladekurve, öffnet der Manager den Laderahmen in `AUTO` nur bei positiver, frischer E3/DC-only-Evidenz bis `MAX_CHARGE_POWER`. Unbekannte oder veraltete Pfadzuordnung bleibt fail-closed; die Entladung für den Hausverbrauch bleibt offen.
- 🧭 **Externe AC-PV bleibt DC-first:** Bei belegter zusätzlicher AC-PV wird der Laderahmen nicht voll geöffnet, sondern weiterhin sanft nachgeführt und auf die frisch belegte interne E3/DC-PV-Leistung begrenzt. Zusätzliche AC-PV wird nicht als E3/DC-DC-Leistung umgedeutet.
- 🛡️ **Keine Netzladefreigabe:** Die Korrektur fordert weder `GRID` noch einen aktiven Ladebefehl an. Preis-, Lastspitzen- und andere ausdrücklich freigegebene Netzladepfade behalten ihre getrennten Verträge; Nutzer-`Aus`, Notstromreserve und Hardwarelimits bleiben vorrangig.

### 📦 Alt-Updater

- 🐛 **Alte Service-Helfer:** Ein bereits aus 5.4.0a laufender Updateprozess kann nach dem verifizierten Baumwechsel noch die frühere Service-Helper-Signatur im Speicher tragen. Ist die optionale PV-Prognosediagnose ausgeschaltet, wird nur deren Sidecar kontrolliert übersprungen; die Installation der Kerndienste wird dadurch nicht mehr abgebrochen.
- 🛡️ **Explizite Diagnose bleibt fail-closed:** War die Prognosediagnose ausdrücklich aktiviert, erzeugt ein alter Helper keine Unit mit unvollständigem Enable-, Restart- oder Prioritätsvertrag. Der Updater bricht dann mit einem präzisen Hinweis ab und stellt den verifizierten Ausgangszustand wieder her.
- 🔐 **Versiegelter Root-Finalizer:** Nach dem bytegenauen Zielwechsel erzeugt der Updater aus dem freigegebenen Commit einen separaten root-eigenen, schreibgeschützten Ausführungssnapshot. Nur daraus startet der privilegierte Finalizer; Byte-, Modus-, Eigentümer-, Hardlink-, Symlink- und Komponentenabweichungen brechen fail-closed ab.
- 🧭 **Prüfcode und Produktpfad getrennt:** Der Snapshot bestimmt ausschließlich die Herkunft des privilegierten Codes. Installationslogs, systemd-Units, Notifier-Rechte, Web-Wrapper und Sudoers-Einträge werden ausschließlich gegen den doppelt gebundenen Produktpfad erzeugt; kein installierter Dienst verweist nach dem Löschen des Snapshots ins Leere.

### 🔥 Heizstab und Shelly Pro3EM

- 🛡️ **Lokales PV-AUTO AUS ist hart und gehalten:** Nach dem bestätigten 0-W-/AUS-Übergang bleibt der Heizstab aus. PV-Überschuss, Pre-Dump und Marktfreigaben können ihn weder im selben noch in einem unveränderten Folgezyklus erneut einschalten.
- 🛡️ **Hauptschalter schlägt alte Endpunkte:** Bei `heizstab=0` werden noch konfigurierte Heizstab-/Shelly-Aktoren einmal sicher auf 0 W/AUS freigegeben. Automatik, Marktpfad und manueller Vollgasauftrag bleiben danach wirkungslos; ein ausdrücklich als Wärmepumpentyp gewählter Heizstabbetrieb bleibt kompatibel.
- 🔎 **Pro3EM bleibt eigenständig:** Fehlen bei einer Alt- oder Teilkonfiguration die Relaisfreigaben, verwendet der Laufzeitpfad dieselben sicheren Defaults wie die Oberfläche: Relais-ID `-1` und Steuerung aus. Ein separat freigegebener Pro3EM-Wärmepumpenpfad bleibt vom lokalen Heizstab-`PV-AUTO AUS` unabhängig; das globale `AUTO AUS` stoppt und hält beide Pfade.

### 📦 Releaseumfang

- 🧹 **Browser-Cache:** Der Service-Worker verwendet die 5.4.2a-Kennung, damit alte statische Frontenddateien beim Hotfix eindeutig verworfen werden.
- 🐳 **Docker-Dokumentation:** Das veröffentlichte GHCR-Image ist als Normalweg klargestellt. Ein lokaler Selbstbau benötigt einen vollständigen Repository-Checkout als Build-Kontext; Zweck, Rechteklasse, Aufbewahrung und Backupstufe von Daten-, Log-, ML- und Prognosebeleg-Volumes sind getrennt dokumentiert. Die Volume-Topologie selbst bleibt unverändert.
- 🛡️ **Eng begrenzter Hotfix:** Direktvermarktung, Lastspitzenbegrenzung, Wallbox und die fachliche Prognosediagnose entsprechen unverändert 5.4.2. Der Wärmepfad ändert ausschließlich die beschriebenen Nutzer-Aus- und sicheren Default-Kanten.

## [5.4.2] – 2026-07-27

### 🔋 Speicher und Direktvermarktung

- ⚙️ **Lückenloser Tagesplan:** Die Direktvermarktung plant den Tag durchgehend in festen 15-Minuten-Abschnitten. Aktive Speicherfenster, Ladepausen, Verkaufsfenster und passive Hausversorgungszeiten besitzen damit eine eindeutige Semantik; ein bloß künftiges Verkaufsfenster hält den Speicher nicht mehr unnötig fest.
- 🧭 **Saubere Übergänge:** Ein gebundener Abschnitt „Speicherplatz halten“ sperrt ausschließlich das Laden und lässt die Entladung für Hausverbrauch offen. Nach dem letzten PV-Speicherabschnitt geht die Anlage wieder in den passiven E3/DC-AUTO-Betrieb, solange kein stärkerer Storage-Manager-Entscheider wirkt.
- 💶 **Verkaufsfenster:** Wirtschaftlich freigegebene Entladeabschnitte werden nach Wert, verfügbarer Energie, Anlagen- und Notstromreserve geplant. Nicht freigegebene Kandidaten bleiben reine Diagnose und erhalten keinen Hardwareausgang.
- 🌞 **E3/DC-PV-Laderahmen:** Die neue, standardmäßig ausgeschaltete Option begrenzt Kurvenladung und DV-PV-Speichern sanft auf die frisch ermittelte E3/DC-PV-Leistung. E3/DC bleibt dabei in AUTO, Entladen bleibt offen und Leistung eines zusätzlichen AC-Wechselrichters erhöht den Laderahmen nicht. Fehlt ein gültiger PV-Split, werden diese PV-basierten Ladepfade sicher auf 0 W begrenzt. Preis- und ausdrücklich freigegebenes Netzladen bleiben eigenständige Verträge.
- 🔀 **Optionale AC-Speicherroute:** Anlagen mit zusätzlichem AC-Wechselrichter können dessen Energie getrennt für „Reserve sichern“ oder „wirtschaftlich“ freigeben. Standard bleibt `Aus`; E3/DC-DC hat Vorrang, Netzladen wird dadurch nicht freigegeben und unvollständige Topologie- oder DC-Unterdeckungsdaten sperren den Pfad.
- 🛡️ **Befehlsvertrag:** Temporäre `POWER_SETTINGS` bleiben an Owner, Plan, Slot, Datenfrische und typisierten Readback gebunden. Dynamische Speichergrenzen werden ausschließlich flüchtig gesetzt; dauerhafte Geräteeinstellungen werden nicht zyklisch verändert.
- 🔎 **DV-Planer-Shadow:** Ein neuer wirkungsloser Architektur-Shadow bildet jeden 15-Minuten-Slot ausschließlich als Hausversorgung, PV-Speichern, Ladeblock, ausdrücklich freigegebenes Netzladen oder wirtschaftlichen Verkauf ab. Er prüft Planbindung, Datenfrische, Topologie, Netzpunkt, Notstromreserve und verkäufliche Energie, verändert aber weder produktive Plan-/Slot-Identitäten noch den einzigen Hardwareausgang des Storage Managers.

### 📉 Lastspitzenbegrenzung

- ✨ **Peak Shaving am Netzbezug:** Eine neue, standardmäßig ausgeschaltete Regelung begrenzt den mittleren Netzbezug in festen Zähler-Viertelstunden. Sicherheitsabstand, Leistungs- und SoC-Hysterese, Messlückenprüfung sowie Freigabe-Entprellung verhindern ein Flattern der Speichergrenzen.
- 🔋 **Geschützter Puffer:** Die konfigurierbare Speicherschwelle bleibt oberhalb der physischen Notstromreserve. Beim Begrenzen und Halten arbeitet E3/DC weiter in AUTO; der Storage Manager setzt nur flüchtige Lade- oder Entladerahmen und fordert keine Netzeinspeisung an.
- 🔌 **Netz-Nachladung nur mit Freigabe:** Ein Nachladen des Lastspitzenpuffers aus dem Netz ist separat opt-in, an eine lückenlose aktuelle Viertelstunde sowie Hausanschluss- und Leistungsgrenzen gebunden. Standardmäßig bleibt Netzladen aus.

### 🔌 Wallbox-Ladeplanung

- 🕒 **Wiederkehrende Tarife:** Feste Tarife, Octopus Heat und Spezialtarife können ein morgiges 15-Minuten-Ladefenster bereits aus ihrem konfigurierten Tagesprofil planen, auch wenn für morgen noch keine EPEX-Slots vorliegen. Tarifpreis und optionaler Marktpreis bleiben getrennte Felder; dynamische Tarife planen ohne veröffentlichte Zukunftspreise weiterhin nicht.
- 🧭 **Verständliche Fehler:** Schlägt die private Kandidatenplanung fehl, zeigt die Weboberfläche einen validierten deutschen Grund statt nur des Prozesscodes. Ungültige oder freie Prozessausgabe wird nicht in die Oberfläche übernommen.

### 📊 PV-Prognosediagnose

- 🔎 **Historienvergleich:** Die optionale Diagnose vergleicht archivierte E3/DC-DC-Prognosen mit abgeschlossenen nativen 15-Minuten-Historienslots. Trefferabweichung, Richtungsversatz, energiegewichtete Gesamtabweichung und Vergleichsabdeckung bleiben reine Diagnosewerte.
- 🔐 **Strikte Trennung:** Der niedrig priorisierte Diagnosedienst ist standardmäßig aus, besitzt weder einen Steuerpfad noch einen Pfad zum Zurückschreiben der Konfiguration und wirkt weder auf Prognoseauswahl noch Speicherregelung zurück. Bei `Aus` erfolgen keine Historienabfrage und kein Datenbankschreibzugriff.
- 🗄️ **Private Ablage:** Rohdaten liegen außerhalb des Webverzeichnisses in einer größen- und altersbegrenzten SQLite-Datenbank. Das Webportal erhält ausschließlich eine kleine sanitierte Zusammenfassung; Docker verwendet dafür ein separates persistentes Volume.
- 🗺️ **Versionierte PV-Topologie:** Der Konfigurationseditor verwaltet beliebig viele PV-Flächen, Wechselrichtergruppen und Provider-Bindungen als einen geprüften Vertrag. Fehlende Messwerte bleiben unbekannt statt zu einer Messnull zu werden; eine neue Topologie-Revision verhindert die Wiederverwendung eines veralteten PV-Splits.

### 📦 Installation, Docker und Oberfläche

- 🐛 **Frische Erstinstallation:** Der Installer unterscheidet eine wirklich neue, eine sicher fortsetzbare unvollständige und eine widersprüchliche bestehende Installation. Nur beim erstmaligen Erzeugen der Konfiguration wird die Einzelanlagenrolle vorbelegt; vorhandene Anlagen ohne gültige HA-/Shadow-Bindung bleiben fail-closed.
- 🛡️ **Ehrlicher Abschlussstatus:** Fehlgeschlagene Paket-, Konfigurations-, Webportal-, Rechte- oder Dienstschritte werden bis zum Menü- und Prozess-Exitcode weitergereicht. Eine unvollständige Installation wird nicht mehr als erfolgreich abgeschlossen gemeldet.
- 🧭 **Gleicher sicherer Installationsweg:** Der direkte Aufruf `--install-all` verwendet dieselbe Zustands- und Rollenprüfung wie der interaktive Menüpunkt. Frische, fortsetzbare und widersprüchliche Bestände werden damit unabhängig vom Einstieg gleich behandelt.
- 🔐 **Unveränderte Nutzerkonfiguration:** Beim gebundenen Release-Wechsel bleiben sowohl die Pfad-/Default-Normalisierung als auch die alte Telegram-Migration außerhalb des eingefrorenen Release-Fensters. Eine bestehende Betriebskonfiguration und ihr Legacy-Pfadspiegel werden dadurch nicht still ergänzt; eine echte Erstinstallation darf die benötigten Startwerte weiterhin erzeugen.
- 🛡️ **Große Wiederherstellungen:** Der transaktionale Rücklauf reserviert sein prozesslokales Dateideskriptorbudget vor der ersten Änderung und stellt das vorherige Soft-Limit anschließend wieder her. Auch umfangreiche Installationsbäume bleiben damit atomar rückrollbar, ohne Systemlimits dauerhaft zu verändern.
- 🐛 **Altprozess-Kompatibilität:** Ein von 5.4.0a gestarteter Web-/Konsolen-Updater kann nach dem verifizierten Baumwechsel mit seinem bereits geladenen alten Backup-Modul fortfahren. Die Rechteprüfung erkennt dessen ältere Validator-Signatur, bleibt strikt read-only und fail-closed und verlangt keine Funktion aus einer noch nicht neu gestarteten Python-Generation.
- 🐳 **Optionale Diagnose im Container:** Modell und Prognosediagnose besitzen getrennte private Volumes. Der Diagnosedienst startet nur bei ausdrücklicher Aktivierung; ein Containerneustart übernimmt die Änderung.
- 🔒 **Gebundener Docker-Rückfall:** Der veröffentlichte Rückfallstand ist zusätzlich zum Tag an seinen unveränderlichen OCI-Index-Digest gebunden. Die angezeigte Rückfallkette prüft vor `pull` und `up`, dass Compose exakt dieses Image auflöst.
- 🖥️ **Verständlichere Konfiguration:** Der Tarifbereich gruppiert Direktvermarktung, Preisfunktionen und Lastspitzenbegrenzung klarer und beschreibt Schalter in Alltagssprache. Bei zwei Wallboxen stehen die individuellen Einstellungen durchgehend nebeneinander; bei einer Wallbox wird die verfügbare Breite genutzt.
- 🧭 **Passende Statusanzeige:** Das Dashboard unterscheidet passive Hausversorgung, Speicherplatz halten, PV-Speichern und Verkauf anhand des tatsächlich wirksamen Vertrags. Redundante HOLD-Felder sind zusammengeführt.
- 🧹 **Browser-Cache:** Der Service-Worker verwendet die 5.4.2-Kennung, damit alte statische Frontenddateien beim Releasewechsel eindeutig verworfen werden.

## [5.4.1d] – 2026-07-25

### 🌡️ Klima

- 🐛 **Docker-Messdienst:** Der read-only Klimamonitor startet im Container genau einmal und übernimmt Aktivierung, Deaktivierung sowie Kanalwechsel beim nächsten Abfragezyklus. Ein deaktivierter Klimaverbraucher fragt keinen Shelly ab und schreibt keine Verlaufshistorie.

### 📦 Update und Backup

- 🛡️ **ML-Sperrdatei:** Der laufende Updater kann vor dem verifizierten Backup ausschließlich einen eindeutig regulären, unverlinkten, größenbegrenzten und unbelegten Alt-Lock auf den gebundenen Installationsbenutzer und Modus `0600` normalisieren. Modell, Manifest und Lockinhalt bleiben unverändert; Symlinks, Hardlinks, fremde Eigentümer, Übergröße und belegte Locks brechen weiterhin hart ab.
- 🔎 **Alt-Updater:** Stände bis einschließlich 5.4.1c prüfen das Backup noch mit ihrem alten Code. Wenn sie bereits an `.ml_model.lock` abbrechen, benötigen sie einmalig den dokumentierten Metadaten-Feldfix; die Datei darf nicht gelöscht werden.

### 🔋 Batterie-Vitals

- 🐛 **Packindex:** E3/DC-Systeme, die `BAT_DCB_INDEX` als signierten RSCP-`Int32` statt als `Uint16` zurückgeben, zeigen ihre einzelnen Batteriepacks wieder an. Nur nichtnegative Ganzzahlen im zulässigen Bereich und exakt passend zum angeforderten Pack werden akzeptiert.

### 🧭 Releaseumfang

- 🧹 **Browser-Cache:** Der Service-Worker verwendet die 5.4.1d-Kennung, damit alte statische Cache-Namensräume beim Releasewechsel eindeutig verworfen werden.
- 🛡️ **Keine Regelungsänderung:** Speicher-, Wallbox-, Wärme- und Direktvermarktungsentscheidungen bleiben gegenüber 5.4.1c unverändert.

## [5.4.1c] – 2026-07-24

### 🐳 OCI-Verifikation

- 🐛 **Releaseversion:** Der OCI-Verifier prüft die vom Workflow bereits exakt gebundene Releaseversion mit einer strengen Versionssyntax statt einer bei jedem Wartungsrelease manuell zu erweiternden statischen Liste.
- 🛡️ **Keine ungeprüfte Promotion:** Der 5.4.1b-Lauf erzeugte einen vollständigen temporären AMD64-/ARM64-Kandidaten mit SBOM und Provenance, endete aber vor den unveränderlichen Stable-Tags. 5.4.1c ändert keine Speicher-, Wallbox-, Wärme- oder Direktvermarktungsregelung.

## [5.4.1b] – 2026-07-24

### 🐳 Docker-Veröffentlichung

- 🐛 **Vollständige Release-Historie:** Das vorgelagerte Docker-Gate lädt die Git-Historie vollständig, bevor es Commit, Tree, Noreply-Identität und den parentlosen Veröffentlichungs-Root prüft. Eine mit jedem Wartungsrelease zu klein werdende feste Checkout-Tiefe kann den Build dadurch nicht mehr vorzeitig blockieren.
- 🛡️ **Fail-closed beibehalten:** Der fehlgeschlagene erste 5.4.1a-Lauf endete vor Image-Build, SBOM, Provenance und Tag-Promotion. 5.4.1b ändert keine Speicher-, Wallbox-, Wärme- oder Direktvermarktungsregelung.

## [5.4.1a] – 2026-07-24

### 📦 Update, Backup und Erstinstallation

- 🐛 **Web-Update-Abschluss:** Die Weboberfläche wertet den strukturierten Exitcode und den kanonischen Erfolgsmarker des Installers aus. Ein erfolgreich abgeschlossener Release-Wechsel wird nicht mehr fälschlich als unklarer Fehler angezeigt; laufende oder tatsächlich fehlgeschlagene Prozesse bleiben davon getrennt.
- 🛡️ **Private ML-Sperrdatei:** Neu erzeugte `.ml_model.lock`-Dateien erhalten unmittelbar den gebundenen Installationsbenutzer und Modus `0600`. Die Rechteprüfung kann ausschließlich einen eindeutig regulären, unverlinkten und unbelegten Alt-Lock normalisieren; Modell- und Manifestbytes bleiben unverändert.
- 🐛 **Frische Erstinstallation:** Der normale Einstieg `e3dc-setup` übernimmt keine unvollständige Release-Bootstrap-Bindung mehr. Der SHA-gebundene Runner-/Zielvertrag für echte Release-Bootstraps bleibt unverändert fail-closed.
- 🔎 **Bestandsinstallationen:** Ein bereits durch einen unsicheren ML-Lock blockierter Alt-Updater benötigt einmalig die dokumentierte enge SSH-Reparatur, weil der alte Prozess sein Backup vor dem Laden der neuen Releasebytes prüft.

### 📖 Dokumentation

- 📝 **E3/DC-Geräteeinstellungen:** README und Hilfe trennen die E3/DC-eigene Wetterladung von der unabhängigen Open-Meteo-/Forecast-Prognose. RSCP-Zugang, Dachflächen, Notstromreserve, Hardwaregrenzen, Ein-Entscheider-Regel und gemeinsame Systemzeit sind als empfohlene Betriebsgrundlage dokumentiert.

## [5.4.1] – 2026-07-24

### 🔌 Wallboxen und Fahrzeuge

- 🐛 **openWB Pro:** Start, Wiederanlauf, Pause, Ladeende und Phasenwechsel sind an frische Stecksession, Sollabsicht und bestätigten Geräte-Readback gebunden. Die 480-Sekunden-Sperre verhindert ausschließlich einen weiteren Phasenwechsel und blockiert nicht die laufende Ladung.
- ⚙️ **Leistungsfaires Balancing:** Fahrzeug-, Nutzer- und Ladepunktgrenzen werden anhand der tatsächlichen Phasenzahl in Leistung umgerechnet. Ein- und dreiphasige Amperewerte werden nicht mehr als bedeutungslose skalare Summe behandelt.
- 🛡️ **Phasenschutz:** Die physische Zuordnung der Wallboxphasen zum Netzanschlusspunkt ist konfigurierbar. Eine dynamische einphasige Freigabe über 20 A bleibt ohne echten, frischen PCC-RMS-Stromvektor fail-closed.
- 🔋 **Fahrzeug-SoC:** Der Ioniq-5-Fallback verwendet ausschließlich die Energie der aktuellen Stecksession und bleibt hinter echten Fahrzeug- oder Wallboxwerten zurück.

### 📦 Update und Docker

- 🐛 **Alt-Updater:** Der unterstützte Erstwechsel aus 5.3.2b bindet Rechte-, Wrapper-, Dienst- und venv-Übergänge an den verifizierten Zielbaum. Konfigurationen und bereits installierte optionale Dienste werden erhalten, statt aus bloßen Altwerten neu aktiviert zu werden.
- 🐳 **Docker-Migration:** Die Installation prüft offizielle Docker-Pakete, Compose-Version, Zielimage und Containerzustand explizit. Ein fehlgeschlagener Pull darf kein altes Image als erfolgreiches Update ausgeben.
- 🔐 **Container-Promotion:** Ein einziger GitHub-Workflow baut den Multiarch-Kandidaten, prüft Digest, SBOM und Provenance erneut und setzt erst danach die unveränderlichen Versions-Tags sowie `latest`.
- 🛡️ **Watchtower:** Der nicht mehr gepflegte Updater ist kein Standarddienst mehr und bleibt nur als ausdrücklich aktiviertes Compose-Profil verfügbar.

### 🖥️ Frontend, Diagnose und Sicherheit

- ✨ **Statusanzeigen:** Netzfrequenz sowie aktive SG-Ready-/Shelly-Freigaben sind im Dashboard sichtbar; neue optionale Statuswerte bleiben bei fehlender Quelle unbekannt statt als falsche Nullwerte zu erscheinen.
- 🔎 **Regelkonflikte:** Eine gleichzeitig aktive E3/DC-Wetterladung wird als externer Speicher-Vetozustand sichtbar, ohne E3/DC-Einstellungen automatisch umzuschreiben.
- 🔐 **XSS-Härtung:** Gemeldete Status- und Fehlertexte im Konfigurationseditor werden als Text statt als ungeprüftes HTML eingesetzt.
- 🐛 **Frontend-Verfügbarkeit:** Der optionale Legacy-Preisfallback erhält einen eindeutigen Nur-Lese-Rechtevertrag für den Webserver. Eine fehlende oder vorübergehend nicht lesbare Preisdatei wird ignoriert und kann Startseite oder Vitals nicht mehr mit HTTP 500 blockieren.
- 🐛 **Batterie-Vitals:** Jeder DCB-Pack wird mit seinem typisierten Packindex abgefragt und, wenn vorhanden, an den passenden Antwortindex gebunden. Dadurch wird nicht mehr derselbe erste Pack mehrfach angezeigt.
- 🧱 **WebSocket:** Der Dienst bindet nur noch an `127.0.0.1:8765`; das Dashboard greift gleichursprünglich über den Webserver-Pfad `/ws` zu.

## [5.4.0e] – 2026-07-23

### 📦 Definierter Übergang aus 5.3.2b

- 🐛 **Hybrid-Updater:** Der vor dem Git-Wechsel gestartete 5.3.2b-Prozess übernimmt aus der Zielpolicy nur die sieben Pflichtdienste und erfasst ausschließlich bereits installierte Zusatzdienste. Davon werden nur die in der eingefrorenen Konfiguration aktiven Dienste gestartet; deaktivierte Dienste bleiben aus. 5.3.2b ist dafür die bewusst veröffentlichte Übergangsbasis; ältere oder nicht verwandte Installationen verwenden zuerst deren Bootstrap.
- 🛡️ **Keine implizite Hardwareaktivierung:** Alte oder vorbereitete Konfigurationsfelder installieren und starten keine bislang fehlenden Wallbox-, Wärme- oder Integrationsdienste.
- 🔎 **Sichtbare Diagnose:** Konfigurierte, aber nicht installierte Zusatzmodule werden im Updateprotokoll ausdrücklich genannt und bleiben bis zu einer bewussten Installation über das Install-Center unverändert.
- 🔐 **Eingefrorene Konfiguration:** Die Rechteprüfung migriert oder verändert die bereits gebundene Betriebskonfiguration während des Release-Wechsels nicht.
- 🔌 **Unveränderte Regelung:** openWB Pro, Speicher, Direktvermarktung, Wärmepumpe und sonstige fachliche Reglerbytes entsprechen unverändert 5.4.0d.

## [5.4.0d] – 2026-07-23

### 📦 Web-Update und Installation

- 🐛 **Private Verzeichnisse:** Auch unter einem `setgid`-Datenordner werden private Verzeichnisse exakt auf `0700` gesetzt. Matter-Storage, Wallbox-Planer und Zusatz-WR-Migrationsbackups verwenden denselben Modusvertrag.
- 🐛 **Private Wallbox-Lockdatei:** Klassischer Konfigurationspfad, transaktionaler Planer und Installer verwenden jetzt einheitlich den Dateimodus `0600`.
- 🛡️ **Wiederherstellung:** Breite Webroot-Reparaturen überspringen die privaten Matter- und Wallbox-Bäume, statt deren Eigentümer oder Modi zu verbreitern.
- 🔐 **Sicherheitsgrenze:** Der private Planer-Transaktionsbaum bleibt ausschließlich `www-data:www-data` vorbehalten; der Rechtevertrag wurde nicht gelockert.
- 🔌 **Unveränderte Wallbox-Regelung:** Start, Phasenwechsel, Pause und SoC-Verfolgung der openWB Pro entsprechen unverändert dem in 5.4.0c geprüften Stand.

## [5.4.0c] – 2026-07-23

### 📦 Web-Update und Installation

- 🐛 **Altstand-Übergang:** Der reale Web-Update-Pfad aus 5.3.2b übernimmt nach dem Git-Wechsel den neuen, service-neutralen Rechtevertrag. Die vom Updater selbst angehaltenen Dienste gelten nicht mehr als Fehler.
- 🐍 **PEP 668:** Leere Paketlisten lösen keinen System-`pip`-Aufruf aus. Abhängigkeiten bleiben an das verwaltete Benutzer-venv gebunden.
- 🔧 **Alt-Wrapper-Bootstrap:** Ist der alte privilegierte Wrapper nicht ausführbar, erfolgt einmalig ein interaktiver Konsolenaufruf. Ein nicht startbarer Root-Einstieg wird nicht aus dem Webprozess heraus umgeschrieben.
- 🔐 **Sudoers-Kompatibilität:** Fremde, klar abgegrenzte ioBroker-Freigaben werden gemeldet, aber nicht verändert und blockieren das E3DC-Control-Update nicht. Fremde direkte E3DC-`systemctl`-Freigaben bleiben fail-closed.
- 🔎 **Diagnose:** Fehler aus Rechteprüfung, Ziel-Finalizer und Dienststart werden vollständig an Weboberfläche und Konsole weitergereicht.

### 🔌 openWB Pro

- 🐛 **Start und Phasenwechsel:** Nach einem bestätigten Anstecken wird die Stromfreigabe ohne alten Nullanker zügig bis zum zulässigen Budget nachgeführt. Der eigentliche Phasenwechsel nutzt eine kurze sichere CP-Unterbrechung; die anschließenden 480 Sekunden sperren nur einen weiteren Phasenwechsel, nicht den Wiederanlauf.
- ⏸️ **Manuelle Pause:** Ein zentral blockierter STOP gilt nicht mehr als erfolgreich. Die Pause wird erst nach bestätigtem STOP oder bereits real stehender Wallbox übernommen; das private Transaktionsverzeichnis erhält die passenden Webserverrechte.
- 🔋 **Fahrzeug-SoC:** Der Ioniq-5-Fallback ist eindeutig an Fahrzeugprofil und Stecksession gebunden und verwendet ausschließlich die Energie der aktuellen openWB-Pro-Ladesitzung. Echte Fahrzeug- oder Wallboxwerte haben Vorrang.
- 🛡️ **Ladeende nach Neustart:** Ein bestätigtes Ladeende bleibt über einen Manager-Neustart an dieselbe Stecksession gebunden. Ein niedrigerer interpolierter SoC, ein einzelnes Disconnect-Bild oder ein Phasenübergang dürfen keinen neuen 6-A-Start auslösen.

## [5.4.0b] – 2026-07-23

### 📦 Installation, Update und Docker

- 🐛 **Fehlerbehebung:** Auf Debian-Systemen mit PEP 668 installiert das Release-Update keine Python-Pakete mehr in die verwaltete Systemumgebung. Ab dem neuen Updater werden Abhängigkeiten im gebundenen Benutzer-venv aktualisiert; ein fehlendes Standard-venv kann nach Installation von `python3-venv` kontrolliert neu angelegt werden. Der direkte erste Wechsel aus 5.3.2b setzt das vorhandene venv voraus.
- 🔄 **Kompatibilität:** Docker-Installationen werden im Web- und Konsolen-Updater eindeutig erkannt. Statt eines ungeeigneten Release-Wechsels im Container werden die notwendigen `docker compose`-Befehle für den Host angezeigt.
- 🐳 **Docker-Update:** Die mitgelieferte Compose-Datei folgt ohne bewussten Pin dem geprüften Stable-Tag `latest`. Ein fest eingetragener Versions-Tag bleibt fest; `docker compose config --images` macht das Ziel vor dem Pull sichtbar.
- 🛡️ **Docker-Rückfall:** Ein Stable-Container wird nur noch freigegeben, wenn das in der Update-Policy beworbene Rückfall-Image tatsächlich für AMD64 und ARM64 verfügbar ist. Historische Quellbytes und der aktuelle OCI-Prüfer bleiben dabei getrennt gebunden.
- 🛡️ **Bare-Metal-Rückfall:** `v5.3.2b` bleibt als Docker-Image verfügbar, wird auf Bare Metal aber nicht mehr als Programm-Rückfall angeboten. Der Altstand besitzt keinen zielgebundenen Finalizer; verifizierte Datei-Backups bleiben der sichere Bare-Metal-Rückweg.
- 🛡️ **Sicherheit:** Wrapper- und sudoers-Reparatur verwenden einen gebundenen Snapshot und rollen Teilfehler atomar zurück. Runtime- und Session-Rechte werden von diesem engen Reparaturpfad nicht nebenbei verändert.
- 🧱 **Stabilität:** Kanonische systemd-Masken auf `/dev/null` werden als Zustand gesichert und beim Restore verifiziert. Sie werden nicht mehr fälschlich wie reguläre Unit-Dateien behandelt; andere Symlinks bleiben gesperrt.
- 🔐 **Sicherheit:** Ab dem neuen Updater führt nach dem Git-Wechsel ein eigener, an Ziel-SHA und Zielbaum gebundener Finalizer die Installation fort. Der erste Wechsel aus 5.3.2b bleibt im alten Prozess, übernimmt aber nach dem Reset den neuen service-neutralen Rechtevertrag.

### 🔌 Wallboxen und PV-Kurve

- 🐛 **Fehlerbehebung:** Eine openWB Pro erhält nach einem bestätigten Ab- und Wiederanstecken eine neue, entprellte Stecksession. Alte Stop-, Null- und Wake-up-Belege blockieren den nächsten berechtigten Ladestart nicht mehr.
- 🛡️ **Sicherheit:** Die Startwiederherstellung gibt zuerst den Ladestrom aus. Im Automatikmodus folgt ein kurzer CP-Wake-up nur bei ausbleibender Ladeannahme und unterstützter openWB-Pro-API; ausdrückliche Nutzerfreigabe oder -sperre bleibt erhalten. Das Versuchsbudget ist begrenzt und persistent.
- 🧱 **Stabilität:** Ein bereits frisch bestätigtes Phasenziel wird ohne neuen Phasenwechsel übernommen. Nach einem tatsächlichen Wechsel bleibt das vollständige 480-Sekunden-Schutzfenster aktiv; fremde alte Ausgangsbelege werden nicht mit einer neuen Reservierung vermischt.
- ⚙️ **Regelung:** Alle unterstützten Wallboxpfade verwenden für fehlendes PV-Budget denselben typisierten Halte-/Stoppvertrag. Kurze Batteriestützung einer bereits laufenden PV-Ladung bleibt innerhalb des bestehenden Energiebudgets zulässig; harte Stopps und ein verbrauchtes Budget haben Vorrang.
- 🔎 **Diagnose:** Die Anzeige „sicherer Wiederanlauf nach Neustart“ erscheint nur noch, wenn die zugehörige Phasentransition tatsächlich aktiv ist.

### 🔋 Speicher und Ladefähigkeit

- 🐛 **Fehlerbehebung:** Liefert eine E3/DC-Generation keine vollständig auswertbare `POWER_SETTINGS`-SET-Antwort, kann ein unmittelbar anschließender, exakt passender und typisierter GET-Readback die sichere Wirkung bestätigen. Die unbekannte SET-Bestätigung bleibt dabei ausdrücklich als unbekannt ausgewiesen.
- 🛡️ **Sicherheit:** Fehlende oder abweichende GET-Werte bleiben ein Fehler und werden nicht als erfolgreiche Bestätigung umgedeutet.
- ⚙️ **Regelung:** Frische RSCP-Hardwaregrenzen dürfen den konfigurierten Ladewert nur absenken. Temporäre `POWER_SETTINGS`-Werte werden nicht als neue dauerhafte Ladefähigkeit in PV-Kurve oder Headroom-Planung übernommen.

## [5.4.0a] – 2026-07-22

### 📦 Installation und Update

- 🐛 **Fehlerbehebung:** Optionale Matter-Abhängigkeiten werden nicht mehr im normalen Core-Update installiert. Damit blockieren Konflikte zwischen Node.js-, npm- oder Avahi-Paketen das E3DC-Control-Update nicht mehr.
- 🛡️ **Sicherheit:** Der Web-Updater prüft seinen privilegierten Wrapper gegen die exakten Release-Bytes. Eine reine CRLF-Shebang-Beschädigung kann kontrolliert repariert werden; unbekannte Byteabweichungen, Symlinks oder Mehrfachlinks brechen sicher ab.
- 🔎 **Diagnose:** Die Weboberfläche unterscheidet einen beschädigten oder nicht ausführbaren Wrapper von einer fehlenden passwortlosen sudo-Freigabe und zeigt den passenden Reparaturweg.

### ♨️ Klima und Shelly

- 🔄 **Kompatibilität:** Alte Shelly-EM-Zähler der ersten Generation werden über die lokale read-only-Status-API unterstützt. Die automatische Erkennung kann von RPC auf Gen1 zurückfallen; Kanal 0, Kanal 1 oder die Summe werden explizit ausgewertet.
- 🛡️ **Sicherheit:** Fehlende, nicht endliche oder vom Gerät als ungültig markierte Shelly-Messwerte werden nicht als echte `0 W` übernommen und erzeugen keine Regelwirkung.

## [5.4.0] – 2026-07-21

### 🔋 Speicher und Direktvermarktung

- 🛡️ **Sicherheit:** Pro Domäne und Aktor gibt es genau einen Regel-Owner. Plan, Slot, Marktfenster, Freigabe, Geräteanforderung und Rücklesung bleiben über dieselbe Entscheidung gebunden.
- ⚙️ **Regelung:** Interne DC-PV und zusätzliche AC-Erzeuger werden getrennt bilanziert. DC- und Netzpunktdruck werden mit dem größeren Wert bewertet und nicht doppelt addiert.
- 🧱 **Stabilität:** Ungültige oder veraltete Markt-, Anlagen- und Rücklesedaten führen zu einer inaktiven Freigabe. Diagnosekandidaten können keine Hardwarewirkung erhalten.
- 🛡️ **Sicherheit:** Netzstrom-Arbitrage bleibt in 5.4.0 wirkungslos. Bestehende Altwerte werden kompatibel erhalten, erzeugen aber weder Owner noch Speicherbefehl.
- 🛡️ **Sicherheit:** Notstromreserve, Gerätegrenzen und dauerhafte RSCP-Einstellungen bleiben von Optimierung und Update unberührt.

### 🔌 Wallboxen und Fahrzeuge

- 🐛 **Fehlerbehebung:** Eine angesteckte und freigegebene openWB Pro verwirft abgelaufene eigene Phasenreservierungen und veraltete Nullanker. Nach bestätigter Bereitschaft wird die positive Startfreigabe ohne Umstecken oder Manager-Neustart erneut projiziert.
- ⚙️ **Regelung:** Das Mehr-Wallbox-Balancing verwendet die tatsächlichen L1/L2/L3-Stromvektoren, die reale Phasenzahl, Fahrzeug- und Ladepunktgrenzen sowie die Netzpunktreserve. Ein- und dreiphasige Amperewerte werden nicht pauschal addiert.
- 🧱 **Stabilität:** Die ruhige PV-Kurve folgt dem nachhaltigen PV- und Ladekurvenbudget mit Hysterese und Mindestlaufzeit. Eine bereits laufende Ladung darf kurze Einbrüche mit höchstens 75 Wh Batteriestützung überbrücken; Kaltstart und Phasenwechsel werden nicht aus dem Speicher finanziert.
- 🛡️ **Sicherheit:** Geschützte openWB-Phasenwechsel setzen zuerst 0 A, übergeben anschließend das Phasenziel an `phasetarget` und warten auf frische, bestätigte Rückmeldungen. Danach sperrt ein persistenter 480-Sekunden-Cooldown ausschließlich den nächsten Phasenwechsel. E3DC-Control sendet dabei keinen zweiten CP-Befehl. Direkte E3/DC-Sun-/Auto-/Abort-, Maximalstrom- und native Phasenbefehle bleiben gesperrt.
- 🔄 **Kompatibilität:** Der bestätigungsgebundene WBchar6-Pfad für vorhandene E3/DC-Wallboxen sowie openWB, openWB Pro und go-e bleiben unterstützt. Ein ausdrücklich deaktivierter Ladepunkt bleibt im Nur-Status-Betrieb.

### ♨️ Wärme und iDM

- 🛡️ **Sicherheit:** Wallboxaktionen oder der Verlust eines Wallboxkontexts stoppen keine bereits laufende Wärmepumpe eigenständig. Hardwarebefehle bleiben an frische, treiberspezifische Rückmeldungen gebunden.
- 🔎 **Diagnose:** Der manuelle iDM-Scanner liest Input-Register 1006 genau einmal per FC04. Ohne passend gebundenes Modell, Protokoll, Firmware und Unit-ID bleibt der Rohwert unbewertet; der Scanner schreibt keine Register.
- 🧱 **Stabilität:** Teilweise bestätigte Schreibfolgen gelten als Fehler. Die Steuerung fällt ausschließlich auf einen bestätigten sicheren Zustand zurück.

### 🖥️ Weboberfläche und Diagnose

- ✨ **Verbesserung:** Desktop- und Mobile-Layout besitzen getrennte Revisionen. Gleichzeitige Änderungen werden erkannt, unbekannte Felder bleiben erhalten und Tablet-/Querformatansichten ordnen Energiequellen und Verbraucher ohne abgeschnittene Badges an.
- 🔎 **Diagnose:** Regelruhe, Owner, Freigabe, ACK, Readback und Hardwarewirkung werden getrennt ausgewiesen. Fehlende Historie wird als Beweisgrenze statt als vermeintliche Ruhe behandelt.

### 📦 Installation, Update und Distribution

- 🛡️ **Sicherheit:** Update, Backup, Rollback und Web-Planung arbeiten transaktional. Unvollständige Sicherungen, Timeouts und Teilfehler brechen ab und erhalten den letzten konsistenten Konfigurations- und Dienstzustand.
- 🔐 **Datenschutz:** Lokale Konfigurationen, Sicherungen, Diagnosen, Zugangsdaten und Repository-Historie sind aus dem Docker-Buildkontext ausgeschlossen.
- 🔄 **Migration/Kompatibilität:** Der in `UPDATE_POLICY.json` exakt gebundene Rückfall-Tag `v5.3.2b` ist ausschließlich für Docker freigegeben; Bare Metal bietet für diesen Altstand keinen Programm-Rückfall an.

## [5.3.2b] – 2026-07-15

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Der fachliche Produktstand von 5.3.2a bleibt unverändert; Versions-, Aktualisierungs- und Rückfallhinweise wurden auf 5.3.2b fortgeschrieben.
- 🛡️ **Sicherheit:** Personen-, Anlagen- und private Betriebsbezüge wurden in öffentlichen Texten und Beispielen neutralisiert, ohne die Produktfunktionen zu verändern.

## [5.3.2a] – 2026-07-11

### 🔋 Storage Manager

- 🛡️ **Sicherheit:** Änderungen von Leistungsgrenzen gelten erst nach einer passenden Geräterückmeldung als übernommen. Eine garantierte Wiederaufnahme nach einer 0-W-Begrenzung wird nicht behauptet.
- 🧱 **Stabilität:** Abweichende Rückmeldungen lösen einen kontrollierten, begrenzten Wiederholungsversuch aus.
- 🔎 **Diagnose:** Vorgabe, Geräteantwort und anschließend gelesener Istzustand werden getrennt ausgewiesen.

### ♨️ Wärmepumpe und Wärme

- ⚙️ **Regelung:** Reservierte Leistung bleibt während eines Wallbox-Phasenwechsels für Wärmeverbraucher erhalten.
- 🧱 **Stabilität:** Kurze Ladeunterbrechungen werden korrekt eingeordnet und lösen keine konkurrierenden Neustarts aus.

### 📈 Direktvermarktung und Strompreise

- ⚙️ **Regelung:** Viertelstundenpreise werden lückenlos verarbeitet; aktive Eingriffe bleiben auf belastbare Day-Ahead-Preise beschränkt.
- 🛡️ **Sicherheit:** Tarifpreise und Erlöse aus Direktvermarktung bleiben getrennt. Laden, Entladen und Speicherplatzschaffen erfolgen nur bei tatsächlichem Bedarf.
- 🔎 **Diagnose:** Absicht, Ausführung und bestätigte Wirkung werden getrennt dargestellt.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Direktvermarktung, tatsächlich vermarktete Energie und die beteiligten PV-Quellen werden nachvollziehbarer dargestellt.
- 🛡️ **Sicherheit:** Der Status einer 0-W-Begrenzung ist sichtbar; neutrale Beispiele ersetzen frühere Anlagen- und Personenbezüge.

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Klassische und moderne Ansicht, bestehende Smart-Home-Kopplungen und die Nur-Lese-Vergleichsinstanz bleiben unterstützt.
- 🔄 **Migration/Kompatibilität:** Der direkte Rückfall auf 5.3.2 bleibt vorgesehen; experimentelle Folgefunktionen gehören nicht zu diesem Stand.

## [5.3.2] – 2026-07-10

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Automatik-Freilauf sendet keinen 0-W-Befehl.
- 🐛 **Fehlerbehebung:** Leistungsbudget-Rückfall bleibt netzneutral.
- 🛡️ **Sicherheit:** Harte Stopps bleiben erhalten.

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Phasenfolge rückt nur nach Erfolg weiter.
- 🧱 **Stabilität:** Häufige Wechsel-Historie kann nicht dauerhaft blockieren.
- ✨ **Verbesserung:** openWB und go-e präzisiert.
- ✨ **Verbesserung:** Ladevorgang-Identität zentralisiert.

## [5.3.1j] – 2026-07-10

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** SHI bleibt auch in NORMAL offen.

## [5.3.1i] – 2026-07-10

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Nur dokumentierte FC04-Bereiche.
- ✨ **Verbesserung:** Verbindung und Schreibschutz unverändert.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Gezielter Tag-Fetch.
- ✨ **Verbesserung:** Git als Installationsnutzer.

## [5.3.1h] – 2026-07-10

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Gemeinsamer Betriebsdaten-Zwischenspeicher und kompakter Steuervertrag.
- ✨ **Verbesserung:** Persistente Akquise als optionale Aktivierung.
- ✨ **Verbesserung:** Entscheidungsverlauf v2.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** SHI-Auftrag und physischer Zustand getrennt.
- 🛡️ **Sicherheit:** Warmwasserlauf folgt der realen Verdichterflanke.
- ⚙️ **Regelung:** Quell-Erholung ohne Wolkenflattern.
- ✨ **Verbesserung:** Weiche Luxtronik-Sperre benannt.
- ✨ **Verbesserung:** Kühlanforderung geschützt und diagnostizierbar.

### 📈 Direktvermarktung und Strompreise

- 🛡️ **Sicherheit:** Notstromreserve mit lokalem Veto.
- ⚙️ **Regelung:** EEG-weich und Negativpreis-hart.

## [5.3.1g] – 2026-07-10

### 🔋 Storage Manager

- 🔎 **Diagnose:** Status- und Verlauf-Schreiblast gedämpft.

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Veraltet- und Messwertsprünge-Messwerte entwertet.
- ⚙️ **Regelung:** Langsame Budgets gefiltert, Fast-Netz roh.
- 🧱 **Stabilität:** Wallbox-Status und MQTT-Verbindung werden robuster aktualisiert.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Quellerholung respektiert laufende PV-Peaks.

### 📈 Direktvermarktung und Strompreise

- ⚙️ **Regelung:** Eco-Profil ohne Batterieverkauf.
- ✨ **Verbesserung:** Zusatz-WR-Schütz geschützt.
- ✨ **Verbesserung:** Zusatz-WR im Energiefluss.

## [5.3.1f] – 2026-07-09

### ☀️ PV, Prognose und Energiemanagement

- ⚙️ **Regelung:** Phase 7 (produktive Umschaltung) vorbereitet & aktiviert.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Phase H6 produktiv geschaltet.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Phase D7 & D8 implementiert.
- ✨ **Verbesserung:** Shelly-Zusatzwechselrichter-Aktor.

## [5.3.1e] – 2026-07-08

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Falsche Protection-Klassifikation verhindert.

### 📈 Direktvermarktung und Strompreise

- 🛡️ **Sicherheit:** Keine neue Regelwirkung.

## [5.3.1d] – 2026-07-08

### 🔋 Storage Manager

- 🔎 **Diagnose:** Speicher-Entscheider als klar getrennte Diagnosezustände sichtbar.
- 🛡️ **Sicherheit:** Keine neue Regelwirkung.

## [5.3.1c] – 2026-07-08

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Fahrzeug-Ladeende-Vertrag nutzt konfigurierten Mindeststrom.

## [5.3.1b] – 2026-07-08

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Ladevorgang-Verträge weiter extrahiert.
- 🛡️ **Sicherheit:** Stopp- und Ladeende-Semantik klarer.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Marktwert Solar bleibt sichtbar.
- ✨ **Verbesserung:** Statusgründe verständlicher.

## [5.3.1a] – 2026-07-07

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB Pro übernimmt den Wechsel zurück zur PV-geführten Ladung zuverlässig.
- 🛡️ **Sicherheit:** Keine Zusatzbefehle beim ruhigen Moduswechsel.
- 🐛 **Fehlerbehebung:** Observe-only bleibt treiberlos.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Kanonische EMS-Entscheidungsfläche.

## [5.3.1] – 2026-07-07

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Sicherer Ladestart mit CP-Aufwecken.
- 🛡️ **Sicherheit:** Phasenwechsel strikt stromlos.
- 🐛 **Fehlerbehebung:** Ladeende und EMS-Stopp getrennt.
- ✨ **Verbesserung:** Ein Geräteanbindung-Ausgang bleibt erhalten.
- 🐛 **Fehlerbehebung:** PV-Kurvenstart nutzt reale freie PV-Leistung.
- 🧱 **Stabilität:** Export-Senke bei weicher Speicherreserve.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Marktplan unterdrückt veraltete Low-Price-Holds.
- 🐛 **Fehlerbehebung:** PV-Speicherfenster werden energie-budgetiert.
- 🔎 **Diagnose:** Marktwert Solar Monitor.

## [5.3.0i] – 2026-07-07

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Frühes Markt-Exportaufnehmen nutzt Automatik-Ladelimit statt Netz-Befehl.
- 🧱 **Stabilität:** Fälliges Netzladen bleibt Vollleistung.
- 🔎 **Diagnose:** Markt-Absorb-Kante sichtbar.

## [5.3.0h] – 2026-07-07

### 🔋 Storage Manager

- 🧱 **Stabilität:** Markt-Netzladen absorbiert Echtzeit-Export bedarfsgerecht.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** PV-Speichern holt Kurvenrückstand in Abregel-/Negativpreisfenstern auf.
- 🔎 **Diagnose:** Nachholregelung transparent sichtbar.

## [5.3.0g] – 2026-07-07

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Octopus-Late-Fill bleibt im gültigen Billing-Fenster.
- 🐛 **Fehlerbehebung:** Aktiver Marktvertrag übersteuert Echtzeit-Export-Wartezustand.
- 🔎 **Diagnose:** Marktplan im Echtzeit-Status und kompakter Diagnoseansicht sichtbar.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB Pro bleibt während Phase-Wait startfähig.
- 🐛 **Fehlerbehebung:** openWB-Pro-Fahrzeug Ladung ended löst bei SoC unter Ziel.
- 🐛 **Fehlerbehebung:** 2p-Fahrzeugprofile werden unterstützt.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Direktvermarktung nutzt separates Marktpreis-Detailansicht.
- 🧱 **Stabilität:** Negative Speicherreserve-Holds schließen neutrale Lücken.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** EEG-Einspeisevergütung im Tagesergebnis.

## [5.3.0f] – 2026-07-07

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Installationskonto-Ermittlung für abweichende Systemnutzer.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Wetterwarnungs-Statusanzeige auf Mobilgeräten antippbar.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Der Installer unterstützt abweichende Installationsverzeichnisse zuverlässig.

## [5.3.0e] – 2026-07-06

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Installationskonto liest geschützte Konfiguration zuverlässig.
- 🧱 **Stabilität:** Alte Dienst-Templates nutzen Webserverkonto.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** PV-Tagesertrag mit externem AC-Zusatzwechselrichter.
- 🐛 **Fehlerbehebung:** DV-SoC-Vorschau slotgenau.

## [5.3.0d] – 2026-07-06

### 🔋 Storage Manager

- 🧱 **Stabilität:** RSCP-Zugangsdaten bleiben Pflichtwerte.
- 🐛 **Fehlerbehebung:** EEG-/PV-Speicher-Schwelle schlägt Ökobewertung.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Fahrzeug-Fehlertexte vor eingeschleusten Webinhalten geschützt gerendert.



### 📈 Direktvermarktung und Strompreise

- 🧱 **Stabilität:** Externe E3DC-/Luox-Abregelung bleibt führend.
- 🧱 **Stabilität:** Weiche DV-Entscheider-Wechsel entprellt.
- 🔎 **Diagnose:** DV-Preisdomäne und Abregelkontext sichtbar.
- ✨ **Verbesserung:** DV-Vorschau im hellen Modus nachgeschärft.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Shelly EM Mini Gen4 für Klimaanlagen robuster gelesen.
- 🐛 **Fehlerbehebung:** openWB-Pro-Phasenanzeige nach Stop beruhigt.
- 🔎 **Diagnose:** Späte RSCP-Powermeter-Indizes erkannt.

## [5.3.0c] – 2026-07-06

### ☀️ PV, Prognose und Energiemanagement

- 🧱 **Stabilität:** Netz-PM-Delta entprellt.
- 🔎 **Diagnose:** Diagnosegrund bleibt sichtbar.
- ✨ **Verbesserung:** Neue Einstellungen verbessern die Bewertung schneller Änderungen der Netzleistung.

### 📈 Direktvermarktung und Strompreise

- 🧱 **Stabilität:** Speicherreserve vor Billigpreis-/PV-Speicherfenstern.
- 🐛 **Fehlerbehebung:** Verkauf und PV-Speichern teilen eine Planquelle.
- ✨ **Verbesserung:** Direktvermarktungsvorschau kontrastreicher.

## [5.3.0b] – 2026-07-05

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Updateprüfungen laufen nur noch über den geschützter Installationsweg.
- 🧱 **Stabilität:** Footer ermittelt die Version ohne Git-Aufruf aus dem Webserver.
- 🔎 **Diagnose:** Das Installationszentrum zeigt die installierte Produktversion ohne zusätzliche Systemaufrufe an.

## [5.3.0a] – 2026-07-05

### 🔋 Storage Manager

- 🔎 **Diagnose:** RSCP-Netzwerkausfälle sind keine Zero-Steuerung-Messwerte mehr.
- 🔎 **Diagnose:** Speicherreserve-Plateau-Grund sichtbar.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Gespeicherte Fahrzeugprofile bleiben im Dropdown erhalten.
- 🐛 **Fehlerbehebung:** Fahrzeugseite verliert Custom-Profil nicht bei abgesteckter openWB.

### 📈 Direktvermarktung und Strompreise

- 🧱 **Stabilität:** DV-PV-Speichern hält EMS-Laderahmen an der 300-W-Kante.
- ✨ **Verbesserung:** DV-Verkauf wird getrennt von normaler Speicherentladung gezeigt.
- 🧱 **Stabilität:** Speicherreserve-Discharge stoppt am Zielplateau.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** BOM-Prüfung scannt keine alten Sicherungen mehr.
- 🧱 **Stabilität:** Sicherungen-Retention erweitert.
- 🐛 **Fehlerbehebung:** Schwere Archivkopien werden nicht mehr dupliziert.

## [5.3.0] – 2026-07-05

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** openWB Pro Startkante gehärtet.
- 🐛 **Fehlerbehebung:** Mobilansicht Rücksprünge aus der Installationszentrale.
- ✨ **Verbesserung:** Direktvermarktung im Konfigurationsseite erweitert.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Regelwirksame Messwertglitches sichtbarer.
- ✨ **Verbesserung:** Betreiberwarnungen und Tarifkontext erweitert.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Prognosebasiertes Eco+-PV-Speichern.
- 🛡️ **Sicherheit:** Externe Einspeisebegrenzung bleibt führend.
- ✨ **Verbesserung:** Negativpreis-Speicherreserve.
- 🧱 **Stabilität:** Exportlimit-0-Aufnahme beruhigt.
- 🔎 **Diagnose:** Zusatz-WR und DC-only sichtbar.

## [5.2.8k] – 2026-07-04

### 🔋 Storage Manager

- 🛡️ **Sicherheit:** Prognose-Marktregelung lädt oder hält den Speicher nicht mehr automatisch.
- 🛡️ **Sicherheit:** PV-autark zuerst für den normalen Marktregelung.
- 🛡️ **Sicherheit:** Echtzeit-PV hat Vorrang vor normalem Markt-Netzladen.

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Markt-Wallboxfreigabe bleibt explizit.

### 🔗 Schnittstellen und Smart Home

- 🧱 **Stabilität:** Shelly-Zustand über Docker-Recreate synchronisiert.

## [5.2.8j] – 2026-07-03

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Die Regelruhediagnose kennzeichnet Messwertsprünge, die tatsächlich eine Regelentscheidung beeinflussen.

### 📈 Direktvermarktung und Strompreise

- 🧱 **Stabilität:** Kurze Messwertsprünge unterbrechen das Speichern von PV-Energie für die Direktvermarktung nicht mehr; eine Hysterese beruhigt die Entscheidung.

## [5.2.8i] – 2026-07-03

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Octopus-Heat-Netzladen nutzt günstigste Abrechnungsfenster.
- 🧱 **Stabilität:** Aktive Entladebesitzer über kurze Echtzeit-Messwertsprünge gehalten.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Forum-kompaktes Diagnosepaket.
- 🔎 **Diagnose:** Analysepakete bleiben vollständig.

## [5.2.8h] – 2026-07-03

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Marktregelung bleibt bei guter Prognose neutral.
- 🐛 **Fehlerbehebung:** Markt-Automatik-Freigabe ist wieder einmalig.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Installationszentrale aus dem Konfigurationsseite erreichbar.

## [5.2.8g] – 2026-07-02

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Markt-Netzladen-Kandidaten in der Prognose sichtbar.

## [5.2.8f] – 2026-07-02

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Octopus-Heat-Marktregelung wartet auf echte Abrechnungspreise.
- 🐛 **Fehlerbehebung:** Zukünftige Markt-Netzladefenster pro Zeitfenster bewertet.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Messwertsprünge-Situationen maschinenlesbar auswertbar.
- 🔎 **Diagnose:** Betriebsdaten/GZ-Rohlogs bleiben auswertetauglich.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Verkaufsfenster werden bis zum nächsten Nachladefenster budgetiert.
- 🧱 **Stabilität:** DV-PV-Speichern resynchronisiert veraltet Mini-Caps.
- 🔎 **Diagnose:** PV-Speicher-Resync sichtbar.

## [5.2.8e] – 2026-07-02

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Markt-Netzladen respektiert Reserve und Zielkurve.
- 🧱 **Stabilität:** Wallbox-Entladeschutz bleibt bei Echtzeit-Messwertsprünge ruhig.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Webauthentifizierung-Ausnahme geschlossen.
- 🛡️ **Sicherheit:** PIN-Prüfung gehärtet.
- 🛡️ **Sicherheit:** Kommandozeile-Jobs im Webverzeichnis gegen HTTP-Aufruf geschützt.

### 🛠️ Installation und Update

- 🛡️ **Sicherheit:** Watchdog-Installationsassistent validiert Router-IPs.
- 🛡️ **Sicherheit:** Installationsassistent-Paketcheck quote-sicherer.

## [5.2.8d] – 2026-07-02

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Shelly-SG-Ready akzeptiert gemeinsamen Leistungsanhebung-Aufruf.
- 🔎 **Diagnose:** Leistungsmessung sauber eingeordnet.

### 📈 Direktvermarktung und Strompreise

- 🧱 **Stabilität:** DV-PV-Speichern beruhigt.
- 🐛 **Fehlerbehebung:** DV-PV-Speichern hart auf PV-Überschuss gedeckelt.
- 🔎 **Diagnose:** Externe AC-Zusatzwechselrichter getrennt.
- 🛡️ **Sicherheit:** Preisqualität als harter Rückfall.

## [5.2.8c] – 2026-07-02

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Notstrom-/Rückfallreserve als Start-SoC.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB Hauptsteuerung observe-only schreibt keine fiktive Start-Historie.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Diagnose-ZIP maschinenlesbarer.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Speicher-Regelung-Leistungsbudget startet SG-Ready-PV-Leistungsanhebung.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** PV-Überschuss in niedrigen Direktvermarktungsfenstern speichern.
- 🧱 **Stabilität:** Batterieeinspeisung und Netzladen bleiben getrennte Freigaben.
- 🔎 **Diagnose:** Eigenes Direktvermarktungs-Diagnosepaket.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** SoC-Prognose-Kopfzeile mobil lesbarer.
- ✨ **Verbesserung:** Installationszentrale kehrt mobil zurück.

## [5.2.8b] – 2026-07-02

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Veröffentlichte Ladekurve wandert nicht nach unten.
- 🔎 **Diagnose:** Untergrenze-Clamps sichtbar.

### 🔌 Wallbox Manager

- 🔎 **Diagnose:** Fahrzeug nimmt weniger als angeboten.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** EWMA-/Messwertsprünge-Diagnose im Diagnose-ZIP.
- 🔎 **Diagnose:** Power-Decision-Stability in Regelung-Historien.
- 🧱 **Stabilität:** EWMA bleibt diagnostisch.

### 🛠️ Installation und Update

- 🛡️ **Sicherheit:** Docker-Installation prüfbarer.

## [5.2.8a] – 2026-07-01

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Geschützte Preis-/Netzladung entlädt den Akku nicht in das Fahrzeug.
- 🔎 **Diagnose:** Wallbox-Speicher-Audit.

### ☀️ PV, Prognose und Energiemanagement

- 🧱 **Stabilität:** ENTSO-E-Daten werden revisionsfest normalisiert.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Shelly 1 SG-Ready ohne direkt angebunden Wärmepumpe.
- 🧱 **Stabilität:** Taktschutz gilt auch für reines SG-Ready.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** ENTSO-E als 15-Minuten-Rückfall.

## [5.2.8] – 2026-07-01

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Geplantes Netzladen unter Wallbox-Mindest-SoC hält den Speichervertrag.
- 🧱 **Stabilität:** Einzelne unplausible Echtzeitmesswerte reißen den Vertrag nicht auf.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** PV und PV+Akku bleiben openWB-geführt.
- 🐛 **Fehlerbehebung:** Simple Schnittstelle-Status wird korrekt normalisiert.
- 🔎 **Diagnose:** Warnung bei 1-phasigem Netzladen.
- 🔎 **Diagnose:** Wallbox-Details tragen Hauptsteuerung-Warnfelder.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Diagnosearchive nennen zuverlässig die installierte Produktversion.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Tibber liefert jetzt 15-Minuten-Zeitfenster.
- ✨ **Verbesserung:** Tibber-Verbindungsprüfung zeigt die echte Auflösung.

### 🛠️ Installation und Update

- 🛡️ **Sicherheit:** HA-Kommandos ohne Shell-Interpolation.
- 🛡️ **Sicherheit:** Docker-Installation prüfbarer.
- 🛡️ **Sicherheit:** Der Zugriff auf lokale ML-Modelle und Prognosedaten wurde abgesichert.
- 🛡️ **Sicherheit:** Force-Discharge bricht ohne konfigurierte Zugangsdaten ab.

## [5.2.7d] – 2026-07-01

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Preisfenster laden mit vollem Netzbudget.
- 🐛 **Fehlerbehebung:** Wallbox-Mindest-SoC-Preisfenster schont den Speicher.
- 🐛 **Fehlerbehebung:** openWB/openWB Pro stoppt bei Wallbox-Mindest-SoC-Untergrenze und Nullbudget härter.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Konfigurationsseite erweitert.
- 🔎 **Diagnose:** EWMA-/Deadband-Export für Entscheidungswerte.
- 🔎 **Diagnose:** Plausibilitäts-Forensik.
- 🛡️ **Sicherheit:** Offene Web-Endpunkte geschützt.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Tibber als echte Tarifquelle.



### 🔗 Schnittstellen und Smart Home

- 🛡️ **Sicherheit:** Matter-Neustart über Dienst-geschützter Aufruf.

## [5.2.7c] – 2026-06-30

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Geplante Netz-/Preisstarts lösen alte Stop-Sperrzustände.
- 🧱 **Stabilität:** Schutz gegen Flattern bleibt aktiv.

## [5.2.7b] – 2026-06-30

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB Pro startet bei ausreichendem Leistungsbudget direkt dreiphasig.
- 🧱 **Stabilität:** Geräteanbindung bleibt reiner openWB-Adapter.
- 🐛 **Fehlerbehebung:** Befehl-Schutz lässt legitime openWB-Pro-Startbefehle durch.
- ✨ **Verbesserung:** openWB Pro lädt real.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Keine leeren Preise bei veraltet SMARD-Daten.
- 🐛 **Fehlerbehebung:** Statische Tarife blockieren Sofort bis Preislimit nicht mehr.
- 🐛 **Fehlerbehebung:** EMS-Netzleistung bleibt gültig, wenn PM-Phasen fehlen.
- ✨ **Verbesserung:** Regelruhe bleibt grün.

## [5.2.7a] – 2026-06-30

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Harte Stops greifen trotz idle Ladevorgang bei echter Ladung.
- 🐛 **Fehlerbehebung:** Keine direkt angebunden 6A-Batterieladung unter Wallbox-Mindest-SoC-Untergrenze.
- 🧱 **Stabilität:** Batterie-Drain-Nullbudget ist ein E3DC-Hardstop.
- 📊 **Anzeige/Auswertung:** Stop-Anzeige läuft nicht 20 Sekunden nach.

### ☀️ PV, Prognose und Energiemanagement

- 🧱 **Stabilität:** PV-Freigabe bleibt ruhig.

## [5.2.7] – 2026-06-29

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Frühere manuelle Batterievorgaben bleiben nach ihrem Ende nicht fälschlich in der Anzeige stehen.
- 🐛 **Fehlerbehebung:** Das morgendliche Ladeziel blockiert am Abend keine noch verfügbare PV-Energie.
- 📊 **Anzeige/Auswertung:** Bei vollständig erwarteter PV-Deckung zeigt die Prognose nur wirksame Kurveneinstellungen; interne Vergleichseinstellungen bleiben außerhalb der normalen Bedienung.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB bleibt bei PV- und PV-plus-Akku-Führung zuverlässig in der gewählten Betriebsart.
- 🧱 **Stabilität:** Ohne unterstützte Phasenumschaltung entstehen keine wiederkehrenden Wechsel zwischen Mindeststrom und Stopp.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Wetterwarnungen verwenden passende Symbole; die Kopfzeile und der Mobilansicht Energiering wurden übersichtlicher.

## [5.2.6h] – 2026-06-29

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB-Pro-Phasenwechsel nach 1p-Rückschaltung beruhigt.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Unvollständige Mini-Tage ziehen die Hausprognose nicht mehr herunter.
- 🧱 **Stabilität:** Plausibilitätsprüfung-Obergrenze bleibt konservativ, aber realistisch.
- 🐛 **Fehlerbehebung:** Ladekurve springt nicht mehr über Tagesgrenzen.
- ✨ **Verbesserung:** Ladekurve und voraussichtliche Ladung getrennt.

## [5.2.6g] – 2026-06-28

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** ML-Verbrauchsprognose nach Reboot wiederhergestellt.
- 🐛 **Fehlerbehebung:** Keine dauerhaften 500W/300W-Rückfall bei vorhandenem Modell.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Datum im Hybrid-Hinweistexte.
- 🔎 **Diagnose:** Tageswechsel sichtbar.

## [5.2.6f] – 2026-06-28

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Speicherreserve-Entladung nur bei fehlendem Speicherplatz.
- 🔎 **Diagnose:** Speicherreserve-Druck sichtbar.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Klima als eigener Prognose-Verbraucher.
- 🐛 **Fehlerbehebung:** Hausverbrauch-Kopfzeile nutzt bereinigten Speicherplan.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Klima in der Prognose-Kopfzeile.
- 🔎 **Diagnose:** In Echtzeit- und Prognose-Artefakte erweitert.

## [5.2.6e] – 2026-06-28

### 🔋 Storage Manager

- 🧱 **Stabilität:** Optionaler Kurven-Feinregelung.
- ✨ **Verbesserung:** Freies E3DC-Automatik bleibt frei.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB Hauptsteuerung nutzt erkannte Ladepunktnummer.
- 🔎 **Diagnose:** Ladepunktquelle sichtbar.

## [5.2.6d] – 2026-06-28

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Halteentscheidungen zentralisiert.
- 🧱 **Stabilität:** Strom reduzieren vor Stop.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Keine Ansicht-Flackerei mehr.
- ✨ **Verbesserung:** Hintergrund-Tabs pollen schonender.

## [5.2.6c] – 2026-06-28

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Speicherreserve-Reserve führt laufenden Kurvenrahmen weiter.
- 🧱 **Stabilität:** E3DC-Automatik bleibt frei entladbar.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Start- und Phasenwechsel-Fenster zentral gehalten.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Moderne Akku-SoC-Anzeige beruhigt.
- ✨ **Verbesserung:** Akku-SoC direkt am Batteriesymbol.

## [5.2.6b] – 2026-06-27

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Octopus-Heat-Fenster bleiben sauber begrenzt.
- 🧱 **Stabilität:** Just-in-Time bleibt erhalten.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Akku-SoC direkt am Batteriesymbol.
- 🐛 **Fehlerbehebung:** Klassische Kompaktansicht wieder konsistent.

## [5.2.6a] – 2026-06-27

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Manuelles Batterieladen bleibt führend.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Moderne Weboberfläche-Kompaktansicht bleibt auf moderne Optik begrenzt.
- 🐛 **Fehlerbehebung:** Weboberfläche-Auswahl wird zuverlässig gespeichert.
- 🔄 **Migration/Kompatibilität:** Rückfallkette aktualisiert.

## [5.2.6] – 2026-06-27

### 🔋 Storage Manager

- 🧱 **Stabilität:** Der optionale gleitende Prognosehorizont wurde für wechselnde Tagesverläufe stabilisiert.
- 🐛 **Fehlerbehebung:** Günstige Preisfenster werden ruhiger genutzt; die Notstromreserve verhindert dabei keine fachlich zulässige Netzladung.
- 🛡️ **Sicherheit:** Ungültige Echtzeitmesswerte lösen keinen aktiven Eingriff aus.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** openWB und openWB Pro setzen Stromänderungen sowie Phasenübergänge kontrollierter um.
- 🔄 **Migration/Kompatibilität:** Die Rückfallkette wurde auf den freigegebenen Vorgängerstand aktualisiert.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Prognose, Marktladung und die gemeinsame Budgetierung steuerbarer Verbraucher wurden weiter zusammengeführt.
- ✨ **Verbesserung:** Die selbstlernende Prognose berücksichtigt neue Messwerte, ohne bei fehlenden Daten unsichere Stellbefehle auszugeben.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Kompakt-, Normal- und Detailansicht wurden vereinheitlicht; Klimadaten können als eigener Verbraucher angezeigt werden.
- 🛡️ **Sicherheit:** Eine vorbereitete Klimaanbindung bleibt ohne aktive Schaltbefehle.

## [5.2.5a] – 2026-06-25

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Kein falsches Automatik 0 W bei Unterkurven-Rückstand.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** RSCP-Messwertsätze bekommen Plausibilitätsflags statt versteckter 0-W-Werte.
- 🧱 **Stabilität:** Speicher und Wallbox nutzen nur gültige Leistungsframes aktiv.
- 🐛 **Fehlerbehebung:** Wallbox-Stromschritte bleiben treiberscharf.
- 🧱 **Stabilität:** 1p-Pflicht wird plausibilisiert.
- 🔎 **Diagnose:** Veralteter Fahrzeug-SoC wird sichtbar.
- 🔄 **Migration/Kompatibilität:** Stable-Rückfall bleibt v5.2.5.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche bleibt aktuell, Historie bleibt sauber.

### 📦 Distribution und Kompatibilität

- 🐛 **Fehlerbehebung:** Diagnose-ZIPs werden stärker komprimiert.

## [5.2.5] – 2026-06-24

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Fehlende Preise sind kein günstiges Netzladefenster.
- 🐛 **Fehlerbehebung:** Netzladen braucht freigegebene Verbraucher.
- 🐛 **Fehlerbehebung:** Speicher-Netzladen endet am echten Bedarf.
- 🔎 **Diagnose:** Marktregelung-Schwelle sichtbar.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Wallbox-Mindest-SoC verhält sich wie PV-Kurve ruhig, bis die Reserve offen ist.
- 🧱 **Stabilität:** Oberhalb Wallbox-Mindest-SoC darf das Auto netzneutral übernehmen.
- 🧱 **Stabilität:** Phasen-/Stop-Kanten sind gehärtet.
- 🐛 **Fehlerbehebung:** Energiebilanz plausibilisiert Direkt angebundene Wallbox-Zähler.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Regelruhe bleibt scharf auf echte Kanten.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Statische Strompreise bleiben im Diagramm durchgängig.

## [5.2.4g] – 2026-06-23

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Strom-Schrittweite liegt im Wallboxtreiber.
- ✨ **Verbesserung:** openWB-Schrittweite dokumentiert.
- 🐛 **Fehlerbehebung:** Direkt angebundene Wallbox-Tageszähler plausibilisiert.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Energiebilanz klar benannt.
- 🔎 **Diagnose:** Reine Kurven-Führung entwarnt.
- ✨ **Verbesserung:** Marktregelung bleibt Erprobungsstand.

## [5.2.4f] – 2026-06-23

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Wartende Wallbox-Mindest-SoC-Autos ziehen keinen Speicher-Entscheider mehr.
- 🧱 **Stabilität:** Oberhalb Wallbox-Mindest-SoC bleibt der E3DC autonom, solange die Wallbox die Leistung aufnehmen kann.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Ziel Wallbox-Mindest-SoC folgt unterhalb der Reserve der PV-Kurve ruhig.
- 🐛 **Fehlerbehebung:** PV-only-Untergrenze begrenzt laufende Direkt angebundene Wallboxen auf echten PV-Überschuss.
- 🧱 **Stabilität:** 1p/3p-Übergänge unter Untergrenze-Schutz schneller abgesichert.
- ✨ **Verbesserung:** Weboberfläche zeigt die Wallbox-Untergrenze direkt im Modus-Statusanzeige.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Fahrzeug voll und SoC-Anzeige brauchen bestätigte Quellen.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Doppelte Wallbox-Logzeilen verhindert.
- 🔎 **Diagnose:** Regelruhe-Diagnose gruppiert reine Kurvenführung.
- ✨ **Verbesserung:** Betriebsdokumente, Dienstkatalog und Rechteprüfung aktualisiert.

## [5.2.4e] – 2026-06-22

### 🔋 Storage Manager

- 🧱 **Stabilität:** Kleine Automatik-Rückkehrkanten bleiben ruhig.
- 🧱 **Stabilität:** Kein Überschuss -> CHARGE braucht wieder echten Ladebedarf.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Verlorenes Speicherbudget beendet alte Wärmepumpen-Leistungsanhebung zuverlässig.
- 🔎 **Diagnose:** Defizitgrund klarer.
- ✨ **Verbesserung:** Marktregelung bleibt Erprobungsstand.

## [5.2.4d] – 2026-06-22

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Eine geschützte openWB-Anbindung kann sich optional authentifizieren, statt an einer Zugriffsverweigerung zu scheitern.
- 📊 **Anzeige/Auswertung:** Die Hauptsteuerung der Wallbox wird in der Oberfläche eindeutig benannt.

## [5.2.4c] – 2026-06-22

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Marktregelung-Verbraucher speichern wieder zuverlässig.
- 🐛 **Fehlerbehebung:** Kein unnötiger Wärmepumpen-Regelung-Neustart.
- ✨ **Verbesserung:** Marktregelung-Einstellungen erklärt.

## [5.2.4b] – 2026-06-22

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Zielkorridor öffnet keinen 12-kW-Speicherbedarf mehr.
- 🧱 **Stabilität:** Regeln Entscheider bleibt ruhig.
- 🐛 **Fehlerbehebung:** Wallbox übernimmt Speicher-Überladung oberhalb berechneter Ladebedarf.



### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Forumtexte lassen sich auch in Browsern mit eingeschränkter Zwischenablage kopieren.
- 📊 **Anzeige/Auswertung:** Regelruhe-Auswertung mit Zeitraum.
- ✨ **Verbesserung:** Strompreislinien mit sauberen Flanken.

## [5.2.4a] – 2026-06-21

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Marktregelung nur bei prognostiziertem Energiemangel.
- 🐛 **Fehlerbehebung:** Markt-Entladesperre öffnet keine Ladegrenze.
- 🧱 **Stabilität:** Kurvenladung folgt gemessener Unterladung gedämpft.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Manuelle Wallbox-Pause löst alte Speicher-Holds.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Marktregelung und V5-Wording sichtbarer.

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** Telegram-Statistik akzeptiert Oberfläche-Zahlenwerte.

## [5.2.4] – 2026-06-20

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Abendziel blockiert zu frühen Freilauf.
- 🧱 **Stabilität:** Prognose-100-Ziele stärker geführt.
- 🐛 **Fehlerbehebung:** Autonome Wallbox ersetzt nicht die Speicherkurve.
- 🐛 **Fehlerbehebung:** EMS-Power-Settings werden aus 0 W rearmt.
- ✨ **Verbesserung:** Manuelle Batterietrainings laufen länger.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Beobachten mit Speicher-Regelung.
- ✨ **Verbesserung:** Einfache und erweiterte Ansicht konsistent.
- 🛡️ **Sicherheit:** Hausakku-Reserve besser bedienbar.
- ✨ **Verbesserung:** Wording geschärft.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Octopus Heat unterstützt günstige Preisfenster.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Fehlgeschlagene Tagesstatistik gilt nicht als erledigt.
- ✨ **Verbesserung:** Netzfluss richtungsabhängig eingefärbt.
- 📊 **Anzeige/Auswertung:** Netzqualität-Anzeige umbruchfest.

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** Telegram-Tagesstatistik scheitert nicht mehr still.

## [5.2.3d] – 2026-06-19

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Nach einer kurzen Freigabe an die E3DC-Automatik übernimmt die Ladekurve ihre Führung wieder unmittelbar. Dadurch entstehen keine wiederkehrenden Ladeimpulse durch eine verzögerte Rückkehr in den Haltezustand.

## [5.2.3c] – 2026-06-18

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Ladekurvenkante bleibt ruhig bei PV-/Exportumfeld.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Manuelle Pause endet beim Abstecken.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Ausgeschaltete Wärmepumpen werden heruntergelernt.
- 🐛 **Fehlerbehebung:** Alte ML-Prognosen werden nicht als aktuell angezeigt.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Batterie-Detailanzeige zeigt Zähler-/Bilanzdifferenzen.

## [5.2.3b] – 2026-06-18

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** E3DC-Wallbox-Untergrenze wird wirksam respektiert.
- 🔎 **Diagnose:** Untergrenze sichtbar und konsistent.
- 🐛 **Fehlerbehebung:** Moduswechsel beendet manuelle Pause.
- 🐛 **Fehlerbehebung:** Direkt an E3DC angebunden PV-Kurve nach Pause-Freigabe entprellt.
- 🧱 **Stabilität:** Mindeststrom-Stop nutzt ein Import-Integral.
- 🐛 **Fehlerbehebung:** Pause-Anzeige überall konsistent.
- ✨ **Verbesserung:** Energiequelle und Ladeabsicht klar getrennt.
- ⚙️ **Regelung:** Statuszeile ohne versteckte Planung.
- ✨ **Verbesserung:** Minimalistische Wallbox-Ansicht.
- 🛡️ **Sicherheit:** Beobachten bleibt Observe-only.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Beobachtete Wärmepumpenläufe sind keine Schaltbefehle.

## [5.2.3a] – 2026-06-17

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** PV- und Akkuladen berücksichtigt wieder die gewählte Hausakku-Reserve.
- 🐛 **Fehlerbehebung:** Keine neue direkte Startfreigabe direkt nach Stop.
- ✨ **Verbesserung:** Betriebsart, Ladeplan und globale Grenzwerte getrennt.
- ⚙️ **Regelung:** Statuszeile ohne versteckte Planung.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Sichtbare Texte verwenden deutsche Umlaute.

## [5.2.3] – 2026-06-17

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Minimalistische Wallbox-Ansicht.
- ✨ **Verbesserung:** SoC- oder kWh-Ziel.
- ✨ **Verbesserung:** Laiengerechtes Wording.
- 🛡️ **Sicherheit:** Regelung aus bleibt Observe-only.



### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Quell-Erholung taktet nicht mehr bei kurzen Request-Lücken.
- 🔎 **Diagnose:** Haltezustände-Zustand sichtbar.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Octopus Heat behält den normalen Arbeitspreis.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Einfache und erweiterte Ansichten.
- ✨ **Verbesserung:** Konfigurationsseite aufgeräumt.
- ✨ **Verbesserung:** Installationszentrale direkt öffnen.
- ✨ **Verbesserung:** Ansichten dokumentiert.

## [5.2.2d] – 2026-06-16

### 🔋 Storage Manager

- 🧱 **Stabilität:** Reale Wallboxladung behält den Speicher-Entscheider.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB Pro startet nicht mehr aus Scheinüberschuss.
- 🛡️ **Sicherheit:** Direktvermarktung blockiert den Direktsteuerung.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Regelruhe-Zeitleiste ohne Überlagerung.
- 🐛 **Fehlerbehebung:** Wärmepumpen-Detailanzeige erklärt Zählerdifferenzen.

## [5.2.2c] – 2026-06-16

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** V4-Bereinigung behält gültige Wärmepumpenfelder.

## [5.2.2b] – 2026-06-16

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Speicher-Entscheider-Gerangel beseitigt.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** PV-Kurve ruhig schützt das Abendziel.
- 🧱 **Stabilität:** Mindestleistungs-Kanten nutzbar.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Entscheider-/Zustand-Pendeln erkannt.
- 🔎 **Diagnose:** Keine falschen Kurven-Alarme.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Wetterbadge fachlich korrigiert.
- ✨ **Verbesserung:** Mobilansicht Tagesstatistik erweitert.

## [5.2.2a] – 2026-06-16

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Speicherreserve-Begriffe entschärft.
- ✨ **Verbesserung:** Eigener Schalter für Speicherreserve-Entladung.
- 🔎 **Diagnose:** Sperrgründe und Tagesbudget sichtbar.
- 🔎 **Diagnose:** PV-Prognose plausibilisiert.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Kurvenwerte logisch sortiert.
- ✨ **Verbesserung:** Mobilansicht Konfiguration einheitlich.

## [5.2.2] – 2026-06-15

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Nur-Lese-Vergleichsmodus wird beim Speichern erkannt.
- 🧱 **Stabilität:** Dienste werden auch aktiviert, gestartet oder neu gestartet.
- 🛡️ **Sicherheit:** Keine direkten direkter Dienstaufruf-Sonderwege im Konfigurationsseite.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Dienstverwaltung im Web-Installationsassistent.

## [5.2.1h] – 2026-06-15

### 🔋 Storage Manager

- 🧱 **Stabilität:** Kleine und große Speicher werden mit passenden Reserve- und Leistungsgrenzen behandelt.
- 🐛 **Fehlerbehebung:** Eine vollständige PV-Prognose führt im Zielkorridor nicht mehr zu unnötigem Nachladen.
- 🔎 **Diagnose:** Gründe für Reserve-, Lade- und Halteentscheidungen sind besser nachvollziehbar.

### 🔌 Wallbox Manager

- ⚙️ **Regelung:** openWB Pro, bidirektionale Wallboxen sowie Abfahrts- und Pendelenergie werden in der gemeinsamen Fahrzeugplanung berücksichtigt.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Wetterqualität, selbstlernende Prognose und die gemeinsame Planung steuerbarer Verbraucher wurden erweitert.
- ✨ **Verbesserung:** Haushaltsgeräte können als flexible Verbraucher berücksichtigt werden.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Direktvermarktung und Preisdifferenzgeschäfte werden als getrennte wirtschaftliche Anwendungsfälle dargestellt.

## [5.2.1g] – 2026-06-15

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Pendelrahmen gehärtet.
- 🧱 **Stabilität:** openWB Pro Phasenpause ruhiger.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Härtungsfelder 3-7 als Verträge sichtbar.
- 🧱 **Stabilität:** Anker bleiben erklärbar.

### 📈 Direktvermarktung und Strompreise

- 🛡️ **Sicherheit:** Direktvermarktung bleibt abgegrenzt.

## [5.2.1f] – 2026-06-15

### ☀️ PV, Prognose und Energiemanagement

- 🧱 **Stabilität:** Historischer Abregel-Speicherreserve.
- 🐛 **Fehlerbehebung:** Kaltwind-/Temperaturfaktor.
- 🐛 **Fehlerbehebung:** Komfortboden bleibt Speicherreserve-begrenzt.
- 🐛 **Fehlerbehebung:** Manuelle Lade-/Entladeziele werden sauber quittiert.
- 🛡️ **Sicherheit:** Manuelle SoC-Anker bleiben prognosebegrenzt.
- 🐛 **Fehlerbehebung:** Keine wandernden manuellen Anker.

## [5.2.1e] – 2026-06-14

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Gezieltes Freihalten von Speicherkapazität nutzt Verbraucher gezielter.
- 🐛 **Fehlerbehebung:** Prognose 100% folgt wieder der Ladekurve.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Zentraler Multi-Wallbox-Allokationsvertrag.
- 🐛 **Fehlerbehebung:** Ziel Wallbox-Mindest-SoC gilt auch bei Direkt angebundene Wallbox ruhiger.
- 🐛 **Fehlerbehebung:** 1p/3p-Startkanten gehärtet.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Mobilansicht Tagesstatistik zeigt kWh-Retter.

## [5.2.1d] – 2026-06-13

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Normale openWB bekommt einen Nebensteuerung-Ladevorgang-Vertrag.
- 🧱 **Stabilität:** go-e bekommt denselben Stufe-Zustand-Vertrag.
- 🔎 **Diagnose:** HTTP-/Stufe-Zustand-Wallboxen sind sichtbar.
- 🐛 **Fehlerbehebung:** Phantom-Entscheider vermeiden.

## [5.2.1c] – 2026-06-13

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** openWB Pro bekommt einen expliziten Ladevorgang-Vertrag.
- 🐛 **Fehlerbehebung:** Angebotene Ampere zählen nicht als echte Ladung.
- 🔎 **Diagnose:** openWB-Pro-Zustände erreichen Weboberfläche-Details.

## [5.2.1b] – 2026-06-13

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** E3DC-Automatik bleibt bei aktiver geregelter Wallbox frei.
- 🐛 **Fehlerbehebung:** Wallbox-Mindest-SoC-/Zielmodus pendelt nicht mehr gegen die Ladekurve.
- 🐛 **Fehlerbehebung:** Direkt an E3DC angebunden-PV-Starts übernehmen Ladevorgang-Entscheider sauber.
- 🧱 **Stabilität:** PV-Kurve für alle Wallboxen ruhiger.
- 🐛 **Fehlerbehebung:** Feste 3-phasige Direkt angebundene Wallboxen werden korrekt budgetiert.

## [5.2.1a] – 2026-06-13

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Geplante Ladefenster starten wieder aktiv.
- 🐛 **Fehlerbehebung:** Alter Stoppsperre blockiert keinen neuen Planstart.

## [5.2.1] – 2026-06-12

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Gehärteter Produktionsvertrag.
- 🐛 **Fehlerbehebung:** Kein zyklischer harter Stop ohne Grund.
- 🐛 **Fehlerbehebung:** Kein Startimpuls ohne physikalisches Leistungsbudget.
- 🐛 **Fehlerbehebung:** Ladeende wird exakt geführt.
- 🐛 **Fehlerbehebung:** Phantomladen nach Ladeende entfernt.
- 🔎 **Diagnose:** RSCP-Fehler sichtbar.
- ✨ **Verbesserung:** Direkt angebunden Tagesenergie exakt gezählt.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Wallbox-Betriebsdaten schreibt race-frei.
- 🐛 **Fehlerbehebung:** Wärmepumpenanzeige bleibt bei ausgeschaltetem Heizstab sichtbar.

### 📚 Dokumentation

- ✨ **Verbesserung:** Direkt angebunden-Wallbox-Vertrag dokumentiert.

## [5.2.0] – 2026-06-11

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** E3DC-Multi-Wallboxen werden robuster erkannt.
- 🐛 **Fehlerbehebung:** Phantomladen wird härter abgefangen.
- 🧱 **Stabilität:** Direkt angebundene Wallboxen halten ruhiger.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Langzeitbilanz neu strukturiert.
- ✨ **Verbesserung:** Konfiguration Download/Upload integriert.
- 🐛 **Fehlerbehebung:** Stufenpreise und Tageswechsel.
- 🔄 **Migration/Kompatibilität:** Dienste, Rechte und Aktualisierung geprüft.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Eigener Direktvermarktungszweig.
- ✨ **Verbesserung:** Wirtschaftlichkeitsprüfung sichtbar.
- ✨ **Verbesserung:** EEG-/Marktprämienvergleich.
- 🛡️ **Sicherheit:** Netzstrom-Arbitrage bleibt bewusst experimentell.
- ✨ **Verbesserung:** Direktvermarktungs-Vorschau.

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** Shelly-/Wärmepumpenmonitoring.

## [5.1.8j] – 2026-06-10

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Fehlende E3DC-Peakleistung ist nicht mehr 0 k Wärmepumpe.
- 🔎 **Diagnose:** Prognose kann Ursache sauber unterscheiden.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** V4-Bereinigung entfernt lokale lokale Installationsangaben nicht mehr.

## [5.1.8i] – 2026-06-10

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Ladekurve lässt den Speicher wieder laden.
- 🐛 **Fehlerbehebung:** Dachflächen akzeptieren deutsche Dezimalkommas.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** E3DC-0-k Wärmepumpe blockiert den Prognose nicht mehr.

## [5.1.8h] – 2026-06-09

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Konfiguration Download/Upload.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Pro 3 em-Messung läuft auch ohne Fahrzeugsteuerung.
- 🐛 **Fehlerbehebung:** Relais bleibt bei Nur-Messen unangetastet.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** V4-Rollback verdrahtet.

## [5.1.8g] – 2026-06-08

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Eindeutiger Nur-Lese-Vergleichsmodus-Statusanzeige in der Kopfzeile.
- 🐛 **Fehlerbehebung:** Entscheidungs-Statusanzeige nutzt Nur-Lese-Vergleichsmodus-Datenstände.

## [5.1.8f] – 2026-06-08

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Nur-Lese-Vergleichsmodus-Livequelle sichtbar.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Nur-Lese-Vergleichsmodus-Weboberfläche liest Hauptsystem-Datenstände.

## [5.1.8e] – 2026-06-08

### 🔋 Storage Manager

- ✨ **Verbesserung:** Optionaler Zielkurven-Modus Prognose 100.
- ✨ **Verbesserung:** Konfigurationsseite-Auswahl ergänzt.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Voreinstellungen des Nur-Lese-Vergleichsmodus werden zuverlässig gespeichert.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Passive Stiebel-Kühlung wird nicht mehr als Standby angezeigt.

## [5.1.8d] – 2026-06-08

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Wallbox-Livewerte nutzen dieselbe Normalisierung.
- 🧱 **Stabilität:** Wallbox-Leerlauf-Wiederholungsverzögerung.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Edge-Datenstände für in Echtzeit- und Speicherplandaten.
- 🛡️ **Sicherheit:** Zentrale Speicherentscheidung bleibt führend.
- 🔎 **Diagnose:** Kurzer Echtzeit-Status-Datenstände-Zwischenspeicher.
- 🔎 **Diagnose:** Dienst-Lastprofile und Diagnose-Datenstände.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche-Wiederholungsverzögerung für Hintergrundtabs.

## [5.1.8c] – 2026-06-08

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Nur-Lese-Vergleichsmodus-Client als echte Nur-Lese Vergleichsinstanz vorbereitet.
- 🛡️ **Sicherheit:** Kein Failover, keine Hardwarebefehle.



### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Webdaten-Verzeichnis gehärtet.

### 📚 Dokumentation

- ✨ **Verbesserung:** Anleitung für Betriebsumgebungen ergänzt.

## [5.1.8b] – 2026-06-08

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Hausverbrauch nicht aus asynchroner Bilanz hochziehen.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** WPM-M3.21-Register sauber angebunden.
- 🐛 **Fehlerbehebung:** Keine Phantom-Kältespeicherwerte.
- ✨ **Verbesserung:** Dimplex-Leistung ehrlich markiert.
- ✨ **Verbesserung:** Dimplex-Register dokumentiert.
- 🐛 **Fehlerbehebung:** Mitteltemperatur wird nicht mehr erfunden.
- 🔄 **Migration/Kompatibilität:** Saison-Rückfall bleibt intern erlaubt.

### 🖥️ Weboberfläche

- 🔎 **Diagnose:** Uwe-Fall abgesichert.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Mindestanforderung Speicherplatz angehoben.
- ✨ **Verbesserung:** Administrative Installationsaufgaben benötigen keine direkte Anmeldung als Systemverwalter mehr.

## [5.1.8a] – 2026-06-08

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Zwischenziele bleiben harte Anker.
- 🐛 **Fehlerbehebung:** UTC-Hosts verschieben keine Uhrzeiten mehr.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Prognose-Kopfleiste bleibt nicht bei 0.0 kWh hängen.
- 🐛 **Fehlerbehebung:** Netzphasen bei Wurzelzähler-Seriennummern.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Standby statt irreführendem WW-/Kühlbetrieb.
- 🐛 **Fehlerbehebung:** WW-Leistungsquelle gewinnt gegen Kühlanforderung.
- 🐛 **Fehlerbehebung:** Mehr Heizkreis- und Speicherwerte im Weboberfläche.
- 🔎 **Diagnose:** Heizleistung bei Stiebel sichtbar.
- ✨ **Verbesserung:** Leistungsquelle lesbar.

## [5.1.8] – 2026-06-08

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Die Kapazität mehrerer Batterieschränke wird als Gesamtsystem plausibel zusammengeführt.
- 🔎 **Diagnose:** Korrekturen an Kapazitätswerten bleiben nachvollziehbar.



### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Langzeit-PV-Erträge bleiben auch bei einem unvollständigen PV-Zähler nutzbar.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Die Prognoseanzeige bleibt bei vorübergehend fehlenden Strompreisdaten nutzbar.

## [5.1.7] – 2026-06-07

### 🔋 Storage Manager

- 🧱 **Stabilität:** Abregelreserve vor Online-Dienst-Edge-Spitzen.
- ✨ **Verbesserung:** Echter Abregeldruck bleibt Pflichtladung.
- 🔎 **Diagnose:** Reserve getrennt sichtbar.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Laufender Sommer-/Warmwasserbetrieb wird nicht mehr als Standby angezeigt.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Sicherungen-Limit gegen Altlasten.
- ✨ **Verbesserung:** Manuelles Sicherungen-Pruning.

## [5.1.6] – 2026-06-07

### 🔋 Storage Manager

- 🔎 **Diagnose:** Glättung bleibt sichtbar.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Schlafende Neben-Wallbox bleibt ruhig.
- ✨ **Verbesserung:** Gemeinsame Wallbox-Grundregeln.
- 🧱 **Stabilität:** Fahrzeugzuordnung pro Zeitfenster robust.

### ☀️ PV, Prognose und Energiemanagement

- 🔄 **Migration/Kompatibilität:** Prerelease-Schiene freigegeben.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Expertenmenü neu gegliedert.

## [5.1.5f] – 2026-06-06

### 🔋 Storage Manager

- 🔎 **Diagnose:** Status nennt den führenden Regelung.
- ✨ **Verbesserung:** Autonome Wallboxladung klarer.
- 🔎 **Diagnose:** Entscheider-Felder im Echtzeit-Status.
- 🐛 **Fehlerbehebung:** Ladekurve reagiert ohne Neustart auf neue Ziele.
- 🐛 **Fehlerbehebung:** Langzeit-Quellenbilanz bleibt physikalisch.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Ziel Wallbox-Mindest-SoC taktet nicht mehr hektisch.
- 🧱 **Stabilität:** Kurze Wolken werden gehalten.
- 🐛 **Fehlerbehebung:** Direkt an E3DC angebunden Hardstops entschärft.
- 🐛 **Fehlerbehebung:** Sofort bis Preislimit lässt PV weiter laden.
- 🐛 **Fehlerbehebung:** Ziel Wallbox-Mindest-SoC trennt Speicherladung und Auto-Leistungsbudget.
- 🧱 **Stabilität:** Priorität ist kein Monopol mehr.
- 🔎 **Diagnose:** Ladepriorität wird in den Wallbox-Details sichtbar.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Nachtwerte werden gekappt.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Stiebel-Kühlbetrieb bleibt im Weboberfläche sichtbar.
- 🐛 **Fehlerbehebung:** WPM-Touch-Normalzustand 0.
- 🐛 **Fehlerbehebung:** SG-Freigabe ohne Besitzer wird zurückgesetzt.
- 🐛 **Fehlerbehebung:** Echtzeitverbindung-Daten robust gelesen.

## [5.1.5e] – 2026-06-05

### ♨️ Wärmepumpe und Wärme

- 🔎 **Diagnose:** WPM-Softwarestand wird gelesen.
- 🔎 **Diagnose:** SG-Rohwerte bleiben sichtbar.
- 🔎 **Diagnose:** Leistungsregister nachvollziehbar.
- ✨ **Verbesserung:** Optionales Feld für WPM Software.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Docker-Installationen bieten keine unpassende lokale Dienstinstallation mehr an.
- ✨ **Verbesserung:** Richtiger Docker-Ablauf.

## [5.1.5d] – 2026-06-05

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Keine wandernden jüngste Einträge-Hilfsanker.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Ziel Wallbox-Mindest-SoC nähert sich ruhiger an.
- 🐛 **Fehlerbehebung:** openWB-Pro-Fahrzeug-SoC springt nach Regelung-Neustart nicht mehr hoch.



### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Web-Update fängt Darstellung statt Betriebsdaten ab.
- 🐛 **Fehlerbehebung:** MQTT-Hub-Installationsassistent ist V4-tauglich.

## [5.1.5c] – 2026-06-05

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Kurvenanker wandern nicht mehr.
- 🧱 **Stabilität:** Erreichbares Tagesziel bleibt Diagnose, nicht neuer Anker.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB-Phantomladung nach Stop gelöscht.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Phasenbelastung wieder sichtbar.
- 🐛 **Fehlerbehebung:** EMS-Netzleistung bleibt führend.
- ✨ **Verbesserung:** Wurzelzähler klarer erklärt.
- 🐛 **Fehlerbehebung:** Harte Notstromreserve in der Prognose.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Negativpreis-Leistungsanhebung nur für EPEX/Börse.
- 🐛 **Fehlerbehebung:** Speicher-Arbitrage nutzt Octopus-Endkundenpreis.
- ✨ **Verbesserung:** Wallbox-Preislimit geschärft.

## [5.1.5b] – 2026-06-05

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Echte Startanker bleiben sichtbar stabil.
- 🐛 **Fehlerbehebung:** Kein wandernder Morgenanker.
- 🧱 **Stabilität:** Hoher berechneter Ladebedarf darf früher laden.
- ✨ **Verbesserung:** Erreichbarkeit verständlicher.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Mobilansicht Update-Feld.
- 🐛 **Fehlerbehebung:** Update-direkten Webaufruf nutzt den aktuellen Einstieg.

## [5.1.5a] – 2026-06-04

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB-Pro-Fahrzeug-SoC überlebt Regelung-Neustart.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Konfigurierte Dienste können automatisch installiert werden.
- ✨ **Verbesserung:** Wärmepumpen-Konfiguration typspezifisch.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Dimplex WPM Touch / NWPM via Modbus TCP.
- ✨ **Verbesserung:** Konfigurierbare Dimplex-Register.
- ✨ **Verbesserung:** SG-Ready-Steuerung.
- 🔎 **Diagnose:** Livewerte im Wärmepumpen-Weboberfläche.
- ✨ **Verbesserung:** Offizielle Dimplex-Dokumentation abgeglichen.
- ✨ **Verbesserung:** Heizstab/BWWP-Zusatzfelder werden eingeklappt.

## [5.1.5] – 2026-06-04

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** openWB-Phantomleistung nach Stop reduziert.
- 🧱 **Stabilität:** openWB Pro Wakeup robuster.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Kontrollierte Wallboxen pausieren unter dem Speicher-Untergrenze hart.
- 🐛 **Fehlerbehebung:** Speicherziel bleibt das Tagesziel.
- 🐛 **Fehlerbehebung:** Ruhiger Wiederanlauf oberhalb des Floors.
- 🐛 **Fehlerbehebung:** E3DC bleibt für Hauslasten frei.
- 🧱 **Stabilität:** Speicherladung bleibt Wallbox-unabhängig.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Stiebel-ISG-Kühlstatus korrekt gelesen.
- 🧱 **Stabilität:** Ladekurven-Änderungen werden frischer übernommen.
- 🛡️ **Sicherheit:** Installationsverzeichnis gehärtet.

## [5.1.4h] – 2026-05-31

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Physikalischer Ampere-Deckel greift sofort.
- 🧱 **Stabilität:** Keine harten Neustart-Sprünge nach oben.
- 🛡️ **Sicherheit:** E3DC bleibt in Automatik.

## [5.1.4g] – 2026-05-31

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Berechneter Ladebedarf ist wieder feste Führungsgröße.
- 🧱 **Stabilität:** Wallbox-Leistungsbudget sieht dieselbe berechneter Ladebedarf-Führung.
- ✨ **Verbesserung:** Begriff geschärft.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Entladung bleibt im PV-Modus offen.

## [5.1.4f] – 2026-05-31

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** PV-Kurve ruhig bleibt PV-only.
- 🐛 **Fehlerbehebung:** Speicher schützt die Kurve bei aktiver Wallbox.
- ✨ **Verbesserung:** Zwei Zwischenziele für die Ladekurve.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Startfreigaben werden gehalten.
- 🧱 **Stabilität:** Phasenwechsel werden entprellt.
- 🔎 **Diagnose:** Mehr Pro-Diagnosen.

## [5.1.4e] – 2026-05-30

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Direkt angebunden Wallboxdaten werden berücksichtigt.

## [5.1.4d] – 2026-05-30

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Wallbox-Mindest-SoC-Halten gibt wieder frei.
- 🧱 **Stabilität:** Hysterese bleibt ruhig.
- 🐛 **Fehlerbehebung:** Direkt angebundene Wallbox-Bilanz gegen Messversatz.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Warnungen werden unabhängig vom PV-Prognose aktualisiert.
- 🐛 **Fehlerbehebung:** Wetterwarnungs-Statusanzeige erkennt mehr reale Signale.

## [5.1.4c] – 2026-05-30

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Kein falscher Luxtronik-Zwang in der Diagnose.
- 🐛 **Fehlerbehebung:** Stiebel-Fehlermeldung verständlicher.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Systempakete gezielt vorbereiten.
- ✨ **Verbesserung:** Headless-Paketmodus.
- 🧱 **Stabilität:** Paketliste zentralisiert.

## [5.1.4b] – 2026-05-30

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Wallbox-Mindest-SoC bleibt Speicherziel während externer Ladung.
- 🧱 **Stabilität:** Kein Rückfall zur höheren Tageskurve bei erreichtem Wallbox-Mindest-SoC.
- 🛡️ **Sicherheit:** Externe Wallbox bleibt Nebenbetrieb.

## [5.1.4a] – 2026-05-30

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Externe Wallbox bleibt Nebenbetrieb.
- 🧱 **Stabilität:** Wallbox-Mindest-SoC ist die einzige Sondergrenze.
- 🧱 **Stabilität:** Kurze Wallbox-Intent-Aussetzer verlieren den Speicher-Entscheider nicht.
- 🛡️ **Sicherheit:** Keine Speicherentladung in externe Wallbox.

## [5.1.4] – 2026-05-30

### 🔋 Storage Manager

- ✨ **Verbesserung:** Zwei Kurven statt einer.
- 🐛 **Fehlerbehebung:** Speicherreserve nur aus echtem Abregeldruck.
- 🧱 **Stabilität:** Große und kleine Speicher werden unterschieden.
- 🛡️ **Sicherheit:** Abendziel vor schönem Speicherreserve.
- 🛡️ **Sicherheit:** Gezieltes Freihalten von Speicherkapazität bleibt letzter aktiver Eingriff.
- 🔎 **Diagnose:** Abregelschutz wird sichtbar.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB-Hauptsteuerung-Ladefenster takten nicht mehr bei kurzem 0-W-Leistungsbudget.
- 🧱 **Stabilität:** openWB/openWB Pro Netzfenster starten sanfter.
- 🛡️ **Sicherheit:** Autonome openWB bleibt autonom und schützt den Speicher.
- 🐛 **Fehlerbehebung:** openWB Pro startet robuster.
- 🐛 **Fehlerbehebung:** Tagesbilanz trennt externe openWB-Leistung wieder vom Hausverbrauch.

## [5.1.3f] – 2026-05-30

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Direkt an E3DC angebundene Wallboxen werden nicht mehr fälschlich verriegelt.
- 🧱 **Stabilität:** Wiederholter Startversuch arbeitet nicht gegen eigene Stops.
- 🐛 **Fehlerbehebung:** Keine Phantomleistung aus RSCP-Restwerten.

## [5.1.3e] – 2026-05-30

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Volle oder startverweigernde Fahrzeuge werden nicht wiederholt angesteuert.
- 🐛 **Fehlerbehebung:** Eigene Stopps gelten nicht als abgeschlossenes Fahrzeugladen; nach Ladeende bleibt keine Phantomleistung stehen.
- 🧱 **Stabilität:** Ohne bestätigte Ladeleistung wird der Strom nicht weiter erhöht.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Luxtronik erhält identische Warmwasserziele nicht mehr zyklisch erneut; iDM-Daten bleiben bei einer leeren Rückmeldung erhalten.

## [5.1.3d] – 2026-05-29

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Keine hängende Wallbox-Leistung nach Ladeende.
- ✨ **Verbesserung:** Browser-Glättung folgt derselben AHA-Logik.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Kerndienste werden beim Update gesammelt gestartet.
- 🧱 **Stabilität:** Dienstverwaltung-Startlimits werden vor dem finalen Neustart bereinigt.

## [5.1.3c] – 2026-05-29

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Pro-Reserve und alte Zählerwerte robuster.
- 🐛 **Fehlerbehebung:** Octopus-Heat-Kurve ohne Lücken.
- ✨ **Verbesserung:** Systemvoraussetzungen ergänzt.

### 🛠️ Installation und Update

- 🧱 **Stabilität:** Installationszentrum findet den echten Installationsassistent robuster.
- ✨ **Verbesserung:** Konfigurierte Dienste werden beim Speichern vorbereitet.

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** MQTT-Hub installiert seine aktuelle Regelung Abhängigkeit.
- 🧱 **Stabilität:** Status-Topics sind keine Messwertfehler.

## [5.1.3b] – 2026-05-29

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Bestätigter Start, danach zügig Zielstrom.
- 🐛 **Fehlerbehebung:** Kein Rückfall auf 6 A bei widersprüchlichen openWB-Pro-Werten.
- 🛡️ **Sicherheit:** Start- und Ende-Regeln bleiben getrennt.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Solcast-Tagesbudget konfigurierbar.
- ✨ **Verbesserung:** Weboberfläche an aktuellen Solcast-Stand angepasst.

## [5.1.3a] – 2026-05-29

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Aus heißt aus, Ende heißt Ende.
- 🐛 **Fehlerbehebung:** Keine Startloops nach vollem Fahrzeug.
- 📊 **Anzeige/Auswertung:** Eindeutige Anzeige statt falscher Gewissheit.
- 🛡️ **Sicherheit:** NGNA bleibt still.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Auftrag endet bei Ziel-SoC.
- 🧱 **Stabilität:** Wartende Fenster schreiben nicht zyklisch.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** iDM-Kühlgrenze besser auffindbar.

## [5.1.3] – 2026-05-28

### 🔋 Storage Manager

- 🧱 **Stabilität:** Wallbox-Mindest-SoC-Rückfall friert die Kurve nicht mehr scheinbar ein.
- 🐛 **Fehlerbehebung:** Kurven-Neuberechnung bleibt nachvollziehbar.
- ✨ **Verbesserung:** Geplante Fremdlast-Stützung.

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Wallbox-Mindest-SoC bleibt Schutzgrenze.
- 🐛 **Fehlerbehebung:** Phantomladen im Standby unterdrückt.
- 🧱 **Stabilität:** Modus-Prioritäten bleiben getrennt.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Standardisierte Diagnosepakete.

## [5.1.2d] – 2026-05-28

### 🔋 Storage Manager

- 🧱 **Stabilität:** Abregelschutz ignoriert Verbraucherrauschen.
- 🧱 **Stabilität:** Kurven-Rückstand holt bei aktiver Wallbox echte PV-Reste nach.
- 🧱 **Stabilität:** Prognose-Automatik nutzt freie Rest-PV vollständiger.
- 🧱 **Stabilität:** Lernender Korrekturrahmen bleibt bis zur Kurve aktiv.
- 🛡️ **Sicherheit:** Autonome Wallbox respektiert Wallbox-Mindest-SoC.
- ✨ **Verbesserung:** openWB-Reichweite wird lokal interpoliert.

### ☀️ PV, Prognose und Energiemanagement

- 🛡️ **Sicherheit:** Rechte-Reparatur respektiert den Standby-System-Standby.
- 🔎 **Diagnose:** Healthcheck unterscheidet Hauptsystem und Standby-System.

### ♨️ Wärmepumpe und Wärme

- 🧱 **Stabilität:** Eigene Kühlgrenze für iDM-Leistungsanhebung.
- ✨ **Verbesserung:** Konfigurierbare Kühlfreigabe.
- 🧱 **Stabilität:** Quell-Erholung bekommt eindeutigen Besitzer.
- 🐛 **Fehlerbehebung:** Stiebel/Shelly-Tagesverbrauch zählt wieder.

### 🛠️ Installation und Update

- 🛡️ **Sicherheit:** HA-Standby-System startet keine Schreibdienste nach Update.

## [5.1.2c] – 2026-05-28

### 🔋 Storage Manager

- 🧱 **Stabilität:** Lernender Korrekturrahmen gegen Wellenladung.
- 📊 **Anzeige/Auswertung:** Ruhigere Anzeige im Speicherregelung.

## [5.1.2b] – 2026-05-28

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Autoerkennung führt die sichtbare Konfiguration.
- ✨ **Verbesserung:** Ladepunkte als Auswahl.
- 🛡️ **Sicherheit:** NGNA bleibt wirklich beobachtend.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Langzeit-Archivar als Kernsystem.
- 🧱 **Stabilität:** Kernsysteme werden vollständig sichergestellt.

## [5.1.2a] – 2026-05-27

### 🔋 Storage Manager

- 🛡️ **Sicherheit:** Komfort-Netz-Rückfall explizit.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** openWB-Autoerkennung.
- ✨ **Verbesserung:** Weboberfläche zeigt erkannte Rolle.

### 🛠️ Installation und Update

- 🧱 **Stabilität:** Weboberfläche-Update pollingfest.
- 🧱 **Stabilität:** Update-Verarbeitung defensiv geladen.
- 🔄 **Migration/Kompatibilität:** Fehlerbehebung-Suffixe korrekt sortiert.

## [5.1.2] – 2026-05-27

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Gezieltes Freihalten von Speicherkapazität zieht sicheren Speicherreserve ab.
- 🛡️ **Sicherheit:** Netz-Rückfall bleibt Restbedarf.
- ✨ **Verbesserung:** Komfort-gezieltes Freihalten von Speicherkapazität klar getrennt.
- 🐛 **Fehlerbehebung:** Normaler Kurvenrückstand holt weniger defensiv auf.
- 🧱 **Stabilität:** Laderahmen wird auch bei normalem Rückstand nachgeführt.
- ✨ **Verbesserung:** Kurvenanzeige nutzt Regel-SoC.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Stiebel-Tageszähler.
- 🔎 **Diagnose:** Kompakte Diagnose ohne Wärmepumpe stabil.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Docker-Rückfall als Host-Befehl.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Gezielt zurück auf Release.

## [5.1.1] – 2026-05-26

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Harte Kurvenanker werden nachgeführt.
- 🧱 **Stabilität:** Abendziel wird früher abgesichert.
- 📊 **Anzeige/Auswertung:** Anzeige spricht von Laderahmen.

### 🔌 Wallbox Manager

- 🔎 **Diagnose:** openWB-Fremdregelung sichtbarer.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Tageswerte nach Mitternacht.
- 🔎 **Diagnose:** Kältespeicher im Verlauf.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Neuinstallation trotz aktuellem Git-Stand.
- 🧱 **Stabilität:** Weboberfläche-Abgleich gehärtet.
- 🛡️ **Sicherheit:** Keine doppelte Rechte-Reparatur.
- ✨ **Verbesserung:** Konsolenmenü aufgeräumt.

## [5.1.0] – 2026-05-25

### 🔋 Storage Manager

- 🧱 **Stabilität:** Kurvenladung wird sanfter geführt.
- 🐛 **Fehlerbehebung:** Sanfter Freilauf startet nicht mehr zu früh.
- 🐛 **Fehlerbehebung:** Kein Vollgas-Sprung beim Wallbox-Start.
- 🔎 **Diagnose:** Wirksamer Auftrag wird nachvollziehbar.

### ☀️ PV, Prognose und Energiemanagement

- 🧱 **Stabilität:** Gezieltes Freihalten von Speicherkapazität folgt dem Ziel bis zum Kurvenstart.
- ✨ **Verbesserung:** Verbraucherbudget klarer benannt.
- ✨ **Verbesserung:** Geplante Lastfenster.
- ✨ **Verbesserung:** Lastfenster-Schutzwerte sind feste Regeln.
- 🛡️ **Sicherheit:** Lastfenster unter 2 kW werden abgewiesen.
- 🛡️ **Sicherheit:** Zeitfenster werden direkt validiert.
- ✨ **Verbesserung:** Hinweistexte für Lastfenster.
- 🛡️ **Sicherheit:** Keine unplanbare Dauerlast-Raterei.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Speicherregelung ist Energie-Besitzer.
- ✨ **Verbesserung:** Quell-Erholung für geeignete Wärmepumpen.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Regelungsdokumentation aktualisiert.

## [5.0.6] – 2026-05-23

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Gezieltes Freihalten von Speicherkapazität wird zeitlich geführt.
- 🧱 **Stabilität:** Verbrauchersteuerung für BEV/Wärmepumpe.
- 🧱 **Stabilität:** Später Kurvenrückstand darf Rest-PV mitnehmen.
- 🛡️ **Sicherheit:** Ziel erreicht heißt Freigabe.
- 🛡️ **Sicherheit:** Keine unplanbare Speicher-Preisstrategie.

### 🖥️ Weboberfläche

- 🔎 **Diagnose:** Entscheidungslogs werden komprimiert.
- 🔎 **Diagnose:** EMS-Reaktionszeit sichtbar.
- 📊 **Anzeige/Auswertung:** Wallbox-Anzeige präzisiert.
- ✨ **Verbesserung:** PV-Kacheln zeigen Ist plus Restprognose.

## [5.0.5f] – 2026-05-23

### 🔋 Storage Manager

- 🛡️ **Sicherheit:** Hausversorgung bleibt freigegeben.
- 🧱 **Stabilität:** Wallbox-Regelung respektiert den Boden hart.
- 🐛 **Fehlerbehebung:** Diagnosegrund korrigiert.

## [5.0.5e] – 2026-05-22

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Nachtverbrauch nutzt echte saisonale Nachtdaten.
- 🔎 **Diagnose:** Max erreichbar bleibt nachvollziehbar.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Wallbox-Befehl-Sperre mit Datum.
- 🧱 **Stabilität:** Gezieltes Speicherplatzschaffen über die Wallbox bleibt kontrolliert geregelt.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Unplausible PV-Plateaus werden physikalisch gekappt.

## [5.0.5d] – 2026-05-22

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Aufholleistung skaliert wieder mit dem Speicher.
- 🧱 **Stabilität:** Lineares Taper-Band an der Kurve.
- 🐛 **Fehlerbehebung:** Kein Frei/0-W-Flattern nach Erreichen der Kurve.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Wirksamer Ladeauftrag statt nur berechneter Ladebedarf.
- 🔎 **Diagnose:** Herleitung im Hinweistexte.
- ✨ **Verbesserung:** Keine Wallbox-Warteanzeige ohne Direkt angebundene Wallbox.

## [5.0.5c3] – 2026-05-22

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Deutlicher aktueller Kurvenrückstand wird nachgezogen.
- 🛡️ **Sicherheit:** Keine Rückkehr zu Vollgas-Aufholjagden.
- 🔎 **Diagnose:** Rückstand in den Reglerdaten sichtbar.
- 🐛 **Fehlerbehebung:** Aktive EMS-Limits sind keine Hardware-Warnung.
- ✨ **Verbesserung:** Feld klarer benannt.

## [5.0.5c2] – 2026-05-22

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Keine ungeführte Automatik-Aufholjagd unter der Kurve.
- 🧱 **Stabilität:** Berechneter Ladebedarf und Abregelbedarf werden sauber kombiniert.
- 🧱 **Stabilität:** Hysterese gegen Modusflattern.

### 🖥️ Weboberfläche

- 🛡️ **Sicherheit:** Keine Rückkehr zu direkten Web-Git-Rechten.
- ✨ **Verbesserung:** Kein erzwungener Echtzeit-Fetch vor jedem Dialog.
- 🔎 **Diagnose:** Schnellere Diagnose bei Startproblemen.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Update-Check nutzt den geschützter Installationsweg.

## [5.0.5c1] – 2026-05-22

### 🔋 Storage Manager

- 🛡️ **Sicherheit:** RSCP-Derating bleibt Gegencheck.
- 🧱 **Stabilität:** Kein sinusförmiges Gegenregeln.
- 🐛 **Fehlerbehebung:** Batterie- und Hausleistungs-Rückkopplung entfernt.
- 🐛 **Fehlerbehebung:** Berechneter Ladebedarf wird oberhalb der Momentankurve nicht mehr vorgezogen.
- 🛡️ **Sicherheit:** 300-W-Mindestfreigabe bei aktivem Abregelschutz.
- 🧱 **Stabilität:** Ladeverluste werden über den Netzpunkt ausgeregelt.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Abregel-Ladebedarf vor berechneter Ladebedarf.
- 🔎 **Diagnose:** Ziel- und Freigabegrenze sichtbar.

## [5.0.5c] – 2026-05-22

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Gezieltes Freihalten von Speicherkapazität endet vor dem Beginn der Ladekurve.
- 🛡️ **Sicherheit:** Eine prognostizierte Wärmepumpenlast gilt nicht ohne Bestätigung als verfügbare Energiesenke.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Ladefenster und ein bestätigtes Ladeende stoppen zuverlässig; ein volles Fahrzeug bleibt bis zum nächsten Steckvorgang gesperrt.

### ☀️ PV, Prognose und Energiemanagement

- 🧱 **Stabilität:** Abregelgrenze und Nachlauf wurden konservativer ausgelegt; große Fahrzeuglasten werden auch nahe der Wechselrichtergrenze sauber berücksichtigt.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Die 24- und 48-Stunden-Ansicht läuft wieder gleitend weiter; der Hausverbrauch wird bei aktiven EMS-Grenzen geglättet.

## [5.0.5b1] – 2026-05-21

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** Elektrische Leistung als MQTT-Rückfall akzeptiert.

## [5.0.5b] – 2026-05-21

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Prognosejahr wird aus echtem Datum berechnet.
- ✨ **Verbesserung:** Prognosemonat als Hinweistexte.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Stiebel-Seite zeigt keine Luxtronik-Reste mehr.
- 🐛 **Fehlerbehebung:** Alte Echtzeit-Dienste werden beim Typwechsel deaktiviert.
- 🐛 **Fehlerbehebung:** Stiebel-Tagesenergie fließt in Verlauf und Hausverbrauchsbereinigung.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Octopus Heat verfälscht den Eco-Bewertung nicht mehr.

## [5.0.5a] – 2026-05-21

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Abregel-Schutz wird nach echtem Druck wieder freigegeben.
- 🛡️ **Sicherheit:** Echte PV-Spitzen bleiben geschützt.

## [5.0.5] – 2026-05-21

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Stiebel-Livedaten werden im Weboberfläche bevorzugt verarbeitet.
- 🧱 **Stabilität:** Hz-Webscraping hat automatischen Wiederholungsverzögerung.
- ✨ **Verbesserung:** Weboberfläche-Hinweis ergänzt.

## [5.0.4h] – 2026-05-21

### 🔋 Storage Manager

- 🔎 **Diagnose:** Kompakte Diagnose unterscheidet weiche Kurvenführung und echte Auffälligkeiten.
- 🐛 **Fehlerbehebung:** RSCP-Starteinstellungen werden zuverlässig gespeichert.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** openWB-Software-Hauptsteuerung bewusst steuerbar.
- 🛡️ **Sicherheit:** openWB Pro bleibt eigener Direktsteuerung.
- 🐛 **Fehlerbehebung:** openWB-Pro-Phantomladung abgefangen.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Vitalwerte als PDF speicherbar.

## [5.0.4g] – 2026-05-20

### 🔋 Storage Manager

- ✨ **Verbesserung:** DWD-/Open-Meteo-Unwetterwächter.
- 🛡️ **Sicherheit:** Regeleingriff und Netzladen getrennt.
- ✨ **Verbesserung:** Nachtreserve und Netz-Morgenpuffer.
- ✨ **Verbesserung:** Winterereignisse berücksichtigt.
- ✨ **Verbesserung:** Batterie-Grunddaten entzerrt.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Externer Shelly-Leistungsmesser für Stiebel.
- 🐛 **Fehlerbehebung:** Docker-Installationszentrum blockiert Stiebel nicht mehr falsch.
- 🐛 **Fehlerbehebung:** ISG-Prozessdaten-Hz ist optionale Aktivierung und loggt ruhiger.
- 🔎 **Diagnose:** ISG-Register robuster gelesen.
- 🐛 **Fehlerbehebung:** Stiebel-Registeroffset explizit abgesichert.
- ✨ **Verbesserung:** WPMG-Phasenleistung als optionaler Direktwert.
- ✨ **Verbesserung:** Stiebel- und Docker-Doku erweitert.

## [5.0.4f] – 2026-05-20

### 🔋 Storage Manager

- 🔎 **Diagnose:** Tages-KPIs für Speicher, Energiemanagement und Wallboxen.
- 🐛 **Fehlerbehebung:** Implausible E3DC-Kapazitätsrohwerte werden plausibilisiert.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Speicherentscheidungen mit Regelbesitzer.
- 🔎 **Diagnose:** Wärmebudget sauber getrennt.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Stiebel-Eltron-Echtzeit-Dienst vorbereitet.
- 🛡️ **Sicherheit:** Keine Modbus-Schreibzugriffe im Echtzeit-Dienst.
- 🔎 **Diagnose:** Wärmepumpen-Diagnose generisch benannt.
- ✨ **Verbesserung:** Stiebel-Eltron-Dokumentation ergänzt.

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** MQTT-Hub loggt ruhiger.

## [5.0.4e] – 2026-05-20

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Kein hartes Vollgas bis zur SoC-Toleranz.
- 🔎 **Diagnose:** Neue Vergleichsdaten.
- ⚙️ **Regelung:** Mobilansicht Speicher-Regelung-Karte öffnet die Ladekurve.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Bright-Modus-Kontraste verbessert.
- ✨ **Verbesserung:** Redundantes Soll entfernt.
- 🐛 **Fehlerbehebung:** Energie-Flow-Layout bleibt updatesicher.
- 🐛 **Fehlerbehebung:** Flow-Punkte treffen die Nodes.

## [5.0.4d] – 2026-05-20

### 🔋 Storage Manager

- 🛡️ **Sicherheit:** Harte Entladung nur als Rückfall.
- 🔎 **Diagnose:** Kompakte Diagnose unterscheidet Verbraucher-Wartezustand und Rückfall.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Hardware-6A ist keine E3DC-Control-Startfreigabe.
- 🐛 **Fehlerbehebung:** Kein falscher Startimpuls bei Leistungsbudget 0.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Prognosegrafik erfindet keinen gezieltes Freihalten von Speicherkapazität mehr.
- ✨ **Verbesserung:** Prognose-Pause im Bright Modus lesbarer.
- ✨ **Verbesserung:** RSCP-Echtzeit-Statusanzeige besser erkennbar.

## [5.0.4c] – 2026-05-19

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Vitals-Direktseite lädt Helfer selbst.

## [5.0.4b] – 2026-05-19

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Saubere Freilauf-Übergabe am Kurvenende.
- 🐛 **Fehlerbehebung:** Batterie-Vitals laufen wieder unter Apache.



### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Alte intelligente Ladeplanung-/Ladeplanung-Navigation entfernt.
- 🔎 **Diagnose:** Mobilansicht Speicher-Status integriert.
- ✨ **Verbesserung:** Mobilansicht Ringanzeige bereinigt.
- 🐛 **Fehlerbehebung:** Darkmode-Schalter mobil repariert.
- 🧱 **Stabilität:** Batterie-Kachel bleibt stabil.
- 🔎 **Diagnose:** Echte Fehler im Vital-Weboberfläche sichtbar.

## [5.0.4a] – 2026-05-19

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Kurvenladung gibt den Speicher nicht mehr komplett frei.
- 🐛 **Fehlerbehebung:** Neustart-/Haltezeit-Kante beseitigt.
- 🧱 **Stabilität:** Automatik ist wieder Übergabe statt Regelbefehl.
- 🛡️ **Sicherheit:** Keine neue Modusanzeige.

## [5.0.4] – 2026-05-19

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Kurvenführung bleibt im E3DC-Automatik.
- 🐛 **Fehlerbehebung:** Preis-/Zeitfenster-Halten nutzt Entladegrenzen statt Ruhezustand.
- 🐛 **Fehlerbehebung:** Alte Nebenregelkreise entfernt.
- 🐛 **Fehlerbehebung:** Gezieltes Freihalten von Speicherkapazität führt den Kurvenstart explizit.
- 🧱 **Stabilität:** Folgetage eindeutig.
- 🐛 **Fehlerbehebung:** Dynamische EMS-Momentanwerte nicht mehr als Hardware-Limits.
- 🐛 **Fehlerbehebung:** E3DC-Packkapazität wird auf Schrankebene normalisiert.
- ✨ **Verbesserung:** Interne V5-Regelungseinstellungen aus der normalen Konfiguration ausgeblendet.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Entscheidungsfunktionen getrennt.
- 🛡️ **Sicherheit:** Befehl-Sperre bleibt alleiniger Schreibzugang.

## [5.0.3e] – 2026-05-18

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Vor Morgenanker wird bei PV wieder geregelt.
- 🐛 **Fehlerbehebung:** Nacht-Automatik und Morgen-PV getrennt.
- 🧱 **Stabilität:** Kompakte Diagnose zeigt die neue Kante eindeutig.

## [5.0.3d] – 2026-05-18

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Nachtbetrieb bleibt vor dem Morgenanker in Automatik.
- 🐛 **Fehlerbehebung:** Nachtanker-Fehler beseitigt.
- 🧱 **Stabilität:** Kurvenwerte werden zwischen aktiven Ankern interpoliert.

## [5.0.3c] – 2026-05-17

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Konfigurierbare Wallbox-Schaltzeiten pro Ladepunkt.
- 🐛 **Fehlerbehebung:** Kein automatisches Rückspringen auf PV-Modus.
- 🐛 **Fehlerbehebung:** Tageswerte mit Fremd-Wallbox bereinigt.
- 🐛 **Fehlerbehebung:** Langzeit-Archiv repariert aktuelle Fehlzeilen.
- 🧱 **Stabilität:** openWB und openWB Pro strikt getrennt.
- 📊 **Anzeige/Auswertung:** Capability-Anzeige angepasst.

## [5.0.3b] – 2026-05-17

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Deaktiviert / Keine Wallbox ist hart NGNA.
- 🐛 **Fehlerbehebung:** openWB wechselt nicht mehr unbeabsichtigt in den PV-Modus zurück.
- 🧱 **Stabilität:** openWB und openWB Pro getrennt behandelt.
- 🧱 **Stabilität:** Frische 3p-Kommandos gewinnen gegen veraltet openWB-Status.
- 🔎 **Diagnose:** Letzter Wallbox/openWB-Befehl sichtbar.

## [5.0.3a] – 2026-05-17

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Gezieltes Freihalten von Speicherkapazität verhindert vermeidbaren Netzbezug.
- 🐛 **Fehlerbehebung:** Proaktive Kurvenbremse oberhalb der Ladekurve.
- 🧱 **Stabilität:** Kurvenführung bleibt netzschonend.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB-Pro-Fahrzeugidentität stabilisiert.
- 🧱 **Stabilität:** openWB/openWB Pro rampen schneller und ruhiger.
- 🐛 **Fehlerbehebung:** openWB-Pro-Startfreigabe bei 0-Leistungsbudget gehärtet.
- ✨ **Verbesserung:** openWB-Pro-Firmwareupdate auf Nutzerwunsch.

## [5.0.3] – 2026-05-17

### 🔋 Storage Manager

- ✨ **Verbesserung:** Speicher-Entscheidungsrecorder.
- ✨ **Verbesserung:** Voller Regelung-Entscheidungsbaum.
- ⚙️ **Regelung:** Diagnosefenster zeigt Regelung-Entscheidungen.
- 🧱 **Stabilität:** Formale Speicher-Zustandswechsel.
- 🧱 **Stabilität:** Prognose-Vertrauen als Regelgröße.
- 🐛 **Fehlerbehebung:** Nacht-Idle bei Netzbezug gehärtet.

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Wallbox Befehl-Sperre.
- 🔎 **Diagnose:** Wallbox Befehl-Sperre Diagnose.
- 🐛 **Fehlerbehebung:** openWB/openWB Pro Fahrzeugerkennung.
- 🧱 **Stabilität:** openWB/openWB Pro Startimpuls beruhigt.
- ✨ **Verbesserung:** Ladeplanung gegen Fehlbedienung.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Zentraler Konfigurationsprüfung.
- ✨ **Verbesserung:** Ladekurven-Vorschau in der Konfiguration.



### 🖥️ Weboberfläche

- 🔎 **Diagnose:** Top-Menü und Wärme-Status bereinigt.
- 🛡️ **Sicherheit:** Seiten-Neustarts laufen über Dienst-geschützter Aufruf.

## [5.0.2e] – 2026-05-16

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Bezugspunkte der Ladekurve bleiben innerhalb ihres Zeitfensters stabil.

### ☀️ PV, Prognose und Energiemanagement

- 🧱 **Stabilität:** Ungültige Echtzeitdaten bleiben wirkungslos; eine Haltezeit verhindert Pendelbewegungen zwischen Automatik und aktiver Regelung.
- 🔎 **Diagnose:** Die wirksamen Feineinstellungen sind in der Diagnose sichtbar.

## [5.0.2d] – 2026-05-15

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Gastfahrzeuge mit unbekannter Phasenzahl.



### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Watchdog-Nachlauf nach Updates.
- 🐛 **Fehlerbehebung:** Rechte-Reparatur meldet Erfolg korrekt.
- 🐛 **Fehlerbehebung:** Dienst-Restarts normalisiert.

## [5.0.2c] – 2026-05-15

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Morgige Ladekurve nach Sonnenuntergang sichtbar.
- ✨ **Verbesserung:** Prognosechart zeigt die Sollkurve.
- 🐛 **Fehlerbehebung:** Fahrzeuganzeige wird beim Abstecken bereinigt.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Watchdog-Startphase mit regelmäßige Statusmeldung.
- 🐛 **Fehlerbehebung:** Notfall-Neustart nutzt Dienst-geschützter Aufruf.

## [5.0.2b] – 2026-05-15

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Watchdog pausiert bei Updates.
- ✨ **Verbesserung:** Der installierte Systemwächter erhält Korrekturen bei Aktualisierungen automatisch.

## [5.0.2a] – 2026-05-15

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Kurvenbremse auf Kurven-Plateaus.
- 🛡️ **Sicherheit:** Netzwächter für echte Lastsprünge.
- 🐛 **Fehlerbehebung:** PV-Kurve und Ziel-Wallbox-Mindest-SoC sauber getrennt.
- 🧱 **Stabilität:** Wallbox-Hochlauf und Fahrzeugphasen gehärtet.

## [5.0.2] – 2026-05-15

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Solcast-Mehrdach-Hinweis hervorgehoben.
- 🐛 **Fehlerbehebung:** Wärme-Regelungs-Statusanzeige nur bei Wärmeverbraucher.

## [5.0.1] – 2026-05-15

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Neuer Speicherregelung ist jetzt kanonisch.
- 🐛 **Fehlerbehebung:** Frühere manuelle Vorgaben werden bei der Aktualisierung übernommen.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Zwei Solcast-Dachflächen mit einem Account.
- ✨ **Verbesserung:** Solcast-Hilfe erweitert.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Weboberfläche-Update nutzt den sicheren geschützter Installationsweg.
- 🐛 **Fehlerbehebung:** Rechte-Reparatur aus dem Weboberfläche bleibt geschützter Aufruf-konform.

## [5.0.0] – 2026-05-15

### 🔋 Storage Manager

- ✨ **Verbesserung:** Speicherregelung Next.
- 🐛 **Fehlerbehebung:** Aktive RSCP-Eingriffe werden gehalten.
- 🛡️ **Sicherheit:** Entladeleistung respektiert Nutzereingabe.
- 🛡️ **Sicherheit:** Notstromreserve und Reserven bleiben geschützt.

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** NGNA wirklich One-Shot.
- ✨ **Verbesserung:** Ladepriorität nur bei Dual-Wallbox.
- 🧱 **Stabilität:** openWB, openWB Pro und go-e verwenden eine gemeinsame Wallboxregelung.
- 🐛 **Fehlerbehebung:** Geplante Ladefenster enden hart.
- ✨ **Verbesserung:** Fahrzeug-SoC je Wallbox stabiler.

### 🖥️ Weboberfläche

- ⚙️ **Regelung:** Regelung-Statusanzeige vereinheitlicht.
- 🔎 **Diagnose:** Wiederkehrende Hinweise der Speicher-, Wallbox- und Wärmeregelung werden gedrosselt; Warnungen, Fehler und wichtige Zustandswechsel bleiben sichtbar.
- ✨ **Verbesserung:** Energiefluss Layout bleibt erhalten.

## [4.9.9d] – 2026-05-14

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Luxtronik/Energie-Regelung startet wieder sauber.

## [4.9.9c] – 2026-05-14

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Direkt an E3DC angebundene Wallbox startet robuster.
- 🐛 **Fehlerbehebung:** Fahrzeugzuordnung stabilisiert.
- 🐛 **Fehlerbehebung:** Keine Phantom-Fahrzeuge an freier WB2.

## [4.9.9b] – 2026-05-13

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Energiefluss Layout bleibt nach Updates erhalten.

## [4.9.9a] – 2026-05-13

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Ladekurve vor dem ersten Stützwert korrekt.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Prognose-Halt für alle aktiven Wallbox-Modi.
- 🐛 **Fehlerbehebung:** openWB Pro fällt im Prognose-Halt nicht mehr auf 1p zurück.
- 🛡️ **Sicherheit:** Prognose-Automatik ist Haltefreigabe, kein Vollgas.
- 🧱 **Stabilität:** Frühere Steuerungnahe Wallbox-Nachführung.
- 🧱 **Stabilität:** E3DC bleibt häufiger autonom.
- 🔎 **Diagnose:** Freies Wallbox-Leistungsbudget sichtbar.
- 🐛 **Fehlerbehebung:** Fahrzeugprofile kommen ins Weboberfläche.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Luxtronik-Zustände vereinfacht.
- 🐛 **Fehlerbehebung:** Ladeplanung trennt WB1 und WB2 sichtbar.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Energie-Flow-Layout-Editor.
- ✨ **Verbesserung:** Standardlayout per Schaltflächen.
- 🐛 **Fehlerbehebung:** Einstellungen speichern bleibt sichtbar.
- 🐛 **Fehlerbehebung:** Speicher-Regelung-Status bleibt ohne Wallbox erhalten.

## [4.9.9] – 2026-05-12

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Wallbox-Modi bereinigt.
- 🐛 **Fehlerbehebung:** Wallbox-Modus und Fahrzeugzuordnung speichern wieder sicher.
- 🛡️ **Sicherheit:** Aus ist wirklich aus.
- ✨ **Verbesserung:** Geplantes Netzladen in allen aktiven Modi.
- 🧱 **Stabilität:** Speicher-/Wallbox-Übergänge abgesichert.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Direkte evcc/openWB-Wallboxleistung wirkt sofort.
- 📊 **Anzeige/Auswertung:** Deaktivierte Wallboxen verschwinden aus der Oberfläche.
- 🐛 **Fehlerbehebung:** Dienstverwaltung-Startlimit korrekt platziert.

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** MQTT-Konfigurationswechsel greift ohne Handarbeit.

## [4.9.8i] – 2026-05-12

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Ziel-Wallbox-Mindest-SoC deckelt externe Wallboxen sauber.
- 🧱 **Stabilität:** Direkt an E3DC angebundene Wallbox am 6A/3p-Minimum beruhigt.
- 🛡️ **Sicherheit:** Phasen- und Startlogik respektiert den wirksamen Deckel.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Neuinstallation liefert Weboberfläche nicht mehr als Klartext aus.
- 🐛 **Fehlerbehebung:** Web-Update-Vorprüfung reparierbar.

## [4.9.8h] – 2026-05-12

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Preisplan-Speicherschutz dreistufig.
- 🐛 **Fehlerbehebung:** Ziel-Wallbox-Mindest-SoC flacht die Speicher-Ladekurve ab.
- 🧱 **Stabilität:** openWB/openWB-Pro-Regelung beruhigt.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Hausverbrauch stabiler bei externer Wallboxlast.
- ✨ **Verbesserung:** Prognose-Azimuth frei eingebbar.
- ✨ **Verbesserung:** Prognose-Zeile aufgeräumt.

## [4.9.8g] – 2026-05-12

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Echtzeit-Status bleibt Weboberfläche-kompatibel.
- 🧱 **Stabilität:** Hausabsicherung bleibt im Blick.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Per-Wallbox-Maximalstrom.
- ✨ **Verbesserung:** Wallbox-Bedienung entschlackt.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Direkte MQTT-Wallboxleistung.
- ✨ **Verbesserung:** MQTT-Konfiguration sichtbarer.

## [4.9.8f] – 2026-05-11

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Installations- und Aktualisierungsablauf direkt startbar.
- 🐛 **Fehlerbehebung:** Wallbox-Netzpreislimit begrenzt nur Modus 5.
- ✨ **Verbesserung:** Historische openWB-Echtzeit-Direktsteuerung entfernt.
- ✨ **Verbesserung:** Bright-Modus-Konsistenz verbessert.
- 🐛 **Fehlerbehebung:** MQTT/HA-Eingang ignoriert leere Messwerte.
- ✨ **Verbesserung:** Fieser-Kardinal-Workaround dokumentiert.

### 📦 Distribution und Kompatibilität

- 🐛 **Fehlerbehebung:** Docker-Erststart bleibt wartend statt tot.
- 🐛 **Fehlerbehebung:** Das Installationszentrum arbeitet im Docker-Betrieb robuster.

## [4.9.8e] – 2026-05-11

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Gezieltes Freihalten von Speicherkapazität ist wieder eindeutig deaktivierbar.
- 🐛 **Fehlerbehebung:** Startfenster 0 ist Auto statt Tot-Schalter.
- ✨ **Verbesserung:** Wetterwarnungs-Statusanzeige.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** openWB Echtzeit-Tasten wieder robust.
- ✨ **Verbesserung:** Direktladen klar benannt.
- 🛡️ **Sicherheit:** Web-Schaltflächen sind echte Schaltflächen.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Wärmepumpe farblich getrennt.
- 🐛 **Fehlerbehebung:** Strompreis-Kurven ohne falsche Flanken.
- 🐛 **Fehlerbehebung:** Release-Datum stabil.
- 🐛 **Fehlerbehebung:** Docker-Portprüfung robuster.

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** Die Aktualität wird für jeden MQTT- und Home-Assistant-Messwert getrennt bewertet.

## [4.9.8d] – 2026-05-11

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Gewitter-/PV-Einbruch beruhigt.
- 🧱 **Stabilität:** Netz-Wächter nutzt reale Entladung.
- ✨ **Verbesserung:** Klarnamen im Weboberfläche.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** MQTT/HA-Wärmepumpe sichtbar.

### 📦 Distribution und Kompatibilität

- 🐛 **Fehlerbehebung:** Docker-Installationen erhalten wieder zuverlässig das aktuelle Container-Abbild.
- ✨ **Verbesserung:** Docker-Volumes erklärt.

## [4.9.8c] – 2026-05-11

### 🔋 Storage Manager

- 🧱 **Stabilität:** Gezieltes Freihalten von Speicherkapazität wartet sauber auf Verbraucher.
- 🐛 **Fehlerbehebung:** Kurvenbremse entlastet über Wallbox.
- 🧱 **Stabilität:** Übergänge abgesichert.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Normale openWB nutzt offizielle Simple Schnittstelle-Modi.
- 🧱 **Stabilität:** openWB Pro Start- und Phasenlogik beruhigt.
- 🐛 **Fehlerbehebung:** BEV-voll-Sperre entfernt.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Scheinleistung für openWB/openWB Pro sichtbar.
- 🐛 **Fehlerbehebung:** Hausverbrauch bei Fremdverbrauchern geglättet.
- 🐛 **Fehlerbehebung:** HA/io Broker-Messwerte dokumentiert und abgesichert.

## [4.9.8b] – 2026-05-10

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Verschachtelte Alt-Repositories ignoriert.
- 🐛 **Fehlerbehebung:** Versionsvergleich robuster.

## [4.9.8a] – 2026-05-10

### 🖥️ Weboberfläche

- 🧱 **Stabilität:** Der Link zum PV-Forum öffnet wieder zuverlässig den neuesten Beitrag.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Phantom-Statusanzeige im Web-Oberfläche-Update entfernt.
- 🐛 **Fehlerbehebung:** Self-Update-Check nutzt frische Werte.
- 🐛 **Fehlerbehebung:** Git-Vergleich robuster.

## [4.9.8] – 2026-05-10

### 🔋 Storage Manager

- 🧱 **Stabilität:** Ladekurvenführung beruhigt.
- 🧱 **Stabilität:** Netz-Wächter und Abregelschutz sauberer platziert.
- 🧱 **Stabilität:** Preis-/Netzladen begrenzt.

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Neue reduzierte Modusstrategie.
- 🧱 **Stabilität:** Schütz-Flattern reduziert.
- 🐛 **Fehlerbehebung:** openWB/openWB Pro Tageszähler haben Vorrang.
- 🐛 **Fehlerbehebung:** Zwei-Wallbox-Statistik konsolidiert.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Tageswerte in den Kacheln.
- 🐛 **Fehlerbehebung:** PV-Kachel gehärtet.
- 🐛 **Fehlerbehebung:** SoC-Prognose-Kopf rechnet Tages-Restwerte.

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** Diagnosepakete maskieren MQTT-Zugangsdaten.

## [4.9.7g] – 2026-05-10

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** openWB-Startschleife gedrosselt.
- ✨ **Verbesserung:** Abbruchzähler robuster.
- ✨ **Verbesserung:** openWB-Pro-SoC wird auch während der Ladung nutzbar.
- ✨ **Verbesserung:** Unbekannte openWB-Fahrzeuge können direkt zugeordnet werden.
- 🐛 **Fehlerbehebung:** Reichweite und geladene Reichweite werden getrennt behandelt.
- 🐛 **Fehlerbehebung:** Bluelink/Online-Dienst-Werte haben Vorrang vor Schätzwerten.
- 🐛 **Fehlerbehebung:** Dual-Wallbox-Fahrzeugzuordnung bleibt Zeitfenster-treu.
- 🐛 **Fehlerbehebung:** openWB/openWB-Pro-Steckerstatus bleibt auch bei 0 W sichtbar.
- ✨ **Verbesserung:** Wallbox-Modi sind verständlicher benannt.
- 🐛 **Fehlerbehebung:** Leistungsänderungen der Wallbox erfolgen in ruhigeren Schritten.
- 🐛 **Fehlerbehebung:** Preisfenster schützen den Hausakku.
- 🐛 **Fehlerbehebung:** Kurvenauslauf ist ruhiger.
- 🐛 **Fehlerbehebung:** WB2-Ladeplanung nutzt den richtigen Wallbox-Typ.

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Diagnosepakete sind forumstauglich kompakter.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Wärmepumpe sauber deaktivierbar.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Leere oder defekte Betriebsdaten blockiert HA nicht mehr.
- 🐛 **Fehlerbehebung:** Aktualisierungen korrigieren veraltete Installationsangaben automatisch.
- 🐛 **Fehlerbehebung:** ML-Artefakte bekommen gemeinsame Web-Rechte.
- ⚙️ **Regelung:** Docker-Planung nach ML-Lernprozess klarer eingeordnet.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Mittagsziel erzwingt Ladekurvenführung.
- 🐛 **Fehlerbehebung:** Kurventoleranz greift wieder bei 3% statt 30%.
- ✨ **Verbesserung:** Ein gemeldeter Praxisfall wurde abgesichert.
- 🐛 **Fehlerbehebung:** Lokale ML-Modelle erhalten zuverlässig die benötigten Zugriffsrechte.
- ✨ **Verbesserung:** Speicher-Simulator loggt ML-Verbrauchsquellen eindeutig.
- 🐛 **Fehlerbehebung:** ML-Lernprozess kann in Docker aus der Echtzeit-Historie starten.

## [4.9.7b] – 2026-05-08

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Eingestelltes Mittagsziel bleibt harte Nutzervorgabe.
- ✨ **Verbesserung:** Abendziel bleibt getrennte Erreichbarkeitsfrage.
- ✨ **Verbesserung:** Optionale Integrationen können über das Installationszentrum eingerichtet werden.
- ✨ **Verbesserung:** Konfigurationsbuttons springen zum richtigen Feld.
- 🐛 **Fehlerbehebung:** Die Einrichtung optionaler Integrationen prüft die benötigten Zugriffsrechte.
- 🐛 **Fehlerbehebung:** Kein falsches Grün bei sofort crashenden Diensten.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Externe Wallbox-Leistung wird aus dem Hausverbrauch herausgerechnet.
- ✨ **Verbesserung:** SoC-Auslesung sauber abgesichert.
- ✨ **Verbesserung:** openWB Pro und Dual-Wallbox-Betrieb integriert.
- 🐛 **Fehlerbehebung:** Energiefluss und Wallbox-Kacheln für zwei Ladepunkte.
- 🐛 **Fehlerbehebung:** SoC-Prognose wieder regelungsnah.
- ✨ **Verbesserung:** Versionierung bereinigt.
- 🐛 **Fehlerbehebung:** Veraltet Multi-Connect-/Wallbox-Summenwerte werden herausgefiltert.
- 🐛 **Fehlerbehebung:** Kein aktives Laden ohne verbundenes Fahrzeug.

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Prognose springt nach Tagesende auf den nächsten PV-Tag.
- 🐛 **Fehlerbehebung:** Prognose bleibt physikalischer und glatter.
- 🐛 **Fehlerbehebung:** Wallbox-Verlauf pro Ladepunkt trennbar.
- 🐛 **Fehlerbehebung:** Ökobewertung blockiert gezieltes Freihalten von Speicherkapazität nicht mehr pauschal.

### 🖥️ Weboberfläche

- 🛡️ **Sicherheit:** Etappen-Hinweise durch Betriebsmodell ersetzt.
- ✨ **Verbesserung:** Installationszentrale dokumentiert.
- 🔎 **Diagnose:** Diagnosepaket für Bare Metal und Docker.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** WB1/WB2 per MQTT getrennt nutzbar.
- ✨ **Verbesserung:** MQTT-Wizard, Hilfe und Smart-Home-Doku erweitert.
- 🔎 **Diagnose:** Diagnosepaket enthält MQTT-Eingangsdaten.
- ✨ **Verbesserung:** MQTT-Hub im Docker erklärt.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** ML-Modell bei frischen Docker-Installationen erklärt.

## [4.9.6] – 2026-05-06

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Die E3DC-Automatik ist wieder der neutrale Grundzustand und wird nicht durch alte Lade- oder Entladegrenzen festgehalten.
- 🛡️ **Sicherheit:** Notstromreserve, Abregelschutz und Netzbezugsschutz haben Vorrang vor Komfort- und Preisoptimierung.
- ⚙️ **Regelung:** Unterhalb der Ladekurve bleibt der Speicher regelbar; ein unerreichbares Tagesziel löst keine Kurvenjagd aus.
- 🧱 **Stabilität:** Morgenpuffer, Tagesziel und Schlechtwetterreserve werden mit Hysterese und stabilen Bezugspunkten geführt.
- 🔎 **Diagnose:** Kapazität, Zelltemperaturen, Ladezyklen und SoH mehrerer Batterieschränke werden plausibel zusammengeführt.

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Hausanschlussgrenze und Mindest-SoC schützen auch Installationen mit mehreren Wallboxen.
- 🐛 **Fehlerbehebung:** Phantomleistung, Messversatz und ein veralteter Kabelstatus werden nicht mehr als echte Ladung gewertet.
- 🧱 **Stabilität:** Start, Stopp und Leistungsänderungen erfolgen nur bei bestätigter Ladung; laufende Stromvorgaben überstehen einen Neustart.
- 📊 **Anzeige/Auswertung:** Reichweite, Steckerzustand und mehrere Ladepunkte werden eindeutig dargestellt.

### ☀️ PV, Prognose und Energiemanagement

- ⚙️ **Regelung:** Der Speicherregelung bleibt alleiniger Entscheider für Speicherbefehle; Wallbox und Wärmepumpe melden nur ihren Leistungsbedarf.
- 🐛 **Fehlerbehebung:** Hausverbrauch, SoC-Prognose und PV-Prognose werden nicht durch einzelne Ausreißer oder doppelt gezählte Verbraucher verfälscht.
- 🛡️ **Sicherheit:** Gezieltes Freihalten von Speicherkapazität endet bei schlechterer Prognose und verhindert vermeidbaren Netzbezug.

### ♨️ Wärmepumpe und Wärme

- 🧱 **Stabilität:** Ein modulierender Heizstab reagiert bei kleinem PV-Überschuss ruhiger und wird im Energiefluss nicht doppelt gezählt.
- 🐛 **Fehlerbehebung:** Unterbrochene Modbus-Verbindungen erzeugen keine schnellen Wiederholungen; echte Fehler bleiben von der Leistungsbilanz getrennt.

### 📈 Direktvermarktung und Strompreise

- 🐛 **Fehlerbehebung:** Der Tageswechsel erzeugt keinen falschen Nullpreis; zusammenhängende Preisfenster bleiben ohne Unterbrechung nutzbar.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Planwerte und Echtzeitspitzen, Wallboxzustände sowie Ladekurve und Prognose werden klarer getrennt.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** MQTT und Home Assistant erhielten eine geführte Einrichtung, nachvollziehbare Datenkanäle und automatische Geräteerkennung.
- 🐛 **Fehlerbehebung:** Matter-Schalter erhalten eindeutige Namen; ein Zurücksetzen der Kopplung bricht die Weboberfläche nicht ab.

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Docker unterstützt frei zugeordnete Webanschlüsse; Aktualisierung, vollständiger Produktumfang und Hinweise für Synology-Installationen wurden korrigiert.

## [4.9.3] – 2026-05-01

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Nacht- und Abendfreigabe zeigen wieder echtes Automatik.
- ✨ **Verbesserung:** Keine Kurvenjagd nach PV-Ende.
- 🐛 **Fehlerbehebung:** Max erreichbar bezieht sich auf den angezeigten Tag.
- ✨ **Verbesserung:** Dauerzustände werden gedrosselt geloggt.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** openWB/go-e erzeugen keinen heimlichen Ladeplan mehr.
- ✨ **Verbesserung:** Wallbox-Ladeplanung ohne Plan-Spam.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Systemwächter reagiert weniger nervös auf kurze Dienst-Neustarts.
- 🐛 **Fehlerbehebung:** Rechte- und Altprozess-Bereinigung robuster.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Luxtronik-Werte gehen nicht mehr auf dem Weg ins Weboberfläche verloren.
- 🔎 **Diagnose:** Wiederkehrende Null-Watt-Hinweise der Wärmepumpen werden reduziert; Schutzentscheidungen und echte Zustandswechsel bleiben sichtbar.
- 🐛 **Fehlerbehebung:** Langzeit- und Peak-Saving-Anzeigen konsistenter.
- ✨ **Verbesserung:** Hilfe, README und Fach-Dokumentation auf 4.9.3 aktualisiert.

## [4.9.2] – 2026-05-01

### 🔋 Storage Manager

- ✨ **Verbesserung:** Abregelschutz berücksichtigt Kurvennachlauf.
- ⚙️ **Regelung:** Abregelschutz-Rampe gegen Sollwert-Springen.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** openWB/go-e Phantomwerte und Preisboost-Freigabe.
- ✨ **Verbesserung:** Systemwächter startet Speicherregelung vor Failsafe neu.
- ✨ **Verbesserung:** Ladekurven-Erklärung erweitert.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Negativpreis-/Preis-Leistungsanhebung für Speicher, Wallbox und Wärmepumpe.
- ✨ **Verbesserung:** Sicherer Ausstieg aus dem Preis-Leistungsanhebung.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Preis-Leistungsanhebung und Ladekurvenstatus im Weboberfläche.

## [4.9.1c] – 2026-05-01

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Ladekurven-berechneter Ladebedarf wird direkt gesendet.
- ✨ **Verbesserung:** Keine doppelten CHRG-Pulse durch berechneter Ladebedarf-Obergrenze.
- ✨ **Verbesserung:** Wallbox-Prioritäten werden ohne widersprüchliche Speicherentladung umgesetzt.

## [4.9.1b] – 2026-05-01

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Vorgelagerte Entladung nutzt eigene Entladerampe.
- 🧱 **Stabilität:** Trajektorien-Hysterese für vorgelagerte Entladung.
- ✨ **Verbesserung:** Systemwächter-regelmäßige Statusmeldung in vorgelagerte Entladung-Pausen.

## [4.9.1a] – 2026-04-30

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Keine Tagesladekurven-Eingriffe bei PV 0W.
- ✨ **Verbesserung:** Nachtfreigabe nach defensivem Start-Ruhezustand.
- 🐛 **Fehlerbehebung:** Zweite Solcast-Konfiguration überlebt Docker-Neustart.
- 🐛 **Fehlerbehebung:** Mehrere Solcast-Prognosen werden korrekt zusammengeführt.
- 🐛 **Fehlerbehebung:** Solcast-Zwischenspeicher wird bei geänderter Resource-ID erneuert.
- 🐛 **Fehlerbehebung:** ML-Prognose wird atomar geschrieben.

## [4.9.0] – 2026-04-30

### 🔋 Storage Manager

- ⚙️ **Regelung:** Die Ladekurve dient als weiches Zwischenziel und bremst den normalen PV-Betrieb nicht unnötig aus.
- 🛡️ **Sicherheit:** Abregelschutz und Notstromreserve haben Vorrang vor der Ladekurve.
- 🐛 **Fehlerbehebung:** Eine zu steile Ladekurve, fehlerhafte Null-Prozent-Ziele und verlorene Zielzeitpunkte nach Neustarts wurden korrigiert.
- ✨ **Verbesserung:** Manuelle Lade- und Entladevorgaben sind wieder verfügbar und werden nicht durch alte Sperrzustände blockiert.
- 🧱 **Stabilität:** Kurvenziele bleiben in einem rollierenden Zeitfenster stabil und reagieren nicht auf einzelne Messwertsprünge.

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Der Mindest-SoC der Hausbatterie wird mit Hysterese geschützt; Laden stoppt bei echtem Netzbezug kontrolliert.
- ⚙️ **Regelung:** E3DC-Wallbox und openWB erhalten getrennte, klar zugeordnete Betriebsarten und Leistungsbudgets.
- 🧱 **Stabilität:** Stromänderungen erfolgen in begrenzten Schritten; Start, Pause und Wiederaufnahme werden zeitlich beruhigt.
- 📊 **Anzeige/Auswertung:** Wallbox-Betriebsarten und Feineinstellungen werden in verständlichem Klartext angezeigt.

### ☀️ PV, Prognose und Energiemanagement

- ⚙️ **Regelung:** Die Regelung hält den Speicher nahe der Zielkurve, nutzt drohende Abregelung aber weiterhin vorrangig zum Laden.
- 🐛 **Fehlerbehebung:** Netzbezug, unvollständige SoC-Messungen und veraltete Kurvenpunkte führen nicht mehr zu sprunghaften Lade- oder Entladevorgaben.
- 🧱 **Stabilität:** Wolkenphasen, Neustarts und kurzfristige Prognoseabweichungen werden mit Hysterese und begrenzten Leistungsänderungen abgefangen.
- ✨ **Verbesserung:** Verbrauchsprognose und Wetterbewertung liefern stündlich aktualisierte Ladeziele.

### ♨️ Wärmepumpe und Wärme

- ⚙️ **Regelung:** PV-Überschuss und zulässige Speicherleistung werden bei der Freigabe von Wärmepumpe und Heizstab gemeinsam berücksichtigt.
- 🐛 **Fehlerbehebung:** Ein frisches Null-Watt-Leistungsbudget wird als echtes Stoppsignal behandelt.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Ladekurve, Ist-SoC und Prognose werden gemeinsam dargestellt; Wallbox- und Wärmeeinstellungen sind verständlicher gegliedert.

## [4.6.9] – 2026-04-28

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** EP-Reserve PV-Überschuss: Batterie lud nur 300W statt voller Kapazität.



### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Ladeleistung flackert 2000W↔3000W bei Speicherladung (Über-Kurve-Bremse).
- 🐛 **Fehlerbehebung:** Automatik-Modus: Speichersteuerung verursacht Leistungsvorgabe Konflikt.
- ✨ **Verbesserung:** Minimales Ladelimit 300W durchgängig.

## [4.6.8] – 2026-04-28

### ☀️ PV, Prognose und Energiemanagement

- 🔎 **Diagnose:** Ursache (Timing-Bug).
- ✨ **Verbesserung:** Betroffene Anlagen.

## [4.6.7] – 2026-04-28

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Speicherregelung - SURVIVAL-Zustand sperrte Laden auch bei PV-Überschuss.
- ✨ **Verbesserung:** Betroffene Anlagen.
- 🐛 **Fehlerbehebung:** Installations- und Aktualisierungsablauf - Messwertfilter fehlte in file definitions.

## [4.6.6] – 2026-04-28

### 🔋 Storage Manager

- ✨ **Verbesserung:** Speicherregelung — Falsche RSCP-Moduswahl „Weit/Über Kurve".

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** WR-Speicherreserve-Check (NEU).
- ✨ **Verbesserung:** Netz-Schutz für Speicherladung-Limitierung.
- 🐛 **Fehlerbehebung:** Leistungsbegrenzung — 300W Minimum für Vorgabe der maximalen Ladeleistung.

## [4.6.5] – 2026-04-27

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Die maximale Entladeleistung lässt sich wieder zuverlässig speichern; ein verborgenes doppeltes Eingabefeld überschreibt den Nutzerwert nicht mehr.
- ✨ **Verbesserung:** Speicher Automatik Entladung threshold (%, Standard: 20).
- 🐛 **Fehlerbehebung:** Speicherregelung: Vorgabe der maximalen Ladeleistung wurde für kleine Werte von der Firmware ignoriert.
- ✨ **Verbesserung:** Speicherregelung: Morgen SoC Ladekurve startete beim aktuellen SoC (82%) statt bei morgendliches Speicherziel (25%).
- 🔄 **Migration/Kompatibilität:** Speicherregelung — Morgen SoC Ladekurve Deckel, today Plan Zeitfenster Rückfall.
- 🐛 **Fehlerbehebung:** Speicherregelung: Discharge-manuelle Vorgabe wurde bei jedem PV > 0W abgebrochen.
- ✨ **Verbesserung:** Speicherregelung: Speichersteuerung im PV-Normalbetrieb eingefroren die Batterie.
- ✨ **Verbesserung:** Wann zuletzt korrekt.

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Wallbox-Anbindung - Modus 9 lud nur mit PV-Leistung (4kW statt 11kW).
- ✨ **Verbesserung:** Batterieschutz bei Wallbox-Mindest-SoC.
- 🐛 **Fehlerbehebung:** Max-Schaltflächen (Sofortladen direkt angebunden) setzte falschen Modus.
- ✨ **Verbesserung:** Wallbox-Betriebsdaten als verbindliche Dokumentation.
- ✨ **Verbesserung:** Wallbox Modus params Kommentare.
- ✨ **Verbesserung:** Dropdown-Abschnitte klar beschriftet.
- 🐛 **Fehlerbehebung:** Safety-Watcher drosselte "Sofortladen" nach 45s auf 6A.
- ✨ **Verbesserung:** E3DC Direkt angebundene Wallbox: Ladefenster schlagen fehl (physischer Abbruch).

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Energiemanagement - erweiterte Speicherplanung setzte Wallboxmodus 10 (Netz erlaubt).
- 🐛 **Fehlerbehebung:** Speicherregelung - EP-Reserve sperrte auch Laden (EMS-Ruhezustand-Fehler).
- 🧱 **Stabilität:** Speichern-Schaltflächen in aufklappbaren Bereichen funktionieren nun auch unter iOS Safari zuverlässig.
- ✨ **Verbesserung:** Speicherregelung - "Über Kurve" vernichtete PV-Energie am MPPT.
- ⚙️ **Regelung:** E3DC-Automatik + berechneter Ladebedarf in Watt E3DC nimmt berechneter Ladebedarf in Watt als Basis-Sollwert aus PV.
- ✨ **Verbesserung:** Zusätzlich absorbiert E3DC automatisch den PV-Überschuss über Haus+Netz-Limit.
- 🛡️ **Sicherheit:** Eine bewusst gestartete Speicherentladung wird nur bei bestätigter E3DC-Abregelung beendet; ein bloßer Hinweis auf hohe PV-Auslastung erzeugt lediglich eine Warnung.
- ✨ **Verbesserung:** PV minus Haus in Watt als korrektes Gesamt-Leistungsbudget.
- ✨ **Verbesserung:** Speicher Automatik Entladung PV Schutz in Watt (Standard: 500W).
- ✨ **Verbesserung:** Geplanter Eco-Dump (aktiv Speicherplatzschaffen in Watt aus Speicherplan).
- 🐛 **Fehlerbehebung:** Speicherregelung: Speicherladung ersetzt E3DC-Automatik + Leistungsbegrenzung bei Über-Kurve.
- 🐛 **Fehlerbehebung:** Speicherregelung: Wolken-Erkennung bei Über-Kurve.
- ✨ **Verbesserung:** Wärmepumpendaten (geschrieben von Wärmepumpenanbindung) wurde nur für Wärmepumpentyp 2 gelesen, nie für Wärmepumpentyp 3.
- 🔎 **Diagnose:** Der Wärmepumpendaten-Überschreibe-Block lief auch für Wärmepumpentyp 3 und hat den bereits korrekt gesetzten Wert auf 0W zurückgesetzt (erkennbar an "Quelle: Wärmepumpendaten" in der Diagnose-Seite trotz Wärmepumpentyp 3)..
- 🐛 **Fehlerbehebung:** Speicherregelung: noon Ziel SoC wird nach dem ersten Tageslauf eingefroren.
- 🐛 **Fehlerbehebung:** Speicherregelung: Post-Dump-Anker verhindert aggressives Nachladen.
- ✨ **Verbesserung:** Speicherplan: noon Ziel SoC wird im Plan exportiert.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** ELWA: bis zum nächsten internen 60s-Zeitüberschreitung.
- ✨ **Verbesserung:** Generisch/Shelly: theoretisch unbegrenzt Korrektur: Bei Automatik Modus inaktiv wird jetzt sofort 0W geschrieben (Heizstab-Modbus) und der Shelly explizit auf AUS gesetzt.



### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Hidden-Input name="save all" als Rückfall.
- 🐛 **Fehlerbehebung:** Speicherregelung: today Plan Zeitfenster Rückfall (ohne zeitlicher Sollverlauf) nutzte simulierte SOC-Werte als Zielkurve.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Grundlast-Filter für Shelly Pro 3 em (Unterverteilung).
- ✨ **Verbesserung:** Die direkte Shelly-Abfrage verwendet die für Shelly Pro 3EM konfigurierte Geräteadresse.
- ✨ **Verbesserung:** Daten fließen automatisch in Echtzeitdaten und ML-Lernprozess ein.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Weboberfläche - Docker Hot-Start via pkill + nohup.

## [4.4.6] – 2026-04-26

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Speicherregelung: vorgelagerte Entladung verhindert PV-Abregelung bei großen Anlagen.
- ✨ **Verbesserung:** Neuer Ansatz — Hardware-Realitäts-Simulation.
- ✨ **Verbesserung:** HW-Simulation: Simuliert was die E3DC-Firmware wirklich tut — lädt ungekürzt bis SoC 100% (kein Ziel-SoC-Obergrenze), mit konservativem Mindest-Eigenverbrauch 300W statt ML-Schätzung.
- ⚙️ **Regelung:** Vorgelagerte Entladung Ramp: Plant automatisch Entladung (Zeitfenster zwischen jetzt und Speicher full Zeitpunkt). Progressives Leistungsprofil: Früh morgens maximale Entladeleistung (bis 4500W), linear abnehmend auf 1500W nahe dem PV-Peak.
- ✨ **Verbesserung:** Konfigurierbarer Min-SoC: ökonomisch Speicherplatzschaffen minimal SoC (Standard 10%) schützt die Batterie vor Tiefentladung.
- 🐛 **Fehlerbehebung:** Speicherregelung: Kurvenstart nach Eco-Dump auf Post-Dump-SoC gesetzt.
- ✨ **Verbesserung:** Root-Cause (zweistufig).
- ✨ **Verbesserung:** Can reach Ziel = (maximal SoC today >= target 0.95) prüfte das Ergebnis der gedrosselten Simulation statt die physikalische Machbarkeit.
- ✨ **Verbesserung:** Minimal Ladung in Watt: Garantiert dass required in Wattstunden in den verfügbaren Zeitfenster physikalisch erreichbar ist (dynamisch nachgeführt).

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Spalte 1 (links, flex-grow).
- ✨ **Verbesserung:** Spalte 3 (rechts).

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Speicherregelung: Eco-Dump hat Vorrang vor Kurven-Logik.
- 🐛 **Fehlerbehebung:** Speicherregelung: Hysterese-Zone sperrt nie die Entladung.
- ✨ **Verbesserung:** Prognose- und Preislogik: Phase A — Horizont-abhängige Modellgewichtung (IEA Task 16 Standard).
- ✨ **Verbesserung:** Kurzfristige Prognosen gewichten aktuelle Wettermodelle stärker als längerfristige Vorhersagen.
- ✨ **Verbesserung:** 24–48h (Mittelfrist): Gleitender Übergang M1↔M2.
- ✨ **Verbesserung:** Prognose- und Preislogik: Phase B — Wetterklassen-Gewichtung (basiert auf M2-Strahlungsdaten).
- ✨ **Verbesserung:** Klar (>300 W/m²): M1 +25% Bonus — Dachgeometrie (Neigung/Azimuth) zahlt sich bei klarem Himmel aus.
- ✨ **Verbesserung:** Mischbewölkt (80–300 W/m²): neutral.
- ✨ **Verbesserung:** Bedeckt/Nebel (<80 W/m²): M2 +30% Bonus — NWP-Diffusstrahlung-Modell ist hier überlegen.
- ✨ **Verbesserung:** Prognose- und Preislogik: Effektive Gewichte im Systemprotokoll.
- 🐛 **Fehlerbehebung:** Speicherregelung: can reach Ziel falsch negativ bei großem PV-Überschuss (>50 kWh).
- 🐛 **Fehlerbehebung:** Prognose- und Preislogik: Ensemble-Gewichtung verlor 40% des Ertrags wenn Solcast (M3) nicht konfiguriert.
- 🐛 **Fehlerbehebung:** Prognose- und Preislogik: Selbstlernender Weight-Updater war seit Verlauf-Buffer-Einführung blind (pred in Kilowattstunden 0.000).
- ✨ **Verbesserung:** Prognose- und Preislogik: Selbstlernendes EWMA-Korrekturfaktor-System (IEA Task 16 Standard).
- ✨ **Verbesserung:** Clearsky-Klassifizierung.
- 🔎 **Diagnose:** Prognose- und Preisdaten migriert auf Version 2 mit neuem Schema: daily Systemprotokoll (90-Tage-Protokoll pro Tag mit actual kwhforecast in Kilowattstunden, Korrekturfaktor rawclearsky class, quarter), seasonal Korrekturfaktor (Q1–Q4 EWMA-Faktoren).
- 🐛 **Fehlerbehebung:** Prognose- und Preislogik: Doppelter Berechnung-Aufruf entfernt.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Eine kurze, sauber abbrechbare Anlaufverzögerung verhindert Zugriffe, bevor die benötigten Dienste bereit sind.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Weboberfläche: Frequenz-Labels im Netzgesundheits-Dialog waren falsch ausgerichtet.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Installations- und Aktualisierungsablauf.

## [4.4.1] – 2026-04-25

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Beim Erreichen des Ziel-SoC wird eine zulässige Ladegrenze statt einer unbeabsichtigten Null-Watt-Vorgabe verwendet.
- 🐛 **Fehlerbehebung:** Die Ladekurve beginnt nicht mehr unterhalb des konfigurierten morgendlichen Mindest-SoC.
- 🐛 **Fehlerbehebung:** Netzbezug wird auch nahe der Sollkurve korrekt ausgeglichen.

### 🔌 Wallbox Manager

- 🛡️ **Sicherheit:** Eine aktive Wallboxladung schützt die Hausbatterie vor unbeabsichtigter Entladung.
- 🧱 **Stabilität:** Physikbasierte Überschussregelung und Hysteresen reduzieren unnötige Schaltvorgänge.
- ✨ **Verbesserung:** Die Grundlagen für bidirektionale Wallboxen wurden in der Bedienung und Regelarchitektur berücksichtigt, ohne eine allgemeine Freigabe vorzutäuschen.

### ☀️ PV, Prognose und Energiemanagement

- ⚙️ **Regelung:** Im normalen PV-Betrieb begrenzt das System die Ladeleistung, während das E3DC die Entladung für Hausverbraucher weiterhin autonom regelt.
- 🛡️ **Sicherheit:** Aktive Speicherladung aus dem Netz bleibt im PV-Betrieb gesperrt; preisgesteuerte Ausnahmen benötigen eine ausdrückliche Freigabe.
- 🐛 **Fehlerbehebung:** Die Lernfunktion berücksichtigt wieder kurze reale Lastspitzen und skaliert Tagesziele mit der nutzbaren Speicherkapazität.

### ♨️ Wärmepumpe und Wärme

- ⚙️ **Regelung:** Das gemeinsame Leistungsbudget für Wallbox und Wärmepumpe berücksichtigt die vom Batteriesystem aktuell erlaubte Ladeleistung.

### 🖥️ Weboberfläche

- 🐛 **Fehlerbehebung:** Der Forum-Link führt wieder zum aktuellen Diskussionsstand.
- 🐛 **Fehlerbehebung:** Eine Warnung des Systemwächters verschwindet nach nachweislicher Erholung des Speicherdienstes.

### 📦 Distribution und Kompatibilität

- 🧱 **Stabilität:** Docker-Aktualisierung und Startreihenfolge wurden korrigiert, damit Echtzeitwerte vor den darauf aufbauenden Diensten bereitstehen.

## [4.1.0] – 2026-04-23

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Sonnenmodus als Basis (Gerätefreigabe[0]=1).
- ✨ **Verbesserung:** Delta ∈ [-band dn ...
- 🧱 **Stabilität:** 6 Modi mit klaren Hysterese-Bändern.
- ✨ **Verbesserung:** 6A Grundlast nur aktiv wenn can reach Ziel aktiv (Speicher Plan Prognose).
- ⚙️ **Regelung:** Schont den Schütz: E3DC stoppt bei 6A-Deckel autonom, kein aktuelle Regelung Umschaltbefehle.
- ✨ **Verbesserung:** Gradueller Moduswechsel.
- ✨ **Verbesserung:** Phasenerkennung automatisch.
- ✨ **Verbesserung:** Ökobewertung konfigurierbar (ökonomische Netzbewertung, ökonomische PV-Bewertung).
- ⚙️ **Regelung:** Haus-Priorität (Wallbox-Mindest-SoC).

## [4.0.28] – 2026-04-23

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Die Netzbewertung verwendet wieder den unveränderten Messwert; eine längere Mindesthaltezeit begrenzt erneute Leistungsänderungen nach dem Anlaufen.

## [4.0.27] – 2026-04-23

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Die Ladeleistung steigt langsamer an, sodass das E3DC-Energiemanagement zwischen zwei Erhöhungen ausreichend Zeit zum Einregeln erhält.

## [4.0.26] – 2026-04-23

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Nach einer Beruhigungsphase wird die Ladeleistung nur begrenzt angehoben und startet abhängig vom vorherigen Zustand konservativ.

## [4.0.25] – 2026-04-23

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Die Wallboxregelung trennt die eigene Ladeleistung von der Netzbewertung und erhöht den Strom langsamer, damit kein selbstverstärkender Regelkreis entsteht.

## [4.0.24] – 2026-04-23

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Eine Anlaufphase, eine feste Ruhezeit und die Erkennung schneller Stopps geben dem E3DC-Energiemanagement Zeit zum Einpendeln und verringern Takten.

## [4.0.23] – 2026-04-23

### 🔌 Wallbox Manager

- 🧱 **Stabilität:** Ladevorgänge beginnen kontrolliert mit dem Mindeststrom, während geglättete Speicherwerte und ein klar begrenzter Tagesverlauf unnötige Wechsel reduzieren.

## [4.0.22] – 2026-04-23

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Die Heizstabregelung liest die aktuelle Konfiguration und kann ältere Einstellungen weiterhin übernehmen; der zugehörige Dienst wird bei der Installation aktiviert und gestartet.

## [4.0.21] – 2026-04-23

### 🔋 Storage Manager

- ⚙️ **Regelung:** Ein zusätzliches Speicherziel für die Mittagszeit ermöglicht eine zweiteilige Ladekurve und hält am Nachmittag gezielt Kapazität für PV-Energie frei.

## [4.0.20] – 2026-04-23

### 🔋 Storage Manager

- ✨ **Verbesserung:** SoC-Kurve im Weboberfläche fehlt komplett wenn ML-Prognosedaten nicht vorhanden (Speicherregelung).

## [4.0.19] – 2026-04-23

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Fehlt im Speicherplan die freie Leistung für steuerbare Verbraucher, verwendet die Wallboxregelung einen sicheren Zahlenwert statt eines leeren Zustands; Ladevorgänge können dadurch wieder starten.

## [4.0.18] – 2026-04-23

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Die Ruhephase der Wallbox beendet sich nicht mehr selbst; wiederkehrendes Ein- und Ausschalten wird verhindert.

## [4.0.17] – 2026-04-23

### 🔋 Storage Manager

- 🔎 **Diagnose:** Diagnostik car inaktiv im Systemprotokoll erklärt: Entsteht beim Moduswechsel wenn RSCP-Status nach Übernahme der Laderegelung noch nicht synchron ist.

## [4.0.16] – 2026-04-23

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Dokumentiert in Wallbox-Betriebsdaten.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Nach der Übergabe an die E3DC-Automatik bleibt der im Portal gewählte Wallboxstrom erhalten und wird nicht auf 6 A zurückgesetzt.

## [4.0.15] – 2026-04-23

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Wallbox-Prioritätsstufen Modus 4-9 jetzt linear & konsistent (Speicherregelung, Wallbox-Anbindung).
- ✨ **Verbesserung:** Wallbox-Anbindung.

## [4.0.14] – 2026-04-23

### ☀️ PV, Prognose und Energiemanagement

- 📊 **Anzeige/Auswertung:** Soll-Kurve (blau) im Ladekurven-Diagramm immer leer (Speicherregelung).
- ✨ **Verbesserung:** Fehlende Meta-Felder im Speicherplan.

## [4.0.13] – 2026-04-23

### 🔌 Wallbox Manager

- ⚙️ **Regelung:** Batterie lädt trotz Speicherladung-Befehl nicht wenn Wallbox-Priorität aktiv (Speicherregelung).

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Alle Einstellungen der PV-Mindestladung sind in Konfigurationsoberfläche und Bereinigung vollständig registriert und gehen bei Aktualisierungen nicht verloren.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Ladekurven-Kachel klickbar mit Weboberfläche Dialog: Zeigt Soll-Kurve (blau gestrichelt), IST-SoC aus Echtzeit-Verlauf (grün) und PV-Prognose (orange, sekundäre Achse) mit "Jetzt"-Linie.

## [4.0.12] – 2026-04-23

### 🔋 Storage Manager

- 🧱 **Stabilität:** Hysterese war symmetrisch ±3% — Batterie lädt trotz starkem PV-Überschuss nicht (Speicherregelung).

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** PV-Überschuss-Untergrenze jetzt standardmäßig aktiv (Speicherregelung).

## [4.0.11] – 2026-04-23

### 🔋 Storage Manager

- ✨ **Verbesserung:** Ladekurve bleibt nach Neustart starr auf aktuellem SoC eingefroren (Speicherregelung).

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** PV-Überschuss-Untergrenze bei „Kurve getroffen" (Speicherregelung).

## [4.0.10] – 2026-04-23

### 🔋 Storage Manager

- ✨ **Verbesserung:** RSCP Echtzeitdaten Stabilität.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Wallbox "Brain-Begrenzung" (Wolken-Glätter).

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Leere numerische Konfigurationsfelder führen nicht mehr zu wiederkehrenden Neustarts der Wallboxregelung.
- 🧱 **Stabilität:** Speicherregelung (Inselnetz-Flattern).
- 📊 **Anzeige/Auswertung:** Web-Oberfläche Konfigurationsseite.
- ✨ **Verbesserung:** Dynamische Konfigurationsbereinigung.
- ✨ **Verbesserung:** Speicherplanung (V4 Crash Korrektur).
- ✨ **Verbesserung:** Systempakete & Debian Trixie.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** EPEX „Keine Zeitfenster" nach Dienst-Neustart.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** V4 Update Berechtigungen.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Modbus Abhängigkeiten.

## [4.0.5] – 2026-04-22

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Ein Syntaxfehler in den Regeln für administrative Installationsaufgaben wurde behoben.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Webportal-Installation.
- 🐛 **Fehlerbehebung:** Installationsassistent-Crash behoben.

## [4.0.4] – 2026-04-22

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Release & Docker-Build.

## [4.0.3] – 2026-04-22

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Speicherregelung (Ladelogik 0W-Limit).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche "Dienste Neustarten" Schaltflächen.

### 📦 Distribution und Kompatibilität

- 🛡️ **Sicherheit:** Watchdog (Pi Schutz) Docker-Bug behoben.
- ✨ **Verbesserung:** Robustere Port-Konfiguration.

## [4.0.1] – 2026-04-21

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Benötigte Hintergrunddienste werden bei der Einrichtung automatisch aktiviert.
- 🐛 **Fehlerbehebung:** Die Regeln für administrative Installationsaufgaben wurden korrigiert.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Rsync für Web-Oberfläche.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Installationsassistent Git Phantom-Bug.

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** V3 zu V4 Konfigurations-Migration.

## [3.9.6.2] – 2026-04-18

### 🔌 Wallbox Manager

- ⚙️ **Regelung:** Direkt angebunden openWB Steuerung (Wallboxregelung).

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** V4 Autonomie (kWh-Retter).
- 📊 **Anzeige/Auswertung:** Statistik Hangover.

## [3.9.6.1] – 2026-04-17

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** KI-gestützte Wallbox-Logik & V4-Speichermanagement.
- 📊 **Anzeige/Auswertung:** Oberfläche/Bedienung Fehlerbehebung.
- ✨ **Verbesserung:** Architektur Fehlerbehebung.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Logik Fehlerbehebung (Ladeplanung).

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Direktvermarktung & Spotmarkt-Integration.

## [3.9.6] – 2026-04-17

### 🔋 Storage Manager

- ✨ **Verbesserung:** Fundamentale Designkorrektur Wallbox-Mindest-SoC vs. dynamischer Mindest-SoC.
- ✨ **Verbesserung:** Wallbox Mindest So c hartes absolutes Untergrenze (nur noch für Modus 10 „Sofort immer" wirksam).
- ✨ **Verbesserung:** Wallbox-Speicherziel (Konfiguration, Standard 90%) = Abend-Ziel kurz vor Sonnenuntergang.
- ✨ **Verbesserung:** Dynamischer Mindest So c laufend berechneter Schutzwall basierend auf PV-Prognose: Wie viel muss die Batterie JETZT mindestens haben, damit das 90%-Ziel abends noch erreichbar ist?
- ✨ **Verbesserung:** Prognose-Integration.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Bidirektionale Wallboxen (V2G / V2H).
- ✨ **Verbesserung:** Kaskaden-Timer für PV-Leistungsanhebung (Trägheitssimulation).
- ✨ **Verbesserung:** Wechselrichter AC-Limit (erzwungene DC-Ladung).
- 🧱 **Stabilität:** Wolken-Hysterese (Tick-Tack Puffer).
- 🛡️ **Sicherheit:** Sonnenmodus Stop-Schutz (22kW-Flash Korrektur).
- 🛡️ **Sicherheit:** 6A Selbstlern-Schutz (Wallbox minimal Leistung meas).
- 📊 **Anzeige/Auswertung:** RSCP-0W Messwertsprünge Filter (Anzeige-Flackern).

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Eigenständiger Speicherplanung (V4).
- ✨ **Verbesserung:** ML-Ausbau & Selbstlernende Prognose.
- ✨ **Verbesserung:** Erweiterter Eco-Bewertung – Netzbewusstes Laden & Entladen.
- ✨ **Verbesserung:** Systemautonomie & Resilienz (Inselnetz).
- ✨ **Verbesserung:** Dynamische Lastverschiebung (Haushaltsgeräte).
- ✨ **Verbesserung:** DC/DC-Wandler am DC-Bus (Topologie-Korrektur).
- ✨ **Verbesserung:** Ext PV korrekt von erzwungene DC-Ladung getrennt.
- ✨ **Verbesserung:** Systemprotokoll-Verbesserung.
- ✨ **Verbesserung:** Zeitfenster-genaue Temperaturprognose.
- ✨ **Verbesserung:** Temperaturquelle gehärtet.
- ✨ **Verbesserung:** Prognose- und Preislogik.
- ✨ **Verbesserung:** Plausibilitätsprüfung des Hausverbrauchs bei der Tagesarchivierung.
- 🔎 **Diagnose:** Ein Korrekturwerkzeug bereinigt fehlerhafte historische Energiewerte nachvollziehbar.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Systemprotokoll-Ebene des Safety-Checks korrigiert.
- ✨ **Verbesserung:** Zirkulations-Systemprotokoll.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Direktvermarktung & Spotmarkt-Integration.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Externer Generator in Langzeitstatistik.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Autarkie-Rückfall.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Smart-Home Evolution (Matter & Push).

### 📚 Dokumentation

- ✨ **Verbesserung:** Wallbox-Betriebsdaten überarbeitet.
- ✨ **Verbesserung:** E3DC-Classic als eigenständiges Repo.

## [3.9.5.1] – 2026-04-17

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Netzbezug / Netzeinspeisung Energie-Tags vertauscht.
- ✨ **Verbesserung:** Neues Feature: wurzelzähler invertiert (Konfiguration).

## [3.9.5] – 2026-04-16

### 🔋 Storage Manager

- ✨ **Verbesserung:** Erklärung der Zell-Grenzwerte.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Entkopplung der Wallbox-Ladeplanung vom Speicher.
- ✨ **Verbesserung:** Online-Dienst-Integrations-Indikator.
- ✨ **Verbesserung:** Leere "0W" Ghost-Readings.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Problem "Mehrere SHI Schreibquellen" (Error 816) behoben.
- ✨ **Verbesserung:** Rückkanal-Validierung.

## [3.9.4] – 2026-04-15

### 🔋 Storage Manager

- 🐛 **Fehlerbehebung:** Die RSCP-Anmeldung verarbeitet Kennwortangaben wieder zuverlässig.
- ✨ **Verbesserung:** Echtzeitdaten Integration.
- ✨ **Verbesserung:** Tagesertrag Historie.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Prognose- und Preislogik — Ladeplan-Erzeugung mit Battery-Care AI, Ladeplanstatus.
- ✨ **Verbesserung:** Regelungslogik — Leistungsverteilung Leistungsverteilung.
- ✨ **Verbesserung:** Keine Verhaltensänderung.
- ✨ **Verbesserung:** Echter originaler Messzeitstempel aus openWB MQTT-Betriebsdaten, kein aktuelle Zeit.
- ✨ **Verbesserung:** Neuer abort Laden Verarbeitung (sanft).
- ⚙️ **Regelung:** Abort all Laden bleibt als NOT-AUS (physische Sperre, Wallbox 1 locked 1, Regelung-Neustart).
- 📊 **Anzeige/Auswertung:** Oberfläche neu gestaltet.
- 📊 **Anzeige/Auswertung:** Beschreibungstext erklärt den Unterschied der beiden Aktionen direkt in der Oberfläche.
- ✨ **Verbesserung:** Umlaut-Korrektur in Wallbox-Anbindung.
- ✨ **Verbesserung:** PV-Modussteuerung in openWB-Anbindung.
- 🐛 **Fehlerbehebung:** Batterie-Ruhezustand-Bug behoben (Netz-Zwangsladen unterdrückt).
- ✨ **Verbesserung:** Systemprotokoll-Transparenz.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Zwei-Phasen Ladestrategie.
- ✨ **Verbesserung:** Phase 1 (Bulk, ~85%).
- ✨ **Verbesserung:** Phase 2 (Pre-Conditioning, ~15%).
- ✨ **Verbesserung:** Just-In-Time Bewertung.
- ✨ **Verbesserung:** 15-Minuten Raster.
- 🔄 **Migration/Kompatibilität:** SoC-Rückfall-Kette.
- 🐛 **Fehlerbehebung:** SoC-Warnung Spam behoben.
- 📊 **Anzeige/Auswertung:** Web-Oberfläche "Verbindungsfehler" bei Vitaldaten behoben.
- 🐛 **Fehlerbehebung:** Falscher Hausverbrauch/Netzbezug behoben.
- ⚙️ **Regelung:** E3DC weather-Regelung Crash nach erstem Zyklus behoben.



### 📦 Distribution und Kompatibilität

- ⚙️ **Regelung:** Docker Installations- und Aktualisierungsablauf — Weather-Regelung lief nie.

## [3.9.3] – 2026-04-14

### 🔌 Wallbox Manager

- 🔎 **Diagnose:** Protokoll-Refactoring Wallbox-Anbindung.
- ✨ **Verbesserung:** 2-Phasen Sofortladen.
- ✨ **Verbesserung:** Echtzeitdaten Verarbeitung.
- ✨ **Verbesserung:** Befehl-Proxy Wallbox-Bedienung.
- 🔎 **Diagnose:** openWB Echtzeit-Status Karte.
- ✨ **Verbesserung:** Vollständiger heller Modus.
- ✨ **Verbesserung:** Quick-Control Schaltflächen.
- ✨ **Verbesserung:** Statusanzeige-Blinken Korrektur.
- ✨ **Verbesserung:** Sofortiger Erst-Fetch.
- ✨ **Verbesserung:** Phase-Switching Statusanzeige.
- 🔄 **Migration/Kompatibilität:** SoC-Rückfall-Kette.
- ✨ **Verbesserung:** 15-Min-Granularität.
- 🔎 **Diagnose:** Energieplanung Status.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche obsolet.

## [3.9.2] – 2026-04-13

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Eigene Fahrzeug-Vorlagen (Offline / Gast-Fahrzeuge).
- ✨ **Verbesserung:** KI-Hausverbrauch Wallbox-Filter (ML-Prognose).

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** V4 Speicherplanung (Speicherplanung).
- ✨ **Verbesserung:** V4 PV-Prognose Ensemble Korrektur (48h/72h Interpolation).
- ✨ **Verbesserung:** Korrektur der PV-Prognose (Summierung).
- ✨ **Verbesserung:** Systemprotokoll-Spam Wallboxregelung.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Vollständige Installationsassistent-Integration.

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Docker V4 Kompatibilität.

## [3.9.1] – 2026-04-12

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** 15-Minuten SMARD Intraday-Preise.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Mobilansicht Kopfzeile-Navigation.
- ✨ **Verbesserung:** Netzbezug Layout-Stabilität.
- ✨ **Verbesserung:** Spotmarkt Börsenstrompreis Flatline-Korrektur.

### 🛠️ Installation und Update

- 📊 **Anzeige/Auswertung:** Oberfläche-Rückfall bei Dienst-Neustart.

## [3.9.0] – 2026-04-12

### 🔋 Storage Manager

- ✨ **Verbesserung:** Historische PV-Erträge werden mit dem vom E3DC erwarteten Zeitformat abgefragt und aus der verlässlichen Gleichstrom-Erzeugungsmessung gebildet.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Wallbox Datenbank-Repair.
- ✨ **Verbesserung:** Absolute Zähler für Tages-Schritte.
- ✨ **Verbesserung:** Der Systemwächter arbeitet stabiler.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Gehirn als Single-Source-of-Truth.
- ✨ **Verbesserung:** Lückenlose SMARD-Daten.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Hybrid-Diagramm Preisschichten.
- ✨ **Verbesserung:** IOS Layout-Korrekturen.
- ✨ **Verbesserung:** Preis-Ticket Korrektur.
- ✨ **Verbesserung:** Speichern-Schaltflächen Überlappung.
- ✨ **Verbesserung:** Mobilansicht-Navbar Color-Coding.

## [3.8.9.2] – 2026-04-11

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** RSCP Auto-Unlock (Release-Kommando).
- ✨ **Verbesserung:** PV-Überschuss Zwangssperren-Ausnahme.
- ✨ **Verbesserung:** Smarter Automatikmodus (Netz).
- 🧱 **Stabilität:** Batterie Virtual-Kickstart & Hysterese.
- 🐛 **Fehlerbehebung:** Neustart und Rechteverwaltung der Hintergrunddienste wurden korrigiert.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Zirkulations-Bugfix.

## [3.8.9.1] – 2026-04-10

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Echtzeit-Controls für Beide Wallboxen.
- ✨ **Verbesserung:** DYNAMISCHES UMBENENNEN.
- ✨ **Verbesserung:** Intelligente Sichtbarkeit.
- 🛡️ **Sicherheit:** Physische Wallboxsperre: Eine über die Weboberfläche gesperrte Wallbox wird mit dem offiziellen E3DC-Stoppbefehl abgeschaltet; die Schütze öffnen hörbar.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Wolken-Glätter (Min+PV).

## [3.8.9] – 2026-04-10

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Rechtekorrekturen zeigen nur tatsächlich ausgeführte Änderungen und können einen erforderlichen Neustart kontrolliert auslösen.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Konfigurationsseite, Speicherstatus, Hinweistexte und Mobilansicht Wallbox-Schieberegler wurden übersichtlicher gestaltet.

## [3.8.8.12.6] – 2026-04-09

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Installationsassistent Deadlock.
- ✨ **Verbesserung:** Direkt angebundene Wallbox Statusanzeige.

## [3.8.8.12.5] – 2026-04-09

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** Die MQTT-Abfrage von Wallboxdaten ist mit aktuellen Mosquitto-Versionen kompatibel; ein Verbindungsabbruch blockiert die Hauptregelung nicht mehr.

## [3.8.8.12.4] – 2026-04-09

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Batterie-Entladestop.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Konfigurationsseite Optimierung.
- ✨ **Verbesserung:** Empty-Field Handling.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Docker-Dienst Detection.

## [3.8.8.12.3] – 2026-04-09

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Hausverbrauch-Korrektur.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** MQTT Hub Multi-Broker SoC.

## [3.8.8.12.2] – 2026-04-09

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** openWB 2.0 MQTT-Kanal-Automatik.
- ✨ **Verbesserung:** Dummy-Wallbox Visibilität.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Persistenz-Korrektur (Weboberfläche Abgleich).
- ✨ **Verbesserung:** Wallbox Amperage Float-Korrektur.
- ✨ **Verbesserung:** Bare-Metal Schreibrechte.

## [3.8.8.12.1] – 2026-04-09

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** openWB / MQTT direkt angebunden Unterstützung.
- 📊 **Anzeige/Auswertung:** Web-Oberfläche Konfiguration.

## [3.8.8.12] – 2026-04-09

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Dual-Charger Unterstützung.
- ✨ **Verbesserung:** Echtzeit-Phasenerkennung.
- 📊 **Anzeige/Auswertung:** Echtzeit Oberfläche Telemetrie.
- ✨ **Verbesserung:** Betriebssicherheit.

## [3.8.8.11] – 2026-04-09

### 🔋 Storage Manager

- ✨ **Verbesserung:** Historischer historische Energiemessung Zähler (Gesamt gerettet).

### ♨️ Wärmepumpe und Wärme

- ⚙️ **Regelung:** Warmwasser Sollwert Korrektur.
- ⚙️ **Regelung:** iDM Vorlauf-Regelung für Notabbruch.
- ✨ **Verbesserung:** Erweiterte Speicherplanung vs. Sperrzeiten.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Wärmepumpen Layout-Vereinheitlichung.
- 📊 **Anzeige/Auswertung:** iDM Modbus-Werte & Oberfläche.
- ✨ **Verbesserung:** Außentemperatur Main-Weboberfläche.

## [3.8.8.10.6] – 2026-04-08

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Modbus Kollisionsverbot (iDM & Energiemanagement).

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Historische Energiemessung Rückfall-Sicherung.

## [3.8.8.10.5] – 2026-04-08

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Exakte Tageszähler (Anti-Drift).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** IOS PWA Monatswahl.

## [3.8.8.10.4] – 2026-04-08

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** BOM-Fehler bei E3DC-Abfrage behoben.
- 🐛 **Fehlerbehebung:** Permission Error auf manuell Leistungsanhebung Statusangaben behoben.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Einstellungen werden im laufenden manuellen Leistungsanhebung sofort übernommen.
- ✨ **Verbesserung:** WW-Sperrzeit-Ausnahme (experimentell).
- ⚙️ **Regelung:** Wärmepumpe data an alle WW-aktivierenden Leistungsanhebung-Steuerung-Aufrufe übergeben.
- 🔎 **Diagnose:** iDM Externe Anforderungen sichtbar.
- 🔎 **Diagnose:** iDM Status-Felder vollständig aus aktuellen Betriebsdaten.
- ✨ **Verbesserung:** Tages-AZ nutzt iDM-eigene kumulative Zähler.
- 📊 **Anzeige/Auswertung:** Optisches Oberfläche-Upgrade (Sensoren).
- ✨ **Verbesserung:** iDM Manueller Leistungsanhebung startet jetzt sofort.

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** ASCII-Kompatibilität für Pi-Terminal.

## [3.8.8.10.2] – 2026-04-07

### 🔋 Storage Manager

- ✨ **Verbesserung:** Batterie-Gradient (Energiefluss).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Symmetrische Zeitachse.
- ✨ **Verbesserung:** Gleichmäßige Datenpunktdichte.
- ✨ **Verbesserung:** Viertelstunden-X-Achse.
- ✨ **Verbesserung:** Mitternachts-Überlauf-Korrektur (48h).
- ✨ **Verbesserung:** Mobilansicht Farbschema-Korrektur.
- ✨ **Verbesserung:** Hilfe-Seite Farbschema-Synchronisation.

## [3.8.8.10.1] – 2026-04-07

### 🔋 Storage Manager

- ✨ **Verbesserung:** Batteriedrift (Zellspannung) RSCP Korrektur.

### ☀️ PV, Prognose und Energiemanagement

- 📊 **Anzeige/Auswertung:** Web-Oberfläche "Geister-Updates" behoben.

## [3.8.8.10] – 2026-04-07

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Systemprotokoll-Spam Eliminierung.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Kühlung für Kältespeicher (Register 1711 & 1010).
- 🧱 **Stabilität:** Umgekehrte Hysterese & Konfigurierbarkeit.
- ✨ **Verbesserung:** Manueller Sommer-Leistungsanhebung.
- 🔄 **Migration/Kompatibilität:** Smart Netz Vollgas (1006 = 2) Update.

## [3.8.8.9] – 2026-04-07

### 🔋 Storage Manager

- 🛡️ **Sicherheit:** Historische Energiemessungen für Peak Shaving bleiben bei Aktualisierungen erhalten.
- 🔎 **Diagnose:** Fehlen einzelne Zelltemperaturen oder Ladezyklen, nutzt die Batterieansicht belastbare Werte des Batterieverbunds.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Prognoseszenarien, dynamische Lastverschiebung und die Auswertung vermiedener Lastspitzen wurden erweitert.
- 🛡️ **Sicherheit:** Inselbetrieb und autonome Rückfallfunktionen bleiben gegenüber Komfortoptimierungen vorrangig.

### ♨️ Wärmepumpe und Wärme

- 🐛 **Fehlerbehebung:** Unterbrochene Modbus-Verbindungen werden erkannt und sauber neu aufgebaut.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Matter- und Push-Anbindungen wurden als optionale Smart-Home-Schnittstellen erweitert.

## [3.8.8.8.2] – 2026-04-06

### 🔋 Storage Manager

- ✨ **Verbesserung:** Verbesserte Triggersicherheit.
- 📊 **Anzeige/Auswertung:** Prozess-Visualisierung (Oberfläche).
- ✨ **Verbesserung:** Automatische Kollisionsvermeidung.
- ✨ **Verbesserung:** iDM Wärmepumpen Integration.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Bessere Fehlermeldung.

## [3.8.8.8] – 2026-04-06

### 🔋 Storage Manager

- ✨ **Verbesserung:** Die Übersicht zeigt die insgesamt vermiedenen Lastspitzen.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Hausverbrauch-Bereinigung.

### ♨️ Wärmepumpe und Wärme

- 📊 **Anzeige/Auswertung:** Modbus Vorgaben-Oberfläche.
- ✨ **Verbesserung:** Vorlauf-Korrektur.
- ✨ **Verbesserung:** Sommer/Winter Indikator.
- ✨ **Verbesserung:** Dynamischer Leistungsanhebung-Change.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Historische Energiemessung.
- 📊 **Anzeige/Auswertung:** Lade-Fahrplan (Regler) Anzeige.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Doppelter Menüpunkt behoben.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Docker: Web-Push (pywebpush) Korrektur.
- ✨ **Verbesserung:** Die Echtzeitverarbeitung erkennt Docker-Installationen zuverlässiger.

## [3.8.8.7] – 2026-04-05

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Menüpunkt 1 wiederhergestellt.
- ✨ **Verbesserung:** RSCP-Diagnosewerkzeug Erstinstallation über Menü.

## [3.8.8.6] – 2026-04-05

### 🔋 Storage Manager

- ✨ **Verbesserung:** Neues Vitals-Weboberfläche ("Batterie-Gesundheit").
- ✨ **Verbesserung:** Zustand of Health (SOH) pro Pack.
- ✨ **Verbesserung:** Zell-Temperatur (Min/Max).
- ✨ **Verbesserung:** Zell-Drift (Spannungs-Spread).
- ✨ **Verbesserung:** Firmware & Software-Version.
- ✨ **Verbesserung:** Automatische Filterung (Geister-Packs).
- ✨ **Verbesserung:** RSCP-Diagnosewerkzeug Automatisch-Installation.
- 🔄 **Migration/Kompatibilität:** E3DC Firmware-Kompatibilität.
- ✨ **Verbesserung:** E3DC Firmware-Bug-Filter.
- ✨ **Verbesserung:** Drittanbieter-Abhängigkeit.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Rechte-Integration.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Mobilansicht Vitals-Ansicht.
- ✨ **Verbesserung:** Kachel-Stabilisierung (Mobilansicht).

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Update-Regelung Integration.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Konfigurierbare Fahrzeugnamen im MQTT-Hub.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Docker-Unterstützung.

## [3.8.8.5] – 2026-04-05

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Finale 3-Schalter-Logik.
- ✨ **Verbesserung:** Lösung des Umbenennungs-Problems.
- ✨ **Verbesserung:** Legalität des Control Nodes.

## [3.8.8.4] – 2026-04-05

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Hardware vs. Software Fail-Safe.
- ✨ **Verbesserung:** Grundlast-Filter (Noise Elimination).

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Echtzeit-Anzeige JIT-Extraktion.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Shelly Pro 3EM Schnittstelle-Unterstützung (Gen2).

## [3.8.8.3] – 2026-04-04

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Der Neustart der Wärmepumpenanbindung aus der Weboberfläche wurde abgesichert.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Laufende Verbindung Lock-Problem gelöst.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Matter Oberfläche-Anzeige.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Modbus TCP Korrektur ("Broken Pipe").
- ✨ **Verbesserung:** M dns Proxy (Avahi).
- ✨ **Verbesserung:** 3 Echtzeit-Schalter.
- ✨ **Verbesserung:** Wallbox: An wenn Fahrzeug lädt (>50W).
- ✨ **Verbesserung:** PV-Produktion: An wenn Solaranlage produziert (>500W).
- ✨ **Verbesserung:** Netz-Einspeisung: An wenn Strom-Überschuss ins Netz fließt (>200W).
- ✨ **Verbesserung:** Automations-Trigger.
- 🧱 **Stabilität:** LAN-Pairing stabil.
- ✨ **Verbesserung:** Dienstverwaltung-Abhängigkeit.
- ✨ **Verbesserung:** Installationsassistent-Prerequisite.
- ✨ **Verbesserung:** Weboberfläche-Integration.

## [3.8.8.2] – 2026-04-03

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Peak-Ersparnis (Kuppe).
- ✨ **Verbesserung:** Dynamisches Netzeinspeise-Limit.
- ✨ **Verbesserung:** Geisterlinien Korrektur.
- ✨ **Verbesserung:** Permanente Aktivierung.
- ✨ **Verbesserung:** Langzeit-Archiv (Langzeitdatenbank).

## [3.8.8.1] – 2026-04-03

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Die erzeugten Systemdienste verwenden eine zeitgemäße Protokollausgabe und vermeiden wiederkehrende Warnungen auf aktuellen Linux-Distributionen.
- 🔎 **Diagnose:** Der Echtzeitstatus bleibt bei parallelen Zugriffen zuverlässig verfügbar.

### ♨️ Wärmepumpe und Wärme

- ⚙️ **Regelung:** Die iDM-Wärmepumpe erhält den verfügbaren PV-Überschuss direkt und stufenlos über Modbus TCP. Begrenzte Aktualisierungsintervalle und ein Überhitzungsschutz verhindern unnötige Stellwertwechsel.
- 🐛 **Fehlerbehebung:** Nicht vorhandene Messgrößen einer Luft/Wasser-Wärmepumpe werden nicht mehr durch künstliche Platzhalterwerte ersetzt; Historie und Anzeige enthalten nur tatsächlich verfügbare Daten.
- 🔎 **Diagnose:** Der an die iDM-Wärmepumpe übertragene PV-Überschuss ist in der Wärmepumpenansicht in Echtzeit sichtbar.
- ✨ **Verbesserung:** Dynamische COP-Farben.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Echtzeit-Diagramm Rückfall.
- 📊 **Anzeige/Auswertung:** Dynamische Diagramm-Auflösung.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Virtual Device Node (Hintergrunddienst).
- ✨ **Verbesserung:** Sicherer Zertifikats-Speicher.
- ✨ **Verbesserung:** Hidden Weboberfläche Pairing-GUI.
- ✨ **Verbesserung:** Erfolgreicher Koppelungs-Durchbruch.

## [3.8.8] – 2026-04-02

### 📈 Direktvermarktung und Strompreise

- ⚙️ **Regelung:** Bei negativen Strompreisen kann eine ausdrücklich freigegebene automatische Ladung starten.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Bedienaktionen und der Plug-and-Charge-Dialog wurden ergänzt.

### 🔗 Schnittstellen und Smart Home

- 🐛 **Fehlerbehebung:** Zeitüberschreitungen bei Shelly-Geräten werden sauber behandelt.

## [3.8.7.13] – 2026-04-02

### 🔋 Storage Manager

- 🛡️ **Sicherheit:** Notstrom & Inselbetrieb-Erkennung.

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Fahrzeugwechsel SoC Interpolation Korrektur.
- ✨ **Verbesserung:** Intelligente Ladeplanung Ladezeit-Berechnung.

### ☀️ PV, Prognose und Energiemanagement

- ⚙️ **Regelung:** Granulare Event-Steuerung.
- ✨ **Verbesserung:** HA-Failover & Boot-Meldungen.
- ✨ **Verbesserung:** Git Berechtigungen (Rechte-Reparatur).
- ✨ **Verbesserung:** Prognose-Korrektur (Zeitzonen & 48h-Horizont).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Wallbox GUI Layout.
- ✨ **Verbesserung:** Datenverlust beim Speichern.
- ✨ **Verbesserung:** Dynamischer Ladeplan-Zeitstrahl.
- 📊 **Anzeige/Auswertung:** Diagramm-Skalierung (Langzeit-Archiv).

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Smart-Update Benachrichtigung.
- 🔄 **Migration/Kompatibilität:** Installationsassistent automatische Aktualisierung optionale Aktivierung.

## [3.8.7.12] – 2026-04-02

### 🔌 Wallbox Manager

- 🐛 **Fehlerbehebung:** Leere SoC-Meldungen von EVCC beim Abstecken eines Fahrzeugs führen nicht mehr zum Abbruch des Energiemanagements.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Präziser Tagesstart (Midnight-Hangover Korrektur).
- ✨ **Verbesserung:** VAPID Security-Fundament.

### ♨️ Wärmepumpe und Wärme

- 📊 **Anzeige/Auswertung:** Heizstab Oberfläche-Rückfall.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Editor-Dialog Korrektur.
- ✨ **Verbesserung:** Wallbox-Ladehistorie Detailansicht.
- ✨ **Verbesserung:** Geräte-Registrierung via PWA.
- ✨ **Verbesserung:** Delta-Energiezählung.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Home Assistant Auth Unterstützung.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Beim geordneten Beenden in einer System- oder Docker-Umgebung werden laufende Statistiken vor dem Prozessende gespeichert.

## [3.8.7.11] – 2026-04-01

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Die Wallboxsteuerung verarbeitet Rückmeldungen in einer eindeutigen Reihenfolge.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Kein Datenverlust bei Updates.
- 🛡️ **Sicherheit:** Automatischer SD-Karten-Schutz.



### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Delta-Energiezählung.
- ✨ **Verbesserung:** HTML5 direkt angebunden Pickers.
- ✨ **Verbesserung:** Dynamische Daten-Limits (Min/Max).
- ✨ **Verbesserung:** Grenzenlos Analysieren.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Beim geordneten Beenden in einer System- oder Docker-Umgebung werden laufende Statistiken vor dem Prozessende gespeichert.

## [3.8.7.10] – 2026-03-31

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Modbus laufende Verbindung (Standleitung).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Korrektur für blockiertes Weboberfläche (Ladezeiten).
- ✨ **Verbesserung:** Offline-Caching & Micro-Timeouts.

## [3.8.7.9] – 2026-03-31

### ☀️ PV, Prognose und Energiemanagement

- 📊 **Anzeige/Auswertung:** Dynamisches Diagramm-Limit.
- ✨ **Verbesserung:** Korrektur Reference Error (Statische Strompreise).
- ✨ **Verbesserung:** Fehlende Prognosedaten erzeugen keine Warnung mehr in der Weboberfläche.
- ✨ **Verbesserung:** Echtzeitverbindung-Systemprotokoll Silence.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Betriebsarten-Zuordnungen (Wärmepumpen-Bedienung).
- ✨ **Verbesserung:** Reaktivierung der Detail-Kacheln.
- 🐛 **Fehlerbehebung:** Die Außentemperatur der Wärmepumpe wird trotz historisch unterschiedlicher Bezeichnungen korrekt angezeigt.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Massiver Datenbank Speed-Up.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Keine redundanten Update-Abfragen.
- ✨ **Verbesserung:** Vollautomatische Rechteprüfung.

## [3.8.7.8] – 2026-03-31

### ☀️ PV, Prognose und Energiemanagement

- 📊 **Anzeige/Auswertung:** Statistik-Upgrade (Jahr/Monat Filter & Deep Drilldown).
- ✨ **Verbesserung:** Reboot-Datensicherheit.
- 📊 **Anzeige/Auswertung:** Korrektur Statistik-JS.
- ✨ **Verbesserung:** System-Stabilität.

### 📈 Direktvermarktung und Strompreise

- 📊 **Anzeige/Auswertung:** Präzise Strompreis-Anzeige.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Visualisierungs-Paket für Langzeit-Bilanzen.

## [3.8.7.7] – 2026-03-31

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Zuluftregister (Adr 1060).
- ⚙️ **Regelung:** Aktive Überschuss-Steuerung (Adr 74/76).
- ✨ **Verbesserung:** Performance-Leistungsanhebung.
- ✨ **Verbesserung:** Präzise Tages-Arbeitszahl (AZ).
- 📊 **Anzeige/Auswertung:** Oberfläche-Erweiterung.
- 📊 **Anzeige/Auswertung:** Statistik Hardware-Abgleich.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Tiered Price Weboberfläche Unterstützung.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Die Wallboxzuordnung wurde zuverlässiger.
- ✨ **Verbesserung:** Mobilansicht Optimierung (Heizstab).
- ✨ **Verbesserung:** Korrektur Wärmepumpen-Bedienung.
- ✨ **Verbesserung:** Wiederherstellung iDM-Navigation.
- ✨ **Verbesserung:** Heizstab-Visualisierung (Wattage).
- ✨ **Verbesserung:** Navigation-Unlinking.
- ✨ **Verbesserung:** Bereinigung-Routine.
- ✨ **Verbesserung:** Release-Packaging.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Verbesserte evcc-Anbindung.

## [3.8.7.6] – 2026-03-29

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** CO₂-Baum (Desktop & Mobilansicht).
- ✨ **Verbesserung:** Mobilansicht Integration.
- ✨ **Verbesserung:** Farbschema-Wechsel Crash Korrektur.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Strompreis-Korrektur (Astronomische Werte).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Zentriertes 4-Spalten-Layout.
- ✨ **Verbesserung:** Interaktive Legende.
- ✨ **Verbesserung:** Mobilansicht Energiebilanz-Statusanzeige.

## [3.8.7.5] – 2026-03-29

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Echtzeit-Power Korrektur.
- ✨ **Verbesserung:** Bluelink SoC-Interpolation.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Direkten Webaufruf Latency Korrektur.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Korrektur iDM-Crash.

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Farbschema-Kompatibilität (Bright Modus).

## [3.8.7.4] – 2026-03-29

### 🔌 Wallbox Manager

- 📊 **Anzeige/Auswertung:** Direkt angebunden Dual-Car Oberfläche Unterstützung.
- ✨ **Verbesserung:** Intelligente Ladeplanung Abgleich.
- 📊 **Anzeige/Auswertung:** Oberfläche-Indikator.

### ☀️ PV, Prognose und Energiemanagement

- 📊 **Anzeige/Auswertung:** Statistik-Integrität.
- 📊 **Anzeige/Auswertung:** Oberfläche-Entkopplung.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Verbesserte iDM-Symbolik.
- ✨ **Verbesserung:** Interaktive Betriebsart.
- ✨ **Verbesserung:** Optimiertes iDM-Zuordnungen.
- ✨ **Verbesserung:** Tages-AZ Berechnung.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Statischer Tarif (Kostensimulation).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Editor für Tageswerte.

## [3.8.7.3] – 2026-03-29

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Korrektur Wallbox-Summation.
- 📊 **Anzeige/Auswertung:** Zweispaltige Wallbox-Oberfläche.
- ✨ **Verbesserung:** Unabhängige SoC-Kalkulation.
- ✨ **Verbesserung:** Exklusive Zuweisung & Gast-Modus.
- ✨ **Verbesserung:** Dynamische Ladeplanung (manueller Ladeplan).
- ✨ **Verbesserung:** Multi-Car MQTT SoC.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Individuelles Styling.
- ✨ **Verbesserung:** Layout-Entzerrung (Anti-Overlap).
- ✨ **Verbesserung:** Desktop-Optimierung.
- ✨ **Verbesserung:** Mobilansicht-Optimierung.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** iDM Modbus-TCP Dienst.
- ✨ **Verbesserung:** Word-Swap Automatik.
- ✨ **Verbesserung:** Neues Datenformat (Wärmepumpendaten).
- ✨ **Verbesserung:** Passives Monitoring-Konzept.
- 🔄 **Migration/Kompatibilität:** Installationsassistent-Update.

## [3.8.7.2] – 2026-03-28

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Zweit-Wallbox Integration.
- ✨ **Verbesserung:** Getrennte Echtzeit-Visualisierung.
- 📊 **Anzeige/Auswertung:** Unabhängige Statistik.
- ✨ **Verbesserung:** Hausverbrauchs-Korrektur.
- ✨ **Verbesserung:** Konfigurations-Wizard.

### ☀️ PV, Prognose und Energiemanagement

- 📊 **Anzeige/Auswertung:** Langzeit-Statistik (Heatpump Hide).
- ✨ **Verbesserung:** Hauptsystem-Only Notifications.
- 🔎 **Diagnose:** Cluster-Status im Report.

## [3.8.7.1] – 2026-03-28

### ☀️ PV, Prognose und Energiemanagement

- 📊 **Anzeige/Auswertung:** Oberfläche-Stabilisierung.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Energiemanagement HT/NT-Leistungsanhebung.
- ✨ **Verbesserung:** Wallbox Kostenvorschau.
- ✨ **Verbesserung:** Luxtronik Call-Safety.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Automatisches Querformat Layout.
- ✨ **Verbesserung:** Intelligentes Ausblenden (Preis-Trend).

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Anti-Spam Filter (Boot-Debounce).
- ✨ **Verbesserung:** Energiefluss-Branding.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Host-Networking Unterstützung.

## [3.8.7] – 2026-03-27

### ☀️ PV, Prognose und Energiemanagement

- 📊 **Anzeige/Auswertung:** Anti-Korruptions-Filter (Langzeit-Diagramm).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Netzqualität Weboberfläche (Schieflast-Ampel).
- ✨ **Verbesserung:** Daily Min/Max Peaks.
- ⚙️ **Regelung:** Konfigurierbare SLS-Grenze.
- ✨ **Verbesserung:** Wallbox-Sub-Metering.
- ✨ **Verbesserung:** Feststehend Kopfzeile mit Milchglaseffekt-Effekt.
- ✨ **Verbesserung:** Uhranzeige im heller Modus repariert.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Intelligentes Modbus laufende Verbindung & Spam-Filter.
- 🐛 **Fehlerbehebung:** Luxtronik Sommer-Modus Modbus Korrektur (Fehler 1313).
- ✨ **Verbesserung:** Docker-Aware Maintenance Skripte.

## [3.8.6.9] – 2026-03-27

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Fahrzeug-Vorlagen Speichern (Neu!).
- ✨ **Verbesserung:** Präzise Gast-Reichweitenberechnung.
- ✨ **Verbesserung:** Manueller Fahrzeug-SoC & Restladezeit (Interpolation).
- ✨ **Verbesserung:** Fahrzeug-Detail Ansicht.
- 📊 **Anzeige/Auswertung:** Oberfläche Konsistenz.
- ✨ **Verbesserung:** Dynamische Ladezeit-Berechnung.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Dezente Kachel-Details (Auge-Symbole).
- ✨ **Verbesserung:** PV-Kachel Reorganisation.
- ✨ **Verbesserung:** Batterie-Kachel Design.
- ✨ **Verbesserung:** Intelligentes Ausblenden (Fremd-Wallboxen).

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Tagesstatistik Upgrade.
- ✨ **Verbesserung:** MQTT IP/Port Parse.

## [3.8.6.8] – 2026-03-26

### ☀️ PV, Prognose und Energiemanagement

- 📊 **Anzeige/Auswertung:** Langzeit-Diagramm Abweichung (Heute).
- ✨ **Verbesserung:** Phantom-Tag Generator.
- ✨ **Verbesserung:** Exakte Einspeisezähler.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche-Minifizierung & Performance.
- ✨ **Verbesserung:** Batterie-Kachel Alarme.
- 📊 **Anzeige/Auswertung:** Wärmepumpen-Phantom Oberfläche (Shelly).

## [3.8.6.7] – 2026-03-26

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Multi-Wallbox Vorbereitung.
- ✨ **Verbesserung:** Installationsassistent-Anpassung.



### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Endlos-Update-Loop.

## [3.8.6.6] – 2026-03-26

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Kugelsicherer Energiezählung.

### 🖥️ Weboberfläche

- 🔄 **Migration/Kompatibilität:** Nahtloses Weboberfläche-Update.
- ✨ **Verbesserung:** Echtzeit-Feedback.

## [3.8.6.5] – 2026-03-25

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Kaskadierte Entladung.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Wärmepumpen-Phantomverbrauch.
- ✨ **Verbesserung:** Fehlender Hausverbrauch.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Installationsassistent Rettungs-Ring.

## [3.8.6.4] – 2026-03-25

### 🔌 Wallbox Manager

- ⚙️ **Regelung:** Agnostische V2H-Steuerung.
- ✨ **Verbesserung:** MQTT automatische Erkennung.
- ✨ **Verbesserung:** Energiefluss Visualisierung.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Erweiterte KI-Szenarien.
- ✨ **Verbesserung:** Dynamische Lastverschiebung (Haushaltsgeräte).
- ✨ **Verbesserung:** Kostensimulations-Korrektur.
- ✨ **Verbesserung:** Systemprotokoll-Reihenfolge.

## [3.8.6.3] – 2026-03-25

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** go-e & Betriebsdaten MQTT Unterstützung.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Docker Schnittstelle Upgrade.
- ✨ **Verbesserung:** Strompreis-Editor Korrektur.

## [3.8.6.2] – 2026-03-24

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Kontextsensitives Menü.
- ✨ **Verbesserung:** Systemprotokoll-Spam Filter.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Docker Echtzeit-Anzeige.
- ✨ **Verbesserung:** KI-Rohdaten Visualisierung.
- 📊 **Anzeige/Auswertung:** Fahrzeuganzeige (openWB).

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Docker Start-Logik.

## [3.8.6.1] – 2026-03-24

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Direkt angebunden openWB-Integration.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Survival Modus (Inselnetz).
- ✨ **Verbesserung:** Scikit-Learn Integration.

## [3.8.6] – 2026-03-24

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Prädiktive Analytik & Machine Learning.
- ✨ **Verbesserung:** Systemautonomie & Resilienz (Inselnetz).
- ✨ **Verbesserung:** Phasengenaue Auslastungs-Visualisierung.
- ✨ **Verbesserung:** Netzdienliche Verbrauchersteuerung & V2X.
- 🔎 **Diagnose:** Frühwarnsystem (Auto-Diagnose).
- ✨ **Verbesserung:** Wärmepumpen-Fehlerspeicher.
- ✨ **Verbesserung:** Watchtower-Systemprotokoll.
- 🧱 **Stabilität:** Auskühlschutz (Hysterese).
- ✨ **Verbesserung:** Physikalischer SoC-Filter.
- ✨ **Verbesserung:** Verborgene Voreinstellungen werden bei der Konfigurationsprüfung erkannt.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Mobilansicht Strompreis-Ticker.

### 🖥️ Weboberfläche

- 🛡️ **Sicherheit:** Weboberfläche PIN-Schutz.
- 📊 **Anzeige/Auswertung:** E3DC Echtzeit-Anzeige.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Smart-Home Evolution (Matter & Push).

## [3.8.5.6] – 2026-03-23

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Die lokale Lernfunktion berücksichtigt den durchschnittlichen Verbrauch von Haus, Wärmepumpe und Wallbox über mehrere Tage.
- ⚙️ **Regelung:** Ist kein Fahrzeug als steuerbarer Verbraucher verfügbar, kann eine ausdrücklich freigegebene Wärmepumpe günstige Energie nutzen.

### 📦 Distribution und Kompatibilität

- 🛡️ **Sicherheit:** Docker-Installationen verwenden ein isoliertes Netzwerk mit ausdrücklich zugeordneten externen Anschlüssen.
- 🐛 **Fehlerbehebung:** Die Echtzeit-Diagnose friert auf Bare-Metal-Systemen nicht mehr ein; frische Installationen enthalten die für das Echtzeit-Diagramm benötigte Abhängigkeit.

## [3.8.5.5] – 2026-03-23

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Altlasten-Entfernung.

### 🖥️ Weboberfläche

- 🔎 **Diagnose:** Zentrale Diagnose-Station.
- ✨ **Verbesserung:** Weboberfläche Bugfix.

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Das Docker-Image unterstützt sowohl Intel-/AMD-Systeme als auch verbreitete Raspberry-Pi-Architekturen und kann dadurch auf NAS-Systemen und Mini-PCs betrieben werden.
- 📊 **Anzeige/Auswertung:** Docker Oberfläche-Sperre.

## [3.8.5.4] – 2026-03-23

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Exakte Tageszähler.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Docker Port-Routing Korrektur.

## [3.8.5.3] – 2026-03-23

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Frühere Steuerungstrukturierte Daten Erweiterung.
- ✨ **Verbesserung:** Echtzeitverbindung Port-Kollision.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Modbus-Verbindungen können dauerhaft gehalten und bei Unterbrechungen erneuert werden.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** HA-Standby Docker Korrektur.

## [3.8.5.2] – 2026-03-23

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Interaktive Port-Wahl.
- ✨ **Verbesserung:** Transparente Installation.
- ✨ **Verbesserung:** Sandbox & Monitoring.
- ✨ **Verbesserung:** Watchdog-Pausierung.

## [3.8.5.1] – 2026-03-23

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Windows-Reparatur.

## [3.8.5] – 2026-03-22

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Shelly Wallbox-Integration.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Restlose Iframe-Entfernung.
- ✨ **Verbesserung:** Sicherungen Erweiterung.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** DV-Balken (Börsen-Verkauf).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche Konsistenz.

## [3.8.4] – 2026-03-22

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Dynamische Fahrzeug-Tabs.
- ✨ **Verbesserung:** Intelligente Wallbox-Zuweisung.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Beliebig viele Fahrzeuge.
- ✨ **Verbesserung:** Google Maps Integration.
- ✨ **Verbesserung:** Intelligenter Konfigurationsseite.
- 🛡️ **Sicherheit:** Eigene lokale Startanpassungen werden bei Web-Aktualisierungen nicht überschrieben und in Sicherungen einbezogen.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Universal-Shelly-Engine.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Docker Bridge-Modus.

## [3.8.3.1] – 2026-03-21

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** WICHTIGER UPDATE-HINWEIS.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Doppelte Telegram-Nachrichten (HA).

## [3.8.3] – 2026-03-21

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Reale Stromkosten (Langzeitdatenbank).
- ✨ **Verbesserung:** Direkt angebunden frühere Steuerungstrukturierte Daten.
- ✨ **Verbesserung:** Heller Modus Neugestaltung.
- ✨ **Verbesserung:** Energiemanagement Netz-Puffer.
- ✨ **Verbesserung:** HA-Cluster Langzeit-Abgleich.

### 📈 Direktvermarktung und Strompreise

- ✨ **Verbesserung:** Smartes Preis-Weboberfläche.
- 📊 **Anzeige/Auswertung:** Preis & Kosten-Diagramm.



### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Git-Update Korrektur.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Beim geordneten Beenden in einer System- oder Docker-Umgebung werden laufende Statistiken vor dem Prozessende gespeichert.

## [3.8.2] – 2026-03-20

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Echtzeit-Lade-Energiezählung.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Langzeit-Statistiken.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** MQTT automatische Erkennung.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Vollständiger Docker-Unterstützung.
- ⚙️ **Regelung:** Zentraler Ladeplan Regelung.
- ✨ **Verbesserung:** Saubere Deinstallation.

## [3.8.1] – 2026-03-20

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Geräuschlose Überwachung.
- ✨ **Verbesserung:** Verdichter-Erkennung.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Git-Update Korrektur.
- 🔄 **Migration/Kompatibilität:** Aktuelle Steuerung3.7 Kompatibilität.
- 🔎 **Diagnose:** Nach dem Ende des Installers erscheint eine verständliche Zusammenfassung von Erfolgen und Fehlern.

## [3.8.0] – 2026-03-19

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Atomares Betriebsdaten.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Millisekunden-Rendering.
- ✨ **Verbesserung:** Ressourcen-Befreiung.
- ✨ **Verbesserung:** Interaktive Diagramme.
- ✨ **Verbesserung:** Smartes Gedächtnis.
- ✨ **Verbesserung:** Absolutwerte-Modus.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Offizieller Docker-Unterstützung.
- ✨ **Verbesserung:** Erweiterte Docker-Nutzung.
- ✨ **Verbesserung:** Beim geordneten Beenden in einer System- oder Docker-Umgebung werden laufende Statistiken vor dem Prozessende gespeichert.

## [3.7.1] – 2026-03-18

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Erweitertes Standby.
- ✨ **Verbesserung:** Watchdog-Korrektur.
- 📊 **Anzeige/Auswertung:** Oberfläche-Entkopplung.
- ✨ **Verbesserung:** Geister-Benachrichtigungen.
- ✨ **Verbesserung:** Temperatur-Auslesung.

## [3.7.0] – 2026-03-18

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Gastfahrzeug Erkennung.
- 🧱 **Stabilität:** Verfeinerte Lade-Hysterese.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Ressourcenschonend.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Performance-Leistungsanhebung.
- ✨ **Verbesserung:** Modbus-Entlastung.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Heizstab-Visualisierung.
- ✨ **Verbesserung:** Dynamisches Layout.
- ✨ **Verbesserung:** Butterweiche Animationen.

## [3.6.0] – 2026-03-17

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Multi-EV Unterstützung.
- ✨ **Verbesserung:** Datenbank-Archivar.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Weboberfläche-Anzeige.
- ✨ **Verbesserung:** Weboberfläche-Graphen.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Bugfix Installationsassistent.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Smart Home Adapter.
- ✨ **Verbesserung:** Telegram-Leistungsanhebung.
- ✨ **Verbesserung:** Lokaler MQTT-Broker.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Docker Containerisierung.

## [3.5.2] – 2026-03-16

### 🔋 Storage Manager

- ✨ **Verbesserung:** Doppel-Batterie Unterstützung.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Ultra-flüssige Oberfläche.
- ✨ **Verbesserung:** Apache Webweiterleitung.
- ✨ **Verbesserung:** Automatische Wiederherstellung.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Entkoppelte Architektur.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Beim geordneten Beenden in einer System- oder Docker-Umgebung werden laufende Statistiken vor dem Prozessende gespeichert.

## [3.5.1] – 2026-03-16

### ☀️ PV, Prognose und Energiemanagement

- 🛡️ **Sicherheit:** Gerätenamen-Schutz.
- ✨ **Verbesserung:** Phantom-Ordner Bug.
- ✨ **Verbesserung:** Konfigurationsseite Case-Sensitivity.

## [3.5.0] – 2026-03-16

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Kugelsicherer Hintergrunddienste.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche-benötigte Systemkomponente Integration.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Zentraler Notification-Dienst.

## [3.4.3] – 2026-03-15

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Sicherheitsnetz Installationsassistent-Nutzer.

## [3.4.2] – 2026-03-15

### ☀️ PV, Prognose und Energiemanagement

- 🐛 **Fehlerbehebung:** Unbeabsichtigte Abweichungen der Einstellungen werden verhindert.
- ✨ **Verbesserung:** Watchdog HA-Awareness.
- ✨ **Verbesserung:** Proaktive Zwischenspeicher-Rechte.
- ✨ **Verbesserung:** Rechte-Reparatur Leistungsanhebung.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Web-Update Korrektur.

## [3.4.1] – 2026-03-15

### 🛠️ Installation und Update

- 🧱 **Stabilität:** Aktualisierung, Rechteverwaltung, Hochverfügbarkeit und Systemwächter wurden gemeinsam auf den korrigierten Installationsstand gebracht.

## [3.4.0] – 2026-03-15

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Aktiv/Passiv Cluster.
- ✨ **Verbesserung:** Hot & Warm Standby.
- ✨ **Verbesserung:** Echtzeit-Abgleich.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche-Integration.

## [3.3.6] – 2026-03-15

### 🛠️ Installation und Update

- 🧱 **Stabilität:** Systemprotokolle werden begrenzt und rotiert; die Konsolenausgabe verarbeitet Umlaute zuverlässig.
- 🛡️ **Sicherheit:** Die Rechteprüfung erkennt und korrigiert unpassende Zugriffsrechte kontrolliert.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Der optionale Telegram-Bericht fasst den morgendlichen Anlagenstatus zusammen.

## [3.3.4] – 2026-03-14

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Dynamische Grundlast-Kompensation.
- ✨ **Verbesserung:** Thermische Preisanpassung (COP-Logik).
- ✨ **Verbesserung:** Auskühlschutz (PV-Pause).

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Konfigurationsseite.

## [3.3.3] – 2026-03-14

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Die Energieverwaltung berücksichtigt dynamisch geänderte Einstellungen bereits beim Systemstart.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Sicherung und Rückfall wurden in den Aktualisierungsablauf aufgenommen.

## [3.3.2] – 2026-03-14

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Neue Tagesstatistik.
- ✨ **Verbesserung:** Historien-Auswahl.
- ✨ **Verbesserung:** Autarkie-Glättung.
- ✨ **Verbesserung:** Datenauswertung-Performance.
- ✨ **Verbesserung:** Häufig gelesene Echtzeitwerte belasten den Datenträger deutlich weniger.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Autarkie & Eigenverbrauch.
- ✨ **Verbesserung:** Bedienung-Optimierung.
- ✨ **Verbesserung:** Flüssigere Diagramme.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Installationsassistent-Leistungsanhebung.
- 🔄 **Migration/Kompatibilität:** Korrektur (Self-Update).

## [3.3.1] – 2026-03-13

### 🛠️ Installation und Update

- 📊 **Anzeige/Auswertung:** Korrektur (Diagramm-Installation).

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Korrektur (Release-Ablauf).

## [3.3.0] – 2026-03-12

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Energiemanagement Caching.
- ✨ **Verbesserung:** Einheitlicher Konfiguration Editor.
- ✨ **Verbesserung:** Priorisierte Ansicht.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche-Zentralisierung.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Robuster automatische Aktualisierung.
- 🔄 **Migration/Kompatibilität:** Zentrale Update-Richtlinie.
- ✨ **Verbesserung:** Umfassende Rechte-Korrektur.
- 🔄 **Migration/Kompatibilität:** Dokumentations-Update.

## [3.2.8] – 2026-03-12

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Energiemanagement Caching.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Weboberfläche Bündelung.
- ✨ **Verbesserung:** Einheitlicher Konfiguration Editor.
- ✨ **Verbesserung:** Priorisierte Ansicht.

## [3.2.7] – 2026-03-12

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Konfiguration Editor.
- ✨ **Verbesserung:** Rechte-Management.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Unattended-Korrektur.

## [3.2.6] – 2026-03-11

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Smart Charging Oberfläche.
- ✨ **Verbesserung:** Die Konfigurationsseite blendet Wärmepumpeneinstellungen aus, wenn die Luxtronik-Anbindung deaktiviert ist.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Web-Portal Update.
- ⚙️ **Regelung:** Prozess-Steuerung.

## [3.2.5] – 2026-03-11

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Zentrale Konfiguration.
- ✨ **Verbesserung:** Smart-Logik (PV-Pause).
- ✨ **Verbesserung:** Energiemanagement.



### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Konfiguration Editor.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Automatisches Update.
- 🔄 **Migration/Kompatibilität:** Update-Richtlinie (Aktualisierungsrichtlinie).

## [3.2.4] – 2026-03-11

### ☀️ PV, Prognose und Energiemanagement

- 🛡️ **Sicherheit:** Reboot-Sicherheit.
- ⚙️ **Regelung:** Intelligente Pausen-Steuerung.
- ✨ **Verbesserung:** Bugfix (Abgleich-Check).
- ✨ **Verbesserung:** Bugfix (Schnittstelle-Call).
- ✨ **Verbesserung:** Die Verwaltung der Systemprotokolle wurde verbessert.

### 📈 Direktvermarktung und Strompreise

- 📊 **Anzeige/Auswertung:** Korrektur-Tarif-Anzeige.

## [3.2.3] – 2026-03-11

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Sicherheits-Neustart.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Luxtronik-Konfiguration.

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Release-Optimierung.

## [3.2.2] – 2026-03-10

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Erweiterte Speicherplanung.
- ✨ **Verbesserung:** Sicherheits-Neustart.
- 🛡️ **Sicherheit:** Reboot-Sicherheit.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Bugfix (Permissions).

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Neuer Installationsassistent.

## [3.2.1] – 2026-03-09

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Diese Wartungsversion führte den in 3.2.0 dokumentierten Funktionsstand fort und aktualisierte das ausgelieferte Installationspaket.

## [3.2.0] – 2026-03-09

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** PV-Prognose-Pause.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Negativ-Preis-Leistungsanhebung.
- ✨ **Verbesserung:** Logik-Optimierung.
- ✨ **Verbesserung:** Komplett neu strukturierte Einstellungsseite (Wärmepumpen-Bedienung).
- 📊 **Anzeige/Auswertung:** Auswahl des Rücklauf-Sensors (Intern/Extern) für Anzeige und Regelung.
- ✨ **Verbesserung:** Einstellbare Verzögerungen für Stop und manuellen Leistungsanhebung.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Anzeige von Warmwasser- und Rücklauftemperaturen direkt in der Kachel.
- ✨ **Verbesserung:** Detaillierte Statusanzeige (Auto PV, Auto €, Auto Pause).

## [3.1.2] – 2026-03-08

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Strompreis-Leistungsanhebung.
- ✨ **Verbesserung:** Zwangs-Leistungsanhebung.

## [3.1.1] – 2026-03-08

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** In Echtzeit Energiefluss.

## [3.1.0] – 2026-03-08

### ♨️ Wärmepumpe und Wärme

- 🔄 **Migration/Kompatibilität:** Luxtronik, Strompreisassistent und Systemdienste wurden in einen gemeinsamen Installations- und Aktualisierungsablauf überführt.

## [3.0.1] – 2026-03-07

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Rechte-Management.

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Globaler Schalter.
- ✨ **Verbesserung:** Vollständige Integration.
- ✨ **Verbesserung:** Auto-Leistungsanhebung.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Auto-Leistungsanhebung Statusanzeige.
- ✨ **Verbesserung:** Mobilansicht Navigation.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Dienst-Integration.
- 🔄 **Migration/Kompatibilität:** Cloudflare-Kompatibilität.
- ✨ **Verbesserung:** Echtzeit-Systemprotokoll.
- ⚙️ **Regelung:** Prozess-Steuerung.
- 📊 **Anzeige/Auswertung:** Oberfläche-Feedback.

## [3.0.0] – 2026-03-07

### ♨️ Wärmepumpe und Wärme

- ✨ **Verbesserung:** Die Luxtronik-Anbindung wurde mit Auslesen, Regelung und manueller PV-Anhebung in den Installationsassistent aufgenommen.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Statusprüfung, Berechtigungen und Installationsablauf berücksichtigen die neue Wärmepumpenanbindung.

## [2.6.5] – 2026-03-05

### 🛠️ Installation und Update

- 🧱 **Stabilität:** Rechteprüfung und Aktualisierungsablauf wurden gemeinsam gehärtet, damit bestehende Installationen zuverlässig auf den neuen Stand wechseln.

## [2.6.4.1] – 2026-03-05

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Weboberfläche und Hintergrunddienste können gemeinsam benötigte aktuelle Betriebsdaten wieder zuverlässig verwenden.

## [2.6.4] – 2026-03-04

### 🔌 Wallbox Manager

- 🔎 **Diagnose:** Status-Visualisierung.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Echtzeit-Grabber Dienst.
- ✨ **Verbesserung:** Atomares Schreiben.
- ✨ **Verbesserung:** Watchdog-Bereinigung.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Erweiterte Details.
- 📊 **Anzeige/Auswertung:** Echtzeit-Diagramm.
- ✨ **Verbesserung:** Weboberfläche-Validierung.

## [2.6.3] – 2026-03-04

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Konflikt-Erkennung.

## [2.6.2.1] – 2026-03-03

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Die Erzeugung der Erstkonfiguration wurde korrigiert und gemeinsam mit dem Installationspaket aktualisiert.

## [2.6.2] – 2026-03-03

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Wurzelzähler-Unterstützung.
- 🧱 **Stabilität:** Veraltete oder doppelte Einstellungen werden zuverlässig bereinigt.
- ✨ **Verbesserung:** Web-Konfiguration Korrektur.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Symbole-Caching Korrektur.
- 📊 **Anzeige/Auswertung:** Diagramm-Stabilität.

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Die Installation arbeitet zuverlässiger mit administrativen Rechten.

## [2.6.1] – 2026-03-02

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Klickbare Kacheln.
- ✨ **Verbesserung:** Mobilansicht Optimierung.
- ✨ **Verbesserung:** Diagramme passen sich nun dynamisch der Bildschirmgröße an (Responsive).
- 🔎 **Diagnose:** Trennung von "Echtzeit-Status" und "Prognose" in eigene Reiter für mehr Übersichtlichkeit.
- ✨ **Verbesserung:** Prognose-Korrektur.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Neue Zeitauswahl (6h, 12h, 24h, 48h) direkt über dem Diagramm.
- 📊 **Anzeige/Auswertung:** Detailwerte werden übersichtlich über dem Diagramm eingeblendet.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Korrektur beim Auslesen negativer Werte bei Wechselrichter-Phasen.
- 📊 **Anzeige/Auswertung:** Verbesserte Skalierung der Diagramm-Achsen für negative Werte (Einspeisung/Entladen).
- 🔄 **Migration/Kompatibilität:** Update-Benachrichtigung.

## [2.6.0] – 2026-03-02

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Das Preisdiagramm markiert Tageswechsel sowie Höchst- und Tiefstpreise zuverlässiger und passt sich unterschiedlichen Bildschirmgrößen an.
- ✨ **Verbesserung:** PV-Prognose, Preisangaben und historische Ansichten wurden übersichtlicher angeordnet.

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Die Webaktualisierung berücksichtigt bestehende Installationen und optionale Integrationen.

## [2.5.8] – 2026-03-01

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Notfall-Modus (Menu 99).
- 🔎 **Diagnose:** Erweiterter Status-Check.

## [2.5.7] – 2026-03-01

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Systemprotokoll-Viewer.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Mobilansicht Preis-Graph.
- ✨ **Verbesserung:** Installationsassistent.

## [2.5.6] – 2026-03-01

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Tageswechsel-Logik.
- ✨ **Verbesserung:** Watchdog aktualisieren.

## [2.5.5] – 2026-02-28

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Die Installation des optionalen Systemwächters wurde korrigiert; das Installationspaket erhielt den zugehörigen Stand.

## [2.5.4] – 2026-02-28

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Automatischer Neustart bei Abstürzen (Neustart always).
- ✨ **Verbesserung:** Gezielter Neustart.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Bereinigung von "toten" Anzeige-Sessions vor dem Start.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Erzwingen & Neustart.
- ✨ **Verbesserung:** Installation erzwingen (Re-Install), auch wenn die Version aktuell ist.
- ✨ **Verbesserung:** Installationsassistent.

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Migration zu Dienstverwaltung.

## [2.5.3] – 2026-02-27

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Diese Zwischenversion aktualisierte ausschließlich Versionsangabe und Installationspaket; gegenüber 2.5.2 kam keine weitere Produktfunktion hinzu.

## [2.5.2] – 2026-02-27

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Watchdog-Overhaul.
- ✨ **Verbesserung:** Täglicher Statusbericht.
- ✨ **Verbesserung:** Multi-IP Überwachung.
- ✨ **Verbesserung:** Router-IP Konfiguration.
- ✨ **Verbesserung:** Benutzer-Flexibilität.

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Die zeitgesteuerte Ausführung wurde korrigiert.

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Telegram-Robustheit.

## [2.5.1] – 2026-02-27

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Mobilansicht Darkmode.

### 🛠️ Installation und Update

- 🛡️ **Sicherheit:** Die zeitgesteuerte Ausführung wurde abgesichert.

## [2.5.0] – 2026-02-27

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Neuer Einstellungen.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Redundanz-Bereinigung.
- ✨ **Verbesserung:** Bugfix Sommerzeit.

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Installationsassistent (Diagrammerstellung).
- ✨ **Verbesserung:** Konfiguration (Konfiguration).

## [2.4.2] – 2026-02-26

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Benutzerfreundlichkeit.
- 🔄 **Migration/Kompatibilität:** Ein Fehler wurde behoben, durch den der Installationsassistent nach einem Selbst-Update erneut nach dem Benutzernamen fragte, obwohl dieser bereits konfiguriert war.
- ✨ **Verbesserung:** Die Menü-Abfrage wurde personalisiert und zeigt nun den aktuellen Installationsbenutzer an (z. B. Auswahl (pi):).

## [2.4.1] – 2026-02-26

### 🔌 Wallbox Manager

- 📊 **Anzeige/Auswertung:** Die Weboberfläche zeigt die Kosten eines Wallbox-Ladevorgangs an.
- ✨ **Verbesserung:** Die Wallbox-Einstellungen sind über ein einheitliches Zahnradsymbol erreichbar.

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Desktop- und Mobilansicht erhielten besser lesbare historische Diagramme und Hinweisfelder.
- ✨ **Verbesserung:** Berührungsgesten öffnen Erläuterungen auf Mobilgeräten zuverlässig.
- ✨ **Verbesserung:** Die zuletzt gewählte Ladeleistung wird im Browser gespeichert und beim nächsten Besuch wiederhergestellt.

### 🛠️ Installation und Update

- 🧱 **Stabilität:** Einstellungen werden unabhängig von unbeabsichtigter Groß- und Kleinschreibung zuverlässig erkannt.
- ✨ **Verbesserung:** Neue Einstellungen können über den Konfigurationseditor ergänzt werden.

## [2.4.0] – 2026-02-25

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Echtzeit-Fortschrittsanzeige im Dialog-Fenster.
- 🐛 **Fehlerbehebung:** Regelmäßige Abfrage-Mechanismus verhindert Timeouts bei langsamen Verbindungen (Cloudflare-Korrektur).
- 🐛 **Fehlerbehebung:** Visuelles Feedback (Grüner Haken / Rotes Kreuz) bei Erfolg/Fehler.
- ✨ **Verbesserung:** Headless-Installationsassistent.

## [2.3.4] – 2026-02-25

### 🛠️ Installation und Update

- 🧱 **Stabilität:** Rechteverwaltung und Einbindung der temporären Betriebsdaten wurden für bestehende Installationen nachgebessert.

## [2.3.3] – 2026-02-25

### 📦 Distribution und Kompatibilität

- 🔄 **Migration/Kompatibilität:** Diese Korrekturversion aktualisierte ausschließlich Versionsangabe und Installationspaket; der fachliche Produktstand von 2.3.2 blieb unverändert.

## [2.3.2] – 2026-02-25

### 🔌 Wallbox Manager

- ✨ **Verbesserung:** Szenarien für 7.2 kW, 11 kW und 22 kW Ladeleistung.
- 🔄 **Migration/Kompatibilität:** Auto-Aktualisierung.

### ☀️ PV, Prognose und Energiemanagement

- ✨ **Verbesserung:** Automatische Wiederherstellung.
- ✨ **Verbesserung:** Rechte-Management.
- ✨ **Verbesserung:** Sofortige Klarheit (Bedienung).
- ✨ **Verbesserung:** Kosten-Transparenz.
- ✨ **Verbesserung:** Echtzeit-Feedback.
- ✨ **Verbesserung:** Professionelle Optik.

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Komplettes Neugestaltung.
- ✨ **Verbesserung:** Echtzeitdaten Kacheln.
- 📊 **Anzeige/Auswertung:** Intelligente Strompreis-Anzeige.
- ✨ **Verbesserung:** Dynamischer Balken mit Farbcodierung (Grün/Gelb/Rot) je nach Preisniveau (Günstig/Teuer).
- ✨ **Verbesserung:** Trend-Indikatoren (Pfeile) zeigen steigende oder fallende Preise an.
- 📊 **Anzeige/Auswertung:** Anzeige der Tages-Minima und -Maxima.
- 📊 **Anzeige/Auswertung:** Multi-View Diagramm.
- ✨ **Verbesserung:** Smart regelmäßige Abfrage.

## [2.3.1] – 2026-02-25

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Die Berechtigungsverwaltung wurde von einer veralteten Kopie bereinigt; die Einrichtung des Systemwächters ist nun nachvollziehbar dokumentiert.

## [2.3.0] – 2026-02-24

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Echtzeitwerte und historische Verläufe wurden für Desktop und Mobilansicht umfassend neu gegliedert.

### 🛠️ Installation und Update

- 🧱 **Stabilität:** Ein optionaler Wächter überwacht Netzwerkverbindung und laufende Kernprozesse und berücksichtigt beim Neustart eine geordnete Abschaltzeit.
- 🔎 **Diagnose:** Statusmeldungen können zusätzlich über Telegram zugestellt werden.

## [2.2.2] – 2026-02-20

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Numerische Eingaben mit deutschem Dezimalkomma werden robuster verarbeitet; die freie Wahl des Installationskontos wurde korrigiert.

## [2.2.1] – 2026-02-20

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Das Installationskonto lässt sich über einen eigenen Menüpunkt ändern; Einstellungen und Berechtigungen werden gemeinsam angepasst.

## [2.2.0] – 2026-02-19

### 🖥️ Weboberfläche

- ✨ **Verbesserung:** Eine neue Mobilansicht macht Echtzeitwerte und zentrale Bedienfunktionen auf kleinen Bildschirmen zugänglich.

### 🛠️ Installation und Update

- 🧱 **Stabilität:** Protokollierung und wiederkehrende Installationsaufgaben wurden robuster in den Installationsassistenten eingebunden.

## [2.1.0] – 2026-02-16

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Bei der Erstinstallation kann das lokale Installationskonto frei gewählt werden; Sicherung, Rückfall und Rechteverwaltung berücksichtigen diese Auswahl.

## [2.0.0] – 2026-02-13

### 🖥️ Weboberfläche

- 📊 **Anzeige/Auswertung:** Die Diagrammansicht erhielt mehrere Messwertachsen und markiert den Beginn von Wallbox-Ladevorgängen auf der Strompreiskurve.
- 🧱 **Stabilität:** Verständliche Hinweise unterstützen bei fehlenden Berechtigungen; eine Aktualisierung der Seite erzeugt das Diagramm nicht unnötig oft neu.

## [1.1.1] – 2026-02-12

### 🛠️ Installation und Update

- 🔄 **Migration/Kompatibilität:** Konfigurationsassistent, Installation, Rückfall, Deinstallation und Systemeinrichtung wurden auf den gemeinsamen MQTT-fähigen Installationsstand gebracht.

## [1.1.0] – 2026-02-11

### 🔗 Schnittstellen und Smart Home

- ✨ **Verbesserung:** Die lokale MQTT-Anbindung an openWB wurde ergänzt. Erreichbarkeit, Anmeldung und Empfang des gewählten Datenkanals lassen sich nachvollziehbar prüfen.

## [1.0.3] – 2026-02-11

### 🛠️ Installation und Update

- 🐛 **Fehlerbehebung:** Aktualisierungen starten die Anwendung wieder korrekt, stellen benötigte Berechtigungen her und übernehmen die neue Versionsangabe, ohne das Installationsverzeichnis zu verlieren.

## [1.0.2] – 2026-02-11

### 📦 Distribution und Kompatibilität

- 🐛 **Fehlerbehebung:** Ein doppelt bereitgestelltes Installationsarchiv wurde entfernt; die Einstiegshinweise wurden entsprechend bereinigt.

## [1.0.1] – 2026-02-11

### 📦 Distribution und Kompatibilität

- ✨ **Verbesserung:** Ein Installationspaket für die Diagrammerstellung wurde in die Distribution aufgenommen.

## [1.0.0] – 2026-02-11

### 🛠️ Installation und Update

- ✨ **Verbesserung:** Der Installationsassistent erhielt eine automatische Aktualisierungsprüfung und die Anbindung an veröffentlichte GitHub-Versionen.
- 🔄 **Migration/Kompatibilität:** Installation, Aktualisierung und Versionierung wurden erstmals gemeinsam beschrieben.
