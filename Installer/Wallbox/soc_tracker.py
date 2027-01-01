"""
Central per-wallbox vehicle SoC tracker.

The tracker keeps one estimation path for all wallbox types:
- use a fresh confirmed wallbox/vehicle/manual SoC as anchor
- add measured wallbox energy while the car is connected
- derive vehicle range from the saved capacity/consumption profile
- write manual_soc_wbX.json so scheduler and UI see the same value

openWB Pro keeps its CCS/import counter estimator in the driver. A newer,
fresh and unambiguously profile-bound cloud value may replace an estimate;
direct raw values retain their existing authority.
"""
import json
import math
import os
import re
import time
from datetime import datetime

from .config import RAMDISK_DIR, logger
try:
    from data_models import parse_mqtt_vehicle_allowlist, mqtt_vehicle_record_allowed
except ImportError:
    from Installer.data_models import parse_mqtt_vehicle_allowlist, mqtt_vehicle_record_allowed



SAVED_CARS_FILE = "/var/www/html/data/saved_cars.json"
TMP_DIR = "/var/www/html/tmp"
TRACKER_CHECKPOINT_ACTIVE_HEARTBEAT_S = 120.0
TRACKER_CHECKPOINT_IDLE_HEARTBEAT_S = 900.0
# Ein ungültiger Treiberstatus (RSCP-Ausfall, E3DC-Neustart, Stale-Schutz)
# beweist keinen Stecker-Abzug. Eine offene SoC-Session wird so lange nur
# gehalten; dauert die Lücke länger, endet die Schätzung ausfallsicher.
TRACKER_STATUS_GAP_MAX_S = 1800.0
TRACKER_METER_RESET_TOLERANCE_WH = 100.0
TRACKER_SESSION_START_TOLERANCE_S = 5.0
HISTORY_START_RULE_LIMIT_PP = 0.5
HISTORY_START_UNKNOWN_MAX_POWER_W = 22000.0
DISPLAY_ONLY_ESTIMATE_KEYS = ("estimate_unconfirmed_reason", "soc_display_only")
# Sitzungsgebundene Fortschreibung eines Cloud-SoC: Innerhalb derselben, von der
# Wallbox durchgehend bestätigten Stecksession zählt nicht das Ankeralter, sondern
# der Anstieg seit dem letzten bestätigten Fahrzeugwert. Bis zu dieser Grenze
# bleibt die Fortschreibung regelwirksam, darüber nur Anzeige („geschätzt,
# unbestätigt“), bis ein neuerer Fahrzeugwert den Anker korrigiert.
SESSION_ESTIMATE_CONTRACT = "vehicle_soc_session_estimate_v1"
SESSION_ESTIMATE_RISE_LIMIT_PP = 20.0
# Verbraucher nutzen eine Sitzungsschätzung nur, solange der laufende Tracker sie
# bestätigt; ein angehaltener Tracker entwertet sie nach dieser Frist.
SESSION_ESTIMATE_CONFIRM_MAX_AGE_S = 300
# Steckt das Auto, gilt der letzte gültige Cloudwert dieser Stecksession weiter,
# auch nach Ablauf seiner Frist; geladene Energie wird aufgerechnet, regelwirksam
# bis SESSION_ESTIMATE_RISE_LIMIT_PP. Bis zu dieser Energie seit dem Anker (Wh,
# gleiche Grenze wie „interpoliert“) gilt „keine Ladung“.
IDLE_HOLD_MAX_WH = 20.0
SOC_ESTIMATE_RISE_LIMIT_REASON = "soc_estimate_rise_limit"
SOC_ANCHOR_HISTORY_INCOMPLETE_REASON = "soc_anchor_history_incomplete"
SESSION_ESTIMATE_KEYS = (
    "soc_session_contract",
    "soc_session_confirmed_ts",
    "soc_session_max_age_s",
    "soc_session_rise_pp",
    "soc_session_rise_limit_pp",
)
SESSION_ESTIMATE_FIELD_SUFFIXES = (
    "session_contract",
    "session_confirmed_ts",
    "session_max_age_s",
)
# Ein Cloud-SoC ohne belastbaren Messzeitpunkt im Fahrzeug verankert nichts.
CLOUD_SAMPLE_TIME_UNKNOWN_REASON = "cloud_soc_sample_time_unknown"
# Verlauf des Energiezählers je Stecksession: ein Stützpunkt je 100 Wh. Zwischen
# zwei Stützpunkten liegt der wahre Zählerstand immer zwischen deren Werten; der
# Fehler einer Interpolation bleibt so unter 100 Wh plus einem Regelzyklus.
METER_HISTORY_SCHEMA = "vehicle_soc_meter_history_v1"
METER_HISTORY_STEP_WH = 100.0
METER_HISTORY_MAX_POINTS = 1200
# Plausibilität einer Korrektur ohne Cloud-Steckermeldung: In einer gesteckten
# Session sinkt der SoC nicht (Toleranz für ganzzahlige Cloudwerte und
# Messung), und er steigt höchstens um die seit dem Anker gezählte Energie bei
# 100 % Wirkungsgrad und bis zu 20 % kleinerer Nutzkapazität als im Profil.
SESSION_CORRECTION_SOC_DROP_TOLERANCE_PP = 3.0
SESSION_CORRECTION_SOC_RISE_TOLERANCE_PP = 3.0
SESSION_CORRECTION_MIN_CAPACITY_SHARE = 0.8
SESSION_SOC_CONTRADICTION_REASON = "cloud_soc_contradicts_session"
TRACKER_CHECKPOINT_SEMANTIC_KEYS = (
    "mqtt_vehicle_origin",
    "mqtt_vehicle_id",
    "vehicle_key",
    "car_id",
    "vehicle_id",
    "anchor_soc",
    "anchor_sample_ts",
    "anchor_source",
    "anchor_meter_wh",
    "meter_source",
    "connected",
    "charging",
    "plug_session_id",
    "session_closed",
    "estimate_expired",
)

ESTIMATED_PREFIX = "wallbox_estimated"
OPENWB_PRO_SOURCES = ("openwb_pro_raw", "openwb_pro_estimated")
NO_VEHICLE_IDS = ("", "__none", "none", "no_vehicle", "kein_fahrzeug", "0", "false")
PROFILE_ALIAS_KEYS = (
    "id",
    "profile_id",
    "cloud_vehicle_id",
    "vehicle_id",
    "vehicle_mac",
    "mac",
    "rfid",
    "rfid_tag",
)
LIVE_STATUS_ID_KEYS = ("car_id", "vehicle_id", "rfid_tag")
SESSION_SCOPED_ANCHOR_SOURCES = ("manual_start_soc", "simple_view_start_soc", "config_start_soc")
VEHICLE_SOC_AGE_CONTRACT = "vehicle_soc_source_age_v1"
CONFIRMED_MANUAL_SOC_MAX_AGE_S = 36 * 3600
CONFIRMED_MANUAL_SOC_SOURCES = frozenset({
    "manual_start_soc", "manual_soc", "manual", "openwb_profile_link",
})
UNCONFIRMED_SOC_SOURCES = ("simple_view_start_soc", "config_start_soc")
UNTRUSTED_SOC_SOURCE_TOKENS = (
    "retained",
    "legacy",
    "unknown",
    "cached",
    "expired",
    "invalid",
)
OPENWB_PRO_STATUS_MAX_AGE_S = 60
OPENWB_PRO_VEHICLE_SOC_MAX_AGE_S = 8 * 3600
VEHICLE_CLOUD_SOC_SOURCES = frozenset({
    "bluelink", "hyundai", "kia", "cloud", "vehicle_cloud",
})
VEHICLE_MACHINE_SOC_SOURCES = frozenset({
    "mqtt",
    "openwb_mqtt",
    "openwb_http",
    "openwb_pro_raw",
    "openwb_pro_estimated",
})
VEHICLE_DIRECT_SOC_SOURCES = frozenset(
    set(CONFIRMED_MANUAL_SOC_SOURCES)
    | set(VEHICLE_CLOUD_SOC_SOURCES)
    | set(VEHICLE_MACHINE_SOC_SOURCES)
)
VEHICLE_ESTIMATED_SOURCE_PREFIX = "wallbox_estimated_from_"
OPENWB_EXPLICIT_TOTAL_RANGE_SOURCES = frozenset(("http_total", "mqtt_total"))
OPENWB_EXPLICIT_CHARGED_RANGE_SOURCES = frozenset(("http_charged", "mqtt_charged"))
OPENWB_EXPLICIT_RANGE_MAX_AGE_S = 120.0
OPENWB_EXPLICIT_RANGE_SOURCE_MAX_AGE_S = OPENWB_PRO_VEHICLE_SOC_MAX_AGE_S


