<?php
// klima.php - Klima-Seite: Messung, Toshiba-Status und Automatik je Innengerät

if (session_status() !== PHP_SESSION_ACTIVE) {
    session_start();
}
require_once __DIR__ . '/helpers.php';

if (basename($_SERVER['SCRIPT_NAME'] ?? '') === 'klima.php') {
    requireWebAuth(false);
}

function e3dcClimateEsc($value) {
    return htmlspecialchars((string)$value, ENT_QUOTES, 'UTF-8');
}

function e3dcClimateReadJson($path) {
    if (!is_readable($path)) {
        return [];
    }
    $data = json_decode((string)file_get_contents($path), true);
    return is_array($data) ? $data : [];
}

function e3dcClimateCfg($cfg, $key, $default = '') {
    $value = $cfg[$key] ?? $default;
    if ($value === null || $value === '') {
        return $default;
    }
    return $value;
}

function e3dcClimateFloat($value, $default = null) {
    if ($value === null || $value === '') {
        return $default;
    }
    if (is_string($value)) {
        $value = str_replace(',', '.', $value);
    }
    return is_numeric($value) ? (float)$value : $default;
}

function e3dcClimateFmtW($value) {
    $num = e3dcClimateFloat($value);
    if ($num === null) {
        return '-- W';
    }
    if (abs($num) >= 1000) {
        return number_format($num / 1000, 2, ',', '.') . ' kW';
    }
    return number_format($num, 0, ',', '.') . ' W';
}

function e3dcClimateFmtKwh($value) {
    $num = e3dcClimateFloat($value);
    if ($num === null) {
        return '-- kWh';
    }
    return number_format($num, 2, ',', '.') . ' kWh';
}

function e3dcClimateFmtTemp($value) {
    $num = e3dcClimateFloat($value);
    if ($num === null) {
        return '-- °C';
    }
    return number_format($num, 1, ',', '.') . ' °C';
}

function e3dcClimateBoolText($value) {
    return cfgBool($value, false) ? 'ja' : 'nein';
}

function e3dcClimateStatusBadge($label, $class = 'secondary') {
    // Gedämpfte Farben mit eigener Schriftfarbe: in der hellen und der dunklen Ansicht lesbar.
    $class = e3dcClimateEsc($class);
    return '<span class="badge bg-' . $class . '-subtle text-' . $class . '-emphasis border border-' . $class . '-subtle">' . e3dcClimateEsc($label) . '</span>';
}

/** Erklärungen zu den Angaben der Klima-Seite; Angaben ohne Eintrag erklären sich selbst. */
const E3DC_CLIMATE_HINTS = [
    'Heute' => 'Stromverbrauch der Klimaanlage seit Mitternacht.',
    'Gesamtzähler' => 'Zählerstand des Messgeräts seit seiner Inbetriebnahme oder letzten Rückstellung.',
    'Leistungsfaktor' => 'Anteil der Wirkleistung an der Scheinleistung; 1 ist der Idealwert. Im Leerlauf sind kleine Werte normal.',
    'Leistungsfaktor / Frequenz' => 'Leistungsfaktor: Anteil der Wirkleistung an der Scheinleistung; 1 ist der Idealwert. Im Leerlauf sind kleine Werte normal.',
    'Messalter' => 'So alt ist der angezeigte Messwert. Neu gemessen wird ab Werk alle 15 Sekunden.',
    'Messstatus' => '„gültig“: Leistung und Energie sind frisch gemessen. Ohne gültige Messung zählt die Klimaanlage zum Hausverbrauch.',
    'Dienst' => 'Zeigt, ob der Hintergrunddienst läuft, der diese Angaben holt.',
    'Verbindung' => 'Zeigt, ob der letzte Abruf bei der Toshiba Cloud geklappt hat.',
    'Klimasteuerung' => '„Nur anzeigen“ nennt, was die Automatik tun würde, und schaltet nichts. „Steuern“ schaltet Innengeräte, die auf „Automatik“ stehen. Umstellen im Config-Editor.',
    'Schalten eingeschaltet' => 'Bei „ja“ darf E3DC-Control Befehle an die Innengeräte senden. Dafür muss „Klimasteuerung“ auf „Steuern“ stehen.',
    'Geräteauswahl' => '„automatisch“ verwendet alle Innengeräte des Toshiba-Kontos. Eine eigene Auswahl ist im Config-Editor möglich.',
    'Letzter Lesezugriff' => 'Zeitpunkt, zu dem Temperaturen, Sollwert und Betriebsart zuletzt aus der Toshiba Cloud kamen.',
    'Richtung' => 'Gilt fürs ganze Haus und folgt der mittleren Außentemperatur des Tages: unter 15 °C nur Heizen, über 18 °C nur Kühlen, dazwischen bleibt die letzte Richtung.',
    'Eigener Strom übrig' => 'So viel hat der Akku laut Speicherplan in den nächsten 24 Stunden mindestens übrig, wenn das Haus versorgt ist. Eingeschaltet wird ab 2 kWh, unter 0,5 kWh wird ausgeschaltet.',
    'Haus aus dem Netz, ohne Auto (15 Minuten)' => 'Netzanteil am Verbrauch von Haus, Wärmepumpe und Klimaanlage im Mittel der letzten 15 Minuten. Bis 25 % kann die Automatik einschalten, über 50 % schaltet sie aus.',
    'Stromquelle' => '„Autark“ nutzt nur eigenen Strom. Die andere Auswahl erlaubt im günstigen Tariffenster auch Netzstrom.',
    'Günstiges Fenster' => 'Solange es offen ist, darf die Automatik auch mit Netzstrom laufen.',
];

/** Infozeichen mit Erklärung; antippen, überfahren oder mit der Tastatur anwählen. */
function e3dcClimateHint($text) {
    return $text === '' ? '' : ' <i class="fas fa-info-circle text-info" role="img" tabindex="0" data-bs-toggle="tooltip" aria-label="'
        . e3dcClimateEsc($text) . '" title="' . e3dcClimateEsc($text) . '"></i>';
}

function e3dcClimateInfoRow($label, $value, $muted = false) {
    $valueClass = $muted ? 'text-muted' : 'fw-bold';
    // Zahl und Einheit bleiben in einer Zeile.
    $value = preg_replace('/(\d) (?=[^\d\s]{1,3}$)/u', "$1\u{00A0}", (string)$value) ?? $value;
    return '<div class="d-flex justify-content-between gap-3 small py-1 border-bottom border-secondary border-opacity-10">'
        . '<span class="text-muted">' . e3dcClimateEsc($label) . e3dcClimateHint(E3DC_CLIMATE_HINTS[$label] ?? '') . '</span>'
        . '<span class="' . $valueClass . ' text-end">' . $value . '</span>'
        . '</div>';
}

/** Zeile aus den vorhandenen Angaben; ohne Angabe entfällt sie. */
function e3dcClimateOptionalRow($label, $parts) {
    $parts = array_filter($parts, fn($part) => $part !== null && trim((string)$part) !== '');
    return $parts ? e3dcClimateInfoRow($label, e3dcClimateEsc(implode(' / ', $parts))) : '';
}

function e3dcClimateUnit($value, $unit = '') {
    return is_numeric($value) ? str_replace('.', ',', (string)$value) . ($unit === '' ? '' : ' ' . $unit) : null;
}

/** Dienststatus in Worten; in Docker zählt das Alter der Datei, die der Dienst schreibt. */
function e3dcClimateServiceText($service, $writtenTs) {
    if (file_exists('/.dockerenv')) {
        return is_numeric($writtenTs) && time() - (int)$writtenTs <= 180 ? 'läuft' : 'steht';
    }
    $status = e3dcSystemdServiceStatus($service);
    return ['active' => 'läuft', 'reloading' => 'läuft', 'activating' => 'startet', 'unknown' => 'unbekannt'][$status] ?? 'steht';
}

