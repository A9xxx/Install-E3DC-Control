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
bash "$E3DC_INSTALL_PATH/e3dc-setup" --check
```

Unter Docker erfolgt die Wartung über den aktuellen Host-Updater und den
geprüften Containerstart. Beim Rückfall auf ältere Root-Images werden Modelle
aus dem unprivilegierten Betrieb privat archiviert, damit das ältere Image
sie nicht als Root lädt; ein benötigtes Modell wird neu trainiert.

Rohe Statistikdaten, Prognosedateien oder Modellartefakte dürfen nicht in
öffentlichen Supportbeiträgen bereitgestellt werden.
