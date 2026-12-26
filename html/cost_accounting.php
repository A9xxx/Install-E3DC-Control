<?php
/** Experimentelle Kostenrechnung; Bilanz und Quellenverteilung aus der Tagesstatistik. */
require_once __DIR__ . '/helpers.php';

function e3dcCostNumber($value) {
    return !is_bool($value) && is_numeric($value) && is_finite((float)$value) ? (float)$value : null;
}

function e3dcCostEnabled($config) {
    return (string)($config['cost_accounting_quarterhour_enable'] ?? '0') === '1';
}

/** Day-Ahead in EUR/MWh. Tibber schreibt in marketprice den Endkundenpreis, der Börsenpreis steht dort in spot_marketprice. */
function e3dcCostSpot($timestamp) {
    $file = '/var/www/html/ramdisk/epex_daten.json';
    clearstatcache(true, $file);
    $updated = @filemtime($file);
    if (!$updated || $timestamp - $updated > 3300) return [null, 'spot_stale_or_missing'];
    $slots = json_decode((string)@file_get_contents($file), true);
    $at = (int)$timestamp * 1000;
    foreach (is_array($slots) ? $slots : [] as $slot) {
        if (!is_array($slot)) continue;
        $begin = e3dcCostNumber($slot['start_timestamp'] ?? null);
        $end = e3dcCostNumber($slot['end_timestamp'] ?? null);
        if ($begin === null || $end === null || $begin > $at || $end <= $at
            || !in_array($end - $begin, [900000.0, 3600000.0], true) || fmod($begin, 900000.0) !== 0.0) continue;
        $raw = e3dcCostNumber($slot['direct_marketing_marketprice'] ?? null);
        if ($raw !== null) return [$raw / 10, 'epex_market_overlay'];
        $raw = e3dcCostNumber($slot['spot_marketprice'] ?? null);
        if ($raw !== null) return [$raw / 10, 'energy_charts'];
        $source = $slot['price_source'] ?? $slot['tariff_provider'] ?? 'epex';
        if (isset($slot['billing_price_ct']) || !in_array($source,
            ['smard_quarterhour', 'smard_hour', 'smard', 'energy_charts', 'awattar', 'entsoe', 'epex'], true)) continue;
        $raw = e3dcCostNumber($slot['marketprice'] ?? null);
        if ($raw !== null) return [$raw / 10, $source];
    }
    return [null, 'spot_missing'];
}