function e3dcClimateReasonLabel($reason) {
    $map = [
        'power_missing' => 'Leistung unbekannt',
        'energy_missing' => 'Energie unbekannt',
        'missing' => 'Messpunkt nicht erreichbar',
        'stale' => 'Messwert veraltet',
        'day_changed' => 'Neue Tagesenergie abwarten',
        'baseline_write_failed' => 'Energiebasis nicht gespeichert',
        'disabled' => 'Klima-Status nicht aktiviert',
        'mode_off' => 'Klimasteuerung aus',
        'local_adapter_not_available' => 'Lokaler Adapter noch nicht verfügbar',
        'toshiba_cloud_disabled' => 'Toshiba Cloud nicht freigegeben',
        'toshiba_cloud_config_incomplete' => 'Cloud-Zugangsdaten unvollständig',
        'toshiba_cloud_readonly' => 'Toshiba-Status wird gelesen',
        'toshiba_cloud_read_failed' => 'Toshiba Cloud konnte nicht gelesen werden',
        'toshiba_cloud_rate_limited' => 'Toshiba Cloud lehnt Anfragen ab, nächster Versuch nach der Wartezeit',
        'toshiba_adapter_not_implemented' => 'Toshiba-Status noch nicht gelesen',
    ];
    $reason = (string)$reason;
    return $map[$reason] ?? $reason;
}

$confResult = loadE3dcConfig();
$cfg = empty($confResult['error']) ? ($confResult['config'] ?? []) : [];
$climateLoad = e3dcClimateReadJson('/var/www/html/ramdisk/climate_load.json');
$climateLoad = e3dcClimateLoadProjection($climateLoad, $cfg);
$climateControl = e3dcClimateReadJson('/var/www/html/ramdisk/climate_control.json');
$automation = is_array($climateControl['automation'] ?? null) ? $climateControl['automation'] : [];
$automationFresh = is_numeric($climateControl['ts'] ?? null) && time() - (int)$climateControl['ts'] <= 180;
$automationMode = $automationFresh ? (string)($automation['mode'] ?? 'off') : '';
$automationUnits = $automationFresh && is_array($automation['units'] ?? null)
    ? array_values(array_filter($automation['units'], 'is_array')) : [];
$automationModeLabels = ['off' => 'Aus', 'preview' => 'Nur anzeigen', 'control' => 'Steuern'];
$climateChoices = e3dcClimateReadJson('/var/www/html/data/climate_choice.json');
$climateDefaults = ['heat_c' => 21, 'cool_c' => 24, 'quiet_from' => '22:00', 'quiet_to' => '06:00', 'quiet_mode' => 'quiet_eco', 'outdoor' => ''];
$climateSettings = [];
$climateOutdoor = [];
$climateUnknown = [];
// Für das Bedienfenster: Stand des Innengeräts, solange E3DC-Control senden darf.
$climateHand = function ($id, $title) use (&$automationUnits, $automation, $automationMode, $climateControl) {
    foreach ($automationMode === 'control' && !empty($automation['sending']) ? $automationUnits : [] as $unit) {
        if ((string)($unit['id'] ?? '') !== (string)$id) continue;
        $state = [];
        foreach ((array)($climateControl['devices'] ?? []) as $device) {
            if (is_array($device) && (string)($device['ac_id_tail'] ?? '') === (string)$id) {
                $state = (array)($device['state'] ?? []);
                // Eco und hohe Leistung kennen nur diese Modellnummern.
                if (!in_array((string)($device['model_id'] ?? ''), ['2', '3'], true)) $state['merit_a'] = null;
            }
        }
        $data = ['id' => (string)$id, 'name' => (string)($unit['name'] ?? ''), 'running' => $unit['running'] ?? null,
            'room' => $unit['room_c'] ?? null, 'automatic' => ($unit['control'] ?? '') === 'automatic', 'text' => (string)($unit['text'] ?? ''),
            'mode' => $state['mode'] ?? null, 'temp' => $state['target_temp_c'] ?? null, 'fan' => $state['fan'] ?? null,
            'merit' => $state['merit_a'] ?? null, 'until' => $unit['until_ts'] ?? null, 'own' => !empty($unit['own_run']), 'hand' => $unit['hand'] ?? null];
        return '<button type="button" class="btn btn-link p-0 fw-semibold text-start text-break" data-climate-hand="'
            . e3dcClimateEsc(json_encode($data, JSON_UNESCAPED_UNICODE)) . '" aria-haspopup="dialog">' . $title
            . ' <i class="fas fa-sliders small" aria-hidden="true"></i><span class="visually-hidden"> bedienen</span></button>';
    }
    return $title;
};
foreach ($automationUnits as $unit) {
    $stored = $climateChoices['units'][(string)($unit['id'] ?? '')]['settings'] ?? null;
    $values = array_merge($climateDefaults, is_array($stored) ? $stored : []);
    $climateSettings[] = $values;
    $number = (int)$values['outdoor'];
    if ($number > 0) $climateOutdoor[$number] = ($climateOutdoor[$number] ?? 0) + (empty($unit['running']) ? 0 : 1);
    if (!isset($unit['running'])) $climateUnknown[$number] = true;
}
ksort($climateOutdoor);
$automationRestLabels = [
    'e3dc_invalid' => 'keine gültigen Werte vom E3DC', 'plan_missing' => 'Speicherplan fehlt',
    'plan_stale' => 'Speicherplan veraltet', 'plan_incomplete' => 'Speicherplan unvollständig',
    'backup_hold_unknown' => 'Angaben zur Notstrom-Vorhaltung fehlen',
];

$enabled = cfgBool(e3dcClimateCfg($cfg, 'climate_enable', '0'), false);
$controlEnabled = cfgBool(e3dcClimateCfg($cfg, 'climate_control_enable', '0'), false);
$cloudEnabled = cfgBool(e3dcClimateCfg($cfg, 'climate_toshiba_cloud_enable', '0'), false);
$name = (string)($climateLoad['name'] ?? e3dcClimateCfg($cfg, 'climate_name', 'Klimaanlage'));
$isOnline = cfgBool($climateLoad['online'] ?? false, false);
$isActive = cfgBool($climateLoad['active'] ?? false, false);
$hasCredentials = cfgBool($climateControl['credentials_configured'] ?? false, false)
    || ((string)e3dcClimateCfg($cfg, 'climate_toshiba_username', '') !== '' && (string)e3dcClimateCfg($cfg, 'climate_toshiba_password', '') !== '');
$deviceIdsRaw = (string)e3dcClimateCfg($cfg, 'climate_toshiba_device_ids', '');
$deviceIds = [];
foreach (explode(',', $deviceIdsRaw) as $deviceId) {
    $deviceId = trim($deviceId);
    if ($deviceId !== '') {
        $deviceIds[] = $deviceId;
    }
}
if (!empty($climateControl['device_ids']) && is_array($climateControl['device_ids'])) {
    $deviceIds = $climateControl['device_ids'];
}

$serviceStatus = e3dcClimateServiceText('e3dc-climate-live', $climateLoad['ts'] ?? null);
$controlServiceStatus = e3dcClimateServiceText('e3dc-climate-control', $climateControl['ts'] ?? null);
$ageS = e3dcClimateFloat($climateLoad['age_s'] ?? null);
if ($ageS === null && isset($climateLoad['ts'])) {
    $ageS = max(0, time() - (int)$climateLoad['ts']);
}
$loadAgeLabel = $ageS === null ? '' : number_format($ageS, 0, ',', '.') . ' s';
$reason = (string)($climateControl['reason'] ?? ($controlEnabled ? 'toshiba_adapter_not_implemented' : 'disabled'));
$cloudConnected = cfgBool($climateControl['cloud_connected'] ?? false, false);
$cloudDeviceCount = (int)($climateControl['cloud_device_count'] ?? ($climateControl['device_count'] ?? 0));
$configuredDeviceCount = (int)($climateControl['configured_device_count'] ?? 0);
$unmatchedDeviceIds = [];
if (isset($climateControl['unmatched_device_ids']) && is_array($climateControl['unmatched_device_ids'])) {
    $unmatchedDeviceIds = array_values(array_filter(array_map('strval', $climateControl['unmatched_device_ids'])));
}
$cloudLastRead = is_numeric($climateControl['cloud_last_read_ts'] ?? null) ? date('d.m.Y H:i:s', (int)$climateControl['cloud_last_read_ts']) : '';
$cloudDuration = e3dcClimateFloat($climateControl['cloud_duration_s'] ?? null);
$cloudDurationLabel = $cloudDuration === null ? '' : number_format($cloudDuration, 2, ',', '.') . ' s';
$cloudError = (string)($climateControl['cloud_error'] ?? '');
$cloudRateLimited = cfgBool($climateControl['cloud_rate_limited'] ?? false, false);
$cloudHttpStatus = isset($climateControl['cloud_http_status']) ? (int)$climateControl['cloud_http_status'] : 0;
$cloudRetryAt = is_numeric($climateControl['cloud_retry_at_ts'] ?? null) ? date('d.m.Y H:i', (int)$climateControl['cloud_retry_at_ts']) : '';
$cloudRetryInS = isset($climateControl['cloud_retry_in_s']) ? max(0, (int)$climateControl['cloud_retry_in_s']) : 0;
$cloudRetryLabel = $cloudRetryAt !== ''
    ? $cloudRetryAt . ($cloudRetryInS > 0 ? ' (' . (string)ceil($cloudRetryInS / 60) . ' min)' : '')
    : '';
