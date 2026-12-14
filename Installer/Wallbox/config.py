"""
E3DC-Control Wallbox Manager - Konfiguration, Pfade & Hilfsfunktionen.
Alle Pfad-Konstanten, Logging-Setup, get_config(), read_live_data(),
write_status(), read_current_epex_price().
"""
import os
import sys
import json
import time
import math
import logging
from logging.handlers import RotatingFileHandler

# Sicherstellen dass das Installer-Verzeichnis im Pfad liegt (fuer rscp_client etc.)
_INSTALLER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _INSTALLER_DIR not in sys.path:
    sys.path.insert(0, _INSTALLER_DIR)
_REPO_ROOT = os.path.dirname(_INSTALLER_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

try:
    from quiet_logging import ensure_utf8_stdio, install_quiet_info_filter
except ModuleNotFoundError:
    from Installer.quiet_logging import ensure_utf8_stdio, install_quiet_info_filter
try:
    from data_models import normalize_live_data_dict, read_wallbox_measurement
except ModuleNotFoundError:
    from Installer.data_models import normalize_live_data_dict, read_wallbox_measurement
try:
    from json_cache import atomic_write_on_change, file_signature, read_json_cached
except ModuleNotFoundError:
    from Installer.json_cache import atomic_write_on_change, file_signature, read_json_cached
try:
    from tariff_schedule import (
        configured_billing_price_for_timestamp,
        parse_special_tariff_schedule,
    )
except ModuleNotFoundError:
    from Installer.tariff_schedule import (
        configured_billing_price_for_timestamp,
        parse_special_tariff_schedule,
    )
from Installer.utils import get_paths
from .decision import measured_wallbox_total

# ---------------------------------------------------------------------------
# Pfade (dynamisch, funktioniert auf Bare-Metal und in Docker)
# ---------------------------------------------------------------------------
_PATHS = get_paths()
INSTALL_DIR = _PATHS["install_path"]

CONFIG_FILE = os.path.join(INSTALL_DIR, "e3dc.config.txt")
V4_CONFIG_FILE = "/var/www/html/data/e3dc_v4.json"

# Docker /data Verzeichnis hat Vorrang
if os.path.exists("/var/www/html/data/e3dc.config.txt"):
    CONFIG_FILE = "/var/www/html/data/e3dc.config.txt"
elif os.path.exists("/var/www/html/e3dc_paths.json"):
    try:
        with open("/var/www/html/e3dc_paths.json", "r") as _f:
            _pdata = json.load(_f)
            _cand = os.path.join(_pdata.get("install_path", ""), "e3dc.config.txt")
            if os.path.exists(_cand):
                CONFIG_FILE = _cand
    except Exception:
        pass

RAMDISK_DIR = "/var/www/html/ramdisk"
if not os.path.exists(RAMDISK_DIR):
    RAMDISK_DIR = os.path.join(INSTALL_DIR, "ramdisk")
    os.makedirs(RAMDISK_DIR, exist_ok=True)

LIVE_DATA_FILE_PY  = os.path.join(RAMDISK_DIR, "live_data_py.json")  # V4 Native Python
STATUS_OUTPUT_FILE = os.path.join(RAMDISK_DIR, "wallbox_native.json")

LOG_DIR = "/var/www/html/logs"
if not os.path.exists(LOG_DIR):
    LOG_DIR = os.path.join(INSTALL_DIR, "logs")
    if not os.path.exists(LOG_DIR):
        LOG_DIR = RAMDISK_DIR

# ---------------------------------------------------------------------------
# Logger (einmalig aufsetzen; Submodule holen sich Kinder-Logger)
# ---------------------------------------------------------------------------
def _configure_wallbox_logging():
    """Ergänzt die Wallbox-Handler auch bei bereits konfiguriertem Root-Logger.

    ``logging.basicConfig`` ist wirkungslos, sobald der Dienststarter oder ein
    zuvor importiertes Modul bereits einen Handler angelegt hat. Das führte zu
    einem stabil laufenden Manager, aber dauerhaft leerer Web-Diagnosedatei.
    """

    ensure_utf8_stdio()
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    log_path = os.path.abspath(os.path.join(LOG_DIR, "wallbox_manager.log"))
    has_file_handler = any(
        isinstance(handler, RotatingFileHandler)
        and os.path.abspath(getattr(handler, "baseFilename", "")) == log_path
        for handler in root_logger.handlers
    )
    if not has_file_handler:
        try:
            file_handler = RotatingFileHandler(
                log_path,
                maxBytes=2 * 1024 * 1024,
                backupCount=2,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)
        except OSError:
            # Journal/STDERR bleibt der sichere Diagnosepfad, wenn das
            # Dateisystem den optionalen Web-Loghandler nicht zulässt.
            pass
    has_console_handler = any(
        isinstance(handler, logging.StreamHandler)
        and not isinstance(handler, logging.FileHandler)
        for handler in root_logger.handlers
    )
    if not has_console_handler:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)


