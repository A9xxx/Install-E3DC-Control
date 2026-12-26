<?php
require_once __DIR__ . '/helpers.php';
requireDashboardReadAuth(true);
header('Content-Type: application/json');
date_default_timezone_set('Europe/Berlin');

$hours = isset($_GET['hours']) ? (float)$_GET['hours'] : 6.0;
$historyFile = '/var/www/html/ramdisk/live_history.txt';
$isArchive = false;
$wpTypeCfg = 0;
$cfg = null;
$cfgFile = '/var/www/html/data/e3dc_v4.json';
if (file_exists($cfgFile)) {
    $cfg = @json_decode(@file_get_contents($cfgFile), true);
    if (is_array($cfg)) {
        $wpTypeCfg = (int)($cfg['wp_type'] ?? 0);
    }
}

if (!empty($_GET['file']) && preg_match('/^history_\d{4}-\d{2}-\d{2}\.txt$/', $_GET['file'])) {
    $historyFile = '/var/www/html/data/history_backups/' . basename($_GET['file']);
    $isArchive = true;
}

if (!file_exists($historyFile)) {
    echo json_encode(['error' => 'No data']);
    exit;
}

$cutoff = $isArchive ? 0 : (time() - ($hours * 3600));
$lines = file($historyFile, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);

$data = [
    'labels' => [], 'timestamps' => [], 'pv' => [], 'home' => [], 'home_including_wallbox' => [], 'bat' => [],
    'grid' => [], 'wb' => [], 'wb2' => [], 'wp' => [], 'hs' => [], 'climate' => [], 'soc' => [], 'price' => [],
    'pv_total_w' => [], 'pv_e3dc_w' => [], 'pv_external_w' => [],
    'dc0_w' => [], 'dc1_w' => [], 'grid_p1' => [], 'grid_p2' => [], 'grid_p3' => [],
    'ac_total' => [], 'wb_p1' => [], 'wb_p2' => [], 'wb_p3' => [],
    'wb2_p1' => [], 'wb2_p2' => [], 'wb2_p3' => [], 'bat_v' => [], 'bat_a' => [],
    'bat1_v' => [], 'bat1_a' => [], 'wp_vl' => [], 'wp_rl' => [], 'wp_ww' => [], 'wp_at' => [],
    'wp_kaelte' => [], 'wp_kaelte_soll' => [], 'wp_freq' => [],
    // Zusatzwechselrichter (Direktlesung) – Phasen, DC und drei MPPT-Spalten
    'ext_pv_p1' => [], 'ext_pv_p2' => [], 'ext_pv_p3' => [], 'ext_pv_dc_w' => [], 'ext_mppt1_w' => [], 'ext_mppt2_w' => [], 'ext_mppt3_w' => []
];
// Spalte im Chart => Schlüssel in live_history.txt; gemittelt nur aus Zeilen mit Wert (ältere Zeilen ohne Spalte: null).
$extInverterChartColumns = [
    'ext_pv_p1' => 'ext_pv_p1_w', 'ext_pv_p2' => 'ext_pv_p2_w', 'ext_pv_p3' => 'ext_pv_p3_w', 'ext_pv_dc_w' => 'ext_pv_dc_w',
    'ext_mppt1_w' => 'ext_mppt1_w', 'ext_mppt2_w' => 'ext_mppt2_w', 'ext_mppt3_w' => 'ext_mppt3_w',
];

function e3dc_chart_optional_float($value) {
    if ($value === null || $value === '' || !is_numeric($value)) return null;
    return (float)$value;
}

function e3dc_chart_bool_or_null($value) {
    if ($value === null || $value === '') return null;
    if (is_bool($value)) return $value;
    $normalized = strtolower(trim((string)$value));
    if (in_array($normalized, ['1', 'true', 'yes', 'on'], true)) return true;
    if (in_array($normalized, ['0', 'false', 'no', 'off'], true)) return false;
    return null;
}

