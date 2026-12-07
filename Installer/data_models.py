#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Typed snapshots for the JSON edges used by the control managers.

The productive files stay plain JSON/dict for compatibility.  These models sit
just inside the edge and give tests and review code stable field names.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional

# Gemeinsame Messfrist der Speicherregelung und ihrer Konfigurationsprüfung.
LIVE_SAMPLE_MAX_AGE_S = 10.0

# Karenz nur für den Stale-Wächter des Marktplans (plan_expired). valid_until_ts ist
# created_ts + 15 min, der Folgeplan steht aber erst nach dem Ende des Simulator-Laufs in der Datei (gemessen
# ~0,5 s + Jitter; auf langsamen Hosts bis ~9 s). Ohne Karenz sah jeder Regelzyklus in dieser Lücke einen
# abgelaufenen Plan (Entladefreigabe für einen Zyklus, GRID -> AUTO -> GRID). 20 s = mehr als das Doppelte der
# längsten beobachteten Laufzeit plus ein Regelzyklus, weit unter dem Slot; Vertragsende bleibt unverändert.
# Steht hier, damit Marktökonomie, Speicherdienst und Speicherkern dieselbe Definition lesen.
PLAN_STALE_GRACE_MS = 20 * 1000


def parse_mqtt_vehicle_allowlist(raw):
    """None = offen, leere Menge = ungültig/geschlossen; Segmente bleiben exakt."""
    if raw is None or raw == "":
        return None, True
    if not isinstance(raw, str):
        return frozenset(), False
    if not raw.strip(" \t\r\n\v\f"):
        return None, True
    names = [name.strip(" \t\r\n\v\f") for name in raw.split(",")]
    try:
        valid = all(name and not any(c in name for c in "/#+")
                    and not any(ord(c) < 32 or ord(c) == 127 for c in name)
                    and len(name.encode("utf-8")) <= 65535 for name in names)
    except UnicodeError:
        valid = False
    return (frozenset(names), True) if valid else (frozenset(), False)


def mqtt_vehicle_record_allowed(record, config=None):
    """Entwertet nur generische MQTT-Werte, einschließlich alter Fortschreibungen."""
    config = config if isinstance(config, dict) else {}
    allowed, valid = parse_mqtt_vehicle_allowlist(config.get("mqtt_vehicle_allowlist"))
    if allowed is None:
        return True
    record = record if isinstance(record, dict) else {}
    # Dieselben Leerzeichen wie im Listenparser und im PHP-Leser (mqttVehicleRecordAllowed).
    def first_text(*keys):
        return next((record[key].strip(" \t\r\n\v\f") for key in keys
                     if isinstance(record.get(key), str) and record[key].strip(" \t\r\n\v\f")), "")

    source = first_text("soc_source", "source", "anchor_source").lower()
    if source == "vehicle_cached_last_confirmed":
        source = str(record.get("soc_source_previous") or "").strip(" \t\r\n\v\f").lower()
    mqtt_source = source in ("mqtt", "mqtt_retained", "wallbox_estimated_from_mqtt",
                             "wallbox_estimated_from_mqtt_retained")
    origin = record.get("mqtt_vehicle_origin")
    if not mqtt_source and not (not source and origin == "generic"):
        return True
    if origin == "dedicated":
        return True
    name = first_text("mqtt_vehicle_id", "id", "car_id")
    if origin != "generic":
        # Der Altproduzent speicherte weder Topic noch Eingangsart.
        # Erst eine neue Nachricht belegt die dedizierte oder generische Herkunft.
        return False
    return bool(valid and name and name in allowed)


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return float(default)
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return float(default)
        text = str(value).strip().replace(",", ".")
        if text == "" or text.lower() in ("none", "null", "nan", "inf", "infinity"):
            return float(default)
        result = float(text)
        return result if math.isfinite(result) else float(default)
    except Exception:
        return float(default)


def safe_int(value: Any, default: int = 0) -> int:
    return int(round(safe_float(value, default)))


