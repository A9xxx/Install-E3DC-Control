<?php
require_once __DIR__ . '/heatpump_season.php';
// waermepumpe.php - Optimierte Anzeige mit Wärmequelle und Soll-Werten

if (!isset($base_path) || !isset($paths)) {
    require_once 'helpers.php';
    $paths = getInstallPaths();
    $base_path = rtrim($paths['install_path'], '/') . '/';
}
requireWebAuth(false);
if (($_SERVER['REQUEST_METHOD'] ?? '') === 'POST') {
    e3dcRequireCsrfToken(false);
}

// Versuche zuerst, die Ramdisk-Datei zu lesen (viel schneller!)
// ... Pfade laden wie gehabt ...

// Config laden für Editor und Typen
$conf = [];
$res = loadE3dcConfig($base_path);
if (empty($res['error'])) $conf = $res['config'];

// Defaults
$conf['luxtronik'] = $conf['luxtronik'] ?? 0;
$conf['auto_mode'] = $conf['auto_mode'] ?? 1;
$conf['wp_type'] = $conf['wp_type'] ?? -1;

$wpType = (int)$conf['wp_type'];
if (e3dcHeatpumpDisplayOnly($wpType) && ($seite ?? 'waermepumpe') !== 'heizstab') {
    if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'GET' && ($_SERVER['REQUEST_METHOD'] ?? '') !== 'HEAD') {
        http_response_code(403);
        echo e3dcHeatpumpDisplayTitle($wpType) . ': nur Anzeige.';
        return;
    }
    echo e3dcRenderMqttHeatpump(e3dcHeatpumpDisplayContract($conf));
    return;
}
// Wärmequelle aus der Konfiguration (Luft, Sole, Grundwasser, Direktverdampfung, unbekannt);
// der Herstellertyp sagt nichts über die Quelle.
$wpSourceType = e3dcNormalizeHeatSourceType($conf['wp_source_type'] ?? 'auto');
$pageContext = $seite ?? 'waermepumpe';
// Seitenkontext (Wärmepumpe, Heizstab, nur Laden) und Angebot der neuen Ansicht: eine Quelle in helpers.php
$wpPageCtx = e3dcWpPageContext($conf, $pageContext);
$hasNativeHeatpump = $wpPageCtx['has_native'];
$hasHeaterConfig = $wpPageCtx['has_heater'];
$isChargingOnly = $wpPageCtx['charging_only'];
$isHeaterPage = $wpPageCtx['heater_page'];
// Zahnrad: führt in den passenden Bereich der Konfiguration (Verbraucher › Wärmepumpe bzw. Heizstab).
$wpConfigUrl = getContextPageUrl('config') . '#' . ($isHeaterPage ? ($wpType === 2 ? 'kap-wp-anbindung' : 'seite-heizstab') : 'seite-waermepumpe');

$ramdiskFile = '/var/www/html/ramdisk/luxtronik.json';
$stiebelRamdiskFile = '/var/www/html/ramdisk/stiebel_isg.json';
$dimplexRamdiskFile = '/var/www/html/ramdisk/dimplex_wpm.json';
$liveJsonFile = '/var/www/html/ramdisk/waermepumpe.json';
$json = null;
$stiebelLiveStatus = 'not_applicable';
$stiebelLiveAgeS = null;
$stiebelLiveSource = '';
$stiebelLiveError = '';

// Konfigurations-Pfad (im Installationsverzeichnis)
$isDocker = file_exists('/.dockerenv');
$installRoot = !empty($paths['valid']) ? rtrim($paths['install_path'], '/') : '';
$luxInstallDir = $installRoot !== '' ? $installRoot . '/Installer/luxtronik/' : '';
$configFile = '/var/www/html/data/e3dc_v4.json'; // V4 JSON - Single Source of Truth
$serviceName = ($wpType === 4) ? 'e3dc-stiebel-live' : (($wpType === 5) ? 'e3dc-dimplex-live' : 'energy_manager'); // Name des Systemd-Services
$serviceProcessPattern = ($wpType === 4) ? 'stiebel_live.py' : (($wpType === 5) ? 'dimplex_live.py' : 'energy_manager.py');

// Dienst-Status prüfen
if ($isDocker) {
    $pid = trim(shell_exec("pgrep -f " . escapeshellarg($serviceProcessPattern)));
    $isServiceRunning = !empty($pid);
    $serviceStatus = $isServiceRunning ? 'active' : 'inactive';
} else {
    $serviceStatus = e3dcSystemdServiceStatus($serviceName);
    $isServiceRunning = ($serviceStatus === 'active');
    if (!$isServiceRunning) {
        $pid = trim(shell_exec("pgrep -f " . escapeshellarg($serviceProcessPattern) . " 2>/dev/null"));
        if ($pid !== '') {
            $isServiceRunning = true;
            $serviceStatus = 'active';
        }
    }
}

if ($wpType == 4) {
    $stiebelSelection = e3dcSelectFreshManufacturerPayload(
        [$stiebelRamdiskFile, $liveJsonFile],
        'Stiebel',
        150
    );
    $stiebelLiveStatus = (string)$stiebelSelection['status'];
    $stiebelLiveAgeS = $stiebelSelection['age_s'];
    $stiebelLiveSource = (string)$stiebelSelection['source'];
    $stiebelLiveError = (string)$stiebelSelection['error'];
    if ($stiebelLiveStatus === 'live') {
        $json = $stiebelSelection['payload'];
    } else {
        $json = [
            'success' => false,
            'error' => $stiebelLiveError,
            'data' => [],
            'status' => [],
            'source' => 'stiebel_live_guard',
            'live_status' => $stiebelLiveStatus,
            'live_age_s' => $stiebelLiveAgeS,
        ];
    }
} elseif ($wpType == 1 && file_exists($liveJsonFile)) {
    $json = json_decode(file_get_contents($liveJsonFile), true);
    // Hole Status-Felder aus dem Energy-Manager-Ramdisk für IDM
    if (file_exists($ramdiskFile)) {
        $emJson = json_decode(file_get_contents($ramdiskFile), true);
        foreach (['idm_surplus_kw','mb_state','boost_active','pv_pause_active',
                  'price_boost_active','si_state','auto_mode',
                  'idm_ext_ww','idm_ext_hz','idm_ext_khl',
                  'idm_cooling_active','idm_external_cooling_request',
                  'idm_internal_cooling','idm_cooling_origin'] as $k) {
            if (isset($emJson[$k])) $json[$k] = $emJson[$k];
        }
    }
} elseif ($wpType == 5) {
    if (file_exists($dimplexRamdiskFile)) {
        $json = json_decode(file_get_contents($dimplexRamdiskFile), true);
    } elseif (file_exists($liveJsonFile)) {
        $candidateJson = json_decode(file_get_contents($liveJsonFile), true);
        $candidateData = is_array($candidateJson) ? ($candidateJson['data'] ?? $candidateJson) : [];
        $candidateSource = strtolower((string)(
            ($candidateJson['source'] ?? '')
            . ' ' . ($candidateData['Quelle'] ?? '')
            . ' ' . ($candidateData['Hersteller'] ?? '')
        ));
        if (strpos($candidateSource, 'dimplex') !== false) {
            $json = $candidateJson;
        }
    }
    if (is_array($json) && file_exists($ramdiskFile)) {
        $emJson = json_decode(file_get_contents($ramdiskFile), true);
        foreach (['mb_state','boost_active','pv_pause_active','price_boost_active','si_state','auto_mode',
                  'dimplex_sg_state','dimplex_sg_register','dimplex_sg_address'] as $k) {
            if (isset($emJson[$k])) $json[$k] = $emJson[$k];
        }
    }
} elseif ($wpType == 6) {
    // E3DC-Leistungsmesser: nur die gemessene Leistung aus dem E3DC-Live-Dienst,
    // keine Herstellerdatei (waermepumpe.json gehört zu Luxtronik/IDM).
    $json = e3dcHeatpumpPmPagePayload('/var/www/html/ramdisk/live_data_py.json');
} elseif ($wpType == 0 && file_exists($ramdiskFile)) {
    $json = json_decode(file_get_contents($ramdiskFile), true);
} elseif (file_exists($liveJsonFile)) {
    // Falls der Energy Manager (noch) nicht läuft, nehmen wir die Rohdaten vom Live-Dienst
    $json = json_decode(file_get_contents($liveJsonFile), true);
}

// Falls immer noch kein JSON da ist, ein leeres Objekt erstellen
if (!$json) {
    $json = ['success' => false, 'error' => 'Warte auf Daten vom Hintergrunddienst...', 'data' => [], 'status' => []];
}

$outdoorSensor = e3dcOutdoorSensor();
$data = e3dcOutdoorSensorApply($json['data'] ?? $json, $outdoorSensor);
$status = $json['status'] ?? [];
$success = $json['success'] ?? false;
$error = $json['error'] ?? ($json['error'] ?? '');
$luxOperatingStage = (
    $wpType === 0
    && isset($json['luxtronik_operating_stage'])
    && is_array($json['luxtronik_operating_stage'])
)
    ? $json['luxtronik_operating_stage']
    : null;
$luxStagePresentations = [
    'standby' => ['bg-secondary text-white', 'fa-pause', 'Standby'],
    'ww_requested' => ['bg-info text-dark', 'fa-clock', 'Warmwasser angefordert'],
    'ww_hydraulics_active' => ['bg-primary text-white', 'fa-water', 'WW-Hydraulik aktiv'],
    'ww_compressor_started' => ['bg-warning text-dark', 'fa-sync fa-spin', 'WW-Verdichter läuft'],
    'ww_40hz_stage' => ['bg-warning text-dark', 'fa-gauge-high', 'WW-Verdichter bei 40 Hz'],
    'ww_target_load' => ['bg-danger text-white', 'fa-fire-flame-curved', 'WW-Ziellast erreicht'],
    'compressor_other_domain' => ['bg-warning text-dark', 'fa-sync fa-spin', 'Verdichter läuft'],
];
$luxStageStatus = is_array($luxOperatingStage)
    ? (string)($luxOperatingStage['status'] ?? 'EVIDENCE_LIMIT')
    : '';
$luxStageName = is_array($luxOperatingStage)
    ? (string)($luxOperatingStage['stage'] ?? 'unknown')
    : '';
$luxStagePresentation = $luxStagePresentations[$luxStageName]
    ?? ['bg-secondary text-white', 'fa-circle-question', 'Luxtronik-Status nicht belegt'];
$luxStageLabel = is_array($luxOperatingStage)
    ? trim((string)($luxOperatingStage['label'] ?? ''))
    : '';
if ($luxStageLabel === '') $luxStageLabel = $luxStagePresentation[2];
$luxStageTitleParts = [];
if (is_array($luxOperatingStage)) {
    if (!empty($luxOperatingStage['reason_code'])) {
        $luxStageTitleParts[] = (string)$luxOperatingStage['reason_code'];
    }
    if (is_numeric($luxOperatingStage['frequency_hz'] ?? null)) {
        $luxStageTitleParts[] = number_format((float)$luxOperatingStage['frequency_hz'], 1, ',', '.') . ' Hz Ist';
    }
    if (is_numeric($luxOperatingStage['frequency_target_hz'] ?? null)) {
        $luxStageTitleParts[] = number_format((float)$luxOperatingStage['frequency_target_hz'], 1, ',', '.') . ' Hz Soll';
    }
}
$luxStageTitle = implode(' · ', $luxStageTitleParts);
$luxStageFrequencyLabel = '';
if ($luxStageStatus === 'OK' && ($luxOperatingStage['compressor_running'] ?? null) === true) {
    $frequencyParts = [];
    foreach (['frequency_hz' => 'Ist', 'frequency_target_hz' => 'Soll'] as $key => $label) {
        $value = $luxOperatingStage[$key] ?? null;
        if (is_numeric($value) && is_finite((float)$value) && (float)$value > 0) {
            $frequencyParts[] = $label . ' ' . number_format((float)$value, 1, ',', '.') . ' Hz';
        }
    }
    $luxStageFrequencyLabel = $frequencyParts
        ? implode(' · ', $frequencyParts)
        : 'Frequenz nicht verfügbar';
}

// Neustart auslösen (Absturzsicher)
if (isset($_POST['restart_manager'])) {
    requireWebAuth(false);
    $restartOk = false;
    $restartErrors = [];
    if ($isDocker) {
        $restart = e3dcQueueDockerContainerRestart();
        $restartOk = !empty($restart['success']);
        if (!$restartOk) {
            $restartErrors[] = (string)($restart['message'] ?? 'Containerneustart konnte nicht angefordert werden.');
        }
    } else {
        if ($isHeaterPage) {
            $requestedServices = ['e3dc-heizstab'];
            $requiredServices = ['e3dc-heizstab.service'];
        } elseif ($wpType === 4) {
            $requestedServices = ['energy_manager', 'e3dc-stiebel-live'];
            $requiredServices = ['energy_manager.service', 'e3dc-stiebel-live.service'];
        } elseif ($wpType === 5) {
            $requestedServices = ['energy_manager', 'e3dc-dimplex-live'];
            $requiredServices = ['energy_manager.service', 'e3dc-dimplex-live.service'];
        } else {
            $requestedServices = [$serviceName, 'e3dc-idm-live', 'e3dc-lux-live'];
            $requiredServices = [(str_ends_with($serviceName, '.service') ? $serviceName : $serviceName . '.service')];
        }
        $restart = e3dcRunServiceWrapperAction('restart', $requestedServices);
        $changedServices = (array)($restart['changed'] ?? []);
        $missingRequired = array_values(array_diff($requiredServices, $changedServices));
        $restartOk = !empty($restart['success']) && $missingRequired === [];
        if (!$restartOk) {
            $restartErrors = array_merge(
                (array)($restart['errors'] ?? []),
                array_map(static fn($unit) => $unit . ' wurde nicht als neu gestartet bestätigt.', $missingRequired)
            );
        }
    }
    if (!$restartOk) {
        http_response_code(500);
        echo errorMessage(
            'Dienstneustart nicht bestätigt',
            implode(' ', $restartErrors) ?: 'Der angeforderte Manager wurde nicht als laufend bestätigt.'
        );
        exit;
    }
    $restartNotice = $isDocker
        ? 'window.alert(' . json_encode(e3dcDockerContainerRestartMessage(), JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) . ');'
        : '';
    echo "<script>" . $restartNotice . "window.location.href = window.location.href;</script>";
    exit;
}