/** Preisstand zur Messzeit, ohne spätere Konfiguration auf alte Proben anzuwenden. */
function e3dcCostPriceSnapshot($config, $data, $timestamp, $scores = [], $historical = false) {
    $eeg = e3dcBuildEegRevenueConfig($config, date('Y-m-d', $timestamp));
    [$spot, $source] = $historical ? [null, 'spot_not_recorded'] : e3dcCostSpot($timestamp);
    $base = e3dcEegParseDecimal(e3dcEegConfigString($config, 'grid_base_fee_eur_month'));
    $limit = e3dcCostNumber($config['maximumladeleistung'] ?? null);
    // Nur die Gerätegrenze; user_charge_limit_w und ems_max_charge_power_w spiegeln gesetzte Sollwerte.
    $device = e3dcCostNumber($data['bat_charge_limit_w'] ?? null);
    if ($device >= 300) $limit = $limit >= 300 ? min($limit, $device) : $device;
    $dv = e3dcEegConfigBool($config, 'direct_marketing_enable', false);
    $vat = e3dcEegConfigBool($config, 'direct_marketing_input_vat_recoverable', false) ? 1.0
        : 1 + max(0, min(100, e3dcEegConfigFloat($config, 'direct_marketing_service_vat_pct', 19.0))) / 100;
    $market = null;
    $marketSource = 'dv_market_price_missing';
    foreach ($scores as $score) {
        if (!is_array($score)) continue;
        $begin = e3dcCostNumber($score['start_timestamp'] ?? null);
        $end = e3dcCostNumber($score['end_timestamp'] ?? null);
        $at = (float)$timestamp * 1000.0;
        if ($begin !== null && $end !== null && $begin <= $at && $end > $at) {
            $market = e3dcCostNumber($score['direct_marketing_market_price_ct'] ?? null);
            if ($market !== null) $marketSource = (string)($score['direct_marketing_price_source'] ?? 'eco_score');
            break;
        }
    }
    $feed = !empty($eeg['in_support']) ? e3dcCostNumber($eeg['tariff_ct']) : null;
    $reason = $feed === null ? 'feedin_tariff_missing' : '';
    if ($feed !== null && $eeg['loss_ct'] > 0) {
        if ($spot === null) {
            $feed = null;
            $reason = 'spot_missing';
        } elseif ($spot < 0) {
            $feed = max(0, $feed - $eeg['loss_ct']);
        }
    }
    $net = null;
    if ($dv) {
        $reason = 'dv_market_price_missing';
        if ($market !== null) {
            $gross = $market + e3dcEegConfigFloat($config, 'direct_marketing_revenue_offset_ct', 0.0);
            $basis = strtolower(str_replace('-', '_', (string)($config['direct_marketing_variable_fee_basis'] ?? 'sell_revenue')));
            $feeBase = null;
            if (in_array($basis, ['sell_revenue', 'sales_revenue', 'export_revenue'], true)) $feeBase = max(0, $gross);
            if (in_array($basis, ['eeg', 'eeg_compensation', 'market_premium'], true)) $feeBase = $feed;
            if (in_array($basis, ['manual', 'manual_ct', 'manual_ct_per_kwh'], true)) $feeBase = e3dcCostNumber($config['direct_marketing_variable_fee_basis_ct_per_kwh'] ?? null);
            $reason = 'dv_fee_basis_missing';
            if ($feeBase !== null) {
                $fee = (max(0, e3dcEegConfigFloat($config, 'direct_marketing_fee_ct_per_kwh', 0.0))
                    + max(0, $feeBase) * max(0, e3dcEegConfigFloat($config, 'direct_marketing_fee_pct', 0.0)) / 100) * $vat;
                $net = $gross - $fee;
                // Vertragliche Näherung: nach Gebühren mindestens der anzulegende Wert.
                if ($feed !== null) $net = max($net, $feed);
                $reason = '';
            }
        }
        $feed = $net;
        if ($spot === null && $eeg['loss_ct'] > 0) {
            $feed = null;
            $reason = 'spot_missing';
        }
    }
    return [
        'billing_price_ct' => e3dcCostNumber($data['price_ct'] ?? null),
        'price_source' => (string)($data['price_source'] ?? 'minute_history'),
        'tariff_type' => (string)($config['stromtarif_typ'] ?? 'unknown'),
        'feedin_price_ct' => $feed, 'feedin_source' => $dv ? 'dv_net_estimate' : 'eeg_config',
        'dv_market_price_ct' => $dv ? $market : null, 'dv_market_source' => $dv ? $marketSource : 'dv_disabled',
        'dv_net_sell_ct' => $net, 'feedin_reason' => $reason, 'dv_estimate' => $dv,
        'monthly_fee_eur' => $dv ? max(0, e3dcEegConfigFloat($config, 'direct_marketing_monthly_fee_eur', 0.0)) * $vat : 0.0,
        'spot_price_ct' => $spot, 'spot_source' => $source, 'spot_slot' => intdiv((int)$timestamp, 900) * 900,
        'affected_share' => $eeg['affected_share'], 'loss_ct' => $eeg['loss_ct'], 'if_active_ct' => $eeg['if_active_ct'],
        'grid_base_fee_eur_month' => !$historical && $base !== null && $base >= 0 && is_finite($base) ? $base : null,
        'charge_limit_w' => $limit >= 300 ? $limit : null,
        'capacity_kwh' => e3dcCostNumber($config['speichergroesse'] ?? null),
    ];
}

/** Alte Proben liefern nur belegte Bezugspreise; heutige Vergütung ist eine Schätzung. */
function e3dcCostHistoricalPrice($row, $config, $timestamp) {
    if (isset($row['cost_prices']) && is_array($row['cost_prices'])) return $row['cost_prices'];
    $price = e3dcCostPriceSnapshot($config, $row, $timestamp, [], true);
    $price['price_source'] = 'historical_price_ct';
    $price['tariff_type'] = 'historical_unknown';
    $price['configuration_estimated'] = true;
    $price['feedin_source'] .= '_current_configuration_estimate';
    return $price;
}

/** Zwei Minutenproben auf das überlappende Intervall begrenzen. */
function e3dcCostIntervalEnergy($a, $b, $from, $to, $aTs, $bTs) {
    $a = e3dcWallboxMeasureHistoryDisplay($a);
    $b = e3dcWallboxMeasureHistoryDisplay($b);
    $rows = [];
    foreach ([$from, $to] as $at) {
        $row = $a;
        foreach ($row as $key => $_) if (strpos($key, 'e_') === 0) unset($row[$key]);
        if (e3dcMarkedWallboxHistory($a) || e3dcMarkedWallboxHistory($b)) {
            $row['wallbox_history_version'] = 1;
            $row['house_includes_unknown_wallbox'] = !empty($a['house_includes_unknown_wallbox']) || !empty($b['house_includes_unknown_wallbox']);
            $leftHome = e3dcCleanHistoryHomePower($a);
            $rightHome = e3dcCleanHistoryHomePower($b);
            $row['home_base_w'] = $leftHome !== null && $rightHome !== null
                ? $leftHome + ($rightHome - $leftHome) * ($at - $aTs) / ($bTs - $aTs) : null;
        }
        foreach (['pv', 'pv_total_w', 'pv_external_w', 'grid', 'bat', 'home', 'home_raw', 'wb', 'wb2', 'wp', 'hs', 'climate'] as $key) {
            $left = e3dcCostNumber($a[$key] ?? null);
            $right = e3dcCostNumber($b[$key] ?? null);
            $row[$key] = $left !== null && $right !== null ? $left + ($right - $left) * ($at - $aTs) / ($bTs - $aTs) : null;
        }
        foreach ($b as $key => $value) if (substr($key, -6) === '_valid' && !$value) $row[$key] = false;
        // Nur die Zeitachse des Integrals wird verschoben. So bleiben beide
        // Randproben auch bei Mitternacht im selben Berechnungstag.
        $row['ts'] = gmdate('c', 946728000 + $at - $from);
        $rows[] = json_encode($row, JSON_THROW_ON_ERROR);
    }
    return calculateDailyEnergyStats($rows, ['unrounded_energy' => true]);
}

