<?php

/** Anzeige aus der veröffentlichten Prognose; lädt weder Modell noch Trainingsdaten. */
function e3dcConsumptionForecastStatus($path = '/var/www/html/ramdisk/ml_prediction.json', $now = null) {
    // Zwei 90-Minuten-Intervalle lassen einen verspäteten Prognoselauf zu.
    $unknown = ['status' => 'unknown', 'message' => 'Verbrauchsprognose: unbekannt.', 'integrity' => null];
    if (!file_exists($path) && !is_link($path)) {
        return ['status' => 'missing', 'message' => 'Prognose fehlt. Ohne nutzbare Verbrauchsprognose gelten feste Ersatzwerte (500 W Haus; 300 W Wärmepumpe, außer bei WP-Typ 0 oder 7).', 'integrity' => null];
    }
    $raw = e3dcReadRegularFileBound($path, 4194304);
    $data = is_string($raw) ? json_decode($raw, true) : null;
    if (!is_array($data) || !is_string($data['ts'] ?? null)) return $unknown;
    // Der Predictor schreibt lokale ISO-Zeit; explizite Zeitzonen bleiben erhalten.
    if (!preg_match('/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})?$/D', $data['ts'])) return $unknown;
    try {
        $stamp = new DateTimeImmutable($data['ts'], new DateTimeZone('Europe/Berlin'));
        $errors = DateTimeImmutable::getLastErrors();
        if ($errors !== false && ($errors['warning_count'] || $errors['error_count'])) return $unknown;
    } catch (Throwable $e) {
        return $unknown;
    }
    $age = ($now ?? time()) - $stamp->getTimestamp();
    if ($age < -300) return $unknown;
    if ($age > 180 * 60) {
        return ['status' => 'stale', 'message' => 'Prognose veraltet. Quelle und Trainingsstand der aktuellen Prognose sind unbekannt.', 'integrity' => null];
    }
    $mode = $data['forecast_mode'] ?? null;
    if ($mode === 'verified_ml_model' && ($data['model_ready'] ?? null) === true) {
        $integrity = 'Modelldatei geprüft (Manifest und Hash; keine Aussage zur Prognosequalität).';
        $weekdays = $data['training_diagnostics']['weekdays'] ?? null;
        if (!is_array($weekdays) || array_values($weekdays) !== $weekdays) return $unknown;
        foreach ($weekdays as $day) {
            if (!is_int($day) || $day < 0 || $day > 6) return $unknown;
        }
        $weekdays = array_values(array_unique($weekdays));
        sort($weekdays);
        $count = count($weekdays);
        if ($count === 7) {
            $message = 'ML-Modell aktiv, alle Wochentage im Training.';
        } else {
            $names = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];
            $days = $count ? implode(', ', array_map(function ($day) use ($names) { return $names[$day]; }, $weekdays)) : 'keine';
            $message = 'ML-Modell aktiv, Trainingswoche noch unvollständig (' . $count . ' von 7 Wochentagen: ' . $days . '). Das Modell wird täglich nachtrainiert, bis alle Wochentage erfasst sind.';
        }
        return ['status' => 'ml_model', 'message' => $message, 'integrity' => $integrity];
    }
    if ($mode === 'historical_profile' && ($data['model_ready'] ?? null) === false) {
        $history = $data['history_profile'] ?? null;
        if (!is_array($history)) return $unknown;
        foreach (['first_date', 'last_date'] as $key) {
            $value = $history[$key] ?? null;
            if (!is_string($value) || !preg_match('/^(\d{4})-(\d{2})-(\d{2})$/D', $value, $parts)
                || !checkdate((int)$parts[2], (int)$parts[3], (int)$parts[1])) return $unknown;
        }
        if ($history['first_date'] > $history['last_date']) return $unknown;
        return ['status' => 'historical_profile', 'message' => 'Kein ML-Modell: variables Profil aus dem Verlauf (Zeitraum ' . $history['first_date'] . ' bis ' . $history['last_date'] . ').', 'integrity' => null];
    }
    return $unknown;
}


// Ein gemeinsamer Leser erhält auch defekte Marker-Symlinks als Not-Aus.
function e3dcWallboxEmergencyFlagActive() {
    foreach (['/var/www/html/data/wallbox_emergency_stop.flag', '/var/www/html/ramdisk/wallbox_emergency_stop.flag'] as $marker) {
        if (file_exists($marker) || is_link($marker)) return true;
    }
    return false;
}

function e3dcWallboxEmergencyHint() {
    return 'Not-Aus aktiv – Freigabe über den Ein/Aus-Schalter (Power-Symbol) der Ladepunktkarte in der erweiterten Ansicht auf der Seite „Wallbox“.';
}
/**
 * helpers.php - Zentrale Utility-Funktionen für E3DC-Control Web-Interface
 */

if (PHP_SAPI !== 'cli' && session_status() === PHP_SESSION_NONE) {
    session_start();
}

date_default_timezone_set('Europe/Berlin');
require_once __DIR__ . '/retention.php';

/** Gemeinsame Erkennung für Diagnoseexport, HA-Abgleich und Eingabefelder. */
function e3dcIsSensitiveConfigKey($key, $scope = 'diagnostic') {
    $key = strtolower(trim((string)$key));
    // Im Editor bleiben Kontonamen und der bestehende Dateirechtemodus bearbeitbar.
    if ($scope === 'editor' && (in_array($key, ['config_secret_protection_mode', 'wb_auth_mode'], true)
        || preg_match('/(?:^|[_-])(?:user|username)$/', $key))) return false;
    if ($scope === 'editor') {
        if (in_array($key, ['telegram_chat_id', 'bluelink_user', 'wb1_openwb_username', 'wb2_openwb_username'], true)) return true;
    }
    if ($scope === 'diagnostic' && preg_match('/(?:^|[_-])(?:odometer|mileage|kilometerstand)$/i', $key)) return true;
    if (preg_match('/^wb[12]_openwb_tls_/', $key)) return true;
    // Umfasst die Muster von ha_manager.is_secret_config_key und dem
    // Config-Editor: jede *_pin (web_pin ist zugleich API-Token), passwd, aes
    // und private Schlüssel. Zusätzlich HTTP-/Web-Authentifizierung als ganzes
    // Namensteil (Authorization, http_auth_*, WEB_AUTH_*); Regelwerte wie
    // battery_support_authorized oder authorized_phases bleiben lesbar.
    if (preg_match('/(password|passwort|passwd|pwd|(?:^|[_-])pass(?:$|[_-])|(?:^|[_-])pw(?:$|[_-])|(?:^|[_-])pin$|aes|private|token|secret|api.?key|apikey|credential|(?:^|[_-])auth(?:$|[_-])|authorization$|(?:^|[_-])authentication(?:$|[_-])|bluelink_pin|bluelink_user)/iu', $key) === 1) {
        return true; // Bluelink-PIN und Konto (E-Mail) redigiert
    }
    if ($scope !== 'diagnostic') return false;
    // Anmeldenamen von Geräte- und Dienstkonten bleiben in Diagnoseexporten geschützt.
    if (preg_match('/^(?:e3dc_user|mqtt_hub_user|wb2?_user|stiebel_isg_web_user)$|(?:^|[_-])username$/iu', $key) === 1) {
        return true;
    }
    return preg_match('/(password|passwort|pwd|token|secret|api.?key|apikey|mail|email|chat.?id|latitude|longitude|breitengrad|laenge|länge|laengengrad|längengrad|^lat$|^lon$|^lng$|^long$|[_-](?:lat|lon|lng)$|height|hoehe|höhe|elevation|altitude)/iu', (string)$key) === 1;
}

function e3dc_config_editor_secret_key($key) {
    return e3dcIsSensitiveConfigKey($key, 'editor');
}

/** Leere Eingaben erhalten den Bestand; nur die ausdrückliche Feldwahl löscht. */
function e3dc_config_editor_secret_values(array $posted, array $clear = []) {
    foreach ($posted as $key => $value) {
        if (e3dc_config_editor_secret_key($key) && (!is_scalar($value) || trim((string)$value) === '')) unset($posted[$key]);
    }
    foreach ($clear as $key => $chosen) {
        if ($chosen === '1' && e3dc_config_editor_secret_key($key)) $posted[$key] = '';
    }
    return $posted;
}

/** Einheitliches Autofill-Verhalten für gespeicherte Geheimnisse. */
function e3dc_config_editor_secret_attributes($key) {
    return e3dc_config_editor_secret_key($key) ? 'autocomplete="new-password"' : '';
}

function e3dc_config_editor_secret_notice($key, array $states, $allowClear = true) {
    global $tooltipMap;
    if (!e3dc_config_editor_secret_key($key)) return '';
    $name = htmlspecialchars((string)$key, ENT_QUOTES, 'UTF-8');
    $state = !empty($states[$key]) ? 'gesetzt' : 'nicht gesetzt';
    ob_start();
    ?>
    <span class="form-text d-block" data-secret-state="<?= $name ?>"><?= $state ?> · Leer lassen = unverändert.
        <?php if ($allowClear): ?><label class="config-label" data-tooltip="<?= htmlspecialchars($tooltipMap['ui_secret_clear'] ?? '') ?>"><input type="checkbox" name="clear_secrets[<?= $name ?>]" value="1"> Wert löschen</label><?php endif; ?>
    </span>
    <?php
    return (string)ob_get_clean();
}

/** Liest eine endliche Zahl; Bool, leere und fehlende Werte bleiben unbekannt. */
function e3dcFiniteNumber($value) {
    if (is_bool($value) || $value === null) return null;
    if (is_string($value) && trim($value) === '') return null;
    if (!is_numeric($value)) return null;
    $number = (float)$value;
    return is_finite($number) ? $number : null;
}

/** Unix-Millisekunden müssen ganzzahlig und als JavaScript-Datum darstellbar sein. */
function e3dcTimestampMs($value) {
    $number = e3dcFiniteNumber($value);
    if ($number === null || $number < 100000000000.0
        || $number > 8640000000000000.0 || floor($number) !== $number) return null;
    return PHP_INT_SIZE >= 8 ? (int)$number : $number;
}

/** JSON-Verträge erlauben Zahlen, keine numerischen Strings oder Booleans. */
function e3dcTimestampMsValid($value) {
    return (is_int($value) || is_float($value)) && e3dcTimestampMs($value) !== null;
}

/** Das Präfix verhindert auch die automatische Umwandlung numerischer Array-Schlüssel. */
function e3dcTimestampMsKey($value) {
    $number = e3dcTimestampMs($value);
    return $number === null ? null : sprintf('ms:%.0f', $number);
}

/** Rasterung ohne intdiv, Modulo oder Verengung eines absoluten Zeitstempels. */
function e3dcTimestampMsFloor($value, $stepMs = 900000) {
    $number = e3dcTimestampMs($value);
    $step = e3dcFiniteNumber($stepMs);
    if ($number === null || $step === null || $step <= 0 || floor($step) !== $step) return null;
    return e3dcTimestampMs(floor($number / $step) * $step);
}

/**
 * Python schreibt Millisekunden als JSON-Ganzzahlen. Unter 32 Bit werden diese
 * beim Lesen zu Floats. Für die bestehenden Revisionen bleibt ihr Zahlentoken
 * ganzzahlig; echte Gleitkomma-Messwerte behalten JSON_PRESERVE_ZERO_FRACTION.
 */
function e3dcTimestampCanonicalJson($value, $flags) {
    $encoded = json_encode($value, $flags);
    if (PHP_INT_SIZE >= 8 || !is_string($encoded)) return $encoded;
    return preg_replace_callback(
        '/(?<!\\\\)("(?:ts|[A-Za-z0-9_]+_(?:ts|ts_ms|timestamp))"\\s*:\\s*)([0-9]+)\\.0(?=[,}])/',
        static function($match) {
            return e3dcTimestampMsValid((float)$match[2]) ? $match[1] . $match[2] : $match[0];
        },
        $encoded
    );
}


if (!defined('WEB_AUTH_FAILURE_LIMIT')) {
    define('WEB_AUTH_FAILURE_LIMIT', 5);
}
if (!defined('WEB_AUTH_FAILURE_WINDOW_S')) {
    define('WEB_AUTH_FAILURE_WINDOW_S', 600);
}

/**
 * Erkennt den Containerkontext unabhängig von einem einzelnen Docker-Marker.
 *
 * Offizielle Images setzen E3DC_CONTAINER_MODE. /.dockerenv erhält die
 * Kompatibilität zu älteren Docker-Installationen, ohne dafür Zugriff auf den
 * Docker-Socket zu benötigen.
 */
function e3dcIsDockerEnvironment() {
    if (is_file('/.dockerenv')) return true;

    $explicit = strtolower(trim((string)(getenv('E3DC_CONTAINER_MODE') ?: '')));
    return in_array($explicit, ['1', 'true', 'yes', 'docker'], true);
}

/**
 * Sendet HTTP-Header, die das Caching der PHP-Seite durch Browser und Proxies strikt verbieten.
 */
function sendNoCacheHeaders() {
    header('Cache-Control: no-store, no-cache, must-revalidate, max-age=0');
    header('Cache-Control: post-check=0, pre-check=0', false);
    header('Pragma: no-cache');
    header('Expires: 0');
}

/**
 * Erzeugt einen Cache-Busting-Pfad für statische Dateien (JS/CSS) basierend auf dem Änderungsdatum.
 * Sucht automatisch nach einer .min Version, falls vorhanden.
 */

/** Zwei Klima-Messpunkte getrennt prüfen; unbekannte Beiträge nicht ersetzen. */
function e3dcClimateHasSecondMeter($cfg) {
    $ip = strtolower(trim((string)($cfg['climate_meter2_ip'] ?? '')));
    return cfgBool($cfg['climate_enable'] ?? false, false) && !in_array($ip, ['', '0', '0.0.0.0', 'none', 'null'], true);
}

function e3dcClimateLoadProjection($load, $cfg, $now = null) {
    if (!e3dcClimateHasSecondMeter($cfg)) return $load;
    $now = $now ?? microtime(true);
    // Eine frische Einzählerdatei beim Übergang weiterhin als Zähler 1 lesen.
    // Der unveränderte Gesamtwert darf nicht als Messung von Zähler 2 gelten.
    if (!isset($load['meters']) && !empty($load['enabled']) && ($load['source'] ?? '') !== 'climate_sum') {
        $first = $load;
        $first['id'] = 'meter1';
        $first['power_valid'] = !empty($first['online']) && !empty($first['measurement_valid'])
            && isset($first['power_w']) && is_numeric($first['power_w']) && is_finite((float)$first['power_w']);
        $first['energy_valid'] = !empty($first['online']) && empty($first['daily_baseline_error'])
            && isset($first['daily_kwh'], $first['energy_total_kwh']) && is_numeric($first['daily_kwh'])
            && is_numeric($first['energy_total_kwh']) && is_finite((float)$first['daily_kwh']) && is_finite((float)$first['energy_total_kwh'])
            && (float)$first['daily_kwh'] >= 0 && (float)$first['energy_total_kwh'] >= 0;
        $first['energy_date'] = date('Y-m-d', (int)($first['ts'] ?? 0));
        $load['meters'] = [$first];
    }
    $maxAge = max(30, min(120, 3 * max(5, (int)($cfg['climate_poll_s'] ?? 15))));
    $meters = [];
    foreach (['meter1', 'meter2'] as $index => $id) {
        $m = [];
        foreach (($load['meters'] ?? []) as $candidate) {
            if (is_array($candidate) && ($candidate['id'] ?? '') === $id) { $m = $candidate; break; }
        }
        $m['id'] = $id;
        $m['name'] = (string)($m['name'] ?? ($cfg[$index === 0 ? 'climate_name' : 'climate_meter2_name'] ?? ('Klimaanlage ' . ($index + 1))));
        $age = isset($m['ts']) && is_numeric($m['ts']) && is_finite((float)$m['ts']) && (float)$m['ts'] > 0
            ? max(0, $now - (float)$m['ts']) : null;
        $fresh = $age !== null && $age <= $maxAge;
        $m['age_s'] = $age === null ? null : round($age, 1);
        $m['power_valid'] = $fresh && !empty($m['online']) && !empty($m['power_valid'])
            && isset($m['power_w']) && is_numeric($m['power_w']) && is_finite((float)$m['power_w']);
        $m['energy_valid'] = $fresh && (!isset($m['energy_date']) || $m['energy_date'] === date('Y-m-d', (int)$now))
            && !empty($m['online']) && !empty($m['energy_valid'])
            && isset($m['daily_kwh'], $m['energy_total_kwh']) && is_numeric($m['daily_kwh'])
            && is_numeric($m['energy_total_kwh']) && is_finite((float)$m['daily_kwh']) && is_finite((float)$m['energy_total_kwh'])
            && (float)$m['daily_kwh'] >= 0 && (float)$m['energy_total_kwh'] >= 0;
        if (!$m['power_valid']) {
            $m['power_w'] = null;
            $m['active'] = false;
            $m['reason'] = $age !== null && !$fresh ? 'stale' : (($m['reason'] ?? '') ?: 'missing');
        }
        if (!$m['energy_valid']) {
            $m['daily_kwh'] = null;
            $m['energy_total_kwh'] = null;
            $m['energy_reason'] = $age !== null && !$fresh ? 'stale' : (isset($m['energy_date']) && $m['energy_date'] !== date('Y-m-d', (int)$now) ? 'day_changed' : (($m['energy_reason'] ?? '') ?: 'energy_missing'));
        }
        $m['measurement_valid'] = $m['power_valid'];
        $m['online'] = $fresh && !empty($m['online']);
        $meters[] = $m;
    }
    $powerValid = $meters[0]['power_valid'] && $meters[1]['power_valid'];
    $energyValid = $meters[0]['energy_valid'] && $meters[1]['energy_valid'];
    // Überlauf der Summe und die Gültigkeit des Messdienstes bis zur Anzeige erhalten.
    $powerSumInvalid = ($load['reason'] ?? '') === 'sum_nonfinite'
        || ($powerValid && !is_finite(array_sum(array_column($meters, 'power_w'))));
    $energySumInvalid = ($load['energy_reason'] ?? '') === 'sum_nonfinite'
        || ($energyValid && (!is_finite(array_sum(array_column($meters, 'daily_kwh')))
            || !is_finite(array_sum(array_column($meters, 'energy_total_kwh')))));
    $powerValid = $powerValid && !$powerSumInvalid;
    $energyValid = $energyValid && !$energySumInvalid;
    $load['enabled'] = true;
    $load['name'] = 'Klima';
    $load['source'] = 'climate_sum';
    $load['meters'] = $meters;
    $load['power_valid'] = $load['measurement_valid'] = $powerValid;
    $load['energy_valid'] = $energyValid;
    $load['online'] = $meters[0]['online'] && $meters[1]['online'];
    $load['power_w'] = $powerValid ? array_sum(array_column($meters, 'power_w')) : null;
    $load['daily_kwh'] = $energyValid ? array_sum(array_column($meters, 'daily_kwh')) : null;
    $load['energy_total_kwh'] = $energyValid ? array_sum(array_column($meters, 'energy_total_kwh')) : null;
    $load['active'] = $powerValid && $load['power_w'] >= (float)($cfg['climate_min_power_w'] ?? 50);
    $load['reason'] = $powerSumInvalid ? 'sum_nonfinite' : '';
    $load['energy_reason'] = $energySumInvalid ? 'sum_nonfinite' : '';
    foreach ($meters as $m) {
        if (!$m['power_valid'] && $load['reason'] === '') $load['reason'] = $m['id'] . '_' . ($m['reason'] ?: 'missing');
        if (!$m['energy_valid'] && $load['energy_reason'] === '') $load['energy_reason'] = $m['id'] . '_' . ($m['energy_reason'] ?: 'energy_missing');
    }
    return $load;
}

function getAssetUrl($filePath) {
    $fullPath = __DIR__ . '/' . ltrim($filePath, '/');

    // Automatisch nach .min-Version suchen (z.B. solar.js -> solar.min.js)
    if (strpos($filePath, '.js') !== false && strpos($filePath, '.min.js') === false) {
        $minFilePath = str_replace('.js', '.min.js', $filePath);
        $fullMinPath = __DIR__ . '/' . ltrim($minFilePath, '/');
        if (file_exists($fullMinPath) && file_exists($fullPath) && filemtime($fullMinPath) >= filemtime($fullPath)) {
            $filePath = $minFilePath;
            $fullPath = $fullMinPath;
        }
    }

    if (file_exists($fullPath)) {
        return $filePath . '?v=' . filemtime($fullPath);
    }
    return $filePath;
}

// Doku-Verweise im Web als Links auf die veröffentlichte Projektdokumentation (GitHub).
if (!defined('E3DC_DOC_BASE_URL')) {
    define('E3DC_DOC_BASE_URL', 'https://github.com/A9xxx/Install-E3DC-Control/blob/main/doc/');
}

/**
 * Liefert den Verweis auf eine Datei aus doc/ als anklickbaren Link (neuer Tab) auf die veröffentlichte Dokumentation.
 * Lokal liegt doc/ nicht unter dem Web-Root. Unzulässige Namen fallen auf die reine Textdarstellung zurück.
 */
function e3dcDocLink($file, $label = null) {
    $name = ltrim(trim((string)$file), '/');
    if (strpos($name, 'doc/') === 0) $name = substr($name, 4);
    $text = $label === null ? 'doc/' . $name : (string)$label;
    if (!preg_match('/\A[A-Za-z0-9_.-]+\.md\z/D', $name) || strpos($name, '..') !== false) {
        return '<code>' . htmlspecialchars($text, ENT_QUOTES, 'UTF-8') . '</code>';
    }
    $url = E3DC_DOC_BASE_URL . rawurlencode($name);
    return '<a href="' . htmlspecialchars($url, ENT_QUOTES, 'UTF-8') . '" target="_blank" rel="noopener">'
        . htmlspecialchars($text, ENT_QUOTES, 'UTF-8') . '</a>';
}

/**
 * Berechnet das Alter nur aus einem echten, plausiblen JSON-Zeitstempel.
 */
function e3dcLiveMeasurementAgeSeconds($timestamp, $nowTs) {
    if ((!is_int($timestamp) && !is_float($timestamp))
        || (!is_int($nowTs) && !is_float($nowTs))
    ) {
        return null;
    }
    $reportedAt = (float)$timestamp;
    $now = (float)$nowTs;
    if (!is_finite($reportedAt)
        || !is_finite($now)
        || $reportedAt <= 0.0
        || ($reportedAt - $now) > 5.0
    ) {
        return null;
    }
    return round(max(0.0, $now - $reportedAt), 1);
}

/**
 * Messwertverträge akzeptieren ausschließlich explizite JSON-Booleans.
 */
function e3dcLiveMeasurementConfirmed($reportedValid, $online) {
    return $reportedValid === true && $online === true;
}

/** Löst ausschließlich bekannte Fahrzeug-SoC-Quellen exakt auf. */
function e3dcVehicleSocSourceContract($source) {
    $source = strtolower(trim((string)$source));
    if ($source === ''
        || in_array($source, [
            'simple_view_start_soc', 'config_start_soc', 'configured_wallbox',
        ], true)
        || strpos($source, 'retained') !== false
        || strpos($source, 'legacy') !== false
        || strpos($source, 'unknown') !== false
        || strpos($source, 'cached') !== false
        || strpos($source, 'expired') !== false
        || strpos($source, 'invalid') !== false) {
        return null;
    }

    $derivedPrefix = 'wallbox_estimated_from_';
    $derived = strpos($source, $derivedPrefix) === 0;
    $baseSource = $derived ? substr($source, strlen($derivedPrefix)) : $source;
    if ($baseSource === '' || strpos($baseSource, $derivedPrefix) === 0
        || (strpos($source, 'wallbox_estimated') === 0 && !$derived)) {
        return null;
    }

    $manual = [
        'manual_start_soc', 'manual_soc', 'manual', 'openwb_profile_link',
    ];
    $cloud = ['bluelink', 'hyundai', 'kia', 'cloud', 'vehicle_cloud'];
    $machine = [
        'mqtt', 'openwb_mqtt', 'openwb_http',
        'openwb_pro_raw', 'openwb_pro_estimated',
    ];
    if (!in_array($baseSource, array_merge($manual, $cloud, $machine), true)) {
        return null;
    }

    $kind = $derived
        ? 'estimated'
        : (in_array($baseSource, $manual, true)
            ? 'manual'
            : (in_array($baseSource, $cloud, true)
                ? 'cloud'
                : (in_array($baseSource, ['mqtt', 'openwb_mqtt'], true)
                    ? 'mqtt'
                    : 'wallbox')));
    return [
        'source' => $source,
        'base_source' => $baseSource,
        'kind' => $kind,
        'derived' => $derived,
        'max_age_class' => $derived
            ? 'machine'
            : (in_array($baseSource, $manual, true)
                ? 'manual'
                : (in_array($baseSource, $cloud, true) ? 'cloud' : 'machine')),
    ];
}

function e3dcVehicleSocCanonicalMaxAgeSeconds($source, $cloudFreshnessS = 900) {
    $contract = e3dcVehicleSocSourceContract($source);
    if (!is_array($contract)) return null;
    if ($contract['max_age_class'] === 'manual') return 36 * 3600;
    if ($contract['max_age_class'] !== 'cloud') return 8 * 3600;
    $cloudFreshnessS = is_numeric($cloudFreshnessS)
        ? (int)round((float)$cloudFreshnessS)
        : 900;
    return max(900, min(8 * 3600, $cloudFreshnessS));
}

function e3dcVehicleSocCloudFreshnessSeconds($config = []) {
    $config = is_array($config) ? $config : [];
    $intervalMin = $config['bluelink_interval'] ?? 15;
    $intervalMin = is_numeric($intervalMin) ? max(5.0, (float)$intervalMin) : 15.0;
    return (int)min(
        8 * 3600,
        max(15 * 60, round($intervalMin * 60.0) + 300)
    );
}

function e3dcVehicleSocPayloadDeclaresAgeContract($payload) {
    if (!is_array($payload)) return false;
    foreach ([
        'soc_age_contract', 'soc_age_contract_source', 'soc_max_age_s',
        'car_soc_age_contract', 'car_soc_age_contract_source', 'car_soc_max_age_s',
    ] as $key) {
        if (array_key_exists($key, $payload)) return true;
    }
    return false;
}

/**
 * Prüft den transportierten Altersvertrag gegen die kanonische Quellenklasse.
 *
 * Vollständig alte Datensätze ohne Vertragsfelder erhalten ausschließlich den
 * lokal berechneten sicheren Deckel. Sobald ein Vertragsfeld vorhanden ist,
 * müssen Schema, Quellenbindung und Wert vollständig und exakt passen.
 */
function e3dcVehicleSocPayloadMaxAgeSeconds($payload, $expectedSource, $cloudFreshnessS = 900) {
    if (!is_array($payload)) return null;
    $expected = strtolower(trim((string)$expectedSource));
    $canonical = e3dcVehicleSocCanonicalMaxAgeSeconds($expected, $cloudFreshnessS);
    if ($expected === '' || $canonical === null) return null;

    if (!e3dcVehicleSocPayloadDeclaresAgeContract($payload)) {
        return (float)$canonical;
    }

    $carFieldsPresent = array_key_exists('car_soc_age_contract', $payload)
        || array_key_exists('car_soc_age_contract_source', $payload)
        || array_key_exists('car_soc_max_age_s', $payload);
    $prefix = $carFieldsPresent
        ? 'car_soc'
        : 'soc';
    if (($payload[$prefix . '_age_contract'] ?? null) !== 'vehicle_soc_source_age_v1') {
        return null;
    }
    $contractSource = strtolower(trim((string)(
        $payload[$prefix . '_age_contract_source'] ?? ''
    )));
    if ($contractSource === '' || $contractSource !== $expected) return null;

    $rawMaxAge = $payload[$prefix . '_max_age_s'] ?? null;
    if ((!is_int($rawMaxAge) && !is_float($rawMaxAge)) || is_bool($rawMaxAge)) {
        return null;
    }
    $maxAge = (float)$rawMaxAge;
    if (!is_finite($maxAge) || $maxAge !== (float)$canonical) {
        return null;
    }
    return $maxAge;
}

/**
 * Sitzungsgebundene Fortschreibung eines Cloud-SoC (Vertrag
 * vehicle_soc_session_estimate_v1). In derselben, von der Wallbox bestätigten
 * Stecksession zählt nicht das Alter des Ankers, sondern die laufende
 * Bestätigung des Fahrzeug-SoC-Trackers. Spiegel von
 * vehicle_soc_session_contract_state() in Installer/Wallbox/soc_tracker.py.
 *
 * Rückgabe: 'absent' (kein Vertrag oder keine Fortschreibung; dann gilt der
 * Altersvertrag der Quelle), 'valid' (frisch bestätigt) oder 'invalid'.
 */
function e3dcVehicleSocSessionContractPrefix($payload) {
    if (!is_array($payload)) return null;
    foreach (['car_soc', 'soc'] as $prefix) {
        foreach (['_session_contract', '_session_confirmed_ts', '_session_max_age_s'] as $suffix) {
            if (array_key_exists($prefix . $suffix, $payload)) return $prefix;
        }
    }
    return null;
}

function e3dcVehicleSocSessionConfirmedTs($payload) {
    $prefix = e3dcVehicleSocSessionContractPrefix($payload);
    if ($prefix === null) return null;
    $raw = $payload[$prefix . '_session_confirmed_ts'] ?? null;
    if (is_bool($raw) || !is_numeric($raw)) return null;
    $value = (float)$raw;
    if (!is_finite($value) || $value <= 0.0) return null;
    return $value > 100000000000.0 ? $value / 1000.0 : $value;
}

function e3dcVehicleSocSessionContractState($payload, $source, $now = null) {
    $prefix = e3dcVehicleSocSessionContractPrefix($payload);
    if ($prefix === null) return 'absent';
    $contract = e3dcVehicleSocSourceContract($source);
    if (!is_array($contract) || empty($contract['derived'])) return 'absent';
    $base = e3dcVehicleSocSourceContract($contract['base_source']);
    if (!is_array($base) || $base['kind'] !== 'cloud') return 'invalid';
    if (($payload[$prefix . '_session_contract'] ?? null) !== 'vehicle_soc_session_estimate_v1') {
        return 'invalid';
    }
    $maxAge = $payload[$prefix . '_session_max_age_s'] ?? null;
    if ((!is_int($maxAge) && !is_float($maxAge)) || (float)$maxAge !== 300.0) return 'invalid';
    $confirmedTs = e3dcVehicleSocSessionConfirmedTs($payload);
    $now = is_numeric($now) ? (float)$now : (float)time();
    if ($confirmedTs === null
        || $confirmedTs > $now + 300.0
        || ($now - $confirmedTs) > 300.0) {
        return 'invalid';
    }
    return 'valid';
}

/**
 * Kanonische Altersprüfung regelwirksamer Fahrzeug-SoCs (Spiegel von
 * vehicle_soc_rule_age_valid()): Sitzungsfortschreibung nach Trackerbestätigung,
 * alle übrigen Quellen nach ihrem Altersvertrag ab dem Quellzeitpunkt.
 */
function e3dcVehicleSocRuleAgeValid($payload, $source, $sourceTs, $now = null, $cloudFreshnessS = 900) {
    if (is_bool($sourceTs) || !is_numeric($sourceTs)) return false;
    $sourceTs = (float)$sourceTs;
    if ($sourceTs > 100000000000.0) $sourceTs /= 1000.0;
    if (!is_finite($sourceTs) || $sourceTs <= 0.0) return false;
    $now = is_numeric($now) ? (float)$now : (float)time();
    if (!is_finite($now) || $now <= 0.0 || $sourceTs > $now + 60.0) return false;
    $state = e3dcVehicleSocSessionContractState($payload, $source, $now);
    if ($state === 'valid') {
        return $sourceTs <= e3dcVehicleSocSessionConfirmedTs($payload) + 300.0;
    }
    if ($state === 'invalid') return false;
    $maxAgeS = e3dcVehicleSocPayloadMaxAgeSeconds($payload, $source, $cloudFreshnessS);
    return $maxAgeS !== null && ($now - $sourceTs) <= $maxAgeS;
}

/**
 * Validiert eine Netzfrequenz-Messung als strikt typisierten, frischen Wert.
 *
 * Ein numerischer String ist kein Messwertvertrag. Der Aufrufer muss die
 * Messung ausdrücklich bestätigen und ihr Alter aus der tatsächlichen
 * Publikationszeit ableiten.
 */
function e3dcLiveFrequencyProjection($value, $reportedValid, $source, $ageS, $maxAgeS) {
    $projection = [
        'frequency_hz' => null,
        'valid' => false,
        'source' => (string)($source ?: 'unavailable'),
        'age_s' => null,
    ];
    if (!is_int($value) && !is_float($value)) return $projection;
    if (!is_int($ageS) && !is_float($ageS)) return $projection;

    $frequency = (float)$value;
    $age = (float)$ageS;
    $maxAge = max(0.0, (float)$maxAgeS);
    if ($reportedValid !== true
        || !is_finite($frequency)
        || $frequency < 45.0
        || $frequency > 55.0
        || !is_finite($age)
        || $age < 0.0
        || $age > $maxAge
    ) {
        return $projection;
    }

    $projection['frequency_hz'] = round($frequency, 3);
    $projection['valid'] = true;
    $projection['age_s'] = round($age, 1);
    return $projection;
}

/**
 * Bevorzugt eine gültige Primärmessung, sonst eine gültige Ersatzmessung.
 */
function e3dcSelectLiveFrequencyProjection($primary, $fallback) {
    if (is_array($primary) && ($primary['valid'] ?? false) === true) {
        return $primary;
    }
    if (is_array($fallback) && ($fallback['valid'] ?? false) === true) {
        return $fallback;
    }
    return [
        'frequency_hz' => null,
        'valid' => false,
        'source' => 'unavailable',
        'age_s' => null,
    ];
}

// ==================== AUTHENTHIFIZIERUNG ====================

function e3dcWebAuthHashEquals($expected, $actual) {
    if (function_exists('hash_equals')) {
        return hash_equals((string)$expected, (string)$actual);
    }
    return (string)$expected === (string)$actual;
}

function e3dcWebAuthFailureFile() {
    $ramdisk = '/var/www/html/ramdisk';
    if (is_dir($ramdisk) && is_writable($ramdisk)) {
        return $ramdisk . '/web_auth_failures.json';
    }
    return sys_get_temp_dir() . '/e3dc_web_auth_failures.json';
}

/**
 * Wandelt eine Adresse in ihre binäre Form um. IPv4-gemappte IPv6-Adressen
 * (::ffff:a.b.c.d) gelten als IPv4, eine Zonenangabe (%eth0) wird ignoriert.
 * Liefert false, wenn die Adresse keine gültige IP ist.
 */
function e3dcWebAuthPackAddress($address) {
    $address = trim((string)$address);
    $zonePos = strpos($address, '%');
    if ($zonePos !== false) {
        $address = substr($address, 0, $zonePos);
    }
    if ($address === '' || filter_var($address, FILTER_VALIDATE_IP) === false) {
        return false;
    }
    $packed = @inet_pton($address);
    if (!is_string($packed)) {
        return false;
    }
    if (strlen($packed) === 16 && substr($packed, 0, 12) === str_repeat("\0", 10) . "\xff\xff") {
        return substr($packed, 12);
    }
    return $packed;
}

/** Loopback sind 127.0.0.0/8 und ::1 (auch als IPv4-gemappte Adresse). */
function e3dcWebAuthIsLoopbackAddress($address) {
    $packed = e3dcWebAuthPackAddress($address);
    if ($packed === false) {
        return false;
    }
    if (strlen($packed) === 4) {
        return ord($packed[0]) === 127;
    }
    return $packed === str_repeat("\0", 15) . "\x01";
}

/**
 * Adresse des Clients für die Fehlversuchssperre.
 *
 * Maßgeblich ist REMOTE_ADDR. Nur wenn die Verbindung von einer lokalen
 * Loopback-Adresse kommt (etwa ein lokal angebundener Tunnel), wird eine
 * syntaktisch gültige CF-Connecting-IP verwendet. Aus dem Netz kommende
 * Anfragen können sich damit keine fremde Adresse geben. X-Forwarded-For
 * wird bewusst nicht ausgewertet.
 */
function e3dcWebAuthClientAddress() {
    $remoteAddr = trim((string)($_SERVER['REMOTE_ADDR'] ?? ''));
    if (e3dcWebAuthIsLoopbackAddress($remoteAddr)) {
        $tunnelAddr = trim((string)($_SERVER['HTTP_CF_CONNECTING_IP'] ?? ''));
        if ($tunnelAddr !== '' && filter_var($tunnelAddr, FILTER_VALIDATE_IP) !== false) {
            return $tunnelAddr;
        }
    }
    return $remoteAddr;
}

/**
 * Sperrbereich einer Adresse: IPv4 die Adresse selbst, IPv6 das /64-Präfix.
 * Ein Gerät mit wechselnden IPv6-Privacy-Adressen bleibt so derselbe Client.
 */
function e3dcWebAuthAddressScope($address) {
    $packed = e3dcWebAuthPackAddress($address);
    if ($packed === false) {
        $address = trim((string)$address);
        return $address === '' ? 'unknown' : 'raw:' . $address;
    }
    if (strlen($packed) === 4) {
        return inet_ntop($packed);
    }
    return inet_ntop(substr($packed, 0, 8) . str_repeat("\0", 8)) . '/64';
}

/**
 * Sperrschlüssel je Client-Adresse. Der User-Agent gehört bewusst nicht dazu,
 * sonst ließe sich die Sperre durch einen wechselnden User-Agent umgehen.
 */
function e3dcWebAuthClientKey() {
    return hash('sha256', e3dcWebAuthAddressScope(e3dcWebAuthClientAddress()));
}

/** Meldet ein Problem der Fehlversuchsdatei einmal je Anfrage im PHP-Fehlerlog. */
function e3dcWebAuthReportStorageProblem($message) {
    static $reported = false;
    if ($reported) {
        return;
    }
    $reported = true;
    error_log('E3DC-Control Web-Anmeldung: ' . $message);
}

function e3dcWebAuthReadFailures() {
    $file = e3dcWebAuthFailureFile();
    if (!is_readable($file)) return [];
    $raw = @file_get_contents($file);
    $data = json_decode((string)$raw, true);
    return is_array($data) ? $data : [];
}

function e3dcWebAuthWriteFailures($data) {
    $file = e3dcWebAuthFailureFile();
    $dir = dirname($file);
    if (!is_dir($dir) || !is_writable($dir)) {
        e3dcWebAuthReportStorageProblem('Verzeichnis für Fehlversuche nicht beschreibbar (' . $dir . '), Fehlversuche werden nicht gespeichert.');
        return false;
    }
    $payload = json_encode($data, JSON_UNESCAPED_SLASHES);
    if (!is_string($payload)) {
        e3dcWebAuthReportStorageProblem('Fehlversuche ließen sich nicht als JSON kodieren.');
        return false;
    }
    try {
        $suffix = bin2hex(random_bytes(6));
    } catch (Throwable $e) {
        $suffix = (string)mt_rand();
    }
    $tmp = $file . '.' . getmypid() . '.' . $suffix . '.tmp';
    $written = @file_put_contents($tmp, $payload);
    if ($written !== strlen($payload)) {
        @unlink($tmp);
        e3dcWebAuthReportStorageProblem('Fehlversuche konnten nicht vollständig geschrieben werden (' . $file . ').');
        return false;
    }
    @chmod($tmp, 0664);
    if (!@rename($tmp, $file)) {
        @unlink($tmp);
        e3dcWebAuthReportStorageProblem('Fehlversuchsdatei konnte nicht ersetzt werden (' . $file . ').');
        return false;
    }
    return true;
}

/**
 * Exklusive Sperre für Lesen, Ändern und Schreiben der Fehlversuchsdatei.
 * Gelingt sie nicht, läuft der Vorgang wie bisher ohne Sperre weiter und das
 * Problem wird gemeldet; die Anmeldung wird dadurch nicht blockiert.
 */
function e3dcWebAuthAcquireFailureLock() {
    $lockFile = e3dcWebAuthFailureFile() . '.lock';
    $existed = file_exists($lockFile);
    $handle = @fopen($lockFile, 'c');
    if ($handle === false) {
        e3dcWebAuthReportStorageProblem('Sperrdatei für Fehlversuche nicht nutzbar (' . $lockFile . ').');
        return null;
    }
    if (!@flock($handle, LOCK_EX)) {
        @fclose($handle);
        e3dcWebAuthReportStorageProblem('Sperre für Fehlversuche nicht erhalten (' . $lockFile . ').');
        return null;
    }
    if (!$existed) {
        @chmod($lockFile, 0664);
    }
    return $handle;
}

function e3dcWebAuthReleaseFailureLock($handle) {
    if (is_resource($handle)) {
        @flock($handle, LOCK_UN);
        @fclose($handle);
    }
}

function e3dcWebAuthPruneFailures($data, $now = null) {
    $now = $now ?? time();
    $pruned = [];
    foreach ($data as $key => $record) {
        if (!is_array($record)) continue;
        $lastTs = (int)($record['last_ts'] ?? 0);
        $lockedUntil = (int)($record['locked_until'] ?? 0);
        if ($lockedUntil > $now || ($now - $lastTs) <= WEB_AUTH_FAILURE_WINDOW_S) {
            $pruned[$key] = $record;
        }
    }
    return $pruned;
}

function e3dcWebAuthLockRemaining($clientKey = null) {
    $clientKey = $clientKey ?? e3dcWebAuthClientKey();
    $now = time();
    $data = e3dcWebAuthPruneFailures(e3dcWebAuthReadFailures(), $now);
    $record = $data[$clientKey] ?? [];
    $lockedUntil = (int)($record['locked_until'] ?? 0);
    return max(0, $lockedUntil - $now);
}

/** Zählt einen Fehlversuch im Eintrag eines Clients (ohne Dateizugriff). */
function e3dcWebAuthNextFailureRecord($record, $now) {
    $record = is_array($record) ? $record : ['count' => 0, 'first_ts' => $now, 'last_ts' => 0, 'locked_until' => 0];
    if (($now - (int)($record['first_ts'] ?? 0)) > WEB_AUTH_FAILURE_WINDOW_S) {
        $record = ['count' => 0, 'first_ts' => $now, 'last_ts' => 0, 'locked_until' => 0];
    }
    $record['count'] = (int)($record['count'] ?? 0) + 1;
    $record['last_ts'] = $now;
    if ($record['count'] >= WEB_AUTH_FAILURE_LIMIT) {
        $record['locked_until'] = $now + WEB_AUTH_FAILURE_WINDOW_S;
    }
    return $record;
}

function e3dcWebAuthRecordFailure($clientKey = null) {
    $clientKey = $clientKey ?? e3dcWebAuthClientKey();
    $lock = e3dcWebAuthAcquireFailureLock();
    try {
        $now = time();
        $data = e3dcWebAuthPruneFailures(e3dcWebAuthReadFailures(), $now);
        $record = e3dcWebAuthNextFailureRecord($data[$clientKey] ?? null, $now);
        $data[$clientKey] = $record;
        e3dcWebAuthWriteFailures($data);
    } finally {
        e3dcWebAuthReleaseFailureLock($lock);
    }
    return max(0, (int)($record['locked_until'] ?? 0) - $now);
}

/**
 * Entscheidet einen PIN-Versuch (Login-Formular oder Header) atomar.
 *
 * Sperrprüfung, Ergebnis und Zählung laufen unter derselben exklusiven Sperre,
 * damit parallele Versuche die Grenze von WEB_AUTH_FAILURE_LIMIT Fehlversuchen
 * nicht überholen. Während einer Sperre wird auch die richtige PIN abgewiesen
 * und nichts gezählt. Ein Treffer löscht nur einen vorhandenen Eintrag; ohne
 * Eintrag wird die Fehlversuchsdatei nicht geschrieben. Gelingt die Sperre
 * nicht, läuft die Entscheidung wie bisher ohne Sperre.
 *
 * Liefert ['authenticated' => bool, 'lock_remaining' => Sekunden].
 */
function e3dcWebAuthDecideAttempt($clientKey, $pinMatches) {
    $lock = e3dcWebAuthAcquireFailureLock();
    try {
        $now = time();
        $data = e3dcWebAuthPruneFailures(e3dcWebAuthReadFailures(), $now);
        $record = $data[$clientKey] ?? null;
        $lockedUntil = is_array($record) ? (int)($record['locked_until'] ?? 0) : 0;
        if ($lockedUntil > $now) {
            return ['authenticated' => false, 'lock_remaining' => $lockedUntil - $now];
        }
        if ($pinMatches) {
            if ($record !== null) {
                unset($data[$clientKey]);
                e3dcWebAuthWriteFailures($data);
            }
            return ['authenticated' => true, 'lock_remaining' => 0];
        }
        $record = e3dcWebAuthNextFailureRecord($record, $now);
        $data[$clientKey] = $record;
        e3dcWebAuthWriteFailures($data);
        return ['authenticated' => false, 'lock_remaining' => max(0, (int)$record['locked_until'] - $now)];
    } finally {
        e3dcWebAuthReleaseFailureLock($lock);
    }
}

function e3dcWebAuthClearFailures($clientKey = null) {
    $clientKey = $clientKey ?? e3dcWebAuthClientKey();
    // Ohne Eintrag wird weder gesperrt noch geschrieben (kein Schreibzugriff je Widget-Abruf).
    if (!isset(e3dcWebAuthReadFailures()[$clientKey])) {
        return;
    }
    $lock = e3dcWebAuthAcquireFailureLock();
    try {
        $data = e3dcWebAuthReadFailures();
        if (isset($data[$clientKey])) {
            unset($data[$clientKey]);
            e3dcWebAuthWriteFailures($data);
        }
    } finally {
        e3dcWebAuthReleaseFailureLock($lock);
    }
}

/**
 * Sperrt Browserzugriffe fremder Origins fail-closed.
 *
 * Die Web-PIN ist weder eine Origin-Allowlist noch ein eigenständiger
 * Capability-Token. Insbesondere darf eine leere optionale Web-PIN niemals
 * dazu führen, dass eine beliebige Website Dashboard, Sitzung oder CSRF-Token
 * lesen kann. Eine künftige externe Browser-App braucht einen getrennten,
 * explizit konfigurierten Origin- und Tokenvertrag.
 */
function handleCORSAndExternalAuth() {
    $origin = $_SERVER['HTTP_ORIGIN'] ?? '';
    if (!empty($origin)) {
        header('Vary: Origin');
    }
    if (($_SERVER['REQUEST_METHOD'] ?? '') === 'OPTIONS') {
        http_response_code(403);
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode([
            'success' => false,
            'error' => 'Cross-Origin-Browserzugriff ist nicht freigegeben.',
        ]);
        exit;
    }
}

// CORS & Preflight-Handling sofort beim Laden ausführen
handleCORSAndExternalAuth();

/** Private, Loopback-, Link-Local- und Tailscale-Adressen (100.64.0.0/10); IPv6 ::1, fc00::/7 und fe80::/10. */
function e3dcHostIsPrivateAddress($address) {
    $packed = e3dcWebAuthPackAddress($address);
    if ($packed === false) return false;
    $bytes = array_values(unpack('C*', $packed));
    if (count($bytes) === 4) {
        [$a, $b] = $bytes;
        return $a === 10 || $a === 127 || ($a === 172 && $b >= 16 && $b <= 31) || ($a === 192 && $b === 168)
            || ($a === 169 && $b === 254) || ($a === 100 && $b >= 64 && $b <= 127);
    }
    return $packed === str_repeat("\0", 15) . "\x01" || ($bytes[0] & 0xFE) === 0xFC
        || ($bytes[0] === 0xFE && ($bytes[1] & 0xC0) === 0x80);
}

/**
 * Private IP-Adressen, einteilige Namen, der eigene Hostname und lokale Endungen gelten als lokal.
 * Öffentliche IP-Adressen (etwa eine Portfreigabe) gelten wie Domainnamen.
 */
function e3dcHostIsLocalName($rawHost) {
    $rawHost = (string)$rawHost;
    $host = strtolower(rtrim(preg_replace('/:\d+$/', '', $rawHost), '.'));
    if (preg_match('/^\[([^\]]+)\](?::\d+)?$/D', $rawHost, $parts)) {
        return filter_var($parts[1], FILTER_VALIDATE_IP, FILTER_FLAG_IPV6) !== false && e3dcHostIsPrivateAddress($parts[1]);
    }
    if (filter_var($host, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4)) return e3dcHostIsPrivateAddress($host);
    $ownHost = strtolower(rtrim((string)gethostname(), '.'));
    if (preg_match('/^[a-z0-9_-]+$/D', $host)
        || ($ownHost !== '' && ($host === $ownHost || $host === explode('.', $ownHost)[0]))) return true;
    foreach (['.local', '.lan', '.home', '.internal', '.home.arpa', '.localdomain', '.fritz.box', '.ts.net'] as $suffix) {
        if (str_ends_with($host, $suffix) && preg_match('/^[a-z0-9_.-]+$/D', $host)) return true;
    }
    return false;
}

/**
 * Beginn der Übergangsfrist für die Sperre: der erste Zugriff ohne Web-PIN über einen Domainnamen, eine öffentliche
 * Adresse oder von außerhalb des Heimnetzes, also der erste angezeigte Hinweis. So sieht jeder, der selbst von außen
 * zugreift, den Hinweis 14 Tage vor der Sperre. Gespeichert in data/, damit die Frist Neustarts übersteht. Ein
 * fehlender, unlesbarer oder unplausibler Beginn wird neu gesetzt; ist er nicht speicherbar, läuft die Frist weiter
 * (Hinweis statt Sperre). Rückbau, sobald Updates aus 5.5.8 und älter nicht mehr vorkommen.
 */
function e3dcHostLockGraceSince() {
    static $since = null;
    if ($since !== null) return $since;
    $file = '/var/www/html/data/web_host_lock_since.txt';
    $now = time();
    $raw = is_file($file) ? @file_get_contents($file, false, null, 0, 64) : false;
    if (is_string($raw) && preg_match('/^\s*(\d{10})\s*$/D', $raw, $match)
        && (int)$match[1] >= 1700000000 && (int)$match[1] <= $now + 86400) {
        return $since = (int)$match[1];
    }
    $handle = @fopen($file, is_file($file) ? 'c' : 'x');
    if ($handle === false || !@ftruncate($handle, 0) || @fwrite($handle, $now . "\n") === false) {
        error_log('E3DC-Control Domainzugriff ohne Web-PIN: Beginn der Übergangsfrist nicht speicherbar (' . $file . '), bis dahin nur Hinweis.');
    }
    if ($handle !== false) @fclose($handle);
    return $since = $now;
}

/**
 * Absender im Heimnetz: private Adresse oder IPv6 aus demselben /64-Netz wie die Adresse, auf der die Anfrage
 * ankam. Anders als der Host-Kopf lässt sich der Absender einer Verbindung über eine Portfreigabe nicht fälschen.
 */
function e3dcHostClientIsLocal() {
    $remote = trim((string)($_SERVER['REMOTE_ADDR'] ?? ''));
    if ($remote === '' || e3dcHostIsPrivateAddress($remote)) return true;
    $client = e3dcWebAuthPackAddress($remote);
    $server = e3dcWebAuthPackAddress((string)($_SERVER['SERVER_ADDR'] ?? ''));
    return is_string($client) && is_string($server) && strlen($client) === 16 && strlen($server) === 16
        && substr($client, 0, 8) === substr($server, 0, 8);
}

/**
 * Aufruf über einen Domainnamen, eine öffentliche IP-Adresse, ohne Host-Kopf oder von einem Absender außerhalb des
 * Heimnetzes, jeweils ohne Web-PIN und ohne bewusste Abwahl: aufgerufener Name, Herkunft und Zeitpunkt der Sperre
 * (14 Tage nach Fristbeginn), sonst null. Interne Aufrufe per PHP-CLI haben weder Anfragemethode noch Namen.
 */
function e3dcHostLockState() {
    if (!isset($_SERVER['HTTP_HOST']) && !isset($_SERVER['REQUEST_METHOD'])) return null;
    $conf = loadE3dcConfig();
    $cfg = is_array($conf['config'] ?? null) ? $conf['config'] : [];
    if ((string)($cfg['web_pin'] ?? '') !== '') return null;
    if ((string)($cfg['web_remote_pin_optout'] ?? '0') === '1') return null;
    $rawHost = (string)($_SERVER['HTTP_HOST'] ?? '');
    $extern = !e3dcHostClientIsLocal();
    if (!$extern && e3dcHostIsLocalName($rawHost)) return null;
    $lockAt = e3dcHostLockGraceSince() + 14 * 86400;
    return ['host' => $rawHost === '' ? '(ohne Namen)' : $rawHost, 'extern' => $extern, 'lock_at' => $lockAt];
}

/**
 * Ohne Web-PIN Domainnamen und öffentliche IP-Adressen nach Ablauf der Frist vor jeder Seitenausgabe abweisen
 * (Schutz gegen DNS-Rebinding und offenen Zugang aus dem Internet).
 */
function e3dcEnforceLocalHost() {
    $state = e3dcHostLockState();
    if ($state === null || time() < $state['lock_at']) return;
    $rawHost = $state['host'];
    http_response_code(421);
    $message = 'Zugriff über Domainnamen, öffentliche IP-Adressen und von außerhalb des Heimnetzes ist ohne Web-PIN gesperrt. Zum Freischalten die Oberfläche im Heimnetz über die IP-Adresse der Anlage '
        . 'oder einen lokalen Namen öffnen und im Config-Editor unter „System › Sicherheit und Zugang“ im Bereich „Sicherheit“ eine Web-PIN setzen. '
        . 'Wer bewusst ohne Web-PIN weiterarbeiten will, stellt dort „Domainzugriff ohne Web-PIN“ auf „Ja, bewusst ohne Web-PIN“.';
    $json = strtolower((string)($_SERVER['HTTP_X_REQUESTED_WITH'] ?? '')) === 'xmlhttprequest'
        || str_contains(strtolower((string)($_SERVER['HTTP_ACCEPT'] ?? '')), 'application/json')
        || preg_match('~(?:/api/|(?:^|/)(?:get_|set_|save_|webpush_api|api_))~', (string)($_SERVER['SCRIPT_NAME'] ?? ''));
    foreach (headers_list() as $header) {
        if (stripos($header, 'Content-Type: application/json') === 0) $json = true;
    }
    if ($json) {
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode(['success' => false, 'error' => $message], JSON_UNESCAPED_UNICODE);
    } else {
        header('Content-Type: text/html; charset=utf-8');
        echo '<!doctype html><html lang="de"><meta charset="utf-8"><title>Web-PIN erforderlich</title><h1>Web-PIN erforderlich</h1><p>'
            . htmlspecialchars($message, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') . '</p><p>Aufgerufen über: '
            . htmlspecialchars($rawHost, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8')
            . ($state['extern'] ? ' (von außerhalb des Heimnetzes)' : '') . '</p></html>';
    }
    exit;
}
e3dcEnforceLocalHost();

/** Hinweis während der Frist; leer mit Web-PIN, mit bewusster Abwahl und bei privaten Adressen oder lokalen Namen. */
function e3dcHostPinNoticeHtml() {
    $state = e3dcHostLockState();
    if ($state === null) return '';
    $esc = static fn($text) => htmlspecialchars((string)$text, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
    return '<div class="alert alert-warning m-2 e3dc-host-pin-notice" role="alert">'
        . '<strong>Web-PIN fehlt:</strong> Diese Oberfläche ist über „' . $esc($state['host']) . '“'
        . ($state['extern'] ? ' von außerhalb des Heimnetzes' : '') . ' ohne Web-PIN geöffnet. '
        . 'Ab dem ' . date('d.m.Y', $state['lock_at']) . ' ist der Zugriff über Domainnamen (eigene Domain, DynDNS, MyFRITZ, Reverse-Proxy) '
        . 'und öffentliche IP-Adressen (Portfreigabe) nur noch mit Web-PIN möglich; private IP-Adressen und lokale Namen bleiben frei. '
        . 'Web-PIN setzen: <a href="index.php?seite=config">Config-Editor</a> → „System › Sicherheit und Zugang“ → „Sicherheit“ → „Web-PIN“. '
        . 'Wer bewusst ohne Web-PIN weiterarbeiten will, stellt dort „Domainzugriff ohne Web-PIN“ auf „Ja, bewusst ohne Web-PIN“; '
        . 'dann entfällt dieser Hinweis, und der Zugriff bleibt wie bisher.</div>';
}

handleDiagnoseAck();

/**
 * Header der aktuellen Anfrage, wie der Webserver sie an PHP übergibt.
 * Kleine Hilfsfunktion, damit die Anmeldung ohne Webserver prüfbar bleibt.
 * Liefert ein leeres Array, wenn die SAPI keine Header-Liste anbietet.
 */
function e3dcWebAuthRequestHeaders() {
    foreach (['getallheaders', 'apache_request_headers'] as $reader) {
        if (function_exists($reader)) {
            $headers = @$reader();
            if (is_array($headers)) {
                return $headers;
            }
        }
    }
    return [];
}

/**
 * Wert des Headers Authorization. Apache mit mod_php legt ihn weder in
 * HTTP_AUTHORIZATION noch in REDIRECT_HTTP_AUTHORIZATION ab; dann wird er aus
 * der Header-Liste gelesen (Header-Name ohne Beachtung der Groß-/Kleinschreibung).
 */
function e3dcWebAuthAuthorizationHeader() {
    $serverValue = $_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? null;
    if ($serverValue !== null) {
        return (string)$serverValue;
    }
    foreach (e3dcWebAuthRequestHeaders() as $name => $value) {
        if (is_string($name) && strcasecmp($name, 'Authorization') === 0 && is_scalar($value)) {
            return (string)$value;
        }
    }
    return '';
}

/**
 * Seitenname aus der Anfrage: nur Buchstaben, Ziffern und Unterstrich.
 * Alles andere gilt wie keine Angabe, damit der Name nie als Code in der Seite landet.
 */
function e3dcRequestedPage($default) {
    $page = $_GET['seite'] ?? $default;
    return (is_string($page) && preg_match('/\A[A-Za-z0-9_]+\z/D', $page) === 1) ? $page : $default;
}

function isWebAuthenticated() {
    if (PHP_SAPI === 'cli') {
        return true;
    }
    $conf = loadE3dcConfig();

    if (
        !is_array($conf)
        || !empty($conf['error'])
        || !isset($conf['config'])
        || !is_array($conf['config'])
    ) {
        return false;
    }

    // 1. Session-basierte Anmeldung (normaler Browser)
    if (isset($_SESSION['web_authenticated']) && $_SESSION['web_authenticated'] === true) return true;

    $pin = $conf['config']['web_pin'] ?? '';
    if ($pin === '') return true; // Kein PIN gesetzt -> Jeder ist authentifiziert

    // 2. Token-basierte Anmeldung (für Widgets und externe Apps)
    $authHeader = e3dcWebAuthAuthorizationHeader();
    $token = '';
    if (preg_match('/Bearer\s+(.*)$/i', $authHeader, $matches)) {
        $token = trim($matches[1]);
    } elseif (isset($_SERVER['HTTP_X_API_PIN'])) {
        $token = trim($_SERVER['HTTP_X_API_PIN']);
    }

    if ($token === '') {
        return false;
    }

    // Header-Anmeldung unterliegt derselben Fehlversuchssperre wie das Login-Formular.
    // Das Ergebnis gilt für die ganze Anfrage, damit ein falsches Token bei
    // mehrfacher Prüfung nur einmal zählt.
    static $tokenResults = [];
    $resultKey = hash('sha256', $pin . "\0" . $token);
    if (array_key_exists($resultKey, $tokenResults)) {
        return $tokenResults[$resultKey];
    }

    // Der Vergleich läuft konstant-zeitig vor der Sperre; Sperrprüfung und Zählung
    // entscheidet e3dcWebAuthDecideAttempt atomar. Während einer Sperre wird auch
    // die richtige PIN abgewiesen, sonst bliebe das Rate-Orakel offen.
    $clientKey = e3dcWebAuthClientKey();
    $pinMatches = e3dcWebAuthHashEquals($pin, $token);
    $decision = e3dcWebAuthDecideAttempt($clientKey, $pinMatches);
    return $tokenResults[$resultKey] = ($decision['authenticated'] === true);
}

/** Dashboard-Daten bleiben im Heimnetz lesbar; lokale Proxys benötigen die Anmeldung. Gilt für Seiten und Datenabrufe. */
function e3dcDashboardReadAllowed() {
    $remote = trim((string)($_SERVER['REMOTE_ADDR'] ?? ''));
    return ($remote !== '' && !e3dcWebAuthIsLoopbackAddress($remote)
        && e3dcHostClientIsLocal() && e3dcHostIsLocalName((string)($_SERVER['HTTP_HOST'] ?? '')))
        || isWebAuthenticated();
}

function requireDashboardReadAuth($isAjax = true) {
    if (!e3dcDashboardReadAllowed()) requireWebAuth($isAjax);
}

function requireWebAuth($isAjax = true) {
    if (!isWebAuthenticated()) {
        if ($isAjax || (isset($_SERVER['HTTP_X_REQUESTED_WITH']) && strtolower($_SERVER['HTTP_X_REQUESTED_WITH']) == 'xmlhttprequest')) {
            http_response_code(403);
            echo json_encode(['success' => false, 'error' => 'PIN erforderlich', 'message' => 'Bitte zuerst mit PIN anmelden.']);
            exit;
        } else {
            header('Location: ' . getContextPageUrl('lock'));
            exit;
        }
    }
}

function e3dcCsrfToken() {
    if (empty($_SESSION['csrf_token']) || !is_string($_SESSION['csrf_token'])) {
        $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
    }
    return $_SESSION['csrf_token'];
}

function e3dcCsrfInput() {
    return '<input type="hidden" name="csrf_token" value="' . htmlspecialchars(e3dcCsrfToken(), ENT_QUOTES, 'UTF-8') . '">';
}

function e3dcRequireCsrfToken($isAjax = true) {
    $expected = e3dcCsrfToken();
    $sent = $_POST['csrf_token'] ?? ($_SERVER['HTTP_X_CSRF_TOKEN'] ?? '');
    if (!is_string($sent)) {
        $sent = '';
    }
    if ($sent === '' || !e3dcWebAuthHashEquals($expected, $sent)) {
        http_response_code(403);
        if ($isAjax || (isset($_SERVER['HTTP_X_REQUESTED_WITH']) && strtolower($_SERVER['HTTP_X_REQUESTED_WITH']) === 'xmlhttprequest')) {
            header('Content-Type: application/json; charset=utf-8');
            echo json_encode(['success' => false, 'ok' => false, 'error' => 'CSRF-Token ungültig', 'msg' => 'CSRF-Token ungültig. Bitte Seite neu laden.', 'message' => 'Bitte Seite neu laden.']);
        } else {
            echo 'Fehler: CSRF-Token ungültig. Bitte Seite neu laden.';
        }
        exit;
    }
}

// Die Dashboard-Ausnahme gilt ausschließlich für den Live-Sampler; Methode und CSRF bleiben verbindlich.
function e3dcRequirePostMutation($isAjax = true, $dashboardRead = false) {
    if (strtoupper((string)($_SERVER['REQUEST_METHOD'] ?? 'GET')) !== 'POST') {
        http_response_code(405);
        header('Allow: POST');
        if ($isAjax || (isset($_SERVER['HTTP_X_REQUESTED_WITH']) && strtolower($_SERVER['HTTP_X_REQUESTED_WITH']) === 'xmlhttprequest')) {
            header('Content-Type: application/json; charset=utf-8');
            echo json_encode([
                'success' => false,
                'ok' => false,
                'error' => 'Methode nicht erlaubt',
                'message' => 'Diese Aktion ist ausschließlich per POST erlaubt.',
            ]);
        } else {
            echo 'Fehler: Diese Aktion ist ausschließlich per POST erlaubt.';
        }
        exit;
    }
    if ($dashboardRead) requireDashboardReadAuth($isAjax);
    else requireWebAuth($isAjax);
    e3dcRequireCsrfToken($isAjax);
}

/** Rücksprung ausschließlich auf bekannte Ansichten der eigenen Anwendung. */
function e3dcWebLoginTarget($target) {
    if (!is_string($target) || $target === '' || preg_match('/[\x00-\x20\x7f\\\\]/', rawurldecode($target))) {
        return null;
    }
    $url = parse_url($target);
    if (!is_array($url) || isset($url['user']) || isset($url['pass'])) return null;
    if (isset($url['host']) || isset($url['scheme']) || str_starts_with($target, '//')) {
        $scheme = (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') ? 'https' : 'http';
        $origin = parse_url($scheme . '://' . ($_SERVER['HTTP_HOST'] ?? ''));
        if (!is_array($origin) || !isset($url['host']) || !isset($url['scheme'])
            || strtolower($url['scheme']) !== $scheme
            || strcasecmp($url['host'], $origin['host'] ?? '') !== 0
            || ($url['port'] ?? ($scheme === 'https' ? 443 : 80)) !== ($origin['port'] ?? ($scheme === 'https' ? 443 : 80))) {
            return null;
        }
    }
    $script = $_SERVER['SCRIPT_NAME'] ?? '/index.php';
    $entrypoint = basename($script) === 'mobile.php' ? 'mobile.php' : 'index.php';
    $path = $url['path'] ?? '';
    $directory = rtrim(dirname($script), '/');
    if ($path === '') $path = $entrypoint;
    if (!in_array($path, ['index.php', 'mobile.php', $directory . '/index.php', $directory . '/mobile.php'], true)) return null;
    $entrypoint = basename($path);
    parse_str($url['query'] ?? '', $query);
    $page = $query['seite'] ?? ($entrypoint === 'mobile.php' ? 'live' : 'dashboard');
    $pages = $entrypoint === 'mobile.php'
        ? ['live', 'forecast', 'hybrid', 'matter', 'fahrzeug', 'wallbox', 'vitals', 'config', 'waermepumpe', 'waermepumpe_vorschau', 'energiefluss_vorschau', 'history', 'langzeit', 'charging']
        : ['dashboard', 'matter', 'fahrzeug', 'wallbox', 'vitals', 'config', 'waermepumpe', 'waermepumpe_vorschau', 'energiefluss_vorschau', 'klima', 'langzeit', 'charging'];
    if (!is_string($page) || !in_array($page, $pages, true)) return null;
    // Aktionsparameter gehören nicht in einen Rücksprung nach der Anmeldung.
    $params = isset($query['seite']) ? ['seite' => $page] : [];
    if ($page === 'config' && ($query['expand'] ?? '') === 'tarifvorschau') {
        $params['expand'] = 'tarifvorschau';
    }
    return $entrypoint . ($params ? '?' . http_build_query($params) : '');
}

/** Das angeforderte Ziel bleibt auch bei einer falschen PIN im Formular erhalten. */
function e3dcWebLoginReturnTarget() {
    return e3dcWebLoginTarget($_GET['login_return'] ?? null)
        ?? e3dcWebLoginTarget($_SERVER['REQUEST_URI'] ?? null)
        ?? e3dcWebLoginTarget($_SERVER['HTTP_REFERER'] ?? null)
        ?? getContextPageUrl('dashboard');
}

function handleWebLogin() {
    if (isset($_POST['action']) && $_POST['action'] === 'web_login') {
        e3dcRequireCsrfToken(false);
        $conf = loadE3dcConfig();
        $pin = $conf['config']['web_pin'] ?? '';
        $clientKey = e3dcWebAuthClientKey();
        $pinMatches = $pin !== '' && isset($_POST['pin']) && e3dcWebAuthHashEquals($pin, $_POST['pin']);
        // Sperrprüfung, Ergebnis und Zählung atomar (siehe e3dcWebAuthDecideAttempt).
        $decision = e3dcWebAuthDecideAttempt($clientKey, $pinMatches);
        if ($decision['authenticated'] === true) {
            session_regenerate_id(true);
            $_SESSION['web_authenticated'] = true;
            unset($_SESSION['login_error']);
            unset($_SESSION['login_error_message']);
        } else {
            $lockRemaining = (int)$decision['lock_remaining'];
            $_SESSION['login_error'] = true;
            if ($lockRemaining > 0) {
                $_SESSION['login_error_message'] = 'Zu viele falsche PIN-Versuche. Zugriff für ' . ceil($lockRemaining / 60) . ' Minuten gesperrt.';
            } else {
                unset($_SESSION['login_error_message']);
            }
        }
        $returnTarget = e3dcWebLoginTarget($_POST['login_return'] ?? null)
            ?? e3dcWebLoginTarget($_SERVER['HTTP_REFERER'] ?? null)
            ?? getContextPageUrl('dashboard');
        if ($decision['authenticated'] === true) {
            header('Location: ' . $returnTarget);
        } else {
            header('Location: ' . getContextPageUrl('lock', ['login_return' => $returnTarget]));
        }
        exit;
    }
    if (isset($_POST['action']) && $_POST['action'] === 'web_logout') {
        e3dcRequirePostMutation(false);
        unset($_SESSION['web_authenticated']);
        session_regenerate_id(true);
        header('Location: ' . getContextPageUrl('dashboard'));
        exit;
    }
}

function handleDiagnoseAck() {
    if (isset($_GET['action']) && $_GET['action'] === 'ack_diagnose') {
        e3dcRequirePostMutation(true);
        $ackState = ['time' => time(), 'sizes' => []];
        $logFiles = [
            'energy_manager' => '/var/www/html/logs/energy_manager.log',
            'ha_manager'     => '/var/www/html/logs/ha_manager.log',
            'watchdog'       => '/var/www/html/logs/piguard.log',
            'notifier'       => '/var/www/html/logs/notification_manager.log',
            'bluelink'       => '/var/www/html/logs/bluelink_client.log',
            'mqtt_hub'       => '/var/www/html/logs/e3dc_mqtt_hub.log',
            'update'         => '/var/www/html/logs/update.log',
            'self_update'    => '/var/log/e3dc-control/web-update.log'
        ];
        foreach ($logFiles as $key => $file) {
            if (file_exists($file)) $ackState['sizes'][$key] = filesize($file);
        }
        $encoded = json_encode($ackState, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
        $published = is_string($encoded)
            ? e3dcPublishRuntimeCommandFile(
                '/var/www/html/ramdisk/diagnose_ack.json',
                $encoded . "\n",
                0664,
                '.diagnose_ack.'
            )
            : ['success' => false, 'message' => 'Die Diagnose-Quittierung konnte nicht kodiert werden.'];
        header('Content-Type: application/json');
        if (empty($published['success'])) {
            http_response_code(500);
            echo json_encode([
                'success' => false,
                'message' => (string)($published['message'] ?? 'Die Diagnose-Quittierung konnte nicht gespeichert werden.'),
            ], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
            exit;
        }
        echo json_encode(['success' => true, 'message' => 'Diagnosemeldungen wurden quittiert.']);
        exit;
    }
}

// ==================== ERROR HANDLING ====================

/**
 * Liefert das Log des HA Managers (AJAX).
 */
function handleHAManagerLog() {
    if (isset($_GET['action']) && $_GET['action'] === 'get_ha_log') {
        requireWebAuth(true);
        header('Content-Type: text/plain; charset=utf-8');
        $logFile = '/var/www/html/logs/ha_manager.log';
        if (file_exists($logFile) && is_readable($logFile)) {
            $last_lines = e3dcReadTextTailLines($logFile, 150, 1024 * 1024);
            echo "--- Letzte 150 Einträge aus ha_manager.log ---\n\n";
            echo implode("\n", $last_lines);
        } else {
            echo "Log-Datei nicht gefunden oder nicht lesbar unter: " . htmlspecialchars($logFile);
        }
        exit;
    }
}

/**
 * Setzt das Flag für einen Force-Refresh des Auto-SoC
 */
function e3dcBluelinkCredentialsConfigured($v4Path = '/var/www/html/data/e3dc_v4.json') {
    // Folgt dem Anmeldevertrag des Bluelink-Clients (load_bluelink_config und
    // _credentials_complete in bluelink_client.py): Benutzer ohne Randleerzeichen
    // und Passwort unverändert müssen gesetzt sein. Beide Werte liest der Client
    // nur aus der V4-Konfiguration; ein vorhandener oberster Schlüssel gilt auch
    // leer, sonst zählt ein nicht leerer Wert aus dem Block config. Ohne beide
    // Angaben gibt es weder Weck-Schaltfläche noch Fahrzeug-Anforderung.
    $v4Raw = e3dcReadRegularFileBound((string)$v4Path, 1048576);
    $v4 = is_string($v4Raw) ? @json_decode($v4Raw, true) : null;
    if (!is_array($v4)) {
        return false;
    }
    $nested = (isset($v4['config']) && is_array($v4['config'])) ? $v4['config'] : [];
    // Wie str(wert or leer) im Client: None, False, 0 und 0.0 zählen als leer;
    // Nicht-Skalare gelten als nicht gesetzt.
    $text = static function ($value) {
        if ($value === null || $value === false || $value === 0 || $value === 0.0 || !is_scalar($value)) {
            return '';
        }
        return (string)$value;
    };
    $resolve = static function ($key) use ($v4, $nested, $text) {
        if (array_key_exists($key, $v4)) {
            return $text($v4[$key]);
        }
        $value = $text($nested[$key] ?? null);
        return trim($value) !== '' ? $value : '';
    };
    return trim($resolve('bluelink_user')) !== '' && $resolve('bluelink_password') !== '';
}

function e3dcPublishRuntimeCommandFile($targetFile, $payload, $mode = 0664, $temporaryPrefix = '.e3dc_runtime.') {
    $targetFile = (string)$targetFile;
    $payload = (string)$payload;
    $mode = (int)$mode & 0777;
    $temporaryPrefix = preg_replace('/[^a-z0-9_.-]/i', '', (string)$temporaryPrefix);
    if ($targetFile === '' || $payload === '' || strlen($payload) > 1048576) {
        return ['success' => false, 'message' => 'Die Laufzeit-Anforderung besitzt keinen zulässigen Inhalt.'];
    }
    if (!in_array($mode, [0660, 0664], true) || $temporaryPrefix === '') {
        return ['success' => false, 'message' => 'Die Laufzeit-Anforderung besitzt keinen zulässigen Dateivertrag.'];
    }

    $targetDir = dirname($targetFile);
    $dirBefore = @lstat($targetDir);
    if (!is_array($dirBefore)
        || (((int)($dirBefore['mode'] ?? 0)) & 0170000) !== 0040000
        || is_link($targetDir)) {
        return ['success' => false, 'message' => 'Das Laufzeitverzeichnis ist nicht sicher verfügbar.'];
    }
    $targetBefore = @lstat($targetFile);
    if (is_array($targetBefore) && (
        (((int)($targetBefore['mode'] ?? 0)) & 0170000) !== 0100000
        || (int)($targetBefore['nlink'] ?? 0) !== 1
        || is_link($targetFile)
    )) {
        return ['success' => false, 'message' => 'Die vorhandene Laufzeit-Anforderung ist keine sichere reguläre Datei.'];
    }

    try {
        $suffix = bin2hex(random_bytes(16));
    } catch (Throwable $error) {
        return ['success' => false, 'message' => 'Die Laufzeit-Anforderung konnte nicht eindeutig erzeugt werden.'];
    }
    $temporary = $targetDir . '/' . $temporaryPrefix . $suffix . '.tmp';
    $oldUmask = @umask((~$mode) & 0777);
    $handle = @fopen($temporary, 'x+b');
    if (is_int($oldUmask)) @umask($oldUmask);
    if (!is_resource($handle)) {
        return ['success' => false, 'message' => 'Die Laufzeit-Anforderung konnte nicht exklusiv vorbereitet werden.'];
    }

    $published = false;
    try {
        $written = 0;
        $payloadLength = strlen($payload);
        while ($written < $payloadLength) {
            $count = @fwrite($handle, substr($payload, $written));
            if ($count === false || $count <= 0) break;
            $written += $count;
        }
        $flushed = $written === $payloadLength && @fflush($handle);
        if ($flushed && function_exists('fsync')) $flushed = @fsync($handle);
        $opened = @fstat($handle);
        $dirAfter = @lstat($targetDir);
        $targetAfter = @lstat($targetFile);
        $targetStable = is_array($targetBefore)
            ? (
                is_array($targetAfter)
                && (int)($targetAfter['dev'] ?? -1) === (int)($targetBefore['dev'] ?? -2)
                && (int)($targetAfter['ino'] ?? -1) === (int)($targetBefore['ino'] ?? -2)
            )
            : !is_array($targetAfter);
        $metadataOk = $flushed
            && is_array($opened)
            && ((((int)($opened['mode'] ?? 0)) & 0170000) === 0100000)
            && (int)($opened['nlink'] ?? 0) === 1
            && (int)($opened['size'] ?? -1) === $payloadLength
            && ((((int)($opened['mode'] ?? 0)) & 0777) === $mode)
            && is_array($dirAfter)
            && (int)($dirAfter['dev'] ?? -1) === (int)($dirBefore['dev'] ?? -2)
            && (int)($dirAfter['ino'] ?? -1) === (int)($dirBefore['ino'] ?? -2)
            && $targetStable;
        if (!$metadataOk || !@rename($temporary, $targetFile)) {
            return ['success' => false, 'message' => 'Die Laufzeit-Anforderung konnte nicht atomar veröffentlicht werden.'];
        }
        $published = true;
        // Der atomare Rename ist der Commitpunkt. Ein Verbraucher darf die
        // vollständig geschriebene Datei unmittelbar danach entfernen.
        return ['success' => true];
    } finally {
        @fclose($handle);
        if (!$published && (file_exists($temporary) || is_link($temporary))) {
            @unlink($temporary);
        }
    }
}

function e3dcInspectExactRuntimeCommandFile($targetFile, $payload, $mode = 0660) {
    $targetFile = (string)$targetFile;
    $payload = (string)$payload;
    $mode = (int)$mode & 0777;
    if ($targetFile === '' || $payload === '' || $mode !== 0660
        || !function_exists('posix_geteuid') || !function_exists('posix_getegid')) {
        return [
            'success' => false,
            'missing' => false,
            'collision' => true,
            'message' => 'Der exklusive Laufzeit-Dateivertrag ist nicht verfügbar.',
        ];
    }
    $targetDir = dirname($targetFile);
    $dirBefore = @lstat($targetDir);
    if (!is_array($dirBefore)
        || (((int)($dirBefore['mode'] ?? 0)) & 0170000) !== 0040000
        || is_link($targetDir)) {
        return [
            'success' => false,
            'missing' => false,
            'collision' => true,
            'message' => 'Das Elternverzeichnis des reservierten Laufzeitnamens ist nicht sicher gebunden.',
        ];
    }
    $before = @lstat($targetFile);
    if (!is_array($before)) {
        return ['success' => false, 'missing' => true, 'collision' => false];
    }
    $expectedUid = (int)posix_geteuid();
    $expectedGid = (int)posix_getegid();
    $metadataOk = ((((int)($before['mode'] ?? 0)) & 0170000) === 0100000)
        && !is_link($targetFile)
        && (int)($before['nlink'] ?? 0) === 1
        && (int)($before['uid'] ?? -1) === $expectedUid
        && (int)($before['gid'] ?? -1) === $expectedGid
        && ((((int)($before['mode'] ?? 0)) & 0777) === $mode)
        && (int)($before['size'] ?? -1) === strlen($payload);
    if (!$metadataOk) {
        return [
            'success' => false,
            'missing' => false,
            'collision' => true,
            'message' => 'Der reservierte Laufzeitname ist bereits mit einem fremden Dateivertrag belegt.',
        ];
    }
    $handle = @fopen($targetFile, 'rb');
    if (!is_resource($handle)) {
        @clearstatcache(true, $targetFile);
        return @lstat($targetFile) === false
            ? ['success' => false, 'missing' => true, 'collision' => false]
            : [
                'success' => false,
                'missing' => false,
                'collision' => true,
                'message' => 'Der reservierte Laufzeitname konnte nicht stabil gebunden werden.',
            ];
    }
    $content = @stream_get_contents($handle, strlen($payload) + 1);
    $opened = @fstat($handle);
    @fclose($handle);
    @clearstatcache(true, $targetFile);
    $after = @lstat($targetFile);
    $dirAfter = @lstat($targetDir);
    $stable = is_array($opened)
        && is_array($after)
        && is_array($dirAfter)
        && $content === $payload
        && (int)($dirAfter['dev'] ?? -1) === (int)($dirBefore['dev'] ?? -2)
        && (int)($dirAfter['ino'] ?? -1) === (int)($dirBefore['ino'] ?? -2)
        && (int)($opened['dev'] ?? -1) === (int)($before['dev'] ?? -2)
        && (int)($opened['ino'] ?? -1) === (int)($before['ino'] ?? -2)
        && (int)($after['dev'] ?? -1) === (int)($before['dev'] ?? -2)
        && (int)($after['ino'] ?? -1) === (int)($before['ino'] ?? -2)
        && (int)($opened['nlink'] ?? 0) === 1
        && (int)($after['nlink'] ?? 0) === 1
        && (int)($opened['uid'] ?? -1) === $expectedUid
        && (int)($opened['gid'] ?? -1) === $expectedGid
        && ((((int)($opened['mode'] ?? 0)) & 0777) === $mode)
        && (int)($opened['size'] ?? -1) === strlen($payload);
    return $stable
        ? ['success' => true, 'missing' => false, 'collision' => false, 'already_present' => true]
        : [
            'success' => false,
            'missing' => false,
            'collision' => true,
            'message' => 'Der reservierte Laufzeitname weicht vom exakten E3DC-Vertrag ab.',
        ];
}

function e3dcPublishIdempotentRuntimeCommandFile($targetFile, $payload, $mode = 0660, $temporaryPrefix = '.e3dc_exclusive.') {
    $targetFile = (string)$targetFile;
    $payload = (string)$payload;
    $mode = (int)$mode & 0777;
    $temporaryPrefix = preg_replace('/[^a-z0-9_.-]/i', '', (string)$temporaryPrefix);
    if ($targetFile === '' || $payload === '' || strlen($payload) > 4096
        || $mode !== 0660 || $temporaryPrefix === '') {
        return [
            'success' => false,
            'collision' => true,
            'message' => 'Die exklusive Laufzeit-Anforderung besitzt keinen zulässigen Vertrag.',
        ];
    }
    $existing = e3dcInspectExactRuntimeCommandFile($targetFile, $payload, $mode);
    if (!empty($existing['success'])) return $existing;
    if (empty($existing['missing'])) return $existing;

    $targetDir = dirname($targetFile);
    $dirBefore = @lstat($targetDir);
    if (!is_array($dirBefore)
        || (((int)($dirBefore['mode'] ?? 0)) & 0170000) !== 0040000
        || is_link($targetDir)) {
        return [
            'success' => false,
            'collision' => false,
            'message' => 'Das Laufzeitverzeichnis ist nicht sicher verfügbar.',
        ];
    }
    try {
        $suffix = bin2hex(random_bytes(16));
    } catch (Throwable $error) {
        return [
            'success' => false,
            'collision' => false,
            'message' => 'Die Laufzeit-Anforderung konnte nicht eindeutig vorbereitet werden.',
        ];
    }
    $temporary = $targetDir . '/' . $temporaryPrefix . $suffix . '.tmp';
    $oldUmask = @umask((~$mode) & 0777);
    $handle = @fopen($temporary, 'x+b');
    if (is_int($oldUmask)) @umask($oldUmask);
    if (!is_resource($handle)) {
        return [
            'success' => false,
            'collision' => false,
            'message' => 'Die Laufzeit-Anforderung konnte nicht exklusiv vorbereitet werden.',
        ];
    }
    $linked = false;
    try {
        $written = 0;
        $payloadLength = strlen($payload);
        while ($written < $payloadLength) {
            $count = @fwrite($handle, substr($payload, $written));
            if ($count === false || $count <= 0) break;
            $written += $count;
        }
        $flushed = $written === $payloadLength && @fflush($handle);
        if ($flushed && function_exists('fsync')) $flushed = @fsync($handle);
        $opened = @fstat($handle);
        $dirAfter = @lstat($targetDir);
        @clearstatcache(true, $targetFile);
        $targetAfter = @lstat($targetFile);
        $prepared = $flushed
            && is_array($opened)
            && ((((int)($opened['mode'] ?? 0)) & 0170000) === 0100000)
            && (int)($opened['nlink'] ?? 0) === 1
            && (int)($opened['uid'] ?? -1) === (int)posix_geteuid()
            && (int)($opened['gid'] ?? -1) === (int)posix_getegid()
            && ((((int)($opened['mode'] ?? 0)) & 0777) === $mode)
            && (int)($opened['size'] ?? -1) === $payloadLength
            && is_array($dirAfter)
            && (int)($dirAfter['dev'] ?? -1) === (int)($dirBefore['dev'] ?? -2)
            && (int)($dirAfter['ino'] ?? -1) === (int)($dirBefore['ino'] ?? -2)
            && !is_array($targetAfter);
        if (!$prepared) {
            return [
                'success' => false,
                'collision' => is_array($targetAfter),
                'message' => is_array($targetAfter)
                    ? 'Der reservierte Laufzeitname wurde konkurrierend belegt.'
                    : 'Die Laufzeit-Anforderung konnte nicht vollständig vorbereitet werden.',
            ];
        }
        // link() ist der atomare NOREPLACE-Commit: Ein vorhandener Zielname
        // wird weder überschrieben noch entfernt.
        if (!@link($temporary, $targetFile)) {
            $raced = e3dcInspectExactRuntimeCommandFile($targetFile, $payload, $mode);
            if (!empty($raced['success'])) return $raced;
            return [
                'success' => false,
                'collision' => true,
                'message' => 'Der reservierte Laufzeitname ist bereits abweichend belegt; nichts wurde überschrieben.',
            ];
        }
        $linked = true;
        if (!@unlink($temporary)) {
            return [
                'success' => false,
                'collision' => true,
                'message' => 'Die exklusive Anforderung besitzt nach dem Commit noch einen zusätzlichen Link.',
            ];
        }
        $linked = false;
        $final = e3dcInspectExactRuntimeCommandFile($targetFile, $payload, $mode);
        if (!empty($final['success'])) {
            $final['already_present'] = false;
            return $final;
        }
        if (!empty($final['missing'])) {
            return ['success' => true, 'consumed' => true, 'already_present' => false];
        }
        return $final;
    } finally {
        @fclose($handle);
        if (!$linked && (file_exists($temporary) || is_link($temporary))) {
            @unlink($temporary);
        }
    }
}

function e3dcRemoveRuntimeCommandFile($targetFile) {
    $targetFile = (string)$targetFile;
    $before = @lstat($targetFile);
    if (!is_array($before)) return ['success' => true, 'removed' => false];
    if (
        (((int)($before['mode'] ?? 0)) & 0170000) !== 0100000
        || (int)($before['nlink'] ?? 0) !== 1
        || is_link($targetFile)
    ) {
        return ['success' => false, 'removed' => false, 'message' => 'Die Laufzeit-Anforderung ist keine sichere reguläre Datei.'];
    }
    $handle = @fopen($targetFile, 'rb');
    $opened = is_resource($handle) ? @fstat($handle) : false;
    if (is_resource($handle)) @fclose($handle);
    @clearstatcache(true, $targetFile);
    $named = @lstat($targetFile);
    $stable = is_array($opened)
        && is_array($named)
        && (int)($opened['dev'] ?? -1) === (int)($before['dev'] ?? -2)
        && (int)($opened['ino'] ?? -1) === (int)($before['ino'] ?? -2)
        && (int)($named['dev'] ?? -1) === (int)($before['dev'] ?? -2)
        && (int)($named['ino'] ?? -1) === (int)($before['ino'] ?? -2)
        && (int)($named['nlink'] ?? 0) === 1;
    if (!$stable || !@unlink($targetFile)) {
        return ['success' => false, 'removed' => false, 'message' => 'Die Laufzeit-Anforderung konnte nicht bestätigt entfernt werden.'];
    }
    @clearstatcache(true, $targetFile);
    if (@lstat($targetFile) !== false) {
        return ['success' => false, 'removed' => false, 'message' => 'Die Laufzeit-Anforderung ist nach dem Entfernen weiterhin vorhanden.'];
    }
    return ['success' => true, 'removed' => true];
}

function e3dcPublishForceBluelinkFlag($flagFile, $requestedAt = null) {
    $flagFile = (string)$flagFile;
    $requestedAt = is_int($requestedAt) && $requestedAt > 0 ? $requestedAt : time();
    $flagDir = dirname($flagFile);
    $dirBefore = @lstat($flagDir);
    if (!is_array($dirBefore)
        || (((int)($dirBefore['mode'] ?? 0)) & 0170000) !== 0040000
        || is_link($flagDir)) {
        return ['success' => false, 'message' => 'Die Ramdisk für die Fahrzeug-Anforderung ist nicht sicher verfügbar.'];
    }
    try {
        $suffix = bin2hex(random_bytes(16));
    } catch (Throwable $error) {
        return ['success' => false, 'message' => 'Die Fahrzeug-Anforderung konnte nicht eindeutig erzeugt werden.'];
    }
    $temporary = $flagDir . '/.force_bluelink.' . $suffix . '.tmp';
    $oldUmask = umask(0002);
    $handle = @fopen($temporary, 'x+b');
    umask($oldUmask);
    if (!is_resource($handle)) {
        return ['success' => false, 'message' => 'Die Fahrzeug-Anforderung konnte nicht exklusiv vorbereitet werden.'];
    }

    $renamed = false;
    try {
        $payload = (string)$requestedAt . "\n";
        $written = 0;
        while ($written < strlen($payload)) {
            $count = @fwrite($handle, substr($payload, $written));
            if ($count === false || $count <= 0) break;
            $written += $count;
        }
        $flushed = $written === strlen($payload) && @fflush($handle);
        $opened = @fstat($handle);
        $dirAfter = @lstat($flagDir);
        $groupInfo = function_exists('posix_getgrnam') ? @posix_getgrnam('www-data') : false;
        $metadataOk = $flushed
            && is_array($opened)
            && ((((int)($opened['mode'] ?? 0)) & 0170000) === 0100000)
            && (int)($opened['nlink'] ?? 0) === 1
            && (int)($opened['size'] ?? -1) === strlen($payload)
            && ((((int)($opened['mode'] ?? 0)) & 0777) === 0664)
            && (!is_array($groupInfo) || (int)($opened['gid'] ?? -1) === (int)($groupInfo['gid'] ?? -2))
            && is_array($dirAfter)
            && (int)($dirAfter['dev'] ?? -1) === (int)($dirBefore['dev'] ?? -2)
            && (int)($dirAfter['ino'] ?? -1) === (int)($dirBefore['ino'] ?? -2);
        if (!$metadataOk || !@rename($temporary, $flagFile)) {
            return [
                'success' => false,
                'message' => 'Die Fahrzeug-Anforderung konnte nicht mit den benötigten Ramdisk-Rechten veröffentlicht werden.',
            ];
        }
        $renamed = true;
        // Der atomare Rename ist der Veröffentlichungspunkt. Der Bluelink-Client
        // darf die vollständig descriptorbestätigte Datei danach sofort verbrauchen.
        return ['success' => true, 'requested_at' => $requestedAt];
    } finally {
        @fclose($handle);
        if (!$renamed && (file_exists($temporary) || is_link($temporary))) {
            @unlink($temporary);
        }
    }
}

function handleForceSocUpdate() {
    if (isset($_GET['action']) && $_GET['action'] === 'force_soc') {
        e3dcRequirePostMutation(true);
        header('Content-Type: application/json');
        $flagFile = '/var/www/html/ramdisk/force_bluelink.flag';

        $fail = static function ($message, $status = 500) {
            http_response_code((int)$status);
            echo json_encode(['success' => false, 'message' => (string)$message]);
            exit;
        };

        if (!e3dcBluelinkCredentialsConfigured()) {
            $fail('Keine Bluelink-Zugangsdaten konfiguriert.', 400);
        }
        $flagResult = e3dcPublishForceBluelinkFlag($flagFile);
        if (empty($flagResult['success'])) {
            $fail((string)($flagResult['message'] ?? 'Die Fahrzeug-Anforderung konnte nicht bestätigt werden.'));
        }

        echo json_encode([
            'success' => true,
            'message' => 'Fahrzeug-Anforderung wurde sicher angenommen.',
        ]);
        exit;
    }
}

/**
 * Testet einen E3DC PM-Index per RSCP und gibt Plausibilität zurück (AJAX).
 */
function handleTestPmIndex() {
    if (isset($_GET['action']) && $_GET['action'] === 'test_pm_index') {
        requireWebAuth(true);
        header('Content-Type: application/json; charset=utf-8');
        $index = isset($_GET['index']) ? (int)$_GET['index'] : (isset($_POST['index']) ? (int)$_POST['index'] : 2);
        if ($index < 0 || $index > 7) {
            echo json_encode(['success' => false, 'error' => 'invalid_index', 'message' => 'Ungültiger PM-Index (erlaubt 0..7)']);
            exit;
        }
        $paths = function_exists('getInstallPaths') ? getInstallPaths() : [];
        $installPath = !empty($paths['valid']) ? rtrim($paths['install_path'], '/') : '';
        $script = $installPath . '/Installer/probe_pm.py';
        if (!file_exists($script)) {
            $script = '/var/www/html/Installer/probe_pm.py';
        }
        if (!file_exists($script)) {
            echo json_encode(['success' => false, 'error' => 'script_missing', 'message' => 'Test-Skript probe_pm.py nicht gefunden']);
            exit;
        }
        $python = file_exists('/opt/venv/bin/python3') ? '/opt/venv/bin/python3' : '/usr/bin/python3';
        $process = e3dcRunArgvProcess([$python, $script, '--index', (string)$index, '--json'], 5.0);
        if (!$process['success'] && empty($process['stdout'])) {
            echo json_encode([
                'success' => false,
                'error' => $process['timed_out'] ? 'timeout' : 'exec_error',
                'message' => $process['timed_out'] ? 'Zeitüberschreitung bei RSCP-Messung (5s)' : ('Ausführung fehlgeschlagen: ' . ($process['error'] ?: $process['stderr'])),
            ], JSON_UNESCAPED_UNICODE);
            exit;
        }
        $json = @json_decode((string)$process['stdout'], true);
        if (is_array($json)) {
            echo json_encode($json, JSON_UNESCAPED_UNICODE);
        } else {
            echo json_encode([
                'success' => false,
                'error' => 'json_parse_error',
                'message' => 'Ungültige Antwort von probe_pm.py: ' . trim((string)$process['stdout'] . ' ' . (string)$process['stderr']),
            ], JSON_UNESCAPED_UNICODE);
        }
        exit;
    }
}

/**
 * Liefert System-Logs für das Diagnose-Fenster (AJAX).
 */
function e3dcReadWallboxCommandGateEvents($limit = 12) {
    $limit = max(1, min(50, (int)$limit));
    $file = '/var/www/html/logs/wallbox_command_audit.log';
    if (!is_readable($file)) return [];
    $lines = @file($file, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
    if (!$lines) return [];
    $events = [];
    for ($i = count($lines) - 1; $i >= 0 && count($events) < $limit; $i--) {
        $row = @json_decode($lines[$i], true);
        if (is_array($row)) $events[] = $row;
    }
    return $events;
}

function e3dcWallboxCommandGateDecisionLabel($decision) {
    $decision = strtolower(trim((string)$decision));
    if ($decision === 'allowed') return 'erlaubt';
    if ($decision === 'blocked') return 'blockiert';
    if ($decision === 'one_shot_allowed') return 'einmalig erlaubt';
    return $decision !== '' ? $decision : 'unbekannt';
}

function e3dcWallboxCommandGateDecisionColor($decision) {
    $decision = strtolower(trim((string)$decision));
    if ($decision === 'allowed') return 'success';
    if ($decision === 'blocked') return 'danger';
    if ($decision === 'one_shot_allowed') return 'warning';
    return 'secondary';
}

function e3dcWallboxCommandGatePayloadText($payload) {
    if ($payload === null || $payload === '') return '--';
    if (is_array($payload)) {
        $parts = [];
        foreach (['target_amp', 'amp', 'max_amp', 'phases', 'force_state', 'mode', 'is_heartbeat'] as $key) {
            if (array_key_exists($key, $payload)) $parts[] = $key . '=' . $payload[$key];
        }
        if (!empty($parts)) return implode(', ', $parts);
        $json = json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        return substr((string)$json, 0, 160);
    }
    return substr((string)$payload, 0, 160);
}

function e3dcWallboxCommandGateTimestampText($ts, $withRelative = true) {
    if ($ts === null || $ts === '' || !is_numeric($ts)) return '--';
    $timestamp = (int)floor((float)$ts);
    if ($timestamp <= 0) return '--';
    $absolute = date('d.m.Y H:i:s', $timestamp);
    if (!$withRelative) return $absolute;

    $eventDay = date('Y-m-d', $timestamp);
    $today = date('Y-m-d');
    $yesterday = date('Y-m-d', strtotime('-1 day'));
    if ($eventDay === $today) return 'Heute, ' . $absolute;
    if ($eventDay === $yesterday) return 'Gestern, ' . $absolute;
    return $absolute;
}

function e3dcFormatWallboxCommandGateLine($event) {
    if (!is_array($event)) return '';
    $ts = e3dcWallboxCommandGateTimestampText($event['ts'] ?? null, true);
    $wb = 'WB' . (int)($event['wb'] ?? 0);
    $decision = e3dcWallboxCommandGateDecisionLabel($event['decision'] ?? '');
    $driver = trim((string)($event['driver'] ?? ''));
    $action = trim((string)($event['action'] ?? ''));
    $reason = trim((string)($event['reason'] ?? ''));
    $payload = e3dcWallboxCommandGatePayloadText($event['payload'] ?? null);
    return $ts . ' | ' . $decision . ' | ' . $wb . ' | ' . $driver . ' | ' . $action . ' | ' . $reason . ' | ' . $payload;
}

function e3dcRenderWallboxCommandGateText($limit = 20) {
    $events = e3dcReadWallboxCommandGateEvents($limit);
    if (empty($events)) {
        return "Noch keine Wallbox-Command-Gate-Ereignisse vorhanden.\n\nSobald der Wallbox-Manager einen Schreibbefehl erlaubt oder blockiert, erscheint er hier.";
    }
    $last = $events[0];
    $out = "--- Wallbox Command-Gate Diagnose ---\n\n";
    $out .= "Zeitpunkt: " . e3dcWallboxCommandGateTimestampText($last['ts'] ?? null, true) . "\n";
    $out .= "Letzte Entscheidung: " . e3dcWallboxCommandGateDecisionLabel($last['decision'] ?? '') . "\n";
    $out .= "Wallbox: WB" . (int)($last['wb'] ?? 0) . "\n";
    $out .= "Treiber: " . ($last['driver'] ?? '--') . "\n";
    $out .= "Aktion: " . ($last['action'] ?? '--') . "\n";
    $out .= "Grund: " . ($last['reason'] ?? '--') . "\n";
    $out .= "Nutzlast: " . e3dcWallboxCommandGatePayloadText($last['payload'] ?? null) . "\n\n";
    $out .= "--- Letzte Ereignisse ---\n";
    foreach ($events as $event) {
        $out .= e3dcFormatWallboxCommandGateLine($event) . "\n";
    }
    return $out;
}

function e3dcDecisionHistoryFiles($prefix) {
    $files = array_merge(
        glob('/var/www/html/logs/' . $prefix . '*.jsonl') ?: [],
        glob('/var/www/html/logs/' . $prefix . '*.jsonl.gz') ?: []
    );
    rsort($files, SORT_STRING);
    return $files;
}

function e3dcLatestDecisionHistoryFile($prefix) {
    $files = e3dcDecisionHistoryFiles($prefix);
    return $files[0] ?? null;
}

function e3dcReadGzipJsonlTailRows($file, $limit = 20) {
    $limit = max(1, (int)$limit);
    if (!function_exists('gzopen') || !$file || !is_readable($file)) return [];
    $handle = @gzopen($file, 'rb');
    if (!$handle) return [];
    $lines = [];
    while (!gzeof($handle)) {
        $line = @gzgets($handle);
        if ($line === false) break;
        $line = trim($line);
        if ($line === '') continue;
        $lines[] = $line;
        if (count($lines) > $limit) {
            array_shift($lines);
        }
    }
    @gzclose($handle);
    $rows = [];
    foreach ($lines as $line) {
        $row = @json_decode($line, true);
        if (is_array($row)) $rows[] = $row;
    }
    return $rows;
}

function e3dcReadJsonlTailRows($file, $limit = 20, $maxBytes = 5242880) {
    $limit = max(1, (int)$limit);
    $maxBytes = max(65536, (int)$maxBytes);
    if (!$file || !is_readable($file)) return [];
    if (str_ends_with($file, '.gz')) {
        return e3dcReadGzipJsonlTailRows($file, $limit);
    }
    $size = @filesize($file);
    if ($size === false || $size <= 0) return [];
    $handle = @fopen($file, 'rb');
    if (!$handle) return [];
    $buffer = '';
    $pos = (int)$size;
    $chunkSize = 65536;
    while ($pos > 0 && substr_count($buffer, "\n") <= $limit && strlen($buffer) < $maxBytes) {
        $read = min($chunkSize, $pos);
        $pos -= $read;
        if (@fseek($handle, $pos) !== 0) break;
        $chunk = @fread($handle, $read);
        if ($chunk === false || $chunk === '') break;
        $buffer = $chunk . $buffer;
    }
    @fclose($handle);
    if ($buffer === '') return [];
    $lines = preg_split('/\r\n|\r|\n/', $buffer, -1, PREG_SPLIT_NO_EMPTY);
    if ($pos > 0 && count($lines) > 0) {
        array_shift($lines);
    }
    if (count($lines) > $limit) {
        $lines = array_slice($lines, -$limit);
    }
    $rows = [];
    foreach ($lines as $line) {
        $row = @json_decode($line, true);
        if (is_array($row)) $rows[] = $row;
    }
    return $rows;
}

function e3dcReadTextTailLines($file, $limit = 150, $maxBytes = 1048576, $skipEmpty = false) {
    $limit = max(1, (int)$limit);
    $maxBytes = max(65536, (int)$maxBytes);
    if (!$file || !is_readable($file)) return [];

    $size = @filesize($file);
    if ($size === false || $size <= 0) return [];

    $handle = @fopen($file, 'rb');
    if (!$handle) return [];

    $buffer = '';
    $pos = (int)$size;
    $chunkSize = 65536;
    while ($pos > 0 && substr_count($buffer, "\n") <= $limit && strlen($buffer) < $maxBytes) {
        $read = min($chunkSize, $pos);
        $pos -= $read;
        if (@fseek($handle, $pos) !== 0) break;
        $chunk = @fread($handle, $read);
        if ($chunk === false || $chunk === '') break;
        $buffer = $chunk . $buffer;
    }
    @fclose($handle);

    if ($buffer === '') return [];
    $flags = $skipEmpty ? PREG_SPLIT_NO_EMPTY : 0;
    $lines = preg_split('/\r\n|\r|\n/', $buffer, -1, $flags);
    if ($lines === false) return [];
    if (!$skipEmpty && end($lines) === '') array_pop($lines);
    if ($pos > 0 && count($lines) > 0) array_shift($lines);
    if (count($lines) > $limit) $lines = array_slice($lines, -$limit);
    $lines = array_map('e3dcEnsureUtf8Text', $lines);
    return $lines;
}

function e3dcReadLatestDecisionHistoryRows($prefix, $maxRows = 20) {
    $file = e3dcLatestDecisionHistoryFile($prefix);
    return e3dcReadJsonlTailRows($file, max(1, (int)$maxRows));
}

function e3dcWalkLatestDecisionHistoryRows($prefix, $callback) {
    $file = e3dcLatestDecisionHistoryFile($prefix);
    if (!$file || !is_readable($file) || !is_callable($callback)) return 0;
    $isGz = str_ends_with($file, '.gz');
    $handle = $isGz && function_exists('gzopen') ? @gzopen($file, 'rb') : @fopen($file, 'rb');
    if (!$handle) return 0;
    $count = 0;
    while ($isGz ? !gzeof($handle) : !feof($handle)) {
        $line = $isGz ? @gzgets($handle) : @fgets($handle);
        if ($line === false) break;
        $line = trim($line);
        if ($line === '') continue;
        $row = @json_decode($line, true);
        if (!is_array($row)) continue;
        $count++;
        $callback($row);
    }
    $isGz ? @gzclose($handle) : @fclose($handle);
    return $count;
}

function e3dcReadDecisionHistoryEventsByPrefix($prefix, $latestFile, $limit = 20) {
    $limit = max(1, min(80, (int)$limit));
    $events = [];
    $files = e3dcDecisionHistoryFiles($prefix);
    foreach ($files as $file) {
        $rows = e3dcReadJsonlTailRows($file, $limit - count($events));
        for ($i = count($rows) - 1; $i >= 0 && count($events) < $limit; $i--) {
            $events[] = $rows[$i];
        }
        if (count($events) >= $limit) break;
    }
    if (empty($events) && is_readable($latestFile)) {
        $row = @json_decode(@file_get_contents($latestFile), true);
        if (is_array($row)) $events[] = $row;
    }
    return $events;
}

function e3dcDecisionKpiPct($count, $total) {
    if ($total <= 0) return '0%';
    return number_format($count * 100.0 / $total, 1, ',', '.') . '%';
}

function e3dcRenderStorageDecisionDailyKpis() {
    $gridImport = 0; $gridImportCharge = 0; $houseTransient = 0; $freilaufSettling = 0; $stale = 0; $aboveSoft = 0; $aboveUnbounded = 0; $aboveHold = 0; $belowDischarge = 0; $gapAbsSum = 0.0; $gapCount = 0;
    $total = e3dcWalkLatestDecisionHistoryRows('storage_decision_history_', function($row) use (&$gridImport, &$gridImportCharge, &$houseTransient, &$freilaufSettling, &$stale, &$aboveSoft, &$aboveUnbounded, &$aboveHold, &$belowDischarge, &$gapAbsSum, &$gapCount) {
        $r5 = is_array($row['r5'] ?? null) ? $row['r5'] : [];
        $inputs = is_array($row['inputs'] ?? null) ? $row['inputs'] : [];
        $curve = is_array($row['curve'] ?? null) ? $row['curve'] : [];
        $grid = (float)($inputs['grid_w'] ?? 0);
        $bat = (float)($inputs['bat_w'] ?? 0);
        $wallboxW = (float)($inputs['wallbox_w'] ?? 0);
        $decision = is_array($row['decision'] ?? null) ? $row['decision'] : [];
        $state = (string)($decision['state'] ?? '');
        $owner = (string)($r5['control_owner'] ?? '');
        $rawGridCharge = ($grid > 500 && $bat > 100);
        $looksLikeHouseTransient = (
            $rawGridCharge
            && $owner === 'e3dc_auto'
            && abs($wallboxW) <= 100.0
            && in_array($state, ['parallel_auto', 'parallel_grid_relief_auto', 'parallel_evening_release'], true)
        );
        $gap = isset($curve['gap_pct']) && is_numeric($curve['gap_pct']) ? (float)$curve['gap_pct'] : null;
        $limit = array_key_exists('active_charge_limit_w', $r5) && is_numeric($r5['active_charge_limit_w']) ? (float)$r5['active_charge_limit_w'] : null;
        $limitSlack = $limit !== null ? max(300.0, $limit * 0.25) : 0.0;
        if (!empty($r5['grid_import_gt500']) || $grid > 500) $gridImport++;
        if (!empty($r5['house_load_transient']) || $looksLikeHouseTransient) $houseTransient++;
        if (!empty($r5['freilauf_settling_active'])) $freilaufSettling++;
        if (!empty($r5['grid_import_with_battery_charge']) || ($rawGridCharge && !$looksLikeHouseTransient)) $gridImportCharge++;
        if (!empty($r5['live_stale']) || !empty($inputs['live_stale'])) $stale++;
        if ($gap !== null) {
            $gapAbsSum += abs($gap); $gapCount++;
            if (!empty($r5['above_curve_soft_charge']) || ($gap > 1.0 && $bat > 100 && $limit !== null && $bat <= $limit + $limitSlack)) $aboveSoft++;
            if (!empty($r5['above_curve_unbounded_charge']) || ($gap > 1.0 && $bat > 100 && ($limit === null || $bat > $limit + $limitSlack))) $aboveUnbounded++;
            if (!empty($r5['above_curve_hold']) || ($gap > 1.0 && $bat <= 50)) $aboveHold++;
            if (!empty($r5['below_curve_discharge']) || ($gap < -2.0 && $bat < -100)) $belowDischarge++;
        }
    });
    if ($total <= 0) return '';
    $avgGap = $gapCount > 0 ? number_format($gapAbsSum / $gapCount, 2, ',', '.') . '%' : '--';
    return "R5 Tages-KPIs: Ø |Kurvenabweichung| " . $avgGap
        . " | Netzbezug >500W " . $gridImport . " (" . e3dcDecisionKpiPct($gridImport, $total) . ")"
        . " | Netzbezug+Akku laden " . $gridImportCharge
        . " | Hauslast-Transient " . $houseTransient
        . " | Freilauf-Settling " . $freilaufSettling
        . " | stale " . $stale
        . " | oberhalb weich geführt " . $aboveSoft
        . " | oberhalb auffällig " . $aboveUnbounded
        . " | oberhalb gehalten " . $aboveHold
        . " | unterhalb entladen " . $belowDischarge . "\n";
}

function e3dcRenderEnergyDecisionDailyKpis() {
    $offered = 0; $accepted = 0; $configured = 0; $connected = 0;
    $total = e3dcWalkLatestDecisionHistoryRows('energy_decision_history_', function($row) use (&$offered, &$accepted, &$configured, &$connected) {
        $decision = is_array($row['decision'] ?? null) ? $row['decision'] : [];
        $heatpump = is_array($row['heatpump'] ?? null) ? $row['heatpump'] : [];
        $state = (string)($decision['state'] ?? '');
        if (!empty($heatpump['configured'])) $configured++;
        if (!empty($heatpump['connected'])) $connected++;
        if (!empty($heatpump['budget_offered']) || strpos($state, '_boost') !== false || strpos($state, '_budget_frei') !== false || strpos($state, '_aktiv') !== false) $offered++;
        if (!empty($heatpump['accepting_power']) || (float)($heatpump['wp_power_w'] ?? 0) > 100) $accepted++;
    });
    if ($total <= 0) return '';
    return "R5 Tages-KPIs: WP konfiguriert " . e3dcDecisionKpiPct($configured, $total)
        . " | verbunden " . e3dcDecisionKpiPct($connected, $total)
        . " | Budget angeboten " . $offered
        . " | Leistung angenommen " . $accepted . "\n";
}

function e3dcRenderWallboxDecisionDailyKpis() {
    $stale = 0; $timeout = 0; $changes = 0; $setAmp = 0; $coreRows = 0; $contextRows = 0;
    $total = e3dcWalkLatestDecisionHistoryRows('wallbox_decision_history_', function($row) use (&$stale, &$timeout, &$changes, &$setAmp, &$coreRows, &$contextRows) {
        if (($row['_history']['record_type'] ?? '') === 'context') { $contextRows++; return; }
        $decision = is_array($row['decision'] ?? null) ? $row['decision'] : [];
        if (!empty($decision['core_wallboxes'])) { $coreRows++; return; }
        $inputs = is_array($row['inputs'] ?? null) ? $row['inputs'] : [];
        if (!empty($inputs['budget_stale'])) $stale++;
        if (!empty($inputs['budget_timeout'])) $timeout++;
        if (!empty($decision['made_changes'])) $changes++;
        if ((float)($inputs['set_amp'] ?? 0) > 0) $setAmp++;
    });
    $total -= $contextRows;
    if ($total <= 0) return '';
    if ($coreRows > 0) return "Tageshistorie: " . $total . " Einträge, davon " . $coreRows . " mit Regelkern\n";
    return "R5 Tages-KPIs: Budget stale " . $stale
        . " | Timeout " . $timeout
        . " | Schreibaktionen " . $changes
        . " | Sollstrom >0 " . $setAmp . "\n";
}

function e3dcReadStorageDecisionHistoryEvents($limit = 20) {
    return e3dcReadDecisionHistoryEventsByPrefix(
        'storage_decision_history_',
        '/var/www/html/ramdisk/storage_decision_latest.json',
        $limit
    );
}

function e3dcStorageDecisionModeText($decision) {
    if (!is_array($decision)) return '--';
    $mode = trim((string)($decision['mode_name'] ?? ''));
    $val = (int)($decision['val_w'] ?? 0);
    return ($mode !== '' ? $mode : '--') . ' ' . $val . 'W';
}

function e3dcFormatStorageDecisionLine($event) {
    if (!is_array($event)) return '';
    $ts = isset($event['ts']) ? date('d.m. H:i:s', (int)$event['ts']) : '--';
    $decision = is_array($event['decision'] ?? null) ? $event['decision'] : [];
    $inputs = is_array($event['inputs'] ?? null) ? $event['inputs'] : [];
    $curve = is_array($event['curve'] ?? null) ? $event['curve'] : [];
    $wallbox = is_array($event['wallbox'] ?? null) ? $event['wallbox'] : [];
    $r5 = is_array($event['r5'] ?? null) ? $event['r5'] : [];
    $state = trim((string)($decision['label'] ?? $decision['state'] ?? '--'));
    $reason = substr(trim((string)($decision['reason'] ?? '')), 0, 180);
    $soc = isset($inputs['soc']) ? number_format((float)$inputs['soc'], 1, ',', '.') . '%' : '--';
    $curveSoc = isset($curve['soc_now']) && $curve['soc_now'] !== null ? number_format((float)$curve['soc_now'], 1, ',', '.') . '%' : '--';
    $grid = (int)($inputs['grid_w'] ?? 0);
    $pv = (int)($inputs['pv_w'] ?? 0);
    $wbBudget = (int)($wallbox['budget_w'] ?? 0);
    $owner = trim((string)($r5['control_owner'] ?? ''));
    $contract = trim((string)($r5['contract_owner'] ?? ''));
    $execution = trim((string)($r5['execution_class'] ?? ''));
    return $ts . ' | ' . $state . ' | ' . e3dcStorageDecisionModeText($decision)
        . ' | SoC ' . $soc . ' / Kurve ' . $curveSoc
        . ($owner !== '' ? ' | Besitzer ' . $owner : '')
        . ($contract !== '' ? ' | Vertrag ' . $contract : '')
        . ($execution !== '' ? ' | Ausführung ' . $execution : '')
        . ' | Grid ' . $grid . 'W PV ' . $pv . 'W WB frei ' . $wbBudget . 'W'
        . ' | ' . $reason;
}

function e3dcRenderStorageDecisionHistoryText($limit = 30) {
    $events = e3dcReadStorageDecisionHistoryEvents($limit);
    if (empty($events)) {
        return "Noch keine Storage-Entscheidungshistorie vorhanden.\n\nDer neue Recorder schreibt nach dem nächsten Storage-Manager-Zyklus eine JSONL-Zeile pro Entscheidung.";
    }
    $last = $events[0];
    $decision = is_array($last['decision'] ?? null) ? $last['decision'] : [];
    $inputs = is_array($last['inputs'] ?? null) ? $last['inputs'] : [];
    $curve = is_array($last['curve'] ?? null) ? $last['curve'] : [];
    $wallbox = is_array($last['wallbox'] ?? null) ? $last['wallbox'] : [];
    $storageBudget = is_array($last['storage_budget'] ?? null) ? $last['storage_budget'] : [];
    $r5 = is_array($last['r5'] ?? null) ? $last['r5'] : [];
    $trace = is_array($last['trace'] ?? null) ? $last['trace'] : [];
    $out = "--- Speicher-Entscheidungsrecorder ---\n\n";
    $dailyKpis = e3dcRenderStorageDecisionDailyKpis();
    if ($dailyKpis !== '') $out .= $dailyKpis . "\n";
    $out .= "Letzte Entscheidung: " . ($decision['label'] ?? $decision['state'] ?? '--') . "\n";
    $out .= "RSCP: " . e3dcStorageDecisionModeText($decision) . "\n";
    $out .= "Priorität: " . ($decision['priority'] ?? '--') . " | Protected: " . (!empty($decision['protected']) ? 'ja' : 'nein') . "\n";
    $out .= "Regelbesitzer: " . ($r5['control_owner'] ?? '--');
    if (!empty($r5['contract_owner'])) {
        $out .= " | Vertrag: " . $r5['contract_owner'];
    }
    if (!empty($r5['execution_class'])) {
        $out .= " | Ausführung: " . $r5['execution_class'];
    }
    if (array_key_exists('active_charge_limit_w', $r5) && $r5['active_charge_limit_w'] !== null) {
        $out .= " | aktive Ladegrenze: " . (int)$r5['active_charge_limit_w'] . " W";
    }
    $out .= "\n";
    if (!empty($r5['above_curve_soft_charge']) || !empty($r5['above_curve_unbounded_charge']) || !empty($r5['grid_import_with_battery_charge']) || !empty($r5['house_load_transient']) || !empty($r5['freilauf_settling_active'])) {
        $r5Flags = [];
        if (!empty($r5['above_curve_soft_charge'])) $r5Flags[] = 'oberhalb weich geführt';
        if (!empty($r5['above_curve_unbounded_charge'])) $r5Flags[] = 'oberhalb auffällig';
        if (!empty($r5['grid_import_with_battery_charge'])) $r5Flags[] = 'Netzbezug mit Batterieladung';
        if (!empty($r5['house_load_transient'])) $r5Flags[] = 'Hauslast-Transient im E3DC-AUTO';
        if (!empty($r5['freilauf_settling_active'])) $r5Flags[] = 'Freilauf-Settling';
        $out .= "R5-Einstufung: " . implode(', ', $r5Flags) . "\n";
    }
    $out .= "SoC/Kurve: " . ($inputs['soc'] ?? '--') . "% / " . ($curve['soc_now'] ?? '--') . "% | Ziel: " . ($curve['target_soc'] ?? '--') . "%\n";
    $out .= "PV/Grid/Akku/Haus/WP/WB: "
        . (int)($inputs['pv_w'] ?? 0) . "W / "
        . (int)($inputs['grid_w'] ?? 0) . "W / "
        . (int)($inputs['bat_w'] ?? 0) . "W / "
        . (int)($inputs['home_w'] ?? 0) . "W / "
        . (int)($inputs['wp_w'] ?? 0) . "W / "
        . (int)($inputs['wallbox_w'] ?? 0) . "W\n";
    $out .= "Speicherbudget: Rahmen=" . (int)($storageBudget['storage_charge_request_w'] ?? $storageBudget['storage_req_w'] ?? 0)
        . "W, iFc=" . (int)($storageBudget['iFc_w'] ?? 0)
        . "W, iMin=" . (int)($storageBudget['iMinLade_w'] ?? 0)
        . "W, Verbraucher frei=" . (int)($storageBudget['free_for_consumers_w'] ?? 0) . "W\n";
    $out .= "Wallbox: Budget=" . (int)($wallbox['budget_w'] ?? 0)
        . "W, möglich=" . (int)($wallbox['possible_power_w'] ?? 0)
        . "W, ladbar=" . (
            array_key_exists('physical_chargeable', $wallbox) && $wallbox['physical_chargeable'] !== null
                ? ($wallbox['physical_chargeable'] ? 'ja' : 'nein')
                : '--'
        ) . "\n";
    $out .= "Grund: " . ($decision['reason'] ?? '--') . "\n\n";
    if (!empty($trace)) {
        $out .= "--- Letzte interne Trace-Schritte ---\n";
        foreach ($trace as $entry) {
            if (!is_array($entry)) continue;
            $out .= '- ' . ($entry['step'] ?? '--');
            if (isset($entry['action'])) $out .= ' / ' . $entry['action'];
            if (isset($entry['mode'])) $out .= ' / ' . $entry['mode'];
            if (isset($entry['val'])) $out .= ' ' . $entry['val'] . 'W';
            if (isset($entry['reason'])) $out .= ' | ' . $entry['reason'];
            $out .= "\n";
        }
        $out .= "\n";
    }
    $out .= "--- Letzte Entscheidungen ---\n";
    foreach ($events as $event) {
        $out .= e3dcFormatStorageDecisionLine($event) . "\n";
    }
    return $out;
}

function e3dcReadEmsReactionHistoryEvents($limit = 20) {
    return e3dcReadDecisionHistoryEventsByPrefix(
        'ems_reaction_history_',
        '/var/www/html/ramdisk/ems_reaction_latest.json',
        $limit
    );
}

function e3dcEmsReactionStatusLabel($status) {
    $status = (string)$status;
    $map = [
        'keine_ems_vorgabe' => 'keine EMS-Vorgabe',
        'ziel_eingehalten' => 'Ziel bereits eingehalten',
        'reagiert' => 'reagiert',
        'wartet' => 'wartet auf Akkuantwort',
        'keine_sichtbare_reaktion' => 'keine sichtbare Reaktion',
        'e3dc_autonom_lädt' => 'E3DC lädt autonom',
        'e3dc_lädt_trotz_limit' => 'E3DC lädt trotz Limit',
        'freigegeben' => 'EMS freigegeben',
        'wartet_freigabe' => 'wartet auf Freigabe',
        'grenze_überschritten' => 'Grenze überschritten',
    ];
    return $map[$status] ?? ($status !== '' ? $status : '--');
}

function e3dcFormatEmsReactionLine($event) {
    if (!is_array($event)) return '';
    $ts = isset($event['ts']) ? date('d.m. H:i:s', (int)$event['ts']) : '--';
    $command = is_array($event['command'] ?? null) ? $event['command'] : [];
    $current = is_array($event['current'] ?? null) ? $event['current'] : [];
    $reaction = is_array($event['reaction'] ?? null) ? $event['reaction'] : [];
    $context = is_array($event['context'] ?? null) ? $event['context'] : [];
    $kind = (string)($command['kind'] ?? '--');
    $maxCharge = (int)($command['max_charge_w'] ?? 0);
    $maxDischarge = (int)($command['max_discharge_w'] ?? 0);
    $status = e3dcEmsReactionStatusLabel($reaction['status'] ?? '');
    $reactionS = $reaction['reaction_s'] ?? null;
    $reactionText = is_numeric($reactionS) ? number_format((float)$reactionS, 1, ',', '.') . 's' : '--';
    return $ts . ' | ' . $status
        . ' | ' . $kind . ' Ladegrenze=' . $maxCharge . 'W Entladegrenze=' . $maxDischarge . 'W'
        . ' | Akku=' . (int)($current['bat_w'] ?? 0) . 'W Netz=' . (int)($current['grid_w'] ?? 0) . 'W PV=' . (int)($current['pv_w'] ?? 0) . 'W'
        . ' | Reaktion=' . $reactionText
        . ' | ' . ($context['label'] ?? $context['state'] ?? '--');
}

function e3dcRenderEmsReactionHistoryText($limit = 30) {
    $events = e3dcReadEmsReactionHistoryEvents($limit);
    if (empty($events)) {
        return "Noch keine EMS-Reaktionszeitdaten vorhanden.\n\nDer Storage Manager schreibt nach dem nächsten Zyklus die letzte EMS-Vorgabe und die beobachtete Akkuantwort.";
    }
    $last = $events[0];
    $command = is_array($last['command'] ?? null) ? $last['command'] : [];
    $before = is_array($last['before'] ?? null) ? $last['before'] : [];
    $current = is_array($last['current'] ?? null) ? $last['current'] : [];
    $live = is_array($last['live_ems'] ?? null) ? $last['live_ems'] : [];
    $reaction = is_array($last['reaction'] ?? null) ? $last['reaction'] : [];
    $context = is_array($last['context'] ?? null) ? $last['context'] : [];
    $reactionS = $reaction['reaction_s'] ?? null;
    $out = "--- EMS-Reaktionszeit ---\n\n";
    $out .= "Letzte Vorgabe: " . ($command['kind'] ?? '--')
        . " | LimitsUsed=" . (!empty($command['limits_used']) ? 'ja' : 'nein')
        . " | Laden max. " . (int)($command['max_charge_w'] ?? 0) . " W"
        . " | Entladen max. " . (int)($command['max_discharge_w'] ?? 0) . " W\n";
    $out .= "Status: " . e3dcEmsReactionStatusLabel($reaction['status'] ?? '')
        . " | Ladepfad: " . e3dcEmsReactionStatusLabel($reaction['charge_status'] ?? '')
        . " | Entladepfad: " . e3dcEmsReactionStatusLabel($reaction['discharge_status'] ?? '') . "\n";
    $out .= "Reaktionszeit: " . (is_numeric($reactionS) ? number_format((float)$reactionS, 1, ',', '.') . " s" : "--")
        . " | Alter der Vorgabe: " . number_format((float)($command['age_s'] ?? 0), 1, ',', '.') . " s\n";
    $out .= "Vorher: Akku " . (int)($before['bat_w'] ?? 0) . " W | Netz " . (int)($before['grid_w'] ?? 0) . " W | PV " . (int)($before['pv_w'] ?? 0) . " W\n";
    $out .= "Aktuell: Akku " . (int)($current['bat_w'] ?? 0) . " W | Netz " . (int)($current['grid_w'] ?? 0) . " W | PV " . (int)($current['pv_w'] ?? 0) . " W | SoC " . ($current['soc'] ?? '--') . "%\n";
    $out .= "RSCP-Rückmeldung: Limits aktiv=" . (
        array_key_exists('power_limits_active', $live)
            ? (!empty($live['power_limits_active']) ? 'ja' : 'nein')
            : '--'
        )
        . " | EMS max. Laden=" . (isset($live['ems_max_charge_power_w']) ? (int)$live['ems_max_charge_power_w'] . " W" : "--")
        . " | genutzt=" . (isset($live['used_charge_limit_w']) ? (int)$live['used_charge_limit_w'] . " W" : "--") . "\n";
    $out .= "Kontext: " . ($context['label'] ?? $context['state'] ?? '--')
        . " | Abregel aktiv=" . (!empty($context['abregel_active']) ? 'ja' : 'nein')
        . " | Druck=" . (int)($context['abregel_pressure_w'] ?? 0) . " W\n";
    $out .= "Hinweis: " . ($reaction['note'] ?? '--') . "\n";
    $out .= "Grund: " . ($command['reason'] ?? '--') . "\n\n";
    $out .= "--- Letzte Messpunkte ---\n";
    foreach ($events as $event) {
        $out .= e3dcFormatEmsReactionLine($event) . "\n";
    }
    return $out;
}

function e3dcReadEnergyDecisionHistoryEvents($limit = 20) {
    return e3dcReadDecisionHistoryEventsByPrefix(
        'energy_decision_history_',
        '/var/www/html/ramdisk/energy_decision_latest.json',
        $limit
    );
}

function e3dcHeatDecisionOwnerLabel($owner) {
    $owner = strtolower(trim((string)$owner));
    switch ($owner) {
        case 'predump_heatpump': return 'Pre-Dump';
        case 'market_plan_heatpump': return 'Marktfenster';
        case 'price_plan_heatpump': return 'Preisfenster';
        case 'legacy_price_heatpump': return 'Preis-Boost Legacy';
        case 'legacy_pv_pause':
        case 'source_recovery_heatpump':
        case 'quell_erholung':
            return 'Quell-Erholung';
        case 'manual_heatpump':
        case 'manual_ww_heatpump':
            return 'Manuell';
        case 'storage_budget_heatpump': return 'Wärmebudget';
        case 'none':
        case '':
            return 'Beobachtet';
        default: return $owner;
    }
}

function e3dcFormatEnergyDecisionLine($event) {
    if (!is_array($event)) return '';
    $ts = isset($event['ts']) ? date('d.m. H:i:s', (int)$event['ts']) : '--';
    $decision = is_array($event['decision'] ?? null) ? $event['decision'] : [];
    $inputs = is_array($event['inputs'] ?? null) ? $event['inputs'] : [];
    $heatpump = is_array($event['heatpump'] ?? null) ? $event['heatpump'] : [];
    $state = trim((string)($decision['state'] ?? '--'));
    $ownerLabel = e3dcHeatDecisionOwnerLabel($decision['heatpump_boost_owner'] ?? ($heatpump['owner'] ?? 'none'));
    $free = (int)($inputs['free_for_limbs_w'] ?? 0);
    $hpBudget = $inputs['heatpump_budget_w'] ?? null;
    $hold = (int)($heatpump['predump_hold_remaining_s'] ?? 0);
    $grid = (int)($inputs['grid_w'] ?? 0);
    $wp = (int)($heatpump['wp_power_w'] ?? 0);
    $suffix = '';
    if ($hold > 0) $suffix .= ' | Pre-Dump-Haltezeit ' . ceil($hold / 60) . ' min';
    if (!empty($heatpump['targets_reached'])) $suffix .= ' | Zieltemperatur erreicht';
    if (!empty($heatpump['protect_block'])) $suffix .= ' | WQ-Schutz';
    return $ts . ' | ' . $state . ' | Besitzer=' . $ownerLabel . ' | Budget=' . $free . 'W'
        . ($hpBudget !== null ? ' (WP ' . (int)$hpBudget . 'W)' : '')
        . ' | Netz=' . $grid . 'W | WP=' . $wp . 'W'
        . ' | ' . ($decision['reason'] ?? '--') . $suffix;
}

function e3dcRenderEnergyDecisionHistoryText($limit = 20) {
    $events = e3dcReadEnergyDecisionHistoryEvents($limit);
    if (empty($events)) {
        return "Noch keine Wärme-Entscheidungen vorhanden.\n\nSobald der Energy Manager läuft, erscheinen hier Budget, Wärme-Besitzer und Schutzgründe.";
    }
    $last = $events[0];
    $decision = is_array($last['decision'] ?? null) ? $last['decision'] : [];
    $inputs = is_array($last['inputs'] ?? null) ? $last['inputs'] : [];
    $heatpump = is_array($last['heatpump'] ?? null) ? $last['heatpump'] : [];
    $ownerLabel = e3dcHeatDecisionOwnerLabel($decision['heatpump_boost_owner'] ?? ($heatpump['owner'] ?? 'none'));
    $out = "--- Wärme-Entscheidungen ---\n\n";
    $dailyKpis = e3dcRenderEnergyDecisionDailyKpis();
    if ($dailyKpis !== '') $out .= $dailyKpis . "\n";
    $out .= "Letzte Entscheidung: " . ($decision['state'] ?? '--') . "\n";
    $out .= "Wärme-Besitzer: " . $ownerLabel . "\n";
    $out .= "Grund: " . ($decision['reason'] ?? '--') . "\n";
    $out .= "Speicher-Budget: " . (int)($inputs['free_for_limbs_w'] ?? 0) . " W\n";
    $out .= "WP-Budget: " . (isset($inputs['heatpump_budget_w']) ? (int)$inputs['heatpump_budget_w'] . " W" : "--") . "\n";
    $out .= "Pre-Dump aktiv: " . (!empty($heatpump['predump_active']) ? "ja" : "nein") . "\n";
    $out .= "Haltezeit Rest: " . (int)($heatpump['predump_hold_remaining_s'] ?? 0) . " s\n";
    $out .= "Schutz: " . (!empty($heatpump['protect_block']) ? "WQ-Schutz" : "OK") . "\n\n";
    $actions = is_array($decision['actions'] ?? null) ? $decision['actions'] : [];
    if (!empty($actions)) {
        $out .= "--- Aktionen im letzten Zyklus ---\n";
        foreach ($actions as $action) {
            if (!is_array($action)) continue;
            $out .= '- ' . ($action['action'] ?? '--') . ' / ' . ($action['owner'] ?? '--');
            if (isset($action['min_runtime_s'])) $out .= ' / Laufzeit ' . (int)$action['min_runtime_s'] . 's';
            if (isset($action['reason'])) $out .= ' / ' . $action['reason'];
            $out .= "\n";
        }
        $out .= "\n";
    }
    $out .= "--- Letzte Entscheidungen ---\n";
    foreach ($events as $event) {
        $out .= e3dcFormatEnergyDecisionLine($event) . "\n";
    }
    return $out;
}

function e3dcReadWallboxDecisionHistoryEvents($limit = 20) {
    $events = e3dcReadDecisionHistoryEventsByPrefix(
        'wallbox_decision_history_',
        '/var/www/html/ramdisk/wallbox_decision_latest.json',
        $limit
    );
    return array_values(array_filter($events, function($event) {
        return ($event['_history']['record_type'] ?? '') !== 'context';
    }));
}

function e3dcWallboxCoreDecisionText($event) {
    $cores = $event['decision']['core_wallboxes'] ?? [];
    if (!is_array($cores) || empty($cores)) return '';
    $states = ['idle' => 'Warten', 'hold' => 'Ladeangebot halten',
        'start_wait' => 'Ladebeginn abwarten', 'stop_wait' => 'Ladeende abwarten',
        'protection' => 'Schutzstopp', 'charging' => 'Laden', 'stopped' => 'Ladung beenden',
        'limited' => 'Ladestrom begrenzt',
        'phase_wait' => 'Phasenwechsel abwarten'];
    $lines = [];
    foreach ($cores as $id => $core) {
        if (!is_array($core)) continue;
        $budget = isset($core['budget_w']) && is_numeric($core['budget_w'])
            ? (string)(int)round((float)$core['budget_w']) . ' W' : 'unbekannt';
        $phases = in_array($core['phases'] ?? null, [1, 2, 3], true) ? ' | ' . (int)$core['phases'] . 'p' : '';
        $change = is_array($core['phase_change'] ?? null) && in_array($core['phase_change']['target_phases'] ?? null, [1, 3], true)
            ? ' | Wechsel auf ' . (int)$core['phase_change']['target_phases'] . 'p vorbereitet' : '';
        $lines[] = 'WB' . (int)$id . ': ' . trim((string)($core['sentence'] ?? ''))
            . ' | Zustand: ' . ($states[$core['state'] ?? ''] ?? 'Zustand unbekannt')
            . ' | Kernbudget: ' . $budget . $phases . $change;
    }
    foreach (($event['wallboxes'] ?? []) as $wb) {
        if (!is_array($wb) || isset($cores[(string)($wb['id'] ?? '')])) continue;
        $lines[] = 'WB' . (int)($wb['id'] ?? 0) . ': ' . ($wb['state'] ?? '--')
            . ' | ' . (int)($wb['amp'] ?? 0) . 'A | ' . (int)($wb['power_w'] ?? 0) . 'W'
            . (!empty($wb['state_reason']) ? ' | ' . $wb['state_reason'] : '');
    }
    return implode(' | ', $lines);
}

function e3dcFormatWallboxDecisionLine($event) {
    if (!is_array($event)) return '';
    $ts = isset($event['ts']) ? date('d.m. H:i:s', (int)$event['ts']) : '--';
    $coreText = e3dcWallboxCoreDecisionText($event);
    if ($coreText !== '') return $ts . ' | ' . $coreText;
    $decision = is_array($event['decision'] ?? null) ? $event['decision'] : [];
    $inputs = is_array($event['inputs'] ?? null) ? $event['inputs'] : [];
    $state = trim((string)($decision['state'] ?? '--'));
    $budget = (int)($inputs['effective_budget_w'] ?? 0);
    $cap = (int)($inputs['cap_amp'] ?? 0);
    $set = (int)($inputs['set_amp'] ?? 0);
    $battery = trim((string)($decision['battery_request'] ?? '--'));
    $reason = substr(trim((string)($decision['reason'] ?? '')), 0, 160);
    return $ts . ' | ' . $state . ' | Budget=' . $budget . 'W | Cap=' . $cap . 'A | Soll=' . $set . 'A | Akku=' . $battery . ' | ' . $reason;
}

function e3dcRenderWallboxDecisionHistoryText($limit = 20) {
    $events = e3dcReadWallboxDecisionHistoryEvents($limit);
    if (empty($events)) {
        return "Noch keine Wallbox-Entscheidungen vorhanden.\n\nSobald der Wallbox Manager läuft, erscheinen hier Budget, Start-/Stopgrund und Zustand je Wallbox.";
    }
    $last = $events[0];
    $decision = is_array($last['decision'] ?? null) ? $last['decision'] : [];
    $inputs = is_array($last['inputs'] ?? null) ? $last['inputs'] : [];
    $wallboxes = is_array($last['wallboxes'] ?? null) ? $last['wallboxes'] : [];
    $out = "--- Wallbox-Entscheidungen ---\n\n";
    $dailyKpis = e3dcRenderWallboxDecisionDailyKpis();
    if ($dailyKpis !== '') $out .= $dailyKpis . "\n";
    $coreText = e3dcWallboxCoreDecisionText($last);
    if ($coreText !== '') {
        $out .= "Letzte Entscheidung: " . $coreText . "\n\n";
    } else {
        $out .= "Letzte Entscheidung: " . ($decision['state'] ?? '--') . "\n";
        $out .= "Grund: " . ($decision['reason'] ?? '--') . "\n";
        $out .= "Budget: " . (int)($inputs['effective_budget_w'] ?? 0) . " W\n";
        $out .= "Sollstrom: " . (int)($inputs['set_amp'] ?? 0) . " A\n";
        $out .= "Akku-Anforderung: " . ($decision['battery_request'] ?? '--') . "\n\n";
        if (!empty($wallboxes)) {
            $out .= "--- Wallboxen ---\n";
            foreach ($wallboxes as $wb) {
                if (!is_array($wb)) continue;
                $out .= 'WB' . (int)($wb['id'] ?? 0) . ': ' . ($wb['state'] ?? '--')
                    . ' | ' . (int)($wb['amp'] ?? 0) . 'A'
                    . ' | ' . (int)($wb['power_w'] ?? 0) . "W";
                if (!empty($wb['state_reason'])) $out .= ' | ' . $wb['state_reason'];
                if (!empty($wb['rscp_error_active']) && !empty($wb['rscp_last_error'])) {
                    $out .= ' | RSCP-Fehler: ' . $wb['rscp_last_error'];
                }
                $out .= "\n";
            }
            $out .= "\n";
        }
    }
    $out .= "--- Letzte Entscheidungen ---\n";
    foreach ($events as $event) {
        $out .= e3dcFormatWallboxDecisionLine($event) . "\n";
    }
    return $out;
}

function e3dcEnsureUtf8Text($text) {
    $text = (string)$text;
    if ($text === '' || preg_match('//u', $text)) {
        return $text;
    }
    if (function_exists('mb_convert_encoding')) {
        $converted = @mb_convert_encoding($text, 'UTF-8', 'Windows-1252');
        if (is_string($converted) && preg_match('//u', $converted)) {
            return $converted;
        }
    }
    if (function_exists('iconv')) {
        $converted = @iconv('Windows-1252', 'UTF-8//TRANSLIT', $text);
        if (is_string($converted) && preg_match('//u', $converted)) {
            return $converted;
        }
    }
    $sanitized = preg_replace('/[^\x09\x0A\x0D\x20-\x7E]/', '?', $text);
    return is_string($sanitized) ? $sanitized : $text;
}

function handleSystemLog() {
    if (isset($_GET['action']) && $_GET['action'] === 'get_system_log') {
        requireWebAuth(true);
        header('Content-Type: text/plain; charset=utf-8');
        $logType = $_GET['log'] ?? '';

        $logFiles = [
            'storage_manager'=> '/var/www/html/logs/storage_manager.log',
            'storage_simulator'=> '/var/www/html/logs/storage_simulator.log',
            'energy_manager' => '/var/www/html/logs/energy_manager.log',
            'wallbox_manager'=> '/var/www/html/logs/wallbox_manager.log',
            'ha_manager'     => '/var/www/html/logs/ha_manager.log',
            'watchdog'       => '/var/www/html/logs/piguard.log',
            'notifier'       => '/var/www/html/logs/notification_manager.log',
            'bluelink'       => '/var/www/html/logs/bluelink_client.log',
            'mqtt_hub'       => '/var/www/html/logs/e3dc_mqtt_hub.log',
            'update'         => '/var/www/html/logs/update.log',
            'self_update'    => '/var/log/e3dc-control/web-update.log'
        ];

        if ($logType === 'docker') {
            if (file_exists('/.dockerenv')) {
                echo "Das System läuft in Docker.\n\nDas C++ Kern-Log (und andere Container-Ausgaben) können über die Konsole des Hosts abgerufen werden:\n";
                echo "=> sudo docker logs --tail 100 e3dc-control\n";
            } else {
                echo "Das System läuft nativ (Bare-Metal), nicht in Docker.";
            }
            exit;
        }

        if ($logType === 'watchtower') {
            if (file_exists('/.dockerenv')) {
                echo "Das System läuft in Docker.\n\nDas Watchtower-Log (Auto-Updater) kann über die Konsole des Hosts abgerufen werden:\n";
                echo "=> sudo docker logs --tail 100 watchtower\n";
            } else {
                echo "Watchtower ist nur bei Docker-Installationen verfügbar.";
            }
            exit;
        }

        if ($logType === 'wallbox_command_gate') {
            echo e3dcRenderWallboxCommandGateText(30);
            exit;
        }

        if ($logType === 'storage_decision_history') {
            echo e3dcRenderStorageDecisionHistoryText(40);
            exit;
        }

        if ($logType === 'ems_reaction_history') {
            echo e3dcRenderEmsReactionHistoryText(40);
            exit;
        }

        if ($logType === 'energy_decision_history') {
            echo e3dcRenderEnergyDecisionHistoryText(40);
            exit;
        }

        if ($logType === 'wallbox_decision_history') {
            echo e3dcRenderWallboxDecisionHistoryText(40);
            exit;
        }

        if ($logType === 'config_validation') {
            $file = '/var/www/html/ramdisk/config_validation.json';
            if (!file_exists($file)) {
                echo "Noch keine Config-Validator-Daten vorhanden.\n\nDer Storage Manager schreibt diese Datei im laufenden Betrieb in die Ramdisk.";
                exit;
            }
            $data = @json_decode(file_get_contents($file), true);
            if (!is_array($data)) {
                echo "Config-Validator-Daten konnten nicht gelesen werden.";
                exit;
            }

            $summary = $data['summary'] ?? [];
            $warnings = (int)($summary['warnings'] ?? 0);
            echo "--- Config-Validator Zusammenfassung ---\n\n";
            echo "Warnungen: " . $warnings . "\n";
            echo "Quelle: " . ($summary['source_order'] ?? 'unbekannt') . "\n";
            echo "Live-Daten: " . (!empty($summary['live_available']) ? "vorhanden" : "nicht vorhanden") . "\n";
            if (!empty($data['ts'])) {
                echo "Stand: " . date('d.m.Y H:i:s', (int)$data['ts']) . "\n";
            }

            $groupLabels = [
                'storage' => 'Speicher',
                'wallbox' => 'Wallbox',
                'consumer' => 'Verbraucher',
                'price' => 'Preise'
            ];
            foreach ($groupLabels as $group => $label) {
                $items = $data[$group] ?? [];
                if (!is_array($items)) continue;
                $groupWarnings = [];
                foreach ($items as $key => $item) {
                    if (!is_array($item) || ($item['severity'] ?? 'ok') !== 'warning') continue;
                    $groupWarnings[$key] = $item;
                }
                echo "\n--- " . $label . " ---\n";
                if (empty($groupWarnings)) {
                    echo "OK\n";
                    continue;
                }
                foreach (array_slice($groupWarnings, 0, 12, true) as $key => $item) {
                    $name = $item['label'] ?? $key;
                    $message = $item['message'] ?? 'Bitte Eingabe prüfen.';
                    $effective = array_key_exists('effective', $item) ? $item['effective'] : null;
                    $unit = $item['unit'] ?? '';
                    echo "- " . $name . " (" . $key . "): " . $message;
                    if ($effective !== null && $effective !== '') {
                        echo " [wirksam: " . $effective . ($unit ? " " . $unit : "") . "]";
                    }
                    echo "\n";
                }
                if (count($groupWarnings) > 12) {
                    echo "... weitere Warnungen in der Konfiguration sichtbar.\n";
                }
            }
            exit;
        }

        if ($logType === 'wp_status') {
            $luxFile = '/var/www/html/ramdisk/luxtronik.json';
            $idmFile = '/var/www/html/ramdisk/waermepumpe.json';
            $file = file_exists($idmFile) ? $idmFile : $luxFile;

            if (file_exists($file)) {
                $data = @json_decode(file_get_contents($file), true);
                if ($data) {
                    echo "--- Wärmepumpe Status & Diagnose ---\n\n";
                    echo "Quelle: " . basename($file) . "\n";
                    $wpTimestamp = null;
                    $wpTimestampRaw = $data['ts'] ?? null;
                    if (is_numeric($wpTimestampRaw)) {
                        $wpTimestamp = (float)$wpTimestampRaw;
                        if ($wpTimestamp > 100000000000.0) {
                            $wpTimestamp /= 1000.0;
                        }
                        $wpTimestamp = $wpTimestamp > 0 ? (int)floor($wpTimestamp) : null;
                    } elseif (is_string($wpTimestampRaw) && trim($wpTimestampRaw) !== '') {
                        $parsedWpTimestamp = strtotime($wpTimestampRaw);
                        $wpTimestamp = $parsedWpTimestamp !== false ? (int)$parsedWpTimestamp : null;
                    }
                    echo "Letztes Update: " . ($wpTimestamp !== null ? date('d.m.Y H:i:s', $wpTimestamp) : 'Unbekannt') . "\n";
                    if (array_key_exists('success', $data)) {
                        echo "Verbindung: " . (!empty($data['success']) ? "Erfolgreich" : "FEHLGESCHLAGEN") . "\n";
                    } elseif (!empty($data['error'])) {
                        echo "Verbindung: FEHLER GEMELDET\n";
                    } else {
                        echo "Verbindung: Statusdaten vorhanden; kein separates Erfolgsfeld gemeldet\n";
                    }
                    if (!empty($data['error'])) echo "System-Meldung: " . $data['error'] . "\n";

                    // Fehlerhistorie aus RAM-Disk (ws_data_error.json)
                    $wsErrFile = '/var/www/html/ramdisk/ws_data_error.json';
                    if (file_exists($wsErrFile)) {
                        $wsData = @json_decode(file_get_contents($wsErrFile), true);
                        if ($wsData) {
                            echo "\n--- Wärmepumpe Fehler-Historie ---\n";
                            krsort($wsData);
                            foreach ($wsData as $log) {
                                echo $log . "\n";
                            }
                        }
                    }
                } else { echo "Fehler beim Lesen der Daten-Datei."; }
            } else { echo "Keine Wärmepumpen-Daten vorhanden (waermepumpe.json/luxtronik.json fehlt)."; }
            exit;
        }

        if ($logType === 'wp_raw') {
            $luxFile = '/var/www/html/ramdisk/luxtronik.json';
            $idmFile = '/var/www/html/ramdisk/waermepumpe.json';
            $file = file_exists($idmFile) ? $idmFile : $luxFile;
            if (file_exists($file)) {
                $data = @json_decode(file_get_contents($file), true);
                if ($data) {
                    echo "--- Rohdaten (" . basename($file) . ") ---\n\n";
                    echo json_encode($data, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE);
                } else { echo "Fehler beim Lesen der JSON-Datei."; }
            } else { echo "Keine Wärmepumpen-Daten vorhanden."; }
            exit;
        }

        if (!array_key_exists($logType, $logFiles)) {
            echo "Ungültiger Log-Typ.";
            exit;
        }

        $isDocker = file_exists('/.dockerenv');
        $journalServices = [
            'storage_manager'   => ['type' => 'unit', 'name' => 'e3dc-storage-manager'],
            'storage_simulator' => ['type' => 'unit', 'name' => 'e3dc-storage-simulator'],
            'watchdog' => ['type' => 'tag', 'name' => 'PIGUARD'],
            'notifier' => ['type' => 'unit', 'name' => 'e3dc-notifier'],
            'bluelink' => ['type' => 'unit', 'name' => 'e3dc-bluelink'],
        ];

        if (!$isDocker && array_key_exists($logType, $journalServices)) {
            $j = $journalServices[$logType];
            if ($j['type'] === 'tag') {
                passthru("journalctl -t " . escapeshellarg($j['name']) . " -n 150 --no-pager --reverse 2>&1");
            } else {
                passthru("journalctl -u " . escapeshellarg($j['name']) . " -n 150 --no-pager --reverse 2>&1");
            }
            exit;
        }

        $logFile = $logFiles[$logType];
        if (file_exists($logFile) && is_readable($logFile)) {
            $lines = e3dcReadTextTailLines($logFile, 150, 1024 * 1024, true);
            if ($lines) {
                $last_lines = $lines;

                echo "--- Letzte " . count($last_lines) . " Einträge aus " . basename($logFile) . " ---\n\n";
                // Update-Logs sequenziell (richtig herum) anzeigen, Endlos-Logs umkehren (neueste oben)
                if ($logType === 'update' || $logType === 'self_update') {
                    echo implode("\n", $last_lines);
                } else {
                    echo implode("\n", array_reverse($last_lines));
                }
            } else {
                echo "Log-Datei ist leer: " . basename($logFile);
            }
        } else {
            if ($logType === 'self_update') {
                echo "Bisher wurde kein Web-Update durchgeführt (Log existiert noch nicht).";
            } else {
                echo "Log-Datei nicht gefunden oder nicht lesbar: " . basename($logFile);
            }
        }
        exit;
    }
}

/**
 * Prüft den Dateizugriff und zeigt eine benutzerfreundliche Fehlermeldung
 *
 * @param string $path Dateipfad
 * @param string $operation 'read', 'write', or 'exists'
 * @return bool|string true bei Erfolg, oder HTML mit Fehlermeldung
 */
function checkFileAccess($path, $operation = 'read') {
    // Sicherheit: Nur absolute Pfade oder relative im bekannten Verzeichnis
    if (strpos($path, '..') !== false) {
        return errorMessage("Ungültiger Pfad: Pfad-Traversal erkannt.");
    }

    if (!file_exists($path)) {
        return errorMessage(
            "Datei nicht gefunden",
            "Der Zugriff auf <code>" . htmlspecialchars($path) . "</code> ist fehlgeschlagen. " .
            "Möglicherweise existiert die Datei nicht oder der Pfad ist falsch."
        );
    }

    if ($operation === 'read' && !is_readable($path)) {
        return errorMessage(
            "Leseberechtigung fehlt",
            "Die Datei <code>" . htmlspecialchars($path) . "</code> kann nicht gelesen werden. " .
            "Die Dateiberechtigungen prüfen (chmod 755 oder 644)."
        );
    }

    if ($operation === 'write' && !is_writable($path)) {
        $parent = dirname($path);
        $isParentWritable = is_writable($parent) ? "ja" : "nein";

        return errorMessage(
            "Schreibberechtigung fehlt",
            "Die Datei <code>" . htmlspecialchars($path) . "</code> kann nicht geschrieben werden. " .
            "Die Dateiberechtigungen prüfen. Eltern-Verzeichnis schreibbar: " . $isParentWritable
        );
    }

    if ($operation === 'mkdir' && !is_dir($path)) {
        if (!@mkdir($path, 0755, true)) {
            return errorMessage(
                "Verzeichnis konnte nicht erstellt werden",
                "Das Verzeichnis <code>" . htmlspecialchars($path) .
                "</code> existiert nicht und konnte nicht erstellt werden."
            );
        }
    }

    return true;
}

/**
 * Formatiert eine Fehlermeldung als HTML-Box
 */
function errorMessage($title, $details = '') {
    $html = '<div class="error-box" style="background:var(--bs-danger-bg-subtle, #f8d7da); border-left:4px solid var(--bs-danger, #e74c3c); padding:20px; margin:20px 0; border-radius:4px;">';
    $html .= '<h3 style="color:var(--bs-danger-text-emphasis, #842029); margin-top:0;">' . htmlspecialchars($title) . '</h3>';
    if ($details) {
        $html .= '<p style="margin:10px 0 0 0; color:var(--bs-body-color, #334155); line-height:1.6;">' . $details . '</p>';
    }
    $html .= '</div>';
    return $html;
}

// ==================== INSTALL PATH ====================

/** Liest eine kleine reguläre JSON-Metadatendatei; symbolische Links sind keine Autorität. */
function e3dcReadPathMetadata($file) {
    if (!is_string($file) || $file === '' || !is_file($file) || is_link($file) || !is_readable($file)) {
        return [];
    }
    $size = @filesize($file);
    if ($size === false || $size < 2 || $size > 1048576) return [];
    $data = @json_decode((string)@file_get_contents($file), true);
    if (!is_array($data)) return [];
    if (isset($data['config']) && is_array($data['config'])) {
        $nested = $data['config'];
        unset($data['config']);
        $data = array_replace($nested, $data);
    }
    return $data;
}

/** Prüft einen bestehenden Produktstamm anhand expliziter oder persistierter Autorität. */
function e3dcValidatedProductRoot($candidate) {
    $candidate = trim((string)$candidate);
    if ($candidate === '' || !str_starts_with($candidate, '/') || strpos($candidate, "\0") !== false) return null;
    $resolved = @realpath($candidate);
    if ($resolved === false || !is_dir($resolved)) return null;
    foreach (['VERSION', 'installer_main.py', 'Installer/installer_config.py'] as $marker) {
        if (!is_file($resolved . '/' . $marker)) return null;
    }
    return rtrim($resolved, '/');
}

function e3dcInvalidInstallPaths($reason) {
    return [
        'valid' => false,
        'error' => (string)$reason,
        'install_user' => '',
        'install_path' => '',
        'home_dir' => '',
        'venv_path' => '',
    ];
}

/**
 * Löst den exakten Release-Stamm aus expliziter Autorität oder Installermetadaten auf.
 * Benutzerverzeichnisse werden nicht durchsucht; Konto-, Installations- und Venv-Pfade werden nicht geraten.
 */
function getInstallPaths() {
    $v4File = '/var/www/html/data/e3dc_v4.json';
    $legacyFile = '/var/www/html/e3dc_paths.json';
    $v4Data = e3dcReadPathMetadata($v4File);
    $legacyData = e3dcReadPathMetadata($legacyFile);
    $metadata = !empty($v4Data['install_path']) ? $v4Data : $legacyData;

    $explicitRoot = trim((string)(getenv('E3DC_INSTALL_ROOT') ?: ''));
    $configuredRoot = trim((string)($metadata['install_path'] ?? ''));
    $sourceRoot = e3dcValidatedProductRoot(dirname(__DIR__));
    $containerRoot = is_file('/.dockerenv') ? e3dcValidatedProductRoot('/app/pi/Install') : null;
    $authoritativeRaw = $explicitRoot !== '' ? $explicitRoot : $configuredRoot;
    if ($authoritativeRaw !== '') {
        $installRoot = e3dcValidatedProductRoot($authoritativeRaw);
        if ($installRoot === null) return e3dcInvalidInstallPaths('Installationsmetadaten sind ungültig.');
    } else {
        $installRoot = $containerRoot ?: $sourceRoot;
    }
    if ($installRoot === null) return e3dcInvalidInstallPaths('Installationskontext fehlt.');
    if ($sourceRoot !== null && $sourceRoot !== $installRoot) {
        return e3dcInvalidInstallPaths('Installationsmetadaten und ausgeführter Release-Baum widersprechen sich.');
    }

    $installUser = trim((string)(getenv('E3DC_INSTALL_USER') ?: ($metadata['install_user'] ?? '')));
    if ($installUser === '' && function_exists('posix_getpwuid')) {
        $owner = @posix_getpwuid((int)@fileowner($installRoot));
        if (is_array($owner)) $installUser = trim((string)($owner['name'] ?? ''));
    }
    if ($installUser === '' || !preg_match('/^[A-Za-z0-9_.-]+$/', $installUser)) {
        return e3dcInvalidInstallPaths('Installationsbenutzer fehlt oder ist ungültig.');
    }

    $homeDir = trim((string)(getenv('E3DC_HOME_DIR') ?: ($metadata['home_dir'] ?? '')));
    if ($homeDir === '' && function_exists('posix_getpwnam')) {
        $account = @posix_getpwnam($installUser);
        if (is_array($account)) $homeDir = trim((string)($account['dir'] ?? ''));
    }
    if ($homeDir === '' || !str_starts_with($homeDir, '/') || !is_dir($homeDir)) {
        return e3dcInvalidInstallPaths('Home-Verzeichnis fehlt oder ist ungültig.');
    }
    $homeDir = (string)@realpath($homeDir);
    if ($homeDir === '') return e3dcInvalidInstallPaths('Home-Verzeichnis ist nicht auflösbar.');

    $venvPath = trim((string)(getenv('E3DC_VENV_PATH') ?: ($metadata['venv_path'] ?? '')));
    if ($venvPath !== '' && !str_starts_with($venvPath, '/')) {
        return e3dcInvalidInstallPaths('Venv-Pfad ist nicht absolut.');
    }

    return [
        'valid' => true,
        'error' => '',
        'install_user' => $installUser,
        'install_path' => $installRoot . '/',
        'home_dir' => $homeDir,
        'venv_path' => $venvPath,
    ];
}

function getInstallPath() {
    $paths = getInstallPaths();
    return $paths['install_path'];
}

/**
 * Ermittelt den korrekten Python-Interpreter (venv oder system).
 * Liest venv_name und venv_path aus e3dc_v4.json.
 */
function getPythonInterpreter() {
    $paths = getInstallPaths();
    $v4 = @json_decode(@file_get_contents('/var/www/html/data/e3dc_v4.json'), true);
    $v4 = is_array($v4) ? $v4 : [];
    $venvName = trim((string)($v4['venv_name'] ?? ''));

    // 1. Expliziter venv_path aus V4 Config
    if (!empty($v4['venv_path']) && file_exists($v4['venv_path'] . '/bin/python3')) {
        return $v4['venv_path'] . '/bin/python3';
    }

    // 2. Standard Pfad: home_dir / venv_name
    $venvPython = !empty($paths['valid']) && $venvName !== ''
        ? rtrim($paths['home_dir'], '/') . '/' . $venvName . '/bin/python3'
        : '';
    if ($venvPython !== '' && file_exists($venvPython) && is_executable($venvPython)) {
        return $venvPython;
    }

    // 3. Docker Fallback
    if (file_exists('/.dockerenv') && file_exists('/opt/venv/bin/python3')) {
        return '/opt/venv/bin/python3';
    }

    return '/usr/bin/python3';
}

/**
 * Löst einen explizit konfigurierten Python-Interpreter auf.
 * Keine PATH-Suche und kein aus POST-Daten zusammengesetzter Pfad.
 */
function e3dcGetTrustedPythonInterpreter() {
    $v4Path = '/var/www/html/data/e3dc_v4.json';
    $raw = is_readable($v4Path) ? @json_decode((string)@file_get_contents($v4Path), true) : null;
    $cfg = is_array($raw) ? $raw : [];
    if (isset($cfg['config']) && is_array($cfg['config'])) {
        $cfg = array_replace($cfg['config'], $cfg);
        unset($cfg['config']);
    }

    $candidates = [];
    $venvPath = trim((string)($cfg['venv_path'] ?? ''));
    if ($venvPath !== '' && str_starts_with($venvPath, '/')) {
        $candidates[] = rtrim($venvPath, '/') . '/bin/python3';
    }
    $homeDir = trim((string)($cfg['home_dir'] ?? ''));
    $venvName = trim((string)($cfg['venv_name'] ?? ''));
    if ($homeDir !== '' && $venvName !== '' && str_starts_with($homeDir, '/') && strpos($venvName, '/') === false) {
        $candidates[] = rtrim($homeDir, '/') . '/' . $venvName . '/bin/python3';
    }
    if (is_file('/.dockerenv')) {
        $candidates[] = '/opt/venv/bin/python3';
    }
    // Der Systeminterpreter ist ein fester, nicht durch Request-Daten steuerbarer
    // Kompatibilitätspfad für bestehende v5.3.2a-/v5.3.2b-Installationen ohne venv_path.
    $candidates[] = '/usr/bin/python3';

    foreach (array_values(array_unique($candidates)) as $candidate) {
        if (!str_starts_with($candidate, '/') || is_link($candidate) && @realpath($candidate) === false) continue;
        $resolved = @realpath($candidate);
        if ($resolved === false || !is_file($resolved) || !is_executable($candidate)) continue;
        return $candidate;
    }
    return null;
}

/**
 * Startet ein festes argv ohne Shell und liefert Exitcode, Timeout und Signal
 * getrennt zurück. stdout/stderr werden begrenzt, damit ein fehlerhafter
 * Prozess den PHP-Worker nicht unbegrenzt belegen kann.
 */
function e3dcRunArgvProcess(array $argv, $timeoutSeconds = 20.0, array $options = []) {
    $result = [
        'success' => false,
        'exit_code' => 127,
        'timed_out' => false,
        'signal' => 0,
        'stdout' => '',
        'stderr' => '',
        'error' => '',
        'duration_ms' => 0,
    ];
    if (empty($argv)) {
        $result['error'] = 'Leerer Prozessaufruf.';
        return $result;
    }
    $cleanArgv = [];
    foreach ($argv as $value) {
        if (!is_scalar($value) || strpos((string)$value, "\0") !== false) {
            $result['error'] = 'Ungültiges Prozessargument.';
            return $result;
        }
        $cleanArgv[] = (string)$value;
    }
    $executable = $cleanArgv[0];
    if (!str_starts_with($executable, '/') || !is_file($executable) || !is_executable($executable)) {
        $result['error'] = 'Interpreter oder Programm nicht verfügbar.';
        return $result;
    }
    $timeoutSeconds = max(0.1, min(600.0, (float)$timeoutSeconds));
    $maxOutput = max(1024, min(4 * 1024 * 1024, (int)($options['max_output_bytes'] ?? 65536)));
    $stdinPayload = $options['stdin'] ?? '';
    if (!is_string($stdinPayload)
        || strlen($stdinPayload) > 4096
        || strpos($stdinPayload, "\0") !== false) {
        $result['error'] = 'Ungültige oder zu große Prozesseingabe.';
        return $result;
    }
    $cwd = isset($options['cwd']) && is_string($options['cwd']) && is_dir($options['cwd'])
        ? $options['cwd']
        : null;
    $environment = null;
    if (isset($options['env']) && is_array($options['env'])) {
        $baseEnv = getenv();
        $environment = array_merge(is_array($baseEnv) ? $baseEnv : [], $options['env']);
    }
    $descriptors = [
        0 => ['pipe', 'r'],
        1 => ['pipe', 'w'],
        2 => ['pipe', 'w'],
    ];
    $pipes = [];
    $start = microtime(true);
    $process = @proc_open(
        $cleanArgv,
        $descriptors,
        $pipes,
        $cwd,
        $environment,
        ['bypass_shell' => true, 'suppress_errors' => true]
    );
    if (!is_resource($process)) {
        $result['error'] = 'Prozess konnte nicht gestartet werden.';
        $result['duration_ms'] = (int)round((microtime(true) - $start) * 1000);
        return $result;
    }
    if ($stdinPayload !== '') {
        $offset = 0;
        $length = strlen($stdinPayload);
        while ($offset < $length) {
            $written = @fwrite($pipes[0], substr($stdinPayload, $offset));
            if (!is_int($written) || $written <= 0) {
                @fclose($pipes[0]);
                @proc_terminate($process, 15);
                @proc_close($process);
                $result['error'] = 'Prozesseingabe konnte nicht vollständig übergeben werden.';
                $result['duration_ms'] = (int)round((microtime(true) - $start) * 1000);
                return $result;
            }
            $offset += $written;
        }
    }
    @fclose($pipes[0]);
    @stream_set_blocking($pipes[1], false);
    @stream_set_blocking($pipes[2], false);
    $exitCode = null;
    $signal = 0;
    $wasSignaled = false;
    while (true) {
        foreach ([1 => 'stdout', 2 => 'stderr'] as $index => $key) {
            $chunk = @stream_get_contents($pipes[$index]);
            if ($chunk !== false && $chunk !== '' && strlen($result[$key]) < $maxOutput) {
                $result[$key] .= substr($chunk, 0, $maxOutput - strlen($result[$key]));
            }
        }
        $status = @proc_get_status($process);
        if (!is_array($status)) {
            $result['error'] = 'Prozessstatus nicht lesbar.';
            break;
        }
        if (!$status['running']) {
            $exitCode = isset($status['exitcode']) ? (int)$status['exitcode'] : null;
            $signal = isset($status['termsig']) ? (int)$status['termsig'] : 0;
            $wasSignaled = !empty($status['signaled']);
            break;
        }
        if ((microtime(true) - $start) >= $timeoutSeconds) {
            $result['timed_out'] = true;
            @proc_terminate($process, 15);
            $graceUntil = microtime(true) + 0.5;
            do {
                usleep(20000);
                $status = @proc_get_status($process);
            } while (is_array($status) && !empty($status['running']) && microtime(true) < $graceUntil);
            if (is_array($status) && !empty($status['running'])) {
                @proc_terminate($process, 9);
            }
            if (is_array($status)) {
                $signal = isset($status['termsig']) ? (int)$status['termsig'] : 15;
            }
            $exitCode = 124;
            break;
        }
        usleep(20000);
    }
    foreach ([1 => 'stdout', 2 => 'stderr'] as $index => $key) {
        $chunk = @stream_get_contents($pipes[$index]);
        if ($chunk !== false && $chunk !== '' && strlen($result[$key]) < $maxOutput) {
            $result[$key] .= substr($chunk, 0, $maxOutput - strlen($result[$key]));
        }
        @fclose($pipes[$index]);
    }
    $closeCode = @proc_close($process);
    if ($exitCode === null || $exitCode < 0) {
        $exitCode = is_int($closeCode) && $closeCode >= 0 ? $closeCode : 1;
    }
    if ($wasSignaled && $signal === 0 && is_int($closeCode) && $closeCode > 0 && $closeCode <= 64) {
        $signal = $closeCode;
        $exitCode = 128 + $signal;
    }
    // Einige proc_open-Implementierungen stellen ein Signal nur über den
    // konventionellen Exit-Status 128+Signal des argv-Kindprozesses bereit.
    if ($signal === 0 && $exitCode >= 129 && $exitCode <= 192) {
        $signal = $exitCode - 128;
    }
    $result['exit_code'] = (int)$exitCode;
    $result['signal'] = (int)$signal;
    $result['duration_ms'] = (int)round((microtime(true) - $start) * 1000);
    if ($result['timed_out']) {
        $result['error'] = 'Prozess-Timeout.';
    } elseif ($result['signal'] > 0) {
        $result['error'] = 'Prozess durch Signal beendet.';
    } elseif ($result['exit_code'] !== 0) {
        $result['error'] = 'Prozess meldete einen Fehler.';
    }
    $result['success'] = !$result['timed_out'] && $result['signal'] === 0 && $result['exit_code'] === 0;
    return $result;
}

/**
 * Erzeugt eine Seiten-URL im aktuellen Kontext (mobile.php oder index.php).
 *
 * @param string $seite Zielseite
 * @param array $params Zusätzliche Query-Parameter
 * @return string
 */
function getContextPageUrl($seite, $params = []) {
    $script = basename($_SERVER['PHP_SELF'] ?? 'index.php');
    $entrypoint = ($script === 'mobile.php') ? 'mobile.php' : 'index.php';

    if ($seite === 'dashboard' && !$params) return $entrypoint;
    if ($seite === 'dashboard' && $entrypoint === 'mobile.php') $seite = 'live';
    $query = array_merge(['seite' => $seite], $params);
    return $entrypoint . '?' . http_build_query($query);
}

// ==================== WÄRMEPUMPEN-ANSICHT (NEU/ALT) ====================
// Reine Darstellungswahl: Cookie e3dc_wp_view = neu|alt. Sie schaltet keine Funktion, keinen Endpunkt
// und keine Aktion. Die neue Ansicht erscheint nur, wenn der Schalter wp_page_preview_enable an ist.

/**
 * Zieldatei der aktuellen Oberfläche für Wärmepumpen-Verweise: nur index.php oder mobile.php,
 * alles andere fällt auf index.php zurück.
 */
function e3dcWpViewEntrypoint($scriptName = null) {
    if ($scriptName === null) {
        $scriptName = $_SERVER['SCRIPT_NAME'] ?? '';
    }
    if (!is_string($scriptName)) {
        return 'index.php';
    }
    $script = basename(str_replace('\\', '/', $scriptName));
    return in_array($script, ['index.php', 'mobile.php'], true) ? $script : 'index.php';
}

/** Gültiger Wert einer Ansichtswahl (neu|alt) oder null. Alles andere ist ungültig. */
function e3dcWpViewNormalize($value) {
    return (is_string($value) && ($value === 'neu' || $value === 'alt')) ? $value : null;
}

/** Zuletzt gewählte Ansicht aus dem Cookie; ohne gültigen Cookie gilt die bisherige Ansicht. */
function e3dcWpViewFromCookie($cookies = null) {
    if ($cookies === null) {
        $cookies = $_COOKIE;
    }
    $value = is_array($cookies) ? ($cookies['e3dc_wp_view'] ?? null) : null;
    return e3dcWpViewNormalize($value) ?? 'alt';
}

/**
 * Wärmepumpen-Seitenkontext aus der Konfiguration; einzige Quelle für waermepumpe.php und die Routen.
 * preview_offered: Die neue Ansicht darf angeboten werden (echte Wärmepumpe, keine Heizstab- und keine
 * Nur-Laden-Seite, Schalter wp_page_preview_enable an).
 */

/** Reine Anzeigetypen: MQTT-Wärmepumpe (7) und OVUM mit MIRA-Regler (8). */
function e3dcHeatpumpDisplayOnly(int $wpType): bool {
    return $wpType === 7 || $wpType === 8;
}

function e3dcHeatpumpDisplayTitle(int $wpType): string {
    return $wpType === 8 ? 'OVUM-Wärmepumpe' : 'MQTT-Wärmepumpe';
}

/** Die Detailansichten der reinen Anzeigetypen nehmen keine Steueraufträge entgegen. */
function e3dcGuardMqttHeatpumpRequest(): void {
    if (!in_array($_GET['seite'] ?? '', ['waermepumpe', 'waermepumpe_vorschau'], true)
        || in_array($_SERVER['REQUEST_METHOD'] ?? 'GET', ['GET', 'HEAD'], true)) return;
    $result = loadE3dcConfig();
    $wpType = getHeatpumpTypeConfig($result['config'] ?? []);
    if (!e3dcHeatpumpDisplayOnly($wpType)) return;
    http_response_code(403);
    echo e3dcHeatpumpDisplayTitle($wpType) . ': nur Anzeige.';
    exit;
}

function e3dcWpPageContext($conf, $pageContext = 'waermepumpe') {
    $conf = is_array($conf) ? $conf : [];
    $conf['luxtronik'] = $conf['luxtronik'] ?? 0;
    $conf['wp_type'] = $conf['wp_type'] ?? -1;
    $wpType = (int)$conf['wp_type'];
    $hasNative = isHeatpumpEnabledConfig($conf);
    $hasHeater = isHeaterEnabledConfig($conf);
    $isChargingOnly = ($pageContext === 'charging')
        || ($wpType < 0 && !$hasNative && !$hasHeater && (string)$conf['luxtronik'] === '0');
    $isHeaterPage = !$isChargingOnly && ($wpType === 2 || (!$hasNative && $hasHeater));
    if (!$isChargingOnly && $wpType === 6 && $hasHeater) {
        // Beim E3DC-Leistungsmesser bleibt eine konfigurierte Heizstab-Seite wie bisher sichtbar.
        $isHeaterPage = true;
    }
    return [
        'has_native' => $hasNative,
        'has_heater' => $hasHeater,
        'charging_only' => $isChargingOnly,
        'heater_page' => $isHeaterPage,
        'preview_offered' => $hasNative && !$isHeaterPage && !$isChargingOnly
            && cfgBool($conf['wp_page_preview_enable'] ?? false, false),
    ];
}

/**
 * Zeigt seite=waermepumpe die neue Ansicht? Nur bei lesendem Aufruf, Cookie neu und angebotener
 * neuer Ansicht. POST-Aufrufe erreichen immer die Handler der bisherigen Seite.
 */
function e3dcWpViewUsePreview($conf, $cookies = null, $method = null) {
    if ($method === null) {
        $method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
    }
    $method = strtoupper((string)$method);
    if ($method !== 'GET' && $method !== 'HEAD') {
        return false;
    }
    if (e3dcWpViewFromCookie($cookies) !== 'neu') {
        return false;
    }
    return e3dcWpPageContext($conf)['preview_offered'];
}

function e3dcWpViewIsHttps($server = null) {
    if ($server === null) {
        $server = $_SERVER;
    }
    $https = strtolower((string)($server['HTTPS'] ?? ''));
    if ($https !== '' && $https !== 'off') {
        return true;
    }
    if ((string)($server['SERVER_PORT'] ?? '') === '443') {
        return true;
    }
    return strtolower((string)($server['HTTP_X_FORWARDED_PROTO'] ?? '')) === 'https';
}

/** Rücksprung-URL nach dem Umschalten: gleiche Oberfläche, gleiche Parameter ohne wp_view. */
function e3dcWpViewRedirectUrl($scriptName, $get) {
    $query = is_array($get) ? $get : [];
    unset($query['wp_view']);
    return e3dcWpViewEntrypoint($scriptName) . ($query ? '?' . http_build_query($query) : '');
}

/**
 * Bewusstes Umschalten (?wp_view=neu|alt): Cookie setzen und ohne den Parameter weiterleiten.
 * Ungültige Werte werden ignoriert. Muss vor jeder Ausgabe laufen.
 */
function e3dcWpViewHandleRequest() {
    if (strtoupper((string)($_SERVER['REQUEST_METHOD'] ?? 'GET')) !== 'GET') {
        return;
    }
    $requested = e3dcWpViewNormalize($_GET['wp_view'] ?? null);
    if ($requested === null || headers_sent()) {
        return;
    }
    $expires = time() + 31536000;
    $secure = e3dcWpViewIsHttps();
    if (PHP_VERSION_ID >= 70300) {
        setcookie('e3dc_wp_view', $requested, [
            'expires' => $expires,
            'path' => '/',
            'secure' => $secure,
            'httponly' => true,
            'samesite' => 'Lax',
        ]);
    } else {
        setcookie('e3dc_wp_view', $requested, $expires, '/; samesite=Lax', '', $secure, true);
    }
    header('Location: ' . e3dcWpViewRedirectUrl($_SERVER['SCRIPT_NAME'] ?? '', $_GET));
    exit;
}

// ---- Knöpfe der neuen Ansicht: Post/Redirect/Get mit Rückmeldung -------------------------
// Die Handler in waermepumpe.php bleiben die einzige Logik (Anmeldung, CSRF, Skriptaufrufe). Kam der POST aus
// der neuen Ansicht (verstecktes Feld wpv_origin=neu, Cookie neu, Ansicht angeboten), wird die Seitenausgabe
// gepuffert. Meldet ein Handler einen Erfolg (e3dcWpViewRecordOutcome), verwirft die Abschlussfunktion die
// Ausgabe der bisherigen Seite und antwortet mit 303 auf <Oberfläche>?seite=waermepumpe; die Rückmeldung steht
// als fester Schlüssel in der Session und wird einmal aus der festen Textzuordnung angezeigt. Jeder Fehler
// (kein Schlüssel gemeldet) bleibt bei der bisherigen Ausgabe des Handlers. Ein vom Handler gesetzter Fehlerstatus
// (500, 403) wird dabei erst wirksam, weil die Ausgabe gepuffert ist; ohne Puffer war er nach dem Seitenkopf wirkungslos.

/** Feste Zuordnung Schlüssel zu Rückmeldetext; es gibt nur Erfolge. Kein Text stammt aus Anfragedaten. */
function e3dcWpViewOutcomeTexts() {
    return [
        'boost_on' => 'Boost-Auftrag gespeichert.',
        'boost_off' => 'Boost-Stopp gespeichert.',
        'ww_on' => 'Manuelle Warmwasser-Anforderung wurde sicher gespeichert.',
        'ww_off' => 'Manuelle Warmwasser-Anforderung wurde sicher beendet.',
        'auto_on' => e3dcIsDockerEnvironment()
            ? 'Automatik eingeschaltet: Einstellung gespeichert. ' . e3dcDockerContainerRestartMessage()
            : 'Automatik eingeschaltet: Einstellung gespeichert, Energy-Manager neu gestartet.',
        'auto_off' => 'Automatik aus: Auftrag sofort beendet. Ein laufender Verdichter läuft seine Mindestlaufzeit zu Ende.',
    ];
}

/** Ein Handler meldet einen Erfolg; unbekannte Schlüssel werden ignoriert. */
function e3dcWpViewRecordOutcome($key) {
    if (is_string($key) && isset(e3dcWpViewOutcomeTexts()[$key])) {
        $GLOBALS['e3dcWpViewOutcome'] = $key;
    }
}

/** Puffert die Seitenausgabe, wenn der POST aus der neuen Ansicht kommt. Liefert true, wenn gepuffert wird. */
function e3dcWpViewBeginPostCapture() {
    if (strtoupper((string)($_SERVER['REQUEST_METHOD'] ?? 'GET')) !== 'POST') {
        return false;
    }
    if (($_POST['wpv_origin'] ?? null) !== 'neu' || ($_GET['seite'] ?? null) !== 'waermepumpe') {
        return false;
    }
    if (e3dcWpViewFromCookie() !== 'neu' || headers_sent()) {
        return false;
    }
    $loaded = loadE3dcConfig();
    $conf = (is_array($loaded) && empty($loaded['error']) && is_array($loaded['config'] ?? null)) ? $loaded['config'] : [];
    if (!e3dcWpPageContext($conf)['preview_offered']) {
        return false;
    }
    ob_start();
    register_shutdown_function('e3dcWpViewFinishPostCapture', e3dcWpViewEntrypoint($_SERVER['SCRIPT_NAME'] ?? ''));
    return true;
}

/** Abschluss der gepufferten Anfrage: bei gemeldetem Erfolg 303 in die neue Ansicht, sonst bisheriges Verhalten. */
function e3dcWpViewFinishPostCapture($entrypoint) {
    $key = $GLOBALS['e3dcWpViewOutcome'] ?? null;
    if (!is_string($key) || !isset(e3dcWpViewOutcomeTexts()[$key])) {
        return;
    }
    $error = error_get_last();
    if (is_array($error) && in_array($error['type'], [E_ERROR, E_PARSE, E_CORE_ERROR, E_COMPILE_ERROR, E_USER_ERROR, E_RECOVERABLE_ERROR], true)) {
        return;
    }
    if (headers_sent()) {
        return;
    }
    if (session_status() === PHP_SESSION_ACTIVE) {
        $_SESSION['e3dc_wpv_flash'] = ['key' => $key, 'ts' => time()];
        session_write_close();
    }
    while (ob_get_level() > 0) {
        ob_end_clean();
    }
    header('Location: ' . e3dcWpViewEntrypoint($entrypoint) . '?seite=waermepumpe', true, 303);
}

/** Einmalige Rückmeldung nach dem Redirect (Text aus der festen Zuordnung, höchstens 120 s alt) oder null. */
function e3dcWpViewTakeFlash($now = null) {
    if (session_status() !== PHP_SESSION_ACTIVE || !isset($_SESSION['e3dc_wpv_flash'])) {
        return null;
    }
    $flash = $_SESSION['e3dc_wpv_flash'];
    unset($_SESSION['e3dc_wpv_flash']);
    $texts = e3dcWpViewOutcomeTexts();
    $now = ($now === null) ? time() : (int)$now;
    if (!is_array($flash) || !is_string($flash['key'] ?? null) || !isset($texts[$flash['key']])
        || !is_int($flash['ts'] ?? null) || $now - $flash['ts'] > 120 || $flash['ts'] - $now > 5) {
        return null;
    }
    return $texts[$flash['key']];
}

/**
 * Gibt Erfolgs- oder Info-Meldung aus
 */
function successMessage($message) {
    return '<div class="success-box" style="background:#2d3d2a; border-left:4px solid #27ae60; padding:15px; margin:15px 0; border-radius:4px; color:#27ae60; font-weight:bold;">'
           . htmlspecialchars($message) . '</div>';
}

// ==================== DATEIOPERATIONEN ====================

/**
 * Sichere Datei-Leseoperation mit Fehlerbehandlung
 *
 * @param string $path Dateipfad
 * @param bool $asArray true = array, false = string
 * @return array|string|false Dateiinhalt oder false bei Fehler
 */
function safeReadFile($path, $asArray = false) {
    $check = checkFileAccess($path, 'read');
    if ($check !== true) {
        return false;
    }

    if ($asArray) {
        return file($path, FILE_IGNORE_NEW_LINES) ?: false;
    }
    return file_get_contents($path) ?: false;
}

/**
 * Sichere Datei-Schreiboperation mit Fehlerbehandlung
 */
function safeWriteFile($path, $content, $flags = LOCK_EX) {
    $check = checkFileAccess($path, 'write');
    if ($check !== true) {
        return false;
    }

    return @file_put_contents($path, $content, $flags) !== false;
}

// ==================== VALIDIERUNG ====================

/**
 * Validiert einen Dateinamen gegen Path-Traversal-Attacken
 */
function validateFilename($filename) {
    // Nur alphanumerisch, Punkte, Unterstriche, Bindestriche
    if (!preg_match('/^[a-zA-Z0-9._\-]+$/', $filename)) {
        return false;
    }
    // basename() entfernt Pfade
    if (basename($filename) !== $filename) {
        return false;
    }
    return true;
}

/**
 * Sanitiert Benutzereingaben
 */
function sanitizeInput($input) {
    return htmlspecialchars(trim($input), ENT_QUOTES, 'UTF-8');
}

/**
 * Prüft auf erforderliche POST-Parameter
 */
function requirePostParams($required = []) {
    if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
        return true;
    }

    foreach ($required as $param) {
        if (!isset($_POST[$param]) || $_POST[$param] === '') {
            die(errorMessage("Erforderlicher Parameter fehlt", "Parameter: " . htmlspecialchars($param)));
        }
    }
    return true;
}

// ==================== KONFIGURATION ====================

/**
 * Liest eine reguläre Datei descriptor- und identitätsgebunden.
 *
 * Damit darf ein Symlink- oder Rename-Rennen weder Authentifizierung noch
 * Konfigurationsentscheidungen auf eine andere Datei umlenken.
 */
function e3dcReadRegularFileBound($path, $maxBytes = 1048576) {
    if (!is_string($path) || $path === '' || is_link($path)) return null;
    $pathStat = @lstat($path);
    if (!is_array($pathStat)) return null;
    $mode = (int)($pathStat['mode'] ?? 0);
    $size = (int)($pathStat['size'] ?? -1);
    if (($mode & 0170000) !== 0100000 || $size < 0 || $size > (int)$maxBytes) {
        return null;
    }
    $handle = @fopen($path, 'rb');
    if ($handle === false) return null;
    try {
        $opened = @fstat($handle);
        if (
            !is_array($opened)
            || (int)($opened['dev'] ?? -1) !== (int)($pathStat['dev'] ?? -2)
            || (int)($opened['ino'] ?? -1) !== (int)($pathStat['ino'] ?? -2)
            || (int)($opened['nlink'] ?? 0) !== 1
            || (int)($opened['size'] ?? -1) !== $size
        ) {
            return null;
        }
        $raw = @stream_get_contents($handle, (int)$maxBytes + 1);
        $after = @fstat($handle);
        $pathAfter = @lstat($path);
        if (
            !is_string($raw)
            || strlen($raw) !== $size
            || !is_array($after)
            || !is_array($pathAfter)
            || (int)($after['dev'] ?? -1) !== (int)($opened['dev'] ?? -2)
            || (int)($after['ino'] ?? -1) !== (int)($opened['ino'] ?? -2)
            || (int)($after['nlink'] ?? 0) !== 1
            || (int)($after['size'] ?? -1) !== $size
            || (int)($after['mtime'] ?? -1) !== (int)($opened['mtime'] ?? -2)
            || (int)($after['ctime'] ?? -1) !== (int)($opened['ctime'] ?? -2)
            || ((int)($pathAfter['mode'] ?? 0) & 0170000) !== 0100000
            || (int)($pathAfter['dev'] ?? -1) !== (int)($opened['dev'] ?? -2)
            || (int)($pathAfter['ino'] ?? -1) !== (int)($opened['ino'] ?? -2)
            || (int)($pathAfter['nlink'] ?? 0) !== 1
            || (int)($pathAfter['size'] ?? -1) !== $size
            || (int)($pathAfter['mtime'] ?? -1) !== (int)($opened['mtime'] ?? -2)
            || (int)($pathAfter['ctime'] ?? -1) !== (int)($opened['ctime'] ?? -2)
        ) {
            return null;
        }
        return $raw;
    } finally {
        @fclose($handle);
    }
}

function e3dcConfigRequestMemoGeneration($path) {
    clearstatcache(true, $path);
    $meta = @lstat($path);
    $epoch = (int)($GLOBALS['e3dc_config_request_memo_epoch'] ?? 0);
    if (!is_array($meta)) {
        return 'missing:' . $epoch;
    }
    return implode(':', [
        $epoch,
        (int)($meta['dev'] ?? -1),
        (int)($meta['ino'] ?? -1),
        (int)($meta['size'] ?? -1),
        (int)($meta['mtime'] ?? -1),
        (int)($meta['ctime'] ?? -1),
    ]);
}

function e3dcInvalidateConfigRequestMemo() {
    $GLOBALS['e3dc_config_request_memo_epoch'] =
        (int)($GLOBALS['e3dc_config_request_memo_epoch'] ?? 0) + 1;
}

function e3dcFirstFreshRegularFile($paths, $maxAgeS) {
    $now = microtime(true);
    $maxAge = max(0.0, (float)$maxAgeS);
    foreach ((array)$paths as $path) {
        $path = (string)$path;
        if ($path === '' || is_link($path)) continue;
        clearstatcache(true, $path);
        $meta = @lstat($path);
        if (
            !is_array($meta)
            || (((int)($meta['mode'] ?? 0)) & 0170000) !== 0100000
            || (int)($meta['nlink'] ?? 0) !== 1
            || !is_readable($path)
        ) {
            continue;
        }
        $mtime = (float)($meta['mtime'] ?? 0);
        $age = $now - $mtime;
        if ($mtime > 0.0 && $age >= 0.0 && $age <= $maxAge) {
            return $path;
        }
    }
    return null;
}

function e3dcWallboxSessionSourceGeneration($path) {
    $path = (string)$path;
    if ($path === '' || is_link($path)) return null;
    clearstatcache(true, $path);
    $meta = @lstat($path);
    if (
        !is_array($meta)
        || (((int)($meta['mode'] ?? 0)) & 0170000) !== 0100000
        || (int)($meta['nlink'] ?? 0) !== 1
        || (int)($meta['size'] ?? -1) < 0
        || !is_readable($path)
    ) {
        return null;
    }
    return [
        'key' => implode(':', [
            (int)($meta['dev'] ?? -1),
            (int)($meta['ino'] ?? -1),
            (int)($meta['size'] ?? -1),
            (int)($meta['mtime'] ?? -1),
            (int)($meta['ctime'] ?? -1),
        ]),
        'dev' => (int)($meta['dev'] ?? -1),
        'ino' => (int)($meta['ino'] ?? -1),
        'size' => (int)($meta['size'] ?? -1),
        'mtime' => (int)($meta['mtime'] ?? -1),
        'ctime' => (int)($meta['ctime'] ?? -1),
    ];
}

function e3dcFirstWallboxSessionHistoryFile($paths) {
    foreach ((array)$paths as $path) {
        if (is_array(e3dcWallboxSessionSourceGeneration($path))) {
            return (string)$path;
        }
    }
    return null;
}

function e3dcWallboxSessionEmptyAggregate($day) {
    return [
        'schema' => 1,
        'day' => (string)$day,
        'source_key' => '',
        'generation_key' => '',
        'total_kwh' => 0.0,
        'total_seconds' => 0,
        'session_count' => 0,
        'today_kwh' => ['1' => 0.0, '2' => 0.0],
        'recent_limit' => 500,
        'sessions' => [],
    ];
}

function e3dcWallboxSessionAggregateCacheValue($cacheFile, $sourceKey, $generationKey, $day) {
    $raw = e3dcReadRegularFileBound($cacheFile, 4 * 1024 * 1024);
    if (!is_string($raw)) return null;
    $cached = @json_decode($raw, true);
    if (
        !is_array($cached)
        || (int)($cached['schema'] ?? 0) !== 1
        || !isset($cached['source_key'], $cached['generation_key'], $cached['day'])
        || !hash_equals((string)$sourceKey, (string)$cached['source_key'])
        || !hash_equals((string)$generationKey, (string)$cached['generation_key'])
        || (string)$cached['day'] !== (string)$day
        || !is_numeric($cached['total_kwh'] ?? null)
        || !is_numeric($cached['total_seconds'] ?? null)
        || !is_numeric($cached['session_count'] ?? null)
        || (int)($cached['recent_limit'] ?? 0) !== 500
        || !isset($cached['today_kwh'])
        || !is_array($cached['today_kwh'])
        || !is_numeric($cached['today_kwh']['1'] ?? null)
        || !is_numeric($cached['today_kwh']['2'] ?? null)
        || !isset($cached['sessions'])
        || !is_array($cached['sessions'])
        || count($cached['sessions']) > 500
        || (float)$cached['total_kwh'] < 0.0
        || (int)$cached['total_seconds'] < 0
        || (int)$cached['session_count'] < count($cached['sessions'])
    ) {
        return null;
    }
    foreach ($cached['sessions'] as $session) {
        if (
            !is_array($session)
            || !is_numeric($session['tsStart'] ?? null)
            || !is_numeric($session['tsEnd'] ?? null)
            || !is_numeric($session['kwh'] ?? null)
            || (int)$session['tsEnd'] < (int)$session['tsStart']
            || (float)$session['kwh'] < 0.0
        ) {
            return null;
        }
    }
    return $cached;
}

function e3dcBuildWallboxSessionAggregate($path, $sourceKey, $generation, $day) {
    if (!is_array($generation)) return null;
    $handle = @fopen($path, 'rb');
    if ($handle === false) return null;
    $opened = @fstat($handle);
    clearstatcache(true, $path);
    $bound = @lstat($path);
    if (
        !is_array($opened)
        || !is_array($bound)
        || (((int)($opened['mode'] ?? 0)) & 0170000) !== 0100000
        || (((int)($bound['mode'] ?? 0)) & 0170000) !== 0100000
        || (int)($opened['nlink'] ?? 0) !== 1
        || (int)($bound['nlink'] ?? 0) !== 1
        || (int)($opened['dev'] ?? -1) !== (int)$generation['dev']
        || (int)($opened['ino'] ?? -1) !== (int)$generation['ino']
        || (int)($opened['size'] ?? -1) !== (int)$generation['size']
        || (int)($bound['dev'] ?? -1) !== (int)$generation['dev']
        || (int)($bound['ino'] ?? -1) !== (int)$generation['ino']
    ) {
        @fclose($handle);
        return null;
    }

    $totalKwh = 0.0;
    $totalSeconds = 0;
    $sessionCount = 0;
    $todayKwh = ['1' => 0.0, '2' => 0.0];
    $ring = [];
    $ringLimit = 500;

    while (($parts = @fgetcsv($handle, 1048576, ';', '"', '')) !== false) {
        if (!is_array($parts) || count($parts) < 5) continue;
        $marker = ltrim(trim((string)$parts[0]), "\xEF\xBB\xBF");
        if (strcasecmp($marker, 'Timestamp') === 0) continue;

        $startRaw = trim((string)$parts[1]);
        $endRaw = trim((string)$parts[2]);
        $kwhRaw = str_replace(',', '.', trim((string)$parts[3]));
        $wallbox = trim((string)$parts[4]);
        if (!is_numeric($kwhRaw)) continue;
        $kwh = max(0.0, (float)$kwhRaw);

        if (
            isset($todayKwh[$wallbox])
            && (strpos($marker, $day) === 0 || strpos($endRaw, $day) === 0)
        ) {
            $todayKwh[$wallbox] += $kwh;
        }

        $tsStart = strtotime($startRaw);
        $tsEnd = strtotime($endRaw);
        if ($tsStart === false || $tsEnd === false || $tsEnd < $tsStart) continue;

        $totalKwh += $kwh;
        $totalSeconds += $tsEnd - $tsStart;
        $ring[$sessionCount % $ringLimit] = [
            'tsStart' => $tsStart,
            'tsEnd' => $tsEnd,
            'kwh' => $kwh,
        ];
        $sessionCount++;
    }

    $after = @fstat($handle);
    @fclose($handle);
    $pathAfter = e3dcWallboxSessionSourceGeneration($path);
    if (
        !is_array($after)
        || !is_array($pathAfter)
        || (string)$pathAfter['key'] !== (string)$generation['key']
        || (int)($after['dev'] ?? -1) !== (int)$generation['dev']
        || (int)($after['ino'] ?? -1) !== (int)$generation['ino']
        || (int)($after['size'] ?? -1) !== (int)$generation['size']
        || (int)($after['mtime'] ?? -1) !== (int)$generation['mtime']
        || (int)($after['ctime'] ?? -1) !== (int)$generation['ctime']
    ) {
        return null;
    }

    $recentCount = min($sessionCount, $ringLimit);
    $chronological = [];
    $startIndex = $sessionCount > $ringLimit ? $sessionCount % $ringLimit : 0;
    for ($offset = 0; $offset < $recentCount; $offset++) {
        $index = ($startIndex + $offset) % $ringLimit;
        if (isset($ring[$index])) $chronological[] = $ring[$index];
    }

    return [
        'schema' => 1,
        'day' => (string)$day,
        'source_key' => (string)$sourceKey,
        'generation_key' => (string)$generation['key'],
        'total_kwh' => $totalKwh,
        'total_seconds' => $totalSeconds,
        'session_count' => $sessionCount,
        'today_kwh' => [
            '1' => round($todayKwh['1'], 3),
            '2' => round($todayKwh['2'], 3),
        ],
        'recent_limit' => $ringLimit,
        'sessions' => array_reverse($chronological),
    ];
}

function e3dcWriteWallboxSessionAggregateCache($cacheFile, $aggregate) {
    $dir = dirname((string)$cacheFile);
    if (!is_dir($dir) || !is_array($aggregate)) return false;
    $body = @json_encode($aggregate, JSON_UNESCAPED_SLASHES);
    if (!is_string($body)) return false;
    $tmp = @tempnam($dir, '.wb_sessions_aggregate_');
    if ($tmp === false) return false;
    $ok = @file_put_contents($tmp, $body, LOCK_EX) !== false;
    if ($ok) {
        @chmod($tmp, 0664);
        $ok = @rename($tmp, $cacheFile);
    }
    @unlink($tmp);
    return $ok;
}

function e3dcWallboxSessionCsvAggregate(
    $path,
    $cacheFile = '/var/www/html/ramdisk/wb_sessions_aggregate.json'
) {
    static $requestMemo = [];

    $day = date('Y-m-d');
    $empty = e3dcWallboxSessionEmptyAggregate($day);
    $generation = e3dcWallboxSessionSourceGeneration($path);
    if (!is_array($generation)) return $empty;
    $sourceKey = hash('sha256', (string)$path);
    $memoKey = $sourceKey . ':' . $generation['key'] . ':' . $day;
    if (isset($requestMemo[$memoKey]) && is_array($requestMemo[$memoKey])) {
        return $requestMemo[$memoKey];
    }

    $cached = e3dcWallboxSessionAggregateCacheValue(
        $cacheFile,
        $sourceKey,
        $generation['key'],
        $day
    );
    if (is_array($cached)) {
        $requestMemo = [$memoKey => $cached];
        return $cached;
    }

    $lockPath = $cacheFile . '.lock';
    $lockHandle = is_link($lockPath) ? false : @fopen($lockPath, 'c');
    if ($lockHandle === false && !is_link($lockPath)) {
        $lockHandle = @fopen($lockPath, 'r');
    }
    if (is_resource($lockHandle)) {
        clearstatcache(true, $lockPath);
        $openedLock = @fstat($lockHandle);
        $boundLock = @lstat($lockPath);
        if (
            !is_array($openedLock)
            || !is_array($boundLock)
            || (((int)($openedLock['mode'] ?? 0)) & 0170000) !== 0100000
            || (((int)($boundLock['mode'] ?? 0)) & 0170000) !== 0100000
            || (int)($openedLock['nlink'] ?? 0) !== 1
            || (int)($boundLock['nlink'] ?? 0) !== 1
            || (int)($openedLock['dev'] ?? -1) !== (int)($boundLock['dev'] ?? -2)
            || (int)($openedLock['ino'] ?? -1) !== (int)($boundLock['ino'] ?? -2)
        ) {
            @fclose($lockHandle);
            $lockHandle = false;
        }
    }
    $lockOwned = false;
    if (is_resource($lockHandle)) {
        @chmod($lockPath, 0664);
        $deadline = microtime(true) + 0.5;
        do {
            if (@flock($lockHandle, LOCK_EX | LOCK_NB)) {
                $lockOwned = true;
                break;
            }
            usleep(25000);
        } while (microtime(true) < $deadline);
    }

    if ($lockOwned) {
        // Ein anderer Prozess kann den exakt gebundenen Cache während unserer
        // begrenzten Wartezeit bereits erzeugt haben.
        $cached = e3dcWallboxSessionAggregateCacheValue(
            $cacheFile,
            $sourceKey,
            $generation['key'],
            $day
        );
        if (is_array($cached)) {
            @flock($lockHandle, LOCK_UN);
            @fclose($lockHandle);
            $requestMemo = [$memoKey => $cached];
            return $cached;
        }
    }

    $aggregate = e3dcBuildWallboxSessionAggregate(
        $path,
        $sourceKey,
        $generation,
        $day
    );
    if (!is_array($aggregate)) {
        if ($lockOwned) @flock($lockHandle, LOCK_UN);
        if (is_resource($lockHandle)) @fclose($lockHandle);
        return $empty;
    }
    if ($lockOwned) {
        e3dcWriteWallboxSessionAggregateCache($cacheFile, $aggregate);
        @flock($lockHandle, LOCK_UN);
    }
    if (is_resource($lockHandle)) @fclose($lockHandle);
    $requestMemo = [$memoKey => $aggregate];
    return $aggregate;
}

function e3dcRemoveConfigCacheFailClosed($cacheFile) {
    if (!file_exists($cacheFile) && !is_link($cacheFile)) return true;
    if (@unlink($cacheFile)) return true;
    error_log('E3DC-Konfigurationscache konnte nicht sicher entfernt werden.');
    return false;
}

function e3dcConfigCacheMetadataMatches($cacheFile, $expectedMode) {
    $meta = @lstat($cacheFile);
    if (!is_array($meta)) return false;
    if ((((int)$meta['mode']) & 0170000) !== 0100000) return false;
    if ((int)($meta['nlink'] ?? 0) !== 1) return false;
    if ((((int)$meta['mode']) & 0777) !== (int)$expectedMode) return false;
    if (function_exists('posix_geteuid') && (int)$meta['uid'] !== (int)posix_geteuid()) return false;
    if (function_exists('posix_getegid') && (int)$meta['gid'] !== (int)posix_getegid()) return false;
    return true;
}

function e3dcWriteConfigCacheSecurely($cacheFile, $cacheBody, $configData) {
    if (!is_string($cacheBody)) return e3dcRemoveConfigCacheFailClosed($cacheFile);
    $expectedMode = e3dcConfigSecretFileModeFromData($configData);
    if (
        e3dcConfigCacheMetadataMatches($cacheFile, $expectedMode)
        && @file_get_contents($cacheFile) === $cacheBody
    ) {
        return true;
    }

    $cacheDir = dirname($cacheFile);
    $tmpFile = @tempnam($cacheDir, '.e3dc_config_cache.');
    $ok = is_string($tmpFile) && dirname($tmpFile) === $cacheDir;
    if ($ok) {
        $written = @file_put_contents($tmpFile, $cacheBody, LOCK_EX);
        $ok = $written === strlen($cacheBody);
    }
    if ($ok) $ok = @chmod($tmpFile, $expectedMode);
    if ($ok) $ok = e3dcConfigCacheMetadataMatches($tmpFile, $expectedMode);
    if ($ok) $ok = @rename($tmpFile, $cacheFile);
    if ($ok) {
        $tmpFile = null;
        $ok = e3dcConfigCacheMetadataMatches($cacheFile, $expectedMode)
            && @file_get_contents($cacheFile) === $cacheBody;
    }
    if (is_string($tmpFile) && (file_exists($tmpFile) || is_link($tmpFile))) {
        @unlink($tmpFile);
    }
    if ($ok) return true;

    error_log('E3DC-Konfigurationscache konnte nicht atomar und geschützt veröffentlicht werden.');
    return e3dcRemoveConfigCacheFailClosed($cacheFile);
}

/**
 * Lädt die E3DC-Konfiguration aus e3dc_v4.json (Single Source of Truth).
 * e3dc.config.txt wird nicht mehr gelesen.
 */
function loadE3dcConfig($basePath = null) {
    static $requestMemo = [];

    $v4Path = '/var/www/html/data/e3dc_v4.json';
    $cacheFile = '/var/www/html/ramdisk/e3dc_config_cache.json';
    $memoGeneration = e3dcConfigRequestMemoGeneration($v4Path);
    if (isset($requestMemo[$memoGeneration]) && is_array($requestMemo[$memoGeneration])) {
        return $requestMemo[$memoGeneration];
    }

    // Pro Request wird ausschließlich die aktuelle Dateigeneration gehalten.
    // Ein erfolgreicher Schreibpfad erhöht zusätzlich den lokalen Memo-Epoch.
    $requestMemo = [];
    $v4Raw = e3dcReadRegularFileBound($v4Path, 1048576);
    if (!is_string($v4Raw)) {
        e3dcRemoveConfigCacheFailClosed($cacheFile);
        $result = ['error' => errorMessage('Konfiguration fehlt', 'e3dc_v4.json nicht gefunden unter ' . $v4Path), 'config' => []];
        $requestMemo[$memoGeneration] = $result;
        return $result;
    }
    if (strlen($v4Raw) < 2) {
        e3dcRemoveConfigCacheFailClosed($cacheFile);
        $result = ['error' => errorMessage('Konfigurationsfehler', 'e3dc_v4.json besitzt keine zulässige Größe.'), 'config' => []];
        $requestMemo[$memoGeneration] = $result;
        return $result;
    }

    // Der Cache ist ein Laufzeitspiegel für andere Module, aber keine
    // Authentifizierungsautorität. Deshalb wird die gebundene Quelldatei bei
    // jedem PHP-Aufruf erneut geparst.
    $v4_mtime = @filemtime($v4Path);
    if ($v4_mtime === false) {
        e3dcRemoveConfigCacheFailClosed($cacheFile);
        $result = ['error' => errorMessage('Konfigurationsfehler', 'e3dc_v4.json kann nicht sicher geprüft werden.'), 'config' => []];
        $requestMemo[$memoGeneration] = $result;
        return $result;
    }
    $v4Data = @json_decode($v4Raw, true);
    if (!is_array($v4Data)) {
        e3dcRemoveConfigCacheFailClosed($cacheFile);
        $result = ['error' => errorMessage('Konfigurationsfehler', 'e3dc_v4.json ist kein gültiges JSON.'), 'config' => []];
        $requestMemo[$memoGeneration] = $result;
        return $result;
    }

    $config = [];
    foreach ($v4Data as $k => $v) {
        if (!is_array($v)) {
            $config[strtolower($k)] = $v;
        }
    }

    // Der Spiegel liegt in tmpfs und wird nur bei einer echten Änderung
    // erneuert. Er bleibt reine Projektion und niemals Auth-Autorität.
    // openWB-Konten und lokale Zertifikatsfreigaben gehören ausschließlich in
    // die geschützte Konfiguration, niemals in den Ramdisk-Spiegel.
    $cacheConfig = $config;
    foreach (array_keys($cacheConfig) as $key) {
        if (preg_match('/^wb[12]_openwb_(username|password|tls_binding)$/', $key)) unset($cacheConfig[$key]);
    }
    $cacheBody = json_encode(['mtime' => (string)$v4_mtime, 'config' => $cacheConfig]);
    if (!e3dcWriteConfigCacheSecurely($cacheFile, $cacheBody, $v4Data)) {
        $result = ['error' => errorMessage('Konfigurationsschutz', 'Der lokale Konfigurationscache konnte nicht sicher veröffentlicht oder entfernt werden.'), 'config' => []];
        $requestMemo[$memoGeneration] = $result;
        return $result;
    }

    $result = ['error' => null, 'config' => $config];
    $stableRaw = e3dcReadRegularFileBound($v4Path, 1048576);
    $stableGeneration = e3dcConfigRequestMemoGeneration($v4Path);
    if ($stableRaw === $v4Raw && $stableGeneration === $memoGeneration) {
        $requestMemo[$memoGeneration] = $result;
    } elseif (!e3dcRemoveConfigCacheFailClosed($cacheFile)) {
        return [
            'error' => errorMessage('Konfigurationsschutz', 'Ein Cache einer überholten Konfigurationsgeneration konnte nicht sicher entfernt werden.'),
            'config' => [],
        ];
    }
    return $result;
}

function e3dcConfigSecretProtectionModeFromData($data) {
    if (!is_array($data)) return 'standard';
    $raw = strtolower(str_replace(['-', ' '], '_', trim((string)($data['config_secret_protection_mode'] ?? 'standard'))));
    return in_array($raw, ['compat', 'compatible', 'compatibility', 'legacy', 'world_readable', '664'], true)
        ? 'compatibility'
        : 'standard';
}

function e3dcConfigSecretFileModeFromData($data) {
    return e3dcConfigSecretProtectionModeFromData($data) === 'compatibility' ? 0664 : 0660;
}

function e3dcConfigSecretDirModeFromData($data) {
    return e3dcConfigSecretProtectionModeFromData($data) === 'compatibility' ? 02775 : 02770;
}

function e3dcJsonAtomicFileMode($path, $json) {
    if (basename((string)$path) !== 'e3dc_v4.json') return 0664;
    $decoded = @json_decode((string)$json, true);
    return e3dcConfigSecretFileModeFromData(is_array($decoded) ? $decoded : []);
}

function e3dcJsonWriteHandleMatchesPath($handle, $path) {
    if (!is_resource($handle) || is_link($path)) return false;
    $opened = @fstat($handle);
    $named = @lstat($path);
    return is_array($opened)
        && is_array($named)
        && ((((int)($opened['mode'] ?? 0)) & 0170000) === 0100000)
        && ((((int)($named['mode'] ?? 0)) & 0170000) === 0100000)
        && (int)($opened['nlink'] ?? 0) === 1
        && (int)($named['nlink'] ?? 0) === 1
        && (int)($opened['dev'] ?? -1) === (int)($named['dev'] ?? -2)
        && (int)($opened['ino'] ?? -1) === (int)($named['ino'] ?? -2);
}

function e3dcWriteLockedStreamFully($handle, $payload) {
    if (!is_resource($handle) || !is_string($payload) || !@rewind($handle)) return false;
    $length = strlen($payload);
    $written = 0;
    while ($written < $length) {
        $count = @fwrite($handle, substr($payload, $written));
        if ($count === false || $count <= 0) return false;
        $written += $count;
    }
    if (!@ftruncate($handle, $length) || !@fflush($handle) || !@rewind($handle)) return false;
    $confirmed = @stream_get_contents($handle);
    return is_string($confirmed)
        && strlen($confirmed) === $length
        && hash_equals(hash('sha256', $payload), hash('sha256', $confirmed));
}

function e3dcWebMutationIdentity($options = []) {
    $testMode = !empty($options['test_mode']);
    $publisherUid = isset($options['publisher_uid'])
        ? (int)$options['publisher_uid']
        : (function_exists('posix_geteuid') ? (int)posix_geteuid() : -1);
    if ($testMode) {
        $groupGid = isset($options['group_gid'])
            ? (int)$options['group_gid']
            : (function_exists('posix_getegid') ? (int)posix_getegid() : -1);
        $groupInfo = $groupGid >= 0 && function_exists('posix_getgrgid')
            ? @posix_getgrgid($groupGid)
            : false;
        $groupName = (string)($options['group_name'] ?? (is_array($groupInfo) ? ($groupInfo['name'] ?? '') : ''));
    } else {
        $groupName = 'www-data';
        $groupInfo = function_exists('posix_getgrnam') ? @posix_getgrnam($groupName) : false;
        $groupGid = is_array($groupInfo) ? (int)($groupInfo['gid'] ?? -1) : -1;
    }
    if ($publisherUid < 0 || $groupGid < 0 || $groupName === '') {
        return ['success' => false, 'status' => 'identity_unavailable'];
    }
    return [
        'success' => true,
        'publisher_uid' => $publisherUid,
        'group_gid' => $groupGid,
        'group_name' => $groupName,
    ];
}

function e3dcPublishConfirmedAtomicFile($targetFile, $payload, $mode = 0660, $options = []) {
    $targetFile = (string)$targetFile;
    $payload = (string)$payload;
    $mode = (int)$mode & 0777;
    $failOperation = (string)($options['fail_operation'] ?? '');
    $identity = e3dcWebMutationIdentity($options);
    if (empty($identity['success'])) return $identity;
    if ($targetFile === '' || $payload === '' || strlen($payload) > 4 * 1024 * 1024) {
        return ['success' => false, 'status' => 'payload_invalid'];
    }
    if (!in_array($mode, [0600, 0640, 0660, 0664], true)) {
        return ['success' => false, 'status' => 'mode_invalid'];
    }
    if (!empty($options['require_json'])) {
        $decodedPayload = @json_decode($payload, true);
        if (!is_array($decodedPayload)) return ['success' => false, 'status' => 'json_invalid'];
    }

    $targetDir = dirname($targetFile);
    $dirBefore = @lstat($targetDir);
    if (!is_array($dirBefore)
        || ((((int)($dirBefore['mode'] ?? 0)) & 0170000) !== 0040000)
        || is_link($targetDir)) {
        return ['success' => false, 'status' => 'directory_invalid'];
    }

    clearstatcache(true, $targetFile);
    $targetBefore = @lstat($targetFile);
    $targetRawBefore = null;
    if (is_array($targetBefore)) {
        if ((((int)($targetBefore['mode'] ?? 0)) & 0170000) !== 0100000
            || (int)($targetBefore['nlink'] ?? 0) !== 1
            || is_link($targetFile)) {
            return ['success' => false, 'status' => 'target_invalid'];
        }
        if (!empty($options['target_must_be_absent'])) {
            return ['success' => false, 'status' => 'target_exists'];
        }
        $targetRawBefore = e3dcReadRegularFileBound($targetFile, 4 * 1024 * 1024);
        if (!is_string($targetRawBefore)) return ['success' => false, 'status' => 'target_read_failed'];
        if (array_key_exists('expected_target_raw', $options)
            && (!is_string($options['expected_target_raw'])
                || !hash_equals(hash('sha256', $options['expected_target_raw']), hash('sha256', $targetRawBefore)))) {
            return ['success' => false, 'status' => 'target_drift'];
        }
        if (isset($options['expected_existing_mode'])
            && ((((int)($targetBefore['mode'] ?? 0)) & 0777) !== (((int)$options['expected_existing_mode']) & 0777))) {
            return ['success' => false, 'status' => 'target_metadata_invalid'];
        }
        if (isset($options['expected_existing_gid'])
            && (int)($targetBefore['gid'] ?? -1) !== (int)$options['expected_existing_gid']) {
            return ['success' => false, 'status' => 'target_metadata_invalid'];
        }
        if (isset($options['allowed_existing_uids'])) {
            $allowed = array_map('intval', (array)$options['allowed_existing_uids']);
            if (!in_array((int)($targetBefore['uid'] ?? -1), $allowed, true)) {
                return ['success' => false, 'status' => 'target_metadata_invalid'];
            }
        }
    } elseif (array_key_exists('expected_target_raw', $options) && is_string($options['expected_target_raw'])) {
        return ['success' => false, 'status' => 'target_missing'];
    }

    try {
        $suffix = bin2hex(random_bytes(16));
    } catch (Throwable $error) {
        return ['success' => false, 'status' => 'temp_name_failed'];
    }
    $prefix = preg_replace('/[^a-z0-9_.-]/i', '', (string)($options['temporary_prefix'] ?? '.e3dc_confirmed.'));
    if ($prefix === '') return ['success' => false, 'status' => 'temp_name_failed'];
    $temporary = $targetDir . '/' . $prefix . $suffix . '.tmp';
    if ($failOperation === 'temp_create') return ['success' => false, 'status' => 'temp_create_failed'];
    $oldUmask = @umask((~$mode) & 0777);
    $handle = @fopen($temporary, 'x+b');
    if (is_int($oldUmask)) @umask($oldUmask);
    if (!is_resource($handle)) return ['success' => false, 'status' => 'temp_create_failed'];

    $published = false;
    try {
        $groupOk = $failOperation !== 'chgrp' && @chgrp($temporary, (int)$identity['group_gid']);
        $modeOk = $failOperation !== 'chmod' && @chmod($temporary, $mode);
        if (!$groupOk || !$modeOk) return ['success' => false, 'status' => 'temp_metadata_failed'];

        $written = 0;
        $length = strlen($payload);
        while ($failOperation !== 'write' && $written < $length) {
            $count = @fwrite($handle, substr($payload, $written));
            if ($count === false || $count <= 0) break;
            $written += $count;
        }
        if ($written !== $length) return ['success' => false, 'status' => 'write_failed'];
        if ($failOperation === 'flush' || !@fflush($handle)) {
            return ['success' => false, 'status' => 'flush_failed'];
        }
        if ($failOperation === 'fsync' || (function_exists('fsync') && !@fsync($handle))) {
            return ['success' => false, 'status' => 'fsync_failed'];
        }
        if (!@rewind($handle)) return ['success' => false, 'status' => 'readback_failed'];
        $preparedReadback = @stream_get_contents($handle);
        clearstatcache(true, $temporary);
        $opened = @fstat($handle);
        $named = @lstat($temporary);
        $dirAfterPrepare = @lstat($targetDir);
        $preparedOk = $failOperation !== 'metadata'
            && $failOperation !== 'readback'
            && is_string($preparedReadback)
            && hash_equals(hash('sha256', $payload), hash('sha256', $preparedReadback))
            && is_array($opened)
            && is_array($named)
            && ((((int)($opened['mode'] ?? 0)) & 0170000) === 0100000)
            && (int)($opened['nlink'] ?? 0) === 1
            && (int)($named['nlink'] ?? 0) === 1
            && (int)($opened['dev'] ?? -1) === (int)($named['dev'] ?? -2)
            && (int)($opened['ino'] ?? -1) === (int)($named['ino'] ?? -2)
            && (int)($opened['uid'] ?? -1) === (int)$identity['publisher_uid']
            && (int)($opened['gid'] ?? -1) === (int)$identity['group_gid']
            && ((((int)($opened['mode'] ?? 0)) & 0777) === $mode)
            && (int)($opened['size'] ?? -1) === $length
            && is_array($dirAfterPrepare)
            && (int)($dirAfterPrepare['dev'] ?? -1) === (int)($dirBefore['dev'] ?? -2)
            && (int)($dirAfterPrepare['ino'] ?? -1) === (int)($dirBefore['ino'] ?? -2);
        if (!$preparedOk) return ['success' => false, 'status' => 'prepared_unconfirmed'];

        clearstatcache(true, $targetFile);
        $targetNow = @lstat($targetFile);
        if (is_array($targetBefore)) {
            $targetStillBound = is_array($targetNow)
                && (int)($targetNow['dev'] ?? -1) === (int)($targetBefore['dev'] ?? -2)
                && (int)($targetNow['ino'] ?? -1) === (int)($targetBefore['ino'] ?? -2)
                && (int)($targetNow['nlink'] ?? 0) === 1;
            $targetRawNow = $targetStillBound
                ? e3dcReadRegularFileBound($targetFile, 4 * 1024 * 1024)
                : null;
            $targetStillBound = $targetStillBound
                && is_string($targetRawNow)
                && is_string($targetRawBefore)
                && hash_equals(hash('sha256', $targetRawBefore), hash('sha256', $targetRawNow));
        } else {
            $targetStillBound = !is_array($targetNow);
        }
        if (!$targetStillBound) return ['success' => false, 'status' => 'target_drift'];

        $cacheFile = (string)($options['cache_file'] ?? '');
        if ($cacheFile !== '') {
            if ($failOperation === 'pre_cache' || !e3dcRemoveConfigCacheFailClosed($cacheFile)) {
                return ['success' => false, 'status' => 'cache_invalidation_failed'];
            }
        }
        if ($failOperation === 'rename' || !@rename($temporary, $targetFile)) {
            return ['success' => false, 'status' => 'rename_failed'];
        }
        $published = true;

        clearstatcache(true, $targetFile);
        $finalNamed = @lstat($targetFile);
        $finalOpened = @fstat($handle);
        $finalReadback = @rewind($handle) ? @stream_get_contents($handle) : false;
        $boundReadback = e3dcReadRegularFileBound($targetFile, 4 * 1024 * 1024);
        $finalOk = $failOperation !== 'final_readback'
            && is_array($finalNamed)
            && is_array($finalOpened)
            && ((((int)($finalNamed['mode'] ?? 0)) & 0170000) === 0100000)
            && (int)($finalNamed['nlink'] ?? 0) === 1
            && (int)($finalOpened['dev'] ?? -1) === (int)($finalNamed['dev'] ?? -2)
            && (int)($finalOpened['ino'] ?? -1) === (int)($finalNamed['ino'] ?? -2)
            && (int)($finalNamed['uid'] ?? -1) === (int)$identity['publisher_uid']
            && (int)($finalNamed['gid'] ?? -1) === (int)$identity['group_gid']
            && ((((int)($finalNamed['mode'] ?? 0)) & 0777) === $mode)
            && is_string($finalReadback)
            && is_string($boundReadback)
            && hash_equals(hash('sha256', $payload), hash('sha256', $finalReadback))
            && hash_equals(hash('sha256', $payload), hash('sha256', $boundReadback));
        if (!$finalOk) {
            return ['success' => false, 'published' => true, 'status' => 'published_unconfirmed'];
        }
        if (!empty($options['require_json']) && !is_array(@json_decode($boundReadback, true))) {
            return ['success' => false, 'published' => true, 'status' => 'published_json_invalid'];
        }

        if (isset($options['after_commit_hook']) && is_callable($options['after_commit_hook'])) {
            ($options['after_commit_hook'])($targetFile, $cacheFile);
        }
        if ($cacheFile !== ''
            && ($failOperation === 'post_cache' || !e3dcRemoveConfigCacheFailClosed($cacheFile))) {
            $rollbackRaw = $options['expected_target_raw'] ?? null;
            $rolledBack = false;
            $cacheRecovered = false;
            if (is_string($rollbackRaw)) {
                $rollbackOptions = $options;
                $rollbackOptions['expected_target_raw'] = $payload;
                $rollbackOptions['expected_existing_mode'] = $mode;
                $rollbackOptions['expected_existing_gid'] = (int)$identity['group_gid'];
                $rollbackOptions['allowed_existing_uids'] = [(int)$identity['publisher_uid']];
                $rollbackOptions['fail_operation'] = '';
                $rollbackOptions['cache_file'] = '';
                unset(
                    $rollbackOptions['after_commit_hook'],
                    $rollbackOptions['target_must_be_absent']
                );
                $rollback = e3dcPublishConfirmedAtomicFile(
                    $targetFile,
                    $rollbackRaw,
                    $mode,
                    $rollbackOptions
                );
                $rolledBack = !empty($rollback['success']);
                $cacheRecovered = $rolledBack && e3dcRemoveConfigCacheFailClosed($cacheFile);
            }
            return [
                'success' => false,
                'published' => !$rolledBack,
                'rolled_back' => $rolledBack,
                'state_unknown' => !$rolledBack || !$cacheRecovered,
                'status' => $rolledBack && $cacheRecovered
                    ? 'post_commit_cache_failed_rolled_back'
                    : 'post_commit_cache_failed_state_unknown',
            ];
        }
        return [
            'success' => true,
            'published' => true,
            'status' => 'ok',
            'path' => $targetFile,
            'sha256' => hash('sha256', $payload),
            'readback' => $boundReadback,
        ];
    } finally {
        @fclose($handle);
        if (!$published && (file_exists($temporary) || is_link($temporary))) @unlink($temporary);
    }
}

function e3dcCreateConfirmedV4Backup($v4Path, $suffix = '', $options = []) {
    $v4Path = (string)$v4Path;
    $preimage = e3dcReadRegularFileBound($v4Path, 4 * 1024 * 1024);
    if (!is_string($preimage) || !is_array(@json_decode($preimage, true))) {
        return ['success' => false, 'status' => 'backup_source_invalid'];
    }
    if (array_key_exists('expected_preimage', $options)
        && (!is_string($options['expected_preimage'])
            || !hash_equals(hash('sha256', $options['expected_preimage']), hash('sha256', $preimage)))) {
        return ['success' => false, 'status' => 'backup_source_drift'];
    }
    $configData = @json_decode($preimage, true);
    $identity = e3dcWebMutationIdentity($options);
    if (empty($identity['success'])) return $identity;
    $dirMode = e3dcConfigSecretDirModeFromData($configData);
    $fileMode = e3dcConfigSecretFileModeFromData($configData);
    $backupDir = (string)($options['backup_dir'] ?? (dirname($v4Path) . '/config_backups'));
    $failOperation = (string)($options['fail_operation'] ?? '');
    if (!is_dir($backupDir)) {
        if ($failOperation === 'backup_dir'
            || is_link($backupDir)
            || !@mkdir($backupDir, $dirMode, true)) {
            return ['success' => false, 'status' => 'backup_directory_failed'];
        }
    }
    clearstatcache(true, $backupDir);
    $dirBefore = @lstat($backupDir);
    if (!is_array($dirBefore)
        || ((((int)($dirBefore['mode'] ?? 0)) & 0170000) !== 0040000)
        || is_link($backupDir)) {
        return ['success' => false, 'status' => 'backup_directory_invalid'];
    }
    if ((int)($dirBefore['uid'] ?? -1) === (int)$identity['publisher_uid']) {
        @chgrp($backupDir, (int)$identity['group_gid']);
        @chmod($backupDir, $dirMode);
        clearstatcache(true, $backupDir);
        $dirBefore = @lstat($backupDir);
    }
    if (!is_array($dirBefore)
        || (int)($dirBefore['gid'] ?? -1) !== (int)$identity['group_gid']
        || ((((int)($dirBefore['mode'] ?? 0)) & 0777) !== ($dirMode & 0777))) {
        return ['success' => false, 'status' => 'backup_directory_metadata_invalid'];
    }

    $safeSuffix = preg_replace('/[^A-Za-z0-9_-]/', '', (string)$suffix);
    try {
        $random = bin2hex(random_bytes(8));
    } catch (Throwable $error) {
        return ['success' => false, 'status' => 'backup_name_failed'];
    }
    $retentionClass = (($options['retention_class'] ?? 'automatic') === 'manual')
        ? 'manual'
        : 'automatic';
    $name = 'e3dc_v4_'
        . ($retentionClass === 'manual' ? 'manual_' : '')
        . date('Ymd_His')
        . ($safeSuffix !== '' ? '_' . $safeSuffix : '')
        . '_' . $random . '.json';
    $target = rtrim($backupDir, '/') . '/' . $name;
    $mappedFailure = str_starts_with($failOperation, 'backup_')
        ? substr($failOperation, strlen('backup_'))
        : $failOperation;
    $publishOptions = $options;
    $publishOptions['fail_operation'] = $mappedFailure;
    $publishOptions['target_must_be_absent'] = true;
    $publishOptions['require_json'] = true;
    $publishOptions['temporary_prefix'] = '.e3dc_backup.';
    unset(
        $publishOptions['cache_file'],
        $publishOptions['after_commit_hook'],
        $publishOptions['retention_class'],
        $publishOptions['prune_limit']
    );
    $published = e3dcPublishConfirmedAtomicFile($target, $preimage, $fileMode, $publishOptions);
    if (empty($published['success'])) {
        return [
            'success' => false,
            'status' => (string)($published['status'] ?? 'backup_publish_failed'),
        ];
    }
    $confirmed = e3dcReadRegularFileBound($target, 4 * 1024 * 1024);
    if (!is_string($confirmed)
        || !hash_equals(hash('sha256', $preimage), hash('sha256', $confirmed))) {
        return ['success' => false, 'status' => 'backup_readback_failed'];
    }

    $limit = max(1, (int)($options['prune_limit'] ?? 20));
    $retention = e3dcPruneAutomaticConfigBackups($backupDir, $limit);
    $retentionWarning = e3dcConfigRetentionWarning($retention);
    if (is_string($retentionWarning) && $retentionWarning !== '') {
        error_log('Backup-Hinweis: ' . $retentionWarning);
    }
    return [
        'success' => true,
        'status' => 'backup_confirmed',
        'path' => $target,
        'retention_class' => $retentionClass,
        'retention' => $retention,
        'retention_warning' => $retentionWarning,
        'preimage_sha256' => hash('sha256', $preimage),
        'backup_sha256' => hash('sha256', $confirmed),
        'preimage' => $preimage,
    ];
}

function e3dcAcquireV4MutationLock($v4Path, $options = []) {
    $v4Path = (string)$v4Path;
    $identity = e3dcWebMutationIdentity($options);
    if (empty($identity['success'])) return $identity;
    $directory = dirname($v4Path);
    $directoryBefore = @lstat($directory);
    if (!is_array($directoryBefore)
        || ((((int)($directoryBefore['mode'] ?? 0)) & 0170000) !== 0040000)
        || is_link($directory)) {
        return ['success' => false, 'status' => 'lock_directory_invalid'];
    }
    $lockPath = (string)($options['lock_path'] ?? ($directory . '/.e3dc_v4.transaction.lock'));
    if (is_link($lockPath)) return ['success' => false, 'status' => 'lock_invalid'];
    $handle = @fopen($lockPath, 'c+b');
    if (!is_resource($handle)) return ['success' => false, 'status' => 'lock_open_failed'];
    clearstatcache(true, $lockPath);
    $opened = @fstat($handle);
    $named = @lstat($lockPath);
    if (is_array($opened) && (int)($opened['uid'] ?? -1) === (int)$identity['publisher_uid']) {
        @chgrp($lockPath, (int)$identity['group_gid']);
        @chmod($lockPath, 0660);
        clearstatcache(true, $lockPath);
        $opened = @fstat($handle);
        $named = @lstat($lockPath);
    }
    $sourceStat = @lstat($v4Path);
    $allowedOwners = [(int)$identity['publisher_uid']];
    if (is_array($sourceStat)) $allowedOwners[] = (int)($sourceStat['uid'] ?? -1);
    $metadataOk = is_array($opened)
        && is_array($named)
        && ((((int)($opened['mode'] ?? 0)) & 0170000) === 0100000)
        && (int)($opened['nlink'] ?? 0) === 1
        && (int)($named['nlink'] ?? 0) === 1
        && (int)($opened['dev'] ?? -1) === (int)($named['dev'] ?? -2)
        && (int)($opened['ino'] ?? -1) === (int)($named['ino'] ?? -2)
        && in_array((int)($opened['uid'] ?? -1), array_unique($allowedOwners), true)
        && (int)($opened['gid'] ?? -1) === (int)$identity['group_gid']
        && ((((int)($opened['mode'] ?? 0)) & 0777) === 0660);
    if (!$metadataOk || !@flock($handle, LOCK_EX)) {
        @fclose($handle);
        return ['success' => false, 'status' => $metadataOk ? 'lock_failed' : 'lock_metadata_invalid'];
    }
    return [
        'success' => true,
        'status' => 'locked',
        'handle' => $handle,
        'path' => $lockPath,
    ];
}

function e3dcReleaseV4MutationLock($lock) {
    if (!is_array($lock) || !is_resource($lock['handle'] ?? null)) return;
    @flock($lock['handle'], LOCK_UN);
    @fclose($lock['handle']);
}

function e3dcMutateV4ConfigDetailed(
    $mutator,
    $backupSuffix = 'web',
    $v4Path = null,
    $cacheFile = null,
    $options = []
) {
    if (!is_callable($mutator)) return ['success' => false, 'status' => 'mutator_invalid'];
    $v4Path = is_string($v4Path) && $v4Path !== ''
        ? $v4Path
        : '/var/www/html/data/e3dc_v4.json';
    $cacheFile = is_string($cacheFile) && $cacheFile !== ''
        ? $cacheFile
        : '/var/www/html/ramdisk/e3dc_config_cache.json';
    if (basename($v4Path) !== 'e3dc_v4.json' || !is_file($v4Path) || is_link($v4Path)) {
        return ['success' => false, 'status' => 'config_missing'];
    }
    $lock = e3dcAcquireV4MutationLock($v4Path, $options);
    if (empty($lock['success'])) return $lock;
    try {
        $preimage = e3dcReadRegularFileBound($v4Path, 4 * 1024 * 1024);
        $current = is_string($preimage) ? @json_decode($preimage, true) : null;
        if (!is_string($preimage) || !is_array($current)) {
            return ['success' => false, 'status' => 'config_invalid_json'];
        }
        $mutation = $mutator($current, $preimage);
        if (!is_array($mutation) || empty($mutation['success'])) {
            return is_array($mutation)
                ? array_merge(['success' => false, 'status' => 'mutation_rejected'], $mutation)
                : ['success' => false, 'status' => 'mutation_invalid'];
        }
        $next = $mutation['data'] ?? null;
        if (!is_array($next)) return ['success' => false, 'status' => 'mutation_data_invalid'];
        $json = @json_encode($next, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
        if (!is_string($json)) return ['success' => false, 'status' => 'config_encode_failed'];
        $payload = $json . "\n";
        // Der Config-Editor bindet das Leselimit der Writer-Zulassung an exakt diese Schreibbytes.
        if (array_key_exists('max_json_bytes', $options)) {
            $maxBytes = $options['max_json_bytes'];
            if (!is_int($maxBytes) || $maxBytes < 1) return ['success' => false, 'status' => 'config_size_limit_invalid'];
            if (strlen($payload) > $maxBytes) {
                return ['success' => false, 'status' => 'config_too_large', 'published' => false,
                    'serialized_bytes' => strlen($payload), 'max_json_bytes' => $maxBytes];
            }
        }
        if (hash_equals(hash('sha256', $preimage), hash('sha256', $payload))) {
            $result = array_merge($mutation, [
                'success' => true,
                'status' => 'no_changes',
                'published' => false,
                'readback' => $preimage,
            ]);
            unset($result['data']);
            return $result;
        }

        $backupOptions = $options;
        $backupOptions['expected_preimage'] = $preimage;
        $backup = e3dcCreateConfirmedV4Backup($v4Path, $backupSuffix, $backupOptions);
        if (empty($backup['success'])) {
            return [
                'success' => false,
                'status' => (string)($backup['status'] ?? 'backup_failed'),
                'backup_failed' => true,
            ];
        }
        $identity = e3dcWebMutationIdentity($options);
        if (empty($identity['success'])) return $identity;
        $currentMode = e3dcConfigSecretFileModeFromData($current);
        $publishOptions = $options;
        $publishOptions['expected_target_raw'] = $preimage;
        $publishOptions['expected_existing_mode'] = $currentMode;
        $publishOptions['expected_existing_gid'] = (int)$identity['group_gid'];
        $sourceStat = @lstat($v4Path);
        $publishOptions['allowed_existing_uids'] = array_values(array_unique([
            (int)$identity['publisher_uid'],
            is_array($sourceStat) ? (int)($sourceStat['uid'] ?? -1) : -1,
        ]));
        $publishOptions['cache_file'] = $cacheFile;
        $publishOptions['require_json'] = true;
        $publishOptions['temporary_prefix'] = '.e3dc_v4_publish.';
        $published = e3dcPublishConfirmedAtomicFile(
            $v4Path,
            $payload,
            e3dcConfigSecretFileModeFromData($next),
            $publishOptions
        );
        $result = array_merge($mutation, $published, [
            'backup_path' => (string)$backup['path'],
            'backup_retention' => $backup['retention'] ?? null,
            'backup_retention_warning' => $backup['retention_warning'] ?? null,
        ]);
        unset($result['data']);
        if (!empty($result['success'])) e3dcInvalidateConfigRequestMemo();
        return $result;
    } finally {
        e3dcReleaseV4MutationLock($lock);
    }
}

function e3dcWriteJsonPreservingOwner($path, $json, $fileMode) {
    if (basename((string)$path) !== 'e3dc_v4.json') return false;
    if (!file_exists($path) || !is_writable($path) || is_link($path)) return false;
    $payload = $json . "\n";
    $fh = @fopen($path, 'r+b');
    if ($fh === false || !e3dcJsonWriteHandleMatchesPath($fh, $path)) {
        if (is_resource($fh)) @fclose($fh);
        return false;
    }
    $ok = false;
    if (@flock($fh, LOCK_EX)) {
        if (!e3dcJsonWriteHandleMatchesPath($fh, $path)) {
            @flock($fh, LOCK_UN);
            @fclose($fh);
            return false;
        }
        $opened = @fstat($fh);
        $groupInfo = function_exists('posix_getgrnam') ? @posix_getgrnam('www-data') : false;
        $metadataOk = is_array($opened)
            && is_array($groupInfo)
            && (int)($opened['gid'] ?? -1) === (int)($groupInfo['gid'] ?? -2)
            && ((((int)($opened['mode'] ?? 0)) & 0777) === ((int)$fileMode & 0777));
        if (!$metadataOk) {
            error_log('e3dc_v4.json hat nicht die erwarteten Rechte; bitte den Rechte-Systemjob ausführen.');
        }
        @rewind($fh);
        $original = $metadataOk ? @stream_get_contents($fh) : false;
        if (is_string($original)) {
            $ok = e3dcWriteLockedStreamFully($fh, $payload)
                && e3dcJsonWriteHandleMatchesPath($fh, $path);
            if (!$ok) {
                $rolledBack = e3dcJsonWriteHandleMatchesPath($fh, $path)
                    && e3dcWriteLockedStreamFully($fh, $original);
                if (!$rolledBack) {
                    error_log('e3dc_v4.json konnte nach einem Schreibfehler nicht vollständig zurückgesetzt werden.');
                }
            }
        }
        @flock($fh, LOCK_UN);
    }
    @fclose($fh);
    return $ok;
}

function e3dcWriteJsonAtomic($path, $json) {
    $dir = dirname($path);
    if (!is_dir($dir)) return false;
    $fileMode = e3dcJsonAtomicFileMode($path, $json);
    if (e3dcWriteJsonPreservingOwner($path, $json, $fileMode)) {
        if (basename((string)$path) === 'e3dc_v4.json') {
            e3dcInvalidateConfigRequestMemo();
        }
        return true;
    }
    if (basename((string)$path) === 'e3dc_v4.json' && (file_exists($path) || is_link($path))) {
        // Bei einer bestehenden V4-Konfiguration niemals nach einem
        // fehlgeschlagenen gebundenen Write per Rename den Eigentümer wechseln.
        return false;
    }
    $tmpFile = tempnam($dir, '.e3dc_v4_');
    if ($tmpFile === false) return false;
    $ok = @file_put_contents($tmpFile, $json . "\n", LOCK_EX) !== false;
    if ($ok) {
        @chgrp($tmpFile, 'www-data');
        @chmod($tmpFile, $fileMode);
        $ok = @rename($tmpFile, $path);
    }
    if (!$ok) {
        @unlink($tmpFile);
        return false;
    }
    @chgrp($path, 'www-data');
    @chmod($path, $fileMode);
    if (basename((string)$path) === 'e3dc_v4.json') {
        e3dcInvalidateConfigRequestMemo();
    }
    return true;
}

function e3dcReadExistingJsonOrFalse($path) {
    if (!file_exists($path)) return [];
    $raw = @file_get_contents($path);
    if ($raw === false) return false;
    $decoded = @json_decode($raw, true);
    return is_array($decoded) ? $decoded : false;
}

/**
 * Speichert V4-Konfigurationswerte atomar in e3dc_v4.json.
 * Legacy-TXT-Dateien werden hier bewusst nicht mehr beschrieben.
 */
function saveE3dcConfigValuesDetailed($updates, $v4Path = null, $cacheFile = null, $options = []) {
    if (!is_array($updates) || empty($updates)) {
        return ['success' => false, 'status' => 'updates_invalid'];
    }

    $normalizedUpdates = [];
    foreach ($updates as $key => $value) {
        $key = strtolower(trim((string)$key));
        if (!preg_match('/^[a-z0-9_]+$/i', $key)) {
            continue;
        }
        $normalizedUpdates[$key] = is_string($value) ? trim($value) : $value;
    }
    if ($normalizedUpdates === []) return ['success' => false, 'status' => 'updates_invalid'];

    return e3dcMutateV4ConfigDetailed(
        static function($data) use ($normalizedUpdates) {
            foreach ($normalizedUpdates as $key => $value) $data[$key] = $value;
            return ['success' => true, 'data' => $data];
        },
        'setting',
        $v4Path,
        $cacheFile,
        $options
    );
}

function saveE3dcConfigValues($updates, $v4Path = null, $cacheFile = null, $options = []) {
    $result = saveE3dcConfigValuesDetailed($updates, $v4Path, $cacheFile, $options);
    $GLOBALS['e3dc_config_save_last_result'] = $result;
    return !empty($result['success']);
}

function e3dcLastConfigSaveResult() {
    $result = $GLOBALS['e3dc_config_save_last_result'] ?? null;
    return is_array($result) ? $result : ['success' => false, 'status' => 'not_available'];
}

function saveE3dcConfigValue($key, $value) {
    return saveE3dcConfigValues([$key => $value]);
}

function loadE3dcRawConfigData() {
    $v4Path = '/var/www/html/data/e3dc_v4.json';
    if (!file_exists($v4Path)) return [];
    $decoded = @json_decode(@file_get_contents($v4Path), true);
    return is_array($decoded) ? $decoded : [];
}

function saveE3dcRawConfigData($data) {
    if (!is_array($data)) return false;
    $v4Path = '/var/www/html/data/e3dc_v4.json';
    $cacheFile = '/var/www/html/ramdisk/e3dc_config_cache.json';
    $json = json_encode($data, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    if ($json === false) return false;

    $ok = e3dcWriteJsonAtomic($v4Path, $json);

    if ($ok && file_exists($cacheFile)) @unlink($cacheFile);
    return $ok;
}

function energyFlowDefaultColors() {
    return [
        'pv' => '#ffc107',
        'external_pv' => '#22c55e',
        'grid' => '#6c757d',
        'grid_import' => '#ef4444',
        'grid_export' => '#2ecc71',
        'home' => '#0dcaf0',
        'battery' => '#198754',
        'battery_charge' => '#2ecc71',
        'wallbox' => '#2ecc71',
        'wallbox2' => '#34d399',
        'heatpump' => '#f97316',
        'heater' => '#fd7e14',
        'climate' => '#38bdf8',
        'generation' => '#22c55e',
        'consumption' => '#0dcaf0',
        'center' => '#0d6efd'
    ];
}

function energyFlowDefaultLabels() {
    return [
        'pv' => 'E3DC-PV', 'external_pv' => 'Zusatz-WR', 'grid' => 'Netz',
        'battery' => 'Speicher', 'home' => 'Haus', 'wallbox' => 'Wallbox 1',
        'wallbox2' => 'Wallbox 2', 'heatpump' => 'Wärmepumpe', 'heater' => 'Heizstab',
        'climate' => 'Klima', 'generation' => 'Erzeugung', 'consumption' => 'Verbrauch'
    ];
}

/** Namen der weiteren E3DC einer Farm nach Position ab 1; ohne Eintrag leer. */
function e3dcFarmDeviceNames($cfg) {
    $list = $cfg['farm_devices_config'] ?? '';
    if (is_string($list)) $list = json_decode($list, true);
    $names = [];
    foreach (is_array($list) ? $list : [] as $entry) {
        if (!is_array($entry)) continue;
        $name = sanitizeEnergyFlowLabel($entry['name'] ?? '');
        if ($name === '' && trim((string)($entry['ip'] ?? '')) === '') continue;
        $slot = count($names) + 1;
        $names[$slot] = $name !== '' ? $name : 'E3DC ' . $slot;
    }
    return $names;
}

/** Gespeicherte Schlüssel der Farmkreise (farm_1 bis farm_99) in Reihenfolge der Geräte. */
function energyFlowFarmKeys($values) {
    $keys = preg_grep('/^farm_[1-9][0-9]?$/D', array_map('strval', array_keys($values)));
    natsort($keys);
    return array_values($keys);
}

/** Stil der Farmkreise und der Farm-Karte; wird nur bei eingetragenen Geräten ausgegeben. */
function energyFlowFarmStyles($rows, $layout) {
    $size = $layout !== 'desktop' ? '84px' : ($rows > 3 ? 'min(130px, 16cqw)' : '130px');
    if ($layout === 'desktop' && $rows > 3) $rows = ceil($rows / 2);
    $height = $layout === 'desktop' ? '' : '#flow-view.flow-has-farm { min-height: max(520px, calc(var(--flow-farm-rows) * 100px + 60px)); } #flow-view .node-generation { width: 72px; height: 72px; }';
    $wide = $layout === 'desktop' ? '' : '@media (min-width: 700px) { #flow-view { --flow-farm-size: 116px; } }';
    return '<style>
#flow-view { --flow-farm-rows: ' . (int)$rows . '; --flow-farm-size: ' . $size . '; }
' . $height . $wide . '
#flow-view .flow-canvas { container-type: size; }
#flow-view .node-farm { width: var(--flow-farm-size); height: var(--flow-farm-size); width: min(var(--flow-farm-size), calc(86cqh / var(--flow-farm-rows))); height: min(var(--flow-farm-size), calc(86cqh / var(--flow-farm-rows))); }
#flow-view .node-farm, #flow-view .node-generation { cursor: pointer; }
#flow-view .node-farm:focus-visible, #flow-view .node-generation:focus-visible { outline: 2px solid var(--bs-body-color); outline-offset: 4px; }
#flow-view .node-farm .label { max-width: calc(100% - 8px); line-height: 1.3; }
#flow-view .node-farm .flow-farm-soc { color: var(--bs-body-color); text-transform: none; letter-spacing: 0; margin-top: 2px; }
#flow-view .node-farm.is-missing { color: #8a939d !important; border-color: #8a939d !important; border-style: dashed; box-shadow: none !important; }
.flow-farm-warn { position: absolute; top: 2px; right: 8%; width: 18px; height: 18px; border-radius: 50%; background: #ffb74d; color: #1e1e1e; font: 700 13px/18px sans-serif; }
.flow-farm-section { border-top: 1px solid rgba(148,163,184,0.32); margin-top: 8px; padding-top: 4px; }
.flow-farm-alert { color: #ffb74d; margin-top: 6px; }
.flow-farm-missing { color: #ff7b72; white-space: nowrap; }
[data-bs-theme="light"] .flow-farm-alert { color: #9a5300; }
[data-bs-theme="light"] .flow-farm-missing { color: #b3261e; }
.flow-hover-panel.flow-farm-below { position: static; min-width: 0; max-width: none; margin: 0 0 10px; box-shadow: none; }
.farm-card { width: min(860px, calc(100% - 24px)); max-height: calc(100% - 24px); padding: 16px; overflow: auto; border: 1px solid var(--bs-border-color); border-radius: 14px; background: var(--bs-body-bg); color: var(--bs-body-color); }
.farm-card::backdrop { background: rgba(0,0,0,0.55); }
.farm-card-head, .farm-card-device-head { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; margin-bottom: 10px; }
.farm-card-head h2, .farm-card-device-head h3 { margin: 0; font-size: 1.05rem; font-weight: 700; overflow-wrap: anywhere; }
.farm-card-devices { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); gap: 12px; }
.farm-card-device { border: 1px solid var(--bs-border-color); border-radius: 10px; padding: 12px 14px; background: var(--bs-tertiary-bg); font-size: 0.85rem; }
.farm-card-pv { color: #ffc107; white-space: nowrap; }
[data-bs-theme="light"] .farm-card-pv { color: #8a5f00; }
.farm-card-bar { position: relative; height: 7px; margin: 3px 0 7px; border-radius: 4px; background: var(--bs-border-color); }
.farm-card-bar i { display: block; height: 100%; border-radius: 4px; }
.farm-card-bar u { position: absolute; top: -4px; width: 2px; height: 15px; background: var(--bs-body-color); }
</style>';
}

function sanitizeEnergyFlowLabel($value) {
    if (!is_scalar($value)) return '';
    $value = trim(strip_tags((string)$value));
    $value = preg_replace('/[\x00-\x1F\x7F]/u', '', $value) ?? '';
    if ($value === '') return '';
    return function_exists('mb_substr') ? mb_substr($value, 0, 32, 'UTF-8') : substr($value, 0, 32);
}

function sanitizeEnergyFlowLabels($labels) {
    $clean = [];
    if (!is_array($labels)) return $clean;
    foreach (array_merge(array_keys(energyFlowDefaultLabels()), energyFlowFarmKeys($labels)) as $key) {
        if (!array_key_exists($key, $labels)) continue;
        $alias = sanitizeEnergyFlowLabel($labels[$key]);
        if ($alias !== '') $clean[$key] = $alias;
    }
    return $clean;
}

function normalizeEnergyFlowColor($value, $fallback = '#6c757d') {
    $value = strtolower(trim((string)$value));
    if (preg_match('/^#[0-9a-f]{6}$/', $value)) return $value;
    if (preg_match('/^#([0-9a-f])([0-9a-f])([0-9a-f])$/', $value, $m)) {
        return '#' . $m[1] . $m[1] . $m[2] . $m[2] . $m[3] . $m[3];
    }
    return $fallback;
}

function normalizeEnergyFlowPercent($value, $fallback) {
    if (is_string($value)) $value = str_replace(',', '.', trim($value));
    if (!is_numeric($value)) return (float)$fallback;
    return max(4.0, min(96.0, round((float)$value, 2)));
}

function sanitizeEnergyFlowNodes($nodes) {
    $allowed = ['pv', 'external_pv', 'grid', 'battery', 'home', 'wallbox', 'wallbox2', 'heatpump', 'heater', 'climate', 'generation', 'consumption', 'center'];
    $clean = [];
    if (!is_array($nodes)) return $clean;
    foreach (array_merge($allowed, energyFlowFarmKeys($nodes)) as $key) {
        if (!isset($nodes[$key]) || !is_array($nodes[$key])) continue;
        $clean[$key] = [
            'x' => normalizeEnergyFlowPercent($nodes[$key]['x'] ?? null, 50),
            'y' => normalizeEnergyFlowPercent($nodes[$key]['y'] ?? null, 50)
        ];
    }
    return $clean;
}

function normalizeEnergyFlowUiConfig($raw) {
    if (!is_array($raw)) $raw = [];
    $stored = (isset($raw['ui_energy_flow']) && is_array($raw['ui_energy_flow'])) ? $raw['ui_energy_flow'] : [];
    $defaults = energyFlowDefaultColors();
    $colors = $defaults;
    if (isset($stored['colors']) && is_array($stored['colors'])) {
        foreach ($defaults as $key => $fallback) {
            if (isset($stored['colors'][$key])) {
                $colors[$key] = normalizeEnergyFlowColor($stored['colors'][$key], $fallback);
            }
        }
    }
    $state = [
        'desktop' => ['nodes' => sanitizeEnergyFlowNodes($stored['desktop']['nodes'] ?? [])],
        'mobile' => ['nodes' => sanitizeEnergyFlowNodes($stored['mobile']['nodes'] ?? [])],
        'colors' => $colors,
        'labels' => sanitizeEnergyFlowLabels($stored['labels'] ?? [])
    ];
    $canonical = function($value) {
        $json = json_encode($value, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
        return hash('sha256', $json === false ? '' : $json);
    };
    $state['revisions'] = [
        'desktop' => $canonical($state['desktop']['nodes']),
        'mobile' => $canonical($state['mobile']['nodes']),
        'appearance' => $canonical(['colors' => $state['colors'], 'labels' => $state['labels']])
    ];
    $state['revision'] = $canonical([
        'desktop' => $state['desktop'],
        'mobile' => $state['mobile'],
        'colors' => $state['colors'],
        'labels' => $state['labels']
    ]);
    return $state;
}

function getEnergyFlowUiConfig() {
    return normalizeEnergyFlowUiConfig(loadE3dcRawConfigData());
}

function saveEnergyFlowUiPatchLocked($layout, $nodes, $colorPatch, $labelPatch, $baseRevisions = [], $v4Path = null, $cacheFile = null, $options = []) {
    $layout = strtolower(trim((string)$layout));
    if (!in_array($layout, ['desktop', 'mobile'], true)) {
        return ['success' => false, 'status' => 'invalid_layout'];
    }
    $nodePatch = sanitizeEnergyFlowNodes($nodes);
    if (!is_array($nodes) || count($nodePatch) === 0) {
        return ['success' => false, 'status' => 'invalid_nodes'];
    }
    $expectedLayoutRevision = is_array($baseRevisions) ? strtolower(trim((string)($baseRevisions[$layout] ?? ''))) : '';
    $appearanceChanges = (is_array($colorPatch) && count($colorPatch) > 0)
        || (is_array($labelPatch) && count($labelPatch) > 0);
    $expectedAppearanceRevision = is_array($baseRevisions) ? strtolower(trim((string)($baseRevisions['appearance'] ?? ''))) : '';
    if (!preg_match('/^[0-9a-f]{64}$/', $expectedLayoutRevision)
        || ($appearanceChanges && !preg_match('/^[0-9a-f]{64}$/', $expectedAppearanceRevision))) {
        return ['success' => false, 'status' => 'invalid_base_revision'];
    }
    return e3dcMutateV4ConfigDetailed(
        static function($decoded) use (
            $layout,
            $nodePatch,
            $colorPatch,
            $labelPatch,
            $expectedLayoutRevision,
            $expectedAppearanceRevision,
            $appearanceChanges
        ) {
            $before = normalizeEnergyFlowUiConfig($decoded);
            $layoutConflict = !e3dcWebAuthHashEquals($before['revisions'][$layout] ?? '', $expectedLayoutRevision);
            $appearanceConflict = $appearanceChanges
                && !e3dcWebAuthHashEquals($before['revisions']['appearance'] ?? '', $expectedAppearanceRevision);

            if ($layoutConflict || $appearanceConflict) {
                return [
                    'success' => false,
                    'status' => 'revision_conflict',
                    'conflicts' => array_values(array_filter([
                        $layoutConflict ? $layout : null,
                        $appearanceConflict ? 'appearance' : null
                    ])),
                    'ui_energy_flow' => $before,
                    'revision' => $before['revision'] ?? '',
                    'revisions' => $before['revisions'] ?? []
                ];
            }

            $ui = (isset($decoded['ui_energy_flow']) && is_array($decoded['ui_energy_flow']))
                ? $decoded['ui_energy_flow']
                : [];
            $ui[$layout] = is_array($ui[$layout] ?? null) ? $ui[$layout] : [];
            $storedNodes = (isset($ui[$layout]['nodes']) && is_array($ui[$layout]['nodes']))
                ? $ui[$layout]['nodes']
                : [];
            foreach ($nodePatch as $key => $position) {
                $storedNode = is_array($storedNodes[$key] ?? null) ? $storedNodes[$key] : [];
                $storedNode['x'] = $position['x'];
                $storedNode['y'] = $position['y'];
                $storedNodes[$key] = $storedNode;
            }
            $ui[$layout]['nodes'] = $storedNodes;

            $defaults = energyFlowDefaultColors();
            $storedColors = (isset($ui['colors']) && is_array($ui['colors'])) ? $ui['colors'] : [];
            if (is_array($colorPatch)) {
                foreach ($colorPatch as $key => $value) {
                    if (!array_key_exists($key, $defaults)) continue;
                    $storedColors[$key] = normalizeEnergyFlowColor($value, $defaults[$key]);
                }
            }
            $ui['colors'] = $storedColors;

            $storedLabels = (isset($ui['labels']) && is_array($ui['labels'])) ? $ui['labels'] : [];
            if (is_array($labelPatch)) {
                foreach ($labelPatch as $key => $value) {
                    if (!array_key_exists($key, energyFlowDefaultLabels()) && !energyFlowFarmKeys([$key => 1])) continue;
                    $alias = sanitizeEnergyFlowLabel($value);
                    if ($alias === '') unset($storedLabels[$key]);
                    else $storedLabels[$key] = $alias;
                }
            }
            $ui['labels'] = $storedLabels;
            $decoded['ui_energy_flow'] = $ui;
            $after = normalizeEnergyFlowUiConfig($decoded);
            return [
                'success' => true,
                'status' => 'saved',
                'data' => $decoded,
                'layout' => $layout,
                'ui_energy_flow' => $after,
                'revision' => $after['revision'] ?? '',
                'revisions' => $after['revisions'] ?? [],
            ];
        },
        'energy_flow',
        $v4Path,
        $cacheFile,
        $options
    );
}

function handleEnergyFlowLayout() {
    $payload = null;
    if (($_POST['action'] ?? '') === 'save_energy_flow_layout') {
        $payload = $_POST;
    } else {
        $rawBody = @file_get_contents('php://input');
        $decoded = @json_decode($rawBody, true);
        if (is_array($decoded) && ($decoded['action'] ?? '') === 'save_energy_flow_layout') {
            $payload = $decoded;
        }
    }
    if ($payload === null) return;

    e3dcRequirePostMutation(true);
    header('Content-Type: application/json; charset=utf-8');

    $layout = strtolower(trim((string)($payload['layout'] ?? '')));
    if (!in_array($layout, ['desktop', 'mobile'], true)) {
        http_response_code(400);
        echo json_encode(['success' => false, 'error' => 'ungültiges_layout']);
        exit;
    }

    $schemaVersion = trim((string)($payload['schema_version'] ?? ''));
    $colorPatch = isset($payload['colors_patch']) && is_array($payload['colors_patch'])
        ? $payload['colors_patch']
        : [];
    $labelPatch = isset($payload['labels_patch']) && is_array($payload['labels_patch'])
        ? $payload['labels_patch']
        : [];
    if ($schemaVersion !== 'energy_flow_layout_patch_v2') {
        http_response_code(409);
        echo json_encode([
            'success' => false,
            'status' => 'client_refresh_required',
            'error' => 'Seite neu laden, bevor das Layout gespeichert wird.'
        ]);
        exit;
    }

    $result = saveEnergyFlowUiPatchLocked(
        $layout,
        $payload['nodes'] ?? [],
        $colorPatch,
        $labelPatch,
        $payload['base_revisions'] ?? []
    );
    if (empty($result['success'])) {
        $status = (string)($result['status'] ?? '');
        http_response_code(in_array($status, ['revision_conflict', 'invalid_base_revision'], true) ? 409 : 500);
        $result['error'] = $status === 'revision_conflict'
            ? 'Das Layout wurde zwischenzeitlich geändert. Bitte Seite neu laden.'
            : ($status === 'invalid_base_revision'
                ? 'Seite neu laden, bevor das Layout gespeichert wird.'
                : 'Layout konnte nicht gespeichert werden.');
    }
    echo json_encode($result, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    exit;
}

function e3dcPushSystemWarningsEnabled($value): bool {
    return $value === null || $value === ''
        || (is_scalar($value) && in_array(strtolower(trim((string)$value)), ['1', 'true', 'yes', 'on', 'ja'], true));
}

function cfgBool($value, $default = false) {
    if (is_bool($value)) return $value;
    if ($value === null || $value === '') return $default;
    $v = strtolower(trim((string)$value));
    if (in_array($v, ['1', 'true', 'yes', 'on', 'ja', 'ein'], true)) return true;
    if (in_array($v, ['0', 'false', 'no', 'off', 'nein', 'aus'], true)) return false;
    return $default;
}

function e3dcPayloadContextValid($payload) {
    if (!is_array($payload)) return false;
    if (!array_key_exists('context_valid', $payload)) return true;
    $value = $payload['context_valid'];
    if (is_bool($value)) return $value;
    return !in_array(strtolower(trim((string)$value)), ['0', 'false', 'no', 'off', 'invalid'], true);
}

function cfgHasAddress($value) {
    $v = trim((string)($value ?? ''));
    $vLower = strtolower($v);
    return $v !== '' && !in_array($vLower, ['0', '0.0.0.0', 'none', 'null', 'false', 'off', 'disabled'], true);
}

function readExternalPvTopologyEvidence($path = '/var/www/html/data/external_pv_topology.json') {
    $unknown = [
        'topology_present' => false,
        'valid' => false,
        'source' => 'none',
        'evidence_state' => 'unknown',
        'reason' => 'not_confirmed',
    ];
    if (is_link($path)) {
        return array_merge($unknown, ['evidence_state' => 'invalid', 'reason' => 'state_not_regular']);
    }
    $metadata = @lstat($path);
    if ($metadata === false) {
        return file_exists($path)
            ? array_merge($unknown, ['evidence_state' => 'invalid', 'reason' => 'state_metadata_unavailable'])
            : $unknown;
    }
    if (($metadata['mode'] & 0170000) !== 0100000 || ($metadata['mode'] & 0777) !== 0664) {
        return array_merge($unknown, ['evidence_state' => 'invalid', 'reason' => 'state_mode_or_type_invalid']);
    }
    $raw = @file_get_contents($path);
    if (!is_string($raw) || $raw === '' || strlen($raw) > 4096) {
        return array_merge($unknown, ['evidence_state' => 'invalid', 'reason' => 'state_untrusted']);
    }
    $payload = json_decode($raw, true);
    $expectedKeys = [
        'schema_version', 'topology_present', 'valid', 'source', 'evidence_state',
        'confirmation_samples', 'minimum_power_w', 'confirmed_at',
    ];
    if (!is_array($payload)) {
        return array_merge($unknown, ['evidence_state' => 'invalid', 'reason' => 'state_untrusted']);
    }
    $actualKeys = array_keys($payload);
    sort($actualKeys);
    $sortedExpected = $expectedKeys;
    sort($sortedExpected);
    if ($actualKeys !== $sortedExpected) {
        return array_merge($unknown, ['evidence_state' => 'invalid', 'reason' => 'schema_fields_invalid']);
    }
    foreach ($expectedKeys as $key) {
        if (substr_count($raw, '"' . $key . '"') !== 1) {
            return array_merge($unknown, ['evidence_state' => 'invalid', 'reason' => 'duplicate_or_missing_field']);
        }
    }
    $confirmedAt = $payload['confirmed_at'] ?? null;
    $samples = $payload['confirmation_samples'] ?? null;
    $minimumPower = $payload['minimum_power_w'] ?? null;
    $valid = ($payload['schema_version'] ?? null) === 'external_pv_topology_v1'
        && ($payload['topology_present'] ?? null) === true
        && ($payload['valid'] ?? null) === true
        && ($payload['source'] ?? null) === 'e3dc_add_power'
        && ($payload['evidence_state'] ?? null) === 'confirmed'
        && is_int($samples) && $samples >= 3
        && (is_int($minimumPower) || is_float($minimumPower)) && is_finite((float)$minimumPower) && (float)$minimumPower >= 100.0
        && is_int($confirmedAt) && $confirmedAt > 0;
    if (!$valid) {
        return array_merge($unknown, ['evidence_state' => 'invalid', 'reason' => 'state_contract_invalid']);
    }
    return [
        'topology_present' => true,
        'valid' => true,
        'source' => 'e3dc_add_power',
        'evidence_state' => 'confirmed',
        'reason' => 'multi_sample_confirmed',
        'confirmation_samples' => $samples,
        'confirmed_at' => $confirmedAt,
    ];
}

function normalizeWallboxTypeConfig($type) {
    $type = strtolower(trim((string)$type));
    $aliases = [
        'goe' => 'go-e',
        'openwb-pro' => 'openwb_pro',
        'openwbpro' => 'openwb_pro',
        'e3dc_multi_connect' => 'e3dc_multi',
        'e3dc-multi' => 'e3dc_multi',
        'e3dc multi' => 'e3dc_multi',
        'e3dc_easy' => 'e3dc_easy_connect', // Wie config_manager.WALLBOX_TYPE_ALIASES
        'e3dc_legacy' => 'e3dc',
        'native' => 'e3dc',
        'off' => 'none',
        'disabled' => 'none',
        'deaktiviert' => 'none',
        'aus' => 'none',
        'keine' => 'none',
        'keine_wallbox' => 'none',
        'no_wallbox' => 'none',
        'false' => 'none',
        'no' => 'none',
        '0' => 'none',
        '-1' => 'none',
    ];
    return $aliases[$type] ?? $type;
}

function isConfiguredWallboxTypeConfig($type) {
    $type = normalizeWallboxTypeConfig($type);
    return $type !== '' && $type !== 'none';
}

function hasWallbox1Config($cfg) {
    if (!is_array($cfg)) return false;

    // Ein vorhandener Typ-Key ist die aktuelle, ausdrückliche Nutzerwahl.
    // Restaurierte Legacy-IP-/Topic-Werte dürfen "none" nicht überstimmen.
    if (array_key_exists('wb_native_type', $cfg)) {
        return isConfiguredWallboxTypeConfig($cfg['wb_native_type']);
    }

    if (cfgHasAddress($cfg['wb_topic'] ?? '')
        || cfgHasAddress($cfg['wb_ip'] ?? '')
        || cfgHasAddress($cfg['shelly_wb_ip'] ?? '')
        || cfgHasAddress($cfg['wb1_topic'] ?? '')
        || cfgHasAddress($cfg['wb1_topic_prefix'] ?? '')) {
        return true;
    }

    if (cfgHasAddress($cfg['wb_native_ip'] ?? '')) {
        return true;
    }

    if (array_key_exists('wallbox', $cfg)) {
        $legacy = strtolower(trim((string)$cfg['wallbox']));
        if (in_array($legacy, ['-1', 'false', 'no', 'off', 'none', 'disabled'], true)) return false;
        if (in_array($legacy, ['1', 'true', 'yes', 'on'], true)) return true;
        if (is_numeric($legacy)) return (int)$legacy >= 0;
    }

    if (cfgBool($cfg['wb_native_enable'] ?? null, false)) return true;

    // Ohne positiven Capability-/Konfigurationsbeleg gibt es keine Wallbox-Kachel.
    return false;
}

/**
 * Auswahl für Wallbox 1, solange kein Typ gespeichert ist: neue Anlagen beginnen ohne Wallbox. Läuft die Regelung schon
 * oder liegt ein Altbestand vor, bleibt die automatische E3/DC-Erkennung, damit Speichern keine Wallbox abschaltet.
 */
function e3dcWallbox1UnsetTypeDefault($cfg) {
    if (!is_array($cfg)) return 'none';
    unset($cfg['wb_native_type']);
    return (cfgBool($cfg['wb_native_enable'] ?? null, false) || hasWallbox1Config($cfg)) ? 'e3dc_auto' : 'none';
}

/** Lesender Einzelbeleg entsprechend dem veröffentlichten Wallbox-Messvertrag. */
function e3dcWallboxMeasurementNumber($value) {
    return (is_int($value) || is_float($value)) && is_finite((float)$value) ? (float)$value : null;
}

function e3dcWallboxMeasurementNative($type) {
    if (!is_string($type)) return false;
    return in_array(str_replace(['-', ' '], '_', strtolower(trim((string)$type))), [
        'native', 'e3dc', 'e3dc_easy', 'e3dc_easy_connect', 'e3dc_legacy',
        'e3dc_efy', 'e3dc_auto', 'e3dc_multi', 'e3dc_multi_connect', 'e3dc_multi_connect_ii'
    ], true);
}

// Nur aus der bereits gebundenen und entwerteten Projektion lesen.
function liveWallboxApparentKva($record) {
    $va = $record['values']['apparent_power_va'] ?? null;
    return $va === null ? null : round($va / 1000.0, 2);
}

function liveWallboxPowerFactor($record) {
    $factor = $record['values']['power_factor'] ?? null;
    return $factor === null ? null : round($factor, 2);
}

function e3dcReadWallboxMeasurement($detail, $now, $binding = []) {
    $detail = is_array($detail) ? $detail : [];
    $binding = is_array($binding) ? $binding : [];
    $legacy = !array_key_exists('measurement', $detail);
    $record = $detail[$legacy ? 'observation' : 'measurement'] ?? [];
    $record = is_array($record) ? $record : [];
    $keys = ['id', 'identity', 'type', 'role'];
    if ($legacy) {
        $oldType = $detail['type'] ?? $detail['wb_type'] ?? $detail['driver_variant'] ?? null;
        $output = is_array($detail['physical_output_contract'] ?? null) ? $detail['physical_output_contract'] : [];
        $native = ($binding['role'] ?? null) === 'native_separate';
        $index = $detail['rscp_wb_index'] ?? null;
        $bound = is_string($binding['identity'] ?? null) && $binding['identity'] !== '' && ($detail['id'] ?? null) === ($binding['id'] ?? null)
            && (($native && (e3dcWallboxMeasurementNative($oldType) || in_array($oldType, ['e3dc_native', 'e3dc_rscp'], true))
                && is_int($index) && $binding['identity'] === 'e3dc:wb:' . $index
                && ($record['source'] ?? null) === 'rscp_same_response')
                || (!$native && ($output['valid'] ?? null) === true
                    && ($output['identity'] ?? null) === $binding['identity']
                    && ($record['source'] ?? null) === 'openwb_simpleapi'));
        $sourceValid = $bound && ($record['schema_version'] ?? null) === 'wallbox_observation_v1';
        $record = array_replace($record, $binding, ['time_basis' => 'receive_time', 'freshness' => 'held']);
    } else {
        $type = $record['type'] ?? null;
        $sourceValid = ($record['schema_version'] ?? null) === 'wallbox_measurement_v1'
            && in_array($record['role'] ?? null, ['native_separate', 'external_in_home', 'measure_only'], true)
            && (e3dcWallboxMeasurementNative($type) || in_array($type, ['e3dc_native', 'openwb', 'openwb_pro', 'goe'], true))
            && is_string($record['identity'] ?? null) && $record['identity'] !== ''
            && is_int($record['id'] ?? null)
            && (!isset($detail['id']) || $detail['id'] === $record['id']);
        if ($binding) {
            foreach ($keys as $key) {
                if (($record[$key] ?? null) !== ($binding[$key] ?? null)) $sourceValid = false;
            }
        }
    }
    $sample = e3dcWallboxMeasurementNumber($record['sample_ts'] ?? null);
    $sample = $sample !== null && $sample > 0 ? $sample : null;
    $deadline = $sample !== null ? $sample + 10.0 : null;
    $published = e3dcWallboxMeasurementNumber($record['valid_until_ts'] ?? null);
    if ($published !== null && $deadline !== null) {
        $deadline = min($deadline, $published);
    } elseif (!$legacy) {
        $deadline = null;
    }

    $limits = ['power_w' => 27456.0, 'apparent_power_va' => 27456.0, 'power_factor' => 1.0];
    foreach ([1, 2, 3] as $phase) $limits['phase_power_l' . $phase . '_w'] = 9152.0;
    foreach ([1, 2, 3] as $phase) $limits['phase_current_l' . $phase . '_a'] = 35.2;
    $values = [];
    foreach ($limits as $key => $limit) {
        $raw = e3dcWallboxMeasurementNumber($record['values'][$key] ?? null);
        $values[$key] = $raw !== null && $raw >= 0 && $raw <= $limit ? $raw : null;
    }
    if ($legacy) $values['apparent_power_va'] = $values['power_factor'] = null;
    if ((is_string($record['type'] ?? null) && strpos($record['type'], 'e3dc_') === 0) || ($record['role'] ?? null) === 'native_separate') {
        $phases = [$values['phase_power_l1_w'], $values['phase_power_l2_w'], $values['phase_power_l3_w']];
        // Die veröffentlichte Summe prüfen, nie eine fehlende Leistung ersetzen.
        if (in_array(null, $phases, true) || $values['power_w'] === null || $values['power_w'] != array_sum($phases)) {
            $values['power_w'] = null;
        }
    }
    $now = e3dcWallboxMeasurementNumber($now);
    $ageValid = $sample !== null && $now !== null && $deadline !== null
        && $now - $sample >= -2.0 && $now - $sample <= 10.0 && $now <= $deadline;
    $sourceValid = $sourceValid && is_string($record['source'] ?? null) && $record['source'] !== ''
        && in_array($record['time_basis'] ?? null, ['receive_time', 'source_progress', 'mqtt_oldest_required'], true);
    $usable = $sourceValid && $ageValid && ($record[$legacy ? 'valid' : 'sample_valid'] ?? null) === true;
    $valid = $usable && ($record['valid'] ?? null) === true && $values['power_w'] !== null
        && in_array($record['freshness'] ?? null, ['fresh', 'held'], true);
    if (!$valid) $values['power_w'] = null;
    $reason = !$sourceValid && is_string($record['source'] ?? null) && $record['source'] !== '' ? 'measurement_identity_or_source_unproven'
        : ($sample !== null && !$ageValid ? 'measurement_expired_or_invalid_time'
            : ((string)($record['reason'] ?? '') ?: ($valid ? 'fresh' : 'measurement_missing')));
    if (!$usable) {
        $values = array_fill_keys(array_keys($limits), null);
    } elseif (!$valid && $reason === 'fresh') {
        $reason = 'measurement_power_missing';
    }
    $known = $fieldReasons = [];
    foreach ($values as $key => $value) {
        $known[$key] = $value !== null;
        $fieldReasons[$key] = $known[$key] ? 'known' : (!$usable ? $reason : 'channel_missing_or_invalid');
    }
    $out = ['schema_version' => 'wallbox_measurement_v1'];
    foreach ($keys as $key) $out[$key] = ($binding ?: $record)[$key] ?? null;
    return array_merge($out, [
        'values' => $values, 'known' => $known, 'field_reasons' => $fieldReasons,
        'sample_ts' => $sample, 'valid_until_ts' => $deadline, 'valid_for_s' => 10.0,
        'source' => $sourceValid ? $record['source'] : null,
        'time_basis' => $sourceValid ? $record['time_basis'] : null,
        'sample_valid' => $usable, 'valid' => $valid,
        'freshness' => $valid ? $record['freshness'] : 'unknown', 'reason' => $reason
    ]);
}

/** Bindung an einen konfigurierten Slot, einschließlich der engen Altformatmigration. */
function e3dcWallboxSlotMeasurement($detail, $now, $slot, $kind, $cfg = []) {
    $detail = is_array($detail) ? $detail : [];
    $record = is_array($detail['measurement'] ?? null) ? $detail['measurement'] : [];
    $actualType = $record['type'] ?? null;
    $kind = str_replace('-', '_', strtolower(trim((string)($kind ?: ($detail['type'] ?? $actualType ?? '')))));
    if (in_array($kind, ['go_e', 'go_e_charger'], true)) $kind = 'goe';
    if ($kind === 'openwbpro') $kind = 'openwb_pro';
    $native = e3dcWallboxMeasurementNative($kind) || $kind === 'e3dc_native';
    $role = $native ? 'native_separate' : 'external_in_home';
    $identity = $record['identity'] ?? null;
    $expectedType = $actualType ?: $kind;
    if ($native) {
        $family = strtolower(trim((string)($cfg['wb' . $slot . '_e3dc_device_family'] ?? '')));
        if (in_array($family, ['efy', 'easy_connect', 'multi_connect', 'multi_connect_ii'], true)) {
            $expectedType = 'e3dc_' . $family;
        } elseif (!e3dcWallboxMeasurementNative($actualType) && $actualType !== 'e3dc_native') {
            $expectedType = $kind;
        }
        $index = $detail['rscp_wb_index'] ?? null;
        foreach (['wb' . $slot . '_rscp_index', 'wb' . $slot . '_multi_index', $slot === 1 ? 'wb_native_rscp_index' : 'wb_native_rscp_index2'] as $key) {
            $value = $cfg[$key] ?? null;
            if ($value !== null && $value !== '' && (is_int($value) || is_float($value) || is_bool($value) || (is_string($value) && preg_match('/^\s*[+-]?\d+\s*$/D', $value)))) {
                $index = max(0, min(15, (int)$value));
                break;
            }
        }
        if (is_int($index) && $index >= 0) $identity = 'e3dc:wb:' . $index;
        elseif ($identity === null && is_int($slot) && $slot > 0) $identity = 'e3dc:wb:' . ($slot - 1);
    } elseif (in_array($kind, ['openwb_pro', 'goe', 'openwb'], true)) {
        $expectedType = $kind;
        $address = strtolower(trim((string)($cfg[$slot === 1 ? 'wb_native_ip' : 'wb_native_ip2'] ?? '')));
        if ($kind !== 'openwb') {
            if ($address !== '') $identity = 'sha256:' . hash('sha256', $kind . '|' . $address);
        } else {
            $output = $detail['physical_output_contract'] ?? null;
            if (!is_array($output)) $output = $detail['physical_output_identity'] ?? null;
            if (is_array($output) && ($output['valid'] ?? null) === true) {
                $identity = $output['identity'] ?? null;
                $controller = $output['controller_identity'] ?? null;
                if ($address !== '' && $controller && $controller !== 'sha256:' . hash('sha256', 'openwb-controller|' . $address)) {
                    $identity = null;
                }
                $cp = $cfg['wb' . $slot . '_openwb_cp_id'] ?? null;
                if (!in_array($cp, [null, '', 'auto', 0, '0'], true)) {
                    $outputCp = $output['cp_id'] ?? 0;
                    $integer = static function($value) {
                        if (is_bool($value) || is_int($value) || (is_float($value) && is_finite($value))
                            || (is_string($value) && preg_match('/^\s*[+-]?\d+\s*$/D', $value))) return (int)$value;
                        return null;
                    };
                    if ($integer($cp) === null || $integer($outputCp) === null || $integer($cp) !== $integer($outputCp)) $identity = null;
                }
            }
        }
    } else {
        $identity = null;
        $role = 'unknown';
    }
    return e3dcReadWallboxMeasurement($detail, $now, [
        'id' => $slot, 'identity' => $identity, 'type' => $expectedType, 'role' => $role
    ]);
}

/** Genau ein Beleg pro konfiguriertem Slot, keine Wahl nach Höhe oder Dateizeit. */
function e3dcWallboxSlotMeasurements($details, $cfg, $configured, $now) {
    $result = [];
    foreach ([1 => 'wb_native_type', 2 => 'wb_native_type2'] as $slot => $key) {
        if (empty($configured[$slot])) continue;
        $matches = array_values(array_filter(is_array($details) ? $details : [], static function($detail) use ($slot) {
            return is_array($detail) && ($detail['id'] ?? null) === $slot;
        }));
        $record = e3dcWallboxSlotMeasurement(count($matches) === 1 ? $matches[0] : [], $now, $slot, $cfg[$key] ?? null, $cfg);
        if (count($matches) > 1) {
            $record['reason'] = 'measurement_ambiguous_slot';
            $record['field_reasons'] = array_fill_keys(array_keys($record['values']), $record['reason']);
        }
        $result[$slot] = $record;
    }
    return $result;
}

/** Vollständige Messsumme; identische Belege desselben Punkts zählen einmal. */
function e3dcMeasuredWallboxTotal($records) {
    if (!$records) return null;
    $seen = [];
    foreach ($records as $record) {
        if (($record['valid'] ?? null) !== true) return null;
        $key = $record['identity'];
        $sample = [$record['sample_ts'], $record['values'], $record['role']];
        if (isset($seen[$key]) && $seen[$key] !== $sample) return null;
        $seen[$key] = $sample;
    }
    return array_sum(array_map(static function($sample) { return $sample[1]['power_w']; }, $seen));
}

/**
 * Die drei Leistungsdomänen aus bereits gebundenen Messbelegen.
 * Haus und EMS kommen aus ihrer eigenen Messung, nicht aus den Einzelbelegen.
 * Reine Messwallboxen bleiben außerhalb der verwalteten Domänen.
 */
function e3dcWallboxMeasurementDomains($records, $home, $ems) {
    $records = array_filter($records, static function($record) {
        return ($record['role'] ?? null) !== 'measure_only';
    });
    $embedded = [];
    $classificationComplete = true;
    $roles = [];
    foreach ($records as $record) {
        $role = $record['role'] ?? null;
        $identity = $record['identity'] ?? null;
        if (!in_array($role, ['external_in_home', 'native_separate'], true)) {
            $classificationComplete = false;
        }
        if ($identity !== null) {
            if (isset($roles[$identity]) && $roles[$identity] !== $role) $classificationComplete = false;
            $roles[$identity] = $role;
        }
        if ($role === 'external_in_home') $embedded[] = $record;
    }
    $managed = e3dcMeasuredWallboxTotal($records);
    $external = $classificationComplete ? ($embedded ? e3dcMeasuredWallboxTotal($embedded) : 0.0) : null;
    $home = e3dcWallboxMeasurementNumber($home);
    $ems = e3dcWallboxMeasurementNumber($ems);
    if ($ems !== null && $ems < 0) $ems = null;
    $net = $home !== null && $external !== null ? $home - $external : null;
    return [
        'wallbox_managed_w' => $managed,
        'wallbox_managed_valid' => $managed !== null,
        'wallbox_managed_reason' => $managed !== null ? 'known' : 'measurement_missing_or_ambiguous',
        'wallbox_ems_w' => $ems,
        'wallbox_external_w' => $external,
        'wallbox_external_valid' => $external !== null,
        'wallbox_external_reason' => $external !== null ? 'known' : 'measurement_missing_or_ambiguous',
        'wallbox_installation_w' => $ems !== null && $external !== null ? $ems + $external : null,
        'wallbox_installation_valid' => $ems !== null && $external !== null,
        'wallbox_installation_reason' => $ems === null ? 'ems_measurement_missing' : ($external === null ? 'external_wallbox_measurement_missing' : 'known'),
        'house_base_w' => $net,
        'house_base_valid' => $net !== null,
        'house_base_reason' => $home === null ? 'home_measurement_missing' : ($external === null ? 'external_wallbox_measurement_missing' : 'known'),
        'house_display_w' => $net ?? $home,
        'house_includes_unknown_wallbox' => $external === null
    ];
}

/** Anzeigenplatzhalter, keine Steuerkonfiguration. */
function e3dcWallboxMqttMeasureConfigured($cfg, $slot) {
    $second = (int)$slot === 2;
    $prefix = $second ? 'wb2' : 'wb';
    $key = $second ? 'wb_native_type2' : 'wb_native_type';
    return is_array($cfg) && array_key_exists($key, $cfg)
        && normalizeWallboxTypeConfig($cfg[$key]) === 'none'
        && cfgHasAddress($cfg[$prefix . '_ip'] ?? '')
        && trim((string)($cfg[$prefix . '_topic'] ?? '')) !== '';
}

/** Direkte MQTT-Messung ohne Wallbox-Steuerung; dieselbe Frischegrenze wie der Messpfad. */
function e3dcWallboxMqttMeasureOnly($cfg, $extData, $slot, $now) {
    $second = (int)$slot === 2;
    if (!e3dcWallboxMqttMeasureConfigured($cfg, $slot)) return false;
    if (!is_array($extData) || !e3dcPayloadContextValid($extData)) return false;
    $sample = $extData[$second ? 'wb2' : 'wb1'] ?? ($second ? null : $extData);
    if (!is_array($sample) || !e3dcPayloadContextValid($sample)
        || !isset($sample['ts']) || !is_numeric($sample['ts'])
        || !is_finite((float)$sample['ts'])
        || !($now - $sample['ts'] >= 0 && $now - $sample['ts'] < 120)) return false;
    $power = $sample['measure_power_raw'] ?? ($sample['power'] ?? null);
    return is_numeric($power) && is_finite((float)$power) && (float)$power >= 0;
}

/** Nur die Darstellung liest die eigenen Messfelder; Lernzeilen bleiben unverändert. */
function e3dcWallboxMeasureHistoryDisplay($row) {
    if (e3dcMarkedWallboxHistory($row)) {
        $measureOnly = false;
        $complete = true;
        $deduction = 0.0;
        foreach (['wb', 'wb2'] as $prefix) {
            if (empty($row[$prefix . '_measure_only_configured']) && empty($row[$prefix . '_measure_only'])) continue;
            $measureOnly = true;
            $value = e3dcWallboxMeasurementNumber($row[$prefix . '_measure_only_w'] ?? null);
            if (empty($row[$prefix . '_measure_only']) || $value === null || $value < 0) $value = null;
            $row[$prefix] = $value;
            $row[$prefix . '_power_valid'] = $value !== null;
            $row[$prefix . '_role'] = 'measure_only';
            $row[$prefix . '_source'] = 'external_mqtt_measure_only';
            $complete = $complete && $value !== null;
            if ($value !== null) $deduction += $value;
            unset($row[$prefix . '_measure_only'], $row[$prefix . '_measure_only_w'], $row[$prefix . '_measure_only_configured']);
        }
        if ($measureOnly) {
            if ($complete && isset($row['home_base_w'])) {
                $row['home_base_w'] -= $deduction;
                $row['home'] = $row['home_base_w'];
            } else {
                $row['home_base_w'] = null;
                $row['house_includes_unknown_wallbox'] = true;
            }
        }
        return $row;
    }
    foreach (['wb', 'wb2'] as $prefix) {
        $configured = ($row[$prefix . '_measure_only_configured'] ?? false) === true;
        $valid = ($row[$prefix . '_measure_only'] ?? false) === true;
        if (!$configured && !$valid) continue;
        $power = $row[$prefix . '_measure_only_w'] ?? null;
        unset($row[$prefix . '_measure_only'], $row[$prefix . '_measure_only_w'],
            $row[$prefix . '_measure_only_configured']);
        if (!$valid || !is_numeric($power) || !is_finite((float)$power) || (float)$power < 0) {
            $row[$prefix] = null;
            // Unbekannte Messanteile verbleiben vollständig im Hausverbrauch.
            continue;
        }
        $row[$prefix] = (float)$power;
        $row[$prefix === 'wb' ? 'is_external_wb' : 'is_external_wb2'] = true;
        $row[$prefix . '_source'] = 'external_mqtt_measure_only';
        $row['home'] = max(0, (float)($row['home'] ?? $row['home_raw'] ?? 0) - (float)$power);
        unset($row[$prefix . '_measure_only'], $row[$prefix . '_measure_only_w']);
    }
    return $row;
}

function e3dcWallboxMeasureStatsDisplay($result) {
    if (is_array($result['measure_only_display'] ?? null)) {
        $result = array_replace($result, $result['measure_only_display']);
        unset($result['measure_only_display']);
    }
    return $result;
}

function hasWallbox2ExplicitConfig($cfg) {
    if (!is_array($cfg)) return false;

    // Nur ein nichtleerer aktueller Typ ist eine ausdrückliche WB2-Wahl.
    // Fehlend/leer bleibt Legacy-ambig; alte Adress-/Topicreste allein sind
    // weder Präsenz- noch Steuerbeleg.
    if (array_key_exists('wb_native_type2', $cfg)) {
        return isConfiguredWallboxTypeConfig($cfg['wb_native_type2']);
    }
    return false;
}

/**
 * Normalisiert ausschließlich den kleinen lokalen Matter-Pairingvertrag.
 * Defekte oder nicht skalare Felder werden nie in die Seite übernommen.
 */
function e3dcNormalizeMatterPairingPayload($raw) {
    $fallback = [
        'isCommissioned' => false,
        'manual' => '',
        'diagnostic' => 'PAIRING_STATUS_UNAVAILABLE',
    ];
    if (!is_string($raw) || strlen($raw) > 16384) {
        return $fallback;
    }
    $decoded = @json_decode($raw);
    if (!is_object($decoded) || json_last_error() !== JSON_ERROR_NONE) {
        $fallback['diagnostic'] = 'PAIRING_STATUS_INVALID_JSON';
        return $fallback;
    }

    $commissioned = false;
    if (property_exists($decoded, 'isCommissioned')) {
        if (!is_bool($decoded->isCommissioned)) {
            $fallback['diagnostic'] = 'PAIRING_STATUS_INVALID_COMMISSIONED';
            return $fallback;
        }
        $commissioned = $decoded->isCommissioned;
    }

    $manual = '';
    if (property_exists($decoded, 'manual') && $decoded->manual !== null) {
        if (is_string($decoded->manual) || is_int($decoded->manual)) {
            $manual = trim((string)$decoded->manual);
        } else {
            $fallback['diagnostic'] = 'PAIRING_STATUS_INVALID_MANUAL';
            return $fallback;
        }
        if (
            strlen($manual) > 128
            || preg_match('//u', $manual) !== 1
            || preg_match('/[\x00-\x1F\x7F]/u', $manual) === 1
        ) {
            $fallback['diagnostic'] = 'PAIRING_STATUS_INVALID_MANUAL';
            return $fallback;
        }
    }

    return [
        'isCommissioned' => $commissioned,
        'manual' => $manual,
        'diagnostic' => '',
    ];
}

function isWallbox2ExplicitlyDisabledConfig($cfg) {
    if (!is_array($cfg) || !array_key_exists('wb_native_type2', $cfg)) {
        return false;
    }
    return normalizeWallboxTypeConfig($cfg['wb_native_type2']) === 'none';
}

/**
 * Prüft den frischen, direkt gebundenen WB2-Runtimevertrag.
 *
 * Weder eine zweite Detail-ID noch eine Multi-/Slot-Zählung genügt. Beide
 * Ladepunkte müssen aktuell gültigen Status, verschiedene positive CP-IDs und
 * verschiedene, freigegebene physische Ausgänge desselben Discovery-Vertrags
 * belegen. Zusätzliche Felder bleiben für zukünftige Schemas zulässig.
 */
function e3dcWallbox2RuntimeEvidence($payload, $nowTs = null, $maxAgeS = 60.0) {
    if (!is_array($payload)) return false;
    $now = is_numeric($nowTs) ? (float)$nowTs : (float)time();
    $maxAge = max(1.0, (float)$maxAgeS);
    $freshTs = static function($value) use ($now, $maxAge) {
        if (!is_numeric($value)) return false;
        $ts = (float)$value;
        return is_finite($ts) && $ts > 0.0
            && ($now - $ts) >= -5.0
            && ($now - $ts) <= $maxAge;
    };
    if (!$freshTs($payload['ts'] ?? null)) return false;
    if (!isset($payload['wb_details']) || !is_array($payload['wb_details'])) {
        return false;
    }

    $details = [];
    foreach ($payload['wb_details'] as $detail) {
        if (!is_array($detail)) continue;
        $id = (int)($detail['id'] ?? 0);
        if (($id === 1 || $id === 2) && !isset($details[$id])) {
            $details[$id] = $detail;
        }
    }
    if (!isset($details[1], $details[2])) return false;

    $cpIds = [];
    $outputIdentities = [];
    $controllerIdentities = [];
    $endpointKinds = [];
    foreach ([1, 2] as $id) {
        $detail = $details[$id];
        if (($detail['driver_status_valid'] ?? null) !== true
            || ($detail['driver_status_stale'] ?? null) !== false
            || ($detail['driver_status_degraded'] ?? null) !== false
            || !$freshTs($detail['driver_status_last_ok_ts'] ?? null)) {
            return false;
        }
        $cpId = is_numeric($detail['cp_id'] ?? null)
            ? (int)$detail['cp_id']
            : 0;
        if ($cpId <= 0) return false;
        $cpIds[$id] = $cpId;

        $output = $detail['physical_output_contract'] ?? null;
        if (!is_array($output)
            || ($output['valid'] ?? null) !== true
            || ($output['output_allowed'] ?? null) !== true
            || ($output['observe_only'] ?? null) !== false
            || ($detail['physical_output_blocked'] ?? null) !== false) {
            return false;
        }
        $identity = trim((string)($output['identity'] ?? ''));
        $controller = trim((string)($output['controller_identity'] ?? ''));
        $outputCp = is_numeric($output['cp_id'] ?? null)
            ? (int)$output['cp_id']
            : 0;
        if ($identity === '' || $controller === '' || $outputCp !== $cpId) {
            return false;
        }
        $outputIdentities[$id] = $identity;
        $controllerIdentities[$id] = $controller;
        $endpointKinds[$id] = trim((string)($output['endpoint_kind'] ?? ''));
    }
    if ($cpIds[1] === $cpIds[2]
        || $outputIdentities[1] === $outputIdentities[2]
        || $controllerIdentities[1] !== $controllerIdentities[2]
        || $endpointKinds[1] === ''
        || $endpointKinds[1] !== $endpointKinds[2]) {
        return false;
    }

    $discovery = $details[2]['chargepoint_discovery_contract'] ?? null;
    if (!is_array($discovery)
        || ($discovery['valid'] ?? null) !== true
        || ($discovery['status_confirmed'] ?? null) !== true
        || !is_numeric($discovery['detected_at'] ?? null)
        || (float)$discovery['detected_at'] <= 0.0
        || (float)$discovery['detected_at'] > $now + 5.0
        || !is_numeric($discovery['status_confirmed_ts'] ?? null)
        || (float)$discovery['status_confirmed_ts'] < (float)$discovery['detected_at']
        || (int)($discovery['cp_id'] ?? 0) !== $cpIds[2]
        || (int)($discovery['peer_cp_id'] ?? 0) !== $cpIds[1]
        || trim((string)($discovery['controller_identity'] ?? '')) !== $controllerIdentities[2]
        || trim((string)($discovery['source'] ?? '')) !== 'manager_simpleapi_direct'
        || trim((string)($details[2]['chargepoint_detection_source'] ?? '')) === '') {
        return false;
    }
    return true;
}

/**
 * Reduziert den nativen Wallbox-Budgetvertrag auf UI-sichere Felder.
 *
 * `null` bedeutet: altes Payload ohne diesen optionalen Vertrag. Ein
 * vorhandener, aber unvollständiger Vertrag bleibt dagegen ausdrücklich
 * `valid=false`, damit eine Übergangs-Null nicht als Regelwert erscheint.
 */
function e3dcNormalizeWallboxBudgetDisplayContract($raw) {
    $invalid = [
        'schema_version' => 'wallbox_budget_display_v1',
        'valid' => false,
        'revision' => '',
        'cycle_token' => '',
        'source_revision' => '',
        'source_bound' => false,
        'public_mode' => null,
        'effective_budget_w' => null,
        'gross_group_budget_w' => null,
        'reason' => 'unbound_transition',
        'zero_semantics' => 'unbound_transition',
    ];
    if ($raw === null) {
        return null;
    }
    if (!is_array($raw)
        || ($raw['schema_version'] ?? null) !== 'wallbox_budget_display_v1') {
        return $invalid;
    }
    if (($raw['valid'] ?? null) !== true) {
        return $invalid;
    }

    $revision = is_string($raw['revision'] ?? null)
        ? trim($raw['revision'])
        : '';
    $cycleToken = is_string($raw['cycle_token'] ?? null)
        ? trim($raw['cycle_token'])
        : '';
    $sourceRevision = is_string($raw['source_revision'] ?? null)
        ? trim($raw['source_revision'])
        : '';
    $publicModeRaw = $raw['public_mode'] ?? null;
    $effectiveRaw = $raw['effective_budget_w'] ?? null;
    $grossRaw = $raw['gross_group_budget_w'] ?? null;
    $zeroSemantics = is_string($raw['zero_semantics'] ?? null)
        ? trim($raw['zero_semantics'])
        : '';
    $reasonRaw = is_string($raw['reason'] ?? null)
        ? trim($raw['reason'])
        : '';

    $publicMode = is_numeric($publicModeRaw) ? (int)$publicModeRaw : -1;
    $effective = is_numeric($effectiveRaw) ? (float)$effectiveRaw : NAN;
    $gross = is_numeric($grossRaw) ? (float)$grossRaw : NAN;
    $valid = preg_match('/^sha256:[0-9a-f]{64}$/D', $revision) === 1
        && preg_match('/^[A-Za-z0-9:._-]{1,128}$/D', $cycleToken) === 1
        && ($sourceRevision === ''
            || preg_match('/^sha256:[0-9a-f]{64}$/D', $sourceRevision) === 1)
        && in_array($publicMode, [0, 2, 3, 4, 5, 12], true)
        && is_finite($effective) && $effective >= 0.0
        && is_finite($gross) && $gross >= 0.0
        && in_array($zeroSemantics, ['safety_or_control', 'positive_budget'], true)
        && preg_match('/^[a-z0-9_]{1,64}$/D', $reasonRaw) === 1;
    if (!$valid) {
        return $invalid;
    }

    return [
        'schema_version' => 'wallbox_budget_display_v1',
        'valid' => true,
        'revision' => $revision,
        'cycle_token' => $cycleToken,
        'source_revision' => $sourceRevision,
        'source_bound' => $sourceRevision !== '',
        'public_mode' => $publicMode,
        'effective_budget_w' => $effective,
        'gross_group_budget_w' => $gross,
        'reason' => $reasonRaw,
        'zero_semantics' => $zeroSemantics,
    ];
}

function hasWallbox2Config($cfg) {
    if (!is_array($cfg)) return false;

    // Eine ausdrückliche Abschaltung darf durch Live-/Cachewerte niemals
    // wieder aufgehoben werden.
    if (isWallbox2ExplicitlyDisabledConfig($cfg)) return false;
    if (hasWallbox2ExplicitConfig($cfg)) return true;

    // Fehlend/leer bleibt kompatibel, wird aber nur durch den direkten,
    // frischen CP-/Ausgangsvertrag zur tatsächlichen WB2.
    $runtimePath = '/var/www/html/ramdisk/wallbox_native.json';
    if (is_file($runtimePath)) {
        $raw = @file_get_contents($runtimePath);
        if ($raw) {
            $nw = @json_decode($raw, true);
            if (e3dcWallbox2RuntimeEvidence($nw)) return true;
        }
    }

    return false;
}

function hasAnyWallboxConfig($cfg) {
    return hasWallbox1Config($cfg) || hasWallbox2Config($cfg);
}

function hasNativeWallboxStatusConfig($cfg) {
    if (!is_array($cfg)) return false;
    return cfgBool($cfg['wb_native_enable'] ?? null, false) && hasAnyWallboxConfig($cfg);
}

/**
 * Entfernt Live-/Cachewerte für ausdrücklich nicht konfigurierte Wallboxen.
 * Das Konfigurationsflag ist der Vertrag; alte Ramdisk-, Session- oder
 * Zählerwerte dürfen einen deaktivierten Slot nicht wieder sichtbar machen.
 */
function e3dcApplyWallboxPresenceProjection(&$data, $wb1Configured, $wb2Configured, $wb2ExplicitlyDisabled = false) {
    if (!is_array($data)) $data = [];
    $wb1Configured = (bool)$wb1Configured;
    $wb2Configured = (bool)$wb2Configured;
    $wb2ExplicitlyDisabled = (bool)$wb2ExplicitlyDisabled;

    if ($wb2ExplicitlyDisabled) {
        $wb2Configured = false;
    }

    if (!$wb2Configured
        && isset($data['wb_multi_contract']['slots'])
        && is_array($data['wb_multi_contract']['slots'])) {
        $data['wb_multi_contract']['slots'] = array_filter(
            $data['wb_multi_contract']['slots'],
            static function($slot, $key) {
                $slotId = is_array($slot) ? (int)($slot['id'] ?? 0) : 0;
                return $slotId !== 2 && (int)$key !== 2;
            },
            ARRAY_FILTER_USE_BOTH
        );
        foreach (['mode', 'priority_target_id'] as $key) {
            if (array_key_exists($key, $data['wb_multi_contract'])) {
                $data['wb_multi_contract'][$key] = 0;
            }
        }
        foreach (['priority_target_connected', 'priority_target_active', 'priority_target_running'] as $key) {
            if (array_key_exists($key, $data['wb_multi_contract'])) {
                $data['wb_multi_contract'][$key] = false;
            }
        }
    }

    if (!$wb2Configured) {
        if (preg_match('/^\s*Multi\s*\(\s*\d+\s*WB\s*\)\s*$/i', (string)($data['wb_type'] ?? ''))) {
            $data['wb_type'] = 'Multi (1 WB)';
        }
        foreach (['wb_priority_mode', 'wb_native_distribution_mode', 'wb_distribution_mode'] as $key) {
            if (array_key_exists($key, $data)) $data[$key] = 0;
        }
        if (array_key_exists('wb_priority_label', $data)) $data['wb_priority_label'] = '';
    }

    if (isset($data['wb_details']) && is_array($data['wb_details'])) {
        $data['wb_details'] = array_values(array_filter(
            $data['wb_details'],
            static function($detail) use ($wb1Configured, $wb2Configured) {
                if (!is_array($detail)) return false;
                $id = (int)($detail['id'] ?? 0);
                if ($id === 1) return $wb1Configured;
                if ($id === 2) return $wb2Configured;
                return true;
            }
        ));
    }

    if (!$wb1Configured) {
        $wb1Keys = [
            'wb', 'wb_p1', 'wb_p2', 'wb_p3', 'wb_kva', 'wb_power_factor',
            'wb_set_amp', 'wb_cap_amp', 'wb_status_amp',
            'wb_offered_current_raw', 'wb_current_step_amp',
            'wb_fractional_current_supported', 'wb_plug', 'wb_locked',
            'wb_charging', 'wb_status_valid', 'wb_status_source',
            'wb_status_reason', 'wb_runtime_manual_pause', 'wb_state_text',
            'wb_state_reason', 'wb_source', 'wb_home_relation',
            'wb_home_correction_source', 'wb_suppressed_power_w',
            'wb_session_kwh', 'wb_daily_kwh', 'wb_daily_raw_kwh',
            'wb_daily_base_kwh', 'wb_display_held', 'wb_chargemode',
            'wb_chargepoint_name', 'wb_fault_text', 'wb_phases',
            'wb_phases_actual', 'wb_phases_target', 'wb_can_switch_phases',
            'wb_phase_switch_capability', 'wb_phase_switch_source',
            'wb_api_surface', 'wb_control_status', 'wb_control_label',
            'wb_control_detail', 'wb_control_level', 'wb_last_command_ok',
            'wb_last_command_amp', 'wb_last_heartbeat_ok',
            'wb_configured_role', 'wb_detected_role', 'wb_effective_role',
            'wb_role_mismatch', 'wb_command_failure_count',
            'wb_command_failure_limit', 'wb_command_blocked', 'wb_evse_a',
            'wb_cp_id', 'wb_native_ip', 'wb_soc', 'wb_soc_source',
            'wb_soc_source_ts', 'wb_soc_rule_confirmed', 'wb_range',
            'wb_charged_range', 'wb_charge_profile_name',
            'wb_charge_profile_source', 'wb_car_name', 'wb_car_id',
            'wb_vehicle_id', 'wb_rfid_tag', 'wb_rfid_timestamp',
            'wb_live_car_name', 'wb_live_car_id', 'wb_live_vehicle_id',
            'wb_live_rfid_tag', 'wb_vehicle_identity_current',
            'wb_stable_vehicle_identity_current', 'wb_display_car_name',
            'wb_display_car_source', 'wb_pro_serial', 'wb_pro_temp_c',
            'python_wb1_total_kwh', 'python_wb1_session_kwh',
            'e_wb', 'e_wb_source', 'e_wb_source_priority',
        ];
        foreach ($wb1Keys as $key) unset($data[$key]);
        $data['wb'] = 0.0;
        $data['wb_configured'] = false;
        $data['is_external_wb'] = false;
        $data['connected'] = false;
        $data['charging_active'] = false;
        $data['detected_phases'] = 0;
    }

    if (!$wb2Configured) {
        foreach (array_keys($data) as $key) {
            if (
                $key === 'wb2'
                || (
                    strpos($key, 'wb2_') === 0
                    && !in_array($key, ['wb2_configured', 'wb2_native_type', 'wb2_manual_pause'], true)
                )
                || strpos($key, 'python_wb2_') === 0
                || $key === 'e_wb2'
                || strpos($key, 'e_wb2_') === 0
            ) {
                unset($data[$key]);
            }
        }
        $data['wb2'] = 0.0;
        $data['wb2_configured'] = false;
        $data['is_external_wb2'] = false;
    }

    $activeWallboxId = (int)($data['active_wb_id'] ?? 0);
    if (
        ($activeWallboxId === 1 && !$wb1Configured)
        || ($activeWallboxId === 2 && !$wb2Configured)
    ) {
        unset($data['active_wb_id'], $data['active_wb_phases']);
    }
}

function getHeatpumpTypeConfig($cfg) {
    if (!is_array($cfg)) return -1;
    if (array_key_exists('wp_type', $cfg) && trim((string)$cfg['wp_type']) !== '') {
        return (int)$cfg['wp_type'];
    }
    return cfgBool($cfg['luxtronik'] ?? null, false) ? 0 : -1;
}

function isHeatpumpEnabledConfig($cfg) {
    if (!is_array($cfg)) return false;
    $wpType = getHeatpumpTypeConfig($cfg);
    if ($wpType < 0 || $wpType === 2) return false;

    if ($wpType === 0) {
        return cfgBool($cfg['luxtronik'] ?? null, false)
            || (!array_key_exists('luxtronik', $cfg) && cfgHasAddress($cfg['luxtronik_ip'] ?? ''));
    }
    if ($wpType === 1) {
        return cfgBool($cfg['luxtronik'] ?? null, false)
            || (!array_key_exists('luxtronik', $cfg) && cfgHasAddress($cfg['idm_ip'] ?? ''));
    }
    if ($wpType === 3) {
        return cfgHasAddress($cfg['shelly_3em_ip'] ?? '') || cfgBool($cfg['luxtronik'] ?? null, false);
    }
    if ($wpType === 4) {
        return cfgBool($cfg['luxtronik'] ?? null, false)
            || (!array_key_exists('luxtronik', $cfg) && cfgHasAddress($cfg['stiebel_isg_ip'] ?? ''));
    }
    if ($wpType === 5) {
        return cfgBool($cfg['luxtronik'] ?? null, false)
            || (!array_key_exists('luxtronik', $cfg) && cfgHasAddress($cfg['dimplex_ip'] ?? ''));
    }
    if ($wpType === 7) return true; // MQTT-Anzeige auch vor der ersten Nachricht.
    if ($wpType === 8) return true; // OVUM-Anzeige auch vor der ersten Messung.
    if ($wpType === 6) {
        // E3DC-Leistungsmesser: keine Adresse nötig. Der Live-Dienst und der
        // Storage Manager lesen den PM allein anhand von wp_type=6.
        return true;
    }
    return false;
}

/**
 * Gleiche Gültigkeitsregel wie der Storage Manager für wp_type=6: nur ein
 * gültig markierter, ganzzahliger, nicht negativer PM-Wert; Vorzeichenhinweise sperren nicht.
 */
function e3dcHeatpumpPmPowerValid($live): bool {
    if (!is_array($live)) return false;
    return (($live['WP_Power_Valid'] ?? null) === true)
        && is_int($live['WP_Power'] ?? null)
        && (int)$live['WP_Power'] >= 0;
}

/**
 * Feste Lage der WP-Messung wie im Speicherregler. Altwert „auto“, leere
 * und unbekannte Werte gelten ohne Schreibmigration als im Hausverbrauch.
 */
function e3dcHeatpumpHomeIncludesWp($splitMode, $rawHomeW, $wpW): bool {
    // Dieselbe Alias-Tabelle und bisherige Skalarnormalisierung wie Python.
    $isDefault = !is_scalar($splitMode) || $splitMode === false || $splitMode === '' || $splitMode === 0 || is_float($splitMode);
    $mode = $isDefault ? 'include' : strtolower(trim((string)$splitMode));
    if (in_array($mode, ['0', 'false', 'no', 'off', 'separate', 'excluded', 'home_excludes_wp'], true)) return false;
    return true;
}

/**
 * Zählt die WP-Leistung zum E3DC-Hauswert und wird deshalb aus Hauswert und Verlauf
 * herausgerechnet? Beim E3DC-Leistungsmesser (wp_type=6) nur nach der Aufteilung
 * wp_home_includes_wp (Regel wie Storage Manager), bei allen anderen Typen wie bisher immer.
 */
function e3dcHeatpumpPowerCountsInHome(array $data, int $wpType): bool {
    return $wpType !== 6 || !empty($data['wp_home_includes_wp']);
}

/**
 * Anzeigevertrag der WP-Seite für wp_type=6 aus live_data_py.json.
 * Liefert nur Messwerte des Leistungsmessers; Temperaturen und Zustände
 * gibt es ohne Hersteller-Anbindung nicht.
 */
function e3dcHeatpumpPmPagePayload(string $liveFile, ?int $now = null, int $maxAgeS = 120): array {
    $now = $now ?? time();
    $result = [
        'success' => false,
        'error' => 'Keine Daten vom E3DC-Live-Dienst.',
        'data' => [],
        'status' => [],
        'source' => 'e3dc_pm',
        'age_s' => null,
        'valid' => false,
    ];
    if ($liveFile === '' || !is_file($liveFile) || !is_readable($liveFile)) {
        return $result;
    }
    $mtime = @filemtime($liveFile);
    $age = $mtime !== false ? max(0, $now - (int)$mtime) : null;
    $result['age_s'] = $age;
    $live = @json_decode((string)@file_get_contents($liveFile), true);
    if (!is_array($live)) {
        $result['error'] = 'Live-Daten nicht lesbar.';
        return $result;
    }
    $valid = e3dcHeatpumpPmPowerValid($live);
    $result['valid'] = $valid;
    $result['data'] = [
        'WP_Power' => $valid ? (int)$live['WP_Power'] : null,
        'WP_Power_Valid' => $valid,
        'WP_Power_Source' => (string)($live['WP_Power_Source'] ?? ''),
        'wp_p1' => is_numeric($live['wp_p1'] ?? null) ? (float)$live['wp_p1'] : null,
        'wp_p2' => is_numeric($live['wp_p2'] ?? null) ? (float)$live['wp_p2'] : null,
        'wp_p3' => is_numeric($live['wp_p3'] ?? null) ? (float)$live['wp_p3'] : null,
        'wp_pm_index' => is_numeric($live['wp_pm_index'] ?? null) ? (int)$live['wp_pm_index'] : null,
        'wp_producer_detected' => !empty($live['wp_producer_detected']),
    ];
    if ($age === null || $age > $maxAgeS) {
        $result['error'] = 'Live-Daten älter als ' . $maxAgeS . ' Sekunden.';
        return $result;
    }
    if (!$valid) {
        $result['error'] = !empty($live['wp_producer_detected'])
            ? 'Der Leistungsmesser meldet Einspeisung; der Wert gilt nicht als WP-Verbrauch.'
            : 'Der Leistungsmesser liefert keinen gültigen Wert.';
        return $result;
    }
    $result['success'] = true;
    $result['error'] = '';
    return $result;
}

/**
 * Wärmequelle aus wp_source_type, gleiche Zuordnung wie heat_source_policy()
 * im Storage Manager: sole, water, air, direct oder auto (unbekannt).
 */
function e3dcNormalizeHeatSourceType($raw): string {
    $value = strtolower(trim((string)$raw));
    $value = strtr($value, ['ä' => 'ae', 'ö' => 'oe', 'ü' => 'ue', 'ß' => 'ss', '-' => '_', '/' => '_', ' ' => '_']);
    $map = [
        'sole' => 'sole', 'brine' => 'sole', 'ground' => 'sole', 'earth' => 'sole', 'erdreich' => 'sole',
        'erdsonde' => 'sole', 'kollektor' => 'sole', 'geothermal' => 'sole',
        'water' => 'water', 'grundwasser' => 'water', 'groundwater' => 'water',
        'direct' => 'direct', 'direct_evaporation' => 'direct', 'direktverdampfung' => 'direct',
        'air' => 'air', 'luft' => 'air',
    ];
    return $map[$value] ?? 'auto';
}

function e3dcHeatSourceLabel(string $sourceType): string {
    return [
        'sole' => 'Sole',
        'water' => 'Grundwasser',
        'air' => 'Luft',
        'direct' => 'Direktverdampfung',
    ][$sourceType] ?? 'Wärmequelle';
}

/**
 * Wetterlage der aktuellen Stunde (WMO-Code) aus weather_alerts.json für die Anlagenbilder der
 * Wärmepumpen- und der Energiefluss-Vorschau. Ohne Beleg neutral („none“), nie eine erfundene Wetterlage.
 * valid_until: bis wann die Angabe gilt (Abrufzeit + 3 h bzw. Stunde des Wettercodes + 1 h).
 */
function e3dcSceneWeather(?array $alerts, int $now): array
{
    if (!is_array($alerts)) return ['wx' => 'none', 'why' => 'Keine Wetterdaten vorhanden', 'valid_until' => null];
    $fetched = is_string($alerts['fetched_at'] ?? null) ? strtotime((string)$alerts['fetched_at']) : false;
    if ($fetched === false || abs($now - $fetched) > 3 * 3600) {
        return ['wx' => 'none', 'why' => 'Wetterdaten älter als 3 Stunden', 'valid_until' => null];
    }
    $risk = is_array($alerts['risk'] ?? null) ? $alerts['risk'] : [];
    $code = $risk['weather_code'] ?? null;
    $tsRaw = $risk['ts'] ?? null;
    if (is_string($tsRaw)) $tsRaw = str_replace(',', '.', trim($tsRaw));
    $ts = (!is_bool($tsRaw) && $tsRaw !== null && $tsRaw !== '' && is_numeric($tsRaw) && is_finite((float)$tsRaw)) ? (float)$tsRaw : null;
    if (!is_int($code) && !(is_numeric($code) && (float)$code == (int)$code)) {
        return ['wx' => 'none', 'why' => 'Kein Wettercode für die aktuelle Stunde', 'valid_until' => null];
    }
    if ($ts === null || abs($now - $ts) > 3600) {
        return ['wx' => 'none', 'why' => 'Der gemeldete Wettercode gilt nicht für die aktuelle Stunde', 'valid_until' => null];
    }
    $code = (int)$code;
    if ($code <= 1) $wx = 'klar';
    elseif ($code === 2) $wx = 'leicht';
    elseif (in_array($code, [3, 45, 48], true)) $wx = 'bedeckt';
    elseif (($code >= 71 && $code <= 77) || $code === 85 || $code === 86) $wx = 'schnee';
    elseif (($code >= 51 && $code <= 67) || ($code >= 80 && $code <= 82) || $code >= 95) $wx = 'regen';
    else return ['wx' => 'none', 'why' => 'Unbekannter Wettercode ' . $code, 'valid_until' => null];
    return ['wx' => $wx, 'why' => 'Wettercode ' . $code . ' (Open-Meteo, aktuelle Stunde)',
        'valid_until' => (int)min($fetched + 3 * 3600, $ts + 3600)];
}

/**
 * Gemeinsamer Himmel der Anlagenbilder (Wärmepumpen- und Energiefluss-Vorschau): Farbpaletten nach
 * Sonnenhöhe, Sonnen- und Mondstand (Formeln nach SunCalc) und ein fester Zufall für Sterne und Wolken.
 * Liefert ein Skript, das window.E3DCSceneSky einmalig anlegt. Nur Anzeige.
 */
function e3dcSceneSkyScript(): string
{
    return <<<'E3DC_SKY'
<script>
window.E3DCSceneSky = window.E3DCSceneSky || (function () {
  'use strict';
  const NS = 'http://www.w3.org/2000/svg';
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const hex2rgb = (h) => { h = h.replace('#', ''); return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16)); };
  const rgb2hex = (a) => '#' + a.map(v => Math.round(clamp(v, 0, 255)).toString(16).padStart(2, '0')).join('');
  const mix = (a, b, t) => { const A = hex2rgb(a), B = hex2rgb(b); return rgb2hex(A.map((v, i) => v + (B[i] - v) * t)); };
  const ELEV = [-18, -12, -6, -2, 2, 8, 20, 45];
  function lerpKeys(vals, x) {
    if (x <= ELEV[0]) return vals[0];
    for (let i = 1; i < ELEV.length; i++) {
      if (x <= ELEV[i]) {
        const t = (x - ELEV[i - 1]) / (ELEV[i] - ELEV[i - 1]);
        return typeof vals[0] === 'number' ? vals[i - 1] + (vals[i] - vals[i - 1]) * t : mix(vals[i - 1], vals[i], t);
      }
    }
    return vals[vals.length - 1];
  }
  const PAL = {
    dark: {
      skyTop: ['#03060d', '#060b1a', '#141c44', '#262d66', '#39579a', '#3372b8', '#2c73bb', '#2a70b8'],
      skyMid: ['#060a17', '#0c1430', '#28295c', '#5f4677', '#8a7ba6', '#6aa0d2', '#5c98d1', '#5896d1'],
      skyBot: ['#0a1124', '#131c40', '#4a3b69', '#cf6f55', '#eaa672', '#b9dcf0', '#a6d3ef', '#a1d0ef'],
      hillFar: ['#0f181c', '#121d22', '#1b2830', '#2b3739', '#3d5746', '#477652', '#4b7d55', '#4b7d55'],
      hillNear: ['#0b1316', '#0e171b', '#152026', '#232f28', '#324d3a', '#3a6845', '#3d6e47', '#3d6e47'],
      grass: ['#0d1812', '#101e16', '#17271c', '#253628', '#34532e', '#427634', '#488539', '#488539'],
      wall: ['#2a2f38', '#2e333e', '#383d4a', '#565760', '#9a9ea6', '#bfc4cb', '#cacfd5', '#cacfd5'],
      roof: ['#1c1513', '#201816', '#2a1e1b', '#462b24', '#66382d', '#783f30', '#7d4233', '#7d4233'],
      lamp: [1, 1, .9, .6, .25, 0, 0, 0],
      stars: [1, .85, .4, .06, 0, 0, 0, 0],
      // Innenraum folgt dem Tageslicht, nicht dem UI-Modus: tagsüber helle Wände auch im Dunkelmodus
      room: ['#1e232b', '#20252d', '#272c34', '#3b3e45', '#b8bdc5', '#e2e5e9', '#eceef1', '#eceef1'],
      roomTech: ['#191d23', '#1b1f25', '#21252b', '#30343a', '#9ea3aa', '#c9cdd2', '#d2d5d9', '#d2d5d9'],
      wallInner: ['#3a414b', '#3c434d', '#434a54', '#595e66', '#aeb4bc', '#c9ced5', '#d2d6dc', '#d2d6dc'],
      screed: ['#3f3b36', '#413d38', '#47423c', '#5a544c', '#b3aa9c', '#d2c9bb', '#d9d0c3', '#d9d0c3'],
      cloudNight: '#2c3342', cloudDay: '#dde4ec', veil: '#2a303a', storm: '#5a6270'
    },
    light: {
      skyTop: ['#6878b2', '#6f80ba', '#8589c4', '#b596bd', '#8cb1e0', '#6cb0e9', '#58a8e9', '#52a4e8'],
      skyMid: ['#8794c6', '#909ccb', '#ada4d1', '#dfb0b7', '#c4d4ee', '#a7d2f2', '#9accf2', '#95caf2'],
      skyBot: ['#aab5dd', '#b2bce0', '#d8bdcf', '#fdcaa3', '#fadfbd', '#dceffb', '#d4ebfb', '#d0e9fb'],
      hillFar: ['#7e90ab', '#8395af', '#8c9cb1', '#a0a79a', '#8cae89', '#84b680', '#80b77d', '#80b77d'],
      hillNear: ['#6c819f', '#7186a3', '#7b8da5', '#919884', '#739e6e', '#67a662', '#63a85e', '#63a85e'],
      grass: ['#778ca3', '#7c91a7', '#8898a6', '#98a580', '#7dae67', '#6db155', '#67b24f', '#67b24f'],
      wall: ['#dde1ec', '#e0e4ee', '#e6e7ef', '#f1eae4', '#f5f2ee', '#f7f7f5', '#f9f9f7', '#f9f9f7'],
      roof: ['#8a6977', '#8e6b78', '#996e74', '#ae6f5e', '#b2634e', '#af5d47', '#ae5a44', '#ae5a44'],
      lamp: [.85, .85, .7, .45, .2, 0, 0, 0],
      stars: [.85, .65, .28, .05, 0, 0, 0, 0],
      room: ['#e4dfe9', '#e6e1eb', '#ebe5ea', '#f2ece6', '#f7f4ef', '#fbfaf7', '#fbfaf7', '#fbfaf7'],
      roomTech: ['#d9d6de', '#dbd8e0', '#e0dce0', '#e7e3de', '#ecebe8', '#eef0f2', '#eef0f2', '#eef0f2'],
      wallInner: ['#c6c9d6', '#c8cbd8', '#cdcfd9', '#d6d6d9', '#d9dde3', '#d9dde3', '#d9dde3', '#d9dde3'],
      screed: ['#cfc9d2', '#d1cbd3', '#d6cfd1', '#dcd4ca', '#ddd6cb', '#ddd6cb', '#ddd6cb', '#ddd6cb'],
      cloudNight: '#c0c6de', cloudDay: '#ffffff', veil: '#9aa3b0', storm: '#7d8794'
    }
  };
  // Sonne und Mond (Formeln nach SunCalc)
  function sunPosition(date, lat, lon) {
    const rad = Math.PI / 180, dayMs = 86400000, J1970 = 2440588, J2000 = 2451545;
    const d = date.valueOf() / dayMs - 0.5 + J1970 - J2000;
    const M = rad * (357.5291 + 0.98560028 * d);
    const C = rad * (1.9148 * Math.sin(M) + 0.02 * Math.sin(2 * M) + 0.0003 * Math.sin(3 * M));
    const L = M + C + rad * 102.9372 + Math.PI;
    const e = rad * 23.4397;
    const dec = Math.asin(Math.sin(e) * Math.sin(L));
    const ra = Math.atan2(Math.sin(L) * Math.cos(e), Math.cos(L));
    const lw = rad * -lon, phi = rad * lat;
    const H = rad * (280.16 + 360.9856235 * d) - lw - ra;
    const alt = Math.asin(Math.sin(phi) * Math.sin(dec) + Math.cos(phi) * Math.cos(dec) * Math.cos(H));
    const az = Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(phi) - Math.tan(dec) * Math.cos(phi));
    return { alt: alt / rad, az: az / rad + 180 };
  }
  function moonAge(date) {
    const jd = date.valueOf() / 86400000 + 2440587.5;
    const p = ((jd - 2451550.26) / 29.530588853) % 1;
    return p < 0 ? p + 1 : p;
  }
  function moonPath(r, p) {
    const k = Math.cos(2 * Math.PI * p), rx = Math.abs(k) * r, waxing = p < 0.5;
    const outer = waxing ? 1 : 0, inner = ((k > 0) === waxing) ? 0 : 1;
    return `M0,${-r} A${r},${r} 0 0 ${outer} 0,${r} A${rx},${r} 0 0 ${inner} 0,${-r} Z`;
  }
  function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function el(name, attrs, parent) { const n = document.createElementNS(NS, name); for (const k in attrs) n.setAttribute(k, attrs[k]); if (parent) parent.appendChild(n); return n; }
  // Thema der umgebenden Oberfläche: index.php setzt es am html-Element, mobile.php beim Laden nur am body
  function effectiveTheme() {
    const h = document.documentElement;
    const b = document.body;
    const t = h.getAttribute('data-bs-theme') || h.getAttribute('data-theme')
      || (b && (b.getAttribute('data-bs-theme') || b.getAttribute('data-theme'))) || '';
    return t === 'dark' ? 'dark' : 'light';
  }
  return { NS, clamp, mix, ELEV, lerpKeys, PAL, sunPosition, moonAge, moonPath, rng, el, effectiveTheme };
})();
</script>
E3DC_SKY;
}

/**
 * Farbklasse für COP und Arbeitszahl nach Wärmequelle. Ohne bekannte
 * Wärmequelle wird nicht bewertet; der Herstellertyp sagt nichts über die Quelle.
 */
function e3dcHeatpumpCopColorClass($value, string $sourceType): string {
    $val = is_numeric($value) ? (float)$value : 0.0;
    if ($val <= 0) return 'text-secondary';
    if ($sourceType === 'air') {
        if ($val >= 4.0) return 'text-success fw-bolder';
        if ($val >= 3.0) return 'text-info';
        if ($val >= 2.0) return 'text-warning';
        return 'text-danger';
    }
    if (in_array($sourceType, ['sole', 'water', 'direct'], true)) {
        if ($val >= 4.8) return 'text-success fw-bolder';
        if ($val >= 3.8) return 'text-info';
        if ($val >= 2.8) return 'text-warning';
        return 'text-danger';
    }
    return 'text-body';
}

/**
 * Kumulierte WP-Energiezähler (kWh) aus einem Datensatz; null, wenn kein
 * positiver Zählerstand vorliegt. Tageszähler (Stiebel) zählen hier nicht.
 */
function e3dcHeatpumpEnergyCounters($data): array {
    $data = is_array($data) ? $data : [];
    $pick = static function (array $keys) use ($data): ?float {
        foreach ($keys as $key) {
            $value = $data[$key] ?? null;
            if (is_numeric($value) && is_finite((float)$value) && (float)$value > 0) {
                return (float)$value;
            }
        }
        return null;
    };
    return [
        'heat_kwh' => $pick(['Wärmemenge Gesamt', 'Energie_Waerme_kWh']),
        'elec_kwh' => $pick(['Leistungsaufnahme_Gesamt', 'Energie_Elek_kWh']),
    ];
}

/**
 * Tag der WP-Daten für Tagesarchiv und Tages-AZ. Der Energy Manager benennt sein
 * Archiv nach dem Datum im Zeitstempel seiner Daten. Sind die Daten älter als 2 h,
 * gilt der heutige Tag; sonst erschiene eine gestrige Tages-AZ als heutige.
 * Die Frische kommt bevorzugt aus der Dateizeit ($sourceMtime), denn der naive
 * Zeitstempel trägt keine Zeitzone (Energy Manager in UTC, Webserver in Berlin).
 */
function e3dcHeatpumpDataDay($ts, ?int $now = null, ?int $sourceMtime = null): string {
    $now = $now ?? time();
    $text = is_string($ts) ? trim($ts) : '';
    if (preg_match('/^\d{4}-\d{2}-\d{2}/', $text)) {
        $epoch = ($sourceMtime !== null && $sourceMtime > 0) ? $sourceMtime : strtotime($text);
        if ($epoch !== false && abs($now - $epoch) <= 7200) {
            return substr($text, 0, 10);
        }
    }
    return date('Y-m-d', $now);
}

/**
 * Tagesbeginn der WP-Energiezähler für die Tages-AZ. Quelle ist zuerst das
 * persistente Tagesarchiv des Energy Managers (Stützstellen ab Mitternacht),
 * sonst der Ramdisk-Minutenpuffer. Es zählt der erste Satz des Tages mit
 * beiden Zählern; ein Startwert wird nie aus dem aktuellen Stand gebildet.
 */
function e3dcHeatpumpDayCounterStart(string $archiveFile, string $historyFile, string $today): array {
    foreach (['archive' => $archiveFile, 'ramdisk' => $historyFile] as $source => $file) {
        if ($file === '' || !is_file($file) || !is_readable($file)) continue;
        $handle = @fopen($file, 'rb');
        if ($handle === false) continue;
        try {
            while (($line = fgets($handle)) !== false) {
                if (strpos($line, $today) === false) continue;
                $row = json_decode($line, true);
                if (!is_array($row)) continue;
                $ts = (string)($row['ts'] ?? '');
                if (strncmp($ts, $today, strlen($today)) !== 0) continue;
                // Vom Energy Manager als veraltet gekennzeichnete Sätze sind kein Tagesbeginn.
                if (is_array($row['status'] ?? null) && ($row['status']['source_fresh'] ?? null) === false) continue;
                $counters = e3dcHeatpumpEnergyCounters($row['data'] ?? []);
                if ($counters['heat_kwh'] === null || $counters['elec_kwh'] === null) continue;
                return $counters + ['ts' => $ts, 'source' => $source];
            }
        } finally {
            fclose($handle);
        }
    }
    return ['heat_kwh' => null, 'elec_kwh' => null, 'ts' => null, 'source' => null];
}

/**
 * Tages-Arbeitszahl aus Tagesbeginn und aktuellem Zählerstand. Unter
 * $minElecKwh Strom bleibt die Anzeige leer: Der Stromzähler zählt in
 * 0,1-kWh-Schritten, ab 1 kWh liegt der Rundungsfehler unter 10 %.
 */
function e3dcHeatpumpDayWorkRatio(array $start, array $now, float $minElecKwh = 1.0): array {
    $result = ['ratio' => null, 'heat_kwh' => null, 'elec_kwh' => null, 'since' => null, 'reason' => ''];
    $startTs = (string)($start['ts'] ?? '');
    if ($startTs !== '' && preg_match('/T(\d{2}):(\d{2})/', $startTs, $m)) {
        $result['since'] = $m[1] . ':' . $m[2];
    }
    if (($now['heat_kwh'] ?? null) === null || ($now['elec_kwh'] ?? null) === null) {
        $result['reason'] = 'Energiezähler der Wärmepumpe fehlen';
        return $result;
    }
    if (($start['heat_kwh'] ?? null) === null || ($start['elec_kwh'] ?? null) === null) {
        $result['reason'] = 'Tagesbeginn der Energiezähler unbekannt';
        return $result;
    }
    $heat = (float)$now['heat_kwh'] - (float)$start['heat_kwh'];
    $elec = (float)$now['elec_kwh'] - (float)$start['elec_kwh'];
    if ($heat < 0 || $elec < 0) {
        $result['reason'] = 'Zählerstand kleiner als zu Tagesbeginn';
        return $result;
    }
    $result['heat_kwh'] = round($heat, 1);
    $result['elec_kwh'] = round($elec, 1);
    if ($elec < $minElecKwh) {
        $result['reason'] = 'Noch zu wenig Strom seit Tagesbeginn für eine belastbare Arbeitszahl';
        return $result;
    }
    $ratio = $heat / $elec;
    if ($ratio <= 0 || $ratio > 15) {
        $result['reason'] = 'Arbeitszahl unplausibel';
        return $result;
    }
    $result['ratio'] = $ratio;
    return $result;
}

/**
 * Wandelt den Zeitstempel eines Live-Vertrags in Unix-Sekunden um.
 * Unterstützt Unix-Sekunden, Unix-Millisekunden und ISO-Datumsangaben.
 */
function e3dcParsePayloadTimestamp($value) {
    if ($value === null || $value === '') return null;

    if (is_numeric($value)) {
        $numeric = (float)$value;
        if (!is_finite($numeric)) return null;
        if (abs($numeric) >= 100000000000.0) {
            $numeric /= 1000.0;
        }
        $timestamp = (int)floor($numeric);
        return $timestamp > 0 ? $timestamp : null;
    }

    if (!is_string($value)) return null;
    $text = trim($value);
    if ($text === '') return null;
    $timestamp = strtotime($text);
    return ($timestamp !== false && $timestamp > 0) ? (int)$timestamp : null;
}

/**
 * Wählt den jüngsten frischen, erfolgreichen Live-Vertrag des erwarteten
 * Herstellers. Datei- und Payload-Alter müssen beide passen; dadurch macht
 * ein frisch kopierter alter Vertrag keine veralteten Messwerte wieder gültig.
 */
function e3dcSelectFreshManufacturerPayload(
    $candidateFiles,
    $expectedManufacturer,
    $maxAgeSeconds = 150,
    $nowTs = null,
    $maxFutureSkewSeconds = 30
) {
    $result = [
        'status' => 'missing',
        'payload' => null,
        'path' => '',
        'source' => '',
        'age_s' => null,
        'error' => 'Keine Kandidatendatei vorhanden',
    ];
    if (!is_array($candidateFiles)) {
        $result['status'] = 'error';
        $result['error'] = 'Kandidatendateien müssen als Liste übergeben werden';
        return $result;
    }

    $manufacturerNeedle = strtolower(trim((string)$expectedManufacturer));
    if ($manufacturerNeedle === '') {
        $result['status'] = 'error';
        $result['error'] = 'Erwarteter Hersteller fehlt';
        return $result;
    }

    $now = ($nowTs === null) ? time() : (int)$nowTs;
    if ($now <= 0) $now = time();
    $maxAge = max(1, (int)$maxAgeSeconds);
    $maxFutureSkew = max(0, (int)$maxFutureSkewSeconds);
    $valid = [];
    $failures = [];

    foreach ($candidateFiles as $candidateFile) {
        if (!is_string($candidateFile) || trim($candidateFile) === '' || !is_file($candidateFile)) {
            continue;
        }

        $path = $candidateFile;
        $name = basename($path);
        $mtime = @filemtime($path);
        if ($mtime === false || (int)$mtime <= 0) {
            $failures[] = [
                'status' => 'error',
                'payload' => null,
                'path' => $path,
                'source' => '',
                'age_s' => null,
                'error' => $name . ': Änderungszeit konnte nicht gelesen werden',
                '_sort_age_s' => PHP_INT_MAX,
                '_mtime' => 0,
            ];
            continue;
        }

        $mtime = (int)$mtime;
        $fileAge = max(0, $now - $mtime);
        $raw = @file_get_contents($path);
        $payload = ($raw === false || trim($raw) === '') ? null : @json_decode($raw, true);
        if (!is_array($payload)) {
            $failures[] = [
                'status' => 'error',
                'payload' => null,
                'path' => $path,
                'source' => '',
                'age_s' => null,
                'error' => $name . ' enthält kein gültiges JSON',
                '_sort_age_s' => $fileAge,
                '_mtime' => $mtime,
            ];
            continue;
        }

        $payloadTimestamp = e3dcParsePayloadTimestamp($payload['ts'] ?? null);
        if ($payloadTimestamp === null) {
            $failures[] = [
                'status' => 'error',
                'payload' => null,
                'path' => $path,
                'source' => '',
                'age_s' => null,
                'error' => $name . ': Payload-Zeitstempel fehlt oder ist ungültig',
                '_sort_age_s' => $fileAge,
                '_mtime' => $mtime,
            ];
            continue;
        }

        $payloadAge = max(0, $now - $payloadTimestamp);
        $effectiveAge = max($fileAge, $payloadAge);
        $payloadData = (isset($payload['data']) && is_array($payload['data']))
            ? $payload['data']
            : $payload;
        $sourceParts = [
            trim((string)($payload['source'] ?? '')),
            trim((string)($payloadData['Quelle'] ?? '')),
            trim((string)($payloadData['Hersteller'] ?? '')),
        ];
        $sourceLabel = '';
        foreach ($sourceParts as $sourcePart) {
            if ($sourcePart !== '') {
                $sourceLabel = $sourcePart;
                break;
            }
        }
        $sourceIdentity = strtolower(trim(implode(' ', $sourceParts)));
        $candidate = [
            'status' => 'live',
            'payload' => $payload,
            'path' => $path,
            'source' => $sourceLabel,
            'age_s' => $effectiveAge,
            'error' => '',
            '_sort_age_s' => $effectiveAge,
            '_mtime' => $mtime,
        ];

        if ($mtime > ($now + $maxFutureSkew) || $payloadTimestamp > ($now + $maxFutureSkew)) {
            $candidate['status'] = 'future';
            $candidate['payload'] = null;
            $candidate['error'] = $name . ': Zeitstempel liegt unplausibel in der Zukunft';
            $failures[] = $candidate;
            continue;
        }
        if (($payload['success'] ?? null) !== true) {
            $candidate['status'] = 'error';
            $candidate['payload'] = null;
            $payloadError = trim((string)($payload['error'] ?? ''));
            $candidate['error'] = $name . ': ' . ($payloadError !== ''
                ? $payloadError
                : 'Live-Dienst meldet keinen erfolgreichen Abruf');
            $failures[] = $candidate;
            continue;
        }
        if ($sourceIdentity === '' || strpos($sourceIdentity, $manufacturerNeedle) === false) {
            $candidate['status'] = 'invalid_source';
            $candidate['payload'] = null;
            $candidate['error'] = $name . ' ist keine bestätigte ' . $expectedManufacturer . '-Quelle';
            $failures[] = $candidate;
            continue;
        }
        if ($effectiveAge > $maxAge) {
            $candidate['status'] = 'stale';
            $candidate['payload'] = null;
            $candidate['error'] = $name . ' ist wirksam ' . $effectiveAge . ' s alt';
            $failures[] = $candidate;
            continue;
        }

        $valid[] = $candidate;
    }

    $sortNewest = static function($left, $right) {
        $ageOrder = ((int)$left['_sort_age_s']) <=> ((int)$right['_sort_age_s']);
        if ($ageOrder !== 0) return $ageOrder;
        return ((int)$right['_mtime']) <=> ((int)$left['_mtime']);
    };
    $stripInternal = static function($candidate) {
        unset($candidate['_sort_age_s'], $candidate['_mtime']);
        return $candidate;
    };

    if ($valid) {
        usort($valid, $sortNewest);
        return $stripInternal($valid[0]);
    }
    if ($failures) {
        usort($failures, $sortNewest);
        return $stripInternal($failures[0]);
    }
    return $result;
}


/** Feldvertrag für die reine MQTT-Anzeige. Keine Geräteabfrage und keine Steuerfreigabe. */
function e3dcMqttHeatpumpFields(array $cfg, string $file = '/var/www/html/ramdisk/mqtt_ha_inbound.json', ?int $now = null): array {
    $now = $now ?? time();
    $base = trim(trim((string)($cfg['mqtt_hub_topic'] ?? 'e3dc')), '/') ?: 'e3dc';
    $custom = trim((string)($cfg['wp_power_topic'] ?? ''));
    $record = is_file($file) ? @json_decode((string)@file_get_contents($file), true) : null;
    $mtime = is_file($file) ? @filemtime($file) : false;
    $fileAge = $mtime !== false ? $now - $mtime : null;
    $source = is_array($record['sources']['heatpump'] ?? null) ? $record['sources']['heatpump'] : [];
    $globalReason = !cfgBool($cfg['mqtt_ha_inbound_enable'] ?? '1', true) ? 'MQTT-Eingang deaktiviert'
        : (!is_array($record) ? 'MQTT-Eingangsdatei fehlt oder ist ungültig'
        : (!e3dcPayloadContextValid($record) ? 'MQTT-Eingang nicht freigegeben'
        : ($fileAge === null || $fileAge < 0 || $fileAge >= 180 ? 'MQTT-Eingangsdatei nicht frisch' : null)));
    $fields = [];
    foreach (['power_w', 'electric_w', 'heat_kw', 'state', 'mode', 'boost_active', 'ww_temp', 'ww_target_temp', 'flow_temp', 'return_temp', 'outside_temp'] as $key) {
        $expected = $custom !== '' && $key === 'power_w' ? $custom : $base . '/in/heatpump/' . $key;
        // Die Summenquelle liefert keinen elektrischen Einzelwert für den COP.
        $input = $key;
        $stamp = $source['_updated'][$input] ?? null;
        $stampValid = !is_bool($stamp) && is_numeric($stamp) && is_finite((float)$stamp) && (float)$stamp > 0;
        $age = $stampValid ? $now - (float)$stamp : null;
        $reason = $globalReason;
        if ($reason === null && !array_key_exists($input, $source)) $reason = $custom !== '' && $key === 'electric_w'
            ? 'Nur Summenleistung übermittelt' : 'Messwert fehlt';
        if ($reason === null && ($source['_topics'][$input] ?? null) !== $expected) $reason = 'Andere oder unbekannte MQTT-Quelle';
        if ($reason === null && ($age === null || $age < 0 || $age >= 180)) $reason = 'Feld nicht frisch';
        $value = $source[$input] ?? null;
        if ($reason === null) {
            if ($key === 'state' || $key === 'mode') {
                if ((!is_string($value) && !is_int($value) && !is_float($value)) || trim((string)$value) === ''
                    || in_array(strtolower(trim((string)$value)), ['unavailable','unknown','none','null','nan','inf','infinity'], true)) $reason = 'Ungültiger Textwert';
                else $value = (string)$value;
            } elseif ($key === 'boost_active') {
                if (is_bool($value)) { /* gültiges false bleibt false */ }
                elseif (is_scalar($value) && in_array(strtolower(trim((string)$value)), ['0','false','off','no','1','true','on','yes'], true)) {
                    $value = in_array(strtolower(trim((string)$value)), ['1','true','on','yes'], true);
                } else $reason = 'Ungültiger Ein/Aus-Wert';
            } else {
                if (is_bool($value) || !is_numeric($value) || !is_finite((float)$value)) $reason = 'Ungültiger Messwert';
                else {
                    $value = (float)$value;
                    if (in_array($key, ['power_w','electric_w','heat_kw'], true) && $value < 0) $reason = 'Negative Leistung';
                }
            }
        }
        $fields[$key] = ['value' => $reason === null ? $value : null, 'valid' => $reason === null,
            'reason' => $reason, 'ts' => $stampValid ? (float)$stamp : null, 'age_s' => $age,
            'file_age_s' => $fileAge, 'source' => 'mqtt_ha', 'topic' => $expected];
    }
    // power_w hat für die Leistungsanzeige Vorrang, electric_w bleibt eigener COP-Eingang.
    $power = $custom !== '' || $fields['power_w']['valid'] ? $fields['power_w'] : $fields['electric_w'];
    $heat = $fields['heat_kw']; $electric = $fields['electric_w'];
    $cop = $heat['valid'] && $electric['valid'] && $electric['value'] > 0
        ? $heat['value'] * 1000 / $electric['value'] : null;
    if ($cop !== null && !is_finite($cop)) $cop = null;
    $fields['cop'] = ['value' => $cop, 'valid' => $cop !== null,
        'reason' => $cop !== null ? null : 'Frische Heizleistung und elektrische Leistung > 0 erforderlich',
        'age_s' => $heat['age_s'] !== null && $electric['age_s'] !== null ? max($heat['age_s'], $electric['age_s']) : null,
        'file_age_s' => $fileAge, 'source' => 'mqtt_ha', 'topic' => null];
    return ['type' => 7, 'fields' => $fields, 'power' => $power];
}

/**
 * Anzeigevertrag der OVUM-Wärmepumpe mit MIRA-Regler (wp_type=8) aus dem Block `ovum_heatpump` der Live-Daten.
 * Aufbau wie e3dcMqttHeatpumpFields. Fehlende oder zu alte Werte sind null mit Grund, nie 0.
 */
function e3dcOvumHeatpumpFields(string $file = '/var/www/html/ramdisk/live_data_py.json', ?int $now = null): array {
    $now = $now ?? time();
    clearstatcache(true, $file);
    $live = is_file($file) ? @json_decode((string)@file_get_contents($file), true) : null;
    $mtime = is_file($file) ? @filemtime($file) : false;
    $fileAge = $mtime !== false ? $now - $mtime : null;
    $block = is_array($live['ovum_heatpump'] ?? null) ? $live['ovum_heatpump'] : [];
    $number = static fn($value) => (is_int($value) || is_float($value)) && is_finite((float)$value) ? (float)$value : null;
    $ts = $number($block['ts'] ?? null);
    // Der Zeitstempel trägt Sekundenbruchteile, $now nicht: weniger als eine Sekunde voraus gilt als eben gemessen.
    $age = $ts === null ? null : ($now - $ts > -1 ? max(0.0, $now - $ts) : $now - $ts);
    $loginHint = 'am Display des MIRA-Reglers den Modbus-Login-Code ausschalten';
    $blockReason = !$block ? 'Der Live-Dienst liefert noch keine Daten der OVUM-Wärmepumpe' : null;
    if ($blockReason === null && ($block['valid'] ?? null) !== true) {
        $blockReason = [
            'no_address' => 'IP-Adresse der OVUM-Wärmepumpe fehlt oder ist ungültig',
            'login_required' => 'Zugriff gesperrt: ' . $loginHint,
            'unreachable' => 'Nicht erreichbar: IP-Adresse prüfen und Modbus TCP am Display des MIRA-Reglers einschalten',
            'timeout' => 'Keine Antwort der Wärmepumpe',
            'no_sample_yet' => 'Noch keine Messung',
        ][(string)($block['error'] ?? '')] ?? 'Lesen der Wärmepumpe gescheitert';
    }
    if ($blockReason === null && ($age === null || $age < 0 || $age > ($number($block['max_age_s'] ?? null) ?? 0))) {
        $blockReason = 'Messwerte veraltet';
    }
    $states = [0 => 'Störung', 1 => 'Inverter offline', 3 => 'Sperrzeit', 4 => 'Ölvorheizen', 5 => 'Bereit', 6 => 'Start',
        7 => 'Warmwasser', 8 => 'Heizen', 9 => 'Kühlen', 10 => 'Abtauen', 11 => 'Manuell enteisen', 12 => 'Stoppt',
        13 => 'Einsatzgrenze unterschritten', 14 => 'Inverter wird zurückgesetzt'];
    $requests = [0 => 'Neutral', 1 => 'Leistung erhöhen', 2 => 'Leistung reduzieren'];
    $managerBlocked = ($block['manager_login_ok'] ?? null) === false;
    $fields = [];
    // Feld => [Schlüssel im Block, Bezeichnung, Einheit, Teiler oder Textliste, Wert des Wärmepumpenmanagers]
    foreach ([
        'state' => ['state_code', 'Status', '', $states, false],
        'electric_w' => ['power_w', 'Leistung ohne Heizstab', ' W', 1, false],
        'heat_kw' => ['heat_w', 'Wärmeleistung (berechnet, nicht geeicht)', ' kW', 1000, false],
        'flow_temp' => ['flow_c', 'Vorlauf', ' °C', 1, false],
        'return_temp' => ['return_c', 'Rücklauf', ' °C', 1, false],
        'ww_temp' => ['ww_c', 'Warmwasser oben', ' °C', 1, true],
        'ww_target_temp' => ['ww_target_c', 'Warmwasser Soll', ' °C', 1, true],
        'buffer_temp' => ['buffer_c', 'Heizungspuffer unten', ' °C', 1, true],
        'outside_temp' => ['outside_c', 'Außentemperatur', ' °C', 1, true],
        'compressor_h' => ['compressor_min', 'Betriebszeit Verdichter', ' h', 60, false],
        'pv_request' => ['pv_request_code', 'PV-Vorgabe eines anderen Systems', '', $requests, true],
    ] as $key => [$source, $label, $unit, $scale, $fromManager]) {
        $raw = $number($block[$source] ?? null);
        $value = null;
        $reason = $blockReason;
        if ($reason === null && $raw === null) {
            $reason = $fromManager && $managerBlocked ? 'Zugriff auf den Wärmepumpenmanager gesperrt: ' . $loginHint
                : (($block['state_code'] ?? null) === 1 && in_array($key, ['electric_w', 'heat_kw'], true)
                    ? 'Inverter offline' : 'Messwert fehlt');
        } elseif ($reason === null) {
            $value = is_array($scale) ? ($scale[(int)$raw] ?? null) : $raw / $scale;
            if ($value === null) $reason = 'Unbekannter Wert ' . (int)$raw;
        }
        $fields[$key] = ['value' => $value, 'valid' => $reason === null, 'reason' => $reason, 'ts' => $ts, 'age_s' => $age,
            'file_age_s' => $fileAge, 'source' => 'ovum_live', 'topic' => 'OVUM MIRA (nur gelesen)', 'label' => $label, 'unit' => $unit];
    }
    $heat = $fields['heat_kw'];
    $power = $fields['electric_w'];
    $cop = $heat['valid'] && $power['valid'] && $power['value'] > 0 ? $heat['value'] * 1000 / $power['value'] : null;
    $fields['cop'] = ['value' => $cop, 'valid' => $cop !== null,
        'reason' => $cop !== null ? null : 'Wärmeleistung und Leistung über 0 erforderlich',
        'label' => 'Leistungszahl ohne Heizstab (berechnet, nicht geeicht)', 'unit' => ''] + $power;
    return ['type' => 8, 'fields' => $fields, 'power' => $power];
}

/** Anzeigevertrag des gewählten reinen Anzeigetyps. */
function e3dcHeatpumpDisplayContract(array $cfg, ?int $now = null, string $liveFile = '/var/www/html/ramdisk/live_data_py.json'): array {
    return getHeatpumpTypeConfig($cfg) === 8 ? e3dcOvumHeatpumpFields($liveFile, $now)
        : e3dcMqttHeatpumpFields($cfg, '/var/www/html/ramdisk/mqtt_ha_inbound.json', $now);
}

/** Identische Darstellung für beide Detailansichten, ohne Schreib- oder Bedienelemente. */
function e3dcRenderMqttHeatpump(array $contract): string {
    $h = static function($text) { return htmlspecialchars((string)$text, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8'); };
    $labels = ['power_w' => ['Leistung', ' W'], 'electric_w' => ['Elektrische Leistung', ' W'],
        'heat_kw' => ['Heizleistung', ' kW'], 'cop' => ['COP', ''], 'state' => ['Status', ''], 'mode' => ['Modus', ''],
        'ww_temp' => ['Warmwasser Ist', ' °C'], 'ww_target_temp' => ['Warmwasser Soll', ' °C'],
        'flow_temp' => ['Vorlauf', ' °C'], 'return_temp' => ['Rücklauf', ' °C'],
        'outside_temp' => ['Außentemperatur', ' °C'], 'boost_active' => ['Boost', '']];
    $note = 'Steuerung weiter über SG-Ready/Shelly bzw. extern.';
    if ($contract['type'] === 8) {
        $labels = array_map(static fn($field) => [$field['label'], $field['unit']], $contract['fields']);
        $note = 'E3DC-Control liest diese Wärmepumpe nur und steuert sie nicht. Der Heizstab ist in der Leistung nicht enthalten; er zählt zum Hausverbrauch.';
    }
    $html = '<section class="card mqtt-heatpump"><div class="card-body"><h2>' . $h(e3dcHeatpumpDisplayTitle($contract['type'])) . ' (nur Anzeige)</h2>'
        . '<p>' . $h($note) . '</p><div class="table-responsive"><table class="table"><thead><tr><th>Wert</th><th>Messung</th><th>Alter</th><th>Herkunft / Hinweis</th></tr></thead><tbody>';
    foreach ($labels as $key => [$label, $unit]) {
        $field = $key === 'power_w' ? $contract['power'] : $contract['fields'][$key];
        $v = $field['value'];
        $text = $v === null ? 'unbekannt' : (is_bool($v) ? ($v ? 'Ein' : 'Aus') : ((is_int($v) || is_float($v)) ? number_format((float)$v, $key === 'cop' ? 2 : 1, ',', '.') : (string)$v) . $unit);
        $age = $field['age_s'] === null ? 'unbekannt' : (string)(int)$field['age_s'] . ' s';
        $hint = ($field['topic'] ?? 'MQTT: Heizleistung / elektrische Leistung') . ($field['reason'] ? ' · ' . $field['reason'] : '');
        $html .= '<tr data-mqtt-field="' . $h($key) . '"><th>' . $h($label) . '</th><td data-mqtt-value>' . $h($text) . '</td><td data-mqtt-age>' . $h($age) . '</td><td data-mqtt-source>' . $h($hint) . '</td></tr>';
    }
    return $html . '</tbody></table></div></div></section>';
}

/** Nur die Typen 7 und 8 projizieren; Bestandsprovider behalten ihren eigenen Vertrag. */
function e3dcApplyMqttHeatpump(array &$data, array $cfg, ?int $now = null, string $liveFile = '/var/www/html/ramdisk/live_data_py.json'): void {
    $c = e3dcHeatpumpDisplayContract($cfg, $now, $liveFile);
    $source = $c['power']['source'];
    $data['wp_mqtt'] = $c;
    $power = $c['power'];
    $data['wp'] = $power['value'];
    $data['wp_power_valid'] = $power['valid'];
    $data['wp_power_reason'] = $power['reason'];
    $data['wp_source'] = $source;
    $data['wp_power_estimated'] = false;
    $data['home_includes_wp'] = !$power['valid'];
    $data['mqtt_wp_power_w'] = $power['value'];
    $data['mqtt_wp_power_reason'] = $power['reason'];
    $data['wp_power_binding'] = ['source' => $source, 'valid' => $power['valid'], 'power_w' => $power['value'],
        'topic' => $power['topic'], 'field_ts' => $power['ts'], 'file_ts' => $power['file_age_s'] !== null ? ($now ?? time()) - $power['file_age_s'] : null];
    foreach (['electric_w'=>'wp_electric_w','heat_kw'=>'wp_heat_kw','ww_temp'=>'wp_ww_temp',
        'ww_target_temp'=>'wp_ww_soll','flow_temp'=>'wp_vl_temp','return_temp'=>'wp_rl_temp',
        'outside_temp'=>'wp_zuluft_temp','state'=>'wp_state_text','mode'=>'wp_mode_text',
        'boost_active'=>'wp_boost_active','cop'=>'wp_cop'] as $key => $dest) $data[$dest] = $c['fields'][$key]['value'] ?? null;
    if ($c['type'] === 8) $data['wp_mode_text'] = $data['wp_state_text'] ?? 'unbekannt';
    $data['wp_mode'] = null;
    $data['wp_compressor_observation_valid'] = false;
    $data['wp_live_source'] = $source;
    $data['wp_live_fresh'] = $power['valid'];
    $data['Leistungsaufnahme'] = $data['wp_electric_w'] !== null ? $data['wp_electric_w'] / 1000 : null;
    $data['Heizleistung Ist'] = $data['wp_heat_kw'];
    $data['Außentemperatur'] = $data['wp_zuluft_temp'];
}

function e3dcMqttHeatpumpPowerValue($source, $cfg, $maxAgeSeconds = 180) {
    if (!is_array($source)) return null;
    $configured = trim((string)($cfg['wp_power_topic'] ?? ''));
    $base = trim(trim((string)($cfg['mqtt_hub_topic'] ?? 'e3dc')), '/') ?: 'e3dc';
    foreach ($configured !== '' ? ['power_w'] : ['power_w', 'electric_w'] as $key) {
        $expected = $configured !== '' ? $configured : $base . '/in/heatpump/' . $key;
        $origin = $source['_topics'][$key] ?? null;
        // Alte Dateien ohne _topics bleiben nur bei leerer eigener Quelle zulässig.
        if ($origin !== $expected && ($configured !== '' || $origin !== null)) continue;
        $stamp = $source['_updated'][$key] ?? $source['ts'] ?? null;
        if ($configured !== '' && $stamp === null) continue;
        if ($stamp !== null && (time() - (int)$stamp) >= $maxAgeSeconds) continue;
        $value = $source[$key] ?? null;
        if (is_numeric($value) && is_finite((float)$value)) return max(0, (float)$value);
    }
    return null;
}

function hasFreshMqttHeatpumpInbound($cfg = null, $maxAgeSeconds = 180) {
    if (is_array($cfg) && !cfgBool($cfg['mqtt_ha_inbound_enable'] ?? '1', true)) {
        return false;
    }

    $file = '/var/www/html/ramdisk/mqtt_ha_inbound.json';
    if (!file_exists($file)) return false;
    $mtime = @filemtime($file);
    if (!$mtime || (time() - $mtime) >= max(30, (int)$maxAgeSeconds)) return false;

    $raw = @file_get_contents($file);
    if ($raw === false || $raw === '') return false;
    $data = @json_decode($raw, true);
    if (!is_array($data)) return false;
    if (!e3dcPayloadContextValid($data)) return false;

    $sources = (isset($data['sources']) && is_array($data['sources'])) ? $data['sources'] : [];
    $heatpump = (isset($sources['heatpump']) && is_array($sources['heatpump'])) ? $sources['heatpump'] : [];
    if (!$heatpump) return false;

    if (isset($heatpump['ts']) && (time() - (int)$heatpump['ts']) >= max(30, (int)$maxAgeSeconds)) {
        return false;
    }

    if (e3dcMqttHeatpumpPowerValue($heatpump, $cfg, max(30, (int)$maxAgeSeconds)) !== null) return true;

    foreach (['ww_temp', 'ww_target_temp', 'flow_temp', 'return_temp', 'outside_temp', 'heat_kw', 'mode', 'boost_active'] as $key) {
        if (array_key_exists($key, $heatpump) && $heatpump[$key] !== '' && $heatpump[$key] !== null) {
            return true;
        }
    }

    return false;
}

function isHeaterEnabledConfig($cfg) {
    if (!is_array($cfg)) return false;
    $wpType = getHeatpumpTypeConfig($cfg);
    return $wpType === 2
        || cfgBool($cfg['heizstab'] ?? null, false)
        || cfgHasAddress($cfg['heizstab_ip'] ?? '')
        || cfgHasAddress($cfg['shelly_heiz_ip'] ?? '');
}

// ==================== LOGGING ====================

/**
 * Optionales Logging (für Debugging)
 */
function debugLog($message, $data = null) {
    if (!defined('DEBUG_MODE') || !DEBUG_MODE) {
        return;
    }

    $logFile = '/var/www/html/logs/debug.log';
    $timestamp = date('Y-m-d H:i:s');
    $logMessage = "[$timestamp] " . $message;

    if ($data !== null) {
        $logMessage .= " | " . json_encode($data);
    }

    @error_log($logMessage . "\n", 3, $logFile);
}

// ==================== HTML UTILITIES ====================

/**
 * Formatiert einen Datetime-String
 */
function formatDateTime($timestamp, $format = 'd.m.Y H:i') {
    if (is_numeric($timestamp)) {
        return date($format, $timestamp);
    }
    return htmlspecialchars($timestamp);
}

/**
 * Erstellt ein sicheres Button-HTML-Element
 */
function createButton($label, $url = '', $class = 'form-button', $onclick = '') {
    if ($url) {
        return '<a href="' . htmlspecialchars($url) . '" class="' . $class . '">'
               . htmlspecialchars($label) . '</a>';
    }
    return '<button type="button" class="' . $class . '" onclick="' . htmlspecialchars($onclick) . '">'
           . htmlspecialchars($label) . '</button>';
}

/**
 * Liest den Update-Status aus dem Cache (für PHP-Rendering).
 */
function getUpdateStatusFromCache() {
    $cacheFile = '/var/www/html/ramdisk/e3dc_update_status.json';
    if (file_exists($cacheFile)) {
        $content = @file_get_contents($cacheFile);
        if ($content) {
            $data = json_decode($content, true);
            if (is_array($data) && isset($data['success']) && $data['success'] && isset($data['missing'])) {
                return (int)$data['missing'];
            }
        }
    }
    return 0;
}

function e3dcNormalizeReleaseTag($value) {
    $tag = trim((string)$value);
    if ($tag === '') return null;
    if (!preg_match('/^v?\d+\.\d+\.\d+[A-Za-z0-9._-]*$/', $tag)) return null;
    return (strpos($tag, 'v') === 0) ? $tag : ('v' . $tag);
}

function e3dcReleaseVersionValue($value) {
    $value = ltrim(trim((string)$value), 'vV');
    return $value;
}

function e3dcReleaseVersionParts($value) {
    $value = e3dcReleaseVersionValue($value);
    if (!preg_match('/^(\d+)\.(\d+)\.(\d+)([A-Za-z0-9._-]*)$/', $value, $matches)) {
        return null;
    }
    return [
        (int)$matches[1],
        (int)$matches[2],
        (int)$matches[3],
        strtolower(trim((string)$matches[4], '.-_')),
    ];
}

function e3dcCompareReleaseVersions($left, $right) {
    $a = e3dcReleaseVersionParts($left);
    $b = e3dcReleaseVersionParts($right);
    if (!$a || !$b) {
        return version_compare(e3dcReleaseVersionValue($left), e3dcReleaseVersionValue($right));
    }
    for ($i = 0; $i < 3; $i++) {
        if ($a[$i] === $b[$i]) continue;
        return ($a[$i] < $b[$i]) ? -1 : 1;
    }
    if ($a[3] === $b[3]) return 0;
    if ($a[3] === '') return -1;
    if ($b[3] === '') return 1;
    return strnatcasecmp($a[3], $b[3]);
}

function e3dcStableUpdateCheck() {
    $current = readInstalledVersion();
    if ($current === '') {
        return [
            'success' => false,
            'missing' => 0,
            'error' => 'Die installierte VERSION ist nicht lesbar.',
        ];
    }

    $latestUrl = 'https://github.com/A9xxx/Install-E3DC-Control/releases/latest';
    $releasePrefix = 'https://github.com/A9xxx/Install-E3DC-Control/releases/tag/';
    $curl = '/usr/bin/curl';
    if (!is_file($curl) || !is_executable($curl)) {
        return [
            'success' => false,
            'missing' => 0,
            'error' => 'curl fehlt; der Stable-Release kann nicht geprüft werden.',
        ];
    }
    $request = e3dcRunArgvProcess(
        [
            $curl,
            '-q',
            '--fail',
            '--silent',
            '--show-error',
            '--location',
            '--proto',
            '=https',
            '--tlsv1.2',
            '--output',
            '/dev/null',
            '--write-out',
            '%{url_effective}',
            $latestUrl,
        ],
        25.0,
        ['max_output_bytes' => 4096]
    );
    $effectiveUrl = trim((string)($request['stdout'] ?? ''));
    if (empty($request['success']) || strpos($effectiveUrl, $releasePrefix) !== 0) {
        $detail = trim((string)($request['stderr'] ?? ''));
        return [
            'success' => false,
            'missing' => 0,
            'error' => 'Der aktuelle GitHub Stable-Release ist nicht erreichbar.'
                . ($detail !== '' ? ' ' . $detail : ''),
        ];
    }

    $targetTag = trim(substr($effectiveUrl, strlen($releasePrefix)), '/');
    $normalizedTag = e3dcNormalizeReleaseTag($targetTag);
    if ($normalizedTag === null || $normalizedTag !== $targetTag) {
        return [
            'success' => false,
            'missing' => 0,
            'error' => 'GitHub lieferte keinen eindeutigen Stable-Release-Tag.',
        ];
    }
    $target = e3dcReleaseVersionValue($targetTag);
    $comparison = e3dcCompareReleaseVersions($current, $target);
    return [
        'success' => true,
        'missing' => $comparison < 0 ? 1 : 0,
        'missing_exact' => true,
        'same_release' => $comparison === 0,
        'ahead' => $comparison > 0,
        'current_version' => $current,
        'target_version' => $target,
        'target_tag' => $targetTag,
        'upstream' => 'github_latest_stable_release',
    ];
}

function e3dcReadUpdatePolicy() {
    $policyFiles = ['/var/www/html/UPDATE_POLICY.json'];
    foreach (getFooterInstallRootCandidates() as $root) {
        $policyFiles[] = rtrim($root, '/') . '/UPDATE_POLICY.json';
    }
    foreach ($policyFiles as $file) {
        if (!is_readable($file)) continue;
        $policy = json_decode((string)@file_get_contents($file), true);
        if (is_array($policy)) return $policy;
    }
    return [];
}

function e3dcDockerHostUpdateCommandText() {
    return implode("\n", [
        'sudo docker compose pull',
        'sudo docker compose up -d',
        'sudo docker compose logs --tail=80 e3dc-control',
    ]);
}

/**
 * Einmalige Freischaltung des Update-Knopfs: Token in .env, Container mit
 * Token neu erstellen, Watchtower-Profil starten.
 */
function e3dcDockerWatchtowerSetupCommandText() {
    return implode("\n", [
        "printf 'E3DC_WATCHTOWER_API_TOKEN=%s\\n' \"$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \\n')\" >> .env",
        'sudo docker compose up -d',
        'sudo docker compose --profile auto-update up -d watchtower',
    ]);
}

function e3dcDockerHostUpdateMessage() {
    return "Docker-Installation erkannt. Watchtower ist nicht eingerichtet, deshalb stößt der Container den Imagewechsel nicht selbst an.\n"
         . "Auf dem Docker-Host im Verzeichnis der Compose-Konfiguration ausführen:\n\n"
         . e3dcDockerHostUpdateCommandText()
         . "\n\nOder einmalig Watchtower freischalten; danach startet dieser Knopf Updates selbst und der Config-Editor bietet Auto-Update.\n\n"
         . "Bei eigenen oder älteren Compose-Dateien müssen E3DC_WATCHTOWER_API_URL und E3DC_WATCHTOWER_API_TOKEN unter environment: an den E3DC-Container übergeben werden; das Token allein in .env reicht nicht.\n"
         . "Eine feste Image-Zeile (image: …:vX, auch durch --image-tag vX) verhindert neuere Releases über Watchtower.\n\n"
         . "Auf dem Docker-Host einmalig freischalten:\n\n"
         . e3dcDockerWatchtowerSetupCommandText();
}

/**
 * Watchtower ist eingerichtet, wenn der Container URL und Token aus .env
 * erhalten hat. Die Werte selbst werden nie an den Browser ausgegeben.
 */
function e3dcDockerWatchtowerConfigured() {
    $url = trim((string)(getenv('E3DC_WATCHTOWER_API_URL') ?: ''));
    $token = trim((string)(getenv('E3DC_WATCHTOWER_API_TOKEN') ?: ''));
    return $url !== '' && $token !== '';
}

function e3dcDockerWatchtowerClientPath() {
    foreach (getFooterInstallRootCandidates() as $root) {
        $candidate = rtrim($root, '/') . '/Installer/docker_watchtower_client.py';
        if (is_file($candidate) && !is_link($candidate) && is_readable($candidate)) {
            return $candidate;
        }
    }
    return '';
}

/**
 * Gibt Watchtower das Signal für das eigene Image. Der Container steuert den
 * Docker-Daemon nicht; Pull und Neuerstellung übernimmt Watchtower.
 */
function e3dcDockerTriggerWatchtowerUpdate() {
    if (!e3dcDockerWatchtowerConfigured()) {
        return [
            'success' => false,
            'docker' => true,
            'watchtower' => false,
            'status' => 'not_configured',
            'message' => e3dcDockerHostUpdateMessage(),
            'commands' => e3dcDockerHostUpdateCommandText(),
        ];
    }
    $client = e3dcDockerWatchtowerClientPath();
    if ($client === '') {
        return [
            'success' => false,
            'docker' => true,
            'watchtower' => true,
            'status' => 'client_missing',
            'message' => "Der Watchtower-Client fehlt im Produktbaum. Auf dem Docker-Host ausführen:\n\n" . e3dcDockerHostUpdateCommandText(),
            'commands' => e3dcDockerHostUpdateCommandText(),
        ];
    }
    $process = e3dcRunArgvProcess(
        ['/usr/bin/python3', '-I', '-B', $client, 'trigger', '--reason', 'webui'],
        30.0,
        ['max_output_bytes' => 8192]
    );
    $decoded = json_decode(trim((string)($process['stdout'] ?? '')), true);
    if (!is_array($decoded) || !isset($decoded['status'])) {
        $detail = trim((string)($process['stderr'] ?? '')) ?: trim((string)($process['error'] ?? ''));
        return [
            'success' => false,
            'docker' => true,
            'watchtower' => true,
            'status' => 'client_error',
            'message' => 'Watchtower-Signal lieferte keine gültige Antwort.'
                . ($detail !== '' ? "\n" . $detail : '')
                . "\n\nAlternativ auf dem Docker-Host ausführen:\n\n" . e3dcDockerHostUpdateCommandText(),
            'commands' => e3dcDockerHostUpdateCommandText(),
        ];
    }
    $status = (string)$decoded['status'];
    $message = (string)($decoded['message'] ?? '');
    if (!empty($decoded['success'])) {
        return [
            'success' => true,
            'docker' => true,
            'watchtower' => true,
            'status' => $status,
            'current_version' => readInstalledVersion(),
            'message' => 'Update angestoßen. ' . $message,
        ];
    }
    $hint = $status === 'unreachable'
        ? "\n\nWatchtower starten (Compose-Ordner auf dem Docker-Host):\n\nsudo docker compose --profile auto-update up -d watchtower\n\nOder direkt aktualisieren:\n\n" . e3dcDockerHostUpdateCommandText()
        : ($status === 'busy' ? '' : "\n\nAlternativ auf dem Docker-Host ausführen:\n\n" . e3dcDockerHostUpdateCommandText());
    return [
        'success' => false,
        'docker' => true,
        'watchtower' => true,
        'status' => $status,
        'message' => $message . $hint,
        'commands' => e3dcDockerHostUpdateCommandText(),
    ];
}

function e3dcDockerReleaseCommandText($tag) {
    $tag = e3dcNormalizeReleaseTag($tag);
    if (!$tag) return '';
    return implode("\n", [
        '(',
        'set -euo pipefail',
        'TAG=' . $tag,
        'cd "${E3DC_DOCKER_PATH:?E3DC_DOCKER_PATH auf den Compose-Pfad setzen}"',
        'BACKUP="e3dc-data-$(date +%Y%m%d-%H%M%S).tgz"',
        'sudo docker compose exec -T e3dc-control tar czf - -C /var/www/html/data . > "$BACKUP"',
        'test -s "$BACKUP"',
        'if [ -f ./docker_compose_update.py ]; then E3DC_DOCKER_HELPER=./docker_compose_update.py;',
        'elif [ -f ./Installer/docker_compose_update.py ]; then E3DC_DOCKER_HELPER=./Installer/docker_compose_update.py;',
        'else echo "docker_compose_update.py fehlt; aktuellen Release-Verwaltungsbaum bereitstellen." >&2; exit 2; fi',
        'HELPER_ARGS=(--compose-dir . --sudo --image-tag "$TAG")',
        'if [ "$TAG" = "v5.3.2b" ]; then',
        '  HELPER_ARGS+=(--legacy-no-healthcheck-version 5.3.2b)',
        'fi',
        'sudo python3 "$E3DC_DOCKER_HELPER" "${HELPER_ARGS[@]}"',
        'sudo docker compose logs --tail=80 e3dc-control',
        ')',
        '# Für einen dauerhaften Pin E3DC_IMAGE_TAG=' . $tag . ' in einer vorhandenen .env ergänzen.',
    ]);
}

function e3dcBuildReleaseRollbackOptions($dockerEnvironment = null) {
    $policy = e3dcReadUpdatePolicy();
    $isDocker = is_bool($dockerEnvironment) ? $dockerEnvironment : e3dcIsDockerEnvironment();
    $currentVersion = readInstalledVersion();
    if ($currentVersion === '' && !empty($policy['version'])) {
        $currentVersion = trim((string)$policy['version']);
    }
    $currentComparable = e3dcReleaseVersionValue($currentVersion);
    $stableTag = e3dcNormalizeReleaseTag($policy['stable_release'] ?? ($policy['version'] ?? ''));

    $rawReleases = $policy['rollback_releases'] ?? [];
    if (!is_array($rawReleases)) $rawReleases = [];
    $releases = [];
    $seen = [];
    foreach ($rawReleases as $entry) {
        if (!is_array($entry)) continue;
        $tag = e3dcNormalizeReleaseTag($entry['tag'] ?? ($entry['version'] ?? ''));
        if (!$tag || isset($seen[$tag])) continue;
        $bareMetalSupported = (($entry['bare_metal_supported'] ?? null) === true);
        $dockerSupported = (($entry['docker_supported'] ?? null) === true);
        if (($isDocker && !$dockerSupported) || (!$isDocker && !$bareMetalSupported)) continue;
        $seen[$tag] = true;
        $version = e3dcReleaseVersionValue($entry['version'] ?? $tag);
        $isStable = !empty($entry['stable']) || ($stableTag && $tag === $stableTag);
        $versionDelta = ($currentComparable !== '') ? e3dcCompareReleaseVersions($version, $currentComparable) : 0;
        $isCurrent = ($currentComparable !== '' && $versionDelta === 0);
        $isDowngrade = ($currentComparable !== '' && $versionDelta < 0);
        $image = trim((string)($entry['docker_image'] ?? ('ghcr.io/a9xxx/install-e3dc-control:' . $tag)));
        $releases[] = [
            'version' => $version,
            'tag' => $tag,
            'label' => trim((string)($entry['label'] ?? ($tag . ($isStable ? ' Stable' : '')))),
            'release_date' => trim((string)($entry['release_date'] ?? '')),
            'stable' => $isStable,
            'current' => $isCurrent,
            'downgrade' => $isDowngrade,
            'bare_metal_supported' => $bareMetalSupported,
            'docker_supported' => $dockerSupported,
            'docker_image' => $image,
            'notes' => trim((string)($entry['notes'] ?? '')),
            'docker_commands' => $dockerSupported ? e3dcDockerReleaseCommandText($tag) : '',
            'bare_metal_summary' => $bareMetalSupported
                ? "Für einen Bare-Metal-Rückfall das geprüfte Backup über die administrative Konsole wiederherstellen."
                : '',
        ];
    }

    usort($releases, function($a, $b) {
        return e3dcCompareReleaseVersions($b['version'], $a['version']);
    });

    return [
        'success' => true,
        'docker' => $isDocker,
        'current_version' => $currentVersion,
        'stable_release' => $stableTag,
        'empty_message' => $isDocker
            ? 'Für Docker ist keine validierte Rückfallversion hinterlegt.'
            : 'Für Bare Metal ist derzeit kein sicher finalisierbarer Programm-Rückfall freigegeben. Verifizierte Datei-Backups bleiben davon unberührt.',
        'releases' => $releases,
    ];
}

function e3dcFindInstallerMainAndWrapper() {
    $paths = getInstallPaths();
    if (empty($paths['valid'])) return null;
    $candidates = [rtrim($paths['install_path'], '/') . '/installer_main.py'];
    foreach ($candidates as $candidate) {
        if (file_exists($candidate)) {
            $installerMain = realpath($candidate);
            $repoDir = dirname($installerMain);
            return [
                'installer_main' => $installerMain,
                'repo_dir' => $repoDir,
                'wrapper' => $repoDir . '/Installer/installer_wrapper.sh',
            ];
        }
    }
    return null;
}

/**
 * Der frühere gemeinsame sudo-Einstieg für Installer, Reparatur und Rückfall
 * ist zu breit und bleibt deaktiviert. Das reguläre Self-Update besitzt einen
 * getrennten argumentlosen root-eigenen Launcher und nutzt dieses Gate nicht.
 */
function e3dcPrivilegedInstallerWebActionsEnabled() {
    return false;
}

function e3dcPrivilegedInstallerWebBlockMessage($operation) {
    $label = trim((string)$operation);
    if ($label === '') $label = 'Diese Aktion';
    return $label . ' ist im Web aus Sicherheitsgründen deaktiviert. '
         . 'Bitte dafür weiterhin eine administrative Konsole verwenden.';
}

function e3dcResolveGitObjectId($repoDir, $objectSpec) {
    $repoDir = (string)$repoDir;
    $objectSpec = (string)$objectSpec;
    if ($repoDir === '' || $objectSpec === '') return null;
    $git = '/usr/bin/git';
    if (!is_file($git) || !is_executable($git)) return null;
    $process = e3dcRunArgvProcess(
        [
            $git,
            '-c',
            'safe.directory=' . $repoDir,
            '-C',
            $repoDir,
            'rev-parse',
            '--verify',
            $objectSpec,
        ],
        10.0,
        ['max_output_bytes' => 4096]
    );
    $value = strtolower(trim((string)($process['stdout'] ?? '')));
    return (!empty($process['success'])
        && (int)($process['exit_code'] ?? 1) === 0
        && preg_match('/^[0-9a-f]{40}$/', $value))
        ? $value
        : null;
}

function e3dcInspectInstallerWrapper($wrapper) {
    $wrapper = (string)$wrapper;
    $result = [
        'ok' => false,
        'path' => $wrapper,
        'status' => 'missing',
        'repairable' => true,
    ];
    if ($wrapper === '') {
        return $result;
    }

    clearstatcache(true, $wrapper);
    if (is_link($wrapper)) {
        $result['status'] = 'symlink';
        $result['repairable'] = false;
        return $result;
    }
    $metadata = @lstat($wrapper);
    if ($metadata === false) {
        return $result;
    }
    $result['nlink'] = (int)($metadata['nlink'] ?? 0);
    $result['mode'] = (int)($metadata['mode'] ?? 0);
    $result['dev'] = (int)($metadata['dev'] ?? -1);
    $result['ino'] = (int)($metadata['ino'] ?? -1);
    $result['uid'] = (int)($metadata['uid'] ?? -1);
    $result['gid'] = (int)($metadata['gid'] ?? -1);
    $result['size'] = (int)($metadata['size'] ?? -1);
    $result['mtime'] = (int)($metadata['mtime'] ?? -1);
    $result['ctime'] = (int)($metadata['ctime'] ?? -1);
    if (($result['mode'] & 0170000) !== 0100000) {
        $result['status'] = 'not_regular';
        $result['repairable'] = false;
        return $result;
    }
    if ($result['nlink'] !== 1) {
        $result['status'] = 'hardlink';
        $result['repairable'] = false;
        return $result;
    }

    $repoDir = realpath(dirname(dirname($wrapper)));
    $wrapperParent = realpath(dirname($wrapper));
    if ($repoDir === false || $wrapperParent === false
        || $wrapperParent !== $repoDir . '/Installer'
        || basename($wrapper) !== 'installer_wrapper.sh') {
        $result['status'] = 'unbound_path';
        $result['repairable'] = false;
        return $result;
    }
    $head = e3dcResolveGitObjectId($repoDir, 'HEAD^{commit}');
    $blob = $head ? e3dcResolveGitObjectId($repoDir, $head . ':Installer/installer_wrapper.sh') : null;
    if ($head === null || $blob === null) {
        $result['status'] = 'head_unbound';
        $result['repairable'] = false;
        return $result;
    }
    $result['head'] = $head;

    $handle = @fopen($wrapper, 'rb');
    if ($handle === false) {
        $result['status'] = 'not_readable';
        $result['repairable'] = false;
        return $result;
    }
    $openedBefore = @fstat($handle);
    $actual = (string)@stream_get_contents($handle);
    $openedAfter = @fstat($handle);
    @fclose($handle);
    if (!is_array($openedBefore) || !is_array($openedAfter)
        || ($metadata['dev'] ?? null) !== ($openedBefore['dev'] ?? null)
        || ($metadata['ino'] ?? null) !== ($openedBefore['ino'] ?? null)
        || ($metadata['mode'] ?? null) !== ($openedBefore['mode'] ?? null)
        || ($metadata['nlink'] ?? null) !== ($openedBefore['nlink'] ?? null)
        || ($metadata['uid'] ?? null) !== ($openedBefore['uid'] ?? null)
        || ($metadata['gid'] ?? null) !== ($openedBefore['gid'] ?? null)
        || ($metadata['size'] ?? null) !== ($openedBefore['size'] ?? null)
        || ($metadata['mtime'] ?? null) !== ($openedBefore['mtime'] ?? null)
        || ($metadata['ctime'] ?? null) !== ($openedBefore['ctime'] ?? null)
        || (($openedBefore['mode'] ?? 0) & 0170000) !== 0100000
        || ($openedBefore['dev'] ?? null) !== ($openedAfter['dev'] ?? null)
        || ($openedBefore['ino'] ?? null) !== ($openedAfter['ino'] ?? null)
        || ($openedBefore['mode'] ?? null) !== ($openedAfter['mode'] ?? null)
        || ($openedBefore['uid'] ?? null) !== ($openedAfter['uid'] ?? null)
        || ($openedBefore['gid'] ?? null) !== ($openedAfter['gid'] ?? null)
        || ($openedBefore['size'] ?? null) !== ($openedAfter['size'] ?? null)
        || ($openedBefore['mtime'] ?? null) !== ($openedAfter['mtime'] ?? null)
        || ($openedBefore['ctime'] ?? null) !== ($openedAfter['ctime'] ?? null)
        || (int)($openedBefore['nlink'] ?? 0) !== 1) {
        $result['status'] = 'read_drift';
        $result['repairable'] = false;
        return $result;
    }

    $actualBlob = sha1('blob ' . strlen($actual) . "\0" . $actual);
    $result['actual_sha256'] = hash('sha256', $actual);
    if (!hash_equals($blob, $actualBlob)) {
        $normalized = str_replace("\r\n", "\n", $actual);
        $normalizedBlob = sha1('blob ' . strlen($normalized) . "\0" . $normalized);
        if (strpos($actual, "\r\n") !== false && hash_equals($blob, $normalizedBlob)) {
            $result['status'] = 'crlf_shebang';
            return $result;
        }
        $result['status'] = 'content_drift';
        $result['repairable'] = false;
        return $result;
    }
    if (($result['mode'] & 0777) !== 0755) {
        $result['status'] = 'invalid_mode';
        return $result;
    }
    if (substr($actual, 0, 12) !== "#!/bin/bash\n") {
        $result['status'] = 'invalid_shebang';
        $result['repairable'] = false;
        return $result;
    }
    if (substr($actual, 0, 13) === "#!/bin/bash\r\n") {
        $result['status'] = 'crlf_shebang';
        return $result;
    }

    $result['ok'] = true;
    $result['status'] = 'ok';
    $result['repairable'] = false;
    return $result;
}

function e3dcServiceWrapperContract($repoDir) {
    $path = '/etc/e3dc-control/module_installer_contract.json';
    // Eltern von außen nach innen prüfen: Unlesbarkeit ist kein Altbestand.
    $parents = [];
    $parent = dirname($path);
    while (true) {
        $parents[] = $parent;
        if ($parent === '/') break;
        $parent = dirname($parent);
    }
    $parentState = [];
    $parentKeys = ['dev', 'ino', 'mode', 'uid', 'gid'];
    $parentsStable = static function () use (&$parentState, $parentKeys) {
        foreach ($parentState as $directory => $before) {
            clearstatcache(true, $directory);
            $after = @lstat($directory);
            foreach ($parentKeys as $key) {
                if (!is_array($after) || $before[$key] !== $after[$key]) return false;
            }
        }
        return true;
    };
    // PHP liefert zu lstat kein errno: Nur eine stabile, sichere und lesbare
    // Elternkette plus fehlender Verzeichniseintrag belegt Abwesenheit.
    $absenceStatus = static function ($candidate) use (&$parentState, $parentsStable) {
        $directory = dirname($candidate);
        if (!isset($parentState[$directory]) || !is_readable($directory)
            || !is_executable($directory)) return 'contract_unreadable';
        $entries = @scandir($directory);
        if (!is_array($entries) || in_array(basename($candidate), $entries, true)) {
            return 'contract_unreadable';
        }
        if (!$parentsStable()) return 'contract_read_drift';
        // Abwesenheit erst am Ende bestätigen: Ein neuer Eintrag ändert die
        // gebundenen Elternmetadaten nicht zwingend.
        clearstatcache(true, $candidate);
        $named = @lstat($candidate);
        $entries = @scandir($directory);
        if (!is_array($entries)) return 'contract_unreadable';
        if ($named !== false || in_array(basename($candidate), $entries, true)) return 'present';
        return 'missing';
    };
    foreach (array_reverse($parents) as $parent) {
        clearstatcache(true, $parent);
        $meta = @lstat($parent);
        if ($meta === false) {
            $status = $absenceStatus($parent);
            if ($status !== 'present') return ['status' => $status];
            clearstatcache(true, $parent);
            $meta = @lstat($parent);
            if ($meta === false) return ['status' => 'contract_unreadable'];
        }
        if (($meta['mode'] & 0170000) !== 0040000
            || $meta['uid'] !== 0 || $meta['gid'] !== 0 || ($meta['mode'] & 0022) !== 0) {
            return ['status' => 'contract_unsafe_path'];
        }
        if (!is_executable($parent)) return ['status' => 'contract_unreadable'];
        $parentState[$parent] = $meta;
    }
    clearstatcache(true, $path);
    $before = @lstat($path);
    if ($before === false) {
        $status = $absenceStatus($path);
        if ($status !== 'present') return ['status' => $status];
        clearstatcache(true, $path);
        $before = @lstat($path);
        if ($before === false) return ['status' => 'contract_unreadable'];
    }
    if (($before['mode'] & 0170000) !== 0100000 || $before['nlink'] !== 1
        || $before['uid'] !== 0 || $before['gid'] !== 0 || ($before['mode'] & 07777) !== 0644
        || $before['size'] <= 0 || $before['size'] > 1048576) {
        return ['status' => 'contract_unsafe_file'];
    }
    $handle = @fopen($path, 'rb');
    if ($handle === false) return ['status' => 'contract_unreadable'];
    $opened = @fstat($handle);
    $bytes = @stream_get_contents($handle, 1048577);
    $after = @fstat($handle);
    @fclose($handle);
    clearstatcache(true, $path);
    $named = @lstat($path);
    foreach (['dev', 'ino', 'mode', 'nlink', 'uid', 'gid', 'size', 'mtime', 'ctime'] as $key) {
        if (!is_array($opened) || !is_array($after) || !is_array($named)
            || $before[$key] !== $opened[$key] || $opened[$key] !== $after[$key]
            || $after[$key] !== $named[$key]) return ['status' => 'contract_read_drift'];
    }
    if (!$parentsStable()) return ['status' => 'contract_read_drift'];
    $contract = is_string($bytes) && strlen($bytes) <= 1048576 ? json_decode($bytes, true) : null;
    // Nach erfolgreicher Syntaxprüfung echte JSON-Token durchlaufen. String-
    // Escapes und Unicode-Schlüssel werden mit dem JSON-Decoder aufgelöst;
    // Satzzeichen in Stringwerten beeinflussen den Objektstapel nicht.
    if (is_array($contract)) {
        $objects = [];
        $length = strlen($bytes);
        for ($i = 0; $i < $length; $i++) {
            $token = $bytes[$i];
            if ($token === '"') {
                $start = $i++;
                while ($i < $length) {
                    if ($bytes[$i] === '\\') { $i += 2; continue; }
                    if ($bytes[$i] === '"') break;
                    $i++;
                }
                $top = count($objects) - 1;
                if ($top >= 0 && $objects[$top]['key']) {
                    $key = "\0" . json_decode(substr($bytes, $start, $i - $start + 1));
                    if (isset($objects[$top]['seen'][$key])) return ['status' => 'contract_invalid'];
                    $objects[$top]['seen'][$key] = true;
                    $objects[$top]['key'] = false;
                }
            } elseif ($token === '{' || $token === '[') {
                $objects[] = ['object' => $token === '{', 'key' => $token === '{', 'seen' => []];
            } elseif ($token === '}' || $token === ']') {
                array_pop($objects);
            } elseif ($token === ',' && count($objects) > 0) {
                $top = count($objects) - 1;
                $objects[$top]['key'] = $objects[$top]['object'];
            }
        }
    }
    if (!is_array($contract) || ($contract['schema'] ?? null) !== 'e3dc_module_installer_v1'
        || !is_string($contract['commit'] ?? null) || !preg_match('/^[0-9a-f]{40}$/D', $contract['commit'])
        || ($contract['install_root'] ?? null) !== $repoDir
        || !is_array($contract['files'] ?? null)
        || !is_string($contract['files']['Installer/service_wrapper.sh'] ?? null)
        || !preg_match('/^[0-9a-f]{64}$/D', $contract['files']['Installer/service_wrapper.sh'])) {
        return ['status' => 'contract_invalid'];
    }
    return ['status' => 'ok', 'sha256' => $contract['files']['Installer/service_wrapper.sh'],
        'commit' => $contract['commit']];
}

function e3dcInspectServiceWrapper($wrapper) {
    $wrapper = (string)$wrapper;
    $result = [
        'ok' => false,
        'path' => $wrapper,
        'status' => 'missing',
    ];
    if ($wrapper === '' || is_link($wrapper)) {
        if ($wrapper !== '' && is_link($wrapper)) $result['status'] = 'symlink';
        return $result;
    }

    $paths = getInstallPaths();
    if (empty($paths['valid']) || empty($paths['install_path']) || empty($paths['install_user'])) {
        $result['status'] = 'install_context_unbound';
        return $result;
    }
    $repoDir = rtrim((string)$paths['install_path'], '/');
    $installerDir = $repoDir . '/Installer';
    $expected = '/usr/local/sbin/e3dc-service-control';
    if ($wrapper !== $expected
        || realpath($repoDir) !== $repoDir
        || realpath($installerDir) !== $installerDir
        || realpath($wrapper) !== $wrapper
        || is_link($repoDir)
        || is_link($installerDir)) {
        $result['status'] = 'unbound_path';
        return $result;
    }

    if (!function_exists('posix_getpwnam') || !function_exists('posix_getgrnam')) {
        $result['status'] = 'identity_unavailable';
        return $result;
    }
    foreach (['/usr/local', '/usr/local/sbin'] as $directory) {
        $directoryMeta = @lstat($directory);
        if (!is_array($directoryMeta)
            || (($directoryMeta['mode'] ?? 0) & 0170000) !== 0040000
            || (int)($directoryMeta['uid'] ?? -1) !== 0
            || (int)($directoryMeta['gid'] ?? -1) !== 0
            || (((int)($directoryMeta['mode'] ?? 0)) & 0022) !== 0) {
            $result['status'] = 'unsafe_path_permissions';
            return $result;
        }
    }

    clearstatcache(true, $wrapper);
    $metadata = @lstat($wrapper);
    if (!is_array($metadata)
        || (($metadata['mode'] ?? 0) & 0170000) !== 0100000
        || (int)($metadata['nlink'] ?? 0) !== 1) {
        $result['status'] = 'unsafe_file_type';
        return $result;
    }
    if ((int)($metadata['uid'] ?? -1) !== 0
        || (int)($metadata['gid'] ?? -1) !== 0
        || (((int)($metadata['mode'] ?? 0)) & 0777) !== 0755) {
        $result['status'] = 'unsafe_file_permissions';
        return $result;
    }

    $contract = e3dcServiceWrapperContract($repoDir);
    $head = null;
    $blob = null;
    if ($contract['status'] === 'missing') {
        $head = e3dcResolveGitObjectId($repoDir, 'HEAD^{commit}');
        $blob = $head ? e3dcResolveGitObjectId($repoDir, $head . ':Installer/service_wrapper.sh') : null;
        if ($head === null || $blob === null) {
            $result['status'] = 'head_unbound';
            return $result;
        }
    } elseif ($contract['status'] !== 'ok') {
        $result['status'] = $contract['status'];
        return $result;
    }

    $handle = @fopen($wrapper, 'rb');
    if ($handle === false) {
        $result['status'] = 'not_readable';
        return $result;
    }
    $openedBefore = @fstat($handle);
    $actual = (string)@stream_get_contents($handle);
    $openedAfter = @fstat($handle);
    @fclose($handle);
    clearstatcache(true, $wrapper);
    $pathAfter = @lstat($wrapper);
    foreach (['dev', 'ino', 'mode', 'nlink', 'uid', 'gid', 'size', 'mtime', 'ctime'] as $key) {
        if (!is_array($openedBefore)
            || !is_array($openedAfter)
            || !is_array($pathAfter)
            || ($metadata[$key] ?? null) !== ($openedBefore[$key] ?? null)
            || ($openedBefore[$key] ?? null) !== ($openedAfter[$key] ?? null)
            || ($openedAfter[$key] ?? null) !== ($pathAfter[$key] ?? null)) {
            $result['status'] = 'read_drift';
            return $result;
        }
    }

    $actualBlob = sha1('blob ' . strlen($actual) . "\0" . $actual);
    $digestMatches = $contract['status'] === 'ok'
        ? hash_equals($contract['sha256'], hash('sha256', $actual))
        : hash_equals($blob, $actualBlob);
    if (!$digestMatches
        || substr($actual, 0, 12) !== "#!/bin/bash\n"
        || strpos($actual, "\r") !== false) {
        $result['status'] = $contract['status'] === 'ok' ? 'contract_content_drift' : 'content_drift';
        return $result;
    }

    $result['ok'] = true;
    $result['status'] = 'ok';
    $result['head'] = $head;
    $result['contract_commit'] = $contract['commit'] ?? null;
    $result['actual_sha256'] = hash('sha256', $actual);
    $result['dev'] = (int)$metadata['dev'];
    $result['ino'] = (int)$metadata['ino'];
    return $result;
}

function e3dcInspectWebUpdateLauncher() {
    $launcher = '/usr/local/sbin/e3dc-web-update-launcher';
    $requiredContract = 'e3dc-download-bootstrap-v2';
    $requiredDriftFeature = 'e3dc-update-drift-confirm-v1';
    $result = ['ok' => false, 'path' => $launcher, 'status' => 'missing'];
    if (realpath($launcher) !== $launcher || is_link($launcher)) {
        $result['status'] = 'unbound_path';
        return $result;
    }
    foreach (['/', '/usr', '/usr/local', '/usr/local/sbin'] as $directory) {
        $metadata = @lstat($directory);
        if (!is_array($metadata)
            || (($metadata['mode'] ?? 0) & 0170000) !== 0040000
            || (int)($metadata['uid'] ?? -1) !== 0
            || (((int)($metadata['mode'] ?? 0)) & 0022) !== 0) {
            $result['status'] = 'unsafe_path_permissions';
            return $result;
        }
    }
    $metadata = @lstat($launcher);
    if (!is_array($metadata)
        || (($metadata['mode'] ?? 0) & 0170000) !== 0100000
        || (int)($metadata['nlink'] ?? 0) !== 1) {
        $result['status'] = 'unsafe_file_type';
        return $result;
    }
    $launcherMode = (int)($metadata['mode'] ?? 0);
    if ((int)($metadata['uid'] ?? -1) !== 0
        || ($launcherMode & 0022) !== 0
        || ($launcherMode & 0111) === 0) {
        $result['status'] = 'unsafe_file_permissions';
        return $result;
    }
    $handle = @fopen($launcher, 'rb');
    if ($handle === false) {
        clearstatcache(true, $launcher);
        $pathAfter = @lstat($launcher);
        foreach (['dev', 'ino', 'mode', 'nlink', 'uid', 'gid', 'size', 'mtime', 'ctime'] as $key) {
            if (!is_array($pathAfter)
                || ($metadata[$key] ?? null) !== ($pathAfter[$key] ?? null)) {
                $result['status'] = 'read_drift';
                return $result;
            }
        }
        $result['status'] = 'not_readable';
        return $result;
    }
    $openedBefore = @fstat($handle);
    $actual = @stream_get_contents($handle, 131073);
    $openedAfter = @fstat($handle);
    @fclose($handle);
    $pathAfter = @lstat($launcher);
    foreach (['dev', 'ino', 'mode', 'nlink', 'uid', 'gid', 'size', 'mtime', 'ctime'] as $key) {
        if (!is_array($openedBefore) || !is_array($openedAfter) || !is_array($pathAfter)
            || ($metadata[$key] ?? null) !== ($openedBefore[$key] ?? null)
            || ($openedBefore[$key] ?? null) !== ($openedAfter[$key] ?? null)
            || ($openedAfter[$key] ?? null) !== ($pathAfter[$key] ?? null)) {
            $result['status'] = 'read_drift';
            return $result;
        }
    }
    if (!is_string($actual)
        || substr($actual, 0, 12) !== "#!/bin/bash\n"
        || substr_count($actual, $requiredContract) !== 1
        || substr_count($actual, $requiredDriftFeature) !== 1) {
        $result['status'] = 'outdated_contract';
        return $result;
    }
    $result['ok'] = true;
    $result['status'] = 'ok';
    $result['inspection'] = 'stable_read';
    if (is_string($actual)) {
        $result['actual_sha256'] = hash('sha256', $actual);
    }
    $result['dev'] = (int)$metadata['dev'];
    $result['ino'] = (int)$metadata['ino'];
    return $result;
}

function e3dcInstallerWrapperIssueText($inspection) {
    $status = (string)($inspection['status'] ?? 'unknown');
    $messages = [
        'missing' => 'der Installer-Wrapper fehlt',
        'crlf_shebang' => 'der Installer-Wrapper hat Windows-Zeilenenden in der Shebang und kann deshalb vom Linux-Kernel nicht gestartet werden',
        'symlink' => 'der Installer-Wrapper ist ein Symlink und wird aus Sicherheitsgründen nicht automatisch verwendet',
        'hardlink' => 'der Installer-Wrapper hat mehrere Hardlinks und wird aus Sicherheitsgründen nicht automatisch verwendet',
        'not_regular' => 'der Installer-Wrapper ist keine reguläre Datei',
        'not_readable' => 'der Installer-Wrapper ist für den Webserver nicht lesbar',
        'invalid_shebang' => 'der Installer-Wrapper hat eine ungültige Shebang oder unbekannte Zeilenenden',
        'invalid_mode' => 'der Installer-Wrapper ist nicht mit dem freigegebenen Modus 0755 ausführbar',
        'content_drift' => 'der Installer-Wrapper weicht inhaltlich vom gebundenen Git-HEAD ab',
        'head_unbound' => 'der Installer-Wrapper konnte nicht an den lokalen Git-HEAD gebunden werden',
        'unbound_path' => 'der Installer-Wrapper liegt nicht am gebundenen Release-Pfad',
        'read_drift' => 'der Installer-Wrapper änderte sich während der Prüfung',
    ];
    return $messages[$status] ?? 'der Installer-Wrapper konnte nicht sicher geprüft werden';
}

function e3dcInstallerPrivilegeFailureMessage($operation, $baseDir, $wrapperInspection, $responses = []) {
    $operation = trim((string)$operation);
    $baseDir = rtrim((string)$baseDir, '/');
    $fixCmd = 'cd ' . escapeshellarg($baseDir) . ' && sudo python3 installer_main.py --fix-permissions';
    $responseText = implode("\n\n", array_filter((array)$responses));
    $cannotStart = ($operation === 'Web-Update')
        ? 'Web-Update kann nicht starten'
        : $operation . ' kann nicht starten';

    if (empty($wrapperInspection['ok'])) {
        $reason = e3dcInstallerWrapperIssueText($wrapperInspection);
        if (!empty($wrapperInspection['repairable'])) {
            $message = $cannotStart . ", weil " . $reason . ".\n"
                     . "Bitte einmal per SSH reparieren:\n" . $fixCmd;
        } else {
            $message = $cannotStart . ", weil " . $reason . ".\n"
                     . "Die automatische Ersetzung bleibt fail-closed gesperrt. Bitte den Wrapper gegen den freigegebenen Release-Stand prüfen.";
        }
    } else {
        $message = $cannotStart . ", weil die passwortlose sudo-Freigabe für den geprüften Installer-Wrapper fehlt.\n"
                 . "Bitte einmal per SSH ausführen:\n" . $fixCmd;
    }
    if ($responseText !== '') {
        $message .= "\n\nAntwort:\n" . $responseText;
    }
    return $message;
}

function handleReleaseRollback() {
    if (isset($_GET['action']) && $_GET['action'] === 'release_rollback_options') {
        requireWebAuth(true);
        header('Cache-Control: no-cache, no-store, must-revalidate');
        header('Content-Type: application/json');
        echo json_encode(e3dcBuildReleaseRollbackOptions());
        exit;
    }

    if (isset($_GET['action']) && $_GET['action'] === 'run_release_rollback') {
        header('Cache-Control: no-cache, no-store, must-revalidate');
        header('Content-Type: application/json');

        $mode = (string)($_GET['mode'] ?? $_POST['mode'] ?? '');
        $logFile = '/var/www/html/logs/release_rollback.log';
        $pidFile = '/var/www/html/tmp/release_rollback.pid';

        if ($mode === 'poll') {
            requireWebAuth(true);
            $log = file_exists($logFile) ? (string)@file_get_contents($logFile) : 'Status: Warte auf Start...';
            $running = false;
            if (file_exists($pidFile)) {
                $pid = (int)trim((string)@file_get_contents($pidFile));
                if ($pid > 0 && file_exists("/proc/$pid")) $running = true; else @unlink($pidFile);
            }
            $flags = 0;
            if (defined('JSON_INVALID_UTF8_SUBSTITUTE')) $flags |= JSON_INVALID_UTF8_SUBSTITUTE;
            if (defined('JSON_PARTIAL_OUTPUT_ON_ERROR')) $flags |= JSON_PARTIAL_OUTPUT_ON_ERROR;
            echo json_encode(['running' => $running, 'log' => $log], $flags);
            exit;
        }
        if ($mode !== 'start') {
            http_response_code(400);
            echo json_encode(['status' => 'error', 'message' => 'Ungültiger Rückfallmodus.']);
            exit;
        }
        e3dcRequirePostMutation(true);
        if (!e3dcPrivilegedInstallerWebActionsEnabled()) {
            echo json_encode([
                'status' => 'error',
                'message' => e3dcPrivilegedInstallerWebBlockMessage('Release-Rückfall'),
            ]);
            exit;
        }

        $tag = e3dcNormalizeReleaseTag($_POST['tag'] ?? '');
        $confirm = isset($_POST['confirm']) && $_POST['confirm'] === '1';
        $options = e3dcBuildReleaseRollbackOptions();
        $allowed = false;
        foreach ($options['releases'] as $release) {
            if (($release['tag'] ?? '') === $tag) {
                $allowed = true;
                break;
            }
        }
        if (!$tag || !$allowed) {
            echo json_encode(['status' => 'error', 'message' => 'Release-Tag ist nicht in der validierten Rückfallliste.']);
            exit;
        }
        if (!$confirm) {
            echo json_encode(['status' => 'error', 'message' => 'Rückfall erfordert Nutzerbestätigung.']);
            exit;
        }
        if (e3dcIsDockerEnvironment()) {
            echo json_encode([
                'status' => 'docker',
                'message' => 'Docker-Rückfall wird nicht im Container ausgeführt.',
                'commands' => e3dcDockerReleaseCommandText($tag),
            ]);
            exit;
        }

        if (file_exists($pidFile)) {
            $pid = (int)trim((string)@file_get_contents($pidFile));
            if ($pid > 0 && file_exists("/proc/$pid")) {
                echo json_encode(['status' => 'running', 'message' => 'Rückfall läuft bereits.']);
                exit;
            }
            @unlink($pidFile);
        }

        $install = e3dcFindInstallerMainAndWrapper();
        if (!$install || empty($install['installer_main'])) {
            echo json_encode(['status' => 'error', 'message' => 'Installer nicht gefunden.']);
            exit;
        }

        @file_put_contents($logFile, "=== RELEASE-RUECKFALL START: $tag ===\n");
        @chmod($logFile, 0666);
        $wrapper = $install['wrapper'];
        $repoDir = $install['repo_dir'];
        $wrapperInspection = e3dcInspectInstallerWrapper($wrapper);
        $attempts = [];
        if ($wrapper && !empty($wrapperInspection['ok'])) {
            $attempts[] = [
                'label' => 'installer_wrapper.sh',
                'preflight' => 'sudo -n ' . escapeshellarg($wrapper) . ' check',
                'run' => 'sudo -n ' . escapeshellarg($wrapper) . ' install_release ' . escapeshellarg($tag),
            ];
        }
        $attempts[] = [
            'label' => 'installer_main.py direkt',
            'preflight' => 'sudo -n /usr/bin/python3 -I -B -u ' . escapeshellarg($install['installer_main']) . ' --check',
            'run' => 'sudo -n /usr/bin/python3 -I -B -u ' . escapeshellarg($install['installer_main']) . ' --install-release-tag ' . escapeshellarg($tag),
        ];

        $cmd = '';
        $sudoErrors = [];
        foreach ($attempts as $attempt) {
            $out = [];
            exec($attempt['preflight'] . ' 2>&1', $out, $ret);
            if ($ret === 0) {
                $cmd = $attempt['run'];
                $sudoErrors[] = $attempt['label'] . ': OK';
                break;
            }
            $sudoErrors[] = $attempt['label'] . " fehlgeschlagen:\n" . implode("\n", $out);
        }
        if ($cmd === '') {
            $msg = e3dcInstallerPrivilegeFailureMessage('Release-Rückfall', $repoDir, $wrapperInspection, $sudoErrors);
            @file_put_contents($logFile, $msg . "\n", FILE_APPEND);
            echo json_encode(['status' => 'error', 'message' => $msg]);
            exit;
        }

        @file_put_contents($logFile, "Start-Befehl: $cmd\n--------------------------------\n", FILE_APPEND);
        $pid = exec(sprintf('nohup %s >> %s 2>&1 & echo $!', $cmd, escapeshellarg($logFile)));
        if ($pid) {
            @file_put_contents($pidFile, $pid);
            @chmod($pidFile, 0666);
            echo json_encode(['status' => 'started', 'pid' => $pid]);
        } else {
            echo json_encode(['status' => 'error', 'message' => 'Konnte Release-Rückfall nicht starten.']);
        }
        exit;
    }
}

/**
 * Merkt sich die Update-Optionen aus der Web-UI.
 * Die eigentliche Aktualisierung läuft später über installer_main.py.
 */
function handleUpdatePreparation() {
    if (isset($_GET['action']) && $_GET['action'] === 'prepare_update') {
        e3dcRequirePostMutation(true);
        header('Content-Type: application/json');
        if (e3dcIsDockerEnvironment()) {
            echo json_encode([
                'success' => false,
                'docker' => true,
                'message' => e3dcDockerHostUpdateMessage(),
                'commands' => e3dcDockerHostUpdateCommandText(),
            ]);
            exit;
        }
        $force = isset($_POST['force']) && $_POST['force'] === 'true';
        $discard = isset($_POST['discard']) && $_POST['discard'] === 'true';
        $flagFile = '/var/www/html/ramdisk/e3dc_update_flags.json';
        file_put_contents($flagFile, json_encode(['force' => $force, 'discard' => $discard]));
        @chmod($flagFile, 0666);
        echo json_encode(['success' => true]);
        exit;
    }
}

/**
 * Vergleicht die installierte VERSION mit dem veröffentlichten Stable-Release.
 * Die Anzeige ist rein informativ und keine Voraussetzung für den Update-Start.
 */
function handleUpdateCheck() {
    if (isset($_GET['action']) && $_GET['action'] === 'check_update') {
        e3dcRequirePostMutation(true);
        header('Cache-Control: no-cache, no-store, must-revalidate');
        header('Pragma: no-cache');
        header('Expires: 0');
        header('Content-Type: application/json');

        if (e3dcIsDockerEnvironment()) {
            echo json_encode([
                'success' => true,
                'missing' => 0,
                'skipped' => true,
                'docker' => true,
                'message' => e3dcDockerHostUpdateMessage(),
                'commands' => e3dcDockerHostUpdateCommandText(),
            ]);
            exit;
        }

        $confData = loadE3dcConfig();
        $checkUpdates = $confData['config']['check_updates'] ?? '1';
        if ($checkUpdates === '0' && !isset($_GET['force_check'])) {
            echo json_encode(['success' => true, 'missing' => 0, 'skipped' => true]);
            exit;
        }

        $cacheFile = '/var/www/html/ramdisk/e3dc_update_status.json';
        if (!isset($_GET['force_check']) && file_exists($cacheFile) && (time() - filemtime($cacheFile) < 840)) {
            $cachedRaw = (string)file_get_contents($cacheFile);
            $cachedData = json_decode($cachedRaw, true);
            if (!is_array($cachedData) || empty($cachedData['updating'])) {
                echo $cachedRaw;
                exit;
            }
        }
        $result = e3dcStableUpdateCheck();
        file_put_contents($cacheFile, json_encode($result));
        @chmod($cacheFile, 0666);
        echo json_encode($result);
        exit;
    }
}

/**
 * Prüft den veröffentlichten Stable-Release für die Update-Anzeige.
 * Cache-Dauer: 30 Minuten; der eigentliche Update-Start bleibt davon unabhängig.
 */
function handleSelfUpdateCheck() {
    if (isset($_GET['action']) && $_GET['action'] === 'check_self_update') {
        e3dcRequirePostMutation(true);
        header('Cache-Control: no-cache, no-store, must-revalidate');
        header('Content-Type: application/json');

        $isDocker = e3dcIsDockerEnvironment();
        $cacheFile = '/var/www/html/ramdisk/e3dc_self_update_status.json';
        $forceCheck = isset($_GET['force']) || isset($_GET['force_check']);
        if (!$forceCheck && file_exists($cacheFile) && (time() - filemtime($cacheFile) < 1800)) {
            $cachedRaw = (string)file_get_contents($cacheFile);
            $cachedData = json_decode($cachedRaw, true);
            if (!is_array($cachedData) || empty($cachedData['updating'])) {
                echo $cachedRaw;
                exit;
            }
            // Ein Startmarker ist kein 30 Minuten gültiges Prüfergebnis.
            // Nach dem Start folgt deshalb wieder der normale Stable-Vergleich.
        }
        $result = e3dcStableUpdateCheck();
        if ($isDocker) {
            // Docker zeigt den Hinweis; ausgeführt wird der Wechsel von Watchtower
            // oder mit den Host-Befehlen, nie vom Container selbst.
            $result['docker'] = true;
            $result['watchtower'] = e3dcDockerWatchtowerConfigured();
            if (!$result['watchtower']) {
                $result['message'] = e3dcDockerHostUpdateMessage();
                $result['commands'] = e3dcDockerHostUpdateCommandText();
            }
        }
        file_put_contents($cacheFile, json_encode($result));
        @chmod($cacheFile, 0666);
        echo json_encode($result);
        exit;
    }

    if (isset($_GET['action']) && $_GET['action'] === 'installed_version') {
        requireWebAuth(true);
        header('Cache-Control: no-cache, no-store, must-revalidate');
        header('Content-Type: application/json');
        $version = readInstalledVersion();
        echo json_encode([
            'success' => $version !== '',
            'version' => $version,
            'docker' => e3dcIsDockerEnvironment(),
        ]);
        exit;
    }
}

/**
 * Führt das Installer-Update (Diagramme) aus.
 */
function e3dcSelfUpdateLogHasCanonicalSuccess($log) {
    return preg_match(
        '/(?:^|\R)\[OK\]\s+(?:self-update auf [0-9a-f]{40} abgeschlossen\.|'
        . 'Du bist auf dem neuesten Stand: [0-9a-f]{40}\.|'
        . 'Update abgeschlossen\.\s*\RVersion:\s*v?\d+\.\d+\.\d+[A-Za-z0-9._-]*)'
        . '\s*(?:\R|$)/i',
        (string)$log
    ) === 1;
}

function e3dcSelfUpdateLogHasTerminalFailure($log) {
    return preg_match(
        '/traceback|exception|critical|fatal|permission denied|'
        . '\[!\]\s+self-update fehlgeschlagen|self-update fehlgeschlagen:|'
        . '\[!\]\s+web-update fehlgeschlagen|'
        . 'REPAIR_REQUIRED|'
        . 'web-update kann nicht starten|konnte update-prozess nicht starten/i',
        (string)$log
    ) === 1;
}

function e3dcParseSelfUpdateRuntimeStatus($rawStatus) {
    $raw = trim((string)$rawStatus);
    $result = [
        'raw' => $raw,
        'phase' => 'unknown',
        'status' => 'unknown',
        'reason' => null,
        'exit_code' => null,
    ];
    if ($raw === '') {
        return $result;
    }

    if (preg_match('/^-?\d+$/', $raw)) {
        $exitCode = (int)$raw;
        $result['phase'] = 'finished';
        $result['status'] = ($exitCode === 0) ? 'success' : 'failed';
        $result['exit_code'] = $exitCode;
        return $result;
    }

    if (preg_match('/^start_failed:(-?\d+):([A-Za-z0-9_.-]{1,80})$/', $raw, $matches)) {
        $result['phase'] = 'start_failed';
        $result['status'] = 'start_failed';
        $result['reason'] = $matches[2];
        $result['exit_code'] = (int)$matches[1];
        return $result;
    }

    $structured = json_decode($raw, true);
    if (is_array($structured)) {
        foreach (['phase', 'status'] as $field) {
            $value = strtolower(trim((string)($structured[$field] ?? '')));
            if ($value !== '' && preg_match('/^[a-z0-9_.-]{1,80}$/', $value)) {
                $result[$field] = $value;
            }
        }
        $reason = trim((string)($structured['reason'] ?? ''));
        if ($reason !== '') {
            $result['reason'] = substr($reason, 0, 512);
        }
        $structuredExitCode = $structured['exit_code'] ?? null;
        if (is_int($structuredExitCode)
            || (is_string($structuredExitCode) && preg_match('/^-?\d+$/', $structuredExitCode))) {
            $result['exit_code'] = (int)$structuredExitCode;
        }
        if (is_int($result['exit_code'])) {
            $result['phase'] = 'finished';
            $result['status'] = ($result['exit_code'] === 0) ? 'success' : 'failed';
        } elseif ($result['phase'] === 'executing' || $result['status'] === 'executing') {
            $result['phase'] = 'executing';
            $result['status'] = 'executing';
        } elseif ($result['phase'] === 'start_failed' || $result['status'] === 'start_failed') {
            $result['phase'] = 'start_failed';
            $result['status'] = 'start_failed';
        }
        return $result;
    }

    if ($raw === 'launching' || $raw === 'running' || $raw === 'executing') {
        $result['phase'] = $raw;
        $result['status'] = $raw;
    } elseif ($raw === 'start_failed') {
        $result['phase'] = 'start_failed';
        $result['status'] = 'start_failed';
        $result['reason'] = 'unknown';
    }
    return $result;
}

function e3dcClassifySelfUpdateCompletion($running, $exitCode, $log, $phase = 'unknown', $status = 'unknown') {
    if ($running === true) {
        return 'running';
    }
    if (is_int($exitCode)) {
        return ($exitCode === 0) ? 'success' : 'failed';
    }
    if ($phase === 'executing' || $status === 'executing') {
        return 'executing';
    }
    if ($phase === 'start_failed' || $status === 'start_failed') {
        return 'failed';
    }
    if (e3dcSelfUpdateLogHasTerminalFailure($log)) {
        return 'failed';
    }
    if (e3dcSelfUpdateLogHasCanonicalSuccess($log)) {
        return 'success';
    }
    if ($phase === 'launching' || $status === 'launching') {
        return 'launching';
    }
    return 'unknown';
}

function e3dcCommunityBootstrapReleaseTag() {
    // RELEASE_MARKER: Beim Versionssprung gemeinsam mit VERSION/Release Notes aktualisieren.
    return 'v5.4.5a';
}

function e3dcCommunityBootstrapCommand() {
    $bootstrapReleaseTag = e3dcCommunityBootstrapReleaseTag();
    return 'bootstrap_file="$(mktemp)" && '
        . "curl -q -fsS --proto '=https' --tlsv1.2 "
        . '-o "$bootstrap_file" '
        . 'https://raw.githubusercontent.com/A9xxx/Install-E3DC-Control/'
        . $bootstrapReleaseTag
        . '/e3dc-update-bootstrap '
        . '&& sudo /bin/sh "$bootstrap_file"; rc=$?; '
        . 'rm -f -- "$bootstrap_file"; exit $rc';
}

function e3dcCommunityDriftBootstrapFallback() {
    $bootstrapReleaseTag = e3dcCommunityBootstrapReleaseTag();
    $download = 'bootstrap_file="$(mktemp)" && '
        . "curl -q -fsS --proto '=https' --tlsv1.2 "
        . '-o "$bootstrap_file" '
        . 'https://raw.githubusercontent.com/A9xxx/Install-E3DC-Control/'
        . $bootstrapReleaseTag
        . '/e3dc-update-bootstrap';
    return "Aktuellen Community-Bootstrap laden:\n"
        . $download
        . "\n\nNur prüfen (kein Backup, kein Update):\n"
        . 'sudo /bin/sh "$bootstrap_file" --check-local-drift-json'
        . "\n\nNur nach Prüfung und bewusster Bestätigung der exakt ausgegebenen Liste:\n"
        . "printf '%s\\n' '<confirmation_token>' | sudo /bin/sh \"\$bootstrap_file\" --confirm-local-drift"
        . "\n\nDanach die lokale Download-Datei entfernen:\n"
        . 'rm -f -- "$bootstrap_file"';
}

/**
 * Liest die vom root-eigenen Dispatcher atomar veröffentlichte Laufkennung.
 * Ein alter globaler Abschlussstatus darf dadurch nie als Ergebnis eines neu
 * gestarteten Webauftrags erscheinen.
 */
function e3dcReadSelfUpdateRunId() {
    $path = '/run/e3dc-web-update/run.id';
    clearstatcache(true, $path);
    $before = @lstat($path);
    if (!is_array($before)
        || (($before['mode'] ?? 0) & 0170000) !== 0100000
        || (int)($before['nlink'] ?? 0) !== 1
        || (int)($before['uid'] ?? -1) !== 0
        || (((int)($before['mode'] ?? 0)) & 0022) !== 0
        || (int)($before['size'] ?? 0) < 1
        || (int)($before['size'] ?? 0) > 64) {
        return null;
    }
    $content = @file_get_contents($path);
    clearstatcache(true, $path);
    $after = @lstat($path);
    if (!is_string($content) || !is_array($after)) {
        return null;
    }
    foreach (['dev', 'ino', 'mode', 'nlink', 'uid', 'gid', 'size', 'mtime', 'ctime'] as $key) {
        if (($before[$key] ?? null) !== ($after[$key] ?? null)) {
            return null;
        }
    }
    $runId = strtolower(trim($content));
    return preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/D', $runId)
        ? $runId
        : null;
}

function e3dcDockerSystemRepairHint() {
    return "Die Systemreparatur gibt es im Docker-Betrieb nicht: Produktdateien und Rechte kommen unverändert aus dem Image. Bei Problemen den Container neu erstellen:\n\n" . e3dcDockerHostUpdateCommandText();
}

function e3dcCheckCanonicalWebUpdateDrift() {
    if (e3dcIsDockerEnvironment()) {
        return [
            'success' => true,
            'schema' => 'e3dc_update_drift_v1',
            'baseline_complete' => false,
            'requires_confirmation' => false,
            'content_drift_count' => 0,
            'content_drift' => [],
            'missing_product_count' => 0,
            'missing_product_files' => [],
            'docker' => true,
        ];
    }
    $launcherInspection = e3dcInspectWebUpdateLauncher();
    if (empty($launcherInspection['ok'])) {
        $fallback = e3dcCommunityDriftBootstrapFallback();
        return [
            'success' => false,
            'message' => 'Der root-eigene Web-Update-Launcher unterstützt die sichere Driftprüfung nicht ('
                . (string)($launcherInspection['status'] ?? 'unbekannt')
                . "). Der alte Launcher startet deshalb kein Update.\n\n"
                . $fallback,
            'commands' => $fallback,
        ];
    }
    $process = e3dcRunArgvProcess(
        [
            '/usr/bin/sudo',
            '-n',
            '--',
            '/usr/local/sbin/e3dc-web-update-launcher',
            '--check-local-drift-json',
        ],
        180.0,
        ['max_output_bytes' => 1024 * 1024]
    );
    if ((int)($process['exit_code'] ?? 1) === 75) {
        return ['success' => false, 'running' => true,
                'run_id' => e3dcReadSelfUpdateRunId(),
                'message' => 'Ein Systemjob läuft bereits. Bitte warten; Status prüfen mit: systemctl status --no-pager e3dc-web-update.service'];
    }
    $decoded = json_decode(trim((string)($process['stdout'] ?? '')), true);
    if (empty($process['success'])
        || (int)($process['exit_code'] ?? 1) !== 0
        || !is_array($decoded)
        || ($decoded['schema'] ?? null) !== 'e3dc_update_drift_v1'
        || ($decoded['success'] ?? null) !== true) {
        $detail = trim((string)($process['stderr'] ?? ''));
        if ($detail === '') $detail = trim((string)($process['stdout'] ?? ''));
        return [
            'success' => false,
            'message' => 'Lokale Inhalte konnten nicht rein lesend geprüft werden'
                . ($detail !== '' ? ': ' . $detail : '.'),
        ];
    }
    return $decoded;
}

function e3dcStartCanonicalWebUpdateJob(
    $purpose = 'update',
    $confirmLocalDrift = false,
    $confirmationToken = ''
) {
    $purpose = in_array((string)$purpose, ['update', 'permissions_repair'], true)
        ? (string)$purpose
        : 'update';
    if (e3dcIsDockerEnvironment()) {
        if ($purpose !== 'update') {
            return [
                'success' => false,
                'docker' => true,
                'message' => e3dcDockerSystemRepairHint(),
                'commands' => e3dcDockerHostUpdateCommandText(),
            ];
        }
        return e3dcDockerTriggerWatchtowerUpdate();
    }
    $launcherInspection = e3dcInspectWebUpdateLauncher();
    if (empty($launcherInspection['ok'])) {
        return [
            'success' => false,
            'message' => 'Der root-eigene Web-Update-Launcher ist nicht sicher gebunden ('
                . (string)($launcherInspection['status'] ?? 'unbekannt')
                . "). Lösung: Diesen Befehl einmalig ausführen:\n"
                . e3dcCommunityBootstrapCommand(),
        ];
    }

    $previousRunId = e3dcReadSelfUpdateRunId();
    $confirmationToken = strtolower(trim((string)$confirmationToken));
    if ($confirmLocalDrift === true) {
        if (!preg_match('/^[0-9a-f]{64}$/D', $confirmationToken)) {
            return [
                'success' => false,
                'message' => 'Die gebundene Dateilistenfreigabe ist ungültig. Bitte die Nur-Lese-Prüfung erneut ausführen.',
            ];
        }
    } elseif ($confirmationToken !== '') {
        return [
            'success' => false,
            'message' => 'Eine Dateilistenfreigabe wurde ohne bewusste Bestätigung übergeben.',
        ];
    }
    $argv = [
        '/usr/bin/sudo',
        '-n',
        '--',
        '/usr/local/sbin/e3dc-web-update-launcher',
    ];
    if ($confirmLocalDrift === true) {
        $argv[] = '--confirm-local-drift';
    }
    $processOptions = ['max_output_bytes' => 128 * 1024];
    if ($confirmLocalDrift === true) {
        // Das Secret bindet nur die bestätigte Liste. Es bleibt aus argv,
        // Prozesslisten und Updateprotokoll heraus und läuft über die feste Pipe.
        $processOptions['stdin'] = $confirmationToken . "\n";
    }
    $process = e3dcRunArgvProcess($argv, 30.0, $processOptions);
    $outputText = trim((string)($process['stdout'] ?? ''));
    $errorText = trim((string)($process['stderr'] ?? ''));
    $exitCode = (int)($process['exit_code'] ?? 1);
    $runId = e3dcReadSelfUpdateRunId();
    $startedMessage = $purpose === 'permissions_repair'
        ? 'Die vollständige Systemreparatur (Sicherung, neueste veröffentlichte Version, Rechte und Neustart der Dienste) wurde gestartet.'
        : 'Update als root-kontrollierter Systemjob gestartet.';
    return [
        'success' => !empty($process['success']) && $exitCode === 0,
        'running' => !empty($process['success']) && $exitCode === 0,
        'purpose' => $purpose,
        'previous_run_id' => $previousRunId,
        'run_id' => $runId,
        'message' => (!empty($process['success']) && $exitCode === 0)
            ? ($outputText ?: $startedMessage)
            : 'Der enge Web-Update-Launcher konnte nicht gestartet werden: '
                . (($errorText ?: $outputText) ?: 'keine Detailausgabe')
                . "\n\nLösung: Diesen Befehl einmalig ausführen:\n"
                . e3dcCommunityBootstrapCommand(),
    ];
}

function handleRunSelfUpdate() {
    if (isset($_GET['action']) && $_GET['action'] === 'check_self_update_drift') {
        e3dcRequirePostMutation(true);
        header('Cache-Control: no-cache, no-store, must-revalidate');
        header('Content-Type: application/json');
        echo json_encode(e3dcCheckCanonicalWebUpdateDrift());
        exit;
    }

    if (isset($_GET['action']) && $_GET['action'] === 'poll_self_update') {
        requireWebAuth(true);
        header('Cache-Control: no-cache, no-store, must-revalidate');
        header('Content-Type: application/json');

        $runIdBefore = e3dcReadSelfUpdateRunId();
        $logFile = '/var/log/e3dc-control/web-update.log';
        $pidFile = '/run/e3dc-web-update/pid';
        $statusFile = '/run/e3dc-web-update/status';
        $log = 'Status: Initialisiere... (Log-Datei noch nicht erstellt)';
        if (file_exists($logFile)) {
            $content = file_get_contents($logFile);
            $log = ($content === false) ? 'Log-Datei existiert, kann aber nicht gelesen werden.' : $content;
        }

        $running = false;
        if (file_exists($pidFile)) {
            $pid = (int)trim(file_get_contents($pidFile));
            if ($pid > 0 && file_exists("/proc/$pid")) {
                $running = true;
            }
        }

        $rawStatus = '';
        $statusAgeSeconds = null;
        if (file_exists($statusFile)) {
            $statusContent = file_get_contents($statusFile);
            if ($statusContent !== false) {
                $rawStatus = trim((string)$statusContent);
            }
            $statusMtime = @filemtime($statusFile);
            if (is_int($statusMtime) && $statusMtime > 0) {
                $statusAgeSeconds = max(0, time() - $statusMtime);
            }
        }
        $runtimeStatus = e3dcParseSelfUpdateRuntimeStatus($rawStatus);
        $exitCode = $runtimeStatus['exit_code'];

        $systemdState = null;
        if (!$running
            && (in_array($runtimeStatus['phase'], ['launching', 'running', 'executing'], true)
                || in_array($runtimeStatus['status'], ['launching', 'running', 'executing'], true))) {
            $systemdState = e3dcSystemdServiceStatus('e3dc-web-update.service');
            if (in_array($systemdState, ['active', 'activating', 'reloading'], true)) {
                $running = true;
            }
        }

        $completion = e3dcClassifySelfUpdateCompletion(
            $running,
            $exitCode,
            $log,
            $runtimeStatus['phase'],
            $runtimeStatus['status']
        );
        $runIdAfter = e3dcReadSelfUpdateRunId();
        $snapshotConsistent = ($runIdBefore === $runIdAfter);
        if (!$snapshotConsistent) {
            // Ein neuer Lauf wurde während dieses Lesevorgangs veröffentlicht.
            // Status, PID und Log können dann noch zum vorherigen Lauf gehören
            // und dürfen nicht mit der neuen Kennung als Abschluss erscheinen.
            $log = 'Der Systemjob wechselte während der Statusabfrage. Der konsistente Stand wird im nächsten Intervall gelesen.';
            $running = false;
            $exitCode = null;
            $completion = 'unknown';
            $runtimeStatus = e3dcParseSelfUpdateRuntimeStatus('');
            $statusAgeSeconds = null;
            $systemdState = null;
        }

        $flags = 0;
        if (defined('JSON_INVALID_UTF8_SUBSTITUTE')) $flags |= JSON_INVALID_UTF8_SUBSTITUTE;
        if (defined('JSON_PARTIAL_OUTPUT_ON_ERROR')) $flags |= JSON_PARTIAL_OUTPUT_ON_ERROR;
        echo json_encode([
            'success' => true,
            'running' => $running,
            'log' => $log,
            'exit_code' => $exitCode,
            'completion' => $completion,
            'raw' => $runtimeStatus['raw'],
            'raw_status' => $runtimeStatus['raw'],
            'phase' => $runtimeStatus['phase'],
            'status' => $runtimeStatus['status'],
            'reason' => $runtimeStatus['reason'],
            'run_id' => $runIdAfter,
            'snapshot_consistent' => $snapshotConsistent,
            'status_age_seconds' => $statusAgeSeconds,
            'systemd_state' => $systemdState,
        ], $flags);
        exit;
    }

    if (isset($_GET['action']) && $_GET['action'] === 'run_self_update') {
        e3dcRequirePostMutation(true);
        header('Content-Type: application/json');

        $reinstallRaw = isset($_POST['reinstall']) ? (string)$_POST['reinstall'] : '0';
        $confirmDriftRaw = isset($_POST['confirm_local_drift'])
            ? (string)$_POST['confirm_local_drift']
            : '0';
        $confirmationToken = isset($_POST['confirmation_token'])
            ? (string)$_POST['confirmation_token']
            : '';
        if ($reinstallRaw !== '0') {
            echo json_encode([
                'success' => false,
                'message' => 'Über das Web ist ausschließlich das reguläre Update ohne Neuinstallation zulässig.',
            ]);
            exit;
        }
        if (!in_array($confirmDriftRaw, ['0', '1'], true)) {
            echo json_encode([
                'success' => false,
                'message' => 'Die Freigabe lokaler Inhaltsabweichungen ist ungültig.',
            ]);
            exit;
        }
        echo json_encode(e3dcStartCanonicalWebUpdateJob(
            'update',
            $confirmDriftRaw === '1',
            $confirmationToken
        ));
        exit;
    }
}

/**
 * Führt den Neustart des E3DC-Services aus.
 */
function e3dcSystemdServiceProperty($property, $service) {
    $property = trim((string)$property);
    $service = trim((string)$service);
    if (!in_array($property, ['is-active', 'is-enabled'], true)
        || $service === ''
        || !preg_match('/^[A-Za-z0-9_.@-]+$/', $service)) {
        return '';
    }
    if (!str_ends_with($service, '.service')) {
        $service .= '.service';
    }
    $systemctl = '/usr/bin/systemctl';
    if (!is_file($systemctl) || !is_executable($systemctl)) {
        return '';
    }
    $process = e3dcRunArgvProcess(
        [$systemctl, $property, '--', $service],
        10.0,
        ['max_output_bytes' => 8192]
    );
    return trim((string)($process['stdout'] ?? ''));
}

function e3dcSystemdServiceStatus($service) {
    $status = e3dcSystemdServiceProperty('is-active', $service);
    return $status !== '' ? $status : 'unknown';
}

function e3dcFindServiceWrapper(&$status = null) {
    $wrapperCandidates = ['/usr/local/sbin/e3dc-service-control'];
    foreach ($wrapperCandidates as $candidate) {
        $inspection = e3dcInspectServiceWrapper($candidate);
        $status = (string)($inspection['status'] ?? 'unknown');
        if (empty($inspection['ok'])) error_log('Service-Wrapper gesperrt: ' . $status);
        if (!empty($inspection['ok'])) {
            return $candidate;
        }
    }
    return null;
}

function e3dcServiceWrapperFailureMessage($status) {
    if (in_array($status, ['content_drift', 'contract_content_drift', 'head_unbound'], true)) {
        return 'Service-Wrapper passt nicht zum installierten Release. „System reparieren“ ausführen.';
    }
    if (str_starts_with((string)$status, 'contract_')) {
        return 'Root-eigener Modul-Vertrag fehlt oder ist ungültig. „System reparieren“ ausführen.';
    }
    return 'Service-Wrapper fehlt oder ist nicht sicher prüfbar. „System reparieren“ ausführen.';
}

function e3dcDockerMatterResetGuardReady() {
    $guard = '/usr/local/bin/e3dc-docker-matter-storage-guard';
    $python = '/usr/bin/python3';
    foreach (['/usr/local', '/usr/local/bin'] as $parent) {
        $metadata = @lstat($parent);
        if (!is_array($metadata)
            || (((int)($metadata['mode'] ?? 0)) & 0170000) !== 0040000
            || (int)($metadata['uid'] ?? -1) !== 0
            || (int)($metadata['gid'] ?? -1) !== 0
            || (((int)($metadata['mode'] ?? 0)) & 0022) !== 0
            || is_link($parent)) {
            return false;
        }
    }
    $metadata = @lstat($guard);
    if (!is_array($metadata)
        || (((int)($metadata['mode'] ?? 0)) & 0170000) !== 0100000
        || (int)($metadata['nlink'] ?? 0) !== 1
        || (int)($metadata['uid'] ?? -1) !== 0
        || (int)($metadata['gid'] ?? -1) !== 0
        || (((int)($metadata['mode'] ?? 0)) & 0777) !== 0555
        || is_link($guard)
        || !is_file($python)
        || !is_executable($python)) {
        return false;
    }
    $process = e3dcRunArgvProcess(
        [$python, '-I', '-B', $guard, '--mode', 'capabilities'],
        5.0,
        ['max_output_bytes' => 1024]
    );
    return !empty($process['success'])
        && (int)($process['exit_code'] ?? 1) === 0
        && trim((string)($process['stdout'] ?? '')) === 'e3dc-matter-pairing-reset-v2'
        && trim((string)($process['stderr'] ?? '')) === '';
}

function e3dcMatterResetFailureMessage($code) {
    $code = trim((string)$code);
    $messages = [
        'MATTER_RESET_ERROR_UNIT_MASKED' => 'Der Matter-Dienst ist maskiert. Im Installationscenter ausschließlich die Maskierung des Matter-Dienstes aufheben und den Reset erneut ausführen.',
        'MATTER_RESET_ERROR_UNIT_STATE' => 'Der Matter-Dienst ist fehlgeschlagen oder wechselt gerade den Zustand. Den Matter-Dienst im Installationscenter vollständig stoppen und den Reset erneut ausführen.',
        'MATTER_RESET_ERROR_UNIT_LOAD_STATE' => 'Der Matter-Dienst besitzt keinen sicher bindbaren Ladezustand. Den Matter-Dienst im Installationscenter reparieren und den Reset erneut ausführen.',
        'MATTER_RESET_ERROR_STORAGE_FOREIGN_MOUNT' => 'Unter „/var/www/html/data/matter-storage“ ist ein fremder Mount aktiv. Ausschließlich diesen Mount aushängen und den Reset erneut ausführen.',
        'MATTER_RESET_ERROR_DOCKER_FOREIGN_MOUNT' => 'Unter „/var/www/html/data/matter-storage“ ist ein fremder Mount aktiv. Ausschließlich diesen Mount auf dem Container-Host aushängen und den Reset erneut ausführen.',
        'MATTER_RESET_ERROR_STORAGE_HARDLINK' => 'Im Matter-Storage wurde eine reguläre Datei mit zusätzlichem Hardlink gefunden. E3DC-Control hat Datei, externen Alias und Storage nicht verändert. Beide Dateinamen sichern und prüfen. Ausschließlich diesen Hardlink manuell auflösen und den Reset erneut starten.',
        'MATTER_RESET_ERROR_DOCKER_HARDLINK' => 'Im persistenten Docker-Matter-Storage wurde eine reguläre Datei mit zusätzlichem Hardlink gefunden. E3DC-Control hat Datei, externen Alias und Storage nicht verändert. Beide Dateinamen auf dem Container-Host sichern und prüfen. Ausschließlich diesen Hardlink manuell auflösen und den Reset erneut starten.',
        'MATTER_RESET_ERROR_PAIRING_HARDLINK' => 'Die Matter-Kopplungsdatei hat sich während des Resets geändert. Denselben Reset erneut ausführen.',
        'MATTER_RESET_ERROR_DOCKER_PAIRING_HARDLINK' => 'Die Matter-Kopplungsdatei im Docker-Container hat sich während des Resets geändert. Denselben Reset erneut ausführen.',
        'MATTER_RESET_ERROR_STORAGE_LIMIT' => 'Die automatische private Storage-Quarantäne konnte nicht vollständig bestätigt werden. Denselben Reset erneut ausführen. E3DC-Control bereinigt dabei zunächst den verbliebenen Teil der Quarantäne.',
        'MATTER_RESET_ERROR_DOCKER_LIMIT' => 'Die automatische private Docker-Storage-Quarantäne konnte nicht vollständig bestätigt werden. Denselben Reset erneut ausführen. E3DC-Control bereinigt dabei zunächst den verbliebenen Teil der Quarantäne.',
        'MATTER_RESET_ERROR_STORAGE_TIMEOUT' => 'Die gebundene Matter-Resettransaktion überschritt ihr Sicherheitszeitfenster. Denselben Reset erneut ausführen. E3DC-Control setzt dabei zunächst die bereits begonnene Bereinigung fort.',
        'MATTER_RESET_ERROR_DOCKER_TIMEOUT' => 'Die gebundene Docker-Matter-Resettransaktion überschritt ihr Sicherheitszeitfenster. Denselben Reset erneut ausführen. E3DC-Control setzt dabei zunächst die bereits begonnene Bereinigung fort.',
        'MATTER_RESET_ERROR_QUARANTINE_COLLISION' => 'Der reservierte Matter-Quarantänenamespace oder sein Transaktionsmarker ist abweichend belegt. Der fremde Bestand blieb vollständig unangetastet. Im Datenverzeichnis ausschließlich „.matter-storage-reset-quarantine“, „.matter-storage-reset-quarantine.prepare“ und „.e3dc-matter-reset-transaction.json“ prüfen. Anschließend den fremden Eintrag sichern und manuell umbenennen.',
        'MATTER_RESET_ERROR_DOCKER_QUARANTINE_COLLISION' => 'Der reservierte Docker-Matter-Quarantänenamespace oder sein Transaktionsmarker ist abweichend belegt. Der fremde Bestand blieb vollständig unangetastet. Im persistenten Daten-Volume ausschließlich „.matter-storage-reset-quarantine“, „.matter-storage-reset-quarantine.prepare“ und „.e3dc-matter-reset-transaction.json“ prüfen. Anschließend den fremden Eintrag sichern und manuell umbenennen.',
        'MATTER_RESET_ERROR_DOCKER_REQUEST_COLLISION' => '„matter_pairing_reset.request“ oder „matter_pairing_reset_repair.request“ ist bereits mit einem abweichenden Datei-, Rechte- oder Inhaltsvertrag belegt. E3DC-Control hat den vorhandenen Knoten weder überschrieben noch gelöscht. Ausschließlich den kollidierenden Eintrag prüfen und manuell umbenennen. Anschließend den Reset erneut starten.',
        'MATTER_RESET_ERROR_DOCKER_REQUEST_INVALID' => '„matter_pairing_reset.request“ besitzt einen abweichenden Datei-, Rechte- oder Inhaltsvertrag und blieb vollständig unangetastet. Genau diesen Eintrag im persistenten Daten-Volume prüfen und sichern. Unter einem freien Sicherungsnamen umbenennen und den Reset erneut starten.',
        'MATTER_RESET_ERROR_DOCKER_REQUEST_REPAIR_BLOCKED' => '„matter_pairing_reset_repair.request“ besitzt einen abweichenden Datei-, Rechte- oder Inhaltsvertrag und blieb vollständig unangetastet. Genau diesen Eintrag im persistenten Daten-Volume prüfen und sichern. Unter einem freien Sicherungsnamen umbenennen und den Reset erneut starten.',
        'MATTER_RESET_ERROR_DOCKER_GUARD' => 'Der root-eigene Docker-Guard fehlt oder ist unsicher. Das Container-Image regulär aktualisieren und den Reset erneut ausführen.',
        'MATTER_RESET_ERROR_DOCKER_CAPABILITY' => 'Das laufende Container-Image unterstützt den reparierbaren Matter-Reset noch nicht. Das Container-Image regulär aktualisieren und den Reset erneut ausführen.',
        'MATTER_RESET_ERROR_DOCKER_BINDING' => 'Der persistente Docker-Matter-Storage konnte vor dem Reset nicht sicher gebunden werden und blieb unverändert. Zuerst „Rechte reparieren“ ausführen. Bleibt der Fehler bestehen, ausschließlich „matter-storage“ sichern und prüfen, ob es sich um eine Datei, einen symbolischen Link, einen Sonderknoten oder einen fremden Mount handelt oder ob zusätzliche Hardlinks vorliegen.',
        'MATTER_RESET_ERROR_STORAGE_BINDING' => 'Der Bare-Metal-Matter-Storage konnte vor dem Reset nicht sicher gebunden werden und blieb unverändert. Zuerst „Rechte reparieren“ ausführen. Bleibt der Fehler bestehen, ausschließlich „matter-storage“ sichern und prüfen, ob es sich um eine Datei, einen symbolischen Link, einen Sonderknoten oder einen fremden Mount handelt oder ob zusätzliche Hardlinks vorliegen.',
        'MATTER_RESET_ERROR_START_FAILED' => 'Die Kopplungsdaten sind gelöscht, aber der zuvor laufende Matter-Dienst konnte nicht starten. Ausschließlich den Matter-Dienst im Installationscenter reparieren oder starten.',
        'MATTER_RESET_ERROR_START_UNSTABLE' => 'Die Kopplungsdaten sind gelöscht, aber der zuvor laufende Matter-Dienst blieb nicht stabil. Den Matter-Dienst im Installationscenter prüfen und nach der Reparatur erneut starten.',
        'MATTER_RESET_ERROR_START_STOP_FAILED' => 'Die Kopplungsdaten sind zurückgesetzt, aber nach dem fehlgeschlagenen Start konnte auch der gestoppte Endzustand des Matter-Dienstes nicht bestätigt werden. Vor einem weiteren Reset den Dienststatus und das Matter-Protokoll im Installationscenter prüfen und ausschließlich den Matter-Dienst kontrolliert stoppen.',
        'MATTER_RESET_ERROR_CONFIG_BINDING' => 'Die Matter-Konfiguration konnte für den sicheren Reset oder Wiederanlauf nicht unverändert gebunden werden. Matter bleibt gestoppt. Die Konfiguration prüfen und bei einem Rechtefehler „Rechte reparieren“ ausführen. Anschließend den Reset erneut starten.',
        'MATTER_RESET_ERROR_LOCK' => 'Der root-kontrollierte Matter-Lock ist nicht sicher bindbar. Im Installationscenter „Rechte reparieren“ ausführen und den Reset erneut starten.',
        'MATTER_RESET_ERROR_UPDATE_BUSY' => 'Ein Update oder Backup läuft bereits. Den Abschluss abwarten und den Matter-Reset anschließend erneut starten.',
        'MATTER_RESET_ERROR_UPDATE_LOCK' => 'Der gemeinsame Update-/Backup-Lock ist nicht sicher bindbar. Führe im Installationscenter „Rechte reparieren“ aus und starte den Matter-Reset danach erneut.',
    ];
    if (isset($messages[$code])) {
        return $messages[$code] . ' Fehlercode: ' . $code;
    }
    if (str_starts_with($code, 'MATTER_RESET_ERROR_DOCKER_PAIRING_')
        || str_starts_with($code, 'MATTER_RESET_ERROR_PAIRING_')) {
        return 'Die feste Ramdisk-Pairingdatei konnte nicht sicher gebunden oder entfernt werden. '
            . 'Matter vollständig stoppen, „Rechte reparieren“ ausführen und den Reset erneut starten. Fehlercode: ' . $code;
    }
    if (str_starts_with($code, 'MATTER_RESET_ERROR_DOCKER_')
        || str_starts_with($code, 'MATTER_RESET_ERROR_STORAGE_')
        || in_array($code, [
            'MATTER_RESET_ERROR_RUNTIME',
            'MATTER_RESET_ERROR_UNIT_QUERY',
            'MATTER_RESET_ERROR_UNIT_CONTRACT',
            'MATTER_RESET_ERROR_UNIT_OWNER',
            'MATTER_RESET_ERROR_STOP_FAILED',
            'MATTER_RESET_ERROR_INACTIVE_UNCONFIRMED',
            'MATTER_RESET_ERROR_INTERNAL',
        ], true)) {
        return 'E3DC-Control hat den Matter-Reset aus Sicherheitsgründen abgebrochen. Im Installationscenter „Rechte reparieren“ ausführen, '
            . 'Matter vollständig stoppen und den Reset erneut starten. Fehlercode: ' . $code;
    }
    return 'E3DC-Control hat den Matter-Reset aus Sicherheitsgründen abgebrochen. Im Installationscenter „Rechte reparieren“ ausführen und den Reset erneut starten. Fehlercode: MATTER_RESET_ERROR_INTERNAL';
}

function e3dcMatterResetDockerStatus() {
    $raw = e3dcReadRegularFileBound('/var/www/html/ramdisk/matter_reset_status.code', 256);
    if (!is_string($raw)) {
        return '';
    }
    $code = trim($raw);
    return preg_match('/^MATTER_RESET_(?:IDLE|OK_DOCKER(?:_QUARANTINED)?|ERROR_DOCKER_[A-Z_]+)$/D', $code)
        ? $code
        : '';
}

function e3dcQueueDockerContainerRestart() {
    $restartFlag = '/var/www/html/ramdisk/restart_container.flag';
    $published = e3dcPublishIdempotentRuntimeCommandFile(
        $restartFlag,
        "1\n",
        0660,
        '.restart_container.'
    );
    if (empty($published['success'])) {
        return [
            'success' => false,
            'message' => !empty($published['collision'])
                ? 'Docker-Neustartflag ist abweichend belegt; nichts wurde überschrieben.'
                : (string)($published['message'] ?? 'Docker-Neustartflag konnte nicht sicher geschrieben werden.'),
        ];
    }

    @clearstatcache(true, $restartFlag);
    $namedBefore = @lstat($restartFlag);
    if (!is_array($namedBefore)) {
        // Der PID-1-Wächter darf das vollständig publizierte Flag sofort
        // verbrauchen. Die persistente Reset-Anforderung bleibt dabei erhalten.
        return ['success' => true, 'consumed' => true];
    }
    if (
        (((int)($namedBefore['mode'] ?? 0)) & 0170000) !== 0100000
        || (int)($namedBefore['nlink'] ?? 0) !== 1
        || (int)($namedBefore['size'] ?? -1) !== 2
        || (((int)($namedBefore['mode'] ?? 0)) & 0777) !== 0660
        || is_link($restartFlag)
    ) {
        return [
            'success' => false,
            'message' => 'Docker-Neustartflag besitzt keinen sicheren Endvertrag.',
        ];
    }
    $handle = @fopen($restartFlag, 'rb');
    if (!is_resource($handle)) {
        @clearstatcache(true, $restartFlag);
        return @lstat($restartFlag) === false
            ? ['success' => true, 'consumed' => true]
            : ['success' => false, 'message' => 'Docker-Neustartflag konnte nicht gebunden gelesen werden.'];
    }
    $payload = @fread($handle, 3);
    $opened = @fstat($handle);
    @fclose($handle);
    @clearstatcache(true, $restartFlag);
    $namedAfter = @lstat($restartFlag);
    if (!is_array($namedAfter)) {
        return ['success' => true, 'consumed' => true];
    }
    $stable = $payload === "1\n"
        && is_array($opened)
        && (int)($opened['dev'] ?? -1) === (int)($namedBefore['dev'] ?? -2)
        && (int)($opened['ino'] ?? -1) === (int)($namedBefore['ino'] ?? -2)
        && (int)($namedAfter['dev'] ?? -1) === (int)($namedBefore['dev'] ?? -2)
        && (int)($namedAfter['ino'] ?? -1) === (int)($namedBefore['ino'] ?? -2)
        && (int)($namedAfter['nlink'] ?? 0) === 1
        && (int)($namedAfter['size'] ?? -1) === 2
        && ((((int)($namedAfter['mode'] ?? 0)) & 0777) === 0660);
    return $stable
        ? ['success' => true, 'consumed' => false]
        : ['success' => false, 'message' => 'Docker-Neustartflag driftete nach der Veröffentlichung.'];
}

function e3dcResetMatterPairing() {
    if (e3dcIsDockerEnvironment()) {
        if (!e3dcDockerMatterResetGuardReady()) {
            return [
                'success' => false,
                'message' => 'Der installierte Docker-Guard unterstützt den sicheren Matter-Reset noch nicht. Bitte zuerst regulär aktualisieren.',
            ];
        }
        $repairPath = '/var/www/html/data/matter_pairing_reset_repair.request';
        $repairPayload = "e3dc-matter-pairing-reset-repair-v1\n";
        $repairExisting = e3dcInspectExactRuntimeCommandFile(
            $repairPath,
            $repairPayload,
            0660
        );
        if (empty($repairExisting['success']) && empty($repairExisting['missing'])) {
            return [
                'success' => false,
                'message' => e3dcMatterResetFailureMessage('MATTER_RESET_ERROR_DOCKER_REQUEST_COLLISION'),
                'error_code' => 'MATTER_RESET_ERROR_DOCKER_REQUEST_COLLISION',
            ];
        }
        $request = e3dcPublishIdempotentRuntimeCommandFile(
            '/var/www/html/data/matter_pairing_reset.request',
            "e3dc-matter-pairing-reset-v1\n",
            0660,
            '.matter_reset.'
        );
        if (empty($request['success'])) {
            if (!empty($request['collision'])) {
                return [
                    'success' => false,
                    'message' => e3dcMatterResetFailureMessage('MATTER_RESET_ERROR_DOCKER_REQUEST_COLLISION'),
                    'error_code' => 'MATTER_RESET_ERROR_DOCKER_REQUEST_COLLISION',
                ];
            }
            $request = e3dcPublishIdempotentRuntimeCommandFile(
                $repairPath,
                $repairPayload,
                0660,
                '.matter_reset_repair.'
            );
            if (empty($request['success'])) {
                return [
                    'success' => false,
                    'message' => !empty($request['collision'])
                        ? e3dcMatterResetFailureMessage('MATTER_RESET_ERROR_DOCKER_REQUEST_COLLISION')
                        : (string)($request['message'] ?? 'Die Docker-Matter-Resetanforderung konnte nicht sicher geschrieben werden.'),
                    'error_code' => !empty($request['collision'])
                        ? 'MATTER_RESET_ERROR_DOCKER_REQUEST_COLLISION'
                        : 'MATTER_RESET_ERROR_DOCKER_CONTRACT',
                ];
            }
        }
        $restart = e3dcQueueDockerContainerRestart();
        if (empty($restart['success'])) {
            return [
                'success' => false,
                'message' => (string)($restart['message'] ?? 'Der Docker-Neustart konnte nicht sicher angefordert werden.')
                    . ' Die sichere Reset-Anforderung bleibt gespeichert und wird beim nächsten regulären Containerstart automatisch erneut geprüft.',
            ];
        }
        return [
            'success' => true,
            'restart_queued' => true,
            'service_started' => false,
            'service_missing' => false,
        ];
    }

    $wrapper = e3dcFindServiceWrapper();
    $sudo = '/usr/bin/sudo';
    if ($wrapper === null || !is_file($sudo) || !is_executable($sudo)) {
        return [
            'success' => false,
            'message' => 'Der gebundene Service-Wrapper ist nicht verfügbar. Bitte im Installationscenter „Rechte reparieren“ ausführen.',
        ];
    }
    $process = e3dcRunArgvProcess(
        [$sudo, '-n', $wrapper, 'reset-matter-pairing', 'e3dc-matter-bridge.service'],
        390.0,
        ['max_output_bytes' => 8192]
    );
    $stdout = trim((string)($process['stdout'] ?? ''));
    $stdoutLines = preg_split('/\R/', $stdout) ?: [];
    $started = in_array('MATTER_RESET_OK_STARTED', $stdoutLines, true);
    $missing = in_array('MATTER_RESET_OK_UNIT_MISSING', $stdoutLines, true);
    $inactive = in_array('MATTER_RESET_OK_LEFT_INACTIVE', $stdoutLines, true);
    $quarantined = in_array('MATTER_RESET_STORAGE_QUARANTINED', $stdoutLines, true);
    if (empty($process['success'])
        || (int)($process['exit_code'] ?? 1) !== 0
        || ((int)$started + (int)$missing + (int)$inactive) !== 1) {
        $combined = (string)($process['stderr'] ?? '') . "\n" . $stdout;
        $errorCode = 'MATTER_RESET_ERROR_INTERNAL';
        if (preg_match('/^MATTER_RESET_ERROR_[A-Z_]+$/m', $combined, $match)) {
            $errorCode = (string)$match[0];
        }
        return [
            'success' => false,
            'message' => e3dcMatterResetFailureMessage($errorCode),
            'error_code' => $errorCode,
        ];
    }
    return [
        'success' => true,
        'restart_queued' => false,
        'service_started' => $started,
        'service_missing' => $missing,
        'service_preserved_inactive' => $inactive,
        'storage_quarantined' => $quarantined,
    ];
}

function e3dc_service_unit_name($service) {
    $unit = trim((string)$service);
    if ($unit === '') return '';
    if (!preg_match('/^[A-Za-z0-9_.@-]+(?:\.service)?$/', $unit)) return '';
    if (!str_ends_with($unit, '.service')) $unit .= '.service';
    return $unit;
}

function e3dc_service_unit_exists($service) {
    $unit = e3dc_service_unit_name($service);
    if ($unit === '') return false;
    foreach (['/etc/systemd/system', '/lib/systemd/system', '/usr/lib/systemd/system'] as $dir) {
        if (is_file($dir . '/' . $unit)) return true;
    }
    return false;
}

function e3dc_service_unit_state($service) {
    $unit = e3dc_service_unit_name($service);
    $exists = e3dc_service_unit_exists($unit);
    $activeRaw = '';
    $enabledRaw = '';
    if ($unit !== '') {
        $activeRaw = e3dcSystemdServiceProperty('is-active', $unit);
        $enabledRaw = e3dcSystemdServiceProperty('is-enabled', $unit);
    }
    return [
        'unit' => $unit,
        'exists' => $exists,
        'active' => ($activeRaw === 'active'),
        'enabled' => in_array($enabledRaw, ['enabled', 'static'], true),
        'raw' => $activeRaw !== '' ? $activeRaw : ($exists ? 'inactive' : 'missing'),
        'enabled_raw' => $enabledRaw,
    ];
}

function loadServiceCatalogForControl($install_path) {
    $installer_path = rtrim($install_path, '/') . '/Installer';
    $catalog_py = $installer_path . '/service_catalog.py';
    $python = file_exists('/opt/venv/bin/python3') ? '/opt/venv/bin/python3' : '/usr/bin/python3';
    if (!file_exists($catalog_py)) {
        return ['services' => [], 'alive' => []];
    }
    $process = e3dcRunArgvProcess([$python, '-B', $catalog_py], 10.0, ['max_output_bytes' => 1024 * 1024]);
    $raw = !empty($process['success']) ? ($process['stdout'] ?? '') : '';
    $catalog = json_decode($raw ?: '', true);
    if (!is_array($catalog)) {
        return ['services' => [], 'alive' => []];
    }
    $services = [];
    $alive = [];
    foreach ($catalog as $key => $module) {
        $unit = $module['service_unit'] ?? '';
        if ($unit === '') continue;
        $services[$unit] = [
            'name' => $module['display_name'] ?? $key,
            'group' => ($module['group'] ?? '') === 'core' ? 'core' : 'ext',
            'optional' => !empty($module['optional']),
            'desc' => $module['description'] ?? '',
            'module_key' => $key,
        ];
        if (!empty($module['alive_file'])) {
            $alive[$unit] = [
                $module['alive_file'],
                intval($module['alive_max_age_s'] ?? 120),
            ];
        }
    }
    return ['services' => $services, 'alive' => $alive];
}

// Dienstkarten und Einrichtungsplan verwenden dieselben Schutz- und Bestätigungsregeln.
function e3dcServiceActionGuard($action, $service, $allowed_services) {
    if (!isset($allowed_services[$service])) return ['success' => false, 'error' => 'Unerlaubter Dienst',
        'message' => $allowed_services ? 'Unerlaubter Dienst.' : 'Dienstkatalog nicht verfügbar.'];
    $service_info = $allowed_services[$service];
    $is_core_service = (($service_info['group'] ?? '') === 'core') && empty($service_info['optional']);
    if ($is_core_service && !in_array($action, ['restart'], true)) {
        return [
            "success" => false,
            "error_code" => "core_action_blocked",
            "error" => "Kern-Dienst geschützt.",
            "message" => "Core-Dienste dürfen in der Installationszentrale nur neu gestartet und diagnostiziert werden.",
            "hint" => "Bitte Neustart oder Diagnose verwenden. Stop, Start, Enable, Disable und Rückbau bleiben für Core-Dienste gesperrt.",
            "service" => $service,
        ];
    }

    return null;
}

function e3dcControlSystemdService($action, $service, $allowed_services = null) {
    $paths = getInstallPaths();
    if (empty($paths['valid'])) return ['success' => false, 'message' => $paths['error'] ?? 'Installationskontext fehlt.'];
    if ($allowed_services === null) {
        $catalog = loadServiceCatalogForControl($paths['install_path']);
        $allowed_services = $catalog['services'];
    }
    $guard = e3dcServiceActionGuard($action, $service, $allowed_services);
    if ($guard !== null) return $guard;
    $state = e3dc_service_unit_state($service);
    if (!$state['exists'] && in_array($action, ['start', 'restart', 'enable'], true)) {
        $name = $allowed_services[$service]['name'];
        $is_core_service = (($allowed_services[$service]['group'] ?? '') === 'core') && empty($allowed_services[$service]['optional']);
        $hint = $is_core_service ? 'Kerndienst ist nicht eingerichtet. Über das Systemupdate wiederherstellen.'
            : 'Den Dienst zuerst in der Installationszentrale installieren.';
        // Karte und Plan zeigen nur die Meldung, deshalb steht der Hinweis auch dort.
        return ['success' => false, 'error_code' => 'unit_missing', 'error' => 'Dienst ist noch nicht installiert.',
            'message' => $name . ' ist im Katalog bekannt, aber die systemd-Service-Datei fehlt noch. ' . $hint,
            'hint' => $hint,
            'service' => $service, 'status' => 'missing', 'enabled' => false];
    }
    if (($action === 'start' && $state['active']) || ($action === 'stop' && !$state['active'])) {
        return ['success' => true, 'noop' => true, 'service' => $service,
            'message' => $action === 'start' ? 'Dienst läuft bereits. Start ist nicht nötig.' : 'Dienst ist bereits gestoppt. Stop ist nicht nötig.',
            'status' => $state['raw'], 'enabled' => $state['enabled']];
    }
    $wrapper_result = e3dcRunServiceWrapperAction($action, [$service]);
    $output = trim((string)($wrapper_result['output'] ?? ''));
    // Die Fortschrittszeile des Wrappers bleibt Diagnose (output) und ist nie Teil der Meldung.
    $errors = [];
    foreach (preg_split('/\r?\n/', implode("\n", (array)($wrapper_result['errors'] ?? []))) as $line) {
        // Bei ungültigem UTF-8 liefert preg_replace null; dann bleibt die Zeile unverändert.
        $line = trim(preg_replace('/Führe systemctl \S+ \S+ aus\.\.\.$/u', '', $line) ?? $line);
        if ($line !== '' && !in_array($line, $errors, true)) $errors[] = $line;
    }
    if ($errors && !array_filter($errors, function($line) { return !preg_match('/\(rc=-?\d+\):$/', $line); })) {
        $errors[] = 'Dienstaktion fehlgeschlagen.';
    }
    // Start und Neustart erst nach kurzem Nachlauf bestätigen.
    if (in_array($action, ['start', 'restart'], true)) sleep(2);
    $after = e3dc_service_unit_state($service);
    $success = !empty($wrapper_result['success']);
    if (in_array($action, ['start', 'restart'], true)) $success = $success && $after['active'];
    elseif ($action === 'stop') $success = $success && !$after['active'];
    elseif ($action === 'enable') $success = $success && $after['enabled'];
    elseif ($action === 'disable') $success = $success && !$after['enabled'];
    return ['success' => $success, 'output' => $output, 'status' => $after['raw'], 'enabled' => $after['enabled'],
        'message' => $success ? 'Dienstaktion abgeschlossen.' : (empty($wrapper_result['success'])
            ? ($errors ? implode("\n", $errors) : ($output !== '' ? $output : 'Dienstaktion fehlgeschlagen.'))
            : 'Dienstaktion wurde ausgeführt, aber der erwartete Zielzustand wurde nicht erreicht. Status: '
                . (in_array($action, ['enable', 'disable'], true) && ($after['enabled_raw'] ?? '') !== '' ? $after['enabled_raw'] : $after['raw']) . '.')];
}

function e3dcRunServiceWrapperAction($action, array $services) {
    $action = trim((string)$action);
    if (!in_array($action, ['start', 'stop', 'restart', 'status', 'enable', 'disable'], true)) {
        return [
            'success' => false,
            'changed' => [],
            'ignored' => [],
            'errors' => ['Unzulässige Dienstaktion: ' . $action],
        ];
    }

    $serviceWrapper = e3dcFindServiceWrapper($wrapperStatus);
    if (!$serviceWrapper) {
        return [
            'success' => false,
            'changed' => [],
            'ignored' => [],
            'errors' => [e3dcServiceWrapperFailureMessage($wrapperStatus)],
            'reason_code' => $wrapperStatus,
        ];
    }

    $sudo = '/usr/bin/sudo';
    if (!is_file($sudo) || !is_executable($sudo)) {
        return [
            'success' => false,
            'changed' => [],
            'ignored' => [],
            'output' => '',
            'errors' => ['sudo ist für den Service-Wrapper nicht verfügbar.'],
        ];
    }

    $changed = [];
    $ignored = [];
    $errors = [];
    $output = [];
    foreach ($services as $service) {
        $service = trim((string)$service);
        if ($service === '' || !preg_match('/^[A-Za-z0-9_.@-]+$/', $service)) {
            $errors[] = 'Unzulässiger Dienstname: ' . $service;
            continue;
        }
        if (!str_ends_with($service, '.service')) {
            $service .= '.service';
        }
        $process = e3dcRunArgvProcess(
            [$sudo, '-n', $serviceWrapper, $action, $service],
            30.0,
            ['max_output_bytes' => 32768]
        );
        $code = (int)($process['exit_code'] ?? 1);
        $text = trim((string)($process['stdout'] ?? '') . "\n" . (string)($process['stderr'] ?? ''));
        if ($text !== '') {
            $output[] = $service . ': ' . $text;
        }
        $isMissing = preg_match('/not found|not loaded|could not be found|does not exist|nicht gefunden|ist nicht geladen|Unit .* not found/i', $text);
        if (!empty($process['success']) && $code === 0) {
            $changed[] = $service;
        } elseif ($isMissing) {
            $ignored[] = $service;
        } else {
            $detail = $text !== '' ? $text : (string)($process['error'] ?? 'unbekannter Fehler');
            if (!empty($process['timed_out'])) $detail = 'Zeitüberschreitung: ' . $detail;
            if ((int)($process['signal'] ?? 0) > 0) $detail = 'Signal ' . (int)$process['signal'] . ': ' . $detail;
            $errors[] = $service . ' (rc=' . $code . '): ' . $detail;
        }
    }

    return [
        'success' => empty($errors),
        'changed' => $changed,
        'ignored' => $ignored,
        'output' => implode("\n", $output),
        'errors' => $errors,
    ];
}

function e3dcDockerContainerRestartMessage() {
    return 'Neustart des gesamten Docker-Containers angefordert. Alle Dienste laufen kurz neu an. Dafür etwa 1–2 Minuten einplanen und die Oberfläche anschließend neu laden; je nach System kann es länger dauern.';
}

function e3dcRestartEnergyManagerFromWeb($runtimePaths = null) {
    if (!e3dcIsDockerEnvironment()) {
        $result = e3dcRunServiceWrapperAction('restart', ['energy_manager']);
        $confirmed = !empty($result['success'])
            && in_array('energy_manager.service', (array)($result['changed'] ?? []), true);
        return [
            'success' => $confirmed,
            'message' => $confirmed
                ? 'Energy-Manager wurde neu gestartet.'
                : (implode('; ', (array)($result['errors'] ?? [])) ?: 'Energy-Manager-Neustart wurde nicht bestätigt.'),
        ];
    }

    $restart = e3dcQueueDockerContainerRestart();
    $restart['restart_queued'] = !empty($restart['success']);
    $restart['message'] = !empty($restart['success'])
        ? e3dcDockerContainerRestartMessage()
        : (string)($restart['message'] ?? 'Containerneustart konnte nicht angefordert werden.');
    return $restart;
}

/**
 * Prüft ausschließlich, ob die fest gebundene Prognosediagnose-Unit vorhanden ist.
 */
function e3dcForecastEvidenceUnitExists() {
    $unit = 'e3dc-forecast-evidence.service';
    foreach (['/etc/systemd/system', '/lib/systemd/system', '/usr/lib/systemd/system'] as $base) {
        if (is_file($base . '/' . $unit)) {
            return true;
        }
    }
    return false;
}

/**
 * Liefert den beweisbaren persistenten und aktuellen Zustand der Prognosediagnose.
 *
 * Andere systemd-Zustände als enabled/disabled und active/inactive werden nicht
 * geschätzt. Insbesondere masked, failed, activating oder leere Antworten führen
 * zu einem geschlossenen Vertrag.
 */
function e3dcForecastEvidenceServiceState() {
    $unit = 'e3dc-forecast-evidence.service';
    $exists = e3dcForecastEvidenceUnitExists();
    $activeRaw = e3dcSystemdServiceProperty('is-active', $unit);
    $enabledRaw = e3dcSystemdServiceProperty('is-enabled', $unit);
    $activeValid = in_array($activeRaw, ['active', 'inactive'], true);
    $enabledValid = in_array($enabledRaw, ['enabled', 'disabled'], true);
    return [
        'unit' => $unit,
        'exists' => $exists,
        'valid' => $exists && $activeValid && $enabledValid,
        'active' => $activeRaw === 'active',
        'enabled' => $enabledRaw === 'enabled',
        'active_raw' => $activeRaw !== '' ? $activeRaw : 'unknown',
        'enabled_raw' => $enabledRaw !== '' ? $enabledRaw : 'unknown',
    ];
}

function e3dcForecastEvidenceStateIsProven($state) {
    return is_array($state)
        && ($state['exists'] ?? null) === true
        && ($state['valid'] ?? null) === true
        && array_key_exists('active', $state)
        && is_bool($state['active'])
        && array_key_exists('enabled', $state)
        && is_bool($state['enabled']);
}

/**
 * Führt genau eine der vier für den festen Dienst nötigen Zustandsänderungen aus
 * und beweist den erwarteten Nachzustand. Die Callbacks dienen nur der testbaren
 * Transaktionslogik; das öffentliche Eintrittstor bindet immer dieselbe Unit.
 */
function e3dcForecastEvidenceApplyVerifiedAction(
    $action,
    callable $readState,
    callable $applyAction,
    $stabilityCheck = null
) {
    $expectations = [
        'enable' => ['enabled', true],
        'disable' => ['enabled', false],
        'start' => ['active', true],
        'stop' => ['active', false],
    ];
    if (!isset($expectations[$action])) {
        return [
            'ok' => false,
            'action' => (string)$action,
            'wrapper_success' => false,
            'state_proven' => false,
            'verified' => false,
            'state_after' => [],
            'errors' => ['Unzulässige Prognosediagnose-Dienstaktion.'],
        ];
    }

    try {
        $wrapper = $applyAction($action);
    } catch (Throwable $exc) {
        $wrapper = [
            'success' => false,
            'errors' => ['Ausnahme bei Dienstaktion: ' . $exc->getMessage()],
        ];
    }
    if (!is_array($wrapper)) {
        $wrapper = ['success' => false, 'errors' => ['Ungültige Wrapper-Antwort.']];
    }

    try {
        $after = $readState();
    } catch (Throwable $exc) {
        $after = [
            'exists' => false,
            'valid' => false,
            'active' => false,
            'enabled' => false,
            'active_raw' => 'unknown',
            'enabled_raw' => 'unknown',
        ];
    }
    $stateProven = e3dcForecastEvidenceStateIsProven($after);
    [$expectedKey, $expectedValue] = $expectations[$action];
    $verified = $stateProven && ($after[$expectedKey] === $expectedValue);
    $wrapperReportedSuccess = ($wrapper['success'] ?? null) === true;
    $changed = array_values(array_map('strval', (array)($wrapper['changed'] ?? [])));
    $changedProven = in_array('e3dc-forecast-evidence.service', $changed, true);
    $stability = null;
    if ($action === 'start'
        && $wrapperReportedSuccess
        && $changedProven
        && $verified
        && is_callable($stabilityCheck)
    ) {
        try {
            $stability = $stabilityCheck();
        } catch (Throwable $exc) {
            $stability = [
                'success' => false,
                'state' => [],
                'observations' => [],
                'error' => $exc->getMessage(),
            ];
        }
        if (!is_array($stability)) {
            $stability = ['success' => false, 'state' => [], 'observations' => []];
        }
        $stableState = is_array($stability['state'] ?? null) ? $stability['state'] : [];
        $after = $stableState;
        $stateProven = e3dcForecastEvidenceStateIsProven($after);
        $verified = ($stability['success'] ?? null) === true
            && $stateProven
            && $after['active'] === true;
    }
    $wrapperSuccess = $wrapperReportedSuccess && $changedProven;
    return [
        'ok' => $wrapperSuccess && $verified,
        'action' => $action,
        'wrapper_success' => $wrapperSuccess,
        'wrapper_reported_success' => $wrapperReportedSuccess,
        'changed_proven' => $changedProven,
        'state_proven' => $stateProven,
        'verified' => $verified,
        'state_after' => is_array($after) ? $after : [],
        'stability' => $stability,
        'output' => (string)($wrapper['output'] ?? ''),
        'errors' => array_values(array_map('strval', (array)($wrapper['errors'] ?? []))),
    ];
}

/**
 * Beweist nach einem Start über mehrere Beobachtungen, dass die Unit nicht nur
 * kurz aktiv wird und anschließend in den Restart-Backoff fällt.
 */
function e3dcForecastEvidenceConfirmStableActiveState() {
    $observations = [];
    $last = [];
    for ($index = 0; $index < 4; $index++) {
        if ($index > 0) {
            usleep(1000000);
        }
        $last = e3dcForecastEvidenceServiceState();
        $observations[] = $last;
        if (!e3dcForecastEvidenceStateIsProven($last) || $last['active'] !== true) {
            return [
                'success' => false,
                'state' => $last,
                'observations' => $observations,
            ];
        }
    }
    return [
        'success' => true,
        'state' => $last,
        'observations' => $observations,
    ];
}

/**
 * Aktiviert und startet die Prognosediagnose transaktional.
 *
 * Scheitert ein Schritt oder seine Nachprüfung, wird der exakt bewiesene
 * enabled/active-Vorzustand wiederhergestellt. Kann der Zustand nicht bewiesen
 * werden, bleibt die Funktion fail-closed.
 */
function e3dcForecastEvidenceActivationTransaction(
    callable $readState,
    callable $applyAction,
    $stabilityCheck = null
) {
    $safeRead = function () use ($readState) {
        try {
            $state = $readState();
            return is_array($state) ? $state : [];
        } catch (Throwable $exc) {
            return [];
        }
    };

    $before = $safeRead();
    $result = [
        'success' => false,
        'noop' => false,
        'message' => '',
        'error_code' => '',
        'state_before' => $before,
        'steps' => [],
        'state_after' => $before,
        'rollback' => [
            'attempted' => false,
            'success' => false,
            'steps' => [],
        ],
    ];
    if (!e3dcForecastEvidenceStateIsProven($before)) {
        $result['error_code'] = 'forecast_evidence_state_unproven';
        $result['message'] = 'Der Zustand der PV-Prognosediagnose ist nicht eindeutig beweisbar; es wurde nichts geändert.';
        return $result;
    }

    if ($before['enabled'] === true && $before['active'] === true) {
        $result['success'] = true;
        $result['noop'] = true;
        $result['message'] = 'Die PV-Prognosediagnose ist bereits dauerhaft aktiviert und läuft.';
        $result['rollback']['success'] = true;
        return $result;
    }

    $current = $before;
    $failedStep = null;
    if ($current['enabled'] !== true) {
        $step = e3dcForecastEvidenceApplyVerifiedAction(
            'enable',
            $readState,
            $applyAction,
            $stabilityCheck
        );
        $result['steps'][] = $step;
        $current = $step['state_after'];
        if (empty($step['ok'])) {
            $failedStep = $step;
        }
    }
    if ($failedStep === null && ($current['active'] ?? null) !== true) {
        $step = e3dcForecastEvidenceApplyVerifiedAction(
            'start',
            $readState,
            $applyAction,
            $stabilityCheck
        );
        $result['steps'][] = $step;
        $current = $step['state_after'];
        if (empty($step['ok'])) {
            $failedStep = $step;
        }
    }

    if ($failedStep === null
        && e3dcForecastEvidenceStateIsProven($current)
        && $current['enabled'] === true
        && $current['active'] === true
    ) {
        $result['success'] = true;
        $result['message'] = 'Die PV-Prognosediagnose wurde dauerhaft aktiviert und gestartet.';
        $result['state_after'] = $current;
        $result['rollback']['success'] = true;
        return $result;
    }

    if ($failedStep === null) {
        $failedStep = [
            'action' => 'verify',
            'wrapper_success' => true,
            'state_proven' => e3dcForecastEvidenceStateIsProven($current),
            'verified' => false,
            'state_after' => $current,
            'errors' => ['Der Zielzustand enabled und active wurde nicht erreicht.'],
        ];
    }
    $result['error_code'] = !empty($failedStep['wrapper_success'])
        ? 'forecast_evidence_activation_verification_failed'
        : 'forecast_evidence_activation_step_failed';
    $result['failure'] = $failedStep;
    $result['rollback']['attempted'] = true;

    $rollbackState = $safeRead();
    $rollbackActiveRaw = (string)($rollbackState['active_raw'] ?? 'unknown');
    $activeStatesRequiringStop = ['active', 'failed', 'activating', 'deactivating', 'reloading'];
    $needsStop = false;
    if (($before['active_raw'] ?? '') === 'inactive') {
        $needsStop = in_array($rollbackActiveRaw, $activeStatesRequiringStop, true);
    } elseif (($before['active_raw'] ?? '') === 'active') {
        $needsStop = in_array(
            $rollbackActiveRaw,
            ['failed', 'activating', 'deactivating', 'reloading'],
            true
        );
    }
    if ($needsStop) {
        $rollbackStep = e3dcForecastEvidenceApplyVerifiedAction(
            'stop',
            $readState,
            $applyAction,
            $stabilityCheck
        );
        $result['rollback']['steps'][] = $rollbackStep;
        $rollbackState = $rollbackStep['state_after'];
    }

    $rollbackEnabledRaw = (string)($rollbackState['enabled_raw'] ?? 'unknown');
    if (in_array($rollbackEnabledRaw, ['enabled', 'disabled'], true)
        && $rollbackEnabledRaw !== ($before['enabled_raw'] ?? '')
    ) {
        $rollbackAction = ($before['enabled_raw'] ?? '') === 'enabled'
            ? 'enable'
            : 'disable';
        $rollbackStep = e3dcForecastEvidenceApplyVerifiedAction(
            $rollbackAction,
            $readState,
            $applyAction,
            $stabilityCheck
        );
        $result['rollback']['steps'][] = $rollbackStep;
        $rollbackState = $rollbackStep['state_after'];
    }

    $rollbackActiveRaw = (string)($rollbackState['active_raw'] ?? 'unknown');
    if (($before['active_raw'] ?? '') === 'active' && $rollbackActiveRaw === 'inactive') {
        $rollbackStep = e3dcForecastEvidenceApplyVerifiedAction(
            'start',
            $readState,
            $applyAction,
            $stabilityCheck
        );
        $result['rollback']['steps'][] = $rollbackStep;
        $rollbackState = $rollbackStep['state_after'];
    }

    $finalState = $safeRead();
    $rollbackOk = e3dcForecastEvidenceStateIsProven($finalState)
        && ($finalState['enabled_raw'] ?? '') === ($before['enabled_raw'] ?? '')
        && ($finalState['active_raw'] ?? '') === ($before['active_raw'] ?? '');
    $result['rollback']['success'] = $rollbackOk;
    $result['state_after'] = $finalState;
    if ($rollbackOk) {
        $result['message'] = 'Die Aktivierung ist fehlgeschlagen; der vorherige Dienstzustand wurde wiederhergestellt.';
    } else {
        $result['error_code'] = 'forecast_evidence_rollback_failed';
        $result['message'] = 'Die Aktivierung und die Wiederherstellung des vorherigen Dienstzustands sind fehlgeschlagen. Bitte den Dienst administrativ prüfen.';
    }
    return $result;
}

/**
 * Enges öffentliches Eintrittstor: kein freier Dienstname, keine freie Aktion.
 */
function e3dcActivateForecastEvidenceService() {
    $unit = 'e3dc-forecast-evidence.service';
    $baseFailure = function ($code, $message) use ($unit) {
        return [
            'success' => false,
            'noop' => false,
            'service' => $unit,
            'error_code' => $code,
            'error' => $message,
            'message' => $message,
            'status' => 'unknown',
            'active' => false,
            'enabled' => false,
            'enabled_known' => false,
            'state_before' => [],
            'steps' => [],
            'state_after' => [],
            'rollback' => ['attempted' => false, 'success' => false, 'steps' => []],
        ];
    };

    if (e3dcIsDockerEnvironment()) {
        return $baseFailure(
            'forecast_evidence_docker_blocked',
            'Im Docker-Betrieb wird die Prognosediagnose ausschließlich über den Containerstart aktiviert.'
        );
    }
    $loaded = loadE3dcConfig();
    $switch = strtolower(trim((string)($loaded['config']['forecast_diagnostics_enable'] ?? '0')));
    if (!empty($loaded['error']) || !in_array($switch, ['1', 'true', 'yes', 'on', 'ein'], true)) {
        return $baseFailure(
            'forecast_evidence_config_disabled',
            'PV-Prognosediagnose ist ausgeschaltet. Zuerst den Schalter „PV-Prognosediagnose“ in der Modul-Konfiguration oder im Config-Editor einschalten und speichern.'
        );
    }
    if (!e3dcForecastEvidenceUnitExists()) {
        return $baseFailure(
            'unit_missing',
            'Die Service-Datei der PV-Prognosediagnose fehlt; es wurde nichts installiert oder geändert.'
        );
    }
    if (!e3dcFindServiceWrapper()) {
        return $baseFailure(
            'service_wrapper_unavailable',
            'Der geprüfte Service-Wrapper ist nicht verfügbar; es wurde nichts geändert.'
        );
    }

    $lockPath = '/var/www/html/ramdisk/.forecast_evidence_activation.lock';
    $lock = @fopen($lockPath, 'c');
    $lockStat = is_resource($lock) ? @fstat($lock) : false;
    $lockPathStat = @lstat($lockPath);
    $lockIsRegular = is_array($lockStat)
        && (($lockStat['mode'] & 0170000) === 0100000)
        && (int)($lockStat['nlink'] ?? 0) === 1;
    $lockPathMatches = is_array($lockStat)
        && is_array($lockPathStat)
        && (int)($lockStat['dev'] ?? -1) === (int)($lockPathStat['dev'] ?? -2)
        && (int)($lockStat['ino'] ?? -1) === (int)($lockPathStat['ino'] ?? -2);
    if ($lock === false || !$lockIsRegular || !$lockPathMatches) {
        if (is_resource($lock)) {
            @fclose($lock);
        }
        return $baseFailure(
            'forecast_evidence_activation_lock_invalid',
            'Die feste Sperrdatei der PV-Prognosediagnose ist nicht sicher verwendbar; es wurde nichts geändert.'
        );
    }
    if (!@flock($lock, LOCK_EX | LOCK_NB)) {
        @fclose($lock);
        return $baseFailure(
            'forecast_evidence_activation_locked',
            'Eine andere Aktivierung der PV-Prognosediagnose läuft bereits.'
        );
    }

    try {
        $result = e3dcForecastEvidenceActivationTransaction(
            function () {
                return e3dcForecastEvidenceServiceState();
            },
            function ($action) use ($unit) {
                return e3dcRunServiceWrapperAction($action, [$unit]);
            },
            function () {
                return e3dcForecastEvidenceConfirmStableActiveState();
            }
        );
    } finally {
        @flock($lock, LOCK_UN);
        @fclose($lock);
    }

    $result['service'] = $unit;
    $after = is_array($result['state_after'] ?? null) ? $result['state_after'] : [];
    $result['status'] = (string)($after['active_raw'] ?? 'unknown');
    $result['active'] = ($after['active'] ?? null) === true;
    $result['enabled'] = ($after['enabled'] ?? null) === true;
    $result['enabled_known'] = in_array(
        (string)($after['enabled_raw'] ?? ''),
        ['enabled', 'disabled'],
        true
    );
    if (empty($result['success'])) {
        $result['error'] = (string)($result['message'] ?? 'Aktivierung fehlgeschlagen.');
    }
    $output = [];
    foreach (array_merge(
        (array)($result['steps'] ?? []),
        (array)($result['rollback']['steps'] ?? [])
    ) as $step) {
        $text = trim((string)($step['output'] ?? ''));
        if ($text !== '') {
            $output[] = (string)($step['action'] ?? 'Aktion') . ': ' . $text;
        }
    }
    $result['output'] = implode("\n", $output);
    return $result;
}

function handleServiceRestart() {
    if (isset($_GET['action']) && $_GET['action'] === 'restart_service') {
        requireWebAuth(true);
        header('Content-Type: application/json');
        if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
            http_response_code(405);
            echo json_encode(['success' => false, 'message' => 'Dienstneustart ist nur per POST erlaubt.']);
            exit;
        }
        e3dcRequireCsrfToken(true);

        $serviceWrapper = null;
        if (!file_exists('/.dockerenv')) {
            $journalServices = ['watchdog' => ['type' => 'tag', 'name' => 'PIGUARD'], 'notifier' => ['type' => 'unit', 'name' => 'e3dc-notifier'], 'bluelink' => ['type' => 'unit', 'name' => 'e3dc-bluelink']];
            // Vor jeder Zustandsänderung an Release-Root, Owner, Mode, Inode
            // und den root-eigenen Modul-Vertrag binden.
            $serviceWrapper = e3dcFindServiceWrapper($wrapperStatus);
            if (!$serviceWrapper) {
                echo json_encode([
                    'success' => false,
                    'message' => e3dcServiceWrapperFailureMessage($wrapperStatus),
                    'reason_code' => $wrapperStatus
                ]);
                exit;
            }
        }

        // RAM-Disk Variablen und Speicher-Flags vor Neustart löschen (Notfall-Reset)
        $flags = [
            '/var/www/html/ramdisk/manual_boost.flag',
            '/var/www/html/ramdisk/pv_boost.flag',
            '/var/www/html/ramdisk/wallbox_force.flag',
            '/var/www/html/data/morning_boost_state.json',
            '/var/www/html/data/home_soc_state.json'
        ];
        $flagRemovalErrors = [];
        foreach ($flags as $f) {
            $removed = e3dcRemoveRuntimeCommandFile($f);
            if (empty($removed['success'])) {
                $flagRemovalErrors[] = basename($f) . ': ' . (string)($removed['message'] ?? 'nicht entfernt');
            }
        }
        if ($flagRemovalErrors !== []) {
            http_response_code(500);
            echo json_encode([
                'success' => false,
                'message' => "Der Notfall-Reset wurde vor dem Dienstneustart abgebrochen. Folgende Zustandsdateien konnten nicht sicher entfernt werden:\n"
                    . implode("\n", $flagRemovalErrors),
            ], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
            exit;
        }

        if (file_exists('/.dockerenv')) {
            $restart = e3dcQueueDockerContainerRestart();
            $restart['restart_queued'] = !empty($restart['success']);
            if ($restart['restart_queued']) $restart['message'] = e3dcDockerContainerRestartMessage();
            if (empty($restart['success'])) http_response_code(500);
            echo json_encode($restart, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        } else {
            $services = [
                'e3dc-live',
                'energy_manager',
                'e3dc-wallbox-manager',
                'e3dc-ha',
                'e3dc-epex-manager',
                'e3dc-notifier',
                'e3dc-matter-bridge',
                'e3dc-storage-manager',
                'e3dc-storage-simulator',
                'e3dc-weather-manager'
            ];

            $restartResult = e3dcRunServiceWrapperAction('restart', $services);
            $restarted = $restartResult['changed'] ?? [];
            $ignored = $restartResult['ignored'] ?? [];
            $errors = $restartResult['errors'] ?? [];
            $flags = 0;
            if (defined('JSON_INVALID_UTF8_SUBSTITUTE')) $flags |= JSON_INVALID_UTF8_SUBSTITUTE;

            if (!$errors) {
                echo json_encode([
                    'success' => true,
                    'message' => 'Dienste neu gestartet: ' . implode(', ', $restarted)
                ], $flags);
            } else {
                echo json_encode([
                    'success' => false,
                    'message' => "Fehler beim Neustart:\n" . implode("\n", $errors)
                ], $flags);
            }
        }
        exit;
    }
}

/**
 * Startet Backup, Rechteprojektion und Releaseabgleich über den root-eigenen Systemjob.
 */
function handleFixPermissions() {
    if (isset($_GET['action']) && $_GET['action'] === 'fix_permissions') {
        e3dcRequirePostMutation(true);
        header('Content-Type: application/json');
        $confirmDriftRaw = isset($_POST['confirm_local_drift'])
            ? (string)$_POST['confirm_local_drift']
            : '0';
        $confirmationToken = isset($_POST['confirmation_token'])
            ? (string)$_POST['confirmation_token']
            : '';
        if (!in_array($confirmDriftRaw, ['0', '1'], true)) {
            echo json_encode([
                'success' => false,
                'message' => 'Die Freigabe lokaler Inhaltsabweichungen ist ungültig.',
            ]);
            exit;
        }
        echo json_encode(e3dcStartCanonicalWebUpdateJob(
            'permissions_repair',
            $confirmDriftRaw === '1',
            $confirmationToken
        ));
        exit;
    }
}

/**
 * Prüft den Status des Watchdog-Services (piguard).
 * Liefert JSON zurück: {installed: bool, active: bool, warning: bool, message: string}
 */
function handleWatchdogStatus() {
    if (isset($_GET['action']) && $_GET['action'] === 'watchdog_status') {
        header('Content-Type: application/json');

        $scriptPath = '/usr/local/bin/pi_guard.sh';
        $heartbeat = '/var/www/html/ramdisk/watchdog.heartbeat';
        if (!file_exists($scriptPath) && !file_exists($heartbeat)) {
            echo json_encode(['installed' => false]);
            exit;
        }

        $warning = false;
        $isActive = false;

        if (file_exists($heartbeat)) {
            $hbData = explode(';', trim(file_get_contents($heartbeat)));
            $age = time() - (int)$hbData[0];
            $isActive = ($age < 60);
            $warning = (isset($hbData[1]) && $hbData[1] === 'WARNING');
        } elseif (file_exists($scriptPath)) {
            exec("systemctl is-active piguard 2>&1", $out, $ret);
            $isActive = (trim(implode('', $out)) === 'active');
        }

        $message = $isActive ? 'Watchdog aktiv' : 'Watchdog inaktiv';
        if ($warning) $message = 'Watchdog warnt vor Fehlern!';

        // Warnung prüfen (Datei-Alter)
        // Wir lesen MONITOR_FILE aus dem Skript, um die Logik synchron zu halten
        $content = file_exists($scriptPath) ? @file_get_contents($scriptPath) : false;
        if (!$warning && $content && preg_match('/MONITOR_FILE="([^"]*)"/', $content, $m)) {
            $monFile = trim($m[1]);
            if ($monFile) {
                // Platzhalter {{day}} auflösen (wie im Bash-Skript)
                if (strpos($monFile, '{{day}}') !== false) {
                    $pattern = str_replace('{{day}}', '*', $monFile);
                    $files = glob($pattern);
                    if ($files) {
                        // Neueste Datei zuerst (analog zu ls -t)
                        usort($files, function($a, $b) { return filemtime($b) - filemtime($a); });
                        $monFile = $files[0];
                    } else {
                        // Fallback auf Wochentag
                        $days = [1=>'Mo', 2=>'Di', 3=>'Mi', 4=>'Do', 5=>'Fr', 6=>'Sa', 7=>'So'];
                        $monFile = str_replace('{{day}}', $days[date('N')], $monFile);
                    }
                }

                if (file_exists($monFile)) {
                    $age = time() - filemtime($monFile);
                    if ($age > 900) { // > 15 Min (900 Sek)
                        $warning = true;
                        $min = floor($age / 60);
                        $message = "Warnung: Protokoll seit {$min} Min. nicht aktualisiert!";
                    }
                }
            }
        }

        // --- NEU: Diagnose Fehler finden (Delta-Check) ---
        $errorLogs = [];
        $ackFile = '/var/www/html/ramdisk/diagnose_ack.json';
        $ackState = file_exists($ackFile) ? @json_decode(file_get_contents($ackFile), true) : null;
        if (!is_array($ackState)) $ackState = ['time' => 0, 'sizes' => []];

        $confData = loadE3dcConfig();
        $c = $confData['config'] ?? [];
        $isDocker = file_exists('/.dockerenv');
        $isLux = (isset($c['luxtronik']) && in_array(strtolower(trim($c['luxtronik'])), ['1', 'true']));
        $isEM = $isLux || (isset($c['auto_mode']) && in_array(strtolower(trim($c['auto_mode'])), ['1', 'true'])) || (isset($c['morning_boost_enable']) && in_array(strtolower(trim($c['morning_boost_enable'])), ['1', 'true']));
        $isBlue = !empty($c['bluelink_user']);
        $isMqtt = !empty($c['mqtt_hub_ip']) && $c['mqtt_hub_ip'] !== '0.0.0.0';
        $isHa = (isset($c['ha_mode']) && !in_array(strtolower(trim($c['ha_mode'])), ['off', '']));

        $logFiles = [
            'notifier'       => '/var/www/html/logs/notification_manager.log',
        ];
        if ($isEM) $logFiles['energy_manager'] = '/var/www/html/logs/energy_manager.log';
        if ($isHa) $logFiles['ha_manager'] = '/var/www/html/logs/ha_manager.log';
        if ($isBlue) $logFiles['bluelink'] = '/var/www/html/logs/bluelink_client.log';
        if ($isMqtt) $logFiles['mqtt_hub'] = '/var/www/html/logs/e3dc_mqtt_hub.log';
        if (!$isDocker) {
            $logFiles['watchdog'] = '/var/www/html/logs/piguard.log';
            $logFiles['update'] = '/var/www/html/logs/update.log';
            $logFiles['self_update'] = '/var/log/e3dc-control/web-update.log';
        }

        foreach ($logFiles as $key => $file) {
            $lastSize = $ackState['sizes'][$key] ?? 0;
            if (file_exists($file)) {
                $currSize = filesize($file);
                $newContent = "";
                if ($currSize > $lastSize) {
                    $f = @fopen($file, 'r');
                    if ($f) { fseek($f, $lastSize); $newContent = fread($f, min($currSize - $lastSize, 100000)); fclose($f); }
                } elseif ($currSize < $lastSize && $currSize > 0) { // Datei wurde durch Log-Rotation verkleinert
                    $f = @fopen($file, 'r');
                    if ($f) { $newContent = fread($f, min($currSize, 100000)); fclose($f); }
                }
                $hasError = false;
                if ($newContent && preg_match('/\b(error|exception|critical|traceback|failed)\b/i', $newContent)) {
                    $hasError = true;
                    // Sonderregel für Update-Skripte: Ignoriere harmlose "error" (z.B. Rechte-Warnings), solange keine echten Exceptions fliegen.
                    if (in_array($key, ['update', 'self_update']) && !preg_match('/\b(exception|critical|traceback)\b/i', $newContent)) {
                        $hasError = false;
                    }
                }
                if ($hasError) {
                    $errorLogs[] = $key;
                }
            }
        }

        if (!file_exists('/.dockerenv')) {
            $journalServices = ['watchdog' => ['type' => 'tag', 'name' => 'PIGUARD'], 'notifier' => ['type' => 'unit', 'name' => 'e3dc-notifier'], 'bluelink' => ['type' => 'unit', 'name' => 'e3dc-bluelink']];
            $since = !empty($ackState['time']) ? '@' . $ackState['time'] : '1 day ago';
            foreach ($journalServices as $key => $j) {
                if (in_array($key, $errorLogs)) continue;
                $cmd = ($j['type'] === 'tag') ? "journalctl -t " . escapeshellarg($j['name']) . " --since=" . escapeshellarg($since) . " -p 3 -n 1 --no-pager 2>/dev/null" : "journalctl -u " . escapeshellarg($j['name']) . " --since=" . escapeshellarg($since) . " -p 3 -n 1 --no-pager 2>/dev/null";
                $out = shell_exec($cmd);
                if (trim($out) && strpos($out, '-- No entries --') === false) $errorLogs[] = $key;
            }
        }

        echo json_encode([
            'installed' => true,
            'active' => $isActive,
            'warning' => $warning,
            'message' => $message,
            'diagnose_errors' => $errorLogs
        ]);
        exit;
    }
}

/**
 * Liefert das Watchdog-Log (journalctl) zurück.
 */
function handleWatchdogLog() {
    if (isset($_GET['action']) && $_GET['action'] === 'watchdog_log') {
        requireWebAuth(true);
        header('Content-Type: text/plain; charset=utf-8');
        // Letzte 50 Einträge, neueste zuerst
            $logFile = '/var/www/html/logs/piguard.log';
            if (file_exists($logFile)) {
                $lines = e3dcReadTextTailLines($logFile, 50, 512 * 1024, true);
                if ($lines) {
                    $text = implode("\n", array_reverse($lines));
                    // Repariere veraltete ISO-8859-1 Umlaute (z.B. "Mär") aus alten Logs
                    echo str_replace("\xE4", "ä", $text);
                }
            } else {
                passthru("journalctl -t PIGUARD -n 50 --no-pager --reverse 2>&1");
            }
        exit;
    }
}

/**
 * Liefert das Log des Energy Managers (AJAX).
 */
function handleEnergyManagerLog() {
    if (isset($_GET['action']) && $_GET['action'] === 'get_energy_manager_log') {
        requireWebAuth(true);
        header('Content-Type: text/plain; charset=utf-8');
        $logFile = '/var/www/html/logs/energy_manager.log';
        if (file_exists($logFile) && is_readable($logFile)) {
            $lines = e3dcReadTextTailLines($logFile, 150, 1024 * 1024);
            // Letzte 150 Zeilen für bessere Übersicht
            $last_lines = $lines;
            echo "--- Letzte 150 Einträge aus energy_manager.log ---\n\n";
            echo implode("\n", $last_lines);
        } else {
            echo "Log-Datei nicht gefunden oder nicht lesbar unter: " . htmlspecialchars($logFile);
        }
        exit;
    }
}
/**
 * Erzeugt das HTML für das Verbindungs-Badge (Online/Offline).
 * Einheitlich für Desktop und Mobile.
 */
function renderConnectionBadge() {
    return '<span id="ha-badge" class="badge bg-secondary rounded-pill me-1" style="display:none; cursor:pointer;" onclick="showHALog()" title="HA/Shadow Status (Klick für Log)">HA</span>' .
           '<span id="connection-status" class="badge bg-secondary rounded-pill" style="cursor:pointer;" onclick="handleConnectionClick()" title="Status: Klicken zum Aktualisieren">Verbinde...</span>';
}

/**
 * Generiert das HTML für das HA-Log Modal.
 */
function renderHAModal($dialogClass = 'modal-lg modal-dialog-scrollable') {
    return '
    <div class="modal fade" id="haModal" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog ' . $dialogClass . '">
            <div class="modal-content bg-body-secondary text-body border-secondary">
                <div class="modal-header border-secondary">
                    <h5 class="modal-title"><i class="fas fa-server me-2"></i>High Availability Log</h5>
                    <button type="button" class="btn-close e3dc-modal-close" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body e3dc-log-body p-2">
                    <pre id="ha-log-content" class="e3dc-log-pre">Lade...</pre>
                </div>
                <div class="modal-footer border-secondary">
                    <button type="button" class="btn btn-secondary w-100" data-bs-dismiss="modal">Schließen</button>
                </div>
            </div>
        </div>
    </div>';
}

/**
 * Prüft auf Versions-Anfrage (?check_version) und gibt den Zeitstempel zurück.
 * Beendet das Skript, falls zutreffend.
 */
function handleVersionCheck($file) {
    if (isset($_GET['check_version'])) {
        header('Content-Type: text/plain');
        echo filemtime($file);
        exit;
    }
}

/**
 * Generiert das HTML für das Watchdog-Protokoll Modal.
 */
function renderWatchdogModal($dialogClass = 'modal-lg modal-dialog-scrollable') {
    return renderE3dcModalThemeStyles() . '
    <div class="modal fade" id="watchdogModal" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog ' . $dialogClass . '">
            <div class="modal-content bg-body-secondary text-body border-secondary">
                <div class="modal-header border-secondary">
                    <h5 class="modal-title"><i class="fas fa-shield-alt me-2"></i>Watchdog Protokoll</h5>
                    <button type="button" class="btn-close e3dc-modal-close" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body e3dc-log-body p-2">
                    <pre id="watchdog-log-content" class="e3dc-log-pre">Lade...</pre>
                </div>
                <div class="modal-footer border-secondary">
                    <button type="button" class="btn btn-secondary w-100" data-bs-dismiss="modal">Schließen</button>
                </div>
            </div>
        </div>
    </div>';
}

/**
 * Generiert das HTML für das System-Update Modal.
 */
function renderUpdateModal($dialogClass = 'modal-lg modal-dialog-scrollable') {
    return renderE3dcModalThemeStyles() . '
    <div class="modal fade" id="updateModal" tabindex="-1" data-bs-backdrop="static" data-bs-keyboard="false">
        <div class="modal-dialog ' . $dialogClass . '">
            <div class="modal-content bg-body-secondary text-body border-secondary">
                <div class="modal-header border-secondary">
                    <h5 class="modal-title"><i class="fas fa-sync fa-spin me-2" id="update-spinner"></i><span id="update-modal-title">System Update</span></h5>
                    <button type="button" class="btn-close e3dc-modal-close" data-bs-dismiss="modal" aria-label="Close" id="update-close-btn" style="display:none;"></button>
                </div>
                <div class="modal-body e3dc-log-body p-2">
                    <div id="update-status-summary" class="alert alert-info mb-2" role="status" aria-live="polite">
                        <div class="d-flex justify-content-between align-items-start gap-2">
                            <div>
                                <div id="update-status-title" class="fw-bold">Update wird vorbereitet</div>
                                <div id="update-status-detail" class="small mt-1">Die Anlage arbeitet weiter.</div>
                            </div>
                            <span id="update-status-step" class="badge bg-info text-dark text-nowrap">Start</span>
                        </div>
                        <div class="progress mt-3" style="height: 8px;" aria-hidden="true">
                            <div id="update-progress-bar" class="progress-bar progress-bar-striped progress-bar-animated" style="width: 5%;"></div>
                        </div>
                        <div id="update-status-elapsed" class="small text-body-secondary mt-2">Laufzeit: 0 min 00 s</div>
                        <div id="update-status-plug-hint" class="small mt-2"><i class="fas fa-plug me-1"></i>Während des Vorgangs kein Fahrzeug anstecken: Solange die Dienste neu starten, regelt E3DC-Control keine Wallbox.</div>
                    </div>
                    <details id="update-details" class="border border-secondary rounded p-2">
                        <summary class="fw-semibold" style="cursor:pointer;">Technische Details</summary>
                        <pre id="update-log" class="e3dc-log-pre e3dc-log-terminal mt-2 mb-0">Starte Update-Prozess...</pre>
                    </details>
                </div>
                <div class="modal-footer border-secondary">
                    <button type="button" class="btn btn-secondary w-100" data-bs-dismiss="modal" id="update-finish-btn" disabled>Schließen</button>
                </div>
            </div>
        </div>
    </div>';
}

/**
 * Generiert das HTML für das Changelog Modal.
 */
function renderReleaseRollbackModal($dialogClass = 'modal-lg modal-dialog-scrollable') {
    return renderE3dcModalThemeStyles() . '
    <div class="modal fade" id="releaseRollbackModal" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog ' . $dialogClass . '">
            <div class="modal-content bg-body-secondary text-body border-secondary">
                <div class="modal-header border-secondary">
                    <h5 class="modal-title"><i class="fas fa-life-ring me-2 text-warning"></i>Rückfallversion</h5>
                    <button type="button" class="btn-close e3dc-modal-close" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body">
                    <div class="d-flex flex-wrap gap-2 align-items-center mb-3">
                        <span class="badge bg-secondary" id="rollback-current-version">Aktuell: --</span>
                        <span class="badge bg-success" id="rollback-stable-version">Stable: --</span>
                        <span class="badge bg-info text-dark" id="rollback-environment">--</span>
                    </div>
                    <label for="rollback-release-select" class="form-label small text-muted">Version wählen</label>
                    <select id="rollback-release-select" class="form-select mb-3"></select>
                    <div id="rollback-warning" class="alert alert-warning py-2 small mb-3">Release-Liste wird geladen...</div>
                    <pre id="rollback-command-preview" class="e3dc-log-pre e3dc-log-terminal p-2 border border-secondary rounded" style="min-height:160px;">Lade...</pre>
                    <pre id="rollback-run-log" class="e3dc-log-pre e3dc-log-terminal p-2 border border-secondary rounded mt-3" style="display:none;min-height:260px;"></pre>
                </div>
                <div class="modal-footer border-secondary d-flex gap-2">
                    <button type="button" class="btn btn-outline-secondary" id="rollback-copy-btn" onclick="copyReleaseRollbackCommands()"><i class="fas fa-copy me-2"></i>Befehle kopieren</button>
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Schließen</button>
                </div>
            </div>
        </div>
    </div>';
}

function renderChangelogModal($dialogClass = 'modal-lg modal-dialog-scrollable') {
    $logFile = 'CHANGELOG.md';
    $content = "Kein Changelog verfügbar.";
    if (file_exists($logFile)) {
        $content = htmlspecialchars(file_get_contents($logFile));
    }

    return '
    <div class="modal fade" id="changelogModal" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog ' . $dialogClass . '">
            <div class="modal-content bg-body-secondary text-body border-secondary">
                <div class="modal-header border-secondary">
                    <h5 class="modal-title">Changelog</h5>
                    <button type="button" class="btn-close e3dc-modal-close" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body">
                    <pre class="e3dc-changelog-pre" style="font-size:0.85rem;">' . $content . '</pre>
                </div>
            </div>
        </div>
    </div>';
}

/**
 * Generiert das HTML für das zentrale Diagnose & Log Modal.
 */
function renderDiagnoseModal($dialogClass = 'modal-lg modal-dialog-scrollable') {
    $confData = loadE3dcConfig();
    $c = $confData['config'] ?? [];
    $isDocker = file_exists('/.dockerenv');
    $isLux = (isset($c['luxtronik']) && in_array(strtolower(trim($c['luxtronik'])), ['1', 'true']));
    $isEM = $isLux || (isset($c['auto_mode']) && in_array(strtolower(trim($c['auto_mode'])), ['1', 'true'])) || (isset($c['morning_boost_enable']) && in_array(strtolower(trim($c['morning_boost_enable'])), ['1', 'true']));
    $isBlue = !empty($c['bluelink_user']);
    $isMqtt = !empty($c['mqtt_hub_ip']) && $c['mqtt_hub_ip'] !== '0.0.0.0';
    $isHa = (isset($c['ha_mode']) && !in_array(strtolower(trim($c['ha_mode'])), ['off', '']));

    $html = renderE3dcModalThemeStyles() . '
    <div class="modal fade" id="diagnoseModal" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog ' . $dialogClass . '">
            <div class="modal-content bg-body-secondary text-body border-secondary">
                <div class="modal-header border-secondary d-flex flex-column align-items-start">
                    <div class="d-flex justify-content-between w-100 align-items-center mb-2">
                        <h5 class="modal-title"><i class="fas fa-stethoscope me-2 text-info"></i>System Diagnose & Logs</h5>
                        <div class="d-flex align-items-center gap-3">
                            <button type="button" class="btn btn-sm btn-outline-warning rounded-pill px-3 fw-bold" onclick="ackDiagnose()" id="btn-ack-diagnose" style="display:none;"><i class="fas fa-check"></i> Quittieren</button>
                            <button type="button" class="btn-close e3dc-modal-close" data-bs-dismiss="modal" aria-label="Close"></button>
                        </div>
                    </div>
                    <select class="form-select form-select-sm bg-body text-body border-secondary w-100" id="diagnoseLogSelect" onchange="loadDiagnoseLog()">';

    if ($isEM) $html .= '<option value="energy_manager">Energy Manager</option>';
    $html .= '<option value="wallbox_manager">Native Wallbox Manager</option>';
    if ($isLux) $html .= '<option value="wp_status">Wärmepumpe Status & Fehler</option>';
    $html .= '<option value="notifier">Notification & Schedule Manager</option>';
    $html .= '<option value="wallbox_command_gate">Wallbox Command-Gate</option>';
    if ($isBlue) $html .= '<option value="bluelink">Bluelink (Fahrzeug)</option>';
    if ($isMqtt) $html .= '<option value="mqtt_hub">Smart Home MQTT Hub</option>';
    if (!$isDocker) $html .= '<option value="watchdog">Watchdog (PiGuard)</option>';
    if ($isHa) $html .= '<option value="ha_manager">High Availability (Cluster)</option>';
    $html .= '<option value="config_validation">Config-Validator</option>';
    $html .= '<option value="storage_decision_history">Speicher-Entscheidungen</option>';
    $html .= '<option value="ems_reaction_history">EMS-Reaktionszeit</option>';
    $html .= '<option value="energy_decision_history">Wärme-Entscheidungen</option>';
    $html .= '<option value="wallbox_decision_history">Wallbox-Entscheidungen</option>';
    $html .= '<option value="storage_manager">Storage Manager (Gehirn Live)</option>';
    $html .= '<option value="storage_simulator">Storage Simulator (Fahrplan)</option>';
    if (!$isDocker) {
        $html .= '<option value="update">Update Log (V4 System)</option>';
        $html .= '<option value="self_update">Web-UI Update Log</option>';
    } else {
        $html .= '<option value="docker">Docker Info</option>';
        $html .= '<option value="watchtower">Watchtower (Docker Updates)</option>';
    }
    if ($isLux) $html .= '<option value="wp_raw">Wärmepumpen-Rohdaten (JSON)</option>';

    $html .= '
                    </select>
                </div>
                <div class="modal-body e3dc-log-body p-2">
                    <pre id="diagnose-log-content" class="e3dc-log-pre">Ein Protokoll auswählen …</pre>
                </div>
                <div class="modal-footer border-secondary">
                    <button type="button" class="btn btn-outline-info w-100" onclick="loadDiagnoseLog()"><i class="fas fa-sync-alt me-2"></i> Aktualisieren</button>
                </div>
            </div>
        </div>
    </div>
    <script>
    function showDiagnoseModal() { const m = new bootstrap.Modal(document.getElementById("diagnoseModal")); m.show(); updateDiagnoseDropdown(); loadDiagnoseLog(); }
    function showDiagnoseLog(type) {
        const el = document.getElementById("diagnoseModal");
        let m = bootstrap.Modal.getInstance(el);
        if (!m) m = new bootstrap.Modal(el);
        m.show();
        updateDiagnoseDropdown();
        const sel = document.getElementById("diagnoseLogSelect");
        if (sel) { sel.value = type; }
        loadDiagnoseLog();
    }
    function updateDiagnoseDropdown() {
        const sel = document.getElementById("diagnoseLogSelect"); let hasErr = false;
        if (sel && window.currentDiagnoseErrors) {
            Array.from(sel.options).forEach(opt => {
                let txt = opt.text.replace(" ⚠️", "");
                if (window.currentDiagnoseErrors.includes(opt.value)) {
                    opt.text = txt + " ⚠️"; opt.classList.add("text-warning", "fw-bold"); hasErr = true;
                } else {
                    opt.text = txt; opt.classList.remove("text-warning", "fw-bold");
                }
            });
        }
        const ackBtn = document.getElementById("btn-ack-diagnose"); if (ackBtn) ackBtn.style.display = hasErr ? "inline-block" : "none";
    }
    function loadDiagnoseLog() { const t = document.getElementById("diagnoseLogSelect").value; const c = document.getElementById("diagnose-log-content"); c.innerText = "Lade Protokoll..."; fetch("?action=get_system_log&log=" + t).then(r => r.text()).then(txt => c.innerText = txt).catch(() => c.innerText = "Fehler beim Laden."); }
    function ackDiagnose() {
        fetch("?action=ack_diagnose&t=" + Date.now(), {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "X-Requested-With": "XMLHttpRequest",
                "X-CSRF-Token": String(window.E3DC_CSRF_TOKEN || "")
            }
        }).then(async response => {
            let payload = null;
            try { payload = await response.json(); } catch (_) { payload = null; }
            if (!response.ok || !payload || payload.success !== true) {
                throw new Error(payload && payload.message ? String(payload.message) : ("HTTP " + response.status));
            }
            return payload;
        }).then(() => {
            window.currentDiagnoseErrors = []; updateDiagnoseDropdown();
            document.querySelectorAll(".btn-diagnose").forEach(b => { if (b.dataset.origClass) b.className = b.dataset.origClass; });
        }).catch(error => {
            alert("Diagnosemeldungen wurden nicht quittiert: " + error.message);
        });
    }
    </script>';

    return $html;
}

/**
 * Lädt Preisdaten aus einer statischen Datei (z.B. awattardebug.23.txt),
 * um einen stabilen Tagesgraphen zu ermöglichen.
 */
function loadStaticPriceData($vat = 0) {
    $paths = getInstallPaths();
    $basePath = $paths['install_path'];

    // Zeitabhängige Priorisierung:
    // 18:00 - 06:00: Bevorzuge Mittags-Datei (11/12/13 Uhr), um Vorschau auf morgen zu haben.
    // 06:00 - 18:00: Bevorzuge Nacht-Datei (23/00 Uhr) für stabilen Tagesverlauf.
    $hour = (int)date('G');
    if ($hour >= 18 || $hour < 6) {
        $candidates = ['awattardebug.13.txt', 'awattardebug.14.txt', 'awattardebug.23.txt', 'awattardebug.0.txt'];
    } else {
        $candidates = ['awattardebug.23.txt', 'awattardebug.0.txt', 'awattardebug.12.txt', 'awattardebug.13.txt'];
    }

    $lines = false;
    $loadedFile = '';

    foreach ($candidates as $f) {
        if (file_exists($basePath . $f)) {
            $lines = @file($basePath . $f, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
            if ($lines === false) {
                // Fallback: Versuch via cat (falls PHP-Leserechte klemmen)
                exec("cat " . escapeshellarg($basePath . $f), $out, $ret);
                if ($ret === 0 && !empty($out)) $lines = $out;
            }

            if ($lines) {
                $loadedFile = $f;
                break;
            }
        }
    }

    if (!$lines) return false;

    $prices = [];
    $startHour = null;
    $interval = null;
    $lastH = null;

    foreach ($lines as $line) {
        // BOM entfernen (UTF-8)
        $line = preg_replace('/^\xEF\xBB\xBF/', '', $line);
        $line = trim($line);

        // Header überspringen
        if (empty($line) || (!is_numeric(substr($line, 0, 1)) && substr($line, 0, 1) !== '-')) {
            if (!empty($prices)) break; // Stop bei neuem Block (z.B. "Data")
            continue;
        }

        // Trenner erkennen (Semikolon oder Whitespace)
        $parts = (strpos($line, ';') !== false) ? explode(';', $line) : preg_split('/\s+/', $line);

        if (count($parts) >= 2 && is_numeric($parts[0])) {
            $rawT = (float)str_replace(',', '.', trim($parts[0]));
            $val = (float)str_replace(',', '.', trim($parts[1]));

            // Timestamp (> 48) zu Stunde (0-23.99) konvertieren
            if ($rawT > 48) {
                $h = (float)gmdate('G', (int)$rawT) + ((int)gmdate('i', (int)$rawT)/60);
            } else {
                $h = $rawT;
            }


            // Duplikat-Check: Wenn wir wieder beim Start sind (z.B. neuer Block)
            if ($startHour !== null && abs($h - $startHour) < 0.001 && count($prices) > 0) break;

            if ($vat > 0) $val = $val * (1 + ($vat / 100));
            $prices[] = $val;

            if ($startHour === null) {
                $startHour = $h;
            } elseif ($interval === null) {
                $diff = $h - $lastH;
                if ($diff < 0) $diff += 24; // Tageswechsel
                if ($diff > 0.001) $interval = $diff;
            }
            $lastH = $h;
        }
    }

    return empty($prices) ? false : [
        'prices' => $prices,
        'start_hour' => $startHour,
        'interval' => ($interval ?: 1),
        'source' => $loadedFile
    ];
}

/**
 * Liest verfügbare History-Backup-Dateien aus dem Backup-Verzeichnis.
 * Liefert ein Array mit 'file' (Dateiname) und 'label' (formatiertes Datum).
 */
function getHistoryBackupFiles($backupDir = '/var/www/html/data/history_backups/') {
    $historyFiles = [];
    if (is_dir($backupDir)) {
        $files = glob($backupDir . 'history_*.txt');
        if ($files) {
            rsort($files); // Neueste zuerst
            foreach ($files as $file) {
                $basename = basename($file);
                if (preg_match('/history_(\d{4}-\d{2}-\d{2})\.txt/', $basename, $m)) {
                    if ($m[1] === date('Y-m-d')) continue;
                    $label = date('d.m.Y', strtotime($m[1]));
                    $historyFiles[] = ['file' => $basename, 'label' => $label];
                }
            }
        }
    }
    return $historyFiles;
}

/**
 * Hilfsfunktion zum Parsen von Kommazahlen aus Config-Dateien.
 */
function parseConfigFloat($val) {
    return (float)str_replace(',', '.', $val);
}

/**
 * Sucht nach archivierten awattardebug-Dateien.
 */
function getArchivedDebugFiles($basePath) {
    $files = [];
    if (is_dir($basePath)) {
        foreach (glob(rtrim($basePath, '/') . '/awattardebug.*.txt') as $f) {
            if (preg_match('/awattardebug\.(\d+)\.txt$/', $f, $m)) {
                $ts = filemtime($f);
                $files[] = [
                    'file' => basename($f),
                    'ts' => $ts,
                    'label' => date('d.m. H:i', $ts) . " (Run {$m[1]})"
                ];
            }
        }
        usort($files, fn($a, $b) => $b['ts'] <=> $a['ts']);
    }
    return $files;
}

/**
 * Speichert eine Einstellung in der V4-Konfiguration (AJAX).
 */
function handleSaveSetting() {
    if (isset($_POST['action']) && $_POST['action'] === 'save_setting') {
        requireWebAuth(true);
        e3dcRequireCsrfToken(true);
        if (!isset($_POST['key'], $_POST['value'])) exit;

        $key = trim($_POST['key']);
        $val = trim($_POST['value']);

        if (!in_array($key, ['darkmode', 'show_forecast'], true) || !in_array($val, ['0', '1'], true)) {
            http_response_code(400);
            echo 'error';
            exit;
        }

        if (saveE3dcConfigValue($key, $val)) echo "ok";
        else { http_response_code(500); echo "error"; }
        exit;
    }
}

/**
 * Verarbeitet ausschließlich die manuelle Zusatz-WR-Notsperre.
 * Hardwarebefehle bleiben dem Storage Manager vorbehalten.
 */
function e3dcSetDirectMarketingAuxInverterManualLock($path, $locked, $timestamp = null, $options = []) {
    $path = (string)$path;
    $locked = (bool)$locked;
    $options = is_array($options) ? $options : [];
    $identity = e3dcWebMutationIdentity($options);
    if (empty($identity['success'])) return $identity;
    if ($locked) {
        $payload = [
            'schema' => 'direct_marketing_aux_inverter_shelly_manual_lock_v1',
            'locked' => true,
            'ts' => is_int($timestamp) && $timestamp > 0 ? $timestamp : time(),
            'source' => 'dashboard',
        ];
        $json = @json_encode($payload, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
        if (!is_string($json)) return ['success' => false, 'status' => 'encode_failed'];
        $publishOptions = $options;
        $publishOptions['require_json'] = true;
        $publishOptions['temporary_prefix'] = '.aux_inverter_lock.';
        $publishOptions['expected_existing_mode'] = 0660;
        $publishOptions['expected_existing_gid'] = (int)$identity['group_gid'];
        $result = e3dcPublishConfirmedAtomicFile($path, $json . "\n", 0660, $publishOptions);
        $result['locked'] = true;
        return $result;
    }

    clearstatcache(true, $path);
    $before = @lstat($path);
    if (!is_array($before)) return ['success' => true, 'status' => 'already_unlocked', 'locked' => false];
    $metadataOk = ((((int)($before['mode'] ?? 0)) & 0170000) === 0100000)
        && (int)($before['nlink'] ?? 0) === 1
        && (int)($before['gid'] ?? -1) === (int)$identity['group_gid']
        && ((((int)($before['mode'] ?? 0)) & 0777) === 0660)
        && !is_link($path);
    if (!$metadataOk) {
        return ['success' => false, 'status' => 'unlock_metadata_invalid', 'locked' => true];
    }
    if (($options['fail_operation'] ?? '') === 'remove') {
        return ['success' => false, 'status' => 'unlock_remove_failed', 'locked' => true];
    }
    $removed = e3dcRemoveRuntimeCommandFile($path);
    clearstatcache(true, $path);
    if (empty($removed['success']) || @lstat($path) !== false) {
        return ['success' => false, 'status' => 'unlock_remove_unconfirmed', 'locked' => true];
    }
    return ['success' => true, 'status' => 'unlocked', 'locked' => false];
}

function handleDirectMarketingDashboardAction() {
    $action = (string)($_POST['action'] ?? '');
    if ($action !== 'set_direct_marketing_aux_inverter_shelly_lock') {
        return;
    }

    requireWebAuth(true);
    e3dcRequireCsrfToken(true);
    header('Content-Type: application/json; charset=utf-8');

    $locked = in_array(strtolower(trim((string)($_POST['locked'] ?? '0'))), ['1', 'true', 'yes', 'on'], true);
    $path = '/var/www/html/data/direct_marketing_aux_inverter_shelly_manual_lock.json';
    $result = e3dcSetDirectMarketingAuxInverterManualLock($path, $locked);
    $ok = !empty($result['success']);
    if (!$ok) http_response_code(500);
    echo json_encode([
        'success' => $ok,
        'locked' => $ok ? $locked : !empty($result['locked']),
        'status' => (string)($result['status'] ?? ($ok ? 'ok' : 'unknown')),
        'error' => $ok ? null : 'Zusatz-WR-Sperre konnte nicht sicher bestätigt werden. Bitte Rechte prüfen und reparieren.',
    ], JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    exit;
}


/**
 * Führt das System-Update aus (AJAX).
 * Ersetzt run_update.php
 */
function handleRunUpdate() {
    if (isset($_GET['action']) && $_GET['action'] === 'run_update') {
        // Caching verhindern (Wichtig für Cloudflare/Browser)
        header('Cache-Control: no-cache, no-store, must-revalidate');
        header('Pragma: no-cache');
        header('Expires: 0');
        header('Content-Type: application/json');
        $mode = (string)($_GET['mode'] ?? $_POST['mode'] ?? '');
        if ($mode === 'poll') {
            requireWebAuth(true);
        } elseif ($mode === 'start') {
            e3dcRequirePostMutation(true);
        } else {
            http_response_code(400);
            echo json_encode(['status' => 'error', 'running' => false, 'message' => 'Ungültiger Update-Modus.']);
            exit;
        }
        if (e3dcIsDockerEnvironment()) {
            echo json_encode([
                'status' => 'docker',
                'running' => false,
                'message' => e3dcDockerHostUpdateMessage(),
                'commands' => e3dcDockerHostUpdateCommandText(),
            ]);
            exit;
        }
        $logFile = '/var/log/e3dc-control/web-update.log';
        $pidFile = '/run/e3dc-web-update/pid';
        $statusFile = '/run/e3dc-web-update/status';
        if ($mode === 'start') {
            $started = e3dcStartCanonicalWebUpdateJob('update');
            echo json_encode([
                'status' => !empty($started['success']) ? 'started' : (!empty($started['docker']) ? 'docker' : 'error'),
                'running' => !empty($started['running']),
                'message' => (string)($started['message'] ?? ''),
                'commands' => $started['commands'] ?? null,
                'run_id' => $started['run_id'] ?? null,
            ]);
        } elseif ($mode === 'poll') {
            $runIdBefore = e3dcReadSelfUpdateRunId();
            clearstatcache(true, $logFile);
            $log = '';
            $debugInfo = "";

            if (file_exists($logFile)) {
                $size = filesize($logFile);
                $content = file_get_contents($logFile);

                if ($content === false) {
                    $log = "FEHLER: Log-Datei existiert, kann aber nicht gelesen werden (Rechte?).";
                } elseif (empty($content)) {
                    $log = "Status: Warte auf Start... (Log-Datei ist leer, Größe: $size Bytes)";
                } else {
                    $log = $content;
                }
            } else {
                $log = "Status: Initialisiere... (Log-Datei noch nicht erstellt)";
            }
            $running = false;
            if (file_exists($pidFile)) {
                $pid = (int)trim(file_get_contents($pidFile));
                if (file_exists("/proc/$pid")) $running = true;
            }
            $exitCode = null;
            if (file_exists($statusFile)) {
                $rawStatus = trim((string)file_get_contents($statusFile));
                if ($rawStatus !== '' && preg_match('/^-?\d+$/', $rawStatus)) {
                    $exitCode = (int)$rawStatus;
                }
            }
            $runIdAfter = e3dcReadSelfUpdateRunId();
            $snapshotConsistent = ($runIdBefore === $runIdAfter);
            if (!$snapshotConsistent) {
                $log = 'Der Systemjob wechselte während der Statusabfrage. Der konsistente Stand wird im nächsten Intervall gelesen.';
                $running = false;
                $exitCode = null;
            }

            // JSON Flags für Robustheit (verhindert Absturz bei Emojis/Sonderzeichen)
            $flags = 0;
            if (defined('JSON_INVALID_UTF8_SUBSTITUTE')) $flags |= JSON_INVALID_UTF8_SUBSTITUTE;
            if (defined('JSON_PARTIAL_OUTPUT_ON_ERROR')) $flags |= JSON_PARTIAL_OUTPUT_ON_ERROR;

            $json = json_encode([
                'running' => $running,
                'log' => $log,
                'exit_code' => $exitCode,
                'completed' => !$running && $exitCode !== null,
                'success' => !$running && $exitCode === 0,
                'run_id' => $runIdAfter,
                'snapshot_consistent' => $snapshotConsistent,
            ], $flags);

            if ($json === false) {
                echo json_encode(['running' => $running, 'log' => "JSON-Fehler: " . json_last_error_msg()]);
            } else {
                echo $json;
            }
        }
        exit;
    }
}

/**
 * Gibt die Tagesstatistik für ein bestimmtes Datum zurück (AJAX)
 */
function handleDailyStats() {
    if (isset($_GET['action']) && $_GET['action'] === 'get_daily_stats') {
        requireDashboardReadAuth(true);
        header('Content-Type: application/json');
        $file = $_GET['file'] ?? '';
        if ($file === 'today' || empty($file)) {
            $statsFile = '/var/www/html/ramdisk/daily_stats.json';
            if (file_exists($statsFile)) {
                $statsData = @json_decode((string)@file_get_contents($statsFile), true);
                if (is_array($statsData)) {
                    $confData = loadE3dcConfig();
                    $statsData = e3dcWallboxMeasureStatsDisplay($statsData);
                    e3dcApplyEegRevenueToDailyStats($statsData, $confData['config'] ?? []);
                    echo json_encode($statsData);
                } else {
                    echo file_get_contents($statsFile);
                }
            }
            else echo json_encode(['error' => 'No live data']);
        } else {
            if (!preg_match('/^history_\d{4}-\d{2}-\d{2}\.txt$/', $file)) { echo json_encode(['error' => 'Invalid']); exit; }
            $path = '/var/www/html/data/history_backups/' . $file;
            if (file_exists($path)) {
                $lines = file($path, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
                $statsData = calculateDailyEnergyStats($lines, ['require_day_start' => true]);
                $confData = loadE3dcConfig();
                $day = substr($file, 8, 10);
                $noon = strtotime($day . ' 12:00:00');
                if ($noon !== false && date('Y-m-d', $noon) === $day) {
                    $previousFile = dirname($path) . '/history_' . date('Y-m-d', strtotime('-1 day', $noon)) . '.txt';
                    $priorLines = is_file($previousFile) && !is_link($previousFile)
                        ? (@file($previousFile, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: []) : [];
                    $statsData['wp_winter_night'] = e3dcWpWinterNight(array_merge($priorLines, $lines),
                        $day, $confData['config'] ?? [], time());
                }
                $statsData = e3dcWallboxMeasureStatsDisplay($statsData);
                e3dcApplyEegRevenueToDailyStats($statsData, $confData['config'] ?? []);
                echo json_encode($statsData);
            } else {
                echo json_encode(['error' => 'Not found']);
            }
        }
        exit;
    }
}

// ==================== AWATTAR & PROGNOSE PARSING ====================

/**
 * Konvertiert Config-Werte robust in Float (behandelt Komma/Punkt).
 */
function parseNumericConfigValue($value, $default) {
    if (is_int($value) || is_float($value)) return (float)$value;
    if (!is_string($value)) return (float)$default;
    $cleaned = trim($value, " \t\n\r\0\x0B\"'");
    if ($cleaned === '') return (float)$default;
    $normalized = str_replace(',', '.', $cleaned);
    return is_numeric($normalized) ? (float)$normalized : (float)$default;
}

/**
 * Abrechnungspreis eines lokal eingestellten Tarifs zur Uhrzeit in ct/kWh, gleiche Auslegung wie
 * configured_billing_price_for_timestamp in tariff_schedule.py; Börsentarife liefern null.
 */
function e3dcConfiguredTariffPriceCt($config, $ts) {
    $config = is_array($config) ? $config : [];
    $tariff = strtolower(trim((string)($config['stromtarif_typ'] ?? 'static')));
    if ($tariff === '') $tariff = 'static';
    $static = ['static', 'fix', 'fixed', 'flat'];
    $special = ['special', 'spezial', 'special_tariff'];
    if (!in_array($tariff, $static, true) && $tariff !== 'octopus_heat' && !in_array($tariff, $special, true)) return null;
    $basis = parseNumericConfigValue($config['strompreis_basis'] ?? 25.0, 25.0);
    if (in_array($tariff, $static, true)) return $basis;
    try {
        $zeit = (new DateTimeImmutable('@' . (int)$ts))->setTimezone(new DateTimeZone('Europe/Berlin'));
    } catch (Exception $e) {
        return $basis;
    }
    $hour = (int)$zeit->format('G');
    if ($tariff === 'octopus_heat') {
        if (($hour >= 2 && $hour < 6) || ($hour >= 12 && $hour < 16)) return parseNumericConfigValue($config['strompreis_cheap'] ?? $basis, $basis);
        if ($hour >= 18 && $hour < 21) return parseNumericConfigValue($config['strompreis_uht'] ?? $basis, $basis);
        return $basis;
    }
    // Sondertarif: Paare „Startzeit Preis“; vor dem ersten Eintrag gilt der letzte Preis des Vortags.
    $raw = $config['strompreis_spezial'] ?? '';
    $text = is_scalar($raw) ? trim((string)$raw) : '';
    $entries = [];
    if ($text !== '' && preg_match_all('/(?<!\d)([0-2]?\d)(?:[:.](\d{1,2}))?\s+(-?\d+(?:[,.]\d+)?)/u', $text, $matches, PREG_SET_ORDER)) {
        foreach ($matches as $match) {
            $h = (int)$match[1];
            $m = (isset($match[2]) && $match[2] !== '') ? (int)$match[2] : 0;
            if ($h > 23 || $m > 59) continue;
            $entries[$h * 60 + $m] = (float)str_replace(',', '.', $match[3]);
        }
    }
    if (!$entries) return $basis;
    ksort($entries);
    $minute = $hour * 60 + (int)$zeit->format('i');
    $price = end($entries);
    foreach ($entries as $start => $value) {
        if ($minute < $start) break;
        $price = $value;
    }
    return (float)$price;
}

/** Tarif mit Börsenpreis je Slot (Tibber, EPEX); dieselbe Liste wie SPOT_MARKET_TARIFF_TYPES in tariff_schedule.py. */
function e3dcDynamicTariff($config) {
    $tariff = strtolower(trim((string)($config['stromtarif_typ'] ?? 'static')));
    return in_array($tariff, ['tibber', 'awattar', 'dynamic', 'epex'], true);
}

/**
 * Börsenpreis-Index für die Anzeige: 100 = niedrigster, 0 = höchster Börsenpreis der nächsten 48 Stunden.
 * Bei dynamischem Tarif zeigt die Preiskurve dasselbe. Ohne Börsenpreise gibt es keinen Index. Beides: null.
 */
function e3dcBoersenpreisIndex($config, $pureEcoScore) {
    if (e3dcDynamicTariff($config) || !is_numeric($pureEcoScore)) return null;
    return (float)$pureEcoScore;
}

function e3dcEegConfigString($config, $key, $default = '') {
    if (!is_array($config) || !array_key_exists($key, $config)) return $default;
    $value = $config[$key];
    if (is_array($value) && array_key_exists('value', $value)) {
        $value = $value['value'];
    }
    $value = trim((string)$value);
    return $value !== '' ? $value : $default;
}

function e3dcEegConfigBool($config, $key, $default = false) {
    $value = strtolower(e3dcEegConfigString($config, $key, $default ? '1' : '0'));
    return in_array($value, ['1', 'true', 'yes', 'on', 'ein'], true);
}

function e3dcEegConfigFloat($config, $key, $default = 0.0) {
    $raw = str_replace(',', '.', e3dcEegConfigString($config, $key, ''));
    return is_numeric($raw) ? (float)$raw : (float)$default;
}

function e3dcEegParseDecimal($value) {
    $value = str_replace(["\xc2\xa0", ' '], '', trim((string)$value));
    $value = str_replace(',', '.', $value);
    return is_numeric($value) ? (float)$value : null;
}

/**
 * Dachflächen aus der Flächentabelle „PV-Flächen und Wechselrichtergruppen“ (pv_forecast_topology_config), wie sie
 * Prognose und Schneeschalter lesen: null ohne eingerichtete Gruppen (dann gelten die Dachflächen-Zeilen), sonst
 * je Fläche name, neig, azi, kwp, kopplung, strings. Gruppen mit ungültiger Kopplung und Flächen ohne gültige
 * Neigung, Ausrichtung und kWp fehlen. Konfigurationswerte dürfen als ['value' => …] vorliegen. loadE3dcConfig()
 * übergeht Werte, die als Objekt gespeichert sind; fehlt der Schlüssel deshalb, gilt der gespeicherte Wert aus der
 * Konfigurationsdatei (wie bei getEnergyFlowUiConfig()).
 */
function e3dcPvTableSurfaces($config): ?array
{
    static $ausDatei = [];
    $tabelle = is_array($config) ? ($config['pv_forecast_topology_config'] ?? null) : null;
    if ($tabelle === null && is_array($config) && !array_key_exists('pv_forecast_topology_config', $config)) {
        if (!array_key_exists('wert', $ausDatei)) {
            $ausDatei['wert'] = array_change_key_case(loadE3dcRawConfigData(), CASE_LOWER)['pv_forecast_topology_config'] ?? null;
        }
        $tabelle = $ausDatei['wert'];
    }
    if (is_array($tabelle) && array_key_exists('value', $tabelle) && !isset($tabelle['generator_groups'])) $tabelle = $tabelle['value'];
    if (is_string($tabelle)) $tabelle = trim($tabelle) === '' ? null : json_decode($tabelle, true);
    $gruppen = is_array($tabelle) && is_array($tabelle['generator_groups'] ?? null) ? $tabelle['generator_groups'] : [];
    if (!$gruppen) return null;
    $zahl = function ($v) {
        if (is_bool($v) || $v === null || $v === '') return null;
        if (is_string($v)) $v = str_replace(',', '.', trim($v));
        return is_numeric($v) && is_finite((float)$v) ? (float)$v : null;
    };
    $text = fn($v, int $max) => is_scalar($v) ? substr(trim((string)$v), 0, $max) : '';
    $flaechen = [];
    foreach ($gruppen as $gruppe) {
        if (!is_array($gruppe)) continue;
        $kopplung = strtoupper(str_replace('-', '_', $text($gruppe['coupling'] ?? '', 20)));
        // Eine Gruppe ohne Flächenliste, aber mit eigener Geometrie ist selbst die Fläche (wie die Prognose)
        $roh = $gruppe['surfaces'] ?? (array_intersect_key($gruppe, ['tilt' => 1, 'azimuth' => 1, 'kwp' => 1]) ? [$gruppe] : null);
        if (!in_array($kopplung, ['E3DC_DC', 'EXTERNAL_AC'], true) || !is_array($roh)) continue;
        foreach ($roh as $flaeche) {
            if (!is_array($flaeche)) continue;
            [$neig, $azi, $kwp] = [$zahl($flaeche['tilt'] ?? null), $zahl($flaeche['azimuth'] ?? null), $zahl($flaeche['kwp'] ?? null)];
            if ($neig === null || $azi === null || $kwp === null || $kwp <= 0) continue;
            // Strings stehen je Fläche; bei einer Gruppe mit genau einer Fläche auch an der Gruppe
            $strings = $flaeche['strings'] ?? (count($roh) === 1 ? ($gruppe['strings'] ?? '') : '');
            $flaechen[] = ['name' => $text($gruppe['inverter_group'] ?? '', 40), 'neig' => $neig, 'azi' => $azi, 'kwp' => $kwp,
                'kopplung' => $kopplung, 'strings' => $text($strings, 20)];
        }
    }
    return $flaechen;
}

/** Gesamt-kWp der Flächentabelle oder null ohne eingerichtete Gruppen (dann gelten die Dachflächen-Zeilen). */
function e3dcPvTableKwp($config): ?float
{
    $flaechen = e3dcPvTableSurfaces($config);
    return $flaechen === null ? null : round(array_sum(array_column($flaechen, 'kwp')), 4);
}

function e3dcEegForecastCapacityKwp($config) {
    $tabelle = e3dcPvTableKwp($config);
    if ($tabelle !== null) return $tabelle;
    $total = 0.0;
    foreach (['forecast1', 'forecast2', 'forecast3', 'forecast4', 'forecast5'] as $key) {
        $raw = e3dcEegConfigString($config, $key, '');
        if ($raw === '') continue;
        $parts = preg_split('/[\/;|\s]+/', str_replace(',', '.', $raw));
        $lastNumber = null;
        foreach ($parts as $part) {
            $num = e3dcEegParseDecimal($part);
            if ($num !== null && $num > 0) {
                $lastNumber = $num;
            }
        }
        if ($lastNumber !== null) {
            $total += $lastNumber;
        }
    }
    return $total;
}

function e3dcEegParseTariffTiers($raw) {
    $tiers = [];
    $lines = preg_split('/\r\n|\r|\n/', (string)$raw);
    foreach ($lines as $line) {
        $line = preg_replace('/#.*/', '', trim($line));
        if ($line === '') continue;
        preg_match_all('/-?\d+(?:[,.]\d+)?/', $line, $matches);
        $numbers = array_map('e3dcEegParseDecimal', $matches[0] ?? []);
        $numbers = array_values(array_filter($numbers, function($n) { return $n !== null; }));
        if (count($numbers) >= 2) {
            $limit = (float)$numbers[0];
            $rate = (float)$numbers[1];
        } elseif (count($numbers) === 1 && empty($tiers)) {
            $limit = 0.0;
            $rate = (float)$numbers[0];
        } else {
            continue;
        }
        if ($rate > 0) {
            $tiers[] = ['limit_kwp' => max(0.0, $limit), 'rate_ct' => $rate];
        }
    }
    usort($tiers, function($a, $b) {
        return ($a['limit_kwp'] <=> $b['limit_kwp']);
    });
    return $tiers;
}

function e3dcEegWeightedTariffCt($tiers, $capacityKwp) {
    if (empty($tiers)) return 0.0;
    if (count($tiers) === 1 && (float)$tiers[0]['limit_kwp'] <= 0.0) {
        return (float)$tiers[0]['rate_ct'];
    }
    $maxTier = 0.0;
    foreach ($tiers as $tier) {
        $maxTier = max($maxTier, (float)$tier['limit_kwp']);
    }
    $capacity = $capacityKwp > 0.0 ? $capacityKwp : $maxTier;
    if ($capacity <= 0.0) return 0.0;

    $prev = 0.0;
    $weighted = 0.0;
    foreach ($tiers as $tier) {
        $limit = (float)$tier['limit_kwp'];
        $rate = (float)$tier['rate_ct'];
        $segment = max(0.0, min($capacity, $limit) - $prev);
        if ($segment > 0.0) {
            $weighted += $segment * $rate;
            $prev += $segment;
        }
        if ($prev >= $capacity) break;
    }
    if ($prev < $capacity && !empty($tiers)) {
        $last = $tiers[count($tiers) - 1];
        $weighted += ($capacity - $prev) * (float)$last['rate_ct'];
    }
    return $weighted / $capacity;
}

/** Die Dachflächen umfassen beide Teile. Die Erweiterung gehört bereits zur Gesamtleistung. */
function e3dcBuildEegRevenueConfig($config, $day = null) {
    require_once __DIR__ . '/eeg_tariff_tables.php';
    $day = $day ?? date('Y-m-d');
    $key = 'direct_marketing_eeg_';
    $enabled = e3dcEegConfigBool($config, $key . 'enable', false);
    $rateSource = e3dcEegConfigString($config, $key . 'rate_source', 'manual');
    $tiers = in_array($rateSource, ['bnetza_archive', 'bnetza_current_2026_02'], true)
        ? e3dc_eeg_tariff_tiers_for_config($config)
        : e3dcEegParseTariffTiers(e3dcEegConfigString($config, $key . 'tariff_tiers', ''));
    $total = e3dcEegForecastCapacityKwp($config);
    $first = e3dcEegConfigString($config, $key . 'commissioning_date');
    $second = e3dcEegConfigString($config, $key . 'part2_commissioning_date');
    $power = e3dcEegConfigString($config, $key . 'part2_kwp');
    $manual = e3dcEegConfigString($config, $key . 'part2_tariff_ct');
    $meter = e3dcEegConfigString($config, $key . 'smart_meter_date');
    $voluntary = e3dcEegConfigBool($config, $key . 'negative_price_voluntary');
    $years = max(0, (int)round(e3dcEegConfigFloat($config, $key . 'support_years', 20)));
    $valid = static function($date) {
        return preg_match('/^\d{4}-\d{2}-\d{2}$/D', $date)
            && checkdate((int)substr($date, 5, 2), (int)substr($date, 8), (int)$date);
    };
    $until = static fn($date) => sprintf('%04d-12-31', (int)$date + $years);
    $expanded = $second !== '' || $power !== '' || $manual !== '';
    $kw2 = $expanded ? e3dcEegParseDecimal($power) : 0.0;
    $warnings = [];
    if ($expanded && (!$valid($second) || !is_finite($kw2 ?? 0) || $kw2 <= 0))
        $warnings[] = 'Für die Erweiterung Datum und positive Leistung eintragen.';
    if ($kw2 > $total) $warnings[] = 'Die zweite Leistung übersteigt die Gesamtleistung der Dachflächen.';
    if ($meter !== '' && !$valid($meter)) $warnings[] = 'Einbaudatum des Messsystems prüfen.';
    if ($first !== '' && !$valid($first)) $warnings[] = 'Erstes Inbetriebnahmedatum prüfen.';
    $table = $config;
    $table[$key . 'rate_source'] = 'bnetza_archive';
    $table[$key . 'commissioning_date'] = $second;
    $tiers2 = $expanded ? e3dc_eeg_tariff_tiers_for_config($table) : [];
    $auto = $tiers2 && $kw2 > 0 && is_finite($kw2) ? round(e3dcEegWeightedTariffCt($tiers2, $kw2), 4) : null;
    $rate2 = $manual === '' ? $auto : e3dcEegParseDecimal($manual);
    if ($expanded && ($rate2 === null || !is_finite($rate2) || $rate2 < 0)) {
        $warnings[] = $manual === '' && $valid($second) && !$tiers2
            ? 'Für dieses Inbetriebnahmedatum der Erweiterung ist keine amtliche Tabelle hinterlegt. Vergütung von Hand eintragen.'
            : 'Kein gültiger Satz für die Erweiterung. Vergütung von Hand eintragen.';
    }
    $usable = !$warnings;
    if (!$usable && $expanded) $warnings[] = 'Bis dahin zählt die Gesamtanlage mit der ersten Vergütung.';
    if ($second !== '' && $second < $first) $warnings[] = 'Die Erweiterung liegt vor dem ersten Inbetriebnahmedatum.';
    if (max($second, $first, $meter) > $day) $warnings[] = 'Ein eingetragenes Datum liegt in der Zukunft.';
    if (!$usable) $kw2 = 0.0;
    $kw1 = max(0, $total - $kw2);
    $rate1 = round(e3dcEegWeightedTariffCt($tiers, $kw1), 4);
    if ($expanded && $kw1 > 0 && !$tiers) {
        $warnings[] = 'Für den ersten Teil fehlen Vergütungsstufen.';
        $usable = false;
    }
    $legacy = !$expanded && !$voluntary && $meter === '';
    $activePower = $weighted = $affected = $loss = $possible = 0.0;
    $starts = [];
    $supported = false;
    foreach ([[$first, $kw1, $rate1, $voluntary], [$second, $kw2, $rate2, false]] as $i => [$date, $kw, $rate, $opt]) {
        if ($i === 1 && !$expanded) continue;
        $eligible = $kw >= 2 && ($opt || $date >= '2025-02-25');
        $from = $kw >= 100 ? $date : ($valid($meter) ? max($date, ((int)$meter + 1) . '-01-01') : null);
        if ($eligible && $from !== null && (!$valid($date) || max($from, $day) <= $until($date))) {
            $starts[$from] = ($starts[$from] ?? 0) + $kw;
        }
        if ($date > $day && !$legacy) continue;
        $activePower += $kw;
        if ($valid($date) && $day > $until($date)) continue;
        $supported = $supported || ($rate > 0 && ($kw > 0 || !$expanded));
        $weighted += $kw * $rate;
        if (!$eligible) continue;
        $possible += $kw * $rate;
        if ($from !== null && $day >= $from) {
            $affected += $kw;
            $loss += $kw * $rate;
        }
    }
    ksort($starts);
    $tariff = $expanded && $usable ? ($activePower > 0 ? round($weighted / $activePower, 4) : null) : $rate1;
    $known = $usable && $enabled && $supported;
    return [
        'enabled' => $enabled, 'capacity_kwp' => round($total, 3),
        'tariff_ct' => $tariff, 'rate_source' => $rateSource,
        'commissioning_date' => $first, 'support_years' => $years,
        'support_until' => $valid($first) ? $until($first) : '',
        'in_support' => $known || (($legacy || !$usable) && $enabled && $rate1 > 0 && (!$valid($first) || $day <= $until($first))),
        'part2_table_ct' => $auto, 'warnings' => $warnings, 'starts' => $starts,
        'affected_from' => array_key_first($starts),
        'affected_share' => $known && $activePower > 0 && ($first !== '' || $voluntary || !$kw1) ? $affected / $activePower : null,
        'loss_ct' => $known && $activePower > 0 ? $loss / $activePower : null,
        'if_active_ct' => $known && $activePower > 0 && $meter === '' ? $possible / $activePower : null,
    ];
}

function e3dcApplyEegRevenueToDailyStats(&$dailyStats, $config) {
    if (!is_array($dailyStats)) return;
    if (!isset($dailyStats['costs']) || !is_array($dailyStats['costs'])) $dailyStats['costs'] = [];
    $eeg = e3dcBuildEegRevenueConfig(is_array($config) ? $config : []);
    $gridOutKwh = 0.0;
    if (isset($dailyStats['stats']) && is_array($dailyStats['stats']) && isset($dailyStats['stats']['total_grid_out_kwh'])) {
        $gridOutKwh = max(0.0, (float)$dailyStats['stats']['total_grid_out_kwh']);
    }
    $revenue = !empty($eeg['in_support']) ? ($gridOutKwh * (float)$eeg['tariff_ct'] / 100.0) : 0.0;
    $costTotal = (float)($dailyStats['costs']['total'] ?? 0.0);
    $saveTotal = (float)($dailyStats['costs']['save_total'] ?? 0.0);

    $dailyStats['costs']['eeg_enabled'] = !empty($eeg['enabled']);
    $dailyStats['costs']['eeg_in_support'] = !empty($eeg['in_support']);
    $dailyStats['costs']['eeg_tariff_ct'] = round((float)$eeg['tariff_ct'], 4);
    $dailyStats['costs']['eeg_grid_out_kwh'] = round($gridOutKwh, 2);
    $dailyStats['costs']['eeg_revenue'] = round($revenue, 2);
    $dailyStats['costs']['eeg_net_total'] = round($costTotal - $revenue, 2);
    $dailyStats['costs']['result_total'] = round($saveTotal + $revenue - $costTotal, 2);
}

/**
 * Berechnet den Endpreis basierend auf Rohdaten und Zeitstempel (Formatwechsel 19.12.2024).
 */
function calculateAwattarPrice($priceRaw, $sourceTimestamp, $awmwst, $awnebenkosten) {
    $multiplier = ($awmwst / 100.0) + 1.0;
    $switchTs = strtotime('2024-12-19 00:00:00');
    if ($sourceTimestamp > $switchTs) {
        return ($priceRaw * $multiplier) + $awnebenkosten;
    }
    return (($priceRaw / 10.0) * $multiplier) + $awnebenkosten;
}

/**
 * Klassifiziert einen Preis (günstig/teuer) relativ zu Min/Max.
 */
function classifyPriceLevel($price, $minPrice, $maxPrice) {
    if ($price === null || $minPrice === null || $maxPrice === null || $maxPrice <= $minPrice) return 'unknown';
    $range = $maxPrice - $minPrice;
    $avgBandWidth = 0.30 * $range;
    $lowerThreshold = $minPrice + (($range - $avgBandWidth) / 2.0);
    $upperThreshold = $maxPrice - (($range - $avgBandWidth) / 2.0);
    if ($price < $lowerThreshold) return 'cheap';
    if ($price > $upperThreshold) return 'expensive';
    return 'average';
}

/**
 * Hilfsfunktion: Wandelt "12.45" (Viertelstunden) in Minuten des Tages um.
 */
function parseQuarterTimeToMinute($timeToken) {
    if (!preg_match('/^(\d{1,2})\.(\d{2})$/', $timeToken, $tm)) return null;
    $hour = (int)$tm[1];
    $fractionPart = (int)$tm[2] / 100.0;
    $minute = (int)round($fractionPart * 60.0);
    if ($minute >= 60) { $hour += (int)floor($minute / 60); $minute = $minute % 60; }
    return ($hour * 60) + $minute;
}

/**
 * Hilfsfunktion: Formatiert Minuten des Tages zurück in "12.45" Format.
 */
function minuteToSlotLabel($minute) {
    if (!is_int($minute) || $minute < 0) return null;
    $hour = (int)floor($minute / 60);
    $min = $minute % 60;
    return sprintf('%d.%02d', $hour, (int)round(($min / 60) * 100));
}

/**
 * Parst die awattardebug.txt und extrahiert Preise sowie Prognosedaten.
 */
function parsePricesFromAwattarDebug($debugFile, $awmwst, $awnebenkosten, $speichergroesse) {
    if (!file_exists($debugFile)) return [null, null, null, null, null, null, null, null, null, [], null, 1.0, []];

    $lines = @file($debugFile, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
    if (!$lines) return [null, null, null, null, null, null, null, null, null, [], null, 1.0, []];

    $prices = [];
    $forecast = [];
    $entries = [];
    $sourceTs = filemtime($debugFile) ?: time();
    $inDataBlock = false;
    $lastMinute = -1;
    $dayOffset = 0;
    $priceStartHour = null;
    $priceInterval = 1.0;

    foreach ($lines as $line) {
        $line = trim($line);
        if ($line === '') continue;
        if (stripos($line, 'Data') === 0) { $inDataBlock = true; continue; }
        if (stripos($line, 'Simulation') === 0) { $inDataBlock = false; continue; }
        if (stripos($line, 'DV') === 0) { $inDataBlock = false; continue; }
        if (!$inDataBlock) continue;

        if (preg_match('/^\d{1,2}\.\d{2}\s+(-?\d+(?:\.\d+)?)(?:\s+(-?\d+(?:\.\d+)?)){3,5}$/', $line)) {
            $parts = preg_split('/\s+/', $line);
            if (count($parts) >= 2) {
                $minuteOfDay = parseQuarterTimeToMinute($parts[0]);
                if ($minuteOfDay !== null) {
                    if ($lastMinute !== -1 && $minuteOfDay < $lastMinute) $dayOffset += 1440;
                    $lastMinute = $minuteOfDay;
                    $minuteOfDay += $dayOffset;
                }
                $candidateRaw = (float)$parts[1];
                $candidate = calculateAwattarPrice($candidateRaw, $sourceTs, $awmwst, $awnebenkosten);

                if ($candidate >= 0 && $candidate <= 100) {
                    if ($priceStartHour === null) $priceStartHour = (float)$parts[0];
                    elseif (count($prices) === 1) {
                        $iv = (float)$parts[0] - $priceStartHour;
                        if ($iv > 0) $priceInterval = $iv;
                    }
                    $prices[] = $candidate;
                    if ($minuteOfDay !== null) $entries[] = ['minute' => $minuteOfDay, 'price' => $candidate];

                    // Prognose (Spalte 4)
                    if (count($parts) >= 5) {
                        $pvRaw = (float)$parts[4];
                        $pvVal = $pvRaw * $speichergroesse * 40;
                        $h = (float)$parts[0] + ($dayOffset / 60.0);
                        $forecast[] = ['h' => $h, 'w' => $pvVal];
                    }
                }
            }
        }
    }

    if (empty($prices)) return [null, null, null, null, null, null, null, null, null, [], null, 1.0, []];

    $current = $prices[0];
    $selectedMinute = null; $targetMinute = null;
    if (!empty($entries)) {
        $nowMinuteRaw = ((int)gmdate('G') * 60) + (int)gmdate('i');
        $targetMinute = (int)(round($nowMinuteRaw / 15) * 15);
        if ($targetMinute >= 1440) $targetMinute -= 1440;
        $bestEntry = $entries[0];
        $bestDist = abs(($bestEntry['minute'] % 1440) - $targetMinute);
        $bestDist = min($bestDist, 1440 - $bestDist);
        foreach ($entries as $entry) {
            $dist = abs(($entry['minute'] % 1440) - $targetMinute);
            $dist = min($dist, 1440 - $dist);
            if ($dist < $bestDist) { $bestDist = $dist; $bestEntry = $entry; }
        }
        $current = $bestEntry['price']; $selectedMinute = $bestEntry['minute'];
    }
    $min = min($prices); $max = max($prices);
    $minSlot = null; $maxSlot = null;
    foreach ($entries as $entry) {
        if ($entry['price'] === $min && $minSlot === null) $minSlot = minuteToSlotLabel($entry['minute']);
        if ($entry['price'] === $max && $maxSlot === null) $maxSlot = minuteToSlotLabel($entry['minute']);
    }
    return [$current, $min, $max, minuteToSlotLabel($selectedMinute), minuteToSlotLabel($targetMinute), $min, $minSlot, $max, $maxSlot, $prices, $priceStartHour, $priceInterval, $forecast];
}

/**
 * Generiert das HTML für den Energiefluss (SVG).
 * Zentralisiert für index.php und mobile.php.
 */
function renderEnergyFlow($layout = 'mobile', $extraClass = '', $extraAttributes = '') {
    global $wpEnabled, $wbEnabled, $hsEnabled;

    $cfgRes = loadE3dcConfig();
    $cfg = $cfgRes['config'] ?? [];
    $layout = $layout === 'desktop' ? 'desktop' : 'mobile';
    $uiFlow = getEnergyFlowUiConfig();
    $storedNodes = $uiFlow[$layout]['nodes'] ?? [];
    $colors = $uiFlow['colors'] ?? energyFlowDefaultColors();
    $aliases = $uiFlow['labels'] ?? [];
    $labelFor = function($key, $fallback) use ($aliases) {
        $alias = sanitizeEnergyFlowLabel($aliases[$key] ?? '');
        return htmlspecialchars($alias !== '' ? $alias : $fallback, ENT_QUOTES, 'UTF-8');
    };

    $showWpConfigured = isset($wpEnabled) ? $wpEnabled : isHeatpumpEnabledConfig($cfg);
    $showWp = $showWpConfigured || hasFreshMqttHeatpumpInbound($cfg);
    $showWb = hasWallbox1Config($cfg) || e3dcWallboxMqttMeasureConfigured($cfg, 1);
    $showWb2 = hasWallbox2Config($cfg) || e3dcWallboxMqttMeasureConfigured($cfg, 2);
    if (isset($wbEnabled) && !$wbEnabled) {
        $showWb = e3dcWallboxMqttMeasureConfigured($cfg, 1);
        $showWb2 = e3dcWallboxMqttMeasureConfigured($cfg, 2);
    }
    $showHs = isset($hsEnabled) ? $hsEnabled : isHeaterEnabledConfig($cfg);
    $showClimate = cfgBool($cfg['climate_enable'] ?? '0', false);
    $shellyOverride = strtolower(trim((string)($cfg['direct_marketing_aux_inverter_shelly_override'] ?? 'local')));
    $externalPvTopology = readExternalPvTopologyEvidence();
    $externalPvControlConfigured = cfgHasAddress($cfg['direct_marketing_aux_inverter_shelly_ip'] ?? '');
    $externalPvExplicitConfigured = $externalPvControlConfigured
        || in_array($shellyOverride, ['1', 'true', 'yes', 'on', 'ein', 'central', 'zentral'], true);
    $showExternalWr = $externalPvExplicitConfigured || !empty($externalPvTopology['topology_present']);
    $consumerKeys = ['home'];
    if ($showWp) $consumerKeys[] = 'heatpump';
    if ($showWb) $consumerKeys[] = 'wallbox';
    if ($showWb2) $consumerKeys[] = 'wallbox2';
    if ($showHs) $consumerKeys[] = 'heater';
    if ($showClimate) $consumerKeys[] = 'climate';
    $aggregateGeneration = $showExternalWr;
    $farm = e3dcFarmDeviceNames($cfg);
    if ($farm) $aggregateGeneration = true;
    $aggregateConsumption = count($consumerKeys) > 1;

    $wb1_type_raw = isset($cfg['wb_native_type']) && !empty($cfg['wb_native_type']) ? normalizeWallboxTypeConfig($cfg['wb_native_type']) : 'e3dc';
    $wb2_type_raw = isset($cfg['wb_native_type2']) && !empty($cfg['wb_native_type2']) ? normalizeWallboxTypeConfig($cfg['wb_native_type2']) : 'wb2';
    $wb_type_labels = [
        'openwb' => 'openWB',
        'openwb_pro' => 'openWB Pro',
        'goe' => 'go-e',
        'e3dc' => 'E3DC',
        'e3dc_easy' => 'E3DC',
        'e3dc_auto' => 'E3DC Auto',
        'e3dc_multi' => 'E3DC Multi',
        'e3dc_multi_connect' => 'E3DC Multi',
        'shelly' => 'Shelly',
        'tibber' => 'Tibber Pulse',
        'fronius' => 'Fronius'
    ];
    $short_type_labels = [
        'openwb' => 'openWB',
        'openwb_pro' => 'Pro',
        'goe' => 'go-e',
        'e3dc' => 'E3DC',
        'e3dc_easy' => 'E3DC',
        'e3dc_auto' => 'E3DC',
        'e3dc_multi' => 'Multi',
        'e3dc_multi_connect' => 'Multi',
        'shelly' => 'Shelly'
    ];
    $wb1_type = $wb_type_labels[strtolower($wb1_type_raw)] ?? ucfirst($wb1_type_raw);
    $wb2_type = $wb_type_labels[strtolower($wb2_type_raw)] ?? ucfirst($wb2_type_raw);
    $wb1_name_full = isset($cfg['wb1_name']) && !empty($cfg['wb1_name']) ? (string)$cfg['wb1_name'] : "$wb1_type (WB 1)";
    $wb2_name_full = isset($cfg['wb2_name']) && !empty($cfg['wb2_name']) ? (string)$cfg['wb2_name'] : "$wb2_type (WB 2)";
    $wb1_config_alias = sanitizeEnergyFlowLabel($cfg['wb1_name'] ?? '');
    $wb2_config_alias = sanitizeEnergyFlowLabel($cfg['wb2_name'] ?? '');
    $wb1_name = $labelFor('wallbox', ($wb1_config_alias !== '' && strlen((string)($cfg['wb1_name'] ?? '')) <= 32) ? $wb1_config_alias : 'Wallbox 1');
    $wb2_name = $labelFor('wallbox2', ($wb2_config_alias !== '' && strlen((string)($cfg['wb2_name'] ?? '')) <= 32) ? $wb2_config_alias : 'Wallbox 2');
    $wb1_title = htmlspecialchars($wb1_name_full);
    $wb2_title = htmlspecialchars($wb2_name_full);

    $pct = function($value) {
        return rtrim(rtrim(number_format((float)$value, 2, '.', ''), '0'), '.');
    };
    $defaultPositions = [];
    $pos = function($key, $defaultX, $defaultY) use ($storedNodes, &$defaultPositions) {
        $defaultPositions[$key] = ['x' => $defaultX, 'y' => $defaultY];
        $node = (isset($storedNodes[$key]) && is_array($storedNodes[$key])) ? $storedNodes[$key] : [];
        return [
            'x' => normalizeEnergyFlowPercent($node['x'] ?? null, $defaultX),
            'y' => normalizeEnergyFlowPercent($node['y'] ?? null, $defaultY)
        ];
    };
    $rgba = function($hex, $alpha) {
        $hex = normalizeEnergyFlowColor($hex);
        $r = hexdec(substr($hex, 1, 2));
        $g = hexdec(substr($hex, 3, 2));
        $b = hexdec(substr($hex, 5, 2));
        return "rgba($r,$g,$b,$alpha)";
    };

    if ($layout === 'desktop') {
        $positions = [
            'pv' => $pos('pv', 20, 25),
            'external_pv' => $pos('external_pv', 20, 50),
            'grid' => $pos('grid', 20, 75),
            'battery' => $pos('battery', $showWb2 ? 38 : 50, $showWb2 ? 22 : 16),
            'home' => $pos('home', $showWb2 ? 62 : 72, $showWb2 ? 22 : 32),
            'heatpump' => $pos('heatpump', $showWb2 ? 68 : 72, 50),
            'wallbox' => $pos('wallbox', $showWb2 ? 38 : 72, $showWb2 ? 78 : 68),
            'wallbox2' => $pos('wallbox2', 62, 78),
            'climate' => $pos('climate', $showWb2 ? 82 : 84, $showWb2 ? 78 : 84),
            'generation' => $pos('generation', 35, 50),
            'consumption' => $pos('consumption', 65, 50),
        ];
        $hsDefaultX = $showWp ? ($showWb2 ? 62 : 55) : $positions['heatpump']['x'];
        $hsDefaultY = $showWp ? ($showWb2 ? 64 : 84) : $positions['heatpump']['y'];
        $positions['heater'] = $pos('heater', $hsDefaultX, $hsDefaultY);
        $hsSize = $showWp ? 'width: 90px; height: 90px;' : '';
        $hsIconSize = $showWp ? 'font-size: 1.6rem;' : '';
        $hsValSize = $showWp ? 'font-size: 1.0rem;' : '';
        $nodeGlow = 20;
    } else {
        $positions = [
            'pv' => $pos('pv', 20, 25),
            'external_pv' => $pos('external_pv', 20, 50),
            'grid' => $pos('grid', 20, 75),
            'battery' => $pos('battery', $showWb2 ? 38 : 50, $showWb2 ? 20 : 15),
            'home' => $pos('home', $showWb2 ? 62 : 76, $showWb2 ? 20 : 24),
            'heatpump' => $pos('heatpump', $showWb2 ? 70 : 76, $showWb2 ? 50 : 48),
            'wallbox' => $pos('wallbox', $showWb2 ? 38 : 76, $showWb2 ? 80 : 72),
            'wallbox2' => $pos('wallbox2', 62, 80),
            'heater' => $pos('heater', $showWb2 ? 62 : 55, $showWb2 ? 66 : 84),
            'climate' => $pos('climate', $showWb2 ? 82 : 76, $showWb2 ? 64 : 90),
            'generation' => $pos('generation', 34, 50),
            'consumption' => $pos('consumption', 66, 50),
        ];
        $hsSize = $showWp ? 'width: 60px; height: 60px; border-width: 2px;' : '';
        $hsIconSize = $showWp ? 'font-size: 1.0rem; margin-bottom: 0;' : '';
        $hsValSize = $showWp ? 'font-size: 0.7rem;' : '';
        $nodeGlow = 15;
    }
    if ($aggregateGeneration) {
        $positions['pv'] = $pos('pv', $layout === 'desktop' ? 15 : 10, 32);
        $positions['external_pv'] = $pos('external_pv', $layout === 'desktop' ? 15 : 10, 68);
        $positions['generation'] = $pos('generation', $layout === 'desktop' ? 35 : 30, 50);
    }
    if ($aggregateConsumption) {
        $count = count($consumerKeys);
        foreach ($consumerKeys as $idx => $key) {
            $rangeStart = $layout === 'desktop' ? 12 : 10;
            $rangeSize = $layout === 'desktop' ? 76 : 80;
            $defaultY = $count === 1 ? 50 : $rangeStart + ($idx * ($rangeSize / max(1, $count - 1)));
            $positions[$key] = $pos($key, $layout === 'desktop' ? 85 : 90, $defaultY);
        }
        $positions['consumption'] = $pos('consumption', $layout === 'desktop' ? 65 : 70, 50);
    }
    if ($aggregateGeneration || $aggregateConsumption) {
        $positions['battery'] = $pos('battery', 50, $layout === 'desktop' ? 16 : 14);
        $positions['grid'] = $pos('grid', 50, $layout === 'desktop' ? 84 : 86);
    }
    $farmMobile = $farm && $layout !== 'desktop';
    if ($farm) {
        // Je Gerät ein Kreis in der linken Spalte; auf dem Handy rücken Summe, Mitte und Verbraucher nach rechts.
        $farmColumn = array_map(fn($slot) => 'farm_' . $slot, array_keys($farm));
        if ($showExternalWr) $farmColumn[] = 'external_pv';
        $rows = count($farmColumn);
        $rowStart = [1 => 50, 2 => 30, 3 => 18][$rows] ?? 16;
        // Ab vier Kreisen stehen sie am breiten Bild versetzt in zwei Spalten; auf dem Handy wächst das Bild in die Höhe.
        $staggered = !$farmMobile && $rows > 3;
        foreach ($farmColumn as $idx => $key) {
            $positions[$key] = $pos($key, $farmMobile ? 14 : ($staggered ? ($idx % 2 ? 21 : 7.5) : 15), $rowStart + $idx * ((100 - 2 * $rowStart) / max(1, $rows - 1)));
        }
        $positions['generation'] = $pos('generation', $farmMobile ? 37 : 35, 50);
        if (!$aggregateConsumption) $positions['home'] = $pos('home', $farmMobile ? 85 : 78, 50);
        if ($farmMobile) {
            if ($aggregateConsumption) $positions['consumption'] = $pos('consumption', 73, 50);
            $positions['battery'] = $pos('battery', 55, 14);
            $positions['grid'] = $pos('grid', 55, 86);
        }
    }
    $positions['center'] = $pos('center', 50, 50);
    if ($farmMobile) $positions['center'] = $pos('center', 55, 50);

    $nodeStyle = function($nodeKey, $colorKey, $extra = '') use ($positions, $colors, $pct, $rgba, $nodeGlow) {
        $p = $positions[$nodeKey];
        $color = htmlspecialchars($colors[$colorKey] ?? '#6c757d');
        $shadow = htmlspecialchars($rgba($color, 0.38));
        return 'top: ' . $pct($p['y']) . '%; left: ' . $pct($p['x']) . '%; --flow-node-color: ' . $color . '; border-color: ' . $color . '; color: ' . $color . '; box-shadow: 0 0 ' . $nodeGlow . 'px ' . $shadow . '; ' . $extra;
    };
    $generationPositionPresets = [
        'pv' => [
            'direct' => ['x' => 20, 'y' => 25],
            'aggregate' => ['x' => $layout === 'desktop' ? 15 : 10, 'y' => 32],
        ],
        'external_pv' => [
            'direct' => ['x' => 20, 'y' => 50],
            'aggregate' => ['x' => $layout === 'desktop' ? 15 : 10, 'y' => 68],
        ],
        'generation' => [
            'direct' => ['x' => $layout === 'desktop' ? 35 : 34, 'y' => 50],
            'aggregate' => ['x' => $layout === 'desktop' ? 35 : 30, 'y' => 50],
        ],
    ];
    if ($farm) {
        // Der Summenkreis bleibt bei einer Farm immer sichtbar, unabhängig von einem Zusatzwechselrichter.
        foreach (['external_pv', 'generation'] as $key) {
            $generationPositionPresets[$key] = ['direct' => $defaultPositions[$key], 'aggregate' => $defaultPositions[$key]];
        }
    }
    $nodeAttrs = function($nodeKey) use ($positions, $pct, $storedNodes, $generationPositionPresets, $farm, $defaultPositions) {
        $p = $positions[$nodeKey] ?? ['x' => 50.0, 'y' => 50.0];
        $attrs = 'data-flow-x="' . $pct($p['x']) . '" data-flow-y="' . $pct($p['y']) . '"';
        if (isset($generationPositionPresets[$nodeKey])) {
            $preset = $generationPositionPresets[$nodeKey];
            $stored = isset($storedNodes[$nodeKey]) && is_array($storedNodes[$nodeKey])
                && (array_key_exists('x', $storedNodes[$nodeKey]) || array_key_exists('y', $storedNodes[$nodeKey]));
            $attrs .= ' data-flow-position-custom="' . ($stored ? '1' : '0') . '"'
                . ' data-flow-direct-x="' . $pct($preset['direct']['x']) . '"'
                . ' data-flow-direct-y="' . $pct($preset['direct']['y']) . '"'
                . ' data-flow-aggregate-x="' . $pct($preset['aggregate']['x']) . '"'
                . ' data-flow-aggregate-y="' . $pct($preset['aggregate']['y']) . '"';
        }
        if ($farm) {
            $attrs .= ' data-flow-default-x="' . $pct($defaultPositions[$nodeKey]['x']) . '" data-flow-default-y="' . $pct($defaultPositions[$nodeKey]['y']) . '"';
        }
        return $attrs;
    };
    $linePair = function($nodeKey, $fromKey, $toKey, $colorKey, $lineId, $dotId, $extraAttrs = '') use ($positions, $colors, $pct) {
        $from = $positions[$fromKey];
        $to = $positions[$toKey];
        $color = htmlspecialchars($colors[$colorKey] ?? '#6c757d');
        $attrs = trim((string)$extraAttrs);
        $attrs = $attrs !== '' ? ' ' . $attrs : '';
        return '<line x1="' . $pct($from['x']) . '%" y1="' . $pct($from['y']) . '%" x2="' . $pct($to['x']) . '%" y2="' . $pct($to['y']) . '%" class="flow-line" stroke="' . $color . '" id="' . $lineId . '" data-flow-line="' . $nodeKey . '" data-flow-from="' . $fromKey . '" data-flow-to="' . $toKey . '" data-flow-color-key="' . $colorKey . '"' . $attrs . ' />
            <line x1="' . $pct($from['x']) . '%" y1="' . $pct($from['y']) . '%" x2="' . $pct($to['x']) . '%" y2="' . $pct($to['y']) . '%" class="flow-dots" id="' . $dotId . '" stroke="' . $color . '" data-flow-line="' . $nodeKey . '" data-flow-from="' . $fromKey . '" data-flow-to="' . $toKey . '" data-flow-color-key="' . $colorKey . '"' . $attrs . ' />';
    };

    $colorOptions = [
        'pv' => 'Sonne',
        'external_pv' => 'Zusatz-WR',
        'grid' => 'Netz neutral',
        'grid_import' => 'Netzbezug',
        'grid_export' => 'Einspeisung',
        'battery' => 'Batterie entladen',
        'battery_charge' => 'Batterie laden',
        'home' => 'Haus',
    ];
    if ($showWb) $colorOptions['wallbox'] = 'Wallbox 1';
    if ($showWb2) $colorOptions['wallbox2'] = 'Wallbox 2';
    if ($showWp) $colorOptions['heatpump'] = 'WP';
    if ($showHs) $colorOptions['heater'] = 'Heizstab';
    if ($showClimate) $colorOptions['climate'] = 'Klima';
    $colorOptions['generation'] = $farm ? 'Farm' : 'Erzeugung';
    if ($aggregateConsumption) $colorOptions['consumption'] = 'Verbrauch';
    $colorOptions['center'] = 'E3DC-Control';
    $colorSelect = '';
    foreach ($colorOptions as $key => $label) {
        $colorSelect .= '<option value="' . htmlspecialchars($key) . '">' . htmlspecialchars($label) . '</option>';
    }

    $flowFlags = trim(($showWb2 ? ' flow-has-wb2' : '') . ($showWp ? ' flow-has-wp' : '') . ($showHs ? ' flow-has-hs' : '') . ($showClimate ? ' flow-has-climate' : '') . ($showExternalWr ? ' flow-has-external-wr' : '') . ($aggregateGeneration ? ' flow-has-generation-aggregate' : '') . ($aggregateConsumption ? ' flow-has-consumption-aggregate' : '') . ($farm ? ' flow-has-farm' : ''));
    $flowClasses = trim('flow-container ' . trim($extraClass) . ' ' . $flowFlags);
    // Verweis auf das Anlagenbild (Vorschau), nur mit eingeschaltetem Schalter der Ansichten mit Anlagenbild
    $previewLink = cfgBool($cfg['wp_page_preview_enable'] ?? false, false)
        ? '<a class="btn btn-sm btn-outline-info" data-flow-preview-link href="' . htmlspecialchars(e3dcWpViewEntrypoint() . '?seite=energiefluss_vorschau', ENT_QUOTES, 'UTF-8') . '" title="Energiefluss als Anlagenbild (Vorschau)"><i class="fas fa-house-chimney me-1"></i>Anlagenbild</a>'
        : '';

    // Ertrag und 0-W-Hinweis hängen am PV-Kreis, bei einer Farm am Summenkreis.
    $pvBadges = '<div class="price-tag" id="f-val-pv-yield" style="display:none;"></div><span class="flow-zero-export-badge" id="f-pv-zero-export-badge" role="status" aria-live="polite" hidden><i class="fas fa-shield-alt" aria-hidden="true"></i><span id="f-pv-zero-export-label">LUOX 0 W</span></span>';
    $farmLines = $farmNodes = $farmBefore = $farmAfter = '';
    foreach ($farm as $slot => $name) {
        $key = 'farm_' . $slot;
        $name = htmlspecialchars($name, ENT_QUOTES, 'UTF-8');
        $farmLines .= $linePair($key, $key, 'generation', 'pv', 'flow-line-farm-' . $slot, 'flow-dot-farm-' . $slot) . '
            ';
        $farmNodes .= '<div class="flow-node node-farm is-missing" id="f-node-farm-' . $slot . '" role="button" tabindex="0" aria-expanded="false" data-flow-node="' . $key . '" data-flow-farm-slot="' . $slot . '" data-flow-default-label="' . $name . '" data-flow-color-key="pv" ' . $nodeAttrs($key) . ' style="' . $nodeStyle($key, 'pv') . '"><i class="fas fa-sun fa-icon"></i><div class="val">--</div><div class="label" data-flow-label-key="' . $key . '">' . $labelFor($key, $farm[$slot]) . '</div><div class="label flow-farm-soc">keine Daten</div><span class="flow-farm-warn" title="Unter der Hausreserve" hidden>!</span></div>
        ';
    }
    if ($farm) {
        $extraAttributes .= ' data-flow-farm="' . count($farm) . '"';
        $farmBefore = energyFlowFarmStyles(count($farmColumn), $layout);
        $farmAfter = '
    <div class="flow-hover-panel flow-farm-below" data-flow-farm-below></div>
    <dialog class="farm-card" id="farm-card" aria-labelledby="farm-card-title">
        <div class="farm-card-head"><h2 id="farm-card-title">Farm</h2><div class="d-flex gap-2">' . ($layout === 'desktop' ? '' : '<button type="button" class="btn btn-sm btn-outline-info" data-farm-card-diagram>PV-Verlauf</button>') . '<button type="button" class="btn btn-sm btn-outline-secondary" data-farm-card-close>Schließen</button></div></div>
        <div class="farm-card-devices" data-farm-card-devices></div>
    </dialog>';
    }

    return $farmBefore . '
    <div id="flow-view" class="' . $flowClasses . '" data-flow-layout="' . htmlspecialchars($layout) . '" ' . $extraAttributes . '>
        <div class="flow-editor-toolbar" data-flow-toolbar>
            <span class="flow-save-status" data-flow-save-status role="status" aria-live="polite"></span>' . $previewLink . '
            <button type="button" class="btn btn-sm btn-outline-secondary" data-flow-edit title="Layout bearbeiten" aria-label="Layout bearbeiten"><i class="fas fa-pen"></i></button>
            <div class="flow-editor-controls">
                <button type="button" class="btn btn-sm btn-outline-secondary" data-flow-auto title="Standardlayout" aria-label="Standardlayout"><i class="fas fa-wand-magic-sparkles"></i></button>
                <select class="form-select form-select-sm flow-color-select" data-flow-color-select title="Node-Farbe" aria-label="Node-Farbe">' . $colorSelect . '</select>
                <input type="color" class="form-control form-control-color flow-color-input" data-flow-color-input value="' . htmlspecialchars($colors['pv'] ?? '#ffc107') . '" title="Farbe" aria-label="Farbe">
                <input type="text" class="form-control form-control-sm flow-label-input" data-flow-label-input maxlength="32" autocomplete="off" placeholder="Anzeigename" title="Optionaler Anzeigename" aria-label="Optionaler Anzeigename">
                <button type="button" class="btn btn-sm btn-success" data-flow-save title="Speichern" aria-label="Speichern"><i class="fas fa-check"></i></button>
                <button type="button" class="btn btn-sm btn-outline-secondary" data-flow-cancel title="Abbrechen" aria-label="Abbrechen"><i class="fas fa-times"></i></button>
            </div>
        </div>
        <div class="flow-canvas" data-flow-canvas>
        <svg class="flow-svg">
            ' . $linePair('pv', 'pv', $aggregateGeneration ? 'generation' : 'center', 'pv', 'flow-line-pv', 'flow-dot-pv', $farm ? 'style="display:none"' : '') . '
            ' . $farmLines . $linePair('external_pv', 'external_pv', $aggregateGeneration ? 'generation' : 'center', 'external_pv', 'flow-line-external-pv', 'flow-dot-external-pv', $showExternalWr ? '' : 'style="display:none"') . '
            ' . $linePair('generation', 'generation', 'center', 'generation', 'flow-line-generation', 'flow-dot-generation', 'data-flow-generation-aggregate="1"' . ($aggregateGeneration ? '' : ' style="display:none"')) . '
            ' . $linePair('grid', 'grid', 'center', 'grid', 'flow-line-grid', 'flow-dot-grid') . '
            ' . $linePair('battery', 'battery', 'center', 'battery', 'flow-line-bat', 'flow-dot-bat') . '
            ' . ($aggregateConsumption ? $linePair('consumption', 'center', 'consumption', 'consumption', 'flow-line-consumption', 'flow-dot-consumption') : '') . '
            ' . $linePair('home', $aggregateConsumption ? 'consumption' : 'center', 'home', 'home', 'flow-line-home', 'flow-dot-home') . '
            ' . ($showWp ? $linePair('heatpump', $aggregateConsumption ? 'consumption' : 'center', 'heatpump', 'heatpump', 'flow-line-wp', 'flow-dot-wp') : '') . '
            ' . ($showWb ? $linePair('wallbox', $aggregateConsumption ? 'consumption' : 'center', 'wallbox', 'wallbox', 'flow-line-wb', 'flow-dot-wb') : '') . '
            ' . ($showWb2 ? $linePair('wallbox2', $aggregateConsumption ? 'consumption' : 'center', 'wallbox2', 'wallbox2', 'flow-line-wb2', 'flow-dot-wb2') : '') . '
            ' . ($showHs ? $linePair('heater', $aggregateConsumption ? 'consumption' : 'center', 'heater', 'heater', 'flow-line-hs', 'flow-dot-hs') : '') . '
            ' . ($showClimate ? $linePair('climate', $aggregateConsumption ? 'consumption' : 'center', 'climate', 'climate', 'flow-line-climate', 'flow-dot-climate') : '') . '
        </svg>

        <div class="flow-node-back" id="f-node-bat-back" data-flow-back="battery" ' . $nodeAttrs('battery') . ' style="top: '.$pct($positions['battery']['y']).'%; left: '.$pct($positions['battery']['x']).'%;"></div>

        <div class="flow-node node-aggregate node-generation" id="f-node-generation" data-flow-node="generation" data-flow-optional="1" data-flow-color-key="generation" ' . ($farm ? 'data-flow-default-label="Farm" role="button" tabindex="0" aria-haspopup="dialog" ' : '') . ($aggregateGeneration ? '' : 'hidden ') . $nodeAttrs('generation') . ' style="' . $nodeStyle('generation', 'generation') . '"><i class="fas fa-bolt fa-icon"></i><div class="val" id="f-val-generation">0W</div><div class="label" data-flow-label-key="generation">' . $labelFor('generation', $farm ? 'Farm' : 'Erzeugung') . '</div>' . ($farm ? $pvBadges : '') . '</div>
        ' . $farmNodes . ($aggregateConsumption ? '<div class="flow-node node-aggregate node-consumption" id="f-node-consumption" data-flow-node="consumption" data-flow-color-key="consumption" ' . $nodeAttrs('consumption') . ' style="' . $nodeStyle('consumption', 'consumption') . '"><i class="fas fa-gauge-high fa-icon"></i><div class="val" id="f-val-consumption">0W</div><div class="label" data-flow-label-key="consumption">' . $labelFor('consumption', 'Verbrauch') . '</div></div>' : '') . '

        <div class="flow-node node-pv" id="f-node-pv" data-flow-node="pv" data-flow-color-key="pv" ' . ($farm ? 'data-flow-optional="1" hidden ' : '') . $nodeAttrs('pv') . ' style="' . $nodeStyle('pv', 'pv') . '"><i class="fas fa-sun fa-icon"></i><div class="val" id="f-val-pv">0W</div><div class="label flow-pv-split" id="f-val-pv-split" style="display:none;"></div><div class="label" data-flow-label-key="pv">' . $labelFor('pv', 'E3DC-PV') . '</div>' . ($farm ? '' : $pvBadges) . '</div>
        <div class="flow-node node-external-pv" id="f-node-external-pv" data-flow-node="external_pv" data-flow-color-key="external_pv" data-external-pv-configured="' . ($showExternalWr ? '1' : '0') . '" data-external-pv-topology="' . (!empty($externalPvTopology['topology_present']) ? '1' : '0') . '" data-external-pv-control-configured="' . ($externalPvControlConfigured ? '1' : '0') . '" ' . ($showExternalWr ? '' : 'hidden ') . $nodeAttrs('external_pv') . ' style="' . $nodeStyle('external_pv', 'external_pv') . '"><i class="fas fa-solar-panel fa-icon"></i><div class="val" id="f-val-external-pv">0W</div><div class="label" id="f-label-external-pv" data-flow-label-key="external_pv">' . $labelFor('external_pv', 'Zusatz-WR') . '</div><i class="fas fa-lock" id="f-external-pv-lock" style="display:none;"></i><button type="button" class="external-wr-lock-btn" id="f-external-pv-lock-btn" title="Zusatz-WR manuell sperren" aria-label="Zusatz-WR manuell sperren" aria-pressed="false" onclick="event.stopPropagation(); toggleDirectMarketingAuxInverterShellyLock(this);"' . ($externalPvControlConfigured ? '' : ' hidden disabled') . '><i class="fas fa-lock"></i></button></div>
        <div class="flow-node node-grid" id="f-node-grid" data-flow-node="grid" data-flow-color-key="grid" ' . $nodeAttrs('grid') . ' style="' . $nodeStyle('grid', 'grid') . '"><i class="fas fa-network-wired fa-icon"></i><div class="val" id="f-val-grid">0W</div><div class="label" data-flow-label-key="grid">' . $labelFor('grid', 'Netz') . '</div><div class="price-tag" id="f-val-price" style="display:none;"></div></div>
        <div class="flow-node node-bat" id="f-node-bat" data-flow-node="battery" data-flow-color-key="battery" ' . $nodeAttrs('battery') . ' style="' . $nodeStyle('battery', 'battery') . '"><i class="fas fa-battery-half fa-icon"></i><div class="val" id="f-val-bat">0W</div><div class="label" data-flow-label-key="battery">' . $labelFor('battery', 'Speicher') . '</div><div class="label flow-secondary-label" id="f-lbl-soc">0%</div></div>
        <div class="flow-node node-home" id="f-node-home" data-flow-node="home" data-flow-color-key="home" ' . $nodeAttrs('home') . ' style="' . $nodeStyle('home', 'home') . '"><i class="fas fa-home fa-icon"></i><div class="val" id="f-val-home">0W</div><div class="label" data-flow-label-key="home">' . $labelFor('home', 'Haus') . '</div></div>
        ' . ($showWp ? '<div class="flow-node node-wp" id="f-node-wp" data-flow-node="heatpump" data-flow-color-key="heatpump" ' . $nodeAttrs('heatpump') . ' style="' . $nodeStyle('heatpump', 'heatpump') . '"><i class="fas fa-fire fa-icon"></i><div class="val" id="f-val-wp">0W</div><div class="label" data-flow-label-key="heatpump">' . $labelFor('heatpump', 'Wärmepumpe') . '</div></div>' : '') . '
        ' . ($showWb ? '<div class="flow-node node-wb node-wb-1" id="f-node-wb" data-flow-node="wallbox" data-flow-color-key="wallbox" ' . $nodeAttrs('wallbox') . ' style="' . $nodeStyle('wallbox', 'wallbox') . (hasWallbox1Config($cfg) ? '' : ';display:none;') . '" title="'.$wb1_title.'"><i class="fas fa-charging-station fa-icon"></i><div class="val" id="f-val-wb">–</div><div class="label" data-flow-label-key="wallbox">'.$wb1_name.'</div><i class="fas fa-lock" id="f-wb-lock" style="display:none; position:absolute; top:12%; right:22%; font-size:0.7rem; color:#ffc107;"></i><div class="price-tag" id="f-val-wb-session" style="display:none;"></div><div class="price-tag text-success border-success" id="f-val-car-soc" style="display:none; bottom: -42px; background: rgba(16, 185, 129, 0.1); cursor:pointer;" onclick="forceSocUpdate()" title="SoC vom Auto abrufen (Aufwecken)"></div></div>' : '') . '
        ' . ($showWb2 ? '<div class="flow-node node-wb node-wb-2" id="f-node-wb2" data-flow-node="wallbox2" data-flow-color-key="wallbox2" ' . $nodeAttrs('wallbox2') . ' style="' . $nodeStyle('wallbox2', 'wallbox2') . (hasWallbox2Config($cfg) ? '' : ';display:none;') . '" title="'.$wb2_title.'"><i class="fas fa-charging-station fa-icon"></i><div class="val" id="f-val-wb2">–</div><div class="label" data-flow-label-key="wallbox2">'.$wb2_name.'</div><i class="fas fa-lock" id="f-wb2-lock" style="display:none; position:absolute; top:12%; right:22%; font-size:0.7rem; color:#ffc107;"></i><div class="price-tag" id="f-val-wb2-session" style="display:none;"></div><div class="price-tag text-success border-success" id="f-val-car-soc2" style="display:none; bottom: -42px; background: rgba(16, 185, 129, 0.1); cursor:pointer;" onclick="forceSocUpdate()" title="SoC vom Auto abrufen (Aufwecken)"></div></div>' : '') . '
        ' . ($showHs ? '<div class="flow-node node-hs" id="f-node-hs" data-flow-node="heater" data-flow-color-key="heater" ' . $nodeAttrs('heater') . ' style="' . $nodeStyle('heater', 'heater', $hsSize) . '"><i class="fas fa-fire-burner fa-icon" style="'.$hsIconSize.'"></i><div class="val" id="f-val-hs" style="'.$hsValSize.'">0W</div><div class="label" data-flow-label-key="heater" style="'.($showWp ? 'font-size: 0.5rem;' : '').'">' . $labelFor('heater', 'Heizstab') . '</div><div class="price-tag text-warning border-warning" id="f-val-hs-temp" style="display:none; bottom:-26px; background:rgba(253,126,20,0.12);"></div></div>' : '') . '
        ' . ($showClimate ? '<div class="flow-node node-climate" id="f-node-climate" data-flow-node="climate" data-flow-color-key="climate" ' . $nodeAttrs('climate') . ' style="' . $nodeStyle('climate', 'climate') . '"><i class="fas fa-snowflake fa-icon"></i><div class="val" id="f-val-climate">0W</div><div class="label" data-flow-label-key="climate">' . $labelFor('climate', 'Klima') . '</div></div>' : '') . '

        <div class="flow-node node-center" data-flow-node="center" data-flow-color-key="center" ' . $nodeAttrs('center') . ' style="cursor:pointer;' . ($farmMobile ? 'left:' . $pct($positions['center']['x']) . '%;top:' . $pct($positions['center']['y']) . '%;' : '') . '" onclick="if (!this.closest(\'.flow-container\').classList.contains(\'flow-editing\')) { showDiagnoseLog(\'storage_manager\'); }" title="Storage Manager Protokoll anzeigen"><img src="app-icon-512.png" alt="Hub"></div>
        <div class="flow-hover-panel" data-flow-hover-panel aria-hidden="true"></div>
        </div>
    </div>' . $farmAfter;
}

/**
 * Berechnet die kumulierte Energieverteilung (kWh und %) für den aktuellen Tag
 * basierend auf den Einträgen der live_history.txt.
 */
function e3dcApplyExactEnergySplit(&$stats, $exactVal, $integratedTotal, $splitKeys, $fallbackKey = null) {
    $exactVal = (float)$exactVal;
    $integratedTotal = (float)$integratedTotal;
    if ($exactVal > 0) {
        if ($integratedTotal > 0.001) {
            $factor = $exactVal / $integratedTotal;
            if ($factor > 50.0 || $factor < 0.02) {
                foreach ($splitKeys as $k) {
                    if (isset($stats[$k]) && (strpos($k, 'cost_') === 0 || $k === 'cost_total' || strpos($k, 'save_') === 0)) {
                        $stats[$k] *= $factor;
                    }
                }
                if ($fallbackKey && isset($stats[$fallbackKey])) $stats[$fallbackKey] += ($exactVal - $integratedTotal);
                return $exactVal;
            }
            foreach ($splitKeys as $k) {
                if (isset($stats[$k])) $stats[$k] *= $factor;
            }
        } elseif ($exactVal > 0.01 && $fallbackKey) {
            $stats[$fallbackKey] = $exactVal;
        }
        return $exactVal;
    }
    return $integratedTotal;
}

function e3dcNormalizeEnergySourceBucket(&$stats, $totalKey, $splitKeys, $fallbackKey = null, $costBySplitKey = [], $totalCostKey = null) {
    $total = max(0.0, (float)($stats[$totalKey] ?? 0.0));
    $sum = 0.0;
    foreach ($splitKeys as $key) {
        $stats[$key] = max(0.0, (float)($stats[$key] ?? 0.0));
        $sum += $stats[$key];
    }

    if ($total <= 0.001) {
        foreach ($splitKeys as $key) {
            $stats[$key] = 0.0;
            if (isset($costBySplitKey[$key])) $stats[$costBySplitKey[$key]] = 0.0;
        }
        return;
    }

    if ($sum <= 0.001) {
        if ($fallbackKey && in_array($fallbackKey, $splitKeys, true)) {
            $stats[$fallbackKey] = $total;
            if ($totalCostKey && isset($costBySplitKey[$fallbackKey])) {
                $stats[$costBySplitKey[$fallbackKey]] = max(0.0, (float)($stats[$totalCostKey] ?? 0.0));
            }
        }
        return;
    }

    if ($sum > $total + 0.001 || $sum < $total - 0.001) {
        if ($sum > $total || !$fallbackKey || !in_array($fallbackKey, $splitKeys, true)) {
            $factor = $total / max(0.001, $sum);
            foreach ($splitKeys as $key) {
                $stats[$key] *= $factor;
                if (isset($costBySplitKey[$key])) $stats[$costBySplitKey[$key]] *= $factor;
            }
        } else {
            $delta = $total - $sum;
            $stats[$fallbackKey] += $delta;
            if ($totalCostKey && isset($costBySplitKey[$fallbackKey])) {
                $avgCostCt = max(0.0, (float)($stats[$totalCostKey] ?? 0.0)) / max(0.001, $total);
                $stats[$costBySplitKey[$fallbackKey]] = (float)($stats[$costBySplitKey[$fallbackKey]] ?? 0.0) + ($delta * $avgCostCt);
            }
        }
    }

    if ($totalCostKey && !empty($costBySplitKey)) {
        $targetCost = max(0.0, (float)($stats[$totalCostKey] ?? 0.0));
        $costSum = 0.0;
        foreach ($costBySplitKey as $costKey) {
            $stats[$costKey] = max(0.0, (float)($stats[$costKey] ?? 0.0));
            $costSum += $stats[$costKey];
        }
        if ($targetCost > 0.001 && $costSum > 0.001) {
            $factor = $targetCost / $costSum;
            foreach ($costBySplitKey as $costKey) {
                $stats[$costKey] *= $factor;
            }
        }
    }
}

function e3dcNormalizeGridExportSources(&$stats) {
    $totalGridOut = max(0.0, (float)($stats['total_grid_out'] ?? 0.0));
    $pvGrid = max(0.0, (float)($stats['pv_grid_kwh'] ?? 0.0));
    $batGrid = max(0.0, (float)($stats['bat_grid_kwh'] ?? 0.0));
    $sourceSum = $pvGrid + $batGrid;

    if ($totalGridOut <= 0.001) {
        $stats['pv_grid_kwh'] = 0.0;
        $stats['bat_grid_kwh'] = 0.0;
        $stats['cost_grid_out'] = 0.0;
        return;
    }

    if ($sourceSum > 0.001) {
        $stats['cost_grid_out'] = max(0.0, (float)($stats['cost_grid_out'] ?? 0.0)) * ($totalGridOut / $sourceSum);
    }

    $batGrid = min($batGrid, $totalGridOut);
    $stats['bat_grid_kwh'] = $batGrid;
    $stats['pv_grid_kwh'] = max(0.0, $totalGridOut - $batGrid);
}

function e3dcApplyExportBackedPvTotalFallback(&$stats) {
    $pv = max(0.0, (float)($stats['total_pv'] ?? 0));
    $gridOut = max(0.0, (float)($stats['total_grid_out'] ?? 0));
    $batOut = max(0.0, (float)($stats['total_bat_out'] ?? 0));

    if (!empty($stats['pv_exact_counter_present'])) return;
    if (($stats['pv_total_source'] ?? '') === 'integrated_total_with_external_ac') return;
    if ($pv <= 0.0001 || $gridOut <= 0.5) return;
    if ($gridOut <= ($pv + 0.5)) return;
    if ($gridOut <= max(1.0, $batOut * 1.5)) return;

    $stats['pv_total_raw_kwh'] = round($pv, 3);
    $stats['pv_total_export_fallback_kwh'] = round($gridOut, 3);
    $stats['total_pv'] = round($pv + $gridOut, 3);
}

function e3dcKeepIntegratedPvTotalForExternalAc($integratedPvKwh, $integratedDcKwh, $exactE3dcKwh) {
    $integratedPvKwh = max(0.0, (float)$integratedPvKwh);
    $integratedDcKwh = max(0.0, (float)$integratedDcKwh);
    $exactE3dcKwh = max(0.0, (float)$exactE3dcKwh);

    if ($integratedPvKwh <= 0.5 || $exactE3dcKwh <= 0.5 || $integratedDcKwh <= 0.5) return false;
    if ($integratedPvKwh <= $exactE3dcKwh + max(2.0, $exactE3dcKwh * 0.08)) return false;

    // Wenn DC-Integration und E3DC-Zähler eng beieinander liegen, die
    // Live-PV-Leistung aber deutlich höher ist, enthält sie sehr wahrscheinlich
    // externen AC-PV-Anteil. Dann darf der Gesamt-PV-Ertrag nicht auf den
    // E3DC-Zähler reduziert werden.
    return abs($integratedDcKwh - $exactE3dcKwh) <= max(5.0, $exactE3dcKwh * 0.20);
}

function e3dcWallboxExactCounterNeedsIntegralGuard($source) {
    $source = strtolower(trim((string)$source));
    if ($source === '') return false;
    foreach (['native_session_integrated', 'live_wallbox_energy', 'wallbox_native_detail'] as $needle) {
        if (strpos($source, $needle) !== false) return true;
    }
    return false;
}

function e3dcSanitizeWallboxExactCounter($exactKwh, $integratedKwh, $source, &$sanity = null) {
    $sanity = null;
    if (!is_numeric($exactKwh)) return null;
    $exactKwh = (float)$exactKwh;
    if ($exactKwh < 0 || $exactKwh >= 2000) return null;

    $integratedKwh = max(0.0, is_numeric($integratedKwh) ? (float)$integratedKwh : 0.0);
    if (!e3dcWallboxExactCounterNeedsIntegralGuard($source)) {
        if ($integratedKwh > 0.5) {
            $maxExtreme = max($integratedKwh * 3.0, $integratedKwh + 25.0);
            if ($exactKwh > $maxExtreme) {
                $sanity = [
                    'action' => 'extreme_integral_cap',
                    'raw_kwh' => $exactKwh,
                    'integral_kwh' => $integratedKwh,
                    'source' => (string)$source,
                ];
                return $integratedKwh;
            }
        }
        return $exactKwh;
    }

    if ($integratedKwh <= 0.05) {
        if ($exactKwh > 1.0) {
            $sanity = [
                'action' => 'reject_without_integral',
                'raw_kwh' => $exactKwh,
                'integral_kwh' => $integratedKwh,
                'source' => (string)$source,
            ];
            return 0.0;
        }
        return $exactKwh;
    }

    $maxPlausible = max($integratedKwh * 1.35, $integratedKwh + 2.0);
    if ($exactKwh > $maxPlausible) {
        $sanity = [
            'action' => 'integral_cap',
            'raw_kwh' => $exactKwh,
            'integral_kwh' => $integratedKwh,
            'source' => (string)$source,
        ];
        return $integratedKwh;
    }

    return $exactKwh;
}

function e3dcWallboxExactSourceFromHistoryRow($row, $exactKey) {
    if (!is_array($row)) return '';
    if ($exactKey === 'e_wb2') {
        foreach (['e_wb2_source', 'wb2_daily_source', 'wb2_source'] as $key) {
            $source = trim((string)($row[$key] ?? ''));
            if ($source !== '') return $source;
        }
        return '';
    }
    if ($exactKey === 'e_wb') {
        foreach (['e_wb_source', 'wb_daily_source', 'wb_source'] as $key) {
            $source = trim((string)($row[$key] ?? ''));
            if ($source !== '') return $source;
        }
    }
    return '';
}

function applyExactWallboxDailyCounter(&$dailyStats, $wallboxNo, $exactKwh, $source = 'wallbox_daily_counter') {
    if (!is_array($dailyStats) || !isset($dailyStats['stats']) || !is_array($dailyStats['stats'])) return;
    if (!is_numeric($exactKwh)) return;
    $exactKwh = (float)$exactKwh;
    if ($exactKwh < 0 || $exactKwh >= 2000) return;

    $key = ((int)$wallboxNo === 2) ? 'wb2' : 'wb';
    $stats =& $dailyStats['stats'];
    $pvKey = "pv_{$key}_kwh";
    $gridKey = "grid_{$key}_kwh";
    $batKey = "bat_{$key}_kwh";
    $totalKey = "total_{$key}_kwh";

    $current = (float)($stats[$totalKey] ?? (
        (float)($stats[$pvKey] ?? 0) + (float)($stats[$gridKey] ?? 0) + (float)($stats[$batKey] ?? 0)
    ));
    $sanity = null;
    $effectiveKwh = e3dcSanitizeWallboxExactCounter($exactKwh, $current, $source, $sanity);
    if ($effectiveKwh === null || ($sanity['action'] ?? '') === 'reject_without_integral') return;
    if ($effectiveKwh <= 0.001 && $current <= 0.001 && isset($stats[$totalKey])) return;

    if ($current > 0.001) {
        $factor = $effectiveKwh / $current;
        foreach ([$pvKey, $gridKey, $batKey] as $splitKey) {
            $stats[$splitKey] = round((float)($stats[$splitKey] ?? 0) * $factor, 2);
        }
        if (isset($dailyStats['costs']) && is_array($dailyStats['costs'])) {
            if (isset($dailyStats['costs'][$key])) $dailyStats['costs'][$key] = round((float)$dailyStats['costs'][$key] * $factor, 2);
            $saveKey = "save_{$key}";
            if (isset($dailyStats['costs'][$saveKey])) $dailyStats['costs'][$saveKey] = round((float)$dailyStats['costs'][$saveKey] * $factor, 2);
        }
    } else {
        $stats[$pvKey] = round($effectiveKwh, 2);
        $stats[$gridKey] = 0;
        $stats[$batKey] = 0;
    }

    if (($dailyStats['sources']['home_energy_source'] ?? '') === 'energy_balance'
        && isset($stats['total_home_kwh']) && is_numeric($stats['total_home_kwh'])) {
        $oldHome = (float)$stats['total_home_kwh'];
        $newHome = $oldHome - ($effectiveKwh - $current);
        if ($newHome >= -0.05) {
            $newHome = max(0.0, $newHome);
            $factorHome = $oldHome > 0.001 ? $newHome / $oldHome : 0.0;
            foreach (['pv', 'grid', 'bat', 'pv_external', 'pv_e3dc'] as $homeSource) {
                foreach (['kwh', 'pct'] as $suffix) {
                    $homeKey = $homeSource . '_home_' . $suffix;
                    if (isset($stats[$homeKey])) $stats[$homeKey] = round($stats[$homeKey] * $factorHome, 2);
                }
            }
            if ($oldHome <= 0.001 && $newHome > 0.0) $stats['pv_home_kwh'] = round($newHome, 2);
            $stats['total_home_kwh'] = round($newHome, 2);
            foreach (['home', 'save_home'] as $costKey) {
                if (isset($dailyStats['costs'][$costKey])) $dailyStats['costs'][$costKey] = round($dailyStats['costs'][$costKey] * $factorHome, 2);
            }
        } else {
            $stats['total_home_kwh'] = null;
            foreach (['pv', 'grid', 'bat', 'pv_external', 'pv_e3dc'] as $homeSource) {
                $stats[$homeSource . '_home_kwh'] = null;
                $stats[$homeSource . '_home_pct'] = null;
            }
            $dailyStats['costs']['home'] = null;
            $dailyStats['costs']['save_home'] = null;
            $dailyStats['sources']['home_energy_source'] = 'energy_balance_negative';
        }
    }

    $stats[$totalKey] = round($effectiveKwh, 2);
    if (isset($dailyStats['sources']['home_energy_source'])) {
        $dailyStats['sources'][$key . '_energy_source'] = 'daily_counter';
        $dailyStats['sources']['home_includes_unmeasured_consumers'] = array_values(array_diff(
            $dailyStats['sources']['home_includes_unmeasured_consumers'] ?? [], [$key]
        ));
        if ($effectiveKwh <= 0.0) {
            $dailyStats['costs'][$key] = 0.0;
            $dailyStats['costs']['save_' . $key] = 0.0;
        }
    }

    if (($dailyStats['sources']['home_energy_source'] ?? '') === 'energy_balance') {
        $flows = $stats;
        foreach (['pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out'] as $flowKey) {
            $flows['total_' . $flowKey] = $stats['total_' . $flowKey . '_kwh'];
        }
        foreach (['total', 'home', 'bat', 'wb', 'wb2', 'wp', 'climate'] as $costKey) {
            $flows['cost_' . $costKey] = 100.0 * ($dailyStats['costs'][$costKey] ?? 0.0);
            if ($costKey !== 'bat') $flows['save_' . $costKey] = 100.0 * ($dailyStats['costs']['save_' . $costKey] ?? 0.0);
        }
        e3dcReconcileDailyEnergyFlows($flows, $stats['total_home_kwh']);
        e3dcFinalizePvSourceDestinations($flows);
        foreach ($flows as $flowKey => $value) {
            if (isset($stats[$flowKey])) $stats[$flowKey] = round($value, 2);
        }
        foreach (['total', 'home', 'bat', 'wb', 'wb2', 'wp', 'climate'] as $costKey) {
            if (isset($dailyStats['costs'][$costKey])) $dailyStats['costs'][$costKey] = round($flows['cost_' . $costKey] / 100.0, 2);
            if (isset($dailyStats['costs']['save_' . $costKey])) $dailyStats['costs']['save_' . $costKey] = round(($flows['save_' . $costKey] ?? 0.0) / 100.0, 2);
        }
        foreach (['pv' => 'pv', 'grid' => 'grid_in', 'bat' => 'bat_out', 'pv_external' => 'pv_external', 'pv_e3dc' => 'pv_e3dc'] as $flowSource => $totalSource) {
            $denominator = max(0.001, $flows['total_' . $totalSource] ?? $stats[$totalSource . '_kwh'] ?? 0.0);
            foreach (['home', 'bat', 'wb', 'wb2', 'wp', 'climate', 'grid'] as $destination) {
                $valueKey = $flowSource . '_' . $destination . '_kwh';
                $percentKey = $flowSource . '_' . $destination . '_pct';
                if (isset($stats[$valueKey]) && array_key_exists($percentKey, $stats)) $stats[$percentKey] = round(100.0 * $stats[$valueKey] / $denominator);
            }
        }
    }


    $totalPv = max(0.001, (float)($stats['total_pv_kwh'] ?? 0));
    $totalGrid = max(0.001, (float)($stats['total_grid_in_kwh'] ?? 0));
    $totalBat = max(0.001, (float)($stats['total_bat_out_kwh'] ?? 0));
    $stats["pv_{$key}_pct"] = round(((float)($stats[$pvKey] ?? 0) / $totalPv) * 100);
    $stats["grid_{$key}_pct"] = round(((float)($stats[$gridKey] ?? 0) / $totalGrid) * 100);
    $stats["bat_{$key}_pct"] = round(((float)($stats[$batKey] ?? 0) / $totalBat) * 100);

	    $totalCons =
	        (float)($stats['total_home_kwh'] ?? 0) +
	        (float)($stats['total_wb_kwh'] ?? 0) +
	        (float)($stats['total_wb2_kwh'] ?? 0) +
	        (float)($stats['total_wp_kwh'] ?? 0) +
	        (float)($stats['total_climate_kwh'] ?? 0);
    if ($totalCons > 0.001 && ($dailyStats['sources']['home_energy_source'] ?? '') !== 'energy_balance_negative') {
        $gridIn = (float)($stats['total_grid_in_kwh'] ?? 0);
        $dailyStats['autarky_day'] = round(max(0, min(100, (($totalCons - $gridIn) / $totalCons) * 100)), 1);
    }

    if (!isset($dailyStats['sources']) || !is_array($dailyStats['sources'])) {
        $dailyStats['sources'] = [];
    }
    $dailyStats['sources']["{$key}_daily_kwh"] = round($effectiveKwh, 3);
    $dailyStats['sources']["{$key}_daily_source"] = (string)$source;
    if (is_array($sanity)) {
        $dailyStats['sources']["{$key}_daily_raw_kwh"] = round((float)$sanity['raw_kwh'], 3);
        $dailyStats['sources']["{$key}_daily_integral_kwh"] = round((float)$sanity['integral_kwh'], 3);
        $dailyStats['sources']["{$key}_daily_sanity"] = (string)$sanity['action'];
    }
}

function e3dcHistoryUsesStiebelWpCounter($historyLines, $activeDate) {
    foreach ($historyLines as $ln) {
        $d = json_decode($ln, true);
        if (!$d || !isset($d['ts']) || strpos($d['ts'], $activeDate) !== 0) continue;
        $wpType = isset($d['wp_type']) ? (string)$d['wp_type'] : '';
        $source = strtolower((string)($d['e_wp_source'] ?? ''));
        if ($wpType === '4' || strpos($source, 'stiebel') === 0) return true;
    }
    return false;
}

function e3dcDailyExactBaselines($historyLines, $activeDate, $keys, $options = []) {
    $baselines = array_fill_keys($keys, 0.0);
    $midnight = strtotime($activeDate . ' 00:00:00');
    if ($midnight === false) return $baselines;
    $skipBaseline = [];
    if (!empty($options['stiebel_wp_counter']) || e3dcHistoryUsesStiebelWpCounter($historyLines, $activeDate)) {
        $skipBaseline['e_wp'] = true;
    }

    $first = [];
    $earlyMin = [];
    foreach ($historyLines as $ln) {
        $d = json_decode($ln, true);
        if (!$d || !isset($d['ts']) || strpos($d['ts'], $activeDate) !== 0) continue;
        $ts = strtotime($d['ts']);
        if ($ts === false) continue;
        $age = $ts - $midnight;
        if ($age < 0 || $age > 3600) continue;

        foreach ($keys as $k) {
            if (!empty($skipBaseline[$k])) continue;
            if (!isset($d[$k]) || !is_numeric($d[$k])) continue;
            $val = (float)$d[$k];
            if ($val < 0 || $val >= 2000) continue;
            if (!isset($first[$k])) {
                if ($val <= 0) continue;
                $first[$k] = ['ts' => $ts, 'val' => $val];
                $earlyMin[$k] = $val;
            } else {
                $earlyMin[$k] = min($earlyMin[$k], $val);
            }
        }
    }

    foreach ($first as $k => $info) {
        $firstAge = (float)$info['ts'] - (float)$midnight;
        $firstVal = (float)$info['val'];
        $minVal = (float)($earlyMin[$k] ?? $firstVal);
        // E3DC-DB-History kann kurz nach Mitternacht den letzten Bucket von
        // gestern als Tagesanfang liefern. Wenn dieser Wert nicht zeitnah auf
        // null zurückfaellt, ist er die Baseline und kein heutiger Verbrauch.
        if ($firstAge <= 300.0 && $firstVal > 0.05 && ($minVal + 0.05) >= $firstVal) {
            $baselines[$k] = $firstVal;
        }
    }

    return $baselines;
}

function e3dcHistoryWallboxHomeRelation($row, $consumerKey) {
    if (!is_array($row)) return false;
    if (e3dcMarkedWallboxHistory($row)) {
        $role = $row[$consumerKey . '_role'] ?? null;
        return $role === 'external_in_home' || $role === 'measure_only' ? 'home_includes_wb'
            : ($role === 'native_separate' ? 'home_excludes_wb' : '');
    }
    $isWb2 = ((string)$consumerKey === 'wb2');
    $relationKey = $isWb2 ? 'wb2_home_relation' : 'wb_home_relation';
    $relation = strtolower(trim((string)($row[$relationKey] ?? '')));
    if ($relation !== '') return $relation;

    $typeKey = $isWb2 ? 'wb2_native_type' : 'wb_native_type';
    $type = normalizeWallboxTypeConfig($row[$typeKey] ?? '');
    $sourceKeys = $isWb2
        ? ['wb2_source', 'e_wb2_source', 'wb2_daily_source']
        : ['wb_source', 'e_wb_source', 'wb_daily_source'];
    $isE3dcMulti = in_array($type, ['e3dc_multi', 'e3dc_multi_connect'], true);
    foreach ($sourceKeys as $sourceKey) {
        $source = strtolower(trim((string)($row[$sourceKey] ?? '')));
        if (strpos($source, 'e3dc_multi') !== false) $isE3dcMulti = true;
    }
    if (!$isE3dcMulti || !isset($row['home_raw']) || !is_numeric($row['home_raw'])) return '';

    $powerKey = $isWb2 ? 'wb2' : 'wb';
    $wb = max(0.0, e3dcHistoryNumber($row, $powerKey, 0.0));
    if ($wb <= 50.0) return '';
    $pv = e3dcHistoryNumber($row, 'pv', 0.0);
    $grid = e3dcHistoryNumber($row, 'grid', 0.0);
    $bat = e3dcHistoryNumber($row, 'bat', 0.0);
    $homeRaw = max(0.0, e3dcHistoryNumber($row, 'home_raw', 0.0));
    $totalLoad = $pv + $grid - $bat;
    if ($totalLoad < -500.0 || $totalLoad > 60000.0) return '';

    $tolerance = max(250.0, min(1200.0, $wb * 0.18));
    $netGap = $totalLoad - $homeRaw;
    if (abs($netGap - $wb) <= $tolerance) return 'home_excludes_wb';
    if (abs($totalLoad - $homeRaw) <= $tolerance && ($homeRaw + $tolerance) >= $wb) return 'home_includes_wb';
    if (abs($totalLoad - $homeRaw) <= $tolerance && ($homeRaw + $tolerance) < $wb) return 'stale_balance_reject';

    return '';
}

function e3dcHistoryRowMarksExternalConsumer($row, $consumerKey) {
    if (!is_array($row)) return false;
    if (e3dcMarkedWallboxHistory($row)) return in_array($row[$consumerKey . '_role'] ?? null, ['external_in_home', 'measure_only'], true);
    $isWb2 = ((string)$consumerKey === 'wb2');
    $relation = e3dcHistoryWallboxHomeRelation($row, $consumerKey);
    if (in_array($relation, ['home_includes_wb', 'home_includes_wallbox'], true)) return true;
    if (in_array($relation, ['home_excludes_wb', 'home_excludes_wallbox', 'stale_balance_reject'], true)) return false;

    $flagKey = $isWb2 ? 'is_external_wb2' : 'is_external_wb';
    if (!empty($row[$flagKey])) return true;

    $typeKey = $isWb2 ? 'wb2_native_type' : 'wb_native_type';
    $type = normalizeWallboxTypeConfig($row[$typeKey] ?? '');
    if ($type !== '' && $type !== 'none' && strpos($type, 'e3dc') !== 0) return true;

    $sourceKeys = $isWb2
        ? ['wb2_source', 'e_wb2_source', 'wb2_daily_source']
        : ['wb_source', 'e_wb_source', 'wb_daily_source'];
    foreach ($sourceKeys as $sourceKey) {
        $source = strtolower(trim((string)($row[$sourceKey] ?? '')));
        if ($source === '') continue;
        foreach (['openwb', 'mqtt', 'external', 'evcc', 'go-e', 'goe', 'shelly', 'e3dc_multi'] as $needle) {
            if (strpos($source, $needle) !== false) return true;
        }
    }
    return false;
}

function e3dcHistoryNumber($row, $key, $default = 0.0) {
    if (!is_array($row) || !isset($row[$key]) || !is_numeric($row[$key])) return $default;
    return (float)$row[$key];
}

/** Verlaufszeile mit Lücke (null oder keine Zahl) bei PV, Netz oder Akku: keine Probe für Verteilungen. */
function e3dcHistoryRowHasPowerGap($row) {
    if (!is_array($row)) return false;
    foreach (['pv', 'grid', 'bat'] as $key) {
        if (!array_key_exists($key, $row)) continue;
        $value = $row[$key];
        if ($value === null || is_bool($value) || !is_numeric($value) || !is_finite((float)$value)) return true;
    }
    return false;
}

function e3dcMarkedWallboxHistory($row) {
    return ($row['wallbox_history_version'] ?? null) === 1;
}

function e3dcHistoryIntervalLimit($a, $b) {
    // Das neue Verlaufsformat wird minütlich geschrieben. Eine Unterbrechung bis
    // 5 Minuten (Update, Neustart, kurzer Verbindungsausfall) wird vom Wert davor
    // zum Wert danach überbrückt; eine längere Spanne ist eine Messlücke.
    return e3dcMarkedWallboxHistory($a) || e3dcMarkedWallboxHistory($b) ? 301 : 3600;
}

/** Zeile mit allen Werten, die die Verteilung auf Haus und Verbraucher braucht. */
function e3dcHistoryRowSplitKnown($row) {
    if (e3dcCleanHistoryHomePower($row) === null) return false;
    foreach (['pv', 'grid', 'bat', 'wb', 'wb2', 'wp', 'climate'] as $key) {
        $value = e3dcMarkedWallboxHistory($row) && in_array($key, ['wb', 'wb2'], true)
            ? e3dcMarkedHistoryWallboxPower($row, $key) : e3dcHistoryNumber($row, $key, null);
        if ($value === null) return false;
    }
    return true;
}

/**
 * Tagesverlauf im neuen Format: Eine Zeile ohne vollständige Werte zählt für die
 * Verteilung wie eine fehlende Zeile, wenn die vollständigen Zeilen davor und
 * danach (am Tagesrand: der Tagesrand) höchstens 5 Minuten auseinanderliegen.
 * Längere Lücken und Tage ohne vollständige Zeile bleiben unverändert.
 */
function e3dcBridgeShortHistoryGaps($historyLines, $activeDate) {
    $out = [];
    $pending = [];
    $first = null;
    $last = null;
    $lastKnown = null;
    foreach ($historyLines as $line) {
        $row = json_decode($line, true);
        if (!is_array($row) || !isset($row['ts']) || strpos($row['ts'], $activeDate) !== 0) continue;
        $ts = strtotime($row['ts']);
        if ($ts === false) continue;
        $entry = ['ts' => $ts, 'row' => $row];
        if ($first === null) $first = $entry;
        $last = $entry;
        if (!e3dcHistoryRowSplitKnown($row)) {
            $pending[] = $line;
            continue;
        }
        $from = $lastKnown ?? $first;
        if ($pending && $ts - $from['ts'] >= e3dcHistoryIntervalLimit($from['row'], $row)) $out = array_merge($out, $pending);
        $pending = [];
        $out[] = $line;
        $lastKnown = $entry;
    }
    if ($pending && ($lastKnown === null
        || $last['ts'] - $lastKnown['ts'] >= e3dcHistoryIntervalLimit($lastKnown['row'], $last['row']))) {
        $out = array_merge($out, $pending);
    }
    return $out;
}

/** Leistung einer markierten Verlaufszeile, nicht aus dem Status oder aus der Bilanz ergänzt. */
function e3dcMarkedHistoryWallboxPower($row, $prefix) {
    $role = $row[$prefix . '_role'] ?? null;
    if ($role === 'not_configured') return 0.0;
    if (!in_array($role, ['native_separate', 'external_in_home', 'measure_only'], true)
        || ($row[$prefix . '_power_valid'] ?? null) !== true) return null;
    return e3dcWallboxMeasurementNumber($row[$prefix] ?? null);
}

function e3dcCleanHistoryHomePower($row) {
    if (e3dcMarkedWallboxHistory($row)) {
        if (!empty($row['house_includes_unknown_wallbox']) || ($row['home_power_valid'] ?? true) === false) return null;
        foreach (['wb', 'wb2'] as $prefix) {
            $role = $row[$prefix . '_role'] ?? null;
            if (!in_array($role, ['native_separate', 'external_in_home', 'measure_only', 'not_configured'], true)) return null;
            if (in_array($role, ['external_in_home', 'measure_only'], true) && e3dcMarkedHistoryWallboxPower($row, $prefix) === null) return null;
        }
        return e3dcHistoryNumber($row, 'home_base_w', null);
    }
    if (!is_array($row)) return 0.0;
    $home = isset($row['home']) && is_numeric($row['home'])
        ? (float)$row['home']
        : e3dcHistoryNumber($row, 'home_raw', 0.0);
    $home = max(0.0, $home);

    if (!isset($row['home_raw']) || !is_numeric($row['home_raw'])) {
        return $home;
    }
    $homeRaw = max(0.0, (float)$row['home_raw']);
    foreach (['wb', 'wb2'] as $consumerKey) {
        $relation = e3dcHistoryWallboxHomeRelation($row, $consumerKey);
        if (!in_array($relation, ['home_excludes_wb', 'home_excludes_wallbox', 'stale_balance_reject'], true)) continue;
        $wbPower = max(0.0, e3dcHistoryNumber($row, $consumerKey, 0.0));
        $threshold = ($relation === 'stale_balance_reject') ? 50.0 : max(250.0, min(1200.0, $wbPower * 0.18));
        if ($homeRaw > 50.0 && $home < ($homeRaw - $threshold)) {
            $home = $homeRaw;
        }
    }

    $externalLoad = 0.0;
    if (e3dcHistoryRowMarksExternalConsumer($row, 'wb')) {
        $externalLoad += max(0.0, e3dcHistoryNumber($row, 'wb', 0.0));
    }
    if (e3dcHistoryRowMarksExternalConsumer($row, 'wb2')) {
        $externalLoad += max(0.0, e3dcHistoryNumber($row, 'wb2', 0.0));
    }
    $externalLoad += max(
        max(0.0, e3dcHistoryNumber($row, 'wp', 0.0)),
        max(0.0, e3dcHistoryNumber($row, 'hs', 0.0))
    );
    $externalLoad += max(0.0, e3dcHistoryNumber($row, 'climate', 0.0));
    if ($externalLoad <= 50.0) return $home;

    $cleanFromRaw = max(0.0, $homeRaw - $externalLoad);
    $threshold = max(250.0, min(1500.0, $externalLoad * 0.15));
    if ($home > ($cleanFromRaw + $threshold)) {
        return $cleanFromRaw;
    }
    return $home;
}

function e3dcCleanExactHomeEnergy($exactHome, $wbEnergy = 0.0, $wb2Energy = 0.0, $wpEnergy = 0.0, $climateEnergy = 0.0) {
    $home = max(0.0, is_numeric($exactHome) ? (float)$exactHome : 0.0);
    if ($home <= 0.0) return $home;

    $consumerTotal =
        max(0.0, is_numeric($wbEnergy) ? (float)$wbEnergy : 0.0)
        + max(0.0, is_numeric($wb2Energy) ? (float)$wb2Energy : 0.0)
        + max(0.0, is_numeric($wpEnergy) ? (float)$wpEnergy : 0.0)
        + max(0.0, is_numeric($climateEnergy) ? (float)$climateEnergy : 0.0);
    if ($consumerTotal <= 0.05) return $home;
    if (($home + 0.05) < $consumerTotal) return $home;

    return max(0.0, $home - $consumerTotal);
}

function e3dcFitPvSourceDestinations(&$stats, $source, $sourceTotalKey, &$availableByDestination) {
    $destinations = ['home', 'bat', 'wb', 'wb2', 'wp', 'climate', 'grid'];
    $availableTotal = array_sum($availableByDestination);
    $target = min(
        max(0.0, (float)($stats[$sourceTotalKey] ?? 0.0)),
        max(0.0, $availableTotal)
    );
    $values = [];
    $seeded = [];
    foreach ($destinations as $destination) {
        $key = "pv_{$source}_{$destination}_kwh";
        $capacity = max(0.0, (float)($availableByDestination[$destination] ?? 0.0));
        $seed = min($capacity, max(0.0, (float)($stats[$key] ?? 0.0)));
        $values[$destination] = $seed;
        $seeded[$destination] = $seed > 0.000001;
    }

    $allocated = array_sum($values);
    if ($allocated > $target + 0.000001) {
        $factor = $target / max(0.000001, $allocated);
        foreach ($destinations as $destination) {
            $values[$destination] *= $factor;
        }
    } elseif ($allocated < $target - 0.000001) {
        $remaining = $target - $allocated;
        foreach ([true, false] as $seededOnly) {
            if ($remaining <= 0.000001) break;
            $weights = [];
            $weightTotal = 0.0;
            foreach ($destinations as $destination) {
                $capacity = max(
                    0.0,
                    (float)($availableByDestination[$destination] ?? 0.0) - $values[$destination]
                );
                if ($capacity <= 0.000001 || ($seededOnly && !$seeded[$destination])) continue;
                $weight = $seededOnly ? max(0.000001, $values[$destination]) : $capacity;
                $weights[$destination] = [$weight, $capacity];
                $weightTotal += $weight;
            }
            if ($weightTotal <= 0.000001) continue;
            $roundBudget = $remaining;
            foreach ($weights as $destination => [$weight, $capacity]) {
                $addition = min($capacity, $roundBudget * ($weight / $weightTotal));
                $values[$destination] += $addition;
            }
            $remaining = max(0.0, $target - array_sum($values));
        }
    }

    foreach ($destinations as $destination) {
        $key = "pv_{$source}_{$destination}_kwh";
        $value = min(
            max(0.0, (float)($availableByDestination[$destination] ?? 0.0)),
            max(0.0, (float)($values[$destination] ?? 0.0))
        );
        $stats[$key] = $value;
        $availableByDestination[$destination] = max(
            0.0,
            (float)($availableByDestination[$destination] ?? 0.0) - $value
        );
    }
}

function e3dcFinalizePvSourceDestinations(&$stats) {
    $available = [];
    foreach (['home', 'bat', 'wb', 'wb2', 'wp', 'climate', 'grid'] as $destination) {
        $available[$destination] = max(0.0, (float)($stats["pv_{$destination}_kwh"] ?? 0.0));
    }
    e3dcFitPvSourceDestinations($stats, 'external', 'pv_external_kwh', $available);
    e3dcFitPvSourceDestinations($stats, 'e3dc', 'pv_e3dc_kwh', $available);
}

/**
 * Tagesbilanz aus bestätigten Zählern bzw. lückenlosen Leistungsintegralen.
 * Der Hauszähler hat je Anlage andere Messpunkte und ist hier keine Quelle.
 * „wp“ enthält im Verlauf bereits den Heizstab; „hs“ ist nur sein Teilwert.
 */
function e3dcDailyBalanceInputs($historyLines, $activeDate, $options = []) {
    $keys = ['pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out', 'wb', 'wb2', 'wp', 'climate'];
    $exactKeys = array_map(function($key) { return 'e_' . $key; }, $keys);
    $baselines = e3dcDailyExactBaselines($historyLines, $activeDate, $exactKeys, $options);
    $exact = array_fill_keys($keys, null);
    $exactSource = array_fill_keys($keys, '');
    $exactAt = array_fill_keys($keys, null);
    $integral = array_fill_keys($keys, 0.0);
    $complete = array_fill_keys($keys, true);
    $previous = null;
    $intervals = 0;
    $externalPv = false;
    $lastTs = null;
    $heaterIntegral = 0.0;
    $heaterComplete = true;
    $homeIntegral = 0.0;
    $homeComplete = true;
    $marked = false;
    $unknownSeconds = 0.0;
    $integralKeys = array_merge($keys, ['hs', 'home']);
    $lastValid = [];
    $integrated = [];
    $firstTs = null;
    // Messlücke einer Größe; beim Haus zählen die Sekunden für den Hinweis.
    $gap = function($key, $seconds) use (&$complete, &$homeComplete, &$heaterComplete, &$unknownSeconds) {
        if ($key === 'home') {
            $homeComplete = false;
            $unknownSeconds += $seconds;
        } elseif ($key === 'hs') {
            $heaterComplete = false;
        } else {
            $complete[$key] = false;
        }
    };
    foreach ($historyLines as $line) {
        $row = json_decode($line, true);
        if (!is_array($row) || !isset($row['ts']) || substr($row['ts'], 0, 10) !== $activeDate) continue;
        $ts = strtotime($row['ts']);
        if ($ts === false) continue;
        if ($firstTs === null) $firstTs = $ts;
        if ($previous === null && !empty($options['require_day_start'])
            && $ts - (new DateTimeImmutable($activeDate, new DateTimeZone('Europe/Berlin')))->getTimestamp() >= 3600) {
            $complete = array_fill_keys($keys, false);
            $heaterComplete = false;
            $homeComplete = false;
        }
        $lastTs = $ts;
        $marked = $marked || e3dcMarkedWallboxHistory($row);
        $externalPv = $externalPv || !empty($row['pv_external_topology_present'])
            || e3dcHistoryNumber($row, 'pv_external_w', 0.0) > 0.0;
        $power = [];
        foreach ($keys as $key) {
            $powerKey = $key === 'pv' && array_key_exists('pv_total_w', $row) ? 'pv_total_w' : $key;
            if (strpos($key, 'grid_') === 0) $powerKey = 'grid';
            if (strpos($key, 'bat_') === 0) $powerKey = 'bat';
            $value = e3dcMarkedWallboxHistory($row) && in_array($key, ['wb', 'wb2'], true)
                ? e3dcMarkedHistoryWallboxPower($row, $key) : e3dcHistoryNumber($row, $powerKey, null);
            if (array_key_exists('rscp_sample_valid', $row) && !$row['rscp_sample_valid']) $value = null;
            if (strpos($key, 'grid_') === 0 && array_key_exists('grid_power_valid', $row) && !$row['grid_power_valid']) $value = null;
            if (array_key_exists($key . '_power_valid', $row) && !$row[$key . '_power_valid']) $value = null;
            if ($key === 'pv' && !empty($row['pv_external_topology_present'])
                && array_key_exists('pv_external_power_valid', $row) && !$row['pv_external_power_valid']) $value = null;
            if ($value !== null && !is_finite($value)) $value = null;
            if ($value !== null) {
                if (in_array($key, ['grid_out', 'bat_out'], true)) $value = -$value;
                $value = max(0.0, $value);
            }
            $power[$key] = $value;
            $counterKey = 'e_' . $key;
            $counter = e3dcHistoryNumber($row, $counterKey, null);
            if (e3dcMarkedWallboxHistory($row) && in_array($key, ['wb', 'wb2'], true)
                && trim((string)($row[$counterKey . '_source'] ?? '')) === '') $counter = null;
            if (array_key_exists('rscp_sample_valid', $row) && !$row['rscp_sample_valid']) $counter = null;
            if (array_key_exists($counterKey . '_valid', $row) && !$row[$counterKey . '_valid']) $counter = null;
            if ($counter === null || !is_finite($counter) || $counter < 0.0 || $counter >= 2000.0) continue;
            $baseline = $baselines[$counterKey] ?? 0.0;
            // Ein unveränderter Altwert nach Mitternacht bestätigt keine Null.
            if ($baseline > 0.0 && $counter <= $baseline) continue;
            $counter = max(0.0, $counter - $baseline);
            $exactAt[$key] = $ts;
            if ($exact[$key] === null || $counter === 0.0 || $counter > $exact[$key] || $exact[$key] - $counter > 5.0) {
                $exact[$key] = $counter;
                $exactSource[$key] = e3dcWallboxExactSourceFromHistoryRow($row, $counterKey);
            }
        }
        $power['hs'] = e3dcHistoryNumber($row, 'hs', null);
        $power['home'] = e3dcCleanHistoryHomePower($row);
        if ($previous !== null) {
            $dt = $ts - $previous['ts'];
            $limit = e3dcHistoryIntervalLimit($row, $previous['row']);
            if ($dt > 0) $intervals++;
            if ($limit < 3600) {
                // Neues Format: je Größe vom letzten gültigen Wert zum nächsten gültigen
                // Wert; fehlende Zeilen und Zeilen ohne gültigen Wert bis 5 Minuten werden
                // so überbrückt, eine längere Spanne ist eine Messlücke.
                foreach ($integralKeys as $key) {
                    if ($power[$key] === null) continue;
                    $span = $ts - ($lastValid[$key][0] ?? $firstTs);
                    if (isset($lastValid[$key]) && $span > 0 && $span < $limit) {
                        $energy = ($lastValid[$key][1] + $power[$key]) / 2.0 * $span / 3600000.0;
                        if ($key === 'home') $homeIntegral += $energy;
                        elseif ($key === 'hs') $heaterIntegral += max(0.0, $energy);
                        else $integral[$key] += $energy;
                        $integrated[$key] = true;
                    } elseif ($span >= $limit) {
                        $gap($key, $span);
                    }
                }
            } else {
                if ($dt > 0 && $dt < $limit && $power['home'] !== null && $previous['power']['home'] !== null) {
                    $homeIntegral += ($power['home'] + $previous['power']['home']) / 2.0 * $dt / 3600000.0;
                    $integrated['home'] = true;
                } else {
                    $homeComplete = false;
                }
                if ($dt > 0 && $dt < $limit && $power['hs'] !== null && $previous['power']['hs'] !== null) {
                    $heaterIntegral += max(0.0, ($power['hs'] + $previous['power']['hs']) / 2.0) * $dt / 3600000.0;
                    $integrated['hs'] = true;
                } else {
                    $heaterComplete = false;
                }
                foreach ($keys as $key) {
                    if ($dt <= 0 || $dt >= $limit || $power[$key] === null || $previous['power'][$key] === null) {
                        $complete[$key] = false;
                        continue;
                    }
                    $integral[$key] += ($power[$key] + $previous['power'][$key]) / 2.0 * $dt / 3600000.0;
                    $integrated[$key] = true;
                }
            }
        }
        foreach ($integralKeys as $key) {
            if ($power[$key] !== null) $lastValid[$key] = [$ts, $power[$key]];
        }
        $previous = ['ts' => $ts, 'power' => $power, 'row' => $row];
    }
    if ($previous !== null && e3dcMarkedWallboxHistory($previous['row'])) {
        // Tagesrand: Ohne Wert danach bleibt eine Spanne bis 5 Minuten offen; eine
        // Größe ohne eine einzige belegte Spanne ist nicht gemessen (nie 0).
        $limit = e3dcHistoryIntervalLimit($previous['row'], $previous['row']);
        foreach ($integralKeys as $key) {
            $span = $lastTs - ($lastValid[$key][0] ?? $firstTs);
            if ($span >= $limit) $gap($key, $span);
            elseif (empty($integrated[$key])) $gap($key, 0);
        }
    }
    $values = [];
    $sources = [];
    $wallboxExactAccepted = [];
    foreach ($keys as $key) {
        $measured = $intervals > 0 && $complete[$key];
        $counter = $exact[$key];
        $counterAgeLimit = $marked && in_array($key, ['wb', 'wb2'], true) ? 120 : 3600;
        if ($exactAt[$key] !== null && $lastTs - $exactAt[$key] >= $counterAgeLimit) $counter = null;
        // Zusatz-PV ist in e_pv je nach vorhandenen DB-PM-Zählern enthalten.
        // Das Gesamtleistungsintegral ist eindeutig; niemals blind addieren.
        if ($key === 'pv' && $externalPv) {
            $values[$key] = $measured ? $integral[$key] : null;
            $sources[$key] = $measured ? 'integrated_total_with_external_ac' : 'external_pv_integral_incomplete';
            continue;
        }
        if (in_array($key, ['wb', 'wb2'], true) && $counter !== null) {
            if ($marked && !$measured && ($exactSource[$key] === '' || e3dcWallboxExactCounterNeedsIntegralGuard($exactSource[$key]))) {
                $counter = null;
            }
            $sanity = null;
            // Das Teilintegral einer Lücke ist keine obere Schranke für einen unabhängigen Zähler.
            $guardIntegral = $marked && !$measured ? 0.0 : $integral[$key];
            $counter = e3dcSanitizeWallboxExactCounter($counter, $guardIntegral, $exactSource[$key], $sanity);
            $wallboxExactAccepted[$key] = $counter !== null && $sanity === null;
            if (($sanity['action'] ?? '') === 'reject_without_integral') $counter = null;
        }
        // Ältere Verläufe führen nicht verfügbare Zähler als konstante Null.
        // Ein vorhandenes positives Integral bleibt dann die Messquelle.
        if ($counter !== null && ($counter > 0.0 || !$measured || $integral[$key] <= 0.0)) {
            // Der WP-Tageszähler enthält den separat gemessenen Heizstab nicht.
            $values[$key] = $counter + (($key === 'wp' && $heaterComplete) ? $heaterIntegral : 0.0);
            $sources[$key] = $key === 'pv' ? 'exact_e3dc_counter' : 'daily_counter';
        } elseif ($measured) {
            $values[$key] = $integral[$key];
            $sources[$key] = 'power_integral';
        } elseif ($marked && in_array($key, ['wb', 'wb2', 'wp', 'climate'], true) && !empty($integrated[$key])) {
            // Der gemessene Teil bleibt beim Verbraucher, der Rest steckt im Hausverbrauch.
            $values[$key] = $integral[$key];
            $sources[$key] = 'power_integral_partial';
        } else {
            $values[$key] = null;
            $sources[$key] = 'measurement_missing_or_incomplete';
        }
    }
    if ($marked && $intervals === 0) $complete = array_fill_keys($keys, false);
    return ['values' => $values, 'sources' => $sources, 'integral_complete' => $complete,
        'marked' => $marked, 'home_integral' => $intervals > 0 && $homeComplete ? $homeIntegral : null,
        'unknown_seconds' => $unknownSeconds, 'integral' => $integral,
        'wallbox_exact_sources' => $exactSource, 'wallbox_exact_accepted' => $wallboxExactAccepted];
}

/** Hausverbrauch aus der Tagesbilanz: Quellen minus einzeln gemessene Verbraucher. */
function e3dcDailyHomeFromBalance($values, &$reason) {
    $home = 0.0;
    foreach (['pv' => 1, 'grid_in' => 1, 'grid_out' => -1, 'bat_out' => 1, 'bat_in' => -1] as $key => $sign) {
        if ($values[$key] === null) {
            $reason = 'balance_source_missing_' . $key;
            return null;
        }
        $home += $sign * $values[$key];
    }
    foreach (['wb', 'wb2', 'wp', 'climate'] as $key) {
        if ($values[$key] !== null) $home -= $values[$key];
    }
    if (max(0.0, $values['grid_out'] - $values['bat_out'])
        + max(0.0, $values['bat_in'] - $values['grid_in']) > $values['pv'] + 0.05) {
        $reason = 'energy_balance_inconsistent_sources';
        return null;
    }
    if ($home < -0.05) {
        $reason = 'energy_balance_negative';
        return null;
    }
    return max(0.0, $home);
}

function e3dcApplyDailyConsumerEnergy(&$stats, $key, $energy) {
    $split = ['pv_' . $key . '_kwh', 'grid_' . $key . '_kwh', 'bat_' . $key . '_kwh'];
    $sum = array_sum(array_map(function($name) use ($stats) { return $stats[$name] ?? 0.0; }, $split));
    $fields = array_merge($split, ['cost_' . $key, 'save_' . $key]);
    if ($energy === null || $energy <= 0.0) {
        foreach ($fields as $name) $stats[$name] = 0.0;
    } else {
        e3dcApplyExactEnergySplit($stats, $energy, $sum, $fields, 'pv_' . $key . '_kwh');
    }
}

/** Quellen und Verbraucher auf dieselbe Tagesbilanz begrenzen. */
function e3dcReconcileDailyEnergyFlows(&$stats, $homeEnergy) {
    if ($homeEnergy === null) return;
    $sources = ['pv' => $stats['total_pv'], 'grid' => $stats['total_grid_in'], 'bat' => $stats['total_bat_out']];
    $loads = ['home', 'wb', 'wb2', 'wp', 'climate'];
    $oldGrid = [];
    $oldSelf = [];
    foreach (array_merge($loads, ['bat']) as $key) {
        $oldGrid[$key] = $stats['grid_' . $key . '_kwh'];
        if ($key !== 'bat') $oldSelf[$key] = $stats['pv_' . $key . '_kwh'] + $stats['bat_' . $key . '_kwh'];
    }
    // Einspeisung stammt aus PV/Akku; Ladung aus PV/Netz. Die Zähler können
    // auch Energie während einer Lücke enthalten, die im Integral noch fehlt.
    $export = $stats['total_grid_out'];
    $charge = $stats['total_bat_in'];
    $pvExportMin = max(0.0, $export - $sources['bat']);
    $pvChargeMin = max(0.0, $charge - $sources['grid']);
    if ($pvExportMin + $pvChargeMin > $sources['pv'] + 0.05) return;
    $stats['pv_grid_kwh'] = min($export, max($pvExportMin, min($stats['pv_grid_kwh'], $sources['pv'] - $pvChargeMin)));
    $stats['bat_grid_kwh'] = max(0.0, $export - $stats['pv_grid_kwh']);
    $stats['pv_bat_kwh'] = min($charge, max($pvChargeMin, min($stats['pv_bat_kwh'], $sources['pv'] - $stats['pv_grid_kwh'])));
    $stats['grid_bat_kwh'] = max(0.0, $charge - $stats['pv_bat_kwh']);
    $available = [
        'pv' => max(0.0, $sources['pv'] - $stats['pv_grid_kwh'] - $stats['pv_bat_kwh']),
        'grid' => max(0.0, $sources['grid'] - $stats['grid_bat_kwh']),
        'bat' => max(0.0, $sources['bat'] - $stats['bat_grid_kwh']),
    ];
    $missing = array_fill_keys(['wb', 'wb2', 'wp', 'climate'], 0.0);
    // Überbelegte Quellen begrenzen, dabei die Verbrauchermengen erhalten.
    foreach ($available as $source => $capacity) {
        $used = 0.0;
        foreach ($missing as $key => $_) $used += $stats[$source . '_' . $key . '_kwh'];
        $factor = $used > $capacity && $used > 0.0 ? $capacity / $used : 1.0;
        foreach ($missing as $key => $_) {
            $field = $source . '_' . $key . '_kwh';
            $before = $stats[$field];
            $stats[$field] *= $factor;
            $missing[$key] += $before - $stats[$field];
        }
        $available[$source] = max(0.0, $capacity - $used * $factor);
    }
    foreach ($missing as $key => $energy) {
        $room = array_sum($available);
        if ($room <= 0.0) continue;
        foreach ($available as $source => $capacity) {
            $addition = min($capacity, $energy * $capacity / $room);
            $stats[$source . '_' . $key . '_kwh'] += $addition;
            $available[$source] -= $addition;
        }
    }
    foreach ($available as $source => $energy) $stats[$source . '_home_kwh'] = $energy;
    // Belegte Intervallpreise bleiben gewichtet erhalten. Für verschobene
    // Anteile ohne Preiszuordnung dient der vorhandene Tagesmischpreis.
    $averagePrice = $sources['grid'] > 0.001 ? $stats['cost_total'] / $sources['grid'] : 0.0;
    $costSum = 0.0;
    foreach (array_merge($loads, ['bat']) as $key) {
        $energy = $stats['grid_' . $key . '_kwh'];
        $stats['cost_' . $key] = $oldGrid[$key] > 0.001
            ? $stats['cost_' . $key] * $energy / $oldGrid[$key]
            : $energy * $averagePrice;
        $costSum += $stats['cost_' . $key];
    }
    if (abs($costSum) > 0.000001) {
        foreach (array_merge($loads, ['bat']) as $key) $stats['cost_' . $key] *= $stats['cost_total'] / $costSum;
    } elseif ($sources['grid'] > 0.001) {
        foreach (array_merge($loads, ['bat']) as $key) $stats['cost_' . $key] = $stats['grid_' . $key . '_kwh'] * $averagePrice;
    }
    $stats['save_total'] = 0.0;
    foreach ($loads as $key) {
        $energy = $stats['pv_' . $key . '_kwh'] + $stats['bat_' . $key . '_kwh'];
        $stats['save_' . $key] = $oldSelf[$key] > 0.001
            ? $stats['save_' . $key] * $energy / $oldSelf[$key]
            : $energy * $averagePrice;
        $stats['save_total'] += $stats['save_' . $key];
    }
}

/** Tagesaufteilung aus der Messhistorie, niemals aus der alten Gesamtsumme. */
function e3dcClimateDailyBreakdown($day, $options = []) {
    $rows = [];
    $now = (float)($options['now'] ?? time());
    $path = '/var/www/html/data/climate_history/' . $day . '.jsonl';
    try { $lines = is_readable($path) ? (@file($path, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: []) : []; }
    catch (Throwable $error) { $lines = []; }
    foreach ($lines as $line) {
        $row = json_decode($line, true);
        if (is_array($row) && substr((string)($row['ts'] ?? ''), 0, 10) === $day) $rows[] = $row;
    }
    $livePath = '/var/www/html/ramdisk/climate_load.json';
    try { $live = is_readable($livePath) ? @json_decode((string)@file_get_contents($livePath), true) : null; }
    catch (Throwable $error) { $live = null; }
    if (is_array($live) && substr((string)($live['ts_iso'] ?? ''), 0, 10) === $day) {
        $live['_live_age'] = $now - (float)($live['ts'] ?? 0);
        $live['ts_epoch'] = $live['ts'] ?? null;
        $live['ts'] = $live['ts_iso'];
        $live['meter_samples'] = is_array($live['meters'] ?? null) ? $live['meters'] : [$live];
        $rows[] = $live;
    }
    // Neue Zeilen nach dem tatsächlichen Zeitpunkt ordnen. Althistorien ohne
    // Epoch behalten die bestätigte Erzeugerreihenfolge, auch bei Winterzeit.
    $anchored = !empty($rows);
    foreach ($rows as $row) $anchored = $anchored && is_numeric($row['ts_epoch'] ?? null);
    if ($anchored) usort($rows, static fn($a, $b) => (float)$a['ts_epoch'] <=> (float)$b['ts_epoch']);
    $end = min($now, (float)strtotime($day . ' +1 day'));
    $meters = [];
    $seen = [];
    $lastHistoryEpoch = null;
    foreach ($rows as $row) {
        $epoch = is_numeric($row['ts_epoch'] ?? null) ? (float)$row['ts_epoch'] : strtotime((string)$row['ts']);
        if ($epoch === false || $epoch > $end) continue;
        if (isset($row['_live_age']) && $lastHistoryEpoch !== null && $epoch < $lastHistoryEpoch) continue;
        if (!isset($row['_live_age'])) $lastHistoryEpoch = $epoch;
        $samples = $row['meter_samples'] ?? $row['meters'] ?? [];
        // Fehlende Metadaten alter Zeilen sind kein Beleg einer Entfernung.
        $configurationKnown = array_key_exists('meter_samples', $row) || array_key_exists('meters', $row);
        if (!is_array($samples)) continue;
        $present = [];
        foreach ($samples as $index => $m) {
            if (!is_array($m) || empty($m['ip']) || empty($m['phase']) || ($m['source'] ?? '') === 'disabled') continue;
            // Zähleradresse und Messkanal bilden die Identität, der Anzeigename gehört nicht dazu.
            $id = hash('sha256', strtolower(trim($m['ip'])) . ':' . $m['phase']);
            $present[$id] = true;
            $value = $m['daily_kwh'] ?? null;
            $valid = is_numeric($value) && is_finite((float)$value) && (float)$value >= 0
                && ($m['energy_valid'] ?? !empty($m['online'])) && empty($m['daily_baseline_error'])
                && (!isset($row['_live_age']) || ($row['_live_age'] >= 0 && $row['_live_age'] <= 120))
                && (empty($m['energy_date']) || $m['energy_date'] === $day);
            if (!isset($meters[$id])) {
                $meters[$id] = ['identity' => $id, 'slot' => $index + 1, 'name' => (string)($m['name'] ?? ('Anlage ' . ($index + 1))),
                    'daily_kwh' => null, 'reason' => '', 'complete' => true, 'first_ts' => $row['ts'], 'last_ts' => $row['ts']];
                // Ein angebrochener Messtag ist eine bekannte Teilmenge, kein vollständiger Tageswert.
                if (substr($row['ts'], 11, 8) > '00:02:00') $meters[$id]['reason'] = 'partial_day';
            }
            $entry =& $meters[$id];
            $baseline = $m['energy_baseline_kwh'] ?? null;
            if ($valid && isset($seen[$id]) && ((float)$value + 0.001 < $seen[$id]['value']
                || (is_numeric($baseline) && is_numeric($seen[$id]['baseline']) && abs((float)$baseline - $seen[$id]['baseline']) > 0.001))) {
                $entry['reason'] = 'counter_reset';
            }
            if (!empty($entry['removed'])) $entry['reason'] = 'interrupted_day';
            $entry['name'] = (string)($m['name'] ?? $entry['name']);
            $entry['slot'] = $index + 1;
            $entry['last_ts'] = $row['ts'];
            $entry['_last_epoch'] = $epoch;
            $broken = in_array($entry['reason'], ['counter_reset', 'removed_midday', 'interrupted_day'], true);
            $entry['daily_kwh'] = $valid && !$broken ? (float)$value : null;
            if (!$valid && !$broken) $entry['reason'] = isset($row['_live_age']) && $row['_live_age'] > 120 ? 'stale' : ((string)($m['energy_reason'] ?? '') ?: 'energy_missing');
            elseif ($valid && !$broken && !in_array($entry['reason'], ['partial_day'], true)) {
                $entry['reason'] = substr($entry['first_ts'], 11, 8) > '00:02:00' ? 'partial_day' : '';
            }
            $entry['complete'] = $entry['daily_kwh'] !== null && $entry['reason'] === '';
            if ($valid) $seen[$id] = ['value' => (float)$value, 'baseline' => $baseline];
            unset($entry);
        }
        foreach ($meters as $id => &$entry) {
            if (!isset($present[$id]) && $configurationKnown) {
                $entry['removed'] = true;
                $entry['daily_kwh'] = null;
                $entry['complete'] = false;
                $entry['reason'] = 'removed_midday';
            }
        }
        unset($entry);
    }
    foreach ($meters as &$entry) {
        // Ein bestätigter Teilstand ist keine Bestätigung des aktuellen bzw.
        // abschließenden Tagesstands. Die bekannte Teilenergie bleibt erhalten.
        $age = $end - (float)($entry['_last_epoch'] ?? 0);
        if ($entry['daily_kwh'] !== null && ($age < 0 || $age > 120)) {
            $entry['complete'] = false;
            $entry['reason'] = 'end_missing';
        }
        unset($entry['_last_epoch']);
    }
    unset($entry);
    return array_values($meters);
}

/** Monate und Jahre ausschließlich aus der dauerhaften Tagesablage bilden. */
function e3dcClimateStatsBreakdown($db, $period, $length) {
    if (!in_array($length, [4, 7, 10], true)) return [];
    try {
        $stmt = $db->prepare('SELECT date, climate_meters FROM daily_stats WHERE substr(date, 1, ?) = ? ORDER BY date');
        $stmt->execute([$length, $period]);
        $days = $stmt->fetchAll(PDO::FETCH_ASSOC);
    } catch (Exception $e) { return []; } // Alte DB bis zum ersten Archiver-Zyklus lesbar.
    $decodeDay = static function($day) {
        $entries = json_decode($day['climate_meters'] ?? 'null', true) ?: [];
        // Eine laufend bestätigte Messung ist erst nach dem Abschlussbeleg ein
        // vollständiger vergangener Tag; auch ältere gespeicherte Teilstände.
        if (($day['date'] ?? '') < date('Y-m-d')) {
            foreach ($entries as &$entry) {
                if (empty($entry['day_closed'])) {
                    $entry['complete'] = false;
                    if (empty($entry['reason'])) $entry['reason'] = 'end_missing';
                }
            }
            unset($entry);
        }
        return $entries;
    };
    if ($length === 10) return $decodeDay($days[0] ?? []);
    $result = [];
    foreach ($days as $day) {
        foreach ($decodeDay($day) as $m) {
            if (!is_array($m) || empty($m['identity'])) continue;
            $id = $m['identity'];
            if (!isset($result[$id])) $result[$id] = $m + ['recorded_days' => 0];
            else {
                $entry =& $result[$id];
                $entry['daily_kwh'] = $entry['daily_kwh'] !== null && ($m['daily_kwh'] ?? null) !== null
                    ? $entry['daily_kwh'] + $m['daily_kwh'] : null;
                $entry['complete'] = $entry['complete'] && !empty($m['complete']);
                if (!empty($m['reason'])) $entry['reason'] = $m['reason'];
                $entry['name'] = $m['name'];
                $entry['last_ts'] = $m['last_ts'];
                unset($entry);
            }
            $result[$id]['recorded_days']++;
        }
    }
    foreach ($result as &$m) {
        if ($m['recorded_days'] < count($days)) {
            $m['complete'] = false;
            if (empty($m['reason']) || $m['reason'] === 'end_missing') $m['reason'] = 'partial_period';
        }
    }
    unset($m);
    return array_values($result);
}

/** Bindet die Winterdiagnose an den Messrahmen und die Beobachtungen beider Dienste. */
function e3dcWpWinterSample(array $frame, array $sample, int $ts, int $now, int $wpType, $storage, $heat): array {
    $evidence = ['curve_below' => null, 'grid_only' => null, 'run_start_ts' => null];
    if (($frame['RSCP_Sample_Valid'] ?? null) !== true || $now < $ts || $now - $ts > 30
        || e3dcParsePayloadTimestamp($frame['_ts'] ?? null) !== $ts) return $evidence;
    $number = static fn($value) => (is_int($value) || is_float($value)) && is_finite((float)$value) ? $value : null;
    $near = static fn($value, $age) => $value !== null && $value <= $now && abs($value - $ts) <= $age;

    $corridor = $storage['corridor_now'] ?? [];
    $plan = $storage['storage_plan_id'] ?? null;
    $floor = $number($corridor['floor_soc'] ?? null);
    $soc = $sample['soc'];
    if ($soc !== null && ($frame['SOC_Valid'] ?? null) === true && ($storage['soc_valid'] ?? null) === true
        && $number($storage['soc'] ?? null) !== null && (float)$soc === (float)$storage['soc'] && ($storage['live_stale'] ?? null) === false
        && ($corridor['valid'] ?? null) === true && ($corridor['source'] ?? null) === 'storage_manager.adaptive_curve_context'
        && is_string($plan) && $plan !== '' && ($corridor['plan_id'] ?? null) === $plan
        && $floor !== null && $floor >= 0 && $floor <= 100
        && $near($number($corridor['ts'] ?? null), 10) && ($number($corridor['valid_until_ts'] ?? null) ?? 0) >= $now) {
        $evidence['curve_below'] = $soc < $floor;
    }

    $status = $heat['status'] ?? [];
    $running = $heat['wp_compressor_running'] ?? null;
    if (($heat['wp_type'] ?? null) !== $wpType || ($heat['wp_compressor_observation_valid'] ?? null) !== true
        || !is_bool($running) || ($status['valid'] ?? null) !== true || ($status['source_fresh'] ?? null) !== true
        || !$near($number($status['source_ts'] ?? null), 30)
        || !$near(e3dcParsePayloadTimestamp($heat['ts'] ?? null), 30)) return $evidence;
    $heatData = $heat['data'] ?? [];
    $power = $number($heatData['Leistung_Verdichter_W'] ?? null);
    if ($wpType === 5 && ($heatData['dimplex_compressor_source'] ?? null) !== 'modbus_coil'
        && (($heatData['dimplex_compressor_source'] ?? null) !== 'electric_power_threshold'
            || $power === null || $power < 0)) return $evidence;
    if (!$running) {
        $evidence['grid_only'] = false;
        return $evidence;
    }

    $start = $number($heat['wp_compressor_last_start_ts'] ?? null);
    if ($start === null || $start <= 0 || $start > $ts) return $evidence;
    $evidence['run_start_ts'] = $start;
    $grid = $sample['grid'];
    if ($grid === null || ($frame['Grid_Power_Valid'] ?? null) !== true) return $evidence;
    if ($grid <= 0) {
        $evidence['grid_only'] = false;
        return $evidence;
    }
    // Nur bei gemessener Netzdeckung ohne PV, Akkuentladung oder Fahrzeugrückspeisung
    // ist der Netzbezug der WP eindeutig zuzuordnen. Die Hausbilanz bleibt unberührt.
    if ($wpType === 4 && ($heatData['stiebel_power_estimated'] ?? null) !== false) return $evidence;
    $extPv = $number($frame['Ext_PV_Power'] ?? null);
    $wallbox = $number($frame['Wallbox_Power'] ?? null);
    $inverter = $frame['ext_inverter'] ?? [];
    $inverterQuiet = empty($inverter['enabled'])
        || (($inverter['valid'] ?? null) === true && $number($inverter['ac_w'] ?? null) !== null
            && (float)$inverter['ac_w'] === 0.0
            && $near($number($inverter['sample_ts'] ?? null), 30));
    if ($power !== null && $power > 0 && $grid >= $power
        && ($frame['PV_Power_Valid'] ?? null) === true && $sample['pv'] !== null && $sample['pv'] == 0
        && ($frame['Ext_PV_Power_Valid'] ?? null) === true && $extPv !== null && $extPv == 0
        && ($frame['Battery_Power_Valid'] ?? null) === true && $sample['bat'] !== null && $sample['bat'] >= 0
        && ($frame['Wallbox_Power_Valid'] ?? null) === true && $wallbox !== null && $wallbox >= 0
        && $inverterQuiet) {
        $evidence['grid_only'] = true;
    }
    return $evidence;
}

/** Ordnet Läufe einer Ortsnacht zu. Die Nacht trägt das Datum ihres Morgens. */
function e3dcWpWinterNight(array $historyLines, string $day, array $config, int $now): array {
    $result = ['day' => $day, 'count' => null, 'complete' => false, 'curve_below' => null, 'reason' => 'daylight_unknown'];
    $noon = new DateTimeImmutable($day . ' 12:00:00', new DateTimeZone('Europe/Berlin'));
    $prior = $noon->modify('-1 day');
    $lat = parseNumericConfigValue($config['hoehe'] ?? null, 51.16);
    $lon = parseNumericConfigValue($config['laenge'] ?? null, 10.45);
    if (!is_finite($lat) || abs($lat) > 90 || !is_finite($lon) || abs($lon) > 180) return $result;
    $priorSun = date_sun_info($prior->getTimestamp(), $lat, $lon);
    $dayStart = $priorSun['sunrise'];
    $nightStart = $priorSun['sunset'];
    $nightEnd = date_sun_info($noon->getTimestamp(), $lat, $lon)['sunrise'];
    if (!is_int($dayStart) || !is_int($nightStart) || !is_int($nightEnd)
        || $dayStart >= $nightStart || $nightStart >= $nightEnd) return $result;

    $curveSamples = [];
    $nightSamples = [];
    $runs = [];
    $curveBelow = false;
    foreach ($historyLines as $line) {
        $row = json_decode($line, true);
        $sample = $row['wp_winter'] ?? []; // Altbestand ohne zusätzliche Messbelege.
        $ts = e3dcParsePayloadTimestamp($row['ts'] ?? null);
        if ($ts === null || $ts < $dayStart || $ts > $now || $ts >= $nightEnd) continue;
        if ($ts < $nightStart) {
            $below = $sample['curve_below'] ?? null;
            $curveSamples[$ts] = is_bool($below);
            $curveBelow = $curveBelow || $below === true;
            continue;
        }
        $grid = $sample['grid_only'] ?? null;
        $start = $sample['run_start_ts'] ?? null;
        $startKnown = (is_int($start) || is_float($start)) && $start > 0 && $start <= $ts;
        $nightSamples[$ts] = $grid === false || ($grid === true && $startKnown);
        if ($grid === true && $startKnown && $start >= $nightStart) $runs[(string)$start] = true;
    }

    // Die Verlaufsabtastung schreibt etwa einmal pro Minute. Lücken dürfen nur
    // positive Belege übrig lassen, niemals eine vermeintlich vollständige Null.
    $covered = static function(array $samples, int $start, int $end): bool {
        if (!$samples) return false;
        ksort($samples, SORT_NUMERIC);
        $previous = $start;
        foreach ($samples as $ts => $valid) {
            if (!$valid || $ts - $previous > 90) return false;
            $previous = $ts;
        }
        return $end - $previous <= 90;
    };
    $curveKnown = $curveBelow || $covered($curveSamples, $dayStart, $nightStart);
    $nightKnown = $now >= $nightEnd && $covered($nightSamples, $nightStart, $nightEnd);
    $result['curve_below'] = $curveKnown ? $curveBelow : null;
    $result['complete'] = ($curveKnown && !$curveBelow) || ($nightKnown && ($curveKnown || !$runs));
    if ($curveBelow && $runs) {
        $result['count'] = count($runs);
    } elseif ($result['complete']) {
        $result['count'] = 0;
    }
    $result['reason'] = $result['complete'] ? null
        : ($now < $nightEnd ? 'night_in_progress' : (!$curveKnown ? 'prior_day_incomplete' : 'night_data_incomplete'));
    return $result;
}

/**
 * Hinweistext zum Hausverbrauch für Kachel, Tagesbericht und Langzeit (eine Quelle).
 * Ohne unbekannte Wallboxmessung „Hausverbrauch“, sonst „Haus inkl. Wallbox (unbekannt …)“,
 * mit Minutenangabe nur, wenn die Minuten des Tages bekannt sind. Nur Text, keine Zahl.
 */
function e3dcHouseConsumptionLabel($unknownWallbox, $unknownMinutes = null) {
    if (!$unknownWallbox) return 'Hausverbrauch';
    return 'Haus inkl. Wallbox (unbekannt'
        . ($unknownMinutes !== null ? ', ' . (int)$unknownMinutes . ' Min. ohne Messwert' : '') . ')';
}

function calculateDailyEnergyStats($historyLines, $options = []) {
    $displayLines = [];
    $hasMeasureOnly = false;
    foreach ($historyLines as $line) {
        $row = @json_decode($line, true);
        $display = is_array($row) ? e3dcWallboxMeasureHistoryDisplay($row) : $row;
        if ($display !== $row) $hasMeasureOnly = true;
        $displayLines[] = $display !== $row ? json_encode($display) : $line;
    }
    if ($hasMeasureOnly) {
        // Zusätzliche Felder entfernen: identische Eingabe für die unveränderte Lernberechnung.
        $learningLines = [];
        foreach ($historyLines as $line) {
            $row = @json_decode($line, true);
            if (is_array($row)) {
                foreach (['wb', 'wb2'] as $prefix) unset($row[$prefix . '_measure_only'], $row[$prefix . '_measure_only_w'],
                    $row[$prefix . '_measure_only_configured'], $row[$prefix . '_measure_only_reason']);
                $line = json_encode($row);
            }
            $learningLines[] = $line;
        }
        $result = calculateDailyEnergyStats($learningLines, $options);
        $result['measure_only_display'] = calculateDailyEnergyStats($displayLines, $options);
        return $result;
    }
    $lastTs = null;
    $lastRow = null;
    $activeDate = null;
    $unknownWallbox = false;
    $unknownWallboxMinutes = 0;
    $externalWallboxes = [];
    $unknownWallboxReasons = [];

    // Wir lesen das Datum aus dem aktuellsten Eintrag (ganz unten),
    // damit bei der 48h-Historie der heutige Tag gewertet wird.
    for ($i = count($historyLines) - 1; $i >= 0; $i--) {
        $d = @json_decode($historyLines[$i], true);
        if ($d && isset($d['ts'])) {
            $activeDate = substr($d['ts'], 0, 10);
            break;
        }
    }
    if (!$activeDate) $activeDate = date('Y-m-d');

    $balance = e3dcDailyBalanceInputs($historyLines, $activeDate, $options);
    $markedDay = $balance['marked'];
    $splitComplete = true;
    $priceComplete = true;
    $markedGridCost = 0.0;
    $markedGridIntegral = 0.0;
    $pvSourceComplete = true;

    $stats = [
        'pv_home_kwh' => 0, 'pv_bat_kwh' => 0, 'pv_wb_kwh' => 0, 'pv_wb2_kwh' => 0, 'pv_wp_kwh' => 0, 'pv_climate_kwh' => 0, 'pv_grid_kwh' => 0,
        'pv_e3dc_kwh' => 0, 'pv_external_kwh' => 0, 'pv_source_rest_kwh' => 0,
        'grid_home_kwh' => 0, 'grid_bat_kwh' => 0, 'grid_wb_kwh' => 0, 'grid_wb2_kwh' => 0, 'grid_wp_kwh' => 0, 'grid_climate_kwh' => 0,
        'bat_home_kwh' => 0, 'bat_wb_kwh' => 0, 'bat_wb2_kwh' => 0, 'bat_wp_kwh' => 0, 'bat_climate_kwh' => 0, 'bat_grid_kwh' => 0,
        'total_consumption' => 0, 'total_pv' => 0, 'total_pv_dc' => 0, 'total_grid_in' => 0, 'total_grid_out' => 0,
        'total_bat_out' => 0, 'total_bat_in' => 0,
        'cost_total' => 0, 'cost_grid_in' => 0, 'cost_grid_out' => 0,
        'cost_home' => 0, 'cost_bat' => 0, 'cost_wb' => 0, 'cost_wb2' => 0, 'cost_wp' => 0, 'cost_climate' => 0,
        'save_total' => 0, 'save_home' => 0, 'save_wb' => 0, 'save_wb2' => 0, 'save_wp' => 0, 'save_climate' => 0,
        'sum_price' => 0, 'count_price' => 0
    ];
    foreach (['external', 'e3dc'] as $pvSource) {
        foreach (['home', 'bat', 'wb', 'wb2', 'wp', 'climate', 'grid'] as $destination) {
            $stats["pv_{$pvSource}_{$destination}_kwh"] = 0.0;
        }
    }

    foreach ($markedDay ? e3dcBridgeShortHistoryGaps($historyLines, $activeDate) : $historyLines as $ln) {
        $d = json_decode($ln, true);
        if (!$d || !isset($d['ts']) || strpos($d['ts'], $activeDate) !== 0) continue;

        foreach (['wb' => 'wb_native_type', 'wb2' => 'wb2_native_type'] as $box => $typeKey) {
            $kind = str_replace(['-', ' '], '_', strtolower(trim((string)($d[$typeKey] ?? ''))));
            if ($kind !== '' && !in_array($kind, ['native', 'e3dc', 'e3dc_easy', 'e3dc_easy_connect', 'e3dc_legacy', 'e3dc_efy', 'e3dc_auto', 'e3dc_multi', 'e3dc_multi_connect', 'e3dc_multi_connect_ii'], true)) {
                $externalWallboxes[$box] = true;
            }
        }
        if (!empty($d['house_includes_unknown_wallbox'])) {
            $unknownWallboxMinutes++;
            $unknownWallbox = true;
            foreach (($d['house_unknown_wallbox_reasons'] ?? []) as $reason) {
                if (is_string($reason)) $unknownWallboxReasons[$reason] = true;
            }
        }
        // Eine Lücke (null) bei PV, Netz oder Akku ist keine Probe: Die Zeile zählt für die
        // Verteilung wie eine fehlende Zeile; ältere Zeilen ohne diese Schlüssel bleiben lesbar.
        if (!$markedDay && e3dcHistoryRowHasPowerGap($d)) continue;
        $ts = strtotime($d['ts']);
        if ($lastTs !== null) {
            $dt = $ts - $lastTs; // in Sekunden
            $markedInterval = e3dcMarkedWallboxHistory($d) || e3dcMarkedWallboxHistory($lastRow);
            $limit = e3dcHistoryIntervalLimit($d, $lastRow);
            if ($markedDay) {
                $gridNow = e3dcHistoryNumber($d, 'grid', null);
                $gridPrev = e3dcHistoryNumber($lastRow, 'grid', null);
                $priceNow = e3dcHistoryNumber($d, 'price_ct', null);
                $pricePrev = e3dcHistoryNumber($lastRow, 'price_ct', null);
                if ($dt > 0 && $dt < $limit && $gridNow !== null && $gridPrev !== null && $priceNow !== null && $pricePrev !== null) {
                    $gridEnergy = (max(0.0, $gridNow) + max(0.0, $gridPrev)) / 2.0 * $dt / 3600000.0;
                    $markedGridIntegral += $gridEnergy;
                    $markedGridCost += $gridEnergy * ($priceNow + $pricePrev) / 2.0 / 100.0;
                } else $priceComplete = false;
                $known = $dt > 0 && $dt < $limit && e3dcHistoryRowSplitKnown($d) && e3dcHistoryRowSplitKnown($lastRow);
                if (!$known) {
                    // PV-Quellen sind von der Aufteilung der Verbraucher unabhängig.
                    $pvNow = e3dcHistoryNumber($d, 'pv_total_w', e3dcHistoryNumber($d, 'pv', null));
                    $pvPrev = e3dcHistoryNumber($lastRow, 'pv_total_w', e3dcHistoryNumber($lastRow, 'pv', null));
                    $extNow = e3dcHistoryNumber($d, 'pv_external_w', null);
                    $extPrev = e3dcHistoryNumber($lastRow, 'pv_external_w', null);
                    if ($dt > 0 && $dt < $limit && $pvNow !== null && $pvPrev !== null && $extNow !== null && $extPrev !== null) {
                        $pvEnergy = max(0.0, ($pvNow + $pvPrev) / 2.0) * $dt / 3600000.0;
                        $extEnergy = min($pvEnergy, max(0.0, ($extNow + $extPrev) / 2.0) * $dt / 3600000.0);
                        $stats['pv_external_kwh'] += $extEnergy;
                        $stats['pv_e3dc_kwh'] += $pvEnergy - $extEnergy;
                    } else $pvSourceComplete = false;
                    $splitComplete = false;
                    $lastTs = $ts; $lastRow = $d;
                    continue;
                }
            }
            if ($dt > 0 && $dt < $limit) {
                $dtHours = $dt / 3600;

                $pNow = $d['price_ct'] ?? null;
                $pPrev = $lastRow['price_ct'] ?? null;
                if (is_numeric($pNow) && is_numeric($pPrev)) {
                    $price_ct = ((float)$pNow + (float)$pPrev) / 2;
                } elseif (is_numeric($pNow)) {
                    $price_ct = (float)$pNow;
                } elseif (is_numeric($pPrev)) {
                    $price_ct = (float)$pPrev;
                } else {
                    $price_ct = 0.0;
                }
                if (is_numeric($pNow) || is_numeric($pPrev)) {
                    $stats['sum_price'] += $price_ct;
                    $stats['count_price']++;
                }

                // Mittelwerte für das Intervall
                $pv = max(0, (e3dcHistoryNumber($d, 'pv_total_w', e3dcHistoryNumber($d, 'pv', 0.0)) + e3dcHistoryNumber($lastRow, 'pv_total_w', e3dcHistoryNumber($lastRow, 'pv', 0.0))) / 2);
                $pvExternalNow = isset($d['pv_external_w']) && is_numeric($d['pv_external_w']) ? (float)$d['pv_external_w'] : null;
                $pvExternalPrev = isset($lastRow['pv_external_w']) && is_numeric($lastRow['pv_external_w']) ? (float)$lastRow['pv_external_w'] : null;
                if ($pvExternalNow !== null || $pvExternalPrev !== null) {
                    $pvExternal = max(0, (($pvExternalNow ?? $pvExternalPrev ?? 0) + ($pvExternalPrev ?? $pvExternalNow ?? 0)) / 2);
                    $pvExternal = min($pv, $pvExternal);
                } else {
                    $pvExternal = 0.0;
                }
                $pvE3dc = max(0, $pv - $pvExternal);
                $dcNow = max(0, (float)($d['dc0_w'] ?? 0) + (float)($d['dc1_w'] ?? 0));
                $dcPrev = max(0, (float)($lastRow['dc0_w'] ?? 0) + (float)($lastRow['dc1_w'] ?? 0));
                $pvDc = max(0, ($dcNow + $dcPrev) / 2);
                $grid = (e3dcHistoryNumber($d, 'grid', 0.0) + e3dcHistoryNumber($lastRow, 'grid', 0.0)) / 2;
                $bat = (e3dcHistoryNumber($d, 'bat', 0.0) + e3dcHistoryNumber($lastRow, 'bat', 0.0)) / 2;
                $home = max(0, (e3dcCleanHistoryHomePower($d) + e3dcCleanHistoryHomePower($lastRow)) / 2);
                $wb = max(0, (e3dcHistoryNumber($d, 'wb', 0.0) + e3dcHistoryNumber($lastRow, 'wb', 0.0)) / 2);
                $wb2 = max(0, (e3dcHistoryNumber($d, 'wb2', 0.0) + e3dcHistoryNumber($lastRow, 'wb2', 0.0)) / 2);
                $wp = max(0, (e3dcHistoryNumber($d, 'wp', 0.0) + e3dcHistoryNumber($lastRow, 'wp', 0.0)) / 2);
                $climate = max(0, (e3dcHistoryNumber($d, 'climate', 0.0) + e3dcHistoryNumber($lastRow, 'climate', 0.0)) / 2);

                // Gesamtbilanz enthält beide Wallbox-Messpunkte und alle Lasten.
                if (!$markedInterval) $home = max(0.0, $pv + $grid - $bat - $wb - $wb2 - $wp - $climate);

                $grid_in = max(0, $grid); $grid_out = max(0, -$grid);
                $bat_in = max(0, $bat);
                $bat_out = max(0, -$bat);
                $loads = $home + $wb + $wb2 + $wp + $climate;

                $stats['total_consumption'] += ($loads * $dtHours) / 1000;
                $stats['total_pv'] += ($pv * $dtHours) / 1000;
                $stats['pv_e3dc_kwh'] += ($pvE3dc * $dtHours) / 1000;
                $stats['pv_external_kwh'] += ($pvExternal * $dtHours) / 1000;
                $stats['total_pv_dc'] += ($pvDc * $dtHours) / 1000;
                $stats['total_grid_in'] += ($grid_in * $dtHours) / 1000;
                $stats['total_grid_out'] += ($grid_out * $dtHours) / 1000;
                $stats['total_bat_out'] += ($bat_out * $dtHours) / 1000;
                $stats['total_bat_in'] += ($bat_in * $dtHours) / 1000;

                // Verteilung Sonnenenergie (PV)
                $pv_to_loads = min($pv, $loads);
                $pv_excess = max(0, $pv - $pv_to_loads);
                $pv_to_bat = min($pv_excess, $bat_in);
                $pv_to_grid = max(0, $pv - $pv_to_loads - $pv_to_bat);

                $externalShare = $pv > 0.001 ? min(1.0, $pvExternal / $pv) : 0.0;
                $externalChargeLocked = !empty($d['pv_external_charge_locked'])
                    || !empty($lastRow['pv_external_charge_locked']);
                if ($externalChargeLocked) {
                    $externalToBat = 0.0;
                    $nonBatteryPv = $pv_to_loads + $pv_to_grid;
                    $externalToLoads = $nonBatteryPv > 0.001
                        ? min($pv_to_loads, $pvExternal * ($pv_to_loads / $nonBatteryPv))
                        : 0.0;
                    $externalToGrid = min($pv_to_grid, max(0.0, $pvExternal - $externalToLoads));
                    $externalRemainder = max(0.0, $pvExternal - $externalToLoads - $externalToGrid);
                    if ($externalRemainder > 0.001) {
                        $loadRoom = max(0.0, $pv_to_loads - $externalToLoads);
                        $addToLoads = min($loadRoom, $externalRemainder);
                        $externalToLoads += $addToLoads;
                        $externalRemainder -= $addToLoads;
                    }
                    if ($externalRemainder > 0.001) {
                        $gridRoom = max(0.0, $pv_to_grid - $externalToGrid);
                        $externalToGrid += min($gridRoom, $externalRemainder);
                    }
                } else {
                    $externalToLoads = $pv_to_loads * $externalShare;
                    $externalToBat = $pv_to_bat * $externalShare;
                    $externalToGrid = $pv_to_grid * $externalShare;
                }
                $e3dcToLoads = max(0.0, $pv_to_loads - $externalToLoads);
                $e3dcToBat = max(0.0, $pv_to_bat - $externalToBat);
                $e3dcToGrid = max(0.0, $pv_to_grid - $externalToGrid);

                $stats['pv_bat_kwh'] += ($pv_to_bat * $dtHours) / 1000;
                $stats['pv_grid_kwh'] += ($pv_to_grid * $dtHours) / 1000;
                $stats['pv_external_bat_kwh'] += ($externalToBat * $dtHours) / 1000;
                $stats['pv_external_grid_kwh'] += ($externalToGrid * $dtHours) / 1000;
                $stats['pv_e3dc_bat_kwh'] += ($e3dcToBat * $dtHours) / 1000;
                $stats['pv_e3dc_grid_kwh'] += ($e3dcToGrid * $dtHours) / 1000;
                $remainingLoadsAfterPv = max(0, $loads - $pv_to_loads);
                $bat_to_loads = min($bat_out, $remainingLoadsAfterPv);
                $bat_excess = max(0, $bat_out - $bat_to_loads);
                $bat_to_grid = min($bat_excess, $grid_out);

                $stats['bat_grid_kwh'] += ($bat_to_grid * $dtHours) / 1000;
                $stats['cost_grid_out'] += (($pv_to_grid + $bat_to_grid) * $dtHours / 1000) * $price_ct;

                if ($loads > 0) {
                    $stats['pv_home_kwh'] += ($pv_to_loads * ($home / $loads) * $dtHours) / 1000;
                    $stats['pv_wb_kwh'] += ($pv_to_loads * ($wb / $loads) * $dtHours) / 1000;
                    $stats['pv_wb2_kwh'] += ($pv_to_loads * ($wb2 / $loads) * $dtHours) / 1000;
                    $stats['pv_wp_kwh'] += ($pv_to_loads * ($wp / $loads) * $dtHours) / 1000;
                    $stats['pv_climate_kwh'] += ($pv_to_loads * ($climate / $loads) * $dtHours) / 1000;
                    foreach ([
                        'home' => $home,
                        'wb' => $wb,
                        'wb2' => $wb2,
                        'wp' => $wp,
                        'climate' => $climate,
                    ] as $destination => $loadW) {
                        $loadShare = $loadW / $loads;
                        $stats["pv_external_{$destination}_kwh"] += ($externalToLoads * $loadShare * $dtHours) / 1000;
                        $stats["pv_e3dc_{$destination}_kwh"] += ($e3dcToLoads * $loadShare * $dtHours) / 1000;
                    }
                }

                // Verteilung Netzbezug
                $grid_to_bat = max(0, $bat_in - $pv_excess);
                $grid_to_loads = max(0, $grid_in - $grid_to_bat);
                if ($markedInterval) $grid_to_loads = min($grid_to_loads, max(0.0, $remainingLoadsAfterPv - $bat_to_loads));

                $stats['grid_bat_kwh'] += ($grid_to_bat * $dtHours) / 1000;
                $stats['cost_total'] += ($grid_in * $dtHours / 1000) * $price_ct;
                $stats['cost_bat'] += ($grid_to_bat * $dtHours / 1000) * $price_ct;

                if ($loads > 0) {
                    $stats['grid_home_kwh'] += ($grid_to_loads * ($home / $loads) * $dtHours) / 1000;
                    $stats['grid_wb_kwh'] += ($grid_to_loads * ($wb / $loads) * $dtHours) / 1000;
                    $stats['grid_wb2_kwh'] += ($grid_to_loads * ($wb2 / $loads) * $dtHours) / 1000;
                    $stats['grid_wp_kwh'] += ($grid_to_loads * ($wp / $loads) * $dtHours) / 1000;
                    $stats['grid_climate_kwh'] += ($grid_to_loads * ($climate / $loads) * $dtHours) / 1000;

                    $stats['cost_home'] += ($grid_to_loads * ($home / $loads) * $dtHours / 1000) * $price_ct;
                    $stats['cost_wb'] += ($grid_to_loads * ($wb / $loads) * $dtHours / 1000) * $price_ct;
                    $stats['cost_wb2'] += ($grid_to_loads * ($wb2 / $loads) * $dtHours / 1000) * $price_ct;
                    $stats['cost_wp'] += ($grid_to_loads * ($wp / $loads) * $dtHours / 1000) * $price_ct;
                    $stats['cost_climate'] += ($grid_to_loads * ($climate / $loads) * $dtHours / 1000) * $price_ct;
                }

                // Ersparnis-Berechnung (Was wurde durch PV/Bat gespart?)
                if ($loads > 0) {
                    $pv_share = $pv_to_loads;
                    $bat_share = $bat_to_loads;
                    $self_share = $pv_share + $bat_share;

                    $stats['save_home'] += ($self_share * ($home / $loads) * $dtHours / 1000) * $price_ct;
                    $stats['save_wb'] += ($self_share * ($wb / $loads) * $dtHours / 1000) * $price_ct;
                    $stats['save_wb2'] += ($self_share * ($wb2 / $loads) * $dtHours / 1000) * $price_ct;
                    $stats['save_wp'] += ($self_share * ($wp / $loads) * $dtHours / 1000) * $price_ct;
                    $stats['save_climate'] += ($self_share * ($climate / $loads) * $dtHours / 1000) * $price_ct;
                    $stats['save_total'] += ($self_share * $dtHours / 1000) * $price_ct;
                }

                // Verteilung Batterie-Entladung
                if ($bat_to_loads > 0 && $loads > 0) {
                    $stats['bat_home_kwh'] += ($bat_to_loads * ($home / $loads) * $dtHours) / 1000;
                    $stats['bat_wb_kwh'] += ($bat_to_loads * ($wb / $loads) * $dtHours) / 1000;
                    $stats['bat_wb2_kwh'] += ($bat_to_loads * ($wb2 / $loads) * $dtHours) / 1000;
                    $stats['bat_wp_kwh'] += ($bat_to_loads * ($wp / $loads) * $dtHours) / 1000;
                    $stats['bat_climate_kwh'] += ($bat_to_loads * ($climate / $loads) * $dtHours) / 1000;
                }
            }
        }
        $lastTs = $ts; $lastRow = $d;
    }

    // --- SICHERHEITS-KORREKTUR FÜR HANGOVER-GLITCHES ---
    // Die e_* Werte sind echte Systemzähler für den jeweiligen Tag und summieren auf.
    // Anstatt Differenzen zu summieren (was bei Glitches zu extremen "Ratchet"-Fehlern führt),
    // übernehmen wir einfach den allerletzten gültigen Wert des Tages.
    $finalExact = ['e_pv' => 0, 'e_grid_in' => 0, 'e_grid_out' => 0, 'e_bat_out' => 0, 'e_bat_in' => 0, 'e_home' => 0, 'e_wb' => 0, 'e_wb2' => 0, 'e_wp' => 0, 'e_climate' => 0];
    $finalExactSource = array_fill_keys(array_keys($finalExact), '');
    $exactBaselines = e3dcDailyExactBaselines($historyLines, $activeDate, array_keys($finalExact), $options);

    foreach ($historyLines as $ln) {
        $d = json_decode($ln, true);
        if (!$d || !isset($d['ts']) || strpos($d['ts'], $activeDate) !== 0) continue;

        foreach (array_keys($finalExact) as $k) {
            if (isset($d[$k]) && is_numeric($d[$k])) {
                $val = (float)$d[$k];

                // Schutz gegen massive RSCP-Glitches (z.B. 0xFFFFFFFF Fehler = 4294967 kWh).
                // 0.0 ist nach Mitternacht ein gültiger Reset und darf alte
                // Hangover-Werte von gestern aktiv überschreiben.
                if ($val >= 0 && $val < 2000) {
                    $baseline = (float)($exactBaselines[$k] ?? 0.0);
                    if ($baseline > 0.0) {
                        $val = max(0.0, $val - $baseline);
                    }
                    // Wir überschreiben den gemerkten Wert, WENN:
                    // 1. Er noch 0 ist (Start)
                    // 2. Er wächst (normaler Tagesverlauf)
                    // 3. Er massiv (> 5 kWh) fällt => Löst das Problem des "Hangover-Glitches":
                    //    Wenn E3DC kurz nach 0 Uhr noch den Wert von gestern funkt (z.B. 52 kWh)
                    //    und im folgenden Tick auf reale 0.001 kWh fällt.
                    if ($finalExact[$k] == 0 || $val > $finalExact[$k] || ($finalExact[$k] - $val > 5.0)) {
                        $finalExact[$k] = $val;
                        $finalExactSource[$k] = e3dcWallboxExactSourceFromHistoryRow($d, $k);
                    }
                }
            }
        }
    }

    // --- EXAKTE ZÄHLER (C++) ANWENDEN & VERTEILUNGEN SKALIEREN ---
    if (!$markedDay) {
    $integratedExternalPv = $stats['pv_external_kwh'];
    $integratedE3dcPv = $stats['pv_e3dc_kwh'];
    $integratedPvTotal = (float)($stats['total_pv'] ?? 0.0);
    $integratedDcPvTotal = (float)($stats['total_pv_dc'] ?? 0.0);
    if ($finalExact['e_pv'] > 0.001) {
        $stats['pv_exact_counter_present'] = true;
        if ($balance['values']['pv'] !== null && e3dcKeepIntegratedPvTotalForExternalAc($integratedPvTotal, $integratedDcPvTotal, $finalExact['e_pv'])) {
            $balance['values']['pv'] = $balance['integral_complete']['pv'] ? $integratedPvTotal : null;
            $balance['sources']['pv'] = $balance['integral_complete']['pv'] ? 'integrated_total_with_external_ac' : 'external_pv_integral_incomplete';
            $stats['pv_total_source'] = 'integrated_total_with_external_ac';
            $stats['pv_total_integrated_kwh'] = round($integratedPvTotal, 3);
            $stats['pv_e3dc_exact_kwh'] = round($finalExact['e_pv'], 3);
            $stats['pv_dc_integrated_kwh'] = round($integratedDcPvTotal, 3);
            $stats['pv_external_integrated_kwh'] = round(max(0.0, $integratedPvTotal - max($integratedDcPvTotal, $finalExact['e_pv'])), 3);
            $inferredExternalPv = max(0.0, $integratedPvTotal - max($integratedDcPvTotal, $finalExact['e_pv']));
            if ($inferredExternalPv > (float)($stats['pv_external_kwh'] ?? 0.0) + max(0.5, $integratedPvTotal * 0.05)) {
                $stats['pv_external_kwh'] = $inferredExternalPv;
                $stats['pv_e3dc_kwh'] = max(0.0, $integratedPvTotal - $inferredExternalPv);
            }
        } else {
            $stats['pv_total_source'] = 'exact_e3dc_counter';
            $stats['pv_total_integrated_kwh'] = round($integratedPvTotal, 3);
            $stats['pv_e3dc_exact_kwh'] = round($finalExact['e_pv'], 3);
            $stats['total_pv'] = e3dcApplyExactEnergySplit($stats, $finalExact['e_pv'], $stats['total_pv'], ['pv_home_kwh', 'pv_bat_kwh', 'pv_wb_kwh', 'pv_wb2_kwh', 'pv_wp_kwh', 'pv_climate_kwh'], 'pv_home_kwh');
        }
    } else {
        $stats['pv_total_source'] = 'power_integral';
    }
    $stats['total_grid_in'] = e3dcApplyExactEnergySplit($stats, $finalExact['e_grid_in'], $stats['total_grid_in'], ['grid_home_kwh', 'grid_bat_kwh', 'grid_wb_kwh', 'grid_wb2_kwh', 'grid_wp_kwh', 'grid_climate_kwh', 'cost_total', 'cost_home', 'cost_bat', 'cost_wb', 'cost_wb2', 'cost_wp', 'cost_climate'], 'grid_home_kwh');
    $stats['total_grid_out'] = e3dcApplyExactEnergySplit($stats, $finalExact['e_grid_out'], $stats['total_grid_out'], ['cost_grid_out'], null);
    $stats['total_bat_out'] = e3dcApplyExactEnergySplit($stats, $finalExact['e_bat_out'], $stats['total_bat_out'], ['bat_home_kwh', 'bat_wb_kwh', 'bat_wb2_kwh', 'bat_wp_kwh', 'bat_climate_kwh', 'bat_grid_kwh'], 'bat_home_kwh');
    $stats['total_bat_in'] = e3dcApplyExactEnergySplit($stats, $finalExact['e_bat_in'], $stats['total_bat_in'], [], null);
    e3dcNormalizeGridExportSources($stats);
    e3dcApplyExportBackedPvTotalFallback($stats);
    $pvSourceSum = max(0.0, (float)($stats['pv_e3dc_kwh'] ?? 0.0)) + max(0.0, (float)($stats['pv_external_kwh'] ?? 0.0));
    if ($pvSourceSum <= 0.001 && $stats['total_pv'] > 0.001) {
        $stats['pv_e3dc_kwh'] = $stats['total_pv'];
        $stats['pv_external_kwh'] = 0.0;
        $stats['pv_source_rest_kwh'] = 0.0;
    } elseif ($pvSourceSum > $stats['total_pv'] + 0.001) {
        $factor = $stats['total_pv'] / max(0.001, $pvSourceSum);
        $stats['pv_e3dc_kwh'] *= $factor;
        $stats['pv_external_kwh'] *= $factor;
        $stats['pv_source_rest_kwh'] = 0.0;
    } else {
        $stats['pv_source_rest_kwh'] = max(0.0, $stats['total_pv'] - $pvSourceSum);
    }
    $wallboxExactSanity = [];

    // Exact Values für Wallbox und WP anwenden, falls vorhanden (native Zähler aus C++)
    if ($finalExact['e_wb'] > 0) {
        $wbSum = $stats['pv_wb_kwh'] + $stats['grid_wb_kwh'] + $stats['bat_wb_kwh'];
        $sanity = null;
        $finalExact['e_wb'] = e3dcSanitizeWallboxExactCounter($finalExact['e_wb'], $wbSum, $finalExactSource['e_wb'] ?? '', $sanity);
        if (is_array($sanity)) $wallboxExactSanity['wb'] = $sanity;
        if ($finalExact['e_wb'] > 0) {
            e3dcApplyExactEnergySplit($stats, $finalExact['e_wb'], $wbSum, ['pv_wb_kwh', 'grid_wb_kwh', 'bat_wb_kwh', 'cost_wb', 'save_wb'], 'pv_wb_kwh');
        }
    }
    if ($finalExact['e_wb2'] > 0) {
        $wb2Sum = $stats['pv_wb2_kwh'] + $stats['grid_wb2_kwh'] + $stats['bat_wb2_kwh'];
        $sanity = null;
        $finalExact['e_wb2'] = e3dcSanitizeWallboxExactCounter($finalExact['e_wb2'], $wb2Sum, $finalExactSource['e_wb2'] ?? '', $sanity);
        if (is_array($sanity)) $wallboxExactSanity['wb2'] = $sanity;
        if ($finalExact['e_wb2'] > 0) {
            e3dcApplyExactEnergySplit($stats, $finalExact['e_wb2'], $wb2Sum, ['pv_wb2_kwh', 'grid_wb2_kwh', 'bat_wb2_kwh', 'cost_wb2', 'save_wb2'], 'pv_wb2_kwh');
        }
    }
    if ($finalExact['e_wp'] > 0) {
        $wpSum = $stats['pv_wp_kwh'] + $stats['grid_wp_kwh'] + $stats['bat_wp_kwh'];
        e3dcApplyExactEnergySplit($stats, $finalExact['e_wp'], $wpSum, ['pv_wp_kwh', 'grid_wp_kwh', 'bat_wp_kwh', 'cost_wp', 'save_wp'], null);
    }
    if ($finalExact['e_climate'] > 0) {
        $climateSum = $stats['pv_climate_kwh'] + $stats['grid_climate_kwh'] + $stats['bat_climate_kwh'];
        e3dcApplyExactEnergySplit($stats, $finalExact['e_climate'], $climateSum, ['pv_climate_kwh', 'grid_climate_kwh', 'bat_climate_kwh', 'cost_climate', 'save_climate'], null);
    }
    // Bestätigte Quellen statt anlagenabhängiger Bereinigung von e_home.
    foreach (['pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out'] as $key) {
        if ($balance['values'][$key] !== null) $stats['total_' . $key] = $balance['values'][$key];
    }
    $stats['pv_total_source'] = $balance['sources']['pv'];
    if ($balance['sources']['pv'] === 'integrated_total_with_external_ac' && $integratedExternalPv > 0.0) {
        $stats['pv_external_kwh'] = $integratedExternalPv;
        $stats['pv_e3dc_kwh'] = $integratedE3dcPv;
    }
    $homeReason = 'energy_balance';
    $cleanExactHome = e3dcDailyHomeFromBalance($balance['values'], $homeReason);
    foreach (['wb', 'wb2', 'wp', 'climate'] as $key) {
        e3dcApplyDailyConsumerEnergy($stats, $key, $balance['values'][$key]);
    }
    e3dcApplyDailyConsumerEnergy($stats, 'home', $cleanExactHome);
    $stats['total_home'] = $cleanExactHome;

    // Exakte Verbraucherzähler können einzelne Zeilen nachträglich skalieren.
    // Danach muss jede Quellenkarte wieder auf ihre echte Quellenenergie passen:
    // "Netzbezug 1.46 kWh" darf nicht 2.69 kWh in Batterie plus weitere Lasten zeigen.
    e3dcNormalizeEnergySourceBucket(
        $stats,
        'total_pv',
        ['pv_home_kwh', 'pv_bat_kwh', 'pv_wb_kwh', 'pv_wb2_kwh', 'pv_wp_kwh', 'pv_climate_kwh', 'pv_grid_kwh'],
        'pv_home_kwh'
    );
    e3dcNormalizeEnergySourceBucket(
        $stats,
        'total_grid_in',
        ['grid_home_kwh', 'grid_bat_kwh', 'grid_wb_kwh', 'grid_wb2_kwh', 'grid_wp_kwh', 'grid_climate_kwh'],
        'grid_home_kwh',
        [
            'grid_home_kwh' => 'cost_home',
            'grid_bat_kwh' => 'cost_bat',
            'grid_wb_kwh' => 'cost_wb',
            'grid_wb2_kwh' => 'cost_wb2',
            'grid_wp_kwh' => 'cost_wp',
            'grid_climate_kwh' => 'cost_climate',
        ],
        'cost_total'
    );
    e3dcNormalizeEnergySourceBucket(
        $stats,
        'total_bat_out',
        ['bat_home_kwh', 'bat_wb_kwh', 'bat_wb2_kwh', 'bat_wp_kwh', 'bat_climate_kwh', 'bat_grid_kwh'],
        'bat_home_kwh'
    );

    e3dcNormalizeEnergySourceBucket(
        $stats,
        'total_bat_out',
        ['bat_home_kwh', 'bat_wb_kwh', 'bat_wb2_kwh', 'bat_wp_kwh', 'bat_climate_kwh', 'bat_grid_kwh'],
        ((float)($stats['bat_grid_kwh'] ?? 0.0) > 0.05) ? 'bat_grid_kwh' : 'bat_home_kwh'
    );
    e3dcNormalizeGridExportSources($stats);

    // Quellenkorrekturen dürfen die gemessenen Verbrauchermengen nicht ändern.
    foreach (['wb', 'wb2', 'wp', 'climate'] as $key) {
        e3dcApplyDailyConsumerEnergy($stats, $key, $balance['values'][$key]);
    }
    e3dcApplyDailyConsumerEnergy($stats, 'home', $cleanExactHome);
    e3dcReconcileDailyEnergyFlows($stats, $cleanExactHome);

    // AC-seitig ist die Herkunft einzelner Elektronen nicht messbar. Die
    // Quellenziele bleiben deshalb eine bilanzielle Intervallzuordnung und
    // werden hier auf die finalen Tageszaehler und Zielbuckets begrenzt.
    e3dcFinalizePvSourceDestinations($stats);

    $stats['total_consumption'] = ($stats['pv_home_kwh'] + $stats['grid_home_kwh'] + $stats['bat_home_kwh']) + ($stats['pv_wb_kwh'] + $stats['grid_wb_kwh'] + $stats['bat_wb_kwh']) + ($stats['pv_wb2_kwh'] + $stats['grid_wb2_kwh'] + $stats['bat_wb2_kwh']) + ($stats['pv_wp_kwh'] + $stats['grid_wp_kwh'] + $stats['bat_wp_kwh']) + ($stats['pv_climate_kwh'] + $stats['grid_climate_kwh'] + $stats['bat_climate_kwh']);

    } else {
        $wallboxExactSanity = [];
        $cleanExactHome = $balance['home_integral'];
        $homeReason = $cleanExactHome === null ? 'home_measurement_incomplete' : 'power_integral';
        if ($cleanExactHome === null && $balance['unknown_seconds'] > 0) {
            // Lücke über 5 Minuten: Haus aus den E3DC-Tageszählern; was ein Verbraucher in
            // der Lücke bezog, steckt im Hausverbrauch (Haus inkl. Verbraucher, einmal gezählt).
            $cleanExactHome = e3dcDailyHomeFromBalance($balance['values'], $homeReason);
            if ($cleanExactHome !== null) $homeReason = 'energy_balance_gap';
        }
        foreach (['pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out'] as $key) {
            $stats['total_' . $key] = $balance['values'][$key] ?? 0.0;
        }
        $stats['pv_total_source'] = $balance['sources']['pv'];
        $stats['pv_source_rest_kwh'] = max(0.0, $stats['total_pv'] - $stats['pv_e3dc_kwh'] - $stats['pv_external_kwh']);
        // Die Quellenaufteilung beschreibt die belegten Zeitintervalle. Ein
        // unabhängiger Zähler hat eine andere Auflösung und bleibt eine eigene
        // Tagesenergiemenge; er skaliert oder entwertet die Intervalle nicht.
        foreach (['wb', 'wb2', 'wp', 'climate', 'pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out'] as $key) {
            if ($balance['values'][$key] === null || !$balance['integral_complete'][$key]) $splitComplete = false;
        }
        $stats['total_consumption'] = ($cleanExactHome ?? 0.0);
        foreach (['wb', 'wb2', 'wp', 'climate'] as $key) $stats['total_consumption'] += $balance['values'][$key] ?? 0.0;
        e3dcFinalizePvSourceDestinations($stats);
    }

    // Autarkie & Eigenverbrauch
    $totalPv = max(0.001, $stats['total_pv']);
    $totalGridIn = $stats['total_grid_in'];
    $totalGridOut = $stats['total_grid_out'];
    $totalCons = max(0.001, $stats['total_consumption']);
    $totalBatOut = max(0.001, $stats['total_bat_out']);

    $res = [
        'pv_today_kwh' => round($stats['total_pv'], 2),
        'autarky_day' => round(max(0, min(100, (($totalCons - $totalGridIn) / $totalCons) * 100)), 1),
        'selfcon_day' => round(max(0, min(100, (($totalPv - $totalGridOut) / $totalPv) * 100)), 1),
        'stats' => []
    ];
    $pvSourceInfo = [];
    foreach ([
        'pv_total_source',
        'pv_total_integrated_kwh',
        'pv_e3dc_exact_kwh',
        'pv_dc_integrated_kwh',
        'pv_external_integrated_kwh',
        'pv_total_raw_kwh',
        'pv_total_export_fallback_kwh',
    ] as $sourceKey) {
        if (array_key_exists($sourceKey, $stats)) {
            $value = $stats[$sourceKey];
            $pvSourceInfo[$sourceKey] = is_numeric($value) ? round((float)$value, 3) : $value;
        }
    }
    if ($pvSourceInfo) {
        $res['sources'] = $pvSourceInfo;
    }

    $res['stats']['total_pv_kwh'] = round($totalPv, 2);
    $res['stats']['total_grid_in_kwh'] = round($totalGridIn, 2);
    $res['stats']['total_grid_out_kwh'] = round($totalGridOut, 2);
    $res['stats']['total_bat_out_kwh'] = round($totalBatOut, 2);
    $res['stats']['total_bat_in_kwh'] = round($stats['total_bat_in'], 2);
    $res['stats']['pv_e3dc_kwh'] = round($stats['pv_e3dc_kwh'], 2);
    $res['stats']['pv_external_kwh'] = round($stats['pv_external_kwh'], 2);
    $res['stats']['pv_source_rest_kwh'] = round($stats['pv_source_rest_kwh'], 2);
    $res['stats']['pv_e3dc_pct'] = round(($stats['pv_e3dc_kwh'] / $totalPv) * 100);
    $res['stats']['pv_external_pct'] = round(($stats['pv_external_kwh'] / $totalPv) * 100);
    $res['stats']['pv_source_rest_pct'] = round(($stats['pv_source_rest_kwh'] / $totalPv) * 100);
    foreach (['external' => 'pv_external_kwh', 'e3dc' => 'pv_e3dc_kwh'] as $pvSource => $sourceTotalKey) {
        $sourceTotal = max(0.001, (float)($stats[$sourceTotalKey] ?? 0.0));
        foreach (['home', 'bat', 'wb', 'wb2', 'wp', 'climate', 'grid'] as $destination) {
            $key = "pv_{$pvSource}_{$destination}_kwh";
            $value = max(0.0, (float)($stats[$key] ?? 0.0));
            $res['stats'][$key] = round($value, 2);
            $res['stats']["pv_{$pvSource}_{$destination}_pct"] = round(($value / $sourceTotal) * 100);
        }
    }

    $res['stats']['total_home_kwh'] = round(($stats['pv_home_kwh'] + $stats['grid_home_kwh'] + $stats['bat_home_kwh']), 2);
    $res['stats']['total_wb_kwh'] = round(($stats['pv_wb_kwh'] + $stats['grid_wb_kwh'] + $stats['bat_wb_kwh']), 2);
    $res['stats']['total_wb2_kwh'] = round(($stats['pv_wb2_kwh'] + $stats['grid_wb2_kwh'] + $stats['bat_wb2_kwh']), 2);
    $res['stats']['total_wp_kwh'] = round(($stats['pv_wp_kwh'] + $stats['grid_wp_kwh'] + $stats['bat_wp_kwh']), 2);
    $res['stats']['total_climate_kwh'] = round(($stats['pv_climate_kwh'] + $stats['grid_climate_kwh'] + $stats['bat_climate_kwh']), 2);

    // %-Werte berechnen
    foreach (['home', 'bat', 'wb', 'wb2', 'wp', 'climate', 'grid'] as $key) {
        $val = $stats["pv_{$key}_kwh"];
        $res['stats']["pv_{$key}_kwh"] = round($val, 2);
        $res['stats']["pv_{$key}_pct"] = round(($val / $totalPv) * 100);
    }
    $totalGridInSafe = max(0.001, $totalGridIn);
    foreach (['home', 'bat', 'wb', 'wb2', 'wp', 'climate'] as $key) {
        $val = $stats["grid_{$key}_kwh"];
        $res['stats']["grid_{$key}_kwh"] = round($val, 2);
        $res['stats']["grid_{$key}_pct"] = round(($val / $totalGridInSafe) * 100);
    }
    foreach (['home', 'wb', 'wb2', 'wp', 'climate', 'grid'] as $key) {
        $val = $stats["bat_{$key}_kwh"];
        $res['stats']["bat_{$key}_kwh"] = round($val, 2);
        $res['stats']["bat_{$key}_pct"] = round(($val / $totalBatOut) * 100);
    }

    $res['costs'] = [
        'total' => round($stats['cost_total'] / 100, 2),
        'home' => round($stats['cost_home'] / 100, 2),
        'bat' => round($stats['cost_bat'] / 100, 2),
        'wb' => round($stats['cost_wb'] / 100, 2),
        'wb2' => round($stats['cost_wb2'] / 100, 2),
        'wp' => round($stats['cost_wp'] / 100, 2),
        'climate' => round($stats['cost_climate'] / 100, 2),
        'save_total' => round($stats['save_total'] / 100, 2),
        'save_home' => round($stats['save_home'] / 100, 2),
        'save_wb' => round($stats['save_wb'] / 100, 2),
        'save_wb2' => round($stats['save_wb2'] / 100, 2),
        'save_wp' => round($stats['save_wp'] / 100, 2),
        'save_climate' => round($stats['save_climate'] / 100, 2),
        'avg_price' => $totalGridIn > 0.1
            ? min(round($stats['cost_total'] / $totalGridIn, 1), 100)
            : ($stats['count_price'] > 0 ? round($stats['sum_price'] / $stats['count_price'], 1) : 0)
    ];
    if (!$markedDay && ($finalExact['e_wb'] > 0 || $finalExact['e_wb2'] > 0)) {
        if (!isset($res['sources']) || !is_array($res['sources'])) $res['sources'] = [];
        if ($finalExact['e_wb'] > 0) {
            $res['sources']['wb_daily_kwh'] = round($finalExact['e_wb'], 3);
            if (!empty($finalExactSource['e_wb'])) $res['sources']['wb_daily_source'] = (string)$finalExactSource['e_wb'];
        }
        if ($finalExact['e_wb2'] > 0) {
            $res['sources']['wb2_daily_kwh'] = round($finalExact['e_wb2'], 3);
            if (!empty($finalExactSource['e_wb2'])) $res['sources']['wb2_daily_source'] = (string)$finalExactSource['e_wb2'];
        }
    }
    foreach ($wallboxExactSanity as $key => $sanity) {
        if (!isset($res['sources']) || !is_array($res['sources'])) $res['sources'] = [];
        $res['sources']["{$key}_daily_raw_kwh"] = round((float)$sanity['raw_kwh'], 3);
        $res['sources']["{$key}_daily_integral_kwh"] = round((float)$sanity['integral_kwh'], 3);
        $res['sources']["{$key}_daily_sanity"] = (string)$sanity['action'];
    }
    foreach ($exactBaselines as $k => $baseline) {
        if ((float)$baseline > 0.0) {
            if (!isset($res['sources']) || !is_array($res['sources'])) $res['sources'] = [];
            $res['sources']["{$k}_midnight_baseline_kwh"] = round((float)$baseline, 3);
        }
    }
    // Nur eine akzeptierte Tageszählung löst den Minutenhinweis für diese Box auf.
    if (!$markedDay && $unknownWallbox && $externalWallboxes) {
        $unknownWallbox = false;
        foreach ($externalWallboxes as $box => $_) {
            if (($balance['sources'][$box] ?? '') !== 'daily_counter'
                || empty($balance['wallbox_exact_accepted'][$box])
                || ($balance['wallbox_exact_sources'][$box] ?? '') === ''
                || e3dcWallboxExactCounterNeedsIntegralGuard($balance['wallbox_exact_sources'][$box])) {
                $unknownWallbox = true;
            }
        }
    }
    if ($markedDay) {
        // Nur eine nicht überbrückte Lücke im Hausverbrauch (über 5 Minuten) ergibt einen Hinweis.
        $unknownWallboxMinutes = (int)round($balance['unknown_seconds'] / 60.0);
        $unknownWallbox = $unknownWallboxMinutes > 0;
        if (!$unknownWallbox) $unknownWallboxReasons = [];
    }
    $res['house_unknown_wallbox_minutes'] = $unknownWallboxMinutes;
    $res['house_includes_unknown_wallbox'] = $unknownWallbox;
    $res['house_unknown_wallbox_reasons'] = array_keys($unknownWallboxReasons);
    // Langer Text für Tooltip und Auswertungen, kurzer Text für die Kachel.
    $res['house_consumption_label'] = e3dcHouseConsumptionLabel($unknownWallbox, $unknownWallboxMinutes);
    $res['house_consumption_short'] = $unknownWallbox ? 'Haus (' . $unknownWallboxMinutes . ' Min. Lücke)' : 'Hausverbrauch';
    $res['sources']['home_energy_source'] = $homeReason;
    $res['sources']['home_includes_unmeasured_consumers'] = [];
    foreach (['home' => $cleanExactHome] + array_intersect_key($balance['values'], array_flip(['wb', 'wb2', 'wp', 'climate'])) as $key => $energy) {
        if ($key !== 'home') {
            $res['sources'][$key . '_energy_source'] = $balance['sources'][$key];
            if ($energy === null || $balance['sources'][$key] === 'power_integral_partial') {
                $res['sources']['home_includes_unmeasured_consumers'][] = $key;
            }
        }
        if ($energy !== null) continue;
        $res['stats']['total_' . $key . '_kwh'] = null;
        foreach (['pv', 'grid', 'bat', 'pv_external', 'pv_e3dc'] as $source) {
            $res['stats'][$source . '_' . $key . '_kwh'] = null;
            $res['stats'][$source . '_' . $key . '_pct'] = null;
        }
        $res['costs'][$key] = null;
        $res['costs']['save_' . $key] = null;
    }
    foreach (['pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out'] as $key) {
        $res['sources'][$key . '_energy_source'] = $balance['sources'][$key];
        if ($balance['values'][$key] === null) $res['stats']['total_' . $key . '_kwh'] = null;
    }
    if ($balance['values']['pv'] === null) {
        $res['pv_today_kwh'] = null;
        $res['selfcon_day'] = null;
        foreach (['pv_e3dc', 'pv_external', 'pv_source_rest'] as $source) {
            $res['stats'][$source . '_kwh'] = null;
            $res['stats'][$source . '_pct'] = null;
        }
    }
    if ($cleanExactHome === null) $res['autarky_day'] = null;
    if ($stats['count_price'] === 0) {
        $res['sources']['price_energy_source'] = 'interval_price_missing';
        $res['costs']['avg_price'] = null;
        if ($stats['total_grid_in'] > 0.0) $res['costs']['total'] = null;
        if ($stats['total_pv'] + $stats['total_bat_out'] > 0.0) $res['costs']['save_total'] = null;
        foreach (['home', 'bat', 'wb', 'wb2', 'wp', 'climate'] as $key) {
            if ($stats['grid_' . $key . '_kwh'] > 0.0) $res['costs'][$key] = null;
            if ($key !== 'bat' && $stats['pv_' . $key . '_kwh'] + $stats['bat_' . $key . '_kwh'] > 0.0) $res['costs']['save_' . $key] = null;
        }
    }

    // Die Kostenrechnung benötigt ungerundete Energiemengen aus derselben Bilanz.
    if (!empty($options['unrounded_energy'])) {
        foreach (['pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out'] as $key) {
            $res['stats']['total_' . $key . '_kwh'] = $balance['values'][$key];
        }
        foreach (['home' => $cleanExactHome] + array_intersect_key($balance['values'], array_flip(['wb', 'wb2', 'wp', 'climate'])) as $key => $value) {
            $res['stats']['total_' . $key . '_kwh'] = $value;
            foreach (['pv', 'grid', 'bat'] as $source) {
                $field = $source . '_' . $key . '_kwh';
                $res['stats'][$field] = $value === null ? null : $stats[$field];
            }
        }
        foreach (['pv_bat_kwh', 'grid_bat_kwh'] as $field) {
            $res['stats'][$field] = $cleanExactHome === null ? null : $stats[$field];
        }
    }
    if ($markedDay) {
        $res['sources']['wallbox_history_version'] = 1;
        foreach (['wb', 'wb2'] as $key) {
            if ($balance['sources'][$key] !== 'daily_counter') continue;
            $res['sources'][$key . '_daily_kwh'] = $balance['values'][$key];
            $res['sources'][$key . '_daily_source'] = $balance['wallbox_exact_sources'][$key];
        }
        if (!$pvSourceComplete) {
            foreach (['pv_e3dc', 'pv_external', 'pv_source_rest'] as $source) {
                $res['stats'][$source . '_kwh'] = null;
                $res['stats'][$source . '_pct'] = null;
            }
        }
        $res['sources']['power_integral_complete'] = $balance['integral_complete'];
        $res['sources']['power_integral_complete']['home'] = $cleanExactHome !== null;
        $res['sources']['interval_split_complete'] = $splitComplete;
        $res['sources']['interval_split_basis'] = 'power_integral';
        $res['sources']['interval_energy_kwh'] = ['home' => $cleanExactHome];
        foreach ($balance['integral'] as $key => $integral) {
            $res['sources']['interval_energy_kwh'][$key] = $balance['integral_complete'][$key] ? $integral : null;
        }
        foreach (['home' => $cleanExactHome] + array_intersect_key($balance['values'], array_flip(['wb', 'wb2', 'wp', 'climate'])) as $key => $value) {
            $res['stats']['total_' . $key . '_kwh'] = $value === null || !empty($options['unrounded_energy']) ? $value : round($value, 2);
        }
        if (!$splitComplete) {
            foreach ($res['stats'] as $key => $value) {
                if (preg_match('/^(pv|grid|bat)_(external_|e3dc_)?(home|wb2?|wp|climate|bat|grid)_(kwh|pct)$/', $key)) $res['stats'][$key] = null;
            }
            foreach (['home', 'wb', 'wb2', 'wp', 'climate', 'bat'] as $key) {
                $res['costs'][$key] = null;
                if ($key !== 'bat') $res['costs']['save_' . $key] = null;
            }
            $res['costs']['save_total'] = null;
            $res['autarky_day'] = null;
        }
        $costKnown = $priceComplete && $balance['integral_complete']['grid_in'];
        $res['sources']['price_energy_source'] = $costKnown ? 'power_integral' : 'interval_price_or_measurement_missing';
        $res['costs']['total'] = $costKnown ? round($markedGridCost, 2) : null;
        if ($costKnown && $markedGridIntegral > 0.001) $res['costs']['avg_price'] = round($markedGridCost * 100.0 / $markedGridIntegral, 1);
        if (!$costKnown) {
            $res['costs']['avg_price'] = null;
            foreach (['home', 'wb', 'wb2', 'wp', 'climate', 'bat'] as $key) {
                $res['costs'][$key] = null;
                if ($key !== 'bat') $res['costs']['save_' . $key] = null;
            }
            $res['costs']['save_total'] = null;
        }
    }
    // Kostenintervalle brauchen ausschließlich die bestehende Summenbilanz.
    if (empty($options['unrounded_energy'])) $res['climate_meters'] = e3dcClimateDailyBreakdown($activeDate, $options);
    return $res;
}

/**
 * Generiert das HTML für das Grid-Health Dashboard (Phasengenaue Schieflast / Belastung).
 */
function renderGridHealthModal($dialogClass = 'modal-md modal-dialog-scrollable') {
    return renderE3dcModalThemeStyles() . '
    <div class="modal fade" id="gridHealthModal" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog ' . $dialogClass . '">
            <div class="modal-content bg-body-secondary text-body border-secondary" style="border-radius: 12px; border: 1px solid rgba(255,255,255,0.1);">
                <div class="modal-header border-secondary d-flex justify-content-between w-100 align-items-center">
                    <h5 class="modal-title"><i class="fas fa-bolt me-2 text-warning"></i>Grid Health</h5>
                    <button type="button" class="btn-close e3dc-modal-close" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body p-3">

                    <!-- Netzfrequenz-Anzeige -->
                    <div class=mb-4>
                        <h6 class=text-muted text-uppercase small fw-bold mb-2 d-flex justify-content-between align-items-center>
                            Netzfrequenz
                            <span id=gh-freq-badge class=badge bg-success style=font-size:0.65em;>50.00 Hz</span>
                        </h6>
                        <div class=position-relative style=height:22px; background:linear-gradient(to right,#dc3545 0%,#ffc107 12%,#198754 25%,#198754 75%,#ffc107 88%,#dc3545 100%); border-radius:10px; overflow:hidden;>
                            <div id=gh-freq-marker style=position:absolute;top:0;bottom:0;width:3px;background:#fff;border-radius:2px;left:50%;transform:translateX(-50%);transition:left 0.6s ease;box-shadow:0 0 6px rgba(0,0,0,0.6);></div>
                        </div>
                        <div class="position-relative mt-1" style="height:14px;font-size:0.62rem;color:var(--bs-secondary-color);">
                            <span style="position:absolute;left:0.0%;transform:translateX(-50%);">49.7</span><span style="position:absolute;left:16.67%;transform:translateX(-50%);">49.8</span><span style="position:absolute;left:33.33%;transform:translateX(-50%);">49.9</span><span style="position:absolute;left:50.0%;transform:translateX(-50%);font-weight:bold;color:var(--bs-body-color);">50</span><span style="position:absolute;left:66.67%;transform:translateX(-50%);">50.1</span><span style="position:absolute;left:83.33%;transform:translateX(-50%);">50.2</span><span style="position:absolute;left:100.0%;transform:translateX(-50%);">50.3</span>
                        </div>
                        <div class=mt-2 small id=gh-freq-text style=color:var(--bs-secondary-color);>Netzfrequenz wird geladen...</div>
                    </div>
                    <hr class=border-secondary mb-4>
                                        <!-- Ampel / Warnhinweis für Schieflast -->
                    <div id="gridHealthAlert" class="alert alert-success d-flex align-items-center py-2 px-3 mb-4 border-0" style="border-radius: 10px;">
                        <i id="gridHealthIcon" class="fas fa-check-circle fs-3 me-3"></i>
                        <div>
                            <div class="fw-bold mb-0" id="gridHealthTitle" style="font-size: 1.1rem;">Schieflast OK</div>
                            <div class="small" id="gridHealthText">Netzbelastung ist symmetrisch.</div>
                        </div>
                    </div>

                    <h6 class="text-muted text-uppercase small fw-bold mb-3 d-flex justify-content-between align-items-center">
                        Hausnetz (Sensor)
                        <span id="gh-max-scale" class="badge bg-secondary" style="font-size: 0.65em;">Max: --A</span>
                    </h6>

                    <div class="mb-3">
                        <div class="d-flex justify-content-between small mb-1">
                            <span class="text-body">L1 (Phase 1)</span>
                            <span id="gh-l1-w" class="fw-bold text-body">0 W</span>
                        </div>
                        <div class="progress" style="height: 12px; background-color: rgba(255,255,255,0.1); border-radius: 8px;">
                            <div id="gh-l1-bar" class="progress-bar bg-info" role="progressbar" style="width: 0%; transition: width 0.5s ease;"></div>
                        </div>
                        <div class="text-end mt-1"><span id="gh-l1-a" class="text-muted" style="font-size: 0.75rem;">0.0 A</span></div>
                    </div>

                    <div class="mb-3">
                        <div class="d-flex justify-content-between small mb-1">
                            <span class="text-body">L2 (Phase 2)</span>
                            <span id="gh-l2-w" class="fw-bold text-body">0 W</span>
                        </div>
                        <div class="progress" style="height: 12px; background-color: rgba(255,255,255,0.1); border-radius: 8px;">
                            <div id="gh-l2-bar" class="progress-bar bg-info" role="progressbar" style="width: 0%; transition: width 0.5s ease;"></div>
                        </div>
                        <div class="text-end mt-1"><span id="gh-l2-a" class="text-muted" style="font-size: 0.75rem;">0.0 A</span></div>
                    </div>

                    <div class="mb-3">
                        <div class="d-flex justify-content-between small mb-1">
                            <span class="text-body">L3 (Phase 3)</span>
                            <span id="gh-l3-w" class="fw-bold text-body">0 W</span>
                        </div>
                        <div class="progress" style="height: 12px; background-color: rgba(255,255,255,0.1); border-radius: 8px;">
                            <div id="gh-l3-bar" class="progress-bar bg-info" role="progressbar" style="width: 0%; transition: width 0.5s ease;"></div>
                        </div>
                        <div class="text-end mt-1"><span id="gh-l3-a" class="text-muted" style="font-size: 0.75rem;">0.0 A</span></div>
                    </div>

                    <!-- Optionale Wallbox-Phasen (blenden sich ein wenn vorhanden) -->
                    <div id="gh-wb-container" style="display: none;">
                        <hr class="border-secondary my-4">
                        <h6 class="text-muted text-uppercase small fw-bold mb-3 d-flex justify-content-between align-items-center">
                            Wallbox (Phasenaufteilung)
                        </h6>
                        <div class="row g-2 text-center small text-body">
                            <div class="col-4">
                                <div class="bg-body-secondary rounded py-2 border border-secondary" style="border-radius: 8px !important;">
                                    <div class="text-muted" style="font-size:0.75em;">L1</div>
                                    <div class="fw-bold" id="gh-wb-l1">– W</div>
                                </div>
                            </div>
                            <div class="col-4">
                                <div class="bg-body-secondary rounded py-2 border border-secondary" style="border-radius: 8px !important;">
                                    <div class="text-muted" style="font-size:0.75em;">L2</div>
                                    <div class="fw-bold" id="gh-wb-l2">– W</div>
                                </div>
                            </div>
                            <div class="col-4">
                                <div class="bg-body-secondary rounded py-2 border border-secondary" style="border-radius: 8px !important;">
                                    <div class="text-muted" style="font-size:0.75em;">L3</div>
                                    <div class="fw-bold" id="gh-wb-l3">– W</div>
                                </div>
                            </div>
                        </div>
                    </div>

                </div>
            </div>
        </div>
    </div>';
}
/**
 * Speichert, aktualisiert oder löscht einen Tageseintrag in der SQLite Statistik-Datenbank.
 * Berechnet Autarkie und Eigenverbrauch basierend auf den neuen Werten nach.
 */
/**
 * Eine Aufteilung je Zeile: Energie und Kosten wählen unabhängig vollständige Dreiergruppen.
 * PDO liefert SQL-Ausdrücke, eine Live-Zeile liefert Werte nach derselben Regel.
 * Fehlende Anzeigespalten werden ausschließlich erkannt, niemals angelegt.
 */
function e3dcArchiveDisplaySelection($source, $alias = '') {
    $sql = $source instanceof PDO;
    $columns = $sql ? array_column($source->query('PRAGMA table_info(daily_stats)')->fetchAll(PDO::FETCH_ASSOC), 'name') : array_keys($source);
    $prefix = $alias === '' ? '' : $alias . '.';
    $result = [];
    foreach (['energy' => ['home_consumption', 'wb_consumption', 'wb2_consumption'],
              'cost' => ['cost_home', 'cost_wb', 'cost_wb2']] as $group => $fields) {
        $complete = true;
        $conditions = [];
        foreach ($fields as $field) {
            $display = 'display_' . $field;
            if (!in_array($display, $columns, true)) $complete = false;
            if ($sql) $conditions[] = $prefix . $display . ' IS NOT NULL';
            elseif (!array_key_exists($display, $source) || $source[$display] === null) $complete = false;
        }
        $condition = $complete ? implode(' AND ', $conditions) : '0';
        $result[$group . '_split'] = $sql ? '(CASE WHEN ' . $condition . ' THEN 1 ELSE 0 END)' : $complete;
        foreach ($fields as $field) {
            $result[$field] = $sql
                ? ($complete ? '(CASE WHEN ' . $condition . ' THEN ' . $prefix . 'display_' . $field . ' ELSE ' . $prefix . $field . ' END)' : $prefix . $field)
                : ($complete ? $source['display_' . $field] : $source[$field]);
        }
    }
    return $result;
}

/** Wendet die Archivauswahl auch auf die verschachtelte Live-Tagesstatistik an. */
function e3dcArchiveLiveDisplay(&$row, $live) {
    $values = [];
    foreach (['home_consumption' => 'total_home_kwh', 'wb_consumption' => 'total_wb_kwh', 'wb2_consumption' => 'total_wb2_kwh'] as $field => $key) {
        $values[$field] = array_key_exists($key, $live['stats']) ? $live['stats'][$key] : null;
        $values['display_' . $field] = $live['measure_only_display']['stats'][$key] ?? null;
    }
    foreach (['cost_home' => 'home', 'cost_wb' => 'wb', 'cost_wb2' => 'wb2'] as $field => $key) {
        $values[$field] = $live['costs'][$key] ?? null;
        $values['display_' . $field] = $live['measure_only_display']['costs'][$key] ?? null;
    }
    $selected = e3dcArchiveDisplaySelection($values);
    foreach (['home' => 'home_consumption', 'wb1' => 'wb_consumption', 'wb2' => 'wb2_consumption',
              'cost_home' => 'cost_home', 'cost_wb2' => 'cost_wb2'] as $key => $field) $row[$key] = $selected[$field];
    $row['wb'] = $row['wb1'] === null || $row['wb2'] === null ? null : $row['wb1'] + $row['wb2'];
    $row['cost_wb'] = $selected['cost_wb'] === null || $selected['cost_wb2'] === null ? null : $selected['cost_wb'] + $selected['cost_wb2'];
    if (!empty($live['sources']['wallbox_history_version'])) {
        $row['wallbox_history_marked'] = 1;
        foreach (['pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out', 'wp', 'climate'] as $key) {
            $row[$key] = $live['stats']['total_' . $key . '_kwh'] ?? null;
        }
        foreach (['total', 'wp', 'climate'] as $key) $row['cost_' . $key] = $live['costs'][$key] ?? null;
        $row['house_unknown_wallbox_minutes'] = $live['house_unknown_wallbox_minutes'] ?? null;
    }
}

function saveDailyStats($date, $data, $action = 'save') {
    $dbPath = '/var/www/html/data/e3dc_stats.db';
    if (!file_exists($dbPath)) return false;

	    try {
	        $db = new PDO('sqlite:' . $dbPath);
	        $db->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
	        foreach (['climate_consumption', 'cost_climate'] as $col) {
	            try { $db->exec("ALTER TABLE daily_stats ADD COLUMN $col REAL DEFAULT 0"); } catch (Exception $e) { }
	        }

	        if ($action === 'delete') {
            $stmt = $db->prepare("DELETE FROM daily_stats WHERE date = ?");
            return $stmt->execute([$date]);
        }

        // Autarkie & Eigenverbrauch neu berechnen (für die konsistente Anzeige)
        $pv = (float)str_replace(',', '.', $data['pv_yield'] ?? 0);
        $home = (float)str_replace(',', '.', $data['home_consumption'] ?? 0);
	        $wb = (float)str_replace(',', '.', $data['wb_consumption'] ?? 0);
	        $wb2 = (float)str_replace(',', '.', $data['wb2_consumption'] ?? 0);
	        $wp = (float)str_replace(',', '.', $data['wp_consumption'] ?? 0);
	        $climate = (float)str_replace(',', '.', $data['climate_consumption'] ?? 0);
	        $grid_in = (float)str_replace(',', '.', $data['grid_in'] ?? 0);
        $grid_out = (float)str_replace(',', '.', $data['grid_out'] ?? 0);
        $bat_in = (float)str_replace(',', '.', $data['bat_in'] ?? 0);
        $bat_out = (float)str_replace(',', '.', $data['bat_out'] ?? 0);

	        $totalCons = $home + $wb + $wb2 + $wp + $climate;
        $autarky = ($totalCons > 0) ? max(0, min(100, (($totalCons - $grid_in) / $totalCons) * 100)) : 0;
        $self_con = ($pv > 0) ? max(0, min(100, (($pv - $grid_out) / $pv) * 100)) : 0;

        // Perform an UPDATE if the row exists to avoid wiping new columns like cost_total, saved_u etc.
        $stmtEx = $db->prepare("SELECT COUNT(*) FROM daily_stats WHERE date = ?");
        $stmtEx->execute([$date]);
        $exists = $stmtEx->fetchColumn() > 0;

	        if ($exists) {
	            $updateSql = "UPDATE daily_stats SET pv_yield=?, home_consumption=?, grid_in=?, grid_out=?, bat_in=?, bat_out=?, wb_consumption=?, wb2_consumption=?, wp_consumption=?, climate_consumption=?, autarky=?, self_con=? WHERE date=?";
	            $displayReset = [];
                foreach ($db->query('PRAGMA table_info(daily_stats)') as $column) {
                    if (in_array($column['name'], ['display_home_consumption', 'display_wb_consumption', 'display_wb2_consumption', 'display_cost_home', 'display_cost_wb', 'display_cost_wb2'], true)) $displayReset[] = $column['name'] . '=NULL';
                }
                if ($displayReset) $updateSql = str_replace(' WHERE date=?', ', ' . implode(', ', $displayReset) . ' WHERE date=?', $updateSql);
                $stmt = $db->prepare($updateSql);
	            return $stmt->execute([$pv, $home, $grid_in, $grid_out, $bat_in, $bat_out, $wb, $wb2, $wp, $climate, $autarky, $self_con, $date]);
	        } else {
	            $cols = "date, pv_yield, home_consumption, grid_in, grid_out, bat_in, bat_out, wb_consumption, wb2_consumption, wp_consumption, climate_consumption, autarky, self_con";
	            $placeholders = "?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?";
	            $params = [$date, $pv, $home, $grid_in, $grid_out, $bat_in, $bat_out, $wb, $wb2, $wp, $climate, $autarky, $self_con];

            $stmt = $db->prepare("INSERT INTO daily_stats ($cols) VALUES ($placeholders)");
            return $stmt->execute($params);
        }

    } catch (Exception $e) {
        error_log("saveDailyStats Error: " . $e->getMessage());
        return false;
    }
}

/**
 * Gibt den relativen Pfad für AJAX Requests zurück (Sicherheits-Wrapper).
 */
function getAjaxActionUrl($page) {
    return "index.php?seite=$page&ajax=1";
}

/**
 * Pfadkandidaten für Release- und Git-Metadaten.
 */
function getFooterInstallRootCandidates() {
    $paths = function_exists('getInstallPaths') ? getInstallPaths() : [];
    $installPath = !empty($paths['valid']) ? rtrim($paths['install_path'], '/') : '';
    $sourceRoot = e3dcValidatedProductRoot(dirname(__DIR__));
    $candidates = [
        $installPath,
        $sourceRoot ?: '',
    ];

    $unique = [];
    foreach ($candidates as $candidate) {
        if (!$candidate) continue;
        $candidate = rtrim($candidate, '/');
        if ($candidate === '' || isset($unique[$candidate])) continue;
        $unique[$candidate] = $candidate;
    }
    return array_values($unique);
}

function e3dcReadReleaseVersionFile($file) {
    if (!is_string($file) || $file === '' || !is_file($file) || is_link($file) || !is_readable($file)) {
        return '';
    }
    $size = @filesize($file);
    if ($size === false || $size < 1 || $size > 64) return '';
    $version = trim((string)@file_get_contents($file));
    return preg_match('/^[0-9]+\.[0-9]+\.[0-9]+[A-Za-z0-9._-]*$/', $version) ? $version : '';
}

/**
 * Liest die installierte Produktversion aus dem validierten Release-Baum.
 * Das Webroot-Duplikat ist nur ein fail-closed Fallback für Altinstallationen.
 */
function readInstalledVersion($productRoots = null, $webrootVersionFile = '/var/www/html/VERSION') {
    $roots = $productRoots === null ? getFooterInstallRootCandidates() : (array)$productRoots;
    foreach ($roots as $root) {
        $validatedRoot = e3dcValidatedProductRoot($root);
        if ($validatedRoot === null) continue;
        $version = e3dcReadReleaseVersionFile($validatedRoot . '/VERSION');
        if ($version !== '') return $version;
    }
    return e3dcReadReleaseVersionFile($webrootVersionFile);
}

function getInstalledReleaseInfo() {
    $info = [
        'version' => readInstalledVersion(),
        'date' => null,
        'date_raw' => null,
    ];
    $policyFiles = [];
    foreach (getFooterInstallRootCandidates() as $root) {
        $policyFiles[] = $root . '/UPDATE_POLICY.json';
    }
    $policyFiles[] = '/var/www/html/UPDATE_POLICY.json';

    foreach ($policyFiles as $file) {
        if (!is_readable($file)) continue;
        $policy = @json_decode((string)@file_get_contents($file), true);
        if (!is_array($policy)) continue;
        if ($info['version'] === '' && !empty($policy['version'])) {
            $info['version'] = trim((string)$policy['version']);
        }
        $rawDate = trim((string)($policy['release_date'] ?? ''));
        if ($rawDate !== '') {
            $ts = strtotime($rawDate . ' 12:00:00');
            $info['date_raw'] = $rawDate;
            $info['date'] = $ts ? date('d.m.Y', $ts) : $rawDate;
            return $info;
        }
    }

    return $info;
}

function renderE3dcModalThemeStyles() {
    static $rendered = false;
    if ($rendered) return '';
    $rendered = true;
    return '
    <style>
    .e3dc-modal-close { opacity: 0.85; }
    html[data-bs-theme="dark"] .e3dc-modal-close,
    body[data-bs-theme="dark"] .e3dc-modal-close,
    body[data-theme="dark"] .e3dc-modal-close {
        filter: invert(1) grayscale(100%) brightness(200%);
    }
    .e3dc-log-body { background: var(--bs-body-bg); }
    .e3dc-log-pre,
    .e3dc-changelog-pre {
        font-family: monospace;
        font-size: 0.8rem;
        color: var(--bs-body-color);
        background: var(--bs-body-bg);
        white-space: pre-wrap;
        margin: 0;
    }
    .e3dc-log-pre { min-height: 52vh; }
    .e3dc-log-terminal { color: var(--bs-success-text-emphasis); }
    html[data-bs-theme="dark"] .e3dc-log-body,
    body[data-bs-theme="dark"] .e3dc-log-body,
    body[data-theme="dark"] .e3dc-log-body,
    html[data-bs-theme="dark"] .e3dc-log-pre,
    body[data-bs-theme="dark"] .e3dc-log-pre,
    body[data-theme="dark"] .e3dc-log-pre,
    html[data-bs-theme="dark"] .e3dc-changelog-pre,
    body[data-bs-theme="dark"] .e3dc-changelog-pre,
    body[data-theme="dark"] .e3dc-changelog-pre {
        background: #050505;
        color: #d1d5db;
    }
    html[data-bs-theme="dark"] .e3dc-log-terminal,
    body[data-bs-theme="dark"] .e3dc-log-terminal,
    body[data-theme="dark"] .e3dc-log-terminal {
        color: #7CFC7C;
    }
    </style>';
}

function renderFooterVersion() {
    // Version und Datum kommen aus dem installierten Release. Ein vorhandenes Nutzer-Git führt der
    // reguläre Updater nicht nach; sein Commit beschreibt den installierten Stand nicht.
    $release = getInstalledReleaseInfo();
    $version = $release['version'] ?? '';
    if (!$version) return '';
    $label = 'A9xxx'
           . (!empty($release['date']) ? ' vom ' . htmlspecialchars($release['date']) : '')
           . ' (v' . htmlspecialchars($version) . ')';
    return ' | <a href="https://github.com/A9xxx/Install-E3DC-Control/tree/main"'
         . ' target="_blank" class="text-decoration-none text-secondary"'
         . ' title="Zum Quellcode (main branch)">' . $label . '</a>';
}

// Planwechsel an der Viertelstunde: Bis eine Minute nach dem Bezugszeitpunkt gilt die Planaktualisierung.
function e3dcPlanRefreshWindowOpen($sinceMs, $nowMs, $windowMs = 60000.0) {
    $sinceMs = (float)$sinceMs;
    return $sinceMs > 0 && $nowMs >= $sinceMs && ($nowMs - $sinceMs) < $windowMs;
}

// Live-Ansichten: Der gebundene Marktplan ist abgelaufen und die Planaktualisierung läuft noch.
function e3dcMarketPlanRefreshPending($plan, $trajectory, $nowMs = null) {
    $nowMs = $nowMs ?? microtime(true) * 1000.0;
    return is_array($plan) && is_array($trajectory)
        && ($trajectory['reason_code'] ?? '') === 'market_plan_expired'
        && e3dcPlanRefreshWindowOpen($plan['valid_until_ts_ms'] ?? 0, $nowMs);
}

// Anzeigevertrag: nur prüfen und durchreichen; keine Marktentscheidung und
// keine Energieintegration. Der Ist-Abgleich interpoliert vorhandene Punkte.
function e3dcMarketSocTrajectoryForDisplay($plan, $live, $nowMs = null) {
    $nowMs = $nowMs ?? microtime(true) * 1000.0;
    $plan = is_array($plan) ? $plan : [];
    $t = is_array($plan['market_soc_trajectory'] ?? null) ? $plan['market_soc_trajectory'] : [];
    $fallback = [
        'schema_version' => 'market_soc_trajectory_v1', 'complete' => false,
        'reason_code' => 'market_plan_unavailable', 'plan_id' => $plan['plan_id'] ?? null,
        'source' => 'storage_simulator:selected_market_contract',
        'commands_allowed' => false, 'slots' => [], 'selected_actions' => [],
    ];
    $fail = function($reason) use ($fallback) { $fallback['reason_code'] = $reason; return $fallback; };
    $finite = function($v) { return (is_int($v) || is_float($v)) && is_finite((float)$v); };
    if (!empty($plan['direct_marketing']['enabled']) || !empty($plan['direct_marketing']['active'])
        || in_array($plan['direct_marketing']['mode'] ?? null, ['safe', 'eco', 'eco_plus', 'arbitrage'], true)
        || !empty($plan['direct_marketing_enabled']) || !empty($live['direct_marketing_enabled'])) return $fail('dv_active');
    if (($t['schema_version'] ?? null) !== 'market_soc_trajectory_v1') return $fallback;
    if (($plan['schema_version'] ?? null) !== 'storage_dispatch_plan_v1') return $fail('market_plan_binding_invalid');
    if (($t['complete'] ?? null) !== true) {
        $reason = $t['reason_code'] ?? 'market_plan_unavailable';
        // Nur den Aktionsmangel umbegründen; Datenfehler behalten ihren Vorrang.
        if ($reason === 'no_market_actions' && !empty($plan['storm_grid_charge']['active'])) {
            $reason = 'storage_override_active';
        }
        return $fail($reason);
    }
    if (($t['plan_id'] ?? null) !== ($plan['plan_id'] ?? null)
        || !preg_match('/^sha256:[a-f0-9]{64}$/D', (string)($t['plan_id'] ?? ''))
        || ($t['commands_allowed'] ?? null) !== false) return $fail('market_plan_binding_invalid');
    $numberKeys = ['valid_from_ts_ms', 'valid_until_ts_ms', 'integration_start_ts_ms', 'horizon_end_ts_ms',
        'anchor_ts_ms', 'anchor_soc_pct', 'battery_capacity_wh', 'reserve_soc_pct', 'charge_efficiency', 'max_charge_w', 'max_discharge_w'];
    foreach ($numberKeys as $key) if (!$finite($t[$key] ?? null)) return $fail('market_projection_input_invalid');
    foreach (['valid_from_ts_ms', 'valid_until_ts_ms', 'horizon_end_ts_ms'] as $key)
        if (($t[$key] ?? null) != ($plan[$key] ?? null)) return $fail('market_plan_binding_invalid');
    if (($t['valid_from'] ?? null) !== ($plan['valid_from'] ?? null)
        || ($t['valid_until'] ?? null) !== ($plan['valid_until'] ?? null)
        || strtotime($t['valid_from']) * 1000 != $t['valid_from_ts_ms']
        || strtotime($t['valid_until']) * 1000 != $t['valid_until_ts_ms']) return $fail('market_plan_binding_invalid');
    // Der Halt ist ein beobachteter Reglerzustand, kein neuer Marktvertrag.
    $done = null;
    foreach (is_array($t['selected_actions'] ?? null) ? $t['selected_actions'] : [] as $a) {
        if (($a['origin'] ?? null) === 'grid_done_hold') { $done = $a; break; }
    }
    $doneEnd = $done['end_ts_ms'] ?? null;
    $doneFreshUntil = null;
    if ($done !== null && $finite($doneEnd) && $nowMs < $doneEnd) {
        // Der Regler ersetzt die Datei atomar; ein geöffneter, noch frischer
        // Vorgänger bleibt während eines Schreibzyklus ein gültiger Ist-Beleg.
        $raw = @file_get_contents('/var/www/html/ramdisk/storage_manager_state.json', false, null, 0, 1048576);
        $state = is_string($raw) ? json_decode($raw, true) : null;
        $stateTs = $state['ts'] ?? null;
        $stateEnd = $state['market_grid_job_done_window_end_ts'] ?? $state['market_late_fill_window_end_ts'] ?? null;
        if (($state['state'] ?? null) !== 'market_grid_done_hold' || !$finite($stateTs)
            || !$finite($state['mode'] ?? null) || $state['mode'] != 0
            || (isset($state['market_late_fill_window_end_ts']) && (!$finite($state['market_late_fill_window_end_ts'])
                || $state['market_late_fill_window_end_ts'] != $stateEnd))
            || !$finite($stateEnd) || $stateTs <= 0 || $stateTs * 1000 > $nowMs + 60000
            || $nowMs - $stateTs * 1000 > 120000
            || floor($stateEnd) != $stateEnd
            || $stateEnd != $doneEnd || $stateEnd <= $nowMs)
            return $fail('no_market_actions');
        $doneFreshUntil = $stateTs * 1000 + 120000;
    }
    // Wie der Regler überbrückt die Anzeige nur die 20 s am Slotwechsel.
    // Alle übrigen Bindungs-, Revisions- und Ist-Prüfungen bleiben wirksam.
    $doneRefresh = $doneFreshUntil !== null && $nowMs >= $t['valid_until_ts_ms']
        && $nowMs < $t['valid_until_ts_ms'] + 20000;
    if ($nowMs < $t['valid_from_ts_ms'] || ($nowMs >= $t['valid_until_ts_ms'] && !$doneRefresh)) return $fail('market_plan_expired');
    if (!$finite($plan['generated_at_ts_ms'] ?? null)
        || $nowMs - $plan['generated_at_ts_ms'] > ($doneRefresh ? 920000 : 900000) || $plan['generated_at_ts_ms'] > $nowMs + 1000) return $fail('market_plan_stale');
    $capacity = $t['battery_capacity_wh']; $reserve = $t['reserve_soc_pct']; $eta = $t['charge_efficiency'];
    if ($capacity <= 0 || $reserve < 0 || $reserve > 100 || $eta <= 0 || $eta > 1
        || min($t['max_charge_w'], $t['max_discharge_w']) < 0
        || $capacity != ($plan['battery_capacity'] ?? null) || $reserve != ($plan['physical_reserve_soc'] ?? null)
        || $t['max_charge_w'] != ($plan['max_charge_w'] ?? null) || $t['max_discharge_w'] != ($plan['max_discharge_w'] ?? null)
        || !$finite($plan['simulation_start_ts_ms'] ?? null) || $t['integration_start_ts_ms'] != floor($plan['simulation_start_ts_ms'])
        || abs($t['anchor_soc_pct'] - ($plan['current_soc'] ?? -1000)) > 0.001
        || $t['anchor_ts_ms'] > $t['integration_start_ts_ms']
        || $t['anchor_ts_ms'] < $t['integration_start_ts_ms'] - 300000) return $fail('market_projection_limits_invalid');
    $market = $plan['market_plan'] ?? null;
    if (!is_array($market)) return $fail('market_contract_invalid');
    if (($market['enabled'] ?? null) !== true) return $fail('plan_disabled');
    if (($market['commands_allowed'] ?? null) !== true) return $fail('commands_not_allowed');
    if (($market['controller_owner'] ?? null) !== 'storage_manager') return $fail('controller_owner_mismatch');
    if (!is_string($market['plan_owner'] ?? null)
        || strpos($market['plan_owner'], 'market_economics:') !== 0) return $fail('plan_owner_mismatch');
    if (!$finite($market['owner_contract_version'] ?? null)
        || $market['owner_contract_version'] != 1) return $fail('contract_version_mismatch');
    // PLAN_STALE_GRACE_MS / OWNER_CONTRACT_VERSION aus market_economics.py:
    // 20 s nur für den Plan; das end_ts des aktiven Vertrags bleibt strikt.
    if (!$finite($market['valid_until_ts'] ?? null) || $market['valid_until_ts'] <= 0
        || $market['valid_until_ts'] + 20000 < $nowMs) return $fail('plan_expired');
    // Der Erzeuger liefert Phasen und Katalog. Hier gelten nur die generischen
    // Bindungs-, Struktur- und Zeitverträge, keine zweite Ladeberechnung.
    if (!empty($plan['storm_grid_charge']['active'])) return $fail('storage_override_active');
    $catalog = $market['phase_catalog'] ?? null;
    if (!is_array($catalog) || !$catalog) return $fail('market_plan_binding_invalid');
    $material = [$t['plan_id']];
    foreach ($numberKeys as $key) $material[] = sprintf('%.6F', $t[$key]);
    $binding = $t['selection_binding'] ?? null;
    if (!is_array($binding) || !is_string($binding['action'] ?? null)) return $fail('market_contract_invalid');
    foreach (['created_ts', 'start_ts', 'end_ts'] as $key)
        if (!$finite($binding[$key] ?? null)) return $fail('market_contract_invalid');
    if ($binding['created_ts'] != ($market['created_ts'] ?? null)
        || $binding['start_ts'] > $t['integration_start_ts_ms'] || $binding['end_ts'] <= $t['integration_start_ts_ms']) return $fail('market_contract_inactive');
    $contract = $market['active_contract'] ?? null;
    if ($binding['action'] === 'grid_done_hold') {
        if ($contract !== null || $done === null || $binding['start_ts'] != $t['integration_start_ts_ms']
            || $binding['end_ts'] != $t['horizon_end_ts_ms']) return $fail('market_contract_invalid');
    } elseif ($binding['action'] === 'future_grid_charge') {
        // Lokale Anzeigebindung für spätere Aufträge, kein aktiver Vertrag.
        if ($contract !== null || $binding['start_ts'] != $t['integration_start_ts_ms']
            || $binding['end_ts'] != $t['horizon_end_ts_ms']
            || ($market['consumer_policy']['storage_grid_charge'] ?? null) !== true) return $fail('market_contract_invalid');
    } elseif ($binding['action'] === 'hold_horizon') {
        $horizon = $market['forecast']['hold_horizon'] ?? null;
        if (!is_array($horizon) || ($horizon['valid'] ?? null) !== true
            || !is_array($horizon['schedule'] ?? null) || $binding['start_ts'] != $t['integration_start_ts_ms']) return $fail('market_contract_invalid');
        $ends = array_column($horizon['schedule'], 'end_ts');
        if (!in_array($binding['end_ts'], $ends, true)) return $fail('market_contract_invalid');
    } else {
        if (!is_array($contract) || ($market['active'] ?? null) !== true
            || ($contract['action'] ?? null) !== $binding['action']
            || ($contract['start_ts'] ?? null) != $binding['start_ts'] || ($contract['end_ts'] ?? null) != $binding['end_ts']
            || !is_array($contract['released_consumers'] ?? null)
            || !in_array('storage', $contract['released_consumers'], true)) return $fail('market_contract_invalid');
        if ($nowMs < $binding['start_ts'] || $nowMs >= $binding['end_ts']) return $fail('market_contract_inactive');
    }
    if ($contract !== null) {
        if (!is_array($contract) || !is_array($contract['released_consumers'] ?? null)) return $fail('market_contract_invalid');
        $consumers = $contract['released_consumers'];
        if ($consumers && array_keys($consumers) !== range(0, count($consumers)-1)) return $fail('market_contract_invalid');
        foreach ($consumers as $consumer) if (!is_string($consumer)) return $fail('market_contract_invalid');
        foreach ([[$market, ['consumer_policy', 'economics']], [$contract, ['forecast']]] as $entry)
            foreach ($entry[1] as $key)
                if (array_key_exists($key, $entry[0]) && !is_array($entry[0][$key])) return $fail('market_contract_invalid');
        $forecast = $contract['forecast'] ?? [];
        foreach (['price_action_contracts', 'grid_charge_job', 'late_fill'] as $key)
            if (array_key_exists($key, $forecast) && !is_array($forecast[$key])) return $fail('market_contract_invalid');
        foreach ($forecast['price_action_contracts'] ?? [] as $value)
            if (!is_array($value)) return $fail('market_contract_invalid');
        foreach ([[$forecast['grid_charge_job'] ?? [], 'window_end_ts'], [$forecast, 'grid_charge_target_soc_pct'],
                [$market['economics'], 'roundtrip_efficiency_pct']] as $entry)
            if (array_key_exists($entry[1], $entry[0]) && !$finite($entry[0][$entry[1]])) return $fail('market_contract_invalid');
    }
    $identity = [$t['plan_id'], $binding['action']];
    $material[] = $binding['action'];
    foreach (['created_ts', 'start_ts', 'end_ts'] as $key) {
        $value = sprintf('%.6F', $binding[$key]);
        $identity[] = $value; $material[] = $value;
    }
    $contractId = 'sha256:' . hash('sha256', implode('|', $identity));
    ksort($catalog);
    foreach ($catalog as $phase => $definition) {
        if (!is_string($phase) || !is_array($definition) || !is_string($definition['action'] ?? null)
            || (!is_string($definition['display'] ?? null) && ($definition['display'] ?? null) !== null)
            || !is_string($definition['label'] ?? null)) return $fail('market_selection_invalid');
        array_push($material, $phase, $definition['action'], $definition['display'] ?? '', $definition['label']);
    }
    $selected = $t['selected_actions'] ?? null;
    if (!is_array($selected) || !$selected || array_keys($selected) !== range(0,count($selected)-1)) return $fail('market_selection_invalid');
    $previousEnd = $t['integration_start_ts_ms'];
    foreach ($selected as $a) {
        if (!is_array($a) || !is_string($a['phase'] ?? null) || !isset($catalog[$a['phase']])
            || ($a['action'] ?? null) !== $catalog[$a['phase']]['action']
            || !is_string($a['origin'] ?? null)
            || ($a['contract_id'] ?? null) !== $contractId) return $fail('market_selection_invalid');
        foreach (['start_ts_ms', 'end_ts_ms', 'power_w'] as $key)
            if (!$finite($a[$key] ?? null)) return $fail('market_selection_invalid');
        if ($a['start_ts_ms'] < $previousEnd || $a['end_ts_ms'] <= $a['start_ts_ms']
            || $a['end_ts_ms'] > $t['horizon_end_ts_ms'] || $a['power_w'] < 0) return $fail('market_selection_invalid');
        // Das Halten nach erreichtem Ladeziel gehört wie der Regler-Halt zum Nachladen.
        $policyKey = $a['action'] === 'grid_charge' || in_array($a['origin'], ['grid_done_hold', 'grid_target_hold'], true)
            ? 'storage_grid_charge' : 'storage_hold';
        if ($a['origin'] === 'grid_done_hold' && ($a['phase'] !== 'hold' || $a['start_ts_ms'] != $t['integration_start_ts_ms']
            || $a['power_w'] != 0 || $a['end_ts_ms'] != $doneEnd)) return $fail('market_selection_invalid');
        if (($market['consumer_policy'][$policyKey] ?? null) !== true) return $fail('market_action_disabled');
        foreach (['phase', 'action', 'origin', 'contract_id'] as $key) $material[] = (string)$a[$key];
        foreach (['start_ts_ms', 'end_ts_ms', 'power_w', 'window_start_ts', 'window_end_ts', 'target_ts_ms', 'target_soc_pct'] as $key) {
            $value = $a[$key] ?? 0;
            if (!$finite($value)) return $fail('market_selection_invalid');
            $material[] = sprintf('%.6F', $value);
        }
        $previousEnd = $a['end_ts_ms'];
    }
    $baseSlots = [];
    if (!is_array($plan['slots'] ?? null)) return $fail('market_projection_slot_id_invalid');
    foreach ($plan['slots'] as $s) {
        if (!is_array($s) || !is_string($s['slot_id'] ?? null) || $s['slot_id'] === '')
            return $fail('market_projection_slot_id_invalid');
        $baseSlots[$s['slot_id']] = $s;
    }
    $slots = $t['slots'] ?? null;
    if (!is_array($slots) || !$slots || count($slots) > 600) return $fail('market_projection_endpoint_missing');
    $expected = $t['integration_start_ts_ms']; $previousSoc = $t['anchor_soc_pct'];
    foreach ($slots as $s) {
        if (!is_array($s) || !is_string($s['slot_id'] ?? null) || $s['slot_id'] === '')
            return $fail('market_projection_slot_id_invalid');
        foreach (['start_ts_ms', 'end_ts_ms', 'soc_start_pct', 'soc_end_pct', 'power_w', 'grid_charge_w', 'grid_w', 'base_power_w', 'reserve_soc_pct'] as $key)
            if (!$finite($s[$key] ?? null)) return $fail('market_projection_input_invalid');
        $base = $baseSlots[$s['slot_id']] ?? null;
        if (!$base || $s['start_ts_ms'] < $base['start_ts_ms'] || $s['end_ts_ms'] > $base['end_ts_ms']
            || $s['start_ts_ms'] !== $expected || $s['end_ts_ms'] <= $s['start_ts_ms']
            || abs($s['soc_start_pct'] - $previousSoc) > 0.001) return $fail('market_projection_continuity_invalid');
        if ($s['reserve_soc_pct'] != $reserve || $s['soc_end_pct'] < min($reserve, $s['soc_start_pct']) - 0.001
            || max($s['soc_start_pct'], $s['soc_end_pct']) > 100.001) return $fail('market_projection_reserve_invalid');
        if (!is_string($s['phase'] ?? null) || !isset($catalog[$s['phase']]) || ($s['action'] ?? null) !== $catalog[$s['phase']]['action']) return $fail('market_projection_action_invalid');
        $chosen = null;
        foreach ($selected as $a) if ($a['start_ts_ms'] <= $s['start_ts_ms'] && $s['start_ts_ms'] < $a['end_ts_ms']) $chosen = $a;
        if (($s['action'] ?? null) !== ($chosen['action'] ?? 'none')
            || ($s['phase'] ?? null) !== ($chosen['phase'] ?? 'baseline')
            || ($s['origin'] ?? null) !== ($chosen['origin'] ?? 'baseline')
            || ($s['contract_id'] ?? null) !== ($chosen['contract_id'] ?? null)
            || ($chosen && $s['end_ts_ms'] > $chosen['end_ts_ms'])) return $fail('market_projection_action_invalid');
        foreach (['slot_id', 'action', 'origin', 'contract_id', 'phase'] as $key) $material[] = (string)($s[$key] ?? '');
        foreach (['start_ts_ms', 'end_ts_ms', 'soc_start_pct', 'soc_end_pct', 'power_w', 'grid_charge_w', 'grid_w', 'base_power_w', 'reserve_soc_pct'] as $key)
            $material[] = sprintf('%.6F', $s[$key]);
        $expected = $s['end_ts_ms']; $previousSoc = $s['soc_end_pct'];
    }
    if ($expected != $t['horizon_end_ts_ms']) return $fail('market_projection_endpoint_missing');
    if (($t['trajectory_revision'] ?? null) !== 'sha256:' . hash('sha256', implode('|', $material))) return $fail('market_projection_revision_invalid');
    if (!is_array($live)) return $fail('live_soc_missing');
    $soc = array_key_exists('SOC', $live) ? $live['SOC'] : ($live['soc'] ?? null);
    if ($soc === null) return $fail('live_soc_missing');
    if (!$finite($soc)) return $fail('live_soc_invalid');
    if ($soc < 0 || $soc > 100 || ($live['RSCP_Sample_Valid'] ?? true) === false) return $fail('live_soc_invalid');
    if (!$finite($live['_ts'] ?? null)) return $fail('live_soc_timestamp_missing');
    $sampleMs = $live['_ts'] > 10000000000 ? $live['_ts'] : $live['_ts'] * 1000;
    if ($nowMs - $sampleMs > 300000 || $sampleMs > $nowMs + 1000) return $fail('live_soc_stale');
    $projected = null;
    if (abs($sampleMs - $t['anchor_ts_ms']) < 1) $projected = $t['anchor_soc_pct'];
    else foreach ($slots as $s) if ($s['start_ts_ms'] <= $sampleMs && $sampleMs <= $s['end_ts_ms']) {
        $fraction = ($sampleMs - $s['start_ts_ms']) / ($s['end_ts_ms'] - $s['start_ts_ms']);
        $projected = $s['soc_start_pct'] + ($s['soc_end_pct'] - $s['soc_start_pct']) * $fraction;
        break;
    }
    if ($projected === null) return $fail('live_soc_outside_trajectory');
    // Drei Prozentpunkte erlauben Messauflösung und kurze Prognoseabweichung.
    if (abs($soc - $projected) > 3.0) return $fail('live_soc_mismatch');
    if ($doneFreshUntil !== null) {
        $t['grid_done_hold_fresh_until_ts_ms'] = $doneFreshUntil;
        $t['grid_done_hold_refresh_until_ts_ms'] = min($t['valid_until_ts_ms'], $market['valid_until_ts']) + 20000;
    }
    $t['live_soc_check'] = ['source_ts_ms' => $sampleMs, 'actual_soc_pct' => $soc,
        'projected_soc_pct' => $projected, 'tolerance_pct' => 3.0, 'max_age_s' => 300];
    return $t;
}


// Exakte Konfigurationsschlüssel aus Fahrzeug-, Wallbox- und MQTT-Blöcken.
// Positions- und Kilometerfelder umfassen zusätzlich bekannte Altbestände.
function e3dcVehicleConfigPrivacyKind($key) {
    static $kinds = [
        'mqtt_vehicle_allowlist' => 'vehicle_list',
        'wb1_car_id' => 'vehicle', 'wb2_car_id' => 'vehicle',
        'bluelink_vin' => 'vehicle', 'bluelink_car_name' => 'vehicle',
        'car_id' => 'vehicle', 'car_name' => 'vehicle',
        'vehicle_id' => 'vehicle', 'vehicle_name' => 'vehicle', 'vin' => 'vehicle',
        'mqtt_hub_sub_soc_name' => 'vehicle', 'mqtt_hub_sub_soc_name_2' => 'vehicle',
        'mqtt_hub_sub_soc_topic' => 'vehicle_topic', 'mqtt_hub_sub_soc_topic_2' => 'vehicle_topic',
        'wb_topic' => 'vehicle_topic', 'wb2_topic' => 'vehicle_topic',
        'wb1_topic_prefix' => 'vehicle_topic', 'wb2_topic_prefix' => 'vehicle_topic',
        'car_lat' => 'private', 'car_lon' => 'private', 'car_lng' => 'private',
        'car_long' => 'private', 'car_latitude' => 'private', 'car_longitude' => 'private',
        'vehicle_lat' => 'private', 'vehicle_lon' => 'private', 'vehicle_lng' => 'private',
        'vehicle_latitude' => 'private', 'vehicle_longitude' => 'private',
        'latitude' => 'private', 'longitude' => 'private', 'hoehe' => 'private', 'laenge' => 'private',
        'car_odometer' => 'private', 'car_mileage' => 'private', 'car_kilometerstand' => 'private',
        'vehicle_odometer' => 'private', 'vehicle_mileage' => 'private',
        'vehicle_kilometerstand' => 'private',
        'odometer' => 'private', 'mileage' => 'private', 'kilometerstand' => 'private',
    ];
    return $kinds[strtolower((string)$key)] ?? null;
}

