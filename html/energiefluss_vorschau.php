<?php
/**
 * Energiefluss als Anlagenbild (Vorschau): nur Anzeige, keine Bedienung.
 *
 * Zeigt PV, Netz, Hauskraftwerk mit Akku, Haus und die konfigurierten Verbraucher als Bild mit Wertekarten.
 * Die Seite fragt keine Messwerte selbst ab: Sie zeigt die laufende Abfrage des Dashboards
 * (solar.js, Ereignis „e3dc:live-data“) mit derselben Messfrist der Wallboxen. Der Server liefert nur,
 * was das Bild aus der Konfiguration braucht (welche Geräte gezeigt werden, Dachflächen, Wärmequelle,
 * gerundeter Standort für den Sonnenstand, Wetter der aktuellen Stunde, Farben). Zugangsdaten und
 * Geräteadressen verlassen den Server nicht.
 *
 * Aufbau: efv_client_config() wählt die Werte aus, efv_render() gibt Hülle, Stil und Skripte aus,
 * html/energiefluss_vorschau.js rechnet und zeichnet.
 */

if (!function_exists('efv_render')) {

function efv_h($value): string
{
    return htmlspecialchars((string)$value, ENT_QUOTES, 'UTF-8');
}

/** Die Ansicht erscheint nur mit eingeschaltetem Schalter der Ansichten mit Anlagenbild. */
function efv_page_allowed(array $conf): array
{
    if (!cfgBool($conf['wp_page_preview_enable'] ?? false, false)) {
        return ['ok' => false, 'why' => 'Die Ansichten mit Anlagenbild sind ausgeschaltet (Konfiguration, System › Oberfläche: „Neue Ansichten mit Anlagenbild (Vorschau)“).'];
    }
    return ['ok' => true, 'why' => ''];
}

/** Gültige Dezimalzahl oder null (Komma erlaubt). */
function efv_num($value): ?float
{
    if (is_bool($value) || $value === null || $value === '') return null;
    if (is_string($value)) $value = str_replace(',', '.', trim($value));
    if (!is_numeric($value)) return null;
    $number = (float)$value;
    return is_finite($number) ? $number : null;
}

/**
 * Dachflächen für das Bild, aus derselben Quelle wie Prognose und Schneeschalter: Ist die Flächentabelle
 * (pv_forecast_topology_config) mit Gruppen eingerichtet, gilt sie (Kopplung je Gruppe, Strings je Fläche,
 * Bezeichnung der Gruppe); ungültige Gruppen und Flächen fehlen wie dort. Sonst gelten die Dachflächen-Zeilen
 * forecast1–4 mit Kopplung und Strings der FC-Zeilen. Je Fläche: nr, name, neig, azi, kwp, kopplung, strings.
 */
function efv_flaechen(array $conf): array
{
    $text = fn($v, int $max) => is_scalar($v) ? substr(trim((string)$v), 0, $max) : '';
    $tabelle = e3dcPvTableSurfaces($conf);
    if ($tabelle !== null) {
        return array_map(fn($f, $i) => ['nr' => $i + 1] + $f, $tabelle, array_keys($tabelle));
    }
    $flaechen = [];
    for ($i = 1; $i <= 4; $i++) {
        $roh = $text($conf['forecast' . $i] ?? '', 80);
        if ($roh === '') continue;
        $t = array_map('efv_num', array_pad(explode('/', $roh), 3, null));
        $flaechen[] = ['nr' => $i, 'name' => '', 'neig' => $t[0], 'azi' => $t[1], 'kwp' => $t[2],
            'kopplung' => strtoupper(str_replace('-', '_', $text($conf['pv_forecast_coupling_fc' . $i] ?? '', 20))),
            'strings' => $text($conf['pv_forecast_strings_fc' . $i] ?? '', 20)];
    }
    return $flaechen;
}

/**
 * Konfiguration für das Bild. Sichtbarkeit wie das Dashboard (renderEnergyFlow): Wärmepumpe über
 * isHeatpumpEnabledConfig() bzw. frische MQTT-Wärmepumpe, Heizstab über isHeaterEnabledConfig(),
 * Klima über climate_enable. Keine Adressen, keine Zugangsdaten.
 */
function efv_client_config(array $conf, ?int $now = null, ?array $weatherAlerts = null, ?array $flowUi = null): array
{
    $now = $now ?? time();
    $lat = efv_num($conf['hoehe'] ?? null);   // „hoehe“ ist der Breitengrad
    $lon = efv_num($conf['laenge'] ?? null);
    if ($lat === null || $lon === null || ($lat == 0.0 && $lon == 0.0) || abs($lat) > 90 || abs($lon) > 180) {
        $lat = 51.2; $lon = 10.5;   // wie die WP-Vorschau: Mitte Deutschlands
    }
    $client = [
        'hoehe' => round($lat, 1),
        'laenge' => round($lon, 1),
        'wp_type' => (string)(int)($conf['wp_type'] ?? -1),
        'wp_aktiv' => isHeatpumpEnabledConfig($conf) || hasFreshMqttHeatpumpInbound($conf),
        'wp_source_type' => strtolower(trim((string)($conf['wp_source_type'] ?? ''))),
        'heizstab_aktiv' => isHeaterEnabledConfig($conf),
        'climate_enable' => cfgBool($conf['climate_enable'] ?? '0', false),
        'grid_max_amps' => efv_num($conf['grid_max_amps'] ?? null),
    ];
    $client['flaechen'] = efv_flaechen($conf);
    $client['wetter'] = e3dcSceneWeather($weatherAlerts, $now);
    $flowUi = is_array($flowUi) ? $flowUi : [];
    $colors = is_array($flowUi['colors'] ?? null) ? $flowUi['colors'] : energyFlowDefaultColors();
    $client['farben'] = [];
    foreach ($colors as $key => $color) {
        if (is_string($key) && is_string($color) && preg_match('/^#[0-9a-fA-F]{6}$/', $color)) $client['farben'][$key] = $color;
    }
    $client['haus_label'] = sanitizeEnergyFlowLabel(($flowUi['labels'] ?? [])['home'] ?? '');
    // Kurznamen der Wallboxen wie im Energiefluss des Dashboards (ohne eigene Beschriftung zeigt das Bild „WB 1“ bzw. „WB 2“)
    $client['wb_label'] = sanitizeEnergyFlowLabel(($flowUi['labels'] ?? [])['wallbox'] ?? '');
    $client['wb2_label'] = sanitizeEnergyFlowLabel(($flowUi['labels'] ?? [])['wallbox2'] ?? '');
    return $client;
}

function efv_read_json(string $path): ?array
{
    if ($path === '' || !is_file($path) || !is_readable($path)) return null;
    $raw = @file_get_contents($path);
    if (!is_string($raw) || $raw === '') return null;
    $decoded = json_decode($raw, true);
    return is_array($decoded) ? $decoded : null;
}

function efv_render(array $client): string
{
    $json = json_encode($client, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_UNESCAPED_UNICODE | JSON_PARTIAL_OUTPUT_ON_ERROR);
    ob_start();
    ?>
<style>
#efv-root{
  --bg:#eef1f5; --surface:#ffffff; --surface-2:#f5f7fa; --border:#d5dbe3; --text:#1b2530; --muted:#5d6978;
  --accent:#0b89a8; --accent-soft:rgba(11,137,168,.12);
  --warn:#a86a00; --warn-soft:#fff4dc; --warn-line:#e0a526;
  --danger:#c0392b; --danger-soft:#fdecea; --danger-line:#e06a5f;
  --ok:#1a7f52; --ok-soft:#e3f4ec; --ok-line:#3fae7a;
  --info:#0b7fa8; --info-soft:#e2f3f9;
  --src-warm:#14a79d; --src-cold:#3b6fe0;
  --chip-bg:rgba(255,255,255,.92); --chip-line:rgba(27,37,48,.16); --chip-text:#1b2530; --chip-muted:#5d6978;
  --label-halo:rgba(255,255,255,.8);
  --soil-1:#b89472; --soil-2:#a8835f; --soil-3:#977350; --gw:rgba(90,160,235,.45); --pebble:rgba(80,60,40,.25); --bore:rgba(210,190,160,.55);
  --room:#fbfaf7; --wall-inner:#d9dde3; --slab:#b9bec6; --tech-room:#eef0f2;
  --metal-1:#f7f9fb; --metal-2:#d3d9e0; --cab-line:#9aa4b1; --tank-line:#8b95a2;
  --furniture:#c9b9a6; --furniture-2:#b6a591; --lamp:#6b7480;
  --pad:#a9adb3; --unit:#e9edf1; --unit-line:#9aa4b1; --grille:#7c8794; --grille-bg:#cfd6de;
  --moon-dark:#9aa6c9; --rain:#6f8fb0; --win-frame:#8b95a2;
  --pv-cell:#1f3f73; --pv-cell-2:#2b5597; --pv-frame:#c9d2dc; --pv-line:rgba(255,255,255,.22);
  --cable-case:rgba(35,42,52,.55); --unknown:#94a3b8;
  --kiosk:#c8ccd2; --kiosk-roof:#8f969f; --carport:#8a939e; --carport-roof:#6b7480;
  --shadow:0 1px 2px rgba(16,24,40,.06), 0 4px 16px rgba(16,24,40,.06);
}
[data-bs-theme="dark"] #efv-root{
  --bg:#15171a; --surface:#212529; --surface-2:#2a2f34; --border:#3a4148; --text:#e8ecef; --muted:#9aa5b1;
  --accent:#22c3e6; --accent-soft:rgba(34,195,230,.12);
  --warn:#ffc107; --warn-soft:rgba(255,193,7,.07); --warn-line:#c99a06;
  --danger:#ff6b6b; --danger-soft:rgba(255,107,107,.07); --danger-line:#c9505a;
  --ok:#3ddc84; --ok-soft:rgba(61,220,132,.08); --ok-line:#2e9e62;
  --info:#22c3e6; --info-soft:rgba(34,195,230,.1);
  --src-warm:#2dd4bf; --src-cold:#5b8cff;
  --chip-bg:rgba(16,21,28,.86); --chip-line:rgba(255,255,255,.16); --chip-text:#eef3f7; --chip-muted:#a4afbb;
  --label-halo:rgba(0,0,0,.55);
  --soil-1:#5a4531; --soil-2:#4c3a29; --soil-3:#3f3022; --gw:rgba(47,111,179,.5); --pebble:rgba(0,0,0,.25); --bore:rgba(120,105,85,.55);
  --metal-1:#c3cad2; --metal-2:#8a939e; --cab-line:#5f6873; --tank-line:#6b7480;
  --furniture:#6d5f52; --furniture-2:#5c5046; --lamp:#a9b1bb;
  --pad:#4b5058; --unit:#b9c0c8; --unit-line:#6b7480; --grille:#4a525c; --grille-bg:#8d96a1;
  --moon-dark:#2b3350; --rain:#9fb8d6; --win-frame:#6b7480;
  --pv-cell:#16305a; --pv-cell-2:#22467e; --pv-frame:#8d96a1; --pv-line:rgba(255,255,255,.16);
  --cable-case:rgba(0,0,0,.55); --unknown:#7b8794;
  --kiosk:#8d949c; --kiosk-roof:#5c636b; --carport:#6b7480; --carport-roof:#4a525c;
  --shadow:0 1px 2px rgba(0,0,0,.3), 0 6px 20px rgba(0,0,0,.25);
}
#efv-root{color:var(--text);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,Ubuntu,sans-serif}
#efv-root *{box-sizing:border-box}
#efv-root .efv-card{background:var(--surface);border:1px solid var(--border);border-radius:16px;box-shadow:var(--shadow);overflow:hidden}
#efv-root .head{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;justify-content:space-between;padding:14px 18px}
#efv-root .title{display:flex;gap:12px;align-items:center}
#efv-root .title h2{margin:0;font-size:22px;font-weight:700;line-height:1.2;color:var(--accent)}
#efv-root .title .sub{color:var(--muted);font-size:13px}
#efv-root .badges{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
#efv-root .efv-badge{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700;line-height:1.45;padding:3px 10px;border-radius:999px;border:1px solid transparent}
#efv-root .b-ok{background:var(--ok-soft);color:var(--ok);border-color:var(--ok-line)}
#efv-root .b-warn{background:var(--warn-soft);color:var(--warn);border-color:var(--warn-line)}
#efv-root .b-danger{background:var(--danger-soft);color:var(--danger);border-color:var(--danger-line)}
#efv-root .b-info{background:var(--info-soft);color:var(--info);border-color:var(--info)}
#efv-root .b-muted{background:var(--surface-2);color:var(--muted);border-color:var(--border)}
#efv-root .dot{width:8px;height:8px;border-radius:50%;background:var(--ok)}
#efv-root .efv-vollbild{cursor:pointer;font-family:inherit}
#efv-root .efv-vollbild:hover{color:var(--text)}
/* Vollbild (Fernseher, Monitor, Tablet): nur Kopf und Bild, das Bild füllt den Bildschirm im Seitenverhältnis */
#efv-root.vollbild{background:var(--surface);overflow:hidden}
#efv-root.vollbild .efv-card{height:100vh;display:flex;flex-direction:column;border:0;border-radius:0;box-shadow:none}
#efv-root.vollbild .scene-wrap{flex:1 1 auto;min-height:0;border-bottom:0}
#efv-root.vollbild .efv-scene{width:100%;height:100%}
#efv-root.vollbild .legend,#efv-root.vollbild .statusbar,#efv-root.vollbild .panel,#efv-root.vollbild .foot{display:none}
#efv-root .scene-wrap{position:relative;border-top:1px solid var(--border);border-bottom:1px solid var(--border);background:var(--surface-2)}
#efv-root .efv-scene{display:block;width:100%;height:auto}
#efv-root .legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12px;color:var(--muted);padding:8px 18px}
#efv-root .legend i{display:inline-block;width:18px;height:4px;border-radius:2px;vertical-align:middle;margin-right:6px}
#efv-root .statusbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 18px;border-bottom:1px solid var(--border)}
#efv-root .pill{font-size:12.5px;padding:3px 10px;border-radius:999px;border:1px solid var(--border);color:var(--muted);background:var(--surface-2)}
#efv-root .pill b{color:var(--text)}
#efv-root .panel{background:var(--surface-2);padding:14px 18px}
#efv-root .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(168px,1fr));gap:10px}
#efv-root .val{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:9px 12px;text-align:center;position:relative}
#efv-root .val .l{font-size:12.5px;color:var(--muted)}
#efv-root .val .v{font-size:19px;font-weight:700;margin-top:2px}
#efv-root .val .s{font-size:12px;color:var(--muted);font-weight:400}
#efv-root .val .farbe{position:absolute;left:0;top:10px;bottom:10px;width:4px;border-radius:0 3px 3px 0}
#efv-root .val.warnung{border-color:var(--warn-line);animation:efv-blink 1.6s ease-in-out infinite}
#efv-root .note{font-size:12.5px;color:var(--muted);margin:10px 0 0}
#efv-root .foot{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 18px;font-size:12.5px;color:var(--muted);flex-wrap:wrap}