function e3dcCostProduct($energy, $price) {
    if ($energy === null) return null;
    if (abs($energy) < 1e-12) return 0.0;
    return $price === null ? null : $energy * $price / 100;
}

function e3dcCostAdd(&$sum, $value) {
    $sum = $sum === null || $value === null ? null : $sum + $value;
}

/** Geschätzte Energie wird wie der übrige Inhalt proportional entladen. */
function e3dcCostEstimatedEnergy($state) {
    if (array_key_exists('estimated_kwh', $state)) return e3dcCostNumber($state['estimated_kwh']);
    return !empty($state['estimated']) ? $state['energy_kwh'] : 0.0;
}

/** Start oder Messlücke: Energie verankern, bisherigen Mischpreis erhalten. */
function e3dcCostBatteryAnchor(&$state, $row, $price, $at) {
    $soc = e3dcCostNumber($row['soc'] ?? null);
    $capacity = e3dcCostNumber($price['capacity_kwh'] ?? null);
    $energy = $soc !== null && $soc >= 0 && $soc <= 100 && $capacity !== null && $capacity > 0
        ? $soc * $capacity / 100 : null;
    $sell = e3dcCostNumber($price['feedin_price_ct'] ?? null);
    $oldEnergy = $state['energy_kwh'] ?? null;
    $mean = $state['mean_ct'] ?? null;
    // Ein zeitlich passender gespeicherter Inhalt bleibt auch ohne neue SoC-Probe gültig.
    if ($energy === null && e3dcCostNumber($oldEnergy) !== null && $oldEnergy >= 0
        && empty($state['anchor_pending']) && ($state['last_ts'] ?? null) === $at) $energy = (float)$oldEnergy;
    if ($energy !== null) {
        if ($oldEnergy === null || $mean === null) $mean = $sell;
        elseif ($energy > $oldEnergy + 1e-9) {
            $value = e3dcCostProduct($oldEnergy, $mean);
            e3dcCostAdd($value, e3dcCostProduct($energy - $oldEnergy, $sell));
            $mean = $value !== null ? $value * 100 / $energy : null;
        }
    }
    // Auch ein unveränderter SoC beweist nach einer Lücke nicht die Ladequelle.
    $state = ['energy_kwh' => $energy, 'mean_ct' => $energy !== null && $energy > 1e-9 ? $mean : null,
        'estimated_kwh' => $energy, 'estimated' => $energy === null || $energy > 1e-9,
        'last_ts' => $at, 'anchor_pending' => $energy === null];
}

function e3dcCostBattery(&$state, $in, $out, $chargeValue, $estimatedIn = 0.0) {
    $energy = $state['energy_kwh'];
    $mean = $state['mean_ct'];
    if ($energy === null || $in === null || $out === null) {
        $state['anchor_pending'] = true;
        return null;
    }
    $total = $energy + $in;
    $value = e3dcCostProduct($energy, $mean);
    e3dcCostAdd($value, $chargeValue);
    $mixed = $total > 1e-9 && $value !== null ? $value * 100 / $total : null;
    if ($out > $total + 0.001) {
        $state['anchor_pending'] = true;
        return null;
    }
    $estimated = e3dcCostEstimatedEnergy($state);
    $state['energy_kwh'] = max(0.0, $total - $out);
    if ($state['energy_kwh'] < 1e-9) $state['energy_kwh'] = 0.0;
    $share = $total > 1e-9 && $estimated !== null ? min(1.0, ($estimated + $estimatedIn) / $total) : 0.0;
    $state['estimated_kwh'] = $state['energy_kwh'] * $share;
    $state['estimated'] = $state['estimated_kwh'] > 1e-9;
    $state['mean_ct'] = $state['energy_kwh'] > 1e-9 ? $mixed : null;
    return $mixed;
}

/** Alte Zustände ohne bewertbaren Inhalt werden für neue Zeilen hergeleitet. */
function e3dcCostLegacyStateNeedsReplay($state) {
    return is_array($state) && (($state['energy_kwh'] ?? null) === null
            || (($state['energy_kwh'] ?? 0) > 1e-9 && ($state['mean_ct'] ?? null) === null));
}