logger = logging.getLogger("WallboxManager")
install_quiet_info_filter(
    logger,
    min_interval_s=300,
    normalize_numbers=True,
    always_keywords=(
        "not-aus",
        "fehler",
        "fehlgeschlagen",
        "timeout",
        "dienst",
        "sigterm",
        "strukturaenderung",
        "parameteraenderung",
        "strukturänderung",
        "parameteränderung",
        "stecker gezogen",
        "netzladefenster beendet",
    ),
)

_CONFIG_CACHE = {"signature": None, "data": {}}


# ---------------------------------------------------------------------------
# Konfiguration lesen
# ---------------------------------------------------------------------------
def _safe_float(val, default):
    """float()-Konvertierung mit Leerstring-Schutz.
    Wenn val ein leerer String ist (z.B. durch leeres UI-Feld), wird default zurueckgegeben."""
    try:
        s = str(val).strip().replace(',', '.')
        return float(s) if s != '' else default
    except (ValueError, TypeError):
        return default


def _parse_special_tariff_schedule(raw):
    """Kompatibilitätswrapper für die neutrale Tarifauflösung."""
    return parse_special_tariff_schedule(raw)


def _configured_billing_price_now(config, now_ts=None):
    """Kompatibilitätswrapper für die neutrale Tarifauflösung."""
    return configured_billing_price_for_timestamp(config, now_ts=now_ts)


def _load_config_uncached():
    """Liest e3dc.config.txt + e3dc_v4.json und gibt ein flaches Dict zurueck."""
    return _load_config_checked()[0]


def _load_config_checked():
    """Wie ``_load_config_uncached``; zusätzlich ``False``, wenn eine vorhandene e3dc_v4.json nicht lesbar war."""
    conf = {}
    v4_readable = True

    # 1. Basis-Konfiguration (txt)
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if line.startswith('#') or line.startswith('//') or '=' not in line:
                        continue
                    k, v = line.split('=', 1)
                    if '//' in v:
                        v = v.split('//')[0]
                    if '#' in v:
                        v = v.split('#')[0]
                    conf[k.strip().lower()] = v.strip()
        except Exception as e:
            logger.error(f"Fehler beim Lesen der txt Config: {e}")

    # 2. V4-Erweiterungen (json) - UI-Einstellungen wie wb_native_enable
    v4_candidates = [
        "/var/www/html/data/e3dc_v4.json",
        os.path.join(INSTALL_DIR, "data", "e3dc_v4.json"),
        os.path.join(INSTALL_DIR, "e3dc_v4.json"),
    ]
    # Globale Fahrzeugwerte (car_*), die der Config-Editor bei leerem Feld als ""
    # speichert: Ein leerer oder null-wertiger Eintrag gilt als nicht gesetzt und
    # verdeckt keinen Wert aus der e3dc.config.txt.
    unset_if_blank = (
        "car_capacity", "car_target_unit", "car_target_kwh",
        "car_target_soc", "car_max_soc_si", "car_charge_power",
    )
    for cand in v4_candidates:
        if os.path.exists(cand):
            try:
                with open(cand, 'r') as f:
                    v4_data = json.load(f)
                if isinstance(v4_data, dict):
                    def _is_scalar(val):
                        return val is None or isinstance(val, (str, int, float, bool))

                    def _blank_car_value(key, val):
                        return key in unset_if_blank and (val is None or str(val).strip() == "")

                    # JSON-Werte sind wörtlich: # und // sind keine Kommentare,
                    # Rand-Leerzeichen können zu einem Passwort gehören.
                    # Ältere PHP-Stände speicherten Werte teilweise unter
                    # {"config": {"key": "val"}}. Diese Kompatibilität bleibt
                    # erhalten, aber kanonische Top-Level-Werte müssen gewinnen.
                    # Andere Objekte (z. B. UI-Zustände) sind keine Konfiguration
                    # und dürfen nicht pauschal in den Wallbox-Namensraum gelangen.
                    legacy_config = v4_data.get("config")
                    if isinstance(legacy_config, dict):
                        for sub_k, sub_v in legacy_config.items():
                            if _is_scalar(sub_v) and not _blank_car_value(str(sub_k).lower(), sub_v):
                                conf[str(sub_k).lower()] = str(sub_v)

                    for k, v in v4_data.items():
                        if k == "config" or not _is_scalar(v) or _blank_car_value(str(k).lower(), v):
                            continue
                        conf[str(k).lower()] = str(v)
                else:
                    v4_readable = False
                    logger.warning(f"v4 JSON ohne Konfigurationsobjekt ({cand})")
            except Exception as e:
                v4_readable = False
                logger.warning(f"Fehler beim Lesen der v4 JSON ({cand}): {e}")
            break

    return conf, v4_readable