def _first_number(data: Dict[str, Any], keys: Iterable[str], default: float = 0.0) -> float:
    for key in keys:
        if key in data:
            return safe_float(data.get(key), default)
    return float(default)


def _copy_aliases(data: Dict[str, Any], pairs: Iterable[tuple[str, str]]) -> Dict[str, Any]:
    normalized = dict(data)
    for canonical, legacy in pairs:
        if canonical in normalized and legacy not in normalized:
            normalized[legacy] = normalized[canonical]
        if legacy in normalized and canonical not in normalized:
            normalized[canonical] = normalized[legacy]
    return normalized


LIVE_ALIASES = (
    ("Grid_Power", "Grid"),
    ("Battery_Power", "Battery"),
    ("PV_Power", "PV"),
    ("Home_Power", "Home"),
    ("Wallbox_Power", "WB"),
    ("Battery_SoC", "SOC"),
)


def _bool_field(data: Dict[str, Any], key: str, default: bool = True) -> bool:
    if key not in data:
        return bool(default)
    value = data.get(key)
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on", "ok", "valid"):
        return True
    if text in ("0", "false", "no", "off", "invalid"):
        return False
    return bool(default)


def live_number(data, keys, valid_key=None, *, soc=False):
    """Gemessener endlicher Wert oder None; keine Ersatzbilanz."""
    if valid_key and valid_key in data and not _bool_field(data, valid_key, False):
        return None
    for key in keys:
        if key not in data:
            continue
        raw = data[key]
        if isinstance(raw, bool) or raw is None:
            return None
        try:
            number = float(raw)
        except (ValueError, TypeError, OverflowError):
            return None
        if not math.isfinite(number) or (soc and not 0 <= number <= 100):
            return None
        return number
    return None


