# Enterprise High Availability Cluster (HA)

E3DC-Control hält auf einem zweiten Raspberry Pi eine Sicherung der Konfiguration und der Betriebsdaten bereit und überwacht von dort den Kontakt zum Hauptrechner.

---

## 1. Architektur (Master / Slave)

Das Cluster-System basiert auf einer **Aktiv/Passiv (Master/Slave)** Architektur.

*   **Der Master (Aktiv):** Steuert im Normalfall die Anlage (E3DC und Wärmepumpe). Er sichert fortlaufend im Hintergrund seine Konfiguration, seine Ramdisk-Daten und die E3DC-Historie über das Netzwerk (`rsync` via `ssh`) auf den Slave.
*   **Der Slave (Standby):** Befindet sich im "Schlafmodus". Alle steuernden Dienste (wie `e3dc-storage-manager`, `e3dc-wallbox-manager` oder `energy_manager`) sind gestoppt. Er prüft regelmäßig die Erreichbarkeit des Hauptrechners per Ping und SSH.

---

## 2. Einrichtung (In 3 Schritten)

### Voraussetzungen
*   Zwei Raspberry Pis im selben Netzwerk.
*   Beide müssen statische IP-Adressen besitzen.
*   Auf beiden muss E3DC-Control vollständig installiert sein.

### Schritt 1: Zertifikatstausch (Installer)
Damit der Master seine Daten automatisch zum Slave kopieren kann, müssen sich die Geräte vertrauen.
Setze auf jedem System den zuvor geprüften absoluten Produktpfad als
`E3DC_INSTALL_PATH`.

1. Starte auf dem **Master** den Installer (`bash "$E3DC_INSTALL_PATH/e3dc-setup"`).
2. Wähle im Hauptmenü **`7) Expertenmenü`** und dort unter „Erweiterungen & Smart Home“ den Punkt **`49) High Availability (Cluster)`**.
3. Wähle die Rolle `1` (Master).
4. Gib die IP-Adresse des **Slaves** ein und bestätige das Passwort des Slaves. Das System tauscht nun die SSH-Keys aus.
5. Wiederhole den exakt gleichen Vorgang auf dem **Slave**, wähle dort aber Rolle `2` (Slave) und gib die IP des Masters ein.

### Schritt 2: Dashboard Kontrolle
Nach der Installation erscheint in der Web-Oberfläche beider Systeme ganz oben ein Cluster-Status-Schild. 
*   Auf dem Master steht grün `Master`, solange der Slave auf Ping antwortet, sonst rot `Slave offline!`. Grün bestätigt nur die Erreichbarkeit, nicht die letzte Datensicherung; fehlgeschlagene Sicherungen meldet das Journal von `e3dc-ha`.
*   E3DC-Control zeigt am Ersatzrechner bei bestätigtem Stillstand `[Standby]`. Das Dashboard kennzeichnet einen blockierten oder veralteten Status ausdrücklich.

---

## 3. Die Cluster-Ereignisse

### Kontaktverlust zum Hauptrechner

Der Ersatzrechner meldet einen erkannten Kontaktverlust zum Hauptrechner einmal je Unterbrechung und hält seine Steuerdienste auch nach einem Neustart gestoppt.

Bleibt der Ping ohne Antwort und meldet auch die SSH-Prüfung einen eindeutigen Verbindungsfehler, gibt E3DC-Control schon beim ersten erkannten Kontaktverlust die Meldung „Der Hauptrechner ist vom Ersatzrechner aus nicht erreichbar.“ aus. E3DC-Control meldet den Kontaktverlust im lokalen Log und über die eingerichteten Kanäle für Systemwarnungen. Telegram und Web-Push enthalten weder den Anlagennamen noch die lokale Adresse. Web-Push nutzt die Auswahl „Systemwarnungen“. Bei belegter Nichtzustellung wiederholt E3DC-Control den Versand für den betroffenen Kanal einmal, wenn die nächste Kontaktprüfung den Ausfall erneut bestätigt. Ein erfolgreicher Ping oder ein lesbarer Dienstzustand über SSH beendet die Unterbrechung. Bei einem Neustart des Meldedienstes kann E3DC-Control eine noch laufende Unterbrechung erneut melden.

### Rückkehr des Hauptrechners

E3DC-Control lässt die automatische Übernahme ausgesetzt. Der Hauptrechner steuert nach seiner Rückkehr, sobald er seine bestehende Schreibfreigabe fortsetzen oder den Stillstand der Steuerdienste am Ersatzrechner bestätigen kann. Danach setzt E3DC-Control die regelmäßige Datensicherung fort.

---

## 4. Konfiguration & Features

