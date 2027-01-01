// Ein/Aus-Signale der Matter-Bridge: liest fertige Werte aus den Laufzeitdateien und schaltet mit einer Regel für alle
// Signale. Hier entsteht kein eigenes Budget; Überschuss und Preisfenster bilden Speicherregler und Planer.
import fs from "fs";
import path from "path";

export const RAMDISK_DIR = "/var/www/html/ramdisk";

// Eine Regel für alle: Ein Signal wechselt erst, wenn der neue Zustand HOLD_MS lang ohne Unterbrechung anliegt.
export const HOLD_MS = 5 * 60 * 1000;
// So lange überbrückt ein Signal fehlende Daten; danach ist es nicht erreichbar und steht auf „aus“.
export const MISSING_MS = 60 * 1000;

const LIVE_MAX_AGE_MS = 15000;
const WALLBOX_MAX_AGE_MS = 30000;
const BUDGET_MAX_AGE_MS = 60000;
const PLAN_MAX_AGE_MS = 1800000;
const MAX_JSON_BYTES = 4 * 1024 * 1024;
const MAX_PLAN_BYTES = 16 * 1024 * 1024;
// Karenz am Slotende wie PLAN_STALE_GRACE_MS in data_models.py: Der Planer rechnet zu jeder Viertelstunde neu.
const PLAN_STALE_GRACE_MS = 20000;

// „on“: ab diesem Wert ein, „off“: bis zu diesem Wert aus. Namen höchstens 32 Zeichen (Matter-Grenze).
export const SIGNALS = Object.freeze([
    { key: "ueberschuss", name: "Überschuss vorhanden", on: 500, off: 200 },
    { key: "strom-guenstig", name: "Strom günstig", on: 1, off: 0 },
    { key: "hausakku-voll", name: "Hausakku voll", on: 98, off: 95 },
    { key: "auto-laedt", name: "Auto lädt", on: 500, off: 100 },
    { key: "sonne-liefert", name: "Sonne liefert", on: 500, off: 300 },
]);

function generation(stats) {
    return [
        stats.dev,
        stats.ino,
        stats.size,
        stats.mtimeNs,
        stats.ctimeNs,
    ];
}

function sameGeneration(left, right) {
    const leftGeneration = generation(left);
    const rightGeneration = generation(right);
    return leftGeneration.every((value, index) => value === rightGeneration[index]);
}

function usableFile(stats, maxAgeMs, maxBytes) {
    const nowNs = BigInt(Date.now()) * 1000000n;
    const ageNs = nowNs > stats.mtimeNs ? nowNs - stats.mtimeNs : 0n;
    return stats.isFile()
        && stats.nlink === 1n
        && stats.size > 1n
        && stats.size <= BigInt(maxBytes)
        && ageNs <= BigInt(maxAgeMs) * 1000000n;
}

const parsedFiles = new Map();

function readBoundJsonObject(file, maxAgeMs, maxBytes = MAX_JSON_BYTES) {
    let descriptor;
    try {
        const initial = fs.lstatSync(file, { bigint: true });
        if (!usableFile(initial, maxAgeMs, maxBytes)) return null;
        const known = parsedFiles.get(file);
        if (known && sameGeneration(known.stats, initial)) return known.value;
        descriptor = fs.openSync(
            file,
            fs.constants.O_RDONLY
            | (fs.constants.O_CLOEXEC ?? 0)
            | (fs.constants.O_NOFOLLOW ?? 0),
        );
        const before = fs.fstatSync(descriptor, { bigint: true });
        if (!usableFile(before, maxAgeMs, maxBytes) || !sameGeneration(initial, before)) return null;
        const source = fs.readFileSync(descriptor);
        const after = fs.fstatSync(descriptor, { bigint: true });
        const current = fs.lstatSync(file, { bigint: true });
        if (
            BigInt(source.length) !== after.size
            || !sameGeneration(before, after)
            || !sameGeneration(after, current)
            || !current.isFile()
            || current.nlink !== 1n
        ) {
            return null;
        }
        const parsed = JSON.parse(source.toString("utf-8").replace(/^\uFEFF/, ""));
        if (!isObject(parsed)) return null;
        parsedFiles.set(file, { stats: after, value: parsed });
        return parsed;
    } catch (_) {
        return null;
    } finally {
        if (descriptor !== undefined) {
            try { fs.closeSync(descriptor); } catch (_) {}
        }
    }
}

