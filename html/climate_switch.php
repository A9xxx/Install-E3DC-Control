<?php
/**
 * climate_switch.php - Wahl, Bedienung von Hand und Einstellungen je Innengerät (Klima-Seite).
 *
 * Nur POST, mit derselben Anmeldung und demselben CSRF-Schutz wie die übrigen Schalter der Oberfläche.
 * Geschrieben wird ausschließlich /var/www/html/data/climate_choice.json. Ob und wie die Wahl wirkt,
 * entscheidet allein der Klimadienst; an die Klimaanlage geht von hier nichts.
 */
if (session_status() === PHP_SESSION_NONE) session_start();
require_once __DIR__ . '/helpers.php';
header('Content-Type: application/json; charset=utf-8');

const CLIMATE_CHOICE_FILE = '/var/www/html/data/climate_choice.json';
const CLIMATE_CONTROL_FILE = '/var/www/html/ramdisk/climate_control.json';

function climateSwitchReadJson($path) {
    $raw = e3dcReadRegularFileBound($path, 1048576);
    $data = is_string($raw) ? json_decode($raw, true) : null;
    return is_array($data) ? $data : [];
}

/** Prüft die Einstellungen eines Innengeräts; ein Text statt der Werte nennt den Fehler. */
function climateSwitchSettings($post) {
    $values = [];
    foreach (['heat_c', 'cool_c', 'quiet_from', 'quiet_to', 'quiet_mode', 'outdoor'] as $field) {
        $values[$field] = is_string($post[$field] ?? null) ? trim($post[$field]) : '';
    }
    foreach (['heat_c', 'cool_c'] as $field) {
        $number = filter_var($values[$field], FILTER_VALIDATE_INT, ['options' => ['min_range' => 18, 'max_range' => 26]]);
        if ($number === false) return 'Temperaturen sind ganze Zahlen von 18 bis 26 °C.';
        $values[$field] = $number;
    }
    if ($values['heat_c'] > 25) return '„Heizen bis“ geht bis 25 °C.';
    foreach (['quiet_from', 'quiet_to'] as $field) {
        if (!preg_match('/^([01]\d|2[0-3]):[0-5]\d$/D', $values[$field])) return 'Die Ruhezeit braucht zwei Uhrzeiten.';
    }
    if (!in_array($values['quiet_mode'], ['off', 'quiet_eco', 'day'], true)) return 'Unbekannte Auswahl für die Ruhezeit.';
    if ($values['quiet_from'] === $values['quiet_to'] && $values['quiet_mode'] !== 'day') {
        return 'Beginn und Ende der Ruhezeit sind gleich. Ohne Ruhezeit „Wie am Tag“ wählen.';
    }
    if (!in_array($values['outdoor'], ['', '1', '2', '3'], true)) return 'Unbekanntes Außengerät.';
    return $values;
}

/** Prüft die Bedienung im Fenster: nur geänderte Werte, beim Einschalten immer Betriebsart und Temperatur. */
function climateSwitchHand($post) {
    $command = ($post['start'] ?? '') === '1' ? ['status' => 'ON'] : [];
    $words = ['mode' => ['HEAT', 'COOL'], 'fan' => ['AUTO', 'QUIET', 'LOW', 'MEDIUM_LOW', 'MEDIUM', 'MEDIUM_HIGH', 'HIGH'],
        'merit_a' => ['OFF', 'ECO', 'HIGH_POWER']];
    foreach ($words as $field => $allowed) {
        if (!isset($post[$field])) continue;
        if (!in_array($post[$field], $allowed, true)) return 'Unbekannte Auswahl.';
        $command[$field] = $post[$field];
    }
    if (isset($post['target_temp_c'])) {
        $number = filter_var($post['target_temp_c'], FILTER_VALIDATE_INT, ['options' => ['min_range' => 18, 'max_range' => 26]]);
        if ($number === false) return 'Die Temperatur ist eine ganze Zahl von 18 bis 26 °C.';
        $command['target_temp_c'] = $number;
    }
    if (isset($command['status']) && !isset($command['mode'], $command['target_temp_c'])) {
        return 'Zum Einschalten fehlen Betriebsart oder Temperatur.';
    }
    if (isset($post['hours']) && !in_array($post['hours'], ['0', '1', '2', '4', '8'], true)) return 'Unbekannte Laufzeit.';
    return $command || isset($post['hours']) ? $command : 'Es wurde nichts geändert.';
}