/** Nur der Akku-Anschlusswert, keine nachträgliche Festschreibung alter Kosten. */
function e3dcCostBatteryReplay($rows, $before, $config, $state = null) {
    $earliest = strtotime('-30 days', $before);
    $starts = [];
    foreach ($rows as $row) {
        $ts = strtotime($row['ts'] ?? '');
        if ($ts === false || $ts < $earliest - 120 || $ts > $before + 120) continue;
        $slot = intdiv($ts, 900) * 900;
        foreach ([$slot - 900, $slot] as $start) {
            if ($start >= $earliest && $start + 900 <= $before && $ts >= $start - 120 && $ts <= $start + 1020)
                $starts[$start] = true;
        }
    }
    ksort($starts);
    $cursor = 0; $count = count($rows);
    foreach ($starts as $start => $_) {
        if (is_array($state) && isset($state['last_ts']) && $start < $state['last_ts']) continue;
        while ($cursor < $count && strtotime($rows[$cursor]['ts'] ?? '') < $start - 120) $cursor++;
        $samples = [];
        for ($index = $cursor; $index < $count; $index++) {
            $ts = strtotime($rows[$index]['ts'] ?? '');
            if ($ts > min($before + 120, $start + 1020)) break;
            $samples[] = $rows[$index];
        }
        $slot = e3dcCostSlot($samples, $start, $config, $state);
        $state = $slot['state'];
    }
    return $state;
}

/** Web-Vorschau: ausschließlich das angefragte Fenster, zeilenweise lesen. */
function e3dcCostReadPreview($root, $from, $to) {
    $stream = @fopen($root . '/ramdisk/live_history.txt', 'r');
    if ($stream === false) return [];
    $rows = [];
    while (($line = fgets($stream)) !== false) {
        $row = json_decode($line, true);
        if (!is_array($row)) continue;
        $ts = strtotime($row['ts'] ?? '');
        if ($ts !== false && $ts >= $from - 120 && $ts <= $to + 120) $rows[$ts] = $row;
    }
    fclose($stream);
    ksort($rows);
    return array_values($rows);
}

