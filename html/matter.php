<?php
$title = "Matter Bridge Integration";
require_once 'helpers.php';
requireWebAuth(false);
$siteName = "Smart Home (Matter)";
$resetNotice = null;
$resetOk = null;

function matterServiceInstalled() {
    if (e3dcIsDockerEnvironment()) {
        $matterDir = '/app/pi/Install/Installer/matter';
        return is_file($matterDir . '/package.json')
            && is_file($matterDir . '/package-lock.json')
            && is_file($matterDir . '/matter_bridge.js');
    }
    exec('/bin/systemctl list-unit-files e3dc-matter-bridge.service --no-legend 2>/dev/null', $out, $code);
    return $code === 0 && !empty($out);
}

function matterServiceActive() {
    if (e3dcIsDockerEnvironment()) {
        // Docker besitzt keinen belastbaren systemd-Dienststatus. Der Worker
        // wird ausschließlich durch PID 1 des Containers verwaltet.
        return null;
    }
    exec('/bin/systemctl is-active e3dc-matter-bridge.service 2>/dev/null', $out, $code);
    return $code === 0 && trim(implode("\n", $out)) === 'active';
}

// Pairing Reset Handle
if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_POST['reset_pairing'])) {
    e3dcRequireCsrfToken(false);
    $reset = e3dcResetMatterPairing();
    $resetOk = !empty($reset['success']);
    if (!$resetOk) {
        $resetNotice = (string)($reset['message'] ?? 'Matter-Kopplung konnte nicht sicher zurückgesetzt werden.');
    } elseif (!empty($reset['restart_queued'])) {
        $resetNotice = "Matter-Reset wurde sicher angefordert. Der Container startet neu und erzeugt danach einen neuen Kopplungscode.";
    } elseif (!empty($reset['service_missing'])) {
        $resetNotice = "Matter-Kopplungsdaten wurden sicher gelöscht. Der Matter-Dienst ist nicht installiert und wurde deshalb nicht gestartet.";
    } elseif (!empty($reset['service_preserved_inactive'])) {
        $resetNotice = "Matter-Kopplungsdaten wurden sicher gelöscht. Der zuvor gestoppte Matter-Dienst bleibt wie gewünscht gestoppt.";
    } else {
        $resetNotice = "Matter-Kopplung wurde zurückgesetzt. Gleich erscheint ein neuer Code; dafür die Seite in einigen Sekunden neu laden.";
    }
    if ($resetOk && !empty($reset['storage_quarantined'])) {
        $resetNotice .= ' Die alten Kopplungsdaten sind gelöscht.';
    }
}

if ($resetNotice === null && e3dcIsDockerEnvironment()) {
    $dockerResetStatus = e3dcMatterResetDockerStatus();
    if (in_array($dockerResetStatus, ['MATTER_RESET_OK_DOCKER', 'MATTER_RESET_OK_DOCKER_QUARANTINED'], true)) {
        $resetOk = true;
        $resetNotice = 'Matter-Kopplungsdaten wurden vor dem Workerstart sicher gelöscht. Die Matter Bridge darf mit einem neuen Kopplungscode starten.';
        if ($dockerResetStatus === 'MATTER_RESET_OK_DOCKER_QUARANTINED') {
            $resetNotice .= ' Die alten Kopplungsdaten sind gelöscht.';
        }
    } elseif (str_starts_with($dockerResetStatus, 'MATTER_RESET_ERROR_DOCKER_')) {
        $resetOk = false;
        $resetNotice = e3dcMatterResetFailureMessage($dockerResetStatus);
    }
}

$matterDocker = e3dcIsDockerEnvironment();
$matterInstalled = matterServiceInstalled();
$matterActive = matterServiceActive();

// Pairing Datei lesen (wird vom matter_bridge.js Knoten geschrieben)
$pairingFile = '/var/www/html/ramdisk/matter_pairing.json';

$pairingNamed = @lstat($pairingFile);
$pairingRaw = e3dcReadRegularFileBound($pairingFile, 16384);
$pairingData = e3dcNormalizeMatterPairingPayload($pairingRaw);
$pairingDiagnostic = (string)($pairingData['diagnostic'] ?? '');
if (!is_array($pairingNamed) && $pairingRaw === null) {
    // Eine noch nicht erzeugte Datei ist beim Dienststart ein normaler Zustand.
    $pairingDiagnostic = '';
}
?>
<!-- matter.php wird nun direkt ins Dashboard eingebettet -->
<style>
    .matter-logo { max-width: 150px; margin-bottom: 20px; }
    .qr-placeholder { background: white; padding: 20px; border-radius: 10px; display: inline-block; }