/* Szene */
#efv-root .hill-far{fill:var(--hill-far)}#efv-root .hill-near{fill:var(--hill-near)}#efv-root .grass{fill:var(--grass)}
#efv-root .soil1{fill:var(--soil-1)}#efv-root .soil2{fill:var(--soil-2)}#efv-root .soil3{fill:var(--soil-3)}
#efv-root .gw{fill:var(--gw)}#efv-root .pebble{fill:var(--pebble)}#efv-root .bore{fill:var(--bore)}
#efv-root .wall{fill:var(--wall);stroke:rgba(128,128,128,.35);stroke-width:1.5}
#efv-root .roof{fill:var(--roof);stroke:rgba(128,128,128,.35);stroke-width:1.5}
#efv-root .roof-line{stroke:rgba(0,0,0,.12);stroke-width:1}
#efv-root .room{fill:var(--room)}#efv-root .tech-room{fill:var(--room-tech)}#efv-root .wall-inner{fill:var(--wall-inner)}#efv-root .slab{fill:var(--slab)}
#efv-root .cabinet{fill:url(#efvMetal);stroke:var(--cab-line);stroke-width:1.2}
#efv-root .display{fill:#0f1a14}#efv-root .display.wp-an,#efv-root .display.wr-an{fill:#22c55e}#efv-root .display-text{font:600 9px ui-monospace,Consolas,monospace;fill:#7cffb2}
#efv-root .cab-label{font:600 9px system-ui,sans-serif;fill:#2c3440}
#efv-root .grille-line{stroke:var(--cab-line);stroke-width:1.5}
#efv-root .unit{fill:var(--unit);stroke:var(--unit-line);stroke-width:1.2}#efv-root .pad{fill:var(--pad)}
#efv-root .grille-ring{fill:var(--grille-bg);stroke:var(--grille);stroke-width:3}
#efv-root .blades path{fill:var(--grille)}#efv-root .blades{transform-box:fill-box;transform-origin:center}
#efv-root .fan-on .blades{animation:efv-spin .7s linear infinite}
#efv-root .vent{stroke:var(--unit-line);stroke-width:2}
#efv-root .pv-rahmen{fill:var(--pv-frame)}
#efv-root .pv-modul{fill:url(#efvPvGrad);stroke:var(--pv-frame);stroke-width:1}
#efv-root .pv-zelle{stroke:var(--pv-line);stroke-width:.8}
#efv-root .schiene{stroke:var(--cab-line);stroke-width:2}
#efv-root .kiosk{fill:var(--kiosk);stroke:rgba(0,0,0,.18)}#efv-root .kiosk-roof{fill:var(--kiosk-roof)}
#efv-root .mast{stroke:var(--grille);stroke-width:1.6;fill:none;opacity:.55}
#efv-root .draht{stroke:var(--grille);stroke-width:1;fill:none;opacity:.45}
#efv-root .carport-post{fill:var(--carport)}#efv-root .carport-roof{fill:var(--carport-roof);stroke:rgba(0,0,0,.2)}
#efv-root .tank{stroke:var(--tank-line);stroke-width:1.5}
#efv-root .hs-stab{fill:none;stroke:#8a5a2b;stroke-width:3;stroke-linecap:round}
#efv-root .hs-an .hs-stab{stroke:#ff7a1a;filter:drop-shadow(0 0 3px #ff9d4d);animation:efv-glut 1.8s ease-in-out infinite}
#efv-root .akku-rahmen{fill:var(--surface-2);stroke:var(--cab-line);stroke-width:1.4}
#efv-root .akku-trenn{stroke:var(--cab-line);stroke-width:1}
#efv-root .reserve{stroke:#dc3545;stroke-width:1.4;stroke-dasharray:3 2}
#efv-root .akku-soc,#efv-root .tank-temp{font-weight:700;font-family:system-ui,sans-serif;fill:var(--chip-text);paint-order:stroke;stroke:var(--label-halo);stroke-width:2.5px}
#efv-root .socket{fill:var(--surface);stroke:var(--cab-line);stroke-width:1.2}
#efv-root .breaker{fill:#cfd6de;stroke:#9aa4b1;stroke-width:.6}
#efv-root .win-frame{fill:var(--win-frame)}
#efv-root .sofa{fill:var(--furniture)}#efv-root .sofa2{fill:var(--furniture-2)}
#efv-root .lamp-stand{stroke:var(--lamp);stroke-width:3}#efv-root .lamp-shade{fill:#e9dcc0}
#efv-root .klima-innen{fill:#f4f6f8;stroke:#aab3bd;stroke-width:1.2}
#efv-root .kalt path{fill:none;stroke:#7cc8ff;stroke-width:2;stroke-linecap:round;opacity:0}
#efv-root .klima-an .kalt path{animation:efv-kalt 2.4s ease-in-out infinite}
#efv-root .auto-glas{fill:#9fc3e6;opacity:.85}
[data-bs-theme="dark"] #efv-root .auto-glas{fill:#5d7896}
#efv-root .rad{fill:#20252b}#efv-root .felge{fill:#b9c0c8}
#efv-root .ladeklappe{fill:#ffd23f;opacity:0}
#efv-root .auto-laedt .ladeklappe{opacity:1;animation:efv-puls 1.6s ease-in-out infinite}
#efv-root .wb-led{transition:fill .3s}
#efv-root .wb-laedt .wb-led{animation:efv-puls 1.6s ease-in-out infinite}
#efv-root .wb-rahmen{fill:none;stroke:none}
#efv-root .lade-symbol{pointer-events:auto}
#efv-root .wb-unbekannt .wb-rahmen{stroke:var(--warn-line);stroke-width:3;fill:none;animation:efv-blink 1.4s ease-in-out infinite}
#efv-root .lbl{font:600 11px system-ui,sans-serif;fill:var(--chip-text);paint-order:stroke;stroke:var(--label-halo);stroke-width:3px}
#efv-root .aussen{font:600 13px system-ui,sans-serif;fill:var(--chip-text);paint-order:stroke;stroke:var(--label-halo);stroke-width:3.5px}
#efv-root .lbl-s{font:600 9.5px system-ui,sans-serif;fill:var(--chip-muted);paint-order:stroke;stroke:var(--label-halo);stroke-width:2.5px}
#efv-root .chip .bg{fill:var(--chip-bg);stroke:var(--chip-line)}
#efv-root .chip.unbekannt .bg{stroke:var(--warn-line);stroke-dasharray:4 3}
#efv-root .chip.warnung .bg{stroke-width:2.2;stroke-dasharray:none;animation:efv-blink 1.6s ease-in-out infinite}
#efv-root .c-lbl{font:600 8.5px system-ui,sans-serif;fill:var(--chip-muted);letter-spacing:.02em}
#efv-root .c-val{font:700 10.5px system-ui,sans-serif;fill:var(--chip-text)}
#efv-root .c-sub{font:500 8px system-ui,sans-serif;fill:var(--chip-muted)}
#efv-root .m .c-lbl{font-size:12.5px}
#efv-root .m .c-val{font-size:16.5px}
#efv-root .m .c-sub{font-size:12px}
#efv-root .phase-bg{fill:rgba(128,128,128,.22)}
#efv-root .wrap-mark{fill:var(--chip-muted);opacity:.8}
#efv-root .naht{stroke:var(--border);stroke-width:1;stroke-dasharray:4 4}

