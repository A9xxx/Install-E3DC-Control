/**
 * Globals and Shared Functions (Desktop & Mobile)
 */
let flowAnimationCache = {};
let priceTendencyHtml = '';
let statsViewActive = false;
let currentStatsDate = 'today';
const FLOW_COLOR_DEFAULTS = {
    pv: '#ffc107',
    external_pv: '#22c55e',
    grid: '#6c757d',
    grid_import: '#ef4444',
    grid_export: '#2ecc71',
    home: '#0dcaf0',
    battery: '#198754',
    battery_charge: '#2ecc71',
    wallbox: '#2ecc71',
    wallbox2: '#34d399',
    heatpump: '#f97316',
    heater: '#fd7e14',
    climate: '#38bdf8',
    generation: '#22c55e',
    consumption: '#0dcaf0',
    center: '#0d6efd'
};
const FLOW_LABEL_DEFAULTS = {
    pv: 'E3DC-PV', external_pv: 'Zusatz-WR', grid: 'Netz', battery: 'Speicher',
    home: 'Haus', wallbox: 'Wallbox 1', wallbox2: 'Wallbox 2', heatpump: 'Wärmepumpe',
    heater: 'Heizstab', climate: 'Klima', generation: 'Erzeugung', consumption: 'Verbrauch',
    center: 'E3DC-Control'
};
let flowEditorState = null;

// Uhr der Anlage im Browser: Jede Livedaten-Antwort mit Wallbox bringt die Serverzeit beim Senden mit; daraus folgt
// die Abweichung der Geräteuhr (E3DC_SERVER_CLOCK_OFFSET_S). Die Fristfunktionen rechnen mit Gerätezeit plus
// Abweichung; eine falsch gehende Uhr am Anzeigegerät verkürzt oder verlängert so keine Messfrist.
function e3dcNoteServerClock(payload, localNowS = Date.now() / 1000) {
    const server = Number(payload?.server_now_ts);
    if (Number.isFinite(server) && server > 0) globalThis.E3DC_SERVER_CLOCK_OFFSET_S = server - localNowS;
}

// Nur die bereits serverseitig gebundene Projektion entwerten, nie eine Probe ergänzen.
function expireWallboxMeasurement(record, now = Date.now() / 1000 + (Number(globalThis.E3DC_SERVER_CLOCK_OFFSET_S) || 0)) {
    if (!record || record.schema_version !== 'wallbox_measurement_v1' || record.sample_valid !== true) return record;
    if (Number.isFinite(now) && Number.isFinite(record.sample_ts) && record.sample_ts > 0
        && Number.isFinite(record.valid_until_ts) && now - record.sample_ts >= -2
        && now - record.sample_ts <= 10 && now <= record.valid_until_ts) return record;
    const reason = 'measurement_expired_or_invalid_time';
    const values = {}, known = {}, field_reasons = {};
    for (const key of Object.keys(record.values || {})) {
        values[key] = null;
        known[key] = false;
        field_reasons[key] = reason;
    }
    return {...record, values, known, field_reasons, valid: false, sample_valid: false, freshness: 'unknown', reason};
}

// Eine bereits projizierte Probe darf im Browser nur entwertet werden.
function expireLiveWallboxMeasurements(data, now = Date.now() / 1000 + (Number(globalThis.E3DC_SERVER_CLOCK_OFFSET_S) || 0)) {
    if (!data || typeof data !== 'object') return data;
    let next = data;
    let lostExternal = false;
    for (const [slot, prefix] of [[1, 'wb'], [2, 'wb2']]) {
        if (!wallboxConfiguredFlag(data, slot) || data[prefix + '_measure_only'] === true) continue;
        const original = data[prefix + '_measurement'];
        const record = expireWallboxMeasurement(original, now);
        if (record === original && record && record.sample_valid === true
            && data[prefix + '_power_valid'] === record.valid) continue;
        if (record === original && record && record.sample_valid === false
            && data[prefix] === null) continue;
        if (next === data) next = {...data};
        const reason = record?.reason || 'measurement_missing';
        const values = record?.values || {};
        next[prefix + '_measurement'] = record || null;
        next[prefix] = record?.valid === true ? values.power_w : null;
        next[prefix + '_power_valid'] = record?.valid === true;
        next[prefix + '_power_reason'] = reason;
        for (const ph of [1, 2, 3]) {
            next[prefix + '_p' + ph] = values['phase_power_l' + ph + '_w'] ?? null;
            next[prefix + '_i' + ph] = values['phase_current_l' + ph + '_a'] ?? null;
        }
        for (const field of ['_phases', '_phases_actual', '_status_amp', '_kva', '_power_factor']) {
            next[prefix + field] = null;
        }
        next[prefix + '_phases_source'] = 'unknown';
        next[prefix + '_observation'] = {...data[prefix + '_observation'], valid: false, reason,
            hint: 'Wallboxmessung unbekannt', phases_source: 'unknown'};
        if (Number(next.active_wb_id) === slot) {
            next.active_wb_phases = null;
            next.active_wb_phases_source = 'unknown';
        }
        if (slot === 1) next.detected_phases = null;
        if (Array.isArray(next.wb_details)) next.wb_details = next.wb_details.map(detail => Number(detail.id) === slot
            ? {...detail, ...Object.fromEntries([1, 2, 3].flatMap(ph => ['phase_power_l' + ph + '_w', 'phase_current_l' + ph + '_a']).map(key => [key, values[key] ?? null])),
                power_w: next[prefix], phases: null, phases_actual: null, phases_in_use: null,
                phase_actual_phases: null, phases_source: 'unknown', status_amp: null, kva: null, apparent_power_kva: null,
                apparent_power_va: null, power_factor: null, measurement: record || null,
                observation: next[prefix + '_observation']} : detail);
        if (record?.role !== 'native_separate') lostExternal = true;
        next.wallbox_managed_w = null;
        next.wallbox_managed_valid = false;
        next.wallbox_managed_reason = reason;
    }
    if (lostExternal) {
        next.wallbox_external_w = next.wallbox_installation_w = next.house_base_w = null;
        next.wallbox_external_valid = next.wallbox_installation_valid = next.house_base_valid = false;
        next.wallbox_external_reason = next.wallbox_installation_reason = next.house_base_reason = 'external_wallbox_measurement_missing';
        next.house_includes_unknown_wallbox = true;
        next.house_unknown_wallbox_reasons = [next.house_base_reason];
        next.house_display_w = Number.isFinite(next.home_raw) ? next.home_raw : null;
        next.home = next.house_display_w === null ? null : next.house_display_w - (next.home_non_wallbox_deduction_w || 0);
        next.home_sync_display_w = null;
    }
    return next;
}

// Lokale Entwertung zum Originalzeitpunkt der Probe; die Frist wird nie verlängert (Nachfrage im Dashboard siehe unten).
function wallboxMeasurementExpiryDelay(records, now = Date.now() / 1000 + (Number(globalThis.E3DC_SERVER_CLOCK_OFFSET_S) || 0)) {
    const deadlines = records.filter(record => record?.sample_valid === true && Number.isFinite(record.valid_until_ts))
        .map(record => record.valid_until_ts);
    return deadlines.length ? Math.max(1, Math.floor((Math.min(...deadlines) - now) * 1000) + 1) : null;
}

// Jede neue Antwort schließt das Nachfragefenster. Mit recheck (Dashboard) übergibt der Zeitgeber bei Fristablauf an
// refreshDashboardWallboxExpiry, das einmal nachfragt; ohne recheck (keine Abfragefunktion) entwertet er sofort.
function scheduleDashboardWallboxExpiry(data, render, recheck = null, recheckMs = 2000) {
    clearTimeout(window.E3DC_WALLBOX_EXPIRY_TIMER);
    window.E3DC_WALLBOX_RECHECK_SINCE = null;
    const delay = wallboxMeasurementExpiryDelay([data.wb_measurement, data.wb2_measurement]);
    if (delay === null) return;
    window.E3DC_WALLBOX_EXPIRY_TIMER = setTimeout(() => {
        if (window.E3DC_LAST_LIVE_DATA !== data) return;
        const next = expireLiveWallboxMeasurements(data);
        if (next === data) {
            scheduleDashboardWallboxExpiry(data, render, recheck, recheckMs);
        } else if (typeof recheck === 'function') {
            refreshDashboardWallboxExpiry(render, recheck, recheckMs);
        } else {
            // Verbindungsbadge beschreibt den Transport, nicht die Messfrist.
            const badge = document.getElementById('connection-status');
            const badgeState = badge ? [badge.className, badge.textContent] : null;
            render(next);
            if (badgeState) [badge.className, badge.textContent] = badgeState;
        }
    }, delay);
}

// Nachfragefenster: Ist die Messung abgelaufen, öffnet der erste Beobachter (Zeitgeber bei Fristablauf oder Beginn einer
// Abfrage, auch nach der Rückkehr in den Tab) das Fenster; ohne neue Antwort wird recheckMs nach Fensterbeginn entwertet,
// nicht nach dem Probenalter. Ein offenes Fenster wird nicht neu geöffnet, damit Abfragen die Warnung nicht verschleppen.
function refreshDashboardWallboxExpiry(render, recheck = null, recheckMs = 2000) {
    const data = window.E3DC_LAST_LIVE_DATA;
    const next = expireLiveWallboxMeasurements(data);
    if (!next || next === data) return;
    clearTimeout(window.E3DC_WALLBOX_EXPIRY_TIMER);
    // Im versteckten Tab ruht die Nachfrage (gedrosselte Zeitgeber); nach der Rückkehr ist die erste Abfrage die Nachfrage.
    if (document.hidden) {
        window.E3DC_WALLBOX_RECHECK_SINCE = null;
        return;
    }
    const now = Date.now();
    const opened = !Number.isFinite(window.E3DC_WALLBOX_RECHECK_SINCE);
    if (opened) window.E3DC_WALLBOX_RECHECK_SINCE = now;
    const wait = window.E3DC_WALLBOX_RECHECK_SINCE + recheckMs - now;
    if (wait > 0) {
        // Zeitgeber vor der Nachfrage setzen: Eine Antwort plant über scheduleDashboardWallboxExpiry neu.
        window.E3DC_WALLBOX_EXPIRY_TIMER = setTimeout(() => refreshDashboardWallboxExpiry(render, null, recheckMs), wait);
        if (opened && typeof recheck === 'function') {
            try { Promise.resolve(recheck()).catch(() => {}); } catch (error) { /* zählt wie keine Antwort */ }
        }
        return;
    }
    const badge = document.getElementById('connection-status');
    const badgeState = badge ? [badge.className, badge.textContent] : null;
    render(next);
    if (badgeState) [badge.className, badge.textContent] = badgeState;
}

function wallboxDisplayTotal(data) {
    const slots = [[1, 'wb'], [2, 'wb2']].filter(([slot]) => wallboxConfiguredFlag(data, slot));
    if (!slots.length) return 0;
    if (slots.some(([, prefix]) => wallboxObservationUnknown(data, prefix))) return NaN;
    const managed = slots.filter(([, prefix]) => data[prefix + '_measure_only'] !== true);
    if (managed.length && !Number.isFinite(data.wallbox_managed_w)) return NaN;
    return (managed.length ? data.wallbox_managed_w : 0)
        + slots.filter(([, prefix]) => data[prefix + '_measure_only'] === true)
            .reduce((sum, [, prefix]) => sum + data[prefix], 0);
}

function wallboxFlowPower(data, prefix, power) {
    if (wallboxObservationUnknown(data, prefix)
        || (data.house_includes_unknown_wallbox === true && data['is_external_' + prefix] === true)) return NaN;
    // Derselbe physische Punkt kann nicht zweimal in die Flussbilanz eingehen.
    if (prefix === 'wb2' && data.wb_measurement?.identity
        && data.wb_measurement.identity === data.wb2_measurement?.identity
        && data.wb_measurement.valid && data.wb2_measurement.valid) return 0;
    return power;
}

function wallboxHouseLabel(data, fallback) {
    return data.house_includes_unknown_wallbox === true ? 'Haus inkl. Wallbox (unbekannt)' : fallback;
}

// Gemeinsame Regel „Haus inkl. …“ für das Dashboard und das Anlagenbild der Energiefluss-Vorschau:
// Ein angezeigter Verbraucher ohne gültige Einzelmessung steckt im Hauswert und wird genannt.
// shown.wp / shown.heater: Wärmepumpe bzw. Heizstab werden in der Ansicht gezeigt.
function energyFlowHouseIncludes(data, shown) {
    const d = data && typeof data === 'object' ? data : {};
    const s = shown && typeof shown === 'object' ? shown : {};
    const keys = [];
    if (d.house_includes_unknown_wallbox === true) keys.push('wallbox');
    const wpUnknown = s.wp === true && (d.wp_power_valid === false || d.wp === null || d.wp === undefined);
    // E3DC-Leistungsmesser (Typ 6): Lage der WP nach der Aufteilung, unabhängig von der Gültigkeit der Messung
    const wpInHome = String(d.wp_type ?? '') !== '6' || (d.wp_split_includes_wp ?? d.wp_home_includes_wp) === true;
    if (d.home_includes_wp === true || (wpUnknown && wpInHome)) keys.push('wp');
    if (d.home_includes_climate === true) keys.push('climate');
    const hs = typeof d.hs_power === 'number' ? d.hs_power
        : (typeof d.hs_power === 'string' && d.hs_power.trim() !== '' ? Number(d.hs_power) : NaN);
    if (s.heater === true && !(Number.isFinite(hs) && hs >= 0)) keys.push('heater');
    return keys;
}

function energyFlowHouseLabel(keys, fallback) {
    const NAMES = { wallbox: 'Wallbox (unbekannt)', wp: 'WP', climate: 'Klima', heater: 'Heizstab' };
    const names = (Array.isArray(keys) ? keys : []).map(key => NAMES[key] || key);
    if (!names.length) return fallback;
    return 'Haus inkl. ' + (names.length === 1 ? names[0] : names.slice(0, -1).join(', ') + ' und ' + names[names.length - 1]);
}

function wallboxConfiguredFlag(data, wallboxNo = 1) {
    if (!data || typeof data !== 'object') return false;
    const secondWallbox = Number(wallboxNo) === 2;
    const flagKey = secondWallbox ? 'wb2_configured' : 'wb_configured';

    // Sobald das Backend die Konfiguration ausdrücklich projiziert, ist
    // dieses Flag verbindlich. Alte Leistungs-, Lock- oder Fahrzeugwerte
    // dürfen eine explizit deaktivierte Wallbox nicht wieder einblenden.
    if (Object.prototype.hasOwnProperty.call(data, flagKey)) {
        const value = data[flagKey];
        if (value === true || value === 1) return true;
        if (value === false || value === 0 || value === null || value === undefined) return false;
        return ['1', 'true', 'yes', 'on'].includes(String(value).trim().toLowerCase());
    }

    // Kompatibilität für ältere Live-Endpunkte ohne Konfigurationsflag:
    // Nur echte Konfigurationsmetadaten oder physische Aktivität gelten als
    // Nachweis. Das regulär vorhandene WB2-Leistungsfeld mit 0 W genügt nicht.
    const prefix = secondWallbox ? 'wb2' : 'wb';
    const nativeType = String(data[`${prefix}_native_type`] || '').trim().toLowerCase();
    const configuredRole = String(data[`${prefix}_configured_role`] || '').trim().toLowerCase();
    const typeConfigured = nativeType !== '' && !['none', 'off', 'disabled', '0', 'false'].includes(nativeType);
    const roleConfigured = configuredRole !== '' && !['none', 'off', 'disabled'].includes(configuredRole);
    const power = Math.abs(Number(data[prefix]) || 0);
    const connected = data[`${prefix}_locked`] === true
        || data[`${prefix}_locked`] === 1
        || data[`${prefix}_locked`] === '1'
        || (!secondWallbox && (
            data.wb_plug === true
            || data.wb_plug === 1
            || data.wb_plug === '1'
        ));
    return typeConfigured || roleConfigured || connected || power > 50;
}

function normalizeFlowColor(value, fallback = '#6c757d') {
    const raw = String(value || '').trim().toLowerCase();
    if (/^#[0-9a-f]{6}$/.test(raw)) return raw;
    const short = raw.match(/^#([0-9a-f])([0-9a-f])([0-9a-f])$/);
    if (short) return '#' + short[1] + short[1] + short[2] + short[2] + short[3] + short[3];
    return fallback;
}

function getEnergyFlowColors() {
    const stored = window.UI_ENERGY_FLOW && window.UI_ENERGY_FLOW.colors ? window.UI_ENERGY_FLOW.colors : {};
    return {...FLOW_COLOR_DEFAULTS, ...stored};
}

function normalizeFlowLabel(value) {
    return String(value ?? '').replace(/[\u0000-\u001f\u007f<>]/g, '').trim().slice(0, 32);
}

function getEnergyFlowLabels() {
    const stored = window.UI_ENERGY_FLOW && window.UI_ENERGY_FLOW.labels ? window.UI_ENERGY_FLOW.labels : {};
    return {...stored};
}

// Bei einer Farm heißt der Summenkreis von Haus aus „Farm“, ein Gerätekreis wie in der Einstellung.
function flowDefaultLabel(key) {
    return (window.E3DC_FARM_FLOW_LABELS || {})[key] || FLOW_LABEL_DEFAULTS[key];
}

function getFlowLabel(key) {
    return normalizeFlowLabel(getEnergyFlowLabels()[key]) || flowDefaultLabel(key) || key;
}

function applyEnergyFlowLabels(container = document.getElementById('flow-view')) {
    if (!container) return;
    container.querySelectorAll('[data-flow-label-key]').forEach(label => {
        label.textContent = getFlowLabel(label.dataset.flowLabelKey);
    });
    container.querySelectorAll('[data-flow-node]').forEach(node => {
        const key = node.dataset.flowNode;
        const handle = node.querySelector('.flow-drag-handle');
        if (key && handle) handle.setAttribute('aria-label', `${getFlowLabel(key)} verschieben`);
    });
}

function getFlowColor(key, fallback = null) {
    const colors = getEnergyFlowColors();
    return normalizeFlowColor(colors[key], fallback || FLOW_COLOR_DEFAULTS[key] || '#6c757d');
}

function flowColorAlpha(key, alpha, fallback = null) {
    const hex = getFlowColor(key, fallback);
    const r = parseInt(hex.slice(1, 3), 16);
    const g = parseInt(hex.slice(3, 5), 16);
    const b = parseInt(hex.slice(5, 7), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function applyFlowNodeColor(node, color) {
    if (!node) return;
    const hex = normalizeFlowColor(color);
    const glow = node.closest('[data-flow-layout="mobile"]') ? 15 : 20;
    node.style.setProperty('--flow-node-color', hex);
    node.style.borderColor = hex;
    node.style.color = hex;
    node.style.boxShadow = `0 0 ${glow}px ${flowColorAlphaRaw(hex, 0.38)}`;
}

function flowColorAlphaRaw(hex, alpha) {
    const clean = normalizeFlowColor(hex);
    const r = parseInt(clean.slice(1, 3), 16);
    const g = parseInt(clean.slice(3, 5), 16);
    const b = parseInt(clean.slice(5, 7), 16);
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function applyFlowSelectorColor(selector, color) {
    document.querySelectorAll(selector).forEach(node => applyFlowNodeColor(node, color));
}

function getGridFlowStatus(gridVal) {
    if (gridVal < -15) {
        return {
            key: 'grid_export',
            hex: getFlowColor('grid_export', '#2ecc71')
        };
    }
    if (gridVal > 15) {
        return {
            key: 'grid_import',
            hex: getFlowColor('grid_import', '#ef4444')
        };
    }
    return {
        key: 'grid',
        hex: getFlowColor('grid', '#6c757d')
    };
}

function flowNodePosition(node) {
    if (!node) return {x: 50, y: 50};
    const x = parseFloat(node.style.left || node.dataset.flowX || node.dataset.defaultX || '50');
    const y = parseFloat(node.style.top || node.dataset.flowY || node.dataset.defaultY || '50');
    return {
        x: Number.isFinite(x) ? x : 50,
        y: Number.isFinite(y) ? y : 50
    };
}

function flowCanvas(container) {
    if (!container) return null;
    return container.querySelector('[data-flow-canvas]') || container;
}

function flowNodeRenderedCenter(container, node) {
    if (!container || !node) return flowNodePosition(node);
    const canvas = flowCanvas(container);
    const containerRect = canvas.getBoundingClientRect();
    const nodeRect = node.getBoundingClientRect();
    if (!containerRect.width || !containerRect.height || !nodeRect.width || !nodeRect.height) {
        return flowNodePosition(node);
    }
    return {
        x: ((nodeRect.left + nodeRect.width / 2 - containerRect.left) / containerRect.width) * 100,
        y: ((nodeRect.top + nodeRect.height / 2 - containerRect.top) / containerRect.height) * 100
    };
}

function flowNodeByKey(container, key) {
    return container ? container.querySelector(`[data-flow-node="${key}"]`) : null;
}

function updateEnergyFlowLines(container = document.getElementById('flow-view')) {
    if (!container) return;
    container.querySelectorAll('[data-flow-line][data-flow-from][data-flow-to]').forEach(line => {
        const fromNode = flowNodeByKey(container, line.dataset.flowFrom);
        const toNode = flowNodeByKey(container, line.dataset.flowTo);
        const from = flowNodeRenderedCenter(container, fromNode);
        const to = flowNodeRenderedCenter(container, toNode);
        line.setAttribute('x1', `${from.x}%`);
        line.setAttribute('y1', `${from.y}%`);
        line.setAttribute('x2', `${to.x}%`);
        line.setAttribute('y2', `${to.y}%`);
    });
}

function setEnergyFlowGenerationAggregateVisible(container, visible) {
    if (!container) return false;
    const generation = container.querySelector('[data-flow-node="generation"]');
    const active = (visible === true || !!(container.dataset && container.dataset.flowFarm)) && !!generation;
    if (generation) generation.hidden = !active;
    container.classList.toggle('flow-has-generation-aggregate', active);
    container.querySelectorAll('[data-flow-generation-aggregate="1"]').forEach(line => {
        line.style.display = active ? '' : 'none';
    });
    container.querySelectorAll('#flow-line-pv, #flow-dot-pv, #flow-line-external-pv, #flow-dot-external-pv').forEach(line => {
        line.dataset.flowTo = active ? 'generation' : 'center';
    });
    ['pv', 'external_pv', 'generation'].forEach(key => {
        const node = container.querySelector(`[data-flow-node="${key}"]`);
        if (!node || node.dataset.flowPositionCustom === '1') return;
        const x = Number(active ? node.dataset.flowAggregateX : node.dataset.flowDirectX);
        const y = Number(active ? node.dataset.flowAggregateY : node.dataset.flowDirectY);
        if (!Number.isFinite(x) || !Number.isFinite(y)) return;
        node.style.left = `${x}%`;
        node.style.top = `${y}%`;
        node.dataset.flowX = String(x);
        node.dataset.flowY = String(y);
    });
    updateEnergyFlowLines(container);
    return active;
}

function applyEnergyFlowBaseColors(container = document.getElementById('flow-view')) {
    if (!container) return;
    container.querySelectorAll('[data-flow-color-key]').forEach(el => {
        const color = getFlowColor(el.dataset.flowColorKey);
        if (el.classList && el.classList.contains('flow-node')) applyFlowNodeColor(el, color);
        if (el.classList && (el.classList.contains('flow-line') || el.classList.contains('flow-dots'))) {
            el.setAttribute('stroke', color);
        }
    });
    const centerImg = container.querySelector('[data-flow-node="center"] img');
    if (centerImg) centerImg.style.boxShadow = `0 0 30px ${getFlowColor('center')}`;
}

function snapshotEnergyFlow(container) {
    const nodes = {};
    container.querySelectorAll('[data-flow-node]').forEach(node => {
        const key = node.dataset.flowNode;
        nodes[key] = {
            ...flowNodePosition(node),
            custom: node.dataset.flowPositionCustom === '1'
        };
    });
    const ui = window.UI_ENERGY_FLOW || {};
    return {
        nodes,
        colors: {...getEnergyFlowColors()},
        labels: {...getEnergyFlowLabels()},
        revisions: {...(ui.revisions || {})},
        revision: String(ui.revision || '')
    };
}

function setFlowNodePosition(container, key, x, y, options = {}) {
    const node = flowNodeByKey(container, key);
    if (!node) return;
    const canvas = flowCanvas(container);
    const containerRect = canvas.getBoundingClientRect();
    const nodeRect = node.getBoundingClientRect();
    const radiusXPct = containerRect.width > 0 && nodeRect.width > 0
        ? ((nodeRect.width / 2 + 2) / containerRect.width) * 100
        : 4;
    const radiusYPct = containerRect.height > 0 && nodeRect.height > 0
        ? ((nodeRect.height / 2 + 2) / containerRect.height) * 100
        : 4;
    const minX = Math.max(1, radiusXPct);
    const minY = Math.max(1, radiusYPct);
    const px = Math.max(minX, Math.min(100 - minX, x));
    const py = Math.max(minY, Math.min(100 - minY, y));
    node.style.left = `${px}%`;
    node.style.top = `${py}%`;
    node.dataset.flowX = String(Math.round(px * 100) / 100);
    node.dataset.flowY = String(Math.round(py * 100) / 100);
    if (options.custom === true) node.dataset.flowPositionCustom = '1';
    if (key === 'battery') {
        const back = container.querySelector('[data-flow-back="battery"]');
        if (back) {
            back.style.left = `${px}%`;
            back.style.top = `${py}%`;
            back.dataset.flowX = node.dataset.flowX;
            back.dataset.flowY = node.dataset.flowY;
        }
    }
    updateEnergyFlowLines(container);
}

function clearEnergyFlowDrag(event = null, options = {}) {
    if (!flowEditorState) return false;
    const active = flowEditorState.dragging || flowEditorState.pendingDrag;
    if (!active) return false;
    const force = options.force === true;
    const eventPointerId = event && event.pointerId !== undefined ? event.pointerId : undefined;
    if (!force && eventPointerId !== undefined && eventPointerId !== active.pointerId) return false;
    const handle = active.handle || null;
    const node = active.node || null;
    if (handle && active.pointerId !== undefined) {
        try {
            if (typeof handle.hasPointerCapture !== 'function' || handle.hasPointerCapture(active.pointerId)) {
                handle.releasePointerCapture(active.pointerId);
            }
        } catch (e) {}
    }
    if (node) node.classList.remove('flow-dragging');
    flowEditorState.dragging = null;
    flowEditorState.pendingDrag = null;
    return true;
}

function collectEnergyFlowNodes(container) {
    const nodes = {};
    container.querySelectorAll('[data-flow-node]').forEach(node => {
        const key = node.dataset.flowNode;
        const pos = flowNodePosition(node);
        nodes[key] = {x: Math.round(pos.x * 100) / 100, y: Math.round(pos.y * 100) / 100};
    });
    return nodes;
}

function setFlowEditorSelected(container, key) {
    if (!container || !flowEditorState) return;
    // Die Gerätekreise einer Farm tragen gemeinsam die Farbe „Sonne“; der PV-Kreis selbst ist dort ausgeblendet.
    if (key === 'pv' && container.dataset.flowFarm) key = 'farm_1';
    const colorKey = /^farm_\d+$/.test(key) ? 'pv' : key;
    flowEditorState.selected = key;
    container.querySelectorAll('.flow-node.flow-selected').forEach(n => n.classList.remove('flow-selected'));
    const node = flowNodeByKey(container, key);
    if (node) node.classList.add('flow-selected');
    const select = container.querySelector('[data-flow-color-select]');
    const input = container.querySelector('[data-flow-color-input]');
    const labelInput = container.querySelector('[data-flow-label-input]');
    const fixedLabel = key === 'center';
    if (select && [...select.options].some(opt => opt.value === colorKey)) select.value = colorKey;
    if (input) input.value = getFlowColor(colorKey);
    if (labelInput) {
        labelInput.disabled = fixedLabel;
        labelInput.value = fixedLabel ? '' : normalizeFlowLabel(getEnergyFlowLabels()[key] || '');
        labelInput.placeholder = fixedLabel ? 'Feste Beschriftung' : (flowDefaultLabel(key) || 'Anzeigename');
    }
}

function restoreEnergyFlowSnapshot(container, snapshot) {
    if (!container || !snapshot) return;
    Object.entries(snapshot.nodes || {}).forEach(([key, pos]) => {
        setFlowNodePosition(container, key, pos.x, pos.y);
        const node = flowNodeByKey(container, key);
        if (node) node.dataset.flowPositionCustom = pos.custom === true ? '1' : '0';
    });
    window.UI_ENERGY_FLOW = window.UI_ENERGY_FLOW || {};
    window.UI_ENERGY_FLOW.colors = {...FLOW_COLOR_DEFAULTS, ...(snapshot.colors || {})};
    window.UI_ENERGY_FLOW.labels = {...(snapshot.labels || {})};
    window.UI_ENERGY_FLOW.revisions = {...(snapshot.revisions || {})};
    window.UI_ENERGY_FLOW.revision = String(snapshot.revision || '');
    applyEnergyFlowBaseColors(container);
    applyEnergyFlowLabels(container);
    updateEnergyFlowLines(container);
}

function autoDistributeEnergyFlow(container) {
    if (container.dataset.flowFarm) {
        // Die Standardplätze einer Farm hängen von der Gerätezahl ab und kommen fertig vom Server.
        container.querySelectorAll('[data-flow-node]').forEach(node => {
            setFlowNodePosition(container, node.dataset.flowNode, Number(node.dataset.flowDefaultX), Number(node.dataset.flowDefaultY), {custom: true});
        });
        return;
    }
    setFlowNodePosition(container, 'center', 50, 50);
    const nodes = [...container.querySelectorAll('[data-flow-node]')]
        .filter(node => !(node.hidden && node.dataset.flowOptional === '1'))
        .map(node => node.dataset.flowNode)
        .filter(key => key && key !== 'center');
    if (nodes.length === 0) return;
    const layout = container.dataset.flowLayout || 'desktop';
    const rx = layout === 'mobile' ? 34 : 33;
    const ry = layout === 'mobile' ? 34 : 32;
    const preferred = ['generation', 'pv', 'external_pv', 'battery', 'consumption', 'home', 'heatpump', 'wallbox2', 'wallbox', 'heater', 'climate', 'grid'];
    const ordered = preferred.filter(key => nodes.includes(key)).concat(nodes.filter(key => !preferred.includes(key)));
    const hasGenerationAggregate = nodes.includes('generation');
    const hasConsumptionAggregate = nodes.includes('consumption');
    if (hasGenerationAggregate || hasConsumptionAggregate) {
        const mobile = layout === 'mobile';
        if (nodes.includes('battery')) setFlowNodePosition(container, 'battery', 50, mobile ? 14 : 16);
        if (nodes.includes('grid')) setFlowNodePosition(container, 'grid', 50, mobile ? 86 : 84);
        if (hasGenerationAggregate) {
            setFlowNodePosition(container, 'generation', mobile ? 30 : 35, 50);
            if (nodes.includes('pv')) setFlowNodePosition(container, 'pv', mobile ? 10 : 15, 32);
            if (nodes.includes('external_pv')) setFlowNodePosition(container, 'external_pv', mobile ? 10 : 15, 68);
        }
        if (hasConsumptionAggregate) {
            setFlowNodePosition(container, 'consumption', mobile ? 70 : 65, 50);
            const consumers = ['home', 'heatpump', 'wallbox', 'wallbox2', 'heater', 'climate'].filter(key => nodes.includes(key));
            consumers.forEach((key, idx) => {
                const start = mobile ? 10 : 12;
                const range = mobile ? 80 : 76;
                const y = consumers.length === 1 ? 50 : start + idx * (range / Math.max(1, consumers.length - 1));
                setFlowNodePosition(container, key, mobile ? 90 : 85, y);
            });
        }
        updateEnergyFlowLines(container);
        container.querySelectorAll('[data-flow-node]').forEach(node => {
            if (!node.hidden) node.dataset.flowPositionCustom = '1';
        });
        return;
    }
    ordered.forEach((key, idx) => {
        const angle = (-90 + idx * (360 / ordered.length)) * Math.PI / 180;
        setFlowNodePosition(container, key, 50 + Math.cos(angle) * rx, 50 + Math.sin(angle) * ry, {custom: true});
    });
}

function energyFlowColorPatch(current, original) {
    const patch = {};
    Object.keys(FLOW_COLOR_DEFAULTS).forEach(key => {
        const fallback = FLOW_COLOR_DEFAULTS[key];
        const next = normalizeFlowColor(current && current[key], fallback);
        const before = normalizeFlowColor(original && original[key], fallback);
        if (next !== before) patch[key] = next;
    });
    return patch;
}

function energyFlowLabelPatch(current, original) {
    const patch = {};
    [...new Set([...Object.keys(FLOW_LABEL_DEFAULTS), ...Object.keys(window.E3DC_FARM_FLOW_LABELS || {})])].forEach(key => {
        if (key === 'center') return;
        const next = normalizeFlowLabel(current && current[key]);
        const before = normalizeFlowLabel(original && original[key]);
        if (next !== before) patch[key] = next;
    });
    return patch;
}

function energyFlowSaveResultMatches(result, payload) {
    const state = result && result.ui_energy_flow;
    const savedNodes = state && state[payload.layout] && state[payload.layout].nodes;
    if (!savedNodes || !state.revisions || !String(state.revision || '')) return false;
    const nodeMatch = Object.entries(payload.nodes || {}).every(([key, expected]) => {
        const actual = savedNodes[key];
        return actual
            && Math.abs(Number(actual.x) - Number(expected.x)) <= 0.011
            && Math.abs(Number(actual.y) - Number(expected.y)) <= 0.011;
    });
    if (!nodeMatch) return false;
    const colors = state.colors || {};
    const colorsMatch = Object.entries(payload.colors_patch || {}).every(([key, expected]) => (
        normalizeFlowColor(colors[key], FLOW_COLOR_DEFAULTS[key]) === normalizeFlowColor(expected, FLOW_COLOR_DEFAULTS[key])
    ));
    if (!colorsMatch) return false;
    const labels = state.labels || {};
    return Object.entries(payload.labels_patch || {}).every(([key, expected]) => (
        normalizeFlowLabel(labels[key]) === normalizeFlowLabel(expected)
    ));
}

function setEnergyFlowSaveStatus(container, text, state = '') {
    const status = container && container.querySelector('[data-flow-save-status]');
    if (!status) return;
    status.textContent = text || '';
    status.classList.toggle('is-success', state === 'success');
    status.classList.toggle('is-error', state === 'error');
}

function setEnergyFlowEditorBusy(container, busy) {
    if (!container) return;
    const controls = container.querySelectorAll(
        '[data-flow-edit], [data-flow-save], [data-flow-cancel], [data-flow-auto], ' +
        '[data-flow-color-select], [data-flow-color-input], [data-flow-label-input], .flow-drag-handle'
    );
    if (busy) {
        clearEnergyFlowDrag(null, {force: true});
        container.dataset.flowSaving = '1';
        container.classList.add('flow-saving');
        controls.forEach(control => {
            control.dataset.flowBusyWasDisabled = control.disabled ? '1' : '0';
            control.disabled = true;
        });
        return;
    }
    controls.forEach(control => {
        control.disabled = control.dataset.flowBusyWasDisabled === '1';
        delete control.dataset.flowBusyWasDisabled;
    });
    delete container.dataset.flowSaving;
    container.classList.remove('flow-saving');
}

function applyEnergyFlowSavedState(container, state, layout) {
    if (!container || !state) return;
    window.UI_ENERGY_FLOW = state;
    const savedNodes = state[layout] && state[layout].nodes;
    Object.entries(savedNodes || {}).forEach(([key, position]) => {
        setFlowNodePosition(container, key, Number(position.x), Number(position.y));
        const node = flowNodeByKey(container, key);
        if (node) node.dataset.flowPositionCustom = '1';
    });
    applyEnergyFlowBaseColors(container);
    applyEnergyFlowLabels(container);
    updateEnergyFlowLines(container);
}

async function saveEnergyFlowLayout(container, original = null) {
    const baseline = original || snapshotEnergyFlow(container);
    const payload = {
        schema_version: 'energy_flow_layout_patch_v2',
        action: 'save_energy_flow_layout',
        layout: container.dataset.flowLayout || 'desktop',
        nodes: collectEnergyFlowNodes(container),
        colors_patch: energyFlowColorPatch(getEnergyFlowColors(), baseline.colors || {}),
        labels_patch: energyFlowLabelPatch(getEnergyFlowLabels(), baseline.labels || {}),
        base_revisions: {...(baseline.revisions || {})}
    };
    const response = await fetch(window.location.pathname, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRF-Token': String(window.E3DC_CSRF_TOKEN || '')
        },
        body: JSON.stringify(payload)
    });
    const responseText = await response.text();
    let result = null;
    try { result = JSON.parse(responseText); } catch (e) {}
    if (!response.ok || !result || !result.success) {
        const error = new Error((result && result.error) || 'Layout konnte nicht gespeichert werden.');
        error.status = response.status;
        throw error;
    }
    if (!energyFlowSaveResultMatches(result, payload)) throw new Error('Gespeichertes Layout konnte nicht bestätigt werden.');
    applyEnergyFlowSavedState(container, result.ui_energy_flow, payload.layout);
    return result;
}

function initEnergyFlowLayoutEditor() {
    document.querySelectorAll('.flow-container[data-flow-layout]').forEach(container => {
        if (container.dataset.flowEditorReady === '1') return;
        container.dataset.flowEditorReady = '1';
        initFarmFlow(container);
        applyEnergyFlowBaseColors(container);
        applyEnergyFlowLabels(container);
        initEnergyFlowHoverPanel(container);
        requestAnimationFrame(() => updateEnergyFlowLines(container));

        const editBtn = container.querySelector('[data-flow-edit]');
        const saveBtn = container.querySelector('[data-flow-save]');
        const cancelBtn = container.querySelector('[data-flow-cancel]');
        const autoBtn = container.querySelector('[data-flow-auto]');
        const colorSelect = container.querySelector('[data-flow-color-select]');
        const colorInput = container.querySelector('[data-flow-color-input]');
        const labelInput = container.querySelector('[data-flow-label-input]');

        const beginEdit = () => {
            setEnergyFlowSaveStatus(container, '');
            flowEditorState = {container, original: snapshotEnergyFlow(container), selected: 'pv', dragging: null, pendingDrag: null};
            if (container.dataset.flowFarmOpen) toggleFarmDetails(container, '');
            container.classList.add('flow-editing');
            setFlowEditorSelected(container, 'pv');
        };
        const endEdit = () => {
            clearEnergyFlowDrag(null, {force: true});
            container.classList.remove('flow-editing');
            container.querySelectorAll('.flow-node.flow-selected').forEach(n => n.classList.remove('flow-selected'));
            flowEditorState = null;
        };

        if (editBtn) editBtn.addEventListener('click', (event) => {
            event.preventDefault();
            event.stopPropagation();
            if (container.dataset.flowSaving === '1') return;
            if (container.classList.contains('flow-editing')) endEdit();
            else beginEdit();
        });
        if (cancelBtn) cancelBtn.addEventListener('click', (event) => {
            event.preventDefault();
            event.stopPropagation();
            if (container.dataset.flowSaving === '1') return;
            restoreEnergyFlowSnapshot(container, flowEditorState && flowEditorState.original);
            endEdit();
        });
        if (autoBtn) autoBtn.addEventListener('click', (event) => {
            event.preventDefault();
            event.stopPropagation();
            if (container.dataset.flowSaving === '1') return;
            autoDistributeEnergyFlow(container);
        });
        if (saveBtn) saveBtn.addEventListener('click', async (event) => {
            event.preventDefault();
            event.stopPropagation();
            if (container.dataset.flowSaving === '1') return;
            const oldHtml = saveBtn.innerHTML;
            setEnergyFlowEditorBusy(container, true);
            saveBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
            setEnergyFlowSaveStatus(container, 'Speichern…');
            try {
                await saveEnergyFlowLayout(container, flowEditorState && flowEditorState.original);
                endEdit();
                setEnergyFlowSaveStatus(container, 'Gespeichert', 'success');
            } catch (err) {
                console.error('Energy-Flow Layout konnte nicht gespeichert werden', err);
                setEnergyFlowSaveStatus(container, 'Nicht gespeichert', 'error');
                alert(err && err.message ? err.message : 'Layout konnte nicht gespeichert werden.');
            } finally {
                saveBtn.innerHTML = oldHtml;
                setEnergyFlowEditorBusy(container, false);
            }
        });
        if (colorSelect) colorSelect.addEventListener('change', () => setFlowEditorSelected(container, colorSelect.value));
        if (colorInput) colorInput.addEventListener('input', () => {
            const key = colorSelect ? colorSelect.value : (flowEditorState && flowEditorState.selected) || 'pv';
            window.UI_ENERGY_FLOW = window.UI_ENERGY_FLOW || {};
            window.UI_ENERGY_FLOW.colors = {...getEnergyFlowColors(), [key]: normalizeFlowColor(colorInput.value)};
            applyEnergyFlowBaseColors(container);
            setFlowEditorSelected(container, key === 'pv' && container.dataset.flowFarm && flowEditorState ? flowEditorState.selected : key);
        });
        if (labelInput) labelInput.addEventListener('input', () => {
            const key = (flowEditorState && flowEditorState.selected) || 'pv';
            if (key === 'center') return;
            const alias = normalizeFlowLabel(labelInput.value);
            window.UI_ENERGY_FLOW = window.UI_ENERGY_FLOW || {};
            window.UI_ENERGY_FLOW.labels = {...getEnergyFlowLabels()};
            if (alias) window.UI_ENERGY_FLOW.labels[key] = alias;
            else delete window.UI_ENERGY_FLOW.labels[key];
            applyEnergyFlowLabels(container);
        });

        container.querySelectorAll('[data-flow-node]').forEach(node => {
            const key = node.dataset.flowNode;
            node.addEventListener('click', (event) => {
                if (!container.classList.contains('flow-editing') || container.dataset.flowSaving === '1') return;
                event.preventDefault();
                event.stopImmediatePropagation();
                event.stopPropagation();
                setFlowEditorSelected(container, key);
            });
            let handle = node.querySelector('.flow-drag-handle');
            if (!handle) {
                handle = document.createElement('button');
                handle.type = 'button';
                handle.className = 'flow-drag-handle';
                handle.setAttribute('aria-label', `${getFlowLabel(key)} verschieben`);
                handle.title = 'Knoten verschieben';
                handle.innerHTML = '<i class="fas fa-arrows-up-down-left-right" aria-hidden="true"></i>';
                node.appendChild(handle);
            }
            handle.addEventListener('click', (event) => {
                if (!container.classList.contains('flow-editing')) return;
                event.preventDefault();
                event.stopImmediatePropagation();
                event.stopPropagation();
            });
            const clearDrag = (event = null) => clearEnergyFlowDrag(event);
            handle.addEventListener('pointerdown', (event) => {
                if (!container.classList.contains('flow-editing') || !flowEditorState || container.dataset.flowSaving === '1') return;
                if (event.isPrimary === false || (event.pointerType === 'mouse' && event.button !== 0)) return;
                event.stopPropagation();
                clearEnergyFlowDrag(null, {force: true});
                setFlowEditorSelected(container, key);
                flowEditorState.pendingDrag = {
                    key,
                    pointerId: event.pointerId,
                    x: event.clientX,
                    y: event.clientY,
                    handle,
                    node
                };
                try { handle.setPointerCapture(event.pointerId); } catch (e) {}
            });
            handle.addEventListener('pointermove', (event) => {
                if (!flowEditorState) return;
                const pending = flowEditorState.pendingDrag;
                if (!flowEditorState.dragging && pending && pending.key === key && pending.pointerId === event.pointerId) {
                    if (Math.hypot(event.clientX - pending.x, event.clientY - pending.y) < 7) return;
                    flowEditorState.dragging = {key, pointerId: event.pointerId, handle, node};
                    flowEditorState.pendingDrag = null;
                    node.classList.add('flow-dragging');
                }
                if (!flowEditorState.dragging
                    || flowEditorState.dragging.key !== key
                    || flowEditorState.dragging.pointerId !== event.pointerId) return;
                event.preventDefault();
                event.stopPropagation();
                const rect = flowCanvas(container).getBoundingClientRect();
                const x = ((event.clientX - rect.left) / rect.width) * 100;
                const y = ((event.clientY - rect.top) / rect.height) * 100;
                setFlowNodePosition(container, key, x, y, {custom: true});
            });
            handle.addEventListener('pointerup', clearDrag);
            handle.addEventListener('pointercancel', clearDrag);
            handle.addEventListener('lostpointercapture', clearDrag);
        });
    });
}

window.addEventListener('resize', () => {
    document.querySelectorAll('.flow-container[data-flow-layout]').forEach(container => updateEnergyFlowLines(container));
});
window.addEventListener('orientationchange', () => {
    clearEnergyFlowDrag(null, {force: true});
});
window.addEventListener('blur', () => clearEnergyFlowDrag(null, {force: true}));
document.addEventListener('visibilitychange', () => {
    if (document.hidden) clearEnergyFlowDrag(null, {force: true});
});

/**
 * Helper function for dynamic battery colors and icons
 */
function getBatStatus(batVal, soc, notstromReserve) {
    if (!Number.isFinite(batVal) || !Number.isFinite(soc)) return {
        hex: '#6c757d', txt: 'text-muted', bg: 'bg-secondary', fill: 'transparent', icon: 'fa-battery-half'
    };
    const redThreshold = (notstromReserve || 0) + 10;
    const isLowSoc = soc <= redThreshold;

    let iconShape = 'fa-battery-full';
    if (soc <= redThreshold) iconShape = 'fa-battery-quarter';
    else if (soc < 50) iconShape = 'fa-battery-half';
    else if (soc < 80) iconShape = 'fa-battery-three-quarters';

    if (batVal > 0) return { hex: getFlowColor('battery_charge', '#2ecc71'), txt: 'text-success', bg: 'bg-success', fill: flowColorAlpha('battery_charge', 0.3, '#2ecc71'), icon: iconShape };
    if (batVal < 0) {
        if (isLowSoc) return { hex: '#dc3545', txt: 'text-danger', bg: 'bg-danger', fill: 'rgba(220, 53, 69, 0.2)', icon: iconShape };
        else return { hex: getFlowColor('battery', '#198754'), txt: 'text-warning', bg: 'bg-warning', fill: flowColorAlpha('battery', 0.2, '#198754'), icon: iconShape };
    }
    if (isLowSoc) return { hex: '#dc3545', txt: 'text-danger', bg: 'bg-danger', fill: 'rgba(220, 53, 69, 0.2)', icon: iconShape };
    else return { hex: getFlowColor('grid', '#6c757d'), txt: 'text-muted', bg: 'bg-secondary', fill: flowColorAlpha('grid', 0.2, '#6c757d'), icon: iconShape };
}

/**
 * E3DC SoC-Glättung (Physical Constraint Filter)
 * Verhindert unschöne Sprünge im Diagramm, wenn das E3DC-BMS den SoC während
 * der Be- oder Entladung plötzlich rekalibriert (oft bei LFP-Zellen).
 */
function applyPhysicalSocFilter(soc, bat) {
    if (!soc || !bat || soc.length !== bat.length || soc.length === 0) return soc;
    let filtered = new Array(soc.length);
    filtered[0] = soc[0];

    for (let i = 1; i < soc.length; i++) {
        let curr = soc[i];
        let prev = filtered[i - 1];
        let bw = bat[i] || 0;

        if (curr === null || curr === undefined || prev === null || prev === undefined) {
            filtered[i] = curr;
            continue;
        }

        // Bei extrem großen Sprüngen (>5%) sofort den neuen Wert akzeptieren (System-Neustart)
        if (Math.abs(curr - prev) > 5.0) {
            filtered[i] = curr;
            continue;
        }

        if (bw < -50) {
            // Entladen: SoC darf physikalisch nicht steigen. Zieht weich (+0.05%) nach.
            if (curr > prev) filtered[i] = Math.min(curr, prev + 0.05);
            else filtered[i] = curr;
        } else if (bw > 50) {
            // Laden: SoC darf physikalisch nicht fallen. Sinkt weich (-0.05%) ab.
            if (curr < prev) filtered[i] = Math.max(curr, prev - 0.05);
            else filtered[i] = curr;
        } else {
            // Ruhemodus (-50W bis +50W): Rausch-Sprünge sanft abfedern
            if (Math.abs(curr - prev) > 0.3) {
                if (curr > prev) filtered[i] = Math.min(curr, prev + 0.05);
                else filtered[i] = Math.max(curr, prev - 0.05);
            } else filtered[i] = prev;
        }
    }
    return filtered.map(v => v !== null && v !== undefined ? Number(v.toFixed(2)) : v);
}

function applyForecastSocSmoothing(soc, startIndex = 0) {
    if (!soc || soc.length < 5) return soc;

    const values = soc.map(v => (v === null || v === undefined || Number.isNaN(Number(v))) ? null : Number(v));
    const smoothed = [...values];
    const weights = [1, 2, 3, 2, 1];
    const start = Math.max(0, Math.min(values.length - 1, startIndex));

    for (let i = start; i < values.length; i++) {
        if (values[i] === null) {
            smoothed[i] = values[i];
            continue;
        }

        let total = 0;
        let weightSum = 0;
        for (let k = -2; k <= 2; k++) {
            const idx = i + k;
            if (idx < start || idx < 0 || idx >= values.length || values[idx] === null) continue;
            const w = weights[k + 2];
            total += values[idx] * w;
            weightSum += w;
        }
        smoothed[i] = weightSum > 0 ? Math.max(0, Math.min(100, total / weightSum)) : values[i];
    }

    if (values[start] !== null) smoothed[start] = values[start];
    if (values[values.length - 1] !== null) smoothed[values.length - 1] = values[values.length - 1];
    return smoothed.map(v => v !== null && v !== undefined ? Number(v.toFixed(2)) : v);
}

function vehicleSocBadgeAgeText(ageSeconds) {
    if (ageSeconds === null || ageSeconds === undefined) return '';
    const age = Number(ageSeconds);
    if (!Number.isFinite(age) || age < 0) return '';
    if (age < 3600) return `vor ${Math.floor(age / 60)} Min.`;
    if (age < 48 * 3600) return `vor ${Math.floor(age / 3600)} Std.`;
    return `vor ${Math.floor(age / 86400)} Tagen`;
}

function vehicleSocAgeText(ageSeconds) {
    const age = Number(ageSeconds);
    if (!Number.isFinite(age) || age < 0) return '';
    if (age < 90) return 'vor weniger als 1 Min.';
    if (age < 3600) return `vor ${Math.floor(age / 60)} Min.`;
    if (age < 48 * 3600) {
        const hours = Math.floor(age / 3600);
        const minutes = Math.floor((age % 3600) / 60);
        return `vor ${hours} Std.${minutes > 0 ? ` ${minutes} Min.` : ''}`;
    }
    return `vor ${Math.floor(age / 86400)} Tagen`;
}

function bluelinkRefreshDisplayInfo(data = {}, vehicle = null) {
    const refresh = data && data.bluelink_refresh && typeof data.bluelink_refresh === 'object'
        ? data.bluelink_refresh
        : null;
    if (!refresh || refresh.schema !== 'bluelink_refresh_status_v1') {
        return {available: false, warning: false, detail: '', shortText: ''};
    }
    const vehicleMeta = vehicle && vehicle.soc_meta && typeof vehicle.soc_meta === 'object'
        ? vehicle.soc_meta
        : null;
    const sourceAge = vehicleMeta && Object.prototype.hasOwnProperty.call(vehicleMeta, 'age_s')
        ? vehicleMeta.age_s
        : refresh.source_age_s;
    const sourceAgeText = vehicleSocAgeText(sourceAge);
    const lastError = refresh.last_error_active === true
        && refresh.last_error && typeof refresh.last_error === 'object'
        ? refresh.last_error
        : null;
    const errorLabels = {
        timeout: 'Zeitüberschreitung',
        rate_limited: 'Cloud-Limit erreicht',
        authentication_failed: 'Anmeldung abgewiesen',
        account_logged_out: 'Hersteller-Sitzung abgemeldet',
        otp_required: 'Einmalcode erforderlich',
        consent_required: 'Bestätigung erforderlich',
        pin_missing: 'PIN fehlt',
        vehicle_data_missing: 'Fahrzeugdaten fehlen',
        api_error: 'Cloud-Fehler'
    };
    if (lastError) {
        const modeLabel = lastError.mode === 'force' ? 'Fahrzeug-Aufwecken' : 'Cloud-Abruf';
        const errorLabel = errorLabels[lastError.code] || 'fehlgeschlagen';
        return {
            available: true,
            warning: true,
            detail: (lastError.code === 'account_logged_out' ? (refresh.message || lastError.message) : '') || `${modeLabel}: ${errorLabel}${sourceAgeText ? `; Fahrzeugstand ${sourceAgeText}` : ''}`,
            shortText: errorLabel
        };
    }
    if (refresh.status === 'failed' || refresh.status === 'paused' || refresh.last_error_active === true) {
        const errorLabel = errorLabels[refresh.error_code] || 'Cloud-Abruf fehlgeschlagen';
        return {
            available: true,
            warning: true,
            detail: (refresh.error_code === 'account_logged_out' ? refresh.message : '') || `${errorLabel}${sourceAgeText ? `; Fahrzeugstand ${sourceAgeText}` : ''}`,
            shortText: errorLabel
        };
    }
    if (refresh.status === 'success_source_unchanged') {
        return {
            available: true,
            warning: false,
            detail: `Cloud-Abruf erfolgreich, Fahrzeugstand unverändert${sourceAgeText ? ` (${sourceAgeText})` : ''}`,
            shortText: 'Fahrzeugstand unverändert'
        };
    }
    if (refresh.status === 'success_source_partial') {
        const missing = Number(refresh.response_missing_source_count || 0);
        const missingText = missing > 0
            ? `; bei ${missing} Fahrzeug${missing === 1 ? '' : 'en'} fehlt der Rohzeitpunkt`
            : '; mindestens ein Fahrzeugzeitpunkt fehlt';
        return {
            available: true,
            warning: true,
            detail: `Cloud-Abruf nur teilweise belastbar${missingText}${sourceAgeText ? `; jüngster belegter Stand ${sourceAgeText}` : ''}`,
            shortText: 'Fahrzeugzeitpunkt teilweise'
        };
    }
    if (refresh.status === 'success_source_unknown') {
        return {
            available: true,
            warning: true,
            detail: 'Cloud-Abruf ohne belastbaren Fahrzeugzeitpunkt; der SoC bleibt nur als veralteter Anzeigewert erhalten',
            shortText: 'Fahrzeugzeitpunkt fehlt'
        };
    }
    return {
        available: true,
        warning: false,
        detail: sourceAgeText ? `Fahrzeugstand ${sourceAgeText}` : 'Cloud-Abruf erfolgreich',
        shortText: ''
    };
}

function vehicleSocDisplayInfo(vehicle, decimals = 1) {
    const meta = vehicle && vehicle.soc_meta && typeof vehicle.soc_meta === 'object'
        ? vehicle.soc_meta
        : {};
    const rawValue = meta.value !== undefined && meta.value !== null ? meta.value : (vehicle ? vehicle.soc : null);
    const value = parseFloat(rawValue);
    const displayUsable = meta.display_usable !== undefined
        ? meta.display_usable === true
        : Number.isFinite(value) && value >= 0 && value <= 100;
    if (!displayUsable || !Number.isFinite(value) || value < 0 || value > 100) {
        return {known: false, valueText: '--', qualifier: '', standText: '', fullText: '--', stale: true};
    }

    const sourceClass = String(meta.class || vehicle.soc_source_class || '').toLowerCase();
    const transportClass = String(meta.transport_class || '').toLowerCase();
    const stale = meta.stale === true || vehicle.soc_stale === true || transportClass === 'cached';
    const metaHasSourceTs = Object.prototype.hasOwnProperty.call(meta, 'source_ts');
    const vehicleHasSourceTs = !!vehicle && Object.prototype.hasOwnProperty.call(vehicle, 'soc_source_ts');
    const sourceTsRaw = metaHasSourceTs
        ? meta.source_ts
        : (vehicleHasSourceTs ? vehicle.soc_source_ts : null);
    const sourceTsParsed = Number(sourceTsRaw);
    const sourceTs = Number.isFinite(sourceTsParsed) && sourceTsParsed > 0
        ? Math.trunc(sourceTsParsed)
        : 0;
    const sourceAge = meta.age_s !== undefined && meta.age_s !== null
        ? Number(meta.age_s)
        : (sourceTs > 0 ? Math.max(0, Date.now() / 1000 - sourceTs) : null);
    // Fortschreibung: regelwirksam „~NN % (geschätzt)“, in der laufenden
    // Stecksession nur angezeigt „~NN % geschätzt, unbestätigt“.
    const estimateState = sourceClass === 'estimated' && !stale
        ? String(meta.estimate_state || '').toLowerCase()
        : '';
    const estimateConfirmed = estimateState === 'confirmed';
    const estimateUnconfirmed = estimateState === 'unconfirmed';
    const qualifier = estimateConfirmed
        ? '(geschätzt)'
        : (estimateUnconfirmed
            ? 'geschätzt, unbestätigt'
            : (sourceClass === 'estimated'
                ? 'geschätzt'
                : (sourceClass === 'manual' ? 'manuell' : (sourceClass === 'cloud' ? 'Cloud' : 'gemessen'))));
    const digits = Math.max(0, Math.min(2, parseInt(decimals, 10) || 0));
    const valueText = (estimateConfirmed || estimateUnconfirmed)
        ? `~${Math.round(value).toLocaleString('de-DE')} %`
        : value.toLocaleString('de-DE', {minimumFractionDigits: digits, maximumFractionDigits: digits}) + ' %';
    let standText = '';
    if (sourceTs > 0) {
        const d = new Date(sourceTs * 1000);
        const pad = n => String(n).padStart(2, '0');
        standText = `Stand ${pad(d.getDate())}.${pad(d.getMonth() + 1)}. ${pad(d.getHours())}:${pad(d.getMinutes())}`;
    }
    const ageText = vehicleSocAgeText(sourceAge);
    const fullText = `${valueText} ${qualifier}${standText ? `, ${standText}` : ''}${ageText ? ` (${ageText})` : ''}`;
    const estimateWarning = estimateUnconfirmed
        ? 'Schätzwert ohne neuen Fahrzeugwert mehr als 20 Prozentpunkte über dem letzten bestätigten Stand; steuert weder Ziel-SoC noch Ladeende'
        : '';
    return {known: true, value, valueText, qualifier, standText, ageText, fullText, stale, sourceClass, transportClass, sourceTs, ageSeconds: sourceAge,
        estimateState, estimateWarning};
}

function vehicleSourceSyncDisplayInfo(socInfo, cloudRefresh = null) {
    const info = socInfo && typeof socInfo === 'object' ? socInfo : {};
    const refresh = cloudRefresh && typeof cloudRefresh === 'object' ? cloudRefresh : null;
    if (Number.isFinite(Number(info.sourceTs)) && Number(info.sourceTs) > 0) {
        const sourceDate = new Date(Number(info.sourceTs) * 1000);
        return {
            text: sourceDate.toLocaleString('de-DE') + (info.ageText ? ` (${info.ageText})` : ''),
            title: refresh && refresh.detail ? refresh.detail : ''
        };
    }
    return {
        text: refresh && refresh.available ? 'Kein neuer Fahrzeugzeitpunkt' : '--',
        title: refresh && refresh.detail ? refresh.detail : 'Fahrzeug-Quellzeitpunkt nicht verfügbar'
    };
}

function vehicleSocKnown(vehicle) {
    return vehicleSocDisplayInfo(vehicle, 1).known;
}

function wallboxObservationUnknown(data, id) {
    if (data?.[id + '_measure_only'] === true) return !Number.isFinite(data[id]);
    const record = expireWallboxMeasurement(data?.[id + '_measurement']);
    return record?.valid !== true || data?.[id + '_power_valid'] !== true || !Number.isFinite(data?.[id]);
}

// Stecker-/Schloss-Symbol einer Wallbox. Meldet die Wallbox ein Verriegelungsbit,
// gibt es drei Zustände: kein Fahrzeug (kein Symbol), gesteckt und nicht verriegelt
// (offenes Schloss), verriegelt (gelbes Schloss). Ohne Verriegelungsbit (null)
// zeigt nur ein gestecktes Fahrzeug ein gelbes Stecker-Symbol, ohne Aussage zur
// Verriegelung. Bei ungültigem Statusvertrag entsteht kein neues Symbol.
function wallboxLockIndicatorState(data, prefix, configured = true) {
    if (!configured || !data || typeof data !== 'object') return null;
    if (data[prefix + '_status_valid'] === false) {
        return null;
    }
    const locked = data[`${prefix}_locked`];
    const lockedMeasured = data[`${prefix}_locked_source`] === 'measured';
    if (lockedMeasured && locked === true) {
        return {icon: 'fa-lock', color: '#ffc107', textClass: 'text-warning', title: 'Fahrzeug verriegelt'};
    }
    if (data[`${prefix}_plug`] !== true) return null;
    if (lockedMeasured && locked === false) {
        return {icon: 'fa-lock-open', color: '#adb5bd', textClass: 'text-secondary', title: 'Fahrzeug gesteckt, nicht verriegelt'};
    }
    if (!lockedMeasured) {
        return {icon: 'fa-plug', color: '#ffc107', textClass: 'text-warning', title: 'Fahrzeug gesteckt (Wallbox meldet keine Verriegelung)'};
    }
    return null;
}

function applyWallboxLockIndicator(element, state, useTextClass = false) {
    if (!element || !element.length) return;
    element.removeClass('fa-lock fa-lock-open fa-plug');
    if (useTextClass) element.removeClass('text-warning text-secondary');
    if (!state) {
        element.addClass('fa-lock');
        if (useTextClass) element.addClass('text-warning');
        element.removeAttr('title').removeAttr('aria-label').hide();
        return;
    }
    element.addClass(state.icon);
    if (useTextClass) element.addClass(state.textClass);
    else element.css('color', state.color);
    element.attr('title', state.title).attr('aria-label', state.title).show();
}

function wallboxPrimaryVehicleActive(data, id, power, locked) {
    const valWb = Math.abs(parseFloat(power) || 0);
    return locked === true
        || valWb > 50
        || (id === 'wb' ? data?.wb_plug === true : data?.wb2_plug === true);
}

function renderWallboxPrimaryVehicleName(titleElement, carName, active) {
    if (!titleElement) return '';
    if (titleElement._e3dcBaseHtml === undefined) {
        titleElement._e3dcBaseHtml = titleElement.innerHTML;
        titleElement._e3dcBaseTitle = titleElement.getAttribute('title') || String(titleElement.textContent || '').trim();
    }
    const displayName = active ? String(carName || '').trim() : '';
    if (displayName) {
        titleElement.textContent = '';
        const icon = document.createElement('i');
        icon.className = 'fas fa-car-side me-1';
        titleElement.appendChild(icon);
        titleElement.appendChild(document.createTextNode(displayName));
        titleElement.setAttribute('title', displayName);
    } else {
        titleElement.innerHTML = titleElement._e3dcBaseHtml;
        titleElement.setAttribute('title', titleElement._e3dcBaseTitle);
    }
    return String(titleElement.textContent || '').trim();
}

function updateVehiclePage(data) {
    const tabsEl = document.getElementById('vehicleTabs');
    const contentEl = document.getElementById('vehicleTabsContent');
    if (!tabsEl || !contentEl) return;

    // Globales Flag für forceSocUpdate()-Schutz setzen
    window._hasBluelink = !!data.has_bluelink;

    // "Fahrzeug aufwecken" Button nur anzeigen wenn Bluelink konfiguriert ist
    const fzBtn = document.getElementById('fz-update-btn');
    if (fzBtn) {
        if (data.has_bluelink) {
            fzBtn.style.display = '';
            if (data.car_force_running) {
                fzBtn.innerHTML = '<i class="fas fa-sync-alt fa-spin me-1"></i> Wecke auf...';
                fzBtn.disabled = true;
            } else {
                fzBtn.innerHTML = '<i class="fas fa-sync-alt me-1"></i> Fahrzeug aufwecken';
                fzBtn.disabled = false;
            }
        } else {
            fzBtn.style.display = 'none';
        }
    }

    const vehicles = data.vehicles || [];
    // Prüfe, ob die Struktur der Tabs neu gezeichnet werden muss (Anzahl, Namen oder Status geändert)
    let needsRedraw = (tabsEl.children.length !== vehicles.length);
    if (!needsRedraw) {
        vehicles.forEach((v, idx) => {
            const currentTabTitle = $(tabsEl.children[idx]).find('.nav-link').text().trim();
            if (currentTabTitle !== v.name) needsRedraw = true;

            // Auch wenn sich der Typ (Gast vs. Cloud) ändert, müssen wir die Struktur ggf. anpassen
            const isIntegrated = (v.last_updated_at || v.odometer || v.bat_12v || v.id);
            const isDummy = !!(v.is_manual && !isIntegrated);
            const wasInterpolated = $(contentEl.children[idx]).data('interpolated') === true;
            if (wasInterpolated !== isDummy) needsRedraw = true;
        });
    }

    if (vehicles.length === 0) {
        const errMsg = data.car_error ? data.car_error : 'Warte auf Fahrzeugdaten...';
        const alertEl = document.createElement('div');
        alertEl.className = 'alert alert-warning mt-3';
        const iconEl = document.createElement('i');
        iconEl.className = 'fas fa-info-circle me-2';
        iconEl.setAttribute('aria-hidden', 'true');
        alertEl.appendChild(iconEl);
        alertEl.appendChild(document.createTextNode(errMsg));
        contentEl.textContent = '';
        contentEl.appendChild(alertEl);
        return;
    }

    const loading = document.getElementById('fz-loading');
    if (loading) loading.style.display = 'none';

    if (needsRedraw) {
        tabsEl.innerHTML = '';
        contentEl.innerHTML = '';

        vehicles.forEach((v, idx) => {
            const isActive = idx === 0 ? 'active' : '';
            const isShow = idx === 0 ? 'show active' : '';

            // Ein "Dummy" ist ein Fahrzeug, das NUR aus einer manuellen Session besteht
            // und keine echten Hintergrund-Daten (wie Cloud-Sync, Odo oder 12V) hat.
            const isIntegrated = (v.last_updated_at || v.odometer || v.bat_12v || v.id);
            const isDummy = (v.is_manual && !isIntegrated);

            const tabItem = document.createElement('li');
            tabItem.className = 'nav-item';
            tabItem.setAttribute('role', 'presentation');
            const tabButton = document.createElement('button');
            tabButton.className = `nav-link ${isActive} fw-bold`;
            tabButton.setAttribute('data-bs-toggle', 'pill');
            tabButton.setAttribute('data-bs-target', `#pane-${idx}`);
            tabButton.type = 'button';
            tabButton.setAttribute('role', 'tab');
            tabButton.style.cssText = 'border-radius: 20px; padding: 8px 20px; margin-right: 5px;';
            tabButton.innerHTML = '<i class="fas fa-car me-2"></i>';
            tabButton.appendChild(document.createTextNode(String(v.name ?? '')));
            tabItem.appendChild(tabButton);
            tabsEl.appendChild(tabItem);

            contentEl.innerHTML += `
                <div class="tab-pane fade ${isShow}" id="pane-${idx}" role="tabpanel" data-interpolated="${isDummy}">
                    <div class="row g-4 mb-4 text-center">
                        <div class="col-6 col-md-4"><div class="p-3 bg-body-tertiary rounded-4 border border-secondary-subtle h-100"><div class="small text-muted mb-1 text-uppercase fw-bold">Fahrzeug-SoC</div><div class="fs-1 fw-bolder text-success" id="fz-soc-${idx}">--</div><div class="small text-muted mt-1" id="fz-soc-meta-${idx}">Quelle nicht verfügbar</div></div></div>
                        <div class="col-6 col-md-4"><div class="p-3 bg-body-tertiary rounded-4 border border-secondary-subtle h-100"><div class="small text-muted mb-1 text-uppercase fw-bold">Reichweite</div><div class="fs-2 fw-bolder text-info" id="fz-range-${idx}">--</div></div></div>
                        ${isDummy ? '' : `<div class="col-12 col-md-4"><div class="p-3 bg-body-tertiary rounded-4 border border-secondary-subtle h-100"><div class="small text-muted mb-1 text-uppercase fw-bold">12V Batterie</div><div class="fs-2 fw-bolder text-warning" id="fz-12v-${idx}">--</div></div></div>`}
                    </div>
                    <div class="row g-3">
                        <div class="col-md-6"><ul class="list-group list-group-flush rounded-4 border border-secondary-subtle shadow-sm">
                            <li class="list-group-item bg-transparent d-flex justify-content-between align-items-center py-3"><span class="text-muted"><i class="fas fa-plug me-2"></i>Kabel-Status</span><span class="fw-bold" id="fz-plugged-${idx}">--</span></li>
                            <li class="list-group-item bg-transparent d-flex justify-content-between align-items-center py-3"><span class="text-muted"><i class="fas fa-bullseye me-2"></i>Lade-Ziel (Auto)</span><span class="fw-bold text-success" id="fz-target-${idx}">--</span></li>
                            ${isDummy ? '' : `<li class="list-group-item bg-transparent d-flex justify-content-between align-items-center py-3"><span class="text-muted"><i class="fas fa-map-marker-alt me-2"></i>Standort</span><span class="fw-bold" id="fz-home-${idx}">--</span></li>`}
                            ${isDummy ? '' : `<li class="list-group-item bg-transparent d-flex justify-content-between align-items-center py-3"><span class="text-muted"><i class="fas fa-tachometer-alt me-2"></i>Kilometerstand</span><span class="fw-bold" id="fz-odo-${idx}">--</span></li>`}
                        </ul></div>
                        <div class="col-md-6"><ul class="list-group list-group-flush rounded-4 border border-secondary-subtle shadow-sm">
                            <li class="list-group-item bg-transparent d-flex justify-content-between align-items-center py-3"><span class="text-muted"><i class="fas fa-history me-2"></i>Cloud-Sync</span><span class="fw-bold" id="fz-last-update-${idx}">--</span></li>
                            ${isDummy ? '' : `<li class="list-group-item bg-transparent d-flex justify-content-between align-items-center py-3"><span class="text-muted"><i class="fas fa-lock me-2"></i>Türen / Schloss</span><span class="fw-bold" id="fz-locked-${idx}">--</span></li>`}
                            ${isDummy ? '' : `<li class="list-group-item bg-transparent d-flex justify-content-between align-items-center py-3"><span class="text-muted"><i class="fas fa-door-closed me-2"></i>Türen & Klappen</span><span class="fw-bold" id="fz-doors-${idx}">--</span></li>`}
                            ${isDummy ? '' : `<li class="list-group-item bg-transparent d-flex justify-content-between align-items-center py-3"><span class="text-muted"><i class="fas fa-car-burst me-2"></i>Reifendruck</span><span class="fw-bold" id="fz-tires-${idx}">--</span></li>`}
                        </ul></div>
                    </div>
                </div>
            `;
        });
    }

    vehicles.forEach((v, idx) => {
        const socInfo = vehicleSocDisplayInfo(v, 1);
        const cloudRefresh = socInfo.sourceClass === 'cloud'
            ? bluelinkRefreshDisplayInfo(data, v)
            : null;
        const socMetaParts = socInfo.known
            ? [socInfo.qualifier, socInfo.standText, socInfo.ageText]
            : [];
        if (cloudRefresh && cloudRefresh.detail) socMetaParts.push(cloudRefresh.detail);
        const socEl = $(`#fz-soc-${idx}`);
        socEl.text(socInfo.valueText)
            .removeClass('text-success text-warning text-muted')
            .addClass(socInfo.known ? (socInfo.stale || socInfo.sourceClass === 'estimated' ? 'text-warning' : 'text-success') : 'text-muted');
        $(`#fz-soc-meta-${idx}`)
            .text(socInfo.known ? socMetaParts.filter(Boolean).join(' · ') : 'Quelle nicht verfügbar')
            .toggleClass('text-warning', socInfo.known && (socInfo.stale || socInfo.sourceClass === 'estimated' || (cloudRefresh && cloudRefresh.warning)))
            .toggleClass('text-muted', !socInfo.known || (!socInfo.stale && socInfo.sourceClass !== 'estimated' && !(cloudRefresh && cloudRefresh.warning)));
        let rangeText = v.range_km ? v.range_km + ' km' : '--';
        if (socInfo.known && socInfo.stale && v.range_km) rangeText = 'zuletzt ' + rangeText;
        $(`#fz-range-${idx}`).text(rangeText);
        $(`#fz-12v-${idx}`).text(v.bat_12v ? v.bat_12v + '%' : '--');
        $(`#fz-odo-${idx}`).text(v.odometer ? v.odometer.toLocaleString('de-DE') + ' km' : '--');
        $(`#fz-target-${idx}`).text(v.target_soc ? v.target_soc + '%' : '--');

        if (v.is_locked === true) $(`#fz-locked-${idx}`).html('<i class="fas fa-lock text-success"></i> Verriegelt');
        else if (v.is_locked === false) $(`#fz-locked-${idx}`).html('<i class="fas fa-unlock text-danger"></i> Entriegelt');
        else $(`#fz-locked-${idx}`).text('--');

        if (v.is_plugged_in === true || v.is_plugged_in == 1) $(`#fz-plugged-${idx}`).html('<i class="fas fa-plug text-success"></i> Angesteckt');
        else $(`#fz-plugged-${idx}`).html('<i class="fas fa-plug text-secondary"></i> Abgesteckt');

        let locHtml = '--';
        if (v.is_at_home === true) locHtml = '<i class="fas fa-home text-info"></i> Zuhause';
        else if (v.is_at_home === false) locHtml = '<i class="fas fa-road text-warning"></i> Unterwegs';
        const coordinatesPresent = [v.car_lat, v.car_lon].every(value =>
            typeof value === 'number' || (typeof value === 'string' && value.trim() !== ''));
        const latitude = coordinatesPresent ? Number(v.car_lat) : NaN;
        const longitude = coordinatesPresent ? Number(v.car_lon) : NaN;
        const validCoordinates = coordinatesPresent && Number.isFinite(latitude) && Math.abs(latitude) <= 90
            && Number.isFinite(longitude) && Math.abs(longitude) <= 180;
        if (validCoordinates && locHtml !== '--') {
            const locationLink = document.createElement('a');
            locationLink.href = `https://www.google.com/maps/search/?api=1&query=${latitude},${longitude}`;
            locationLink.target = '_blank';
            locationLink.rel = 'noopener noreferrer';
            locationLink.className = 'text-decoration-none';
            locationLink.style.color = 'inherit';
            locationLink.title = 'Auf Google Maps anzeigen';
            locationLink.innerHTML = locHtml + ' <i class="fas fa-external-link-alt small text-muted ms-1"></i>';
            $(`#fz-home-${idx}`).empty().append(locationLink);
        } else {
            $(`#fz-home-${idx}`).html(locHtml);
        }

        const sourceSync = vehicleSourceSyncDisplayInfo(socInfo, cloudRefresh);
        $(`#fz-last-update-${idx}`)
            .text(sourceSync.text)
            .attr('title', sourceSync.title);

        if (v.doors_open === true) $(`#fz-doors-${idx}`).html('<i class="fas fa-door-open text-warning"></i> Offen');
        else if (v.doors_open === false) $(`#fz-doors-${idx}`).html('<i class="fas fa-door-closed text-success"></i> Zu');
        else $(`#fz-doors-${idx}`).text('--');

        if (v.tire_warning === true) $(`#fz-tires-${idx}`).html('<i class="fas fa-exclamation-triangle text-danger"></i> Warnung');
        else if (v.tire_warning === false) $(`#fz-tires-${idx}`).html('<i class="fas fa-check-circle text-success"></i> OK');
        else $(`#fz-tires-${idx}`).text('--');
    });
}

// Farbe des Fahrzeug-SoC-Badges: Warnung (gelb) oder Normal (grün); Energiefluss-Badges (#f-…) mit Rahmen.
function applyVehicleSocBadgeWarning(el, warning) {
    el.toggleClass('soc-stale', warning);
    if (String(el.attr('id') || '').startsWith('f-')) {
        el.toggleClass('text-warning', warning).toggleClass('text-success', !warning)
            .toggleClass('border-warning', warning).toggleClass('border-success', !warning)
            .css('background', warning ? 'rgba(255, 193, 7, 0.15)' : 'rgba(16, 185, 129, 0.1)');
    } else {
        el.toggleClass('text-bg-warning', warning).toggleClass('text-bg-success', !warning);
    }
}

function updateVehicleWidgets(data) {
    const badgesWb1 = [$('#val-car-soc'), $('#f-val-car-soc')];
    const badgesWb2 = [$('#val-car-soc2'), $('#f-val-car-soc2')];

    if (data.vehicles && data.vehicles.length > 0) {
        const vehicles = Array.isArray(data.vehicles) ? data.vehicles : [];
        const isPlugged = (v) => v && (v.is_plugged_in === true || v.is_plugged_in == 1 || v.is_charging === true);
        const compactId = (value) => String(value || '').toLowerCase().replace(/[^a-z0-9]/g, '');
        const bySlot = (slot) => {
            const candidates = vehicles.filter(v => parseInt(v.wb_slot || 0) === slot && isPlugged(v));
            return candidates.find(v => v.soc_profile_bound === true && vehicleSocKnown(v))
                || candidates.find(v => vehicleSocKnown(v))
                || candidates[0];
        };
        const unslottedPlugged = vehicles.filter(v => isPlugged(v) && !parseInt(v.wb_slot || 0));
        const slotFallback = (slot) => {
            const prefix = slot === 2 ? 'wb2' : 'wb';
            const alias = slot === 2 ? 'wb2' : 'wb1';
            const connected = slot === 2
                ? (data.wb2_locked === true || data.wb2_plug === true || data.wb2_charging === true || (parseFloat(data.wb2) || 0) > 50)
                : (data.wb_plug === true || data.wb_charging === true || (parseFloat(data.wb) || 0) > 50);
            if (!connected) return null;
            const name = data[`${alias}_car_name`] || data[`${prefix}_car_name`] || '';
            const ids = [
                data[`${alias}_car_id`], data[`${prefix}_car_id`],
                data[`${alias}_vehicle_id`], data[`${prefix}_vehicle_id`],
                data[`${alias}_rfid_tag`], data[`${prefix}_rfid_tag`]
            ].map(compactId).filter(Boolean);
            if (!name && ids.length === 0) return null;
            const normalizeName = (value) => String(value || '').trim().toLocaleLowerCase('de-DE').replace(/\s+/g, ' ');
            const nameKey = normalizeName(name);
            const matched = vehicles.find(v => {
                const vehicleIds = [v.id, v.profile_id, v.vehicle_id, v.cloud_vehicle_id, v.rfid_tag].map(compactId);
                const idMatch = ids.length > 0 && vehicleIds.some(id => id && ids.includes(id));
                const vName = normalizeName(v.name);
                return idMatch || (nameKey && vName && nameKey === vName);
            }) || {};
            return Object.assign({}, matched, {
                name: name || matched.name || 'Fahrzeug',
                wb_slot: slot,
                is_plugged_in: true,
                is_charging: slot === 2 ? (data.wb2_charging === true || (parseFloat(data.wb2) || 0) > 50) : (data.wb_charging === true || (parseFloat(data.wb) || 0) > 50)
            });
        };

        let activeV1 = bySlot(1) || null;
        let activeV2 = bySlot(2) || null;

        // Ohne Verriegelungsbit (openWB Pro) ist wb2_locked null; gesteckt belegt allein wb2_plug.
        const wb2VehiclePresent = data.wb2_plug === true || data.wb2_locked === true;
        if (!activeV1 && data.wb_plug === true) activeV1 = slotFallback(1) || unslottedPlugged.shift() || null;
        if (!activeV2 && wb2VehiclePresent) activeV2 = slotFallback(2) || unslottedPlugged.shift() || null;

        const isGuest1 = data.wb_plug === true && !activeV1;
        const isGuest2 = wb2VehiclePresent && !activeV2;

        const escapeBadgeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, ch => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;'
        }[ch]));
        const compactVehicleName = (name) => {
            const raw = String(name || '').trim();
            const key = raw.toLowerCase().replace(/\s+/g, ' ');
            if (!raw) return '';
            if (key === 'gast / manuell' || key === 'gast-fahrzeug' || key === 'gastfahrzeug') return 'Gast';
            return raw;
        };

        const updateBadges = (badges, activeV, isGuest) => {
            badges.forEach(el => {
                if (!el.length) return;

                const activeSocInfo = activeV ? vehicleSocDisplayInfo(activeV, 0) : null;
                const activeIsCloud = !!(activeSocInfo && activeSocInfo.sourceClass === 'cloud');
                const activeBluelinkRefreshInfo = activeIsCloud
                    ? bluelinkRefreshDisplayInfo(data, activeV)
                    : null;
                // Warnfarbe und Warnzeichen folgen derselben Bedingung: veralteter oder unbekannter SoC (auch
                // zwischengespeicherte Schätzwerte), Schätzwarnung oder Warnung bzw. Fehler des Cloud-Abrufs.
                const cloudWarning = !!(activeSocInfo && (activeSocInfo.stale === true
                    || (activeSocInfo.known && activeSocInfo.estimateWarning)
                    || (activeBluelinkRefreshInfo && activeBluelinkRefreshInfo.warning)
                    || (activeIsCloud && data.bluelink_refresh && (data.bluelink_refresh.last_error_active === true || data.bluelink_refresh.status === 'failed'))));
                applyVehicleSocBadgeWarning(el, cloudWarning);
                if (data.car_force_running && activeIsCloud) {
                    if (!el.html().includes('fa-spin')) el.html('<i class="fas fa-sync fa-spin"></i>').show();
                } else if (isGuest && !activeV) {
                    el.html('(Gast)').css('cursor', 'default').attr('title', 'Gast-Fahrzeug lädt').show();
                } else if (activeV) {
                    const dispName = compactVehicleName(activeV.name);
                    const socInfo = vehicleSocDisplayInfo(activeV, 0);
                    const socKnown = socInfo.known;
                    const cloudAge = socInfo.sourceClass === 'cloud' && socKnown ? vehicleSocBadgeAgeText(socInfo.ageSeconds) : '';
                    const soctxt = socKnown ? `${socInfo.valueText} ${socInfo.qualifier}${cloudAge ? ` · ${cloudAge}` : ''}` : '--';
                    const socIsSessionEstimate = socKnown
                        && (socInfo.estimateState === 'confirmed' || socInfo.estimateState === 'unconfirmed');
                    const badgeParts = [];
                    if (dispName) badgeParts.push(`<strong>${escapeBadgeHtml(dispName)}</strong>`);
                    const badgeValue = socIsSessionEstimate ? escapeBadgeHtml(soctxt)
                        : `${escapeBadgeHtml(soctxt)}${activeIsCloud ? '' : ' SoC'}`;
                    badgeParts.push((cloudWarning ? '⚠ ' : '') + badgeValue);
                    const titleParts = [];
                    if (activeV.name) titleParts.push(String(activeV.name).trim());
                    titleParts.push(socKnown ? socInfo.fullText : 'Fahrzeug-SoC nicht verfügbar');
                    if (socKnown && activeV.range_km) titleParts.push(`${activeV.range_km} km`);
                    if (activeBluelinkRefreshInfo && activeBluelinkRefreshInfo.detail) {
                        titleParts.push(activeBluelinkRefreshInfo.detail);
                    }
                    let txt = badgeParts.join(' | ');
                    const staleSocDetail = socInfo.stale
                        ? `Fahrzeug-SoC veraltet${socInfo.ageText ? ` (${socInfo.ageText})` : '; Quellzeit fehlt'}`
                        : '';
                    const badgeWarningDetail = staleSocDetail
                        || (socKnown && socInfo.estimateWarning ? socInfo.estimateWarning : '')
                        || (activeBluelinkRefreshInfo && activeBluelinkRefreshInfo.warning
                            ? activeBluelinkRefreshInfo.detail
                            : '');
                    if (badgeWarningDetail) {
                        titleParts.push(badgeWarningDetail);
                        if (!cloudWarning) badgeParts[badgeParts.length - 1] = '⚠ ' + badgeParts[badgeParts.length - 1];
                        txt = badgeParts.join(' | ');
                    }
                    el.html(txt).css('cursor', 'pointer').attr('title', titleParts.filter(Boolean).join(' | ') + '\nSoC vom Auto abrufen (Aufwecken)').show();
                } else {
                    el.hide();
                }
            });
        };

        updateBadges(badgesWb1, activeV1, isGuest1);
        updateBadges(badgesWb2, activeV2, isGuest2);
    } else {
        badgesWb1.forEach(el => {
            if (el.length) {
                if (data.wb_soc && data.wb_soc > 0) {
                    // Gespiegelter Wallbox-SoC ohne Fahrzeug: keine Warnfarbe eines vorherigen Fahrzeugs behalten.
                    applyVehicleSocBadgeWarning(el, false);
                    el.html(`<strong>${data.wb_soc.toFixed(1)}%</strong> SoC`).css('cursor', 'default').attr('title', 'SoC (von Wallbox gespiegelt)').show();
                } else {
                    el.hide();
                }
            }
        });
        badgesWb2.forEach(el => { if (el.length) el.hide(); });
    }

    // IMMER aufrufen, damit die Fahrzeug-Seite auf Fehler/Ladezeiten reagieren kann!
    if (typeof updateVehiclePage === 'function') updateVehiclePage(data);
}

function setMobileFlowView(view) {
    const normalized = view === 'ring' ? 'ring' : 'classic';
    const classic = document.getElementById('m-flow-classic-view');
    const ring = document.getElementById('m-flow-ring-view');
    const btnClassic = document.getElementById('m-flow-tab-classic');
    const btnRing = document.getElementById('m-flow-tab-ring');

    if (!classic || !ring) return;
    classic.style.display = normalized === 'classic' ? '' : 'none';
    ring.style.display = normalized === 'ring' ? '' : 'none';

    if (btnClassic) {
        btnClassic.classList.toggle('active', normalized === 'classic');
        btnClassic.setAttribute('aria-pressed', normalized === 'classic' ? 'true' : 'false');
    }
    if (btnRing) {
        btnRing.classList.toggle('active', normalized === 'ring');
        btnRing.setAttribute('aria-pressed', normalized === 'ring' ? 'true' : 'false');
    }

    try { localStorage.setItem('mobileFlowView', normalized); } catch (e) {}
}

function initMobileFlowView() {
    if (!document.getElementById('m-flow-classic-view')) return;
    let preferred = 'classic';
    try { preferred = localStorage.getItem('mobileFlowView') || 'classic'; } catch (e) {}
    setMobileFlowView(preferred);
}

function storageDispatchRuntimeForDisplay(data = {}) {
    if (!data || typeof data !== 'object') return null;
    const runtime = data.storage_dispatch_runtime;
    const meta = data.storage_plan_meta;
    const curve = Array.isArray(data.storage_sim_curve) ? data.storage_sim_curve : [];
    if (!runtime || typeof runtime !== 'object' || runtime.schema_version !== 'storage_dispatch_runtime_v1') return null;
    if (!meta || typeof meta !== 'object') return null;
    const planId = typeof meta.plan_id === 'string' ? meta.plan_id : '';
    const slotId = typeof runtime.slot_id === 'string' ? runtime.slot_id : '';
    if (!planId || !slotId || runtime.plan_id !== planId) return null;
    const slotMatches = curve.some(point => point && typeof point === 'object'
        && point.plan_id === planId
        && point.slot_id === slotId);
    return slotMatches ? runtime : null;
}

function directMarketingSelectedActionFallbackViewModel(data, planId, planMeta) {
    const limited = reasonCode => ({state: 'evidence_limit', reasonCode, slots: [], series: {pvStoreW: [], economicExportW: [], chargeBlock: []}});
    const contract = data && typeof data === 'object' ? data.direct_marketing_selected_action_fallback : null;
    const trajectory = data && typeof data === 'object' ? data.direct_marketing_trajectory : null;
    if (!contract || typeof contract !== 'object') return limited('DIRECT_MARKETING_ACTION_FALLBACK_MISSING');
    const trajectoryStatusAllowed = ['TRAJECTORY_AXIS_EVIDENCE_LIMIT', 'PASSIVE_POLICY_BINDING_MISSING'].includes(trajectory && trajectory.status);
    const passivePolicyBindingMetaValid = !trajectory || trajectory.status !== 'PASSIVE_POLICY_BINDING_MISSING'
        || (trajectory.meta && typeof trajectory.meta === 'object' && !Array.isArray(trajectory.meta)
            && trajectory.meta.candidate_effect === false
            && trajectory.meta.shadow_effect === false
            && trajectory.meta.runtime_authorization_separate === true);
    if (!trajectory || typeof trajectory !== 'object' || trajectory.schema_version !== 'direct_marketing_trajectory_v1' || trajectory.active !== true || trajectory.complete !== false || !trajectoryStatusAllowed || trajectory.reason_code !== trajectory.status || !passivePolicyBindingMetaValid || trajectory.plan_id !== planId || !Array.isArray(trajectory.slots) || trajectory.slots.length !== 0 || !/^sha256:[0-9a-f]{64}$/.test(String(trajectory.trajectory_revision || ''))) return limited('DIRECT_MARKETING_ACTION_FALLBACK_TRAJECTORY_NOT_AXIS_LIMITED');
    if (contract.schema_version !== 'direct_marketing_selected_action_fallback_v1' || contract.active !== true || contract.complete !== true || contract.plan_id !== planId || contract.trajectory_revision !== trajectory.trajectory_revision || !/^sha256:[0-9a-f]{64}$/.test(String(contract.projection_revision || '')) || !Array.isArray(contract.slots) || contract.slots.length === 0) return limited(contract.reason_code || 'DIRECT_MARKETING_ACTION_FALLBACK_INVALID');
    const canonicalJson = value => {
        if (Array.isArray(value)) return '[' + value.map(canonicalJson).join(',') + ']';
        if (value && typeof value === 'object') return '{' + Object.keys(value).sort().map(key => JSON.stringify(key) + ':' + canonicalJson(value[key])).join(',') + '}';
        return JSON.stringify(value);
    };
    if (!planMeta || typeof planMeta !== 'object' || !planMeta.input_revisions || canonicalJson(contract.input_revisions) !== canonicalJson(planMeta.input_revisions) || canonicalJson(contract.input_revisions) !== canonicalJson(trajectory.input_revisions)) return limited('DIRECT_MARKETING_ACTION_FALLBACK_INPUT_REVISION_MISMATCH');
    const durationMs = Number(contract.slot_duration_s) * 1000;
    const validFromTs = Number(contract.valid_from_ts_ms);
    const horizonEndTs = Number(contract.horizon_end_ts_ms);
    if (!Number.isFinite(durationMs) || durationMs <= 0 || !Number.isFinite(validFromTs) || !Number.isFinite(horizonEndTs) || horizonEndTs <= validFromTs) return limited('DIRECT_MARKETING_ACTION_FALLBACK_HORIZON_INVALID');
    let previousEnd = null;
    const slots = [];
    for (const source of contract.slots) {
        if (!source || typeof source !== 'object') return limited('DIRECT_MARKETING_ACTION_FALLBACK_SLOT_INVALID');
        const start = Number(source.start_ts_ms);
        const end = Number(source.end_ts_ms);
        const roles = source.selected === true && source.executable === true && source.commands_allowed === true;
        const noRoles = source.selected === false && source.executable === false && source.commands_allowed === false;
        if (!/^sha256:[0-9a-f]{64}$/.test(String(source.slot_id || '')) || !Number.isFinite(start) || !Number.isFinite(end) || end - start !== durationMs || (previousEnd === null && start !== validFromTs) || (previousEnd !== null && start !== previousEnd) || (!roles && !noRoles)) return limited('DIRECT_MARKETING_ACTION_FALLBACK_SLOT_BINDING_INVALID');
        let action = null;
        let plannedW = null;
        if (roles) {
            action = typeof source.action === 'string' ? source.action.trim().toUpperCase() : '';
            plannedW = Number(source.planned_w);
            const positivePowerAction = action === 'PV_STORE' || action === 'ECONOMIC_EXPORT' || action === 'DV_CURVE_CHARGE';
            const zeroPowerAction = action === 'CHARGE_BLOCK_WAIT';
            if ((!positivePowerAction && !zeroPowerAction) || !Number.isFinite(plannedW) || (positivePowerAction && plannedW <= 0) || (zeroPowerAction && Math.abs(plannedW) > 0.01) || !/^sha256:[0-9a-f]{64}$/.test(String(source.action_id || '')) || typeof source.window_id !== 'string' || source.window_id.trim() === '' || typeof source.segment_id !== 'string' || source.segment_id.trim() === '' || typeof source.source_action !== 'string' || source.source_action.trim() === '' || typeof source.source_mode !== 'string' || source.source_mode.trim() === '') return limited('DIRECT_MARKETING_ACTION_FALLBACK_ACTION_BINDING_INVALID');
        } else if (source.action !== null || source.planned_w !== null || source.action_id !== null || source.window_id !== null || source.segment_id !== null || source.source_action !== null || source.source_mode !== null) return limited('DIRECT_MARKETING_ACTION_FALLBACK_PASSIVE_ROLE_INVALID');
        slots.push({slotId: source.slot_id, startTs: start, endTs: end, plannedAllowed: roles, action, plannedW});
        previousEnd = end;
    }
    if (previousEnd !== horizonEndTs) return limited('DIRECT_MARKETING_ACTION_FALLBACK_HORIZON_INVALID');
    return {state: 'complete', reasonCode: null, slots, series: {pvStoreW: slots.map(slot => slot.plannedAllowed && (slot.action === 'PV_STORE' || slot.action === 'DV_CURVE_CHARGE') ? slot.plannedW : null), economicExportW: slots.map(slot => slot.plannedAllowed && slot.action === 'ECONOMIC_EXPORT' ? slot.plannedW : null), chargeBlock: slots.map(slot => slot.plannedAllowed && slot.action === 'CHARGE_BLOCK_WAIT' ? 1 : null)}};
}

function directMarketingTrajectoryViewModel(data = {}) {
    const disabled = !data || typeof data !== 'object' || data.direct_marketing_enabled !== true;
    const inactive = {
        active: false,
        state: 'inactive',
        reasonCode: 'DIRECT_MARKETING_DISABLED',
        planId: '',
        meta: null,
        slots: [],
        series: {soc: [], pvStoreW: [], economicExportW: [], headroomProjectionW: [], chargeBlock: []}
    };
    if (disabled) return inactive;

    const contract = data.direct_marketing_trajectory;
    const planMeta = data.storage_plan_meta;
    const planId = planMeta && typeof planMeta === 'object' && typeof planMeta.plan_id === 'string'
        ? planMeta.plan_id
        : '';
    const actionFallback = directMarketingSelectedActionFallbackViewModel(data, planId, planMeta);
    const evidenceLimit = reasonCode => {
        const headroomContractInvalid = String(reasonCode || '').includes('HEADROOM_PROJECTION');
        const actionFallbackAllowed = actionFallback.state === 'complete' && !headroomContractInvalid;
        return ({
        active: true,
        state: actionFallbackAllowed ? 'actions_only' : 'evidence_limit',
        reasonCode: reasonCode || 'DIRECT_MARKETING_TRAJECTORY_INCOMPLETE',
        actionReasonCode: actionFallback.reasonCode,
        planId,
        meta: contract && typeof contract === 'object' && contract.meta && typeof contract.meta === 'object'
            ? contract.meta
            : null,
        slots: actionFallbackAllowed ? actionFallback.slots : [],
        series: {
            soc: [],
            pvStoreW: actionFallbackAllowed ? actionFallback.series.pvStoreW : [],
            economicExportW: actionFallbackAllowed ? actionFallback.series.economicExportW : [],
            headroomProjectionW: [],
            chargeBlock: actionFallbackAllowed ? actionFallback.series.chargeBlock : []
        }
    });
    };
    if (!/^sha256:[0-9a-f]{64}$/.test(planId)) return evidenceLimit('DIRECT_MARKETING_PLAN_ID_INVALID');
    if (!contract || typeof contract !== 'object') return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_MISSING');
    if (contract.schema_version !== 'direct_marketing_trajectory_v1') return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_SCHEMA_INVALID');
    if (contract.active !== true) return evidenceLimit(contract.reason_code || 'DIRECT_MARKETING_TRAJECTORY_NOT_ACTIVE');
    if (contract.complete !== true) return evidenceLimit(contract.reason_code || contract.status || 'DIRECT_MARKETING_TRAJECTORY_INCOMPLETE');
    if (contract.plan_id !== planId) return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_PLAN_MISMATCH');
    if (!/^sha256:[0-9a-f]{64}$/.test(String(contract.trajectory_revision || ''))) return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_REVISION_INVALID');
    if (!contract.meta || typeof contract.meta !== 'object') return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_META_MISSING');
    if (!Array.isArray(contract.slots) || contract.slots.length === 0) return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_SLOTS_MISSING');
    const operatingProjection = contract.meta.pv_aggregation_contract === 'selected_actions_operating_pv_v1';

    const canonicalJson = value => {
        if (Array.isArray(value)) return '[' + value.map(canonicalJson).join(',') + ']';
        if (value && typeof value === 'object') {
            return '{' + Object.keys(value).sort().map(key => JSON.stringify(key) + ':' + canonicalJson(value[key])).join(',') + '}';
        }
        return JSON.stringify(value);
    };
    if (!planMeta.input_revisions || canonicalJson(contract.input_revisions) !== canonicalJson(planMeta.input_revisions)) {
        return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_INPUT_REVISION_MISMATCH');
    }

    const finite = value => typeof value === 'number' && Number.isFinite(value);
    const finiteOrNull = value => value === null || finite(value);
    const slotDurationS = Number(contract.slot_duration_s);
    if (!Number.isFinite(slotDurationS) || slotDurationS <= 0) return evidenceLimit('DIRECT_MARKETING_SLOT_DURATION_INVALID');
    const validFromTs = Number(contract.valid_from_ts_ms);
    const horizonEndTs = Number(contract.horizon_end_ts_ms);
    if (!Number.isFinite(validFromTs) || !Number.isFinite(horizonEndTs) || horizonEndTs <= validFromTs) {
        return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_HORIZON_INVALID');
    }
    let previousEnd = null;
    let previousSocEnd = null;
    let previousSlotId = null;
    const headroomProjectionIds = new Set();
    const hasHeadroomProjectionContract = contract.slots.some(slot => slot && typeof slot === 'object'
        && (slot.action === 'HEADROOM_EXPORT' || slot.action_role === 'PROJECTION_ONLY'
            || slot.projection_only === true || slot.headroom_projection !== null && slot.headroom_projection !== undefined));
    const slots = [];
    for (const source of contract.slots) {
        if (!source || typeof source !== 'object') return evidenceLimit('DIRECT_MARKETING_SLOT_INVALID');
        const start = Number(source.start_ts_ms);
        const end = Number(source.end_ts_ms);
        const action = typeof source.action === 'string' ? source.action.trim().toUpperCase() : '';
        const selection = source.selection;
        const pv = source.pv_w;
        const loads = source.loads_w;
        const provenance = source.provenance && typeof source.provenance === 'object' && !Array.isArray(source.provenance)
            ? source.provenance
            : null;
        if (typeof source.slot_id !== 'string' || source.slot_id === ''
            || !Number.isFinite(start) || !Number.isFinite(end) || end <= start
            || Math.abs((end - start) - slotDurationS * 1000) > 1
            || (previousEnd !== null && start !== previousEnd)
            || !finite(source.soc_start_pct) || !finite(source.soc_end_pct)
            || !finite(source.battery_w) || !finite(source.grid_w)
            || !finite(source.residual_before_storage_w) || !finite(source.residual_after_storage_w)
            || action === ''
            || !selection || typeof selection !== 'object'
            || typeof selection.selected !== 'boolean'
            || typeof selection.executable !== 'boolean'
            || typeof selection.commands_allowed !== 'boolean'
            || !pv || typeof pv !== 'object'
            || !finite(pv.total) || !finiteOrNull(pv.e3dc_dc) || !finiteOrNull(pv.external_ac)
            || !loads || typeof loads !== 'object'
            || !finite(loads.house) || !finite(loads.heat) || !finiteOrNull(loads.wp)
            || !finiteOrNull(loads.climate) || !finite(loads.wallbox) || !finite(loads.total)) {
            return evidenceLimit('DIRECT_MARKETING_SLOT_EVIDENCE_INCOMPLETE');
        }
        if (source.soc_start_pct < 0 || source.soc_start_pct > 100
            || source.soc_end_pct < 0 || source.soc_end_pct > 100
            || (previousSocEnd !== null && Math.abs(source.soc_start_pct - previousSocEnd) > 0.0015)) {
            return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_SOC_CONTINUITY_INVALID');
        }
        const loadsTotal = loads.house + loads.heat + loads.wallbox;
        const expectedGrid = loads.total + source.battery_w - pv.total;
        const expectedResidualBefore = pv.total - loads.total;
        const expectedResidualAfter = expectedResidualBefore - source.battery_w;
        if (Math.abs(loadsTotal - loads.total) > 0.01
            || Math.abs(expectedGrid - source.grid_w) > 0.01
            || Math.abs(expectedResidualBefore - source.residual_before_storage_w) > 0.01
            || Math.abs(expectedResidualAfter - source.residual_after_storage_w) > 0.01
            || Math.abs(expectedResidualAfter + source.grid_w) > 0.01) {
            return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_BALANCE_INVALID');
        }
        if (!provenance) return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_PROVENANCE_INVALID');
        const socProjectionContract = String(provenance.soc_projection_contract || '');
        const standardPassthrough = socProjectionContract === 'canonical_standard_soc_passthrough_v1';
        const standardTransition = socProjectionContract === 'canonical_standard_transition_rebased_v1';
        const currentTransition = start === validFromTs;
        const expectedTransitionAnchorTs = currentTransition
            ? Number(contract.generated_at_ts_ms)
            : start;
        const expectedTransitionDurationS = (end - expectedTransitionAnchorTs) / 1000;
        const standardTransitionDurationValid =
            provenance.integration_duration_contract === 'canonical_standard_transition_duration_v1'
            && Number.isInteger(provenance.integration_anchor_ts_ms)
            && Number.isInteger(expectedTransitionAnchorTs)
            && provenance.integration_anchor_ts_ms === expectedTransitionAnchorTs
            && start <= provenance.integration_anchor_ts_ms
            && provenance.integration_anchor_ts_ms < end
            && finite(provenance.integration_duration_s)
            && provenance.integration_duration_s > 0
            && provenance.integration_duration_s <= slotDurationS
            && finite(expectedTransitionDurationS)
            && Math.abs(provenance.integration_duration_s - expectedTransitionDurationS) <= 0.001;
        const transitionKeys = ['soc_transition_contract', 'predecessor_slot_id', 'canonical_standard_start_soc_pct', 'rebased_start_soc_pct', 'standard_requested_battery_w', 'integration_duration_contract', 'integration_anchor_ts_ms', 'integration_duration_s'];
        const transitionFieldPresent = transitionKeys.some(key => Object.prototype.hasOwnProperty.call(provenance, key));
        const standardTransitionValid = standardTransition
            && provenance.soc_transition_contract === 'canonical_standard_transition_rebased_v1'
            && action === 'PASSIVE_NORMAL'
            && provenance.predecessor_slot_id === previousSlotId
            && finite(provenance.canonical_standard_start_soc_pct)
            && finite(provenance.rebased_start_soc_pct)
            && finite(provenance.standard_requested_battery_w)
            && standardTransitionDurationValid
            && Math.abs(provenance.rebased_start_soc_pct - source.soc_start_pct) <= 0.0015;
        if ((standardTransition && !standardTransitionValid)
            || (!standardTransition && transitionFieldPresent)
            || (!standardPassthrough && !standardTransition
                && socProjectionContract !== 'direct_marketing_energy_integrator_v1')) {
            return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_SOC_PROJECTION_CONTRACT_INVALID');
        }
        const selectedRole = selection.selected === true
            && selection.executable === true
            && selection.commands_allowed === true
            && typeof selection.action_id === 'string' && /^sha256:[0-9a-f]{64}$/.test(selection.action_id)
            && typeof selection.window_id === 'string' && selection.window_id !== '';
        const delegation = source.delegation;
        const standardProjectionBinding = source.standard_projection_binding;
        const standardProjectionBindingKeys = standardProjectionBinding
            && typeof standardProjectionBinding === 'object'
            && !Array.isArray(standardProjectionBinding)
            ? Object.keys(standardProjectionBinding).sort()
            : [];
        const standardProjectionBindingValid = standardProjectionBinding
            && typeof standardProjectionBinding === 'object'
            && !Array.isArray(standardProjectionBinding)
            && JSON.stringify(standardProjectionBindingKeys) === JSON.stringify([
                'commands_allowed', 'executable', 'hardware_effect',
                'projection_only', 'schema', 'source_revision', 'source_schema'
            ])
            && standardProjectionBinding.schema === 'canonical_standard_projection_binding_v1'
            && standardProjectionBinding.projection_only === true
            && standardProjectionBinding.executable === false
            && standardProjectionBinding.commands_allowed === false
            && standardProjectionBinding.hardware_effect === false
            && standardProjectionBinding.source_schema === (operatingProjection
                ? 'canonical_dispatch_input_revisions_v1' : 'direct_marketing_headroom_projection_plan_v1')
            && /^sha256:[0-9a-f]{64}$/.test(String(standardProjectionBinding.source_revision || ''));
        const delegatedPvStore = action === 'PV_STORE'
            && delegation && typeof delegation === 'object'
            && standardProjectionBinding === null
            && selection.selected === false
            && delegation.schema_version === 'direct_marketing_future_pv_store_delegation_v1'
            && delegation.active === true && delegation.commands_allowed === true
            && delegation.action === 'PV_STORE' && delegation.no_grid_charge === true
            && delegation.pv_store_source_contract === 'E3DC_DC'
            && Number.isFinite(Number(delegation.valid_until_ts_ms))
            && Number(delegation.valid_until_ts_ms) >= end
            && Number.isFinite(Number(delegation.max_curve_charge_w))
            && Number(delegation.max_curve_charge_w) > 0;
        const projectionOnlyMarker = action === 'HEADROOM_EXPORT'
            || Object.prototype.hasOwnProperty.call(source, 'action_role')
            || Object.prototype.hasOwnProperty.call(source, 'projection_only')
            || Object.prototype.hasOwnProperty.call(source, 'hardware_effect')
            || Object.prototype.hasOwnProperty.call(source, 'headroom_projection')
            || Object.prototype.hasOwnProperty.call(selection, 'projected_action')
            || Object.prototype.hasOwnProperty.call(selection, 'projected_w')
            || Object.prototype.hasOwnProperty.call(selection, 'projection_id');
        let projectionRole = false;
        if (operatingProjection && projectionOnlyMarker) return evidenceLimit('DIRECT_MARKETING_OPERATING_TRAJECTORY_CANDIDATE_EFFECT');
        let projectedW = null;
        let projectionEffectiveStartTs = null;
        let projectionEffectiveDurationS = null;
        if (projectionOnlyMarker) {
            const selectionKeys = Object.keys(selection).sort();
            const expectedSelectionKeys = ['commands_allowed', 'executable', 'projected_action', 'projected_w', 'projection_id', 'selected'];
            const binding = source.headroom_projection;
            const bindingSlot = binding && typeof binding === 'object' && binding.slot && typeof binding.slot === 'object'
                ? binding.slot
                : null;
            projectedW = selection.projected_w;
            const projectionId = String(selection.projection_id || '');
            const bindingKeys = binding && typeof binding === 'object' && !Array.isArray(binding)
                ? Object.keys(binding).sort()
                : [];
            const bindingSlotKeys = bindingSlot && !Array.isArray(bindingSlot)
                ? Object.keys(bindingSlot).sort()
                : [];
            const expectedBindingKeys = ['projection_only', 'projection_plan_revision', 'schema', 'slot'];
            const expectedBindingSlotKeys = ['commands_allowed', 'duration_s', 'effective_duration_s', 'effective_start_ts', 'effective_window_duration_s', 'effective_window_end_ts', 'effective_window_start_ts', 'end_ts', 'energy_basis', 'executable', 'forecast_absorption_wh', 'hardware_effect', 'headroom_deficit_wh', 'headroom_export_budget_id', 'headroom_export_budget_wh', 'headroom_export_slot_energy_wh', 'headroom_export_slot_id', 'headroom_free_before_wh', 'headroom_required_wh', 'next_charge_end_ts', 'next_charge_start_ts', 'projected_action', 'projected_mode', 'projected_power_w', 'projected_source_action', 'projection_horizon_contract', 'projection_id', 'projection_only', 'protected_reserve_wh', 'reserve_floor_soc_pct', 'segment_id', 'sellable_wh', 'start_ts', 'target_soc_pct', 'window_end_ts', 'window_id', 'window_start_ts'];
            const energyBinding = provenance.headroom_energy_binding;
            const energyBindingKeys = energyBinding && typeof energyBinding === 'object' && !Array.isArray(energyBinding)
                ? Object.keys(energyBinding).sort()
                : [];
            const expectedEnergyBindingKeys = ['applied_ac_discharge_w', 'applied_stored_delta_wh', 'axis_duration_s', 'bounded', 'bounding_status', 'desired_ac_discharge_w', 'discharge_efficiency', 'effective_duration_s', 'effective_start_ts', 'energy_basis', 'hardware_discharge_limit_w', 'limiting_factors', 'requested_stored_delta_wh', 'reserve_ac_discharge_limit_w', 'reserve_available_stored_wh', 'schema', 'slot_energy_ac_discharge_limit_w', 'stored_delta_rate_w'];
            const provenanceKeys = Object.keys(provenance).sort();
            const expectedProvenanceKeys = ['action_source', 'balance_source', 'candidate_effect', 'headroom_energy_binding', 'pv_axis_evidence_class', 'shadow_effect', 'soc_projection_contract'];
            projectionEffectiveStartTs = bindingSlot ? bindingSlot.effective_start_ts : null;
            projectionEffectiveDurationS = bindingSlot ? bindingSlot.effective_duration_s : null;
            const effectiveEndTs = finite(projectionEffectiveStartTs) && finite(projectionEffectiveDurationS)
                ? projectionEffectiveStartTs + projectionEffectiveDurationS * 1000
                : null;
            const energyNumericFields = ['stored_delta_rate_w', 'requested_stored_delta_wh', 'discharge_efficiency', 'desired_ac_discharge_w', 'hardware_discharge_limit_w', 'reserve_available_stored_wh', 'slot_energy_ac_discharge_limit_w', 'reserve_ac_discharge_limit_w', 'applied_ac_discharge_w', 'applied_stored_delta_wh'];
            const limitingFactors = energyBinding && Array.isArray(energyBinding.limiting_factors)
                ? energyBinding.limiting_factors
                : null;
            const allowedLimitingFactors = ['desired_ac_discharge_w', 'hardware_discharge_limit_w', 'slot_energy_ac_discharge_limit_w', 'reserve_ac_discharge_limit_w'];
            const boundingStatusValid = energyBinding && (
                energyBinding.bounding_status === 'UNBOUNDED' && energyBinding.bounded === false
                    && Math.abs(energyBinding.applied_ac_discharge_w - energyBinding.desired_ac_discharge_w) <= 0.001
                || energyBinding.bounding_status === 'BOUNDED' && energyBinding.bounded === true
                    && energyBinding.applied_ac_discharge_w > 0.001
                    && energyBinding.applied_ac_discharge_w + 0.001 < energyBinding.desired_ac_discharge_w
                || energyBinding.bounding_status === 'ZERO_BOUNDED' && energyBinding.bounded === true
                    && energyBinding.applied_ac_discharge_w <= 0.001
                    && energyBinding.desired_ac_discharge_w > 0.001
            );
            const forbiddenTopLevelAuthority = ['requested_w', 'plan_action', 'gate', 'selected', 'executable', 'commands_allowed', 'runtime_effect_claim_allowed', 'action_id', 'window_id', 'segment_id', 'source_action', 'source_mode', 'headroom_export_gate']
                .some(key => Object.prototype.hasOwnProperty.call(source, key));
            const roleValid = action === 'HEADROOM_EXPORT'
                && source.action_role === 'PROJECTION_ONLY'
                && source.projection_only === true
                && source.hardware_effect === false
                && forbiddenTopLevelAuthority === false
                && JSON.stringify(selectionKeys) === JSON.stringify(expectedSelectionKeys)
                && selection.selected === false
                && selection.executable === false
                && selection.commands_allowed === false
                && selection.projected_action === 'HEADROOM_EXPORT'
                && finite(projectedW) && projectedW >= 0
                && /^headroom-slot:[0-9a-f]{64}$/.test(projectionId)
                && !headroomProjectionIds.has(projectionId)
                && binding && typeof binding === 'object'
                && JSON.stringify(bindingKeys) === JSON.stringify(expectedBindingKeys)
                && binding.schema === 'direct_marketing_headroom_projection_binding_v1'
                && binding.projection_only === true
                && /^sha256:[0-9a-f]{64}$/.test(String(binding.projection_plan_revision || ''))
                && bindingSlot
                && JSON.stringify(bindingSlotKeys) === JSON.stringify(expectedBindingSlotKeys)
                && bindingSlot.projection_id === projectionId
                && bindingSlot.headroom_export_slot_id === projectionId
                && Number(bindingSlot.start_ts) === start
                && Number(bindingSlot.end_ts) === end
                && bindingSlot.projected_action === 'HEADROOM_EXPORT'
                && bindingSlot.projection_only === true
                && bindingSlot.executable === false
                && bindingSlot.commands_allowed === false
                && bindingSlot.hardware_effect === false
                && bindingSlot.energy_basis === 'stored_battery_energy_delta_before_discharge_loss_v1'
                && bindingSlot.duration_s === slotDurationS
                && finite(projectionEffectiveStartTs)
                && projectionEffectiveStartTs >= start && projectionEffectiveStartTs < end
                && finite(projectionEffectiveDurationS)
                && projectionEffectiveDurationS > 0 && projectionEffectiveDurationS <= slotDurationS
                && Math.abs(effectiveEndTs - end) <= 0.001
                && finite(bindingSlot.effective_window_start_ts)
                && finite(bindingSlot.effective_window_end_ts)
                && finite(bindingSlot.effective_window_duration_s)
                && bindingSlot.effective_window_start_ts <= projectionEffectiveStartTs
                && bindingSlot.effective_window_end_ts >= end
                && bindingSlot.effective_window_duration_s >= projectionEffectiveDurationS
                && finite(bindingSlot.projected_power_w) && bindingSlot.projected_power_w > 0
                && finite(bindingSlot.headroom_export_slot_energy_wh) && bindingSlot.headroom_export_slot_energy_wh > 0
                && energyBinding && typeof energyBinding === 'object'
                && JSON.stringify(energyBindingKeys) === JSON.stringify(expectedEnergyBindingKeys)
                && JSON.stringify(provenanceKeys) === JSON.stringify(expectedProvenanceKeys)
                && energyBinding.schema === 'direct_marketing_headroom_energy_binding_v1'
                && energyBinding.energy_basis === bindingSlot.energy_basis
                && energyBinding.axis_duration_s === slotDurationS
                && energyBinding.effective_start_ts === projectionEffectiveStartTs
                && energyBinding.effective_duration_s === projectionEffectiveDurationS
                && energyBinding.stored_delta_rate_w === bindingSlot.projected_power_w
                && energyBinding.requested_stored_delta_wh === bindingSlot.headroom_export_slot_energy_wh
                && energyNumericFields.every(key => finite(energyBinding[key]) && energyBinding[key] >= 0)
                && energyBinding.discharge_efficiency > 0 && energyBinding.discharge_efficiency <= 1
                && energyBinding.applied_stored_delta_wh <= energyBinding.requested_stored_delta_wh + 0.001
                && energyBinding.applied_ac_discharge_w <= energyBinding.hardware_discharge_limit_w + 0.001
                && energyBinding.applied_ac_discharge_w <= energyBinding.slot_energy_ac_discharge_limit_w + 0.001
                && energyBinding.applied_ac_discharge_w <= energyBinding.reserve_ac_discharge_limit_w + 0.001
                && limitingFactors && limitingFactors.length > 0
                && limitingFactors.every((factor, index) => allowedLimitingFactors.includes(factor)
                    && limitingFactors.indexOf(factor) === index)
                && boundingStatusValid
                && Math.abs(energyBinding.applied_ac_discharge_w - projectedW) <= 0.001
                && delegation === null
                && source.passive_binding === null
                && source.standard_projection_binding === null
                && provenance.action_source === 'direct_marketing.headroom_projection_plan'
                && provenance.candidate_effect === false
                && provenance.shadow_effect === false
                && source.battery_w <= 0
                && Math.abs(Math.abs(source.battery_w) - projectedW) <= 0.001
                && finite(source.hard_reserve_soc_pct)
                && source.soc_end_pct + 0.002 >= source.hard_reserve_soc_pct;
            if (!roleValid) return evidenceLimit('DIRECT_MARKETING_HEADROOM_PROJECTION_ROLE_INVALID');
            headroomProjectionIds.add(projectionId);
            projectionRole = true;
        }
        const selectedAction = action === 'PV_STORE' || action === 'ECONOMIC_EXPORT' || action === 'CHARGE_BLOCK_WAIT' || action === 'DV_CURVE_CHARGE';
        const passiveBinding = source.passive_binding;
        const passiveMetadataClear = ['action_id', 'window_id', 'segment_id', 'source_action', 'source_mode', 'pv_store_source_contract']
            .every(key => Object.prototype.hasOwnProperty.call(selection, key) && selection[key] === null);
        const passiveBindingValid = passiveBinding && typeof passiveBinding === 'object'
            && passiveBinding.schema === 'direct_marketing_passive_normal_binding_v1'
            && standardProjectionBinding === null;
        const transitionWithoutPassiveBinding = standardProjectionBindingValid
            && passiveBinding === null && (standardPassthrough || standardTransitionValid);
        const passiveRole = action === 'PASSIVE_NORMAL'
            && selection.selected === false && selection.executable === false && selection.commands_allowed === false
            && finite(selection.requested_w) && selection.requested_w === 0
            && passiveMetadataClear && delegation === null
            && (passiveBindingValid || transitionWithoutPassiveBinding);
        if ((selection.selected === true && delegation !== null)
            || (selectedRole && standardProjectionBinding !== null)
            || (!projectionRole && selectedAction && !selectedRole && !delegatedPvStore)
            || (!projectionRole && !selectedAction && !passiveRole)) {
            return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_ACTION_ROLE_INVALID');
        }
        if (action === 'PV_STORE' || action === 'DV_CURVE_CHARGE') {
            const dcOnly = delegatedPvStore || selection.pv_store_source_contract === 'E3DC_DC';
            const capW = delegatedPvStore ? Number(delegation.max_curve_charge_w) : Number(selection.requested_w);
            if (source.battery_w < -0.01
                || source.battery_w > source.residual_before_storage_w + 0.01
                || !Number.isFinite(capW) || capW <= 0 || source.battery_w > capW + 0.01
                || (dcOnly && (!finite(pv.e3dc_dc) || source.battery_w > pv.e3dc_dc + 0.01))) {
                return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_PV_STORE_PHYSICS_INVALID');
            }
        }
        if (action === 'ECONOMIC_EXPORT') {
            const requestedW = Number(selection.requested_w);
            if (!Number.isFinite(requestedW) || requestedW <= 0
                || source.battery_w > 0.01 || Math.abs(source.battery_w) > requestedW + 0.01) {
                return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_EXPORT_PHYSICS_INVALID');
            }
        }
        if (action === 'CHARGE_BLOCK_WAIT' && source.battery_w > 0.01) {
            return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_CHARGE_BLOCK_PHYSICS_INVALID');
        }
        const runtime = storageDispatchRuntimeForDisplay(data);
        const runtimeForSlot = runtime && runtime.slot_id === source.slot_id ? runtime : null;
        slots.push({
            slotId: source.slot_id,
            startTs: start,
            endTs: end,
            socStartPct: source.soc_start_pct,
            socEndPct: source.soc_end_pct,
            batteryW: source.battery_w,
            gridW: source.grid_w,
            pvW: {...pv},
            loadsW: {...loads},
            residualBeforeStorageW: source.residual_before_storage_w,
            residualAfterStorageW: source.residual_after_storage_w,
            action,
            plannedAllowed: selectedRole || delegatedPvStore,
            plannedRole: projectionRole ? 'projection' : (delegatedPvStore ? 'delegation' : (selectedRole ? 'selected' : 'passive')),
            plannedW: projectionRole ? null : (selectedRole ? Number(selection.requested_w) : (delegatedPvStore ? Number(delegation.max_curve_charge_w) : null)),
            projectedW: projectionRole ? projectedW : null,
            projectionEffectiveStartTs: projectionRole ? projectionEffectiveStartTs : null,
            projectionEffectiveDurationS: projectionRole ? projectionEffectiveDurationS : null,
            candidate: null,
            planned: {...selection},
            runtime: runtimeForSlot,
            effect: runtimeForSlot && Object.prototype.hasOwnProperty.call(runtimeForSlot, 'hardware_effect')
                ? {hardwareEffect: runtimeForSlot.hardware_effect}
                : null,
            reasonCode: source.reason_code || null,
            provenance: {...provenance}
        });
        previousEnd = end;
        previousSocEnd = source.soc_end_pct;
        previousSlotId = source.slot_id;
    }
    if (slots[0].startTs !== validFromTs || slots[slots.length - 1].endTs !== horizonEndTs) {
        return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_HORIZON_MISMATCH');
    }

    const contractSlotById = new Map(slots.map(slot => [slot.slotId, slot]));
    const publishedCurve = Array.isArray(data.storage_sim_curve) ? data.storage_sim_curve : [];
    for (const point of publishedCurve) {
        if (!point || typeof point.slot_id !== 'string') continue;
        const bound = contractSlotById.get(point.slot_id);
        if (bound && Number(point.ts) !== bound.startTs) return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_SLOT_BINDING_MISMATCH');
    }
    const publishedSlotIds = Array.isArray(data.storage_slot_id) ? data.storage_slot_id : [];
    const publishedTimestamps = Array.isArray(data.timestamps) ? data.timestamps : [];
    for (let index = 0; index < Math.min(publishedSlotIds.length, publishedTimestamps.length); index += 1) {
        const slotId = publishedSlotIds[index];
        if (typeof slotId !== 'string' || slotId === '') continue;
        const bound = contractSlotById.get(slotId);
        if (!bound || Number(publishedTimestamps[index]) !== bound.startTs) {
            return evidenceLimit('DIRECT_MARKETING_TRAJECTORY_SLOT_BINDING_MISMATCH');
        }
    }

    const soc = [{x: slots[0].startTs, y: slots[0].socStartPct}]
        .concat(slots.map(slot => ({x: slot.endTs, y: slot.socEndPct})));
    const fallbackBound = actionFallback.state === 'complete'
        && actionFallback.slots.length === slots.length
        && slots.every((slot, index) => actionFallback.slots[index].slotId === slot.slotId
            && actionFallback.slots[index].startTs === slot.startTs
            && actionFallback.slots[index].endTs === slot.endTs);
    return {
        active: true,
        state: 'complete',
        reasonCode: null,
        planId,
        meta: {...contract.meta},
        slots,
        series: {
            soc,
            pvStoreW: fallbackBound ? actionFallback.series.pvStoreW : slots.map(slot => slot.plannedAllowed && (slot.action === 'PV_STORE' || slot.action === 'DV_CURVE_CHARGE') ? Math.abs(slot.batteryW) : null),
            economicExportW: fallbackBound ? actionFallback.series.economicExportW : slots.map(slot => slot.plannedAllowed && slot.action === 'ECONOMIC_EXPORT' ? Math.abs(slot.batteryW) : null),
            headroomProjectionW: slots.map(slot => slot.plannedRole === 'projection' && slot.action === 'HEADROOM_EXPORT' ? slot.projectedW : null),
            chargeBlock: fallbackBound ? actionFallback.series.chargeBlock : slots.map(slot => slot.plannedAllowed && slot.action === 'CHARGE_BLOCK_WAIT' ? 1 : null)
        }
    };
}

function storageTrajectoryNumberOrNull(value) {
    if (value === null || value === undefined || typeof value === 'boolean') return null;
    if (typeof value === 'string' && value.trim() === '') return null;
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
}

function storageSimCurveStatusReason(status, planId, pointCount) {
    if (!status || typeof status !== 'object' || Array.isArray(status)) return null;
    if (status.schema_version !== 'storage_sim_curve_status_v1') {
        return 'STORAGE_SIM_CURVE_STATUS_INVALID';
    }
    const state = String(status.status || '').trim().toUpperCase();
    const reasonCode = String(status.reason_code || '').trim().toUpperCase();
    const statusPlanId = String(status.plan_id || '');
    if (!/^sha256:[0-9a-f]{64}$/.test(statusPlanId)) {
        if (['STORAGE_PLAN_MISSING', 'STORAGE_PLAN_STALE', 'CANONICAL_PLAN_INVALID'].includes(reasonCode)) {
            return reasonCode;
        }
        return 'STORAGE_SIM_CURVE_STATUS_PLAN_MISMATCH';
    }
    if (statusPlanId !== planId) {
        return 'STORAGE_SIM_CURVE_STATUS_PLAN_MISMATCH';
    }
    const slotCount = Number(status.slot_count);
    const validSocCount = Number(status.valid_soc_count);
    const displayDayStart = Number(status.display_day_start_ts_ms);
    if (!Number.isInteger(slotCount) || slotCount < 0
        || !Number.isInteger(validSocCount) || validSocCount < 0) {
        return 'STORAGE_SIM_CURVE_STATUS_INVALID';
    }
    if (state === 'READY') {
        const slotIds = Array.isArray(status.slot_ids) ? status.slot_ids : [];
        const slotStarts = Array.isArray(status.slot_start_ts_ms) ? status.slot_start_ts_ms : [];
        const slotAxisValid = slotIds.length === slotCount
            && slotStarts.length === slotCount
            && slotIds.every(slotId => /^sha256:[0-9a-f]{64}$/.test(String(slotId || '')))
            && new Set(slotIds).size === slotIds.length
            && slotStarts.every((ts, index) => Number.isFinite(Number(ts))
                && Number(ts) > 0
                && (index === 0 || Number(ts) > Number(slotStarts[index - 1])))
            && new Set(slotStarts.map(Number)).size === slotStarts.length;
        if (!Number.isSafeInteger(displayDayStart) || displayDayStart <= 0) {
            return 'STORAGE_SIM_CURVE_STATUS_DAY_INVALID';
        }
        if (!slotAxisValid) return 'STORAGE_SIM_CURVE_STATUS_AXIS_INVALID';
        if (validSocCount < 2 || pointCount !== validSocCount) {
            return 'STORAGE_SIM_CURVE_STATUS_COUNT_MISMATCH';
        }
        return null;
    }
    if (state === 'HIDDEN') return reasonCode || 'PROJECTION_HIDDEN_BY_EFFECTIVE_PLAN';
    return reasonCode || 'STORAGE_SIM_CURVE_UNAVAILABLE';
}

function storageBaseTrajectoryEvidence(rawBase, planId, status = null) {
    const evidenceLimit = reasonCode => ({state: 'evidence_limit', reasonCode, soc: []});
    const statusReason = storageSimCurveStatusReason(
        status,
        planId,
        Array.isArray(rawBase) ? rawBase.length : 0
    );
    if (statusReason) return evidenceLimit(statusReason);
    if (!Array.isArray(rawBase) || rawBase.length === 0) {
        return evidenceLimit('STORAGE_BASE_FORECAST_MISSING');
    }
    if (rawBase.length < 2) {
        return evidenceLimit('STORAGE_BASE_FORECAST_TOO_SHORT');
    }
    if (rawBase.some(point => !point || typeof point !== 'object')) {
        return evidenceLimit('STORAGE_BASE_POINT_INVALID');
    }
    if (rawBase.some(point => typeof point.plan_id !== 'string' || point.plan_id.trim() === '')) {
        return evidenceLimit('STORAGE_BASE_PLAN_BINDING_MISSING');
    }
    if (rawBase.some(point => !/^sha256:[0-9a-f]{64}$/.test(point.plan_id))) {
        return evidenceLimit('STORAGE_BASE_PLAN_BINDING_INVALID');
    }
    if (rawBase.some(point => point.plan_id !== planId)) {
        return evidenceLimit('STORAGE_BASE_PLAN_MISMATCH');
    }
    if (rawBase.some(point => typeof point.slot_id !== 'string' || point.slot_id.trim() === '')) {
        return evidenceLimit('STORAGE_BASE_SLOT_BINDING_MISSING');
    }
    if (rawBase.some(point => !/^sha256:[0-9a-f]{64}$/.test(point.slot_id))) {
        return evidenceLimit('STORAGE_BASE_SLOT_BINDING_INVALID');
    }
    if (status && rawBase.some(point => !['canonical_projection', 'legacy_plan_bound'].includes(point.projection_source))) {
        return evidenceLimit('STORAGE_BASE_SOURCE_BINDING_INVALID');
    }
    if (rawBase.some(point => {
        const ts = storageTrajectoryNumberOrNull(point.ts);
        return ts === null || ts <= 0;
    })) {
        return evidenceLimit('STORAGE_BASE_TIMESTAMP_INVALID');
    }
    if (rawBase.some(point => {
        const soc = storageTrajectoryNumberOrNull(point.soc);
        return soc === null || soc < 0 || soc > 100;
    })) {
        return evidenceLimit('STORAGE_BASE_SOC_INVALID');
    }
    const sourceTimestamps = rawBase.map(point => storageTrajectoryNumberOrNull(point.ts));
    if (sourceTimestamps.some((ts, index) => index > 0 && ts <= sourceTimestamps[index - 1])) {
        return evidenceLimit('STORAGE_BASE_SLOT_BINDING_INVALID');
    }
    if (status) {
        const slotAxis = new Map(status.slot_ids.map((slotId, index) => [
            slotId,
            Number(status.slot_start_ts_ms[index])
        ]));
        if (rawBase.some(point => !slotAxis.has(point.slot_id)
            || Number(point.ts) !== slotAxis.get(point.slot_id))) {
            return evidenceLimit('STORAGE_BASE_SLOT_BINDING_INVALID');
        }
    }
    const normalized = rawBase.map(point => ({
        ts: storageTrajectoryNumberOrNull(point.ts),
        soc: storageTrajectoryNumberOrNull(point.soc),
        slotId: point.slot_id.trim()
    })).sort((a, b) => a.ts - b.ts);
    if (new Set(normalized.map(point => point.slotId)).size !== normalized.length
        || new Set(normalized.map(point => point.ts)).size !== normalized.length) {
        return evidenceLimit('STORAGE_BASE_SLOT_BINDING_INVALID');
    }
    return {
        state: 'complete',
        reasonCode: null,
        soc: storageSimulationCurvePoints(rawBase).map(point => ({ts: point.ts, soc: point.soc, slotId: point.slot_id}))
    };
}

function storageTrajectoryViewModel(data = {}) {
    const meta = data && data.storage_plan_meta && typeof data.storage_plan_meta === 'object'
        ? data.storage_plan_meta
        : {};
    const planId = typeof meta.plan_id === 'string' ? meta.plan_id : '';
    const rawBase = Array.isArray(data && data.storage_sim_curve) ? data.storage_sim_curve : [];
    const status = data && data.storage_sim_curve_status && typeof data.storage_sim_curve_status === 'object'
        ? data.storage_sim_curve_status
        : (meta.storage_sim_curve_status && typeof meta.storage_sim_curve_status === 'object'
            ? meta.storage_sim_curve_status
            : null);
    return {
        planId,
        base: storageBaseTrajectoryEvidence(rawBase, planId, status),
        directMarketing: directMarketingTrajectoryViewModel(data)
    };
}

function directMarketingTrajectorySeriesForTimestamps(data, timestamps) {
    const view = directMarketingTrajectoryViewModel(data);
    const empty = () => Array.isArray(timestamps) ? timestamps.map(() => null) : [];
    if (!['complete', 'actions_only'].includes(view.state) || !Array.isArray(timestamps)) {
        return {view, soc: empty(), pvStoreW: empty(), economicExportW: empty(), headroomProjectionW: empty(), chargeBlock: empty()};
    }
    const slotIndexAt = ts => view.slots.findIndex(slot => slot.startTs <= ts && ts < slot.endTs);
    const mapped = timestamps.map(rawTs => {
        const ts = Number(rawTs);
        if (!Number.isFinite(ts)) return null;
        const slotIndex = slotIndexAt(ts);
        if (slotIndex < 0) return null;
        const slot = view.slots[slotIndex];
        return {
            slot,
            soc: view.state === 'complete' ? slot.socStartPct : null,
            pvStoreW: view.series.pvStoreW[slotIndex] ?? null,
            economicExportW: view.series.economicExportW[slotIndex] ?? null,
            headroomProjectionW: slot.plannedRole === 'projection'
                && Number.isFinite(slot.projectionEffectiveStartTs)
                && Number.isFinite(slot.projectionEffectiveDurationS)
                && ts >= slot.projectionEffectiveStartTs
                && ts < slot.projectionEffectiveStartTs + slot.projectionEffectiveDurationS * 1000
                    ? (view.series.headroomProjectionW[slotIndex] ?? null)
                    : null,
            chargeBlock: view.series.chargeBlock[slotIndex] ?? null
        };
    });
    return {
        view,
        soc: mapped.map(point => point ? point.soc : null),
        pvStoreW: mapped.map(point => point ? point.pvStoreW : null),
        economicExportW: mapped.map(point => point ? point.economicExportW : null),
        headroomProjectionW: mapped.map(point => point ? point.headroomProjectionW : null),
        chargeBlock: mapped.map(point => point ? point.chargeBlock : null)
    };
}

function storageTargetCurveForDisplay(targetCurve, curveAnchors) {
    const normalize = points => {
        if (!Array.isArray(points)) return [];
        const byTimestamp = new Map();
        points.forEach(point => {
            if (!point || typeof point !== 'object') return;
            const ts = Number(point.ts);
            const soc = Number(point.soc ?? point.target_soc);
            if (!Number.isFinite(ts) || !Number.isFinite(soc)) return;
            byTimestamp.set(ts, {
                ts,
                soc: Math.max(0, Math.min(100, soc))
            });
        });
        return Array.from(byTimestamp.values()).sort((a, b) => a.ts - b.ts);
    };

    const canonical = normalize(targetCurve);
    if (canonical.length >= 2) {
        return {points: canonical, source: 'target_curve'};
    }

    // Der kanonische Plan kann während einer gemischten Updategeneration
    // bereits gültige, eingefrorene Stundenanker liefern, obwohl die
    // slotweise Zielprojektion noch fehlt. Da die Sollkurve per Vertrag
    // zwischen genau diesen Ankern interpoliert wird, ist das keine
    // erfundene Prognose, sondern eine verlustfreie Anzeige-Rückfallebene.
    const anchors = normalize(curveAnchors);
    if (anchors.length >= 2) {
        return {points: anchors, source: 'curve_anchors_fallback'};
    }

    return {
        points: canonical,
        source: canonical.length ? 'single_target_point' : 'missing'
    };
}

function storageBoundTargetCurve(data = {}) {
    // Der Sollpfad ist ein eigener Planbestand. Seine Anzeige benötigt keine
    // SoC-Prognose, aber eine eigene vollständige Plan- und Tagesbindung.
    const empty = () => ({points: [], source: 'missing'});
    const numberOrNull = value => ['number', 'string'].includes(typeof value)
        ? storageTrajectoryNumberOrNull(value) : null;
    const meta = data.storage_plan_meta;
    const status = data.storage_sim_curve_status ?? meta?.storage_sim_curve_status;
    const reason = typeof status?.reason_code === 'string'
        ? status.reason_code.trim().toUpperCase() : '';
    // Der Server kann den gesamten Plan auch ohne neue Metadaten verwerfen.
    // Gespeicherte Sollpunkte dürfen diese Meldung nicht überstimmen.
    if (['STORAGE_PLAN_STALE', 'STORAGE_PLAN_MISSING', 'CANONICAL_PLAN_INVALID',
        'CANONICAL_SLOT_AXIS_INVALID', 'PROJECTION_HIDDEN_BY_EFFECTIVE_PLAN'].includes(reason)
        || String(status?.status || '').toUpperCase() === 'HIDDEN') return empty();
    if (!meta || meta.schema_version !== 'storage_dispatch_plan_v1'
        || !/^sha256:[0-9a-f]{64}$/.test(String(meta.plan_id || ''))
        || meta.target_projection_authorized !== true
        || meta.clear_classical_curves === true
        || meta.effective_storage_plan?.clear_classical_curves === true
        || data.effective_storage_plan?.clear_classical_curves === true
        || data.storage_plan_stale === true || meta.stale === true || meta.fresh === false) return empty();
    const dayStart = numberOrNull(meta.display_day_start);
    const dayEnd = numberOrNull(meta.display_day_end);
    if (!Number.isSafeInteger(dayStart) || !Number.isSafeInteger(dayEnd)
        || dayStart <= 0 || dayEnd <= dayStart) return empty();
    for (const [key, source, slotBound] of [
        ['storage_target_curve', 'canonical_target_projection', true],
        ['storage_curve_anchors', 'canonical_target_anchor', false]
    ]) {
        const raw = data[key];
        if (!Array.isArray(raw) || raw.length < 2) continue;
        const points = [];
        const slots = new Set();
        let valid = true;
        for (const point of raw) {
            const ts = numberOrNull(point?.ts);
            const soc = numberOrNull(point?.soc);
            if (!point || point.plan_id !== meta.plan_id || point.projection_source !== source
                || !Number.isSafeInteger(ts) || ts < dayStart || ts >= dayEnd
                || (points.length && ts <= points[points.length - 1].ts)
                || soc === null || soc < 0 || soc > 100
                || (slotBound && (!/^sha256:[0-9a-f]{64}$/.test(String(point.slot_id || ''))
                    || slots.has(point.slot_id)))) {
                valid = false;
                break;
            }
            if (slotBound) slots.add(point.slot_id);
            points.push({ts, soc});
        }
        if (valid) return {points, source: key};
    }
    return empty();
}

function storageCurveBundleAssessment(data, planId) {
    const status = data && data.storage_sim_curve_status && typeof data.storage_sim_curve_status === 'object'
        ? data.storage_sim_curve_status
        : (data && data.storage_plan_meta?.storage_sim_curve_status
            && typeof data.storage_plan_meta.storage_sim_curve_status === 'object'
            ? data.storage_plan_meta.storage_sim_curve_status
            : null);
    const hidden = data && data.storage_plan_meta?.clear_classical_curves === true;
    if (hidden && status && status.plan_id === planId
        && String(status.status || '').toUpperCase() === 'HIDDEN') {
        return {complete: true, hidden: true, status};
    }
    const curve = Array.isArray(data && data.storage_sim_curve)
        ? data.storage_sim_curve
        : [];
    // Übergangskompatibilität: Ein Browser kann nach Update oder Rollback
    // kurz neues JavaScript mit einer älteren, aber vollständig plan- und
    // slotgebundenen Antwort kombinieren. Ohne den neuen Statusvertrag darf
    // diese belegte Alt-Kurve weiter angezeigt werden; Zielkurven werden
    // dabei weder ergänzt noch als SoC-Prognose umgedeutet.
    if (!status) {
        const legacySlotIds = curve.map(point => point && point.slot_id);
        const legacyTimestamps = curve.map(point => storageTrajectoryNumberOrNull(point && point.ts));
        const legacyComplete = /^sha256:[0-9a-f]{64}$/.test(planId)
            && curve.length >= 2
            && new Set(legacySlotIds).size === curve.length
            && new Set(legacyTimestamps).size === curve.length
            && legacyTimestamps.every((ts, index) => Number.isFinite(ts)
                && ts > 0
                && (index === 0 || ts > legacyTimestamps[index - 1]))
            && curve.every(point => {
                if (!point || typeof point !== 'object'
                    || point.plan_id !== planId
                    || !/^sha256:[0-9a-f]{64}$/.test(String(point.slot_id || ''))) {
                    return false;
                }
                const soc = storageTrajectoryNumberOrNull(point.soc);
                return soc !== null && soc >= 0 && soc <= 100;
            });
        return {
            complete: legacyComplete,
            hidden: false,
            status: null,
            reasonCode: legacyComplete ? null : 'PENDING_PLAN_SYNC'
        };
    }
    const statusReason = storageSimCurveStatusReason(status, planId, curve.length);
    const slotAxis = status && Array.isArray(status.slot_ids) && Array.isArray(status.slot_start_ts_ms)
        ? new Map(status.slot_ids.map((slotId, index) => [slotId, Number(status.slot_start_ts_ms[index])]))
        : new Map();
    const slotIds = curve.map(point => point && point.slot_id);
    const timestamps = curve.map(point => storageTrajectoryNumberOrNull(point && point.ts));
    const pointsBound = curve.length >= 2
        && new Set(slotIds).size === curve.length
        && new Set(timestamps).size === curve.length
        && timestamps.every((ts, index) => index === 0 || ts > timestamps[index - 1])
        && curve.every(point => (
        point && typeof point === 'object'
        && point.plan_id === planId
        && /^sha256:[0-9a-f]{64}$/.test(String(point.slot_id || ''))
        && storageTrajectoryNumberOrNull(point.ts) !== null
        && storageTrajectoryNumberOrNull(point.soc) !== null
        && storageTrajectoryNumberOrNull(point.soc) >= 0
        && storageTrajectoryNumberOrNull(point.soc) <= 100
        && slotAxis.has(point.slot_id)
        && Number(point.ts) === slotAxis.get(point.slot_id)
        && ['canonical_projection', 'legacy_plan_bound'].includes(point.projection_source)
    ));
    return {
        complete: statusReason === null && pointsBound,
        hidden: false,
        status,
        reasonCode: statusReason || 'PENDING_PLAN_SYNC'
    };
}

// Die geprüfte Marktprojektion bleibt eine eigene Anzeigequelle.
function marketSocDisplay(data = {}, nowMs = Date.now()) {
    const t = data.market_soc_trajectory;
    const fail = reason => ({complete: false, reasonCode: reason, points: [], windows: []});
    if (data.direct_marketing_enabled === true || t?.reason_code === 'dv_active'
        || data.direct_marketing?.enabled === true || data.direct_marketing?.active === true) return fail('dv_active');
    if (!t || t.complete !== true) return fail(t?.reason_code || 'market_plan_unavailable');
    const finite = value => typeof value === 'number' && Number.isFinite(value);
    if (t.schema_version !== 'market_soc_trajectory_v1'
        || !/^sha256:[a-f0-9]{64}$/.test(t.plan_id || '')
        || t.plan_id !== data.storage_plan_meta?.plan_id) return fail('market_plan_binding_invalid');
    const done = Array.isArray(t.selected_actions)
        ? t.selected_actions.find(a => a?.origin === 'grid_done_hold') : null;
    const doneActive = done && finite(done.end_ts_ms) && nowMs < done.end_ts_ms;
    if (doneActive && (!finite(t.grid_done_hold_fresh_until_ts_ms)
        || nowMs > t.grid_done_hold_fresh_until_ts_ms)) return fail('no_market_actions');
    const validUntil = doneActive && finite(t.grid_done_hold_refresh_until_ts_ms)
        ? t.grid_done_hold_refresh_until_ts_ms : t.valid_until_ts_ms;
    if (!finite(t.valid_from_ts_ms) || !finite(validUntil)
        || nowMs < t.valid_from_ts_ms || nowMs >= validUntil) return fail('market_plan_expired');
    const sample = t.live_soc_check?.source_ts_ms;
    // Zeitstempel aus der Zukunft prüft der Server mit seiner eigenen Uhr. Die Browseruhr darf um einige Sekunden
    // nachgehen; hier zählt nur, ob die Bestätigung älter als fünf Minuten ist.
    if (!finite(sample) || nowMs - sample > 300000) return fail('live_soc_stale');
    if (!Array.isArray(t.slots) || !t.slots.length) return fail('market_projection_input_invalid');
    const catalog = data.market_plan?.phase_catalog;
    if (!catalog || typeof catalog !== 'object' || Array.isArray(catalog)) return fail('market_plan_binding_invalid');
    const selected = Array.isArray(t.selected_actions) ? t.selected_actions : [];
    const points = [];
    let previous = null;
    for (const slot of t.slots) {
        if (!slot || ![slot.start_ts_ms, slot.end_ts_ms, slot.soc_start_pct, slot.soc_end_pct].every(finite)
            || slot.end_ts_ms <= slot.start_ts_ms || slot.soc_start_pct < 0 || slot.soc_start_pct > 100
            || slot.soc_end_pct < 0 || slot.soc_end_pct > 100) return fail('market_projection_input_invalid');
        // Eine Lücke erhält einen Nullpunkt; weder Chart noch SVG verbindet sie.
        if (previous && (previous.end_ts_ms !== slot.start_ts_ms
            || previous.soc_end_pct !== slot.soc_start_pct)) {
            points.push({x: (previous.end_ts_ms + slot.start_ts_ms) / 2, y: null});
        }
        const phase = slot.phase || selected.find(action => action.start_ts_ms <= slot.start_ts_ms
            && slot.start_ts_ms < action.end_ts_ms)?.phase;
        const displayLabel = catalog[phase]?.label || '';
        points.push({x: slot.start_ts_ms, y: slot.soc_start_pct, action: slot.action, origin: slot.origin, displayLabel});
        points.push({x: slot.end_ts_ms, y: slot.soc_end_pct, action: slot.action, origin: slot.origin, displayLabel});
        previous = slot;
    }
    const windows = [];
    selected.filter(action =>
        action && catalog[action.phase]?.display && catalog[action.phase].action === action.action
        && finite(action.start_ts_ms) && finite(action.end_ts_ms) && action.end_ts_ms > action.start_ts_ms)
        .map(action => ({...action, displayLabel: catalog[action.phase].label}))
        .sort((a, b) => a.start_ts_ms - b.start_ts_ms)
        .forEach(action => {
            // Der Plan liefert je Viertelstunde eine Aktion; angrenzende Fenster derselben Art
            // erscheinen wie beim Nachladen als ein Block.
            const last = windows[windows.length - 1];
            if (last && last.action === action.action && last.displayLabel === action.displayLabel
                && (last.origin === 'grid_done_hold') === (action.origin === 'grid_done_hold')
                && action.start_ts_ms <= last.end_ts_ms) {
                last.end_ts_ms = Math.max(last.end_ts_ms, action.end_ts_ms);
            } else {
                windows.push(action);
            }
        });
    return {complete: true, reasonCode: null, planId: t.plan_id, points, windows,
        expiresAt: Math.min(validUntil, sample + 300001, doneActive
            ? Math.min(done.end_ts_ms, t.grid_done_hold_fresh_until_ts_ms + 1) : Infinity)};
}

// Eine Live-Entwertung sperrt nur die Marktanzeige bereits laufender Abrufe.
// Leistung nur aus der bestätigten Marktlinie, ohne zweite Speicherbilanz.
function marketFlowSeries(data, timestamps, historyLength = 0) {
    if (!marketSocDisplay(data).complete) return [];
    const trajectory = data.market_soc_trajectory;
    const finite = value => typeof value === 'number' && Number.isFinite(value);
    return timestamps.map((timestamp, index) => {
        if (index < historyLength || !finite(timestamp)) return null;
        const left = Math.max(timestamp, trajectory.integration_start_ts_ms);
        const right = Math.min(timestamp + 900000, trajectory.horizon_end_ts_ms);
        if (!(right > left)) return null;
        let duration = 0, battery = 0, grid = 0;
        for (const slot of trajectory.slots) {
            const overlap = Math.min(right, slot.end_ts_ms) - Math.max(left, slot.start_ts_ms);
            if (overlap <= 0) continue;
            if (!finite(slot.power_w) || !finite(slot.grid_w)) return null;
            duration += overlap;
            battery += slot.power_w * overlap;
            grid += slot.grid_w * overlap;
        }
        return duration > 0 ? {battery: battery / duration, grid: grid / duration} : null;
    });
}

function applyMarketFlowSeries(datasets, flows, battery, grid, mapFlip, dashFor) {
    for (const [label, key, standard] of [['Batterie', 'battery', battery], ['Netz', 'grid', grid]]) {
        const dataset = datasets.find(item => item.label === label);
        if (!dataset || !flows.some(value => value !== null)) continue;
        const raw = standard.map((value, index) => flows[index] === null || !flows[index] ? value : flows[index][key]);
        dataset.flowRaw = raw;
        dataset.data = mapFlip(raw);
        dataset.segment = {...dataset.segment, borderDash: dashFor(raw)};
    }
}

function marketSocRequestData(data, requestEpoch) {
    const live = window._storageLiveData || {};
    // Auch ein neuer Abruf kann eine ältere, in sich gültige Revision liefern.
    const olderPlan = Date.parse(data?.storage_plan_meta?.generated_at)
        < Date.parse(live.storage_plan_meta?.generated_at);
    if (requestEpoch === (window._storageMarketEpoch || 0) && !olderPlan) return data;
    const liveView = marketSocDisplay(live);
    // Eine überholte Antwort übernimmt Grund und Kennzeichnung der Entwertung aus dem Zwischenspeicher.
    return {...data, market_soc_trajectory: {complete: false,
        reason_code: liveView.reasonCode || 'market_plan_binding_invalid',
        plan_refresh_pending: live.market_soc_trajectory?.plan_refresh_pending === true}};
}

function marketSocHint(data = {}) {
    const view = marketSocDisplay(data);
    const reason = view.reasonCode || '';
    if (reason === 'dv_active') return '';
    let hint = '';
    if (!view.complete) {
        if (/expired|stale/.test(reason)) {
            hint = /expired/.test(reason) && (data.storage_projection_status?.plan_refresh_pending === true
                    || data.market_soc_trajectory?.plan_refresh_pending === true)
                ? 'Plan wird aktualisiert'
                : 'Marktplan veraltet';
        }
        else if (reason === 'live_soc_mismatch') hint = 'Ist-Ladestand weicht vom Plan ab';
        else if (reason.startsWith('live_soc_')) hint = 'Aktueller Ladestand für den Marktplan nicht verfügbar';
        else if (reason === 'storage_override_active') hint = 'Sturm- bzw. Preisschutz übersteuert den Marktplan';
        else if (reason === 'no_market_actions') hint = 'Keine Marktaktionen festgelegt';
        else hint = 'Marktplan nicht verfügbar';
    } else if (view.windows.some(a => a.origin === 'grid_done_hold' && a.end_ts_ms > Date.now())) {
        const done = view.windows.find(a => a.origin === 'grid_done_hold' && a.end_ts_ms > Date.now());
        const end = new Date(done.end_ts_ms).toLocaleTimeString('de-DE',
            {timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit'});
        hint = `Speicher nach dem Nachladen gehalten bis ${end}`;
    } else if (data.market_plan?.active_contract === null) {
        const hold = view.windows.find(action => action.origin === 'hold_horizon'
            && action.action === 'hold_economic');
        if (hold && hold.start_ts_ms > data.market_soc_trajectory.integration_start_ts_ms) {
            const start = new Date(hold.start_ts_ms).toLocaleTimeString('de-DE',
                {timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit'});
            // Liegt der Beginn nicht heute, steht der Tag dabei; sonst liest sich die Uhrzeit wie eine vergangene.
            const dayKey = ms => new Date(ms).toLocaleDateString('de-DE', {timeZone: 'Europe/Berlin'});
            const day = dayKey(hold.start_ts_ms) === dayKey(Date.now()) ? ''
                : dayKey(hold.start_ts_ms) === dayKey(Date.now() + 86400000) ? 'morgen '
                : new Date(hold.start_ts_ms).toLocaleDateString('de-DE',
                    {timeZone: 'Europe/Berlin', weekday: 'short', day: '2-digit', month: '2-digit'}) + ' ';
            hint = `Speicher halten ab ${day}etwa ${start} für teurere Stunden`;
        } else if (view.windows.some(a => a.origin === 'grid_done_hold')
            && !view.windows.some(a => a.end_ts_ms > Date.now())) {
            hint = 'Keine Marktaktionen festgelegt';
        }
    }
    const candidate = data.storage_plan_meta?.market_plan?.grid_charge_candidate
        || data.market_plan?.grid_charge_candidate;
    if (candidate && typeof candidate === 'object') {
        hint += (hint ? '. ' : '') + 'Weiteres Nachladen möglich, noch nicht festgelegt';
    }
    return hint;
}

function marketSocTooltip(ctx) {
    if (!ctx.dataset?.marketSoc && !ctx.dataset?.marketWindow) return null;
    const point = ctx.raw || {};
    const action = point.displayLabel || '';
    if (ctx.dataset.marketWindow) return action;
    // Kurze Zeilen bleiben auch in schmalen Diagrammen lesbar.
    const lines = [`SoC-Prognose mit Marktplan: ${Number(point.y).toFixed(1)} %`, 'Geplant, wird jede Viertelstunde neu bestätigt', ...(action ? [action] : [])];
    if (point.action === 'grid_charge') {
        lines.push('Nachts startet der Akku aus der Ruhe.',
            'Volle Ladeleistung nach einigen Minuten.',
            'Mit PV sofort volle Ladeleistung.');
    }
    return lines;
}

function marketSocTooltipTitle(items, fallback) {
    const point = items?.find(item => item.dataset?.marketSoc || item.dataset?.marketWindow)?.raw;
    return point && Number.isFinite(point.x)
        ? new Date(point.x).toLocaleString('de-DE', {timeZone: 'Europe/Berlin', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit'})
        : fallback(items);
}

function marketPlanningEndPixel(chart) {
    const index = chart.data.datasets.findIndex(dataset => dataset.marketSoc);
    if (index < 0 || !chart.isDatasetVisible(index) || !chart.chartArea || !chart.scales.x) return null;
    const end = chart.data.datasets[index].marketPlanningEndTsMs;
    const scale = chart.scales.x;
    if (typeof end !== 'number' || !Number.isFinite(end) || end < scale.min || end > scale.max) return null;
    const pixel = scale.getPixelForValue(end);
    return Number.isFinite(pixel) && pixel >= chart.chartArea.left && pixel <= chart.chartArea.right ? pixel : null;
}

const storageMarketWindowsPlugin = {
    id: 'storageMarketWindows',
    afterDatasetsDraw(chart) {
        const pixel = marketPlanningEndPixel(chart);
        if (pixel === null) {
            if (chart.$marketPlanningTitle && chart.canvas) chart.canvas.title = '';
            chart.$marketPlanningTitle = false;
            return;
        }
        const {ctx, chartArea: area} = chart;
        const dark = document.documentElement?.getAttribute?.('data-bs-theme') === 'dark';
        ctx.save();
        ctx.strokeStyle = dark ? '#adb5bd' : '#626b73';
        ctx.fillStyle = ctx.strokeStyle;
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(pixel, area.top);
        ctx.lineTo(pixel, area.bottom);
        ctx.stroke();
        ctx.font = '11px sans-serif';
        const label = 'Planungsende';
        const width = ctx.measureText(label).width;
        const left = Math.max(area.left, Math.min(pixel + 5, area.right - width));
        ctx.fillText(label, left, area.top + 12);
        ctx.restore();
    },
    afterEvent(chart, args) {
        if (!chart.canvas) return;
        const pixel = marketPlanningEndPixel(chart), event = args.event;
        const near = pixel !== null && event.type !== 'mouseout' && Math.abs(event.x - pixel) <= 8
            && event.y >= chart.chartArea.top && event.y <= chart.chartArea.bottom;
        if (near) {
            chart.canvas.title = 'Planungsende: Ladefenster, die danach enden, plant E3DC-Control erst ein, wenn sie im Planungszeitraum liegen.';
            chart.$marketPlanningTitle = true;
        } else if (chart.$marketPlanningTitle) {
            chart.canvas.title = '';
            chart.$marketPlanningTitle = false;
        }
    },
    beforeDatasetsDraw(chart) {
        const area = chart.chartArea;
        if (!area || !chart.scales.x) return;
        chart.ctx.save();
        chart.ctx.beginPath();
        chart.ctx.rect(area.left, area.top, area.right - area.left, area.bottom - area.top);
        chart.ctx.clip();
        chart.data.datasets.forEach((dataset, index) => {
            if (!dataset.marketWindow || !chart.isDatasetVisible(index)) return;
            chart.ctx.fillStyle = dataset.backgroundColor;
            chart.ctx.strokeStyle = dataset.borderColor;
            chart.ctx.lineWidth = 1;
            // Je Fenster ein Punktpaar (Beginn, Ende); ein Datensatz trägt alle Fenster einer Art.
            for (let i = 0; i + 1 < dataset.data.length; i += 2) {
                const left = chart.scales.x.getPixelForValue(dataset.data[i].x);
                const right = chart.scales.x.getPixelForValue(dataset.data[i + 1].x);
                chart.ctx.fillRect(left, area.top, right - left, area.bottom - area.top);
                // Feine Grenzlinien halten das Fenster auch auf dunklem Grund sichtbar.
                chart.ctx.beginPath();
                chart.ctx.moveTo(left, area.top);
                chart.ctx.lineTo(left, area.bottom);
                chart.ctx.moveTo(right, area.top);
                chart.ctx.lineTo(right, area.bottom);
                chart.ctx.stroke();
            }
        });
        chart.ctx.restore();
    }
};

function appendMarketSocDatasets(datasets, data, timestamps, yAxisID = 'y1', historyLength = 0, planningEndTsMs = null) {
    const view = marketSocDisplay(data);
    if (!view.complete) return view;
    if (!timestamps.length || !timestamps.every(ts => typeof ts === 'number' && Number.isFinite(ts))) {
        return {complete: false, reasonCode: 'market_projection_input_invalid'};
    }
    const baseline = datasets.find(dataset => /^Standard-SoC-Prognose|^SoC-Planung/.test(dataset.label));
    if (baseline) {
        // Messhistorie bleibt in der bisherigen Reihe; der Vergleich beginnt am Plan.
        if (historyLength) datasets.push({...baseline, label: 'SoC-Historie (Messwerte) (%)',
            data: baseline.data.map((value, index) => index < historyLength ? value : null)});
        baseline.label = 'Standard-SoC-Prognose ohne Halten und Nachladen, bis zur Reserve (%)';
        baseline.data = baseline.data.map((value, index) => index < historyLength ? null : value);
        baseline.borderDash = [4, 4]; baseline.borderWidth = 1; baseline.segment = undefined;
    }
    const from = timestamps[0], until = timestamps[timestamps.length - 1];
    // Die Marktlinie endet sichtbar mit der übrigen Prognose, auch wenn der Plan weiter reicht.
    // Die Datenpunkte bleiben vollständig; die Achse begrenzt ausschließlich den sichtbaren Bereich.
    view.chartEnd = until;
    datasets.push({label: 'SoC-Prognose mit Marktplan (%)', data: view.points,
        marketSoc: true, marketPlanningEndTsMs: planningEndTsMs, borderColor: '#20c997', borderWidth: 2.5, pointRadius: 0,
        tension: 0, spanGaps: false, fill: false, yAxisID, order: 3});
    // Ein Datensatz je Fensterart, damit die Legende jede Art nur einmal nennt.
    const windowSets = new Map();
    const darkTheme = typeof document !== 'undefined' && document.documentElement?.getAttribute?.('data-bs-theme') === 'dark';
    view.windows.forEach(action => {
        const left = Math.max(from, action.start_ts_ms);
        const right = Math.min(until, action.end_ts_ms);
        if (left >= right) return;
        const label = action.displayLabel;
        if (!windowSets.has(label)) {
            const hold = action.action === 'hold_economic';
            windowSets.set(label, {label, marketWindow: true, data: [],
                backgroundColor: hold ? (darkTheme ? 'rgba(245,158,11,0.24)' : 'rgba(245,158,11,0.16)')
                    : (darkTheme ? 'rgba(96,165,250,0.28)' : 'rgba(59,130,246,0.16)'),
                borderColor: hold ? '#f59e0b' : (darkTheme ? '#60a5fa' : '#3b82f6'), showLine: false, pointRadius: 0,
                pointHitRadius: 0, borderWidth: 0, yAxisID, order: 20});
            datasets.push(windowSets.get(label));
        }
        windowSets.get(label).data.push({x: action.start_ts_ms, y: 0, action: action.action, origin: action.origin, displayLabel: label},
            {x: action.end_ts_ms, y: 100, action: action.action, origin: action.origin, displayLabel: label});
    });
    datasets.forEach(dataset => {
        dataset.data = dataset.data.map((value, index) => value && typeof value === 'object'
            ? value : {x: timestamps[index], y: value});
    });
    if (typeof Chart !== 'undefined' && Chart.register) Chart.register(storageMarketWindowsPlugin);
    return view;
}

function marketSocXScale(view, timestamps, fallback) {
    if (!view.complete) return fallback;
    const points = view.points.filter(point => point.y !== null);
    return {type: 'linear', offset: false, min: timestamps[0],
        max: view.chartEnd ?? Math.max(timestamps[timestamps.length - 1], points[points.length - 1].x),
        grid: {color: fallback.grid?.color}, ticks: {color: fallback.ticks?.color,
            maxTicksLimit: 8, callback: value => new Date(value).toLocaleString('de-DE',
                {timeZone: 'Europe/Berlin', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit'})}};
}

// Zielladen einer beobachteten openWB (experimentell, Standard aus): eigene Fensterart in der
// Prognose, nur Anzeige. Quelle ist allein der frische Live-Hinweis aus get_live_json.php; ohne
// gültigen Plan erscheint nichts. Die einzelnen Ladezeiten bestimmt weiter die openWB.
const OPENWB_PLAN_TOOLTIP = 'Geplant von der openWB. E3DC-Control liest nur den Plan; wann die openWB innerhalb des Zeitraums lädt, zeigt sie in ihrer Statusmeldung.';

// Stufe 0 ist der volle Text; die Stufen 1 bis 4 sind kürzere Fassungen für schmale Diagramme
// (Handy), in denen Zielzeit und Ziel immer vollständig bleiben.
function openwbScheduledPlanText(plan, wb, nowMs, level = 0) {
    const deadlineMs = plan.deadline_ts * 1000;
    const options = {timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'};
    if (deadlineMs - nowMs >= 86400000) options.weekday = 'short';
    const clock = new Intl.DateTimeFormat('de-DE', options).format(new Date(deadlineMs));
    const target = typeof plan.target_soc === 'number'
        ? `${Math.round(plan.target_soc)} %`
        : `${(Math.round(plan.target_wh / 100) / 10).toLocaleString('de-DE')} kWh`;
    if (level >= 4) return `${clock} · ${target}`;
    if (level === 3) return `Ziel ${clock} · ${target}`;
    let text = `Zielladen bis ${clock} auf ${target}`;
    if (level === 0) text = `${wb === 2 ? 'Auto an Wallbox 2' : 'Auto'}: ${text}`;
    if (level <= 1 && plan.price_based === true) text += ' (nach Strompreis)';
    if (level === 0 && plan.plans_active > 1) text += ` · 1 von ${plan.plans_active} Plänen`;
    return text;
}

function openwbScheduledPlanWindows(live, nowMs) {
    const windows = [];
    if (!live || typeof live !== 'object' || !Number.isFinite(nowMs)) return windows;
    const finite = value => typeof value === 'number' && Number.isFinite(value);
    for (const [wb, prefix] of [[1, 'wb_'], [2, 'wb2_']]) {
        const plan = live[prefix + 'openwb_scheduled_plan'];
        if (live[prefix + 'openwb_scheduled_plan_hint_valid'] !== true || !plan || typeof plan !== 'object') continue;
        const soc = finite(plan.target_soc) && plan.target_soc > 0 && plan.target_soc <= 100;
        const energy = finite(plan.target_wh) && plan.target_wh > 0;
        // Genau ein Ziel, ein künftiger Termin und mindestens ein aktiver Plan; sonst keine Anzeige.
        if (soc === energy || !finite(plan.deadline_ts) || plan.deadline_ts * 1000 <= nowMs
            || !Number.isInteger(plan.plans_active) || plan.plans_active < 1) continue;
        const target = {...plan, target_soc: soc ? plan.target_soc : null};
        const texts = [0, 1, 2, 3, 4].map(level => openwbScheduledPlanText(target, wb, nowMs, level));
        windows.push({wb, start_ts_ms: nowMs, end_ts_ms: plan.deadline_ts * 1000,
            label: wb === 2 ? 'Zielladen openWB (Wallbox 2)' : 'Zielladen openWB',
            text: texts[0], texts, tooltip: OPENWB_PLAN_TOOLTIP});
    }
    return windows;
}

function openwbScheduledPlanLiveWindows(nowMs = Date.now()) {
    const received = window.E3DC_LAST_LIVE_DATA_RECEIVED_MS;
    // Nur ein frisch empfangener Live-Stand zählt; ein alter Stand zeigt nichts.
    if (!Number.isFinite(received) || nowMs - received > 120000 || received - nowMs > 5000) return [];
    return openwbScheduledPlanWindows(window.E3DC_LAST_LIVE_DATA, nowMs);
}

function openwbPlanPixel(chart, value, timestamps) {
    const scale = chart.scales?.x;
    if (!scale) return null;
    if (scale.type !== 'category') return scale.getPixelForValue(value);
    // Kategorieachse: Position zwischen den Stützstellen der Prognose interpolieren.
    let position = timestamps.length - 1;
    for (let i = 0; i + 1 < timestamps.length; i += 1) {
        if (value <= timestamps[i + 1]) {
            const span = timestamps[i + 1] - timestamps[i];
            position = span > 0 ? i + Math.max(0, value - timestamps[i]) / span : i + 1;
            break;
        }
    }
    const low = Math.floor(position), high = Math.min(timestamps.length - 1, low + 1);
    const left = scale.getPixelForValue(low), right = scale.getPixelForValue(high);
    return left + (right - left) * (position - low);
}

function openwbPlanTextRow(chart, index) {
    const plans = chart.data.datasets.filter((dataset, i) => dataset.openwbPlanWindow && chart.isDatasetVisible(i));
    return plans.indexOf(chart.data.datasets[index]);
}

const openwbPlanWindowsPlugin = {
    id: 'openwbPlanWindows',
    beforeDatasetsDraw(chart) {
        const area = chart.chartArea;
        if (!area || !chart.scales?.x) return;
        const ctx = chart.ctx;
        ctx.save();
        ctx.beginPath();
        ctx.rect(area.left, area.top, area.right - area.left, area.bottom - area.top);
        ctx.clip();
        chart.data.datasets.forEach((dataset, index) => {
            const plan = dataset.openwbPlanWindow;
            if (!plan || !chart.isDatasetVisible(index)) return;
            const left = openwbPlanPixel(chart, plan.start, plan.timestamps);
            const right = openwbPlanPixel(chart, plan.end, plan.timestamps);
            if (!Number.isFinite(left) || !Number.isFinite(right) || right <= left) return;
            ctx.fillStyle = dataset.backgroundColor;
            ctx.fillRect(left, area.top, right - left, area.bottom - area.top);
            ctx.strokeStyle = dataset.borderColor;
            ctx.lineWidth = 1;
            ctx.setLineDash([3, 3]);
            ctx.beginPath();
            ctx.moveTo(right, area.top);
            ctx.lineTo(right, area.bottom);
            ctx.stroke();
            ctx.setLineDash([]);
            ctx.fillStyle = dataset.borderColor;
            ctx.font = '11px sans-serif';
            // Die längste Fassung, die ganz ins Diagramm passt; sonst die kürzeste.
            const texts = Array.isArray(plan.texts) && plan.texts.length ? plan.texts : [plan.text];
            const text = texts.find(entry => ctx.measureText(entry).width <= area.right - area.left - 8) || texts[texts.length - 1];
            const width = ctx.measureText(text).width;
            const row = Math.max(0, openwbPlanTextRow(chart, index));
            ctx.fillText(text, Math.max(area.left + 4, Math.min(left + 4, area.right - width - 4)), area.bottom - 6 - row * 14);
        });
        ctx.restore();
    },
    afterEvent(chart, args) {
        if (!chart.canvas || !chart.chartArea) return;
        const event = args.event;
        const hit = event.type === 'mouseout' ? null : chart.data.datasets.find((dataset, index) => {
            const plan = dataset.openwbPlanWindow;
            if (!plan || !chart.isDatasetVisible(index)) return false;
            const row = Math.max(0, openwbPlanTextRow(chart, index));
            const bottom = chart.chartArea.bottom - row * 14;
            return event.x >= openwbPlanPixel(chart, plan.start, plan.timestamps)
                && event.x <= openwbPlanPixel(chart, plan.end, plan.timestamps)
                && event.y <= bottom && event.y >= bottom - 16;
        });
        if (hit) {
            chart.canvas.title = hit.openwbPlanWindow.text + '\n' + hit.openwbPlanWindow.tooltip;
            chart.$openwbPlanTitle = true;
        } else if (chart.$openwbPlanTitle) {
            chart.canvas.title = '';
            chart.$openwbPlanTitle = false;
        }
    }
};

function appendOpenwbPlanDatasets(datasets, windows, timestamps, yAxisID = 'y1') {
    const ts = Array.isArray(timestamps) ? timestamps : [];
    if (!Array.isArray(windows) || !windows.length || ts.length < 2
        || !ts.every(value => typeof value === 'number' && Number.isFinite(value))) return 0;
    const darkTheme = typeof document !== 'undefined' && document.documentElement?.getAttribute?.('data-bs-theme') === 'dark';
    let added = 0;
    windows.forEach(entry => {
        const start = Math.max(ts[0], entry.start_ts_ms);
        const end = Math.min(ts[ts.length - 1], entry.end_ts_ms);
        if (!(end > start)) return;
        // Ein eigener Datensatz ohne Werte: die Legende nennt die Fensterart, das Plugin zeichnet sie.
        datasets.push({label: entry.label, data: ts.map(() => null),
            openwbPlanWindow: {start, end, text: entry.text, texts: entry.texts, tooltip: entry.tooltip, timestamps: ts},
            backgroundColor: darkTheme ? 'rgba(148,163,184,0.20)' : 'rgba(100,116,139,0.12)',
            borderColor: darkTheme ? '#cbd5e1' : '#475569', showLine: false, pointRadius: 0,
            pointHitRadius: 0, borderWidth: 0, yAxisID, order: 21});
        added += 1;
    });
    if (added && typeof Chart !== 'undefined' && Chart.register) Chart.register(openwbPlanWindowsPlugin);
    return added;
}

function scheduleMarketSocExpiry(chart, view, refresh) {
    if (chart.$marketExpiryTimer) clearTimeout(chart.$marketExpiryTimer);
    if (view.complete) chart.$marketExpiryTimer = setTimeout(() => {
        if (chart.data.datasets.some(dataset => dataset.marketSoc)) refresh();
    }, Math.max(1, view.expiresAt - Date.now()));
}

function marketSocInteraction(view) {
    return view.complete ? {mode: 'nearest', axis: 'x', intersect: false} : {mode: 'index', intersect: false};
}

function renderMarketSparklineSegments(line, points, domain) {
    line.parentNode.querySelectorAll('[data-market-segment]').forEach(node => node.remove());
    const segments = [[]];
    points.forEach(point => {
        if (point === null) segments.push([]);
        else segments[segments.length - 1].push(point);
    });
    segments.forEach((segment, index) => {
        const target = index === 0 ? line : line.cloneNode(false);
        if (index) { target.removeAttribute('id'); target.dataset.marketSegment = '1'; line.parentNode.appendChild(target); }
        target.setAttribute('points', storageSparklineSvgPoints(segment, domain));
    });
}


function cacheStorageCurveData(data) {
    if (data && Object.prototype.hasOwnProperty.call(data, 'storage_corridor_now')) {
        window._storageCorridorReceivedAt = typeof performance !== 'undefined' ? performance.now() : null;
    }
    if (!data || typeof data !== 'object') return;
    const previousData = window._storageLiveData && typeof window._storageLiveData === 'object'
        ? window._storageLiveData
        : {};
    const previousPlanId = previousData.storage_plan_meta?.plan_id
        || window._storagePlanMeta?.plan_id
        || '';
    const incomingPlanId = data.storage_plan_meta && typeof data.storage_plan_meta === 'object'
        ? (data.storage_plan_meta.plan_id || '')
        : '';
    const planChanged = Boolean(previousPlanId && incomingPlanId && previousPlanId !== incomingPlanId);
    const mergedData = {...previousData, ...data};
    // Teiltelegramme bestätigen keinen zuvor gelesenen Marktplan erneut.
    mergedData.market_soc_trajectory = Object.prototype.hasOwnProperty.call(data, 'market_soc_trajectory')
        ? data.market_soc_trajectory : null;
    const incomingHasBundleFields = Object.prototype.hasOwnProperty.call(data, 'storage_sim_curve')
        || Object.prototype.hasOwnProperty.call(data, 'storage_sim_curve_status')
        || (data.storage_plan_meta && Object.prototype.hasOwnProperty.call(
            data.storage_plan_meta,
            'storage_sim_curve_status'
        ));
    const incomingAssessment = incomingPlanId
        ? storageCurveBundleAssessment(data, incomingPlanId)
        : null;
    const clearClassicalCurves = data.storage_plan_meta
        && data.storage_plan_meta.clear_classical_curves === true;

    if (clearClassicalCurves) {
        ['storage_target_curve', 'storage_sim_curve', 'storage_curve_anchors']
            .forEach(key => { mergedData[key] = []; });
    }

    // Live-WebSocket-Telegramme enthalten häufig nur Messwerte. Sie dürfen
    // deshalb einen zuvor vollständig geladenen Plan samt Soll-/PV-Kurven
    // nicht mit implizit fehlenden Feldern leeren. Bei einem belegten
    // Planwechsel werden dagegen alte Kurven verworfen, bis die neuen,
    // planidentisch gebundenen Daten eintreffen.
    if (planChanged) {
        const planScopedKeys = [
            'storage_target_curve',
            'storage_soc_min_curve',
            'storage_soc_ceiling_curve',
            'storage_sim_curve',
            'storage_sim_curve_status',
            'storage_curve_anchors',
            'ladekurve',
            'storage_dispatch_runtime',
            'effective_storage_plan',
            'direct_marketing_trajectory',
            'direct_marketing_selected_action_fallback'
        ];
        const arrayKeys = new Set([
            'storage_target_curve',
            'storage_soc_min_curve',
            'storage_soc_ceiling_curve',
            'storage_sim_curve',
            'storage_curve_anchors',
            'direct_marketing_trajectory',
            'direct_marketing_selected_action_fallback'
        ]);
        planScopedKeys.forEach(key => {
            if (!Object.prototype.hasOwnProperty.call(data, key)) {
                mergedData[key] = arrayKeys.has(key) ? [] : null;
            }
        });
    }

    const explicitPendingBundle = incomingPlanId
        && incomingHasBundleFields
        && !(incomingAssessment && incomingAssessment.complete);
    if ((planChanged && !(incomingAssessment && incomingAssessment.complete))
        || explicitPendingBundle) {
        const curvesToClear = planChanged
            ? [
                'storage_target_curve',
                'storage_soc_min_curve',
                'storage_soc_ceiling_curve',
                'storage_sim_curve',
                'storage_curve_anchors'
            ]
            : ['storage_sim_curve'];
        const incomingTarget = storageBoundTargetCurve(data);
        curvesToClear.forEach(key => {
            // Nur neu gelieferte, eigenständig gebundene Sollpunkte dürfen
            // einen Planwechsel trotz fehlender SoC-Prognose überstehen.
            if (planChanged && incomingTarget.points.length >= 2
                && key === incomingTarget.source) return;
            mergedData[key] = [];
        });
        const incomingStatus = incomingAssessment && incomingAssessment.status
            && incomingAssessment.status.plan_id === incomingPlanId
            ? incomingAssessment.status
            : null;
        const pendingStatus = {
            schema_version: 'storage_sim_curve_status_v1',
            status: incomingStatus
                && ['PENDING', 'UNAVAILABLE', 'INVALID'].includes(String(incomingStatus.status || '').toUpperCase())
                ? String(incomingStatus.status).toUpperCase()
                : 'PENDING',
            reason_code: incomingAssessment?.reasonCode || 'PENDING_PLAN_SYNC',
            plan_id: incomingPlanId,
            display_day: incomingStatus?.display_day ?? data.storage_plan_meta?.display_day ?? null,
            display_day_start_ts_ms: Number(
                incomingStatus?.display_day_start_ts_ms
                ?? data.storage_plan_meta?.display_day_start
                ?? Date.now()
            ),
            slot_count: Number.isInteger(Number(incomingStatus?.slot_count))
                ? Number(incomingStatus.slot_count)
                : 0,
            valid_soc_count: Number.isInteger(Number(incomingStatus?.valid_soc_count))
                ? Number(incomingStatus.valid_soc_count)
                : 0,
            slot_ids: Array.isArray(incomingStatus?.slot_ids)
                ? incomingStatus.slot_ids.slice()
                : [],
            slot_start_ts_ms: Array.isArray(incomingStatus?.slot_start_ts_ms)
                ? incomingStatus.slot_start_ts_ms.slice()
                : [],
            source: incomingStatus?.source ?? null
        };
        mergedData.storage_sim_curve_status = pendingStatus;
        if (mergedData.storage_plan_meta && typeof mergedData.storage_plan_meta === 'object') {
            mergedData.storage_plan_meta = {
                ...mergedData.storage_plan_meta,
                storage_sim_curve_status: pendingStatus
            };
        }
    }

    window._storageLiveData = mergedData;
    if (Array.isArray(mergedData.storage_curve_anchors)) window._storageCurveAnchors = mergedData.storage_curve_anchors;
    else if (!Array.isArray(window._storageCurveAnchors)) window._storageCurveAnchors = [];
    const targetCurveDisplay = storageTargetCurveForDisplay(
        mergedData.storage_target_curve,
        window._storageCurveAnchors
    );
    window._storageSollCurve = targetCurveDisplay.points;
    window._storageSollCurveSource = targetCurveDisplay.source;
    if (Array.isArray(mergedData.storage_soc_min_curve)) window._storageSocMinCurve = mergedData.storage_soc_min_curve;
    else if (!Array.isArray(window._storageSocMinCurve)) window._storageSocMinCurve = [];
    if (Array.isArray(mergedData.storage_soc_ceiling_curve)) window._storageSocCeilingCurve = mergedData.storage_soc_ceiling_curve;
    else if (!Array.isArray(window._storageSocCeilingCurve)) window._storageSocCeilingCurve = [];
    if (Array.isArray(mergedData.storage_sim_curve)) window._storageSimCurve = storageSimulationCurvePoints(mergedData.storage_sim_curve);
    else if (!Array.isArray(window._storageSimCurve)) window._storageSimCurve = [];
    window._storageSimCurveStatus = mergedData.storage_sim_curve_status
        && typeof mergedData.storage_sim_curve_status === 'object'
        ? mergedData.storage_sim_curve_status
        : null;
    window._storageDispatchRuntime = storageDispatchRuntimeForDisplay(mergedData);
    window._storageDispatchRuntimeBinding = mergedData.storage_dispatch_runtime && typeof mergedData.storage_dispatch_runtime === 'object'
        ? (window._storageDispatchRuntime ? 'bound' : 'mismatch')
        : 'missing';
    if (mergedData.storage_plan_meta && typeof mergedData.storage_plan_meta === 'object') window._storagePlanMeta = mergedData.storage_plan_meta;
    else if (!window._storagePlanMeta) window._storagePlanMeta = {};
    window._storageTrajectoryViewModel = storageTrajectoryViewModel(mergedData);
    if (mergedData.direct_marketing && typeof mergedData.direct_marketing === 'object') window._directMarketingPlan = mergedData.direct_marketing;
    else if (mergedData.storage_plan_meta && mergedData.storage_plan_meta.direct_marketing && typeof mergedData.storage_plan_meta.direct_marketing === 'object') window._directMarketingPlan = mergedData.storage_plan_meta.direct_marketing;
    else if (!window._directMarketingPlan) window._directMarketingPlan = {};
    if (mergedData.direct_marketing_monitor && typeof mergedData.direct_marketing_monitor === 'object') window._directMarketingMonitor = mergedData.direct_marketing_monitor;
    else if (mergedData.storage_plan_meta && mergedData.storage_plan_meta.direct_marketing_monitor && typeof mergedData.storage_plan_meta.direct_marketing_monitor === 'object') window._directMarketingMonitor = mergedData.storage_plan_meta.direct_marketing_monitor;
    else if (!window._directMarketingMonitor) window._directMarketingMonitor = {};
    if (mergedData.direct_marketing_daily_report && typeof mergedData.direct_marketing_daily_report === 'object') window._directMarketingDailyReport = mergedData.direct_marketing_daily_report;
    else if (mergedData.storage_plan_meta && mergedData.storage_plan_meta.direct_marketing_daily_report && typeof mergedData.storage_plan_meta.direct_marketing_daily_report === 'object') window._directMarketingDailyReport = mergedData.storage_plan_meta.direct_marketing_daily_report;
    else if (!window._directMarketingDailyReport) window._directMarketingDailyReport = {};
    const auxInverterState = mergedData.direct_marketing_aux_inverter_shelly
        || mergedData.storage_plan_meta?.direct_marketing_aux_inverter_shelly;
    if (auxInverterState && typeof auxInverterState === 'object') window._directMarketingAuxInverterShellyState = auxInverterState;
    else if (!window._directMarketingAuxInverterShellyState) window._directMarketingAuxInverterShellyState = {};
    if (mergedData.market_value_solar && typeof mergedData.market_value_solar === 'object') window._marketValueSolar = mergedData.market_value_solar;
    else if (mergedData.storage_plan_meta && mergedData.storage_plan_meta.market_value_solar && typeof mergedData.storage_plan_meta.market_value_solar === 'object') window._marketValueSolar = mergedData.storage_plan_meta.market_value_solar;
    else if (!window._marketValueSolar) window._marketValueSolar = {};
    if (mergedData.storage_reason != null) window._storageReason = mergedData.storage_reason || '';
    else if (window._storageReason == null) window._storageReason = '';
    if (mergedData.soc !== undefined && mergedData.soc !== null && !isNaN(parseFloat(mergedData.soc))) {
        window._storageLiveSoc = parseFloat(mergedData.soc);
    } else if (mergedData.soc === null) {
        window._storageLiveSoc = null;
    }
    if (mergedData.storage_curve_control_soc !== undefined && mergedData.storage_curve_control_soc !== null && !isNaN(parseFloat(mergedData.storage_curve_control_soc))) {
        window._storageControlSoc = parseFloat(mergedData.storage_curve_control_soc);
    } else if (mergedData.storage_curve_control_soc === null) {
        window._storageControlSoc = null;
    }
    const marketView = marketSocDisplay(mergedData);
    const marketRecovered = Boolean(previousPlanId && marketView.complete
        && !marketSocDisplay(previousData).complete);
    const marketChartOpen = activeJsChartMode === 'forecast' || activeJsChartMode === 'hybrid'
        || (activeJsChartMode === 'live'
            && liveLineChart?.data.datasets.some(dataset => dataset.marketSoc));
    if (!marketView.complete || planChanged
        || (liveLineChart?.data.datasets.some(dataset => dataset.marketSoc)
            && liveLineChart.$marketPlanId !== marketView.planId)) {
        window._storageMarketEpoch = (window._storageMarketEpoch || 0) + 1;
    }
    if (liveLineChart?.data.datasets.some(dataset => dataset.marketSoc)
        && (!marketView.complete || liveLineChart.$marketPlanId !== marketView.planId)) {
        clearConfirmedMarketChart(liveLineChart);
        const hintData = marketView.complete && !marketView.windows.some(a =>
            a.origin === 'grid_done_hold' && a.end_ts_ms > Date.now())
            ? {...mergedData, market_soc_trajectory: {complete: false, reason_code: 'market_plan_binding_invalid'}}
            : mergedData;
        renderMarketSocHint(hintData, document.getElementById('liveChartContainer'));
    }
    // Derselbe Planwechsel löst auch bei mehreren Telegrammen nur einen Abruf aus.
    // Nach fehlender Serverbestätigung lädt die wieder vollständige Bindung erneut.
    const chartContainer = document.getElementById('liveChartContainer');
    if ((planChanged || marketRecovered) && marketChartOpen
        && chartContainer?.style.display === 'block' && reloadJsChart) {
        reloadJsChart();
    }
    renderStorageCurveSparkline(mergedData);
    const modal = document.getElementById('storageCurveModal');
    if ((modal && modal.classList.contains('show'))
        || _storageCurveChartInstance?.data.datasets.some(dataset => dataset.marketSoc)) {
        _renderStorageCurveChart(_storageCurvePendingSocPoints);
    }
}

function downsampleStorageSparkline(points, maxPoints = 48) {
    if (!Array.isArray(points) || points.length <= maxPoints) return Array.isArray(points) ? points.slice() : [];
    const sorted = points.slice().sort((a, b) => a.ts - b.ts);
    const kept = [sorted[0]];
    const interior = sorted.slice(1, -1);
    const buckets = Math.max(1, Math.floor((maxPoints - 2) / 2));
    const bucketSize = interior.length / buckets;
    for (let bucket = 0; bucket < buckets; bucket += 1) {
        const start = Math.floor(bucket * bucketSize);
        const end = Math.max(start + 1, Math.floor((bucket + 1) * bucketSize));
        const slice = interior.slice(start, end);
        if (!slice.length) continue;
        const min = slice.reduce((best, point) => point.soc < best.soc ? point : best, slice[0]);
        const max = slice.reduce((best, point) => point.soc > best.soc ? point : best, slice[0]);
        [min, max].sort((a, b) => a.ts - b.ts).forEach(point => {
            if (kept[kept.length - 1].ts !== point.ts) kept.push(point);
        });
    }
    kept.push(sorted[sorted.length - 1]);
    return kept.slice(0, maxPoints);
}

function storageSparklineSeries(data = {}) {
    const trajectory = storageTrajectoryViewModel(data);
    const planId = trajectory.planId;
    if (!/^sha256:[0-9a-f]{64}$/.test(planId)) {
        const unboundReason = String(data.storage_sim_curve_status?.reason_code || '').trim().toUpperCase();
        return {
            state: unboundReason === 'STORAGE_PLAN_STALE' ? 'stale_plan' : 'missing_plan',
            reasonCode: ['STORAGE_PLAN_MISSING', 'STORAGE_PLAN_STALE'].includes(unboundReason)
                ? unboundReason
                : 'STORAGE_PLAN_ID_INVALID',
            planId: '',
            forecast: [],
            target: []
        };
    }
    // Die DV-Trajektorie ist eine bereits geprüfte Planprognose. Ein noch
    // nicht bestätigter aktueller Hardwareeffekt darf ihre Zukunft nicht
    // ausblenden. Klassische Kurven sind dabei kein Ersatz für DV-SoC.
    if (trajectory.directMarketing.active === true) {
        const dv = trajectory.directMarketing;
        if (dv.state !== 'complete' || dv.series.soc.length < 2) {
            return {
                state: 'direct_marketing_evidence_limit',
                reasonCode: dv.reasonCode || 'DIRECT_MARKETING_TRAJECTORY_INCOMPLETE',
                planId, forecast: [], target: []
            };
        }
        return {
            state: 'bound', reasonCode: null, planId,
            source: 'direct_marketing_planned_soc',
            forecast: downsampleStorageSparkline(dv.series.soc.map(point => ({ts: point.x, soc: point.y}))),
            target: []
        };
    }
    const market = marketSocDisplay(data);
    if (market.complete) return {state: 'bound', reasonCode: null, planId: market.planId,
        source: 'market_planned_soc', target: [],
        forecast: market.points.map(point => point.y === null ? null : {ts: point.x, soc: point.y})};
    const projectionDisplay = storageSparklineProjectionDisplay(data);
    if (projectionDisplay) {
        return {state: 'projection_hidden', reasonCode: projectionDisplay.reasonCode, planId, forecast: [], target: []};
    }
    if (trajectory.base.state !== 'complete') {
        const stateByReason = {
            STORAGE_BASE_FORECAST_MISSING: 'missing_forecast',
            STORAGE_BASE_FORECAST_TOO_SHORT: 'forecast_too_short',
            STORAGE_BASE_POINT_INVALID: 'invalid_point',
            STORAGE_BASE_PLAN_BINDING_MISSING: 'missing_plan_binding',
            STORAGE_BASE_PLAN_BINDING_INVALID: 'invalid_plan_binding',
            STORAGE_BASE_PLAN_MISMATCH: 'plan_mismatch',
            STORAGE_BASE_SLOT_BINDING_MISSING: 'missing_slot_id',
            STORAGE_BASE_SLOT_BINDING_INVALID: 'invalid_slot_id',
            STORAGE_BASE_TIMESTAMP_INVALID: 'invalid_timestamp',
            STORAGE_BASE_SOC_INVALID: 'invalid_soc',
            STORAGE_BASE_SOURCE_BINDING_INVALID: 'invalid_source_binding',
            STORAGE_SIM_CURVE_STATUS_PLAN_MISMATCH: 'plan_mismatch',
            STORAGE_SIM_CURVE_STATUS_COUNT_MISMATCH: 'status_count_mismatch',
            STORAGE_SIM_CURVE_STATUS_INVALID: 'invalid_status',
            PLAN_STATE_MISMATCH: 'plan_state_mismatch',
            PENDING_PLAN_SYNC: 'pending_plan_sync',
            PROJECTION_SOC_MISSING: 'projection_soc_missing',
            PROJECTION_SOC_TOO_SHORT: 'projection_soc_too_short',
            DISPLAY_DAY_WITHOUT_SLOTS: 'display_day_without_slots',
            CANONICAL_PLAN_INVALID: 'invalid_plan',
            CANONICAL_SLOT_AXIS_INVALID: 'invalid_slot_axis',
            STORAGE_PLAN_STALE: 'stale_plan'
        };
        const target = storageBoundTargetCurve(data);
        return {
            state: target.points.length >= 2 ? 'target_only'
                : (stateByReason[trajectory.base.reasonCode] || 'invalid_forecast'),
            reasonCode: trajectory.base.reasonCode || 'STORAGE_BASE_EVIDENCE_LIMIT',
            planId,
            source: target.points.length >= 2 ? 'target_curve' : null,
            forecast: [],
            target: downsampleStorageSparkline(target.points)
        };
    }
    const forecast = trajectory.base.soc
        .map(point => ({ts: point.ts, soc: Math.max(0, Math.min(100, point.soc))}));
    if (forecast.length < 2) {
        return {state: 'forecast_too_short', reasonCode: 'STORAGE_BASE_FORECAST_TOO_SHORT', planId, forecast: [], target: []};
    }
    const target = (Array.isArray(data.storage_target_curve) ? data.storage_target_curve : [])
        .filter(point => point && storageTrajectoryNumberOrNull(point.ts) !== null
            && storageTrajectoryNumberOrNull(point.soc ?? point.target_soc) !== null)
        .map(point => ({
            ts: storageTrajectoryNumberOrNull(point.ts),
            soc: storageTrajectoryNumberOrNull(point.soc ?? point.target_soc)
        }))
        .map(point => ({ts: point.ts, soc: Math.max(0, Math.min(100, point.soc))}))
        .sort((a, b) => a.ts - b.ts);
    return {
        state: 'bound',
        reasonCode: null,
        planId,
        source: 'soc',
        forecast: downsampleStorageSparkline(forecast),
        target: downsampleStorageSparkline(target)
    };
}

function storageSparklineProjectionDisplay(data = {}) {
    const meta = data.storage_plan_meta && typeof data.storage_plan_meta === 'object'
        ? data.storage_plan_meta
        : {};
    const nestedEffectivePlan = meta.effective_storage_plan && typeof meta.effective_storage_plan === 'object'
        ? meta.effective_storage_plan
        : {};
    const effectivePlan = data.effective_storage_plan && typeof data.effective_storage_plan === 'object'
        ? data.effective_storage_plan
        : nestedEffectivePlan;
    const hidden = meta.clear_classical_curves === true || effectivePlan.clear_classical_curves === true;
    if (!hidden) return null;

    const planId = String(meta.plan_id || '').trim();
    const binding = effectivePlan.binding && typeof effectivePlan.binding === 'object'
        ? effectivePlan.binding
        : {};
    const action = String(effectivePlan.effective_action || '').trim().toUpperCase();
    const bindingAction = String(binding.action || '').trim().toUpperCase();
    const status = String(effectivePlan.status || '').trim().toUpperCase();
    const lifecycle = effectivePlan.lifecycle && typeof effectivePlan.lifecycle === 'object'
        ? effectivePlan.lifecycle
        : {};
    const lifecycleEffectConfirmed = lifecycle.effect_confirmed === true;
    const expectedEffectiveStatus = action ? `DIRECT_MARKETING_${action}_EFFECTIVE` : '';
    const expectedPendingStatus = action ? `DIRECT_MARKETING_${action}_PENDING` : '';
    const expectedLifecycleStatus = lifecycleEffectConfirmed
        ? expectedEffectiveStatus
        : expectedPendingStatus;
    const canonicalEffectivePlan = effectivePlan.schema_version === 'storage_effective_plan_v1'
        && effectivePlan.consistent === true
        && /^sha256:[0-9a-f]{64}$/.test(planId)
        && binding.plan_id === planId
        && action !== ''
        && bindingAction === action
        && expectedLifecycleStatus !== ''
        && status === expectedLifecycleStatus;
    if (!canonicalEffectivePlan) {
        return {
            curveState: 'hidden-dv-evidence-limit',
            text: 'DV-Wirkung nicht belegt',
            projectionStage: 'unconfirmed',
            reasonCode: 'STORAGE_CLASSICAL_CURVE_HIDDEN_DV_EVIDENCE_LIMIT'
        };
    }
    const effectConfirmed = lifecycleEffectConfirmed;
    const requestObserved = lifecycle.requested === true
        || lifecycle.issued === true
        || lifecycle.retained === true
        || lifecycle.retained_effect === true;
    const projectionStage = effectConfirmed ? 'effective' : (requestObserved ? 'requested' : 'planned');
    const stagedDisplay = (curveState, reasonCode, effectiveText, requestedText, plannedText) => ({
        curveState: effectConfirmed ? curveState : `${curveState}-${projectionStage}`,
        projectionStage: effectConfirmed ? 'confirmed' : projectionStage,
        text: effectConfirmed ? effectiveText : (requestObserved ? requestedText : plannedText),
        reasonCode: effectConfirmed ? reasonCode : `${reasonCode}_${projectionStage.toUpperCase()}`
    });
    const hasAction = value => action === value || status.includes(value);
    if (hasAction('CHARGE_BLOCK_WAIT')) {
        return stagedDisplay(
            'hidden-dv-hold',
            'STORAGE_CLASSICAL_CURVE_HIDDEN_DV_CHARGE_BLOCK',
            'DV: Laden gesperrt / Halten',
            'DV: Ladesperre angefordert',
            'DV: Ladesperre geplant'
        );
    }
    if (hasAction('ECONOMIC_EXPORT')) {
        return stagedDisplay(
            'hidden-dv-export',
            'STORAGE_CLASSICAL_CURVE_HIDDEN_DV_EXPORT',
            'DV-Export aktiv',
            'DV-Export angefordert',
            'DV-Export geplant'
        );
    }
    if (hasAction('HEADROOM_EXPORT')) {
        return stagedDisplay(
            'hidden-dv-headroom',
            'STORAGE_CLASSICAL_CURVE_HIDDEN_DV_HEADROOM',
            'DV: Speicherplatz schaffen',
            'DV: Speicherplatzfreigabe angefordert',
            'DV: Speicherplatzfreigabe geplant'
        );
    }
    if (hasAction('PV_STORE') || hasAction('DV_CURVE_CHARGE')) {
        return stagedDisplay(
            'hidden-dv-store',
            'STORAGE_CLASSICAL_CURVE_HIDDEN_DV_STORE',
            'DV: PV speichern',
            'DV: PV-Speicherung angefordert',
            'DV: PV-Speicherung geplant'
        );
    }
    if (hasAction('GRID_CHARGE')) {
        return stagedDisplay(
            'hidden-dv-grid-charge',
            'STORAGE_CLASSICAL_CURVE_HIDDEN_DV_GRID_CHARGE',
            'DV: Netzladen',
            'DV: Netzladen angefordert',
            'DV: Netzladen geplant'
        );
    }
    if (effectivePlan.direct_marketing_active === true || status.startsWith('DIRECT_MARKETING_')) {
        return stagedDisplay(
            'hidden-dv',
            'STORAGE_CLASSICAL_CURVE_HIDDEN_DV',
            'DV-Regelung aktiv',
            'DV-Regelung angefordert',
            'DV-Regelung geplant'
        );
    }
    return {curveState: 'hidden', text: 'SoC-Prognose bewusst ausgeblendet', reasonCode: 'STORAGE_CLASSICAL_CURVE_HIDDEN'};
}

function storageSparklineUnavailableDisplay(data = {}, series = {}) {
    if (series.state === 'direct_marketing_evidence_limit') {
        return {curveState: 'incomplete-dv', text: 'DV-SoC-Prognose noch nicht vollständig'};
    }
    if (series.state === 'projection_hidden') {
        return storageSparklineProjectionDisplay(data)
            || {curveState: 'hidden', text: 'SoC-Prognose bewusst ausgeblendet'};
    }
    const reasons = {
        PLAN_STATE_MISMATCH: {curveState: 'mismatch', text: 'Speicherplan und Managerstand passen noch nicht zusammen'},
        PENDING_PLAN_SYNC: {curveState: 'pending', text: 'Neue Speicherplan-Prognose wird synchronisiert'},
        PROJECTION_SOC_MISSING: {curveState: 'missing', text: 'Speicherplan enthält keine SoC-Projektionswerte'},
        PROJECTION_SOC_TOO_SHORT: {curveState: 'incomplete', text: 'SoC-Projektion hat weniger als zwei gültige Punkte'},
        DISPLAY_DAY_WITHOUT_SLOTS: {curveState: 'missing', text: 'Für den Anzeigetag fehlen Speicherplan-Slots'},
        CANONICAL_PLAN_INVALID: {curveState: 'invalid', text: 'Speicherplan ist nicht kanonisch gebunden'},
        CANONICAL_SLOT_AXIS_INVALID: {curveState: 'invalid', text: 'Speicherplan enthält eine ungültige Slotachse'},
        STORAGE_PLAN_MISSING: {curveState: 'missing', text: 'Kein aktueller Speicherplan'},
        STORAGE_PLAN_STALE: {curveState: 'stale', text: 'Speicherplan ist veraltet'},
        STORAGE_SIM_CURVE_STATUS_PLAN_MISMATCH: {curveState: 'mismatch', text: 'SoC-Projektion gehört zu einer anderen Planrevision'},
        STORAGE_SIM_CURVE_STATUS_COUNT_MISMATCH: {curveState: 'incomplete', text: 'SoC-Projektion unvollständig'},
        STORAGE_SIM_CURVE_STATUS_DAY_INVALID: {curveState: 'invalid', text: 'Anzeigetag der SoC-Projektion ungültig'},
        STORAGE_SIM_CURVE_STATUS_AXIS_INVALID: {curveState: 'invalid', text: 'Zeitpunkte der SoC-Projektion ungültig'},
        STORAGE_SIM_CURVE_STATUS_INVALID: {curveState: 'invalid', text: 'SoC-Projektionsstatus ist ungültig'}
    };
    const reasonCode = String(series.reasonCode || '').trim().toUpperCase();
    if (reasons[reasonCode]) return reasons[reasonCode];
    const states = {
        missing_plan: {curveState: 'missing', text: 'Kein Speicherplan'},
        missing_forecast: {curveState: 'missing', text: 'Keine SoC-Prognose'},
        forecast_too_short: {curveState: 'incomplete', text: 'SoC-Prognose noch unvollständig'},
        invalid_point: {curveState: 'invalid', text: 'SoC-Prognose unvollständig'},
        missing_plan_binding: {curveState: 'invalid', text: 'SoC-Prognose ohne Planbindung'},
        invalid_plan_binding: {curveState: 'invalid', text: 'SoC-Prognose mit ungültiger Planbindung'},
        plan_mismatch: {curveState: 'mismatch', text: 'Planrevision passt nicht'},
        missing_slot_id: {curveState: 'invalid', text: 'SoC-Prognose ohne Slot-Bindung'},
        invalid_slot_id: {curveState: 'invalid', text: 'SoC-Prognose mit ungültiger Slot-Bindung'},
        invalid_timestamp: {curveState: 'invalid', text: 'SoC-Prognose mit ungültiger Zeit'},
        invalid_soc: {curveState: 'invalid', text: 'SoC-Prognose mit ungültigem SoC'},
        invalid_forecast: {curveState: 'invalid', text: 'SoC-Prognose ungültig'}
    };
    return states[series.state] || states.missing_forecast;
}

function storageSparklineSvgPoints(points, domain, width = 240, height = 44) {
    if (!Array.isArray(points) || points.length < 2) return '';
    const minTs = domain.minTs;
    const maxTs = domain.maxTs;
    const minSoc = domain.minSoc;
    const maxSoc = domain.maxSoc;
    if (!(maxTs > minTs) || !(maxSoc > minSoc)) return '';
    return points.map(point => {
        const x = 2 + ((point.ts - minTs) / (maxTs - minTs)) * (width - 4);
        const y = height - 3 - ((point.soc - minSoc) / (maxSoc - minSoc)) * (height - 8);
        return `${x.toFixed(2)},${y.toFixed(2)}`;
    }).join(' ');
}

function renderStorageCurveSparkline(data = {}) {
    const wrap = document.getElementById('stat-regler-sparkline');
    const forecastLine = document.getElementById('stat-regler-sparkline-forecast');
    const targetLine = document.getElementById('stat-regler-sparkline-target');
    const state = document.getElementById('stat-regler-sparkline-state');
    if (!wrap || !forecastLine || !targetLine || !state) return;
    forecastLine.parentNode.querySelectorAll('[data-market-segment]').forEach(node => node.remove());
    if (wrap._marketExpiryTimer) clearTimeout(wrap._marketExpiryTimer);
    const neutralAriaLabel = 'Ladekurvenvorschau';
    const marketHint = marketSocHint(data);
    let sourceLabel = 'Standard-SoC-Prognose';
    let sourceDetail = 'Basis-SoC ohne DV-, Pre-Dump- und Netzladewirkung';
    const clear = (curveState, text) => {
        forecastLine.setAttribute('points', '');
        targetLine.setAttribute('points', '');
        forecastLine.removeAttribute('stroke-dasharray');
        wrap.dataset.state = curveState;
        wrap.dataset.runtimeState = curveState;
        wrap.dataset.curveSource = '';
        const detail = [text, marketHint].filter(Boolean).join('. ');
        if (marketHint) wrap.title = detail;
        else wrap.removeAttribute('title');
        wrap.setAttribute('aria-label', detail ? `${neutralAriaLabel}: ${detail}` : neutralAriaLabel);
        state.textContent = detail || sourceLabel;
    };
    const meta = data.storage_plan_meta && typeof data.storage_plan_meta === 'object' ? data.storage_plan_meta : {};
    let planTs = Number(meta.generated_at_ts ?? meta.ts ?? data.storage_plan_ts ?? 0);
    if (planTs > 1e12) planTs /= 1000;
    const stale = data.storage_plan_stale === true || meta.stale === true || meta.fresh === false
        || (planTs > 0 && Date.now() / 1000 - planTs > 1800);
    if (stale) {
        clear('stale', 'SoC-Prognose veraltet');
        return;
    }
    const series = storageSparklineSeries(data);
    if (!['bound', 'target_only'].includes(series.state)) {
        const unavailable = storageSparklineUnavailableDisplay(data, series);
        clear(unavailable.curveState, unavailable.text);
        return;
    }
    const plannedMarket = series.source === 'market_planned_soc';
    if (plannedMarket) {
        sourceLabel = 'SoC-Prognose mit Marktplan';
        sourceDetail = 'Erwarteter Ladestand mit festgelegtem Halten und Nachladen';
        const view = marketSocDisplay(data);
        wrap._marketExpiryTimer = setTimeout(() => expireConfirmedMarketSoc(data), Math.max(1, view.expiresAt - Date.now()));
    }
    const plannedDirectMarketing = series.source === 'direct_marketing_planned_soc';
    if (plannedDirectMarketing) {
        sourceLabel = 'DV-SoC · geplant';
        sourceDetail = 'Erwarteter Speicherstand nach dem DV-Plan; die tatsächliche Ausführung wird separat geprüft';
        if (data.direct_marketing_trajectory.slots.some(slot => slot.pv_operating_projection?.soc_projection_basis === 'conditional_weather_auto')) {
            sourceDetail += '. Ohne veröffentlichte Strompreise ist der Verlauf vorläufig unter E3DC-AUTO und Wetterpotential berechnet';
        }
        forecastLine.setAttribute('stroke-dasharray', '4 3');
    } else {
        forecastLine.removeAttribute('stroke-dasharray');
    }
    const domainPoints = series.forecast.concat(series.target).filter(Boolean);
    const axisPoints = (series.state === 'target_only' ? series.target : series.forecast).filter(Boolean);
    const minTs = axisPoints[0].ts;
    const maxTs = axisPoints[axisPoints.length - 1].ts;
    let minSoc = Math.min(...domainPoints.map(point => point.soc));
    let maxSoc = Math.max(...domainPoints.map(point => point.soc));
    const minSpan = 12;
    if (maxSoc - minSoc < minSpan) {
        const center = (minSoc + maxSoc) / 2;
        minSoc = Math.max(0, center - minSpan / 2);
        maxSoc = Math.min(100, minSoc + minSpan);
        minSoc = Math.max(0, maxSoc - minSpan);
    } else {
        const pad = Math.min(4, (maxSoc - minSoc) * 0.08);
        minSoc = Math.max(0, minSoc - pad);
        maxSoc = Math.min(100, maxSoc + pad);
    }
    const domain = {minTs, maxTs, minSoc, maxSoc};
    if (plannedMarket) renderMarketSparklineSegments(forecastLine, series.forecast, domain);
    else forecastLine.setAttribute('points', storageSparklineSvgPoints(series.forecast, domain));
    targetLine.setAttribute('points', storageSparklineSvgPoints(
        series.target.filter(point => point.ts >= minTs && point.ts <= maxTs),
        domain
    ));
    if (series.state === 'target_only') {
        const unavailable = storageSparklineUnavailableDisplay(data, series);
        wrap.dataset.state = 'target-only';
        wrap.dataset.runtimeState = 'projection-unavailable';
        wrap.dataset.curveSource = 'target_curve';
        state.textContent = 'Sollkurve · SoC-Prognose fehlt' + (marketHint ? '. ' + marketHint : '');
        wrap.title = `Geplanter Soll-SoC (blau). ${unavailable.text}. Die Sollkurve ist keine SoC-Prognose.`
            + (marketHint ? ' ' + marketHint : '');
        wrap.setAttribute('aria-label', wrap.title);
        return;
    }
    wrap.dataset.state = 'fresh';
    wrap.dataset.curveSource = series.source;
    if (plannedMarket) {
        state.textContent = sourceLabel;
        wrap.title = sourceDetail;
        wrap.setAttribute('aria-label', `${sourceLabel}. ${sourceDetail}`);
        wrap.dataset.runtimeState = 'planned';
        return;
    }
    if (marketHint) sourceDetail += '. ' + marketHint;
    if (plannedDirectMarketing) {
        const execution = storageSparklineProjectionDisplay(data);
        const executionText = execution ? execution.text : 'Aktuelle Ausführung wird getrennt bewertet';
        wrap.dataset.runtimeState = execution ? execution.projectionStage || 'unconfirmed' : 'unconfirmed';
        state.textContent = sourceLabel;
        wrap.title = `${sourceDetail}. Aktueller Slot: ${executionText}.`;
        wrap.setAttribute('aria-label', `${sourceLabel}. ${sourceDetail}. Aktueller Slot: ${executionText}.`);
        return;
    }
    const runtime = storageDispatchRuntimeForDisplay(data);
    const runtimePresent = data.storage_dispatch_runtime && typeof data.storage_dispatch_runtime === 'object';
    if (runtime) {
        const commandsAllowed = runtime.selected === true
            && runtime.executable === true
            && runtime.commands_allowed === true;
        const budgetW = Math.max(0, Number(runtime.charge_budget_w) || 0, Number(runtime.export_budget_w) || 0);
        wrap.dataset.runtimeState = commandsAllowed ? 'allowed' : 'blocked';
        state.textContent = commandsAllowed ? `${sourceLabel} · aktiv` : `${sourceLabel} · gebunden`;
        const owner = typeof runtime.owner === 'string' && runtime.owner ? runtime.owner : 'unbekannt';
        const detail = commandsAllowed
            ? `Ausführung freigegeben${budgetW > 0 ? ` · Budget ${Math.round(budgetW).toLocaleString('de-DE')} W` : ''}`
            : `Ausführung gesperrt${runtime.block_reason_code ? ` · ${runtime.block_reason_code}` : ''}`;
        wrap.title = `${sourceDetail} aus ${series.planId} · Sollkurve gestrichelt · Owner ${owner} · ${detail}`;
        wrap.setAttribute('aria-label', `${sourceLabel}. ${sourceDetail}. Owner ${owner}. ${detail}`);
    } else if (runtimePresent) {
        wrap.dataset.runtimeState = 'mismatch';
        wrap.title = `${sourceDetail} aus ${series.planId}; Runtime nicht an diese Planrevision gebunden.`;
        wrap.setAttribute('aria-label', `${sourceLabel}. ${sourceDetail}. Runtime nicht an diese Planrevision gebunden.`);
        state.textContent = `${sourceLabel} · Runtime ungebunden`;
    } else {
        wrap.dataset.runtimeState = 'missing';
        wrap.title = `${sourceDetail} aus ${series.planId}; Sollkurve gestrichelt.`;
        wrap.setAttribute('aria-label', `${sourceLabel}. ${sourceDetail}. Sollkurve gestrichelt.`);
        state.textContent = sourceLabel;
    }
}

async function postDirectMarketingDashboardAction(fields) {
    const form = new FormData();
    Object.entries(fields || {}).forEach(([key, value]) => form.append(key, String(value)));
    form.append('csrf_token', String(window.E3DC_CSRF_TOKEN || ''));
    const response = await fetch('index.php', {
        method: 'POST',
        headers: {'X-Requested-With': 'XMLHttpRequest'},
        body: form
    });
    let payload = null;
    try { payload = await response.json(); } catch (error) { payload = null; }
    if (!response.ok || !payload || payload.success !== true) {
        throw new Error(payload?.error || `HTTP ${response.status}`);
    }
    return payload;
}

async function toggleDirectMarketingAuxInverterShellyLock(button) {
    if (!button || button.disabled) return;
    const state = getDirectMarketingAuxInverterShellyState(window._storageLiveData || {}) || {};
    const currentlyLocked = state.manual_locked === true || button.getAttribute('aria-pressed') === 'true';
    const nextLocked = !currentlyLocked;
    button.disabled = true;
    try {
        await postDirectMarketingDashboardAction({
            action: 'set_direct_marketing_aux_inverter_shelly_lock',
            locked: nextLocked ? '1' : '0'
        });
        window._directMarketingAuxInverterShellyState = {
            ...state,
            manual_locked: nextLocked,
            status: nextLocked ? 'manual_locked' : (state.desired_wr_on === false ? 'wr_off' : 'wr_on')
        };
        updateEnergyFlowAuxInverterShellyBadge(window._storageLiveData || {});
    } catch (error) {
        window.alert(`Zusatz-WR-Sperre konnte nicht gespeichert werden: ${error.message}`);
    } finally {
        button.disabled = false;
    }
}

function initMobileStorageCurveTrigger() {
    const strip = document.getElementById('m-storage-strip');
    if (!strip) return;
    const openCurve = () => {
        if (typeof showStorageCurveModal === 'function') showStorageCurveModal();
    };
    strip.addEventListener('click', openCurve);
    strip.addEventListener('keydown', event => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        openCurve();
    });
}

function formatRingPower(w, compact = false) {
    w = Math.abs(parseFloat(w));
    if (!Number.isFinite(w)) return 'unbekannt';
    if (w >= 1000) {
        const digits = compact ? 1 : 1;
        return (w / 1000).toLocaleString('de-DE', {minimumFractionDigits: digits, maximumFractionDigits: digits}) + ' kW';
    }
    return Math.round(w).toLocaleString('de-DE') + ' W';
}

function setRingText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
}

function setRingSegment(id, value, maxValue, maxLength, dashOffset) {
    const el = document.getElementById(id);
    if (!el) return;
    const raw = Math.abs(parseFloat(value) || 0);
    if (raw < 20 || maxValue <= 0) {
        el.style.strokeDasharray = '0 100';
        el.style.opacity = '0';
        return;
    }
    const length = Math.max(3, Math.min(maxLength, (raw / maxValue) * maxLength));
    el.style.strokeDasharray = length.toFixed(1) + ' ' + (100 - length).toFixed(1);
    el.style.strokeDashoffset = String(dashOffset);
    el.style.opacity = '0.96';
}

function setRingPathSegment(id, length, offset) {
    const el = document.getElementById(id);
    if (!el) return;
    if (!Number.isFinite(length) || length <= 0.1) {
        el.style.strokeDasharray = '0 100';
        el.style.strokeDashoffset = '0';
        el.style.opacity = '0';
        return;
    }
    const len = Math.max(2.2, Math.min(96, length));
    el.style.strokeDasharray = len.toFixed(1) + ' ' + (100 - len).toFixed(1);
    el.style.strokeDashoffset = String(-(offset || 0));
    el.style.opacity = '0.96';
}

function setRingStackSegments(segments, totalValue, maxLength = 86, gap = 1.4) {
    const active = segments
        .map(s => ({...s, value: Math.max(0, Math.abs(parseFloat(s.value) || 0))}))
        .filter(s => s.value >= 20);

    segments.forEach(s => setRingPathSegment(s.id, 0, 0));
    if (!Number.isFinite(totalValue) || !active.length) return;

    const total = Math.max(1000, totalValue || active.reduce((sum, s) => sum + s.value, 0));
    const available = Math.max(18, maxLength - Math.max(0, active.length - 1) * gap);
    let offset = 0;
    active.forEach((s, idx) => {
        const remaining = Math.max(0, maxLength - offset);
        const proportional = (s.value / total) * available;
        const length = idx === active.length - 1
            ? Math.min(remaining, Math.max(2.2, proportional))
            : Math.min(remaining, Math.max(2.2, proportional));
        setRingPathSegment(s.id, length, offset);
        offset += length + gap;
    });
}

function setRingRow(id, text, visible = true, muted = false) {
    const row = document.getElementById(id);
    if (!row) return;
    row.style.display = visible ? '' : 'none';
    row.classList.toggle('muted-zero', !!muted);
    const span = row.querySelector('span');
    if (span) span.textContent = text;
}

function placeRingRow(rowId, listId) {
    const row = document.getElementById(rowId);
    const list = document.getElementById(listId);
    if (row && list && row.parentElement !== list) list.appendChild(row);
}

function pickMobileRingVehicle(data) {
    const vehicles = Array.isArray(data && data.vehicles) ? data.vehicles : [];
    if (vehicles.length === 0) return null;
    const plugged = vehicles.find(v => v && (v.is_plugged_in === true || v.is_plugged_in === 1 || v.is_charging === true));
    const withSoc = vehicles.find(v => v && vehicleSocKnown(v));
    return plugged || withSoc || vehicles[0];
}

function updateMobileRingFlow(data, values) {
    if (!document.getElementById('m-flow-ring-view') || !data) return;
    values = values || {};

    const pv = Math.max(0, parseFloat(values.pv));
    const bat = parseFloat(values.bat);
    const grid = parseFloat(values.grid);
    const home = parseFloat(values.home);
    const homeDisplay = (home < 0 ? '−' : '') + formatRingPower(home);
    const wbUnknown = wallboxConfiguredFlag(data, 1) && wallboxObservationUnknown(data, 'wb');
    const wb2Unknown = wallboxConfiguredFlag(data, 2) && wallboxObservationUnknown(data, 'wb2');
    const consumptionKnown = Number.isFinite(home) && !wbUnknown && !wb2Unknown && data.house_includes_unknown_wallbox !== true;
    const wb = Math.max(0, parseFloat(values.wb || 0));
    const wb2 = Math.max(0, parseFloat(values.wb2 || 0));
    const wp = Math.max(0, parseFloat(values.wp || 0));
    const hs = Math.max(0, parseFloat(values.hs || 0));
    const climate = Math.max(0, parseFloat(values.climate ?? data.climate_power_w ?? data.climate ?? 0) || 0);
    const consumption = Math.max(0, home + wallboxDisplayTotal(data) + wp + hs + climate);
    const exportW = grid < -50 ? Math.abs(grid) : 0;
    const importW = grid > 50 ? grid : 0;
    const batCharge = bat > 50 ? bat : 0;
    const batDischarge = bat < -50 ? Math.abs(bat) : 0;
    const wpTotal = wp + hs;
    const inputTotal = pv + batDischarge + importW;
    const outputTotal = home + wpTotal + climate + wallboxDisplayTotal(data) + batCharge + exportW;
    const storageSoc = Number.isFinite(parseFloat(data.soc)) ? Math.max(0, Math.min(100, parseFloat(data.soc))) : null;

    setRingText('m-ring-pv-text', formatRingPower(pv));
    const pvDetail = document.getElementById('m-ring-pv-detail');
    if (pvDetail) {
        const detailHtml = livePvSourceSplitHtml(data, ' · ', true);
        const detailTitle = livePvSourceSplitText(data, '\n', false);
        if (detailHtml) {
            pvDetail.innerHTML = detailHtml;
            pvDetail.style.display = 'block';
            pvDetail.title = detailTitle;
        } else {
            pvDetail.innerHTML = '';
            pvDetail.style.display = 'none';
            pvDetail.title = '';
        }
    }
    setRingText('m-ring-consumption-text', 'Verbrauch: ' + (consumptionKnown ? formatRingPower(consumption) : 'unbekannt'));
    setRingText('m-ring-home-text', wallboxHouseLabel(data, '') + (data.house_includes_unknown_wallbox === true ? ' · ' : '') + homeDisplay);
    setRingText('m-ring-soc', storageSoc !== null ? 'Speicher ' + Math.round(storageSoc) + '%' : 'Speicher unbekannt');
    setRingPathSegment('m-ring-arc-soc', storageSoc !== null ? storageSoc : 0, 0);

    const gridRow = document.getElementById('m-ring-grid-row');
    const gridIcon = document.getElementById('m-ring-grid-icon');
    if (!Number.isFinite(grid)) {
        setRingText('m-ring-grid-text', 'Netz unbekannt');
        if (gridRow) gridRow.style.display = '';
    } else if (exportW > 20) {
        placeRingRow('m-ring-grid-row', 'm-ring-output-list');
        if (gridRow) { gridRow.classList.add('export'); gridRow.classList.remove('import'); }
        if (gridIcon) gridIcon.className = 'fas fa-arrow-right';
        setRingText('m-ring-grid-text', 'Einspeisung ' + formatRingPower(exportW));
        if (gridRow) gridRow.style.display = '';
    } else if (importW > 20) {
        placeRingRow('m-ring-grid-row', 'm-ring-input-list');
        if (gridRow) { gridRow.classList.add('import'); gridRow.classList.remove('export'); }
        if (gridIcon) gridIcon.className = 'fas fa-plug';
        setRingText('m-ring-grid-text', 'Bezug ' + formatRingPower(importW));
        if (gridRow) gridRow.style.display = '';
    } else {
        if (gridRow) { gridRow.classList.remove('export', 'import'); }
        if (gridIcon) gridIcon.className = 'fas fa-arrow-right';
        setRingText('m-ring-grid-text', 'Netz 0 W');
        if (gridRow) gridRow.style.display = 'none';
    }

    const batRow = document.getElementById('m-ring-bat-row');
    const batIcon = document.getElementById('m-ring-bat-icon');
    if (!Number.isFinite(bat)) {
        setRingRow('m-ring-bat-row', 'Speicher unbekannt', true);
    } else if (bat > 50) {
        placeRingRow('m-ring-bat-row', 'm-ring-output-list');
        if (batRow) { batRow.classList.add('charge'); batRow.classList.remove('discharge'); }
        if (batIcon) batIcon.className = 'fas fa-arrow-right-to-bracket';
        setRingRow('m-ring-bat-row', 'in Speicher ' + formatRingPower(bat), true);
    } else if (bat < -50) {
        placeRingRow('m-ring-bat-row', 'm-ring-input-list');
        if (batRow) { batRow.classList.add('discharge'); batRow.classList.remove('charge'); }
        if (batIcon) batIcon.className = 'fas fa-arrow-right-from-bracket';
        setRingRow('m-ring-bat-row', 'aus Speicher ' + formatRingPower(bat), true);
    } else {
        if (batRow) { batRow.classList.remove('charge', 'discharge'); }
        if (batIcon) batIcon.className = 'fas fa-car-battery';
        setRingRow('m-ring-bat-row', 'Speicher ruht', false, true);
    }
    // Gleiche Regel „Haus inkl. …“ wie Energiefluss und Anlagenbild (energyFlowHouseIncludes)
    const ringHouseShown = { wp: !!document.getElementById('f-node-wp'), heater: !!document.getElementById('f-node-hs') };
    setRingRow('m-ring-home-row', energyFlowHouseLabel(energyFlowHouseIncludes(data, ringHouseShown), 'Haus') + ' ' + homeDisplay, !Number.isFinite(home) || home !== 0);
    if (['7', '8'].includes(String(data.wp_type))) {
        setRingRow('m-ring-wp-row', 'WP ' + (data.wp === null || data.wp_power_valid === false ? 'unbekannt' : formatRingPower(data.wp)), true);
    } else {
        setRingRow('m-ring-wp-row', 'WP ' + formatRingPower(wpTotal), wpTotal > 20);
    }
    setRingRow('m-ring-climate-row', 'Klima ' + (data.climate_power_valid === false ? 'unbekannt' : formatRingPower(climate)), data.climate_power_valid === false || climate > 20 || (Array.isArray(data.climate_meters) && data.climate_meters.length > 1));
    setRingRow('m-ring-wb-row', 'WB1 ' + (wbUnknown ? 'unbekannt' : formatRingPower(wb)), wbUnknown || (wallboxConfiguredFlag(data, 1) && Number.isFinite(data.wb)));
    setRingRow('m-ring-wb2-row', 'WB2 ' + (wb2Unknown ? 'unbekannt' : formatRingPower(wb2)), wb2Unknown || (wallboxConfiguredFlag(data, 2) && Number.isFinite(data.wb2)));
    setRingText('m-ring-vehicle', '');

    setRingStackSegments([
        {id: 'm-ring-arc-pv', value: pv},
        {id: 'm-ring-arc-bat-out', value: batDischarge},
        {id: 'm-ring-arc-grid-import', value: importW}
    ], inputTotal, 88, 1.4);
    setRingStackSegments([
        {id: 'm-ring-arc-house', value: home},
        {id: 'm-ring-arc-wp', value: wpTotal},
        {id: 'm-ring-arc-climate', value: climate},
        {id: 'm-ring-arc-wb', value: wallboxFlowPower(data, 'wb', wb)},
        {id: 'm-ring-arc-wb2', value: wallboxFlowPower(data, 'wb2', wb2)},
        {id: 'm-ring-arc-bat-in', value: batCharge},
        {id: 'm-ring-arc-grid-export', value: exportW}
    ].map(segment => consumptionKnown ? segment : {...segment, value: 0}), outputTotal, 88, 1.4);
}

function mobileStoragePct(value, digits = 1) {
    const n = parseFloat(value);
    if (!Number.isFinite(n)) return '--';
    return n.toFixed(digits) + '%';
}

function mobileStoragePower(value) {
    return formatWatts(value).replace(/<[^>]*>?/gm, '');
}

function mobileStorageKwhFromWh(value) {
    const n = parseFloat(value);
    if (!Number.isFinite(n)) return '-- kWh';
    return (n / 1000).toFixed(1) + ' kWh';
}

function mobileStorageAnchorText(anchor) {
    if (!anchor) return '--';
    const time = anchor.t || mobileStorageTime(anchor.ts);
    const soc = mobileStoragePct(anchor.soc, 0);
    return time !== '--' ? time + ' ' + soc : soc;
}

function mobileStorageTime(ts) {
    const raw = parseFloat(ts);
    if (!Number.isFinite(raw) || raw <= 0) return '--';
    const ms = raw > 100000000000 ? raw : raw * 1000;
    return new Date(ms).toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit'});
}

function directMarketingTimestampMs(value) {
    const raw = parseFloat(value);
    if (!Number.isFinite(raw) || raw <= 0) return 0;
    return raw > 100000000000 ? raw : raw * 1000;
}

function directMarketingPlanWindowTimes(windowEntry = {}, nowMs = Date.now()) {
    const formatter = new Intl.DateTimeFormat('de-DE', {
        timeZone: 'Europe/Berlin',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hourCycle: 'h23'
    });
    const localParts = value => {
        const ms = directMarketingTimestampMs(value);
        if (!ms) return null;
        const parts = Object.fromEntries(
            formatter.formatToParts(new Date(ms))
                .filter(part => part.type !== 'literal')
                .map(part => [part.type, part.value])
        );
        const year = parseInt(parts.year, 10);
        const month = parseInt(parts.month, 10);
        const day = parseInt(parts.day, 10);
        const hour = parseInt(parts.hour, 10) % 24;
        const minute = parseInt(parts.minute, 10);
        if (![year, month, day, hour, minute].every(Number.isFinite)) return null;
        return {
            year,
            month,
            day,
            dayIndex: Math.floor(Date.UTC(year, month - 1, day) / 86400000),
            time: String(hour).padStart(2, '0') + ':' + String(minute).padStart(2, '0')
        };
    };
    const startParts = localParts(windowEntry.start_ts);
    const endParts = localParts(windowEntry.end_ts);
    const nowParts = localParts(nowMs);
    const fallbackStart = windowEntry.start_t || mobileStorageTime(windowEntry.start_ts);
    const fallbackEnd = windowEntry.end_t || mobileStorageTime(windowEntry.end_ts);
    if (!startParts || !nowParts) return {start: fallbackStart, end: fallbackEnd};

    const prefixForDay = parts => {
        const delta = parts.dayIndex - nowParts.dayIndex;
        if (delta === 0) return '';
        if (delta === 1) return 'Morgen, ';
        return String(parts.day).padStart(2, '0') + '.'
            + String(parts.month).padStart(2, '0') + '., ';
    };
    const start = prefixForDay(startParts) + startParts.time;
    const end = !endParts
        ? fallbackEnd
        : (endParts.dayIndex === startParts.dayIndex ? '' : prefixForDay(endParts)) + endParts.time;
    return {start, end};
}

function getDirectMarketingPlan(data) {
    if (data && data.direct_marketing && typeof data.direct_marketing === 'object') return data.direct_marketing;
    if (data && data.storage_plan_meta && data.storage_plan_meta.direct_marketing && typeof data.storage_plan_meta.direct_marketing === 'object') {
        return data.storage_plan_meta.direct_marketing;
    }
    if (window._directMarketingPlan && typeof window._directMarketingPlan === 'object') return window._directMarketingPlan;
    return null;
}

function getDirectMarketingMonitor(data) {
    if (data && data.direct_marketing_monitor && typeof data.direct_marketing_monitor === 'object') return data.direct_marketing_monitor;
    if (data && data.storage_plan_meta && data.storage_plan_meta.direct_marketing_monitor && typeof data.storage_plan_meta.direct_marketing_monitor === 'object') {
        return data.storage_plan_meta.direct_marketing_monitor;
    }
    if (window._directMarketingMonitor && typeof window._directMarketingMonitor === 'object') return window._directMarketingMonitor;
    return null;
}

function getDirectMarketingDailyReport(data) {
    if (data && data.direct_marketing_daily_report && typeof data.direct_marketing_daily_report === 'object') return data.direct_marketing_daily_report;
    if (data && data.storage_plan_meta && data.storage_plan_meta.direct_marketing_daily_report && typeof data.storage_plan_meta.direct_marketing_daily_report === 'object') {
        return data.storage_plan_meta.direct_marketing_daily_report;
    }
    if (window._directMarketingDailyReport && typeof window._directMarketingDailyReport === 'object') return window._directMarketingDailyReport;
    return null;
}

function getDirectMarketingAuxInverterShellyState(data) {
    if (data && data.direct_marketing_aux_inverter_shelly && typeof data.direct_marketing_aux_inverter_shelly === 'object') {
        return data.direct_marketing_aux_inverter_shelly;
    }
    if (data && data.storage_plan_meta && data.storage_plan_meta.direct_marketing_aux_inverter_shelly && typeof data.storage_plan_meta.direct_marketing_aux_inverter_shelly === 'object') {
        return data.storage_plan_meta.direct_marketing_aux_inverter_shelly;
    }
    if (window._directMarketingAuxInverterShellyState && typeof window._directMarketingAuxInverterShellyState === 'object') {
        return window._directMarketingAuxInverterShellyState;
    }
    return null;
}

function getMarketValueSolar(data) {
    if (data && data.market_value_solar && typeof data.market_value_solar === 'object') return data.market_value_solar;
    if (data && data.storage_plan_meta && data.storage_plan_meta.market_value_solar && typeof data.storage_plan_meta.market_value_solar === 'object') {
        return data.storage_plan_meta.market_value_solar;
    }
    if (window._marketValueSolar && typeof window._marketValueSolar === 'object') return window._marketValueSolar;
    return null;
}

function marketValueSolarStatusLabel(status) {
    const labels = {
        preliminary: 'vorläufig',
        disabled: 'deaktiviert',
        missing_credentials: 'Zugangsdaten fehlen',
        unavailable: 'nicht verfügbar'
    };
    return labels[status] || 'nicht verfügbar';
}

function formatMarketValueSolarSummary(report, compact = false) {
    if (!report || typeof report !== 'object') return '';
    const value = parseFloat(report.solar_weighted_market_value_ct);
    const reasons = {
        missing_netztransparenz_credentials: 'Zugangsdaten fehlen',
        netztransparenz_token_failed: 'Netztransparenz-Anmeldung nicht verfügbar',
        netztransparenz_solar_failed: 'Solar-Hochrechnung nicht verfügbar',
        no_parseable_solar_slots: 'keine lesbare Solar-Hochrechnung',
        smard_fetch_failed: 'SMARD-Preise nicht verfügbar',
        no_parseable_smard_prices: 'keine lesbaren SMARD-Preise',
        incomplete_spot_prices: 'SMARD-Preise unvollständig',
        no_solar_data: 'keine Solar-Hochrechnung',
        no_solar_energy: 'keine Solarenergie im Zeitraum'
    };
    const reason = reasons[report.error] || '';
    const status = report.solar_weighted_market_value_ct == null && report.enabled !== false
        ? 'nicht verfügbar' + (reason ? ' – ' + reason : '')
        : marketValueSolarStatusLabel(report.status);
    const prefix = compact ? 'MW Solar' : 'Marktwert Solar';
    if (Number.isFinite(value)) {
        const formatted = value.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' ct/kWh';
        return `${prefix}: ${formatted}${status ? ' (' + status + ')' : ''}`;
    }
    if (status) return `${prefix}: ${status}`;
    return '';
}

function formatMarketValueSolarTitle(report) {
    if (!report || typeof report !== 'object') return '';
    const lines = [formatMarketValueSolarSummary(report, false)];
    if (report.month) lines.push('Monat: ' + report.month);
    if (report.method) lines.push('Methode: ' + report.method);
    if (report.control_effect) lines.push('Regelwirkung: ' + report.control_effect);
    if (report.enabled === false) lines.push('Monitor ist deaktiviert.');
    if (report.status === 'missing_credentials') lines.push('Netztransparenz Client-ID/Secret fehlen.');
    const slots = report.slots && typeof report.slots === 'object' ? report.slots : {};
    if (slots.matched != null && slots.solar != null) lines.push('Slots: ' + slots.matched + '/' + slots.solar);
    const quality = report.quality && typeof report.quality === 'object' ? report.quality : {};
    if (quality.completeness_pct != null) lines.push('Abdeckung: ' + parseFloat(quality.completeness_pct).toLocaleString('de-DE', {maximumFractionDigits: 1}) + ' %');
    if (report.preliminary && report.enabled !== false) lines.push('Experimenteller Monatswert-Trend; maßgeblich bleibt der amtliche Monatsmarktwert.');
    return lines.filter(Boolean).join('\n');
}

function directMarketingNormalizeMode(mode) {
    const normalized = String(mode || 'off').trim().toLowerCase().replace(/[-\s]+/g, '_');
    if (normalized === 'eco+' || normalized === 'ecoplus') return 'eco_plus';
    return normalized;
}

function directMarketingExplicitlyDisabled(plan, monitor) {
    const monitorState = String((monitor && monitor.state) || '').toLowerCase();
    const monitorMode = directMarketingNormalizeMode(monitor && monitor.mode);
    const planMode = directMarketingNormalizeMode(plan && plan.mode);
    const planReason = String((plan && plan.reason) || '').toLowerCase();
    const monitorHasMode = Boolean(monitor && Object.prototype.hasOwnProperty.call(monitor, 'mode'));
    const planHasMode = Boolean(plan && Object.prototype.hasOwnProperty.call(plan, 'mode'));
    const blockedReasons = Array.isArray(plan && plan.blocked_reasons)
        ? plan.blocked_reasons.map(reason => String(reason || '').toLowerCase())
        : [];
    return Boolean(
        (monitor && monitor.enabled === false)
        || monitorState === 'off'
        || (monitorHasMode && monitorMode === 'off')
        || (planHasMode && planMode === 'off')
        || planReason === 'disabled'
        || blockedReasons.includes('disabled')
    );
}

function isDirectMarketingVisible(data, plan, monitor) {
    if (directMarketingExplicitlyDisabled(plan, monitor)) return false;
    if (data && data.direct_marketing_active === true) return true;
    if (monitor && monitor.enabled === true) return true;
    const mode = directMarketingNormalizeMode((monitor && monitor.mode) || (plan && plan.mode));
    return ['safe', 'eco', 'eco_plus', 'arbitrage'].includes(mode);
}

function directMarketingModeLabel(mode) {
    const normalized = directMarketingNormalizeMode(mode);
    if (normalized === 'safe') return 'Safe';
    if (normalized === 'eco') return 'Eco';
    if (normalized === 'eco_plus') return 'Eco+';
    if (normalized === 'arbitrage') return 'Arbitrage';
    return 'aus';
}

function directMarketingIsHoldAction(action) {
    return [
        'eco_plus_negative_headroom_hold',
        'keep_headroom',
        'arbitrage_keep_headroom',
        'policy_headroom_hold',
        'policy_charge_block_wait',
        'direct_marketing_charge_block_wait',
        'charge_block_wait'
    ].includes(String(action || '').toLowerCase());
}

function directMarketingRuntimePhysicalAction(data = {}) {
    const runtime = storageDispatchRuntimeForDisplay(data);
    if (!runtime || String(runtime.owner || '').toLowerCase() !== 'storage_manager') return null;
    const invariant = runtime.plan_runtime_selection_invariant;
    const phase5 = runtime.phase5 && typeof runtime.phase5 === 'object' ? runtime.phase5 : {};
    const requested = runtime.requested && typeof runtime.requested === 'object' ? runtime.requested : {};
    if (
        !invariant
        || invariant.valid !== true
        || phase5.schema_version !== 'storage_dispatch_phase5_v1'
        || runtime.selected !== true
        || runtime.executable !== true
        || runtime.commands_allowed !== true
        || requested.dispatch_authorized !== true
        || (requested.confirmed !== true && !(requested.hardware_effect === true && requested.issued === true))
        || requested.hardware_effect !== true
    ) {
        return null;
    }

    const runtimeSlot = (Array.isArray(data.storage_sim_curve) ? data.storage_sim_curve : []).find(point => (
        point && typeof point === 'object'
        && point.plan_id === runtime.plan_id
        && point.slot_id === runtime.slot_id
    ));
    const runtimeStartMs = directMarketingTimestampMs(runtimeSlot && runtimeSlot.ts);
    const runtimeEndMs = directMarketingTimestampMs(runtimeSlot && runtimeSlot.end_ts);

    const actualAction = String(runtime.actual_manager_action || '').toUpperCase();
    const phase5Action = String(phase5.selected_action || '').toUpperCase();
    const candidateAction = String(runtime.candidate && runtime.candidate.action || '').toUpperCase();
    const chargeBlockActions = new Set([
        'CHARGE_BLOCK_WAIT',
        'DIRECT_MARKETING_CHARGE_BLOCK_WAIT',
        'DIRECT_MARKETING_CHARGE_BLOCK_WAIT_SAFE_FALLBACK'
    ]);
    if (
        chargeBlockActions.has(actualAction)
        && chargeBlockActions.has(phase5Action)
    ) {
        const request = phase5.request && typeof phase5.request === 'object' ? phase5.request : {};
        const target = request.target && typeof request.target === 'object' ? request.target : {};
        const readback = runtime.readback && typeof runtime.readback === 'object' ? runtime.readback : {};
        const readbackValues = readback.values && typeof readback.values === 'object' ? readback.values : {};
        const translation = phase5.translation && typeof phase5.translation === 'object'
            ? phase5.translation
            : {};
        const boundedReadback = request.bounded_zero_readback && typeof request.bounded_zero_readback === 'object'
            ? request.bounded_zero_readback
            : {};
        const boundedZeroW = Math.max(
            0,
            parseFloat(
                translation.bounded_zero_readback_max_w
                ?? boundedReadback.accepted_readback_max_w
                ?? 0
            ) || 0
        );
        const requestedZeroCharge = target.limits_used === true
            && parseFloat(target.max_charge_w) === 0;
        const confirmedZeroCharge = readback.confirmed === true
            && readback.fresh === true
            && readbackValues.limits_used === true
            && Number.isFinite(parseFloat(readbackValues.max_charge_w))
            && parseFloat(readbackValues.max_charge_w) >= 0
            && parseFloat(readbackValues.max_charge_w) <= boundedZeroW;
        if (!requestedZeroCharge || !confirmedZeroCharge) return null;
        const chargeBlock = phase5.charge_block_contract && typeof phase5.charge_block_contract === 'object'
            ? phase5.charge_block_contract
            : {};
        const sourceWindow = chargeBlock.source_window && typeof chargeBlock.source_window === 'object'
            ? chargeBlock.source_window
            : {};
        const schema = String(chargeBlock.schema || '');
        const allowedSchemas = new Set([
            'phase5_direct_marketing_default_charge_guard_v1',
            'phase5_charge_block_wait_contract_v1',
            'phase5_pv_store_wait_charge_block_v1',
            'phase5_direct_marketing_restrictive_fallback_v1'
        ]);
        const canonicalAction = String(
            chargeBlock.canonical_direct_marketing_action || sourceWindow.action || candidateAction
        ).toUpperCase();
        const defaultPvStoreGuard = schema === 'phase5_direct_marketing_default_charge_guard_v1';
        const identityValid = chargeBlock.valid === true
            && allowedSchemas.has(schema)
            && (!chargeBlock.plan_id || chargeBlock.plan_id === runtime.plan_id)
            && (!chargeBlock.slot_id || chargeBlock.slot_id === runtime.slot_id)
            && (!sourceWindow.slot_id || sourceWindow.slot_id === runtime.slot_id)
            && (!defaultPvStoreGuard || (
                chargeBlock.charge_authorized === false
                && candidateAction === 'PV_STORE'
                && canonicalAction === 'PV_STORE'
            ));
        const sourceStartMs = directMarketingTimestampMs(sourceWindow.start_ts_ms || sourceWindow.start_ts);
        const sourceEndMs = directMarketingTimestampMs(sourceWindow.end_ts_ms || sourceWindow.end_ts);
        const sourceBoundsValid = !sourceStartMs && !sourceEndMs
            ? true
            : Boolean(
                sourceStartMs > 0
                && sourceEndMs > sourceStartMs
                && runtimeStartMs === sourceStartMs
                && runtimeEndMs === sourceEndMs
            );
        if (!identityValid || !sourceBoundsValid) return null;
        return {
            action: 'charge_block_wait',
            rawAction: phase5Action,
            holdActive: true,
            hardwareEffect: true,
            planId: runtime.plan_id,
            slotId: runtime.slot_id,
            startTs: sourceStartMs || runtimeStartMs,
            endTs: sourceEndMs || runtimeEndMs
        };
    }

    const displayActions = {
        PV_STORE: 'eco_plus_store_pv_candidate',
        DV_CURVE_CHARGE: 'eco_plus_curve_charge_candidate',
        ECONOMIC_EXPORT: 'eco_plus_export_candidate',
        HEADROOM_EXPORT: 'policy_headroom_export'
    };
    const action = displayActions[actualAction] || '';
    return action ? {
        action,
        rawAction: actualAction,
        holdActive: false,
        hardwareEffect: true,
        planId: runtime.plan_id,
        slotId: runtime.slot_id,
        startTs: runtimeStartMs,
        endTs: runtimeEndMs
    } : null;
}

function directMarketingActionLabel(action) {
    const normalized = String(action || '').toLowerCase();
    const labels = {
        negative_price_market_window: 'Marktfenster ohne eigene Speicheraktion',
        keep_headroom: 'Speicherplatz freihalten',
        safe_house_supply: 'Haus versorgen',
        eco_plus_house_supply: 'Haus versorgen',
        eco_plus_negative_headroom_hold: 'Speicherplatz halten',
        eco_plus_store_pv_candidate: 'PV speichern',
        eco_plus_curve_charge_candidate: 'Kurvenladung im E3DC-AUTO-Rahmen',
        eco_plus_export_candidate: 'Verkaufskandidat',
        arbitrage_keep_headroom: 'Speicherplatz freihalten',
        arbitrage_grid_charge_candidate: 'Netzladekandidat',
        arbitrage_export_candidate: 'Verkaufskandidat',
        policy_headroom_hold: 'Speicherplatz halten',
        policy_headroom_export: 'Speicherplatz schaffen',
        policy_charge_block_wait: 'Speicherplatz halten',
        direct_marketing_charge_block_wait: 'Speicherplatz halten',
        charge_block_wait: 'Speicherplatz halten',
        policy_force_charge_pv: 'PV speichern',
        policy_force_export: 'Hochpreisverkauf',
        policy_hold: 'Energie halten',
        policy_normal: 'E3DC-Freilauf'
    };
    return labels[normalized] || 'Unbekannte Aktion';
}

function directMarketingWindowText(windowEntry) {
    if (!windowEntry || typeof windowEntry !== 'object') return '';
    const start = windowEntry.start_t || mobileStorageTime(windowEntry.start_ts);
    const end = windowEntry.end_t || mobileStorageTime(windowEntry.end_ts);
    const action = directMarketingActionLabel(windowEntry.action);
    const price = Number.isFinite(parseFloat(windowEntry.avg_market_ct))
        ? parseFloat(windowEntry.avg_market_ct).toFixed(2).replace('.', ',') + ' ct/kWh'
        : '';
    return [start + '-' + end, action, price].filter(Boolean).join(' ');
}

function directMarketingBlockerLabel(reason) {
    const normalized = String(reason || '').toLowerCase();
    const labels = {
        disabled: 'ausgeschaltet',
        config_disabled: 'Config aus',
        plan_missing: 'Plan fehlt',
        plan_inactive: 'Plan inaktiv',
        commands_not_allowed: 'Beobachtung: keine Befehle',
        plan_expired: 'Plan abgelaufen',
        no_timeline: 'keine Preisdaten',
        market_price_missing: 'Marktpreis fehlt',
        direct_market_price_missing: 'Direktmarktpreis fehlt',
        stale_market_price: 'Preisdaten veraltet',
        unsupported_price_resolution: 'Preisauflösung unpassend',
        unsupported_settlement_basis: 'Abrechnungsbasis nur zur Analyse',
        no_current_window: 'kein aktuelles Fenster',
        no_candidate_windows: 'keine Fenster',
        window_observe_only: 'nur Beobachtung',
        export_not_enabled: 'Einspeisung aus',
        grid_charge_not_enabled: 'Netzladen aus',
        arbitrage_experimental_disabled: 'Arbitrage gesperrt',
        profit_below_threshold: 'Marge zu klein',
        pv_shift_below_threshold_for_export: 'PV-Verschiebespread unter Freigabeschwelle',
        pv_shift_below_threshold_for_pv_store: 'PV-Speicher-Spread unter Freigabeschwelle',
        low_price_headroom: 'Speicherplatz vor PV-Speichern',
        negative_price_headroom: 'Speicherplatz vor Negativpreis',
        pv_store_headroom_prioritized: 'Speicherplatz für PV-Speichern priorisiert',
        negative_price_headroom_prioritized: 'Speicherplatz für Negativpreis priorisiert',
        export_energy_prioritized: 'Verkaufsenergie auf beste Fenster verteilt',
        pv_store_energy_budget_prioritized: 'PV-Ladeenergie auf beste Fenster verteilt',
        pv_store_not_enabled: 'PV-Speichern aus',
        pv_store_grid_import_guard: 'PV-Speichern: Netzbezug',
        pv_store_surplus_below_min: 'PV-Überschuss zu klein',
        pv_store_dc_surplus_below_min: 'E3DC-DC-PV zu klein',
        pv_store_charge_power_below_min: 'PV-Speichern unter Minimum',
        negative_headroom_disabled: 'Speicherplatz vor Negativpreis aus',
        negative_price_export_allowed: 'Negativpreis-Verkauf erlaubt',
        negative_headroom_already_available: 'Speicherplatz bereits frei',
        reserve_floor_reached: 'Reserve erreicht',
        wallbox_active: 'Wallbox aktiv',
        target_soc_reached: 'Ziel-SoC erreicht',
        house_connection_limited: 'Hausanschluss limitiert',
        grid_charge_power_below_min: 'Netzladen unter Minimum',
        export_power_below_min: 'Einspeisung unter Minimum',
        export_headroom_limited: 'Verkaufsreserve limitiert',
        controller_owner_mismatch: 'Regler-Konflikt',
        plan_owner_mismatch: 'Planregler ungültig',
        contract_version_mismatch: 'Vertrag-Version falsch',
        mode_mismatch: 'Modus passt nicht'
    };
    if (normalized.startsWith('blocked by margin:')) {
        const match = normalized.match(/expected\s+profit\s+(-?\d+(?:\.\d+)?)\s+eur\s*<\s*threshold\s+(-?\d+(?:\.\d+)?)\s+eur/);
        const threshold = match ? parseFloat(match[2]) : NaN;
        return Number.isFinite(threshold)
            ? 'Mindestgewinn knapp nicht erreicht: erwarteter Gewinn unter ' + threshold.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' €'
            : 'Mindestgewinn knapp nicht erreicht';
    }
    if (normalized === 'economic_export_window_profit_below_user_minimum') return 'Mindestgewinn knapp nicht erreicht';
    if (normalized === 'economic_export_policy_not_executable') return 'Verkaufsregel aktuell nicht ausführbar';
    if (normalized === 'policy_contract_blocked') return 'Ausführungsvertrag nicht freigegeben';
    if (normalized.startsWith('price_quality_blocked:')) return 'Preisqualität blockiert';
    if (normalized.startsWith('live_values_missing:')) return 'Live-Messwert fehlt';
    return labels[normalized] || ('Nicht übersetzter Diagnosecode: ' + String(reason));
}

function directMarketingProjectedReasonLabel(entry) {
    if (entry && typeof entry === 'object') {
        const code = String(entry.code || '');
        if (code.toLowerCase() === 'economic_export_window_profit_below_user_minimum') {
            const threshold = parseFloat(entry.minimum_profit_eur);
            return Number.isFinite(threshold)
                ? 'Mindestgewinn knapp nicht erreicht: erwarteter Gewinn unter ' + threshold.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' €'
                : 'Mindestgewinn knapp nicht erreicht';
        }
        return directMarketingBlockerLabel(code);
    }
    return directMarketingBlockerLabel(entry);
}

function directMarketingReasonGroups(monitor) {
    monitor = monitor && typeof monitor === 'object' ? monitor : {};
    const typed = ['global_gate_blockers', 'candidate_rejections', 'allocation_diagnostics']
        .some(key => Array.isArray(monitor[key]));
    if (typed) {
        return {
            blockers: (monitor.global_gate_blockers || []).map(directMarketingProjectedReasonLabel),
            candidates: (monitor.candidate_rejections || []).map(directMarketingProjectedReasonLabel),
            diagnostics: (monitor.allocation_diagnostics || []).map(directMarketingProjectedReasonLabel)
        };
    }
    const diagnostics = new Set(['export_energy_prioritized', 'pv_store_energy_budget_prioritized']);
    const groups = {blockers: [], candidates: [], diagnostics: []};
    (Array.isArray(monitor.blocked_reasons) ? monitor.blocked_reasons : []).forEach(reason => {
        const normalized = String(reason || '').toLowerCase();
        if (diagnostics.has(normalized)) groups.diagnostics.push(directMarketingBlockerLabel(reason));
        else if (normalized.startsWith('blocked by margin:') || normalized === 'profit_below_threshold') groups.candidates.push(directMarketingBlockerLabel(reason));
        else groups.blockers.push(directMarketingBlockerLabel(reason));
    });
    return groups;
}

function directMarketingSelectedExportKwh(plan) {
    plan = plan && typeof plan === 'object' ? plan : {};
    const decisions = [];
    if (plan.policy_decision && typeof plan.policy_decision === 'object') decisions.push(plan.policy_decision);
    if (Array.isArray(plan.policy_timeline)) decisions.push(...plan.policy_timeline);
    const seen = new Set();
    let energyWh = 0;
    decisions.forEach(decision => {
        if (!decision || typeof decision !== 'object' || decision.commands_allowed !== true) return;
        const selected = decision.selected_window && typeof decision.selected_window === 'object' ? decision.selected_window : null;
        const execution = decision.execution_window && typeof decision.execution_window === 'object' ? decision.execution_window : null;
        if (!selected || !execution) return;
        const action = String(selected.action || execution.action || '').toLowerCase();
        if (!['eco_plus_export_candidate', 'arbitrage_export_candidate'].includes(action)) return;
        const start = parseFloat(execution.start_ts || selected.start_ts || decision.start_ts || 0);
        const end = parseFloat(execution.end_ts || selected.end_ts || decision.end_ts || 0);
        const powerW = Math.max(0, parseFloat((decision.storage_budget || {}).export_budget_w ?? execution.max_power_w ?? selected.max_power_w ?? 0) || 0);
        const key = [decision.slot_id || '', selected.window_id || selected.market_window_id || '', start, end, powerW].join('|');
        if (seen.has(key) || !(end > start) || powerW <= 0) return;
        seen.add(key);
        energyWh += powerW * ((end - start) / 3600000);
    });
    return energyWh > 0 ? energyWh / 1000 : 0;
}

function directMarketingBlockerSummary(reasons, limit = 2) {
    if (!Array.isArray(reasons) || !reasons.length) return '';
    const labels = reasons
        .map(directMarketingBlockerLabel)
        .filter(Boolean)
        .filter((label, idx, arr) => arr.indexOf(label) === idx);
    if (!labels.length) return '';
    const shown = labels.slice(0, limit);
    const rest = labels.length - shown.length;
    return shown.join(', ') + (rest > 0 ? ` +${rest}` : '');
}

function directMarketingProfitText(value) {
    const n = parseFloat(value);
    if (!Number.isFinite(n)) return '';
    const prefix = n >= 0 ? '+' : '';
    return prefix + n.toFixed(2).replace('.', ',') + ' ct/kWh';
}

function directMarketingSalesWindowContract(monitor, plan) {
    monitor = monitor && typeof monitor === 'object' ? monitor : {};
    plan = plan && typeof plan === 'object' ? plan : {};
    const policy = plan.policy_decision && typeof plan.policy_decision === 'object'
        ? plan.policy_decision
        : {};
    const selected = policy.selected_window && typeof policy.selected_window === 'object'
        ? policy.selected_window
        : {};
    const action = String(monitor.current_action || selected.action || '').toLowerCase();
    const candidate = action === 'eco_plus_export_candidate' || action === 'arbitrage_export_candidate';
    const targetState = String(monitor.policy_target_state || policy.dv_target_state || '').toUpperCase();
    const commandsAllowed = monitor.commands_allowed === true || policy.commands_allowed === true;
    const selectedForExecution = monitor.selected === true || Object.keys(selected).length > 0;
    const executionWindow = policy.execution_window && typeof policy.execution_window === 'object'
        ? policy.execution_window
        : null;
    const executable = monitor.executable === true || executionWindow !== null;
    const storageBudget = policy.storage_budget && typeof policy.storage_budget === 'object'
        ? policy.storage_budget
        : {};
    const exportBudgetW = Math.max(0, parseFloat(
        monitor.policy_export_budget_w != null
            ? monitor.policy_export_budget_w
            : storageBudget.export_budget_w
    ) || 0);
    return {
        action,
        candidate,
        selected: selectedForExecution,
        executable,
        targetState,
        commandsAllowed,
        exportBudgetW,
        active: candidate
            && selectedForExecution
            && executable
            && targetState === 'FORCE_EXPORT'
            && commandsAllowed
            && exportBudgetW > 0
    };
}

function directMarketingMarginGateText(monitor, plan, action = '') {
    monitor = monitor && typeof monitor === 'object' ? monitor : {};
    plan = plan && typeof plan === 'object' ? plan : {};
    const policy = plan.policy_decision && typeof plan.policy_decision === 'object'
        ? plan.policy_decision
        : {};
    const policyEconomics = policy.economics && typeof policy.economics === 'object'
        ? policy.economics
        : {};
    const economics = Object.keys(policyEconomics).length
        ? policyEconomics
        : ((monitor.economics && typeof monitor.economics === 'object')
            ? monitor.economics
            : ((plan.economics && typeof plan.economics === 'object') ? plan.economics : {}));
    const normalized = String(action || monitor.current_action || '').toLowerCase();
    const marginRaw = economics.margin_ct_kwh != null
        ? economics.margin_ct_kwh
        : directMarketingSpreadForAction(normalized, economics);
    const minimumRaw = economics.user_min_margin_ct != null
        ? economics.user_min_margin_ct
        : economics.min_profit_ct_per_kwh;
    const margin = parseFloat(marginRaw);
    const minimum = parseFloat(minimumRaw);
    if (!Number.isFinite(margin)) return '';
    const parts = ['Entscheidungsmarge ' + directMarketingProfitText(margin)];
    if (Number.isFinite(minimum)) {
        parts.push('Mindestmarge ' + directMarketingProfitText(minimum));
        parts.push('Fehlbetrag ' + directMarketingProfitText(Math.max(0, minimum - margin)));
    }
    return parts.join(' | ');
}

function directMarketingKwhText(value) {
    const n = parseFloat(value);
    if (!Number.isFinite(n)) return '';
    return n.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' kWh';
}

function directMarketingTopCountsText(counts, limit = 2, mapper = value => value) {
    if (!counts || typeof counts !== 'object') return '';
    const entries = Object.entries(counts)
        .filter(([, count]) => parseFloat(count) > 0)
        .sort((a, b) => parseFloat(b[1]) - parseFloat(a[1]))
        .slice(0, limit)
        .map(([key, count]) => mapper(key) + ' ' + Math.round(parseFloat(count)));
    return entries.join(', ');
}

function directMarketingHtmlEscape(value) {
    return String(value ?? '').replace(/[&<>"']/g, ch => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    }[ch]));
}

function directMarketingReasonLabel(reason) {
    const normalized = String(reason || '').toLowerCase();
    const labels = {
        low_price: 'Billigpreis',
        negative_price: 'Negativpreis',
        threshold_below_eeg: 'unter EEG-Schwelle',
        profitable_high_price: 'Hochpreis',
        profitable_low_price: 'Billigpreis',
        high_price_house_supply: 'Hochpreis-Hausversorgung',
        neutral_current_house_supply: 'aktueller E3DC-AUTO-Slot',
        neutral_dv_slot: 'normaler E3DC-AUTO-Zeitraum',
        reserve_for_higher_profit: 'für höheres Verkaufsfenster reserviert',
        reserved_for_higher_profit: 'für höheres Verkaufsfenster reserviert',
        higher_profit_reserved: 'für höheres Verkaufsfenster reserviert',
        policy_passive_house_supply: 'expliziter PASSIVE_NORMAL-Vertrag; E3DC-AUTO',
        plan_projection_gap: 'EVIDENCE_LIMIT: keine eindeutige wirksame Slotprojektion',
        plan_projection_overlap: 'EVIDENCE_LIMIT: überlappende wirksame Fenster'
    };
    return labels[normalized] || normalized.replace(/_/g, ' ');
}

function directMarketingWindowVisual(action, executionContract = null) {
    const normalized = String(action || '').toLowerCase();
    if (executionContract && executionContract.runtimeHoldActive === true && executionContract.holdActive === true) {
        return {label: 'Speicherplatz halten', icon: 'fa-lock', color: '#f59e0b'};
    }
    if (normalized === 'negative_price_market_window') {
        return {label: 'Negativpreis-Marktfenster', icon: 'fa-chart-line', color: '#0ea5e9'};
    }
    if (normalized === 'direct_marketing_plan_evidence_gap') {
        return {label: 'Planlücke', icon: 'fa-triangle-exclamation', color: '#ef4444'};
    }
    if (normalized === 'eco_plus_export_candidate' || normalized === 'arbitrage_export_candidate') {
        return executionContract && (executionContract.active || executionContract.planned)
            ? {label: 'Verkaufsfenster', icon: 'fa-arrow-up', color: '#22c55e'}
            : {label: 'Verkaufskandidat', icon: 'fa-search', color: '#94a3b8'};
    }
    if (normalized === 'arbitrage_grid_charge_candidate') {
        return {label: 'Netzladefenster', icon: 'fa-plug', color: '#38bdf8'};
    }
    if (normalized === 'eco_plus_store_pv_candidate') {
        return {label: 'PV speichern', icon: 'fa-battery-half', color: '#f59e0b'};
    }
    if (normalized === 'eco_plus_curve_charge_candidate') {
        return {label: 'Kurvenladung im E3DC-AUTO-Rahmen', icon: 'fa-chart-line', color: '#8b5cf6'};
    }
    if (normalized === 'keep_headroom' || normalized === 'arbitrage_keep_headroom') {
        return {label: 'Speicherplatz freihalten', icon: 'fa-battery-half', color: '#f59e0b'};
    }
    if (directMarketingIsHoldAction(normalized)) {
        if (
            executionContract
            && executionContract.planned
            && !executionContract.holdActive
            && executionContract.targetState === 'HEADROOM_EXPORT'
            && executionContract.exportBudgetW > 0
        ) {
            return {label: 'Speicherplatz schaffen', icon: 'fa-arrow-up', color: '#22c55e'};
        }
        return executionContract && executionContract.holdActive
            ? {label: 'Speicherplatz halten', icon: 'fa-lock', color: '#f59e0b'}
            : {label: 'Speicherplatzreserve', icon: 'fa-battery-empty', color: '#f59e0b'};
    }
    if (normalized === 'safe_house_supply' || normalized === 'eco_plus_house_supply') {
        return {label: 'Hausversorgung', icon: 'fa-home', color: '#a78bfa'};
    }
    return {label: 'Preisfenster', icon: 'fa-clock', color: '#94a3b8'};
}

function directMarketingSpreadForAction(action, economics) {
    const normalized = String(action || '').toLowerCase();
    economics = economics && typeof economics === 'object' ? economics : {};
    if (normalized === 'eco_plus_export_candidate' || normalized === 'eco_plus_store_pv_candidate') {
        return economics.pv_shift_spread_ct_per_kwh;
    }
    if (normalized === 'arbitrage_grid_charge_candidate' || normalized === 'arbitrage_export_candidate') {
        return economics.grid_spread_ct_per_kwh;
    }
    return null;
}

function directMarketingSpreadLabelForAction(action) {
    const normalized = String(action || '').toLowerCase();
    if (normalized === 'eco_plus_export_candidate' || normalized === 'eco_plus_store_pv_candidate') {
        return 'PV-Verschiebespread';
    }
    if (normalized === 'arbitrage_grid_charge_candidate' || normalized === 'arbitrage_export_candidate') {
        return 'Netz-Verschiebespread';
    }
    return 'Verschiebespread';
}

function directMarketingWindowExecutionContract(windowEntry, monitor, plan, physicalAction = null) {
    windowEntry = windowEntry && typeof windowEntry === 'object' ? windowEntry : {};
    monitor = monitor && typeof monitor === 'object' ? monitor : {};
    plan = plan && typeof plan === 'object' ? plan : {};
    const action = String(windowEntry.action || '').toLowerCase();
    const marketOnly = action === 'negative_price_market_window' || windowEntry.market_window_only === true;
    if (marketOnly) {
        return {
            action,
            selected: false,
            executable: false,
            commandsAllowed: false,
            targetState: 'MARKET_WINDOW_ONLY',
            exportBudgetW: 0,
            chargeBudgetW: 0,
            planned: false,
            passivePlanHint: false,
            passivePlanEffective: false,
            active: false,
            executionBlocked: false,
            executorGateBound: false,
            physicalActionBound: false,
            candidateOnly: false,
            marketOnly: true,
            blockReason: ''
        };
    }
    const start = parseFloat(windowEntry.start_ts || 0) || 0;
    const end = parseFloat(windowEntry.end_ts || 0) || 0;
    const decisions = [];
    if (plan.policy_decision && typeof plan.policy_decision === 'object') decisions.push(plan.policy_decision);
    if (Array.isArray(plan.policy_timeline)) decisions.push(...plan.policy_timeline.filter(item => item && typeof item === 'object'));

    const overlaps = (leftStart, leftEnd, rightStart, rightEnd) => (
        leftStart > 0 && leftEnd > leftStart && rightStart > 0 && rightEnd > rightStart
            ? leftStart < rightEnd && leftEnd > rightStart
            : true
    );
    const policyRowsForWindow = Array.isArray(plan.policy_timeline)
        ? plan.policy_timeline.filter(item => {
            if (!item || typeof item !== 'object') return false;
            const policyStart = parseFloat(item.start_ts || 0) || 0;
            const policyEnd = parseFloat(item.end_ts || 0) || 0;
            return policyStart > 0
                && policyEnd > policyStart
                && overlaps(start, end, policyStart, policyEnd);
        })
        : [];
    const slotDuration = start < 100000000000 ? 900 : 900000;
    const atomicPolicyAmbiguous = end > start
        && end - start <= slotDuration + 0.000001
        && policyRowsForWindow.length > 1;
    const decision = !atomicPolicyAmbiguous ? decisions.find(item => {
        const selected = item.selected_window && typeof item.selected_window === 'object'
            ? item.selected_window
            : {};
        if (String(selected.action || '').toLowerCase() !== action) return false;
        const policyStart = parseFloat(item.start_ts || 0) || 0;
        const policyEnd = parseFloat(item.end_ts || 0) || 0;
        if (
            start > 0
            && end > start
            && policyStart > 0
            && policyEnd > policyStart
            && !overlaps(start, end, policyStart, policyEnd)
        ) {
            return false;
        }
        const selectedStart = parseFloat(selected.start_ts || item.start_ts || 0) || 0;
        const selectedEnd = parseFloat(selected.end_ts || item.end_ts || 0) || 0;
        return overlaps(start, end, selectedStart, selectedEnd);
    }) || null : null;
    const selectedWindow = decision && decision.selected_window && typeof decision.selected_window === 'object'
        ? decision.selected_window
        : {};
    const executionWindow = decision && decision.execution_window && typeof decision.execution_window === 'object'
        ? decision.execution_window
        : null;
    const targetState = String((decision && decision.dv_target_state) || '').toUpperCase();
    const storageBudget = decision && decision.storage_budget && typeof decision.storage_budget === 'object'
        ? decision.storage_budget
        : {};
    const exportBudgetW = Math.max(0, parseFloat(storageBudget.export_budget_w) || 0);
    const chargeBudgetW = Math.max(0, parseFloat(storageBudget.charge_budget_w) || 0);
    const selected = Boolean(decision && Object.keys(selectedWindow).length);
    const executable = Boolean(executionWindow);
    const planCommandsAllowed = Boolean(decision && decision.commands_allowed === true);
    const isExport = action === 'eco_plus_export_candidate' || action === 'arbitrage_export_candidate';
    const isPvStore = action === 'eco_plus_store_pv_candidate';
    const isCurveCharge = action === 'eco_plus_curve_charge_candidate';
    const isHeadroom = directMarketingIsHoldAction(action);
    const plannedHeadroomHold = selected && executable && planCommandsAllowed && isHeadroom && (
        (targetState === 'HEADROOM_EXPORT' && storageBudget.headroom_hold_active === true)
        || targetState === 'CHARGE_BLOCK_WAIT'
    );
    const monitorTargetState = String(monitor.policy_target_state || '').toUpperCase();
    const monitorAction = String(monitor.current_action || '').toLowerCase();
    const monitorCurrentWindow = monitor.current_window && typeof monitor.current_window === 'object'
        ? monitor.current_window
        : {};
    const monitorStart = parseFloat(monitorCurrentWindow.start_ts || 0) || 0;
    const monitorEnd = parseFloat(monitorCurrentWindow.end_ts || 0) || 0;
    const runtimeWindowMatches = Boolean(
        windowEntry.current === true
        || (
            start > 0
            && end > start
            && monitorStart > 0
            && monitorEnd > monitorStart
            && start < monitorEnd
            && monitorStart < end
        )
    );
    const runtimeHoldAction = [
        'policy_headroom_hold',
        'policy_charge_block_wait',
        'direct_marketing_charge_block_wait',
        'charge_block_wait'
    ].includes(monitorAction);
    const runtimeHoldActive = Boolean(
        monitor.active === true
        && isHeadroom
        && runtimeWindowMatches
        && runtimeHoldAction
        && (
            (monitorTargetState === 'HEADROOM_EXPORT' && monitor.headroom_hold_active === true)
            || monitorTargetState === 'CHARGE_BLOCK_WAIT'
        )
    );
    const physicalStart = directMarketingTimestampMs(physicalAction && physicalAction.startTs);
    const physicalEnd = directMarketingTimestampMs(physicalAction && physicalAction.endTs);
    const windowStart = directMarketingTimestampMs(start);
    const windowEnd = directMarketingTimestampMs(end);
    const physicalHasBounds = physicalStart > 0 && physicalEnd > physicalStart;
    const physicalWindowMatches = Boolean(
        physicalAction
        && (
            (
                physicalHasBounds
                && windowStart > 0
                && windowEnd > windowStart
                && physicalStart < windowEnd
                && windowStart < physicalEnd
            )
            || (!physicalHasBounds && windowEntry.current === true)
        )
    );
    const physicalActionName = String(physicalAction && physicalAction.action || '').toLowerCase();
    const physicalActionMatches = Boolean(
        physicalAction
        && (
            physicalActionName === action
            || (physicalAction.holdActive === true && (isPvStore || isHeadroom))
        )
    );
    const physicalActionBound = Boolean(
        !isCurveCharge
        && physicalAction
        && physicalAction.hardwareEffect === true
        && physicalWindowMatches
        && physicalActionMatches
    );
    const executorGate = monitor.policy_executor_gate && typeof monitor.policy_executor_gate === 'object'
        ? monitor.policy_executor_gate
        : {};
    const executorGateBound = Boolean(
        physicalActionBound
        && monitor.policy_commands_allowed === true
        && executorGate.allowed === true
        && String(executorGate.plan_id || '') !== ''
        && String(executorGate.slot_id || '') !== ''
        && String(executorGate.plan_id) === String(physicalAction.planId || '')
        && String(executorGate.slot_id) === String(physicalAction.slotId || '')
    );
    const commandsAllowed = Boolean(planCommandsAllowed && executorGateBound);
    const physicalHoldActive = Boolean(physicalActionBound && physicalAction.holdActive === true);
    const effectiveRuntimeHoldActive = physicalHoldActive && (
        runtimeHoldActive || physicalAction.hardwareEffect === true
    );
    const holdActive = plannedHeadroomHold || effectiveRuntimeHoldActive;
    const selectedPvStoreStarts = [];
    if (plan.policy_decision && typeof plan.policy_decision === 'object') {
        selectedPvStoreStarts.push(plan.policy_decision);
    }
    if (Array.isArray(plan.policy_timeline)) {
        selectedPvStoreStarts.push(...plan.policy_timeline.filter(item => item && typeof item === 'object'));
    }
    const firstSelectedPvStoreTs = selectedPvStoreStarts
        .filter(item => {
            const selectedWindow = item.selected_window && typeof item.selected_window === 'object'
                ? item.selected_window
                : {};
            return item.commands_allowed === true
                && item.execution_window
                && (
                    String(item.dv_target_state || '').toUpperCase() === 'FORCE_CHARGE_PV'
                    || String(selectedWindow.action || '').toLowerCase() === 'eco_plus_store_pv_candidate'
                    || String(item.dv_target_state || '').toUpperCase() === 'DV_CURVE_CHARGE'
                    || String(selectedWindow.action || '').toLowerCase() === 'eco_plus_curve_charge_candidate'
                );
        })
        .map(item => {
            const executionWindow = item.execution_window && typeof item.execution_window === 'object'
                ? item.execution_window
                : {};
            const selectedWindow = item.selected_window && typeof item.selected_window === 'object'
                ? item.selected_window
                : {};
            return parseFloat(
                executionWindow.start_ts
                || selectedWindow.start_ts
                || item.start_ts
                || 0
            ) || 0;
        })
        .filter(value => {
            if (value <= 0) return false;
            const valueMs = value > 100000000000 ? value : value * 1000;
            const holdStartMs = start > 100000000000 ? start : start * 1000;
            return valueMs >= Math.max(Date.now() - 60000, holdStartMs);
        })
        .sort((left, right) => left - right)[0] || 0;
    const effectiveUntilTs = Math.max(
        0,
        parseFloat(monitor.headroom_next_start_ts || 0) || firstSelectedPvStoreTs
    );
    const planned = Boolean(
        selected
        && executable
        && planCommandsAllowed
        && (
            (isExport && targetState === 'FORCE_EXPORT' && exportBudgetW > 0)
            || (isPvStore && targetState === 'FORCE_CHARGE_PV' && chargeBudgetW > 0)
            || (isCurveCharge && targetState === 'DV_CURVE_CHARGE' && chargeBudgetW > 0)
            || (
                isHeadroom
                && (
                    plannedHeadroomHold
                    || (targetState === 'HEADROOM_EXPORT' && exportBudgetW > 0)
                )
            )
        )
    );
    const active = effectiveRuntimeHoldActive || (
        selected && executable && commandsAllowed && (
            (isExport && targetState === 'FORCE_EXPORT' && exportBudgetW > 0)
            || (isPvStore && targetState === 'FORCE_CHARGE_PV' && chargeBudgetW > 0)
            || (isHeadroom && targetState === 'HEADROOM_EXPORT' && exportBudgetW > 0)
        )
    );
    const passivePlanHint = isCurveCharge && planned;
    const passivePlanEffective = Boolean(
        isCurveCharge
        && physicalAction
        && physicalAction.hardwareEffect === true
        && physicalWindowMatches
        && physicalActionName === action
        && String(physicalAction.rawAction || '').toUpperCase() === 'DV_CURVE_CHARGE'
    );
    const nowMs = Date.now();
    const applicableNow = windowEntry.current === true || Boolean(
        windowStart > 0
        && windowEnd > windowStart
        && windowStart <= nowMs
        && nowMs < windowEnd
    );
    const planAction = isExport || isPvStore || isCurveCharge || isHeadroom;
    const executionBlocked = !isCurveCharge
        && planAction
        && !active
        && !passivePlanEffective
        && (!planned || applicableNow);
    const candidateOnly = planAction && !active && !passivePlanEffective && !planned;
    const executionBlockReason = isCurveCharge && planned
        ? ''
        : !physicalActionBound
        ? 'kein gebundener Hardwareeffekt'
        : (!executorGateBound && !effectiveRuntimeHoldActive
            ? String(executorGate.reason || 'Executor-Freigabe nicht gebunden')
            : '');
    const blockReason = String(
        (decision && (decision.block_reason_code || decision.block_reason))
        || (monitor && (monitor.block_reason_code || monitor.block_reason))
        || executionBlockReason
        || (executionBlocked ? 'aktuell nicht ausgeführt' : '')
    );
    return {
        action,
        selected,
        executable,
        commandsAllowed,
        targetState,
        exportBudgetW,
        chargeBudgetW,
        planned,
        passivePlanHint,
        passivePlanEffective,
        active,
        executionBlocked,
        executorGateBound,
        physicalActionBound,
        holdActive,
        runtimeHoldActive: effectiveRuntimeHoldActive,
        effectiveUntilTs,
        candidateOnly,
        blockReason
    };
}

function directMarketingWindowCanonicalBinding(windowEntry, monitor = null, plan = null) {
    windowEntry = windowEntry && typeof windowEntry === 'object' ? windowEntry : {};
    monitor = monitor && typeof monitor === 'object' ? monitor : {};
    plan = plan && typeof plan === 'object' ? plan : {};
    const action = String(windowEntry.action || '').toLowerCase();
    const entryStart = parseFloat(windowEntry.start_ts || 0) || 0;
    const entryEnd = parseFloat(windowEntry.end_ts || 0) || 0;
    const validBounds = (start, end) => Number.isFinite(start) && Number.isFinite(end) && start > 0 && end > start;
    const ownId = String(windowEntry.window_id || windowEntry.export_plateau_id || '');
    const exportPlateauAction = [
        'eco_plus_export_candidate',
        'arbitrage_export_candidate'
    ].includes(action);
    const ownStart = parseFloat(
        windowEntry.source_window_start_ts
        || (exportPlateauAction ? windowEntry.export_plateau_origin_start_ts : 0)
        || 0
    ) || 0;
    const ownEnd = parseFloat(
        windowEntry.source_window_end_ts
        || (exportPlateauAction ? windowEntry.export_plateau_end_ts : 0)
        || 0
    ) || 0;
    if (ownId || validBounds(ownStart, ownEnd)) {
        return {
            id: ownId,
            sourceStart: validBounds(ownStart, ownEnd) ? ownStart : entryStart,
            sourceEnd: validBounds(ownStart, ownEnd) ? ownEnd : entryEnd,
            contract: windowEntry
        };
    }

    const gate = monitor.policy_executor_gate && typeof monitor.policy_executor_gate === 'object'
        ? monitor.policy_executor_gate
        : {};
    const gateWindow = gate.plan_window && typeof gate.plan_window === 'object' ? gate.plan_window : {};
    const gateExecution = gate.execution_window && typeof gate.execution_window === 'object' ? gate.execution_window : {};
    const gateSelected = gate.selected_window && typeof gate.selected_window === 'object' ? gate.selected_window : {};
    const gateAction = String(gateWindow.action || gateExecution.action || gateSelected.action || '').toLowerCase();
    const gateExportPlateauAction = [
        'eco_plus_export_candidate',
        'arbitrage_export_candidate'
    ].includes(gateAction);
    const gateStart = parseFloat(
        gateWindow.source_window_start_ts
        || gateExecution.plan_window_start_ts
        || (gateExportPlateauAction ? gateWindow.export_plateau_origin_start_ts : 0)
        || 0
    ) || 0;
    const gateEnd = parseFloat(
        gateWindow.source_window_end_ts
        || gateExecution.plan_window_end_ts
        || (gateExportPlateauAction ? gateWindow.export_plateau_end_ts : 0)
        || 0
    ) || 0;
    const gateId = String(
        gateWindow.window_id
        || gateWindow.export_plateau_id
        || gateExecution.window_id
        || gateSelected.window_id
        || ''
    );
    if (
        gate.allowed === true
        && action
        && action === gateAction
        && validBounds(gateStart, gateEnd)
        && validBounds(entryStart, entryEnd)
        && gateStart <= entryStart
        && entryEnd <= gateEnd
    ) {
        return {id: gateId, sourceStart: gateStart, sourceEnd: gateEnd, contract: gateWindow};
    }

    const planWindows = Array.isArray(plan.windows) ? plan.windows : [];
    const exactMatches = planWindows.filter(candidate => {
        if (!candidate || typeof candidate !== 'object') return false;
        if (String(candidate.action || '').toLowerCase() !== action) return false;
        const start = parseFloat(candidate.source_window_start_ts || candidate.start_ts || 0) || 0;
        const end = parseFloat(candidate.source_window_end_ts || candidate.end_ts || 0) || 0;
        return validBounds(start, end) && start === entryStart && end === entryEnd;
    });
    if (exactMatches.length === 1) {
        const candidate = exactMatches[0];
        return {
            id: String(candidate.window_id || candidate.export_plateau_id || ''),
            sourceStart: parseFloat(candidate.source_window_start_ts || candidate.start_ts || 0) || entryStart,
            sourceEnd: parseFloat(candidate.source_window_end_ts || candidate.end_ts || 0) || entryEnd,
            contract: candidate
        };
    }
    return {id: '', sourceStart: entryStart, sourceEnd: entryEnd, contract: windowEntry};
}

function directMarketingWindowClock(value) {
    const raw = parseFloat(value);
    if (!Number.isFinite(raw) || raw <= 0) return '--:--';
    const ms = raw > 100000000000 ? raw : raw * 1000;
    return new Intl.DateTimeFormat('de-DE', {
        timeZone: 'Europe/Berlin',
        hour: '2-digit',
        minute: '2-digit',
        hourCycle: 'h23'
    }).format(new Date(ms));
}

function directMarketingWindowContractKey(windowEntry, binding = null, monitor = null, plan = null) {
    windowEntry = windowEntry && typeof windowEntry === 'object' ? windowEntry : {};
    binding = binding && typeof binding === 'object' ? binding : {};
    const contract = binding.contract && typeof binding.contract === 'object' ? binding.contract : windowEntry;
    monitor = monitor && typeof monitor === 'object' ? monitor : {};
    plan = plan && typeof plan === 'object' ? plan : {};
    const value = field => contract[field] ?? windowEntry[field] ?? '';
    return JSON.stringify([
        value('export_segment_id'),
        value('export_segment_budget_source'),
        value('export_segment_budget_wh'),
        value('export_segment_load_reserve_wh'),
        value('export_segment_selected_wh'),
        value('profit_contract_id'),
        value('profit_contract_version'),
        value('expected_profit_ct_per_kwh'),
        value('net_sell_ct'),
        value('avg_market_ct'),
        value('avg_billing_ct'),
        value('execution_contract_id'),
        value('execution_contract_version'),
        value('owner_contract_version'),
        String(plan.controller_owner || monitor.controller_owner || ''),
        String(plan.plan_owner || monitor.plan_owner || '')
    ]);
}

function directMarketingWindowKey(windowEntry, binding = null, monitor = null, plan = null) {
    if (!windowEntry || typeof windowEntry !== 'object') return '';
    binding = binding && typeof binding === 'object'
        ? binding
        : directMarketingWindowCanonicalBinding(windowEntry, monitor, plan);
    const semanticIdentity = binding.id
        ? 'id:' + String(binding.id)
        : ((binding.sourceStart > 0 && binding.sourceEnd > binding.sourceStart)
            ? 'source:' + String(binding.sourceStart) + ':' + String(binding.sourceEnd)
            : 'slice:' + String(windowEntry.start_ts || windowEntry.start_t || '') + ':' + String(windowEntry.end_ts || windowEntry.end_t || ''));
    return [
        String(windowEntry.action || 'unknown').toLowerCase(),
        semanticIdentity,
        directMarketingWindowContractKey(windowEntry, binding, monitor, plan)
    ].join(':');
}

function collectDirectMarketingWindows(report, monitor, plan) {
    const merged = new Map();
    const addOne = (windowEntry, source) => {
        if (!windowEntry || typeof windowEntry !== 'object') return;
        const binding = directMarketingWindowCanonicalBinding(windowEntry, monitor, plan);
        const baseKey = directMarketingWindowKey(windowEntry, binding, monitor, plan);
        if (!baseKey) return;
        let key = baseKey;
        const previous = merged.get(baseKey);
        if (previous && binding.id) {
            const previousStart = parseFloat(previous._source_window_start_ts || previous.start_ts || 0) || 0;
            const previousEnd = parseFloat(previous._source_window_end_ts || previous.end_ts || 0) || 0;
            const overlaps = previousStart > 0 && previousEnd > previousStart
                && binding.sourceStart > 0 && binding.sourceEnd > binding.sourceStart
                && previousStart < binding.sourceEnd && binding.sourceStart < previousEnd;
            if (!overlaps) key += ':disjoint:' + String(binding.sourceStart) + ':' + String(binding.sourceEnd);
        }
        const current = merged.get(key) || {_source: source};
        const wasCurrent = current.current === true;
        const entryStart = parseFloat(windowEntry.start_ts || 0) || 0;
        const entryEnd = parseFloat(windowEntry.end_ts || 0) || 0;
        Object.entries(windowEntry).forEach(([field, value]) => {
            if (value !== undefined && value !== null && value !== '') current[field] = value;
        });
        if (windowEntry.current === true && entryStart > 0 && entryEnd > entryStart) {
            current._current_slice_start_ts = entryStart;
            current._current_slice_end_ts = entryEnd;
        }
        if (binding.id) current._canonical_window_id = binding.id;
        if (binding.sourceStart > 0 && binding.sourceEnd > binding.sourceStart) {
            current.start_ts = binding.sourceStart;
            current.end_ts = binding.sourceEnd;
            current._source_window_start_ts = binding.sourceStart;
            current._source_window_end_ts = binding.sourceEnd;
            current.start_t = directMarketingWindowClock(binding.sourceStart);
            current.end_t = directMarketingWindowClock(binding.sourceEnd);
        }
        if (wasCurrent || windowEntry.current === true) current.current = true;
        if (!current._source) current._source = source;
        merged.set(key, current);
    };
    const addMany = (items, source) => {
        if (!Array.isArray(items)) return;
        items.forEach(item => addOne(item, source));
    };

    if (monitor && typeof monitor === 'object') {
        addOne(monitor.current_window, 'monitor');
        addMany(monitor.upcoming_windows, 'monitor');
    }
    if (plan && typeof plan === 'object') {
        addMany(plan.market_windows, 'market');
        addMany(plan.windows, 'plan');
    }
    if (!merged.size && report && typeof report === 'object') addMany(report.windows, 'report');

    return Array.from(merged.values()).sort((a, b) => {
        const at = parseFloat(a.start_ts || 0) || 0;
        const bt = parseFloat(b.start_ts || 0) || 0;
        if (at !== bt) return at - bt;
        return String(a.action || '').localeCompare(String(b.action || ''));
    });
}

function directMarketingWindowBounds(item) {
    const entry = item && item.windowEntry && typeof item.windowEntry === 'object'
        ? item.windowEntry
        : {};
    const start = parseFloat(entry.start_ts || 0) || 0;
    const end = parseFloat(entry.end_ts || 0) || 0;
    return {start, end, valid: start > 0 && end > start};
}

function directMarketingExactDisplayValue(value) {
    if (value === null) return ['null'];
    if (value === undefined) return ['undefined'];
    if (Array.isArray(value)) {
        return ['array', value.map(item => directMarketingExactDisplayValue(item))];
    }
    const type = typeof value;
    if (type === 'number') {
        if (Number.isNaN(value)) return ['number', 'NaN'];
        if (!Number.isFinite(value)) return ['number', value > 0 ? 'Infinity' : '-Infinity'];
        if (Object.is(value, -0)) return ['number', '-0'];
        return ['number', value];
    }
    if (type === 'object') {
        return ['object', Object.keys(value).sort().map(key => [
            key,
            directMarketingExactDisplayValue(value[key])
        ])];
    }
    return [type, value];
}

function directMarketingNeutralHouseSupplyDisplaySignature(item) {
    const entry = item && item.windowEntry && typeof item.windowEntry === 'object'
        ? item.windowEntry
        : {};
    const execution = item && item.execution && typeof item.execution === 'object'
        ? item.execution
        : {};
    if (
        String(entry.action || '').toLowerCase() !== 'eco_plus_house_supply'
        || String(entry.reason || '').toLowerCase() !== 'neutral_dv_slot'
        || entry.current === true
    ) {
        return '';
    }
    const bounds = directMarketingWindowBounds(item);
    if (!bounds.valid) return '';
    const effectContract = String(entry.effect_contract || '').toUpperCase();
    if (effectContract && effectContract !== 'LEGACY_AUTO_FRAME_PASSTHROUGH') return '';
    const nonPassiveEntry = [
        'selected',
        'executable',
        'commands_allowed',
        'active',
        'hold_active',
        'runtime_hold_active',
        'candidate_only',
        'market_window_only'
    ].some(field => entry[field] === true);
    const nonPassiveExecution = [
        'selected',
        'executable',
        'commandsAllowed',
        'planned',
        'passivePlanHint',
        'passivePlanEffective',
        'active',
        'executionBlocked',
        'executorGateBound',
        'physicalActionBound',
        'holdActive',
        'runtimeHoldActive',
        'candidateOnly',
        'marketOnly'
    ].some(field => execution[field] === true);
    const targetState = String(execution.targetState || '').toUpperCase();
    const nonPassiveBudget = ['exportBudgetW', 'chargeBudgetW'].some(field => {
        const value = parseFloat(execution[field]);
        return Number.isFinite(value) && Math.abs(value) > 0.000001;
    });
    const nonPassivePower = ['max_power_w', 'theoretical_kwh', 'export_segment_selected_wh'].some(field => {
        const value = parseFloat(entry[field]);
        return Number.isFinite(value) && Math.abs(value) > 0.000001;
    });
    if (
        nonPassiveEntry
        || nonPassiveExecution
        || nonPassiveBudget
        || nonPassivePower
        || (targetState && !['NORMAL', 'PASSIVE_NORMAL', 'HOUSE_SUPPLY'].includes(targetState))
        || directMarketingWindowPriceSignature(item) !== '[null,null,null,null]'
    ) {
        return '';
    }
    const reservationFields = [
        'window_id',
        'market_window_id',
        'export_plateau_id',
        'export_segment_id',
        'profit_contract_id',
        'execution_contract_id',
        'reservation_id',
        'reservation_reason',
        'reserved',
        'export_segment_selected_wh',
        'export_segment_budget_wh',
        'export_budget_w',
        'charge_budget_w'
    ];
    const hasReservation = reservationFields.some(field => {
        if (!Object.prototype.hasOwnProperty.call(entry, field)) return false;
        const value = entry[field];
        if (typeof value === 'boolean') return value;
        if (typeof value === 'number') return Number.isFinite(value) && Math.abs(value) > 0.000001;
        if (typeof value === 'string') return value.trim() !== '';
        if (Array.isArray(value)) return value.length > 0;
        return value && typeof value === 'object' && Object.keys(value).length > 0;
    });
    if (hasReservation) return '';

    const ignoredEntryFields = new Set([
        'start_ts',
        'end_ts',
        'start_t',
        'end_t',
        '_source_window_start_ts',
        '_source_window_end_ts',
        '_source',
        'current',
        'slot_count',
        '_compacted_slot_count',
        '_display_compaction'
    ]);
    const semanticEntry = Object.fromEntries(
        Object.entries(entry).filter(([field]) => !ignoredEntryFields.has(field))
    );
    return JSON.stringify(directMarketingExactDisplayValue({
        windowEntry: semanticEntry,
        execution
    }));
}

function directMarketingCompactNeutralHouseSupplyWindows(items) {
    return (Array.isArray(items) ? items : []).reduce((result, item) => {
        const previous = result[result.length - 1];
        const itemSignature = directMarketingNeutralHouseSupplyDisplaySignature(item);
        const previousSignature = directMarketingNeutralHouseSupplyDisplaySignature(previous);
        if (!previous || !itemSignature || itemSignature !== previousSignature) {
            result.push(item);
            return result;
        }
        const previousBounds = directMarketingWindowBounds(previous);
        const itemBounds = directMarketingWindowBounds(item);
        if (
            !previousBounds.valid
            || !itemBounds.valid
            || Math.abs(itemBounds.start - previousBounds.end) > 0.000001
        ) {
            result.push(item);
            return result;
        }
        const entry = {...previous.windowEntry};
        entry.end_ts = itemBounds.end;
        entry.end_t = mobileStorageTime(itemBounds.end);
        entry._compacted_slot_count = Math.max(
            1,
            parseInt(previous.windowEntry._compacted_slot_count || 1, 10)
        ) + Math.max(1, parseInt(item.windowEntry._compacted_slot_count || 1, 10));
        entry.slot_count = entry._compacted_slot_count;
        entry._display_compaction = 'neutral_house_supply';
        result[result.length - 1] = {
            windowEntry: entry,
            execution: {...previous.execution}
        };
        return result;
    }, []);
}

function directMarketingPolicyBounds(policy) {
    policy = policy && typeof policy === 'object' ? policy : {};
    const start = parseFloat(policy.start_ts || 0) || 0;
    const end = parseFloat(policy.end_ts || 0) || 0;
    return {start, end, valid: start > 0 && end > start};
}

function directMarketingPolicyEnvelopeValid(plan) {
    plan = plan && typeof plan === 'object' ? plan : {};
    const mode = String(plan.mode || '').trim().toLowerCase().replace(/\+/g, '_plus');
    const flags = plan.flags && typeof plan.flags === 'object' ? plan.flags : {};
    return mode === 'eco_plus'
        && plan.active === true
        && plan.shadow === false
        && String(plan.controller_owner || '').toLowerCase() === 'storage_manager'
        && String(plan.plan_owner || '').toLowerCase() === 'direct_marketing:eco_plus'
        && Number.isInteger(plan.owner_contract_version)
        && plan.owner_contract_version === 1
        && flags.commands_allowed === true;
}

function directMarketingPassiveNormalPolicyForSegment(plan, start, end) {
    if (!directMarketingPolicyEnvelopeValid(plan)) return null;
    const policies = (Array.isArray(plan.policy_timeline) ? plan.policy_timeline : []).filter(policy => {
        const bounds = directMarketingPolicyBounds(policy);
        return bounds.valid && bounds.start <= start && end <= bounds.end;
    });
    if (policies.length !== 1) return null;
    const policy = policies[0];
    const selectedWindow = policy.selected_window && typeof policy.selected_window === 'object'
        ? policy.selected_window
        : null;
    const budget = policy.storage_budget && typeof policy.storage_budget === 'object'
        ? policy.storage_budget
        : {};
    const binding = policy.passive_normal_binding && typeof policy.passive_normal_binding === 'object'
        ? policy.passive_normal_binding
        : {};
    const effectContract = String(policy.effect_contract || binding.effect_contract || '').toUpperCase();
    const policyBounds = directMarketingPolicyBounds(policy);
    const selectedStart = parseFloat(selectedWindow && selectedWindow.start_ts || 0) || 0;
    const selectedEnd = parseFloat(selectedWindow && selectedWindow.end_ts || 0) || 0;
    const selectedWindowId = String(selectedWindow && selectedWindow.window_id || 'passive_normal_window');
    const policyActionId = String(policy.policy_action_id || '');
    const policySlotId = String(policy.policy_slot_id || '');
    const bindingKeys = Object.keys(binding).sort();
    const expectedBindingKeys = [
        'action',
        'end_ts',
        'policy_action_id',
        'policy_slot_id',
        'schema',
        'selected_end_ts',
        'selected_start_ts',
        'start_ts',
        'window_id'
    ].sort();
    const sha256Id = value => /^sha256:[0-9a-f]{64}$/.test(String(value || ''));
    const strongBinding = binding.schema === 'direct_marketing_passive_normal_binding_v1'
        && String(selectedWindow && selectedWindow.action || '').toLowerCase() === 'eco_plus_house_supply'
        && sha256Id(policyActionId)
        && sha256Id(policySlotId)
        && policyActionId === 'sha256:b2744e2b4da4e6d15c4ae3bdf7146bce8de245dfaff1025b3cbcffb678f1820d'
        && binding.policy_action_id === policyActionId
        && binding.policy_slot_id === policySlotId
        && binding.action === 'eco_plus_house_supply'
        && policyBounds.valid
        && selectedStart > 0
        && selectedEnd > selectedStart
        && selectedStart <= start
        && end <= selectedEnd
        && binding.start_ts === policyBounds.start
        && binding.end_ts === policyBounds.end
        && binding.selected_start_ts === selectedStart
        && binding.selected_end_ts === selectedEnd
        && binding.window_id === selectedWindowId
        && JSON.stringify(bindingKeys) === JSON.stringify(expectedBindingKeys)
        && Math.abs(parseFloat(budget.charge_budget_w || 0) || 0) <= 0.000001
        && Math.abs(parseFloat(budget.export_budget_w || 0) || 0) <= 0.000001;
    const commonContract = policy.schema === 'direct_marketing_policy_v1'
        && policy.blocked === false
        && policy.commands_allowed === false
        && String(policy.dv_target_state || '').toUpperCase() === 'NORMAL'
        && String(policy.source_action || '').toLowerCase() === 'eco_plus_house_supply'
        && Object.prototype.hasOwnProperty.call(policy, 'executable_action')
        && policy.executable_action === null;
    return commonContract && strongBinding
        ? {policy, effectContract: effectContract || 'LEGACY_AUTO_FRAME_PASSTHROUGH'}
        : null;
}

function directMarketingTimelineSlotCount(start, end) {
    const slotDuration = start < 100000000000 ? 900 : 900000;
    return Math.max(1, Math.round((end - start) / slotDuration));
}

function directMarketingTimelineClip(item, start, end) {
    const slotCount = directMarketingTimelineSlotCount(start, end);
    const sourceEntry = item && item.windowEntry && typeof item.windowEntry === 'object'
        ? item.windowEntry
        : {};
    const currentSliceStart = parseFloat(sourceEntry._current_slice_start_ts || 0) || 0;
    const currentSliceEnd = parseFloat(sourceEntry._current_slice_end_ts || 0) || 0;
    const current = sourceEntry.current === true && (
        !(currentSliceStart > 0 && currentSliceEnd > currentSliceStart)
        || (currentSliceStart < end && start < currentSliceEnd)
    );
    return {
        windowEntry: {
            ...sourceEntry,
            start_ts: start,
            end_ts: end,
            start_t: mobileStorageTime(start),
            end_t: mobileStorageTime(end),
            current,
            slot_count: slotCount,
            _compacted_slot_count: slotCount
        },
        execution: {...(item.execution || {})}
    };
}

function directMarketingTimelineMergeSignature(item) {
    const entry = item && item.windowEntry && typeof item.windowEntry === 'object'
        ? item.windowEntry
        : {};
    const ignored = new Set([
        'start_ts',
        'end_ts',
        'start_t',
        'end_t',
        'slot_count',
        '_compacted_slot_count',
        '_display_compaction'
    ]);
    const semanticEntry = Object.fromEntries(
        Object.entries(entry).filter(([field]) => !ignored.has(field))
    );
    return JSON.stringify(directMarketingExactDisplayValue({
        windowEntry: semanticEntry,
        execution: item && item.execution && typeof item.execution === 'object'
            ? item.execution
            : {}
    }));
}

function directMarketingTimelineEvidence(start, end, overlap = false) {
    const slotCount = directMarketingTimelineSlotCount(start, end);
    const blockReason = overlap
        ? 'EVIDENCE_LIMIT: überlappende wirksame Fenster'
        : 'EVIDENCE_LIMIT: keine eindeutige wirksame Slotprojektion';
    return {
        windowEntry: {
            action: 'direct_marketing_plan_evidence_gap',
            reason: overlap ? 'plan_projection_overlap' : 'plan_projection_gap',
            start_ts: start,
            end_ts: end,
            start_t: mobileStorageTime(start),
            end_t: mobileStorageTime(end),
            slot_count: slotCount,
            _compacted_slot_count: slotCount,
            effect_contract: 'EVIDENCE_LIMIT'
        },
        execution: {
            action: 'direct_marketing_plan_evidence_gap',
            selected: false,
            executable: false,
            commandsAllowed: false,
            planned: false,
            passivePlanHint: false,
            passivePlanEffective: false,
            active: false,
            executionBlocked: true,
            executorGateBound: false,
            physicalActionBound: false,
            holdActive: false,
            runtimeHoldActive: false,
            effectiveUntilTs: 0,
            candidateOnly: false,
            marketOnly: false,
            blockReason
        }
    };
}

function directMarketingCompleteOperationalTimeline(
    operational,
    decorated,
    monitor,
    plan,
    physicalAction = null
) {
    plan = plan && typeof plan === 'object' ? plan : {};
    const base = (Array.isArray(operational) ? operational : [])
        .map((item, index) => ({item, index, bounds: directMarketingWindowBounds(item)}))
        .filter(record => record.bounds.valid);
    const rawPlanBounds = (Array.isArray(plan.windows) ? plan.windows : [])
        .map(windowEntry => directMarketingWindowBounds({windowEntry}))
        .filter(bounds => bounds.valid);
    const policyBounds = directMarketingPolicyEnvelopeValid(plan)
        ? (Array.isArray(plan.policy_timeline) ? plan.policy_timeline : [])
            .filter(policy => policy && policy.schema === 'direct_marketing_policy_v1')
            .map(directMarketingPolicyBounds)
            .filter(bounds => bounds.valid)
        : [];
    const horizonBounds = rawPlanBounds.concat(policyBounds);
    if (!horizonBounds.length) {
        return base
            .sort((left, right) => left.bounds.start - right.bounds.start || left.bounds.end - right.bounds.end)
            .map(record => record.item);
    }
    const horizonStart = Math.min(...horizonBounds.map(bounds => bounds.start));
    const horizonEnd = Math.max(...horizonBounds.map(bounds => bounds.end));
    if (!(horizonStart > 0 && horizonEnd > horizonStart)) return base.map(record => record.item);

    const boundaries = new Set([horizonStart, horizonEnd]);
    const addBounds = bounds => {
        if (bounds.valid && bounds.end > horizonStart && bounds.start < horizonEnd) {
            boundaries.add(Math.max(horizonStart, bounds.start));
            boundaries.add(Math.min(horizonEnd, bounds.end));
        }
    };
    base.forEach(record => addBounds(record.bounds));
    base.forEach(record => {
        const entry = record.item && record.item.windowEntry && typeof record.item.windowEntry === 'object'
            ? record.item.windowEntry
            : {};
        addBounds({
            start: parseFloat(entry._current_slice_start_ts || 0) || 0,
            end: parseFloat(entry._current_slice_end_ts || 0) || 0,
            valid: (parseFloat(entry._current_slice_start_ts || 0) || 0) > 0
                && (parseFloat(entry._current_slice_end_ts || 0) || 0)
                    > (parseFloat(entry._current_slice_start_ts || 0) || 0)
        });
    });
    policyBounds.forEach(addBounds);
    (Array.isArray(decorated) ? decorated : []).forEach(item => {
        if (item && item.execution && item.execution.marketOnly !== true) {
            addBounds(directMarketingWindowBounds(item));
        }
    });
    const points = Array.from(boundaries).sort((left, right) => left - right);
    const atomic = [];
    for (let index = 1; index < points.length; index += 1) {
        const start = points[index - 1];
        const end = points[index];
        if (!(end > start)) continue;
        const rawCovering = base
            .filter(record => record.bounds.start <= start && end <= record.bounds.end);
        if (rawCovering.length > 1) {
            atomic.push({
                item: directMarketingTimelineEvidence(start, end, true),
                mergeKey: 'evidence:OVERLAPPING_EFFECTIVE_WINDOWS'
            });
            continue;
        }
        const covering = rawCovering
            .map(record => {
                const clipped = directMarketingTimelineClip(record.item, start, end);
                clipped.execution = directMarketingWindowExecutionContract(
                    clipped.windowEntry,
                    monitor,
                    plan,
                    physicalAction
                );
                return {record, clipped};
            })
            .filter(candidate => (
                candidate.clipped.execution.marketOnly !== true
                && (
                    candidate.clipped.execution.candidateOnly !== true
                    || candidate.clipped.execution.active === true
                )
            ));
        if (covering.length === 1) {
            atomic.push({
                item: covering[0].clipped,
                mergeKey: `operational:${covering[0].record.index}:${directMarketingTimelineMergeSignature(covering[0].clipped)}`
            });
            continue;
        }
        const passive = directMarketingPassiveNormalPolicyForSegment(plan, start, end);
        if (passive) {
            const slotCount = directMarketingTimelineSlotCount(start, end);
            const windowEntry = {
                action: 'eco_plus_house_supply',
                reason: 'policy_passive_house_supply',
                start_ts: start,
                end_ts: end,
                start_t: mobileStorageTime(start),
                end_t: mobileStorageTime(end),
                slot_count: slotCount,
                _compacted_slot_count: slotCount,
                effect_contract: passive.effectContract,
                _display_compaction: 'policy_passive_house_supply'
            };
            atomic.push({
                item: {
                    windowEntry,
                    execution: directMarketingWindowExecutionContract(
                        windowEntry,
                        monitor,
                        plan,
                        physicalAction
                    )
                },
                mergeKey: `passive:${passive.effectContract}`
            });
            continue;
        }
        atomic.push({
            item: directMarketingTimelineEvidence(start, end, false),
            mergeKey: 'evidence:NO_EFFECTIVE_WINDOW_CONTRACT'
        });
    }

    const compacted = atomic.reduce((result, segment) => {
        const previous = result[result.length - 1];
        const previousBounds = previous ? directMarketingWindowBounds(previous.item) : {valid: false};
        const segmentBounds = directMarketingWindowBounds(segment.item);
        if (
            !previous
            || previous.mergeKey !== segment.mergeKey
            || !previousBounds.valid
            || !segmentBounds.valid
            || previousBounds.end !== segmentBounds.start
        ) {
            result.push(segment);
            return result;
        }
        previous.item = directMarketingTimelineClip(
            previous.item,
            previousBounds.start,
            segmentBounds.end
        );
        return result;
    }, []);
    return directMarketingCompactNeutralHouseSupplyWindows(compacted.map(segment => segment.item));
}

function directMarketingWindowPriceSignature(item) {
    const entry = item && item.windowEntry && typeof item.windowEntry === 'object'
        ? item.windowEntry
        : {};
    const value = field => {
        const parsed = parseFloat(entry[field]);
        return Number.isFinite(parsed) ? parsed : null;
    };
    return JSON.stringify([
        value('avg_billing_ct'),
        value('avg_market_ct'),
        value('avg_net_sell_ct'),
        value('net_sell_ct')
    ]);
}

function directMarketingNeutralHoldProjection(item) {
    const entry = item && item.windowEntry && typeof item.windowEntry === 'object'
        ? item.windowEntry
        : {};
    const action = String(entry.action || '').toLowerCase();
    const reason = String(entry.reason || '').trim().toLowerCase();
    return directMarketingIsHoldAction(action)
        && (
            ['policy_charge_block_wait', 'direct_marketing_charge_block_wait', 'charge_block_wait'].includes(action)
            || reason === 'neutral dv wait slot'
            || reason === 'headroom reservation hold'
    );
}

function directMarketingHoldCompactionSignature(item, includeSlotWindowId = true) {
    const entry = item && item.windowEntry && typeof item.windowEntry === 'object'
        ? item.windowEntry
        : {};
    const execution = item && item.execution && typeof item.execution === 'object'
        ? item.execution
        : {};
    return JSON.stringify(directMarketingExactDisplayValue({
        action: String(entry.action || '').toLowerCase(),
        reason: String(entry.reason || '').toLowerCase(),
        windowId: includeSlotWindowId ? String(entry.window_id || '') : '',
        businessWindowId: String(entry.business_window_id || ''),
        sourceWindowId: String(
            entry.source_window_id
            || entry.headroom_source_window_id
            || ''
        ),
        marketWindowId: String(entry.market_window_id || ''),
        exportPlateauId: String(entry.export_plateau_id || ''),
        exportSegmentId: String(entry.export_segment_id || ''),
        reservationId: String(entry.reservation_id || ''),
        targetState: String(execution.targetState || '').toUpperCase(),
        selected: execution.selected === true,
        executable: execution.executable === true,
        commandsAllowed: execution.commandsAllowed === true,
        planned: execution.planned === true,
        passivePlanHint: execution.passivePlanHint === true,
        passivePlanEffective: execution.passivePlanEffective === true,
        active: execution.active === true,
        executionBlocked: execution.executionBlocked === true,
        physicalActionBound: execution.physicalActionBound === true,
        executorGateBound: execution.executorGateBound === true,
        holdActive: execution.holdActive === true,
        runtimeHoldActive: execution.runtimeHoldActive === true,
        candidateOnly: execution.candidateOnly === true,
        exportBudgetW: Number.isFinite(parseFloat(execution.exportBudgetW))
            ? parseFloat(execution.exportBudgetW)
            : null,
        chargeBudgetW: Number.isFinite(parseFloat(execution.chargeBudgetW))
            ? parseFloat(execution.chargeBudgetW)
            : null,
        blockReason: String(execution.blockReason || '')
    }));
}

function directMarketingMergeHoldItems(left, right, keepPreferredBounds = false) {
    const score = item => {
        const entry = item.windowEntry || {};
        const bounds = directMarketingWindowBounds(item);
        const priced = directMarketingWindowPriceSignature(item) !== '[null,null,null,null]';
        return (priced ? 100 : 0)
            + (String(entry.action || '').toLowerCase() === 'eco_plus_negative_headroom_hold' ? 20 : 0)
            + (entry.current === true ? 10 : 0)
            + (item.execution && item.execution.runtimeHoldActive ? 5 : 0)
            + (bounds.valid ? Math.min(4, (bounds.end - bounds.start) / 900000) : 0);
    };
    const preferred = score(right) > score(left) ? right : left;
    const secondary = preferred === left ? right : left;
    const preferredBounds = directMarketingWindowBounds(preferred);
    const leftBounds = directMarketingWindowBounds(left);
    const rightBounds = directMarketingWindowBounds(right);
    const entry = {
        ...(secondary.windowEntry || {}),
        ...(preferred.windowEntry || {})
    };
    if (
        !keepPreferredBounds
        && leftBounds.valid
        && rightBounds.valid
    ) {
        entry.start_ts = Math.min(leftBounds.start, rightBounds.start);
        entry.end_ts = Math.max(leftBounds.end, rightBounds.end);
        entry.start_t = mobileStorageTime(entry.start_ts);
        entry.end_t = mobileStorageTime(entry.end_ts);
    } else if (preferredBounds.valid) {
        entry.start_ts = preferredBounds.start;
        entry.end_ts = preferredBounds.end;
        entry.start_t = preferred.windowEntry.start_t || mobileStorageTime(entry.start_ts);
        entry.end_t = preferred.windowEntry.end_t || mobileStorageTime(entry.end_ts);
    }
    entry.current = left.windowEntry.current === true || right.windowEntry.current === true;
    const mergedBounds = directMarketingWindowBounds({windowEntry: entry});
    const slotDuration = mergedBounds.start < 100000000000 ? 900 : 900000;
    entry._compacted_slot_count = mergedBounds.valid
        ? Math.max(1, Math.round((mergedBounds.end - mergedBounds.start) / slotDuration))
        : Math.max(1, parseInt(left.windowEntry._compacted_slot_count || 1, 10))
            + Math.max(1, parseInt(right.windowEntry._compacted_slot_count || 1, 10));
    entry.slot_count = entry._compacted_slot_count;
    const leftExecution = left.execution || {};
    const rightExecution = right.execution || {};
    const blockReasons = [leftExecution.blockReason, rightExecution.blockReason]
        .map(value => String(value || '').trim())
        .filter(Boolean)
        .filter((value, index, values) => values.indexOf(value) === index);
    return {
        windowEntry: entry,
        execution: {
            ...secondary.execution,
            ...preferred.execution,
            selected: leftExecution.selected === true || rightExecution.selected === true,
            executable: leftExecution.executable === true || rightExecution.executable === true,
            commandsAllowed: leftExecution.commandsAllowed === true || rightExecution.commandsAllowed === true,
            planned: leftExecution.planned === true || rightExecution.planned === true,
            passivePlanHint: leftExecution.passivePlanHint === true || rightExecution.passivePlanHint === true,
            passivePlanEffective: leftExecution.passivePlanEffective === true || rightExecution.passivePlanEffective === true,
            active: leftExecution.active === true || rightExecution.active === true,
            holdActive: leftExecution.holdActive === true || rightExecution.holdActive === true,
            runtimeHoldActive: leftExecution.runtimeHoldActive === true || rightExecution.runtimeHoldActive === true,
            candidateOnly: leftExecution.candidateOnly === true && rightExecution.candidateOnly === true,
            effectiveUntilTs: Math.max(
                parseFloat(leftExecution.effectiveUntilTs || 0) || 0,
                parseFloat(rightExecution.effectiveUntilTs || 0) || 0
            ),
            blockReason: blockReasons.join('; ')
        }
    };
}

function directMarketingCompactHoldWindows(items) {
    const ordered = Array.isArray(items) ? items.slice().sort((left, right) => {
        const leftBounds = directMarketingWindowBounds(left);
        const rightBounds = directMarketingWindowBounds(right);
        return leftBounds.start - rightBounds.start || leftBounds.end - rightBounds.end;
    }) : [];
    const deduplicated = [];
    ordered.forEach(item => {
        if (!directMarketingIsHoldAction(item && item.windowEntry && item.windowEntry.action)) {
            deduplicated.push(item);
            return;
        }
        const itemBounds = directMarketingWindowBounds(item);
        const matchIndex = deduplicated.findIndex(existing => {
            if (!directMarketingIsHoldAction(existing && existing.windowEntry && existing.windowEntry.action)) return false;
            const itemAction = String(item && item.windowEntry && item.windowEntry.action || '').toLowerCase();
            const existingAction = String(existing && existing.windowEntry && existing.windowEntry.action || '').toLowerCase();
            if (!itemAction || itemAction !== existingAction) return false;
            const existingBounds = directMarketingWindowBounds(existing);
            if (!itemBounds.valid || !existingBounds.valid) return false;
            if (itemBounds.start >= existingBounds.end || existingBounds.start >= itemBounds.end) return false;
            const samePrice = directMarketingWindowPriceSignature(item) === directMarketingWindowPriceSignature(existing);
            const itemUnpriced = directMarketingWindowPriceSignature(item) === '[null,null,null,null]';
            const existingUnpriced = directMarketingWindowPriceSignature(existing) === '[null,null,null,null]';
            const exact = itemBounds.start === existingBounds.start && itemBounds.end === existingBounds.end;
            const itemContained = itemBounds.start >= existingBounds.start && itemBounds.end <= existingBounds.end;
            const existingContained = existingBounds.start >= itemBounds.start && existingBounds.end <= itemBounds.end;
            const sameContract = directMarketingHoldCompactionSignature(item)
                === directMarketingHoldCompactionSignature(existing);
            return sameContract && (
                (exact && samePrice)
                || (directMarketingNeutralHoldProjection(item) && itemContained && (itemUnpriced || samePrice))
                || (directMarketingNeutralHoldProjection(existing) && existingContained && (existingUnpriced || samePrice))
            );
        });
        if (matchIndex < 0) {
            deduplicated.push(item);
            return;
        }
        const existing = deduplicated[matchIndex];
        const keepPreferredBounds = !(
            directMarketingNeutralHoldProjection(existing)
            && directMarketingNeutralHoldProjection(item)
        );
        deduplicated[matchIndex] = directMarketingMergeHoldItems(existing, item, keepPreferredBounds);
    });

    return deduplicated.reduce((result, item) => {
        const previous = result[result.length - 1];
        if (!previous || !directMarketingNeutralHoldProjection(previous) || !directMarketingNeutralHoldProjection(item)) {
            result.push(item);
            return result;
        }
        const previousBounds = directMarketingWindowBounds(previous);
        const itemBounds = directMarketingWindowBounds(item);
        const sameContract = directMarketingWindowPriceSignature(previous)
            === directMarketingWindowPriceSignature(item)
            && directMarketingHoldCompactionSignature(previous, false)
                === directMarketingHoldCompactionSignature(item, false);
        if (
            previousBounds.valid
            && itemBounds.valid
            && Math.abs(itemBounds.start - previousBounds.end) <= 1000
            && sameContract
        ) {
            result[result.length - 1] = directMarketingMergeHoldItems(previous, item);
        } else {
            result.push(item);
        }
        return result;
    }, []);
}

function directMarketingPruneCoveredHoldDiagnostics(items, operational) {
    const activeHolds = (Array.isArray(operational) ? operational : []).filter(item => (
        directMarketingIsHoldAction(item && item.windowEntry && item.windowEntry.action)
        && item.execution
        && item.execution.holdActive === true
        && item.execution.active === true
    ));
    return (Array.isArray(items) ? items : []).filter(item => {
        if (!directMarketingIsHoldAction(item && item.windowEntry && item.windowEntry.action)) return true;
        const bounds = directMarketingWindowBounds(item);
        if (!bounds.valid) return true;
        return !activeHolds.some(activeItem => {
            const activeBounds = directMarketingWindowBounds(activeItem);
            return activeBounds.valid
                && activeBounds.start <= bounds.start
                && bounds.end <= activeBounds.end;
        });
    });
}

function directMarketingActiveHoldDisplay(data) {
    const plan = getDirectMarketingPlan(data);
    const monitor = data && data.direct_marketing_monitor && typeof data.direct_marketing_monitor === 'object'
        ? data.direct_marketing_monitor
        : (data && data.storage_plan_meta && data.storage_plan_meta.direct_marketing_monitor
            && typeof data.storage_plan_meta.direct_marketing_monitor === 'object'
            ? data.storage_plan_meta.direct_marketing_monitor
            : null);
    const physicalAction = directMarketingRuntimePhysicalAction(data);
    const physicalHoldActive = physicalAction && physicalAction.holdActive === true;
    // Eine Planung oder Monitor-Projektion ist noch keine wirksame Speicherregelung.
    // HOLD wird erst angezeigt, wenn der gebundene Storage-Manager-Ausgang samt
    // frischem POWER_SETTINGS-Readback den Ladeblock bestätigt.
    if (!physicalHoldActive) return null;
    const mode = directMarketingModeLabel(
        directMarketingNormalizeMode((monitor && monitor.mode) || (plan && plan.mode))
    );
    const untilTs = Math.max(
        directMarketingTimestampMs(physicalAction && physicalAction.endTs)
    );
    const until = untilTs > 0 ? mobileStorageTime(untilTs) : '';
    const status = `${until && until !== '--' ? 'Laden bis ' + until + ' Uhr gesperrt' : 'Laden gesperrt'} · Entladen erlaubt`;
    return {
        title: 'Speicherplatz halten',
        target: '',
        curve: status,
        status,
        badge: `Speicherregelung · DV ${mode} · bestätigt`,
        source: 'confirmed_runtime'
    };
}

function directMarketingPlannedHoldHint(data = {}) {
    const plan = getDirectMarketingPlan(data);
    const monitor = data && data.direct_marketing_monitor && typeof data.direct_marketing_monitor === 'object'
        ? data.direct_marketing_monitor
        : (data && data.storage_plan_meta && data.storage_plan_meta.direct_marketing_monitor
            && typeof data.storage_plan_meta.direct_marketing_monitor === 'object'
            ? data.storage_plan_meta.direct_marketing_monitor
            : null);
    if (!isDirectMarketingVisible(data, plan, monitor)) return '';
    const monitorAction = String(monitor && monitor.current_action || '').toLowerCase();
    const monitorTargetState = String(monitor && monitor.policy_target_state || '').toUpperCase();
    const monitorPlansHold = Boolean(
        monitor
        && directMarketingIsHoldAction(monitorAction)
        && (
            monitorTargetState === 'CHARGE_BLOCK_WAIT'
            || (monitorTargetState === 'HEADROOM_EXPORT' && monitor.headroom_hold_active === true)
        )
    );
    const plannedWindow = collectDirectMarketingWindows(null, monitor, plan).some(windowEntry => (
        windowEntry
        && windowEntry.current === true
        && directMarketingIsHoldAction(windowEntry.action)
    ));
    return monitorPlansHold || plannedWindow ? 'Geplant: Speicherplatz halten' : '';
}

function storageOperationalDisplay(data = {}) {
    const confirmedHold = directMarketingActiveHoldDisplay(data);
    if (confirmedHold) {
        return {
            state: 'hold',
            label: confirmedHold.title,
            detail: [confirmedHold.status, data.storage_market_control_text].filter(Boolean).join(' '),
            badge: confirmedHold.badge,
            color: '#f59e0b',
            active: true,
            holdActive: true,
            confirmed: true,
            hideCurveDetails: true,
            plannedHint: '',
            source: confirmedHold.source
        };
    }

    const marketText = typeof data.storage_market_control_text === 'string'
        ? data.storage_market_control_text : '';
    const stateRaw = String(data.storage_state || '').trim();
    const state = stateRaw.toLowerCase();
    const unconfirmedHoldStates = new Set([
        'direct_marketing_phase5_pv_store_wait',
        'direct_marketing_charge_block_wait',
        'direct_marketing_eco_plus_headroom_hold'
    ]);
    const autoStates = new Set([
        '',
        'auto',
        'normal',
        'auto_night_release',
        'parallel_evening_release',
        'target_reached_auto',
        ...unconfirmedHoldStates
    ]);
    const colors = {
        auto: '#818cf8',
        normal: '#818cf8',
        auto_night_release: '#818cf8',
        parallel_evening_release: '#818cf8',
        target_reached_auto: '#818cf8',
        charge: '#f59e0b',
        discharge: '#10b981',
        idle: '#6b7280',
        price_override: '#06b6d4',
        grid_charge: '#06b6d4',
        morning_autonomy: '#38bdf8',
        emergency_power: '#ef4444',
        stopped: '#ef4444'
    };
    const plannedHint = directMarketingPlannedHoldHint(data);
    return {
        state: autoStates.has(state) ? 'auto' : state,
        label: autoStates.has(state)
            ? 'AUTO'
            : storageStateDisplayLabel(stateRaw, data.storage_state_label),
        detail: marketText,
        badge: autoStates.has(state) ? 'E3/DC regelt frei' : '',
        color: colors[state] || 'var(--regler-neutral, #adb5bd)',
        active: !autoStates.has(state),
        holdActive: false,
        confirmed: false,
        hideCurveDetails: false,
        plannedHint,
        source: stateRaw ? 'storage_state' : 'missing'
    };
}

function directMarketingPriceText(windowEntry) {
    const billing = parseFloat(windowEntry && windowEntry.avg_billing_ct);
    const netSell = parseFloat(
        windowEntry && (windowEntry.avg_net_sell_ct ?? windowEntry.net_sell_ct)
    );
    const market = parseFloat(windowEntry && windowEntry.avg_market_ct);
    const marketSource = String(
        windowEntry && windowEntry.market_price_source || ''
    ).trim();
    const marketResolutionMin = parseFloat(
        windowEntry && windowEntry.market_price_resolution_min
    );
    const format = value => value.toLocaleString(
        'de-DE',
        {minimumFractionDigits: 2, maximumFractionDigits: 2}
    ) + ' ct/kWh';
    const parts = [];
    if (Number.isFinite(billing)) parts.push('Abrechnung ' + format(billing));
    if (Number.isFinite(market)) {
        const marketMeta = [];
        if (marketSource) marketMeta.push(marketSource);
        if (Number.isFinite(marketResolutionMin) && marketResolutionMin > 0) {
            marketMeta.push(
                marketResolutionMin.toLocaleString(
                    'de-DE',
                    {maximumFractionDigits: 1}
                ) + ' Min'
            );
        }
        parts.push(
            'Börse ' + format(market)
            + (marketMeta.length ? ' (' + marketMeta.join(' · ') + ')' : '')
        );
    }
    if (Number.isFinite(netSell)) parts.push('Verkauf netto ' + format(netSell));
    return parts.join(' · ');
}

function directMarketingPriceBreakdownHtml(windowEntry, economics) {
    windowEntry = windowEntry && typeof windowEntry === 'object' ? windowEntry : {};
    economics = economics && typeof economics === 'object' ? economics : {};
    const isPvStore = String(windowEntry.action || '').toLowerCase() === 'eco_plus_store_pv_candidate';
    const grossSell = parseFloat(windowEntry.avg_gross_sell_ct ?? windowEntry.gross_sell_ct);
    const feeCost = parseFloat(windowEntry.avg_fee_cost_ct ?? windowEntry.fee_cost_ct);
    const opportunity = isPvStore ? parseFloat(economics.pv_shift_opportunity_ct) : NaN;
    const spread = isPvStore ? parseFloat(economics.pv_shift_spread_ct_per_kwh) : NaN;
    const format = value => value.toLocaleString(
        'de-DE',
        {minimumFractionDigits: 2, maximumFractionDigits: 2}
    ) + ' ct/kWh';
    const parts = [];
    if (Number.isFinite(grossSell)) parts.push('Marktpreis brutto ' + format(grossSell));
    if (Number.isFinite(feeCost)) parts.push('Gebühren ' + format(feeCost));
    if (Number.isFinite(opportunity)) parts.push('Plan-Opportunitätskosten ' + format(opportunity));
    if (Number.isFinite(spread)) parts.push('PV-Verschiebespread ' + format(spread));
    if (!parts.length) return '';
    return `
        <details class="small mt-1">
            <summary class="text-muted" style="cursor:pointer;">Rechenweg</summary>
            <span class="d-block text-muted mt-1">${directMarketingHtmlEscape(parts.join(' | '))}</span>
        </details>
    `;
}

function directMarketingAllocationSummaryHtml(allocation) {
    allocation = allocation && typeof allocation === 'object' ? allocation : {};
    if (allocation.evaluated !== true) return '';
    const nonNegativeNumber = value => {
        const parsed = parseFloat(value);
        return Number.isFinite(parsed) ? Math.max(0, parsed) : null;
    };
    const nonNegativeInteger = value => {
        const parsed = parseInt(value, 10);
        return Number.isFinite(parsed) ? Math.max(0, parsed) : null;
    };
    const requestedWh = nonNegativeNumber(allocation.requested_stored_wh);
    const selectedWh = nonNegativeNumber(allocation.selected_stored_wh);
    const remainingWh = nonNegativeNumber(allocation.remaining_stored_wh);
    const candidateSlots = nonNegativeInteger(allocation.candidate_slot_count);
    const selectedSlots = nonNegativeInteger(allocation.selected_slot_count);
    const marginal = allocation.marginal_slot && typeof allocation.marginal_slot === 'object'
        ? allocation.marginal_slot
        : {};
    const sourceContract = allocation.source_contract && typeof allocation.source_contract === 'object'
        ? allocation.source_contract
        : {};
    const marginalNetSell = parseFloat(marginal.net_sell_ct);
    const summaryParts = [];
    if (selectedWh !== null && requestedWh !== null && requestedWh > 0) {
        summaryParts.push(
            directMarketingKwhText(selectedWh / 1000)
            + ' von '
            + directMarketingKwhText(requestedWh / 1000)
        );
    } else if (selectedWh !== null) {
        summaryParts.push(directMarketingKwhText(selectedWh / 1000));
    } else if (requestedWh !== null && requestedWh > 0) {
        summaryParts.push('Bedarf ' + directMarketingKwhText(requestedWh / 1000));
    }
    if (candidateSlots !== null && candidateSlots > 0 && selectedSlots !== null) {
        summaryParts.push(selectedSlots + '/' + candidateSlots + ' Slots');
    }
    if (Number.isFinite(marginalNetSell)) {
        summaryParts.push(
            'Grenzpreis Verkauf netto '
            + marginalNetSell.toLocaleString(
                'de-DE',
                {minimumFractionDigits: 2, maximumFractionDigits: 2}
            )
            + ' ct/kWh'
        );
    }
    if (!summaryParts.length) return '';
    const allocationText = summaryParts.join(' · ');
    const allocationLine = allocationText ? ('Allokation: ' + allocationText) : '';
    const detailParts = [
        'Negativpreis-Schutz zuerst, innerhalb der Preisklasse Verkauf netto aufsteigend',
        'Slotleistung = Minimum aus Batterielimit, PV-Prognose und Restbedarf'
    ];
    if (sourceContract.aux_ac_used === true) {
        detailParts.push('Quelle E3DC-DC plus ausdrücklich freigegebener Zusatz-WR-AC');
        const dcDeficitWh = nonNegativeNumber(sourceContract.dc_forecast_deficit_wh);
        if (dcDeficitWh !== null && dcDeficitWh > 50) {
            detailParts.push(
                'nachgewiesene DC-Prognoseunterdeckung '
                + directMarketingKwhText(dcDeficitWh / 1000)
            );
        }
    } else {
        detailParts.push('Quelle nur E3DC-DC');
        if (sourceContract.aux_ac_user_release === true) {
            detailParts.push('Zusatz-WR-AC aktuell nicht benötigt oder nicht belastbar freigegeben');
        }
    }
    if (remainingWh !== null && remainingWh > 50) {
        detailParts.push('noch ' + directMarketingKwhText(remainingWh / 1000) + ' offen');
    }
    return `
        <details class="mt-1">
            <summary class="text-info" style="cursor:pointer;">PV-Ladeallokation: ${directMarketingHtmlEscape(allocationText)}</summary>
            <span class="d-block text-muted mt-1">${directMarketingHtmlEscape(detailParts.join(' | '))}</span>
        </details>
    `;
}

function directMarketingWindowDurationH(windowEntry) {
    if (!windowEntry || typeof windowEntry !== 'object') return null;
    const start = parseFloat(windowEntry.start_ts || 0);
    const end = parseFloat(windowEntry.end_ts || 0);
    if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) return null;
    return (end - start) / 3600000;
}

function directMarketingWindowDisplayKwh(windowEntry) {
    const selectedWh = parseFloat(windowEntry && windowEntry.export_segment_selected_wh);
    const raw = parseFloat(windowEntry && windowEntry.theoretical_kwh);
    const power = parseFloat(windowEntry && windowEntry.max_power_w);
    const durationH = directMarketingWindowDurationH(windowEntry);
    const powerKwh = Number.isFinite(power) && power > 0 && Number.isFinite(durationH) && durationH > 0
        ? (power * durationH) / 1000
        : null;
    if (Number.isFinite(selectedWh) && selectedWh > 0) {
        const selectedKwh = selectedWh / 1000;
        return powerKwh !== null ? Math.min(selectedKwh, powerKwh) : selectedKwh;
    }
    if (Number.isFinite(raw) && raw > 0) {
        if (powerKwh !== null && raw > powerKwh + 0.05) return powerKwh;
        return raw;
    }
    return powerKwh !== null && powerKwh > 0 ? powerKwh : null;
}

function directMarketingEnergyText(windowEntry) {
    const parts = [];
    const kwh = directMarketingWindowDisplayKwh(windowEntry);
    const power = parseFloat(windowEntry && windowEntry.max_power_w);
    if (Number.isFinite(kwh) && kwh > 0) parts.push(directMarketingKwhText(kwh));
    if (Number.isFinite(power) && power > 0) parts.push(mobileStoragePower(power));
    return parts.join(' bei ');
}

function directMarketingSegmentBudgetText(windowEntry) {
    if (!windowEntry || typeof windowEntry !== 'object') return '';
    const source = String(windowEntry.export_segment_budget_source || '').toLowerCase();
    if (!source) return '';
    const nextRecharge = windowEntry.export_segment_next_recharge_ts
        ? mobileStorageTime(windowEntry.export_segment_next_recharge_ts)
        : '';
    const segmentStart = windowEntry.export_segment_start_ts
        ? mobileStorageTime(windowEntry.export_segment_start_ts)
        : '';
    const segmentEnd = windowEntry.export_segment_end_ts
        ? mobileStorageTime(windowEntry.export_segment_end_ts)
        : '';
    if (source === 'current_soc') {
        return nextRecharge
            ? 'Budget: aktueller Akku bis PV-Speichern ' + nextRecharge
            : 'Budget: aktueller Akku';
    }
    if (source.includes('forecast_pv_surplus')) {
        return segmentStart
            ? 'Budget: PV-Nachladung ab ' + segmentStart
            : 'Budget: PV-Nachladung';
    }
    if (segmentEnd) return 'Budgetfenster bis ' + segmentEnd;
    return '';
}

function directMarketingWindowRowHtml(windowEntry, economics, executionContract = null) {
    executionContract = executionContract || {};
    const visual = directMarketingWindowVisual(windowEntry.action, executionContract);
    const {start, end} = directMarketingPlanWindowTimes(windowEntry);
    const action = directMarketingActionLabel(windowEntry.action);
    const actionDetail = action === visual.label ? '' : action;
    const price = directMarketingPriceText(windowEntry);
    const energy = directMarketingEnergyText(windowEntry);
    const spread = directMarketingProfitText(directMarketingSpreadForAction(windowEntry.action, economics));
    const spreadLabel = directMarketingSpreadLabelForAction(windowEntry.action);
    const reason = directMarketingReasonLabel(windowEntry.reason);
    const compactedSlotCount = Math.max(
        1,
        parseInt(windowEntry._compacted_slot_count || windowEntry.slot_count || 1, 10)
    );
    const compactedSlots = compactedSlotCount > 1
        ? compactedSlotCount + ' zusammenhängende Viertelstunden'
        : '';
    const budget = directMarketingSegmentBudgetText(windowEntry);
    const effectiveUntil = executionContract.holdActive && executionContract.effectiveUntilTs
        ? mobileStorageTime(executionContract.effectiveUntilTs)
        : '';
    const holdEffect = executionContract.holdActive
        ? (
            executionContract.runtimeHoldActive
                ? `Laden gesperrt${effectiveUntil && effectiveUntil !== '--' ? ' bis ' + effectiveUntil + ' Uhr' : ''}; Entladen bleibt erlaubt`
                : `Laden in diesem Planabschnitt gesperrt${effectiveUntil && effectiveUntil !== '--' ? ' bis ' + effectiveUntil + ' Uhr' : ''}; Entladen bleibt erlaubt`
        )
        : '';
    const planInterval = executionContract.runtimeHoldActive
        && start
        && end
        ? `Planabschnitt ${start}-${end}`
        : '';
    const marginClass = String(windowEntry.margin_class || windowEntry.market_window_margin_class || '');
    const marginSummary = executionContract.marketOnly
        ? (marginClass === 'mixed'
            ? `gemischter Netto-Grenzerlös: ${parseInt(windowEntry.positive_margin_slot_count || 0, 10)} Slot(s) positiv, ${parseInt(windowEntry.nonpositive_margin_slot_count || 0, 10)} nicht positiv`
            : (marginClass === 'positive'
                ? 'Netto-Grenzerlös in allen Slots positiv: Einspeisung wirtschaftlich zulässig'
                : (marginClass === 'nonpositive'
                    ? 'Netto-Grenzerlös nicht positiv: Einspeisung begrenzen'
                    : (marginClass.includes('invalid') ? 'Abrechnungsvertrag unvollständig: Einspeisung fail-closed begrenzen' : ''))))
        : '';
    const exportConstraint = windowEntry.hard_export_limit_active
        || windowEntry.export_constraint_class === 'negative_hard'
        || windowEntry.export_constraint_class === 'negative_net_revenue_hard'
        || windowEntry.export_constraint_class === 'negative_margin_invalid_hard'
        ? `Netto-Grenzerlös nicht positiv/ungültig | Exportlimit ${Math.max(0, parseInt(windowEntry.hard_export_limit_w ?? windowEntry.curtail_export_limit_w ?? 0, 10) || 0).toLocaleString('de-DE')} W angefordert`
        : (windowEntry.export_constraint_class === 'eeg_soft' || windowEntry.pv_store_price_class === 'eeg_soft' || windowEntry.pv_store_soft_threshold
            ? 'EEG-Schwelle weich | Einspeisung zulässig'
            : '');
    const executionState = executionContract.marketOnly
        ? 'reines Marktfenster; PV_STORE und Exportfreigabe werden getrennt geplant'
        : executionContract.executionBlocked
        ? 'aktuell nicht ausgeführt: ' + (executionContract.blockReason || 'keine gebundene Runtime-Ausführung')
        : executionContract.holdActive
        ? (executionContract.runtimeHoldActive ? 'Regelwirkung aktiv' : 'zur Ausführung eingeplant')
        : executionContract.active
        ? 'zur Ausführung freigegeben'
        : executionContract.passivePlanEffective
        ? 'Kurvenladung im E3DC-AUTO-Rahmen bestätigt'
        : executionContract.passivePlanHint && executionContract.planned
        ? 'Kurvenladung im E3DC-AUTO-Rahmen eingeplant'
        : executionContract.planned
        ? 'zur Ausführung eingeplant'
        : (executionContract.candidateOnly ? 'nicht freigegeben: ' + (executionContract.blockReason || 'keine ausführbare Planbindung') : '');
    const detailParts = [holdEffect, planInterval, price, energy, marginSummary, spread ? spreadLabel + ' ' + spread : '', reason, compactedSlots, exportConstraint, budget, executionState].filter(Boolean);
    const priceBreakdown = directMarketingPriceBreakdownHtml(windowEntry, economics);
    const titleParts = [
        visual.label + ': ' + (start || '--') + ' bis ' + (end || '--'),
        actionDetail,
        ...detailParts
    ].filter(Boolean);
    const passiveHouseSupply = String(windowEntry.action || '').toLowerCase()
        === 'eco_plus_house_supply'
        && executionContract.executionBlocked !== true
        && executionContract.candidateOnly !== true;
    const currentBadge = windowEntry.current === true || executionContract.runtimeHoldActive
        ? (executionContract.runtimeHoldActive
            ? '<span class="badge bg-warning bg-opacity-10 text-warning border border-warning border-opacity-25">jetzt wirksam</span>'
            : executionContract.passivePlanEffective
            ? '<span class="badge bg-success bg-opacity-10 text-success border border-success border-opacity-25">AUTO-Rahmen bestätigt</span>'
            : executionContract.passivePlanHint && executionContract.planned
            ? '<span class="badge bg-info bg-opacity-10 text-info border border-info border-opacity-25">AUTO-Kurvenrahmen geplant</span>'
            : executionContract.active
            ? '<span class="badge bg-success bg-opacity-10 text-success border border-success border-opacity-25">aktuell und freigegeben</span>'
            : passiveHouseSupply
            ? '<span class="badge bg-info bg-opacity-10 text-info border border-info border-opacity-25">E3DC-AUTO aktiv</span>'
            : '<span class="badge bg-secondary bg-opacity-10 text-secondary border border-secondary border-opacity-25">aktuell nicht ausgeführt</span>')
        : '';
    const displayStart = executionContract.runtimeHoldActive ? 'jetzt' : start;
    const displayEnd = executionContract.runtimeHoldActive && effectiveUntil && effectiveUntil !== '--'
        ? effectiveUntil
        : end;

    return `
        <div class="d-flex gap-2 align-items-start py-2 border-top border-secondary border-opacity-10" title="${directMarketingHtmlEscape(titleParts.join('\n'))}">
            <span class="d-inline-flex align-items-center justify-content-center rounded-circle flex-shrink-0" style="width:24px;height:24px;border:1px solid ${visual.color};color:${visual.color};background:${visual.color}18;">
                <i class="fas ${visual.icon}" style="font-size:0.72rem;"></i>
            </span>
            <span class="flex-grow-1">
                <span class="d-flex flex-wrap gap-2 align-items-center">
                    <span class="fw-bold" style="color:${visual.color};">${directMarketingHtmlEscape(visual.label)}</span>
                    <span class="text-body">${directMarketingHtmlEscape((displayStart || '--') + '-' + (displayEnd || '--'))}</span>
                    ${currentBadge}
                    ${actionDetail ? `<span class="text-muted">${directMarketingHtmlEscape(actionDetail)}</span>` : ''}
                </span>
                <span class="d-block text-muted">${directMarketingHtmlEscape(detailParts.join(' | ') || 'noch ohne Detailwerte')}</span>
                ${priceBreakdown}
            </span>
        </div>
    `;
}

function renderDirectMarketingCurveSection(data = null) {
    const section = document.getElementById('sc-direct-marketing-section');
    if (!section) return;
    const summaryEl = document.getElementById('sc-direct-marketing-summary');
    const windowsEl = document.getElementById('sc-direct-marketing-windows');
    data = data || window._storageLiveData || {};
    const plan = getDirectMarketingPlan(data);
    const monitor = getDirectMarketingMonitor(data);
    const report = getDirectMarketingDailyReport(data);
    const marketValueSolar = getMarketValueSolar(data);
    const marketValueSolarTextOnly = formatMarketValueSolarSummary(marketValueSolar, false);
    const marketValueSolarTitleOnly = formatMarketValueSolarTitle(marketValueSolar);

    if (!isDirectMarketingVisible(data, plan, monitor)) {
        if (marketValueSolarTextOnly) {
            section.style.display = '';
            if (summaryEl) {
                summaryEl.innerHTML = `
                    <div class="d-flex flex-wrap gap-2 align-items-center mb-2" title="${directMarketingHtmlEscape(marketValueSolarTitleOnly)}">
                        <span class="badge bg-info bg-opacity-10 text-info border border-info border-opacity-25">Analyse</span>
                        <span class="text-info fw-bold">${directMarketingHtmlEscape(marketValueSolarTextOnly)}</span>
                        <span class="text-muted">keine Regelwirkung</span>
                    </div>
                    <div class="text-muted">Der Monitor berechnet den vorläufigen Monatswert-Solar-Trend aus der Netztransparenz-Solarhochrechnung und Day-Ahead-Preisen von SMARD. Er steuert keinen Speicher- oder Netzbefehl.</div>
                `;
            }
            if (windowsEl) windowsEl.innerHTML = '';
        } else {
            section.style.display = 'none';
            if (summaryEl) summaryEl.innerHTML = '';
            if (windowsEl) windowsEl.innerHTML = '';
        }
        return;
    }

    const windows = collectDirectMarketingWindows(report, monitor, plan);
    const modeRaw = directMarketingNormalizeMode((monitor && monitor.mode) || (plan && plan.mode));
    section.style.display = '';
    const economics = (monitor && monitor.economics && typeof monitor.economics === 'object') ? monitor.economics
        : ((report && report.latest_economics && typeof report.latest_economics === 'object') ? report.latest_economics
            : ((plan && plan.economics && typeof plan.economics === 'object') ? plan.economics : {}));
    const modeLabel = directMarketingModeLabel(modeRaw || (report && report.latest_summary && report.latest_summary.mode));
    const shadow = (monitor && (monitor.shadow === true || monitor.commands_allowed === false))
        || (plan && plan.flags && plan.flags.commands_allowed === false);
    const physicalAction = directMarketingRuntimePhysicalAction(data);
    const active = Boolean(physicalAction) || (monitor && monitor.active === true);
    const priceCurveAllowed = Boolean(plan && plan.flags && plan.flags.price_curve_allowed === true);
    const stateText = active ? 'aktiv'
        : (priceCurveAllowed ? 'Preisführung der Sicherheitsladekurve freigegeben'
            : shadow ? 'Beobachtung, keine Befehle'
            : ((monitor && monitor.state === 'waiting') ? 'wartet auf Fenster' : 'beobachtet'));
    const stateColor = active ? 'text-success' : (priceCurveAllowed ? 'text-info' : (shadow ? 'text-warning' : 'text-muted'));
    const owner = (monitor && monitor.plan_owner) || (plan && plan.plan_owner) || 'direct_marketing';
    const reasonGroups = directMarketingReasonGroups(monitor);
    const uniqueReasons = values => values.filter(Boolean).filter((label, idx, arr) => arr.indexOf(label) === idx).slice(0, 4);
    const uniqueBlockers = uniqueReasons(reasonGroups.blockers);
    const uniqueCandidates = uniqueReasons(reasonGroups.candidates);
    const uniqueDiagnostics = uniqueReasons(reasonGroups.diagnostics);
    const pvSpread = directMarketingProfitText(economics.pv_shift_spread_ct_per_kwh);
    const gridSpread = directMarketingProfitText(economics.grid_spread_ct_per_kwh);
    const spreadParts = [];
    if (pvSpread) spreadParts.push('<span>PV-Verschiebespread <span class="' + (parseFloat(economics.pv_shift_spread_ct_per_kwh) >= 0 ? 'text-success' : 'text-danger') + ' fw-bold">' + directMarketingHtmlEscape(pvSpread) + '</span></span>');
    if (gridSpread) spreadParts.push('<span>Netz-Verschiebespread <span class="' + (parseFloat(economics.grid_spread_ct_per_kwh) >= 0 ? 'text-success' : 'text-danger') + ' fw-bold">' + directMarketingHtmlEscape(gridSpread) + '</span></span>');
    const reportParts = [];
    if (report && typeof report === 'object') {
        const selectedExportKwh = directMarketingSelectedExportKwh(plan);
        const wearBudget = plan && plan.battery_wear_budget && typeof plan.battery_wear_budget === 'object'
            ? plan.battery_wear_budget
            : {};
        const dailyBudgetKwh = Math.max(0, parseFloat(wearBudget.daily_export_limit_wh || 0) || 0) / 1000;
        const legacyTheoreticalExportKwh = parseFloat(report.theoretical_export_kwh || 0);
        const gridKwh = parseFloat(report.theoretical_grid_charge_kwh || 0);
        const profit = parseFloat(report.theoretical_window_profit_eur || 0);
        const realExportKwh = parseFloat(report.real_export_kwh || 0);
        const realPvStoreKwh = parseFloat(report.real_pv_store_kwh || 0);
        const realRevenue = parseFloat(report.real_export_revenue_eur || 0);
        if (realExportKwh > 0) reportParts.push('Ist-Verkauf ' + directMarketingKwhText(realExportKwh));
        if (realPvStoreKwh > 0) reportParts.push('Ist-PV-Speichern ' + directMarketingKwhText(realPvStoreKwh));
        if (realRevenue > 0) reportParts.push('Ist-Erlös ' + realRevenue.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' EUR');
        if (selectedExportKwh > 0) reportParts.push('Ausgewählter Plan-Verkauf ' + directMarketingKwhText(selectedExportKwh));
        if (dailyBudgetKwh > 0) reportParts.push('Theoretisches Tagesbudget ' + directMarketingKwhText(dailyBudgetKwh));
        else if (legacyTheoreticalExportKwh > 0) reportParts.push('Theoretisches Tagesbudget ' + directMarketingKwhText(legacyTheoreticalExportKwh));
        if (gridKwh > 0) reportParts.push('Plan-Netzladen ' + directMarketingKwhText(gridKwh));
        if (profit > 0) reportParts.push('Plan-Fensterwert ' + profit.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' EUR');
    }
    const marketValueSolarText = formatMarketValueSolarSummary(marketValueSolar, false);
    const marketValueSolarTitle = formatMarketValueSolarTitle(marketValueSolar);
    if (marketValueSolarText) reportParts.push(marketValueSolarText);
    const allocationHtml = directMarketingAllocationSummaryHtml(
        plan && plan.pv_store_allocation
    );

    if (summaryEl) {
        summaryEl.innerHTML = `
            <div class="d-flex flex-wrap gap-2 align-items-center mb-2">
                <span class="badge bg-success bg-opacity-10 text-success border border-success border-opacity-25">${directMarketingHtmlEscape(modeLabel)}</span>
                <span class="${stateColor} fw-bold">${directMarketingHtmlEscape(stateText)}</span>
                <span class="text-muted">Regler ${directMarketingHtmlEscape(owner)}</span>
                ${spreadParts.map(part => '<span class="text-muted">' + part + '</span>').join('')}
            </div>
            <div class="text-muted">Die Entscheidungsmarge ist das harte Freigabegate nach Gebühren, Wirkungsgrad, Batteriealterung und Sicherheitsaufschlag. Der PV-/Netz-Verschiebespread beschreibt dagegen nur den Preisabstand der jeweiligen Energiequelle.</div>
            ${uniqueBlockers.length ? '<div class="mt-1 text-warning">Aktuell blockiert: ' + directMarketingHtmlEscape(uniqueBlockers.join(', ')) + '</div>' : ''}
            ${uniqueCandidates.length ? '<div class="mt-1 text-muted">Nicht ausgewählte Kandidaten: ' + directMarketingHtmlEscape(uniqueCandidates.join(', ')) + '</div>' : ''}
            ${uniqueDiagnostics.length ? '<div class="mt-1 text-info">Allokationshinweise: ' + directMarketingHtmlEscape(uniqueDiagnostics.join(', ')) + '</div>' : ''}
            ${reportParts.length ? '<div class="mt-1 text-muted" title="' + directMarketingHtmlEscape(marketValueSolarTitle) + '">Tagesfenster: ' + directMarketingHtmlEscape(reportParts.join(' | ')) + '</div>' : ''}
            ${allocationHtml}
        `;
    }

    if (windowsEl) {
        const decorated = windows.map(windowEntry => ({
            windowEntry,
            execution: directMarketingWindowExecutionContract(windowEntry, monitor, plan, physicalAction)
        }));
        const marketWindows = decorated.filter(item => item.execution.marketOnly);
        const operationalBase = directMarketingCompactNeutralHouseSupplyWindows(
            directMarketingCompactHoldWindows(
                decorated.filter(item => !item.execution.marketOnly && (!item.execution.candidateOnly || item.execution.active))
            )
        );
        const operational = directMarketingCompleteOperationalTimeline(
            operationalBase,
            decorated,
            monitor,
            plan,
            physicalAction
        );
        const diagnostic = directMarketingPruneCoveredHoldDiagnostics(
            directMarketingCompactHoldWindows(
                decorated.filter(item => item.execution.candidateOnly && !item.execution.active)
            ),
            operational
        );
        const shown = operational.slice(0, 10);
        const hidden = operational.slice(10);
        if (!shown.length) {
            windowsEl.innerHTML = '<div class="border-top border-secondary border-opacity-10 pt-2 text-muted">Keine freigegebenen Verkaufs-, Lade- oder Speicherplatzfenster im aktuellen Plan.</div>';
        } else {
            windowsEl.innerHTML = '<div class="border-top border-secondary border-opacity-10 pt-2 fw-bold text-muted">Wirksamer Plan</div>'
                + shown.map(item => directMarketingWindowRowHtml(item.windowEntry, economics, item.execution)).join('')
                + (hidden.length ? `
                    <details class="mt-1">
                        <summary class="text-muted" style="cursor:pointer;">${hidden.length} weitere Fenster anzeigen</summary>
                        ${hidden.map(item => directMarketingWindowRowHtml(item.windowEntry, economics, item.execution)).join('')}
                    </details>
                ` : '');
        }
        if (diagnostic.length) {
            windowsEl.innerHTML += `
                <details class="mt-2">
                    <summary class="text-muted" style="cursor:pointer;">${diagnostic.length} nicht freigegebene Kandidaten (Diagnose)</summary>
                    ${diagnostic.map(item => directMarketingWindowRowHtml(item.windowEntry, economics, item.execution)).join('')}
                </details>
            `;
        }
        if (marketWindows.length) {
            windowsEl.innerHTML = '<div class="border-top border-secondary border-opacity-10 pt-2 fw-bold text-muted">Bekannte Marktfenster (keine Aktionswirkung)</div>'
                + marketWindows.map(item => directMarketingWindowRowHtml(item.windowEntry, economics, item.execution)).join('')
                + windowsEl.innerHTML;
        }
    }
}

function renderDirectMarketingDashboardStatus(data = null) {
    const wrap = document.getElementById('wb-stor-dv-status');
    if (!wrap) return;
    const badge = document.getElementById('wb-stor-dv-badge');
    const detail = document.getElementById('wb-stor-dv-detail');
    data = data || window._storageLiveData || {};
    const plan = getDirectMarketingPlan(data);
    const monitor = getDirectMarketingMonitor(data);
    const report = getDirectMarketingDailyReport(data);
    const marketValueSolar = getMarketValueSolar(data);
    const marketValueSolarText = formatMarketValueSolarSummary(marketValueSolar, true);
    const marketValueSolarTitle = formatMarketValueSolarTitle(marketValueSolar);

    const isDvActive = isDirectMarketingVisible(data, plan, monitor);
    const hasActiveMwSolar = marketValueSolarText && report && report.enabled !== false && report.status !== 'disabled';

    if (!isDvActive && !hasActiveMwSolar) {
        wrap.style.display = 'none';
        if (badge) badge.textContent = '--';
        if (detail) {
            detail.textContent = '--';
            detail.title = '';
        }
        return;
    }

    if (!isDvActive && hasActiveMwSolar) {
        wrap.style.display = '';
        if (badge) {
            badge.textContent = 'MW Solar';
            badge.className = 'badge rounded-pill bg-info bg-opacity-25 text-info border border-info border-opacity-25';
            badge.title = marketValueSolarTitle;
        }
        if (detail) {
            detail.textContent = marketValueSolarText;
            detail.title = marketValueSolarTitle;
        }
        return;
    }

    const windows = collectDirectMarketingWindows(report, monitor, plan);
    const modeRaw = directMarketingNormalizeMode((monitor && monitor.mode) || (plan && plan.mode));
    wrap.style.display = '';
    const flags = plan && plan.flags && typeof plan.flags === 'object' ? plan.flags : {};
    const physicalAction = directMarketingRuntimePhysicalAction(data);
    const commandsAllowed = Boolean(physicalAction)
        || (monitor && monitor.commands_allowed === true)
        || flags.commands_allowed === true;
    const active = Boolean(physicalAction) || (monitor && monitor.active === true);
    const shadow = (monitor && monitor.shadow === true) || (plan && plan.shadow === true) || !commandsAllowed;
    const modeLabel = directMarketingModeLabel(modeRaw || (report && report.latest_summary && report.latest_summary.mode));
    const controllableActions = new Set([
        'eco_plus_negative_headroom_hold',
        'eco_plus_store_pv_candidate',
        'eco_plus_export_candidate',
        'arbitrage_export_candidate',
        'arbitrage_grid_charge_candidate'
    ]);
    const isNotPastWindow = windowEntry => {
        const endRaw = parseFloat(windowEntry && windowEntry.end_ts);
        if (!Number.isFinite(endRaw) || endRaw <= 0) return true;
        const endMs = endRaw > 10000000000 ? endRaw : endRaw * 1000;
        return endMs >= (Date.now() - 60000);
    };
    const firstPreferredWindow = (...groups) => {
        const flattened = groups.flatMap(group => Array.isArray(group) ? group : []);
        const future = flattened.filter(isNotPastWindow);
        return future.find(windowEntry => controllableActions.has(String(windowEntry.action || '').toLowerCase()))
            || future[0]
            || null;
    };
    const currentWindow = (monitor && monitor.current_window && typeof monitor.current_window === 'object')
        ? monitor.current_window
        : windows.find(windowEntry => windowEntry.current === true);
    const nextWindow = currentWindow || firstPreferredWindow(
        monitor && monitor.upcoming_windows,
        plan && plan.windows,
        windows
    );
    const action = String(
        (physicalAction && physicalAction.action)
        || (monitor && monitor.current_action)
        || (nextWindow && nextWindow.action)
        || ''
    );
    const salesWindow = directMarketingSalesWindowContract(monitor, plan);
    const reasonGroups = directMarketingReasonGroups(monitor);
    const blockers = (reasonGroups.blockers || []).filter(Boolean);
    const blockerText = blockers.filter((label, idx, arr) => arr.indexOf(label) === idx).slice(0, 2).join(', ');
    const economics = (monitor && monitor.economics && typeof monitor.economics === 'object') ? monitor.economics
        : ((plan && plan.economics && typeof plan.economics === 'object') ? plan.economics : {});
    const spread = directMarketingProfitText(directMarketingSpreadForAction(action, economics) ?? economics.pv_shift_spread_ct_per_kwh);
    const marginGateText = salesWindow.candidate
        ? directMarketingMarginGateText(monitor, plan, action)
        : '';
    const power = !physicalAction && nextWindow && (!salesWindow.candidate || salesWindow.active)
        ? directMarketingEnergyText(nextWindow)
        : '';
    const pvSource = livePvSourceInfo(data);
    const externalPvText = pvSource.external > 20
        ? getFlowLabel('external_pv') + ' ' + mobileStoragePower(pvSource.external) + (pvSource.locked ? ' für Akku gesperrt' : '')
        : '';
    const windowText = !physicalAction && nextWindow && (!salesWindow.candidate || salesWindow.active)
        ? directMarketingWindowText(nextWindow)
        : '';
    const actionText = physicalAction
        ? directMarketingActionLabel(physicalAction.action)
        : salesWindow.candidate && !salesWindow.active
        ? 'keine Verkaufsfreigabe'
        : (salesWindow.active ? 'Verkaufsfenster' : (action ? directMarketingActionLabel(action) : ''));
    const displayActive = physicalAction ? true : (salesWindow.candidate ? salesWindow.active : active);
    const statusText = physicalAction
        ? 'aktiv'
        : salesWindow.candidate
        ? (salesWindow.active ? 'aktiv' : 'wirtschaftlich gesperrt')
        : (active ? 'aktiv' : (shadow ? 'Beobachtung' : 'bereit'));
    const detailParts = [
        actionText,
        windowText,
        power,
        externalPvText,
        marginGateText || (spread ? ('Verschiebespread ' + spread) : ''),
        marketValueSolarText,
        blockerText ? ('Begrenzt: ' + blockerText) : ''
    ].filter(Boolean);
    const titleLines = [
        'Direktvermarktung ' + modeLabel + ' ' + statusText,
        'Regler: ' + ((monitor && monitor.plan_owner) || (plan && plan.plan_owner) || 'storage_manager'),
        commandsAllowed ? 'Befehle erlaubt' : 'Keine Befehle',
        pvSource.locked ? 'Nur E3DC-DC-PV laden: Zusatz-WR ist für Akkuladung gesperrt, nicht physisch abgeschaltet.' : '',
        ...detailParts,
        marketValueSolarTitle
    ].filter(Boolean);

    if (badge) {
        const lockIcon = pvSource.locked
            ? '<i class="fas fa-lock me-1" title="Zusatz-WR für Akkuladung gesperrt"></i>'
            : '';
        badge.innerHTML = lockIcon + directMarketingHtmlEscape(modeLabel + ' ' + statusText);
        badge.className = 'badge rounded-pill ' + (
            displayActive
                ? 'bg-success bg-opacity-25 text-success border border-success border-opacity-25'
                : (shadow
                    ? 'bg-warning bg-opacity-25 text-warning border border-warning border-opacity-25'
                    : 'bg-info bg-opacity-25 text-info border border-info border-opacity-25')
        );
        badge.title = titleLines.join('\n');
    }
    if (detail) {
        detail.textContent = detailParts.join(' | ') || (commandsAllowed ? 'wartet auf Marktfenster' : 'keine aktiven Befehle');
        detail.title = titleLines.join('\n');
    }
}

function formatDirectMarketingDailyReportSummary(report, compact = false) {
    if (!report || typeof report !== 'object' || !report.cycles) return '';
    const windows = Array.isArray(report.windows) ? report.windows.length : 0;
    const exportKwh = parseFloat(report.theoretical_export_kwh || 0);
    const pvStoreKwh = parseFloat(report.theoretical_pv_store_kwh || 0);
    const gridKwh = parseFloat(report.theoretical_grid_charge_kwh || 0);
    const realExportKwh = parseFloat(report.real_export_kwh || 0);
    const realPvStoreKwh = parseFloat(report.real_pv_store_kwh || 0);
    const economics = report.latest_economics && typeof report.latest_economics === 'object' ? report.latest_economics : {};
    const pvSpread = directMarketingProfitText(economics.pv_shift_spread_ct_per_kwh);
    const gridSpread = directMarketingProfitText(economics.grid_spread_ct_per_kwh);
    const blockerText = directMarketingTopCountsText(report.blocker_counts, compact ? 1 : 2, directMarketingBlockerLabel);
    const energyParts = [];
    if (realPvStoreKwh > 0) energyParts.push('Ist PV speichern ' + directMarketingKwhText(realPvStoreKwh));
    if (realExportKwh > 0) energyParts.push('Ist Export ' + directMarketingKwhText(realExportKwh));
    if (pvStoreKwh > 0) energyParts.push('Plan PV speichern ' + directMarketingKwhText(pvStoreKwh));
    if (exportKwh > 0) energyParts.push('Plan Export ' + directMarketingKwhText(exportKwh));
    if (gridKwh > 0) energyParts.push('Plan Netzladen ' + directMarketingKwhText(gridKwh));
    if (!energyParts.length && windows > 0) energyParts.push(windows + ' Fenster');
    const spreadParts = [];
    if (pvSpread) spreadParts.push('PV ' + pvSpread);
    if (gridSpread) spreadParts.push('Netz ' + gridSpread);
    const prefix = compact ? 'DV-Report' : 'DV-Tagesreport';
    const main = energyParts.length ? energyParts.join(', ') : 'noch keine Fenster';
    const tail = [spreadParts.join(' | '), blockerText ? 'Begrenzt: ' + blockerText : ''].filter(Boolean).join(' | ');
    return tail ? `${prefix}: ${main} | ${tail}` : `${prefix}: ${main}`;
}

function formatDirectMarketingDailyReportTitle(report) {
    if (!report || typeof report !== 'object' || !report.cycles) return '';
    const lines = [formatDirectMarketingDailyReportSummary(report, false)];
    lines.push('Zyklen: ' + report.cycles + ' | Beobachtung: ' + (report.shadow_cycles || 0) + ' | aktiv: ' + (report.active_cycles || 0));
    if (report.commands_allowed_cycles) lines.push('Steuerung erlaubt in Zyklen: ' + report.commands_allowed_cycles);
    const modes = directMarketingTopCountsText(report.mode_counts, 4, directMarketingModeLabel);
    if (modes) lines.push('Modi: ' + modes);
    const actions = directMarketingTopCountsText(report.window_action_counts, 5, directMarketingActionLabel);
    if (actions) lines.push('Fenster: ' + actions);
    const blockers = directMarketingTopCountsText(report.blocker_counts, 5, directMarketingBlockerLabel);
    if (blockers) lines.push('Begrenzt: ' + blockers);
    if (report.best_pv_shift_spread_ct_per_kwh != null) lines.push('Bester PV-Verschiebespread: ' + directMarketingProfitText(report.best_pv_shift_spread_ct_per_kwh));
    if (report.best_grid_spread_ct_per_kwh != null) lines.push('Bester Netz-Verschiebespread: ' + directMarketingProfitText(report.best_grid_spread_ct_per_kwh));
    if (parseFloat(report.theoretical_window_profit_eur || 0) > 0) {
        lines.push('Theoretischer Fensterwert: ' + parseFloat(report.theoretical_window_profit_eur).toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' EUR');
    }
    if (parseFloat(report.real_export_revenue_eur || 0) > 0) {
        lines.push('Realisierter Exporterlös: ' + parseFloat(report.real_export_revenue_eur).toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' EUR');
    }
    if (parseFloat(report.real_expected_profit_eur || 0) !== 0) {
        lines.push('Realisierte Policy-Marge: ' + parseFloat(report.real_expected_profit_eur).toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' EUR');
    }
    return lines.filter(Boolean).join('\n');
}

function formatDirectMarketingMonitorSummary(monitor, plan = null, compact = false) {
    if (!monitor || typeof monitor !== 'object') return '';
    const modeRaw = String(monitor.mode || (plan && plan.mode) || 'off').toLowerCase();
    const mode = directMarketingModeLabel(modeRaw);
    const state = String(monitor.state || '').toLowerCase();
    if (modeRaw === 'off' || monitor.enabled === false || state === 'off') {
        return compact ? 'DV aus' : 'Direktvermarktung aus';
    }
    const shadow = monitor.shadow === true || monitor.commands_allowed === false;
    const prefix = compact ? 'DV ' + mode : 'Direktvermarktung ' + mode;
    const status = monitor.active === true ? ' aktiv' : (shadow ? ' Beobachtung' : '');
    const windowEntry = monitor.current_window || (Array.isArray(monitor.upcoming_windows) ? monitor.upcoming_windows[0] : null);
    const actionText = windowEntry ? directMarketingWindowText(windowEntry) : '';
    const blockers = directMarketingBlockerSummary(monitor.blocked_reasons, compact ? 1 : 2);
    const profit = directMarketingProfitText(monitor.expected_profit_ct_per_kwh);
    const salesWindow = directMarketingSalesWindowContract(monitor, plan);
    if (salesWindow.candidate) {
        const margin = directMarketingMarginGateText(monitor, plan, salesWindow.action);
        if (salesWindow.active) {
            return `${prefix}: Verkaufsfenster aktiv${margin ? ' | ' + margin : ''}`;
        }
        return `${prefix}: keine Verkaufsfreigabe${margin ? ' | ' + margin : ''}`;
    }
    if (monitor.active === true && actionText) {
        return `${prefix}${status}: ${actionText}${profit ? ' ' + profit : ''}`;
    }
    if (blockers) {
        return `${prefix}${status}: ${blockers}${profit ? ' (' + profit + ')' : ''}`;
    }
    return actionText ? `${prefix}${status}: ${actionText}` : `${prefix}${status}: wartet`;
}

function formatDirectMarketingSummary(plan, compact = false) {
    if (!plan || typeof plan !== 'object') return '';
    const monitor = getDirectMarketingMonitor(null);
    if (monitor && typeof monitor === 'object' && Object.keys(monitor).length) {
        const monitorSummary = formatDirectMarketingMonitorSummary(monitor, plan, compact);
        if (monitorSummary) return monitorSummary;
    }
    const mode = directMarketingModeLabel(plan.mode);
    if (String(plan.mode || '').toLowerCase() === 'off' || plan.reason === 'disabled') {
        return compact ? 'DV aus' : 'Direktvermarktung aus';
    }
    const shadow = plan.shadow === true || (plan.flags && plan.flags.commands_allowed === false);
    const windows = Array.isArray(plan.windows) ? plan.windows : [];
    const policy = plan.policy_decision && typeof plan.policy_decision === 'object' ? plan.policy_decision : {};
    const budget = policy.storage_budget && typeof policy.storage_budget === 'object' ? policy.storage_budget : {};
    const executableSale = policy.commands_allowed === true
        && policy.blocked !== true
        && String(policy.dv_target_state || '').toUpperCase() === 'FORCE_EXPORT'
        && (parseFloat(budget.export_budget_w) || 0) > 0;
    const nextWindow = executableSale && windows.length ? directMarketingWindowText(windows[0]) : '';
    const prefix = compact ? 'DV ' + mode : 'Direktvermarktung ' + mode;
    const suffix = shadow ? ' Beobachtung' : '';
    return nextWindow ? `${prefix}${suffix}: ${nextWindow}` : `${prefix}${suffix}: keine Fenster`;
}

function formatDirectMarketingMonitorTitle(monitor, plan = null) {
    if (!monitor || typeof monitor !== 'object') return '';
    const lines = [formatDirectMarketingMonitorSummary(monitor, plan, false)];
    lines.push('Regler: Speicherregelung');
    lines.push('Plan: ' + directMarketingModeLabel((plan && plan.mode) || monitor.mode));
    lines.push('Steuerung erlaubt: ' + (monitor.commands_allowed === true ? 'ja' : 'nein'));
    if (monitor.current_action) lines.push('Aktuelles Fenster: ' + directMarketingActionLabel(monitor.current_action));
    const reserve = monitor.reserve && typeof monitor.reserve === 'object' ? monitor.reserve : {};
    const economics = monitor.economics && typeof monitor.economics === 'object' ? monitor.economics : {};
    if (reserve.effective_min_soc_pct != null) lines.push('Reserve: ' + parseFloat(reserve.effective_min_soc_pct).toFixed(1).replace('.', ',') + ' %');
    if (reserve.available_export_wh != null) lines.push('Spielraum: ' + mobileStorageKwhFromWh(reserve.available_export_wh));
    if (economics.pv_shift_spread_ct_per_kwh != null) lines.push('PV-Verschiebespread: ' + directMarketingProfitText(economics.pv_shift_spread_ct_per_kwh));
    if (economics.grid_spread_ct_per_kwh != null) lines.push('Netz-Verschiebespread: ' + directMarketingProfitText(economics.grid_spread_ct_per_kwh));
    if (Array.isArray(monitor.blocked_reasons) && monitor.blocked_reasons.length) {
        lines.push('Blockiert: ' + monitor.blocked_reasons.map(directMarketingBlockerLabel).join(', '));
    }
    return lines.filter(Boolean).join('\n');
}

function formatDirectMarketingTitle(plan) {
    if (!plan || typeof plan !== 'object') return '';
    const monitor = getDirectMarketingMonitor(null);
    if (monitor && typeof monitor === 'object' && Object.keys(monitor).length) {
        const monitorTitle = formatDirectMarketingMonitorTitle(monitor, plan);
        if (monitorTitle) return monitorTitle;
    }
    const lines = [formatDirectMarketingSummary(plan, false)];
    const flags = plan.flags && typeof plan.flags === 'object' ? plan.flags : {};
    const reserve = plan.reserve && typeof plan.reserve === 'object' ? plan.reserve : {};
    const economics = plan.economics && typeof plan.economics === 'object' ? plan.economics : {};
    lines.push('Regler: Speicherregelung');
    lines.push('Steuerung erlaubt: ' + (flags.commands_allowed === true ? 'ja' : 'nein'));
    if (reserve.effective_min_soc_pct != null) lines.push('Reserve: ' + parseFloat(reserve.effective_min_soc_pct).toFixed(1).replace('.', ',') + ' %');
    if (reserve.available_export_wh != null) lines.push('Spielraum: ' + mobileStorageKwhFromWh(reserve.available_export_wh));
    if (economics.best_spread_ct_per_kwh != null) lines.push('Verschiebespanne nach Kosten: ' + parseFloat(economics.best_spread_ct_per_kwh).toFixed(2).replace('.', ',') + ' ct/kWh');
    if (Array.isArray(plan.blocked_reasons) && plan.blocked_reasons.length) {
        lines.push('Blockiert: ' + plan.blocked_reasons.map(directMarketingBlockerLabel).join(', '));
    }
    return lines.filter(Boolean).join('\n');
}

function setMobileStorageText(id, text, visible = true) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = text;
    el.style.display = visible ? '' : 'none';
}

function storageStateDisplayLabel(state, providedLabel = '') {
    const normalized = String(state || '').toLowerCase();
    const labels = {
        direct_marketing_eco_plus_pv_store: 'PV speichern',
        direct_marketing_phase5_pv_store_wait: 'Speicherplatz halten',
        direct_marketing_charge_block_wait: 'Speicherplatz halten',
        direct_marketing_charge_block_wait_safe_fallback: 'Speicherplatz halten (Schutzbetrieb)',
        direct_marketing_phase5_restrictive_fallback: 'Speicherplatz halten (Schutzbetrieb)',
        direct_marketing_eco_plus_headroom_hold: 'Speicherplatz halten',
        direct_marketing_eco_plus_headroom_export: 'Speicherplatz schaffen',
        direct_marketing_eco_plus_export: 'Hochpreisverkauf',
        direct_marketing_arbitrage_grid_charge: 'Preisgesteuertes Netzladen',
        direct_marketing_arbitrage_export: 'Hochpreisverkauf'
    };
    return labels[normalized] || providedLabel || String(state || 'Speicherregelung').replace(/_/g, ' ');
}

function storageMarketPlanIncompleteReasons(quality) {
    const labels = {"current_price_invalid": [0, "Aktueller Preis ungültig"], "price_horizon_incomplete": [0, "Preishorizont unvollständig"], "billing_price_unavailable": [0, "Abrechnungspreis fehlt"], "no_timeline": [0, "Preiszeitreihe fehlt"], "no_current_slot": [0, "Aktuelles Preisintervall fehlt"], "pv_missing": [1, "PV-Prognose fehlt"], "home_missing": [1, "Hausverbrauchsprognose fehlt"], "forecast_freshness_missing": [1, "Prognosealter unbekannt"], "forecast_stale": [1, "PV-Prognose veraltet"], "home_forecast_missing": [1, "Hausverbrauchsprognose fehlt"], "home_forecast_invalid": [1, "Hausverbrauchsprognose ungültig"], "home_forecast_stale": [1, "Hausverbrauchsprognose veraltet"], "home_forecast_unresolved": [1, "Hausverbrauchsprognose ungeklärt"], "energy_horizon_gap": [1, "Prognosehorizont lückenhaft"], "energy_horizon_empty": [1, "Prognosehorizont leer"], "energy_horizon_tail_missing": [1, "Prognosehorizont am Ende unvollständig"], "forecast_energy_horizon_incomplete": [2, "Energieprognose unvollständig"], "energy_inputs_incomplete": [2, "Energiedaten unvollständig"]};
    const codes = [...(quality.blocked_reasons || []), ...(quality.forecast?.energy_horizon_reasons || [])];
    const reasons = codes.map(code => labels[code] || [2, 'Weitere Eingaben fehlen'])
        .sort((a, b) => a[0] - b[0]).map(item => item[1]);
    return [...new Set(reasons)].slice(0, 2).join('; ');
}

function storageMarketPlanQualityText(data) {
    const quality = data.storage_market_plan_quality;
    if (!quality || typeof quality !== 'object') return '';
    if (quality.status === 'awaiting_next_plan') return 'Preisplanung: Folgeplan wird gelesen.';
    if (quality.status === 'unreadable_plan') return 'Preisplanung: Plan nicht lesbar.';
    if (quality.status === 'invalid_contract') return 'Preisplanung: Plan ungültig.';
    if (quality.status === 'other_owner') return 'Preisplanung: Keine Steuerungsfreigabe.';
    if (quality.complete === true) return 'Preisplanung: Plan vollständig geprüft.';
    if (quality.quality_bound === false) return 'Preisplanung: Qualität noch nicht bestätigt.';
    const reasons = storageMarketPlanIncompleteReasons(quality);
    return reasons ? `Preisplanung: Eingaben unvollständig (${reasons}).` : 'Preisplanung: Eingaben unvollständig.';
}

function storageBackupReasonText(code) {
    const reasons = {"backup_live_unknown_or_stale":"Speichermessung unbekannt oder zu alt","backup_disabled": "Beobachtung ausgeschaltet", "backup_plan_missing": "Speicherplan fehlt", "backup_binding_config_or_age_invalid": "Planbindung, Konfiguration oder Planalter ungültig", "backup_switch_invalid": "Schalterwert ungültig", "backup_energy_missing_or_invalid": "Speicherinhalt fehlt oder ist ungültig", "backup_reference_times_missing_or_invalid": "Bestätigte Bezugszeiten fehlen oder sind ungültig", "backup_grid_price_missing_or_invalid": "Explizite Reservepreisgrenze fehlt oder ist ungültig", "backup_timezone_invalid": "Ortszeit ungültig", "backup_reference_duration_invalid": "Bezugsdauer nach Sommerzeitauflösung ungültig", "backup_capacity_energy_or_limits_unknown": "Kapazität, Speicherinhalt, Reserve oder Ladegrenze unbekannt", "backup_calculation_invalid": "Zusatzrechnung mit diesen Daten nicht möglich", "pv_forecast_age_unknown_or_stale": "PV-Prognosealter unbekannt oder zu alt", "load_forecast_age_unknown_or_stale": "Lastprognosealter unbekannt oder zu alt", "forecast_missing_or_invalid": "Prognose fehlt oder ist ungültig", "forecast_horizon_gap": "Prognosehorizont lückenhaft", "pv_forecast_value_or_provenance_invalid": "PV-Wert oder Quellenfrische ungültig", "load_forecast_value_invalid": "Lastprognosewert ungültig", "forecast_source_revision_invalid": "Quellenrevision ungültig", "pv_forecast_issue_mismatch": "PV-Prognose und Metadaten passen nicht zusammen", "pv_topology_coupling_missing": "Kopplung oder Angaben der PV-Flächen unvollständig oder ungültig; Vorhaltung rechnet ohne Prognose", "chargeable_forecast_unbound": "Ladbarer PV-Anteil nicht gebunden", "chargeable_forecast_unknown": "Ladbarer PV-Anteil unbekannt", "chargeable_dc_forecast_unknown": "Ladbarer DC-Anteil unbekannt", "pv_takeover_unknown": "PV-Übernahme unbekannt", "recommendation_only": "Berechnete Empfehlung ohne Gerätewirkung", "target_exceeds_capacity": "Bedarf übersteigt Kapazität", "backup_observation_stale_or_unknown": "Beobachtung fehlt oder ist zu alt"};
    return String(code || '').split(';').map(value => reasons[value] || 'Beobachtungsdaten unbekannt').join('; ');
}

function storageBackupControlText(c) {
    const n = (v, scale = 1, unit = '') => typeof v === 'number' && Number.isFinite(v)
        ? (v / scale).toLocaleString('de-DE', {maximumFractionDigits: 2}) + unit : 'unbekannt';
    const reasons = {
        backup_manual_suspended: 'manueller Befehl aktiv – Notstrom-Vorhaltung ausgesetzt',
        backup_island: 'Inselbetrieb – E3DC regelt selbst',
        backup_external_owner: 'externe Steuerung hat Vorrang',
        backup_control_stale: 'Reglerstatus fehlt oder ist zu alt',
        backup_forecast_missing_full_hold: 'Prognose fehlt – volle Notstrom-Vorhaltung wird gehalten',
        backup_hard_grid_relief: 'harte Hausanschlussgrenze – Lockerung bis zur Gerätereserve angefordert',
        backup_dc_only_grid_forbidden: 'Quellenbindung verbietet Reserve-Netzladen',
        backup_forecast_change_pending: 'Reserve-Netzladen wartet auf bestätigte Prognoseänderung',
        backup_refill_waiting: 'Reserve-Netzladen beginnt ab 3 % Fehlbetrag',
        price_gap: 'Preisquelle lückenhaft', no_price_below_limit: 'kein Preis streng unter der Grenze',
        tariff_stages_missing_or_invalid: 'Tarif fehlt oder ist ungültig', grid_charge_disabled: 'Reserve-Netzladen aus'
    };
    if (c.reason === 'backup_live_unknown_or_stale') {
        return 'Notstrom-Vorhaltung pausiert: Speichermessung unbekannt – ' + (c.release_confirmed === true
            ? 'E3DC regelt selbst' : c.remaining_protection === true ? 'bestehender Schutz bleibt wirksam' : 'Rückgabe angefordert, unbestätigt');
    }
    if (c.active !== true) return 'Notstrom-Vorhaltung · ' + (reasons[c.reason] || 'pausiert');
    const job = c.grid_job;
    const action = c.grid_charging === true && job
        ? 'lädt aus dem Netz bis ' + n(job.target_energy_wh, 1000, ' kWh')
            + ' (' + n(job.price_ct, 1, ' ct') + ' < ' + n(c.price_limit_ct, 1, ' ct') + ')'
        : (typeof c.deficit_wh === 'number' && c.deficit_wh > 0 ? 'Aufbau/Defizit ' + n(c.deficit_wh, 1000, ' kWh') : 'Halten angefordert');
    return 'Notstrom-Vorhaltung · ' + action + ' · Sollboden ' + n(c.floor_wh, 1000, ' kWh')
        + ' · Grenze angefordert ' + n(c.requested_discharge_w, 1, ' W')
        + ' · Readback ' + n(c.confirmed_discharge_w, 1, ' W')
        + ' · gemessene Akkuleistung ' + n(c.measured_battery_w, 1, ' W')
        + (reasons[c.reason] ? ' · ' + reasons[c.reason] : '') + ' · ' + (reasons[c.grid_reason] || 'Reservebedarf geprüft')
        + ' · keine Garantie physischer Nichtunterschreitung';
}

function storageBackupObservationText(data) {
    const control = data?.storage_backup_hold_control;
    if (control?.mode === 2) return storageBackupControlText(control);
    const b = data?.storage_backup_hold_observation;
    if (!b || b.enabled !== true) return '';
    const n = (value, scale = 1, unit = '') => typeof value === 'number' && Number.isFinite(value)
        ? (value / scale).toLocaleString('de-DE', {maximumFractionDigits: 2}) + unit : 'unbekannt';
    const gridReasons = {price_gap: 'Preisquelle lückenhaft', no_price_below_limit: 'Kein Preisfenster unter der Grenze',
        tariff_stages_missing_or_invalid: 'Tarifstufen fehlen oder sind ungültig', recommendation_only: 'nur gerechnet'};
    const when = value => typeof value === 'number' && Number.isFinite(value)
        ? new Date(value).toLocaleString('de-DE', {timeZone: b.timezone || 'Europe/Berlin'}) : 'unbekannt';
    const utc = value => typeof value === 'number' && Number.isFinite(value)
        ? new Date(value).toISOString() : 'unbekannt';
    if (b.valid !== true) return 'Notstrom-Vorhaltung · nur Beobachtung · unbekannt: ' + storageBackupReasonText(b.reason);
    return 'Notstrom-Vorhaltung · nur Beobachtung · berechnet um ' + when(b.calculated_at_ts_ms)
        + ' mit ' + n(b.calculated_energy_wh, 1000, ' kWh') + ', aktuell ' + n(b.current_energy_wh, 1000, ' kWh')
        + ' · jetzt ' + n(b.floor_wh, 1000, ' kWh')
        + ' (' + n(b.floor_soc_pct, 1, ' %') + ') · Abendziel ' + n(b.evening_target_wh, 1000, ' kWh')
        + ' (' + n(b.evening_target_soc_pct, 1, ' %') + ') · Defizit ' + n(b.evening_deficit_wh, 1000, ' kWh') + ' · prognostizierte PV-Übernahme, vier 15-Minuten-Slots, heuristisch: ' + when(b.pv_takeover_ts_ms)
        + ' · Quellenalter ' + n(b.source_current_age_s ?? b.source_age_s, 60, ' min') + ' · Stand ' + when(b.generated_at_ts_ms)
        + ' · Netzladeannahme ' + (b.grid_charge?.enabled === true ? n(b.grid_charge.required_kwh, 1, ' kWh')
            + ' (' + (gridReasons[b.grid_charge.reason] || 'Annahme unbekannt') + ')' : 'aus')
        + ' · konstante rechnerische Ersatzlast aus Speicherinhalt ' + n(b.emergency_load_w, 1000, ' kW')
        + ' · Bezugsdauer ' + n(b.reference_duration_h, 1, ' h')
        + ' · Bezug (UTC) ' + utc(b.cycle_start_ts_ms) + ' · Versorgung bis (UTC) ' + utc(b.reference_until_ts_ms)
        + ' · PV-Kandidat (UTC) ' + utc(b.pv_takeover_ts_ms)
        + ' · weitere Deckung nach Übernahme ' + (b.post_takeover_coverage?.status === 'checked'
            ? 'geprüft bis (UTC) ' + utc(b.post_takeover_coverage.horizon_ts_ms) + ', Defizit '
                + n(b.post_takeover_coverage.deficit_wh, 1000, ' kWh') : 'ungeprüft')
        + ' · Punktprognose × 0,8; kein Quantil, CDF/Überschreitung nicht anwendbar; nicht kalibriert'
        + ' · Quelle ' + (b.forecast_diagnostic?.source === 'pv_forecast.json' ? 'pv_forecast.json' : 'unbekannt')
        + ' · ursprüngliche Ausgabe (UTC) ' + utc(b.forecast_diagnostic?.original_issue_ts_ms)
        + ' · Prognosehorizont (UTC) ' + utc(b.forecast_diagnostic?.target_horizon_ts_ms)
        + ' · Qualität ' + (b.forecast_diagnostic?.quality_status === 'valid' ? 'gültig' : 'unbekannt')
        + ' · Energiebezug: Speicherinhalt, nutzbare Kapazität; physikalischer Puffer: nicht bewertet'
        + ' · Netzbetriebsprognose; keine Bestätigung von Inselbetrieb, AC-Reichweite oder physischer Reservehaltung'
        + ' · frühere Übernahme verkürzt die Restaufgabe ohne höhere Ersatzlast'
        + ' · ' + storageBackupReasonText(b.reason);
}

function updateMobileStorageStrip(data) {
    const strip = document.getElementById('m-storage-strip');
    if (!strip || !data) return;
    cacheStorageCurveData(data);

    const hasStorage = !!(data.storage_state || data.storage_state_label || data.storage_curve_soc_target != null || data.storage_plan_meta);
    if (!hasStorage) {
        strip.style.display = 'none';
        return;
    }

    const stateRaw = String(data.storage_state || '').toLowerCase();
    const eveningRelease = stateRaw === 'parallel_evening_release';
    const autoLimit = data.storage_auto_limit && typeof data.storage_auto_limit === 'object' ? data.storage_auto_limit : null;
    const limitsActive = data.ems_power_limits_active === true || (autoLimit && autoLimit.enabled === true);
    const targetSoc = data.storage_curve_soc_target != null
        ? data.storage_curve_soc_target
        : (data.storage_plan_meta && (data.storage_plan_meta.planning_target_soc || data.storage_plan_meta.target_soc));
    const curveNow = data.storage_curve_soc_now;
    const ifcW = data.storage_ifc_w != null ? parseFloat(data.storage_ifc_w) : null;
    const chargeReqW = data.storage_charge_request_w != null
        ? parseFloat(data.storage_charge_request_w)
        : (data.bat_charge_req_w != null ? parseFloat(data.bat_charge_req_w) : null);
    const wbCurveReserveW = data.wallbox_curve_reserve_w != null ? parseFloat(data.wallbox_curve_reserve_w) : null;
    const wbCurveReserveTargetW = data.wallbox_curve_reserve_target_w != null ? parseFloat(data.wallbox_curve_reserve_target_w) : null;
    const abregelW = data.storage_abregel_req_w != null ? parseFloat(data.storage_abregel_req_w) : null;
    const adaptiveFloorSoc = data.storage_adaptive_soc_floor != null ? parseFloat(data.storage_adaptive_soc_floor) : null;
    const adaptiveCeilingSoc = data.storage_adaptive_soc_ceiling != null ? parseFloat(data.storage_adaptive_soc_ceiling) : null;
    const adaptiveActive = data.storage_adaptive_curve_active === true
        || data.storage_adaptive_curve_active === 1
        || data.storage_adaptive_curve_active === '1'
        || (Number.isFinite(adaptiveFloorSoc) && Number.isFinite(adaptiveCeilingSoc));
    const adaptiveHeadroomRequiredWh = data.storage_adaptive_headroom_required_wh != null ? parseFloat(data.storage_adaptive_headroom_required_wh) : null;
    const curtailmentPressureWh = data.storage_curtailment_pressure_wh != null ? parseFloat(data.storage_curtailment_pressure_wh) : null;
    const adaptiveHeadroomOpenWh = Number.isFinite(adaptiveHeadroomRequiredWh) ? Math.max(0, adaptiveHeadroomRequiredWh) : null;
    const curtailmentUnavoidableWh = data.storage_curtailment_unavoidable_wh != null ? parseFloat(data.storage_curtailment_unavoidable_wh) : null;
    const eveningShortfallWh = data.storage_evening_shortfall_wh != null ? parseFloat(data.storage_evening_shortfall_wh) : null;
    const abregelActive = data.storage_abregel_active === true
        || data.storage_abregel_active === 1
        || data.storage_abregel_active === '1'
        || stateRaw === 'parallel_curve_charge_cap';
    const emsCharge = data.ems_max_charge_power_w != null
        ? data.ems_max_charge_power_w
        : (autoLimit && autoLimit.max_charge_w != null ? autoLimit.max_charge_w : data.storage_max_charge_w);
    const emsDischarge = data.ems_max_discharge_power_w != null
        ? data.ems_max_discharge_power_w
        : (autoLimit && autoLimit.max_discharge_w != null ? autoLimit.max_discharge_w : data.storage_max_discharge_w);
    const anchors = Array.isArray(data.storage_curve_anchors) ? data.storage_curve_anchors : [];
    const meta = data.storage_plan_meta || {};
    const curveMeta = meta.target_curve_meta || {};
    const controlSoc = data.storage_curve_control_soc != null && !isNaN(parseFloat(data.storage_curve_control_soc))
        ? parseFloat(data.storage_curve_control_soc)
        : (data.soc != null && !isNaN(parseFloat(data.soc)) ? parseFloat(data.soc) : null);
    const activeTarget = _storageActiveCurveTarget(meta, controlSoc);
    const firstAnchor = anchors.length ? anchors[0] : null;
    const lastAnchor = anchors.length ? anchors[anchors.length - 1] : null;
    const releaseText = curveMeta.curve_end_t
        ? curveMeta.curve_end_t + ' ' + mobileStoragePct(curveMeta.curve_end_soc || targetSoc, 0)
        : mobileStorageAnchorText(lastAnchor);
    const storageDisplay = storageOperationalDisplay(data);
    const directMarketingHold = storageDisplay.holdActive ? storageDisplay : null;

    strip.style.display = 'block';
    strip.classList.toggle('storage-active', storageDisplay.active || !!limitsActive || stateRaw.includes('charge') || stateRaw.includes('schutz'));
    strip.classList.toggle('storage-free', storageDisplay.state === 'auto' || eveningRelease || (!limitsActive && stateRaw.includes('auto')));

    setMobileStorageText('m-storage-mode-pill', directMarketingHold
        ? storageDisplay.badge
        : (limitsActive ? 'EMS aktiv' : 'EMS frei'));
    setMobileStorageText('m-storage-title', storageDisplay.label);
    setMobileStorageText('m-storage-soll', 'Jetzt');
    setMobileStorageText('m-storage-curve', [storageCorridorNow(data).label,
        directMarketingHold ? storageDisplay.detail : (eveningRelease ? 'Freilauf erreicht' : '')]
        .filter(Boolean).join(' · '));
    const chargeAcceptanceDiagnostic = data.storage_charge_acceptance_diagnostic
        && typeof data.storage_charge_acceptance_diagnostic === 'object'
        ? data.storage_charge_acceptance_diagnostic
        : null;
    const chargeAcceptanceActive = chargeAcceptanceDiagnostic
        && chargeAcceptanceDiagnostic.active === true
        && chargeAcceptanceDiagnostic.control_effect === false
        && chargeAcceptanceDiagnostic.display_text === 'Ladeannahme begrenzt – Ursache unklar';

    const requestParts = [];
    const gridChargeForecastText = data.storage_grid_charge_forecast_text;
    if (typeof gridChargeForecastText === 'string' && gridChargeForecastText.length <= 600
        && !/[<>\x00-\x1f\x7f]/.test(gridChargeForecastText)) requestParts.push(gridChargeForecastText);

    if (chargeAcceptanceActive) requestParts.push(chargeAcceptanceDiagnostic.display_text);
    if (abregelActive && abregelW !== null && Math.abs(abregelW) > 0) requestParts.push('Abregel ' + mobileStoragePower(abregelW));
    if (!(abregelActive && abregelW !== null && Math.abs(abregelW) > 0) && curtailmentPressureWh !== null && curtailmentPressureWh > 0) {
        requestParts.push('Abregeldruck ' + mobileStorageKwhFromWh(curtailmentPressureWh));
    }
    if (adaptiveHeadroomOpenWh !== null && adaptiveHeadroomOpenWh > 0) {
        requestParts.push('Headroom freihalten ' + mobileStorageKwhFromWh(adaptiveHeadroomOpenWh));
    }
    if (eveningShortfallWh !== null && eveningShortfallWh > 0) {
        requestParts.push('Abendziel +' + mobileStorageKwhFromWh(eveningShortfallWh));
    }
    if (wbCurveReserveW !== null && wbCurveReserveW > 0) {
        requestParts.push('iFc-Führung ' + mobileStoragePower(wbCurveReserveW));
    } else if (chargeReqW !== null && chargeReqW > 0) {
        requestParts.push('Rahmen ' + mobileStoragePower(chargeReqW));
    } else if (ifcW !== null && ifcW > 0) {
        requestParts.push('Bedarf wartet ' + mobileStoragePower(ifcW));
    }
    setMobileStorageText(
        'm-storage-ifc',
        directMarketingHold ? '' : requestParts.join(' | '),
        !directMarketingHold && requestParts.length > 0
    );
    const requestEl = document.getElementById('m-storage-ifc');
    if (requestEl) {
        const titleParts = [];
        if (wbCurveReserveW !== null && wbCurveReserveW > 0) {
            titleParts.push('Aktive iFc-Führung bleibt beim Speicher: ' + mobileStoragePower(wbCurveReserveW));
            if (wbCurveReserveTargetW !== null && wbCurveReserveTargetW > 0) {
                titleParts.push('iFc-Ziel: ' + mobileStoragePower(wbCurveReserveTargetW));
            }
        } else if (chargeReqW !== null) titleParts.push('Wirksamer Laderahmen: ' + mobileStoragePower(chargeReqW));
        if (adaptiveActive && Number.isFinite(adaptiveFloorSoc) && Number.isFinite(adaptiveCeilingSoc)) {
            titleParts.push('Zielkorridor: ' + mobileStoragePct(adaptiveFloorSoc, 1) + ' bis ' + mobileStoragePct(adaptiveCeilingSoc, 1));
        }
        if (activeTarget.mode === 'floor_catchup') titleParts.push('Aktives Regelziel: Unterkante ' + mobileStoragePct(activeTarget.floor, 1));
        if (activeTarget.mode === 'ceiling_hold') titleParts.push('Aktives Regelziel: Oberkante ' + mobileStoragePct(activeTarget.ceiling, 1));
        if (curtailmentPressureWh !== null) titleParts.push('Abregeldruck über den PV-Tag: ' + mobileStorageKwhFromWh(curtailmentPressureWh));
        if (curtailmentUnavoidableWh !== null && curtailmentUnavoidableWh > 0) titleParts.push('Nicht durch Speicher vermeidbarer Druck: ' + mobileStorageKwhFromWh(curtailmentUnavoidableWh));
        if (adaptiveHeadroomOpenWh !== null) titleParts.push('Bis zum Druckfenster freizuhalten: ' + mobileStorageKwhFromWh(adaptiveHeadroomOpenWh));
        if (eveningShortfallWh !== null && eveningShortfallWh > 0) titleParts.push('Abendziel-Risiko: ' + mobileStorageKwhFromWh(eveningShortfallWh));
        if (ifcW !== null && ifcW > 0) titleParts.push('Kurvenbedarf iFc: ' + mobileStoragePower(ifcW));
        if (data.storage_curve_control_soc != null) titleParts.push('Regel-SoC: ' + mobileStoragePct(data.storage_curve_control_soc, 1));
        if (data.storage_curve_gap_pct != null) {
            const gapPct = parseFloat(data.storage_curve_gap_pct);
            if (!isNaN(gapPct)) {
                titleParts.push((gapPct >= 0 ? 'Rückstand zur Kurve: ' : 'Vorsprung zur Kurve: ') + Math.abs(gapPct).toFixed(1) + ' %');
            }
        }
        if (data.storage_curve_catchup_cap_w != null && parseFloat(data.storage_curve_catchup_cap_w) > 0) {
            titleParts.push('Aufhol-Kappe: ' + mobileStoragePower(data.storage_curve_catchup_cap_w));
        }
        requestEl.title = titleParts.join('\n');
    }

    if (directMarketingHold) {
        setMobileStorageText('m-storage-ems', '', false);
    } else if (limitsActive) {
        setMobileStorageText('m-storage-ems', 'EMS Lade ' + mobileStoragePower(emsCharge || 0) + ' | Entl. ' + mobileStoragePower(emsDischarge || 0));
    } else {
        setMobileStorageText('m-storage-ems', 'EMS frei');
    }

    const anchorWrap = document.getElementById('m-storage-anchors');
    const showAnchors = !directMarketingHold && !!(firstAnchor || lastAnchor || curveMeta.curve_end_t);
    if (anchorWrap) anchorWrap.style.display = showAnchors ? '' : 'none';
    setMobileStorageText('m-storage-start', mobileStorageAnchorText(firstAnchor), showAnchors);
    setMobileStorageText('m-storage-now', mobileStoragePct(curveNow, 1), showAnchors && curveNow != null);
    setMobileStorageText('m-storage-release', releaseText, showAnchors);

    const reason = String(data.storage_reason || '').replace(/\s+/g, ' ').trim();
    const displayReason = directMarketingHold
        ? storageDisplay.detail
        : (data.storage_market_control_text || storageDisplay.plannedHint || reason || 'Noch kein Storage-Manager-Status vorhanden.');
    setMobileStorageText('m-storage-reason', displayReason);
    const marketQualityText = storageMarketPlanQualityText(data);
    setMobileStorageText('m-storage-market-quality', marketQualityText, !!marketQualityText);
    let backupEl = document.getElementById('m-storage-backup-observation');
    if (!backupEl) {
        backupEl = document.createElement('div');
        backupEl.id = 'm-storage-backup-observation';
        backupEl.className = 'small text-muted mt-1';
        strip.appendChild(backupEl);
    }
    const backupText = storageBackupObservationText(data);
    backupEl.textContent = backupText;
    backupEl.style.display = backupText ? '' : 'none';
    const reasonEl = document.getElementById('m-storage-reason');
    if (reasonEl) reasonEl.title = directMarketingHold ? storageDisplay.badge : (reason || storageDisplay.plannedHint || '');
}

document.addEventListener('DOMContentLoaded', () => {
    initMobileFlowView();
    initMobileStorageCurveTrigger();
});

// WW und RL der Wärmepumpe als Badges unter der Leistung: jedes nur mit gültigem Wert, unbekannt nie als 0.
function wpTempBadgeText(value) {
    if (value === null || value === undefined || value === '') return null;
    const n = Number(value);
    return Number.isFinite(n) ? n.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) : null;
}

function updateWpTempBadges(data) {
    const ww = wpTempBadgeText(data.wp_ww_temp);
    $('#val-wp-ww').text(ww ?? '--');
    $('#wp-ww-badge').toggle(ww !== null);
    const rl = wpTempBadgeText(data.wp_rl_temp);
    $('#val-wp-rl').text(rl ?? '--');
    $('#wp-rl-badge').toggle(rl !== null);
}

function climateLivePower(data) {
    if (data.climate_power_valid === false) return null;
    return Math.max(0, parseFloat(data.climate_power_w ?? data.climate ?? 0) || 0);
}

function climateMeterSummary(data) {
    if (!Array.isArray(data.climate_meters)) return '';
    return data.climate_meters.map(m => `${m.name}: ${m.power_valid ? flowPlainWatts(m.power_w) : 'unbekannt'} · heute ${m.energy_valid ? formatKwh(m.daily_kwh, 2) : 'unbekannt'}`).join(' | ');
}

function climateMeterRowsHtml(data) {
    if (!Array.isArray(data.climate_meters) || data.climate_meters.length < 2) return '';
    return data.climate_meters.map(m => {
        const power = m.power_valid && m.power_w != null && Number.isFinite(Number(m.power_w)) ? flowPlainWatts(m.power_w) : 'unbekannt';
        const energy = m.energy_valid && m.daily_kwh != null && Number.isFinite(Number(m.daily_kwh)) ? formatKwh(m.daily_kwh, 2) : 'unbekannt';
        return `<div class="climate-meter-row" style="overflow-wrap:anywhere">${flowHoverEscape(m.name)}: ${flowHoverEscape(power)} · heute ${flowHoverEscape(energy)}</div>`;
    }).join('');
}

function updateClimateMeterDisplay(data) {
    const oldFlowDetails = document.getElementById('climate-flow-meters');
    if (oldFlowDetails) oldFlowDetails.remove();
    const rows = climateMeterRowsHtml(data);
    const target = document.getElementById('val-climate-card');
    if (target) {
        let details = document.getElementById('climate-card-meters');
        if (rows && !details) {
            details = document.createElement('div');
            details.id = 'climate-card-meters';
            details.className = 'small text-muted tile-detail';
            target.parentElement.appendChild(details);
        }
        if (details) { details.innerHTML = rows; details.hidden = !rows; }
    }
    const ring = document.getElementById('m-ring-climate-row');
    const ringDetails = document.getElementById('m-ring-climate-meters');
    if (ring && ringDetails) {
        ringDetails.innerHTML = rows;
        if (rows) {
            ring.setAttribute('role', 'button');
            ring.setAttribute('tabindex', '0');
            ring.setAttribute('aria-controls', ringDetails.id);
            if (!ring.hasAttribute('aria-expanded')) ring.setAttribute('aria-expanded', 'false');
        } else {
            ['role', 'tabindex', 'aria-controls', 'aria-expanded'].forEach(key => ring.removeAttribute(key));
        }
        ringDetails.hidden = !rows || ring.getAttribute('aria-expanded') !== 'true';
        if (!ring.dataset.climateDetailsBound) {
            const toggle = () => {
                if (!ring.hasAttribute('aria-expanded')) return;
                const expanded = ring.getAttribute('aria-expanded') !== 'true';
                ring.setAttribute('aria-expanded', String(expanded));
                ringDetails.hidden = !expanded;
            };
            ring.addEventListener('click', toggle);
            ring.addEventListener('keydown', event => {
                if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); toggle(); }
            });
            ring.dataset.climateDetailsBound = '1';
        }
    }
    // Gleiche Regel wie das Anlagenbild der Energiefluss-Vorschau (energyFlowHouseIncludes)
    const houseShown = { wp: !!document.getElementById('f-node-wp'), heater: !!document.getElementById('f-node-hs') };
    for (const node of document.querySelectorAll('[data-flow-label-key="home"]')) {
        node.textContent = energyFlowHouseLabel(energyFlowHouseIncludes(data, houseShown), getFlowLabel('home'));
    }
}

function climateMeterHistoryDatasets(data) {
    if (!Array.isArray(data.climate_meters)) return [];
    const names = {};
    data.climate_meters.forEach(parts => parts.forEach(m => { names[m.id] = m.name; }));
    return Object.entries(names).map(([id, name], index) => ({label: name + ' (W)',
        data: data.climate_meters.map(parts => { const m = parts.find(m => m.id === id); return m && m.power_valid ? m.power_w : null; }),
        borderColor: index === 0 ? '#0284c7' : '#a78bfa', fill: false, spanGaps: false,
        tension: 0.3, pointRadius: 0, borderWidth: 1, yAxisID: 'y'}));
}

function formatWatts(w) {
    w = parseFloat(w);
    if (!Number.isFinite(w)) return 'unbekannt';
    const isMobile = document.body.classList.contains('mode-mobile');
    const cls = isMobile ? 'unit' : 'val-unit';
    const sp = isMobile ? ' ' : '';
    if (Math.abs(w) >= 1000) {
        return (w / 1000).toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + `<span class="${cls}">${sp}kW</span>`;
    }
    return Math.round(w).toLocaleString('de-DE') + `<span class="${cls}">${sp}W</span>`;
}

function normalizeKwh(value, fallback = null, max = 2000) {
    const n = parseFloat(value);
    if (!Number.isFinite(n) || n < -0.01 || n > max) return fallback;
    return Math.max(0, n);
}

function formatKwh(value, digits = 1) {
    const n = normalizeKwh(value, null);
    if (n === null) return '-- kWh';
    return n.toLocaleString('de-DE', {minimumFractionDigits: digits, maximumFractionDigits: digits}) + ' kWh';
}

function preferKwh(primary, fallback) {
    const p = normalizeKwh(primary, null);
    const f = normalizeKwh(fallback, null);
    if (p !== null && (p > 0 || f === null || f <= 0)) return p;
    return f;
}

function sumKwh(stats, keys) {
    if (!stats) return 0;
    return keys.reduce((sum, key) => sum + normalizeKwh(stats[key], 0), 0);
}

function pctOf(part, total) {
    const t = normalizeKwh(total, 0);
    return t > 0 ? (normalizeKwh(part, 0) / t) * 100 : 0;
}

function updateKwhText(selector, value, digits = 1, hideInvalid = false) {
    const el = $(selector);
    if (!el.length) return;
    const n = normalizeKwh(value, null);
    if (n === null) {
        el.text('-- kWh');
        if (hideInvalid) el.parent().hide();
    } else {
        el.text(formatKwh(n, digits));
        el.parent().show();
    }
}

function pvYieldSourceTitle(data, pvToday) {
    const sources = data && data.sources && typeof data.sources === 'object' ? data.sources : {};
    const source = sources.pv_total_source || '';
    const total = formatKwh(pvToday, 1);
    if (source === 'integrated_total_with_external_ac') {
        const parts = [`PV-Ertrag gesamt: ${total}`];
        const e3dc = normalizeKwh(sources.pv_e3dc_exact_kwh, null);
        const external = normalizeKwh(sources.pv_external_integrated_kwh, null);
        if (e3dc !== null) parts.push(`E3DC/DC: ${formatKwh(e3dc, 1)}`);
        if (external !== null && external > 0.05) parts.push(`externer AC-Anteil: ca. ${formatKwh(external, 1)}`);
        return parts.join(' | ');
    }
    if (source === 'exact_e3dc_counter') return `PV-Ertrag heute laut E3DC-Zähler: ${total}`;
    if (source === 'power_integral') return `PV-Ertrag heute aus Leistungsintegration: ${total}`;
    if (sources.pv_total_export_fallback_kwh != null) return `PV-Ertrag heute mit Export-Fallback: ${total}`;
    return `PV-Ertrag heute: ${total}`;
}

function updatePvYieldTitle(data, pvToday) {
    const el = $('#pv-yield-today');
    if (!el.length) return;
    el.closest('.badge').attr('title', pvYieldSourceTitle(data, pvToday));
}

function flowPlainWatts(value) {
    return formatWatts(value).replace(/<[^>]*>?/gm, '');
}

function flowHoverEscape(value) {
    return String(value ?? '').replace(/[&<>"']/g, ch => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    }[ch]));
}

function flowHoverKwh(value, digits = 1) {
    const n = normalizeKwh(value, null);
    if (n === null) return '-- kWh';
    return n.toLocaleString('de-DE', {minimumFractionDigits: digits, maximumFractionDigits: digits}) + ' kWh';
}

function flowHoverItemsHtml(items) {
    const clean = (items || [])
        .map(item => ({...item, value: normalizeKwh(item.value, 0)}))
        .filter(item => item.value > 0.03);
    const total = clean.reduce((sum, item) => sum + item.value, 0);
    if (total <= 0.03) return '<div class="flow-hover-note">Noch keine Tagesaufteilung vorhanden.</div>';
    const bar = clean.map(item => {
        const width = Math.max(3, (item.value / total) * 100);
        return `<span class="flow-hover-seg" style="width:${width.toFixed(2)}%;background:${flowHoverEscape(item.color)}"></span>`;
    }).join('');
    const rows = clean.map(item => `
        <div class="flow-hover-row">
            <span><span class="flow-hover-dot" style="background:${flowHoverEscape(item.color)}"></span>${flowHoverEscape(item.label)}</span>
            <strong>${flowHoverKwh(item.value, item.value >= 10 ? 1 : 2)}</strong>
        </div>
    `).join('');
    return `<div class="flow-hover-bar">${bar}</div>${rows}`;
}

function flowHoverHtml(card) {
    if (!card) return '';
    return `
        <div class="flow-hover-title">
            <span>${flowHoverEscape(card.title)}</span>
            <span class="flow-hover-now">${flowHoverEscape(card.now || '--')}</span>
        </div>
        <div class="flow-hover-meta">
            <span>${flowHoverEscape(card.totalLabel || 'Heute')}</span>
            <strong>${flowHoverEscape(card.total || '--')}</strong>
        </div>
        ${flowHoverItemsHtml(card.items)}
        ${card.climateMeters ? climateMeterRowsHtml({climate_meters: card.climateMeters}) : ''}
        ${card.note ? `<div class="flow-hover-note">${flowHoverEscape(card.note)}</div>` : ''}
    `;
}

function positionEnergyFlowHoverPanel(container, node) {
    const panel = container ? container.querySelector('[data-flow-hover-panel]') : null;
    if (!container || !node || !panel || !panel.classList.contains('is-visible')) return;
    const c = flowCanvas(container).getBoundingClientRect();
    const n = node.getBoundingClientRect();
    const p = panel.getBoundingClientRect();
    let left = n.right - c.left + 12;
    let top = n.top - c.top + (n.height / 2) - (p.height / 2);
    if (left + p.width > c.width - 8) left = n.left - c.left - p.width - 12;
    left = Math.max(8, Math.min(left, c.width - p.width - 8));
    top = Math.max(8, Math.min(top, c.height - p.height - 8));
    panel.style.left = `${left}px`;
    panel.style.top = `${top}px`;
}

function initEnergyFlowHoverPanel(container) {
    if (!container || container.dataset.flowHoverReady === '1') return;
    container.dataset.flowHoverReady = '1';
    const panel = container.querySelector('[data-flow-hover-panel]');
    if (!panel) return;
    const hide = () => {
        if (container.dataset.flowFarmOpen && showFarmDetails(container)) return;
        panel.classList.remove('is-visible');
        panel.setAttribute('aria-hidden', 'true');
    };
    container.querySelectorAll('.flow-node[data-flow-node]').forEach(node => {
        if (node.dataset.flowNode === 'center') return;
        node.addEventListener('mouseenter', () => {
            if (container.classList.contains('flow-editing')) return;
            if (node.dataset.flowFarmSlot && farmDetailsBelow(container)) return;
            const html = node.dataset.flowHoverHtml || '';
            if (!html) return;
            panel.innerHTML = html;
            panel.classList.add('is-visible');
            panel.setAttribute('aria-hidden', 'false');
            requestAnimationFrame(() => positionEnergyFlowHoverPanel(container, node));
        });
        node.addEventListener('mousemove', () => positionEnergyFlowHoverPanel(container, node));
        node.addEventListener('mouseleave', hide);
    });
}

// ---------------------------------------------------------------------------
// Farm: weitere E3DC als eigene Kreise (nur Anzeige). Summen kommen immer vom Farm Controller.
// ---------------------------------------------------------------------------

const FARM_STRING_COLORS = ['#ffc107', '#fd7e14', '#e83e8c', '#8b5cf6', '#38bdf8', '#22c55e', '#94a3b8', '#f97316'];

function farmNumber(value, minDigits, maxDigits = minDigits) {
    return typeof value === 'number' && Number.isFinite(value)
        ? value.toLocaleString('de-DE', {minimumFractionDigits: minDigits, maximumFractionDigits: maxDigits}) : null;
}

function farmWatts(value) {
    return typeof value === 'number' && Number.isFinite(value) ? flowPlainWatts(value) : '--';
}

function farmDevice(data, slot) {
    const devices = data && data.farm_devices && Array.isArray(data.farm_devices.devices) ? data.farm_devices.devices : [];
    return devices.find(device => Number(device.slot) === Number(slot)) || {slot: Number(slot), valid: false, age_s: null, strings: []};
}

function farmReserve(data) {
    const reserve = data && data.farm_devices ? data.farm_devices.reserve_pct : null;
    return typeof reserve === 'number' && Number.isFinite(reserve) && reserve > 0 ? reserve : null;
}

function farmBelowReserve(device, data) {
    const reserve = farmReserve(data);
    return device.valid === true && reserve !== null && typeof device.soc_pct === 'number' && device.soc_pct < reserve;
}

function farmMissingText(device) {
    const age = device.age_s;
    let last = 'Noch keine Antwort.';
    if (device.error === 'invalid_address') last = 'Keine gültige Adresse eingetragen.';
    else if (typeof age === 'number' && Number.isFinite(age)) {
        const span = age < 90 ? `${Math.round(age)} s` : (age < 5400 ? `${Math.round(age / 60)} min` : `${Math.round(age / 3600)} h`);
        last = `Letzte Antwort vor ${span}.`;
    }
    return `${last} Regelung und Summen hängen nicht von diesem Gerät ab.`;
}

function farmRow(label, value) {
    return `<div class="flow-hover-row"><span>${flowHoverEscape(label)}</span><strong>${flowHoverEscape(value)}</strong></div>`;
}

function farmReserveWarning(device, data) {
    return farmBelowReserve(device, data)
        ? `<div class="flow-farm-alert">Unter der Hausreserve von ${farmNumber(farmReserve(data), 0, 1)} %</div>` : '';
}

function farmBatteryRows(device) {
    const amps = farmNumber(device.max_charge_a, 0, 1);
    const kw = amps !== null && typeof device.bat_v === 'number' ? ` (${farmNumber(device.max_charge_a * device.bat_v / 1000, 1)} kW)` : '';
    const min = farmNumber(device.cell_temp_min_c, 1);
    const max = farmNumber(device.cell_temp_max_c, 1);
    return farmRow('Akku', farmWatts(device.bat_w))
        + farmRow('Erlaubter Ladestrom', amps === null ? '--' : `${amps} A${kw}`)
        + farmRow('Zelltemperatur', min === null || max === null ? '--' : `${min} bis ${max} °C`);
}

function farmDetailsHtml(device, data) {
    const title = right => `<div class="flow-hover-title"><span>${flowHoverEscape(getFlowLabel('farm_' + device.slot))}</span>${right}</div>`;
    if (device.valid !== true) {
        return title('<span class="flow-farm-missing">keine Daten</span>') + `<div class="flow-hover-note">${flowHoverEscape(farmMissingText(device))}</div>`;
    }
    const strings = device.strings || [];
    const total = strings.reduce((sum, row) => sum + Math.max(0, row.w || 0), 0);
    const bar = strings.map((row, idx) => row.w > 0
        ? `<span class="flow-hover-seg" style="width:${(row.w / total * 100).toFixed(2)}%;background:${FARM_STRING_COLORS[idx % FARM_STRING_COLORS.length]}"></span>` : '').join('');
    const soc = farmNumber(device.soc_pct, 1);
    return title(`<span class="flow-hover-now">${farmWatts(device.pv_w)}</span>`)
        + (bar ? `<div class="flow-hover-bar">${bar}</div>` : '')
        + strings.map(row => farmRow(`String ${row.index}`, farmWatts(row.w))).join('')
        + `<div class="flow-farm-section">${farmRow('Ladestand', soc === null ? '--' : soc + ' %')}${farmBatteryRows(device)}</div>`
        + farmReserveWarning(device, data);
}

function farmCardDeviceHtml(device, data, maxString) {
    const head = right => `<div class="farm-card-device-head"><h3>${flowHoverEscape(getFlowLabel('farm_' + device.slot))}</h3>${right}</div>`;
    if (device.valid !== true) {
        return `<div class="farm-card-device">${head('<strong class="flow-farm-missing">keine Daten</strong>')}${flowHoverEscape(farmMissingText(device))}</div>`;
    }
    const reserve = farmReserve(data);
    const soc = farmNumber(device.soc_pct, 1);
    const strings = (device.strings || []).map((row, idx) => farmRow(`String ${row.index}`, farmWatts(row.w))
        + `<div class="farm-card-bar"><i style="width:${(maxString > 0 ? Math.max(0, row.w || 0) / maxString * 100 : 0).toFixed(2)}%;background:${FARM_STRING_COLORS[idx % FARM_STRING_COLORS.length]}"></i></div>`).join('');
    const socBar = soc === null ? '' : `<div class="farm-card-bar"${reserve === null ? '' : ' title="Strich: Hausreserve"'}><i style="width:${device.soc_pct.toFixed(1)}%;background:${getFlowColor('battery')}"></i>${reserve === null ? '' : `<u style="left:${Math.min(100, reserve).toFixed(1)}%"></u>`}</div>`;
    return `<div class="farm-card-device">${head(`<strong class="farm-card-pv">${farmWatts(device.pv_w)}</strong>`)}${strings}
        <div class="flow-farm-section">${farmRow('Ladestand', soc === null ? '--' : soc + ' %')}${socBar}${farmReserveWarning(device, data)}${farmBatteryRows(device)}</div></div>`;
}

function renderFarmCard(container, data) {
    const card = document.getElementById('farm-card');
    if (!card || !data) return;
    const devices = [...container.querySelectorAll('[data-flow-farm-slot]')].map(node => farmDevice(data, node.dataset.flowFarmSlot));
    const maxString = Math.max(0, ...devices.flatMap(device => (device.strings || []).map(row => row.w || 0)));
    const total = container.querySelector('#f-val-generation');
    const soc = Number.isFinite(parseFloat(data.soc)) ? `${Math.round(data.soc)} %` : '--';
    card.querySelector('#farm-card-title').textContent = `${getFlowLabel('generation')}: ${total ? total.textContent : '--'}, Speicher ${soc}`;
    card.querySelector('[data-farm-card-devices]').innerHTML = devices.map(device => farmCardDeviceHtml(device, data, maxString)).join('');
}

// Am Handy verdeckt das Infofeld den Energiefluss; dort steht es unter dem Bild.
function farmDetailsBelow(container) {
    return container.dataset.flowLayout === 'mobile' && container.clientWidth <= 700;
}

// Per Antippen geöffnetes Infofeld zeigen oder schließen. true: Ein Gerät ist angetippt.
function showFarmDetails(container) {
    const slot = container.dataset.flowFarmOpen || '';
    const node = slot ? container.querySelector(`[data-flow-farm-slot="${slot}"]`) : null;
    const below = document.querySelector('[data-flow-farm-below]');
    const panel = container.querySelector('[data-flow-hover-panel]');
    const useBelow = farmDetailsBelow(container);
    if (below) {
        below.innerHTML = node && useBelow ? node.dataset.flowHoverHtml || '' : '';
        below.classList.toggle('is-visible', !!node && useBelow);
    }
    container.querySelectorAll('[data-flow-farm-slot]').forEach(el => el.setAttribute('aria-expanded', el === node ? 'true' : 'false'));
    if (!node || useBelow || !panel) return false;
    panel.innerHTML = node.dataset.flowHoverHtml || '';
    panel.classList.add('is-visible');
    panel.setAttribute('aria-hidden', 'false');
    positionEnergyFlowHoverPanel(container, node);
    return true;
}

function toggleFarmDetails(container, slot) {
    const panel = container.querySelector('[data-flow-hover-panel]');
    container.dataset.flowFarmOpen = slot && container.dataset.flowFarmOpen !== slot ? slot : '';
    if (showFarmDetails(container) || !panel) return;
    panel.classList.remove('is-visible');
    panel.setAttribute('aria-hidden', 'true');
}

function initFarmFlow(container) {
    if (!container.dataset.flowFarm) return;
    window.E3DC_FARM_FLOW_LABELS = {};
    container.querySelectorAll('[data-flow-default-label]').forEach(node => {
        window.E3DC_FARM_FLOW_LABELS[node.dataset.flowNode] = node.dataset.flowDefaultLabel;
    });
    const card = document.getElementById('farm-card');
    const activate = event => {
        if (container.classList.contains('flow-editing')) return;
        const node = event.target.closest('[data-flow-node]');
        if (node && node.dataset.flowFarmSlot) toggleFarmDetails(container, node.dataset.flowFarmSlot);
        else if (container.dataset.flowFarmOpen) toggleFarmDetails(container, '');
        if (node && node.dataset.flowNode === 'generation' && card && !card.open) {
            renderFarmCard(container, window.E3DC_LAST_LIVE_DATA);
            card.showModal();
        }
    };
    const canvas = flowCanvas(container);
    canvas.addEventListener('click', activate);
    canvas.addEventListener('keydown', event => {
        if (!['Enter', ' '].includes(event.key) || !event.target.matches('[data-flow-default-label]')) return;
        event.preventDefault();
        activate(event);
    });
    if (!card) return;
    card.addEventListener('click', event => {
        const diagram = event.target.closest('[data-farm-card-diagram]');
        if (event.target === card || diagram || event.target.closest('[data-farm-card-close]')) card.close();
        if (diagram && typeof toggleDiagram === 'function') toggleDiagram('pv');
    });
}

// Kreise, Leitungen, Infofelder und offene Karte aktualisieren. drawFlow zeichnet eine Leitung; ohne Daten ist die Leistung NaN.
function updateFarmFlow(data, container, drawFlow) {
    if (!container || !container.dataset || !container.dataset.flowFarm) return;
    container.querySelectorAll('[data-flow-farm-slot]').forEach(node => {
        const slot = node.dataset.flowFarmSlot;
        const device = farmDevice(data, slot);
        const valid = device.valid === true;
        const soc = farmNumber(device.soc_pct, 1);
        node.classList.toggle('is-missing', !valid);
        node.querySelector('.val').textContent = valid ? farmWatts(device.pv_w) : '--';
        node.querySelector('.flow-farm-soc').textContent = !valid ? 'keine Daten' : (soc === null ? 'Akku --' : `Akku ${soc} %`);
        node.querySelector('.flow-farm-warn').hidden = !farmBelowReserve(device, data);
        node.dataset.flowHoverHtml = farmDetailsHtml(device, data);
        container.querySelectorAll(`[data-flow-line="farm_${slot}"]`).forEach(line => line.setAttribute('stroke', valid ? getFlowColor('pv') : '#8a939d'));
        drawFlow(`flow-dot-farm-${slot}`, valid && typeof device.pv_w === 'number' ? device.pv_w : NaN, false);
    });
    if (container.dataset.flowFarmOpen) showFarmDetails(container);
    const card = document.getElementById('farm-card');
    if (card && card.open) renderFarmCard(container, data);
}

function updateEnergyFlowHoverCards(data, values = {}) {
    const container = document.getElementById('flow-view');
    if (!container || !data) return;
    initEnergyFlowHoverPanel(container);
    const stats = data.stats || {};
    const kwh = key => normalizeKwh(stats[key], 0);
    const sum = keys => keys.reduce((total, key) => total + kwh(key), 0);
    const pvWb = sum(['pv_wb_kwh', 'pv_wb2_kwh']);
    const batWb = sum(['bat_wb_kwh', 'bat_wb2_kwh']);
    const gridWb = sum(['grid_wb_kwh', 'grid_wb2_kwh']);
    const wb1Total = preferKwh(data.wb_daily_kwh, stats.total_wb_kwh);
    const wb2Total = preferKwh(data.wb2_daily_kwh, stats.total_wb2_kwh);
    const wpTotal = preferKwh(data.wp_daily_display_kwh, stats.total_wp_display_kwh ?? stats.total_wp_kwh);
    const climateTotal = data.climate_energy_valid === false ? null : preferKwh(data.climate_daily_kwh, stats.total_climate_kwh);
    const wpSourceItems = [
        {label: 'PV', value: kwh('pv_wp_kwh'), color: getFlowColor('pv')},
        {label: 'Batterie', value: kwh('bat_wp_kwh'), color: getFlowColor('battery')},
        {label: 'Netz', value: kwh('grid_wp_kwh'), color: getFlowColor('grid')}
    ];
    const wpTotalValue = normalizeKwh(wpTotal, null);
    const wpSourceSum = wpSourceItems.reduce((total, item) => total + normalizeKwh(item.value, 0), 0);
    const wpUnassigned = wpTotalValue !== null ? wpTotalValue - wpSourceSum : 0;
    const wpCounterSplitGap = wpUnassigned > 0.05;
    if (wpCounterSplitGap) {
        wpSourceItems.push({label: 'nicht zugeordnet', value: wpUnassigned, color: '#94a3b8'});
    }
    const batteryTargetItems = [
        {label: 'zu Haus', value: kwh('bat_home_kwh'), color: getFlowColor('home')},
        {label: 'zu Wallbox', value: batWb, color: getFlowColor('wallbox')},
        {label: 'zu WP', value: kwh('bat_wp_kwh'), color: getFlowColor('heatpump')},
        {label: 'zu Klima', value: kwh('bat_climate_kwh'), color: getFlowColor('climate')},
        {label: 'ins Netz / Verkauf', value: kwh('bat_grid_kwh'), color: getFlowColor('grid_export')}
    ];
    const batteryOutTotalValue = normalizeKwh(stats.total_bat_out_kwh, null);
    const batteryTargetSum = batteryTargetItems.reduce((total, item) => total + normalizeKwh(item.value, 0), 0);
    const batteryUnassigned = batteryOutTotalValue !== null ? batteryOutTotalValue - batteryTargetSum : 0;
    const batteryCounterSplitGap = batteryUnassigned > 0.05;
    if (batteryCounterSplitGap) {
        batteryTargetItems.push({label: 'nicht zugeordnet', value: batteryUnassigned, color: '#94a3b8'});
    }
    const hasExternalPvNode = !!container.querySelector('[data-flow-node="external_pv"]');
    const pvSourceDestinationItems = prefix => {
        if (!Object.prototype.hasOwnProperty.call(stats, `${prefix}_home_kwh`)) return [];
        return [
            {label: 'Haus', value: kwh(`${prefix}_home_kwh`), color: getFlowColor('home')},
            {label: 'Batterie', value: kwh(`${prefix}_bat_kwh`), color: getFlowColor('battery_charge')},
            {label: 'Wallbox', value: sum([`${prefix}_wb_kwh`, `${prefix}_wb2_kwh`]), color: getFlowColor('wallbox')},
            {label: 'WP', value: kwh(`${prefix}_wp_kwh`), color: getFlowColor('heatpump')},
            {label: 'Klima', value: kwh(`${prefix}_climate_kwh`), color: getFlowColor('climate')},
            {label: 'Netz', value: kwh(`${prefix}_grid_kwh`), color: getFlowColor('grid')}
        ];
    };
    const aggregatePvDestinationItems = [
        {label: 'Haus', value: kwh('pv_home_kwh'), color: getFlowColor('home')},
        {label: 'Batterie', value: kwh('pv_bat_kwh'), color: getFlowColor('battery_charge')},
        {label: 'Wallbox', value: pvWb, color: getFlowColor('wallbox')},
        {label: 'WP', value: kwh('pv_wp_kwh'), color: getFlowColor('heatpump')},
        {label: 'Klima', value: kwh('pv_climate_kwh'), color: getFlowColor('climate')},
        {label: 'Netz', value: kwh('pv_grid_kwh') || kwh('total_grid_out_kwh'), color: getFlowColor('grid')}
    ];
    const e3dcPvDestinationItems = hasExternalPvNode
        ? pvSourceDestinationItems('pv_e3dc')
        : aggregatePvDestinationItems;
    const externalPvDestinationItems = pvSourceDestinationItems('pv_external');
    const pvSourceAttributionNote = 'Tagesaufteilung: bilanzielle Zuordnung aus den gemessenen Leistungsintervallen.';
    const pvToday = hasExternalPvNode
        ? preferKwh(stats.pv_e3dc_kwh, null)
        : preferKwh(data.pv_today_kwh, stats.total_pv_kwh);
    const pvSplitNote = livePvSourceSplitText(data, ' | ', false);
    const pvSource = livePvSourceInfo(data);
    const socNow = parseFloat(data.soc);
    const socText = Number.isFinite(socNow) ? `${Math.round(socNow)}%` : 'unbekannt';
    const gridNow = Math.round(values.grid ?? data.grid ?? 0);
    const batNow = Math.round(values.bat ?? data.bat ?? 0);
    const hsNow = Math.max(0, values.hs ?? data.hs_power ?? 0);
    const climateNow = data.climate_power_valid === false ? null : Math.max(0, values.climate ?? data.climate_power_w ?? data.climate ?? 0);
    const cards = {
        pv: {
            title: hasExternalPvNode ? 'E3DC-PV' : 'Sonne',
            now: flowPlainWatts(values.pv ?? data.pv ?? 0),
            totalLabel: 'Ertrag heute',
            total: flowHoverKwh(pvToday, 1),
            items: e3dcPvDestinationItems,
            note: pvSplitNote
                ? pvSplitNote
                    + (pvSource.locked ? '. DC-only aktiv: Zusatz-WR ist für Akkuladung gesperrt.' : '')
                    + (hasExternalPvNode ? ' ' + pvSourceAttributionNote : '')
                : ''
        },
        external_pv: {
            title: getFlowLabel('external_pv'),
            now: flowPlainWatts(pvSource.external),
            totalLabel: 'Ertrag heute',
            total: flowHoverKwh(stats.pv_external_kwh, 1),
            items: externalPvDestinationItems,
            note: [
                (getDirectMarketingAuxInverterShellyState(data) || {}).status === 'manual_locked'
                    ? 'Manuell gesperrt.'
                    : livePvSourceSplitText(data, ' | ', false),
                pvSourceAttributionNote
            ].filter(Boolean).join(' ')
        },
        home: {
            title: data.house_consumption_label || 'Haus',
            now: flowPlainWatts(values.home ?? data.home ?? 0),
            totalLabel: 'Verbrauch heute',
            total: flowHoverKwh(stats.total_home_kwh, 1),
            items: [
                {label: 'PV', value: kwh('pv_home_kwh'), color: getFlowColor('pv')},
                {label: 'Batterie', value: kwh('bat_home_kwh'), color: getFlowColor('battery')},
                {label: 'Netz', value: kwh('grid_home_kwh'), color: getFlowColor('grid')}
            ]
        },
        grid: {
            title: gridNow < 0 ? 'Netzeinspeisung' : 'Netzbezug',
            now: flowPlainWatts(Math.abs(gridNow)),
            totalLabel: 'Bezug / Einspeisung',
            total: `${flowHoverKwh(stats.total_grid_in_kwh, 1)} / ${flowHoverKwh(stats.total_grid_out_kwh, 1)}`,
            items: [
                {label: 'Hausbezug', value: kwh('grid_home_kwh'), color: getFlowColor('home')},
                {label: 'Batterie', value: kwh('grid_bat_kwh'), color: getFlowColor('battery_charge')},
                {label: 'Wallbox', value: gridWb, color: getFlowColor('wallbox')},
                {label: 'WP', value: kwh('grid_wp_kwh'), color: getFlowColor('heatpump')},
                {label: 'Klima', value: kwh('grid_climate_kwh'), color: getFlowColor('climate')},
                {label: 'PV-Einspeisung', value: kwh('pv_grid_kwh'), color: getFlowColor('pv')},
                {label: 'Batterie-Verkauf', value: kwh('bat_grid_kwh'), color: getFlowColor('battery')}
            ]
        },
        battery: {
            title: batNow > 0 ? 'Batterie lädt' : (batNow < 0 ? 'Batterie entlädt' : 'Batterie'),
            now: flowPlainWatts(Math.abs(batNow)),
            totalLabel: 'Ladung / Entladung',
            total: `${flowHoverKwh(stats.total_bat_in_kwh, 1)} / ${flowHoverKwh(stats.total_bat_out_kwh, 1)}`,
            items: batteryTargetItems,
            note: batteryCounterSplitGap
                ? `SoC ${socText} | Tageswert aus Batterie-Zähler; Ziel-Aufteilung aus Leistungsbilanz.`
                : `SoC ${socText}`
        },
        wallbox: {
            title: 'Wallbox 1',
            now: wallboxObservationUnknown(data, 'wb') ? '–' : flowPlainWatts(data.wb),
            totalLabel: 'Heute / Session',
            total: `${flowHoverKwh(wb1Total, 1)} / ${flowHoverKwh(data.wb_session_kwh, 2)}`,
            items: [
                {label: 'PV', value: kwh('pv_wb_kwh'), color: getFlowColor('pv')},
                {label: 'Batterie', value: kwh('bat_wb_kwh'), color: getFlowColor('battery')},
                {label: 'Netz', value: kwh('grid_wb_kwh'), color: getFlowColor('grid')}
            ]
        },
        wallbox2: {
            title: 'Wallbox 2',
            now: wallboxObservationUnknown(data, 'wb2') ? '–' : flowPlainWatts(data.wb2),
            totalLabel: 'Heute / Session',
            total: `${flowHoverKwh(wb2Total, 1)} / ${flowHoverKwh(data.wb2_session_kwh, 2)}`,
            items: [
                {label: 'PV', value: kwh('pv_wb2_kwh'), color: getFlowColor('pv')},
                {label: 'Batterie', value: kwh('bat_wb2_kwh'), color: getFlowColor('battery')},
                {label: 'Netz', value: kwh('grid_wb2_kwh'), color: getFlowColor('grid')}
            ]
        },
        heatpump: {
            title: 'Wärmepumpe',
            now: ['7', '8'].includes(String(data.wp_type)) && (data.wp_power_valid === false || data.wp === null) ? 'unbekannt' : flowPlainWatts(values.wp ?? data.wp ?? 0),
            totalLabel: 'Verbrauch heute',
            total: flowHoverKwh(wpTotal, 1),
            items: wpSourceItems,
            note: wpCounterSplitGap ? 'Tageswert aus WP-Zähler; Quellen aus Leistungsbilanz.' : ''
        },
        heater: {
            title: 'Heizstab',
            now: flowPlainWatts(hsNow),
            totalLabel: 'Status',
            total: data.elwa_status || data.hs_mode || '--',
            items: [],
            note: data.elwa_water_temp_c != null ? `Wasser ${Number(data.elwa_water_temp_c).toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1})} °C` : ''
        },
        climate: {
            title: data.climate_name || 'Klimaanlage',
            now: data.climate_power_valid === false ? 'unbekannt' : flowPlainWatts(climateNow),
            totalLabel: 'Verbrauch heute',
            total: data.climate_energy_valid === false ? 'unbekannt' : flowHoverKwh(climateTotal, 2),
            items: [
                {label: 'PV', value: kwh('pv_climate_kwh'), color: getFlowColor('pv')},
                {label: 'Batterie', value: kwh('bat_climate_kwh'), color: getFlowColor('battery')},
                {label: 'Netz', value: kwh('grid_climate_kwh'), color: getFlowColor('grid')}
            ],
            climateMeters: data.climate_meters,
            note: data.climate_meters ? '' : (data.climate_online === false ? 'Zähler aktuell offline oder veraltet.' : (data.climate_phase ? `Phase ${String(data.climate_phase).toUpperCase()}` : ''))
        }
    };
    if (container.dataset && container.dataset.flowFarm) {
        cards.generation = {title: getFlowLabel('generation'), now: flowPlainWatts((values.pv ?? data.pv ?? 0) + (values.external_pv || 0)),
            totalLabel: 'Ertrag heute', total: flowHoverKwh(preferKwh(data.pv_today_kwh, stats.total_pv_kwh), 1), items: aggregatePvDestinationItems};
    }
    Object.entries(cards).forEach(([key, card]) => {
        const node = flowNodeByKey(container, key);
        if (node) node.dataset.flowHoverHtml = flowHoverHtml(card);
    });
}

function updateDashboardDailyTiles(data) {
    const stats = data && data.stats ? data.stats : {};
    const pvToday = preferKwh(data && data.pv_today_kwh, stats.total_pv_kwh);

    updateKwhText('#pv-yield-today', pvToday, 1);
    updatePvYieldTitle(data, pvToday);
    updateKwhText('#home-today', stats.total_home_kwh, 1);
    document.querySelectorAll('[data-house-daily-label]').forEach(el => {
        el.textContent = data.house_consumption_short || data.house_consumption_label || 'Hausverbrauch';
        el.title = data.house_consumption_label || 'Hausverbrauch';
    });
    const homeDaily = document.getElementById('home-today');
    if (homeDaily) homeDaily.title = data.house_consumption_label || 'Hausverbrauch';
    updateKwhText('#bat-in-today', stats.total_bat_in_kwh, 1);
    updateKwhText('#bat-out-today', stats.total_bat_out_kwh, 1);
    updateKwhText('#grid-in-today', stats.total_grid_in_kwh, 1);
    updateKwhText('#grid-out-today', stats.total_grid_out_kwh, 1);
    updateKwhText('#wb-daily-value', preferKwh(data && data.wb_daily_kwh, stats.total_wb_kwh), 1);
    updateKwhText('#wb2-daily-value', preferKwh(data && data.wb2_daily_kwh, stats.total_wb2_kwh), 1);
    updateKwhText('#wp-today-value', preferKwh(data && data.wp_daily_display_kwh, stats.total_wp_display_kwh ?? stats.total_wp_kwh), 1);
}

function setModernCardState(elementId, state) {
    const el = document.getElementById(elementId);
    if (!el) return;
    const cfg = state || {};
    const present = cfg.present !== false;
    const active = present && cfg.active === true;
    const offline = cfg.offline === true;
    el.classList.toggle('modern-active', active);
    el.classList.toggle('modern-idle', present && !active && !offline);
    el.classList.toggle('modern-inactive', !active || offline);
    el.classList.toggle('modern-offline', offline);
}

function heatSgReadyPresentation(data) {
    const live = data || {};
    const state = String(live.wp_sg_ready_state || '');
    const valid = live.wp_sg_ready_valid === true;
    const active = live.wp_sg_ready_active === true;
    const blocked = state === 'blocked';
    const visible = valid && ((state === 'boost' && active) || blocked);
    const source = String(live.wp_sg_ready_source || '');
    const ageRaw = live.wp_sg_ready_age_s;
    const parsedAgeS = ageRaw === null || ageRaw === undefined || ageRaw === ''
        ? Number.NaN
        : Number(ageRaw);
    const ageSuffix = Number.isFinite(parsedAgeS) && parsedAgeS >= 0
        ? ` Alter ${Math.round(parsedAgeS)} s.`
        : '';
    const label = String(live.wp_sg_ready_label || (
        blocked ? 'SG-Ready EVU-Sperre' : 'SG-Ready aktiv'
    ));
    const sourceTitle = (source === 'shelly_relay_confirmed_readback'
        ? 'Shelly-Relaisstatus durch Readback bestätigt.'
        : (
            source === 'dimplex_modbus_confirmed_readback'
                || source === 'dimplex_modbus_live_readback'
                ? 'Dimplex-SG-Ready-Register durch Readback bestätigt.'
                : 'Bestätigter SG-Ready-Aktorstatus.'
        )) + ageSuffix;
    return {
        visible,
        blocked,
        label,
        sourceTitle,
        iconClass: blocked ? 'fa-ban' : 'fa-toggle-on'
    };
}

function updateModernDashboardActivity(data, values) {
    if (!document.body || !document.body.classList.contains('frontend-modern')) return;
    const wb1Configured = wallboxConfiguredFlag(data, 1);
    const wb2Configured = wallboxConfiguredFlag(data, 2);
    const num = (value) => {
        const parsed = parseFloat(value);
        return Number.isFinite(parsed) ? parsed : 0;
    };
    const gridVal = num(values && values.gridVal);
    const wb1Power = num(data && data.wb);
    const wb2Power = num(data && data.wb2);
    const wpPower = num(values && values.wpVal);
    const hsPower = num(values && values.hsVal);
    const climatePower = num(values && values.climateVal);
    const wb1Present = data && (data.wb_plug === true || data.wb_plug === 1 || data.wb_plug === '1');
    const wb2Present = data && (data.wb2_plug === true || data.wb2_plug === 1 || data.wb2_plug === '1'
        || data.wb2_locked === true || data.wb2_locked === 1 || data.wb2_locked === '1');
    const wpSgReadyVisible = heatSgReadyPresentation(data).visible;
    setModernCardState('card-wb-wrapper', {active: Math.abs(wb1Power) > 50 || wb1Present, present: wb1Configured});
    setModernCardState('card-wb2-wrapper', {active: Math.abs(wb2Power) > 50 || wb2Present, present: wb2Configured});
    setModernCardState('card-wp-wrapper', {active: wpPower >= 100 || wpSgReadyVisible, present: true});
    setModernCardState('card-climate-wrapper', {
        active: climatePower > 50,
        present: data && data.climate_online !== false,
        offline: data && data.climate_online === false
    });
    setModernCardState('card-hs-wrapper', {active: hsPower >= 50, present: true});
    const gridContainer = document.getElementById('val-grid-container');
    const gridCard = gridContainer ? gridContainer.closest('.card') : null;
    if (gridCard) {
        gridCard.classList.toggle('modern-grid-import', gridVal > 50);
        gridCard.classList.toggle('modern-grid-export', gridVal < -50);
        gridCard.classList.toggle('modern-grid-idle', Math.abs(gridVal) <= 50);
    }
}

function calculateLiveAutarky(home, wb, wp, grid, climate = 0) {
    if (![home, wb, wp, grid, climate].every(Number.isFinite)) return NaN;
    let totalVerbrauch = home + wb + wp + Math.max(0, climate || 0);
    let netzBezug = grid > 0 ? grid : 0;

    // Kleine Netzbezüge (Regelabweichungen des WR) ignorieren
    if (netzBezug < 30) netzBezug = 0;
    if (totalVerbrauch <= 0) return 100;

    let autarky = ((totalVerbrauch - netzBezug) / totalVerbrauch) * 100;
    // Schwankungen im obersten Bereich unterdrücken (>= 97% -> 100%)
    if (autarky >= 97) autarky = 100;

    return Math.max(0, Math.min(100, autarky));
}

function loadStatsForDate(val, mode) {
    currentStatsDate = val;
    if (val === 'today') {
        if (typeof fetchData === 'function') fetchData();
        if (typeof updateDashboard === 'function') updateDashboard();
    } else {
        fetch((mode === 'mobile' ? 'mobile.php' : 'index.php') + '?action=get_daily_stats&file=' + encodeURIComponent(val))
        .then(r => r.json())
        .then(data => { updateStatsUI(data, mode); });
    }
}

function updateDailySavedStats(data, prefix) {
    const card = document.getElementById(prefix + 'detail-card-saved');
    if (!card) return;

    const saved = (data && data.saved && typeof data.saved === 'object') ? data.saved : {};
    const readKwh = (...values) => {
        for (const value of values) {
            const num = parseFloat(value);
            if (Number.isFinite(num)) return num;
        }
        return 0;
    };

    const derating = readKwh(saved.derating_today_kwh, data && data.saved_td, data && data.saved_derating_today);
    const inverter = readKwh(saved.inverter_today_kwh, data && data.saved_wb, data && data.saved_inverter_today);
    let total = readKwh(saved.total_today_kwh, data && data.saved_u);
    const computedTotal = derating + inverter;
    if (total <= 0 && computedTotal > 0) total = computedTotal;
    const alltimeDerating = readKwh(saved.derating_total_kwh, data && data.alltime_derating);
    const alltimeInverter = readKwh(saved.inverter_total_kwh, data && data.alltime_inverter);
    let alltimeTotal = readKwh(saved.total_alltime_kwh, saved.total_saved_kwh, data && data.alltime_total);
    const computedAlltimeTotal = alltimeDerating + alltimeInverter;
    if (alltimeTotal <= 0 && computedAlltimeTotal > 0) alltimeTotal = computedAlltimeTotal;
    const hasAlltime = alltimeTotal > 0.0001 || alltimeDerating > 0.0001 || alltimeInverter > 0.0001;

    const setKwh = (id, value) => {
        const el = document.getElementById(prefix + id);
        if (el) el.innerText = (value || 0).toFixed(2) + ' kWh';
    };

    setKwh('stat-saved-total', total);
    setKwh('stat-saved-derating', derating);
    setKwh('stat-saved-inverter', inverter);
    setKwh('stat-saved-total-alltime', alltimeTotal);

    const alltimeRow = document.getElementById(prefix + 'stat-saved-alltime-row');
    if (alltimeRow) alltimeRow.style.display = hasAlltime ? '' : 'none';
    const alltimeLabel = document.getElementById(prefix + 'stat-saved-alltime-label');
    if (alltimeLabel && data && data.alltime_start_date) {
        alltimeLabel.textContent = '';
        const alltimeMain = document.createElement('span');
        alltimeMain.textContent = 'Gesamt gerettet:';
        const alltimeDate = document.createElement('span');
        alltimeDate.className = 'd-block text-muted';
        alltimeDate.style.fontSize = '0.85em';
        alltimeDate.textContent = 'seit ' + data.alltime_start_date;
        alltimeLabel.appendChild(alltimeMain);
        alltimeLabel.appendChild(alltimeDate);
    } else if (alltimeLabel) {
        alltimeLabel.textContent = 'Gesamt gerettet:';
    }

    card.style.display = (total > 0.0001 || derating > 0.0001 || inverter > 0.0001 || hasAlltime) ? '' : 'none';
}

function updateStatsUI(data, mode) {
    const prefix = mode === 'mobile' ? 'm-' : '';
    updateDailySavedStats(data, prefix);

    if (data.autarky_day !== undefined) { const elA = document.getElementById(prefix + 'stat-overlay-autarky'); if (elA) elA.innerText = Math.round(data.autarky_day) + '%'; }
    if (data.selfcon_day !== undefined) { const elS = document.getElementById(prefix + 'stat-overlay-selfcon'); if (elS) elS.innerText = Math.round(data.selfcon_day) + '%'; }

    if (data.stats) {
        const stats = data.stats;
        const setStat = (id, val, pct) => { const el = document.getElementById(prefix + id); if (el) el.innerText = `${(val||0).toFixed(2)} kWh (${(pct||0).toFixed(0)}%)`; };
        const setStatVisible = (id, rowId, val, pct, threshold = 0.05) => {
            setStat(id, val, pct);
            const row = document.getElementById(prefix + rowId);
            if (row) row.style.display = (Math.abs(parseFloat(val || 0)) > threshold) ? '' : 'none';
        };

        const elPvTotal = document.getElementById(prefix + 'stat-pv-total');
        if (elPvTotal) elPvTotal.innerText = `${(stats.total_pv_kwh||0).toFixed(2)} kWh`;
        const elBatTotal = document.getElementById(prefix + 'stat-bat-total');
        if (elBatTotal) elBatTotal.innerText = `${(stats.total_bat_out_kwh||0).toFixed(2)} kWh`;
        const elGridTotal = document.getElementById(prefix + 'stat-grid-total');
        if (elGridTotal) elGridTotal.innerText = `${(stats.total_grid_in_kwh||0).toFixed(2)} kWh`;

        const climateTotalRaw = parseFloat(stats.total_climate_kwh);
        const climateTotal = Number.isFinite(climateTotalRaw) ? climateTotalRaw : sumKwh(stats, ['pv_climate_kwh', 'grid_climate_kwh', 'bat_climate_kwh']);

        setStat('stat-pv-e3dc', stats.pv_e3dc_kwh, stats.pv_e3dc_pct);
        setStat('stat-pv-external', stats.pv_external_kwh, stats.pv_external_pct);
        const externalPvStat = document.getElementById(prefix + 'stat-pv-external');
        if (externalPvStat) {
            externalPvStat.title = 'Aus der externen Momentanleistung abgeleiteter Tageswert (ca.); kein direkter Energiezähler.';
        }
        setStatVisible('stat-pv-source-rest', 'stat-pv-source-rest-row', stats.pv_source_rest_kwh, stats.pv_source_rest_pct);
        setStat('stat-pv-home', stats.pv_home_kwh, stats.pv_home_pct); setStat('stat-pv-bat', stats.pv_bat_kwh, stats.pv_bat_pct);
        setStat('stat-pv-wb', stats.pv_wb_kwh, pctOf(stats.pv_wb_kwh, stats.total_pv_kwh));
        setStat('stat-pv-wb2', stats.pv_wb2_kwh, pctOf(stats.pv_wb2_kwh, stats.total_pv_kwh));
        setStat('stat-pv-wp', stats.pv_wp_kwh, stats.pv_wp_pct);
        setStat('stat-pv-climate', stats.pv_climate_kwh, pctOf(stats.pv_climate_kwh, stats.total_pv_kwh));
        setStat('stat-pv-grid', stats.pv_grid_kwh, stats.pv_grid_pct);
        setStat('stat-bat-home', stats.bat_home_kwh, stats.bat_home_pct);
        setStat('stat-bat-wb', stats.bat_wb_kwh, pctOf(stats.bat_wb_kwh, stats.total_bat_out_kwh));
        setStat('stat-bat-wb2', stats.bat_wb2_kwh, pctOf(stats.bat_wb2_kwh, stats.total_bat_out_kwh));
        setStat('stat-bat-wp', stats.bat_wp_kwh, stats.bat_wp_pct);
        setStat('stat-bat-climate', stats.bat_climate_kwh, pctOf(stats.bat_climate_kwh, stats.total_bat_out_kwh));
        setStat('stat-bat-grid', stats.bat_grid_kwh, stats.bat_grid_pct);
        setStat('stat-grid-home', stats.grid_home_kwh, stats.grid_home_pct); setStat('stat-grid-bat', stats.grid_bat_kwh, stats.grid_bat_pct);
        setStat('stat-grid-wb', stats.grid_wb_kwh, pctOf(stats.grid_wb_kwh, stats.total_grid_in_kwh));
        setStat('stat-grid-wb2', stats.grid_wb2_kwh, pctOf(stats.grid_wb2_kwh, stats.total_grid_in_kwh));
        setStat('stat-grid-wp', stats.grid_wp_kwh, stats.grid_wp_pct);
        setStat('stat-grid-climate', stats.grid_climate_kwh, pctOf(stats.grid_climate_kwh, stats.total_grid_in_kwh));

        // Zusatzwerte für Mix-Center (Einspeisung, Bat-Laden)
        const setHidden = (id, val) => { const el = document.getElementById(prefix + id); if (el) el.innerText = `${(val||0).toFixed(2)} kWh`; };
        setHidden('stat-grid-out-total', stats.total_grid_out_kwh);
        setHidden('stat-bat-in-total', stats.total_bat_in_kwh);

        // Energiebilanz Legende aktualisieren (mobile + desktop)
        const setMix = (id, v) => { const e = document.getElementById(prefix + id); if (e) e.innerText = (v||0).toFixed(1); };
        setMix('stat-mix-pv', stats.total_pv_kwh);
        setMix('stat-mix-bat', stats.total_bat_out_kwh);
        setMix('stat-mix-grid', stats.total_grid_in_kwh);
        setMix('stat-mix-feedin', stats.total_grid_out_kwh);
        setMix('stat-mix-bat-in', stats.total_bat_in_kwh);
        setMix('stat-mix-climate', climateTotal);

        // CO2-Baum & Wert berechnen
        const CO2_FACTOR = 0.38;
        const pvSelf = Math.max(0, (stats.total_pv_kwh||0) - (stats.total_grid_out_kwh||0));
        const co2 = (pvSelf + (stats.total_bat_out_kwh||0)) * CO2_FACTOR;
        const co2El = document.getElementById(prefix + 'stat-co2-value');
        if (co2El) co2El.innerText = co2.toFixed(1);

        const autarkyVal = data.autarky_day || 0;
        const treeEl = document.getElementById(prefix + 'co2-tree');
        if (treeEl) {
            let tree, sz;
            if (autarkyVal >= 95)      { tree = '🌲🌳🌲'; sz = prefix ? '1.6rem' : '2.2rem'; }
            else if (autarkyVal >= 80) { tree = '🌲🌳';   sz = prefix ? '1.7rem' : '2.4rem'; }
            else if (autarkyVal >= 60) { tree = '🌳';      sz = prefix ? '1.8rem' : '2.8rem'; }
            else if (autarkyVal >= 40) { tree = '🪴';      sz = prefix ? '1.8rem' : '2.5rem'; }
            else if (autarkyVal >= 20) { tree = '🌿';      sz = prefix ? '1.8rem' : '2.5rem'; }
            else                       { tree = '🌱';      sz = prefix ? '1.8rem' : '2.5rem'; }
            treeEl.innerText = tree;
            treeEl.style.fontSize = sz;
        }
    }

    if (data.costs) {
        const formatEuro = (val, withPlus = false) => {
            const num = Number(val || 0);
            const sign = withPlus && num > 0 ? '+ ' : '';
            return sign + num.toFixed(2) + ' €';
        };
        const setCost = (id, val, options = {}) => {
            const el = document.getElementById(prefix + id);
            if (el) el.innerText = formatEuro(val, Boolean(options.plus));
        };
        const costTotal = Number(data.costs.total || 0);
        const saveTotal = Number(data.costs.save_total || 0);
        const eegRevenue = Number(data.costs.eeg_revenue || 0);
        const netCostTotal = costTotal - eegRevenue;

        setCost('stat-cost-total', netCostTotal);
        setCost('stat-cost-home', data.costs.home);
        setCost('stat-cost-wb', data.costs.wb);
        setCost('stat-cost-wb2', data.costs.wb2);
        setCost('stat-cost-wp', data.costs.wp);
        setCost('stat-cost-climate', data.costs.climate);

        setCost('stat-save-total', saveTotal);
        setCost('stat-save-home', data.costs.save_home);
        setCost('stat-save-wb', data.costs.save_wb);
        setCost('stat-save-wb2', data.costs.save_wb2);
        setCost('stat-save-wp', data.costs.save_wp);
        setCost('stat-save-climate', data.costs.save_climate);

        let resultTotal = Number.isFinite(Number(data.costs.result_total))
            ? Number(data.costs.result_total)
            : saveTotal + eegRevenue - costTotal;
        setCost('stat-result-total', resultTotal);
        const costTotalEl = document.getElementById(prefix + 'stat-cost-total');
        if (costTotalEl) {
            costTotalEl.classList.remove('text-danger', 'text-success', 'text-body');
            costTotalEl.classList.add(netCostTotal < -0.005 ? 'text-success' : (netCostTotal > 0.005 ? 'text-danger' : 'text-body'));
        }

        const eegActive = Boolean(data.costs.eeg_enabled && data.costs.eeg_in_support && Number(data.costs.eeg_tariff_ct || 0) > 0);
        const eegRow = document.getElementById(prefix + 'stat-eeg-row');
        const eegNote = document.getElementById(prefix + 'stat-eeg-note');
        if (eegRow) eegRow.style.display = eegActive ? '' : 'none';
        setCost('stat-eeg-total', eegRevenue, { plus: true });
        if (eegNote) {
            if (eegActive) {
                const gridText = Number(data.costs.eeg_grid_out_kwh || 0).toLocaleString('de-DE', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
                const tariffText = Number(data.costs.eeg_tariff_ct || 0).toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 3 });
                eegNote.innerText = `${gridText} kWh x ${tariffText} ct/kWh`;
                eegNote.style.display = '';
            } else {
                eegNote.innerText = '';
                eegNote.style.display = 'none';
            }
        }

        const dvReport = (data.direct_marketing_daily_report && typeof data.direct_marketing_daily_report === 'object')
            ? data.direct_marketing_daily_report
            : (data.storage_plan_meta && data.storage_plan_meta.direct_marketing_daily_report && typeof data.storage_plan_meta.direct_marketing_daily_report === 'object'
                ? data.storage_plan_meta.direct_marketing_daily_report
                : null);
        const dvRevenue = dvReport ? Number(dvReport.real_net_export_revenue_eur) : NaN;
        const dvEnergy = dvReport ? Number(dvReport.real_export_kwh) : NaN;
        const dvSaleRow = document.getElementById(prefix + 'stat-dv-battery-sale-row');
        const dvSaleEl = document.getElementById(prefix + 'stat-dv-battery-sale');
        const dvSaleNote = document.getElementById(prefix + 'stat-dv-battery-sale-note');
        const dvSaleValid = Number.isFinite(dvRevenue) && Number.isFinite(dvEnergy) && dvEnergy > 0;
        if (dvSaleRow) dvSaleRow.style.display = dvSaleValid ? '' : 'none';
        if (dvSaleEl) dvSaleEl.innerText = dvSaleValid ? formatEuro(dvRevenue, true) : '—';
        if (dvSaleNote) {
            dvSaleNote.innerText = dvSaleValid
                ? `${dvEnergy.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1})} kWh · Ø ${(dvRevenue * 100 / dvEnergy).toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2})} ct/kWh · separat vom Endergebnis`
                : '';
            dvSaleNote.style.display = dvSaleValid ? '' : 'none';
        }

        const elAvg = document.getElementById(prefix + 'stat-avg-price');
        if (elAvg) elAvg.innerText = (data.costs.avg_price || 0).toFixed(1) + ' ct/kWh';

        // Mobile: Kosten-Bereich einblenden wenn Daten da sind
        const mCostCard = document.getElementById(prefix + 'detail-card-costs');
        if (mCostCard && prefix === 'm-') mCostCard.style.display = '';
    }
}

function toggleStatsView(mode = 'desktop') {
    statsViewActive = !statsViewActive;
    const elId = mode === 'mobile' ? 'm-stats-view' : 'stats-view';
    const chevronId = mode === 'mobile' ? 'm-stats-chevron' : null;
    const el = document.getElementById(elId);
    if (el) el.style.display = statsViewActive ? 'block' : 'none';
    if (chevronId) { const ch = document.getElementById(chevronId); if (ch) ch.className = statsViewActive ? 'fas fa-chevron-up text-muted' : 'fas fa-chevron-down text-muted'; }

    // Mobile: Beim Öffnen sofort Stats laden damit CO2-Baum & Bilanz angezeigt werden
    if (statsViewActive && mode === 'mobile') {
        fetch('mobile.php?action=get_daily_stats&file=today')
            .then(r => r.json())
            .then(data => { updateStatsUI(data, 'mobile'); })
            .catch(() => {});
    }
}

/**
 * Berechnet Sonnenstand und theoretische PV-Leistung.
 * Benötigt die globalen Konstanten: PV_STRINGS, LAT, LON
 */

function getSunPosition() {
    if (typeof LAT === 'undefined' || typeof LON === 'undefined') return null;
    const now = new Date();
    const rad = Math.PI / 180;
    const start = new Date(now.getFullYear(), 0, 0);
    const diff = now - start;
    const dayOfYear = Math.floor(diff / (1000 * 60 * 60 * 24));

    const B = (360 / 365) * (dayOfYear - 81) * rad;
    const declination = 23.45 * Math.sin(B) * rad;
    const eot = 9.87 * Math.sin(2 * B) - 7.53 * Math.cos(B) - 1.5 * Math.sin(B);

    const lst = now.getUTCHours() + now.getUTCMinutes() / 60 + LON / 15 + eot / 60;
    const omega = (lst - 12) * 15 * rad;
    const latRad = LAT * rad;

    const sinEl = Math.sin(latRad) * Math.sin(declination) + Math.cos(latRad) * Math.cos(declination) * Math.cos(omega);
    const el = Math.asin(sinEl);

    return { el, sinEl, declination, omega, latRad };
}

function isDaytime() {
    const pos = getSunPosition();
    if (!pos) return true;
    // Tag = Elevation > -3 Grad (bürgerliche Dämmerung beginnt bei -6, aber für PV/Optik ist -3 gut)
    return (pos.el * 180 / Math.PI) > -3;
}

function getTheoreticalPower() {
    if (typeof PV_STRINGS === 'undefined' || !PV_STRINGS || PV_STRINGS.length === 0) return 0;

    const pos = getSunPosition();
    if (!pos || pos.el < 0) return 0; // Nacht (geometrisch)

    const cosAzS = (Math.sin(pos.latRad) * pos.sinEl - Math.sin(pos.declination)) / (Math.cos(pos.latRad) * Math.cos(pos.el));
    let sunAz = Math.acos(Math.min(1, Math.max(-1, cosAzS)));
    if (pos.omega < 0) sunAz = -sunAz;

    let totalW = 0;
    const airMass = 1 / Math.max(0.05, pos.sinEl);
    const transmission = (typeof PV_ATMOSPHERE !== 'undefined') ? PV_ATMOSPHERE : 0.7;
    const intensityFactor = 1.35 * Math.pow(transmission, Math.pow(airMass, 0.678));

    for (let s of PV_STRINGS) {
        const tiltRad = s.tilt * (Math.PI / 180);
        const panelAz = s.azimuth * (Math.PI / 180);
        const cosTheta = pos.sinEl * Math.cos(tiltRad) + Math.cos(pos.el) * Math.sin(tiltRad) * Math.cos(sunAz - panelAz);
        if (cosTheta > 0) totalW += s.power * cosTheta * intensityFactor;
    }
    return totalW;
}

/**
 * SYSTEM FUNCTIONS (Shared between Desktop & Mobile)
 */

function restartService(skipConfirm = false) {
    if (!skipConfirm && !confirm('🚨 NOTFALL-NEUSTART & RESET 🚨\n\nAlle Dienste neu starten?\nDabei werden auch aktive Boost-Vorgänge (Fahrzeug, Wärmepumpe, Batteriepuffer) zurückgesetzt und genullt.\n\nE3DC-Control beendet sich vorher sicher (Daten speichern).')) return;

    fetch('index.php?action=restart_service', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRF-Token': String(window.E3DC_CSRF_TOKEN || '')
        }
    })
        .then(async response => {
            let data = null;
            try { data = await response.json(); } catch (_) { data = null; }
            if (!response.ok || !data || data.success !== true) {
                throw new Error(data && data.message ? String(data.message) : ('HTTP ' + response.status));
            }
            return data;
        })
        .then(data => {
            alert(data.message || "Zurücksetzen der Dienste und Neustart angefordert. Die Oberfläche anschließend neu laden.");
        })
        .catch(err => alert("✗ Neustart nicht bestätigt: " + err.message));
}

function fixPermissions(btnId = 'btn-repair-permissions') {
    // Rechteprojektion, Backup, Releaseabgleich und Dienstneustart gehören
    // demselben root-eigenen, argumentlosen Systemjob. Es gibt absichtlich
    // keinen zweiten privilegierten Webpfad für nutzerbeschreibbaren Code.
    return startInstallerUpdate(btnId, 'permissions_repair');
}

function showWatchdogLog() {
    const modalEl = document.getElementById('watchdogModal');
    if (!modalEl) return;
    const modal = new bootstrap.Modal(modalEl);
    modal.show();

    const contentEl = document.getElementById('watchdog-log-content');
    if(contentEl) contentEl.innerText = 'Lade Protokoll...';

    // Action ist in helpers.php definiert und überall verfügbar
    fetch('index.php?action=watchdog_log')
        .then(r => r.text())
        .then(text => {
            if(contentEl) contentEl.innerText = text;
        })
        .catch(e => {
            if(contentEl) contentEl.innerText = 'Fehler beim Laden.';
        });
}

function showHALog() {
    const modalEl = document.getElementById('haModal');
    if (!modalEl) return;
    const modal = new bootstrap.Modal(modalEl);
    modal.show();

    const contentEl = document.getElementById('ha-log-content');
    if(contentEl) contentEl.innerText = 'Lade Protokoll...';

    // Dynamischer Aufruf relativ zur aktuellen Datei (index.php oder mobile.php)
    fetch('?action=get_ha_log')
        .then(r => r.text())
        .then(text => {
            if(contentEl) {
                const reversedText = text.trim().split('\n').reverse().join('\n');
                contentEl.innerText = reversedText;
            }
        })
        .catch(e => {
            if(contentEl) contentEl.innerText = 'Fehler beim Laden.';
        });
}

function handleConnectionClick() {
    const badge = document.getElementById('connection-status');
    if (!badge) return;

    // Check auf Klassen (Bootstrap Farben) oder Text
    const isOffline = badge.classList.contains('bg-danger') || badge.classList.contains('bg-warning') || badge.innerText === 'Offline' || badge.innerText.includes('Veraltet');

    if (isOffline) {
        if (confirm("Verbindungsprobleme erkannt.\nE3DC-Dienst neu starten?")) {
            restartService();
        } else {
            badge.innerText = "Lade...";
            if (typeof fetchData === 'function') fetchData(); // Desktop
            else if (typeof updateDashboard === 'function') updateDashboard(); // Mobile
            else location.reload();
        }
    } else {
        badge.innerText = "Aktualisiere...";
        if (typeof fetchData === 'function') fetchData();
        else if (typeof updateDashboard === 'function') updateDashboard();
        else location.reload();
    }
}

function forceSocUpdate() {
    // Schutz: Nur aufwecken wenn Bluelink Token konfiguriert ist
    if (window._hasBluelink === false || window._forceSocUpdatePending === true) return;

    const socBadges = document.querySelectorAll('#val-car-soc, #f-val-car-soc, #val-car-soc2, #f-val-car-soc2');

    // Schutz: Nicht aufwecken, wenn es ein Gast-Auto ist
    let isGuest = false;
    socBadges.forEach(el => {
        if (el && el.innerText.includes('Gast')) {
            isGuest = true;
        }
    });

    if (isGuest) return;

    const previousBadges = [];
    socBadges.forEach(el => {
        if (el) previousBadges.push([el, el.innerHTML]);
        if (el) el.innerHTML = '<i class="fas fa-sync fa-spin"></i>';
    });

    const fzBtn = document.getElementById('fz-update-btn');
    const previousButtonHtml = fzBtn ? fzBtn.innerHTML : '';
    if (fzBtn) {
        fzBtn.innerHTML = '<i class="fas fa-sync-alt fa-spin me-1"></i> Wecke auf...';
        fzBtn.disabled = true;
    }

    window._forceSocUpdatePending = true;
    const restore = () => {
        previousBadges.forEach(([el, html]) => { el.innerHTML = html; });
        if (fzBtn) {
            fzBtn.innerHTML = previousButtonHtml;
            fzBtn.disabled = false;
        }
    };
    const request = e3dcPostAction('action=force_soc').then(async response => {
        let payload = null;
        try {
            payload = await response.json();
        } catch (_error) {
            throw new Error('Ungültige Antwort beim Aufwecken des Fahrzeugs.');
        }
        if (!response.ok || payload.success !== true) {
            throw new Error(payload.message || 'Die Fahrzeug-Anforderung wurde abgelehnt.');
        }
        return payload;
    });
    const timeout = new Promise((_, reject) => {
        setTimeout(() => reject(new Error('Zeitüberschreitung beim Aufwecken des Fahrzeugs.')), 10000);
    });
    Promise.race([request, timeout])
        .then(payload => {
            if (fzBtn) {
                fzBtn.innerHTML = '<i class="fas fa-check me-1"></i> Anfrage angenommen';
            }
            setTimeout(() => {
                restore();
                window._forceSocUpdatePending = false;
            }, 2000);
        })
        .catch(error => {
            restore();
            window._forceSocUpdatePending = false;
            alert(error && error.message ? error.message : 'Das Fahrzeug konnte nicht aufgeweckt werden.');
        });
}

function e3dcActionEndpoint() {
    if (window.E3DC_ACTION_ENDPOINT) return window.E3DC_ACTION_ENDPOINT;
    const entry = (window.location.pathname.split('/').pop() || 'index.php').toLowerCase();
    return entry === 'mobile.php' ? 'mobile.php' : 'index.php';
}

function e3dcActionUrl(query) {
    const q = String(query || '').replace(/^\?/, '');
    return e3dcActionEndpoint() + (q ? '?' + q : '');
}

function e3dcPostAction(query, values = {}, options = {}) {
    const body = new URLSearchParams();
    Object.entries(values || {}).forEach(([key, value]) => {
        body.set(key, String(value));
    });
    body.set('csrf_token', String(window.E3DC_CSRF_TOKEN || ''));
    return fetch(e3dcActionUrl(query), {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRF-Token': String(window.E3DC_CSRF_TOKEN || '')
        },
        signal: options && options.signal ? options.signal : undefined,
        body
    });
}

const E3DC_LIVE_AUTH_RELOAD_KEY = 'e3dc-live-auth-reload-at';
const E3DC_LIVE_AUTH_RELOAD_MIN_GAP_MS = 30000;

function e3dcLiveAuthBlocked() {
    return window.E3DC_LIVE_AUTH_BLOCKED === true;
}

function e3dcClearLiveAuthRecovery() {
    window.E3DC_LIVE_AUTH_BLOCKED = false;
    delete window.E3DC_LIVE_AUTH_RELOAD_ATTEMPTED;
    try {
        sessionStorage.removeItem(E3DC_LIVE_AUTH_RELOAD_KEY);
    } catch (_error) {
        // Gesperrter Session-Storage darf einen erfolgreichen Live-Lesezugriff nicht entwerten.
    }
}

function e3dcFetchLiveJson(url = 'get_live_json.php', options = {}) {
    const token = String(window.E3DC_CSRF_TOKEN || '');
    const body = new URLSearchParams();
    body.set('csrf_token', token);
    return fetch(String(url || 'get_live_json.php'), {
        method: 'POST',
        cache: 'no-store',
        credentials: 'same-origin',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRF-Token': token
        },
        signal: options && options.signal ? options.signal : undefined,
        body
    });
}

async function e3dcReadLiveJsonResponse(response) {
    let payload = null;
    try {
        payload = await response.json();
    } catch (_error) {
        payload = null;
    }
    if (!response.ok) {
        const reason = payload && typeof payload === 'object'
            ? String(payload.error || payload.reason || payload.message || '')
            : '';
        const error = new Error(reason || ('HTTP ' + response.status));
        error.httpStatus = Number(response.status || 0);
        error.payload = payload;
        throw error;
    }
    if (typeof e3dcNoteServerClock === 'function') e3dcNoteServerClock(payload);
    return payload;
}

function e3dcHandleLiveAuthFailure(error) {
    const status = Number(error && error.httpStatus ? error.httpStatus : 0);
    const payload = error && error.payload && typeof error.payload === 'object'
        ? error.payload
        : {};
    const reason = String(payload.error || payload.reason || payload.message || '').trim();
    if (status !== 401 && status !== 403) return false;
    if (reason === 'PIN erforderlich') {
        const alreadyRedirected = window.E3DC_LIVE_AUTH_REDIRECT_ATTEMPTED === true;
        window.E3DC_LIVE_AUTH_BLOCKED = true;
        const loginFormVisible = typeof document !== 'undefined'
            && typeof document.querySelector === 'function'
            && document.querySelector('input[name="action"][value="web_login"]');
        const lockPage = new URL(window.location.href).searchParams.get('seite') === 'lock';
        if (!alreadyRedirected && !loginFormVisible && !lockPage) {
            window.E3DC_LIVE_AUTH_REDIRECT_ATTEMPTED = true;
            window.location.replace(e3dcActionUrl('seite=lock'));
        }
        return true;
    }
    if (reason !== 'CSRF-Token ungültig') return false;

    window.E3DC_LIVE_AUTH_BLOCKED = true;
    if (window.E3DC_LIVE_AUTH_RELOAD_ATTEMPTED === true) return true;
    const now = Date.now();
    let lastReloadAt = 0;
    try {
        lastReloadAt = Number(sessionStorage.getItem(E3DC_LIVE_AUTH_RELOAD_KEY) || 0);
        const reloadDue = !Number.isFinite(lastReloadAt)
            || lastReloadAt <= 0
            || lastReloadAt > now
            || (now - lastReloadAt) >= E3DC_LIVE_AUTH_RELOAD_MIN_GAP_MS;
        if (!reloadDue) return true;
        sessionStorage.setItem(E3DC_LIVE_AUTH_RELOAD_KEY, String(now));
    } catch (_error) {
        // Ohne sessiongebundenen Reload-Beleg nicht automatisch neu laden:
        // so bleibt ein Auth-Fehler auch bei gesperrtem Storage schleifenfrei.
        return true;
    }
    window.E3DC_LIVE_AUTH_RELOAD_ATTEMPTED = true;
    window.location.reload();
    return true;
}

async function e3dcParseJsonResponse(response, context = 'Anfrage') {
    if (!response.ok) {
        const error = new Error(context + ': HTTP ' + response.status);
        error.status = response.status;
        throw error;
    }
    const text = await response.text();
    try {
        return JSON.parse(text);
    } catch (_parseError) {
        const error = new Error(context + ': ungültige JSON-Antwort');
        error.code = 'invalid_response';
        throw error;
    }
}

const E3DC_INSTALLER_UPDATE_POLL_TIMEOUT_MS = 10000;
const E3DC_INSTALLER_UPDATE_START_TIMEOUT_MS = 30000;
let e3dcInstallerUpdatePollTimer = null;
let e3dcInstallerUpdateStartPending = false;
// Docker: der Update-Check meldet, ob Watchtower das Signal entgegennimmt.
let e3dcDockerUpdateContext = null;
const E3DC_DOCKER_UPDATE_OBSERVATION_KEY = 'e3dc-docker-update-observation';
const E3DC_DOCKER_UPDATE_POLL_MS = 10000;
const E3DC_DOCKER_UPDATE_MAX_MS = 25 * 60 * 1000;

function e3dcRenderDockerUpdateStatus(status, startedAt) {
    const summary = document.getElementById('update-status-summary');
    const title = document.getElementById('update-status-title');
    const detail = document.getElementById('update-status-detail');
    const step = document.getElementById('update-status-step');
    const elapsed = document.getElementById('update-status-elapsed');
    const progress = document.getElementById('update-progress-bar');
    if (!summary || !title || !detail || !step || !elapsed || !progress) return;
    title.innerText = status.title || '';
    detail.innerText = status.detail || '';
    step.innerText = status.step || '';
    elapsed.innerText = 'Laufzeit: ' + e3dcFormatInstallerUpdateElapsed(startedAt);
    progress.style.width = Math.max(0, Math.min(100, Number(status.progress) || 0)) + '%';
    progress.classList.toggle('progress-bar-animated', !status.done);
    progress.classList.toggle('progress-bar-striped', !status.done);
    summary.className = 'alert mb-2 ' + (status.alertClass || 'alert-info');
    step.className = 'badge text-nowrap ' + (status.badgeClass || 'bg-info text-dark');
}

function e3dcReadDockerUpdateObservation() {
    try {
        const saved = JSON.parse(sessionStorage.getItem(E3DC_DOCKER_UPDATE_OBSERVATION_KEY));
        if (!saved || !Number.isFinite(saved.startedAt) || typeof saved.fromVersion !== 'string') return null;
        if (saved.startedAt > Date.now() || Date.now() - saved.startedAt >= E3DC_DOCKER_UPDATE_MAX_MS) {
            sessionStorage.removeItem(E3DC_DOCKER_UPDATE_OBSERVATION_KEY);
            return null;
        }
        return saved;
    } catch (_error) {
        return null;
    }
}

function e3dcClearDockerUpdateObservation() {
    try { sessionStorage.removeItem(E3DC_DOCKER_UPDATE_OBSERVATION_KEY); } catch (_error) { /* optional */ }
}

// Nach dem Container-Neustart lädt der Browser die Seite neu; dann wird die
// vorher gemerkte Ausgangsversion mit der jetzt installierten verglichen.
function e3dcResumeDockerUpdate() {
    const saved = e3dcReadDockerUpdateObservation();
    if (!saved) return false;
    e3dcFetchUpdateJsonWithTimeout(e3dcActionUrl('action=installed_version&t=' + Date.now()))
        .then(data => {
            const version = data && typeof data.version === 'string' ? data.version : '';
            if (version && version !== saved.fromVersion) {
                e3dcClearDockerUpdateObservation();
                alert('Docker-Update abgeschlossen: E3DC-Control läuft jetzt in Version ' + version + '.');
            }
        })
        .catch(() => { /* Die nächste Seite prüft erneut. */ });
    return false;
}

function pollDockerImageUpdate(log, spinner, closeBtn, finishBtn, btn, origText, updateStartedAt, fromVersion) {
    if (e3dcInstallerUpdatePollTimer !== null) return;
    const startVersion = typeof fromVersion === 'string' ? fromVersion : '';
    try {
        sessionStorage.setItem(E3DC_DOCKER_UPDATE_OBSERVATION_KEY, JSON.stringify({startedAt: updateStartedAt, fromVersion: startVersion}));
    } catch (_error) { /* Browserspeicher kann gesperrt sein. */ }
    let sawOutage = false;
    let pollInFlight = false;
    const appendLog = text => { if (log) log.innerText += text + '\n'; };
    const finish = status => {
        clearInterval(interval);
        e3dcInstallerUpdatePollTimer = null;
        e3dcRenderDockerUpdateStatus({...status, done: true}, updateStartedAt);
        if (spinner) spinner.className = status.spinnerClass || 'fas fa-check-circle text-success me-2';
        if (closeBtn) closeBtn.style.display = 'block';
        if (finishBtn) { finishBtn.disabled = false; finishBtn.innerText = 'Schließen'; finishBtn.onclick = null; }
        if (btn) { btn.innerHTML = origText; btn.disabled = false; }
    };
    e3dcRenderDockerUpdateStatus({
        title: 'Watchtower lädt das neue Image',
        detail: 'Der Download kann auf Raspberry Pi oder NAS einige Minuten dauern. Die Anlage läuft währenddessen weiter.',
        step: 'Download', progress: 20,
    }, updateStartedAt);
    appendLog('Ausgangsversion: ' + (startVersion || 'unbekannt'));
    const interval = setInterval(() => {
        if (pollInFlight) return;
        if (Date.now() - updateStartedAt >= E3DC_DOCKER_UPDATE_MAX_MS) {
            e3dcClearDockerUpdateObservation();
            appendLog('[HINWEIS] Innerhalb von ' + Math.round(E3DC_DOCKER_UPDATE_MAX_MS / 60000) + ' Minuten wurde keine neue Version aktiv.');
            finish({
                title: 'Keine neue Version aktiv',
                detail: 'Watchtower hat kein neues Image aktiviert. Mögliche Gründe: kein neueres Release, fester E3DC_IMAGE_TAG in .env oder ein langsamer Download. Auf dem Host prüfen: sudo docker logs --tail 50 watchtower',
                step: 'Prüfen', progress: 100, alertClass: 'alert-warning', badgeClass: 'bg-warning text-dark',
                spinnerClass: 'fas fa-info-circle text-warning me-2',
            });
            return;
        }
        pollInFlight = true;
        e3dcFetchUpdateJsonWithTimeout(e3dcActionUrl('action=installed_version&t=' + Date.now()), 8000)
            .then(data => {
                const version = data && typeof data.version === 'string' ? data.version : '';
                if (version && startVersion && version !== startVersion) {
                    e3dcClearDockerUpdateObservation();
                    appendLog('Neue Version aktiv: ' + version + '. Seite wird neu geladen.');
                    finish({
                        title: 'Update abgeschlossen: Version ' + version,
                        detail: 'Der Container wurde mit dem neuen Image erstellt. Die Seite lädt in wenigen Sekunden neu.',
                        step: 'Fertig', progress: 100, alertClass: 'alert-success', badgeClass: 'bg-success',
                    });
                    window.setTimeout(() => window.location.reload(), 4000);
                    return;
                }
                if (sawOutage) {
                    e3dcRenderDockerUpdateStatus({
                        title: 'Container wieder erreichbar',
                        detail: 'Die Version ist unverändert (' + (version || 'unbekannt') + '). Watchtower prüft noch oder es gab kein neues Image.',
                        step: 'Prüfen', progress: 80,
                    }, updateStartedAt);
                } else {
                    e3dcRenderDockerUpdateStatus({
                        title: 'Watchtower lädt das neue Image',
                        detail: 'Der Download kann auf Raspberry Pi oder NAS einige Minuten dauern. Die Anlage läuft währenddessen weiter.',
                        step: 'Download', progress: 20 + Math.min(40, Math.floor((Date.now() - updateStartedAt) / 15000)),
                    }, updateStartedAt);
                }
            })
            .catch(() => {
                if (!sawOutage) appendLog('Weboberfläche nicht erreichbar: Container wird neu erstellt.');
                sawOutage = true;
                e3dcRenderDockerUpdateStatus({
                    title: 'Container wird neu erstellt',
                    detail: 'Watchtower ersetzt den laufenden Container durch das neue Image. Konfiguration und Daten bleiben in den Docker-Volumes erhalten.',
                    step: 'Neustart', progress: 70, alertClass: 'alert-warning', badgeClass: 'bg-warning text-dark',
                }, updateStartedAt);
            })
            .finally(() => { pollInFlight = false; });
    }, E3DC_DOCKER_UPDATE_POLL_MS);
    e3dcInstallerUpdatePollTimer = interval;
}

function e3dcNormalizeSelfUpdateRunId(value) {
    const normalized = (typeof value === 'string') ? value.trim().toLowerCase() : '';
    return /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(normalized)
        ? normalized
        : null;
}

function e3dcFetchUpdateJsonWithTimeout(url, timeoutMs = E3DC_INSTALLER_UPDATE_POLL_TIMEOUT_MS) {
    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    let timeoutId = null;
    const timeoutPromise = new Promise((_resolve, reject) => {
        timeoutId = window.setTimeout(() => {
            if (controller) controller.abort();
            const error = new Error('Statusabfrage überschritt das Zeitlimit');
            error.name = 'AbortError';
            reject(error);
        }, timeoutMs);
    });
    const requestPromise = fetch(url, {
        cache: 'no-store',
        credentials: 'same-origin',
        signal: controller ? controller.signal : undefined
    }).then(response => e3dcParseJsonResponse(response, 'Update-Status'));
    return Promise.race([requestPromise, timeoutPromise])
        .finally(() => {
            if (timeoutId !== null) window.clearTimeout(timeoutId);
        });
}

function e3dcPostUpdateActionWithTimeout(query, values = {}, timeoutMs = E3DC_INSTALLER_UPDATE_START_TIMEOUT_MS) {
    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    let timeoutId = null;
    const timeoutPromise = new Promise((_resolve, reject) => {
        timeoutId = window.setTimeout(() => {
            if (controller) controller.abort();
            const error = new Error('Startantwort überschritt das Zeitlimit');
            error.name = 'AbortError';
            reject(error);
        }, timeoutMs);
    });
    const requestPromise = e3dcPostAction(
        query,
        values,
        controller ? {signal: controller.signal} : {}
    );
    return Promise.race([requestPromise, timeoutPromise])
        .finally(() => {
            if (timeoutId !== null) window.clearTimeout(timeoutId);
        });
}

async function e3dcReadInstallerUpdateBaseline() {
    try {
        const data = await e3dcFetchUpdateJsonWithTimeout(
            e3dcActionUrl('action=poll_self_update&t=' + Date.now())
        );
        e3dcValidateUpdatePoll(data);
        return {
            available: true,
            runId: e3dcNormalizeSelfUpdateRunId(data && data.run_id),
            running: Boolean(data && data.running === true),
        };
    } catch (_error) {
        return {available: false, runId: null, running: false};
    }
}

function e3dcCreateInstallerUpdateRunBinding(baseline, expectedRunId = null) {
    const state = (baseline && typeof baseline === 'object') ? baseline : {};
    const baselineRunId = e3dcNormalizeSelfUpdateRunId(state.runId);
    const expected = e3dcNormalizeSelfUpdateRunId(expectedRunId);
    return {
        baselineAvailable: state.available === true,
        baselineRunId,
        baselineWasRunning: state.running === true,
        expectedRunId: expected,
        boundRunId: null,
    };
}

function e3dcBindInstallerUpdatePoll(data, binding) {
    const state = (binding && typeof binding === 'object') ? binding : {};
    const currentRunId = e3dcNormalizeSelfUpdateRunId(data && data.run_id);
    if (state.boundRunId) {
        return {
            bound: currentRunId === state.boundRunId,
            replaced: Boolean(currentRunId && currentRunId !== state.boundRunId),
            currentRunId,
        };
    }
    if (state.expectedRunId) {
        if (currentRunId === state.expectedRunId) {
            state.boundRunId = currentRunId;
        }
    } else if (state.baselineWasRunning && currentRunId === state.baselineRunId
        && data && data.running === true) {
        state.boundRunId = currentRunId;
    } else if (state.baselineRunId && currentRunId && currentRunId !== state.baselineRunId) {
        state.boundRunId = currentRunId;
    } else if (state.baselineAvailable && !state.baselineRunId && currentRunId
        && data && data.running === true) {
        // Beim ersten Lauf nach Einführung der Laufkennung existiert noch keine
        // Baseline-ID. Die danach atomar veröffentlichte ID ist trotzdem ein
        // eindeutiger Zustandswechsel. Ohne explizite Startantwort wird er erst
        // gebunden, wenn derselbe Folgepoll den Lauf auch aktiv beobachtet.
        state.boundRunId = currentRunId;
    } else if (!state.baselineAvailable && currentRunId && data && data.running === true) {
        state.boundRunId = currentRunId;
    }
    return {
        bound: Boolean(state.boundRunId && currentRunId === state.boundRunId),
        replaced: false,
        currentRunId,
    };
}

// Installer / Diagramm Update Logik
function resetInstallerUpdateBadge() {
    const badge = document.getElementById('update-badge-installer');
    const btn = document.getElementById('btn-update-installer');
    if (badge) {
        badge.style.display = 'none';
        badge.innerText = '!';
    }
    if (btn) {
        btn.classList.remove('btn-info', 'text-dark');
        btn.classList.add('btn-outline-info');
    }
}

function checkInstallerUpdate(force = false) {
    const query = 'action=check_self_update' + (force ? '&force=1&t=' + Date.now() : '');
    e3dcPostAction(query)
    .then(r => e3dcParseJsonResponse(r, 'Web-UI Update-Check'))
    .then(data => {
        const badge = document.getElementById('update-badge-installer');
        const btn = document.getElementById('btn-update-installer');
        const missing = Number(data && data.missing);
        e3dcDockerUpdateContext = data && data.docker === true
            ? {docker: true, watchtower: data.watchtower === true}
            : null;
        if (data.success && Number.isFinite(missing) && missing > 0) {
            if(badge) {
                badge.style.display = 'inline-block';
                badge.innerText = missing;
            }
            if(btn) {
                btn.classList.remove('btn-outline-info');
                btn.classList.add('btn-info', 'text-dark');
            }
        } else {
            resetInstallerUpdateBadge();
        }
    }).catch(e => console.error("Self update check failed", e));
}

// Beim Laden nur informativ prüfen. Der Update-Start ist weder von diesem
// Netzwerkcheck noch von einem Versionsvergleich abhängig.
document.addEventListener('DOMContentLoaded', () => {
    e3dcResumeDockerUpdate();
    if (!e3dcResumeInstallerUpdate()) checkInstallerUpdate(false);
});

async function startInstallerUpdate(btnId = 'btn-update-installer', purpose = 'update') {
    if (e3dcInstallerUpdateStartPending || e3dcInstallerUpdatePollTimer !== null) return;
    e3dcInstallerUpdateStartPending = true;
    try {
        const normalizedPurpose = purpose === 'permissions_repair' ? 'permissions_repair' : 'update';
        const btn = document.getElementById(btnId);
        let origText = '';
        if(btn) {
            origText = btn.innerHTML;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Starte...';
            btn.disabled = true;
        }
        const dockerWatchtower = Boolean(e3dcDockerUpdateContext && e3dcDockerUpdateContext.docker && e3dcDockerUpdateContext.watchtower);
        const dockerWithoutWatchtower = Boolean(e3dcDockerUpdateContext && e3dcDockerUpdateContext.docker && !e3dcDockerUpdateContext.watchtower);
        const question = normalizedPurpose === 'permissions_repair'
            ? "Vollständige Systemreparatur starten?\n\nE3DC-Control erstellt ein geprüftes Backup, gleicht alle Produktdateien mit der veröffentlichten Stable-Version ab, setzt die Rechte neu und startet die Dienste nach dem kurzen Dateiaustausch wieder. Dabei kann dieselbe Version erneut installiert werden."
            : dockerWatchtower
                ? "E3DC-Control auf den veröffentlichten Stable-Stand aktualisieren?\n\nWatchtower lädt das neue Container-Image und erstellt den Container neu. Regelung und Weboberfläche sind dabei einige Minuten nicht erreichbar; Konfiguration und Daten bleiben in den Docker-Volumes erhalten. Gibt es kein neues Image, passiert nichts."
                : "E3DC-Control auf den veröffentlichten Stable-Stand aktualisieren oder die installierte Version reparieren?\n\nDer Updater erstellt zuerst ein Backup und startet die Dienste nach dem kurzen Dateiaustausch neu.";
        // Ohne Watchtower zeigt der Start nur die Host-Befehle; dafür ist keine Sicherheitsfrage nötig.
        if (!dockerWithoutWatchtower && !confirm(question)) {
            if (btn) { btn.innerHTML = origText; btn.disabled = false; }
            return;
        }
        let confirmLocalDrift = false;
        let confirmationToken = '';
        try {
            const response = await e3dcPostUpdateActionWithTimeout(
                'action=check_self_update_drift&t=' + Date.now(),
                {}
            );
            const preflight = await e3dcParseJsonResponse(response, 'Update-Inhaltsprüfung');
            if (preflight && preflight.running === true) {
                if (btn) { btn.innerHTML = origText; btn.disabled = false; }
                alert(preflight.message || 'Ein Systemjob läuft bereits. Bitte warten; Status prüfen mit: systemctl status --no-pager e3dc-web-update.service');
                return;
            }
            if (!preflight || preflight.success !== true) {
                throw new Error((preflight && preflight.message) || 'Lokale Inhalte konnten nicht geprüft werden.');
            }
            const driftItems = Array.isArray(preflight.content_drift) ? preflight.content_drift : [];
            const driftCount = Number(preflight.content_drift_count || 0);
            if (driftCount !== driftItems.length) {
                throw new Error('Die Inhaltsprüfung lieferte keine vollständige Dateiliste.');
            }
            if (preflight.requires_confirmation === true || driftCount > 0) {
                const paths = driftItems.map(item => {
                    const path = String(item && item.path || '');
                    const status = String(item && item.status || '');
                    if (!path) return '';
                    return status === 'unknown_retired_file' || status === 'local_retired_content_changed'
                        ? `${path} (freigegebener Altpfad würde gelöscht)`
                        : path;
                }).filter(Boolean);
                const token = String(preflight.confirmation_token || '').trim().toLowerCase();
                if (!/^[0-9a-f]{64}$/.test(token)) {
                    throw new Error('Die Inhaltsprüfung lieferte keine gültige Dateilistenbindung.');
                }
                const driftQuestion = driftCount > 0
                    ? `${driftCount} lokal geänderte oder kollidierende Produktdatei(en) würden durch den veröffentlichten Stable-Stand ersetzt oder als freigegebener Altpfad gelöscht:\n\n${paths.join('\n')}\n\nUnbekannte Dateien außerhalb dieses Zielumfangs bleiben unberührt. Soll das Update diese exakt genannten Eingriffe trotzdem ausführen?`
                    : 'Die veröffentlichte Altversion dieser Installation konnte nicht sicher als Inhaltsbaseline gebunden werden. Der Updater kann deshalb lokale Änderungen in den bekannten Produktpfaden nicht einzeln abgrenzen.\n\nDas verifizierte Vollbackup bleibt bestehen und unbekannte Dateien außerhalb der Zielprojektion bleiben unberührt. Soll der veröffentlichte Stable-Stand die bekannten Produktpfade trotzdem ersetzen?';
                if (!confirm(driftQuestion)) {
                    if (btn) { btn.innerHTML = origText; btn.disabled = false; }
                    return;
                }
                confirmLocalDrift = true;
                confirmationToken = token;
            }
        } catch (error) {
            const message = 'Update wurde vor Backup und Dienständerung sicher abgebrochen:\n'
                + (error && error.message ? error.message : String(error));
            if (btn) { btn.innerHTML = origText; btn.disabled = false; }
            alert(message);
            return;
        }
        await startInstallerUpdateRun(
            btn,
            origText,
            normalizedPurpose,
            confirmLocalDrift,
            confirmationToken
        );
    } finally {
        e3dcInstallerUpdateStartPending = false;
    }
}

async function startInstallerUpdateRun(
    btn,
    origText,
    purpose = 'update',
    confirmLocalDrift = false,
    confirmationToken = ''
) {
    const isRepair = purpose === 'permissions_repair';
    const operationName = isRepair ? 'Systemreparatur' : 'System Update';
    if(btn) {
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Starte...';
        btn.disabled = true;
    }
    resetInstallerUpdateBadge();

    const modalEl = document.getElementById('updateModal');
    const modal = modalEl && window.bootstrap ? new bootstrap.Modal(modalEl) : null;
    const title = document.getElementById('update-modal-title');
    const log = document.getElementById('update-log');
    const spinner = document.getElementById('update-spinner');
    const closeBtn = document.getElementById('update-close-btn');
    const finishBtn = document.getElementById('update-finish-btn');
    const details = document.getElementById('update-details');
    const updateStartedAt = Date.now();

    if (title) title.innerText = operationName;
    if (log) log.innerText = "Starte " + operationName + "...\n";
    if (details) details.open = false;
    if (spinner) spinner.className = "fas fa-sync fa-spin me-2";
    if (closeBtn) closeBtn.style.display = 'none';
    if (finishBtn) {
        finishBtn.disabled = true;
        finishBtn.innerText = "Schließen";
        finishBtn.onclick = null;
    }
    e3dcRenderInstallerUpdateStatus({logText: "", running: true, purpose}, updateStartedAt);
    if (modal) modal.show();

    const action = isRepair ? 'fix_permissions' : 'run_self_update';
    const baseline = await e3dcReadInstallerUpdateBaseline();
    const pendingObservation = e3dcUpdateObservation(purpose,
        e3dcCreateInstallerUpdateRunBinding(baseline), updateStartedAt, 60 * 60 * 1000);
    try {
        const response = await e3dcPostUpdateActionWithTimeout('action=' + action + '&t=' + Date.now(), {
            reinstall: '0',
            confirm_local_drift: confirmLocalDrift ? '1' : '0',
            confirmation_token: confirmLocalDrift ? confirmationToken : ''
        });
        const data = await e3dcParseJsonResponse(response, operationName + '-Start');
        if (!data || typeof data.success !== 'boolean') {
            throw new Error('Startantwort enthält keine eindeutige Bestätigung.');
        }
        if (data.success === true && data.docker === true && data.watchtower === true) {
            pendingObservation.clear();
            if (log) log.innerText = (data.message || "Update angestoßen.") + "\n";
            if (details) details.open = false;
            pollDockerImageUpdate(log, spinner, closeBtn, finishBtn, btn, origText, updateStartedAt, data.current_version);
        } else if (data.success === true) {
            if (log) log.innerText = (data.message || "Update gestartet.") + "\nWarte auf Log-Ausgabe...\n";
            const runBinding = e3dcCreateInstallerUpdateRunBinding(baseline, data.run_id);
            pollInstallerUpdate(log, spinner, closeBtn, finishBtn, btn, origText, updateStartedAt, purpose, runBinding);
        } else if (data.docker === true) {
            // Der Container führt den Wechsel nicht selbst aus: Host-Befehle
            // oder Watchtower-Hinweis anzeigen, kein Fehlerzustand der Anlage.
            pendingObservation.clear();
            const msg = (data && data.message) || "Docker-Update: bitte die Host-Befehle verwenden.";
            if (log) log.innerText = msg;
            if (spinner) spinner.className = 'fab fa-docker text-info me-2';
            if (closeBtn) closeBtn.style.display = 'block';
            if (finishBtn) finishBtn.disabled = false;
            const watchtowerProblem = data.watchtower === true;
            e3dcRenderDockerUpdateStatus({
                title: watchtowerProblem ? 'Watchtower hat das Signal nicht angenommen' : 'Update auf dem Docker-Host ausführen',
                detail: watchtowerProblem
                    ? 'Die technischen Details nennen die Ursache und die Host-Befehle.'
                    : 'Der Container tauscht sein Image nicht selbst. Die technischen Details zeigen die Befehle und die einmalige Freischaltung von Watchtower für diesen Knopf.',
                step: 'Host', progress: 100, done: true,
                alertClass: watchtowerProblem ? 'alert-warning' : 'alert-info',
                badgeClass: watchtowerProblem ? 'bg-warning text-dark' : 'bg-info text-dark',
            }, updateStartedAt);
            if (details) details.open = true;
            if (!modal) alert(msg);
            if(btn) { btn.innerHTML = origText; btn.disabled = false; }
        } else {
            pendingObservation.clear();
            const msg = "Update konnte nicht gestartet werden:\n" + ((data && data.message) || "Unbekannter Fehler");
            if (log) log.innerText = msg;
            if (spinner) {
                spinner.classList.remove('fa-spin', 'fa-sync');
                spinner.classList.add('fa-times-circle', 'text-danger');
            }
            if (closeBtn) closeBtn.style.display = 'block';
            if (finishBtn) finishBtn.disabled = false;
            e3dcRenderInstallerUpdateStatus({logText: msg, running: false, errorFound: true}, updateStartedAt);
            if (details) details.open = true;
            if (!modal) alert(msg);
            if(btn) { btn.innerHTML = origText; btn.disabled = false; }
            checkInstallerUpdate(true);
        }
    } catch (err) {
        const msg = "Update-Start konnte keine gültige JSON-Antwort lesen:\n" + err.message
                  + "\n\nPrüfe das Update-Protokoll weiter; während des Webdatei-Tauschs kann die Oberfläche kurz HTML liefern.";
        if (log) log.innerText = msg;
        if (!modal) alert(msg);
        if (log) {
            const runBinding = e3dcCreateInstallerUpdateRunBinding(baseline);
            pollInstallerUpdate(log, spinner, closeBtn, finishBtn, btn, origText, updateStartedAt, purpose, runBinding);
        } else if(btn) {
            btn.innerHTML = origText;
            btn.disabled = false;
        }
    }
}

function e3dcFormatInstallerUpdateElapsed(startedAt) {
    const seconds = Math.max(0, Math.floor((Date.now() - startedAt) / 1000));
    const minutes = Math.floor(seconds / 60);
    return minutes + " min " + String(seconds % 60).padStart(2, "0") + " s";
}

function e3dcRenderInstallerUpdateStatus(updateStatus, startedAt) {
    const status = (updateStatus && typeof updateStatus === "object") ? updateStatus : {};
    const logText = (typeof status.logText === "string") ? status.logText : "";
    const summary = document.getElementById('update-status-summary');
    const title = document.getElementById('update-status-title');
    const detail = document.getElementById('update-status-detail');
    const step = document.getElementById('update-status-step');
    const elapsed = document.getElementById('update-status-elapsed');
    const progress = document.getElementById('update-progress-bar');
    const details = document.getElementById('update-details');
    if (!summary || !title || !detail || !step || !elapsed || !progress) return;
    const operationName = status.purpose === 'permissions_repair' ? 'Systemreparatur' : 'Update';

    const phase = e3dcUpdatePhase(logText);
    let titleText = phase.title;
    let detailText = phase.detail;
    let stepText = phase.step;
    let progressWidth = phase.progress;
    let alertClass = phase.warning ? 'alert-warning' : 'alert-info';
    let badgeClass = phase.warning ? 'bg-warning text-dark' : 'bg-info text-dark';
    if (status.successFound) {
        titleText = operationName + " abgeschlossen";
        detailText = "Regelung, Weboberfläche und Rückfallweg wurden bestätigt.";
        stepText = "Fertig";
        progressWidth = 100;
        alertClass = "alert-success";
        badgeClass = "bg-success";
    } else if (status.abortedFound) {
        titleText = operationName + " wurde beendet";
        detailText = "Die technischen Details nennen den bestätigten Systemzustand und den nächsten Schritt.";
        stepText = "Beendet";
        progressWidth = 100;
        alertClass = "alert-secondary";
        badgeClass = "bg-secondary";
        if (details) details.open = true;
    } else if (status.executionEndedUnexpectedly) {
        titleText = operationName + " unerwartet beendet";
        detailText = "Anlagen- und Updatezustand müssen anhand von Protokoll, Backup oder Rollback und Abschlussprüfung geklärt werden.";
        stepText = "Prüfen";
        alertClass = "alert-danger";
        badgeClass = "bg-danger";
        if (details) details.open = true;
    } else if (status.errorFound || status.exitFailed || status.completionFailed) {
        titleText = operationName + " benötigt Aufmerksamkeit";
        detailText = "Die technischen Details nennen Ursache, Systemzustand und Lösung.";
        stepText = "Fehler";
        alertClass = "alert-danger";
        badgeClass = "bg-danger";
        if (details) details.open = true;
    }

    if (status.observationWarning || status.runBindingPending) {
        const warning = status.observationWarning || {
            title: 'Warte auf den zugehörigen Auftragsstatus',
            detail: 'Der aktuelle Auftragszustand ist noch nicht bestätigt. Der Status wird automatisch erneut abgefragt.',
        };
        titleText = warning.title;
        detailText = warning.detail + (logText && !status.runBindingPending ? ' Letzter bestätigter Schritt: ' + phase.title + '.' : '');
        alertClass = 'alert-warning';
        badgeClass = 'bg-warning text-dark';
    }

    summary.className = "alert " + alertClass + " mb-2";
    title.textContent = titleText;
    detail.textContent = detailText;
    step.className = "badge " + badgeClass + " text-nowrap";
    step.textContent = stepText;
    elapsed.textContent = "Seit Auftrag: " + e3dcFormatInstallerUpdateElapsed(startedAt);
    progress.setAttribute("aria-valuetext", stepText + " – Phasenanzeige, keine Restzeitprognose");
    progress.style.width = progressWidth + "%";
    progress.classList.toggle("progress-bar-animated", !status.observationWarning && !status.runBindingPending && !status.successFound && !status.errorFound && !status.exitFailed && !status.completionFailed && !status.abortedFound);
}

function e3dcClassifyInstallerUpdatePoll(data) {
    const payload = (data && typeof data === "object") ? data : {};
    const logText = (typeof payload.log === "string") ? payload.log : "";
    const running = payload.running === true;
    const rawStatus = (typeof payload.raw === "string")
        ? payload.raw
        : ((typeof payload.raw_status === "string") ? payload.raw_status : "");
    const normalizedRawStatus = rawStatus.trim().toLowerCase();
    const phase = (typeof payload.phase === "string") ? payload.phase.toLowerCase() : "unknown";
    const runtimeStatus = (typeof payload.status === "string") ? payload.status.toLowerCase() : "unknown";
    const reason = (typeof payload.reason === "string") ? payload.reason : "";
    const legacyExecutionLogEvidence = /(?:\[INFO\]\s+Update-Dispatcher-Vertrag:|E3DC-Control Update-Bootstrap|(?:^|\r?\n)\[[1-4]\/4\]\s)/i.test(logText);
    const executionPhaseObserved = phase === "executing" ||
                                   runtimeStatus === "executing" ||
                                   normalizedRawStatus === "executing" ||
                                   legacyExecutionLogEvidence;
    const releaseCompletionFound = /(?:^|\r?\n)\[OK\]\s+Update abgeschlossen\.\s*(?:\r?\n)+Version:\s*v?\d+\.\d+\.\d+[A-Za-z0-9._-]*/i.test(logText);
    const successMarkerFound = releaseCompletionFound ||
                               logText.includes("Update erfolgreich abgeschlossen") ||
                               logText.includes("Update abgeschlossen") ||
                               /\[OK\]\s+self-update auf [0-9a-f]{40} abgeschlossen\./i.test(logText) ||
                               logText.includes("Du bist auf dem neuesten Stand");
    const observedExitCode = Number.isInteger(payload.exit_code) ? payload.exit_code : null;
    const exitCode = running ? null : observedExitCode;
    const exitKnown = exitCode !== null;
    const exitOk = exitKnown && exitCode === 0;
    const exitFailed = exitKnown && exitCode !== 0;
    const completionSucceeded = payload.completion === "success";
    const completionFailed = !running && payload.completion === "failed";
    const startFailed = !running &&
                        !executionPhaseObserved &&
                        (phase === "start_failed" || runtimeStatus === "start_failed" || normalizedRawStatus.startsWith("start_failed:"));
    const startConfirmationPending = !running &&
                                     !exitKnown &&
                                     !startFailed &&
                                     !executionPhaseObserved &&
                                     (phase === "launching" || runtimeStatus === "launching" || normalizedRawStatus === "launching" ||
                                      phase === "running" || runtimeStatus === "running" || normalizedRawStatus === "running");
    const launchPending = startConfirmationPending;
    const abortedFound = !running && logText.includes("Vorgang abgebrochen");
    const errorFound = !running && (startFailed || /(traceback|exception|critical|fatal|permission denied|REPAIR_REQUIRED|\[!\]\s+(?:self-update|web-update) fehlgeschlagen|self-update fehlgeschlagen:|web-update kann nicht starten|konnte update-prozess nicht starten)/i.test(logText));
    const successFound = !running &&
                         !exitFailed &&
                         !completionFailed &&
                         !errorFound &&
                         (exitOk ||
                          (!running && completionSucceeded) ||
                          (!running && !exitKnown && successMarkerFound));
    const executionConfirmationLost = !running &&
                                      executionPhaseObserved &&
                                      !exitKnown &&
                                      !completionSucceeded &&
                                      !completionFailed &&
                                      !abortedFound &&
                                      !errorFound &&
                                      !successMarkerFound;

    return {
        logText,
        running,
        rawStatus,
        phase,
        runtimeStatus,
        reason,
        legacyExecutionLogEvidence,
        exitCode,
        exitKnown,
        exitFailed,
        completionFailed,
        startFailed,
        startConfirmationPending,
        launchPending,
        executionPhaseObserved,
        executionConfirmationLost,
        executionEndedUnexpectedly: false,
        abortedFound,
        errorFound,
        successFound,
    };
}

function e3dcInstallerUpdateStartFailureMessage(updateStatus) {
    const status = (updateStatus && typeof updateStatus === "object") ? updateStatus : {};
    const reason = (typeof status.reason === "string") ? status.reason : "";
    const reasonText = {
        systemd_run_failed: "Der Systemdienst konnte den Updatejob nicht anlegen.",
        worker_exit_before_ack: "Die Startbestätigung des Update-Workers ging verloren; es läuft kein bestätigter Updateprozess.",
        worker_exec_failed: "Der Systemdienst konnte den Update-Worker nicht erfolgreich ausführen.",
        worker_start_timeout: "Der Update-Worker hat seinen Start nicht innerhalb der Schutzzeit bestätigt.",
        worker_pid_invalid: "Der Update-Worker hat keine gültige Prozesskennung bestätigt.",
        worker_ack_write_failed: "Die bestätigte Prozesskennung konnte nicht sicher rückbestätigt werden.",
        launcher_ack_timeout: "Der Update-Worker erhielt keine sichere Startfreigabe vom Dispatcher.",
        worker_exit_before_execution: "Der Update-Worker endete, bevor er den Beginn der Update-Ausführung bestätigt hat.",
        worker_execution_timeout: "Der Update-Worker hat den Beginn der Update-Ausführung nicht innerhalb der Schutzzeit bestätigt.",
        worker_start_failed: "Der Update-Worker hat einen Startfehler gemeldet.",
    }[reason] || "Der Update-Worker hat seinen Start nicht bestätigt.";
    return "Systemjob nicht gestartet, Anlage unverändert. " + reasonText
        + " Die Seite neu laden und das Update einmal erneut starten. "
        + "Falls der Start erneut scheitert, in der Installationszentrale „Rechte prüfen“ ausführen "
        + "und dem dort angezeigten Reparaturweg folgen.";
}

function e3dcInstallerUpdateExecutionEndedMessage() {
    return "Update-Ausführung unerwartet beendet. "
        + "Den Anlagen- und Updatezustand anhand des Update-Protokolls prüfen, "
        + "des Backups beziehungsweise Rollbacks und der Abschlussprüfung. "
        + "Das Update erst nach der Prüfung erneut starten.";
}

function e3dcAdvanceInstallerUpdateExecutionGrace(updateStatus, previousPolls, maxGracePolls) {
    const status = (updateStatus && typeof updateStatus === "object") ? updateStatus : {};
    const currentPolls = Number.isInteger(previousPolls) && previousPolls > 0 ? previousPolls : 0;
    const graceLimit = Number.isInteger(maxGracePolls) && maxGracePolls > 0 ? maxGracePolls : 6;
    if (!status.executionConfirmationLost) {
        return {status, polls: 0, waiting: false};
    }
    const polls = currentPolls + 1;
    if (polls <= graceLimit) {
        return {status, polls, waiting: true};
    }
    return {
        status: {
            ...status,
            completionFailed: true,
            startFailed: false,
            startConfirmationPending: false,
            launchPending: false,
            executionConfirmationLost: false,
            executionEndedUnexpectedly: true,
            errorFound: true,
            successFound: false,
        },
        polls,
        waiting: false,
    };
}

function e3dcAdvanceInstallerUpdateLaunchGrace(updateStatus, previousPolls, maxGracePolls) {
    const status = (updateStatus && typeof updateStatus === "object") ? updateStatus : {};
    const currentPolls = Number.isInteger(previousPolls) && previousPolls > 0 ? previousPolls : 0;
    const graceLimit = Number.isInteger(maxGracePolls) && maxGracePolls > 0 ? maxGracePolls : 15;
    if (!status.startConfirmationPending && !status.launchPending) {
        return {status, polls: 0, waiting: false};
    }
    const polls = currentPolls + 1;
    if (polls <= graceLimit) {
        return {status, polls, waiting: true};
    }
    const runningConfirmationLost = status.phase === "running" ||
                                    status.runtimeStatus === "running" ||
                                    status.rawStatus === "running";
    return {
        status: {
            ...status,
            phase: "start_failed",
            runtimeStatus: "start_failed",
            reason: status.reason || (runningConfirmationLost ? "worker_exit_before_ack" : "worker_start_timeout"),
            completionFailed: true,
            startFailed: true,
            startConfirmationPending: false,
            launchPending: false,
            errorFound: true,
            successFound: false,
        },
        polls,
        waiting: false,
    };
}

function pollInstallerUpdate(log, spinner, closeBtn, finishBtn, btn, origText, updateStartedAt = Date.now(), purpose = 'update', runBinding = null, maxPollDurationMs = 60 * 60 * 1000) {
    if (e3dcInstallerUpdatePollTimer !== null) return;
    let launchingPolls = 0;
    let executingStoppedPolls = 0;
    let lastUpdateStatus = {logText: "", running: true, purpose};
    let pollInFlight = false;
    const maxLaunchingGracePolls = 15;
    const maxExecutingStoppedGracePolls = 6;
    const binding = runBinding || e3dcCreateInstallerUpdateRunBinding({available: false});
    const observation = e3dcUpdateObservation(purpose, binding, updateStartedAt, maxPollDurationMs);
    let stopped = false;
    const stopPolling = () => {
        stopped = true;
        clearInterval(interval);
        e3dcInstallerUpdatePollTimer = null;
        observation.clear();
    };
    const stopObservation = message => {
        stopPolling();
        e3dcRenderInstallerUpdateStatus({...lastUpdateStatus, observationWarning: {
            title: 'Statusbeobachtung beendet', detail: message,
        }}, updateStartedAt);
        if (log) log.innerText += '\n\n[HINWEIS] ' + message;
        if (spinner) spinner.className = 'fas fa-info-circle text-warning me-2';
        if (closeBtn) closeBtn.style.display = 'block';
        if (finishBtn) { finishBtn.disabled = false; finishBtn.innerText = 'Schließen'; finishBtn.onclick = null; }
        if (btn) { btn.innerHTML = origText; btn.disabled = false; }
    };
    const timeoutMessage = 'Die Statusbeobachtung endet nach ' + Math.round(maxPollDurationMs / 60000)
        + ' Minuten. Der aktuelle Auftragszustand ist nicht bestätigt. Der Auftrag kann weiterlaufen. Das Update-Protokoll prüfen.';
    const interval = setInterval(() => {
        if (stopped) return;
        if (observation.expired()) { stopObservation(timeoutMessage); return; }
        if (pollInFlight || !observation.ready()) return;
        pollInFlight = true;
        e3dcFetchUpdateJsonWithTimeout(e3dcActionUrl('action=poll_self_update&t=' + Date.now()))
            .then(data => {
                if (stopped) return;
                if (observation.expired()) { stopObservation(timeoutMessage); return; }
                e3dcValidateUpdatePoll(data);
                const runState = e3dcBindInstallerUpdatePoll(data, binding);
                if (runState.replaced) {
                    stopObservation('Der Status gehört inzwischen zu einem anderen Auftrag. Der ursprüngliche Auftrag bleibt unbestätigt. Das Update-Protokoll prüfen.');
                    return;
                }
                if (!runState.bound) {
                    launchingPolls = 0;
                    executingStoppedPolls = 0;
                    const message = 'Für diesen Auftrag liegt noch kein eindeutig zugeordneter Status vor. '
                        + 'Ein alter Abschluss wird nicht übernommen; der Status wird erneut abgefragt.';
                    e3dcRenderInstallerUpdateStatus({...lastUpdateStatus, observationWarning: {
                        title: 'Warte auf den zugehörigen Auftragsstatus', detail: message,
                    }}, updateStartedAt);
                    if (log) log.innerText = lastUpdateStatus.logText + '\n\n[STATUS] ' + message;
                    return;
                }
                observation.accept();
                let updateStatus = e3dcClassifyInstallerUpdatePoll(data);
                updateStatus.purpose = purpose;
                const launchGrace = e3dcAdvanceInstallerUpdateLaunchGrace(
                    updateStatus,
                    launchingPolls,
                    maxLaunchingGracePolls
                );
                updateStatus = launchGrace.status;
                launchingPolls = launchGrace.polls;
                if (launchGrace.waiting) {
                    lastUpdateStatus = updateStatus;
                    e3dcRenderInstallerUpdateStatus(updateStatus, updateStartedAt);
                    if (log && updateStatus.logText) {
                        log.innerText = updateStatus.logText;
                        if (launchingPolls === 1) {
                            log.innerText += "\n\n[INFO] Systemjob wird gestartet; warte auf die Prozessbestätigung...";
                        }
                        log.scrollTop = log.scrollHeight;
                    }
                    executingStoppedPolls = 0;
                    return;
                }
                const executionGrace = e3dcAdvanceInstallerUpdateExecutionGrace(
                    updateStatus,
                    executingStoppedPolls,
                    maxExecutingStoppedGracePolls
                );
                updateStatus = executionGrace.status;
                executingStoppedPolls = executionGrace.polls;
                if (executionGrace.waiting) {
                    lastUpdateStatus = updateStatus;
                    e3dcRenderInstallerUpdateStatus(updateStatus, updateStartedAt);
                    if (log) {
                        if (updateStatus.logText) {
                            log.innerText = updateStatus.logText;
                        }
                        if (executingStoppedPolls === 1) {
                            log.innerText += "\n\n[INFO] Update-Ausführung nicht mehr als laufender Prozess bestätigt; warte kurz auf Abschlussstatus und letzte Logzeilen...";
                        }
                        log.scrollTop = log.scrollHeight;
                    }
                    return;
                }
                const {
                    logText,
                    running,
                    exitCode,
                    exitKnown,
                    exitFailed,
                    completionFailed,
                    startFailed,
                    executionEndedUnexpectedly,
                    abortedFound,
                    errorFound,
                    successFound,
                } = updateStatus;
                lastUpdateStatus = updateStatus;
                e3dcRenderInstallerUpdateStatus(updateStatus, updateStartedAt);
                if (log && logText) {
                    log.innerText = logText;
                    log.scrollTop = log.scrollHeight;
                }

                if (!running && !successFound && !exitKnown && !completionFailed && !abortedFound && !errorFound) {
                    e3dcRenderInstallerUpdateStatus({...updateStatus, observationWarning: {
                        title: 'Abschluss noch nicht bestätigt',
                        detail: 'Es liegt noch kein bestätigtes Endergebnis vor. Der Status wird automatisch erneut abgefragt.',
                    }}, updateStartedAt);
                    return;
                }

                if (!running || successFound || exitKnown || completionFailed || abortedFound || errorFound) {
                    stopPolling();
                    const ok = successFound && !exitFailed && !completionFailed && !errorFound;
                    if (spinner) {
                        spinner.classList.remove('fa-spin', 'fa-sync');
                        if (abortedFound && !ok) {
                            spinner.classList.add('fa-info-circle', 'text-info');
                        } else {
                            spinner.classList.add(ok ? 'fa-check-circle' : 'fa-times-circle', ok ? 'text-success' : 'text-danger');
                        }
                    }
                    if (log && !ok) {
                        if (executionEndedUnexpectedly) {
                            const executionEndedMessage = e3dcInstallerUpdateExecutionEndedMessage();
                            if (!log.innerText.includes(executionEndedMessage)) {
                                log.innerText += "\n\n[FEHLER] " + executionEndedMessage;
                            }
                        } else if (startFailed) {
                            const startFailureMessage = e3dcInstallerUpdateStartFailureMessage(updateStatus);
                            if (!log.innerText.includes(startFailureMessage)) {
                                log.innerText += "\n\n[FEHLER] " + startFailureMessage;
                            }
                        } else if (abortedFound) {
                            log.innerText += "\n\n[INFO] System Update wurde abgebrochen.";
                        } else if (exitFailed) {
                            log.innerText += "\n\n[FEHLER] System Update beendet mit Exitcode " + exitCode + ".";
                        } else {
                            log.innerText += "\n\n[FEHLER] System Update beendet, aber ohne eindeutige Erfolgsmeldung.";
                        }
                    }
                    if (closeBtn) closeBtn.style.display = 'block';
                    if (finishBtn) {
                        finishBtn.disabled = false;
                        finishBtn.innerText = ok ? "Neu laden" : "Schließen";
                        finishBtn.onclick = ok ? () => location.reload() : null;
                    }
                    if(btn) { btn.innerHTML = origText; btn.disabled = false; }
                    checkInstallerUpdate(true);
                }
            })
            .catch(err => {
                if (stopped) return;
                if (observation.expired()) { stopObservation(timeoutMessage); return; }
                const warning = observation.fail(err);
                e3dcRenderInstallerUpdateStatus({...lastUpdateStatus, observationWarning: warning}, updateStartedAt);
                if (log) log.innerText = lastUpdateStatus.logText + '\n\n[STATUS] ' + warning.title + '. ' + warning.detail;
            })
            .finally(() => {
                pollInFlight = false;
            });
    }, 1000);
    e3dcInstallerUpdatePollTimer = interval;
}

// Gemeinsame Update-Logik
function startSystemUpdate(btnId = null) {
    return startInstallerUpdate(btnId || 'btn-update-installer');
}

function pollUpdate(log, spinner, closeBtn, finishBtn) {
    // Ältere Aufrufer beobachten denselben kanonischen Auftrag mit ihrer bisherigen Gesamtgrenze.
    const saved = e3dcReadUpdateObservation('update', 6 * 60 * 1000);
    return pollInstallerUpdate(log, spinner, closeBtn, finishBtn, null, '',
        saved ? saved.startedAt : Date.now(), 'update', saved ? saved.binding : null, 6 * 60 * 1000);
}

function e3dcResumeInstallerUpdate() {
    if (e3dcInstallerUpdatePollTimer !== null) return true;
    let purpose = 'update';
    let saved = e3dcReadUpdateObservation(purpose, 60 * 60 * 1000);
    if (!saved) {
        purpose = 'permissions_repair';
        saved = e3dcReadUpdateObservation(purpose, 60 * 60 * 1000);
    }
    if (!saved) return false;
    const log = document.getElementById('update-log');
    if (!log) return false;
    const spinner = document.getElementById('update-spinner');
    const closeBtn = document.getElementById('update-close-btn');
    const finishBtn = document.getElementById('update-finish-btn');
    const btn = document.getElementById('btn-update-installer');
    const origText = btn ? btn.innerHTML : '';
    const title = document.getElementById('update-modal-title');
    if (title) title.innerText = purpose === 'permissions_repair' ? 'Systemreparatur' : 'System Update';
    log.innerText = 'Der gespeicherte Auftrag wird erneut abgefragt. Warte auf den zugehörigen Status...';
    if (spinner) spinner.className = 'fas fa-sync fa-spin me-2';
    if (closeBtn) closeBtn.style.display = 'none';
    if (finishBtn) { finishBtn.disabled = true; finishBtn.innerText = 'Schließen'; finishBtn.onclick = null; }
    if (btn) btn.disabled = true;
    e3dcRenderInstallerUpdateStatus({purpose, runBindingPending: true}, saved.startedAt);
    const modal = document.getElementById('updateModal');
    if (modal && window.bootstrap) bootstrap.Modal.getOrCreateInstance(modal).show();
    pollInstallerUpdate(log, spinner, closeBtn, finishBtn, btn, origText,
        saved.startedAt, purpose, saved.binding, saved.maxDurationMs);
    return true;
}

let releaseRollbackState = null;

function selectedReleaseRollback() {
    const select = document.getElementById('rollback-release-select');
    if (!releaseRollbackState || !select) return null;
    return (releaseRollbackState.releases || []).find(r => r.tag === select.value) || null;
}

function updateReleaseRollbackPreview() {
    const release = selectedReleaseRollback();
    const warning = document.getElementById('rollback-warning');
    const preview = document.getElementById('rollback-command-preview');
    const runLog = document.getElementById('rollback-run-log');
    const copyBtn = document.getElementById('rollback-copy-btn');
    if (!releaseRollbackState || !release || !warning || !preview || !copyBtn) return;

    if (runLog) {
        runLog.style.display = 'none';
        runLog.innerText = '';
    }

    if (releaseRollbackState.docker) {
        warning.className = 'alert alert-info py-2 small mb-3';
        warning.innerText = 'Docker-Rückfall wird bewusst nicht im Container ausgeführt. Bitte diese Befehle auf dem Docker-Host ausführen.';
        preview.innerText = release.docker_commands || '';
        copyBtn.style.display = 'inline-block';
    } else {
        warning.className = 'alert alert-warning py-2 small mb-3';
        warning.innerText = 'Für einen Bare-Metal-Rückfall das geprüfte Backup über die administrative Konsole wiederherstellen.';
        preview.innerText = release.bare_metal_summary || '';
        copyBtn.style.display = 'none';
    }
}

function openReleaseRollback() {
    const modalEl = document.getElementById('releaseRollbackModal');
    const select = document.getElementById('rollback-release-select');
    const warning = document.getElementById('rollback-warning');
    const preview = document.getElementById('rollback-command-preview');
    const currentBadge = document.getElementById('rollback-current-version');
    const stableBadge = document.getElementById('rollback-stable-version');
    const envBadge = document.getElementById('rollback-environment');
    if (!modalEl || !select || !warning || !preview) return;

    warning.className = 'alert alert-warning py-2 small mb-3';
    warning.innerText = 'Release-Liste wird geladen...';
    preview.innerText = 'Lade...';
    select.innerHTML = '';

    fetch('index.php?action=release_rollback_options&t=' + Date.now())
        .then(r => r.json())
        .then(data => {
            if (!data || !data.success) throw new Error((data && data.message) || 'Release-Liste konnte nicht gelesen werden');
            releaseRollbackState = data;
            if (currentBadge) currentBadge.innerText = 'Aktuell: ' + (data.current_version ? 'v' + String(data.current_version).replace(/^v/, '') : '--');
            if (stableBadge) stableBadge.innerText = 'Stable: ' + (data.stable_release || '--');
            if (envBadge) envBadge.innerText = data.docker ? 'Docker: Host-Befehle' : 'Bare Metal: Wiederherstellungshinweise';
            (data.releases || []).forEach(release => {
                const opt = document.createElement('option');
                opt.value = release.tag;
                opt.textContent = `${release.label || release.tag}${release.current ? ' (installiert)' : ''}${release.stable ? ' [Stable]' : ''}`;
                select.appendChild(opt);
            });
            if (!select.options.length) {
                if (envBadge && !data.docker) envBadge.innerText = 'Bare Metal: kein Programm-Rückfall';
                warning.innerText = data.empty_message || 'Keine validierte Rückfallversion hinterlegt.';
                preview.innerText = '';
                select.disabled = true;
                const copyBtn = document.getElementById('rollback-copy-btn');
                if (copyBtn) copyBtn.style.display = 'none';
                return;
            }
            select.disabled = false;
            select.onchange = updateReleaseRollbackPreview;
            updateReleaseRollbackPreview();
        })
        .catch(err => {
            warning.className = 'alert alert-danger py-2 small mb-3';
            warning.innerText = 'Fehler: ' + err.message;
            preview.innerText = '';
        });

    new bootstrap.Modal(modalEl).show();
}

function setReleaseRollbackCopyFeedback(message, success) {
    const button = document.getElementById('rollback-copy-btn');
    if (!button) return;
    if (!button.dataset.originalHtml) button.dataset.originalHtml = button.innerHTML;
    if (!button.dataset.originalClass) button.dataset.originalClass = button.className;
    if (button._copyFeedbackTimer) clearTimeout(button._copyFeedbackTimer);
    button.innerHTML = '<i class="fas ' + (success ? 'fa-check' : 'fa-exclamation-triangle') + ' me-2"></i>' + message;
    button.className = button.dataset.originalClass + (success ? ' text-success' : ' text-danger');
    button._copyFeedbackTimer = setTimeout(() => {
        button.innerHTML = button.dataset.originalHtml;
        button.className = button.dataset.originalClass;
    }, 2500);
}

async function copyReleaseRollbackCommands() {
    const preview = document.getElementById('rollback-command-preview');
    const text = preview ? preview.innerText.trim() : '';
    if (!text) {
        setReleaseRollbackCopyFeedback('Keine Befehle', false);
        return;
    }

    try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(text);
        } else {
            const helper = document.createElement('textarea');
            helper.value = text;
            helper.setAttribute('readonly', '');
            helper.style.position = 'fixed';
            helper.style.opacity = '0';
            document.body.appendChild(helper);
            let copied = false;
            try {
                helper.select();
                copied = typeof document.execCommand === 'function' && document.execCommand('copy');
            } finally {
                helper.remove();
            }
            if (!copied) throw new Error('Zwischenablage nicht verfügbar.');
        }
        setReleaseRollbackCopyFeedback('Kopiert', true);
    } catch (error) {
        setReleaseRollbackCopyFeedback('Kopieren fehlgeschlagen', false);
    }
}

function startReleaseRollback() {
    const release = selectedReleaseRollback();
    const log = document.getElementById('rollback-run-log');
    const preview = document.getElementById('rollback-command-preview');
    const runBtn = document.getElementById('rollback-run-btn');
    if (!release || !log || !runBtn || (releaseRollbackState && releaseRollbackState.docker)) return;

    const msg = `Rückfall auf ${release.tag} wirklich starten?\n\nDabei wird vorher ein Backup erstellt, danach werden Dienste gestoppt, der Release-Tag ausgecheckt und ein Gesundheitstest ausgeführt.`;
    if (!confirm(msg)) return;

    runBtn.disabled = true;
    if (preview) preview.style.display = 'none';
    log.style.display = 'block';
    log.innerText = 'Starte Release-Rückfall...\n';

    e3dcPostAction('action=run_release_rollback&mode=start&t=' + Date.now(), {
        confirm: '1',
        tag: release.tag
    })
        .then(r => e3dcParseJsonResponse(r, 'Release-Rückfall-Start'))
        .then(data => {
            if (data.status === 'started' || data.status === 'running') {
                pollReleaseRollback(log, runBtn);
            } else {
                log.innerText += '\nFehler: ' + (data.message || 'Unbekannter Fehler');
                runBtn.disabled = false;
            }
        })
        .catch(err => {
            log.innerText += '\nNetzwerkfehler: ' + err;
            runBtn.disabled = false;
        });
}

function pollReleaseRollback(log, runBtn) {
    const interval = setInterval(() => {
        fetch('index.php?action=run_release_rollback&mode=poll&t=' + Date.now())
            .then(r => r.json())
            .then(data => {
                if (typeof data.log === 'string') log.innerText = data.log;
                log.parentElement.scrollTop = log.parentElement.scrollHeight;
                const logText = data.log || '';
                const done = logText.includes('Release-Rückfall auf') || logText.includes('Update abgeschlossen');
                if (!data.running || done) {
                    clearInterval(interval);
                    log.innerText += '\n\nVorgang beendet.';
                    if (runBtn) {
                        runBtn.disabled = false;
                        runBtn.innerText = 'Erneut starten';
                    }
                }
            })
            .catch(() => {});
    }, 1000);
}

/**
 * DASHBOARD & CHART LOGIC (Moved from index.php)
 */

let themeSaveFeedbackTimer = null;

function showThemeSaveFeedback(message, success) {
    const status = document.getElementById('theme-save-status');
    if (!status) return;
    if (themeSaveFeedbackTimer) clearTimeout(themeSaveFeedbackTimer);
    status.textContent = message;
    status.className = 'small ms-1 ' + (success ? 'text-success' : 'text-danger');
    status.hidden = false;
    themeSaveFeedbackTimer = setTimeout(() => {
        status.textContent = '';
        status.hidden = true;
    }, 3000);
}

function applyDarkModeTheme(darkMode, icon = null) {
    const theme = darkMode ? 'dark' : 'light';
    const html = document.documentElement;
    const body = document.body;
    const targetIcon = icon || document.getElementById('darkmode-icon') || document.getElementById('mobile-darkmode-icon');

    html.setAttribute('data-bs-theme', theme);
    html.setAttribute('data-theme', theme);
    if (body) {
        body.setAttribute('data-bs-theme', theme);
        body.setAttribute('data-theme', theme);
    }
    if (targetIcon) {
        const tone = targetIcon.classList && targetIcon.classList.contains('text-secondary') ? 'text-secondary' : 'text-warning';
        targetIcon.className = (darkMode ? 'fas fa-sun ' : 'fas fa-moon ') + tone;
    }
}

function notifyThemeChanged() {
    window.dispatchEvent(new CustomEvent('themeChanged'));
    const body = document.body;
    if (body && body.classList.contains('mode-mobile')) {
        const page = window.E3DC_PAGE || '';
        if ((page === 'live' || page === 'hybrid') && typeof updateDiagram === 'function') updateDiagram();
        else if (page === 'forecast' && typeof updateForecast === 'function') updateForecast();
        else if (page === 'history' && typeof window.triggerHistoryUpdate === 'function') window.triggerHistoryUpdate();
    } else if (typeof refreshData === 'function') {
        refreshData(false);
    }
}

function toggleDarkMode(el) {
    if (typeof DARK_MODE === 'undefined') return;
    const previousDarkMode = DARK_MODE;
    DARK_MODE = !DARK_MODE;
    const icon = el || document.getElementById('darkmode-icon') || document.getElementById('mobile-darkmode-icon');
    applyDarkModeTheme(DARK_MODE, icon);
    try { localStorage.setItem('theme', DARK_MODE ? 'dark' : 'light'); } catch (e) {}

    const saveRequest = e3dcPostAction('', {
        action: 'save_setting',
        key: 'darkmode',
        value: DARK_MODE ? '1' : '0'
    })
        .then(async response => {
            if (!response.ok) throw new Error('HTTP ' + response.status);
            const result = await response.text();
            if (result.trim() !== 'ok') throw new Error('Einstellung wurde nicht bestätigt.');
            showThemeSaveFeedback('Gespeichert', true);
        })
        .catch(() => {
            DARK_MODE = previousDarkMode;
            applyDarkModeTheme(DARK_MODE, icon);
            try { localStorage.setItem('theme', DARK_MODE ? 'dark' : 'light'); } catch (e) {}
            showThemeSaveFeedback('Nicht gespeichert – zurückgesetzt', false);
            notifyThemeChanged();
        });

    void saveRequest;
    setTimeout(notifyThemeChanged, 100);
}

function toggleForecast(el) {
    if (typeof SHOW_FORECAST === 'undefined') return;
    const previousShowForecast = SHOW_FORECAST;
    SHOW_FORECAST = !SHOW_FORECAST;

    const applyForecastIcon = () => {
        if (!el || !el.classList) return;
        el.classList.toggle('fa-eye', SHOW_FORECAST);
        el.classList.toggle('fa-eye-slash', !SHOW_FORECAST);
    };
    applyForecastIcon();

    const saveRequest = e3dcPostAction('', {
        action: 'save_setting',
        key: 'show_forecast',
        value: SHOW_FORECAST ? '1' : '0'
    })
        .then(async response => {
            if (!response.ok) throw new Error('HTTP ' + response.status);
            const result = await response.text();
            if (result.trim() !== 'ok') throw new Error('Einstellung wurde nicht bestätigt.');
            showThemeSaveFeedback('Prognose gespeichert', true);
            if (typeof fetchData === 'function') fetchData();
        })
        .catch(() => {
            SHOW_FORECAST = previousShowForecast;
            applyForecastIcon();
            showThemeSaveFeedback('Prognose nicht gespeichert – zurückgesetzt', false);
            if (typeof fetchData === 'function') fetchData();
        });

    void saveRequest;
}

function switchChartMode(mode, view = 'normal') {
    if (view !== 'normal' && (mode === 'hybrid' || mode === 'forecast')) {
        mode = 'live';
    }

    // Den bisherigen Aktualisierungstakt sofort beenden. Antworten älterer
    // Diagramm-Anfragen dürfen den neu gewählten Modus nicht überschreiben.
    activateJsChartMode(mode);
    const costSwitch = document.getElementById('costHistorySwitch');
    if (costSwitch) costSwitch.classList.toggle('d-none', mode !== 'price');
    if (typeof window.switchCostHistoryView === 'function') window.switchCostHistoryView(false, false);

    // Setze chart-mode Flag auf dem Body element für CSS Scoping (z.B. header-regler-plan)
    document.body.setAttribute('data-chart-mode', mode);
    const costDetails = document.getElementById('diagramDetails');
    if (costDetails && mode !== 'price') costDetails.style.display = 'none';

    const select = document.getElementById('chart-mode-select');
    if (select) {
        select.value = mode;
        Array.from(select.options).forEach(opt => {
            if (opt.value === 'hybrid' || opt.value === 'forecast') {
                opt.style.display = (view === 'normal') ? '' : 'none';
                opt.hidden = (view !== 'normal');
                opt.disabled = (view !== 'normal');
            }
        });
        select.style.display = (mode === 'flow') ? 'none' : 'inline-block';
    }

    const flipBtn = document.querySelector('.card-header .btn-chart-flip');
    if (flipBtn) flipBtn.style.display = (mode === 'flow') ? 'none' : 'inline-block';

    const refreshBtn = document.getElementById('main-refresh-btn');
    if (refreshBtn) refreshBtn.style.display = (mode === 'flow') ? 'none' : 'inline-block';

    if (typeof CURRENT_VIEW !== 'undefined') CURRENT_VIEW = view;

    // --- NEU: Statistik-Overlay schließen, wenn ein anderes Diagramm aufgerufen wird ---
    if (typeof statsViewActive !== 'undefined' && statsViewActive) {
        statsViewActive = false;
        const statsElDesktop = document.getElementById('stats-view');
        if (statsElDesktop) statsElDesktop.style.display = 'none';

        const statsElMobile = document.getElementById('m-stats-view');
        if (statsElMobile) statsElMobile.style.display = 'none';
        const chevron = document.getElementById('m-stats-chevron');
        if (chevron) chevron.className = 'fas fa-chevron-down text-muted';
    }

    // Reset History Dropdown
    if (mode === 'live') {
        $('#history-select-normal').val('');
        $('#history-select-wp').val('');
    }

    const flowView = document.getElementById('flow-view');
    const title = document.getElementById('chart-title');
    const liveControls = document.getElementById('live-controls');
    const archiveSelect = document.getElementById('archive-select');
    const jsContainer = document.getElementById('liveChartContainer');
    if (mode !== 'forecast' && typeof renderDirectMarketingForecastChart === 'function') {
        renderDirectMarketingForecastChart({direct_marketing_enabled: false});
    }

    // Highlight aktiver Button in den Schnellzugriffen
    document.querySelectorAll('.quick-action-btn').forEach(btn => {
        if (btn.dataset.mode === mode) {
            btn.classList.remove('btn-outline-secondary');
            btn.classList.add('btn-info', 'text-dark');
        } else {
            btn.classList.remove('btn-info', 'text-dark');
            btn.classList.add('btn-outline-secondary');
        }
    });

    if(flowView) flowView.style.display = 'none';

    // Forecast-Tagessummen-Leiste: nur im Prognose-Modus anzeigen
    const forecastSummaryBar = document.getElementById('forecast-kwh-summary');
    if (forecastSummaryBar) {
        if (mode === 'forecast') {
            // wird von loadJsForecastChart befüllt – jetzt einfach sichtbar lassen
        } else {
            forecastSummaryBar.style.display = 'none';
            forecastSummaryBar.innerHTML = '';
        }
    }
    // Diagnosekarte des Zusatzwechselrichters nur im PV-Diagramm.
    const extInverterCard = document.getElementById('ext-inverter-diagnostic-card');
    if (extInverterCard && (mode !== 'live' || view !== 'pv')) {
        extInverterCard.hidden = true;
    }
    // Schneeschalter je Dachfläche nur in der Ansicht „Nur Prognose“, dort wird seine Wirkung sichtbar (mobil: Prognoseansicht).
    const pvSnowCard = document.getElementById('pv-snow-switch-card');
    if (pvSnowCard && mode !== 'forecast') {
        pvSnowCard.hidden = true;
    } else if (pvSnowCard) {
        loadPvSnowSwitches(true);
    }

    if (mode === 'flow') {
        if(title) title.innerHTML = '<i class="fas fa-project-diagram me-2 text-info"></i>Live Energiefluss';
        if(liveControls) liveControls.style.display = 'none';
        if(archiveSelect) archiveSelect.style.display = 'none';
        if(jsContainer) jsContainer.style.display = 'none';
        if(flowView) flowView.style.display = 'flex';
        if(typeof fetchData === 'function') fetchData();
    } else if (mode === 'price') {

        if(title) title.innerHTML = '<i class="fas fa-euro-sign me-2 text-primary"></i>Strompreis & Kosten';
        if(liveControls) liveControls.style.display = 'flex';

        document.getElementById('history-select-normal').style.display = 'inline-block';
        document.getElementById('history-select-wp').style.display = 'none';
        if(archiveSelect) archiveSelect.style.display = 'none';

        if (jsContainer) {
            jsContainer.style.display = 'block';
            let hours = 24;
            const histNorm = document.getElementById('history-select-normal');
            const file = histNorm ? histNorm.value : null;
            loadJsPriceChart(hours, file);
        }
    } else if (mode === 'forecast') {
        if(title) title.innerHTML = '<i class="fas fa-chart-line me-2 text-secondary"></i>SoC Prognose';
        if(liveControls) liveControls.style.display = 'none';
        if(archiveSelect) archiveSelect.style.display = 'none';

        if (jsContainer) {
            jsContainer.style.display = 'block';
            if (typeof loadJsForecastChart === 'function') loadJsForecastChart('');
        }
    } else if (mode === 'hybrid') {
        if(title) title.innerHTML = '<i class="fas fa-chart-pie me-2 text-secondary"></i>Hybrid (Verlauf + Prognose)';
        if(liveControls) liveControls.style.display = 'flex';

        document.getElementById('history-select-normal').style.display = 'inline-block';
        document.getElementById('history-select-wp').style.display = 'none';
        if(archiveSelect) archiveSelect.style.display = 'none';

        if (jsContainer) {
            jsContainer.style.display = 'block';
            let hours = 6;
            const activeBtn = document.querySelector('#live-controls .btn.active');
            if (activeBtn) hours = parseInt(activeBtn.innerText);

            const histNorm = document.getElementById('history-select-normal');
            const file = histNorm ? histNorm.value : null;
            loadJsHybridChart(hours, file);
        }
    } else if (mode === 'live') {
        let titleText = 'Leistungsverlauf';
        if (view === 'pv') titleText = 'PV Strings';
        if (view === 'grid') titleText = 'Netz & WR Phasen';
        if (view === 'bat') titleText = 'Batterie Details';
        if (view === 'wb') titleText = 'Wallbox 1 Phasen';
        if (view === 'wb2') titleText = 'Wallbox 2 Phasen';
        if (view === 'hs') titleText = 'Heizstab Details';
        if (view === 'wp') titleText = 'Wärmepumpe Details';
        if (view === 'climate') titleText = 'Klima Verlauf';

        if(title) title.innerHTML = '<i class="fas fa-chart-area me-2 text-secondary"></i>' + titleText;
        if(liveControls) liveControls.style.display = 'flex';

        // Toggle correct dropdown
        if (view === 'wp') {
            document.getElementById('history-select-normal').style.display = 'none';
            document.getElementById('history-select-wp').style.display = 'inline-block';
        } else {
            document.getElementById('history-select-normal').style.display = 'inline-block';
            document.getElementById('history-select-wp').style.display = 'none';
        }

        if(archiveSelect) archiveSelect.style.display = 'none';

        if (jsContainer) {
            jsContainer.style.display = 'block';
        }

        let hours = 6;
        const activeBtn = document.querySelector('#live-controls .btn.active');
        if (activeBtn) hours = parseInt(activeBtn.innerText);
        updateChart(hours, null);
        if(typeof fetchData === 'function') fetchData();
    }
}

function updateChart(hours, btn) {
    if(btn) {
        $('.btn-group-custom .btn').removeClass('active');
        $(btn).addClass('active');
        $('#live-controls select').val('');
    }

    const jsContainer = document.getElementById('liveChartContainer');

    const histSelect = document.getElementById('history-select-normal') || document.getElementById('mobileHistorySelect');
    const isLive = !histSelect || histSelect.value === "";
    const modeSelect = document.getElementById('chart-mode-select');
    const modeValue = modeSelect ? modeSelect.value : '';

    if (isLive && jsContainer) {
        jsContainer.style.display = 'block';
        if (modeValue === 'hybrid') {
            loadJsHybridChart(hours);
        } else if (modeValue === 'price') {
            loadJsPriceChart(hours);
        } else if (modeValue === 'forecast') {
            if (typeof loadJsForecastChart === 'function') loadJsForecastChart('');
        } else {
            loadJsLiveChart(hours);
        }
        return;
    }

}

function updateChartHistory(file) {
    if (!file) {
        updateChart(6, document.querySelector('.btn-group-custom .btn:first-child'));
        return;
    }

    $('.btn-group-custom .btn').removeClass('active');

    const jsContainer = document.getElementById('liveChartContainer');

    const modeSelect = document.getElementById('chart-mode-select');
    const modeValue = modeSelect ? modeSelect.value : '';

    if (jsContainer) {
        jsContainer.style.display = 'block';
        if (modeValue === 'hybrid') {
            loadJsHybridChart(24, file);
        } else if (modeValue === 'price') {
            loadJsPriceChart(24, file);
        } else if (modeValue === 'forecast') {
            if (typeof loadJsForecastChart === 'function') loadJsForecastChart(file);
        } else {
            loadJsLiveChart(24, file);
        }
        return;
    }
}

function loadArchive(file) {
    const jsContainer = document.getElementById('liveChartContainer');
    if (jsContainer) {
        jsContainer.style.display = 'block';
        if (typeof loadJsForecastChart === 'function') loadJsForecastChart(file);
    }
}

function refreshData(isAuto = false) {
    if(typeof fetchData === 'function') fetchData();

    const btn = document.getElementById('main-refresh-btn');
    if (btn && !btn.dataset.originalHtml) {
        btn.dataset.originalHtml = btn.innerHTML;
    }
    const originalHtml = btn ? btn.dataset.originalHtml : '';

    if(btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
    }

    const modeSelect = document.getElementById('chart-mode-select');
    const modeValue = modeSelect ? modeSelect.value : '';
    const isLive = modeValue === 'live' || modeValue === 'hybrid';
    const isForecast = modeValue === 'forecast';
    const isPrice = modeValue === 'price';
    const jsContainer = document.getElementById('liveChartContainer');
    if (jsContainer && jsContainer.style.display === 'block') {
        if (isLive) {
            let hours = 6;
            const activeBtn = document.querySelector('#live-controls .btn.active');
            if (activeBtn) hours = parseInt(activeBtn.innerText);
            const histNorm = document.getElementById('history-select-normal') || document.getElementById('mobileHistorySelect');
            const file = histNorm ? histNorm.value : null;
            if (modeValue === 'hybrid') loadJsHybridChart(hours, file);
            else loadJsLiveChart(hours, file);
        } else if (isForecast) {
            if (typeof loadJsForecastChart === 'function') loadJsForecastChart('');
        } else if (isPrice) {
            const histNorm = document.getElementById('history-select-normal') || document.getElementById('mobileHistorySelect');
            const file = histNorm ? histNorm.value : null;
            if (typeof loadJsPriceChart === 'function') loadJsPriceChart(currentLiveHours, file);
        }
    }

    if(btn) {
        setTimeout(() => { btn.disabled = false; btn.innerHTML = originalHtml; }, 300);
    }
}

// --- DIAGRAMM EINSTELLUNGEN SPEICHERN (LOCALSTORAGE) ---
function getHiddenDatasets() {
    try { return JSON.parse(localStorage.getItem('e3dc_hidden_datasets')) || {}; } catch(e) { return {}; }
}
function saveHiddenDataset(label, isHidden) {
    let hidden = getHiddenDatasets();
    hidden[label] = isHidden;
    localStorage.setItem('e3dc_hidden_datasets', JSON.stringify(hidden));
}
function applyHiddenState(datasets) {
    let hidden = getHiddenDatasets();
    datasets.forEach(ds => {
        if (ds.e3dcAlwaysVisible) {
            ds.hidden = false;
            return;
        }
        if (hidden[ds.label] !== undefined) {
            ds.hidden = hidden[ds.label];
        }
    });
    return datasets;
}

function pushStorageTargetCurveDataset(datasets, targetCurve, segment = null) {
    if (!targetCurve || !Array.isArray(targetCurve) || !targetCurve.some(v => v !== null && v !== undefined)) {
        return;
    }
    const dataset = {
        label: 'Ladekurve (%)',
        data: targetCurve,
        borderColor: '#38bdf8',
        borderDash: [6, 4],
        fill: false,
        tension: 0.35,
        cubicInterpolationMode: 'monotone',
        pointRadius: 0,
        borderWidth: 2,
        yAxisID: 'y1',
        spanGaps: false,
        order: 4,
        e3dcAlwaysVisible: true
    };
    if (segment) dataset.segment = segment;
    datasets.push(dataset);
}

function pushMarketChargeDataset(datasets, marketCharge, segment = null) {
    if (!marketCharge || !Array.isArray(marketCharge) || !marketCharge.some(v => Number(v) > 0)) {
        return;
    }
    const dataset = {
        label: 'Markt-Netzladen',
        data: marketCharge,
        backgroundColor: 'rgba(37, 99, 235, 0.24)',
        borderColor: '#2563eb',
        type: 'bar',
        borderWidth: 1,
        yAxisID: 'y',
        order: 1,
        e3dcAlwaysVisible: true
    };
    if (segment) dataset.segment = segment;
    datasets.push(dataset);
}

function pushPredumpHeadroomDataset(datasets, predumpW, segment = null) {
    if (!predumpW || !Array.isArray(predumpW) || !predumpW.some(v => Number(v) > 0)) {
        return;
    }
    const dataset = {
        label: 'Speicherplatz schaffen (aktuell freigegeben)',
        data: predumpW.map(v => Math.max(0, Number(v) || 0)),
        backgroundColor: 'rgba(245, 158, 11, 0.32)',
        borderColor: '#f59e0b',
        type: 'bar',
        borderWidth: 1,
        yAxisID: 'y',
        order: 2,
        e3dcAlwaysVisible: true
    };
    if (segment) dataset.segment = segment;
    datasets.push(dataset);
}

function pushPredumpCandidateDataset(datasets, candidateW, segment = null) {
    if (!candidateW || !Array.isArray(candidateW) || !candidateW.some(v => Number(v) > 0)) {
        return;
    }
    const dataset = {
        label: 'Predump-Kandidat (Simulation)',
        data: candidateW.map(v => Math.max(0, Number(v) || 0)),
        backgroundColor: 'rgba(148, 163, 184, 0.18)',
        borderColor: '#94a3b8',
        borderDash: [4, 4],
        type: 'bar',
        borderWidth: 1,
        yAxisID: 'y',
        order: 3,
        hidden: true
    };
    if (segment) dataset.segment = segment;
    datasets.push(dataset);
}

function renderMarketSocHint(data, container) {
    if (!container) return;
    let element = container.querySelector('[data-market-soc-hint]');
    const text = marketSocHint(data);
    if (!element && text) {
        element = document.createElement('div');
        element.dataset.marketSocHint = '1';
        // Der Container hat eine feste Höhe, die das Diagramm ganz ausfüllt. Der Hinweis liegt deshalb unten im
        // Innenabstand des Containers, statt unter dem Canvas abgeschnitten zu werden.
        element.style.cssText = 'position:absolute;left:0;right:0;bottom:0;z-index:2;font-size:.78rem;line-height:1.2;text-align:center;padding:2px 8px;color:#d49b31;pointer-events:none;';
        container.appendChild(element);
    }
    if (element) { element.textContent = text; element.hidden = !text; }
    if (!element) return;
    // Solange der Hinweis sichtbar ist, hält der (positionierte) Container unten Platz für ihn frei; Chart.js misst die
    // Fläche ohne Innenabstand und verkleinert das Diagramm über seinen Größenbeobachter. Bootstrap setzt den
    // Innenabstand mit !important, deshalb mit Vorrang setzen und beim Ausblenden wieder entfernen.
    if (text) {
        container.style.setProperty('padding-bottom', '24px', 'important');
    } else {
        container.style.removeProperty('padding-bottom');
    }
    // Ein gleichzeitig sichtbarer Prognosestatus liegt über dem Hinweis statt auf ihm.
    const status = container.querySelector('[data-forecast-projection-status]');
    if (status) status.style.bottom = text ? '24px' : '6px';
}

function expireMarketSocChart(chart, view, baseline, xScale, data, container) {
    chart.$marketPlanId = view.complete ? view.planId : null;
    chart.$marketBaseline = view.complete ? baseline : null;
    chart.$marketBaselineXScale = xScale;
    scheduleMarketSocExpiry(chart, view, () => expireConfirmedMarketSoc(data));
}

function expireConfirmedMarketSoc(data) {
    const view = marketSocDisplay(data);
    if (view.complete) return;
    // Der erste Fristablauf entwertet die Bestätigung in allen Ansichten. Läuft der Marktplan an der Viertelstunde
    // aus, gilt bis zum nächsten Serverabruf die Planaktualisierung; dessen Antwort ersetzt diese Kennzeichnung.
    cacheStorageCurveData({market_soc_trajectory: {complete: false, reason_code: view.reasonCode,
        plan_refresh_pending: view.reasonCode === 'market_plan_expired'}});
}

function clearConfirmedMarketChart(chart) {
    if (!chart || !chart.$marketBaseline || !chart.data.datasets.some(dataset => dataset.marketSoc)) return;
    chart.data.datasets = chart.$marketBaseline;
    chart.options.scales.x = chart.$marketBaselineXScale;
    chart.options.interaction = marketSocInteraction({complete: false});
    if (chart.$marketExpiryTimer) clearTimeout(chart.$marketExpiryTimer);
    chart.$marketBaseline = null;
    chart.$marketPlanId = null;
    chart.update('none');
}

function updateForecastProjectionStatus(data, directMarketingView = null) {
    const container = document.getElementById('liveChartContainer');
    if (!container) return;
    let status = container.querySelector('[data-forecast-projection-status]');
    if (!status) {
        status = document.createElement('div');
        status.dataset.forecastProjectionStatus = '1';
        status.style.cssText = 'position:absolute;left:10px;right:10px;bottom:6px;z-index:3;padding:4px 8px;border-radius:6px;font-size:.78rem;text-align:center;pointer-events:none;';
        container.appendChild(status);
    }
    const standardForecastAvailable = data
        && !data.error
        && Array.isArray(data.labels)
        && data.labels.length > 0;
    if (!standardForecastAvailable) {
        status.textContent = 'Ladekurve derzeit nicht verfügbar: Prognosedaten fehlen oder sind ungültig.';
        status.style.background = 'rgba(220,53,69,.18)';
        status.style.color = '#dc3545';
        status.hidden = false;
        return;
    }
    const dvView = directMarketingView && typeof directMarketingView === 'object'
        ? directMarketingView
        : null;
    if (dvView && dvView.active === true && dvView.state === 'complete') {
        status.hidden = true;
        status.textContent = '';
        return;
    }
    if (dvView && dvView.active === true && dvView.state !== 'complete') {
        const dvReasons = {
            HEADROOM_PROJECTION_POLICY_BINDING_INVALID: 'DV-Projektionsbindung ist nicht konsistent',
            HEADROOM_PROJECTION_PLAN_INVALID: 'DV-Headroom-Projektion ist ungültig',
            DIRECT_MARKETING_TRAJECTORY_INCOMPLETE: 'DV-Trajektorie ist unvollständig',
            DIRECT_MARKETING_TRAJECTORY_MISSING: 'DV-Trajektorie fehlt'
        };
        const dvReason = dvReasons[dvView.reasonCode]
            || String(dvView.reasonCode || 'DV-Trajektorie ist unvollständig');
        status.textContent = dvView.state === 'actions_only'
            ? `Standard-Prognose sichtbar; der DV-SoC-Verlauf ist unvollständig (${dvReason}). Ausgewählte DV-Aktionen ersetzen die Standardkurve nicht.`
            : `Standard-Prognose sichtbar; der DV-Fahrplan ist unvollständig (${dvReason}).`;
        status.style.background = 'rgba(245,158,11,.18)';
        status.style.color = '#f59e0b';
        status.hidden = false;
        return;
    }
    const contract = data && typeof data.storage_projection_status === 'object'
        ? data.storage_projection_status
        : null;
    if (!contract) {
        status.hidden = true;
        status.textContent = '';
        return;
    }
    if (contract.status === 'coherent' && contract.plan_fresh !== false) {
        status.hidden = true;
        status.textContent = '';
        return;
    }
    if (contract.plan_refresh_pending === true) {
        // Planwechsel an der Viertelstunde: höchstens eine Minute neutral, danach gilt wieder der Status.
        status.textContent = 'Plan wird aktualisiert.';
        status.style.background = 'rgba(108,117,125,.18)';
        status.style.color = '#6c757d';
        status.hidden = false;
        return;
    }
    const reasons = {
        PLAN_INVALID: 'kanonischer Plan ungültig',
        PLAN_CHANGED_DURING_READ: 'Planrevision wechselte während des Abrufs',
        RUNTIME_INVALID: 'aktuelle Runtime ungültig',
        RUNTIME_PLAN_MISMATCH: 'Runtime gehört zu einer anderen Planrevision',
        RUNTIME_SLOT_MISMATCH: 'aktueller Runtime-Slot fehlt im Plan',
        SNAPSHOT_MISSING: 'Plan-/Runtime-Snapshot fehlt'
    };
    const reason = reasons[contract.reason_code] || String(contract.reason_code || 'unbekannter Status');
    if (contract.status === 'plan_only' && contract.plan_fresh !== false) {
        status.textContent = `Planung sichtbar, aktuelle Freigabe nicht zugeordnet: ${reason}.`;
        status.style.background = 'rgba(245,158,11,.18)';
        status.style.color = '#f59e0b';
    } else {
        const unavailableReason = contract.plan_fresh === false ? 'Planrevision ist abgelaufen' : reason;
        status.textContent = `Ladekurve derzeit nicht als aktuell verfügbar: ${unavailableReason}.`;
        status.style.background = 'rgba(220,53,69,.18)';
        status.style.color = '#dc3545';
    }
    status.hidden = false;
}

function clearForecastProjectionStatus() {
    const container = document.getElementById('liveChartContainer');
    const status = container
        ? container.querySelector('[data-forecast-projection-status]')
        : null;
    const marketHint = container ? container.querySelector('[data-market-soc-hint]') : null;
    if (marketHint) {
        marketHint.hidden = true;
        marketHint.textContent = '';
        container.style.removeProperty('padding-bottom');
    }
    if (!status) return;
    status.hidden = true;
    status.textContent = '';
}

function normalizeElectricityPriceSeries(price) {
    if (!Array.isArray(price)) {
        return [];
    }
    return price.map(v => {
        if (v === null || v === undefined || v === '') {
            return null;
        }
        const n = Number(v);
        return Number.isFinite(n) ? n : null;
    });
}

function e3dcFiniteNumberOrNull(value) {
    if (value === null || value === undefined || value === '') return null;
    const n = Number(value);
    return Number.isFinite(n) ? n : null;
}

function chartSeriesHasFiniteValue(values) {
    return Array.isArray(values) && values.some(value => e3dcFiniteNumberOrNull(value) !== null);
}

function chartSeriesHasMagnitude(values, minAbs = 20) {
    return Array.isArray(values) && values.some(value => {
        const n = e3dcFiniteNumberOrNull(value);
        return n !== null && Math.abs(n) > minAbs;
    });
}

function liveGridPhaseValues(data) {
    if (!data) return null;
    const values = [
        e3dcFiniteNumberOrNull(data.grid_p1),
        e3dcFiniteNumberOrNull(data.grid_p2),
        e3dcFiniteNumberOrNull(data.grid_p3)
    ];
    return values.every(value => value !== null) ? values : null;
}

function liveGridPhaseCompactText(data) {
    const values = liveGridPhaseValues(data);
    return values ? `${Math.round(values[0])} | ${Math.round(values[1])} | ${Math.round(values[2])} W` : '';
}

// Phasenleistungen in der Live-Zeile als ganze Watt; fehlende Werte als „–“.
function livePhaseWattText(value) {
    const n = e3dcFiniteNumberOrNull(value);
    return n === null ? '–' : String(Math.round(n));
}

function liveGridPhaseLabeledText(data, separator = ' | ') {
    const values = liveGridPhaseValues(data);
    return values ? `L1: ${Math.round(values[0])}W${separator}L2: ${Math.round(values[1])}W${separator}L3: ${Math.round(values[2])}W` : '';
}

function livePvSourceInfo(data) {
    data = data || {};
    const monitor = getDirectMarketingMonitor(data) || {};
    const totalRaw = e3dcFiniteNumberOrNull(data.pv_total_w ?? data.pv);
    const hasExternalPayloadValue = Object.prototype.hasOwnProperty.call(data, 'pv_external_w')
        && data.pv_external_w !== null
        && data.pv_external_w !== '';
    const externalPayloadRaw = hasExternalPayloadValue
        ? e3dcFiniteNumberOrNull(data.pv_external_w)
        : null;
    const externalRaw = externalPayloadRaw !== null
        ? externalPayloadRaw
        : e3dcFiniteNumberOrNull(monitor.pv_external_ac_w);
    const e3dcReportedRaw = Object.prototype.hasOwnProperty.call(data, 'pv_e3dc_w')
        ? e3dcFiniteNumberOrNull(data.pv_e3dc_w)
        : null;
    const hasMeasurementValidity = Object.prototype.hasOwnProperty.call(data, 'pv_external_power_valid');
    const measurementValid = data.pv_external_power_valid === true
        || (!hasMeasurementValidity && externalRaw !== null);
    const measurementSource = String(data.pv_external_source || '').trim().toLowerCase();
    const topologyPresent = data.pv_external_topology_present === true || data.pv_external_capable === true;
    const topologyValid = data.pv_external_topology_valid === true;
    const total = totalRaw !== null ? Math.max(0, totalRaw) : NaN;
    const external = measurementValid && externalRaw !== null
        ? Math.max(0, Math.min(externalRaw, total))
        : 0;
    const legacyBalanceToleranceW = totalRaw !== null
        ? Math.max(75, Math.abs(totalRaw) * 0.05)
        : 75;
    const legacyExternalEvidence = !hasMeasurementValidity
        && hasExternalPayloadValue
        && externalPayloadRaw !== null
        && externalPayloadRaw > 20
        && totalRaw !== null
        && totalRaw >= 0
        && e3dcReportedRaw !== null
        && e3dcReportedRaw >= 0
        && totalRaw - e3dcReportedRaw > 20
        && Math.abs(totalRaw - (e3dcReportedRaw + externalPayloadRaw)) <= legacyBalanceToleranceW;
    // Eine Quelle, eine Bilanz: der E3/DC-Anteil ist stets der Rest zum bereits
    // einmal enthaltenen externen Anteil und wird nicht nochmals addiert.
    const e3dc = Math.max(0, total - external);
    const guardRaw = e3dcFiniteNumberOrNull(data.pv_external_charge_guard_w ?? monitor.pv_store_external_ac_guard_w);
    const guard = guardRaw !== null ? Math.max(0, guardRaw) : 0;
    const dcOnly = data.pv_dc_only_configured === true || monitor.pv_store_dc_only === true;
    const dcOnlyActive = data.pv_dc_only_active === true;
    const locked = dcOnlyActive && (data.pv_external_charge_locked === true || external > guard);
    return {
        total,
        e3dc,
        external,
        measurementValid,
        measurementValidityReported: hasMeasurementValidity,
        measurementSource,
        legacyExternalEvidence,
        topologyPresent,
        topologyValid,
        topologySource: String(data.pv_external_topology_source || 'none'),
        topologyEvidenceState: String(data.pv_external_topology_evidence_state || 'unknown'),
        dcOnly,
        dcOnlyActive,
        locked,
        guard
    };
}

function livePvSourceSplitText(data, separator = ' | ', compact = false) {
    const pv = livePvSourceInfo(data);
    if (!(pv.external > 20 || (pv.locked && pv.dcOnlyActive))) return '';
    const e3dcLabel = compact && !getEnergyFlowLabels().pv ? 'E3DC' : getFlowLabel('pv');
    const externalLabel = getFlowLabel('external_pv');
    const parts = [
        `${e3dcLabel} ${flowPlainWatts(pv.e3dc)}`,
        `${externalLabel} ${pv.measurementValid ? flowPlainWatts(pv.external) : '--'}${pv.locked ? ' gesperrt' : ''}`
    ];
    return parts.join(separator);
}

function livePvSourceSplitHtml(data, separator = ' | ', compact = false) {
    const pv = livePvSourceInfo(data);
    if (!(pv.external > 20 || (pv.locked && pv.dcOnlyActive))) return '';
    const e3dcLabel = compact && !getEnergyFlowLabels().pv ? 'E3DC' : getFlowLabel('pv');
    const externalLabel = getFlowLabel('external_pv');
    const lock = pv.locked
        ? ' <i class="fas fa-lock text-warning" title="Nur E3DC-DC-PV laden: Zusatz-WR ist für Akkuladung gesperrt"></i>'
        : '';
    return `${e3dcLabel} ${flowPlainWatts(pv.e3dc)}${separator}${externalLabel} ${pv.measurementValid ? flowPlainWatts(pv.external) : '--'}${lock}`;
}

function externalPvTopologyVisual(data, nodeState = {}) {
    const pv = livePvSourceInfo(data);
    const configured = nodeState.configured === true;
    const controlAvailable = nodeState.controlAvailable === true;
    const positiveLiveEvidence = (
        pv.measurementValidityReported
        && pv.measurementValid
        && pv.external > 20
        && pv.measurementSource === 'e3dc_add_power'
    ) || pv.legacyExternalEvidence;
    return {
        visible: pv.topologyPresent || configured || positiveLiveEvidence,
        measurementValid: pv.measurementValid,
        valueText: pv.measurementValid ? flowPlainWatts(pv.external) : '--',
        controlAvailable,
        positiveLiveEvidence,
        topologySource: pv.legacyExternalEvidence ? 'legacy_power_balance' : pv.topologySource,
        evidenceState: pv.legacyExternalEvidence ? 'compatible_payload' : pv.topologyEvidenceState
    };
}

// Zusatzwechselrichter (Direktlesung) – Diagnosekarte (Desktop) und Kompaktkarte (Mobil).
// Nur Anzeige: die Regelgröße bleibt der E3DC-Messwert (pv_external_w).
const EXT_INVERTER_STATE_LABELS = {
    run: 'Betrieb', stop: 'Stopp', key_stop: 'Stopp (Schalter)', emergency_stop: 'Not-Aus', standby: 'Bereitschaft',
    initial_standby: 'Bereitschaft (Start)', starting: 'Anlauf', alarm_run: 'Betrieb (Alarm)', derating_run: 'Betrieb (gedrosselt)',
    dispatch_run: 'Betrieb (Vorgabe)', fault: 'Fehler', communication_fault: 'Kommunikationsfehler'
};

function extInverterStateText(block) {
    if (!block || typeof block !== 'object') return 'Keine Daten';
    if (!block.valid) {
        const error = String(block.error || '');
        if (!block.enabled) return 'Nicht konfiguriert';
        if (error === 'no_sample_yet') return 'Wartet auf erste Lesung';
        if (error.startsWith('stale_')) return 'Daten veraltet';
        return error ? `Keine Lesung (${error})` : 'Keine Lesung';
    }
    const key = String(block.state_name || '').toLowerCase();
    return EXT_INVERTER_STATE_LABELS[key] || (key ? key.replace(/_/g, ' ') : 'Unbekannt');
}

function extInverterFormat(value, unit, digits = 0) {
    const n = e3dcFiniteNumberOrNull(value);
    if (n === null) return '–';
    return `${n.toLocaleString('de-DE', {minimumFractionDigits: digits, maximumFractionDigits: digits})}${unit}`;
}

// Schneeschalter je Dachfläche (Ansicht „Nur Prognose“): Zustand per GET, Schalten nur per POST mit CSRF-Token.
let PV_SNOW_LAST_FETCH_MS = 0;

// Desktop zeigt die Schneekarte nur in der Diagrammansicht „Nur Prognose“ (body data-chart-mode, gesetzt von switchChartMode).
function pvSnowInForecastView() {
    return typeof document !== 'undefined' && !!document.body && typeof document.body.getAttribute === 'function'
        && document.body.getAttribute('data-chart-mode') === 'forecast';
}

function pvSnowTimeText(ts) {
    const n = e3dcFiniteNumberOrNull(ts);
    if (n === null) return '–';
    return new Date(n * 1000).toLocaleString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
}

function pvSnowDetailText(row) {
    const labels = Array.isArray(row.roof_labels) && row.roof_labels.length
        ? row.roof_labels
        : (Array.isArray(row.roofs) ? row.roofs.filter(roof => /^FC[1-4]$/.test(roof)) : []);
    const roofs = labels.filter(label => label !== row.label).join(', ');
    const strings = Array.isArray(row.strings) && row.strings.length
        ? (row.strings.length === 1 ? ' · String ' : ' · Strings ') + row.strings.join(', ')
        : '';
    const scope = (roofs ? 'Dachflächen ' + roofs : '') + strings;
    const onlyDeadline = row.power_end === false ? ' · Ende nur nach 72 Stunden oder von Hand' : '';
    // Anzeige des veröffentlichten Dienststands; ein neuer Wunsch steht bis zur Übernahme als Hinweis da. Eine erneute
    // Meldung bei noch aktiver alter Meldung (Verlängern: beenden und neu melden) zeigt bis zur Übernahme nicht die alte Frist.
    if (row.pending && row.wish === 'on') return `${scope} · Schnee ${row.active ? 'neu ' : ''}gemeldet, wird übernommen${onlyDeadline}`;
    if (row.pending && row.wish !== 'on' && row.active) return `${scope} · Ausschalten wird übernommen`;
    if (row.active) return `${scope} · seit ${pvSnowTimeText(row.start_ts)} · endet spätestens ${pvSnowTimeText(row.latest_end_ts)}${onlyDeadline}`;
    if (row.end_ts) return `${scope} · beendet ${pvSnowTimeText(row.end_ts)}${row.end_text ? ' (' + row.end_text + ')' : ''}`;
    return `${scope} · aus${onlyDeadline}`;
}

function pvSnowFillList(list, rows) {
    list.replaceChildren(...rows.map(row => {
        const line = document.createElement('div');
        line.className = 'd-flex flex-wrap align-items-center justify-content-between gap-2';
        const text = document.createElement('span');
        const label = document.createElement('strong');
        label.textContent = String(row.label || 'Schneeschalter');
        const detail = document.createElement('span');
        detail.className = 'ms-2 text-muted';
        detail.textContent = pvSnowDetailText(row);
        text.append(label, detail);
        const button = document.createElement('button');
        button.type = 'button';
        // Der Knopf folgt dem Wunsch (bis zur Übernahme) bzw. dem veröffentlichten Zustand.
        const isOn = row.pending ? row.wish === 'on' : row.active === true;
        button.className = isOn ? 'btn btn-sm btn-info' : 'btn btn-sm btn-outline-secondary';
        button.textContent = isOn ? 'Schneemeldung beenden' : 'Schnee melden';
        button.addEventListener('click', () => {
            button.disabled = true;
            setPvSnowSwitch(String(row.id), isOn ? 'off' : 'on').finally(() => { button.disabled = false; });
        });
        line.append(text, button);
        return line;
    }));
}

// Anzeige in der Ansicht „Nur Prognose“ (Desktop) und in der mobilen Prognoseansicht; Zustand nur vom Endpunkt.
function renderPvSnowSwitches(status) {
    const rows = status && Array.isArray(status.switches) ? status.switches : [];
    const card = document.getElementById('pv-snow-switch-card');
    if (card) {
        card.hidden = !(pvSnowInForecastView() && rows.length);
        const list = document.getElementById('pv-snow-switch-list');
        if (list && !card.hidden) pvSnowFillList(list, rows);
    }
    const strip = document.getElementById('m-pv-snow-strip');
    if (strip) {
        strip.style.display = rows.length ? 'block' : 'none';
        const list = document.getElementById('m-pv-snow-list');
        if (list && rows.length) pvSnowFillList(list, rows);
        const pill = document.getElementById('m-pv-snow-state');
        const active = rows.filter(row => row.active).length;
        if (pill) pill.textContent = active ? `${active} aktiv` : 'aus';
    }
}

function loadPvSnowSwitches(force) {
    if (typeof fetch !== 'function') return;
    if (!document.getElementById('pv-snow-switch-card') && !document.getElementById('m-pv-snow-strip')) return;
    if (!force && Date.now() - PV_SNOW_LAST_FETCH_MS < 60000) return;
    PV_SNOW_LAST_FETCH_MS = Date.now();
    fetch('pv_snow_switch.php', { credentials: 'same-origin', cache: 'no-store' })
        .then(response => response.json())
        .then(renderPvSnowSwitches)
        .catch(() => {});
}

function setPvSnowSwitch(id, action) {
    const body = new URLSearchParams();
    body.set('switch', id);
    body.set('action', action);
    body.set('csrf_token', String(window.E3DC_CSRF_TOKEN || ''));
    const messages = ['pv-snow-switch-msg', 'm-pv-snow-msg'].map(key => document.getElementById(key)).filter(Boolean);
    const show = text => messages.forEach(element => { element.textContent = text; });
    return fetch('pv_snow_switch.php', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'X-CSRF-Token': String(window.E3DC_CSRF_TOKEN || '') },
        body
    })
        .then(response => response.json())
        .then(status => {
            if (status && Array.isArray(status.switches)) renderPvSnowSwitches(status);
            show(String((status && (status.msg || status.message)) || ''));
        })
        .catch(() => { show('Schneeschalter konnte nicht geschaltet werden.'); });
}

// Zustand höchstens einmal je Minute lesen: mobil in der Prognoseansicht immer, am Desktop nur in „Nur Prognose“.
if (typeof document !== 'undefined' && typeof document.addEventListener === 'function') {
    document.addEventListener('DOMContentLoaded', () => {
        const strip = document.getElementById('m-pv-snow-strip');
        if (!strip && !document.getElementById('pv-snow-switch-card')) return;
        if (strip) loadPvSnowSwitches(true);
        if (typeof setInterval === 'function') {
            setInterval(() => { if (strip || pvSnowInForecastView()) loadPvSnowSwitches(false); }, 60000);
        }
    });
}

function updateExtInverterCards(data) {
    const block = data && data.ext_inverter && typeof data.ext_inverter === 'object' ? data.ext_inverter : null;
    const relevant = !!(block && (block.enabled || block.valid));
    const valid = !!(block && block.valid);
    const stateName = block ? String(block.state_name || '') : '';
    const stateText = extInverterStateText(block);
    let stateClass = 'text-bg-secondary';
    if (!valid) stateClass = relevant ? 'text-bg-warning' : 'text-bg-secondary';
    else if (['fault', 'communication_fault', 'emergency_stop'].includes(stateName)) stateClass = 'text-bg-danger';
    else if (stateName === 'run' || stateName.endsWith('_run')) stateClass = 'text-bg-success';
    const phases = valid ? ['ac_p1_w', 'ac_p2_w', 'ac_p3_w'].map(k => extInverterFormat(block[k], ' W')).join(' | ') : '–';
    const mppt = valid && Array.isArray(block.mppt) ? block.mppt.map(m => extInverterFormat(m && m.w, ' W')).join(' | ') : '–';
    const setText = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };

    const card = document.getElementById('ext-inverter-diagnostic-card');
    if (card) {
        const inPvChart = typeof CURRENT_VIEW !== 'undefined' && CURRENT_VIEW === 'pv';
        card.hidden = !(relevant && inPvChart);
        if (!card.hidden) {
            const badge = document.getElementById('ext-inverter-state');
            if (badge) { badge.textContent = stateText; badge.className = `badge ${stateClass}`; }
            setText('ext-inverter-ac', valid ? extInverterFormat(block.ac_w, ' W') : '–');
            setText('ext-inverter-phases', phases);
            setText('ext-inverter-dc', valid ? `${extInverterFormat(block.dc_w, ' W')} (MPPT ${mppt})` : '–');
            setText('ext-inverter-temp', valid ? extInverterFormat(block.temp_c, ' °C', 1) : '–');
            setText('ext-inverter-daily', valid ? extInverterFormat(block.daily_kwh, ' kWh', 1) : '–');
            setText('ext-inverter-total', valid ? `${extInverterFormat(block.total_kwh, ' kWh')} · ${extInverterFormat(block.running_h, ' h')}` : '–');
            setText('ext-inverter-age', valid ? extInverterFormat(block.age_s, ' s') : '–');
            setText('ext-inverter-source', `${block.type || 'none'} · ${block.host || '–'}:${block.port || '–'} · Unit ${block.unit_id ?? '–'} · alle ${block.poll_s ?? '–'} s`
                + (valid && block.nominal_kw ? ` · ${extInverterFormat(block.nominal_kw, ' kW', 1)} Nennleistung` : ''));
        }
    }
    const strip = document.getElementById('m-ext-inverter-strip');
    if (strip) {
        // 'block' wie bei der Speicherkarte – die Klasse mobile-storage-strip ist per CSS display:none,
        // ein leerer Inline-Stil ('') würde die Karte nicht sichtbar machen.
        strip.style.display = relevant ? 'block' : 'none';
        if (relevant) {
            setText('m-ext-inverter-state', stateText);
            setText('m-ext-inverter-ac', valid ? extInverterFormat(block.ac_w, ' W') : '–');
            setText('m-ext-inverter-daily', valid ? `Heute ${extInverterFormat(block.daily_kwh, ' kWh', 1)}` : 'Heute –');
            setText('m-ext-inverter-temp', valid ? extInverterFormat(block.temp_c, ' °C', 1) : '–');
            setText('m-ext-inverter-phases', valid ? `L1/L2/L3: ${phases}` : (block.error ? `Keine Lesung: ${block.error}` : '–'));
        }
    }
}

function livePvBreakdownHtml(data) {
    const parts = [];
    const split = livePvSourceSplitHtml(data);
    if (split) parts.push(split);
    if (data && data.dc0_w !== undefined) {
        parts.push(`String 1: ${data.dc0_w}W`);
        parts.push(`String 2: ${data.dc1_w}W`);
    }
    return parts.join(' | ');
}

function updateEnergyFlowPvSplit(data, container = document.getElementById('flow-view')) {
    const detail = document.getElementById('f-val-pv-split');
    if (!detail) return;
    const layout = container && container.dataset ? String(container.dataset.flowLayout || '') : '';
    const isMobileFlow = layout === 'mobile';
    const visual = externalPvTopologyVisual(data);
    const hasSeparateNode = visual && visual.visible;

    const html = livePvSourceSplitHtml(data, isMobileFlow ? '<br>' : ' | ', true);
    const title = livePvSourceSplitText(data, '\n', false);
    const node = document.getElementById('f-node-pv');
    if (html && !hasSeparateNode) {
        detail.innerHTML = html;
        detail.style.display = '';
        detail.title = title;
        if (node) node.title = 'PV gesamt\n' + title;
    } else {
        detail.innerHTML = '';
        detail.style.display = 'none';
        detail.title = '';
        if (node) node.title = title ? 'PV gesamt\n' + title : '';
    }
}

const DIRECT_MARKETING_LUOX_BADGE_VIOLATION_DELAY_MS = 20000;

function directMarketingLuoxBadgeVisual(data, violationAgeMs = 0) {
    const monitor = getDirectMarketingMonitor(data) || {};
    const execution = monitor.export_execution && typeof monitor.export_execution === 'object'
        ? monitor.export_execution
        : {};
    const derating = execution.external_derating && typeof execution.external_derating === 'object'
        ? execution.external_derating
        : (monitor.external_derating && typeof monitor.external_derating === 'object' ? monitor.external_derating : {});
    const requestedLimitW = execution.requested_limit_w !== null
        && execution.requested_limit_w !== undefined
        && Number.isFinite(Number(execution.requested_limit_w))
        ? Number(execution.requested_limit_w)
        : null;
    const deratingLimitW = derating.limit_w !== null
        && derating.limit_w !== undefined
        && Number.isFinite(Number(derating.limit_w))
        ? Number(derating.limit_w)
        : null;
    const hardZeroRequested = execution.requested === true && requestedLimitW !== null && requestedLimitW <= 0;
    const externalZeroSignal = derating.active === true && deratingLimitW !== null && deratingLimitW <= 0;
    if (!hardZeroRequested && !externalZeroSignal) {
        return {visible: false, state: 'hidden', label: '', iconClass: 'fas fa-shield-alt', title: ''};
    }

    const source = String(derating.source || execution.expected_execution_owner || '').toLowerCase();
    const ownerLabel = source.includes('luox') ? 'LUOX' : 'Extern';
    const executionState = String(execution.state || '');
    const externalOwnerConfirmed = execution.external_owner_confirmed === true;
    const complianceConfirmed = execution.compliance_confirmed === true && externalOwnerConfirmed;
    const violation = execution.violation === true
        || ['external_owner_grid_violation', 'violated_unavoidable'].includes(executionState);
    const persistentViolation = execution.unavoidable === true
        || (violation && Math.max(0, Number(violationAgeMs) || 0) >= DIRECT_MARKETING_LUOX_BADGE_VIOLATION_DELAY_MS);
    const gridExportW = Math.max(0, Number(execution.grid_export_w) || 0);
    const violationW = Math.max(0, Number(execution.violation_w) || 0);
    const toleranceW = Math.max(0, Number(execution.grid_tolerance_w) || 0);
    const limitW = requestedLimitW !== null ? requestedLimitW : Math.max(0, deratingLimitW || 0);

    let state = 'settling';
    let label = externalOwnerConfirmed ? `${ownerLabel} regelt` : '0 W angefordert';
    let iconClass = 'fas fa-hourglass-half';
    let statusText = externalOwnerConfirmed
        ? `${ownerLabel}-Einspeisebegrenzung erkannt; der Netzpunkt schwingt noch ein.`
        : 'Einspeisebegrenzung 0 W angefordert; externe Bestätigung steht noch aus.';
    if (persistentViolation) {
        state = 'violation';
        label = '0 W prüfen';
        iconClass = 'fas fa-exclamation-triangle';
        statusText = `${ownerLabel}-Einspeisebegrenzung wird am Netzpunkt weiterhin überschritten.`;
    } else if (complianceConfirmed) {
        state = 'confirmed';
        label = `${ownerLabel} 0 W`;
        iconClass = 'fas fa-shield-alt';
        statusText = `${ownerLabel}-Einspeisebegrenzung 0 W und Netzpunktwirkung bestätigt.`;
    }

    const title = [
        statusText,
        `Einspeiselimit: ${flowPlainWatts(limitW)}`,
        `Netzeinspeisung: ${flowPlainWatts(gridExportW)}`,
        violationW > 0 ? `Überschreitung nach Toleranz: ${flowPlainWatts(violationW)}` : '',
        toleranceW > 0 ? `Messtoleranz: ${flowPlainWatts(toleranceW)}` : ''
    ].filter(Boolean).join('\n');
    return {visible: true, state, label, iconClass, title};
}

function updateEnergyFlowLuoxBadge(data, container = document.getElementById('flow-view')) {
    const badge = container ? container.querySelector('#f-pv-zero-export-badge') : null;
    if (!badge) return;
    const monitor = getDirectMarketingMonitor(data) || {};
    const execution = monitor.export_execution && typeof monitor.export_execution === 'object'
        ? monitor.export_execution
        : {};
    const executionState = String(execution.state || '');
    const violation = execution.violation === true
        || ['external_owner_grid_violation', 'violated_unavoidable'].includes(executionState);
    const nowMs = Date.now();
    if (violation) {
        const violationSinceMs = Number(window._directMarketingLuoxViolationSinceMs);
        if (!Number.isFinite(violationSinceMs) || violationSinceMs <= 0) {
            window._directMarketingLuoxViolationSinceMs = nowMs;
        }
    } else {
        window._directMarketingLuoxViolationSinceMs = null;
    }
    const currentViolationSinceMs = Number(window._directMarketingLuoxViolationSinceMs);
    const violationAgeMs = violation && Number.isFinite(currentViolationSinceMs) && currentViolationSinceMs > 0
        ? Math.max(0, nowMs - currentViolationSinceMs)
        : 0;
    const visual = directMarketingLuoxBadgeVisual(data, violationAgeMs);
    badge.hidden = !visual.visible;
    badge.classList.remove('is-confirmed', 'is-settling', 'is-violation');
    if (!visual.visible) {
        badge.removeAttribute('title');
        badge.removeAttribute('aria-label');
        return;
    }
    badge.classList.add(`is-${visual.state}`);
    badge.title = visual.title;
    badge.setAttribute('aria-label', visual.title.replace(/\n/g, '. '));
    const icon = badge.querySelector('i');
    const label = badge.querySelector('#f-pv-zero-export-label');
    if (icon) icon.className = visual.iconClass;
    if (label) label.textContent = visual.label;
}

function updateEnergyFlowAuxInverterShellyBadge(data, container = document.getElementById('flow-view')) {
    const node = container ? container.querySelector('[data-flow-node="external_pv"]') : null;
    if (!node) return;
    const state = getDirectMarketingAuxInverterShellyState(data) || {};
    const monitor = getDirectMarketingMonitor(data) || {};
    if (Object.keys(state).length) window._directMarketingAuxInverterShellyState = state;
    const pvSource = livePvSourceInfo(data);
    const externalW = pvSource.external;
    const visual = externalPvTopologyVisual(data, {
        configured: node.dataset.externalPvConfigured === '1' || state.ip_configured === true,
        controlAvailable: state.lock_available === true && state.control_available === true
    });
    const capable = visual.visible;
    node.hidden = !capable;
    setEnergyFlowGenerationAggregateVisible(container, capable);
    container.querySelectorAll('#flow-line-external-pv, #flow-dot-external-pv').forEach(line => {
        line.style.display = capable ? '' : 'none';
    });
    if (!capable) return;
    const status = String(state.status || (externalW > 20 ? 'wr_on' : 'unknown'));
    const manualLocked = state.manual_locked === true || status === 'manual_locked';
    const priceLocked = status === 'wr_off' && !manualLocked;
    const wrEnabled = state.desired_wr_on === true || ['wr_on', 'load_unblocked'].includes(status);
    const producing = pvSource.measurementValid && externalW > 20;
    const commandStatus = String(state.command_status || '');
    const remaining = Math.max(0, parseInt(state.switch_lock_remaining_s || 0, 10) || 0);
    const exportConstraintClass = String(monitor.export_constraint_class || state.export_constraint_class || '');
    const exportExecution = monitor.export_execution && typeof monitor.export_execution === 'object'
        ? monitor.export_execution
        : {};
    const exportExecutionState = String(exportExecution.state || '');
    let exportExecutionText = '';
    if (exportExecutionState === 'external_confirmed') {
        exportExecutionText = 'Exportlimit: externer Regler und Netzpunktwirkung bestätigt';
    } else if (exportExecutionState === 'best_effort_storage_absorption') {
        exportExecutionText = 'Exportlimit: nur bestmögliche Speicheraufnahme, nicht extern bestätigt';
    } else if (exportExecutionState === 'violated_unavoidable') {
        exportExecutionText = `Exportlimit nicht einhaltbar: ${flowPlainWatts(exportExecution.violation_w || 0)} Restexport`;
    } else if (exportExecution.requested === true) {
        exportExecutionText = 'Exportlimit angefordert, physische Bestätigung steht aus';
    }
    const value = node.querySelector('#f-val-external-pv');
    const label = node.querySelector('#f-label-external-pv');
    const lockIcon = node.querySelector('#f-external-pv-lock');
    const button = node.querySelector('#f-external-pv-lock-btn');

    if (value) value.textContent = visual.valueText;
    node.classList.toggle('is-producing', producing);
    node.classList.toggle('is-manual-locked', manualLocked);
    node.classList.toggle('is-price-locked', priceLocked);
    const stateColor = manualLocked ? '#dc3545' : (priceLocked ? '#f59e0b' : getFlowColor('external_pv', '#22c55e'));
    container.querySelectorAll('#flow-line-external-pv, #flow-dot-external-pv').forEach(line => line.setAttribute('stroke', stateColor));
    if (!manualLocked && !priceLocked) {
        applyFlowSelectorColor('.node-external-pv', stateColor);
    }
    if (lockIcon) lockIcon.style.display = (manualLocked || priceLocked) ? '' : 'none';

    let labelText = 'Zusatz-WR';
    if (manualLocked) labelText = 'Manuell gesperrt';
    else if (status === 'load_unblocked') labelText = 'Lastfreigabe';
    else if (priceLocked) labelText = 'Negativpreis gesperrt';
    else if (status === 'local_fallback') labelText = 'Lokal gesteuert';
    else if (status === 'http_error') labelText = 'Shelly-Fehler';
    else if (wrEnabled) labelText = 'Aktiv';
    const displayLabel = getFlowLabel('external_pv');
    node.dataset.flowStatus = labelText;
    if (label) label.textContent = displayLabel;

    if (button) {
        const lockAvailable = visual.controlAvailable;
        button.hidden = !lockAvailable;
        button.disabled = !lockAvailable;
        button.setAttribute('aria-pressed', manualLocked ? 'true' : 'false');
        button.title = manualLocked ? `Sperre für ${displayLabel} aufheben` : `${displayLabel} manuell sperren`;
        button.setAttribute('aria-label', button.title);
        const icon = button.querySelector('i');
        if (icon) icon.className = manualLocked ? 'fas fa-lock-open' : 'fas fa-lock';
    }

    const title = [
        `${displayLabel}: ${labelText}`,
        `Leistung: ${visual.valueText}`,
        `Topologie: ${visual.evidenceState} (${visual.topologySource})`,
        !pvSource.measurementValid ? 'Momentanleistung derzeit ungültig oder nicht verfügbar' : '',
        state.price_ct_kwh !== null && state.price_ct_kwh !== undefined ? `Marktpreis: ${Number(state.price_ct_kwh).toLocaleString('de-DE', {maximumFractionDigits: 3})} ct/kWh` : '',
        exportConstraintClass === 'eeg_soft' ? 'EEG-weich: PV-Einspeisung zulässig' : '',
        exportConstraintClass === 'negative_hard' ? 'Negativpreis-hart: Gesamt-Export vermeiden' : '',
        exportExecutionText,
        state.load_w !== null && state.load_w !== undefined ? `Last: ${flowPlainWatts(state.load_w)} / Freigabe ab ${flowPlainWatts(state.unblock_threshold_w || 0)}` : '',
        remaining > 0 ? `Schaltsperre: ${Math.ceil(remaining / 60)} min` : '',
        commandStatus === 'hysteresis_hold' ? 'Zustandswechsel durch Schützschutz zurückgehalten' : '',
        state.error ? `Fehler: ${state.error}` : ''
    ].filter(Boolean).join('\n');
    node.title = title;
}

function updateEnergyFlowPvNodes(data, container = document.getElementById('flow-view')) {
    const pvSource = livePvSourceInfo(data);
    updateEnergyFlowPvSplit(data, container);
    updateEnergyFlowLuoxBadge(data, container);
    updateEnergyFlowAuxInverterShellyBadge(data, container);
    const externalNode = container ? container.querySelector('[data-flow-node="external_pv"]') : null;
    const externalVisible = !!(externalNode && !externalNode.hidden);
    const mainPvW = externalVisible ? pvSource.e3dc : pvSource.total;
    const main = document.getElementById('f-val-pv');
    if (main) main.textContent = flowPlainWatts(mainPvW);
    return {mainPvW, externalPvW: externalVisible ? pvSource.external : 0};
}

function energyFlowConsumptionValidity(data) {
    const known = value => (typeof value === 'number' || (typeof value === 'string' && value.trim() !== ''))
        && Number.isFinite(Number(value));
    return {
        home: known(data.home) && data.house_includes_unknown_wallbox !== true,
        wallbox: !wallboxConfiguredFlag(data, 1) || (!wallboxObservationUnknown(data, 'wb') && known(data.wb)),
        wallbox2: !wallboxConfiguredFlag(data, 2) || (!wallboxObservationUnknown(data, 'wb2') && known(data.wb2)),
        ...(data.climate_power_valid === undefined ? {} : {climate: data.climate_power_valid === true})
    };
}

function updateEnergyFlowAggregates(values = {}, container = document.getElementById('flow-view')) {
    const generationW = Number.isFinite(values.pv) ? Math.max(0, values.pv) + Math.max(0, Number(values.external_pv || 0)) : NaN;
    const consumerKeys = ['home', 'wallbox', 'wallbox2', 'wp', 'hs', 'climate'];
    const validity = values.validity || {};
    const unknownKeys = consumerKeys.filter(key => validity[key] === false || values[key] === null
        || (key === 'home' && values[key] === undefined)
        || (values[key] !== undefined && !Number.isFinite(Number(values[key]))));
    // Bei unbekannten Beiträgen ist die bekannte Teilsumme nur eine Untergrenze.
    const consumptionW = unknownKeys.includes('home') ? null : consumerKeys
        .filter(key => !unknownKeys.includes(key))
        .reduce((sum, key) => sum + (key === 'home' ? Number(values[key]) : Math.max(0, Number(values[key] || 0))), 0);
    const generation = container ? container.querySelector('#f-val-generation') : null;
    const consumption = container ? container.querySelector('#f-val-consumption') : null;
    if (generation) generation.textContent = flowPlainWatts(generationW);
    if (consumption) {
        consumption.textContent = consumptionW === null ? '--'
            : (unknownKeys.length ? '≥ ' : '') + flowPlainWatts(consumptionW);
        consumption.title = unknownKeys.length
            ? `unvollständig: Leistung von ${unknownKeys.map(key => getFlowLabel({wp: 'heatpump', hs: 'heater'}[key] || key)).join(', ')} unbekannt`
            : '';
    }
    return {generationW, consumptionW};
}

function chartRawY(ctx) {
    const raw = ctx ? ctx.raw : null;
    if (raw && typeof raw === 'object' && Object.prototype.hasOwnProperty.call(raw, 'y')) {
        return raw.y;
    }
    if (ctx && ctx.parsed && typeof ctx.parsed === 'object' && Object.prototype.hasOwnProperty.call(ctx.parsed, 'y')) {
        return ctx.parsed.y;
    }
    return raw;
}

function chartRawIndex(ctx) {
    const raw = ctx ? ctx.raw : null;
    if (raw && typeof raw === 'object' && Number.isFinite(Number(raw.x))) {
        return Math.max(0, Math.round(Number(raw.x)));
    }
    return ctx && Number.isFinite(Number(ctx.dataIndex)) ? Math.max(0, Number(ctx.dataIndex)) : 0;
}

function electricityPriceTooltipLabel(ctx, ecoScore = null) {
    const price = chartRawY(ctx);
    let text = ` Preis: ${price !== null && price !== undefined ? price : '--'} ct/kWh`;
    if (Array.isArray(ecoScore)) {
        const idx = Math.min(ecoScore.length - 1, chartRawIndex(ctx));
        const score = idx >= 0 ? ecoScore[idx] : null;
        if (score !== null && score !== undefined) {
            text += ` | Börsenpreis-Index: ${score}`;
        }
    }
    return text;
}

function pushElectricityPriceDataset(datasets, price, yAxisID = 'y2', label = 'Strompreis', options = {}) {
    const series = normalizeElectricityPriceSeries(price);
    if (!series.some(v => v !== null)) {
        return false;
    }
    datasets.push({
        label: label,
        data: series,
        borderColor: options.borderColor || '#8b5cf6',
        backgroundColor: options.backgroundColor || (options.fill ? 'rgba(139, 92, 246, 0.15)' : 'rgba(139, 92, 246, 0)'),
        fill: options.fill === true,
        stepped: 'before',
        tension: 0,
        pointRadius: 0,
        borderWidth: options.borderWidth || 1.5,
        yAxisID: yAxisID,
        spanGaps: false,
        order: options.order || 10
    });
    return true;
}

// --- DIAGRAMM UMSCHALT-LOGIK (ABSOLUTWERTE) ---
let chartFlipNegatives = localStorage.getItem('e3dc_chart_flip') === 'true';
function toggleChartFlip(applyOnly = false) {
    if (applyOnly !== true) {
        chartFlipNegatives = !chartFlipNegatives;
        localStorage.setItem('e3dc_chart_flip', chartFlipNegatives);
    }
    document.querySelectorAll('.btn-chart-flip').forEach(btn => {
        if (chartFlipNegatives) btn.classList.add('active');
        else btn.classList.remove('active');
    });

    if (applyOnly === true) return;

    const modeSelect = document.getElementById('chart-mode-select');
    const isForecast = (modeSelect && modeSelect.value === 'forecast') || window.location.search.includes('seite=forecast');
    const isHybridMobile = window.location.search.includes('seite=hybrid');

    if (isForecast) {
        if (typeof loadJsForecastChart === 'function') loadJsForecastChart('');
    } else if (isHybridMobile) {
        const hist = document.getElementById('mobileHistorySelect');
        const file = hist ? hist.value : '';
        if (typeof loadJsHybridChart === 'function') loadJsHybridChart(currentLiveHours, file);
    } else {
        const hist = document.getElementById('history-select-normal') || document.getElementById('mobileHistorySelect');
        const file = hist ? hist.value : '';
        const modeSelect = document.getElementById('chart-mode-select');
        const modeValue = modeSelect ? modeSelect.value : '';
        if (modeValue === 'hybrid') {
            if (typeof loadJsHybridChart === 'function') loadJsHybridChart(currentLiveHours, file);
        } else if (modeValue === 'price') {
            if (typeof loadJsPriceChart === 'function') loadJsPriceChart(currentLiveHours, file);
        } else {
            if (typeof loadJsLiveChart === 'function') loadJsLiveChart(currentLiveHours, file);
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    toggleChartFlip(true);
    initEnergyFlowLayoutEditor();
});

// Stabile Tages-PV-Prognose – direkt aus PHP (logic.php berechnet, kein Async nötig)
let STABLE_PV_TODAY_KWH = (typeof STABLE_PV_TODAY_KWH_PHP !== 'undefined') ? STABLE_PV_TODAY_KWH_PHP : 0;


let liveLineChart = null;
let _directMarketingForecastChartInstance = null;
let currentLiveHours = 6;
let autoRefreshJsChart = null;
let activeJsChartMode = '';
let jsChartRequestGeneration = 0;
let reloadJsChart = null;

function chartTimestampMs(value) {
    let timestamp = (typeof value === 'number' || (typeof value === 'string' && value.trim() !== ''))
        ? Number(value) : Number.NaN;
    // Sekunden und Millisekunden müssen im unterstützten Kalenderbereich liegen.
    if (Number.isFinite(timestamp) && timestamp >= 946684800 && timestamp <= 2147483647) timestamp *= 1000;
    if (!Number.isSafeInteger(timestamp) || timestamp < 946684800000 || timestamp > 4102444800000) {
        if (typeof console !== 'undefined') console.warn('Ungültiger Diagrammzeitstempel: Achsenpunkt ausgelassen.');
        return null;
    }
    return timestamp;
}

function currentLiveSocForChart() {
    const liveData = window._storageLiveData && typeof window._storageLiveData === 'object'
        ? window._storageLiveData
        : {};
    const houseBattery = liveData.house_battery_soc && typeof liveData.house_battery_soc === 'object'
        ? liveData.house_battery_soc
        : null;
    if (!houseBattery) return null;

    const sourceTimestamp = chartTimestampMs(houseBattery.source_ts);
    const sourceAgeMs = sourceTimestamp === null ? null : Date.now() - sourceTimestamp;
    const declaredAgeRaw = houseBattery.age_s;
    const declaredAgePresent = declaredAgeRaw !== null
        && declaredAgeRaw !== undefined
        && declaredAgeRaw !== '';
    const declaredAgeS = !declaredAgePresent
        ? Number.NaN
        : Number(declaredAgeRaw);
    const computedAgeS = sourceAgeMs === null ? null : sourceAgeMs / 1000;
    if (sourceAgeMs === null
        || sourceAgeMs < -5000
        || sourceAgeMs > 5 * 60 * 1000
        || (declaredAgePresent && !Number.isFinite(declaredAgeS))
        || (Number.isFinite(declaredAgeS) && (declaredAgeS < 0 || declaredAgeS > 5 * 60))
        || (Number.isFinite(declaredAgeS)
            && computedAgeS !== null
            && Math.abs(computedAgeS - declaredAgeS) > 30)
    ) {
        return null;
    }

    const value = parseFloat(houseBattery.value);
    return Number.isFinite(value) && value >= 0 && value <= 100 ? value : null;
}

function currentSocMarkerForTimestamps(timestamps, maxDistanceMs = 30 * 60 * 1000) {
    const soc = currentLiveSocForChart();
    const normalized = Array.isArray(timestamps) ? timestamps.map(chartTimestampMs) : [];
    const data = normalized.map(() => null);
    if (soc === null || normalized.length === 0) return {soc: null, data, index: -1};

    const nowMs = Date.now();
    let nearestIndex = -1;
    let nearestDistance = Number.POSITIVE_INFINITY;
    normalized.forEach((timestamp, index) => {
        if (timestamp === null) return;
        const distance = Math.abs(timestamp - nowMs);
        if (distance < nearestDistance) {
            nearestDistance = distance;
            nearestIndex = index;
        }
    });
    if (nearestIndex < 0 || nearestDistance > maxDistanceMs) return {soc, data, index: -1};
    data[nearestIndex] = soc;
    return {soc, data, index: nearestIndex};
}

function directMarketingSocDisplayPoints(view) {
    if (!view || view.active !== true || view.state !== 'complete'
        || !Array.isArray(view.slots) || !view.slots.length) return [];
    const points = [];
    const append = (x, y) => {
        if (!Number.isFinite(x) || !Number.isFinite(y)) return;
        const last = points[points.length - 1];
        if (last && last.x === x) return;
        points.push({x, y});
    };
    for (const slot of view.slots) {
        const anchor = slot.provenance?.integration_anchor_ts_ms;
        const projectionStart = slot.projectionEffectiveStartTs;
        const start = Number.isFinite(anchor) && anchor >= slot.startTs && anchor < slot.endTs
            ? anchor : (Number.isFinite(projectionStart) && projectionStart >= slot.startTs
                && projectionStart < slot.endTs ? projectionStart : slot.startTs);
        const projectedEnd = start + slot.projectionEffectiveDurationS * 1000;
        const end = Number.isFinite(slot.projectionEffectiveDurationS)
            && projectedEnd > start && projectedEnd <= slot.endTs ? projectedEnd : slot.endTs;
        append(slot.startTs, slot.socStartPct);
        append(start, slot.socStartPct);
        append(end, slot.socEndPct);
        append(slot.endTs, slot.socEndPct);
    }
    return points;
}

function directMarketingSocProjectionForTimestamps(view, timestamps = []) {
    const points = directMarketingSocDisplayPoints(view);
    if (points.length < 2 || !Array.isArray(timestamps) || !timestamps.length) return null;
    const sampled = new Set(timestamps.map(chartTimestampMs));
    // SoC verbindet die unveränderten Bilanz-Eckpunkte. Teilintervalle beginnen
    // erst am belegten Integrationsanker; außerhalb des Plans bleibt eine Lücke.
    const projection = timestamps.map(value => {
        const timestamp = chartTimestampMs(value);
        if (timestamp === null || timestamp < points[0].x
            || timestamp > points[points.length - 1].x) return null;
        const slot = view.slots.find(item => timestamp >= item.startTs && timestamp < item.endTs);
        if (slot) {
            const anchor = slot.provenance?.integration_anchor_ts_ms;
            const partialStart = Number.isFinite(anchor) ? anchor : slot.projectionEffectiveStartTs;
            const partialEnd = Number.isFinite(slot.projectionEffectiveDurationS)
                && Number.isFinite(partialStart) ? partialStart + slot.projectionEffectiveDurationS * 1000 : null;
            // Fehlt ein Teilslot-Anker im gröberen Darstellungsraster, wird die
            // betroffene Strecke ausgelassen. Keine Ladebewegung vor dem Anker.
            if (Number.isFinite(partialStart) && partialStart > slot.startTs
                && partialStart < slot.endTs && !sampled.has(partialStart)
                && timestamp < partialStart) return null;
            if (Number.isFinite(partialEnd) && partialEnd < slot.endTs
                && !sampled.has(partialEnd) && timestamp < partialEnd) return null;
        }
        const rightIndex = points.findIndex(point => point.x >= timestamp);
        const right = points[rightIndex];
        if (!right) return null;
        if (right.x === timestamp || rightIndex === 0) return right.y;
        const left = points[rightIndex - 1];
        return left.y + (right.y - left.y) * (timestamp - left.x) / (right.x - left.x);
    });
    return projection.some(Number.isFinite) ? projection : null;
}

function directMarketingPvDisplayStyle(data, weather = false) {
    const smooth = {tension: 0.3, cubicInterpolationMode: 'monotone', stepped: false, spanGaps: false};
    if (weather || data?.direct_marketing_enabled !== true) return smooth;
    const slots = data.direct_marketing_trajectory?.slots;
    if (!Array.isArray(slots) || !slots.length) return {tension: 0, stepped: 'after', spanGaps: false};
    const displayed = directMarketingOperatingPvSeries(data);
    if (!['complete', 'partial'].includes(displayed.state)) return {tension: 0, stepped: 'after', spanGaps: false};
    const visiblePoints = new Map(data.timestamps.map((timestamp, index) => [timestamp, displayed.operating[index]]));
    let previous = null;
    for (const slot of slots) {
        if (!visiblePoints.has(slot.start_ts_ms) || visiblePoints.get(slot.start_ts_ms) === null) {
            // Eine validierte Preis-/Prognoselücke bleibt durch spanGaps:false
            // offen. Die nächste belegte Teilstrecke beginnt unabhängig davon.
            previous = null;
            continue;
        }
        const projection = slot?.pv_operating_projection;
        if (!projection || typeof projection.external_ac_off !== 'boolean'
            || typeof projection.external_ac_off_basis !== 'string') {
            return {tension: 0, stepped: 'after', spanGaps: false};
        }
        const current = JSON.stringify([projection.external_ac_off, projection.external_ac_off_basis,
            projection.e3dc_export_limit_w ?? null, projection.e3dc_export_limit_basis ?? null]);
        if (previous !== null && current !== previous) return {tension: 0, stepped: 'after', spanGaps: false};
        previous = current;
    }
    // Nur die Linie wird verbunden. Intervallwerte und Energiesummen bleiben
    // unverändert; Preiswechsel und Abschaltgrenzen behalten ihre Stufen.
    return smooth;
}

function buildCompactChartTimeContext(timestamps, fallbackLabels, gridColor, textColor, isDarkMode, maxTicksLimit = 8, gridOptions = {}) {
    const sourceTimestamps = Array.isArray(timestamps) ? timestamps : [];
    const sourceLabels = Array.isArray(fallbackLabels) ? fallbackLabels : [];
    const count = Math.max(sourceTimestamps.length, sourceLabels.length);
    const dateFormatter = new Intl.DateTimeFormat('de-DE', {
        timeZone: 'Europe/Berlin', weekday: 'short', day: '2-digit', month: '2-digit'
    });
    const dayKeyFormatter = new Intl.DateTimeFormat('sv-SE', {
        timeZone: 'Europe/Berlin', year: 'numeric', month: '2-digit', day: '2-digit'
    });
    const timeFormatter = new Intl.DateTimeFormat('de-DE', {
        timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
    });
    let zoneFormatter;
    try {
        zoneFormatter = new Intl.DateTimeFormat('de-DE', {
            timeZone: 'Europe/Berlin', timeZoneName: 'shortOffset'
        });
    } catch (error) {
        zoneFormatter = new Intl.DateTimeFormat('de-DE', {
            timeZone: 'Europe/Berlin', timeZoneName: 'short'
        });
    }
    const baseTimeLabels = [];
    const localSlotKeys = [];
    const zoneLabels = [];
    const localSlotCounts = new Map();
    const dateParts = [];
    const normalizedTimestamps = [];

    for (let index = 0; index < count; index += 1) {
        const timestamp = chartTimestampMs(sourceTimestamps[index]);
        const date = timestamp !== null ? new Date(timestamp) : null;
        const validDate = date && Number.isFinite(date.getTime());
        const dayKey = validDate ? dayKeyFormatter.format(date) : '';
        const datePart = validDate ? dateFormatter.format(date) : '';
        const timeLabel = validDate ? timeFormatter.format(date) : String(sourceLabels[index] || '');
        const localSlotKey = validDate ? `${dayKey}|${timeLabel}` : '';
        const zonePart = validDate
            ? zoneFormatter.formatToParts(date).find(part => part.type === 'timeZoneName')
            : null;
        normalizedTimestamps.push(validDate ? timestamp : null);
        if (localSlotKey) {
            if (!localSlotCounts.has(localSlotKey)) localSlotCounts.set(localSlotKey, new Set());
            localSlotCounts.get(localSlotKey).add(zonePart ? zonePart.value : '');
        }
        baseTimeLabels.push(timeLabel);
        localSlotKeys.push(localSlotKey);
        zoneLabels.push(zonePart ? zonePart.value : '');
        dateParts.push(datePart);
    }

    const timeLabels = baseTimeLabels.map((timeLabel, index) => (
        localSlotKeys[index]
        && localSlotCounts.get(localSlotKeys[index]).size > 1
        && zoneLabels[index]
            ? `${timeLabel} ${zoneLabels[index]}`
            : timeLabel
    ));
    const dateTimeLabels = timeLabels.map((timeLabel, index) => (
        dateParts[index] ? `${dateParts[index]} ${timeLabel}` : timeLabel
    ));

    const boundedTickLimit = Math.max(2, Number(maxTicksLimit) || 8);
    const tickLabels = new Map();
    const midnightTicks = new Set();
    const chronological = count > 1 && normalizedTimestamps.length === count
        && normalizedTimestamps.every((timestamp, index) => Number.isFinite(timestamp)
            && (index === 0 || timestamp > normalizedTimestamps[index - 1]));

    return {
        labels: timeLabels,
        tooltipTitle: items => {
            if (!items || !items.length) return '';
            const index = items[0].dataIndex;
            return dateTimeLabels[index] || timeLabels[index] || '';
        },
        xScale: {
            type: 'category',
            offset: false,
            afterBuildTicks: scale => {
                if (!scale || !Array.isArray(scale.ticks)) return;
                tickLabels.clear();
                midnightTicks.clear();
                const min = Math.max(0, Number(scale.min) || 0);
                const max = Math.min(count - 1, Number(scale.max) || 0);
                const timestampAt = index => {
                    const low = Math.floor(index), high = Math.ceil(index);
                    return normalizedTimestamps[low]
                        + (normalizedTimestamps[high] - normalizedTimestamps[low]) * (index - low);
                };
                const fixedClockGrid = chronological && max > min;
                let candidates;
                if (fixedClockGrid) {
                    const from = timestampAt(min), until = timestampAt(max);
                    const hours = (until - from) / 3600000;
                    const steps = [1 / 60, 5 / 60, 0.25, 0.5, 1, 3, 6, 12, 24];
                    const adaptiveStep = steps.find(step => step >= hours / 8) || 24;
                    const requestedStep = Number(gridOptions.tickStepHours);
                    const stepHours = requestedStep > 0 && hours >= requestedStep * 2
                        ? requestedStep : adaptiveStep;
                    const stepMinutes = Math.max(1, Math.round(stepHours * 60));
                    // Das Raster folgt der lokalen Uhrzeit, auch an Zeitumstellungstagen.
                    // Zwischen Messpunkten wird nur die Achsenposition interpoliert.
                    const increment = Math.min(stepMinutes, 60) * 60000;
                    candidates = [];
                    let low = Math.floor(min);
                    for (let timestamp = Math.ceil(from / increment) * increment; timestamp <= until; timestamp += increment) {
                        const date = new Date(timestamp);
                        const timeLabel = timeFormatter.format(date);
                        const [hour, minute] = timeLabel.split(':').map(Number);
                        if ((hour * 60 + minute) % stepMinutes !== 0) continue;
                        while (low + 1 < count && normalizedTimestamps[low + 1] < timestamp) low += 1;
                        const high = Math.min(count - 1, low + 1);
                        const value = low + (timestamp - normalizedTimestamps[low])
                            / (normalizedTimestamps[high] - normalizedTimestamps[low]);
                        const localKey = `${dayKeyFormatter.format(date)}|${timeLabel}`;
                        const zone = zoneFormatter.formatToParts(date).find(part => part.type === 'timeZoneName');
                        candidates.push({value, timeLabel, datePart: dateFormatter.format(date),
                            localKey, zone: zone ? zone.value : '', midnight: hour === 0 && minute === 0});
                    }
                    const repeatedSlots = new Map();
                    candidates.forEach(tick => repeatedSlots.set(tick.localKey, (repeatedSlots.get(tick.localKey) || 0) + 1));
                    candidates.forEach(tick => {
                        if (repeatedSlots.get(tick.localKey) > 1 && tick.zone) tick.timeLabel += ` ${tick.zone}`;
                    });
                } else {
                    // Ohne belastbare Zeitstempel bleiben vorhandene Beschriftungen erhalten.
                    candidates = scale.ticks.map(tick => ({value: Number(tick.value),
                        timeLabel: timeLabels[tick.value] || '', datePart: dateParts[tick.value] || '', midnight: false}));
                }
                const widths = [scale.width, scale.maxWidth, scale.chart && scale.chart.width]
                    .map(Number).filter(value => Number.isFinite(value) && value > 0);
                const width = widths.length ? Math.min(...widths) : 300;
                const font = scale.options && scale.options.ticks && scale.options.ticks.font || {};
                const fontSize = Number(font.size) || 12;
                const ctx = scale.ctx;
                if (ctx && ctx.save) ctx.save();
                if (ctx) ctx.font = `${font.style || 'normal'} ${font.weight || ''} ${fontSize}px ${font.family || 'Arial'}`;
                const positions = candidates.map((tick, index) => {
                    const label = (index === 0 || tick.midnight) && tick.datePart
                        ? [tick.datePart, tick.timeLabel] : [tick.timeLabel];
                    const labelWidth = Math.max(...label.map(line => ctx && ctx.measureText
                        ? ctx.measureText(line).width : line.length * fontSize * 0.6));
                    if (tick.midnight) midnightTicks.add(tick.value);
                    return {tick, label, x: (tick.value - min) * width / Math.max(1, max - min), width: labelWidth};
                });
                if (ctx && ctx.restore) ctx.restore();
                // Nur Text wird bei Platzmangel ausgedünnt; feste Rasterlinien bleiben.
                const selected = [];
                const add = candidate => {
                    if (candidate && selected.length < boundedTickLimit && selected.every(other =>
                        Math.abs(candidate.x - other.x) >= (candidate.width + other.width) / 2 + 18
                    )) selected.push(candidate);
                };
                positions.filter(candidate => candidate.tick.midnight).forEach(add);
                add(positions[0]);
                positions.forEach(add);
                candidates.forEach(tick => tickLabels.set(tick.value, ''));
                selected.forEach(candidate => tickLabels.set(candidate.tick.value, candidate.label));
                scale.ticks = (fixedClockGrid ? candidates : selected.map(candidate => candidate.tick)
                    .sort((left, right) => left.value - right.value)).map(tick => ({value: tick.value}));
            },
            grid: {
                // Auch gemischte Balken-/Liniencharts markieren die Uhrzeit selbst.
                offset: false,
                color: ctx => {
                    const dark = typeof DARK_MODE !== 'undefined' ? DARK_MODE : isDarkMode;
                    if (midnightTicks.has(Number(ctx && ctx.tick && ctx.tick.value))) {
                        return dark ? 'rgba(148, 163, 184, 0.65)' : 'rgba(100, 116, 139, 0.5)';
                    }
                    return typeof DARK_MODE !== 'undefined' ? (dark ? '#333' : '#e9ecef') : gridColor;
                },
                lineWidth: ctx => midnightTicks.has(Number(ctx && ctx.tick && ctx.tick.value)) ? 2 : 1
            },
            ticks: {
                color: textColor,
                autoSkip: false,
                maxRotation: 0,
                callback: value => tickLabels.get(Number(value)) || ''
            }
        }
    };
}

function renderDirectMarketingForecastChart(data = {}, options = {}) {
    const surface = document.getElementById('directMarketingForecastSurface');
    const primarySurface = document.getElementById('primaryChartSurface');
    const canvas = document.getElementById('directMarketingForecastChart');
    const stateEl = document.getElementById('directMarketingForecastState');
    const view = directMarketingTrajectoryViewModel(data);
    // Die physikalische Standard-Prognose bleibt immer die sichtbare Fläche.
    // Eine vollständige DV-Trajektorie ersetzt dort ausschließlich die
    // geplante SoC-Linie; diese alte Exklusivfläche bleibt daher verborgen.
    const showDirectMarketing = false;
    if (showDirectMarketing || view.active !== true) clearForecastProjectionStatus();
    if (primarySurface) primarySurface.style.display = showDirectMarketing ? 'none' : '';
    if (!surface || !canvas) return view;
    if (!showDirectMarketing) {
        surface.style.display = 'none';
        if (stateEl) stateEl.textContent = '';
        if (_directMarketingForecastChartInstance) {
            _directMarketingForecastChartInstance.destroy();
            _directMarketingForecastChartInstance = null;
        }
        return view;
    }
    surface.style.display = '';
    if (_directMarketingForecastChartInstance) {
        _directMarketingForecastChartInstance.destroy();
        _directMarketingForecastChartInstance = null;
    }
    if (!['complete', 'actions_only'].includes(view.state) || typeof Chart === 'undefined') {
        if (stateEl) {
            const currentSoc = currentLiveSocForChart();
            const currentSocText = currentSoc !== null ? ` · aktueller SoC ${currentSoc.toFixed(1)}%` : '';
            stateEl.textContent = ['complete', 'actions_only'].includes(view.state)
                ? 'Diagrammbibliothek nicht verfügbar'
                : `EVIDENCE_LIMIT: ${view.reasonCode || 'DV-Trajektorie unvollständig'}${currentSocText}`;
        }
        return view;
    }
    const pointTimestamps = Array.from(new Set(
        view.slots.map(slot => slot.startTs)
            .concat(view.slots
                .filter(slot => slot.plannedRole === 'projection' && Number.isFinite(slot.projectionEffectiveStartTs))
                .map(slot => slot.projectionEffectiveStartTs))
            .concat(directMarketingSocDisplayPoints(view).map(point => point.x))
            .concat([view.slots[view.slots.length - 1].endTs])
    )).sort((left, right) => left - right);
    const slotIndexForTimestamp = timestamp => view.slots.findIndex(slot => slot.startTs <= timestamp && timestamp < slot.endTs);
    const seriesForPoints = (values, projectionOnly = false) => pointTimestamps.map(timestamp => {
        const slotIndex = slotIndexForTimestamp(timestamp);
        if (slotIndex < 0) return null;
        const slot = view.slots[slotIndex];
        if (projectionOnly && !(slot.plannedRole === 'projection'
            && Number.isFinite(slot.projectionEffectiveStartTs)
            && Number.isFinite(slot.projectionEffectiveDurationS)
            && timestamp >= slot.projectionEffectiveStartTs
            && timestamp < slot.projectionEffectiveStartTs + slot.projectionEffectiveDurationS * 1000)) return null;
        return values[slotIndex] ?? null;
    });
    const socForPoints = directMarketingSocProjectionForTimestamps(view, pointTimestamps);
    const isDark = document.documentElement.getAttribute('data-bs-theme') === 'dark';
    const tickColor = isDark ? '#adb5bd' : '#6c757d';
    const gridColor = isDark ? 'rgba(255,255,255,0.08)' : 'rgba(0,0,0,0.07)';
    const timeContext = buildCompactChartTimeContext(pointTimestamps, [], gridColor, tickColor, isDark, 8, {tickStepHours: 12});
    const currentSoc = currentSocMarkerForTimestamps(pointTimestamps);
    if (stateEl) {
        const currentSocText = currentSoc.soc !== null ? ` · aktueller SoC ${currentSoc.soc.toFixed(1)}%` : '';
        stateEl.textContent = view.state === 'actions_only'
            ? `SoC-Prognose EVIDENCE_LIMIT · nur ausgewählte Planaktionen${currentSocText}`
            : `Kanonischer DV-Plan · keine Runtime-/Wirkbestätigung${currentSocText}`;
    }
    const showSocAxis = view.state === 'complete' || currentSoc.index >= 0;
    _directMarketingForecastChartInstance = new Chart(canvas, {
        type: 'line',
        data: {labels: timeContext.labels, datasets: [
            ...(view.state === 'complete' ? [{label: 'DV-SoC-Prognose', data: socForPoints, borderColor: '#8b5cf6', backgroundColor: 'rgba(139,92,246,0.08)', borderWidth: 2.5, pointRadius: 0, tension: 0, stepped: false, spanGaps: false, yAxisID: 'ySoc', order: 1}] : []),
            ...(currentSoc.index >= 0 ? [{label: 'Aktueller SoC (Messwert)', data: currentSoc.data, showLine: false, borderColor: '#22c55e', backgroundColor: '#22c55e', pointRadius: 6, pointHoverRadius: 8, pointStyle: 'circle', yAxisID: 'ySoc', order: 0}] : []),
            {label: 'PV speichern (Plan)', data: seriesForPoints(view.series.pvStoreW).map(value => value === null ? null : value / 1000), type: 'bar', borderColor: '#3b82f6', backgroundColor: 'rgba(59,130,246,0.38)', borderWidth: 1, borderSkipped: false, yAxisID: 'yPower', order: 3},
            {label: 'Wirtschaftlicher Export (Plan)', data: seriesForPoints(view.series.economicExportW).map(value => value === null ? null : value / 1000), type: 'bar', borderColor: '#10b981', backgroundColor: 'rgba(16,185,129,0.38)', borderWidth: 1, borderSkipped: false, yAxisID: 'yPower', order: 3},
            {label: 'Headroom-Export (Prognose, keine Ausführung)', data: seriesForPoints(view.series.headroomProjectionW, true).map(value => value === null ? null : value / 1000), type: 'bar', borderColor: '#06b6d4', backgroundColor: 'rgba(6,182,212,0.28)', borderWidth: 1, borderDash: [4, 3], borderSkipped: false, yAxisID: 'yPower', order: 4},
            {label: 'Laden gesperrt / Halten (Plan)', data: seriesForPoints(view.series.chargeBlock), type: 'bar', borderColor: '#f59e0b', backgroundColor: 'rgba(245,158,11,0.16)', borderWidth: 0, borderSkipped: false, barPercentage: 1, categoryPercentage: 1, yAxisID: 'yState', order: 10}
        ]},
        options: {
            responsive: true, maintainAspectRatio: false, animation: false,
            interaction: {mode: 'index', intersect: false},
            plugins: {
                legend: {display: true, position: 'top', labels: {color: tickColor, boxWidth: 12, font: {size: 11}}},
                tooltip: {callbacks: {
                    title: timeContext.tooltipTitle,
                    label: ctx => {
                        const label = ctx.dataset && ctx.dataset.label ? ctx.dataset.label : '';
                        if (ctx.raw === null) return '';
                        if (label === 'DV-SoC-Prognose') return `DV-SoC: ${Number(ctx.raw).toFixed(1)}%`;
                        if (label === 'Aktueller SoC (Messwert)') return `Aktueller SoC: ${Number(ctx.raw).toFixed(1)}%`;
                        if (label === 'Laden gesperrt / Halten (Plan)') return label;
                        return `${label}: ${Number(ctx.raw).toFixed(2)} kW`;
                    }
                }}
            },
            scales: {
                x: timeContext.xScale,
                ...(showSocAxis ? {ySoc: {type: 'linear', position: 'left', min: 0, max: 100, ticks: {color: '#8b5cf6', callback: value => value + '%'}, grid: {color: gridColor}}} : {}),
                yPower: {type: 'linear', position: 'right', min: 0, ticks: {color: tickColor, callback: value => value + ' kW'}, grid: {display: false}},
                yState: {type: 'linear', display: false, min: 0, max: 1, grid: {display: false}}
            }
        }
    });
    return view;
}

function stopAutoRefreshJsChart() {
    if (autoRefreshJsChart !== null) {
        clearInterval(autoRefreshJsChart);
        autoRefreshJsChart = null;
    }
}

function activateJsChartMode(mode) {
    const normalizedMode = String(mode || '');
    if (activeJsChartMode !== normalizedMode) {
        activeJsChartMode = normalizedMode;
        reloadJsChart = null;
        jsChartRequestGeneration += 1;
        stopAutoRefreshJsChart();
    }
    return jsChartRequestGeneration;
}

function beginJsChartRequest(mode, reload = null) {
    activateJsChartMode(mode);
    reloadJsChart = reload;
    stopAutoRefreshJsChart();
    jsChartRequestGeneration += 1;
    return jsChartRequestGeneration;
}

function isCurrentJsChartRequest(mode, requestGeneration) {
    return activeJsChartMode === mode && jsChartRequestGeneration === requestGeneration;
}

/** PV-Verlauf je Farmgerät und String, benannt wie der Gerätekreis; Strings ohne Leistung (nicht belegt) entfallen. */
function farmStringDatasets(data) {
    const colors = ['#fd7e14', '#e83e8c', '#8b5cf6', '#38bdf8', '#22c55e', '#94a3b8'];
    return (Array.isArray(data.farm_strings) ? data.farm_strings : []).filter(row => chartSeriesHasMagnitude(row.w, 0)).map((row, idx) => ({
        label: `${getFlowLabel('farm_' + row.slot)} · String ${row.string}`, data: row.w, borderColor: colors[idx % colors.length],
        borderDash: Number(row.slot) % 2 ? [5, 5] : [2, 3], tension: 0.3, pointRadius: 0, borderWidth: 2
    }));
}

function scheduleJsChartAutoRefresh(mode, requestGeneration, callback) {
    if (!isCurrentJsChartRequest(mode, requestGeneration)) return;
    stopAutoRefreshJsChart();
    autoRefreshJsChart = setInterval(() => {
        if (isCurrentJsChartRequest(mode, requestGeneration)) callback();
    }, 60000);
}

function loadJsLiveChart(hours, file = null) {
    renderDirectMarketingForecastChart({direct_marketing_enabled: false});
    const requestGeneration = beginJsChartRequest('live', () => loadJsLiveChart(hours, file));
    currentLiveHours = hours;

    let url = 'get_chart_data.php?hours=' + hours;
    if (file) url += '&file=' + encodeURIComponent(file);

    fetch(url)
        .then(r => r.json())
        .then(data => {
            if (!isCurrentJsChartRequest('live', requestGeneration)) return;
            if (data.error) return;

            // Forecast-SoC ist eine geplante Kurve, keine BMS-Messreihe.
            if (data.soc && data.bat) {
                data.soc = applyPhysicalSocFilter(data.soc, data.bat);
            }

            const isDarkMode = typeof DARK_MODE !== 'undefined' ? DARK_MODE : true;
            const textColor = isDarkMode ? '#aaa' : '#666';
            const gridColor = isDarkMode ? '#333' : '#e9ecef';

            const mapFlip = (arr) => chartFlipNegatives && arr ? arr.map(value => {
                const n = e3dcFiniteNumberOrNull(value);
                return n === null ? null : Math.abs(n);
            }) : arr;
            const dashIfNeg = (arr) => (ctx) => {
                if (ctx.p0DataIndex === undefined) return undefined;
                const p0 = arr ? e3dcFiniteNumberOrNull(arr[ctx.p0DataIndex]) : null;
                const p1 = arr ? e3dcFiniteNumberOrNull(arr[ctx.p1DataIndex]) : null;
                return chartFlipNegatives && ((p0 !== null && p0 < 0) || (p1 !== null && p1 < 0)) ? [4, 4] : undefined;
            };

            let datasets = [];
            let yAxes = { y: { type: 'linear', display: true, position: 'left', grid: { color: gridColor }, ticks: { color: textColor } } };

            if (CURRENT_VIEW === 'pv') {
                const hasExternalPv = chartSeriesHasMagnitude(data.pv_external_w);
                datasets = [
                    { label: 'Sonne Gesamt', data: data.pv, borderColor: getFlowColor('pv', '#ffc107'), backgroundColor: flowColorAlpha('pv', 0.15, '#ffc107'), fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2 }
                ];
                if (hasExternalPv) {
                    datasets.push(
                        { label: 'E3DC-PV', data: data.pv_e3dc_w, borderColor: '#f59e0b', borderDash: [3, 3], tension: 0.3, pointRadius: 0, borderWidth: 2 },
                        { label: 'Zusatz-WR (E3DC-Messung)', data: data.pv_external_w, borderColor: '#22c55e', borderDash: [6, 4], tension: 0.3, pointRadius: 0, borderWidth: 2 }
                    );
                }
                // Farm: Strings der einzelnen Geräte. Der Farm Controller selbst meldet meist keine; seine leeren Reihen entfallen dann.
                const farmStrings = farmStringDatasets(data);
                if (!farmStrings.length || chartSeriesHasMagnitude(data.dc0_w) || chartSeriesHasMagnitude(data.dc1_w)) datasets.push(
                    { label: 'String 1', data: data.dc0_w, borderColor: '#fd7e14', borderDash: [5, 5], tension: 0.3, pointRadius: 0, borderWidth: 2 },
                    { label: 'String 2', data: data.dc1_w, borderColor: '#e83e8c', borderDash: [5, 5], tension: 0.3, pointRadius: 0, borderWidth: 2 }
                );
                datasets.push(...farmStrings);
                // Strings des Zusatzwechselrichters (Direktlesung), nur wenn Werte vorliegen.
                [['ext_mppt1_w', 'Zusatz-WR String 1', '#16a34a'], ['ext_mppt2_w', 'Zusatz-WR String 2', '#0d9488'], ['ext_mppt3_w', 'Zusatz-WR String 3', '#65a30d']].forEach(([key, label, color]) => {
                    if (chartSeriesHasFiniteValue(data[key])) datasets.push({ label, data: data[key], borderColor: color, borderDash: [2, 3], tension: 0.3, pointRadius: 0, borderWidth: 1.5 });
                });
            } else if (CURRENT_VIEW === 'grid') {
                const gridPhaseDatasets = [];
                if (chartSeriesHasFiniteValue(data.grid_p1)) gridPhaseDatasets.push({ label: 'L1', data: mapFlip(data.grid_p1), borderColor: '#8b5cf6', tension: 0.3, pointRadius: 0, borderWidth: 1.5, segment: { borderDash: dashIfNeg(data.grid_p1) } });
                if (chartSeriesHasFiniteValue(data.grid_p2)) gridPhaseDatasets.push({ label: 'L2', data: mapFlip(data.grid_p2), borderColor: '#ec4899', tension: 0.3, pointRadius: 0, borderWidth: 1.5, segment: { borderDash: dashIfNeg(data.grid_p2) } });
                if (chartSeriesHasFiniteValue(data.grid_p3)) gridPhaseDatasets.push({ label: 'L3', data: mapFlip(data.grid_p3), borderColor: '#14b8a6', tension: 0.3, pointRadius: 0, borderWidth: 1.5, segment: { borderDash: dashIfNeg(data.grid_p3) } });
                // Phasenleistung des Zusatzwechselrichters (Direktlesung), nur wenn Werte vorliegen.
                [['ext_pv_p1', 'Zusatz-WR L1', '#a78bfa'], ['ext_pv_p2', 'Zusatz-WR L2', '#f9a8d4'], ['ext_pv_p3', 'Zusatz-WR L3', '#5eead4']].forEach(([key, label, color]) => {
                    if (chartSeriesHasFiniteValue(data[key])) gridPhaseDatasets.push({ label, data: data[key], borderColor: color, borderDash: [2, 3], tension: 0.3, pointRadius: 0, borderWidth: 1.5 });
                });
                datasets = [
                    { label: 'Netz Gesamt', data: mapFlip(data.grid), borderColor: getFlowColor('grid', '#6c757d'), backgroundColor: flowColorAlpha('grid', 0.15, '#6c757d'), fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2, segment: { borderDash: dashIfNeg(data.grid) } },
                    { label: 'WR Gesamt', data: mapFlip(data.ac_total), borderColor: '#ffc107', borderDash: [5, 5], tension: 0.3, pointRadius: 0, borderWidth: 2, segment: { borderDash: dashIfNeg(data.ac_total) } },
                    ...gridPhaseDatasets
                ];
            } else if (CURRENT_VIEW === 'wb' || CURRENT_VIEW === 'wb2') {
                const isWb2View = CURRENT_VIEW === 'wb2';
                const wbTotal = isWb2View ? (data.wb2 || []) : (data.wb || []);
                const wbP1 = isWb2View ? (data.wb2_p1 || []) : (data.wb_p1 || []);
                const wbP2 = isWb2View ? (data.wb2_p2 || []) : (data.wb_p2 || []);
                const wbP3 = isWb2View ? (data.wb2_p3 || []) : (data.wb_p3 || []);
                const wbLabel = isWb2View ? 'Wallbox 2' : 'Wallbox 1';
                const wbColor = getFlowColor(isWb2View ? 'wallbox2' : 'wallbox', isWb2View ? '#34d399' : '#2ecc71');
                datasets = [
                    { label: wbLabel, data: wbTotal, borderColor: wbColor, backgroundColor: flowColorAlpha(isWb2View ? 'wallbox2' : 'wallbox', 0.15, wbColor), fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2 },
                    { label: 'L1', data: wbP1, borderColor: '#8b5cf6', tension: 0.3, pointRadius: 0, borderWidth: 1.5 },
                    { label: 'L2', data: wbP2, borderColor: '#ec4899', tension: 0.3, pointRadius: 0, borderWidth: 1.5 },
                    { label: 'L3', data: wbP3, borderColor: '#14b8a6', tension: 0.3, pointRadius: 0, borderWidth: 1.5 }
                ];
            } else if (CURRENT_VIEW === 'bat') {
                datasets = [
                    { label: 'Batterie Leistung', data: mapFlip(data.bat), borderColor: getFlowColor('battery', '#198754'), backgroundColor: flowColorAlpha('battery', 0.15, '#198754'), fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNeg(data.bat) } },
                    { label: 'Spannung', data: data.bat_v, borderColor: '#f59e0b', tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y1' },
                    { label: 'Strom', data: mapFlip(data.bat_a), borderColor: '#0ea5e9', tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y2', segment: { borderDash: dashIfNeg(data.bat_a) } }
                ];
                if (data.bat1_v && data.bat1_v.some(v => v !== null && v > 0)) {
                    datasets.push({ label: 'Spannung K2', data: data.bat1_v, borderColor: '#fbbf24', borderDash: [4, 4], tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y1' });
                    datasets.push({ label: 'Strom K2', data: data.bat1_a, borderColor: '#38bdf8', borderDash: [4, 4], tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y2' });
                }
                yAxes['y1'] = { type: 'linear', display: true, position: 'right', grid: { drawOnChartArea: false }, ticks: { color: textColor } };
                yAxes['y2'] = { type: 'linear', display: true, position: 'right', grid: { drawOnChartArea: false }, ticks: { color: textColor } };
            } else if (CURRENT_VIEW === 'hs') {
                datasets = [{ label: 'Heizstab Leistung (W)', data: data.hs || [], borderColor: getFlowColor('heater', '#fd7e14'), backgroundColor: flowColorAlpha('heater', 0.15, '#fd7e14'), fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y' }];
            } else if (CURRENT_VIEW === 'climate') {
                datasets = [{ label: 'Klima Leistung (W)', data: data.climate || [], borderColor: getFlowColor('climate', '#38bdf8'), backgroundColor: flowColorAlpha('climate', 0.16, '#38bdf8'), fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y' }];
                datasets.push(...climateMeterHistoryDatasets(data));
            } else if (CURRENT_VIEW === 'wp') {
                datasets = [{ label: 'WP Leistung (W)', data: data.wp, borderColor: getFlowColor('heatpump', '#f97316'), backgroundColor: flowColorAlpha('heatpump', 0.16, '#f97316'), fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y' }];
                if (data.wp_vl && data.wp_vl.some(v => v !== null)) {
                    datasets.push({ label: 'Vorlauf (°C)', data: data.wp_vl, borderColor: '#ef4444', tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y1' });
                    datasets.push({ label: 'Rücklauf (°C)', data: data.wp_rl, borderColor: '#3b82f6', tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y1' });
                    datasets.push({ label: 'Warmwasser (°C)', data: data.wp_ww, borderColor: '#f59e0b', tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y1' });
                    datasets.push({ label: 'Außentemp. (°C)', data: data.wp_at, borderColor: '#10b981', borderDash: [4, 4], tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y1' });
                }
                if (data.wp_kaelte && data.wp_kaelte.some(v => v !== null)) {
                    datasets.push({ label: 'Kältespeicher (°C)', data: data.wp_kaelte, borderColor: '#38bdf8', tension: 0.3, pointRadius: 0, borderWidth: 2.5, yAxisID: 'y1' });
                    if (data.wp_kaelte_soll && data.wp_kaelte_soll.some(v => v !== null)) {
                        datasets.push({ label: 'Kältespeicher Soll (°C)', data: data.wp_kaelte_soll, borderColor: '#7dd3fc', borderDash: [5, 4], tension: 0.2, pointRadius: 0, borderWidth: 1.5, yAxisID: 'y1' });
                    }
                }
                if (data.wp_freq && data.wp_freq.some(v => v !== null)) {
                    datasets.push({ label: 'Frequenz (Hz)', data: data.wp_freq, borderColor: '#8b5cf6', tension: 0.3, pointRadius: 0, borderWidth: 1, yAxisID: 'y2' });
                }
                if (datasets.some(d => d.yAxisID === 'y1')) {
                    yAxes['y1'] = { type: 'linear', display: true, position: 'right', title: {display: false}, grid: { drawOnChartArea: false }, ticks: { color: textColor } };
                }
                if (datasets.some(d => d.yAxisID === 'y2')) {
                    yAxes['y2'] = { type: 'linear', display: true, position: 'right', title: {display: false}, grid: { drawOnChartArea: false }, ticks: { color: textColor } };
                }
            } else {
                datasets = [
                    { label: 'Sonne (PV)', data: data.pv, borderColor: getFlowColor('pv', '#ffc107'), backgroundColor: flowColorAlpha('pv', 0.15, '#ffc107'), fill: true, tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', order: 10 }
                ];

                // --- NEU: PEAK SHAVING OVERLAY ---
                if (typeof SHOW_PEAK_SHAVING !== 'undefined' && SHOW_PEAK_SHAVING && typeof E3DC_LIMITS !== 'undefined' && E3DC_LIMITS.einspeise > 0) {
                    // Eine Hauslücke (null) ist kein Hausverbrauch von 0 W: Der Bucket bleibt in der Überlagerung leer.
                    const peakHomeKnown = (i) => !data.home || (data.home[i] !== null && data.home[i] !== undefined);
                    let limitLineData = data.pv.map((_, i) => {
                        if (!peakHomeKnown(i) || data.pv[i] === null || data.pv[i] === undefined) return null;
                        let h = data.home ? (data.home[i] || 0) : 0;
                        let w = data.wp ? (data.wp[i] || 0) : 0;
                        let c = data.climate ? (data.climate[i] || 0) : 0;
                        let maxAc = h + w + c + E3DC_LIMITS.einspeise;
                        let rawLimit = E3DC_LIMITS.wr > 0 ? Math.min(E3DC_LIMITS.wr, maxAc) : maxAc;
                        return Math.min(rawLimit, data.pv[i]);
                    });

                    let kuppeData = [...data.pv];
                    let gridLimit = data.pv.map((_, i) => {
                        if (!peakHomeKnown(i) || data.wb?.[i] === null || data.wb2?.[i] === null) return null;
                        let h = data.home ? (data.home[i] || 0) : 0;
                        let w = data.wp ? (data.wp[i] || 0) : 0;
                        let c = data.climate ? (data.climate[i] || 0) : 0;
                        let b = (data.wb ? (data.wb[i] || 0) : 0) + (data.wb2 ? (data.wb2[i] || 0) : 0);
                        let gl = E3DC_LIMITS.einspeise + h + w + c + Math.abs(b);
                        return chartFlipNegatives ? gl : -gl;
                    });

                    datasets.push({ label: '__HIDDEN__Abregel-Limit', data: limitLineData, showLine: false, borderColor: 'rgba(32, 201, 151, 0)', backgroundColor: 'rgba(32, 201, 151, 0)', borderWidth: 0, pointRadius: 0, pointHoverRadius: 0, pointHitRadius: 0, hoverBorderWidth: 0, fill: false, tension: 0.3, yAxisID: 'y', order: 9 });
                    datasets.push({ label: 'Peak-Ersparnis', data: kuppeData, showLine: false, borderColor: 'rgba(32, 201, 151, 0)', fill: { target: '-1', above: 'rgba(32, 201, 151, 0.7)', below: 'rgba(32, 201, 151, 0)' }, tension: 0.3, pointRadius: 0, pointHoverRadius: 0, pointHitRadius: 0, borderWidth: 0, yAxisID: 'y', order: 8 });
                    datasets.push({ label: 'Netzeinspeise-Limit', data: gridLimit, borderColor: 'rgba(255, 0, 0, 0.5)', borderDash: [5, 5], fill: false, tension: 0.3, pointRadius: 0, borderWidth: 1, yAxisID: 'y', order: 11 });
                }

                datasets.push(
                    { label: 'Hausverbrauch', data: data.home, borderColor: getFlowColor('home', '#0dcaf0'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', order: 10 },
                    { label: 'Batterie', data: mapFlip(data.bat), borderColor: getFlowColor('battery', '#198754'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNeg(data.bat) }, order: 10 },
                    { label: 'Netz', data: mapFlip(data.grid), borderColor: getFlowColor('grid', '#6c757d'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNeg(data.grid) }, order: 10 },
                    { label: 'SoC (%)', data: data.soc, borderColor: '#20c997', tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y1', order: 5 }
                );
                pushStorageTargetCurveDataset(datasets, data.storage_target_curve);
                pushMarketChargeDataset(datasets, data.market_charge);
                pushPredumpCandidateDataset(datasets, data.predump_candidate_w);
                pushPredumpHeadroomDataset(datasets, data.predump_w);
                if (data.home_including_wallbox?.some(v => v !== null)) datasets.push({label: 'Haus inkl. Wallbox (unbekannt)', data: data.home_including_wallbox, borderColor: getFlowColor('home', '#0dcaf0'), borderDash: [4, 4], spanGaps: false, pointRadius: 2, yAxisID: 'y'});
                if (data.wb && data.wb.length > 0 && data.wb.some(v => v === null || Math.abs(v) > 0)) datasets.push({ label: 'Wallbox 1', data: mapFlip(data.wb), borderColor: getFlowColor('wallbox', '#2ecc71'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNeg(data.wb) }, order: 10 });
                if (data.wb2 && data.wb2.length > 0 && data.wb2.some(v => v === null || Math.abs(v) > 0)) datasets.push({ label: 'Wallbox 2', data: mapFlip(data.wb2), borderColor: getFlowColor('wallbox2', '#34d399'), borderDash: [2, 3], tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNeg(data.wb2) }, order: 10 });
                if (data.hs && data.hs.length > 0 && Math.max(...data.hs) > 0) datasets.push({ label: 'Heizstab', data: data.hs, borderColor: getFlowColor('heater', '#fd7e14'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', order: 10 });
                if (data.wp && data.wp.length > 0 && Math.max(...data.wp) > 0) datasets.push({ label: 'Wärmepumpe', data: data.wp, borderColor: getFlowColor('heatpump', '#f97316'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', order: 10 });
                if (data.climate && data.climate.length > 0 && Math.max(...data.climate) > 0) datasets.push({ label: 'Klima', data: data.climate, borderColor: getFlowColor('climate', '#38bdf8'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', order: 10 });
                if (data.dv_grid && data.dv_grid.length > 0 && Math.max(...data.dv_grid) > 0) datasets.push({ label: 'Direktvermarktung (Verkauf)', data: data.dv_grid, backgroundColor: 'rgba(16, 185, 129, 0.6)', borderColor: '#10b981', type: 'bar', borderWidth: 1, yAxisID: 'y', order: 0 });

                yAxes['y1'] = { type: 'linear', display: true, position: 'right', min: 0, max: 100, grid: { drawOnChartArea: false }, ticks: { color: textColor } };
                if (pushElectricityPriceDataset(datasets, data.price, 'y2', 'Strompreis')) {
                    yAxes['y2'] = { type: 'linear', display: true, position: 'right', grid: { drawOnChartArea: false }, ticks: { color: textColor } };
                }
            }

            datasets = applyHiddenState(datasets);

            // Jeder Datensatz erhält eigene Achsen und Tooltip-Closures.
            const liveTimeContext = buildCompactChartTimeContext(data.timestamps, data.labels, gridColor, textColor, isDarkMode, 12);
            const liveXScale = liveTimeContext.xScale;
            const liveTooltip = {
                // Wie Hybrid und Kosten: Hinweisfeld oben auf der vom Zeiger abgewandten Seite.
                ...chartTooltipPlacement(),
                filter: function(item) {
                    if (item.dataset.label && item.dataset.label.includes('__HIDDEN__')) return false;
                    if (item.dataset.label === 'Peak-Ersparnis') {
                        let limitIdx = item.chart.data.datasets.findIndex(d => d.label === '__HIDDEN__Abregel-Limit');
                        if (limitIdx >= 0) {
                            let limitVal = item.chart.data.datasets[limitIdx].data[item.dataIndex];
                            if (chartRawY(item) <= limitVal) return false;
                        }
                    }
                    return true;
                },
                callbacks: {
                    title: liveTimeContext.tooltipTitle,
                    label: (ctx) => {
                        let unit = 'W'; let l = ctx.dataset.label;
                        if (l && l.includes('__HIDDEN__')) return null;
                        if (l.includes('(%)') || l === 'SoC (%)') unit = '%'; else if (l.includes('Spannung')) unit = 'V'; else if (l.includes('Strompreis')) unit = 'ct/kWh'; else if (l.includes('Strom')) unit = 'A';
                        else if (l.includes('(°C)')) unit = '°C'; else if (l.includes('(Hz)')) unit = 'Hz';
                        let cleanLabel = l.replace(/\s\([^)]+\)/, ''); // Entfernt "(°C)" aus der Anzeige im Text

                        let origVal = chartRawY(ctx);
                        if (chartFlipNegatives) {
                            if (l === 'Batterie Leistung' || l === 'Batterie') origVal = data.bat[ctx.dataIndex];
                            else if (l === 'Netz Gesamt' || l === 'Netz') origVal = data.grid[ctx.dataIndex];
                            else if (l === 'Wallbox' || l === 'Wallbox 1' || l === 'Wallbox Gesamt') origVal = data.wb[ctx.dataIndex];
                            else if (l === 'Wallbox 2') origVal = data.wb2[ctx.dataIndex];
                            else if (l === 'WR Gesamt') origVal = data.ac_total[ctx.dataIndex];
                            else if (l === 'L1' && CURRENT_VIEW === 'grid') origVal = data.grid_p1[ctx.dataIndex];
                            else if (l === 'L2' && CURRENT_VIEW === 'grid') origVal = data.grid_p2[ctx.dataIndex];
                            else if (l === 'L3' && CURRENT_VIEW === 'grid') origVal = data.grid_p3[ctx.dataIndex];
                            else if (l === 'Strom') origVal = data.bat_a[ctx.dataIndex];
                            else if (l === 'Strom K2') origVal = data.bat1_a[ctx.dataIndex];
                        }

                        let val = chartRawY(ctx);
                        if (val === null || val === undefined) return ` ${cleanLabel}: unbekannt`;
                        if (cleanLabel === 'Peak-Ersparnis') {
                            let limitIdx = ctx.chart.data.datasets.findIndex(d => d.label === '__HIDDEN__Abregel-Limit');
                            if (limitIdx >= 0) {
                                val = Math.round(val - ctx.chart.data.datasets[limitIdx].data[ctx.dataIndex]);
                            }
                        } else if (cleanLabel === 'Batterie' || cleanLabel === 'Batterie Leistung') {
                            cleanLabel = origVal > 0 ? 'Laden' : (origVal < 0 ? 'Entladen' : 'Batterie');
                            val = Math.abs(val);
                        } else if (cleanLabel === 'Netz' || cleanLabel === 'Netz Gesamt') {
                            cleanLabel = origVal > 0 ? 'Netzbezug' : (origVal < 0 ? 'Einspeisung' : 'Netz');
                            val = Math.abs(val);
                        } else if (cleanLabel === 'Wallbox' || cleanLabel === 'Wallbox 1' || cleanLabel === 'Wallbox 2' || cleanLabel === 'Wallbox Gesamt') {
                            cleanLabel = origVal < -50 ? `${cleanLabel} V2H` : cleanLabel;
                            val = Math.abs(val);
                        }
                        return ` ${cleanLabel}: ${val} ${unit}`;
                    }
                }
            };

            if (liveLineChart) {
                liveLineChart.resetZoom();
                liveLineChart.data.labels = liveTimeContext.labels; liveLineChart.data.datasets = datasets;
                liveLineChart.options.scales = { x: liveXScale, ...yAxes };
                liveLineChart.options.plugins.legend.display = true;
                liveLineChart.options.plugins.tooltip = liveTooltip;
                liveLineChart.update('none');
            } else {
                const ctx = document.getElementById('liveChartCanvas').getContext('2d');
                liveLineChart = new Chart(ctx, {
                    type: 'line', data: { labels: liveTimeContext.labels, datasets: datasets },
                    options: {
                        responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
                        plugins: {
                            legend: {
                                position: 'top',
                                labels: {
                                    usePointStyle: true, boxWidth: 8, padding: 15, color: textColor,
                                    filter: function(item, chart) { return item.text && !item.text.includes('__HIDDEN__'); }
                                },
                                onClick: function(e, legendItem, legend) {
                                    const index = legendItem.datasetIndex;
                                    const ci = legend.chart;
                                    const isHidden = ci.isDatasetVisible(index);
                                    if (isHidden) ci.hide(index); else ci.show(index);
                                    legendItem.hidden = isHidden;
                                    saveHiddenDataset(legendItem.text, isHidden);
                                }
                            },
                            tooltip: liveTooltip,
                            zoom: {
                                pan: { enabled: true, mode: 'x' },
                                zoom: { wheel: { enabled: true }, pinch: { enabled: true }, mode: 'x' }
                            }
                        }, scales: { x: liveXScale, ...yAxes }
                    }
                });
                const canvas = document.getElementById('liveChartCanvas');
                if (canvas) canvas.ondblclick = () => { if (liveLineChart) liveLineChart.resetZoom(); };
            }
        })
        .catch(err => {
            if (isCurrentJsChartRequest('live', requestGeneration)) {
                console.error("Fehler beim Laden des Live-Diagramms:", err);
            }
        })
        .finally(() => {
            // Der Minutentakt läuft auch nach einem gescheiterten Abruf und nach einer Fehlermeldung weiter.
            scheduleJsChartAutoRefresh('live', requestGeneration, () => {
                const container = document.getElementById('liveChartContainer');
                if (container && container.style.display === 'block') loadJsLiveChart(currentLiveHours);
            });
        });
}

// Die Prognose verwendet ein eigenes rollendes 72-Stunden-Zeitfenster.
// Ihre Achse darf deshalb keine kürzeren Datums-Closures eines zuvor
// angezeigten Hybrid-Diagramms übernehmen.
function buildForecastChartTimeContext(data, gridColor, textColor, isDarkMode) {
    const sourceLabels = Array.isArray(data && data.labels) ? data.labels : [];
    const timestamps = Array.isArray(data && data.timestamps) ? data.timestamps : [];
    return buildCompactChartTimeContext(timestamps, sourceLabels, gridColor, textColor, isDarkMode, 8, {tickStepHours: 12});
}

function directMarketingBalanceSeries(data = {}, view = null) {
    if (data.direct_marketing_enabled !== true) return {state: 'inactive', battery: data.bat, grid: data.grid};
    const timestamps = Array.isArray(data.timestamps) ? data.timestamps : [];
    const unavailable = () => ({state: 'evidence_limit', battery: timestamps.map(() => null), grid: timestamps.map(() => null)});
    const trajectory = view || directMarketingTrajectoryViewModel(data);
    const contract = data.direct_marketing_trajectory;
    if (trajectory.state !== 'complete' || trajectory.planId !== data.storage_plan_meta?.plan_id
        || trajectory.planId !== contract?.plan_id || timestamps.length === 0) return unavailable();
    const battery = [], grid = [];
    let previousTs = null;
    for (const ts of timestamps) {
        if (!Number.isFinite(ts) || (previousTs !== null && ts <= previousTs)) return unavailable();
        previousTs = ts;
        const slot = trajectory.slots.find(item => item.startTs === ts);
        if (!slot) {
            if (ts >= contract.valid_from_ts_ms && ts < contract.horizon_end_ts_ms) return unavailable();
            battery.push(null); grid.push(null);
            continue;
        }
        if (!Number.isFinite(slot.batteryW) || !Number.isFinite(slot.gridW)) return unavailable();
        battery.push(slot.batteryW); grid.push(slot.gridW);
    }
    // Dieselbe validierte DV-Bilanz wie der SoC; keine zweite Berechnung.
    return {state: 'complete', battery, grid};
}

function directMarketingOperatingPvSeries(data = {}, view = null) {
    const timestamps = Array.isArray(data.timestamps) ? data.timestamps : [];
    const empty = () => timestamps.map(() => null);
    if (data.direct_marketing_enabled !== true) {
        return {state: 'inactive', operating: data.pv, weatherPotential: null};
    }
    const unavailable = () => ({state: 'evidence_limit', operating: empty(), weatherPotential: data.pv});
    const trajectory = view || directMarketingTrajectoryViewModel(data);
    const meta = data.direct_marketing_pv_projection;
    const contract = data.direct_marketing_trajectory;
    const operating = data.pv_operating_available;
    const weather = data.pv_weather_potential;
    if (trajectory.state !== 'complete' || !meta || meta.complete !== true
        || meta.schema_version !== 'direct_marketing_pv_projection_v1'
        || meta.source !== 'canonical_direct_marketing_operating_pv'
        || meta.plan_id !== trajectory.planId || meta.plan_id !== data.storage_plan_meta?.plan_id
        || meta.trajectory_revision !== contract?.trajectory_revision
        || meta.valid_from_ts_ms !== contract?.valid_from_ts_ms
        || meta.horizon_end_ts_ms !== contract?.horizon_end_ts_ms
        || !Array.isArray(operating) || !Array.isArray(weather) || timestamps.length === 0
        || operating.length !== timestamps.length || weather.length !== timestamps.length) return unavailable();
    const finitePower = value => typeof value === 'number' && Number.isFinite(value) && value >= 0;
    let previousTs = null;
    let conditionalPoints = 0;
    for (let index = 0; index < timestamps.length; index += 1) {
        const ts = timestamps[index];
        if (!Number.isFinite(ts) || (previousTs !== null && ts <= previousTs)) return unavailable();
        previousTs = ts;
        const slot = contract.slots.find(item => item.start_ts_ms === ts);
        if (!slot) {
            if ((ts >= meta.valid_from_ts_ms && ts < meta.horizon_end_ts_ms)
                || operating[index] !== null || weather[index] !== null) return unavailable();
            continue;
        }
        const projection = slot.pv_operating_projection;
        if (!projection || !finitePower(weather[index])
            || !finitePower(projection.weather_potential_w?.total)
            || Math.abs(weather[index] - projection.weather_potential_w.total) > 1) return unavailable();
        if (projection.complete === false && projection.external_ac_off_basis === 'future_price_unconfirmed'
            && projection.soc_projection_basis === 'conditional_weather_auto') {
            if (operating[index] !== null || projection.operating_available_w?.total !== null
                || !finitePower(projection.energy_projection_w?.total)
                || Math.abs(slot.pv_w.total - projection.energy_projection_w.total) > 1
                || Math.abs(slot.pv_w.total - weather[index]) > 1) return unavailable();
            conditionalPoints += 1;
            continue;
        }
        if (projection.complete === false || !finitePower(operating[index]) || !finitePower(projection.operating_available_w?.total)
            || Math.abs(operating[index] - slot.pv_w.total) > 1
            || Math.abs(operating[index] - projection.operating_available_w.total) > 1) return unavailable();
    }
    // Nur Quellenzuordnung: keine Frontend-Leistungs- oder Energierechnung.
    return {state: conditionalPoints > 0 ? 'partial' : 'complete', operating: operating.slice(), weatherPotential: weather.slice()};
}

function renderForecastKwhSummary(data = {}) {
    const forecastBar = document.getElementById('forecast-kwh-summary');
    if (!forecastBar) return false;

    // Jeder neue Forecast-Vertrag ersetzt den bisherigen DOM-Stand. Fehlt die
    // Tagessumme, darf kein älterer Wert sichtbar bleiben.
    forecastBar.innerHTML = '';
    forecastBar.style.display = 'none';
    const summary = data && typeof data.daily_summary === 'object'
        ? data.daily_summary
        : null;
    if (!summary) return false;

    const fmt = (value) => {
        const number = parseFloat(value);
        return Number.isFinite(number) ? number.toFixed(1) : '?';
    };
    const hasWpData = (summary.tomorrow && summary.tomorrow.wp_kwh > 0)
        || (summary.day_after && summary.day_after.wp_kwh > 0);
    const hasClimateData = (summary.tomorrow && summary.tomorrow.climate_kwh > 0)
        || (summary.day_after && summary.day_after.climate_kwh > 0);
    const summaryValue = (icon, title, value) =>
        `<span class="forecast-summary-value" title="${title}">${icon} <b>${fmt(value)}</b> kWh${title.includes('Tagesprognose') ? ' <small>Tagesprognose</small>' : ''}</span>`;
    const dayBlock = (key, label, day, consumptionLabel) => {
        if (!day || typeof day !== 'object') return '';
        const consumption = [summaryValue('🏠', consumptionLabel, day.home_kwh)];
        if (day.wp_kwh > 0 || (hasWpData && document.getElementById('val-wp'))) {
            consumption.push(summaryValue('🔥', `${label}: Wärmepumpe`, day.wp_kwh));
        }
        if (day.climate_kwh > 0 || hasClimateData) {
            consumption.push(summaryValue('❄', `${label}: Klima`, day.climate_kwh));
        }
        const completeOperatingDay = data.direct_marketing_enabled === true
            && typeof day.pv_operating_available_kwh === 'number' && Number.isFinite(day.pv_operating_available_kwh)
            && typeof day.pv_weather_potential_kwh === 'number' && Number.isFinite(day.pv_weather_potential_kwh);
        const pvSummary = completeOperatingDay
            ? summaryValue('☀', `${label}: Tagesprognose – geplanter nutzbarer PV-Ertrag nach bekannten Abschaltungen`, day.pv_operating_available_kwh)
                + summaryValue('⛅', `${label}: Tagesprognose – PV-Wetterpotential ohne geplante Abschaltungen`, day.pv_weather_potential_kwh)
            : summaryValue('☀', data.direct_marketing_enabled === true
                ? `${label}: Tagesprognose PV; betrieblicher Tageswert noch nicht vollständig belegt`
                : `${label}: Tagesprognose PV-Ertrag`, day.pv_kwh);
        return `<span class="forecast-summary-day forecast-summary-${key}">
            <span class="forecast-summary-label text-secondary fw-normal">${label}</span>
            <span class="forecast-summary-lines">
                <span class="forecast-summary-line forecast-summary-yield">${pvSummary}</span>
                <span class="forecast-summary-line forecast-summary-consumption">${consumption.join('')}</span>
            </span>
        </span>`;
    };
    const html = [
        dayBlock('today', 'Heute', summary.today, 'Heute: Restprognose Verbrauch ab jetzt'),
        dayBlock('tomorrow', 'Morgen', summary.tomorrow, 'Morgen: Verbrauch'),
        dayBlock('day-after', 'Übermorgen', summary.day_after, 'Übermorgen: Verbrauch')
    ].filter(Boolean).join('');
    if (!html) return false;

    forecastBar.innerHTML = html;
    forecastBar.style.display = '';
    return true;
}

function loadJsForecastChart(file = '') {
    const requestGeneration = beginJsChartRequest('forecast', () => loadJsForecastChart(file));
    const marketEpoch = window._storageMarketEpoch || 0;
    const url = file ? 'get_forecast_data.php?file=' + encodeURIComponent(file) : 'get_forecast_data.php';

    // Die Tagessummen-Leiste bleibt bis zur Antwort stehen; die Antwort ersetzt sie, ein gescheiterter Abruf leert sie.
    fetch(url)
        .then(r => r.json())
        .then(data => {
            if (!isCurrentJsChartRequest('forecast', requestGeneration)) return;
            const marketData = marketSocRequestData(data, marketEpoch);
            renderForecastKwhSummary(data);
            const directMarketingView = renderDirectMarketingForecastChart(data, {exclusive: true});
            updateForecastProjectionStatus(data, directMarketingView);
            renderMarketSocHint(marketData, document.getElementById('liveChartContainer'));
            if (data.error || !data.labels || data.labels.length === 0) {
                clearConfirmedMarketChart(liveLineChart);
                return;
            }





            // SoC kommt aus der physikalischen Batterie-Bilanz der Prognose.
            // Keine nachträgliche Wert-Glättung, sonst kann die Linie vor
            // echter Batterieladung ansteigen.

            const isDarkMode = typeof DARK_MODE !== 'undefined' ? DARK_MODE : true;
            const textColor = isDarkMode ? '#aaa' : '#666';
            const gridColor = isDarkMode ? '#333' : '#e9ecef';
            const forecastTimeContext = buildForecastChartTimeContext(data, gridColor, textColor, isDarkMode);

            // Eine Lücke (null) bleibt eine Lücke im Diagramm und wird nicht zu 0 gespiegelt.
            const mapFlip = (arr) => chartFlipNegatives && arr ? arr.map(value => value === null ? null : Math.abs(value)) : arr;
            const dashIfNeg = (arr) => (ctx) => chartFlipNegatives && arr && (arr[ctx.p0DataIndex] < 0 || arr[ctx.p1DataIndex] < 0) ? [4, 4] : undefined;
            const predumpHeadroomW = Array.isArray(data.predump_w)
                ? data.predump_w.map(v => Math.max(0, parseFloat(v) || 0))
                : [];
            const predumpCandidateW = Array.isArray(data.predump_candidate_w)
                ? data.predump_candidate_w.map(v => Math.max(0, parseFloat(v) || 0))
                : [];
            const forecastSocCurrent = !data.storage_projection_status
                || data.storage_projection_status.soc_curve_current !== false;
            const directMarketingSoc = directMarketingSocProjectionForTimestamps(
                directMarketingView,
                data.timestamps || []
            );
            const useDirectMarketingSoc = directMarketingView.active === true;
            const currentSoc = currentSocMarkerForTimestamps(data.timestamps || []);
            const operatingPv = directMarketingOperatingPvSeries(data, directMarketingView);
            const directMarketingPv = operatingPv.state !== 'inactive';
            const balanceProjection = directMarketingBalanceSeries(data, directMarketingView);
            const directMarketingBalance = balanceProjection.state !== 'inactive';
            const forecastBattery = balanceProjection.battery;
            const forecastGrid = balanceProjection.grid;
            const mapBalanceFlip = arr => directMarketingBalance && chartFlipNegatives && arr
                ? arr.map(value => value === null ? null : Math.abs(value)) : mapFlip(arr);
            let datasets = [
                { label: directMarketingPv ? (operatingPv.state === 'complete' ? 'PV betrieblich verfügbar (Plan)' : (operatingPv.state === 'partial' ? 'PV betrieblich verfügbar (Plan; Preisstand teilweise offen)' : 'PV-Verfügbarkeit nicht belegt')) : 'Sonne (PV)', data: operatingPv.operating, borderColor: getFlowColor('pv', '#ffc107'), backgroundColor: flowColorAlpha('pv', 0.15, '#ffc107'), fill: true, ...directMarketingPvDisplayStyle(data), pointRadius: 0, borderWidth: 2, yAxisID: 'y', order: 10 },
                ...(directMarketingPv ? [{label: 'PV-Wetterpotential', data: operatingPv.weatherPotential, borderColor: getFlowColor('pv', '#ffc107'), fill: false, borderDash: [3, 4], ...directMarketingPvDisplayStyle(data, true), pointRadius: 0, borderWidth: 1.5, yAxisID: 'y', order: 11}] : []),
                { label: 'Hausverbrauch', data: data.home, borderColor: getFlowColor('home', '#0dcaf0'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', order: 10 },
                { label: directMarketingBalance ? 'Batterie (DV-Plan)' : 'Batterie', data: mapBalanceFlip(forecastBattery), borderColor: getFlowColor('battery', '#198754'), tension: directMarketingBalance ? 0 : 0.3, stepped: directMarketingBalance ? 'after' : false, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNeg(forecastBattery) }, order: 10 },
                { label: directMarketingBalance ? 'Netz (DV-Plan)' : 'Netz', data: mapBalanceFlip(forecastGrid), borderColor: getFlowColor('grid', '#6c757d'), tension: directMarketingBalance ? 0 : 0.3, stepped: directMarketingBalance ? 'after' : false, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNeg(forecastGrid) }, order: 10 }
            ];
            pushPredumpCandidateDataset(datasets, predumpCandidateW);
            pushPredumpHeadroomDataset(datasets, predumpHeadroomW);
            datasets.push({
                label: useDirectMarketingSoc
                    ? 'DV-SoC-Prognose (%)'
                    : (forecastSocCurrent
                        ? 'Standard-SoC-Prognose (%)'
                        : 'SoC-Planung (nicht aktuell) (%)'),
                data: useDirectMarketingSoc ? (directMarketingSoc || data.labels.map(() => null)) : data.soc,
                borderColor: useDirectMarketingSoc ? '#8b5cf6' : '#20c997',
                backgroundColor: useDirectMarketingSoc
                    ? 'rgba(139,92,246,0.08)'
                    : 'rgba(32,201,151,0.08)',
                tension: useDirectMarketingSoc ? 0 : 0.45,
                cubicInterpolationMode: useDirectMarketingSoc ? undefined : 'monotone',
                stepped: false,
                spanGaps: false,
                pointRadius: 0,
                borderWidth: useDirectMarketingSoc ? 2.5 : 2,
                borderDash: useDirectMarketingSoc || forecastSocCurrent ? undefined : [5, 5],
                yAxisID: 'y1',
                order: 5
            });
            if (currentSoc.index >= 0) {
                datasets.push({
                    label: 'Aktueller SoC (Messwert)',
                    data: currentSoc.data,
                    showLine: false,
                    borderColor: '#22c55e',
                    backgroundColor: '#22c55e',
                    pointRadius: 6,
                    pointHoverRadius: 8,
                    pointStyle: 'circle',
                    yAxisID: 'y1',
                    order: 0
                });
            }
            pushStorageTargetCurveDataset(datasets, data.storage_target_curve);
            pushMarketChargeDataset(datasets, data.market_charge);

            if (data.home_including_wallbox?.some(v => v !== null)) datasets.push({label: 'Haus inkl. Wallbox (unbekannt)', data: data.home_including_wallbox, borderColor: getFlowColor('home', '#0dcaf0'), borderDash: [4, 4], spanGaps: false, pointRadius: 2, yAxisID: 'y'});
            if (data.wb && data.wb.length > 0 && data.wb.some(v => v === null || Math.abs(v) > 0)) datasets.push({ label: 'Wallbox 1', data: mapFlip(data.wb), borderColor: getFlowColor('wallbox', '#2ecc71'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNeg(data.wb) }, order: 10 });
            if (data.wb2 && data.wb2.length > 0 && data.wb2.some(v => v === null || Math.abs(v) > 0)) datasets.push({ label: 'Wallbox 2', data: mapFlip(data.wb2), borderColor: getFlowColor('wallbox2', '#34d399'), borderDash: [2, 3], tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNeg(data.wb2) }, order: 10 });
            if (data.wp && data.wp.length > 0 && Math.max(...data.wp) > 0) datasets.push({ label: 'Wärmepumpe', data: data.wp, borderColor: getFlowColor('heatpump', '#f97316'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', order: 10 });
            if (data.climate && data.climate.length > 0 && Math.max(...data.climate) > 0) datasets.push({ label: 'Klima', data: data.climate, borderColor: getFlowColor('climate', '#38bdf8'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', order: 10 });
            if (data.dv_grid && data.dv_grid.length > 0 && Math.max(...data.dv_grid) > 0) datasets.push({ label: 'Direktvermarktung (Verkauf)', data: data.dv_grid, backgroundColor: 'rgba(16, 185, 129, 0.6)', borderColor: '#10b981', type: 'bar', borderWidth: 1, yAxisID: 'y', order: 0 });

            let yAxes = {
                y: { type: 'linear', display: true, position: 'left', grid: { color: gridColor }, ticks: { color: textColor } },
                y1: { type: 'linear', display: true, position: 'right', min: 0, max: 100, grid: { drawOnChartArea: false }, ticks: { color: textColor } }
            };

            if (pushElectricityPriceDataset(datasets, data.price, 'y2', 'Strompreis')) {
                yAxes['y2'] = { type: 'linear', display: true, position: 'right', grid: { drawOnChartArea: false }, ticks: { color: textColor } };
            }

            // Zielladen der openWB (experimentell): eigene Fensterart, nur Anzeige ohne Werte.
            appendOpenwbPlanDatasets(datasets, openwbScheduledPlanLiveWindows(), data.timestamps || [], 'y1');
            const marketBaseline = datasets.map(dataset => ({...dataset, data: Array.isArray(dataset.data) ? dataset.data.slice() : []}));
            applyMarketFlowSeries(datasets, marketFlowSeries(marketData, data.timestamps || []),
                forecastBattery, forecastGrid, mapFlip, dashIfNeg);
            const marketView = appendMarketSocDatasets(datasets, marketData, data.timestamps || [], 'y1', 0, marketData.market_planning_end_ts_ms);
            const marketXScale = marketSocXScale(marketView, data.timestamps || [], forecastTimeContext.xScale);
            datasets = applyHiddenState(datasets);
            const forecastTooltipFilter = function(item) {
                if (item.dataset && item.dataset.openwbPlanWindow) return false;
                if (item.dataset && item.dataset.label && item.dataset.label.includes('__HIDDEN__')) return false;
                return true;
            };
            const forecastTooltipLabel = (ctx) => {
                const marketText = marketSocTooltip(ctx);
                if (marketText !== null) return marketText;
                let unit = 'W'; let l = ctx.dataset.label;
                if (l && l.includes('__HIDDEN__')) return '';
                if (l.includes('(%)') || l.includes('SoC')) unit = '%'; else if (l.toLowerCase().includes('preis')) unit = 'ct/kWh';
                let cleanLabel = l.replace(/\s\([^)]+\)/, '');

                let origVal = chartRawY(ctx);
                if (chartFlipNegatives) {
                    if (cleanLabel === 'Batterie') origVal = forecastBattery[ctx.dataIndex];
                    else if (l === 'Wallbox' || l === 'Wallbox 1') origVal = data.wb[ctx.dataIndex];
                    else if (l === 'Wallbox 2') origVal = data.wb2[ctx.dataIndex];
                    else if (cleanLabel === 'Netz') origVal = forecastGrid[ctx.dataIndex];
                }

                if (Array.isArray(ctx.dataset.flowRaw)) origVal = ctx.dataset.flowRaw[ctx.dataIndex];
                let val = Array.isArray(ctx.dataset.flowRaw) ? origVal : chartRawY(ctx);
                if (val === null || val === undefined) return ` ${cleanLabel}: unbekannt`;
                if (cleanLabel === 'Batterie' || cleanLabel === 'Batterie Leistung') {
                    cleanLabel = origVal > 0 ? 'Laden' : (origVal < 0 ? 'Entladen' : 'Batterie');
                    val = Math.abs(val);
                } else if (cleanLabel === 'Netz' || cleanLabel === 'Netz Gesamt') {
                    cleanLabel = origVal > 0 ? 'Netzbezug' : (origVal < 0 ? 'Einspeisung' : 'Netz');
                    val = Math.abs(val);
                } else if (cleanLabel === 'Wallbox' || cleanLabel === 'Wallbox 1' || cleanLabel === 'Wallbox 2' || cleanLabel === 'Wallbox Gesamt') {
                    cleanLabel = origVal < -50 ? `${cleanLabel} V2H` : cleanLabel;
                    val = Math.abs(val);
                }
                return ` ${cleanLabel}: ${val} ${unit}`;
            };

            if (liveLineChart) {
                liveLineChart.resetZoom();
                liveLineChart.options.interaction = marketSocInteraction(marketView);
                liveLineChart.options.plugins.legend.display = true;
                liveLineChart.data.labels = forecastTimeContext.labels; liveLineChart.data.datasets = datasets;
                // Alle zeitabhängigen Optionen ersetzen, damit die Prognose
                // weder Achse noch Tooltip-Callbacks des Hybrid-Charts erbt.
                liveLineChart.options.plugins.tooltip = {
                    ...(liveLineChart.options.plugins.tooltip || {}),
                    ...chartTooltipPlacement(),
                    filter: forecastTooltipFilter,
                    callbacks: {
                        title: items => marketSocTooltipTitle(items, forecastTimeContext.tooltipTitle),
                        label: forecastTooltipLabel
                    }
                };
                liveLineChart.options.scales = { x: marketXScale, ...yAxes };
                liveLineChart.update('none');
            } else {
                const ctx = document.getElementById('liveChartCanvas').getContext('2d');
                liveLineChart = new Chart(ctx, {
                    type: 'line', data: { labels: forecastTimeContext.labels, datasets: datasets },
                    options: {
                        responsive: true, maintainAspectRatio: false, interaction: marketSocInteraction(marketView),
                        plugins: {
                            legend: {
                                position: 'top',
                                labels: {
                                    usePointStyle: true, boxWidth: 8, padding: 15, color: textColor,
                                    filter: function(item) { return item.text && !item.text.includes('__HIDDEN__'); }
                                },
                                onClick: function(e, legendItem, legend) {
                                    const index = legendItem.datasetIndex;
                                    const ci = legend.chart;
                                    const isHidden = ci.isDatasetVisible(index);
                                    if (isHidden) ci.hide(index); else ci.show(index);
                                    legendItem.hidden = isHidden;
                                    saveHiddenDataset(legendItem.text, isHidden);
                                }
                            },
                            tooltip: {
                                ...chartTooltipPlacement(),
                                filter: forecastTooltipFilter,
                                callbacks: {
                                    title: items => marketSocTooltipTitle(items, forecastTimeContext.tooltipTitle),
                                    label: forecastTooltipLabel
                                }
                            },
                            zoom: {
                                pan: { enabled: true, mode: 'x' },
                                zoom: { wheel: { enabled: true }, pinch: { enabled: true }, mode: 'x' }
                            }
                        }, scales: { x: marketXScale, ...yAxes }
                    }
                });
                const canvas = document.getElementById('liveChartCanvas');
                if (canvas) canvas.ondblclick = () => { if (liveLineChart) liveLineChart.resetZoom(); };
            }
            expireMarketSocChart(liveLineChart, marketView, marketBaseline, forecastTimeContext.xScale,
                marketData, document.getElementById('liveChartContainer'));
        })
        .catch(err => {
            if (isCurrentJsChartRequest('forecast', requestGeneration)) {
                renderForecastKwhSummary({});
                console.error("Fehler beim Laden des Prognose-Diagramms:", err);
            }
        })
        .finally(() => {
            // Wie Live, Hybrid und Preis jede Minute neu laden; sonst läuft die Bestätigung des Marktplans nach fünf
            // Minuten ab, obwohl der Plan weiter gilt. Der Takt läuft auch nach einem gescheiterten Abruf und nach
            // einer Antwort ohne Kurvenpunkte weiter.
            scheduleJsChartAutoRefresh('forecast', requestGeneration, () => {
                const container = document.getElementById('liveChartContainer');
                if (container && container.style.display === 'block') loadJsForecastChart(file);
            });
        });
}


// Hinweisfelder bleiben am oberen Rand auf der vom Zeiger abgewandten Seite.
function chartTooltipAwayFromPointer(elements, eventPosition) {
    const chart = this.chart;
    const area = chart.chartArea;
    const left = Math.max(8, area.left);
    const right = Math.max(left, Math.min(chart.width - 8, area.right));
    const pointerX = eventPosition && Number.isFinite(eventPosition.x)
        ? eventPosition.x : (left + right) / 2;
    const width = right - left;
    const fieldWidth = this._size ? this._size.width : (this.width || 0);
    const threshold = Math.min(width / 2, Math.max(width * 0.2, fieldWidth + 16));
    let onRight = chart.$tooltipOnRight;
    // Pro Diagramm merken; erst bei Annäherung an das Hinweisfeld wechseln.
    if (typeof onRight !== 'boolean' || threshold >= width / 2) {
        onRight = pointerX < (left + right) / 2;
    } else if (onRight ? pointerX >= right - threshold : pointerX <= left + threshold) {
        onRight = !onRight;
    }
    return {x: onRight ? right : left,
        y: Math.max(8, Math.min(chart.height - 8, area.top)),
        xAlign: onRight ? 'right' : 'left', yAlign: 'top'};
}

function chartTooltipPlacement() {
    Chart.Tooltip.positioners.awayFromPointer = chartTooltipAwayFromPointer;
    return {position: 'awayFromPointer', caretSize: 0, caretPadding: 8,
        external: ({tooltip}) => {
            if (!tooltip.getActiveElements().length) return;
            // Chart.js kennt die neue Feldbreite erst nach dem Positionierer-Aufruf.
            const position = chartTooltipAwayFromPointer.call(tooltip, [], tooltip._eventPosition);
            tooltip.chart.$tooltipOnRight = position.xAlign === 'right';
            if (position.x !== tooltip.getProps(['caretX'], true).caretX) tooltip.update(false);
        }};
}

function chartTooltipLines(context, text) {
    // Lange Reihenbezeichnungen auch auf schmalen Touch-Displays lesbar umbrechen.
    const ctx = context.chart.ctx;
    const maxWidth = Math.max(24, context.chart.width - 48);
    ctx.save();
    ctx.font = Chart.helpers.toFont(Chart.defaults.font).string;
    const lines = [];
    let line = '';
    for (const word of String(text).split(/\s+/)) {
        const candidate = line ? `${line} ${word}` : word;
        if (line && ctx.measureText(candidate).width > maxWidth) {
            lines.push(line);
            line = '';
        }
        for (const char of (line ? ' ' : '') + word) {
            if (line && ctx.measureText(line + char).width > maxWidth) {
                lines.push(line);
                line = '';
            }
            line += char;
        }
    }
    if (line) lines.push(line);
    ctx.restore();
    return lines;
}

function loadJsHybridChart(hours, file = null) {
    const requestGeneration = beginJsChartRequest('hybrid', () => loadJsHybridChart(hours, file));
    const marketEpoch = window._storageMarketEpoch || 0;
    currentLiveHours = hours;

    // Hälfte der Zeit für Vergangenheit, Hälfte für Zukunft
    const pastHours = hours / 2;
    const futureHours = hours / 2;

    const clockFormatter = new Intl.DateTimeFormat('de-DE', {
        timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit'
    });
    const fmtTime = minutes => clockFormatter.format(new Date(minutes * 60000));
    const sourceMinutes = (source, anchorMs = Date.now()) => {
        const labels = Array.isArray(source.labels) ? source.labels : [];
        const timestamps = Array.isArray(source.timestamps) ? source.timestamps : [];
        if (timestamps.length === labels.length && timestamps.every(value => chartTimestampMs(value) !== null)) {
            return timestamps.map(value => chartTimestampMs(value) / 60000);
        }
        // Kompatibilität mit alten Verlaufdateien ohne Zeitstempel. Rückwärts
        // vom letzten bekannten Zeitpunkt zuordnen, damit Mitternacht stimmt.
        const result = labels.map(() => null);
        let next = anchorMs;
        for (let i = labels.length - 1; i >= 0; i--) {
            const match = String(labels[i] || '').match(/^(\d{1,2}):(\d{2})/);
            if (!match || Number(match[1]) > 23 || Number(match[2]) > 59) continue;
            const date = new Date(next);
            date.setHours(Number(match[1]), Number(match[2]), 0, 0);
            if (date.getTime() > next + 60000) date.setDate(date.getDate() - 1);
            result[i] = date.getTime() / 60000;
            next = date.getTime();
        }
        return result;
    };

    let urlLive = 'get_chart_data.php?hours=' + pastHours;
    if (file) urlLive += '&file=' + encodeURIComponent(file);

    let urlFore = 'get_forecast_data.php?history_prices=1';
    if (file) urlFore += '&file=' + encodeURIComponent(file);

    Promise.all([
        fetch(urlLive).then(r => r.json()),
        fetch(urlFore).then(r => r.json())
    ]).then(([data, forecastData]) => {
        if (!isCurrentJsChartRequest('hybrid', requestGeneration)) return;
        if (data.error) { clearConfirmedMarketChart(liveLineChart); return; }
        const marketData = marketSocRequestData(forecastData, marketEpoch);
        const directMarketingView = renderDirectMarketingForecastChart(forecastData);
        updateForecastProjectionStatus(forecastData, directMarketingView);
        renderMarketSocHint(marketData, document.getElementById('liveChartContainer'));
        if (forecastData.error || !forecastData.labels) forecastData = { labels: [], pv: [], home: [], bat: [], grid: [], soc: [] };

        const isDarkMode = typeof DARK_MODE !== 'undefined' ? DARK_MODE : true;
        const textColor = isDarkMode ? '#aaa' : '#666';
        const gridColor = isDarkMode ? '#333' : '#e9ecef';
        const mapFlip = arr => chartFlipNegatives && arr
            ? arr.map(value => value === null ? null : Math.abs(value)) : arr;
        const operatingPv = directMarketingOperatingPvSeries(forecastData, directMarketingView);
        const balance = directMarketingBalanceSeries(forecastData, directMarketingView);
        const directMarketing = directMarketingView.active === true;
        const directMarketingSoc = directMarketingSocProjectionForTimestamps(directMarketingView, forecastData.timestamps || []);
        const forecastSoc = directMarketing ? (directMarketingSoc || forecastData.labels.map(() => null)) : forecastData.soc;
        const valueAt = (values, index) => values && typeof values[index] === 'number'
            && Number.isFinite(values[index]) ? values[index] : null;

        // --- Live-Daten auf 15-Minuten-Buckets downsampeln ---
        // Damit beide Chart-Hälften gleiche Punkt-Dichte haben und "Jetzt" in der Mitte liegt
        const SLOT = 15;
        const rawLabels = data.labels || [];
        const hasWb1 = !!(data.wb && data.wb.length > 0);
        const hasWb2 = !!(data.wb2 && data.wb2.length > 0);
        const hasWp = !!(data.wp && data.wp.length > 0);
        const hasHs = !!(data.hs && data.hs.length > 0);
        const hasLiveClimate = !!(data.climate && data.climate.length > 0);
        const hasForecastClimate = !!(forecastData.climate && forecastData.climate.some(v => v !== null && v !== undefined));
        const hasClimate = hasLiveClimate || hasForecastClimate;
        const hasPrice = !!(data.price);
        const hasDvGrid = !!(data.dv_grid);

        const rawAbsMins = sourceMinutes(data);

        const buckets = {};
        rawLabels.forEach((lbl, i) => {
            const mins = rawAbsMins[i];
            if (mins === null || !Number.isFinite(mins)) return;
            const slotKey = Math.floor(mins / SLOT) * SLOT;
            if (!buckets[slotKey]) buckets[slotKey] = { count: 0 };
            const b = buckets[slotKey];
            const add = (k, v) => {
                if (typeof v !== 'number' || !Number.isFinite(v)) return;
                b[k] = (b[k] || 0) + v;
                b[k + '_count'] = (b[k + '_count'] || 0) + 1;
            };
            add('pv', data.pv[i]); add('home', data.home[i]); add('bat', data.bat[i]);
            if (data.home_including_wallbox) add('home_including_wallbox', data.home_including_wallbox[i]);
            add('grid', data.grid[i]); add('soc', data.soc[i]);
            if (hasWb1) add('wb', data.wb[i]);
            if (hasWb2) add('wb2', data.wb2[i]);
            if (hasWp) add('wp', data.wp[i]);
            if (hasHs) add('hs', data.hs[i]);
            if (hasLiveClimate) add('climate', data.climate[i]);
            if (hasPrice) add('price', data.price[i]);
            if (hasDvGrid) add('dv_grid', data.dv_grid[i]);
            b.count++;
        });

        const slotKeys = Object.keys(buckets).map(Number).sort((a, b) => a - b);

        // Finde Startpunkt für Prognose (Nahtloser Übergang ab letztem Live-Slot)
        const lastLiveMins = slotKeys.length > 0 ? slotKeys[slotKeys.length - 1] : null;
        const forecastAbsMins = sourceMinutes(forecastData,
            (lastLiveMins === null ? Date.now() : lastLiveMins * 60000) + futureHours * 3600000);

        let startIndex = lastLiveMins === null ? 0 : forecastData.labels.length;
        if (lastLiveMins !== null) {
            for (let i = 0; i < forecastAbsMins.length; i++) {
                const fMins = forecastAbsMins[i];
                if (fMins !== null && fMins > lastLiveMins) {
                    startIndex = i;
                    break;
                }
            }
        }

        let labels = [], pv = [], home = [], bat = [], grid = [], soc = [], storageTargetCurve = [], marketCharge = [], predumpHeadroomW = [], predumpCandidateW = [], wb = [], wb2 = [], wp = [], hs = [], climate = [], price = [], dv_grid = [];
        const homeIncludingWallbox = [];
        const timestamps = [];
        const weatherPotential = [], directMarketingMarketPrice = [], directMarketingMarketNetSell = [];
        const rememberHybridLabelDate = totalMins => timestamps.push(
            Number.isFinite(totalMins) ? totalMins * 60000 : null);
        let pv_m1 = [], pv_m2 = [], pv_m3 = [], pv_ensemble = [];
        const forecastByAbsSlot = {};
        forecastAbsMins.forEach((absMins, i) => {
            if (absMins === null || !Number.isFinite(absMins)) return;
            forecastByAbsSlot[Math.floor(absMins / SLOT) * SLOT] = i;
        });

        slotKeys.forEach(slotMin => {
            const b = buckets[slotMin];
            const mean = key => b[key + '_count'] ? b[key] / b[key + '_count'] : null;
            const rounded = (key, places = 0) => mean(key) === null
                || (['home', 'wb', 'wb2', 'home_including_wallbox'].includes(key) && b[key + '_count'] !== b.count)
                ? null : Number(mean(key).toFixed(places));
            const fmstr = fmtTime(slotMin);
            labels.push(fmstr);
            rememberHybridLabelDate(slotMin, fmstr);
            pv.push(rounded('pv'));
            home.push(rounded('home'));
            homeIncludingWallbox.push(rounded('home_including_wallbox'));
            bat.push(rounded('bat'));
            grid.push(rounded('grid'));
            soc.push(rounded('soc', 1));
            storageTargetCurve.push(null);
            marketCharge.push(0);
            predumpHeadroomW.push(0);
            predumpCandidateW.push(0);
            if (hasWb1) wb.push(rounded('wb'));
            if (hasWb2) wb2.push(rounded('wb2'));
            if (hasWp) wp.push(rounded('wp'));
            if (hasHs) hs.push(rounded('hs'));
            if (hasClimate) climate.push(rounded('climate'));
            if (hasPrice) price.push(rounded('price', 2));
            dv_grid.push(rounded('dv_grid'));
            weatherPotential.push(null);
            const priceIndex = forecastByAbsSlot[slotMin];
            directMarketingMarketPrice.push(directMarketing ? valueAt(forecastData.market_price, priceIndex) : null);
            directMarketingMarketNetSell.push(directMarketing ? valueAt(forecastData.direct_marketing_market_net_sell_ct, priceIndex) : null);

            // History (Live-Daten) mit vergangenen Wetter-Prognosen auffüllen
            let m1 = null, m2 = null, m3 = null, ens = null;
            if (forecastData && forecastData.labels) {
                // Nur exakt passende absolute Slots verwenden; HH:MM allein kollidiert über Mitternacht.
                const j = forecastByAbsSlot[slotMin];
                if (j !== undefined) {
                    m1 = forecastData.pv_m1 ? forecastData.pv_m1[j] : null;
                    m2 = forecastData.pv_m2 ? forecastData.pv_m2[j] : null;
                    m3 = forecastData.pv_m3 ? forecastData.pv_m3[j] : null;
                    ens = forecastData.pv_ensemble ? forecastData.pv_ensemble[j] : null;
                }
            }
            pv_m1.push(m1); pv_m2.push(m2); pv_m3.push(m3); pv_ensemble.push(ens);
        });
        if (!hasPrice) price = new Array(labels.length).fill(null);

        const historyLength = labels.length;

        // Prognose auf futureHours begrenzen
        const lastMins = lastLiveMins !== null ? lastLiveMins : Math.floor(Date.now() / 900000) * 15;
        const endMinutes = file ? Infinity : lastMins + futureHours * 60;

        for (let i = startIndex; i < forecastData.labels.length; i++) {
            const fMins = forecastAbsMins[i];
            if (!file && forecastData.labels[i]) {
                if (fMins === null || !Number.isFinite(fMins)) continue;
                if (fMins > endMinutes) break;
            }
            labels.push((fMins !== null && Number.isFinite(fMins)) ? fmtTime(fMins) : forecastData.labels[i]);
            rememberHybridLabelDate(fMins, forecastData.labels[i]);
            pv.push(valueAt(operatingPv.operating, i));
            home.push(valueAt(forecastData.home, i));
            bat.push(valueAt(balance.battery, i));
            grid.push(valueAt(balance.grid, i));
            soc.push(valueAt(forecastSoc, i));
            weatherPotential.push(valueAt(operatingPv.weatherPotential, i));
            directMarketingMarketPrice.push(directMarketing ? valueAt(forecastData.market_price, i) : null);
            directMarketingMarketNetSell.push(directMarketing ? valueAt(forecastData.direct_marketing_market_net_sell_ct, i) : null);
            storageTargetCurve.push(forecastData.storage_target_curve ? (forecastData.storage_target_curve[i] ?? null) : null);
            marketCharge.push(forecastData.market_charge ? (forecastData.market_charge[i] || 0) : 0);
            predumpHeadroomW.push(forecastData.predump_w ? Math.max(0, parseFloat(forecastData.predump_w[i]) || 0) : 0);
            predumpCandidateW.push(forecastData.predump_candidate_w ? Math.max(0, parseFloat(forecastData.predump_candidate_w[i]) || 0) : 0);
            homeIncludingWallbox.push(null);
            if (hasWb1) wb.push(valueAt(forecastData.wb, i));
            if (hasWb2) wb2.push(valueAt(forecastData.wb2, i));
            if (hasWp) wp.push(valueAt(forecastData.wp, i));
            if (hasHs) hs.push(0);
            if (hasClimate) climate.push(valueAt(forecastData.climate, i));
            if (hasPrice) price.push(valueAt(forecastData.price, i));
            dv_grid.push(valueAt(forecastData.dv_grid, i));

            pv_m1.push(forecastData.pv_m1 ? (forecastData.pv_m1[i] ?? null) : null);
            pv_m2.push(forecastData.pv_m2 ? (forecastData.pv_m2[i] ?? null) : null);
            pv_m3.push(forecastData.pv_m3 ? (forecastData.pv_m3[i] ?? null) : null);
            pv_ensemble.push(forecastData.pv_ensemble ? (forecastData.pv_ensemble[i] ?? null) : null);
        }

        // Forecast-Teil weich anzeigen; der Live-Anteil bleibt unverändert.
        // SoC-Prognose nicht nachträglich glätten: sie folgt der Batterie-Bilanz.

        const dashIfNegOrFore = (arr, baseDash = undefined) => (ctx) => {
                if (ctx.p0DataIndex === undefined) return baseDash;
            const isFore = ctx.p0DataIndex >= historyLength - 1;
            const isNeg = chartFlipNegatives && arr && (arr[ctx.p0DataIndex] < 0 || arr[ctx.p1DataIndex] < 0);
            if (isFore && isNeg) return [5, 5];
            if (isFore) return [5, 5];
            if (isNeg) return [2, 2];
            return baseDash;
        };

        let datasets = [];
        if (dv_grid.length > 0 && Math.max(...dv_grid) > 0) {
            datasets.push({ label: 'Direktvermarktung (Verkauf)', data: dv_grid, backgroundColor: 'rgba(16, 185, 129, 0.6)', borderColor: '#10b981', type: 'bar', borderWidth: 1, yAxisID: 'y', order: 0 });
        }
        const forecastSocCurrent = !forecastData.storage_projection_status
            || forecastData.storage_projection_status.soc_curve_current !== false;
        pushPredumpCandidateDataset(datasets, predumpCandidateW, { borderDash: dashIfNegOrFore(null, [4, 4]) });
        pushPredumpHeadroomDataset(datasets, predumpHeadroomW, { borderDash: dashIfNegOrFore(null) });

        datasets.push(
            { label: directMarketing ? 'PV betrieblich verfügbar (Plan)' : 'Sonne (PV)', data: pv, borderColor: getFlowColor('pv', '#ffc107'), backgroundColor: flowColorAlpha('pv', 0.15, '#ffc107'), fill: true, ...directMarketingPvDisplayStyle(forecastData), pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNegOrFore(null) }, order: 10 }
        );

        if (directMarketing) datasets.push({label: 'PV-Wetterpotential', data: weatherPotential,
            borderColor: getFlowColor('pv', '#ffc107'), fill: false, borderDash: [3, 4],
            ...directMarketingPvDisplayStyle(forecastData, true), pointRadius: 0,
            borderWidth: 1.5, yAxisID: 'y', order: 11});

        // --- NEU: PEAK SHAVING OVERLAY ---
        if (!directMarketing && typeof SHOW_PEAK_SHAVING !== 'undefined' && SHOW_PEAK_SHAVING && typeof E3DC_LIMITS !== 'undefined' && E3DC_LIMITS.einspeise > 0) {
            let limitLineData = pv.map((_, i) => {
                if (home[i] == null || pv[i] == null) return null;
                let h = home[i] || 0;
                let w = wp[i] || 0;
                let c = climate[i] || 0;
                let maxAc = h + w + c + E3DC_LIMITS.einspeise;
                let rawLimit = E3DC_LIMITS.wr > 0 ? Math.min(E3DC_LIMITS.wr, maxAc) : maxAc;
                return Math.min(rawLimit, pv[i]);
            });

            let kuppeData = [...pv];
            let gridLimit = pv.map((_, i) => {
                if (home[i] == null || wb[i] === null || wb2[i] === null) return null;
                let h = home[i] || 0;
                let w = wp[i] || 0;
                let c = climate[i] || 0;
                let b = (wb[i] || 0) + (wb2[i] || 0);
                let gl = E3DC_LIMITS.einspeise + h + w + c + Math.abs(b);
                return chartFlipNegatives ? gl : -gl;
            });

            datasets.push({ label: '__HIDDEN__Abregel-Limit', data: limitLineData, showLine: false, borderColor: 'rgba(32, 201, 151, 0)', backgroundColor: 'rgba(32, 201, 151, 0)', borderWidth: 0, pointRadius: 0, pointHoverRadius: 0, pointHitRadius: 0, hoverBorderWidth: 0, fill: false, tension: 0.3, yAxisID: 'y', order: 9 });
            datasets.push({ label: 'Peak-Ersparnis', data: kuppeData, showLine: false, borderColor: 'rgba(32, 201, 151, 0)', fill: { target: '-1', above: 'rgba(32, 201, 151, 0.7)', below: 'rgba(32, 201, 151, 0)' }, tension: 0.3, pointRadius: 0, pointHoverRadius: 0, pointHitRadius: 0, borderWidth: 0, yAxisID: 'y', order: 8 });
            datasets.push({ label: 'Netzeinspeise-Limit', data: gridLimit, borderColor: 'rgba(255, 0, 0, 0.5)', borderDash: [5, 5], fill: false, tension: 0.3, pointRadius: 0, borderWidth: 1, yAxisID: 'y', order: 11 });
        }

        datasets.push(
            { label: 'Hausverbrauch', data: home, borderColor: getFlowColor('home', '#0dcaf0'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNegOrFore(null) }, order: 10 },
            { label: directMarketing ? 'Batterie (DV-Plan)' : 'Batterie', data: mapFlip(bat), borderColor: getFlowColor('battery', '#198754'), tension: directMarketing ? 0 : 0.3, stepped: directMarketing ? 'after' : false, spanGaps: false, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNegOrFore(bat) }, order: 10 },
            { label: directMarketing ? 'Netz (DV-Plan)' : 'Netz', data: mapFlip(grid), borderColor: getFlowColor('grid', '#6c757d'), tension: directMarketing ? 0 : 0.3, stepped: directMarketing ? 'after' : false, spanGaps: false, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNegOrFore(grid) }, order: 10 }
        );
        datasets.push({
            label: directMarketing ? 'DV-SoC-Prognose (%)' : forecastSocCurrent
                ? 'Standard-SoC-Prognose (%)'
                : 'SoC-Planung (nicht aktuell) (%)',
            data: soc,
            borderColor: directMarketing ? '#8b5cf6' : '#20c997',
            backgroundColor: 'rgba(32,201,151,0.08)',
            tension: directMarketing ? 0 : 0.45,
            cubicInterpolationMode: directMarketing ? undefined : 'monotone',
            spanGaps: false,
            stepped: false,
            pointRadius: 0,
            borderWidth: 2,
            yAxisID: 'y1',
            segment: { borderDash: dashIfNegOrFore(null, forecastSocCurrent ? undefined : [5, 5]) },
            order: 4
        });
        if (homeIncludingWallbox.some(v => v !== null)) datasets.push({label: 'Haus inkl. Wallbox (unbekannt)',
            data: homeIncludingWallbox, borderColor: getFlowColor('home', '#0dcaf0'), borderDash: [4, 4],
            spanGaps: false, pointRadius: 2, yAxisID: 'y'});
        const hybridCurrentSoc = file ? null : currentLiveSocForChart();
        if (hybridCurrentSoc !== null && labels.length > 0) {
            const markerIndex = Math.max(0, Math.min(labels.length - 1, historyLength > 0 ? historyLength - 1 : 0));
            const markerData = labels.map((label, index) => index === markerIndex ? hybridCurrentSoc : null);
            datasets.push({
                label: 'Aktueller SoC (Messwert)',
                data: markerData,
                showLine: false,
                borderColor: '#22c55e',
                backgroundColor: '#22c55e',
                pointRadius: 6,
                pointHoverRadius: 8,
                pointStyle: 'circle',
                yAxisID: 'y1',
                order: 0
            });
        }
        pushStorageTargetCurveDataset(datasets, storageTargetCurve, { borderDash: dashIfNegOrFore(null, [6, 4]) });
        pushMarketChargeDataset(datasets, marketCharge, { borderDash: dashIfNegOrFore(null, [6, 4]) });

        if (wb.length > 0 && Math.max(...wb.map(Math.abs)) > 0) datasets.push({ label: 'Wallbox 1', data: mapFlip(wb), borderColor: getFlowColor('wallbox', '#2ecc71'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNegOrFore(wb) }, order: 10 });
        if (wb2.length > 0 && Math.max(...wb2.map(Math.abs)) > 0) datasets.push({ label: 'Wallbox 2', data: mapFlip(wb2), borderColor: getFlowColor('wallbox2', '#34d399'), borderDash: [2, 3], tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNegOrFore(wb2, [2, 3]) }, order: 10 });
        if (hs.length > 0 && Math.max(...hs) > 0) datasets.push({ label: 'Heizstab', data: hs, borderColor: getFlowColor('heater', '#fd7e14'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNegOrFore(null) }, order: 10 });
        if (wp.length > 0 && Math.max(...wp) > 0) datasets.push({ label: 'Wärmepumpe', data: wp, borderColor: getFlowColor('heatpump', '#f97316'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNegOrFore(null) }, order: 10 });
        if (climate.length > 0 && Math.max(...climate) > 0) datasets.push({ label: 'Klima', data: climate, borderColor: getFlowColor('climate', '#38bdf8'), tension: 0.3, pointRadius: 0, borderWidth: 2, yAxisID: 'y', segment: { borderDash: dashIfNegOrFore(null) }, order: 10 });

        let yAxes = {
            y: { type: 'linear', display: true, position: 'left', grid: { color: gridColor }, ticks: { color: textColor } },
            y1: { type: 'linear', display: true, position: 'right', min: 0, max: 100, grid: { drawOnChartArea: false }, ticks: { color: textColor } }
        };

        const hasPriceAxis = pushElectricityPriceDataset(datasets, price, 'y2', 'Strompreis');
        const hasMarketWindowPrice = pushElectricityPriceDataset(
            datasets,
            directMarketingMarketPrice,
            'y2',
            'DV Marktpreis (Verkauf)',
            {borderColor: '#0ea5e9', borderWidth: 3, order: 9}
        );
        const hasMarketWindowNetSell = pushElectricityPriceDataset(
            datasets,
            directMarketingMarketNetSell,
            'y2',
            'DV Netto-Verkaufspreis',
            {borderColor: '#22c55e', borderWidth: 2.5, order: 8}
        );
        if (hasPriceAxis || hasMarketWindowPrice || hasMarketWindowNetSell) {
            yAxes['y2'] = { type: 'linear', display: true, position: 'right', grid: { drawOnChartArea: false }, ticks: { color: textColor } };
        }

        const marketBaseline = datasets.map(dataset => ({...dataset, data: Array.isArray(dataset.data) ? dataset.data.slice() : []}));
        applyMarketFlowSeries(datasets, marketFlowSeries(marketData, timestamps, historyLength),
            bat, grid, mapFlip, dashIfNegOrFore);
        const marketView = appendMarketSocDatasets(datasets, marketData, timestamps, 'y1', historyLength, marketData.market_planning_end_ts_ms);
        datasets = applyHiddenState(datasets);
        const hybridTimeContext = buildCompactChartTimeContext(timestamps, labels, gridColor, textColor, isDarkMode, 8);
        labels = hybridTimeContext.labels;
        const hybridTooltipTitle = items => marketSocTooltipTitle(items, hybridTimeContext.tooltipTitle);
        const buildHybridXScale = () => marketView.complete
            ? marketSocXScale(marketView, timestamps, hybridTimeContext.xScale)
            : hybridTimeContext.xScale;
        const hybridTooltipFilter = item => {
            if (!item.dataset || String(item.dataset.label || '').includes('__HIDDEN__') || item.raw === null) return false;
            if (item.dataset.label === 'Peak-Ersparnis') {
                const limit = item.chart.data.datasets.find(dataset => dataset.label === '__HIDDEN__Abregel-Limit');
                if (limit && chartRawY(item) <= (typeof limit.data[item.dataIndex] === 'object' ? limit.data[item.dataIndex]?.y : limit.data[item.dataIndex])) return false;
            }
            return true;
        };
        const hybridTooltipLabel = ctx => {
            const marketText = marketSocTooltip(ctx);
            if (marketText !== null) return marketText;
            const label = String(ctx.dataset.label || '');
            if (label.includes('__HIDDEN__') || ctx.raw === null) return '';
            let cleanLabel = label.replace(/\s\([^)]+\)/, '');
            let value = chartRawY(ctx);
            const unit = label.includes('SoC') ? '%' : label.toLowerCase().includes('preis') ? 'ct/kWh' : 'W';
            if (cleanLabel === 'Batterie') {
                const original = ctx.dataset.flowRaw ? ctx.dataset.flowRaw[ctx.dataIndex] : bat[ctx.dataIndex];
                if (ctx.dataset.flowRaw) value = original;
                cleanLabel = original > 0 ? 'Laden' : original < 0 ? 'Entladen' : 'Batterie';
                value = Math.abs(value);
            } else if (cleanLabel === 'Netz') {
                const original = ctx.dataset.flowRaw ? ctx.dataset.flowRaw[ctx.dataIndex] : grid[ctx.dataIndex];
                if (ctx.dataset.flowRaw) value = original;
                cleanLabel = original > 0 ? 'Netzbezug' : original < 0 ? 'Einspeisung' : 'Netz';
                value = Math.abs(value);
            } else if (cleanLabel.startsWith('Wallbox')) {
                const original = (cleanLabel === 'Wallbox 2' ? wb2 : wb)[ctx.dataIndex];
                if (original < -50) cleanLabel += ' V2H';
                value = Math.abs(value);
            } else if (cleanLabel === 'Peak-Ersparnis') {
                const limit = ctx.chart.data.datasets.find(dataset => dataset.label === '__HIDDEN__Abregel-Limit');
                if (limit) value = Math.round(value - (typeof limit.data[ctx.dataIndex] === 'object' ? limit.data[ctx.dataIndex]?.y : limit.data[ctx.dataIndex]));
            }
            const measured = ctx.dataIndex < historyLength || label === 'Aktueller SoC (Messwert)';
            const forecastSeries = ['Sonne', 'PV betrieblich verfügbar', 'Hausverbrauch', 'Batterie', 'Netz', 'SoC',
                'Standard-SoC-Prognose', 'DV-SoC-Prognose', 'SoC-Planung', 'SoC ohne Marktaktionen', 'SoC-Historie', 'Wallbox 1', 'Wallbox 2', 'Wärmepumpe', 'Klima', 'Heizstab'];
            const sourceLabel = label.replace(/\s\([^)]+\)/g, '').trim();
            const sourceNote = forecastSeries.includes(sourceLabel)
                ? (measured ? 'Messwert' : (directMarketing && ['PV betrieblich verfügbar', 'Batterie', 'Netz', 'DV-SoC-Prognose'].includes(sourceLabel) ? 'DV-Plan' : 'Prognose')) : '';
            return ` ${cleanLabel}: ${value} ${unit}${sourceNote ? ` · ${sourceNote}` : ''}`;
        };
        const hybridTooltip = {...chartTooltipPlacement(), filter: hybridTooltipFilter,
            callbacks: {title: hybridTooltipTitle,
                label: ctx => {
                    const text = hybridTooltipLabel(ctx);
                    return Array.isArray(text) ? text.flatMap(line => chartTooltipLines(ctx, line)) : chartTooltipLines(ctx, text);
                }}};

        if (liveLineChart) {
            liveLineChart.resetZoom();
            liveLineChart.options.interaction = marketSocInteraction(marketView);
            liveLineChart.options.plugins.legend.display = true;
            liveLineChart.data.labels = labels; liveLineChart.data.datasets = datasets;
            liveLineChart.options.plugins.tooltip = hybridTooltip;
            liveLineChart.options.scales = { x: buildHybridXScale(), ...yAxes };
            liveLineChart.update('none');
        } else {
            const ctx = document.getElementById('liveChartCanvas').getContext('2d');
            liveLineChart = new Chart(ctx, {
                type: 'line', data: { labels: labels, datasets: datasets },
                options: {
                    responsive: true, maintainAspectRatio: false, interaction: marketSocInteraction(marketView),
                    plugins: {
                        legend: {
                            position: 'top',
                            labels: {
                                usePointStyle: true, boxWidth: 8, padding: 15, color: textColor,
                                filter: function(item, chart) { return item.text && !item.text.includes('__HIDDEN__'); }
                            },
                            onClick: function(e, legendItem, legend) {
                                const index = legendItem.datasetIndex;
                                const ci = legend.chart;
                                const isHidden = ci.isDatasetVisible(index);
                                if (isHidden) ci.hide(index); else ci.show(index);
                                legendItem.hidden = isHidden;
                                saveHiddenDataset(legendItem.text, isHidden);
                            }
                        },
                        tooltip: hybridTooltip,
                        zoom: {
                            pan: { enabled: true, mode: 'x' },
                            zoom: { wheel: { enabled: true }, pinch: { enabled: true }, mode: 'x' }
                        }
	                    }, scales: { x: buildHybridXScale(), ...yAxes }
                }
            });
            const canvas = document.getElementById('liveChartCanvas');
            if (canvas) canvas.ondblclick = () => { if (liveLineChart) liveLineChart.resetZoom(); };
        }

        expireMarketSocChart(liveLineChart, marketView, marketBaseline, hybridTimeContext.xScale,
            marketData, document.getElementById('liveChartContainer'));
    })
    .catch(err => {
        if (isCurrentJsChartRequest('hybrid', requestGeneration)) {
            console.error("Fehler beim Laden des Hybrid-Diagramms:", err);
        }
    })
    .finally(() => {
        // Der Minutentakt läuft auch nach einem gescheiterten Abruf und nach einer Fehlermeldung weiter.
        scheduleJsChartAutoRefresh('hybrid', requestGeneration, () => {
            const container = document.getElementById('liveChartContainer');
            if (container && container.style.display === 'block') loadJsHybridChart(currentLiveHours, file);
        });
    });
}

function loadJsPriceChart(hours, file = null) {
    const requestGeneration = beginJsChartRequest('price');
    currentLiveHours = hours;

    let urlLive = 'get_chart_data.php?hours=' + hours;
    if (file) urlLive += '&file=' + encodeURIComponent(file);

    let urlFore = 'get_forecast_data.php';
    if (file) urlFore += '?file=' + encodeURIComponent(file);

    let urlStats = 'get_live_json.php';
    if (file) urlStats = (window.location.pathname.includes('mobile.php') ? 'mobile.php' : 'index.php') + '?action=get_daily_stats&file=' + encodeURIComponent(file);

    Promise.all([
        fetch(urlLive).then(r => r.json()),
        fetch(urlFore).then(r => r.json()),
        (urlStats.startsWith('get_live_json.php')
            ? e3dcFetchLiveJson(urlStats)
            : fetch(urlStats)
        ).then(r => r.json())
    ]).then(([data, forecastData, statsData]) => {
        if (!isCurrentJsChartRequest('price', requestGeneration)) return;
        if (data.error) return;
        if (forecastData.error || !forecastData.labels) forecastData = { labels: [], price: [] };

        const isDarkMode = typeof DARK_MODE !== 'undefined' ? DARK_MODE : true;
        const textColor = isDarkMode ? '#aaa' : '#666';
        const gridColor = isDarkMode ? '#333' : '#e9ecef';

        let labels = [...data.labels];
        const priceTimestamps = labels.map((_, index) => chartTimestampMs(data.timestamps && data.timestamps[index]));
        let price = data.price ? [...data.price] : new Array(labels.length).fill(null);
        let ecoScore = data.boersenpreis_index ? [...data.boersenpreis_index] : new Array(labels.length).fill(null);

        const historyLength = labels.length;
        let startIndex = 0;
        let lastLiveMins = 0;
        let lastLiveLabel = labels[labels.length - 1];
        if (!file && lastLiveLabel) {
            let [lh, lm] = lastLiveLabel.split(':').map(Number);
            lastLiveMins = lh * 60 + lm;
            for (let i = 0; i < forecastData.labels.length; i++) {
                let [fh, fm] = forecastData.labels[i].split(':').map(Number);
                let fMins = fh * 60 + fm;
                if (fMins > lastLiveMins || (lastLiveMins > 1380 && fMins < 120)) { startIndex = i; break; }
            }
        }

        const endMinutes = file ? Infinity : lastLiveMins + hours * 60;
        let prevFMins = lastLiveMins;

        for (let i = startIndex; i < forecastData.labels.length; i++) {
            if (!file && forecastData.labels[i]) {
                let [fh, fm] = forecastData.labels[i].split(':').map(Number);
                let fMins = fh * 60 + fm;
                while (fMins < prevFMins - 60) fMins += 1440;
                if (fMins > endMinutes) break;
                prevFMins = fMins;
            }
            labels.push(forecastData.labels[i]);
            priceTimestamps.push(chartTimestampMs(forecastData.timestamps && forecastData.timestamps[i]));
            price.push(forecastData.price ? (forecastData.price[i] ?? null) : null);
            ecoScore.push(forecastData.boersenpreis_index ? (forecastData.boersenpreis_index[i] ?? null) : null);
        }

        let datasets = [];
        let yAxes = {};
        if (pushElectricityPriceDataset(datasets, price, 'y', 'Strompreis (ct/kWh)', { fill: true, borderWidth: 2 })) {
            yAxes['y'] = { type: 'linear', display: true, position: 'left', grid: { color: gridColor }, ticks: { color: textColor } };
        }

        if (ecoScore.some(s => s !== null && s !== undefined)) {
            datasets.push({ label: 'Börsenpreis-Index', data: ecoScore, borderColor: '#10b981', backgroundColor: 'rgba(16, 185, 129, 0.1)', fill: false, stepped: true, tension: 0, pointRadius: 0, borderWidth: 2, yAxisID: 'y1', spanGaps: false, borderDash: [5, 5] });
            yAxes['y1'] = { type: 'linear', display: true, position: 'right', grid: { drawOnChartArea: false, color: gridColor }, min: 0, max: 100, ticks: { color: '#10b981' } };
        }

        let costs = statsData.costs || (statsData.stats && statsData.stats.costs) || null;
        if (costs && costs.avg_price > 0 && price.some(p => p !== null)) {
            datasets.push({ label: 'Ø-Bezugspreis', data: new Array(labels.length).fill(costs.avg_price), borderColor: '#0dcaf0', borderDash: [4, 4], tension: 0, pointRadius: 0, borderWidth: 2, fill: false, yAxisID: 'y' });
        }

        const priceTimeContext = buildCompactChartTimeContext(priceTimestamps, labels, gridColor, textColor, isDarkMode, 12);
        const priceXScale = priceTimeContext.xScale;
        labels = priceTimeContext.labels;
        const priceTooltip = {
            ...chartTooltipPlacement(),
            filter: item => !!item.dataset.label && !item.dataset.label.includes('__HIDDEN__'),
            callbacks: {
                title: priceTimeContext.tooltipTitle,
                label: ctx => chartTooltipLines(ctx, ctx.dataset.label === 'Strompreis (ct/kWh)'
                    ? electricityPriceTooltipLabel(ctx, ecoScore)
                    : ` ${ctx.dataset.label}: ${chartRawY(ctx)}`)
            }
        };

        if (liveLineChart) {
            liveLineChart.resetZoom();
            liveLineChart.options.plugins.legend.display = true;
            liveLineChart.data.labels = labels; liveLineChart.data.datasets = datasets;
            liveLineChart.options.scales = { x: priceXScale, ...yAxes };
            liveLineChart.options.plugins.tooltip = priceTooltip;
            liveLineChart.update('none');
        } else {
            const ctx = document.getElementById('liveChartCanvas').getContext('2d');
            liveLineChart = new Chart(ctx, { type: 'line', data: { labels: labels, datasets: datasets }, options: { responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false }, plugins: { legend: { position: 'top', labels: { usePointStyle: true, boxWidth: 8, padding: 15, color: textColor, filter: function(item) { return item.text && !item.text.includes('__HIDDEN__'); } }, onClick: function(e, legendItem, legend) { const index = legendItem.datasetIndex; const ci = legend.chart; const isHidden = ci.isDatasetVisible(index); if (isHidden) ci.hide(index); else ci.show(index); legendItem.hidden = isHidden; saveHiddenDataset(legendItem.text, isHidden); } }, tooltip: priceTooltip, zoom: { pan: { enabled: true, mode: 'x' }, zoom: { wheel: { enabled: true }, pinch: { enabled: true }, mode: 'x' } } }, scales: { x: priceXScale, ...yAxes } } });
        }

        const detailsEl = document.getElementById('diagramDetails');
        if (detailsEl) {
            if (costs) {
                const eegRevenue = Number(costs.eeg_revenue || 0);
                const netCost = Number(costs.total || 0) - eegRevenue;
                let c = `Ø-Bezugspreis: <span class="text-body">${costs.avg_price} ct/kWh</span> | Tageskosten netto: <span class="text-body fw-bolder">${netCost.toFixed(2)} €</span>`;
                if (eegRevenue > 0) c += ` | EEG: <span class="text-success fw-bolder">+ ${eegRevenue.toFixed(2)} €</span>`;
                c += '<br>';
                c += `<span class="text-muted small">Anteilig: Haus ${costs.home} € | WB ${costs.wb} € | WP ${costs.wp} € | Bat ${costs.bat} €</span>`;
                detailsEl.innerHTML = c; detailsEl.style.display = 'block';
            } else {
                detailsEl.style.display = 'none';
            }
        }
    }).catch(e => {
        if (isCurrentJsChartRequest('price', requestGeneration)) {
            console.error("Fehler beim Laden des Preis-Diagramms:", e);
        }
    }).finally(() => {
        // Der Minutentakt läuft auch nach einem gescheiterten Abruf und nach einer Fehlermeldung weiter.
        scheduleJsChartAutoRefresh('price', requestGeneration, () => {
            const container = document.getElementById('liveChartContainer');
            if (container && container.style.display === 'block') loadJsPriceChart(currentLiveHours, file);
        });
    });
}

window.addEventListener('themeChanged', () => {
    if (liveLineChart) {
        const isDarkMode = typeof DARK_MODE !== 'undefined' ? DARK_MODE : true;
        const t = isDarkMode ? '#aaa' : '#666'; const g = isDarkMode ? '#333' : '#e9ecef';
        liveLineChart.options.plugins.legend.labels.color = t;
        if (typeof liveLineChart.config.options.scales.x.grid.color !== 'function') {
            liveLineChart.options.scales.x.grid.color = g;
        }
        liveLineChart.options.scales.x.ticks.color = t;
        for (let s in liveLineChart.options.scales) {
            if (s.startsWith('y')) {
                if (liveLineChart.options.scales[s].grid) liveLineChart.options.scales[s].grid.color = g;
                if (liveLineChart.options.scales[s].ticks) liveLineChart.options.scales[s].ticks.color = t;
            }
        }
        liveLineChart.update('none');
    }
});

/**
 * ============================================================
 * =               CORE LIVE DATA PROCESSING                  =
 * ============================================================
 */

function _formatWeatherAlertTime(value) {
    if (!value) return '';
    const raw = typeof value === 'string' ? value.trim() : value;
    const numeric = typeof raw === 'number'
        ? raw
        : (/^\d+(\.\d+)?$/.test(String(raw)) ? Number(raw) : null);
    const d = numeric !== null
        ? new Date(numeric < 100000000000 ? numeric * 1000 : numeric)
        : new Date(raw);
    if (Number.isNaN(d.getTime())) return '';
    const now = new Date();
    const today = now.toDateString();
    const tomorrow = new Date(now.getTime() + 86400000).toDateString();
    const hm = d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
    if (d.toDateString() === today) return 'Heute ' + hm;
    if (d.toDateString() === tomorrow) return 'Morgen ' + hm;
    return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' }) + ' ' + hm;
}

function _weatherAlertEntries(alert) {
    return alert && Array.isArray(alert.alerts) ? alert.alerts : [];
}

let weatherAlertDetailTitle = 'Wetterhinweis';
let weatherAlertDetailText = '';

function _weatherAlertText(alert) {
    if (!alert) return '';
    const parts = [
        alert.title,
        alert.summary,
        alert.event,
        alert.headline,
        alert.description,
        alert.instruction,
        alert.risk && alert.risk.reason,
        alert.risk && alert.risk.source
    ];
    _weatherAlertEntries(alert).forEach(entry => {
        parts.push(
            entry.event,
            entry.headline,
            entry.description,
            entry.instruction,
            entry.severity,
            entry.event_codes && entry.event_codes.GROUP,
            entry.event_codes && entry.event_codes.II
        );
    });
    return parts.filter(Boolean).join(' ').toLowerCase();
}

function _weatherAlertEntryTitle(entry) {
    if (!entry) return 'Wetterwarnung';
    const headline = String(entry.headline || '').trim();
    const event = String(entry.event || '').trim();
    if (headline && event && !headline.toLowerCase().includes(event.toLowerCase())) {
        return headline + ' (' + event + ')';
    }
    return headline || event || 'Wetterwarnung';
}

function _weatherAlertEntryPeriod(entry) {
    if (!entry) return 'Zeitraum nicht angegeben';
    const start = _formatWeatherAlertTime(entry.start || entry.onset || entry.effective || entry.start_ts);
    const end = _formatWeatherAlertTime(entry.end || entry.expires || entry.valid_to || entry.end_ts);
    if (start && end) return 'Gültig: ' + start + ' bis ' + end;
    if (start) return 'Gültig ab: ' + start;
    if (end) return 'Gültig bis: ' + end;
    return 'Zeitraum nicht angegeben';
}

function _weatherAlertDetailLines(alert) {
    if (!alert) return ['Keine Wetterdetails verfügbar.'];
    const entries = _weatherAlertEntries(alert);
    const lines = [];
    entries.slice(0, 5).forEach((entry, index) => {
        const item = entry || {};
        const prefix = entries.length > 1 ? (index + 1) + '. ' : '';
        lines.push(prefix + _weatherAlertEntryTitle(item));
        lines.push(_weatherAlertEntryPeriod(item));
        if (item.region) lines.push('Gebiet: ' + item.region);
        const level = parseInt(item.level || 0, 10);
        const severityParts = [
            item.severity ? String(item.severity) : null,
            Number.isFinite(level) && level > 0 ? 'Stufe ' + level : null
        ].filter(Boolean);
        if (severityParts.length) lines.push('Schwere: ' + severityParts.join(' / '));
        if (index < Math.min(entries.length, 5) - 1) lines.push('');
    });
    if (entries.length > 5) {
        lines.push('');
        lines.push('+' + (entries.length - 5) + ' weitere Warnungen');
    }

    const risk = alert.risk || {};
    if (!entries.length && risk.active) {
        lines.push(alert.title || 'Gewitterrisiko');
        lines.push('Gültig ab: ' + (_formatWeatherAlertTime(alert.start || risk.time) || 'jetzt'));
        if (risk.reason) lines.push(String(risk.reason));
    } else if (!entries.length) {
        lines.push(alert.summary || alert.title || 'Wetterdaten am Anlagenstandort.');
        const period = _weatherAlertEntryPeriod(alert);
        if (period !== 'Zeitraum nicht angegeben') lines.push(period);
    }

    const controlSummary = alert.control_summary || (alert.storm_guard && alert.storm_guard.control_summary);
    if (controlSummary) {
        lines.push('');
        lines.push('Regelung: ' + controlSummary);
    }
    if (alert.stale) {
        lines.push('');
        lines.push('Datenstand: Wetterdaten veraltet.');
    }
    return lines.filter(line => line !== null && line !== undefined && String(line).trim() !== '');
}

function _weatherAlertDetailText(alert) {
    return _weatherAlertDetailLines(alert).join('\n');
}

function _ensureWeatherAlertDetailsModal() {
    let modalEl = document.getElementById('weather-alert-details-modal');
    if (modalEl) return modalEl;
    document.body.insertAdjacentHTML('beforeend', `
        <div class="modal fade" id="weather-alert-details-modal" tabindex="-1" aria-hidden="true">
            <div class="modal-dialog modal-dialog-centered modal-dialog-scrollable">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title" id="weather-alert-details-title">Wetterhinweis</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Schließen"></button>
                    </div>
                    <div class="modal-body" id="weather-alert-details-body"></div>
                </div>
            </div>
        </div>
    `);
    return document.getElementById('weather-alert-details-modal');
}

function showWeatherAlertDetails(event) {
    if (event) {
        event.preventDefault();
        event.stopPropagation();
    }
    const title = weatherAlertDetailTitle || 'Wetterhinweis';
    const detailText = weatherAlertDetailText || 'Keine Wetterdetails verfügbar.';
    const modalEl = _ensureWeatherAlertDetailsModal();
    const titleEl = document.getElementById('weather-alert-details-title');
    const bodyEl = document.getElementById('weather-alert-details-body');
    if (titleEl) titleEl.textContent = title;
    if (bodyEl) {
        bodyEl.textContent = detailText;
        bodyEl.style.whiteSpace = 'pre-line';
    }
    if (modalEl && window.bootstrap && window.bootstrap.Modal) {
        let modal = window.bootstrap.Modal.getInstance(modalEl);
        if (!modal) modal = new window.bootstrap.Modal(modalEl);
        modal.show();
    } else {
        alert(title + '\n\n' + detailText);
    }
}

function bindWeatherAlertBadgeDetails(badge) {
    badge
        .css('cursor', 'pointer')
        .attr('role', 'button')
        .attr('tabindex', '0')
        .off('click.weatherAlert keydown.weatherAlert')
        .on('click.weatherAlert', showWeatherAlertDetails)
        .on('keydown.weatherAlert', function(event) {
            if (event.key === 'Enter' || event.key === ' ') showWeatherAlertDetails(event);
        });
}

function _weatherAlertPrimaryText(alert) {
    if (!alert) return '';
    const entries = _weatherAlertEntries(alert);
    const first = entries.length ? entries[0] : null;
    const parts = [
        alert.title,
        alert.summary,
        alert.event,
        alert.headline,
        alert.description,
        alert.instruction
    ];
    if (first) {
        parts.push(
            first.event,
            first.headline,
            first.description,
            first.instruction,
            first.severity,
            first.event_codes && first.event_codes.GROUP,
            first.event_codes && first.event_codes.II
        );
    } else {
        parts.push(alert.risk && alert.risk.reason);
    }
    return parts.filter(Boolean).join(' ').toLowerCase();
}

function _weatherAlertLevel(alert) {
    const levels = [
        parseInt(alert && alert.highest_level || 0, 10),
        parseInt(alert && alert.risk && alert.risk.level || 0, 10)
    ];
    _weatherAlertEntries(alert).forEach(entry => levels.push(parseInt(entry.level || 0, 10)));
    return Math.max(0, ...levels.filter(Number.isFinite));
}

function _weatherAlertHasSignal(alert) {
    if (!alert) return false;
    const entries = _weatherAlertEntries(alert);
    const risk = alert.risk || {};
    const text = _weatherAlertText(alert);
    const level = _weatherAlertLevel(alert);
    if (alert.active === true || alert.thunderstorm_active === true || risk.active === true) return true;
    if (entries.length > 0 || level > 0) return true;
    if (/gewitter|unwetter|sturm|orkan|hagel|warnung|glätte|frost|schnee|regen|wind/.test(text)) {
        return !/keine\s+(aktive\s+)?(dwd-)?warnung|keine\s+wetterwarnung|keine\s+erhoehte|keine\s+erhöhte/.test(text);
    }
    return false;
}

function _weatherAlertIsThunder(alert) {
    const text = _weatherAlertText(alert);
    return !!(alert && alert.thunderstorm_active)
        || _weatherAlertEntries(alert).some(entry => entry && entry.thunderstorm)
        || /gewitter|thunder|convective|konvektiv|hagel/.test(text);
}

function _weatherAlertHasWeatherData(alert) {
    if (!alert) return false;
    const risk = alert.risk || {};
    return _weatherAlertHasSignal(alert)
        || !!alert.stale
        || risk.weather_code !== undefined
        || risk.precip_mm !== undefined
        || risk.showers_mm !== undefined
        || !!risk.reason;
}

function _weatherAlertVisual(alert) {
    const risk = (alert && alert.risk) || {};
    const text = _weatherAlertText(alert);
    const primaryText = _weatherAlertPrimaryText(alert);
    const level = _weatherAlertLevel(alert);
    const code = Number(risk.weather_code);
    const hasWeatherCode = Number.isFinite(code);
    const precip = Number(risk.precip_mm || 0) + Number(risk.showers_mm || 0);
    const negativeWeatherText = /keine\s+(aktive\s+)?(dwd-)?warnung|keine\s+wetterwarnung|keine\s+erhoehte|keine\s+erhöhte|no active|no elevated/.test(text);
    const negativePrimaryText = /keine\s+(aktive\s+)?(dwd-)?warnung|keine\s+wetterwarnung|keine\s+erhoehte|keine\s+erhöhte|no active|no elevated/.test(primaryText);
    const isThunderCode = hasWeatherCode && [95, 96, 99].includes(code);
    const isThunder = !negativeWeatherText && (_weatherAlertIsThunder(alert) || isThunderCode);
    // „Temperatur“ steht auch in Frost- und Glättetexten des DWD und ist deshalb kein Hitzemerkmal.
    const isHeat = !negativeWeatherText && /hitze|hitzewarnung|heiß|heiss|heat/.test(text);
    const isWinter = !negativeWeatherText && (/schnee|glätte|glaette|frost|eisregen|glatteis|snow|ice/.test(text) || (hasWeatherCode && ((code >= 71 && code <= 77) || code === 85 || code === 86)));
    const isRain = !negativeWeatherText && (precip > 0.2 || /regen|starkregen|schauer|niederschlag|überflutung|ueberflutung|hochwasser|rain|shower|flood/.test(text) || (hasWeatherCode && [51, 53, 55, 61, 63, 65, 80, 81, 82].includes(code)));
    const isWind = !negativeWeatherText && /sturm|orkan|wind|böe|boe|boeen|böen|storm|gale|gust/.test(text);
    const primaryHeat = !negativePrimaryText && /hitze|hitzewarnung|heiß|heiss|heat/.test(primaryText);
    const primaryWinter = !negativePrimaryText && /schnee|glätte|glaette|frost|eisregen|glatteis|snow|ice/.test(primaryText);
    const primaryRain = !negativePrimaryText && /regen|starkregen|schauer|niederschlag|überflutung|ueberflutung|hochwasser|rain|shower|flood/.test(primaryText);
    const primaryWind = !negativePrimaryText && /sturm|orkan|wind|böe|boe|boeen|böen|storm|gale|gust/.test(primaryText);
    // Die erste Warnung steht auch im Titel; meldet sie Gewitter, zeigt das Abzeichen Gewitter,
    // auch wenn ihr Text Sturmböen oder Starkregen nennt.
    const firstEntry = _weatherAlertEntries(alert)[0];
    const primaryThunder = !!(firstEntry && firstEntry.thunderstorm);
    const hour = new Date().getHours();
    const isNight = hour < 6 || hour >= 21;
    const isWarning = (alert && (alert.active || risk.active) && level > 0) || isThunder;

    if (isWarning) {
        let cls = 'bg-body-tertiary text-info border border-info-subtle';
        if (level >= 3) cls = 'bg-body-tertiary text-danger border border-danger-subtle';
        else if (level === 2) cls = 'bg-body-tertiary text-warning border border-warning-subtle';
        let icon = 'fa-exclamation-triangle';
        let label = 'Wetterwarnung';
        let textLabel = '';
        if (primaryThunder) {
            icon = 'fa-cloud-bolt';
            label = 'Gewitterwarnung';
        } else if (primaryHeat || isHeat) {
            icon = 'fa-temperature-high';
            label = 'Hitzewarnung';
            textLabel = 'Hitze';
        } else if (primaryWind || isWind) {
            icon = 'fa-wind';
            label = /orkan/.test(text) ? 'Orkanwarnung' : 'Sturmwarnung';
            textLabel = /orkan/.test(text) ? 'Orkan' : 'Sturm';
        } else if (primaryWinter || isWinter) {
            icon = 'fa-snowflake';
            label = 'Winterwarnung';
            textLabel = 'Winter';
        } else if (primaryRain || isRain) {
            // Hochwasser nur, wenn die Warnung selbst so heißt. Der Gefahrenhinweis einer Dauerregenwarnung
            // („Überflutungen von Straßen/Unterführungen“) macht daraus keine Hochwasserwarnung.
            const first = firstEntry || {};
            const warnName = [alert && alert.title, alert && alert.summary, alert && alert.event, alert && alert.headline,
                first.event, first.headline].filter(Boolean).join(' ').toLowerCase();
            const isFlood = /hochwasser|überflutung|ueberflutung|flood/.test(warnName);
            icon = 'fa-cloud-showers-heavy';
            label = isFlood ? 'Hochwasserwarnung' : 'Regenwarnung';
            textLabel = isFlood ? 'Flut' : 'Regen';
        } else if (isThunder) {
            icon = 'fa-cloud-bolt';
            label = 'Gewitterwarnung';
        }
        return {
            icon,
            text: textLabel,
            cls,
            label
        };
    }
    if (alert && alert.stale) {
        return {
            icon: 'fa-clock',
            text: 'Wetter',
            cls: 'bg-body-tertiary text-secondary border border-secondary-subtle',
            label: 'Wetterdaten veraltet'
        };
    }
    if (isWinter) {
        return {
            icon: 'fa-snowflake',
            text: 'Schnee',
            cls: 'bg-body-tertiary text-info border border-info-subtle',
            label: 'Schnee'
        };
    }
    if (isRain) {
        return {
            icon: 'fa-cloud-showers-heavy',
            text: 'Regen',
            cls: 'bg-body-tertiary text-primary border border-primary-subtle',
            label: 'Regen'
        };
    }
    if ((!negativeWeatherText && /wolke|bewölkt|bewoelkt|bedeckt|cloud|overcast/.test(text)) || (hasWeatherCode && [2, 3, 45, 48].includes(code))) {
        const partly = code === 2 || /leicht|teils|partly|wechselnd/.test(text);
        return {
            icon: partly ? (isNight ? 'fa-cloud-moon' : 'fa-cloud-sun') : 'fa-cloud',
            text: partly ? 'Wolkig' : 'Wolken',
            cls: 'bg-body-tertiary text-secondary border border-secondary-subtle',
            label: partly ? 'Wolkig' : 'Bewölkt'
        };
    }
    if (hasWeatherCode && (code === 0 || code === 1)) {
        return {
            icon: isNight ? 'fa-moon' : 'fa-sun',
            text: 'Klar',
            cls: 'bg-body-tertiary text-warning border border-warning-subtle',
            label: 'Klarer Himmel'
        };
    }
    return {
        icon: isNight ? 'fa-moon' : 'fa-sun',
        text: isNight ? 'Nacht' : 'Tag',
        cls: 'bg-body-tertiary text-secondary border border-secondary-subtle',
        label: isNight ? 'Nacht' : 'Tag'
    };
}

function updateWeatherAlert(data) {
    const alert = data && data.weather_alert ? data.weather_alert : null;
    const badge = $('#weather-alert-badge, #m-weather-alert-badge');
    const hasSignal = _weatherAlertHasSignal(alert);
    const isStale = !!(alert && alert.stale);
    if (!hasSignal && !isStale && !_weatherAlertHasWeatherData(alert)) {
        badge.hide();
        return;
    }

    const visual = _weatherAlertVisual(alert);
    const neutralWeather = !hasSignal && !isStale;
    const title = isStale && !hasSignal
        ? 'Wetterdaten veraltet'
        : (neutralWeather && visual.label ? visual.label : (alert.title || visual.label || 'Wetterhinweis'));
    const summary = neutralWeather
        ? ((alert.risk && alert.risk.reason) || 'Wetterdaten am Anlagenstandort.')
        : (alert.summary || (alert.risk && alert.risk.reason) || 'Wetterdaten am Anlagenstandort.');
    const startText = _formatWeatherAlertTime(alert.start || (alert.risk && alert.risk.time));
    const endText = _formatWeatherAlertTime(alert.end);
    let meta = startText ? ' | ' + startText : '';
    if (endText) meta += ' bis ' + endText;
    if (isStale) meta += ' | Daten alt';
    weatherAlertDetailTitle = title;
    weatherAlertDetailText = _weatherAlertDetailText(alert);
    const detailLabel = (title + '. ' + weatherAlertDetailText.replace(/\s+/g, ' ')).slice(0, 260);

    badge
        .removeClass('bg-info bg-warning bg-danger bg-secondary bg-body-tertiary text-dark text-white text-light text-info text-primary text-secondary text-warning text-danger border border-info-subtle border-primary-subtle border-secondary-subtle border-warning-subtle border-danger-subtle')
        .addClass(visual.cls)
        .attr('title', title + ': ' + summary + meta)
        .attr('aria-label', detailLabel)
        .show();
    bindWeatherAlertBadgeDetails(badge);
    badge.find('i').attr('class', 'fas ' + visual.icon + (visual.text ? ' me-1' : ''));
    $('#weather-alert-badge-text, #m-weather-alert-badge-text').text(visual.text).toggle(!!visual.text);
}

function getShadowBadgeVisual(data) {
    if (!data) return null;
    const isShadow = data.shadow_mode === true
        || data.shadow_only === true
        || String(data.ha_mode || '').toLowerCase() === 'shadow';
    if (!isShadow) return null;

    const status = String(data.shadow_sync_status || '').toUpperCase();
    const reason = String(data.shadow_sync_reason || '');
    const source = String(data.shadow_live_source || data.live_source || '');
    const master = String(data.shadow_master_url || '');
    const age = data.shadow_snapshot_age_s != null ? Number(data.shadow_snapshot_age_s) : null;
    const ageText = Number.isFinite(age) ? (age.toFixed(age >= 10 ? 0 : 1) + ' s') : '--';
    const lines = [
        'Shadow-System: read-only Testinstanz, keine lokale Hardwaresteuerung.',
        status ? ('Sync: ' + status + (reason ? ' / ' + reason : '')) : 'Sync: --',
        source ? ('Livequelle: ' + source) : null,
        'Snapshot-Alter: ' + ageText,
        master ? ('Master: ' + master) : null
    ].filter(Boolean);

    let classes = ['badge', 'rounded-pill', 'me-1', 'bg-info', 'text-dark'];
    if (status === 'OK') {
        classes = ['badge', 'rounded-pill', 'me-1', 'bg-info', 'text-dark'];
    } else if (status === 'WARN') {
        classes = ['badge', 'rounded-pill', 'me-1', 'bg-warning', 'text-dark'];
    } else if (status === 'PAUSED' || status === 'ERROR' || status === 'DISABLED') {
        classes = ['badge', 'rounded-pill', 'me-1', 'bg-danger', 'text-white'];
    } else {
        classes = ['badge', 'rounded-pill', 'me-1', 'bg-secondary', 'text-light'];
    }

    return {
        className: classes.join(' '),
        html: '<i class="fas fa-layer-group me-1"></i>SHADOW',
        title: lines.join('\n')
    };
}

function getHaStandbyBadgeVisual(ha) {
    let color = 'bg-warning text-dark';
    let icon = 'exclamation-triangle';
    let text = 'Status unbestätigt';
    let title = 'Status des Ersatzrechners';

    switch (ha.state) {
        case 'offline':
            text = 'Status veraltet';
            break;
        case 'blocked':
        case 'role_anchor_blocked':
        case 'owner_context_lost':
            color = 'bg-danger text-white';
            text = 'Blockiert';
            break;
        case 'failover':
            text = 'Failover (Altstatus)';
            break;
        case 'standby':
            color = ha.peer_online ? 'bg-secondary text-white' : 'bg-warning text-dark';
            icon = 'server';
            text = ha.peer_online ? 'Standby' : 'Standby · Kein Kontakt';
            if (!ha.peer_online) title = 'Hauptrechner nicht erreichbar';
            break;
    }
    return {
        className: 'badge rounded-pill me-1 ' + color,
        html: '<i class="fas fa-' + icon + ' me-1"></i>' + text,
        title
    };
}

function publishE3dcLiveData(data) {
    if (!data || typeof data !== 'object') return;
    for (const prefix of ['wb', 'wb2']) {
        const hint = document.getElementById(prefix + '-measure-only-hint');
        const measured = data[prefix + '_measure_only'] === true;
        if (hint) hint.hidden = !measured;
        const node = document.getElementById('f-node-' + prefix);
        if (node && measured) node.title = 'Messung per MQTT, keine Steuerung';
    }
    window.E3DC_LAST_LIVE_DATA = data;
    // Empfangszeit für Anzeigen, die Live-Hinweise nur frisch übernehmen (Zielladen der openWB).
    window.E3DC_LAST_LIVE_DATA_RECEIVED_MS = Date.now();
    if (typeof window.dispatchEvent === 'function' && typeof CustomEvent === 'function') {
        window.dispatchEvent(new CustomEvent('e3dc:live-data', { detail: data }));
    }
}

function wallboxEmergencyHint() {
    return document.querySelector('[data-wallbox-emergency-notice]')?.textContent.trim() || '';
}

function updateWallboxControlStatus(data) {
    const active = data?.emergency_stop_active === true;
    window.E3DC_WALLBOX_EMERGENCY_STOP = active;
    document.querySelectorAll('[data-dashboard-wb-force-start], [data-dashboard-wb-pause], [data-wallbox-pause-button], [data-wallbox-lock-simple]').forEach(button => {
        if (active && button.dataset.wallboxEmergency !== '1') button.dataset.wallboxNormalTitle = button.title;
        const slot = button.dataset.dashboardWbForceStart || button.dataset.dashboardWbPause || button.dataset.wallboxPauseButton || button.dataset.wbId || '1';
        const prefix = Number(slot) === 2 ? 'wb2' : 'wb';
        const measureOnly = !button.hasAttribute?.('data-wallbox-lock-simple') && data?.[prefix + '_measure_only'] === true;
        if (button.style) {
            if (measureOnly) button.style.setProperty('display', 'none', 'important');
            else button.style.removeProperty('display');
        }
        button.disabled = measureOnly || active || button.dataset.wallboxPending === '1';
        if (active) button.title = wallboxEmergencyHint();
        else if (button.dataset.wallboxEmergency === '1') button.title = button.dataset.wallboxNormalTitle || '';
        button.dataset.wallboxEmergency = active ? '1' : '0';
    });
    document.querySelectorAll('[data-wallbox-lock-notice]').forEach(el => {
        el.hidden = active || el.dataset.wallboxLocked !== '1';
    });
    document.querySelectorAll('[data-wallbox-emergency-notice]').forEach(el => {
        el.hidden = !active;
    });
}

function updateWallboxCoreStatus(data) {
    const details = Array.isArray(data?.wb_details) ? data.wb_details : [];
    const errors = new Map([
        ['electrical_limit', 'Grenze am Hausanschluss oder Ladepunkt erreicht.'],
        ['device_limit', 'Höchststrom der Ladestation erreicht.'],
        ['data_timeout', 'Messdaten oder Ladebudget fehlen.'],
        ['budget_timeout', 'Gültiges Ladebudget fehlt.'],
        ['soc_unknown', 'Ladestand des Hausspeichers nicht verfügbar.'],
        ['limits_unknown', 'Gerätegrenzen oder Phasen nicht verfügbar.'],
        ['native_disabled_charging', 'Ladepunkt lädt trotz Sperre.'],
        ['native_start_ineffective', 'Ladepunkt reagiert nicht auf die Freigabe.'],
        ['native_stop_ineffective', 'Stoppwirkung am Ladepunkt prüfen.']
    ]);
    document.querySelectorAll('[data-wallbox-core-status]').forEach(el => {
        const detail = details.find(row => Number(row?.id) === Number(el.dataset.wallboxCoreStatus));
        const reason = detail?.simple_core_active === true ? detail.simple_core_reason : null;
        const diagnosis = detail?.simple_core_data_diagnostics;
        const pvPartsUnknown = reason === 'data_timeout' && detail.simple_core_state === 'protection'
            && diagnosis?.budget_pv_source === 'source_parts_unknown'
            && diagnosis.source === 'pv' && diagnosis.share_w === null
            && diagnosis.live_valid === true && diagnosis.status_valid === true
            && diagnosis.budget_valid === true && diagnosis.budget_stale === false
            && diagnosis.budget_timeout === false
            && (diagnosis.mode !== 4 || diagnosis.soc_valid === true);
        const vehicleWaiting = reason === 'vehicle_wait';
        const houseLimit = reason === 'electrical_limit' && detail.simple_core_limit_cause === 'house_connection';
        const unknownLimit = reason === 'electrical_limit' && detail.simple_core_limit_cause === 'unknown';
        const sentence = pvPartsUnknown ? ''
            : vehicleWaiting ? 'Fahrzeug lädt nicht. Das Ladeangebot bleibt bestehen.'
            : houseLimit ? (detail.simple_core_action === 'set_current'
                ? (detail.simple_core_battery_note === true
                    ? 'Grenze am Hausanschluss erreicht – der Akku lädt mit Vorrang aus dem Netz. Ladestrom absenken.'
                    : 'Grenze am Hausanschluss erreicht. Ladestrom absenken.')
                : 'Grenze am Hausanschluss erreicht. Ladung beenden.')
            : unknownLimit ? 'Elektrischer Rahmen begrenzt den Ladestrom.'
            : (errors.get(reason) || '');
        const label = pvPartsUnknown ? 'Wartet auf PV-Aufteilung'
            : vehicleWaiting ? 'Wartet'
            : houseLimit ? 'Hausanschluss'
            : reason === 'electrical_limit' || reason === 'device_limit' ? 'Begrenzung' : sentence ? 'Störung' : '';
        const sentenceNode = el.querySelector('[data-wallbox-core-sentence]');
        const stateNode = el.querySelector('[data-wallbox-core-state]');
        // Gleiche Meldungen lösen bei weiteren Live-Abrufen keine neue Ansage aus.
        if (sentenceNode.textContent !== sentence) sentenceNode.textContent = sentence;
        if (stateNode.textContent !== label) stateNode.textContent = label;
        el.title = pvPartsUnknown ? 'Nachts oder in der Dämmerung fehlt die Aufteilung der PV-Leistung; es wird nicht geladen.' : '';
        el.hidden = !label;
        const mapping = el.parentElement.querySelector('[data-wallbox-phase-mapping="' + el.dataset.wallboxCoreStatus + '"]');
        if (mapping) {
            mapping.textContent = detail?.phase_mapping_hint || '';
            mapping.hidden = !mapping.textContent;
        }
    });
}

function setDashboardWallboxPauseButton(wbIdx, paused, pending = false) {
    const btn = $(`[data-dashboard-wb-pause="${wbIdx}"]`);
    if (!btn.length) return;
    btn.attr('data-paused', paused ? '1' : '0')
        .toggleClass('btn-warning', paused)
        .toggleClass('btn-outline-secondary', !paused)
        .prop('disabled', pending || window.E3DC_WALLBOX_EMERGENCY_STOP === true)
        .attr('data-wallbox-pending', pending ? '1' : '0')
        .attr('title', window.E3DC_WALLBOX_EMERGENCY_STOP === true ? wallboxEmergencyHint() : paused ? 'Automatik fortsetzen' : 'Wallbox manuell pausieren')
        .attr('aria-label', `Wallbox ${wbIdx} ${paused ? 'fortsetzen' : 'pausieren'}`);
    const icon = btn.find('i');
    icon.attr('class', `fas ${pending ? 'fa-spinner fa-spin' : (paused ? 'fa-play' : 'fa-pause')}`);
}

function bindDashboardWallboxPauseButtons() {
    $('[data-dashboard-wb-pause]').off('click.wbpause').on('click.wbpause', function(e) {
        e.preventDefault();
        e.stopPropagation();
        const btn = $(this);
        if (btn.prop('disabled') || window.E3DC_WALLBOX_EMERGENCY_STOP === true) return;
        const wbIdx = String(btn.data('dashboard-wb-pause') || '1');
        const paused = btn.attr('data-paused') === '1';
        const nextPaused = !paused;
        const formData = new FormData();
        formData.append('save_wb_manual_pause_ajax', '1');
        formData.append('wb_id', wbIdx);
        formData.append('manual_pause', nextPaused ? '1' : '0');
        formData.append('csrf_token', String(window.E3DC_CSRF_TOKEN || ''));
        setDashboardWallboxPauseButton(wbIdx, nextPaused, true);
        fetch('Wallbox.php', {
            method: 'POST',
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRF-Token': String(window.E3DC_CSRF_TOKEN || '')
            },
            body: formData
        })
            .then(res => {
                return res.json().catch(() => null).then(payload => {
                    if (!res.ok || !payload || payload.ok !== true) {
                        throw new Error(payload && payload.message ? String(payload.message) : ('HTTP ' + res.status));
                    }
                    return payload;
                });
            })
            .then(payload => {
                setDashboardWallboxPauseButton(wbIdx, !!payload.manual_pause, false);
            })
            .catch(() => {
                setDashboardWallboxPauseButton(wbIdx, paused, false);
                alert('Fehler beim Speichern der Wallbox-Pause!');
            });
    });
}

const wallboxForceStartMessages = new Map();

function clearWallboxForceStartMessage(wbIdx) {
    const state = wallboxForceStartMessages.get(String(wbIdx));
    if (!state) return;
    clearTimeout(state.timer);
    $('#' + 'wb-force-start-status-' + wbIdx).text('');
    $(`[data-dashboard-wb-force-start="${wbIdx}"]`).attr('title', state.title);
    state.cleared = true;
}

function triggerWallboxForceStart(wbIdx) {
    wbIdx = String(wbIdx || '1');
    const btn = $(`[data-dashboard-wb-force-start="${wbIdx}"]`);
    if (btn.prop('disabled') || window.E3DC_WALLBOX_EMERGENCY_STOP === true) return;
    const previous = wallboxForceStartMessages.get(wbIdx);
    if (previous) clearTimeout(previous.timer);
    const messageState = {title: previous ? previous.title : btn.attr('title'), timer: null, cleared: false};
    wallboxForceStartMessages.set(wbIdx, messageState);
    const expireMessage = delay => {
        clearTimeout(messageState.timer);
        if (messageState.cleared) return;
        messageState.timer = setTimeout(() => clearWallboxForceStartMessage(wbIdx), delay);
    };
    const icon = btn.find('i');
    const statusId = 'wb-force-start-status-' + wbIdx;
    let status = $('#' + statusId);
    if (!status.length) {
        status = $('<span>').attr('id', statusId).attr('role', 'status')
            .attr('aria-live', 'polite').addClass('small text-muted ms-2');
        btn.after(status);
    }
    const processingMessage = 'Startanforderung wird verarbeitet';
    const timeoutMessage = 'Die Startanforderung wurde innerhalb von 60 Sekunden nicht bestätigt. Sie bleibt höchstens 60 Sekunden erhalten. Bitte erneut starten.';
    const deadline = Date.now() + 60000;
    icon.attr('class', 'fas fa-spinner fa-spin');
    btn.attr('data-wallbox-pending', '1').prop('disabled', true).attr('title', processingMessage);
    status.text(processingMessage);

    const post = (action, requestId) => {
        const remaining = deadline - Date.now();
        if (remaining <= 0) return Promise.resolve(null);
        const formData = new FormData();
        formData.append(action, '1');
        formData.append('wb_id', wbIdx);
        if (requestId) formData.append('request_id', requestId);
        formData.append('csrf_token', String(window.E3DC_CSRF_TOKEN || ''));
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), remaining);
        return fetch('Wallbox.php', {
            method: 'POST',
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRF-Token': String(window.E3DC_CSRF_TOKEN || '')
            },
            body: formData,
            signal: controller.signal
        }).then(res => res.text().then(text => {
            let payload = null;
            try { payload = JSON.parse(text); } catch (_) { /* Ungültige Antwort bleibt ein Fehler. */ }
            if (!res.ok || !payload || (payload.code !== 'force_start_pending' && payload.ok !== true)) {
                const detail = payload && (payload.message || payload.error || payload.code);
                throw new Error(detail ? String(detail) : `Wallbox-Start fehlgeschlagen (HTTP ${res.status}).`);
            }
            return payload;
        })).catch(err => {
            if (controller.signal.aborted) return null;
            throw err;
        }).finally(() => clearTimeout(timer));
    };
    const waitForResult = payload => {
        if (!payload || payload.code !== 'force_start_pending') return payload;
        const remaining = deadline - Date.now();
        if (remaining <= 0) return null;
        return new Promise(resolve => setTimeout(resolve, Math.min(1000, remaining)))
            .then(() => post('get_wb_force_start_status_ajax', payload.request_id))
            .then(waitForResult);
    };
    return post('trigger_wb_force_start_ajax')
        .then(waitForResult)
        .then(payload => {
            const message = payload ? String(payload.message || 'Startanforderung angenommen') : timeoutMessage;
            icon.attr('class', payload ? 'fas fa-check text-success' : 'fas fa-clock text-warning');
            if (!messageState.cleared) {
                btn.attr('title', message);
                status.text(message);
            }
            expireMessage(payload ? 20000 : 60000);
        })
        .catch(err => {
            const message = err && err.message ? err.message : 'Wallbox-Start ist fehlgeschlagen.';
            icon.attr('class', 'fas fa-exclamation-triangle text-danger');
            if (!messageState.cleared) {
                btn.attr('title', message);
                status.text(message);
            }
            expireMessage(60000);
            alert(message);
        })
        .finally(() => {
            setTimeout(() => {
                icon.attr('class', 'fas fa-play');
                btn.attr('data-wallbox-pending', '0').prop('disabled', window.E3DC_WALLBOX_EMERGENCY_STOP === true);
                if (window.E3DC_WALLBOX_EMERGENCY_STOP === true) btn.attr('title', wallboxEmergencyHint());
            }, 3000);
        });
}

window.triggerWallboxForceStart = triggerWallboxForceStart;
if (typeof $ === 'function') bindDashboardWallboxPauseButtons();

function updateWallboxDataOutage(data) {
    let anyOutage = false;
    for (const [slot, prefix] of [[1, 'wb'], [2, 'wb2']]) {
        const observation = data?.[`${prefix}_observation`];
        const storageGap = data?.storage_wallbox_data_outage?.active === true
            && (data.storage_wallbox_data_outage.points || []).some(point => Number(point.id) === slot);
        const kind = String(data?.[`${prefix}_native_type`] || '').trim().toLowerCase().replace(/[- ]/g, '_');
        const external = !['native', 'e3dc', 'e3dc_easy', 'e3dc_easy_connect', 'e3dc_legacy', 'e3dc_efy', 'e3dc_auto', 'e3dc_multi', 'e3dc_multi_connect', 'e3dc_multi_connect_ii'].includes(kind);
        const failed = wallboxConfiguredFlag(data, slot) && (storageGap || wallboxObservationUnknown(data, prefix));
        anyOutage = anyOutage || failed;
        const message = (observation?.hint || 'Wallboxmessung unbekannt') + (storageGap && external ? ' – Ohne Messwert regelt der Hausakku wie ohne diese Wallbox; die Notstromreserve bleibt geschützt.' : '');
        for (const id of [`card-${prefix}-wrapper`, `m-wallbox-outage-${slot}`]) {
            const card = document.getElementById(id);
            if (!card) continue;
            card.classList.toggle('wallbox-data-outage', failed);
            if (id.startsWith('m-wallbox-outage-')) card.hidden = !failed;
            let notice = document.getElementById(`${id}-data-outage`);
            if (failed && !notice) {
                notice = document.createElement('span');
                notice.id = `${id}-data-outage`;
                notice.className = 'wallbox-data-outage-message wallbox-data-outage';
                notice.setAttribute('role', 'status');
                card.appendChild(notice);
            }
            if (notice) { notice.hidden = !failed; const nextText = failed ? message : ''; if (notice.textContent !== nextText) notice.textContent = nextText; }
        }
        const mobileBadge = document.getElementById(`m-wallbox-outage-badge-${slot}`);
        if (mobileBadge) mobileBadge.classList.toggle('wallbox-data-outage', failed);
    }
    const badge = document.getElementById('head-icon-wb');
    if (badge) {
        badge.classList.toggle('wallbox-data-outage', anyOutage);
        if (anyOutage) badge.setAttribute('title', 'Wallboxmessung unbekannt');
        else badge.removeAttribute('title');
    }
}

function processLiveData(data) {
    if (!data) return;
    data = expireLiveWallboxMeasurements(data);
    if (data.wb_charging === true || (Number(data.wb) || 0) > 50) clearWallboxForceStartMessage('1');
    if (data.wb2_charging === true || (Number(data.wb2) || 0) > 50) clearWallboxForceStartMessage('2');
    const wb1Configured = wallboxConfiguredFlag(data, 1);
    const wb2Configured = wallboxConfiguredFlag(data, 2);
    const consumptionValidity = energyFlowConsumptionValidity(data);
    updateWallboxControlStatus(data);
    updateWallboxCoreStatus(data);
    updateWallboxDataOutage(data);
    updateClimateMeterDisplay(data);
    cacheStorageCurveData(data);
    renderDirectMarketingDashboardStatus(data);
    publishE3dcLiveData(data);
    scheduleDashboardWallboxExpiry(data, processLiveData, typeof fetchData === 'function' ? fetchData : null);
    updateMqttHeatpumpDisplay(data);
    updateExtInverterCards(data);

    if (data.forecast && data.forecast.length > 0) {
        FORECAST_DATA = data.forecast;
    }

    const now = Math.floor(Date.now() / 1000);
    const age = now - (data.ts || 0);
    const statusBadge = $('#connection-status');

    statusBadge.removeClass('bg-secondary bg-success bg-danger bg-warning text-dark text-white text-light');
    if (!data.ts || data.ts === 0) {
        statusBadge.addClass('bg-secondary text-light').text('Warte auf E3DC...');
    } else if (age > 300) {
        statusBadge.addClass('bg-warning text-dark').text('Veraltet (' + Math.floor(age/60) + 'm)');
    } else {
        statusBadge.addClass('bg-success text-white').text('Online');
    }

    // CPU Load & Temp
    if (data.cpu_load !== undefined) {
        const cpuVal = parseFloat(data.cpu_load);
        let tempText = '--°C';
        let tempVal = null;
        if (data.cpu_temp !== undefined && data.cpu_temp !== null) {
            tempVal = parseFloat(data.cpu_temp);
            tempText = tempVal.toFixed(1) + '°C';
        }
        $('#cpu-badge').html('CPU: ' + cpuVal.toFixed(2) + ' | ' + tempText).show();
        $('#cpu-badge').attr('title', 'CPU Load (1min) / Temperatur');
        $('#cpu-badge').removeClass('text-secondary text-warning text-danger');
        if (cpuVal > 2.0 || (tempVal && tempVal > 70)) $('#cpu-badge').addClass('text-danger');
        else if (cpuVal > 1.0 || (tempVal && tempVal > 60)) $('#cpu-badge').addClass('text-warning');
        else $('#cpu-badge').addClass('text-secondary');
    }

    // HA Badge Logik
    const haBadge = $('#ha-badge');
    const shadowBadge = getShadowBadgeVisual(data);
    if (shadowBadge) {
        haBadge.show();
        haBadge.attr('class', shadowBadge.className);
        haBadge.attr('title', shadowBadge.title);
        haBadge.html(shadowBadge.html);
    } else if (data.ha && data.ha.mode && data.ha.mode !== 'off') {
        haBadge.show();
        haBadge.removeClass('bg-success bg-danger bg-warning bg-secondary text-white text-dark text-light pulsating');
        haBadge.attr('title', 'HA Status');
        if (data.ha.mode === 'master') {
            if (data.ha.peer_online) haBadge.addClass('bg-success text-white').attr('title', 'HA Master: Sync OK').html('<i class="fas fa-server me-1"></i>Master');
            else haBadge.addClass('bg-danger text-white').html('<i class="fas fa-server me-1"></i>Slave offline!');
        } else if (data.ha.mode === 'slave') {
            const standbyBadge = getHaStandbyBadgeVisual(data.ha);
            haBadge.attr('class', standbyBadge.className).attr('title', standbyBadge.title).html(standbyBadge.html);
        }
    } else { haBadge.hide(); }

    // Berechnungen
    let homeVal = parseFloat(data.home);
    let heatRodVal = data.hs_power || 0;
    if (heatRodVal < 0) heatRodVal = 0;


    const wb1Power = wb1Configured ? parseFloat(data.wb) : 0;
    const wb2Power = wb2Configured ? parseFloat(data.wb2) : 0;
    const wbVal = wallboxDisplayTotal(data);
    const batVal = Math.round(parseFloat(data.bat));
    const batAbs = Math.abs(batVal);
    const houseSocValue = data.house_battery_soc && Number.isFinite(parseFloat(data.house_battery_soc.value))
        ? parseFloat(data.house_battery_soc.value)
        : parseFloat(data.soc);
    const batStat = getBatStatus(batVal, houseSocValue, data.notstrom_reserve);
    const gridVal = Math.round(parseFloat(data.grid));
    const gridAbs = Math.abs(gridVal);
    const wpVal = parseFloat(data.wp) || 0;
    const climateVal = climateLivePower(data);

    // Live Autarkie
    let autarkieLive = calculateLiveAutarky(homeVal, wbVal, wpVal, gridVal, climateVal);
    if (document.getElementById('val-autarky-live')) $('#val-autarky-live').text((Number.isFinite(autarkieLive) ? autarkieLive.toFixed(0) + '%' : 'unbekannt'));

    // Header Values Update (Nur auf Unterseiten vorhanden)
        if (document.getElementById('head-pv')) {
        const fmtHead = (v) => formatWatts(v).replace(/<[^>]*>?/gm, '');
        $('#head-pv').text(fmtHead(data.pv)); $('#head-bat').text(fmtHead(batAbs));
        $('#head-soc').text((Number.isFinite(houseSocValue) ? Math.round(houseSocValue) + '%' : 'unbekannt')).attr('title', 'Hausakku-SoC');
        $('#head-home').text(fmtHead(homeVal)); $('#head-grid').text(fmtHead(gridAbs)); $('#head-wb').text((wb1Configured && wallboxObservationUnknown(data, 'wb')) || (wb2Configured && wallboxObservationUnknown(data, 'wb2')) ? '--' : fmtHead(wbVal));
        if(document.getElementById('head-wp')) $('#head-wp').text(data.wp_power_valid === false || data.wp === null ? '--' : fmtHead(wpVal));
        if(document.getElementById('head-climate')) $('#head-climate').text(fmtHead(climateVal));
    }

    // Außentemperatur-Badge (Auf JEDER Seite vorhanden!)
    if(document.getElementById('head-out-temp')) {
        let outTempStr = '';
        if (data.wp_zuluft_temp !== undefined && data.wp_zuluft_temp !== null && data.wp_zuluft_temp !== '') {
            outTempStr = parseFloat(data.wp_zuluft_temp).toFixed(1) + ' °C';
        } else if (data['Außentemperatur'] !== undefined && data['Außentemperatur'] !== null && data['Außentemperatur'] !== '') {
            outTempStr = parseFloat(data['Außentemperatur']).toFixed(1) + ' °C';
        }

        if (outTempStr !== '') {
            $('#head-out-temp').text(outTempStr).show();
        } else {
            // Wenn wir gar keine WP-Sensordaten haben
            $('#head-out-temp').hide();
        }
    }

    // Icon-Updates für Mini-Header (nur auf Unterseiten)
    if (document.getElementById('head-pv')) {
        const hGridIcon = $('#head-icon-grid');
        hGridIcon.removeClass('text-secondary text-success text-danger');
        if (gridVal > 0) hGridIcon.addClass('text-danger'); else if (gridVal < 0) hGridIcon.addClass('text-success'); else hGridIcon.addClass('text-secondary');

        const hBatIcon = $('#head-icon-bat');
        hBatIcon.removeClass('text-success text-warning text-danger text-muted').addClass(batStat.txt);

        const hWbIcon = $('#head-icon-wb');
        if (wbVal > 0) hWbIcon.removeClass('text-secondary text-success').addClass('text-info pulsating'); else if (wbVal < 0) hWbIcon.removeClass('text-secondary text-info').addClass('text-success pulsating'); else hWbIcon.removeClass('text-info text-success pulsating').addClass('text-secondary');
    }

    // Preis und Börsenpreis-Index (Dashboard und Unterseiten)
    const modernFrontendActive = !!(document.body && document.body.classList.contains('frontend-modern'));
    const compactDetailActive = !!(document.body && document.body.classList.contains('detail-compact'));
    const normalDetailActive = !!(modernFrontendActive && document.body.classList.contains('detail-normal'));
    const verboseModernDetailActive = !!(modernFrontendActive && document.body.classList.contains('detail-detail'));
    const showDashboardGridPrice = !(compactDetailActive || normalDetailActive);
    const showDashboardEcoScore = !(compactDetailActive || normalDetailActive || verboseModernDetailActive);
    if (data.price_ct !== undefined && data.price_ct !== null) {
        $('#head-price').text(data.price_ct.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' ct');
        $('#val-price').text(data.price_ct.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' ct');
        $('#card-price-container').attr('style', showDashboardGridPrice ? 'display: flex !important;' : 'display: none !important;');

        const hPriceIcon = $('#head-icon-price');
        hPriceIcon.removeClass('text-secondary text-success text-danger text-warning');
        if (data.price_level === 'cheap') hPriceIcon.addClass('text-success');
        else if (data.price_level === 'expensive') hPriceIcon.addClass('text-danger');
        else hPriceIcon.addClass('text-warning');
    }

    // Den Börsenpreis-Index liefert der Server nur bei Festpreis und Zeittarif.
    if (data.boersenpreis_index !== undefined && data.boersenpreis_index !== null) {
        $('#head-eco-score').text(Math.round(data.boersenpreis_index));
        $('#val-eco-score').text(Math.round(data.boersenpreis_index));
        $('#head-eco-container').attr('style', 'display: inline-block;');
        $('#val-eco-container').attr('style', showDashboardEcoScore ? 'display: inline-flex !important; cursor: pointer;' : 'display: none !important;');
    } else {
        $('#head-eco-container').hide();
        $('#val-eco-container').hide();
    }

    if (data.notstrom_status === 1 || data.notstrom_status === 4) $('#notstrom-alert, #m-notstrom-alert').attr('style', 'display: flex !important;');
    else $('#notstrom-alert, #m-notstrom-alert').attr('style', 'display: none !important;');

    if (data.system_warning) {
        $('#watchdog-alert, #m-watchdog-alert').attr('style', 'display: flex !important;');
        $('#watchdog-alert-text, #m-watchdog-alert-text').html(data.system_warning);
    } else {
        $('#watchdog-alert, #m-watchdog-alert').attr('style', 'display: none !important;');
    }

    updateWeatherAlert(data);

    updateVehicleWidgets(data);

    if (document.getElementById('val-pv')) {
        $('#val-pv').html(formatWatts(data.pv));
        const socText = Number.isFinite(houseSocValue) ? `${Math.round(houseSocValue)}%` : 'unbekannt';
        const socTitle = (data.notstrom_reserve && data.notstrom_reserve > 0)
            ? `Hausakku-SoC ${socText}, Notstromreserve ${data.notstrom_reserve.toFixed(1)}%`
            : `Hausakku-SoC ${socText}`;
        $('#val-soc')
            .removeClass('text-success text-warning text-danger text-muted')
            .addClass(batStat.txt)
            .text(socText)
            .attr('title', socTitle)
            .attr('aria-label', socTitle);

        updateDashboardDailyTiles(data);

        const isDay = (typeof isDaytime === 'function') ? isDaytime() : true;
        const iconPvBox = $('#icon-pv-box'); const iconPv = $('#icon-pv');
        if (isDay) {
            if (iconPv.hasClass('fa-moon')) { iconPv.removeClass('fa-moon').addClass('fa-sun'); iconPvBox.removeClass('bg-secondary text-secondary').addClass('bg-warning text-warning'); }
        } else {
            if (iconPv.hasClass('fa-sun')) { iconPv.removeClass('fa-sun').addClass('fa-moon'); iconPvBox.removeClass('bg-warning text-warning').addClass('bg-secondary text-secondary'); }
        }

        const sollVal = (typeof getTheoreticalPower === 'function') ? getTheoreticalPower() : 0;

        let totalForecastKwh = 0;
        let remainingForecastKwh = 0;
        if (typeof FORECAST_DATA !== 'undefined' && Array.isArray(FORECAST_DATA)) {
            const intervalHours = 0.25;
            let currentHour = new Date().getHours() + (new Date().getMinutes() / 60);

            FORECAST_DATA.forEach(entry => {
                const h = parseFloat(entry.h);
                const watts = parseFloat(entry.w);
                if (Number.isFinite(h) && h >= 0 && h < 24 && Number.isFinite(watts) && watts >= 0 && watts < 100000) {
                    let energy = (watts * intervalHours) / 1000;
                    totalForecastKwh += energy;
                    if (h >= currentHour) {
                        remainingForecastKwh += energy;
                    }
                }
            });

            // Wenn awattardebug.23.txt verfügbar: stabilen Gesamtertrag verwenden
            const stablePvToday = normalizeKwh(typeof STABLE_PV_TODAY_KWH !== 'undefined' ? STABLE_PV_TODAY_KWH : null, null);
            if (stablePvToday !== null && stablePvToday > 0) {
                totalForecastKwh = stablePvToday;
            }
        }


        const pvDetails = $('#val-pv-details');
        if (typeof SHOW_FORECAST !== 'undefined' && SHOW_FORECAST && (sollVal > 10 || totalForecastKwh > 0)) {
            $('#val-pv-soll').text(sollVal >= 1000 ? (sollVal/1000).toFixed(2) + 'kW' : Math.round(sollVal) + 'W');
            pvDetails.show();
        } else {
            pvDetails.hide();
        }

        totalForecastKwh = normalizeKwh(totalForecastKwh, 0);
        remainingForecastKwh = Math.min(normalizeKwh(remainingForecastKwh, 0), totalForecastKwh);
        const measuredPvToday = normalizeKwh(data && data.pv_today_kwh, null);
        if (measuredPvToday !== null && totalForecastKwh > 0) {
            remainingForecastKwh = Math.min(remainingForecastKwh, Math.max(0, totalForecastKwh - measuredPvToday));
        }
        if (typeof SHOW_FORECAST !== 'undefined' && SHOW_FORECAST && totalForecastKwh > 0) {
            $('#val-pv-forecast').text(formatKwh(totalForecastKwh, 1)).parent().show();
            $('#val-pv-forecast-remain').text(formatKwh(remainingForecastKwh, 1)).parent().show();
        } else {
            $('#val-pv-forecast').parent().hide();
            $('#val-pv-forecast-remain').parent().hide();
        }

        $('#val-home').html(formatWatts(homeVal));
        const homeForecastDetails = $('#home-forecast-details');
        if (data.ml_home_kwh !== undefined && data.ml_home_kwh !== null) {
            $('#val-home-forecast').text(data.ml_home_kwh.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' kWh');
            homeForecastDetails.show();
        } else {
            homeForecastDetails.hide();
        }
        const wpForecastDetails = $('#wp-forecast-details');
        if (data.ml_wp_kwh !== undefined && data.ml_wp_kwh !== null) {
            $('#val-wp-forecast').text(data.ml_wp_kwh.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' kWh');
            wpForecastDetails.show();
        } else {
            wpForecastDetails.hide();
        }

        if (data.autarky_day !== undefined) $('#val-autarky-day').text(Math.round(data.autarky_day) + '%');
        if (data.selfcon_day !== undefined) $('#val-selfcon-day').text(Math.round(data.selfcon_day) + '%');
        if (document.getElementById('climate-card-today-value') || document.getElementById('climate-today')) {
            const climateToday = normalizeKwh(data.climate_daily_kwh, null);
            const climateStatsToday = data.stats ? normalizeKwh(data.stats.total_climate_kwh, null) : null;
            const climateTodayValue = data.climate_energy_valid === false ? null : (climateToday !== null ? climateToday : climateStatsToday);
            if (document.getElementById('climate-today')) {
                $('#climate-today').text(formatKwh(climateTodayValue, 2));
            }
            if (document.getElementById('climate-card-today-value')) {
                $('#climate-card-today-value').text(formatKwh(climateTodayValue, 2));
            }
        }
        if (document.getElementById('val-climate-card')) {
            $('#val-climate-card').html(formatWatts(climateVal));
            const climateIcon = $('#icon-climate-card');
            climateIcon.removeClass('bg-info text-info bg-secondary text-secondary pulsating');
            if (data.climate_online === false) {
                climateIcon.addClass('bg-secondary text-secondary');
            } else if (climateVal > 50) {
                climateIcon.addClass('bg-info text-info pulsating');
            } else {
                climateIcon.addClass('bg-info text-info');
            }
            const climateStatus = $('#climate-card-status');
            if (climateStatus.length) {
                const statusParts = [];
                if (data.climate_power_valid === false) statusParts.push('unbekannt · Haus inkl. Klima');
                else if (data.climate_online === false) statusParts.push('Zähler offline');
                else if (climateVal > 50) statusParts.push('aktiv');
                else statusParts.push('bereit');
                const climateForecastKwh = normalizeKwh(data.ml_climate_kwh, null);
                if (climateForecastKwh !== null && climateForecastKwh > 0) {
                    statusParts.push('Prognose ' + climateForecastKwh.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + ' kWh');
                }
                if (data.climate_source) statusParts.push(String(data.climate_source));
                if (data.climate_phase) statusParts.push('Phase ' + String(data.climate_phase).toUpperCase());
                climateStatus.text(statusParts.join(' · ')).show();
            }
        }

        if (currentStatsDate === 'today' && data.stats) updateStatsUI(data, 'desktop');

        const pvBreakdown = livePvBreakdownHtml(data);
        if (pvBreakdown) $('#pv-strings-detail').html(pvBreakdown).show(); else $('#pv-strings-detail').hide();
        const gridPhaseSummary = liveGridPhaseCompactText(data);
        if (data.ac0_w !== undefined || gridPhaseSummary || data.grid_pm_available === false) {
            let details = '';
            if (gridPhaseSummary) {
                details += `<div style="white-space:nowrap; font-size:0.9rem; font-weight:bold; margin-bottom:3px;">${gridPhaseSummary}</div>`;
            } else if (data.grid_pm_available === false) {
                details += `<div style="white-space:nowrap; font-size:0.8rem; opacity:0.8; margin-bottom:3px;">Netzphasen nicht verfügbar</div>`;
            }
            if (data.ac0_w !== undefined) details += `<div style="white-space:nowrap; font-size:0.8rem; opacity:0.8;">WR: ${livePhaseWattText(data.ac0_w)} | ${livePhaseWattText(data.ac1_w)} | ${livePhaseWattText(data.ac2_w)} W</div>`;
            $('#grid-details').html(details).show();
        } else { $('#grid-details').hide(); }
        if (data.wb_p1 !== undefined && (data.wb_p1 > 0 || data.wb_p2 > 0 || data.wb_p3 > 0) && data.wb > 0) $('#wb-details').html(`L1: ${livePhaseWattText(data.wb_p1)}W | L2: ${livePhaseWattText(data.wb_p2)}W | L3: ${livePhaseWattText(data.wb_p3)}W`).show(); else $('#wb-details').hide();

        if (data.bat_v !== undefined) {
            let batDet = `K1: ${data.bat_v}V | ${data.bat_a}A`;
            if (data.bat1_v && data.bat1_v > 0) batDet += ` | K2: ${data.bat1_v}V | ${data.bat1_a}A`;
            $('#bat-details').html(batDet).show();
        } else { $('#bat-details').hide(); }

        const updateSingleWallboxUI = (id, power, locked, mode, p1, p2, p3, session, apparentKva, powerFactor, setAmp, capAmp, statusAmp, offeredCurrentRaw, currentStepAmp, fractionalCurrentSupported, peaks, carName) => {
            const observation = data[`${id}_observation`];
            const observationUnknown = wallboxObservationUnknown(data, id);
            if (observationUnknown) {
                const suffix = id === 'wb' ? '' : '2';
                const reason = String(observation?.reason || 'Messwert fehlt');
                $(`#val-wb${suffix}`).text('--');
                $(`#wb${suffix}-status`).text(data[id + '_status_valid'] === false ? 'Status unbekannt' : (data[id + '_charging'] === true ? 'Lädt · Messung unbekannt' : (data[id + '_plug'] === true ? 'Verbunden · Messung unbekannt' : 'Messung unbekannt'))).attr('title', reason);
                const part = [p1, p2, p3].map((value, index) => Number.isFinite(value) ? 'L' + (index + 1) + ': ' + value + ' W' : null).filter(Boolean);
                $('#wb' + suffix + '-details').text([observation?.hint || 'Keine frischen Messwerte', ...part].join(' · ')).attr('title', reason).show();
                $(`#icon-wb${suffix}`).removeClass('bg-info text-info bg-warning text-warning bg-success text-success pulsating').addClass('bg-secondary text-secondary');
                applyWallboxLockIndicator($('#wb' + suffix + '-lock-overlay'), wallboxLockIndicatorState(data, id), true);
                $(`#wb${suffix}-kva`).hide();
                if (Number.isFinite(session)) $('#wb' + suffix + '-session').text(session.toFixed(2) + ' kWh').show();
                else $('#wb' + suffix + '-session').hide();
                return;
            }
            const valWb = Math.abs(parseFloat(power) || 0);
            const isLocked = locked === true;
            const wbId = id === 'wb' ? '' : '2';
            const kva = Number.isFinite(apparentKva) ? apparentKva : null;
            const pf = Number.isFinite(powerFactor) ? powerFactor : null;
            const currentSetAmp = Math.max(0, parseFloat(setAmp) || 0);
            const currentCapAmp = Math.max(0, parseFloat(capAmp) || 0);
            const currentStatusAmp = Math.max(0, parseFloat(statusAmp) || 0);
            const rawOfferedAmp = Math.max(0, parseFloat(offeredCurrentRaw) || 0);
            const stepAmp = Math.max(0, parseFloat(currentStepAmp) || 1);
            const fineAmpSupported = fractionalCurrentSupported === true
                || fractionalCurrentSupported === 1
                || fractionalCurrentSupported === '1'
                || String(fractionalCurrentSupported).toLowerCase() === 'true'
                || stepAmp <= 0.11
                || (rawOfferedAmp > 0 && Math.abs(rawOfferedAmp - Math.round(rawOfferedAmp)) > 0.001);
            const displaySetAmp = fineAmpSupported && rawOfferedAmp > 0 ? rawOfferedAmp : currentSetAmp;
            const ampPrecision = fineAmpSupported && displaySetAmp > 0 ? 1 : 0;
            const fmtAmp = (amp, minPrecision = 0) => minPrecision > 0 || !Number.isInteger(amp)
                ? amp.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1})
                : String(amp);
            const wallboxConnected = wallboxPrimaryVehicleActive(data, id, valWb, isLocked);
            const carDisplayName = wallboxConnected ? String(carName || '').trim() : '';
            renderWallboxPrimaryVehicleName(document.getElementById(`wb${wbId}-title`), carDisplayName, !!carDisplayName);

            $(`#val-wb${wbId}`).html(formatWatts(valWb));
            const wbIcon = $(`#icon-wb${wbId}`);
            const wbLockOverlay = $(`#wb${wbId}-lock-overlay`);

            if (power > 0) {
                wbIcon.removeClass('bg-secondary text-secondary bg-warning text-warning bg-success text-success').addClass('bg-info text-info pulsating');
            } else if (power < 0) {
                wbIcon.removeClass('bg-secondary text-secondary bg-warning text-warning bg-info text-info').addClass('bg-success text-success pulsating');
            } else {
                wbIcon.removeClass('bg-info text-info bg-warning text-warning bg-success text-success pulsating').addClass('bg-secondary text-secondary');
            }
            applyWallboxLockIndicator(wbLockOverlay, wallboxLockIndicatorState(data, id), true);

            let activePhases = 0;
            if (p1 > 10) activePhases++; if (p2 > 10) activePhases++; if (p3 > 10) activePhases++;

            const phasesReported = observation?.phases_source === 'reported';
            let phText = "";
            if (p1 !== undefined && (p1 > 0 || p2 > 0 || p3 > 0)) {
                if (power > 0 && activePhases === 0) activePhases = 1;
                phText = ` (${activePhases}-ph)`;
            }
            if (observation) {
                phText = [1, 2, 3].includes(data[`${id}_phases`]) ? ` (${data[`${id}_phases`]}-ph${phasesReported ? ' gemeldet' : ''})` : '';
            }

            const statusEl = $(`#wb${wbId}-status`);
            statusEl.removeAttr('title');
            if (power > 0) {
                let t = `Lädt${phText}`;
                if (mode !== undefined && mode !== 0 && mode !== null) t += ` | Mode ${mode}`;
                statusEl.text(t);
            }
            else if (power < 0) statusEl.html(`<span class="text-success fw-bold"><i class="fas fa-bolt"></i> V2H Entladen</span>`);
            else if (isLocked || (observation && data[`${id}_plug`] === true)) {
                let t = `Verbunden`;
                if (mode !== undefined && mode !== 0 && mode !== null) t += ` | Mode ${mode}`;
                statusEl.text(t);
            }
            else if (observation && data[`${id}_plug`] === null) statusEl.text('Steckstatus unbekannt');
            else statusEl.text('Bereit');
            if (observation) {
                const age = Number(observation.age_s);
                statusEl.attr('title', `${observation.source || 'Treiber'} · ${Number.isFinite(age) ? Math.max(0, age).toFixed(0) + ' s' : 'Alter unbekannt'} · ${observation.reason || ''}`);
            }

            if (p1 !== undefined && (p1 > 0 || p2 > 0 || p3 > 0) && valWb > 0) {
                const pfInline = Number.isFinite(pf) ? ` · LF ${pf.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : '';
                const kvaInline = kva > 0.05 ? ` | Schein ${kva.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2})} kVA${pfInline}` : '';
                const detailTitleParts = ['Die große Anzeige ist Wirkleistung in W/kW.'];
                if (kva > 0.05) detailTitleParts.push('kVA ist Scheinleistung aus Spannung x Strom je Phase.');
                if (Number.isFinite(pf)) detailTitleParts.push(`LF ${pf.toFixed(2)} erklärt die Differenz zwischen kW und kVA.`);
                if (displaySetAmp > 0) detailTitleParts.push(`Regel-Soll ${fmtAmp(displaySetAmp, ampPrecision)} A.`);
                if (fineAmpSupported && rawOfferedAmp > 0) detailTitleParts.push(`0,1-A-Feinregelung aktiv.`);
                if (currentCapAmp > 0) detailTitleParts.push(`Regel-Cap ${fmtAmp(currentCapAmp)} A.`);
                if (currentStatusAmp > 0) detailTitleParts.push(`Wallbox-Statusstrom ${fmtAmp(currentStatusAmp)} A.`);
                const detailTitle = detailTitleParts.join('\n');
                const ampInline = displaySetAmp > 0 ? ` | Soll ${fmtAmp(displaySetAmp, ampPrecision)} A` : '';
                const fmtPhasePower = value => value !== null && value !== undefined && Number.isFinite(Number(value)) ? value : '--';
                $(`#wb${wbId}-details`).html(`L1: ${fmtPhasePower(p1)}W | L2: ${fmtPhasePower(p2)}W | L3: ${fmtPhasePower(p3)}W${kvaInline}${ampInline}`).attr('title', detailTitle).show();
            } else if (observation) {
                const measured = [];
                if ([1, 2, 3].includes(data[`${id}_phases`])) measured.push(`${data[`${id}_phases`]} Phasen${phasesReported ? ' (gemeldet)' : ''}`);
                if (statusAmp !== null && statusAmp !== undefined && Number.isFinite(Number(statusAmp))) measured.push(`Iststrom ${fmtAmp(Number(statusAmp))} A`);
                if ((observation.missing_fields || []).length) measured.push('Weitere Messwerte unbekannt');
                $(`#wb${wbId}-details`).text(measured.join(' · ')).attr('title', observation.reason || '').toggle(measured.length > 0);
            } else {
                $(`#wb${wbId}-details`).removeAttr('title').hide();
            }

            let showSessionContainer = false;
            if (kva > 0.05 && valWb > 50) {
                const pfText = Number.isFinite(pf) ? ` · LF ${pf.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2})}` : '';
                const kvaText = kva.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' kVA' + pfText;
                $(`#wb${wbId}-kva`)
                    .text(kvaText)
                    .attr('title', `Scheinleistung aus Spannung x Strom je Phase.${Number.isFinite(pf) ? ` Leistungsfaktor ca. ${pf.toFixed(2)}.` : ''} Die große Anzeige bleibt die Wirkleistung in W.`)
                    .show();
                showSessionContainer = true;
            } else {
                $(`#wb${wbId}-kva`).hide();
            }

            if (session !== undefined && session !== null && (session > 0 || isLocked)) {
                $(`#wb${wbId}-session`).html(session.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' kWh Session').show();
                showSessionContainer = true;
            } else {
                $(`#wb${wbId}-session`).hide();
            }
            if (showSessionContainer) {
                $(`#wb${wbId}-session-container`).show();
            } else if ($(`#wb${wbId}-time-target`).is(':hidden') && $(`#wb${wbId}-time-full`).is(':hidden')) {
                $(`#wb${wbId}-session-container`).hide();
            }

            if (peaks && peaks[`wb${wbId}_max`] > 0) {
                $(`#val-wb${wbId}-max`).text(formatWatts(peaks[`wb${wbId}_max`]).replace(/<[^>]*>?/gm, ''));
                $(`#wb${wbId}-peak-detail`).show();
            } else {
                $(`#wb${wbId}-peak-detail`).hide();
            }
        };

        const updateWallboxIdentityUI = (slot) => {
            const prefix = slot === 2 ? 'wb2' : 'wb';
            const identity = data[`wb${slot}_vehicle_identity`] || {};
            const assigned = identity.assigned || {};
            const liveVehicle = identity.live_vehicle || {};
            const chargeProfile = identity.charge_profile || {};
            const parts = [];
            if (chargeProfile.name) parts.push(`Ladeprofil: ${chargeProfile.name}`);
            if (liveVehicle.name) {
                parts.push(`Live-Fahrzeug: ${liveVehicle.name}`);
            } else if (chargeProfile.name && liveVehicle.stable_identity_present !== true) {
                parts.push('Live-Fahrzeug: nicht stabil erkannt');
            }
            if (assigned.name) parts.push(`E3DC-Zuordnung: ${assigned.name}`);
            const el = $(`#${prefix}-identity`);
            if (!el.length) return;
            if (parts.length) {
                el.text(parts.join(' · ')).attr('title', parts.join('\n')).show();
            } else {
                el.text('').removeAttr('title').hide();
            }
        };

        // Nur konfigurierte Wallboxen anzeigen und aktualisieren. Insbesondere
        // ist ein reguläres WB2-Nullfeld kein Nachweis für eine zweite Wallbox.
        $('#card-wb-wrapper').toggle(wb1Configured);
        if (wb1Configured) {
            updateSingleWallboxUI('wb', wb1Power, data.wb_plug, data.wb_mode, data.wb_p1, data.wb_p2, data.wb_p3, data.wb_session_kwh, data.wb_kva, data.wb_power_factor, data.wb_set_amp, data.wb_cap_amp, data.wb_status_amp, data.wb_offered_current_raw, data.wb_current_step_amp, data.wb_fractional_current_supported, data.peaks, data.wb_display_car_name || data.wb_car_name);
            updateWallboxIdentityUI(1);
            setDashboardWallboxPauseButton('1', data.wb_manual_pause === true || data.wb_manual_pause === 1 || data.wb_manual_pause === '1');
        }

        // Wallbox 2 updaten (falls vorhanden)
        if (wb2Configured) {
            $('#card-wb2-wrapper').show();
            updateSingleWallboxUI('wb2', wb2Power, data.wb2_locked, data.wb2_mode, data.wb2_p1, data.wb2_p2, data.wb2_p3, data.wb2_session_kwh, data.wb2_kva, data.wb2_power_factor, data.wb2_set_amp, data.wb2_cap_amp, data.wb2_status_amp, data.wb2_offered_current_raw, data.wb2_current_step_amp, data.wb2_fractional_current_supported, data.peaks, data.wb2_display_car_name || data.wb2_car_name);
            updateWallboxIdentityUI(2);
            setDashboardWallboxPauseButton('2', data.wb2_manual_pause === true || data.wb2_manual_pause === 1 || data.wb2_manual_pause === '1');
        } else {
            $('#card-wb2-wrapper').hide();
        }
        bindDashboardWallboxPauseButtons();

        // Header Wallbox Icon Pulsieren (Summe)
        const hWbIcon = $('#head-icon-wb');
        const anyWbCharging = wb1Power > 10 || wb2Power > 10;
        const anyWbV2H = wb1Power < -10 || wb2Power < -10;
        if (anyWbCharging) hWbIcon.removeClass('text-secondary text-success').addClass('text-info pulsating');
        else if (anyWbV2H) hWbIcon.removeClass('text-secondary text-info').addClass('text-success pulsating');
        else hWbIcon.removeClass('text-info text-success pulsating').addClass('text-secondary');

        // Fahrzeug-Badge und Ladezeiten (jetzt Dual-fähig)
        if (data.vehicles && data.vehicles.length > 0) {
            let pluggedIn = data.vehicles.filter(v => v.is_plugged_in === true || v.is_plugged_in == 1);
            let activeV = pluggedIn.length > 0 ? pluggedIn[0] : data.vehicles[0];

            if (activeV && activeV.time_remaining_mins != null) {
                let mins = Math.round(activeV.time_remaining_mins);
                let h = Math.floor(mins / 60); let m = mins % 60;
                $('#wb-time-full').html(`<i class="fas fa-battery-full me-1"></i> ${h}:${String(m).padStart(2,'0')}h`).show();

                if (activeV.time_to_target_mins) {
                    let tgtMins = Math.round(activeV.time_to_target_mins);
                    let th = Math.floor(tgtMins / 60); let tm = tgtMins % 60;
                    $('#wb-time-target').html(`<i class="fas fa-bullseye me-1"></i> ${th}:${String(tm).padStart(2,'0')}h`).show();
                } else {
                    $('#wb-time-target').hide();
                }
                $('#wb-session-container').show();
            } else {
                $('#wb-time-full, #wb-time-target').hide();
            }
        } else {
            $('#wb-time-full, #wb-time-target').hide();
        }

        // Steuere die Sichtbarkeit des Session-Containers
        if ($('#wb-session').is(':hidden') && $('#wb-kva').is(':hidden') && $('#wb-time-target').is(':hidden') && $('#wb-time-full').is(':hidden')) {
            $('#wb-session-container').hide();
        }

        $('#val-wp').html(heatpumpPowerText(data, wpVal));
        if (wpVal < 100) {
            $('#icon-wp').removeClass('bg-info text-info bg-danger text-danger pulsating blink').addClass('bg-secondary text-muted').css('animation', 'none');
        } else {
            $('#icon-wp').removeClass('bg-secondary text-muted');
            if (data.wp_type == 1) {
                $('#icon-wp').removeClass('bg-info text-info').addClass('bg-danger text-danger');
            } else {
                $('#icon-wp').removeClass('bg-danger text-danger').addClass('bg-info text-info');
            }
        }

        const wpStatusBadge = $('#wp-status-badge');

        // Synthetisiere data.wp_mode für IDM/Luxtronik, falls das Backend nur Ext-Flags liefert.
        if (data.wp_compressor_observation_valid !== false && (data.wp_mode === undefined || data.wp_mode === null)) {
            if (data.idm_ext_ww === 1) data.wp_mode = 1;
            else if (data.idm_ext_hz === 1) data.wp_mode = 0;
            else if (data.idm_ext_khl === 1) data.wp_mode = 2;
            else if (wpVal >= 100) data.wp_mode = 99; // Laeuft (ohne explizite ext. Anforderung)
        }

        // Beruhigte WP-Status Logik gegen Script-Flicker
        if (['7', '8'].includes(String(data.wp_type))) {
            wpStatusBadge.show().removeClass('bg-warning bg-danger bg-primary bg-info pulsating blink').addClass('bg-secondary text-white')
                .text(data.wp_state_text === null || data.wp_state_text === undefined ? 'unbekannt' : String(data.wp_state_text));
        } else if (data.wp_compressor_observation_valid === false) {
            wpStatusBadge.show().removeClass('bg-warning bg-danger bg-primary bg-info pulsating blink').addClass('bg-secondary text-white').text('unbekannt');
        } else if (data.wp_mode !== undefined && data.wp_mode !== null) {
            wpStatusBadge.show();
            wpStatusBadge.removeClass('bg-secondary bg-warning bg-danger bg-primary bg-info text-dark text-white pulsating blink').css('animation', 'none');
            const luxStage = data.wp_operating_stage_status === 'OK'
                ? String(data.wp_operating_stage_stage || '')
                : '';
            const luxStageLabel = String(data.wp_operating_stage_label || '');
            if (luxStage === 'ww_requested') {
                wpStatusBadge.addClass('bg-info text-dark').empty()
                    .append($('<i>', {class: 'fas fa-clock me-1'}))
                    .append(document.createTextNode(luxStageLabel || 'Warmwasser angefordert'));
            } else if (luxStage === 'ww_hydraulics_active') {
                wpStatusBadge.addClass('bg-primary text-white').empty()
                    .append($('<i>', {class: 'fas fa-water me-1'}))
                    .append(document.createTextNode(luxStageLabel || 'WW-Hydraulik aktiv'));
            } else if (luxStage === 'ww_compressor_started') {
                wpStatusBadge.addClass('bg-warning text-dark').empty()
                    .append($('<i>', {class: 'fas fa-sync fa-spin me-1'}))
                    .append(document.createTextNode(luxStageLabel || 'WW-Verdichter gestartet'));
            } else if (luxStage === 'ww_40hz_stage') {
                wpStatusBadge.addClass('bg-warning text-dark').empty()
                    .append($('<i>', {class: 'fas fa-gauge-high me-1'}))
                    .append(document.createTextNode(luxStageLabel || 'WW-Verdichter bei 40 Hz'));
            } else if (luxStage === 'ww_target_load') {
                wpStatusBadge.addClass('bg-danger text-white').empty()
                    .append($('<i>', {class: 'fas fa-fire-flame-curved me-1'}))
                    .append(document.createTextNode(luxStageLabel || 'WW-Ziellast erreicht'));
            } else {
                switch(parseInt(data.wp_mode)) {
                    case 99: wpStatusBadge.addClass('bg-danger text-white').html('<i class="fas fa-fire-alt"></i> Läuft'); break;
                    case 0: wpStatusBadge.addClass('bg-warning text-dark').html('<i class="fas fa-fire"></i> Heizen'); break;
                    case 1: wpStatusBadge.addClass('bg-danger text-white').html('<i class="fas fa-hot-tub"></i> WW'); break;
                    case 2: wpStatusBadge.addClass('bg-primary text-white').html('<i class="fas fa-wind"></i> Kühlen'); break;
                    case 3: wpStatusBadge.addClass('bg-primary text-white').text('EVU'); break;
                    case 4: wpStatusBadge.addClass('bg-info text-dark').html('<i class="fas fa-snowflake"></i> Abtauen'); break;
                    case 5: wpStatusBadge.addClass('bg-secondary text-white').text('Standby'); break;
                    default: wpStatusBadge.hide();
                }
            }
        }
        // Wir verstecken das Badge NUR, wenn wirklich gar kein Mode-Info vorliegt (Standby/Fehler)
        // Aber wir lassen es stehen, wenn es vorher "Standby" war (kein Flickern)
        else if (!wpStatusBadge.text().includes('Standby')) {
            // Badge nur ausblenden wenn kein Boost läuft (verhindert Flicker beim WP-Hochlauf)
            if (data.wp_boost_active !== true && data.mb_state !== 'RUNNING') {
                wpStatusBadge.hide();
            }
        }

        const wpSeasonBadge = $('#wp-season-badge');
        if (wpSeasonBadge.length && data.wp_season_label) {
            const isWinter = data.wp_season === 'winter';
            wpSeasonBadge
                .show()
                .removeClass('bg-secondary bg-info bg-primary text-dark text-white')
                .addClass(isWinter ? 'bg-primary text-white' : 'bg-info text-dark')
                .html(`<i class="fas ${isWinter ? 'fa-snowflake' : 'fa-sun'}"></i> ${data.wp_season_label}`);
            if (data.wp_season_temp != null && data.wp_heating_limit_temp != null) {
                wpSeasonBadge.attr('title', data.wp_season_hint || `gemittelt ${Number(data.wp_season_temp).toFixed(1).replace('.', ',')} °C, Heizgrenze ${Number(data.wp_heating_limit_temp).toFixed(1).replace('.', ',')} °C`);
            }
        } else {
            wpSeasonBadge.hide();
        }

        const wpSgReadyBadge = $('#wp-sg-ready-badge');
        const wpSgReady = heatSgReadyPresentation(data);
        if (wpSgReadyBadge.length && wpSgReady.visible) {
            wpSgReadyBadge
                .show()
                .toggleClass('pulsating', !wpSgReady.blocked)
                .removeClass('bg-success bg-danger bg-secondary text-white text-dark')
                .addClass(wpSgReady.blocked ? 'bg-danger text-white' : 'bg-success text-white')
                .attr('title', wpSgReady.sourceTitle)
                .empty()
                .append($('<i>', {class: `fas ${wpSgReady.iconClass} me-1`}))
                .append(document.createTextNode(wpSgReady.label));
        } else {
            wpSgReadyBadge.removeClass('pulsating').hide().empty();
        }

        if (data.wp_boost_active === true || data.wp_predump_boost === true || data.wp_market_plan === true || data.wp_price_boost === true || data.wp_pause_active === true || data.wp_manual_boost === true) {
            const badge = $('#wp-auto-boost');
            badge.addClass('pulsating').show();
            const ownerReason = data.heat_manager_owner_reason || data.heat_manager_reason || '';
            if (data.wp_predump_boost === true) { badge.html('<i class="fas fa-magic"></i> Pre-Dump'); badge.attr('title', ownerReason || 'Pre-Dump-Wärmefreigabe aktiv'); }
            else if (data.wp_pause_active === true) { badge.html('<i class="fas fa-hourglass-half"></i> Quell-Erholung'); badge.attr('title', ownerReason || 'Quell-Erholung aktiv'); }
            else if (data.wp_market_plan === true) { badge.html('<i class="fas fa-chart-line"></i> Marktfenster'); badge.attr('title', ownerReason || 'Marktvertrag aktiv'); }
            else if (data.wp_price_boost === true) { badge.html('<i class="fas fa-euro-sign"></i> Preisfenster'); badge.attr('title', ownerReason || 'Preisfenster aktiv'); }
            else if (data.wp_manual_boost === true) { badge.html('<i class="fas fa-hand-paper"></i> Manuell'); badge.attr('title', ownerReason || 'Manuelle Wärmefreigabe aktiv'); }
            else { badge.html('<i class="fas fa-fire"></i> Wärmebudget'); badge.attr('title', ownerReason || 'Wärmebudget aktiv'); }
        } else { $('#wp-auto-boost').removeClass('pulsating').hide(); }

        const mbBadge = $('#wp-morning-boost');
        if (data.mb_state === 'RUNNING') {
            let icon = 'fa-battery-bolt'; let text = 'Morgen-Boost';
            if (data.mb_prio === 'wallbox') { icon = 'fa-car-battery'; text = 'WB Boost'; } else if (data.mb_prio === 'heatpump') { icon = 'fa-fan'; text = 'WP Boost'; }
            mbBadge.addClass('pulsating').html(`<i class="fas ${icon} me-1"></i> ${text}`).show();
        } else { mbBadge.removeClass('pulsating').hide(); }

        updateWpTempBadges(data);

        $('#val-bat-container').html(formatWatts(batAbs));

        let batTimeText = '';
        if (typeof BAT_CAPACITY !== 'undefined' && BAT_CAPACITY > 0 && batAbs > 50) {
            let hours = 0; let soc = parseFloat(data.soc);
            if (batVal > 0 && soc < 100) {
                hours = ((100 - soc) / 100 * BAT_CAPACITY * 1000) / batVal;
                if (hours > 0 && hours < 48) { let h = Math.floor(hours); let m = Math.round((hours - h) * 60); batTimeText = `(voll: ${h}:${m.toString().padStart(2, '0')}h)`; }
            } else if (batVal < 0 && soc > 0) {
                hours = (soc / 100 * BAT_CAPACITY * 1000) / batAbs;
                if (hours > 0 && hours < 48) { let h = Math.floor(hours); let m = Math.round((hours - h) * 60); batTimeText = `(leer: ${h}:${m.toString().padStart(2, '0')}h)`; }
            }
        }
        const batTimeBadge = $('#val-bat-time');
        if (batTimeText) {
            batTimeBadge.text(batTimeText).removeClass('is-placeholder').attr('aria-label', batTimeText);
        } else {
            batTimeBadge.text('--').addClass('is-placeholder').attr('aria-label', 'Keine Batteriezeit');
        }

        const batIcon = $('#icon-bat'); const batContainer = $('#val-bat-container');
        batIcon.removeClass('text-success text-warning text-danger text-muted bg-success bg-warning bg-danger bg-secondary pulsating');
        batContainer.removeClass('text-success text-warning text-danger text-muted');

        batIcon.addClass(batStat.txt + ' ' + batStat.bg);
        batContainer.addClass(batStat.txt);
        $('#icon-bat i').removeClass('fa-battery-full fa-battery-three-quarters fa-battery-half fa-battery-quarter fa-battery-empty').addClass(batStat.icon);

        $('#val-grid-container').html(formatWatts(gridAbs));
        const gridIcon = $('#icon-grid'); const gridContainer = $('#val-grid-container');
        if (gridVal > 0) {
            gridIcon.removeClass('text-secondary text-success text-danger').addClass('text-danger');
            gridContainer.removeClass('text-body text-success text-danger').addClass('text-danger');
        } else if (gridVal < 0) {
            gridIcon.removeClass('text-secondary text-success text-danger').addClass('text-success');
            gridContainer.removeClass('text-body text-success text-danger').addClass('text-success');
        } else {
            gridIcon.removeClass('text-success text-danger').addClass('text-secondary');
            gridContainer.removeClass('text-success text-danger').addClass('text-body');
        }

        if (data.price_ct !== undefined && data.price_ct !== null) {
            $('#val-price').html(data.price_ct.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + '&nbsp;<span style="font-size:0.7rem; color:var(--bs-secondary-color);">ct</span>');

            // Dummy updates for old elements to avoid errors
            if (data.price_min_ct !== undefined && data.price_min_ct !== null) $('#val-price-min').text(data.price_min_ct);
            if (data.price_max_ct !== undefined && data.price_max_ct !== null) $('#val-price-max').text(data.price_max_ct);

            let min = (data.price_min_ct !== undefined && data.price_min_ct !== null) ? data.price_min_ct : 0;
            let max = (data.price_max_ct !== undefined && data.price_max_ct !== null) ? data.price_max_ct : 50;
            let isFlat = (max - min) < 0.1;

            $('#card-price-container').attr('style', showDashboardGridPrice ? 'display: flex !important;' : 'display: none !important;');

            const badge = $('#card-price-container .badge');
            badge.removeClass('border-success border-danger border-warning border-info');

            if (isFlat) {
                $('#price-trend').html('<i class="fas fa-tag text-info" title="Festpreis / Fixtarif"></i>');
                badge.addClass('border-info');
            } else {
                if (data.price_level === 'cheap') { badge.addClass('border-success'); }
                else if (data.price_level === 'expensive') { badge.addClass('border-danger'); }
                else { badge.addClass('border-warning'); }

                const prices = data.prices || [];
                const priceStartHour = data.price_start_hour;
                const priceInterval = data.price_interval || 1.0;
                let trendIcon = '<i class="fas fa-minus text-secondary"></i>';

                if (prices.length > 1 && priceStartHour !== null) {
                    const dNowPrice2 = new Date();
                    const curGmtDec = dNowPrice2.getUTCHours() + (dNowPrice2.getUTCMinutes() / 60);
                    let hourDiff = curGmtDec - priceStartHour;
                    if (hourDiff < 0) hourDiff += 24;

                    let idx = Math.floor(hourDiff / priceInterval);
                    if (prices[idx] !== undefined && prices[idx+1] !== undefined) {
                        const diff = prices[idx+1] - prices[idx];
                        if (diff > 0.1) trendIcon = '<i class="fas fa-arrow-trend-up text-danger" title="Preis steigend"></i>';
                        else if (diff < -0.1) trendIcon = '<i class="fas fa-arrow-trend-down text-success" title="Preis fallend"></i>';
                        else trendIcon = '<i class="fas fa-arrow-right text-info" title="Preis stabil"></i>';
                    }
                }
                $('#price-trend').html(trendIcon);
            }
        }

        const detailsEl = document.getElementById('diagramDetails');
        const modeSelect = document.getElementById('chart-mode-select');
        const isPriceMode = (modeSelect && modeSelect.value === 'price') || (typeof CURRENT_VIEW !== 'undefined' && CURRENT_VIEW === 'price');

        if (detailsEl && !isPriceMode) {
            let content = '';
            if (CURRENT_VIEW === 'pv') {
                const pvBreakdownText = livePvBreakdownHtml(data);
                content = pvBreakdownText ? `Gesamt: ${flowPlainWatts(data.pv)} | ${pvBreakdownText}` : `Gesamt: ${flowPlainWatts(data.pv)}`;
            } else if (CURRENT_VIEW === 'grid') {
                const phaseText = liveGridPhaseLabeledText(data);
                content = phaseText ? `Netz: ${flowPlainWatts(data.grid)} (${phaseText})` : `Netz: ${flowPlainWatts(data.grid)}`;
                if (data.ac0_w !== undefined) {
                    const wrTotal = (data.ac0_w || 0) + (data.ac1_w || 0) + (data.ac2_w || 0);
                    content += ` | WR: ${Math.round(wrTotal)}W (L1: ${livePhaseWattText(data.ac0_w)} | L2: ${livePhaseWattText(data.ac1_w)} | L3: ${livePhaseWattText(data.ac2_w)})`;
                }
            } else if (CURRENT_VIEW === 'wb') {
                if (data.wb_p1 !== undefined) content = `WB 1: ${livePhaseWattText(data.wb_p1)}W | ${livePhaseWattText(data.wb_p2)}W | ${livePhaseWattText(data.wb_p3)}W`;
            } else if (CURRENT_VIEW === 'wb2') {
                if (data.wb2_p1 !== undefined) content = `WB 2: ${livePhaseWattText(data.wb2_p1)}W | ${livePhaseWattText(data.wb2_p2)}W | ${livePhaseWattText(data.wb2_p3)}W`;
            } else if (CURRENT_VIEW === 'hs') {
                const hsActual = data.hs_power || 0;
                const hsReq = data.hs_requested_w || data.hs_target_w || 0;
                content = `Heizstab Ist: ${hsActual}W`;
                if (hsReq > 0 && Math.abs(hsReq - hsActual) > 20) content += ` | Anforderung: ${hsReq}W`;
                if (data.elwa_water_temp_c != null) content += ` | Wasser: ${Number(data.elwa_water_temp_c).toFixed(1)}°C`;
                if (data.elwa_status) content += ` | Status: ${data.elwa_status}`;
            } else if (CURRENT_VIEW === 'climate') {
                const climateActual = data.climate_power_valid === false ? "unbekannt" : (data.climate_power_w || data.climate || 0);
                content = `Klima: ${climateActual}W`;
                if (data.climate_daily_kwh != null) content += ` | Heute: ${Number(data.climate_daily_kwh).toFixed(3)} kWh`;
                if (data.climate_source) content += ` | Quelle: ${data.climate_source}`;
                if (data.climate_phase) content += ` | Phase: ${String(data.climate_phase).toUpperCase()}`;
            } else if (CURRENT_VIEW === 'wp') {
                content = heatpumpLiveDetails(data);
            } else if (CURRENT_VIEW === 'bat') {
                if (data.bat_v !== undefined) {
                    content = `K1: ${data.bat_v}V | ${data.bat_a}A`;
                    if (data.bat1_v && data.bat1_v > 0) content += ` &nbsp;&bull;&nbsp; K2: ${data.bat1_v}V | ${data.bat1_a}A`;
                }
            }
            if (content) { detailsEl.innerHTML = content; detailsEl.style.display = 'block'; } else { detailsEl.style.display = 'none'; }
        }
    }

    let hsVal = data.hs_power || 0;
    if (hsVal < 0) hsVal = 0;
    if (document.getElementById('val-hs-card')) {
        $('#val-hs-card').html(formatWatts(hsVal));
        if (hsVal > 0) $('#icon-hs-card').removeClass('bg-secondary text-secondary').addClass('bg-warning text-warning pulsating');
        else $('#icon-hs-card').removeClass('bg-warning text-warning pulsating').addClass('bg-secondary text-secondary');

        const hsBadge = document.getElementById('hs-status-badge');
        if (hsBadge) {
            const elwaStatus = data.elwa_status || '';
            const hsMode = data.hs_mode || '';
            let label = '';
            let cls = 'badge bg-secondary text-white';
            if (elwaStatus === 'Heizen' || elwaStatus === 'Boost') {
                label = elwaStatus;
                cls = 'badge bg-warning text-dark';
            } else if (elwaStatus === 'Fertig') {
                label = 'Fertig';
                cls = 'badge bg-success text-white';
            } else if (hsMode === 'pre_dump') {
                label = 'Pre-Dump';
                cls = 'badge bg-success text-white';
            } else if (hsMode === 'grid_follow') {
                label = 'überschuss';
                cls = 'badge bg-success text-white';
            } else if (hsMode === 'pv_auto') {
                label = hsVal > 0 ? 'Auto' : 'Bereit';
                cls = hsVal > 0 ? 'badge bg-info text-dark border' : 'badge bg-secondary text-white';
            } else if (elwaStatus) {
                label = elwaStatus;
            }
            hsBadge.className = cls;
            hsBadge.textContent = label;
            hsBadge.style.display = label ? '' : 'none';
            hsBadge.title = data.hs_reason || '';
        }
    }

    updateModernDashboardActivity(data, {gridVal, wpVal, hsVal, climateVal});

    const flowView = document.getElementById('flow-view');
    if (flowView && flowView.style.display !== 'none') {
        $('#f-node-wb, #flow-line-wb, #flow-dot-wb').toggle(wb1Configured);
        $('#f-node-wb2, #flow-line-wb2, #flow-dot-wb2').toggle(wb2Configured);
        updateEnergyFlowLines(flowView);
        const updateFlow = (id, val, reverse) => {
            const el = document.getElementById(id); if (!el) return;
            if (!flowAnimationCache[id]) flowAnimationCache[id] = { speed: null, gap: null, reverse: null, stopped: false };
            const cache = flowAnimationCache[id];
            if (!Number.isFinite(val)) { el.classList.remove('reverse'); cache.reverse = null; }
            if (!Number.isFinite(val) || Math.abs(val) < 15) { if (!cache.stopped) { el.classList.add('stopped'); cache.stopped = true; } return; }
            const absVal = Math.abs(val); let newGap = 30;
            if (absVal > 6000) newGap = 10; else if (absVal > 3000) newGap = 15; else if (absVal > 1000) newGap = 20;
            if (cache.stopped) { el.classList.remove('stopped'); cache.stopped = false; }
            if (cache.gap !== newGap) { el.style.strokeDasharray = `0 ${newGap}`; cache.gap = newGap; }
            let targetRate = 0.15 + (absVal / 10000) * 0.85; targetRate = Math.min(1.5, Math.max(0.15, targetRate));
            if (cache.reverse !== reverse) { if (reverse) el.classList.add('reverse'); else el.classList.remove('reverse'); cache.reverse = reverse; }
            if (typeof el.getAnimations === 'function') { const anims = el.getAnimations(); if (anims.length > 0) anims[0].playbackRate = targetRate; }
            else { let newSpeed = (absVal < 500) ? 6.0 : ((absVal < 2000) ? 5.0 : ((absVal < 4500) ? 4.0 : ((absVal < 9000) ? 3.0 : 2.0))); if (cache.speed !== newSpeed) { el.style.animationDuration = newSpeed + 's'; cache.speed = newSpeed; } }
        };
        const pvFlow = updateEnergyFlowPvNodes(data, flowView); $('#f-val-home').text(formatWatts(homeVal).replace(/<[^>]*>?/gm, ''));
        const flowAggregates = updateEnergyFlowAggregates({pv: pvFlow.mainPvW, external_pv: pvFlow.externalPvW, home: homeVal, wallbox: wb1Configured ? wallboxFlowPower(data, 'wb', wb1Power) : 0, wallbox2: wb2Configured ? wallboxFlowPower(data, 'wb2', wb2Power) : 0, wp: wpVal, hs: hsVal, climate: climateVal, validity: consumptionValidity}, flowView);
        if (wb1Configured) $('#f-val-wb').text(wallboxObservationUnknown(data, 'wb') ? '--' : formatWatts(Math.abs(wb1Power)).replace(/<[^>]*>?/gm, ''));
        if (wb2Configured) $('#f-val-wb2').text(wallboxObservationUnknown(data, 'wb2') ? '--' : formatWatts(Math.abs(wb2Power)).replace(/<[^>]*>?/gm, ''));
        $('#f-val-wp').text(heatpumpPowerText(data, wpVal).replace(/<[^>]*>?/gm, ''));
        $('#f-val-climate').text(formatWatts(climateVal).replace(/<[^>]*>?/gm, ''));
        $('#f-val-grid').text(formatWatts(gridVal).replace(/<[^>]*>?/gm, '')); $('#f-val-bat').text(formatWatts(batAbs).replace(/<[^>]*>?/gm, ''));
        $('#f-val-hs').text(formatWatts(hsVal).replace(/<[^>]*>?/gm, '')); $('#f-lbl-soc').text((Number.isFinite(parseFloat(data.soc)) ? Math.round(data.soc) + '% SoC' : 'unbekannt'));
        const hsTempNode = $('#f-val-hs-temp');
        if (hsTempNode.length) {
            if (data.elwa_water_temp_c != null) {
                let tempText = Number(data.elwa_water_temp_c).toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + '°C';
                if (data.elwa_target_temp_c != null) tempText += ' / ' + Number(data.elwa_target_temp_c).toLocaleString('de-DE', {minimumFractionDigits: 0, maximumFractionDigits: 1}) + '°C';
                hsTempNode.text(tempText).show();
            } else {
                hsTempNode.hide();
            }
        }

        const setWbNodeStyle = (nodeSelector, lineId, dotId, power) => {
            if (!Number.isFinite(power)) {
                applyFlowSelectorColor(nodeSelector, '#94a3b8');
                $('#' + lineId + ', #' + dotId).attr('stroke', '#94a3b8');
            } else if (power < 0) {
                const pvColor = getFlowColor('pv', '#ffc107');
                applyFlowSelectorColor(nodeSelector, pvColor);
                $('#' + lineId + ', #' + dotId).attr('stroke', pvColor);
            } else {
                const isWb2 = nodeSelector.includes('wb-2');
                const wbColor = getFlowColor(isWb2 ? 'wallbox2' : 'wallbox', isWb2 ? '#34d399' : '#2ecc71');
                applyFlowSelectorColor(nodeSelector, wbColor);
                $('#' + lineId + ', #' + dotId).attr('stroke', wbColor);
            }
        };
        if (wb1Configured) setWbNodeStyle('.node-wb-1', 'flow-line-wb', 'flow-dot-wb', wallboxFlowPower(data, 'wb', wb1Power));
        if (wb2Configured) setWbNodeStyle('.node-wb-2', 'flow-line-wb2', 'flow-dot-wb2', wallboxFlowPower(data, 'wb2', wb2Power));

        $('#f-node-bat').toggleClass('charging', batVal > 0);
        $('#flow-line-bat, #flow-dot-bat').attr('stroke', batStat.hex);
        applyFlowSelectorColor('.node-bat', batStat.hex);

        let socPct = Math.round(parseFloat(data.soc));
        const batEl = document.getElementById('f-node-bat');
        if (batEl) {
            batEl.style.setProperty('--bat-fill', batStat.fill);
            batEl.style.setProperty('--bat-soc', (Number.isFinite(socPct) ? socPct + '%' : '0%'));
            batEl.style.setProperty('--bat-soc-top', (Number.isFinite(socPct) ? Math.min(100, socPct + 10) + '%' : '0%'));
        }
        if (data.wp_boost_active === true) { $('.node-wp').addClass('boost'); $('#flow-line-wp, #flow-dot-wp').attr('stroke', '#dc3545'); } else { $('.node-wp').removeClass('boost'); applyFlowSelectorColor('.node-wp', getFlowColor('heatpump', '#f97316')); $('#flow-line-wp, #flow-dot-wp').attr('stroke', getFlowColor('heatpump', '#f97316')); }
        const gridStat = getGridFlowStatus(gridVal);
        applyFlowSelectorColor('.node-grid', gridStat.hex);
        $('#flow-line-grid, #flow-dot-grid').attr('stroke', gridStat.hex);
        applyFlowSelectorColor('.node-climate', getFlowColor('climate', '#38bdf8'));
        $('#flow-line-climate, #flow-dot-climate').attr('stroke', getFlowColor('climate', '#38bdf8'));
        applyWallboxLockIndicator($('#f-wb-lock'), wallboxLockIndicatorState(data, 'wb', wb1Configured));
        applyWallboxLockIndicator($('#f-wb2-lock'), wallboxLockIndicatorState(data, 'wb2', wb2Configured));

        updateFarmFlow(data, flowView, updateFlow);
        updateFlow('flow-dot-pv', pvFlow.mainPvW, false);
        updateFlow('flow-dot-external-pv', pvFlow.externalPvW, false);
        updateFlow('flow-dot-generation', flowAggregates.generationW, false);
        updateFlow('flow-dot-consumption', flowAggregates.consumptionW, false);
        updateFlow('flow-dot-home', homeVal, false);
        updateFlow('flow-dot-wb', wallboxFlowPower(data, 'wb', wb1Power), wb1Power < 0);
        updateFlow('flow-dot-wb2', wallboxFlowPower(data, 'wb2', wb2Power), wb2Power < 0);
        updateFlow('flow-dot-wp', wpVal, false);
        updateFlow('flow-dot-hs', hsVal, false);
        updateFlow('flow-dot-climate', climateVal, false);
        updateFlow('flow-dot-grid', gridVal, gridVal < 0);
        updateFlow('flow-dot-bat', batVal, batVal > 0);
        $('#f-val-climate').html(formatWatts(climateVal));
        updateEnergyFlowHoverCards(data, {pv: pvFlow.mainPvW, external_pv: pvFlow.externalPvW, home: homeVal, grid: gridVal, bat: batVal, wb: wb1Power, wb2: wb2Power, wp: wpVal, hs: hsVal, climate: climateVal});
    }

    // Daily Min/Max Peaks
    if (data.peaks) {
        const p = data.peaks;
        const showPeaks = (typeof SHOW_FORECAST !== 'undefined' && SHOW_FORECAST);
        const fmt = (v) => formatWatts(v).replace(/<[^>]*>?/gm, '');

        if (showPeaks && p.pv_max > 0) {
            $('#val-pv-max').text(fmt(p.pv_max));
            $('#pv-peak-detail').show();
        } else { $('#pv-peak-detail').hide(); }

        if (showPeaks && p.home_max > 0) {
            $('#val-home-max').text(fmt(p.home_max));
            $('#val-home-min').text(fmt(p.home_min));
            $('#home-peak-detail').show();
        } else { $('#home-peak-detail').hide(); }

        if (showPeaks && (p.bat_max_in > 0 || p.bat_max_out > 0)) {
            $('#val-bat-max-in').text(fmt(p.bat_max_in));
            $('#val-bat-max-out').text(fmt(p.bat_max_out));
            $('#bat-peak-detail').show();
        } else { $('#bat-peak-detail').hide(); }

        if (showPeaks && (p.grid_max_in > 0 || p.grid_max_out > 0)) {
            $('#val-grid-max-in').text(fmt(p.grid_max_in));
            $('#val-grid-max-out').text(fmt(p.grid_max_out));
            $('#grid-peak-detail').show();
        } else { $('#grid-peak-detail').hide(); }

        if (showPeaks && p.wb_max > 0) {
            $('#val-wb-max').text(fmt(p.wb_max));
            $('#wb-peak-detail').show();
        } else { $('#wb-peak-detail').hide(); }

        if (showPeaks && p.wp_max > 0) {
            $('#val-wp-max').text(fmt(p.wp_max));
            $('#wp-peak-detail').show();
        } else { $('#wp-peak-detail').hide(); }
    }

    if ($('#gridHealthModal').is(':visible')) {
        updateGridHealthUI(data);
    }
}

function processMobileData(data) {
    try {
        if (!data) return;
        data = expireLiveWallboxMeasurements(data);
        const wb1Configured = wallboxConfiguredFlag(data, 1);
        const wb2Configured = wallboxConfiguredFlag(data, 2);
        const consumptionValidity = energyFlowConsumptionValidity(data);
        updateWallboxDataOutage(data);
    updateClimateMeterDisplay(data);
        publishE3dcLiveData(data);
        scheduleDashboardWallboxExpiry(data, processMobileData, typeof updateDashboard === 'function' ? updateDashboard : null);
    updateMqttHeatpumpDisplay(data);
        updateExtInverterCards(data);
        const timeElem = document.getElementById('live-time');
        if (timeElem) timeElem.innerText = data.time;

        const now = Math.floor(Date.now() / 1000);
        const age = now - (data.ts || 0);
        const statusBadge = document.getElementById('connection-status');
        if (statusBadge) {
            if (!data.ts || data.ts === 0) {
                statusBadge.className = 'badge rounded-pill bg-secondary text-light'; statusBadge.innerText = 'Lade...';
            } else if (age > 300) {
                statusBadge.className = 'badge rounded-pill bg-warning text-dark'; statusBadge.innerText = 'Veraltet';
            } else {
                statusBadge.className = 'badge rounded-pill bg-success text-white'; statusBadge.innerText = 'Online';
            }
        }

        const haBadge = document.getElementById('ha-badge');
        const shadowBadge = getShadowBadgeVisual(data);
        if (haBadge && shadowBadge) {
            haBadge.style.display = 'inline-block';
            haBadge.className = shadowBadge.className;
            haBadge.title = shadowBadge.title;
            haBadge.innerHTML = shadowBadge.html;
        } else if (haBadge && data.ha && data.ha.mode && data.ha.mode !== 'off') {
            haBadge.style.display = 'inline-block'; haBadge.className = 'badge rounded-pill me-1 ';
            haBadge.title = 'HA Status';
            if (data.ha.mode === 'master') {
                if (data.ha.peer_online) { haBadge.classList.add('bg-success', 'text-white'); haBadge.title = 'HA Master: Sync OK'; haBadge.innerHTML = '<i class="fas fa-server me-1"></i>Master'; }
                else { haBadge.classList.add('bg-danger', 'text-white'); haBadge.innerHTML = '<i class="fas fa-server me-1"></i>Slave offline!'; }
            } else if (data.ha.mode === 'slave') {
                const standbyBadge = getHaStandbyBadgeVisual(data.ha);
                haBadge.className = standbyBadge.className;
                haBadge.title = standbyBadge.title;
                haBadge.innerHTML = standbyBadge.html;
            }
        } else if (haBadge) { haBadge.style.display = 'none'; }

        updateWeatherAlert(data);

        if (data.notstrom_status === 1 || data.notstrom_status === 4) $('#m-notstrom-alert').attr('style', 'display: flex !important;');
        else $('#m-notstrom-alert').attr('style', 'display: none !important;');

        const updateFlow = (id, val, reverse) => {
            const el = document.getElementById(id); if (!el) return;
            if (!flowAnimationCache[id]) flowAnimationCache[id] = { speed: null, gap: null, reverse: null, stopped: false };
            const cache = flowAnimationCache[id];
            if (!Number.isFinite(val)) { el.classList.remove('reverse'); cache.reverse = null; }
            if (!Number.isFinite(val) || Math.abs(val) < 15) { if (!cache.stopped) { el.classList.add('stopped'); cache.stopped = true; } return; }
            const absVal = Math.abs(val); let newGap = 30;
            if (absVal > 6000) newGap = 10; else if (absVal > 3000) newGap = 15; else if (absVal > 1000) newGap = 20;
            if (cache.stopped) { el.classList.remove('stopped'); cache.stopped = false; }
            if (cache.gap !== newGap) { el.style.strokeDasharray = `0 ${newGap}`; cache.gap = newGap; }
            let targetRate = 0.15 + (absVal / 10000) * 0.85; targetRate = Math.min(1.5, Math.max(0.15, targetRate));
            if (cache.reverse !== reverse) { if (reverse) el.classList.add('reverse'); else el.classList.remove('reverse'); cache.reverse = reverse; }
            if (typeof el.getAnimations === 'function') { const anims = el.getAnimations(); if (anims.length > 0) anims[0].playbackRate = targetRate; }
            else { let newSpeed = (absVal < 500) ? 6.0 : ((absVal < 2000) ? 5.0 : ((absVal < 4500) ? 4.0 : ((absVal < 9000) ? 3.0 : 2.0))); if (cache.speed !== newSpeed) { el.style.animationDuration = newSpeed + 's'; cache.speed = newSpeed; } }
        };

        // Rauschen filtern


        let pv = parseFloat(data.pv); let bat = parseFloat(data.bat); let grid = parseFloat(data.grid);
        let h = parseFloat(data.home);
        let hsVal = data.hs_power || 0; if (hsVal < 0) hsVal = 0;

        let wb = wb1Configured ? parseFloat(data.wb) : 0;
        let wb2 = wb2Configured ? parseFloat(data.wb2) : 0;
        let wp = data.wp || 0;
        let climate = climateLivePower(data);

        updateMobileStorageStrip(data);
        updateMobileRingFlow(data, {pv: pv, bat: bat, grid: grid, home: h, wb: wb, wb2: wb2, wp: wp, hs: hsVal, climate: climate});
        $('#f-node-wb, #flow-line-wb, #flow-dot-wb').toggle(wb1Configured);
        $('#f-node-wb2, #flow-line-wb2, #flow-dot-wb2').toggle(wb2Configured);
        updateEnergyFlowLines(document.getElementById('flow-view'));

        const mobileFlowView = document.getElementById('flow-view');
        const pvFlow = updateEnergyFlowPvNodes(data, mobileFlowView); $('#f-val-home').html(formatWatts(h));
        const flowAggregates = updateEnergyFlowAggregates({pv: pvFlow.mainPvW, external_pv: pvFlow.externalPvW, home: h, wallbox: wb1Configured ? wallboxFlowPower(data, 'wb', wb) : 0, wallbox2: wb2Configured ? wallboxFlowPower(data, 'wb2', wb2) : 0, wp, hs: hsVal, climate, validity: consumptionValidity}, mobileFlowView);
        const yieldTag = $('#f-val-pv-yield');
        if (data.pv_today_kwh != null && data.pv_today_kwh > 0) yieldTag.text(data.pv_today_kwh.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' kWh').show();
        else yieldTag.hide();

        // WB Sessions
        if (wb1Configured && data.wb_session_kwh != null && (data.wb_session_kwh > 0 || data.wb_plug === true)) $('#f-val-wb-session').text(data.wb_session_kwh.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' kWh').show();
        else $('#f-val-wb-session').hide();

        if (wb2Configured && data.wb2_session_kwh != null && (data.wb2_session_kwh > 0 || data.wb2_plug === true || data.wb2_locked === true)) $('#f-val-wb2-session').text(data.wb2_session_kwh.toLocaleString('de-DE', {minimumFractionDigits: 2, maximumFractionDigits: 2}) + ' kWh').show();
        else $('#f-val-wb2-session').hide();

        updateVehicleWidgets(data);

        if (wb1Configured) $('#f-val-wb').html(wallboxObservationUnknown(data, 'wb') ? '--' : formatWatts(wb));
        if (wb2Configured) $('#f-val-wb2').html(wallboxObservationUnknown(data, 'wb2') ? '--' : formatWatts(wb2));
        $('#f-val-wp').html(heatpumpPowerText(data, wp)); $('#f-val-grid').html(formatWatts(grid));
        $('#f-val-hs').html(formatWatts(hsVal)); $('#f-val-climate').html(formatWatts(climate)); $('#f-val-bat').html(formatWatts(Math.abs(bat)));
        const hsTempNode = $('#f-val-hs-temp');
        if (hsTempNode.length) {
            if (data.elwa_water_temp_c != null) {
                let tempText = Number(data.elwa_water_temp_c).toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + '°C';
                if (data.elwa_target_temp_c != null) tempText += ' / ' + Number(data.elwa_target_temp_c).toLocaleString('de-DE', {minimumFractionDigits: 0, maximumFractionDigits: 1}) + '°C';
                hsTempNode.text(tempText).show();
            } else {
                hsTempNode.hide();
            }
        }

        const batStat = getBatStatus(bat, data.soc, data.notstrom_reserve);
        let resText = (data.notstrom_reserve && data.notstrom_reserve > 0) ? ` (R: ${data.notstrom_reserve.toFixed(0)}%)` : '';
        $('#f-lbl-soc').text((Number.isFinite(parseFloat(data.soc)) ? Math.round(data.soc) + '% SoC' : 'unbekannt') + resText);
        $('#f-node-bat .fa-icon').removeClass('fa-battery-full fa-battery-three-quarters fa-battery-half fa-battery-quarter fa-battery-empty').addClass(batStat.icon);

        let autarkieLive = calculateLiveAutarky(h, wallboxDisplayTotal(data), wp, grid, climate);
        if (document.getElementById('m-val-autarky-live')) $('#m-val-autarky-live').text((Number.isFinite(autarkieLive) ? autarkieLive.toFixed(0) + '%' : 'unbekannt'));
        if (data.autarky_day !== undefined) $('#m-val-autarky-day').text(Math.round(data.autarky_day) + '%');
        if (data.selfcon_day !== undefined) $('#m-val-selfcon-day').text(Math.round(data.selfcon_day) + '%');

        if (currentStatsDate === 'today' && data.stats) updateStatsUI(data, 'mobile');

        const setMobileWbNodeStyle = (selector, lineId, dotId, power, colorKey, fallbackColor) => {
            const color = !Number.isFinite(power) ? '#94a3b8' : (power < 0 ? getFlowColor('pv', '#ffc107') : getFlowColor(colorKey, fallbackColor));
            applyFlowSelectorColor(selector, color);
            $('#' + lineId + ', #' + dotId).attr('stroke', color);
        };
        if (wb1Configured) setMobileWbNodeStyle('.node-wb-1', 'flow-line-wb', 'flow-dot-wb', wallboxFlowPower(data, 'wb', wb), 'wallbox', '#2ecc71');
        if (wb2Configured) setMobileWbNodeStyle('.node-wb-2', 'flow-line-wb2', 'flow-dot-wb2', wallboxFlowPower(data, 'wb2', wb2), 'wallbox2', '#34d399');

        $('#f-node-bat').toggleClass('charging', bat > 0);
        $('#flow-line-bat, #flow-dot-bat').attr('stroke', batStat.hex);
        applyFlowSelectorColor('.node-bat', batStat.hex);

        const socPct = Math.round(parseFloat(data.soc));
        const batEl2 = document.getElementById('f-node-bat');
        if (batEl2) {
            batEl2.style.setProperty('--bat-fill', batStat.fill);
            batEl2.style.setProperty('--bat-soc', (Number.isFinite(socPct) ? socPct + '%' : '0%'));
            batEl2.style.setProperty('--bat-soc-top', (Number.isFinite(socPct) ? Math.min(100, socPct + 10) + '%' : '0%'));
        }
        if (data.wp_boost_active === true) { $('.node-wp').addClass('boost'); $('#flow-line-wp, #flow-dot-wp').attr('stroke', '#dc3545'); }
        else { $('.node-wp').removeClass('boost'); applyFlowSelectorColor('.node-wp', getFlowColor('heatpump', '#f97316')); $('#flow-line-wp, #flow-dot-wp').attr('stroke', getFlowColor('heatpump', '#f97316')); }
        const gridStat = getGridFlowStatus(grid);
        applyFlowSelectorColor('.node-grid', gridStat.hex);
        $('#flow-line-grid, #flow-dot-grid').attr('stroke', gridStat.hex);
        applyFlowSelectorColor('.node-climate', getFlowColor('climate', '#38bdf8'));
        $('#flow-line-climate, #flow-dot-climate').attr('stroke', getFlowColor('climate', '#38bdf8'));
        applyWallboxLockIndicator($('#f-wb-lock'), wallboxLockIndicatorState(data, 'wb', wb1Configured));
        applyWallboxLockIndicator($('#f-wb2-lock'), wallboxLockIndicatorState(data, 'wb2', wb2Configured));

        updateFarmFlow(data, mobileFlowView, updateFlow);
        updateFlow('flow-dot-pv', pvFlow.mainPvW, false); updateFlow('flow-dot-external-pv', pvFlow.externalPvW, false); updateFlow('flow-dot-home', h, false);
        updateFlow('flow-dot-generation', flowAggregates.generationW, false); updateFlow('flow-dot-consumption', flowAggregates.consumptionW, false);
        updateFlow('flow-dot-wb', wallboxFlowPower(data, 'wb', wb), wb < 0); updateFlow('flow-dot-wb2', wallboxFlowPower(data, 'wb2', wb2), wb2 < 0);
        updateFlow('flow-dot-wp', wp, false); updateFlow('flow-dot-hs', hsVal, false);
        updateFlow('flow-dot-climate', climate, false);
        updateFlow('flow-dot-grid', grid, grid < 0); updateFlow('flow-dot-bat', bat, bat > 0);
        updateEnergyFlowHoverCards(data, {pv: pvFlow.mainPvW, external_pv: pvFlow.externalPvW, home: h, grid, bat, wb, wb2, wp, hs: hsVal, climate});

        $('.node-pv').off('click.e3dcchart').on('click.e3dcchart', () => toggleDiagram('pv')); $('.node-bat').off('click.e3dcchart').on('click.e3dcchart', () => toggleDiagram('bat'));
        $('.node-grid').off('click.e3dcchart').on('click.e3dcchart', () => toggleDiagram('grid'));
        $('.node-wb-1').off('click.e3dcchart');
        if (wb1Configured) $('.node-wb-1').on('click.e3dcchart', (e) => { e.preventDefault(); e.stopPropagation(); toggleDiagram('wb'); });
        $('.node-wb-2').off('click.e3dcchart');
        if (wb2Configured) $('.node-wb-2').on('click.e3dcchart', (e) => { e.preventDefault(); e.stopPropagation(); toggleDiagram('wb2'); });
        $('.node-wp').off('click.e3dcchart').on('click.e3dcchart', () => toggleDiagram('wp'));
        $('.node-hs').off('click.e3dcchart').on('click.e3dcchart', () => toggleDiagram('hs'));
        $('.node-climate').off('click.e3dcchart').on('click.e3dcchart', () => toggleDiagram('climate'));
        $('#card-wb-wrapper').off('click.wbchart').toggle(wb1Configured);
        if (wb1Configured) {
            $('#card-wb-wrapper').on('click.wbchart', (e) => {
                if ($(e.target).closest('a,button,input,select,textarea,.badge,.btn').length) return;
                e.preventDefault();
                e.stopPropagation();
                toggleDiagram('wb');
            });
        }
        $('#card-wb2-wrapper').off('click.wbchart').toggle(wb2Configured);
        if (wb2Configured) {
            $('#card-wb2-wrapper').on('click.wbchart', (e) => {
                if ($(e.target).closest('a,button,input,select,textarea,.badge,.btn').length) return;
                e.preventDefault();
                e.stopPropagation();
                toggleDiagram('wb2');
            });
        }
        const pCard = document.getElementById('card-price'); if (pCard) pCard.onclick = () => toggleDiagram('price');

        const priceVal = document.getElementById('val-price');
        const priceCard = document.getElementById('card-price');
        const priceNum = Number(data.price_ct);
        if (priceVal) {
            function gmtToLocal(slot, ts) {
                const val = parseFloat(slot); if (isNaN(val) && !(ts > 0)) return '--:--';
                const gmtHour = Math.floor(val); const gmtMin = Math.round((val - gmtHour) * 60);
                const now = new Date(); const date = ts > 0 ? new Date(ts) : new Date(); if (!(ts > 0)) date.setUTCHours(gmtHour, gmtMin, 0, 0);
                let dayLabel = (date.getDate() !== now.getDate()) ? (ts > 0 && date < now ? 'gestern' : 'morgen') : 'heute';
                return dayLabel + ' ' + String(date.getHours()).padStart(2, '0') + ':' + String(date.getMinutes()).padStart(2, '0');
            }
            let minPrice = '--'; let minTime = '--:--'; let maxPrice = '--'; let maxTime = '--:--';
            if (typeof data.price_min_ct === 'number') minPrice = data.price_min_ct.toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            if (typeof data.price_max_ct === 'number') maxPrice = data.price_max_ct.toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

            let pMinVal = (data.price_min_ct !== undefined && data.price_min_ct !== null) ? Number(data.price_min_ct) : 0;
            let pMaxVal = (data.price_max_ct !== undefined && data.price_max_ct !== null) ? Number(data.price_max_ct) : 50;
            let isFlat = Math.abs(pMaxVal - pMinVal) < 0.1;
            if (priceCard) priceCard.style.display = 'block';

            minTime = gmtToLocal(data.price_min_slot, data.price_min_ts); maxTime = gmtToLocal(data.price_max_slot, data.price_max_ts);
            let prices = (data.prices && data.prices.length > 0) ? data.prices : (typeof PRICE_HISTORY !== 'undefined' ? PRICE_HISTORY : []);
            let startHour = typeof PRICE_START_HOUR !== 'undefined' ? PRICE_START_HOUR : 0;
            let interval = typeof PRICE_INTERVAL !== 'undefined' ? PRICE_INTERVAL : 1.0;
            if (typeof USE_STATIC_CHART !== 'undefined' && USE_STATIC_CHART) { prices = typeof PRICE_HISTORY !== 'undefined' ? PRICE_HISTORY : []; }
            else if (data.prices && data.prices.length > 0) {
                 if (data.price_start_hour !== undefined && data.price_start_hour !== null) startHour = data.price_start_hour;
                 if (data.price_interval !== undefined && data.price_interval !== null) interval = data.price_interval;
            }

            priceTendencyHtml = ''; let hourDiff = 0;
            if (isFlat) {
                priceTendencyHtml = '<i class="fas fa-tag text-info ms-2" style="font-size: 0.7em; vertical-align: middle;" title="Festpreis"></i>';
            } else if (prices && prices.length > 0) {
                const dNow = new Date(); const curGmtDec = dNow.getUTCHours() + (dNow.getUTCMinutes() / 60);
                hourDiff = curGmtDec - startHour; if (hourDiff < 0) hourDiff += 24;
                let idx = Math.floor(hourDiff / interval);
                if (prices[idx] !== undefined && prices[idx+1] !== undefined) {
                    const diff = prices[idx+1] - prices[idx];
                    const isExtreme = Math.abs(diff) > 5; const blinkClass = isExtreme ? ' blink-extreme' : '';
                    if (diff > 0.1) priceTendencyHtml = '<i class="fas fa-arrow-trend-up text-danger ms-2' + blinkClass + '" style="font-size: 0.7em; vertical-align: middle;" title="Preis steigend"></i>';
                    else if (diff < -0.1) priceTendencyHtml = '<i class="fas fa-arrow-trend-down text-success ms-2' + blinkClass + '" style="font-size: 0.7em; vertical-align: middle;" title="Preis fallend"></i>';
                    else priceTendencyHtml = '<i class="fas fa-arrow-right text-info ms-2" style="font-size: 0.7em; vertical-align: middle;" title="Preis stabil"></i>';
                }
            }

            // Bei gleichbleibendem Preis steht hier der Börsenpreis-Index
            let displayEcoScore = false;
            let ecoValueToDisplay = '--';
            if ((isFlat || data.price_source === 'static_v4') && data.boersenpreis_index !== undefined && data.boersenpreis_index !== null) {
                displayEcoScore = true;
                ecoValueToDisplay = Number(data.boersenpreis_index).toFixed(0);
            }

            const fPrice = document.getElementById('f-val-price');
            if (fPrice) {
                fPrice.style.display = 'block';
                if (displayEcoScore) {
                    fPrice.innerHTML = '<i class="fas fa-leaf text-success me-1"></i>' + ecoValueToDisplay;
                    fPrice.style.color = '#10b981';
                    fPrice.title = 'Börsenpreis-Index: 100 = niedrigster, 0 = höchster Börsenpreis der nächsten 48 Stunden';
                } else {
                    fPrice.innerText = (Number.isFinite(priceNum) ? priceNum.toLocaleString('de-DE', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) : '--') + ' ct';
                    fPrice.style.color = 'var(--text-body)';
                    if (isFlat) fPrice.style.color = 'var(--text-body)';
                    else if (data.price_level === 'cheap') fPrice.style.color = '#10b981';
                    else if (data.price_level === 'expensive') fPrice.style.color = '#f43f5e';
                    else fPrice.style.color = '#fbbf24';
                    fPrice.title = 'Aktueller Strompreis';
                }
            }

            if (priceVal) {
                if (displayEcoScore) {
                     priceVal.innerHTML = '<i class="fas fa-leaf text-success me-1 text-opacity-75"></i>' + ecoValueToDisplay + '<span class="unit ps-1"> Börsenpreis-Index</span>';
                } else {
                     priceVal.innerHTML = (Number.isFinite(priceNum) ? priceNum.toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '--') + '<span class="unit"> ct/kWh</span>' + priceTendencyHtml;
                }
            }
            const trendIconEl = document.getElementById('price-trend-icon');
            if (trendIconEl) trendIconEl.innerHTML = displayEcoScore ? '' : priceTendencyHtml;

            const minEl = document.getElementById('price-val-min'); const maxEl = document.getElementById('price-val-max');
            if (minEl) { minEl.style.display = isFlat ? 'none' : 'block'; minEl.innerHTML = '<span style="color:#10b981">' + minPrice + '<span class="unit" style="font-size:0.65em;margin-left:2px"> ct</span></span><br><span style="font-size:0.65em;color:#aaa;font-weight:normal">' + minTime + '</span>'; }
            if (maxEl) { maxEl.style.display = isFlat ? 'none' : 'block'; maxEl.innerHTML = '<span style="color:#f43f5e">' + maxPrice + '<span class="unit" style="font-size:0.65em;margin-left:2px"> ct</span></span><br><span style="font-size:0.65em;color:#aaa;font-weight:normal">' + maxTime + '</span>'; }

            const chart = document.getElementById('price-chart'); const line = document.getElementById('price-line'); const label = document.getElementById('price-time-label');
            const dayLine = document.getElementById('price-line-day'); const yesterdayLine = document.getElementById('price-line-yesterday');
            const dayOverlay = document.getElementById('price-overlay-tomorrow'); const dayLabel = document.getElementById('price-label-tomorrow'); const yesterdayLabel = document.getElementById('price-label-yesterday');

            if (isFlat) {
                if (chart) chart.style.display = 'none'; if (line) line.style.display = 'none'; if (label) label.style.display = 'none';
                if (dayLine) dayLine.style.display = 'none'; if (yesterdayLine) yesterdayLine.style.display = 'none';
                if (dayOverlay) dayOverlay.style.display = 'none'; if (dayLabel) dayLabel.style.display = 'none'; if (yesterdayLabel) yesterdayLabel.style.display = 'none';
            } else if (chart && prices && prices.length > 0) {
                if (chart) chart.style.display = 'block';
                const min = Math.min(...prices); const max = Math.max(...prices); const range = max - min || 1;
                let pathData = "M 0 100"; let minIndices = []; let maxIndices = [];
                for (let i = 0; i < prices.length; i++) {
                    if (Math.abs(prices[i] - min) < 0.001) minIndices.push(i); if (Math.abs(prices[i] - max) < 0.001) maxIndices.push(i);
                    const xStart = (i / prices.length) * 240; const xEnd = ((i + 1) / prices.length) * 240;
                    const y = 100 - ((prices[i] - min) / range * 60 + 5);
                    pathData += ` L ${xStart} ${y} H ${xEnd}`;
                    if (i < prices.length - 1) { const nextY = 100 - ((prices[i+1] - min) / range * 60 + 5); pathData += ` V ${nextY}`; }
                }
                pathData += " L 240 100 Z";
                let bars = ""; const slotW = 240 / prices.length; const getY = (p) => 100 - ((p - min) / range * 60 + 5);
                maxIndices.forEach(i => { bars += `<rect x="${i*slotW}" y="${getY(prices[i])}" width="${slotW}" height="${100-getY(prices[i])}" fill="#f43f5e" fill-opacity="0.4" />`; });
                minIndices.forEach(i => { bars += `<rect x="${i*slotW}" y="${getY(prices[i])}" width="${slotW}" height="${100-getY(prices[i])}" fill="#10b981" fill-opacity="0.7" />`; });

                const dNowPrice3 = new Date(); const xPosPercent = (hourDiff / (prices.length * interval)) * 100;
                chart.innerHTML = `<path d="${pathData}" fill="currentColor" fill-opacity="0.25" stroke="none" />` + bars;
                if (xPosPercent >= 0 && xPosPercent <= 100) {
                    line.style.left = xPosPercent + '%'; line.style.display = 'block'; label.style.left = xPosPercent + '%'; label.style.display = 'block';
                    label.innerText = dNowPrice3.getHours().toString().padStart(2, '0') + ':' + dNowPrice3.getMinutes().toString().padStart(2, '0');
                    if (xPosPercent > 85) label.style.transform = 'translateX(-100%)'; else if (xPosPercent < 15) label.style.transform = 'translateX(0%)'; else label.style.transform = 'translateX(-50%)';
                }
                if (dayLine) {
                    const totalHours = prices.length * interval;
                    const nowLocal = new Date(); const localHours = nowLocal.getHours() + (nowLocal.getMinutes() / 60);
                    let posToday = hourDiff - localHours; let posTomorrow = hourDiff + (24 - localHours);
                    const pctToday = (posToday / totalHours) * 100; const pctTomorrow = (posTomorrow / totalHours) * 100;
                    if (pctTomorrow > 0 && pctTomorrow < 100) { dayLine.style.left = pctTomorrow + '%'; dayLine.style.display = 'block'; if (dayOverlay) { dayOverlay.style.left = pctTomorrow + '%'; dayOverlay.style.display = 'block'; } }
                    else { dayLine.style.display = 'none'; if (dayOverlay) { if (pctTomorrow <= 0) { dayOverlay.style.left = '0%'; dayOverlay.style.display = 'block'; } else { dayOverlay.style.display = 'none'; } } }
                    if (dayLabel) dayLabel.style.display = (pctTomorrow < 100) ? 'block' : 'none';
                    if (pctToday > 0 && pctToday < 100) { yesterdayLine.style.left = pctToday + '%'; yesterdayLine.style.display = 'block'; }
                    else { yesterdayLine.style.display = 'none'; }
                    if (yesterdayLabel) yesterdayLabel.style.display = (pctToday > 0) ? 'block' : 'none';
                }
            }
            if (typeof updateLastUpdateDisplay === 'function') updateLastUpdateDisplay();

            if (isFlat) { priceVal.className = 'value text-body'; if (priceCard) { priceCard.style.background = 'var(--bg-card)'; priceCard.style.borderColor = 'var(--border-card)'; } }
            else if (priceNum < 10) { priceVal.className = 'value text-success price-ultra-cheap'; if (priceCard) { priceCard.style.background = 'rgba(16, 185, 129, 0.25)'; priceCard.style.borderColor = '#10b981'; } }
            else if (data.price_level === 'cheap') { priceVal.className = 'value text-success'; if (priceCard) { priceCard.style.background = 'rgba(16, 185, 129, 0.13)'; priceCard.style.borderColor = '#2d3748'; } }
            else if (data.price_level === 'expensive') { priceVal.className = 'value text-danger'; if (priceCard) { priceCard.style.background = 'rgba(244, 63, 94, 0.13)'; priceCard.style.borderColor = '#2d3748'; } }
            else { priceVal.className = 'value'; priceVal.style.color = '#fbbf24'; if (priceCard) { priceCard.style.background = 'rgba(251, 191, 36, 0.13)'; priceCard.style.borderColor = '#2d3748'; } }
        }

        const detailsEl = document.getElementById('diagramDetails');
        const diagContainer = document.getElementById('diagramContainer');
        if (detailsEl && diagContainer && diagContainer.style.display !== 'none' && (typeof CURRENT_VIEW !== 'undefined' && CURRENT_VIEW !== 'price')) {
            let content = '';
            if (CURRENT_VIEW === 'pv') { const pvBreakdownText = livePvBreakdownHtml(data); content = pvBreakdownText ? `Gesamt: ${flowPlainWatts(data.pv)} | ${pvBreakdownText}` : `Gesamt: ${flowPlainWatts(data.pv)}`; }
            else if (CURRENT_VIEW === 'grid') { const phaseText = liveGridPhaseLabeledText(data); content = phaseText ? `Netz: ${flowPlainWatts(data.grid)} (${phaseText})` : `Netz: ${flowPlainWatts(data.grid)}`; if (data.ac0_w !== undefined) { const wrTotal = (data.ac0_w || 0) + (data.ac1_w || 0) + (data.ac2_w || 0); content += `<br>WR: ${Math.round(wrTotal)}W (L1: ${livePhaseWattText(data.ac0_w)} | L2: ${livePhaseWattText(data.ac1_w)} | L3: ${livePhaseWattText(data.ac2_w)})`; } }
            else if (CURRENT_VIEW === 'wb') { if (data.wb_p1 !== undefined) content = `WB 1 L1: ${livePhaseWattText(data.wb_p1)}W | L2: ${livePhaseWattText(data.wb_p2)}W | L3: ${livePhaseWattText(data.wb_p3)}W`; }
            else if (CURRENT_VIEW === 'wb2') { if (data.wb2_p1 !== undefined) content = `WB 2 L1: ${livePhaseWattText(data.wb2_p1)}W | L2: ${livePhaseWattText(data.wb2_p2)}W | L3: ${livePhaseWattText(data.wb2_p3)}W`; }
            else if (CURRENT_VIEW === 'hs') { const hsActual = data.hs_power || 0; const hsReq = data.hs_requested_w || data.hs_target_w || 0; content = `Heizstab Ist: ${hsActual}W`; if (hsReq > 0 && Math.abs(hsReq - hsActual) > 20) content += ` | Anforderung: ${hsReq}W`; if (data.elwa_water_temp_c != null) content += ` | Wasser: ${Number(data.elwa_water_temp_c).toFixed(1)}°C`; if (data.elwa_status) content += ` | Status: ${data.elwa_status}`; }
            else if (CURRENT_VIEW === 'climate') { const climateActual = data.climate_power_valid === false ? "unbekannt" : (data.climate_power_w || data.climate || 0); content = `Klima: ${climateActual}W`; if (data.climate_daily_kwh != null) content += ` | Heute: ${Number(data.climate_daily_kwh).toFixed(3)} kWh`; if (data.climate_source) content += ` | Quelle: ${data.climate_source}`; if (data.climate_phase) content += ` | Phase: ${String(data.climate_phase).toUpperCase()}`; }
            else if (CURRENT_VIEW === 'wp') { content = heatpumpLiveDetails(data); }
            else if (CURRENT_VIEW === 'bat') { if (data.bat_v !== undefined) { content = `K1: ${data.bat_v}V | ${data.bat_a}A`; if (data.bat1_v && data.bat1_v > 0) content += ` &nbsp;&bull;&nbsp; K2: ${data.bat1_v}V | ${data.bat1_a}A`; } }
            if (content) { detailsEl.innerHTML = content; detailsEl.style.display = 'block'; } else { detailsEl.style.display = 'none'; }
        }
    } catch (err) { console.error("Mobile Data Processing Error:", err); }
}

// --- Grid Health Dashboard Logic ---
function showGridHealthModal() {
    const el = document.getElementById("gridHealthModal");
    if (!el) return;
    let m = bootstrap.Modal.getInstance(el);
    if (!m) m = new bootstrap.Modal(el);
    m.show();

    // Attempt an immediate render before next polling tick
    if (typeof getCurrentLiveData === 'function' && getCurrentLiveData()) {
        updateGridHealthUI(getCurrentLiveData());
    }
}

// Die Detailansichten der reinen Anzeigetypen (MQTT, OVUM) folgen dem vorhandenen Live-Polling.
function updateMqttHeatpumpDisplay(data) {
    if (!['7', '8'].includes(String(data.wp_type)) || !data.wp_mqtt) return;
    const units = {power_w:' W',electric_w:' W',heat_kw:' kW',ww_temp:' °C',ww_target_temp:' °C',flow_temp:' °C',return_temp:' °C',outside_temp:' °C'};
    for (const row of document.querySelectorAll('.mqtt-heatpump [data-mqtt-field]')) {
        const key = row.dataset.mqttField;
        const f = key === 'power_w' ? data.wp_mqtt.power : data.wp_mqtt.fields[key];
        if (!f) continue;
        const v = f.value;
        const text = v === null ? 'unbekannt' : (typeof v === 'boolean' ? (v ? 'Ein' : 'Aus') : (typeof v === 'number' ? v.toLocaleString('de-DE', {minimumFractionDigits:key === 'cop' ? 2 : 1,maximumFractionDigits:key === 'cop' ? 2 : 1}) : String(v)) + (f.unit ?? units[key] ?? ''));
        const parts = {'[data-mqtt-value]':text,'[data-mqtt-age]':f.age_s === null ? 'unbekannt' : `${Math.floor(f.age_s)} s`,
            '[data-mqtt-source]':(f.topic || 'MQTT: Heizleistung / elektrische Leistung') + (f.reason ? ' · ' + f.reason : '')};
        for (const [selector,value] of Object.entries(parts)) {
            const cell = row.querySelector(selector);
            if (cell) cell.textContent = value;
        }
    }
}

function heatpumpPowerText(data, watts) {
    if (data.wp_power_valid === false || data.wp === null) return 'unbekannt';
    return (data.wp_power_estimated === true ? 'ca. ' : '') + formatWatts(watts);
}

function heatpumpLiveDetails(data) {
    if (['7', '8'].includes(String(data.wp_type)) && data.wp_mqtt) {
        const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[c]));
        return Object.entries(data.wp_mqtt.fields || {}).map(([key, field]) => {
            const value = field.value === null ? 'unbekannt' : (typeof field.value === 'boolean' ? (field.value ? 'Ein' : 'Aus')
                : (field.unit !== undefined && typeof field.value === 'number' ? field.value.toLocaleString('de-DE', {maximumFractionDigits: 1}) + field.unit : field.value));
            const age = field.age_s === null ? 'unbekannt' : `${Math.floor(field.age_s)} s`;
            return `${escape(field.label || key)}: ${escape(value)} (${escape(age)}; ${escape(field.topic || field.source)}${field.reason ? '; ' + escape(field.reason) : ''})`;
        }).join(' | ');
    }
    let text = `WP-Leistung: ${heatpumpPowerText(data, data.wp)}`;
    for (const [label, key] of [['WW', 'wp_ww_temp'], ['RL', 'wp_rl_temp'], ['VL', 'wp_vl_temp'], ['Kältespeicher', 'wp_kaelte_temp']]) {
        const value = data[key];
        text += ` | ${label}: ${typeof value === 'number' && Number.isFinite(value) ? value.toFixed(1) + '°C' : 'unbekannt'}`;
    }
    return text;
}

function resolveGridFrequencyDisplay(data) {
    const candidates = [
        {
            reportedValid: data && data.grid_frequency_valid === true,
            value: data ? data.grid_frequency_hz : null,
            source: data ? data.grid_frequency_source : '',
            ageS: data ? data.grid_frequency_age_s : null
        },
        {
            reportedValid: data && data.pvi_frequency_valid === true,
            value: data ? data.pvi_frequency_hz : null,
            source: data ? data.pvi_frequency_source : '',
            ageS: null
        }
    ];
    const selected = candidates.find(candidate => (
        candidate.reportedValid
        && typeof candidate.value === 'number'
        && Number.isFinite(candidate.value)
        && candidate.value >= 45
        && candidate.value <= 55
    ));
    if (!selected) {
        return {
            valid: false,
            frequencyHz: null,
            source: '',
            ageS: null,
            badgeClass: 'bg-secondary',
            textClass: 'text-muted',
            iconClass: 'fa-circle-question',
            message: 'Keine bestätigten oder frischen Frequenzdaten verfügbar.'
        };
    }

    const frequencyHz = selected.value;
    const differenceHz = Math.abs(frequencyHz - 50.0);
    if (differenceHz < 0.05) {
        return {
            valid: true,
            frequencyHz,
            source: String(selected.source || ''),
            ageS: selected.ageS,
            badgeClass: 'bg-success',
            textClass: 'text-success',
            iconClass: 'fa-circle-check',
            message: 'Messwert liegt nahe 50 Hz.'
        };
    }
    if (differenceHz < 0.2) {
        return {
            valid: true,
            frequencyHz,
            source: String(selected.source || ''),
            ageS: selected.ageS,
            badgeClass: 'bg-info text-dark',
            textClass: 'text-info',
            iconClass: 'fa-circle-info',
            message: 'Messwert weicht leicht von 50 Hz ab.'
        };
    }
    return {
        valid: true,
        frequencyHz,
        source: String(selected.source || ''),
        ageS: selected.ageS,
        badgeClass: 'bg-warning text-dark',
        textClass: 'text-warning',
        iconClass: 'fa-triangle-exclamation',
        message: 'Messwert weicht deutlich von 50 Hz ab. Messquelle und Zeitstempel prüfen.'
    };
}

function updateGridHealthUI(data) {
    if (!data) return;

    // --- Netzfrequenz-Anzeige ---
    // Reine Messwertdarstellung: Aus einem einzelnen lokalen Frequenzwert
    // werden keine übergeordneten Netz- oder Systemzustände abgeleitet.
    const frequencyDisplay = resolveGridFrequencyDisplay(data);
    if (frequencyDisplay.valid) {
        const freq = frequencyDisplay.frequencyHz;
        const CENTER = 50.0;
        const RANGE  = 0.3;   // Skalenbreite: 49.7 bis 50.3 Hz
        // Marker-Position: 0%=links(49.7), 50%=mitte(50.0), 100%=rechts(50.3)
        const pct = Math.max(0, Math.min(100, ((freq - (CENTER - RANGE)) / (2 * RANGE)) * 100));
        $('#gh-freq-marker').show().css('left', pct + '%');

        const ageText = typeof frequencyDisplay.ageS === 'number'
            ? `, Alter ${frequencyDisplay.ageS.toFixed(1)} s`
            : '';
        $('#gh-freq-badge')
            .removeClass('bg-success bg-info bg-warning bg-danger text-dark')
            .addClass(frequencyDisplay.badgeClass);
        $('#gh-freq-badge')
            .text(freq.toFixed(2) + ' Hz')
            .attr(
                'title',
                frequencyDisplay.source
                    ? `Messquelle: ${frequencyDisplay.source}${ageText}`
                    : `Bestätigte Live-Messung${ageText}`
            );
        $('#gh-freq-text')
            .empty()
            .append(
                $('<span>')
                    .addClass(frequencyDisplay.textClass)
                    .append($('<i>').addClass(`fas ${frequencyDisplay.iconClass} me-1`))
                    .append(document.createTextNode(frequencyDisplay.message))
            );
    } else {
        $('#gh-freq-marker').hide();
        $('#gh-freq-badge')
            .text('-- Hz')
            .removeClass('bg-success bg-info bg-warning bg-danger text-dark')
            .addClass('bg-secondary')
            .attr('title', 'Keine bestätigte Live-Messung');
        $('#gh-freq-text').text(frequencyDisplay.message);
    }


    // Wirksamer Wert des Reglers; ein fehlender Wert bleibt unbekannt.
    const maxAmps = typeof GRID_MAX_AMPS !== 'undefined' && GRID_MAX_AMPS !== null
        && Number.isFinite(Number(GRID_MAX_AMPS)) && Number(GRID_MAX_AMPS) > 0 ? Number(GRID_MAX_AMPS) : null;
    const maxWattsPerPhase = maxAmps === null ? null : maxAmps * 230;
    const fuseSource = typeof GRID_MAX_AMPS_SOURCE !== 'undefined' ? GRID_MAX_AMPS_SOURCE : 'Quelle nicht gelesen';
    $('#gh-max-scale').text(maxAmps === null ? fuseSource : `Max: ${maxAmps} A · ${fuseSource}`);

    const alertEl = $('#gridHealthAlert');
    const iconEl = $('#gridHealthIcon');
    const titleEl = $('#gridHealthTitle');
    const textEl = $('#gridHealthText');

    alertEl.removeClass('alert-success alert-warning alert-danger bg-success bg-warning bg-danger text-white text-dark text-light border');
    iconEl.removeClass('fa-check-circle fa-exclamation-triangle fa-skull-crossbones text-success text-warning text-danger');

    const phaseValues = liveGridPhaseValues(data);
    if (!phaseValues) {
        $('#gh-l1-w, #gh-l2-w, #gh-l3-w').text('-- W');
        $('#gh-l1-a, #gh-l2-a, #gh-l3-a').text('-- A');
        $('#gh-l1-bar, #gh-l2-bar, #gh-l3-bar')
            .css('width', '0%')
            .removeClass('bg-info bg-success bg-warning bg-danger text-dark text-white')
            .addClass('bg-secondary');
        alertEl.addClass('alert-success bg-dark text-light border');
        iconEl.addClass('fa-check-circle text-success');
        titleEl.text('Netzpunkt OK');
        textEl.html('Die Gesamt-Netzleistung ist verfügbar.<br><span class="small text-muted">Optionale PM-Netzphasen werden von diesem E3DC/PM-Index nicht geliefert.</span>');
    } else {
        const [l1, l2, l3] = phaseValues;
        const absL1 = Math.abs(l1);
        const absL2 = Math.abs(l2);
        const absL3 = Math.abs(l3);

        const l1a = (absL1 / 230).toFixed(1);
        const l2a = (absL2 / 230).toFixed(1);
        const l3a = (absL3 / 230).toFixed(1);

        const l1pct = maxWattsPerPhase === null ? null : Math.min(100, Math.max(0, (absL1 / maxWattsPerPhase) * 100));
        const l2pct = maxWattsPerPhase === null ? null : Math.min(100, Math.max(0, (absL2 / maxWattsPerPhase) * 100));
        const l3pct = maxWattsPerPhase === null ? null : Math.min(100, Math.max(0, (absL3 / maxWattsPerPhase) * 100));

        $('#gh-l1-w').text(`${Math.round(l1)} W`);
        $('#gh-l2-w').text(`${Math.round(l2)} W`);
        $('#gh-l3-w').text(`${Math.round(l3)} W`);

        $('#gh-l1-a').text(`${l1a} A`);
        $('#gh-l2-a').text(`${l2a} A`);
        $('#gh-l3-a').text(`${l3a} A`);

        $('#gh-l1-bar').css('width', l1pct === null ? '0%' : `${l1pct}%`);
        $('#gh-l2-bar').css('width', l2pct === null ? '0%' : `${l2pct}%`);
        $('#gh-l3-bar').css('width', l3pct === null ? '0%' : `${l3pct}%`);

        const setBarColor = (id, pct, val) => {
            let bg = pct === null ? 'bg-secondary' : 'bg-info';
            if (pct > 95) bg = 'bg-danger';
            else if (pct > 80) bg = 'bg-warning text-dark';
            else if (pct !== null && val < -100) bg = 'bg-success';

            $(id).removeClass('bg-info bg-success bg-warning bg-danger bg-secondary text-dark text-white').addClass(bg);
        };

        setBarColor('#gh-l1-bar', l1pct, l1);
        setBarColor('#gh-l2-bar', l2pct, l2);
        setBarColor('#gh-l3-bar', l3pct, l3);

        // Schieflast-Kalkulation (Diff zwischen höchster am stärksten belasteter Phase vs geringster rel. Netzrichtung)
        // Einfache Version: Max |Phase| - Min |Phase|
        // Achtung: Wenn Phase 1 = -4000 (Einspeisung) und Phase 2 = +4000 (Bezug) -> echtes Delta ist 8000W! (Normgerecht).
        const phases = [l1, l2, l3];
        const maxP = Math.max(...phases);
        const minP = Math.min(...phases);
        const schief = Math.abs(maxP - minP);

        // > 4600W (4.6kVA) ist die deutsche Schieflastgrenze
        if (schief > 4600) {
            alertEl.addClass('alert-danger bg-danger text-white');
            iconEl.addClass('fa-exclamation-triangle');
            titleEl.text('Schieflast Warnung!');
            textEl.html(`Asymmetrie von <b>${Math.round(schief)} W</b> erkannt! (VDE-Normgrenze > 4.6 kW)`);
        } else if (schief > 3500) {
            alertEl.addClass('alert-warning bg-warning text-dark');
            iconEl.addClass('fa-exclamation-triangle');
            titleEl.text('Auslastung erhöht');
            textEl.html(`Zunehmende Asymmetrie (${Math.round(schief)} W) auf den Phasen.`);
        } else {
            alertEl.addClass('alert-success bg-dark text-light border');
            $('border').addClass('border-secondary');
            iconEl.addClass('fa-check-circle text-success');
            titleEl.text('Netzsymmetrie OK');
            textEl.html(`Die Phasen sind gut ausbalanciert.<br><span class="small text-muted">Max. Delta: ${Math.round(schief)} W</span>`);
        }
    }

    // Wallbox-Istmessung: Fehlende Einzelkanäle und Phasen bleiben unbekannt.
    const wbObservation = data.wb_observation;
    const wbPhaseValues = [data.wb_p1, data.wb_p2, data.wb_p3].map(value =>
        value === null || value === undefined
            || !Number.isFinite(Number(value)) ? null : Number(value));
    const wbActive = data.wb_charging === true || wbPhaseValues.some(value => value !== null && Math.abs(value) > 20)
        || (wallboxConfiguredFlag(data, 1) && wallboxObservationUnknown(data, 'wb'));
    if (wbActive) {
        $('#gh-wb-container').show();
        wbPhaseValues.forEach((value, index) => {
            $('#gh-wb-l' + (index + 1)).text(value === null ? '– W' : `${Math.round(value)} W`);
        });
        const phasesActive = wbObservation
            ? (data.wb_measurement?.sample_valid === true && [0, 1, 2, 3].includes(data.wb_phases) ? data.wb_phases : null)
            : (wbPhaseValues.every(value => value !== null)
                ? wbPhaseValues.filter(value => Math.abs(value) > 50).length : null);
        const mBadge = $('#gh-wb-mode');
        mBadge.text(phasesActive === null ? 'Phasen unbekannt' : `${phasesActive}p ${wbObservation?.phases_source === 'reported' ? 'gemeldet' : 'Laden'}`);
        if (phasesActive === 1) mBadge.removeClass('bg-success bg-primary').addClass('bg-warning text-dark');
        else mBadge.removeClass('bg-warning text-dark').addClass('bg-primary');
    } else {
        $('#gh-wb-container').hide();
    }
}

// ============================================================
// Ladekurven-Chart Modal
// ============================================================
let _storageCurveChartInstance = null;
let _directMarketingTrajectoryChartInstance = null;
let _storageCurveChartScriptLoading = false;
let _storageCurvePendingSocPoints = [];

function _fmtStoragePct(value) {
    return value !== undefined && value !== null && !isNaN(parseFloat(value))
        ? parseFloat(value).toFixed(1) + '%'
        : '--';
}

function _storageCurveInterp(curve, ts) {
    if (!Array.isArray(curve) || curve.length === 0) return null;
    if (ts <= curve[0].ts) return curve[0].soc;
    if (ts >= curve[curve.length - 1].ts) return curve[curve.length - 1].soc;
    for (let i = 0; i < curve.length - 1; i++) {
        if (ts >= curve[i].ts && ts <= curve[i + 1].ts) {
            const duration = Math.max(1, curve[i + 1].ts - curve[i].ts);
            const frac = (ts - curve[i].ts) / duration;
            return curve[i].soc + (curve[i + 1].soc - curve[i].soc) * frac;
        }
    }
    return null;
}

function storageCorridorNow(data = window._storageLiveData || {}) {
    const cached = window._storageLiveData || {};
    const status = Object.prototype.hasOwnProperty.call(data, 'storage_corridor_now')
        ? data.storage_corridor_now : cached.storage_corridor_now;
    const unknown = {mode: 'none', label: 'Kein Regelziel verfügbar', colorClass: 'text-muted',
        floor: null, ceiling: null, target: null, valid: false};
    const finite = value => typeof value === 'number' && Number.isFinite(value);
    // Serveralter und monotone Abrufdauer verwenden keine absolute Browseruhr.
    const elapsed = typeof performance !== 'undefined' && window._storageCorridorReceivedAt != null
        ? Math.max(0, (performance.now() - window._storageCorridorReceivedAt) / 1000) : 0;
    if (!status || !finite(status.age_s) || !finite(status.remaining_valid_s)
        || status.age_s < 0 || status.age_s + elapsed > 120 || status.remaining_valid_s < elapsed) return unknown;
    const regulation = status.regulation || {};
    const known = regulation.valid === true && regulation.source === 'storage_manager.final_output'
        && ['free', 'curve', 'hold', 'grid_charge', 'protection', 'limited'].includes(regulation.kind)
        && typeof regulation.label === 'string' && regulation.label.trim().length > 0
        && regulation.label.length <= 80 && !/[<>\x00-\x1f\x7f]/.test(regulation.label);
    // Die Bezeichnung kommt vom Speicher-Manager; hier wird nur angezeigt.
    const regulationLabel = known ? regulation.label : 'Regelart unbekannt';
    const description = regulation.description;
    if (known && status.reason !== 'manager_state_stale' && status.remaining_valid_s > elapsed
        && typeof description === 'string' && description.length > 0
        && description.length <= 400 && !/[<>\x00-\x1f\x7f]/.test(description)) {
        return {...unknown, label: description, colorClass: 'text-info'};
    }
    if (status.valid !== true || status.source !== 'storage_manager.adaptive_curve_context'
        || !finite(status.floor_soc) || !finite(status.ceiling_soc)
        || status.floor_soc < 0 || status.ceiling_soc > 100 || status.floor_soc > status.ceiling_soc) {
        return {...unknown, label: unknown.label + (known ? ' · ' + regulationLabel : '')};
    }
    const pct = value => (Math.round(value * 10) / 10).toLocaleString('de-DE', {maximumFractionDigits: 1});
    const result = {floor: status.floor_soc, ceiling: status.ceiling_soc, target: null, valid: true,
        colorClass: 'text-info', mode: 'inside_band', label: ''};
    if (status.relation === 'inside_band' && status.control_soc === null) {
        result.label = `Korridor ${pct(result.floor)}–${pct(result.ceiling)} %`;
    } else if (status.relation === 'below_floor' && finite(status.control_soc)
        && Math.abs(status.control_soc - result.floor) < 0.001) {
        result.mode = known && regulation.kind === 'curve' ? 'floor_catchup' : 'below_floor';
        result.target = result.mode === 'floor_catchup' ? status.control_soc : null;
        result.colorClass = 'text-success';
        result.label = result.target !== null ? `Regelziel ${pct(result.floor)} % (Unterkante)`
            : `Unterkante ${pct(result.floor)} %`;
    } else if (status.relation === 'above_ceiling' && finite(status.control_soc)
        && Math.abs(status.control_soc - result.ceiling) < 0.001) {
        result.mode = 'ceiling_hold'; result.target = regulation.kind === 'curve' ? status.control_soc : null;
        result.colorClass = 'text-warning';
        result.label = `Obergrenze ${pct(result.ceiling)} %`;
    } else return unknown;
    result.label += ' · ' + regulationLabel;
    const priceHold = status.price_hold_text;
    if (typeof priceHold === 'string' && priceHold.length <= 120 && !/[<>\x00-\x1f\x7f]/.test(priceHold)) {
        result.label += ' · ' + priceHold;
    }
    return result;
}

function _storageActiveCurveTarget(meta, socNow = null, ts = Date.now()) {
    return storageCorridorNow(window._storageLiveData || {}, ts);
}

function storageSimulationCurvePoints(curve) {
    const points = new Map();
    (Array.isArray(curve) ? curve : []).forEach(row => {
        if (!row || !Number.isFinite(row.ts) || !Number.isFinite(row.soc)) return;
        points.set(row.ts, {...row});
        if (Number.isFinite(row.soc_start) && Number.isFinite(row.soc_end)
            && Number.isFinite(row.simulation_start_ts) && Number.isFinite(row.end_ts)) {
            points.set(row.simulation_start_ts, {...row, ts: row.simulation_start_ts, soc: row.soc_start});
            points.set(row.end_ts, {...row, ts: row.end_ts, soc: row.soc_end});
        }
    });
    return Array.from(points.values()).sort((a, b) => a.ts - b.ts);
}

function _setStorageActiveTargetBadge(activeTarget) {
    const el = document.getElementById('sc-active-target');
    if (!el) return;
    el.textContent = activeTarget && activeTarget.label ? activeTarget.label : '--';
    el.classList.remove('text-success', 'text-warning', 'text-info', 'text-muted');
    el.classList.add((activeTarget && activeTarget.colorClass) || 'text-muted');
    el.title = activeTarget && activeTarget.mode === 'floor_catchup'
        ? 'Ist-SoC liegt unter der Zielkorridor-Unterkante; die aktuelle Ladung baut zuerst diese Unterkante auf.'
        : 'Aktiver Bezugspunkt der Speicherregelung im Ladekurvenbild.';
}

function _formatStorageReason(reason) {
    if (!reason) return 'Noch kein Reglerstatus vorhanden.';
    const text = String(reason);
    const field = name => {
        const m = text.match(new RegExp(name + '=([^|\\s]+)'));
        return m ? m[1].trim() : null;
    };
    const bracketPct = name => {
        const m = text.match(new RegExp('\\[' + name + '\\s+([0-9.,]+)%\\]'));
        return m ? m[1].replace('.', ',') + ' Prozentpunkte' : null;
    };
    const time = (text.match(/^\[([0-9:]+)\]/) || [])[1] || '--:--';
    const soc = field('SOC');
    const target = field('Ziel');
    const grid = field('Grid');
    const pv = field('PV');
    const state = text.includes('FREILAUF') ? 'Freilauf' : (text.split('] ')[1] || text).split('|')[0].trim();

    if (text.includes('AUTO-RUHE') || text.includes('TL_AUTO_QUIET')) {
        return `${time}: Auto-Ruhe aktiv. Die sichere Ladeleistung ist gerade zu klein oder der Netzpunkt ist zu unruhig. ` +
            `Der E3DC darf kurz autonom regeln; sobald genug PV-Reserve da ist, folgt der Speicher wieder der Ladekurve. ` +
            `Aktuell: SoC ${soc || '--'}, Ziel ${target || '--'}, PV ${pv || '--'}, Netz ${grid || '--'}.`;
    }

    if (text.includes('KURVEN-AUTO') || text.includes('PV-Einbruch') || text.includes('tl_curve_auto_relief')) {
        return `${time}: Kurven-Auto aktiv. Die PV-Leistung ist im Vergleich zur Prognose stark eingebrochen. ` +
            `E3DC-AUTO ist freigegeben; Wallbox-Entlastung und Kurven-Dump bleiben gesperrt. ` +
            `Aktuell: SoC ${soc || '--'}, Ziel ${target || '--'}, PV ${pv || '--'}, Netz ${grid || '--'}.`;
    }

    if (text.includes('AUTO-FREIGABE') || text.includes('TL_AUTO_RELEASE') || text.includes('TL-AUTO')) {
        return `${time}: Auto-Freigabe aktiv. Das Tagesziel ist laut Prognose nicht mehr sicher erreichbar oder heute kommt keine relevante PV mehr. ` +
            `E3DC-AUTO ist freigegeben, statt die Ladekurve zu erzwingen. ` +
            `Aktuell: SoC ${soc || '--'}, Ziel ${target || '--'}, PV ${pv || '--'}, Netz ${grid || '--'}.`;
    }

    if (text.includes('FREILAUF')) {
        const silent = text.includes('kein Senden');
        return `${time}: ${state}. Der Speicher liegt bei ${soc || '--'} und darf autonom arbeiten; ` +
            `${silent ? 'es wird kein neuer RSCP-Befehl gesendet.' : 'der E3DC ist freigegeben.'} ` +
            `Ziel ist ${target || '--'}, PV ${pv || '--'}, Netz ${grid || '--'}.`;
    }

    if (text.includes('WB-KURVENENTLASTUNG') || text.includes('WB-Kurvenentlastung') || text.includes('tl_brake_wb_relief_guard')) {
        return `${time}: WB-Kurvenentlastung aktiv. Der Speicher liegt oberhalb der Sollkurve und stützt die Wallbox ruhig am Netzpunkt.`;
    }

    if (text.includes('KURVEN-BREMSE') || text.includes('TL-BREMSE')) {
        return `${time}: Ladekurven-Bremse aktiv. Der Speicher ist oberhalb der Sollkurve, daher wird nicht weiter aktiv geladen, solange kein Abregelschutz greift.`;
    }

    if (text.includes('ABREGELSCHUTZ')) {
        const nowLag = bracketPct('Kurvennachlauf');
        const targetLag = bracketPct('Zielnachlauf') || bracketPct('TL-Zielnachlauf');
        let msg = `${time}: Abregelschutz aktiv. Der Speicher nimmt PV-Spitzen auf, damit weniger Ertrag an der Anlagen- oder WR-Grenze verloren geht.`;
        if (targetLag) {
            msg += ` Zielnachlauf: Der Speicher liegt ${targetLag} unter dem nächsten Zwischenziel, deshalb nutzt die Regelung zusätzlichen PV-Überschuss zum Aufholen.`;
        } else if (nowLag) {
            msg += ` Kurvennachlauf: Der Speicher liegt ${nowLag} unter der aktuellen Sollkurve, deshalb wird aktiv zur Kurve aufgeladen.`;
        }
        if (text.includes('[Rampe') || text.includes('[Hysterese]')) {
            msg += ' Rampe und Hysterese glätten den Sollwert, damit die Ladung ruhig bleibt.';
        }
        return msg;
    }

    if (text.includes('KURVEN-HALT') || text.includes('TL-IDLE')) {
        return `${time}: Kurven-Halt aktiv. Der Speicher liegt am nächsten Kurvenziel; es wird kein aktiver Laderahmen gesetzt, solange kein Abregelschutz oder Netzwächter eingreifen muss.`;
    }

    if (text.includes('KURVEN-HALTEWAECHTER')) {
        return `${time}: Kurven-Haltewächter aktiv. Kurzer Netzbezug wurde erkannt, daher darf der Speicher gegensteuern, statt starr im Halt zu bleiben.`;
    }

    if (text.includes('KURVEN-DUMP') || text.includes('TL-AUTODUMP')) {
        return `${time}: Kurven-Entladung aktiv. Der Speicher liegt deutlich oberhalb der Kurve und gibt kontrolliert Energie frei.`;
    }

    if (text.includes('PRE-DISCH')) {
        return `${time}: Pre-Dump aktiv. Der Speicher schafft vor der PV-Spitze gezielt Platz für späteren Ertrag.`;
    }

    return text;
}

function _renderStorageCurveExplanation(meta, reason) {
    const box = document.getElementById('sc-explain-box');
    if (!box) return;
    const dayLabel = meta.display_day_label || 'Heute';
    const target = _fmtStoragePct(meta.target_soc);
    const morning = _fmtStoragePct(meta.config_morning_soc ?? meta.morning_target);
    const predumpMin = _fmtStoragePct(meta.config_predump_min_soc ?? meta.predump_min_soc);
    const predumpEnabled = !(
        meta.predump_enabled === false ||
        meta.config_predump_enabled === false ||
        String(meta.predump_enabled ?? meta.config_predump_enabled ?? '1') === '0'
    );
    const headroomDischargeEnabled = !(
        meta.config_headroom_discharge_enabled === false ||
        meta.config_headroom_discharge_enabled === 0 ||
        String(meta.config_headroom_discharge_enabled ?? '1').toLowerCase() === 'false' ||
        String(meta.config_headroom_discharge_enabled ?? '1') === '0'
    );
    const curveMeta = meta.target_curve_meta || {};
    const wallboxTargetActive = curveMeta.wallbox_target_soc_active === true;
    const wallboxTargetSoc = wallboxTargetActive ? _fmtStoragePct(curveMeta.wallbox_target_soc) : '';
    const wallboxFloorActive = curveMeta.wallbox_floor_soc_active === true;
    const wallboxFloorSoc = wallboxFloorActive ? _fmtStoragePct(curveMeta.wallbox_floor_soc) : '';
    const weatherReserveActive = meta.weather_reserve_active === true || curveMeta.weather_reserve_active === true;
    const weatherReserveNeedWh = parseFloat(meta.weather_reserve_need_wh ?? curveMeta.weather_reserve_need_wh ?? 0) || 0;
    const weatherReserveNeedText = weatherReserveNeedWh > 0 ? `${(weatherReserveNeedWh / 1000).toFixed(1)} kWh` : '';
    const weatherReserveTarget = meta.planning_target_soc ?? curveMeta.planning_target_soc;
    const weatherBaseTarget = meta.target_soc ?? curveMeta.config_target_soc;
    const predumpDumpWh = parseFloat(meta.predump_dump_wh ?? curveMeta.predump_dump_wh ?? 0) || 0;
    const predumpKwh = `${(predumpDumpWh / 1000).toFixed(1)} kWh`;
    const predumpReason = String(meta.predump_reason ?? curveMeta.predump_reason ?? '').trim();
    const predumpCurveHold = predumpDumpWh <= 250
        && /(kurvenpuffer|adaptive ladekurve|pv-druckfenster|pre-dump-rechnung|abregeldruck)/i.test(predumpReason);
    const adaptiveFloorSoc = meta.adaptive_soc_floor ?? curveMeta.adaptive_soc_floor;
    const adaptiveCeilingSoc = meta.adaptive_soc_ceiling ?? curveMeta.adaptive_soc_ceiling;
    const adaptiveStorageClass = String(meta.adaptive_storage_class ?? curveMeta.adaptive_storage_class ?? '').trim();
    const adaptiveStorageKwh = parseFloat(meta.adaptive_storage_kwh ?? curveMeta.adaptive_storage_kwh ?? 0) || 0;
    const adaptiveComfortSoc = meta.adaptive_comfort_soc ?? curveMeta.adaptive_comfort_soc;
    const adaptiveComfortFloorSoc = meta.adaptive_comfort_floor_soc ?? curveMeta.adaptive_comfort_floor_soc;
    const adaptiveComfortActive = meta.adaptive_comfort_active === true || curveMeta.adaptive_comfort_active === true;
    const adaptiveComfortLimited = meta.adaptive_comfort_limited_by_headroom === true || curveMeta.adaptive_comfort_limited_by_headroom === true;
    const adaptiveHeadroomRequiredWh = parseFloat(meta.adaptive_headroom_required_wh ?? curveMeta.adaptive_headroom_required_wh ?? 0) || 0;
    const adaptiveHeadroomBufferWh = parseFloat(meta.adaptive_headroom_buffer_wh ?? curveMeta.adaptive_headroom_buffer_wh ?? 0) || 0;
    const curtailmentPressureWh = parseFloat(meta.curtailment_pressure_wh ?? curveMeta.curtailment_pressure_wh ?? 0) || 0;
    const adaptiveHeadroomOpenWh = Math.max(0, adaptiveHeadroomRequiredWh);
    const curtailmentUnavoidableWh = parseFloat(meta.curtailment_unavoidable_wh ?? curveMeta.curtailment_unavoidable_wh ?? meta.predump_unavoidable_clipping_wh ?? curveMeta.predump_unavoidable_clipping_wh ?? 0) || 0;
    const headroomReserveLivePvW = parseFloat(meta.headroom_reserve_live_pv_w ?? curveMeta.headroom_reserve_live_pv_w ?? 0) || 0;
    const headroomReserveForecastNowW = parseFloat(meta.headroom_reserve_forecast_now_w ?? curveMeta.headroom_reserve_forecast_now_w ?? 0) || 0;
    const headroomReserveForecastRatioRaw = parseFloat(meta.headroom_reserve_forecast_ratio ?? curveMeta.headroom_reserve_forecast_ratio ?? 0) || 0;
    const headroomReserveForecastRatio = headroomReserveForecastRatioRaw > 0
        ? headroomReserveForecastRatioRaw
        : (headroomReserveForecastNowW > 0 ? headroomReserveLivePvW / headroomReserveForecastNowW : 0);
    const headroomReserveSource = String(meta.headroom_reserve_source ?? curveMeta.headroom_reserve_source ?? '').trim();
    const forecastLooksLow = headroomReserveLivePvW >= 1200 && (
        (headroomReserveForecastNowW >= 100 && headroomReserveForecastRatio >= 1.6) ||
        (headroomReserveForecastNowW < 500 && headroomReserveSource.includes('live_cloud_edge'))
    );
    const headroomDischargeTodayWh = parseFloat(meta.headroom_discharge_today_wh ?? 0) || 0;
    const headroomDischargeLimitWh = parseFloat(meta.headroom_discharge_daily_limit_wh ?? 0) || 0;
    const headroomDischargeRemainingWh = parseFloat(meta.headroom_discharge_daily_remaining_wh ?? 0) || 0;
    const headroomDischargeCooldownRemainingS = parseFloat(meta.headroom_discharge_cooldown_remaining_s ?? 0) || 0;
    const headroomDischargeDailyBlocked = meta.headroom_discharge_daily_blocked === true;
    const headroomDischargeCooldownActive = meta.headroom_discharge_cooldown_active === true || headroomDischargeCooldownRemainingS > 0;
    const headroomDischargeBlockedReason = String(meta.headroom_discharge_blocked_reason ?? '').trim();
    const latestChargeStartTs = parseFloat(meta.latest_charge_start_ts ?? curveMeta.latest_charge_start_ts ?? 0) || 0;
    const eveningShortfallWh = parseFloat(meta.evening_shortfall_wh ?? curveMeta.evening_shortfall_wh ?? 0) || 0;
    const whKwh = wh => `${(Math.max(0, parseFloat(wh) || 0) / 1000).toFixed(1)} kWh`;
    const headroomSocRaw = parseFloat(window._storageControlSoc ?? window._storageLiveSoc ?? meta.control_soc ?? meta.soc ?? curveMeta.control_soc ?? NaN);
    const physicalHeadroomFreeWh = Number.isFinite(headroomSocRaw) && adaptiveStorageKwh > 0
        ? Math.max(0, (100 - headroomSocRaw) * adaptiveStorageKwh * 10)
        : 0;
    const physicalHeadroomText = physicalHeadroomFreeWh > 0
        ? ` Aktuell sind bis 100% etwa ${whKwh(physicalHeadroomFreeWh)} Akkuplatz frei. Dieser physische Platz ist eine Momentaufnahme; entscheidend ist, dass der benötigte Headroom bis zum PV-Druckfenster nicht vorher belegt wird.`
        : '';
    const headroomBufferText = adaptiveHeadroomBufferWh > 0
        ? ` In diesem Freihaltewert stecken ${whKwh(adaptiveHeadroomBufferWh)} Regelpuffer.`
        : '';
    const fmtPlanTs = ts => {
        const raw = parseFloat(ts || 0) || 0;
        if (raw <= 0) return '';
        return new Date(raw > 10000000000 ? raw : raw * 1000).toLocaleTimeString('de-DE', {hour:'2-digit', minute:'2-digit'});
    };
    const hardPredumpActive = meta.hard_predump_enabled === true || curveMeta.hard_predump_enabled === true;
    const predumpGridText = hardPredumpActive
        ? 'Beim Komfort-/Fixziel-Pre-Dump wird Netz-Dump nur genutzt, wenn Netz-Fallback (Komfort) aktiv ist.'
        : 'Beim Abregelschutz bleibt Netz-Dump ein begrenzter Fallback, wenn lokale Verbraucher nicht reichen.';
    const predumpPlanText = predumpDumpWh > 250
        ? `Speicherplatz-Bedarf laut Prognose: ${predumpKwh}. Das ist kein Garantiewert: aktiv entladen wird nur im Pre-Dump-Fenster und bevorzugt über erlaubte Verbraucher wie Wärmepumpe, Wallbox oder Heizstab. ${predumpGridText}`
        : (predumpCurveHold
            ? 'Aktives Vorab-Entladen läuft nicht; die Kurve hält den benötigten Platz.'
            : 'Heute ist kein aktives Vorab-Entladen eingeplant.');
    let headroomDischargeText = headroomDischargeEnabled
        ? 'Aktive Headroom-Entladung: eingeschaltet. Entlade-Impulse (DISCH) sind nur bei laufender PV, Exportreserve und SoC oberhalb der aktuellen Unterkante erlaubt.'
        : 'Aktive Headroom-Entladung: ausgeschaltet. Die Reserve wirkt nur über Ladegrenze und Kurve.';
    if (headroomDischargeEnabled && headroomDischargeLimitWh > 0) {
        headroomDischargeText += ` Heute genutzt: ${whKwh(headroomDischargeTodayWh)} von ${whKwh(headroomDischargeLimitWh)}.`;
        if (headroomDischargeDailyBlocked || headroomDischargeRemainingWh <= 0) {
            headroomDischargeText += ' Heute ist das Entlade-Limit erreicht.';
        } else {
            headroomDischargeText += ` Verbleibend: ${whKwh(headroomDischargeRemainingWh)}.`;
        }
    }
    if (headroomDischargeEnabled && headroomDischargeCooldownActive) {
        headroomDischargeText += ` Pause noch ${Math.ceil(headroomDischargeCooldownRemainingS / 60)} min.`;
    } else if (headroomDischargeEnabled && headroomDischargeBlockedReason === 'cooldown') {
        headroomDischargeText += ' Pause aktiv.';
    }
    const pvForecastWarningText = forecastLooksLow
        ? ` Plausibilitäts-Hinweis: Live-PV ${Math.round(headroomReserveLivePvW)} W liegt deutlich über Prognose jetzt ${Math.round(headroomReserveForecastNowW)} W${headroomReserveForecastRatio > 0 ? ` (Faktor ${headroomReserveForecastRatio.toFixed(1)})` : ''}. Prüfe Ausrichtung, kWp und Solcast-Site.`
        : '';
    let weatherReserveText = 'Heute kein Pre-Dump: schlechte Prognose. Energie bleibt im Speicher; die Regelung fährt die Schlechtwetter-Kurve.';
    if (weatherReserveNeedText) weatherReserveText += ` Erwartetes 48h-Defizit: ${weatherReserveNeedText}.`;
    if (weatherBaseTarget != null && weatherReserveTarget != null && Math.abs(parseFloat(weatherReserveTarget) - parseFloat(weatherBaseTarget)) > 0.2) {
        weatherReserveText += ` Speicherziel wird vorsorglich von ${parseFloat(weatherBaseTarget).toFixed(0)}% auf ${parseFloat(weatherReserveTarget).toFixed(0)}% angehoben.`;
    }
    const effectiveProjectionHidden = meta.clear_classical_curves === true;
    const canReachTarget = effectiveProjectionHidden
        ? null
        : !(meta.can_reach_target === false || meta.can_reach_target === 0 || meta.can_reach_target === '0');
    const targetReachState = String(meta.target_reach_state ?? curveMeta.target_reach_state ?? (canReachTarget ? 'reachable' : 'unreachable_auto'));
    const targetReachReason = String(meta.target_reach_reason ?? curveMeta.target_reach_reason ?? '').trim();
    const targetReachRecheckActive = !(
        meta.target_reach_recheck_active === false ||
        meta.target_reach_recheck_active === 0 ||
        meta.target_reach_recheck_active === '0'
    );
    const targetReachStatusOnly = !(
        meta.target_reach_status_only === false ||
        meta.target_reach_status_only === 0 ||
        meta.target_reach_status_only === '0'
    );
    const targetReachStableS = parseFloat(meta.target_reach_stable_s ?? curveMeta.target_reach_stable_s ?? NaN);
    const fmtDuration = seconds => {
        const raw = Math.max(0, parseFloat(seconds) || 0);
        if (raw < 60) return `${Math.round(raw)} s`;
        if (raw < 7200) return `${Math.round(raw / 60)} min`;
        return `${(raw / 3600).toFixed(1)} h`;
    };
    const targetReachStableText = Number.isFinite(targetReachStableS)
        ? ` Status seit ${fmtDuration(targetReachStableS)} stabil.`
        : '';
    const targetReachSurplusWh = parseFloat(meta.target_reach_surplus_wh ?? curveMeta.target_reach_surplus_wh ?? NaN);
    const targetReachRequiredWh = parseFloat(meta.target_reach_required_wh ?? curveMeta.target_reach_required_wh ?? NaN);
    const targetReachEnergyText = Number.isFinite(targetReachSurplusWh) && Number.isFinite(targetReachRequiredWh)
        ? ` Rest-PV ${whKwh(targetReachSurplusWh)}, Bedarf mit Reserve ${whKwh(targetReachRequiredWh)}.`
        : '';
    const simMaxSoc = _fmtStoragePct(meta.sim_max_soc_pct ?? meta.max_soc_pct);
    const reachableSoc = _fmtStoragePct(meta.max_reachable_soc ?? (canReachTarget ? meta.target_soc : meta.max_soc_pct));
    const startAnchorTs = meta.start_anchor_ts ?? curveMeta.start_anchor_ts ?? meta.ladestart_ts;
    const startAnchorTime = meta.start_anchor_t || curveMeta.start_anchor_t || fmtPlanTs(startAnchorTs);
    const startAnchorSoc = meta.start_anchor_soc ?? curveMeta.start_anchor_soc ?? meta.ladestart_soc;
    const q = meta.q_ratio !== undefined && meta.q_ratio !== null ? parseFloat(meta.q_ratio) : null;
    let qText = 'normaler Kurvenverlauf';
    if (q !== null && !isNaN(q)) {
        if (meta.has_target_curve === false) {
            qText = 'Vorschau: Die echte Morgenkurve wird beim nächsten Tagesplan eingefroren.';
        } else if (q > 3.0) {
            qText = 'späte Kurve: viel PV im Verhältnis zum Speicher, daher bleibt vormittags länger Platz frei.';
        } else if (q < 0.5) {
            qText = 'frühe Kurve: kaum Reservebedarf für eine späte PV-Spitze, daher steigt das Soll früher an.';
        } else {
            qText = 'ausgewogene Kurve: Speicherplatz wird gehalten, aber nicht unnötig lange blockiert.';
        }
    }
    const activeTarget = _storageActiveCurveTarget(meta, window._storageControlSoc ?? window._storageLiveSoc);
    const curveStatus = effectiveProjectionHidden
        ? 'Blaue Linie: Die klassische Sollkurve ist ausgeblendet. Eine vollständig belegte DV-SoC-Prognose bleibt als geplanter Verlauf sichtbar; der aktuelle Ausführungsstatus wird getrennt bewertet.'
        : (window._storageSollCurveSource === 'curve_anchors_fallback'
        ? 'Blaue Linie: Die Sollkurve wird aus den gültigen, eingefrorenen Kurvenankern rekonstruiert, weil die slotweise Zielprojektion in diesem Snapshot fehlt. Die Regelung selbst bleibt unverändert.'
        : (meta.has_target_curve === false
        ? 'Blaue Linie: Für diesen Tag liegt noch keine eingefrorene Sollkurve vor; angezeigt wird die Vorschau aus der Simulation.'
        : (targetReachState === 'unreachable_auto'
            ? 'Blaue Linie: geplante Ladekurve bis zum Tagesziel. Sie bleibt sichtbar, auch wenn das Tagesziel laut aktueller Prognose nicht erreichbar ist; die voraussichtliche Speicherladung zeigt separat, ob der SoC dieser Planung folgt.'
            : 'Blaue Linie: geplanter Tagespfad bis zum Freilauf-SoC. Sie ist kein harter Sekunden-Sollwert; die Regelung arbeitet mit Zielkorridor, Hysterese und ruhigem Nachladen. Liegt der Speicher unter der aktuellen Unterkante, wird zuerst in den Zielkorridor zurückgeladen.')));
    const hasAdaptiveBand = adaptiveFloorSoc != null && adaptiveCeilingSoc != null
        && !isNaN(parseFloat(adaptiveFloorSoc)) && !isNaN(parseFloat(adaptiveCeilingSoc));
    const latestChargeText = fmtPlanTs(latestChargeStartTs);
    const targetReachBaseText = targetReachReason || (canReachTarget
        ? 'Tagesziel erreichbar: Zielkurve aktiv. Die Prognose wird bei jedem Planlauf neu geprüft.'
        : 'Tagesziel aktuell nicht erreichbar: E3DC AUTO. Der E3DC nutzt realen PV-Überschuss autonom; Entladung bleibt geschützt. Die Prognose wird bei jedem Planlauf neu geprüft.');
    const targetReachServoText = targetReachStatusOnly
        ? ' Dieser Status schaltet nichts selbst; Rückkehr zur Kurve und AUTO-Freigabe bleiben beim zentralen Kurven-Servo.'
        : '';
    const targetReachRecheckText = targetReachRecheckActive
        ? ''
        : ' Achtung: laufende Prognose-Neubewertung ist nicht aktiv markiert.';
    const targetReachText = effectiveProjectionHidden
        ? (targetReachReason || 'Geplanter SoC-Verlauf und aktuelle Hardwarewirkung sind getrennte Angaben. Fehlende Wirkungsbestätigung macht eine gültige DV-Prognose nicht ungültig.')
        : targetReachState === 'unreachable_auto'
        ? `${targetReachBaseText} Restprognose bis ${reachableSoc}. Punktlandungs-Simulation: ${simMaxSoc}.${targetReachEnergyText}${targetReachStableText}${targetReachServoText}${targetReachRecheckText}`
        : `${targetReachBaseText} Fachlich erreichbar: ${reachableSoc}. Punktlandungs-Simulation: ${simMaxSoc}.${targetReachEnergyText}${targetReachStableText}${targetReachServoText}${targetReachRecheckText}`;

    const rows = [
        {icon:'fa-route', color:'#4dabf7', title:'Soll-Kurve', text: curveStatus},
        {
            icon:'fa-map-pin',
            color:'#38bdf8',
            title:'Startanker',
            text:`Startpunkt der heutigen Kurve: ${startAnchorTime || '--:--'} bei ${_fmtStoragePct(startAnchorSoc)}. Adaptive Unterkanten sind Diagnose-/Regelband, kein neuer Startanker; Unter- und Oberkanten verschieben diesen Startpunkt nicht.`
        },
        {icon:'fa-chart-line', color:'#a78bfa', title:'Prognose-SoC', text:'Lila Linie: erwarteter Speicherverlauf aus der Simulation. Bei künftigen Tagen kann sie eine Vorschau sein; die echte Sollkurve wird erst beim Tagesplan eingefroren.'},
        {icon:'fa-battery-half', color:'#51cf66', title:'Morgen-Puffer', text:`Eingestellte Startreserve: ${morning}. Liegt der Speicher morgens darunter, darf der E3DC autonom aufbauen.`},
        {
            icon:'fa-arrow-down-short-wide',
            color: predumpEnabled ? '#51cf66' : '#94a3b8',
            title: predumpEnabled && predumpCurveHold
                ? 'Pre-Dump/Kurvenpuffer'
                : (predumpEnabled ? 'Pre-Dump-Bedarf' : 'Pre-Dump aus'),
            text: predumpEnabled
                ? `Untergrenze für aktives Vorab-Entladen: ${predumpMin}. ${predumpPlanText} ${predumpReason || 'Kein aktiver Pre-Dump für diesen Plan.'}`
                : `Aktives Vorab-Entladen ist deaktiviert. Die Prognose nutzt ${predumpMin} nicht als Entladeziel und plant keinen Pre-Dump.`
        },
        {icon:'fa-sun', color: forecastLooksLow ? '#f59e0b' : '#ffc107', title:'PV-Prognose', text:`Gelbe Fläche: erwartete PV-Leistung für ${dayLabel}. Sehr kleine Dämmerungswerte unter 100 W werden im Diagramm ausgeblendet.${pvForecastWarningText}`},
        {icon:'fa-flag-checkered', color:'#22d3ee', title:effectiveProjectionHidden ? 'Wirksamer Speicherplan' : 'Tagesziel', text:effectiveProjectionHidden ? targetReachText : `Gewünschter Speicherstand zum Freilauf: ${target}. ${targetReachText}`},
        {icon:'fa-wave-square', color:'#38bdf8', title:'Kurvenform', text:qText}
    ];

    rows.unshift({
        icon:'fa-crosshairs', color:'#a78bfa', title:'Korridorlage jetzt', text:activeTarget.label
    });

    if (hasAdaptiveBand) {
        rows.splice(1, 0, {
            icon:'fa-layer-group',
            color:'#22c55e',
            title:'Zielkorridor',
            text:`Aktueller Regelkorridor: Unterkante ${_fmtStoragePct(adaptiveFloorSoc)} verhindert zu spätes Laden, Oberkante ${_fmtStoragePct(adaptiveCeilingSoc)} hält Platz für PV-Spitzen frei. Liegt der Ist-SoC darunter, wird zuerst in diesen Korridor zurückgeladen.`
        });
    }

    if (adaptiveStorageClass) {
        const isLargeStorage = adaptiveStorageClass === 'large';
        const comfortText = adaptiveComfortActive && adaptiveComfortFloorSoc != null
            ? (adaptiveComfortLimited
                ? `Komfortwunsch ${adaptiveComfortSoc != null ? _fmtStoragePct(adaptiveComfortSoc) : '--'}; wegen Headroom auf ${_fmtStoragePct(adaptiveComfortFloorSoc)} begrenzt.`
                : `Komfort-Unterkante ${_fmtStoragePct(adaptiveComfortFloorSoc)} aktiv.`)
            : (isLargeStorage
                ? 'Kein zusätzliches Komfortband aktiv, weil Headroom oder Kurve bereits vorgibt.'
                : 'Kleine Speicher folgen früher der Zielkurve, damit das Tagesziel nicht zu spät kommt.');
        rows.splice(hasAdaptiveBand ? 2 : 1, 0, {
            icon:'fa-battery-three-quarters',
            color: isLargeStorage ? '#22c55e' : '#f59e0b',
            title: isLargeStorage ? 'Großer Speicher' : 'Kleiner Speicher',
            text:`Kapazität ${adaptiveStorageKwh > 0 ? adaptiveStorageKwh.toFixed(1) + ' kWh' : '-- kWh'}. ${comfortText}`
        });
    }

    rows.splice(hasAdaptiveBand ? 2 : 1, 0, {
        icon:'fa-shield-halved',
        color:'#38bdf8',
        title:'Adaptiver Headroom',
        text:`Prognostizierter Abregeldruck ${whKwh(curtailmentPressureWh)} über den restlichen PV-Tag. Das ist das Risiko, nicht die Energie, die sofort freigemacht werden muss. Der Wert ist bereits nach Einspeiselimit und sicherem Grundverbrauch berechnet; kurzfristige Hausverbrauchs-Spitzen zählen nicht vollständig als sichere Senke. Aktuell sollen bis zum PV-Druckfenster etwa ${whKwh(adaptiveHeadroomOpenWh)} Speicherplatz nicht vorher belegt werden. Die adaptive Kurve hält den Zielkorridor dafür niedriger und begrenzt frühe Ladung.${headroomBufferText}${physicalHeadroomText} Wenn dieser Platz aktuell schon frei ist, muss die Regelung ihn vor allem erhalten; aktive Entladung ist nur eine begrenzte Zusatzmaßnahme, falls der SoC vor der PV-Spitze zu hoch liegt. ${headroomDischargeText} Nicht durch Speicher vermeidbarer Druck: ${whKwh(curtailmentUnavoidableWh)}.`
    });

    if (eveningShortfallWh > 0 || latestChargeStartTs > 0) {
        rows.splice(hasAdaptiveBand ? 3 : 2, 0, {
            icon:'fa-flag-checkered',
            color: eveningShortfallWh > 0 ? '#f59e0b' : '#22c55e',
            title: eveningShortfallWh > 0 ? 'Abendziel-Risiko' : 'Abendziel',
            text: eveningShortfallWh > 0
                ? `Dem Abendziel fehlen laut Restprognose ${whKwh(eveningShortfallWh)}. Spätester Ladestart: ${latestChargeText || 'jetzt'}.`
                : `Abendziel laut Restprognose erreichbar. Spätestens ab ${latestChargeText || '--'} müsste wieder geladen werden, falls bis dahin zu wenig Energie im Speicher ist.`
        });
    }

    if (wallboxTargetActive) {
        rows.splice(2, 0, {
            icon:'fa-charging-station',
            color:'#f59e0b',
            title:'WB-Rückfallziel',
            text:`Modus PV + Akku bis Untergrenze ist aktiv und das Tagesziel ist laut Restprognose nicht erreichbar. Die Kurve endet vorübergehend bei ${wallboxTargetSoc}, damit die Wallbox nur bis zur Hausakku-Reserve stützt. Netz bleibt aus.`
        });
    } else if (wallboxFloorActive) {
        rows.splice(2, 0, {
            icon:'fa-charging-station',
            color:'#f59e0b',
            title:'WB-Speicherboden',
            text:`Modus PV + Akku bis Untergrenze ist aktiv. Das Speicher-Tagesziel bleibt bei ${target}; die Wallbox-Stütze endet bei ${wallboxFloorSoc}. Netz bleibt aus.`
        });
    }

    if (weatherReserveActive) {
        rows.splice(3, 0, {
            icon:'fa-cloud-rain',
            color:'#f59e0b',
            title:'Pre-Dump pausiert',
            text: weatherReserveText
        });
    }

    const reasonText = String(reason || '');
    if (reasonText.includes('Zielnachlauf') || reasonText.includes('TL-Zielnachlauf') || reasonText.includes('Kurvennachlauf')) {
        rows.push({
            icon:'fa-arrow-up',
            color:'#f59e0b',
            title:'Zielnachlauf',
            text:'Wenn der Speicher hinter der Sollkurve oder dem nächsten Zwischenziel liegt, nutzt der Abregelschutz freien PV-Überschuss zum Aufholen.'
        });
    }

    const explanationOrder = {
        'PV-Prognose': 10,
        'Tagesziel': 20,
        'Morgen-Puffer': 30,
        'Startanker': 40,
        'Kurvenform': 50,
        'Soll-Kurve': 60,
        'Prognose-SoC': 70,
        'Großer Speicher': 80,
        'Kleiner Speicher': 80,
        'Zielkorridor': 90,
        'Aktives Regelziel': 100,
        'Adaptiver Headroom': 110,
        'Pre-Dump-Bedarf': 120,
        'Pre-Dump/Kurvenpuffer': 120,
        'Pre-Dump aus': 120,
        'Pre-Dump pausiert': 125,
        'WB-Rückfallziel': 130,
        'WB-Speicherboden': 130,
        'Abendziel-Risiko': 140,
        'Zielnachlauf': 160
    };
    const orderedRows = rows
        .map((row, index) => ({...row, _order: explanationOrder[row.title] ?? 900, _index: index}))
        .sort((a, b) => (a._order - b._order) || (a._index - b._index));

    box.innerHTML = orderedRows.map(r => `
        <div class="d-flex gap-2 align-items-start mb-2">
            <span class="d-inline-flex align-items-center justify-content-center rounded-circle flex-shrink-0" style="width:24px;height:24px;border:1px solid ${r.color};color:${r.color};background:${r.color}18;">
                <i class="fas ${r.icon}" style="font-size:0.72rem;"></i>
            </span>
            <span><span class="fw-bold" style="color:${r.color};">${r.title}</span> <span class="text-muted">- ${r.text}</span></span>
        </div>
    `).join('');

    const reasonEl = document.getElementById('sc-reason-text');
    if (reasonEl) reasonEl.textContent = _formatStorageReason(reason);
}

function storageCurveReachability(meta, simCurve) {
    const future = Number(meta.day_offset) > 0 || (meta.display_day_label || 'Heute') !== 'Heute';
    const start = Number(meta.display_day_start);
    const endDate = new Date(start);
    endDate.setDate(endDate.getDate() + 1);
    const end = endDate.getTime();
    const points = Array.isArray(simCurve) && Number.isFinite(start) && start > 0
        ? simCurve.filter(point => point && point.ts >= start && point.ts < end) : [];
    const valid = points.length > 0 && points.every((point, index) =>
        Number.isFinite(point.ts) && Number.isFinite(point.soc) && point.soc >= 0 && point.soc <= 100
        && (!index || (point.ts > points[index - 1].ts && point.ts - points[index - 1].ts <= 900000)));
    // Die Tagesreihe enthält Slotanfänge; der letzte Viertelstunden-Slot
    // endet am Folgetag. Teilprognosen ergeben kein Tagesmaximum.
    const complete = valid && (!future || (points[0].ts === start && points[points.length - 1].ts >= end - 900000));
    const forecastMax = complete ? Math.max(...points.map(point => point.soc)) : null;
    const rawMax = future ? forecastMax : (meta.max_reachable_soc ?? meta.max_soc_pct);
    const max = rawMax !== null && rawMax !== undefined && rawMax !== '' && Number.isFinite(Number(rawMax))
        ? Number(rawMax) : null;
    const target = meta.target_soc;
    const unreachable = forecastMax !== null && max !== null
        && ((target !== null && target !== undefined && target !== '' && Number.isFinite(Number(target))
            && Number(target) - max > 2) || (!future && meta.target_reach_state === 'unreachable_auto'));
    return {future, max, unreachable,
        label: unreachable ? `Soll-SoC (Tagesziel laut Prognose nicht erreichbar, höchstens ${max.toLocaleString('de-DE', {maximumFractionDigits: 1})} %)` : 'Soll-SoC'};
}

function showStorageCurveModal() {
    const el = document.getElementById('storageCurveModal');
    if (!el) return;
    let m = bootstrap.Modal.getInstance(el);
    if (!m) m = new bootstrap.Modal(el);
    m.show();

    // Meta-Infos befüllen
    const meta = window._storagePlanMeta || {};
    const curveMeta = meta.target_curve_meta || {};
    const currentSoc = currentLiveSocForChart();
    const standardChartWrap = document.getElementById('sc-standard-chart-wrap');
    const directMarketingChartWrap = document.getElementById('sc-direct-marketing-chart-wrap');
    // Auch bei vollständigem DV-Plan bleibt die Standard-Ladekurve mit ihrer
    // PV-Ertragskurve sichtbar. Nur ihre geplante SoC-Linie wird ausgetauscht.
    if (standardChartWrap) standardChartWrap.style.display = '';
    if (directMarketingChartWrap) directMarketingChartWrap.style.display = 'none';
    $('#sc-current-soc').text(currentSoc !== null ? `${currentSoc.toFixed(1)}%` : '--%');
    $('#sc-modal-day').text(meta.display_day_label || 'Heute');
    if (curveMeta.wallbox_target_soc_active) {
        $('#sc-target-soc').text(_fmtStoragePct(meta.target_soc) + ' / WB ' + _fmtStoragePct(curveMeta.wallbox_target_soc));
    } else if (curveMeta.wallbox_floor_soc_active) {
        $('#sc-target-soc').text(_fmtStoragePct(meta.target_soc) + ' / WB-Boden ' + _fmtStoragePct(curveMeta.wallbox_floor_soc));
    } else {
        $('#sc-target-soc').text(_fmtStoragePct(meta.target_soc));
    }
    _setStorageActiveTargetBadge(_storageActiveCurveTarget(meta, currentSoc));
    $('#sc-morning-target').text(_fmtStoragePct(meta.config_morning_soc ?? meta.morning_target));
    $('#sc-predump-min').text(_fmtStoragePct(meta.config_predump_min_soc ?? meta.predump_min_soc));
    const predumpDumpWh = parseFloat(meta.predump_dump_wh ?? curveMeta.predump_dump_wh ?? 0) || 0;
    $('#sc-predump-kwh').text(`${(predumpDumpWh / 1000).toFixed(1)} kWh`);
    $('#sc-predump-kwh').toggleClass('text-warning', predumpDumpWh > 250).toggleClass('text-info', predumpDumpWh <= 250);
    const pvForecastKwh = parseFloat(meta.pv_forecast_kwh ?? curveMeta.pv_forecast_kwh ?? 0) || 0;
    const curtailmentPressureWh = parseFloat(meta.curtailment_pressure_wh ?? curveMeta.curtailment_pressure_wh ?? 0) || 0;
    const adaptiveHeadroomRequiredWh = parseFloat(meta.adaptive_headroom_required_wh ?? curveMeta.adaptive_headroom_required_wh ?? 0) || 0;
    const eveningShortfallWh = parseFloat(meta.evening_shortfall_wh ?? curveMeta.evening_shortfall_wh ?? 0) || 0;
    $('#sc-pv-forecast-kwh').text(pvForecastKwh > 0 ? `${pvForecastKwh.toFixed(1)} kWh` : '-- kWh');
    $('#sc-curtailment-kwh').text(`${(curtailmentPressureWh / 1000).toFixed(1)} kWh`);
    $('#sc-curtailment-kwh').toggleClass('text-warning', curtailmentPressureWh > 250).toggleClass('text-info', curtailmentPressureWh <= 250);
    $('#sc-headroom-kwh').text(`freihalten ${(adaptiveHeadroomRequiredWh / 1000).toFixed(1)} kWh / Druck ${(curtailmentPressureWh / 1000).toFixed(1)} kWh`);
    $('#sc-headroom-kwh').toggleClass('text-warning', adaptiveHeadroomRequiredWh > 250).toggleClass('text-info', adaptiveHeadroomRequiredWh <= 250);
    $('#sc-evening-risk').text(eveningShortfallWh > 0 ? `+${(eveningShortfallWh / 1000).toFixed(1)} kWh` : 'OK');
    $('#sc-evening-risk').toggleClass('text-warning', eveningShortfallWh > 0).toggleClass('text-success', eveningShortfallWh <= 0);
    const intermediateAnchors = Array.isArray(curveMeta.intermediate_anchors)
        ? curveMeta.intermediate_anchors
        : (curveMeta.noon_anchor_active ? [{soc: curveMeta.noon_anchor_soc, t: curveMeta.noon_anchor_t}] : []);
    if (intermediateAnchors.length) {
        $('#sc-noon-target').text(intermediateAnchors.map((anchor, idx) => {
            const soc = parseFloat(anchor.soc);
            const label = anchor.label || ('Z' + (idx + 1));
            return label + ' ' + (Number.isFinite(soc) ? soc.toFixed(1) + '%' : '--%') + ' @ ' + (anchor.t || '--:--');
        }).join(' · '));
        $('#sc-noon-wrap').show();
    } else {
        $('#sc-noon-wrap').hide();
    }
    const reachability = storageCurveReachability(meta, window._storageSimCurve || []);
    const modalReachableSoc = reachability.future && reachability.max === null ? '--' : _fmtStoragePct(reachability.max);
    const modalSimSoc = _fmtStoragePct(meta.sim_max_soc_pct ?? meta.max_soc_pct);
    $('#sc-max-soc').text(reachability.future || modalReachableSoc === modalSimSoc ? modalReachableSoc : `${modalReachableSoc} / Sim ${modalSimSoc}`)
        .toggleClass('text-warning', reachability.unreachable);
    if (meta.q_ratio !== undefined && meta.q_ratio !== null) {
        const q = parseFloat(meta.q_ratio);
        $('#sc-qratio').text(q.toFixed(2));
        $('#sc-qratio-wrap').css('color', q > 3.0 ? '#ffc107' : (q > 1.5 ? '#4dabf7' : '#51cf66'));
    }
    if (meta.ts) {
        const d = new Date(meta.ts * 1000);
        $('#sc-plan-ts').text(d.toLocaleTimeString('de-DE', {hour:'2-digit', minute:'2-digit'}) + ' Uhr');
    }
    _renderStorageCurveExplanation(meta, window._storageReason || '');
    renderDirectMarketingCurveSection(window._storageLiveData || null);

    const displayStart = meta.display_day_start ? parseInt(meta.display_day_start, 10) : null;
    const today0 = displayStart ? new Date(displayStart) : new Date();
    today0.setHours(0,0,0,0);

    if (_directMarketingTrajectoryChartInstance) {
        _directMarketingTrajectoryChartInstance.destroy();
        _directMarketingTrajectoryChartInstance = null;
    }

    const renderModalChart = () => _renderStorageCurveChart([]);
    $(el).one('shown.bs.modal', renderModalChart);
    renderModalChart();
    setTimeout(renderModalChart, 150);

    // Historische IST-SoC-Linie für die Standard-Ladekurve nachladen
    const historyUrl = 'get_live_json.php?storage_curve_history=1&day_start_ms='
        + encodeURIComponent(today0.getTime());
    $.getJSON(historyUrl, function(historyData) {
        const socPoints = Array.isArray(historyData && historyData.points)
            ? historyData.points
                .map(point => ({
                    ts: parseInt(point.ts, 10),
                    soc: parseFloat(point.soc),
                }))
                .filter(point => Number.isFinite(point.ts) && Number.isFinite(point.soc))
                .sort((a, b) => a.ts - b.ts)
            : [];
        _renderStorageCurveChart(socPoints);
    }).fail(function() {
        _renderStorageCurveChart([]);
    });


}

const STORAGE_CURVE_READOUT_HINT = 'Für die Werte eines Zeitpunkts den Zeiger auf das Diagramm führen oder darauf tippen.';

function renderStorageCurveReadout(tooltip) {
    const box = document.getElementById('storageCurveReadout');
    if (!box) return;
    box.replaceChildren();
    const rows = !tooltip || tooltip.opacity === 0 ? [] : (tooltip.body || [])
        .map((row, index) => ({lines: (row.lines || []).filter(Boolean), color: tooltip.labelColors?.[index]}))
        .filter(row => row.lines.length);
    if (!rows.length) {
        const hint = document.createElement('div');
        hint.className = 'text-muted';
        hint.textContent = STORAGE_CURVE_READOUT_HINT;
        box.appendChild(hint);
        return;
    }
    const title = document.createElement('div');
    title.className = 'fw-bold mb-1';
    title.textContent = (tooltip.title || []).join(' ');
    box.appendChild(title);
    const grid = document.createElement('div');
    grid.style.cssText = 'display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:2px 16px;';
    rows.forEach(row => {
        const item = document.createElement('div');
        item.style.cssText = 'display:flex; gap:6px; align-items:baseline;';
        const chip = document.createElement('span');
        chip.style.cssText = 'flex:0 0 10px; height:10px; border-radius:2px;';
        chip.style.backgroundColor = row.color?.borderColor || row.color?.backgroundColor || 'transparent';
        const text = document.createElement('span');
        row.lines.forEach((line, index) => {
            if (index) text.appendChild(document.createElement('br'));
            text.appendChild(document.createTextNode(line));
        });
        item.append(chip, text);
        grid.appendChild(item);
    });
    box.appendChild(grid);
}

// Das offene Fenster baut das Diagramm alle paar Sekunden neu auf. Solange jemand Werte liest, wartet es damit.
const STORAGE_CURVE_READ_HOLD_MS = 30000;
let _storageCurveReadUntil = 0;

function _renderStorageCurveChart(socPoints) {
    const canvas = document.getElementById('storageCurveChart');
    if (!canvas) return;
    _storageCurvePendingSocPoints = Array.isArray(socPoints) ? socPoints : [];
    if (!canvas.$readHold) {
        canvas.$readHold = true;
        ['mousemove', 'touchstart', 'touchmove'].forEach(name => canvas.addEventListener?.(name, () => {
            _storageCurveReadUntil = Date.now() + STORAGE_CURVE_READ_HOLD_MS;
        }, {passive: true}));
        canvas.addEventListener?.('mouseleave', () => { _storageCurveReadUntil = 0; });
    }

    // Chart.js aus dem lokal mitgelieferten, lizenzierten Vendor-Bundle laden.
    function doRender() {
        if (_storageCurveChartInstance && Date.now() < _storageCurveReadUntil) return;
        const currentSocPoints = _storageCurvePendingSocPoints;
        if (_storageCurveChartInstance) {
            if (_storageCurveChartInstance.$marketExpiryTimer) clearTimeout(_storageCurveChartInstance.$marketExpiryTimer);
            _storageCurveChartInstance.destroy();
            _storageCurveChartInstance = null;
        }

        const isDark = document.documentElement.getAttribute('data-bs-theme') === 'dark';
        const gridColor = isDark ? 'rgba(255,255,255,0.08)' : 'rgba(0,0,0,0.07)';
        const tickColor = isDark ? '#adb5bd' : '#6c757d';

        const sollCurve = window._storageSollCurve || [];
        const minCurve = window._storageSocMinCurve || [];
        const ceilingCurve = window._storageSocCeilingCurve || [];
        const simCurve  = window._storageSimCurve  || [];
        const curveAnchors = window._storageCurveAnchors || [];
        const meta = window._storagePlanMeta || {};
        const nowMs = Date.now();

        // Gemeinsame Zeitachse: Wir erzeugen ein festes 15-Minuten Raster für den ganzen Tag (00:00 - 24:00),
        // damit das Diagramm immer die volle Breite einnimmt und nicht gestaucht wird.
        const displayStart = meta.display_day_start ? parseInt(meta.display_day_start, 10) : null;
        const today0 = displayStart ? new Date(displayStart) : new Date();
        today0.setHours(0,0,0,0);
        const fixedGrid = [];
        for (let m = 0; m <= 24 * 60; m += 15) {
            fixedGrid.push(today0.getTime() + m * 60000);
        }

        // Wir verwenden *ausschließlich* das feste 15-Minuten-Raster für die X-Achse!
        // Das verhindert, dass hochfrequente Daten (z.B. jede Minute ein Live-Wert)
        // die kategoriale X-Achse verzerren und den restlichen Tag zusammenquetschen.
        const sortedTs = Array.from(new Set([
            ...fixedGrid,
            ...simCurve.map(point => point.ts).filter(ts => ts >= fixedGrid[0] && ts <= fixedGrid[fixedGrid.length - 1]),
            ...(nowMs >= fixedGrid[0] && nowMs <= fixedGrid[fixedGrid.length - 1] ? [nowMs] : [])
        ])).sort((a, b) => a - b);
        const timeContext = buildCompactChartTimeContext(sortedTs, [], gridColor, tickColor, isDark, 7);

        // Hilfsfunktion: Interpoliere Wert bei gegebenem Timestamp
        const interp = (curve, ts) => {
            return _storageCurveInterp(curve, ts);
        };

        // Für IST-SoC nur Punkte von heute
        const interpIST = ts => {
            if (currentSocPoints.length === 0) return null;
            if (ts < currentSocPoints[0].ts || ts > currentSocPoints[currentSocPoints.length-1].ts) return null;
            return interp(currentSocPoints, ts);
        };

        // PV-Prognose aus simCurve (pv_w)
        const interpPV = ts => {
            if (simCurve.length === 0) return null;
            if (ts < simCurve[0].ts || ts > simCurve[simCurve.length-1].ts) return null;
            // Nächster Wert
            for (let i = 0; i < simCurve.length-1; i++) {
                if (ts >= simCurve[i].ts && ts <= simCurve[i+1].ts) {
                    const frac = (ts - simCurve[i].ts) / (simCurve[i+1].ts - simCurve[i].ts);
                    const watts = simCurve[i].pv_w + (simCurve[i+1].pv_w - simCurve[i].pv_w) * frac;
                    return watts >= 100 ? watts / 1000 : null; // kW, Dämmerungs-Restwerte ausblenden
                }
            }
            return null;
        };

        const interpSimSoc = ts => {
            if (simCurve.length === 0) return null;
            if (ts < simCurve[0].ts || ts > simCurve[simCurve.length-1].ts) return null;
            return interp(simCurve, ts);
        };

        const rawSollData = sortedTs.map(ts => interp(sollCurve, ts));
        const minData = sortedTs.map(ts => interp(minCurve, ts));
        const ceilingData = sortedTs.map(ts => interp(ceilingCurve, ts));
        const istData  = sortedTs.map(ts => interpIST(ts));
        const pvData   = sortedTs.map(ts => interpPV(ts));
        const sollData = rawSollData;
        const simSocData = sortedTs.map(ts => interpSimSoc(ts));
        const reachability = storageCurveReachability(meta, simCurve);
        const liveSoc = currentLiveSocForChart();
        // Die Historie bleibt eine eigene IST-Linie. Sie darf keinen alten
        // Punkt als scheinbar aktuellen Messwert oder aktiven Zielanker ausgeben.
        const chartLiveSoc = liveSoc;
        const activeTarget = _storageActiveCurveTarget(meta, chartLiveSoc, nowMs);
        _setStorageActiveTargetBadge(activeTarget);
        const activeFloorData = activeTarget.mode === 'floor_catchup'
            ? sortedTs.map(ts => ts >= nowMs - 8 * 60000 ? interp(minCurve, ts) : null)
            : sortedTs.map(() => null);
        const intermediateCurveAnchors = curveAnchors.filter(a => a && (a.kind === 'noon' || a.kind === 'intermediate'));
        const intermediateData = sortedTs.map(ts => {
            const anchor = intermediateCurveAnchors.find(a => Math.abs(ts - a.ts) <= 8 * 60000);
            return anchor ? parseFloat(anchor.soc) : null;
        });

        // Direktvermarktungs-Aktionsbänder für den heutigen Tag
        const dvView = directMarketingTrajectoryViewModel(window._storageLiveData || {});
        const dvSlots = Array.isArray(dvView.slots) ? dvView.slots : [];
        const interpDvKw = (actionType, ts) => {
            const slot = dvSlots.find(s => ts >= s.startTs && ts < s.endTs);
            if (!slot) return null;
            if (actionType === 'pv_store' && (slot.action === 'PV_STORE' || slot.action === 'DV_CURVE_CHARGE')) {
                return slot.plannedW && slot.plannedW > 0 ? slot.plannedW / 1000 : null;
            }
            if (actionType === 'export' && slot.action === 'ECONOMIC_EXPORT') {
                return slot.plannedW && slot.plannedW > 0 ? slot.plannedW / 1000 : null;
            }
            return null;
        };
        const interpHeadroomProjection = ts => {
            const slot = dvSlots.find(s => ts >= s.startTs && ts < s.endTs);
            if (!slot || slot.plannedRole !== 'projection' || slot.action !== 'HEADROOM_EXPORT') return null;
            return Number.isFinite(slot.projectedW) && slot.projectedW >= 0 ? slot.projectedW / 1000 : null;
        };
        const interpDvHold = ts => {
            const slot = dvSlots.find(s => ts >= s.startTs && ts < s.endTs);
            if (!slot) return null;
            if (slot.action === 'CHARGE_BLOCK_WAIT') return 1;
            return null;
        };
        const dvPvStoreData = sortedTs.map(ts => interpDvKw('pv_store', ts));
        const dvExportData = sortedTs.map(ts => interpDvKw('export', ts));
        const dvHeadroomProjectionData = sortedTs.map(ts => interpHeadroomProjection(ts));
        const dvHoldData = sortedTs.map(ts => interpDvHold(ts));
        const directMarketingSoc = directMarketingSocProjectionForTimestamps(dvView, sortedTs);
        const useDirectMarketingSoc = dvView.active === true;

        const nowInRange = nowMs >= sortedTs[0] && nowMs <= sortedTs[sortedTs.length - 1];
        const currentSocData = nowInRange && chartLiveSoc !== null
            ? [{x: nowMs, y: chartLiveSoc}] : [];
        const corridorNowData = !nowInRange || !activeTarget.valid ? []
            : activeTarget.target !== null ? [{x: nowMs, y: activeTarget.target}]
            : [{x: nowMs, y: activeTarget.floor}, {x: nowMs, y: activeTarget.ceiling}];

        const chartConfig = {
            type: 'line',
            data: {
                labels: timeContext.labels,
                datasets: [
                    {
                        label: reachability.label,
                        data: sollData,
                        borderColor: reachability.unreachable ? 'rgba(77,171,247,0.65)' : '#4dabf7',
                        backgroundColor: 'rgba(77,171,247,0.1)',
                        borderWidth: 2.5,
                        borderDash: [6, 3],
                        pointRadius: 0,
                        tension: 0.3,
                        fill: false,
                        yAxisID: 'ySoc',
                    },
                    {
                        label: 'Aktives Regelziel',
                        data: activeFloorData,
                        borderColor: '#22c55e',
                        backgroundColor: 'rgba(34,197,94,0.16)',
                        borderWidth: 3.2,
                        borderDash: [],
                        pointRadius: 0,
                        tension: 0.18,
                        fill: false,
                        yAxisID: 'ySoc',
                    },
                    {
                        label: 'Unterkante',
                        data: minData,
                        borderColor: '#22c55e',
                        backgroundColor: 'rgba(34,197,94,0.08)',
                        borderWidth: 2,
                        borderDash: [2, 4],
                        pointRadius: 0,
                        tension: 0.25,
                        fill: false,
                        yAxisID: 'ySoc',
                    },
                    {
                        label: 'Oberkante',
                        data: ceilingData,
                        borderColor: '#f97316',
                        backgroundColor: 'rgba(249,115,22,0.08)',
                        borderWidth: 2,
                        borderDash: [8, 4],
                        pointRadius: 0,
                        tension: 0.25,
                        fill: false,
                        yAxisID: 'ySoc',
                    },
                    {
                        label: useDirectMarketingSoc ? 'DV-SoC-Prognose' : 'Standard-SoC-Prognose',
                        data: useDirectMarketingSoc ? (directMarketingSoc || sortedTs.map(() => null)) : simSocData,
                        borderColor: useDirectMarketingSoc ? '#8b5cf6' : '#a78bfa',
                        backgroundColor: useDirectMarketingSoc
                            ? 'rgba(139,92,246,0.08)'
                            : 'rgba(167,139,250,0.08)',
                        borderWidth: useDirectMarketingSoc ? 2.5 : 2,
                        borderDash: useDirectMarketingSoc ? [] : [3, 3],
                        pointRadius: 0,
                        tension: useDirectMarketingSoc ? 0 : 0.25,
                        stepped: false,
                        spanGaps: false,
                        fill: false,
                        hidden: false,
                        yAxisID: 'ySoc',
                    },
                    ...(chartLiveSoc !== null && nowInRange ? [{
                        label: 'Aktueller SoC (Messwert)',
                        data: currentSocData,
                        showLine: false,
                        borderColor: '#22c55e',
                        backgroundColor: '#22c55e',
                        pointRadius: 6,
                        pointHoverRadius: 8,
                        pointStyle: 'circle',
                        yAxisID: 'ySoc',
                    }] : []),
                    {
                        label: activeTarget.label,
                        data: corridorNowData,
                        showLine: activeTarget.mode === 'inside_band',
                        borderColor: '#a78bfa',
                        backgroundColor: '#a78bfa',
                        borderWidth: 3,
                        pointRadius: 5,
                        yAxisID: 'ySoc',
                    },
                    {
                        label: 'IST-SoC',
                        data: istData,
                        borderColor: '#51cf66',
                        backgroundColor: 'rgba(81,207,102,0.1)',
                        borderWidth: 2.5,
                        pointRadius: 0,
                        tension: 0.3,
                        fill: false,
                        yAxisID: 'ySoc',
                    },
                    {
                        label: 'PV-Prognose (kW)',
                        data: pvData,
                        borderColor: 'rgba(255,176,0,0.65)',
                        backgroundColor: 'rgba(255,176,0,0.08)',
                        borderWidth: 1.5,
                        pointRadius: 0,
                        tension: 0.3,
                        fill: true,
                        yAxisID: 'yPV',
                    },
                    ...(dvView.active ? [
                        {
                            label: 'DV: PV speichern (Plan)',
                            data: dvPvStoreData,
                            type: 'bar',
                            borderColor: '#3b82f6',
                            backgroundColor: 'rgba(59,130,246,0.32)',
                            borderWidth: 1,
                            borderSkipped: false,
                            yAxisID: 'yPV',
                            order: 7,
                        },
                        {
                            label: 'DV: Wirtschaftl. Export (Plan)',
                            data: dvExportData,
                            type: 'bar',
                            borderColor: '#10b981',
                            backgroundColor: 'rgba(16,185,129,0.32)',
                            borderWidth: 1,
                            borderSkipped: false,
                            yAxisID: 'yPV',
                            order: 7,
                        },
                        {
                            label: 'DV: Headroom-Export (Prognose, keine Ausführung)',
                            data: dvHeadroomProjectionData,
                            type: 'bar',
                            borderColor: '#06b6d4',
                            backgroundColor: 'rgba(6,182,212,0.26)',
                            borderWidth: 1,
                            borderDash: [4, 3],
                            borderSkipped: false,
                            yAxisID: 'yPV',
                            order: 8,
                        },
                        {
                            label: 'DV: Laden gesperrt / Halten',
                            data: dvHoldData,
                            type: 'bar',
                            borderColor: '#f59e0b',
                            backgroundColor: 'rgba(245,158,11,0.16)',
                            borderWidth: 0,
                            borderSkipped: false,
                            barPercentage: 1,
                            categoryPercentage: 1,
                            yAxisID: 'yState',
                            order: 15,
                        }
                    ] : []),
                    {
                        label: 'Zwischenziel',
                        data: intermediateData,
                        showLine: false,
                        borderColor: '#f59e0b',
                        backgroundColor: '#f59e0b',
                        pointRadius: intermediateCurveAnchors.length ? 5 : 0,
                        pointHoverRadius: intermediateCurveAnchors.length ? 7 : 0,
                        pointStyle: 'triangle',
                        yAxisID: 'ySoc',
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: false,
                interaction: { mode: 'index', intersect: false },
                plugins: {
                    legend: {
                        display: true,
                        position: 'top',
                        labels: {
                            color: tickColor,
                            boxWidth: 12,
                            font: { size: 11 }
                        }
                    },
                    tooltip: {
                        // Die Werte stehen unter dem Diagramm, damit nichts die Kurven verdeckt.
                        enabled: false,
                        external: ({tooltip}) => renderStorageCurveReadout(tooltip),
                        callbacks: {
                            title: items => items.length
                                ? new Date(items[0].parsed.x).toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit', second: '2-digit'}) : '',
                            label: ctx => {
                                const label = ctx.dataset && ctx.dataset.label ? ctx.dataset.label : '';
                                const marketText = marketSocTooltip(ctx);
                                if (marketText !== null) return marketText;
                                if (label === 'SoC ohne Marktaktionen (%)') return label + ': ' + Number(ctx.parsed.y).toFixed(1) + '%';
                                if (label.startsWith('Soll-SoC')) return (reachability.unreachable ? label + ': ' : 'Soll: ') + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(1) + '%' : '--');
                                if (label === 'Aktives Regelziel') return 'Aktives Regelziel: ' + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(1) + '%' : '--');
                                if (label === 'Unterkante') return 'Unterkante: ' + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(1) + '%' : '--');
                                if (label === 'Oberkante') return 'Oberkante: ' + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(1) + '%' : '--');
                                if (label === 'Standard-SoC-Prognose') return label + ': ' + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(1) + '%' : '--');
                                if (label === 'DV-SoC-Prognose') return 'DV-SoC: ' + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(1) + '%' : '--');
                                if (label === 'Aktueller SoC (Messwert)') return 'Aktueller SoC: ' + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(1) + '%' : '--');
                                if (label === 'IST-SoC') return 'IST:  ' + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(1) + '%' : '--');
                                if (label === 'PV-Prognose (kW)') return 'PV:   ' + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(2) + ' kW' : '--');
                                if (label === 'DV: PV speichern (Plan)') return 'DV PV speichern: ' + (ctx.parsed.y !== null ? Number(ctx.parsed.y).toFixed(2) + ' kW' : '--');
                                if (label === 'DV: Wirtschaftl. Export (Plan)') return 'DV Export: ' + (ctx.parsed.y !== null ? Number(ctx.parsed.y).toFixed(2) + ' kW' : '--');
                                if (label === 'DV: Headroom-Export (Prognose, keine Ausführung)') return 'DV Headroom-Prognose: ' + (ctx.parsed.y !== null ? Number(ctx.parsed.y).toFixed(2) + ' kW · keine Ausführung' : '--');
                                if (label === 'DV: Laden gesperrt / Halten') return 'DV: Laden gesperrt / Halten';
                                if (label === 'Zwischenziel') return 'Zwischenziel: ' + (ctx.parsed.y !== null ? ctx.parsed.y.toFixed(1) + '%' : '--');
                                return '';
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        type: 'linear', min: sortedTs[0], max: sortedTs[sortedTs.length - 1],
                        grid: {color: gridColor},
                        ticks: {color: tickColor, stepSize: 3 * 3600000,
                            callback: ts => new Date(ts).toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit'})}
                    },
                    ySoc: {
                        type: 'linear',
                        position: 'left',
                        min: 0,
                        max: 100,
                        ticks: { color: '#4dabf7', callback: v => v + '%', stepSize: 20 },
                        grid: { color: gridColor },
                        title: { display: true, text: 'SoC (%)', color: tickColor, font: { size: 11 } }
                    },
                    yPV: {
                        type: 'linear',
                        position: 'right',
                        min: 0,
                        ticks: { color: 'rgba(255,176,0,0.8)', callback: v => v + ' kW' },
                        grid: { display: false },
                        title: { display: true, text: 'PV (kW)', color: 'rgba(255,176,0,0.8)', font: { size: 11 } }
                    },
                    yState: {
                        type: 'linear',
                        display: false,
                        min: 0,
                        max: 1,
                        grid: { display: false }
                    }
                }
            },
            plugins: [{
                // Vertikale "Jetzt"-Linie
                id: 'nowLine',
                afterDraw: chart => {
                    if (!nowInRange) return;
                    const x = chart.scales.x.getPixelForValue(Date.now());
                    const ctx = chart.ctx;
                    const yAxis = chart.scales.ySoc;
                    ctx.save();
                    ctx.beginPath();
                    ctx.strokeStyle = isDark ? 'rgba(255,255,255,0.5)' : 'rgba(0,0,0,0.5)';
                    ctx.lineWidth = 1.5;
                    ctx.setLineDash([4, 4]);
                    ctx.moveTo(x, yAxis.top);
                    ctx.lineTo(x, yAxis.bottom);
                    ctx.stroke();
                    ctx.fillStyle = isDark ? 'rgba(255,255,255,0.7)' : 'rgba(0,0,0,0.7)';
                    ctx.font = '11px sans-serif';
                    ctx.fillText('Jetzt', x + 4, yAxis.top + 14);
                    ctx.restore();
                }
            }, {
                // Dünne Linie am gelesenen Zeitpunkt, die Werte stehen unter dem Diagramm.
                id: 'storageCurveCursor',
                afterDraw: chart => {
                    const active = chart.tooltip?.getActiveElements?.() || [];
                    if (!active.length) return;
                    const ctx = chart.ctx;
                    const area = chart.chartArea;
                    ctx.save();
                    ctx.beginPath();
                    ctx.strokeStyle = isDark ? 'rgba(255,255,255,0.45)' : 'rgba(0,0,0,0.45)';
                    ctx.lineWidth = 1;
                    ctx.moveTo(active[0].element.x, area.top);
                    ctx.lineTo(active[0].element.x, area.bottom);
                    ctx.stroke();
                    ctx.restore();
                }
            }]
        };
        renderStorageCurveReadout(null);
        const marketData = window._storageLiveData || {};
        renderMarketSocHint(marketData, canvas.parentNode);
        const marketView = appendMarketSocDatasets(chartConfig.data.datasets, marketData, sortedTs, 'ySoc');
        chartConfig.options.interaction = marketSocInteraction(marketView);
        chartConfig.data.datasets.forEach(dataset => {
            dataset.data = dataset.data.map((value, index) =>
                value && typeof value === 'object' ? value : {x: sortedTs[index], y: value});
        });
        _storageCurveChartInstance = new Chart(canvas, chartConfig);
        scheduleMarketSocExpiry(_storageCurveChartInstance, marketView, () => expireConfirmedMarketSoc(marketData));
    }

    // Chart.js laden falls nicht vorhanden
    if (typeof Chart === 'undefined') {
        if (_storageCurveChartScriptLoading) return;
        _storageCurveChartScriptLoading = true;
        const s = document.createElement('script');
        s.src = 'assets/vendor/chart.js/chart.umd.min.js';
        s.onload = function() {
            _storageCurveChartScriptLoading = false;
            doRender();
        };
        s.onerror = function() {
            _storageCurveChartScriptLoading = false;
        };
        document.head.appendChild(s);
    } else {
        doRender();
    }
}

function _renderDirectMarketingTrajectoryChart() {
    const wrap = document.getElementById('sc-direct-marketing-chart-wrap');
    const canvas = document.getElementById('directMarketingTrajectoryChart');
    const stateEl = document.getElementById('sc-direct-marketing-chart-state');
    if (!wrap || !canvas) return;
    const data = window._storageLiveData || {};
    const view = directMarketingTrajectoryViewModel(data);
    if (view.active !== true) {
        wrap.style.display = 'none';
        if (stateEl) stateEl.textContent = '';
        if (_directMarketingTrajectoryChartInstance) {
            _directMarketingTrajectoryChartInstance.destroy();
            _directMarketingTrajectoryChartInstance = null;
        }
        return;
    }

wrap.style.display = '';
    if (_directMarketingTrajectoryChartInstance) {
        _directMarketingTrajectoryChartInstance.destroy();
        _directMarketingTrajectoryChartInstance = null;
    }
    // Gemeinsame Zeitachse: Wir erzeugen exakt dasselbe feste 15-Minuten Raster für den ganzen Tag (00:00 - 24:00),
    // damit Standard-Ladekurve und Direktvermarktungs-Fahrplan 1:1 vertikal gekoppelt und direkt vergleichbar sind.
    const meta = window._storagePlanMeta || {};
    const displayStart = meta.display_day_start ? parseInt(meta.display_day_start, 10) : null;
    const today0 = displayStart ? new Date(displayStart) : new Date();
    today0.setHours(0,0,0,0);
    const fixedGrid = [];
    for (let m = 0; m <= 24 * 60; m += 15) {
        fixedGrid.push(today0.getTime() + m * 60000);
    }
    const sortedTs = fixedGrid;
    const isDark = document.documentElement.getAttribute('data-bs-theme') === 'dark';
    const gridColor = isDark ? 'rgba(255,255,255,0.08)' : 'rgba(0,0,0,0.07)';
    const tickColor = isDark ? '#adb5bd' : '#6c757d';
    const timeContext = buildCompactChartTimeContext(sortedTs, [], gridColor, tickColor, isDark, 7);

    const rawSlots = Array.isArray(view.slots) ? view.slots : [];
    const interpDvPvStore = ts => {
        const slot = rawSlots.find(s => ts >= s.startTs && ts < s.endTs);
        if (slot && slot.plannedAllowed && (slot.action === 'PV_STORE' || slot.action === 'DV_CURVE_CHARGE')) {
            return slot.plannedW && slot.plannedW > 0 ? slot.plannedW / 1000 : null;
        }
        return null;
    };
    const interpDvExport = ts => {
        const slot = rawSlots.find(s => ts >= s.startTs && ts < s.endTs);
        if (slot && slot.plannedAllowed && slot.action === 'ECONOMIC_EXPORT') {
            return slot.plannedW && slot.plannedW > 0 ? slot.plannedW / 1000 : null;
        }
        return null;
    };
    const interpHeadroomProjection = ts => {
        const slot = rawSlots.find(s => ts >= s.startTs && ts < s.endTs);
        if (!slot || slot.plannedRole !== 'projection' || slot.action !== 'HEADROOM_EXPORT') return null;
        return Number.isFinite(slot.projectedW) && slot.projectedW >= 0 ? slot.projectedW / 1000 : null;
    };
    const interpDvHold = ts => {
        const slot = rawSlots.find(s => ts >= s.startTs && ts < s.endTs);
        if (slot && slot.plannedAllowed && slot.action === 'CHARGE_BLOCK_WAIT') {
            return 1;
        }
        return null;
    };

    const socData = view.state === 'complete'
        ? directMarketingSocProjectionForTimestamps(view, sortedTs)
        : sortedTs.map(() => null);
    const pvStoreKw = sortedTs.map(ts => interpDvPvStore(ts));
    const exportKw = sortedTs.map(ts => interpDvExport(ts));
    const headroomProjectionKw = sortedTs.map(ts => interpHeadroomProjection(ts));
    const chargeBlock = sortedTs.map(ts => interpDvHold(ts));

    // Jetzt-Linie: Index des ersten Timestamps >= nowMs
    const nowMs = Date.now();
    const nowIdx = (nowMs >= sortedTs[0] && nowMs <= sortedTs[sortedTs.length - 1])
        ? sortedTs.findIndex(ts => ts >= nowMs)
        : -1;
    const chartLiveSoc = currentLiveSocForChart();
    const currentSocData = sortedTs.map((ts, index) => (
        index === nowIdx && chartLiveSoc !== null ? chartLiveSoc : null
    ));

    if (stateEl) {
        const currentSocText = chartLiveSoc !== null ? ` · aktueller SoC ${chartLiveSoc.toFixed(1)}%` : '';
        stateEl.textContent = view.state === 'actions_only'
            ? `SoC-Prognose EVIDENCE_LIMIT · nur ausgewählte Planaktionen${currentSocText}`
            : `Kanonischer DV-Plan · Ausführung und Hardwarewirkung separat${currentSocText}`;
    }

    _directMarketingTrajectoryChartInstance = new Chart(canvas, {
        type: 'line',
        data: {
            labels: timeContext.labels,
            datasets: [
                ...(view.state === 'complete' ? [{
                    label: 'DV-SoC-Prognose',
                    data: socData,
                    borderColor: '#8b5cf6',
                    backgroundColor: 'rgba(139,92,246,0.08)',
                    borderWidth: 2.5,
                    pointRadius: 0,
                    tension: 0,
                    stepped: false,
                    spanGaps: false,
                    yAxisID: 'ySoc',
                    order: 1
                }] : []),
                ...(chartLiveSoc !== null && nowIdx >= 0 ? [{
                    label: 'Aktueller SoC (Messwert)',
                    data: currentSocData,
                    showLine: false,
                    borderColor: '#22c55e',
                    backgroundColor: '#22c55e',
                    pointRadius: 6,
                    pointHoverRadius: 8,
                    pointStyle: 'circle',
                    yAxisID: 'ySoc',
                    order: 0
                }] : []),
                {
                    label: 'PV speichern (Plan)',
                    data: pvStoreKw,
                    type: 'bar',
                    borderColor: '#3b82f6',
                    backgroundColor: 'rgba(59,130,246,0.38)',
                    borderWidth: 1,
                    borderSkipped: false,
                    yAxisID: 'yPower',
                    order: 3
                },
                {
                    label: 'Wirtschaftlicher Export (Plan)',
                    data: exportKw,
                    type: 'bar',
                    borderColor: '#10b981',
                    backgroundColor: 'rgba(16,185,129,0.38)',
                    borderWidth: 1,
                    borderSkipped: false,
                    yAxisID: 'yPower',
                    order: 3
                },
                {
                    label: 'Headroom-Export (Prognose, keine Ausführung)',
                    data: headroomProjectionKw,
                    type: 'bar',
                    borderColor: '#06b6d4',
                    backgroundColor: 'rgba(6,182,212,0.28)',
                    borderWidth: 1,
                    borderDash: [4, 3],
                    borderSkipped: false,
                    yAxisID: 'yPower',
                    order: 4
                },
                {
                    label: 'Laden gesperrt / Halten (Plan)',
                    data: chargeBlock,
                    type: 'bar',
                    borderColor: '#f59e0b',
                    backgroundColor: 'rgba(245,158,11,0.16)',
                    borderWidth: 0,
                    borderSkipped: false,
                    barPercentage: 1,
                    categoryPercentage: 1,
                    yAxisID: 'yState',
                    order: 10
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            interaction: {mode: 'index', intersect: false},
            plugins: {
                legend: {display: true, position: 'top', labels: {color: tickColor, boxWidth: 12, font: {size: 11}}},
                tooltip: {
                    callbacks: {
                        title: timeContext.tooltipTitle,
                        label: ctx => {
                            const label = ctx.dataset && ctx.dataset.label ? ctx.dataset.label : '';
                            if (ctx.raw === null) return '';
                            if (label === 'DV-SoC-Prognose') return `DV-SoC: ${Number(ctx.raw).toFixed(1)}%`;
                            if (label === 'Aktueller SoC (Messwert)') return `Aktueller SoC: ${Number(ctx.raw).toFixed(1)}%`;
                            if (label === 'Laden gesperrt / Halten (Plan)') return label;
                            return `${label}: ${Number(ctx.raw).toFixed(2)} kW`;
                        }
                    }
                }
            },
            scales: {
                x: timeContext.xScale,
                ySoc: {
                    type: 'linear',
                    position: 'left',
                    min: 0,
                    max: 100,
                    ticks: {color: '#8b5cf6', callback: e => e + '%'},
                    grid: {color: gridColor},
                    title: {display: true, text: 'DV-SoC (%)', color: '#8b5cf6'}
                },
                yPower: {
                    type: 'linear',
                    position: 'right',
                    min: 0,
                    ticks: {color: tickColor, callback: e => e + ' kW'},
                    grid: {display: false},
                    title: {display: true, text: 'geplante Leistung (kW)', color: tickColor}
                },
                yState: {type: 'linear', display: false, min: 0, max: 1, grid: {display: false}}
            }
        },
        plugins: [{
            // Vertikale "Jetzt"-Linie (exakt deckungsgleich zur oberen Ladekurve)
            id: 'nowLine',
            afterDraw: chart => {
                if (nowIdx < 0) return;
                const meta = chart.getDatasetMeta(0);
                if (!meta.data[nowIdx]) return;
                const x = meta.data[nowIdx].x;
                const ctx = chart.ctx;
                const yAxis = chart.scales.ySoc;
                if (!yAxis) return;
                ctx.save();
                ctx.beginPath();
                ctx.strokeStyle = 'rgba(255,255,255,0.5)';
                ctx.lineWidth = 1.5;
                ctx.setLineDash([4, 4]);
                ctx.moveTo(x, yAxis.top);
                ctx.lineTo(x, yAxis.bottom);
                ctx.stroke();
                ctx.fillStyle = 'rgba(255,255,255,0.7)';
                ctx.font = '11px sans-serif';
                ctx.fillText('Jetzt', x + 4, yAxis.top + 14);
                ctx.restore();
            }
        }]
    });
}

// Signalisiert den Inline-Transportgates, dass alle Live-Consumer definiert sind.
window.e3dcSolarScriptReady = true;
window.dispatchEvent(new CustomEvent('e3dc:solar-ready'));