$cloudDevices = [];
if (isset($climateControl['devices']) && is_array($climateControl['devices'])) {
    foreach ($climateControl['devices'] as $device) {
        if (is_array($device)) {
            $cloudDevices[] = $device;
        }
    }
}
?>

<div class="card border-info shadow-sm" id="climate-page">
    <div class="card-header bg-info bg-opacity-10 border-info d-flex flex-wrap justify-content-between align-items-center gap-2">
        <div>
            <h5 class="mb-0 text-info fw-bold"><i class="fas fa-snowflake me-2"></i><?= e3dcClimateEsc($name) ?></h5>
            <div class="small text-muted">Messung, Toshiba-Status und Klimasteuerung (experimentell) &middot; Stand <?= date('H:i:s') ?> Uhr</div>
        </div>
        <div class="d-flex flex-wrap gap-2">
            <?= $enabled ? e3dcClimateStatusBadge('Messung aktiv', $isOnline ? 'success' : 'warning') : e3dcClimateStatusBadge('Messung aus', 'secondary') ?>
            <?= ['preview' => e3dcClimateStatusBadge('Klimasteuerung: nur Anzeige', 'info'), 'control' => e3dcClimateStatusBadge('Klimasteuerung: Steuern', 'success')][$automationMode]
                ?? e3dcClimateStatusBadge('Klimasteuerung aus', 'secondary') ?>
            <?= $cloudEnabled ? e3dcClimateStatusBadge('Cloud freigegeben', 'primary') : e3dcClimateStatusBadge('Cloud aus', 'secondary') ?>
        </div>
    </div>
    <div class="card-body">
        <?php if (!$enabled): ?>
            <div class="alert alert-secondary small mb-3">
                Die Klimaanlage ist noch nicht als eigener Verbraucher aktiviert. Die Seite bleibt vorbereitet; Messwerte erscheinen nach Aktivierung der Klima-Messung in der Konfiguration.
            </div>
        <?php endif; ?>

        <div class="row g-3">
            <div class="col-12 col-lg-6">
                <div class="card bg-body-tertiary border-info border-opacity-50 h-100">
                    <div class="card-body">
                        <h6 class="text-info fw-bold border-bottom border-info border-opacity-25 pb-2 mb-3">
                            <i class="fas fa-gauge-high me-2"></i>Live-Messung
                        </h6>
                        <div class="display-6 fw-bold mb-1"><?= e3dcClimateEsc(e3dcClimateFmtW($climateLoad['power_w'] ?? null)) ?></div>
                        <div class="small mb-3 <?= $isActive ? 'text-success' : 'text-muted' ?>">
                            <?= isset($climateLoad['power_valid']) && !$climateLoad['power_valid'] ? 'unbekannt · Haus inkl. Klima' : ($isActive ? 'Klimaanlage läuft' : 'kein relevanter Klimaverbrauch') ?>
                        </div>
                        <?= e3dcClimateOptionalRow('Heute', [isset($climateLoad['daily_kwh']) ? e3dcClimateFmtKwh($climateLoad['daily_kwh']) : null]) ?>
                        <?= e3dcClimateOptionalRow('Gesamtzähler', [isset($climateLoad['energy_total_kwh']) ? e3dcClimateFmtKwh($climateLoad['energy_total_kwh']) : null]) ?>
                        <?php if (!isset($climateLoad['meters'])): ?>
                        <?= e3dcClimateOptionalRow('Quelle', [$climateLoad['source'] ?? e3dcClimateCfg($cfg, 'climate_meter_type', '')]) ?>
                        <?= e3dcClimateOptionalRow('Zähler-IP', [$climateLoad['ip'] ?? e3dcClimateCfg($cfg, 'climate_meter_ip', '')]) ?>
                        <?= e3dcClimateOptionalRow('Phase / Kanal', [$climateLoad['phase'] ?? e3dcClimateCfg($cfg, 'climate_meter_phase', ''), $climateLoad['meter_channel'] ?? null]) ?>
                        <?= e3dcClimateOptionalRow('Strom / Spannung', [e3dcClimateUnit($climateLoad['current_a'] ?? null, 'A'), e3dcClimateUnit($climateLoad['voltage_v'] ?? null, 'V')]) ?>
                        <?= e3dcClimateOptionalRow('Leistungsfaktor', [e3dcClimateUnit($climateLoad['pf'] ?? null)]) ?>
                        <?= e3dcClimateOptionalRow('Messalter', [$loadAgeLabel]) ?>
                        <?php endif; ?>
                        <?php if (isset($climateLoad['meters'])): ?>
                            <div class="mt-3" id="climate-meter-breakdown">
                                <?php foreach ($climateLoad['meters'] as $meter): ?>
                                    <div class="border-top pt-2 mt-2">
                                        <strong><?= e3dcClimateEsc($meter['name']) ?></strong>
                                        <?= e3dcClimateInfoRow('Leistung', e3dcClimateEsc($meter['power_valid'] ? e3dcClimateFmtW($meter['power_w']) : 'unbekannt')) ?>
                                        <?= e3dcClimateInfoRow('Heute', e3dcClimateEsc($meter['energy_valid'] ? e3dcClimateFmtKwh($meter['daily_kwh']) : 'unbekannt')) ?>
                                        <?= e3dcClimateInfoRow('Gesamtzähler', e3dcClimateEsc($meter['energy_valid'] ? e3dcClimateFmtKwh($meter['energy_total_kwh']) : 'unbekannt')) ?>
                                        <?= e3dcClimateOptionalRow('Quelle / Phase / Kanal', [$meter['source'] ?? null, $meter['phase'] ?? null, $meter['meter_channel'] ?? null]) ?>
                                        <?= e3dcClimateOptionalRow('Zähler-IP', [$meter['ip'] ?? null]) ?>
                                        <?= e3dcClimateOptionalRow('Strom / Spannung', [e3dcClimateUnit($meter['current_a'] ?? null, 'A'), e3dcClimateUnit($meter['voltage_v'] ?? null, 'V')]) ?>
                                        <?= e3dcClimateOptionalRow('Leistungsfaktor / Frequenz', [e3dcClimateUnit($meter['pf'] ?? null), e3dcClimateUnit($meter['freq_hz'] ?? null, 'Hz')]) ?>
                                        <?= e3dcClimateInfoRow('Messalter', e3dcClimateEsc($meter['age_s'] === null ? 'unbekannt' : $meter['age_s'] . ' s')) ?>
                                        <?= e3dcClimateInfoRow('Messstatus', e3dcClimateEsc(e3dcClimateReasonLabel(($meter['reason'] ?? '') ?: (($meter['energy_reason'] ?? '') ?: 'gültig')))) ?>
                                    </div>
                                <?php endforeach; ?>
                            </div>
                        <?php endif; ?>
                        <?= e3dcClimateInfoRow('Dienst', e3dcClimateEsc($serviceStatus)) ?>
                    </div>
                </div>
            </div>

            <div class="col-12 col-lg-6">
                <div class="card bg-body-tertiary border-primary border-opacity-50 h-100">
                    <div class="card-body">
                        <h6 class="text-primary fw-bold border-bottom border-primary border-opacity-25 pb-2 mb-3">
                            <i class="fas fa-cloud me-2"></i>Toshiba Cloud
                        </h6>
                        <?= e3dcClimateInfoRow('Verbindung', ($climateControl['provider'] ?? e3dcClimateCfg($cfg, 'climate_control_provider', 'toshiba_cloud')) === 'local_only' ? 'Lokal vorbereitet' : ($cloudConnected ? 'verbunden' : 'nicht verbunden')) ?>
                        <?= e3dcClimateInfoRow('Status', e3dcClimateEsc(e3dcClimateReasonLabel($reason))) ?>
                        <?= e3dcClimateInfoRow('Klimasteuerung', e3dcClimateEsc($automationModeLabels[$automationMode] ?? 'Aus')) ?>
                        <?= e3dcClimateInfoRow('Schalten eingeschaltet', e3dcClimateEsc(e3dcClimateBoolText($climateControl['commands_allowed'] ?? false))) ?>
                        <?= e3dcClimateInfoRow('Zugangsdaten vorhanden', e3dcClimateEsc($hasCredentials ? 'ja' : 'nein')) ?>
                        <?= e3dcClimateInfoRow('Geräteauswahl', e3dcClimateEsc(empty($deviceIds) ? 'automatisch'
                            : implode(', ', $deviceIds) . ' (' . $configuredDeviceCount . ' von ' . count($deviceIds) . ' erkannt)')) ?>
                        <?= $cloudConnected ? e3dcClimateInfoRow('Geräte gefunden', e3dcClimateEsc((string)$cloudDeviceCount)) : '' ?>
                        <?= e3dcClimateOptionalRow('Letzter Lesezugriff', [$cloudLastRead]) ?>
                        <?= e3dcClimateOptionalRow('Lesedauer', [$cloudDurationLabel]) ?>
                        <?php if ($cloudRateLimited): ?>
                            <?= e3dcClimateInfoRow('HTTP-Status', e3dcClimateEsc($cloudHttpStatus > 0 ? (string)$cloudHttpStatus : '429')) ?>
                            <?= e3dcClimateOptionalRow('Nächster Cloudversuch', [$cloudRetryLabel]) ?>
                        <?php endif; ?>
                        <?= e3dcClimateInfoRow('Dienst', e3dcClimateEsc($controlServiceStatus)) ?>
                        <?php if ($cloudError !== ''): ?>
                            <div class="alert alert-warning small mt-3 mb-0"><?= e3dcClimateEsc($cloudError) ?></div>
                        <?php elseif (!empty($unmatchedDeviceIds)): ?>
                            <div class="alert alert-warning small mt-3 mb-0">
                                Nicht zugeordnet: <?= e3dcClimateEsc(implode(', ', $unmatchedDeviceIds)) ?>. Erlaubt sind Cloud-Namen wie Oben/Unten oder technische ID-Endungen.
                            </div>
                        <?php else: ?>
                            <div class="alert alert-info small mt-3 mb-0">
                                <?= empty($automation['sending'])
                                    ? 'Toshiba wird nur gelesen: Temperaturen, Sollwert und Betriebsart kommen aus der Cloud. Geschaltet wird nichts.'
                                    : 'Temperaturen, Sollwert und Betriebsart kommen aus der Cloud. Befehle gehen nur an Innengeräte auf „Automatik“ und bei Bedienung auf dieser Seite.' ?>
                            </div>
                        <?php endif; ?>
                    </div>
                </div>
            </div>

            <div class="col-12">
                <div class="card bg-body-tertiary border-info border-opacity-50" id="climate-automation" data-csrf="<?= e3dcClimateEsc(e3dcCsrfToken()) ?>">
                    <div class="card-body">
                        <h6 class="text-info fw-bold border-bottom border-info border-opacity-25 pb-2 mb-3">
                            <i class="fas fa-robot me-2"></i>Automatik (experimentell)
                        </h6>
                        <?php if (empty($automation['sending'])): ?>
                        <div class="alert alert-warning small">
                            <?= $automationMode === 'control' ? 'Schalten ist gerade nicht möglich: ' . e3dcClimateEsc(($automation['sending_reason'] ?? '') ?: 'unbekannter Grund') . '.'
                                : 'Das Schalten der Klimaanlage ist aus. Die Anzeige nennt je Innengerät, was die Automatik tun würde; am Gerät ändert sich nichts.' ?>
                        </div>
                        <?php elseif (!empty($automation['register_failed'])): ?>
                        <div class="alert alert-danger small">
                            Die einmalige Registrierung im Toshiba-Konto ist gescheitert; es wird nichts geschaltet. Für einen neuen Versuch „Klimasteuerung“ im Config-Editor auf „Nur anzeigen“ stellen, zwei Minuten warten und wieder „Steuern“ wählen.
                        </div>
                        <?php elseif (empty($automation['registered'])): ?>
                        <div class="alert alert-warning small">
                            <strong>Beim ersten Schaltbefehl registriert sich E3DC-Control als weiteres Gerät im Toshiba-Konto.</strong> Es gibt genau einen Versuch. Der Geräteplatz bleibt belegt, und die Toshiba-App kann eine neue Anmeldung verlangen; danach bitte dort nachsehen. Ohne „Automatik“ an einem Innengerät geschieht nichts.
                        </div>
                        <?php endif; ?>
                        <?php if (!empty($automation['sending']) && (string)($automation['send_error'] ?? '') !== ''): ?>
                        <div class="alert alert-warning small">Letzter Befehl nicht gesendet: <?= e3dcClimateEsc($automation['send_error']) ?>.</div>
                        <?php endif; ?>
                        <?php if (!empty($automation['sending']) && is_numeric($automation['send_lock_until_ts'] ?? null)): ?>
                        <?php $lockUntil = date('d.m.Y H:i', (int)$automation['send_lock_until_ts']) . ' Uhr'; ?>
                        <?php if ($cloudConnected): ?>
                        <div class="alert alert-info small">Toshiba ist verbunden, hat aber zuletzt das Schalten abgelehnt. E3DC-Control wartet mit dem Einschalten bis <?= $lockUntil ?>.</div>
                        <?php else: ?>
                        <div class="alert alert-warning small">Toshiba hat das Schalten abgelehnt. Eingeschaltet wird erst wieder ab <?= $lockUntil ?>; Ausschalten bleibt möglich, sobald der Status wieder gelesen wird.</div>
                        <?php endif; ?>
                        <?php endif; ?>
                        <?php $automationShown = in_array($automationMode, ['preview', 'control'], true); ?>
                        <?php if (!$automationShown): ?>
                            <div class="small text-muted"><?= $controlEnabled && !$automationFresh ? 'Der Klimadienst liefert gerade keine aktuellen Daten.' : 'Die Klimasteuerung ist aus. Im Config-Editor unter „Klimaanlage“ das Feld „Klimasteuerung“ auf „Nur anzeigen“ stellen.' ?></div>
                        <?php else: ?>
                            <?php
                                $gridShare = !empty($automation['grid_share_valid']) ? e3dcClimateFloat($automation['grid_share_pct'] ?? null) : null;
                                $tariffChosen = ($automation['power_source'] ?? '') === 'tariff';
                                $tariffOpen = $tariffChosen && !empty($automation['tariff_usable']) && is_numeric($automation['tariff_open_until_ts'] ?? null);
                            ?>
                            <?php $outdoorMean = e3dcClimateFloat($automation['outdoor_mean_c'] ?? null); ?>
                            <div class="mb-2"><?= e3dcClimateInfoRow('Richtung', e3dcClimateEsc((['heat' => 'Heizen', 'cool' => 'Kühlen'][$automation['direction'] ?? ''] ?? 'noch offen') . ', '
                                . ($outdoorMean === null ? 'Wettervorhersage für heute fehlt' : 'Tagesmittel draußen ' . number_format($outdoorMean, 1, ',', '.') . ' °C'))) ?></div>
                            <div class="row g-2 mb-3">
                                <div class="col-12 col-md-6"><?= e3dcClimateInfoRow('Eigener Strom übrig', e3dcClimateEsc(!empty($automation['rest_valid'])
                                    ? e3dcClimateFmtKwh($automation['rest_kwh'] ?? null)
                                    : 'unbekannt: ' . ($automationRestLabels[$automation['rest_reason'] ?? ''] ?? 'keine Angabe'))) ?></div>
                                <div class="col-12 col-md-6">
                                    <?= e3dcClimateInfoRow('Haus aus dem Netz, ohne Auto (15 Minuten)', e3dcClimateEsc($gridShare === null ? 'noch unbekannt' : number_format(min(100, $gridShare), 0, ',', '.') . ' %')) ?>
                                    <?php if ($gridShare !== null && $gridShare > 100): ?><div class="small text-muted">Zusätzlich lädt der Akku mit Netzstrom.</div><?php endif; ?>
                                    <?php if ($tariffOpen): ?><div class="small text-muted">Im offenen günstigen Fenster zählt dieser Wert nicht.</div><?php endif; ?>
                                </div>
                                <div class="col-12 col-md-6">
                                    <?= e3dcClimateInfoRow('Stromquelle', $tariffChosen ? 'Autark, im günstigen Fenster auch Netz' : 'Autark') ?>
                                    <?php if ($tariffChosen): ?><?= e3dcClimateInfoRow('Günstiges Fenster', e3dcClimateEsc(empty($automation['tariff_usable']) ? 'nicht bekannt, es gilt „Autark“'
                                        : ($tariffOpen ? 'offen bis ' . date('H:i', (int)$automation['tariff_open_until_ts']) . ' Uhr' : 'geschlossen'))) ?><?php endif; ?>
                                    <a class="small" href="index.php?seite=config&amp;focus=climate_power_source">Stromquelle im Config-Editor ändern</a>
                                </div>
                            </div>
                            <?php if (empty($automationUnits)): ?>
                                <div class="small text-muted">Noch kein Innengerät gelesen.</div>
                            <?php endif; ?>
                        <?php endif; ?>
                            <?php foreach ($automationUnits as $index => $unit):
                                $isAutomatic = ($unit['control'] ?? '') === 'automatic';
                                $unitId = e3dcClimateEsc($unit['id'] ?? '');
                                $unitName = e3dcClimateEsc($unit['name'] ?? '');
                                $values = $climateSettings[$index];
                            ?>
                                <div class="border-top border-secondary border-opacity-25 py-2" data-climate-row>
                                    <div class="d-flex justify-content-between gap-2">
                                        <span class="fw-semibold text-break"><?= $climateHand($unit['id'] ?? '', $unitName) ?></span>
                                        <span class="fw-bold text-nowrap"><?= is_numeric($unit['room_c'] ?? null) ? number_format((float)$unit['room_c'], 0, ',', '.') . ' °C' : '' ?></span>
                                    </div>
                                    <?php if ($automationShown): ?>
                                    <div class="btn-group btn-group-sm my-1" role="group" aria-label="Bedienung <?= $unitName ?>">
                                        <button type="button" class="btn <?= $isAutomatic ? 'btn-info' : 'btn-outline-info' ?>" data-climate-unit="<?= $unitId ?>" data-climate-choice="automatic" aria-pressed="<?= $isAutomatic ? 'true' : 'false' ?>" <?= $isAutomatic ? 'disabled' : '' ?>>Automatik</button>
                                        <button type="button" class="btn <?= $isAutomatic ? 'btn-outline-secondary' : 'btn-secondary' ?>" data-climate-unit="<?= $unitId ?>" data-climate-choice="manual" aria-pressed="<?= $isAutomatic ? 'false' : 'true' ?>" <?= $isAutomatic ? '' : 'disabled' ?>>Beobachten</button>
                                    </div><?= e3dcClimateHint('„Automatik“: E3DC-Control schaltet das Innengerät ein und aus. „Beobachten“: E3DC-Control zeigt nur an und schaltet nichts von selbst. Bedienung am Gerät, in der Toshiba-App oder hier mit einem Klick auf den Namen.') ?>

                                    <?php endif; ?>
                                    <div class="small text-break <?= empty($unit['warning']) ? 'text-muted' : 'text-danger fw-semibold' ?>"><?= e3dcClimateEsc($unit['text'] ?? '') ?></div>
                                    <?php if ($automationShown): ?><div class="mt-1" data-climate-message="choice" role="status"></div><?php endif; ?>
                                    <?php if ($automationMode === 'control' && !empty($automation['sending']) && ($unit['running'] ?? !empty($unit['warning']))): ?>
                                    <button type="button" class="btn btn-sm btn-outline-danger mt-1" data-climate-unit="<?= $unitId ?>" data-climate-choice="off">Ausschalten</button>
                                    <?php endif; ?>
                                    <?php if ($automationShown): ?>
                                    <details class="small mt-1">
                                        <summary>Einstellungen</summary>
                                        <form class="row g-2 mt-1 align-items-end" data-climate-settings="<?= $unitId ?>">
                                            <label class="col-6 col-md-2"><span>Heizen bis (°C)<?= e3dcClimateHint('Ziel beim Heizen. Eingeschaltet wird ab 1 °C darunter.') ?></span><input type="number" min="18" max="25" step="1" required name="heat_c" class="form-control form-control-sm" value="<?= e3dcClimateEsc($values['heat_c']) ?>"></label>
                                            <label class="col-6 col-md-2"><span>Kühlen bis (°C)<?= e3dcClimateHint('Ziel beim Kühlen. Eingeschaltet wird ab 1 °C darüber.') ?></span><input type="number" min="18" max="26" step="1" required name="cool_c" class="form-control form-control-sm" value="<?= e3dcClimateEsc($values['cool_c']) ?>"></label>
                                            <label class="col-6 col-md-2"><span>Ruhezeit von<?= e3dcClimateHint('Gilt jeden Tag, auch über Mitternacht. Was in dieser Zeit gilt, steht unter „In der Ruhezeit“.') ?></span><input type="time" required name="quiet_from" class="form-control form-control-sm" value="<?= e3dcClimateEsc($values['quiet_from']) ?>"></label>
                                            <label class="col-6 col-md-2">Ruhezeit bis<input type="time" required name="quiet_to" class="form-control form-control-sm" value="<?= e3dcClimateEsc($values['quiet_to']) ?>"></label>
                                            <?php foreach ([
                                                ['quiet_mode', 'In der Ruhezeit', '„Aus“: keine Automatik. „Leise und Eco“: Betrieb leise und sparsam. „Wie am Tag“: keine Einschränkung.', ['off' => 'Aus', 'quiet_eco' => 'Leise und Eco', 'day' => 'Wie am Tag']],
                                                ['outdoor', 'Außengerät', '', ['' => 'keine Angabe', '1' => '1', '2' => '2', '3' => '3']],
                                            ] as [$field, $label, $hint, $options]): ?>
                                            <label class="col-6 col-md-2"><span><?= $label . e3dcClimateHint($hint) ?></span><select name="<?= $field ?>" class="form-select form-select-sm">
                                                <?php foreach ($options as $key => $text): ?>
                                                <option value="<?= $key ?>" <?= (string)$values[$field] === (string)$key ? 'selected' : '' ?>><?= $text ?></option>
                                                <?php endforeach; ?>
                                            </select></label>
                                            <?php endforeach; ?>
                                            <div class="col-12 text-muted">Außengerät: Die Nummer ist frei gewählt. Gleiche Nummern heißen: Diese Innengeräte hängen am selben Außengerät und heizen und kühlen nicht gleichzeitig. Ohne Angabe gilt das vorsichtshalber für alle.<?= count((array)($climateLoad['meters'] ?? [])) > 1 ? ' Bei zwei Zählern zeigt Nummer 1 die Leistung des ersten, Nummer 2 die des zweiten Zählers.' : '' ?></div>
                                            <div class="col-12 d-flex flex-wrap align-items-center gap-2">
                                                <button type="submit" class="btn btn-sm btn-outline-info">Speichern</button>
                                                <div data-climate-message="settings" role="status"></div>
                                            </div>
                                        </form>
                                    </details>
                                    <?php endif; ?>
                                </div>
                            <?php endforeach; ?>
                            <?php foreach ($climateOutdoor as $number => $running): $meter = $climateLoad['meters'][$number - 1] ?? null; ?>
                                <div class="small text-muted border-top border-secondary border-opacity-25 pt-2 mt-1">Außengerät <?= $number ?>: <?= is_array($meter) && !empty($meter['power_valid']) ? e3dcClimateEsc(e3dcClimateFmtW($meter['power_w'])) . ', ' : '' ?><?= isset($climateUnknown[$number]) ? 'Betrieb der Innengeräte unbekannt' : ($running === 1 ? '1 Innengerät läuft' : $running . ' Innengeräte laufen') ?></div>
                            <?php endforeach; ?>
                        <?php if ($automationShown): ?>
                            <details class="small text-muted mt-2">
                                <summary>So arbeitet die Automatik</summary>
                                <p class="mt-2 mb-1">Die Automatik schaltet ein, wenn der Raum es braucht, der Akku genug Reserve hat und das Haus höchstens ein Viertel seines Stroms aus dem Netz bezieht; über der Hälfte schaltet sie aus. Es zählt das Mittel der letzten 15 Minuten. Das Laden des Autos zählt nicht mit. Jeder Lauf und jede Pause dauert mindestens 60 Minuten. Die mittlere Außentemperatur des Tages aus der Wettervorhersage bestimmt die Richtung fürs ganze Haus: unter 15 °C nur Heizen, über 18 °C nur Kühlen, dazwischen bleibt die letzte Richtung. „Heizen bis“ und „Kühlen bis“ sind unabhängig voneinander. Die Ruhezeit begrenzt, wann und wie sie läuft; sie garantiert keine Wärme zu einer Uhrzeit.</p>
                                <p class="mb-1">Temperatur und Betriebsart lassen sich am Gerät oder in der Toshiba-App ändern; das gilt bis zum nächsten Einschalten durch die Automatik. Nach jedem Ausschalten von Hand steht das Innengerät auf „Beobachten“, bis hier wieder „Automatik“ gewählt wird.</p>
                                <p class="mb-1">Ein von Hand eingeschaltetes Gerät läuft, bis die Automatik selbst einschalten würde; dann gelten ihre Einstellungen. Mit einer Laufzeit im Bedienfenster schaltet E3DC-Control es spätestens dann aus, und die Automatik bleibt gewählt. Es läuft auch im Notstrombetrieb weiter und verbraucht Akku; bei Bedarf am Gerät ausschalten. Der Klick auf „Automatik“ übernimmt ein laufendes Gerät sofort und stellt es auf die aktuelle Richtung, nach der Mindestlaufzeit auch das Ausschalten.</p>
                                <p class="mb-0">Zeitpläne in der Toshiba-App ausschalten: Sie wirken wie eine Bedienung von Hand.</p>
                            </details>
                        <?php endif; ?>
                    </div>
                </div>
            </div>

            <?php if (!empty($cloudDevices)):
                $stateWords = ['ON' => 'Ein', 'OFF' => 'Aus', 'AUTO' => 'Automatik', 'COOL' => 'Kühlen', 'HEAT' => 'Heizen', 'DRY' => 'Entfeuchten', 'FAN' => 'Lüften',
                    'QUIET' => 'Leise', 'LOW' => 'Niedrig', 'MEDIUM_LOW' => 'Mittel-niedrig', 'MEDIUM' => 'Mittel', 'MEDIUM_HIGH' => 'Mittel-hoch', 'HIGH' => 'Hoch']; ?>
                <div class="col-12">
                    <div class="card bg-body-tertiary border-info border-opacity-50">
                        <div class="card-body">
                            <h6 class="text-info fw-bold border-bottom border-info border-opacity-25 pb-2 mb-3">
                                <i class="fas fa-snowflake me-2"></i>Toshiba-Geräte
                            </h6>
                            <div class="table-responsive">
                                <table class="table table-sm table-hover align-middle mb-0">
                                    <thead>
                                        <tr>
                                            <th>Gerät</th>
                                            <th>Auswahl</th>
                                            <th>Status</th>
                                            <th>Modus</th>
                                            <th>Soll</th>
                                            <th>Innen</th>
                                            <th>Außen</th>
                                            <th>Lüfter</th>
                                            <th class="text-end">Cloud-ID</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        <?php foreach ($cloudDevices as $device): ?>
                                            <?php
                                                $state = isset($device['state']) && is_array($device['state']) ? $device['state'] : [];
                                                $deviceName = (string)($device['name'] ?? '');
                                                if ($deviceName === '') {
                                                    $deviceName = 'Toshiba ' . (string)($device['ac_id_tail'] ?? '');
                                                }
                                                $idTail = (string)($device['ac_id_tail'] ?? '');
                                                $uniqueTail = (string)($device['unique_id_tail'] ?? '');
                                                $idLabel = trim($idTail . ($uniqueTail !== '' ? ' / ' . $uniqueTail : ''));
                                                $configSelector = (string)($device['config_selector'] ?? '');
                                                if ($configSelector === '') {
                                                    $configSelector = empty($deviceIds) ? 'automatisch' : 'nicht gewählt';
                                                }
                                            ?>
                                            <tr>
                                                <td class="fw-semibold"><?= $climateHand($idTail, e3dcClimateEsc($deviceName)) ?></td>
                                                <td><?= e3dcClimateEsc($configSelector) ?></td>
                                                <td><?= e3dcClimateEsc($stateWords[$state['status'] ?? ''] ?? '--') ?></td>
                                                <td><?= e3dcClimateEsc($stateWords[$state['mode'] ?? ''] ?? '--') ?></td>
                                                <td><?= e3dcClimateEsc(e3dcClimateFmtTemp($state['target_temp_c'] ?? null)) ?></td>
                                                <td><?= e3dcClimateEsc(e3dcClimateFmtTemp($state['indoor_temp_c'] ?? null)) ?></td>
                                                <td><?= is_numeric($state['outdoor_temp_c'] ?? null) ? e3dcClimateEsc(e3dcClimateFmtTemp($state['outdoor_temp_c'])) : 'nicht gemeldet' ?></td>
                                                <td><?= e3dcClimateEsc($stateWords[$state['fan'] ?? ''] ?? '--') ?></td>
                                                <td class="text-end text-muted small"><?= e3dcClimateEsc($idLabel !== '' ? $idLabel : '--') ?></td>
                                            </tr>
                                        <?php endforeach; ?>
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                </div>
            <?php endif; ?>
        </div>

        <div class="d-flex flex-wrap gap-2 mt-3">
            <a class="btn btn-outline-info btn-sm" href="index.php?view=climate">
                <i class="fas fa-chart-line me-1"></i>Verbrauchsverlauf
            </a>
            <a class="btn btn-outline-secondary btn-sm" href="index.php?seite=config#conf_climate_toshiba_username">
                <i class="fas fa-gear me-1"></i>Toshiba Cloud Zugangsdaten
            </a>
        </div>
    </div>