Der **Config Editor** zeigt im Bereich **System › Zweitsystem (Master/Slave, Shadow)** (früher „HA Master/Slave Cluster“) den Warm Standby und bietet das Sync-Intervall und „Auto-Recover“ zur Einstellung an. Der Installer hinterlegt Rolle und Partner im System. Das Rollenfeld im Config Editor zeigt die hinterlegte Rolle an.

### Konfiguration einspielen und Ersatzhardware
Import und Rollback behalten Rolle, Partner und Gerätenamen eines HA-Knotens bei; die HA-Rolle aus der Datei wird nicht übernommen. Maßgeblich für Ersatzhardware und Rollenwechsel ist die folgende Tabelle. Eine bestandene Rollenprüfung bestätigt weder laufende Dienste noch die tatsächliche Hardwaresteuerung. Die fertig zusammengeführte Konfiguration darf beim Import, Rollback und normalen Speichern höchstens **64 KiB (65.536 Byte)** groß sein, einschließlich Formatierung und abschließendem Zeilenumbruch. Größere Dateien würden die Dienste nicht lesen; deshalb wird das Speichern vor jeder Änderung abgelehnt.

### Rolle und Rollenanker

Vor jeder Änderung klären, welcher Knoten tatsächlich regelt. Ein ausgefallener oder nicht erreichbarer Partner ist **nicht** automatisch stillgelegt. Stilllegung bedeutet: keine Hardware-Schreibmöglichkeit und kein unkontrollierter Wiederanlauf, beispielsweise physisch ausgeschaltet und gegen Wiedereinschalten gesichert. Bei unklarer Zuständigkeit keine weitere Regelinstanz freigeben. Rolle oder Rollenanker nicht ändern, um eine Sperre zu umgehen – sonst könnten zwei Anlagen denselben Speicher regeln.

Der Installerweg **„7) Expertenmenü“ → „49) High Availability (Cluster)“** ist für Master/Slave vorgesehen. Er benötigt eine funktionierende SSH-Verbindung zum Partner und startet den HA-Dienst; er ist kein reiner Einstellungsdialog. Er bietet weder Shadow noch einen Rückbau auf `off` an. Ein Rollenwechsel erfordert eine bestätigte Stilllegung der bisherigen Steuerung.

