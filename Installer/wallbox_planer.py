"""
E3DC-Control Wallbox Planer - zentrale Ladeplanung.

Implementiert:
  - generate_native_charging_schedule(): EPEX-basierter 15-min Ladefahrplan mit
    integriertem Battery-Care AI-Algorithmus (aus ai_scheduler.py).
  - get_planned_charging_status(): Prueft ob aktuell ein Ladefenster aktiv ist.

Battery-Care Zwei-Phasen Strategie (inspiriert von Wallbox/ai_scheduler.py):
  - Phase 1 (Bulk):             ~85% des Ladebedarfs in den guenstigsten Slots.
  - Phase 2 (Pre-Conditioning): ~15% des Ladebedarfs kurz vor der Abfahrtszeit.
    -> Batterie ist zum Abfahrtszeitpunkt warm -> bessere Reichweite und Lebenszeit.
  - Just-In-Time Score:         Bei gleichem Preis werden spaetere ("naehere") Slots
    bevorzugt (aus ai_scheduler.py Battery-Care Algorithmus).
"""
import argparse
import hashlib
import os
import json
import math
import stat
import time
import datetime
import logging

try:
    from .Wallbox.config import (
        get_config,
        CONFIG_FILE,
        V4_CONFIG_FILE,
        RAMDISK_DIR,
        INSTALL_DIR,
        _configured_billing_price_now as configured_billing_price_for_timestamp,
    )
    from .config_secret_permissions import apply_config_secret_permissions
    from .Wallbox.soc_tracker import (
        CONFIRMED_MANUAL_SOC_SOURCES,
        SESSION_ESTIMATE_KEYS,
        vehicle_soc_source_trusted,
        vehicle_soc_max_age_s,
        vehicle_soc_rule_age_valid,
    )
    from .tariff_schedule import (
        supports_spot_market_prices,
        uses_recurring_tariff_axis,
    )
except ImportError:  # Aufruf als Script-Modul direkt aus dem Installer-Verzeichnis
    from Wallbox.config import (
        get_config,
        CONFIG_FILE,
        V4_CONFIG_FILE,
        RAMDISK_DIR,
        INSTALL_DIR,
        _configured_billing_price_now as configured_billing_price_for_timestamp,
    )
    from config_secret_permissions import apply_config_secret_permissions
    from Wallbox.soc_tracker import (
        CONFIRMED_MANUAL_SOC_SOURCES,
        SESSION_ESTIMATE_KEYS,
        vehicle_soc_source_trusted,
        vehicle_soc_max_age_s,
        vehicle_soc_rule_age_valid,
    )
    from tariff_schedule import (
        supports_spot_market_prices,
        uses_recurring_tariff_axis,
    )

try:
    from data_models import parse_mqtt_vehicle_allowlist, mqtt_vehicle_record_allowed
except ImportError:
    from Installer.data_models import parse_mqtt_vehicle_allowlist, mqtt_vehicle_record_allowed

logger = logging.getLogger("WallboxManager.Planer")

# ---------------------------------------------------------------------------
# Battery-Care Konstanten
# ---------------------------------------------------------------------------
# Anteil des Gesamtladebedarfs, der als "Pre-Conditioning" kurz vor Abfahrt
# reserviert wird (Batterie vorwaermen fuer bessere Fahrreichweite).
PRE_CONDITION_PERCENT  = 15    # % des Gesamtladebedarfs
PRE_CONDITION_WINDOW_H = 1.5   # Zeitfenster vor Abfahrt (Stunden)
# Pre-Conditioning darf den Preisanker nicht überstimmen. Kleine Toleranz
# deckt Rundungsrauschen ab, verhindert aber Sprünge in den nächsten Tarifblock.
PRE_CONDITION_MAX_PRICE_PREMIUM_CT = 0.5

# JIT-Score: Wie stark "naehere" Slots bei gleichem Preis bevorzugt werden.
# 0.005 ct pro Stunde Abstand zur Abfahrt = sehr sanft, Preis hat klar Vorrang.
JIT_BONUS_CT_PER_H = 0.005

# „Nur beobachten“ und „Akku bis Abfahrt“ laden nie nach Netz-Ladeplan (wallbox_transaction.php prüft dieselben).
MODES_WITHOUT_GRID_PLAN = (0, 12)
DISABLED_WALLBOX_TYPES = {
    "none", "disabled", "deaktiviert", "aus", "keine", "keine_wallbox",
    "no_wallbox", "off", "false", "no", "0", "-1",
}


def _wb2_runtime_discovery_present(config):
    """Akzeptiert nur den nicht persistierten, direkt bestätigten WB2-Vertrag."""

    if not isinstance(config, dict):
        return False
    contract = config.get("_wb2_openwb_discovery_contract")
    if not isinstance(contract, dict) or contract.get("valid") is not True:
        return False
    try:
        cp_id = int(contract.get("cp_id", 0) or 0)
        peer_cp_id = int(contract.get("peer_cp_id", 0) or 0)
        detected_at = float(contract.get("detected_at", 0.0) or 0.0)
        confirmed_ts = float(contract.get("status_confirmed_ts", 0.0) or 0.0)
    except (TypeError, ValueError):
        return False
    return bool(
        cp_id > 0
        and peer_cp_id > 0
        and cp_id != peer_cp_id
        and detected_at > 0.0
        and confirmed_ts >= detected_at
        and contract.get("status_confirmed") is True
        and contract.get("physical_output_allowed") is True
        and str(contract.get("controller_identity") or "")
        and str(contract.get("physical_output_identity") or "")
    )


def _wb2_configured_or_discovered(config):
    if not isinstance(config, dict):
        return False
    raw = str(config.get("wb_native_type2", "") or "").strip().lower()
    if raw in DISABLED_WALLBOX_TYPES:
        return False
    # Der Manager setzt für einen Legacy-Fund den Typ nur in seiner
    # Runtime-Kopie auf openwb. Solange der zugehörige interne Vertrag
    # vorhanden ist, darf dieses technische Bindungsfeld nicht wie eine
    # ausdrückliche Nutzerkonfiguration den Status-/Ausgangsbeleg umgehen.
    if isinstance(config.get("_wb2_openwb_discovery_contract"), dict):
        return _wb2_runtime_discovery_present(config)
    if raw:
        return True
    return _wb2_runtime_discovery_present(config)

# Hinweis "Kein Fahrzeug-SoC" einmal je Stecksession und
# Wallbox als INFO (vorher WARNING alle 10 min, auch ohne Fahrzeug). Der Steckzustand
# kommt aus dem Manager-Status; die Planung (0-%-Annahme) bleibt unverändert.
MISSING_SOC_PLUG_STATUS_MAX_AGE_S = 120.0
_missing_soc_session_noted = {}
_held_soc_noted = {}
# Je Plandatei: Stand der Preise, mit dem zuletzt gerechnet wurde.
_planned_prices_mtime = {}
_CANDIDATE_MODE = False

_CANDIDATE_SCHEMA = "wallbox_plan_candidate_v1"
_CANDIDATE_RESULT_SCHEMA = "wallbox_plan_candidate_result_v1"
_CANDIDATE_REQUEST_FILE = "candidate_request.json"
_CANDIDATE_CONFIG_FILE = "candidate_config.json"
_CANDIDATE_RESULT_FILE = "planner_result.json"
_CANDIDATE_PLAN_FILES = (
    "native_wallbox_schedule_wb1.json",
    "native_wallbox_schedule_wb2.json",
    "native_wallbox_schedule.json",
)
_MAX_CANDIDATE_JSON_BYTES = 4 * 1024 * 1024

def _uses_recurring_tariff_axis(config):
    """True only for tariffs whose daily prices are fully defined by config."""
    return uses_recurring_tariff_axis(config)


def _wallbox_plug_state(wb_id, now=None):
    """Steckzustand einer Wallbox aus ramdisk/wallbox_native.json.

    True/False nur aus einem frischen Manager-Status (``ts`` höchstens
    MISSING_SOC_PLUG_STATUS_MAX_AGE_S alt), sonst None (unbekannt).
    """
    try:
        with open(os.path.join(RAMDISK_DIR, "wallbox_native.json"), encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    if now is None:
        now = time.time()
    try:
        age_s = float(now) - float(data.get("ts"))
    except (TypeError, ValueError):
        return None
    if not (-5.0 <= age_s <= MISSING_SOC_PLUG_STATUS_MAX_AGE_S):
        return None
    try:
        wb = int(wb_id or 1)
    except (TypeError, ValueError):
        return None
    details = data.get("wb_details")
    if isinstance(details, list) and details:
        for item in details:
            if not isinstance(item, dict):
                continue
            try:
                item_id = int(item.get("id") or 0)
            except (TypeError, ValueError):
                continue
            if item_id == wb:
                plug = item.get("plug")
                return plug if isinstance(plug, bool) else None
        return None
    if wb == 1 and isinstance(data.get("connected"), bool):
        return data.get("connected")
    return None


def _note_missing_vehicle_soc(wb_id, plug_state=None):
    """Eine INFO-Zeile je Stecksession und Wallbox.

    Abgesteckt (False) setzt die Session zurück und schreibt nichts; gesteckt
    (True) oder unbekannt (None) schreibt höchstens eine Zeile, bis ein
    Abstecken belegt ist.
    """
    try:
        wb = int(wb_id or 1)
    except (TypeError, ValueError):
        wb = 1
    if plug_state is False:
        _missing_soc_session_noted.pop(wb, None)
        return False
    if _missing_soc_session_noted.get(wb):
        return False
    _missing_soc_session_noted[wb] = True
    logger.info(
        "[Scheduler] WB%d: Kein Fahrzeug-SoC bekannt – plane konservativ mit 0 %%.",
        wb,
    )
    return True


def _note_held_vehicle_soc(wb_id, sample, data):
    """Eine INFO-Zeile je Wallbox und Fahrzeugwert: der Plan rechnet mit dem letzten Stand.

    Gemeint ist der vom Tracker gehaltene Cloudwert eines steckenden, nicht
    ladenden Autos (Quelle ``wallbox_estimated_from_<cloud>`` ohne
    Fortschreibung), dessen eigene Frist abgelaufen ist.
    """
    prefix = "wallbox_estimated_from_"
    source = str((sample or {}).get("source") or "").strip().lower()
    if (
        not source.startswith(prefix)
        or (data or {}).get("is_interpolated") is not False
        or sample["age_s"] <= vehicle_soc_max_age_s(source[len(prefix):])
    ):
        return False
    try:
        wb = int(wb_id or 1)
    except (TypeError, ValueError):
        wb = 1
    if _held_soc_noted.get(wb) == sample["source_ts"]:
        return False
    _held_soc_noted[wb] = sample["source_ts"]
    logger.info(
        "[Scheduler] WB%d: Der Ladeplan rechnet mit dem letzten Fahrzeugstand von %s "
        "(%.0f %%); das Auto steckt und hat seitdem nicht geladen.",
        wb,
        time.strftime("%H:%M", time.localtime(sample["source_ts"])),
        sample["soc"],
    )
    return True


def _single_vehicle_fallback(vehicles):
    """Kompatibilitätsfallback nur bei genau einem Fahrzeugdatensatz."""

    if not isinstance(vehicles, list) or len(vehicles) != 1:
        return None
    return vehicles[0] if isinstance(vehicles[0], dict) else None


def _compact_vehicle_id(value):
    return "".join(
        char for char in str(value or "").strip().lower()
        if char.isalnum()
    )


def _vehicle_record_aliases(record):
    item = record if isinstance(record, dict) else {}
    return {
        compact
        for compact in (
            _compact_vehicle_id(item.get(key))
            for key in (
                "id", "profile_id", "car_id", "vehicle_id",
                "cloud_vehicle_id", "rfid_tag",
            )
        )
        if compact
    }


def _configured_vehicle_binding_unique(config, wb_id, selected_id):
    """Beweist einen slotlosen Legacy-Datensatz über genau ein WB-Profil."""

    selected = _compact_vehicle_id(selected_id)
    if not selected or selected in {"none", "__none", "novehicle", "keinfahrzeug"}:
        return False
    cfg = config if isinstance(config, dict) else {}
    current = _compact_vehicle_id(cfg.get(f"wb{int(wb_id)}_car_id"))
    if current != selected:
        return False
    assignments = [
        _compact_vehicle_id(cfg.get(f"wb{slot}_car_id"))
        for slot in (1, 2)
    ]
    return assignments.count(selected) == 1


def _legacy_single_vehicle_binding_allowed(config, wb_id, vehicles):
    """Erhält den alten Ein-Fahrzeug-/Ein-Wallbox-Fall ohne WB-Raten."""

    return bool(
        int(wb_id) == 1
        and _single_vehicle_fallback(vehicles) is not None
        and not _wb2_configured_or_discovered(config)
        and not _compact_vehicle_id(
            (config if isinstance(config, dict) else {}).get("wb2_car_id")
        )
    )


def _planner_vehicle_binding_valid(
    vehicle,
    *,
    config,
    wb_id,
    selected_id="",
    vehicles=None,
):
    """Bindet einen shared vehicles.json-Datensatz exakt an Stecker und WB."""

    if not isinstance(vehicle, dict):
        return False
    plugged = (
        vehicle.get("is_plugged_in")
        if "is_plugged_in" in vehicle
        else vehicle.get("plugged")
    )
    if plugged is not True:
        return False
    selected = _compact_vehicle_id(selected_id)
    aliases = _vehicle_record_aliases(vehicle)
    if selected and selected not in aliases:
        return False

    slot_key = "wb_slot" if "wb_slot" in vehicle else "wb" if "wb" in vehicle else ""
    raw_slot = vehicle.get(slot_key) if slot_key else None
    if isinstance(raw_slot, bool):
        return False
    if raw_slot not in (None, ""):
        try:
            slot = int(raw_slot)
        except (TypeError, ValueError):
            return False
        if slot > 0:
            return slot == int(wb_id)
        if slot < 0:
            return False

    if selected:
        return _configured_vehicle_binding_unique(config, wb_id, selected_id)
    return _legacy_single_vehicle_binding_allowed(config, wb_id, vehicles)


def _soc_contract_flag_active(value):
    if value is True:
        return True
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, (int, float)):
        numeric = float(value)
        return math.isfinite(numeric) and numeric == 1.0
    return str(value).strip().lower() in {
        "1", "true", "yes", "ja", "on", "active", "stale",
        "expired", "invalid", "degraded",
    }