</div>
<div class="modal fade" id="climate-hand" tabindex="-1" aria-labelledby="climate-hand-name" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered modal-dialog-scrollable" style="max-width:420px">
        <div class="modal-content">
            <div class="modal-header align-items-start">
                <div><h5 class="modal-title" id="climate-hand-name"></h5><div class="small text-muted" data-hand-info></div></div>
                <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Schließen"></button>
            </div>
            <div class="modal-body">
                <div class="text-center mb-2">
                    <button type="button" class="btn rounded-circle" style="width:4rem;height:4rem" data-hand-power><i class="fas fa-power-off fa-lg" aria-hidden="true"></i><span class="visually-hidden"></span></button>
                    <div class="small text-muted mt-1" data-hand-caption aria-hidden="true"></div>
                </div>
                <div class="d-flex justify-content-between align-items-center mb-3">
                    <button type="button" class="btn btn-outline-secondary rounded-circle" style="width:3rem;height:3rem" data-hand-step="-1" aria-label="1 Grad kälter"><i class="fas fa-minus" aria-hidden="true"></i></button>
                    <div class="display-4" data-hand-temp></div>
                    <button type="button" class="btn btn-outline-secondary rounded-circle" style="width:3rem;height:3rem" data-hand-step="1" aria-label="1 Grad wärmer"><i class="fas fa-plus" aria-hidden="true"></i></button>
                </div>
                <div class="btn-group w-100 mb-3" role="group" aria-label="Betriebsart">
                    <button type="button" class="btn btn-outline-info" data-hand-mode="HEAT"><i class="fas fa-sun me-1" aria-hidden="true"></i>Heizen</button>
                    <button type="button" class="btn btn-outline-info" data-hand-mode="COOL"><i class="fas fa-snowflake me-1" aria-hidden="true"></i>Kühlen</button>
                </div>
                <div class="row g-2 align-items-center small mb-3">
                    <label class="col-5" for="climate-hand-fan">Lüfter</label>
                    <div class="col-7"><select id="climate-hand-fan" class="form-select form-select-sm" data-hand-field="fan"><option value="AUTO">Automatisch</option><option value="QUIET">Leise</option><option value="LOW">Niedrig</option><option value="MEDIUM_LOW">Mittel-niedrig</option><option value="MEDIUM">Mittel</option><option value="MEDIUM_HIGH">Mittel-hoch</option><option value="HIGH">Hoch</option></select></div>
                    <label class="col-5" for="climate-hand-merit" data-hand-merit>Zusatz</label>
                    <div class="col-7" data-hand-merit><select id="climate-hand-merit" class="form-select form-select-sm" data-hand-field="merit_a"><option value="OFF">Keiner</option><option value="ECO">Eco</option><option value="HIGH_POWER">Hohe Leistung</option></select></div>
                    <label class="col-5" for="climate-hand-hours" data-hand-hours>Läuft</label>
                    <div class="col-7" data-hand-hours><select id="climate-hand-hours" class="form-select form-select-sm" data-hand-field="hours"><option value="" hidden></option><option value="0">Bis zum Ausschalten</option><option value="1">1 Stunde</option><option value="2">2 Stunden</option><option value="4">4 Stunden</option><option value="8">8 Stunden</option></select></div>
                </div>
                <div class="small" data-hand-message aria-live="polite" style="min-height:2.5rem"></div>
            </div>
        </div>
    </div>
