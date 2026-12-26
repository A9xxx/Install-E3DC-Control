<?php
/** Gemeinsame Saisonanzeige aus der Regelung oder denselben Temperaturquellen. */
function e3dcWpSeasonNumber($value): ?float
{
    if (is_bool($value) || $value === null || $value === '' || !is_numeric($value)) return null;
    $number = (float)$value;
    return is_finite($number) ? $number : null;
}

/** Stand des eigenen Außenfühlers aus den Live-Daten; null ohne eingerichteten Fühler. */
function e3dcOutdoorSensor(string $path = '/var/www/html/ramdisk/live_data_py.json', ?int $now = null): ?array
{
    $live = is_file($path) ? json_decode((string)@file_get_contents($path), true) : null;
    $block = is_array($live) ? ($live['outdoor_sensor'] ?? null) : null;
    if (!is_array($block)) return null;
    $value = e3dcWpSeasonNumber($block['value_c'] ?? null);
    $mean = e3dcWpSeasonNumber($block['mean_c'] ?? null);
    $ts = e3dcWpSeasonNumber($block['ts'] ?? null);
    $age = $ts === null ? null : ($now ?? time()) - $ts;
    $fresh = $age !== null && $age >= -1 && $age <= (e3dcWpSeasonNumber($block['max_age_s'] ?? null) ?? 0);
    $valid = ($block['valid'] ?? null) === true && $value !== null && $mean !== null && $fresh;
    $reasons = [
        'no_address' => 'IP-Adresse des Fühlers fehlt oder ist ungültig',
        'no_sample_yet' => 'noch kein Messwert',
        'unreachable' => 'Shelly nicht erreichbar',
        'timeout' => 'Shelly antwortet nicht',
        'auth_required' => 'Shelly verlangt ein Passwort',
        'no_sensor' => 'Shelly meldet keinen Außenfühler',
        'invalid_value' => 'Fühler liefert keinen brauchbaren Wert',
        'mqtt_off' => 'Empfang von Messwerten über MQTT ist ausgeschaltet',
        'mqtt_missing' => 'noch kein neuer Wert über MQTT',
        'stale' => 'letzter Messwert ist zu alt',
    ];
    $reason = $valid ? '' : ($reasons[(string)($block['error'] ?? '')] ?? $reasons['stale']);
    return ['valid' => $valid, 'value_c' => $valid ? $value : null, 'mean_c' => $valid ? $mean : null, 'reason' => $reason,
        'text' => $valid ? 'Quelle: eigener Fühler' : 'Quelle: Wärmepumpe (eigener Fühler: ' . $reason . ')'];
}

/** Setzt die Werte des gültigen eigenen Fühlers in Daten der Wärmepumpe ein; sonst bleiben sie unverändert. */
function e3dcOutdoorSensorApply(array $payload, ?array $sensor): array
{
    if ($sensor === null || !$sensor['valid']) return $payload;
    if (is_array($payload['data'] ?? null)) {
        $payload['data'] = e3dcOutdoorSensorApply($payload['data'], $sensor);
        return $payload;
    }
    foreach (['value_c' => ['Aussentemp', 'Außentemperatur', 'Aussentemperatur'],
        'mean_c' => ['Aussentemp_Mittel', 'Außentemperatur_Mittel', 'Gemittelte Außentemperatur', 'Mitteltemperatur',
            'Aussentemperatur_Mittel', 'Gemittelte Aussentemperatur', 'Aussen_Mittel']] as $field => $keys) {
        foreach ($keys as $i => $key) if ($i === 0 || array_key_exists($key, $payload)) $payload[$key] = $sensor[$field];
    }
    return $payload;
}

function e3dcWpSeasonDecision(string $path = '/var/www/html/ramdisk/energy_decision_latest.json'): array
{
    $record = is_file($path) ? json_decode((string)@file_get_contents($path), true) : null;
    return is_array($record) ? $record : [];
}

function e3dcWpSeason(array $data, array $conf, array $record = [], ?int $now = null): array
{
    $now = $now ?? time();
    $pick = static function (array $keys) use ($data): ?float {
        foreach ($keys as $key) {
            $value = e3dcWpSeasonNumber($data[$key] ?? null);
            if ($value !== null) return $value;
        }
        return null;
    };
    $mean = $pick(['Aussentemp_Mittel', 'Außentemperatur_Mittel', 'Gemittelte Außentemperatur',
        'Mitteltemperatur', 'Aussentemperatur_Mittel', 'Gemittelte Aussentemperatur', 'Aussen_Mittel']);
    $temperature = $mean ?? $pick(['Aussentemp', 'Außentemperatur', 'Aussentemperatur', 'Zuluft']);
    $limit = e3dcWpSeasonNumber($conf['heizgrenze_temp'] ?? null);
    $source = 'anzeige';
    $temperatureSource = $mean !== null ? 'mittel' : 'momentan';
    $season = ($temperature !== null && $limit !== null) ? ($temperature > $limit ? 'summer' : 'winter') : '';
    $hp = is_array($record['heatpump'] ?? null) ? $record['heatpump'] : [];
    $ts = e3dcWpSeasonNumber($record['ts'] ?? null);
    $publishedMean = e3dcWpSeasonNumber($hp['season_at_mittel_c'] ?? null);
    $publishedLimit = e3dcWpSeasonNumber($hp['season_heating_limit_c'] ?? null);
    if (($hp['season_valid'] ?? null) === true
        && $ts !== null && $ts > 0 && $ts <= $now && $now - $ts <= 900
        && isset($hp['type']) && (int)$hp['type'] === (int)($conf['wp_type'] ?? -1)
        && in_array($hp['season'] ?? '', ['winter', 'summer'], true)
        && $publishedMean !== null && $publishedLimit !== null) {
        $season = $hp['season'];
        $temperature = $publishedMean;
        $limit = $publishedLimit;
        $source = 'regelung';
        $temperatureSource = ($hp['season_temperature_source'] ?? 'mittel') === 'momentan' ? 'momentan' : 'mittel';
    }
    $hint = '';
    if ($season !== '') {
        $limitText = rtrim(rtrim(number_format($limit, 1, ',', ''), '0'), ',');
        $hint = ($temperatureSource === 'mittel' ? 'gemittelt ' : 'Außen ')
            . number_format($temperature, 1, ',', '') . ' °C, Heizgrenze ' . $limitText . ' °C';
    }
    return [
        'wp_season' => $season,
        'wp_season_label' => $season === '' ? '' : ($season === 'winter' ? 'Winter' : 'Sommer'),
        'wp_season_temp' => $temperature,
        'wp_heating_limit_temp' => $limit,
        'wp_season_source' => $source,
        'wp_season_hint' => $hint,
        'wp_season_temperature_source' => $temperature !== null ? $temperatureSource : null,
        'wp_season_reason' => $season !== '' ? '' : ($temperature === null ? 'outside_temperature_missing' : 'heating_limit_missing'),
    ];
}
