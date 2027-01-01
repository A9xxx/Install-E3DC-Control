# Lokale Verbrauchsprognose

E3DC-Control kann aus lokalen Betriebs- und Statistikdaten eine Prognose für
Haus- und Wärmepumpenverbrauch bilden. Die Prognose unterstützt Ladekurve und
Pre-Dump, besitzt aber keinen eigenen Hardwareausgang: Speicher-, Wallbox- und
Wärmebefehle bleiben bei ihren jeweiligen Managern und Schutzgrenzen.

Die lokale Prognose liefert ausschließlich Eingabedaten für Pre-Dump und die
zentrale, ownergebundene Energieentscheidung. Sie setzt weder Sollwerte noch
Hardwarebefehle und ändert keine Reserve- oder Gerätegrenze.

Die Statusanzeige in Installationszentrale und Config-Editor nennt Quelle, erfasste Trainingswochentage und gegebenenfalls den Zeitraum des Historienprofils; „Modelldatei geprüft“ bezeichnet nur die Integrität, während fehlende, unbekannte oder über 180 Minuten alte Prognosen entsprechend gekennzeichnet sind.

## Betrieb und Datenschutz

- Trainings- und Prognosedaten bleiben auf der Installation.
- Das private Modellverzeichnis liegt außerhalb des Webroots unter
  `/var/lib/e3dc-control/ml`. Auf Bare Metal gehört es dem bestätigten
  Installationskonto; im Docker-Container verwendet es ausschließlich das
  feste Laufzeitkonto `e3dc-runtime`. Der Webbenutzer erhält keinen Zugriff.
- Modell, Manifest und Prüfsumme werden atomar geschrieben und beim Laden
  gemeinsam geprüft.
- Alte ungebundene Modelldateien aus dem Web-Datenverzeichnis werden nicht
  geladen oder übernommen.
- Modell- und Trainingsdaten gehören zum verifizierten Backup-/Restoreumfang.

Docker-Sicherungen erfolgen über die Host-Volumes bei gestopptem Container
mit erhaltenen numerischen Eigentümern und Dateirechten. Das allgemeine
Vollbackup-Menü innerhalb des Containers unterstützt die getrennten privaten
Laufzeitdaten nicht. Einzelheiten stehen in der
[Docker-Dokumentation](Docker_Dokumentation.md).

## Fallback

Fehlt ein gültiges Modell, ist das Manifest unlesbar oder stimmt die Prüfsumme
nicht, wird keine alte Modelldatei geladen. E3DC-Control verwendet bis zu einem
Neutraining den konservativen, lokal berechneten Fallback. Das hebt weder
Reserve-, Netz-, Speicher- noch Verbraucher-Schutzgrenzen auf.

Das Training ist jede Nacht ab 03:00 Uhr fällig; nach jedem erfolgreichen
Training rechnet E3DC-Control die Verbrauchsprognose sofort mit dem neuen Modell
neu. Scheitert ein Training, während das bisherige Modell nutzbar ist, bleiben
Modell und Verbrauchsprognose bestehen. Ein fehlendes oder verpasstes Training
holt E3DC-Control zur nächsten vollen Stunde nach; nach einem Fehlschlag folgt
der nächste Versuch frühestens nach sechs Stunden.

## Klimaanlage

Mit eingeschalteter Klima-Messung und Klima-Prognose („Prognose“ im Abschnitt Klima,
`climate_forecast_enable`, ab Werk aus) schätzt E3DC-Control den Verbrauch der
Klimaanlage für den Speicherplan, beim Heizen wie beim Kühlen. Der Klimaverlauf
(Feld „History“ im Abschnitt Klima, ab Werk an) muss dafür eingeschaltet bleiben, sonst kann der geschätzte Verbrauch zu hoch sein:

- Für jede Viertelstunde gilt der Mittelwert der gemessenen Leistung bei ähnlicher
  Außentemperatur (bis 2 °C Abstand), zuerst aus derselben Tageszeit (bis eine Stunde
  Abstand). Zeiten, in denen die Anlage aus war, zählen mit 0 W mit. Eine
  Einschaltgrenze gibt es nicht.
- Gelernt wird aus dem Klimaverlauf der letzten 45 Messtage. Die Außentemperatur dazu
  stammt aus dem gespeicherten Tagesverlauf. Ohne gemessene Außentemperatur, etwa von
  einer Wärmepumpe oder einem eigenen Außenfühler, entsteht keine Klima-Prognose.
- Zeiten ohne Messung zählen nicht als 0 W, weder bei einer Störung des Zählers noch
  vor dem Einrichten der Messung.
- Kam eine ähnliche Außentemperatur noch nicht vor, gilt der Mittelwert derselben
  Tageszeit über alle Temperaturen. Der Wert trägt dann in `ml_prediction.json` das
  Kennzeichen `no_similar_temperature`. `temp_min_c` und `temp_max_c` unter
  `climate_forecast` nennen den gelernten Bereich.

Der Klimaverbrauch wird aus dem gelernten Hausverbrauch herausgehalten und kommt im
Speicherplan genau einmal dazu. Ist nur die Messung eingeschaltet, die Prognose aber
aus, fehlt er im Speicherplan.

## Prüfung und Reparatur

Das Installationscenter zeigt, ob eine aktuelle Prognose und genügend lokale
Trainingsdaten vorhanden sind. In `ml_prediction.json` nennen `model_trained_at`
und `model_identity` Trainingszeitpunkt und Kennung des geladenen, geprüften
Modells; ohne geprüftes Modell sind beide `null`. Ob die Prognose dieses Modell
verwendet, zeigt `model_ready`: Bei `false`, etwa wenn dem Modell die gemessenen
Temperaturmittel fehlen, rechnet E3DC-Control mit dem Historienprofil
(`forecast_mode` `historical_profile`), und die beiden Felder beschreiben nur das
vorhandene Modell. Ein Modell wird nur über den vorgesehenen
Installer-/Dienstpfad neu aufgebaut; Dateien im privaten Modellverzeichnis
sollten nicht manuell kopiert, umbenannt oder durch Downloads ersetzt werden.

Auf Bare Metal bei einer Reparatur zuerst ein verifiziertes Backup erstellen
und anschließend den portablen Installer verwenden:

```bash
export E3DC_INSTALL_PATH="/absoluter/pfad/zur/installation"
bash "$E3DC_INSTALL_PATH/e3dc-setup"
```

Unter Docker erfolgt die Wartung über den aktuellen Host-Updater und den
geprüften Containerstart. Beim Rückfall auf ältere Root-Images werden Modelle
aus dem unprivilegierten Betrieb privat archiviert, damit das ältere Image
sie nicht als Root lädt; ein benötigtes Modell wird neu trainiert.

Rohe Statistikdaten, Prognosedateien oder Modellartefakte dürfen nicht in
öffentlichen Supportbeiträgen bereitgestellt werden.
