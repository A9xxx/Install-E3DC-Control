<?php
/**
 * pv_snow_switch.php - Schneeschalter je Dachfläche (Seite „PV Strings“, mobile Prognoseansicht).
 *
 * GET liefert den Zustand und ändert nichts. POST schreibt den Nutzerwunsch (Ein oder Aus), mit derselben
 * Anmeldung und demselben CSRF-Schutz wie die übrigen Schalter der Oberfläche. Geschrieben wird ausschließlich
 * /var/www/html/data/pv_snow_switches.json. Ob ein Schalter wirkt, wann er spätestens endet und warum er
 * beendet ist, rechnet allein der Prognosedienst; er veröffentlicht das in pv_forecast_meta.json. Diese Datei
 * zeigt es nur an und meldet, solange der Dienst einen neuen Wunsch noch nicht übernommen hat.
 */
if (session_status() === PHP_SESSION_NONE) session_start();
require_once __DIR__ . '/helpers.php';
header('Content-Type: application/json; charset=utf-8');

const PV_SNOW_SWITCH_FILE = '/var/www/html/data/pv_snow_switches.json';
const PV_SNOW_END_FILE = '/var/www/html/data/pv_snow_switch_end.json';
const PV_SNOW_META_FILE = '/var/www/html/ramdisk/pv_forecast_meta.json';

function pvSnowReadJson($path, $maxBytes = 65536) {
    $raw = e3dcReadRegularFileBound($path, $maxBytes);
    $data = is_string($raw) ? json_decode($raw, true) : null;
    return is_array($data) ? $data : [];
}

function pvSnowSwitches() {
    $data = pvSnowReadJson(PV_SNOW_SWITCH_FILE);
    return (($data['schema'] ?? '') === 'pv_snow_switches_v1' && is_array($data['switches'] ?? null))
        ? $data['switches'] : [];
}

/** Veröffentlichter Stand des Prognosedienstes: welche Schalter es gibt und ihr Zustand. */
function pvSnowPublished() {
    $meta = pvSnowReadJson(PV_SNOW_META_FILE, 8388608);
    $status = $meta['pv_snow_switches'] ?? null;
    if (!is_array($status) || ($status['schema'] ?? '') !== 'pv_snow_switch_status_v1' || !is_array($status['layout'] ?? null)) {
        return ['layout' => [], 'state' => []];
    }
    return ['layout' => $status['layout'], 'state' => is_array($status['state'] ?? null) ? $status['state'] : []];
}

function pvSnowLabel($id, $definition) {
    if (is_string($definition['label'] ?? null) && $definition['label'] !== '') return $definition['label'];
    if ($id === 'e3dc') return 'Schnee auf dem E3DC';
    if ($id === 'ext') return 'Schnee auf dem Zusatzwechselrichter';
    return preg_match('/^fc[1-4]$/D', $id) ? 'Schnee auf Dachfläche ' . strtoupper($id) : 'Schneeschalter';
}

function pvSnowNumber($value) {
    return is_numeric($value) ? (int)$value : null;
}

function pvSnowStoredOn($wish, $end, $now) {
    $start = pvSnowNumber($wish['start_ts'] ?? null);
    $activation = $wish['activation_id'] ?? null;
    return ($wish['state'] ?? '') === 'on' && is_string($activation) && trim($activation) !== ''
        && $start !== null && $start <= $now + 300 && $now < $start + 72 * 3600
        && $activation !== ($end['activation_id'] ?? null);
}

function pvSnowWishMatches($wish, $definition) {
    return is_array($definition) && (!isset($definition['roof_identity'])
        || $definition['roof_identity'] === ($wish['roof_identity'] ?? null));
}

function pvSnowEnds() {
    $data = pvSnowReadJson(PV_SNOW_END_FILE);
    return (($data['schema'] ?? '') === 'pv_snow_switch_end_v1' && is_array($data['ends'] ?? null))
        ? $data['ends'] : [];
}