| Situation | Sicherer Weg | Vorbedingung | Auf keinen Fall |
|---|---|---|---|
| Ersatzhardware für eine Einzelanlage | Altgerät stilllegen, Ersatz als Einzelanlage mit passender lokaler Rollenbindung einrichten, Sicherung importieren und Rollenprüfung sowie Betrieb getrennt kontrollieren. Schritt für Schritt: [Umzug auf neue Hardware](Umzug_neue_Hardware.md). | Kein alter Regler und kein aktiver HA-Partner für denselben Speicher; Gerätezuordnung geklärt. | Altes und neues Gerät gleichzeitig regeln lassen oder fremden Anker ungeprüft überschreiben. |
| Ersatz eines Masters bei laufendem Partner | Altmaster gegen Rückkehr sichern, aktuellen Owner feststellen. Ersatz ohne zusätzliche Hardwareautorität vorbereiten; Master/Slave über den Installer nur innerhalb einer geprüften Übergabe einrichten. Bei ungeklärter Übergabe Unterstützung im Forum anfragen. | Alter Master stillgelegt, Partner erreichbar, genau ein aktiver Owner und bestätigter Übergabeweg. | Ersatzmaster durch Dateiimport freigeben oder „Einzelbetrieb ohne HA“ wählen, während der Partner regelt. |
| Ersatz eines Slaves bei laufendem Master | Alten Slave gegen Rückkehr sichern, Ersatz über den Installer als Slave mit dem Master verbinden, Sicherung importieren und Standby prüfen. | Master eindeutig aktiv und per SSH erreichbar; Ersatz übernimmt nicht unkontrolliert. | Ersatz vorübergehend als Master oder Einzelanlage betreiben. |
| Partner ausgefallen oder unerreichbar | Netzpartition von Ausfall unterscheiden und alten Partner sicher stilllegen. Für den Wiederaufbau einen erreichbaren Partner oder einen gesondert geprüften Wiederherstellungsweg benötigen; derzeit kein geführter Weg ohne Partner, Unterstützung im Forum anfragen. | Rückkehr eines früheren Writers ausgeschlossen; einziger künftiger Owner festgelegt. | Nichterreichbarkeit als Stilllegung ansehen oder Partner-IP zur Umgehung leeren. |
| Anker fehlt | Herkunft und beabsichtigte Rolle prüfen. Nur bei eindeutiger Rollenbindung kann eine bewusst freigegebene Systemreparatur den Anker neu binden; danach Rolle, Peer, Host und Zulassung prüfen. | Widerspruchsfreie Rollenquellen, kein zweiter Writer; Reparaturumfang akzeptiert. | Fehlenden Anker automatisch als Einzelanlage deuten oder `off` erzwingen. |
| Anker beschädigt | Schaden und Rollenquellen prüfen; Reparatur nur bei rekonstruierbarer Rolle und bekanntem Owner. Bei Widerspruch Unterstützung im Forum anfragen. | Rolle unabhängig vom beschädigten Anker belegt. | Inhalt als „keine HA-Rolle“ behandeln oder bis zum grünen Status Rollen raten. |
| Anker unlesbar | Ursache (Leserechte, Dateiform, Eigentümer oder Beschädigung) prüfen lassen; Rolle und Owner unverändert lassen. | Geklärte Ursache und sichere Rollenbindung. | Datei löschen, allgemein schreibbar machen oder Schutzrechte absenken. |
| Anker von anderem Gerät | Herkunft des Mediums klären; bei Umbenennung oder Ersatz die Rückkehr des Ursprungsgeräts ausschließen. Neue Rollenbindung nur nach geklärter Gerätezuordnung. | Altgerät und möglicher HA-Partner berücksichtigt; kein paralleler Writer. | Reparatur einer Kopie einer weiterlaufenden Anlage als Standardweg nutzen. |
| Rollenfeld und Rollenanker widersprechen sich | Quellen und tatsächlichen Owner abgleichen; derzeit kein allgemeiner geführter Korrekturweg, Unterstützung im Forum anfragen. | Eindeutige Zielrolle, Gerätezuordnung und sicherer Übergabeweg. | Rollenfeld oder Anker nur ändern, damit die Sperre verschwindet. |
| Shadow einrichten | Separaten Bare-Metal-Snapshotpfad gemäß Shadow-Dokumentation einrichten. Für einen nicht belegten Rollenankerwechsel gibt es derzeit keinen geführten Weg; Unterstützung im Forum anfragen. | Aktive Anlage alleiniger Hardwareowner; keine aktiven Writer auf der Shadow. | Menü 49 als Shadow-Installer ansehen oder Shadow bei Partnerausfall aktivieren. |
| Rückkehr vom HA-Paar zur Einzelanlage | Anderen Knoten dauerhaft stilllegen; HA-Dienst, Rolle und Anker innerhalb eines geprüften Rückbaus konsistent umstellen. Derzeit kein geführter Rückbauweg; Unterstützung im Forum anfragen. | Kein Wiederanlauf des anderen Knotens; HA-Lease und Dienste berücksichtigt. | Das Importkästchen als HA-Deinstallation verwenden oder nur Rolle/Peer ändern. |
| HA-Sicherung für Einzelbetrieb importieren | Erst anderen Knoten des früheren Paars und ersetztes Altgerät sicher stilllegen. Nur im angebotenen Sonderfall „Für Einzelbetrieb ohne HA importieren/wiederherstellen“ bestätigen; Rollenprüfung danach beachten. | Wirklich Einzelbetrieb beabsichtigt; alle konkurrierenden Writer ausgeschlossen. | Kästchen für ein weiter betriebenes HA-Paar nutzen oder als Ankerreparatur ansehen. |
| Docker-Ziel mit HA-/Shadow-Sicherung | Docker nur mit `ha_mode=off`; Master/Slave/Shadow benötigen Bare Metal. Einzelimport nur mit den obigen Stilllegungsbedingungen und unveränderten Importgates. | Kein parallel steuernder Hostprozess oder Container. | Sperren umgehen oder einen zusätzlichen Container als passiven Ersatz annehmen. |

**„System reparieren“ ist kein reiner Ankerknopf:** Die Aktion umfasst Backup, Stable-Abgleich, Rechteänderungen und Dienstneustarts. Bei fremdem oder widersprüchlichem Anker ist sie keine allgemeine Reparaturempfehlung. Eine Kartenkopie kann den alten Hostnamen behalten; „Anker passt“ allein schließt einen parallelen Klon nicht aus.

Das nicht vorausgewählte Kästchen bestätigt den **anderen Knoten des früheren HA-Paars**, nicht das gerade ersetzte Altgerät. Ist dieser Knoten aktiv, vorübergehend ausgeschaltet oder nur unerreichbar, darfst du es nicht verwenden. Auch das ersetzte Gerät darf nicht weiterregeln. Die Bestätigung schaltet kein Gerät ab und repariert keinen Rollenanker.

### Smart Config-Sync (Schutz vor Split-Brain)
Änderungen am Master im Config-Editor (zum Beispiel ein neues Preislimit) überträgt E3DC-Control **automatisch** mit der nächsten Datensicherung auf den Slave. Den Abstand legt „Sync-Intervall (Min)“ fest; Standard sind 60 Minuten.
*Die Intelligenz:* Das System überträgt nur generelle Einstellungen. Die Cluster-spezifischen Variablen (Rolle, IP-Adresse) des Slaves werden bei der Synchronisation geschützt, um ein Chaos (Split-Brain-Syndrom) zu verhindern.