/** Berechnet genau ein UTC-eindeutiges Viertelstundenintervall, ohne zu schreiben. */
function e3dcCostSlot($rows, $start, $config, $state = null) {
    $end = $start + 900;
    $fields = ['pv_kwh', 'grid_in_kwh', 'grid_out_kwh', 'bat_in_kwh', 'bat_out_kwh',
        'home_kwh', 'wb_kwh', 'wb2_kwh', 'wp_kwh', 'climate_kwh', 'pv_to_bat_kwh', 'grid_to_bat_kwh',
        'grid_cost_eur', 'feedin_revenue_eur', 'home_cost_eur', 'dv_fixed_fee_eur'];
    $negativeFields = ['negative_export_kwh', 'unpaid_export_kwh', 'negative_direct_kwh', 'negative_pv_charge_kwh',
        'suspended_eur'];
    $fields = array_merge($fields, $negativeFields, ['grid_base_fee_eur']);
    $unknown = $hasFee = $affected = false;
    $estimable = true;
    $withoutMeter = true;
    $sign = null;
    $gain = $scenario = $headroom = 0.0;
    $result = array_fill_keys($fields, 0.0);
    $result += ['ts_start' => $start, 'date' => date('Y-m-d', $start), 'complete' => false,
        'sample_count' => 0, 'coverage_s' => 0, 'reasons' => [], 'prices' => [], 'home_includes' => []];
    $previous = null;
    $priceDurations = [];
    foreach ($rows as $row) {
        if (!is_array($row) || !isset($row['ts'])) continue;
        $ts = strtotime($row['ts']);
        if ($ts === false) continue;
        if ($ts >= $start && $ts < $end) $result['sample_count']++;
        if ($previous !== null) {
            [$aTs, $a] = $previous;
            $from = max($start, $aTs); $to = min($end, $ts);
            if ($from < $to && $ts > $aTs && $ts - $aTs <= 120
                && $ts - $aTs < e3dcHistoryIntervalLimit($a, $row)) {
                $price = e3dcCostHistoricalPrice($a, $config, $from);
                // Der Börsenpreis wechselt mit der Viertelstunde: Am Beginn gilt der Preisstand der rechten Probe.
                $next = $row['cost_prices'] ?? null;
                if (isset($price['spot_slot'], $next['spot_slot']) && $price['spot_slot'] !== $start && $next['spot_slot'] === $start) {
                    foreach (['spot_price_ct', 'spot_source', 'spot_slot', 'affected_share', 'loss_ct', 'if_active_ct'] as $field)
                        $price[$field] = $next[$field] ?? null;
                    if ($price['loss_ct'] > 0) foreach (['feedin_price_ct', 'feedin_reason', 'dv_net_sell_ct'] as $field)
                        $price[$field] = $next[$field] ?? null;
                }
                $initial = $state === null;
                if ($initial || ($state['energy_kwh'] ?? null) === null || !empty($state['anchor_pending'])
                    || (isset($state['last_ts']) && $state['last_ts'] !== $from)
                    || ($from === $start && e3dcCostLegacyStateNeedsReplay($state))) {
                    e3dcCostBatteryAnchor($state, $a, $price, $from);
                    $result['reasons'][] = $initial ? 'battery_initial_value_estimated' : 'battery_gap_estimated';
                }
                $estimatedBefore = e3dcCostEstimatedEnergy($state);
                $energy = e3dcCostIntervalEnergy($a, $row, $from, $to, $aTs, $ts);
                $s = $energy['stats'];
                foreach (['pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out', 'home', 'wb', 'wb2', 'wp', 'climate'] as $key)
                    e3dcCostAdd($result[$key . '_kwh'], $s['total_' . $key . '_kwh'] ?? null);
                $pvCharge = $s['pv_bat_kwh'] ?? null;
                $gridCharge = $s['grid_bat_kwh'] ?? null;
                e3dcCostAdd($result['pv_to_bat_kwh'], $pvCharge);
                e3dcCostAdd($result['grid_to_bat_kwh'], $gridCharge);
                $buy = e3dcCostNumber($price['billing_price_ct'] ?? null);
                $sell = e3dcCostNumber($price['feedin_price_ct'] ?? null);
                $chargeValue = e3dcCostProduct($pvCharge, $sell);
                e3dcCostAdd($chargeValue, e3dcCostProduct($gridCharge, $buy));
                $estimatedCharge = !empty($price['configuration_estimated']) || !empty($price['dv_estimate']) ? ($pvCharge ?? 0.0) : 0.0;
                $mixed = e3dcCostBattery($state, $s['total_bat_in_kwh'] ?? null, $s['total_bat_out_kwh'] ?? null, $chargeValue, $estimatedCharge);
                $state['last_ts'] = $to;
                if ($estimatedBefore > 1e-9 && ($s['bat_home_kwh'] ?? 0) > 1e-9)
                    $result['reasons'][] = 'battery_consumption_estimated';
                $homeValue = e3dcCostProduct($s['grid_home_kwh'] ?? null, $buy);
                e3dcCostAdd($homeValue, e3dcCostProduct($s['pv_home_kwh'] ?? null, $sell));
                e3dcCostAdd($homeValue, e3dcCostProduct($s['bat_home_kwh'] ?? null, $mixed));
                e3dcCostAdd($result['home_cost_eur'], $homeValue);
                e3dcCostAdd($result['grid_cost_eur'], e3dcCostProduct($s['total_grid_in_kwh'] ?? null, $buy));
                e3dcCostAdd($result['feedin_revenue_eur'], e3dcCostProduct($s['total_grid_out_kwh'] ?? null, $sell));
                $monthStart = strtotime(date('Y-m-01 00:00:00', $from));
                $monthEnd = strtotime('+1 month', $monthStart);
                e3dcCostAdd($result['dv_fixed_fee_eur'], e3dcCostNumber($price['monthly_fee_eur'] ?? null) === null ? null
                    : $price['monthly_fee_eur'] * ($to - $from) / ($monthEnd - $monthStart));
                $spot = e3dcCostNumber($price['spot_price_ct'] ?? null);
                $out = $s['total_grid_out_kwh'] ?? null;
                $charged = $s['total_bat_in_kwh'] ?? null;
                $limit = e3dcCostNumber($price['charge_limit_w'] ?? null);
                $loss = e3dcCostNumber($price['loss_ct'] ?? null);
                $affected = $affected || $loss > 0;
                $estimable = $estimable && $sell !== null && $buy !== null && $loss !== null
                    && isset($price['affected_share'], $s['total_pv_kwh'], $s['total_grid_in_kwh'], $s['total_bat_out_kwh']);
                $share = e3dcCostNumber($price['affected_share'] ?? null);
                if ($spot === null || ($sign !== null && $sign !== ($spot < 0))
                    || (isset($price['spot_slot']) && $price['spot_slot'] !== $start)) {
                    $unknown = true;
                }
                $sign = $spot < 0;
                if ($sign) {
                    $direct = $s['pv_home_kwh'] ?? null;
                    foreach (['wb', 'wb2', 'wp', 'climate'] as $load)
                        e3dcCostAdd($direct, $s['pv_' . $load . '_kwh'] ?? null);
                    e3dcCostAdd($result['negative_export_kwh'], $out);
                    e3dcCostAdd($result['negative_direct_kwh'], $direct);
                    e3dcCostAdd($result['negative_pv_charge_kwh'], $pvCharge);
                    e3dcCostAdd($result['unpaid_export_kwh'], $share === null || $out === null ? null : $share * $out);
                    e3dcCostAdd($result['suspended_eur'], e3dcCostProduct($out, $loss));
                    // Bereits belegte Leistung abziehen, auch bei Ladung aus dem Netz.
                    $room = $limit === null || $charged === null || $out === null ? null
                        : min($out, max(0, $limit * ($to - $from) / 3600000 - $charged));
                    e3dcCostAdd($headroom, $room);
                    e3dcCostAdd($gain, e3dcCostProduct($room, $loss));
                    e3dcCostAdd($scenario, e3dcCostProduct($room, $price['if_active_ct'] ?? null));
                }
                $withoutMeter = $withoutMeter && isset($price['if_active_ct']);
                $fee = e3dcCostNumber($price['grid_base_fee_eur_month'] ?? null);
                if ($fee !== null) $hasFee = true;
                e3dcCostAdd($result['grid_base_fee_eur'], $fee === null ? null
                    : $fee * ($to - $from) / ($monthEnd - $monthStart));
                $result['home_includes'] = array_values(array_unique(array_merge($result['home_includes'], ($energy['sources']['home_includes_unmeasured_consumers'] ?? []))));
                $key = json_encode($price, JSON_THROW_ON_ERROR);
                if (!isset($priceDurations[$key])) $priceDurations[$key] = ['price' => $price, 'seconds' => 0];
                $priceDurations[$key]['seconds'] += $to - $from;
                $result['coverage_s'] += $to - $from;
                if ($buy === null) $result['reasons'][] = 'billing_price_missing';
                if ($sell === null) $result['reasons'][] = $price['feedin_reason'] ?? 'feedin_price_missing';
                if ($homeValue === null) $result['reasons'][] = 'home_value_unknown';
                if (!empty($price['configuration_estimated'])) $result['reasons'][] = 'historical_configuration_estimated';
                if (!empty($price['dv_estimate'])) $result['reasons'][] = 'dv_revenue_estimate';
            }
        }
        $previous = [$ts, $row];
        if ($ts >= $end) break;
    }
    $result['complete'] = $result['sample_count'] >= 10 && $result['coverage_s'] === 900;
    if (!$result['complete']) {
        $result['reasons'][] = 'minute_history_incomplete';
        foreach ($fields as $field) $result[$field] = null;
        // Die Lücke entwertet den Betrag, aber nicht den bisherigen Mischpreis.
        $anchor = null;
        foreach ($rows as $sample) {
            $at = strtotime($sample['ts'] ?? '');
            if ($at !== false && $at >= $start && $at <= $end) $anchor = [$at, $sample];
        }
        if ($anchor !== null) {
            e3dcCostBatteryAnchor($state, $anchor[1], e3dcCostHistoricalPrice($anchor[1], $config, $anchor[0]), $anchor[0]);
        }
        if ($state !== null) $state['anchor_pending'] = true;
        $result['reasons'][] = 'battery_gap_estimated';
    }
    $state = $state ?? ['energy_kwh' => null, 'mean_ct' => null, 'estimated_kwh' => null, 'estimated' => true];
    $result['battery_energy_kwh'] = $state['energy_kwh'];
    $result['battery_mean_ct'] = $state['mean_ct'];
    $estimated = e3dcCostEstimatedEnergy($state);
    $result['battery_estimated_share'] = $state['energy_kwh'] !== null && $estimated !== null
        ? ($state['energy_kwh'] > 1e-9 ? min(1.0, $estimated / $state['energy_kwh']) : 0.0) : null;
    $result['battery_estimated'] = $result['battery_estimated_share'] === null || $estimated > 1e-9;
    $state['estimated'] = $result['battery_estimated'];
    if ($result['battery_estimated'] && $state['energy_kwh'] > 1e-9) $result['reasons'][] = 'battery_value_estimated';
    if ($state['energy_kwh'] === null || ($state['energy_kwh'] > 1e-9 && $state['mean_ct'] === null)) $result['reasons'][] = 'battery_value_unknown';
    $result['state'] = $state;
    $result['prices'] = array_values($priceDurations);
    foreach (['pv', 'grid_in', 'grid_out', 'bat_in', 'bat_out', 'home', 'wb', 'wb2', 'wp', 'climate'] as $key) {
        if ($result[$key . '_kwh'] === null) $result['reasons'][] = 'measurement_missing_' . $key;
    }
    $result['energy_valid'] = $result['complete'] && $result['home_kwh'] !== null;
    if ($unknown || !$result['complete']) {
        foreach ($negativeFields as $field) $result[$field] = null;
        if ($unknown && $affected) {
            $result['reasons'][] = 'spot_missing';
            if ($result['grid_out_kwh'] > 0) $result['feedin_revenue_eur'] = null;
        }
    }
    $result['spot_unknown_quarters'] = $unknown || !$result['complete'] ? 1 : 0;
    $result['shift'] = null;
    if ($estimable && !$unknown && $result['complete'] && $result['energy_valid']
        && isset($result['pv_to_bat_kwh'], $result['grid_out_kwh'], $result['bat_in_kwh'],
            $result['pv_kwh'], $result['negative_direct_kwh'], $headroom, $gain)
        && (!$withoutMeter || $scenario !== null)) {
        // Nur den Beitrag dieser Viertelstunde speichern. Die Zuordnung erfolgt nach Ortsdatum.
        $result['shift'] = [$sign ? 0.0 : $result['pv_to_bat_kwh'], $headroom, $gain,
            $withoutMeter ? $scenario : null, $price['capacity_kwh'] ?? null];
    }
    $result['reasons'] = array_values(array_unique($result['reasons']));
    $result['net_cost_eur'] = $result['grid_cost_eur'];
    e3dcCostAdd($result['net_cost_eur'], $result['feedin_revenue_eur'] === null ? null : -$result['feedin_revenue_eur']);
    $result['balance_variable_eur'] = $result['net_cost_eur'];
    if ($hasFee) e3dcCostAdd($result['net_cost_eur'], $result['grid_base_fee_eur']);
    e3dcCostAdd($result['net_cost_eur'], $result['dv_fixed_fee_eur']);
    foreach (['billing_price_ct', 'feedin_price_ct', 'dv_market_price_ct', 'dv_net_sell_ct', 'spot_price_ct'] as $field) {
        $value = 0.0;
        foreach ($result['prices'] as $entry) e3dcCostAdd($value,
            e3dcCostNumber($entry['price'][$field] ?? null) === null ? null : $entry['price'][$field] * $entry['seconds']);
        $result[$field] = $result['coverage_s'] > 0 && $value !== null ? $value / $result['coverage_s'] : null;
    }
    if ($unknown || !$result['complete']) $result['spot_price_ct'] = null;
    if ($state['energy_kwh'] > 1e-9 && $state['mean_ct'] === null && $result['feedin_price_ct'] === null)
        $result['reasons'][] = 'battery_anchor_tariff_missing';
    return $result;
}

