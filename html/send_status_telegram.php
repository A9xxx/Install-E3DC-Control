<?php
require_once __DIR__ . '/helpers.php';

function e3dcSendTelegramTestMessage(array $config) {
    $deviceName = trim((string)($config['telegram_device_name'] ?? 'E3DC-Control'));
    $message = '✅ Telegram-Test von ' . ($deviceName !== '' ? $deviceName : 'E3DC-Control')
        . ' (' . date('d.m.Y H:i:s') . ')';
    return e3dcSendTelegramPlainMessage($config, $message, 'Testnachricht');
}

function e3dcSendTelegramPlainMessage(array $config, string $message, string $kind = 'Systemwarnung') {
    $token = trim((string)($config['telegram_token'] ?? ''));
    $chatIdRaw = trim((string)($config['telegram_chat_id'] ?? ''));
    if ($token === '' || $chatIdRaw === '') {
        return [
            'success' => false,
            'message' => 'Telegram Bot Token und Chat ID müssen ausgefüllt sein.',
        ];
    }
    if (!function_exists('curl_init')) {
        return [
            'success' => false,
            'message' => 'Die PHP-cURL-Erweiterung für Telegram ist nicht verfügbar.',
            'retryable' => true,
        ];
    }

    $chatIds = array_values(array_filter(array_map('trim', explode(',', $chatIdRaw)), static function($chatId) {
        return $chatId !== '';
    }));
    if ($chatIds === [] || count($chatIds) > 20) {
        return [
            'success' => false,
            'message' => 'Es muss mindestens eine und höchstens 20 Chat IDs geben.',
        ];
    }

    $url = 'https://api.telegram.org/bot' . $token . '/sendMessage';
    $sent = 0;
    foreach ($chatIds as $chatId) {
        $handle = curl_init();
        if ($handle === false) {
            return ['success' => false, 'message' => 'Telegram ist derzeit nicht erreichbar.', 'retryable' => $sent === 0];
        }
        curl_setopt($handle, CURLOPT_URL, $url);
        curl_setopt($handle, CURLOPT_POST, true);
        curl_setopt($handle, CURLOPT_POSTFIELDS, http_build_query([
            'chat_id' => $chatId,
            'text' => $message,
        ]));
        curl_setopt($handle, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($handle, CURLOPT_CONNECTTIMEOUT, 5);
        curl_setopt($handle, CURLOPT_TIMEOUT, 10);
        if (defined('CURLOPT_PROTOCOLS') && defined('CURLPROTO_HTTPS')) {
            curl_setopt($handle, CURLOPT_PROTOCOLS, CURLPROTO_HTTPS);
        }
        $response = curl_exec($handle);
        $curlError = curl_errno($handle);
        $httpStatus = (int)curl_getinfo($handle, CURLINFO_HTTP_CODE);
        curl_close($handle);
        $payload = is_string($response) ? json_decode($response, true) : null;
        if ($curlError !== 0 || $httpStatus < 200 || $httpStatus >= 300 || !is_array($payload) || ($payload['ok'] ?? false) !== true) {
            // Ein Verbindungsabbruch nach der Übergabe kann trotz fehlender Antwort zugestellt worden sein.
            $beforeSend = $curlError !== 0 && in_array($curlError, [
                CURLE_COULDNT_RESOLVE_PROXY, CURLE_COULDNT_RESOLVE_HOST, CURLE_COULDNT_CONNECT,
            ], true);
            $rejected = $curlError === 0 && $httpStatus >= 400 && $httpStatus < 500
                && ($payload['ok'] ?? null) === false;
            return [
                'success' => false,
                'retryable' => $sent === 0 && ($beforeSend || $rejected),
                'message' => $curlError !== 0
                    ? 'Telegram ist derzeit nicht erreichbar.'
                    : 'Telegram hat die ' . $kind . ' abgelehnt (HTTP ' . ($httpStatus > 0 ? $httpStatus : 502) . ').',
            ];
        }
        $sent++;
    }

    return [
        'success' => true,
        'count' => $sent,
        'message' => $sent === 1
            ? 'Telegram-' . $kind . ' wurde bestätigt.'
            : $sent . ' Telegram-' . $kind . 'en wurden bestätigt.',
    ];
}

$telegramScript = realpath((string)($_SERVER['SCRIPT_FILENAME'] ?? ''));
if ($telegramScript === false || $telegramScript !== realpath(__FILE__)) {
    return;
}

if (PHP_SAPI !== 'cli') {
    requireWebAuth(true);
    if (strtoupper((string)($_SERVER['REQUEST_METHOD'] ?? 'GET')) !== 'POST') {
        http_response_code(405);
        header('Allow: POST');
        exit('Telegram-Versand ist nur als bestätigte POST-Aktion zulässig.');
    }
    e3dcRequireCsrfToken(true);
}

if (PHP_SAPI === 'cli' && ($argv[1] ?? '') === '--ha-contact-loss') {
    $loaded = loadE3dcConfig();
    $config = $loaded['config'] ?? [];
    $message = $argv[2] ?? '';
    $channel = $argv[3] ?? 'all';
    if ($message === '' || !in_array($channel, ['all', 'push', 'telegram'], true)) {
        exit(1);
    }
    if (isset($loaded['error'])) {
        exit(82);
    }
    $delivered = true;
    $retryPush = $retryTelegram = false;
    if ($channel !== 'telegram' && !empty($config['push_vapid_private'])
        && e3dcPushSystemWarningsEnabled($config['push_notify_warnings'] ?? null)) {
        $python = e3dcGetTrustedPythonInterpreter();
        $script = dirname(__DIR__) . '/Installer/send_push.py';
        if ($python === null || !is_file($script)) {
            $delivered = false;
            $retryPush = true;
        } else {
            $result = e3dcRunArgvProcess([$python, $script, 'E3DC-Control', $message, '--url', '/']);
            if ($result['exit_code'] === 0) {
                $push = json_decode(trim($result['stdout']), true);
                $delivered = ($push['success'] ?? false) === true || ($push['configured'] ?? true) === false;
                $retryPush = !$delivered && ($push['retryable'] ?? false) === true;
            } else {
                $delivered = false;
            }
        }
    }
    if ($channel !== 'push' && trim((string)($config['telegram_token'] ?? '')) !== '' && trim((string)($config['telegram_chat_id'] ?? '')) !== '') {
        $telegram = e3dcSendTelegramPlainMessage($config, $message);
        $delivered = $telegram['success'] && $delivered;
        $retryTelegram = $telegram['retryable'] ?? false;
    }
    // Der HA-Manager wiederholt ausschließlich ausdrücklich als ungesendet gemeldete Kanäle.
    if ($retryPush) {
        exit($retryTelegram ? 82 : 80);
    }
    exit($retryTelegram ? 81 : ($delivered ? 0 : 1));
}

$paths = getInstallPaths();
$confRes = loadE3dcConfig();
$config = $confRes['config'] ?? [];

$token = $config['telegram_token'] ?? '';
$chat_id = $config['telegram_chat_id'] ?? '';
$deviceName = $config['telegram_device_name'] ?? 'E3DC-Control';

if (empty($token) || empty($chat_id)) {
    exit(0);
}

// SLAVE-BUG FIX: Nichts senden, wenn wir im Standby-Modus sind!
$ha_mode = strtolower($config['ha_mode'] ?? 'off');
if ($ha_mode === 'slave') {
    $haFile = '/var/www/html/ramdisk/ha_status.json';
    if (file_exists($haFile)) {
        $haData = @json_decode(file_get_contents($haFile), true);
        if ($haData && isset($haData['state']) && $haData['state'] !== 'failover') {
            exit(0);
        }
    }
}

// Holen von Temperatur und Uptime
$uptime = @exec('uptime -p');
if (!$uptime) {
    if (file_exists('/proc/uptime')) {
        $uptime_seconds = (int)floatval(file_get_contents('/proc/uptime'));
        $uptime = "up " . floor($uptime_seconds / 3600) . " hours";
    } else {
         $uptime = "N/A";
    }
}

$temp = '';
if (file_exists('/sys/class/thermal/thermal_zone0/temp')) {
    $raw = @file_get_contents('/sys/class/thermal/thermal_zone0/temp');
    if ($raw && is_numeric(trim($raw))) {
        $temp = sprintf("%.1f°C", trim($raw) / 1000);
    }
}
if (empty($temp)) {
    $temp = @exec('vcgencmd measure_temp 2>/dev/null | cut -d\'=\' -f2');
}
if (empty($temp)) {
    $temp = "N/A";
}

$ip_addr = @exec('hostname -I | cut -d\' \' -f1');
if (empty($ip_addr)) {
    $ip_addr = "N/A";
}

// Wurde als reiner Test aufgerufen (via Test-Button)
$isTest = isset($argv[1]) && $argv[1] === 'test';
$isBoot = isset($argv[1]) && $argv[1] === 'boot';

if ($isTest) {
    $msg = "✅ *Testnachricht gesendet:*\n";
} elseif ($isBoot) {
    // --- SPAM-SCHUTZ: Erst beim echten System-Boot benachrichtigen ---
    // Der Kernel vergibt je Rechnerstart eine neue Kennung. Ein Neustart von Dienst oder
    // Container behält sie; gemerkt wird sie erst nach bestätigtem Versand.
    $boot_file = '/var/www/html/data/last_system_boot_uptime.txt';
    $boot_id = trim((string)@file_get_contents('/proc/sys/kernel/random/boot_id'));
    $last_boot = file_exists($boot_file) ? trim((string)@file_get_contents($boot_file)) : '';
    if ($boot_id === '' || $last_boot === $boot_id) {
        exit("Spam-Schutz: kein neuer Rechnerstart erkannt. Keine Nachricht gesendet.\n");
    }
    // Frühere Versionen merkten sich hier die Laufzeit in Sekunden: einmalig übernehmen.
    if (is_numeric($last_boot) && (float)@file_get_contents('/proc/uptime') > (float)$last_boot) {
        @file_put_contents($boot_file, $boot_id);
        exit("Spam-Schutz: Kennung des Rechnerstarts übernommen. Keine Nachricht gesendet.\n");
    }
    $msg = "✅ *System gestartet:*\n";
} else {
    $msg = "✅ *Täglicher Statusbericht:*\n";
}


// HA-Status abrufen
$haFile = '/var/www/html/ramdisk/ha_status.json';
$haInfo = "";
if (file_exists($haFile)) {
    $haData = @json_decode(file_get_contents($haFile), true);
    if ($haData) {
        $haMode = strtolower($haData['mode'] ?? 'off');
        $haState = strtolower($haData['state'] ?? 'unknown');
        $peerOnline = $haData['peer_online'] ?? false;
        
        if ($haMode === 'master') {
            $haInfo = "🛡 *HA-Cluster:* Master aktiv\n";
            $haInfo .= $peerOnline ? "✅ Backup-System bereit\n" : "⚠️ Backup-System OFFLINE\n";
        } elseif ($haMode === 'slave' && $haState === 'failover') {
            $haInfo = "🚨 *HA-Cluster:* SLAVE AKTIV (FAILOVER)\n";
            $haInfo .= "⚠️ Master-System OFFLINE!\n";
        }
    }
}

$msg .= "ℹ️ *" . $deviceName . " Online*\n\n";
$msg .= "📍 *IP:* " . $ip_addr . "\n";
$msg .= "⏱ *Laufzeit:* " . $uptime . "\n";
$msg .= "🌡 *Temp:* " . $temp . "\n";
if ($haInfo) {
    $msg .= "\n" . $haInfo;
}


$url = "https://api.telegram.org/bot" . $token . "/sendMessage";

$delivered = false;
$chat_ids = array_map('trim', explode(',', $chat_id));
foreach ($chat_ids as $cid) {
    if (empty($cid)) continue;
    $postData = ['chat_id' => $cid, 'text' => $msg, 'parse_mode' => 'Markdown'];
    $ch = curl_init();
    curl_setopt($ch, CURLOPT_URL, $url);
    curl_setopt($ch, CURLOPT_POST, 1);
    curl_setopt($ch, CURLOPT_POSTFIELDS, http_build_query($postData));
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, 10);
    $response = curl_exec($ch);
    curl_close($ch);
    $payload = is_string($response) ? json_decode($response, true) : null;
    $delivered = $delivered || (is_array($payload) && ($payload['ok'] ?? false) === true);
}
if ($isBoot) {
    if (!$delivered) {
        fwrite(STDERR, "Telegram hat die Startmeldung nicht bestätigt.\n");
        exit(1);
    }
    if (@file_put_contents($boot_file, $boot_id) === false) {
        fwrite(STDERR, "Die Kennung des Rechnerstarts konnte nicht gespeichert werden.\n");
        exit(1);
    }
}
?>
