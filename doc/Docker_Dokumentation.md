# E3DC-Control: Docker Installation & Betrieb

Veröffentlichte Images entstehen ausschließlich aus einem versionierten stabilen Release-Tag. `latest` verweist damit auf die zuletzt veröffentlichte stabile Version.

Der aktuelle Stable-Stand ist `v5.6.6`. Die Tags `latest`, `v5.6.6` und
`5.6.6` bezeichnen denselben Stable-Stand.

**Updates im Überblick:** Der Knopf **System Update** in der Weboberfläche und
das **Auto-Update** im Config-Editor geben dem optionalen Watchtower-Dienst das
Signal, das neue Image zu laden und den Container neu zu erstellen; der
Container selbst steuert den Docker-Daemon nie. Ohne Watchtower genügt auf dem
Host `sudo docker compose pull && sudo docker compose up -d`. Der Host-Helfer
`Installer/docker_compose_update.py` bleibt der geprüfte Weg mit automatischem
Rückfall. Einzelheiten stehen unter
[3. Updates: Weboberfläche, Host und Watchtower](#3-updates-weboberfläche-host-und-watchtower).

Der Knopf **System Update** steht ab 5.5.0 zur Verfügung. Das Update von 5.4.x auf 5.5.0 erfolgt
noch über den Host-Weg; ab dem nächsten Release genügt der Knopf. Die Schritte
stehen im Abschnitt 3 unter „Übergang von 5.4.x auf 5.5.0“.

Weiterhin enthalten sind die gemessene Phasenzahl fester E3DC-Wallboxen,
die korrigierte Zuteilung zwischen mehreren Ladepunkten und geschützte
Luxtronik-PV-Aufträge. Vor optionalem Wärmepumpen-PV-Boost das elektrische
Leistungsprofil und erlaubte Überbrückungskontingente im Config Editor prüfen.
Ältere Compose-Versionen dürfen bei bekannten Altvorlagen den Standardwert
`external: false` ausdrücklich ausgeben; externe Volumes werden dadurch nicht
freigegeben.

Seit 5.4.6 starten EMS-Python-Dienste mit dem eigenen unprivilegierten Konto
`e3dc-runtime`. Private Modelle und Prognosebelege werden vor dem Start geprüft
und übernommen. Der aktuelle Host-Updater ist auch für den Rückfall auf ältere
Root-Images erforderlich. Wer den Helfer verwendet, aktualisiert ihn vor dem
Upgrade, einschließlich einer gegebenenfalls direkt im Compose-Ordner
vorhandenen Kopie; ein neues Containerimage ersetzt diese Hostdatei nicht.
Zusätzlich steht eine ausdrücklich wählbare Bridge-Vorlage für kompatible
Named-Volume-Installationen bereit. Hostnetz bleibt Standard. Vor einem Wechsel
die unten beschriebenen Sicherungs-, Netzwerk- und Wallbox-Wartungshinweise
beachten. Einzelheiten stehen in den [Release Notes](../RELEASE_NOTES.md).

## Host-Helfer auf dem Docker-Host ausführen

Dieser Abschnitt betrifft den optionalen Host-Helfer. Der normale Updateweg
über die Weboberfläche benötigt ihn nicht.

**Alle Aufrufe von `Installer/docker_compose_update.py` gehören auf den
Docker-Host, nicht in eine Shell innerhalb des Containers.** Der Host ist der
Rechner bzw. das NAS, auf dem Docker und die verwendeten Compose-Dateien liegen.
Ein über `docker exec ... /bin/bash` geöffneter Container ist dafür der falsche
Arbeitsort. Wenn Du noch in dieser Shell bist, kehre mit `exit` zur Host-Shell
zurück. `sudo: command not found` im Container wird nicht durch Nachinstallieren
von `sudo` oder bloßes Weglassen von `sudo` behoben; der Helfer muss auf dem Host
laufen. Auch der Download und das Kopieren des Helfers erfolgen dort.

Den tatsächlich verwendeten Projektordner und Dateisatz auf dem Host ermitteln:

```bash
sudo docker inspect --type container --format 'Ordner={{index .Config.Labels "com.docker.compose.project.working_dir"}}{{println}}Dateien={{index .Config.Labels "com.docker.compose.project.config_files"}}' e3dc-control
```

Bei einem anderen Containernamen `e3dc-control` entsprechend ersetzen.
Den unter `Ordner=` ausgegebenen Pfad verwenden, beispielsweise:

```bash
E3DC_DOCKER_PATH="/absoluter/pfad/zum/compose-projekt"
cd "$E3DC_DOCKER_PATH"
```

Den Beispielpfad vorher durch die tatsächliche Ausgabe ersetzen. Fehlen die
Compose-Labels oder existieren die angegebenen Dateien nicht mehr, zuerst den
Startweg in der verwendeten Docker-/NAS-Verwaltung prüfen. Nicht ersatzweise
im Containerverzeichnis `/app/pi/Install` arbeiten oder eine neue Compose-Datei
über die vorhandene Konfiguration kopieren.

Unter `Dateien=` können mehrere Dateien stehen. Beim Update alle mit `-f`
in derselben Reihenfolge auswählen; Details stehen unter
[Eigene Compose-Dateien, OMV und mehrere Instanzen](#eigene-compose-dateien-omv-und-mehrere-instanzen).
Danach den aktuellen veröffentlichten Host-Helfer installieren und den passenden
Updateweg dieser Anleitung verwenden. Ein Download eines älteren, fest
angegebenen Tags liefert weiterhin dessen alten Helfer, auch nach einem
Image-Update. Für lokale Korrekturpakete gilt zuerst der unten beschriebene
zugehörige Übergang.

## Containerweiter Privilegienschutz und ältere Kernel

Die mitgelieferten Compose-Vorlagen begrenzen den gesamten E3DC-Container mit
`security_opt: [no-new-privileges:true]`. Der aktuelle Host-Updater ergänzt
den ausgewählten E3DC-Dienst bei Bedarf kontrolliert um diesen Schutz. Ein
zusätzliches `user:` ist dafür weder erforderlich noch zulässig. Eigene
Dateinamen, ausdrücklich gewählte Compose-Ergänzungen und weitere Dienste
sind unterstützt; geprüft wird der aufgelöste E3DC-Dienst. Hinweise dazu
stehen unter „Eigene Compose-Dateien, OMV und mehrere Instanzen“.

Auf älteren Kerneln, insbesondere Linux 4.4, fehlt das spätere
`NoNewPrivs`-Feld in `/proc/<pid>/status`. Die Laufzeit prüft dort zusätzlich
das Kernelbit direkt. Der Schutz muss bereits am gesamten Container anliegen,
damit sowohl der Startprozess als auch spätere Docker-exec- und
Healthcheck-Prozesse gebunden sind. Gruppen, UID und sämtliche
Capability-Felder werden weiterhin geprüft.

Installationen mit einem lokalen Korrekturimage und einer zusätzlichen
Compose-Datei benötigen vor dem normalen Update den zu diesem Korrekturpaket
gehörenden Übergang. Die zusätzliche Datei nicht blind entfernen und vorher
weder das gebundene Altimage noch den zur Rücknahme benötigten Helfer ersetzen.
Deren unveränderte Bindung wird für die kontrollierte Rücknahme benötigt.

### Wechsel vom lokalen Kernel-4.4-Korrekturpaket R2

Dieser Abschnitt gilt ausschließlich für das lokale Paket
`e3dc-feldfix-5.4.6b-k44-r2` mit seiner ursprünglichen Sicherung. Dessen
Rücknahme stellt das damals gebundene offizielle Image mit denselben fünf
Datenvolumes **gestoppt** wieder her. Erst danach übernimmt der aktuelle
Host-Updater den regulären Versionswechsel.

Bei beendeter Fahrzeugladung und ohne laufenden Phasenwechsel zuerst den
passenden Sicherungsordner einsetzen und die Rücknahme ausführen:

```bash
sudo python3 ./e3dc-feldfix-5.4.6b-k44-r2/feldfix.py zurueck \
  --compose-dir . \
  --backup-dir "/absoluter/pfad/zur/ursprünglichen-feldfix-sicherung"
```

**Vor diesem Schritt weder den alten Host-Helfer ersetzen noch ein neues Image
pullen.** Die Rücknahme prüft die ursprüngliche Image-ID, die fünf Volumes und
die Hashes von Compose, `.env`, Ergänzungsdatei und Helfer. Bei einer abweichenden
Bindung anhalten und die Abweichung prüfen; keine Prüfung umgehen. Die
zurückgestellte Altinstanz nicht manuell starten.

Nach bestätigter Rücknahme den neuen offiziellen Helfer herunterladen und
installieren, anschließend das Ziel ausdrücklich wählen:

```bash
curl -q -fsS --proto '=https' --tlsv1.2 \
  -o ./docker_compose_update-5.6.6.py \
  https://raw.githubusercontent.com/A9xxx/Install-E3DC-Control/v5.6.6/Installer/docker_compose_update.py
if [ ! -d ./Installer ]; then
  sudo install -d -m 0755 ./Installer
fi
sudo install -m 0644 ./docker_compose_update-5.6.6.py ./Installer/docker_compose_update.py
sudo python3 ./Installer/docker_compose_update.py \
  --compose-dir . --sudo --image-tag v5.6.6
```

Der aktuelle Helfer akzeptiert die gebundene gestoppte Altinstanz, ergänzt bei
bekannter Standardvorlage den containerweiten Privilegienschutz und erhält die
Volumezuordnung. Scheitert der Wechsel, wird eine bereits vorher gestoppte
Altinstanz beim Rückfall nicht unaufgefordert gestartet. Die ursprüngliche
Sicherung bis zur bestätigten Funktion der neuen Version behalten.

Seit 5.4.5a gibt es zusätzlich die rein lesende Anzeige eines frisch beobachteten
openWB-Fahrzeug-SoC samt Quelle und Alter. Ohne eindeutige Zuordnung zur
aktuellen Stecksession oder zum passenden Fahrzeugprofil entsteht daraus keine
Regelautorität; auch eine sichtbare Beobachtung sendet keinen Hardwarebefehl.
Die gebundene Recovery des Simple-Stable-Updaters betrifft ausschließlich den
Bare-Metal-Hostpfad. Der Container führt weiterhin weder Host-Updates noch
Docker-Daemon-Aktionen aus. Der Docker-Host-Helfer gibt einem Image-Pull
standardmäßig mindestens 900 Sekunden; die getrennte Health-Wartezeit bleibt
bei 300 Sekunden. Bei Zeitlimit oder Abbruch beendet er ausschließlich die
eigene gebundene Docker-/Compose-Clientprozessgruppe vollständig. Fremde
Aufrufe und der Docker-Daemon bleiben unangetastet.

5.4.5 enthält die zentralen Wallbox-Watt-, Quellen- und Aktorverträge, den
gruppenweiten Netz-Wh-Wächter sowie die kanonische Wallbox-Liveanzeige ohne
künstlichen Leistungs-Hold. Die rein lesende PV-Prognosediagnose wird in
Installationszentrale, Desktop- und Mobilansicht gemeinsam dargestellt. Der
Container trifft weiterhin keine Host-Update- oder Docker-Daemon-
Entscheidung; der korrigierte Worker-Abschluss betrifft den Bare-Metal-
Updatepfad.

5.4.4i enthält den gebundenen manuellen Fahrzeug-SoC und die korrigierten
Wallbox-Ausgangsverträge. Eine laufende Ladung in `PV-Kurve ruhig` bleibt bis
zum bestehenden Wh-Entscheid am physischen Mindeststrom; eine zentrale
Prioritäts- oder Schutz-Null bleibt am endgültigen Ausgang wirksam. EFY-
Herstellerautonomie und direkt kommandierbare Phasen werden getrennt
behandelt. Laufende flexible Verbraucher und bloße Startwünsche werden nicht
mehr als dieselbe Dauerlast bilanziert. Der locale-feste Web-/Bootstrap-
Updateeinstieg betrifft Bare Metal; Container führen weiterhin keine Host-
Updates oder Docker-Daemon-Aktionen aus.

5.4.4h korrigiert Startnachweis und Rückmeldung des Bare-Metal-Systemjobs.
Das Image enthält die dazugehörige kompatible Statusanzeige; Container führen
weiterhin keine Host-Updates oder Docker-Daemon-Aktionen aus.

5.4.4g enthält den verbesserten Update- und Backupweg, die korrigierten
openWB-Pro-Abläufe, die quellengebundene Fahrzeug-SoC-Wahrheit sowie die
parallele Standard- und Direktvermarktungsprognose. Der enthaltene Stand aus
5.4.4f umfasst weiterhin den korrigierten Start in `PV-Kurve ruhig`, die eindeutige
Wallboxanzahl sowie die präzisere Projektion von Speicherplan und
Direktvermarktungsaktion. Die vorhandenen Speicher-, Wallbox-,
Hausanschluss-, Fahrzeug- und Hardwaregrenzen bleiben wirksam. Die
Rechtenormalisierung der erhaltenen externen PV-Topologie und die Prüfung des
Live-Installationspfads als `www-data` betreffen den Bare-Metal-Ziel-Updater.
Installer-verwaltete System-Backup-Familien und Web-Sicherungen werden auf
jeweils drei Generationen begrenzt; persistente Docker-Volumes und fremde
Host-Backups werden dadurch nicht gelöscht. Eine bewusst zurückgesetzte
Matter-Kopplung wird über einen versionierten privaten Auftrag beim nächsten
Containerstart verarbeitet. Ein älteres Image ohne diesen Vertrag verbraucht
den Auftrag nicht.

5.4.4e korrigiert den Bare-Metal-Webupdatepfad für die produktive RAM-Disk und
den Rücklauf nach einem Projektionsfehler. Das Containerprodukt und seine
Regelungslogik entsprechen unverändert 5.4.4d.

5.4.4d enthält den gemeinsamen Produktstand mit bestätigten
Webaktionen, eindeutiger Bluelink-Konfigurationspriorität und der statischen,
phasenbezogenen Hausanschlussgrenze der Wallboxen. Der Bare-Metal-Updater
arbeitet weiterhin Git-unabhängig mit Vollbackup und kurzer Umschaltphase; der
Container selbst führt keine Host-Updates oder Docker-Daemon-Aktionen aus.

5.4.4c korrigiert ausschließlich den Update- und Reparaturpfad. Der direkte
Bare-Metal-Ziel-Updater ist unabhängig vom Nutzer-`.git`, arbeitet mit
Vollbackup, ruhender Daten-Nachsicherung und genau einem kurzen Dienststopp und
verwendet weder alten Finalizer noch Recovery-Bootblock. Das Containerprodukt
erhält gegenüber 5.4.4b keine neue EMS- oder Hardwarelogik.

5.4.4b erweitert den Host-Updater um die semantisch gebundene Migration der
veröffentlichten 5.3.2b-Compose-Struktur und der bekannten 5.4.2-Bestände. Die
vorhandenen Daten-, Log- und privaten Volumes bleiben erhalten. Vor dem Pull
werden DockerRootDir und mindestens 2 GiB freier Speicher geprüft. Der Helfer
führt bewusst weder `docker prune` noch eine Volume-Löschung aus; bei Platzmangel
nennt er die Diagnosebefehle. Image-ID, OCI-Version, Start, Healthcheck und zwei
stabile Laufzeitsnapshots müssen zum Ziel passen. Scheitert ein bereits
gestarteter Kandidat, werden Compose-Preimage und belegtes Ausgangsimage
wiederhergestellt. Der parentlose Rollback-Root `v5.3.2b` und sein
Policy-Digest bleiben unverändert.

Das 5.4.4b-Image enthält zugleich die freigegebenen Regelungsänderungen:
batterieneutraler PV-Überschuss und zusätzliche Pre-Dump-Entladung bleiben
getrennt, eine allein aktive openWB Pro kann mit 0,1 A regeln, laufende Ladung
wird während einer ausstehenden Phasenempfehlung gehalten und der
E3DC-Leistungsmesser für `wp_type = 6` weist Erzeugerwerte fail-closed ab.

5.4.4a vereinheitlicht ausschließlich den Bare-Metal-Updateeinstieg mit der
einzelnen Community-Datei `e3dc-update-bootstrap` und dem Aufruf
`sudo /bin/sh ./e3dc-update-bootstrap`. Dieser Host-Bootstrap gehört nicht in
den Containerlayer. Das Docker-Image erhält keine neue Updateautorität und
keinen zusätzlichen Hardwarepfad; EMS-, Direktvermarktungs-, Wallbox- und
Hardwarelogik entsprechen unverändert 5.4.4.

5.4.4 ist der konsolidierte Zielstand für heterogene Installationen. Der
root-eigene Web-Snapshot und die Normalisierung historischer Hostrechte oder
Units betreffen den Bare-Metal-Updatepfad. Das gemeinsame Produkt enthält
zugleich den korrigierten Wallbox-Fortschritt, die ausdrücklich gebundene
Netzladefreigabe, den WB-Entladungsschutz nur bei gemessener Fahrzeuglast und
die Anzeige genau eines effektiven Direktvermarktungsplans. Der Container
erhält dadurch keinen zusätzlichen Hardware- oder Updatepfad.

5.4.3s korrigiert ausschließlich den Bare-Metal-Download-Bootstrap: Der
administrative Root-Bootstrap legt einen wirklich fehlenden kanonischen
Backup-Root sicher an. Danach bleiben Backup-Prüfung, Dienststopp, Update,
Rechtesetzung, Dienststart und Healthprüfung unverändert. Containerinhalt,
EMS-, Direktvermarktungs-, Wallbox- und Hardwarelogik entsprechen 5.4.3r.

5.4.3r korrigiert ausschließlich den Bare-Metal-Download-Bootstrap: Ein
wirklich fehlender HA-Rollenanker darf erst nach verifiziertem Backup und
bestätigter Writer-Ruhe aus der ausdrücklich gebundenen Rolle und
Peer-Zuordnung erzeugt werden. Containerinhalt, EMS-Regelung und
Hardwareausgänge entsprechen unverändert 5.4.3q.

5.4.3q korrigiert ausschließlich den Bare-Metal-Download-Bootstrap: Dessen
Finalizer verwendet den absoluten Pfad `/usr/sbin/visudo`. Containerinhalt,
EMS-Regelung und Hardwareausgänge entsprechen unverändert 5.4.3p.

5.4.3p korrigiert ausschließlich den Bare-Metal-Download-Bootstrap: Die neue
`.git`-Fläche entsteht als der gebundene Installationsbenutzer. Containerinhalt,
EMS-Regelung und Hardwareausgänge entsprechen unverändert 5.4.3o.

5.4.3o ergänzt einen Bare-Metal-Rettungsbootstrap; dieser Host-Helfer gehört
nicht in den Containerlayer. Das Docker-Image enthält dagegen weiterhin den
gemeinsamen Ziel-Updater und den sicheren kandidatlosen passiven
Direktvermarktungs-Ladeblock. Die Änderung autorisiert keine zusätzliche
Speicheraktion.

5.4.3n ändert ausschließlich den nativen privilegierten Backup- und
Recoveryvertrag: Nur `/etc/e3dc-control/instance_role.json` wird mit
`root:www-data 0640` als Restorequelle akzeptiert; die private Backup-Payload
bleibt `root:root 0600`. Alle anderen privilegierten Pfade und abweichende
Metadaten bleiben streng fail-closed. Containerbetrieb, EMS-Regelung und
Hardwareausgänge entsprechen unverändert 5.4.3m.

E3DC-Control kann isoliert über **Docker** betrieben werden. Der Container kapselt die Anwendung; persistente Betriebsdaten liegen in den dafür vorgesehenen Volumes. Der Multi-Architektur-Support (`arm64`, `amd64`) deckt die vorgesehenen Plattformen ab. Docker benötigt dabei zwingend ein 64-Bit-Betriebssystem; `armhf`, `arm/v7` und andere 32-Bit-Installationen können das veröffentlichte Image nicht starten. Den Umzug der Volumes auf einen anderen Host beschreibt [Umzug auf neue Hardware](Umzug_neue_Hardware.md), Teil B.

Bei aktivierter Matter-Bridge startet der Container zuerst D-Bus und den
Bookworm-Avahi-Daemon, überwacht dessen Prozess und wartet begrenzt auf den
mDNS-Bereitschaftsnachweis. Erst danach wird die Matter-Bridge gestartet; ein
fehlender Discovery-Dienst lässt den Container absichtlich ungesund enden.
Der persistente Matter-Storage ist vom allgemeinen rekursiven Rechtepfad des
`data`-Volumes getrennt. Ein root-eigener Prüfer öffnet Elternkette, Root und
alle Einträge nofollow über Deskriptoren. Er akzeptiert ausschließlich
Verzeichnisse und reguläre Dateien mit genau einem Hardlink innerhalb derselben
Dateisystem- und Mountgrenze. Symlinks, Sonderdateien, Mehrfachidentitäten,
Rootaustausch oder Namensdrift beenden den Container vor dem Matter-Start.
Erst nach vollständiger Bindung setzt der Prüfer Eigentümer und Modi über die
geöffneten Deskriptoren auf `www-data:www-data`, `0700` beziehungsweise `0600`.
Unmittelbar vor dem Workerstart wird derselbe Root erneut gegen die beim Boot
gebundene Identität geprüft. Der Worker setzt als `www-data` vor Node.js
zusätzlich `umask 077`; dadurch bleiben auch während des Betriebs neu erzeugte
Fabric-, Endpoint-, Event- und Sessiondateien privat.

Ein über die Matter-Seite bestätigter Kopplungsreset schreibt ausschließlich
den privaten, versionierten Auftrag in das persistente Datenvolume und fordert
den vorgesehenen vollständigen Container-Neustart an. Vor dem Matter-Worker
verschiebt der root-eigene Wächter den gebundenen Storage atomar in die feste
private `.matter-storage-reset-quarantine`, leert sie iterativ und entfernt
Pairingdatei sowie Auftrag erst nach dem vollständigen Erfolgsbeweis. Bei einem
Zeitlimit oder Teilfehler bleibt der Auftrag erhalten und derselbe Ablauf kann
sicher wiederholt werden. Ein alter Wächter ohne die neue Fähigkeit führt
weiter nur seine bisherige Härtung aus. Vor jedem Reset läuft derselbe normale
Startup-Preflight: Nur ein vollständig bindbarer regulärer Baum darf dabei auf
den vorgesehenen Besitzer und die privaten Modi normalisiert werden. Der Reset
selbst repariert keine alten Rechte und erteilt keine Löschautorität für
Hardlinks, fremde Mounts, Symlinks, Sonderknoten, Rootaustausch oder
Identitätsdrift; diese Fälle bleiben unverändert fail-closed und erhalten eine
konkrete Reparaturmeldung.

Docker ist ausschließlich für eine eigenständige Instanz mit exakt
`ha_mode=off` freigegeben. HA-Master/-Slave und die read-only Shadow-Instanz
bleiben Bare-Metal-Betriebsarten; der Container bricht bei einer abweichenden
Konfiguration vor dem ersten Hardware-Writer ab. Beim ersten Start wird ein
persistenter Instanzrollenanker create-once auf exakt `off` projiziert; ein
späterer Widerspruch zwischen Anker und Konfiguration ist ebenfalls ein harter
Startabbruch. Für den Wechsel einer bereits
laufenden nativen Installation ist im Installer Menüpunkt **31 „Zu Docker
wechseln“** vorgesehen: Er stoppt zuerst Supervisoren und historische Dienste,
deaktiviert alle Produkt-Units und verlangt zwei stabile inaktive systemd- und
`/proc`-Snapshots. Manuell gestartete Hardware-Writer und Legacy-Screens
blockieren die Migration; der Installer beendet sie bewusst nicht. Erst danach
startet Compose. Menüpunkt 31 ist ausschließlich die erste
Bare-Metal-zu-Docker-Migration: Ein vorhandener E3DC-Container, eine vorhandene
Compose-Datei oder bereits verwaltete E3DC-Docker-Daten stoppen den Assistenten
vor der ersten Änderung. Ein bei diesem Erstversuch neu erzeugter Ziel- und
Compose-Baum wird bei einem Fehler nach verifiziertem Kandidatenstillstand auf
den zuvor fehlenden beziehungsweise leeren Zustand zurückgesetzt, sodass der
Assistent sauber wiederholt werden kann. Bestehende Docker-Installationen werden nur über den
unten dokumentierten Compose-Updateweg gepflegt. Die folgende manuelle Einrichtung ist für einen
frischen oder bereits ausschließlich containerisierten Host gedacht. Sie darf
nicht parallel zu einer nativen E3DC-Control-Installation gestartet werden.

---

## 1. Voraussetzungen & Einrichtung

### Schritt 1: Docker installieren
Prüfe zuerst die Paketarchitektur. Nur `amd64` und `arm64` sind freigegeben:

```bash
case "$(dpkg --print-architecture)" in
  amd64|arm64) ;;
  *) echo "E3DC-Control Docker benötigt ein 64-Bit-System mit amd64 oder arm64." >&2; exit 1 ;;
esac
```

Auf einem Raspberry Pi mit `armhf` oder `arm/v7` installierst du zuerst Raspberry Pi OS Bookworm 64-Bit neu. Falls Docker noch nicht auf deinem Raspberry Pi, NUC oder Ubuntu-System installiert ist, richte anschließend das offizielle Docker-APT-Repository mit eigenem Keyring ein:
```bash
if ! command -v docker >/dev/null 2>&1; then
  test ! -S /run/docker.sock
  if sudo test -e /var/lib/docker; then
    test -z "$(sudo find -P /var/lib/docker -mindepth 1 -maxdepth 1 -print -quit)" || {
      echo "Unbekannter Bestand unter /var/lib/docker; Installation abgebrochen." >&2
      exit 1
    }
  fi
fi
sudo apt-get update
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
. /etc/os-release
DOCKER_REPO=debian
DOCKER_CODENAME="${VERSION_CODENAME}"
if [ "${ID}" = "ubuntu" ] || echo "${ID_LIKE:-}" | grep -qw ubuntu; then
  DOCKER_REPO=ubuntu
  DOCKER_CODENAME="${UBUNTU_CODENAME:-$VERSION_CODENAME}"
fi
sudo curl -fsSL --proto '=https' --tlsv1.2 \
  "https://download.docker.com/linux/${DOCKER_REPO}/gpg" \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
printf 'Types: deb\nURIs: https://download.docker.com/linux/%s\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' \
  "$DOCKER_REPO" "$DOCKER_CODENAME" "$(dpkg --print-architecture)" | \
  sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
# Die Paketinstallation kann den Daemon bereits gestartet haben. Fremde
# Container und Volumes bleiben unberührt; nur bestehender E3DC-Control-Bestand
# blockiert die frische Installation und gehört in den Updateweg.
E3DC_CONTAINER_CONFLICTS="$(
  sudo docker container ls -a \
    --format '{{.Names}}|{{.Image}}|{{.Label "com.docker.compose.service"}}' |
  awk -F '|' '$1 == "e3dc-control" || $2 ~ /(^|\/)(install-)?e3dc-control([:@]|$)/ || $3 == "e3dc-control" {print $1 " (" $2 ")"}'
)"
test -z "$E3DC_CONTAINER_CONFLICTS" || {
  echo "E3DC-Control-Container besteht bereits: $E3DC_CONTAINER_CONFLICTS" >&2
  exit 1
}
E3DC_VOLUME_CONFLICTS="$(
  sudo docker volume ls --format '{{.Name}}' |
  awk '$0 ~ /(^|_)(e3dc_data|e3dc_logs|e3dc_ml|e3dc_forecast_evidence|e3dc_instance_role)$/'
)"
test -z "$E3DC_VOLUME_CONFLICTS" || {
  echo "Verwalteter E3DC-Docker-Datenbestand besteht bereits: $E3DC_VOLUME_CONFLICTS" >&2
  exit 1
}
sudo usermod -aG docker "$USER"
```
*(Melde dich danach einmal ab und wieder an, damit die Gruppenrechte aktiv werden)*

### Schritt 2: Verzeichnis vorbereiten
Der Repository-Checkout liefert die kanonische Compose-Datei und den
optionalen Host-Helfer. Der Anwendungscode selbst kommt im Normalfall
weiterhin aus dem veröffentlichten GHCR-Image.
```bash
export E3DC_DOCKER_PATH="/absoluter/pfad/zur/docker-installation"
git clone https://github.com/A9xxx/Install-E3DC-Control.git "$E3DC_DOCKER_PATH"
cd "$E3DC_DOCKER_PATH"
test -f ./docker-compose.yml
test -f ./Installer/docker_compose_update.py
```
Neue Systeme werden im Config-Editor eingerichtet. Fehlt bei einer
Bestandsanlage die V4-Konfiguration, bleibt die Weboberfläche fail-closed;
stelle dann zuerst ein geprüftes Backup administrativ wieder her.

### Schritt 3: Mitgelieferte `docker-compose.yml` verwenden

Die geklonte `docker-compose.yml` ist der kanonische Installationsweg. Lege sie
nicht noch einmal von Hand an und überschreibe sie nicht mit einem abweichenden
Beispiel. Prüfe vor dem ersten Start nur das aufgelöste Image:

```bash
sudo docker compose config --images e3dc-control
```

Ohne bewussten Pin muss genau
`ghcr.io/a9xxx/install-e3dc-control:latest` erscheinen. Die mitgelieferte
Standarddatei verwendet `network_mode: host`. Dadurch teilen sich Container
und Host den Netzwerkbereich; der Container bindet seine Ports direkt auf
dem Host. Das erhält die Kompatibilität mit Matter/mDNS und bestehenden
Konfigurationen, die einen MQTT-Broker über die Loopback-Adresse des Hosts
ansprechen. Ausgehende RSCP-, Modbus-TCP-, HTTP- und MQTT-Verbindungen
benötigen für sich genommen kein Hostnetz.

Das Docker-Engine-Log des Hauptcontainers ist damit auf drei Dateien zu je
10 MiB begrenzt. Diese Grenze gilt zusätzlich zu den getrennt persistierten
Produktlogs im Volume `e3dc_logs`. Im Image läuft dafür ein eigener, vom Healthcheck
überwachter Logrotate-Taktgeber: Er rotiert Produkt- und Apache-Logs ab 10 MiB,
hält sieben Generationen und meldet einen Rotationsfehler im Containerlog. Der
Container läuft weiter, der nächste Takt versucht es erneut. Fachliche Historien
und Backups gehören nicht zu dieser Rotation.

Die fünf persistenten Bereiche sind absichtlich nach Datenklasse und
Rechtevertrag getrennt:

| Bereich | Inhalt und Lebensdauer | Backup |
|---|---|---|
| `e3dc_data` | Konfiguration, SQLite-Historie, Betriebszustand und sichere Docker-Warmstartdaten | immer sichern |
| `e3dc_logs` | Laufzeitprotokolle sowie neu aufbaubare adaptive Auswertungsreihen | optional; Löschen setzt Support- und Auswertungshistorie zurück |
| `e3dc_ml` | privates lokales Lernmodell des Laufzeitkontos außerhalb des Webroots | empfohlen; ohne Backup ist ein neues Training aus der Historie nötig |
| `e3dc_forecast_evidence` | optionale private Prognosebelege des Laufzeitkontos mit rollierender Aufbewahrung bis zu 90 Tagen | optional; Verlust beeinflusst die Regelung nicht, setzt aber die Diagnosehistorie zurück |
| `e3dc_instance_role` | root-privater create-once-Anker für exakt `ha_mode=off`; überlebt Container-Recreates | auf demselben Docker-Host erhalten; nicht als Rollenanker auf einen anderen Host kopieren |

Die mitgelieferte Compose-Datei verwendet für alle fünf Bereiche benannte
Volumes. Eigene Bind-Mounts sind ebenfalls möglich; der Quickstart zeigt
bewusst die Standardform. Die vorhandenen Datenquellen beim Wechsel erhalten
und die Hinweise zu eigenen Compose-Dateien sowie zur Datensicherung beachten.
Die Ramdisk ist absichtlich flüchtig und gehört nicht ins Backup.

Vollständige Docker-Sicherungen werden auf dem Host bei gestopptem Container
von den benötigten Volumes erstellt. Dabei numerische Eigentümer und
Dateirechte erhalten, einschließlich UID/GID `991` und einer vorhandenen
privaten Modellquarantäne. Das allgemeine Vollbackup-Menü im Container setzt
weiterhin den administrativen Installationsbesitzer für den Modellstore
voraus und unterstützt diese getrennten Docker-Bestände nicht. Die geplante
Sicherung der Verbrauchshistorie durch den Aufgabenplaner bleibt verfügbar.
Nach einer Wiederherstellung zuerst das zugehörige aktuelle Runtime-Image
starten und dessen Datenmigration und Healthcheck prüfen.

Vor der Modusübernahme werden Datenordner und Konfigurationsdatei auf sichere
Eigentümer, Rechte und unveränderte Identität geprüft. Verknüpfte, für alle
beschreibbare oder über 4 MiB große Konfigurationsdateien werden abgewiesen.
Fehlt die Konfiguration beim Erststart, gilt der Standardmodus.

Für die Wurzel des Datenvolumes gilt der konfigurierte Datenschutzmodus:
`2770` im Standardmodus, `2775` im ausdrücklich gewählten Kompatibilitätsmodus.
Der Containerstart übernimmt diesen Modus auch für bestehende Volumes und
ergänzt bei sicheren Altbeständen gegebenenfalls das Setgid-Bit. Eigentümer,
Gruppe und vorhandene Modus-5-Anforderungsdateien werden vor der Anpassung
geprüft. Unsichere Eigentümer, Verknüpfungen oder für alle beschreibbare
Ordner bleiben ein Startabbruch. Diese Datenordnerprüfung gilt auch ohne
Wallbox; fehlende Anforderungsdateien sind zulässig und müssen nicht angelegt
werden.

Die aktuellen Dateien `pv_forecast.json` und `ml_prediction.json` sind
flüchtige Rechenergebnisse in der Ramdisk und werden neu erzeugt. Das Volume
`e3dc_forecast_evidence` enthält dagegen nicht die laufende Prognose, sondern
das optionale Diagnosearchiv mit einer rollierenden Aufbewahrung bis zu 90
Tagen.

`e3dc_ml` darf nicht einfach unter das heutige Web-`data` verschoben werden:
Der Datenbaum gehört dem Webbenutzer, während das verifizierte, serialisierte
Modell und die privaten Prognosebelege ausschließlich dem getrennten
Laufzeitkonto gehören. Der Webbenutzer erhält darauf keine Zugriffsrechte. Eine Reduktion auf nur `e3dc_data` und `e3dc_logs` würde unterschiedliche
Eigentümer-, Sicherheits-, Aufbewahrungs- und Backupverträge vermischen und
wird deshalb nicht unterstützt. Eine spätere Zusammenlegung privater Volumes
benötigt eine verifizierte Datenmigration samt Rechteprüfung und Rückfallweg.

**Synology / NAS mit belegtem Port 80:**
Wenn der Host Port 80 selbst abfängt oder auf die NAS-GUI umleitet, kannst du
den Apache-Port im Container per ENV setzen. Mit `network_mode: "host"` gibt es
kein Docker-`ports:`-Mapping; der Container bindet direkt auf dem Host-Port.

```yaml
environment:
  - TZ=Europe/Berlin
  - E3DC_WEB_PORT=8085
  # Optional, wenn nur eine bestimmte Host-IP genutzt werden soll:
  # - E3DC_WEB_BIND=192.0.2.20
```

Danach erreichst du E3DC-Control z.B. unter
`http://<NAS-IP>:8085/`. Der Synology Reverse Proxy kann dann auf diesen Port
weiterleiten. `E3DC_WEB_BIND` erwartet eine IP-Adresse der gewünschten
Schnittstelle, keinen Interface-Namen wie `eth0`.
Leitet der Reverse Proxy an `localhost` bzw. `127.0.0.1` weiter, muss er einen
vom Client mitgeschickten `CF-Connecting-IP`-Header überschreiben oder
entfernen, sonst lässt sich die PIN-Sperre umgehen; siehe
[API-Dokumentation](API_Documentation.md), Abschnitt „Sperre nach
Fehlversuchen“. Mit dem Ziel `<NAS-IP>:8085` ist das nicht nötig.

**Wichtig bei bestehenden Images:**
`docker compose up -d --wait --wait-timeout 300 e3dc-control` baut ein vorhandenes Image nicht automatisch neu und
zieht auch nicht zwingend die neueste Version. Wenn `E3DC_WEB_PORT` im Container
sichtbar ist, Apache aber trotzdem weiter auf `0.0.0.0:80` hört, läuft sehr
wahrscheinlich noch ein altes Image oder ein alter Container.

Erststart und Update auf dem Host im Compose-Projektverzeichnis:

```bash
cd "$E3DC_DOCKER_PATH"
sudo docker compose pull
sudo docker compose up -d
sudo docker compose logs --tail=80 e3dc-control
```

Damit anschließend der Knopf **System Update** und das Auto-Update der
Weboberfläche funktionieren, einmalig Watchtower freischalten; siehe
[3. Updates: Weboberfläche, Host und Watchtower](#3-updates-weboberfläche-host-und-watchtower).

Der geprüfte Weg mit automatischem Rückfall bleibt der Host-Helfer:

```bash
cd "$E3DC_DOCKER_PATH"
sudo python3 ./Installer/docker_compose_update.py --compose-dir . --sudo
sudo docker compose logs --tail=80 e3dc-control
```

Der Helfer zieht ausdrücklich das von Compose projizierte Image, bindet dessen
sha256-ID und OCI-Version vor dem Start und vergleicht damit die laufende
`VERSION`. Start-, Warte-, Health-, Snapshot- oder Versionsfehler führen immer
zu einem bestätigten Stopp des Kandidaten.

Der Image-Pull darf auf langsameren Raspberry-Pi-/SD-Systemen bis zu 900
Sekunden dauern. `--wait-timeout` kann Pull und Kandidatenstart weiter
verlängern, zum Beispiel mit `--wait-timeout 1800`; feste kurze
Docker-Informationsprüfungen behalten ihr eigenes Zeitlimit. Jeder gestartete
Docker-/Compose-Client läuft in einer eigenen Prozessgruppe. Bei Zeitlimit,
`SIGINT` oder `SIGTERM` beendet der Helfer ausschließlich diese Gruppe zuerst
mit `TERM`, nötigenfalls mit `KILL`, und sammelt das direkte Kind ein. Es gibt
keine pauschale Prozessnamensuche und keine Zusage über interne Arbeiten des
Docker-Daemons.

Fehlt `docker_compose_update.py` in einer älteren Docker-Installation, verwende
einen separaten frischen Checkout des veröffentlichten `main` als
Verwaltungsbaum. Starte daraus `Installer/docker_compose_update.py` und übergib
mit `--compose-dir` den bestehenden Projektpfad. Der Helfer erhält vorhandene
Daten-, Log-, ML-, Prognose- und Instanzrollenquellen. Fehlende erforderliche
private Volumes sowie `E3DC_CONTAINER_MODE=1` und `no-new-privileges:true`
werden nur im ausgewählten E3DC-Dienst ergänzt. Vorhandene Kommentare und
andere Dienste bleiben erhalten; die aufgelöste Compose-Konfiguration wird
vor und nach dem Dateiaustausch verglichen.

### Eigene Compose-Dateien, OMV und mehrere Instanzen

Eigene Dateinamen, Labels, Ressourcenlimits, Umgebungswerte und unabhängige
Zusatzdienste sind kein Grund für einen Updateabbruch. Dateiname, Projektname
und Zielservice lassen sich ausdrücklich wählen:

```bash
sudo python3 ./Installer/docker_compose_update.py \
  --compose-dir /srv/compose/energie \
  --compose-file anlage-a.yml \
  --project-name energie-a --service speicher-a --sudo
```

Bei mehreren Dateien jedes `--compose-file` in derselben Reihenfolge angeben,
mit der der bestehende Container erstellt wurde. Relative Dateipfade beziehen
sich auf `--compose-dir`; absolute Pfade sind ebenfalls möglich:

```bash
sudo python3 ./Installer/docker_compose_update.py \
  --compose-dir /srv/compose/energie \
  -f basis.yml -f eigene-ergaenzungen.yml \
  --project-name energie --service speicher-a --sudo
```

Ohne `-f` gilt weiterhin `docker-compose.yml`. Nicht ausgewählte zusätzliche
Compose-Dateien werden nicht automatisch hinzugezogen. Ausgewählte Dateien
können weiterhin beispielsweise `env_file` oder `extends` verwenden. Der Helfer ergänzt
notwendige Felder ausschließlich in der **letzten ausgewählten Datei**; zuvor
aufgelöste Werte der anderen Dienste und bestehende Mounts bleiben erhalten.
Für benötigte Ergänzungen normale YAML-Block-/Listenform verwenden. JSON als
Compose-Datei ist ebenfalls möglich. Eine komplexe, nicht sicher erweiterbare
Inline-Form wird vor dem Austausch mit einer konkreten Meldung angehalten.

Bei genau einem offiziellen E3DC-Dienst kann `--service` entfallen. Bei mehreren
E3DC-Diensten ist die Auswahl erforderlich. Das funktioniert sowohl mit mehreren
Diensten in einem Projekt als auch mit getrennten Projekten. Der Containername
darf abweichen oder von Compose vergeben werden. Projekt, Service, verwendeter
Dateisatz und reale Container-ID müssen zusammenpassen. Weitere Dienste werden
weder gestoppt noch durch `depends_on` beim Update oder Rückfall mitgestartet.

Ein bereits vorhandenes Default-Bridge- oder benanntes Bridge-Netz bleibt
inklusive veröffentlichter Ports erhalten. Bei älteren Konfigurationen ergänzt
der Helfer `E3DC_CONTAINER_NETWORK_MODE=bridge` und prüft Netztreiber,
Netzwerk-ID und Ports am bestehenden Container. Der später eingeführte
Bridge-Image-Marker wird einem bereits laufenden alten Image nicht rückwirkend
abverlangt; das neue Zielimage muss Bridge unterstützen. Ein Wechsel zwischen
Host- und Bridge-Netz gehört weiterhin in den gesonderten dokumentierten Ablauf.
Bei OMV dafür immer den vollständigen bisherigen Dateisatz einschließlich des
Overrides auswählen; eine Basisdatei allein belegt noch nicht die wirksame Topologie.
Wenn OMV Dateien neu erzeugt, die benötigten Ergänzungen auch in der dafür
maßgeblichen OMV-Konfiguration beibehalten.

Für zwei eigenständige Instanzen auf demselben Host getrennte Datenquellen,
Bridge-Netze und getrennte Portfreigaben verwenden. Unterschiedliche Webports
über `E3DC_WEB_PORT` allein reichen im gemeinsamen Hostnetz nicht aus, weil
die lokalen Dienste und Ports dort kollidieren können. Ein physischer
E3DC-Master/Slave-Verbund ist keine automatische Festlegung der Software-HA-Rolle;
die bestehende Rollen-Konfiguration nicht allein wegen des Updates ändern.

Jede eigene Instanz erhält von Anfang an einen festen Hostnamen, zum Beispiel
`hostname: energie-a` beziehungsweise `hostname: energie-b` im jeweiligen
Service. Der persistente Rollenanker ist an diesen Namen gebunden. Fehlt der
Eintrag bei einem vorhandenen Container, übernimmt der Helfer dessen bisherigen
internen Hostnamen unverändert in das letzte Override. Auch beim Rückfall bleibt
dieser Name erhalten; Ankerdateien werden dafür nicht gelöscht oder umgeschrieben.

Die fünf persistenten Bereiche dürfen gezielt mit eigenen Hostordnern eingebunden
werden, beispielsweise:

```yaml
volumes:
  - /srv/e3dc/instanz-a/data:/var/www/html/data
  - /srv/e3dc/instanz-a/logs:/var/www/html/logs
  - /srv/e3dc/instanz-a/ml:/var/lib/e3dc-control/ml
  - /srv/e3dc/instanz-a/forecast:/var/lib/e3dc-control/forecast-evidence
  - /srv/e3dc/instanz-a/role:/etc/e3dc-control
```

Auch lokale Named Volumes mit `driver_opts: {type: none, o: bind, device: ...}`
können ihre bestehende Ablage behalten. Die laufende Mountzuordnung wird geprüft;
ein Update tauscht keine vorhandene Datenquelle aus. Zwei eigenständige
E3DC-Dienste dürfen nicht dieselben persistenten Speicher benutzen.

Ein frisch erzeugter **leerer Datenordner** wird beim Containerstart gezielt
vorbereitet. Die UID/GID stammt aus dem Container und berücksichtigt damit dessen
User-Namespace. Ein gefüllter Ordner wird durch diese Erststartkorrektur weder
geleert noch pauschal rekursiv umgeschrieben. Nicht passende bestehende Rechte
werden mit Container-UID/GID, Modus und nächstem Prüfschritt gemeldet. Host-IDs
bei User-Namespace-Betrieb nicht aus Containerzahlen erraten; keine pauschale
`chmod 777`- oder rekursive Rechtekorrektur auf der gesamten Backupablage verwenden.
Die vorhandene inhaltserhaltende Image-Migration bleibt für den Wechsel zwischen
Root- und unprivilegiertem Betrieb zuständig.

Vorher bei gestopptem Zielcontainer alle benötigten Datenquellen mit numerischen
Eigentümern und Rechten sichern. **Der Host-Updater erstellt kein Vollbackup der
Nutzerdaten.** Er hält den Compose-Ausgangsstand für seine laufende Transaktion
und kann bei einem Startfehler die alte Compose-Datei und das gebundene Altimage
wiederherstellen. Bei einem Rückfall vor einen unprivilegierten Betrieb werden
private Modelle über den vorhandenen Offline-Migrationshelfer vorbereitet;
andere Datenbestände werden nicht aus einem alten Archiv überschrieben.

Ein weiterhin aktiver Watchtower darf nicht gleichzeitig denselben Zielcontainer
aktualisieren. Der Helfer prüft laufende Watchtower-Container gegen das
Enable-Label des Zielcontainers und bricht bei einer konkreten Konkurrenz ab.
Fremde Dienste werden nicht automatisch angehalten.
Sicherheitsrelevante Eingriffe wie ein eigener Entrypoint, ein überschreibendes
`user:`, zusätzliche Gerätefreigaben oder Produktpfade überlagernde Mounts
benötigen weiterhin eine fachliche Prüfung; harmlose Labels und Zusatzdienste
werden damit nicht gleichgesetzt.

### Imageauswahl

Ohne ausdrücklichen Tag verwendet der Helfer das Image des ausgewählten Dienstes.
Die mitgelieferte variable Zeile folgt ohne `E3DC_IMAGE_TAG` dem geprüften Stable-Tag
`latest`. Ein vorhandener fester Tag bleibt absichtlich bestehen.

`--image-tag v5.6.6` funktioniert auch bei einer fest eingetragenen OMV-Imagezeile.
Der Helfer schreibt diese Auswahl dauerhaft nur in das `image:`-Feld des
Zieldienstes. Die `.env` und das Image anderer E3DC-Dienste bleiben unverändert.
Bei einem gescheiterten Update wird die vorherige Zeile im Rahmen des verifizierten
Rückfalls wiederhergestellt. Soll die Instanz später wieder dem Stable-Kanal folgen, denselben Helfer mit
`--image-tag latest` aufrufen. Alternativ lässt sich bewusst die ursprüngliche
variable Form wieder einsetzen:

```yaml
image: "ghcr.io/a9xxx/install-e3dc-control:${E3DC_IMAGE_TAG:-latest}"
```

Vorher die Compose-Datei sichern und die Auswahl prüfen. Bei eigenen Dateien
und mehreren Diensten dieselben `-f`, `--project-name` und den Zielservice auch
für die lesende Compose-Ausgabe verwenden:

```bash
sudo docker compose config --images e3dc-control
```

Gezielte Rückfallversion:

Den Stable-Container `v5.6.6` auf den veröffentlichten Rollback-Root
`v5.3.2b` zurücksetzen:

```bash
(
  set -euo pipefail
  TAG=v5.3.2b
  cd "$E3DC_DOCKER_PATH"
  BACKUP_FILE="$PWD/e3dc-data-$(date +%Y%m%d-%H%M%S).tgz"
  sudo docker compose exec -T e3dc-control \
    tar czf - -C /var/www/html/data . > "$BACKUP_FILE"
  test -s "$BACKUP_FILE"
  sudo python3 ./Installer/docker_compose_update.py \
    --compose-dir . --sudo --image-tag "$TAG" \
    --legacy-no-healthcheck-version 5.3.2b
  sudo docker compose logs --tail=80 e3dc-control
)
```

Der Rückfall ist bewusst ein Host-Befehl: Der E3DC-Control-Container soll nicht
den Docker-Daemon des Hosts steuern. Die Weboberfläche kann deshalb die
passenden Befehle für den gewählten Tag anzeigen, aber sie führt sie im
Docker-Betrieb nicht selbst aus.

Beim Rückfall von einem Image mit dem Laufzeitkonto `e3dc-runtime` auf ein
älteres Root-Image ist der **aktuelle Host-Updater** zwingend. Er bestätigt
zuerst den Containerstillstand. Anschließend führt ein isolierter Helfer aus
der unveränderlich gebundenen neuen Image-ID die private Rückmigration und
die anschließende Root-Rechteprüfung aus. Der Helfer erhält ausschließlich die
beiden geprüften privaten Named Volumes, kein Netzwerk und keine EMS-Dienste.
Weitere laufende Nutzer dieser Volumes, fremde Volume-Treiber oder ungeprüfte
Volume-Optionen sperren den Rückfall. Dasselbe Verfahren gilt für den
automatischen Rückfall nach einem fehlgeschlagenen Start des neuen Images,
auch wenn dessen EMS-Dienste noch nie gesund waren.

Diese Rückmigration benötigt einen vorhandenen Runtime-Container im
Hostprofil. Aus dem Bridge-Betrieb zuerst nach dem unten beschriebenen
Netzwerk-Rückweg dieselbe aktuelle Runtime-Version im Hostprofil neu aufbauen
und den gesunden Start prüfen. Erst danach folgt der normale gebundene
Rückfall auf das ältere Root-Image. Netzwerkwechsel und Root-Downgrade dürfen
nicht durch einen direkten Start des Altimages zusammengezogen werden.

Modelldateien aus dem unprivilegierten Betrieb werden dabei unverändert im
privaten Unterordner `.root-rollback-models` archiviert und vom aktiven
Modellpfad entfernt. Das ältere Root-Image darf diese serialisierten Dateien
nicht laden; es trainiert bei Bedarf neu. Private Prognosebelege bleiben
inhaltlich erhalten. Eine fehlgeschlagene Migration oder Rechteprüfung
verhindert den Start des Altimages.

Entferne vor diesem Rückfall weder den vorhandenen Runtime-Container noch
seine lokale Image-ID. Sie liefern die geprüfte Quelle für die Rückmigration.
Ein Altimage-Erststart auf bereits vorhandenen privaten Volumes ohne diesen
Container ist gesperrt. Rohe `docker compose up`-/`run`-Aufrufe und ein älterer
Host-Updater führen diesen Schutzschritt nicht aus und sind dafür kein
unterstützter Rückfallweg. Falls der Container bereits entfernt wurde, stelle
zuerst das aktuelle Image mit Runtime-Unterstützung über den Host-Updater
wieder her und prüfe dessen gesunden Betrieb; danach folgt der reguläre
Root-Rückfall mit demselben aktuellen Updater. Der Hilfscontainer übernimmt keine Wallbox-Leases
aus dem Containerlayer; die unten beschriebene Grenze bei Container-Recreate
bleibt bestehen.

Der fest gebundene historische Rückfall-Root `v5.3.2b` enthält noch keinen
imagegebundenen Healthcheck. Nur für genau diesen Tag belegt der Rückfall daher
zwei identische laufende Container-Snapshots statt `healthy`. Ein aktuelles oder
künftiges Image ohne Healthcheck bleibt dagegen ein harter Fehler.

Das historische Image `v5.3.2b` installiert seine Matter-NPM-Abhängigkeiten
beim ersten Start nach, auch wenn Matter deaktiviert ist. Solange diese Pakete
nicht bereits installiert sind, benötigt der Start Zugriff auf die NPM-Paketquelle.
Ohne diese Voraussetzung kann der Container laufen, während die EMS-Dienste
noch auf die Installation warten. Prüfe nach diesem Rückfall deshalb zusätzlich
die erreichbare Weboberfläche und den tatsächlichen Dienststart.

Für einen dauerhaft festgehaltenen Tag wird derselbe Wert zusätzlich als
`E3DC_IMAGE_TAG=v5.3.2b` in einer vorhandenen `.env` ergänzt, ohne andere dort
gespeicherte Werte zu überschreiben.

Der Stand `v5.3.2b` ist selbst der Rollback-Root und verweist auf kein älteres
öffentliches Image. Die Befehle sind daher für den Rückfall von einem späteren
Stable-Image auf diesen Stand vorgesehen.

### Optionaler Entwickler-Selbstbau

Für normale Installationen bleibt das veröffentlichte GHCR-Image der
vorgesehene Weg. Ein lokaler Build benötigt den **vollständigen
Repository-Checkout**, weil `Dockerfile`, `entrypoint.sh` und der Quellbaum im
Build-Kontext liegen müssen.

Der Docker-Build normalisiert den kopierten Produktbaum unabhängig von den
Dateimodi des Host-Dateisystems auf root-eigene, für Gruppe und Andere nicht
schreibbare Pfade. Persistente Konfiguration, Logs, RAM-Disk und Matter-Storage
bleiben davon getrennt in den vorgesehenen Laufzeitverzeichnissen und Volumes.

Docker Compose ist nicht auf Images aus einer Registry beschränkt. Es kann ein
lokal gebautes Image direkt aus dem Docker-Daemon verwenden. Entscheidend ist,
dass der unter `image:` eingetragene Name exakt dem lokalen Tag entspricht.
Die normale Release-Compose bleibt dabei unverändert auf GHCR gebunden; der
lokale Image-Name wird über eine kleine Override-Datei gesetzt.

```bash
export E3DC_REPO_PATH="/absoluter/pfad/zum/repository-checkout"
git clone https://github.com/A9xxx/Install-E3DC-Control.git "$E3DC_REPO_PATH"
cd "$E3DC_REPO_PATH"
sudo docker build --pull -t e3dc-control:local .
```

Lege daneben eine Datei `docker-compose.local.yml` an:

```yaml
services:
  e3dc-control:
    image: "e3dc-control:local"
    pull_policy: never
```

Anschließend wird die normale Compose-Datei mit diesem lokalen Override
gestartet:

```bash
(
  set -euo pipefail
  E3DC_LOCAL_CANDIDATE_MAY_EXIST=0
  stop_local_candidate() {
    [ "$E3DC_LOCAL_CANDIDATE_MAY_EXIST" = 1 ] || return 0
    sudo docker compose \
      -f docker-compose.yml \
      -f docker-compose.local.yml \
      stop --timeout 30 e3dc-control || true
    STOPPED_SNAPSHOT_1="$(sudo docker compose \
      -f docker-compose.yml \
      -f docker-compose.local.yml \
      ps -q --status running e3dc-control)" || return 70
    sleep 1
    STOPPED_SNAPSHOT_2="$(sudo docker compose \
      -f docker-compose.yml \
      -f docker-compose.local.yml \
      ps -q --status running e3dc-control)" || return 70
    [ -z "$STOPPED_SNAPSHOT_1" ] && [ -z "$STOPPED_SNAPSHOT_2" ] || return 70
  }
  trap 'rc=$?; if ! stop_local_candidate; then exit 70; fi; exit "$rc"' ERR
  sudo docker compose \
    -f docker-compose.yml \
    -f docker-compose.local.yml \
    config --images e3dc-control
  E3DC_LOCAL_CANDIDATE_MAY_EXIST=1
  sudo docker compose \
    -f docker-compose.yml \
    -f docker-compose.local.yml \
    up -d --force-recreate --wait --wait-timeout 300 e3dc-control
  docker_health_snapshot() {
    sudo docker inspect e3dc-control --format '{{.Id}} {{.Image}} {{.RestartCount}} {{.State.StartedAt}} {{.State.Status}} {{.State.Health.Status}}'
  }
  HEALTH_SNAPSHOT_1="$(docker_health_snapshot)"
  sleep 2
  HEALTH_SNAPSHOT_2="$(docker_health_snapshot)"
  test "$HEALTH_SNAPSHOT_1" = "$HEALTH_SNAPSHOT_2"
  case "$HEALTH_SNAPSHOT_2" in
    *" running healthy") ;;
    *) echo "Container ist nicht stabil gesund: $HEALTH_SNAPSHOT_2" >&2; exit 1 ;;
  esac
  printf '%s\n' "$HEALTH_SNAPSHOT_2"
  E3DC_LOCAL_CANDIDATE_MAY_EXIST=0
  trap - ERR
)
```

`config --images` muss `e3dc-control:local` ausgeben.
`pull_policy: never` verhindert für diesen Entwicklerweg jeden Registry-Pull
und meldet einen Fehler, wenn das lokale Image fehlt. Soll das selbst gebaute
Image auf weiteren Hosts laufen, erhält es stattdessen einen vollständigen
privaten Registry-Namen, wird dorthin gepusht und unter demselben Namen in
`image:` eingetragen.

Ein bloßes `build: .` in einem ansonsten leeren Installationsordner ist
weiterhin unvollständig und wird nicht unterstützt. Der vollständige
Repository-Checkout muss der Build-Kontext sein.

Nach einem bewussten lokalen Build ist die Ausgabe von
`docker inspect e3dc-control --format
'Image={{.Image}} Created={{.Created}}'` ein guter Plausibilitätscheck: Das
`Created`-Datum muss zum gerade ausgeführten Build passen. Für normale
Installationen bleibt das fertige GitHub-Image der bequemere Weg. Ein lokaler
Build ist für Plattformen oder Anpassungen gedacht, die nicht vom fertigen
Image abgedeckt werden.

In der Ausgabe von `docker compose config` ist `volume: {}` bei benannten
Volumes normal. Docker verwaltet deren echten Hostpfad. Das gilt insbesondere
für `e3dc_ml`, `e3dc_forecast_evidence` und `e3dc_instance_role`; diese
privaten Datenklassen bleiben dadurch vom Webverzeichnis getrennt. Den Pfad siehst du bei Bedarf mit
`docker volume inspect <Compose-Projekt>_e3dc_forecast_evidence`.

Prüfen, ob der neue Entrypoint aktiv ist:

```bash
sudo docker exec e3dc-control sh -lc '
echo PORT=$E3DC_WEB_PORT BIND=$E3DC_WEB_BIND
grep -n "configure_apache_web_port" /usr/local/bin/entrypoint.sh /app/pi/Install/entrypoint.sh 2>/dev/null
grep -R "^[[:space:]]*Listen[[:space:]]" /etc/apache2/ports.conf /etc/apache2/conf-enabled /etc/apache2/sites-enabled 2>/dev/null
apache2ctl -S
'
```

Erwartung bei `E3DC_WEB_PORT=8085` und `E3DC_WEB_BIND=192.0.2.222`:

```text
Listen 192.0.2.222:8085
VirtualHost configuration:
192.0.2.222:8085 ...
```

Wenn das Dashboard danach erreichbar ist, aber oben `Warte auf E3DC...` zeigt,
ist der Webserver repariert und der nächste Schritt ist RSCP: Konfiguration
speichern, Container neu starten und dann Port/Anmeldung prüfen.

```bash
sudo docker compose restart e3dc-control
sudo docker exec e3dc-control sh -lc '
python3 - <<PY
import json, socket
cfg=json.load(open("/var/www/html/data/e3dc_v4.json"))
print("server_ip=", cfg.get("server_ip"))
print("server_port=", cfg.get("server_port", 5033))
print("e3dc_user gesetzt=", bool(cfg.get("e3dc_user")))
s=socket.create_connection((cfg["server_ip"], int(cfg.get("server_port") or 5033)), 5)
print("TCP 5033 OK")
s.close()
PY
/opt/venv/bin/python3 -I -B /usr/local/bin/e3dc-docker-runtime -- \
  /opt/venv/bin/python3 /app/pi/Install/Installer/e3dc_live.py --loops 1
'
```

Kommt `TCP 5033 OK`, aber `e3dc_live.py` liefert keine Daten, sind meist
Benutzer, Passwort oder AES-Passwort zu prüfen. Scheitert schon TCP, liegt es
an IP, Netzwerk, VLAN, Firewall oder daran, dass RSCP am E3DC nicht erreichbar
ist.

Wenn du nur den Port ändern willst, ist es oft robuster, `E3DC_WEB_BIND`
wegzulassen. Dann hört Apache auf allen Host-IP-Adressen auf dem gewählten
Port, z.B. `Listen 8085`.

### Schritt 4: Starten
Starte den Container im Hintergrund:
```bash
sudo python3 ./Installer/docker_compose_update.py --compose-dir . --sudo
sudo docker compose logs --tail=80 e3dc-control
```
Das System lädt nun das fertige Image aus dem Internet herunter, richtet den
Webserver, die RAM-Disk und die Python-Dienste ein. Bei einer frischen leeren
JSON-Konfiguration materialisiert der Konfigurationsassistent zuerst den
Standalone-Wert `ha_mode=off`. Meldet der Assistent keinen Erfolg oder bleibt
danach ein anderer HA-Modus stehen, startet kein Hardware-Writer und der
Container endet mit Fehler. Nach erfolgreichem Start erreichst du das Dashboard
über die IP-Adresse des Hosts.

---

## Optionaler Bridge-Betrieb

`docker-compose.bridge.yml` bietet einen ausdrücklich wählbaren Betrieb mit
eigenem Docker-Netz. Nur der Webport wird veröffentlicht. Der E3DC-WebSocket-Dienst ist seit
5.5.6 entfernt; externe Smart-Home-Systeme verwenden MQTT. Die Vorlage verwendet dieselben fünf Named
Volumes wie die Standarddatei. Installationen mit `./data`-/`./logs`-Bind-Mounts
dürfen sie nicht übernehmen, weil dadurch andere Datenbereiche gewählt würden.
Der automatische Installer und bestehende Installationen behalten Hostnetz.

Voraussetzung sind ein Image mit Bridge-Unterstützung und geroutete
Geräteadressen. Matter/mDNS, Link-Local-Ziele und MQTT über Host-Loopback sind
in diesem Betriebsweg nicht unterstützt. openWB mit HTTP-Secondary benötigt
eine explizite, aus dem LAN erreichbare `wb_openwb_parent_ip`. Die Startprüfung
verhindert bekannte unvereinbare Einstellungen vor Apache und den
EMS-Diensten. Sie prüft keine DNS-Auflösung oder tatsächliche Erreichbarkeit.

Im Bridge-Betrieb bleibt Apache intern auf Port 80. Ohne zusätzliche Angaben
ist die Oberfläche ausschließlich am Docker-Host über `127.0.0.1:8085`
erreichbar, beispielsweise für einen dortigen Reverse Proxy. Für direkten
LAN-Zugang setze in `.env` eine passende Host-IP und den gewünschten äußeren
Port, etwa `E3DC_PUBLISH_BIND=192.0.2.20` und `E3DC_PUBLISH_PORT=8085`.
`E3DC_WEB_BIND` bleibt im Container leer und `E3DC_WEB_PORT` bleibt `80`.

### Bewusster Wechsel und Rückfall

Verwende denselben Compose-Ordner und Projektnamen. Sichere vorher die
funktionierende `docker-compose.yml` als `docker-compose.host.bak`, die
vorhandene `.env` und die persistenten Daten. Halte den aktuell eingesetzten
versionierten Runtime-Image-Tag für den Rückweg fest, beispielsweise `v5.6.6`.
Ein älterer Root-Tag eignet sich nicht für diesen ersten Netzwerk-Rückweg.
Prüfe eine administrativ zugängliche Kopie der aktuellen
Konfiguration, ohne ihren Inhalt auszugeben:

```bash
python3 Installer/docker_network_preflight.py --config <Pfad-zur-e3dc_v4.json>
```

Nach erfolgreicher Prüfung in einem Wartungsfenster die laufende Instanz
stoppen und ausschließlich den gestoppten Hauptcontainer entfernen:

```bash
sudo docker compose --profile auto-update stop watchtower e3dc-control
sudo docker compose rm -f e3dc-control
cp -- docker-compose.bridge.yml docker-compose.yml
sudo docker compose config --images e3dc-control
sudo python3 Installer/docker_compose_update.py --compose-dir . --sudo
```

Die Named Volumes bleiben dabei erhalten. Verwende kein `down -v` oder
`volume rm`. Ein bestehender Hostcontainer wird unter der Bridge-Vorlage
abgewiesen; bloßes Stoppen genügt daher nicht. Der Host-Updater prüft vor dem
Start, dass Ziel- und gegebenenfalls Rückfallimage Bridge unterstützen. Für
den Netzwerkwechsel selbst den Host-Updater verwenden; direkte
`docker compose up`-Aufrufe und Watchtower umgehen dessen Imageprüfung. Nach
dem bestätigten Wechsel funktionieren Update-Knopf und Auto-Update auch im
Bridge-Betrieb: Watchtower liegt dann im gemeinsamen Compose-Netz und wird
unter `http://watchtower:8080` angesprochen.

Prüfe anschließend Webzugang, MQTT, frische RSCP-Livewerte und alle genutzten
MQTT-, Wallbox- und Wärmeanbindungen. Ein erfolgreicher Start allein bestätigt
noch nicht die Anlagenkommunikation. Beim ersten Wechsel ist der alte
Hostcontainer bereits entfernt; es gibt deshalb keinen automatischen
Rückfall auf ihn. Bei Problemen den Bridgecontainer wie oben stoppen und
entfernen, `docker-compose.host.bak` wieder als `docker-compose.yml` einsetzen
und die ursprüngliche `.env` wiederherstellen. Anschließend dieselbe aktuelle
Runtime-Version über den Host-Updater im Hostprofil neu aufbauen; einen
gegebenenfalls älteren Pin aus der wiederhergestellten `.env` dabei ausdrücklich
mit dem zuvor festgehaltenen Runtime-Tag übersteuern:

```bash
sudo python3 Installer/docker_compose_update.py --compose-dir . --sudo --image-tag <bisheriger-Runtime-Tag>
```

Erst nach dem bestätigten gesunden Start dieses Runtime-Containers kann ein
älteres Root-Image über den regulären Rückfallweg oben gewählt werden. Den
nun vorhandenen Runtime-Container und seine lokale Image-ID bis zum Abschluss
erhalten: Sie liefern die gebundene Quelle für die private Rückmigration.
Ein direkter Wechsel vom entfernten Bridgecontainer auf ein altes Root-Image
überspringt diesen Schutzschritt und ist nicht unterstützt.

Für spätere inkompatible Adress-, Matter- oder openWB-Typ-/Rollenänderungen
über die WebUI kehre zuerst kontrolliert zum Host-Betrieb zurück. Prüfe die
geänderte Konfiguration, bevor Du erneut Bridge wählst. Es gibt keine
fortlaufende Konfigurationssperre im Bridge-Container. Gewöhnliche Bedienung,
Zeitpläne und Sollwerte ohne Wechsel von Netzadressen, Gerätetypen oder Rollen
bleiben nutzbar. Ein Downgrade auf ein älteres Image ohne Bridge-Unterstützung
erfordert ebenfalls zuerst die Rückkehr zum Host-Betrieb.

## 2. Architektur & Unterschiede zur normalen Installation

Wenn E3DC-Control in Docker läuft, verhält es sich intern etwas anders als bei einer "Bare-Metal" Installation auf dem Raspberry Pi.

* **Keine Cronjobs:** Docker-Container haben von Haus aus keinen Aufgabenplaner (Cron). Diese Aufgabe übernimmt vollautomatisch der in Python geschriebene **Schedule & Notification Manager** (`notification_manager.py`). Er läuft im Hintergrund und triggert die Minutenspeicherung, Backups und Telegram-Nachrichten.
  E3DC-Control verwendet die gemeinsame Sperrdatei der Hintergrundaufzeichnung
  auch dann, wenn der Webserver sie zuerst angelegt hat.
* **Web-Updates über Watchtower:** Ein Container ist „immutable" (unveränderlich); der Update-Knopf tauscht deshalb keine Dateien im Container, sondern gibt Watchtower das Signal, das neue Image zu laden und den Container neu zu erstellen. Ohne eingerichteten Watchtower zeigt der Knopf die Host-Befehle. Das Auto-Update im Config-Editor nutzt denselben Weg zur eingestellten Uhrzeit.
* **Kein Systemd:** Befehle wie `systemctl restart e3dc` funktionieren im Container nicht. Wenn du den Dienst neu starten möchtest, startest du einfach den gesamten Container neu (siehe unten). Logs der Python-Dienste findest du unter `/var/www/html/logs/`.
* **Auto-Start:** Du benötigst keine Watchdogs oder Crontab-Einträge mehr, damit E3DC nach einem Stromausfall hochfährt. Der Parameter `restart: unless-stopped` in der `docker-compose.yml` sorgt dafür, dass Docker das System immer am Leben hält.
* **Optionaler Host-Watchdog:** Ein eingerichteter PiGuard erkennt den vorhandenen Container am festen Namen `e3dc-control`. Er startet ihn ausschließlich bei einem lesbar nachgewiesenen Hänger neu: Die konfigurierte Watchdog-Datei im Container ist über die bestehende Frist von etwa 18 Minuten veraltet oder die Livewerte stehen etwa 3 Minuten. Beide Datenquellen liest er mit kurzer Frist im laufenden Container. Alte Hostdateien lösen keinen Containerneustart aus. Fehlt der erkannte Container, ist er gestoppt oder sind seine Daten nicht lesbar, meldet er dies einmal je Ausfallepisode und startet nichts. Ein Neustartversuch erfolgt einmal je Hängerepisode; nur Exitcode 0 wird als „neu gestartet“ gemeldet. Abgestürzte Container behandelt die Docker-Policy `unless-stopped`, die einen bewussten Stopp respektiert.
* **Fail-fast-Supervision:** PID 1 überwacht Apache als echten Vordergrundprozess sowie alle gestarteten Python-/Node-Worker. Endet einer dieser Dauerprozesse nach der Readiness, beendet sich der Container ungleich null; die Docker-Restart-Policy startet anschließend den vollständigen, konsistenten Dienstsatz neu.
* **Web-Neustart:** Der Web-Endpunkt erzeugt ausschließlich ein inhaltlich und per Inode gebundenes Neustartflag. Der Notifier konsumiert genau dieses Flag und beendet sich ungleich null; `wait -n` in PID 1 beendet daraufhin den vollständigen Dienstsatz. Es gibt keinen wirkungslosen Prozessnamen- oder `systemctl`-Neustart im Container.
* **Imagegebundener Healthcheck:** Das Image prüft Apache, alle Pflichtprozesse und exakt die beim Boot aus der Konfiguration projizierten Zusatzdienste. Es liest dafür nur den PID-Namensraum, die root-gebundene Boot-Projektion und die Apache-Konfiguration; RSCP, Geräte und Aktoren werden nicht angesprochen. Die Hostbefehle verlangen anschließend zwei identische Snapshots derselben Container-, Image- und Startgeneration mit unverändert grünem Healthstatus.

### Web-Neustart überprüfen

E3DC-Control bestätigt in der Oberfläche die Annahme der Neustartanforderung.
Den Abschluss zeigt der Zustand des Containers auf dem Docker-Host.
Die folgende Abfrage vor der Anforderung und danach erneut ausführen:

```bash
sudo docker inspect --type container --format '{{.Id}} {{.Image}} {{.State.StartedAt}} {{.State.Pid}} {{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}-{{end}}' e3dc-control
```

Der Neustart ist bestätigt, wenn Container- und Image-ID gleich bleiben,
`StartedAt` neuer ist und der Container mit einer Prozess-ID größer als 0
`running healthy` meldet. Die Abfrage nach einigen Sekunden wiederholen.
Startzeit, Prozess-ID und Gesundheitsstatus müssen dann stabil sein.
Die Weboberfläche anschließend neu laden.

Bei unveränderter Startzeit ist die Ausführung noch unbestätigt. Meldet Docker
`starting`, den Start abwarten. Bei `unhealthy`, `exited` oder wiederholtem
`restarting` den Zustand mit `sudo docker compose ps -a` und den Start mit
`sudo docker compose logs --tail=100 e3dc-control` prüfen.

### Aktive Hintergrunddienste im Container

Die 18 EMS-Python-Dienste und die ML-Startaufträge laufen unter dem festen
Systemkonto `e3dc-runtime` mit UID/GID `991`, ohne Login und ohne
administrative Rechte. Die zusätzliche Gruppe `www-data` ermöglicht den
vorgesehenen Zugriff auf gemeinsame Konfigurations-, Ramdisk- und Logdateien.
Der Start entfernt sämtliche Linux-Capabilities und setzt `NoNewPrivs`;
Kindprozesse des Aufgabenplaners erben diese Einschränkungen. Das
Laufzeitkonto und seine Prozessrechte werden unabhängig von Webwerten und
Umgebungsangaben geprüft.

Initialisierung, PID 1, Apache-Master und Logrotation behalten ihre
administrative Rolle. Produktcode, Python-Venv, Starthelfer und Rollenanker
bleiben root-kontrolliert. Der Installationsbenutzer `root` in den
Pfadmetadaten bezeichnet weiterhin diesen administrativen Besitzer und
nicht die Prozessidentität der EMS-Dienste. Apache-PHP und die optionale
Matter-Bridge verwenden weiterhin ihren bisherigen Webbenutzer.

Vor dem ersten EMS-Start werden bekannte private Modell- und Diagnosebestände
auf das Laufzeitkonto migriert. Private Verzeichnisse bleiben `0700`, Dateien
`0600`; unklare Eigentümer, Verknüpfungen oder fremde Inhalte führen zum
Abbruch vor dem Workerstart. Die Prüfung ändert keine Anlagenkonfiguration
und lädt keine serialisierten Modelle. Ein zusätzliches `user:` in Compose
oder ein pauschales `USER` im Dockerfile wird weiterhin nicht unterstützt:
Der privilegierte Start muss erst die überprüften Daten- und Prozessverträge
vorbereiten. Ein Start mit Root-Rechten als Ersatz bei Fehlern ist
nicht vorgesehen.

Der imagegebundene Healthcheck prüft neben dem Dienstsatz die tatsächlichen
UIDs, GIDs, Gruppen, Capabilities und `NoNewPrivs` der EMS-Prozesse und ihrer
Kindprozesse. Ein laufender Prozess mit falschen Rechten gilt nicht als
gesunder EMS-Dienst. Der Web-Neustart funktioniert weiterhin über den
Notifier-Exit und den vollständigen Neustart durch PID 1; dafür erhält der
Notifier keine zusätzlichen Rechte.

### Rechtemodell und Rechteprüfung im Container

Der Container setzt seine Dateirechte bei jedem Start selbst. Sie weichen
bewusst vom Bare-Metal-Modell ab, in dem der Installationsbenutzer die
Laufzeitpfade und den Produktbaum besitzt:

| Pfad | Besitzer:Gruppe | Modus | Zweck |
|------|-----------------|-------|-------|
| `/app/pi/Install` samt `Installer/` und Wrappern | `root:root` | `0755` / `0644` | Unveränderlicher Produktcode; nur ein neues Image ändert ihn |
| `/var/www/html` | `root:www-data` | `0755` | Webroot, beim Start aus dem Produktbaum gefüllt |
| `/var/www/html/tmp`, `/var/www/html/ramdisk` | `www-data:www-data` | `2775` | Laufzeitdaten von Web und Diensten |
| `/var/www/html/logs` | `www-data:www-data` | `2775` | Protokolle; neue Dateien erben die Gruppe `www-data` und bleiben mit `0660` für den Webdienst lesbar |
| `/var/www/html/data` | `www-data:www-data` | `2770` (Kompatibilitätsmodus `2775`) | Persistente Daten, Konfiguration, Backups |
| `/var/www/html/data/e3dc_v4.json` | `www-data:www-data` (oder `root:www-data`) | `0660` (Kompatibilitätsmodus `0664`) | Konfiguration; der Webserver schreibt sie, die Dienste lesen sie über die Gruppe |

Die EMS-Dienste laufen als `e3dc-runtime` (UID 991) mit Zusatzgruppe
`www-data`; darüber lesen sie Konfiguration, RAM-Disk und Protokolle. Der
Konfigurationseditor bindet das Speichern im Container deshalb an den
Webbenutzer `www-data` als Schreiber, den root-kontrollierten Produktbaum und
das Laufzeitkonto in der Gruppe `www-data`; die Bare-Metal-Regel (Installations-
benutzer in `www-data`) bleibt außerhalb des Containers unverändert.

„Nur Rechte prüfen“ im Installationscenter verwendet im Container dieses
Erwartungsmodell. Die gewollten Container-Rechte erzeugen keine Befunde. Ein
Befund an einem Laufzeitpfad trägt die Klasse „Containerstart“: Der
Startvorgang setzt Besitzer, Gruppe und Modus der Laufzeitpfade neu, ein
Container-Neustart auf dem Docker-Host behebt ihn
(`sudo docker compose restart e3dc-control`, danach erneut prüfen). Befunde am
Produktbaum oder am Laufzeitkonto tragen die Klasse „Image prüfen“; sie werden
nur durch ein neu bezogenes Image behoben. Den Bare-Metal-Rechte-Launcher und
den vollständigen Systemabgleich gibt es im Container nicht; ein entsprechender
Hinweis entfällt.

Der private openWB-Pro-Steuerzustand liegt unter
`/var/lib/e3dc-control/runtime/private-control`. Vorhandene Zustände am
bisherigen Pfad `/root/.e3dc-control-state` werden vor dem Workerstart geprüft
und unter Erhalt des Inhalts übernommen. Beide Pfade liegen im beschreibbaren
Containerlayer: Ein Neustart desselben Containers erhält diese Zustände,
ein Entfernen oder Neuerstellen des Containers erhält sie nicht. Das war
bereits beim bisherigen Root-Pfad so. Auch der Hostbefehl
`--recreate-current` erstellt den Container neu; er ist deshalb kein
zustandserhaltender Prozessneustart. Führe solche Wartungsarbeiten bei
beendeter Fahrzeugladung und ohne laufende Phasen-/Steuerübergabe aus und
prüfe den Wiederanlauf. Eine Persistenz dieses privaten Steuerzustands über
Container-Recreates hinaus ist damit nicht zugesichert.

Auch die drei WP-Zustandsdateien (`heatpump_pv_energy_state.json`,
`heatpump_pv_command_state.json`, `heatpump_channel_owners.json`) liegen im
privaten Laufzeitordner und bleiben beim Neustart desselben Containers erhalten.
Zulässige temporäre Dateien des WP-Schreibers verhindern den Neustart ebenfalls
nicht. Beim Rückweg zum Root-Betrieb bleiben WP-Dateien im Laufzeitordner;
sie werden nicht in den bisherigen Steuerordner übertragen.

Meldet der Start `private_store_unknown_entry kind=control name=…`, enthält der
private Steuerordner einen nicht zugelassenen Eintrag. `kind` nennt die Art des
Speichers, `name` den auf 64 Zeichen begrenzten Dateinamen mit ersetzten
Sonderzeichen. Die EMS-Dienste bleiben zur Sicherheit gestoppt. Prüfe den
genannten Eintrag und seine Herkunft; lösche private Zustände nicht pauschal.

Folgende Python-Dienste startet die `entrypoint.sh`. Persistente Dienstlogs liegen unter `/var/www/html/logs/`; Einträge mit „Docker-Engine-Log“ erscheinen in `docker compose logs`:

| Dienst | Startbedingung | Log-Datei |
|--------|----------------|-----------|
| `energy_manager.py` | Wärmeintegration aktiviert und gültige Wärmequelle oder SG-Ready-Shelly konfiguriert | Docker-Engine-Log |
| `lux_live.py` | Wärmeintegration aktiviert, Typ Luxtronik und gültige Luxtronik-IP | `lux_live.log` |
| `idm_live.py` | Wärmeintegration aktiviert, Typ IDM und gültige IDM-IP | `idm_live.log` |
| `stiebel/stiebel_live.py` | Wärmeintegration aktiviert, Typ Stiebel Eltron ISG/WPM und gültige ISG-IP | `stiebel_live.log` |
| `dimplex/dimplex_live.py` | `luxtronik` aktiviert, `wp_type=5` und gültige `dimplex_ip` | `dimplex_live.log` |
| `climate_live.py` | Klimamessung aktiviert und gültige Zähler-IP | `climate_live.log` |
| `climate_control.py` | `climate_control_enable` explizit aktiviert | `climate_control.log` |
| `heizstab_manager.py` | Heizstab/Shelly als Wärmequelle konfiguriert | `heizstab_manager.log` |
| `wallbox_manager.py` | Native Wallbox aktiviert, Legacy-Wallbox aus und `wbmode=0` | Docker-Engine-Log |
| `e3dc_mqtt_hub.py` | Externer MQTT-Broker oder mindestens ein MQTT-Eingangstopic konfiguriert | Docker-Engine-Log |
| `bluelink_client.py` | Bluelink-Benutzer (`bluelink_user`) und Bluelink-Passwort (`bluelink_password`) konfiguriert | `bluelink_client.log` |
| `matter/matter_bridge.js` | Matter Bridge explizit aktiviert und Paket-/Lockdatei vorhanden | `matter_bridge.log` |
| `epex_manager.py` | Immer | Docker-Engine-Log |
| `Forecast/pv_forecast_service.py` | Immer | Docker-Engine-Log |
| `forecast_evidence_sidecar.py` | `forecast_diagnostics_enable` explizit aktiviert | Docker-Engine-Log |
| `storage_simulator.py` | Immer | Docker-Engine-Log |
| `storage_manager.py` | Immer | Docker-Engine-Log |
| `e3dc_live.py` | Immer | Docker-Engine-Log |
| `notification_manager.py` | Immer | `notification_manager.log` |

Für Stiebel Eltron ISG/WPM reicht im Docker-Betrieb nach dem Update auf ein
Image ab `5.0.4g`: Im Config-Editor unter **Peripherie › Verbraucher › Wärmepumpe** (früher „Smart Home & Verbrauchsprognose“)
den Schalter **WP-/Verbrauchslogging aktivieren**
einschalten, bei **Wärmepumpen Typ** **Stiebel Eltron ISG / WPM** wählen,
die **ISG IP-Adresse** eintragen und den Container neu starten. Der
Live-Treiber ist read-only; ein optionaler Shelly-Leistungsmesser wird
ebenfalls nur gelesen und schaltet kein Relais. Der Dienst startet automatisch
aus der `entrypoint.sh`.

> **Wichtig:** Wenn du ein Feature **nachträglich** im Config-Editor aktivierst (z.B. Wallbox Manager, Heizstab), muss der Container **einmal neugestartet** werden — erst dann wertet die `entrypoint.sh` die neue Einstellung aus und startet den Dienst!

---

### MQTT-Hub im Docker starten

Im Docker wird kein `systemctl` verwendet. Der MQTT-Hub ist daher nicht als
klassischer Linux-Dienst zu installieren. Er startet automatisch, sobald in der
E3DC-Control-Konfiguration ein MQTT-Broker eingetragen ist.

Ausnahme: Steht als Broker die Vorgabe `127.0.0.1` (oder `localhost`), startet
der Hub nur, wenn zusätzlich mindestens ein Eingangsthema eingetragen ist. Läuft
der Broker auf dem Docker-Host selbst, dessen Adresse im Heimnetz eintragen.

Vorgehen:

1. Im Config-Editor den Bereich **System › Schnittstellen (MQTT, Home Assistant, Matter)** öffnen.
2. Broker-IP/Host (`mqtt_hub_ip`) und bei Bedarf Port, Benutzer, Passwort und
   Topics eintragen.
3. Konfiguration speichern.
4. Den Container einmal neu starten:

```bash
cd "$E3DC_DOCKER_PATH"
sudo docker compose restart e3dc-control
```

Beim nächsten Start meldet der Container im Log:

```text
-> MQTT Hub aktiv.
```

Prüfen kannst du den Dienst so:

```bash
sudo docker logs e3dc-control | grep "MQTT Hub"
sudo docker exec e3dc-control tail -50 /var/www/html/logs/e3dc_mqtt_hub.log
```

Wenn der MQTT Explorer bereits Werte im Broker zeigt, ist der Broker erreichbar.
E3DC-Control liest diese Werte aber erst ein, wenn der MQTT-Hub im Container
läuft und die passenden Subscribe-Topics in der Config gesetzt sind. Der Hub
übernimmt nicht automatisch alle MQTT-Werte aus dem Broker.

---

## 3. Updates: Weboberfläche, Host und Watchtower

Der Container tauscht sein Image nie selbst und steuert den Docker-Daemon
nicht. Es gibt drei Wege, die sich gegenseitig nicht ausschließen:

| Weg | Wann | Was passiert |
|---|---|---|
| **System Update** in der Weboberfläche | Standard, sobald Watchtower eingerichtet ist | Der Knopf zeigt ein verfügbares Release und gibt Watchtower über dessen lokale HTTP-API das Signal. Watchtower lädt das Image, erstellt den Container mit unveränderter Konfiguration neu; die Oberfläche lädt nach dem Start neu. |
| **Auto-Update** im Config-Editor | Wer nicht selbst klicken will | Der Notifier gibt täglich zur eingestellten Uhrzeit dasselbe Signal. Gibt es kein neues Image, passiert nichts. |
| Host-Befehle | Ohne Watchtower, zur Kontrolle oder bei Problemen | `docker compose pull` und `docker compose up -d` im Compose-Ordner; der Host-Helfer ergänzt Platzprüfung, Healthcheck-Wartezeit und automatischen Rückfall. |

Die Host-Befehle im Compose-Ordner:

```bash
cd "$E3DC_DOCKER_PATH"
sudo docker compose pull
sudo docker compose up -d
sudo docker compose logs --tail=80 e3dc-control
```

Watchtower prüft Images nicht von sich aus: `WATCHTOWER_HTTP_API_PERIODIC_POLLS`
ist in der Vorlage auf `false` gesetzt. Ob und wann aktualisiert wird,
entscheidet ausschließlich die Einstellung in der Weboberfläche. Ein Pin
`E3DC_IMAGE_TAG=...` in `.env` wird respektiert: Watchtower vergleicht nur den
Tag, den der Container tatsächlich verwendet.

Der Knopf **System Update** aktualisiert nur Container, deren Image aus der Registry
(`ghcr.io/a9xxx/install-e3dc-control`) gezogen wurde. Ein selbst gebautes Image
wird von Watchtower nicht geprüft; dann gelten die Host-Befehle
`docker compose pull` / `up -d` bzw. der eigene Build.

### Watchtower einmalig freischalten

Auf dem Docker-Host im Compose-Ordner. Das Token verbindet beide Dienste; es
wird nie an den Browser ausgegeben. Der zweite Befehl legt es in `.env` an,
der dritte erstellt den Container damit neu, der vierte startet Watchtower:

```bash
cd "$E3DC_DOCKER_PATH"
printf 'E3DC_WATCHTOWER_API_TOKEN=%s\n' "$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')" >> .env
sudo docker compose up -d
sudo docker compose --profile auto-update up -d watchtower
```

Bestehende Installationen bringen zuvor die Compose-Datei auf den aktuellen
Stand. Wer die unveränderte mitgelieferte `docker-compose.yml` mit den fünf
benannten Volumes betreibt, aktualisiert den Checkout oder bezieht die Datei
neu; eigene Ergänzungen in `.env` bleiben erhalten.

Eine Compose-Datei aus der Docker-Einrichtung des Installers bindet Daten und
Logs als Ordner ein (`./data` und `./logs` unter `volumes:`). Sie darf nicht
durch die Vorlage ersetzt werden, weil der Container sonst mit leeren
benannten Volumes ohne Konfiguration startet. In diesem Fall sowie bei OMV,
eigenen Dateinamen oder eigenen Diensten die Änderungen in die maßgebliche
Datei übertragen:

- E3DC-Dienst: unter `environment:` `E3DC_WATCHTOWER_API_URL` und
  `E3DC_WATCHTOWER_API_TOKEN` wie in der Vorlage. Das Label
  `com.centurylinklabs.watchtower.enable` muss `true` ergeben. Ältere Dateien
  tragen `${E3DC_WATCHTOWER_ENABLE:-false}`; dann die Zeile wie in der Vorlage
  auf `${E3DC_WATCHTOWER_ENABLE:-true}` ändern. Sonst übergeht
  Watchtower den Container, weil er nur markierte Container aktualisiert
  (`WATCHTOWER_LABEL_ENABLE=true`), und der Knopf bleibt wirkungslos.
- Watchtower-Dienst: Image `ghcr.io/nicholas-fedor/watchtower:1`,
  `network_mode: host` und die `WATCHTOWER_HTTP_API_*`-Werte aus der Vorlage;
  die Zeilen `WATCHTOWER_POLL_INTERVAL` und `DOCKER_API_VERSION` entfallen.
  Ohne Hostnetz ist die nur auf `127.0.0.1` gebundene API für E3DC-Control
  nicht erreichbar, und der Knopf meldet „Watchtower ist nicht erreichbar“.
  Die Bridge-Vorlage `docker-compose.bridge.yml` verbindet beide Dienste
  stattdessen über ihr eigenes Docker-Netz
  (`E3DC_WATCHTOWER_API_URL=http://watchtower:8080`).
- Optional die RAM-Disk wie in der Vorlage auf `size=64M` anheben.

Die Vorlage verwendet den gepflegten Fork `ghcr.io/nicholas-fedor/watchtower:1`;
das ursprüngliche `containrrr/watchtower` ist seit Dezember 2025 archiviert.
Labels und Umgebungswerte sind kompatibel. Die HTTP-API liegt im Hostnetz nur
auf `127.0.0.1` (Port `E3DC_WATCHTOWER_API_PORT`, Standard `18080`) und verlangt
das Token; der Aufruf beschränkt sich per `image=`-Filter auf das E3DC-Image.
Watchtower benötigt für Pull und Neuerstellung den Docker-Socket des Hosts;
wer das nicht möchte, lässt das Profil aus und aktualisiert mit den
Host-Befehlen. Mit `E3DC_WATCHTOWER_ENABLE=false` in `.env` bleibt der
E3DC-Container auch bei laufendem Watchtower ausgenommen.

Ein Watchtower aus einer älteren Compose-Datei (Original-Image, tägliches
Polling) wird mit `sudo docker compose --profile auto-update up -d watchtower`
auf die neue Vorlage gebracht oder mit
`sudo docker compose --profile auto-update stop watchtower` und
`sudo docker compose --profile auto-update rm -f watchtower` entfernt.

### Übergang von 5.4.x auf 5.5.0

Der Knopf **System Update** steht ab 5.5.0 zur Verfügung. Das Update von 5.4.x auf 5.5.0 erfolgt
noch über den Host-Weg; ab dem nächsten Release genügt der Knopf. Eine
Docker-Installation mit 5.4.x zeigt grundsätzlich keinen Versionshinweis;
ihre Weboberfläche nennt höchstens die Host-Befehle.

1. Auf dem Docker-Host im Compose-Ordner die Compose-Datei auf den Stand
   dieses Release bringen, wie oben unter „Watchtower einmalig freischalten“
   beschrieben: die unveränderte mitgelieferte Datei ersetzen; eine vom
   Installer erzeugte Datei mit `./data`- und `./logs`-Ordnern sowie OMV- und
   eigene Dateien nicht ersetzen, sondern die Änderungen übertragen.
2. Einen festen Pin in `.env` gegebenenfalls bewusst auf `v5.6.6` ändern.
   Wer noch kein Watchtower-Token hat (`grep -c '^E3DC_WATCHTOWER_API_TOKEN=.' .env`
   zählt nicht leere Einträge, ohne das Token auszugeben; `0` bedeutet kein Eintrag), trägt es jetzt mit dem zweiten Befehl aus
   „Watchtower einmalig freischalten“ in `.env` ein. Dann erstellt der
   nächste Schritt den Container gleich mit Token, und eine zweite
   Neuerstellung entfällt.
3. Mit den Host-Befehlen `sudo docker compose pull` und
   `sudo docker compose up -d` aktualisieren. Wer den Host-Helfer verwendet,
   nimmt den Helfer aus diesem Release und stoppt einen laufenden Watchtower
   vorher.
4. Watchtower wie oben beschrieben einmalig freischalten. Steht das Token
   schon in `.env`, genügt der letzte Befehl
   `sudo docker compose --profile auto-update up -d watchtower`; das Token
   nicht ein zweites Mal anhängen.

Die neue Vorlage mountet die RAM-Disk mit 64 MB; ältere Compose-Dateien mit
32 MB meldet der Container beim Start als Hinweis.

### Ablauf und Grenzen

Nach dem Signal antwortet Watchtower sofort; Download und Neuerstellung laufen
im Hintergrund und dauern auf Raspberry Pi oder NAS einige Minuten. Regelung
und Weboberfläche sind während der Neuerstellung kurz nicht erreichbar;
Konfiguration, Historie und private Volumes bleiben erhalten. Die Oberfläche
wartet bis zu 25 Minuten auf die neue Version und lädt dann neu. Wallbox-
Steuerzustände im Containerlayer überleben eine Neuerstellung nicht; Updates
deshalb bei beendeter Fahrzeugladung anstoßen.

Startet das neue Image nicht, bleibt der Container in der Docker-Neustartschleife;
einen automatischen Rückfall gibt es auf diesem Weg nicht. Rückweg auf dem
Host: `E3DC_IMAGE_TAG=v5.5.0` (den bisherigen Tag) in `.env` setzen und
`sudo docker compose up -d` ausführen. Fehlerursachen zeigt
`sudo docker compose logs --tail=80 e3dc-control`, Watchtower selbst
`sudo docker logs --tail 50 watchtower`.

Watchtower entfernt nach erfolgreichem Wechsel das alte Image
(`WATCHTOWER_CLEANUP=true`); ein Rückfall zieht die gewünschte Version per Tag
(`E3DC_IMAGE_TAG`) neu. Nach einem Watchtower-Wechsel erstellt ein späteres
`docker compose up -d` den Container einmal neu (gleiches Image, Daten bleiben).

Beim Rückfall auf 5.4.x entfernt die Konfigurationsbereinigung der älteren
Version die in 5.5.0 neuen Einstellungen (u. a. Bluelink-Zugang,
Zusatzwechselrichter, Marktprofil, neue Wallbox-Phasenparameter). Die beim
Start angelegte Sicherung unter `data/config_backups/` enthält sie weiterhin;
nach einer erneuten Aktualisierung auf 5.5.0 die Werte dort nachsehen und neu
eintragen. Die Bluelink-Anbindung von 5.4.x benötigt ihren bisherigen
Refresh-Token, den 5.5.0 aus der Konfiguration entfernt hat; er steht in der
vor dieser Bereinigung angelegten Sicherung unter `data/config_backups/` und
muss nach dem Rückfall wieder eingetragen werden. Automatische Sicherungen in
diesem Ordner werden auf die 20 neuesten gekürzt; neue entstehen bei jedem
Containerstart und beim Speichern im Konfigurationseditor. Die benötigte
Sicherung deshalb rechtzeitig an einen anderen Ort kopieren: die mit dem
Refresh-Token direkt nach dem Update auf 5.5.0, die mit den neuen Werten
direkt nach dem Rückfall.

### Host-Helfer: geprüfter Weg mit automatischem Rückfall

```bash
cd "$E3DC_DOCKER_PATH"
sudo docker compose --profile auto-update stop watchtower
sudo python3 ./Installer/docker_compose_update.py --compose-dir . --sudo
sudo docker compose --profile auto-update up -d watchtower
sudo docker compose logs --tail=80 e3dc-control
```

Der Helfer aktualisiert Python/PHP-Code, Container-Startskript und Systempakete
nur innerhalb des von Compose projizierten Tags. Er bindet das gezogene Image
vor dem Start an sha256-ID und OCI-Version. `--wait` akzeptiert den Kandidaten
erst nach dem imagegebundenen Healthcheck; zwei identische Snapshots binden
zusätzlich Container-ID, Image-ID, Restart-Zähler, Startzeit, Dienstsatz und
Laufzeit-`VERSION`. Kann ein laufender Watchtower denselben Container ersetzen,
bricht der Helfer ab. Diesen Watchtower vor dem Helferaufruf selbst stoppen
(zum Beispiel `sudo docker compose --profile auto-update stop watchtower`).
Der Helfer stoppt Watchtower nicht selbst; unabhängige Zusatzdienste bleiben erhalten.
Nach erfolgreichem Helferlauf oder bestätigtem Rückfall den zuvor gestoppten Watchtower
wieder starten: `sudo docker compose --profile auto-update up -d watchtower`.
Bei eigenen Projekten dieselben Projekt- und Dateiauswahlargumente verwenden.

Ein vorhandener Container in einer von Docker bestätigten Neustartphase
(`restarting`) muss vor dem Update nicht manuell gestoppt werden. Der Helfer
bindet dann das alte Image über seine ID und OCI-Version und weist ausdrücklich
darauf hin, wenn dessen Laufzeit-`VERSION` gerade nicht gelesen werden kann.
Ein neuer Container oder ein Rückfall gilt weiterhin erst nach erfolgreichem
Healthcheck und stabiler Laufzeitprüfung als bestätigt.

Der Helfer braucht Docker Compose ab 2.17, weil er `up --wait-timeout` verwendet.
Ältere Stände lehnt er vor jeder Änderung mit klarer Meldung ab; der laufende
Container bleibt unverändert.

Vor dem `pull` verlangt der Helfer mindestens 2 GiB nachweisbaren freien Platz
im DockerRootDir. Schlägt die Prüfung oder das Entpacken mit Platzmangel fehl,
bleiben Altcontainer und Volumes erhalten; die Ausgabe nennt
`docker system df -v`, DockerRootDir und `df -h` als nächste Diagnose. Nach einem begonnenen
Kandidatenstart führt jeder Fehler zum verifizierten Stopp und zum gebundenen
Rückstart des vorherigen Images. Scheitert auch dieser Rückstart oder dessen
Prüfung, stoppt der Helfer zusätzlich den zugehörigen Rückfallcontainer. Dafür
prüft er erneut dessen Container- und Image-ID, Projekt und Mounts. Kann er die
Zuordnung oder den Stillstand nicht bestätigen, meldet er einen gesonderten
Sicherheitsfehler; fremde oder inzwischen veränderte Container bleiben unberührt.

Der Helfer ist Pflicht für 5.3.2b-Altbestände (Compose-Migration auf die fünf
Volumes) und für den Rückfall von einem Runtime-Image auf ein älteres
Root-Image; siehe „Gezielte Rückfallversion“. Er erhält den freigegebenen Tag
über `--image-tag`, bindet Image und Laufzeit und bestätigt bei einem Fehler
den Stillstand des Kandidaten. Der einzige vorgesehene öffentliche
Rollback-Root ist `ghcr.io/a9xxx/install-e3dc-control:v5.3.2b`; dieser Stand
selbst verweist auf kein älteres Image. `--image-tag` speichert die
ausgewählte Version im Zieldienst; `.env` bleibt unverändert.

---

## 4. Befehle & Fehlerbehebung (Troubleshooting)

Da du nicht mehr klassisch über die Linux-Konsole auf E3DC zugreifst, nutzt du nun Docker-Befehle, um das System zu steuern:

**Host-Updater meldet einen unsicheren Dateimodus der Compose-Datei**

Der Helfer akzeptiert keine Compose-Datei, die für die Gruppe oder andere
Benutzer schreibbar ist, etwa mit Modus `0777`. Prüfe die einzelne Datei im
tatsächlich mit `--compose-dir` verwendeten Verzeichnis und korrigiere dort
ihren Modus:

```bash
stat -c 'Modus=%a Eigentümer=%u Gruppe=%g Datei=%n' -- docker-compose.yml
sudo chmod 0644 -- docker-compose.yml
stat -c 'Modus=%a Eigentümer=%u Gruppe=%g Datei=%n' -- docker-compose.yml
```

Die Änderung betrifft ausschließlich diese Datei. Sie ersetzt weder die
Prüfung der Compose-Struktur noch eine erforderliche Volume-Migration. Bleibt
der gemeldete Modus trotz `chmod` unverändert, müssen die Dateirechte auf dem
Docker-Host beziehungsweise dessen Dateisystem geprüft werden.

**Weitere Parameter nicht gespeichert: „nicht sicher über die gemeinsame www-data-Gruppe gebunden“**

Das Anlegen oder Löschen unter „Weitere Parameter“ prüft die Bindung von
Webbenutzer, Installationsbesitz und Laufzeitkonto (siehe „Rechtemodell und
Rechteprüfung im Container“). Erscheint die Meldung, fehlt dem Laufzeitkonto
`e3dc-runtime` die Gruppe `www-data` oder der Webserver läuft nicht als
`www-data`. Container neu starten und im Installationscenter „Nur Rechte
prüfen“ ausführen; bleibt der Befund am Laufzeitkonto, das Image neu beziehen.
Das Speichern der regulären Editorfelder ist davon nicht betroffen.

**Konfiguration nicht gespeichert: `target_metadata_invalid`**

Die vorhandene `data/e3dc_v4.json` hat nicht den für das Speichern erwarteten
Dateimodus oder die erwartete Gruppe. Das kann bei übernommenen Datenvolumes
auftreten, obwohl die Datei für den Webserver schreibbar ist. Der Standardmodus
verwendet `0660`, der ausdrücklich gewählte Kompatibilitätsmodus `0664`, jeweils
mit Gruppe `www-data`. Auch Speichern ohne sichtbare Änderung kann eine neue
Datei erzeugen, etwa wenn Werte normalisiert oder Standardwerte ergänzt werden.

Der Containerstart gleicht den Modus einer bereits vorhandenen, sicher geprüften
Konfigurationsdatei an die gewählte Einstellung an. Eine Konfigurationsmigration
setzt und prüft Besitzer, Gruppe und Modus schon an der vorbereiteten Datei,
bevor sie die bisherige Konfiguration ersetzt. Im Container benötigt sie dafür
kein `sudo`. Fehlgeschlagene Rechteänderungen werden nicht als erfolgreicher
Speichervorgang bestätigt. Der erfolgreiche Containerstart und das erfolgreiche
Speichern in der Oberfläche sind getrennte Funktionsprüfungen.

**Dashboard im Terminal ansehen (E3DC Screen):**
*Da es keinen klassischen Linux `screen` mehr gibt, schaust du dir einfach den Live-Output des Containers an:*
```bash
sudo docker logs -f e3dc-control
```
*(Mit `Strg+C` beendest du die Ansicht, der Container läuft im Hintergrund weiter).*

**Einzelne Dienst-Logs ansehen:**
```bash
sudo docker exec e3dc-control tail -f /var/www/html/logs/wallbox_manager.log
sudo docker exec e3dc-control tail -f /var/www/html/logs/e3dc_live.log
```

**E3DC-Control komplett neu starten (inkl. Webserver und Diensten):**
```bash
cd "$E3DC_DOCKER_PATH"
sudo docker compose restart e3dc-control
```

**ML-Prognose fehlt (`ml_prediction.json` nicht vorhanden):**
`/var/www/html/ramdisk` ist im Docker absichtlich ein `tmpfs`. Nach jedem
Container-Neustart oder `--force-recreate` ist dieser Ordner leer und wird von
den Diensten neu befüllt. Die Datei `ml_prediction.json` ist kein persistenter
Bestandteil der Installation, sondern das temporäre Ergebnis von
`ml_predictor.py --predict`.

Der private Modellstore `/var/lib/e3dc-control/ml` wird ebenfalls nicht im Docker-Image
mitgeliefert. Er enthält ein lokales Lernmodell und wird erst aus den eigenen
Verlaufsdaten des jeweiligen Systems erzeugt. Bei einer frischen Installation
oder nach einem Wechsel von einer alten Host-Installation in ein neues Docker-
Volume kann das Training zunächst melden:

```text
Nicht genug Trainingsdaten: 0 Datensaetze (benoetigt: 50).
```

Das ist kein Docker- oder Rechtefehler. Es bedeutet nur, dass im neuen
persistent gemounteten `data`-Bereich noch keine verwertbare Historie für das
ML-Modell vorhanden ist. Der Storage Simulator nutzt in dieser Zeit automatisch
den konservativen Verbrauchs-Fallback.

Ab den neueren Images sichert der Entrypoint beim normalen Container-Stopp
wichtige Warmstartdaten aus der Ramdisk nach
`/var/www/html/data/docker_ramdisk_cache/` und spielt sie beim nächsten Start
wieder ein. Gesichert werden nur unkritische Prognose-, Preis- und
Verlaufsdaten, keine Steuerflags und keine Live-Schaltzustände. Dadurch bleibt
das Dashboard nach einem Rebuild schneller plausibel, während die Dienste die
Daten anschließend frisch nachrechnen.

Wichtig ist das persistente, separate Modell-Volume unter `/var/lib/e3dc-control/ml`.
Wenn `ml_predictor.py --predict` meldet `Kein Modell gefunden`, liegt das nicht
an `uid=33,gid=33` der Ramdisk, sondern daran, dass noch kein Modell trainiert
wurde oder das separate Modell-Volume nicht korrekt eingebunden ist. Ein altes
Web-Pickle unter `/var/www/html/data` wird nicht geladen oder übernommen.

Die PV-Prognosediagnose ist davon getrennt und standardmäßig ausgeschaltet.
Erst `forecast_diagnostics_enable=1` startet beim Containerstart den
niedrig priorisierten, rein lesenden Diagnosedienst. Seine Rohdatenbank liegt mit
0700-Verzeichnisrechten im separaten Volume
`/var/lib/e3dc-control/forecast-evidence`; das Webportal erhält nur eine kleine,
sanitierte Zusammenfassung in der Ramdisk. Nach dem Ein- oder Ausschalten ist
ein Containerneustart erforderlich. Bei `Aus` erfolgen weder
E3/DC-Historienabfrage noch Datenbankschreibzugriff.

Beim Wechsel zwischen Bare Metal und Docker wird diese private
Diagnosedatenbank bewusst nicht kopiert. Die Auswertung beginnt im jeweiligen
Laufzeitmodell mit einer neuen Vergleichshistorie; die Regelung ist davon nicht
betroffen. Das alte benannte Docker-Volume wird bei `docker compose down` ohne
`--volumes` nicht gelöscht.

Prüfung im Container:
```bash
sudo docker exec -it e3dc-control bash
ls -ld /var/www/html/ramdisk
ls -la /var/lib/e3dc-control/ml
/opt/venv/bin/python3 -I -B /usr/local/bin/e3dc-docker-runtime -- \
  /opt/venv/bin/python3 /app/pi/Install/Installer/ml_predictor.py --train
/opt/venv/bin/python3 -I -B /usr/local/bin/e3dc-docker-runtime -- \
  /opt/venv/bin/python3 /app/pi/Install/Installer/ml_predictor.py --model-ready
/opt/venv/bin/python3 -I -B /usr/local/bin/e3dc-docker-runtime -- \
  /opt/venv/bin/python3 /app/pi/Install/Installer/ml_predictor.py --predict
ls -l /var/www/html/ramdisk/ml_prediction.json
```

Der feste Launcher gibt vor jedem Python-Worker die Rootrechte an das
gebundene Laufzeitkonto ab. Das gilt auch für manuelles Training und
Diagnosebefehle aus einer Root-Shell. Moderne Modelldateien dürfen nicht durch
einen direkten Root-Aufruf von `ml_predictor.py` geladen werden.

Kommt beim Training `Nicht genug Trainingsdaten`, ist das bei neuen Systemen
normal. Der Storage Simulator nutzt dann automatisch den konservativen
Fallback, bis genug Historie vorhanden ist.

Wenn du prüfen möchtest, ob überhaupt neue Historie entsteht:

```bash
sudo docker exec e3dc-control ls -l /var/www/html/ramdisk/live_history.txt
sudo docker exec e3dc-control tail -5 /var/www/html/ramdisk/live_history.txt
sudo docker exec e3dc-control ls -l /var/www/html/data
```

Wachsen dort Live- oder Verlaufsdaten, einfach weiterlaufen lassen. Bleibt das
Training nach mehreren Tagen weiter bei `0 Datensaetze`, prüfe zuerst, ob dein
Docker-Volume bzw. Host-Mount für `/var/www/html/data` wirklich dauerhaft
erhalten bleibt.

### Watchtower-Umgebung in eigenen Compose-Dateien

Der Host-Helfer ergänzt ausschließlich fehlende `E3DC_WATCHTOWER_API_URL`- und
`E3DC_WATCHTOWER_API_TOKEN`-Einträge im E3DC-Dienst. Voraussetzung ist ein eindeutig
erkennbarer Watchtower im selben Compose-Projekt mit aktiver Update-HTTP-API und
einer erreichbaren Netzzuordnung wie in den Vorlagen. Im Hostnetz verwendet er
Loopback mit `${E3DC_WATCHTOWER_API_PORT:-18080}`, im gemeinsamen Bridge-Netz den Dienstnamen und API-Port.
Die Referenz wird nur übernommen, wenn ihre Auflösung zum Watchtower-Port passt.
Sonst wird der tatsächlich konfigurierte Port verwendet; bei unklarer Zuordnung
bleibt die optionale Ergänzung mit Hinweis aus. Fehler dieser Ergänzung verhindern
weder die übrigen nötigen Anpassungen noch einen angeforderten Image-Pin.
Bei gemeinsamer Portreferenz wirkt eine spätere Änderung in `.env` auf beide Dienste.
Das Token wird ausschließlich als `${E3DC_WATCHTOWER_API_TOKEN}` aus `.env` referenziert.
Es muss dort nicht leer eingetragen und vom Watchtower übernommen sein. Die im
Abschnitt zur Auto-Update-Einrichtung beschriebene Token-Erzeugung bleibt erforderlich.
Zur Prüfung nur die Anzahl ausgeben: `grep -c '^E3DC_WATCHTOWER_API_TOKEN=.' .env`;
ein Treffer ersetzt nicht die Prüfung einer leeren oder nur aus Anführungszeichen
bestehenden Zuweisung. Tokenwerte nicht in Supportausgaben kopieren.

Vorhandene Einträge bleiben erhalten, auch eigene URLs und leere Werte. Bei einem
leeren Eintrag gibt es einen Hinweis; die automatische Ergänzung bleibt dann aus.
Die optionale Vorlagenreferenz `${E3DC_WATCHTOWER_API_TOKEN:-}` zählt nicht als
leerer Eintrag. Eine vollständige, unveränderte Vorlage ohne Token erzeugt keinen
wiederkehrenden Hinweis. Ohne Watchtower-Dienst erscheint ebenfalls kein Hinweis.
Ohne passenden lokalen Dienst, bei externer Watchtower-Instanz, fehlendem Token oder
mehrdeutiger Dateizuordnung wird die Watchtower-Umgebung nicht verändert. Die URL
und Tokenreferenz dann anhand der tatsächlich verwendeten Topologie selbst einrichten.
Listen- und Mappingform sowie ein fehlender `environment:`-Block werden unterstützt.
YAML-Vererbung, mehrzeilige Werte und nicht leere Flussnotation werden mit Hinweis
unverändert belassen. Ein erneuter Lauf erzeugt keine weiteren Einträge.

Bei mehreren `-f` wird die Datei mit der eindeutigen Image-Definition des E3DC-Dienstes
verwendet; Schlüssel aus allen ausgewählten Dateien werden berücksichtigt. Ohne
Image-Definition muss genau eine Datei den Dienst nennen. Mehrere mögliche
Definitionsdateien erfordern eine manuelle Zuordnung. Andere erforderliche
Wartungsschritte des Host-Helfers bleiben von diesem Hinweis unberührt.

Vor dem atomaren Ersatz legt der Helfer neben der bearbeiteten Datei eine Sicherung
`<Compose-Dateiname>.e3dc-backup-<Zufallskennung>` an und nennt deren Pfad. Rechte und
Eigentümer bleiben erhalten. Er prüft den Kandidaten und danach die gespeicherte
Compose-Konfiguration. Scheitert die Nachprüfung, stellt er die Ausgangsbytes wieder
her. Zum manuellen Rückweg die genannte Sicherung über die betroffene Compose-Datei
zurückkopieren und mit denselben Projekt- und `-f`-Argumenten `docker compose config
--quiet` prüfen. Das setzt die Datei zurück; ein laufender Container übernimmt
Umgebungsänderungen erst beim erneuten Erstellen über den dokumentierten Host-Helfer.
Die Sicherung bis zum bestätigten erfolgreichen Update behalten.

Für ältere Installationen siehe auch [Übergang von 5.4.x auf 5.5.0](#übergang-von-54x-auf-550)
und [Watchtower einmalig freischalten](#watchtower-einmalig-freischalten).
Vorlagen bis 5.4.6d enthielten einen Watchtower ohne HTTP-API. Das alte Label
`${E3DC_WATCHTOWER_ENABLE:-false}` lässt den Update-Knopf ohne entsprechende
Umstellung wirkungslos. Die fehlenden Umgebungswerte allein reichen dafür nicht.
Ein vorhandener fremder Watchtower, etwa `containrrr/watchtower` für andere
Container, kann bleiben, wenn E3DC-Control dort über `WATCHTOWER_DISABLE_CONTAINERS`
ausgeschlossen wird. Dafür den tatsächlichen Containernamen verwenden.

Dieser Ausschluss erlaubt den Weiterbetrieb für andere Container. Der Host-Helfer
verlangt dennoch, dass ein laufender konkurrierender Watchtower während seines
Laufs pausiert; er wertet diesen Ausschluss derzeit nicht als Ausnahme aus.
Vor dem Helferlauf `sudo docker stop <Watchtower-Containername>` ausführen und
nach dessen Abschluss mit `sudo docker start <Watchtower-Containername>` wieder
starten. Den tatsächlichen Namen der fremden Watchtower-Instanz einsetzen.