// IDM Gesamt-JAZ: Berechnung direkt aus der V4-Konfiguration (idm_e_total=)
// Kein Eingabefeld im Dashboard nötig – Wert einmalig in der Konfiguration setzen
$idmETotalCfg = floatval($conf['idm_e_total'] ?? 0);
$idmJazValue  = 0;
$idmWGesamt   = 0;
if ($wpType == 1 && $idmETotalCfg > 0) {
    $idmWGesamt = floatval($data['Waermemenge_Gesamt_Kum'] ?? 0);
    if ($idmWGesamt <= 0) {
        $idmWGesamt = floatval(($data['Waermemenge Heizen'] ?? $data['Wärmemenge Heizen'] ?? 0)
                             + ($data['Waermemenge Warmwasser'] ?? $data['Wärmemenge Warmwasser'] ?? 0));
    }
    if ($idmWGesamt > 0) {
        $idmJazValue = round($idmWGesamt / $idmETotalCfg, 2);
    }
}


// Zeitstempel der Dateien für die Anzeige
$configMtime = file_exists($configFile) ? date("d.m. H:i:s", filemtime($configFile)) : '--';
$pyMtime = file_exists($luxInstallDir . 'energy_manager.py') ? date("d.m. H:i:s", filemtime($luxInstallDir . 'energy_manager.py')) : '--';

// WP-Verbrauchslogik: präziser Messwert oder Live-Ersatzwert
// Dimplex mit gelesenem Ausgang „Verdichter 1“: Die gemessene Leistung bleibt auch bei stehendem
// Verdichter stehen; fehlt sie, bleibt der Wert unbekannt.
$dimplexCoilRead = ($wpType === 5 && ($data['dimplex_compressor_source'] ?? '') === 'modbus_coil');
$wp_power_w = ($wpType === 4 || $dimplexCoilRead) ? null : 0;
$wp_source = 'live';

