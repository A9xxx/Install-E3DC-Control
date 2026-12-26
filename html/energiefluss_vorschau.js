/*
 * Energiefluss als Anlagenbild (Vorschau): nur Anzeige, keine Bedienung.
 * Zeichnet PV, Netz, Hauskraftwerk mit Akku, Haus und die konfigurierten Verbraucher als Bild.
 * Messwerte kommen aus der laufenden Abfrage des Dashboards (Ereignis „e3dc:live-data“ aus solar.js),
 * dieselben Werte und dieselbe Messfrist der Wallboxen; es gibt keine eigene Abfrage.
 * Fehlt ein Messwert, steht „--“ mit Grund; Punkte laufen nur bei gemessenem Fluss ab 15 W.
 */
(function (global) {
  'use strict';
  const SCHWELLE_W = 15;                       // wie solar.js updateFlow: |W| < 15 zeigt keinen Fluss
  const FARBE = {                              // energyFlowDefaultColors() in helpers.php
    pv: '#ffc107', external_pv: '#22c55e', grid: '#6c757d', grid_import: '#ef4444', grid_export: '#2ecc71',
    home: '#0dcaf0', battery: '#198754', battery_charge: '#2ecc71', wallbox: '#2ecc71', wallbox2: '#34d399',
    heatpump: '#f97316', heater: '#fd7e14', climate: '#38bdf8', generation: '#22c55e', consumption: '#0dcaf0',
    unbekannt: '#94a3b8', niedrig: '#dc3545'
  };
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  function zahl(x) {
    if (typeof x === 'number') return Number.isFinite(x) ? x : null;
    if (typeof x === 'string' && x.trim() !== '' && Number.isFinite(Number(x))) return Number(x);
    return null;
  }
  const wahr = (v) => ['1', 'true', 'yes', 'on', 'ja', 'ein'].includes(String(v ?? '').trim().toLowerCase());
  function fmtW(w) {                           // formatWatts() in solar.js, ohne HTML
    if (w === null || w === undefined || !Number.isFinite(w)) return '--';
    if (Math.abs(w) >= 1000) return (w / 1000).toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' kW';
    return Math.round(w).toLocaleString('de-DE') + ' W';
  }
  const fmtZ = (x, d = 1) => (x === null || !Number.isFinite(x)) ? '--' : x.toLocaleString('de-DE', { minimumFractionDigits: d, maximumFractionDigits: d });
  const wert = (v, why) => ({ v: (v === null || v === undefined || !Number.isFinite(v)) ? null : v, why: (v === null || v === undefined || !Number.isFinite(v)) ? why : '' });
  function liste(a) { return a.length <= 1 ? a.join('') : a.slice(0, -1).join(', ') + ' und ' + a[a.length - 1]; }
  function richtung(a) {
    if (a === null || !Number.isFinite(a)) return '';
    const n = ((Math.round(a / 45) % 8) + 8) % 8;
    return ['Süd', 'Südwest', 'West', 'Nordwest', 'Nord', 'Nordost', 'Ost', 'Südost'][n];
  }
  // Wärmequelle: Zuordnung wie e3dcNormalizeHeatSourceType(), zusätzlich der Rohwert „kollektor“ als Flachkollektor
  function wpArt(raw) {
    const v = String(raw ?? '').trim().toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss').replace(/[-/ ]/g, '_');
    if (v === 'kollektor') return 'kollektor';
    const map = { sole: 'sole', brine: 'sole', ground: 'sole', earth: 'sole', erdreich: 'sole', erdsonde: 'sole', geothermal: 'sole',
      water: 'wasser', grundwasser: 'wasser', groundwater: 'wasser', direct: 'direkt', direct_evaporation: 'direkt', direktverdampfung: 'direkt', air: 'luft', luft: 'luft' };
    return map[v] || 'offen';
  }
  const WP_ART_TEXT = { luft: 'Luft/Wasser', sole: 'Sole/Wasser (Erdsonde)', kollektor: 'Sole/Wasser (Flachkollektor)', wasser: 'Wasser/Wasser (Brunnen)', direkt: 'Direktverdampfung', offen: 'Wärmequelle nicht eingestellt' };
  const WP_HERSTELLER = { 0: 'Luxtronik', 1: 'iDM Navigator', 3: 'Shelly Pro3EM', 4: 'Stiebel Eltron ISG', 5: 'Dimplex WPM', 6: 'E3DC-Leistungsmesser', 7: 'MQTT', 8: 'OVUM MIRA' };
  const wpModus = (m) => ({ 'WW': 'Warmwasser', 'WW + Kühlen': 'Warmwasser und Kühlen', 'unbekannt': 'Betriebsart --' }[m] || m || 'Betriebsart --');
  // Anzeigenamen der Wallbox-Typen (Typschlüssel wie helpers.php); ein unbekannter Schlüssel erscheint nie roh, sondern als „Wallbox“
  const WB_TYP = { openwb: 'openWB', openwb_pro: 'openWB Pro', goe: 'go-e', 'go-e': 'go-e', native: 'E3DC', e3dc: 'E3DC', e3dc_easy: 'E3DC', e3dc_easy_connect: 'E3DC',
    e3dc_legacy: 'E3DC', e3dc_efy: 'E3DC', e3dc_auto: 'E3DC', e3dc_multi: 'E3DC Multi', e3dc_multi_connect: 'E3DC Multi', e3dc_multi_connect_ii: 'E3DC Multi', shelly: 'Shelly' };
  const INKL_KURZ = { wallbox: 'Wallbox', wp: 'WP', climate: 'Klima', heater: 'Heizstab' };
  const WB_GRUND = { measurement_expired_or_invalid_time: 'Messung veraltet', measurement_missing: 'keine Messung', measurement_power_missing: 'Leistung fehlt in der Messung', measurement_identity_or_source_unproven: 'Messquelle nicht bestätigt', measurement_missing_or_ambiguous: 'Messung fehlt oder ist mehrdeutig' };

  // ---------------------------------------------------------------------------------------------
  // Modell: dieselbe Aufteilung wie das heutige Dashboard (solar.js), nur Anzeige
  // ---------------------------------------------------------------------------------------------
  function wbUnbekannt(L, p, jetzt) {          // wallboxObservationUnknown() + expireWallboxMeasurement()
    if (L[p + '_measure_only'] === true) return zahl(L[p]) === null;
    let r = L[p + '_measurement'];
    if (r && r.schema_version === 'wallbox_measurement_v1' && r.sample_valid === true) {
      const ok = Number.isFinite(jetzt) && Number.isFinite(r.sample_ts) && r.sample_ts > 0 && Number.isFinite(r.valid_until_ts)
        && jetzt - r.sample_ts >= -2 && jetzt - r.sample_ts <= 10 && jetzt <= r.valid_until_ts;
      if (!ok) r = Object.assign({}, r, { valid: false, reason: 'measurement_expired_or_invalid_time' });
    }
    return !r || r.valid !== true || L[p + '_power_valid'] !== true || zahl(L[p]) === null;
  }
  function wbSchloss(L, p) {                   // wallboxLockIndicatorState()
    if (L[p + '_status_valid'] === false) return null;
    const gemessen = L[p + '_locked_source'] === 'measured';
    if (gemessen && L[p + '_locked'] === true) return 'verriegelt';
    if (L[p + '_plug'] !== true) return null;
    if (gemessen && L[p + '_locked'] === false) return 'offen';
    if (!gemessen) return 'stecker';
    return null;
  }

  function modell(sc) {
    const L = sc.live || {}, K = sc.konfiguration || {};
    const jetzt = zahl(L.server_now_ts) ?? zahl(L.ts);
    const M = { sc, L, K, jetzt, el: {} };
    const HAUS = String(K.haus_label || '') || 'Haus';
    M.alterS = (zahl(L.ts) !== null && jetzt !== null) ? Math.max(0, Math.round(jetzt - L.ts)) : null;
    M.lat = zahl(K.hoehe) ?? 50; M.lon = zahl(K.laenge) ?? 10;
    M.zeitMs = (zahl(L.ts) ?? Date.now() / 1000) * 1000;
    M.wetter = szeneWetter(K.wetter, jetzt);

    // ---- PV (livePvSourceInfo, updateEnergyFlowPvNodes) ----
    const totalRaw = L.pv_valid === false ? null : zahl(L.pv_total_w ?? L.pv);
    const hatExtKey = Object.prototype.hasOwnProperty.call(L, 'pv_external_power_valid');
    const extRaw = zahl(L.pv_external_w);
    const extGueltig = L.pv_external_power_valid === true || (!hatExtKey && extRaw !== null);
    const total = totalRaw !== null ? Math.max(0, totalRaw) : null;
    const extern = (extGueltig && extRaw !== null && total !== null) ? Math.max(0, Math.min(extRaw, total)) : 0;
    const e3dc = total !== null ? Math.max(0, total - extern) : null;
    // Dachflächen liefert der Server (efv_flaechen: Flächentabelle, sonst Dachflächen-Zeilen)
    const flaechen = (Array.isArray(K.flaechen) ? K.flaechen : []).map(f => ({
      nr: zahl(f.nr), name: String(f.name || ''), neig: zahl(f.neig), azi: zahl(f.azi), kwp: zahl(f.kwp),
      kopplung: String(f.kopplung || ''),
      strings: String(f.strings || '').split(/[\s,;]+/).map(s => parseInt(s, 10)).filter(n => n >= 1) }));
    const dcFl = flaechen.filter(f => f.kopplung !== 'EXTERNAL_AC');
    const acFl = flaechen.filter(f => f.kopplung === 'EXTERNAL_AC');
    const extSichtbar = L.pv_external_topology_present === true || L.pv_external_capable === true || acFl.length > 0;
    const mainPv = extSichtbar ? e3dc : total;
    const dach = (dcFl.length ? dcFl : [{ nr: 1, neig: null, azi: null, kwp: null, kopplung: '', strings: [] }]).slice(0, 2);
    const stringW = (n) => n === 1 ? (L.dc0_w_valid === true ? zahl(L.dc0_w) : null)
      : (n === 2 ? (L.dc1_w_valid === true ? zahl(L.dc1_w) : null) : null);
    const alleStr = dach.flatMap(f => f.strings);
    const zugeordnet = dach.length > 1 && dach.every(f => f.strings.length && f.strings.every(n => n === 1 || n === 2))
      && new Set(alleStr).size === alleStr.length;
    const pvGrund = 'PV-Leistung vom E3DC fehlt oder ist ungültig';
    dach.forEach((f, i) => {
      // Nur Fläche und Richtung; Neigung und kWp zeigt das Bild nicht
      f.titel = (f.name || 'Fläche ' + f.nr) + (richtung(f.azi) ? ' · ' + richtung(f.azi) : '');
      if (total === null) f.w = wert(null, pvGrund);
      else if (dach.length === 1) f.w = wert(mainPv, '');
      else if (zugeordnet && f.strings.every(n => stringW(n) !== null)) f.w = wert(f.strings.reduce((s, n) => s + stringW(n), 0), '');
      else if (zugeordnet) f.w = wert(null, 'Strangleistung dieser Fläche wird nicht gültig gemeldet');
      else f.w = wert(null, 'Strings dieser Fläche sind keiner Messung zugeordnet; gemessen ist nur die Summe');
    });
    const inklExt = extSichtbar && !extGueltig && total !== null;
    M.pv = {
      dach, zugeordnet, mehrDc: Math.max(0, dcFl.length - 2),
      haupt: wert(mainPv, pvGrund),
      hauptTitel: inklExt ? 'E3DC-PV inkl. Zusatz-WR' : (dach.length > 1 ? 'E3DC-PV (' + dach.length + ' Flächen)' : 'E3DC-PV'),
      inklExt, total: wert(total, pvGrund),
    };
    // Zusatz-WR nur mit seiner Gesamtleistung: ohne Richtung und ohne kWp seiner Flächen
    M.ext = {
      sichtbar: extSichtbar,
      titel: 'Zusatz-WR',
      w: extGueltig ? wert(extern, '') : wert(null, total === null ? pvGrund : 'Momentanleistung des Zusatz-WR derzeit ungültig oder nicht verfügbar'),
    };
    M.erzeugung = { sichtbar: extSichtbar, w: wert(Number.isFinite(mainPv) ? Math.max(0, mainPv) + Math.max(0, M.ext.w.v ?? 0) : null, pvGrund) };

    // ---- Netz und Hausanschluss ----
    const netz = (L.grid_valid === false || L.grid_power_valid === false) ? null : zahl(L.grid);
    const ph = [zahl(L.grid_p1), zahl(L.grid_p2), zahl(L.grid_p3)];
    const phOk = ph.every(x => x !== null);
    const sicherung = zahl(K.grid_max_amps);
    // Netzfrequenz mit derselben Auswahl wie der Dialog „Grid Health“ (solar.js); ohne gültigen Wert keine Zahl
    const fq = typeof resolveGridFrequencyDisplay === 'function' ? resolveGridFrequencyDisplay(L) : null;
    M.netz = {
      frequenz: fq && fq.valid ? fq.frequencyHz : null,
      frequenzText: fq && fq.valid ? fmtZ(fq.frequencyHz, 2) + ' Hz' : '',
      frequenzHinweis: fq && fq.valid ? fq.message : '',
      w: wert(netz, 'Kein gültiger Netzwert vom E3DC-Leistungsmesser'),
      text: netz === null ? 'Netz' : (netz > SCHWELLE_W ? 'Bezug' : (netz < -SCHWELLE_W ? 'Einspeisung' : 'Netz')),
      farbe: netz === null ? FARBE.unbekannt : (netz < -15 ? FARBE.grid_export : (netz > 15 ? FARBE.grid_import : FARBE.grid)),
      phasenA: phOk ? ph.map(w => Math.abs(w) / 230) : null,
      // Richtung je Phase für die Beschriftung: Einspeisung mit „−“, Bezug ohne; der Balken bleibt der Betrag (Sicherungslast)
      phasenText: phOk ? ph.map((w, i) => 'L' + (i + 1) + ' ' + (w < -SCHWELLE_W ? '−' : '') + fmtZ(Math.abs(w) / 230, 1) + ' A') : null,
      phasenGrund: phOk ? '' : 'Keine Phasenwerte vom E3DC-Leistungsmesser',
      // Netzspannung je Phase vom Wurzelzähler (gleiche Quelle wie der Strom); fehlt ein Wert oder ist er 0, entfällt die Zeile.
      phasenV: (v => v.every(x => x !== null && x > 0) ? v : null)([zahl(L.grid_v1), zahl(L.grid_v2), zahl(L.grid_v3)]),
      sicherung,
      preis: zahl(L.price_ct), preisStufe: L.price_level || null,
    };

    // ---- Akku (getBatStatus) ----
    const bat = L.bat_valid === false ? null : zahl(L.bat);
    const hbs = L.house_battery_soc;
    let soc = (hbs && zahl(hbs.value) !== null) ? zahl(hbs.value) : (L.soc_valid === false ? null : zahl(L.soc));
    if (soc !== null && (soc < 0 || soc > 100)) soc = null;
    const reserve = zahl(L.notstrom_reserve);
    const niedrig = soc !== null && soc <= (reserve || 0) + 10;
    let bFarbe = FARBE.unbekannt;
    if (bat !== null && soc !== null) bFarbe = bat > 0 ? FARBE.battery_charge : (bat < 0 ? (niedrig ? FARBE.niedrig : FARBE.battery) : (niedrig ? FARBE.niedrig : FARBE.grid));
    else if (bat !== null) bFarbe = bat > 0 ? FARBE.battery_charge : FARBE.battery;
    M.akku = {
      w: wert(bat, 'Keine gültige Akkuleistung vom E3DC'),
      soc: wert(soc, 'Kein gültiger Ladestand vom E3DC'),
      reserve, niedrig, farbe: bFarbe,
      text: bat === null ? 'Akku' : (bat > SCHWELLE_W ? 'Akku lädt' : (bat < -SCHWELLE_W ? 'Akku entlädt' : 'Akku ruht')),
      regel: String(L.storage_state_label || ''),
    };

    // ---- Wärmepumpe ----
    const wpTyp = String(K.wp_type ?? L.wp_type ?? '-1');
    const wpSichtbar = K.wp_aktiv === true || (wpTyp === '7' && zahl(L.wp) !== null);
    const wpUnb = wpSichtbar && (L.wp_power_valid === false || L.wp === null || L.wp === undefined);
    const wpW = wpUnb ? null : zahl(L.wp);
    const art = wpArt(K.wp_source_type);
    M.wp = {
      sichtbar: wpSichtbar, art, artText: WP_ART_TEXT[art], hersteller: WP_HERSTELLER[wpTyp] || 'Wärmepumpe',
      w: wert(wpW, String(L.wp_power_reason || '') || 'Leistung der Wärmepumpe unbekannt'),
      geschaetzt: L.wp_power_estimated === true,
      modus: String(L.wp_mode_text || ''),
      laeuft: L.wp_compressor_running === true || (L.wp_compressor_running == null && (wpW ?? 0) >= 300),
      ww: zahl(L.wp_ww_temp), boost: L.wp_boost_active === true,
    };
    // ---- Außentemperatur: dieselbe Quelle wie die Kopfzeile, Mittel und Jahreszeit wie die Wärmepumpenseite.
    // Nur mit gültigem Messwert; ohne Wert bleibt die Zeile weg (kein Ersatzwert). Die Frische regelt die Quelle selbst
    // (wp_live_fresh ist außer bei Stiebel, MQTT und OVUM immer false und sperrt deshalb nicht).
    const aussenT = zahl(L.wp_zuluft_temp ?? L['Außentemperatur']);
    const aussenOk = aussenT !== null && aussenT >= -60 && aussenT <= 70;
    const mittelT = L.wp_season_temperature_source === 'mittel' ? zahl(L.wp_season_temp) : null;
    const jahreszeit = (L.wp_season_label === 'Winter' || L.wp_season_label === 'Sommer') ? L.wp_season_label : '';
    M.aussen = aussenOk ? {
      text: 'Außen ' + fmtZ(aussenT, 1) + ' °C' + (mittelT !== null ? ' · Ø ' + fmtZ(mittelT, 1) + ' °C' : '') + (jahreszeit ? ' · ' + jahreszeit : ''),
      tip: 'Außentemperatur' + (mittelT !== null ? ', Ø gemittelt' : '') + (jahreszeit && L.wp_season_hint ? ' · ' + jahreszeit + ': ' + String(L.wp_season_hint) : ''),
    } : null;

    // ---- Heizstab ----
    const hsSichtbar = K.heizstab_aktiv === true;
    const hsRoh = zahl(L.hs_power);
    M.hs = {
      sichtbar: hsSichtbar,
      w: wert((hsRoh !== null && hsRoh >= 0) ? hsRoh : null, 'Heizstab meldet keine gültige Leistung'),
      wasser: zahl(L.elwa_water_temp_c), ziel: zahl(L.elwa_target_temp_c),
    };

    // ---- Klima (climateLivePower) ----
    const klSichtbar = wahr(K.climate_enable);
    const klW = L.climate_power_valid === false ? null : Math.max(0, zahl(L.climate_power_w ?? L.climate) ?? 0);
    const meters = Array.isArray(L.climate_meters) ? L.climate_meters : [];
    M.klima = {
      sichtbar: klSichtbar,
      w: wert(klW, String(L.climate_reason || '') || 'Klima-Messung ungültig'),
      geraete: meters.map(m => (m.name || 'Klima') + ': ' + (m.power_valid && zahl(m.power_w) !== null ? fmtW(zahl(m.power_w)) : 'unbekannt')),
      anzahl: meters.length || 1,
    };

    // ---- Wallboxen ----
    const fahrzeuge = Array.isArray(L.vehicles) ? L.vehicles : [];
    M.wb = [1, 2].map(slot => {
      const p = slot === 1 ? 'wb' : 'wb2';
      const konf = L[p + '_configured'] === true || L[p + '_configured'] === 1;
      if (!konf) return { slot, sichtbar: false };
      const typ = String(L[slot === 1 ? 'wb_native_type' : 'wb2_native_type'] || '').toLowerCase();
      const extern = L['is_external_' + p] === true;
      const unb = wbUnbekannt(L, p, jetzt);
      const roh = unb ? null : zahl(L[p]);
      let fluss = (unb || (L.house_includes_unknown_wallbox === true && extern)) ? null : roh;
      if (slot === 2 && L.wb_measurement && L.wb2_measurement && L.wb_measurement.identity
          && L.wb_measurement.identity === L.wb2_measurement.identity && L.wb_measurement.valid && L.wb2_measurement.valid) fluss = 0;
      const rec = L[p + '_measurement'] || {};
      const ursache = WB_GRUND[rec.reason] || WB_GRUND[L[p + '_power_reason']] || '';
      const statusOk = L[p + '_status_valid'] !== false;
      const steckt = statusOk && (L[p + '_plug'] === true || L[p + '_locked'] === true || L[p + '_charging'] === true);
      const auto = fahrzeuge.filter(v => parseInt(v.wb_slot || 0, 10) === slot && (v.is_plugged_in === true || v.is_charging === true));
      const fz = auto.find(v => zahl(v.soc) !== null) || auto[0] || null;
      // Kurzname im Bild: eigene Beschriftung aus dem Energiefluss des Dashboards, sonst „WB 1“ bzw. „WB 2“
      const eigen = String(K[slot === 1 ? 'wb_label' : 'wb2_label'] || '').trim();
      return {
        slot, sichtbar: true, typ, typText: WB_TYP[typ] || 'Wallbox', extern,
        titel: 'Wallbox ' + slot, kurz: eigen && eigen !== 'Wallbox ' + slot ? eigen : 'WB ' + slot, unbekannt: unb,
        w: wert(roh, 'Wallboxmessung unbekannt' + (ursache ? ': ' + ursache : ' – Verbindung bzw. Sicherung der Wallbox prüfen')
          + '. Ohne Messwert regelt der Hausakku wie ohne diese Wallbox; die Notstromreserve bleibt geschützt.'),
        fluss, statusOk, steckt, schloss: wbSchloss(L, p),
        autoName: fz ? String(fz.name || 'Fahrzeug') : 'Fahrzeug',
        autoSoc: wert(fz ? zahl(fz.soc) : null, 'Ladestand des Fahrzeugs unbekannt'),
        phasen: zahl(L[p + '_reported_phases']), sitzung: zahl(L[p + '_session_kwh']),
        farbe: unb ? FARBE.unbekannt : ((fluss ?? 0) < 0 ? FARBE.pv : (slot === 1 ? FARBE.wallbox : FARBE.wallbox2)),
      };
    });

    // ---- Haus: Hauswert und Kennzeichnung „inkl.“ ----
    const home = (L.home_valid === false) ? null : zahl(L.home);
    // Gemeinsame Regel mit dem Dashboard (solar.js energyFlowHouseIncludes): gleiche Verbraucher, gleiche Beschriftung
    const inklKeys = energyFlowHouseIncludes(L, { wp: wpSichtbar, heater: hsSichtbar });
    const inkl = inklKeys.map(k => INKL_KURZ[k] || k);
    // Verbraucher mit eigener Messung, die nicht im gezeigten Hauswert stecken
    const ohne = [];
    if (wpSichtbar && !inkl.includes('WP')) ohne.push('WP');
    if (klSichtbar && !inkl.includes('Klima')) ohne.push('Klima');
    if (hsSichtbar && !inkl.includes('Heizstab')) ohne.push('Heizstab');
    const wbGemessen = M.wb.filter(b => b.sichtbar && !b.unbekannt).length;
    if (wbGemessen) ohne.push(wbGemessen > 1 ? 'Wallboxen' : 'Wallbox');
    const hausTitel = energyFlowHouseLabel(inklKeys, HAUS);
    M.haus = {
      w: wert(home, 'Kein gültiger Hausverbrauch vom E3DC'),
      inkl, ohne,
      titel: hausTitel,
      // Karte mit einem enthaltenen Verbraucher: dieselbe Beschriftung wie Kachel und Dashboard
      titelKarte: inkl.length === 1 ? hausTitel : (inkl.length ? 'Haus inkl. Verbraucher' : HAUS),
      titelKurz: inkl.length === 1 && inkl[0].length <= 5 ? 'Haus inkl. ' + inkl[0] : (inkl.length ? 'Haus inkl. Verbr.' : HAUS),
      sub: inkl.length ? 'enthält ' + inkl.join(', ') : (ohne.length ? 'ohne ' + ohne.join(', ') : ''),
      grund: inkl.length ? 'Für ' + liste(inkl) + ' fehlt die Einzelmessung; ihr Verbrauch steckt im Hauswert und wird nicht zusätzlich gezeigt.' : '',
    };

    // ---- Verbrauch gesamt (updateEnergyFlowAggregates + energyFlowConsumptionValidity) ----
    const verbraucher = ['home'];
    if (wpSichtbar) verbraucher.push('wp');
    if (M.wb[0].sichtbar) verbraucher.push('wallbox');
    if (M.wb[1].sichtbar) verbraucher.push('wallbox2');
    if (hsSichtbar) verbraucher.push('hs');
    if (klSichtbar) verbraucher.push('climate');
    const known = v => (typeof v === 'number' || (typeof v === 'string' && v.trim() !== '')) && Number.isFinite(Number(v));
    const werte = {
      home: home ?? NaN,
      wallbox: M.wb[0].sichtbar ? (M.wb[0].fluss ?? NaN) : 0,
      wallbox2: M.wb[1].sichtbar ? (M.wb[1].fluss ?? NaN) : 0,
      wp: parseFloat(L.wp) || 0,
      hs: Math.max(0, L.hs_power || 0),
      climate: klW,
    };
    const gueltig = {
      home: known(L.home) && L.house_includes_unknown_wallbox !== true,
      wallbox: !M.wb[0].sichtbar || (!M.wb[0].unbekannt && known(L.wb)),
      wallbox2: !M.wb[1].sichtbar || (!M.wb[1].unbekannt && known(L.wb2)),
    };
    if (L.climate_power_valid !== undefined) gueltig.climate = L.climate_power_valid === true;
    const keys = ['home', 'wallbox', 'wallbox2', 'wp', 'hs', 'climate'];
    const unbek = keys.filter(k => gueltig[k] === false || werte[k] === null || (k === 'home' && werte[k] === undefined)
      || (werte[k] !== undefined && !Number.isFinite(Number(werte[k]))));
    const summe = unbek.includes('home') ? null : keys.filter(k => !unbek.includes(k))
      .reduce((s, k) => s + (k === 'home' ? Number(werte[k]) : Math.max(0, Number(werte[k] || 0))), 0);
    const NAME = { home: 'Haus', wallbox: 'Wallbox 1', wallbox2: 'Wallbox 2', wp: 'Wärmepumpe', hs: 'Heizstab', climate: 'Klima' };
    M.verbrauch = {
      sichtbar: verbraucher.length > 1,
      w: wert(summe, L.house_includes_unknown_wallbox === true ? 'Der Hauswert enthält eine Wallbox ohne Messung; die Summe ist deshalb unbekannt' : 'Hausverbrauch unbekannt'),
      untergrenze: summe !== null && unbek.length > 0,
      grund: unbek.length && summe !== null ? 'unvollständig: Leistung von ' + liste(unbek.map(k => NAME[k])) + ' unbekannt' : '',
    };

    // ---- Leitungen: positiver Wert = Fluss in Zeichenrichtung ----
    const F = {};
    const dachFluss = M.pv.dach.length > 1;
    if (dachFluss) M.pv.dach.forEach((f, i) => { F['pv' + (i + 1)] = { w: f.w.v, why: f.w.why, farbe: FARBE.pv }; });
    F.pv = { w: M.pv.haupt.v, why: M.pv.haupt.why, farbe: FARBE.pv };
    if (M.ext.sichtbar) F.ext = { w: M.ext.w.v, why: M.ext.w.why, farbe: FARBE.external_pv };
    F.netz = { w: M.netz.w.v, why: M.netz.w.why, farbe: M.netz.farbe };
    F.akku = { w: M.akku.w.v, why: M.akku.w.why, farbe: M.akku.farbe };
    if (M.verbrauch.sichtbar) F.verbrauch = { w: M.verbrauch.w.v, why: M.verbrauch.w.why || M.verbrauch.grund, farbe: FARBE.consumption };
    F.haus = { w: M.haus.w.v, why: M.haus.w.why, farbe: FARBE.home };
    if (wpSichtbar) F.wp = { w: M.wp.w.v, why: M.wp.w.why, farbe: M.wp.boost ? '#dc3545' : FARBE.heatpump };
    if (hsSichtbar) F.hs = { w: M.hs.w.v, why: M.hs.w.why, farbe: FARBE.heater };
    if (klSichtbar) F.klima = { w: M.klima.w.v, why: M.klima.w.why, farbe: FARBE.climate };
    M.wb.forEach(b => {
      if (!b.sichtbar) return;
      F['wb' + b.slot] = { w: b.fluss, why: b.w.why || (b.fluss === null ? 'Leistung steckt im Hauswert (Wallbox ohne Messung)' : ''), farbe: b.farbe };
      if (b.steckt) F['lade' + b.slot] = { w: b.fluss, why: b.w.why, farbe: b.farbe };
    });
    M.F = F;
    return M;
  }

  // Wetterlage der aktuellen Stunde vom Server (helpers.php e3dcSceneWeather, wie die WP-Vorschau);
  // nach ihrem Gültigkeitsende neutral, nie eine erfundene Wetterlage
  function szeneWetter(w, jetzt) {
    if (!w || typeof w !== 'object' || !w.wx || w.wx === 'none') return { wx: 'none', why: (w && w.why) || 'Keine Wetterdaten vorhanden' };
    const bis = zahl(w.valid_until);
    if (bis === null || jetzt === null || jetzt > bis) return { wx: 'none', why: 'Wetterdaten nicht mehr aktuell' };
    return { wx: String(w.wx), why: String(w.why || '') };
  }

  // ---------------------------------------------------------------------------------------------
  // Ebenen: Koordinaten je Ansicht (Desktop quer, Mobil hoch in zwei Bildstreifen)
  // ---------------------------------------------------------------------------------------------
  const DESKTOP = {
    name: 'desktop', w: 1200, h: 700, m: false, kabel: 4, mantel: 7.5, punkt: 3.6,
    streifen: [{ x: 0, y: 0, w: 1200, yG: 500, yEnd: 700 }],
    // Außentemperatur links oben im Himmel: frei von Karten, Dach und der Mittagssonne über dem Haus
    aussen: [16, 26],
    trafo: { x: 18, y: 432, w: 80, h: 68 }, mast: { x: 70, top: 312, base: 470, s: 1 },
    // Von links nach rechts: Netz und Zähler, Hauskraftwerk mit Akku, Verteiler in der Hausmitte, Verbraucher;
    // mit Innengerät steht der Speicher links und die Wärmepumpe rechts an der Außenwand (speicherInnen, wpInnen),
    // bei Luft-WP und ohne WP der Speicher rechts (speicher) neben der Außeneinheit
    haus: { x0: 220, x1: 790, yTop: 250, yG: 500, dach: [[204, 250], [806, 250], [724, 96], [286, 96]],
      oben: [236, 264, 774, 364], decke: [220, 364, 790, 378], unten: [236, 378, 774, 494], fenster: [552, 286, 592, 340],
      sofa: [356, 334], lampe: [262, 364], schacht: [308, 264, 34, 114] },
    felder2: [{ x: 308, y: 110, w: 188, h: 128, rows: 3, cols: 5 }, { x: 518, y: 110, w: 188, h: 128, rows: 3, cols: 5 }],
    felder1: [{ x: 370, y: 110, w: 276, h: 128, rows: 3, cols: 7 }],
    zaehler: [238, 392, 36, 78], e3dc: [298, 396, 56, 98], akku: [366, 442, 40, 52], verteiler: [466, 424, 76, 46],
    wpInnen: [704, 422, 46, 72], speicherInnen: [632, 422, 42, 72], speicher: [686, 422, 42, 72], steckdose: [474, 354],
    wpAussen: { x: 800, y: 415, s: 0.85 },
    // Wärmequelle im Garten direkt neben dem Haus, unter Außeneinheit bzw. Speicherseite
    quelle: { sonde: [880, 556, 36, 132], sondeLabel: [924, 640, 'start'], kollektor: [836, 996, 592, 668], kollektorLinks: true,
      brunnen: [[960, 500], [840, 500]], brunnenTief: 672, brunnenLabel: [[948, 668, 'end'], [852, 600, 'start']], gwX: 822, gwY: 612, gwW: 184 },
    // Quellrohre verlassen das Innengerät nach rechts durch die Außenwand und laufen dann in den Boden (wie auf der
    // Wärmepumpen-Seite); kreuzungsfrei: der untere Abgang biegt zuerst ab, läuft tiefer und endet am näheren Anschluss
    rohre: {
      sole: { warm: 'M750 470 H814 V540 H904.5 V562', kalt: 'M750 482 H806 V548 H891.5 V562' },
      kollektor: { warm: 'M750 470 H814 V540 H836 V592', kalt: 'M750 482 H806 V548 H822 V668 H836' },
      wasser: { warm: 'M750 470 H814 V540 H960 V650', kalt: 'M750 482 H806 V548 H840 V610' },
    },
    // Heizwasser zwischen Wärmepumpe und Speicher (kurz, nur Darstellung)
    heizrohre: { luft: { warm: 'M800 452 H728', kalt: 'M800 466 H728' }, innen: { warm: 'M674 446 H704', kalt: 'M674 460 H704' } },
    klimaInnen: [680, 266, 86, 22], klimaAussen: { x: 794, y: 300, s: 1 }, klimaRohr: 'M766 277 H806 V300',
    carport: { x0: 934, x1: 1198, yG: 500, dach: [[934, 344], [1198, 344], [1184, 300], [948, 300]], post: [[948, 8], [1184, 8]], felder: { x: 960, y: 304, w: 216, h: 34, rows: 1, cols: 6 } },
    wr: [1052, 344, 52, 32], wb: [[958, 412], [1150, 412]],
    auto: [{ x: 990, yG: 500, s: 1, dir: 1, soc: 'links' }, { x: 1014, yG: 476, s: 0.84, dir: -1, soc: 'rechts' }],
    autoEinzel: { x: 1000, yG: 500, s: 1, dir: 1, soc: 'mitte' },
    pfade: {
      // Erzeugung kommt von oben: beide Dachflächen links an der Couch vorbei direkt in den E3DC,
      // der Zusatz-WR vom Stellplatz unter der Traufe daneben (keine Kreuzung mit Klima und Verbrauchern)
      pv1: 'M402 238 V246', pv2: 'M612 238 V246 H402', pv: 'M402 246 H318 V396', pvEinzel: 'M508 238 V246 H318 V396',
      ext: 'M1052 361 H918 V257 H334 V396',
      // Netz im Boden: die Leitungsbrücke ist so tief, dass die Netzkarte zwischen den Leitungen Platz hat
      netz: ['M58 500 V588 H256 V470', 'M274 452 H298'],
      akku: 'M338 494 V503 H386 V494',
      verbrauch: 'M354 432 H466',
      // Abgänge oben am Verteiler von links nach rechts; je weiter links, desto höher die Bahn (keine Kreuzung):
      // Haus zur Steckdose, Klima unter der Decke nach rechts und hoch, Wallboxen und Luft-WP durch die Außenwand, Heizstab zum Speicher
      haus: 'M474 424 V354', hausDirekt: 'M354 432 H474 V354',
      klima: 'M486 424 V382 H600 V277 H684', klimaDirekt: 'M354 432 H486 V382 H600 V277 H684',
      // Innengerät rechts vom Speicher: Zuleitung oben über den Speicher (Bahn der Luft-WP), Heizstab zum Speicher darunter
      wpAussen: 'M522 424 V406 H818 V415', wpInnen: 'M522 424 V406 H727 V422',
      hs: 'M534 424 V414 H707 V422', hsLuft: 'M534 424 V414 H707 V422', hsInnen: 'M534 424 V414 H653 V422',
      wb1: 'M510 424 V398 H974 V412', wb2: 'M498 424 V390 H1166 V412',
    },
    // nur Selbstprüfung: PV wie früher durch die Hausmitte (muss Klima und die Abgänge kreuzen)
    mutKreuzung: { pv: 'M402 246 H507 V396', pvEinzel: 'M508 238 V396' },
    // Kompakte Wertekarten für Breitbild: jede steht an ihrem Gerät. Netz im Boden in der Leitungsbrücke, Hauskraftwerk unter
    // E3DC und Akku, „Verbrauch gesamt“ unter dem Verteiler, die Wärmepumpe in derselben Reihe unter dem Verdichter (wp: unter
    // der Außeneinheit, wpInnen: unter dem Innengerät), der Heizstab darunter bzw. ohne Innengerät direkt unter dem Speicher
    // (hsFrei), Klima unter dem Innengerät zum Außengerät hin, der Zusatz-WR direkt auf dem Dach des Stellplatzes
    chips: {
      netz: [79, 516, 156, 0], pv1: [340, 36, 120], pv2: [554, 36, 120], pvEinzel: [436, 36, 136],
      haus: [352, 282, 146], klima: [664, 304, 112], akku: [270, 516, 126], verbrauch: [436, 516, 116], hs: [574, 566, 126], hsFrei: [620, 516, 120],
      wp: [800, 516, 136], wpInnen: [652, 516, 136],
      // Wallboxen unter ihrer Box in der Reihe der übrigen Karten (rechts neben Förderbrunnen und Luft-WP-Karte)
      ext: [1028, 266, 100], wb1: [972, 516, 104], wb2: [1092, 516, 104], wbEinzel: [972, 516, 116],
    },
  };
  const MOBIL = {
    name: 'mobil', w: 420, h: 952, m: true, kabel: 3, mantel: 5.6, punkt: 2.8,
    streifen: [{ x: 0, y: 0, w: 420, yG: 470, yEnd: 660 }, { x: 0, y: 672, w: 420, yG: 892, yEnd: 952 }],
    aussen: [8, 22],
    trafo: { x: 4, y: 432, w: 48, h: 38 }, mast: { x: 30, top: 330, base: 440, s: 0.6 },
    haus: { x0: 86, x1: 362, yTop: 206, yG: 470, dach: [[72, 206], [376, 206], [320, 92], [128, 92]],
      oben: [100, 220, 348, 312], decke: [86, 312, 362, 322], unten: [100, 322, 348, 464], fenster: null,
      sofa: [150, 294], lampe: [118, 312], schacht: [136, 220, 12, 102], sofaS: 0.5 },
    felder2: [{ x: 134, y: 104, w: 84, h: 92, rows: 3, cols: 3 }, { x: 228, y: 104, w: 84, h: 92, rows: 3, cols: 3 }],
    felder1: [{ x: 162, y: 104, w: 124, h: 92, rows: 3, cols: 4 }],
    zaehler: [102, 344, 18, 54], e3dc: [132, 342, 38, 122], akku: [178, 404, 22, 60], verteiler: [204, 372, 56, 34],
    wpInnen: [292, 392, 24, 72], speicher: [322, 394, 24, 70], steckdose: [212, 300],
    wpAussen: { x: 364, y: 431, s: 0.39 },
    // Wärmequelle rechts unter Wärmepumpe und Speicher, oberhalb der Kartenreihe
    quelle: { sonde: [392, 500, 22, 96], sondeLabel: [386, 552, 'end'], kollektor: [318, 414, 512, 594], kollektorLinks: true, kollektorLabel: [366, 505],
      brunnen: [[404, 470], [332, 470]], brunnenTief: 596, gwX: 300, gwY: 540, gwW: 120 },
    rohre: {
      sole: { warm: 'M310 464 V486 H407 V506', kalt: 'M300 464 V494 H399 V506' },
      kollektor: { warm: 'M310 464 V496 H318 V512', kalt: 'M300 464 V594 H318' },
      wasser: { warm: 'M310 464 V486 H404 V560', kalt: 'M300 464 V494 H332 V520' },
    },
    heizrohre: { luft: { warm: 'M364 446 H346', kalt: 'M364 456 H346' }, innen: { warm: 'M316 430 H322', kalt: 'M316 440 H322' } },
    klimaInnen: [280, 226, 62, 14], klimaAussen: { x: 364, y: 248, s: 0.5 }, klimaRohr: 'M342 233 H370 V248',
    carport: { x0: 18, x1: 402, yG: 892, dach: [[18, 778], [402, 778], [384, 736], [36, 736]], post: [[30, 8], [382, 8]], felder: { x: 52, y: 740, w: 316, h: 34, rows: 1, cols: 8 } },
    wr: [190, 786, 30, 28], wb: [[42, 828], [352, 828]],
    auto: [{ x: 74, yG: 892, s: 1.1, dir: 1, soc: 'links' }, { x: 160, yG: 876, s: 1.0, dir: -1, soc: 'rechts' }],
    autoEinzel: { x: 96, yG: 892, s: 1.2, dir: 1, soc: 'mitte' },
    pfade: {
      // PV links an der Couch vorbei in den E3DC; Verteiler in der Mitte, Abgänge wie am Computer
      pv1: 'M176 196 V212', pv2: 'M270 196 V212 H176', pv: 'M176 212 H142 V342', pvEinzel: 'M224 196 V212 H142 V342',
      // Wallbox- und Zusatz-WR-Leitungen verlassen den Hausstreifen links und kommen im Stellplatz links an;
      // der Zusatz-WR läuft oben, die Wallboxen darunter (keine Kreuzung)
      ext: ['M0 540 H151 V464', 'M0 800 H190'],
      netz: ['M28 470 V490 H111 V398', 'M120 384 H132'],
      akku: 'M160 464 V472 H189 V464',
      verbrauch: 'M170 390 H204',
      haus: 'M212 372 V300', hausDirekt: 'M170 390 H212 V300',
      klima: 'M224 372 V328 H262 V233 H280', klimaDirekt: 'M170 390 H224 V328 H262 V233 H280',
      wpAussen: 'M236 372 V335 H372 V431', wpInnen: 'M260 400 H292',
      hs: 'M248 372 V342 H334 V394', hsLuft: 'M248 372 V342 H334 V394',
      wb1: ['M226 406 V556 H0', 'M0 906 H55 V872'], wb2: ['M214 406 V548 H0', 'M0 914 H365 V872'],
    },
    mutKreuzung: { pv: 'M176 212 H240 V342', pvEinzel: 'M240 196 V342' },
    wrap: { aus: { wb1: 556, wb2: 548, ext: 540 }, ein: { wb1: 906, wb2: 914, ext: 800 } },
    chips: {
      netz: [2, 372, 86, 0], wp: [316, 604, 100], pv1: [126, 46, 94], pv2: [224, 46, 94], pvEinzel: [168, 46, 110],
      haus: [148, 226, 104], klima: [268, 256, 78], akku: [4, 604, 104], verbrauch: [112, 604, 98], hs: [214, 604, 98],
      ext: [150, 684, 118], wb1: [12, 684, 126], wb2: [282, 684, 126], wbEinzel: [12, 684, 132],
    },
  };

  // ---------------------------------------------------------------------------------------------
  // Zeichnen
  // ---------------------------------------------------------------------------------------------
  function polyPts(p) { return p.map(q => q.join(',')).join(' '); }
  function txt(attrs, text, why) { return '<text ' + attrs + '>' + (why ? '<title>' + esc(why) + '</title>' : '') + esc(text) + '</text>'; }
  function titel(t) { return t ? '<title>' + esc(t) + '</title>' : ''; }

  function himmelStreifen(s, i) {
    const h = s.yG - s.y, w = s.w, y = s.y, k = w / 1200;
    const hf = 'M0 ' + (y + h * 0.64) + ' C' + 110 * k + ' ' + (y + h * 0.56) + ' ' + 240 * k + ' ' + (y + h * 0.59) + ' ' + 360 * k + ' ' + (y + h * 0.62)
      + ' S' + 620 * k + ' ' + (y + h * 0.54) + ' ' + 770 * k + ' ' + (y + h * 0.59) + ' S' + 1030 * k + ' ' + (y + h * 0.55) + ' ' + w + ' ' + (y + h * 0.6) + ' V' + s.yG + ' H0 Z';
    const hn = 'M0 ' + (y + h * 0.82) + ' C' + 140 * k + ' ' + (y + h * 0.76) + ' ' + 290 * k + ' ' + (y + h * 0.8) + ' ' + 410 * k + ' ' + (y + h * 0.8)
      + ' S' + 690 * k + ' ' + (y + h * 0.76) + ' ' + 850 * k + ' ' + (y + h * 0.8) + ' S' + 1090 * k + ' ' + (y + h * 0.78) + ' ' + w + ' ' + (y + h * 0.81) + ' V' + s.yG + ' H0 Z';
    return '<g class="streifen" data-streifen="' + i + '" clip-path="url(#efvClip' + i + ')">'
      + '<rect x="0" y="' + y + '" width="' + w + '" height="' + h + '" fill="url(#efvSkyGrad)"/>'
      + '<g class="stars"></g><g class="sun" opacity="0"><circle r="70" fill="url(#efvSunGlow)"/><circle class="sun-disk" r="20" fill="#ffd766"/></g>'
      + '<g class="moon" opacity="0"><circle r="14" style="fill:var(--moon-dark)"/><path class="moon-lit" fill="#f3efe2"/></g>'
      + '<g class="clouds"></g>'
      + '<rect class="veil" x="0" y="' + y + '" width="' + w + '" height="' + h + '" style="fill:var(--veil)" opacity="0"/>'
      + '<path class="hill-far" d="' + hf + '"/><path class="hill-near" d="' + hn + '"/>'
      + '<g class="precip"><g class="rain" style="display:none"></g><g class="snow" style="display:none"></g></g>'
      + '<rect class="soil1" x="0" y="' + s.yG + '" width="' + w + '" height="' + (s.yEnd - s.yG) + '"/>'
      + '<rect class="soil2" x="0" y="' + (s.yG + (s.yEnd - s.yG) * 0.38) + '" width="' + w + '" height="' + (s.yEnd - s.yG) * 0.34 + '"/>'
      + '<rect class="soil3" x="0" y="' + (s.yG + (s.yEnd - s.yG) * 0.72) + '" width="' + w + '" height="' + (s.yEnd - s.yG) * 0.28 + '"/>'
      + '<g class="pebbles" data-x0="0" data-x1="' + w + '" data-y0="' + (s.yG + 6) + '" data-y1="' + (s.yEnd - 4) + '"></g>'
      + '<rect class="grass" x="0" y="' + (s.yG - 8) + '" width="' + w + '" height="10" rx="3"/>'
      + '<rect class="snow-ground" x="0" y="' + (s.yG - 12) + '" width="' + w + '" height="7" rx="3" fill="#f4f8fb" style="display:none"/>'
      + '</g>';
  }

  function mast(m) {
    const x = m.x, t = m.top, b = m.base, s = m.s;
    const wB = 16 * s, wT = 4 * s;
    let p = 'M' + (x - wB) + ' ' + b + ' L' + (x - wT) + ' ' + t + ' M' + (x + wB) + ' ' + b + ' L' + (x + wT) + ' ' + t;
    const n = 6;
    for (let i = 0; i < n; i++) {
      const y0 = b - (b - t) * i / n, y1 = b - (b - t) * (i + 1) / n;
      const w0 = wB - (wB - wT) * i / n, w1 = wB - (wB - wT) * (i + 1) / n;
      p += ' M' + (x - w0) + ' ' + y0 + ' L' + (x + w1) + ' ' + y1 + ' M' + (x + w0) + ' ' + y0 + ' L' + (x - w1) + ' ' + y1;
    }
    const a1 = t + 14 * s, a2 = t + 32 * s;
    p += ' M' + (x - 22 * s) + ' ' + a1 + ' H' + (x + 22 * s) + ' M' + (x - 18 * s) + ' ' + a2 + ' H' + (x + 18 * s);
    const d = 'M' + (x - 22 * s) + ' ' + (a1 + 6 * s) + ' Q' + (x - 60 * s) + ' ' + (a1 + 22 * s) + ' ' + (x - 120 * s) + ' ' + (a1 + 4 * s)
      + ' M' + (x + 22 * s) + ' ' + (a1 + 6 * s) + ' Q' + (x + 70 * s) + ' ' + (a1 + 24 * s) + ' ' + (x + 140 * s) + ' ' + (a1 + 2 * s)
      + ' M' + (x - 18 * s) + ' ' + (a2 + 6 * s) + ' Q' + (x - 60 * s) + ' ' + (a2 + 20 * s) + ' ' + (x - 120 * s) + ' ' + (a2 + 4 * s)
      + ' M' + (x + 18 * s) + ' ' + (a2 + 6 * s) + ' Q' + (x + 70 * s) + ' ' + (a2 + 22 * s) + ' ' + (x + 140 * s) + ' ' + (a2 + 2 * s);
    return '<g class="deko-mast" aria-hidden="true"><path class="mast" d="' + p + '"/><path class="draht" d="' + d + '"/></g>';
  }

  function trafo(t, M) {
    const { x, y, w, h } = t;
    const cx = x + w / 2, sh = Math.min(w, h) * 0.34;
    return '<g id="efvTrafo">' + titel('Netzanschluss (Ortsnetz) · ' + (M.netz.w.v === null ? '--' : M.netz.text + ' ' + fmtW(Math.abs(M.netz.w.v))))
      + '<rect class="kiosk" x="' + x + '" y="' + (y + h * 0.18) + '" width="' + w + '" height="' + h * 0.82 + '" rx="2"/>'
      + '<polygon class="kiosk-roof" points="' + polyPts([[x - 4, y + h * 0.2], [x + w + 4, y + h * 0.2], [x + w - 6, y], [x + 6, y]]) + '"/>'
      + '<rect x="' + (x + w * 0.12) + '" y="' + (y + h * 0.42) + '" width="' + w * 0.3 + '" height="' + h * 0.58 + '" fill="rgba(0,0,0,.12)"/>'
      + '<g transform="translate(' + (cx + w * 0.18) + ' ' + (y + h * 0.58) + ')"><polygon points="0,' + (-sh) + ' ' + sh * 0.95 + ',' + sh * 0.7 + ' ' + (-sh * 0.95) + ',' + sh * 0.7 + '" fill="#ffc107" stroke="#1b2530" stroke-width="1.4" stroke-linejoin="round"/>'
      + '<path d="M' + sh * 0.12 + ' ' + (-sh * 0.55) + ' L' + (-sh * 0.22) + ' ' + sh * 0.12 + ' H' + sh * 0.06 + ' L' + (-sh * 0.12) + ' ' + sh * 0.6 + ' L' + sh * 0.3 + ' ' + (-sh * 0.05) + ' H' + sh * 0.02 + ' Z" fill="#1b2530"/></g>'
      + '</g>';
  }

  function pvFeld(f, wTitel) {
    const gap = 3;
    const mw = (f.w - (f.cols - 1) * gap) / f.cols, mh = (f.h - (f.rows - 1) * gap) / f.rows;
    let s = '<g class="pv-feld">' + titel(wTitel)
      + '<line class="schiene" x1="' + (f.x - 4) + '" y1="' + (f.y + f.h * 0.28) + '" x2="' + (f.x + f.w + 4) + '" y2="' + (f.y + f.h * 0.28) + '"/>'
      + '<line class="schiene" x1="' + (f.x - 4) + '" y1="' + (f.y + f.h * 0.72) + '" x2="' + (f.x + f.w + 4) + '" y2="' + (f.y + f.h * 0.72) + '"/>';
    for (let r = 0; r < f.rows; r++) for (let c = 0; c < f.cols; c++) {
      const x = f.x + c * (mw + gap), y = f.y + r * (mh + gap);
      s += '<rect class="pv-modul" x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + mw.toFixed(1) + '" height="' + mh.toFixed(1) + '" rx="1.2"/>';
      s += '<path class="pv-zelle" d="M' + (x + mw / 3).toFixed(1) + ' ' + y.toFixed(1) + ' v' + mh.toFixed(1) + ' M' + (x + 2 * mw / 3).toFixed(1) + ' ' + y.toFixed(1) + ' v' + mh.toFixed(1)
        + ' M' + x.toFixed(1) + ' ' + (y + mh / 2).toFixed(1) + ' h' + mw.toFixed(1) + '"/>';
    }
    s += '<rect class="pv-schnee" x="' + (f.x - 2) + '" y="' + (f.y - 3) + '" width="' + (f.w + 4) + '" height="' + (f.h * 0.82) + '" rx="6" fill="#f4f8fb" opacity=".93" style="display:none"/>';
    return s + '</g>';
  }

  function haus(Lt, M) {
    const H = Lt.haus;
    const [ox0, oy0, ox1, oy1] = H.oben, [ux0, uy0, ux1, uy1] = H.unten, [dx0, dy0, dx1, dy1] = H.decke;
    let s = '<g id="efvHaus">';
    s += '<rect class="slab" x="' + (H.x0 - 6) + '" y="' + (H.yG - 6) + '" width="' + (H.x1 - H.x0 + 12) + '" height="18"/>';
    s += '<rect class="wall" x="' + H.x0 + '" y="' + H.yTop + '" width="' + (H.x1 - H.x0) + '" height="' + (H.yG - H.yTop) + '"/>';
    s += '<polygon class="roof" points="' + polyPts(H.dach) + '"/>';
    // Ziegelreihen
    const [b0, b1, t1, t0] = H.dach; let rl = '';
    for (let i = 1; i < 7; i++) {
      const f = i / 7; const y = b0[1] + (t0[1] - b0[1]) * f;
      const xa = b0[0] + (t0[0] - b0[0]) * f, xb = b1[0] + (t1[0] - b1[0]) * f;
      rl += 'M' + xa.toFixed(1) + ' ' + y.toFixed(1) + ' H' + xb.toFixed(1) + ' ';
    }
    s += '<path class="roof-line" d="' + rl + '"/>';
    s += '<polygon class="snow-roof" points="' + polyPts([[t0[0] - 2, t0[1] - 4], [t1[0] + 2, t1[1] - 4], [t1[0] + 6, t1[1] + 6], [t0[0] - 6, t0[1] + 6]]) + '" fill="#f4f8fb" style="display:none"/>';
    s += '<rect class="room" x="' + ox0 + '" y="' + oy0 + '" width="' + (ox1 - ox0) + '" height="' + (oy1 - oy0) + '"/>';
    s += '<rect class="warm-tint" x="' + ox0 + '" y="' + oy0 + '" width="' + (ox1 - ox0) + '" height="' + (oy1 - oy0) + '" fill="#ffcf73" opacity="0"/>';
    s += '<rect class="slab" x="' + dx0 + '" y="' + dy0 + '" width="' + (dx1 - dx0) + '" height="' + (dy1 - dy0) + '"/>';
    s += '<rect class="tech-room" x="' + ux0 + '" y="' + uy0 + '" width="' + (ux1 - ux0) + '" height="' + (uy1 - uy0) + '"/>';
    const sch = H.schacht;
    s += '<rect class="wall-inner" x="' + sch[0] + '" y="' + sch[1] + '" width="' + sch[2] + '" height="' + sch[3] + '"/>';
    if (H.fenster) {
      const [fx0, fy0, fx1, fy1] = H.fenster;
      s += '<rect class="win-frame" x="' + fx0 + '" y="' + fy0 + '" width="' + (fx1 - fx0) + '" height="' + (fy1 - fy0) + '" rx="3"/>'
        + '<rect x="' + (fx0 + 4) + '" y="' + (fy0 + 4) + '" width="' + (fx1 - fx0 - 8) + '" height="' + (fy1 - fy0 - 8) + '" fill="url(#efvSkyGrad)"/>'
        + '<line x1="' + (fx0 + fx1) / 2 + '" y1="' + (fy0 + 4) + '" x2="' + (fx0 + fx1) / 2 + '" y2="' + (fy1 - 4) + '" stroke="var(--win-frame)" stroke-width="3"/>';
    }
    // Lampe und Sofa im Wohnbereich
    const k = H.sofaS || 1, [sx, sy] = H.sofa, [lx, ly] = H.lampe;
    s += '<circle class="lamp-glow" cx="' + lx + '" cy="' + (ly - 56 * k) + '" r="' + 70 * k + '" fill="url(#efvLampGlow)" opacity="0"/>';
    s += '<line class="lamp-stand" x1="' + lx + '" y1="' + (ly - 56 * k) + '" x2="' + lx + '" y2="' + ly + '"/>';
    s += '<path class="lamp-shade" d="M' + (lx - 12 * k) + ' ' + (ly - 54 * k) + ' L' + (lx - 6 * k) + ' ' + (ly - 68 * k) + ' H' + (lx + 6 * k) + ' L' + (lx + 12 * k) + ' ' + (ly - 54 * k) + 'Z"/>';
    s += '<g transform="translate(' + sx + ' ' + sy + ') scale(' + k + ')"><path class="sofa2" d="M4 0 h92 v14 h-92z"/><path class="sofa" d="M0 12 h100 v18 h-100z"/>'
      + '<rect class="sofa2" x="-6" y="6" width="10" height="24" rx="3"/><rect class="sofa2" x="96" y="6" width="10" height="24" rx="3"/></g>';
    return s + '</g>';
  }

  function zaehler(b) {
    const [x, y, w, h] = b;
    return '<g id="efvZaehler">' + titel('Hausanschluss und Zähler')
      + '<rect class="cabinet" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="3"/>'
      + '<rect x="' + (x + w * 0.16) + '" y="' + (y + h * 0.1) + '" width="' + w * 0.68 + '" height="' + h * 0.3 + '" rx="2" fill="#2c3440"/>'
      + '<rect x="' + (x + w * 0.24) + '" y="' + (y + h * 0.15) + '" width="' + w * 0.52 + '" height="' + h * 0.1 + '" fill="#9ff0c7"/>'
      + '<rect x="' + (x + w * 0.2) + '" y="' + (y + h * 0.52) + '" width="' + w * 0.6 + '" height="' + h * 0.36 + '" rx="2" fill="#1f252c"/>'
      + '</g>';
  }
  function verteiler(b) {
    const [x, y, w, h] = b;
    let s = '<g id="efvVerteiler">' + titel('Unterverteilung: von hier gehen die Verbraucher ab')
      + '<rect class="cabinet" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="3"/>';
    const n = 4, bw = (w - 8) / n;
    for (let r = 0; r < 2; r++) for (let i = 0; i < n; i++)
      s += '<rect class="breaker" x="' + (x + 4 + i * bw + 1).toFixed(1) + '" y="' + (y + 6 + r * h * 0.42).toFixed(1) + '" width="' + (bw - 2).toFixed(1) + '" height="' + (h * 0.3).toFixed(1) + '" rx="1"/>';
    return s + '</g>';
  }
  // Kurzform für die Anzeige am Gerät: Vorzeichen (+ Laden, − Entladen) und eine Nachkommastelle in kW
  function kurzW(w) {
    if (w === null || !Number.isFinite(w)) return '--';
    const a = Math.abs(w), vz = w > SCHWELLE_W ? '+' : (w < -SCHWELLE_W ? '−' : '');
    return vz + (a >= 1000 ? (a / 1000).toLocaleString('de-DE', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' kW' : Math.round(a) + ' W');
  }
  // Das Display des Hauskraftwerks zeigt die Akkuleistung; der Ladestand steht am Akku daneben
  function e3dcBox(b, M) {
    const [x, y, w, h] = b;
    const dh = Math.max(12, h * 0.15);
    return '<g id="efvE3dc">' + titel('Hauskraftwerk (E3DC): ' + M.akku.text + (M.akku.w.v !== null ? ' ' + fmtW(Math.abs(M.akku.w.v)) : ' -- (' + M.akku.w.why + ')') + (M.akku.regel ? ' · ' + M.akku.regel : ''))
      + '<rect class="cabinet" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="5"/>'
      + '<rect class="display" x="' + (x + w * 0.08) + '" y="' + (y + h * 0.08) + '" width="' + w * 0.84 + '" height="' + dh + '" rx="2"/>'
      + '<text class="display-text" data-frei="' + (w * 0.76).toFixed(1) + '" x="' + (x + w / 2) + '" y="' + (y + h * 0.08 + dh * 0.72) + '" text-anchor="middle">' + esc(kurzW(M.akku.w.v)) + '</text>'
      + '<rect x="' + (x + w * 0.44) + '" y="' + (y + h * 0.34) + '" width="' + w * 0.12 + '" height="' + h * 0.4 + '" rx="2" fill="' + M.akku.farbe + '" opacity=".85"/>'
      + '<text class="cab-label" x="' + (x + w / 2) + '" y="' + (y + h - 6) + '" text-anchor="middle">E3DC</text>'
      + '</g>';
  }
  function akkuBox(b, M) {
    const [x, y, w, h] = b;
    const soc = M.akku.soc.v, pad = 3, ih = h - 2 * pad;
    let s = '<g id="efvAkku">' + titel('Akku: ' + (soc === null ? 'Ladestand -- (' + M.akku.soc.why + ')' : Math.round(soc) + ' %')
      + (M.akku.reserve !== null ? ' · Notstromreserve ' + Math.round(M.akku.reserve) + ' %' : ''))
      + '<rect class="akku-rahmen" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="4"/>';
    if (soc !== null) {
      const fh = ih * soc / 100;
      s += '<rect x="' + (x + pad) + '" y="' + (y + pad + ih - fh).toFixed(1) + '" width="' + (w - 2 * pad) + '" height="' + fh.toFixed(1) + '" rx="2" fill="' + M.akku.farbe + '" opacity=".55"/>';
    } else {
      s += '<rect x="' + (x + pad) + '" y="' + (y + pad) + '" width="' + (w - 2 * pad) + '" height="' + ih + '" fill="url(#efvSchraffur)"/>'
        + '<text class="lbl" x="' + (x + w / 2) + '" y="' + (y + h / 2 + 4) + '" text-anchor="middle">?</text>';
    }
    for (let i = 1; i < 4; i++) s += '<line class="akku-trenn" x1="' + x + '" y1="' + (y + h * i / 4) + '" x2="' + (x + w) + '" y2="' + (y + h * i / 4) + '"/>';
    if (M.akku.reserve !== null && M.akku.reserve > 0) {
      const ry = y + pad + ih * (1 - M.akku.reserve / 100);
      s += '<line class="reserve" x1="' + (x - 2) + '" y1="' + ry.toFixed(1) + '" x2="' + (x + w + 2) + '" y2="' + ry.toFixed(1) + '"/>';
    }
    // Ladestand als Zahl am Akku (bei unbekanntem Ladestand steht dort schon „?“)
    if (soc !== null) {
      const fs = Math.min(11, w * 0.3);
      s += '<text class="akku-soc" data-frei="' + (w - 4) + '" x="' + (x + w / 2) + '" y="' + (y + h / 2 + fs * 0.36).toFixed(1) + '" text-anchor="middle" style="font-size:' + fs.toFixed(1) + 'px">' + Math.round(soc) + ' %</text>';
    }
    return s + '</g>';
  }
  // Anzeige ohne Text (nicht jede Wärmepumpe meldet eine Frequenz): grün, solange der Verdichter läuft, sonst dunkel
  function wpInnenBox(b, M) {
    const [x, y, w, h] = b;
    const an = M.wp.laeuft;
    return '<g id="efvWpInnen">' + titel('Wärmepumpe (' + M.wp.artText + ')' + (an ? ' · Verdichter läuft' : ' · Verdichter aus') + (M.wp.modus ? ' · ' + M.wp.modus : ''))
      + '<rect class="cabinet" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="4"/>'
      + '<rect class="display' + (an ? ' wp-an' : '') + '" x="' + (x + w * 0.12) + '" y="' + (y + h * 0.1) + '" width="' + w * 0.76 + '" height="' + Math.max(10, h * 0.16) + '" rx="2"/>'
      + [0.55, 0.65, 0.75, 0.85].map(f => '<line class="grille-line" x1="' + (x + w * 0.16) + '" y1="' + (y + h * f) + '" x2="' + (x + w * 0.84) + '" y2="' + (y + h * f) + '"/>').join('')
      + '</g>';
  }
  function tempFarbe(t) {                     // wpv_temp_color()
    const stops = [[10, '#3b82f6'], [30, '#22c3e6'], [40, '#f5c542'], [50, '#f08a24'], [65, '#e5484d']];
    if (t <= stops[0][0]) return stops[0][1];
    for (let i = 1; i < stops.length; i++) if (t <= stops[i][0]) {
      const f = (t - stops[i - 1][0]) / (stops[i][0] - stops[i - 1][0]);
      const a = stops[i - 1][1], b = stops[i][1];
      const c = [0, 2, 4].map(j => Math.round(parseInt(a.slice(1 + j, 3 + j), 16) + (parseInt(b.slice(1 + j, 3 + j), 16) - parseInt(a.slice(1 + j, 3 + j), 16)) * f));
      return '#' + c.map(v => v.toString(16).padStart(2, '0')).join('');
    }
    return stops[stops.length - 1][1];
  }
  function speicherBox(b, M) {
    const [x, y, w, h] = b;
    const t = M.hs.wasser ?? M.wp.ww;
    const top = t !== null ? tempFarbe(t) : '#8b95a2', bot = t !== null ? tempFarbe(t - 12) : '#6b7480';
    const an = M.hs.sichtbar && (M.hs.w.v ?? 0) >= SCHWELLE_W;
    let s = '<g id="efvSpeicher" class="' + (an ? 'hs-an' : '') + '">' + titel('Warmwasserspeicher' + (t !== null ? ' · ' + fmtZ(t) + ' °C' : '') + (M.hs.sichtbar ? ' · Heizstab ' + (M.hs.w.v === null ? '-- (' + M.hs.w.why + ')' : fmtW(M.hs.w.v)) : ''))
      + '<defs><linearGradient id="efvGradWW" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + top + '"/><stop offset="1" stop-color="' + bot + '"/></linearGradient></defs>'
      + '<rect class="tank" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="' + Math.min(12, w * 0.3) + '" fill="url(#efvGradWW)"/>';
    if (M.hs.sichtbar) {
      const yy = y + h * 0.72, x0 = x - 3, x1 = x + w * 0.78;
      s += '<path class="hs-stab" d="M' + x0 + ' ' + yy + ' H' + x1 + ' A' + h * 0.05 + ' ' + h * 0.05 + ' 0 0 1 ' + x1 + ' ' + (yy + h * 0.1) + ' H' + (x + w * 0.16) + '"/>'
        + '<rect x="' + (x - 6) + '" y="' + (yy - 4) + '" width="7" height="' + (h * 0.1 + 8) + '" rx="1.5" fill="#5f6873"/>';
    }
    // Temperatur als Zahl im Speicher (dieselbe, nach der er eingefärbt ist), über dem Heizstab
    if (t !== null) {
      const fs = Math.min(11, w * 0.3);
      s += '<text class="tank-temp" data-frei="' + (w - 4) + '" x="' + (x + w / 2) + '" y="' + (y + h * 0.4 + fs * 0.36).toFixed(1) + '" text-anchor="middle" style="font-size:' + fs.toFixed(1) + 'px">' + fmtZ(t, 0) + ' °C</text>';
    }
    return s + '</g>';
  }
  function wpAussen(o, M) {
    const s = o.s;
    const an = M.wp.laeuft;
    if (M.wp.art === 'offen') {
      return '<g id="efvWpAussen" transform="translate(' + o.x + ' ' + o.y + ') scale(' + s + ')">' + titel('Wärmequelle in der Konfiguration nicht eingestellt')
        + '<rect class="pad" x="-8" y="92" width="158" height="8" rx="2"/><rect class="unit" x="0" y="0" width="142" height="92" rx="7"/>'
        + '<text class="lbl" x="71" y="42" text-anchor="middle">Wärmequelle</text><text class="lbl" x="71" y="60" text-anchor="middle">nicht eingestellt</text></g>';
    }
    return '<g id="efvWpAussen" class="' + (an ? 'fan-on' : '') + '" transform="translate(' + o.x + ' ' + o.y + ') scale(' + s + ')">'
      + titel('Außeneinheit der Wärmepumpe' + (an ? ' (Verdichter läuft)' : ''))
      + '<rect class="pad" x="-8" y="92" width="158" height="8" rx="2"/><rect class="unit" x="0" y="0" width="142" height="92" rx="7"/>'
      + '<circle class="grille-ring" cx="52" cy="46" r="36"/><g transform="translate(52 46)"><g class="blades"><circle r="31" fill="none"/>'
      + [0, 90, 180, 270].map(r => '<path d="M0 0 C8 -8 16 -22 4 -30 C-6 -24 -6 -10 0 0Z" transform="rotate(' + r + ')"/>').join('')
      + '</g></g><circle cx="52" cy="46" r="5" fill="#9aa4b1"/>'
      + [14, 24, 34, 44, 54, 64, 74].map(v => '<line class="vent" x1="100" y1="' + v + '" x2="132" y2="' + v + '"/>').join('')
      + '</g>';
  }
  // Wärmequelle im Erdreich: nur Darstellung der Bauart, ohne Messwert und ohne Animation
  function quelle(Lt, M) {
    const q = Lt.quelle, art = M.wp.art, R = Lt.rohre[art === 'direkt' ? 'kollektor' : art];
    let s = '<g id="efvQuelle">' + titel('Wärmequelle: ' + M.wp.artText + ' (Darstellung der eingestellten Bauart, ohne Messwert)');
    const rohre = R ? '<path class="rohr" stroke="var(--src-warm)" d="' + R.warm + '"/><path class="rohr" stroke="var(--src-cold)" d="' + R.kalt + '"/>' : '';
    if (art === 'sole') {
      const [x, y, w, h] = q.sonde, [lx, ly, la] = q.sondeLabel;
      s += '<rect class="bore" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="5"/>'
        + '<path class="rohr" stroke="var(--src-warm)" d="M' + (x + w * 0.68) + ' ' + (y + 6) + ' V' + (y + h - 10) + '"/>'
        + '<path class="rohr" stroke="var(--src-cold)" d="M' + (x + w * 0.32) + ' ' + (y + 6) + ' V' + (y + h - 10) + ' A' + w * 0.18 + ' ' + w * 0.18 + ' 0 0 0 ' + (x + w * 0.68) + ' ' + (y + h - 10) + '"/>'
        + rohre + '<text class="lbl" x="' + lx + '" y="' + ly + '" text-anchor="' + la + '">Erdsonde</text>';
    } else if (art === 'kollektor' || art === 'direkt') {
      // Schlangenkollektor; beide Anschlüsse liegen auf der Hausseite (links bei kollektorLinks)
      const [x0, x1, ya, yb] = q.kollektor; const n = 4, dy = (yb - ya) / n; const r = dy / 2;
      const links = !!q.kollektorLinks, xa = links ? x0 : x1;
      let d = 'M' + xa + ' ' + ya;
      for (let i = 0; i < n; i++) {
        const yy = ya + i * dy, weit = (i % 2 === 0) !== links;   // weit: Wende auf der linken Seite
        d += weit ? ' H' + (x0 + r) + ' A' + r + ' ' + r + ' 0 0 0 ' + (x0 + r) + ' ' + (yy + dy) : ' H' + (x1 - r) + ' A' + r + ' ' + r + ' 0 0 1 ' + (x1 - r) + ' ' + (yy + dy);
      }
      d += ' H' + xa;
      const [kx, ky] = q.kollektorLabel || [(x0 + x1) / 2, yb + 14];
      s += '<path class="rohr kollektor" stroke="var(--src-cold)" d="' + d + '"/>' + rohre
        + '<text class="lbl" x="' + kx + '" y="' + ky + '" text-anchor="middle">' + (art === 'direkt' ? 'Direktverdampfung' : 'Flachkollektor') + '</text>';
    } else if (art === 'wasser') {
      // brunnen[0] = Förderbrunnen, brunnen[1] = Schluckbrunnen
      const [[ax, ay], [bx, by]] = q.brunnen; const tief = q.brunnenTief - ay;
      const bl = q.brunnenLabel || [[ax - 12, ay + tief - 4, 'end'], [bx - 12, by + tief - 4, 'end']];
      s += '<rect class="gw" x="' + (q.gwX || 0) + '" y="' + q.gwY + '" width="' + q.gwW + '" height="' + (Lt.streifen[0].yEnd - q.gwY) + '"/>'
        + '<rect class="bore" x="' + (ax - 8) + '" y="' + ay + '" width="16" height="' + tief + '" rx="2"/>'
        + '<rect class="bore" x="' + (bx - 8) + '" y="' + by + '" width="16" height="' + tief + '" rx="2"/>'
        + '<rect x="' + (ax - 10) + '" y="' + (ay - 3) + '" width="20" height="5" rx="2" fill="#7c8794"/><rect x="' + (bx - 10) + '" y="' + (by - 3) + '" width="20" height="5" rx="2" fill="#7c8794"/>'
        + rohre
        + '<rect x="' + (ax - 5) + '" y="' + (ay + tief - 24) + '" width="10" height="16" rx="2" fill="#5f6873"/>'
        + (Lt.m ? '' : '<text class="lbl" x="' + bl[0][0] + '" y="' + bl[0][1] + '" text-anchor="' + bl[0][2] + '">Förderbrunnen</text><text class="lbl" x="' + bl[1][0] + '" y="' + bl[1][1] + '" text-anchor="' + bl[1][2] + '">Schluckbrunnen</text>');
    }
    return s + '</g>';
  }
  function klimaInnen(b, M) {
    const [x, y, w, h] = b; const an = (M.klima.w.v ?? 0) >= 50;
    return '<g id="efvKlimaInnen" class="' + (an ? 'klima-an' : '') + '">' + titel('Klimaanlage (Innengerät)')
      + '<rect class="klima-innen" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="' + h * 0.35 + '"/>'
      + '<line x1="' + (x + w * 0.1) + '" y1="' + (y + h * 0.75) + '" x2="' + (x + w * 0.9) + '" y2="' + (y + h * 0.75) + '" stroke="#aab3bd" stroke-width="1.2"/>'
      + '<g class="kalt">' + [0.25, 0.5, 0.75].map((f, i) => '<path d="M' + (x + w * f) + ' ' + (y + h + 3) + ' q3 4 0 8" style="animation-delay:' + (i * 0.6) + 's"/>').join('') + '</g>'
      + '</g>';
  }
  function klimaAussen(o, M) {
    const an = (M.klima.w.v ?? 0) >= 50;
    return '<g id="efvKlimaAussen" class="' + (an ? 'fan-on' : '') + '" transform="translate(' + o.x + ' ' + o.y + ') scale(' + o.s + ')">' + titel('Klimaanlage (Außengerät)')
      + '<path d="M-2 48 H58 M6 48 V58 M50 48 V58" stroke="var(--cab-line)" stroke-width="2.5" fill="none"/>'
      + '<rect class="unit" x="0" y="0" width="56" height="44" rx="4"/><circle class="grille-ring" cx="22" cy="22" r="16" style="stroke-width:2"/>'
      + '<g transform="translate(22 22)"><g class="blades"><circle r="13" fill="none"/>' + [0, 120, 240].map(r => '<path d="M0 0 C4 -4 8 -10 2 -13 C-3 -10 -3 -4 0 0Z" transform="rotate(' + r + ')"/>').join('') + '</g></g>'
      + [10, 18, 26, 34].map(v => '<line class="vent" x1="42" y1="' + v + '" x2="52" y2="' + v + '" style="stroke-width:1.5"/>').join('')
      + '</g>';
  }
  function carport(c, M) {
    let s = '<g id="efvCarport">';
    c.post.forEach(([x, w]) => { s += '<rect class="carport-post" x="' + x + '" y="' + c.dach[0][1] + '" width="' + w + '" height="' + (c.yG - c.dach[0][1]) + '"/>'; });
    s += '<polygon class="carport-roof" points="' + polyPts(c.dach) + '"/>';
    s += '<polygon class="snow-roof" points="' + polyPts([[c.dach[3][0], c.dach[3][1] - 3], [c.dach[2][0], c.dach[2][1] - 3], [c.dach[2][0] + 4, c.dach[2][1] + 5], [c.dach[3][0] - 4, c.dach[3][1] + 5]]) + '" fill="#f4f8fb" style="display:none"/>';
    if (M.ext.sichtbar) s += pvFeld(c.felder, M.ext.titel + ': ' + (M.ext.w.v === null ? '-- (' + M.ext.w.why + ')' : fmtW(M.ext.w.v)));
    return s + '</g>';
  }
  // Zusatz-WR wie das Hauskraftwerk: am Computer steht die Leistung im Display, am Handy (zu klein für Text) leuchtet
  // das Display grün, solange er einspeist
  function wrBox(b, M) {
    const [x, y, w, h] = b;
    const v = M.ext.w.v, an = v !== null && v >= SCHWELLE_W, mitText = w >= 44;
    const dh = Math.max(9, h * 0.36);
    return '<g id="efvWr">' + titel('Zusatz-Wechselrichter: ' + (v === null ? '-- (' + M.ext.w.why + ')' : fmtW(v)))
      + '<rect class="cabinet" x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" rx="3"/>'
      + '<rect class="display' + (!mitText && an ? ' wr-an' : '') + '" x="' + (x + w * 0.08) + '" y="' + (y + h * 0.12) + '" width="' + w * 0.84 + '" height="' + dh + '" rx="1.5"/>'
      + (mitText ? '<text class="display-text" data-frei="' + (w * 0.76).toFixed(1) + '" x="' + (x + w / 2) + '" y="' + (y + h * 0.12 + dh * 0.74).toFixed(1) + '" text-anchor="middle">' + esc(kurzW(v).replace(/^[+−]/, '')) + '</text>' : '')
      + '<text class="cab-label" x="' + (x + w / 2) + '" y="' + (y + h * 0.86) + '" text-anchor="middle" style="font-size:8px">WR</text></g>';
  }

  // Wallboxen nach Typ: eigene Grundform je Bauart, gemeinsame Zustandsanzeige
  function wallbox(pos, b, M, k) {
    const [x, y] = pos; const s = k;
    const led = b.unbekannt ? '#e0a526' : ((b.fluss ?? 0) >= SCHWELLE_W ? '#22c55e' : (b.steckt ? '#22c3e6' : '#9aa4b1'));
    const cls = 'wb' + (b.unbekannt ? ' wb-unbekannt' : '') + ((b.fluss ?? 0) >= SCHWELLE_W ? ' wb-laedt' : '');
    const tip = b.titel + ' · ' + b.typText + ': ' + (b.w.v === null ? '-- (' + b.w.why + ')' : fmtW(b.w.v))
      + (b.steckt ? ' · Fahrzeug gesteckt' : ' · kein Fahrzeug') + (b.schloss === 'verriegelt' ? ' · verriegelt' : '');
    let body = '';
    const t = b.typ === 'go-e' ? 'goe' : b.typ;  // Livedaten liefern „go-e“ (normalizeWallboxTypeConfig)
    if (t === 'goe') {
      body = '<rect x="2" y="6" width="26" height="40" rx="9" fill="#23272e" stroke="#0d0f12"/>'
        + '<circle class="wb-led" cx="15" cy="20" r="7" fill="none" stroke="' + led + '" stroke-width="2.6"/>'
        + '<rect x="11" y="34" width="8" height="5" rx="1.5" fill="#4a525c"/>'
        + '<rect class="wb-rahmen" x="-1" y="3" width="32" height="46" rx="10"/>';
    } else if (t === 'openwb_pro') {
      body = '<rect x="0" y="4" width="32" height="40" rx="10" fill="#f4f6f8" stroke="#9aa4b1"/>'
        + '<circle class="wb-led" cx="16" cy="22" r="9" fill="none" stroke="' + led + '" stroke-width="3"/>'
        + '<circle cx="16" cy="22" r="3" fill="#7ab800"/>'
        + '<rect class="wb-rahmen" x="-3" y="1" width="38" height="46" rx="12"/>';
    } else if (t === 'openwb') {
      body = '<rect x="0" y="0" width="32" height="54" rx="3" fill="#f4f6f8" stroke="#9aa4b1"/>'
        + '<rect x="0" y="0" width="6" height="54" rx="2" fill="#7ab800"/>'
        + '<rect x="10" y="8" width="17" height="11" rx="1.5" fill="#1f2a1a"/>'
        + '<rect class="wb-led" x="12" y="26" width="13" height="4" rx="2" fill="' + led + '"/>'
        + '<rect x="12" y="38" width="13" height="9" rx="2" fill="#4a525c"/>'
        + '<rect class="wb-rahmen" x="-3" y="-3" width="38" height="60" rx="5"/>';
    } else {
      body = '<rect x="0" y="0" width="32" height="56" rx="9" fill="url(#efvMetal)" stroke="#9aa4b1"/>'
        + '<rect x="5" y="6" width="22" height="30" rx="5" fill="#1d232b"/>'
        + '<rect class="wb-led" x="14" y="10" width="4" height="22" rx="2" fill="' + led + '"/>'
        + '<circle cx="16" cy="45" r="5" fill="#4a525c"/>'
        + '<rect class="wb-rahmen" x="-3" y="-3" width="38" height="62" rx="11"/>';
    }
    // Kurzname unter der Box (wie die Karte); steckt ein Fahrzeug, laufen Ladekabel und Fahrzeug dort: die Beschriftung entfällt dann
    const name = b.steckt ? '' : b.kurz;
    return '<g class="' + cls + '" id="efvWb' + b.slot + '" transform="translate(' + x + ' ' + y + ') scale(' + s + ')">' + titel(tip) + body
      + (name ? '<text class="lbl-s" data-frei="64" x="16" y="' + (t === 'goe' ? 60 : (t === 'openwb_pro' ? 58 : 68)) + '" text-anchor="middle">' + esc(name) + '</text>' : '') + '</g>';
  }
  const AUTO_FARBE = ['#3b82f6', '#c7ccd3'];
  function auto(a, b, M, idx) {
    const s = a.s, dir = a.dir, farbe = AUTO_FARBE[idx % 2];
    const L = 160, x = a.x, yb = a.yG;
    const laedt = (b.fluss ?? 0) >= SCHWELLE_W;
    // dir 1: Heck mit Ladeklappe links; dir -1: gespiegelt, Ladeklappe rechts
    const tx = dir < 0 ? 'translate(' + (x + L * s) + ' ' + (yb - 62 * s) + ') scale(' + (-s) + ' ' + s + ')' : 'translate(' + x + ' ' + (yb - 62 * s) + ') scale(' + s + ')';
    const soc = b.autoSoc.v;
    let g = '<g class="auto' + (laedt ? ' auto-laedt' : '') + '">' + titel(b.autoName + ' an ' + b.titel + ' · Ladestand ' + (soc === null ? '-- (' + b.autoSoc.why + ')' : Math.round(soc) + ' %') + (laedt ? ' · lädt' : ' · lädt nicht'))
      + '<g transform="' + tx + '">'
      + '<path d="M4 46 C4 38 8 34 18 32 L40 30 C52 18 66 12 86 12 L108 12 C124 12 134 20 144 30 L152 32 C158 34 160 40 160 46 L160 50 C160 53 158 54 155 54 L6 54 C3 54 2 52 2 49 Z" fill="' + farbe + '" stroke="rgba(0,0,0,.35)" stroke-width="1.2"/>'
      + '<path class="auto-glas" d="M48 30 C58 20 68 16 86 16 L98 16 L100 30 Z"/><path class="auto-glas" d="M104 16 L110 16 C122 16 130 22 137 30 L104 30 Z"/>'
      + '<rect x="150" y="36" width="8" height="4" rx="2" fill="#fff3b0"/><rect x="2" y="38" width="6" height="4" rx="2" fill="#ff6b6b"/>'
      + '<rect class="ladeklappe" x="14" y="34" width="9" height="7" rx="2"/>'
      + '<circle class="rad" cx="36" cy="54" r="11"/><circle class="felge" cx="36" cy="54" r="5"/>'
      + '<circle class="rad" cx="128" cy="54" r="11"/><circle class="felge" cx="128" cy="54" r="5"/>'
      + '</g>';
    // Ladestand über dem Dach (links, mittig oder rechts, damit zwei Autos sich nicht verdecken)
    const bw = 52, by = yb - 62 * s - 26;
    const bx = a.soc === 'links' ? x + 4 : (a.soc === 'rechts' ? x + L * s - bw - 4 : x + L * s / 2 - bw / 2);
    g += '<g transform="translate(' + bx.toFixed(1) + ' ' + by.toFixed(1) + ')"><rect x="0" y="0" width="' + bw + '" height="20" rx="6" fill="var(--chip-bg)" stroke="var(--chip-line)"/>'
      + '<rect x="5" y="5" width="18" height="10" rx="2" fill="none" stroke="var(--chip-muted)" stroke-width="1.2"/><rect x="23" y="8" width="2" height="4" fill="var(--chip-muted)"/>'
      + (soc !== null ? '<rect x="6.5" y="6.5" width="' + (15 * soc / 100).toFixed(1) + '" height="7" rx="1" fill="' + (soc < 20 ? '#dc3545' : '#22c55e') + '"/>' : '')
      + txt('x="29" y="14.5" style="font:700 10.5px system-ui,sans-serif;fill:var(--chip-text)"', soc === null ? '--' : Math.round(soc) + '%', soc === null ? b.autoSoc.why : '')
      + '</g>';
    return g + '</g>';
  }
  function autoPort(a) {                       // Lage der Ladeklappe in Bildkoordinaten
    const s = a.s, L = 160, ky = a.yG - 62 * s + 37.5 * s;
    return a.dir > 0 ? [a.x + 18.5 * s, ky] : [a.x + (L - 18.5) * s, ky];
  }
  function ladeweg(wbPos, k, port) {           // Ladekabel hängt von der Wallbox zur Ladeklappe durch
    const sx = wbPos[0] + 16 * k, sy = wbPos[1] + 50 * k, [ex, ey] = port;
    const durch = Math.max(sy, ey) + 26 * k;
    return 'M' + sx.toFixed(1) + ' ' + sy.toFixed(1) + ' C' + sx.toFixed(1) + ' ' + durch.toFixed(1) + ' ' + ex.toFixed(1) + ' ' + durch.toFixed(1) + ' ' + ex.toFixed(1) + ' ' + ey.toFixed(1);
  }
  // Schloss nur bei gemessenem Verriegelungsbit, sonst gelbes Stecker-Symbol (wie das Dashboard)
  function ladeSymbol(b, port, k) {
    if (!b.schloss) return '';
    const [px, py] = port, x = px - 6 * k, y = py - 26 * k;
    const tip = b.schloss === 'verriegelt' ? 'Fahrzeug verriegelt (gemessen)' : (b.schloss === 'offen' ? 'Fahrzeug gesteckt, nicht verriegelt (gemessen)' : 'Fahrzeug gesteckt; die Wallbox meldet keine Verriegelung');
    let i;
    if (b.schloss === 'stecker') {
      i = '<rect x="2" y="5" width="8" height="7" rx="1.5" fill="#ffc107" stroke="#1b2530" stroke-width="1"/><path d="M4 5 V1.5 M8 5 V1.5 M6 12 V15.5" stroke="#1b2530" stroke-width="1.4" stroke-linecap="round"/>';
    } else {
      const zu = b.schloss === 'verriegelt';
      i = '<path d="' + (zu ? 'M3.5 7 V4.5 A2.5 2.5 0 0 1 8.5 4.5 V7' : 'M3.5 7 V4.5 A2.5 2.5 0 0 1 8.5 4.5 V3') + '" fill="none" stroke="var(--chip-text)" stroke-width="1.6"/>'
        + '<rect x="2" y="7" width="8" height="7" rx="1.5" fill="#cfd6de" stroke="#1b2530" stroke-width="1"/>';
    }
    return '<g class="lade-symbol" transform="translate(' + x.toFixed(1) + ' ' + y.toFixed(1) + ') scale(' + (1.15 * k).toFixed(2) + ')">' + titel(tip)
      + '<circle cx="6" cy="8.5" r="9" fill="var(--chip-bg)" stroke="var(--chip-line)"/>' + i + '</g>';
  }

  // Leitung mit Mantel, Ader und laufenden Punkten
  function kabel(id, pfade, f, Lt) {
    if (!f) return '';
    const arr = Array.isArray(pfade) ? pfade : [pfade];
    const v = f.w;
    const bekannt = v !== null && v !== undefined && Number.isFinite(v);
    const a = bekannt ? Math.abs(v) : 0;
    const on = bekannt && a >= SCHWELLE_W;
    let gap = 30; if (a > 6000) gap = 10; else if (a > 3000) gap = 15; else if (a > 1000) gap = 20;
    const speed = (Lt.m ? 0.8 : 1) * (18 + 110 * Math.pow(Math.min(1, a / 10000), 0.6));
    const dur = (gap / speed).toFixed(2);
    const farbe = bekannt ? f.farbe : FARBE.unbekannt;
    const cls = 'kabel g' + gap + (on ? ' on' : '') + (on && v < 0 ? ' rev' : '') + (bekannt ? '' : ' unbekannt');
    const tip = bekannt ? (on ? fmtW(a) : 'kein Fluss (unter ' + SCHWELLE_W + ' W)') : ('-- · ' + (f.why || 'Messwert unbekannt'));
    return '<g class="' + cls + '" data-kabel="' + id + '" style="--dur:' + dur + 's">' + titel(tip)
      + arr.map(d => '<path class="k-case" d="' + d + '" style="stroke-width:' + Lt.mantel + '"/>').join('')
      + arr.map(d => '<path class="k-core" d="' + d + '" stroke="' + farbe + '" style="stroke-width:' + Lt.kabel + '"/>').join('')
      + arr.map(d => '<path class="k-flow" d="' + d + '" style="stroke-width:' + Lt.punkt + '"/>').join('')
      + '</g>';
  }

  // Wertekarte (Desktop) bzw. kompakte Karte (Mobil)
  // Nach dem Zeichnen gemessen: nur Texte, die wirklich zu lang sind, werden auf die freie Breite gestaucht
  // (Kartentexte auf die Kartenbreite, Gerätetexte mit data-frei auf ihre Fläche)
  function stauchen(t, frei) {
    if (typeof t.getComputedTextLength === 'function' && t.getComputedTextLength() > frei) {
      t.setAttribute('data-natur', t.getComputedTextLength().toFixed(1)); t.setAttribute('textLength', frei.toFixed(1)); t.setAttribute('lengthAdjust', 'spacingAndGlyphs');
    }
  }
  function einpassen(wurzel) {
    wurzel.querySelectorAll('#efvChips .chip').forEach(c => {
      const w = +c.querySelector('.bg').getAttribute('width');
      c.querySelectorAll(':scope > text').forEach(t => stauchen(t, w - (+t.getAttribute('x')) - 6));
    });
    wurzel.querySelectorAll('text[data-frei]').forEach(t => stauchen(t, +t.getAttribute('data-frei')));
  }
  // Wertekarte: am Handy wie bisher, am Computer kompakt (Breitbild: die Karten verdecken das Bild möglichst wenig)
  function chip(pos, Lt, o) {
    if (!pos) return '';
    const [x, y, w] = pos; const m = Lt.m;
    const h = m ? 42 : (o.phasen ? (o.phasenV ? 57 : 47) : (o.sub ? 39 : 30));
    const unb = o.v === null;
    let s = '<g class="chip' + (m ? ' m' : '') + (unb ? ' unbekannt' : '') + (o.warn ? ' warnung' : '') + '" transform="translate(' + x + ' ' + y + ')">' + titel(o.tip || '')
      + '<rect class="bg" width="' + w + '" height="' + h + '" rx="' + (m ? 10 : 7) + '"/>'
      + '<circle cx="' + (m ? 10 : 9) + '" cy="' + (m ? 13 : 9.5) + '" r="' + (m ? 4 : 3) + '" fill="' + (o.farbe || 'var(--chip-muted)') + '"/>'
      + '<text class="c-lbl" x="' + (m ? 18 : 16) + '" y="' + (m ? 17 : 12.5) + '">' + esc(o.label) + '</text>'
      + txt('class="c-val" x="' + (m ? 9 : 8) + '" y="' + (m ? 36 : 25) + '"', unb ? '--' : o.text, unb ? o.why : '');
    if (!m && o.sub) s += txt('class="c-sub" x="8" y="34.5"', o.sub, o.subWhy || '');
    if (!m && o.phasen) s += o.phasen;
    return s + '</g>';
  }
  function phasenBalken(M, w) {
    const P = M.netz.phasenA, S = M.netz.sicherung;
    let s = '<g transform="translate(8 30)">';
    if (!P) return s + txt('class="c-sub" x="0" y="9"', 'Phasen --', M.netz.phasenGrund) + '</g>';
    const bw = (w - 16 - 2 * 6) / 3;
    P.forEach((a, i) => {
      const f = S ? clamp(a / S, 0, 1) : 0;
      const x = i * (bw + 6);
      s += '<rect class="phase-bg" x="' + x.toFixed(1) + '" y="0" width="' + bw.toFixed(1) + '" height="4" rx="2"/>'
        + '<rect x="' + x.toFixed(1) + '" y="0" width="' + (bw * f).toFixed(1) + '" height="4" rx="2" fill="' + (f > 0.9 ? '#dc3545' : (f > 0.7 ? '#f59e0b' : '#22c55e')) + '"/>'
        + '<text class="c-sub" x="' + x.toFixed(1) + '" y="13">' + M.netz.phasenText[i] + '</text>'
        + (M.netz.phasenV ? '<text class="c-sub" x="' + x.toFixed(1) + '" y="23">' + fmtZ(M.netz.phasenV[i], 0) + ' V</text>' : '');
    });
    return s + '</g>';
  }

  function szene(M, Lt) {
    const S = Lt.streifen;
    let o = '';
    o += '<defs>'
      + '<linearGradient id="efvSkyGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0" style="stop-color:var(--sky-top)"/><stop offset=".6" style="stop-color:var(--sky-mid)"/><stop offset="1" style="stop-color:var(--sky-bot)"/></linearGradient>'
      + '<radialGradient id="efvSunGlow"><stop offset="0" stop-color="#fff6c4" stop-opacity=".95"/><stop offset=".35" stop-color="#ffd766" stop-opacity=".45"/><stop offset="1" stop-color="#ffd766" stop-opacity="0"/></radialGradient>'
      + '<radialGradient id="efvLampGlow"><stop offset="0" stop-color="#ffe3a3" stop-opacity=".9"/><stop offset="1" stop-color="#ffe3a3" stop-opacity="0"/></radialGradient>'
      + '<linearGradient id="efvMetal" x1="0" x2="1"><stop offset="0" style="stop-color:var(--metal-1)"/><stop offset="1" style="stop-color:var(--metal-2)"/></linearGradient>'
      + '<linearGradient id="efvPvGrad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color:var(--pv-cell-2)"/><stop offset="1" style="stop-color:var(--pv-cell)"/></linearGradient>'
      + '<pattern id="efvSchraffur" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="rgba(148,163,184,.25)"/><line x1="0" y1="0" x2="0" y2="6" stroke="rgba(148,163,184,.8)" stroke-width="2"/></pattern>'
      + '<symbol id="efvCloudShape" viewBox="0 0 140 70"><circle cx="38" cy="44" r="22"/><circle cx="70" cy="30" r="28"/><circle cx="104" cy="44" r="21"/><rect x="26" y="42" width="92" height="26" rx="13"/></symbol>'
      + S.map((s, i) => '<clipPath id="efvClip' + i + '"><rect x="' + s.x + '" y="' + s.y + '" width="' + s.w + '" height="' + (s.yEnd - s.y) + '"' + (Lt.m ? ' rx="10"' : '') + '/></clipPath>').join('')
      + '</defs>';
    const zweiterStreifen = Lt.m && (M.wb.some(b => b.sichtbar) || M.ext.sichtbar);
    S.forEach((s, i) => { if (i === 0 || zweiterStreifen) o += himmelStreifen(s, i); });
    if (Lt.m && zweiterStreifen) o += '<text class="lbl-s" x="' + (Lt.w / 2) + '" y="' + (S[1].y - 2) + '" text-anchor="middle">Stellplatz</text>';
    // Außentemperatur als eine Zeile im Himmel (über Sonne, Mond und Wolken)
    if (M.aussen) o += txt('id="efvAussen" class="aussen" x="' + Lt.aussen[0] + '" y="' + Lt.aussen[1] + '"', M.aussen.text, M.aussen.tip);

    // Netz
    o += mast(Lt.mast) + trafo(Lt.trafo, M);
    // Wärmequelle im Garten bzw. im Erdreich
    if (M.wp.sichtbar) o += quelle(Lt, M);
    // Haus und Dach
    o += haus(Lt, M);
    const zwei = M.pv.dach.length > 1;
    const felder = zwei ? Lt.felder2 : Lt.felder1;
    felder.forEach((f, i) => {
      const fl = M.pv.dach[i] || M.pv.dach[0];
      o += pvFeld(f, fl.titel + ': ' + (fl.w.v === null ? '-- (' + fl.w.why + ')' : fmtW(fl.w.v)));
    });
    if (M.wb.some(b => b.sichtbar) || M.ext.sichtbar) o += carport(Lt.carport, M);
    if (M.ext.sichtbar) o += wrBox(Lt.wr, M);

    // Leitungen (unter den Geräten)
    const P = Lt.pfade, F = M.F;
    let k = '';
    if (zwei) { k += kabel('pv1', P.pv1, F.pv1, Lt) + kabel('pv2', P.pv2, F.pv2, Lt) + kabel('pv', P.pv, F.pv, Lt); }
    else k += kabel('pv', P.pvEinzel, F.pv, Lt);
    if (M.ext.sichtbar) k += kabel('ext', P.ext, F.ext, Lt);
    k += kabel('netz', P.netz, F.netz, Lt);
    k += kabel('akku', P.akku, F.akku, Lt);
    const agg = M.verbrauch.sichtbar;
    if (agg) k += kabel('verbrauch', P.verbrauch, F.verbrauch, Lt);
    k += kabel('haus', agg ? P.haus : P.hausDirekt, F.haus, Lt);
    if (M.klima.sichtbar) k += kabel('klima', agg ? P.klima : P.klimaDirekt, F.klima, Lt);
    // Mit Innengerät steht der Speicher links von der Wärmepumpe (eigene Lage, sofern die Ansicht eine hat)
    const innen = M.wp.sichtbar && M.wp.art !== 'luft';
    if (M.wp.sichtbar) k += kabel('wp', (M.wp.art === 'luft') ? P.wpAussen : P.wpInnen, F.wp, Lt);
    if (M.hs.sichtbar) k += kabel('hs', innen ? (P.hsInnen || P.hs) : ((M.wp.sichtbar && M.wp.art === 'luft') ? P.hsLuft : P.hs), F.hs, Lt);
    M.wb.forEach(b => { if (b.sichtbar) k += kabel('wb' + b.slot, P['wb' + b.slot], F['wb' + b.slot], Lt); });
    o += '<g id="efvKabel">' + k + '</g>';
    if (Lt.m && zweiterStreifen && Lt.wrap) {
      // Fortsetzungsmarken: Leitungen laufen links aus dem Hausstreifen und links in den Stellplatz
      const aus = [], ein = [];
      M.wb.forEach(b => { if (b.sichtbar) { aus.push(Lt.wrap.aus['wb' + b.slot]); ein.push(Lt.wrap.ein['wb' + b.slot]); } });
      if (M.ext.sichtbar) { aus.push(Lt.wrap.aus.ext); ein.push(Lt.wrap.ein.ext); }
      o += '<g class="wrap-marks">' + titel('Die Leitung läuft im Bildstreifen „Stellplatz“ weiter')
        + aus.map(y => '<path class="wrap-mark" d="M9 ' + (y - 5) + ' L2 ' + y + ' L9 ' + (y + 5) + 'Z"/>').join('')
        + ein.map(y => '<path class="wrap-mark" d="M1 ' + (y - 5) + ' L8 ' + y + ' L1 ' + (y + 5) + 'Z"/>').join('') + '</g>';
    }

    // Heizwasser zwischen Wärmepumpe und Speicher: kurze Leitung, nur Darstellung
    if (M.wp.sichtbar && Lt.heizrohre) {
      const hr = Lt.heizrohre[M.wp.art === 'luft' ? 'luft' : 'innen'];
      o += '<g id="efvHeizrohre">' + titel('Heizwasser zwischen Wärmepumpe und Speicher (Darstellung, ohne Messwert)')
        + '<path class="rohr" stroke="#e5673b" d="' + hr.warm + '"/><path class="rohr" stroke="#4f86e8" d="' + hr.kalt + '"/></g>';
    }

    // Geräte im Haus
    o += zaehler(Lt.zaehler);
    if (agg) o += verteiler(Lt.verteiler);
    o += e3dcBox(Lt.e3dc, M) + akkuBox(Lt.akku, M);
    if (M.wp.sichtbar && !(M.wp.art === 'luft')) o += wpInnenBox(Lt.wpInnen, M);
    if (M.hs.sichtbar || M.wp.sichtbar) o += speicherBox((innen && Lt.speicherInnen) || Lt.speicher, M);
    const [sx, sy] = Lt.steckdose;
    o += '<g id="efvSteckdose">' + titel(M.haus.titel) + '<rect class="socket" x="' + (sx - 7) + '" y="' + (sy - 9) + '" width="14" height="14" rx="3"/><circle cx="' + (sx - 2.5) + '" cy="' + (sy - 2) + '" r="1.3" fill="var(--cab-line)"/><circle cx="' + (sx + 2.5) + '" cy="' + (sy - 2) + '" r="1.3" fill="var(--cab-line)"/></g>';
    if (M.klima.sichtbar) {
      o += klimaInnen(Lt.klimaInnen, M) + '<path class="klimarohr" d="' + Lt.klimaRohr + '" stroke="var(--cab-line)" stroke-width="2.5" fill="none"/>' + klimaAussen(Lt.klimaAussen, M);
    }
    if (M.wp.sichtbar && (M.wp.art === 'luft')) o += wpAussen(Lt.wpAussen, M);

    // Stellplatz: Ladeleitungen, Autos, Wallboxen
    const wbs = M.wb.filter(b => b.sichtbar);
    const nurEine = wbs.length === 1;
    const kWb = Lt.m ? 0.8 : 1;
    const autoVon = b => (nurEine ? Object.assign({}, Lt.autoEinzel, b.slot === 2 ? { dir: -1, x: Lt.autoEinzel.x + 30 } : {}) : Lt.auto[b.slot - 1]);
    // hinteres Auto zuerst zeichnen
    wbs.slice().sort((p, q2) => (autoVon(p).yG - autoVon(q2).yG)).forEach(b => { if (b.steckt) o += auto(autoVon(b), b, M, b.slot - 1); });
    const ladeLt = Object.assign({}, Lt, { kabel: Lt.kabel * 0.7, mantel: Lt.mantel * 0.7, punkt: Lt.punkt * 0.8 });
    wbs.forEach(b => { if (b.steckt) o += kabel('lade' + b.slot, ladeweg(Lt.wb[b.slot - 1], kWb, autoPort(autoVon(b))), F['lade' + b.slot], ladeLt); });
    wbs.forEach(b => { o += wallbox(Lt.wb[b.slot - 1], b, M, kWb); });
    wbs.forEach(b => { if (b.steckt) o += ladeSymbol(b, autoPort(autoVon(b)), Lt.m ? 0.9 : 1); });

    // Wertekarten
    const C = Lt.chips, cs = [];
    if (zwei && M.pv.zugeordnet) {
      M.pv.dach.forEach((fl, i) => cs.push(chip(C['pv' + (i + 1)], Lt, { label: Lt.m ? (fl.name || 'Fläche ' + fl.nr) + (richtung(fl.azi) ? ' ' + richtung(fl.azi) : '') : fl.titel, v: fl.w.v, text: fmtW(fl.w.v), why: fl.w.why, farbe: FARBE.pv, tip: fl.titel })));
    } else {
      cs.push(chip(C.pvEinzel, Lt, { label: Lt.m ? (M.pv.inklExt ? 'PV inkl. Zusatz' : (M.ext.sichtbar ? 'E3DC-PV' : 'PV')) : M.pv.hauptTitel, v: M.pv.haupt.v, text: fmtW(M.pv.haupt.v), why: M.pv.haupt.why,
        sub: zwei ? 'Aufteilung je Fläche nicht zugeordnet' : '', farbe: FARBE.pv,
        tip: M.pv.inklExt ? 'Der Zusatz-WR liefert keinen gültigen Wert; sein Anteil steckt in dieser Zahl' : (zwei ? 'Die Strings der Flächen sind keiner Messung zugeordnet; gemessen ist nur die Summe' : '') }));
    }
    const nz = M.netz;
    cs.push(chip(C.netz, Lt, {
      label: Lt.m ? nz.text : 'Netz' + (nz.frequenzText ? ' · ' + nz.frequenzText : '') + (nz.preis !== null ? ' · ' + fmtZ(nz.preis, 1) + ' ct/kWh' : ''),
      v: nz.w.v, text: nz.w.v === null ? '--' : (Lt.m ? fmtW(Math.abs(nz.w.v)) : nz.text + ' ' + fmtW(Math.abs(nz.w.v))), why: nz.w.why, farbe: nz.farbe,
      phasen: Lt.m ? '' : phasenBalken(M, C.netz[2]), phasenV: M.netz.phasenA && M.netz.phasenV,
      tip: 'Netz: positiv Bezug, negativ Einspeisung · Hausanschluss je Phase' + (nz.sicherung ? ' ' + fmtZ(nz.sicherung, 0) + ' A' : '')
        + (nz.frequenzText ? ' · Netzfrequenz ' + nz.frequenzText + ': ' + nz.frequenzHinweis : '')
        + (nz.phasenA && nz.phasenV ? ' · Strom und Spannung je Phase vom Leistungsmesser' : '')
        + (({ cheap: ' · Preisstufe günstig', average: ' · Preisstufe mittel', expensive: ' · Preisstufe teuer' })[nz.preisStufe] || ''),
    }));
    const ak = M.akku;
    cs.push(chip(C.akku, Lt, {
      label: Lt.m ? 'Akku ' + (ak.soc.v === null ? '--' : Math.round(ak.soc.v) + ' %') : 'Hauskraftwerk · ' + ak.text.replace('Akku ', ''),
      v: ak.w.v, text: ak.w.v === null ? '--' : (ak.w.v > SCHWELLE_W ? '+' : (ak.w.v < -SCHWELLE_W ? '−' : '')) + fmtW(Math.abs(ak.w.v)), why: ak.w.why, farbe: ak.farbe,
      sub: 'Ladestand ' + (ak.soc.v === null ? '--' : Math.round(ak.soc.v) + ' %') + (ak.reserve !== null && ak.reserve > 0 ? ' · Reserve ' + Math.round(ak.reserve) + ' %' : ''), subWhy: ak.soc.v === null ? ak.soc.why : '',
      tip: 'Akku: positiv Laden, negativ Entladen' + (ak.reserve !== null ? ' · Notstromreserve ' + Math.round(ak.reserve) + ' % (rote Linie)' : '') + (ak.regel ? ' · Regelart: ' + ak.regel : ''),
    }));
    if (M.verbrauch.sichtbar) {
      const vb = M.verbrauch;
      cs.push(chip(C.verbrauch, Lt, { label: Lt.m ? 'Verbrauch' : 'Verbrauch gesamt', v: vb.w.v, text: (vb.untergrenze ? '≥ ' : '') + fmtW(vb.w.v), why: vb.w.why, farbe: FARBE.consumption,
        sub: vb.untergrenze ? 'unvollständig' : 'Haus und Verbraucher', subWhy: vb.grund, tip: vb.grund || 'Summe aus Haus und allen Verbrauchern; jeder Verbraucher zählt genau einmal' }));
    }
    const hs = M.haus;
    cs.push(chip(C.haus, Lt, { label: Lt.m ? hs.titelKurz : hs.titelKarte, v: hs.w.v, text: fmtW(hs.w.v), why: hs.w.why, farbe: FARBE.home,
      sub: hs.sub, subWhy: hs.grund, tip: hs.grund || 'Hausverbrauch ohne die separat gemessenen Verbraucher' }));
    if (M.wp.sichtbar) {
      const wp = M.wp;
      // Am Verdichter: unter der Außeneinheit (Luft) bzw. unter dem Innengerät, nicht an der Wärmequelle
      cs.push(chip((wp.art !== 'luft' && C.wpInnen) || C.wp, Lt, { label: Lt.m ? 'Wärmepumpe' : 'Wärmepumpe · ' + ({ luft: 'Luft', sole: 'Sole', kollektor: 'Sole', wasser: 'Wasser', direkt: 'Direktverd.', offen: 'Quelle offen' }[wp.art]),
        v: wp.w.v, text: (wp.geschaetzt ? 'ca. ' : '') + fmtW(wp.w.v), why: wp.w.why, farbe: FARBE.heatpump,
        sub: wpModus(wp.modus) + (wp.ww !== null ? ' · ' + fmtZ(wp.ww, 0) + ' °C' : ''),
        tip: wp.hersteller + ' · ' + wp.artText + (wp.ww !== null ? ' · Speicher ' + fmtZ(wp.ww) + ' °C' : '') }));
    }
    if (M.klima.sichtbar) {
      const kl = M.klima;
      cs.push(chip(C.klima, Lt, { label: 'Klima' + (kl.anzahl > 1 ? (Lt.m ? ' (' + kl.anzahl + ')' : ' (' + kl.anzahl + ' Geräte)') : ''), v: kl.w.v, text: fmtW(kl.w.v), why: kl.w.why, farbe: FARBE.climate,
        sub: kl.w.v === null ? 'steckt im Hauswert' : ((kl.w.v ?? 0) >= 50 ? 'kühlt bzw. heizt' : 'aus'), tip: kl.geraete.join(' · ') }));
    }
    if (M.hs.sichtbar) {
      const h = M.hs;
      cs.push(chip(((M.wp.sichtbar && M.wp.art !== 'luft') ? null : C.hsFrei) || C.hs, Lt, { label: 'Heizstab', v: h.w.v, text: fmtW(h.w.v), why: h.w.why, farbe: FARBE.heater,
        sub: 'Wasser ' + (h.wasser !== null ? fmtZ(h.wasser) + ' °C' : '--') + (h.ziel !== null ? ' / ' + fmtZ(h.ziel, 0) + ' °C' : '') }));
    }
    if (M.ext.sichtbar) {
      cs.push(chip(C.ext, Lt, { label: M.ext.titel, v: M.ext.w.v, text: fmtW(M.ext.w.v), why: M.ext.w.why, farbe: FARBE.external_pv,
        tip: 'Zusatz-Wechselrichter: Gesamtleistung' }));
    }
    const wbAnzahl = M.wb.filter(b => b.sichtbar).length;
    M.wb.forEach(b => {
      if (!b.sichtbar) return;
      const zustand = b.unbekannt ? 'Messung --' : (b.steckt ? ((b.fluss ?? 0) >= SCHWELLE_W ? 'lädt' : 'gesteckt') : 'frei');
      cs.push(chip(wbAnzahl === 1 && b.slot === 1 ? C.wbEinzel : C['wb' + b.slot], Lt, { label: b.kurz, v: b.w.v, text: fmtW(b.w.v), why: b.w.why, farbe: b.farbe,
        sub: zustand, subWhy: b.unbekannt ? b.w.why : '', warn: b.unbekannt,
        tip: b.titel + ' · ' + b.typText + ' · '
          + (b.extern ? 'Externe Wallbox: steckt im gemessenen Hausverbrauch und wird dort herausgerechnet' : 'E3DC-Wallbox: eigener Messwert vom E3DC')
          + (b.phasen && (b.fluss ?? 0) >= SCHWELLE_W ? ' · lädt ' + b.phasen + '-phasig' : '') }));
    });
    o += '<g id="efvChips">' + cs.join('') + '</g>';
    return o;
  }

  // ---------------------------------------------------------------------------------------------
  // Himmel, Tageszeit und Wetter (gemeinsame Paletten und Formeln mit der WP-Vorschau)
  // ---------------------------------------------------------------------------------------------
  const CLOUDS = [[0.03, 0.14, 1.0], [0.25, 0.07, 1.3], [0.43, 0.19, 0.9], [0.63, 0.05, 1.1], [0.82, 0.17, 1.2], [0.92, 0.06, 0.8]];

  function himmel(svg, M, Lt, theme) {
    const { mix, lerpKeys, PAL, sunPosition, moonAge, moonPath, rng, el } = window.E3DCSceneSky;
    const R = rng(7);
    const date = new Date(M.zeitMs);
    const { alt, az } = sunPosition(date, M.lat, M.lon);
    const P = PAL[theme];
    const wx = M.wetter.wx;
    const over = wx === 'bedeckt' || wx === 'regen' || wx === 'schnee';
    const desat = over ? 0.45 : (wx === 'leicht' ? 0.12 : 0);
    const day = clamp((alt + 6) / 14, 0, 1);
    const set = (k, v) => svg.style.setProperty(k, v);
    set('--sky-top', mix(lerpKeys(P.skyTop, alt), P.veil, desat));
    set('--sky-mid', mix(lerpKeys(P.skyMid, alt), P.veil, desat));
    set('--sky-bot', mix(lerpKeys(P.skyBot, alt), P.veil, desat * 0.8));
    set('--hill-far', lerpKeys(P.hillFar, alt)); set('--hill-near', lerpKeys(P.hillNear, alt));
    let grass = lerpKeys(P.grass, alt); if (wx === 'schnee') grass = mix(grass, '#eef4f8', 0.8);
    set('--grass', grass);
    set('--wall', lerpKeys(P.wall, alt)); set('--roof', lerpKeys(P.roof, alt));
    set('--room', lerpKeys(P.room, alt)); set('--room-tech', lerpKeys(P.roomTech, alt)); set('--wall-inner', lerpKeys(P.wallInner, alt));
    set('--veil', P.veil);
    let cloud = mix(P.cloudNight, P.cloudDay, day); if (over) cloud = mix(cloud, P.storm, 0.35 * day);
    set('--cloud', cloud);
    const sets = { klar: [1], leicht: [0, 2, 4], bedeckt: [0, 1, 2, 3, 4, 5], regen: [0, 1, 2, 3, 4, 5], schnee: [0, 1, 2, 3, 4, 5], none: [] };
    svg.querySelectorAll('.streifen').forEach((g) => {
      const i = +g.dataset.streifen, s = Lt.streifen[i];
      const h = s.yG - s.y, w = s.w;
      const stars = g.querySelector('.stars'), clouds = g.querySelector('.clouds'), rain = g.querySelector('.rain'), snow = g.querySelector('.snow'), peb = g.querySelector('.pebbles');
      for (let n = 0; n < (Lt.m ? 24 : 55); n++) el('circle', { cx: (R() * w).toFixed(1), cy: (s.y + R() * h * 0.6).toFixed(1), r: (0.6 + R() * 1.2).toFixed(2), fill: '#fff', opacity: (0.4 + R() * 0.6).toFixed(2) }, stars);
      stars.setAttribute('opacity', (lerpKeys(P.stars, alt) * (over ? 0.08 : (wx === 'leicht' ? 0.6 : 1))).toFixed(2));
      const k = Lt.m ? 0.55 : 1;
      CLOUDS.forEach(([fx, fy, sc], ci) => {
        const on = (sets[wx] || []).includes(ci);
        const wg = el('g', { class: 'cloud', opacity: on ? (wx === 'klar' ? 0.45 : wx === 'leicht' ? 0.85 : 0.95) : 0 }, clouds);
        const d = el('g', { class: 'drift', style: 'animation-duration:' + (70 + ci * 13) + 's;animation-delay:' + (-ci * 11 - phaseS).toFixed(2) + 's' }, wg);
        el('use', { href: '#efvCloudShape', x: (fx * w).toFixed(1), y: (s.y + fy * h).toFixed(1), width: 140 * sc * k, height: 70 * sc * k }, d);
      });
      for (let n = 0; n < 60; n++) { const x = R() * w, y = s.y + R() * h; el('line', { class: 'drop', x1: x.toFixed(1), y1: y.toFixed(1), x2: (x - 4).toFixed(1), y2: (y + 14).toFixed(1), style: 'animation-delay:' + (-R()).toFixed(2) + 's' }, rain); }
      for (let n = 0; n < 60; n++) el('circle', { class: 'flake', cx: (R() * w).toFixed(1), cy: (s.y + R() * h).toFixed(1), r: (1.2 + R() * 1.6).toFixed(1), style: 'animation-delay:' + (-R() * 7).toFixed(2) + 's' }, snow);
      rain.style.display = wx === 'regen' ? '' : 'none'; snow.style.display = wx === 'schnee' ? '' : 'none';
      const x0 = +peb.dataset.x0, x1 = +peb.dataset.x1, y0 = +peb.dataset.y0, y1 = +peb.dataset.y1;
      for (let n = 0; n < (Lt.m ? 28 : 70); n++) el('ellipse', { class: 'pebble', cx: (x0 + R() * (x1 - x0)).toFixed(1), cy: (y0 + R() * (y1 - y0)).toFixed(1), rx: (1.5 + R() * 3).toFixed(1), ry: (1 + R() * 2).toFixed(1) }, peb);
      g.querySelector('.veil').setAttribute('opacity', over ? (wx === 'regen' ? 0.4 : wx === 'schnee' ? 0.22 : 0.3) : 0);
      const sx = clamp(w * (0.05 + (az - 90) / 180 * 0.75), 20, w - 20), sy = clamp(s.y + h * (0.62 - alt * 0.0115), s.y + 26, s.yG - 30);
      const sun = g.querySelector('.sun');
      sun.setAttribute('transform', 'translate(' + sx.toFixed(1) + ' ' + sy.toFixed(1) + ') scale(' + (Lt.m ? 0.7 : 1) + ')');
      sun.setAttribute('opacity', (i > 0 ? 0 : clamp((alt + 3) / 5, 0, 1) * (over ? 0.3 : wx === 'leicht' ? 0.85 : 1)).toFixed(2));
      g.querySelector('.sun-disk').setAttribute('fill', mix('#ff9a4d', '#ffe27a', clamp(alt / 12, 0, 1)));
      const maz = (az + 180) % 360, malt = clamp(-alt * 0.9, 8, 55);
      const mx = clamp(w * (0.05 + (maz - 90) / 180 * 0.75), 30, w - 30), my = clamp(s.y + h * (0.62 - malt * 0.0115), s.y + 30, s.y + h * 0.55);
      const moon = g.querySelector('.moon');
      moon.setAttribute('transform', 'translate(' + mx.toFixed(1) + ' ' + my.toFixed(1) + ') scale(' + (Lt.m ? 0.8 : 1) + ')');
      moon.setAttribute('opacity', (i > 0 ? 0 : 1) * (clamp((-alt - 2) / 6, 0, 1) * (over ? 0.25 : 1)).toFixed(2));
      g.querySelector('.moon-lit').setAttribute('d', moonPath(14, moonAge(date)));
      const sg = g.querySelector('.snow-ground'); if (sg) sg.style.display = wx === 'schnee' ? '' : 'none';
    });
    svg.querySelectorAll('.snow-roof, .pv-schnee').forEach(n => { n.style.display = wx === 'schnee' ? '' : 'none'; });
    const lamp = lerpKeys(P.lamp, alt);
    svg.querySelectorAll('.lamp-glow').forEach(n => n.setAttribute('opacity', lamp.toFixed(2)));
    svg.querySelectorAll('.warm-tint').forEach(n => n.setAttribute('opacity', (lamp * (theme === 'dark' ? 0.08 : 0.05)).toFixed(3)));
    M.tag = { alt, phase: alt > 6 ? 'Tag' : alt > -6 ? (az < 180 ? 'Morgen' : 'Abend') : 'Nacht' };
  }

  // ---------------------------------------------------------------------------------------------
  // Karte: Kopf, Bild, Legende, Statuszeile, Werte
  // ---------------------------------------------------------------------------------------------
  function kachel(label, text, why, farbe, sub, warn) {
    return '<div class="val' + (warn ? ' warnung' : '') + '"' + (why ? ' title="' + esc(why) + '"' : '') + '><span class="farbe" style="background:' + farbe + '"></span><div class="l">' + esc(label) + '</div><div class="v">' + esc(text) + '</div>' + (sub ? '<div class="s">' + esc(sub) + '</div>' : '') + '</div>';
  }
  function karte(M, Lt, theme) {
    const L = M.L;
    const zeit = new Date(M.zeitMs);
    const hh = String(zeit.getHours()).padStart(2, '0'), mi = String(zeit.getMinutes()).padStart(2, '0');
    const preis = M.netz.preis;
    const pStufe = { cheap: ['b-ok', 'günstig'], average: ['b-muted', 'mittel'], expensive: ['b-danger', 'teuer'] }[M.netz.preisStufe] || ['b-muted', ''];
    let h = '<div class="efv-card"><div class="head"><div class="title">'
      + '<svg width="30" height="30" viewBox="0 0 24 24" aria-hidden="true"><path d="M13 2 4 14h7l-1 8 9-12h-7z" fill="var(--accent)"/></svg>'
      + '<div><h2>Energiefluss</h2><div class="sub">Anlagenbild · Vorschau, nur Anzeige</div></div></div><div class="badges">'
      + '<span class="efv-badge b-muted"' + (M.alterS === null ? ' title="Datenalter unbekannt"' : '') + '>' + (M.alterS === null ? 'Datenalter --' : 'Daten vor ' + M.alterS + ' s') + '</span>'
      + (M.akku.regel ? '<span class="efv-badge b-info" title="Regelart des Speichers">' + esc(M.akku.regel) + '</span>' : '')
      + (preis !== null ? '<span class="efv-badge ' + pStufe[0] + '" title="Strompreis' + (pStufe[1] ? ' (' + pStufe[1] + ')' : '') + '">' + fmtZ(preis, 1) + ' ct/kWh</span>' : '')
      // Vollbild nur, wo der Browser es für die Seite erlaubt (am Handy oft nicht); zurück auch mit Esc
      + (M.vollbild && M.vollbild.moeglich ? '<button type="button" class="efv-badge b-muted efv-vollbild" aria-pressed="' + (M.vollbild.aktiv ? 'true' : 'false') + '" title="'
        + (M.vollbild.aktiv ? 'Vollbild beenden (auch mit Esc)' : 'Anlagenbild über den ganzen Bildschirm, etwa am Fernseher oder Tablet') + '">'
        + '<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="' + (M.vollbild.aktiv ? 'M4 1v3H1M8 1v3h3M4 11V8H1M8 11V8h3' : 'M1 4V1h3M11 4V1H8M1 8v3h3M11 8v3H8') + '" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>'
        + (M.vollbild.aktiv ? 'Vollbild beenden' : 'Vollbild') + '</button>' : '')
      + '</div></div>';
    h += '<div class="scene-wrap"><svg id="efvScene" class="efv-scene" viewBox="0 0 ' + Lt.w + ' ' + ((Lt.m && !(M.wb.some(b => b.sichtbar) || M.ext.sichtbar)) ? Lt.streifen[0].yEnd : Lt.h) + '" role="img" aria-labelledby="efvT efvD">'
      + '<title id="efvT">Anlagenbild des Energieflusses</title><desc id="efvD">Schematisches Bild von PV, Netz, Hauskraftwerk mit Akku, Haus und den Verbrauchern. Laufende Punkte zeigen gemessenen Fluss; die Werte stehen zusätzlich unter dem Bild.</desc>'
      + szene(M, Lt) + '</svg></div>';
    h += '<div class="legend"><span><i style="background:' + FARBE.pv + '"></i>PV</span><span><i style="background:' + FARBE.grid_import + '"></i>Netzbezug</span><span><i style="background:' + FARBE.grid_export + '"></i>Einspeisung</span>'
      + '<span><i style="background:' + FARBE.battery_charge + '"></i>Akku</span><span><i style="background:' + FARBE.home + '"></i>Haus und Verbrauch</span>'
      + (M.wp.sichtbar ? '<span><i style="background:' + FARBE.heatpump + '"></i>Wärmepumpe</span>' : '') + '<span><i style="background:' + FARBE.unbekannt + ';background-image:repeating-linear-gradient(90deg,transparent 0 4px,var(--surface) 4px 8px)"></i>Wert unbekannt</span>'
      + '<span>Laufende Punkte = gemessener Fluss (Richtung und Stärke), erst ab ' + SCHWELLE_W + ' W</span></div>';
    const v = M.verbrauch;
    h += '<div class="statusbar">'
      + '<span class="pill">PV <b' + (M.pv.total.why ? ' title="' + esc(M.pv.total.why) + '"' : '') + '>' + fmtW(M.pv.total.v) + '</b></span>'
      + (M.erzeugung.sichtbar ? '<span class="pill" title="E3DC-PV und Zusatz-WR">Erzeugung <b>' + fmtW(M.erzeugung.w.v) + '</b></span>' : '')
      + (v.sichtbar ? '<span class="pill"' + (v.grund || v.w.why ? ' title="' + esc(v.grund || v.w.why) + '"' : '') + '>Verbrauch <b>' + (v.untergrenze ? '≥ ' : '') + fmtW(v.w.v) + '</b></span>' : '')
      + '<span class="pill">' + esc(M.netz.text) + ' <b' + (M.netz.w.why ? ' title="' + esc(M.netz.w.why) + '"' : '') + '>' + (M.netz.w.v === null ? '--' : fmtW(Math.abs(M.netz.w.v))) + '</b></span>'
      + '<span class="pill">Akku <b' + (M.akku.soc.why ? ' title="' + esc(M.akku.soc.why) + '"' : '') + '>' + (M.akku.soc.v === null ? '--' : Math.round(M.akku.soc.v) + ' %') + '</b></span>'
      + '<span class="pill" title="' + esc(M.wetter.why) + '">' + hh + ':' + mi + ' · ' + esc(M.tag ? M.tag.phase : '') + '</span>'
      + '</div>';
    // Werte
    const t = [];
    if (M.pv.dach.length > 1 && M.pv.zugeordnet) M.pv.dach.forEach(f => t.push(kachel(f.titel, fmtW(f.w.v), f.w.why, FARBE.pv, '')));
    t.push(kachel(M.pv.hauptTitel, fmtW(M.pv.haupt.v), M.pv.haupt.why, FARBE.pv, M.pv.dach.length > 1 && !M.pv.zugeordnet ? 'Aufteilung je Fläche nicht zugeordnet' : ''));
    if (M.ext.sichtbar) t.push(kachel(M.ext.titel, fmtW(M.ext.w.v), M.ext.w.why, FARBE.external_pv, 'eigener Wechselrichter'));
    t.push(kachel(M.netz.text === 'Netz' ? 'Netz' : 'Netz · ' + M.netz.text, M.netz.w.v === null ? '--' : fmtW(Math.abs(M.netz.w.v)), M.netz.w.why, M.netz.farbe,
      (M.netz.phasenText ? M.netz.phasenText.join(' · ') : 'Phasen --') + (M.netz.frequenzText ? ' · ' + M.netz.frequenzText : '')));
    t.push(kachel(M.akku.text, M.akku.w.v === null ? '--' : fmtW(Math.abs(M.akku.w.v)), M.akku.w.why, M.akku.farbe, 'Ladestand ' + (M.akku.soc.v === null ? '--' : Math.round(M.akku.soc.v) + ' %')));
    t.push(kachel(M.haus.titel, fmtW(M.haus.w.v), M.haus.w.why || M.haus.grund, FARBE.home, M.haus.inkl.length ? 'Einzelmessung fehlt' : ''));
    if (v.sichtbar) t.push(kachel('Verbrauch gesamt', (v.untergrenze ? '≥ ' : '') + fmtW(v.w.v), v.w.why || v.grund, FARBE.consumption, v.untergrenze ? 'unvollständig' : ''));
    if (M.wp.sichtbar) t.push(kachel('Wärmepumpe', (M.wp.geschaetzt ? 'ca. ' : '') + fmtW(M.wp.w.v), M.wp.w.why, FARBE.heatpump, M.wp.artText + ' · ' + wpModus(M.wp.modus)));
    if (M.hs.sichtbar) t.push(kachel('Heizstab', fmtW(M.hs.w.v), M.hs.w.why, FARBE.heater, M.hs.wasser !== null ? 'Wasser ' + fmtZ(M.hs.wasser) + ' °C' : ''));
    if (M.klima.sichtbar) t.push(kachel('Klima', fmtW(M.klima.w.v), M.klima.w.why || M.klima.geraete.join(' · '), FARBE.climate, M.klima.anzahl > 1 ? M.klima.anzahl + ' Geräte' : ''));
    M.wb.forEach(b => { if (b.sichtbar) t.push(kachel(b.titel + ' · ' + b.typText, fmtW(b.w.v), b.w.why, b.farbe, b.unbekannt ? 'Wallboxmessung unbekannt' : (b.steckt ? b.autoName + ' ' + (b.autoSoc.v === null ? '--' : Math.round(b.autoSoc.v) + ' %') : 'kein Fahrzeug'), b.unbekannt)); });
    h += '<div class="panel"><div class="grid">' + t.join('') + '</div><p class="note">Fehlt ein Messwert, steht dort „--“ mit dem Grund im Tooltip; es wird nie ein Ersatzwert wie 0 angezeigt. Jeder Verbraucher zählt genau einmal: Fehlt seine Einzelmessung, steckt er im Hauswert („Haus inkl. …“).</p></div>';
    h += '<div class="foot"><span>Datenstand: ' + esc(L.time || '--') + '</span><span>Vorschau, nur Anzeige</span></div></div>';
    return h;
  }

  // ---------------------------------------------------------------------------------------------
  // Start auf der Seite: Konfiguration vom Server, Messwerte aus der Abfrage des Dashboards
  // ---------------------------------------------------------------------------------------------
  let phaseS = 0;            // Laufzeit seit Seitenaufruf: Animationen laufen bei jeder Aktualisierung weiter
  const t0 = Date.now();
  function starten(doc) {
    const root = doc.getElementById('efv-root');
    const stateNode = doc.getElementById('efv-state');
    if (!root || !stateNode || root.dataset.efvGestartet === '1') return;
    root.dataset.efvGestartet = '1';
    let K = {};
    try { K = JSON.parse(stateNode.textContent) || {}; } catch (e) { K = {}; }
    if (K.farben && typeof K.farben === 'object') {
      Object.keys(K.farben).forEach(k => { if (/^#[0-9a-fA-F]{6}$/.test(String(K.farben[k]))) FARBE[k] = K.farben[k]; });
    }
    let live = null, letzteBreite = 0, letztesHtml = '', letztesThema = '';
    const meldung = (text) => { root.innerHTML = '<div class="efv-card"><div class="panel"><p class="note">' + esc(text) + '</p></div></div>'; letztesHtml = ''; };
    // Vollbild für die ganze Karte (#efv-root bleibt bei jeder Aktualisierung bestehen, nur ihr Inhalt wird neu gezeichnet)
    const vbAktiv = () => (doc.fullscreenElement || doc.webkitFullscreenElement || null) === root;
    const vbMoeglich = !!(doc.fullscreenEnabled || doc.webkitFullscreenEnabled) && !!(root.requestFullscreen || root.webkitRequestFullscreen);
    root.addEventListener('click', (ev) => {
      const t = ev.target && ev.target.closest ? ev.target.closest('.efv-vollbild') : null;
      if (!t) return;
      const r = vbAktiv() ? (doc.exitFullscreen || doc.webkitExitFullscreen).call(doc) : (root.requestFullscreen || root.webkitRequestFullscreen).call(root);
      if (r && typeof r.catch === 'function') r.catch(() => {});
    });
    function zeichnen() {
      if (!live) { meldung('Messwerte werden geladen …'); return; }
      const sky = global.E3DCSceneSky;
      const theme = sky ? sky.effectiveTheme() : 'light';
      const breite = root.getBoundingClientRect().width;
      letzteBreite = breite;
      const Lt = breite < 640 ? MOBIL : DESKTOP;
      let M;
      try { M = modell({ konfiguration: K, live }); } catch (e) { meldung('Anlagenbild derzeit nicht verfügbar: ' + e.message); return; }
      M.tag = null;
      M.vollbild = { moeglich: vbMoeglich, aktiv: vbAktiv() };
      const html = karte(M, Lt, theme);
      if (html === letztesHtml && theme === letztesThema) return;
      letztesHtml = html; letztesThema = theme;
      phaseS = (Date.now() - t0) / 1000;
      root.style.setProperty('--efv-phase', (-phaseS).toFixed(2) + 's');
      root.innerHTML = html;
      einpassen(root);
      if (sky) himmel(root.querySelector('#efvScene'), M, Lt, theme);
      // Statuszeile nach der Himmelsrechnung nachziehen (Tageszeit)
      const pills = root.querySelectorAll('.statusbar .pill');
      const last = pills[pills.length - 1]; if (last && M.tag) last.innerHTML = last.innerHTML.replace(/ · [^<]*$/, ' · ' + M.tag.phase);
    }
    function aufnehmen(daten) {
      if (!daten || typeof daten !== 'object' || daten.error) return;
      live = daten;
      zeichnen();
    }
    global.addEventListener('e3dc:live-data', (ev) => aufnehmen(ev && ev.detail));
    if (global.E3DC_LAST_LIVE_DATA) aufnehmen(global.E3DC_LAST_LIVE_DATA); else zeichnen();
    if (global.ResizeObserver) {
      new global.ResizeObserver(() => {
        const b = root.getBoundingClientRect().width;
        if ((b < 640) !== (letzteBreite < 640)) { letztesHtml = ''; zeichnen(); }
      }).observe(root);
    }
    // Thema der Oberfläche umgeschaltet: neu zeichnen
    const neuZeichnen = () => { letztesHtml = ''; zeichnen(); };
    const vbWechsel = () => { root.classList.toggle('vollbild', vbAktiv()); neuZeichnen(); };
    doc.addEventListener('fullscreenchange', vbWechsel);
    doc.addEventListener('webkitfullscreenchange', vbWechsel);
    new global.MutationObserver(neuZeichnen).observe(doc.documentElement, { attributes: true, attributeFilter: ['data-bs-theme', 'data-theme'] });
    if (doc.body) new global.MutationObserver(neuZeichnen).observe(doc.body, { attributes: true, attributeFilter: ['data-bs-theme', 'data-theme'] });
    doc.addEventListener('visibilitychange', () => root.classList.toggle('paused', doc.hidden));
    // Sonne und Mond wandern auch ohne neue Messwerte weiter
    global.setInterval(neuZeichnen, 60000);
  }

  const EFV = { modell, szene, karte, DESKTOP, MOBIL, FARBE, SCHWELLE_W, fmtW, wpArt, starten };
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = EFV;
  } else {
    global.EFV = EFV;
    const los = () => starten(global.document);
    if (global.document.readyState === 'loading') global.document.addEventListener('DOMContentLoaded', los, { once: true });
    else los();
  }
})(typeof window !== 'undefined' ? window : globalThis);