/** Laufende Summen ohne Viertelstunden-Payloads oder Preislisten im Speicher. */
function e3dcCostMergeAggregate(&$sum, $slot) {
    $n = $slot['quarters'] ?? 1;
    $slot['spot_unknown_quarters'] = $slot['spot_unknown_quarters'] ?? $n;
    $amounts = [];
    foreach (['grid_cost_eur', 'feedin_revenue_eur', 'net_cost_eur', 'home_cost_eur', 'dv_fixed_fee_eur',
        'negative_export_kwh', 'unpaid_export_kwh', 'negative_direct_kwh', 'negative_pv_charge_kwh',
        'suspended_eur', 'grid_base_fee_eur', 'balance_variable_eur'] as $field) {
        $unit = substr($field, -4) === '_kwh' ? 'sum_kwh' : 'sum_eur';
        $value = e3dcCostNumber($slot[$field] ?? null);
        $part = $slot['amounts'][$field] ?? [$unit => $value,
            'valid_quarters' => $value !== null ? $n : 0, 'missing_quarters' => $value !== null ? 0 : $n];
        $previous = $sum['amounts'][$field] ?? null;
        if ($previous === null) $amounts[$field] = $part;
        else {
            $count = $previous['valid_quarters'] + $part['valid_quarters'];
            $amounts[$field] = [$unit => $count ? ($previous[$unit] ?? 0) + ($part[$unit] ?? 0) : null,
                'valid_quarters' => $count, 'missing_quarters' => $previous['missing_quarters'] + $part['missing_quarters']];
        }
    }
    $n = $slot['quarters'] ?? 1;
    $first = $slot['first_ts'] ?? $slot['ts_start'];
    $last = $slot['last_ts'] ?? $slot['ts_start'];
    if ($sum === null) {
        $sum = $slot;
        unset($sum['prices']);
        $sum['quarters'] = $n; $sum['first_ts'] = $first; $sum['last_ts'] = $last;
        $sum['sealed'] = $slot['sealed'] ?? true;
        $sum['amounts'] = $amounts; $sum['amount_schema'] = 3;
        return;
    }
    foreach ($amounts as $field => $part) {
        if ($part['missing_quarters']) $sum[$field] = null;
    }
    foreach ($slot as $field => $value) {
        if (substr($field, -4) === '_eur' || (substr($field, -4) === '_kwh' && $field !== 'battery_energy_kwh'))
            e3dcCostAdd($sum[$field], $value);
    }
    $sum['amounts'] = $amounts; $sum['amount_schema'] = 3;
    $sum['spot_unknown_quarters'] = ($sum['spot_unknown_quarters'] ?? $sum['quarters']) + $slot['spot_unknown_quarters'];
    $previousLast = $sum['last_ts'];
    $sum['quarters'] += $n;
    $sum['first_ts'] = min($sum['first_ts'], $first); $sum['last_ts'] = max($sum['last_ts'], $last);
    $sum['complete'] = !empty($sum['complete']) && !empty($slot['complete']);
    $sum['energy_valid'] = !empty($sum['energy_valid']) && !empty($slot['energy_valid']);
    $sum['sealed'] = !empty($sum['sealed']) && ($slot['sealed'] ?? true);
    $sum['reasons'] = array_values(array_unique(array_merge($sum['reasons'] ?? [], $slot['reasons'] ?? [])));
    $sum['home_includes'] = array_values(array_unique(array_merge($sum['home_includes'] ?? [], $slot['home_includes'] ?? [])));
    $sum['battery_estimated'] = !empty($sum['battery_estimated']) || !empty($slot['battery_estimated']);
    if ($last >= $previousLast) {
        foreach (['state', 'battery_energy_kwh', 'battery_mean_ct', 'battery_estimated_share'] as $field) $sum[$field] = $slot[$field] ?? null;
    }
    foreach (['billing_price_ct', 'feedin_price_ct', 'dv_market_price_ct', 'dv_net_sell_ct', 'spot_price_ct'] as $field) $sum[$field] = null;
}