/* Leitungen: Mantel, Ader, laufende Punkte (nur bei belegtem Messwert) */
#efv-root .k-case{fill:none;stroke:var(--cable-case);stroke-linecap:round;stroke-linejoin:round}
#efv-root .k-core{fill:none;stroke-linecap:round;stroke-linejoin:round}
#efv-root .k-flow{fill:none;stroke:#fff;stroke-linecap:round;stroke-linejoin:round;opacity:0}
#efv-root .kabel.on .k-flow{opacity:.95;animation-duration:var(--dur,1s);animation-timing-function:linear;animation-iteration-count:infinite}
#efv-root .kabel.on.g10 .k-flow{stroke-dasharray:0 10;animation-name:efv-g10}
#efv-root .kabel.on.g15 .k-flow{stroke-dasharray:0 15;animation-name:efv-g15}
#efv-root .kabel.on.g20 .k-flow{stroke-dasharray:0 20;animation-name:efv-g20}
#efv-root .kabel.on.g30 .k-flow{stroke-dasharray:0 30;animation-name:efv-g30}
#efv-root .kabel.rev .k-flow{animation-direction:reverse}
#efv-root .kabel:not(.on) .k-core{opacity:.5}
#efv-root .kabel.unbekannt .k-core{stroke:var(--unknown)!important;stroke-dasharray:5 5;opacity:.9}
#efv-root .rohr{fill:none;stroke-width:4;stroke-linecap:round;stroke-linejoin:round;opacity:.75}
@keyframes efv-g10{to{stroke-dashoffset:-10}}
@keyframes efv-g15{to{stroke-dashoffset:-15}}
@keyframes efv-g20{to{stroke-dashoffset:-20}}
@keyframes efv-g30{to{stroke-dashoffset:-30}}
@keyframes efv-spin{to{transform:rotate(360deg)}}
@keyframes efv-puls{0%,100%{opacity:1}50%{opacity:.35}}
@keyframes efv-blink{0%,100%{opacity:1}50%{opacity:.3}}
@keyframes efv-glut{0%,100%{opacity:1}50%{opacity:.7}}
@keyframes efv-kalt{0%{opacity:0;transform:translateY(-2px)}40%{opacity:.85}100%{opacity:0;transform:translateY(12px)}}
@keyframes efv-drift{from{transform:translateX(-30px)}to{transform:translateX(30px)}}
@keyframes efv-fall{0%{transform:translate(0,-40px);opacity:0}15%{opacity:.85}100%{transform:translate(-10px,40px);opacity:0}}
@keyframes efv-snowfall{0%{transform:translate(0,-60px);opacity:0}10%{opacity:.95}100%{transform:translate(14px,90px);opacity:0}}
#efv-root .drift{animation:efv-drift 80s ease-in-out infinite alternate}
#efv-root .cloud use{fill:var(--cloud)}
#efv-root .drop{stroke:var(--rain);stroke-width:1.6;stroke-linecap:round;animation:efv-fall .9s linear infinite}
#efv-root .flake{fill:#fff;animation:efv-snowfall 7s linear infinite}
@media (prefers-reduced-motion:reduce){#efv-root .efv-scene *,#efv-root .val.warnung{animation:none!important}#efv-root .kabel.on .k-flow{opacity:.95}}
#efv-root.paused .efv-scene *,#efv-root.paused .val.warnung{animation-play-state:paused!important}
@media (max-width:640px){#efv-root .head{padding:12px 12px}#efv-root .title h2{font-size:19px}#efv-root .panel{padding:12px}#efv-root .statusbar,#efv-root .legend,#efv-root .foot{padding-left:12px;padding-right:12px}#efv-root .grid{grid-template-columns:repeat(2,1fr);gap:8px}}
/* Animationen laufen bei jeder Aktualisierung der Messwerte ohne Sprung weiter */
#efv-root .efv-scene *,#efv-root .val.warnung{animation-delay:var(--efv-phase,0s)}
#efv-root{min-height:120px}
</style>
<script type="application/json" id="efv-state"><?= $json ?></script>
<div id="efv-root" aria-live="off"></div>
<noscript><div class="alert alert-info">Das Anlagenbild braucht JavaScript.</div></noscript>
<?= e3dcSceneSkyScript() ?>
<script src="<?= efv_h(getAssetUrl('energiefluss_vorschau.js')) ?>" defer></script>
<?php
    return (string)ob_get_clean();
}

} // Ende function_exists('efv_render')

if (!defined('EFV_LIBRARY_ONLY')) {
    if (!function_exists('requireWebAuth')) {
        require_once __DIR__ . '/helpers.php';
    }
    requireWebAuth(false);
    $efvConfResult = loadE3dcConfig();
    $efvConf = (empty($efvConfResult['error']) && is_array($efvConfResult['config'] ?? null)) ? $efvConfResult['config'] : [];
    $efvAllowed = efv_page_allowed($efvConf);
    if (!$efvAllowed['ok']) {
        echo '<div class="alert alert-info">' . efv_h($efvAllowed['why']) . '</div>';
    } else {
        echo efv_render(efv_client_config($efvConf, time(),
            efv_read_json('/var/www/html/ramdisk/weather_alerts.json'), getEnergyFlowUiConfig()));
    }
}