def _soc_contract_field_true(value):
    """Normalisiert ausschließlich dokumentierte True-Repräsentationen."""

    if value is True:
        return True
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, (int, float)):
        numeric = float(value)
        return math.isfinite(numeric) and numeric == 1.0
    return str(value).strip().lower() in {
        "1", "true", "yes", "ja", "on",
    }


def _soc_record_vetoed(record):
    item = record if isinstance(record, dict) else {}
    if any(
        _soc_contract_flag_active(item.get(key))
        for key in (
            "soc_stale", "car_soc_stale", "stale",
            "estimate_expired", "soc_expired", "car_soc_expired", "expired",
            "soc_profile_binding_invalid", "car_soc_profile_binding_invalid",
            "profile_binding_invalid", "driver_status_stale",
            "driver_status_degraded",
        )
    ):
        return True
    return any(
        key in item and not _soc_contract_field_true(item.get(key))
        for key in (
            "driver_status_valid", "soc_profile_bound", "car_soc_profile_bound",
            "plug_state", "plugged", "is_plugged_in",
        )
    )


def _vehicle_soc_rule_sample(
    vehicle,
    now=None,
    max_age_s=None,
    config=None,
    *,
    wb_id=None,
    selected_id="",
    vehicles=None,
):
    """Akzeptiert nur explizit bestätigten SoC mit eigenem Quellzeitpunkt."""
    if (
        not isinstance(vehicle, dict)
        or not mqtt_vehicle_record_allowed(vehicle, config)
        or vehicle.get("soc_rule_confirmed") is not True
        or _soc_record_vetoed(vehicle)
    ):
        return None
    if wb_id is not None and not _planner_vehicle_binding_valid(
        vehicle,
        config=config,
        wb_id=wb_id,
        selected_id=selected_id,
        vehicles=vehicles,
    ):
        return None
    raw_soc = vehicle.get("soc")
    if isinstance(raw_soc, bool):
        return None
    source = str(vehicle.get("soc_source") or vehicle.get("source") or "").strip()
    if (
        not source
        or not vehicle_soc_source_trusted(source)
        or "soc_source_ts" not in vehicle
    ):
        return None
    explicit_max_age = max_age_s is not None
    if max_age_s is None:
        max_age_s = vehicle_soc_max_age_s(source, config)
    if isinstance(vehicle.get("soc_source_ts"), bool):
        return None
    try:
        soc = float(raw_soc)
        source_ts = float(vehicle.get("soc_source_ts"))
        max_age_s = float(max_age_s)
    except (TypeError, ValueError):
        return None
    if source_ts > 100000000000.0:
        source_ts /= 1000.0
    now = time.time() if now is None else float(now)
    age_s = now - source_ts
    if (not math.isfinite(soc) or not math.isfinite(source_ts)
        or not math.isfinite(age_s) or not math.isfinite(max_age_s)
        or soc < 0.0 or soc > 100.0 or source_ts <= 0.0
        or age_s < -300.0):
        return None
    # Kanonische Altersregel: eine sitzungsgebundene Cloud-Fortschreibung gilt,
    # solange der Tracker sie bestätigt; sonst der Altersvertrag der Quelle.
    if explicit_max_age:
        if age_s > max(0.0, max_age_s):
            return None
    elif not vehicle_soc_rule_age_valid(vehicle, source, source_ts, now=now, config=config):
        return None
    return {"soc": soc, "source": source, "source_ts": source_ts, "age_s": age_s}


def _manual_soc_rule_sample(
    data,
    now=None,
    config=None,
    *,
    wb_id=None,
    selected_id="",
    profile_binding_required=True,
):
    """Bindet den Planer an den SoC-Anker statt an den Datei-Heartbeat."""
    if not isinstance(data, dict):
        return None
    if not profile_binding_required:
        # Nur die openWB Pro bindet Ladestände an ein Profil. An anderen Boxen
        # genügt die Zuordnung zum gewählten Auto, die unten geprüft wird.
        data = {key: value for key, value in data.items() if key != "soc_profile_bound"}

    if (
        ("soc_rule_confirmed" in data
         and data.get("soc_rule_confirmed") is not True)
        or _soc_record_vetoed(data)
    ):
        return None
    source = str(data.get("soc_source") or data.get("source") or "").strip()
    source_text = source.lower()
    if (
        not source_text
        or not vehicle_soc_source_trusted(source_text)
    ):
        return None
    machine_contract_source = bool(
        source_text.startswith("wallbox_estimated")
        or source_text not in CONFIRMED_MANUAL_SOC_SOURCES
    )
    if machine_contract_source and data.get("soc_rule_confirmed") is not True:
        return None
    if wb_id is not None:
        if data.get("plugged") is not True:
            return None
        if data.get("wb") not in (None, ""):
            raw_wb = data.get("wb")
            if isinstance(raw_wb, bool):
                return None
            try:
                if int(raw_wb) != int(wb_id):
                    return None
            except (TypeError, ValueError):
                return None
    selected_compact = "".join(
        char for char in str(selected_id or "").strip().lower()
        if char.isalnum()
    )
    if selected_compact:
        record_aliases = {
            compact
            for compact in (
                "".join(
                    char for char in str(data.get(key) or "").strip().lower()
                    if char.isalnum()
                )
                for key in (
                    "id", "profile_id", "car_id", "vehicle_id",
                    "cloud_vehicle_id", "rfid_tag",
                )
            )
            if compact
        }
        if selected_compact not in record_aliases:
            return None

    source_ts = None
    if "soc_source_ts" in data:
        source_ts = data.get("soc_source_ts")
        if source_ts in (None, ""):
            source_ts = data.get("raw_soc_ts")
    elif "raw_soc_ts" in data:
        source_ts = data.get("raw_soc_ts")
    elif source_text in CONFIRMED_MANUAL_SOC_SOURCES:
        # Nur die vier bekannten Nutzeraktionen dürfen ihren historischen
        # Aktionszeitpunkt aus ``ts`` beziehen. Ein zyklischer Maschinen-
        # Heartbeat ist niemals ein nachträglicher SoC-Quellanker.
        source_ts = data.get("ts")

    normalized = {
        "id": data.get("id") or data.get("car_id"),
        "mqtt_vehicle_origin": data.get("mqtt_vehicle_origin"),
        "mqtt_vehicle_id": data.get("mqtt_vehicle_id"),
        "soc": data.get("soc"),
        "soc_source": source,
        "soc_source_ts": source_ts,
        "soc_rule_confirmed": True,
    }
    for key in SESSION_ESTIMATE_KEYS:
        if key in data:
            normalized[key] = data[key]
    return _vehicle_soc_rule_sample(normalized, now=now, config=config)