function e3dcCostFinishAggregate(&$sum, $start, $end) {
    if ($sum === null) {
        $sum = ['ts_start' => $start, 'date' => date('Y-m-d', $start), 'no_data' => true,
            'sealed' => true, 'complete' => false, 'reasons' => ['cost_history_not_recorded']];
        return;
    }
    $sum['ts_start'] = $start; $sum['date'] = date('Y-m-d', $start);
    $sum['recording_gap'] = $sum['quarters'] < max(0, (min($end, intdiv(time(), 900) * 900) - $start) / 900);
    $absent = max(0, (int)((min($end, intdiv(time(), 900) * 900) - $start) / 900) - $sum['quarters']);
    foreach ($sum['amounts'] ?? [] as $field => $part) $sum['amounts'][$field]['missing_quarters'] += $absent;
    if ($sum['quarters'] < ($end - $start) / 900) {
        $sum['complete'] = false;
        $sum['reasons'][] = 'aggregation_incomplete';
        $sum['reasons'] = array_values(array_unique($sum['reasons']));
        $sum['partial_values'] = true;
    }
}

/** Volle Ortstage, auch mit 92 oder 100 Viertelstunden. Lücken schließen den ganzen Tag aus. */
function e3dcCostShiftDay($day, $samples) {
    $begin = strtotime($day . ' 00:00:00');
    $end = strtotime('+1 day', $begin);
    $available = $moved = $gain = $scenario = 0.0;
    for ($ts = $begin; $ts < $end; $ts += 900) {
        if (!isset($samples[$ts])) return null;
        [$charged, $room, $value, $possible] = $samples[$ts];
        $take = min($available, $room);
        if ($possible === null) $scenario = null;
        if ($take > 0) {
            $available -= $take;
            $moved += $take;
            $gain += $take * $value / $room;
            if ($scenario !== null) $scenario += $take * $possible / $room;
        }
        $available += $charged;
        $capacity = $samples[$ts][4] ?? null;
        if ($capacity > 0) $available = min($available, $capacity);
    }
    return [$moved, $gain, $scenario];
}