Konfigurations- und Matter-Geheimnisse bleiben lokal pro Knoten. Der Master
stellt für den Slave nur eine gefilterte Konfiguration ohne Passwörter,
API-Tokens, private Schlüssel und `web_pin` bereit; der Slave mischt seine
eigenen lokalen Werte wieder ein. Bei einem separat freigegebenen Rollenwechsel
verwendet E3DC-Control die Zugangsdaten und die Web-PIN, die auf dem jeweiligen
Rechner lokal hinterlegt sind.

Folgende Pfade werden weder per Push noch Pull übertragen und von der
allgemeinen Rechteprojektion nicht verändert:

- `ramdisk/matter_pairing.json` einschließlich der temporären Schreibdatei,
- `ramdisk/e3dc_config_cache.json` einschließlich seiner atomaren
  Schreibdatei `.e3dc_config_cache.*`,
- `data/matter-storage`,
- `data/config_backups`,
- `data/e3dc.config.txt`,
- `data/e3dc_v4.json.tmp`, `data/e3dc_v4.json.bak*` und die atomaren
  Schreibdateien `data/.e3dc_v4_*`,
- `ramdisk/rule_calm_analysis.json`, `ramdisk/watchdog.update_pause` und
  `ramdisk/watchdog.update_grace`,
- `data/.wallbox_plan_jobs`.

Der V4-Laufzeitcache enthält eine Projektion der Konfiguration und folgt deren
Schutzmodus: `0660` im Standardmodus oder `0664` im ausdrücklich gewählten
Kompatibilitätsmodus. Matter-Fabric, Pairingdatei und Commissioning-Zugangsdaten
bleiben ebenfalls knotenlokal. Eine Matter-Kopplung bleibt bei Updates
desselben Knotens erhalten; ein Standby-Knoten muss bei Bedarf separat
gekoppelt werden.

Reguläre synchronisierte Daten behalten den gemeinsamen HA-Vertrag. Dazu
gehört bewusst auch `data/e3dc_stats.db` einschließlich gespeicherter
WebPush-Abonnements. Die Aussage „knotenlokal“ gilt daher ausdrücklich für
Konfigurations- und Matter-Geheimnisse, nicht pauschal für jede Datei mit
Zugangsdatencharakter. Kurzlebige atomare Schreibdateien der Wallbox-
Sessionaggregation und der Live-JSON-Projektion werden ebenfalls nicht
übertragen oder umgehärtet; ihre regulären Zielartefakte bleiben Teil des
HA-Abgleichs. Die Pull-Härtung folgt keinen Symlinks und überschreitet keine
Dateisystemgrenze.

> **Wichtig für bestehende HA-Installationen:** Der Abgleich arbeitet ohne
> `--delete`. Neue Ausschlüsse verhindern weitere Übertragungen, entfernen aber
> keine bereits auf den Partner kopierten Dateien. Wenn HA schon vor 5.4.3i
> aktiv war, prüfe beide Knoten auf alte Kopien. Entferne sie erst nach klarer
> Zuordnung und Sicherung des weiterhin benötigten Originals. Waren
> Konfigurations- oder Matter-Geheimnisse auf dem jeweils anderen Knoten
> vorhanden, rotiere die betroffenen Zugangsdaten beziehungsweise die Web-PIN
> und kopple Matter bei Bedarf neu.

### Auto-Failover

E3DC-Control betreibt den Ersatzrechner im Warm Standby. Bei „Auto-Failover aus“ bleiben seine Steuerdienste auch bei fehlendem Kontakt und nach einem lokalen Neustart gestoppt. Bereits gespeicherte Einstellungen für „Auto-Failover“ und das Ausfall-Timeout bleiben erhalten. Die automatische Übernahme ist auch bei eingeschalteter Einstellung ausgesetzt. Bei einem unerreichbaren Hauptrechner bricht der Installer den Rollenwechsel ab. Die Tabelle unter „Rolle und Rollenanker“ beschreibt die Voraussetzungen für einen Rollenwechsel.

### Auto-Recover
Wenn diese Option aktiviert ist, zieht sich der Master nach jedem gewöhnlichen Neustart (z.B. nach einem System-Update) die neuesten Diagramm-Daten aus dem Standby-Slave. Dies schließt winzige Lücken im Live-Graphen.

---

## 5. Tipps für Updates im Cluster-Betrieb

Für manuelle Software-Updates diese Reihenfolge einhalten:

1.  **Zuerst den Slave (Standby)** über das Web-Interface aktualisieren.
2.  **Danach den Master (Aktiv)** aktualisieren.

Beim Neustart des Hauptrechners kann E3DC-Control schon im ersten HA-Takt der Unterbrechung warnen. Der Ersatzrechner bleibt im Standby.