function pvSnowStatus() {
    $published = pvSnowPublished();
    $switches = pvSnowSwitches();
    $ends = pvSnowEnds();
    $now = time();
    $rows = [];
    foreach (array_keys($published['layout'] + $switches) as $id) {
        $id = (string)$id;
        $definition = $published['layout'][$id] ?? null;
        $wish = is_array($switches[$id] ?? null) ? $switches[$id] : [];
        $state = is_array($published['state'][$id] ?? null) ? $published['state'][$id] : [];
        $offOnly = !pvSnowWishMatches($wish, $definition) && pvSnowStoredOn($wish, $ends[$id] ?? [], $now);
        if (!is_array($definition) && !$offOnly) continue;
        if ($offOnly) {
            // „Schneemeldung beenden“ bleibt bei fehlendem oder geändertem Layout verfügbar.
            $definition = [];
            if (($state['activation_id'] ?? null) !== $wish['activation_id']) $state = [];
        } elseif (!pvSnowWishMatches($wish, $definition)) {
            $wish = [];
            $state = [];
        }
        $wishState = ($wish['state'] ?? '') === 'on' ? 'on' : (($wish['state'] ?? '') === 'off' ? 'off' : null);
        $wishActivation = is_string($wish['activation_id'] ?? null) ? $wish['activation_id'] : null;
        $pending = $wishState !== ($state['wish_state'] ?? null) || $wishActivation !== ($state['activation_id'] ?? null);
        $active = ($state['active'] ?? false) === true;
        $rows[] = [
            'id' => $id,
            'label' => pvSnowLabel($id, $definition),
            'roofs' => array_values(array_map('strval', is_array($definition['roofs'] ?? null) ? $definition['roofs'] : [])),
            'roof_labels' => is_array($definition['roof_labels'] ?? null)
                ? array_values(array_filter($definition['roof_labels'], 'is_string')) : [],
            'source' => (($definition['source'] ?? '') === 'ext') ? 'ext' : 'e3dc',
            'strings' => is_array($definition['strings'] ?? null) ? array_values(array_map('intval', $definition['strings'])) : null,
            'power_end' => !$offOnly && ($wishState !== 'on' || ($wish['end_policy'] ?? '') === 'quarter_hour'),
            'wish' => $wishState ?? 'off',
            'pending' => $pending,
            'active' => $active,
            'start_ts' => pvSnowNumber($state['start_ts'] ?? ($offOnly ? ($wish['start_ts'] ?? null) : null)),
            'latest_end_ts' => pvSnowNumber($state['expires_ts'] ?? null),
            'end_ts' => pvSnowNumber($state['end_ts'] ?? null),
            'end_reason' => is_string($state['end_reason'] ?? null) ? $state['end_reason'] : null,
            'end_text' => is_string($state['end_text'] ?? null) ? $state['end_text'] : null,
        ];
    }
    return ['ok' => true, 'forecast_ready' => !empty($published['layout']), 'switches' => $rows];
}

function pvSnowRespond($payload, $code = 200) {
    http_response_code($code);
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

if (strtoupper((string)($_SERVER['REQUEST_METHOD'] ?? 'GET')) !== 'POST') {
    // Lesen ändert nichts; Schalten ist nur per POST möglich.
    requireDashboardReadAuth(true);
    pvSnowRespond(pvSnowStatus());
}

e3dcRequirePostMutation(true);
$id = $_POST['switch'] ?? '';
$action = $_POST['action'] ?? '';
if (!is_string($id) || $id === '' || !in_array($action, ['on', 'off'], true)) {
    pvSnowRespond(['ok' => false, 'msg' => 'Unbekannter Schalter oder unbekannte Aktion.'], 400);
}
$published = pvSnowPublished();
$switches = pvSnowSwitches();
$definition = $published['layout'][$id] ?? null;
$stored = is_array($switches[$id] ?? null) ? $switches[$id] : [];
$now = time();
if ($action === 'on') {
    $matches = pvSnowWishMatches($stored, $definition);
    $ends = pvSnowEnds();
    $end = $ends[$id] ?? [];
    if (!is_array($definition) || (!$matches && pvSnowStoredOn($stored, $end, $now))) {
        pvSnowRespond(['ok' => false, 'msg' => 'Diesen Schneeschalter gibt es für die eingerichteten Dachflächen nicht.'], 409);
    }
    $identity = isset($definition['roof_identity']) ? ['roof_identity' => $definition['roof_identity']] : [];
    if (!$matches || !pvSnowStoredOn($stored, $end, $now)) {
        $switches[$id] = [
            'state' => 'on', 'start_ts' => $now, 'activation_id' => bin2hex(random_bytes(8)),
            'end_policy' => 'quarter_hour',
        ] + $identity;
    }
} elseif (($stored['state'] ?? '') === 'on') {
    $switches[$id] = array_replace($stored, ['state' => 'off', 'off_ts' => $now]);
} elseif (!is_array($definition)) {
    pvSnowRespond(['ok' => false, 'msg' => 'Diesen Schneeschalter gibt es für die eingerichteten Dachflächen nicht.'], 409);
}

$encoded = json_encode(['schema' => 'pv_snow_switches_v1', 'switches' => $switches], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
$written = is_string($encoded)
    ? e3dcPublishRuntimeCommandFile(PV_SNOW_SWITCH_FILE, $encoded . "\n", 0664, '.pv_snow_switches.')
    : ['success' => false, 'message' => 'Der Schneeschalter konnte nicht kodiert werden.'];
if (empty($written['success'])) {
    pvSnowRespond(['ok' => false, 'msg' => (string)($written['message'] ?? 'Der Schneeschalter konnte nicht gespeichert werden.')], 500);
}
$status = pvSnowStatus();
$label = pvSnowLabel($id, $definition ?? []);
$status['msg'] = $action === 'on'
    ? 'Schnee gemeldet für „' . $label . '“. Die Prognose rechnet dafür innerhalb einer Minute mit 0.'
    : 'Schneemeldung beendet für „' . $label . '“. Die Prognose rechnet dafür innerhalb einer Minute wieder mit den Wettermodellen.';
pvSnowRespond($status);