/** Tagescache und einzelne Archiv-/Vorschauzeilen liefern dieselben Beiträge. */
function e3dcCostCollectShift(&$days, &$slot) {
    $day = $slot['date'];
    if (isset($slot['shift_samples'])) {
        $days[$day] = $slot['shift_samples'] + ($days[$day] ?? []);
        unset($slot['shift_samples']);
    } elseif (isset($slot['shift']) && !isset($slot['quarters'])) {
        $days[$day][$slot['ts_start']] = $slot['shift'];
    }
    unset($slot['shift']);
}

function e3dcCostShiftSummary(&$sum, $days, $start, $end) {
    $missing = [];
    $moved = $gain = $scenario = 0.0;
    $valid = $whatIf = 0;
    for ($ts = $start; $ts < $end; $ts = strtotime('+1 day', $ts)) {
        $day = date('Y-m-d', $ts);
        $result = e3dcCostShiftDay($day, $days[$day] ?? []);
        if ($result === null) {
            $missing[] = $day;
            continue;
        }
        $valid++;
        $moved += $result[0];
        $gain += $result[1];
        if ($result[2] !== null) {
            $whatIf++;
            $scenario += $result[2];
        }
    }
    $sum['estimate'] = ['shiftable_kwh' => $valid ? $moved : null, 'gain_eur' => $valid ? $gain : null,
        'if_active_eur' => $whatIf ? $scenario : null, 'scenario_days' => $whatIf,
        'valid_days' => $valid, 'excluded_days' => $missing];
}

/** Nur allgemeinverständliche Statusdaten, keine Backup- oder Installationspfade. */
function e3dcCostBackfillPublicStatus($state) {
    if (!is_array($state)) return ['status' => 'pending', 'text' => 'Ältere Tage werden ab dem nächsten Archivlauf im Hintergrund geprüft.'];
    $status = $state['status'] ?? 'pending';
    if ($status === 'completed') $text = 'Nachberechnung abgeschlossen am ' . date('d.m.Y H:i', $state['completed_at'])
        . ' (' . $state['added_days'] . ' Tage ergänzt, ' . $state['missing_days'] . ' ohne Minutenwerte)';
    elseif ($status === 'failed') $text = 'Nachberechnung nicht möglich: ' . ($state['reason'] ?? 'Berechnung nach drei fehlgeschlagenen Versuchen beendet.');
    else $text = 'Ältere Tage werden im Hintergrund nachberechnet: ' . ($state['processed'] ?? 0) . ' von ' . ($state['total'] ?? 30) . ' Tagen';
    if (!empty($state['last_error']) && $status !== 'failed') $text .= '. Letzter Fehler: ' . ($state['reason'] ?? 'Die Berechnung wurde vorübergehend unterbrochen.');
    if (!empty($state['battery_transition_gap'])) $text .= '. Am Anschluss an bestehende Kostenwerte weicht der Akkuwert ab; bestehende Zeilen bleiben unverändert.';
    return ['status' => $status, 'processed' => $state['processed'] ?? 0, 'total' => $state['total'] ?? 30, 'text' => $text];
}