def get_config():
    """Lädt die Wallbox-Konfiguration nur nach einer Dateiveränderung neu."""

    candidates = [
        CONFIG_FILE,
        "/var/www/html/data/e3dc_v4.json",
        os.path.join(INSTALL_DIR, "data", "e3dc_v4.json"),
        os.path.join(INSTALL_DIR, "e3dc_v4.json"),
    ]
    signature = tuple((path, file_signature(path)) for path in candidates)
    if _CONFIG_CACHE.get("signature") == signature:
        return dict(_CONFIG_CACHE.get("data") or {})
    if _CONFIG_CACHE.get("failed_signature") == signature and _CONFIG_CACHE.get("valid"):
        return dict(_CONFIG_CACHE["data"])
    data, v4_readable = _load_config_checked()
    if not v4_readable and _CONFIG_CACHE.get("valid"):
        # Eine unlesbare e3dc_v4.json gibt nichts frei: Pause, Sperre und Modus bleiben
        # auf dem letzten gültigen Stand, bis die Datei wieder lesbar geändert ist.
        logger.warning("Konfiguration nicht lesbar; es gilt der letzte gültige Stand.")
        _CONFIG_CACHE["failed_signature"] = signature
        return dict(_CONFIG_CACHE["data"])
    if not v4_readable:
        logger.error("Konfiguration nicht lesbar und kein früherer gültiger Stand vorhanden.")
    _CONFIG_CACHE["signature"] = signature
    _CONFIG_CACHE["data"] = dict(data)
    _CONFIG_CACHE["valid"] = v4_readable
    _CONFIG_CACHE.pop("failed_signature", None)
    return dict(data)


# ---------------------------------------------------------------------------
# Live-Daten lesen
# ---------------------------------------------------------------------------
def live_data_age_s(data=None):
    """Alter der Live-Daten in Sekunden.

    Maßgeblich ist ausschließlich der Messzeitstempel ``_ts``.
    Ohne gültigen Zeitstempel sind die Messwerte ungültig.
    """
    now = time.time()
    try:
        if isinstance(data, dict):
            ts = float(data.get("_ts", 0) or 0)
            if math.isfinite(ts) and 0 < ts <= now:
                return now - ts
    except Exception:
        pass
    return 999999.0


def read_live_data(max_age_s=None, *, with_meta=False):
    """Liest Live-Daten samt optionaler, bytesgleicher Dateisignatur.

    ``with_meta`` erweitert nur den Rückgabevertrag. Bestehende Aufrufer
    erhalten weiterhin ausschließlich das normalisierte Datenobjekt.
    """
    data = None
    read_meta = {
        "valid": False,
        "source_signature_confirmed": False,
        "source_signature": None,
        "source_file_revision_ns": None,
    }

    if os.path.exists(LIVE_DATA_FILE_PY):
        loaded, meta = read_json_cached(LIVE_DATA_FILE_PY, with_meta=True)
        if "während des Lesens ersetzt" in str(meta.get("error") or ""):
            # e3dc_live ersetzt die Datei atomar; die neue ist vollständig. Einmal
            # sofort nachlesen, mit derselben Prüfung; scheitert das, bleibt es leer.
            loaded, meta = read_json_cached(LIVE_DATA_FILE_PY, with_meta=True)
        if meta.get("valid") and isinstance(loaded, dict):
            data = loaded
            read_meta = dict(meta)

    if data and max_age_s is not None:
        age_s = live_data_age_s(data)
        if age_s > float(max_age_s):
            read_meta["stale"] = True
            read_meta["usable"] = False
            return (None, read_meta) if with_meta else None
        data["_live_age_s"] = round(age_s, 1)

    if data:
        data = normalize_live_data_dict(data)

    return (data, read_meta) if with_meta else data


