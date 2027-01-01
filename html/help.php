<?php
require_once 'helpers.php';
$paths = getInstallPaths();
?>
<!DOCTYPE html>
<html lang="de" data-bs-theme="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Hilfe & FAQ - E3DC-Control</title>
    <link href="assets/vendor/bootstrap/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="assets/vendor/fontawesome/css/all.min.css">
    <style>
        body {
            font-family: 'Segoe UI', Roboto, sans-serif;
            padding-bottom: 50px;
        }
        .help-header {
            background: linear-gradient(135deg, #0d6efd 0%, #0dcaf0 100%);
            padding: 60px 0;
            margin-bottom: 40px;
            border-bottom: 1px solid rgba(255,255,255,0.1);
        }
        .search-container {
            max-width: 600px;
            margin: -30px auto 0;
            position: relative;
            z-index: 10;
        }
        .search-input {
            height: 60px;
            border-radius: 30px;
            border: none;
            box-shadow: 0 10px 25px rgba(0,0,0,0.3);
            padding-left: 25px;
            font-size: 1.1rem;
            background: var(--bs-body-bg);
            color: var(--bs-body-color);
        }
        .faq-card {
            background: var(--bs-secondary-bg);
            border: 1px solid var(--bs-border-color);
            border-radius: 12px;
            margin-bottom: 20px;
            transition: transform 0.2s, box-shadow 0.2s;
        }
        .faq-card:hover {
            transform: translateY(-3px);
            box-shadow: 0 5px 15px rgba(0,0,0,0.3);
        }
        .faq-question {
            padding: 20px;
            cursor: pointer;
            font-weight: 600;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .faq-answer {
            padding: 0 20px 20px;
            color: var(--bs-secondary-color);
            display: none;
            border-top: 1px solid var(--bs-border-color);
            padding-top: 15px;
        }
        .faq-answer code {
            background: var(--bs-tertiary-bg);
            color: #0dcaf0;
            padding: 2px 6px;
            border-radius: 4px;
        }
        .faq-answer pre {
            background: var(--bs-tertiary-bg);
            padding: 15px;
            border-radius: 8px;
            margin-top: 10px;
            color: #2ecc71;
            font-size: 0.9rem;
        }
        .tag {
            font-size: 0.75rem;
            padding: 3px 10px;
            border-radius: 15px;
            background: rgba(13, 202, 240, 0.15);
            color: #0dcaf0;
            margin-right: 10px;
        }
        mark {
            background: #ffc107;
            color: #000;
            padding: 0;
        }
        .doc-hit {
            background: var(--bs-secondary-bg);
            border: 1px solid var(--bs-border-color);
            border-radius: 12px;
            padding: 14px 18px;
            margin-bottom: 12px;
        }
        .doc-hit-source { font-size: 0.8rem; color: var(--bs-secondary-color); }
        .doc-hit-snippet { margin: 6px 0; }
        .doc-hit-text { white-space: pre-wrap; color: var(--bs-secondary-color); border-top: 1px solid var(--bs-border-color); padding-top: 10px; margin-top: 8px; }
        .nav-link-back {
            color: #fff;
            text-decoration: none;
            opacity: 0.8;
            transition: opacity 0.2s;
        }
        .nav-link-back:hover { opacity: 1; color: #fff; }
        .text-accent { color: #0dcaf0; }
    </style>
    <script>
        // Theme aus localStorage laden (gleicher Key wie das Haupt-Dashboard)
        (function() {
            try {
                var t = localStorage.getItem('theme') || 'dark';
                document.documentElement.setAttribute('data-bs-theme', t);
            } catch(e) {}
        })();
    </script>
</head>
<body>

<div class="help-header text-center">
    <div class="container">
        <div class="d-flex justify-content-between align-items-center mb-4">
            <a href="index.php" class="nav-link-back"><i class="fas fa-arrow-left me-2"></i>Dashboard</a>
            <span class="badge bg-success text-light">v5.6.8a Stable</span>
        </div>
        <h1 class="display-4 fw-bold">Hilfe & Support</h1>
        <p class="lead opacity-75">Häufige Fragen und Lösungen rund um E3DC-Control.</p>
    </div>
</div>

<div class="container">
    <div class="search-container mb-5">
        <div class="input-group">
            <span class="input-group-text bg-white border-0 ps-4"><i class="fas fa-search text-muted"></i></span>
            <input type="text" id="helpSearch" class="form-control search-input" placeholder="FAQ und Dokumentation durchsuchen, z. B. evcc, Tibber, Backup" aria-label="FAQ und Dokumentation durchsuchen">
        </div>
        <p class="text-center mt-3 mb-0"><a id="docJump" href="#docResults" hidden></a></p>
    </div>

    <div class="row" id="faqContainer">
        <div class="col-12 faq-item" data-tags="docker image stable rollback update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title"><span class="tag">Docker</span> Wie prüfe ich Image und Update?</h5>
                <p>Die mitgelieferte Compose-Datei verwendet standardmäßig <code>image: "ghcr.io/a9xxx/install-e3dc-control:${E3DC_IMAGE_TAG:-latest}"</code>. Ohne Pin folgt sie dem Stable-Tag <code>latest</code>. Ein fester Tag bleibt bei <code>pull</code> absichtlich fest; für einen bewussten Pin wird zum Beispiel <code>E3DC_IMAGE_TAG=v5.6.8a</code> in <code>.env</code> gesetzt.</p>
                <p><strong>Update-Knopf und Auto-Update:</strong> Der Container tauscht sein Image nicht selbst. Läuft das Compose-Profil <code>auto-update</code> (Watchtower-Fork <code>ghcr.io/nicholas-fedor/watchtower</code>), gibt der Knopf <strong>System Update</strong> Watchtower über dessen lokale HTTP-API das Signal: Watchtower lädt das Image, erstellt den Container neu, und die Oberfläche lädt nach dem Start neu. Mit <strong>Auto-Update</strong> im Config-Editor passiert dasselbe täglich zur eingestellten Uhrzeit; Watchtower selbst pollt nicht. Gibt es kein neues Image, passiert nichts.</p>
                <p>Einmalige Freischaltung auf dem Docker-Host im Compose-Ordner (Token für beide Dienste in <code>.env</code>, Container mit Token neu erstellen, Watchtower starten):</p>
                <pre>cd "${E3DC_DOCKER_PATH:-$HOME/e3dc-docker}"
printf 'E3DC_WATCHTOWER_API_TOKEN=%s\n' "$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')" >> .env
sudo docker compose up -d
sudo docker compose --profile auto-update up -d watchtower</pre>
                <p>Ohne Watchtower erfolgt das Update auf dem Host mit <code>sudo docker compose pull &amp;&amp; sudo docker compose up -d</code>. Der Host-Helfer <code>Installer/docker_compose_update.py</code> bleibt der geprüfte Weg mit automatischem Rückfall und ist Pflicht für 5.3.2b-Altbestände sowie für den Rückfall von einem Runtime-Image auf ein älteres Root-Image. Wechsel auf eine bestimmte Runtime-Version, etwa der Rückfall auf 5.4.6d: <code>E3DC_IMAGE_TAG=v5.4.6d</code> in <code>.env</code> setzen und <code>sudo docker compose up -d</code>; Watchtower respektiert diesen Pin.</p>
                <p><strong>Host-Helfer:</strong> Einen laufenden Watchtower vorher mit <code>sudo docker compose --profile auto-update stop watchtower</code> stoppen und den tatsächlich verwendeten Helfer aus dem aktuellen Release nutzen, einschließlich einer gegebenenfalls direkt im Compose-Ordner vorhandenen Kopie:</p>
                <pre>cd "${E3DC_DOCKER_PATH:-$HOME/e3dc-docker}"
if [ -f ./docker_compose_update.py ]; then
  E3DC_DOCKER_HELPER=./docker_compose_update.py
elif [ -f ./Installer/docker_compose_update.py ]; then
  E3DC_DOCKER_HELPER=./Installer/docker_compose_update.py
else
  echo "docker_compose_update.py fehlt; aktuellen Release-Verwaltungsbaum bereitstellen." >&2
  exit 2
fi
sudo python3 "$E3DC_DOCKER_HELPER" --compose-dir . --sudo
sudo docker compose logs --tail=80 e3dc-control</pre>
                <p>Der Host-Helfer prüft vor dem Pull mindestens 2 GiB freien Platz im DockerRootDir, zieht das gewählte GHCR-Image ausdrücklich und bindet seine SHA-256-ID sowie OCI-Version vor dem Start. Danach verlangt er den imagegebundenen Healthcheck und zwei identische Laufzeit-Snapshots. Scheitert Start, Warten, Snapshot oder Versionsabgleich, stoppt er den Kandidaten, stellt den belegten Ausgangsstand wieder her und bestätigt dessen Rückstart. Volumes werden nicht automatisch gelöscht.</p>
                <p>Container-Neuerstellungen bei beendeter Fahrzeugladung und ohne laufenden Phasenwechsel durchführen. Private Wallbox-Steuerzustände überleben einen Neustart desselben Containers, aber keine Neuerstellung. Vollständige Docker-Sicherungen erfolgen auf dem Host bei gestopptem Container mit erhaltenen numerischen Eigentümern und Dateirechten; das allgemeine Vollbackup-Menü im Container unterstützt die getrennten privaten Laufzeitdaten nicht. Aus Bridge zuerst dieselbe aktuelle Runtime-Version im Hostprofil neu aufbauen und den gesunden Start prüfen; erst danach den regulären Root-Rückfall ausführen. Einzelheiten stehen in der Docker-Dokumentation.</p>
                <p><strong>HA-Abgrenzung:</strong> Docker ist nur mit exakt <code>ha_mode=off</code> freigegeben. HA-Master/-Slave und Shadow bleiben Bare-Metal-Betriebsarten. Der Container projiziert den persistenten Instanzrollenanker create-once auf <code>off</code> und stoppt vor jedem Hardware-Writer, wenn Konfiguration und Anker nicht exakt passen. Beim ersten Wechsel einer nativen Installation verhindert ausschließlich der Installer-Menüpunkt <strong>31</strong> die Doppelsteuerung durch kontrolliertes Stoppen und Deaktivieren aller Host-Dienste. Zusätzlich werden manuelle Hardware-Writer und Legacy-Screens über zwei stabile <code>/proc</code>-Snapshots erkannt und blockieren die Migration; der Installer beendet sie nicht. Ein vorhandener E3DC-Container, eine vorhandene Compose-Datei oder bereits verwaltete E3DC-Docker-Daten stoppen diesen Migrationsweg vor der ersten Änderung; bestehende Docker-Installationen nutzen den Compose-Updateweg.</p>
                <p>Der Docker-Rückfall erfolgt ausschließlich auf ein in der Update-Policy mit <code>docker_supported</code> freigegebenes Image; gemeint ist der von Weboberfläche und Host-Helfer angebotene Rückfall mit Rückmigration auf das Root-Image <code>v5.3.2b</code>. Davon getrennt ist der Wechsel zwischen Runtime-Images, etwa von 5.5.0 zurück auf 5.4.6d, per <code>E3DC_IMAGE_TAG</code> wie oben beschrieben. <code>v5.3.2b</code> ist nicht als Bare-Metal-Programm-Rückfall freigegeben.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-layer-group me-2"></i>Bedienansichten: einfache und erweiterte Ansicht</h4>
        <div class="col-12 faq-item" data-tags="einfache ansicht erweiterte ansicht config wallbox waermepumpe bwwp heizstab assistent verbraucher">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">Ansichten</span>
                        Warum gibt es eine einfache und eine erweiterte Ansicht?
                    </h5>
                    <p><strong>Die einfache Ansicht ist für Einrichtung und täglichen Betrieb gedacht.</strong> Sie zeigt nur die wichtigsten Werte für E3DC, Speicher, Wallbox, Wärmepumpe/Verbraucher, Tarif und Standort. Die erweiterte Ansicht enthält die vollständige Konfiguration mit Suche, Spezialparametern, Diagnose und Systemwerkzeugen. Links stehen die Bereiche E3DC-Heimspeicher, Peripherie (Erzeuger und Verbraucher), Netz &amp; Tarif, Standort &amp; Prognose und System; jeder Bereich gliedert sich in aufklappbare Kapitel. Die Suche findet Feldnamen, Schlüssel, Hilfetexte und frühere Gruppennamen. „Alle Änderungen speichern“ speichert immer alle Bereiche gemeinsam; die Leiste darüber zählt ungespeicherte Änderungen.</p>
                    <ul>
                        <li>Die Ansicht selbst wird nur lokal im Browser gespeichert. Sie ändert keine Anlagenlogik und ist nicht global für alle Nutzer.</li>
                        <li>Beide Ansichten schreiben in dieselbe zentrale Datei <code>data/e3dc_v4.json</code>.</li>
                        <li>Eine vorhandene Wärmepumpe wird in der einfachen Ansicht mit Typ und IP angezeigt, z.B. <code>Luxtronik · 192.0.2.88</code>.</li>
                        <li><strong>WP-Assistent:</strong> vorhandene Wärmepumpe prüfen, aktivieren oder Typ wechseln.</li>
                        <li><strong>BWWP/Heizstab:</strong> Zusatzverbraucher ergänzen, ohne die vorhandene Wärmepumpe zu ersetzen.</li>
                        <li>Die Wallbox-Seite trennt einfache Bedienung nach Energiequelle, Ladeabsicht und Ziel; Phasen, Treiber und Schutzzeiten bleiben in der erweiterten Ansicht.</li>
                    </ul>
                    <h6 class="mt-3">PV-Flächen und Wechselrichtergruppen</h6>
                    <p>Im Config-Editor „Erweiterte Ansicht“ → „Peripherie › Erzeuger › PV-Anlage“ → „Wechselrichter, Strings und Solcast“ → „M3 — Solcast (Satellit, optional)“ liegt der Kasten „PV-Flächen und Wechselrichtergruppen“. Er ist auch ohne Solcast nutzbar. Die vierte und jede weitere physische Fläche lässt sich nur über diesen Kasten anlegen; „Dachflächen &amp; PV-Ausrichtungen“ bietet drei Flächen. Ist der Kasten eingerichtet, rechnen Prognose, Schneeschalter, Anlagenbild und die Auswertungen (Langzeit, EEG, Direktvermarktung) nur mit ihm; die Zeilen „forecast1“ bis „forecast3“ und FC1 bis FC4 wirken dann nicht und sind ausgeblendet. Nach „Tabelle leeren“ und Speichern gelten sie wieder.</p>
                    <p>Mit „Wechselrichtergruppe“ eine Gruppe anlegen, eine Bezeichnung vergeben und unter „Kopplung“ „E3DC-DC“ oder „Externer AC-WR“ wählen. Jede Fläche übernimmt die Kopplung ihrer Gruppe. Mit „Fläche hinzufügen“ ergänzen und „Neigung °“, „Ausrichtung °“ und „kWp“ eintragen. Ausrichtung: Süd = 0°, Ost = −90°, West = +90°, Nord = ±180°; die Auswahl neben dem Winkel setzt die Himmelsrichtung, freie Winkel wie −50° bleiben möglich. Kennungen vergibt E3DC-Control; sie stehen unter „Erweitert“ und bleiben beim Bearbeiten erhalten. „Bestehende Flächen übernehmen“ bietet die Übernahme vorhandener Angaben an; die Zuordnung vor dem Speichern prüfen.</p>
                    <p>Die Solcast-Site steht direkt im Kasten: bei einer Gruppe mit einer Fläche neben der Kopplung, bei mehreren Flächen an jeder Fläche, jeweils mit dem Konto. Ein leeres Feld heißt: keine Solcast-Site für diese Fläche. Eine Site für eine ganze Gruppe mit mehreren Flächen oder eine Aufteilung mit Anteilen liegt unter „Erweitert“ („Solcast-Zuordnung“). Jede Resource nur einmal eintragen.</p>
                    <p>Bei „Externer AC-WR“ im Feld „Externe AC-WR-Leistung (W)“ oberhalb des Kastens die positive AC-Nennleistung bzw. das wirksame Ausgangslimit aller externen AC-Wechselrichter zusammen eintragen. Der Wert gilt gemeinsam für deren Flächen, nicht je Fläche. W bezeichnet die AC-Leistungsgrenze, kWp die Modulleistung. Ein leeres Pflichtfeld führt beim Speichern zu einer Meldung mit Sprung zum Feld; beim Tippen wird die Statuszeile erneuert.</p>
                    <p><strong>Beispiel: zwei Gruppen, vier Flächen.</strong> „Hauptdach“ mit „E3DC-DC“: Süd (30°, 0°, 6 kWp) und Nord (30°, 180°, 6 kWp). „Nebendach“ mit „Externer AC-WR“: Ost (20°, −90°, 2 kWp) und West (20°, +90°, 2 kWp). Bei einem externen Wechselrichter mit 4 000 W einmal „4000“ in „Externe AC-WR-Leistung (W)“ eintragen. Die vierte Fläche mit „Fläche hinzufügen“ in „Nebendach“ ergänzen. Ohne Solcast bleiben die Felder „Solcast-Site“ leer; bei Solcast-Nutzung die Resource ID der passenden Fläche eintragen. Statuszeile prüfen und „Speichern“ wählen.</p>
                    <p>Unter „Strings für Schnee (optional)“ die Strings der jeweiligen Dachfläche zuordnen. Beim Zusatzwechselrichter entspricht die Stringnummer dem Eingang (MPPT) laut Typenschild. In der Desktop- und Mobilansicht die Meldung mit „Schnee melden“ starten und mit „Schneemeldung beenden“ von Hand beenden. Zum Verlängern die Meldung beenden und gleich neu melden; die 72 Stunden zählen dann ab der neuen Meldung. Bis die Prognose die Änderung übernommen hat (etwa eine Minute), zeigt die Karte „wird übernommen“.</p>
                    <p>Weitere Angaben stehen in <?= e3dcDocLink('PV_Prognose_Berechnung.md') ?>, in den Abschnitten „PV-Flächen und Wechselrichtergruppen“ und „Schneeschalter“.</p>
                    <?php /* Doku-Link */ ?>
                    <p class="mb-0">Die ausführliche Projekt-Dokumentation liegt in <?= e3dcDocLink('Frontend_Ansichten.md') ?>.</p>
                </div>
            </div>
        </div>

        <div class="col-12 faq-item" id="faq-solcast" data-tags="solcast konto anlegen api key resource id rooftop site azimuth ausrichtung abrufe prognose satellit">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">Prognose</span>
                        Solcast einrichten: Konto anlegen, Site und API-Schlüssel eintragen
                    </h5>
                    <p>Solcast ist eine optionale Satellitenprognose. Der kostenlose Zugang „Home PV“ erlaubt nach Solcast-Angabe eine Wohnadresse mit bis zu zwei Dachausrichtungen (Tilt/Azimuth) und 10 Abrufe am Tag.</p>
                    <ol>
                        <li>Auf <a href="https://toolkit.solcast.com.au/register" target="_blank" rel="noopener">toolkit.solcast.com.au/register</a> E-Mail und Passwort eingeben und „Register“ wählen.</li>
                        <li>Die Bestätigungs-E-Mail öffnen und das Konto aktivieren.</li>
                        <li>Anmelden und „Rooftop Sites“ öffnen (direkt: <a href="https://toolkit.solcast.com.au/rooftop-sites" target="_blank" rel="noopener">toolkit.solcast.com.au/rooftop-sites</a>).</li>
                        <li>„New Rooftop Site“ wählen, Name, Koordinaten, Neigung (Tilt) und Ausrichtung (Azimuth) eingeben und speichern.</li>
                        <li>Die neue Site anklicken und die <strong>Resource ID</strong> kopieren (Form <code>xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx</code>).</li>
                        <li>Oben rechts den Kontonamen anklicken, „Your API Key“ wählen und den Schlüssel kopieren.</li>
                        <li>Im Config-Editor unter „Peripherie › Erzeuger › PV-Anlage“ → „Wechselrichter, Strings und Solcast“ den Schlüssel bei „API Key Konto 1“ eintragen und die Resource ID im Feld „Solcast-Site“ der passenden Dachfläche (ohne Flächentabelle in der passenden Zeile FC1 bis FC4).</li>
                    </ol>
                    <p><strong>Ausrichtung umrechnen:</strong> Solcast zählt 0° = Nord, −90° = Ost, +90° = West und ±180° = Süd; E3DC-Control zählt Süd = 0°. Am einfachsten auf die Textangabe achten, die Solcast neben dem Schieberegler zeigt (etwa „South-East“), und im Config-Editor dieselbe Himmelsrichtung wählen. Die Site in Solcast bleibt nach Solcast-Zählung stehen. Formel: E3DC-Control-Winkel = −Solcast-Wert − 180° (unter −180° 360° addieren, über 180° 360° abziehen). Beispiel: Solcast −135° „South-East“ ergibt +135 − 180 = −45° = Südost.</p>
                    <p><strong>Mehrere Dachflächen und Konten:</strong> Ein API-Key reicht für mehrere Dachflächen; für jede weitere Fläche die zugehörige Resource ID eintragen. „API Key Konto 2“ nur für ein zweites Solcast-Konto füllen; liegt alles im selben Konto, bleibt es leer. E3DC-Control zählt die Sites je Schlüssel und verteilt die eingetragenen Abrufe am Tag darauf. Nutzen auch FHEM, Home Assistant oder andere Programme denselben Schlüssel, nur das für E3DC-Control verbleibende Tagesbudget eintragen.</p>
                    <p class="mb-0"><strong>Mehr Abrufe:</strong> Solcast nennt öffentlich den kostenlosen Home-PV-Zugang mit 10 Abrufen am Tag. Ein klar benannter bezahlter Hobbyist-Plan ist auf der öffentlichen Solcast-Seite derzeit nicht eindeutig sichtbar; höhere Limits hängen vom Konto, einem Abonnement oder einem Angebot ab (<a href="https://solcast.com/pricing" target="_blank" rel="noopener">solcast.com/pricing</a>). Das Tagesbudget gilt je API-Key.</p>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-charging-station me-2"></i>openWB Primary: PV-geführt oder Direktpfad</h4>
        <div class="col-12 faq-item" data-tags="openwb primary direktpfad sofortladen chargecurrent soc energiemenge secondary pv wallbox">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">openWB</span>
                        Was bedeutet openWB Primary im PV- und Direktpfad?
                    </h5>
                    <p><strong>openWB Primary bleibt der Modus, in dem openWB den Ladepunkt selbst führt.</strong> E3DC-Control liest Leistung und Status aus und führt damit den Speicherrahmen.</p>
                    <ul>
                        <li><strong>Primary PV-geführt:</strong> openWB führt Ladepunkt, PV-Logik und Phasen. Der Speicher folgt seinem normalen Laderahmen. Bei laufender Ladung begrenzt E3DC-Control die Entladung in „PV-Kurve ruhig“ auf das Haus-/WP-Defizit; in „PV + Akku“ ist sie oberhalb von <code>wbminsoc</code> frei. Die Untergrenze hebt die Kurve nicht zusätzlich an. Das aktive Planziel führt die Ladung über den normalen Kurvenregler.</li>
                        <li><strong>Ladepriorität:</strong> Auf der openWB wird „Speicher“ empfohlen, damit sie die Speicherladung nach Ladekurve berücksichtigt. Akkustrom fürs Auto muss die openWB selbst erlauben: Sie zieht Speicherentladung grundsätzlich vom Überschuss ab. Volle Stromregelung durch E3DC-Control erfordert die openWB als Secondary.</li>
                        <li><strong>Aktive Speichersteuerung der openWB:</strong> Ausgeschaltet lassen, wenn E3DC-Control den Speicher regelt. Sonst geben zwei Systeme dem Speicher gleichzeitig Vorgaben. Die Ladepriorität ist davon unabhängig.</li>
                        <li><strong>Moduswechsel:</strong> Der bewusste Wechsel in E3DC-Control auf „PV-Kurve ruhig“ oder „PV + Akku“ setzt die openWB einmal auf PV. Ein dort selbst gewähltes „Sofort“ oder „Stop“ bleibt auch nach einem Manager-Neustart bestehen. Eigene Stop- oder Sofortaufträge werden mit einem gespeicherten Beleg einmal zurückgenommen, auch nach einem Neustart. Eine andere Moduswahl an der openWB beendet diesen Beleg. Eine Handpause sendet einmal Stop und wird beim Aufheben auf demselben Weg zurückgenommen.</li>
                        <li><strong>Primary-Direktpfad:</strong> Wenn E3DC-Control in Primary aktiv Strom vorgibt, nutzt openWB den dokumentierten Sofortladen-Strom <code>chargecurrent</code>. openWB zeigt dann Sofortladen.</li>
                        <li><strong>Netzladen/Ladefenster:</strong> E3DC-Control darf Start, Stop und Stromstärke vorgeben, erzwingt aber keine Phasenumschaltung. Wenn trotz hoher Vorgabe nur 1-phasige Leistung ankommt, erscheint eine Diagnosewarnung <code>Primary 1p</code>.</li>
                        <li><strong>Wichtig:</strong> openWB-Sofortladen-Limits wie Ziel-SoC oder Energiemenge bleiben im Primary-Direktpfad wirksam und können die Ladung beenden.</li>
                        <li><strong>401 Unauthorized:</strong> Falls openWB Benutzerverwaltung/HTTP-Auth erzwingt, werden <code>wb_user</code> und <code>wb_pass</code> als Basic-Auth für die openWB-simpleAPI genutzt. Ohne gesetzten Benutzer sendet E3DC-Control keinen Auth-Header.</li>
                        <li><strong>Aktive E3DC-Control-Stromführung:</strong> Dafür ist openWB Software als <strong>Secondary</strong> oder eine openWB Pro direkt über <code>connect.php</code> der sauberere Pfad.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-tower-broadcast me-2"></i>ENTSO-E als Preis-Fallback</h4>
        <div class="col-12 faq-item" data-tags="entsoe smard fallback api token transparency platform strompreis epex preisquelle">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">Tarif</span>
                        Wie nutze ich ENTSO-E als SMARD-Fallback?
                    </h5>
                    <p><strong>SMARD bleibt die Standardquelle für Börsenstrompreise.</strong> Wenn SMARD keine ausreichenden Zukunftsslots liefert, kann E3DC-Control mit einem ENTSO-E-Token dieselben DE-LU-Day-Ahead-Preise viertelstündlich direkt über die Transparency Platform laden. Erst danach folgt aWATTar als Stundenfallback. Fehlen ab 14 Uhr nur die Preise für den nächsten Tag, ergänzt E3DC-Control diese Viertelstunden ohne Token aus Energy-Charts (DE-LU) und vermerkt das als Warnung im Log; die SMARD-Werte bleiben unverändert.</p>
                    <ol>
                        <li>Auf der ENTSO-E Transparency Platform einen Account erstellen und die E-Mail-Adresse bestätigen.</li>
                        <li>Eine E-Mail an <code>transparency@entsoe.eu</code> senden: Betreff <code>RESTful API access</code>, im Text die registrierte E-Mail-Adresse nennen.</li>
                        <li>Die Freigabe abwarten. ENTSO-E nennt dafür üblicherweise bis zu drei Werktage.</li>
                        <li>Nach der Freigabe im Account den RESTful API Security Token erzeugen.</li>
                        <li>Im Config-Editor unter <em>Tarif</em> den ENTSO-E-Token als Fallback-Token eintragen und mit <em>ENTSO-E testen</em> prüfen.</li>
                    </ol>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent">Neue Speicherregelung (experimentell)</h4>
        <div class="col-12 faq-item" data-tags="neue speicherregelung speicherkern experimentell führung rückweg vergleichsbetrieb speicherdienst neustart direktvermarktung installationszentrale">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">Speicher</span>
                        Wie probiere ich die neue Speicherregelung aus?
                    </h5>
                    <p>Der Schalter <em>Neue Speicherregelung führt den Speicher (experimentell)</em> im Config-Editor unter <em>E3DC-Heimspeicher › Experimentelle Speicherregelung</em> ist standardmäßig aus. Eingeschaltet steuert die neue Regelung Akku und Verbraucherbudget; die bestehende Regelung rechnet als Rückweg mit.</p>
                    <ol>
                        <li>Den Schalter einschalten und speichern.</li>
                        <li>Den angebotenen Neustart des Speicherdienstes bestätigen (Docker: Container neu starten). Erst danach führt die neue Regelung.</li>
                        <li>In der Installationszentrale die Karte <em>Neue Speicherregelung</em> beobachten.</li>
                        <li>Für Rückmeldungen das Diagnosepaket „Forum kompakt“ senden; es enthält Führungsstunden und Rückweggründe als feste Codes.</li>
                    </ol>
                    <p><strong>Rückweg:</strong> Den Schalter ausschalten; die bestehende Regelung führt sofort bis zum nächsten Neustart des Speicherdienstes. Dasselbe geschieht von selbst, wenn die Direktvermarktung eingeschaltet wird, eine angeforderte Funktion nicht abgedeckt ist oder die Rechnung der neuen Regelung scheitert; die Karte nennt den Grund.</p>
                    <p><strong>Grenzen:</strong> Bei eingeschalteter Direktvermarktung führt die neue Regelung nur mit dem zusätzlichen Schalter <em>Neue Speicherregelung auch bei Direktvermarktung (Test)</em> an derselben Stelle; er ist für Feldtests gedacht und standardmäßig aus.<?= e3dcDocLink('V4_Konfiguration_und_Regelung.md', 'Neue Speicherregelung') ?></p>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent">OVUM-Wärmepumpe</h4>
        <div class="alert alert-info faq-item" data-tags="ovum mira wärmepumpe waermepumpe modbus login-code typ 8 anzeige"><strong>OVUM mit MIRA-Regler (nur Anzeige, experimentell):</strong>
        E3DC-Control liest Status, Leistung ohne Heizstab und Temperaturen und steuert die Wärmepumpe nicht.
        Voraussetzung ist ein MIRA-Regler ab Softwarestand 1.1.3. Am Display Modbus TCP einschalten und den Modbus-Login-Code ausschalten;
        dann im Config-Editor den Typ „OVUM MIRA (nur Anzeige)“ und die IP-Adresse eintragen.
        Verlauf, Tageswerte und Verbrauchsprognose führen die Wärmepumpe getrennt vom Haus; ihr Heizstab bleibt im Hausverbrauch.
        Optional misst ein Shelly Pro 3EM den Gesamtverbrauch samt Heizstab; dann zählt dessen Summe als Leistung der Wärmepumpe.
        <?= e3dcDocLink('Luxtronik.md', 'OVUM mit MIRA-Regler') ?></div>
        <h4 class="mb-4 text-accent">Eigener Außenfühler für die Wärmepumpe</h4>
        <div class="alert alert-info faq-item" data-tags="außentemperatur aussentemperatur fühler fuehler sensor shelly mqtt abtauen sommer winter heizgrenze luft-wasser wärmepumpe waermepumpe"><strong>Eigener Außenfühler (experimentell):</strong>
        Bei Luft-Wasser-Wärmepumpen misst der Fühler am Außengerät beim Abtauen oft falsch. E3DC-Control kann die Außentemperatur
        stattdessen von einem Shelly mit Temperaturfühler oder über MQTT nehmen. Die Einstellung steht im Config-Editor bei der Anbindung der Wärmepumpe.
        Den Fühler im Schatten und nicht im Luftstrom des Außengeräts anbringen. Fällt er aus, gilt nach 3 Stunden wieder die Wärmepumpe.
        <?= e3dcDocLink('Luxtronik.md', 'Eigener Außentemperaturfühler') ?></div>
        <h4 class="mb-4 text-accent">MQTT-Wärmepumpe</h4>
        <div class="alert alert-info faq-item" data-tags="mqtt wärmepumpe waermepumpe heizstab cop heizleistung leistung typ 7 sg-ready shelly smart home"><strong>MQTT-Wärmepumpe (nur Anzeige):</strong>
        Typ 7 zeigt Leistung, Heizleistung, COP, Status und Temperaturen aus MQTT.
        Fehlende oder mindestens 180 Sekunden alte Werte bleiben unbekannt; gültige 0 bleibt 0.
        Die Detailansichten zeigen Alter und Herkunft je Feld. Die Steuerung bleibt bei SG-Ready/Shelly bzw. extern.
        <code>in/heatpump/power_w</code> bzw. <code>electric_w</code> enthält die elektrische Leistung
        <strong>ohne Zusatzheizung</strong>. Der Heizstab wird getrennt unter <code>in/heater/power_w</code> in W gesendet.
        Liefert die Quelle nur die Summe, wird nur <code>in/heatpump/power_w</code> gesendet;
        <code>electric_w</code> und der Heizstabwert bleiben aus. Die Aufteilung fehlt dann, die Gesamtbilanz bleibt richtig.
        <strong><code>heat_kw</code> ist die Heizleistung in kW, nicht in W</strong> (3200 W = <code>3.2</code> kW).
        Bei Typ 7 speist ein eigenes WP-Leistungstopic ausschließlich Leistungsanzeige und Bilanz.
        Ohne getrennte Nachricht unter <code>in/heatpump/electric_w</code> bleiben elektrische Einzelleistung und COP unbekannt.
        Ein getrenntes frisches <code>electric_w</code> ermöglicht den COP bei ebenfalls frischer Heizleistung.
        <?= e3dcDocLink('Smart_Home_Mqtt_Websockets.md', 'MQTT-Topics und Einheiten') ?></div>
        <h4 class="mb-4 text-accent">Stable 5.6.8a: Laden bei ausgeschalteter Speicherregelung</h4>
        <div class="col-12 faq-item" data-tags="5.6.8a stable wallbox laden speicherregelung aus ausgeschaltet angehalten messwerte fehlen pv-überschuss budget wärmepumpe heizstab">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.8a?</h5>
                <p><strong>Wallbox:</strong> Ist „Speicherregelung aktiv“ ausgeschaltet, lädt das Auto wieder aus PV-Überschuss. Bisher endete die Ladung in diesem Fall nach einer Minute mit „Angehalten: Messwerte fehlen“.</p>
                <p><strong>Wärmepumpe und Heizstab:</strong> Auch Heizstab, iDM-Wärmepumpen und Wärmepumpen über SG Ready bekommen bei ausgeschalteter Speicherregelung wieder PV-Überschuss zugeteilt, Luxtronik-Wärmepumpen noch nicht.</p>
                <p><strong>Experimentelle Speicherregelung:</strong> Fehlt der Wallbox-Messwert nur kurz, lädt das Auto ohne unnötige Wartezeit weiter.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.8: Klimasteuerung, Matter-Signale, Ubuntu 26.04 und Wärmepumpe</h4>
        <div class="col-12 faq-item" data-tags="5.6.8 stable klima klimaanlage klimasteuerung toshiba cloud heizen kühlen automatik matter sensor signal steckdose überschuss ubuntu 26.04 apache sudo wärmepumpe mindestlaufzeit boost openwb ladestand 0 % aufwecken uhrzeit warmwasser zirkulation ovum shelly heizstab reihenfolge neue speicherregelung">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.8?</h5>
                <p><strong>Klimasteuerung für Toshiba (experimentell, ab Werk aus):</strong> Heizt oder kühlt mit eigenem Strom. Mit „Nur anzeigen“ lässt sich vorab ansehen, was die Automatik tun würde. Bei „Steuern“ lassen sich die Innengeräte auch von Hand bedienen: auf der Klima-Seite den Namen des Geräts anklicken.</p>
                <p><strong>Matter:</strong> Fünf Signale für Automationen ersetzen die drei Steckdosen. Automationen mit den alten Steckdosen neu anlegen.</p>
                <p><strong>Ubuntu 26.04:</strong> Update und Dienststeuerung funktionieren über die Weboberfläche. Startet das Update dort noch nicht, es einmal über die Konsole ausführen.</p>
                <p><strong>Wärmepumpe:</strong> Ein laufender Verdichter behält auch bei niedrigem Akkustand seine Mindestlaufzeit.</p>
                <p><strong>Wallbox:</strong> Meldet die Fahrzeug-Cloud beim Anstecken genau 0 %, wird das Auto an openWB Pro und E3DC-Wallbox einmal geweckt und der Ladestand neu abgefragt.</p>
                <p><strong>Neue Speicherregelung (experimentell, ab Werk aus):</strong> Die Reihenfolge von Auto, Wärmepumpe und Heizstab gilt auch im laufenden Betrieb.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.7: Push-Benachrichtigungen, E3DC-Wallbox und neue Speicherregelung</h4>
        <div class="col-12 faq-item" data-tags="5.6.7 stable push benachrichtigung nachricht registrieren vapid schlüssel handy e3dc wallbox stopp start wolke sonne ladestrom openwb hauptgerät secondary docker bridge config-editor felder mindestladezeit pre-dump speicher 25 kwh neue speicherregelung">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.7?</h5>
                <p><strong>Push-Benachrichtigungen:</strong> Updates und Neustarts löschen die Schlüssel für den Versand nicht mehr. Kommen keine Nachrichten mehr an, das Gerät im Config-Editor einmal mit „Dieses Gerät registrieren“ neu anmelden.</p>
                <p><strong>E3DC-Wallbox:</strong> Bestätigt die Box einen Stopp erst verspätet, startet die Ladung danach wieder, sobald sie freigegeben ist.</p>
                <p><strong>Config-Editor:</strong> Felder ohne Einfluss auf die Regelung werden nicht mehr angezeigt. Gespeicherte Werte bleiben erhalten.</p>
                <p><strong>Neue Speicherregelung (experimentell, ab Werk aus):</strong> Das Auto lädt nach einer Wolke wieder mit der Sonne. Speicher ab 25 kWh lassen Auto, Wärmepumpe und Heizstab über der Tageskurve den Vortritt. Pre-Dump entlädt nur so weit, wie Platz fehlt.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.6: Wallbox, Ladepläne, negative Börsenpreise und neue Speicherregelung</h4>
        <div class="col-12 faq-item" data-tags="5.6.6 stable wallbox pause sperre not-aus ladeplan fertig bis anstecken mitternacht web-pin negative börsenpreise negativpreis akkuplatz freihalten heizstab warmwasser einspeisevergütung eeg ovum mira farm außentemperatur fühler ladekurve zwischenziele reserve-netzladen neue speicherregelung">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.6?</h5>
                <p><strong>Wallbox:</strong> Pause, Sperre und Not-Aus gelingen auch bei fehlenden Preisen und gestörter Ladeplanung. „Fertig bis“ plant bei jedem Anstecken neu bis zur nächsten Fertig-Uhrzeit; danach erst wieder nach neuem Anstecken. Ladepläne nutzen nach neuen Preisen auch die Stunden nach Mitternacht.</p>
                <p><strong>Negative Börsenpreise (experimentell, ab Werk aus):</strong> Akkuplatz freihalten, Heizstab nur im Preisfenster und Warmwasser im Preisfenster. Voraussetzung sind die Angaben unter „Netz &amp; Tarif › Einspeisevergütung (EEG)“.</p>
                <p><strong>Anzeigen (experimentell):</strong> OVUM-Wärmepumpe mit MIRA-Regler und die einzelnen Geräte einer E3DC-Farm; beide werden nur gelesen.</p>
                <p><strong>Speicher:</strong> Ohne Zwischenziele behält die Ladekurve ihren Verlauf über den Tag. Die neue Speicherregelung (experimentell) startet Auto, Wärmepumpe und Heizstab ruhiger. Die Option „Zentrale PV-Aufteilung Akku/Wallbox“ entfällt.</p>
                <p><strong>Web-PIN:</strong> Bei Zugriff von außen verlangt jede Seite mit Anlagendaten die Anmeldung.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.5: Börsenpreise des Folgetags, PV-Einstellungen und neue Speicherregelung</h4>
        <div class="col-12 faq-item" data-tags="5.6.5 stable börsenpreise folgetag smard energy-charts preise morgen fehlen pv-einstellungen config-editor flächentabelle pv-flächen wechselrichtergruppen solcast anleitung himmelsrichtung kwp gesamtleistung langzeit eeg speicherplan anlagenbild netzfrequenz neue speicherregelung markthalten netzladen notstromreserve tageszähler">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.5?</h5>
                <p><strong>Börsenpreise des Folgetags:</strong> Fehlen bei SMARD ab 14 Uhr die Preise des nächsten Tages, ergänzt E3DC-Control die fehlenden Viertelstunden aus Energy-Charts. Vorhandene SMARD-Werte bleiben unverändert; andere Preisquellen sind nicht betroffen.</p>
                <p><strong>PV-Einstellungen:</strong> Der Kasten „PV-Flächen und Wechselrichtergruppen“ ist übersichtlicher, die Solcast-Site steht direkt bei der Gruppe bzw. Fläche, und die Anleitung für das Solcast-Konto steht in der Hilfe. Auswertungen, Speicherplan und Anlagenbild lesen die Gesamtleistung aus derselben Einstellung wie die Prognose.</p>
                <p><strong>Neue Speicherregelung (experimentell):</strong> Im Halten rund ums Netzladen nach Börsenpreis lädt die PV weiter. Die Karte in der Installationszentrale nennt „Notstromreserve hält“, den Zeitpunkt des jüngsten Schrankenbefunds und nach einem Update den Beginn des Tageszählers.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.4a: Speichern im Config-Editor</h4>
        <div class="col-12 faq-item" data-tags="5.6.4a stable config-editor konfiguration speichern alle änderungen speichern knopf ohne reaktion feld wert bereich unzulässig ungültig unwetterwächter max soc pv-aufteilung kwp nachkommastellen">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.4a?</h5>
                <p><strong>Config-Editor:</strong> Liegt beim Speichern der Wert eines Feldes außerhalb des erlaubten Bereichs, öffnet der Config-Editor dessen Bereich und nennt Feld und Grund neben dem Speichern-Knopf. Bisher blieb „Alle Änderungen speichern“ in diesem Fall ohne Reaktion.</p>
                <p><strong>PV-Aufteilung:</strong> Das Feld „kWp“ einer Fläche nimmt beliebige Nachkommastellen an.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.4: Marktplanung der Direktvermarktung, SoC-Prognose und Verlaufsdiagramme</h4>
        <div class="col-12 faq-item" data-tags="5.6.4 stable direktvermarktung marktplanung ladezeitpunkt preis preisfenster vorlauf pv speichern negative preise einspeisen speicher soc prognose halten nachladen verlaufsdiagramm wallbox lücke leistungsverlauf anlagenbild schalter oberfläche neue speicherregelung experimentell test update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.4?</h5>
                <p><strong>Direktvermarktung:</strong> Füllt die Prognose den Speicher ohnehin bis zum Ladeziel, lädt er jetzt in den billigsten Viertelstunden mit PV-Überschuss; teurere Stunden davor bleiben für die Einspeisung frei. Der Standard von „Preisfenster-Vorlauf“ beträgt jetzt 720 Minuten. Ein Fenster „PV speichern“ entsteht nur noch bei negativen Preisen. Trifft die Prognose nicht ein, wird der Speicher an diesem Tag nicht ganz voll.</p>
                <p><strong>SoC-Prognose:</strong> Halten für teurere Stunden und späteres Nachladen erscheinen in einem gemeinsamen Ablauf. Das Feld „Nachladen bei günstigem Preis“ endet dort, wo die Linie das Ladeziel erreicht.</p>
                <p><strong>Verlaufsdiagramme:</strong> Eine einzelne Probe ohne Messwert erzeugt keine Lücke mehr im Diagramm von Wallbox und Hausverbrauch; E3DC-Control schreibt wieder zuverlässig eine Verlaufszeile je Minute.</p>
                <p><strong>Neue Speicherregelung (experimentell):</strong> Mit einem zusätzlichen Testschalter im Config-Editor führt sie den Speicher auch bei eingeschalteter Direktvermarktung (Standard aus, für Feldtests). Die Ladekurve gilt jetzt über den Planwechsel zur Viertelstunde.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.3: Installer, Lastspitzenkappung und Heizstab bei Wolken</h4>
        <div class="col-12 faq-item" data-tags="5.6.3 stable installer konsole local.user verbindungsprüfung einfache ansicht lastspitzenkappung viertelstunde wallbox heizstab wolkenpuffer akku elwa shelly wärmeplanung tariffenster pro3em inselbetrieb neue speicherregelung experimentell anlagenbild außentemperatur update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.3?</h5>
                <p><strong>Installation:</strong> Eine neue Installation fragt in der Konsole nur noch die Verbindung zum E3DC und die Speicherregelung ab und prüft die Verbindung sofort. Alles Weitere wird im Browser über das Zahnrad › „Einfache Ansicht“ eingerichtet. Bestehende Installationen und das Update bleiben unverändert.</p>
                <p><strong>Wallbox:</strong> Die Lastspitzenkappung begrenzt die Wallboxen jetzt in der Regelung selbst, auch beim Laden aus dem Netz, und senkt eine laufende Ladung. Eine E3DC-Wallbox ohne Fahrzeug wird bei einer Abschaltung nur auf 6 A gestellt.</p>
                <p><strong>Heizstab und Wärmepumpe:</strong> Ein Heizstab folgt dem Sonnenanteil; den Rest trägt der Akku nur aus einem kleinen Wolkenpuffer. Der Schalter „Wärme in die Gesamtplanung einbeziehen“ entfällt. Ein Pro3EM-Wärmepumpenrelais folgt denselben Ladestandsgrenzen wie die anderen Wärmepumpen.</p>
                <p><strong>Neue Speicherregelung (experimentell):</strong> Sie lässt sich im Config-Editor einschalten; die bestehende Regelung rechnet als Rückweg mit. Bei eingeschalteter Direktvermarktung führt sie nicht.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.2: Negativpreis-Laden, Hausanschluss und Tariffenster-Heizen</h4>
        <div class="col-12 faq-item" data-tags="5.6.2 stable negativpreis boost marktpfad börsentarif speicherziel wallbox hausanschluss anheben absenkung budget wärmepumpe tariffenster warmwasser idm pv-start sole flachkollektor luxtronik config-editor bereiche zielladen openwb prognose anlagenbild energiefluss update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.2?</h5>
                <p><strong>Negativpreis-Boost:</strong> Der Boost wirkt nur noch bei geöffnetem Marktpfad und einem Börsentarif mit echten Preisen. Bei negativem Gesamtpreis lädt der Speicher bis zum Speicherziel aus dem Netz und hält danach ohne Entladung. Die bisherigen Felder Preisgrenze, Mindestdauer und SoC-Hysterese entfallen.</p>
                <p><strong>Hausanschluss:</strong> Die Wallbox senkt den Ladestrom weiter sofort und hebt ihn erst an, wenn der Rahmen den höheren Strom zwei bis drei Minuten lang trägt. Beim Netzladen des Akkus hält sie keinen Anteil mehr für den Akku frei.</p>
                <p><strong>Wärmepumpe:</strong> Das Tariffenster-Heizen (experimentell) heizt ab Fensterbeginn und bereitet Warmwasser zum Fensterende. Wärmepumpen mit direktem Startbefehl (etwa iDM) kommen jetzt zum PV-Start.</p>
                <p><strong>Oberfläche:</strong> Der Config-Editor ist nach Bereichen gegliedert; die Suche findet Felder auch unter den bisherigen Gruppennamen. Neu und experimentell sind der Zielladen-Plan einer openWB in der Prognose und das Anlagenbild des Energieflusses.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.1: Wallboxmessung, Phasenschutz und Tariffenster-Heizen</h4>
        <div class="col-12 faq-item" data-tags="5.6.1 stable wallbox wallboxmessung messung unbekannt messlücke hausanschluss phasenschutz absenkung e3dc wallbox stoppflanke multi connect shelly home assistant mqtt wärmepumpe tariffenster tarif boost notstromreserve netzbezug prognose schnee pv-flächen tagesstatistik update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.1?</h5>
                <p><strong>Wallboxmessung:</strong> Jede Wallboxleistung zählt nur mit einer frischen Messung der Box selbst (zehn Sekunden gültig). Fehlt sie, gilt die Leistung als unbekannt statt 0 W, und der Hausverbrauch heißt „Haus inkl. Wallbox (unbekannt)“. Die Wallboxleistung aus einem Shelly-Zähler oder aus Home Assistant zählt nicht mehr; eine reine Messwallbox bleibt über „Wallbox-Leistung per MQTT“ mit dem Wallbox-Typ „Keine“ möglich.</p>
                <p><strong>Hausanschluss:</strong> Folgt eine Wallbox einer Absenkung nicht, stoppt E3DC-Control sie genau einmal: nach 30 Sekunden über dem Anschluss oder nach 20 Sekunden über dem 1,3-fachen Anschlussstrom. Fehlen die Phasenwerte des E3DC-Leistungsmessers, endet eine laufende Ladung nach 60 Sekunden.</p>
                <p><strong>E3DC-Wallbox:</strong> Start und Stopp gehen nur bei eindeutig gemeldetem Zustand der Box hinaus; ein Stopp gibt eine gesperrte Box nicht versehentlich frei.</p>
                <p><strong>Wärmepumpe:</strong> Das Tariffenster-Heizen (experimentell) startet auch, wenn der Akku im Fenster aus dem Netz lädt, ruht oder an der Notstromreserve gehalten wird. Im Fenster gilt der eingetragene „Elektrische Profilwert“ der Wärmepumpe als Grenze für den Netzbezug-Stopp, mindestens 2,5 kW; der Hausanschluss begrenzt weiter sofort. Warmwasser allein findet wieder einen Start.</p>
                <p><strong>Speicher und Prognose:</strong> Die gelernte Netzladeleistung bleibt über Updates und Neustarts erhalten. Eine leere Liste der PV-Flächen schaltet die Prognose nicht mehr ab, und eine Schneemeldung lässt sich verlängern.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.6.0: Hausanschluss, Schnee je Dachfläche, Prognosetraining und Börsenpreis-Index</h4>
        <div class="col-12 faq-item" data-tags="5.6.0 stable wallbox hausanschluss hausabsicherung leistungsfaktor mindeststrom phasenschutz zweite wallbox volles auto openwb pro messgrenze cloud ladestand ladeplan schnee schneeschalter dachfläche string solcast open-meteo prognose training verbrauchsprognose netzladen börsentarif börsenpreis-index eco-score pre-dump ha zweitsystem kontaktverlust heizstab shelly evu dimplex tarifvorschau update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.6.0?</h5>
                <p><strong>Wallbox und Hausanschluss:</strong> Gemessene Hauslast und Wallboxströme zählen ohne den bisherigen Leistungsfaktor-Zuschlag; die Einstellung „Leistungsfaktor-Reserve Fremdlast“ entfällt. Wird der Rahmen je Phase kleiner, sinken die Wallboxen auf den Mindeststrom, statt sofort zu stoppen; eine verbleibende Überschreitung bis 30 Sekunden und bis zum 1,3-fachen Anschlussstrom ist zulässig. Ein gestecktes Auto, das keinen Strom zieht, begrenzt eine zweite Wallbox nicht mehr. Eine Wallboxmessung gilt erst über 110 % des Höchststroms als Störung.</p>
                <p><strong>Ladeplan:</strong> Steckt das Auto, rechnet der Plan mit dem letzten Cloud-Ladestand dieser Stecksitzung weiter. Beim Laden kommt die geladene Energie dazu, höchstens 20 Prozentpunkte. „Frühestens ab: Jetzt“ mit einer schon vergangenen Fertig-Uhrzeit gilt für den nächsten Tag.</p>
                <p><strong>Neu: Schneeschalter:</strong> Liegt Schnee auf den Modulen, rechnet die PV-Prognose nach „Schnee melden“ (Dashboard-Ansicht „Nur Prognose“, mobil auf der Seite „Prognose“) für die betroffenen Dachflächen mit 0, und Speicherplan, Netzladen und Wallbox-Planung richten sich danach. Die Strings je Dachfläche werden im Config-Editor unter „Peripherie › Erzeuger › PV-Anlage › Dachflächen“ (früher „Standort &amp; PV-Prognose“) zugeordnet. Eine Meldung endet bei ausreichend Licht von selbst, spätestens nach 72 Stunden; „Schneemeldung beenden“ beendet sie von Hand. Solcast-Anlagen lassen sich einer Gruppe oder einer einzelnen Fläche zuordnen.</p>
                <p><strong>Prognose:</strong> Die Verbrauchsprognose lernt jede Nacht ab 03:00 Uhr und rechnet nach dem Training sofort mit dem neuen Modell. Open-Meteo liefert Werte für alle Dachflächen; Zeitumstellung und die Stunden nach Mitternacht stimmen.</p>
                <p><strong>Speicher und Preise:</strong> Bei Börsentarifen lädt der Speicher einen Netzladeauftrag als Block zum günstigsten Preis im Fenster. Die Preisbewertung in Kopfzeile, Netzkarte und Preis-Diagramm heißt jetzt Börsenpreis-Index und erscheint nur noch bei Festpreis, Octopus Heat und Spezialtarif. Rückt der PV-Beginn nach vorn, endet das Pre-Dump-Fenster früher.</p>
                <p><strong>HA-Zweitsystem, Heizstab und Wärmepumpe:</strong> Der Ersatzrechner übernimmt die Regelung nicht automatisch, auch nicht bei eingeschaltetem „Auto-Failover“; er meldet einen Kontaktverlust zum Hauptrechner einmal je Unterbrechung. Der Heizstab startet nicht bei bestätigtem EVU-Aus eines separaten Shelly-Kontakts. Dimplex liest den Verdichterstatus bei 0-basierter Adresse wieder richtig.</p>
                <p><strong>Grenzen:</strong> Eine automatische Schnee- oder Nebelerkennung gibt es nicht; das automatische Ende braucht gültige Messwerte. Weitere Grenzen stehen in den Release Notes.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.5.9: Zugriff von außen, Dashboard im Heimnetz, Wallbox-Start und Suche</h4>
        <div class="col-12 faq-item" data-tags="5.5.9 stable zugriff von außen domain web-pin portfreigabe heimnetz dashboard anmeldung localhost wallbox easy connect multi connect phasen fahrzeugprofil netzfreigabe ladeplan pv-start openwb pro pause ladepunktsperre netzladen puffer pause hauptblock direktvermarktung lastspitzen dimplex verdichter suche dokumentation einrichtungsstand marktpfad prognose training update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.9?</h5>
                <p><strong>Zugriff von außen:</strong> Ohne Web-PIN ist der Zugriff über Domainnamen und öffentliche IP-Adressen gesperrt, frühestens 14 Tage nach dem ersten solchen Zugriff; bis dahin zeigt die Oberfläche oben einen Hinweis mit dem Datum. Private IP-Adressen, lokale Namen und Tailscale bleiben frei. Zum Freischalten die Oberfläche im Heimnetz öffnen und im Config-Editor unter „System › Sicherheit und Zugang“ die Web-PIN setzen oder „Domainzugriff ohne Web-PIN“ bewusst auf „Ja, bewusst ohne Web-PIN“ stellen.</p>
                <p><strong>Dashboard im Heimnetz:</strong> Mit Web-PIN sind Live-Daten, Diagramme, Prognose und Tagesstatistik im Heimnetz ohne Anmeldung sichtbar; Kostenhistorie, Einstellungen und Schaltfunktionen brauchen die PIN. Über <code>localhost</code> ist die Anmeldung nötig.</p>
                <p><strong>Wallbox:</strong> Feste E3DC-Wallboxen ohne eigene Phasenumschaltung rechnen bis zur ersten Messung mit Box und Fahrzeugprofil; für einphasige Fahrzeuge ein Profil mit einer Phase wählen. Mit Netzfreigabe beginnt die Ladung auch ohne Phasenangabe am Fahrzeug. Der PV-Start wartet auf 60 Sekunden ausreichenden Überschuss, ohne Akkureservierung. Pause und Ladepunktsperre gelten auch bei nicht lesbarer Konfigurationsdatei.</p>
                <p><strong>Speicher:</strong> Beim Netzladen gelten Puffer, Pause und Hauptblock auch auf langsameren Geräten. Ohne aktive Einspeisegrenze pendelt die Ladegrenze nicht mehr, und der Verkauf aus dem Akku pendelt nicht mehr bei hoher Hauslast. Netzladen braucht gültige Phasenwerte, keinen Netzwert. Die Lastspitzenkappung (ab Werk aus) rechnet die Entladegrenze alle 30 Sekunden aus der laufenden Viertelstunde.</p>
                <p><strong>Prognose und Wärmepumpe:</strong> Ein verpasstes wöchentliches Training der Verbrauchsprognose wird nachgeholt; scheitert es, bleibt die Prognose mit dem bisherigen Modell erhalten. Dimplex liest den Verdichterstatus aus dem Ausgang „Verdichter 1“ und zeigt die Betriebsstunden.</p>
                <p><strong>Suche und Einrichtung:</strong> Der Config-Editor sucht auch in Hilfetexten, diese Hilfeseite in der mitgelieferten Dokumentation. Die Installationszentrale zeigt den „Einrichtungsstand“ mit Sprung zum Feld.</p>
                <p><strong>Config-Editor:</strong> „Marktpfad öffnen“ mit Zustandszeile, Hinweise beim Einschalten der Direktvermarktung, ausgeblendete Felder ohne Wirkung; gespeicherte Werte bleiben. Schalter ohne gespeicherten Wert erscheinen so, wie E3DC-Control sie anwendet.</p>
                <p><strong>Grenzen:</strong> Verdeckt ein Reverse-Proxy oder eine Docker-Portweiterleitung Absender und Namen, ist ein Zugriff von außen nicht erkennbar. Der Vergleich der neuen Speicherregelung beschreibt Entscheidungen, keine gemessene Wirkung. Weitere Grenzen stehen in den Release Notes.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.5.8: Akku-Netzladen, Hausanschluss, Haltezone und Web-PIN</h4>
        <div class="col-12 faq-item" data-tags="5.5.8 stable akku netzladen puffer halten hauptblock hausanschluss phase einphasig wurzelzähler phasen invertieren haltezone untergrenze pre-dump wallbox fahrzeugvorlagen wärmepumpe hauswert automatik heizstab pv-prognose solcast forecast.solar leistungsverlauf vergleichsbetrieb web-pin domainzugriff geheimnisfelder webpush docker piguard update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.8?</h5>
                <p><strong>Hausanschluss und Netzladen:</strong> Akku-Netzladen und geregelte Fahrzeuge teilen sich das Phasenbudget, der Akku hat Vorrang. E3DC-Control rechnet die eigene Akkuleistung und frisch gemessene geregelte Fahrzeuganteile jeweils einmal aus den Phasenwerten des E3DC-Leistungsmessers heraus; die höchste verbleibende Grundlastphase begrenzt das Akku-Netzladen. Nur bei gültig gemeldeter einphasiger Speicheranbindung rechnet E3DC-Control einphasig. Ohne gültige frische Phasenwerte beginnt kein Netzladen. „Phasen invertieren“ entfällt; bei fehlenden Phasenwerten unter „E3DC-Heimspeicher › Verbindung und Leistungsmesser“ (früher „E3DC System-Verbindung“) das Feld „Wurzelzähler / PM-Index“ prüfen.</p>
                <p><strong>Speicher-Netzladen:</strong> „Speicher-Netzladen“ und „Speicher halten“ sind ab Werk ausgeschaltet. Eingeschaltet lädt E3DC-Control zunächst bis zu ein Drittel des anfänglichen Energiebedarfs mit voller zulässiger Leistung und hält danach den Speicher, während PV frei lädt. Der Hauptblock lädt den Rest so spät wie möglich mit bis zu 30 Minuten Zielpuffer (bei Fenstern unter einer Stunde die halbe Fensterdauer) und zehn Minuten Hochlaufreserve. Unterscheiden sich die Preise im Fenster (typisch bei Börsentarifen), lädt E3DC-Control den Auftrag stattdessen als einen Block in der billigsten Lage des Fensters, spätestens zum spätesten Start. Vorschau und Regler berechnen denselben spätesten Start. Ein manueller Ladeauftrag gibt den Speicher am Ladeziel frei und endet ab 95 % auch, wenn der Ladestand zehn Minuten lang nicht um mindestens einen Prozentpunkt steigt.</p>
                <p><strong>Wallbox:</strong> In „PV + Akku bis Untergrenze“ und in „Sofort bis Preislimit“ ohne Preisfenster führt E3DC-Control die Wallbox in der Haltezone direkt über der Hausakku-Untergrenze nach dem PV-Rahmen des Speichers; der Akku überbrückt Übergänge bis zum normalen Unterdeckungsstopp. Ein wiederholt angebotener Phasenwechsel, den die Wallbox nicht ausführt, verzögert den Stopp nach drei Minuten Unterdeckung nicht mehr. Mit dem Schalter „Wallbox“ im Bereich Pre-Dump (ab Werk aus) nutzt ein wirksamer Pre-Dump für freigegebene Wallboxen seinen Boden als Akku-Untergrenze. „Eigene Fahrzeug-Vorlagen“ speichern die geänderte Ladeleistung.</p>
                <p><strong>Wärmepumpe:</strong> „Wärmepumpe im Hauswert“ hat keine automatische Auswahl mehr; bisher automatische oder leere Werte gelten als „Wärmepumpe steckt im Hauswert“. Beim Ausschalten der Automatik beendet E3DC-Control eigene Wärmeaufträge; ein belegter Verdichterrestlauf verlängert sich dadurch nicht. Der Heizstab hat nach Aus keinen Mindestlauf.</p>
                <p><strong>Anzeige und Prognose:</strong> Fehlende RSCP-Kernwerte erscheinen als unbekannt mit Herkunft, im Leistungsverlauf als Lücken statt Nullwerten. Die PV-Prognose ordnet Forecast.Solar, Open-Meteo und Solcast den zugehörigen Erzeugungsstunden zu; nach dem Update verwirft E3DC-Control einmalig inkompatible Anbieter-Zwischenspeicher, ein Solcast-Neuabruf benötigt je Site einen Abruf aus dem Tageskontingent. Zur SoC-Prognose mit Marktplan zeigen Prognose und Hybrid Batterie und Netz aus demselben Plan, spätere Nachladefenster mit ihrem Auftrag und das Planungsende als gestrichelte Linie. Die Installationszentrale zeigt die neue Speicherregelung im Vergleichsbetrieb; sie berechnet nur Vorschläge und steuert keine Geräte.</p>
                <p><strong>Sicherheit:</strong> Gespeicherte Passwörter, PINs, Token und Schlüssel gehen nicht mehr als Feldwerte an den Browser; ein leeres Geheimnisfeld behält den Wert, „Wert löschen“ entfernt ihn. Wird die Oberfläche ohne Web-PIN über einen Domainnamen geöffnet, erscheint oben ein Hinweis. Ab der nächsten Version ist dieser Zugriff nur noch mit Web-PIN möglich; IP-Adressen und lokale Namen bleiben frei. Im Config-Editor unter „System › Sicherheit und Zugang“ (früher „Sicherheit, Webansicht &amp; Updates“) entweder „Web-PIN“ setzen oder „Domainzugriff ohne Web-PIN“ bewusst auf „Ja, bewusst ohne Web-PIN (weiter wie bisher)“ stellen.</p>
                <p><strong>Grenzen:</strong> Die Sperre für den Domainzugriff ohne Web-PIN folgt erst mit der nächsten Version. Einphasig rechnet E3DC-Control nur, wenn der E3DC-Wechselrichter die Phasenzahl gültig mit 1 meldet; für einphasige Speicher ohne gültig gemeldete Phasenzahl ist kein passender Netzladerahmen belegt. Der Vergleich der neuen Speicherregelung beschreibt Entscheidungen, keine gemessene Wirkung. Weitere Grenzen stehen in den Release Notes.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken. In Docker startet ein über die Weboberfläche angeforderter Dienstneustart den gesamten Container neu.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.5.7: Hausabsicherung aus dem E3DC, Sofort bis Preislimit und Netzladen</h4>
        <div class="col-12 faq-item" data-tags="5.5.7 stable hausabsicherung sls systemwert sofort preislimit netzladen notstromreserve pause sperrschalter beobachten mischmodus sonnenmodus tarifvorschau ladekurve prognose dimplex docker compose update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.7?</h5>
                <p><strong>Hausabsicherung:</strong> Ein leeres Feld „Hausabsicherung/SLS (A je Phase)“ unter „Netz &amp; Tarif › Hausanschluss“ (früher „Wallbox &amp; Fahrzeug“) verwendet die im E3DC hinterlegte Sicherungsstärke. Ein niedrigerer eigener Wert gilt sofort, ein höherer erst nach „Systemwert überschreiben“. Fehlen beide Werte, wartet das Netzladen von Speicher und Wallbox; reines PV-Laden bleibt mit 35 A je Phase abzüglich Reserve möglich.</p>
                <p><strong>Wallbox:</strong> „Sofort bis Preislimit“ verwendet in beiden Ansichten keinen Ladeplan mehr; ohne bestätigte Freigabe der Preissteuerung gibt es oberhalb des Preislimits keine Netzladung. Das Preislimit wird beim Verlassen des Feldes gespeichert. Eine Pause an einer leeren Box bleibt bis „Fortsetzen“. Der Sperrschalter steht auch auf den einfachen Ladepunktkarten bereit; Not-Aus wird weiterhin in der erweiterten Ansicht aufgehoben. An der Notstromreserve laufen freigegebenes Netzladen und Netzangebote weiter; die Akkuentladung begrenzt der Speicher.</p>
                <p><strong>E3DC-Wallbox in „Beobachten“:</strong> Beim bewussten Wechsel und beim Fortsetzen einer eigenen Pause übergibt E3DC-Control einmalig die gewählte Betriebsart und den Maximalstrom. „Betriebsart für Beobachten wählen“ bietet „Sonnenmodus“ (Werkseinstellung) und „Mischmodus“. Im Sonnenmodus kann die Ladung ohne Überschuss enden.</p>
                <p><strong>Speicher und Prognose:</strong> Die Netzladeplanung arbeitet mit den bekannten Preisen; unbekannte Preise begründen keinen zusätzlichen Kauf. Fällt eine Prognosequelle aus, rechnet E3DC-Control mit den übrigen frischen Quellen weiter. Bei Dimplex werden Außen- und Warmwassertemperatur aus der Datenpunktliste als Zehntelgrad gelesen; liefert die Anlage ganze Grad, im Config-Editor „Temp.-Skalierung“ auf 1 setzen.</p>
                <p><strong>Anzeige:</strong> Die Tarifvorschau nennt Zeitraum und Stundenzahl und verwendet die Farben des Energieflusses. In der Ladekurve stehen die Werte eines Zeitpunkts unter dem Diagramm. Die PV-Prognosediagnose steht nur noch in der Installationszentrale.</p>
                <p><strong>Grenzen:</strong> Lädt das Fahrzeug aus dem Netz, während der Hausakku noch PV aufnehmen darf, kann die Akku-Ladeleistung in kurzen Abständen deutlich schwanken; die Energiebilanz ändert das nicht. Die openWB Pro erhält beim Start keinen automatischen Weckimpuls. Weitere Grenzen stehen in den Release Notes.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update; während des Updates kein Fahrzeug anstecken. Der Docker-Host-Helfer benötigt Docker Compose ab 2.17. Empfehlung: Im Config-Editor „Web-PIN“ setzen; ohne PIN ist die Oberfläche für Geräte im Heimnetz offen.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.5.6: Wallbox-Regelkern, Hausanschluss je Phase, Nutzer-Aus und Tarifvorschau</h4>
        <div class="col-12 faq-item" data-tags="5.5.6 stable wallbox regelkern phasenwechsel 1p 3p wolken-kontingent netzbremse hausanschluss phase netzphase pause not-aus ladepunktsperre beobachten openwb e3dc mqtt speicher netzladen notstromreserve wärmepumpe pv-boost tarifvorschau preis kosten halten nachladen community cloud-soc telegram statistik websocket update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.6?</h5>
                <p>Alle geregelten Wallboxen nutzen einen gemeinsamen, einfacheren Regelkern. Eine PV- oder Akkuladung startet nach 60 Sekunden ausreichendem Anteil, eine freigegebene Netzquelle sofort. Bei Unterdeckung hält die Ladung den Mindeststrom und endet nach drei Minuten Unterdeckung und mindestens fünf Minuten Ladezeit. Auf eine Phase wird schon nach 60 Sekunden Unterdeckung abgestiegen, auf drei Phasen nach 60 Sekunden Deckung; nach einem Wechsel gilt eine Sperre von mindestens 480 Sekunden. Die bisherigen Einstellfelder für Phasenbeharrung, Vorlauf, Export-Wh, Symmetrie-Klausel und Phasen-Halt entfallen. Das Wolken-Kontingent in „PV-Kurve ruhig“ gilt für die ganze Ladeepisode und bleibt beim Phasenwechsel erhalten. Bleibt das Budget des Speicherreglers gesperrt, stoppt die Ladung nach der 60-Sekunden-Datenfrist; liefert der Speicherregler 45 Sekunden lang kein neues Budget, endet eine PV- oder Akkuladung bereits dann.</p>
                <p>Für den Hausanschluss zählen die Phasenwerte des E3DC-Leistungsmessers; „Reserve für übrige Hausverbraucher (A)“ begrenzt nur die Summe der Wallboxströme. Ohne eingetragene Netzphase einer ein- oder zweiphasigen Wallbox rechnet E3DC-Control mit Sicherheitsabstand; das Feld „WB1 lokale L1 liegt auf Netzphase“ bzw. „WB2 lokale L1 liegt auf Netzphase“ unter „Peripherie › Verbraucher › Wallbox › Ströme, Phasen und Zeiten“ hebt ihn auf. Pause, Not-Aus und Ladepunktsperre stoppen sofort, auch in „Beobachten“, und bleiben über Neustarts erhalten. Sperre und Not-Aus lassen sich nur über den Schalter mit dem Power-Symbol in der erweiterten Ansicht der Seite „Wallbox“ aufheben.</p>
                <p>Netzladen im Marktfenster behält Vorrang vor dem Entladungsschutz für die Wallbox. Ist das Reservefeld leer oder 0 und bildet die gelesene Gerätereserve den wirksamen Boden, hält der E3DC die Notstromreserve selbst; eigene Entladebefehle bleiben an der Reserve gesperrt. Die Wärmepumpe wartet nach einem Neustart nicht mehr pauschal 24 Stunden auf den PV-Boost. Bei direkt angesteuerten Wärmepumpen (SG-Ready über Shelly oder Stiebel ISG, iDM, Dimplex) endet die Anforderung bei „Aus“ sofort; ein laufender Verdichter behält seine Mindestlaufzeit.</p>
                <p><strong>Preissteuerung und Tarifvorschau:</strong> Netzladen verteilt die nötige Energie gleichmäßig über die gewählten günstigen Zeitfenster und erreicht das Ziel etwa 30 Minuten vor Fensterende; die Planung lernt dabei die tatsächliche Ladeleistung je Ladezustand. Beim Halten rechnet E3DC-Control in den Profilen „Wirtschaftlich“, „Ausgeglichen“ und „Komfort“ nachweisbares Nachladen in günstigen Preisfenstern an, nach Wirkungsgrad, Akkukosten, Sicherheitskorrektur und Mindestmarge, und hält den Speicher nur so lange, bis Bestand und rechtzeitiges Nachladen den teuren Bedarf decken. Die Entscheidungsvorschau unter „Netz &amp; Tarif › Preisgesteuertes Laden“ im Config-Editor rechnet dazu einen Beispieltag mit Leistungs- und Ladezustandsverlauf und vergleicht die Kosten von „nur PV“, „nur halten“ sowie „halten und nachladen“ für den angegebenen Zeitraum. Die „Datenbasis“ wählt zwischen einem typischen trüben Wintertag und der eigenen Prognose. Beim Börsentarif ab der nächsten Viertelstunde nur bis zum Ende der bekannten Preise rechnen, bei eigener Prognose höchstens bis zu deren Ende. Bedarf nach dem Preisende ist nicht eingerechnet. Feste Tarife vergleichen weiterhin einen Beispieltag.</p>
                <p><strong>Weitere Verbesserungen, viele aus Rückmeldungen der Community:</strong> Auf langsamen Geräten mit großem Archiv entfällt das Netzladen in günstigen Fenstern nicht mehr mit „Livewerte nicht nutzbar“, weil die Preisplanung die Frische der Livewerte zum Lesezeitpunkt bewertet. Eine nur per MQTT gemessene Wallbox erscheint in Übersicht, Verlauf, Tagesstatistik und Kosten getrennt vom Hausverbrauch. Ein Cloud-SoC gilt bis zum eingestellten Abfrage-Intervall plus 5 Minuten als aktuell. Das Preislimit speichert auch in der erweiterten Wallbox-Ansicht automatisch. Fehlende Statistikwerte erscheinen in Langzeitansicht und Telegram-Berichten als unbekannt statt 0, und der Tagesbericht enthält Wallbox 2. Die Konfigurationsprüfung nennt bei jedem Hinweis den Ort im Config-Editor, die Standard-SoC-Prognose endet an der wirksamen Notstromreserve, und die eigenen Fahrzeug-Vorlagen stehen in voller Breite, damit alle Spalten lesbar sind.</p>
                <p><strong>Grenzen:</strong> Eine Pause ohne gestecktes Fahrzeug wird sofort wieder aufgehoben; für „nicht laden“ ohne Fahrzeug die Ladepunktsperre verwenden. Entfällt die Akkustützung genau in einem kurzen Datenhalt, läuft die Box bis zu dessen Ende mit dem bisherigen Strom weiter und folgt dann der Unterdeckungsregel; nach einem Dienststopp mit langer Ausfallzeit kann die erste Ladung sofort durch die Datenfrist stoppen. Bis 5.5.7 gilt auf Anlagen ohne bestätigte Zeitsynchronisation nach einem Neustart bis zu 24 Stunden nur reiner PV-Boost ohne Akku- oder Netzüberbrückung.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update. Der E3DC-WebSocket-Dienst ist entfernt; das Update nimmt ihn erst nach bestätigtem Start der neuen Version heraus. Für externe Smart-Home-Systeme steht MQTT zur Verfügung. Eine Konfigurationsänderung ist nicht nötig.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.5.5c: PHP-Sicherheitsupdate im Docker-Image</h4>
        <div class="col-12 faq-item" data-tags="5.5.5c stable sicherheit sicherheitsupdate php php2shell cve docker image apache raspberry pi apt upgrade dpkg update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.5c?</h5>
                <p>5.5.5c ist ein Sicherheitsupdate zu 5.5.5b. Das Docker-Image enthält PHP 8.2.35 mit den Korrekturen für die kritischen Lücken CVE-2026-109618 und CVE-2026-109619 („PHP2Shell“), über die ein Angreifer ohne Anmeldung Programmcode auf dem Webserver ausführen konnte. Die Python-Bibliotheken im Image sind auf die Versionen von 5.5.5b festgelegt. Die Funktionen von E3DC-Control sind unverändert.</p>
                <p>Bei einer Installation direkt auf dem Raspberry Pi stammt PHP aus dem Betriebssystem. Die Lücken schließt dort ein Systemupdate mit <code>sudo apt update</code> und <code>sudo apt upgrade</code>, danach <code>sudo systemctl restart apache2</code>. Behoben sind sie ab PHP 8.4.27 (Debian 13) bzw. 8.2.35 (Debian 12); <code>php -v</code> zeigt die Version. Meldet apt „dpkg was interrupted“, vorher <code>sudo dpkg --configure -a</code> ausführen.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update. Die Weboberfläche gehört nicht ungeschützt ins Internet; für den Zugriff von unterwegs ein VPN nutzen.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.5.5b: Wärmepumpe bei unbekanntem Ladezustand, Multi Connect II, Standortvorgabe</h4>
        <div class="col-12 faq-item" data-tags="5.5.5b stable wärmepumpe heizstab soc ladezustand unbekannt mindestlaufzeit shelly pro3em relais elwa multi connect ii modell phasen sonnenmodus standort pv-prognose breitengrad längengrad update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.5b?</h5>
                <p>5.5.5b ist ein Korrekturupdate zu 5.5.5a. Ist der Ladezustand des Hausakkus unbekannt (fehlende, beschädigte oder veraltete Livedaten, ungültiger oder unplausibler Wert), erteilt der automatische Regelpfad des Heizstab-Managers keine neuen Starts oder Leistungsfreigaben. Bisher galt ein fehlender Wert als 0 %; bei „Mindest-SOC (%)“ = 0 konnte daraus eine Freigabe entstehen. Eine von E3DC-Control eingeschaltete Wärmepumpe am Shelly-Pro3EM-Relais beendet ihre Mindestlaufzeit und erhält danach einen Aus-Auftrag, statt sofort abgeschaltet zu werden. Ein unabhängiger, automatisch geregelter Heizstab wird zurückgenommen; der manuelle Vollgasauftrag ist nicht betroffen.</p>
                <p>Für die E3/DC Multi Connect II gibt es bei „Wallbox 1 Modell / API“ beziehungsweise „Wallbox 2 Modell / API“ = „E3/DC Multi Connect I/II“ das neue Feld „Modell“. Mit „Multi Connect II“ schaltet im Sonnenmodus nur die Wallbox die Phasen. Eine geänderte Auswahl übernimmt der Wallbox-Manager mit einem einmaligen automatischen Neustart, im Docker-Betrieb mit einem Neustart des Containers. „nicht festgelegt“ behält das bisherige Verhalten.</p>
                <p>Ohne eigenen Breiten- und Längengrad unter „Standort &amp; Prognose › Standort“ nutzt die PV-Prognose eine neutrale Vorgabe (Mitte Deutschlands). Die Konfigurationsprüfung empfiehlt dann, den eigenen Standort einzutragen, und blockiert nichts.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update. Eine Konfigurationsänderung ist nicht nötig. Die Änderungen sind mit Simulationen und Gerätemodellen geprüft, ein Praxisnachweis auf mehreren Anlagen steht noch aus.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.5.5a: Hardwareschutz für Wallbox, Speicher und Wärmepumpe</h4>
        <div class="col-12 faq-item" data-tags="5.5.5a stable hardwareschutz wallbox stromstufen schrittweite phasen einphasig pv-aufteilung flattern kurve native e3dc sitzungsenergie lademenge speicher halt notstrom wärmepumpe fremdsperre pause shelly dimplex update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.5a?</h5>
                <p>5.5.5a ist ein Korrekturupdate zu 5.5.5. Die gewählte Strom-Schrittweite („WB1 Strom-Schritt“ beziehungsweise „WB2 Strom-Schritt“) bleibt bis zum Strombefehl erhalten, Sicherheitsgrenzen werden abgerundet. Eine laufende Ladung erreicht den freigegebenen Zielstrom nach mindestens 45 Sekunden bestätigter Deckung ohne 2-A-Treppe; Absenkungen warten nicht. Kurze ungültige Messproben (höchstens 15 Sekunden) setzen diese Bestätigung nicht zurück. Bei umschaltfähigen Wallboxen wird der einphasige Wiederanlauf geprüft, wenn der Anteil für drei Phasen nicht reicht; die Sperre von mindestens 480 Sekunden nach einem Phasenwechsel der openWB Pro und die 600-Sekunden-Prognosebeobachtung bleiben unverändert. Die Ladeleistung einer externen Wallbox, etwa einer go-e, wird nicht doppelt vom Budget abgezogen.</p>
                <p>Bei eingeschalteter „Zentrale PV-Aufteilung Akku/Wallbox (experimentell)“ konnte eine Wallbox im Modus „PV-Kurve ruhig“ nach dem Start sofort wieder gestoppt werden und das in Abständen von wenigen Minuten wiederholen. E3DC-Control rechnet die Aufteilung jetzt bereits bei gestecktem Fahrzeug; Schutzstopps bleiben sofort wirksam. Bei ausgeschalteter Aufteilung (Standard) ändert sich nichts.</p>
                <p>Bei einer nativen E3DC-Wallbox bricht ein unbekannter Stromdeckel den Regelzyklus nicht mehr ab, die Phasenwechsel-Sperre bleibt nach einem Neustart erhalten, und die Sitzungsenergie wird aus der gemeldeten Ladeleistung gebildet, wenn der Gerätezähler fehlt oder 0 meldet. Das Ladeziel „Lademenge“ und die Fahrzeug-SoC-Schätzung nutzen diese Energie; Messlücken bleiben als Untergrenze gekennzeichnet. Ein Schutzstopp wegen der Untergrenze „wbminSoC“ erreicht jetzt auch eine Box, die nach einer Freigabe selbständig mit hohem Strom zu laden beginnt; bleibt er ohne Wirkung, folgt er nach 30 Sekunden einmal erneut.</p>
                <p>Der Speicherregler beendet den Halt eines geschützten Entlade- oder Lademodus bei ungültigen Messwerten nach der Haltefrist (Standard 20 Sekunden) ab dem letzten gültigen Messzeitpunkt; ein gemeldeter Inselbetrieb (Code 1 oder 4) hat Vorrang. Automatische Starts der Wärmepumpe beachten wie der Knopf „WW sofort“ eine fremde Sperre, also einen von außen ausgeschalteten Pause-Kontakt am Shelly oder das Dimplex-Signal „Rot“; unbekannte oder über 90 Sekunden alte Rücklesung hält sie zurück.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update. Eine Konfigurationsänderung ist nicht nötig; es gibt keine neuen Einstellungen. Die Änderungen sind mit Simulationen und Gerätemodellen geprüft, ein Praxisnachweis auf mehreren Anlagen steht noch aus.</p>
                <p>Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt. Für externe Smart-Home-Anbindungen steht der MQTT-Hub mit den dokumentierten Topics zur Verfügung; das Webportal nutzt weiterhin HTTP-Abfragen. Die Luxtronik-Anbindung bleibt unverändert.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.5.5: Lastprognose, Wallbox und Wärmepumpe</h4>
        <div class="col-12 faq-item" data-tags="5.5.5 stable lastprognose temperatur wallbox openwb fahrzeug soc mqtt wärmepumpe klima notstrom vorhaltung preis update websocket">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.5?</h5>
                <p>E3DC-Control verbessert das Zusammenspiel von Speicher, Wallbox und Wärmepumpe. Die eingestellte Verbraucherpriorität gilt auch beim Start. Fehlende Wallboxdaten bremsen den Speicher nicht mehr allein wegen der Datenlücke; gültige Wallbox-Statusproben gelten in Speicherregelung und Anzeige bis 30 Sekunden als frisch. Die E3DC-Livedaten bleiben bei 15 Sekunden. Nach einem Direktstopp einer laufenden Ladung gilt der bestehende Wiederanlauf-Abstand. Warnfarbe und Warnzeichen beim Fahrzeug-SoC passen auch bei veralteten Schätzwerten und Cloud-Warnungen zusammen. openWB unterstützt eigene Konten und verschlüsselte Verbindungen.</p>
                <p>Die Lastprognose lernt aus bis zu 30 Tagen Verlauf aller Wochentage mit gemessenen Außentemperaturen bei ausreichender Abdeckung. Fehlende Wetterprognosen werden bei Temperaturmodellen durch gemessene Trainingsmittel ersetzt. Die Haus-Plausibilitätsprüfung greift vor der Korrektur anhand früherer Prognoseabweichungen. Ein fehlgeschlagenes automatisches Nachtraining aus der Prognose wird frühestens nach sechs Stunden wiederholt; nach einem Neustart ist ein neuer Versuch möglich. Unter „Standort &amp; Prognose › Wetter und Prognose“ stehen „Haus-Tagesreferenz für ML (kWh)“ und der Rückweg „Bisheriges ML-Training verwenden“ → „Ein“. Der Validator warnt beratend unter 8 oder über 80 kWh; die Referenz ist keine feste Obergrenze der Prognose.</p>
                <p>Neu sind die Auswahl „MQTT-Wärmepumpe (nur Anzeige)“, zwei getrennte Klima-Messpunkte und eine ausführlichere, standardmäßig ausgeschaltete PV-Prognosediagnose. Automatische Wärmepumpen-Zusatzfreigaben beginnen erst ab „Min SoC (%)“; ein laufender Verdichter behält bei aktivem Taktschutz seine belegte Mindestlaufzeit. Preisplanung und Dienststeuerung sind korrigiert.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> beziehungsweise das Docker-Update. Zentrale PV-Aufteilung und Notstrom-Vorhaltung sind experimentell und standardmäßig aus; Reserve-Netzladen ist separat aus. Die MQTT-Wärmepumpenanzeige wird nicht automatisch aktiviert. Stiebel-Messwerte können entfallen, wenn zuvor ersatzweise Sollwerte angezeigt wurden. Alte Klima-Zeiträume werden nicht nachträglich aufgeteilt. Bei aktivierter MQTT-Fahrzeug-Freigabeliste gelten ausgeschlossene oder noch nicht eindeutig zugeordnete alte Werte nicht als bestätigter SoC; eine aktive Zielplanung rechnet dann mit 0 %, bestehende Netzladefenster bleiben möglich.</p>
                <p>Der bisherige E3DC-WebSocket-Dienst wird mit Version 5.5.6 entfernt. Für externe Smart-Home-Anbindungen steht der MQTT-Hub mit den dokumentierten Topics zur Verfügung; das Webportal nutzt weiterhin HTTP-Abfragen. Die Luxtronik-Anbindung bleibt unverändert.</p>
            </div></div>
        </div>
        <h4 class="mb-4 text-accent">Stable 5.5.4: Installationszentrale, Wallbox, Wärmepumpe, Statistik</h4>
        <div class="col-12 faq-item" data-tags="5.5.4 stable installationszentrale modul launcher venv konsole wallbox startknopf openwb stop bereitschaft abendziel wbminsoc wärmepumpe pv-boost heizstab elwa automatik tarif-halt leistungsgrenzen korridor untergrenze tagesstatistik hausverbrauch kostenhistorie 32 bit web-pin sperrseite websocket update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.4?</h5>
                <p>Die Installationszentrale installiert und entfernt Module auf Bare Metal wieder per Klick; die Dienste laufen mit dem Python-venv der Installation, Karten und Konsolenmenüs zeigen den tatsächlichen Zustand. Der Startknopf der Wallbox ändert den Lademodus nicht mehr, ein an der openWB gesetzter Stop gilt als Nutzerpause, die openWB-Pro-Bereitschaft nach Ladeende hält nur mit Budget, und in „PV + Akku bis Untergrenze“ endet die Ladekurve bei der Untergrenze, wenn die PV nicht für Akku und Fahrzeug reicht. Der PV-Boost der Wärmepumpe wird gehalten statt getaktet; <code>Aus</code> nimmt den Auftrag zurück, der Verdichter läuft seine Mindestlaufzeit zu Ende. Das globale „Automatik darf steuern“ wirkt jetzt auch auf den Heizstab.</p>
                <p>Die Lade- und Entladegrenze des Speichers folgen dem Gerätemaximum, unterhalb der Korridor-Untergrenze lädt der Speicher frei, und der Hausverbrauch der Tagesstatistik kommt aus der Energiebilanz (Nachberechnung der letzten 30 Tage per Wartungsbefehl). Neu und experimentell ist die Kostenhistorie je Viertelstunde (Standard aus). Dazu kommen Korrekturen für 32-Bit-Systeme, die Web-PIN-Sperrseite und die „Jetzt“-Anzeige.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig. Tageswerte des Hausverbrauchs können ab dem Update von früheren abweichen; bei globalem „Automatik aus“ schaltet der Heizstab-Dienst nicht mehr.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.5.3c: Energy Manager bei der Neuinstallation</h4>
        <div class="col-12 faq-item" data-tags="5.5.3c stable neuinstallation energy manager wärmepumpe luxtronik idm stiebel dimplex heizstab sg-ready installation systemd-tauglich update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.3c?</h5>
                <p>Bei einer Neuinstallation brach das Einrichten des Energy Managers (Wärmepumpe, SG-Ready, Heizstab) mit „Pflichtpfad ist nicht eindeutig systemd-tauglich“ ab. Das ist behoben. Bereits laufende Energy-Manager-Installationen waren nicht betroffen.</p>
                <p><strong>Update:</strong> Bestehende Installationen aktualisieren wie gewohnt über <strong>System Update</strong> bzw. das Docker-Update. Nach einem abgebrochenen Einrichten zuerst über <strong>System Update</strong> auf 5.5.3c aktualisieren und den Energy Manager danach über <code>bash ./e3dc-setup</code> im Expertenmenü erneut einrichten. Wallbox-, Speicher- und Wärmepumpen-Regelung sind unverändert.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.5.3b: Neuinstallation auf Bookworm und Trixie</h4>
        <div class="col-12 faq-item" data-tags="5.5.3b stable neuinstallation installation erstinstallation trixie bookworm debian 13 raspberry pi os installer abbruch sudoers update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.3b?</h5>
                <p>Eine Neuinstallation auf Bare Metal nach der Installationsanleitung brach bei der Einrichtung der Systemrechte ab („Der root-eigene Stable-Updater ist nicht sicher nutzbar“). Unter Raspberry Pi OS Trixie (Debian 13) kamen weitere Abbrüche hinzu, unter anderem „Apache-Schutz für Daten-, Log-, Ramdisk- und Temp-Pfade konnte nicht aktiviert werden“. Die Neuinstallation läuft jetzt durch; ein abgebrochener Versuch lässt sich mit derselben Anleitung erneut starten und wird fortgesetzt.</p>
                <p><strong>Update:</strong> Bestehende Installationen aktualisieren wie gewohnt über <strong>System Update</strong> bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig. Wallbox-, Speicher- und Wärmepumpen-Regelung sind unverändert.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.5.3a: Docker-Neustart mit Wärmepumpen-Steuerung</h4>
        <div class="col-12 faq-item" data-tags="5.5.3a stable docker neustart restart reboot container wärmepumpe private laufzeitdaten migriert ems-worker gestoppt update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.3a?</h5>
                <p>In Docker-Installationen mit Wärmepumpen-Steuerung blieben nach einem Neustart desselben Containers (zum Beispiel nach einem Neustart des Rechners) die Regeldienste gestoppt. Im Log stand „Private Laufzeitdaten konnten nicht sicher migriert werden“. Ursache war, dass die Startprüfung die Zustandsdateien der Wärmepumpen-Steuerung nicht kannte. Das ist behoben; unbekannte Dateien sperren weiter und werden jetzt mit Namen gemeldet.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig. Läuft der Container bereits in dieser Schleife, auf dem Host <code>sudo docker compose pull</code> und danach <code>sudo docker compose up -d</code> ausführen. Bare-Metal-Installationen sind nicht betroffen. Wallbox-, Speicher-, Wärmepumpen- und Hardwarelogik entsprechen unverändert 5.5.3.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.5.3: Zeitbasis der Historie, Stiebel-ISG-Startfreigabe und Tariffenster-Heizen</h4>
        <div class="col-12 faq-item" data-tags="5.5.3 stable prognose historie zeitbasis tagesbilanz statistik wärmepumpe stiebel isg sg ready startfreigabe tariffenster lastspitzenkappung vorschau pumpensignale update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.3?</h5>
                <p>Die E3/DC-Historie lag bisher um eine bzw. zwei Stunden zu spät; sie wird jetzt in lokaler Gerätezeit angefragt, und die Prognosediagnose liest ältere Tage automatisch nach. Die Tagesbilanz für Haus, Netz und Akku umfasst jetzt den Kalendertag. Tageswerte ab dem Update können deshalb von früheren abweichen.</p>
                <p>Bei Stiebel ISG mit SG-Ready-Schreiben lief die Startfreigabe der Wärmepumpe bisher ab, bevor geschrieben wurde, und blieb gesperrt. Das ist behoben. Liegt <code>grid_start_limit</code> unter 1500 W Betrag, warnt die Konfigurationsprüfung.</p>
                <p>Das Tariffenster-Heizen ist experimentell und standardmäßig aus (<code>heat_tariff_shift_mode</code>). Eine aktive Lastspitzenkappung hat Vorrang vor dem Tarif-Halt. Die Wärmepumpen-Vorschau zeigt Pumpensignale und Durchfluss; <code>wp_heating_circuit_pump</code> wählt das Heizkreispumpensignal. Alle Felder im Config-Editor haben Hover-Texte.</p>
                <p>Das Update läuft über <strong>System Update</strong> beziehungsweise den dokumentierten Docker-Updateweg; eine Konfigurationsänderung ist nicht nötig.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.5.2: Wallbox-Regelung, Batterie-Vitalverlauf und Wärmepumpen</h4>
        <div class="col-12 faq-item" data-tags="5.5.2 stable wallbox openwb pro fahrzeug soc speicher vitalverlauf wärmepumpe stiebel sg ready vorschau update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.2?</h5>
                <p>Die Wallbox erhält einen gemeinsamen Strombeschluss je Zyklus. Wiederanlauf und Start-Weckimpuls der openWB Pro greifen wieder; der Grid-Wächter senkt nur bereits ladende Boxen und startet keine Ladung. <code>wb&lt;n&gt;_openwb_pro_unplug_offer</code> wählt nach dem Abstecken einmalig 0 A (<code>safe</code>, Standard) oder 6 A (<code>fast_start</code>).</p>
                <p><strong>Spätere Änderung:</strong> Seit 5.5.6 ersetzt die direkte Stromregelung mit Netzbremse den Grid-Wächter; inzwischen bleibt beim Start der openWB Pro das Stromangebot ohne Weckimpuls bestehen. Einzelheiten stehen in <?= e3dcDocLink('Native_Wallbox.md') ?>.</p>
                <p>Die Fahrzeug-SoC-Hochrechnung läuft in derselben Stecksession weiter und prüft neue Cloudwerte auf Plausibilität. Der monatliche Batterie-Vitalverlauf ergänzt die Vitals-Seite rein diagnostisch, ohne Regelwirkung.</p>
                <p>Wärmepumpenaufträge überbrücken kurze E3DC-Datenlücken, und die Wiedereinschaltsperre zählt ab gemessenem Verdichterstillstand. Die neue Wärmepumpenansicht (<code>wp_page_preview_enable</code>) und der Stiebel-ISG-SG-Ready-Ausgang (<code>stiebel_isg_sg_ready_write</code>) sind experimentell und standardmäßig aus. Testanleitungen stehen in der Ansichten- und Stiebel-Dokumentation.</p>
                <p>Das Update läuft über <strong>System Update</strong> beziehungsweise den dokumentierten Docker-Updateweg; eine Konfigurationsänderung ist nicht nötig. Rechte-Reparatur und Hinweise zu abgebrochenen Updates wurden verbessert.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.5.1: Wallbox-Hochschaltung, Wärmepumpen-Kanalbesitz und Diagnose-Pseudonymisierung</h4>
        <div class="col-12 faq-item" data-tags="5.5.1 stable wallbox openwb pro hochschaltung phasenreservierung 10-min-fenster waermepumpe luxtronik kanalbesitz netzboost vorschau diagnosepaket pseudonymisierung api bearer update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.1?</h5>
                <p>An der openWB Pro und am E3DC-Direktvertrag reserviert die Hochschaltung 1p→3p jetzt die bisher laufende Leistung beziehungsweise 6 A je Phase statt des vollen einphasigen Stroms auf drei Phasen umgerechnet; ein Auftrag ohne Geräteausgang bricht nach 90 s bzw. zwei Zyklen ohne Anforderung ab, danach folgt der nächste Versuch frühestens nach 15 Minuten. Ein zusätzliches, standardmäßig ausgeschaltetes 10-Minuten-Fenster (<code>wb_phase_up_window_enable</code>) kann bei stabilem Überschuss unabhängig von Vorlauf und Export-Wh-Konto hochschalten. In <code>PV + Akku bis Untergrenze</code> stützt der Hausspeicher die Wallbox bei offenem wbminSoC-Tor jetzt unabhängig von der Kurvenlage; unterhalb von <code>wbminsoc</code> gilt weiterhin <code>PV-Kurve ruhig</code>.</p>
                <p>Bei der Luxtronik nimmt „Automatik darf steuern“ aus einen laufenden PV-Boost jetzt geordnet zurück (Heizung: SHI-Modus 0; Warmwasser: Grundzustand auf die eingestellte Untergrenze) und meldet eine unbestätigte Rücknahme als Alarm. Nur der Energy Manager schreibt die SHI-Register. Ein experimenteller, standardmäßig ausgeschalteter Netzboost (<code>price_boost_enable</code>, „Experimentellen Netzboost aktivieren“) kann die Wärmepumpe bei einem echten Negativpreisfenster, Wärmebedarf und aktueller Speicherzusage freigeben.</p>
                <p>Das Diagnosepaket der Installationszentrale pseudonymisiert jetzt Seriennummern, MAC-Adressen, RFID-Tags, Fahrzeug-IDs, IP-Adressen, Hostnamen und weitere Gerätekennungen; der Schlüssel dafür bleibt ausschließlich auf der Anlage. Die API akzeptiert zusätzlich den Header <code>Authorization: Bearer</code> gleichwertig zu <code>X-API-PIN</code>; beide teilen sich dieselbe Sperre nach Fehlversuchen. Der Updater prüft vor dem Vollbackup und vor dem Dienststopp den freien Platz in <code>/run</code>, damit <code>systemctl daemon-reload</code> nicht an Platzmangel scheitert.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig, da alle neuen Wallbox- und Wärmepumpen-Schalter standardmäßig aus sind.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.5.0a: Sicherheitskorrektur der Web-PIN</h4>
        <div class="col-12 faq-item" data-tags="5.5.0a stable sicherheit web pin api header x-api-pin sperre fehlversuche cloudflare tunnel reverse proxy update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.0a?</h5>
                <p>Die Sperre nach Fehlversuchen (5 falsche Versuche, danach 10 Minuten Sperre) gilt jetzt auch für den API-Zugriff per Header (<code>X-API-PIN</code>). Der Sperrschlüssel hängt nur noch von der Client-Adresse ab (IPv4-Adresse bzw. IPv6-/64-Netz); ein wechselnder User-Agent umgeht die Sperre nicht mehr. <code>CF-Connecting-IP</code> wird nur bei Verbindungen von <code>127.0.0.1</code> bzw. <code>::1</code> berücksichtigt, also bei einem lokal angebundenen Tunnel. Parallele Anfragen können die Sperre nicht mehr überholen; Fehlversuche werden auch unter Last vollständig gezählt.</p>
                <p><strong>Empfehlung:</strong> Eine Web-PIN mit mindestens 6 Zeichen verwenden; Buchstaben und Ziffern sind erlaubt. Die Sperre gilt je Client-Adresse, ein Widget mit veralteter PIN sperrt deshalb auch die Browser-Anmeldung vom selben Gerät bzw. Netz. Hinweise für Widgets, Skripte und einen weiteren lokalen Reverse-Proxy stehen in <?= e3dcDocLink('API_Documentation.md') ?>.</p>
                <p><strong>Update:</strong> Wie gewohnt über <strong>System Update</strong> bzw. das Docker-Update; eine Konfigurationsänderung ist nicht nötig. Wallbox-, Speicher-, Wärmepumpen- und Hardwarelogik entsprechen unverändert 5.5.0. Für ein Update von 5.4.x gelten zusätzlich die Hinweise zu 5.5.0.</p>
            </div></div>
        </div>

        <div class="col-12 faq-item" data-tags="tarif strompreise speicher netzladen akkuverschleiß wirkungsgrad mindestmenge ladeprofil">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Welche Kosten und Mindestmengen gelten beim Speicher-Netzladen?</h5>
                <p>Im Config-Editor unter <strong>Netz &amp; Tarif › Preisgesteuertes Laden → Details zur Speicher-Netzladung</strong> (früher „Tarif &amp; Strompreise“) lassen sich Akkuverschleiß (ct/kWh), Speicher-Wirkungsgrad (%), Mindestmenge je Netzladeauftrag (Wh) und Kapazitätsanteil (%) einstellen. Ohne eigene Werte übernimmt E3DC-Control Verschleiß und Wirkungsgrad aus der Direktvermarktung. Sind dort keine Werte hinterlegt, gelten 4 ct/kWh und 85 %. Der Standard ist 0 Wh und 5 % der nutzbaren Kapazität ohne festen Sockel: 11,7 kWh → 585 Wh, 35 kWh → 1 750 Wh. Gespeicherte eigene Werte bleiben erhalten. Leere Felder zeigen den wirksamen Wert mit Herkunft; das Speichern anderer Felder verändert diesen Rückfall nicht.</p>
                <p><strong>Mindestmenge = max(Wh-Wert, Kapazität × Prozent/100).</strong> Kleinere Ladeaufträge werden nicht ausgeführt. Es zählt die aus dem Netz bezogene Energie je Auftrag. Beispiel: Bei 40 kWh Kapazität und 5 % gilt mindestens 2 000 Wh, auch wenn die Wh-Mindestmenge auf 0 steht. Nur beide Werte 0 heben das Minimum auf.</p>
                <p>Für den Akkuverschleiß die Ersatzkosten durch die erwarteten Vollzyklen bis zum Lebensende und die nutzbare Akkukapazität teilen. Beispiel: 4.000 € ÷ (10.000 Vollzyklen × 10 kWh) = 0,04 €/kWh, also 4 ct/kWh.</p>
                <p>Für ein manuelles Speicherziel rechnet E3DC-Control mit einem Aufschlag auf die Energiemenge, die vom manuellen Ziel bis zum Tagesziel fehlt. Bei 4 kWh und dem festen Faktor 1,10 müssen 4,4 kWh PV-Überschuss für den Rest des Tages erwartet werden.</p>
                <p>Das Komfortprofil nutzt das Ladeziel „Speicher max.“ (Standard 80 %). Ein über längere Zeit hoher Ladestand beschleunigt die kalendarische Alterung des Akkus. Bei der Direktvermarktung sind standardmäßig bis zu 1,0 zusätzliche Vollzyklen pro Tag vorgesehen. Der Einstellbereich ist 0 bis 3. Für einen vorsichtigen Test eignet sich 0,5.</p>
                <p>Wirkungsgrad: 1 bis 100 %; Akkuverschleiß und Wh-Mindestmenge: mindestens 0; Kapazitätsanteil: 0 bis 100 %. Unplausible Werte erzeugen beratende Warnungen und bleiben speicherbar. Die Planung begrenzt Werte außerhalb ihres Bereichs. Alle vier Einstellungen bleiben bei jedem Ladeprofilwechsel unverändert. Die bestehende Profilwirkung auf Marge, Sicherheitskorrektur, Mindestpreisabstand, Autarkie und Komfort bleibt erhalten. Speichern ändert nur die Konfiguration; die Parameter starten oder installieren keinen Dienst.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.5.0: Wallbox, Speicher und Docker-Update</h4>
        <div class="col-12 faq-item" data-tags="5.5.0 stable wallbox openwb pro startfenster phasen deckel akku speicher netzladen ladeprofil luxtronik warmwasser bluelink zusatzwechselrichter docker watchtower update">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was bringt Stable-Release 5.5.0?</h5>
                <p>An der openWB Pro hält ein Startfenster das erste Stromangebot nach dem Anstecken stabil; nach drei erfolglosen Weckzyklen bleibt das Angebot mit der Meldung „Fahrzeug lädt trotz Freigabe nicht“ stehen. Einphasiges Laden über 20 A gibt der Deckel erst frei, wenn eine einphasige Obergrenze über 20 A (<code>wb1_openwb_pro_1p_max_amp</code> bzw. <code>wb2_openwb_pro_1p_max_amp</code>; leer = 20 A), die Hausabsicherung (<code>grid_max_amps</code>) und die Netzphase des Ladepunkts eingetragen sind und die Zuordnung beim Laden nachgewiesen wurde. In <code>PV-Kurve ruhig</code> stützt der Hausspeicher die Ladung nur mit einem kleinen Wh-Kontingent.</p>
                <p><strong>Spätere Änderung:</strong> Inzwischen gibt es bei der openWB Pro keine Start-Weckzyklen mehr. Der Regelkern bietet den Strom an und hält das Angebot ohne CP-Unterbrechung; siehe <?= e3dcDocLink('Native_Wallbox.md') ?>.</p>
                <p>Preisbasiertes Netzladen entscheidet mit den bekannten Preisen. Stunden ohne Preis sperren keinen Auftrag und begründen keinen zusätzlichen Bedarf. Neue Preise führen zur normalen Neuplanung; der aktuelle Preis, die Quellen und der nötige Energiehorizont müssen gültig sein. Wirtschaftlich und Ausgeglichen berücksichtigen erwartete PV und den Bedarf in bekannten Preisstunden. Komfort lädt im günstigen Fenster bis zum eingestellten Ziel, auch wenn am Folgetag viel PV erwartet wird. Die SoC-Prognose zeigt geplantes Nachladen mit der Auftragsleistung und ohne Akkuentladung im Ladefenster. Das Ladeprofil umfasst Wirtschaftlich, Ausgeglichen, Komfort und Eigene Einstellungen.</p>
                <p>Der Luxtronik-PV-Boost arbeitet mit Saisonkanälen und einstellbarer Anlagenhysterese; Warmwasser sofort endet regulär mit erreichter Zieltemperatur. Bluelink meldet sich mit Benutzer und Passwort an – die Zugangsdaten nach dem Update im Config-Editor eintragen. Ein Sungrow-Zusatzwechselrichter kann rein lesend per Modbus TCP angezeigt werden.</p>
                <p><strong>Bare Metal:</strong> Installationen mit 5.4.4c bis 5.4.6d zeigen den Hinweis auf 5.5.0 wegen eines Fehlers ihrer Update-Prüfung nicht an; <strong>System Update</strong> startet das Update trotzdem.</p>
                <p><strong>Docker:</strong> Der Knopf <strong>System Update</strong> steht ab 5.5.0 zur Verfügung. Das Update von 5.4.x auf 5.5.0 erfolgt noch über den Host-Weg; ab dem nächsten Release genügt der Knopf. Er aktualisiert nur Container, deren Image aus der Registry (<code>ghcr.io/a9xxx/install-e3dc-control</code>) gezogen wurde. Eine Docker-Installation mit 5.4.x zeigt grundsätzlich keinen Versionshinweis; ihre Weboberfläche nennt höchstens die Host-Befehle.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.4.6d: Docker, Speicher und Wärmepumpe</h4>
        <div class="col-12 faq-item" data-tags="5.4.6d stable docker compose speichern halten warmwasser">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was verbessert Wartungsrelease 5.4.6d?</h5>
                <p>Der Docker-Updater unterstützt ausdrücklich gewählte Compose-Dateien, mehrere Instanzen, Bind-Mounts und eigene kompatible Ergänzungen. Vor dem Update den Host-Helfer aktualisieren.</p>
                <p>Manuelles Speicherladen bleibt an der Notstromreserve möglich. Netzladen schließt Speicherhalten ein; die Halteplanung berücksichtigt den zeitlichen Energiebedarf und bekannte Preise.</p>
                <p>Luxtronik hält den aktiven Warmwasser-Timer auf Normal oder Eco. PV-Regelung nach Istaufnahme ist bewusst wählbar; Quellenkontingente und Verdichterschutz bleiben wirksam. Die allgemeine WP-Preisverschiebung steuert weiterhin keine zusätzlichen Heizläufe.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.4.6c: PV-Ladung und Wärmepumpe</h4>
        <div class="col-12 faq-item" data-tags="5.4.6c stable wallbox phasen pv wärme luxtronik docker">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was verbessert Wartungsrelease 5.4.6c?</h5>
                <p>Feste E3DC-Wallboxen rechnen vor der ersten Messung einer Stecksitzung mit den drei Phasen der Box beziehungsweise mit einem kleineren Wert aus dem Fahrzeugprofil. Mit der WBchar6-Kompatibilitätsregelung (Easy Connect und Multi Connect ohne efy-Automatik und ohne eigene Phasenumschaltung) gilt, sobald das Fahrzeug lädt, die gemessene Phasenzahl bis zum Abstecken; nach einem Neustart des Wallbox-Managers wird neu gemessen. Ein einphasiges Fahrzeug ohne einphasiges Profil startet im PV-Modus deshalb erst ab 4,14 kW; ein Fahrzeugprofil mit einer Phase senkt die Schwelle auf 1,38 kW. Zweite Wallboxen und Phasenwechsel werden berücksichtigt.</p>
                <p>Luxtronik-Heizung und Warmwasser erhalten getrennte PV-Aufträge. Mindestlaufzeit, tatsächliche Leistungsannahme und getrennte Akku-/Netzgrenzen schützen die Wärmepumpe. Vor optionalem PV-Boost das elektrische Leistungsprofil und die erlaubten Überbrückungskontingente im Config Editor eintragen.</p>
                <p>Docker unterstützt zusätzlich bestimmte ältere Compose-Ausgaben und die Privilegienprüfung älterer Kernel. Zuerst den Host-Updater aktualisieren und die Sicherungs- und Wartungshinweise beachten.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.4.6b: Docker-Start und Update</h4>
        <div class="col-12 faq-item" data-tags="5.4.6b stable docker start rechte compose update rückfall">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was verbessert Version 5.4.6b?</h5>
                <p>Das interne Docker-Laufzeitmodul bleibt nach dem Wechsel auf das unprivilegierte Konto erreichbar. Der Imagebau prüft die nötigen Verzeichnisrechte und den tatsächlichen Privilegienwechsel.</p>
                <p>Der Host-Updater übernimmt zusätzlich bekannte alte Compose-Vorlagen mit zwei oder fünf Standardvolumes und erhält gültige Web-Port- und Bindadressen. Scheitert auch ein Rückstart, stoppt er den eindeutig zugeordneten Rückfallcontainer und meldet einen unbestätigten Stillstand ausdrücklich.</p>
                <p>Vor dem Upgrade den Host-Updater aktualisieren und die Volumes bei gestopptem Container sichern. Unsichere Compose-Dateirechte müssen auf dem Host korrigiert werden. Die Wartungs- und Rückfallhinweise der Docker-Dokumentation bleiben maßgeblich.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.4.6: Sicherheit und Speicheranzeige</h4>
        <div class="col-12 faq-item" data-tags="5.4.6 stable sicherheit docker bridge root sollkurve prognose dc">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was verbessert Version 5.4.6?</h5>
                <p>Die Speicheranzeige unterscheidet <strong>AUTO</strong> und <strong>DC only</strong> und nennt den Bestätigungsstand der Ladegrenze. Eine Ladegrenze ist keine gemessene Batterieleistung. Die kleine Vorschau zeigt eine gültige Sollkurve auch ohne SoC-Prognose; fehlende Prognosen und veraltete Pläne bleiben erkennbar. Der <strong>Prognosestart</strong> ist entsprechend beschriftet.</p>
                <p>Fahrzeugnamen und Meldungen des Leistungsmessertests werden sicher als Text ausgegeben. Die Docker-EMS-Dienste laufen unter einem eigenen Konto ohne Root-Rechte; administrative Initialisierung und Apache-Master behalten ihre erforderlichen Rechte. Private Modelle und Prognosebelege werden vor dem Dienststart geprüft und übernommen.</p>
                <p>Hostnetz bleibt Standard. Die optionale Bridge-Vorlage eignet sich für kompatible Named-Volume-Installationen ohne Matter-/mDNS- oder Host-Loopback-Abhängigkeiten. Anfangs ist nur der Webport am Docker-Host unter <code>127.0.0.1:8085</code> erreichbar. Voraussetzungen und Netzwerkwechsel sind in der Docker-Dokumentation beschrieben.</p>
                <p>Nach dem Update das Dashboard neu laden. Docker-Nutzer aktualisieren vorab den verwendeten Host-Updater, sichern die Volumes auf dem Host und beachten die Wartungs- und Rückfallhinweise oben.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.4.5f: Speicherführung, Verbindungen und Diagramme</h4>
        <div class="col-12 faq-item" data-tags="5.4.5f stable speicher direktvermarktung rscp docker diagramme kapazität">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was verbessert Wartungsrelease 5.4.5f?</h5>
                <p>Die Direktvermarktung berücksichtigt günstige PV-Ladestunden innerhalb der bestehenden Sicherheitsladekurve. Ein vollständiger Ladeaufschub ist nicht enthalten. Lade- und Entladegrenzen bleiben unabhängig; schwankende Rest-PV löst vor einer erst morgen beginnenden Kurve keine wechselnden Ladepausen mehr aus.</p>
                <p>RSCP-Antworten werden vollständig empfangen und angekündigte Prüfsummen geprüft. Native Wallboxen übernehmen neue Zugangsdaten beim Dienstneustart. Das eigenständige Slave-Skript hält seine Verbindung offen und prüft vor einem Wiederanlauf frische Daten und Gerätegrenzen.</p>
                <p>Docker-Konfigurationen erhalten beim Start und bei der Migration die nötigen Dateirechte. Bitte auch den Host-Updatehelfer aktualisieren. Vitals trennt Kapazitätsquellen, die PV-Diagnose zeigt ihren aktuellen Sammelstand, und Diagramme behalten passende Zeitachsen bei Ansichtswechseln. Nach dem Update das Dashboard neu laden.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent">Stable 5.4.5e: Speicher-Aus, Slave-Beispiel und PV-Diagnose</h4>
        <div class="col-12 faq-item" data-tags="5.4.5e speicher aus slave pv diagnose installationszentrale">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title">Was verbessert Wartungsrelease 5.4.5e?</h5>
                <p><strong>Speicherregelung aktiv:</strong> Der neue Schalter oben in der Konfiguration gibt die Speichergrenzen beim Ausschalten einmalig mit Bestätigungsprüfung frei. Anzeige und Datenerfassung laufen weiter. Vor einem anderen Speicherregler die bestätigte Freigabe abwarten.</p>
                <p>Eine geplante Ladepause vor Kurvenbeginn bleibt auch bei kleiner werdendem Restüberschuss erhalten. Das optionale Beispiel <code>E3DC-Slave</code> ergänzt 100 W Entladestart und eine Rückleseprüfung; es wird nicht automatisch installiert.</p>
                <p>Energy-Charts ergänzt fehlende Börsenpreise. Die PV-Diagnose erfasst getrennte Ist-Messungen und Begrenzungshinweise; automatische Ladekurvenkorrektur folgt erst nach Feldprüfung. Die Installationszentrale steht neben System Update, ihr Rückweg bleibt beim Scrollen sichtbar.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable 5.4.5d: Docker-Datenrechte</h4>
        <div class="col-12 faq-item" data-tags="5.4.5d stable docker start datenvolume rechte datenschutz wallbox">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5 class="card-title"><span class="tag">5.4.5d</span> Was verbessert Wartungsrelease 5.4.5d beim Docker-Start?</h5>
                <p>Die Startprüfung betrifft den gemeinsamen Datenordner. Sie verlangte bisher ausschließlich <code>2775</code> und lehnte dadurch den regulären Standardschutz <code>2770</code> ab. Startprüfung und anschließende Rechteverwaltung verwenden jetzt denselben konfigurierten Datenschutzmodus.</p>
                <p>Sichere vorhandene Datenvolumes bleiben erhalten. Unsichere Eigentümer, Verknüpfungen oder Anforderungsdateien werden weiterhin abgewiesen. Fehlende Wallbox-Anforderungsdateien müssen nicht angelegt werden. Docker-Updates erfolgen über den dokumentierten Host-Helfer.</p>
            </div></div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable 5.4.5c: Ruhigere Ladegrenzen, native Wallbox und Update-Status</h4>
        <div class="col-12 faq-item" data-tags="5.4.5c stable dc first speicher ladegrenze regelruhe e3dc native wallbox rscp passwort verbindung update status systemreparatur">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.5c</span>
                        Was verbessert das Wartungsrelease 5.4.5c?
                    </h5>
                    <ul>
                        <li><strong>Speicher-Ladegrenze:</strong> Kleine Öffnungen werden anhand der verstrichenen Zeit und frischer Geräterückmeldungen gesammelt. Kleinere Plan-, Quellen- und Schutzgrenzen greifen weiterhin ohne zusätzliche Wartefrist. <code>Aus</code>, ein Ladeplan mit 0 W und ungültige Quelldaten behalten ihren Vorrang. Zusatzwechselrichter erhalten keine neue Speicherfreigabe.</li>
                        <li><strong>Native E3/DC-Wallbox:</strong> JSON-Zugangsdaten behalten Sonderzeichen und zum Passwort gehörende Leerzeichen. Angemeldete Verbindungen werden wiederverwendet; bei Anmeldefehlern wächst der Abstand bis zum nächsten Versuch auf höchstens 30 Sekunden. Die erforderlichen Steuerfreigaben bleiben bestehen.</li>
                        <li><strong>Update-Status:</strong> Die Oberfläche fragt nach Verbindungsstörungen weiter ab und unterscheidet Verbindungs-, Anmelde- und Antwortfehler. Nach dem Neuladen kann sie denselben Auftrag in derselben Browsersitzung innerhalb seiner ursprünglichen Frist weiterverfolgen. Eine unklare Startantwort startet keinen zweiten Auftrag.</li>
                        <li><strong>Bestätigte Schritte:</strong> Die Kurzansicht zeigt Sicherung, Dateiaustausch, Dienststart und Abschluss. Bei nicht erreichbarem Webserver bleibt der letzte bestätigte Schritt sichtbar. Ein noch unbekanntes Ergebnis bleibt ausdrücklich unbestätigt; das Ende der Anzeige beendet keinen laufenden Systemauftrag.</li>
                    </ul>
                    <p>Nach dem Update bitte die Seite neu laden. Eine bereits vor dem Update geöffnete ältere Ansicht kann bis dahin noch die bisherige Statusmeldung zeigen. Die Speicher-Ladegrenze ist eine Obergrenze; die tatsächliche Batterieladung kann darunter liegen.</p>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable 5.4.5b: Wallbox-Budget, Fahrzeug-SoC und Prognosen</h4>
        <div class="col-12 faq-item" data-tags="5.4.5b stable wallbox budget phasen openwb pro soc cloud bluelink prognose direktvermarktung reserve regelruhe rechte">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.5b</span>
                        Was verbessert das Wartungsrelease 5.4.5b?
                    </h5>
                    <ul>
                        <li><strong>Wallboxbudget:</strong> Nach frisch bestätigten 0 W verwendet die begrenzte Bilanzkorrektur zeitlich passende Netz- und Batteriewerte. Ein bereits finanzierter Reserveanteil kann zur selben weiterhin freigegebenen Stecksession zurückkehren, ohne andere Verbraucher doppelt zu belasten. Die Netz- und Akku-Wh-Wächter bleiben wirksam.</li>
                        <li><strong>Phasen und Fahrzeugkommunikation:</strong> Eine gesperrte Umschaltung ist kein Nachweis für einphasiges Laden. Mindestleistung und Strom folgen der belegten Phasenzahl. E3DC-Control stellt die Pro-Fahrzeugkommunikation nicht automatisch um.</li>
                        <li><strong>Fahrzeug-SoC:</strong> Ein passend zugeordneter bestätigter Cloudwert kann die Pro-Stecksession verankern; geladene Energie schreibt ihn als Schätzung weiter. Quelle und Quellalter bleiben sichtbar. Ein automatischer Abruf bei fehlendem SoC betrifft nur das eingerichtete Fahrzeug und respektiert <code>Aus</code>, Pause und Cloudintervall.</li>
                        <li><strong>DV-Vorschau:</strong> Abgelehnte Verkaufskandidaten lassen die normale Hausversorgung als Basisplan bestehen. Gewählte Fenster, Speicherplatz und Restslotenergie werden zusammenhängend berechnet. Wetterpotenzial und betriebliche PV-Annahme bleiben getrennt; eine Vorschau ist kein Nachweis einer bereits ausgeführten Lade- oder Verkaufsaktion.</li>
                        <li><strong>Reserve und Diagnose:</strong> Die Notstromreserve bleibt hart geschützt; ihre Wiederfreigabe benötigt bestätigte Erholung. PV- und Regelruhe-Diagnose nennen Messlücken und Modellgrenzen genauer und verändern nicht selbstständig die Regelung. Die Statistikarchivierung erhält die gemeinsamen Datenrechte.</li>
                    </ul>
                    <p>Der bisherige Web- und Docker-Updateweg bleibt erhalten. Nach erfolgreichem Update bitte die Seite neu laden. Unbekannte zukünftige Abregelvorgaben bleiben offen; dieses Release führt keine vollständige Luox-Gesamtsteuerung ein.</p>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.5a: SoC-Anzeige sowie sichere Bare-Metal- und Docker-Updates</h4>
        <div class="col-12 faq-item" data-tags="5.4.5a stable openwb fahrzeug soc quelle alter anzeige update recovery unterbrechung docker compose timeout prozessgruppe fail closed">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.5a</span>
                        Was korrigiert das Stable-Release 5.4.5a?
                    </h5>
                    <ul>
                        <li><strong>openWB-SoC als ehrliche Anzeige:</strong> Ein frisch beobachteter Fahrzeug-SoC kann mit Quelle und Alter erscheinen. Die Beobachtung muss zur aktuellen Stecksession oder zu einem eindeutig passenden Fahrzeugprofil gehören. Sie bestätigt für sich allein weder Ziel-SoC noch <code>Auto voll</code>, öffnet keine SoC-basierte Planung und sendet keinen Hardwarebefehl.</li>
                        <li><strong>Lesepfad bleibt lesend:</strong> Der ergänzende openWB-SoC-Pfad veröffentlicht keine MQTT-Befehle. Leistung, Steckzustand und Steuerung folgen weiterhin dem bisherigen Gerätevertrag. Veraltete, widersprüchliche oder nicht eindeutig zuordenbare Werte bleiben geschlossen.</li>
                        <li><strong>Gebundene Update-Recovery:</strong> Der Simple-Stable-Updater verwendet vor einem neuen Backup oder Dateiaustausch unter demselben systemweiten Update-Lock den vollständigen Recovery-Resolver. Nur eine vollständig belegte Unterbrechung der frühen Vorbereitung darf sicher abgeschlossen oder bereinigt werden.</li>
                        <li><strong>Unklar bleibt gesperrt:</strong> Fremde, widersprüchliche oder bereits weiter fortgeschrittene Zustände stoppen vor der neuen Release-Transaktion. Recovery-Dateien, Backups und Startschutz-Einträge nicht manuell löschen; stattdessen den offiziellen Stable-Updater erneut starten und ausschließlich die konkret ausgegebene Ursache beheben.</li>
                        <li><strong>Langsame Docker-Pulls erhalten Zeit:</strong> Der Docker-Host-Helfer wartet beim Image-Pull standardmäßig mindestens 900 Sekunden; die getrennte Health-Wartezeit bleibt bei 300 Sekunden.</li>
                        <li><strong>Kein verwaister Compose-Client:</strong> Bei Zeitlimit oder Abbruch beendet der Helfer ausschließlich seine gebundene Docker-/Compose-Clientprozessgruppe vollständig. Fremde Aufrufe und der Docker-Daemon bleiben unangetastet.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.5: zentrale Wallbox-Regelung und ehrliche Diagnose</h4>
        <div class="col-12 faq-item" data-tags="5.4.5 stable wallbox watt quellen netz wh phase openwb efy prognose diagnose update worker live anzeige luxtronik rechte drift notfall">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.5</span>
                        Was ändert das Stable-Release 5.4.5?
                    </h5>
                    <ul>
                        <li><strong>Ein zentraler Ausgang:</strong> Die Wallbox-Regelung bindet Quelle, Wattbudget, Stromschritt und Hardwaregrenzen je Ladepunkt. Der Treiber übersetzt nur noch den finalen Auftrag in das Geräteprotokoll und trifft keine zweite Ladeentscheidung.</li>
                        <li><strong>Schnell hoch, kontrolliert herunter:</strong> Ein vollständig finanziertes höheres Stromziel wird nicht durch eine zweite Treiberrampe verzögert. Bei Unterdeckung gilt weiterhin die physische Reihenfolge Strom reduzieren, gegebenenfalls Phase wechseln und erst am einphasigen Mindeststrom stoppen.</li>
                        <li><strong>Netz-Wh-Wächter ohne Doppelzählung:</strong> Derselbe frische Netzpunkt-Snapshot zählt gruppenweit genau einmal. Echter Netzbezug hat Vorrang; eine gleichzeitige Budgetüberziehung beschleunigt den Zähler nicht zusätzlich. PV-Kurve und PV + Akku behalten getrennte Quellenrahmen.</li>
                        <li><strong>Ehrliche Live-Leistung:</strong> Nach einem bestätigten Stopp hält weder Verriegelung noch Sollstrom noch ein alter Anzeigecache die letzte Wallboxleistung künstlich fest. Fehlende Messwerte werden nicht als alte kW-Leistung fortgeschrieben.</li>
                        <li><strong>E3/DC-DC-first:</strong> Eine alte niedrige Speicher-Ladegrenze darf bei offener Hausversorgung kontrolliert bis zur frisch belegten internen E3/DC-DC-Leistung gelöst werden. Ein Zusatzwechselrichter wird dabei nicht als DC-Leistung umgedeutet; Netzbezug, stale Daten und widersprüchliche Rückmeldungen bleiben Sperren.</li>
                        <li><strong>WB1 und WB2 in der Tagesstatistik:</strong> Beide Ladepunkte führen getrennte Sitzungs- und Tageswerte. Die Tagesansicht summiert sie ohne Doppelzählung und weist die Einzelanteile aus.</li>
                        <li><strong>PV-Prognosediagnose:</strong> Installationszentrale, Desktop und Mobilansicht zeigen denselben rein lesenden Diagnosestand. Er verändert weder Prognosemodell noch Speicher- oder Wallboxentscheidung.</li>
                        <li><strong>Luxtronik-Ablauf lesbar:</strong> Warmwasseranforderung, bestätigte Hydraulik, Verdichterstart, gemessene 40-Hz-Zwischenstufe und erreichte Ziellast werden getrennt angezeigt. Pumpensignale allein werden nicht als Verdichterleistung ausgegeben.</li>
                        <li><strong>Rechtereparatur ohne Update:</strong> Der eigene Rechteauftrag erstellt kein Vollbackup, ersetzt keine Inhalte und startet keine Regelungsdienste neu. Releasegleiche Einträge werden sofort korrigiert; inhaltlich geänderte Produktdateien bleiben unangetastet und werden vollständig über einen kurzlebigen Einmalvertrag zur Bestätigung aufgelistet.</li>
                        <li><strong>Driftwarnung vor dem Stable-Abgleich:</strong> Der Updater vergleicht nur die Zielprojektion und veröffentlichte Löschliste mit einem belegten Ausgangsstand. Eine Bestätigung bindet die konkrete Dateiliste samt Fingerprints und wird nach Writer-Ruhe unmittelbar vor dem Austausch erneut geprüft; unbekannte Dateien außerhalb der Projektion bleiben unberührt.</li>
                        <li><strong>Monotones Storage-Notfallveto:</strong> Ein aktiver Notfall-Latch hält den Storage Writer auch über Update, Rückfall und Neustart gesperrt. Andere Pflichtdienste werden weiterhin geprüft.</li>
                        <li><strong>Sauberer Updateabschluss:</strong> Der reguläre Worker-Abschluss räumt innerhalb seines gültigen Funktionskontexts auf; die nachgelagerte Meldung <code>worker_cleanup_started: unbound variable</code> entfällt.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4i: Update-Locale, Fahrzeug-SoC und Wallbox-Ausgang</h4>
        <div class="col-12 faq-item" data-tags="5.4.4i stable update locale stat systemd fahrzeug soc manuell profil quellzeit wallbox pv kurve wh efy phase rampe waermepumpe budget">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4i</span>
                        Was korrigiert das Stable-Release 5.4.4i?
                    </h5>
                    <ul>
                        <li><strong>Update unabhängig von der Systemsprache:</strong> Web-Launcher, Community-Bootstrap und systemd-Worker führen steuernde Dateitypprüfungen in einer festen C-Locale aus. Lokalisierte <code>stat</code>-Ausgaben lehnen zulässige root-kontrollierte Pfade dadurch nicht mehr fälschlich ab; Eigentümer-, Modus-, Symlink- und Hardlinkschutz bleiben bestehen.</li>
                        <li><strong>Manueller Fahrzeug-SoC:</strong> Ein manuell gespeicherter Wert erscheint mit seinem echten Aktionszeitpunkt und der eindeutigen Profil-, Wallbox- und Steckbindung. Mehrdeutige oder nicht angeschlossene Zustände werden nicht geraten. Die Korrektur ist lesend und sendet keinen Hardwarebefehl.</li>
                        <li><strong>PV-Kurve und Wh-Entscheid:</strong> Eine laufende Ladung bleibt bei einem kleinen Leistungsdefizit zunächst am physischen Mindeststrom. Erst der bestehende Energiezähler entscheidet nach dem konfigurierten Wh-Rahmen über die nächste Reduktion. Eindeutiger Netzbezug und harte Schutzgrenzen bleiben vorrangig.</li>
                        <li><strong>Endgültiger Stopp:</strong> Eine zentrale Prioritäts- oder Schutzentscheidung mit 0 A versiegelt Strom- und Phasenausgang für den Zyklus. Alte Rampen- oder Phasenabsichten können die Ladung danach nicht wieder öffnen.</li>
                        <li><strong>Treibervertrag:</strong> EFY-Herstellerautonomie, elektrische Phasenreserve und direkt kommandierbare Phasen werden getrennt abgebildet. Das Release behauptet keine physisch bestätigte einphasige EFY-Umschaltung. Die zentrale Stromstabilisierung wird nicht erneut durch nachgelagerte Rampen begrenzt; eine Erhöhung bleibt an frischen Gerätezustand, Budget und Schutzgrenzen gebunden.</li>
                        <li><strong>Flexible Verbraucher:</strong> Reale Last, gebundener Startvorgang und bloßer Startwunsch werden getrennt bilanziert. Eine inaktive Wärmepumpe reserviert nicht dauerhaft Wallboxbudget. Eine neue Wärmepumpen-Startfreigabe benötigt die vollständig zugewiesene Startleistung; ein nach Neustart frisch bestätigtes Aktorsignal stellt nur seine bestehende lokale Haltezeit wieder her und bleibt dem Safety-Veto untergeordnet.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4h: bestätigter Update-Systemjob</h4>
        <div class="col-12 faq-item" data-tags="5.4.4h stable update systemjob start worker systemd fehlermeldung bootstrap">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4h</span>
                        Was korrigiert das Stable-Release 5.4.4h?
                    </h5>
                    <ul>
                        <li><strong>Realer Start statt Queue-Erfolg:</strong> Dispatcher und Worker binden den Auftrag an dieselbe aktive systemd-Unit und MainPID. Erst nach der beidseitigen Bestätigung beginnen Ziel-Updater oder Produktpfad. Der installierte Dispatcher löst auch Release und Download erst danach auf; der eigenständige Community-Bootstrap darf das private Zielrelease vorab binden, führt es aber noch nicht aus.</li>
                        <li><strong>Verständliche Startfehler:</strong> Ein nie angelaufener oder vor der Bestätigung beendeter Worker liefert einen konkreten Grund und den passenden Reparaturweg. Seine frühe Ausgabe bleibt im Updateprotokoll erhalten.</li>
                        <li><strong>Keine falsche Unverändert-Aussage:</strong> Nach bestätigtem Ausführungsbeginn wird ein Signal oder harter Prozessverlust als prüfpflichtiger Zwischenzustand angezeigt. Vor einem erneuten Start sind Protokoll, Backup, Rücklauf und Abschlussstatus zu prüfen.</li>
                        <li><strong>Kompatibel:</strong> Bisherige numerische Abschlusswerte bleiben lesbar. EMS-, Speicher-, Wallbox-, Wärme- und Direktvermarktungsregelung ändern sich nicht.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4g: Update, Backup, openWB Pro und SoC-Wahrheit</h4>
        <div class="col-12 faq-item" data-tags="5.4.4g stable update backup retention config historie openwb pro phasenwechsel fahrzeug soc bluelink mqtt prognose direktvermarktung">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4g</span>
                        Was korrigiert das Stable-Release 5.4.4g?
                    </h5>
                    <ul>
                        <li><strong>Updateablauf:</strong> Vollbackup und ruhende Nachsicherung bleiben vollständig verifiziert, werden aber nicht unmittelbar mehrfach über denselben Datei- und Hashbestand gelesen. Die Oberfläche zeigt Sicherung bei laufender Anlage, kurze Unterbrechung, Dateiaustausch und Wiederanlauf getrennt, toleriert die erwartbare Webunterbrechung bis 120 Sekunden und gibt genau einen klaren Abschluss aus.</li>
                        <li><strong>Backupgrenzen:</strong> Zielbestand sind drei verifizierte Systemfamilien und drei Web-Sicherungen. Aktive Schutz- oder Recovery-Bindungen dürfen diese Grenze vorübergehend überschreiten, ohne Updateabbruch oder erzwungene Löschung. Nicht verifizierbare oder unbekannte Bestände bleiben außerhalb der Rotation erhalten und werden eindeutig benannt.</li>
                        <li><strong>Config und Tageshistorie:</strong> Die neuesten 20 eindeutig automatischen Config-Snapshots bleiben erhalten; über <em>Dauerhaft lokal sichern</em> markierte, Migrations- und unbekannte Stände sind geschützt. Detailhistorien werden erst nach 30 Tagen und nur mit bestätigtem Langzeit-Datensatz entfernt. Ein bestehendes Tagesarchiv wird nie durch einen kürzeren, abweichenden oder konkurrierend ausgetauschten Bestand ersetzt.</li>
                        <li><strong>openWB Pro:</strong> Bestätigte Zielphase, tatsächlich genutzte Phasen, laufende Sequenz und 480-Sekunden-Schutzfrist bleiben getrennt. Nach der kurzen Geräteunterbrechung darf der Mindeststrom wieder angeboten werden; die lange Frist sperrt nur den nächsten Phasenwechsel. Temporäre Nullanker, veraltete Stromshadows und Prozessneustarts blockieren den sicheren Wiederanlauf nicht zirkulär. Ein vollständig finanziertes dreiphasiges PV-Minimum erzeugt kein falsches 1p-Zwischenziel.</li>
                        <li><strong>PV-Budget und Messruhe:</strong> Ein belegter batterieneutraler PV-Sink bleibt ohne Netz- oder Akkuentladefreigabe verfügbar. Der 1p-/3p-Start-Hold erzeugt kein Zusatzbudget; ein einzelner Grid-/PM-Glitch darf einen bestätigten positiven Ausgang höchstens zehn Sekunden ohne neuen Hardwarebefehl halten.</li>
                        <li><strong>Fahrzeugstart:</strong> Das begrenzte CP-Wake-up benötigt dieselbe Stecksession, positives Budget und alle Schutzfreigaben. Ein alter Energiezähler oder Lademarker beweist keine aktuelle Ladeannahme. Der manuelle WB2-Start verändert keinen WB1-Plan und zeigt verständliche Backendfehler statt der pauschalen Meldung „Network error“.</li>
                        <li><strong>Fahrzeug-SoC:</strong> Bluelink, MQTT und openWB transportieren den echten Quellzeitpunkt. Retain, Statusheartbeat und Dateiänderung verjüngen keinen Wert. Planner, Tracker, Wallbox, Wärme und Frontend verwenden dieselben Alters-, Veto-, Steck-, Wallbox-, Fahrzeug- und Profilbindungen. 0 bis 100 Prozent bleiben gültig; Boolesche, nicht endliche und außerhalb liegende Werte werden abgewiesen.</li>
                        <li><strong>Prognose und Direktvermarktung:</strong> Eine unvollständige oder reine Aktions-DV-Trajektorie blendet Standard-PV, Standard-SoC und PV-kWh nicht aus. Headroom-Fenster erhalten eine kanonische Policy-ID; die DV-SoC-Linie bleibt eine rein lesende Backend-Projektion.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4f: PV-Start, Backup-Zielbestand, Produktrechte und Matter-Reset</h4>
        <div class="col-12 faq-item" data-tags="5.4.4f stable wallbox pv kurve null budget speicher direktvermarktung topologie update rechte installationszentrale backup drei generationen matter reset kopplung docker">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4f</span>
                        Was korrigiert das Stable-Release 5.4.4f?
                    </h5>
                    <ul>
                        <li><strong>PV-Kurvenstart:</strong> Belegter physischer PV-Überschuss kann ein startbereites einphasiges Fahrzeug ohne unnötige Verzögerung über die Mindestleistung bringen. Der separat belegte batterieneutrale PV-Anteil wird nicht erneut durch einen bereits von der Speicheraufnahme beeinflussten Netzpunktwert verkleinert. Speicherbudget, gemeinsames Wallboxbudget sowie Hausanschluss-, Fahrzeug- und Hardwaregrenzen bleiben wirksam; Netzladen oder zusätzliche Batterieentladung werden dadurch nicht freigegeben.</li>
                        <li><strong>Kein falscher 0-kW-Zwischenstand:</strong> Der Manager bindet das sichtbare Budget an Regelzyklus, Modus und Revision. Ein unvollständiger Übergang erscheint als <code>--</code>; ein bestätigtes Sicherheits-, Stopp- oder Regelbudget von 0&nbsp;kW bleibt sofort sichtbar. Alte Payloads bleiben darstellbar und blenden höchstens den ersten unerklärten Nullsatz nach einem positiven Budget aus.</li>
                        <li><strong>Wallboxanzahl:</strong> Die Bezeichnung <code>Multi</code> allein erzeugt keine zweite Wallbox mehr. Ein vorhandenes leeres oder abgeschaltetes WB2-Typfeld verhindert auch intern Discovery, Instanziierung, Planung und Speicheranrechnung. Fehlt das Feld in einer echten Altinstallation vollständig, bleibt deren bisherige Dual-openWB-Autoerkennung erhalten.</li>
                        <li><strong>Solar-Summenpunkt:</strong> Desktop und Mobil enthalten ein dynamisches Erzeugungsaggregat. Es erscheint, sobald Konfiguration, persistierte Topologie oder eine kohärente Live-Bilanz einen Zusatzwechselrichter belegt. Der externe Anteil wird nicht doppelt addiert; gespeicherte Nutzerpositionen bleiben erhalten.</li>
                        <li><strong>Speicherplan und Direktvermarktung:</strong> Fehlende, unvollständige, ungültige oder planfremde SoC-Prognosen werden eindeutig benannt. Ersetzt eine Direktvermarktungsaktion die klassische Prognose, unterscheidet die Anzeige zwischen geplant, angefordert und bestätigt wirksam. Die bestätigte Wirkung muss kanonisch und konsistent an exakt dieselbe aktuelle Planrevision gebunden sein; sonst bleibt sie als nicht belegt markiert.</li>
                        <li><strong>PV-Topologiedatei:</strong> Der Ziel-Updater stellt für die beibehaltene <code>external_pv_topology.json</code> den vorgesehenen gemeinsamen Lesemodus <code>0664</code> wieder her, ohne andere Rechteverträge zu lockern.</li>
                        <li><strong>Backup-Zielbestand:</strong> Der Zielbestand beträgt maximal drei automatisch verwaltete System-Backup-Familien und separat maximal drei Web-Installer-Sicherungen. Schutzbindungen dürfen die Zielgrenzen vorübergehend überschreiten; ungeschützte Altbestände werden weiter sicher bereinigt und die offene Zielgrenze bleibt sichtbar.</li>
                        <li><strong>Installationszentrale:</strong> Der private Downloadbereich bleibt geschützt. Direkter Ziel-Updater und Installationszentrale teilen denselben root-eigenen Lock; sichere Altmodi werden vor jeder Mutation normalisiert. Ein unsicherer Knoten bricht vor Produkt- und Dienständerungen kontrolliert ab, ein belegter Lock fordert zum Warten auf. Beim Dateiaustausch erhält nur der betriebene Produktbaum definierte Leserechte. Vor dem Dienststart prüft der Updater die PHP-Pfadauflösung und die Installer-Importkette real als <code>www-data</code>; Konfigurationen, Zugangsdaten, Laufzeitdaten und die private Service-Pythonumgebung bleiben separat geschützt. Liegt die Installation unter einem privaten Home-Pfad, ergänzt der Updater auf echten benötigten Vorfahren nur das Traversierrecht; Auflisten, Lesen und Schreiben bleiben gesperrt.</li>
                        <li><strong>Matter-Kopplung:</strong> Die Matter-Seite kann die Kopplung über einen eng freigegebenen Bare-Metal- oder Docker-Auftrag zurücksetzen. Zufällige Stage-Reste sind unverbindlich und bleiben unangetastet; erst feste Prepare-, Quarantäne- und Receipt-Namen mit passendem Marker autorisieren die Fortsetzung. Das Parent-Receipt ist derselbe Marker-Inode unter einem zweiten Namen. Update-, Rechte- und HA-Läufe schützen auch den Stage-Präfix. Bare Metal bindet Konfiguration, Unit und Eigentümervertrag nach dem Reset erneut; Nutzer-<code>Aus</code> gewinnt und ein Resetfehler nach dem Stop lässt Matter gestoppt. Eine fremde Kollision bleibt unangetastet und wird mit einer konkreten Prüf- und Umbenennungsanweisung gemeldet. Docker zeigt keine Bare-Metal-systemd-Meldung. Historische Rechtefehler werden zuerst über den regulären Update-/Rechteweg behoben; ein älteres Docker-Image ohne den neuen Vertrag verbraucht den Auftrag nicht.</li>
                        <li><strong>Wallbox bei Netzbezug:</strong> Gewöhnlicher Netzbezug wird zunächst bis zum physischen Mindeststrom ausgeregelt. Erst der gemeinsame Wh-Integralvertrag darf danach einen 3-zu-1-Phasenwechsel beziehungsweise Stopp auslösen; ein paralleler Direct-0-A-Pfad kann diese Reihenfolge nicht umgehen. Harte Nutzer-, Hausanschluss-, Reserve-, Daten- und Hardware-Vetos bleiben sofort wirksam.</li>
                        <li><strong>DV-Fahrplan und SoC:</strong> Semantisch gleiche Viertelstunden erscheinen zusammenhängend, echte Preis-, Verkaufs-, Reserve-, Budget- und Vertragsgrenzen bleiben getrennt. Unbelegte Lücken werden als <code>EVIDENCE_LIMIT</code> sichtbar. Standard-PV, Standard-SoC und Tagessummen bleiben erhalten; die zusätzliche DV-SoC-Linie ist rein lesend und rechnet im bereits laufenden Slot nur mit der Restdauer. Sie erzeugt keine Auswahl, Befehlsfreigabe oder Hardwarewirkung.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4e: Webupdate mit RAM-Disk</h4>
        <div class="col-12 faq-item" data-tags="5.4.4e stable update ramdisk tmpfs rücklauf rechte ha shadow">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4e</span>
                        Was korrigiert das Stable-Release 5.4.4e?
                    </h5>
                    <ul>
                        <li><strong>Produktive RAM-Disk:</strong> Das exakt bestätigte <code>tmpfs</code> unter <code>/var/www/html/ramdisk</code> wird beim Webupdate als beabsichtigter Laufzeit-Mount akzeptiert. Eine ausdrücklich in der Release-Löschliste benannte Altdatei wird darin fd-gebunden über den eigenen Mountroot entfernt. Andere fremde oder unbestätigte Mounts bleiben gesperrt.</li>
                        <li><strong>Rücklaufrechte:</strong> Nach einem fehlgeschlagenen Dateiaustausch werden die bekannten Rechte von <code>data</code>, <code>logs</code>, <code>tmp</code> und <code>ramdisk</code> vor dem Neustart des vorherigen Dienstsatzes wiederhergestellt.</li>
                        <li><strong>Kein zusätzliches Zeit-Endgate:</strong> Master und Slave übergeben ihre aktivierten Regelungsdienste an den HA-Manager. Shadow-Systeme sowie zuvor aktive, aber deaktivierte Dienste werden direkt wiederhergestellt.</li>
                        <li><strong>Regelung unverändert:</strong> Speicher-, Wallbox-, Wärme-, Tarif- und Direktvermarktungslogik entsprechen 5.4.4d.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4d: einfacher Updateweg und bestätigte Webaktionen</h4>
        <div class="col-12 faq-item" data-tags="5.4.4d stable update backup rechte buttons csrf ha bluelink wallbox hausabsicherung reserve">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4d</span>
                        Was ändert das Stable-Release 5.4.4d?
                    </h5>
                    <ul>
                        <li><strong>Ein vollständiger Ziel-Updater:</strong> Der heruntergeladene Release-Updater erstellt das Vollbackup, hält die Dienste nur für ruhende Nachsicherung und Projektion kurz an, repariert bekannte Rechte und startet die benötigten Dienste neu. Nutzer-<code>.git</code>, lokale Produktänderungen und fehlende Release-Dateien blockieren nicht.</li>
                        <li><strong>Abbruch mit Lösung:</strong> Bei <code>ENOSPC</code>, <code>EROFS</code>, <code>EACCES</code> oder mehreren gleichrangigen Installationen zeigt die Ausgabe den betroffenen Pfad beziehungsweise die Kandidaten und einen konkret ausführbaren nächsten Befehl.</li>
                        <li><strong>Alle sichtbaren zustandsändernden Aktionen:</strong> Die WebUI-Buttons verlangen Anmeldung und CSRF-Schutz und melden Erfolg erst nach Prüfung von HTTP-Status, Antwort und Teilfehlern. Ab 5.4.5 verwendet der Rechte-Button einen eigenen root-eigenen Rechteauftrag ohne Vollbackup, Releasewechsel oder Dienstneustart. Damit ist der Softwarevertrag geprüft; nicht jeder physische Aktor wurde dafür im Feld betätigt.</li>
                        <li><strong>Modus 5, HA und Bluelink:</strong> Private Datenverzeichnisse verwenden <code>02770</code>, der gewählte Kompatibilitätsmodus <code>02775</code> bleibt möglich. Eine HA-Lease wird nur bei exakt passender Rolle und Peer-Bindung übernommen. Ein bewusst leerer aktueller Bluelink-Token wird nicht durch ältere Fallbacks ersetzt.</li>
                        <li><strong>Wallbox-Hausgrenze:</strong> Hausabsicherung und Wallbox-Reserve begrenzen das gemeinsame Ladeziel in allen von E3DC-Control geführten Modi phasenbezogen. In <em>Aus / autonom</em> muss dieselbe Grenze in der Wallbox beziehungsweise im Ladeprofil abgesichert sein, weil E3DC-Control dort keine Strombefehle mehr sendet. Mangels echter PCC-Phasen-RMS-Messung bleibt <code>P/230</code> reine Diagnose; eine dynamische Subtraktion tatsächlicher Hausverbraucher wird nicht behauptet.</li>
                        <li><strong>PV-Ersatzrahmen und faire Verteilung:</strong> Ohne Nutzer- und E3DC-Systemwert ist Netzladen nicht möglich. Für PV-Laden bleiben 35 A je Phase minus Reserve als Ersatzrahmen. Mehrere Ladepunkte teilen den verfügbaren Phasenrahmen ohne pauschale Halbierung; ausdrücklich ungültige Grenzwerte sperren mit Korrekturanweisung.</li>
                        <li><strong>Honda e und andere Fahrzeugprofile:</strong> Ein ausdrücklich ausgewähltes 1p-Fahrzeugprofil bindet die wirksame Lastphase auch an einer festen dreiphasigen E3/DC-Wallbox. Ohne einen solchen Beleg bleibt die Regelung konservativ bei der Wallboxtopologie.</li>
                        <li><strong><code>wbminsoc</code> während der Ladung:</strong> Eine Anhebung über den aktuellen Speicher-SoC entzieht sofort die Akku-Unterstützung. Ausreichender echter PV-Überschuss darf die Ladung weitertragen; andernfalls wird der Strom abgesenkt oder unterhalb der Mindestleistung gestoppt.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4c: Git-unabhängiges Update und Reparatur</h4>
        <div class="col-12 faq-item" data-tags="5.4.4c stable update bootstrap backup reparatur git dienststopp finalizer bootblock">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4c</span>
                        Was ändert das Stable-Release 5.4.4c am Update?
                    </h5>
                    <ul>
                        <li><strong>Nutzer-Git ist irrelevant:</strong> Der Ziel-Updater sichert den betriebenen Bestand und ersetzt lokale Produktänderungen, fehlende Dateien oder falsche Rechte direkt aus dem veröffentlichten Release. Ein altes oder beschädigtes <code>.git</code>-Verzeichnis blockiert nicht.</li>
                        <li><strong>Eine kurze Unterbrechung:</strong> Das Vollbackup entsteht bei laufenden Diensten. Danach werden die Dienste genau einmal kurz gestoppt, die nun ruhenden veränderlichen Daten nachgesichert und Produktdateien, Rechte, Core-Units sowie Launcher ausgetauscht.</li>
                        <li><strong>Direkter Wechsel:</strong> Der normale Pfad verwendet weder den alten Release-Finalizer noch seine Same-Filesystem-Bedingung oder den persistenten Recovery-Bootblock. Anschließend werden die benötigten Dienste neu gestartet und der installierte Stand geprüft.</li>
                        <li><strong>Eindeutiger Fehlerstand:</strong> Scheitert der Austausch nach der ersten Produktänderung, werden Vollbackup und die neuere ruhende Daten-Nachsicherung wiederhergestellt, bevor frühere Dienste erneut anlaufen. Ein bereits bestätigter Zielstand bleibt bei einem späteren Bereinigungsfehler erhalten.</li>
                        <li><strong>Rollenrichtig:</strong> Standalone-Dienste starten ohne Zusatzbedienung. Im HA-Betrieb gibt ein einziges lokales Starttor die verwalteten Dienste nur mit gültiger Owner-Lease frei; Shadow bleibt read-only.</li>
                        <li><strong>Reparatur derselben Version:</strong> Der Update-Button darf denselben Stable-Stand erneut installieren. Die Versionsanzeige ist rein informativ und blockiert den Start weder bei gleicher Version noch bei einem fehlgeschlagenen Netzwerkcheck.</li>
                        <li><strong>Einmalige Altstandsbrücke:</strong> Erreicht ein defekter 5.4.4b-Launcher den neuen Updater noch nicht, kopiere einmalig <code>e3dc-update-bootstrap</code> auf den Raspberry Pi und starte <code>sudo /bin/sh ./e3dc-update-bootstrap</code>.</li>
                        <li><strong>Keine Regelungsänderung:</strong> EMS-, Speicher-, Wallbox-, Wärmepumpen-, Direktvermarktungs- und Hardwarelogik entsprechen unverändert 5.4.4b.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4b: universelles Update und klare Verbraucherbudgets</h4>
        <div class="col-12 faq-item" data-tags="5.4.4b stable update bootstrap docker backup recovery wallbox predump waermepumpe pm direktvermarktung">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4b</span>
                        Was enthält das Stable-Release 5.4.4b?
                    </h5>
                    <ul>
                        <li><strong>Ein aktueller Ziel-Updater:</strong> Weboberfläche, Konsole, Installer-Menü und <code>e3dc-update-bootstrap</code> starten denselben Hintergrundauftrag. Eine laufende Einzelinstanz wird unabhängig von Benutzer- und Ordnernamen erkannt; mehrere gleichrangige Instanzen werden aufgelistet und nicht geraten.</li>
                        <li><strong>Kurze Unterbrechung und belegter Rückweg:</strong> Zielcode und vollständiges Backup werden vor dem Writer-Stopp vorbereitet. Erst für die abschließende Projektion werden die Dienste gestoppt. Fehler nennen Ursache, Systemzustand und den nächsten sicheren Befehl.</li>
                        <li><strong>Docker auf dem Host:</strong> Der Compose-Helfer prüft Image, Version, Start und Healthcheck. Scheitert der Kandidat, wird er gestoppt und der gebundene Ausgangsstand wiederhergestellt; <code>v5.3.2b</code> bleibt der unveränderte Docker-Rollback-Root.</li>
                        <li><strong>Wallbox und Pre-Dump:</strong> Echter PV-Überschuss wird nicht durch ein kleineres Storage-Budget beschnitten. Pre-Dump autorisiert nur die getrennte zusätzliche Batterieentladung. Eine allein aktive openWB Pro kann mit 0,1 A regeln, und eine ausstehende Phasenempfehlung beendet die laufende Ladung nicht unnötig.</li>
                        <li><strong>Wärmepumpe und Diagnose:</strong> <code>wp_type = 6</code> liest einen E3DC-Leistungsmesser nur bei vollständigen Verbraucherwerten. Erzeugung wird fail-closed abgewiesen. Das Dashboard zeigt fehlendes Wärmepumpen-Startbudget und seine Weitergabe verständlich an.</li>
                        <li><strong>Direktvermarktung:</strong> Endkundentarife werden nicht als belastbare Direktvermarktungs-Marktpreise behandelt; ungeeignete Preisslots öffnen kein wirtschaftliches DV-Fenster.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4a: Phasenumschaltung, taktfreie Ladekurve und Glitch-Schutz</h4>
        <div class="col-12 faq-item" data-tags="5.4.4a stable update bootstrap community hintergrund installationsordner benutzer rolle git dirty chmod metadaten">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4a</span>
                        Was enthält das Stable-Release 5.4.4a?
                    </h5>
                    <p>Kopiere nur die veröffentlichte Datei <code>e3dc-update-bootstrap</code> an einen beliebigen Ort auf den Raspberry Pi und starte sie dort:</p>
                    <pre>sudo /bin/sh ./e3dc-update-bootstrap</pre>
                    <ul>
                        <li><strong>Keine Pfadkenntnis nötig:</strong> Der damit gestartete veröffentlichte Updatepfad erkennt Installationsroot, Installationsbenutzer und Anlagenrolle selbst. Ein vorgeschaltetes <code>chmod</code> und weitere Argumente sind nicht erforderlich.</li>
                        <li><strong>Eindeutig oder Stopp:</strong> Mehrere gleichrangige Installationen oder eine widersprüchliche Rolle werden angezeigt und nicht erraten.</li>
                        <li><strong>Arbeitet im Hintergrund:</strong> Nach der Annahme läuft derselbe root-eigene systemd-Auftrag weiter, den auch Weboberfläche, Konsole, Installer-Menü und automatische Updateprüfung verwenden. Das SSH-Fenster kann geschlossen werden.</li>
                        <li><strong>Kein Alt-Updater-Gate:</strong> Der vorhandene Updater, lokale Git-Metadaten, Dirty-Status und frühere Dateimodi entscheiden nicht über den Start. Alte Pfadmetadaten werden auf den eindeutig erkannten Bestand normalisiert.</li>
                        <li><strong>Sicherer Ablauf bleibt:</strong> Der Ziel-Updater prüft das Backup, stoppt Writer und Dienste, kopiert Dateien, setzt Rechte und bestätigt Dienststart und Gesundheit. Unsichere Pfade, konkurrierende Writer und fehlgeschlagene Backup- oder Healthchecks bleiben harte Stopps.</li>
                        <li><strong>Keine Regelungsänderung:</strong> EMS-, Direktvermarktungs-, Wallbox- und Hardwarelogik entsprechen unverändert 5.4.4.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.4: konsolidiertes Update für heterogene Altanlagen</h4>
        <div class="col-12 faq-item" data-tags="5.4.4 stable update altanlage snapshot wallbox netzladen entladungsschutz direktvermarktung ladekurve">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.4</span>
                        Was enthält das Stable-Release 5.4.4?
                    </h5>
                    <ul>
                        <li><strong>Ein Ziel-Updater:</strong> Web- und Downloadpfad starten den veröffentlichten Updater aus einem root-eigenen Snapshot und binden ihn an den tatsächlichen Installationsroot. Nach geprüftem Backup und Dienststopp werden Produktdateien, Rechte und eng bekannte Altzustände auf den Releasezustand gebracht.</li>
                        <li><strong>Wallbox-Fortschritt:</strong> Bestätigte Stromvorgaben bleiben im Heartbeat erhalten; nach einem unterbrochenen openWB-Pro-Phasenwechsel wird die alte ausgangslose Generation anhand eines frischen Geräte-Readbacks abgeschlossen, bevor neu entschieden wird. Netzladen benötigt eine eigene aktuelle Freigabe.</li>
                        <li><strong>Entladungsschutz:</strong> Der Speicher wird nur bei frisch gemessener Fahrzeuglast für die Wallbox zurückgehalten. Alte Sollwerte oder frühere Holds allein können keinen unnötigen Netzbezug halten.</li>
                        <li><strong>Direktvermarktung:</strong> Die WebUI zeigt nur den an Plan, Slot und bestätigte Phase-5-Wirkung gebundenen effektiven Speicherplan. Bei fehlender oder widersprüchlicher Evidenz bleiben klassische Zielkurve und Leistung leer.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3s: fehlender Backup-Root im Download-Bootstrap</h4>
        <div class="col-12 faq-item" data-tags="5.4.3s stable update bootstrap backup root sicherung dienste rechte health">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3s</span>
                        Was korrigiert das Stable-Release 5.4.3s?
                    </h5>
                    <ul>
                        <li><strong>Erster Sicherungspfad:</strong> Der administrative Root-Download-Bootstrap legt einen wirklich fehlenden kanonischen Backup-Root sicher an. Ein bereits vorhandener unsicherer oder widersprüchlicher Pfad bleibt gesperrt.</li>
                        <li><strong>Unveränderter Ablauf:</strong> Danach werden das Backup erstellt und geprüft, die Dienste gestoppt, Dateien und Rechte aktualisiert sowie die Dienste gestartet und ihr Zustand geprüft.</li>
                        <li><strong>Keine Regelungsänderung:</strong> EMS-, Direktvermarktungs-, Wallbox- und Hardwarelogik ändern sich nicht.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3r: HA-Rollenanker aus gebundener Rolle und Peer</h4>
        <div class="col-12 faq-item" data-tags="5.4.3r stable update bootstrap ha rolle peer rollenanker backup writer">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3r</span>
                        Was korrigiert das Stable-Release 5.4.3r?
                    </h5>
                    <ul>
                        <li><strong>Gebundener HA-Verbund:</strong> Der ausdrücklich mit Rolle und Peer gebundene Download-Bootstrap darf einen wirklich fehlenden HA-Rollenanker aus dieser bereits bestehenden Bindung erzeugen.</li>
                        <li><strong>Sicherer Zeitpunkt:</strong> Die Erzeugung erfolgt erst nach verifiziertem Backup und bestätigter Writer-Ruhe.</li>
                        <li><strong>Keine Regelungsänderung:</strong> EMS-Regelung und Hardwareausgänge ändern sich nicht.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3q: absoluter visudo-Pfad im Bootstrap-Finalizer</h4>
        <div class="col-12 faq-item" data-tags="5.4.3q stable update bootstrap visudo pfad finalizer">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3q</span>
                        Was korrigiert das Stable-Release 5.4.3q?
                    </h5>
                    <ul>
                        <li><strong>Eindeutiger Aufruf:</strong> Der Finalizer des administrativen Download-Bootstraps verwendet den absoluten Pfad <code>/usr/sbin/visudo</code>.</li>
                        <li><strong>Unabhängig vom Root-Pfad:</strong> Ein verkürzter Root-<code>PATH</code> verhindert den Abschluss dadurch nicht mehr.</li>
                        <li><strong>Keine Regelungsänderung:</strong> EMS-Regelung und Hardwareausgänge ändern sich nicht.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3p: Git-Metadaten beim Installationsbenutzer</h4>
        <div class="col-12 faq-item" data-tags="5.4.3p stable update bootstrap git eigentuemer installationsbenutzer">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3p</span>
                        Was korrigiert das Stable-Release 5.4.3p?
                    </h5>
                    <ul>
                        <li><strong>Passender Repository-Eigentümer:</strong> Der administrative Download-Bootstrap erzeugt die neue <code>.git</code>-Fläche als den zuvor eindeutig gebundenen Installationsbenutzer.</li>
                        <li><strong>Sicherheitsvertrag unverändert:</strong> Verifiziertes Backup, bestätigte Writer-Ruhe und sämtliche Safety-Gates bleiben verpflichtend.</li>
                        <li><strong>Keine Regelungsänderung:</strong> EMS-Regelung und Hardwareausgänge ändern sich nicht.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3o: robuster Altinstallations-Bootstrap und passiver DV-Ladeblock</h4>
        <div class="col-12 faq-item" data-tags="5.4.3o stable update bootstrap altinstallation git rechte systemd direktvermarktung ladeblock">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3o</span>
                        Was ändert das Stable-Release 5.4.3o?
                    </h5>
                    <ul>
                        <li><strong>Unabhängiger Rettungsweg:</strong> <code>e3dc-update-bootstrap</code> lädt den veröffentlichten Stable-Tag samt Commit in einen root-eigenen temporären Checkout. Der vorhandene Alt-Updater und seine <code>.git</code>-Metadaten liefern keine Autorität.</li>
                        <li><strong>Normalisierung erst nach Sicherung und Stillstand:</strong> Bekannte Release-Dateien, Rechte und Units werden erst nach verifiziertem Backup und bestätigter Writer-Ruhe auf den Zielzustand projiziert. Pfadflucht, Symlinks, Spezialdateien, zusätzliche Hardlinks, konkurrierende Updates sowie fehlgeschlagene Backup- oder Healthchecks bleiben harte Stopps.</li>
                        <li><strong>Kandidatloser passiver DV-Ladeblock:</strong> Ein bewusst fehlender diagnostischer Plankandidat verhindert den vollständig an Plan, Slot, DV-Owner und Ausgang gebundenen sicheren 0-W-Ladeblock nicht mehr. Laden oder Entladen wird dadurch nicht neu autorisiert.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3n: pfadgenauer Rollenanker im Update-Rückweg</h4>
        <div class="col-12 faq-item" data-tags="5.4.3n stable update backup recovery restore rollenanker root www-data">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3n</span>
                        Was korrigiert das Stable-Release 5.4.3n?
                    </h5>
                    <ul>
                        <li><strong>Kanonischer Rollenanker:</strong> Ausschließlich <code>/etc/e3dc-control/instance_role.json</code> wird mit den vorgeschriebenen Metadaten <code>root:www-data 0640</code> als privilegierte Restorequelle akzeptiert.</li>
                        <li><strong>Private Sicherung:</strong> Die Backup-Payload bleibt <code>root:root 0600</code>. Alle anderen privilegierten Pfade sowie falsche Eigentümer, Gruppen, Modi, Links, ACLs, Attribute oder Identitätsdrift bleiben strikt fail-closed.</li>
                        <li><strong>Keine Regelungsänderung:</strong> EMS-, HA-, Wallbox-, Wärme- und Direktvermarktungsentscheidungen sowie Hardwareausgänge entsprechen unverändert 5.4.3m.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3m: eindeutiger Update-Rückweg und openWB-Pro-Start</h4>
        <div class="col-12 faq-item" data-tags="5.4.3m stable update ziel updater rollenanker notifier recovery openwb pro phase sofort preislimit">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3m</span>
                        Was korrigiert das Stable-Release 5.4.3m?
                    </h5>
                    <ul>
                        <li><strong>Enger Rollenanker-Normalpfad:</strong> Ausschließlich der vollständig versiegelte Ziel-Updater darf bei einem über Git-Ancestry als echt vorwärtsgerichtet belegten Releasewechsel einen wirklich fehlenden Rollenanker einmalig auf <code>off</code> projizieren. Die Rolle muss exakt <code>off</code> und der HA-Peer leer sein; Bootstrap, Reinstall, Rollback, <code>master</code>, <code>slave</code>, <code>shadow</code> und widersprüchliche Bestände bleiben gesperrt.</li>
                        <li><strong>Kein eigener Drop-in-Konflikt:</strong> Notifier-Schreibvorgänge legen ihr privates Staging außerhalb von <code>*.service.d</code> an. Ein eigener Altordner wird nur root-eigen, stabil gebunden und exakt leer entfernt. Bei einer optional fehlenden Unit bleibt neben dem Recovery-Startschutz nur das bytegenau kanonische RAM-Disk-Drop-in zulässig.</li>
                        <li><strong>Update-Sicherheitsbeleg ohne Forward-Auto-Resume:</strong> Nach verifiziertem Backup und vor der ersten Produktmutation persistiert der versiegelte Normalpfad einen txid-, ziel-, rollen-, backup-, bootblock- und servicegebundenen ausstehenden Beleg (<code>pending</code>) samt Marker und dynamischem <code>00</code>-Startschutz. <code>pending</code> bleibt fail-closed und wird nicht automatisch vorwärts fortgesetzt. Erst der vollständig bestätigte Ziel-, Dienst-, Gesundheits- und Bootvertrag wird dauerhaft <code>committed</code>; danach ist kein Altstand-Rollback mehr zulässig. Bei einem unterbrochenen Abschluss darf nur der exakt eigene Rest bereinigt werden; ein äußerer oder späterer Cleanup-Pfad greift erst bei inaktiver Finalizer-Lease ein. Ältere, fremde, unvollständige oder nicht eindeutig gebundene Recoveryflächen bleiben manuell zu prüfen.</li>
                        <li><strong>openWB-Pro-Phasenvertrag:</strong> Die 480-Sekunden-Sperre beginnt erst nach einem bestätigten realen Phasenausgang. Recovery läuft vor dem Budget-Veto; ein gestrandeter älterer 0-A-Intent darf nur aus seinem eigenen Intent-/ACK-Paar und einem frischen 0-A-/0-W-Gerätereadback ohne neuen Hardwarebefehl geschlossen werden.</li>
                        <li><strong>Bewusster Sofortstart:</strong> Ein neuer WebUI-Auftrag für <em>Sofort bis Preislimit</em> darf ausschließlich die vollständig verbrauchte Wake-up-Episode derselben aktuellen Stecksession einmalig neu öffnen. Preislimit, Nutzer-<code>Aus</code>, Not-Aus, Speicherreserve, Netzpunkt-, Phasen- und Hardwaregrenzen bleiben vorrangig.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3l: gebundener Update-Rückweg und sichere Kernunits</h4>
        <div class="col-12 faq-item" data-tags="5.4.3l stable update backup recovery rollback dirty systemd storage manager piguard auto restart startschutz">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3l</span>
                        Was korrigiert das Stable-Release 5.4.3l?
                    </h5>
                    <ul>
                        <li><strong>Git-gebundener Rückweg:</strong> Der native Ziel-Updater bindet Repository, Ausgangscommit, root-eigenes Transaktionsbackup und Transaktion vor der ersten Dienstmutation. Ein unsicherer oder ausgetauschter Sicherungspfad bleibt gesperrt.</li>
                        <li><strong>Belegte lokale Änderungen:</strong> Bei weiterhin vorhandenen, geänderten Git-Dateien stellt der Rückweg die gesicherten Bytes wieder her und härtet den Dateimodus auf den in <code>old_commit</code> belegten Git-Modus. Staged Indexstände, ungetrackte oder gelöschte Dateien und allgemeine manuelle Restorepfade sind davon nicht neu abgedeckt.</li>
                        <li><strong>Sichere Kernunits:</strong> Nur eine exakt freigegebene ältere Storage-Manager-Unit darf vor dem ersten Dienststopp atomar in den root-eigenen Vertrag migriert werden. PiGuard mit <code>activating/auto-restart</code> wird als zuvor laufender Wächter erfasst; abweichende oder unklare Zustände bleiben fail-closed.</li>
                        <li><strong>Erkannter Recoveryfehler:</strong> Scheitert der updater-eigene Rückweg synchron und nachweisbar, bleibt ein transaktionsgebundener Startschutz für PiGuard und die bekannten Writer bestehen. Der nächste normale Updateversuch stoppt vor einer Mutation, solange dieser Schutz vorhanden oder nur teilweise belegbar ist.</li>
                        <li><strong>Evidenzgrenze:</strong> Der Startschutz ist keine pauschale Zusage für Stromausfall, <code>SIGKILL</code> oder einen Prozessabbruch außerhalb des erkannten Fehlerpfads. HA-, Wallbox-, Speicher-, Wärme- und Direktvermarktungsentscheidungen ändern sich nicht.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3k: zwei gebundene native Alt-Snapshot-Einstiege</h4>
        <div class="col-12 faq-item" data-tags="5.4.3k stable update target updater handoff snapshot installationsnutzer">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3k</span>
                        Was korrigiert das Stable-Release 5.4.3k?
                    </h5>
                    <ul>
                        <li><strong>Zweiter Altübergang:</strong> Zusätzlich zum flaglosen Ziel-Snapshot aus 5.4.3j bleibt auch der ältere native Aufruf mit <code>--target-updater-handoff</code> updatefähig, obwohl er <code>E3DC_BOOTSTRAP_USER</code> vor dem root-eigenen Ziel-Snapshot entfernt.</li>
                        <li><strong>Ein Nutzervertrag:</strong> Beide unterstützten Snapshot-Einstiege binden den lokalen Installationsnutzer erst nach dem Root-Lock aus demselben gültigen Nicht-Root-Eigentümer von Repository und <code>.git</code>.</li>
                        <li><strong>Prüfung vor Zielimport:</strong> Nach der Bindung des versiegelten Snapshots werden Repository, <code>.git</code>, lokales Benutzerkonto und Nutzerwert unmittelbar vor dem ersten Import aus dem Zielcode erneut geprüft.</li>
                        <li><strong>Härtungen unverändert:</strong> Root, <code>www-data</code>, fremde oder unterschiedliche Eigentümer, ein abweichender Nutzerwert und ein ausgetauschtes Repository bleiben gesperrt. Der private Docker-Matter-Storage, die Worker-Umask sowie HA-, Wallbox-, Speicher-, Wärme- und Direktvermarktungslogik ändern sich nicht.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3j: gebundener Altübergang</h4>
        <div class="col-12 faq-item" data-tags="5.4.3j stable update 5.4.2d ziel snapshot installationsnutzer">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3j</span>
                        Was korrigiert das Stable-Release 5.4.3j?
                    </h5>
                    <ul>
                        <li><strong>Gezielter Altübergang:</strong> Der flaglose, root-eigene Ziel-Snapshot eines alten 5.4.2d-Aufrufers kann den lokalen Installationsnutzer wieder sicher binden, obwohl der Aufrufer <code>E3DC_BOOTSTRAP_USER</code> entfernt.</li>
                        <li><strong>Enge Eigentümerprüfung:</strong> Die Ersatzbindung ist nur bei fehlender Variable zulässig. Repository und <code>.git</code> müssen nach dem Root-Lock demselben gültigen lokalen Nicht-Root-Nutzer gehören und werden unmittelbar vor dem Finalizer erneut geprüft. Ein bereits gesetzter Nutzerwert bleibt unverändert, muss aber exakt diesem Eigentümer entsprechen.</li>
                        <li><strong>Fail-closed:</strong> Root, <code>www-data</code>, unterschiedliche oder fremde Eigentümer, ein abweichender Nutzerwert und ein ausgetauschtes Repository bleiben gesperrt. Nach dem Finalizer wird die Aufruferumgebung wiederhergestellt.</li>
                        <li><strong>Privater Docker-Matter-Storage:</strong> Der Container bindet vorhandene Verzeichnisse und reguläre Einzel-Link-Dateien nofollow an dieselbe Mountgrenze; Symlinks, Sonderdateien oder Identitätsdrift stoppen den Start. Nach der descriptorgebundenen Härtung auf <code>0700</code>/<code>0600</code> startet der Matter-Worker mit <code>umask 077</code>, sodass auch neue persistente Fabric-, Endpoint- und Sessiondateien höchstens <code>0600</code> erhalten.</li>
                        <li><strong>Keine Regelungsänderung:</strong> HA-, Wallbox-, Speicher-, Wärme- und Direktvermarktungslogik entsprechen unverändert 5.4.3i; Matter-Protokoll und Kopplung bleiben unverändert.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Stable 5.4.3i: Update, HA und openWB Pro</h4>
        <div class="col-12 faq-item" data-tags="5.4.3i stable update ha matter openwb pro phasen wake-up konsole">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3i</span>
                        Was bringt das Stable-Release 5.4.3i?
                    </h5>
                    <ul>
                        <li><strong>Altübergang:</strong> Ein älterer 5.4.2-Bestand bindet den lokalen Installationsnutzer aus der Repository-Eigentümerstruktur und reicht ihn sicher an den Ziel-Finalizer weiter.</li>
                        <li><strong>HA-Geheimnisse:</strong> Pairingdatei samt temporärer Schreibdatei, Matter-Storage, Config-Backups, <code>e3dc.config.txt</code>, V4-Temp-/Backup-Dateien und V4-Cache bleiben knotenlokal. Die Web-PIN wird nicht in die gefilterte Partnerkonfiguration übernommen; der Cache folgt dem Schutzmodus <code>0660</code>/<code>0664</code>.</li>
                        <li><strong>HA-Altbestände:</strong> Der Sync arbeitet ohne <code>--delete</code>. Wer HA bereits vor 5.4.3i genutzt hat, prüft deshalb beide Knoten auf alte Kopien und rotiert betroffene Zugangsdaten, Web-PIN oder Matter-Kopplung. <code>e3dc_stats.db</code> samt WebPush-Abonnements bleibt bewusst repliziert.</li>
                        <li><strong>openWB Pro:</strong> Ein bis drei Wake-up-Versuche sind möglich, Standard sind drei. Bei Einstellung <code>1</code> darf der erste vollständig belegte Versuch sperren. Boolesche, nicht endliche oder nicht ganzzahlige Werte sind ungültig und fallen in beiden Pfaden auf drei zurück. Nach einem sicheren Phasenwechsel läuft der Strom wieder an; die 480-Sekunden-Sperre schützt nur vor einem weiteren Phasenwechsel.</li>
                        <li><strong>Einmaliger Übergang:</strong> Installationen bis einschließlich 5.4.3f besitzen den Launcher noch nicht. Der erste Wechsel auf 5.4.3i erfolgt daher über die administrative Konsole; danach steht der Dashboard-Weg bereit.</li>
                        <li><strong>Regelung:</strong> Speicher-, Wärme- und Direktvermarktungslogik entsprechen unverändert 5.4.3h.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-layer-group me-2"></i>Stable 5.4.3f: Wartung für Update, Wallbox und Speicherplanung</h4>
        <div class="col-12 faq-item" data-tags="5.4.3f stable update logrotate venv bookworm wallbox direktvermarktung">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.3f</span>
                        Was bringt das Stable-Release 5.4.3f?
                    </h5>
                    <ul>
                        <li><strong>Update:</strong> Historische Gruppen-Schreibrechte im eindeutig gebundenen Benutzer-venv werden eng entfernt und anschließend erneut verifiziert. Die Bare-Metal-Logrotate-Datei wird als reines LF-UTF-8 atomar projiziert und vom echten Systemparser geprüft.</li>
                        <li><strong>Erstinstallation:</strong> Auf einem frischen Bookworm erfolgt der HTTP-Nachweis geschützter Apache-Laufzeitpfade erst, nachdem der Webbaum atomar veröffentlicht wurde.</li>
                        <li><strong>Wallbox:</strong> Beim Wechsel auf <em>Aus / autonom</em> wird nur die alte Startversuchs-Evidenz verworfen. Stecksession, Ladeende-Latch, Manager-Nullanker und Phasenreservation bleiben geschützt.</li>
                        <li><strong>Direktvermarktung:</strong> Das Exportbudget wird pro lokalem Markttag geführt; Auswahlschritt, Anforderung, Ausgabe und Hardwarewirkung werden getrennt in der Speicherhistorie archiviert.</li>
                        <li><strong>Docker:</strong> Der aktuelle Stable-Kandidat wird erst nach realem Containerstart, Digest-, SBOM- und Provenance-Prüfung auf <code>latest</code> befördert.</li>
                        <li><strong>Installation und Update:</strong> Eine frische Bookworm-Installation läuft in einer festen, geprüften Reihenfolge. Fehler werden verständlich gemeldet und ein vorhandener funktionierender Zustand wird nicht durch eine unvollständige Installation ersetzt.</li>
                        <li><strong>Docker:</strong> Installation und Update werden auf dem Docker-Host ausgeführt. Architektur, vorhandene Instanzen und die tatsächlich gestarteten Dienste werden geprüft; ein fehlerhafter neuer Container wird wieder gestoppt.</li>
                        <li><strong>Speicher und Direktvermarktung:</strong> Netzladen benötigt eine belegte Gesamtunterdeckung. DV-Plan, tatsächliche Wirkung und Ausführungseigentümer bleiben getrennt, damit keine konkurrierenden Speicherbefehle entstehen.</li>
                        <li><strong>Wallbox und openWB:</strong> Neue Stecksessions, Reichweite, Startantwort und Ladeende werden zuverlässiger erkannt. Ein kurzer 0-W-Wert beendet die Ladung nicht, und die Phasenwechselsperre blockiert nur einen weiteren Wechsel.</li>
                        <li><strong>Wärmepumpe und Heizstab:</strong> Wallbox, Wärmepumpe und Heizstab teilen den verfügbaren Leistungsrahmen nach der eingestellten Priorität. Nicht genutzte Startleistung wird wieder freigegeben, ohne Schutzzeiten oder Mindestlaufzeiten zu umgehen.</li>
                        <li><strong>Prognose und Ladekurve:</strong> Mit Direktvermarktung erscheint nur die DV-Prognose, sonst nur die Standardprognose. Der aktuelle SoC wird als eigener frischer Messpunkt gezeigt; die Diagramme laden schneller und besitzen einen übersichtlicheren Zeitstrahl.</li>
                        <li><strong>Sicherheit und Rückfall:</strong> Fehlende, veraltete oder widersprüchliche Daten bleiben ohne neue Hardwarefreigabe. Update und Rückfall prüfen Dienste, Rollen und Gesundheit vollständig; Diagnose- und Shadow-Funktionen bleiben ohne Steuerwirkung.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable-Hotfix 5.4.2d: Updateabschluss und Rücklauf</h4>
        <div class="col-12 faq-item" data-tags="5.4.2d stable hotfix update systemd dienst endzustand masken ruecklauf rollback">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.2d</span>
                        Was korrigiert das Stable-Release 5.4.2d?
                    </h5>
                    <ul>
                        <li><strong>Dienst-Endzustand:</strong> Der Updater bewertet erforderliche Dienste nach Enable und Restart anhand ihres belegten systemd-Endzustands. Ein Zwischen-Rückgabecode allein erzeugt keinen falschen Fehlschlag mehr.</li>
                        <li><strong>Optionale Units:</strong> Eine nicht installierte optionale Unit wird beim verifizierten Maskenrücklauf als legitimer fehlender Zustand behandelt.</li>
                        <li><strong>Fail-closed bleibt:</strong> Echte Start-, Masken- oder Wiederherstellungsabweichungen brechen weiterhin ab und halten Writer sowie Aktoren sicher gestoppt.</li>
                        <li><strong>Keine EMS-Änderung:</strong> Speicher-, Direktvermarktungs-, Wallbox-, Wärme-, Prognose- und Hardwaresteuerung entsprechen unverändert 5.4.2c.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable-Hotfix 5.4.2c: Wallbox, Octopus Heat und Docker</h4>
        <div class="col-12 faq-item" data-tags="5.4.2c stable hotfix wallbox modus 5 netzladen predump octopus heat eco docker">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.2c</span>
                        Was korrigiert das Stable-Release 5.4.2c?
                    </h5>
                    <ul>
                        <li><strong>Wallbox-Netzladeslot:</strong> Ein frischer, ausdrücklich gültiger Modus-5-Netzladeslot fällt nach bestandenen harten Schutzprüfungen nicht mehr durch den rein wirtschaftlichen Pre-Dump-Floor auf 0 A.</li>
                        <li><strong>Speicher bleibt geschützt:</strong> Der Slot erzwingt keine Batterieentladung für das Fahrzeug. Nutzer-<code>Aus</code>, manuelle Sperren, Notstromreserve, Hardwarelimits und Datenfrische bleiben vorrangig.</li>
                        <li><strong>Octopus Heat:</strong> Die festen Niedrigtariffenster werden unabhängig vom Eco-Modus über eine lokale Tarifzeitachse abgebildet. Die Wärmepumpe benötigt weiterhin jede aktuelle Freigabe; veraltete oder unpassende Pläne schließen fail-closed.</li>
                        <li><strong>Docker:</strong> Dokumentation und Compose-Hinweise unterscheiden den GHCR-Normalweg vom lokalen Entwickler-Selbstbau und erklären die getrennten Daten-, Log-, ML- und Prognosebeleg-Volumes.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable-Hotfix 5.4.2b: Alt-Updater-Übergang</h4>
        <div class="col-12 faq-item" data-tags="5.4.2b stable hotfix update alt updater finalizer snapshot rollback">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.2b</span>
                        Was korrigiert das Stable-Release 5.4.2b?
                    </h5>
                    <ul>
                        <li><strong>Erneute Zielbindung:</strong> Ein bereits vor dem Zielwechsel gestarteter Alt-Updater bindet Installationswurzel, Ziel-Commit, Version, Release-Tag und alle benötigten Finalizer-Dateien erneut an den freigegebenen Stand.</li>
                        <li><strong>Versiegelte Fortsetzung:</strong> Die privilegierte Weiterverarbeitung startet ausschließlich aus einem privaten, root-eigenen und schreibgeschützten Snapshot. Nur genau ein passender SHA-/Tag-Erfolgsmarker wird akzeptiert.</li>
                        <li><strong>Kein falscher Rollback:</strong> Eine reine Bereinigungsabweichung nach bereits erfolgreichem Finalizerlauf bleibt sichtbar, löst aber keinen Rollback des erfolgreichen Zielstands aus.</li>
                        <li><strong>Keine EMS-Änderung:</strong> Speicher-, Direktvermarktungs-, Wallbox-, Wärme-, Prognose- und Hardwaresteuerung entsprechen unverändert 5.4.2a.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable-Hotfix 5.4.2a: Speicher, Heizstab und Alt-Updater</h4>
        <div class="col-12 faq-item" data-tags="5.4.2a stable hotfix speicher kurve power settings ems user charge limit auto max charge power dc first netzladen heizstab pv-auto aus pro3em alt updater service helper prognosediagnose">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.2a</span>
                        Was korrigiert das Stable-Release 5.4.2a?
                    </h5>
                    <ul>
                        <li><strong>Keine Selbst-Rückkopplung:</strong> Ein <code>EMS_USER_CHARGE_LIMIT</code>-Readback aus frischen, validen <code>POWER_SETTINGS</code> gilt nur bei ausdrücklich konfigurierter <code>maximumladeleistung</code> und einer strikt unter 50 W liegenden Abweichung zu <code>EMS_MAX_CHARGE_POWER</code> als reflektierter flüchtiger Laderahmen. Andernfalls bleibt die USER-Grenze wirksam.</li>
                        <li><strong>Kurvenrückstand:</strong> Liegt der Speicher hinter der Ladekurve, öffnet der Manager den Laderahmen in <code>AUTO</code> nur bei positiver, frischer E3/DC-only-Evidenz bis <code>MAX_CHARGE_POWER</code>. Unbekannte oder veraltete Pfadzuordnung bleibt fail-closed.</li>
                        <li><strong>Offene Hausversorgung:</strong> Entladen bleibt offen. Bei zusätzlicher AC-PV wird der Laderahmen weiterhin sanft und DC-first auf die frisch belegte interne E3/DC-PV-Leistung nachgeführt.</li>
                        <li><strong>Lokales Heizstab-Aus ist hart:</strong> <code>PV-AUTO AUS</code> und der Heizstab-Hauptschalter verhindern positive Anforderungen aus PV-Überschuss, Pre-Dump, Marktpfad und manuellem Vollgas. Der bestätigte AUS-Zustand wird gehalten.</li>
                        <li><strong>Pro3EM bleibt eigenständig:</strong> Fehlen in einer Alt- oder Teilkonfiguration Relais-ID oder Steuerfreigabe, bleibt der Pro3EM im Messbetrieb. Ein separat freigegebener Pro3EM-Wärmepumpenpfad bleibt vom lokalen Heizstab-<code>PV-AUTO AUS</code> unabhängig; das globale <code>AUTO AUS</code> stoppt und hält beide Pfade.</li>
                        <li><strong>Alt-Updater:</strong> Ein aus 5.4.0a weiterlaufender alter Service-Helper blockiert den Releasewechsel nicht mehr an der ausgeschalteten Prognosediagnose. Bei ausdrücklich aktivierter Diagnose bleibt ein unvollständiger Helper-Vertrag fail-closed.</li>
                        <li><strong>Sicherer Produktpfad:</strong> Der root-eigene Prüfsnapshot liefert ausschließlich den verifizierten Finalizer-Code. Logs, systemd-Units, Notifier-Rechte, Web-Wrapper und Sudoers-Einträge werden gegen die gebundene Produktinstallation erzeugt und verweisen nach dem Löschen des Snapshots nicht auf dessen temporären Pfad.</li>
                        <li><strong>Keine Netzladefreigabe:</strong> Der Hotfix fordert weder <code>GRID</code> noch einen aktiven Ladebefehl an. Die übrigen Funktionen und Schutzverträge entsprechen unverändert 5.4.2.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-battery-three-quarters me-2"></i>Stable 5.4.2: Speicherplanung und Diagnose</h4>
        <div class="col-12 faq-item" data-tags="5.4.2 stable direktvermarktung hold auto e3dc pv ladebegrenzung peak shaving prognose diagnose installation wallbox">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.2</span>
                        Was bringt das Stable-Release 5.4.2?
                    </h5>
                    <ul>
                        <li><strong>Direktvermarktung:</strong> Der Tag ist lückenlos in 15-Minuten-Abschnitte geplant. Ein gebundener Abschnitt <em>Speicherplatz halten</em> sperrt Laden und lässt Hausversorgung aus dem Speicher zu. Nach dem letzten PV-Speicherfenster folgt wieder normaler E3/DC-AUTO-Betrieb, sofern kein stärkerer Speicherentscheider wirkt.</li>
                        <li><strong>DV-Planer-Shadow:</strong> Ein zusätzlicher wirkungsloser Diagnosevertrag prüft die fünf eindeutigen Speicheraktionen gegen Planbindung, Datenfrische, Topologie, Netzpunkt und Reserve. Er verändert weder die laufende Regelung noch Plan-/Slot-Identitäten.</li>
                        <li><strong>E3/DC-PV-Ladebegrenzung:</strong> Geplante Speicherladung kann sanft auf die frische E3/DC-PV-Leistung begrenzt werden. Entladen bleibt in AUTO offen; Leistung eines zusätzlichen AC-Wechselrichters erhöht den Rahmen nicht.</li>
                        <li><strong>Peak Shaving:</strong> Die neue Lastspitzenbegrenzung schützt feste Zähler-Viertelstunden mit Sicherheitsabstand, Hysterese, Messlückenprüfung und einem Speicherpuffer oberhalb der Notstromreserve. Sie ist standardmäßig aus.</li>
                        <li><strong>PV-Prognosediagnose:</strong> Ein optionaler read-only Dienst vergleicht die sichtbare E3/DC-DC-Punktprognose nach Erfassungs-Vorlauf mit abgeschlossener Historie. Rohdaten bleiben privat; ein P50 wird nicht behauptet und es gibt keine Rückwirkung auf Prognosemodell oder Regelung.</li>
                        <li><strong>Installation:</strong> Frische, unvollständige und widersprüchliche Installationen werden getrennt behandelt. Fehler werden bis zum Exitcode weitergegeben und nicht mehr als erfolgreicher Abschluss angezeigt. Ein aus 5.4.0a gestarteter Altprozess kann nach dem verifizierten Baumwechsel mit seinem gecachten Backup-Validator sicher fortfahren.</li>
                        <li><strong>Oberfläche:</strong> Tarifoptionen, Speicherzustand und Zwei-Wallbox-Konfiguration sind klarer gruppiert und in verständlicher Sprache beschrieben.</li>
                    </ul>
                </div>
            </div>
        </div>

        <div class="col-12 faq-item" data-tags="diagnose shadow waerme intent prognose quantil keine regelwirkung">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Diagnose</span>
                        Was bedeutet der Wärme-Intent im Shadow?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Der Wärme-Intent ist ein lokaler, revisionsgebundener Diagnosevertrag. Er vergleicht einen möglichen Wärmebedarf mit konservativer PV-Deckung und zeigt, ob Plan, Zeitslot und Prognoseevidenz vollständig zusammenpassen.</p>
                    <ul>
                        <li><strong>Keine Hardwarewirkung:</strong> Der Vertrag ist immer <code>shadow_only</code>, erlaubt keine Befehle und kann weder Wärmepumpe noch Heizstab ansteuern.</li>
                        <li><strong>Keine automatische Freigabe:</strong> Auch ein vollständig belegter Intent wählt keinen aktiven Regler aus und ändert keine Konfiguration.</li>
                        <li><strong>Quantile statt Scheinsicherheit:</strong> Eine bloße Punktprognose beziehungsweise ein einzelner Medianwert reicht für eine konservative Wärmeentscheidung nicht aus.</li>
                        <li><strong>Hochpreis bleibt Shadow:</strong> Allgemeine teure Preisfenster dürfen ohne eigenen ausdrücklichen Aktivierungsvertrag keine Wärmepumpenpause und keinen Warmwasserabbruch auslösen.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable 5.4.1d: Klima-, Update- und Vitals-Wartung</h4>
        <div class="col-12 faq-item" data-tags="5.4.1d stable docker klima shelly update backup ml lock batterie vitals dcb int32">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.1d</span>
Was korrigiert das Stable-Release 5.4.1d?
                    </h5>
                    <ul>
                        <li><strong>Klima im Docker:</strong> Ein beim Containerstart aktivierter read-only Messworker übernimmt Deaktivierung und Shelly-Kanalwechsel im nächsten Abfragezyklus. Für die erstmalige Aktivierung aus <code>Aus</code> ist wie bei anderen optionalen Docker-Diensten ein Container-Neustart erforderlich.</li>
                        <li><strong>ML-Backup:</strong> Der laufende Updater kann vor dem Backup ausschließlich einen eindeutig sicheren und unbelegten Alt-Lock auf den Installationsbenutzer und Modus <code>0600</code> normalisieren. Modell, Manifest und Lockinhalt bleiben unverändert.</li>
                        <li><strong>Bereits blockierte Altstände:</strong> Updater bis einschließlich 5.4.1c benötigen bei der exakten Meldung <code>Unsicherer privater ML-Eintrag: .ml_model.lock</code> einmalig den dokumentierten Metadaten-Feldfix. Die Sperrdatei darf nicht gelöscht werden.</li>
                        <li><strong>Batterie-Vitals:</strong> Ein bestätigter DCB-Packindex darf als <code>Uint16</code> oder <code>Int32</code> zurückkommen. Negative, nichtnumerische oder vom angeforderten Pack abweichende Werte bleiben gesperrt.</li>
                        <li><strong>Releaseumfang:</strong> Speicher-, Wallbox-, Wärme- und Direktvermarktungsentscheidungen entsprechen unverändert 5.4.1c.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-layer-group me-2"></i>Stable 5.4.1: Wallbox-, Update- und Diagnosekonsolidierung</h4>
        <div class="col-12 faq-item" data-tags="5.4.1 stable openwb pro phasenwechsel balancing update docker frequenz sg ready shelly sicherheit batterie vitals dcb">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.1</span>
                        Was bringt das Stable-Release 5.4.1?
                    </h5>
                    <ul>
                        <li><strong>openWB Pro:</strong> Start, Pause, Ladeende und Phasenwechsel bleiben an frische Stecksession und bestätigte Rückmeldungen gebunden. Die 480-Sekunden-Sperre verhindert nur einen weiteren Phasenwechsel.</li>
                        <li><strong>Balancing:</strong> Ein- und dreiphasige Fahrzeuge werden anhand ihrer tatsächlichen Phasenzahl leistungsfair statt nach einer pauschalen Ampere-Summe verteilt. Die konfigurierbare Phasenzuordnung bleibt Diagnose; ohne echten PCC-RMS-Stromvektor bleibt eine einphasige Freigabe über 20 A gesperrt.</li>
                        <li><strong>Update und Docker:</strong> Der unterstützte Erstwechsel aus 5.3.2b behält Konfiguration und installierte optionale Dienste. Docker-Build, Attestierungsprüfung und Stable-Promotion laufen als zusammenhängende Transaktion.</li>
                        <li><strong>Diagnose:</strong> Netzfrequenz, SG-Ready-/Shelly-Aktivität und externe Wetterlade-Konflikte sind sichtbar. Batterie-Vitals fragt jeden DCB-Pack mit seinem typisierten Index ab und bindet vorhandene Antwortindizes. Fehlende neue optionale Statuswerte bleiben unbekannt.</li>
                        <li><strong>Sicherheit:</strong> Watchtower ist nur noch ein bewusster Opt-in; gemeldete Status- und Fehlertexte werden im Konfigurationseditor nicht als ungeprüftes HTML eingesetzt.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable-Hotfix 5.4.0e: Dienstgeneration des Alt-Updaters</h4>
        <div class="col-12 faq-item" data-tags="5.4.0e hotfix update 5.3.2b dienste module install center">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.0e</span>
                        Was korrigiert das Stable-Release 5.4.0e?
                    </h5>
                    <ul>
                        <li><strong>Definierter 5.3.2b-Übergang:</strong> Der noch laufende Alt-Updater startet nach dem Git-Wechsel ausschließlich die Pflichtdienste und die vor dem Wechsel bereits installierten, in der eingefrorenen Konfiguration aktiven Zusatzdienste. Deaktivierte Zusatzdienste bleiben aus.</li>
                        <li><strong>Heutiger Altstandsweg:</strong> Die damalige direkte <code>installer_main.py</code>-Kette ist durch den dokumentierten Ein-Datei-Bootstrap ersetzt. Kopiere <code>e3dc-update-bootstrap</code> auf den Raspberry Pi und starte <code>sudo /bin/sh ./e3dc-update-bootstrap</code>.</li>
                        <li><strong>Keine unerwartete Aktivierung:</strong> Vorhandene Konfigurationsfelder allein installieren oder starten keine neue Wallbox-, Wärme- oder Integrationssteuerung.</li>
                        <li><strong>Sichtbare Diagnose:</strong> Konfigurierte, aber bislang nicht installierte Zusatzmodule werden im Updateprotokoll genannt und können anschließend bewusst über das Install-Center eingerichtet werden.</li>
                        <li><strong>Unveränderte Regelung:</strong> Betriebskonfiguration, openWB-Pro-Regelung und andere fachliche Reglerbytes wurden nicht verändert.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable-Hotfix 5.4.0d: Rechtevertrag des Alt-Updaters</h4>
        <div class="col-12 faq-item" data-tags="5.4.0d hotfix update 5.3.2a 5.3.2b rechte wallbox planer lockdatei">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.0d</span>
                        Was korrigiert das Stable-Release 5.4.0d?
                    </h5>
                    <ul>
                        <li><strong>Alt-Updater:</strong> Private Verzeichnisse werden auch unter einem <code>setgid</code>-Datenordner exakt auf <code>0700</code> gesetzt. Die gemeinsame Wallbox-Lockdatei verwendet in beiden Schreibpfaden einheitlich <code>0600</code>.</li>
                        <li><strong>Wiederherstellung:</strong> Breite Webroot-Reparaturen überspringen private Matter- und Wallbox-Bäume und verändern deren Eigentümer oder Modi nicht.</li>
                        <li><strong>Sicherheitsgrenze:</strong> Der private Planer-Transaktionsbaum bleibt ausschließlich dem Webserver-Benutzer vorbehalten; die Prüfung wurde nicht gelockert.</li>
                        <li><strong>Wallbox-Regelung:</strong> Die in 5.4.0c geprüfte openWB-Pro-Regelung bleibt unverändert.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable-Hotfix 5.4.0c: Alt-Updater und openWB Pro</h4>
        <div class="col-12 faq-item" data-tags="5.4.0c hotfix update 5.3.2b pep668 sudoers openwb pro pause soc stecksession ladeende phasenwechsel">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.0c</span>
                        Was korrigiert das Stable-Release 5.4.0c?
                    </h5>
                    <ul>
                        <li><strong>Alt-Updater:</strong> Der Web-Update-Pfad aus 5.3.2b übernimmt nach dem Git-Wechsel den neuen Rechtevertrag. Vom Updater selbst angehaltene Dienste sind kein Rechtefehler; leere Paketlisten starten kein System-<code>pip</code>. Für heutige Altstände wird nicht mehr dieser lokale Updater repariert, sondern die einzelne Datei <code>e3dc-update-bootstrap</code> mit <code>sudo /bin/sh</code> gestartet.</li>
                        <li><strong>Sudoers:</strong> Klar abgegrenzte fremde ioBroker-Freigaben bleiben unverändert und blockieren das E3DC-Control-Update nicht. Fremde direkte E3DC-<code>systemctl</code>-Freigaben bleiben gesperrt.</li>
                        <li><strong>openWB Pro:</strong> Der Start folgt nach bestätigtem Anstecken zügig dem verfügbaren Budget. Der Phasenwechsel nutzt eine kurze sichere CP-Unterbrechung; die folgenden 480 Sekunden sperren nur einen weiteren Phasenwechsel und nicht die Ladung.</li>
                        <li><strong>Pause und SoC:</strong> Eine Pause gilt erst nach bestätigtem STOP. Der SoC-Fallback verwendet ausschließlich die aktuelle Stecksession und überschreibt keine echten Fahrzeug- oder Wallboxwerte.</li>
                        <li><strong>Ladeende:</strong> Ein bestätigtes Ladeende bleibt über einen Manager-Neustart gesperrt, bis eine neue Stecksession, eine ausdrückliche Nutzeränderung oder eine echte Wiederaufnahme belegt ist.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable-Hotfix 5.4.0b: Update-, Wallbox- und Speicherkompatibilität</h4>
        <div class="col-12 faq-item" data-tags="5.4.0b hotfix update pep668 venv docker wrapper sudoers systemd maske openwb pro stecksession cp phasenwechsel pv kurve zero budget power settings readback headroom">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.0b</span>
                        Was korrigiert das Stable-Release 5.4.0b?
                    </h5>
                    <ul>
                        <li><strong>Update:</strong> Python-Abhängigkeiten werden auf PEP-668-Systemen im gebundenen Benutzer-venv installiert. Docker-Installationen zeigen stattdessen die notwendigen <code>docker compose</code>-Befehle für den Host.</li>
                        <li><strong>Transaktion:</strong> Wrapper, sudoers und kanonische systemd-Masken werden vor einer Änderung gebunden gesichert und bei einem Teilfehler kontrolliert zurückgesetzt. Der neue Zielstand wird nach dem Git-Wechsel nur aus dem freigegebenen Zielbaum finalisiert.</li>
                        <li><strong>openWB Pro:</strong> Ein bestätigtes Ab- und Wiederanstecken erzeugt eine neue Stecksession. Die Stromfreigabe erfolgt vor einem optionalen, begrenzten CP-Wake-up, der im Automatikmodus eine unterstützte Geräte-API verlangt; bereits passende Phasen werden ohne unnötigen Wechsel übernommen.</li>
                        <li><strong>PV-Kurve:</strong> Alle unterstützten Wallboxpfade verwenden denselben Halte-/Stoppvertrag bei fehlendem PV-Budget. Kurze Batteriestützung einer laufenden Ladung bleibt im vorhandenen Energiebudget erlaubt.</li>
                        <li><strong>Speicher:</strong> Eine unklare <code>POWER_SETTINGS</code>-SET-Antwort gilt nur bei exakt passendem GET-Readback als bestätigt. Frische Hardwaregrenzen können den konfigurierten Ladewert absenken, aber temporäre Grenzen werden nicht als neue Ladefähigkeit geplant.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-screwdriver-wrench me-2"></i>Stable-Hotfix 5.4.0a: Update- und Shelly-Kompatibilität</h4>
        <div class="col-12 faq-item" data-tags="5.4.0a hotfix update apt matter wrapper crlf sudo shelly em gen1 klima">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.0a</span>
                        Was korrigiert der Stable-Hotfix 5.4.0a?
                    </h5>
                    <ul>
                        <li><strong>Core-Update:</strong> Optionale Node.js-, npm-, Avahi- und D-Bus-Pakete werden nur noch bei einer ausdrücklich gestarteten Matter-Installation benötigt. Konflikte dieser Pakete blockieren das normale E3DC-Control-Update nicht mehr.</li>
                        <li><strong>Web-Updater:</strong> Der Installer-Wrapper wird vor der sudo-Freigabe gegen die veröffentlichten Git-Bytes geprüft. Eine reine CRLF-Shebang-Beschädigung lässt sich kontrolliert reparieren; unbekannte Abweichungen brechen sicher ab.</li>
                        <li><strong>Shelly EM Gen1:</strong> Alte Shelly-EM-Zähler können im Klima-Verbraucher über ihre lokale read-only-Status-API eingebunden werden. Kanal 0, Kanal 1 oder die Summe werden ausdrücklich ausgewählt; ungültige Messwerte bleiben unbekannt.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-shield-halved me-2"></i>Basis-Release 5.4.0: sichere Energie-Arbitration und transaktionale Migration</h4>
        <div class="col-12 faq-item" data-tags="5.4.0 stable release owner context backup rollback matter shadow wallbox waermepumpe">
            <div class="card bg-card border-0 shadow-sm">
                <div class="card-body">
                    <h5 class="card-title">
                        <span class="tag">5.4.0</span>
                        Was ändert das Stable-Release 5.4.0?
                    </h5>
                    <p><strong>5.4.0 ordnet Speicher, Direktvermarktung, Wallbox und Wärmeverbraucher einem eindeutigen Regel-Owner zu.</strong> Kontext und Owner werden unmittelbar vor Hardwareausgängen geprüft; Update-, Backup- und Webaktionen hinterlassen bei einem Fehler keinen halben Zustand.</p>
                    <ul>
                        <li><strong>Speicher und Markt:</strong> Ungültige Provider-, Cache- oder Anlagendaten erzeugen einen explizit inaktiven Plan. Reserve und permanente Gerätegrenzen bleiben unangetastet.</li>
                        <li><strong>Headroom:</strong> Interne DC-PV und zusätzliche AC-Erzeuger werden getrennt bilanziert. DC- und Netzpunktdruck werden mit dem größeren Wert bewertet und nicht doppelt addiert.</li>
                        <li><strong>Wallbox:</strong> openWB Pro kann eine bestätigte Startfreigabe nach einem veralteten Nullzustand ohne Umstecken erneut übernehmen. Mehrere Ladepunkte werden anhand ihrer L1/L2/L3-Ströme und der Netzpunktreserve verteilt; ein- und dreiphasige Amperewerte werden nicht pauschal addiert. Die strengere leistungsfaire Zuteilung und die konservative PCC-RMS-Freigabe gelten ab 5.4.1. Die ruhige PV-Kurve erlaubt bei laufender Ladung höchstens 75 Wh Batteriestützung.</li>
                        <li><strong>Wärmepumpe:</strong> Wallboxaktionen oder der Verlust eines Wallboxkontexts stoppen keine bereits laufende Wärmepumpe eigenständig. Hardwarebefehle bleiben an frische, treiberspezifische Rückmeldungen gebunden.</li>
                        <li><strong>iDM-Diagnose:</strong> Der manuelle Scanner liest Register 1006 genau einmal per FC04. Er schreibt weder dieses Register noch andere Register.</li>
                        <li><strong>Mobile Energieflüsse:</strong> Desktop- und Mobile-Positionen besitzen getrennte Revisionen; gleichzeitige Änderungen werden erkannt statt überschrieben.</li>
                        <li><strong>Fehlerpfad:</strong> Der Watchdog beendet Writer geordnet und sendet keine zweite rohe RSCP-, Wallbox- oder Wärmepumpensequenz.</li>
                        <li><strong>Update und Rollback:</strong> Ein leeres oder unlesbares Backup ist ein harter Fehler. Der Wechsel zum bereinigten Verlauf erfolgt über den Installer-/Bootstrapweg und nicht über <code>git pull</code>.</li>
                        <li><strong>Matter:</strong> Smart Home bleibt erhalten. Neue Kopplungsdaten werden installationsindividuell und privat gespeichert; bestehende Fabrics werden nicht gelöscht.</li>
                        <li><strong>Shadow und V2X:</strong> Shadow bleibt eine read-only Vergleichsinstanz ohne Hardwareausgang. V2H-/V2G-Telemetrie bleibt sichtbar, aktive bidirektionale Steuerung ist nicht freigegeben.</li>
                        <li><strong>Rollback:</strong> Der sanitierte Root <code>v5.3.2b</code> bleibt als Docker-Rückfall-Image verfügbar. Auf Bare Metal bleibt die Wiederherstellung aus einem verifizierten Datei-Backup der unterstützte Rückweg.</li>
                    </ul>
                </div>
            </div>
        </div>

        <h4 class="mb-4 text-accent"><i class="fas fa-charging-station me-2"></i>Wallbox & Laden</h4>

        <!-- Wallbox-Regelung aktivieren -->
        <div class="col-12 faq-item" data-tags="wallbox native python manager wbmode go-e openwb e3dc aktivieren multi laden">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        Wie aktiviere ich die Wallbox-Regelung?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Die Wallbox-Regelung ist ein eigenständiger Python-Dienst (Wallbox-Manager). Er regelt bis zu zwei Ladepunkte mit einer gemeinsamen Budget- und Schutzlogik und ersetzt die interne Steuerung von E3DC- und Fremdwallboxen.</p>
                    <p>Einschalten im Konfigurations-Editor: In der <strong>Einfachen Ansicht</strong> im Abschnitt <em>Wallbox</em> den Schalter <strong>Wallbox-Regelung aktiv</strong> setzen und unter <strong>Wallbox 1</strong> die eigene Wallbox aus der Liste wählen; ein zweiter Ladepunkt wird unter <strong>Wallbox 2</strong> gewählt. In der <strong>Erweiterten Ansicht</strong> heißt derselbe Schalter im Bereich <em>Peripherie › Verbraucher › Wallbox › Geräte und Betriebsart</em> <strong>Native Python-Regelung aktivieren</strong>, die Auswahlliste <strong>Wallbox 1 Modell / API</strong>; ein zweiter Ladepunkt kommt über <strong>Zweite Wallbox hinzufügen</strong> dazu. Voreingestellt ist <em>E3/DC-Wallbox automatisch</em>.</p>
                    <p>Eine Einstellung <code>wbmode</code> gibt es im Konfigurations-Editor nicht mehr. Steht in einer alten Konfiguration noch <code>wbmode</code> ungleich 0 oder <code>wallbox = 1</code>, zeigt die Installationszentrale den Wallbox-Dienst als unvollständig konfiguriert und nennt die offene Voraussetzung (Legacy-C++ Wallbox aus); erst nach dem Zurücksetzen gilt der Dienst als vollständig konfiguriert.</p>
                </div>
            </div>
        </div>

        <!-- E3/DC wallbox transport, family and backend -->
        <div class="col-12 faq-item" data-tags="wallbox e3dc efy easy connect multi connect rscp wbchar6 backend capability">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        Wie unterscheiden sich E3/DC-Wallboxfamilie, RSCP-Transport und Steuer-Backend?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p><strong>efy, easy connect und multi connect nutzen denselben E3/DC-RSCP-Transport &uuml;ber das Hauskraftwerk.</strong> Ein erreichbarer Ladepunkt oder <code>WB_EXTERN_DATA_ALG</code> beweist deshalb keine bestimmte Produktfamilie. Dashboard und Wallbox-Seite zeigen Familie, Firmware, beobachteten RSCP-Typ, Read-Capability und Backend getrennt.</p>
                    <p>Drei vorhandene, typg&uuml;ltige Sun-/Auto-/Abort-Readbacks beweisen allein noch keine Schreibsemantik. Sie werden deshalb nur diagnostisch angezeigt. Direkte Sun-/Auto-/Abort-, Maximalstrom- und Phasenbefehle sendet E3DC-Control standardmäßig nicht. Ausnahme ist der Schalter „E3DC-Direktvertrag (experimentell)“ für die Phasenumschaltung an efy und Multi Connect. Ein beobachteter numerischer RSCP-Typ wird nicht global einer Familie zugeordnet.</p>
                    <p><strong>E3/DC efy/Easy &ndash; WBchar6-Kompatibilit&auml;tsregelung</strong> bleibt der empfohlene Community-Laufzeitpfad f&uuml;r Modus, Strom und episodischen Start/Stop. efy und Multi Connect erhalten h&ouml;chstens einen Start-Toggle je frisch best&auml;tigter Stop-Episode. F&uuml;r Easy Connect sind h&ouml;chstens drei explizite Startimpulse mit mindestens 60&nbsp;Sekunden Abstand erlaubt; jeder Versuch braucht erneut einen frischen Stop-Readback und endet sofort bei best&auml;tigter Ladung. Nach einem direkten Schreibfehler gibt es im selben Zyklus keinen WBchar6-Retry.</p>
                    <p>Bei neuen E3/DC-Konfigurationen ist dieser Kompatibilit&auml;tspfad sichtbar vorausgew&auml;hlt. Wer bewusst <em>Nur Status</em> w&auml;hlt, erh&auml;lt keine E3/DC-Regelbefehle; eine ausdr&uuml;cklich gespeicherte <code>0</code> wird bei Updates nicht &uuml;berschrieben. Mode&nbsp;0, Beobachten und Freigabe bleiben ohne eigene frische Ownership schreibstumm.</p>
                    <div class="alert alert-warning mb-0 border-0">
                        Die E3/DC-Phasenumschaltung durch E3DC-Control ist ab Werk aus (Schalter „E3DC-Direktvertrag (experimentell)“); der direkte Maximalstrom-Setter bleibt gesperrt. F&uuml;r openWB Pro laufen 0&nbsp;A und <code>phasetarget</code> in getrennten Managerzyklen. <code>phasetarget</code> besitzt die CP-Signalisierung; ein zus&auml;tzlicher CP-Impuls bleibt kurz. Nach frischem CP-inaktiv- und Zielphasen-Readback darf die Ladung wieder anlaufen; mindestens 480&nbsp;Sekunden sind nur bis zum n&auml;chsten Phasenwechsel gesperrt.
                    </div>
                </div>
            </div>
        </div>

        <!-- openWB Autoerkennung -->
        <div class="col-12 faq-item" data-tags="wallbox openwb autoerkennung primary secondary simpleapi ladepunkt">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        Wie funktioniert die automatische openWB-Erkennung?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>E3DC-Control liest openWB Software 2.x nur aus: Ladepunkte werden über <code>get_chargepoint_all</code> und, wenn erreichbar, über das V1-Config-Topic geprüft. Die openWB selbst wird dabei nicht umgestellt.</p>
                    <p>Erkennt der Treiber einen internen openWB-Ladepunkt oder den Primary-/Serienpfad, nutzt er den Primary-simpleAPI-Pfad. Erkennt oder erzwingt die Konfiguration Secondary/Modbus, bleibt der Sollstrom- und Heartbeat-Pfad aktiv.</p>
                    <p>Meldet eine openWB zwei Ladepunkte und ist WB2 noch leer, kann E3DC-Control den zweiten Ladepunkt zur Laufzeit anzeigen und budgetieren. Nach drei nicht bestätigten Schreibbefehlen wird die Steuerung kurz pausiert und der Fehler sichtbar im Frontend gemeldet.</p>
                    <p>Bleibt eine angesteckte und freigegebene openWB Pro nach einem abgelaufenen Nullzustand stehen, verwirft der Manager nur veraltete eigene Startanker und projiziert die positive Freigabe nach frischer Bereitschaft erneut. Umstecken, ein Manager-Neustart oder wiederholte CP-Schaltungen sind dafür nicht erforderlich.</p>
                </div>
            </div>
        </div>

        <!-- 16A vs 22kW Limitierung -->
        <div class="col-12 faq-item" data-tags="wallbox 16a 32a 11kw 22kw ladestrom limit grenze einphasig dreiphasig">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        Warum lädt meine Wallbox nicht mit voller Leistung (nur 16 Ampere / 3.6kW)?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Das System übermittelt Lademengen als Ampere-Vorgabe (z.B. "16A"). Die effektiv aus dem Netz gezogene Leistung hängt physikalisch von der angeschlossenen Phasenanzahl ab:</p>
                    <ul>
                        <li><strong>Einphasiges Laden (L1):</strong> 16 Ampere * 230 Volt = ~3.680 Watt (3,6 kW)</li>
                        <li><strong>Dreiphasiges Laden:</strong> 16 Ampere * 230 Volt * 3 = ~11.040 Watt (11 kW)</li>
                    </ul>
                    <p>Einphasiges Laden erreicht bei 16 A etwa 3,6 kW. Bei einer zugelassenen <strong>22-kW-Wallbox</strong> den <strong>Max. Ladestrom</strong> oder gezielt <strong>WB1 Max A</strong>/<strong>WB2 Max A</strong> im Config-Editor einstellen. So kann z.B. WB1 mit 32A und WB2 weiter mit 16A begrenzt bleiben. Einphasig mehr als 20 A (4,6 kVA) nur mit Zustimmung des Netzbetreibers: An E3DC-, openWB- und go-e-Ladepunkten begrenzen beim einphasigen Laden nur der eingestellte Maximalstrom und die Hausabsicherung; zur Einhaltung der Grenze dort 20 A eintragen. Das begrenzt an diesem Ladepunkt auch das dreiphasige Laden, bei einer 32-A-Wallbox von 22 kW auf 13,8 kW. An der openWB Pro gilt der einphasige Deckel (Standard 20 A).</p>
                    <p>Beim Betrieb mehrerer Ladepunkte addiert E3DC-Control die angezeigten Amperewerte nicht als einzelne Gesamtsumme. Maßgeblich für die leistungsfaire Verteilung sind die reale Phasenzahl sowie Fahrzeug- und Ladepunktgrenzen; gemessene L1/L2/L3-Ströme am Ladepunkt bleiben zusätzliche Diagnose. Solange kein bestätigter phasenaufgelöster PCC-RMS-Stromvektor vorhanden ist, bleibt der Hausanschlussschutz konservativ. Aus der Wirkleistung je Netzphase (E3DC-Wurzelzähler) leitet E3DC-Control nur an der openWB Pro einen einphasigen Deckel über 20 A ab – mit einer Obergrenze über 20 A in <strong>WB1 openWB Pro 1p Max. (A)</strong> bzw. <strong>WB2 openWB Pro 1p Max. (A)</strong> (leer = 20 A), eingetragener Hausabsicherung, eingetragener Netzphase der Wallbox, frischen Messwerten und Schieflast-Wächter; sonst gilt dort höchstens 20 A.</p>
                </div>
            </div>
        </div>

        <div class="col-12 faq-item" data-tags="hausabsicherung sls netzladen systemwert reserve">
            <div class="card bg-card border-0 shadow-sm"><div class="card-body">
                <h5>Hausabsicherung und Netzladen</h5>
                <p>Die Hausabsicherung im Config-Editor unter „Netz &amp; Tarif › Hausanschluss“ im Feld „Hausabsicherung/SLS (A je Phase)“ eintragen. Ein leeres Nutzerfeld verwendet den aus dem E3DC gelesenen Systemwert; dieser zählt als ausdrücklich eingetragene Hausabsicherung. Die Anzeige nennt den gelesenen und den wirksamen Wert mit Quelle.</p>
                <p>Niedrigere Nutzerwerte gelten unmittelbar. Höhere Nutzerwerte erst nach „Systemwert überschreiben“ bestätigen, etwa bei einem falschen E3DC-Eintrag oder einem erhöhten Hausanschluss ohne E3DC-Zugang des Elektrikers. Bis zur Bestätigung gilt der E3DC-Wert. Jede Änderung des Nutzerwerts erfordert bei Überschreitung eine neue Bestätigung. Zusatzsicherungen je Phase wirken über dem Systemwert nur mit bestätigtem Basiswert; die Reserve für übrige Hausverbraucher (z. B. 10 A) bleibt ein eigenes Feld.</p>
                <p>Messpunkt ist der E3DC-Leistungsmesser am Netzanschluss. Die Wallbox wird je Phase begrenzt; beim Speicher-Netzladen begrenzt die höchste Netzphase ohne die eigene Akkuleistung. Bereits im Netzpunkt gemessene Verbraucher zählen dabei einmal.</p>
                <p>Ohne Nutzer- und Systemwert kein Netzladen; reines PV-Laden bleibt mit dem Ersatzrahmen 35 A je Phase minus Reserve möglich. Ohne gültige Messwerte gelten die vorhandenen Datenfristen für laufende Ladungen; kein neuer Start und kein Netzladen. Ein Hinweis zur Abweichung zwischen E3DC-Netzwert und Zählersumme ist kein zusätzlicher Wartegrund.</p>
            </div></div>
        </div>

        <!-- UI Glitches & Phase Summation -->
        <div class="col-12 faq-item" data-tags="ui glitch hausverbrauch 0 watt einbruch anzeige fehler asynchron phasen addition summation">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">UI</span>
                        Warum bricht der Hausverbrauch (Live-Dashboard) manchmal sekundenlang auf 0 Watt ein?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Die interne E3DC-Firmware hat unter Volllast ein kleines Synchronisationsproblem: Sie fragt den Root-Zähler, die Batterie und die Wallbox nicht auf die exakte Millisekunde zeitgleich ab.</p>
                    <p>Zieht die Wallbox asymmetrisch Strom (taktendes Laden), verrechnet E3DC interne Zählerstände, die wenige Millisekunden auseinander liegen. Das resultiert in sogenannten "Glitches", bei denen der E3DC-Hausverbrauch oft extrem zuckt oder auf 0W fällt.</p>
                    <p><strong>Die Lösung:</strong> Meldet der E3DC kurz nahezu 0 W, hält E3DC-Control den letzten plausiblen Wert bis zu 3 Minuten oder rechnet den Hausverbrauch aus der Bilanz (<code>PV + Netz - Batterie - Wallbox - Wärmepumpe - Heizstab - Klimaanlage</code>, je nach vorhandenen Geräten).</p>
                </div>
            </div>
        </div>

        <!-- Wallbox-Modi & Preislimit -->
        <div class="col-12 faq-item" data-tags="wallbox modi preislimit sofortladen puffer wolken abschaltung grid clamp">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        Was machen die neuen Wallbox-Modi?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p><strong>Beobachten (intern Aus):</strong> E3DC-Control beobachtet die Wallbox, sendet aber keine laufenden Ladebefehle. Ein bewusster Wechsel auf <code>Aus</code> in der Wallbox-WebUI gibt die Wallbox einmalig auf ihre Grundeinstellung frei; ebenso das Fortsetzen einer Pause bei weiterhin „Beobachten“. Beim bewussten Wechsel auf „Beobachten“ und beim Fortsetzen einer Pause in diesem Modus setzt E3DC-Control eine E3DC-Wallbox einmalig auf die gewählte Betriebsart und den eingestellten Maximalstrom, begrenzt auf Hausanschluss minus Reserve. Die gemeinsame Einstellung „Betriebsart für Beobachten wählen“ im Config-Editor bietet Sonnenmodus (Werkseinstellung) und Mischmodus. Ein fehlender oder unbekannter Wert bedeutet Sonnenmodus. Änderungen wirken erst beim nächsten bewussten Wechsel oder Fortsetzen, nicht während „Beobachten“. Der Rahmen ändert die Start-/Stoppfreigabe nicht. Ohne PV-Überschuss kann die Box im Sonnenmodus trotzdem aufhören zu laden. Im Mischmodus kann die Box je nach E3DC-Einstellung auch Netz und Hausakku nutzen; dies entspricht derselben Einstellung im E3DC-Portal. Danach regelt der E3DC selbst.</p>
                    <p><strong>Pause, Not-Aus und Ladepunktsperre:</strong> Pause, Not-Aus und Ladepunktsperre beenden eine laufende Ladung sofort mit quittiertem Stopp, auch in „Beobachten“. Anti-Flattern und Mindestladezeit verzögern diesen Stopp nicht. Native E3DC-Wallboxen erhalten einen Stoppimpuls nur, wenn sie frisch „nicht abgebrochen“ melden, auch ohne Leistungsbezug; die Meldung „abgebrochen“ quittiert den Stopp ohne weitere Flanke. Fehlt diese Meldung über mehrere Proben, ist genau ein Stopp mit frischem Ladebeleg zulässig. Bleibt der Wechsel auf „abgebrochen“ nach einer Stoppflanke 30&nbsp;Sekunden aus, meldet die Anzeige einen Fehler und bittet, den Ladepunkt zu prüfen. Andere Typen nehmen auch ein stehendes Angebot zurück; ohne erneute Ladung wird ihr Stopp nicht wiederholt. Sperre, Pause und Not-Aus bleiben nach Dienst- und Host-Neustart sowie Containerstart bestehen. Die Ladepunktsperre gilt als Nutzer-Aus. Die Ladepunktsperre über den Schalter mit dem Power-Symbol des jeweiligen Ladepunkts aufheben. Nach Not-Aus bleibt die Freigabe in der erweiterten Ansicht auf der Seite „Wallbox“. Moduswahl, Abstecken und Speichern in der einfachen Ansicht heben die Sperre nicht auf. Fortsetzen, ein bewusster Moduswechsel, Sofortstart oder externes Fortsetzen an einer openWB Primary heben nur die Pause auf. Eine Pause an einer leeren Box bleibt bis „Fortsetzen“. Abstecken beendet sie nur, wenn E3DC-Control das Fahrzeug während der Pause gesteckt gelesen hat. Konnte die Box in dieser Zeit nicht gelesen werden (Statuslücke, Neustart), bleibt die Pause nach dem Abziehen bestehen und endet mit „Fortsetzen“. Fehlt der eingestellte Ladepunkt in der openWB-Antwort, zeigt die Diagnose dessen Nummer; die Ladepunktnummer im Config-Editor prüfen. Bleibt „Beobachten“ eingestellt, wird beim Fortsetzen oder Freigeben einmalig die Grundeinstellung freigegeben und anschließend wieder beobachtet.</p>
                    <p><strong>PV-Kurve ruhig:</strong> lädt entlang der Speicher-Ladekurve mit Hysterese. Kurze Wolken und Lastwechsel werden geglättet, damit die Wallbox nicht taktet. Eine laufende Ladung darf ein Wolken-Kontingent nutzen (automatisch 0,5&nbsp;% der Speicherkapazität, mindestens 50&nbsp;Wh, oder der konfigurierte Wert). Nur in diesem Modus folgt unter dem Kurvenkorridor am Ende des Kontingents einmalig PV-Laden, ein aus PV gedeckter Phasenabstieg oder Stop. Bis zur bestätigten Wirkung stützt der Speicher noch höchstens 30&nbsp;s. Danach gelten wieder die normalen Zeit- und Energiewächter. Ein übernommener Schnellstart der Wallbox verbraucht dasselbe Kontingent, sofern keine ausdrückliche Stützungsfreigabe oder gebundene Startreservierung für eine real ladende Wallbox vorliegt. Ein Kaltstart wird nicht aus diesem Kontingent finanziert. Der Modus <strong>PV + Akku</strong> bleibt davon getrennt.</p>
                    <p><strong>Kurze Anzeige von 0&nbsp;kW:</strong> Wird ein einzelner unplausibler Messwertsatz aus Sicherheitsgründen verworfen, kann das Wallboxbudget kurz 0&nbsp;kW anzeigen. Das ist nicht automatisch ein Ladeabbruch. Mit dem nächsten gültigen Messwertsatz wird neu geregelt; wiederholte Nullwerte sind dagegen ein Diagnosehinweis.</p>
                    <p><strong>Grundladung stabil:</strong> hält bewusst eine 6A-Grundladung, solange wbminSoC beziehungsweise das Speicherziel erreichbar bleibt. Das ist die Anti-Flatter-Variante für empfindliche Fahrzeuge und Wallboxen.</p>
                    <p><strong>PV + Akku bis Untergrenze:</strong> Das Auto darf PV und Hausakku bis zur Hausakku-Reserve nutzen. Diese Untergrenze ist das Feld <strong>Haus-Priorität (Batterie-Reserve SoC %)</strong> im Konfigurations-Editor (<em>Peripherie › Verbraucher › Wallbox › Laderegelung</em>, Abschnitt <em>Regelung: PV-Überschuss und Hausakku</em>; Standard 70&nbsp;%). Bis zu dieser Untergrenze lädt das Auto aus PV und Hausakku; darunter bekommt es nur echten PV-Überschuss, Netz bleibt aus. Wenn die Wallbox mehr Leistung will, stützt der Akku darunter nur Hausverbrauch und Wärmepumpe. Die Notstromreserve ist davon unabhängig und immer geschützt: Ein Wert unterhalb der wirksamen Notstromreserve wird vom Konfigurationsprüfer abgewiesen. Reicht die PV unter den Speicher- und belegten Fahrzeug-Leistungsgrenzen nicht für Akku und geeignete Fahrzeuge, endet die heutige Speicher-PV-Kurve bei wbminSoC. Das gilt auch bei „Prognose auf 100%“. Fahrzeugbedarf 0 belässt das normale Ziel; unbekannter Bedarf zählt nach bestätigter Ladung weiter, nur am selben Kurventag und in derselben Steck-Episode; nach 60 Minuten unter 300 W bei ausreichendem PV- und Stromangebot endet dieser Beleg. Unterbrechungen bis zwei Minuten pausieren die Uhr; längere setzen sie zurück. Zur normalen Kurve geht es ab 110 % Deckung, zurück unter 100 %, mit etwa 15 Minuten Halt. Pause und bestätigtes Abstecken wirken ab dem nächsten Planlauf; relevante Änderungen lösen nach 60 Sekunden stabilem Zustand neu aus. Folgetage und Netzladeziele bleiben unverändert. Während des Rückfallziels bleibt die Schlechtwetterreserve aus. Das gilt für alle Wallboxen (geregelt und beobachtet), in Aus nur mit „Nur beobachten, Speicher oberhalb Hausreserve freigegeben“.</p>
                    <p><strong>Sofort bis Preislimit:</strong> E3DC-Control bietet die Ladung aus PV und Hausakku an, sobald genügend Leistung bereitsteht. Der Hausakku liefert bis zur eingestellten Hausakku-Reserve. Das Preislimit gilt für spontanen Netzstrom. Echte Ladepläne und bestätigte Marktfreigaben können Netzstrom auch oberhalb dieses Limits freigeben. Die Wahl von „Sofort bis Preislimit“ allein legt keinen Ladeplan an. Mit der neuen Speicherregelung (experimentell) lädt die Wallbox außerhalb ihres Netzfensters beim Hausakku wie „PV-Kurve ruhig“: aus Sonne und dem Wolkenkontingent, ohne Start aus dem Akku und abends ohne Ladekurve ohne Akku. Bei zwei Wallboxen gilt das Akkurecht je Wallbox nach ihrem eigenen Modus; eine Wallbox in „PV + Akku bis Untergrenze“ behält daneben ihren Hausakku bis zur Hausakku-Reserve.</p>
                    <p><strong>Akku bis Abfahrt:</strong> startet im Startfenster vor der eingestellten Abfahrtszeit und lädt mit PV und Hausakku bis zur Haus-Priorität (Batterie-Reserve SoC %). Netzladen bleibt gesperrt (Ausnahme: eigens eingeschalteter Negativpreis-Boost für die Wallbox), ein Netz-Ladeplan entfällt. Gestoppt wird bei Abfahrt und bei vollem Fahrzeug; an der Untergrenze kann mit ausreichendem PV-Anteil weitergeladen werden. <strong>Abfahrt</strong> (Standard 06:30) und <strong>Startfenster vor Abfahrt</strong> (Standard 3&nbsp;h, 1 bis 36&nbsp;h) werden je Wallbox auf der Wallbox-Seite eingestellt.</p>
                </div>
            </div>
        </div>

        <!-- Mobile UI Schiebemenü -->
        <div class="col-12 faq-item" data-tags="ui dashboard archiv menü schiebemenü navigation mobile">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">UI</span>
                        Wo finde ich auf dem Smartphone das alte "Archiv" oder das vollständige Menü?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Das mobile Dashboard wurde modernisiert, um Platz zu sparen. Das überladene, horizontale Top-Menü wurde ab Version 4.0 durch ein platzsparendes <strong>seitliches Schiebemenü (Offcanvas)</strong> ersetzt.</p>
                    <p>Sie erreichen das Menü über das Hamburger-Icon <code><i class="fas fa-bars"></i></code> oben links in der Ecke. Das alte "Archiv" wurde in diesem Zuge vollständig entfernt, da Langzeit-Auswertungen nun über "Verlauf" und "Langzeit-Statistiken" gebündelt abrufbar sind.</p>
                    <p>Bei Festpreis und Zeittarif zeigt das Preis-Diagramm zusätzlich den <strong>Börsenpreis-Index</strong>, sobald Börsenpreise vorliegen: 100 = niedrigster, 0 = höchster Börsenpreis der nächsten 48 Stunden.</p>
                </div>
            </div>
        </div>

        <!-- Stealth Proxy / Hausverbrauch -->
        <div class="col-12 faq-item" data-tags="wallbox hausverbrauch entladen batterie 127.0.0.1 proxy stealth openwb">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        Hausverbrauch zu hoch beim Laden (Batterie entlädt)? Die 127.0.0.1 Lösung.
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Wenn eine externe Wallbox (z.B. go-e, openWB oder evcc) lädt, darf diese Leistung nicht doppelt als Hausverbrauch gezählt werden. In V4 macht das der Python-/PHP-Livepfad direkt über echte Wallbox-Messwerte.</p>
                    <p>Empfohlen ist heute ein direktes Wallbox-Leistungstopic wie <code>evcc/loadpoints/1/chargePower</code> im Bereich <strong>Wallbox-Leistung per MQTT</strong>. Die alte 127.0.0.1-Loopback-Konfiguration bleibt nur als Legacy-Fallback erhalten.</p>
                    <p><strong>Legacy-Konfiguration:</strong></p>
                    <ul>
                        <li><code>openwb = true</code></li>
                        <li><code>openwb_ip = 127.0.0.1</code></li>
                    </ul>
                    <p>Das Dashboard erkennt frische Wallbox-Messwerte automatisch und korrigiert Hausverbrauch, Energiefluss, Historie und Planung.</p>
                </div>
            </div>
        </div>

        <!-- Docker Background Service Info -->
        <div class="col-12 faq-item" data-tags="docker container restart aktivieren wallbox python manager">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag bg-secondary">Docker</span>
                        Warum startet die Wallbox im Docker nicht, obwohl Native Regelung angeschaltet wurde?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Wenn Sie E3DC-Control als <strong>Docker-Container</strong> betreiben, werden Hintergrunddienste wie der Native Wallbox Manager oder Smart-Home-Hubs aus Container-Architektur-Gründen immer <strong>nur einmalig beim Booten</strong> des Containers durch die <code>entrypoint.sh</code> gestartet.</p>
                    <p>Wenn Sie das Feature also gerade ganz frisch im Konfigurations-Editor nachträglich <strong>eingeschaltet</strong> und gespeichert haben, läuft der verantwortliche Python-Hintergrundprozess aktuell schlichtweg noch nicht!</p>
                    <div class="alert alert-warning mb-0 mt-3 border-0">
                        <strong>🔌 Lösung:</strong> Den Container neu starten, zum Beispiel über <strong>Notfall-Neustart (Reset)</strong> (mobil: <strong>E3DC-Control Neustart</strong>) in der Oberfläche oder auf dem Host. Beim Hochfahren liest der Container die neue Konfiguration und startet das Ladeprogramm dauerhaft mit.
                        <pre>cd "${E3DC_DOCKER_PATH:-$HOME/e3dc-docker}"
sudo docker compose restart e3dc-control</pre>
                    </div>
                </div>
            </div>
        </div>

        <!-- E3DC native Wallbox: physischer Abbruch bei Ladefenster -->
        <div class="col-12 faq-item" data-tags="wallbox e3dc native ladefenster abbruch physisch abgebrochen mode sonnenmodus netz boerse scheduler nacht">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        E3DC native Wallbox: Ladefenster starten, aber die Wallbox bricht sofort ab ("physisch abgebrochen")
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Im Log erscheint kurz nach dem Ladefenster-Start:</p>
                    <pre>WB1 START: 0A -> 9A (delta=0.0% fz=1.00 budget=0W)
WB1 hat Ladevorgang physisch abgebrochen (Versuch 1/3)!</pre>
                    <p><strong>Ursache (v&lt; 4.5.5):</strong> Die E3DC native Wallbox wurde beim Scheduler-/B&ouml;rsenladen immer in <strong>Mode=1 (Sonnenmodus / PV-Only)</strong> gestartet. In diesem Modus erlaubt die E3DC-Firmware keinen Netzbezug &mdash; nachts oder bei <code>budget=0W</code> gibt es keine PV-Quelle, und E3DC bricht sofort physisch ab.</p>
                    <p><strong>Warum ist <code>budget=0W</code> bei einem Ladefenster normal?</strong><br>
                    Das Budget-Signal (<code>wb_pv_budget.json</code>) repr&auml;sentiert den aktuellen PV-&Uuml;berschuss. Bei Nacht-/B&ouml;rsenladen ist es gewollt, dass kein PV-Surplus vorhanden ist &mdash; der Strom soll ja g&uuml;nstig aus dem Netz kommen!</p>
                    <p><strong>Fix (ab v4.5.5):</strong> Bei aktiven Ladefenstern (<code>price_optimizing_active</code>) oder erlaubtem Netzbezug (<code>effective_allow_grid</code>) wechselt der Wallbox Manager jetzt automatisch in <strong>Mode=2 (Netzmodus)</strong>, der Laden aus PV&nbsp;+&nbsp;Netz&nbsp;+&nbsp;Batterie erlaubt. Das <code>take_control()</code> sorgt zus&auml;tzlich daf&uuml;r, dass der Heartbeat-Thread nicht auf PV-Only zur&uuml;ckf&auml;llt.</p>
                    <div class="alert alert-warning mb-0 mt-3 border-0">
                        <strong>Betroffene Hardware:</strong> Ausschlie&szlig;lich E3DC native Wallboxen (<code>wb_type=e3dc</code>). openWB und go-e sind nicht betroffen &mdash; diese steuern &uuml;ber HTTP und kennen keine Mode=1/Mode=2 Unterscheidung.
                    </div>
                </div>
            </div>
        </div>

        <!-- Batterie-Kapazit&auml;t: RSCP Brutto vs. reale Nutzkapazit&auml;t -->
        <div class="col-12 faq-item" data-tags="batterie kapazitaet speicher rscp brutto nutzbar vitals speichergroesse kwh abweichung">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Batterie</span>
                        Warum unterscheiden sich konfigurierte Kapazität und Batterie-Vitals?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Der Konfigurations-Editor liest aus den Live-Daten getrennte Schrankwerte und daraus gebildete Systemwerte:</p>
                    <ul>
                        <li><strong><code>bat_total_full_cap_kwh</code> (BMS/System):</strong> Die aufsummierten BMS-Kapazitätswerte aller erkannten Batterieschränke. Diese Umrechnung ist kein Nachweis der installierten Bruttokapazität.</li>
                        <li><strong><code>bat_total_usable_kwh</code> (Nutzbar/System):</strong> Die aufsummierte nutzbare Kapazit&auml;t aller erkannten Batterieschr&auml;nke. <strong>Er ist der relevante RSCP-Live-Wert f&uuml;r Plausibilit&auml;t und Fallbacks.</strong></li>
                        <li><strong><code>bat_usable_kwh</code>, <code>bat1_usable_kwh</code> ...:</strong> Einzelne Schrankwerte. Bei Speichererweiterungen darf <code>bat_usable_kwh</code> nicht als Gesamtsystem gelesen werden.</li>
                    </ul>
                    <p>Ab <strong>v5.1.x</strong> zeigt der Konfigurations-Editor bevorzugt <code>bat_total_usable_kwh</code> als prim&auml;ren Wert ("nutzbar") an. Vitals nutzt ebenfalls die Schrank-/Pack-Summe und bleibt die beste Detailansicht.</p>
                    <p>Falls der Speicher keine gültigen SoH-Werte je Modul meldet, zeigt Vitals den BMS-Wert ASOC als gekennzeichnete Näherung je Schrank. Der daraus gebildete kapazitätsgewichtete Gesamtwert und die Verschleißprognose werden ebenfalls als Näherung gekennzeichnet. Daraus entstehen keine Werte für einzelne Module und keine Pack-Risikobewertung. Der Monatsverlauf speichert Quelle und Qualität der neuen Schrankwerte. Die Näherung ersetzt keinen Kapazitätstest.</p>
                    <p><strong>Was sollte ich als <code>speichergroesse</code> konfigurieren?</strong><br>
                    Die zur Anlage passende nutzbare Herstellerangabe als Referenz. Vitals zeigt diese Konfiguration getrennt von BMS-Spezifikation, FCC und USABLE. Die aus Ah mit angenommener Modulspannung berechneten BMS-Werte sind keine belegte Brutto- oder Neuzustandskapazität. Die SOH-Schätzung verwendet nur die konfigurierte Referenz; BMS-Nutzwerte werden nicht nochmals mit SOH multipliziert. Fehlende Werte bleiben unbekannt.</p>
                </div>
            </div>
        </div>

        <!-- Heizstab/optionale Dienste im Docker aktivieren -->
        <div class="col-12 faq-item" data-tags="docker heizstab shelly wp waermepumpe dienst aktivieren wp_type entrypoint">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag bg-secondary">Docker</span>
                        Wie aktiviere ich den Heizstab-Dienst (oder andere optionale Dienste) im Docker-Container?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Optionale Dienste wie <strong>Heizstab</strong>, <strong>Shelly Pro3EM</strong>, <strong>IDM/Luxtronik/Stiebel/Dimplex W&auml;rmepumpe</strong> oder <strong>Wallbox Manager</strong> werden im Docker nur einmalig beim Container-Start durch <code>entrypoint.sh</code> gestartet. Die Aktivierung erfolgt in zwei Schritten:</p>

                    <p><strong>Zwei Klimaanlagen messen:</strong> Unter Klima optional Name, Adresse, Zählertyp und Kanal eines zweiten Shelly-Zählers eintragen. Leer oder <code>0.0.0.0</code> lassen, um nur den bisherigen Zähler zu verwenden. Die gültigen Werte gemeinsam als „Klima“ und je Anlage im Dashboard, mobil und auf der Klima-Seite ablesen. Bei fehlender Leistung die Summe als unbekannt und den Hausanteil als „Haus inkl. Klima“ anzeigen; gültige Einzelwerte bleiben sichtbar. Leistung und Energie getrennt prüfen. Gleiche oder überlappende Messkanäle vermeiden.</p>
                    <p>Den Verlauf mit beiden Anlagen in der Klima-Ansicht öffnen. Neue Live-Historienzeilen enthalten die Aufteilung; Altdaten bleiben Gesamtwerte. Tages-/Monatswerte, Langzeit, Telegram und Kosten weiterhin als Gesamtsumme führen. Nur messen: Die zweite Anlage erhält keine Steuerfunktion, der vorhandene Toshiba-Status bleibt an Zähler 1 gebunden. Für die Tagesenergie vorhandene Messpunktbasen beibehalten; neue Messziele, Zählerreset und Mitternacht mit einer neuen Basis beginnen.</p>
                    <p><strong>Klimaverbrauchsmessung:</strong> Ein bereits gestarteter read-only Worker &uuml;bernimmt Deaktivierung und Shelly-Kanalwechsel im n&auml;chsten Zyklus. Wird die Klimamessung aus <code>Aus</code> erstmals aktiviert, ist auch daf&uuml;r ein Container-Neustart erforderlich. Eine aktive Klimasteuerung ist davon nicht umfasst.</p>
                    <ol>
                        <li><strong>Konfigurations-Editor:</strong> Im passenden Bereich die sichtbaren Schalter und Auswahlfelder setzen und speichern:
                            <ul>
                                <li><strong>Peripherie › Verbraucher › Wärmepumpe › Grundschalter und Automatik</strong> (früher „Smart Home &amp; Verbrauchsprognose“): <strong>WP-/Verbrauchslogging aktivieren</strong> einschalten und bei <strong>Wärmepumpen Typ</strong> Luxtronik, IDM, Stiebel Eltron ISG / WPM oder Dimplex WPM Touch / NWPM wählen.</li>
                                <li><strong>Stiebel:</strong> zusätzlich <strong>ISG IP-Adresse</strong> eintragen; <strong>Hz aus Web</strong> nur aktivieren, wenn die ISG-Prozessdaten-Seite aus dem Container erreichbar ist.</li>
                                <li><strong>Dimplex:</strong> zusätzlich die <strong>Dimplex IP-Adresse</strong> des NWPM-Moduls eintragen; Port 502 und Smart-Grid-Register 5167 bleiben im Regelfall unverändert. <strong>Dunkelgrün</strong> bleibt standardmäßig aus, weil Dimplex damit auch elektrische Wärmeerzeuger anfordern kann.</li>
                                <li><strong>Heizstab / Shelly:</strong> die sichtbaren Shelly-/Heizstab-Felder im Frontend ausfüllen, nicht die internen Roh-Keys suchen.</li>
                            </ul>
                        </li>
                        <li><strong>Container neu starten</strong> (über <strong>Notfall-Neustart (Reset)</strong>, mobil <strong>E3DC-Control Neustart</strong>, in der Oberfläche oder auf dem Host; liest beim n&auml;chsten Boot die neue Konfiguration):
                            <pre>cd "${E3DC_DOCKER_PATH:-$HOME/e3dc-docker}"
sudo docker compose restart e3dc-control</pre>
                        </li>
                    </ol>
                    <p>Die internen Config-Keys sind nur noch f&uuml;r Diagnose und Support interessant. Im normalen Betrieb reicht die Frontend-Auswahl plus anschlie&szlig;ender Container-Neustart.</p>
                    <p>Updates starten über den Knopf <strong>System Update</strong> (mit eingerichtetem Watchtower) oder auf dem Host:</p>
                    <pre>cd "${E3DC_DOCKER_PATH:-$HOME/e3dc-docker}"
sudo docker compose pull
sudo docker compose up -d
sudo docker compose logs --tail=80 e3dc-control</pre>
                    <p>Das gilt auch f&uuml;r die &uuml;brigen im Container-Startskript angebundenen optionalen Dienste, etwa Wallbox Manager und Bluelink.</p>
                </div>
            </div>
        </div>

        <!-- EVCC / MQTT Integration -->
        <div class="col-12 faq-item" data-tags="evcc wallbox mqtt ladevorgang power leistung">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        Ladevorgang von evcc wird im Dashboard nicht angezeigt?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Fehlt die evcc-Ladeleistung, die folgenden Einstellungen prüfen.</p>
                    <ul>
                        <li><strong>Zweite Wallbox aktiv?</strong> Wenn nur eine evcc-Wallbox vorhanden ist, muss der aktuelle Typ für WB2 auf <strong>Keine / Aus</strong> stehen. In älteren Konfigurationen ohne diesen Typ-Schlüssel gelten eine befüllte <code>wb2_ip</code> oder ein <code>wb2_topic</code> weiterhin als positiver Bestandsbeleg.</li>
                        <li><strong>MQTT Topics:</strong> evcc sendet die Ladeleistung standardmäßig auf <code>evcc/loadpoints/1/chargePower</code>. Dieses Topic gehört im Config-Editor unter <strong>System › Schnittstellen (MQTT, Home Assistant, Matter)</strong> (früher „Schnittstellen &amp; MQTT“) in <strong>Wallbox-Leistung per MQTT</strong> -> <code>wb_topic</code>, nicht in das Fahrzeug-SoC-Feld.</li>
                        <li><strong>SoC getrennt lassen:</strong> <code>evcc/loadpoints/1/vehicleSoc</code> bleibt bei <code>mqtt_hub_sub_soc_topic</code>. Ladeleistung und Fahrzeug-SoC sind zwei getrennte MQTT-Abos.</li>
                        <li><strong>Zugangsdaten:</strong> Falls Ihr Mosquitto-Broker passwortgeschützt ist, müssen die Daten für den direkten Wallbox-Leistungsbroker bei <code>wb_user</code> & <code>wb_pass</code> eingetragen werden.</li>
                        <li><strong>localhost vs. IP:</strong> Wenn Mosquitto als Add-on in Home Assistant läuft, funktioniert <code>localhost</code> im Terminal meist nicht. Die IP-Adresse des HA-Systems verwenden (z.B. <code>192.0.2.150</code>).</li>
                    </ul>
                    <pre>mosquitto_sub -h 192.0.2.150 -v -t "evcc/#" -u USER -P PASSWORD</pre>
                </div>
            </div>
        </div>

        <!-- e3dc.wallbox.out / txt -->
        <div class="col-12 faq-item" data-tags="wallbox e3dcwallboxtxt txt out datei ladefenster zeitleiste zeiten">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        Fehlende Ladefenster / Funktion der e3dc.wallbox.txt?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Die Datei <code>e3dc.wallbox.txt</code> ist für die V4-Steuerung über das Web-UI nicht mehr relevant. Sie bleibt nur als Legacy-/Migrationsdatei erhalten. Neue Ladeplanung und Wallbox-Modi liegen in <code>data/e3dc_v4.json</code> und in den Ramdisk-Planungsdateien.</p>
                    <p><strong>Wie funktioniert es stattdessen?</strong><br>
                    Nach dem Speichern erzeugt der private Planer die Datei <code>native_wallbox_schedule_wb1.json</code> beziehungsweise <code>native_wallbox_schedule_wb2.json</code>. Die ausgewählten 15-Minuten-Abschnitte erscheinen auf der Seite <strong>Wallbox</strong> im Ladeplan und in der Zeitleiste. Bei <strong>Auto</strong> wählt der Planer innerhalb des vorgegebenen Zeitraums die günstigsten Abschnitte; die sichtbaren gelben Planblöcke sind die tatsächlich ausgewählten Ladezeiten.</p>
                    <p><strong>Warum kann ein morgiges Fenster fehlen?</strong><br>
                    Feste Tarife, Octopus Heat und Spezialtarife werden aus ihrem täglich wiederkehrenden Tarifprofil geplant und benötigen dafür keine morgigen EPEX-Slots. Dynamische Tarife wie Tibber oder aWATTar bleiben dagegen gesperrt, bis die zukünftigen Preise veröffentlicht wurden. Reichen die Preise zunächst nur bis Mitternacht, gilt der Plan bis dahin; mit den Preisen des Folgetags wird er neu gerechnet, solange noch kein geplanter Abschnitt begonnen hat. Eine fehlgeschlagene Kandidatenplanung verändert weder Konfiguration noch bestehenden Ladeplan.</p>
                    <p><strong>Warum steht die manuelle Ladezeit nach der Nacht wieder auf 0 h?</strong><br>
                    Ein manueller Stundenplan ist ein einmaliger Auftrag: Sind alle geplanten Abschnitte durchlaufen oder ist das Zeitfenster abgelaufen, setzt der Planer die Ladezeit auf <code>0 h</code> zurück, damit die Wallbox nicht unbemerkt jede Nacht Netzstrom lädt. Wer jede Nacht dieselbe Anzahl günstiger Stunden möchte, aktiviert im Ladeplan <strong>Täglich wiederholen</strong>: Die Ladezeit bleibt erhalten und wird für jedes neue Zeitfenster erneut auf die günstigsten Abschnitte gelegt; innerhalb eines bereits abgearbeiteten Fensters wird nicht ein zweites Mal geladen. Die Wiederholung braucht eine feste Startuhrzeit unter <em>Frühestens ab</em>; mit <em>Jetzt</em>, Sofortladen oder <em>Ziel-SoC berechnet Dauer</em> bleibt sie ohne Wirkung. <em>Jetzt</em> mit <em>Ziel-SoC berechnet Dauer</em> und <strong>Fertig bis</strong> mit erlaubtem Netz in der einfachen Ansicht gelten ohne Umstellen jeden Tag: Nach dem Anstecken wird bis zur nächsten Fertig-Uhrzeit geplant. Nach der Uhrzeit plant E3DC-Control erst wieder, wenn das Auto neu angesteckt oder eine Einstellung gespeichert wird; das Laden aus Sonne und Akku läuft weiter. Mit einer festen Startuhrzeit statt <em>Jetzt</em> plant <em>Ziel-SoC berechnet Dauer</em> jeden Tag in diesem Zeitfenster, auch wenn das Auto stecken bleibt.</p>
                </div>
            </div>
        </div>

        <!-- Zwei Wallboxen -->
        <div class="col-12 faq-item" data-tags="wallbox wb2 ip adresse ausblenden">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">UI</span>
                        Warum werden mir zwei Wallboxen im Energiefluss angezeigt?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    Das Dashboard blendet die zweite Wallbox bei einer positiven WB2-Typkonfiguration oder frischen Laufzeitdaten für Ladepunkt 2 ein. Nur bei älteren Konfigurationen ohne aktuellen Typ-Schlüssel gelten eine <strong>IP-Adresse</strong> bei <code>wb2_ip</code> oder ein <strong>Topic</strong> bei <code>wb2_topic</code> als Bestandsbeleg.
                    <br><br>
                    <strong>Lösung:</strong> Stellen Sie den Typ von WB2 im Konfigurations-Editor ausdrücklich auf <strong>Keine / Aus</strong>. Diese Nutzerwahl hat Vorrang vor alten IP-, Topic-, Detail-, Slot-, Typ- und Prioritätswerten.
                </div>
            </div>
        </div>

        <h4 class="mt-5 mb-4 text-accent"><i class="fas fa-tools me-2"></i>Troubleshooting & Fehleranalyse</h4>

        <!-- Alle Dienste NICHT INSTALLIERT trotz Installer-Meldung "läuft" -->
        <div class="col-12 faq-item" data-tags="nicht installiert dienste services dashboard leer keine daten pi5 erstinstall journalctl failed crashed ramdisk">
            <div class="faq-card" style="border-left: 3px solid #dc3545;">
                <div class="faq-question">
                    <div>
                        <span class="tag" style="background:rgba(220,53,69,0.15);color:#dc3545;">Häufig</span>
                        Dashboard zeigt alle Dienste als "Nicht installiert" – obwohl der Installer "aktiv" meldet?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Das ist das häufigste Problem bei einer Erstinstallation. Das Bild zeigt alle Dienste als <strong>"NICHT INSTALLIERT"</strong>, obwohl der Installer sie als aktiv gemeldet hat.</p>
                    <p>Die Ursache: Die Dienste <strong>starten, crashen sofort, und systemd markiert sie als <code>failed</code></strong>. Die Web-UI kann diesen Zustand nicht von "nie installiert" unterscheiden und zeigt deshalb "NICHT INSTALLIERT" – ohne Fehlermeldung.</p>

                    <p><strong>Schritt 1: Diagnose per SSH</strong></p>
                    <pre>
# Welcher Dienst crasht und warum?
sudo systemctl status e3dc-live.service --no-pager

# Die letzten Fehlermeldungen im Detail
journalctl -u e3dc-live.service -n 30 --no-pager

# Ist die Ramdisk gemountet? (ohne die läuft gar nichts)
ls /var/www/html/ramdisk/ &amp;&amp; echo "OK" || echo "RAMDISK FEHLT!"</pre>

                    <p><strong>Häufigste Ursachen und ihre Fehlermeldungen:</strong></p>
                    <table class="table table-sm table-bordered mt-2" style="font-size:0.85rem;">
                        <thead><tr><th>Ursache</th><th>Symptom in <code>journalctl</code></th></tr></thead>
                        <tbody>
                            <tr><td>E3DC-IP / Passwort noch nicht konfiguriert</td><td><code>Connection refused</code> oder <code>Invalid credentials</code></td></tr>
                            <tr><td>Ramdisk nicht gemountet</td><td><code>FileNotFoundError: /var/www/html/ramdisk/live_data_py.json</code></td></tr>
                            <tr><td>Python-Venv kaputt oder falscher Pfad</td><td><code>No module named 'rscp_client'</code></td></tr>
                            <tr><td>e3dc_v4.json fehlt oder ist leer</td><td><code>JSONDecodeError</code> oder <code>KeyError: 'server_ip'</code></td></tr>
                        </tbody>
                    </table>

                    <p><strong>Schritt 2: Konfiguration prüfen</strong></p>
                    <pre>
# Ist die E3DC-IP konfiguriert?
cat /var/www/html/data/e3dc_v4.json | python3 -c \
  "import sys,json; d=json.load(sys.stdin); print('IP:', d.get('server_ip','FEHLT!'))"</pre>

                    <div class="alert alert-warning mt-3 mb-0 border-0">
                        <strong>💡 Datenschutz:</strong> Für Supportfälle das bereinigte Diagnosepaket in der Installationszentrale erstellen und vor der Weitergabe prüfen. Rohe Journal-, Konfigurations- oder Prozessausgaben können Host-, Pfad-, Nutzer- und Betriebsdaten enthalten und gehören nicht in öffentliche Beiträge.
                    </div>
                </div>
            </div>
        </div>

        <!-- Venv User Path Crash -->

        <div class="col-12 faq-item" data-tags="absturz dienst startet nicht venv pi admin failed to locate executable python3">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">System</span>
                        Dienst-Fehler: "Failed to locate executable &lt;HOME&gt;/.venv_e3dc/bin/python3"
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Wenn E3DC-Control unter einem anderen Linux-Benutzer als <code>pi</code> installiert wurde oder die Python-Umgebung fehlt, können Dienste mit einem venv-Pfadfehler aussteigen.</p>
                    <p><strong>Lösung:</strong> Im Installer zuerst <em>Systempakete vorbereiten</em> ausführen. Alternativ im Expertenmenü <em>21) Python venv neu aufbauen (Reparatur)</em> wählen. Der Installer legt die Umgebung passend zum Installationsbenutzer an und schreibt die Dienstpfade neu.</p>
                </div>
            </div>
        </div>

        <!-- Storage Simulator Empty Value Crash -->
        <div class="col-12 faq-item" data-tags="simulator crash absturz valueerror float leer string">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">System</span>
                        Storage Simulator stürzt ab: "ValueError: could not convert string to float"
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Dieser Fehler trat auf, wenn in der Web-Konfiguration wichtige Felder wie "Speicherziel (SoC)" oder "Einspeiselimit" komplett leer gelassen wurden (statt z.B. 0.0 einzutragen). Der Simulator versuchte, das leere Feld zu berechnen und stürzte ab.</p>
                    <p><strong>Lösung:</strong> Installieren Sie das Update <strong>4.0.6</strong>. Der Simulator fängt nun leere Config-Felder sicher ab und nutzt stattdessen intelligente Fallback-Standardwerte, wodurch das System selbst bei fehlerhafter Benutzereingabe dauerhaft stabil bleibt.</p>
                </div>
            </div>
        </div>

        <!-- Warte auf E3DC / IP Fehler -->
        <div class="col-12 faq-item" data-tags="warte e3dc gelbes schild keine werte no route to host ip adresse zahlendreher">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Verbindung</span>
                        Das Dashboard bleibt gelb ("Warte auf E3DC...") und Werte aktualisieren nicht.
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Wenn das Dashboard minutenlang das gelbe Hinweisschild zeigt, kann der Python-Dienst <code>e3dc-live.service</code> sich nicht per RSCP am Hauskraftwerk anmelden. Häufigste Ursache ist eine falsche IP-Adresse oder ein Tippfehler. Dokumentationsbeispiel: <code>192.0.2.41</code> statt <code>192.0.2.36</code>; ausschließlich die Adresse des eigenen Systems eintragen.</p>
                    <p><strong>Fehler-Analyse:</strong> Den Dienst im Terminal (WinSCP oder SSH) prüfen.</p>
                    <pre>journalctl -u e3dc-live -n 20 --no-pager</pre>
                    <p>Bei <code>[Errno 113] No route to host</code> oder <code>Connection refused</code> die eingetragene „E3DC IP-Adresse“ unter <em>Konfiguration → E3DC-Heimspeicher › Verbindung und Leistungsmesser</em> prüfen.</p>
                </div>
            </div>
        </div>

        <!-- PiGuard Bootloop / Screen Freeze -->
        <div class="col-12 faq-item" data-tags="bootloop piguard watchdog freeze systemd neustart docker absturz legacy">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Watchdog</span>
                        Watchdog schickt ständige Reboot-Alarme oder Docker-Spam?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Der System-Watchdog (PiGuard) reagiert sensibel auf klemmende Dienste. Zuerst prüfen, ob die V4-Dienste aktiv sind und ob ältere Prozesse den RSCP-Port 5033 blockieren.</p>
                    <pre>systemctl is-active e3dc-live e3dc-storage-manager apache2
journalctl -u e3dc-live -n 80 --no-pager</pre>
                    <p>Falls ein alter Legacy-Dienst noch existiert, kann er deaktiviert werden: <code>sudo systemctl disable --now e3dc.service</code>. Danach <code>sudo systemctl restart e3dc-live piguard</code> ausführen.</p>
                </div>
            </div>
        </div>

        <!-- Live Service Crash (ValueError) -->
        <div class="col-12 faq-item" data-tags="value error int crash port leer abruch">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">System</span>
                        Der e3dc-live Dienst stürzt ab mit "ValueError: invalid literal for int()".
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Dieser Fehler entstand vor Version 4.0.2, wenn im Konfigurations-Editor das Feld <strong>E3DC Port</strong> versehentlich komplett leer gelassen wurde. Beim Speichern legte das System einen leeren String <code>""</code> an. Beim Konvertieren dieses Strings in eine reine Zahl stürzte das Live-Skript ab.</p>
                    <p><strong>Lösung:</strong> Das Hotfix-Update v4.0.2 installieren oder im Config-Editor unter <em>E3DC-Heimspeicher › Verbindung und Leistungsmesser</em> im Feld „RSCP-Port“ den Standardwert <strong>5033</strong> eintragen.</p>
                </div>
            </div>
        </div>

        <!-- E3DC-Energiesparen: Wechselrichter wacht nach Ruhephase nicht auf -->
        <div class="col-12 faq-item" data-tags="energiesparen standby wechselrichter pv startet nicht morgens speicher entlädt nicht ruhephase neustart reset kaltstart e3dc portal powersave">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">System</span>
                        PV und Speicher bleiben morgens oder nach einer Ruhephase stehen?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p><strong>Erscheinungsbild:</strong> Nach einer Phase, in der der Speicher weder lädt noch entlädt, liefert der E3DC keine PV-Leistung, und der Speicher versorgt das Haus nicht. Typisch ist das nachts bei leerem Speicher, an der Entladegrenze oder während der Speicher für teurere Stunden gehalten wird. Eine Fehlermeldung am Gerät muss dabei nicht erscheinen. In einzelnen Fällen brachten ein Neustart des E3DC oder einige Ladebefehle das System wieder in Gang; ein Neustart genügte aber nicht immer.</p>
                    <p><strong>Mögliche Ursache:</strong> die E3DC-Einstellung <em>Energiesparen</em>. Mit ihr wechselt der Wechselrichter bei Nicht-Benutzung in den Standby, zum Beispiel nachts bei leerem Speicher. In einzelnen Fällen wacht er daraus nicht von selbst wieder auf.</p>
                    <p><strong>Abhilfe:</strong></p>
                    <ol>
                        <li>Im E3DC-Portal unter <em>Einstellungen → Smart-Funktionen</em> oben den Reiter <em>Smart-Power</em> öffnen. Dort bei <em>Energiesparen</em> auf <em>Aus</em> stellen und mit <em>Speichern</em> übernehmen. Die übrigen Werte auf dieser Seite unverändert lassen. Der Wechselrichter bleibt dann auch in Ruhephasen bereit und braucht dafür etwas mehr Eigenverbrauch.</li>
                        <li>Tritt der Fehler danach weiter auf, den E3DC-Support mit Datum, Uhrzeit und Erscheinungsbild informieren. Das System möglichst im Fehlerzustand lassen, damit der Support es untersuchen kann.</li>
                    </ol>
                    <p>E3DC-Control ändert diese Einstellung nicht. Das Diagnosepaket enthält ihren aktuellen Zustand.</p>
                </div>
            </div>
        </div>

        <h4 class="mt-5 mb-4 text-accent"><i class="fas fa-server me-2"></i>System & Sicherheit</h4>

        <div class="col-12 faq-item" data-tags="dashboard web pin heimnetz tunnel proxy sicherheit tagesstatistik kostenhistorie">
            <div class="faq-card">
                <div class="faq-question">
                    <div><span class="tag">Sicherheit</span>Dashboard und Web-PIN</div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>E3DC-Control zeigt Live-Daten, Diagramme, Prognose und Tagesstatistik einschließlich Archivtagen im Heimnetz auch mit Web-PIN ohne Anmeldung und mit denselben vollständigen Daten wie ohne PIN. Die Ausnahme gilt nur bei lokalem Namen oder privater Adresse und einem Absender im Heimnetz. Die Kostenhistorie, geschützte Ansichten, Einstellungen und Schaltfunktionen benötigen weiterhin die Anmeldung.</p>
                    <p>E3DC-Control verlangt auch für einen Proxy oder Tunnel auf demselben Gerät die Anmeldung, wenn dieser die Anlage über <code>127.0.0.1</code>/<code>localhost</code> anspricht und der Zugriff mit einer solchen Absenderadresse ankommt. Ein Ziel über die Heimnetz-Adresse fällt bei lokalem Namen und Heimnetz-Absender unter die Ausnahme. Für eine Anzeige direkt am Gerät das Dashboard über dessen Heimnetz-Adresse öffnen; über <code>localhost</code> verlangt E3DC-Control die Anmeldung.</p>
                    <p>E3DC-Control schützt bei gesetzter Web-PIN Einstellungen und Schaltfunktionen auch bei Zugriffen aus dem Internet. Für eine Internetfreigabe eine Web-PIN setzen. Über den dokumentierten Cloudflare-Tunnel schützt die PIN auch das Dashboard, weil der Tunnel den öffentlichen Namen durchreicht. Ersetzt ein Reverse-Proxy oder eine Docker-Portweiterleitung den Absender durch eine interne Adresse und den aufgerufenen Namen durch einen lokalen Namen, kann E3DC-Control den Zugriff von außen nicht erkennen; die Dashboard-Daten bleiben dann trotz PIN ohne Anmeldung sichtbar. In diesem Fall den öffentlichen Namen durchreichen lassen oder ein VPN nutzen.</p>
                </div>
            </div>
        </div>

        <div class="col-12 faq-item" data-tags="konfiguration download sicherheit raw redacted web pin zugangsdaten">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Sicherheit</span>
                        Wie lade ich die Konfiguration sicher herunter?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Der Download <strong>„Einstellungen ohne Zugangsdaten“</strong> maskiert Passwörter, Tokens, Standort und RSCP-Zugangsdaten, enthält aber weiterhin IP-Adressen und Gerätekennungen. Er ist nicht zum Teilen gedacht; für Forum und Support bitte nur das Diagnosepaket der Installationszentrale verwenden.</p>
                    <p><strong>Raw-Download enthält Zugangsdaten und wird nur mit gesetzter Web-PIN und nach Bestätigung angeboten.</strong> Die Datei ausschließlich privat speichern und wie ein Passwort behandeln. Geheimnisfelder im Config-Editor und auf der Wallbox-Seite leer lassen, um gespeicherte Werte zu erhalten; eine neue Eingabe ersetzt den Wert. Zum Leeren „Wert löschen“ wählen und speichern.</p>
                    <p>Import und Rollback behalten die Installationspfade sowie HA-Rolle und HA-Partner dieser Anlage bei. Den Gerätenamen behält eine Anlage mit HA-Rolle immer; eine Anlage ohne HA-Rolle übernimmt ihn aus der Datei, solange hier noch kein eigener Name eingetragen ist. Maskierte Zugangsdaten aus einer Datei ohne Zugangsdaten überschreiben die Werte dieser Anlage nicht. Die bereinigte Konfiguration aus einem Diagnosepaket lässt sich nicht importieren. Für Ersatzhardware, HA-Sicherungen und Rollenwechsel gilt die HA-Dokumentation, Abschnitt „Rolle und Rollenanker“. Das Rollenfeld im Config-Editor genügt dafür nicht. Der Installerweg (<code>e3dc-setup</code>, „7) Expertenmenü“ → „49) High Availability (Cluster)“) ist nur für Master/Slave mit erreichbarem Partner vorgesehen. Eine Shadow-Instanz übernimmt nur Stände einer Shadow-Instanz; der Dateiimport richtet keine Rolle ein. Aus einem Shadow-Stand werden keine Zugangsdaten der aktiven Anlage übernommen, etwa RSCP-, Geräte- und Dienstkonten; es gelten die Werte der Anlage, auf der der Stand eingespielt wird, auch wenn sie im Stand fehlen. Geräteadressen wie die IP-Adressen des E3DC und der Wallboxen gehören nicht zu diesen geschützten Werten; sie kommen aus dem Stand und sind danach im Config-Editor zu prüfen. Wird er auf der Shadow selbst eingespielt, kommen ihre eigenen Einstellungen wie Snapshot-Token, Web-PIN, Telegram und Standort aus der Datei (leere Geheimniswerte und Platzhalter erhalten den lokalen Wert); ein Master oder Slave behält auch diese Werte.</p>
                    <p>Import, Rollback und normales Speichern sind auf 64 KiB (65.536 Byte) der fertig zusammengeführten JSON-Datei begrenzt. Darüber lesen die Dienste die Datei nicht; das Speichern wird ohne Änderung abgelehnt. „Rollenprüfung bestanden“ bedeutet nicht, dass die Regelung läuft: Der laufende Betrieb wurde dabei nicht geprüft. Bei gesperrter oder unklarer Rolle nicht Rolle oder Rollenanker zur Umgehung ändern. Das Kästchen „Für Einzelbetrieb ohne HA importieren/wiederherstellen“ ist nur im angebotenen Sonderfall zulässig und meint den dauerhaft stillgelegten anderen Knoten des früheren HA-Paars, nicht das ersetzte Gerät; es deaktiviert keinen Regler.</p>
                </div>
            </div>
        </div>

        <!-- Backup -->
        <div class="col-12 faq-item" data-tags="backup datensicherung wiederherstellung s3 ftp dropbox">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">System</span>
                        Wie erstelle ich ein Backup meiner Daten und Einstellungen?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    Das System legt Update- und Wiederherstellungsbackups in einem konfigurierten Sicherungsverzeichnis außerhalb des Installationsbaums ab. Jedes vollständige Backup besitzt ein Manifest und SHA-256-Prüfsummen; leere oder unlesbare Sicherungen gelten als Fehler.
                    <p>Der Zielbestand beträgt maximal drei automatisch verwaltete System-Backup-Familien und separat maximal drei Web-Installer-Sicherungen. Eine ruhende Daten-Nachsicherung zählt zusammen mit ihrem Vollbackup als eine Familie. Schutzbindungen dürfen die Zielgrenzen vorübergehend überschreiten; ungeschützte Altbestände werden weiter sicher bereinigt, die offene Zielgrenze bleibt sichtbar und wird bei der nächsten sicheren Backup-Bereinigung erneut angewendet.</p>
                    <p>E3DC-Control überträgt Sicherungen nicht selbst auf ein externes Ziel; dafür das Sicherungsverzeichnis mit eigenen Mitteln kopieren. Konfiguration, Statistikdatenbank, Matter-Kopplungsdaten und persistente Betriebszustände werden nur dann als gesichert gemeldet, wenn die Pflichtdateien lesbar geprüft wurden.</p>
                </div>
            </div>
        </div>

        <!-- High Availability -->
        <div class="col-12 faq-item" data-tags="ha standby master slave cluster hochverfügbarkeit">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">HA</span>
                        Was bedeutet die Anzeige "Standby" (Slave) im Cluster?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    Im High-Availability-Modus (HA) werden zwei Systeme parallel betrieben. Einer ist der <strong>Master</strong> (aktiv, steuert das Hauskraftwerk), der andere ist der <strong>Slave</strong> (Standby, horcht auf den Master).
                    <p>Bei Kontaktverlust übernimmt der Standby-Knoten die Regelung nicht automatisch, auch nicht bei eingeschaltetem „Auto-Failover“. E3DC-Control meldet den Kontaktverlust einmal je Unterbrechung; die Steuerdienste des Standby-Knotens bleiben gestoppt.</p>
                </div>
            </div>
        </div>

        <!-- Update -->
        <div class="col-12 faq-item" data-tags="update version aktualisierung git pull">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Update</span>
                        Wie führe ich ein systemweites Update durch?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    Ein Update wird über den sichernden Installer durchgeführt:
                    <ol>
                        <li>Über die Konfigurationsseite mit dem Knopf „System Update“.</li>
                        <li>Bei aktuellen Ständen direkt über den Menüpunkt <em>Update</em> im Installer.</li>
                    </ol>
                    <p>Weboberfläche, Konsole und Installer-Menü starten denselben root-eigenen Hintergrundauftrag und verwenden gemeinsam <code>/run/lock/e3dc-control/update.lock</code>. Sichere root-eigene Altmodi <code>0755</code>/<code>0644</code> werden vor jeder Mutation auf <code>0700</code>/<code>0600</code> normalisiert. Ein unsicherer Lockknoten bricht vor Produkt- oder Dienständerungen kontrolliert ab; bei einem belegten Lock muss der laufende Update- oder Backupauftrag zuerst beendet werden. Die automatische Updateprüfung verwendet dieselbe Stable-Quelle und informiert nur über einen neuen Stand. Der lokale Git-Stand ist keine Updateautorität. Vor Backup und nach Writer-Ruhe vergleicht der Ziel-Updater jedoch die exakt betroffenen Produkt- und Löschpfade inhaltlich mit einem belegten veröffentlichten Ausgangsstand. Unveränderte Dateien laufen ohne Rückfrage weiter; lokale Abweichungen werden einzeln genannt und benötigen eine an Ziel, Dateiliste und Fingerprints gebundene Bestätigung. Unbekannte Dateien außerhalb der Zielprojektion bleiben unangetastet. Erst danach erstellt der Ziel-Updater das Vollbackup, stoppt die betroffenen Dienste einmal kurz, ersetzt Dateien und Rechte und bestätigt den Wiederanlauf.</p>
                    <p><strong>Rechte ohne Releasewechsel reparieren:</strong> Die eigenständige Rechtereparatur prüft und korrigiert nur Besitzer, Gruppe und Modus bekannter Produkt- und Laufzeitpfade. Sie erstellt kein Vollbackup, ersetzt keinen Dateiinhalt und startet keine Regelungsdienste neu. Releasegleiche Einträge werden im ersten Auftrag sofort korrigiert. Inhaltlich lokal geänderte Produktdateien bleiben unangetastet und werden vollständig angezeigt; eine fünf Minuten gültige Einmalfreigabe bindet Rechtevertrag, exakte Pfadliste und Datei-Fingerprints, bevor ausschließlich deren Metadaten repariert werden.</p>
                    <p><strong>Private Vorbereitung, lesbarer Betrieb:</strong> Der private Downloadbereich bleibt root-eigen mit <code>0700</code>/<code>0600</code>. Beim Dateiaustausch erhält nur der betriebene Produktbaum definierte Live-Rechte. Konfigurationen, Zugangsdaten und Laufzeitdaten behalten ihre strengeren Regeln. Vor dem Dienststart müssen PHP-Pfadauflösung und Installer-Importkette den gebundenen Pfad in einer bereinigten Umgebung als <code>www-data</code> lesen können; die private Service-Pythonumgebung wird dafür nicht geöffnet. Unter einem privaten Home-Pfad ergänzt der Updater auf echten benötigten Vorfahren nur das Traversierrecht; Auflisten, Lesen und Schreiben bleiben gesperrt.</p>
                    <p>Für eine heterogene Altinstallation genügt genau eine auf den Raspberry Pi kopierte Datei. Im Ablageverzeichnis wird sie ohne Pfad- oder Rollenargument gestartet:</p>
                    <pre>sudo /bin/sh ./e3dc-update-bootstrap</pre>
                    <p>Der damit gestartete veröffentlichte Updatepfad ermittelt Installationsordner, Installationsbenutzer und Anlagenrolle selbst und arbeitet im Hintergrund. Der Start gibt Status- und Protokollbefehl aus; das Terminal kann danach geschlossen werden. Bei mehreren gleichrangig erkannten Installationen oder einer widersprüchlichen Rolle stoppt der Auftrag mit Diagnose, statt zu raten.</p>
                    <p>Auch bei derselben installierten Version bleibt der Ablauf gleich: Vollbackup, ein kurzer Dienststopp, Austausch, Rechtekorrektur, Neustart und Ergebnisprüfung.</p>
                    <p><strong>Einmaliger Altstandsübergang:</strong> Auch bei einem fehlenden oder defekten lokalen Updater wird ausschließlich der oben gezeigte Ein-Datei-Bootstrap verwendet. Ein fester Installationspfad, ein vorgeschaltetes <code>chmod</code> oder ein direkter Aufruf von <code>installer_main.py</code> ist nicht erforderlich.</p>
                    <p>Für den einmaligen Wechsel auf die bereinigte Historie den Installer verwenden. Den manuellen Schritt <code>git pull --ff-only</code> dabei überspringen. Der Installer erstellt und prüft zuerst das externe Backup und validiert anschließend Zielstand, Dienste und Weboberfläche.</p>
                    Updates werden im Changelog oben rechts im Dashboard signalisiert.
                </div>
            </div>
        </div>

        <h4 class="mt-5 mb-4 text-accent"><i class="fas fa-microchip me-2"></i>Automation & Smart Home</h4>

        <!-- MQTT Hub -->
        <div class="col-12 faq-item" data-tags="mqtt hub smarthome iobroker homeassistant">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">SmartHome</span>
                        Wie binde ich die Daten in Home Assistant oder ioBroker ein?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    Der <strong>Smart Home MQTT-Hub</strong> sendet alle Live-Daten (PV, Batterie, Haus, Grid) an den eingerichteten Broker.
                    <p>Standard-Präfix ist <code>e3dc/</code>. In Home Assistant die Daten über die MQTT-Integration abonnieren. Beispiel-Topic für den Hausverbrauch: <code>e3dc/live/home_w</code>. Die Weboberfläche aktualisiert ihre Daten über regelmäßige HTTP-Abfragen; der E3DC-WebSocket-Dienst ist seit 5.5.6 entfernt. Für externe Smart-Home-Systeme steht MQTT zur Verfügung.</p>
                </div>
            </div>
        </div>

        <h4 class="mt-5 mb-4 text-accent"><i class="fas fa-car me-2"></i>Fahrzeuge</h4>

        <!-- Interpolation SoC -->
        <div class="col-12 faq-item" data-tags="soc auto fahrzeug bluelink interpolation hyundai kia">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Fahrzeug</span>
                        Warum weicht der SoC im Dashboard vom Auto-Display ab?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    Auto-APIs (wie Bluelink oder Kia Connect) haben oft Limits für Cloud-Anfragen. Damit der Ladestand flüssig wandert, berechnen wir die <strong>Interpolation</strong> basierend auf der geladenen Energie (kWh) und der Akkukapazität.
                    <br><br>
                    Den eingetragenen Wert <code>car_capacity</code> prüfen. Ist dieser zu klein, steigt der berechnete SoC schneller als der echte Wert. Beim nächsten Cloud-Sync wird der Wert dann unschön "zurückgesetzt".
                </div>
            </div>
        </div>

        <h4 class="mt-5 mb-4 text-accent"><i class="fas fa-calculator me-2"></i>Bilanzen & Kosten</h4>

        <!-- Kosten & Ersparnis -->
        <div class="col-12 faq-item" data-tags="kosten ersparnis preis geld euro statistik bilanz">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Finanzen</span>
                        Wie werden Kosten und Ersparnisse in der Statistik berechnet?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    Das System nutzt die <strong>echten dynamischen Strompreise</strong> (z.B. von Tibber oder Awattar), falls konfiguriert.
                    <p>Die <strong>Kosten</strong> ergeben sich aus dem Netzbezug multipliziert mit dem Preis zum jeweiligen Zeitpunkt. Die <strong>Ersparnis</strong> berechnet sich aus dem Eigenverbrauch (PV + Batterie) multipliziert mit dem Netzpreis, den man in diesem Moment gespart hat.</p>
                </div>
            </div>
        </div>

        <!-- Wallbox History Repair -->
        <div class="col-12 faq-item" data-tags="wallbox history historie repair reparatur csv db doppelt hausverbrauch korrektur double accounting">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Bilanzen</span>
                        Wie korrigiere ich historische Wallbox-Ladedaten und den Hausverbrauch?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Wenn in der Vergangenheit Ladedaten der Wallbox nicht korrekt in der Langzeit-Statistik erfasst und fälschlicherweise dem Hausverbrauch zugeschlagen wurden ("Double-Accounting"), gibt es ab Version v3.9.0 das <strong>Wallbox History Repair Tool</strong>.</p>
                    <p>Öffnen Sie <code>repair_wb_history.php</code> direkt im Browser, melden Sie sich bei Bedarf mit der Web-PIN an und bestätigen Sie die Reparatur im Formular. Erst danach liest das Tool die hochdetaillierten Original-Sitzungen aus dem Schatten-Log (<code>wb_sessions.csv</code>) aus, summiert sie kalendergenau und überschreibt die SQLite-Datenbank (<code>e3dc_stats.db</code>) rückwirkend. Der Hausverbrauch wird mathematisch bereinigt, womit die Gesamtbilanz (auch für vergangene Monate) wieder exakt stimmt.</p>
                </div>
            </div>
        </div>

        <!-- Netzbezug und Hausverbrauch reparieren -->
        <div class="col-12 faq-item" data-tags="netzbezug hausverbrauch grid_in grid_out vertauscht autarkie doppelt doublecounting reparatur datebank history">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Bilanzen</span>
                        Warum stimmt der Hausverbrauch in der Langzeithistorie nicht mehr (Netzbezug fehlt) oder Einspeisung/Bezug sind vertauscht?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Wenn Anlagen einen PV-Überschuss aufweisen, wurde in der E3DC-History (bis v3.9.5) der Netzbezug fälschlicherweise als "Einspeisung" und die Einspeisung als "Bezug" gespeichert. Ebenso konnte es vorkommen, dass in Datenbanken (z.B. aus Altsystemen) der Netzbezug nicht korrekt zum Hausverbrauch addiert wurde, wodurch der errechnete Hausverbrauch geringer als der Netzbezug war.</p>
                    <p><strong>Lösung ab v3.9.6:</strong> Das Live-System archiviert die Werte nun immer plausibel geprüft. Für die Korrektur historischer Werte in der SQLite-Datenbank den folgenden Reparaturbefehl ausführen.</p>
                    <pre>python3 &lt;INSTALL_PATH&gt;/Installer/repair_home_grid_doublecounting.py --force</pre>
                </div>
            </div>
        </div>

        <!-- Invertierter Wurzelzähler -->
        <div class="col-12 faq-item" data-tags="zähler wurzelzähler invertiert vorzeichen e3dc netz strom positiv negativ">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">System</span>
                        Die Phasenwerte (L1–L3) des Wurzelzählers haben das falsche Vorzeichen?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>E3DC-Control übernimmt die Phasenwerte unverändert vom E3DC-Leistungsmesser und dreht kein Vorzeichen. Ein falsches Vorzeichen weist auf einen falsch eingebauten Leistungsmesser hin; diesen nutzt auch der E3DC selbst für seine Regelung. Die Prüfung gehört deshalb zum Installationsbetrieb.</p>
                    <p>Gehören die Werte zu einem anderen Zähler, die Zuordnung unter <strong>Wurzelzähler / PM-Index</strong> im Bereich <em>E3DC-Heimspeicher › Verbindung und Leistungsmesser</em> des Konfigurations-Editors prüfen. Änderungen wirken nach einem Neustart des Live-Dienstes.</p>
                </div>
            </div>
        </div>

        <!-- Externer Balken -->
        <div class="col-12 faq-item" data-tags="ext_pv externer generator wechselrichter bhkw pv grün balken langzeit">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Bilanzen</span>
                        Wieso taucht mein externes BHKW / 2. Wechselrichter in der Langzeithistorie separat als grüner Balken auf?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Bisher wurde Energie von externen Stromerzeugern (BHKW, Fremd-Wechselrichter), die über einen Leistungsmesser am E3DC-System angeschlossen sind, in der Statistik oft versteckt abgerechnet.</p>
                    <p>Ab v3.9.6 wird in der Langzeitauswertung und in den Live-Statistiken diese Energie nun sauber vom reinen Speichersystem-Ertrag (gelb) getrennt und als ehrlicher, <strong>separater grüner Balken (Ext_PV_Energy_kWh)</strong> dargestellt, der auch exakt mit in die Autarkie-Berechnung einfließt.</p>
                </div>
            </div>
        </div>

        <!-- IDM / Tages-AZ -->
        <div class="col-12 faq-item" data-tags="idm wärmepumpe jaz tages-az effizienz">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Heizung</span>
                        Was ist der Unterschied zwischen JAZ und Tages-AZ?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Die Jahresarbeitszahl (JAZ) teilt die erzeugte Wärme eines Jahres durch den dafür verbrauchten Strom. Die Tages-AZ verwendet dieselbe Rechnung für den laufenden Tag. E3DC-Control zeigt eine Tages-AZ an, sobald belegte Wärme- und Stromwerte für den Zeitraum vorliegen.</p>
                    <p>Bei iDM zeigt E3DC-Control die <strong>Gesamt-JAZ</strong> aus der gesamten erzeugten Wärmemenge und dem eingetragenen Gesamtstromverbrauch. Bei der Wärmequelle „Automatisch“ zeigt die Oberfläche die Arbeitszahl und den COP ohne Effizienzfarbe.</p>
                </div>
            </div>
        </div>

        <!-- Modbus Vorgaben WP -->
        <div class="col-12 faq-item" data-tags="idm waermepumpe pv grundlast register 74 takt taktschutz rampe heartbeat">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">IDM</span>
                        Wie funktioniert die iDM PV-Grundlast und der neue Taktschutz?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Ab v4.8.9 kann der Energy Manager der iDM über Register 74 einen begrenzten PV-Überschuss in kW melden, z.B. maximal 2.0 kW. Rampe, Deadband, Heartbeat und Mindest-Schreibabstand sind im Config-Editor einstellbar.</p>
                    <p>Es werden dabei keine Temperatur-Sollwerte zyklisch geschrieben. Der PV-Boost besitzt zusätzlich Mindestlaufzeit und Wiedereinschaltsperre, damit die Wärmepumpe bei Wolkenwechseln nicht ständig taktet.</p>
                    <p>Der manuelle iDM-Scanner dient ausschließlich der Diagnose: Er liest Input-Register 1006 einmal per FC04. Ohne passend gebundenes Modell, Protokoll, Firmware und Unit-ID bleibt der Rohwert unbewertet; der Scanner schreibt keine Register.</p>
                </div>
            </div>
        </div>

        <div class="col-12 faq-item" data-tags="wärmepumpe modbus vorgabe sollwert heizung warmwasser kühlung idm luxtronik">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wärmepumpe</span>
                        Wo sehe ich, welche Vorgaben an die Wärmepumpe gesendet werden?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Das Wärmepumpen-Dashboard zeigt in Echtzeit ganz unten im Block <strong>"MODBUS SET-WERTE (VORGABEN)"</strong> exakt die Werte an, die durch den E3DC-Manager via Modbus auf die Anlage geschrieben werden:</p>
                    <ul>
                        <li><strong>Bei IDM-Anlagen:</strong> Drei getrennte Kacheln für Heizung, Warmwasser und Kühlung (0 = Auto-Betrieb der Anlage, 1 = PV-Überschuss-Anforderung aktiv).</li>
                        <li><strong>Bei Luxtronik-Anlagen:</strong> Das Dashboard zeigt die vom Energy Manager gesetzten Sollwerte und die ausgelesenen Betriebsmodi für Heizung und Warmwasser an.</li>
                    </ul>
                </div>
            </div>
        </div>

        <!-- Batterie & Vitals Sektion -->
        <h4 class="mt-5 mb-4 text-accent"><i class="fas fa-heartbeat me-2"></i>Batterie &amp; Vitals</h4>

        <!-- Verbindungsfehler RSCP -->
        <div class="col-12 faq-item" data-tags="vitals batterie rscp verbindung fehler soh zyklus aes">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Vitals</span>
                        Vitals-Seite zeigt "Verbindungsfehler zum RSCP" – was tun?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Das Batterie-Vitals Dashboard kommuniziert direkt mit der E3DC via dem RSCP-Protokoll (Port 5033). Mögliche Ursachen:</p>
                    <ul>
                        <li><strong>RSCP nicht aktiviert:</strong> Im E3DC-Portal unter <em>Mein E3DC &gt; RSCP</em> muss der Zugang aktiv sein und ein AES-Passwort gesetzt werden.</li>
                        <li><strong>Falsche Zugangsdaten:</strong> In der Konfiguration <code>e3dc_user</code>, <code>e3dc_password</code>, <code>server_ip</code> und <code>aes_password</code> prüfen.</li>
                    </ul>
                </div>
            </div>
        </div>

        <!-- E3DC History 0xFFFFFFFF -->
        <div class="col-12 faq-item" data-tags="0xffffffff 4294967295 rscp history historie datenbank fehler ffffffff uint64">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">System</span>
                        Historische Datenabfragen geben den Wert 0xFFFFFFFF (4294967295) zurück?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Dies ist ein bekannter E3DC-RSCP "Quirk" (Eigenheit) beim Abfragen der historischen Ertrags-Datenbank (<code>TAG_DB_REQ_HISTORY_DATA_DAY</code> etc.).</p>
                    <p>Wenn man für die Zeitanfragen den herkömmlichen 12-Byte <code>Timestamp</code> Typ statt einem 8-Byte UNIX-Timestamp (<code>Uint64</code>) übergibt, antwortet die E3DC Firmware nicht mit einem ordnungsgemäßen "Type Error". Stattdessen sendet sie stumm den maximalen 32-Bit Overflow Wert <strong>4294967295 (0xFFFFFFFF)</strong> als Payload zurück.</p>
                    <p>Ab E3DC-Control v3.9.0 senden die Python-Skripte automatisch die erzwungenen Unix-Timestamps, um korrekte und lückenlose Historien zu generieren.</p>
                </div>
            </div>
        </div>

        <!-- Keine Temperaturen / 0 mV Drift -->
        <div class="col-12 faq-item" data-tags="vitals batterie temperatur drift spannung 0 null firmware">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Vitals</span>
                        Temperaturen fehlen oder Zell-Drift zeigt 0 mV an?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Dies ist ein bekanntes Verhalten bei bestimmten E3DC-Firmwareversionen (z.B. P10_2025). Die Firmware verpackt Zelltemperaturen in einem zusätzlichen, verschachtelten <code>BAT_DATA</code>-Container, statt sie flach zurückzugeben.</p>
                    <p>Zusätzlich enthält diese Firmware-Version einen Bug, bei dem <strong>Zellspannungswerte (~3.85V)</strong> fälschlicherweise in die Temperaturliste eingemischt und leere Sensoren als <strong>0.0°C</strong> aufgefüllt werden. Das Dashboard filtert beides automatisch heraus.</p>
                    <p>Falls die Werte trotzdem nicht erscheinen: Das System über <strong>System Update</strong> auf den aktuellen Stand bringen.</p>
                </div>
            </div>
        </div>

        <!-- Was bedeutet Zell-Drift? -->
        <div class="col-12 faq-item" data-tags="vitals batterie drift spread spannung zelle degradation balancing">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Vitals</span>
                        Was ist der Zell-Drift und wie hoch darf er sein?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Der <strong>Zell-Drift</strong> (in mV) ist die Differenz zwischen der Zelle mit der höchsten und der niedrigsten Spannung in einem Batterie-Pack. Er ist der wichtigste Frühindikator für den Zustand einer Lithium-Batterie:</p>
                    <ul>
                        <li>🟢 <strong>&lt; 30 mV:</strong> Hervorragend – alle Zellen sind im Gleichgewicht</li>
                        <li>🟡 <strong>30–50 mV:</strong> Gut – normaler Betrieb, kein Handlungsbedarf</li>
                        <li>🟠 <strong>50–100 mV:</strong> Erhöht – im Auge behalten, ggf. Service kontaktieren</li>
                        <li>🔴 <strong>&gt; 100 mV:</strong> Kritisch – mögliche Zelldegradation oder Balancing-Problem, E3DC-Service kontaktieren</li>
                    </ul>
                    <p>Ein hoher Drift entsteht, wenn einzelne Zellen altern und nicht mehr die gleiche Kapazität wie ihre Nachbarn halten. Das BMS (Battery Management System) versucht, dies durch Balancing auszugleichen, hat aber physikalische Grenzen.</p>
                </div>
            </div>
        </div>

        <!-- Warum werden nicht alle Packs angezeigt? -->
        <div class="col-12 faq-item" data-tags="vitals batterie packs schrank ghost leer fehlt">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Vitals</span>
                        Warum werden weniger Packs angezeigt als physisch vorhanden?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Die E3DC-RSCP-API gibt für jeden möglichen Speichersteckplatz einen Container zurück – auch für leere. Das Vitals-Dashboard erkennt "Ghost Packs" (leere Steckplätze ohne echte Daten) automatisch und blendet diese aus.</p>
                    <p>Fehlt ein vorhandenes Batteriepack, die Verbindungen aller Batteriemodule und deren Anzeige im E3DC-Portal prüfen.</p>
                </div>
            </div>
        </div>

        <!-- E3/DC-PV-Ladebegrenzung -->
        <div class="col-12 faq-item" data-tags="e3dc pv ladebegrenzung dcdc dc first zusatzwechselrichter auto max charge power speicher">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Speicher</span>
                        Was bewirkt „Laden an E3DC-PV koppeln“?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Die Option gibt dem E3/DC für Kurvenladung und DV-PV-Speichern einen sanften, flüchtigen Laderahmen: Die vom Storage-Simulator geplante Ladeleistung bleibt die Obergrenze, wird aber zusätzlich auf die aktuelle E3/DC-PV-Leistung begrenzt. Leistung eines zusätzlichen AC-Wechselrichters erhöht diesen Rahmen nicht.</p>
                    <ul>
                        <li>E3/DC bleibt in <strong>AUTO</strong>; Entladen für wechselnden Hausverbrauch bleibt jederzeit möglich.</li>
                        <li>Sinkt die E3/DC-PV-Leistung, wird die Ladegrenze nachgeführt.</li>
                        <li>Fehlt ein frischer, gültiger PV-Split, werden diese PV-basierten Ladepfade sicher auf 0 W begrenzt.</li>
                        <li>Führt die experimentelle neue Speicherregelung den Speicher, gilt die Begrenzung für jede Speicherladung außer Netzladen, auch ohne laufende Kurvenladung. Soll der Speicher auch Leistung eines Zusatz-Wechselrichters aufnehmen, ist die Option auszuschalten.</li>
                        <li>Die Funktion setzt ausschließlich flüchtige EMS-Grenzen und verändert keine dauerhaften Geräteeinstellungen.</li>
                    </ul>
                    <p>Das ist ein DC-first-Rahmen, aber keine physikalische Garantie, dass im E3/DC zu jedem Zeitpunkt ausschließlich DC-Leistung in die Batterie fließt. Preis- und ausdrücklich freigegebenes Netzladen bleiben eigenständige Verträge.</p>
                </div>
            </div>
        </div>

        <!-- Peak Shaving am Netzbezug -->
        <div class="col-12 faq-item" data-tags="peak shaving lastspitze netzbezug viertelstunde puffer reserve hysterese netz nachladen">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Lastspitzen</span>
                        Wie funktioniert Peak Shaving am Netzbezug?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Peak Shaving begrenzt den mittleren Netzbezug in einer festen Zähler-Viertelstunde. Beim Begrenzen und Halten bleibt E3/DC in AUTO; der Storage Manager setzt nur den flüchtigen Lade- oder Entladerahmen, der zum Schutz der eingestellten Grenze erforderlich ist. Die Funktion fordert keine Netzeinspeisung an.</p>
                    <ul>
                        <li>Der Speicherpuffer muss oberhalb der wirksamen Notstromreserve liegen.</li>
                        <li>Unterhalb der Speicherschwelle rechnet E3DC-Control alle 30 Sekunden aus dem Netzbezug der laufenden Viertelstunde, wie viel der Akku liefern muss. Reicht die Viertelstunde, bleibt der Puffer stehen.</li>
                        <li>Maßgeblich ist der Mittelwert der Viertelstunde: Der momentane Netzbezug darf zeitweise über der eingestellten Grenze liegen. Der Speicherstatus nennt dann den Stand der Viertelstunde.</li>
                        <li>Oberhalb der Speicherschwelle entlädt der E3/DC frei. Für lange Spitzen mit mehr Akkureserve die Speicherschwelle höher setzen.</li>
                        <li>Wallboxen erhalten höchstens den Rest der Viertelstunde, der nach dem übrigen Netzbezug des Hauses bleibt, auch beim Laden aus dem Netz. Reicht er nicht für den Mindeststrom, hält die Wallbox den Mindeststrom und beendet die Ladung nach drei Minuten, frühestens nach der Mindestladezeit; sie startet wieder, sobald der Rest den Mindeststrom trägt.</li>
                        <li>Leistungs- und SoC-Hysterese verhindern Flattern; der Sicherheitsabstand deckt Messabweichungen und einen Lastsprung am Ende der Viertelstunde.</li>
                        <li>Bei einer zu großen Messlücke begrenzt die Regelung nicht; unterhalb der Speicherschwelle bleibt der Puffer stehen. Sie beginnt erst mit einer neuen vollständigen Viertelstunde.</li>
                        <li>Netz-Nachladung des Puffers ist ein eigener, standardmäßig ausgeschalteter Opt-in, verwendet vorübergehend den angeforderten Netzlademodus und bleibt an Viertelstunden- und Hausanschlussgrenze gebunden.</li>
                    </ul>
                </div>
            </div>
        </div>

        <!-- PV-Prognosediagnose -->
        <div class="col-12 faq-item" data-tags="pv prognose diagnose e3dc historie 15 minuten trefferabweichung richtungsversatz vergleichsabdeckung">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Prognose</span>
                        Was macht die optionale PV-Prognosediagnose?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Ein eigener niedrig priorisierter Dienst vergleicht gespeicherte E3/DC-DC-Prognosen mit abgeschlossenen nativen 15-Minuten-Historienslots. Er zeigt Trefferabweichung, Richtungsversatz, energiegewichtete Gesamtabweichung und Vergleichsabdeckung sowohl insgesamt als auch getrennt nach dem Erfassungs-Vorlauf.</p>
                    <ul>
                        <li>Die Funktion ist standardmäßig <strong>aus</strong>. Dann erfolgen weder Historienabfrage noch Datenbankschreibzugriff.</li>
                        <li>Rohdaten liegen privat außerhalb des Webverzeichnisses. In der Installationszentrale erscheint nur eine kleine bereinigte Zusammenfassung; Dashboard und mobile Ansicht zeigen die Diagnose nicht.</li>
                        <li>Vor mindestens 96 ertragsrelevanten Slots aus sieben Vergleichstagen und ohne vollständige Forecast-/Ist-Abdeckung bleiben Werte als vorläufig gekennzeichnet.</li>
                        <li>Der aktuelle Wert ist eine deterministische Punktprognose. Er gilt nicht automatisch als P50; echte Quantile benötigen ein ausdrücklich gebundenes Quantilniveau und die Konvention <code>cdf</code> oder <code>exceedance</code>.</li>
                        <li>Nur E3/DC-DC-PV besitzt derzeit ein gültiges Forecast-/Ist-Paar. Zusatzwechselrichter, Haus, Wärme und Wallbox bleiben ohne eigene validierte Ist-Historie <code>EVIDENCE_LIMIT</code>.</li>
                        <li>Abregelung, Wechselrichter-Clipping und externe Abschaltung sind noch nicht als eigener Qualitätsfilter gebunden. Die Werte bleiben sichtbar diagnostisch, dürfen aber keine verfügbare PV-Leistung oder Regelungsfreigabe beweisen.</li>
                        <li>Die Diagnose ändert weder Prognosemodell noch Konfiguration oder Speicherregelung.</li>
                    </ul>
                </div>
            </div>
        </div>

        <!-- PV-Einspeisebegrenzung -->
        <div class="col-12 faq-item" data-tags="pv einspeisebegrenzung abregelung einspeise limit netzeinspeise grenze kuppe ersparnis">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">PV-Einspeisebegrenzung</span>
                        Was zeigt die grüne Fläche im Diagramm?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Die PV-Einspeisebegrenzung hält die Einspeisung unter dem konfigurierten <strong>Netzeinspeiselimit</strong>. Im Verlaufs- und Hybrid-Diagramm zeigt die <strong>grüne Kuppe</strong> den PV-Überschuss, der ohne Speicherpufferung abgeregelt worden wäre.</p>
                    <p>Das Overlay ist ab v3.8.8.2 standardmäßig aktiv. Die rote gestrichelte Linie zeigt die dynamische Grenze (reagiert auf Hausverbrauch in Echtzeit).</p>
                    <p>Diese Darstellung ist nicht das neue <strong>Peak Shaving am Netzbezug</strong>. Dort begrenzt der Speicher teure Viertelstunden-Bezugsspitzen aus dem Stromnetz.</p>
                </div>
            </div>
        </div>

        <!-- Hybrid-Diagramm -->
        <h4 class="mt-5 mb-4 text-accent"><i class="fas fa-chart-line me-2"></i>Diagramme</h4>

        <div class="col-12 faq-item" data-tags="hybrid diagramm verlauf prognose zeitfenster 6h 12h 24h 48h mitte zukunft vergangenheit">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Hybrid-Chart</span>
                        Wie funktioniert das Hybrid-Diagramm (Live + Prognose)?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Das Hybrid-Diagramm verbindet den historischen Verlauf (durchgezogene Linien) nahtlos mit der Energie-Prognose (gestrichelte Linien) in einem einzigen Chart.</p>
                    <p>Die <strong>Zeitfenster-Buttons</strong> (6h / 12h / 24h / 48h) teilen das Fenster exakt hälftig auf:</p>
                    <ul>
                        <li><strong>6h</strong> → 3h Vergangenheit + 3h Zukunft</li>
                        <li><strong>12h</strong> → 6h Vergangenheit + 6h Zukunft</li>
                        <li><strong>24h</strong> → 12h Vergangenheit + 12h Zukunft</li>
                        <li><strong>48h</strong> → 24h Vergangenheit + 24h Zukunft</li>
                    </ul>
                    <p>Die aktuelle Uhrzeit liegt damit immer <strong>genau in der Mitte</strong> des Charts. Die X-Achse zeigt saubere <strong>15-Minuten-Ticks</strong> (:00 / :15 / :30 / :45).</p>
                </div>
            </div>
        </div>

        <!-- Dark/Bright Mode -->
        <div class="col-12 faq-item" data-tags="dark mode bright light theme hell dunkel batterie gradient hintergrund flackern">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">UI</span>
                        Der Batterie-Hintergrund im Energiefluss bleibt nach Theme-Wechsel im alten Modus?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Ab v3.8.8.10.2 reagiert der Batterie-SOC-Gradient im Energiefluss-Diagramm <strong>sofort</strong> auf den Dark/Bright-Mode-Wechsel – kein Strg+F5 oder Datenpoll mehr nötig.</p>
                    <p>Die Lösung basiert auf CSS Custom Properties (<code>--bat-fill</code>, <code>--bs-body-bg</code>), die der Browser nativ und synchron aktualisiert. Falls auf älteren Systemen noch ein Flackern auftreten sollte, hilft ein einmaliges Hard-Refresh (<code>Strg+F5</code>), um den Browser-Cache zu leeren.</p>
                </div>
            </div>
        </div>

        <!-- Web-Push -->
        <h4 class="mt-5 mb-4 text-accent"><i class="fas fa-bell me-2"></i>Benachrichtigungen</h4>

        <!-- Telegram UI -->
        <div class="col-12 faq-item" data-tags="telegram watchdog bot token chatid meldung script setup konfiguration">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Telegram</span>
                        Wo stelle ich Telegram für den System-Watchdog ein?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Früher mussten Telegram-Daten kompliziert im Installer-Terminal über ein Bash-Skript übergeben werden. Ab E3DC-Control v3.9.0 pflegen Sie Token und Chat-ID <strong>bequem im Web-Interface</strong> unter <em>Konfiguration → System › Benachrichtigungen</em>.</p>
                    <p>Sobald Sie die Daten dort speichern, übernimmt der Pi-Watchdog diese Änderungen vollautomatisch "live" im Hintergrund ohne weiteren Installer-Aufruf und sendet bei Systemhängern sofort Notfall-Meldungen auf Ihr Smartphone.</p>
                </div>
            </div>
        </div>

        <div class="col-12 faq-item" data-tags="web push push notification benachrichtigung pwa smartphone handy alarm">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Web-Push</span>
                        Wie richte ich Push-Benachrichtigungen auf dem Smartphone ein?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>E3DC-Control unterstützt native Web-Push-Benachrichtigungen (kein App-Store nötig). Voraussetzung ist die PWA-Installation:</p>
                    <ol>
                        <li>Das Dashboard im Browser (Chrome oder Safari) über die Cloudflare-Adresse oder die lokale IP-Adresse öffnen.</li>
                        <li>Installieren Sie die Seite als PWA (<em>"Zum Home-Bildschirm hinzufügen"</em>).</li>
                        <li>In der PWA <strong>Konfiguration → System › Benachrichtigungen</strong> öffnen.</li>
                        <li><strong>„Dieses Gerät registrieren“</strong> wählen und die Browser-Berechtigung bestätigen.</li>
                    </ol>
                    <p>Benachrichtigungen werden gesendet für: Updates verfügbar und Systemwarnungen; bei laufendem Wärmepumpen-Manager zusätzlich Fahrzeug angesteckt, Ziel-SoC erreicht, Fahrzeug trotz Ladeplan nicht angesteckt und Netzausfall (Inselbetrieb). Interaktive <strong>Action-Buttons</strong> (z.B. „Maximal (99h)“) ermöglichen direktes Reagieren ohne Dashboard öffnen zu müssen.</p>
                </div>
            </div>
        </div>

        <!-- Pre-Dump und Quell-Erholung -->
        <h4 class="mt-5 mb-4 text-accent"><i class="fas fa-brain me-2"></i>Lademanagement & KI</h4>

        <!-- Storage Simulator & EPEX -->
        <div class="col-12 faq-item" data-tags="storage simulator ki batterie forecast epex ladeplan v4">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">V4</span>
                        Wie arbeitet der neue Storage Simulator (V4) & Wallbox Ladeplan?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Ab <strong>E3DC-Control v3.9.2</strong> wurde die Batterieladung von starren C++ Parametern auf dynamische KI-gestützte Python Logik umgestellt. Der auf Python basierende <code>storage_simulator</code> läuft als Endlosschleife und zieht alle 15 Minuten Daten heran:</p>
                    <ul>
                        <li><strong>Wetterverlauf:</strong> PV-Erzeugung (korrigiert auf 15-Min-Blöcke).</li>
                        <li><strong>Börsenpreise:</strong> EPEX-Preise der günstigsten Stunden.</li>
                    </ul>
                    <p>Daraus generiert der <code>wallbox_manager</code> kontinuierlich Ladepläne (z.B. <code>native_wallbox_schedule.json</code>). Diese Pläne greift die UI ab und zeigt Ladefenster auch dann sofort an, wenn das Altsystem offline ist.</p>
                </div>
            </div>
        </div>

        <!-- Wallbox Mode 0 Freigabe -->
        <div class="col-12 faq-item" data-tags="wallbox mode 0 e3dc autonom beobachten rscp heartbeat freigabe">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Wallbox</span>
                        Was bedeutet Modus 0 bei E3DC- und Fremd-Wallboxen?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Modus 0 („Aus / autonom“) heißt in der Wallbox-Auswahl <strong>Nur beobachten, E3DC regelt</strong> oder <strong>Nur beobachten, Wallbox regelt</strong>. E3DC-Control übergibt die laufende Laderegelung an den E3DC, die Wallbox oder ein anderes System. Dort muss die Hausanschlussgrenze eingerichtet sein. E3DC-Control startet in diesem Modus keine geplanten Ladefenster.</p>
                    <p>Beim bewussten Wechsel oder beim Fortsetzen einer Pause gibt E3DC-Control die Grundeinstellung einmalig frei, sofern die Wallbox dafür freigegeben ist. Pause, Not-Aus und Ladepunktsperre wirken auch im autonomen Betrieb.</p>
                </div>
            </div>
        </div>

        <!-- Speicher AUTO und Heartbeat -->
        <div class="col-12 faq-item" data-tags="speicher auto predump hysterese heartbeat netzbezug freilauf preisfenster">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Speicher</span>
                        Warum sendet E3DC-Control im AUTO-Modus keinen Heartbeat mehr?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p><code>AUTO</code> ist ein Freigabe-Befehl. Wenn der E3DC bereits im AUTO-Modus ist, sendet Python keinen wiederholten RSCP-Befehl mehr. Die E3DC-Firmware regelt Hausversorgung, Speicher und Netzpunkt dann allein.</p>
                    <p><strong>Wetterbasiertes Laden im E3/DC:</strong> Wenn E3DC-Control die Ladekurve führt, sollte diese E3/DC-Funktion ausgeschaltet sein. Sie ist ein zweiter Ladeplaner und kann Ladekapazität zurückhalten, obwohl E3DC-Control bereits eine passende AUTO-Ladeobergrenze bereitstellt. Die Open-Meteo-/Forecast-Prognose von E3DC-Control bleibt davon unabhängig aktiv. Bei gleichzeitigem E3/DC-Status <em>Laden gesperrt</em> und <em>Warten auf Sonnenschein</em> zeigt E3DC-Control das externe Veto an, verändert die Geräteeinstellung aber nicht automatisch.</p>
                    <p>Die Nachtfreigabe gibt den E3DC bei <code>PV=0W</code> wieder in <code>AUTO</code> frei, statt die Tagesladekurve nachts mit <code>IDLE</code> oder Autodump zu erzwingen. Aktiver Pre-Dump ist davon ausgenommen und läuft weiter.</p>
                    <p>Pre-Dump folgt einer eigenen Entladerampe mit Hysterese. Die normale Ladekurve kann den morgendlichen Pre-Dump dadurch nicht mehr zu früh pausieren.</p>
                    <p>Die aktive Ladekurve sendet ihren berechneten <code>iFc</code>-Wert direkt als Lade- oder Entlade-Führung. Dadurch entstehen keine kurzen Gegenkorrekturen mehr, bei denen zuerst ein um 100 W versetzter Wert und danach sofort der begrenzte Wert an den E3DC gesendet wird.</p>
                    <p>Im günstigen Preisfenster berücksichtigt der Storage Manager die erwartete PV-Erzeugung und den Bedarf bis zum nächsten nutzbaren günstigen Fenster. Vor dem berechneten spätesten Ladestart bleibt der Speicher entladegesperrt und nimmt PV auf; der verbleibende Netzladebedarf wird am Ende des Fensters geladen. Über <code>market_wallbox_enable</code> freigegebene Wallboxen in <code>Sofort bis Preislimit</code> dürfen Netzstrom nutzen. Der normale Marktpfad gibt die Wärmepumpe nicht frei; sie behält ihre Prognose-, PV- und Pre-Dump-Führung mit Taktschutz. Der Negativpreis-Boost kann sie gesondert freigeben.</p>
                    <p>Das ist wichtig, weil wiederholte AUTO-Befehle bestimmte Anlagen alle 30 Sekunden leicht anstoßen konnten. Sichtbar war das als kurze Welle aus Batterie-Laden und Netzeinspeisung.</p>
                </div>
            </div>
        </div>

        <!-- TL-Bremse, 0%-Altanker und Autodump -->
        <div class="col-12 faq-item" data-tags="ladekurve tl bremse autodump wolken storage manager 0 prozent morning soc docker idle discharge">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Ladekurve</span>
                        Warum steht TL-BREMSE im Log, aber der Speicher lädt trotzdem?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Bis v4.7.8 konnte die TL-BREMSE im Log korrekt erscheinen, real aber noch <code>AUTO</code> senden. Damit war die harte Ladebegrenzung praktisch wieder freigegeben. Ab <strong>v4.7.9</strong> sendet die harte TL-Bremse echtes <code>IDLE</code> mit niedrigem Lade-Limit.</p>
                    <p><code>storage_morning_soc=0</code> bedeutet ab v4.7.9 "kein Morgen-Deckel" und nicht mehr "Kurve bei 0% starten". Bereits eingefrorene 0%-Altanker werden verworfen und beim nächsten Planlauf sauber neu aufgebaut.</p>
                    <p>Wenn der Speicher oberhalb der Ladekurve liegt und Last oder Wolken den PV-Überschuss drücken, bleibt der E3DC im normalen Betrieb autonom. Aktives Entladen ist nur noch ein Schutzpfad für Pre-Dump, Preislogik und manuelle Befehle. Abregelschutz, Pre-Dump, aWATTar und Notreserve haben immer Vorrang, damit daraus keine Regelschleife entsteht.</p>
                    <pre>storage_morning_soc = 0   # Morgen-Deckel aus</pre>
                </div>
            </div>
        </div>

        <div class="col-12 faq-item" data-tags="predump pre-dump quell-erholung speicher ladekurve entladen batterie prognose laden">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">Speicher</span>
                        Wie werden Pre-Dump und Quell-Erholung geführt?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Speicher-Entladung, Quell-Erholung und Ladekurve werden zentral durch Storage Simulator und Storage Manager geführt:</p>
                    <ul>
                        <li><strong>Pre-Dump:</strong> entlädt geplant bis zur eingestellten Untergrenze und hält dabei Verbraucher, Netzgrenze und Kurvenstart im Blick.</li>
                        <li><strong>Quell-Erholung:</strong> pausiert die Wärmepumpe nur mit Storage-Manager-Auftrag, damit die Wärmequelle vor einer erwarteten PV-Kante regenerieren kann.</li>
                    </ul>
                    <p>Die Wärmequelle wird in der Wärmepumpen-Konfiguration gesetzt. Quell-Erholung ist nur für Sole/Erdreich, Grundwasser oder Direktverdampfung freigegeben; Luft-Wärmepumpen und unbekannte Quellen werden nicht pausiert.</p>
                    <p><strong>Hinweis:</strong> Der Energy Manager ist dabei nur noch Aktor. Er entscheidet nicht eigenständig gegen die Storage-Manager-Führung.</p>
                </div>
            </div>
        </div>

        <!-- Temperatur KI Prognose -->
        <div class="col-12 faq-item" data-tags="wetter temperatur prognose ml machine learning luxtronik archiv weather_forecast ai ki wärmepumpe verbrauch">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">KI</span>
                        Wie genau prognostiziert die KI den zukünftigen Strom-Verbrauch? (Luxtronik-Archiv)
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Ein wichtiger Faktor für zukünftigen Strombedarf ist der reale Wärmepumpen-Verbrauch (Heizen/Kühlen), der massiv von der Außentemperatur abhängt. Das "Machine-Learning" (ML) von E3DC-Control lernt das Hausverhalten deshalb jede Nacht ab 03:00 Uhr neu aus dem Verlauf und rechnet danach die Verbrauchsprognose sofort neu.</p>
                    <p>Ab v3.9.6 liest das KI-Training historische Außen-Temperaturen aus Ihrem verlässlichen <strong>Luxtronik- / Wärmepumpen-Archiv</strong> in der Datenbank ein und gleicht diese mit der slot-genauen echten <strong>Wetter-Vorhersage für morgen (Open-Meteo API)</strong> ab. So weiß die Software im Voraus stets akkurat, auf welches exakte Temperaturniveau das Haus nachts absinken wird und wie hoch der reale Strombedarf zum Zuheizen sein wird.</p>
                </div>
            </div>
        </div>

        <!-- IDM Kühlung -->
        <div class="col-12 faq-item" data-tags="idm kühlung kühlen sommer kältespeicher register khl boost kühlmodus">
            <div class="faq-card">
                <div class="faq-question">
                    <div>
                        <span class="tag">IDM</span>
                        Wie funktioniert die PV-Überschuss-Kühlung bei IDM-Wärmepumpen?
                    </div>
                    <i class="fas fa-chevron-down"></i>
                </div>
                <div class="faq-answer">
                    <p>Ab v3.8.8.10 steuert E3DC-Control auch die <strong>Kühlfunktion</strong> der IDM-Wärmepumpe via PV-Überschuss:</p>
                    <ul>
                        <li>Sobald die Außentemperatur die Heizgrenze überschreitet (<strong>Sommermodus</strong>), fordert der Energy Manager zusätzlich Kühlenergie an (Register 1711).</li>
                        <li>Die Zieltemperatur des Kältespeichers wird im Dashboard unter <strong>Kühlung Soll (KHL)</strong> eingestellt (Register 1010).</li>
                        <li>Hysterese: Das System kühlt nur, wenn die Ist-Temperatur mehr als 2°C über dem Sollwert liegt.</li>
                        <li>Auch der <strong>manuelle Boost-Button</strong> im Dashboard aktiviert im Sommer automatisch die Kühlung parallel zur Warmwasserbereitung.</li>
                    </ul>
                </div>
            </div>
        </div>

    </div>

    <div id="docResults" class="mt-2 mb-5" hidden>
        <h2 class="h5"><i class="fas fa-book me-2 text-accent"></i>Treffer in der Dokumentation</h2>
        <div id="docResultList"></div>
        <p id="docResultNote" class="small text-secondary mb-0"></p>
    </div>

    <div id="noResults" class="text-center py-5" style="display: none;">
        <i class="fas fa-search fs-1 text-muted mb-3"></i>
        <h4>Keine Hilfethemen gefunden.</h4>
        <p class="text-muted">Andere Begriffe wie „MQTT“, „Solar“ oder „Tibber“ versuchen.</p>
    </div>
</div>

<script src="assets/vendor/bootstrap/js/bootstrap.bundle.min.js"></script>
<script>
    // FAQ Toggle
    document.querySelectorAll('.faq-question').forEach(q => {
        q.addEventListener('click', () => {
            const card = q.parentElement;
            const answer = card.querySelector('.faq-answer');
            const isOpen = answer.style.display === 'block';
            answer.style.display = isOpen ? 'none' : 'block';
            q.querySelector('i').style.transform = isOpen ? 'rotate(0deg)' : 'rotate(180deg)';
        });
    });

    // Suche: FAQ auf dieser Seite und mitgelieferte Dokumentation (offline, Index aus doc/*.md)
    const searchInput = document.getElementById('helpSearch');
    const items = document.querySelectorAll('.faq-item');
    const faqContainer = document.getElementById('faqContainer');
    const noResults = document.getElementById('noResults');
    const docResults = document.getElementById('docResults');
    const docJump = document.getElementById('docJump');
    const docResultList = document.getElementById('docResultList');
    const docResultNote = document.getElementById('docResultNote');
    const DOC_INDEX_URL = <?= json_encode('doku_suche.json?v=' . (@filemtime(__DIR__ . '/doku_suche.json') ?: 0)) ?>;
    const DOC_BASE_URL = <?= json_encode(E3DC_DOC_BASE_URL) ?>;
    const DOC_MAX_HITS = 8;
    let docIndex = null;
    let docIndexLoad = null;
    let docSearchTimer = null;

    function helpSearchWords(term) {
        return String(term || '').toLowerCase().split(/\s+/).filter(Boolean);
    }

    function helpEscape(text) {
        return String(text).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
    }

    function helpMark(text, words) {
        // Erst im Rohtext markieren, dann jedes Stück einzeln maskieren: keine Treffer in HTML-Entitäten.
        const parts = words.filter(Boolean).map(w => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
        if (!parts.length) return helpEscape(text);
        const re = new RegExp('(' + parts.join('|') + ')', 'gi');
        return String(text).split(re).map((part, i) => (i % 2 ? '<mark>' + helpEscape(part) + '</mark>' : helpEscape(part))).join('');
    }

    function docSearch(index, words) {
        if (!index || !Array.isArray(index.abschnitte) || words.length === 0) return [];
        const hits = [];
        index.abschnitte.forEach(section => {
            const title = String(section.t || '').toLowerCase();
            const text = String(section.x || '').toLowerCase();
            let score = 0;
            for (const w of words) {
                const inTitle = title.includes(w);
                if (!inTitle && !text.includes(w)) return;
                score += inTitle ? 5 : 1;
            }
            hits.push({section, score});
        });
        hits.sort((a, b) => b.score - a.score || String(a.section.d).localeCompare(String(b.section.d)));
        return hits;
    }

    function docSnippet(text, words) {
        const lower = text.toLowerCase();
        let pos = -1;
        for (const w of words) {
            const p = lower.indexOf(w);
            if (p >= 0 && (pos < 0 || p < pos)) pos = p;
        }
        const start = Math.max(0, pos - 80);
        const end = Math.min(text.length, (pos < 0 ? 0 : pos) + 200);
        return (start > 0 ? '… ' : '') + text.slice(start, end).replace(/\s+/g, ' ') + (end < text.length ? ' …' : '');
    }

    function renderDocResults(term) {
        const words = helpSearchWords(term);
        docJump.hidden = true;
        if (words.join('').length < 3 || !docIndex) {
            docResults.hidden = true;
            return 0;
        }
        const hits = docSearch(docIndex, words);
        docJump.hidden = hits.length === 0;
        docJump.textContent = '↓ ' + hits.length + ' Treffer in der Dokumentation';
        docResultList.innerHTML = hits.slice(0, DOC_MAX_HITS).map((hit, i) => {
            const s = hit.section;
            const link = DOC_BASE_URL + encodeURIComponent(s.d) + (s.a ? '#' + encodeURIComponent(s.a) : '');
            return '<div class="doc-hit">'
                + '<div class="doc-hit-source">' + helpEscape(s.d.replace(/\.md$/, '').replace(/_/g, ' ')) + '</div>'
                + '<div class="fw-semibold">' + helpMark(s.t, words) + '</div>'
                + '<div class="doc-hit-snippet">' + helpMark(docSnippet(String(s.x || ''), words), words) + '</div>'
                + '<button type="button" class="btn btn-sm btn-outline-info me-2" data-doc-toggle="' + i + '">Abschnitt anzeigen</button>'
                + '<a class="btn btn-sm btn-outline-secondary" href="' + helpEscape(link) + '" target="_blank" rel="noopener">Auf GitHub öffnen</a>'
                + '<div class="doc-hit-text" data-doc-text="' + i + '" hidden>' + helpMark(String(s.x || ''), words) + '</div>'
                + '</div>';
        }).join('');
        docResultNote.textContent = hits.length > DOC_MAX_HITS
            ? hits.length + ' Abschnitte gefunden, die ersten ' + DOC_MAX_HITS + ' werden gezeigt. Weitere Suchwörter grenzen ein.'
            : (hits.length ? '' : 'Kein Abschnitt der Dokumentation enthält alle Suchwörter.');
        docResults.hidden = false;
        return hits.length;
    }

    function loadDocIndex() {
        if (!docIndexLoad) {
            docIndexLoad = fetch(DOC_INDEX_URL, {cache: 'force-cache'})
                .then(r => (r.ok ? r.json() : null))
                .then(data => { docIndex = data; return data; })
                .catch(() => null);
        }
        return docIndexLoad;
    }

    docResultList.addEventListener('click', (e) => {
        const button = e.target.closest('[data-doc-toggle]');
        if (!button) return;
        const text = docResultList.querySelector('[data-doc-text="' + button.getAttribute('data-doc-toggle') + '"]');
        if (!text) return;
        text.hidden = !text.hidden;
        button.textContent = text.hidden ? 'Abschnitt anzeigen' : 'Abschnitt ausblenden';
    });

    // Überschriften der FAQ während der Suche nur mit sichtbarem Eintrag; sonst lägen die Doku-Treffer weit unter leeren Überschriften.
    function showFaqHeadings(words) {
        let heading = null;
        Array.from(faqContainer.children).forEach(el => {
            if (el.tagName === 'H4') {
                heading = el;
                heading.style.display = words.length ? 'none' : '';
            } else if (heading && el.style.display !== 'none') {
                heading.style.display = '';
            }
        });
    }

    searchInput.addEventListener('input', (e) => {
        const term = e.target.value.toLowerCase();
        const words = helpSearchWords(term);
        let hasResults = false;

        items.forEach(item => {
            const content = (item.innerText + ' ' + item.getAttribute('data-tags')).toLowerCase();
            if (words.every(w => content.includes(w))) {
                item.style.display = 'block';
                hasResults = true;
            } else {
                item.style.display = 'none';
            }
        });
        showFaqHeadings(words);

        noResults.style.display = hasResults ? 'none' : 'block';
        clearTimeout(docSearchTimer);
        docSearchTimer = setTimeout(() => {
            loadDocIndex().then(() => {
                const docHits = renderDocResults(searchInput.value);
                if (docHits > 0) noResults.style.display = 'none';
            });
        }, 200);
    });

    // Direkt-Suche via URL Parameter
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.has('q')) {
        searchInput.value = urlParams.get('q');
        searchInput.dispatchEvent(new Event('input'));
    }
</script>

</body>
</html>