</div>
<script>
(function () {
    const page = document.getElementById('climate-page');
    const failed = 'Die Auswahl konnte nicht gespeichert werden.';
    // Die Seite tauscht ihren Inhalt regelmäßig aus, deshalb hängen alle Ereignisse am bleibenden Rahmen.
    // Kürzer als der Messtakt (Vorgabe 15 s): Bei gleichem Takt bliebe das Messalter scheinbar stehen.
    const REFRESH_MS = 5000;
    let saving = 0, quietUntil = 0, hintUntil = 0, loading = false;
    const choiceButtons = () => Array.from(page.querySelectorAll('[data-climate-choice]'));
    // Rückmeldung am betroffenen Innengerät; ältere Meldungen verschwinden.
    function show(slot, ok, text) {
        slot.textContent = (ok ? '✓ ' : 'Fehler: ') + text;
        slot.className = 'alert alert-' + (ok ? 'success' : 'danger') + ' small py-1 px-2 mb-0' + (slot.dataset.climateMessage === 'choice' ? ' mt-1' : '');
    }
    function save(fields, slot, done) {
        page.querySelectorAll('[data-climate-message]').forEach(item => { item.textContent = ''; item.className = ''; });
        fields.set('csrf_token', page.querySelector('#climate-automation').dataset.csrf);
        saving++;
        const finish = function (ok, text) {
            saving--;
            // Rückmeldung lesbar lassen; der Klimadienst übernimmt eine neue Wahl erst nach ein bis zwei Minuten.
            quietUntil = Date.now() + (ok ? 150000 : 15000);
            show(slot, ok, text);
            done(ok);
        };
        fetch('climate_switch.php', {
            method: 'POST', credentials: 'same-origin', cache: 'no-store',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }, body: fields
        }).then(response => response.json()).then(
            data => finish(!!data.ok, data.msg || data.message || failed),
            () => finish(false, failed));
    }
    page.addEventListener('click', function (event) {
        const button = event.target.closest('[data-climate-choice]');
        if (!button || button.disabled) return;
        const buttons = choiceButtons(), before = buttons.map(item => item.disabled);
        const unit = button.dataset.climateUnit, choice = button.dataset.climateChoice;
        buttons.forEach(item => { item.disabled = true; });
        const slot = button.closest('[data-climate-row]').querySelector('[data-climate-message="choice"]');
        save(new URLSearchParams({ unit: unit, choice: choice }), slot, function (ok) {
            buttons.forEach((item, index) => { item.disabled = before[index]; });
            if (!ok) return;
            // Die gespeicherte Wahl anzeigen; umwählen bleibt möglich, die anderen Innengeräte sind unberührt.
            buttons.filter(item => item.dataset.climateUnit === unit).forEach(function (item) {
                const own = item.dataset.climateChoice, chosen = own === (choice === 'off' ? 'manual' : choice);
                if (own === 'off') { item.disabled = choice === 'off'; return; }
                const colour = own === 'automatic' ? 'info' : 'secondary';
                item.disabled = chosen;
                item.classList.toggle('btn-' + colour, chosen);
                item.classList.toggle('btn-outline-' + colour, !chosen);
                item.setAttribute('aria-pressed', chosen ? 'true' : 'false');
            });
        });
    });
    page.addEventListener('input', function (event) {
        const form = event.target.closest('[data-climate-settings]');
        if (form) form.dataset.changed = '1';
    });
    page.addEventListener('submit', function (event) {
        const form = event.target.closest('[data-climate-settings]');
        if (!form) return;
        event.preventDefault();
        const submit = form.querySelector('[type="submit"]'), fields = new URLSearchParams(new FormData(form));
        fields.set('unit', form.dataset.climateSettings);
        fields.set('choice', 'settings');
        submit.disabled = true;
        delete form.dataset.changed;
        save(fields, form.querySelector('[data-climate-message]'), function (ok) {
            submit.disabled = false;
            if (!ok) form.dataset.changed = '1';
        });
    });
    // Bedienfenster: Bei laufendem Gerät gehen Änderungen kurz nach der letzten Eingabe zusammen hinaus, bei
    // ausgeschaltetem erst mit „Einschalten“. Das Fenster liegt außerhalb des Bereichs, den die Seite austauscht.
    const HAND_WAIT_MS = 3000;
    const hand = { box: document.getElementById('climate-hand'), data: null, want: {}, draft: {}, timer: 0, sentTs: 0, busy: false, note: '', offAt: 0 };
    const inHand = name => hand.box.querySelector('[data-hand-' + name + ']');
    const handOn = () => hand.want.running ?? hand.data.running;
    const handValue = (key, own) => hand.want[key] ?? own;
    function handText() {
        if (hand.note) return hand.note;
        if (Object.keys(hand.draft).length && handOn()) return 'Wird gleich gesendet …';
        const state = hand.data.hand;
        if (hand.sentTs && (!state || state.ts < hand.sentTs || state.state === 'waiting')) return 'Wird gesendet …';
        if (!state) return hand.data.text;
        return { waiting: 'Wird gesendet …', sent: 'Gesendet, wartet auf die Bestätigung von Toshiba (meist ein bis zwei Minuten)',
            confirmed: hand.sentTs ? 'Vom Gerät bestätigt. ' + hand.data.text : hand.data.text, failed: 'Nicht gesendet: ' + state.text,
            unconfirmed: 'Toshiba hat die Änderung nicht bestätigt. Bitte am Gerät nachsehen.' }[state.state] || hand.data.text;
    }
    function drawHand() {
        const data = hand.data, on = handOn(), until = on === false ? null : data.until, mode = handValue('mode', data.mode), clock = ts => new Date(ts * 1000).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
        document.getElementById('climate-hand-name').textContent = data.name;
        inHand('info').textContent = [on === null ? 'Zurzeit nicht verbunden' : on ? 'Ein' : 'Aus', data.room === null ? '' : 'Raum ' + data.room + ' °C',
            data.automatic ? 'Automatik' : 'Beobachten', on && data.until && data.until * 1000 > Date.now() ? 'schaltet um ' + clock(data.until) + ' aus' : ''].filter(Boolean).join(' · ');
        inHand('temp').textContent = handValue('target_temp_c', data.temp) === null ? '-- °C' : handValue('target_temp_c', data.temp) + ' °C';
        hand.box.querySelectorAll('[data-hand-mode]').forEach(function (item) {
            const chosen = item.dataset.handMode === mode;
            item.classList.toggle('active', chosen);
            item.setAttribute('aria-pressed', chosen ? 'true' : 'false');
        });
        hand.box.querySelectorAll('[data-hand-merit]').forEach(item => { item.hidden = data.merit === null; });
        hand.box.querySelectorAll('[data-hand-hours]').forEach(item => { item.hidden = data.automatic && data.own; });
        document.getElementById('climate-hand-fan').value = handValue('fan', data.fan);
        document.getElementById('climate-hand-merit').value = handValue('merit_a', data.merit);
        document.querySelector('#climate-hand-hours option').textContent = until ? 'Bis ' + clock(until) + ' Uhr' : '';
        document.querySelector('#climate-hand-hours option[value="0"]').textContent = data.automatic ? 'Bis zur Automatik' : 'Bis zum Ausschalten';
        document.getElementById('climate-hand-hours').value = handValue('hours', until ? '' : '0');
        hand.box.querySelectorAll('[data-hand-step], [data-hand-mode], select').forEach(item => { item.disabled = on === null; });
        const power = inHand('power');
        power.className = 'btn rounded-circle ' + (on ? 'btn-info' : 'btn-outline-secondary');
        inHand('caption').textContent = power.querySelector('span').textContent = on ? 'Ausschalten' : 'Einschalten';
        power.disabled = hand.busy || on === null;
        inHand('message').textContent = handText();
    }
    function postHand(fields) {
        const unit = hand.data.id;
        clearTimeout(hand.timer);
        hand.draft = {};
        hand.busy = true;
        hand.note = 'Wird gesendet …';
        saving++;
        const finish = function (answer) {
            saving--;
            if (!hand.data || hand.data.id !== unit) return;
            hand.busy = false;
            hand.note = answer.ok ? (fields.choice === 'off' ? answer.msg : '') : 'Fehler: ' + (answer.msg || answer.message || failed);
            if (!answer.ok) hand.want = {};
            else if (answer.hand_ts) hand.sentTs = answer.hand_ts;
            drawHand();
            if (Object.keys(hand.draft).length) planHand();
        };
        fetch('climate_switch.php', {
            method: 'POST', credentials: 'same-origin', cache: 'no-store', keepalive: true, headers: { 'X-Requested-With': 'XMLHttpRequest' },
            body: new URLSearchParams({ ...fields, unit: unit, csrf_token: page.querySelector('#climate-automation').dataset.csrf })
        }).then(response => response.json()).then(finish, () => finish({ ok: false }));
        drawHand();
    }
    function sendDraft() {
        clearTimeout(hand.timer);
        if (hand.data && Object.keys(hand.draft).length && handOn() && !hand.busy) postHand({ choice: 'hand', ...hand.draft });
    }
    function planHand() {
        clearTimeout(hand.timer);
        hand.timer = setTimeout(sendDraft, HAND_WAIT_MS);
    }
    function changeHand(key, value) {
        hand.want[key] = value;
        hand.draft[key] = value;
        hand.note = '';
        if (handOn()) planHand();
        drawHand();
    }
    function readHand(button) {
        const data = JSON.parse(button.dataset.climateHand), state = data.hand;
        hand.data = data;
        // Eigene Eingaben bleiben stehen, bis das Gerät sie meldet oder der Versuch beendet ist.
        const open = Object.keys(hand.draft).length || hand.busy || (hand.sentTs && (!state || state.ts < hand.sentTs || ['waiting', 'sent'].includes(state.state)));
        if (hand.want.running === false) {
            // Bis zur Rückmeldung gilt „Aus“; nach fünf Minuten zählt wieder, was das Gerät meldet.
            if (data.running === false || Date.now() - hand.offAt > 300000) { hand.want = { ...hand.draft }; hand.note = ''; }
        } else if (!open) hand.want = {};
        drawHand();
    }
    page.addEventListener('click', function (event) {
        const button = event.target.closest('[data-climate-hand]');
        if (!button || typeof bootstrap === 'undefined') return;
        const { id, hand: last } = JSON.parse(button.dataset.climateHand);
        // Kurz nach dem Schließen kennt die Seite eine gesendete Eingabe noch nicht; bei demselben Gerät bleibt sie deshalb stehen.
        const same = hand.data?.id === id && Object.keys(hand.want).length && (hand.busy || !Object.keys(hand.draft).length);
        if (!same) Object.assign(hand, { want: {}, draft: {}, sentTs: 0, busy: false, note: '' });
        if (!same && last && ['waiting', 'sent'].includes(last.state)) {
            // Eine noch unbestätigte Eingabe steht auch nach erneutem Öffnen da.
            const { status, ...values } = last.command;
            Object.assign(hand, { want: status ? { ...values, running: true } : values, sentTs: last.ts });
        }
        quietUntil = 0;  // Der Stand im Fenster folgt wieder dem Gerät.
        readHand(button);
        bootstrap.Modal.getOrCreateInstance(hand.box).show();
    });
    hand.box.addEventListener('click', function (event) {
        const button = event.target.closest('button');
        if (!button || !hand.data) return;
        if (button.dataset.handStep) {
            const now = Number(handValue('target_temp_c', hand.data.temp) ?? 21);
            changeHand('target_temp_c', Math.min(26, Math.max(18, now + Number(button.dataset.handStep))));
        } else if (button.dataset.handMode) {
            changeHand('mode', button.dataset.handMode);
        } else if ('handPower' in button.dataset) {
            if (handOn()) {
                Object.assign(hand, { want: { running: false }, sentTs: 0 });
                hand.offAt = Date.now();
                postHand({ choice: 'off' });
                return;
            }
            const mode = handValue('mode', hand.data.mode), temp = Math.min(26, Math.max(18, Number(handValue('target_temp_c', hand.data.temp) ?? 21)));
            if (!['HEAT', 'COOL'].includes(mode)) { hand.note = 'Bitte zuerst Heizen oder Kühlen wählen.'; drawHand(); return; }
            const fields = { ...hand.draft, choice: 'hand', start: '1', mode: mode, target_temp_c: temp };
            Object.assign(hand.want, { running: true, mode: mode, target_temp_c: temp });
            postHand(fields);
        }
    });
    hand.box.addEventListener('change', function (event) {
        if (event.target.dataset.handField && hand.data) changeHand(event.target.dataset.handField, event.target.value);
    });
    hand.box.addEventListener('hide.bs.modal', sendDraft);
    // Am Handy schließt niemand das Fenster: Beim Wegwischen der Seite geht eine offene Eingabe sofort hinaus.
    document.addEventListener('visibilitychange', () => { if (document.hidden) sendDraft(); });
    // Aufgeklappte Bereiche bleiben offen; solange Eingaben ungespeichert sind, wird nicht aufgefrischt.
    const detailKey = item => item.querySelector('[data-climate-settings]')?.dataset.climateSettings || item.querySelector('summary')?.textContent.trim();
    // Eine offene Erklärung bleibt 20 Sekunden stehen, danach haben neue Werte Vorrang.
    page.addEventListener('shown.bs.tooltip', () => { hintUntil = Date.now() + 20000; });
    page.addEventListener('hidden.bs.tooltip', () => { hintUntil = 0; });
    document.addEventListener('DOMContentLoaded', () => {
        if (typeof bootstrap !== 'undefined') new bootstrap.Tooltip(page, { selector: '[data-bs-toggle="tooltip"]', container: 'body' });
    });
    const blocked = () => document.hidden || saving > 0 || Date.now() < quietUntil || Date.now() < hintUntil
        || !!page.querySelector('[data-climate-settings][data-changed]') || !!document.activeElement?.closest('[data-climate-settings]');
    function refresh() {
        if (loading || blocked()) return;
        loading = true;
        fetch('klima.php', { credentials: 'same-origin', cache: 'no-store', headers: { 'X-Requested-With': 'XMLHttpRequest' } })
            .then(response => response.ok ? response.text() : '')
            .then(function (html) {
                const fresh = new DOMParser().parseFromString(html, 'text/html').getElementById('climate-page');
                if (!fresh || blocked()) return;
                const open = Array.from(page.querySelectorAll('details[open]')).map(detailKey);
                fresh.querySelectorAll('details').forEach(item => { item.open = open.includes(detailKey(item)); });
                page.querySelectorAll('[data-bs-toggle="tooltip"][aria-describedby]').forEach(item => bootstrap.Tooltip.getInstance(item)?.dispose());
                page.replaceChildren(...fresh.childNodes);
                if (hand.data) {
                    const own = Array.from(page.querySelectorAll('[data-climate-hand]')).find(item => JSON.parse(item.dataset.climateHand).id === hand.data.id);
                    if (own) readHand(own);
                }
            })
            .catch(() => {})   // Ohne Antwort bleibt der alte Inhalt mit seiner Uhrzeit stehen.
            .finally(() => { loading = false; });
    }
    setInterval(refresh, REFRESH_MS);
    document.addEventListener('visibilitychange', refresh);
}());
</script>