def live_power_plausibility(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Normalize e3dc-live plausibility metadata for control consumers."""
    raw = data if isinstance(data, dict) else {}
    power_meta = raw.get("Power_Plausibility") if isinstance(raw.get("Power_Plausibility"), dict) else {}
    reasons_raw = raw.get("RSCP_Glitch_Reasons", power_meta.get("reasons", []))
    if isinstance(reasons_raw, (list, tuple, set)):
        reasons = sorted({str(item) for item in reasons_raw if str(item or "").strip()})
    elif str(reasons_raw or "").strip():
        reasons = [str(reasons_raw).strip()]
    else:
        reasons = []

    home_source = str(raw.get("Home_Power_Source", power_meta.get("home_source", "")) or "").strip()
    home_valid = live_number(raw, ("Home_Power", "Home"), "Home_Power_Valid") is not None
    grid_valid = live_number(raw, ("Grid_Power", "Grid"), "Grid_Power_Valid") is not None
    sample_valid = _bool_field(raw, "RSCP_Sample_Valid", _bool_field(power_meta, "sample_valid", True))
    if home_source.startswith("invalid_"):
        home_valid = False
    if reasons:
        sample_valid = False

    return {
        "sample_valid": bool(sample_valid),
        "home_valid": bool(home_valid),
        "grid_valid": bool(grid_valid),
        "home_independent": _bool_field(
            raw,
            "Home_Power_Independent",
            _bool_field(power_meta, "home_independent", True),
        ),
        "home_source": home_source or "legacy_unmarked",
        "home_balance_w": live_number(raw, ("Home_Power_Balance",)),
        "home_delta_w": live_number(raw, ("Home_Power_Delta",)),
        "grid_pm_delta_w": live_number(raw, ("Grid_PM_Delta",)),
        "reasons": reasons,
    }


def control_home_power_w(data: Optional[Dict[str, Any]], default=None):
    """Gemessener Hauswert; der Standard bleibt nur zur Aufrufkompatibilität."""
    value = live_number(data or {}, ("Home_Power", "Home"), "Home_Power_Valid")
    return value if value is not None and value >= -100 else None


@dataclass(frozen=True)
class LiveDataSnapshot:
    raw: Dict[str, Any] = field(default_factory=dict)
    soc: Optional[float] = None
    pv_w: Optional[float] = None
    grid_w: Optional[float] = None
    home_w: Optional[float] = None
    battery_w: Optional[float] = None
    wallbox_w: Optional[float] = None
    heatpump_w: int = 0
    ts: float = 0.0
    age_s: float = float("inf")
    plausibility: Dict[str, Any] = field(default_factory=dict)
    soc_valid: bool = False
    pv_valid: bool = False
    grid_valid: bool = False
    home_valid: bool = False
    battery_valid: bool = False

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]], *, now_s: Optional[float] = None) -> "LiveDataSnapshot":
        normalized = normalize_live_data_dict(data or {})
        now = time.time() if now_s is None else float(now_s)
        ts = safe_float(normalized.get("_ts"), 0.0)
        age_s = max(0.0, now - ts) if ts > 0.0 else float("inf")
        plausibility = live_power_plausibility(normalized)
        values = {
            "soc": live_number(normalized, ("SOC", "Battery_SoC"), "SOC_Valid", soc=True),
            "pv": live_number(normalized, ("PV_Power", "PV"), "PV_Power_Valid"),
            "grid": live_number(normalized, ("Grid_Power", "Grid"), "Grid_Power_Valid"),
            "home": control_home_power_w(normalized),
            "battery": live_number(normalized, ("Battery_Power", "Battery"), "Battery_Power_Valid"),
        }
        return cls(
            **{key + "_valid": value is not None for key, value in values.items()},
            raw=normalized,
            soc=values["soc"],
            pv_w=values["pv"],
            grid_w=values["grid"],
            home_w=values["home"],
            battery_w=values["battery"],
            wallbox_w=live_number(normalized, ("Wallbox_Power", "WB"), "Wallbox_Power_Valid"),
            heatpump_w=safe_int(
                _first_number(
                    normalized,
                    ("WP_Power", "Heatpump_Power"),
                    0.0,
                )
            ),
            ts=ts,
            age_s=age_s,
            plausibility=plausibility,
        )

    def to_legacy_dict(self) -> Dict[str, Any]:
        return dict(self.raw)


@dataclass(frozen=True)
class WallboxDetailSnapshot:
    raw: Dict[str, Any] = field(default_factory=dict)
    charger_id: int = 0
    power_w: Optional[float] = None
    connected: Optional[bool] = None
    charging: Optional[bool] = None
    phases: int = 0
    measurement: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]], *, now_s=None, binding=None) -> "WallboxDetailSnapshot":
        raw = dict(data or {})
        measurement = read_wallbox_measurement(raw, time.time() if now_s is None else now_s, binding=binding)
        connected = raw.get("plug", raw.get("plug_state", raw.get("connected")))
        charging = raw.get("charging", raw.get("charge_state"))
        return cls(
            raw=raw,
            charger_id=safe_int(raw.get("id", raw.get("charger_id", 0)), 0),
            power_w=measurement["values"]["power_w"],
            connected=connected if type(connected) is bool else None,
            charging=charging if type(charging) is bool else None,
            phases=safe_int(raw.get("phases_in_use", raw.get("physical_phases", 0)), 0),
            measurement=measurement,
        )


@dataclass(frozen=True)
class WallboxStatusSnapshot:
    raw: Dict[str, Any] = field(default_factory=dict)
    details: List[WallboxDetailSnapshot] = field(default_factory=list)
    total_power_w: Optional[float] = None
    charging_active: bool = False
    connected_count: int = 0

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]], *, now_s=None) -> "WallboxStatusSnapshot":
        raw = dict(data or {})
        raw_details = raw.get("wb_details") if isinstance(raw.get("wb_details"), list) else []
        details = [
            WallboxDetailSnapshot.from_dict(item, now_s=now_s)
            for item in raw_details if isinstance(item, dict)
        ]
        identities = [item.measurement.get("identity") for item in details]
        total_power_w = (sum(item.power_w for item in details)
                         if details and len(details) == len(raw_details)
                         and len(set(identities)) == len(identities)
                         and all(item.power_w is not None for item in details) else None)
        return cls(
            raw=raw,
            details=details,
            total_power_w=total_power_w,
            charging_active=bool(raw.get("charging_active")) or any(item.charging is True for item in details),
            connected_count=sum(1 for item in details if item.connected is True),
        )

    def to_legacy_dict(self) -> Dict[str, Any]:
        return dict(self.raw)


@dataclass(frozen=True)
class StorageCurvePoint:
    ts: float
    soc: float
    pv_w: float = 0.0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StorageCurvePoint":
        return cls(
            ts=safe_float(data.get("ts"), 0.0),
            soc=safe_float(data.get("soc"), 0.0),
            pv_w=safe_float(data.get("pv_w"), 0.0),
        )


@dataclass(frozen=True)
class StoragePlanSnapshot:
    raw: Dict[str, Any] = field(default_factory=dict)
    target_timeline: List[StorageCurvePoint] = field(default_factory=list)
    storage_target_curve: List[StorageCurvePoint] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)
    curve_end_ts: float = 0.0

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "StoragePlanSnapshot":
        raw = dict(data or {})
        target_raw = raw.get("target_timeline") if isinstance(raw.get("target_timeline"), list) else []
        storage_raw = raw.get("storage_target_curve") if isinstance(raw.get("storage_target_curve"), list) else []
        meta = raw.get("target_curve_meta") if isinstance(raw.get("target_curve_meta"), dict) else {}
        curve_end_ts = safe_float(raw.get("ladeende_ts"), safe_float(meta.get("curve_end_ts"), 0.0))
        return cls(
            raw=raw,
            target_timeline=[
                StorageCurvePoint.from_dict(item)
                for item in target_raw
                if isinstance(item, dict)
            ],
            storage_target_curve=[
                StorageCurvePoint.from_dict(item)
                for item in storage_raw
                if isinstance(item, dict)
            ],
            meta=dict(meta),
            curve_end_ts=curve_end_ts,
        )

    @property
    def has_target_curve(self) -> bool:
        return bool(self.target_timeline)

    def to_legacy_dict(self) -> Dict[str, Any]:
        return dict(self.raw)


def normalize_live_data_dict(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return _copy_aliases(dict(data or {}), LIVE_ALIASES)


def normalize_storage_plan_dict(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    raw = dict(data or {})
    if not isinstance(raw.get("target_curve_meta"), dict):
        raw["target_curve_meta"] = {}
    if not isinstance(raw.get("target_timeline"), list):
        raw["target_timeline"] = []
    if not isinstance(raw.get("storage_target_curve"), list):
        raw["storage_target_curve"] = []
    return raw


# Gemeinsame reine Wallbox-Messverträge, ohne Speicher- oder Treiberabhängigkeit.
STATUS_STALE_DEFAULT_S = 45.0

E3DC_WALLBOX_TYPES = frozenset((
    "native", "e3dc", "e3dc_easy", "e3dc_easy_connect", "e3dc_legacy",
    "e3dc_efy", "e3dc_auto", "e3dc_multi", "e3dc_multi_connect",
    "e3dc_multi_connect_ii",
))


def published_measurement_valid(status, now_s, max_age_s=STATUS_STALE_DEFAULT_S):
    """Veröffentlichter Ablauf und engere Leserfrist müssen beide gültig sein."""
    observation = status.get("observation") if isinstance(status, dict) else None
    if not isinstance(observation, dict) or "valid_until_ts" not in observation:
        return None  # Bestandsformat ohne veröffentlichten Ablauf.
    deadline = observation.get("valid_until_ts")
    sample = observation.get("sample_ts")
    guard = observation.get("valid_for_s", STATUS_STALE_DEFAULT_S)
    return bool(observation.get("valid") is True
                and type(deadline) in (int, float) and math.isfinite(deadline)
                and type(sample) in (int, float) and math.isfinite(sample) and sample > 0
                and math.isfinite(now_s) and math.isfinite(max_age_s) and max_age_s > 0
                and -2 <= now_s - sample <= max_age_s
                and type(guard) in (int, float) and math.isfinite(guard) and 0 < guard <= 300
                and now_s <= deadline <= sample + guard + 1
                and deadline - now_s <= guard + 2)


def wallbox_type_is_e3dc(value):
    """Gemeinsame Messpunktzuordnung einschließlich der Konfigurationsaliase."""
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_") in E3DC_WALLBOX_TYPES



WALLBOX_MEASUREMENT_SCHEMA = "wallbox_measurement_v1"
WALLBOX_MEASUREMENT_MAX_AGE_S = LIVE_SAMPLE_MAX_AGE_S
WALLBOX_MEASUREMENT_FIELDS = ("power_w",) + tuple(
    f"phase_{kind}_l{phase}_{unit}" for kind, unit in (("power", "w"), ("current", "a"))
    for phase in (1, 2, 3)
)
WALLBOX_MEASUREMENT_DISPLAY_FIELDS = ("apparent_power_va", "power_factor")


def _measurement_finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def wallbox_measurement_values(values, *, native=False):
    """Normalisiert nur Istkanäle einer einzigen Probe, keine Ersatzwerte."""
    values = values if isinstance(values, dict) else {}
    result = {}
    for key in WALLBOX_MEASUREMENT_FIELDS:
        value = values.get(key)
        limit = 9152.0 if key.startswith("phase_power") else 35.2 if key.startswith("phase_current") else 3 * 9152.0
        result[key] = float(value) if _measurement_finite(value) and 0 <= value <= limit else None
    for key in WALLBOX_MEASUREMENT_DISPLAY_FIELDS:
        value = values.get(key)
        limit = 1.0 if key == "power_factor" else 3 * 9152.0
        result[key] = float(value) if _measurement_finite(value) and 0 <= value <= limit else None
    if native:
        phases = [result[f"phase_power_l{i}_w"] for i in (1, 2, 3)]
        result["power_w"] = sum(phases) if all(v is not None for v in phases) else None
    return result


def read_wallbox_measurement(detail, now_s, *, binding=None):
    """Liest den Einzelbeleg ohne Messhalt, Dateizeit oder Ersatzwert.

    binding ist die bekannte Ladepunktbindung (id, identity, type, role);
    nur damit lässt sich eine alte Beobachtung eindeutig übernehmen.
    """
    detail = detail if isinstance(detail, dict) else {}
    record = detail.get("measurement")
    legacy = "measurement" not in detail
    record = record if isinstance(record, dict) else {}
    identity = binding if isinstance(binding, dict) else {}
    if legacy:
        record = detail.get("observation")
        record = record if isinstance(record, dict) else {}
        old_output = detail.get("physical_output_contract")
        old_output = old_output if isinstance(old_output, dict) else {}
        old_type = detail.get("type", detail.get("wb_type", detail.get("driver_variant")))
        native = identity.get("role") == "native_separate"
        old_index = detail.get("rscp_wb_index")
        bound = bool(identity.get("identity") and detail.get("id") == identity.get("id") and (
            (native and (wallbox_type_is_e3dc(old_type) or old_type in ("e3dc_native", "e3dc_rscp")) and type(old_index) is int
             and identity["identity"] == f"e3dc:wb:{old_index}"
             and record.get("source") == "rscp_same_response")
            or (not native and old_output.get("valid") is True
                and old_output.get("identity") == identity["identity"]
                and record.get("source") == "openwb_simpleapi")
        ))
        # Die alte Statuszeit ist weder für MQTT noch für einen
        # sourcespezifischen Progress- oder Ersatzwert ein Originalbeleg.
        source_valid = bound and record.get("schema_version") == "wallbox_observation_v1"
        record = dict(record, **identity, time_basis="receive_time", freshness="held")
    else:
        source_valid = (record.get("schema_version") == WALLBOX_MEASUREMENT_SCHEMA
                        and record.get("role") in ("native_separate", "external_in_home", "measure_only")
                        and (wallbox_type_is_e3dc(record.get("type"))
                             or record.get("type") in ("e3dc_native", "openwb", "openwb_pro", "goe"))
                        and isinstance(record.get("identity"), str) and bool(record["identity"])
                        and type(record.get("id")) is int
                        and (detail.get("id") is None or detail.get("id") == record.get("id"))
                        and (not identity or all(record.get(k) == identity.get(k)
                                               for k in ("id", "identity", "type", "role"))))
    sample = record.get("sample_ts")
    sample_ok = _measurement_finite(sample) and sample > 0
    deadline = sample + WALLBOX_MEASUREMENT_MAX_AGE_S if sample_ok else None
    old_deadline = record.get("valid_until_ts")
    # Der alte Vertrag darf enger, aber nie weiter als zehn Sekunden gelten.
    if _measurement_finite(old_deadline) and sample_ok:
        deadline = min(deadline, old_deadline)
    elif not legacy:
        deadline = None
    values = wallbox_measurement_values(record.get("values"))
    if legacy:
        # Alte Beobachtungen enthalten keinen gebundenen VA-/LF-Kanal.
        for key in WALLBOX_MEASUREMENT_DISPLAY_FIELDS:
            values[key] = None
    if str(record.get("type") or "").startswith("e3dc_") or record.get("role") == "native_separate":
        phases = [values[f"phase_power_l{i}_w"] for i in (1, 2, 3)]
        # Der Leser prüft die bereits ausgewählte PM-Summe, ersetzt sie nicht.
        if any(v is None for v in phases) or values["power_w"] != sum(phases):
            values["power_w"] = None
    age_valid = bool(sample_ok and _measurement_finite(now_s)
                     and published_measurement_valid({"observation": {
        "valid": True, "sample_ts": sample, "valid_until_ts": deadline,
        "valid_for_s": WALLBOX_MEASUREMENT_MAX_AGE_S}}, now_s, WALLBOX_MEASUREMENT_MAX_AGE_S))
    source_valid = bool(source_valid and isinstance(record.get("source"), str) and record["source"] and record.get("time_basis") in (
        "receive_time", "source_progress", "mqtt_oldest_required"))
    usable = source_valid and age_valid and (record.get("valid") is True if legacy else record.get("sample_valid") is True)
    valid = (usable and record.get("valid") is True and values["power_w"] is not None
             and record.get("freshness") in ("fresh", "held"))
    if not valid:
        values["power_w"] = None
    reason = ("measurement_identity_or_source_unproven" if not source_valid and record.get("source") else
              "measurement_expired_or_invalid_time" if sample_ok and not age_valid else
              str(record.get("reason") or ("fresh" if valid else "measurement_missing")))
    if not usable:
        values = dict.fromkeys(WALLBOX_MEASUREMENT_FIELDS + WALLBOX_MEASUREMENT_DISPLAY_FIELDS)
    elif not valid and reason == "fresh":
        reason = "measurement_power_missing"
    known = {key: value is not None for key, value in values.items()}
    return {
        "schema_version": WALLBOX_MEASUREMENT_SCHEMA,
        **{key: (identity or record).get(key) for key in ("id", "identity", "type", "role")},
        "values": values, "known": known,
        "field_reasons": {key: "known" if flag else (reason if not usable else "channel_missing_or_invalid")
                          for key, flag in known.items()},
        "sample_ts": sample if sample_ok else None,
        "valid_until_ts": deadline, "valid_for_s": WALLBOX_MEASUREMENT_MAX_AGE_S,
        "source": record.get("source") if source_valid else None,
        "time_basis": record.get("time_basis") if source_valid else None,
        "sample_valid": usable, "valid": valid,
        "freshness": (record.get("freshness", "held") if valid else "unknown"),
        "reason": reason,
    }


def wallbox_slot_measurement(detail, now_s, *, slot=None, kind=None, cfg=None):
    """Bindet die publizierte Identität an den konfigurierten Ladepunkt.

    Die Statusflags sind keine Messquelle. Die Manager-seitige feste
    Ausgangsbindung bleibt bei automatisch erkannten Indizes maßgeblich.
    """
    import hashlib

    detail = detail if isinstance(detail, dict) else {}
    cfg = cfg or {}
    slot = detail.get("id") if slot is None else slot
    record = detail.get("measurement")
    record = record if isinstance(record, dict) else {}
    actual_type = record.get("type")
    if kind is None and slot in (1, 2):
        kind = cfg.get("wb_native_type" if slot == 1 else "wb_native_type2")
    kind = str(kind or detail.get("type") or actual_type or "").strip().lower().replace("-", "_")
    if kind in ("go_e", "go_e_charger"):
        kind = "goe"
    if kind in ("openwbpro", "openwb_pro"):
        kind = "openwb_pro"
    native = wallbox_type_is_e3dc(kind) or kind == "e3dc_native"
    role = "native_separate" if native else "external_in_home"
    identity = record.get("identity")
    expected_type = actual_type or kind
    if native:
        # Der native Konfigurationstyp bezeichnet den Transport. Die
        # tatsächlich gebundene Gerätefamilie kann davon abweichen.
        # Ist eine Familie ausdrücklich vorgegeben, bindet auch sie.
        family = str(cfg.get(f"wb{slot}_e3dc_device_family") or "").strip().lower()
        if family in ("efy", "easy_connect", "multi_connect", "multi_connect_ii"):
            expected_type = "e3dc_" + family
        elif not (wallbox_type_is_e3dc(actual_type) or actual_type == "e3dc_native"):
            expected_type = kind
        index = detail.get("rscp_wb_index")
        for key in (f"wb{slot}_rscp_index", f"wb{slot}_multi_index",
                    "wb_native_rscp_index" if slot == 1 else "wb_native_rscp_index2"):
            if cfg.get(key) not in (None, ""):
                try:
                    index = max(0, min(15, int(cfg[key])))
                    break
                except (ValueError, TypeError):
                    pass
        if type(index) is int and index >= 0:
            identity = f"e3dc:wb:{index}"
        elif identity is None and type(slot) is int and slot > 0:
            identity = f"e3dc:wb:{slot-1}"
    elif kind in ("openwb_pro", "goe"):
        expected_type = kind
        address = str(cfg.get("wb_native_ip" if slot == 1 else "wb_native_ip2") or "").strip().lower()
        if address:
            identity = "sha256:" + hashlib.sha256(f"{kind}|{address}".encode()).hexdigest()
    elif kind == "openwb":
        expected_type = kind
        output = detail.get("physical_output_contract")
        if not isinstance(output, dict):
            output = detail.get("physical_output_identity")
        if isinstance(output, dict) and output.get("valid") is True:
            identity = output.get("identity")
            address = str(cfg.get("wb_native_ip" if slot == 1 else "wb_native_ip2") or "").strip().lower()
            controller = output.get("controller_identity")
            if address and controller and controller != "sha256:" + hashlib.sha256(
                    f"openwb-controller|{address}".encode()).hexdigest():
                identity = None
            configured_cp = cfg.get(f"wb{slot}_openwb_cp_id")
            if configured_cp not in (None, "", "auto", 0, "0"):
                try:
                    if int(configured_cp) != int(output.get("cp_id", 0)):
                        identity = None
                except (ValueError, TypeError):
                    identity = None
    else:
        role = "unknown"
        identity = None
    return read_wallbox_measurement(detail, now_s, binding={
        "id": slot, "identity": identity, "type": expected_type, "role": role,
    })