# ---------------------------------------------------------------------------
# Status schreiben
# ---------------------------------------------------------------------------
def _sanitize_native_wb_power(state_dict):
    """Projiziert den Beleg ohne Änderung der Probe oder der Ladezustände."""
    details = state_dict.get("wb_details")
    now = time.time()
    measured = []
    if isinstance(details, list):
        projected = []
        for detail in details:
            if not isinstance(detail, dict):
                projected.append(detail)
                measured.append({})
                continue
            row = dict(detail)
            record = read_wallbox_measurement(detail, now)
            measured.append(record)
            values = record["values"]
            row["power_w"] = values["power_w"]
            for key, value in values.items():
                if key != "power_w" and (key in row or value is not None):
                    row[key] = value
            for alias in ("power", "real_power_w", "charge_power_w"):
                if alias in row:
                    row[alias] = values["power_w"]
            if "phase_power_sum_w" in row:
                phases = [values[f"phase_power_l{i}_w"] for i in (1, 2, 3)]
                row["phase_power_sum_w"] = sum(phases) if all(v is not None for v in phases) else None
            row["power_valid"] = record["valid"]
            row["power_reason"] = record["reason"]
            projected.append(row)
        state_dict["wb_details"] = projected
    total = measured_wallbox_total(measured)
    state_dict["total_power_w"] = total
    state_dict["total_power_valid"] = total is not None
    state_dict["total_power_source"] = "wallbox_measurement"
    state_dict["total_power_reason"] = "known" if total is not None else "measurement_missing_or_ambiguous"
    if "power_w" in state_dict:
        state_dict["power_w"] = total
    return state_dict


def write_status(state_dict):
    """Schreibt den aktuellen Manager-Status in die Ramdisk."""
    try:
        state_dict = dict(state_dict)
        # Auch ein gesendeter Not-Aus ändert die tatsächliche Messung nicht.
        state_dict = _sanitize_native_wb_power(state_dict)
        state_dict["ts"] = int(time.time())
        atomic_write_on_change(
            STATUS_OUTPUT_FILE,
            state_dict,
            force_interval_s=10.0,
            noise_keys={"ts", "ui_hold_ts", "_live_age_s"},
        )
    except Exception as e:
        logger.error(f"Konnte Status nicht schreiben: {e}")


# ---------------------------------------------------------------------------
# Aktuellen EPEX-Preis lesen
# ---------------------------------------------------------------------------
def read_current_epex_price(config):
    """Gibt den aktuellen Brutto-Strompreis in ct/kWh zurueck oder None."""
    try:
        eco_file = os.path.join(RAMDISK_DIR, "eco_score.json")
        now_ts = time.time()
        now_ms = now_ts * 1000.0
        if os.path.exists(eco_file):
            try:
                with open(eco_file, "r", encoding="utf-8") as f:
                    eco_data = json.load(f)
                if isinstance(eco_data, dict):
                    eco_rows = eco_data.get("scores") or eco_data.get("eco_scores") or eco_data.get("timeline") or eco_data.get("data") or []
                else:
                    eco_rows = eco_data
                for entry in eco_rows if isinstance(eco_rows, list) else []:
                    if not isinstance(entry, dict) or entry.get("billing_price") is None:
                        continue
                    start_ms = float(entry.get("start_timestamp", 0))
                    end_ms = float(entry.get("end_timestamp", 0))
                    if start_ms <= now_ms < end_ms:
                        return float(entry.get("billing_price"))
            except Exception:
                pass

        epex_file = os.path.join(RAMDISK_DIR, "epex_daten.json")
        if not os.path.exists(epex_file):
            return _configured_billing_price_now(config, now_ts=now_ts)
        with open(epex_file, "r") as f:
            data = json.load(f)

        awmwst        = _safe_float(config.get("awmwst", 19), 19.0)
        awnebenkosten = _safe_float(config.get("awnebenkosten", 15.915), 15.915)

        for entry in data:
            if entry["start_timestamp"] <= now_ms < entry["end_timestamp"]:
                if entry.get("billing_price_ct") is not None:
                    return float(entry.get("billing_price_ct"))
                if entry.get("marketprice") is not None:
                    return (entry["marketprice"] / 10.0) * (1.0 + (awmwst / 100.0)) + awnebenkosten
    except Exception:
        pass
    return _configured_billing_price_now(config)