def _eco_slot_timestamp(entry):
    """Return a 15-minute slot timestamp in seconds for an eco/tariff entry."""
    raw = entry.get("start_timestamp")
    if raw is None:
        raw = entry.get("ts", entry.get("timestamp", 0))
    try:
        raw = float(raw)
    except Exception:
        return None
    # epex_manager stores milliseconds, older helpers used seconds.
    if raw > 10_000_000_000:
        raw = raw / 1000.0
    slot_ts = int(raw)
    return (slot_ts // 900) * 900


def _clamp_eco_dirty_score(value):
    """Normalize eco score to 0.0 clean .. 1.0 dirty."""
    try:
        value = float(value)
    except Exception:
        return None
    if value > 1.0:
        value = value / 100.0
    return max(0.0, min(1.0, value))


def _slot_price_ct(slot):
    try:
        price = float(slot.get("price_ct"))
    except Exception:
        return None
    return price if math.isfinite(price) else None


def _read_schedule_file(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _remove_schedule_file(path, wb_id=None, reason=""):
    if not os.path.exists(path):
        return
    try:
        os.remove(path)
        if reason:
            logger.info("[Scheduler] WB%s: %s", wb_id or "?", reason)
    except Exception as e:
        logger.warning("[Scheduler] WB%s: Schedule konnte nicht gelöscht werden: %s", wb_id or "?", e)


def _config_changed_at():
    """Letzte Änderung der Einstellungen, die ``get_config`` liest.

    Oberfläche und Config-Editor speichern in der e3dc_v4.json; die alte
    e3dc.config.txt zählt mit, falls sie noch geändert wird.
    """
    mtimes = [os.path.getmtime(path) for path in (V4_CONFIG_FILE, CONFIG_FILE) if os.path.exists(path)]
    return max(mtimes) if mtimes else 0


def _first_time_after(ts, hour, minute):
    """Erste Uhrzeit ``hour:minute`` nach dem Zeitpunkt ``ts``."""
    start = datetime.datetime.fromtimestamp(ts)
    end = start.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return end if end > start else end + datetime.timedelta(days=1)


def _prices_changed_at():
    """Letzte Veröffentlichung der Preise (Börsenpreis und Tarifpreis)."""
    paths = [os.path.join(RAMDISK_DIR, name) for name in ("epex_daten.json", "eco_score.json")]
    mtimes = [os.path.getmtime(path) for path in paths if os.path.exists(path)]
    return max(mtimes) if mtimes else 0


def _clear_consumed_manual_plan(wb_id, reason=""):
    """Set manual wallbox planning hours to 0 after a concrete plan was used."""
    path = V4_CONFIG_FILE
    if not os.path.exists(path):
        return False
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        logger.warning("[Scheduler] WB%s: Config für Plan-Reset nicht lesbar: %s", wb_id or "?", e)
        return False
    if not isinstance(data, dict):
        return False

    keys = [
        f"wb{int(wb_id)}_plan_hours",
        f"wb{int(wb_id)}_wbhour",
        f"wb{int(wb_id)}_sofort",
    ]
    if int(wb_id) == 1:
        keys.extend(["wbhour", "Wbhour", "wb_sofort"])

    changed = False
    targets = [data]
    if isinstance(data.get("config"), dict):
        targets.append(data["config"])
    for target in targets:
        for key in keys:
            old = target.get(key)
            if old is not None and str(old).strip() != "0":
                target[key] = "0"
                changed = True
        # Always write the explicit per-wallbox key, so legacy global wbhour
        # cannot resurrect a consumed WB1 plan on the next scheduler pass.
        primary = f"wb{int(wb_id)}_plan_hours"
        if str(target.get(primary, "")).strip() != "0":
            target[primary] = "0"
            changed = True

    if not changed:
        return False
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        try:
            if _CANDIDATE_MODE:
                os.chmod(path, 0o600)
            elif os.path.abspath(path) == os.path.abspath(V4_CONFIG_FILE):
                apply_config_secret_permissions(path, data=data if isinstance(data, dict) else None)
            else:
                os.chmod(path, 0o664)
        except Exception:
            pass
        logger.info("[Scheduler] WB%d: Ladeplanung auf 0 gesetzt%s", int(wb_id), f" - {reason}" if reason else ".")
        return True
    except Exception as e:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        logger.warning("[Scheduler] WB%s: Plan-Reset konnte nicht gespeichert werden: %s", wb_id or "?", e)
        return False


def _write_schedule_file(path, slots, wb_id=None, combined=False):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(slots, f)
    except Exception as e:
        label = "kombinierten Plan" if combined else "Plan"
        logger.error("[Scheduler] Fehler beim Schreiben des %s: %s", label, e)
        return False
    try:
        os.chmod(path, 0o600 if _CANDIDATE_MODE else 0o664)
    except PermissionError:
        # Datei kann von www-data angelegt sein. Solange das Schreiben gelang,
        # ist das kein Planungsfehler und soll nicht jede Runde den Log fuellen.
        logger.debug("[Scheduler] chmod übersprungen für %s", path)
    except Exception as e:
        logger.debug("[Scheduler] chmod für %s nicht möglich: %s", path, e)
    return True


def _schedule_has_current_or_future_slot(slots, current_ts):
    for slot in slots or []:
        try:
            slot_ts = int(slot.get("ts", 0))
        except Exception:
            continue
        if slot_ts + 900 > current_ts:
            return True
    return False


def _schedule_belongs_to_window(slots, von_ts, bis_ts):
    """True, wenn mindestens ein Slot im aktuellen Fenster [von_ts, bis_ts) liegt.

    Bei täglicher Wiederholung entscheidet nicht die Uhrzeit, sondern die
    Fensterinstanz: Solange ein verbrauchter Plan noch zum laufenden Fenster
    gehört, bleibt er liegen (kein zweites Laden im selben Fenster). Erst wenn
    das Fenster auf den nächsten Tag gerollt ist, wird neu geplant.
    """
    for slot in slots or []:
        try:
            slot_ts = int(slot.get("ts", 0))
        except Exception:
            continue
        if von_ts <= slot_ts < bis_ts:
            return True
    return False


def _current_schedule_slots(slots, current_ts):
    active = []
    for slot in slots or []:
        try:
            slot_ts = int(slot.get("ts", 0))
        except Exception:
            continue
        if slot_ts <= current_ts < slot_ts + 900:
            active.append(dict(slot))
    return active


def _merge_running_schedule_hysteresis(old_slots, selected_slots, all_slots, current_ts, total_slots_needed, wb_id):
    """Keep a running planned charge alive when a user only extends/overlaps it."""
    active_old = _current_schedule_slots(old_slots, current_ts)
    if not active_old:
        return selected_slots, False

    allowed_ts = set()
    for slot in all_slots or []:
        try:
            allowed_ts.add(int(slot.get("ts", 0)))
        except Exception:
            continue

    active_old = [
        slot for slot in active_old
        if int(slot.get("ts", 0) or 0) in allowed_ts
    ]
    if not active_old:
        return selected_slots, False

    old_future = []
    for slot in old_slots or []:
        try:
            slot_ts = int(slot.get("ts", 0))
        except Exception:
            continue
        if slot_ts + 900 <= current_ts or slot_ts not in allowed_ts:
            continue
        old_future.append(dict(slot))

    # If the new request is an extension or equivalent window, preserve all
    # still-open old slots. If it is shorter, preserve at least the active slot
    # so the car is not toggled by a harmless UI save inside the same window.
    preserved = old_future if len(old_future) <= max(1, int(total_slots_needed or 0)) else active_old
    if not preserved:
        return selected_slots, False

    merged = []
    used_ts = set()
    for source in (preserved, selected_slots):
        for slot in source or []:
            try:
                slot_ts = int(slot.get("ts", 0))
            except Exception:
                continue
            if slot_ts in used_ts:
                continue
            copy = dict(slot)
            copy.pop("ai_score", None)
            copy["wb_id"] = wb_id
            merged.append(copy)
            used_ts.add(slot_ts)

    target_count = max(len(preserved), int(total_slots_needed or 0))
    if len(merged) > target_count:
        merged = merged[:target_count]
    merged = sorted(merged, key=lambda item: int(item.get("ts", 0)))
    active_ts = {int(slot.get("ts", 0) or 0) for slot in active_old}
    if not active_ts.issubset({int(slot.get("ts", 0) or 0) for slot in merged}):
        for slot in active_old:
            slot_ts = int(slot.get("ts", 0) or 0)
            if slot_ts not in {int(item.get("ts", 0) or 0) for item in merged}:
                copy = dict(slot)
                copy.pop("ai_score", None)
                copy["wb_id"] = wb_id
                merged.append(copy)
        merged = sorted(merged, key=lambda item: int(item.get("ts", 0)))
    return merged, True


# ---------------------------------------------------------------------------
# Battery-Care Scoring (Just-In-Time)
# ---------------------------------------------------------------------------
def _score_slots_battery_care(slots, bis_dt):
    """
    Berechnet den AI-Score fuer jeden Slot nach dem Battery-Care Algorithmus.

    Aus ai_scheduler.py (Originalkonzept):
    - Je naeher ein Slot an der Abfahrtszeit liegt, desto "billiger" erscheint
      er dem Algorithmus (JIT-Bonus).
    - Dadurch ladet das System bei gleichem Preis lieber 05:00 als 02:00 Uhr
      (Just-In-Time), was eine waeremere Batterie zum Abfahrtszeitpunkt ergibt.
    - JIT-Bonus ist bewusst klein, damit guenstigere Preise immer Vorrang haben.

    Formel: ai_score = base_price + (hours_to_departure * JIT_BONUS_CT_PER_H)
    -> kleinerer Score = bevorzugt.
    """
    departure_ts = int(bis_dt.timestamp())

    for slot in slots:
        slot_ts  = slot['ts']
        base_price = slot['price_ct']
        hours_to_departure = max(0.0, (departure_ts - slot_ts) / 3600.0)

        # Naehere Slots haben weniger "virtuelle Kosten" -> werden bevorzugt
        slot['ai_score'] = base_price + (hours_to_departure * JIT_BONUS_CT_PER_H)

    return slots


# ---------------------------------------------------------------------------
# Hauptfunktion: Schedule generieren
# ---------------------------------------------------------------------------
def generate_native_charging_schedule(config, wb_id=None):
    """
    Erstellt einen optimierten 15-Minuten Ladefahrplan (native_wallbox_schedule.json).

    Zwei-Phasen Battery-Care Strategie:
    - Phase 1 (Bulk):       Guenstigste Slots (nach JIT-Score) fuer den Grossteil.
    - Phase 2 (Pre-Cond.):  Slots kurz vor Abfahrt fuer die letzten ~15% des Bedarfs.

    Ein Plan mit laufendem oder künftigem Viertel wird nur neu berechnet, wenn
    - die Config neuer ist, ODER
    - die SoC-Datei neuer ist oder das Auto danach angesteckt wurde
      (nur "Ziel-SoC berechnet Dauer"), ODER
    - neue Preise vorliegen und noch kein Viertel des Plans begonnen hat (nur
      dynamischer Tarif mit Zeitfenster; einmal je Veröffentlichung).
    """
    if wb_id is None:
        combined_file = os.path.join(RAMDISK_DIR, "native_wallbox_schedule.json")
        all_slots = []
        for _wb_id in (1, 2):
            if _wb_id == 2:
                if not _wb2_configured_or_discovered(config):
                    # Der Einzelpfad entfernt auch einen noch vorhandenen
                    # WB2-Altplan. Fehlend/leer ist nur mit dem frischen
                    # Runtime-Vertrag eine vorhandene Wallbox.
                    generate_native_charging_schedule(config, wb_id=2)
                    continue
            all_slots.extend(generate_native_charging_schedule(config, wb_id=_wb_id) or [])

        all_slots = sorted(all_slots, key=lambda x: (int(x.get("ts", 0)), int(x.get("wb_id", 1))))
        if not all_slots:
            if os.path.exists(combined_file):
                _remove_schedule_file(combined_file)
            return []

        try:
            if os.path.exists(combined_file):
                old_slots = _read_schedule_file(combined_file)
                if old_slots == all_slots:
                    return all_slots
        except Exception:
            pass

        _write_schedule_file(combined_file, all_slots, combined=True)
        return all_slots

    wb_id = int(wb_id or 1)
    schedule_file = os.path.join(RAMDISK_DIR, f"native_wallbox_schedule_wb{wb_id}.json")
    if wb_id == 2 and not _wb2_configured_or_discovered(config):
        if os.path.exists(schedule_file):
            _remove_schedule_file(
                schedule_file,
                reason="Wallbox 2 ist nicht eindeutig vorhanden - alten Schedule gelöscht.",
            )
        return []

    smart_enable   = str(config.get(f"wb{wb_id}_smart_wbhour_enable", config.get("smart_wbhour_enable", "0"))).strip().lower() in ("1", "true", "yes")
    wb_native      = str(config.get("wb_native_enable", "0")).strip().lower() in ("1", "true", "yes")
    native_type_key = "wb_native_type2" if wb_id == 2 else "wb_native_type"
    wb_native_type = str(config.get(f"wb{wb_id}_type", config.get(native_type_key, config.get("wb_native_type", "")))).strip().lower()

    def _parse_int(value, default=0):
        try:
            return int(float(str(value or default).replace(",", ".")))
        except Exception:
            return default

    def _parse_float(value, default=0.0):
        try:
            return float(str(value if value is not None and str(value).strip() != "" else default).replace(",", "."))
        except Exception:
            return default

    def _vehicle_value(name, default):
        # Fahrzeugwert je Größe: nicht leerer wb{n}_*-Wert, sonst nicht leerer
        # globaler car_*-Rückfall, sonst Standardwert. Leer gilt als fehlend;
        # nichtleere ungültige Werte bleiben wie bisher ein Fehler.
        for key in (f"wb{wb_id}_{name}", f"car_{name}"):
            if key in config and str(config[key]).strip() != "":
                return config[key]
        return default

    wb_mode_raw = config.get(f"wb{wb_id}_mode", config.get("wb_mode", None))
    wb_mode_explicit = wb_mode_raw is not None and str(wb_mode_raw).strip() != ""
    wb_mode = _parse_int(wb_mode_raw, 0) if wb_mode_explicit else None
    if wb_mode_explicit and wb_mode in MODES_WITHOUT_GRID_PLAN:
        if os.path.exists(schedule_file):
            _remove_schedule_file(schedule_file, wb_id, "Betriebsart ohne geplantes Netzladen - alten Schedule gelöscht.")
        return []

    NATIVE_TYPES = {'openwb', 'openwb_pro', 'go-e', 'e3dc', 'e3dc_auto', 'e3dc_efy', 'e3dc_easy_connect', 'e3dc_multi', 'e3dc_multi_connect', 'e3dc_multi_connect_ii', 'dummy'}
    use_native_soc_path = wb_native and wb_native_type in NATIVE_TYPES
    # Native Systeme duerfen den Fahrzeug-SoC liefern, aber ein automatischer
    # Zielplan entsteht nur, wenn die Smart-Zielplanung explizit aktiv ist.
    use_smart_soc       = smart_enable
    wb_car_id           = str(config.get(f"wb{wb_id}_car_id", "")).strip()
    target_unit         = str(_vehicle_value("target_unit", "soc")).strip().lower()
    if target_unit not in ("soc", "kwh"):
        target_unit = "soc"
    no_vehicle_selected = wb_car_id in ("__none", "no_vehicle", "kein_fahrzeug")
    if use_smart_soc and no_vehicle_selected and target_unit != "kwh":
        logger.info(f"[Scheduler] WB{wb_id}: Kein Fahrzeug ausgewählt - keine automatische SoC-Ladeplanung.")
        use_smart_soc = False

    legacy_hours = config.get("wbhour", config.get("Wbhour", 0)) if wb_id == 1 else 0
    manual_wbhour_cfg = _parse_int(
        config.get(f"wb{wb_id}_plan_hours", config.get(f"wb{wb_id}_wbhour", legacy_hours)),
        0
    )
    if manual_wbhour_cfg >= 99:
        _clear_consumed_manual_plan(wb_id, reason="Veralteter Sofortplan entfernt.")
        _remove_schedule_file(schedule_file, wb_id)
        manual_wbhour_cfg = 0
    planning_enabled = use_smart_soc or manual_wbhour_cfg > 0
    if not planning_enabled:
        if os.path.exists(schedule_file):
            try:
                os.remove(schedule_file)
                logger.info("[Scheduler] WB%d: Kein Ladeplan aktiv - alten Schedule gelöscht.", wb_id)
            except Exception:
                pass
        return []

    wbhour      = 0
    current_soc = None
    target_soc  = 80.0
    target_kwh  = 0.0
    capacity    = 72.0
    charge_kw   = 11.0

    # -----------------------------------------------------------------------
    # wbhour aus SoC-Daten berechnen (nativer / smarter Pfad)
    # -----------------------------------------------------------------------
    if use_smart_soc:
        try:
            target_soc = float(_vehicle_value("target_soc", 80))
            capacity   = float(_vehicle_value("capacity", 72.0))
            charge_kw  = float(_vehicle_value("charge_power", 11.0))
            if charge_kw <= 0:
                charge_kw = 11.0
            if target_unit == "kwh":
                target_kwh = max(0.0, _parse_float(
                    _vehicle_value("target_kwh", 0.0),
                    0.0,
                ))
                # Direct kWh planning intentionally does not need a vehicle SoC.
                # Reuse the existing SoC formula without reading fallback SoC files.
                current_soc = 0.0
                target_soc = 100.0 if target_kwh > 0 else 0.0
                capacity = target_kwh / 1.10 if target_kwh > 0 else capacity

            # Fallback-Kette fuer IST-SoC
            # 1. manuel_soc_wb1.json (openWB MQTT oder manuelle UI-Eingabe)
            for soc_file in [
                os.path.join(RAMDISK_DIR, f"manual_soc_wb{wb_id}.json"),
                "/var/www/html/tmp/manual_soc.json" if wb_id == 1 and not _CANDIDATE_MODE else "",
            ]:
                if not soc_file:
                    continue
                if os.path.exists(soc_file):
                    try:
                        with open(soc_file) as f:
                            soc_data = json.load(f)
                        sample = _manual_soc_rule_sample(
                            soc_data,
                            config=config,
                            wb_id=wb_id,
                            selected_id=wb_car_id,
                            profile_binding_required=wb_native_type == "openwb_pro",
                        )
                        if sample is not None:
                            current_soc = sample["soc"]
                            _note_held_vehicle_soc(wb_id, sample, soc_data)
                            logger.debug(
                                f"[Scheduler] SoC aus {os.path.basename(soc_file)}: "
                                f"{current_soc:.1f}% "
                                f"({sample['source']}, "
                                f"Alter: {sample['age_s'] / 3600:.1f}h)"
                            )
                            break
                    except Exception:
                        pass

            # Persistente Konfigurationswerte besitzen weder eine SoC-Quelle
            # noch einen Quellzeitpunkt und bleiben deshalb reine Anzeige-
            # bzw. Eingabehistorie. Regelwirksam wird nur der transaktional
            # erzeugte Manual-Datensatz aus der UI.

            # 3. Spezifisches Fahrzeug via wbX_car_id aus vehicles.json
            if current_soc is None:
                if wb_car_id and wb_car_id not in ("none", "__none"):
                    veh_file = os.path.join(RAMDISK_DIR, "vehicles.json")
                    if os.path.exists(veh_file):
                        try:
                            with open(veh_file) as f:
                                v_data = json.load(f)

                            v_list = v_data.get('vehicles', []) if isinstance(v_data, dict) else v_data
                            bound = [
                                (v, _vehicle_soc_rule_sample(
                                    v,
                                    config=config,
                                    wb_id=wb_id,
                                    selected_id=wb_car_id,
                                    vehicles=v_list,
                                ))
                                for v in v_list
                                if isinstance(v, dict)
                            ]
                            bound = [(v, sample) for v, sample in bound if sample is not None]
                            if len(bound) == 1:
                                v, sample = bound[0]
                                current_soc = sample["soc"]
                                logger.info(
                                    f"[Scheduler] WB{wb_id}: Spezifischer SoC aus vehicles.json: "
                                    f"{current_soc}% ({sample['source']}, "
                                    f"{sample['age_s'] / 3600:.1f}h)"
                                )
                        except Exception:
                            pass

            # 4. Verifizierter Bluelink-/MQTT-Cache-Fallback
            if current_soc is None and not wb_car_id:
                for bl_file in [
                    os.path.join(RAMDISK_DIR, "bluelink_soc.json"),
                    os.path.join(RAMDISK_DIR, "car_soc.json"),
                ]:
                    if os.path.exists(bl_file):
                        try:
                            with open(bl_file) as f:
                                bl = json.load(f)
                            if "soc" not in bl and "battery_soc" in bl:
                                bl = dict(bl)
                                bl["soc"] = bl.get("battery_soc")
                            sample = _manual_soc_rule_sample(
                                bl,
                                config=config,
                            )
                            if sample is not None:
                                current_soc = sample["soc"]
                                logger.info(
                                    f"[Scheduler] SoC aus Fallback-Cache "
                                    f"{os.path.basename(bl_file)}: {current_soc}% "
                                    f"({sample['source']}, "
                                    f"Alter: {sample['age_s'] / 3600:.1f}h)"
                                )
                                break
                        except Exception:
                            pass

                # 4b. Letztes Fallback: Erstes Fahrzeug in vehicles.json nehmen
                if current_soc is None:
                    veh_file = os.path.join(RAMDISK_DIR, "vehicles.json")
                    if os.path.exists(veh_file):
                        try:
                            with open(veh_file) as f:
                                v_data = json.load(f)
                            v_list = v_data.get('vehicles', []) if isinstance(v_data, dict) else v_data
                            v = _single_vehicle_fallback(v_list)
                            if v is not None:
                                sample = _vehicle_soc_rule_sample(
                                    v,
                                    config=config,
                                    wb_id=wb_id,
                                    vehicles=v_list,
                                )
                                if sample is not None:
                                    current_soc = sample["soc"]
                                    logger.info(
                                        "[Scheduler] Fallback-SoC aus vehicles.json "
                                        f"(einziges Fahrzeug): {current_soc}% "
                                        f"({sample['source']}, {sample['age_s'] / 3600:.1f}h)"
                                    )
                        except Exception:
                            pass

            # 4. Pessimistischer Fallback: 0% (laedt bis Ziel-SoC komplett durch)
            if current_soc is None:
                current_soc = 0.0
                _note_missing_vehicle_soc(wb_id, _wallbox_plug_state(wb_id))

            soc_delta  = max(0.0, target_soc - current_soc)
            needed_kwh = (soc_delta / 100.0) * capacity * 1.10   # +10% Ladeverlust
            wbhour     = int(math.ceil(needed_kwh / charge_kw)) if needed_kwh > 0 else 0
            if target_unit == "kwh":
                logger.debug(
                    f"[Scheduler] WB{wb_id}: Lademenge={target_kwh:.1f} kWh, "
                    f"Ladeleistung={charge_kw:.1f} kW -> wbhour={wbhour}h"
                )
            else:
                logger.debug(
                    f"[Scheduler] IST={current_soc:.1f}%, ZIEL={target_soc:.1f}%, "
                    f"Bedarf={needed_kwh:.1f} kWh -> wbhour={wbhour}h"
                )
            # Abort-Flag: NUR Auto-SoC-Planung pausieren (nicht manuelle wbhour-Eingaben!)
            abort_flag = os.path.join(RAMDISK_DIR, "native_schedule_aborted.flag")
            if os.path.exists(abort_flag):
                logger.info("[Scheduler] Abort-Flag: Automatische SoC-Planung pausiert.")
                wbhour = 0

        except Exception as e:
            logger.warning(f"[Scheduler] Fehler bei wbhour-Berechnung: {e}")
            wbhour = 0

    else:
        # Manuell: wbhour direkt aus Config lesen (gesetzt durch UI-Slider oder C++ energy_manager)
        # Abort-Flag greift hier NICHT - manuelle Eingaben werden immer respektiert!
        try:
            wbhour = manual_wbhour_cfg
        except Exception:
            wbhour = 0

    # -----------------------------------------------------------------------
    # Kein Ladebedarf -> Schedule loeschen
    # -----------------------------------------------------------------------
    if wbhour <= 0:
        _remove_schedule_file(schedule_file, wb_id)
        return []


    # -----------------------------------------------------------------------
    # Preisquellen laden. Wiederkehrende Tarife besitzen eine vollständige,
    # lokal konfigurierte Tagesachse. Dynamische Tarife dürfen dagegen nur
    # tatsächlich vorhandene Markt-/Abrechnungsslots verwenden.
    # -----------------------------------------------------------------------
    recurring_tariff_axis = _uses_recurring_tariff_axis(config)
    prices_mtime = _prices_changed_at()
    epex_file = os.path.join(RAMDISK_DIR, "epex_daten.json")
    epex_data = []
    if os.path.exists(epex_file):
        try:
            with open(epex_file, "r") as f:
                raw_epex_data = json.load(f)
            if isinstance(raw_epex_data, list):
                epex_data = raw_epex_data
        except Exception:
            epex_data = []
    if not recurring_tariff_axis and not epex_data:
        logger.warning(
            "[Scheduler] WB%d: Dynamischer Tarif ohne gültige zukünftige Preisdaten.",
            wb_id,
        )
        return []

    # Leerstring-sicherer Parse: Wenn UI-Felder geleert wurden, steht ein '' in der Config.
    # float('') wirft ValueError -> daher or-Fallback auf Default-Wert.
    _awmwst_raw       = config.get("awmwst", "")
    _awnebenkosten_raw = config.get("awnebenkosten", "")
    try:
        awmwst        = float(_awmwst_raw) if str(_awmwst_raw).strip() != "" else 19.0
    except (ValueError, TypeError):
        awmwst        = 19.0
    try:
        awnebenkosten = float(_awnebenkosten_raw) if str(_awnebenkosten_raw).strip() != "" else 15.915
    except (ValueError, TypeError):
        awnebenkosten = 15.915

    wbvon_default = config.get("wbvon", config.get("Wbvon", "00:00")) if wb_id == 1 else "00:00"
    wbbis_default = config.get("wbbis", config.get("Wbbis", "23:59")) if wb_id == 1 else "07:00"
    wbvon = config.get(f"wb{wb_id}_wbvon", wbvon_default)
    wbbis = config.get(f"wb{wb_id}_wbbis", wbbis_default)
    no_time_limit = str(config.get("wb_no_time_limit", "0")).strip() in ("1", "true", "yes")
    start_now = str(wbvon).strip().lower() in ("now", "jetzt")
    # Sentinel: wbvon=0 UND wbbis=0 = kein Zeitfenster (24h/Octopus Modus)
    try:
        if start_now:
            von_h, von_m = 0, 0
        else:
            von_h, von_m = map(int, str(wbvon).replace('"', '').split(':'))
        bis_h, bis_m = map(int, str(wbbis).replace('"', '').split(':'))
    except Exception:
        von_h, von_m = 0,  0
        bis_h, bis_m = 23, 59
    if von_h == 0 and von_m == 0 and bis_h == 0 and bis_m == 0:
        no_time_limit = True

    # Bei dynamischem Tarif steckt der Börsenpreis schon im Slotpreis; dort sortiert der Index nicht mit.
    eco_mode = (
        not supports_spot_market_prices(config)
        and str(config.get(f"wb{wb_id}_native_eco", config.get("wb_native_eco", "0"))).strip() == "1"
    )

    # Tägliche Wiederholung: Ein manueller Stundenplan wird nach dem Fenster
    # nicht auf 0 h zurückgesetzt, sondern für das nächste Fenster neu
    # berechnet. Das gilt nur für ein festes Zeitfenster mit Startuhrzeit;
    # "Jetzt" und das 24h-Rollfenster kennen keine
    # Fensterinstanz, die sich wiederholen könnte.
    plan_repeat = str(config.get(f"wb{wb_id}_plan_repeat", "0")).strip().lower() in ("1", "true", "yes")
    repeat_active = bool(
        plan_repeat
        and not use_smart_soc
        and manual_wbhour_cfg > 0
        and not start_now
        and not no_time_limit
    )
    # 00:00 bis 23:59 lässt den ganzen Tag offen und gilt wie „Kein Zeitfenster“: günstigste Stunden ohne feste
    # Fertig-Uhrzeit. Nur mit täglicher Wiederholung bleibt es ein Fenster je Kalendertag.
    if not start_now and not repeat_active and (von_h, von_m, bis_h, bis_m) == (0, 0, 23, 59):
        no_time_limit = True

    # -----------------------------------------------------------------------
    # Tarif- und Eco-Daten laden.
    # epex_daten.json enthaelt den Rohmarktpreis. Fuer Octopus Heat/statische
    # Tarife ist aber billing_price aus eco_score.json die Nutzerwirklichkeit.
    # -----------------------------------------------------------------------
    eco_scores = {}
    tariff_prices = {}
    eco_file = os.path.join(RAMDISK_DIR, "eco_score.json")
    if os.path.exists(eco_file):
        try:
            with open(eco_file, encoding="utf-8") as f:
                eco_data = json.load(f)
            for entry in eco_data:
                slot_ts = _eco_slot_timestamp(entry)
                if slot_ts is None:
                    continue

                if entry.get("billing_price") is not None:
                    try:
                        tariff_prices[slot_ts] = float(entry.get("billing_price"))
                    except Exception:
                        pass

                if eco_mode:
                    dirty_score = None
                    if entry.get("score") is not None or entry.get("eco_score") is not None:
                        dirty_score = _clamp_eco_dirty_score(entry.get("score", entry.get("eco_score")))
                    elif entry.get("pure_eco_score") is not None:
                        clean_score = _clamp_eco_dirty_score(entry.get("pure_eco_score"))
                        dirty_score = None if clean_score is None else 1.0 - clean_score
                    elif entry.get("optimization_score") is not None:
                        clean_score = _clamp_eco_dirty_score(entry.get("optimization_score"))
                        dirty_score = None if clean_score is None else 1.0 - clean_score
                    if dirty_score is not None:
                        eco_scores[slot_ts] = dirty_score

            if tariff_prices:
                logger.debug("[Scheduler] %d Tarifpreise aus eco_score.json geladen.", len(tariff_prices))
            if eco_mode:
                logger.debug("[Scheduler] Eco-Modus aktiv: %d Eco-Score Einträge geladen.", len(eco_scores))
        except Exception as e:
            logger.warning("[Scheduler] Eco-/Tarif-Datei nicht lesbar: %s", e)

    now    = datetime.datetime.now()
    window_rolled_after_expiry = False
    # Letztes Anstecken aus der Laufzeitkonfiguration des Managers: 0 = nicht angesteckt, None = unbekannt.
    plugged_since = config.get(f"_wb{wb_id}_plugged_since_ts")

    if no_time_limit:
        # Kein Zeitfenster: rollendes 48h Fenster ab jetzt (guenstigste Stunden 24/7)
        von_dt = now - datetime.timedelta(hours=1)
        bis_dt = now + datetime.timedelta(hours=48)
        logger.debug("[Scheduler] Kein Zeitfenster aktiv: 48h Rolling Window.")
    elif start_now:
        # "Jetzt" ist ein rollender Startanker: nie in die Vergangenheit planen,
        # aber den laufenden 15-Minuten-Slot noch beruecksichtigen.
        von_dt = now - datetime.timedelta(minutes=15)
        bis_dt = now.replace(hour=bis_h, minute=bis_m, second=0, microsecond=0)
        if use_smart_soc:
            # Der Zielplan gilt je Anstecken bis zur nächsten Fertig-Uhrzeit, danach erst wieder
            # nach neuem Anstecken oder Speichern. Ein unbekannter Ansteckzeitpunkt zählt als jetzt.
            beginn = max(_config_changed_at() - 60, now.timestamp() if plugged_since is None else plugged_since)
            bis_dt = _first_time_after(beginn, bis_h, bis_m)
            if now >= bis_dt:
                _remove_schedule_file(schedule_file, wb_id, "Fertig-Uhrzeit %s erreicht - nächster Plan nach dem Anstecken." % wbbis)
                return []
        elif now >= bis_dt:
            # Gespeichert nach der Fertig-Uhrzeit von heute: Das Fenster endet morgen.
            if _config_changed_at() <= bis_dt.timestamp() + 60:
                _clear_consumed_manual_plan(
                    wb_id,
                    "Ladefenster %s-%s ist abgelaufen - Plan verbraucht." % (wbvon, wbbis),
                )
                _remove_schedule_file(
                    schedule_file,
                    wb_id,
                    "Ladefenster %s-%s ist abgelaufen - Plan verbraucht." % (wbvon, wbbis),
                )
                return []
            bis_dt += datetime.timedelta(days=1)
    else:
        von_dt = now.replace(hour=von_h, minute=von_m, second=0, microsecond=0)
        bis_dt = now.replace(hour=bis_h, minute=bis_m, second=0, microsecond=0)

        if (von_h, von_m) > (bis_h, bis_m):
            if (now.hour, now.minute) < (bis_h, bis_m):
                von_dt -= datetime.timedelta(days=1)
            else:
                bis_dt += datetime.timedelta(days=1)

        if now > bis_dt:
            von_dt += datetime.timedelta(days=1)
            bis_dt += datetime.timedelta(days=1)
            window_rolled_after_expiry = True

    von_ts = int(von_dt.timestamp())
    bis_ts = int(bis_dt.timestamp())

    # Ein erzeugter Plan ist eine konkrete Slot-Auswahl, kein alle 5 Minuten
    # neu zu fuellender Restbedarf. Sonst wird aus "1h bis 06:00" im laufenden
    # Fenster immer wieder "noch 1h" und die Wallbox laedt bis zum Fensterende.
    old_slots_for_continuity = []
    if os.path.exists(schedule_file):
        try:
            config_mtime = os.path.getmtime(CONFIG_FILE) if os.path.exists(CONFIG_FILE) else 0
            soc_path = os.path.join(RAMDISK_DIR, f"manual_soc_wb{wb_id}.json")
            soc_mtime = max(os.path.getmtime(soc_path) if os.path.exists(soc_path) else 0, plugged_since or 0)
            # A manual hour plan is a concrete slot order. Vehicle SoC updates
            # during charging must not turn "1h planned" into a freshly
            # recalculated "still 1h to go". Only Smart/target-SoC planning may
            # adapt to a newer measured SoC.
            newest_input = max(config_mtime, soc_mtime) if use_smart_soc else config_mtime
            file_mtime = os.path.getmtime(schedule_file)
            old_slots = _read_schedule_file(schedule_file)
            old_slots_for_continuity = old_slots
            current_ts = int(now.timestamp())
            # Neue Preise (etwa die des Folgetags) zählen, solange kein Viertel begonnen hat.
            # Die Preisdateien erscheinen auch bei gleichen Preisen neu: je Stand einmal rechnen.
            if (
                old_slots
                and not recurring_tariff_axis
                and not no_time_limit
                and min(int(slot["ts"]) for slot in old_slots) > current_ts
                and prices_mtime != _planned_prices_mtime.get(schedule_file)
            ):
                newest_input = max(newest_input, prices_mtime)
            if old_slots and file_mtime >= newest_input:
                if _schedule_has_current_or_future_slot(old_slots, current_ts):
                    return old_slots
                if repeat_active and _schedule_belongs_to_window(old_slots, von_ts, bis_ts):
                    # Der Plan dieses Fensters ist erledigt; bis zum nächsten
                    # Fenster bleibt er als verbrauchter Beleg liegen, damit im
                    # selben Fenster nicht erneut geladen wird.
                    return old_slots
                if repeat_active:
                    _remove_schedule_file(
                        schedule_file,
                        wb_id,
                        "Ladefenster %s-%s abgeschlossen - tägliche Wiederholung: "
                        "Plan für das nächste Fenster wird neu berechnet." % (wbvon, wbbis),
                    )
                    old_slots_for_continuity = []
                elif manual_wbhour_cfg > 0:
                    _clear_consumed_manual_plan(
                        wb_id,
                        "alle geplanten Slots abgeschlossen - Plan verbraucht.",
                    )
                    _remove_schedule_file(
                        schedule_file,
                        wb_id,
                        "Alle geplanten Slots abgeschlossen - Plan verbraucht.",
                    )
                    return []
        except Exception:
            pass

    # -----------------------------------------------------------------------
    # Alle 15-min Slots im Ladefenster zusammenstellen. Der Marktpreis bleibt
    # eine eigene optionale Evidenz und wird niemals durch einen Tarifpreis
    # ersetzt. Für statische, Octopus-Heat- und Spezialtarife kann deshalb auch
    # ein morgiges Fenster geplant werden, bevor neue EPEX-Slots vorliegen.
    # -----------------------------------------------------------------------
    market_prices_by_slot = {}
    for entry in epex_data:
        try:
            e_start = int(float(entry["start_timestamp"]) / 1000)
            e_end = int(float(entry["end_timestamp"]) / 1000)
            price_raw = float(entry.get("marketprice"))
        except Exception:
            continue
        market_price_ct = (price_raw / 10.0) * (1.0 + (awmwst / 100.0)) + awnebenkosten

        cur = e_start
        while cur < e_end:
            if von_ts <= cur < bis_ts:
                slot_ts_q = (cur // 900) * 900
                market_prices_by_slot[slot_ts_q] = market_price_ct
            cur += 900

    all_slots = []
    if recurring_tariff_axis:
        first_slot_ts = ((von_ts + 899) // 900) * 900
        for slot_ts in range(first_slot_ts, bis_ts, 900):
            runtime_tariff_price = tariff_prices.get(slot_ts)
            if runtime_tariff_price is None:
                runtime_tariff_price = configured_billing_price_for_timestamp(
                    config,
                    now_ts=slot_ts,
                )
                price_source = "configured_tariff"
            else:
                price_source = "runtime_tariff"
            try:
                price_ct = float(runtime_tariff_price)
            except Exception:
                continue
            if not math.isfinite(price_ct):
                continue
            market_price_ct = market_prices_by_slot.get(slot_ts)
            all_slots.append({
                "ts": slot_ts,
                "price_ct": price_ct,
                "market_price_ct": market_price_ct,
                "price_source": price_source,
                "mode": "auto",
            })
    else:
        for slot_ts in sorted(market_prices_by_slot):
            market_price_ct = market_prices_by_slot[slot_ts]
            price_ct = tariff_prices.get(
                slot_ts,
                tariff_prices.get(
                    slot_ts - 900,
                    tariff_prices.get(slot_ts + 900, market_price_ct),
                ),
            )
            try:
                price_ct = float(price_ct)
            except Exception:
                continue
            if not math.isfinite(price_ct):
                continue
            all_slots.append({
                "ts": slot_ts,
                "price_ct": price_ct,
                "market_price_ct": market_price_ct,
                "price_source": "runtime_tariff" if slot_ts in tariff_prices else "dynamic_market",
                "mode": "auto",
            })

    if not all_slots:
        logger.warning(
            "[Scheduler] WB%d: Keine gültigen Tarif-/Preisslots im Fenster %s-%s gefunden.",
            wb_id,
            wbvon,
            wbbis,
        )
        return []

    try:
        price_limit = float(config.get("wallbox_price_limit_ct", config.get("dvcarlimit", 0)) or 0)
    except Exception:
        price_limit = 0.0
    if price_limit > 0:
        logger.debug(
            "[Scheduler] WB%d: Preislimit %.1f ct/kWh wirkt nur für Modus 5; geplante Ladefenster bleiben gültig.",
            wb_id,
            price_limit,
        )

    # -----------------------------------------------------------------------
    # Battery-Care: JIT-Score + Eco-Bonus berechnen
    # -----------------------------------------------------------------------
    # Abgelaufene Viertel laden nichts mehr und zählen nicht zum Bedarf. Nur im Stundenplan
    # gelten die des bisherigen Plans als schon geladene Zeit.
    geladen = set() if use_smart_soc else {int(slot["ts"]) for slot in old_slots_for_continuity}
    all_slots = [slot for slot in all_slots if slot["ts"] + 900 > now.timestamp() or slot["ts"] in geladen]
    all_slots = _score_slots_battery_care(all_slots, bis_dt)

    # Eco-Modifikation: Guter Eco-Score reduziert den ai_score (= wird bevorzugt)
    # Eco-Score 0.0 = maximal oekologisch (+0 Bonus), 1.0 = maximal dreckig (+5ct Malus)
    # Der Malus verschiebt max. 5ct des Preissignals -> Preis hat immer noch Vorrang!
    if eco_mode and eco_scores:
        ECO_WEIGHT_CT = 5.0  # max. 5 ct/kWh Eco-Malus fuer schmutzigen Strom
        for slot in all_slots:
            slot_ts_q = (slot['ts'] // 900) * 900
            # Naechsten verfuegbaren Eco-Score suchen (+/- 15min Toleranz)
            eco_val = eco_scores.get(slot_ts_q,
                      eco_scores.get(slot_ts_q - 900,
                      eco_scores.get(slot_ts_q + 900, None)))
            if eco_val is not None:
                slot['ai_score'] += eco_val * ECO_WEIGHT_CT  # hoher Score = teurer
        logger.debug("[Scheduler] Eco-Bonus angewendet (max %.1f ct/kWh Gewicht).", ECO_WEIGHT_CT)

    total_slots_needed = wbhour * 4  # 4x15min = 1h

    # --- Phase 2: Pre-Conditioning (kurz vor Abfahrt laden) -----------------
    pre_cond_needed = max(1, int(total_slots_needed * (PRE_CONDITION_PERCENT / 100.0)))
    pre_window_start = bis_ts - int(PRE_CONDITION_WINDOW_H * 3600)
    finite_prices = [_slot_price_ct(s) for s in all_slots]
    finite_prices = [p for p in finite_prices if p is not None]
    cheapest_price_ct = min(finite_prices) if finite_prices else None
    pre_price_limit_ct = (
        cheapest_price_ct + PRE_CONDITION_MAX_PRICE_PREMIUM_CT
        if cheapest_price_ct is not None else None
    )
    pre_cond_candidates = []
    for slot in all_slots:
        if slot['ts'] < pre_window_start:
            continue
        slot_price = _slot_price_ct(slot)
        if pre_price_limit_ct is not None and slot_price is not None and slot_price > pre_price_limit_ct:
            continue
        pre_cond_candidates.append(slot)
    # Naechste an Abfahrtszeit bevorzugen (groesster Timestamp)
    pre_cond_candidates.sort(key=lambda x: -x['ts'])
    phase2_selected = pre_cond_candidates[:pre_cond_needed]
    phase2_ts_set   = {s['ts'] for s in phase2_selected}

    # --- Phase 1: Bulk-Laden (guenstigste Slots nach JIT-Score) -------------
    phase1_needed     = total_slots_needed - len(phase2_selected)
    phase1_candidates = [s for s in all_slots if s['ts'] not in phase2_ts_set]
    phase1_candidates.sort(key=lambda x: x['ai_score'])  # kleinster Score = bevorzugt
    phase1_selected   = phase1_candidates[:phase1_needed]

    # --- Kombinieren (chronologisch) ----------------------------------------
    selected_slots = sorted(phase1_selected + phase2_selected, key=lambda x: x['ts'])

    if not selected_slots:
        return []
    _planned_prices_mtime[schedule_file] = prices_mtime

    # AI-Score ist interne Groesse -> nicht im JSON speichern
    for s in selected_slots:
        s.pop('ai_score', None)
        s['wb_id'] = wb_id

    current_ts = int(now.timestamp())
    selected_slots, running_preserved = _merge_running_schedule_hysteresis(
        old_slots_for_continuity,
        selected_slots,
        all_slots,
        current_ts,
        total_slots_needed,
        wb_id,
    )
    if running_preserved:
        logger.info(
            "[Scheduler] WB%d: Laufendes Ladefenster bleibt erhalten - "
            "Plan-Änderung überlappt den aktiven Slot.",
            wb_id,
        )

    try:
        if os.path.exists(schedule_file):
            old_slots = _read_schedule_file(schedule_file)
            if old_slots == selected_slots:
                return selected_slots
    except Exception:
        pass

    if target_unit == "kwh":
        logger.info(
            f"[Scheduler] WB{wb_id}: Neuer Plan: {len(selected_slots)} Slots "
            f"({len(phase1_selected)} Bulk + {len(phase2_selected)} Pre-Cond.), "
            f"Fenster: {wbvon}-{wbbis}, Ziel: {target_kwh:.1f} kWh ({wbhour}h)"
        )
    else:
        _soc = current_soc if current_soc is not None else 0.0
        logger.info(
            f"[Scheduler] WB{wb_id}: Neuer Plan: {len(selected_slots)} Slots "
            f"({len(phase1_selected)} Bulk + {len(phase2_selected)} Pre-Cond.), "
            f"Fenster: {wbvon}-{wbbis}, "
            f"SoC: {_soc:.0f}%->{target_soc:.0f}% ({wbhour}h)"
        )

    _write_schedule_file(schedule_file, selected_slots, wb_id=wb_id)
    return selected_slots


# ---------------------------------------------------------------------------
# Status: Ist aktuell ein Ladefenster aktiv?
# ---------------------------------------------------------------------------
def next_planned_window(wb_id, now_ts=None):
    """Beginn des nächsten geplanten Slots und Ende des letzten; nur für die Anzeige."""
    now_ts = time.time() if now_ts is None else float(now_ts)
    path = os.path.join(RAMDISK_DIR, "native_wallbox_schedule_wb%d.json" % int(wb_id))
    stamps = []
    for slot in _read_schedule_file(path):
        try:
            if int(slot.get("wb_id", wb_id) or 0) == int(wb_id) and int(slot["ts"]) > now_ts:
                stamps.append(int(slot["ts"]))
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
    return {"start_ts": min(stamps), "end_ts": max(stamps) + 900} if stamps else None


def get_planned_charging_status(wb_id=None, config=None):
    """
    Prueft ob der aktuelle Zeitstempel in einem geplanten Ladefenster liegt.

    Prioritaet:
    1. native_wallbox_schedule.json (bei nativer/Python-Steuerung)
    2. e3dc.wallbox.out (Legacy C++ Plan, nur wenn kein nativer Typ konfiguriert)
    """
    current_ts  = int(time.time())
    NATIVE_TYPES = {'openwb', 'openwb_pro', 'go-e', 'e3dc', 'e3dc_auto', 'e3dc_efy', 'e3dc_easy_connect', 'e3dc_multi', 'e3dc_multi_connect', 'e3dc_multi_connect_ii', 'dummy'}

    wb2_explicitly_disabled = False
    try:
        cfg       = config if isinstance(config, dict) else get_config()
        is_native = str(cfg.get("wb_native_enable", "0")).strip().lower() in ("1", "true")
        native_type_key = "wb_native_type2" if int(wb_id or 1) == 2 else "wb_native_type"
        wb_type   = str(cfg.get(native_type_key, cfg.get("wb_native_type", ""))).strip().lower()
        if int(wb_id or 1) == 2 and not _wb2_configured_or_discovered(cfg):
            wb2_explicitly_disabled = True
            return False
    except Exception:
        is_native = False
        wb_type   = ""

    def _native_schedule_files():
        files = []
        if wb_id is not None:
            files.append(os.path.join(RAMDISK_DIR, f"native_wallbox_schedule_wb{int(wb_id)}.json"))
        files.append(os.path.join(RAMDISK_DIR, "native_wallbox_schedule.json"))
        return files

    def _slot_matches_wb(slot):
        if wb_id is None:
            if wb2_explicitly_disabled and "wb_id" in slot:
                try:
                    if int(slot.get("wb_id", 0) or 0) == 2:
                        return False
                except Exception:
                    pass
            return True
        if "wb_id" not in slot:
            # Alte Plaene ohne WB-ID sind Legacy und gelten fuer WB1.
            return int(wb_id) == 1
        try:
            return int(slot.get("wb_id", 0) or 0) == int(wb_id)
        except Exception:
            return False

    # --- Python Schedule (native Typen: alleinige Kontrolle) ----------------
    if is_native and wb_type in NATIVE_TYPES:
        for native_file in _native_schedule_files():
            if not os.path.exists(native_file):
                continue
            try:
                with open(native_file, 'r') as f:
                    slots = json.load(f)
                for slot in slots:
                    if not _slot_matches_wb(slot):
                        continue
                    slot_ts = int(slot.get('ts', 0))
                    if slot_ts <= current_ts < (slot_ts + 900):
                        return True
            except Exception:
                pass
        return False

    # --- Legacy: Eba-M C++ Plan (e3dc.wallbox.out) --------------------------
    out_file = os.path.join(INSTALL_DIR, "e3dc.wallbox.out")
    if os.path.exists(out_file):
        try:
            with open(out_file, 'r', encoding='utf-8') as f:
                for line in f:
                    parts = line.strip().split()
                    if len(parts) >= 4:
                        slot_ts = int(parts[1])
                        mode    = int(parts[2])
                        if wb_id is None and slot_ts <= current_ts < (slot_ts + 900) and mode > 0:
                            return True
        except Exception:
            pass
        return False

    # --- Fallback: Python Schedule auch fuer non-native ---------------------
    for native_file in _native_schedule_files():
        if not os.path.exists(native_file):
            continue
        try:
            with open(native_file, 'r') as f:
                slots = json.load(f)
            for slot in slots:
                if not _slot_matches_wb(slot):
                    continue
                slot_ts = int(slot.get('ts', 0))
                if slot_ts <= current_ts < (slot_ts + 900):
                    return True
        except Exception:
            pass

    return False

# Trusted WebUI candidate mode
# ---------------------------------------------------------------------------
def _candidate_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _candidate_private_directory(path):
    raw = os.path.abspath(str(path or ""))
    if not raw or os.path.islink(raw):
        raise ValueError("candidate_directory_invalid")
    resolved = os.path.realpath(raw)
    if raw != resolved:
        raise ValueError("candidate_directory_alias")
    info = os.stat(resolved)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid():
        raise ValueError("candidate_directory_untrusted")
    if stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError("candidate_directory_not_private")
    parent = os.path.dirname(resolved)
    parent_info = os.stat(parent)
    if not stat.S_ISDIR(parent_info.st_mode) or parent_info.st_uid != os.geteuid():
        raise ValueError("candidate_parent_untrusted")
    if stat.S_IMODE(parent_info.st_mode) & 0o077:
        raise ValueError("candidate_parent_not_private")
    return resolved


def _candidate_read_private_json(path, *, max_bytes=_MAX_CANDIDATE_JSON_BYTES):
    if os.path.islink(path):
        raise ValueError("candidate_file_symlink")
    before = os.stat(path)
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_uid != os.geteuid()
        or before.st_nlink != 1
        or stat.S_IMODE(before.st_mode) & 0o077
        or before.st_size < 2
        or before.st_size > max_bytes
    ):
        raise ValueError("candidate_file_untrusted")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        opened = os.fstat(fd)
        signature = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
        if signature != (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns):
            raise ValueError("candidate_file_replaced")
        payload = b""
        while len(payload) <= max_bytes:
            chunk = os.read(fd, min(65536, max_bytes + 1 - len(payload)))
            if not chunk:
                break
            payload += chunk
        after = os.fstat(fd)
        if signature != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("candidate_file_changed")
    finally:
        os.close(fd)
    if len(payload) > max_bytes:
        raise ValueError("candidate_file_too_large")
    try:
        return json.loads(payload.decode("utf-8-sig"))
    except Exception as exc:
        raise ValueError("candidate_json_invalid") from exc


def _candidate_atomic_json(path, payload):
    directory = os.path.dirname(path)
    name = ".planner-result-%d-%d.tmp" % (os.getpid(), time.time_ns())
    tmp = os.path.join(directory, name)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(tmp, flags, 0o600)
    try:
        encoded = (json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
        view = memoryview(encoded)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError("candidate_result_short_write")
            view = view[written:]
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def _candidate_flat_config(raw):
    if not isinstance(raw, dict):
        raise ValueError("candidate_config_not_object")
    nested = raw.get("config")
    flat = dict(nested) if isinstance(nested, dict) else {}
    for key, value in raw.items():
        if key != "config":
            flat[key] = value
    return flat


def _candidate_finite(value, key, minimum, maximum):
    try:
        number = float(str(value).strip().replace(",", "."))
    except Exception as exc:
        raise ValueError("candidate_config_invalid_%s" % key) from exc
    if not math.isfinite(number) or number < minimum or number > maximum:
        raise ValueError("candidate_config_invalid_%s" % key)


def _validate_candidate_config(raw):
    encoded = json.dumps(raw, ensure_ascii=False).encode("utf-8")
    if len(encoded) > _MAX_CANDIDATE_JSON_BYTES:
        raise ValueError("candidate_config_too_large")
    flat = _candidate_flat_config(raw)
    if len(flat) > 4096:
        raise ValueError("candidate_config_too_many_keys")
    for key, value in flat.items():
        if not isinstance(key, str) or not key or len(key) > 128:
            raise ValueError("candidate_config_key_invalid")
        if any(ord(char) < 32 for char in key):
            raise ValueError("candidate_config_key_control")
        if isinstance(value, str) and (len(value) > 65536 or "\x00" in value):
            raise ValueError("candidate_config_value_invalid")

    for wb_id in (1, 2):
        for key in (f"wb{wb_id}_mode",):
            # Fehlende optionale Modi bleiben wie im Planer ungesetzt.
            # Explizites 0 bleibt Aus; nichtleere ungültige Werte bleiben Fehler.
            if key in flat and flat[key] is not None and str(flat[key]).strip() != "":
                _candidate_finite(flat[key], key, 0, 20)
        for key in (
            f"wb{wb_id}_locked",
            f"wb{wb_id}_smart_wbhour_enable",
            f"wb{wb_id}_native_eco",
            f"wb{wb_id}_sofort",
            f"wb{wb_id}_manual_pause",
        ):
            if key in flat and str(flat[key]).strip().lower() not in (
                "0", "1", "true", "false", "yes", "no", "on", "off",
            ):
                raise ValueError("candidate_config_invalid_%s" % key)
        for key in (f"wb{wb_id}_plan_hours", f"wb{wb_id}_wbhour"):
            if key in flat:
                _candidate_finite(flat[key], key, 0, 99)
        for key in (f"wb{wb_id}_target_soc", f"wb{wb_id}_max_soc_si", f"wb{wb_id}_current_soc"):
            if key in flat and str(flat[key]).strip() != "":
                _candidate_finite(flat[key], key, 0, 100)
        for key in (f"wb{wb_id}_capacity", f"wb{wb_id}_target_kwh"):
            if key in flat and str(flat[key]).strip() != "":
                _candidate_finite(flat[key], key, 0, 500)
        key = f"wb{wb_id}_charge_power"
        if key in flat and str(flat[key]).strip() != "":
            _candidate_finite(flat[key], key, 0.1, 100)
        key = f"wb{wb_id}_target_unit"
        if key in flat and str(flat[key]).strip().lower() not in ("soc", "kwh"):
            raise ValueError("candidate_config_invalid_%s" % key)
        for key in (f"wb{wb_id}_wbvon", f"wb{wb_id}_wbbis", f"wb{wb_id}_battery_departure_time"):
            if key not in flat:
                continue
            value = str(flat[key]).strip().lower()
            if value in ("now", "jetzt") and key.endswith("_wbvon"):
                continue
            try:
                hour, minute = [int(part) for part in value.split(":", 1)]
            except Exception as exc:
                raise ValueError("candidate_config_invalid_%s" % key) from exc
            if hour < 0 or hour > 23 or minute < 0 or minute > 59:
                raise ValueError("candidate_config_invalid_%s" % key)

    for key in ("wbhour", "Wbhour"):
        if key in flat:
            _candidate_finite(flat[key], key.lower(), 0, 99)
    for key in ("wbminsoc", "car_target_soc", "car_max_soc_si"):
        if key in flat and str(flat[key]).strip() != "":
            _candidate_finite(flat[key], key, 0, 100)
    for key in ("car_capacity", "car_target_kwh"):
        if key in flat and str(flat[key]).strip() != "":
            _candidate_finite(flat[key], key, 0, 500)
    if "car_charge_power" in flat and str(flat["car_charge_power"]).strip() != "":
        _candidate_finite(flat["car_charge_power"], "car_charge_power", 0.1, 100)
    if "dvcarlimit" in flat and str(flat["dvcarlimit"]).strip() != "":
        _candidate_finite(flat["dvcarlimit"], "dvcarlimit", 0, 500)
    return flat


def _candidate_int(value, default=0):
    try:
        return int(float(str(value).strip().replace(",", ".")))
    except Exception:
        return default


def _validate_candidate_runtime_wb2(raw, now_ts=None):
    """Validiert den privaten Runtime-Overlay, ohne candidate_config zu ändern."""

    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("candidate_runtime_wb2_invalid")
    if len(json.dumps(raw, ensure_ascii=False).encode("utf-8")) > 4096:
        raise ValueError("candidate_runtime_wb2_invalid")
    if (
        raw.get("schema_version") != "wallbox_candidate_runtime_wb2_v1"
        or raw.get("valid") is not True
        or raw.get("status_confirmed") is not True
        or raw.get("physical_output_allowed") is not True
    ):
        raise ValueError("candidate_runtime_wb2_invalid")
    try:
        manager_ts = float(raw.get("manager_ts", 0.0) or 0.0)
        detected_at = float(raw.get("detected_at", 0.0) or 0.0)
        confirmed_ts = float(raw.get("status_confirmed_ts", 0.0) or 0.0)
        cp_id = int(raw.get("cp_id", 0) or 0)
        peer_cp_id = int(raw.get("peer_cp_id", 0) or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError("candidate_runtime_wb2_invalid") from exc
    now_value = float(time.time() if now_ts is None else now_ts)
    manager_age_s = now_value - manager_ts
    identity = str(raw.get("physical_output_identity") or "")
    peer_identity = str(raw.get("peer_physical_output_identity") or "")
    if not (
        manager_ts > 0.0
        and -5.0 <= manager_age_s <= 60.0
        and detected_at > 0.0
        and detected_at <= manager_ts + 5.0
        and confirmed_ts >= detected_at
        and confirmed_ts <= manager_ts + 5.0
        and cp_id > 0
        and peer_cp_id > 0
        and cp_id != peer_cp_id
        and str(raw.get("source") or "") == "manager_simpleapi_direct"
        and str(raw.get("controller_identity") or "")
        and str(raw.get("endpoint_kind") or "")
        and identity
        and peer_identity
        and identity != peer_identity
    ):
        raise ValueError("candidate_runtime_wb2_invalid")
    return {
        "schema_version": "openwb_chargepoint_discovery_v1",
        "valid": True,
        "source": str(raw.get("source") or ""),
        "detected_at": detected_at,
        "controller_identity": str(raw.get("controller_identity") or ""),
        "cp_id": cp_id,
        "peer_cp_id": peer_cp_id,
        "status_confirmed": True,
        "status_confirmed_ts": confirmed_ts,
        "physical_output_allowed": True,
        "physical_output_identity": identity,
        "peer_physical_output_identity": peer_identity,
        "endpoint_kind": str(raw.get("endpoint_kind") or ""),
    }


def _candidate_wb2_explicitly_disabled(config):
    if not isinstance(config, dict) or "wb_native_type2" not in config:
        return False
    value = str(config.get("wb_native_type2") or "").strip().lower()
    return value in DISABLED_WALLBOX_TYPES


def _candidate_manual_plan_required(config, wb_id):
    if int(wb_id) == 2 and not _wb2_configured_or_discovered(config):
        return False
    mode_value = config.get(f"wb{wb_id}_mode")
    if mode_value is not None and str(mode_value).strip() != "" and _candidate_int(mode_value, 0) in MODES_WITHOUT_GRID_PLAN:
        return False
    legacy_hours = config.get("wbhour", config.get("Wbhour", 0)) if wb_id == 1 else 0
    hours = _candidate_int(
        config.get(f"wb{wb_id}_plan_hours", config.get(f"wb{wb_id}_wbhour", legacy_hours)),
        0,
    )
    return 0 < hours < 99


def _validate_candidate_plan(path, wb_id=None, stale_ok=False):
    data = _candidate_read_private_json(path)
    if not isinstance(data, list) or len(data) > 10000:
        raise ValueError("candidate_plan_invalid")
    previous = None
    seen = set()
    has_live_slot = not data
    now_ts = int(time.time())
    normalized = []
    for entry in data:
        if not isinstance(entry, dict):
            raise ValueError("candidate_plan_entry_invalid")
        try:
            ts = int(entry["ts"])
            price = float(entry["price_ct"])
            market_price_raw = entry["market_price_ct"]
            market_price = None if market_price_raw is None else float(market_price_raw)
            entry_wb = int(entry["wb_id"])
        except Exception as exc:
            raise ValueError("candidate_plan_entry_incomplete") from exc
        if not math.isfinite(price) or (market_price is not None and not math.isfinite(market_price)):
            raise ValueError("candidate_plan_price_invalid")
        if market_price is None and str(entry.get("price_source", "")) not in (
            "configured_tariff",
            "runtime_tariff",
        ):
            raise ValueError("candidate_plan_market_price_missing_without_tariff")
        if entry_wb not in (1, 2) or (wb_id is not None and entry_wb != int(wb_id)):
            raise ValueError("candidate_plan_wallbox_invalid")
        if str(entry.get("mode", "")) not in ("auto", "manual"):
            raise ValueError("candidate_plan_mode_invalid")
        order = (ts, entry_wb)
        if previous is not None and order < previous:
            raise ValueError("candidate_plan_unsorted")
        if order in seen:
            raise ValueError("candidate_plan_duplicate")
        if ts < 0 or ts > now_ts + 14 * 86400:
            raise ValueError("candidate_plan_timestamp_invalid")
        if ts + 900 > now_ts:
            has_live_slot = True
        previous = order
        seen.add(order)
        normalized.append(entry)
    if data and not has_live_slot and not stale_ok:
        raise ValueError("candidate_plan_stale")
    return normalized


def _candidate_prune_disabled_wb2_plans(directory, config, stale_ok=False):
    """Entfernt WB2-Pläne ohne explizite oder frische Runtime-Präsenz."""
    if _wb2_configured_or_discovered(config):
        return

    wb2_path = os.path.join(directory, "native_wallbox_schedule_wb2.json")
    if os.path.lexists(wb2_path):
        _candidate_read_private_json(wb2_path)
        os.remove(wb2_path)

    combined_path = os.path.join(directory, "native_wallbox_schedule.json")
    if not os.path.lexists(combined_path):
        return
    combined = _validate_candidate_plan(combined_path, stale_ok=stale_ok)
    filtered = [entry for entry in combined if int(entry.get("wb_id", 0) or 0) != 2]
    if len(filtered) == len(combined):
        return
    if filtered:
        _candidate_atomic_json(combined_path, filtered)
    else:
        os.remove(combined_path)


def run_candidate_directory(candidate_dir):
    """Erzeugt und prüft einen Plan vollständig in einem privaten Transaktionslauf."""
    global RAMDISK_DIR, V4_CONFIG_FILE, CONFIG_FILE, INSTALL_DIR, _CANDIDATE_MODE

    directory = _candidate_private_directory(candidate_dir)
    request_path = os.path.join(directory, _CANDIDATE_REQUEST_FILE)
    config_path = os.path.join(directory, _CANDIDATE_CONFIG_FILE)
    result_path = os.path.join(directory, _CANDIDATE_RESULT_FILE)
    request = _candidate_read_private_json(request_path, max_bytes=65536)
    if not isinstance(request, dict) or request.get("schema") != _CANDIDATE_SCHEMA:
        raise ValueError("candidate_request_schema_invalid")
    operation = str(request.get("operation", ""))
    if operation != "plan":
        raise ValueError("candidate_operation_invalid")
    raw_config = _candidate_read_private_json(config_path)
    config = _validate_candidate_config(raw_config)
    runtime_wb2 = _validate_candidate_runtime_wb2(
        request.get("runtime_wb2")
    )
    if runtime_wb2 is not None:
        if _candidate_wb2_explicitly_disabled(config):
            raise ValueError("candidate_runtime_wb2_conflicts_disabled")
        config = dict(config)
        config["_wb2_openwb_discovery_contract"] = runtime_wb2
        if not str(config.get("wb_native_type2", "") or "").strip():
            config["wb_native_type2"] = "openwb"
    required = request.get("require_plan", [])
    if not isinstance(required, list) or any(int(value) not in (1, 2) for value in required):
        raise ValueError("candidate_required_plan_invalid")
    required = sorted(set(int(value) for value in required))
    derived_required = [wb_id for wb_id in (1, 2) if _candidate_manual_plan_required(config, wb_id)]
    if required != derived_required:
        raise ValueError("candidate_required_plan_mismatch")

    # Mit plan_box wird nur diese Wallbox geplant; der Plan der anderen bleibt liegen und wird nicht auf Frische geprüft.
    plan_box = request.get("plan_box", 0)
    if plan_box not in (0, 1, 2):
        raise ValueError("candidate_plan_box_invalid")
    if plan_box:
        required = [wb_id for wb_id in required if wb_id == plan_box]

    previous_globals = (RAMDISK_DIR, V4_CONFIG_FILE, CONFIG_FILE, INSTALL_DIR, _CANDIDATE_MODE)
    try:
        RAMDISK_DIR = directory
        V4_CONFIG_FILE = config_path
        CONFIG_FILE = config_path
        INSTALL_DIR = directory
        _CANDIDATE_MODE = True

        if required and not _uses_recurring_tariff_axis(config):
            epex_path = os.path.join(directory, "epex_daten.json")
            if not os.path.exists(epex_path):
                raise ValueError("candidate_market_data_missing")
            epex = _candidate_read_private_json(epex_path)
            if not isinstance(epex, list) or not epex:
                raise ValueError("candidate_market_data_missing")
        # Die Kandidatenkonfiguration wird nach allen kopierten Kontinuitätseingaben geschrieben.
        # Erneutes Berühren verhindert, dass ein stale kopierter Zeitplan den Freshness-Check gewinnt.
        now_ns = time.time_ns()
        os.utime(config_path, ns=(now_ns, now_ns))
        if not plan_box:
            generate_native_charging_schedule(config)
        else:
            generate_native_charging_schedule(config, wb_id=plan_box)
            combined_path = os.path.join(directory, "native_wallbox_schedule.json")
            slots = sorted(
                (slot for filename in _CANDIDATE_PLAN_FILES if filename != "native_wallbox_schedule.json"
                 for slot in _read_schedule_file(os.path.join(directory, filename))),
                key=lambda slot: (int(slot.get("ts", 0)), int(slot.get("wb_id", 1))),
            )
            if slots:
                _write_schedule_file(combined_path, slots, combined=True)
            elif os.path.exists(combined_path):
                _remove_schedule_file(combined_path)
        # Der Altplan einer inzwischen ausdrücklich deaktivierten WB2 wird entfernt und das Kombinat neu materialisiert.
        _candidate_prune_disabled_wb2_plans(directory, config, stale_ok=bool(plan_box))

        final_raw_config = _candidate_read_private_json(config_path)
        _validate_candidate_config(final_raw_config)
        plans = {}
        per_wb = {}
        for filename in _CANDIDATE_PLAN_FILES:
            path = os.path.join(directory, filename)
            if not os.path.exists(path):
                continue
            wb_id = 1 if filename.endswith("wb1.json") else 2 if filename.endswith("wb2.json") else None
            validated = _validate_candidate_plan(path, wb_id=wb_id, stale_ok=plan_box not in (0, wb_id))
            plans[filename] = {
                "sha256": _candidate_sha256(path),
                "entries": len(validated),
            }
            if wb_id is not None:
                per_wb[wb_id] = validated

        for wb_id in required:
            filename = f"native_wallbox_schedule_wb{wb_id}.json"
            if filename not in plans or plans[filename]["entries"] <= 0:
                raise ValueError("candidate_required_plan_empty_wb%d" % wb_id)

        combined_path = os.path.join(directory, "native_wallbox_schedule.json")
        expected_combined = sorted(
            per_wb.get(1, []) + per_wb.get(2, []),
            key=lambda entry: (int(entry.get("ts", 0)), int(entry.get("wb_id", 1))),
        )
        if expected_combined:
            if not os.path.exists(combined_path):
                raise ValueError("candidate_combined_plan_missing")
            actual_combined = _validate_candidate_plan(combined_path, stale_ok=bool(plan_box))
            if actual_combined != expected_combined:
                raise ValueError("candidate_combined_plan_mismatch")
        elif os.path.exists(combined_path):
            actual_combined = _validate_candidate_plan(combined_path, stale_ok=bool(plan_box))
            if actual_combined:
                raise ValueError("candidate_combined_plan_unexpected")

        result = {
            "schema": _CANDIDATE_RESULT_SCHEMA,
            "success": True,
            "operation": operation,
            "config_sha256": _candidate_sha256(config_path),
            "plans": plans,
            "generated_at": int(time.time()),
        }
        _candidate_atomic_json(result_path, result)
        return result
    finally:
        RAMDISK_DIR, V4_CONFIG_FILE, CONFIG_FILE, INSTALL_DIR, _CANDIDATE_MODE = previous_globals


def _candidate_cli(argv=None):
    parser = argparse.ArgumentParser(description="Validate a private Wallbox planning transaction")
    parser.add_argument("--candidate-dir", required=True)
    args = parser.parse_args(argv)
    result_path = os.path.join(os.path.abspath(args.candidate_dir), _CANDIDATE_RESULT_FILE)
    try:
        run_candidate_directory(args.candidate_dir)
        return 0
    except Exception as exc:
        try:
            directory = _candidate_private_directory(args.candidate_dir)
            result_path = os.path.join(directory, _CANDIDATE_RESULT_FILE)
            _candidate_atomic_json(result_path, {
                "schema": _CANDIDATE_RESULT_SCHEMA,
                "success": False,
                "error": str(exc)[:256] or "candidate_failed",
                "generated_at": int(time.time()),
            })
        except Exception:
            pass
        logger.error("[Scheduler] Kandidatenplanung fehlgeschlagen: %s", exc)
        return 1


if __name__ == "__main__":
    try:
        from .runtime_logging import configure_service_logger
        from .Wallbox.config import LOG_DIR
    except ImportError:
        from runtime_logging import configure_service_logger
        from Wallbox.config import LOG_DIR
    configure_service_logger("WallboxManager.Planer", log_path=os.path.join(LOG_DIR, "wallbox_planer.log"))
    raise SystemExit(_candidate_cli())