def _compact_id(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def _safe_float(value, default=0.0):
    try:
        if value is None:
            return default
        text = str(value).strip()
        if text == "":
            return default
        return float(text.replace(",", "."))
    except (TypeError, ValueError):
        return default


def _clamp_percent(value, default=0.0):
    return max(0.0, min(100.0, _safe_float(value, default)))


def vehicle_soc_source_contract(source):
    """Löst ausschließlich bekannte Fahrzeug-SoC-Quellen fail-closed auf.

    Freie Präfix- oder Teilstringfreigaben sind absichtlich unzulässig. Eine
    meterbasierte Schätzung darf genau einen bekannten Rohanker benennen; sie
    ist selbst immer eine Maschinenquelle mit höchstens acht Stunden Alter.
    """

    text = str(source or "").strip().lower()
    if (
        not text
        or text in UNCONFIRMED_SOC_SOURCES
        or any(token in text for token in UNTRUSTED_SOC_SOURCE_TOKENS)
    ):
        return None

    derived = text.startswith(VEHICLE_ESTIMATED_SOURCE_PREFIX)
    base_source = (
        text[len(VEHICLE_ESTIMATED_SOURCE_PREFIX):]
        if derived
        else text
    )
    if (
        not base_source
        or base_source.startswith(VEHICLE_ESTIMATED_SOURCE_PREFIX)
        or base_source not in VEHICLE_DIRECT_SOC_SOURCES
        or (text.startswith(ESTIMATED_PREFIX) and not derived)
    ):
        return None

    if derived:
        kind = "estimated"
        # Die Fortschreibung einer Handeingabe gilt so lange wie die Eingabe selbst.
        max_age_class = "manual" if base_source in CONFIRMED_MANUAL_SOC_SOURCES else "machine"
    elif base_source in CONFIRMED_MANUAL_SOC_SOURCES:
        kind = "manual"
        max_age_class = "manual"
    elif base_source in VEHICLE_CLOUD_SOC_SOURCES:
        kind = "cloud"
        max_age_class = "cloud"
    elif base_source in ("mqtt", "openwb_mqtt"):
        kind = "mqtt"
        max_age_class = "machine"
    else:
        kind = "wallbox"
        max_age_class = "machine"

    return {
        "source": text,
        "base_source": base_source,
        "kind": kind,
        "derived": derived,
        "legacy": base_source in {
            "manual_soc", "manual", "hyundai", "kia", "cloud",
            "vehicle_cloud",
        },
        "max_age_class": max_age_class,
    }


def vehicle_soc_source_trusted(source):
    return vehicle_soc_source_contract(source) is not None


def _is_confirmed_soc_source(source):
    """Kompatibilitätsname für den zentralen exakten Quellenvertrag."""

    return vehicle_soc_source_trusted(source)


def vehicle_soc_max_age_s(source, config=None):
    """Kanonischer Altersvertrag für bestätigte Fahrzeug-SoC-Quellen."""

    contract = vehicle_soc_source_contract(source)
    if contract is None:
        return 0.0
    if contract["max_age_class"] == "manual":
        return float(CONFIRMED_MANUAL_SOC_MAX_AGE_S)
    if contract["max_age_class"] != "cloud":
        return float(OPENWB_PRO_VEHICLE_SOC_MAX_AGE_S)
    config = config if isinstance(config, dict) else {}
    try:
        interval_min = max(
            5.0,
            float(config.get("bluelink_interval", 15) or 15),
        )
    except (TypeError, ValueError):
        interval_min = 15.0
    return float(min(
        OPENWB_PRO_VEHICLE_SOC_MAX_AGE_S,
        max(15 * 60, int(round(interval_min * 60.0)) + 300),
    ))


def vehicle_soc_age_contract(source, config=None):
    """Liefert den sprachübergreifend transportierten SoC-Altersvertrag."""

    source_contract = vehicle_soc_source_contract(source)
    if source_contract is None:
        return None
    source_text = source_contract["source"]
    return {
        "schema_version": VEHICLE_SOC_AGE_CONTRACT,
        "source": source_text,
        "max_age_s": int(vehicle_soc_max_age_s(source_text, config)),
    }


def vehicle_soc_session_contract_state(record, source, now=None, prefix="soc"):
    """Zustand des Sitzungsschätzvertrags eines Datensatzes.

    ``absent``: kein Vertrag erklärt oder Quelle keine Fortschreibung; dann gilt
    der Altersvertrag der Quelle. ``valid``: Fortschreibung eines Cloud-Ankers,
    die der laufende Tracker frisch bestätigt. ``invalid``: erklärter, aber
    unvollständiger, fremder oder nicht mehr bestätigter Vertrag.
    """

    item = record if isinstance(record, dict) else {}
    keys = [f"{prefix}_{suffix}" for suffix in SESSION_ESTIMATE_FIELD_SUFFIXES]
    if not any(key in item for key in keys):
        return "absent"
    contract = vehicle_soc_source_contract(source)
    if contract is None or not contract["derived"]:
        return "absent"
    if (
        contract["base_source"] not in VEHICLE_CLOUD_SOC_SOURCES
        or item.get(keys[0]) != SESSION_ESTIMATE_CONTRACT
    ):
        return "invalid"
    raw_max_age = item.get(keys[2])
    if (
        isinstance(raw_max_age, bool)
        or not isinstance(raw_max_age, (int, float))
        or float(raw_max_age) != float(SESSION_ESTIMATE_CONFIRM_MAX_AGE_S)
    ):
        return "invalid"
    confirmed_ts = _timestamp(item.get(keys[1]), 0.0)
    now_value = time.time() if now is None else _safe_float(now, 0.0)
    if (
        not math.isfinite(confirmed_ts)
        or not math.isfinite(now_value)
        or confirmed_ts <= 0.0
        or now_value <= 0.0
        or confirmed_ts > now_value + 300.0
        or now_value - confirmed_ts > SESSION_ESTIMATE_CONFIRM_MAX_AGE_S
    ):
        return "invalid"
    return "valid"


def vehicle_soc_rule_age_valid(record, source, source_ts, now=None, config=None, prefix="soc"):
    """Kanonische Altersprüfung regelwirksamer Fahrzeug-SoCs für alle Verbraucher.

    Eine sitzungsgebundene Fortschreibung eines Cloud-Ankers gilt, solange der
    Tracker sie bestätigt; das Alter ihres Ankers zählt dort nicht. Alle übrigen
    Quellen folgen ihrem Altersvertrag ab dem Quellzeitpunkt.
    """

    source_value = _timestamp(source_ts, 0.0)
    now_value = time.time() if now is None else _safe_float(now, 0.0)
    if (
        not math.isfinite(source_value)
        or not math.isfinite(now_value)
        or source_value <= 0.0
        or now_value <= 0.0
        or source_value > now_value + 60.0
    ):
        return False
    state = vehicle_soc_session_contract_state(record, source, now=now_value, prefix=prefix)
    if state == "valid":
        confirmed_ts = _timestamp(
            (record or {}).get(f"{prefix}_session_confirmed_ts"), 0.0
        )
        return source_value <= confirmed_ts + 300.0
    if state == "invalid":
        return False
    max_age_s = vehicle_soc_max_age_s(source, config)
    return bool(max_age_s > 0.0 and now_value - source_value <= max_age_s)


def _history_start_max_power_w(config, status, wb_id, *, openwb_pro=False):
    """Konservative Ladeleistungsgrenze für eine Lücke im Zählerverlauf."""

    cfg = config if isinstance(config, dict) else {}
    try:
        cid = int(wb_id)
    except (TypeError, ValueError):
        cid = 1
    # Gleiche Schlüsselreihenfolge und Begrenzung wie die letzte Treiberkante
    # (drivers._configured_max_current_amp): erster gesetzter Wert, auf 6–32 A begrenzt.
    raw = None
    for key in (
        f"wb{cid}_max_amp", f"wb{cid}_maxladestrom",
        "wbmaxladestrom", "wb_max_amp",
    ):
        value = cfg.get(key)
        if value is not None and str(value).strip() != "":
            raw = value
            break
    maximum_amp = None
    if raw is not None:
        try:
            candidate = float(raw)
        except (TypeError, ValueError):
            candidate = None
        if candidate is not None and math.isfinite(candidate):
            maximum_amp = max(6.0, min(32.0, candidate))
    if maximum_amp is None:
        if not openwb_pro:
            return HISTORY_START_UNKNOWN_MAX_POWER_W
        # Der Pro-Treiber begrenzt ohne explizite Konfiguration auf 16 A.
        maximum_amp = 16.0
    # In der Lücke kann eine Phasenumschaltung liegen; die aktuelle Phasenzahl
    # ist deshalb keine Obergrenze. Konservativ dreiphasig.
    return 3.0 * maximum_amp * 230.0


def _meter_wh_at_sample(points, sample_ts, now, current_wh, *,
                        session_started_ts=0.0, session_scoped=False,
                        capacity_kwh=None, max_power_w=None):
    """Zählerstand zum Messzeitpunkt eines Fahrzeugwerts.

    Liefert ``(Wh, Grundlage)``. ``sample_time``: aus dem Zählerverlauf dieser
    Stecksession; ``session_start``: Messung vor Beginn der Stecksession, der
    Sessionzähler stand dort bei 0; ``history_start``: Messung vor dem ersten
    bekannten Stützpunkt; ``history_start_bounded``: dieselbe Lücke, deren
    maximale Energie aber höchstens 0,5 Prozentpunkte der Fahrzeugkapazität
    beträgt; ``current``: kein Verlauf.
    """

    current = _safe_float(current_wh, -1.0)
    if current_wh is None or not math.isfinite(current) or current < 0.0:
        return current_wh, "current"
    sample = _timestamp(sample_ts, 0.0)
    now_value = _safe_float(now, 0.0)
    if sample <= 0.0 or not math.isfinite(sample) or not math.isfinite(now_value):
        return current, "current"
    if sample >= now_value:
        return current, "sample_time"
    started = _safe_float(session_started_ts, 0.0)
    if (
        session_scoped
        and started > 0.0
        and sample + TRACKER_SESSION_START_TOLERANCE_S <= started
    ):
        return 0.0, "session_start"
    series = []
    for point in points or []:
        try:
            point_ts = float(point[0])
            point_wh = float(point[1])
        except (TypeError, ValueError, IndexError):
            continue
        if (
            math.isfinite(point_ts)
            and math.isfinite(point_wh)
            and 0.0 < point_ts < now_value
            and 0.0 <= point_wh <= current + 0.1
        ):
            series.append((point_ts, point_wh))
    series.sort()
    series.append((now_value, current))
    first_ts, first_wh = series[0]
    if sample < first_ts:
        capacity = _safe_float(capacity_kwh, 0.0)
        maximum = _safe_float(max_power_w, 0.0)
        if capacity > 0.0 and maximum > 0.0:
            gap_pp = (
                (first_ts - sample) * maximum / 3600.0
                / (capacity * 1000.0) * 100.0
            )
            if gap_pp <= HISTORY_START_RULE_LIMIT_PP:
                return first_wh, "history_start_bounded"
        return first_wh, "history_start"
    for (t0, w0), (t1, w1) in zip(series, series[1:]):
        if t0 <= sample <= t1:
            if t1 <= t0:
                return max(w0, w1), "sample_time"
            share = (sample - t0) / (t1 - t0)
            return w0 + (max(w0, w1) - w0) * share, "sample_time"
    return current, "current"


def _cloud_sample_time_unknown(vehicle):
    """Ein vertrauter Cloud-SoC ohne Messzeitpunkt im Fahrzeug."""

    if not isinstance(vehicle, dict):
        return False
    source = str(vehicle.get("soc_source") or vehicle.get("source") or "").strip().lower()
    raw_soc = vehicle.get("soc", vehicle.get("battery_soc"))
    if isinstance(raw_soc, bool) or source not in VEHICLE_CLOUD_SOC_SOURCES:
        return False
    soc = _safe_float(raw_soc, -1.0)
    if not math.isfinite(soc) or soc < 0.0 or soc > 100.0:
        return False
    source_ts = _timestamp(vehicle.get("soc_source_ts"), 0.0)
    return not (math.isfinite(source_ts) and source_ts > 0.0)


def _vehicle_soc_rule_sample(vehicle, config=None, now=None):
    """Akzeptiert nur explizite Fahrzeugquelle, Quellzeit und Freigabe."""
    if (
        not isinstance(vehicle, dict)
        or not mqtt_vehicle_record_allowed(vehicle, config)
        or vehicle.get("soc_rule_confirmed") is not True
        or _soc_record_vetoed(vehicle)
    ):
        return None
    raw_soc = vehicle.get("soc", vehicle.get("battery_soc"))
    if isinstance(raw_soc, bool):
        return None
    source = str(vehicle.get("soc_source") or vehicle.get("source") or "").strip()
    if not source or not _is_confirmed_soc_source(source) or "soc_source_ts" not in vehicle:
        return None
    soc = _safe_float(raw_soc, -1.0)
    source_ts = _timestamp(vehicle.get("soc_source_ts"), 0.0)
    now = time.time() if now is None else _safe_float(now, 0.0)
    max_age_s = vehicle_soc_max_age_s(source, config)
    if (
        not math.isfinite(soc)
        or not math.isfinite(source_ts)
        or not math.isfinite(now)
        or soc < 0.0
        or soc > 100.0
        or source_ts <= 0.0
        or now <= 0.0
        or source_ts > now + 300.0
        or now - source_ts > max_age_s
    ):
        return None
    return {
        "soc": _clamp_percent(soc),
        "source": source,
        "source_ts": source_ts,
        "age_s": max(0.0, now - source_ts),
    }


def _timestamp(value, default=0.0):
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        ts = float(value)
        if not math.isfinite(ts):
            return default
        return ts / 1000.0 if ts > 100000000000.0 else ts
    text = str(value).strip()
    if not text:
        return default
    try:
        ts = float(text)
        if not math.isfinite(ts):
            return default
        return ts / 1000.0 if ts > 100000000000.0 else ts
    except ValueError:
        pass
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
        return parsed if math.isfinite(parsed) else default
    except Exception:
        return default


def _contract_flag_active(value):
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


def _contract_field_true(value):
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


def _soc_record_vetoed(
    record,
    *,
    include_profile_binding=True,
    include_plug_state=True,
):
    item = record if isinstance(record, dict) else {}
    if any(
        _contract_flag_active(item.get(key))
        for key in (
            "soc_stale", "car_soc_stale", "stale",
            "estimate_expired", "soc_expired", "car_soc_expired", "expired",
            "soc_profile_binding_invalid", "car_soc_profile_binding_invalid",
            "profile_binding_invalid", "driver_status_stale",
            "driver_status_degraded",
        )
    ):
        return True
    required_true_fields = ["driver_status_valid"]
    if include_profile_binding:
        required_true_fields.extend(("soc_profile_bound", "car_soc_profile_bound"))
    if include_plug_state:
        required_true_fields.extend(("plug_state", "plugged", "is_plugged_in"))
    return any(
        key in item and not _contract_field_true(item.get(key))
        for key in required_true_fields
    )


def _tracker_anchor_state_valid(
    state,
    now=None,
    *,
    config=None,
    wb_id=None,
    vehicle_key=None,
    meter_estimation=False,
    session_continuation=False,
    cloud_hold=False,
):
    """Prüft einen gespeicherten Trackeranker ohne Zeit-/Wertimputation.

    ``session_continuation`` hebt ausschließlich die Altersgrenze eines
    Cloud-Zählerankers auf. Der Aufrufer hat dieselbe, von der Wallbox
    bestätigte Stecksession, die Zählerkontinuität und die Profilbindung
    bereits geprüft; die Regelwirkung begrenzt dann der Anstieg seit dem Anker.

    ``cloud_hold`` hebt die Altersgrenze eines Cloud-Ankers auf, solange das
    Auto steckt (``_cloud_anchor_session_hold``). Alle übrigen Prüfungen bleiben.
    """

    if not isinstance(state, dict):
        return False
    if not mqtt_vehicle_record_allowed(state, config):
        return False
    raw_soc = state.get("anchor_soc")
    if isinstance(raw_soc, bool):
        return False
    soc = _safe_float(raw_soc, -1.0)
    source = str(state.get("anchor_source") or "").strip()
    source_text = source.lower()
    source_ts = _timestamp(state.get("anchor_sample_ts"), 0.0)
    now_value = time.time() if now is None else _safe_float(now, 0.0)
    max_age_s = (
        float(CONFIRMED_MANUAL_SOC_MAX_AGE_S)
        if source_text in CONFIRMED_MANUAL_SOC_SOURCES
        else vehicle_soc_max_age_s(
            f"{VEHICLE_ESTIMATED_SOURCE_PREFIX}{source}"
            if meter_estimation and source_text in VEHICLE_CLOUD_SOC_SOURCES
            else source,
            config,
        )
    )
    if wb_id is not None and state.get("wb") not in (None, ""):
        try:
            if int(state.get("wb")) != int(wb_id):
                return False
        except (TypeError, ValueError):
            return False
    expected_vehicle_key = _compact_id(vehicle_key)
    stored_vehicle_key = _compact_id(state.get("vehicle_key"))
    if expected_vehicle_key and stored_vehicle_key != expected_vehicle_key:
        return False
    return bool(
        math.isfinite(soc)
        and 0.0 <= soc <= 100.0
        and _is_confirmed_soc_source(source)
        and math.isfinite(source_ts)
        and source_ts > 0.0
        and math.isfinite(now_value)
        and now_value > 0.0
        and source_ts <= now_value + 300.0
        and (
            now_value - source_ts <= max_age_s
            or (
                session_continuation
                and meter_estimation
                and source_text in VEHICLE_CLOUD_SOC_SOURCES
            )
            or (cloud_hold and source_text in VEHICLE_CLOUD_SOC_SOURCES)
        )
        and (
            state.get("soc_rule_confirmed") is True
            or (
                source_text in CONFIRMED_MANUAL_SOC_SOURCES
                and "soc_rule_confirmed" not in state
            )
        )
        and not _soc_record_vetoed(
            state,
            include_profile_binding=False,
            include_plug_state=False,
        )
    )


def _cloud_anchor_energy_wh(state, meter_wh):
    """Seit dem Cloud-Anker gelieferte Energie (Wh): das Größere aus Leistungsintegral und Zählerdelta."""

    delivered = max(0.0, _safe_float((state or {}).get("power_integrated_wh"), 0.0))
    anchor_meter = (state or {}).get("anchor_meter_wh")
    if meter_wh is not None and anchor_meter is not None:
        delivered = max(delivered, _safe_float(meter_wh, 0.0) - _safe_float(anchor_meter, 0.0))
    return delivered


def _cloud_anchor_session_hold(state, now, config, meter_wh, charging, capacity_kwh):
    """True, wenn ein abgelaufener Cloud-Anker in dieser Stecksession weitergilt.

    Der Anker gehört zu dieser Stecksession (Anker und Fahrzeug stammen aus
    einer offenen Session, Abstecken schließt sie und entfernt den Anker).
    Geladene Energie wird aufgerechnet; dafür braucht es die Akkukapazität.
    Ohne Kapazität gilt der Anker nur, solange keine Energie floss. Ein neuer
    Cloudwert ersetzt den Anker ohnehin; ohne Anker gibt es nichts zu halten.
    """

    if not isinstance(state, dict) or state.get("session_closed") is True:
        return False
    source = str(state.get("anchor_source") or "").strip().lower()
    if source not in VEHICLE_CLOUD_SOC_SOURCES:
        return False
    anchor_ts = _timestamp(state.get("anchor_sample_ts"), 0.0)
    if (
        anchor_ts <= 0.0
        or now - anchor_ts <= vehicle_soc_max_age_s(source, config)
    ):
        return False
    if state.get("charged_since_anchor") is True:
        return False
    if capacity_kwh > 0.0:
        return True
    return not charging and _cloud_anchor_energy_wh(state, meter_wh) <= IDLE_HOLD_MAX_WH


def _openwb_pro_direct_soc_fresh(status, now=None):
    """Bindet einen direkten Pro-SoC an den Zeitstempel seines Rohankers."""

    item = status if isinstance(status, dict) else {}
    source = str(item.get("car_soc_source") or "").strip().lower()
    raw_soc = item.get("car_soc")
    if isinstance(raw_soc, bool):
        return False
    soc = _safe_float(raw_soc, -1.0)
    if (
        source not in OPENWB_PRO_SOURCES
        or not math.isfinite(soc)
        or soc < 0.0
        or soc > 100.0
        or not _is_confirmed_soc_source(source)
        or item.get("car_soc_rule_confirmed") is not True
        or item.get("plug_state") is not True
        or _soc_record_vetoed(item)
    ):
        return False
    now_value = time.time() if now is None else _safe_float(now, 0.0)
    source_ts = _timestamp(item.get("car_soc_source_ts"), 0.0)
    if source_ts <= 0.0:
        source_ts = _timestamp(item.get("car_soc_raw_ts"), 0.0)
    return bool(
        math.isfinite(now_value)
        and math.isfinite(source_ts)
        and now_value > 0.0
        and source_ts > 0.0
        and source_ts <= now_value
        and now_value - source_ts <= OPENWB_PRO_VEHICLE_SOC_MAX_AGE_S
    )


def _status_has_connected_vehicle(status):
    if not isinstance(status, dict):
        return False
    if any(
        _truthy(status.get(key))
        for key in ("plug_state", "locked", "charging", "charge_state")
    ):
        return True
    try:
        return int(status.get("car", 1) or 1) >= 2
    except (TypeError, ValueError):
        return False


def _current_explicit_openwb_range(
    status,
    *,
    value_keys,
    source_key,
    valid_key,
    observed_ts_key,
    source_ts_key,
    source_ts_explicit_key,
    vehicle_key_key,
    allowed_sources,
    now_ts=None,
):
    """Liefere nur eine frisch beobachtete, sitzungsplausible openWB-Reichweite."""

    if not isinstance(status, dict) or not _status_has_connected_vehicle(status):
        return None
    if (
        status.get("driver_status_valid") is False
        or _contract_flag_active(status.get("driver_status_stale"))
    ):
        return None
    if status.get(valid_key) is not True:
        return None

    source = str(status.get(source_key) or "").strip().lower()
    if source not in allowed_sources:
        return None
    value = None
    for key in value_keys:
        if key not in status:
            continue
        candidate = _safe_float(status.get(key), -1.0)
        if candidate >= 0.0:
            value = candidate
            break
    if value is None:
        return None

    now = time.time() if now_ts is None else float(now_ts)
    observed_ts = _timestamp(status.get(observed_ts_key), 0.0)
    age_s = now - observed_ts
    if (
        not math.isfinite(now)
        or not math.isfinite(observed_ts)
        or observed_ts <= 0.0
        or age_s < -5.0
        or age_s > OPENWB_EXPLICIT_RANGE_MAX_AGE_S
    ):
        return None

    # Die HTTP-Beobachtung beweist nur, wann E3DC-Control denselben Wert erneut
    # gelesen hat. Liefert openWB eine eigene Quellenzeit, muss auch diese frisch
    # sein; wiederholtes Polling darf einen alten Fahrzeugwert nie verjüngen.
    # Alte openWB-Versionen ohne Quellenzeit bleiben über die frische lokale
    # Beobachtung kompatibel.
    source_ts_raw = status.get(source_ts_key)
    # Nur der vom Treiber ausdrücklich gesetzte Marker beweist, dass das Feld
    # eine eigene openWB-Quellenzeit enthält. Ältere Statusstände konnten dort
    # noch eine SoC-Zeit ohne diese Semantik führen; sie bleiben allein über
    # die maximal 120 Sekunden alte lokale Reichweitenbeobachtung gültig.
    source_ts_explicit = status.get(source_ts_explicit_key) is True
    if not source_ts_explicit:
        source_ts = observed_ts
    else:
        if source_ts_raw is None or (
            isinstance(source_ts_raw, str)
            and source_ts_raw.strip().lower() in ("", "null")
        ):
            return None
        source_ts = _timestamp(source_ts_raw, 0.0)
        source_age_s = now - source_ts
        if (
            not math.isfinite(source_ts)
            or source_ts <= 0.0
            or source_age_s < -5.0
            or source_age_s > OPENWB_EXPLICIT_RANGE_SOURCE_MAX_AGE_S
        ):
            return None

    bound_vehicle_key = _compact_id(status.get(vehicle_key_key))
    if bound_vehicle_key:
        if status.get("stable_vehicle_identity_current") is not True:
            return None
        current_keys = {
            key
            for key in (
                _compact_id(status.get("vehicle_id")),
                _compact_id(status.get("rfid_tag")),
                _compact_id(status.get("car_id")),
            )
            if key
        }
        if not current_keys or bound_vehicle_key not in current_keys:
            return None

    return {
        "range_km": value,
        "range_source": source,
        "range_observed_ts": int(observed_ts),
        "range_source_ts": int(source_ts),
        "range_source_ts_explicit": source_ts_explicit,
        "range_vehicle_key": str(status.get(vehicle_key_key) or ""),
        "range_explicit": True,
    }


def current_explicit_openwb_total_range(status, now_ts=None):
    """Aktuelle openWB-Gesamtreichweite; Profilrechnungen sind hier nie autoritativ."""

    return _current_explicit_openwb_range(
        status,
        value_keys=("car_range", "range_km"),
        source_key="car_range_source",
        valid_key="car_range_valid",
        observed_ts_key="car_range_observed_ts",
        source_ts_key="car_range_source_ts",
        source_ts_explicit_key="car_range_source_ts_explicit",
        vehicle_key_key="car_range_vehicle_key",
        allowed_sources=OPENWB_EXPLICIT_TOTAL_RANGE_SOURCES,
        now_ts=now_ts,
    )


def current_explicit_openwb_charged_range(status, now_ts=None):
    """Aktuelle geladene Reichweite als eigener, niemals totaler Wert."""

    return _current_explicit_openwb_range(
        status,
        value_keys=("car_charged_range", "charged_range_km"),
        source_key="car_charged_range_source",
        valid_key="car_charged_range_valid",
        observed_ts_key="car_charged_range_observed_ts",
        source_ts_key="car_charged_range_source_ts",
        source_ts_explicit_key="car_charged_range_source_ts_explicit",
        vehicle_key_key="car_charged_range_vehicle_key",
        allowed_sources=OPENWB_EXPLICIT_CHARGED_RANGE_SOURCES,
        now_ts=now_ts,
    )


def _read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data
    except Exception:
        return default


def _write_json_atomic(path, payload):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        os.replace(tmp, path)
        try:
            os.chmod(path, 0o664)
        except Exception:
            pass
        return True
    except Exception as exc:
        logger.debug("SoC-Tracker: Schreiben fehlgeschlagen (%s): %s", path, exc)
        return False


def _vehicle_aliases(vehicle):
    aliases = []
    if not isinstance(vehicle, dict):
        return aliases
    for key in ("id", "profile_id", "cloud_vehicle_id", "vehicle_id", "vehicle_mac", "mac", "rfid", "rfid_tag"):
        raw = str(vehicle.get(key) or "").strip()
        if raw:
            aliases.append(raw)
    return aliases


def _compact_aliases(vehicle, keys=PROFILE_ALIAS_KEYS):
    if not isinstance(vehicle, dict):
        return set()
    return {
        compact
        for compact in (_compact_id(vehicle.get(key)) for key in keys)
        if compact
    }


def _matches_vehicle(vehicle, selected_id):
    selected = str(selected_id or "").strip()
    if not selected or selected.lower() in NO_VEHICLE_IDS:
        return False
    if str(vehicle.get("id") or "").strip() == selected:
        return True
    selected_compact = _compact_id(selected)
    for alias in _vehicle_aliases(vehicle):
        if alias == selected or (_compact_id(alias) and _compact_id(alias) == selected_compact):
            return True
    return False


def _record_wallbox_binding_valid(
    record,
    wb_id,
    *,
    require_plugged=False,
    allow_legacy_missing_slot=False,
):
    """Binde einen Datensatz an Stecker und Wallbox ohne Truthiness."""

    if not isinstance(record, dict):
        return False
    if require_plugged:
        plugged = (
            record.get("is_plugged_in")
            if "is_plugged_in" in record
            else record.get("plugged")
        )
        if plugged is not True:
            return False
    slot_key = "wb_slot" if "wb_slot" in record else "wb" if "wb" in record else ""
    if not slot_key or record.get(slot_key) in (None, ""):
        return bool(allow_legacy_missing_slot)
    raw_slot = record.get(slot_key)
    if isinstance(raw_slot, bool):
        return False
    try:
        slot = int(raw_slot)
    except (TypeError, ValueError):
        return False
    if slot <= 0:
        return bool(allow_legacy_missing_slot and slot == 0)
    return slot == int(wb_id)


def _record_matches_selected_vehicle(record, selected_id):
    if not isinstance(record, dict):
        return False
    selected = _compact_id(selected_id)
    if not selected:
        return True
    aliases = {
        _compact_id(record.get(key))
        for key in (
            "id", "profile_id", "car_id", "vehicle_id",
            "cloud_vehicle_id", "rfid_tag",
        )
        if _compact_id(record.get(key))
    }
    return selected in aliases


def _configured_vehicle_binding_unique(config, wb_id, selected_id):
    """Erlaubt slotlose Shared-Daten nur für genau ein konfiguriertes WB-Profil."""

    selected = _compact_id(selected_id)
    if not selected:
        return False
    cfg = config if isinstance(config, dict) else {}
    current = _compact_id(cfg.get(f"wb{int(wb_id)}_car_id"))
    if current != selected:
        return False
    assignments = [
        _compact_id(cfg.get(f"wb{slot}_car_id"))
        for slot in (1, 2)
    ]
    return assignments.count(selected) == 1


def _load_saved_cars():
    data = _read_json(SAVED_CARS_FILE, [])
    if isinstance(data, dict):
        data = list(data.values())
    return data if isinstance(data, list) else []


def _load_live_vehicles():
    data = _read_json(os.path.join(RAMDISK_DIR, "vehicles.json"), [])
    if isinstance(data, dict):
        data = data.get("vehicles", [])
    return data if isinstance(data, list) else []


def _unique_saved_profile(selected_id):
    """Löse die konfigurierte Auswahl auf genau ein gespeichertes Profil auf."""

    selected = str(selected_id or "").strip()
    if not selected or selected.lower() in NO_VEHICLE_IDS:
        return None
    matches = [
        car
        for car in _load_saved_cars()
        if isinstance(car, dict) and _matches_vehicle(car, selected)
    ]
    return dict(matches[0]) if len(matches) == 1 else None


def resolve_openwb_pro_profile(config, wb_id, vehicle_id=None, profiles=None):
    """Binde Rechenparameter ausschließlich an das eindeutig gewählte Profil.

    Der Wallbox-Konfigurationswert für die Kapazität und ein Anzeigename sind
    keine Profilidentität. Eine eindeutig erkannte Live-Kennung bleibt vor
    der statischen Auswahl führend; die Auswahl wird nie als Live-ID ausgegeben.
    """
    selected = str((config or {}).get(f"wb{wb_id}_car_id") or "").strip()
    unknown = {
        "id": None, "name": "", "vehicle_id": str(vehicle_id or "").strip(),
        "capacity_kwh": None, "capacity_reason": "profile_assignment_unknown",
        "efficiency": 0.90, "consumption_kwh_100km": 0.0,
    }
    cars = _load_saved_cars() if profiles is None else profiles
    probe = _compact_id(vehicle_id)
    if probe:
        matches = [car for car in cars if isinstance(car, dict) and probe in _compact_aliases(
            car, ("vehicle_id", "vehicle_mac", "mac", "rfid", "rfid_tag"),
        )]
        if len(matches) != 1:
            return dict(unknown, capacity_reason="profile_identity_conflict")
    else:
        if not selected or selected.lower() in NO_VEHICLE_IDS:
            return unknown
        matches = [car for car in cars if isinstance(car, dict) and _matches_vehicle(car, selected)]
    if len(matches) != 1:
        return unknown
    car = matches[0]
    raw_capacity = car.get("capacity", car.get("capacity_kwh"))
    capacity = _safe_float(raw_capacity, -1.0)
    valid_capacity = not isinstance(raw_capacity, bool) and math.isfinite(capacity) and capacity > 0.0
    efficiency = _safe_float(car.get("efficiency", car.get("charge_efficiency", car.get("charging_efficiency"))), 0.90)
    if efficiency > 1.0:
        efficiency /= 100.0
    return {
        "id": str(car.get("id") or selected).strip(),
        "name": str(car.get("name") or "").strip(),
        "profile_aliases": sorted(_compact_aliases(car)),
        "vehicle_id": str(vehicle_id or "").strip(),
        "capacity_kwh": capacity if valid_capacity else None,
        "capacity_reason": "profile_bound" if valid_capacity else "profile_capacity_unknown",
        "efficiency": max(0.50, min(1.0, efficiency or 0.90)),
        "consumption_kwh_100km": _safe_float(
            car.get("consumption", car.get("consumption_kwh_100km", car.get("avg_consumption"))), 0.0,
        ),
    }


def openwb_pro_sample_matches_profile(sample, profile):
    """Ein fremder Dateianker darf einen neu zugeordneten Wagen nicht verankern."""
    if not profile.get("id"):
        return False
    sample_aliases = _compact_aliases(sample, ("car_id", "vehicle_id", "rfid_tag"))
    return bool(sample_aliases) and sample_aliases.issubset(set(profile.get("profile_aliases") or []))


def _manual_profile_binding(record, selected_id):
    """Typisiere einen Nutzeranker nur gegen genau ein gespeichertes Profil.

    Die Wallbox muss dafür keine stabile Fahrzeug-ID liefern. Die Bindung gilt
    ausschließlich für SoC, Anzeige und Planung; widersprüchliche zusätzliche
    Kennungen oder explizite Vetos bleiben fail-closed.
    """

    if (
        not isinstance(record, dict)
        or _soc_record_vetoed(
            record,
            include_profile_binding=False,
            include_plug_state=False,
        )
        or not _record_matches_selected_vehicle(record, selected_id)
    ):
        return None
    profile = _unique_saved_profile(selected_id)
    if not profile:
        return None
    profile_aliases = _compact_aliases(profile)
    record_aliases = _compact_aliases(
        record,
        (
            "id", "profile_id", "car_id", "vehicle_id",
            "cloud_vehicle_id", "rfid_tag", "vehicle_key",
        ),
    )
    canonical_profile_id = str(profile.get("id") or selected_id or "").strip()
    if (
        not canonical_profile_id
        or not profile_aliases
        or not record_aliases
        or not record_aliases.issubset(profile_aliases)
        or _compact_id(canonical_profile_id) not in profile_aliases
    ):
        return None
    return {
        "profile": profile,
        "profile_id": canonical_profile_id,
    }


def _repair_confirmed_manual_profile_binding(state, selected_id, wb_id):
    """Repariere ausschließlich den bekannten alten False-Producerzustand."""

    if (
        not isinstance(state, dict)
        or state.get("soc_profile_bound") is not False
        or state.get("soc_rule_confirmed") is not True
        or str(state.get("anchor_source") or "").strip().lower()
        not in CONFIRMED_MANUAL_SOC_SOURCES
    ):
        return False
    projection = _read_manual_soc(wb_id, None)
    projection_source = str((projection or {}).get("source") or "").strip().lower()
    projection_raw_source = str(
        (projection or {}).get("raw_source") or projection_source
    ).strip().lower()
    projection_anchor_ts = _timestamp(
        (projection or {}).get(
            "raw_soc_ts",
            (projection or {}).get("soc_source_ts"),
        ),
        0.0,
    )
    state_anchor_ts = _timestamp(state.get("anchor_sample_ts"), 0.0)
    projection_raw_soc = (projection or {}).get("raw_soc")
    projection_raw_soc_value = (
        _safe_float(projection_raw_soc, -1.0)
        if not isinstance(projection_raw_soc, bool)
        else -1.0
    )
    state_anchor_soc = _safe_float(state.get("anchor_soc"), -1.0)
    state_binding = _manual_profile_binding(state, selected_id)
    projection_binding = _manual_profile_binding(projection, selected_id)
    if (
        not isinstance(projection, dict)
        or projection.get("soc_profile_bound") is not False
        or projection.get("soc_rule_confirmed") is not True
        or not _record_wallbox_binding_valid(
            projection,
            wb_id,
            require_plugged=True,
            allow_legacy_missing_slot=False,
        )
        or projection_source not in {
            projection_raw_source,
            f"{ESTIMATED_PREFIX}_from_{projection_raw_source}",
        }
        or projection_raw_source
        != str(state.get("anchor_source") or "").strip().lower()
        or projection_raw_source not in CONFIRMED_MANUAL_SOC_SOURCES
        or projection_anchor_ts <= 0.0
        or abs(projection_anchor_ts - state_anchor_ts) > 1.0
        or not math.isfinite(projection_raw_soc_value)
        or not math.isfinite(state_anchor_soc)
        or projection_raw_soc_value < 0.0
        or state_anchor_soc < 0.0
        or abs(projection_raw_soc_value - state_anchor_soc) > 0.05
        or not state_binding
        or not projection_binding
        or state_binding["profile_id"] != projection_binding["profile_id"]
    ):
        return False
    state["profile_id"] = state_binding["profile_id"]
    state["soc_profile_bound"] = True
    return True


def _truthy(value):
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return False
    if isinstance(value, (int, float)):
        return float(value) != 0.0
    return str(value).strip().lower() in ("1", "true", "yes", "on", "connected", "plugged")


def _fresh_timestamp(value, now, max_age_s):
    sample_ts = _timestamp(value, 0.0)
    if sample_ts <= 0.0:
        return 0.0
    age_s = float(now) - sample_ts
    if age_s < -300.0 or age_s > float(max_age_s):
        return 0.0
    return sample_ts


def _plug_session_started_ts(plug_session_id, now):
    """Löse die epochbasierte Startzeit einer openWB-Pro-Stecksession auf."""

    raw = str(plug_session_id or "").rsplit(":", 1)[-1].strip()
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(value):
        return 0.0
    if value > 1.0e17:
        value /= 1.0e9
    elif value > 1.0e14:
        value /= 1.0e6
    elif value > 1.0e11:
        value /= 1.0e3
    # Monotone Prozessuhren oder beliebige Tokens dürfen nicht wie eine
    # belastbare Steckzeit behandelt werden.
    if value < 1577836800.0 or value > float(now) + 300.0:
        return 0.0
    return value


def _openwb_pro_session_meter_wh(status):
    """Liefere ausschließlich den zur Stecksession gehörenden Energiezähler."""

    if not isinstance(status, dict) or status.get("session_kwh") is None:
        return None
    value = _safe_float(status.get("session_kwh"), -1.0)
    return value * 1000.0 if value >= 0.0 else None


def _openwb_pro_same_session_sample(
    wb_id,
    profile,
    profile_aliases,
    plug_session_id,
    plug_session_started_ts,
    meter_wh,
    now,
):
    """Binde eine bestätigte Pro-Schätzung an dieselbe Stecksession."""

    data = _read_manual_soc(wb_id, None)
    if not isinstance(data, dict):
        return None
    source = str(data.get("source") or "").strip()
    raw_source = str(data.get("raw_source") or "").strip()
    is_raw_pro_sample = source in OPENWB_PRO_SOURCES
    is_bound_pro_estimate = bool(
        source.startswith(ESTIMATED_PREFIX)
        and raw_source in OPENWB_PRO_SOURCES
        and data.get("soc_profile_bound") is True
        and not _contract_flag_active(data.get("soc_profile_binding_invalid"))
        and not _contract_flag_active(data.get("estimate_expired"))
        and str(data.get("plug_session_id") or "").strip() == plug_session_id
    )
    if not (is_raw_pro_sample or is_bound_pro_estimate):
        return None
    if _soc_record_vetoed(data) or data.get("plugged") is not True:
        return None
    if data.get("wb") not in (None, ""):
        try:
            if int(data.get("wb")) != int(wb_id):
                return None
        except (TypeError, ValueError):
            return None
    sample_source = source if is_raw_pro_sample else raw_source
    if (
        not _is_confirmed_soc_source(sample_source)
        or data.get("soc_rule_confirmed") is not True
    ):
        return None

    soc = _safe_float(
        data.get("soc") if is_raw_pro_sample else data.get("raw_soc"),
        -1.0,
    )
    sample_ts = _timestamp(data.get("soc_source_ts"), 0.0)
    if sample_ts <= 0.0:
        sample_ts = _timestamp(data.get("raw_soc_ts"), 0.0)
    if (
        not math.isfinite(soc)
        or soc < 0.0
        or soc > 100.0
        or sample_ts <= 0.0
        or sample_ts + 1.0 < plug_session_started_ts
        or sample_ts > float(now) + 300.0
        or float(now) - sample_ts > OPENWB_PRO_VEHICLE_SOC_MAX_AGE_S
    ):
        return None

    aliases = {
        compact
        for compact in (
            _compact_id(data.get(key))
            for key in ("profile_id", "car_id", "vehicle_id", "rfid_tag")
        )
        if compact
    }
    if not aliases or not aliases.issubset(profile_aliases):
        return None

    anchor_kwh = _safe_float(
        data.get("session_kwh")
        if is_raw_pro_sample
        else data.get("anchor_session_kwh"),
        -1.0,
    )
    anchor_meter_wh = anchor_kwh * 1000.0
    if (
        not math.isfinite(anchor_kwh)
        or not math.isfinite(anchor_meter_wh)
        or anchor_kwh < 0.0
        or meter_wh is None
        or not math.isfinite(float(meter_wh))
        or meter_wh + 0.1 < anchor_meter_wh
    ):
        return None

    return {
        "soc": _clamp_percent(soc),
        "ts": sample_ts,
        "source": sample_source,
        "car_id": profile.get("id") or "",
        "vehicle_id": "",
        "name": profile.get("name") or str(data.get("name") or "").strip(),
        "capacity_kwh": _safe_float(profile.get("capacity_kwh"), 0.0),
        "profile_id": profile.get("id") or "",
        "soc_profile_bound": True,
        "soc_rule_confirmed": True,
        "anchor_meter_wh": anchor_meter_wh,
    }


def _openwb_pro_tracker_session_sample(state, wb_id, profile, profile_aliases,
                                     plug_session_id, meter_wh, now, config,
                                     diagnostics=None):
    """Setze nur einen bereits bestätigten Cloud-Zähleranker derselben Session fort.

    Innerhalb derselben, von der Wallbox bestätigten Stecksession endet die
    Fortschreibung nicht an der Schätzfrist. Ob sie regelwirksam bleibt,
    entscheidet der Anstieg seit dem Anker (``SESSION_ESTIMATE_RISE_LIMIT_PP``),
    nicht sein Alter.
    """
    if not isinstance(state, dict):
        return None
    if (
        plug_session_id
        and state.get("soc_session_contradiction") == plug_session_id
    ):
        # Ein unplausibler Cloudwert hat die Fahrzeugzuordnung dieser Session in
        # Frage gestellt. Erst ein Wert mit Cloud-Steckermeldung oder eine neue
        # Stecksession verankert wieder.
        if diagnostics is not None:
            diagnostics["retained_refused"] = SESSION_SOC_CONTRADICTION_REASON
        return None
    if (
        state.get("anchor_source") not in VEHICLE_CLOUD_SOC_SOURCES
        or state.get("soc_profile_bound") is not True
        or state.get("connected") is not True
        or state.get("meter_source") != "session_kwh"
        or state.get("plug_session_id") != plug_session_id
        or _compact_id(state.get("profile_id")) != _compact_id(profile.get("id"))
        or not _tracker_anchor_state_valid(
            state, now=now, config=config, wb_id=wb_id,
            vehicle_key=profile.get("id"), meter_estimation=True,
            session_continuation=True,
        )
    ):
        return None
    aliases = _compact_aliases(state, ("car_id", "vehicle_id", "profile_id"))
    anchor_wh = _safe_float(state.get("anchor_meter_wh"), -1.0)
    last_wh = _safe_float(state.get("last_meter_wh"), -1.0)
    if (
        not aliases or not aliases.issubset(profile_aliases)
        or not math.isfinite(anchor_wh) or anchor_wh < 0.0
        or not math.isfinite(last_wh) or last_wh < anchor_wh
    ):
        return None
    if meter_wh + 0.1 < last_wh:
        # Ein rückwärts laufender Sessionzähler belegt keine Kontinuität.
        if diagnostics is not None:
            diagnostics["retained_refused"] = "session_meter_discontinuous"
        return None
    return {
        "soc": state["anchor_soc"],
        "ts": state["anchor_sample_ts"],
        "source": state["anchor_source"],
        "car_id": profile.get("id") or "",
        "vehicle_id": state.get("vehicle_id") or "",
        "name": profile.get("name") or "",
        "capacity_kwh": profile.get("capacity_kwh"),
        "profile_id": profile.get("id") or "",
        "soc_profile_bound": True,
        "soc_rule_confirmed": True,
        "anchor_meter_wh": anchor_wh,
        "anchor_meter_basis": str(state.get("anchor_meter_basis") or ""),
    }


def _openwb_pro_status_anchor_sample(status, profile_aliases, config, now):
    """Nur ein gültiger Anker dieses Profils begründet einen Neuheitsvorrang."""
    anchor_aliases = _compact_aliases(status, (
        "car_id", "vehicle_id", "rfid_tag", "car_soc_profile_id", "car_soc_vehicle_id",
    ))
    if not anchor_aliases or not anchor_aliases.issubset(profile_aliases):
        return None
    return _vehicle_soc_rule_sample(
        dict(status, soc=status.get("car_soc"),
             soc_source=status.get("car_soc_source"),
             source=status.get("car_soc_source"),
             soc_source_ts=status.get("car_soc_source_ts"),
             soc_rule_confirmed=status.get("car_soc_rule_confirmed")),
        config=config, now=now,
    )


def _cloud_zero_contradicts_session(soc, source, anchor_soc):
    """Gesteckt fällt ein echter Ladestand nicht auf genau 0 %: bekannter Fehler der Hersteller-Cloud."""
    return (soc == 0 and str(source or "").strip().lower() in VEHICLE_CLOUD_SOC_SOURCES
            and _safe_float(anchor_soc, 0.0) > 0.0)


def _session_correction_soc_bounds(anchor, meter_wh):
    """Physikalisch mögliche SoC-Spanne einer Korrektur in derselben Stecksession.

    Gesteckt sinkt der SoC nicht; er steigt höchstens um die seit dem Anker
    gezählte Energie. Ohne Rechenkapazität gibt es keine belastbare Spanne.
    """
    anchor = anchor if isinstance(anchor, dict) else {}
    anchor_soc = _safe_float(anchor.get("soc"), -1.0)
    anchor_wh = _safe_float(anchor.get("anchor_meter_wh"), -1.0)
    capacity = _safe_float(anchor.get("capacity_kwh"), 0.0)
    current_wh = _safe_float(meter_wh, -1.0)
    if (
        not all(math.isfinite(value) for value in (anchor_soc, anchor_wh, capacity, current_wh))
        or not 0.0 <= anchor_soc <= 100.0
        or anchor_wh < 0.0
        or current_wh < anchor_wh
        or capacity <= 0.0
    ):
        return None
    max_rise_pp = (
        (current_wh - anchor_wh) / 1000.0
        / (capacity * SESSION_CORRECTION_MIN_CAPACITY_SHARE) * 100.0
    )
    return (
        max(0.0, anchor_soc - SESSION_CORRECTION_SOC_DROP_TOLERANCE_PP),
        min(100.0, anchor_soc + max_rise_pp + SESSION_CORRECTION_SOC_RISE_TOLERANCE_PP),
    )


def _openwb_pro_live_soc_candidates(config, wb_id, selected_id, profile_aliases, now,
                                   diagnostics=None, *, session_anchor_ts=0.0,
                                   session_started_ts=0.0, session_anchor=None,
                                   session_meter_wh=None, session_diagnostics=None):
    """Prüfe vorhandene Livewerte identisch für Ankerwahl und Anforderungssperre.

    Trägt dieselbe, von der Wallbox bestätigte Stecksession bereits einen
    bestätigten Cloudanker (``session_anchor``), darf ein neuerer Wert
    desselben Profils ihn auch dann korrigieren, wenn die Cloud den Stecker
    nicht als gesteckt meldet. Der Wert muss aus dieser Session stammen, neuer
    als der Anker sein und physikalisch zur Session passen; ein Widerspruch
    landet in ``session_diagnostics``. Eine Erstverankerung bleibt an
    ``is_plugged_in=True`` gebunden.
    """
    session_correction = bool(
        _safe_float(session_anchor_ts, 0.0) > 0.0
        and _safe_float(session_started_ts, 0.0) > 0.0
        and isinstance(session_anchor, dict)
    )
    candidates = []
    profiles = [car for car in _load_saved_cars() if isinstance(car, dict)]
    selected_profiles = [car for car in profiles if _matches_vehicle(car, selected_id)]
    if len(selected_profiles) != 1:
        if diagnostics is not None:
            diagnostics["reason"] = "cloud_soc_ambiguous"
        return []
    selected_profile = selected_profiles[0]
    selected_canonical = _compact_aliases(selected_profile, ("id", "profile_id"))
    cloud_alias = _compact_id(selected_profile.get("cloud_vehicle_id"))
    ambiguous = bool(cloud_alias and sum(
        cloud_alias in _compact_aliases(car) for car in profiles
    ) != 1)
    for vehicle in _load_live_vehicles():
        if not isinstance(vehicle, dict):
            continue
        vehicle_aliases = _compact_aliases(vehicle, PROFILE_ALIAS_KEYS + ("car_id",))
        if not vehicle_aliases.intersection(profile_aliases):
            continue
        plugged_value = (
            vehicle.get("is_plugged_in")
            if "is_plugged_in" in vehicle
            else vehicle.get("plugged")
        )
        cloud_unplugged = plugged_value is not True
        if cloud_unplugged and not session_correction:
            continue
        raw_vehicle_slot = vehicle.get("wb_slot")
        if isinstance(raw_vehicle_slot, bool):
            continue
        try:
            vehicle_slot = int(raw_vehicle_slot or 0)
        except (TypeError, ValueError):
            vehicle_slot = 0
        if vehicle_slot <= 0 and not _configured_vehicle_binding_unique(
            config,
            wb_id,
            selected_id,
        ):
            continue
        if vehicle_slot > 0 and vehicle_slot != int(wb_id):
            continue

        # Ein Alias muss über den gesamten Bestand genau dieses Profil meinen.
        # Die Cloud-ID in "id" darf ein Alias sein; ein fremdes kanonisches
        # Profil oder ein ausdrückliches profile_id/car_id widerspricht ihm.
        matching_profiles = [car for car in profiles if (
            _compact_aliases(car).intersection(vehicle_aliases)
        )]
        canonical_conflict = any(
            _compact_id(vehicle.get(key))
            and _compact_id(vehicle.get(key)) not in selected_canonical
            for key in ("profile_id", "car_id")
        )
        if (len(matching_profiles) != 1
            or matching_profiles[0] is not selected_profile
            or canonical_conflict):
            ambiguous = True
            continue

        # Zusätzliche typisierte Live-IDs müssen ebenfalls zum Profil gehören.
        strong_live_aliases = _compact_aliases(
            vehicle,
            ("cloud_vehicle_id", "vehicle_id", "vehicle_mac", "mac", "rfid", "rfid_tag"),
        )
        if strong_live_aliases and not strong_live_aliases.issubset(profile_aliases):
            continue
        truth_record = vehicle
        if cloud_unplugged:
            # Die Wallbox bestätigt die laufende Session; ein Cloud-Steckerwert
            # widerspricht ihr nicht. Alle übrigen Vetos bleiben wirksam.
            truth_record = {
                key: value
                for key, value in vehicle.items()
                if key not in ("plug_state", "plugged", "is_plugged_in")
            }
        truth_sample = _vehicle_soc_rule_sample(truth_record, config=config, now=now)
        if truth_sample is None:
            if diagnostics is not None and _cloud_sample_time_unknown(vehicle):
                # Ohne Messzeitpunkt im Fahrzeug lässt sich die seither geladene
                # Energie nicht bestimmen: keine Fortschreibung aus diesem Wert.
                diagnostics["cloud_sample_time_unknown"] = True
            continue
        if session_correction and _cloud_zero_contradicts_session(
            truth_sample["soc"], truth_sample["source"], session_anchor.get("soc"),
        ):
            continue
        if cloud_unplugged and (
            str(truth_sample["source"]).strip().lower() not in VEHICLE_CLOUD_SOC_SOURCES
            or truth_sample["source_ts"] + TRACKER_SESSION_START_TOLERANCE_S
            < _safe_float(session_started_ts, 0.0)
            or truth_sample["source_ts"] <= _safe_float(session_anchor_ts, 0.0) + 1.0
        ):
            continue
        if cloud_unplugged:
            bounds = _session_correction_soc_bounds(session_anchor, session_meter_wh)
            if bounds is None:
                continue
            if not bounds[0] <= truth_sample["soc"] <= bounds[1]:
                # Gesteckt sinkt der SoC nicht und steigt nicht über das seit
                # dem Anker Ladbare: Die Zuordnung dieser Session ist fraglich.
                if session_diagnostics is not None:
                    session_diagnostics["soc_contradiction"] = {
                        "soc": truth_sample["soc"],
                        "min_soc": round(bounds[0], 1),
                        "max_soc": round(bounds[1], 1),
                    }
                continue
        candidates.append((
            vehicle,
            truth_sample["soc"],
            truth_sample["source"],
            truth_sample["source_ts"],
        ))

    if ambiguous:
        if diagnostics is not None:
            diagnostics["reason"] = "cloud_soc_ambiguous"
        return []
    return candidates


def _binding_failure(diagnostics, detail):
    """Hält den ersten konkreten Grund einer gescheiterten Pro-Bindung fest."""

    if diagnostics is not None:
        diagnostics.setdefault("binding_failure", str(detail or ""))
    return None


def _openwb_pro_profile_binding(config, wb_id, status, selected_id, now=None,
                               tracker_state=None, diagnostics=None,
                               meter_history=None):
    """Liefere eine fail-closed Profil-/Live-SoC-Bindung für openWB Pro.

    Die openWB Pro liefert nicht auf jeder Anlage eine nutzbare Fahrzeug-ID.
    Dann darf das explizit konfigurierte Wallboxprofil nur verwendet werden,
    wenn es eindeutig ist und ein bestätigter SoC-Anker aus derselben
    Stecksession oder genau ein frischer Live-Datensatz über einen Profilalias
    gebunden ist. Das Ergebnis bleibt bewusst nur profilgebunden und behauptet
    keine von der Pro gemeldete stabile Identität.

    Ein neuer Cloudanker wird am Zählerstand seines Messzeitpunkts im Fahrzeug
    verankert (``meter_history``), nicht am Zählerstand des Abrufs.
    """

    now = time.time() if now is None else float(now)
    status = status or {}
    if (
        status.get("driver_status_valid") is not True
        or _contract_flag_active(status.get("driver_status_stale"))
        or _contract_flag_active(status.get("driver_status_degraded"))
    ):
        return _binding_failure(diagnostics, "driver_status_invalid")
    if status.get("plug_state") is not True:
        return _binding_failure(diagnostics, "wallbox_not_plugged")
    if not _fresh_timestamp(
        status.get("driver_status_last_sample_ts"),
        now,
        OPENWB_PRO_STATUS_MAX_AGE_S,
    ):
        return _binding_failure(diagnostics, "driver_status_stale")
    plug_session_id = str(status.get("plug_session_id") or "").strip()
    if not plug_session_id:
        return _binding_failure(diagnostics, "plug_session_missing")
    plug_session_started_ts = _plug_session_started_ts(plug_session_id, now)
    meter_wh = _openwb_pro_session_meter_wh(status)
    if not plug_session_started_ts or meter_wh is None:
        return _binding_failure(diagnostics, "plug_session_missing")

    saved_car = _unique_saved_profile(selected_id)
    if not saved_car:
        return _binding_failure(diagnostics, "profile_not_unique")
    profile_aliases = _compact_aliases(saved_car)
    if not profile_aliases:
        return _binding_failure(diagnostics, "profile_not_unique")

    # Eine aktuelle oder erhaltene explizite Pro-ID darf dem Profil nie
    # widersprechen. Eine leere ID ist erlaubt und begründet diesen Fallback.
    for key in LIVE_STATUS_ID_KEYS:
        live_id = _compact_id(status.get(key))
        if live_id and live_id not in profile_aliases:
            return _binding_failure(diagnostics, "profile_identity_conflict")

    profile = resolve_openwb_pro_profile(config, wb_id)
    session_sample = _openwb_pro_same_session_sample(
        wb_id,
        profile,
        profile_aliases,
        plug_session_id,
        plug_session_started_ts,
        meter_wh,
        now,
    )
    retained_diagnostics = {}
    retained_sample = _openwb_pro_tracker_session_sample(
        tracker_state, wb_id, profile, profile_aliases,
        plug_session_id, meter_wh, now, config,
        diagnostics=retained_diagnostics,
    )
    fallback_samples = [sample for sample in (session_sample, retained_sample) if sample]
    fallback_sample = max(fallback_samples, key=lambda sample: sample["ts"]) if fallback_samples else None
    status_sample = _openwb_pro_status_anchor_sample(status, profile_aliases, config, now)
    anchor_ts = max(
        _timestamp((status_sample or {}).get("source_ts"), 0.0),
        _timestamp((fallback_sample or {}).get("ts"), 0.0),
    )

    session_diagnostics = {}
    candidates = _openwb_pro_live_soc_candidates(
        config, wb_id, selected_id, profile_aliases, now,
        diagnostics=diagnostics,
        session_anchor_ts=_timestamp((retained_sample or {}).get("ts"), 0.0),
        session_started_ts=plug_session_started_ts,
        session_anchor=retained_sample,
        session_meter_wh=meter_wh,
        session_diagnostics=session_diagnostics,
    )
    current_soc = (status_sample or fallback_sample or {}).get("soc")
    candidates = [c for c in candidates if not _cloud_zero_contradicts_session(c[1], c[2], current_soc)]
    if session_diagnostics.get("soc_contradiction"):
        # Fail-closed wie eine widersprüchliche Fahrzeugzuordnung: weder die
        # Korrektur noch die bisherige Fortschreibung dieser Session gelten.
        if diagnostics is not None:
            diagnostics["soc_contradiction"] = dict(
                session_diagnostics["soc_contradiction"],
                plug_session_id=plug_session_id,
            )
        return _binding_failure(diagnostics, SESSION_SOC_CONTRADICTION_REASON)
    if len(candidates) > 1:
        # Auch gleiche Doppelwerte sind kein eindeutiger neuer Beleg. Ein
        # bereits geprüfter Sitzungsanker bleibt davon unabhängig gültig.
        if diagnostics is not None:
            diagnostics["reason"] = "cloud_soc_ambiguous"
        candidates = []
    elif anchor_ts > 0.0:
        candidates = [candidate for candidate in candidates if (
            candidate[2] in VEHICLE_CLOUD_SOC_SOURCES
            and candidate[3] > anchor_ts + 1.0
        )]

    if not candidates and fallback_sample:
        # Derselbe Cloud-Anker wird nicht am jeweils neuesten Zähler erneut
        # gesetzt. Sein ursprüngliches SoC-/Zählerpaar bleibt erhalten.
        return {
            "sample": fallback_sample, "profile": profile,
            "plug_session_id": plug_session_id,
            "meter_wh": meter_wh, "meter_source": "session_kwh",
            # Ein Cloud-Zähleranker derselben, von der Wallbox bestätigten
            # Stecksession läuft ohne Altersgrenze weiter; seine Regelwirkung
            # begrenzt der Anstieg seit dem Anker.
            "session_bound": bool(
                fallback_sample is retained_sample
                and str(retained_sample.get("source") or "") in VEHICLE_CLOUD_SOC_SOURCES
            ),
        }
    if len(candidates) != 1:
        if (diagnostics or {}).get("reason") == "cloud_soc_ambiguous":
            detail = "cloud_soc_ambiguous"
        elif retained_diagnostics.get("retained_refused"):
            detail = retained_diagnostics["retained_refused"]
        elif (diagnostics or {}).get("cloud_sample_time_unknown") is True:
            detail = CLOUD_SAMPLE_TIME_UNKNOWN_REASON
        else:
            detail = "no_session_anchor"
        return _binding_failure(diagnostics, detail)

    vehicle, soc, source, sample_ts = candidates[0]
    live_vehicle_id = ""
    for key in ("vehicle_id", "cloud_vehicle_id", "id", "rfid", "rfid_tag"):
        probe = str(vehicle.get(key) or "").strip()
        if probe and _compact_id(probe) in profile_aliases:
            live_vehicle_id = probe
            break
    # Verankerung zum Messzeitpunkt im Fahrzeug: Die seitdem geladene Energie
    # (Differenz des Sessionzählers ab diesem Zeitpunkt) wird dazugerechnet.
    # Frühere Energie derselben Stecksession wird nicht addiert.
    anchor_meter_wh, anchor_meter_basis = _meter_wh_at_sample(
        meter_history, sample_ts, now, meter_wh,
        session_started_ts=plug_session_started_ts,
        session_scoped=True,
        capacity_kwh=profile.get("capacity_kwh"),
        max_power_w=_history_start_max_power_w(
            config, status, wb_id, openwb_pro=True,
        ),
    )
    sample = {
        "soc": _clamp_percent(soc),
        "ts": sample_ts,
        "source": source,
        # Die Profil-ID wird separat gespeichert, ohne sie als Pro-Live-ID
        # auszugeben.
        "car_id": profile.get("id") or str(selected_id or "").strip(),
        "vehicle_id": live_vehicle_id,
        "name": profile.get("name") or str(vehicle.get("name") or "").strip(),
        "capacity_kwh": _safe_float(profile.get("capacity_kwh"), 0.0),
        "profile_id": profile.get("id") or str(selected_id or "").strip(),
        "soc_profile_bound": True,
        "anchor_meter_wh": anchor_meter_wh,
        "anchor_meter_basis": anchor_meter_basis,
        "soc_rule_confirmed": True,
    }
    return {
        "sample": sample,
        "profile": profile,
        "plug_session_id": plug_session_id,
        "meter_wh": meter_wh,
        "meter_source": "session_kwh",
        "session_bound": str(source or "").strip().lower() in VEHICLE_CLOUD_SOC_SOURCES,
    }


def _profile_for(config, wb_id, selected_id, fallback_name=""):
    profile = {
        "id": selected_id or "",
        "name": "",
        "capacity_kwh": _safe_float(config.get(f"wb{wb_id}_capacity"), 0.0),
        "efficiency": 0.90,
        "consumption_kwh_100km": 0.0,
    }
    saved_cars = _load_saved_cars()
    for car in saved_cars:
        if not isinstance(car, dict) or not _matches_vehicle(car, selected_id):
            continue
        profile["id"] = str(car.get("id") or selected_id or "").strip()
        profile["name"] = str(car.get("name") or "").strip()
        capacity = _safe_float(car.get("capacity", car.get("capacity_kwh")), profile["capacity_kwh"])
        if capacity > 0:
            profile["capacity_kwh"] = capacity
        efficiency = _safe_float(
            car.get("efficiency", car.get("charge_efficiency", car.get("charging_efficiency"))),
            profile["efficiency"],
        )
        if efficiency > 1.0:
            efficiency = efficiency / 100.0
        profile["efficiency"] = max(0.50, min(1.00, efficiency or 0.90))
        consumption = _safe_float(
            car.get("consumption", car.get("consumption_kwh_100km", car.get("avg_consumption"))),
            profile["consumption_kwh_100km"],
        )
        if consumption > 0:
            profile["consumption_kwh_100km"] = consumption
        for key in ("cloud_vehicle_id", "vehicle_id", "vehicle_mac", "mac", "rfid", "rfid_tag"):
            if car.get(key):
                profile[key] = car.get(key)
        break
    else:
        fallback_norm = str(fallback_name or "").strip().lower()
        partial_matches = []
        if fallback_norm:
            for car in saved_cars:
                if not isinstance(car, dict):
                    continue
                car_name = str(car.get("name") or "").strip()
                car_norm = car_name.lower()
                if (
                    car_norm
                    and (
                        car_norm == fallback_norm
                        or car_norm in fallback_norm
                        or fallback_norm in car_norm
                    )
                ):
                    partial_matches.append((car, car_name))
        if len(partial_matches) == 1:
            car, car_name = partial_matches[0]
            profile["id"] = str(car.get("id") or selected_id or "").strip()
            profile["name"] = car_name
            capacity = _safe_float(car.get("capacity", car.get("capacity_kwh")), profile["capacity_kwh"])
            if capacity > 0:
                profile["capacity_kwh"] = capacity
            efficiency = _safe_float(
                car.get("efficiency", car.get("charge_efficiency", car.get("charging_efficiency"))),
                profile["efficiency"],
            )
            if efficiency > 1.0:
                efficiency = efficiency / 100.0
            profile["efficiency"] = max(0.50, min(1.00, efficiency or 0.90))
            consumption = _safe_float(
                car.get("consumption", car.get("consumption_kwh_100km", car.get("avg_consumption"))),
                profile["consumption_kwh_100km"],
            )
            if consumption > 0:
                profile["consumption_kwh_100km"] = consumption
            for key in ("cloud_vehicle_id", "vehicle_id", "vehicle_mac", "mac", "rfid", "rfid_tag"):
                if car.get(key):
                    profile[key] = car.get(key)
    return profile


def _status_connected(status):
    if not isinstance(status, dict):
        return False
    if _truthy(status.get("plug_state")):
        return True
    if _truthy(status.get("car_connected_rscp")):
        return True
    try:
        return int(status.get("car", 1) or 1) >= 2
    except Exception:
        return False


def _tracker_status_gap_reason(status):
    """Grund, wenn der Treiberstatus weder Stecker noch Energie belegt.

    ``status_or_stale`` liefert bei einem RSCP-Ausfall oder E3DC-Neustart
    zunächst eine entwertete Kopie und danach einen sicheren Stale-Status mit
    ``car=1``. Beides ist fehlende Information und kein Stecker-Abzug.
    """

    if not isinstance(status, dict):
        return ""
    if (
        status.get("driver_status_valid") is False
        or _contract_flag_active(status.get("driver_status_stale"))
        or _contract_flag_active(status.get("driver_status_degraded"))
        or _contract_flag_active(status.get("driver_status_glitch"))
        or status.get("driver_status_plausible") is False
    ):
        return (
            str(status.get("driver_status_reason") or "").strip()
            or "driver_status_invalid"
        )
    if "wb_status_valid" in status and status.get("wb_status_valid") is not True:
        return (
            str(status.get("wb_status_reason") or "").strip()
            or "wb_status_invalid"
        )
    return ""


def _measured_plug_values(status):
    """Gemessener Steck-/Ladezustand oder ``None`` ohne gültige Wallboxmessung."""

    if (
        not isinstance(status, dict)
        or not status
        or status.get("driver_status_valid") is False
        or _tracker_status_gap_reason(status)
    ):
        return None
    return _status_connected(status), _status_power_w(status) > 500.0


def _status_session_start_ts(status):
    if not isinstance(status, dict):
        return 0.0
    value = _timestamp(status.get("session_start_ts"), 0.0)
    return value if math.isfinite(value) and value > 1577836800.0 else 0.0


def _tracker_session_open(state):
    return bool(
        isinstance(state, dict)
        and state.get("anchor_soc") is not None
        and state.get("session_closed") is not True
        and not _contract_flag_active(state.get("estimate_expired"))
    )


def _status_power_w(status):
    if not isinstance(status, dict):
        return 0.0
    phase_power = _safe_float(status.get("phase_power_sum_w"), 0.0)
    if _truthy(status.get("phase_power_verified")) and phase_power > 50.0:
        return phase_power
    if not (
        _truthy(status.get("charging"))
        or _truthy(status.get("charge_state"))
    ):
        return 0.0
    return max(_safe_float(status.get("real_power_w"), 0.0), _safe_float(status.get("power_w"), 0.0))


def _status_meter_wh(status):
    if not isinstance(status, dict):
        return None, ""
    for key in ("imported_total_wh", "daily_imported_wh"):
        value = _safe_float(status.get(key), -1.0)
        if value >= 0.0:
            return value, key
    if status.get("session_kwh") is not None:
        value = _safe_float(status.get("session_kwh"), -1.0)
        if value >= 0.0:
            return value * 1000.0, "session_kwh"
    return None, ""


def _manual_soc_path(wb_id):
    return os.path.join(RAMDISK_DIR, f"manual_soc_wb{int(wb_id)}.json")


def _legacy_manual_soc_path(wb_id):
    if int(wb_id) != 1:
        return ""
    return os.path.join(TMP_DIR, "manual_soc.json")


def _read_manual_soc(wb_id, default=None):
    data = _read_json(_manual_soc_path(wb_id), None)
    if isinstance(data, dict):
        return data
    legacy_path = _legacy_manual_soc_path(wb_id)
    if legacy_path:
        legacy = _read_json(legacy_path, None)
        if isinstance(legacy, dict):
            return legacy
    return default


UNPLUGGED_ESTIMATE_KEYS = ("estimate_unconfirmed", "estimate_source", "estimate_ts")


def _unplugged_estimate(data, state):
    """Letzter geschätzter SoC der Session für die Anzeige nach echtem Abzug.

    Übernommen wird nur eine vertrauenswürdige Hochrechnung, die zum Anker der
    offenen Session gehört, oder der bereits so gekennzeichnete Wert eines
    früheren Abzugszyklus. Sonst bleibt es beim Rückfall auf den Anker.
    """

    if not isinstance(data, dict):
        return None
    if _soc_record_vetoed(
        data, include_profile_binding=False, include_plug_state=False
    ):
        return None
    raw_soc = data.get("soc")
    if isinstance(raw_soc, bool):
        return None
    soc = _safe_float(raw_soc, -1.0)
    if not math.isfinite(soc) or soc < 0.0 or soc > 100.0:
        return None
    source = str(data.get("source") or "").strip()
    if source == f"{ESTIMATED_PREFIX}_unplugged":
        # Weiterer Abzugszyklus: den gekennzeichneten Wert unverändert halten.
        if data.get("estimate_unconfirmed") is not True:
            return None
        estimate_source = str(data.get("estimate_source") or "").strip()
        estimate_ts = _timestamp(data.get("estimate_ts"), 0.0)
    else:
        anchor_ts = _timestamp((state or {}).get("anchor_sample_ts"), 0.0)
        data_anchor_ts = _timestamp(
            data.get("raw_soc_ts", data.get("soc_source_ts")), 0.0
        )
        if (
            not source.startswith(VEHICLE_ESTIMATED_SOURCE_PREFIX)
            or anchor_ts <= 0.0
            or abs(data_anchor_ts - anchor_ts) > 1.0
        ):
            return None
        estimate_source = source
        estimate_ts = _timestamp(data.get("ts"), 0.0)
    if (
        not estimate_source.startswith(VEHICLE_ESTIMATED_SOURCE_PREFIX)
        or not vehicle_soc_source_trusted(estimate_source)
        or not math.isfinite(estimate_ts)
        or estimate_ts <= 0.0
    ):
        return None
    return {
        "soc": round(_clamp_percent(soc), 1),
        "estimate_unconfirmed": True,
        "estimate_source": estimate_source,
        "estimate_ts": int(estimate_ts),
    }


def _tracker_state_path(wb_id):
    return os.path.join(RAMDISK_DIR, f"vehicle_soc_tracker_wb{int(wb_id)}.json")


def _tracker_checkpoint_path(wb_id):
    data_dir = os.path.dirname(SAVED_CARS_FILE) or "/var/www/html/data"
    return os.path.join(data_dir, f"vehicle_soc_tracker_checkpoint_wb{int(wb_id)}.json")


def _persist_tracker_checkpoint(wb_id, state, runtime_state, *, now_ts=None, force=False):
    current_ts = time.time() if now_ts is None else float(now_ts)
    connected = bool((state or {}).get("connected", False))
    charging = bool((state or {}).get("charging", False))
    session_closed = bool((state or {}).get("session_closed", False))
    heartbeat_s = (
        TRACKER_CHECKPOINT_ACTIVE_HEARTBEAT_S
        if connected and charging
        else TRACKER_CHECKPOINT_IDLE_HEARTBEAT_S
        if connected and not session_closed
        else None
    )
    signature = json.dumps(
        {
            key: (state or {}).get(key)
            for key in TRACKER_CHECKPOINT_SEMANTIC_KEYS
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    last_write_ts = float(runtime_state.get("last_write_ts", 0.0) or 0.0)
    elapsed_s = current_ts - last_write_ts
    if not (
        force
        or signature != runtime_state.get("signature")
        or last_write_ts <= 0.0
        or elapsed_s < 0.0
        or (heartbeat_s is not None and elapsed_s >= heartbeat_s)
    ):
        return False
    checkpoint = dict(state or {})
    checkpoint["schema_version"] = "vehicle_soc_tracker_checkpoint_v1"
    checkpoint["checkpoint_ts"] = current_ts
    if not _write_json_atomic(_tracker_checkpoint_path(wb_id), checkpoint):
        return False
    runtime_state["signature"] = signature
    runtime_state["last_write_ts"] = current_ts
    return True


def _meter_history_path(wb_id):
    return os.path.join(RAMDISK_DIR, f"vehicle_soc_meter_history_wb{int(wb_id)}.json")


class VehicleSocTracker:
    def __init__(self):
        self._states = {}
        self._checkpoint_runtime = {}
        self._meter_histories = {}
        self._anchor_detail = {}

    def _load_meter_history(self, wb_id):
        key = int(wb_id)
        if key not in self._meter_histories:
            data = _read_json(_meter_history_path(key), None)
            if (
                not isinstance(data, dict)
                or data.get("schema_version") != METER_HISTORY_SCHEMA
                or not isinstance(data.get("points"), list)
            ):
                data = {}
            self._meter_histories[key] = data
        return self._meter_histories[key]

    def _save_meter_history(self, wb_id, history):
        key = int(wb_id)
        self._meter_histories[key] = dict(history or {})
        payload = dict(self._meter_histories[key])
        payload["schema_version"] = METER_HISTORY_SCHEMA
        payload["wb"] = key
        _write_json_atomic(_meter_history_path(key), payload)

    def _meter_history_points(self, wb_id, session_key, meter_source):
        """Stützpunkte nur derselben Stecksession und derselben Zählerquelle."""

        history = self._load_meter_history(wb_id)
        if (
            not session_key
            or history.get("session_key") != session_key
            or history.get("meter_source") != meter_source
        ):
            return []
        return list(history.get("points") or [])

    def _record_meter_sample(self, wb_id, status, now, is_openwb_pro):
        """Merkt sich den Energiezähler der laufenden Stecksession.

        Nur gültige Wallboxdaten schreiben; eine Datenlücke verwirft nichts. Ein
        gültig gemeldeter Abzug, eine neue Stecksession, eine andere Zählerquelle
        oder ein Zählerrücksprung beginnen einen neuen Verlauf.
        """

        if not isinstance(status, dict) or _tracker_status_gap_reason(status):
            return
        if is_openwb_pro and (
            status.get("driver_status_valid") is not True
            or not _fresh_timestamp(
                status.get("driver_status_last_sample_ts"), now, OPENWB_PRO_STATUS_MAX_AGE_S,
            )
        ):
            return
        history = self._load_meter_history(wb_id)
        connected = (
            status.get("plug_state") is True if is_openwb_pro else _status_connected(status)
        )
        if not connected:
            if history.get("points"):
                self._save_meter_history(wb_id, {})
            return
        if is_openwb_pro:
            meter_wh, meter_source = _openwb_pro_session_meter_wh(status), "session_kwh"
            session_key = str(status.get("plug_session_id") or "").strip()
        else:
            meter_wh, meter_source = _status_meter_wh(status)
            start_ts = _status_session_start_ts(status)
            session_key = f"start:{int(start_ts)}" if start_ts > 0.0 else "connected"
        if meter_wh is None or not session_key:
            return
        meter_value = _safe_float(meter_wh, -1.0)
        if not math.isfinite(meter_value) or meter_value < 0.0:
            return
        points = self._meter_history_points(wb_id, session_key, meter_source)
        if points and meter_value + TRACKER_METER_RESET_TOLERANCE_WH < _safe_float(points[-1][1], 0.0):
            points = []
        if points and meter_value - _safe_float(points[-1][1], 0.0) < METER_HISTORY_STEP_WH:
            return
        points.append([round(float(now), 1), round(meter_value, 1)])
        if len(points) > METER_HISTORY_MAX_POINTS:
            # Älteste Hälfte ausdünnen: der Fehler wächst nur für alte Zeitpunkte.
            half = len(points) // 2
            points = points[:half:2] + points[half:]
        self._save_meter_history(wb_id, {
            "session_key": session_key,
            "meter_source": meter_source,
            "points": points,
        })

    def _load_state(self, wb_id):
        key = int(wb_id)
        if key not in self._states:
            state = _read_json(_tracker_state_path(key), None)
            if not isinstance(state, dict):
                state = _read_json(_tracker_checkpoint_path(key), {})
            if not isinstance(state, dict):
                state = {}
            state.pop("schema_version", None)
            state.pop("checkpoint_ts", None)
            self._states[key] = state
        return self._states[key]

    def _save_state(self, wb_id, state):
        key = int(wb_id)
        self._states[key] = dict(state or {})
        _write_json_atomic(_tracker_state_path(key), self._states[key])
        _persist_tracker_checkpoint(
            key,
            self._states[key],
            self._checkpoint_runtime.setdefault(key, {}),
        )

    def _session_anchor_expired(self, state, now, meter_wh):
        source = str((state or {}).get("anchor_source") or "").strip()
        if source not in SESSION_SCOPED_ANCHOR_SOURCES:
            return False
        if (state or {}).get("anchor_meter_wh") is not None or meter_wh is not None:
            return False
        anchor_ts = _timestamp((state or {}).get("anchor_sample_ts"), 0.0)
        return anchor_ts > 0.0 and now - anchor_ts > CONFIRMED_MANUAL_SOC_MAX_AGE_S

    def _expire_session_anchor(self, wb_id, state, now, connected, charging):
        expired_soc = _clamp_percent(_safe_float((state or {}).get("anchor_soc"), 0.0))
        expired_payload = {
            "soc": expired_soc,
            "source": f"{ESTIMATED_PREFIX}_expired",
            "soc_rule_confirmed": False,
            "raw_soc": expired_soc,
            "raw_source": str((state or {}).get("anchor_source") or ""),
            "raw_soc_ts": int(_timestamp((state or {}).get("anchor_sample_ts"), 0.0)),
            "car_id": (state or {}).get("car_id") or "",
            "vehicle_id": (state or {}).get("vehicle_id") or "",
            "name": (state or {}).get("name") or "",
            "capacity": _safe_float((state or {}).get("capacity_kwh"), 0.0),
            "wb": int(wb_id),
            "plugged": connected,
            "charging": charging,
            "is_interpolated": False,
            "estimate_expired": True,
            "expired_session_kwh": round(_safe_float((state or {}).get("power_integrated_wh"), 0.0) / 1000.0, 3),
            "ts": int(now),
        }
        self._write_manual_soc(wb_id, expired_payload)
        self._save_state(wb_id, {
            "wb": int(wb_id),
            "vehicle_key": (state or {}).get("vehicle_key") or "",
            "car_id": (state or {}).get("car_id") or "",
            "vehicle_id": (state or {}).get("vehicle_id") or "",
            "name": (state or {}).get("name") or "",
            "connected": connected,
            "charging": charging,
            "last_update_ts": now,
            "estimate_expired": True,
            "expired_anchor_source": expired_payload["raw_source"],
            "expired_anchor_ts": expired_payload["raw_soc_ts"],
            "expired_session_kwh": expired_payload["expired_session_kwh"],
        })

    def _manual_sample(self, wb_id, selected_id, config=None):
        data = _read_manual_soc(wb_id, None)
        if not isinstance(data, dict):
            return None
        source = str(data.get("source") or "").strip()
        source_text = source.lower()
        if (
            not mqtt_vehicle_record_allowed(data, config)
            or not source_text
            or source_text.startswith(ESTIMATED_PREFIX)
            or source_text in OPENWB_PRO_SOURCES
            or any(token in source_text for token in UNTRUSTED_SOC_SOURCE_TOKENS)
            or (
                "soc_rule_confirmed" in data
                and data.get("soc_rule_confirmed") is not True
            )
            or _soc_record_vetoed(data)
            or not _record_wallbox_binding_valid(
                data,
                wb_id,
                require_plugged=True,
                # Der per-Wallbox-Dateipfad ist bei alten manuellen
                # Nutzerankern bereits die eindeutige WB-Bindung.
                allow_legacy_missing_slot=True,
            )
        ):
            return None
        if not _is_confirmed_soc_source(source):
            return None
        now = time.time()
        if source_text in CONFIRMED_MANUAL_SOC_SOURCES:
            sample_ts = _timestamp(data.get("soc_source_ts"), 0.0)
            if sample_ts <= 0.0:
                sample_ts = _timestamp(data.get("raw_soc_ts"), 0.0)
            if sample_ts <= 0.0:
                sample_ts = _timestamp(data.get("ts"), 0.0)
            max_age_s = CONFIRMED_MANUAL_SOC_MAX_AGE_S
        else:
            if data.get("soc_rule_confirmed") is not True:
                return None
            sample_ts = _timestamp(data.get("soc_source_ts"), 0.0)
            if sample_ts <= 0.0:
                sample_ts = _timestamp(data.get("raw_soc_ts"), 0.0)
            max_age_s = vehicle_soc_max_age_s(source, config)
        if (
            not math.isfinite(sample_ts)
            or sample_ts <= 0.0
            or sample_ts > now + 300.0
            or now - sample_ts > max_age_s
        ):
            return None
        raw_soc = data.get("soc")
        if isinstance(raw_soc, bool):
            return None
        soc = _safe_float(raw_soc, -1.0)
        if not math.isfinite(soc) or soc < 0.0 or soc > 100.0:
            return None
        car_id = str(data.get("car_id") or data.get("profile_id") or "").strip()
        vehicle_id = str(data.get("vehicle_id") or "").strip()
        if (
            selected_id
            and selected_id.lower() not in NO_VEHICLE_IDS
            and not _record_matches_selected_vehicle(data, selected_id)
        ):
            return None
        profile_binding = _manual_profile_binding(data, selected_id)
        canonical_profile_id = (
            profile_binding["profile_id"]
            if profile_binding
            else ""
        )
        bound_profile = profile_binding["profile"] if profile_binding else {}
        return {
            "mqtt_vehicle_origin": data.get("mqtt_vehicle_origin"),
            "mqtt_vehicle_id": data.get("mqtt_vehicle_id") or data.get("car_id"),
            "soc": _clamp_percent(soc),
            "ts": sample_ts,
            "source": source,
            "soc_rule_confirmed": True,
            "car_id": canonical_profile_id or car_id or selected_id,
            "vehicle_id": vehicle_id,
            "name": str(
                data.get("name") or bound_profile.get("name") or ""
            ).strip(),
            "capacity_kwh": _safe_float(
                data.get("capacity"),
                _safe_float(
                    bound_profile.get("capacity", bound_profile.get("capacity_kwh")),
                    0.0,
                ),
            ),
            "profile_id": canonical_profile_id,
            "soc_profile_bound": profile_binding is not None,
        }

    def _vehicle_sample(self, wb_id, selected_id, config=None):
        if not selected_id or selected_id.lower() in NO_VEHICLE_IDS:
            return None
        now = time.time()
        # Ein Profil mit eigener Kennung findet sein Auto über die Cloud-Zuordnung.
        profile = _unique_saved_profile(selected_id) or {}
        cloud_id = _compact_id(profile.get("cloud_vehicle_id"))
        if sum(cloud_id in _compact_aliases(car) for car in _load_saved_cars()) != 1:
            cloud_id = ""
        for vehicle in _load_live_vehicles():
            linked = bool(
                cloud_id
                and cloud_id in _compact_aliases(vehicle)
                and not _matches_vehicle(vehicle, selected_id)
            )
            legacy_slot_binding = bool(
                (linked or _record_matches_selected_vehicle(vehicle, selected_id))
                and _configured_vehicle_binding_unique(
                    config,
                    wb_id,
                    selected_id,
                )
            )
            if (
                not isinstance(vehicle, dict)
                or not (linked or _matches_vehicle(vehicle, selected_id))
                or not _record_wallbox_binding_valid(
                    vehicle,
                    wb_id,
                    require_plugged=True,
                    allow_legacy_missing_slot=legacy_slot_binding,
                )
            ):
                continue
            sample = _vehicle_soc_rule_sample(vehicle, config=config, now=now)
            if sample is None:
                if _cloud_sample_time_unknown(vehicle):
                    self._anchor_detail[int(wb_id)] = CLOUD_SAMPLE_TIME_UNKNOWN_REASON
                return None
            return {
                "mqtt_vehicle_origin": vehicle.get("mqtt_vehicle_origin"),
                "mqtt_vehicle_id": vehicle.get("mqtt_vehicle_id") or vehicle.get("id"),
                "soc": sample["soc"],
                "ts": sample["source_ts"],
                "source": sample["source"],
                "soc_rule_confirmed": True,
                "car_id": str((profile if linked else vehicle).get("id") or selected_id).strip(),
                "vehicle_id": str(vehicle.get("vehicle_id") or vehicle.get("cloud_vehicle_id") or "").strip(),
                "name": str(vehicle.get("name") or "").strip(),
                "capacity_kwh": _safe_float(vehicle.get("capacity_kwh", vehicle.get("capacity")), 0.0),
            }
        return None

    def _config_sample(self, config, wb_id, selected_id):
        return None

    def _best_anchor_sample(self, wb_id, config, status, selected_id):
        for sample in (
            self._manual_sample(wb_id, selected_id, config=config),
            self._vehicle_sample(wb_id, selected_id, config=config),
            self._config_sample(config, wb_id, selected_id),
        ):
            if sample:
                return sample
        raw_status_soc = (status or {}).get("car_soc")
        status_soc = _safe_float(raw_status_soc, -1.0)
        if (
            not isinstance(raw_status_soc, bool)
            and math.isfinite(status_soc)
            and 0.0 <= status_soc <= 100.0
        ):
            source = str((status or {}).get("car_soc_source") or "").strip()
            source_ts = (
                (status or {}).get("car_soc_source_ts")
                if "car_soc_source_ts" in (status or {})
                else (status or {}).get("car_soc_raw_ts")
            )
            status_sample_record = {
                "id": (status or {}).get("car_id") or selected_id,
                "mqtt_vehicle_origin": (status or {}).get("mqtt_vehicle_origin"),
                "mqtt_vehicle_id": (status or {}).get("mqtt_vehicle_id"),
                "soc": status_soc,
                "soc_source": source,
                "soc_source_ts": source_ts,
                "soc_rule_confirmed": (status or {}).get("car_soc_rule_confirmed") is True,
            }
            for veto_key in (
                "soc_stale", "car_soc_stale", "stale",
                "estimate_expired", "soc_expired", "car_soc_expired", "expired",
                "soc_profile_binding_invalid", "car_soc_profile_binding_invalid",
                "profile_binding_invalid", "driver_status_stale",
                "driver_status_degraded", "driver_status_valid",
                "soc_profile_bound", "car_soc_profile_bound",
                "plug_state", "plugged", "is_plugged_in",
            ):
                if veto_key in (status or {}):
                    status_sample_record[veto_key] = (status or {}).get(veto_key)
            status_sample = _vehicle_soc_rule_sample(
                status_sample_record,
                config=config,
            )
            if (source not in OPENWB_PRO_SOURCES
                and not source.startswith(ESTIMATED_PREFIX)
                and _status_connected(status)
                and status_sample is not None):
                return {
                    "mqtt_vehicle_origin": (status or {}).get("mqtt_vehicle_origin"),
                    "mqtt_vehicle_id": (status or {}).get("mqtt_vehicle_id") or (status or {}).get("car_id"),
                    "soc": status_sample["soc"],
                    "ts": status_sample["source_ts"],
                    "source": status_sample["source"],
                    "soc_rule_confirmed": True,
                    "car_id": str((status or {}).get("car_id") or selected_id or "").strip(),
                    "vehicle_id": str((status or {}).get("vehicle_id") or "").strip(),
                    "name": str((status or {}).get("car_name") or "").strip(),
                    "capacity_kwh": _safe_float((status or {}).get("car_capacity_kwh"), 0.0),
                }
        return None

    def update(self, wb_id, config, status, charger_class=""):
        now = time.time()
        wb_id = int(wb_id)
        config = config or {}
        status = status or {}
        source_status = str(status.get("car_soc_source") or "").strip()
        is_openwb_pro = str(charger_class or "") == "OpenWBProCharger"
        status_soc = _safe_float(status.get("car_soc"), -1.0)

        selected_id = str(config.get(f"wb{wb_id}_car_id") or "").strip()
        if selected_id.lower() in NO_VEHICLE_IDS:
            selected_id = ""
        self._anchor_detail.pop(wb_id, None)
        # Der Zählerverlauf entsteht unabhängig von einem Anker, damit ein
        # später abgerufener Fahrzeugwert an seinem Messzeitpunkt ansetzt.
        self._record_meter_sample(wb_id, status, now, is_openwb_pro)
        binding_diagnostics = {}
        if is_openwb_pro and status.get("car_soc_invalid_reason") == "cloud_soc_ambiguous":
            status.pop("car_soc_invalid_reason", None)
        profile_binding = (
            _openwb_pro_profile_binding(
                config,
                wb_id,
                status,
                selected_id,
                now=now,
                tracker_state=self._load_state(wb_id),
                diagnostics=binding_diagnostics,
                meter_history=self._meter_history_points(
                    wb_id,
                    str(status.get("plug_session_id") or "").strip(),
                    "session_kwh",
                ),
            )
            if is_openwb_pro
            else None
        )
        # Eine Schätzung sperrt einen jüngeren, gleichprofiligen Cloud-Anker
        # nicht acht Stunden lang. Rohwerte bleiben direkt autoritativ; ohne
        # eine belastbare neuere Bindung bleibt auch die Treiberschätzung.
        bound_sample = (profile_binding or {}).get("sample") or {}
        status_sample = _openwb_pro_status_anchor_sample(
            status, set(((profile_binding or {}).get("profile") or {}).get("profile_aliases") or []),
            config, now,
        ) if is_openwb_pro else None
        newer_cloud = bool(
            bound_sample.get("source") in VEHICLE_CLOUD_SOC_SOURCES
            and _timestamp(bound_sample.get("ts"), 0.0)
            > _timestamp((status_sample or {}).get("source_ts"), 0.0) + 1.0
        )
        if source_status in OPENWB_PRO_SOURCES and status_soc >= 0.0:
            if _openwb_pro_direct_soc_fresh(status, now=now):
                if source_status == "openwb_pro_raw" or not newer_cloud:
                    self._mark_tracker_not_current(
                        wb_id, "openwb_pro_direct_soc_authoritative", now,
                        status=status,
                    )
                    return None
            else:
                status["car_soc_rule_confirmed"] = False
        if is_openwb_pro:
            if not profile_binding:
                if binding_diagnostics.get("reason") == "cloud_soc_ambiguous":
                    status.update({
                        "car_soc": None, "car_soc_source": "unknown",
                        "car_soc_rule_confirmed": False,
                        "car_soc_source_ts": None, "car_soc_raw_ts": None,
                        "car_soc_invalid_reason": "cloud_soc_ambiguous",
                    })
                failure_detail = str(binding_diagnostics.get("binding_failure") or "")
                if binding_diagnostics.get("soc_contradiction"):
                    self._latch_session_contradiction(
                        wb_id, binding_diagnostics["soc_contradiction"], now,
                    )
                self._invalidate_profile_fallback(
                    wb_id,
                    connected=_status_connected(status),
                    reason="profile_binding_invalid",
                    # Eine entwertete SoC-Bindung beweist kein Ladeende. Ohne
                    # gültigen Treiberstatus bleibt der bisherige Wert stehen.
                    charging=(
                        None
                        if _tracker_status_gap_reason(status)
                        else _status_power_w(status) > 500.0
                    ),
                    detail=failure_detail,
                )
                self._mark_tracker_not_current(
                    wb_id, "profile_binding_invalid", now, detail=failure_detail,
                    status=status,
                )
                return None
            sample = profile_binding["sample"]
            profile = profile_binding["profile"]
        else:
            sample = self._best_anchor_sample(wb_id, config, status, selected_id)
            fallback_name = str(
                (sample or {}).get("name")
                or status.get("car_name")
                or status.get("charge_template_name")
                or ""
            ).strip()
            profile = _profile_for(
                config,
                wb_id,
                selected_id,
                fallback_name=fallback_name,
            )
        capacity = _safe_float(profile.get("capacity_kwh"), 0.0)
        efficiency = _safe_float(profile.get("efficiency"), 0.90)
        efficiency = max(0.50, min(1.00, efficiency or 0.90))
        consumption = _safe_float(profile.get("consumption_kwh_100km"), 0.0)
        if not is_openwb_pro and sample and _safe_float(sample.get("capacity_kwh"), 0.0) > 0:
            capacity = _safe_float(sample.get("capacity_kwh"), capacity)
        # Cloud-Zähleranker derselben, von der Wallbox bestätigten Stecksession:
        # Das Ankeralter begrenzt die Fortschreibung nicht; regelwirksam bleibt
        # sie bis SESSION_ESTIMATE_RISE_LIMIT_PP über dem Anker.
        session_continuation = bool(
            is_openwb_pro
            and profile_binding
            and profile_binding.get("session_bound") is True
        )

        state = self._load_state(wb_id)
        previous_not_current_reason = (
            str(state.get("tracker_not_current_reason") or "")
            if state.get("tracker_current") is False
            else ""
        )
        connected = _status_connected(status)
        charging = _status_power_w(status) > 500.0
        if (
            not is_openwb_pro and connected and sample
            and state.get("session_closed") is not True
            and state.get("soc_rule_confirmed") is True
            and state.get("vehicle_key") == _compact_id(sample.get("car_id") or sample.get("vehicle_id"))
            and _cloud_zero_contradicts_session(sample.get("soc"), sample.get("source"), state.get("anchor_soc"))
        ):
            sample = None
        if profile_binding:
            meter_wh = profile_binding.get("meter_wh")
            meter_source = str(profile_binding.get("meter_source") or "")
        else:
            meter_wh, meter_source = _status_meter_wh(status)
        plug_session_id = (
            str(profile_binding.get("plug_session_id") or "").strip()
            if profile_binding
            else ""
        )
        active_car_id = str((sample or {}).get("car_id") or profile.get("id") or selected_id or "").strip()
        vehicle_key = _compact_id(active_car_id or (sample or {}).get("vehicle_id") or selected_id or f"wb{wb_id}")
        if not is_openwb_pro:
            # Fehlende Treiberdaten sind weder Stecker-Abzug noch Ladung: die
            # offene Session wird gehalten, nicht beendet und nicht integriert.
            status_gap_reason = _tracker_status_gap_reason(status)
            if status_gap_reason:
                self._hold_session_for_status_gap(
                    wb_id, state, now, status_gap_reason
                )
                return None
            if state.get("status_gap_since") is not None and connected:
                if not self._resume_after_status_gap(
                    wb_id, state, now, meter_wh, meter_source, status
                ):
                    return None
        meter_reset = (
            meter_wh is not None
            and state.get("anchor_meter_wh") is not None
            and meter_wh + 100.0 < _safe_float(state.get("anchor_meter_wh"), 0.0)
        )
        car_changed = bool(state.get("vehicle_key") and vehicle_key and state.get("vehicle_key") != vehicle_key)
        plug_session_changed = bool(
            is_openwb_pro
            and state.get("plug_session_id")
            and plug_session_id
            and state.get("plug_session_id") != plug_session_id
        )
        source_newer = False
        if sample:
            source_newer = _timestamp(sample.get("ts"), 0.0) > _timestamp(state.get("anchor_sample_ts"), 0.0) + 1.0
        # Das Auto steckt, der Cloudwert ist abgelaufen und kein neuer da: der
        # letzte Stand dieser Stecksession gilt weiter, plus geladene Energie.
        cloud_hold = bool(
            not is_openwb_pro
            and connected
            and sample is None
            and not meter_reset
            and not car_changed
            and _cloud_anchor_session_hold(state, now, config, meter_wh, charging, capacity)
        )
        state_anchor_valid = _tracker_anchor_state_valid(
            state,
            now=now,
            config=config,
            wb_id=wb_id,
            vehicle_key=vehicle_key,
            meter_estimation=is_openwb_pro and profile_binding is not None,
            session_continuation=session_continuation,
            cloud_hold=cloud_hold,
        )
        if state_anchor_valid and connected and not is_openwb_pro:
            _repair_confirmed_manual_profile_binding(state, selected_id, wb_id)
        needs_anchor = (
            not state_anchor_valid
            or (is_openwb_pro and (state.get("soc_profile_bound") is not True or not state.get("plug_session_id")))
            or not connected
            or car_changed
            or plug_session_changed
            or meter_reset
            or (sample is not None and source_newer)
        )

        if not connected:
            if state:
                self._mark_manual_unplugged(wb_id, state)
                self._save_state(wb_id, self._closed_state(wb_id, state, now))
            return None

        if needs_anchor and sample:
            previous_state = state
            if sample.get("anchor_meter_wh") is not None:
                anchor_meter_wh = _safe_float(sample.get("anchor_meter_wh"), meter_wh)
                anchor_meter_basis = str(sample.get("anchor_meter_basis") or "")
            elif (
                str(sample.get("source") or "").strip().lower() in VEHICLE_CLOUD_SOC_SOURCES
                and meter_wh is not None
            ):
                # Cloudwert am Zählerstand seines Messzeitpunkts verankern.
                history_start_ts = _status_session_start_ts(status)
                anchor_meter_wh, anchor_meter_basis = _meter_wh_at_sample(
                    self._meter_history_points(
                        wb_id,
                        f"start:{int(history_start_ts)}" if history_start_ts > 0.0 else "connected",
                        meter_source,
                    ),
                    sample.get("ts"), now, meter_wh,
                    session_started_ts=history_start_ts,
                    session_scoped=meter_source == "session_kwh",
                    capacity_kwh=capacity,
                    max_power_w=_history_start_max_power_w(
                        config, status, wb_id, openwb_pro=is_openwb_pro,
                    ),
                )
            else:
                anchor_meter_wh, anchor_meter_basis = meter_wh, "current"
            state = {
                "wb": wb_id,
                "vehicle_key": vehicle_key,
                "car_id": active_car_id,
                "vehicle_id": str(sample.get("vehicle_id") or profile.get("vehicle_id") or "").strip(),
                "name": str(sample.get("name") or profile.get("name") or active_car_id or "").strip(),
                "anchor_soc": _clamp_percent(sample.get("soc")),
                "anchor_sample_ts": _timestamp(sample.get("ts"), 0.0),
                "anchor_source": str(sample.get("source") or ""),
                "mqtt_vehicle_origin": sample.get("mqtt_vehicle_origin"),
                "mqtt_vehicle_id": sample.get("mqtt_vehicle_id") or sample.get("car_id"),
                "anchor_meter_wh": anchor_meter_wh,
                "anchor_meter_basis": anchor_meter_basis,
                "last_meter_wh": meter_wh,
                "meter_source": meter_source,
                "power_integrated_wh": 0.0,
                "last_update_ts": now,
                "capacity_kwh": capacity,
                "efficiency": efficiency,
                "consumption_kwh_100km": consumption,
                "profile_id": str(sample.get("profile_id") or profile.get("id") or "").strip(),
                "soc_profile_bound": sample.get("soc_profile_bound") is True,
                "soc_rule_confirmed": sample.get("soc_rule_confirmed") is True,
                "plug_session_id": plug_session_id,
            }
            if is_openwb_pro:
                self._log_session_reanchor(wb_id, previous_state, state)
        elif not state_anchor_valid:
            if (
                not is_openwb_pro
                and state.get("charged_since_anchor") is not True
                and str(state.get("anchor_source") or "").strip().lower()
                in VEHICLE_CLOUD_SOC_SOURCES
                and (charging or _cloud_anchor_energy_wh(state, meter_wh) > IDLE_HOLD_MAX_WH)
            ):
                # Ladung seit dem Anker ohne bekannte Akkukapazität: Der Stand
                # lässt sich nicht fortschreiben, nur ein neuer Cloudwert gilt.
                state["charged_since_anchor"] = True
                if state.pop("cloud_hold_since", None) is not None:
                    self._end_idle_hold(wb_id, now)
                self._save_state(wb_id, state)
            self._mark_tracker_not_current(
                wb_id, "anchor_invalid", now,
                detail=self._anchor_detail.get(wb_id, ""),
                status=status,
            )
            return None

        if not _tracker_anchor_state_valid(
            state,
            now=now,
            config=config,
            wb_id=wb_id,
            vehicle_key=vehicle_key,
            meter_estimation=is_openwb_pro and profile_binding is not None,
            session_continuation=session_continuation,
            cloud_hold=cloud_hold,
        ):
            return None

        # Ein kompatibler Legacy-Manuellanker ohne Feld wurde oben nur nach
        # vollständiger Quellen-, Zeit-, Werte- und Veto-Prüfung akzeptiert.
        # Bei Fortschreibung bleibt ein Cloud-Anker vor dem ersten bekannten
        # Stützpunkt nur Anzeige, wenn die unbekannte Vorenergie mehr als
        # 0,5 Prozentpunkte betragen kann oder die Kapazität unbekannt ist.
        history_incomplete = state.get("anchor_meter_basis") == "history_start"
        state["soc_rule_confirmed"] = True

        if self._session_anchor_expired(state, now, meter_wh):
            self._expire_session_anchor(wb_id, state, now, connected, charging)
            return None

        raw_cloud_only = is_openwb_pro and capacity <= 0
        if raw_cloud_only:
            # Ein vorhandener Cloudwert benötigt keine Rechenkapazität. Ohne
            # Interpolation gilt seine rohe Frist, nicht die längere Schätzfrist.
            if state.get("anchor_source") not in VEHICLE_CLOUD_SOC_SOURCES or not _tracker_anchor_state_valid(
                state, now=now, config=config, wb_id=wb_id,
                vehicle_key=vehicle_key, meter_estimation=False,
            ):
                self._mark_tracker_not_current(
                    wb_id, "profile_capacity_unknown", now, status=status,
                )
                return None

        native_session_energy = bool(
            charger_class in ("E3DCCharger", "E3DCMultiConnectCharger")
            and "session_kwh_valid" in status
        )
        if native_session_energy and meter_wh is not None and state.get("anchor_meter_wh") is None:
            # Erst die gültige native Sitzungsenergie eröffnet einen Zähleranker.
            # Energie vor einem später gesetzten SoC-Anker wird nicht geschätzt.
            start = _status_session_start_ts(status)
            anchor_at_start = bool(start > 0.0
                and _timestamp(state.get("anchor_sample_ts"), now) <= start
                and status.get("session_kwh_lower_bound") is False)
            state["anchor_meter_wh"] = 0.0 if anchor_at_start else meter_wh
            state["anchor_meter_basis"] = "native_session_first_valid"
        last_update = _timestamp(state.get("last_update_ts"), now)
        # Native Box: Es zählt die Sitzungsenergie; nur solange sie beim Laden
        # fehlt, überbrückt die gemessene Leistung.
        if (
            (not native_session_energy or meter_wh is None)
            and not raw_cloud_only
            and charging
            and now > last_update
        ):
            dt_s = min(max(0.0, now - last_update), 300.0)
            power_w = _status_power_w(status)
            if power_w > 50.0 and dt_s > 0.0:
                state["power_integrated_wh"] = _safe_float(state.get("power_integrated_wh"), 0.0) + power_w * dt_s / 3600.0

        meter_delta_wh = 0.0
        anchor_meter = state.get("anchor_meter_wh")
        if meter_wh is not None and anchor_meter is not None and meter_wh >= _safe_float(anchor_meter, 0.0):
            meter_delta_wh = max(0.0, meter_wh - _safe_float(anchor_meter, 0.0))
            state["last_meter_wh"] = meter_wh
            state["meter_source"] = meter_source
        delivered_wh = 0.0 if raw_cloud_only else max(
            meter_delta_wh, _safe_float(state.get("power_integrated_wh"), 0.0),
        )
        if native_session_energy:
            state["power_integrated_wh"] = delivered_wh

        state["wb"] = wb_id
        state["connected"] = connected
        state["charging"] = charging
        state["last_update_ts"] = now
        state["capacity_kwh"] = None if raw_cloud_only else capacity
        if is_openwb_pro:
            state["capacity_reason"] = profile.get("capacity_reason")
        state["efficiency"] = efficiency
        state["consumption_kwh_100km"] = consumption
        session_start_ts = _status_session_start_ts(status)
        if session_start_ts > 0.0:
            state["session_start_ts"] = session_start_ts
        state["tracker_current"] = True
        state.pop("tracker_not_current_reason", None)
        state.pop("tracker_not_current_since", None)
        state.pop("tracker_not_current_detail", None)
        state.pop("plug_values_stale", None)
        state.pop("plug_values_ts", None)
        estimated_soc = None
        if raw_cloud_only:
            estimated_soc = _clamp_percent(state.get("anchor_soc"))
        elif capacity > 0:
            estimated_soc = _clamp_percent(
                _safe_float(state.get("anchor_soc"), 0.0)
                + (delivered_wh / 1000.0) * efficiency / capacity * 100.0
            )
        elif cloud_hold:
            # Ohne Profilkapazität gibt es keine Fortschreibung; ohne Ladung
            # braucht der gehaltene Cloudwert auch keine.
            estimated_soc = _clamp_percent(state.get("anchor_soc"))
        anchor_soc_value = _clamp_percent(state.get("anchor_soc"))
        rise_pp = (
            max(0.0, estimated_soc - anchor_soc_value)
            if estimated_soc is not None
            else 0.0
        )
        # Ohne Cloudkorrektur ist die Fortschreibung nur bis zur Anstiegsgrenze
        # regelwirksam; darüber bleibt sie Anzeige („geschätzt, unbestätigt“).
        rise_limited = bool(
            (session_continuation or cloud_hold)
            and not raw_cloud_only
            and estimated_soc is not None
            and rise_pp > SESSION_ESTIMATE_RISE_LIMIT_PP
        )
        # Ein frischer, unverändert ausgegebener Cloud-Rohwert benötigt keinen
        # vollständigen Energieverlauf. Erst die Fortschreibung ist davon abhängig.
        fresh_cloud_raw = bool(
            state.get("anchor_source") in VEHICLE_CLOUD_SOC_SOURCES
            and delivered_wh == 0.0
            and float(now) - _timestamp(state.get("anchor_sample_ts"), 0.0)
            <= vehicle_soc_max_age_s(state.get("anchor_source"), config)
        )
        if cloud_hold:
            # Ohne Ladung seit dem Anker bleibt der Cloudwert ein Rohwert, auch
            # wenn der Zählerverlauf zu Beginn unvollständig war.
            fresh_cloud_raw = fresh_cloud_raw or delivered_wh <= IDLE_HOLD_MAX_WH
            if state.get("cloud_hold_since") is None:
                state["cloud_hold_since"] = now
                logger.info(
                    "[WB%d] Fahrzeug-SoC-Tracker: Kein neuer Fahrzeugwert; der letzte "
                    "(%.0f %% von %s) gilt weiter, plus geladene Energie, bis abgesteckt wird "
                    "oder ein neuer Wert kommt.",
                    wb_id,
                    _safe_float(state.get("anchor_soc"), 0.0),
                    time.strftime("%H:%M", time.localtime(_timestamp(state.get("anchor_sample_ts"), now))),
                )
        else:
            state.pop("cloud_hold_since", None)
        history_incomplete = history_incomplete and not fresh_cloud_raw
        display_only = rise_limited or history_incomplete
        display_only_reason = (
            SOC_ANCHOR_HISTORY_INCOMPLETE_REASON
            if history_incomplete else SOC_ESTIMATE_RISE_LIMIT_REASON
        )
        if display_only:
            if state.get("display_only_since") is None:
                state["display_only_since"] = now
                state["display_only_reason"] = display_only_reason
                logger.info(
                    "[WB%d] Fahrzeug-SoC-Tracker: Schätzung liegt %.1f Pp über dem letzten "
                    "bestätigten Fahrzeugwert (Grenze %.0f Pp, %s). Sie läuft in derselben "
                    "Stecksession als unbestätigte Anzeige weiter; Ziel-SoC und Planung "
                    "warten auf einen neueren Fahrzeugwert.",
                    wb_id,
                    rise_pp,
                    SESSION_ESTIMATE_RISE_LIMIT_PP,
                    display_only_reason,
                )
        else:
            state.pop("display_only_since", None)
            state.pop("display_only_reason", None)
        self._save_state(wb_id, state)
        if previous_not_current_reason and previous_not_current_reason != "status_gap":
            logger.info(
                "[WB%d] Fahrzeug-SoC-Tracker: Schätzung läuft wieder (zuvor: %s).",
                wb_id, previous_not_current_reason,
            )

        if estimated_soc is None:
            return None

        raw_source = str(state.get("anchor_source") or "")
        anchor_sample_ts = _timestamp(state.get("anchor_sample_ts"), 0.0)
        # Ein Rohwert bleibt nur innerhalb seiner eigenen Frist ein Rohwert. Eine
        # sitzungsgebundene Fortschreibung jenseits davon ist eine Schätzung,
        # auch wenn seit dem Anker noch keine Energie geflossen ist.
        raw_age_expired = bool(
            float(now) - anchor_sample_ts > vehicle_soc_max_age_s(raw_source, config)
        )
        derived_source = bool(
            delivered_wh > 20.0
            or (session_continuation and not raw_cloud_only and raw_age_expired)
            or (cloud_hold and raw_age_expired)
        )
        source = f"{ESTIMATED_PREFIX}_from_{raw_source}" if derived_source else raw_source
        age_contract = vehicle_soc_age_contract(source, config)
        if age_contract is None:
            return None
        result = {
            "mqtt_vehicle_origin": state.get("mqtt_vehicle_origin"),
            "mqtt_vehicle_id": state.get("mqtt_vehicle_id") or state.get("car_id"),
            "soc": round(estimated_soc, 1),
            "source": source,
            "soc_rule_confirmed": (
                state.get("soc_rule_confirmed") is True
                and _is_confirmed_soc_source(raw_source)
                and not display_only
            ),
            "raw_soc": round(_safe_float(state.get("anchor_soc"), estimated_soc), 1),
            "raw_source": raw_source,
            "raw_soc_ts": int(anchor_sample_ts),
            "soc_source_ts": int(anchor_sample_ts),
            "soc_age_contract": age_contract["schema_version"],
            "soc_age_contract_source": age_contract["source"],
            "soc_max_age_s": age_contract["max_age_s"],
            # Bei einer Profilbindung ohne Pro-Live-ID bleibt die Runtime-ID
            # leer. Das Profil wird separat transportiert und ist keine
            # Behauptung einer stabilen, von der Wallbox gelesenen Identität.
            "car_id": (
                str(status.get("car_id") or "").strip()
                if state.get("soc_profile_bound") is True
                else state.get("car_id") or active_car_id
            ),
            "vehicle_id": (
                str(status.get("vehicle_id") or "").strip()
                if state.get("soc_profile_bound") is True
                else state.get("vehicle_id") or ""
            ),
            "name": state.get("name") or profile.get("name") or active_car_id,
            "capacity": state["capacity_kwh"],
            "wb": wb_id,
            "plugged": connected,
            "charging": charging,
            "is_interpolated": delivered_wh > 20.0,
            "profile_id": state.get("profile_id") or "",
            "soc_profile_bound": state.get("soc_profile_bound") is True,
            # Diese Zuordnung dient ausschließlich SoC/Anzeige/Planung. Sie
            # beweist weder die aktuelle Stecksession noch eine OBC-Grenze.
            "identity_scope": "soc_profile_only",
            "stable_vehicle_identity_current": False,
            "plug_session_id": state.get("plug_session_id") or "",
            "session_kwh": round(
                meter_wh / 1000.0
                if state.get("meter_source") == "session_kwh"
                and meter_wh is not None
                else delivered_wh / 1000.0,
                3,
            ),
            "ts": int(now),
        }
        if is_openwb_pro:
            result["capacity_reason"] = profile.get("capacity_reason")
        if cloud_hold and result.get("soc_profile_bound") is not True:
            # Der gehaltene Cloudwert gehört zum gesteckten Auto, nicht zu einem
            # Profil; er behauptet deshalb keine Profilbindung. Der Planer
            # verwirft jeden Datensatz mit „soc_profile_bound: false“ und fiele sonst
            # auf 0 % zurück (die ursprüngliche Ursache; Feldfalltest rot ohne diese Zeile).
            result.pop("soc_profile_bound", None)
        if (session_continuation or cloud_hold) and derived_source:
            # Sitzungsvertrag: Verbraucher werten statt des Ankeralters die
            # laufende Bestätigung dieser Stecksession durch den Tracker aus.
            result.update({
                "soc_session_contract": SESSION_ESTIMATE_CONTRACT,
                "soc_session_confirmed_ts": int(now),
                "soc_session_max_age_s": SESSION_ESTIMATE_CONFIRM_MAX_AGE_S,
                "soc_session_rise_pp": round(rise_pp, 1),
                "soc_session_rise_limit_pp": SESSION_ESTIMATE_RISE_LIMIT_PP,
            })
        if state.get("anchor_meter_basis"):
            result["anchor_meter_basis"] = str(state.get("anchor_meter_basis"))
        if display_only:
            # Nur Anzeige („geschätzt, unbestätigt“): Ziel-SoC, `Auto voll`
            # und Planung bleiben bis zu einem neueren Fahrzeugwert geschlossen.
            result["estimate_unconfirmed"] = True
            result["estimate_unconfirmed_reason"] = display_only_reason
            result["soc_display_only"] = True
        if (
            state.get("meter_source") == "session_kwh"
            and state.get("anchor_meter_wh") is not None
        ):
            result["anchor_session_kwh"] = round(
                _safe_float(state.get("anchor_meter_wh"), 0.0) / 1000.0,
                3,
            )
        explicit_total_range = current_explicit_openwb_total_range(status, now_ts=now)
        explicit_charged_range = current_explicit_openwb_charged_range(status, now_ts=now)
        if consumption > 0:
            result["consumption_kwh_100km"] = consumption
        if explicit_total_range:
            result.update(explicit_total_range)
        elif consumption > 0 and capacity > 0 and not raw_cloud_only:
            result["range_km"] = round((capacity * estimated_soc / 100.0) / consumption * 100.0, 0)
            result["range_source"] = "wallbox_estimated_consumption"
            result["range_explicit"] = False
        if explicit_charged_range:
            result["charged_range_km"] = explicit_charged_range["range_km"]
            result["charged_range_source"] = explicit_charged_range["range_source"]
            result["charged_range_observed_ts"] = explicit_charged_range["range_observed_ts"]
            result["charged_range_source_ts"] = explicit_charged_range["range_source_ts"]
            result["charged_range_source_ts_explicit"] = explicit_charged_range[
                "range_source_ts_explicit"
            ]
            result["charged_range_vehicle_key"] = explicit_charged_range["range_vehicle_key"]
            result["charged_range_explicit"] = True
        elif consumption > 0 and capacity > 0 and not raw_cloud_only:
            result["charged_range_km"] = round(max(0.0, (delivered_wh / 1000.0) * efficiency / consumption * 100.0), 1)
            result["charged_range_source"] = "wallbox_estimated_consumption"
            result["charged_range_explicit"] = False
        self._write_manual_soc(wb_id, result)
        return result

    def _write_manual_soc(self, wb_id, payload):
        path = _manual_soc_path(wb_id)
        _write_json_atomic(path, payload)

    def _end_idle_hold(self, wb_id, now):
        """Entwertet den gehaltenen Cloudwert, wenn das Auto ohne bekannte Kapazität lädt."""

        data = _read_manual_soc(wb_id, None)
        if not isinstance(data, dict) or not str(data.get("source") or "").startswith(ESTIMATED_PREFIX):
            return
        for key in DISPLAY_ONLY_ESTIMATE_KEYS + SESSION_ESTIMATE_KEYS:
            data.pop(key, None)
        data.update({
            "source": f"{ESTIMATED_PREFIX}_idle_hold_ended",
            "soc_rule_confirmed": False,
            "charging": True,
            "is_interpolated": False,
            "estimate_expired": True,
            "ts": int(now),
        })
        self._write_manual_soc(wb_id, data)

    def _closed_state(self, wb_id, state, now, reason=""):
        closed = {
            "wb": int(wb_id),
            "vehicle_key": (state or {}).get("vehicle_key") or "",
            "car_id": (state or {}).get("car_id") or "",
            "vehicle_id": (state or {}).get("vehicle_id") or "",
            "name": (state or {}).get("name") or "",
            "connected": False,
            "charging": False,
            "last_update_ts": now,
            "session_closed": True,
            "closed_anchor_source": (state or {}).get("anchor_source") or "",
            "closed_anchor_ts": int(_timestamp((state or {}).get("anchor_sample_ts"), now)),
            "closed_session_kwh": round(_safe_float((state or {}).get("power_integrated_wh"), 0.0) / 1000.0, 3),
        }
        if reason:
            closed["closed_reason"] = str(reason)
        return closed

    def _mark_tracker_not_current(self, wb_id, reason, now, detail="", status=None):
        """Kennzeichnet einen nicht mehr fortgeschriebenen Trackerzustand.

        Der Zustand bleibt als Diagnose erhalten, trägt aber ausdrücklich
        ``tracker_current=False`` samt Grund und Zeitpunkt, statt mit altem
        ``last_update_ts`` wie ein laufender Tracker auszusehen. ``detail``
        nennt den konkreten Auslöser, etwa ``no_session_anchor``.

        ``connected``/``charging`` folgen dabei der aktuellen gültigen
        Wallboxmessung. Ohne gültige Messung werden sie nicht fortgeschrieben,
        sondern ausdrücklich als veraltet markiert (``plug_values_stale``).
        """

        state = self._load_state(wb_id)
        if state.get("session_closed") is True:
            return
        detail = str(detail or "")
        if not state:
            if detail != CLOUD_SAMPLE_TIME_UNKNOWN_REASON:
                return
            # Noch kein Anker: Ein Cloudwert ohne Messzeitpunkt bleibt trotzdem
            # als Grund in der Diagnose sichtbar, ohne einen Anker vorzutäuschen.
            state = {"wb": int(wb_id)}
        same_reason = bool(
            state.get("tracker_current") is False
            and state.get("tracker_not_current_reason") == reason
        )
        same_detail = str(state.get("tracker_not_current_detail") or "") == detail
        plug_values = _measured_plug_values(status)
        if plug_values is None:
            plug_changes = {"plug_values_stale": True}
        else:
            plug_changes = {
                "connected": plug_values[0],
                "charging": plug_values[1],
                "plug_values_stale": False,
            }
        plug_unchanged = all(
            bool(state.get(key, False)) == value for key, value in plug_changes.items()
        )
        if same_reason and same_detail and plug_unchanged:
            return
        marked = dict(state)
        marked["tracker_current"] = False
        marked["tracker_not_current_reason"] = str(reason or "")
        marked["tracker_not_current_since"] = (
            state.get("tracker_not_current_since", now) if same_reason else now
        )
        if detail:
            marked["tracker_not_current_detail"] = detail
        else:
            marked.pop("tracker_not_current_detail", None)
        marked.update(plug_changes)
        if plug_values is not None:
            marked["plug_values_ts"] = now
        self._save_state(wb_id, marked)
        if same_reason and same_detail:
            return
        logger.info(
            "[WB%d] Fahrzeug-SoC-Tracker: Schätzung wird nicht fortgeschrieben (%s%s).",
            int(wb_id), reason, f": {detail}" if detail else "",
        )

    def _latch_session_contradiction(self, wb_id, contradiction, now):
        """Sperrt die Fortschreibung dieser Stecksession nach einem unplausiblen Cloudwert."""

        state = self._load_state(wb_id)
        plug_session_id = str((contradiction or {}).get("plug_session_id") or "")
        if (
            not state
            or not plug_session_id
            or state.get("plug_session_id") != plug_session_id
            or state.get("soc_session_contradiction") == plug_session_id
        ):
            return
        state["soc_session_contradiction"] = plug_session_id
        state["soc_session_contradiction_since"] = now
        self._save_state(wb_id, state)
        logger.warning(
            "[WB%d] Fahrzeug-SoC-Tracker: Cloudwert %.1f %% ohne Cloud-Steckermeldung passt "
            "nicht zur laufenden Stecksession (möglich %.1f–%.1f %%). Korrektur verworfen, "
            "Schätzung dieser Stecksession gesperrt bis zu einem Cloudwert mit Steckermeldung "
            "oder einer neuen Stecksession.",
            int(wb_id),
            _safe_float(contradiction.get("soc"), -1.0),
            _safe_float(contradiction.get("min_soc"), -1.0),
            _safe_float(contradiction.get("max_soc"), -1.0),
        )

    def _log_session_reanchor(self, wb_id, previous, current):
        """Protokolliert eine Ankerkorrektur innerhalb derselben Stecksession.

        Die Abweichung zwischen alter Schätzung und neuem Fahrzeugwert ist der
        Beleg für die Drift der Fortschreibung.
        """

        try:
            if (
                not isinstance(previous, dict)
                or not previous.get("plug_session_id")
                or previous.get("plug_session_id") != current.get("plug_session_id")
                or previous.get("anchor_soc") is None
                or _timestamp(current.get("anchor_sample_ts"), 0.0)
                <= _timestamp(previous.get("anchor_sample_ts"), 0.0) + 1.0
            ):
                return
            capacity = _safe_float(previous.get("capacity_kwh"), 0.0)
            efficiency = _safe_float(previous.get("efficiency"), 0.90)
            delta_wh = max(
                0.0,
                _safe_float(current.get("anchor_meter_wh"), 0.0)
                - _safe_float(previous.get("anchor_meter_wh"), 0.0),
            )
            previous_soc = _safe_float(previous.get("anchor_soc"), 0.0)
            if capacity > 0.0:
                previous_soc += (delta_wh / 1000.0) * efficiency / capacity * 100.0
            previous_soc = _clamp_percent(previous_soc)
            new_soc = _clamp_percent(current.get("anchor_soc"))
            logger.info(
                "[WB%d] Fahrzeug-SoC-Tracker: neuerer Fahrzeugwert %.1f %% ersetzt den "
                "Anker derselben Stecksession (Schätzung zuvor %.1f %%, Abweichung "
                "%+.1f Pp nach %.2f kWh seit dem alten Anker%s).",
                int(wb_id), new_soc, previous_soc, new_soc - previous_soc,
                delta_wh / 1000.0,
                "; vorher nur Anzeige" if previous.get("display_only_since") is not None else "",
            )
        except Exception as exc:
            logger.debug("SoC-Tracker: Ankerprotokoll nicht möglich: %s", exc)

    def _hold_session_for_status_gap(self, wb_id, state, now, reason):
        """Hält eine offene Session während ungültiger Treiberdaten an."""

        if not _tracker_session_open(state):
            return
        since = _timestamp(state.get("status_gap_since"), 0.0)
        if since <= 0.0:
            held = dict(state)
            held["status_gap_since"] = now
            held["status_gap_reason"] = str(reason or "")
            held["tracker_current"] = False
            held["tracker_not_current_reason"] = "status_gap"
            held["tracker_not_current_since"] = now
            self._save_state(wb_id, held)
            logger.info(
                "[WB%d] Fahrzeug-SoC-Tracker: Treiberstatus ungültig (%s), "
                "Session wird gehalten statt beendet.",
                int(wb_id), reason,
            )
            return
        if now - since > TRACKER_STATUS_GAP_MAX_S:
            self._close_after_status_gap(wb_id, state, now, "status_gap_timeout")

    def _resume_after_status_gap(self, wb_id, state, now, meter_wh, meter_source, status):
        """Setzt dieselbe Session nach einer Datenlücke fort oder beendet sie.

        Fortgesetzt wird nur bei belegter Kontinuität: Lücke innerhalb der
        Frist, kein zurückgesetzter Sessionzähler und keine abweichende
        Session-Startzeit. Energie der Lücke kommt ausschließlich aus dem
        Zähler; die Leistungsintegration überspringt die Lücke.
        """

        since = _timestamp(state.get("status_gap_since"), 0.0)
        gap_s = now - since if since > 0.0 else -1.0
        if gap_s < 0.0 or gap_s > TRACKER_STATUS_GAP_MAX_S:
            self._close_after_status_gap(wb_id, state, now, "status_gap_timeout")
            return False
        last_meter = state.get("last_meter_wh")
        if (
            meter_wh is not None
            and last_meter is not None
            and str(state.get("meter_source") or "") == str(meter_source or "")
            and meter_wh + TRACKER_METER_RESET_TOLERANCE_WH < _safe_float(last_meter, 0.0)
        ):
            self._close_after_status_gap(
                wb_id, state, now, "status_gap_meter_reset",
                detail="Zähler %.0f Wh < %.0f Wh" % (
                    float(meter_wh), _safe_float(last_meter, 0.0)
                ),
            )
            return False
        stored_start = _timestamp(state.get("session_start_ts"), 0.0)
        current_start = _status_session_start_ts(status)
        if (
            stored_start > 0.0
            and current_start > 0.0
            and abs(current_start - stored_start) > TRACKER_SESSION_START_TOLERANCE_S
        ):
            self._close_after_status_gap(
                wb_id, state, now, "status_gap_session_changed"
            )
            return False
        state["last_update_ts"] = now
        state["last_status_gap_s"] = round(gap_s, 1)
        state["last_status_gap_reason"] = str(state.get("status_gap_reason") or "")
        state.pop("status_gap_since", None)
        state.pop("status_gap_reason", None)
        logger.info(
            "[WB%d] Fahrzeug-SoC-Tracker: Treiberstatus wieder gültig nach %.0f s, "
            "dieselbe Session wird fortgesetzt.",
            int(wb_id), gap_s,
        )
        return True

    def _close_after_status_gap(self, wb_id, state, now, reason, detail=""):
        """Beendet eine gehaltene Session ausfallsicher ohne Stecker-Behauptung."""

        data = _read_manual_soc(wb_id, None)
        if isinstance(data, dict):
            data_ts = _timestamp(data.get("raw_soc_ts", data.get("ts")), 0.0)
            state_ts = _timestamp((state or {}).get("anchor_sample_ts"), 0.0)
            source = str(data.get("source") or "")
            if source.startswith(ESTIMATED_PREFIX) or data_ts <= state_ts + 1.0:
                for key in DISPLAY_ONLY_ESTIMATE_KEYS + SESSION_ESTIMATE_KEYS:
                    data.pop(key, None)
                data.update({
                    "source": f"{ESTIMATED_PREFIX}_{reason}_expired",
                    "soc_rule_confirmed": False,
                    "plugged": False,
                    "charging": False,
                    "is_interpolated": False,
                    "estimate_expired": True,
                    "session_closed": True,
                    "ts": int(now),
                })
                self._write_manual_soc(wb_id, data)
        self._save_state(wb_id, self._closed_state(wb_id, state, now, reason=reason))
        logger.info(
            "[WB%d] Fahrzeug-SoC-Tracker: gehaltene Session beendet (%s%s).",
            int(wb_id), reason, f"; {detail}" if detail else "",
        )

    def _invalidate_profile_fallback(self, wb_id, connected, reason, charging=None,
                                     detail=""):
        """Sperre eine nicht mehr belastbar gebundene Pro-/Profil-Schätzung.

        ``charging`` ist der gemessene Ladezustand der Wallbox. Die Entwertung
        des SoC beweist kein Ladeende; ``None`` lässt den bisherigen Wert stehen.
        """

        data = _read_manual_soc(wb_id, None)
        if not isinstance(data, dict):
            return
        source = str(data.get("source") or "").strip()
        if (
            source not in OPENWB_PRO_SOURCES
            and data.get("soc_profile_bound") is not True
        ):
            return
        for key in (
            ("estimate_unconfirmed", "profile_binding_detail")
            + DISPLAY_ONLY_ESTIMATE_KEYS
            + SESSION_ESTIMATE_KEYS
        ):
            data.pop(key, None)
        data.update({
            "source": f"{ESTIMATED_PREFIX}_{str(reason or 'invalid')}",
            "soc_rule_confirmed": False,
            "plugged": bool(connected),
            "is_interpolated": False,
            "estimate_expired": True,
            "soc_profile_binding_invalid": True,
            "ts": int(time.time()),
        })
        if charging is not None:
            data["charging"] = bool(charging)
        if detail:
            data["profile_binding_detail"] = str(detail)
        self._write_manual_soc(wb_id, data)

    def _mark_manual_unplugged(self, wb_id, state):
        data = _read_manual_soc(wb_id, None)
        if not isinstance(data, dict):
            return
        source = str(data.get("source") or "")
        data_ts = _timestamp(data.get("raw_soc_ts", data.get("ts")), 0.0)
        state_ts = _timestamp((state or {}).get("anchor_sample_ts"), 0.0)
        if not source.startswith(ESTIMATED_PREFIX) and data_ts > state_ts + 1.0:
            return
        raw_source = str(data.get("raw_source") or (state or {}).get("anchor_source") or source or "")
        raw_soc = _clamp_percent(_safe_float(data.get("raw_soc", (state or {}).get("anchor_soc", data.get("soc"))), 0.0))
        estimate = _unplugged_estimate(data, state)
        data.update({
            "soc": raw_soc,
            "source": f"{ESTIMATED_PREFIX}_unplugged",
            "soc_rule_confirmed": False,
            "raw_soc": raw_soc,
            "raw_source": raw_source,
            "raw_soc_ts": int(_timestamp((state or {}).get("anchor_sample_ts"), data_ts or time.time())),
            "plugged": False,
            "charging": False,
            "session_closed": True,
            "ts": int(time.time()),
        })
        for key in UNPLUGGED_ESTIMATE_KEYS + DISPLAY_ONLY_ESTIMATE_KEYS + SESSION_ESTIMATE_KEYS:
            data.pop(key, None)
        if estimate:
            # Der letzte Schätzwert der Session bleibt als unbestätigte Anzeige
            # stehen. Quelle und soc_rule_confirmed=false sperren ihn weiter als
            # Regelwert und als Anker einer neuen Schätzung.
            data.update(estimate)
        self._write_manual_soc(wb_id, data)
