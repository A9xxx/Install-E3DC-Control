# Upgrade alter V3-/V4-Installationen

Diese Anleitung gilt für alte Installationen mit C++-Kern, für V4.0.1 bis
V4.0.5 und für entpackte V3-/ZIP-Stände ohne Git-Metadaten. Ein direktes
`git pull --ff-only` ist kein unterstützter Weg.

## Vorbereitung

Das Upgrade benötigt Python 3.10 oder neuer. Die installierte Version zeigt:

```bash
python3 --version
```

Ist sie älter, zuerst das Betriebssystem auf eine unterstützte Version mit
Python 3.10 oder neuer bringen; E3DC-Control bricht sonst vor jeder Änderung ab.
Während des Upgrades kein Fahrzeug anstecken.

## Upgrade starten

Benötigt wird genau eine Datei: `e3dc-update-bootstrap` aus dem offiziellen
Repository. Sie an einen beliebigen Ort auf den Raspberry Pi kopieren und im
Verzeichnis der Datei starten:

```bash
sudo /bin/sh ./e3dc-update-bootstrap
```

In der Regel sind keine weiteren Angaben nötig. Meldet der Auftrag `E3DC-UPD-PATH-004` (keine Installation erkannt), den absoluten Installationsordner anhängen: `sudo /bin/sh ./e3dc-update-bootstrap /absoluter/pfad/zur/installation`. E3DC-Control ermittelt den aktuellen
veröffentlichten Stand, den Installationsordner, den Installationsbenutzer und
die Anlagenrolle selbst und arbeitet im Hintergrund. Der Start nennt die Befehle
für Status und Protokoll; das Terminal kann danach geschlossen werden. Findet
E3DC-Control mehrere gleichrangige Installationen oder eine widersprüchliche
Rolle, zeigt es die Kandidaten an und ändert ohne eindeutige Zuordnung nichts.

### Meldung `E3DC-UPD-DRIFT-001`

Gehört der alte Stand zu keiner veröffentlichten Version oder wurden
Programmdateien geändert, hält das Upgrade vor dem Austausch der Dateien an.
Die betroffenen Dateien zeigt:

```bash
sudo /bin/sh ./e3dc-update-bootstrap --check-local-drift-json
```

`content_drift` nennt die Dateien, die überschrieben werden; eigene Änderungen
daran vorher sichern. Mit dem Wert hinter `confirmation_token` läuft das Upgrade
anschließend weiter:

```bash
echo "WERT" | sudo /bin/sh ./e3dc-update-bootstrap --confirm-local-drift
```

### Ablauf

E3DC-Control erstellt zuerst ein Vollbackup, stoppt dann kurz die Dienste,
tauscht die Programmdateien aus, setzt die Rechte und startet die Dienste neu.
Scheitert der Wechsel nach begonnenem Dateiaustausch, stellt es den vorherigen
Stand aus dem Backup wieder her.

Nach einem erfolgreichen Upgrade prüft der lokale Installer die Installation.
Dazu im Installationsordner ausführen:

```bash
bash ./e3dc-setup --check
```

Weitere Details stehen in [Update](Update.md), [Backup](Backup.md) und
[Rollback](Rollback.md).