function isObject(value) {
    return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function finiteNumber(source, keys) {
    for (const key of keys) {
        if (!(key in source) || source[key] === null || source[key] === "") continue;
        const value = Number(source[key]);
        if (Number.isFinite(value)) return value;
    }
    return null;
}

// Die Messzeit im Inhalt zählt zusätzlich zur Dateizeit: Eine neu geschriebene Datei mit alten Werten ist veraltet.
function contentFresh(source, key, maxAgeMs) {
    const stamp = finiteNumber(source, [key]);
    return stamp === null || stamp <= 0 || Date.now() - stamp * 1000 <= maxAgeMs;
}

function readLive(directory) {
    const live = readBoundJsonObject(path.join(directory, "live_data_py.json"), LIVE_MAX_AGE_MS);
    if (!live || !contentFresh(live, "_ts", LIVE_MAX_AGE_MS)
        || live.RSCP_Sample_Valid !== true || live.Grid_Power_Valid !== true) {
        return null;
    }
    const pv = finiteNumber(live, ["PV_Power", "pv"]);
    const grid = finiteNumber(live, ["Grid_Power", "grid"]);
    const soc = finiteNumber(live, ["SOC", "soc"]);
    if (pv === null || grid === null || soc === null) return null;
    return { pv, grid, soc, wallbox: finiteNumber(live, ["Wallbox_Power", "wb"]) };
}

// Größter Wert aus E3DC-Summe und Wallbox-Manager; beide zeigen dieselbe Ladung, deshalb nie die Summe daraus. Ist der
// Stand des Wallbox-Managers veraltet, ist die Ladung unbekannt: Der E3DC sieht eine externe Wallbox nicht einzeln.
function readWallboxPower(directory, live) {
    const file = path.join(directory, "wallbox_native.json");
    const companion = readBoundJsonObject(file, WALLBOX_MAX_AGE_MS);
    if (!companion && fs.existsSync(file)) return null;
    const known = live && live.wallbox !== null ? [live.wallbox] : [];
    if (companion) {
        const perBox = new Map();
        for (const detail of Array.isArray(companion.wb_details) ? companion.wb_details : []) {
            const id = isObject(detail) ? Number(detail.id) : 0;
            if (id !== 1 && id !== 2) continue;
            const power = finiteNumber(detail, ["charge_power_w", "power_w", "real_power_w"]);
            if (power !== null) perBox.set(id, Math.max(perBox.get(id) ?? 0, power));
        }
        const total = finiteNumber(companion, ["total_power_w", "power_w"]);
        if (total !== null) known.push(total);
        else if (perBox.size) known.push([...perBox.values()].reduce((sum, value) => sum + value, 0));
    }
    return known.length ? Math.max(0, ...known) : null;
}

// Überschuss aus denselben Werten wie „Freigabe Verbraucher“ und „Verfügbarer Überschuss“ im MQTT-Hub: Das Budget gibt
// frei, was Haus und Ladebedarf des Hausakkus übrig lassen; davon zählt nur, was gerade ins Netz fließt. Hier wird kein
// Verbraucher abgezogen, denn jeder steckt schon genau einmal in Budget und Netzwert.
function readSurplus(directory, live) {
    if (!live) return null;
    const budget = readBoundJsonObject(path.join(directory, "wb_pv_budget.json"), BUDGET_MAX_AGE_MS);
    if (!budget || !contentFresh(budget, "ts", BUDGET_MAX_AGE_MS)
        || budget.data_valid === false || budget.live_sample_invalid === true) {
        return null;
    }
    const score = isObject(budget.energy_score) ? budget.energy_score : {};
    const free = finiteNumber(score, ["free_for_limbs_w"]) ?? finiteNumber(budget, ["budget_w"]);
    return free === null ? null : Math.max(0, Math.min(free, -live.grid));
}

// „Günstig“ stuft der Planer ein (market_plan.current.is_low): günstigstes Viertel der bekannten Stunden oder nahe am
// Tagestief, bei festen Tarifstufen die günstige Stufe. Ohne zeitabhängigen Tarif gibt es keine günstige Stunde: aus.
function readLowPrice(directory) {
    const plan = readBoundJsonObject(path.join(directory, "storage_plan.json"), PLAN_MAX_AGE_MS, MAX_PLAN_BYTES);
    if (!plan || !isObject(plan.market_plan)) return null;
    const market = plan.market_plan;
    if (market.tariff_supported === false) return 0;
    const current = isObject(market.current) ? market.current : {};
    if (market.enabled !== true || current.price_inputs_complete !== true || typeof current.is_low !== "boolean") return null;
    const start = finiteNumber(current, ["ts"]);
    const end = finiteNumber(current, ["end_ts"]);
    const now = Date.now();
    if (start === null || end === null || now < start || now >= end + PLAN_STALE_GRACE_MS) return null;
    return current.is_low ? 1 : 0;
}

// Aktuelle Werte je Signal; null heißt unbekannt.
export function readSignalValues(directory = RAMDISK_DIR) {
    const live = readLive(directory);
    return {
        "ueberschuss": readSurplus(directory, live),
        "strom-guenstig": readLowPrice(directory),
        "hausakku-voll": live ? live.soc : null,
        "auto-laedt": readWallboxPower(directory, live),
        "sonne-liefert": live ? live.pv : null,
    };
}

// Schaltregel mit Ein- und Ausschaltgrenze. Nur der erste bekannte Wert nach dem Start gilt sofort.
export function createSignalEngine() {
    const states = new Map(SIGNALS.map(({ key }) => [key, {
        active: null, reachable: false, pendingSince: null, missingSince: null,
    }]));
    return function step(values, nowMs) {
        return SIGNALS.map(({ key, on, off }) => {
            const state = states.get(key);
            const value = values[key];
            if (!Number.isFinite(value)) {
                state.missingSince ??= nowMs;
                if (state.active !== null && nowMs - state.missingSince >= MISSING_MS) {
                    state.active = false;
                    state.reachable = false;
                    state.pendingSince = null;
                }
            } else {
                state.missingSince = null;
                state.reachable = true;
                if (state.active === null) state.active = value >= on;
                const wanted = state.active ? value > off : value >= on;
                if (wanted === state.active) {
                    state.pendingSince = null;
                } else {
                    state.pendingSince ??= nowMs;
                    if (nowMs - state.pendingSince >= HOLD_MS) {
                        state.active = wanted;
                        state.pendingSince = null;
                    }
                }
            }
            return { key, active: state.active === true, reachable: state.reachable };
        });
    };
}