</style>

    <div class="container mt-4">
        <h2 class="mb-4"><i class="fas fa-home me-2"></i><?= $siteName ?></h2>

        <div class="row">
            <div class="col-md-6 mb-4">
                <div class="card shadow-sm h-100">
                    <div class="card-header bg-primary text-body">
                        <h5 class="mb-0"><i class="fas fa-mobile-screen-button me-2"></i>Apple Home / Google Home Pairing</h5>
                    </div>
                    <div class="card-body text-center p-5">
                        <?php if ($resetNotice): ?>
                            <div class="alert <?= $resetOk ? 'alert-success' : 'alert-warning' ?> mb-4">
                                <i class="fas <?= $resetOk ? 'fa-check-circle' : 'fa-triangle-exclamation' ?> me-2"></i><?= htmlspecialchars($resetNotice) ?>
                            </div>
                        <?php endif; ?>

                        <?php if ($pairingDiagnostic !== ''): ?>
                            <div class="alert alert-secondary mb-4">
                                <i class="fas fa-circle-info me-2"></i>Die lokale Matter-Statusdatei ist derzeit nicht sicher lesbar. Die Seite zeigt deshalb vorsorglich „nicht gekoppelt“ an.
                            </div>
                        <?php endif; ?>

                        <?php if (!$matterInstalled): ?>
                            <div class="alert alert-danger mb-4">
                                <i class="fas fa-plug-circle-xmark me-2"></i>Der Matter-Dienst ist noch nicht installiert. Bitte die Matter-Bridge einmal im Installer oder über die Service-Installation einrichten.
                            </div>
                        <?php elseif (!$matterDocker && !$matterActive): ?>
                            <div class="alert alert-warning mb-4">
                                <i class="fas fa-pause me-2"></i>Der Matter-Dienst ist installiert, läuft aber gerade nicht. Beim Zurücksetzen bleibt dieser gewünschte Stoppzustand erhalten.
                            </div>
                        <?php elseif ($matterDocker): ?>
                            <div class="alert alert-info mb-4">
                                <i class="fas fa-cube me-2"></i>Die Matter Bridge wird in Docker durch den Container verwaltet. Ein systemd-Status aus dem Container wird deshalb bewusst nicht angezeigt.
                            </div>
                        <?php endif; ?>

                        <?php if ($pairingData['isCommissioned']): ?>
                            <div class="text-success mb-4 mt-3">
                                <i class="fas fa-check-circle fa-4x mb-3"></i>
                                <h4>Bridge erfolgreich gekoppelt!</h4>
                                <p class="text-muted">Die Bridge ist bereits in das Matter-Netzwerk eingebunden.</p>
                            </div>
                        <?php else: ?>
                            <div class="text-muted mb-3">
                                Das „E3DC Hauskraftwerk“ in Apple Home, Google Home oder einer anderen Matter-App hinzufügen<?= $pairingData['qr'] ? ': den QR-Code scannen oder den Code eingeben.' : '. Dazu den Code in der App eingeben.' ?>
                            </div>

                            <?php if (!empty($pairingData['manual'])): ?>
                                <?php if ($pairingData['qr']): ?>
                                <div class="mb-2">
                                    <svg id="matterQr" role="img" aria-label="QR-Code für die Matter-Kopplung" viewBox="0 0 29 29" width="232" height="232" shape-rendering="crispEdges" style="max-width:100%;height:auto;border-radius:8px"><rect width="29" height="29" fill="#fff"/><path fill="#000" d="<?php
                                        foreach ($pairingData['qr'] as $qrY => $qrRow) {
                                            for ($qrX = 0; $qrX < 21; $qrX++) {
                                                if ($qrRow[$qrX] === '1') echo 'M' . ($qrX + 4) . ' ' . ($qrY + 4) . 'h1v1h-1z';
                                            }
                                        } ?>"/></svg>
                                </div>
                                <div class="small text-muted mb-3"><i class="fas fa-shield-halved me-1"></i>Der QR-Code entsteht auf diesem Gerät und wird nicht ins Internet übertragen.</div>
                                <?php endif; ?>

                                <div class="mt-2 p-2 bg-body-tertiary rounded">
                                    <div class="small text-muted mb-1 text-uppercase fw-bold"><?= $pairingData['qr'] ? 'Oder manueller Code' : 'Manueller Code' ?></div>
                                    <h4 class="font-monospace tracking-wide m-0"><?= htmlspecialchars((string)$pairingData['manual'], ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') ?></h4>
                                </div>
                            <?php else: ?>
                                <div class="alert alert-warning mt-4">
                                    <i class="fas fa-spinner fa-spin me-2"></i><?= $matterInstalled ? 'Matter Bridge wird gestartet... Bitte in wenigen Sekunden neu laden.' : 'Matter Bridge wartet auf die Dienst-Installation.' ?>
                                </div>
                            <?php endif; ?>
                        <?php endif; ?>

                        <form method="POST" action="index.php?seite=matter" class="mt-4 border-top pt-4" onsubmit="return confirm('Matter Bridge auf den Werkszustand zurücksetzen? E3DC-Control löscht dabei alle vorhandenen Kopplungen, etwa zu Apple Home und Google Home.');">
                            <?= e3dcCsrfInput() ?>
                            <button type="submit" name="reset_pairing" class="btn btn-outline-danger w-100">
                                <i class="fas fa-rotate-left me-2"></i>Auf Kopplung zurücksetzen
                            </button>
                        </form>

                    </div>
                </div>
            </div>

            <div class="col-md-6 mb-4">
                <div class="card shadow-sm h-100">
                    <div class="card-header bg-body-tertiary">
                        <h5 class="mb-0"><i class="fas fa-info-circle me-2"></i>Status & Infrastruktur</h5>
                    </div>
                    <div class="card-body">
                        <ul class="list-group list-group-flush">
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                Bridge Node-JS Daemon
                                <?php if ($matterDocker && $matterInstalled): ?>
                                    <span class="badge bg-info text-dark rounded-pill">Containerverwaltet</span>
                                <?php elseif ($matterActive): ?>
                                    <span class="badge bg-success rounded-pill">Aktiv (Port 5540)</span>
                                <?php elseif ($matterInstalled): ?>
                                    <span class="badge bg-warning text-dark rounded-pill">Installiert, gestoppt</span>
                                <?php else: ?>
                                    <span class="badge bg-danger rounded-pill">Nicht installiert</span>
                                <?php endif; ?>
                            </li>
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                Zertifizierung
                                <span class="badge bg-warning text-dark rounded-pill">Uncertified Node</span>
                            </li>
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                Endpunkte (Geräte)
                                <span class="badge bg-secondary rounded-pill">5 Kontaktsensoren</span>
                            </li>
                        </ul>

                        <div class="alert alert-info mt-4 small">
                            <strong>Betriebsumfang:</strong> Die Bridge meldet fünf Ein/Aus-Signale und liest nur. Sie übermittelt keine Steuerbefehle an Speicher, Wallbox oder andere Anlagenkomponenten.
                        </div>

                        <div class="alert alert-success mt-3 small">
                            <strong>Signale (experimentell):</strong> Jedes Signal erscheint als Kontaktsensor. <strong>Offen</strong> heißt: Signal an. <strong>Geschlossen</strong> heißt: Signal aus.
                            <ul class="mb-2 mt-2">
                                <li><strong>Überschuss vorhanden:</strong> Sonnenstrom ist übrig, nach Haus und Ladeplan des Hausakkus. Gedacht für kleine Verbraucher bis etwa 300 W; größere brauchen den Überschuss selbst auf und schalten dann häufig.</li>
                                <li><strong>Strom günstig:</strong> Der Preis gehört zum günstigsten Viertel der bekannten Stunden oder liegt nahe am Tagestief; bei festen Tarifstufen gilt die günstige Stufe. Beim Festpreis bleibt das Signal aus.</li>
                                <li><strong>Hausakku voll:</strong> Der Hausakku ist fast ganz geladen.</li>
                                <li><strong>Auto lädt:</strong> An der Wallbox wird geladen.</li>
                                <li><strong>Sonne liefert:</strong> Die PV-Anlage erzeugt Strom.</li>
                            </ul>
                            Ein Signal wechselt erst, wenn der neue Zustand fünf Minuten anhält. Fehlen aktuelle Werte, ist es nach einer Minute aus und nicht erreichbar.
                        </div>

                        <div class="alert alert-info mt-3 small">
                            <strong>Beispiel „Lüfter bei Überschuss“:</strong> In der Smart-Home-App zwei Automationen anlegen: Öffnet „Überschuss vorhanden“, Lüfter einschalten. Schließt „Überschuss vorhanden“, Lüfter ausschalten.<br>
                            Für Zahlenwerte wie Leistung oder Ladestand ist Home Assistant über MQTT der richtige Weg.
                        </div>

                        <div class="alert alert-warning mt-3 small">
                            <strong>Schon gekoppelt?</strong> Die Kopplung bleibt nach dem Update bestehen. Statt der drei früheren Steckdosen erscheinen die fünf Sensoren; Automationen mit den alten Steckdosen bitte neu anlegen. Zeigt die App die Sensoren nicht, die App und die Steuerzentrale neu starten.
                        </div>

                        <div class="alert alert-secondary mt-3 small">
                            <strong><i class="fas fa-network-wired me-1"></i> Mehrere Plattformen (Multi-Admin)</strong><br>
                            Die bestehende Kopplung bleibt erhalten, wenn eine weitere Plattform hinzukommt.
                            Die Bridge zuerst mit einer Plattform koppeln, etwa Apple Home.
                            Dort die Bridge-Einstellungen öffnen und „Kopplungsmodus aktivieren“ (Share Device) wählen.
                            Mit dem neuen Code die Bridge auf der zweiten Plattform hinzufügen, etwa in Google Home.
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