// Luxtronik-Daten vorab laden für zeitlichen Abgleich
$luxData = [];
function e3dc_chart_load_luxtronik_file($path, $cutoff, &$luxData, $tailLimit = null) {
    if (!file_exists($path)) return;
    $luxLines = @file($path, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
    if (!is_array($luxLines)) return;
    if ($tailLimit !== null) {
        $luxLines = array_slice($luxLines, -1 * max(1, (int)$tailLimit));
    }
    foreach ($luxLines as $ll) {
        $ld = json_decode($ll, true);
        if ($ld && isset($ld['ts'])) {
            $ts = strtotime($ld['ts']);
            if ($ts !== false && ($cutoff <= 0 || $ts >= $cutoff - 300)) {
                $luxData[$ts] = $ld['data'] ?? [];
            }
        }
    }
}

$luxArchiveDir = '/var/www/html/data/luxtronik_archive';
if ($isArchive && !empty($_GET['file']) && preg_match('/^history_(\d{4}-\d{2}-\d{2})\.txt$/', $_GET['file'], $m)) {
    e3dc_chart_load_luxtronik_file($luxArchiveDir . '/luxtronik_' . $m[1] . '.json', 0, $luxData);
} elseif (!$isArchive && $cutoff > 0) {
    $startDay = strtotime(date('Y-m-d 00:00:00', (int)max(0, $cutoff - 300)));
    $endDay = strtotime(date('Y-m-d 00:00:00', time()));
    if ($startDay !== false && $endDay !== false) {
        for ($day = $startDay; $day <= $endDay; ) {
            e3dc_chart_load_luxtronik_file($luxArchiveDir . '/luxtronik_' . date('Y-m-d', $day) . '.json', $cutoff, $luxData);
            $nextDay = strtotime('+1 day', $day);
            if ($nextDay === false || $nextDay <= $day) break;
            $day = $nextDay;
        }
    }
}

$luxFile = '/var/www/html/ramdisk/luxtronik_history.json';
e3dc_chart_load_luxtronik_file($luxFile, $cutoff, $luxData, 3000); // RAM schonen, Live-Puffer gewinnt
ksort($luxData);
$luxTimestamps = array_keys($luxData);
$luxCount = count($luxTimestamps);
$luxIndex = 0;
$lastLd = null;

$totalLines = count($lines);
$bucketSize = 900; // 15 Minuten in Sekunden (900s)

$buckets = [];
$farmStringKeys = [];
$pricePeriods = [];

$ecoScoreFile = '/var/www/html/ramdisk/eco_score.json';
$ecoScores = [];
if (file_exists($ecoScoreFile)) {
    $loadedEcoScores = @json_decode(file_get_contents($ecoScoreFile), true);
    if (!empty($loadedEcoScores) && is_array($loadedEcoScores)) {
        $ecoScores = $loadedEcoScores;
    }
}

function e3dc_chart_price_for_ts_ms($ecoScores, $tsMs) {
    if (empty($ecoScores) || !is_array($ecoScores)) {
        return null;
    }
    foreach ($ecoScores as $score) {
        if (!is_array($score)
            || !isset($score['start_timestamp'])
            || !isset($score['end_timestamp'])
            || !isset($score['billing_price'])) {
            continue;
        }
        if ($tsMs >= $score['start_timestamp'] && $tsMs < $score['end_timestamp']) {
            return round((float)$score['billing_price'], 2);
        }
    }
    return null;
}

function e3dc_chart_normalize_price_slots(&$prices, $bucketTimestamps, $slotSeconds = 900) {
    if (empty($prices) || empty($bucketTimestamps)) {
        return;
    }
    $slots = [];
    foreach ($bucketTimestamps as $idx => $ts) {
        if (!array_key_exists($idx, $prices) || $prices[$idx] === null) {
            continue;
        }
        $slotStart = (int)(floor(((int)$ts) / $slotSeconds) * $slotSeconds);
        $key = number_format((float)$prices[$idx], 2, '.', '');
        if (!isset($slots[$slotStart])) {
            $slots[$slotStart] = ['indices' => [], 'counts' => [], 'last' => $key];
        }
        $slots[$slotStart]['indices'][] = $idx;
        $slots[$slotStart]['counts'][$key] = ($slots[$slotStart]['counts'][$key] ?? 0) + 1;
        $slots[$slotStart]['last'] = $key;
    }
    foreach ($slots as $slot) {
        if (empty($slot['indices']) || empty($slot['counts'])) {
            continue;
        }
        $selected = $slot['last'];
        $bestCount = -1;
        foreach ($slot['counts'] as $value => $count) {
            if ($count > $bestCount || ($count === $bestCount && $value === $slot['last'])) {
                $selected = $value;
                $bestCount = $count;
            }
        }
        $selectedFloat = round((float)$selected, 2);
        foreach ($slot['indices'] as $idx) {
            $prices[$idx] = $selectedFloat;
        }
    }
}

// Wallbox-Spalten: je Bündel zählt nur eine Zeile mit gültigem Wert (eigener Zähler je Spalte).
$wallboxChartKeys = ['wb', 'wb2', 'wb_p1', 'wb_p2', 'wb_p3', 'wb2_p1', 'wb2_p2', 'wb2_p3'];
$previousHistoryTs = null;
$previousHistoryRow = null;
foreach ($lines as $line) {
    $d = json_decode($line, true);
    if (!$d || !isset($d['ts'])) continue;

    $ts = strtotime($d['ts']);
    // Preise nach ihrer echten Viertelstunde sammeln, unabhängig von der Leistungsbündelung.
    $historyPrice = e3dc_chart_optional_float($d['price_ct'] ?? null);
    if ($ts !== false && $historyPrice !== null) {
        $pricePeriod = (int)(floor($ts / $bucketSize) * $bucketSize);
        if (!isset($pricePeriods[$pricePeriod])) {
            $pricePeriods[$pricePeriod] = ['sum' => 0.0, 'count' => 0];
        }
        $pricePeriods[$pricePeriod]['sum'] += $historyPrice;
        $pricePeriods[$pricePeriod]['count']++;
    }
    if ($ts < $cutoff) continue;
    // Messlücke wie in der Tagesstatistik: Erst eine Unterbrechung über 5 Minuten leert das Bündel.
    $missingInterval = $previousHistoryTs !== null
        && (e3dcMarkedWallboxHistory($d) || e3dcMarkedWallboxHistory($previousHistoryRow))
        && ($ts - $previousHistoryTs >= e3dcHistoryIntervalLimit($previousHistoryRow, $d) || $ts <= $previousHistoryTs);
    $previousHistoryTs = $ts;
    $previousHistoryRow = $d;
    
    // Finde den passenden Luxtronik-Eintrag (nächstgelegener Zeitstempel)
    while ($luxIndex < $luxCount && $luxTimestamps[$luxIndex] <= $ts + 60) {
        $lastLd = $luxData[$luxTimestamps[$luxIndex]];
        $luxIndex++;
    }

    // Dynamisches Intervall bestimmen
    $intervalMin = 15;
    if ($hours <= 6) $intervalMin = 2;       // 6h: Alle 2 Min
    elseif ($hours <= 12) $intervalMin = 5;  // 12h: Alle 5 Min
    elseif ($hours <= 24) $intervalMin = 10; // 24h: Alle 10 Min
    // sonst 15 Minuten
    
    // Zeit auf Bucket-Größe runden
    $min = (int)date('i', $ts);
    $mRound = round($min / $intervalMin) * $intervalMin;
    $tsRounded = $ts - ($min * 60) + ($mRound * 60);
    // Sekunden nullen
    $tsRounded = $tsRounded - ($tsRounded % 60);

    if (!isset($buckets[$tsRounded])) {
        $buckets[$tsRounded] = [
            'count' => 0, 'pv' => 0, 'home_raw' => 0, 'home' => 0, 'bat' => 0, 
            'grid' => 0, 'wb' => 0, 'wb2' => 0, 'wp' => 0, 'hs' => 0, 'climate' => 0, 'soc' => 0,
            'pv_total_w' => 0, 'pv_e3dc_w' => 0, 'pv_external_w' => 0,
            'dc0_w' => 0, 'dc1_w' => 0, 'grid_p1' => 0, 'grid_p2' => 0, 'grid_p3' => 0, 'grid_p_cnt' => 0,
            'ac_total' => 0, 'wb_p1' => 0, 'wb_p2' => 0, 'wb_p3' => 0,
            'wb2_p1' => 0, 'wb2_p2' => 0, 'wb2_p3' => 0,
            'bat_v' => 0, 'bat_a' => 0, 'bat1_v' => 0, 'bat1_a' => 0,
            'wp_vl' => 0, 'wp_rl' => 0, 'wp_ww' => 0, 'wp_at' => 0, 'wp_kaelte' => 0,
            'wp_kaelte_soll' => 0, 'wp_freq' => 0,
            'wp_vl_cnt' => 0, 'wp_rl_cnt' => 0, 'wp_ww_cnt' => 0, 'wp_at_cnt' => 0, 'wp_freq_cnt' => 0,
            'b1_cnt' => 0, 'wp_cnt' => 0, 'wp_power_cnt' => 0, 'wp_kaelte_cnt' => 0, 'wp_kaelte_soll_cnt' => 0,
            'eco_score' => 0, 'eco_cnt' => 0, 'index' => 0, 'index_cnt' => 0,
            // Lücken (null) sind keine Proben: je Messgröße nur Zeilen mit Wert mitteln.
            'pv_cnt' => 0, 'home_cnt' => 0, 'bat_cnt' => 0, 'grid_cnt' => 0, 'soc_cnt' => 0
        ];
        foreach ($extInverterChartColumns as $extCol => $_extKey) { $buckets[$tsRounded][$extCol] = 0; $buckets[$tsRounded][$extCol . '_cnt'] = 0; }
        foreach ($wallboxChartKeys as $key) $buckets[$tsRounded][$key . '_cnt'] = 0;
    }

    $b = &$buckets[$tsRounded];
    $b['count']++;

    $pvValue = e3dc_chart_optional_float($d['pv'] ?? null);
    $pvTotal = e3dc_chart_optional_float($d['pv_total_w'] ?? null);
    if ($pvTotal === null) $pvTotal = $pvValue;
    if ($pvValue === null) $pvValue = $pvTotal;
    if ($pvTotal !== null) {
        $pvExternal = isset($d['pv_external_w']) ? max(0.0, (float)$d['pv_external_w']) : 0.0;
        $pvExternal = min($pvExternal, max(0.0, $pvTotal));
        $pvE3dc = isset($d['pv_e3dc_w']) ? max(0.0, (float)$d['pv_e3dc_w']) : max(0.0, $pvTotal - $pvExternal);
        $b['pv'] += $pvValue;
        $b['pv_total_w'] += $pvTotal;
        $b['pv_e3dc_w'] += $pvE3dc;
        $b['pv_external_w'] += $pvExternal;
        $b['pv_cnt']++;
    }

    $homeRaw = e3dc_chart_optional_float($d['home_raw'] ?? null);
    if ($homeRaw === null) $homeRaw = e3dc_chart_optional_float($d['home'] ?? null);
    $wp = e3dc_chart_optional_float($d['wp'] ?? null);
    if (array_key_exists('wp_power_valid', $d) && $d['wp_power_valid'] === false) $wp = null;
    $hs = isset($d['hs']) ? $d['hs'] : (isset($d['hs_power']) ? $d['hs_power'] : 0);
    $climate = isset($d['climate']) ? $d['climate'] : (isset($d['climate_power_w']) ? $d['climate_power_w'] : 0);
    $climateUnknown = array_key_exists('climate_power_valid', $d) && (!$d['climate_power_valid']
        || !isset($d['climate']) || !is_numeric($d['climate']) || !is_finite((float)$d['climate']));
    $climate = max(0, is_numeric($climate) ? (float)$climate : 0);
    if ($climateUnknown) $b['climate_unknown'] = true;
    if (isset($d['climate_meters'])) {
        $b['climate_dual'] = true;
        foreach ($d['climate_meters'] as $m) {
            $id = $m['id'] ?? '';
            if (!in_array($id, ['meter1', 'meter2'], true)) continue;
            if (!isset($b['climate_meters'][$id])) $b['climate_meters'][$id] = ['name' => $m['name'], 'sum' => 0, 'count' => 0, 'valid' => true];
            $item = &$b['climate_meters'][$id];
            $item['count']++;
            $item['valid'] = $item['valid'] && !empty($m['power_valid']) && isset($m['power_w']) && is_numeric($m['power_w']);
            $item['sum'] += $m['power_w'] ?? 0;
            $item['daily_kwh'] = $m['daily_kwh'] ?? null;
            $item['energy_valid'] = !empty($m['energy_valid']);
            unset($item);
        }
    }
    $d = e3dcWallboxMeasureHistoryDisplay($d);
    $markedWallbox = ($d['wallbox_history_version'] ?? null) === 1;
    if ($markedWallbox) {
        foreach (['wb', 'wb2'] as $prefix) {
            $d[$prefix] = e3dcMarkedHistoryWallboxPower($d, $prefix);
            foreach ([1, 2, 3] as $phase) {
                if (($d[$prefix . '_measurement']['known']['phase_power_l' . $phase . '_w'] ?? null) !== true) $d[$prefix . '_p' . $phase] = null;
            }
        }
    }
    if ($missingInterval) {
        $b['home_unknown'] = true;
        foreach ($wallboxChartKeys as $key) $b[$key . '_unknown'] = true;
    }
    // Eine Zeile ohne gültigen Wallbox-Wert zählt für diese Spalte nicht mit (unbekannt ist nie 0);
    // die gültigen Zeilen desselben Bündels bleiben sichtbar.
    foreach ($wallboxChartKeys as $key) {
        $wallboxValue = $markedWallbox ? e3dc_chart_optional_float($d[$key] ?? null) : ($d[$key] ?? 0);
        if (in_array($key, ['wb', 'wb2'], true) && array_key_exists($key, $d) && $d[$key] === null
            && !empty($d[$key . '_measure_only_reason'])) $wallboxValue = null;
        if ($wallboxValue !== null) { $b[$key] += $wallboxValue; $b[$key . '_cnt']++; }
    }
    $wb = $markedWallbox ? e3dc_chart_optional_float($d['wb'] ?? null) : ($d['wb'] ?? 0);
    $wb2 = $markedWallbox ? e3dc_chart_optional_float($d['wb2'] ?? null) : ($d['wb2'] ?? 0);
    // Die History-Spalte wp enthält den Heizstab; hs ist nur dessen Diagnoseanteil.
    $heatPowerForHome = max(0, $wp, $hs);
    if ($wpTypeCfg === 2) {
        $wp = $wp !== null ? 0 : null;
    }
    $externalWbLoad = 0;
    if (!$markedWallbox && (!empty($d['is_external_wb']) || (($d['wb_source'] ?? '') === 'mqtt_ha'))) {
        $externalWbLoad += max(0, $wb);
    }
    if (!$markedWallbox && (!empty($d['is_external_wb2']) || (($d['wb2_source'] ?? '') === 'mqtt_ha'))) {
        $externalWbLoad += max(0, $wb2);
    }
    if ($markedWallbox) {
        // Der Erzeuger hat die Rollen bereits berücksichtigt. Kein zweiter Abzug.
        $pure = e3dcCleanHistoryHomePower($d);
        if ($pure !== null) { $b['home'] += $pure; $b['home_cnt']++; }
        if (!empty($d['house_includes_unknown_wallbox']) && isset($d['home'])) {
            $b['home_including_wallbox'] = ($b['home_including_wallbox'] ?? 0) + $d['home'];
            $b['home_including_wallbox_cnt'] = ($b['home_including_wallbox_cnt'] ?? 0) + 1;
        }
    } elseif ($homeRaw !== null) { $b['home'] += max(0, $homeRaw - $heatPowerForHome - $climate - $externalWbLoad); $b['home_cnt']++; }

    $bat = e3dc_chart_optional_float($d['bat'] ?? null);
    if ($bat !== null) { $b['bat'] += $bat; $b['bat_cnt']++; }
    $grid = e3dc_chart_optional_float($d['grid'] ?? null);
    if ($grid !== null) { $b['grid'] += $grid; $b['grid_cnt']++; }
    if ($wp !== null) { $b['wp'] += $wp; $b['wp_power_cnt']++; }
    $b['hs'] += $hs;
    $b['climate'] += $climate;
    $soc = e3dc_chart_optional_float($d['soc'] ?? null);
    if ($soc !== null) { $b['soc'] += $soc; $b['soc_cnt']++; }
    
    if (isset($d['optimization_score'])) { $b['eco_score'] += $d['optimization_score']; $b['eco_cnt']++; }
    $index = e3dcBoersenpreisIndex($cfg, $d['pure_eco_score'] ?? null);
    if ($index !== null) { $b['index'] += $index; $b['index_cnt']++; }
    
    $b['dc0_w'] += isset($d['dc0_w']) ? $d['dc0_w'] : 0;
    $b['dc1_w'] += isset($d['dc1_w']) ? $d['dc1_w'] : 0;
    $gridPhaseValues = [
        e3dc_chart_optional_float($d['grid_p1'] ?? null),
        e3dc_chart_optional_float($d['grid_p2'] ?? null),
        e3dc_chart_optional_float($d['grid_p3'] ?? null),
    ];
    $gridPhaseComplete = $gridPhaseValues[0] !== null && $gridPhaseValues[1] !== null && $gridPhaseValues[2] !== null;
    $gridPmAvailable = e3dc_chart_bool_or_null($d['grid_pm_available'] ?? null);
    $gridPhaseHasSignal = $gridPhaseComplete && (abs($gridPhaseValues[0]) + abs($gridPhaseValues[1]) + abs($gridPhaseValues[2]) > 0.1);
    $gridPhaseUsable = $gridPhaseComplete && (($gridPmAvailable === true) || ($gridPmAvailable === null && $gridPhaseHasSignal));
    if ($gridPhaseUsable) {
        $b['grid_p1'] += $gridPhaseValues[0];
        $b['grid_p2'] += $gridPhaseValues[1];
        $b['grid_p3'] += $gridPhaseValues[2];
        $b['grid_p_cnt']++;
    }
    $b['ac_total'] += (isset($d['ac0_w']) ? $d['ac0_w'] : 0) + (isset($d['ac1_w']) ? $d['ac1_w'] : 0) + (isset($d['ac2_w']) ? $d['ac2_w'] : 0);
    $b['bat_v'] += isset($d['bat_v']) ? $d['bat_v'] : 0;
    $b['bat_a'] += isset($d['bat_a']) ? $d['bat_a'] : 0;
    
    if (!empty($d['bat1_v'])) { $b['bat1_v'] += $d['bat1_v']; $b['bat1_a'] += $d['bat1_a']; $b['b1_cnt']++; }
    foreach ($extInverterChartColumns as $extCol => $extKey) {
        $extValue = e3dc_chart_optional_float($d[$extKey] ?? null);
        if ($extValue !== null) { $b[$extCol] += $extValue; $b[$extCol . '_cnt']++; }
    }
    // Strings der Farmgeräte: je Gerät und String nur Zeilen mit Wert mitteln.
    foreach (is_array($d['farm_strings_w'] ?? null) ? $d['farm_strings_w'] : [] as $farmSlot => $farmValues) {
        foreach (is_array($farmValues) ? array_values($farmValues) : [] as $farmIndex => $farmRaw) {
            $farmValue = e3dc_chart_optional_float($farmRaw);
            if ($farmValue === null) continue;
            $b['farm_strings'][$farmSlot][$farmIndex + 1][] = $farmValue;
            $farmStringKeys[$farmSlot][$farmIndex + 1] = true;
        }
    }

    $khl = null;
    foreach (['wp_kaelte_temp', 'Kaeltespeicher_Ist', 'Kaeltespeicher_Temp', 'Kältespeicher_Ist'] as $khlKey) {
        if (isset($d[$khlKey]) && is_numeric($d[$khlKey])) {
            $khl = (float)$d[$khlKey];
            break;
        }
    }
    $khlSoll = null;
    foreach (['wp_kaelte_soll', 'Kaeltespeicher_Soll', 'Kältespeicher_Soll'] as $khlSollKey) {
        if (isset($d[$khlSollKey]) && is_numeric($d[$khlSollKey])) {
            $khlSoll = (float)$d[$khlSollKey];
            break;
        }
    }
    
    if (!empty($lastLd)) {
        $vl = isset($lastLd['Vorlauf_Ist']) ? $lastLd['Vorlauf_Ist'] : (isset($lastLd['Vorlauf']) ? $lastLd['Vorlauf'] : null);
        $rl = isset($lastLd['Ruecklauf_Ist']) ? $lastLd['Ruecklauf_Ist'] : (isset($lastLd['Rücklauf']) ? $lastLd['Rücklauf'] : null);
        $ww = isset($lastLd['Warmwasser_Ist']) ? $lastLd['Warmwasser_Ist'] : (isset($lastLd['Warmwasser-Ist']) ? $lastLd['Warmwasser-Ist'] : null);
        $at = isset($lastLd['Aussentemp']) ? $lastLd['Aussentemp'] : (isset($lastLd['Außentemperatur']) ? $lastLd['Außentemperatur'] : null);
        
        foreach (['wp_vl' => $vl, 'wp_rl' => $rl, 'wp_ww' => $ww, 'wp_at' => $at,
                  'wp_freq' => $lastLd['Freq_Ist'] ?? null] as $key => $value) {
            if ($value !== null && is_numeric($value) && is_finite((float)$value)) {
                $b[$key] += (float)$value;
                $b[$key . '_cnt']++;
            }
        }

        if ($khl === null) {
            foreach (['Kaeltespeicher_Ist', 'Kaeltespeicher_Temp', 'Kältespeicher_Ist'] as $khlKey) {
                if (isset($lastLd[$khlKey]) && is_numeric($lastLd[$khlKey])) {
                    $khl = (float)$lastLd[$khlKey];
                    break;
                }
            }
        }
        if ($khlSoll === null) {
            foreach (['Kaeltespeicher_Soll', 'Kältespeicher_Soll'] as $khlSollKey) {
                if (isset($lastLd[$khlSollKey]) && is_numeric($lastLd[$khlSollKey])) {
                    $khlSoll = (float)$lastLd[$khlSollKey];
                    break;
                }
            }
        }
    }

    if ($khl !== null) {
        $b['wp_kaelte'] += $khl;
        $b['wp_kaelte_cnt']++;
    }
    if ($khlSoll !== null) {
        $b['wp_kaelte_soll'] += $khlSoll;
        $b['wp_kaelte_soll_cnt']++;
    }
}

unset($b);
ksort($buckets);

$indexSeries = [];
$climateDualHistory = false;
foreach ($buckets as $b) if (!empty($b['climate_dual'])) $climateDualHistory = true;
if ($climateDualHistory) $data['climate_meters'] = [];
foreach ($buckets as $ts => $b) {
    $c = $b['count'];
    $data['labels'][] = date('H:i', $ts);
    $data['timestamps'][] = (int)$ts * 1000;
    // Ohne Probe im Bucket bleibt die Messgröße null (Lücke im Diagramm), nie 0.
    $data['pv'][] = $b['pv_cnt'] > 0 ? round($b['pv'] / $b['pv_cnt']) : null;
    $data['pv_total_w'][] = $b['pv_cnt'] > 0 ? round($b['pv_total_w'] / $b['pv_cnt']) : null;
    $data['pv_e3dc_w'][] = $b['pv_cnt'] > 0 ? round($b['pv_e3dc_w'] / $b['pv_cnt']) : null;
    $data['pv_external_w'][] = $b['pv_cnt'] > 0 ? round($b['pv_external_w'] / $b['pv_cnt']) : null;
    $data['home'][] = empty($b['home_unknown']) && $b['home_cnt'] > 0 ? round($b['home'] / $b['home_cnt']) : null;
    $data['home_including_wallbox'][] = ($b['home_including_wallbox_cnt'] ?? 0) === $c
        ? round($b['home_including_wallbox'] / $c) : null;
    $data['bat'][] = $b['bat_cnt'] > 0 ? round($b['bat'] / $b['bat_cnt']) : null;
    $data['grid'][] = $b['grid_cnt'] > 0 ? round($b['grid'] / $b['grid_cnt']) : null;
    // Wallbox-Spalten: leer nur bei einer Messlücke oder ganz ohne gültige Zeile im Bündel.
    foreach ($wallboxChartKeys as $key) {
        $data[$key][] = empty($b[$key . '_unknown']) && $b[$key . '_cnt'] > 0 ? round($b[$key] / $b[$key . '_cnt']) : null;
    }
    $data['wp'][] = $b['wp_power_cnt'] > 0 ? round($b['wp'] / $b['wp_power_cnt']) : null;
    $data['hs'][] = round($b['hs'] / $c);
    $data['climate'][] = !empty($b['climate_unknown']) ? null : round($b['climate'] / $c);
    if ($climateDualHistory) {
        $parts = [];
        foreach (($b['climate_meters'] ?? []) as $id => $m) {
            $valid = $m['valid'] && $m['count'] === $c;
            $parts[] = ['id' => $id, 'name' => $m['name'], 'power_w' => $valid ? round($m['sum'] / $c) : null,
                'power_valid' => $valid, 'daily_kwh' => $m['daily_kwh'], 'energy_valid' => $m['energy_valid']];
        }
        $data['climate_meters'][] = $parts;
        $data['climate_split_complete'][] = empty($b['climate_unknown']);
    }

    $data['soc'][] = $b['soc_cnt'] > 0 ? round($b['soc'] / $b['soc_cnt'], 1) : null;
    
    $slotPrice = e3dc_chart_price_for_ts_ms($ecoScores, $ts * 1000);
    $pricePeriod = (int)(floor($ts / $bucketSize) * $bucketSize);
    $periodPrices = $pricePeriods[$pricePeriod] ?? null;
    $data['price'][] = $slotPrice !== null ? $slotPrice : ($periodPrices !== null ? round($periodPrices['sum'] / $periodPrices['count'], 2) : null);
    $data['eco_score'][] = $b['eco_cnt'] > 0 ? round($b['eco_score'] / $b['eco_cnt']) : null;
    $indexSeries[] = $b['index_cnt'] > 0 ? round($b['index'] / $b['index_cnt']) : null;
    
    $data['dc0_w'][] = round($b['dc0_w'] / $c);
    $data['dc1_w'][] = round($b['dc1_w'] / $c);
    $data['grid_p1'][] = $b['grid_p_cnt'] > 0 ? round($b['grid_p1'] / $b['grid_p_cnt']) : null;
    $data['grid_p2'][] = $b['grid_p_cnt'] > 0 ? round($b['grid_p2'] / $b['grid_p_cnt']) : null;
    $data['grid_p3'][] = $b['grid_p_cnt'] > 0 ? round($b['grid_p3'] / $b['grid_p_cnt']) : null;
    $data['ac_total'][] = round($b['ac_total'] / $c);
    $data['bat_v'][] = round($b['bat_v'] / $c, 1);
    $data['bat_a'][] = round($b['bat_a'] / $c, 1);
    
    $data['bat1_v'][] = $b['b1_cnt'] > 0 ? round($b['bat1_v'] / $b['b1_cnt'], 1) : null;
    $data['bat1_a'][] = $b['b1_cnt'] > 0 ? round($b['bat1_a'] / $b['b1_cnt'], 1) : null;
    
    $data['wp_vl'][] = $b['wp_vl_cnt'] > 0 ? round($b['wp_vl'] / $b['wp_vl_cnt'], 1) : null;
    $data['wp_rl'][] = $b['wp_rl_cnt'] > 0 ? round($b['wp_rl'] / $b['wp_rl_cnt'], 1) : null;
    $data['wp_ww'][] = $b['wp_ww_cnt'] > 0 ? round($b['wp_ww'] / $b['wp_ww_cnt'], 1) : null;
    $data['wp_at'][] = $b['wp_at_cnt'] > 0 ? round($b['wp_at'] / $b['wp_at_cnt'], 1) : null;
    $data['wp_kaelte'][] = $b['wp_kaelte_cnt'] > 0 ? round($b['wp_kaelte'] / $b['wp_kaelte_cnt'], 1) : null;
    $data['wp_kaelte_soll'][] = $b['wp_kaelte_soll_cnt'] > 0 ? round($b['wp_kaelte_soll'] / $b['wp_kaelte_soll_cnt'], 1) : null;
    $data['wp_freq'][] = $b['wp_freq_cnt'] > 0 ? round($b['wp_freq'] / $b['wp_freq_cnt'], 1) : null;
    foreach ($extInverterChartColumns as $extCol => $_extKey) {
        $data[$extCol][] = $b[$extCol . '_cnt'] > 0 ? round($b[$extCol] / $b[$extCol . '_cnt']) : null;
    }
}

// Verlauf je Farmgerät und String; ohne Farm fehlt der Schlüssel.
ksort($farmStringKeys);
foreach ($farmStringKeys as $farmSlot => $farmIndexes) {
    ksort($farmIndexes);
    foreach (array_keys($farmIndexes) as $farmIndex) {
        $data['farm_strings'][] = ['slot' => $farmSlot, 'string' => $farmIndex, 'w' => array_map(function ($b) use ($farmSlot, $farmIndex) {
            $values = $b['farm_strings'][$farmSlot][$farmIndex] ?? [];
            return $values ? round(array_sum($values) / count($values)) : null;
        }, array_values($buckets))];
    }
}

$bucketKeys = array_keys($buckets);
e3dc_chart_normalize_price_slots($data['price'], $bucketKeys, $bucketSize);

// Reale V4 Eco-Scores einlesen (deckt auch die Vergangenheit des heutigen Tages ab!)
// Historische Eco-Scores kommen nun direkt aus der live_history.txt,
// eco_score.json füllt nur Lücken auf (z.B. Zukunft oder vor dem Update)
if (!empty($ecoScores) && is_array($ecoScores)) {
    for ($i = 0; $i < count($bucketKeys); $i++) {
        $tsMs = $bucketKeys[$i] * 1000;
        foreach ($ecoScores as $score) {
            if ($tsMs >= $score['start_timestamp'] && $tsMs < $score['end_timestamp']) {
                if ($data['eco_score'][$i] === null) {
                    $data['eco_score'][$i] = round($score['optimization_score']);
                }
                break;
            }
        }
    }
}

// Börsenpreis-Index nur, wenn die Verlaufszeilen ihn tragen; Zeilen ohne Wert bleiben leer.
if (array_filter($indexSeries, 'is_numeric')) $data['boersenpreis_index'] = $indexSeries;

echo json_encode($data);