function climateSwitchRespond($payload, $code = 200) {
    http_response_code($code);
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

e3dcRequirePostMutation(true);
$unit = $_POST['unit'] ?? '';
$choice = $_POST['choice'] ?? '';
if (!is_string($unit) || $unit === '' || !in_array($choice, ['automatic', 'manual', 'off', 'settings', 'hand'], true)) {
    climateSwitchRespond(['ok' => false, 'msg' => 'Unbekanntes Innengerät oder unbekannte Auswahl.'], 400);
}
$stored = climateSwitchReadJson(CLIMATE_CHOICE_FILE);
$units = ($stored['schema'] ?? '') === 'climate_choice_v1' && is_array($stored['units'] ?? null) ? $stored['units'] : [];
$name = null;
$offLater = '';
$shown = [];
$automation = (array)(climateSwitchReadJson(CLIMATE_CONTROL_FILE)['automation'] ?? []);
foreach ((array)($automation['units'] ?? []) as $row) {
    if (is_array($row) && (string)($row['id'] ?? '') === $unit) {
        $name = (string)($row['name'] ?? $unit);
        $shown = $row;
        // Ohne frische Meldung folgt das Aus später, bei einem Gerät ohne eigenen Lauf nur binnen elf Minuten.
        if (($row['connected'] ?? true) === false) {
            $offLater = !empty($row['own_run'])
                ? 'schaltet das Gerät aus, sobald Toshiba wieder verbunden ist; bis dahin bitte'
                : 'schaltet das Gerät nur aus, wenn Toshiba in den nächsten elf Minuten wieder verbunden ist; bitte';
        }
    }
}
if ($name === null && !($choice === 'manual' && isset($units[$unit]))) {
    climateSwitchRespond(['ok' => false, 'msg' => 'Dieses Innengerät meldet der Klimadienst derzeit nicht.'], 409);
}
$entry = is_array($units[$unit] ?? null) ? $units[$unit] : [];
// Eine Wahl aus der reinen Anzeige schaltet später nichts: Der Klimadienst verlangt dann einen neuen Klick.
$live = !empty($automation['sending']) && ($automation['mode'] ?? '') === 'control';
if (in_array($choice, ['off', 'hand'], true) && !$live) {
    climateSwitchRespond(['ok' => false, 'msg' => 'Dafür muss „Klimasteuerung“ im Config-Editor auf „Steuern“ stehen.'], 409);
}
$handTs = null;
if ($choice === 'hand') {
    $command = climateSwitchHand($_POST);
    if (is_string($command)) climateSwitchRespond(['ok' => false, 'msg' => $command], 400);
    // Nach einem Ausschalten am Gerät ruht die Automatik; dann gilt die Bedienung wie bei „Beobachten“.
    $paused = ($shown['control'] ?? '') === 'manual' && (int)($shown['since_ts'] ?? 0) >= (int)($entry['ts'] ?? 0);
    $automatic = ($entry['choice'] ?? '') === 'automatic' && !empty($entry['live']) && !$paused;
    $start = isset($command['status']);
    // Eine abgelaufene Laufzeit ist ein Aus, das der Klimadienst noch sendet oder nachholt.
    $timer = (int)($entry['until_ts'] ?? 0);
    $ended = $timer > 0 && $timer <= time() && (($entry['choice'] ?? '') === 'manual'
        || ($automatic && (int)($shown['until_ts'] ?? 0) === $timer)) ? $timer : null;
    $offTs = $ended ?? (($entry['choice'] ?? '') === 'off' ? (int)($entry['ts'] ?? 0) : null);
    // Ein gerade gewähltes Aus gilt, bis es bestätigt ist; nur ein neues Einschalten hebt es auf.
    if ($offTs !== null && !$start && (!empty($shown['own_run']) || time() - $offTs < 180 || ($ended !== null && empty($shown['connected'])))) {
        climateSwitchRespond(['ok' => false, 'msg' => 'Das Gerät wird gerade ausgeschaltet.'], 409);
    }
    if ($automatic && !$start && !empty($shown['own_run']) && ($_POST['hours'] ?? '0') !== '0') {
        climateSwitchRespond(['ok' => false, 'msg' => 'Dieses Gerät läuft mit der Automatik. Sie schaltet es selbst aus.'], 409);
    }
    if (!$automatic) $entry = array_merge($entry, ['choice' => 'manual', 'ts' => time(), 'live' => true]);
    if ($command) {
        $handTs = round(microtime(true), 3);
        // Eine noch nicht gesendete Eingabe geht mit der neuen zusammen in einem Befehl hinaus.
        $open = (array)($entry['hand'] ?? []);
        $done = (float)($shown['hand']['ts'] ?? 0) >= (float)($open['ts'] ?? 0) && ($shown['hand']['state'] ?? '') !== 'waiting';
        if (!$done && $handTs - (float)($open['ts'] ?? 0) < 120) $command += (array)($open['command'] ?? []);
        $entry['hand'] = ['ts' => $handTs, 'command' => $command];
    }
    if ($start || isset($_POST['hours']) || (int)($entry['until_ts'] ?? 0) <= time()) unset($entry['until_ts']);
    if (($_POST['hours'] ?? '0') !== '0') $entry['until_ts'] = time() + 3600 * (int)$_POST['hours'];
    $units[$unit] = $entry;
} elseif ($choice === 'settings') {
    $settings = climateSwitchSettings($_POST);
    if (is_string($settings)) climateSwitchRespond(['ok' => false, 'msg' => $settings], 400);
    // Der Zeitpunkt gilt der Temperatur: Nur eine geänderte ersetzt den am Gerät gewählten Wert.
    $old = (array)($entry['settings'] ?? []) + ['heat_c' => 21, 'cool_c' => 24, 'ts' => 0];
    $same = [(int)$old['heat_c'], (int)$old['cool_c']] === [$settings['heat_c'], $settings['cool_c']];
    $units[$unit] = array_merge($entry, ['settings' => $settings + ['ts' => $same ? $old['ts'] : time()]]);
} else {
    unset($entry['hand'], $entry['until_ts']);  // Die neue Wahl ersetzt eine offene Bedienung und ihre Laufzeit.
    $units[$unit] = array_merge($entry, ['choice' => $choice, 'ts' => time(), 'live' => $live]);
}
$encoded = json_encode(['schema' => 'climate_choice_v1', 'units' => $units], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
$written = is_string($encoded)
    ? e3dcPublishRuntimeCommandFile(CLIMATE_CHOICE_FILE, $encoded . "\n", 0664, '.climate_choice.')
    : ['success' => false];
if (empty($written['success'])) {
    climateSwitchRespond(['ok' => false, 'msg' => (string)($written['message'] ?? 'Die Auswahl konnte nicht gespeichert werden.')], 500);
}
$label = '„' . ($name ?? $unit) . '“';
climateSwitchRespond(['ok' => true, 'hand_ts' => $handTs, 'msg' => [
    'automatic' => $label . ' steht auf „Automatik“. Der Klimadienst übernimmt das mit der nächsten Meldung von Toshiba, meist nach ein bis zwei Minuten. Lehnt Toshiba Anfragen gerade ab, dauert es bis zum Ende der Wartezeit.',
    'manual' => $label . ' steht auf „Beobachten“. E3DC-Control ändert dort von selbst nichts.',
    'off' => $offLater === '' ? $label . ' wird ausgeschaltet und steht danach auf „Beobachten“.'
        : $label . ' steht auf „Beobachten“. E3DC-Control ' . $offLater . ' in der Toshiba-App oder mit der Fernbedienung ausschalten.',
    'hand' => 'Änderung für ' . $label . ' übernommen.',
    'settings' => 'Einstellungen für ' . $label . ' gespeichert. Sie gelten ab sofort.',
][$choice]]);