if (isset($data['Leistung_Verdichter_W']) || isset($data['Leistungsaufnahme'])) {
    $wp_power_w = $data['Leistung_Verdichter_W'] ?? (($data['Leistungsaufnahme'] ?? 0) * 1000);

    // Bei Stiebel darf Neben-/Pumpenleistung sichtbar bleiben; sie ist nur kein aktiver Verdichterbetrieb.
    if ($wpType != 4 && !$dimplexCoilRead && empty($data['Verdichter_Ein']) && empty($data['Verdichter'])) {
        $wp_power_w = ($wpType === 4) ? null : 0;
    }
    $wp_source = 'modbus';
} elseif ($wpType !== 6 && $wpType !== 4) {
    // Beim E3DC-Leistungsmesser zeigt die Messansicht den PM-Wert direkt.
    $historyFileLive = '/var/www/html/ramdisk/live_history.txt';
    if (file_exists($historyFileLive)) {
        $lines = @file($historyFileLive, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
        if ($lines && count($lines) > 0) {
            $lastLine = json_decode(array_pop($lines), true);
            if ($lastLine && isset($lastLine['wp'])) {
                $wp_power_w = (float)$lastLine['wp'];
            }
        }
    }
}

$stiebelCompressorKnown = ($wpType !== 4) || (($json['quality']['compressor']['valid'] ?? null) === true);
if ($wpType === 4 && ($json['quality']['power']['valid'] ?? null) !== true) $wp_power_w = null;
$cop = 0;
$heiz_kw = ($wpType === 4 && !isset($data['Leistung_Heiz_kW'])) ? null : floatval($data['Leistung_Heiz_kW'] ?? $data['Heizleistung Ist'] ?? 0);
$heiz_kw_estimated = !empty($data['stiebel_heat_power_estimated']) || !empty($data['dimplex_heat_power_estimated']) || !empty($data['wp_heat_power_estimated']);
$heiz_kw_estimate_title = '';
if ($heiz_kw_estimated) {
    $heiz_kw_estimate_title = !empty($data['dimplex_heat_power_estimated'])
        ? 'Aus elektrischer Leistung und Dimplex-COP-Schätzung berechnet'
        : 'Aus elektrischer Leistung und Stiebel-COP-Schätzung berechnet';
}
if ($wpType == 4 && $heiz_kw <= 0 && $wp_power_w > 0 && (!empty($data['Verdichter_Ein']) || !empty($data['Verdichter']))) {
    $stiebelPowerSourceForHeat = strtolower((string)($data['stiebel_power_source'] ?? ''));
    if (strpos($stiebelPowerSourceForHeat, 'dhw') !== false || strpos($stiebelPowerSourceForHeat, 'heating') !== false) {
        $stiebelCopEstimate = max(0.0, floatval($conf['stiebel_isg_cop_estimate'] ?? 3.0));
        if ($stiebelCopEstimate > 0) {
            $heiz_kw = round(($wp_power_w * $stiebelCopEstimate) / 1000.0, 3);
            $heiz_kw_estimated = true;
            $heiz_kw_estimate_title = 'Aus elektrischer Leistung und Stiebel-COP-Schätzung berechnet';
        }
    }
}
if ($wp_power_w > 0 && $heiz_kw > 0) {
    $cop = ($heiz_kw * 1000) / $wp_power_w;
}

$calc_freq = $data['Freq_Ist'] ?? 0;

// COP-/AZ-Farben nach der konfigurierten Wärmequelle; ohne bekannte Quelle keine Bewertung.
$copColor = e3dcHeatpumpCopColorClass($cop, $wpSourceType);
// Tages-Min/Max aus dem Ramdisk-Minutenpuffer (nur Anzeige). Die Tagesstartwerte der
// Energiezähler für die Tages-AZ kommen aus dem persistenten Tagesarchiv (siehe unten).
// Archiv und Puffer schreibt der Energy Manager: Sein Zeitstempel bestimmt den Tag, die
// Dateizeit seiner Daten die Frische. Bei veralteten Daten gilt die Uhr des Webservers.
$emDayMtime = @filemtime($ramdiskFile);
$emDayJson = ($wpType === 0) ? $json : (($emDayMtime !== false) ? json_decode((string)@file_get_contents($ramdiskFile), true) : null);
$today = e3dcHeatpumpDataDay(
    is_array($emDayJson) ? ($emDayJson['ts'] ?? '') : '',
    null,
    ($emDayMtime !== false) ? $emDayMtime : null
);
$historyFile = '/var/www/html/ramdisk/luxtronik_history.json';
$archiveFile = '/var/www/html/data/luxtronik_archive/luxtronik_' . $today . '.json';
$stats = ['date' => $today, 'p_min' => null, 'p_max' => 0, 'cop_min' => null, 'cop_max' => 0];

if ($wpType !== 6 && file_exists($historyFile)) {
    $lines = @file($historyFile, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
    if ($lines !== false) {
        foreach ($lines as $line) {
            $row = json_decode($line, true);
            if (!$row || !isset($row['ts']) || strpos($row['ts'], $today) !== 0) continue;
            $d = $row['data'] ?? [];
            $p = floatval($d['Leistung_Heiz_kW'] ?? $d['Heizleistung Ist'] ?? 0);
            $v = $d['Leistung_Verdichter_W'] ?? (($d['Leistungsaufnahme'] ?? 0) * 1000);
            $c = ($v > 0 && $p > 0) ? ($p * 1000) / $v : 0;

            if ($p > 0) {
                if ($stats['p_min'] === null || $p < $stats['p_min']) $stats['p_min'] = $p;
                if ($p > $stats['p_max']) $stats['p_max'] = $p;
            }
            if ($c > 0) {
                if ($stats['cop_min'] === null || $c < $stats['cop_min']) $stats['cop_min'] = $c;
                if ($c > $stats['cop_max']) $stats['cop_max'] = $c;
            }
        }
    }
}

$manualBoostMessage = '';
$manualWwMessage = '';
if (isset($_POST['manual_boost']) && $wpType != 4) {
    requireWebAuth(false);
    e3dcRequireCsrfToken(false);
    $action = $_POST['manual_boost'] == 'on' ? 'on' : 'off';
    $python = e3dcGetTrustedPythonInterpreter();
    $installRoot = @realpath(rtrim((string)($paths['install_path'] ?? ''), '/'));
    $boostScript = $installRoot !== false
        ? $installRoot . '/Installer/luxtronik/set_manual_boost.py'
        : '';
    $boostReal = $boostScript !== '' ? @realpath($boostScript) : false;
    if (
        $python === null || $boostReal === false || is_link($boostScript)
        || !is_file($boostReal) || !str_starts_with($boostReal, rtrim((string)$installRoot, '/') . '/Installer/luxtronik/')
    ) {
        $manualBoostMessage = errorMessage('Boost-Auftrag nicht gespeichert', 'Interpreter oder Auftragsskript ist nicht eindeutig verfügbar.');
    } else {
        $boostResult = e3dcRunArgvProcess(
            [$python, $boostReal, $action],
            5.0,
            ['cwd' => dirname($boostReal), 'max_output_bytes' => 16384]
        );
        if (!empty($boostResult['success'])) {
            $manualBoostMessage = successMessage($action === 'on' ? 'Boost-Auftrag gespeichert.' : 'Boost-Stopp gespeichert.');
            e3dcWpViewRecordOutcome($action === 'on' ? 'boost_on' : 'boost_off'); // nur Rückmeldung für die neue Ansicht
        } else {
            $reason = !empty($boostResult['timed_out'])
                ? 'Timeout'
                : ((int)($boostResult['signal'] ?? 0) > 0
                    ? 'Signal ' . (int)$boostResult['signal']
                    : 'rc=' . (int)($boostResult['exit_code'] ?? 1));
            $manualBoostMessage = errorMessage('Boost-Auftrag nicht gespeichert', 'Das Auftragsskript meldete ' . $reason . '. Es wurde kein Dienst neu gestartet.');
        }
    }
}

if (isset($_POST['manual_ww']) && $wpType != 4) {
    requireWebAuth(false);
    e3dcRequireCsrfToken(false);
    $action = $_POST['manual_ww'] === 'on' ? 'on' : 'off';
    $flagFile = '/var/www/html/ramdisk/manual_ww_boost.flag';
    if ($action === 'on') {
        $manualWwResult = e3dcPublishRuntimeCommandFile(
            $flagFile,
            (string)time() . "\n",
            0664,
            '.manual_ww_boost.'
        );
    } else {
        $manualWwResult = e3dcRemoveRuntimeCommandFile($flagFile);
    }
    if (!empty($manualWwResult['success'])) {
        $manualWwMessage = successMessage(
            $action === 'on'
                ? 'Manuelle Warmwasser-Anforderung wurde sicher gespeichert.'
                : 'Manuelle Warmwasser-Anforderung wurde sicher beendet.'
        );
        e3dcWpViewRecordOutcome($action === 'on' ? 'ww_on' : 'ww_off'); // nur Rückmeldung für die neue Ansicht
    } else {
        http_response_code(500);
        $manualWwMessage = errorMessage(
            'Warmwasser-Anforderung nicht geändert',
            (string)($manualWwResult['message'] ?? 'Die Zustandsdatei konnte nicht sicher geändert werden.')
        );
    }
}

if (isset($_POST['toggle_auto_mode'])) {
    requireWebAuth(false);
    e3dcRequireCsrfToken(false);
    $new_mode = (int)$_POST['toggle_auto_mode'];
    if (!saveE3dcConfigValue('auto_mode', (string)$new_mode)) {
        http_response_code(500);
        echo errorMessage(
            'Wärmepumpen-Automatik nicht gespeichert',
            'Die bestehende Konfiguration blieb unverändert; der Dienst wurde nicht neu gestartet. '
            . 'Im Installationscenter einmal „Rechte reparieren“ ausführen und erneut versuchen.'
        );
        exit;
    }
    // Ramdisk-Zwischenspeicher verwerfen. Ohne bestätigte Invalidierung
    // darf kein Dienst mit einer möglicherweise alten Projektion starten.
    if (!e3dcRemoveConfigCacheFailClosed('/var/www/html/ramdisk/e3dc_config_cache.json')) {
        http_response_code(500);
        echo errorMessage(
            'Automatik gespeichert, Konfigurationscache nicht entfernt',
            'Der Dienst wurde nicht neu gestartet. Im Installationscenter „Rechte reparieren“ ausführen und den Dienst danach erneut starten.'
        );
        exit;
    }
    $restartOk = false;
    $restartDetails = '';
    if ($new_mode === 0) {
        // Aus zyklisch einlesen; eigenen Ausgang und Restlauf im Dienst behalten.
        $restartOk = true;
    } elseif ($isDocker) {
        $restart = e3dcQueueDockerContainerRestart();
        $restartOk = !empty($restart['success']);
        if (!$restartOk) {
            $restartDetails = (string)($restart['message'] ?? 'Containerneustart konnte nicht angefordert werden.');
        }
    } else {
        $restart = e3dcRunServiceWrapperAction('restart', [$serviceName]);
        $requiredUnit = str_ends_with($serviceName, '.service') ? $serviceName : $serviceName . '.service';
        $restartOk = !empty($restart['success']) && in_array($requiredUnit, (array)($restart['changed'] ?? []), true);
        if (!$restartOk) {
            $restartDetails = implode('; ', (array)($restart['errors'] ?? []));
            if ($restartDetails === '') $restartDetails = 'Der Dienstneustart wurde nicht bestätigt.';
        }
    }

    if (!$restartOk) {
        http_response_code(500);
        echo errorMessage(
            'Automatik gespeichert, Dienstneustart nicht bestätigt',
            $restartDetails . ' Die gespeicherte Einstellung bleibt erhalten; bitte den Dienststatus prüfen und den Neustart erneut auslösen.'
        );
        exit;
    }
    if ($new_mode === 0 || $new_mode === 1) {
        e3dcWpViewRecordOutcome($new_mode === 1 ? 'auto_on' : 'auto_off'); // Rückmeldung nach erfolgreicher Speicherung
    }
    $offNotice = $new_mode === 0 ? 'window.alert(' . json_encode(e3dcWpViewOutcomeTexts()['auto_off'], JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) . ');' : '';
    $restartNotice = $isDocker && $new_mode !== 0
        ? 'window.alert(' . json_encode(e3dcDockerContainerRestartMessage(), JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) . ');'
        : '';
    echo "<script>" . $offNotice . $restartNotice . "window.location.href = window.location.href;</script>";
    exit;
}

$manualBoostActive = file_exists('/var/www/html/ramdisk/manual_boost.flag') || file_exists('/var/www/html/data/morning_boost_state.json');
$manualWwActive = file_exists('/var/www/html/ramdisk/manual_ww_boost.flag');
// Warmwasser sofort: Zustand des Nutzerbefehls aus dem Wärmepumpen-Manager (nur lesen; ehrliche Anzeige).
$manualWwSofort = (is_array($json) && isset($json['manual_ww_sofort']) && is_array($json['manual_ww_sofort']))
    ? $json['manual_ww_sofort'] : [];
$manualWwSofortNow = time();
$manualWwSofortUntil = (float)($manualWwSofort['until_ts'] ?? 0);
$manualWwSofortActive = $manualWwActive && !empty($manualWwSofort['active']) && $manualWwSofortUntil > $manualWwSofortNow;
$manualWwSofortLastEvent = (string)($manualWwSofort['last_event'] ?? '');
$manualWwSofortLastTs = (float)($manualWwSofort['last_event_ts'] ?? 0);
$manualWwSofortReasonText = [
    'expired' => 'Dauer abgelaufen',
    // Warmwasser sofort: reguläres Ende - ein Warmwasser-Zyklus ist fertig (die Dauer ist nur die Obergrenze).
    'target_reached' => 'Zieltemperatur erreicht',
    'user_stop' => 'vom Nutzer gestoppt',
    'hardware_or_source_protection' => 'Hardware-/Quellenschutz der Wärmepumpe',
    'source_recovery_pause' => 'Quell-Erholungspause',
    'write_not_allowed' => 'Schreibsperre (Live-Daten ungültig, Ferien-/Frostschutzmodus oder Anlaufwartezeit) länger als 5 min',
    'modbus_write_failed' => 'Modbus-Schreibfehler (5x in Folge)',
    'readback_not_confirmed' => 'Luxtronik übernimmt den SHI-Befehl nicht (nach Neubefehl weiterhin Modus 0)',
    'readback_lost_repeatedly' => 'SHI-Befehl wiederholt zurückgesetzt',
    // Warmwasser sofort: der Wärmepumpen-Manager führt den Befehl nicht aus (Flag bleibt, Anzeige 'angefordert').
    'automatic_off' => 'Wärmepumpen-Automatik aus',
    'manual_boost' => 'manueller Wärmepumpen-Boost aktiv',
    'heatpump_unavailable' => 'Wärmepumpe nicht verbunden',
];
$manualWwSofortReasonKey = (string)($manualWwSofort['last_event_reason'] ?? '');
$manualWwSofortReason = $manualWwSofortReasonText[$manualWwSofortReasonKey] ?? ($manualWwSofortReasonKey !== '' ? $manualWwSofortReasonKey : 'unbekannt');
$manualWwSofortDurationMin = (int)($conf['ww_sofort_duration'] ?? 0);
if ($manualWwSofortDurationMin <= 0) $manualWwSofortDurationMin = 120;
if ($success) {
    $currP = $heiz_kw;
    if ($currP > 0) {
        if ($stats['p_min'] === null || $currP < $stats['p_min']) $stats['p_min'] = $currP;
        if ($currP > $stats['p_max']) $stats['p_max'] = $currP;
    }
    if ($cop > 0) {
        if ($stats['cop_min'] === null || $cop < $stats['cop_min']) $stats['cop_min'] = $cop;
        if ($cop > $stats['cop_max']) $stats['cop_max'] = $cop;
    }
    // Der Renderpfad bleibt read-only; er schreibt keine Tagesstatistik.
}

$p_min_disp = ($stats['p_min'] !== null) ? number_format($stats['p_min'], 1, ',', '.') : '--';
$p_max_disp = number_format($stats['p_max'], 1, ',', '.');
$cop_min_disp = ($stats['cop_min'] !== null) ? number_format($stats['cop_min'], 2, ',', '.') : '--';
$cop_max_disp = number_format($stats['cop_max'], 2, ',', '.');

function fmtVal($val, $unit='') {
    if (!isset($val) || $val === '--' || $val === null) return '--';
    return number_format((float)$val, 1, ',', '.') . $unit;
}

function wpFirstVal($data, $keys, $default=null) {
    foreach ($keys as $key) {
        if (array_key_exists($key, $data) && $data[$key] !== null && $data[$key] !== '') {
            return $data[$key];
        }
    }
    return $default;
}

function fmtDecTime($val) {
    if (!isset($val)) return '--:--';
    $h = floor((float)$val);
    $m = round(((float)$val - $h) * 60);
    return sprintf("%02d:%02d", $h, $m);
}

$jaz = 0;
$jazLabel = "Tages-AZ";
$jazTitle = '';

// Gesamtzähler der Wärmepumpe für die Gesamt-JAZ (bei Stiebel ersatzweise die Tageszähler)
$waerme_heute  = floatval($data['Wärmemenge Gesamt'] ?? $data['Energie_Waerme_kWh'] ?? $data['Waerme_Tag_kWh'] ?? 0);
$elek_heute    = floatval($data['Leistungsaufnahme_Gesamt'] ?? $data['Energie_Elek_kWh'] ?? $data['Strom_Tag_kWh'] ?? 0);

if ($wpType == 4) {
    $stiebelWaermeTag = floatval($data['Waerme_Tag_kWh'] ?? 0);
    $stiebelStromTag = floatval($data['Strom_Tag_kWh'] ?? 0);
    if ($stiebelWaermeTag > 0 && $stiebelStromTag > 0.05) {
        $jaz = $stiebelWaermeTag / $stiebelStromTag;
    }
    $jazTitle = 'Tages-AZ aus den Tageszählern der ISG';
} else {
    // Tages-AZ = Zählerstand jetzt minus Tagesbeginn, je für Wärme und Strom.
    // Der Tagesbeginn kommt aus dem Tagesarchiv des Energy Managers (ab Mitternacht),
    // sonst aus dem Ramdisk-Puffer; ohne belegten Tagesbeginn bleibt die Anzeige leer.
    // Dateien nur lesen, wenn die Kachel sichtbar ist und die WP beide Zähler liefert.
    $nowCounters = e3dcHeatpumpEnergyCounters($data);
    $showsDayTile = !$isChargingOnly && !$isHeaterPage && $wpType !== 1 && $wpType !== 6;
    $dayStart = ($showsDayTile && $nowCounters['heat_kwh'] !== null && $nowCounters['elec_kwh'] !== null)
        ? e3dcHeatpumpDayCounterStart($archiveFile, $historyFile, $today)
        : ['heat_kwh' => null, 'elec_kwh' => null, 'ts' => null, 'source' => null];
    $dayRatio = e3dcHeatpumpDayWorkRatio($dayStart, $nowCounters);
    if ($dayRatio['ratio'] !== null) {
        $jaz = $dayRatio['ratio'];
    }
    if ($dayRatio['since'] !== null && $dayRatio['since'] > '00:15') {
        $jazLabel = 'Tages-AZ seit ' . $dayRatio['since'];
    }
    $jazTitle = ($dayRatio['ratio'] !== null)
        ? sprintf(
            'Wärme ÷ Strom seit %s: %s kWh ÷ %s kWh (Energiezähler der Wärmepumpe)',
            $dayRatio['since'] ?? '00:00',
            number_format((float)$dayRatio['heat_kwh'], 1, ',', '.'),
            number_format((float)$dayRatio['elec_kwh'], 1, ',', '.')
        )
        : $dayRatio['reason'];
}

$gesamtJaz = 0;
if ($elek_heute > 0) {
    $gesamtJaz = $waerme_heute / $elek_heute;
}


function getModeText($val) {
    if (!isset($val)) return '--';
    $modes = [0 => 'Aus', 1 => 'Setpoint', 2 => 'Offset', 3 => 'Level'];
    return $modes[$val] ?? '--';
}

$autoMode = $json['auto_mode'] ?? $conf['auto_mode'];

// Heizstab Manager Daten laden (wp_type=2 oder Heizstab ohne native WP)
$hsData = [];
$hsServiceRunning = false;
$hsManualFile = '/var/www/html/ramdisk/heizstab_manual_override.json';
$hsManualOverride = null;
$hsManualMessage = '';
if ($isHeaterPage) {
    $hsFile = '/var/www/html/ramdisk/heizstab_data.json';
    if (file_exists($hsFile) && (time() - filemtime($hsFile)) < 60) {
        $hsData = json_decode(file_get_contents($hsFile), true) ?: [];
    }
    if (file_exists($hsManualFile)) {
        $tmpManual = @json_decode(@file_get_contents($hsManualFile), true);
        if (is_array($tmpManual)) {
            $expires = (int)($tmpManual['expires_ts'] ?? 0);
            if ($expires <= 0 || time() <= $expires) {
                $hsManualOverride = $tmpManual;
            }
        }
    }
    if ($isDocker) {
        $hsPid = trim(shell_exec("pgrep -f 'heizstab_manager.py'"));
        $hsServiceRunning = !empty($hsPid);
    } else {
        $hsServiceStatus = e3dcSystemdServiceStatus('e3dc-heizstab');
        $hsServiceRunning = ($hsServiceStatus === 'active');
    }
}

// POST: Heizstab Auto-Modus umschalten
if (isset($_POST['toggle_hs_auto'])) {
    requireWebAuth(false);
    e3dcRequireCsrfToken(false);
    $new_mode = (int)$_POST['toggle_hs_auto'];
    if (!saveE3dcConfigValue('hs_auto_mode', (string)$new_mode)) {
        $saveResult = e3dcLastConfigSaveResult();
        $saveStatus = (string)($saveResult['status'] ?? 'unknown');
        $prewriteFailed = in_array($saveStatus, [
            'identity_unavailable',
            'lock_directory_invalid',
            'lock_invalid',
            'lock_open_failed',
            'lock_metadata_invalid',
            'lock_failed',
        ], true);
        http_response_code(500);
        echo errorMessage(
            'Heizstab-Automatik nicht gespeichert',
            ($prewriteFailed
                ? 'Der Speichervorgang wurde vor dem Schreiben abgebrochen; die bestehende Konfiguration blieb unverändert. '
                : 'Die Konfigurationsänderung konnte nicht sicher bestätigt werden. ')
            . 'Fehlercode: ' . $saveStatus . '. '
            . 'Im Installationscenter zuerst „Nur Rechte prüfen“ und bei einem bestätigten Rechtefehler „System reparieren“ ausführen.'
        );
        exit;
    }
    if (!e3dcRemoveConfigCacheFailClosed('/var/www/html/ramdisk/e3dc_config_cache.json')) {
        http_response_code(500);
        echo errorMessage(
            'Heizstab-Automatik gespeichert, Konfigurationscache nicht entfernt',
            'Im Installationscenter „Rechte reparieren“ ausführen und die Seite danach erneut laden.'
        );
        exit;
    }
    echo "<script>window.location.href = window.location.href;</script>";
    exit;
}

// POST: Heizstab manuell mit voller Leistung oder zurück zur normalen Regelung
if (isset($_POST['hs_manual_full']) || isset($_POST['hs_manual_auto'])) {
    requireWebAuth(false);
    e3dcRequireCsrfToken(false);
    if (isset($_POST['hs_manual_full']) && !cfgBool($conf['auto_mode'] ?? '1', true)) {
        $hsManualResult = ['success' => false, 'http_status' => 409, 'message' => 'Globale Automatik aus – Vollgas gesperrt.'];
    } elseif (isset($_POST['hs_manual_full'])) {
        $ttlHours = 2;
        $payload = [
            'mode' => 'full',
            'created_ts' => time(),
            'expires_ts' => time() + ($ttlHours * 3600),
            'source' => 'webui',
        ];
        $encoded = json_encode($payload, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
        $hsManualResult = is_string($encoded)
            ? e3dcPublishRuntimeCommandFile($hsManualFile, $encoded . "\n", 0664, '.heizstab_manual_override.')
            : ['success' => false, 'message' => 'Die Heizstab-Anforderung konnte nicht kodiert werden.'];
    } else {
        $hsManualResult = e3dcRemoveRuntimeCommandFile($hsManualFile);
    }
    if (!empty($hsManualResult['success'])) {
        $hsManualOverride = isset($_POST['hs_manual_full']) ? $payload : null;
        $hsManualMessage = successMessage(
            isset($_POST['hs_manual_full'])
                ? 'Heizstab-Vollleistung wurde für zwei Stunden sicher angefordert.'
                : 'Heizstab-Vollleistung wurde sicher beendet; die Automatik übernimmt.'
        );
    } else {
        http_response_code((int)($hsManualResult['http_status'] ?? 500));
        $hsManualMessage = errorMessage(
            'Heizstab-Anforderung nicht geändert',
            (string)($hsManualResult['message'] ?? 'Die Zustandsdatei konnte nicht sicher geändert werden.')
        );
    }
}


if ($isChargingOnly) {
    $cardTitle = 'Intelligentes Lademanagement';
    $wpIcon = 'fa-charging-station';
} elseif ($isHeaterPage) {
    $cardTitle = 'Heizstab / Shelly-Heizlüfter';
    $wpIcon = 'fa-fire-burner';
} elseif ($wpType == 4) {
    $cardTitle = 'Stiebel Eltron ISG';
    $wpIcon = 'fa-water';
} elseif ($wpType == 5) {
    $cardTitle = 'Dimplex WPM Touch';
    $wpIcon = 'fa-temperature-three-quarters';
} elseif ($wpType == 6) {
    $cardTitle = 'Wärmepumpe (E3DC-Leistungsmesser)';
    $wpIcon = 'fa-gauge-high';
} else {
    $cardTitle = ($wpType == 1) ? 'IDM Wärmepumpe' : 'Luxtronik Wärmepumpe';
    $wpIcon = 'fa-fire-alt';
}

$displaySuccess = $success;
$displayServiceRunning = $isServiceRunning;
$displayServiceStatus = $serviceStatus ?: 'inactive';
$displayServiceLabel = 'Energy-Manager';
if ($isChargingOnly) {
    $displaySuccess = true;
    $displayServiceRunning = true;
    $displayServiceStatus = 'bereit';
    $displayServiceLabel = 'Ladeplanung';
} elseif ($isHeaterPage) {
    $displaySuccess = $hsServiceRunning && !empty($hsData['success']);
    $displayServiceRunning = $hsServiceRunning;
    $displayServiceStatus = $hsServiceRunning ? 'active' : 'inactive';
    $displayServiceLabel = 'Heizstab-Dienst';
} elseif ($wpType == 4) {
    $displayServiceLabel = 'Stiebel ISG Live';
} elseif ($wpType == 5) {
    $displayServiceLabel = 'Dimplex WPM Live';
} elseif ($wpType == 6) {
    // Der Leistungsmesser kommt über den E3DC-Live-Dienst; maßgeblich ist die Frische der Messung.
    $displayServiceLabel = 'E3DC-Live (Leistungsmesser)';
    $displayServiceRunning = !empty($json['success']);
    // Bereits in Großbuchstaben: strtoupper() setzt Umlaute nicht um.
    $displayServiceStatus = !empty($json['success'])
        ? 'AKTIV'
        : (($json['age_s'] ?? null) !== null ? 'KEINE GÜLTIGE MESSUNG' : 'KEINE DATEN');
}
?>

<div id="luxtronik-card" class="card shadow-sm mb-4" style="border-radius: 16px;">
    <div class="card-body p-3">
        <?php if (($json['heatpump_pv_day_protection']['blocked'] ?? false) === true): ?>
            <div class="alert alert-warning" role="status" id="heatpump-pv-day-block">
                PV-Boost ist für heute gesperrt: Die Wärmepumpe musste wegen derselben Geräteschutzursache zweimal zurückgenommen werden.
                <?php $protectionLabels = ['heat_source_limit' => 'Wärmequelle', 'hardware_fault' => 'Gerätefehler', 'electrical_profile_exceeded' => 'Elektrischer Leistungsrahmen überschritten']; ?>
                Ursache:
                <?php foreach (($json['heatpump_pv_day_protection']['counts'] ?? []) as $reason => $count): ?>
                    <?php if (is_numeric($count) && (int)$count >= 2): ?>
                        <?= htmlspecialchars($protectionLabels[$reason] ?? 'Geräteschutz', ENT_QUOTES, 'UTF-8') ?>.
                    <?php endif; ?>
                <?php endforeach; ?>
                Bitte die Schutzursache prüfen. Der reguläre Warmwasser-Zeitplan bleibt verfügbar.
            </div>
        <?php endif; ?>
        <?php $channelAlarm = $json['heatpump_channel_alarm'] ?? []; ?>
        <?php if (($channelAlarm['active'] ?? false) === true): ?>
            <div class="alert alert-danger" role="alert" id="heatpump-channel-alarm">
                <strong>Wärmepumpe: Rücknahme nicht bestätigt.</strong>
                Heizen bzw. Warmwasser hat den angeforderten Grundzustand nicht bestätigt.
                Bitte SHI-Verbindung und Gerätestatus prüfen. Ein Verdichterstillstand ist damit nicht bestätigt.
            </div>
        <?php endif; ?>
        <div class="d-flex justify-content-between align-items-center mb-3">
            <h5 class="card-title text-info fw-bold m-0"><i class="fas <?= $wpIcon ?> me-2"></i><?= $cardTitle ?><?php if ($wpPageCtx['preview_offered']): ?> <a href="<?= e3dcWpViewEntrypoint() ?>?seite=waermepumpe&amp;wp_view=neu" class="btn btn-sm btn-outline-info ms-2">Neue Ansicht (Vorschau)</a><?php endif; ?></h5>
            <div>
                <?php if($displaySuccess): ?>
                    <span class="badge bg-success" style="cursor:pointer;" onclick="showDiagnoseLog('wp_raw')" title="Rohdaten anzeigen"><?= $isChargingOnly ? 'Bereit' : 'Verbunden' ?></span>
                    <?php if($autoMode == 0): ?>
                        <span class="badge bg-secondary ms-1">Automatik Aus</span>
                    <?php endif; ?>
                <?php elseif($wpType == 4 && $stiebelLiveStatus === 'stale'): ?>
                    <span class="badge bg-warning text-dark" style="cursor:pointer;" onclick="showDiagnoseLog('wp_raw')" title="Stiebel-Livedaten sind älter als 150 Sekunden">Veraltet</span>
                <?php else: ?>
                    <span class="badge bg-danger" style="cursor:pointer;" onclick="showDiagnoseLog('wp_raw')" title="Rohdaten anzeigen">Fehler</span>
                <?php endif; ?>
            </div>
        </div>

        <?php if ($isChargingOnly): ?>
            <div class="alert alert-info py-2 small shadow-sm">
                <i class="fas fa-info-circle me-2"></i>
                Ladeplanung läuft über Storage- und Wallbox-Manager. Eine native Wärmepumpe ist dafür nicht erforderlich.
            </div>
            <?php if (isset($json['mb_state']) && $json['mb_state'] === 'RUNNING'): ?>
                <div class="alert alert-warning pulsating py-2 small shadow-sm">
                    <i class="fas fa-car-battery me-2"></i><strong>Boost aktiv!</strong>
                </div>
            <?php endif; ?>
        <?php elseif ($isHeaterPage):

            // --- Heizstab / myPV AC ELWA-E Dashboard (wp_type=2) ---
            $hsSuccess   = !empty($hsData['success']);
            $hsPowerW    = (int)($hsData['Heizstab_Power'] ?? 0);
            $hsSetpointW = (int)($hsData['elwa_setpoint_w'] ?? $hsPowerW);
            $waterTemp   = isset($hsData['elwa_water_temp_c']) ? (float)$hsData['elwa_water_temp_c'] : null;
            $targetTemp  = isset($hsData['elwa_target_temp_c']) ? (float)$hsData['elwa_target_temp_c'] : null;
            $elwaStatus  = $hsData['elwa_status'] ?? '';
            $shellyOn    = !empty($hsData['shelly_heiz_on']);
            $shellyW     = (float)($hsData['shelly_heiz_w'] ?? 0);
            $hsMode      = $hsData['hs_mode'] ?? 'unknown';
            $hsReason    = $hsData['hs_reason'] ?? '--';
            $hsSurplus   = (int)($hsData['surplus_w'] ?? 0);
            $hsSoc       = isset($hsData['soc']) && is_numeric($hsData['soc']) ? (float)$hsData['soc'] : null;
            $hsAutoOn    = ($hsMode === 'pv_auto');
            $hsAutoConf  = array_key_exists('hs_auto_mode', $conf)
                ? cfgBool($conf['hs_auto_mode'], false)
                : true;
            $hsNegativePriceOnly = trim((string)($conf['hs_auto_mode'] ?? '')) === '2';
            $isElwa      = (strtolower($conf['heizstab_type'] ?? 'generic') === 'mypv_elwa');
            $hsMaxW      = (int)($conf['heizstab_max_w'] ?? 3000);
            $powerPct    = $hsMaxW > 0 ? min(100, round($hsPowerW / $hsMaxW * 100)) : 0;
            $manualMode  = is_array($hsManualOverride) ? strtolower((string)($hsManualOverride['mode'] ?? '')) : '';
            $manualFullActive = ($manualMode === 'full') || ($hsMode === 'manual_full');
            $manualUntil = isset($hsManualOverride['expires_ts']) ? date('H:i', (int)$hsManualOverride['expires_ts']) : '';
        ?>

            <?php if ($hsManualMessage !== ''): ?>
                <?= $hsManualMessage ?>
            <?php endif; ?>

            <?php if (!empty($hsData['elwa_timeout_unconfirmed'])): ?>
                <div class="alert alert-warning py-2 small">
                    <?= htmlspecialchars((string)($hsData['elwa_timeout_warning'] ?? 'Gerätetimeout (Register 1004) nicht bestätigt – Heizstab läuft ohne geräteseitige Zeitgrenze'), ENT_QUOTES, 'UTF-8') ?>
                </div>
            <?php endif; ?>

            <?php if (!$hsServiceRunning): ?>
                <div class="alert alert-warning py-2 small">
                    <i class="fas fa-exclamation-triangle me-2"></i>
                    <strong>e3dc-heizstab</strong> Dienst ist nicht aktiv.
                    Bitte deployen und: <code>sudo systemctl enable --now e3dc-heizstab</code>
                </div>
            <?php elseif (!$hsSuccess && is_array($hsData) &&
                (trim((string)($hsData['hs_reason'] ?? '')) !== '' || trim((string)($hsData['error'] ?? '')) !== '')): ?>
                <div class="alert alert-warning py-2 small">
                    <i class="fas fa-exclamation-triangle me-2"></i>
                    <?php if (!empty($hsData['modbus_offline']) && isset($hsData['elwa_next_retry_ts'])):
                        $hsRetrySeconds = max(0, (int)ceil((float)$hsData['elwa_next_retry_ts'] - microtime(true))); ?>
                        <?= htmlspecialchars('ELWA antwortet nicht – nächster Versuch in ' . $hsRetrySeconds . ' s', ENT_QUOTES, 'UTF-8') ?>
                    <?php else: ?>
                        <?= htmlspecialchars(trim((string)($hsData['hs_reason'] ?? '')) !== '' ? (string)$hsData['hs_reason'] : (string)($hsData['error'] ?? ''), ENT_QUOTES, 'UTF-8') ?>
                    <?php endif; ?>
                    <?php if (!empty($hsData['modbus_diagnostic'])): ?>
                        <div><?= htmlspecialchars((string)$hsData['modbus_diagnostic'], ENT_QUOTES, 'UTF-8') ?></div>
                    <?php endif; ?>
                </div>
            <?php elseif (!$hsSuccess): ?>
                <div class="alert alert-info py-2 small">
                    <i class="fas fa-spinner fa-spin me-2"></i> Warte auf Daten vom Heizstab-Dienst…
                </div>
            <?php else: ?>

                <?php if ($isElwa && $waterTemp !== null): ?>
                <!-- ELWA-E Temperatur-Block (wie Luxtronik WP-Kacheln) -->
                <div class="row row-cols-2 row-cols-md-4 g-2 justify-content-center mb-3">
                    <div class="col text-center">
                        <div class="p-2 bg-body-tertiary rounded border h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted">Wassertemp. <span class="fw-normal">(Ist/Soll)</span></div>
                            <div class="fw-bold text-warning">
                                <?= number_format($waterTemp, 1, ',', '.') ?>°C
                                <?php if ($targetTemp !== null): ?>
                                <span class="text-muted small fw-normal">/ <?= number_format($targetTemp, 1, ',', '.') ?>°C</span>
                                <?php endif; ?>
                            </div>
                        </div>
                    </div>
                    <div class="col text-center">
                        <div class="p-2 bg-body-tertiary rounded border h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted"><i class="fas fa-fire-burner me-1"></i>Heizstab</div>
                            <div class="fw-bold <?= $hsPowerW > 0 ? 'text-warning' : 'text-secondary' ?>">
                                <?= number_format($hsPowerW / 1000, 2, ',', '.') ?> kW
                            </div>
                            <div class="small text-muted">Istleistung</div>
                        </div>
                    </div>
                    <div class="col text-center">
                        <div class="p-2 bg-body-tertiary rounded border h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted"><i class="fas fa-solar-panel me-1"></i>PV-Überschuss</div>
                            <div class="fw-bold <?= $hsSurplus > 0 ? 'text-success' : 'text-secondary' ?>">
                                <?= number_format($hsSurplus) ?> W
                            </div>
                        </div>
                    </div>
                    <div class="col text-center">
                        <div class="p-2 bg-body-tertiary rounded border h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted"><i class="fas fa-battery-half me-1"></i>Speicher</div>
                            <div class="fw-bold"><?= $hsSoc === null ? 'unbekannt' : number_format($hsSoc, 0) . ' %' ?></div>
                        </div>
                    </div>
                </div>
                <?php else: ?>
                <!-- Generic Heizstab: kompakte 4er-Kacheln -->
                <div class="row g-2 mb-3">
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted"><i class="fas fa-fire-burner me-1"></i>Heizstab</div>
                            <div class="fw-bold <?= $hsPowerW > 0 ? 'text-warning' : 'text-secondary' ?>"><?= number_format($hsPowerW / 1000, 2, ',', '.') ?> kW</div>
                            <div class="small text-muted">Istleistung</div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted"><i class="fas fa-plug me-1"></i>Shelly</div>
                            <?php if (!empty($conf['shelly_heiz_ip']) && $conf['shelly_heiz_ip'] !== '0.0.0.0'): ?>
                                <div class="fw-bold <?= $shellyOn ? 'text-success' : 'text-secondary' ?>">
                                    <?= $shellyOn ? 'EIN' : 'AUS' ?>
                                    <?php if ($shellyW > 0): ?><span class="small fw-normal">&nbsp;<?= number_format($shellyW, 0) ?>W</span><?php endif; ?>
                                </div>
                            <?php else: ?>
                                <div class="text-muted small">nicht konf.</div>
                            <?php endif; ?>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted"><i class="fas fa-solar-panel me-1"></i>PV-Überschuss</div>
                            <div class="fw-bold <?= $hsSurplus > 0 ? 'text-success' : 'text-secondary' ?>"><?= number_format($hsSurplus) ?> W</div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted"><i class="fas fa-robot me-1"></i>Modus</div>
                            <?php if ($hsAutoOn): ?>
                                <span class="badge bg-success">PV-Auto</span>
                            <?php elseif ($hsNegativePriceOnly && $hsMode === 'manual'): ?>
                                <span class="badge bg-secondary text-wrap">Wartet auf negativen Börsenpreis</span>
                            <?php else: ?>
                                <span class="badge bg-secondary">Manuell</span>
                            <?php endif; ?>
                        </div>
                    </div>
                </div>
                <?php endif; ?>

                <!-- Leistungsbalken -->
                <div class="mb-3">
                    <div class="d-flex justify-content-between small text-muted mb-1">
                        <span><i class="fas fa-bolt me-1"></i>Leistung</span>
                        <span><?= number_format($hsPowerW) ?> W / <?= number_format($hsMaxW) ?> W Max</span>
                    </div>
                    <div class="progress" style="height: 8px; border-radius: 4px;">
                        <div class="progress-bar <?= $hsPowerW > 0 ? 'bg-warning' : 'bg-secondary' ?>"
                             style="width: <?= $powerPct ?>%; transition: width 1s ease;"></div>
                    </div>
                </div>

                <!-- Aktueller Status -->
                <div class="row g-2 mb-3">
                    <div class="col-12 col-xl-7">
                        <h6 class="text-muted text-uppercase small fw-bold mb-2">Aktueller Status</h6>
                        <div class="p-2 bg-body-tertiary rounded border d-flex flex-wrap align-items-center gap-2" style="min-height: 46px;">
                            <?php if ($elwaStatus === 'Heizen'): ?>
                                <span class="badge bg-warning text-dark">
                                    <i class="fas fa-fire me-1"></i> Heizen
                                </span>
                            <?php elseif ($elwaStatus === 'Boost'): ?>
                                <span class="badge bg-danger pulsating">
                                    <i class="fas fa-bolt me-1"></i> Boost
                                </span>
                            <?php elseif ($elwaStatus === 'Standby'): ?>
                                <span class="badge bg-secondary">Standby</span>
                            <?php elseif ($elwaStatus === 'Fertig'): ?>
                                <span class="badge bg-success"><i class="fas fa-check me-1"></i>Fertig</span>
                            <?php elseif (strpos((string)$elwaStatus, 'Fehler') === 0): ?>
                                <span class="badge bg-danger"><i class="fas fa-exclamation-triangle me-1"></i>Fehler</span>
                            <?php else: ?>
                                <span class="badge bg-secondary">--</span>
                            <?php endif; ?>

                            <?php if ($hsAutoOn): ?>
                                <span class="badge bg-info text-dark"><i class="fas fa-magic me-1"></i>PV-Auto aktiv</span>
                            <?php endif; ?>

                            <?php if ($manualFullActive): ?>
                                <span class="badge bg-warning text-dark"><i class="fas fa-bolt me-1"></i><?= $hsMode === 'global_off' || !cfgBool($conf['auto_mode'] ?? '1', true) ? 'Handanforderung wird nicht ausgeführt' : ($hsMode === 'manual_full_island_pause' ? 'Vollgas pausiert (Inselbetrieb)' : 'Manuell Vollgas') ?><?= $manualUntil ? ' bis ' . htmlspecialchars($manualUntil) : '' ?></span>
                            <?php endif; ?>

                            <?php if (!empty($conf['shelly_heiz_ip']) && $conf['shelly_heiz_ip'] !== '0.0.0.0' && $shellyOn): ?>
                                <span class="badge bg-success"><i class="fas fa-plug me-1"></i>Shelly EIN <?= $shellyW > 0 ? '(' . number_format($shellyW, 0) . 'W)' : '' ?></span>
                            <?php endif; ?>
                        </div>
                    </div>
                    <div class="col-12 col-xl-5">
                        <h6 class="text-muted text-uppercase small fw-bold mb-2">Grund</h6>
                        <div class="p-2 bg-body-tertiary rounded border small" style="min-height: 46px; display: flex; align-items: center;">
                            <i class="fas fa-info-circle me-1 text-info"></i>
                            <?= htmlspecialchars($hsReason) ?>
                        </div>
                    </div>
                </div>

                <!-- ELWA-E Modbus Set-Werte -->
                <?php if ($isElwa): ?>
                <h6 class="text-muted text-uppercase small fw-bold mb-2">Modbus Set-Werte (Vorgaben)</h6>
                <div class="row g-2 mb-3">
                    <div class="col-6">
                        <div class="p-2 bg-body-tertiary rounded border text-center <?= $hsSetpointW > 0 ? 'border-warning border-opacity-50' : '' ?>">
                            <div class="small text-muted mb-1"><i class="fas fa-sliders-h me-1"></i>Sollleistung</div>
                            <span class="badge <?= $hsSetpointW > 0 ? 'bg-warning text-dark' : 'bg-secondary opacity-50' ?>"
                                  title="Register 1000: Sollleistung Modbus">
                                <?= number_format($hsSetpointW) ?> W
                            </span>
                        </div>
                    </div>
                    <div class="col-6">
                        <div class="p-2 bg-body-tertiary rounded border text-center">
                            <div class="small text-muted mb-1"><i class="fas fa-clock me-1"></i>Modbus-Timeout</div>
                            <span class="badge <?= !empty($hsData['elwa_timeout_unconfirmed']) ? 'bg-warning text-dark' : 'bg-success opacity-75' ?>" title="Register 1004: Modbus-Timeout">
                                <?= !empty($hsData['elwa_timeout_unconfirmed']) ? 'nicht bestätigt' : '60 s' ?>
                            </span>
                        </div>
                    </div>
                </div>
                <?php endif; ?>

                <!-- Steuerung -->
                <div class="d-flex gap-2 mb-2">
                    <form method="post" class="flex-grow-1">
                        <?= e3dcCsrfInput() ?>
                        <select name="toggle_hs_auto" class="form-select form-select-sm fw-bold" aria-label="PV-Auto des Heizstabs" onchange="this.form.requestSubmit()">
                            <option value="1" <?= $hsAutoConf ? 'selected' : '' ?>>PV-AUTO AN</option>
                            <option value="0" <?= !$hsAutoConf && !$hsNegativePriceOnly ? 'selected' : '' ?>>PV-AUTO AUS</option>
                            <option value="2" <?= $hsNegativePriceOnly ? 'selected' : '' ?>>NUR BEI NEGATIVPREIS</option>
                        </select>
                    </form>
                    <form method="post" class="flex-grow-1">
                        <?= e3dcCsrfInput() ?>
                        <?php if ($manualFullActive): ?>
                            <button type="submit" name="hs_manual_auto" value="1" class="btn btn-outline-info btn-sm w-100 fw-bold">
                                <i class="fas fa-rotate-left me-1"></i> Vollgas aus / Auto
                            </button>
                        <?php elseif ($hsMode === 'global_off' || !cfgBool($conf['auto_mode'] ?? '1', true)): ?>
                            <span class="btn btn-secondary btn-sm w-100 disabled" aria-disabled="true">
                                Globale Automatik aus – Vollgas gesperrt
                            </span>
                        <?php else: ?>
                            <button type="submit" name="hs_manual_full" value="1" class="btn btn-outline-warning btn-sm w-100 fw-bold" title="Heizstab 2 Stunden mit voller Leistung. Bei Stromausfall (Inselbetrieb) pausiert Vollgas und läuft danach bis zum Ablauf weiter.">
                                <i class="fas fa-bolt me-1"></i> Vollgas 2h
                            </button>
                        <?php endif; ?>
                    </form>
                    <a href="<?= htmlspecialchars($wpConfigUrl, ENT_QUOTES) ?>" class="btn btn-sm btn-outline-secondary" title="Einstellungen" aria-label="Einstellungen">
                        <i class="fas fa-cog"></i>
                    </a>
                </div>

            <?php endif; // $hsSuccess ?>



        <?php elseif ($wpType == 6): // Nur Leistungsmessung über den E3DC-Leistungsmesser ?>
            <?php
                $pmData = is_array($data) ? $data : [];
                $pmValid = !empty($json['success']);
                $pmPowerW = $pmValid ? (int)($pmData['WP_Power'] ?? 0) : null;
                $pmIndex = $pmData['wp_pm_index'] ?? ($conf['wp_e3dc_pm_index'] ?? null);
                $pmAge = $json['age_s'] ?? null;
            ?>
            <div class="alert alert-info small py-2 mb-3">
                <i class="fas fa-gauge-high me-1"></i>
                Diese Wärmepumpe wird nur über den E3DC-Leistungsmesser<?= is_numeric($pmIndex) ? ' (PM-Index ' . (int)$pmIndex . ')' : '' ?> gemessen.
                Temperaturen, Betriebszustand und Steuerung stehen ohne Hersteller-Anbindung nicht zur Verfügung.
            </div>
            <?php if (!$pmValid): ?>
                <div class="alert alert-warning small py-2 mb-3">
                    <i class="fas fa-exclamation-triangle me-1"></i>
                    <?= htmlspecialchars((string)($json['error'] ?? 'Keine gültige Messung.')) ?>
                </div>
            <?php endif; ?>
            <div class="row g-2 mb-3">
                <div class="col-12 col-md-4">
                    <div class="p-2 bg-body-tertiary rounded border text-center h-100 d-flex flex-column justify-content-center">
                        <div class="small text-muted">Leistung</div>
                        <div class="fw-bold text-warning"><?= $pmPowerW !== null ? number_format($pmPowerW / 1000, 2, ',', '.') . ' kW' : '--' ?></div>
                        <div class="small text-muted" style="font-size:0.7rem;"><?= $pmAge !== null ? 'Messung vor ' . (int)$pmAge . ' s' : 'keine Messung' ?></div>
                    </div>
                </div>
                <?php foreach (['wp_p1' => 'L1', 'wp_p2' => 'L2', 'wp_p3' => 'L3'] as $pmKey => $pmLabel): ?>
                <div class="col-4 col-md-<?= $pmKey === 'wp_p3' ? '4' : '2' ?>">
                    <div class="p-2 bg-body-tertiary rounded border text-center h-100 d-flex flex-column justify-content-center">
                        <div class="small text-muted"><?= $pmLabel ?></div>
                        <div class="fw-bold"><?= ($pmValid && is_numeric($pmData[$pmKey] ?? null)) ? number_format((float)$pmData[$pmKey], 0, ',', '.') . ' W' : '--' ?></div>
                    </div>
                </div>
                <?php endforeach; ?>
            </div>

        <?php else: // Luxtronik / IDM ?>
            <?php if ($manualBoostMessage !== ''): ?>
                <?= $manualBoostMessage ?>
            <?php endif; ?>
            <?php if ($manualWwMessage !== ''): ?>
                <?= $manualWwMessage ?>
            <?php endif; ?>
            <?php if (!$success): ?>
                <?php if ($wpType == 4): ?>
                    <div class="alert <?= $stiebelLiveStatus === 'stale' ? 'alert-warning' : 'alert-danger' ?> d-flex align-items-center small py-2">
                        <i class="fas fa-exclamation-triangle me-2"></i>
                        <div>
                            <strong><?= $stiebelLiveStatus === 'stale' ? 'Stiebel-Livedaten veraltet' : 'Stiebel-Livedaten nicht verfügbar' ?></strong>
                            <div><?= htmlspecialchars((string)($error ?: 'Kein erfolgreicher Stiebel-Abruf innerhalb der letzten 150 Sekunden.')) ?></div>
                        </div>
                    </div>
                <?php else: ?>
                    <div class="alert alert-info d-flex align-items-center small py-2">
                        <i class="fas fa-spinner fa-spin me-2"></i> <strong>Wärmepumpe wird abgefragt...</strong>
                    </div>
                <?php endif; ?>
            <?php endif; ?>

            <?php if ($success): ?>
                <?php if ($wpType == 4): ?>
                <div class="alert alert-info small py-2 mb-3">
                    <i class="fas fa-shield-alt me-1"></i>
                    Stiebel ISG Live liest nur Messwerte. SG-Ready-Schreiben bleibt im Wärmepumpen-Manager separat abgesichert.
                </div>
                <?php else: ?>
                <div class="mb-3 d-flex gap-2">
                    <form method="post" class="flex-grow-1 d-flex gap-2">
                        <?= e3dcCsrfInput() ?>
                        <?php if ($manualBoostActive): ?>
                            <button type="submit" name="manual_boost" value="off" class="btn btn-danger btn-sm w-100 fw-bold"><i class="fas fa-hand-paper me-1"></i> BOOST STOPPEN</button>
                        <?php else: ?>
                            <button type="submit" name="manual_boost" value="on" class="btn btn-outline-warning btn-sm w-100 fw-bold"><i class="fas fa-bolt me-1"></i> BOOST (AKKU LEEREN)</button>
                        <?php endif; ?>

                        <?php if ($manualWwActive): ?>
                            <button type="submit" name="manual_ww" value="off" class="btn btn-danger btn-sm w-100 fw-bold"><i class="fas fa-stop me-1"></i> WW-SOFORT STOPPEN</button>
                        <?php else: ?>
                            <!-- Das Warmwasser-Button als zweites Element in der Flexbox -->
                            <button type="submit" name="manual_ww" value="on" class="btn btn-outline-danger btn-sm w-100 fw-bold" title="<?= htmlspecialchars('Warmwasser sofort für ' . $manualWwSofortDurationMin . ' Minuten auf die Boost-Solltemperatur (Nutzerbefehl, unabhängig von PV- und Speicherbudget; inkl. Zirkulation)') ?>"><i class="fas fa-hot-tub me-1"></i> 1x WARM WASSER</button>
                        <?php endif; ?>
                    </form>
                    <form method="post">
                        <?= e3dcCsrfInput() ?>
                        <?php if ($autoMode == 1): ?>
                            <button type="submit" name="toggle_auto_mode" value="0" class="btn btn-outline-success btn-sm h-100 fw-bold" title="Automatik und Auftrag sofort beenden. Ein laufender Verdichter läuft seine Mindestlaufzeit zu Ende.">
                                <i class="fas fa-check-circle me-1"></i> AUTO
                            </button>
                        <?php else: ?>
                            <button type="submit" name="toggle_auto_mode" value="1" class="btn btn-secondary btn-sm h-100 fw-bold" title="PV Überschuss-Automatik einschalten">
                                <i class="fas fa-pause-circle me-1"></i> AUTO AUS
                            </button>
                        <?php endif; ?>
                    </form>
                </div>
                <?php endif; ?>

                                <?php
                    // Anzeigelogik für den Kältespeicher
                    $khlSoll = floatval($conf['khl'] ?? $conf['kuehlsoll'] ?? 0);
                    if ($wpType == 1) {
                        $istKhlTemp = isset($data['Kaeltespeicher_Ist']) && !is_null($data['Kaeltespeicher_Ist']) ? $data['Kaeltespeicher_Ist'] : null;
                    } else {
                        $istKhlTemp = $data['Kaeltespeicher_Ist'] ?? $data['Kaeltespeicher_Temp'] ?? null;
                    }
                    $showKhl = ($khlSoll > 0 || !is_null($istKhlTemp));
                    $colClass = $showKhl ? 'row-cols-2 row-cols-md-5' : 'row-cols-2 row-cols-md-4';
                ?>
                <div class="row <?= $colClass ?> g-2 justify-content-center mb-3">
                    <div class="col text-center">
                        <div class="p-2 bg-body-tertiary rounded border h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted">Außen <span class="fw-normal">(Ist/Mittel)</span></div>
                            <?php
                                $a_ist = $data['Außentemperatur'] ?? ($data['Aussentemp'] ?? null);
                                $seasonFields = e3dcWpSeason($data, $conf, e3dcWpSeasonDecision());
                                $a_mittel_raw = $seasonFields['wp_season_temperature_source'] === 'mittel' ? $seasonFields['wp_season_temp'] : null;
                                $ist_sommer = $seasonFields['wp_season'] === 'summer';
                                $ist_winter = $seasonFields['wp_season'] === 'winter';
                            ?>
                            <div class="fw-bold"><?= fmtVal($a_ist, '°C') ?>
                                <span class="text-muted small fw-normal">/ <?= fmtVal($a_mittel_raw, '°C') ?></span>
                                <?php if ($ist_sommer): ?>
                                    <span class="badge bg-warning text-dark border border-warning" style="font-size:0.55rem; vertical-align: middle;" title="<?= htmlspecialchars($seasonFields['wp_season_hint'], ENT_QUOTES, 'UTF-8') ?>">SOMMER</span>
                                <?php elseif ($ist_winter): ?>
                                    <span class="badge bg-info text-dark border border-info" style="font-size:0.55rem; vertical-align: middle;" title="<?= htmlspecialchars($seasonFields['wp_season_hint'], ENT_QUOTES, 'UTF-8') ?>">WINTER</span>
                                <?php endif; ?>
                            </div>
                            <?php if ($outdoorSensor !== null): ?>
                            <div class="small text-muted" style="font-size:0.7rem;"><?= htmlspecialchars($outdoorSensor['text'], ENT_QUOTES, 'UTF-8') ?></div>
                            <?php endif; ?>
                        </div>
                    </div>
                    <div class="col text-center">
                        <div class="p-2 bg-body-tertiary rounded border h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted">Vorlauf <?php if ($wpType == 1): ?><span class="fw-normal">(Ist/Soll)</span><?php else: ?><span class="fw-normal">(Ist)</span><?php endif; ?></div>
                            <div class="fw-bold text-danger">
                                <?= fmtVal($data['Vorlauf_Ist'] ?? ($data['Vorlauf'] ?? null), '°C') ?>
                                <?php if ($wpType == 1): ?>
                                <span class="text-muted small fw-normal">/ <?= fmtVal($data['Vorlauf_Soll'] ?? ($data['Vorlauf-Soll'] ?? null), '°C') ?></span>
                                <?php endif; ?>
                            </div>
                        </div>
                    </div>
                    <div class="col text-center">
                        <div class="p-2 bg-body-tertiary rounded border h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted">Rücklauf <?php if ($wpType == 4): ?><span class="fw-normal">(Ist/HK-Soll)</span><?php elseif ($wpType != 1): ?><span class="fw-normal">(Ist/Soll)</span><?php endif; ?></div>
                            <div class="fw-bold text-info"><?= fmtVal($data['Ruecklauf_Ist'] ?? ($data['Rücklauf'] ?? null), '°C') ?>
                                <?php if ($wpType == 4): ?>
                                <span class="text-muted small fw-normal">/ <?= fmtVal($data['Heizkreis1_Soll'] ?? ($data['wp_heating_circuit_soll'] ?? null), '°C') ?></span>
                                <?php elseif ($wpType != 1): ?>
                                <span class="text-muted small fw-normal">/ <?= fmtVal($data['Ruecklauf_Soll'] ?? ($data['Rücklauf-Soll'] ?? null), '°C') ?></span>
                                <?php endif; ?>
                            </div>
                        </div>
                    </div>
                    <div class="col text-center">
                        <div class="p-2 bg-body-tertiary rounded border h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted">Warmwasser <span class="fw-normal">(Ist/Soll)</span></div>
                            <div class="fw-bold text-warning"><?= fmtVal($data['Warmwasser_Ist'] ?? ($data['Warmwasser-Ist'] ?? null), '°C') ?>
                                <span class="text-muted small fw-normal">/ <?= fmtVal($data['Warmwasser_Soll'] ?? ($data['Warmwasser-Soll'] ?? null), '°C') ?></span>
                            </div>
                        </div>
                    </div>
                    <?php if ($showKhl): ?>
                    <div class="col text-center">
                        <div class="p-2 bg-body-tertiary rounded border border-primary border-opacity-50 h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted">Kältespeicher <span class="fw-normal">(Ist<?= $khlSoll > 0 ? '/Soll' : '' ?>)</span></div>
                            <div class="fw-bold text-primary"><?= fmtVal($istKhlTemp, '°C') ?>
                                <?php if ($khlSoll > 0): ?>
                                <span class="text-muted small fw-normal">/ <?= number_format($khlSoll, 1, ',', '.') ?> °C</span>
                                <?php endif; ?>
                            </div>
                        </div>
                    </div>
                    <?php endif; ?>
                </div>

                <div class="row g-2 mb-3">
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted">Heizleistung<?= $heiz_kw_estimated ? ' <span class="fw-normal">(geschätzt)</span>' : '' ?></div>
                            <div class="fw-bold" title="<?= htmlspecialchars($heiz_kw_estimated ? $heiz_kw_estimate_title : '') ?>"><?= ($heiz_kw_estimated && $heiz_kw > 0 ? 'ca. ' : '') ?><?= fmtVal($heiz_kw, ' kW') ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted">Verbrauch</div>
                            <div class="fw-bold text-warning"><?= $wp_power_w === null ? 'unbekannt' : ((!empty($data['stiebel_power_estimated']) ? 'ca. ' : '') . number_format($wp_power_w / 1000, 2, ',', '.') . ' kW') ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100 d-flex flex-column justify-content-center">
                            <div class="small text-muted">COP</div>
                            <div class="fw-bold <?= $copColor ?>"><?= ($cop > 0) ? number_format($cop, 2, ',', '.') : '--' ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100 d-flex flex-column justify-content-center">
                            <?php if ($wpType == 1 && $idmJazValue > 0): // IDM: Gesamt-JAZ aus Config ?>
                                <div class="small text-muted">JAZ <span class="fw-normal text-muted" style="font-size:0.7rem;">(Gesamt)</span></div>
                                <?php $idmJazColor = e3dcHeatpumpCopColorClass($idmJazValue, $wpSourceType); ?>
                                <div class="fw-bold <?= $idmJazColor ?>" title="JAZ = <?= number_format($idmWGesamt, 0, ',', '.') ?> kWh Wärme / <?= number_format($idmETotalCfg, 0, ',', '.') ?> kWh Strom (idm_e_total in Config)">
                                    <?= number_format($idmJazValue, 2, ',', '.') ?>
                                </div>
                                <div class="small text-muted" style="font-size:0.65rem;"><?= number_format($idmWGesamt, 0, ',', '.') ?> kWh / <?= number_format($idmETotalCfg, 0, ',', '.') ?> kWh</div>
                            <?php elseif ($wpType == 1): ?>
                                <div class="small text-muted">JAZ <span class="fw-normal text-muted" style="font-size:0.7rem;">(Gesamt)</span></div>
                                <div class="text-muted small">-- </div>
                                <div class="small text-muted" style="font-size:0.65rem;">idm_e_total= in Config</div>
                            <?php else: ?>
                                <div class="small text-muted"><?= htmlspecialchars($jazLabel) ?> <span title="Gesamt-AZ (JAZ)">/ JAZ</span></div>
                                <?php $jazColor = e3dcHeatpumpCopColorClass($jaz, $wpSourceType); $gesamtColor = e3dcHeatpumpCopColorClass($gesamtJaz, $wpSourceType); ?>
                                <div class="fw-bold <?= $jazColor ?>" title="<?= htmlspecialchars($jazTitle) ?>">
                                    <?= ($jaz > 0 && $jaz <= 15) ? number_format($jaz, 2, ',', '.') : '--' ?>
                                    <span class="text-muted fw-normal small <?= $gesamtColor ?>">/ <?= ($gesamtJaz > 0 && $gesamtJaz <= 15) ? number_format($gesamtJaz, 2, ',', '.') : '--' ?></span>
                                </div>
                            <?php endif; ?>
                        </div>
                    </div>
                </div>

                <div class="row g-2 mb-3">
                    <div class="col-12 col-xl-7">
                        <h6 class="text-muted text-uppercase small fw-bold mb-2">Aktueller Status</h6>
                        <div class="p-2 bg-body-tertiary rounded border d-flex flex-wrap align-items-center gap-2" style="min-height: 46px;">
                            <?php if ($wpType === 0 && is_array($luxOperatingStage)): ?>
                                <?php if ($luxStageStatus === 'OK'): ?>
                                    <span class="badge <?= htmlspecialchars($luxStagePresentation[0]) ?>" title="<?= htmlspecialchars($luxStageTitle) ?>">
                                        <i class="fas <?= htmlspecialchars($luxStagePresentation[1]) ?> me-1"></i><?= htmlspecialchars($luxStageLabel) ?>
                                    </span>
                                    <?php if ($luxStageFrequencyLabel !== ''): ?>
                                        <span id="lux-stage-frequency" class="small text-muted"><?= htmlspecialchars($luxStageFrequencyLabel) ?></span>
                                    <?php endif; ?>
                                <?php else: ?>
                                    <span class="badge bg-secondary text-white" title="<?= htmlspecialchars($luxStageTitle ?: 'Frische typisierte Live-Evidenz fehlt') ?>">
                                        <i class="fas fa-circle-question me-1"></i>Status nicht belegt
                                    </span>
                                <?php endif; ?>
                            <?php elseif(!$stiebelCompressorKnown): ?>
                                <span class="badge bg-secondary">Verdichter unbekannt</span>
                            <?php elseif(!empty($data['stiebel_passive_cooling_active']) || !empty($data['Passive_Kuehlung_Aktiv']) || !empty($data['Passive_Kühlung_Aktiv'])): ?>
                                <span class="badge bg-primary" title="Passive Kühlung ohne Verdichter">
                                    <i class="fas fa-snowflake me-1"></i> Passive Kühlung
                                </span>
                            <?php elseif(!empty($data['Verdichter_Ein']) || !empty($data['Verdichter'])): ?>
                                <span class="badge bg-warning text-dark" title="Verdichter läuft">
                                    <i class="fas fa-sync fa-spin me-1"></i> Verdichter an
                                    <?php if(!empty($data['Freq_Ist']) && $data['Freq_Ist'] > 0): ?>
                                        (<?= round($data['Freq_Ist']) ?> Hz)
                                    <?php endif; ?>
                                </span>
                            <?php else: ?>
                                <span class="badge bg-secondary">Standby</span>
                            <?php endif; ?>

                            <?php
                                $baText = $data['Betriebszustand'] ?? null;
                                if (!$baText && isset($data['Betriebsart'])) {
                                    $bmMap = [0 => 'Heizen', 1 => 'Warmwasser', 2 => 'Schwimmbad', 3 => 'E-Sperre', 4 => 'Abtauen', 5 => 'Standby'];
                                    $baText = $bmMap[(int)$data['Betriebsart']] ?? null;
                                }
                                if (!$baText) $baText = '--';

                                $baClass = 'bg-secondary';
                                if (strpos($baText, 'Heiz') !== false) $baClass = 'bg-warning text-dark';
                                elseif (strpos($baText, 'Warmwasser') !== false) $baClass = 'bg-danger';
                                elseif (strpos($baText, 'Kühl') !== false) $baClass = 'bg-primary';
                                elseif (strpos($baText, 'Abtau') !== false) $baClass = 'bg-info text-dark';
                            ?>
                            <span class="badge <?= $baClass ?>"><?= htmlspecialchars($baText) ?></span>

                            <?php if (!empty($json['pv_pause_active'])): ?>
                                <?php
                                    $pauseOwner = (string)($json['pv_pause_owner'] ?? '');
                                    $pauseLabel = $pauseOwner === 'source_recovery_heatpump' ? 'Quell-Erholung' : 'PV-Pause';
                                    $pauseTitle = $wpType == 0
                                        ? 'Weiche Luxtronik SHI-Sollwertsperre aktiv; keine echte EVU-/SG-Ready-Sperre'
                                        : 'Wärmepumpen-Pause aktiv';
                                ?>
                                <span class="badge bg-danger" title="<?= htmlspecialchars($pauseTitle) ?>">
                                    <i class="fas fa-ban me-1"></i> <?= htmlspecialchars($pauseLabel) ?>
                                </span>
                            <?php elseif (!empty($json['boost_active'])): ?>
                                <span class="badge bg-success" title="PV-Überschuss aktiv (Smart Grid Vollgas)">
                                    <i class="fas fa-solid fa-fire-flame-curved me-1"></i> PV-Boost
                                </span>
                            <?php endif; ?>

                            <?php if ($manualWwSofortActive): ?>
                                <span class="badge bg-danger" title="<?= htmlspecialchars('Nutzerbefehl: SHI-Modus 1, Ziel ' . number_format((float)($manualWwSofort['target_c'] ?? 0), 1, ',', '.') . ' °C, unabhängig von PV- und Speicherbudget; Rücklesung ' . (!empty($manualWwSofort['readback_confirmed']) ? 'bestätigt' : 'ausstehend')) ?>">
                                    <i class="fas fa-hot-tub me-1"></i> WW-Sofort aktiv bis <?= date('H:i', (int)$manualWwSofortUntil) ?>
                                </span>
                            <?php elseif ($manualWwActive && $wpType != 0): ?>
                                <span class="badge bg-danger" title="Warmwasser-Timer überschrieben">
                                    <i class="fas fa-hot-tub me-1"></i> WW-Sofort Aktiv
                                </span>
                            <?php elseif ($manualWwActive): ?>
                                <span class="badge bg-warning text-dark" title="Der Wärmepumpen-Manager führt den Befehl gerade nicht aus (Automatik aus, manueller Wärmepumpen-Boost, Anlaufwartezeit, Schreibsperre oder Dienst nicht aktiv).">
                                    <i class="fas fa-hot-tub me-1"></i> WW-Sofort angefordert
                                </span>
                            <?php elseif ($manualWwSofortLastEvent === 'abort' && ($manualWwSofortNow - $manualWwSofortLastTs) < 6 * 3600): ?>
                                <span class="badge bg-secondary" title="<?= htmlspecialchars('WW-Sofort wurde beendet: ' . $manualWwSofortReason) ?>">
                                    <i class="fas fa-hot-tub me-1"></i> WW-Sofort abgebrochen <?= date('H:i', (int)$manualWwSofortLastTs) ?>: <?= htmlspecialchars($manualWwSofortReason) ?>
                                </span>
                            <?php elseif ($manualWwSofortLastEvent === 'end' && ($manualWwSofortNow - $manualWwSofortLastTs) < 3600): ?>
                                <span class="badge bg-transparent text-muted border border-secondary" title="Rückkehr in die Automatik">
                                    <i class="fas fa-hot-tub me-1"></i> WW-Sofort beendet <?= date('H:i', (int)$manualWwSofortLastTs) ?> (<?= htmlspecialchars($manualWwSofortReason) ?>)
                                </span>
                            <?php endif; ?>

                            <?php
                            $wwTimerEn = (int)($conf['ww_timer_enable'] ?? 0);
                            if ($wwTimerEn == 1):
                                $wwVon = floatval($conf['wwvon'] ?? 0);
                                $wwBis = floatval($conf['wwbis'] ?? 0);
                                $circVon = floatval($conf['ww_circ_von'] ?? 0);
                                $circBis = floatval($conf['ww_circ_bis'] ?? 0);

                                $nowDec = (float)date('G') + ((float)date('i') / 60.0);

                                $inWw = ($wwVon <= $wwBis) ? ($nowDec >= $wwVon && $nowDec < $wwBis) : ($nowDec >= $wwVon || $nowDec < $wwBis);
                                $wwPriceUntil = (is_array($json) && ($json['ww_price_window']['state'] ?? '') === 'waiting')
                                    ? (int)(($json['ww_price_window']['window_start_ts'] ?? 0) / 1000) : 0;
                                if ($wwPriceUntil > time()) $inWw = false;
                                $wwBadgeColor = $inWw ? 'bg-warning text-dark border border-warning' : 'bg-transparent text-muted border border-secondary';

                                $inCirc = ($circVon <= $circBis) ? ($nowDec >= $circVon && $nowDec < $circBis) : ($nowDec >= $circVon || $nowDec < $circBis);
                                $circOnMins = (int)($conf['ww_circ_on'] ?? 0);
                                $circOffMins = (int)($conf['ww_circ_off'] ?? 0);
                                if ($inCirc && ($circOnMins + $circOffMins) > 0) {
                                    $cycle = (date('H') * 60 + date('i')) % ($circOnMins + $circOffMins);
                                    if ($cycle >= $circOnMins) $inCirc = false; // In der Pause-Taktung
                                }
                                $circBadgeColor = $inCirc ? 'bg-info text-dark border border-info' : 'bg-transparent text-muted border border-secondary';
                            ?>
                                <span class="badge <?= $wwBadgeColor ?>" title="Warmwasser-Status (Timer">
                                    <i class="fas fa-hot-tub me-1"></i> WW: <?= fmtDecTime($wwVon) ?> - <?= fmtDecTime($wwBis) ?><?= $wwPriceUntil > time() ? ', wartet bis ' . date('H:i', $wwPriceUntil) . ' (negativer Börsenpreis)' : '' ?>
                                </span>
                                <?php $wwHeater = is_array($json) && is_array($json['ww_price_heater'] ?? null) ? $json['ww_price_heater'] : null;
                                if ($wwHeater !== null && ($wwHeater['phase'] ?? '') !== 'idle'): ?>
                                <span class="badge <?= ($wwHeater['phase'] ?? '') === 'fault' ? 'bg-danger' : 'bg-transparent text-muted border border-secondary' ?>" title="Heizstab für Warmwasser bei negativem Börsenpreis; Schreibvorgänge am Regler heute: <?= (int)($wwHeater['writes_today'] ?? 0) ?>, insgesamt: <?= (int)($wwHeater['writes_total'] ?? 0) ?>">
                                    <i class="fas fa-fire me-1"></i> <?= htmlspecialchars((string)($wwHeater['text'] ?? '')) ?>
                                </span>
                                <?php endif; ?>
                                <span class="badge <?= $circBadgeColor ?>" title="Zirkulations-Status (Timer, Taktung berücksichtigt)">
                                    <i class="fas fa-sync <?= $inCirc ? 'fa-spin' : '' ?> me-1"></i> Zirk: <?= fmtDecTime($circVon) ?> - <?= fmtDecTime($circBis) ?>
                                </span>
                            <?php endif; ?>
                        </div>
                    </div>

                    <div class="col-12 col-xl-5">
                        <h6 class="text-muted text-uppercase small fw-bold mb-2">Wärmequelle</h6>
                        <div class="p-2 bg-body-tertiary rounded border d-flex align-items-center" style="min-height: 46px;">
                            <div class="small w-100 text-muted">
                                <?php
                                    // Beschriftung aus der konfigurierten Wärmequelle; die Messwerte kommen je Gerät.
                                    $sourceKnown = ($wpSourceType !== 'auto');
                                    $sourceLabel = e3dcHeatSourceLabel($wpSourceType);
                                    $sourceIcon = $wpSourceType === 'air' ? 'fa-wind' : ($sourceKnown ? 'fa-water' : 'fa-thermometer-half');
                                ?>
                                <?php if ($wpType == 4): ?>
                                    <?php $sourceTemp = wpFirstVal($data, ['Quellentemperatur', 'Waermequelle_Temperatur', 'Wärmequelle_Temperatur'], null); ?>
                                    <div class="d-flex justify-content-between align-items-center">
                                        <span><i class="fas <?= $sourceIcon ?> me-1"></i> <?= $sourceKnown ? htmlspecialchars($sourceLabel) . ' (ISG)' : 'ISG Wärmequelle' ?></span>
                                        <span class="text-info"><?= fmtVal($sourceTemp, '°C') ?></span>
                                    </div>
                                <?php elseif ($wpType == 5): ?>
                                    <i class="fas <?= $sourceIcon ?> me-1"></i> <?= $sourceKnown ? htmlspecialchars($sourceLabel) : 'Dimplex/NWPM' ?> (Außen: <?= fmtVal(wpFirstVal($data, ['Außentemperatur', 'Aussentemp'], null), '°C') ?>)
                                <?php elseif ($wpType == 1): // IDM: kein Sole-Ein/Aus im Datensatz ?>
                                    <i class="fas <?= $sourceIcon ?> me-1"></i> <?= $wpSourceType === 'air' ? 'Luft/Wasser' : htmlspecialchars($sourceLabel) ?> (Außen: <?= fmtVal(wpFirstVal($data, ['Außentemperatur', 'Aussentemp'], '--'), '°C') ?><?php if (in_array($wpSourceType, ['air', 'auto'], true)): ?> | Zuluft: <?= fmtVal(wpFirstVal($data, ['Zuluft'], '--'), '°C') ?><?php endif; ?>)
                                <?php else: ?>
                                    <?php
                                        $soleEin = wpFirstVal($data, ['Sole_Ein', 'Wärmequelle-Ein', 'Waermequelle_Ein', 'Waermequelle-Ein', 'WQ_Eintritt', 'Zuluft'], wpFirstVal($data, ['Außentemperatur', 'Aussentemp'], '--'));
                                        $soleAus = wpFirstVal($data, ['Sole_Aus', 'Wärmequelle-Aus', 'Waermequelle_Aus', 'Waermequelle-Aus', 'WQ_Austritt'], '--');
                                    ?>
                                    <div class="d-flex justify-content-between align-items-center">
                                        <span><i class="fas <?= $sourceIcon ?> me-1"></i> <?= htmlspecialchars($sourceLabel) ?></span>
                                        <div>
                                            <span class="text-info">Ein: <?= fmtVal($soleEin, '°C') ?></span>
                                            <span class="text-primary ms-2">Aus: <?= fmtVal($soleAus, '°C') ?></span>
                                        </div>
                                    </div>
                                <?php endif; ?>
                            </div>
                        </div>
                    </div>
                </div>

                <h6 class="text-muted text-uppercase small fw-bold mb-2"><?= $wpType == 4 ? 'Stiebel ISG Live-Werte' : ($wpType == 5 ? 'Dimplex SG-Ready' : 'Modbus Set-Werte (Vorgaben)') ?></h6>
                <?php if ($wpType == 4): ?>
                <div class="row g-2 mb-3">
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">SG-Ready</div>
                            <div class="fw-bold text-info">SG <?= htmlspecialchars((string)($data['stiebel_sg_ready_state'] ?? ($status['SG_State'] ?? '--'))) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Betriebsart</div>
                            <div class="fw-bold"><?= htmlspecialchars((string)($data['stiebel_operating_mode_text'] ?? ($status['Operating_Mode_Text'] ?? '--'))) ?></div>
                            <div class="small text-muted">HK-Soll: <?= fmtVal($data['Heizkreis1_Soll'] ?? null, '°C') ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Verdichterdrehzahl</div>
                            <div class="fw-bold"><?= fmtVal($data['stiebel_compressor_hz'] ?? null, ' Hz') ?> <span class="text-muted small">/ <?= fmtVal($data['stiebel_compressor_percent'] ?? null, ' %') ?></span></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Leistungsquelle</div>
                            <?php
                                $stiebelPowerSourceRaw = (string)($data['stiebel_power_source'] ?? '--');
                                $stiebelPowerSourceLabel = $stiebelPowerSourceRaw;
                                if ($stiebelPowerSourceRaw === 'status_nominal_dhw') $stiebelPowerSourceLabel = 'WW';
                                elseif ($stiebelPowerSourceRaw === 'status_nominal_heating') $stiebelPowerSourceLabel = 'Heizen';
                                elseif ($stiebelPowerSourceRaw === 'passive_cooling_standby') $stiebelPowerSourceLabel = 'Passive Kühlung';
                                elseif ($stiebelPowerSourceRaw === 'standby') $stiebelPowerSourceLabel = 'Standby';
                            ?>
                            <div class="fw-bold small" title="<?= htmlspecialchars($stiebelPowerSourceRaw) ?>"><?= htmlspecialchars($stiebelPowerSourceLabel) ?></div>
                        </div>
                    </div>
                </div>
                <?php elseif ($wpType == 5): ?>
                <?php
                    $dimplexSgLive = $data['dimplex_sg_value'] ?? ($status['SG_Value'] ?? null);
                    $dimplexSgSet = $json['dimplex_sg_state'] ?? null;
                    $dimplexSgColor = $data['dimplex_sg_color'] ?? ($status['SG_Color'] ?? '--');
                    $dimplexSgText = $data['dimplex_sg_state'] ?? ($status['SG_State'] ?? '--');
                    $dimplexOperatingMode = $data['dimplex_operating_mode_text'] ?? ($data['Betriebsmodus'] ?? '--');
                    $dimplexHeatPowerW = $data['dimplex_heat_power_w'] ?? null;
                    $dimplexElectricPowerW = $data['dimplex_electric_power_w'] ?? ($data['Leistung_Verdichter_W'] ?? null);
                    $dimplexHeatPowerEstimated = !empty($data['dimplex_heat_power_estimated']);
                    $dimplexWpmSoftware = $data['dimplex_wpm_software'] ?? ($json['dimplex']['wpm_software'] ?? '--');
                    $dimplexPowerNote = $data['dimplex_power_note'] ?? null;
                    $dimplexCompressorText = isset($data['Verdichter_Ein']) ? (!empty($data['Verdichter_Ein']) ? 'Ein' : 'Aus') : 'unbekannt';
                    $dimplexCompressorSource = (($data['dimplex_compressor_source'] ?? '') === 'modbus_coil')
                        ? 'Ausgang Verdichter 1, Adresse ' . (string)($data['dimplex_compressor_coil_register'] ?? '--')
                        : (isset($data['Verdichter_Ein']) ? 'aus elektrischer Leistung' : '--');
                    $dimplexCompressorHours = $data['dimplex_compressor_hours'] ?? null;
                    $dimplexSgNote = $data['dimplex_sg_note'] ?? null;
                    $dimplexDiagNotes = array_filter([$dimplexSgNote, $dimplexPowerNote], fn($v) => is_string($v) && trim($v) !== '');
                ?>
                <div class="row g-2 mb-3">
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">SG Live</div>
                            <div class="fw-bold text-info"><?= htmlspecialchars((string)($dimplexSgLive ?? '--')) ?> · <?= htmlspecialchars((string)$dimplexSgColor) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Status</div>
                            <div class="fw-bold small"><?= htmlspecialchars((string)$dimplexSgText) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Betriebsmodus</div>
                            <div class="fw-bold small"><?= htmlspecialchars((string)$dimplexOperatingMode) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Elektr. Leistung</div>
                            <div class="fw-bold"><?= fmtVal($dimplexElectricPowerW, ' W') ?></div>
                            <div class="text-muted small">Roh <?= htmlspecialchars((string)($data['dimplex_electric_power_raw'] ?? '--')) ?> / PDU <?= htmlspecialchars((string)($data['dimplex_electric_power_address'] ?? '--')) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Wärmeleistung<?= $dimplexHeatPowerEstimated ? ' <span class="fw-normal">(geschätzt)</span>' : '' ?></div>
                            <div class="fw-bold"><?= $dimplexHeatPowerEstimated ? 'ca. ' : '' ?><?= fmtVal($dimplexHeatPowerW, ' W') ?></div>
                            <div class="text-muted small">Roh <?= htmlspecialchars((string)($data['dimplex_heat_power_raw'] ?? '--')) ?> / PDU <?= htmlspecialchars((string)($data['dimplex_heat_power_address'] ?? '--')) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Letzter Sollwert</div>
                            <div class="fw-bold"><?= htmlspecialchars((string)($dimplexSgSet ?? '--')) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Register</div>
                            <div class="fw-bold small"><?= htmlspecialchars((string)($json['dimplex_sg_register'] ?? ($data['dimplex_sg_register'] ?? '5167'))) ?> / PDU <?= htmlspecialchars((string)($json['dimplex_sg_address'] ?? ($data['dimplex_sg_address'] ?? '5166'))) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Verdichter</div>
                            <div class="fw-bold"><?= htmlspecialchars($dimplexCompressorText) ?></div>
                            <div class="text-muted small"><?= htmlspecialchars($dimplexCompressorSource) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">Betriebsstunden Verdichter</div>
                            <div class="fw-bold"><?= is_numeric($dimplexCompressorHours) ? number_format((float)$dimplexCompressorHours, 0, ',', '.') . ' h' : '--' ?></div>
                            <div class="text-muted small">Register <?= htmlspecialchars((string)($data['dimplex_compressor_hours_register'] ?? '--')) ?></div>
                        </div>
                    </div>
                    <div class="col-6 col-md-3">
                        <div class="p-2 bg-body-tertiary rounded border text-center h-100">
                            <div class="small text-muted">WPM Software</div>
                            <div class="fw-bold small"><?= htmlspecialchars((string)($dimplexWpmSoftware ?: '--')) ?></div>
                        </div>
                    </div>
                </div>
                <?php if (!empty($dimplexDiagNotes)): ?>
                <div class="alert alert-warning py-2 px-3 small">
                    <?= htmlspecialchars(implode(' ', $dimplexDiagNotes)) ?>
                </div>
                <?php endif; ?>
                <?php elseif ($wpType == 1): // IDM Layout ?>
                <?php
                    $extHz  = intval($json['idm_ext_hz']  ?? 0);
                    $extWw  = intval($json['idm_ext_ww']  ?? 0);
                    $extKhl = intval($json['idm_ext_khl'] ?? 0);
                    $idmCoolingOrigin = (string)($json['idm_cooling_origin'] ?? 'off');
                    $idmCoolingOriginLabel = 'Keine Kühlanforderung';
                    if ($idmCoolingOrigin === 'internal_control') $idmCoolingOriginLabel = 'iDM intern';
                    elseif ($idmCoolingOrigin === 'external_request') $idmCoolingOriginLabel = 'EMS extern';
                ?>
                <div class="row g-2 mb-3">
                    <div class="col-4">
                        <div class="p-2 bg-body-tertiary rounded border text-center <?= $extHz ? 'border-danger border-opacity-50' : '' ?>">
                            <div class="small text-muted mb-1"><i class="fas fa-fire me-1"></i>Heizung</div>
                            <span class="badge <?= $extHz  ? 'bg-danger'  : 'bg-secondary opacity-50' ?>" title="Externe Heizanforderung (Register 1710)">HZ=<?= $extHz ?></span>
                        </div>
                    </div>
                    <div class="col-4">
                        <div class="p-2 bg-body-tertiary rounded border text-center <?= $extWw ? 'border-warning border-opacity-50' : '' ?>">
                            <div class="small text-muted mb-1"><i class="fas fa-tint me-1"></i>Warmwasser</div>
                            <span class="badge <?= $extWw  ? 'bg-warning text-dark' : 'bg-secondary opacity-50' ?>" title="Externe WW-Anforderung (Register 1712)">WW=<?= $extWw ?></span>
                        </div>
                    </div>
                    <div class="col-4">
                        <div class="p-2 bg-body-tertiary rounded border text-center <?= $extKhl ? 'border-primary border-opacity-50' : '' ?>">
                            <div class="small text-muted mb-1"><i class="fas fa-snowflake me-1"></i>Kühlung</div>
                            <span class="badge <?= $extKhl ? 'bg-primary' : 'bg-secondary opacity-50' ?>" title="Externe Kühlanforderung (Register 1711)">KHL=<?= $extKhl ?></span>
                            <div class="small text-muted mt-1" title="Herkunft der aktuellen iDM-Kühlung bzw. Kühlanforderung"><?= htmlspecialchars($idmCoolingOriginLabel) ?></div>
                        </div>
                    </div>
                </div>
                <?php else: // Luxtronik Layout ?>
                <div class="row g-2 mb-3">
                    <div class="col-6">
                        <div class="p-2 bg-body-tertiary rounded border text-center">
                            <div class="small text-muted">Heizung (Modus / Soll)</div>
                            <div class="fw-bold text-danger"><?= htmlspecialchars($data['Modus Heizen'] ?? '--') ?> / <?= fmtVal($data['Sollwert Heizen'] ?? ($data['Heizung_Temperatur_Soll'] ?? '--'), ' °C') ?></div>
                        </div>
                    </div>
                    <div class="col-6">
                        <div class="p-2 bg-body-tertiary rounded border text-center">
                            <div class="small text-muted">Warmwasser (Modus / Soll)</div>
                            <div class="fw-bold text-warning"><?= htmlspecialchars($data['Modus Warmw.'] ?? '--') ?> / <?= fmtVal($data['Sollwert Warmw.'] ?? ($data['Warmwasser_Temperatur_Soll'] ?? '--'), ' °C') ?></div>
                        </div>
                    </div>
                </div>
                <?php endif; ?>
        <?php endif; ?>
        <?php endif; // isChargingOnly / wpType2 / WP ?>

        <div class="d-flex justify-content-between align-items-center mt-3 pt-2 border-top">
            <span class="small text-muted"><i class="fas fa-robot me-1"></i> <?= htmlspecialchars($displayServiceLabel) ?>: <span class="badge <?= $displayServiceRunning ? 'bg-success' : 'bg-danger' ?>"><?= strtoupper($displayServiceStatus) ?></span></span>
            <div class="d-flex gap-2">
                <a href="<?= htmlspecialchars($wpConfigUrl, ENT_QUOTES) ?>" class="btn btn-sm btn-outline-secondary" title="Einstellungen" aria-label="Einstellungen"><i class="fas fa-cog"></i></a>
                <?php if ($wpType !== 6 || $isHeaterPage): // Beim Leistungsmesser gibt es keinen eigenen WP-Dienst; die Heizstab-Seite behält ihren Neustart ?>
                <form method="post"><?= e3dcCsrfInput() ?><button type="submit" name="restart_manager" class="btn btn-sm btn-outline-info"><i class="fas fa-sync-alt"></i></button></form>
                <?php endif; ?>
            </div>
        </div>
    </div>
</div>



<?= renderE3dcModalThemeStyles() ?>
<!-- Dialog für das Energy-Manager-Protokoll -->
<div class="modal fade" id="energyManagerLogModal" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-lg modal-dialog-scrollable">
        <div class="modal-content bg-body-secondary text-body border-secondary">
            <div class="modal-header border-secondary">
                <h5 class="modal-title"><i class="fas fa-robot me-2"></i>Energy Manager Log</h5>
                <button type="button" class="btn-close e3dc-modal-close" data-bs-dismiss="modal" aria-label="Schließen"></button>
            </div>
            <div class="modal-body e3dc-log-body p-2">
                <pre id="energy-manager-log-content" class="e3dc-log-pre">Lade Protokoll...</pre>
            </div>
            <div class="modal-footer border-secondary">
                <button type="button" class="btn btn-secondary w-100" data-bs-dismiss="modal">Schließen</button>
            </div>
        </div>
    </div>
</div>

<script>
// Funktion zum automatischen Neuladen der Daten
function refreshLuxtronik() {
    // Eine geöffnete Auswahl nicht wegladen: vor dem Abruf und vor dem Einsetzen prüfen.
    const auswahlOffen = () => document.activeElement?.tagName === 'SELECT';
    if (auswahlOffen()) return;

    // Wir suchen das Element mit der ID 'luxtronik-card'
    // Hinweis: Du musst deiner ersten <div class="card..."> die ID 'luxtronik-card' geben!
    const container = document.getElementById('luxtronik-card');
    if (!container) return;

    // Wir laden einfach den Inhalt der aktuellen Seite neu und extrahieren die Karte
    let url = new URL(window.location.href);
    url.searchParams.set('t', Date.now());

    fetch(url)
        .then(response => response.text())
        .then(html => {
            if (auswahlOffen()) return;
            const parser = new DOMParser();
            const doc = parser.parseFromString(html, 'text/html');
            const newContent = doc.getElementById('luxtronik-card').innerHTML;
            container.innerHTML = newContent;
            console.log("Luxtronik Daten aktualisiert: " + new Date().toLocaleTimeString());
        })
        .catch(err => console.warn('Update fehlgeschlagen:', err));
}

function showEnergyManagerLog() {
    const modal = new bootstrap.Modal(document.getElementById('energyManagerLogModal'));
    modal.show();
    document.getElementById('energy-manager-log-content').innerText = 'Lade Protokoll...';

    // Die Aktion wird von index.php oder mobile.php verarbeitet, je nachdem, wo waermepumpe.php eingebunden ist.
    // Wir nutzen einen relativen Pfad, der im aktuellen Kontext funktioniert.
    fetch('?action=get_energy_manager_log')
        .then(r => r.text())
        .then(text => {
            // Zeilen umkehren, damit die neuesten Einträge oben stehen
            // (Split am Zeilenumbruch -> Array umdrehen -> Join)
            const reversedText = text.trim().split('\n').reverse().join('\n');
            document.getElementById('energy-manager-log-content').innerText = reversedText;
        })
        .catch(e => {
            document.getElementById('energy-manager-log-content').innerText = 'Fehler beim Laden des Protokolls.';
        });
}

// Alle 15 Sekunden aktualisieren
setInterval(refreshLuxtronik, 2000);
</script>
