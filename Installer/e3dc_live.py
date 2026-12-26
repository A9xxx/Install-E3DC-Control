#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
e3dc_live.py  --  Nativer Python-RSCP-Live-Dienst für E3DC-Stromspeicher

Liest Live- und Tageswerte direkt via RSCP (TCP 5033) vom E3DC-System.
Im Daemon-Modus (--write --loops 0) schreibt er live_data_py.json atomar
in die RAM-Disk. get_live_json.php liest diese Datei.

Verzeichnisstruktur:
  <Release-Root>/Installer/  <- dieses Skript + rscp_client.py

Betrieb:
  Test (Einzel):    python3 e3dc_live.py
  Daemon (nonstop): python3 e3dc_live.py --write --loops 0 --interval 2
  N-mal wiederholen: python3 e3dc_live.py --loops 5 --interval 2
"""

import os
import sys
import json
import time
import argparse
import contextlib
import io
import logging
import tempfile
import math
import gzip
import hashlib
import signal
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


try:
    from .house_fuse import read_house_fuse, store_house_fuse
except ImportError:
    from house_fuse import read_house_fuse, store_house_fuse


LIVE_DATA_PATH = "/var/www/html/ramdisk/live_data_py.json"
LIVE_LAST_VALID_PATH = "/var/www/html/ramdisk/live_data_last_valid.json"
LIVE_DECISION_STABILITY_PATH = "/var/www/html/ramdisk/live_decision_stability.json"
LIVE_GRID_PM_DELTA_STATE_PATH = "/var/www/html/ramdisk/live_grid_pm_delta_state.json"
LIVE_GRID_POWER_FILTER_STATE_PATH = "/var/www/html/ramdisk/live_grid_power_filter_state.json"
LIVE_PLAUSIBILITY_LOG_DIR = "/var/www/html/logs"
LIVE_PLAUSIBILITY_LOG_PREFIX = "live_plausibility_glitches"
LIVE_PLAUSIBILITY_LOG_MAX_RECORDS = 480
LIVE_PLAUSIBILITY_LOG_MAX_BYTES = 1024 * 1024
LIVE_PLAUSIBILITY_LOG_TARGET_BYTES = 512 * 1024
LIVE_PLAUSIBILITY_LOG_HEARTBEAT_S = 15 * 60.0
LIVE_PLAUSIBILITY_LOG_MAINTENANCE_RETRY_S = 5 * 60.0
# Das Install Center benötigt höchstens 48 Stunden. 30 volle Tage bewahren
# zusätzlich ausreichend Feldhistorie, ohne die Zahl täglich gescannter
# Diagnosedateien unbegrenzt wachsen zu lassen.
LIVE_PLAUSIBILITY_LOG_RETENTION_DAYS = 30
# Zusatzdiagnose zum Glitch-Log. Sie ist reine Protokollierung: kein Live-Wert,
# kein Gültigkeitsflag und keine Detektorschwelle hängt davon ab. Sie steht in
# einer eigenen Tagesdatei mit eigenem Größenbudget; das Glitch-Log selbst bleibt
# in Inhalt und Größe unverändert. Rotation, Kompression und Aufbewahrung sind
# dieselben wie beim Glitch-Log.
LIVE_PLAUSIBILITY_DIAG_LOG_PREFIX = "live_plausibility_diag"
LIVE_PLAUSIBILITY_DIAG_LOG_MAX_RECORDS = 3000
LIVE_PLAUSIBILITY_DIAG_LOG_MAX_BYTES = 2 * 1024 * 1024
LIVE_PLAUSIBILITY_DIAG_LOG_TARGET_BYTES = 1024 * 1024
# Die Zusatzdiagnose läuft synchron und best-effort im Live-Zyklus. Sie startet
# nur, wenn unmittelbar nach dem Glitch-I/O bis zur nächsten Akquise noch
# mindestens 1 s bleibt. Braucht sie länger als 0,25 s (ein Achtel
# des 2-s-Takts, ein Vielfaches des üblichen Aufwands), pausiert sie 5 Minuten.
# Ein blockierender Dateizugriff kann den Takt wie beim bestehenden Glitch-Log
# verzögern; die Pause greift erst nach Rückkehr. Keine harte Laufzeitgarantie.
# Ausgelassene Diagnosen werden gezählt.
LIVE_PLAUSIBILITY_DIAG_MIN_SLACK_S = 1.0
LIVE_PLAUSIBILITY_DIAG_BUDGET_S = 0.25
LIVE_PLAUSIBILITY_DIAG_SUSPEND_S = 300.0
# Je Episode höchstens 30 Frames (60 s im 2-s-Takt) mit Diagnose, einschließlich
# des Erholungsframes. Das deckt das Persistfenster der Netz/PM-Abweichung (20 s)
# und die gemeinsame Datenfrist der Wallbox (60 s) ab. Weitere Frames werden
# nur gezählt und nicht mehr ausgewertet, damit ein Dauerfehler weder Laufzeit
# noch Logdatei belastet.
LIVE_PLAUSIBILITY_EPISODE_FRAME_LIMIT = 30
# Gültige Einzelframe-Spitze: Netzleistung (EMS) weicht um mehr als 500 W vom
# Mittel aus Vor- und Nachframe ab; alle drei Frames sind gültig und ohne
# Diagnosegrund, der Detektor sieht sie also nicht.
LIVE_PLAUSIBILITY_SPIKE_MIN_HEIGHT_W = 500.0
# Vor- und Nachframe gelten als gleich, wenn sie weniger als 300 W auseinander
# liegen. Zusammen mit der Mindesthöhe schließt die Toleranz Stufen und lineare
# Rampen aus: Eine Stufe s erreicht 500 W Abweichung vom Mittel erst ab
# s = 1000 W, ihr Nachbarabstand wäre dann 1000 W; eine lineare Rampe weicht gar
# nicht vom Mittel ab. Übliches Rauschen der Netzleistung zwischen zwei Frames
# bleibt darunter.
LIVE_PLAUSIBILITY_SPIKE_NEIGHBOR_TOLERANCE_W = 300.0
# Die drei Frames müssen zeitlich anschließen; die absolute 10-s-Grenze
# toleriert beim 2-s-Takt auch verzögerte Akquisen.
LIVE_PLAUSIBILITY_SPIKE_MAX_FRAME_GAP_S = 10.0
# Höchstens 4 Detailsätze je Stunde (höchstens 96 am Tag, etwa 0,2 MB). So bleibt
# das Größenbudget der Diagnosedatei für Episodenframes verfügbar. Gezählt wird
# jede Spitze; die Stundensumme steht in einem eigenen Satz.
LIVE_PLAUSIBILITY_SPIKE_DETAIL_LIMIT_PER_HOUR = 4
LIVE_PLAUSIBILITY_WALLBOX_STATUS_PATH = "/var/www/html/ramdisk/wallbox_native.json"
# Derselbe Frischehorizont, den der Wallbox-Manager für diese Datei selbst nutzt.
LIVE_PLAUSIBILITY_WALLBOX_STATUS_MAX_AGE_S = 20.0
LIVE_PLAUSIBILITY_WALLBOX_STATUS_MAX_BYTES = 4 * 1024 * 1024
LIVE_PLAUSIBILITY_WALLBOX_POINT_LIMIT = 4
LIVE_PLAUSIBILITY_FRAME_DIAG_SCHEMA = "live_plausibility_frame_diag_v1"
LIVE_PLAUSIBILITY_DIAG_RECORD_SCHEMA = "live_plausibility_diag_v1"
# Zulässiger Vorlauf einer Samplezeit gegenüber der eigenen Uhr (wie beim gebundenen Dateileser).
LIVE_PLAUSIBILITY_CLOCK_TOLERANCE_S = 5.0
# Interner Schlüssel der Akquisezeiten; der Unterstrich hält ihn aus live_data_py.json.
POWER_SNAPSHOT_TIMING_KEY = "_power_snapshot_timing"
LIVE_LAST_VALID_HEARTBEAT_S = 30.0
LIVE_GRID_POWER_FILTER_ALPHA = 0.03
POWER_DECISION_SIGNALS = (
    "PV_Power",
    "Grid_Power",
    "Battery_Power",
    "Home_Power",
    "Wallbox_Power",
)
_LIVE_LAST_VALID_MEMORY = {}
_LIVE_LAST_VALID_WRITE_TS = {}
_LIVE_PLAUSIBILITY_EVENT_MEMORY = {}
_LIVE_PLAUSIBILITY_MAINTENANCE_DAY_BY_DIR = {}
# Je Zielpfad: letzte Vergleichswerte, offener Spitzenkandidat und Stundenzähler.
_LIVE_PLAUSIBILITY_SPIKE_MEMORY = {}
# Je Zielpfad: offene Episode der Zusatzdiagnose (Detailbudget, Zähler).
_LIVE_PLAUSIBILITY_DIAG_EPISODES = {}
_LIVE_PLAUSIBILITY_DIAG_STATS = {
    "errors": 0,
    "last_error_type": None,
    "last_error_stage": None,
    "skipped_late": 0,
    "skipped_suspended": 0,
    "overruns": 0,
    "suspended_until": 0.0,
}

# rscp_client.py liegt im selben Verzeichnis
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from rscp_client import (
    RscpConnection, RscpType,
    RscpTag, decode_wb_extern_data_alg,
    find_tag, find_tag_value, find_all_values,
)
from reserve import normalise_live_ep_reserve
try:
    from runtime_logging import EventLogLimiter, configure_service_logger
except ImportError:  # pragma: no cover - Paketimport
    from Installer.runtime_logging import EventLogLimiter, configure_service_logger
try:
    from rscp_acquisition import RscpAcquisitionSession
except ImportError:  # pragma: no cover - Paketimport
    from Installer.rscp_acquisition import RscpAcquisitionSession
try:
    from external_pv_topology import ExternalPvTopologyEvidenceTracker, read_external_pv_topology
except ImportError:  # pragma: no cover - Paketimport
    from Installer.external_pv_topology import ExternalPvTopologyEvidenceTracker, read_external_pv_topology
# Zusatzwechselrichter (Sungrow Modbus TCP, nur lesend) – reiner Treiber, eigener Thread.
try:
    from ext_inverter_modbus import ExtInverterPoller, ext_inverter_settings, live_fields as ext_inverter_live_fields
except ImportError:  # pragma: no cover - Paketimport
    from Installer.ext_inverter_modbus import ExtInverterPoller, ext_inverter_settings, live_fields as ext_inverter_live_fields
# Weitere E3DC einer Farm (nur Anzeige): eigener Datenblock, je Gerät ein eigener Thread.
try:
    from farm_devices import FarmDevices
except ImportError:  # pragma: no cover - Paketimport
    from Installer.farm_devices import FarmDevices
# OVUM-Wärmepumpe mit MIRA-Regler (nur Anzeige): eigener Datenblock, eigener Thread, nur Modbus-Lesen.
try:
    from ovum_live import OvumLive
except ImportError:  # pragma: no cover - Paketimport
    from Installer.ovum_live import OvumLive
# Eigener Außentemperaturfühler (Shelly oder MQTT): eigener Thread, der Messtakt bleibt unberührt.
try:
    from outdoor_sensor import OutdoorSensor
except ImportError:  # pragma: no cover - Paketimport
    from Installer.outdoor_sensor import OutdoorSensor
# Nur lesend und nur für die Glitch-Diagnose: Statusdatei des Wallbox-Managers.
# Fehlt der Leser, bleiben die Wallboxfelder im Log leer; der Live-Dienst läuft weiter.
try:
    from live_snapshot import read_bound_json_value as _read_bound_json_value
except ImportError:  # pragma: no cover - Paketimport
    try:
        from Installer.live_snapshot import read_bound_json_value as _read_bound_json_value
    except ImportError:  # pragma: no cover - Diagnose ohne Wallbox-Manager-Daten
        _read_bound_json_value = None

logger = configure_service_logger(
    "E3DCLive",
    log_path=os.path.join(LIVE_PLAUSIBILITY_LOG_DIR, "e3dc_live.log"),
    max_bytes=2 * 1024 * 1024,
    backup_count=3,
    quiet_interval_s=900.0,
)
_live_log_limiter = EventLogLimiter(min_interval_s=30.0, max_interval_s=3600.0)


def _safe_float_config_value(value, default):
    try:
        return float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        return float(default)


def _safe_int_config_value(value, default):
    try:
        return int(float(str(value).strip().replace(",", ".")))
    except (TypeError, ValueError):
        return int(default)


def persistent_acquisition_sections(cfg, fuse_reader=None, roles_reader=None, voltage_reader=None):
    """Definiert Poll-Gruppen und den gelegentlich gelesenen Systemeintrag."""
    fuse_reader = fuse_reader if fuse_reader is not None else HouseFuseReader(cfg)

    roles_reader = roles_reader if roles_reader is not None else PmRolesReader(cfg)
    voltage_reader = voltage_reader if voltage_reader is not None else GridVoltageReader(cfg, roles_reader)
    history_poll_s = max(30.0, _safe_float_config_value(cfg.get("e3dc_live_history_poll_s", 60), 60))
    system_poll_s = max(
        300.0,
        _safe_float_config_value(
            cfg.get("e3dc_live_system_poll_s", cfg.get("e3dc_live_static_poll_s", 900)),
            900,
        ),
    )
    return [
        ("Power Snapshot", lambda conn: get_power_snapshot(conn, cfg, roles_reader), 0.0, True),
        ("PVI DC/AC", lambda conn: get_pvi(conn), 0.0, False),
        ("Batterie", lambda conn: get_bat(conn, cfg), 0.0, False),
        ("Wallbox", lambda conn: get_wb(conn, cfg), 0.0, False),
        ("Wärmepumpe (E3DC PM)", lambda conn: get_wp_pm(conn, cfg), 0.0, False),
        # Dieser Block enthält neben Stammdaten auch aktive EMS-Leistungsgrenzen.
        # Er darf deshalb nicht als statischer Bereich gecacht werden.
        ("EMS Anlagendata", lambda conn: get_ems_config(conn, include_house_fuse=False), 0.0, False),
        ("Hausabsicherung", fuse_reader.read_persistent, fuse_reader.poll_s, False),
        ("DB-History (kWh)", lambda conn: get_db_history(conn), history_poll_s, False),
        ("System-Info", lambda conn: get_system_info(conn), system_poll_s, False),
        ("PM-Rollen", roles_reader.read, 0.0, False),
        # Reine Anzeige, bewusst zuletzt: Die Phasenleistungen liegen dann schon vor.
        ("Netzspannung", voltage_reader.read, 0.0, False),
    ]

# ---------------------------------------------------------------------------
# Konfiguration lesen
# ---------------------------------------------------------------------------

def _find_config():
    """
    Liest Konfiguration aus e3dc_v4.json (Single Source of Truth).
    """
    cfg = {}

    v4_path = "/var/www/html/data/e3dc_v4.json"
    if os.path.exists(v4_path):
        try:
            with open(v4_path, "r", encoding="utf-8") as f:
                v4_data = json.load(f)
                for k, v in v4_data.items():
                    if isinstance(v, dict):
                        for sub_k, sub_v in v.items():
                            cfg[sub_k.lower()] = str(sub_v)
                    else:
                        cfg[k.lower()] = str(v)
            print("  [Config] e3dc_v4.json geladen")
        except Exception as e:
            print(f"  [!] e3dc_v4.json Fehler: {e}")
    else:
        print("  [!] e3dc_v4.json nicht gefunden!")
    return cfg


def sanitize_for_json(value):
    """Liefert eine JSON-strikte Kopie, in der NaN/Infinity durch null ersetzt ist."""
    if isinstance(value, dict):
        return {k: sanitize_for_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_for_json(v) for v in value]
    if isinstance(value, tuple):
        return [sanitize_for_json(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


_ENERGY_BALANCE_COMPONENTS = (
    ("PV_Energy_kWh", "PV_Energy_Valid", "PV_Energy_Source", "supply", True),
    ("Grid_In_Energy_kWh", "Grid_In_Energy_Valid", "Grid_In_Energy_Source", "supply", True),
    ("Bat_Out_Energy_kWh", "Bat_Out_Energy_Valid", "Bat_Out_Energy_Source", "supply", True),
    ("Home_Energy_kWh", "Home_Energy_Valid", "Home_Energy_Source", "demand", True),
    ("Wallbox_Energy_kWh", "Wallbox_Energy_Valid", "Wallbox_Energy_Source", "demand", False),
    ("Grid_Out_Energy_kWh", "Grid_Out_Energy_Valid", "Grid_Out_Energy_Source", "demand", True),
    ("Bat_In_Energy_kWh", "Bat_In_Energy_Valid", "Bat_In_Energy_Source", "demand", True),
)


def calculate_energy_balance_metrics(data):
    """Berechnet reine Tagesenergiediagnose ohne fehlende Werte als Messnull zu erfinden."""

    components = {}
    invalid_required = []
    unavailable_optional = []
    for key, valid_key, source_key, side, required in _ENERGY_BALANCE_COMPONENTS:
        raw = data.get(key)
        valid_flag_present = valid_key in data
        reported_valid = bool(data.get(valid_key)) if valid_flag_present else True
        reason = ""
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            value = None
            reason = "missing" if raw is None else "invalid_type"
        else:
            value = float(raw)
            if not math.isfinite(value):
                value = None
                reason = "non_finite"
            elif value < 0.0:
                value = None
                reason = "negative_counter"
        valid = value is not None and reported_valid
        if value is not None and not reported_valid:
            reason = "reported_invalid"
        source = str(data.get(source_key) or ("numeric_legacy" if valid else reason or "invalid"))
        components[key] = {
            "value": value if valid else None,
            "valid": valid,
            "source": source,
            "reason": "valid" if valid else reason or "reported_invalid",
            "required": required,
            "side": side,
        }
        if not valid:
            if required:
                invalid_required.append(key)
            else:
                unavailable_optional.append(key)

    required_valid = not invalid_required
    optional_complete = not unavailable_optional
    partial_supply = None
    partial_demand = None
    partial_valid = False
    if required_valid:
        calculated_supply = sum(
            item["value"] for item in components.values()
            if item["side"] == "supply" and item["valid"]
        )
        calculated_demand = sum(
            item["value"] for item in components.values()
            if item["side"] == "demand" and item["valid"]
        )
        if optional_complete:
            supply = calculated_supply
            demand = calculated_demand
            loss_kwh = round(supply - demand, 3)
            loss_pct = round(loss_kwh / supply * 100, 1) if supply > 0 else 0.0
            completeness = "complete"
            source = "db_history_complete"
        else:
            # Die Teilsummen bleiben rein diagnostisch. Insbesondere darf eine
            # fehlende WB-Tagesenergie nicht als vermeintlicher Systemverlust
            # in die kanonische Bilanz gelangen.
            supply = None
            demand = None
            loss_kwh = None
            loss_pct = None
            partial_supply = calculated_supply
            partial_demand = calculated_demand
            partial_valid = True
            completeness = "partial_optional"
            source = "db_history_partial_without_optional_wallbox"
    else:
        supply = None
        demand = None
        loss_kwh = None
        loss_pct = None
        completeness = "degraded_required"
        source = "degraded_required_input"

    bat_in = components["Bat_In_Energy_kWh"]
    bat_out = components["Bat_Out_Energy_kWh"]
    bat_valid = bool(bat_in["valid"] and bat_out["valid"])
    bat_net_kwh = None
    bat_rte_pct = None
    if bat_valid:
        bi_e = bat_in["value"]
        bo_e = bat_out["value"]
        bat_net_kwh = round(bo_e - bi_e, 3)
        if bi_e > 0.5 and bo_e > 0.1 and bo_e <= bi_e * 1.05:
            bat_rte_pct = round(bo_e / bi_e * 100, 1)

    return {
        "sys_energy_supply_kwh": supply,
        "sys_energy_demand_kwh": demand,
        "sys_loss_kwh": loss_kwh,
        "sys_loss_pct": loss_pct,
        "sys_energy_balance_valid": bool(required_valid and optional_complete),
        "sys_energy_balance_completeness": completeness,
        "sys_energy_balance_source": source,
        "sys_energy_partial_supply_kwh": partial_supply,
        "sys_energy_partial_demand_kwh": partial_demand,
        "sys_energy_partial_valid": partial_valid,
        "sys_energy_balance_invalid_fields": invalid_required,
        "sys_energy_balance_optional_unavailable_fields": unavailable_optional,
        "sys_energy_balance_components": components,
        "bat_net_discharge_kwh": bat_net_kwh,
        "bat_rte_pct": bat_rte_pct,
        "bat_energy_metrics_valid": bat_valid,
        "bat_energy_metrics_source": "db_history_energy_components" if bat_valid else "degraded_required_input",
    }



# ---------------------------------------------------------------------------
# RSCP Tag-Konstanten (aus _rscpTags.py - korrekte Werte!)
# ---------------------------------------------------------------------------



# ---------------------------------------------------------------------------
# TLV-Hilfsfunktionen
# ---------------------------------------------------------------------------

def _nil(tag):
    return {'tag': tag, 'type': RscpType.Nil, 'value': None}

def _uint16(tag, val):
    return {'tag': tag, 'type': RscpType.Uint16, 'value': int(val)}

def _uint64(tag, val):
    return {'tag': tag, 'type': RscpType.Uint64, 'value': int(val)}

def _container(tag, children):
    return {'tag': tag, 'type': RscpType.Container, 'value': children}

def _fv(resp, tag, default=0.0):
    """Diagnosewert mit explizitem Standard, niemals einen Fehlercode lesen."""
    value, source = _optional_float(resp, tag)
    return value if source == "rscp" else default

def _optional_float(resp, tag):
    """Liest ausschließlich endliche RSCP-Zahlwerte; Fehler bleiben Quellen."""
    return _optional_rscp_value(find_tag(resp, tag))


def _optional_rscp_value(item, *, value_type=None):
    if item is None:
        return None, "rscp_missing"
    if item.get("type") == RscpType.Error:
        # Die lokale RSCP-Liste enthält keine Fehlernamen; Code als Quelle.
        return None, "rscp_error_%s" % item.get("value")
    value = item.get("value")
    if value_type is bool:
        if item.get("type") == RscpType.Bool and type(value) is bool:
            return value, "rscp"
        return None, "rscp_invalid"
    numeric_types = (RscpType.Char8, RscpType.UChar8, RscpType.Int16,
        RscpType.Uint16, RscpType.Int32, RscpType.Uint32, RscpType.Int64,
        RscpType.Uint64, RscpType.Float32, RscpType.Double64)
    if item.get("type") not in numeric_types or type(value) not in (int, float):
        return None, "rscp_invalid"
    if value_type is int:
        return (value, "rscp") if type(value) is int else (None, "rscp_invalid")
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None, "rscp_invalid"
    return (value, "rscp") if math.isfinite(value) else (None, "rscp_invalid")

def _iv(resp, tag, default=0):
    """Ganzzahliger Diagnosewert mit explizitem Standard."""
    value, source = _optional_float(resp, tag)
    return int(value) if source == "rscp" else default


def _live_field(key, value, source):
    return {key: value, key + "_valid": value is not None, key + "_source": source}


def _typed_int_tag(resp, tag, expected_type=None):
    """Liefert RSCP-Integer mit expliziter Missing-/0-Unterscheidung."""

    item = find_tag(resp, tag)
    value = item.get("value") if isinstance(item, dict) else None
    valid = bool(
        isinstance(item, dict)
        and item.get("type") not in {RscpType.Nil, RscpType.Container, RscpType.Error}
        and (expected_type is None or item.get("type") == expected_type)
        and isinstance(value, int)
        and not isinstance(value, bool)
    )
    return (int(value) if valid else None, valid)

def _float_in_container(item):
    """Fehlende oder ungültige Containerwerte bleiben unbekannt."""
    return _optional_float_in_container(item)


def _optional_float_in_container(item):
    """Extrahiere einen Float, ohne Missingness in einen 0-Wert umzudeuten."""

    candidates = item.get("value") if isinstance(item, dict) else None
    if not isinstance(candidates, list):
        candidates = [item] if isinstance(item, dict) else []
    for sub in candidates:
        if not isinstance(sub, dict):
            continue
        if sub.get("type") not in (RscpType.Float32, RscpType.Double64):
            continue
        if type(sub.get("value")) not in (int, float):
            return None
        try:
            value = float(sub.get("value"))
        except (TypeError, ValueError, OverflowError):
            return None
        return value if math.isfinite(value) else None
    return None


def _today_midnight_ts():
    now = datetime.now(ZoneInfo("Europe/Berlin"))
    return int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())


# ---------------------------------------------------------------------------
# Datenabruf-Abschnitte
# ---------------------------------------------------------------------------

def _ems_live_request_items():
    return [
        _nil(RscpTag.EMS_REQ_POWER_PV),
        _nil(RscpTag.EMS_REQ_POWER_BAT),
        _nil(RscpTag.EMS_REQ_POWER_HOME),
        _nil(RscpTag.EMS_REQ_POWER_GRID),
        _nil(RscpTag.EMS_REQ_POWER_ADD),
        _nil(RscpTag.EMS_REQ_AUTARKY),
        _nil(RscpTag.EMS_REQ_SELF_CONSUMPTION),
        _nil(RscpTag.EMS_REQ_BAT_SOC),
        _nil(RscpTag.EMS_REQ_POWER_WB_ALL),
        _nil(RscpTag.EMS_REQ_STATUS),
        _nil(RscpTag.EMS_REQ_IS_PV_DERATING),
        _nil(RscpTag.EMS_REQ_REMAINING_BAT_CHARGE_POWER),
        _nil(RscpTag.EMS_REQ_REMAINING_BAT_DISCHARGE_POWER),
        _nil(RscpTag.EMS_REQ_EMERGENCY_POWER_STATUS),  # 0=NOT_POSSIBLE, 1=ACTIVE, 2=NOT_ACTIVE, 3=NOT_AVAILABLE
    ]


_EMS_LIVE_POWER_FIELDS = (
    ("PV_Power", RscpTag.EMS_POWER_PV),
    ("Battery_Power", RscpTag.EMS_POWER_BAT),
    ("Home_Power", RscpTag.EMS_POWER_HOME),
    ("Grid_Power", RscpTag.EMS_POWER_GRID),
    ("Wallbox_Power", RscpTag.EMS_POWER_WB_ALL),
    ("Ext_PV_Power", RscpTag.EMS_POWER_ADD),
)


def _decode_ems_live_response(resp, observed_at_s=None):
    derating_item = find_tag(resp, RscpTag.EMS_IS_PV_DERATING)
    derating_valid = (isinstance(derating_item, dict)
                      and derating_item.get("type") == RscpType.Bool
                      and type(derating_item.get("value")) is bool)
    derating = derating_item["value"] if derating_valid else None
    fields = {}
    for field, tag in (
        *_EMS_LIVE_POWER_FIELDS,
        ("SOC", RscpTag.EMS_BAT_SOC),
        ("ems_emergency_power_status", RscpTag.EMS_EMERGENCY_POWER_STATUS),
    ):
        value, source = _optional_float(resp, tag)
        if field == "SOC" and value is not None and not 0 <= value <= 100:
            value, source = None, "rscp_out_of_range"
        if field == "ems_emergency_power_status" and value is not None:
            if value not in (0, 1, 2, 3, 4):
                value, source = None, "rscp_out_of_range"
            else:
                value = int(value)
        valid_suffix = "_valid" if field == "ems_emergency_power_status" else "_Valid"
        source_suffix = "_source" if field == "ems_emergency_power_status" else "_Source"
        fields.update({field: value, field + valid_suffix: value is not None,
            field + source_suffix: source})
    pv, bat, home, grid = (fields[key] for key in
        ("PV_Power", "Battery_Power", "Home_Power", "Grid_Power"))
    own_pv, own_source = pv, fields["PV_Power_Source"]
    stamp = _finite_optional_float(observed_at_s)
    if own_pv is not None and own_pv < 0.0:
        own_pv, own_source = None, "rscp_out_of_range"
    if stamp is None or isinstance(observed_at_s, bool) or stamp <= 0.0:
        stamp = None
        if own_pv is not None:
            own_pv, own_source = None, "rscp_measurement_time_unavailable"
    add_raw = fields["Ext_PV_Power"]
    add_valid = fields["Ext_PV_Power_Valid"]
    add_source = fields["Ext_PV_Power_Source"]
    wb, soc = fields["Wallbox_Power"], fields["SOC"]
    remaining_charge_w, remaining_charge_valid = _typed_int_tag(
        resp,
        RscpTag.EMS_REMAINING_BAT_CHARGE_POWER,
    )
    remaining_discharge_w, remaining_discharge_valid = _typed_int_tag(
        resp,
        RscpTag.EMS_REMAINING_BAT_DISCHARGE_POWER,
    )

    # ADD_POWER: negativ = ext. PV-Erzeuger, positiv = Zusatzlast (Heizstab)
    ext_pv = 0 if add_valid else None
    heizstab = 0 if add_valid else None
    if add_valid and add_raw < 0:
        ext_pv = abs(add_raw)
        if pv is not None:
            pv += ext_pv   # Gesamte PV-Leistung analog zu E3DC-Control "PV + Ext = Total"
    elif add_valid and add_raw > 0:
        heizstab = add_raw

    print(f"     PV={pv}W (davon Ext={ext_pv}W)  Bat={bat}W  Home={home}W  Grid={grid}W  WB={wb}W  Heizstab={heizstab}W  SOC={soc}%")
    print(f"     Autarkie={_fv(resp,RscpTag.EMS_AUTARKY):.1f}%  Eigenverbrauch={_fv(resp,RscpTag.EMS_SELF_CONSUMPTION):.1f}%  "
          f"PV-Drosselung={derating if derating_valid else 'nicht belegt'}")
    remaining_charge_text = f"{remaining_charge_w}W" if remaining_charge_valid else "nicht verfügbar"
    remaining_discharge_text = f"{remaining_discharge_w}W" if remaining_discharge_valid else "nicht verfügbar"
    print(f"     Verbl.Lade={remaining_charge_text}  Verbl.Entlade={remaining_discharge_text}")
    # EMS_STATUS Bitfeld-Dekodierung (aus E3DC RSCP-Doku)
    status_val, status_valid = _typed_int_tag(resp, RscpTag.EMS_STATUS)
    status_bits = {}
    if isinstance(status_val, int):
        sv = status_val
        status_bits = {
            "charge_locked":    bool(sv & (1 << 0)),  # Bit 0: Laden gesperrt
            "discharge_locked": bool(sv & (1 << 1)),  # Bit 1: Entladen gesperrt
            "emergency_ready":  bool(sv & (1 << 2)),  # Bit 2: Notstrom MÖGLICH (nicht aktiv!)
            "weather_charging": bool(sv & (1 << 3)),  # Bit 3: Wetterbas. Laden aktiv
            "derating_active":  bool(sv & (1 << 4)),  # Bit 4: Abregelung aktiv
            "charge_lock_time": bool(sv & (1 << 5)),  # Bit 5: Ladesperrzeit aktiv
            "discharge_lock_time": bool(sv & (1 << 6)), # Bit 6: Entladesperrzeit aktiv
        }
        active = [k for k, v in status_bits.items() if v]
        print(f"     EMS-Status={sv} ({', '.join(active) if active else 'Normalbetrieb'})")
    ep_status = fields["ems_emergency_power_status"]
    ep_names = {0: 'NOT_POSSIBLE', 1: 'ACTIVE', 2: 'NOT_ACTIVE', 3: 'NOT_AVAILABLE'}
    if ep_status is not None:
        print(f"     Notstrom-Status={ep_status} ({ep_names.get(ep_status, '?')})")
    return {
        **fields,
        "PV_Power": pv, "Ext_PV_Power": ext_pv,
        "E3DC_PV_Power": own_pv,
        "E3DC_PV_Power_Valid": own_pv is not None,
        "E3DC_PV_Power_Source": "rscp_ems_power_pv" if own_pv is not None else own_source,
        "E3DC_PV_Power_Observed_At_S": stamp if own_pv is not None else None,
        "Ext_PV_Power_Observed_At_S": stamp if add_valid else None,
        "Ext_PV_Power_Valid": add_valid,
        "Ext_PV_Power_Source": "e3dc_add_power" if add_valid else add_source,
        "Ext_PV_Power_Age_S": 0.0 if add_valid else None,
        "Battery_Power": bat, "Home_Power": home,
        "Grid_Power": grid, "Wallbox_Power": wb,
        **_live_field("heizstab_power", heizstab, add_source),
        "SOC": soc,
        "autarky_pct": round(_fv(resp, RscpTag.EMS_AUTARKY), 1),
        "self_consumption_pct": round(_fv(resp, RscpTag.EMS_SELF_CONSUMPTION), 1),
        "pv_observation_derating_active": derating,
        "pv_observation_derating_active_valid": derating_valid,
        "pv_observation_derating_active_source": "rscp_ems_is_pv_derating" if derating_valid else "rscp_missing_or_invalid",
        # Vorhandene Reglerverbraucher haben einen anderen Freigabevertrag.
        "pv_derating_active": None,
        "pv_derating_active_valid": False,
        "pv_derating_active_source": "unsupported_unverified",
        "ac_power_limit_w": None,
        "ac_power_limit_w_valid": False,
        "ac_power_limit_w_source": "unsupported_unverified",
        "remaining_charge_w": remaining_charge_w,
        "remaining_charge_w_valid": remaining_charge_valid,
        "remaining_charge_w_source": "rscp_ems_remaining_bat_charge_power" if remaining_charge_valid else "rscp_missing_or_invalid",
        "remaining_charge_w_age_s": 0.0 if remaining_charge_valid else None,
        "remaining_discharge_w": remaining_discharge_w,
        "remaining_discharge_w_valid": remaining_discharge_valid,
        "remaining_discharge_w_source": "rscp_ems_remaining_bat_discharge_power" if remaining_discharge_valid else "rscp_missing_or_invalid",
        "remaining_discharge_w_age_s": 0.0 if remaining_discharge_valid else None,
        "ems_status": status_val,
        "ems_emergency_power_status": ep_status,  # 0=NOT_POSSIBLE,1=ACTIVE,2=NOT_ACTIVE,3=N/A
        **{f"ems_{k}": v for k, v in status_bits.items()},
    }


def get_ems_live(conn):
    """EMS Live-Leistungen, SOC, Autarkie, Status."""
    print("  -> EMS Live-Leistungen ...")
    response = conn.request(_ems_live_request_items())
    _, observed_at_s = _snapshot_request_timing(None)
    return _decode_ems_live_response(response, observed_at_s)


def _decode_house_fuse(resp):
    item = find_tag(resp, RscpTag.EMS_GET_MAX_FUSE_POWER)
    raw, valid = _typed_int_tag(resp, RscpTag.EMS_GET_MAX_FUSE_POWER, RscpType.Uint32)
    if raw is not None and not 0 <= raw <= 0xFFFFFFFF:
        raw, valid = None, False
    amps = raw // 690 if valid else None
    source = ("rscp_missing" if item is None else "rscp_invalid" if not valid
        else "rscp_zero" if amps < 1 else "rscp_not_set" if amps >= 999 else "rscp")
    valid = source == "rscp"
    return dict(e3dc_fuse_amps=amps if valid else None, e3dc_fuse_valid=valid,
        e3dc_fuse_source=source, e3dc_fuse_raw_w=raw,
        e3dc_fuse_read_ts=None)


def get_house_fuse(conn):
    """Liest ausschließlich die selten veränderte Hausabsicherung."""
    return _decode_house_fuse(conn.request([_nil(RscpTag.EMS_REQ_GET_MAX_FUSE_POWER)]))


class HouseFuseReader:
    """Gelegentliche Abfrage mit gespeichertem Systemwert; Fehler ändern ihn nicht."""

    def __init__(self, cfg, now_fn=None, path=None):
        self.path = path
        self.now_fn = now_fn or time.time
        self.poll_s = max(300.0, _safe_float_config_value(
            cfg.get("e3dc_live_system_poll_s", cfg.get("e3dc_live_static_poll_s", 900)), 900))
        stored = read_house_fuse(self.path)
        self.last_good = stored if stored["e3dc_fuse_valid"] else None
        self.initial_read_done = False
        self.change_hint = ""
        self.last_attempt_ts = None
        self.diagnostic = None if self.last_good else "rscp_missing"
        self.current = _decode_house_fuse([])

    def snapshot(self):
        return dict(self.last_good or self.current, e3dc_fuse_read_error=self.diagnostic,
            e3dc_fuse_change_hint=self.change_hint)

    def read_persistent(self, conn):
        value = self.read(conn)
        if not self.initial_read_done:
            # Der gespeicherte Wert bleibt in snapshot() wirksam. Erst eine gültige
            # RSCP-Antwort seit Dienststart (Wert oder „nicht eingetragen“)
            # befüllt den Abschnittscache.
            raise ValueError(self.diagnostic or "RSCP-Hausabsicherung noch nicht gelesen")
        return value

    def read(self, conn):
        now_s = self.now_fn()
        if (self.initial_read_done and self.last_attempt_ts is not None
                and 0 <= now_s - self.last_attempt_ts < self.poll_s):
            return self.snapshot()
        self.last_attempt_ts = now_s
        try:
            value = get_house_fuse(conn)
        except Exception:
            value = _decode_house_fuse([])
            value["e3dc_fuse_source"] = "rscp_invalid"
        self.current = value
        if value["e3dc_fuse_valid"] or value["e3dc_fuse_source"] == "rscp_not_set":
            value["e3dc_fuse_read_ts"] = now_s
            # Die gültige Antwort gilt auch, wenn das Speichern scheitert: Die
            # Dienste lesen sie aus den Live-Daten vor der Datei (system_house_fuse).
            self.last_good = value if value["e3dc_fuse_valid"] else None
            self.initial_read_done = True
            try:
                self.change_hint = store_house_fuse(value, self.path)
                self.diagnostic = None
            except OSError as exc:
                self.diagnostic = f"Systemwert konnte nicht gespeichert werden: {type(exc).__name__}"
        else:
            self.diagnostic = value["e3dc_fuse_source"]
        return self.snapshot()


_EMS_LIVE_NUMBER_FIELDS = (
    ("derate_at_percent", RscpTag.EMS_DERATE_AT_PERCENT_VALUE, lambda v: round(v * 100, 1)),
    ("derate_at_power_w", RscpTag.EMS_DERATE_AT_POWER_VALUE, int),
    ("used_charge_limit_w", RscpTag.EMS_USED_CHARGE_LIMIT, int),
    ("user_charge_limit_w", RscpTag.EMS_USER_CHARGE_LIMIT, int),
    ("used_discharge_limit_w", RscpTag.EMS_USED_DISCHARGE_LIMIT, lambda v: abs(int(v))),
    ("bat_charge_limit_w", RscpTag.EMS_BAT_CHARGE_LIMIT, int),
    ("ep_reserve_energy_wh", RscpTag.SE_PARAM_EP_RESERVE_W, lambda v: round(v, 1)),
    ("ep_reserve_max_energy_wh", RscpTag.SE_PARAM_EP_RESERVE_MAX_W, lambda v: round(v, 1)),
)


_EMS_LIVE_SETTINGS_FIELDS = (
    ("ems_max_charge_power_w", RscpTag.EMS_MAX_CHARGE_POWER),
    ("ems_max_discharge_power_w", RscpTag.EMS_MAX_DISCHARGE_POWER),
    ("ems_discharge_start_power_w", RscpTag.EMS_DISCHARGE_START_POWER),
)


def get_ems_config(conn, *, include_house_fuse=True):
    """EMS Anlagenparameter: kWp, Abregelung, Lade-Limits."""
    print("  -> EMS Anlagenparameter ...")
    resp = conn.request([
        _nil(RscpTag.EMS_REQ_INSTALLED_PEAK_POWER),
        *([_nil(RscpTag.EMS_REQ_GET_MAX_FUSE_POWER)] if include_house_fuse else []),
        _nil(RscpTag.EMS_REQ_DERATE_AT_PERCENT_VALUE),
        _nil(RscpTag.EMS_REQ_DERATE_AT_POWER_VALUE),
        # Korrekte GET-Tags! 0x01000101/102 sind SET-Tags -> liefern Fehlercode 7
        _nil(RscpTag.EMS_REQ_USED_CHARGE_LIMIT),
        _nil(RscpTag.EMS_REQ_USER_CHARGE_LIMIT),
        _nil(RscpTag.EMS_REQ_USED_DISCHARGE_LIMIT),
        _nil(RscpTag.EMS_REQ_BAT_CHARGE_LIMIT),
        _nil(RscpTag.EMS_REQ_GET_POWER_SETTINGS),
        _nil(RscpTag.EMS_REQ_BATTERY_TO_CAR_MODE),
        _nil(RscpTag.EMS_REQ_BATTERY_BEFORE_CAR_MODE),
        _nil(RscpTag.EMS_REQ_GET_WB_DISCHARGE_BAT_UNTIL),
        _nil(RscpTag.EMS_MANUAL_CHARGE_ACTIVE),
        _nil(RscpTag.SE_REQ_EP_RESERVE),
    ])
    kwp, peak_source = _optional_float(resp, RscpTag.EMS_INSTALLED_PEAK_POWER)
    peak_valid = kwp is not None and kwp > 0
    if not peak_valid:
        if kwp is not None and kwp <= 0:
            peak_source = "rscp_zero"
        kwp = None
    power_fields = {}
    for key, tag, convert in _EMS_LIVE_NUMBER_FIELDS:
        value, source = _optional_float(resp, tag)
        if (tag in (RscpTag.SE_PARAM_EP_RESERVE_W, RscpTag.SE_PARAM_EP_RESERVE_MAX_W)
                and value is not None and value < 0):
            value, source = None, "rscp_out_of_range"
        power_fields.update(_live_field(key, convert(value) if value is not None else None, source))

    settings_read = find_tag(resp, RscpTag.EMS_GET_POWER_SETTINGS) is not None
    limits_on, limits_source = _optional_rscp_value(
        find_tag(resp, RscpTag.EMS_POWER_LIMITS_USED), value_type=bool,
    )
    settings_fields = _live_field("power_limits_active", limits_on, limits_source)
    for key, tag in _EMS_LIVE_SETTINGS_FIELDS:
        value, source = _optional_rscp_value(find_tag(resp, tag), value_type=int)
        if value is not None and value < 0:
            value, source = None, "rscp_out_of_range"
        settings_fields.update(_live_field(key, value, source))
    settings_valid = settings_read and all(
        settings_fields[key + "_valid"] for key in (
            "power_limits_active", "ems_max_charge_power_w",
            "ems_max_discharge_power_w", "ems_discharge_start_power_w",
        )
    )
    powersave_item = find_tag(resp, RscpTag.EMS_POWERSAVE_ENABLED)
    powersave_valid = (
        isinstance(powersave_item, dict)
        and powersave_item.get("type") != RscpType.Error
        and isinstance(powersave_item.get("value"), bool)
    )
    powersave_enabled = powersave_item["value"] if powersave_valid else None
    powersave_source = "rscp" if powersave_valid else (
        "rscp_missing" if powersave_item is None else "rscp_invalid"
    )
    weather_ch = bool(find_tag_value(resp, RscpTag.EMS_WEATHER_REGULATED_CHARGE_ENABLED))
    manual_ch  = bool(find_tag_value(resp, RscpTag.EMS_MANUAL_CHARGE_ACTIVE))
    battery_to_car_mode = bool(find_tag_value(resp, RscpTag.EMS_BATTERY_TO_CAR_MODE))
    battery_before_car_mode = bool(find_tag_value(resp, RscpTag.EMS_BATTERY_BEFORE_CAR_MODE))
    wb_floor_tag = find_tag(resp, RscpTag.EMS_GET_WB_DISCHARGE_BAT_UNTIL)
    wb_floor_raw = wb_floor_tag.get("value") if wb_floor_tag else None
    wb_floor_type = wb_floor_tag.get("type") if wb_floor_tag else None
    wb_floor_valid = (
        wb_floor_type != RscpType.Error
        and isinstance(wb_floor_raw, int)
        and not isinstance(wb_floor_raw, bool)
        and 0 <= wb_floor_raw <= 100
    )
    wb_discharge_bat_until_soc = int(wb_floor_raw) if wb_floor_valid else None
    wb_floor_reason = "ok" if wb_floor_valid else (
        "missing" if wb_floor_tag is None else "invalid_type_or_range"
    )
    ep_reserve_pct, ep_reserve_source = _optional_float(resp, RscpTag.SE_PARAM_EP_RESERVE)
    if ep_reserve_pct is not None:
        if 0 <= ep_reserve_pct <= 100:
            ep_reserve_pct = round(ep_reserve_pct, 2)
        else:
            ep_reserve_pct, ep_reserve_source = None, "rscp_out_of_range"

    peak_label = (
        f"{kwp:.0f}Wp ({kwp/1000:.1f}kWp)"
        if peak_valid
        else f"nicht verfügbar ({peak_source})"
    )
    ep_label = f"{ep_reserve_pct:.2f}%" if ep_reserve_pct is not None else "nicht verfügbar"
    print(f"     Installiert={peak_label}  Abregelung={power_fields['derate_at_percent']}% "
          f"({power_fields['derate_at_power_w']}W)  Notstrom={ep_label}")
    ep_energy = power_fields["ep_reserve_energy_wh"]
    ep_max_energy = power_fields["ep_reserve_max_energy_wh"]
    if ep_energy or ep_max_energy:
        print(f"     EP-Reserve: raw={ep_label}  Energie={ep_energy}Wh  Max={ep_max_energy}Wh")
    print(f"     Lade-Limit: genutzt={power_fields['used_charge_limit_w']}W  "
          f"Nutzer={power_fields['user_charge_limit_w']}W  Bat={power_fields['bat_charge_limit_w']}W")
    powersave_label = ("an" if powersave_enabled else "aus") if powersave_valid else "unbekannt"
    print(f"     Entlade-Limit={power_fields['used_discharge_limit_w']}W  ExtLimits={limits_on}  Wetter={weather_ch}  Manuell={manual_ch}  Energiesparen={powersave_label}")
    print(
        f"     E3DC-Wallbox: Batterie->Auto={battery_to_car_mode}  "
        f"Batterie-vor-Auto={battery_before_car_mode}  "
        "WB-Zuordnung-erzwingen=nicht belegt  "
        f"Akku-bis-SoC={wb_discharge_bat_until_soc if wb_floor_valid else 'unbekannt'}"
    )
    if settings_read:
        print(
            f"     Power-Settings: MaxLaden={settings_fields['ems_max_charge_power_w']}W  "
            f"MaxEntladen={settings_fields['ems_max_discharge_power_w']}W  "
            f"EntladeStart={settings_fields['ems_discharge_start_power_w']}W  Aktiv={limits_on}"
        )

    return {
        **(_decode_house_fuse(resp) if include_house_fuse else {}),
        "installed_peak_power_w": int(kwp) if peak_valid else None,
        "installed_peak_power_kwp": round(kwp / 1000, 2) if peak_valid else None,
        "installed_peak_power_valid": bool(peak_valid),
        "installed_peak_power_source": peak_source,
        **power_fields,
        "ep_reserve_pct": ep_reserve_pct,
        "ep_reserve_valid": ep_reserve_pct is not None,
        "ep_reserve_source": ep_reserve_source,
        **_live_field("ep_reserve_raw_pct", ep_reserve_pct, ep_reserve_source),
        "e3dc_battery_to_car_mode": bool(battery_to_car_mode),
        "e3dc_battery_before_car_mode": bool(battery_before_car_mode),
        "e3dc_wb_enforce_power_assignment": None,
        "e3dc_wb_enforce_power_assignment_valid": False,
        "e3dc_wb_enforce_power_assignment_source": "unsupported_unverified",
        "e3dc_wb_discharge_bat_until_soc": wb_discharge_bat_until_soc,
        "e3dc_wb_discharge_bat_until_soc_valid": bool(wb_floor_valid),
        "e3dc_wb_discharge_bat_until_soc_source": "rscp_provisional_read_only",
        "e3dc_wb_discharge_bat_until_soc_reason": wb_floor_reason,
        **settings_fields,
        "ems_power_settings_read": settings_read,
        "ems_power_settings_valid": settings_valid,
        "ems_powersave_enabled": powersave_enabled,
        "ems_powersave_enabled_valid": powersave_valid,
        "ems_powersave_enabled_source": powersave_source,
        "weather_regulated_charge": weather_ch,
        "manual_charge_active": manual_ch,
    }


def get_db_history(conn, *, day=None):
    """Tageserträge über DB-History (Uint64-Zeitstempel, KEIN Timestamp-Typ!)."""
    print("  -> DB-History Tagesbilanz ...")
    def unavailable(reason, midnight=None):
        values = {"_db_midnight_ts": midnight, "_db_sum_ok": False,
                  "Ext_PV_Energy_kWh": None}
        for key in ("PV_Energy", "Grid_In_Energy", "Grid_Out_Energy",
                    "Bat_In_Energy", "Bat_Out_Energy", "Home_Energy", "Wallbox_Energy"):
            values.update({key+"_kWh": None, key+"_Valid": False, key+"_Source": reason})
        return values

    try:
        history_timezone = ZoneInfo("Europe/Berlin")
        midnight = (_today_midnight_ts() if day is None else
                    int(datetime.combine(day, datetime.min.time(), history_timezone).timestamp()))
        local_midnight = datetime.fromtimestamp(midnight, history_timezone)
    except ZoneInfoNotFoundError:
        return unavailable("history_timezone_unavailable")
    span_s = int((local_midnight + timedelta(days=1)).timestamp()) - midnight
    # Tages-Summen für 23/25 Stunden sind am Gerät noch nicht belegt.
    if span_s != 86400:
        return unavailable("dst_day_unverified", midnight)
    history_start = midnight + int(local_midnight.utcoffset().total_seconds())
    print(f"     Tagesbeginn={local_midnight:%Y-%m-%d}, Spanne={span_s} s")

    # Start auf der lokalen Gerätezeitachse; Dauer zwischen echten Mitternächten.
    resp = conn.request([_container(RscpTag.DB_REQ_HISTORY_DATA_DAY, [
        _uint64(RscpTag.DB_REQ_HISTORY_TIME_START,    history_start),
        _uint64(RscpTag.DB_REQ_HISTORY_TIME_INTERVAL, 86400),
        _uint64(RscpTag.DB_REQ_HISTORY_TIME_SPAN,     span_s),
    ])])

    hist = find_tag(resp, RscpTag.DB_HISTORY_DATA_DAY)
    summ = None
    if hist and isinstance(hist.get('value'), list):
        tags_found = [f"0x{item.get('tag',0):08X}" for item in hist['value']]
        print(f"     DB-Antwort-Tags: {tags_found}")
        summ = find_tag(hist['value'], RscpTag.DB_SUM_CONTAINER)
        if summ is None:
            print("     [Hinweis] Kein SUM-Container - summiere alle Buckets")
            agg = {}
            for item in hist['value']:
                if isinstance(item.get('value'), list):
                    for sub in item['value']:
                        t = sub.get('tag', 0)
                        v = sub.get('value')
                        if v is not None and not isinstance(v, list):
                            try:
                                agg[t] = agg.get(t, 0) + int(v)
                            except (TypeError, ValueError):
                                pass
            if agg:
                summ = {'tag': RscpTag.DB_SUM_CONTAINER, 'type': 0x0E,
                        'value': [{'tag': t, 'type': 0x09, 'value': v}
                                  for t, v in agg.items()]}
    else:
        # Debug: zeige was stattdessen in der Antwort ist
        top_tags = [f"0x{item.get('tag',0):08X}" for item in resp] if resp else []
        print(f"     [!] DB_HISTORY_DATA_DAY nicht gefunden. Antwort-Tags: {top_tags}")

    def _read_kwh(tag):
        # DB-Werte sind in Wh (nicht Ws)! Daher /1000 für kWh.
        # Beleg: vi=7200 Wh = 7.2 kWh (plausibel) vs 7200 Ws = 2 Wh (unrealistisch)
        if summ and isinstance(summ.get('value'), list):
            item = find_tag(summ['value'], tag)
            if not isinstance(item, dict) or item.get('value') is None:
                return None, False, "rscp_db_history_missing"
            try:
                vf = float(item.get('value'))
            except (TypeError, ValueError):
                return None, False, "rscp_db_history_invalid_type"
            if not math.isfinite(vf):
                return None, False, "rscp_db_history_non_finite"
            if int(vf) == 0xFFFFFFFF:
                return None, False, "rscp_db_history_invalid_sentinel"
            if vf < 0.0:
                return None, False, "rscp_db_history_negative_counter"
            return round(vf / 1000.0, 3), True, "rscp_db_history_day"
        return None, False, "rscp_db_history_unavailable"

    def _legacy_optional_kwh(tag):
        value, valid, _source = _read_kwh(tag)
        return value if valid else 0.0

    energy_values = {}
    for key, tag in (
        ("PV_Energy", RscpTag.DB_DC_POWER),
        ("Grid_In_Energy", RscpTag.DB_GRID_POWER_OUT),
        ("Grid_Out_Energy", RscpTag.DB_GRID_POWER_IN),
        ("Bat_In_Energy", RscpTag.DB_BAT_POWER_IN),
        ("Bat_Out_Energy", RscpTag.DB_BAT_POWER_OUT),
        ("Home_Energy", RscpTag.DB_CONSUMPTION),
    ):
        energy_values[key] = _read_kwh(tag)

    pv_kwh, pv_valid, pv_source = energy_values["PV_Energy"]
    # ACHTUNG: E3DC benennt Tags aus Haus-Perspektive:
    # DB_GRID_POWER_IN  = Energie ins Haus = Netzbezug (Grid_In)
    # DB_GRID_POWER_OUT = Energie ins Grid = Einspeisung (Grid_Out)
    gi_kwh, gi_valid, gi_source = energy_values["Grid_In_Energy"]
    go_kwh, go_valid, go_source = energy_values["Grid_Out_Energy"]
    bi_kwh, bi_valid, bi_source = energy_values["Bat_In_Energy"]
    bo_kwh, bo_valid, bo_source = energy_values["Bat_Out_Energy"]
    hm_kwh, hm_valid, hm_source = energy_values["Home_Energy"]
    wb_kwh = None
    pm0_kwh = _legacy_optional_kwh(RscpTag.DB_PM_0_POWER)
    pm1_kwh = _legacy_optional_kwh(RscpTag.DB_PM_1_POWER)

    # Externe Erzeuger zum PV-Feld addieren
    ext_pv_kwh = round(pm0_kwh + pm1_kwh, 3)
    if ext_pv_kwh > 0 and pv_valid:
        pv_kwh = round(pv_kwh + ext_pv_kwh, 3)

    ok = "[OK]" if summ else "[!] Leer"
    def _display(value):
        return f"{value}kWh" if value is not None else "n/a"

    print(f"     PV={_display(pv_kwh)} (inkl. Ext={ext_pv_kwh}kWh)  "
          f"GridIn={_display(gi_kwh)}  GridOut={_display(go_kwh)}  "
          f"BatIn={_display(bi_kwh)}  BatOut={_display(bo_kwh)}  {ok}")
    print(f"     Home={_display(hm_kwh)}  Wallbox=nicht belegt")

    # -------------------------------------------------------------------------
    # PLAUSIBILITÄTSPRÜFUNGEN: DB-Historie prüfen (erkennt Tag-Tausch und Vorzeichenfehler)
    # Konventionen (Live-Werte aus EMS_POWER_*):
    #   Grid_Power  < 0 = Einspeisung    -> go_kwh sollte > gi_kwh sein
    #   Grid_Power  > 0 = Netzbezug      -> gi_kwh sollte > go_kwh sein
    #   Battery_Power > 0 = Entladung    -> bo_kwh sollte > bi_kwh sein
    #   Battery_Power < 0 = Ladung       -> bi_kwh sollte > bo_kwh sein
    # -------------------------------------------------------------------------
    try:
        # Aktuelle Live-Werte für den Kontextvergleich lesen (aus der Ramdisk)
        import os, json as _json
        _live_path = "/var/www/html/ramdisk/live_data_py.json"
        _live = {}
        if os.path.exists(_live_path):
            try:
                with open(_live_path) as _f:
                    _live = _json.load(_f)
            except Exception:
                pass

        _grid_live = float(_live.get("Grid_Power", 0) or 0)
        _bat_live  = float(_live.get("Battery_Power", 0) or 0)
        _home_live = float(_live.get("Home_Power", 0) or 0)

        # --- GRID: Tag-Tausch-Erkennung ---
        # Wenn den ganzen Tag stark eingespeist wird, muss go_kwh deutlich größer sein
        if gi_valid and go_valid and _grid_live < -500 and gi_kwh > 0.5 and gi_kwh > go_kwh * 2:
            print(f"[!] PLAUSIBEL-CHECK Grid: Einspeisung aktiv ({_grid_live:.0f}W) aber "
                  f"gi_kwh={gi_kwh:.3f} > go_kwh={go_kwh:.3f} -- möglicher Tag-Tausch!")
        # Umgekehrt: Netzbezug aktiv aber go_kwh wächst stärker
        if gi_valid and go_valid and _grid_live > 500 and go_kwh > 0.5 and go_kwh > gi_kwh * 2:
            print(f"[!] PLAUSIBEL-CHECK Grid: Netzbezug aktiv ({_grid_live:.0f}W) aber "
                  f"go_kwh={go_kwh:.3f} > gi_kwh={gi_kwh:.3f} -- möglicher Tag-Tausch!")

        # --- BATTERIE: Tag-Tausch-Erkennung ---
        # Battery_Power > 0 = Entladung -> bo_kwh sollte größer sein
        if bi_valid and bo_valid and _bat_live > 500 and bi_kwh > 0.5 and bi_kwh > bo_kwh * 2:
            print(f"[!] PLAUSIBEL-CHECK Bat: Entladung aktiv ({_bat_live:.0f}W) aber "
                  f"bi_kwh={bi_kwh:.3f} > bo_kwh={bo_kwh:.3f} -- möglicher Tag-Tausch!")
        # Battery_Power < 0 = Ladung -> bi_kwh sollte größer sein
        if bi_valid and bo_valid and _bat_live < -500 and bo_kwh > 0.5 and bo_kwh > bi_kwh * 2:
            print(f"[!] PLAUSIBEL-CHECK Bat: Ladung aktiv ({_bat_live:.0f}W) aber "
                  f"bo_kwh={bo_kwh:.3f} > bi_kwh={bi_kwh:.3f} -- möglicher Tag-Tausch!")

        # --- HAUSVERBRAUCH: Negativer Wert (z.B. Balkonkraftwerk) ---
        # DB_CONSUMPTION kann negativ werden wenn ein Balkonkraftwerk mehr erzeugt
        # als der Haushalt verbraucht UND E3DC das als "Rückspeisung ins Haus" sieht.
        if hm_valid and hm_kwh < -0.1:
            print(f"[!] PLAUSIBEL-CHECK Home: hm_kwh={hm_kwh:.3f}kWh negativ! "
                  f"Balkonkraftwerk oder externer Erzeuger könnte DB_CONSUMPTION verfälschen.")

        # --- PV: Niemals negativ ---
        if pv_valid and pv_kwh < -0.05:
            print(f"[!] PLAUSIBEL-CHECK PV: pv_kwh={pv_kwh:.3f}kWh negativ -- DB-Fehler oder falscher Tag!")

        # --- ENERGIEBILANZ: Grobe Konsistenzprüfung ---
        # PV + gi_kwh + bo_kwh ~ hm_kwh + go_kwh + bi_kwh + wb_kwh (Energieerhaltung)
        _balance_preview = calculate_energy_balance_metrics({
            "PV_Energy_kWh": pv_kwh,
            "PV_Energy_Valid": pv_valid,
            "PV_Energy_Source": pv_source,
            "Grid_In_Energy_kWh": gi_kwh,
            "Grid_In_Energy_Valid": gi_valid,
            "Grid_In_Energy_Source": gi_source,
            "Grid_Out_Energy_kWh": go_kwh,
            "Grid_Out_Energy_Valid": go_valid,
            "Grid_Out_Energy_Source": go_source,
            "Bat_In_Energy_kWh": bi_kwh,
            "Bat_In_Energy_Valid": bi_valid,
            "Bat_In_Energy_Source": bi_source,
            "Bat_Out_Energy_kWh": bo_kwh,
            "Bat_Out_Energy_Valid": bo_valid,
            "Bat_Out_Energy_Source": bo_source,
            "Home_Energy_kWh": hm_kwh,
            "Home_Energy_Valid": hm_valid,
            "Home_Energy_Source": hm_source,
            "Wallbox_Energy_kWh": wb_kwh,
            "Wallbox_Energy_Valid": False,
            "Wallbox_Energy_Source": "unsupported_unverified",
        })
        if _balance_preview["sys_energy_balance_valid"] and pv_kwh > 0.5 and hm_kwh > 0:
            _erzeugung = _balance_preview["sys_energy_supply_kwh"]
            _verbrauch = _balance_preview["sys_energy_demand_kwh"]
            _bilanz_err = abs(_erzeugung - _verbrauch)
            if _bilanz_err > max(3.0, _erzeugung * 0.30):  # >30% Abweichung oder >3kWh
                print(f"[!] PLAUSIBEL-CHECK Bilanz: Erzeugung={_erzeugung:.2f}kWh "
                      f"!= Verbrauch={_verbrauch:.2f}kWh (Delta={_bilanz_err:.2f}kWh) "
                      f"-- DB-Daten inkonsistent (normal bei Tagesanfang).")

    except Exception as _e:
        print(f"[!] PLAUSIBEL-CHECK Fehler (nicht kritisch): {_e}")
    # -------------------------------------------------------------------------

    return {
        "PV_Energy_kWh": pv_kwh,
        "PV_Energy_Valid": pv_valid,
        "PV_Energy_Source": pv_source,
        "Ext_PV_Energy_kWh": ext_pv_kwh,
        "Grid_In_Energy_kWh": gi_kwh, "Grid_Out_Energy_kWh": go_kwh,
        "Grid_In_Energy_Valid": gi_valid, "Grid_Out_Energy_Valid": go_valid,
        "Grid_In_Energy_Source": gi_source, "Grid_Out_Energy_Source": go_source,
        "Bat_In_Energy_kWh": bi_kwh, "Bat_Out_Energy_kWh": bo_kwh,
        "Bat_In_Energy_Valid": bi_valid, "Bat_Out_Energy_Valid": bo_valid,
        "Bat_In_Energy_Source": bi_source, "Bat_Out_Energy_Source": bo_source,
        "Home_Energy_kWh": hm_kwh,
        "Home_Energy_Valid": hm_valid,
        "Home_Energy_Source": hm_source,
        "Wallbox_Energy_kWh": wb_kwh,
        "Wallbox_Energy_Valid": False,
        "Wallbox_Energy_Source": "unsupported_unverified",
        "_db_midnight_ts": midnight,
        "_db_sum_ok": summ is not None,
    }



def get_pvi(conn):
    """
    PVI Wechselrichter: DC-Strings + AC-Phasen.
    Korrekte Tags: 0x020DC... (REQ) / 0x028DC... (RESP)
                   0x020AC... (REQ) / 0x028AC... (RESP)

    Messrauschen: Der E3DC-PVI-Wechselrichter hat eine Leistungsauflösung
    von ca. 6W. Leistungswerte innerhalb +/-PVI_NOISE_THRESHOLD_W werden
    auf Null geclamprt, da sie physikalisch bedeutungslos sind (inaktive Phasen
    oder Ruhestand liefern -1W bis +2W Rauschen).
    """
    PVI_NOISE_THRESHOLD_W = 5  # W - Rauschschwelle (PVI-Auflösung ~6 W)

    print("  -> PVI DC-Strings + AC-Phasen ...")
    result = {}

    # Zuerst: Anzahl DC-Strings und AC-Phasen ermitteln
    info_req = [_container(RscpTag.PVI_REQ_DATA, [
        _uint16(RscpTag.PVI_INDEX, 0),
        _nil(RscpTag.PVI_REQ_DC_MAX_STRING_COUNT),
        _nil(RscpTag.PVI_REQ_AC_MAX_PHASE_COUNT),
        _nil(RscpTag.PVI_REQ_TEMPERATURE),
        _nil(RscpTag.PVI_REQ_AC_FREQUENCY),
    ])]
    info_resp = conn.request(info_req)
    pvi_data = find_tag(info_resp, RscpTag.PVI_DATA)
    pd = pvi_data['value'] if pvi_data and isinstance(pvi_data.get('value'), list) else []

    reported_dc_count, dc_count_valid = _typed_int_tag(pd, RscpTag.PVI_DC_MAX_STRING_COUNT)
    if not dc_count_valid or reported_dc_count <= 0:
        reported_dc_count = None
    result["pvi_dc_max_string_count"] = reported_dc_count
    result["pvi_dc_max_string_count_source"] = (
        "rscp_pvi_dc_max_string_count_index_0" if reported_dc_count is not None
        else "rscp_pvi_dc_max_string_count_missing_or_invalid")
    # Die Ersatzabfrage liefert Messwerte, belegt aber keine Bestückung.
    dc_count = reported_dc_count or 2

    ac_count_tag = find_tag(pd, RscpTag.PVI_AC_MAX_PHASE_COUNT)
    ac_phase_count = (_finite_optional_float(ac_count_tag.get('value'))
        if ac_count_tag and ac_count_tag.get('type') != RscpType.Error
        and not isinstance(ac_count_tag.get('value'), bool) else None)
    ac_phase_valid = ac_phase_count in (1.0, 2.0, 3.0)
    result["pvi_ac_max_phase_count"] = int(ac_phase_count) if ac_phase_valid else None
    result["pvi_ac_max_phase_count_valid"] = ac_phase_valid
    result["pvi_ac_max_phase_count_source"] = (
        "rscp_pvi_ac_max_phase_count_index_0" if ac_phase_valid
        else "rscp_pvi_ac_max_phase_count_missing_or_invalid")
    # Die Abfrageschleife behält ihren bisherigen Umfang bei unbekannter Zahl.
    ac_count = int(ac_phase_count) if ac_phase_valid else 3

    temp_tag = find_tag(pd, RscpTag.PVI_TEMPERATURE)
    temperature = _float_in_container(temp_tag)
    result["pvi_temperature_c"] = round(temperature, 1) if temperature is not None else None
    frequency_hz = _optional_float_in_container(
        find_tag(pd, RscpTag.PVI_AC_FREQUENCY)
    )
    frequency_valid = bool(
        frequency_hz is not None and 45.0 <= frequency_hz <= 55.0
    )
    result["pvi_frequency_hz"] = (
        round(frequency_hz, 3) if frequency_valid else None
    )
    result["pvi_frequency_valid"] = frequency_valid
    result["pvi_frequency_source"] = (
        "rscp_pvi_ac_frequency"
        if frequency_valid
        else "rscp_pvi_ac_frequency_missing_or_invalid"
    )

    frequency_text = (
        f"{result['pvi_frequency_hz']:.3f}Hz"
        if frequency_valid
        else "nicht verfügbar"
    )
    temperature_text = f"{temperature:.1f}C" if temperature is not None else "nicht verfügbar"
    print(
        f"     PVI: {dc_count} DC-Strings, {ac_count} AC-Phasen, "
        f"T={temperature_text}, f={frequency_text}"
    )

    # DC-Strings einzeln abfragen
    dc_power_measured = False
    for s in range(dc_count):
        dc_req = [_container(RscpTag.PVI_REQ_DATA, [
            _uint16(RscpTag.PVI_INDEX, 0),
            _uint16(RscpTag.PVI_REQ_DC_POWER,   s),
            _uint16(RscpTag.PVI_REQ_DC_VOLTAGE,  s),
            _uint16(RscpTag.PVI_REQ_DC_CURRENT,  s),
            _uint16(RscpTag.PVI_REQ_DC_MAX_POWER, s),
        ])]
        dc_resp = conn.request(dc_req)
        dpd = find_tag(dc_resp, RscpTag.PVI_DATA)
        dv = dpd['value'] if dpd and isinstance(dpd.get('value'), list) else []

        def _dc_float(tag):
            item = find_tag(dv, tag)
            if item and isinstance(item.get('value'), list):
                for sub in item['value']:
                    if sub.get('type') in (RscpType.Float32, RscpType.Double64):
                        return round(float(sub.get('value') or 0), 2)
            return 0.0

        power = _optional_float_in_container(find_tag(dv, RscpTag.PVI_DC_POWER))
        w = round(power, 2) if power is not None and power >= 0.0 else None
        dc_power_measured = dc_power_measured or w is not None
        v = _dc_float(RscpTag.PVI_DC_VOLTAGE)
        a = _dc_float(RscpTag.PVI_DC_CURRENT)
        mp = _dc_float(RscpTag.PVI_DC_MAX_POWER)
        # Nur gemessene Werte unter der Rauschschwelle gelten als 0 W.
        if w is not None and w < PVI_NOISE_THRESHOLD_W:
            w = 0.0
        power_text = f"{w}W" if w is not None else "Leistung nicht verfügbar"
        print(f"     DC{s}: {power_text} / {v}V / {a}A  (Max={mp}W)")
        result[f"dc{s}_w"] = w
        result[f"dc{s}_v"] = v
        result[f"dc{s}_a"] = a
        result[f"dc{s}_max_w"] = mp

    result.update(
        pvi_dc_observed_at_s=time.time() if dc_power_measured else None,
        pvi_dc_observed_at_s_valid=dc_power_measured,
        pvi_dc_observed_at_s_source="rscp_pvi_dc" if dc_power_measured else "rscp_pvi_dc_power_unavailable",
    )

    # AC-Phasen einzeln abfragen
    measured_ac = []
    for p in range(ac_count):
        ac_req = [_container(RscpTag.PVI_REQ_DATA, [
            _uint16(RscpTag.PVI_INDEX, 0),
            _uint16(RscpTag.PVI_REQ_AC_POWER,   p),
            _uint16(RscpTag.PVI_REQ_AC_VOLTAGE,  p),
            _uint16(RscpTag.PVI_REQ_AC_CURRENT,  p),
        ])]
        ac_resp = conn.request(ac_req)
        apd = find_tag(ac_resp, RscpTag.PVI_DATA)
        av = apd['value'] if apd and isinstance(apd.get('value'), list) else []
        measured_ac.append(_optional_float_in_container(find_tag(av, RscpTag.PVI_AC_POWER)))

        def _ac_float(tag):
            item = find_tag(av, tag)
            if item and isinstance(item.get('value'), list):
                for sub in item['value']:
                    if sub.get('type') in (RscpType.Float32, RscpType.Double64):
                        return round(float(sub.get('value') or 0), 2)
            return 0.0

        w = _ac_float(RscpTag.PVI_AC_POWER)
        v = _ac_float(RscpTag.PVI_AC_VOLTAGE)
        a = _ac_float(RscpTag.PVI_AC_CURRENT)
        # Rausch-Clamping: AC-Leistung unter Schwelle -> 0 (inaktive Phase / Messrauschen)
        # Hintergrund: Eine inaktive Phase (DC-Kopplung -> nur Phase 0 aktiv)
        # liefert typisch -1W bis +2W. Schwelle 5W sicher unter echter Last.
        w = 0.0 if abs(w) < PVI_NOISE_THRESHOLD_W else w
        a = 0.0 if abs(w) < PVI_NOISE_THRESHOLD_W else a  # Strom nur wenn Leistung real
        print(f"     AC{p}: {w}W / {v}V / {a}A")
        result[f"ac{p}_w"] = w
        result[f"ac{p}_v"] = v
        result[f"ac{p}_a"] = a

    ac_valid = (0 < len(measured_ac) <= 3 and all(value is not None and math.isfinite(value) for value in measured_ac))
    result.update(pvi_ac_power_w=sum(measured_ac) if ac_valid else None,
                  pvi_ac_power_valid=ac_valid, pvi_ac_observed_at_s=time.time())
    return result


def _pm_configured_index(cfg=None):
    raw = _safe_float_config_value((cfg or {}).get("wurzelzaehler", 0), 0)
    return int(raw) if 0 < raw <= 65535 else 0


def _pm_request_item(idx):
    return _container(RscpTag.PM_REQ_DATA, [
        _uint16(RscpTag.PM_INDEX, idx),
        _nil(RscpTag.PM_REQ_POWER_L1),
        _nil(RscpTag.PM_REQ_POWER_L2),
        _nil(RscpTag.PM_REQ_POWER_L3),
    ])


def _decode_pm_type(resp):
    item = find_tag(resp, RscpTag.PM_TYPE)
    role, valid = _typed_int_tag(resp, RscpTag.PM_TYPE, RscpType.Uint16)
    if valid and 0 <= role <= 65535:
        return role, "rscp"
    if item is None:
        return None, "rscp_missing"
    if item.get("type") == RscpType.Error:
        return None, "rscp_error_%s" % item.get("value")
    return None, "rscp_invalid"


PM_ROLE_RETRY_S = 60.0


class PmRolesReader:
    """Liest höchstens alle 60 s bis zur eindeutigen Wurzelrolle, dann bis Neustart nicht mehr."""

    def __init__(self, cfg, now_fn=None):
        self.now_fn = now_fn or time.monotonic
        self.last_attempt = None
        self.roles = {}
        self.sources = {}
        self.config_warning_printed = False

    def snapshot(self):
        return dict(pm_roles=dict(self.roles), pm_role_sources=dict(self.sources))

    def read(self, conn):
        if len(self._root_indices()) == 1:
            return self.snapshot()
        now = self.now_fn()
        if self.last_attempt is not None and 0 <= now - self.last_attempt < PM_ROLE_RETRY_S:
            return self.snapshot()
        self.last_attempt = now
        transport_failed = False
        roles, sources = {}, {}
        for idx in range(8):
            try:
                response = conn.request([_container(RscpTag.PM_REQ_DATA, [
                    _uint16(RscpTag.PM_INDEX, idx), _nil(RscpTag.PM_REQ_TYPE)])])
                container = find_tag(response, RscpTag.PM_DATA)
                if not (container and container.get("type") == RscpType.Container
                        and isinstance(container.get("value"), list)):
                    sources[idx] = ("rscp_error_%s" % container.get("value")
                        if container and container.get("type") == RscpType.Error else "rscp_invalid")
                    continue
                role, source = _decode_pm_type(container["value"])
                sources[idx] = source
                # Leerer Rollenwert bei sonst vorhandenem Index ist in den
                # lesenden Aufnahmen belegt; er behauptet keine ROOT-Rolle.
                if role is not None:
                    roles[idx] = role
            except Exception as exc:
                sources[idx] = "rscp_exception_%s" % type(exc).__name__
                transport_failed = True
                break
        if not transport_failed:
            self.roles = roles
        self.sources.update(sources)
        return self.snapshot()

    def _root_indices(self):
        return [idx for idx, role in self.roles.items() if role == 1]

    def select(self, cfg):
        raw = _safe_float_config_value((cfg or {}).get("wurzelzaehler", 0), 0)
        configured = _pm_configured_index(cfg)
        if raw > 65535 and not self.config_warning_printed:
            print("     Wurzelzähler ist kein gültiger PM-Index (1..65535); nutze die Rolle aus dem Gerät.")
            self.config_warning_printed = True
        if configured:
            return configured, "configured_wurzelzaehler"
        roots = self._root_indices()
        if len(roots) == 1:
            return roots[0], "pm_type_root"
        return None, "ambiguous_root" if roots else "no_root_meter"


GRID_VOLTAGE_RETRY_S = 3600.0


class GridVoltageReader:
    """Netzspannung je Phase vom Wurzelzähler, nur für die Anzeige.

    Eigene Anfrage: Ein Fehler hier berührt die Phasenleistungen für den
    Hausanschluss nicht und wird erst nach einer Stunde erneut riskiert. Bleibt
    bis ``deadline_s`` (nächste Messung) unter einer Sekunde, entfällt sie: Die
    Anzeige verschiebt den Messtakt nicht.
    """

    def __init__(self, cfg, roles_reader, now_fn=None):
        self.cfg = cfg
        self.roles_reader = roles_reader
        self.now_fn = now_fn or time.monotonic
        self.failed_at = None
        self.deadline_s = None

    def read(self, conn):
        values = [None] * 3
        idx, source = self.roles_reader.select(self.cfg)
        now = self.now_fn()
        if idx is not None and self.failed_at is not None and 0 <= now - self.failed_at < GRID_VOLTAGE_RETRY_S:
            source = "rscp_paused"
        elif idx is not None and self.deadline_s is not None and self.deadline_s - now < 1.0:
            source = "rscp_late"
        elif idx is not None:
            try:
                response = conn.request([_container(RscpTag.PM_REQ_DATA, [
                    _uint16(RscpTag.PM_INDEX, idx), _nil(RscpTag.PM_REQ_VOLTAGE_L1),
                    _nil(RscpTag.PM_REQ_VOLTAGE_L2), _nil(RscpTag.PM_REQ_VOLTAGE_L3)])])
                pm_data = find_tag(response, RscpTag.PM_DATA)
                fields = pm_data.get("value") if pm_data and pm_data.get("type") == RscpType.Container else None
                read = [_optional_float(fields if isinstance(fields, list) else [], tag) for tag in
                        (RscpTag.PM_VOLTAGE_L1, RscpTag.PM_VOLTAGE_L2, RscpTag.PM_VOLTAGE_L3)]
                values = [round(value, 1) if value is not None else None for value, _ in read]
                source = next((item for _, item in read if item != "rscp"), "rscp")
                self.failed_at = None
            except Exception as exc:
                self.failed_at = now
                source = "rscp_exception_%s" % type(exc).__name__
        return dict(grid_v1=values[0], grid_v2=values[1], grid_v3=values[2], grid_voltage_source=source)


def _decode_pm_response(resp, idx, configured_index):
    pm_data = find_tag(resp, RscpTag.PM_DATA)
    pd = (pm_data["value"] if pm_data and pm_data.get("type") == RscpType.Container
          and isinstance(pm_data.get("value"), list) else [])
    phases = [_optional_float(pd, tag) for tag in
              (RscpTag.PM_POWER_L1, RscpTag.PM_POWER_L2, RscpTag.PM_POWER_L3)]
    values = [round(value, 1) if value is not None else None for value, _ in phases]
    available = all(value is not None for value in values)
    return dict(grid_p1=values[0], grid_p2=values[1], grid_p3=values[2],
        grid_pm_index=idx, grid_pm_configured_index=configured_index,
        grid_pm_sum_w=round(sum(values), 1) if available else None,
        grid_pm_available=available,
        grid_pm_phase_sources=[source for _, source in phases],
        grid_pm_source="configured_wurzelzaehler" if configured_index else "pm_type_root")


def _pm_unknown(cfg, source):
    return dict(grid_p1=None, grid_p2=None, grid_p3=None, grid_pm_index=None,
        grid_pm_configured_index=_pm_configured_index(cfg), grid_pm_sum_w=None,
        grid_pm_available=False, grid_pm_type=None, grid_pm_type_source="rscp_missing",
        grid_pm_phase_sources=["rscp_missing"] * 3, grid_pm_source=source)


def _print_pm_summary(best):
    if best.get("grid_pm_available"):
        print(f"     PM-Index {best['grid_pm_index']} "
              f"L1={best['grid_p1']:+.0f}W  L2={best['grid_p2']:+.0f}W  L3={best['grid_p3']:+.0f}W "
              "(Regelung nutzt EMS Grid_Power)")
    else:
        print(f"     Keine Phasenwerte vom E3DC-Leistungsmesser ({best.get('grid_pm_source')})")


def get_wp_pm(conn, cfg=None):
    """Liest E3DC-Leistungsmesser für Wärmepumpe ausschließlich bei wp_type=6."""
    wp_type = str((cfg or {}).get("wp_type", "-1")).strip()
    if wp_type != "6":
        return {}
    wp_pm_idx = _safe_int_config_value((cfg or {}).get("wp_e3dc_pm_index"), 2)
    if wp_pm_idx < 0 or wp_pm_idx > 7:
        wp_pm_idx = 2
    try:
        req = _pm_request_item(wp_pm_idx)
        resp = conn.request([req])
        pm_data = find_tag(resp, RscpTag.PM_DATA)
        if pm_data and isinstance(pm_data.get('value'), list):
            pd = pm_data['value']
            p1, _ = _optional_float(pd, RscpTag.PM_POWER_L1)
            p2, _ = _optional_float(pd, RscpTag.PM_POWER_L2)
            p3, _ = _optional_float(pd, RscpTag.PM_POWER_L3)
            # Alle 3 Phasen müssen numerisch vorhanden sein (keine Teilphasen, keine Booleans, keine Null-Imputation)
            if (
                p1 is not None and p2 is not None and p3 is not None
                and not isinstance(p1, bool) and not isinstance(p2, bool) and not isinstance(p3, bool)
                and isinstance(p1, (int, float)) and isinstance(p2, (int, float)) and isinstance(p3, (int, float))
            ):
                p1_val = round(float(p1), 1)
                p2_val = round(float(p2), 1)
                p3_val = round(float(p3), 1)
                p_sum = round(p1_val + p2_val + p3_val, 1)

                # Das Vorzeichen ist nur ein Hinweis, keine Rollen- oder Gültigkeitsentscheidung.
                is_producer = bool(p_sum < 0.0 or p1_val < -10.0 or p2_val < -10.0 or p3_val < -10.0)
                wp_power_val = int(round(p_sum))
                return {
                    "WP_Power": wp_power_val,
                    "Heatpump_Power": wp_power_val,
                    "WP_Power_Valid": True,
                    "wp_producer_detected": is_producer,
                    "WP_Power_Source": f"e3dc_pm_{wp_pm_idx}",
                    "wp_p1": p1_val,
                    "wp_p2": p2_val,
                    "wp_p3": p3_val,
                    "wp_pm_index": wp_pm_idx,
                }
    except Exception:
        pass
    return {
        "WP_Power": None,
        "Heatpump_Power": None,
        "WP_Power_Valid": False,
        "WP_Power_Source": f"e3dc_pm_{wp_pm_idx}_read_failed",
        "wp_pm_index": wp_pm_idx,
    }


# Die Zeitmessung ist reine Diagnose. Sie wirft nie; ein Fehler darin lässt nur
# die Akquisezeiten weg, der Messwert-Snapshot bleibt vollständig.
def _snapshot_clock():
    try:
        return float(time.monotonic())
    except Exception:
        return None


def _snapshot_request_timing(request_started_s):
    # Die Messzeit des Rahmens ist unabhängig von der Diagnose der Abfragedauer.
    try:
        observed_at_s = float(time.time())
    except Exception:
        observed_at_s = None
    request_finished_s = _snapshot_clock() if request_started_s is not None else None
    request_s = request_finished_s - request_started_s if request_finished_s is not None else None
    return request_s, observed_at_s


def _power_snapshot_timing(started_s, request_timing, joint_attempts, pm_joint):
    """Akquisezeiten und Messzeit der gemeinsamen EMS+PM-Anfrage."""
    request_s, observed_at_s = request_timing
    finished_s = _snapshot_clock()
    return {
        "request_s": round(request_s, 4) if request_s is not None else None,
        "total_s": (
            round(max(0.0, finished_s - started_s), 4)
            if finished_s is not None and started_s is not None
            else None
        ),
        "joint_attempts": int(joint_attempts),
        "pm_joint": bool(pm_joint),
        "observed_at_s": round(observed_at_s, 3) if observed_at_s is not None else None,
    }


def _attach_power_snapshot_timing(data, started_s, request_timing, joint_attempts, pm_joint):
    try:
        data[POWER_SNAPSHOT_TIMING_KEY] = _power_snapshot_timing(started_s, request_timing, joint_attempts, pm_joint)
    except Exception:
        data.pop(POWER_SNAPSHOT_TIMING_KEY, None)
    return data


def get_power_snapshot(conn, cfg, roles_reader):
    """Eine Leistungsprobe; ausschließlich der gewählte PM-Index wird mitgelesen."""
    started = _snapshot_clock()
    reader = roles_reader
    idx, source = reader.select(cfg)
    pm = _pm_unknown(cfg, source)
    request_started = _snapshot_clock()
    # Kein PM-Fehler darf einen zweiten EMS-Abruf oder einen Probenfehler
    # erzeugen. Echte Transportfehler dieser Leistungsprobe bleiben wirksam.
    response = conn.request(_ems_live_request_items() + ([_pm_request_item(idx)] if idx is not None else []))
    timing = _snapshot_request_timing(request_started)
    data = _decode_ems_live_response(response, timing[1])
    if idx is not None:
        pm = _decode_pm_response(response, idx, _pm_configured_index(cfg))
    pm["grid_pm_type"] = reader.roles.get(idx)
    pm["grid_pm_type_source"] = reader.sources.get(idx, "rscp_missing")
    data.update(pm)
    data.update(reader.snapshot())
    data["power_snapshot_source"] = "joint_ems_pm" if idx is not None else "joint_ems_only"
    _attach_power_snapshot_timing(data, started, timing, 1, idx is not None)
    _print_pm_summary(data)
    return data


def _normalise_bat_capacity(cap_kwh, fcc_kwh, dcb_count=1, specified_wh=None):
    """Liefert systemweite Batteriekapazitäten aus gemischten E3DC-BAT-Antworten."""
    cap = round(float(cap_kwh or 0.0), 2)
    fcc = round(float(fcc_kwh or 0.0), 2)
    packs = max(1, int(dcb_count or 1))
    source = "bat_capacity"
    specified_kwh = 0.0
    try:
        specified_kwh = round(float(specified_wh or 0.0) / 1000.0, 2)
    except Exception:
        specified_kwh = 0.0

    if packs > 1 and 0.1 < cap < 5.0:
        cap = round(cap * packs, 2)
        source = "pack_capacity_scaled"
    if packs > 1 and 0.1 < fcc < 5.0:
        fcc = round(fcc * packs, 2)

    if specified_kwh > 0.0 and cap > specified_kwh * 1.15:
        cap = round(specified_kwh * 0.9, 2)
        source = "specification_clamped"
    if specified_kwh > 0.0 and fcc > specified_kwh * 1.15:
        fcc = specified_kwh

    if specified_kwh > 0.0 and (cap <= 0.0 or cap < specified_kwh * 0.5):
        cap = round(specified_kwh * 0.9, 2)
        source = "specification_fallback"
    if specified_kwh > 0.0 and (fcc <= 0.0 or fcc < specified_kwh * 0.5):
        fcc = specified_kwh
    return cap, fcc, source, specified_kwh


def _normalise_bat_capacity_from_rscp(cap_raw, fcc_raw, dcb_count=1, specified_wh=None):
    """Normalisiert BAT_USABLE_CAPACITY/BAT_FCC aus E3DC-Schrankantworten.

    Neuere H20-/S10X-Systeme melden diese Tags in Ah; ältere Antworten wurden
    als 0,1-kWh-Packwerte beobachtet. Die Ah-Deutung hat Vorrang, wenn sie
    gegenüber BAT_SPECIFICATION plausibel ist; andernfalls greift der Altpfad.
    """
    packs = max(1, int(dcb_count or 1))
    specified_kwh = 0.0
    try:
        specified_kwh = round(float(specified_wh or 0.0) / 1000.0, 2)
    except Exception:
        specified_kwh = 0.0

    def _sf(value):
        try:
            value = float(value or 0.0)
            return value if math.isfinite(value) else 0.0
        except Exception:
            return 0.0

    def _plausible(value_kwh, raw_value, low=0.45, high=1.15):
        if value_kwh <= 0.1:
            return False
        if specified_kwh <= 0.1:
            return _sf(raw_value) >= 100.0
        return specified_kwh * low <= value_kwh <= specified_kwh * high

    nominal_voltage_v = 51.8
    cap_ah_kwh = _sf(cap_raw) * nominal_voltage_v / 1000.0
    fcc_ah_kwh = _sf(fcc_raw) * nominal_voltage_v / 1000.0
    if _plausible(cap_ah_kwh, cap_raw) or _plausible(fcc_ah_kwh, fcc_raw):
        cap = round(cap_ah_kwh, 2) if _plausible(cap_ah_kwh, cap_raw) else 0.0
        fcc = round(fcc_ah_kwh, 2) if _plausible(fcc_ah_kwh, fcc_raw) else 0.0
        if specified_kwh > 0.0 and (cap <= 0.0 or cap < specified_kwh * 0.45):
            cap = round(specified_kwh * 0.9, 2)
        if specified_kwh > 0.0 and (fcc <= 0.0 or fcc < specified_kwh * 0.45):
            fcc = specified_kwh
        return cap, fcc, "ah_capacity", specified_kwh

    return _normalise_bat_capacity(
        round(_sf(cap_raw) / 10.0, 2),
        round(_sf(fcc_raw) / 10.0, 2),
        packs,
        specified_wh,
    )


def _add_bat_total_fields(result):
    """Ergänzt explizite systemweite Kapazitätssummen, ohne Batterieschränke auszublenden."""
    usable = 0.0
    full = 0.0
    specified = 0.0
    dcb_count = 0
    sources = []
    active = 0
    for prefix in ("bat", "bat1", "bat2", "bat3"):
        cab_dcb = int(result.get(f"{prefix}_dcb_count") or 0)
        cab_usable = float(result.get(f"{prefix}_usable_kwh") or 0.0)
        cab_full = float(result.get(f"{prefix}_full_cap_kwh") or 0.0)
        cab_specified = float(result.get(f"{prefix}_specified_kwh") or 0.0)
        cab_v = float(result.get(f"{prefix}_v") or 0.0)
        if cab_dcb <= 0 and cab_usable <= 0.1 and cab_full <= 0.1 and cab_specified <= 0.1 and cab_v <= 5.0:
            continue
        active += 1
        dcb_count += max(0, cab_dcb)
        usable += max(0.0, cab_usable)
        full += max(0.0, cab_full)
        specified += max(0.0, cab_specified)
        source = str(result.get(f"{prefix}_capacity_source") or "").strip()
        if source:
            sources.append(f"{prefix}:{source}")

    if active <= 0:
        return result

    result["bat_total_cabinet_count"] = active
    if dcb_count > 0:
        result["bat_total_dcb_count"] = dcb_count
    if usable > 0.1:
        result["bat_total_usable_kwh"] = round(usable, 2)
    if full > 0.1:
        result["bat_total_full_cap_kwh"] = round(full, 2)
    if specified > 0.1:
        result["bat_total_specified_kwh"] = round(specified, 2)
    if sources:
        result["bat_total_capacity_source"] = "+".join(sources)
    return result


def get_bat(conn, cfg=None):
    """Batterie: Spannung, Strom, maximaler Ladestrom und Kapazität (bis 4 Schränke)."""
    print("  -> Batterie Spannung/Strom ...")
    result = {}
    for cab_idx, pfx in [(0, "bat"), (1, "bat1"), (2, "bat2"), (3, "bat3")]:
        resp = conn.request([_container(RscpTag.BAT_REQ_DATA, [
            _uint16(RscpTag.BAT_INDEX, cab_idx),
            _nil(RscpTag.BAT_REQ_RSOC),              # 0x03000001 -> liefert SOC
            _nil(RscpTag.BAT_REQ_MODULE_VOLTAGE),              # 0x03000002 -> liefert Spannung V
            _nil(RscpTag.BAT_REQ_CURRENT),         # 0x03000003 -> liefert Strom A
            _nil(RscpTag.BAT_REQ_MAX_CHARGE_CURRENT),
            _nil(RscpTag.BAT_REQ_DCB_COUNT),
            _nil(RscpTag.BAT_REQ_USABLE_CAPACITY),
            _nil(RscpTag.BAT_REQ_FCC),
            _nil(RscpTag.BAT_REQ_CHARGE_CYCLES),        # Ladezyklen
            _nil(RscpTag.BAT_REQ_EOD_VOLTAGE),          # Entladeschlussspannung
            _nil(RscpTag.BAT_REQ_SPECIFICATION),
        ])])
        bat_data = find_tag(resp, RscpTag.BAT_DATA)
        if bat_data and isinstance(bat_data.get('value'), list):
            bd = bat_data['value']
            # BAT_VOLTAGE = 0x03800002 (Spannung in V, korrekt!)
            # BAT_CURRENT = 0x03800003 (Strom in A, korrekt - war vorher 0x03800002!)
            # BAT_SOC_OWN = 0x03800001 (eigener SOC des Batterie-BMS in %)
            soc_own = round(float(find_tag_value(bd, RscpTag.BAT_RSOC) or 0), 1)
            v     = round(float(find_tag_value(bd, RscpTag.BAT_MODULE_VOLTAGE) or 0), 2)
            a     = round(float(find_tag_value(bd, RscpTag.BAT_CURRENT) or 0), 2)
            max_a = round(float(find_tag_value(bd, RscpTag.BAT_MAX_CHARGE_CURRENT) or 0), 1)
            dcb_count = int(find_tag_value(bd, RscpTag.BAT_DCB_COUNT) or 0)
            # BAT_USABLE_CAPACITY/BAT_FCC können je nach Firmware Ah oder
            # alte 0,1-kWh-Packwerte liefern; die Normalisierung prüft beides.
            cap_value = find_tag_value(bd, RscpTag.BAT_USABLE_CAPACITY)
            fcc_value = find_tag_value(bd, RscpTag.BAT_FCC)
            cap_raw = float(cap_value) if isinstance(cap_value, (int, float)) and not isinstance(cap_value, bool) else None
            fcc_raw = float(fcc_value) if isinstance(fcc_value, (int, float)) and not isinstance(fcc_value, bool) else None
            specified_wh = None
            bat_spec = find_tag(bd, RscpTag.BAT_SPECIFICATION)
            if bat_spec and isinstance(bat_spec.get('value'), list):
                specified_wh = find_tag_value(bat_spec['value'], RscpTag.BAT_SPECIFIED_CAPACITY)
            cap_kwh, fcc_kwh, cap_source, specified_kwh = _normalise_bat_capacity_from_rscp(
                cap_raw, fcc_raw, dcb_count, specified_wh
            )
            local_capacity = None
            try:
                candidate = float((cfg or {}).get("speichergroesse"))
                if 0.1 <= candidate <= 1000.0:
                    local_capacity = candidate
            except (TypeError, ValueError):
                pass
            telemetry_valid = any(value > 0.1 for value in (cap_kwh, fcc_kwh, specified_kwh))
            if not telemetry_valid and local_capacity is not None and cab_idx == 0:
                cap_kwh = local_capacity
                fcc_kwh = local_capacity
                cap_source = "validated_local_config_fallback"
            cycles = _iv(bd, RscpTag.BAT_CHARGE_CYCLES)
            result[f"{pfx}_soc_own"]      = soc_own      # BMS-eigener SOC
            result[f"{pfx}_v"]            = v
            result[f"{pfx}_a"]            = a
            result[f"{pfx}_max_charge_a"] = max_a
            result[f"{pfx}_dcb_count"]    = dcb_count
            result[f"{pfx}_usable_kwh"]   = cap_kwh
            result[f"{pfx}_full_cap_kwh"] = fcc_kwh
            result[f"{pfx}_capacity_source"] = cap_source
            result[f"{pfx}_capacity_valid"] = bool(telemetry_valid)
            if specified_kwh > 0:
                result[f"{pfx}_specified_kwh"] = specified_kwh
            result[f"{pfx}_charge_cycles"] = cycles
            if v > 0 or soc_own > 0:
                print(f"     Cabinet {cab_idx}: SOC={soc_own}%  {v}V / {a}A  "
                      f"Packs={dcb_count or '?'}  MaxLade={max_a}A  "
                      f"Kap={cap_kwh}kWh / FCC={fcc_kwh}kWh ({cap_source})")
        else:
            result[f"{pfx}_v"] = 0.0; result[f"{pfx}_a"] = 0.0
    _add_bat_total_fields(result)
    if result.get("bat_total_usable_kwh"):
        print(
            f"     Batterie gesamt: {result.get('bat_total_usable_kwh')}kWh nutzbar / "
            f"{result.get('bat_total_full_cap_kwh', 0)}kWh FCC "
            f"({result.get('bat_total_dcb_count', '?')} DCB)"
        )
    return result


def get_wb(conn, cfg):
    """Wallbox Phasen + Verbindungsstatus."""
    print("  -> Wallbox Phasen ...")
    resp = conn.request([_container(RscpTag.WB_REQ_DATA, [
        _uint16(RscpTag.WB_INDEX, 0),
        _nil(RscpTag.WB_REQ_PM_POWER_L1), _nil(RscpTag.WB_REQ_PM_POWER_L2), _nil(RscpTag.WB_REQ_PM_POWER_L3),
        _nil(RscpTag.WB_REQ_EXTERN_DATA_ALG),
    ])])
    wb_data = find_tag(resp, RscpTag.WB_DATA)
    result = {"wb_plugged": None, "wb_locked": None, "wb_charging": None,
               "wb_status_valid": False, "wb_status_source": "rscp_wb_extern_data_alg",
               "wb_status_reason": "missing", "wb_status_age_s": 0.0,
               "wb_mode": int(cfg.get("wbmode", "4"))}
    wd = wb_data["value"] if wb_data and isinstance(wb_data.get("value"), list) else []
    for phase, tag in enumerate(
        (RscpTag.WB_PM_POWER_L1, RscpTag.WB_PM_POWER_L2, RscpTag.WB_PM_POWER_L3), 1,
    ):
        value, source = _optional_float(wd, tag)
        result.update(_live_field(f"wb_p{phase}", round(value, 1) if value is not None else None, source))
    if wd:
        alg = find_tag(wd, RscpTag.WB_EXTERN_DATA_ALG)
        decoded = decode_wb_extern_data_alg(alg, age_s=0.0)
        result.update({
            "wb_plugged": decoded["plugged"],
            "wb_locked": decoded["plug_locked"],
            "wb_charging": decoded["charging"],
            "wb_status_valid": decoded["valid"],
            "wb_status_source": decoded["source"],
            "wb_status_reason": decoded["reason"],
            "wb_status_age_s": decoded["age_s"],
        })
    print(f"     L1={result['wb_p1']}W  L2={result['wb_p2']}W  L3={result['wb_p3']}W  Gesteckt={result['wb_plugged']}  Verriegelt={result['wb_locked']}  Lädt={result['wb_charging']}")
    return result


def get_system_info(conn):
    """Seriennummer, SW-Version und statische AC-Nennleistung (GET)."""
    print("  -> System-Info ...")
    resp = conn.request([
        _nil(RscpTag.INFO_REQ_SERIAL_NUMBER),
        _nil(RscpTag.INFO_REQ_SW_RELEASE),
        _nil(RscpTag.EMS_REQ_GET_SYS_SPECS),
    ])
    sn  = find_tag_value(resp, RscpTag.INFO_SERIAL_NUMBER) or "N/A"
    rel = find_tag_value(resp, RscpTag.INFO_SW_RELEASE)    or "N/A"
    print(f"     Seriennummer={sn}  SW={rel}")
    specs = find_tag(resp, RscpTag.EMS_GET_SYS_SPECS)
    nominal = None
    for item in specs.get("value", []) if isinstance(specs, dict) and isinstance(specs.get("value"), list) else []:
        if not isinstance(item, dict) or item.get("tag") != RscpTag.EMS_SYS_SPEC:
            continue
        values = item.get("value")
        if isinstance(values, list) and find_tag_value(values, RscpTag.EMS_SYS_SPEC_NAME) == "maxAcPower":
            watts, valid = _typed_int_tag(values, RscpTag.EMS_SYS_SPEC_VALUE_INT)
            if valid and watts > 0:
                nominal = watts
    limits = {}
    observed_at = time.time()
    for name, key in (
        ("maxChargePower", "device_max_charge_power_w"),
        ("maxDischargePower", "device_max_discharge_power_w"),
        ("recommendedMinChargeLimit", "device_recommended_min_charge_power_w"),
        ("recommendedMinDischargeLimit", "device_recommended_min_discharge_power_w"),
    ):
        watts = None
        for item in specs.get("value", []) if isinstance(specs, dict) and specs.get("type") == RscpType.Container and isinstance(specs.get("value"), list) else []:
            if not isinstance(item, dict) or item.get("tag") != RscpTag.EMS_SYS_SPEC or item.get("type") != RscpType.Container:
                continue
            values = item.get("value")
            if isinstance(values, list) and find_tag_value(values, RscpTag.EMS_SYS_SPEC_NAME) == name:
                value, valid = _typed_int_tag(values, RscpTag.EMS_SYS_SPEC_VALUE_INT)
                value_item = find_tag(values, RscpTag.EMS_SYS_SPEC_VALUE_INT)
                integer_types = (RscpType.Char8, RscpType.UChar8, RscpType.Int16, RscpType.Uint16,
                                 RscpType.Int32, RscpType.Uint32, RscpType.Int64, RscpType.Uint64)
                minimum_w = 300 if key.startswith("device_max_") else 1
                if valid and value_item.get("type") in integer_types and value >= minimum_w:
                    watts = value
        limits.update({key: watts, key + "_valid": watts is not None,
                       key + "_source": "rscp_sys_specs_" + name if watts is not None else "rscp_missing_or_invalid",
                       key + "_observed_at_s": observed_at if watts is not None else None})
    # Eigener Name: Nennleistung ist weder ein aktives Leistungslimit noch DC-Max.
    return {**limits, "serial_number": sn, "sw_release": rel,
            "e3dc_ac_nominal_power_w": nominal,
            "e3dc_ac_nominal_power_valid": nominal is not None,
            "e3dc_ac_nominal_power_source": "rscp_sys_specs_maxAcPower" if nominal is not None else "rscp_missing_or_invalid",
            "e3dc_ac_nominal_observed_at_s": time.time()}


# ---------------------------------------------------------------------------
# kWh - Retter (Tracking von Wechselrichter- und Abregelungsverlust-Rettungen)
# ---------------------------------------------------------------------------

class KwhRetterState:
    FILE_PATH = "/var/www/html/data/kwh_retter.json"

    def __init__(self, file_path=None, heartbeat_s=120.0, monotonic_fn=None, date_fn=None):
        self.total_derating_wsec = 0.0
        self.total_inverter_wsec = 0.0
        self.today_derating_wsec = 0.0
        self.today_inverter_wsec = 0.0
        import datetime
        self.file_path = str(file_path or self.FILE_PATH)
        self.heartbeat_s = max(60.0, min(300.0, float(heartbeat_s or 120.0)))
        self._monotonic = monotonic_fn or time.monotonic
        self._date = date_fn or (lambda: datetime.datetime.now().strftime("%Y-%m-%d"))
        self.current_date = self._date()
        self.start_date = self.current_date
        self.last_ts = 0.0
        self.last_persist_ts = self._monotonic()
        self._dirty = False
        self.load()

    def load(self):
        import os, json
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, 'r') as f:
                    d = json.load(f)
                    self.total_derating_wsec = d.get('total_derating_wsec', 0.0)
                    self.total_inverter_wsec = d.get('total_inverter_wsec', 0.0)
                    self.today_derating_wsec = d.get('today_derating_wsec', 0.0)
                    self.today_inverter_wsec = d.get('today_inverter_wsec', 0.0)
                    self.current_date = d.get('current_date', self.current_date)
                    self.start_date = d.get('start_date', self.current_date)
            except: pass

    def save(self):
        import os, json
        tmp = f"{self.file_path}.tmp.{os.getpid()}"
        try:
            parent = os.path.dirname(self.file_path)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(tmp, 'w') as f:
                json.dump({
                    "total_derating_wsec": self.total_derating_wsec,
                    "total_inverter_wsec": self.total_inverter_wsec,
                    "today_derating_wsec": self.today_derating_wsec,
                    "today_inverter_wsec": self.today_inverter_wsec,
                    "current_date": self.current_date,
                    "start_date": self.start_date
                }, f)
            os.replace(tmp, self.file_path)
            try:
                os.chmod(self.file_path, 0o664)
            except OSError:
                pass
            self.last_persist_ts = self._monotonic()
            self._dirty = False
            return True
        except Exception:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except Exception:
                pass
            return False

    def flush(self):
        """Schreibt ausschließlich noch nicht gesicherte Zählerfortschritte."""

        if not self._dirty:
            return False
        return self.save()

    @staticmethod
    def split_saved_power(pv_power, derate_limit_w, inverter_limit_w):
        """
        Teilt die PV-Leistung oberhalb der Anlagenlimits in disjunkte Anteile.

        - Abregelung: Bereich oberhalb der Einspeise-/Derate-Grenze.
        - AC-Limit: Bereich oberhalb einer vom E3DC gemeldeten WR-Grenze.

        Beide Werte dürfen sich nicht überlappen, sonst zählt der Gesamtwert
        die gleiche Energie doppelt. Ein AC-Limit von 0 bedeutet "unbekannt"
        und wird deshalb nicht geraten.
        """
        try:
            pv = max(0.0, float(pv_power or 0))
            derate = max(0.0, float(derate_limit_w or 0))
            inverter = max(0.0, float(inverter_limit_w or 0))
        except (TypeError, ValueError):
            return 0.0, 0.0

        derating_w = 0.0
        inverter_w = 0.0

        if inverter > 0 and pv > inverter:
            inverter_w = pv - inverter

        if derate > 0 and pv > derate:
            if inverter > derate:
                derating_w = max(0.0, min(pv, inverter) - derate)
            elif inverter > 0:
                derating_w = 0.0
            else:
                derating_w = pv - derate

        return derating_w, inverter_w

    def add_sample(self, pv_power, derate_limit_w, inverter_limit_w):
        now_ts = self._monotonic()
        today = self._date()
        date_changed = today != self.current_date
        if date_changed:
            self.today_derating_wsec = 0.0
            self.today_inverter_wsec = 0.0
            self.current_date = today
            self._dirty = True

        if self.last_ts == 0:
            self.last_ts = now_ts
            if date_changed:
                self.save()
            return

        dt_sec = now_ts - self.last_ts
        self.last_ts = now_ts
        if dt_sec > 300 or dt_sec <= 0:
            if date_changed:
                self.save()
            return

        derating_w, inverter_w = self.split_saved_power(pv_power, derate_limit_w, inverter_limit_w)
        if derating_w > 0:
            self.today_derating_wsec += derating_w * dt_sec
            self.total_derating_wsec += derating_w * dt_sec
            self._dirty = True
        if inverter_w > 0:
            self.today_inverter_wsec += inverter_w * dt_sec
            self.total_inverter_wsec += inverter_w * dt_sec
            self._dirty = True

        if date_changed or (
            self._dirty
            and (
                now_ts < self.last_persist_ts
                or now_ts - self.last_persist_ts >= self.heartbeat_s
            )
        ):
            self.save()

    def get_stats(self):
        return {
            "saved_derating_today_kwh": round(self.today_derating_wsec / 3600000.0, 3),
            "saved_inverter_today_kwh": round(self.today_inverter_wsec / 3600000.0, 3),
            "saved_derating_total_kwh": round(self.total_derating_wsec / 3600000.0, 3),
            "saved_inverter_total_kwh": round(self.total_inverter_wsec / 3600000.0, 3),
            "retter_start_date": self.start_date
        }




def _finite_float(value, default=0.0):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return float(default)
    if not math.isfinite(result):
        return float(default)
    return result


def _finite_optional_float(value):
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(result):
        return None
    return result


def _rscp_error_class(errors):
    if not errors:
        return ""
    text = " | ".join(str(item) for item in errors if str(item or "").strip()).lower()
    if not text:
        return ""
    if (
        "errno 113" in text
        or "no route to host" in text
        or "errno 101" in text
        or "network is unreachable" in text
    ):
        return "rscp_network_unreachable"
    if "connection refused" in text or "errno 111" in text:
        return "rscp_connection_refused"
    if "timed out" in text or "timeout" in text:
        return "rscp_timeout"
    return "rscp_partial_errors"


def _cfg_lookup(cfg, key, default):
    if not isinstance(cfg, dict):
        return default
    return cfg.get(str(key).lower(), cfg.get(str(key), default))


def _cfg_number(cfg, key, default):
    return _finite_float(_cfg_lookup(cfg, key, default), default)


# Längere Lücke zwischen zwei Proben beendet die durchgehende Abweichung.
GRID_PM_CONTINUITY_MAX_GAP_S = 30.0


def _grid_pm_delta_status(delta_w, cfg=None, *, state_path=None, now_s=None):
    """Diagnose der Abweichung mit durchgehender Dauer für die Anzeige."""
    threshold = max(0.0, _cfg_number(cfg, "live_grid_pm_delta_soft_threshold_w", 250.0))
    now = _finite_float(now_s if now_s is not None else time.time(), time.time())
    high = abs(float(delta_w)) > threshold
    high_since = None
    if state_path:
        state = _read_json_file(state_path)
        previous_ts = _finite_optional_float(state.get("ts")) if isinstance(state, dict) else None
        if (high and previous_ts is not None
                and 0.0 <= now - previous_ts <= GRID_PM_CONTINUITY_MAX_GAP_S):
            high_since = _finite_optional_float(state.get("high_since_ts"))
    if high and (high_since is None or high_since > now):
        high_since = now
    status = {"diagnostic_high": high, "soft_threshold_w": int(round(threshold)),
        "high_for_s": int(round(max(0.0, now - high_since))) if high else 0}
    if state_path:
        try:
            _atomic_write_json(state_path, {
                "schema_version": "live_grid_pm_delta_state_v1",
                "ts": int(round(now)), "high_since_ts": high_since if high else None,
                "latest": {"delta_w": int(round(delta_w)),
                    "delta_abs_w": int(round(abs(delta_w))), "diagnostic_high": high},
                "config": {"soft_threshold_w": status["soft_threshold_w"]},
            })
        except Exception as exc:
            status["state_write_error"] = str(exc)
    return status


def apply_power_plausibility(clean, errors=None, cfg=None, *, grid_pm_state_path=None, now_s=None):
    """Einzelwerte und Probenfehler getrennt halten; Kreuzprüfungen sind Hinweise."""
    if not isinstance(clean, dict):
        return clean
    errors = list(errors or [])
    values = {}
    for key in ("PV_Power", "Grid_Power", "Battery_Power", "Home_Power", "Wallbox_Power"):
        value = _finite_optional_float(clean.get(key))
        valid = value is not None and clean.get(key + "_Valid", True) is True
        values[key] = value if valid else None
        clean[key] = values[key]
        clean[key + "_Valid"] = valid
        clean.setdefault(key + "_Source", "rscp" if valid else "rscp_missing_or_invalid")
        clean[key + "_Raw"] = values[key]
    pv, grid, bat, home, wb = (values[key] for key in
        ("PV_Power", "Grid_Power", "Battery_Power", "Home_Power", "Wallbox_Power"))
    heater = _finite_optional_float(clean.get("heizstab_power"))
    balance = (max(0.0, pv + grid - bat - abs(wb) - max(0.0, heater))
        if all(v is not None for v in (pv, grid, bat, wb, heater)) else None)
    delta = home - balance if home is not None and balance is not None else None
    clean["Home_Power_Balance"] = _power_round(balance) if balance is not None else None
    clean["Home_Power_Delta"] = _power_round(delta) if delta is not None else None
    diagnostic = []
    if home is not None and home <= 1 and balance is not None and balance >= 300:
        diagnostic.append("home_zero_but_balance_nonzero")
    if home is not None and home < -100:
        clean.update(Home_Power=None, Home_Power_Valid=False, Home_Power_Source="invalid_negative_home")
        diagnostic.append("home_negative")
    clean["Home_Power_Independent"] = True
    if pv is not None and pv <= 50 and any(
            (_finite_optional_float(clean.get("dc%d_v" % i)) or 0) > 150 for i in range(4)):
        diagnostic.append("pv_zero_at_string_voltage")
    pm = _finite_optional_float(clean.get("grid_pm_sum_w"))
    pm_available = pm is not None and clean.get("grid_pm_available", True) is True
    clean["Grid_PM_Available"] = pm_available
    pm_delta = grid - pm if grid is not None and pm_available else None
    clean["Grid_PM_Delta"] = _power_round(pm_delta) if pm_delta is not None else None
    clean["Grid_PM_Delta_Abs"] = _power_round(abs(pm_delta)) if pm_delta is not None else None
    status = (_grid_pm_delta_status(pm_delta, cfg,
        state_path=grid_pm_state_path if grid_pm_state_path is not None else LIVE_GRID_PM_DELTA_STATE_PATH,
        now_s=now_s if now_s is not None else clean.get("_ts")) if pm_delta is not None else
        {"diagnostic_high": False, "soft_threshold_w": int(round(_cfg_number(cfg, "live_grid_pm_delta_soft_threshold_w", 250)))})
    clean["Grid_PM_Delta_Status"] = status
    if status["diagnostic_high"]:
        diagnostic.append("grid_pm_delta_high")
    # Abschnittspräfixe stammen aus beiden Akquisepfaden. Unpräfixierte
    # Fehler entstehen im äußeren Verbindungsfehlerpfad.
    diagnostic_sections = ("PVI DC/AC:", "Batterie:", "Wallbox:", "Wärmepumpe (E3DC PM):",
        "EMS Anlagendata:", "Hausabsicherung:", "DB-History (kWh):", "System-Info:", "PM-Rollen:")
    control_errors = [error for error in errors if not str(error).startswith(diagnostic_sections)]
    error_class = _rscp_error_class(control_errors)
    reasons = [error_class] if error_class else []
    for error in errors:
        hint = _rscp_error_class([error])
        if hint:
            diagnostic.append(hint)
    core = (pv, grid, bat, home)
    complete = all(value is not None for value in core)
    zero = complete and all(abs(value) <= 1 for value in core)
    if zero and control_errors:
        reasons.append("all_core_powers_zero_with_errors")
    diagnostic = sorted(set(diagnostic + reasons))
    clean["RSCP_Glitch_Reasons"] = sorted(set(reasons))
    clean["RSCP_Diagnostic_Reasons"] = diagnostic
    clean["RSCP_Sample_Valid"] = not reasons
    clean["RSCP_Diagnostic_Only"] = bool(diagnostic and not reasons)
    clean["Power_Plausibility"] = {
        "home_source": clean["Home_Power_Source"], "home_valid": clean["Home_Power_Valid"],
        "home_independent": True, "home_balance_w": clean["Home_Power_Balance"],
        "home_delta_w": clean["Home_Power_Delta"], "grid_valid": clean["Grid_Power_Valid"],
        "grid_pm_available": pm_available, "grid_pm_delta_w": clean["Grid_PM_Delta"],
        "grid_pm_delta_abs_w": clean["Grid_PM_Delta_Abs"], "grid_pm_delta_status": status,
        "grid_pm_delta_diagnostic": status["diagnostic_high"],
        "grid_pm_sum_w": pm, "grid_pm_index": clean.get("grid_pm_index"),
        "grid_pm_source": clean.get("grid_pm_source"), "rscp_error_class": error_class or None,
        "rscp_core_values_complete": complete, "rscp_core_values_zero": bool(zero),
        "grid_phase_w": [clean.get("grid_p%d" % i) for i in (1, 2, 3)],
        "power_snapshot_source": clean.get("power_snapshot_source"),
        "sample_valid": not reasons, "reasons": clean["RSCP_Glitch_Reasons"],
        "effective_reasons": clean["RSCP_Glitch_Reasons"],
        "diagnostic_reasons": diagnostic, "diagnostic_only": clean["RSCP_Diagnostic_Only"],
    }
    return clean


def _cfg_float(cfg, key, default):
    if not isinstance(cfg, dict):
        return float(default)
    return _finite_float(cfg.get(str(key).lower(), cfg.get(str(key), default)), default)


def _power_round(value):
    number = _finite_float(value, 0.0)
    if abs(number - round(number)) < 0.001:
        return int(round(number))
    return round(number, 3)


def apply_grid_power_filtered(
    clean,
    cfg=None,
    *,
    state_path=LIVE_GRID_POWER_FILTER_STATE_PATH,
    now_s=None,
    previous_state=None,
):
    """Erzeuge ein gedämpftes Netzpunkt-Signal für langsame Budgetentscheidungen."""
    if not isinstance(clean, dict):
        return clean
    cfg = cfg or {}
    now = float(now_s) if now_s is not None else _finite_float(clean.get("_ts"), time.time())
    alpha = max(
        0.001,
        min(1.0, _cfg_float(cfg, "live_grid_power_filter_alpha", LIVE_GRID_POWER_FILTER_ALPHA)),
    )
    max_age_s = max(5.0, _cfg_float(cfg, "live_grid_power_filter_state_max_age_s", 120.0))
    raw = _finite_optional_float(clean.get("Grid_Power"))
    if raw is None or clean.get("Grid_Power_Valid", True) is not True:
        clean.update(Grid_Power_Filtered=None, Grid_Power_Filtered_Valid=False,
            Grid_Power_Filter={"status": "invalid_signal", "sample_valid": False,
                "raw_w": None, "filtered_w": None})
        return clean
    sample_valid = bool(clean.get("RSCP_Sample_Valid", True) and clean.get("Grid_Power_Valid", True))

    previous = previous_state if previous_state is not None else (_read_json_file(state_path) if state_path else None)
    previous_ts = _finite_float((previous or {}).get("ts"), 0.0) if isinstance(previous, dict) else 0.0
    previous_filtered = _finite_optional_float((previous or {}).get("filtered_w")) if isinstance(previous, dict) else None
    previous_age_s = max(0.0, now - previous_ts) if previous_ts > 0.0 else None
    previous_stale = previous_age_s is None or previous_age_s > max_age_s

    if sample_valid and previous_filtered is not None and not previous_stale:
        filtered = alpha * raw + (1.0 - alpha) * float(previous_filtered)
        status = "filtered"
    elif sample_valid:
        filtered = raw
        status = "reset"
    elif previous_filtered is not None and not previous_stale:
        filtered = float(previous_filtered)
        status = "invalid_sample_hold"
    else:
        filtered = raw
        status = "invalid_sample_raw"

    clean["Grid_Power_Filtered"] = _power_round(filtered)
    clean["Grid_Power_Filtered_Valid"] = bool(sample_valid or (previous_filtered is not None and not previous_stale))
    clean["Grid_Power_Filter"] = {
        "schema_version": "grid_power_filter_v1",
        "status": status,
        "raw_w": _power_round(raw),
        "filtered_w": _power_round(filtered),
        "alpha": round(alpha, 3),
        "previous_age_s": _power_round(previous_age_s) if previous_age_s is not None else None,
        "previous_stale": bool(previous_stale),
        "sample_valid": bool(sample_valid),
        "source": "ewma_30s",
    }

    if state_path and sample_valid:
        try:
            _atomic_write_json(state_path, {
                "schema_version": "grid_power_filter_state_v1",
                "ts": int(round(now)),
                "raw_w": _power_round(raw),
                "filtered_w": _power_round(filtered),
                "alpha": round(alpha, 6),
            })
        except Exception as exc:
            clean["Grid_Power_Filter"]["state_write_error"] = str(exc)
    return clean


def apply_power_decision_stability(
    clean,
    cfg=None,
    *,
    state_path=LIVE_DECISION_STABILITY_PATH,
    now_s=None,
    previous_state=None,
):
    """Exportiert diagnostische EWMA-/Totbandwerte, ohne Live-Rohwerte zu verändern."""
    if not isinstance(clean, dict):
        return clean
    cfg = cfg or {}
    now = float(now_s) if now_s is not None else _finite_float(clean.get("_ts"), time.time())
    alpha = max(0.05, min(1.0, _cfg_float(cfg, "live_power_decision_ewma_alpha", 0.35)))
    deadband_w = max(0.0, _cfg_float(cfg, "live_power_decision_deadband_w", 120.0))
    max_age_s = max(5.0, _cfg_float(cfg, "live_power_decision_state_max_age_s", 90.0))
    sample_valid = bool(clean.get("RSCP_Sample_Valid", True))

    previous = previous_state if previous_state is not None else (_read_json_file(state_path) if state_path else None)
    previous_ts = _finite_float((previous or {}).get("ts"), 0.0) if isinstance(previous, dict) else 0.0
    previous_age_s = max(0.0, now - previous_ts) if previous_ts > 0.0 else None
    previous_stale = previous_age_s is None or previous_age_s > max_age_s
    previous_signals = (previous or {}).get("signals") if isinstance(previous, dict) else {}
    if not isinstance(previous_signals, dict):
        previous_signals = {}

    signals = {}
    state_signals = {}
    any_reset = False
    any_deadband_hold = False
    any_invalid_hold = False

    for signal in POWER_DECISION_SIGNALS:
        raw = _finite_optional_float(clean.get(signal))
        if raw is None or clean.get(signal + "_Valid", True) is not True:
            clean[signal + "_EWMA"] = None
            clean[signal + "_Decision"] = None
            clean[signal + "_Decision_Valid"] = False
            signals[signal] = {"raw_w": None, "ewma_w": None, "decision_w": None, "valid": False}
            continue
        previous_signal = previous_signals.get(signal) if isinstance(previous_signals.get(signal), dict) else {}
        has_previous_signal = bool(previous_signal) and not previous_stale
        prev_ewma = _finite_float(previous_signal.get("ewma_w"), raw)
        prev_decision = _finite_float(previous_signal.get("decision_w"), raw)

        reset = bool(not has_previous_signal)
        held_by_deadband = False
        held_previous_invalid = False

        if sample_valid and has_previous_signal:
            ewma = alpha * raw + (1.0 - alpha) * prev_ewma
            if abs(ewma - prev_decision) < deadband_w:
                decision = prev_decision
                held_by_deadband = True
                any_deadband_hold = True
            else:
                decision = ewma
        elif sample_valid:
            ewma = raw
            decision = raw
            any_reset = True
        elif has_previous_signal:
            ewma = prev_ewma
            decision = prev_decision
            held_previous_invalid = True
            any_invalid_hold = True
        else:
            ewma = raw
            decision = raw
            reset = True
            any_reset = True

        clean[f"{signal}_EWMA"] = _power_round(ewma)
        clean[f"{signal}_Decision"] = _power_round(decision)
        clean[f"{signal}_Decision_Valid"] = bool(sample_valid)

        signals[signal] = {
            "raw_w": _power_round(raw),
            "ewma_w": _power_round(ewma),
            "decision_w": _power_round(decision),
            "previous_decision_w": _power_round(prev_decision) if has_previous_signal else None,
            "reset": bool(reset),
            "held_by_deadband": bool(held_by_deadband),
            "held_previous_invalid": bool(held_previous_invalid),
            "valid": bool(sample_valid),
        }
        state_signals[signal] = {
            "raw_w": _power_round(raw),
            "ewma_w": _power_round(ewma),
            "decision_w": _power_round(decision),
            "valid": bool(sample_valid),
        }

    if not sample_valid and any_invalid_hold:
        status = "invalid_sample_hold"
    elif not sample_valid:
        status = "invalid_sample_raw"
    elif any_reset:
        status = "reset"
    elif any_deadband_hold:
        status = "valid_deadband_hold"
    else:
        status = "valid"

    clean["Power_Decision_Usable"] = bool(sample_valid)
    clean["Power_Decision_Stability"] = {
        "schema_version": "power_decision_stability_v1",
        "status": status,
        "diagnostic_only": True,
        "usable_for_budget": bool(sample_valid),
        "hard_stop_bypass": True,
        "raw_values_preserved": True,
        "sample_valid": bool(sample_valid),
        "alpha": round(alpha, 3),
        "deadband_w": _power_round(deadband_w),
        "max_age_s": _power_round(max_age_s),
        "previous_age_s": _power_round(previous_age_s) if previous_age_s is not None else None,
        "previous_stale": bool(previous_stale),
        "signals": signals,
    }

    if state_path and sample_valid and state_signals:
        try:
            _atomic_write_json(state_path, {
                "schema_version": "power_decision_stability_state_v1",
                "ts": int(round(now)),
                "signals": state_signals,
            })
        except Exception as exc:
            clean["Power_Decision_Stability"]["state_write_error"] = str(exc)

    return clean


def _round_or_none(value, digits=3):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    if abs(number - round(number)) < 0.001:
        return int(round(number))
    return round(number, digits)


def build_live_frame(data, errors, cfg, *, now_s, elapsed_s=0.0,
        acquisition=None, grid_state=None, decision_state=None):
    """Erzeugt einen JSON-Rahmen ausschließlich aus übergebenen Daten."""
    clean = {key: value for key, value in data.items() if not key.startswith("_")}
    clean.setdefault("E3DC_PV_Power", None)
    clean.setdefault("E3DC_PV_Power_Valid", False)
    clean.setdefault("E3DC_PV_Power_Source", "rscp_section_unavailable")
    clean.setdefault("E3DC_PV_Power_Observed_At_S", None)
    clean.setdefault("Ext_PV_Power", None)
    clean.setdefault("Ext_PV_Power_Valid", False)
    clean.setdefault("Ext_PV_Power_Source", "rscp_section_unavailable")
    clean.setdefault("Ext_PV_Power_Observed_At_S", None)
    # Auch ein ganz ausgefallener PVI-Abschnitt veröffentlicht unbekannt explizit.
    clean.setdefault("pvi_dc_observed_at_s", None)
    clean.setdefault("pvi_dc_observed_at_s_valid", False)
    clean.setdefault("pvi_dc_observed_at_s_source", "rscp_pvi_dc_section_unavailable")
    clean.setdefault("pvi_dc_max_string_count", None)
    clean.setdefault("pvi_dc_max_string_count_source", "rscp_pvi_dc_max_string_count_missing_or_invalid")
    clean.setdefault("pvi_ac_max_phase_count", None)
    clean.setdefault("pvi_ac_max_phase_count_valid", False)
    clean.setdefault("pvi_ac_max_phase_count_source", "rscp_pvi_ac_max_phase_count_missing_or_invalid")
    # Der Dienst veröffentlicht auch bei ausgefallener Akquise den EMS-Vertrag.
    # Ein separat gebauter Leistungsrahmen enthält nur seine eigenen Messfelder.
    if acquisition is not None or any(str(error).startswith("EMS Anlagendata:") for error in errors):
        for key in (
            *(field[0] for field in _EMS_LIVE_NUMBER_FIELDS),
            *(field[0] for field in _EMS_LIVE_SETTINGS_FIELDS),
            "power_limits_active", "ep_reserve_raw_pct",
        ):
            for field, value in _live_field(key, None, "rscp_section_unavailable").items():
                clean.setdefault(field, value)
        clean.setdefault("ems_power_settings_read", False)
        clean.setdefault("ems_power_settings_valid", False)
    clean.update(_source="python_rscp", _elapsed=round(elapsed_s, 3), RSCP_Acquisition=acquisition)
    if errors:
        clean["_errors"] = list(errors)
    clean = apply_power_plausibility(clean, errors, cfg, now_s=now_s)

    timing = data.get(POWER_SNAPSHOT_TIMING_KEY)
    observed_at_s = timing.get("observed_at_s") if isinstance(timing, dict) else None
    measured_s = None if isinstance(observed_at_s, bool) else _finite_optional_float(observed_at_s)
    ems_measured = any(clean.get(field + "_Valid") is True for field, _ in _EMS_LIVE_POWER_FIELDS)
    pm_measured = any(_plausibility_number(clean.get(field)) is not None
                      for field in ("grid_p1", "grid_p2", "grid_p3"))
    if not clean["RSCP_Sample_Valid"] or any(str(error).startswith("Power Snapshot:") for error in errors):
        measurement_source = "rscp_power_snapshot_failed"
    elif not (ems_measured or pm_measured):
        measurement_source = "rscp_power_measurement_unavailable"
    elif measured_s is None or measured_s < 1:
        measurement_source = "rscp_measurement_time_unavailable"
    else:
        measurement_source = "rscp_power_snapshot"
    measurement_valid = measurement_source == "rscp_power_snapshot"
    clean.update(_ts=int(measured_s) if measurement_valid else None,
        _ts_valid=measurement_valid, _ts_source=measurement_source)
    clean = apply_grid_power_filtered(clean, cfg, state_path=None, now_s=now_s,
        previous_state=grid_state)
    clean = apply_power_decision_stability(clean, cfg, state_path=None, now_s=now_s,
        previous_state=decision_state)
    return sanitize_for_json(clean)


def compact_live_plausibility_frame(clean):
    """Liefert einen kompakten forensischen Rahmen für die Live-Daten-Plausibilitätsdiagnose."""
    if not isinstance(clean, dict):
        return {}
    plausibility = clean.get("Power_Plausibility") if isinstance(clean.get("Power_Plausibility"), dict) else {}
    effective_reasons = clean.get("RSCP_Glitch_Reasons", plausibility.get("effective_reasons", plausibility.get("reasons", [])))
    reasons = clean.get("RSCP_Diagnostic_Reasons", plausibility.get("diagnostic_reasons", effective_reasons))
    if not isinstance(effective_reasons, list):
        effective_reasons = [str(effective_reasons)]
    if not isinstance(reasons, list):
        reasons = [str(reasons)]
    measured_s = _plausibility_number(clean.get("_ts", clean.get("ts")), 0)
    has_measurement_time = (measured_s is not None and measured_s > 0
                            and clean.get("_ts_valid", True) is True)
    ts = measured_s if has_measurement_time else None
    valid = has_measurement_time and bool(clean.get("RSCP_Sample_Valid", plausibility.get("sample_valid", True)))
    diagnostic_only = bool(valid and reasons)
    try:
        iso_ts = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(float(ts))) if ts else None
    except Exception:
        iso_ts = None
    return {
        "ts": ts,
        "iso_ts": iso_ts,
        "valid": valid,
        "reasons": reasons,
        "effective_reasons": effective_reasons,
        "diagnostic_only": diagnostic_only,
        "source": clean.get("_source"),
        "elapsed_s": _round_or_none(clean.get("_elapsed")),
        "power_snapshot_source": clean.get("power_snapshot_source", plausibility.get("power_snapshot_source")),
        "grid_w": _round_or_none(clean.get("Grid_Power")),
        "grid_power_valid": bool(clean.get("Grid_Power_Valid", plausibility.get("grid_valid", True))),
        "grid_power_diagnostic_valid": bool(clean.get("Grid_Power_Diagnostic_Valid", plausibility.get("grid_diagnostic_valid", True))),
        "grid_pm_sum_w": _round_or_none(clean.get("grid_pm_sum_w", plausibility.get("grid_pm_sum_w"))),
        "grid_pm_delta_w": _round_or_none(clean.get("Grid_PM_Delta", plausibility.get("grid_pm_delta_w"))),
        "grid_pm_delta_abs_w": _round_or_none(clean.get("Grid_PM_Delta_Abs", plausibility.get("grid_pm_delta_abs_w"))),
        "grid_pm_delta_status": clean.get("Grid_PM_Delta_Status", plausibility.get("grid_pm_delta_status")),
        "grid_pm_available": clean.get("Grid_PM_Available", plausibility.get("grid_pm_available")),
        "grid_pm_index": clean.get("grid_pm_index", plausibility.get("grid_pm_index")),
        "grid_pm_source": clean.get("grid_pm_source", plausibility.get("grid_pm_source")),
        "grid_phase_w": [
            _round_or_none(clean.get("grid_p1")),
            _round_or_none(clean.get("grid_p2")),
            _round_or_none(clean.get("grid_p3")),
        ],
        "pv_w": _round_or_none(clean.get("PV_Power")),
        "battery_w": _round_or_none(clean.get("Battery_Power")),
        "home_w": _round_or_none(clean.get("Home_Power")),
        "home_balance_w": _round_or_none(clean.get("Home_Power_Balance", plausibility.get("home_balance_w"))),
        "home_delta_w": _round_or_none(clean.get("Home_Power_Delta", plausibility.get("home_delta_w"))),
        "home_source": clean.get("Home_Power_Source", plausibility.get("home_source")),
        "wallbox_w": _round_or_none(clean.get("Wallbox_Power")),
        "heizstab_w": _round_or_none(clean.get("heizstab_power")),
        "soc": _round_or_none(clean.get("SOC")),
        "errors": clean.get("_errors", []),
    }


# ---------------------------------------------------------------------------
# Zusatzdiagnose für das Glitch-Log (nur lesend, regelungsneutral)
# ---------------------------------------------------------------------------

_PLAUSIBILITY_EXT_REASON_CODES = frozenset({
    "disabled", "unknown_type", "invalid_ip", "invalid_port", "invalid_unit_id", "invalid_poll_s", "no_sample_yet",
})
_PLAUSIBILITY_E3DC_WB_REASON_CODES = frozenset({"missing", "stale", "wrong_type", "wrong_length"})
_PLAUSIBILITY_WB_PHASE_KEYS = ("phase_power_l1_w", "phase_power_l2_w", "phase_power_l3_w")
# Rücklesung der Box (openWB Pro bzw. openWB-Serie).
_PLAUSIBILITY_WB_OFFER_READBACK_KEYS = ("offered_current_raw", "evse_current")
# Vom Wallbox-Manager geführtes Angebot je Treibervertrag.
_PLAUSIBILITY_WB_SESSION_OFFER_KEYS = (
    "openwb_pro_session_offered_amp",
    "openwb_secondary_session_offered_amp",
    "goe_session_offered_amp",
    "e3dc_session_offered_amp",
)


def _plausibility_number(value, digits=1):
    """Endliche Zahl gerundet, sonst None; Wahrheitswerte zählen nicht als Messwert."""
    if isinstance(value, bool):
        return None
    number = _finite_optional_float(value)
    return round(number, digits) if number is not None else None


def _plausibility_flag(value):
    return value if isinstance(value, bool) else None


def _plausibility_offset_s(observed_at_s, snapshot_at_s):
    if observed_at_s is None or snapshot_at_s is None:
        return None
    return round(observed_at_s - snapshot_at_s, 3)


# Nicht vorhandene oder nicht konfigurierte Quellen stehen nur mit ihrem Grund im Log;
# sonst sind fehlende Werte null, nie 0. "reason" ist immer gesetzt ("ok" = gültig).
def _plausibility_acquisition_diag(timing):
    if not timing:
        return {"reason": "unavailable"}
    request_s = _plausibility_number(timing.get("request_s"), 4)
    attempts = _plausibility_number(timing.get("joint_attempts"), 0)
    return {
        "request_s": request_s,
        "total_s": _plausibility_number(timing.get("total_s"), 4),
        "joint_attempts": int(attempts) if attempts is not None else None,
        "pm_joint": _plausibility_flag(timing.get("pm_joint")),
        "reason": "ok" if request_s is not None else "no_joint_request",
    }


def _plausibility_pvi_ac_diag(clean, snapshot_at_s):
    """AC-Leistung des E3DC-Wechselrichters je Phase aus der bestehenden PVI-Abfrage."""
    phase_keys = [f"ac{index}_w" for index in range(3) if f"ac{index}_w" in clean]
    if "pvi_ac_power_valid" not in clean and not phase_keys:
        return {"reason": "missing"}
    phases = [_plausibility_number(clean.get(key)) for key in phase_keys]
    valid = bool(clean.get("pvi_ac_power_valid") is True and phases and all(value is not None for value in phases))
    return {
        "phase_w": phases if valid else None,
        "sum_w": _plausibility_number(clean.get("pvi_ac_power_w")) if valid else None,
        "reason": "ok" if valid else "invalid",
        # Die PVI-Abfrage folgt der gemeinsamen EMS+PM-Anfrage; positiv heißt später gelesen.
        "offset_to_snapshot_s": _plausibility_offset_s(_finite_optional_float(clean.get("pvi_ac_observed_at_s")), snapshot_at_s),
    }


_PLAUSIBILITY_EXT_PHASE_BASIS = {
    "phase": "u_phase_x_i",
    "line": "u_line_div_sqrt3_x_i",
}


def _plausibility_ext_phase_values(clean):
    return [_plausibility_number(clean.get(key)) for key in ("ext_pv_p1_w", "ext_pv_p2_w", "ext_pv_p3_w")]


def _plausibility_ext_inverter_diag(clean, snapshot_at_s):
    """Zusatzwechselrichter je Phase samt Alter; Fehlertexte und Adressen bleiben draußen."""
    add_valid = clean.get("Ext_PV_Power_Valid") is True
    # E3DC-eigene Messung externer Erzeugung aus derselben Anfrage wie das Netz.
    ems_add_ext_pv_w = _plausibility_number(clean.get("Ext_PV_Power")) if add_valid else None
    block = clean.get("ext_inverter") if isinstance(clean.get("ext_inverter"), dict) else None
    if block is None:
        return {"reason": "missing", "ems_add_ext_pv_w": ems_add_ext_pv_w}
    valid = bool(clean.get("ext_pv_valid") is True and block.get("valid") is True)
    error = str(block.get("error") or "")
    kind = str(block.get("type") or "none")
    kind = kind if kind.replace("_", "").isalnum() else "unknown"
    if error in _PLAUSIBILITY_EXT_REASON_CODES and not valid:
        return {"type": kind, "reason": error, "ems_add_ext_pv_w": ems_add_ext_pv_w}
    return {
        "type": kind,
        "reason": "ok" if valid else ("stale" if error.startswith("stale_") else "read_error"),
        # Phasenwerte sind Näherungen aus Spannung × Strom ohne Leistungsfaktor, keine
        # gemessene Wirkleistung; die Basis steht daneben. ac_w ist die gemessene Summe.
        "phase_w_approx": _plausibility_ext_phase_values(clean) if valid else None,
        "phase_basis": _PLAUSIBILITY_EXT_PHASE_BASIS.get(str(block.get("ac_voltage_kind") or ""), "unknown"),
        "ac_w": _plausibility_number(block.get("ac_w")) if valid else None,
        "dc_w": _plausibility_number(clean.get("ext_pv_dc_w")) if valid else None,
        # Das Alter bleibt auch bei veraltetem Stand sichtbar; die Werte nicht.
        "age_s": _plausibility_number(block.get("age_s")),
        "offset_to_snapshot_s": _plausibility_offset_s(_finite_optional_float(block.get("sample_ts")), snapshot_at_s),
        "ems_add_ext_pv_w": ems_add_ext_pv_w,
    }


def _plausibility_e3dc_wallbox_diag(clean):
    """E3DC-Wallbox (RSCP-Index 0) aus der bestehenden Abfrage dieses Zyklus."""
    if "wb_p1" not in clean:
        return {"reason": "missing"}
    if clean.get("wb_status_valid") is not True:
        reason = str(clean.get("wb_status_reason") or "")
        return {"reason": reason if reason in _PLAUSIBILITY_E3DC_WB_REASON_CODES else "invalid"}
    return {
        "phase_w": [_plausibility_number(clean.get(key)) for key in ("wb_p1", "wb_p2", "wb_p3")],
        "charging": _plausibility_flag(clean.get("wb_charging")),
        "reason": "ok",
    }


def _plausibility_first_number(detail, keys):
    for key in keys:
        value = _plausibility_number(detail.get(key))
        if value is not None:
            return value, key
    return None, None


def _plausibility_wallbox_point_reason(detail, sample_age_s):
    """Werte eines Ladepunkts gelten nur mit ausdrücklich gültigem, frischem Treiberstatus."""
    if detail.get("driver_status_valid") is False:
        return "driver_status_invalid"
    if detail.get("driver_status_stale") is True:
        return "driver_status_stale"
    if detail.get("driver_status_valid") is not True:
        return "validity_unknown"
    if sample_age_s is None:
        return "sample_time_missing"
    if sample_age_s < -LIVE_PLAUSIBILITY_CLOCK_TOLERANCE_S:
        return "sample_time_in_future"
    if sample_age_s > LIVE_PLAUSIBILITY_WALLBOX_STATUS_MAX_AGE_S:
        return "sample_stale"
    return "ok"


def _plausibility_wallbox_point_diag(detail, now_s):
    """Ein Ladepunkt aus wallbox_native.json; nur Messwerte, keine Kennungen."""
    try:
        point_id = int(float(detail.get("id")))
    except (TypeError, ValueError, OverflowError):
        return None
    if not 1 <= point_id <= 8:
        return None
    sample_ts = _finite_optional_float(detail.get("driver_status_last_sample_ts"))
    sample_age_s = round(now_s - sample_ts, 1) if sample_ts is not None else None
    reason = _plausibility_wallbox_point_reason(detail, sample_age_s)
    point = {
        "id": point_id,
        "reason": reason,
        "sample_age_s": sample_age_s,
        "plug": None,
        "charging": None,
        "phase_w": None,
        "phase_reason": reason,
        "phase_power_verified": None,
        "phases_in_use": None,
        "charge_power_w": None,
        # Rücklesung der Box, wie der Treiber sie gemeldet hat.
        "readback_offered_a": None,
        "readback_offered_source": None,
        # Vom Wallbox-Manager geführtes Angebot; kein Rücklesewert der Box.
        "manager_offer_a": None,
        "manager_offer_source": None,
        "held_previous": None,
    }
    if reason != "ok":
        return point
    phases = [_plausibility_number(detail.get(key)) for key in _PLAUSIBILITY_WB_PHASE_KEYS]
    phase_w = phases if all(value is not None for value in phases) else None
    readback_a, readback_source = _plausibility_first_number(detail, _PLAUSIBILITY_WB_OFFER_READBACK_KEYS)
    manager_a, manager_source = _plausibility_first_number(detail, _PLAUSIBILITY_WB_SESSION_OFFER_KEYS)
    phases_in_use = _plausibility_number(detail.get("phases_in_use"), 0)
    point.update({
        "plug": _plausibility_flag(detail.get("plug")),
        "charging": _plausibility_flag(detail.get("charging")),
        "phase_w": phase_w,
        "phase_reason": "ok" if phase_w is not None else "missing",
        "phase_power_verified": _plausibility_flag(detail.get("phase_power_verified")),
        "phases_in_use": int(phases_in_use) if phases_in_use is not None else None,
        "charge_power_w": _plausibility_number(detail.get("charge_power_w")),
        "readback_offered_a": readback_a,
        "readback_offered_source": readback_source,
        "manager_offer_a": manager_a,
        "manager_offer_source": manager_source,
        # Der Treiber hält nach einem unplausiblen Einzelwert kurz die letzte Messung.
        "held_previous": detail.get("driver_status_glitch") is True,
    })
    return point


_PLAUSIBILITY_WALLBOX_FAILURE_CACHE = {}


def _plausibility_wallbox_generation(path):
    try:
        info = os.stat(path, follow_symlinks=False)
        return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
                info.st_ctime_ns, info.st_mode, info.st_nlink)
    except (OSError, TypeError, ValueError):
        return None


def _plausibility_wallbox_manager_diag(path, now_s):
    """Phasenleistung und Angebotsstrom je Ladepunkt aus der Ramdisk des Wallbox-Managers."""
    if _read_bound_json_value is None:
        return {"reason": "reader_unavailable", "points": None}
    # Gleicher gebundener Leser wie der Live-Snapshot: Größen-, Alters- und Generationsprüfung,
    # Nur unveränderte Generationen im begrenzten Cache sind Treffer. Das Objekt
    # wird nur gelesen (copy_data=False). Fehlgeschlagene Lese-/Parseversuche
    # werden lokal ebenfalls begrenzt gespeichert, ohne jemals Werte freizugeben.
    generation = _plausibility_wallbox_generation(path)
    cache_key = os.fspath(path)
    cached = _PLAUSIBILITY_WALLBOX_FAILURE_CACHE.get(cache_key)
    if generation is not None and cached is not None and cached[0] == generation:
        return {"reason": cached[1], "file_age_s": None, "points": None}
    _PLAUSIBILITY_WALLBOX_FAILURE_CACHE.pop(cache_key, None)
    payload, metadata = _read_bound_json_value(
        path,
        max_age_s=LIVE_PLAUSIBILITY_WALLBOX_STATUS_MAX_AGE_S,
        max_bytes=LIVE_PLAUSIBILITY_WALLBOX_STATUS_MAX_BYTES,
        copy_data=False,
    )
    metadata = metadata if isinstance(metadata, dict) else {}
    result = {"reason": "ok", "file_age_s": _plausibility_number(metadata.get("age_s")), "points": None}
    if not metadata.get("valid"):
        result["reason"] = str(metadata.get("reason") or "source_unreadable")
        if (result["reason"] == "source_unreadable" and generation is not None
                and generation == _plausibility_wallbox_generation(path)):
            _PLAUSIBILITY_WALLBOX_FAILURE_CACHE[cache_key] = (generation, result["reason"])
            while len(_PLAUSIBILITY_WALLBOX_FAILURE_CACHE) > 8:
                _PLAUSIBILITY_WALLBOX_FAILURE_CACHE.pop(next(iter(_PLAUSIBILITY_WALLBOX_FAILURE_CACHE)))
        return result
    if not isinstance(payload, dict):
        result["reason"] = "json_root_not_object"
        return result
    status_ts = _finite_optional_float(payload.get("ts"))
    result["status_ts_age_s"] = round(now_s - status_ts, 1) if status_ts is not None else None
    details = payload.get("wb_details")
    if not isinstance(details, list):
        result["reason"] = "wb_details_missing"
        return result
    points = []
    for detail in details:
        if len(points) >= LIVE_PLAUSIBILITY_WALLBOX_POINT_LIMIT:
            break
        if isinstance(detail, dict):
            point = _plausibility_wallbox_point_diag(detail, now_s)
            if point is not None:
                points.append(point)
    result["points"] = points
    return result


def live_plausibility_frame_diagnostics(clean, *, acquisition=None, now_s=None, wallbox_status_path=None):
    """Zusatzdiagnose für einen protokollierten Frame (nur lesend, ohne Kennungen).

    Quellen sind ausschließlich bereits vorhandene Werte: die veröffentlichten
    Werte dieses Frames (PVI-AC je Phase, Zusatzwechselrichter, E3DC-Wallbox),
    die Akquisezeit der gemeinsamen EMS+PM-Anfrage und die Statusdatei des
    Wallbox-Managers. Fehlende oder veraltete Werte sind null mit Grund, nie 0.
    """
    clean = clean if isinstance(clean, dict) else {}
    now = _finite_float(now_s if now_s is not None else time.time(), time.time())
    timing = acquisition if isinstance(acquisition, dict) else {}
    snapshot_at_s = _finite_optional_float(timing.get("observed_at_s"))
    return {
        "schema": LIVE_PLAUSIBILITY_FRAME_DIAG_SCHEMA,
        "acquisition": _plausibility_acquisition_diag(timing),
        "e3dc_inverter_ac": _plausibility_pvi_ac_diag(clean, snapshot_at_s),
        "ext_inverter": _plausibility_ext_inverter_diag(clean, snapshot_at_s),
        "e3dc_wallbox": _plausibility_e3dc_wallbox_diag(clean),
        "wallbox_manager": _plausibility_wallbox_manager_diag(
            wallbox_status_path or LIVE_PLAUSIBILITY_WALLBOX_STATUS_PATH,
            now,
        ),
        "errors_total": int(_LIVE_PLAUSIBILITY_DIAG_STATS.get("errors") or 0),
    }


def _live_plausibility_sample(frame, clean, acquisition):
    """Kleiner Vergleichswert je Frame für Spitzen und Episodenvorlauf."""
    reasons = frame.get("reasons") or []
    pvi_phase_keys = [f"ac{index}_w" for index in range(3) if f"ac{index}_w" in clean]
    pvi = [_plausibility_number(clean.get(key)) for key in pvi_phase_keys]
    if clean.get("pvi_ac_power_valid") is not True or not pvi or any(value is None for value in pvi):
        pvi = None
    ext_valid = clean.get("ext_pv_valid") is True
    timing = acquisition if isinstance(acquisition, dict) else {}
    return {
        "ts": frame.get("ts"),
        "valid": bool(frame.get("valid")),
        "clean": bool(frame.get("valid") and not reasons),
        "reasons": list(reasons),
        "grid_w": frame.get("grid_w"),
        "grid_pm_sum_w": frame.get("grid_pm_sum_w"),
        "grid_pm_delta_w": frame.get("grid_pm_delta_w"),
        "grid_phase_w": list(frame.get("grid_phase_w") or []),
        "pv_w": frame.get("pv_w"),
        "battery_w": frame.get("battery_w"),
        "home_w": frame.get("home_w"),
        "wallbox_w": frame.get("wallbox_w"),
        "pvi_ac_w": pvi,
        "ext_pv_w_approx": _plausibility_ext_phase_values(clean) if ext_valid else None,
        "ext_pv_age_s": _plausibility_number(clean.get("ext_pv_age_s")) if ext_valid else None,
        "acq_request_s": _plausibility_number(timing.get("request_s"), 4),
    }


def _live_plausibility_diag_failure(stage, exc):
    """Zählt einen Diagnosefehler und meldet ihn gedämpft; der Live-Takt läuft weiter."""
    stats = _LIVE_PLAUSIBILITY_DIAG_STATS
    stats["errors"] = int(stats.get("errors") or 0) + 1
    stats["last_error_type"] = type(exc).__name__
    stats["last_error_stage"] = str(stage)
    try:
        # Nur Stufe und Fehlerklasse: Ausnahmetexte können Kennungen enthalten.
        _live_log_limiter.failure(
            logger,
            "plausibility_diag",
            "Zusatzdiagnose übersprungen (%s): %s",
            stage,
            type(exc).__name__,
        )
    except Exception:
        pass
    return {
        "schema": LIVE_PLAUSIBILITY_FRAME_DIAG_SCHEMA,
        "error": "diag_failed",
        "stage": str(stage),
        "error_type": type(exc).__name__,
        "errors_total": int(stats["errors"]),
    }


class _LivePlausibilityFrameContext:
    """Rechnet Diagnose und Vergleichswert eines Frames höchstens einmal und nie werfend."""

    def __init__(self, clean, frame, *, acquisition=None, now_s=None, wallbox_status_path=None):
        self.clean = clean
        self.frame = frame
        self.acquisition = acquisition if isinstance(acquisition, dict) else None
        self.now_s = now_s
        self.wallbox_status_path = wallbox_status_path
        self._diag = None
        self._sample = None

    def diag(self):
        if self._diag is None:
            try:
                self._diag = live_plausibility_frame_diagnostics(
                    self.clean,
                    acquisition=self.acquisition,
                    now_s=self.now_s,
                    wallbox_status_path=self.wallbox_status_path,
                )
            except Exception as exc:
                self._diag = _live_plausibility_diag_failure("frame_diag", exc)
        return self._diag

    def sample(self):
        if self._sample is None:
            self._sample = _live_plausibility_sample(self.frame, self.clean, self.acquisition)
        return self._sample


def _atomic_write_json(path, payload):
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=os.path.basename(path) + ".", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(sanitize_for_json(payload), handle, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        os.replace(tmp_path, path)
        try:
            os.chmod(path, 0o664)
        except Exception:
            pass
    finally:
        try:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        except Exception:
            pass


def _read_json_file(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return None


def _daily_plausibility_log_path(now_s=None, log_dir=LIVE_PLAUSIBILITY_LOG_DIR):
    now_s = time.time() if now_s is None else float(now_s)
    day = time.strftime("%Y%m%d", time.localtime(now_s))
    return os.path.join(log_dir, f"{LIVE_PLAUSIBILITY_LOG_PREFIX}_{day}.jsonl")


def _trim_jsonl_tail(
    path,
    max_records=LIVE_PLAUSIBILITY_LOG_MAX_RECORDS,
    max_bytes=LIVE_PLAUSIBILITY_LOG_MAX_BYTES,
    target_bytes=LIVE_PLAUSIBILITY_LOG_TARGET_BYTES,
):
    """Kompaktiert selten und mit ausreichend Abstand zur nächsten Grenze."""
    try:
        current_size = os.path.getsize(path)
        if current_size <= max_bytes:
            return False
        with open(path, "r", encoding="utf-8") as handle:
            lines = [line for line in handle.readlines() if line.strip()]
        keep = lines[-max(1, int(max_records)):]
        target = max(1024, min(int(target_bytes), int(max_bytes)))
        size = sum(len(line.encode("utf-8")) for line in keep)
        while len(keep) > 1 and size > target:
            remove_count = max(1, len(keep) // 10)
            removed = keep[:remove_count]
            keep = keep[remove_count:]
            size -= sum(len(line.encode("utf-8")) for line in removed)
        directory = os.path.dirname(path)
        fd, tmp_path = tempfile.mkstemp(
            prefix=os.path.basename(path) + ".",
            suffix=".compact",
            dir=directory,
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.writelines(keep)
            os.replace(tmp_path, path)
            os.chmod(path, 0o664)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        return True
    except Exception:
        return False


def _plausibility_event_signature(frame):
    return (
        bool(frame.get("valid")),
        bool(frame.get("diagnostic_only")),
        tuple(sorted(str(item) for item in (frame.get("reasons") or []))),
        tuple(
            sorted(
                str(item)
                for item in (frame.get("effective_reasons") or [])
            )
        ),
    )


def _plausibility_signature_payload(signature):
    return {
        "valid": bool(signature[0]),
        "diagnostic_only": bool(signature[1]),
        "reasons": list(signature[2]),
        "effective_reasons": list(signature[3]),
    }


def _fsync_directory(path):
    """Macht vorherige Rename-/Unlink-Operationen auf Linux dauerhaft."""

    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    directory_fd = None
    try:
        directory_fd = os.open(path, flags)
        os.fsync(directory_fd)
    except OSError:
        # Windows-Testläufe erlauben kein fsync auf Verzeichnissen. Auf dem
        # produktiven Linux-Pfad muss ein Fehler dagegen die Transaktion
        # abbrechen, bevor die einzige Rohkopie gelöscht wird.
        if os.name != "nt":
            raise
    finally:
        if directory_fd is not None:
            os.close(directory_fd)


def _closed_plausibility_log_paths(log_dir, current_log_path, log_prefix=LIVE_PLAUSIBILITY_LOG_PREFIX):
    current_name = os.path.basename(current_log_path)
    prefix = f"{log_prefix}_"
    try:
        names = sorted(os.listdir(log_dir))
    except OSError:
        return None
    return [
        os.path.join(log_dir, name)
        for name in names
        if (
            name != current_name
            and name.startswith(prefix)
            and name.endswith(".jsonl")
        )
    ]


def _cleanup_old_plausibility_gzip_logs(
    log_dir,
    *,
    now_s=None,
    retention_days=LIVE_PLAUSIBILITY_LOG_RETENTION_DAYS,
    log_prefix=LIVE_PLAUSIBILITY_LOG_PREFIX,
):
    """Löscht nur abgeschlossene Gzip-Tageslogs außerhalb der Feldretention."""

    now_s = time.time() if now_s is None else float(now_s)
    current_day = time.strftime("%Y%m%d", time.localtime(now_s))
    current_day_start = time.mktime(time.strptime(current_day, "%Y%m%d"))
    cutoff_day_start = current_day_start - max(2, int(retention_days)) * 86400
    prefix = f"{log_prefix}_"
    suffix = ".jsonl.gz"
    removed = []
    try:
        names = sorted(os.listdir(log_dir))
    except OSError:
        return removed
    for name in names:
        if not name.startswith(prefix) or not name.endswith(suffix):
            continue
        day_text = name[len(prefix):-len(suffix)]
        if len(day_text) != 8 or not day_text.isdigit():
            continue
        try:
            day_start = time.mktime(time.strptime(day_text, "%Y%m%d"))
        except (OverflowError, ValueError):
            continue
        if day_start >= cutoff_day_start:
            continue
        path = os.path.join(log_dir, name)
        try:
            path_stat = os.lstat(path)
            if not os.path.isfile(path) or os.path.islink(path):
                continue
            os.unlink(path)
            removed.append(path)
        except OSError:
            continue
    if removed:
        _fsync_directory(log_dir)
    return removed


def _compress_closed_plausibility_logs(log_dir, current_log_path, log_prefix=LIVE_PLAUSIBILITY_LOG_PREFIX):
    """Komprimiert abgeschlossene Tageslogs hashgeprüft und stromausfallsicher."""

    compressed = []
    source_paths = _closed_plausibility_log_paths(log_dir, current_log_path, log_prefix)
    if source_paths is None:
        return compressed
    for source_path in source_paths:
        target_path = source_path + ".gz"
        if os.path.lexists(target_path):
            continue
        try:
            source_stat = os.lstat(source_path)
            if not os.path.isfile(source_path) or os.path.islink(source_path):
                continue
            fd, temp_path = tempfile.mkstemp(
                prefix=os.path.basename(target_path) + ".",
                suffix=".tmp",
                dir=log_dir,
            )
            uncompressed_bytes = 0
            source_hash = hashlib.sha256()
            try:
                with open(source_path, "rb") as source, os.fdopen(
                    fd,
                    "wb",
                ) as raw_target:
                    source_fd_stat = os.fstat(source.fileno())
                    if (
                        source_fd_stat.st_dev,
                        source_fd_stat.st_ino,
                    ) != (
                        source_stat.st_dev,
                        source_stat.st_ino,
                    ):
                        raise OSError("Tageslog wurde vor der Kompression ausgetauscht")
                    with gzip.GzipFile(
                        fileobj=raw_target,
                        mode="wb",
                        compresslevel=6,
                        filename="",
                    ) as target:
                        for block in iter(lambda: source.read(64 * 1024), b""):
                            target.write(block)
                            source_hash.update(block)
                            uncompressed_bytes += len(block)
                    raw_target.flush()
                    try:
                        os.fchmod(raw_target.fileno(), 0o664)
                    except OSError:
                        pass
                    os.fsync(raw_target.fileno())
                verified_bytes = 0
                verified_hash = hashlib.sha256()
                with gzip.open(temp_path, "rb") as check:
                    for block in iter(lambda: check.read(64 * 1024), b""):
                        verified_hash.update(block)
                        verified_bytes += len(block)
                if (
                    verified_bytes != uncompressed_bytes
                    or verified_hash.digest() != source_hash.digest()
                ):
                    raise OSError("Kompressionsprüfung meldet abweichende Nutzdaten")
                current_stat = os.lstat(source_path)
                if (
                    current_stat.st_dev,
                    current_stat.st_ino,
                    current_stat.st_size,
                    current_stat.st_mtime_ns,
                ) != (
                    source_stat.st_dev,
                    source_stat.st_ino,
                    source_stat.st_size,
                    source_stat.st_mtime_ns,
                ):
                    raise OSError("Tageslog änderte sich während der Kompression")
                os.replace(temp_path, target_path)
                # Erst wenn Zieldatei und Verzeichniseintrag dauerhaft sind,
                # darf die einzige unkomprimierte Kopie entfernt werden.
                _fsync_directory(log_dir)
                os.unlink(source_path)
                _fsync_directory(log_dir)
                compressed.append(target_path)
            finally:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
        except Exception:
            continue
    return compressed


def _maybe_compress_closed_plausibility_logs(log_path, now_s=None, log_prefix=LIVE_PLAUSIBILITY_LOG_PREFIX):
    log_dir = os.path.dirname(log_path)
    current_name = os.path.basename(log_path)
    now_s = time.time() if now_s is None else float(now_s)
    maintenance_day = time.strftime(
        "%Y-%m-%d",
        time.localtime(now_s),
    )
    # Die Diagnosedatei führt ihren Wartungsstand getrennt, damit sich beide Tagesdateien
    # im selben Verzeichnis nicht gegenseitig als geänderten Tagespfad werten.
    maintenance_key = log_dir if log_prefix == LIVE_PLAUSIBILITY_LOG_PREFIX else (log_dir, log_prefix)
    maintenance = _LIVE_PLAUSIBILITY_MAINTENANCE_DAY_BY_DIR.get(maintenance_key)
    if isinstance(maintenance, str):
        maintenance = {
            "day": maintenance,
            "current_name": current_name,
            "last_attempt_ts": 0.0,
            "complete": True,
        }
    if (
        isinstance(maintenance, dict)
        and maintenance.get("day") == maintenance_day
        and maintenance.get("current_name") == current_name
    ):
        if maintenance.get("complete"):
            return []
        if (
            now_s - float(maintenance.get("last_attempt_ts") or 0.0)
            < LIVE_PLAUSIBILITY_LOG_MAINTENANCE_RETRY_S
        ):
            return []
    if log_prefix == LIVE_PLAUSIBILITY_LOG_PREFIX:
        result = _compress_closed_plausibility_logs(log_dir, log_path)
    else:
        result = _compress_closed_plausibility_logs(log_dir, log_path, log_prefix)
    remaining = _closed_plausibility_log_paths(log_dir, log_path, log_prefix)
    complete = remaining == []
    _LIVE_PLAUSIBILITY_MAINTENANCE_DAY_BY_DIR[maintenance_key] = {
        "day": maintenance_day,
        "current_name": current_name,
        "last_attempt_ts": now_s,
        "complete": complete,
    }
    _cleanup_old_plausibility_gzip_logs(log_dir, now_s=now_s, log_prefix=log_prefix)
    return result


def _append_plausibility_event(log_path, event, *, maintain=True):
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    if maintain:
        _maybe_compress_closed_plausibility_logs(
            log_path,
            now_s=float(event.get("ts") or time.time()),
        )
    existed = os.path.exists(log_path)
    with open(log_path, "a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                sanitize_for_json(event),
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
            + "\n"
        )
    if not existed:
        try:
            os.chmod(log_path, 0o664)
        except Exception:
            pass
    _trim_jsonl_tail(log_path)


def _new_plausibility_event_state(signature, log_path, now_s, frame):
    return {
        "signature": signature,
        "log_path": log_path,
        "first_seen_ts": now_s,
        "last_seen_ts": now_s,
        "total_sample_count": 1,
        "pending_first_ts": now_s,
        "pending_sample_count": 1,
        "pending_last_ts": now_s,
        "pending_max_gap_s": 0.0,
        "last_persist_ts": 0.0,
        "last_frame": frame,
    }


def _plausibility_event_aggregation(state, now_s, event_kind):
    pending_sample_count = max(
        0,
        int(state.get("pending_sample_count") or 0),
    )
    last_seen_ts = float(state.get("last_seen_ts") or now_s)
    window_start_ts = (
        float(state.get("pending_first_ts"))
        if pending_sample_count > 0 and state.get("pending_first_ts")
        else last_seen_ts
    )
    window_end_ts = (
        last_seen_ts
        if event_kind in ("transition_end", "shutdown_close", "recovered")
        else float(now_s)
    )
    return {
        "event_kind": event_kind,
        "signature": _plausibility_signature_payload(state["signature"]),
        "first_seen_ts": int(state["first_seen_ts"]),
        "window_start_ts": int(window_start_ts),
        "window_end_ts": int(window_end_ts),
        "sample_count": pending_sample_count,
        "max_sample_gap_s": round(
            max(0.0, float(state.get("pending_max_gap_s") or 0.0)),
            3,
        ),
        "total_sample_count": max(
            1,
            int(state.get("total_sample_count") or 0),
        ),
    }


def _previous_valid_plausibility_frame(last_valid_path):
    previous_valid = _LIVE_LAST_VALID_MEMORY.get(last_valid_path)
    if not isinstance(previous_valid, dict):
        previous_valid = _read_json_file(last_valid_path)
    return previous_valid if isinstance(previous_valid, dict) else None


def _build_plausibility_state_event(
    state,
    *,
    event_kind,
    now_s,
    current_frame,
    previous_valid,
):
    return {
        "ts": int(now_s),
        "iso_ts": time.strftime(
            "%Y-%m-%dT%H:%M:%S%z",
            time.localtime(now_s),
        ),
        "schema_version": "live_plausibility_glitch_v2",
        "current": current_frame,
        "previous_valid": previous_valid,
        "aggregation": {
            **_plausibility_event_aggregation(
                state,
                now_s,
                event_kind,
            ),
            "last_seen_ts": int(state.get("last_seen_ts") or now_s),
        },
    }


def _close_plausibility_event_state(
    last_valid_path,
    state,
    *,
    event_kind,
    now_s,
    maintain=True,
    log_path=None,
    current_frame=None,
):
    if not isinstance(state, dict):
        return None
    target_path = log_path or state.get("log_path")
    if not target_path:
        return None
    event = _build_plausibility_state_event(
        state,
        event_kind=event_kind,
        now_s=now_s,
        current_frame=(
            current_frame
            if isinstance(current_frame, dict)
            else state.get("last_frame")
        ),
        previous_valid=_previous_valid_plausibility_frame(last_valid_path),
    )
    _append_plausibility_event(target_path, event, maintain=maintain)
    state["last_persist_ts"] = now_s
    state["pending_first_ts"] = 0.0
    state["pending_sample_count"] = 0
    state["pending_last_ts"] = 0.0
    state["pending_max_gap_s"] = 0.0
    return event


def flush_live_plausibility_event_states(now_s=None):
    """Schließt aktive Diagnosefenster bei einem sauberen Prozessende."""

    now_s = time.time() if now_s is None else float(now_s)
    closed = []
    for last_valid_path, state in list(_LIVE_PLAUSIBILITY_EVENT_MEMORY.items()):
        event = _close_plausibility_event_state(
            last_valid_path,
            state,
            event_kind="shutdown_close",
            now_s=now_s,
        )
        if event is not None:
            closed.append(event)
            _LIVE_PLAUSIBILITY_EVENT_MEMORY.pop(last_valid_path, None)
    _flush_live_plausibility_diagnostics(now_s)
    return closed


def record_live_plausibility_state(
    clean,
    *,
    last_valid_path=LIVE_LAST_VALID_PATH,
    log_path=None,
    now_s=None,
    acquisition=None,
    wallbox_status_path=None,
    diag_log_path=None,
    diag_allowed=True,
    diag_deadline_s=None,
):
    """Speichert kompakte Live-Daten-Diagnosen, ohne Regelwerte zu verändern.

    Das Glitch-Log selbst ist unverändert. Danach läuft die Zusatzdiagnose; sie
    schreibt nur in ihre eigene Tagesdatei, liest nur und wirft nie.
    """
    if not isinstance(clean, dict):
        return None
    frame = compact_live_plausibility_frame(clean)
    if not frame:
        return None
    now_s = time.time() if now_s is None else float(now_s)
    diagnostics = None
    try:
        result = _record_live_plausibility_frame(
            frame,
            last_valid_path=last_valid_path,
            log_path=log_path,
            now_s=now_s,
        )
    finally:
        diagnostics = _run_live_plausibility_diagnostics(
            clean,
            frame,
            last_valid_path=last_valid_path,
            log_path=log_path,
            diag_log_path=diag_log_path,
            now_s=now_s,
            acquisition=acquisition,
            wallbox_status_path=wallbox_status_path,
            allowed=diag_allowed,
            deadline_s=diag_deadline_s,
        )
    if diagnostics and isinstance(result, dict):
        result["diagnostics"] = diagnostics
    return result


def _record_live_plausibility_frame(frame, *, last_valid_path, log_path, now_s):
    reasons = frame.get("reasons") or []
    if frame.get("valid") and not reasons:
        _LIVE_LAST_VALID_MEMORY[last_valid_path] = frame
        last_write_ts = float(_LIVE_LAST_VALID_WRITE_TS.get(last_valid_path, 0.0) or 0.0)
        last_valid_action = "last_valid_cached"
        if last_write_ts <= 0.0 or now_s - last_write_ts >= LIVE_LAST_VALID_HEARTBEAT_S:
            _atomic_write_json(last_valid_path, frame)
            _LIVE_LAST_VALID_WRITE_TS[last_valid_path] = now_s
            last_valid_action = "last_valid_updated"

        previous_state = _LIVE_PLAUSIBILITY_EVENT_MEMORY.get(
            last_valid_path,
        )
        if isinstance(previous_state, dict):
            recovery_path = log_path or _daily_plausibility_log_path(now_s)
            event = _build_plausibility_state_event(
                previous_state,
                event_kind="recovered",
                now_s=now_s,
                current_frame=frame,
                previous_valid=frame,
            )
            _append_plausibility_event(recovery_path, event)
            _LIVE_PLAUSIBILITY_EVENT_MEMORY.pop(last_valid_path, None)
            return {
                "action": "plausibility_recovery_recorded",
                "path": recovery_path,
                "event": event,
            }
        return {"action": last_valid_action, "frame": frame}

    if not reasons:
        return None
    log_path = log_path or _daily_plausibility_log_path(now_s)
    signature = _plausibility_event_signature(frame)
    state = _LIVE_PLAUSIBILITY_EVENT_MEMORY.get(last_valid_path)
    changed = (
        not isinstance(state, dict)
        or state.get("signature") != signature
        or state.get("log_path") != log_path
    )
    previous_close = None
    if changed:
        if isinstance(state, dict):
            old_log_path = state.get("log_path")
            previous_close = _close_plausibility_event_state(
                last_valid_path,
                state,
                event_kind="transition_end",
                now_s=now_s,
                # Beim Tageswechsel muss zuerst der alte Zustand geschlossen
                # werden. Die anschließende Transition in den neuen Tagespfad
                # übernimmt dann Kompression und Retention.
                maintain=old_log_path == log_path,
            )
        state = _new_plausibility_event_state(
            signature,
            log_path,
            now_s,
            frame,
        )
        _LIVE_PLAUSIBILITY_EVENT_MEMORY[last_valid_path] = state
        event_kind = "transition"
    else:
        previous_last_seen_ts = float(state.get("last_seen_ts") or now_s)
        state["last_seen_ts"] = now_s
        state["last_frame"] = frame
        state["total_sample_count"] = (
            int(state.get("total_sample_count") or 0) + 1
        )
        pending_before = int(state.get("pending_sample_count") or 0)
        if pending_before <= 0:
            state["pending_first_ts"] = now_s
            state["pending_max_gap_s"] = 0.0
        else:
            pending_last_ts = float(
                state.get("pending_last_ts")
                or previous_last_seen_ts
            )
            state["pending_max_gap_s"] = max(
                float(state.get("pending_max_gap_s") or 0.0),
                max(0.0, now_s - pending_last_ts),
            )
        state["pending_last_ts"] = now_s
        state["pending_sample_count"] = (
            pending_before + 1
        )
        if (
            float(state.get("last_persist_ts") or 0.0) > 0.0
            and
            now_s - float(state.get("last_persist_ts") or 0.0)
            < LIVE_PLAUSIBILITY_LOG_HEARTBEAT_S
        ):
            action = (
                "diagnostic_glitch_cached"
                if frame.get("valid")
                else "glitch_cached"
            )
            return {
                "action": action,
                "path": log_path,
                "frame": frame,
                "pending_sample_count": int(
                    state.get("pending_sample_count") or 0
                ),
            }
        event_kind = (
            "heartbeat"
            if float(state.get("last_persist_ts") or 0.0) > 0.0
            else "transition"
        )

    event = _build_plausibility_state_event(
        state,
        event_kind=event_kind,
        now_s=now_s,
        current_frame=frame,
        previous_valid=_previous_valid_plausibility_frame(last_valid_path),
    )
    _append_plausibility_event(log_path, event)
    state["last_persist_ts"] = now_s
    state["pending_first_ts"] = 0.0
    state["pending_sample_count"] = 0
    state["pending_last_ts"] = 0.0
    state["pending_max_gap_s"] = 0.0
    action = "diagnostic_glitch_recorded" if frame.get("valid") else "glitch_recorded"
    result = {"action": action, "path": log_path, "event": event}
    if previous_close is not None:
        result["previous_close"] = previous_close
    return result


# ---------------------------------------------------------------------------
# Zusatzdiagnose: eigene Tagesdatei, Episodenframes und gültige Spitzen
# ---------------------------------------------------------------------------

def _plausibility_spike_rule():
    return {
        "signal": "Grid_Power",
        "frames": "three_consecutive_valid_without_reasons",
        "min_height_w": int(LIVE_PLAUSIBILITY_SPIKE_MIN_HEIGHT_W),
        "neighbor_tolerance_w": int(LIVE_PLAUSIBILITY_SPIKE_NEIGHBOR_TOLERANCE_W),
        "max_frame_gap_s": int(LIVE_PLAUSIBILITY_SPIKE_MAX_FRAME_GAP_S),
        "detail_limit_per_hour": int(LIVE_PLAUSIBILITY_SPIKE_DETAIL_LIMIT_PER_HOUR),
    }


def _plausibility_spike_candidate(previous, sample):
    """Notwendige Vorbedingung ohne Nachframe: sonst kann keine Spitze entstehen.

    Aus |Nachbarabstand| < Toleranz und |Höhe| > Mindesthöhe folgt
    |Spitze - Vorframe| > Mindesthöhe - Toleranz/2.
    """
    if not (isinstance(previous, dict) and isinstance(sample, dict)):
        return False
    if not (previous.get("clean") and sample.get("clean")):
        return False
    grid_before = _plausibility_number(previous.get("grid_w"))
    grid_spike = _plausibility_number(sample.get("grid_w"))
    ts_before = _finite_optional_float(previous.get("ts"))
    ts_spike = _finite_optional_float(sample.get("ts"))
    if None in (grid_before, grid_spike, ts_before, ts_spike):
        return False
    if not 0.0 < ts_spike - ts_before <= LIVE_PLAUSIBILITY_SPIKE_MAX_FRAME_GAP_S:
        return False
    return abs(grid_spike - grid_before) > (
        LIVE_PLAUSIBILITY_SPIKE_MIN_HEIGHT_W - LIVE_PLAUSIBILITY_SPIKE_NEIGHBOR_TOLERANCE_W / 2.0
    )


def _plausibility_spike_offsets(previous, sample, following, key):
    """Abweichung des Spitzenframes vom Mittel der Nachbarn, elementweise."""
    series = [item.get(key) for item in (previous, sample, following)]
    if not all(isinstance(values, list) and values for values in series):
        return None
    width = len(series[0])
    if any(len(values) != width for values in series):
        return None
    numbers = [[_plausibility_number(value) for value in values] for values in series]
    if any(value is None for values in numbers for value in values):
        return None
    return [
        round(numbers[1][index] - (numbers[0][index] + numbers[2][index]) / 2.0, 1)
        for index in range(width)
    ]


def _plausibility_spike_phase_form(offsets):
    """Dreiphasig-symmetrisch: gleiches Vorzeichen auf allen Phasen und kleinste/größte Abweichung > 0,6."""
    if not offsets or len(offsets) != 3:
        return None
    same_sign = all(value > 0 for value in offsets) or all(value < 0 for value in offsets)
    if same_sign and min(abs(value) for value in offsets) / max(abs(value) for value in offsets) > 0.6:
        return "symmetric_3p"
    return "asymmetric"


def _plausibility_spike_evidence(previous, sample, following):
    """Bestätigt eine gültige Einzelframe-Spitze mit dem Nachframe oder liefert None."""
    if not _plausibility_spike_candidate(previous, sample):
        return None
    if not (isinstance(following, dict) and following.get("clean")):
        return None
    grid_before = _plausibility_number(previous.get("grid_w"))
    grid_spike = _plausibility_number(sample.get("grid_w"))
    grid_after = _plausibility_number(following.get("grid_w"))
    ts_before = _finite_optional_float(previous.get("ts"))
    ts_spike = _finite_optional_float(sample.get("ts"))
    ts_after = _finite_optional_float(following.get("ts"))
    if grid_after is None or ts_after is None:
        return None
    if not 0.0 < ts_after - ts_spike <= LIVE_PLAUSIBILITY_SPIKE_MAX_FRAME_GAP_S:
        return None
    neighbor_delta_w = grid_after - grid_before
    if abs(neighbor_delta_w) >= LIVE_PLAUSIBILITY_SPIKE_NEIGHBOR_TOLERANCE_W:
        return None
    height_w = grid_spike - (grid_before + grid_after) / 2.0
    if abs(height_w) <= LIVE_PLAUSIBILITY_SPIKE_MIN_HEIGHT_W:
        return None
    pm_values = [_plausibility_number(item.get("grid_pm_sum_w")) for item in (previous, sample, following)]
    phase_offsets = _plausibility_spike_offsets(previous, sample, following, "grid_phase_w")
    return {
        "height_w": round(height_w, 1),
        # Netz > 0 ist Bezug: positiv heißt, der Frame lag Richtung Bezug.
        "direction": "towards_import" if height_w > 0 else "towards_export",
        "neighbor_delta_w": round(neighbor_delta_w, 1),
        "dt_prev_s": round(ts_spike - ts_before, 1),
        "dt_next_s": round(ts_after - ts_spike, 1),
        "pm_height_w": (
            round(pm_values[1] - (pm_values[0] + pm_values[2]) / 2.0, 1)
            if None not in pm_values
            else None
        ),
        "phase_offsets_w": phase_offsets,
        "phase_form": _plausibility_spike_phase_form(phase_offsets),
        "pvi_ac_offsets_w": _plausibility_spike_offsets(previous, sample, following, "pvi_ac_w"),
        "ext_pv_offsets_w_approx": _plausibility_spike_offsets(previous, sample, following, "ext_pv_w_approx"),
    }


def _plausibility_spike_hour_key(ts):
    return time.strftime("%Y%m%d%H", time.localtime(float(ts)))


def _daily_plausibility_diag_log_path(now_s=None, log_dir=LIVE_PLAUSIBILITY_LOG_DIR):
    now_s = time.time() if now_s is None else float(now_s)
    day = time.strftime("%Y%m%d", time.localtime(now_s))
    return os.path.join(log_dir, f"{LIVE_PLAUSIBILITY_DIAG_LOG_PREFIX}_{day}.jsonl")


def _plausibility_diag_log_path(log_path, diag_log_path, now_s):
    """Diagnosedatei neben einem vorgegebenen Glitch-Log, sonst die Tagesdatei zu now_s."""
    if diag_log_path:
        return diag_log_path
    if log_path:
        directory, name = os.path.split(log_path)
        glitch_prefix = f"{LIVE_PLAUSIBILITY_LOG_PREFIX}_"
        suffix = name[len(glitch_prefix):] if name.startswith(glitch_prefix) else name
        return os.path.join(directory, f"{LIVE_PLAUSIBILITY_DIAG_LOG_PREFIX}_{suffix}")
    return _daily_plausibility_diag_log_path(now_s)


def _append_plausibility_diag_record(path, record, *, now_s):
    """Schreibt in die eigene Tagesdatei: gleiche Wartung wie das Glitch-Log, eigenes Größenbudget.

    Das Budget kürzt wie beim Glitch-Log auf die jüngsten Sätze; ein einzelner Satz
    über der Grenze bliebe stehen, Diagnosesätze sind aber nur wenige KB groß.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _maybe_compress_closed_plausibility_logs(
        path,
        now_s=now_s,
        log_prefix=LIVE_PLAUSIBILITY_DIAG_LOG_PREFIX,
    )
    existed = os.path.exists(path)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                sanitize_for_json(record),
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            )
            + "\n"
        )
    if not existed:
        try:
            os.chmod(path, 0o664)
        except Exception:
            pass
    _trim_jsonl_tail(
        path,
        max_records=LIVE_PLAUSIBILITY_DIAG_LOG_MAX_RECORDS,
        max_bytes=LIVE_PLAUSIBILITY_DIAG_LOG_MAX_BYTES,
        target_bytes=LIVE_PLAUSIBILITY_DIAG_LOG_TARGET_BYTES,
    )


def _plausibility_diag_record(record_kind, now_s, **fields):
    return {
        "ts": int(now_s),
        "iso_ts": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(now_s)),
        "schema_version": LIVE_PLAUSIBILITY_DIAG_RECORD_SCHEMA,
        "record_kind": record_kind,
        **fields,
    }


def _close_plausibility_spike_hour(memory, *, now_s, diag_path=None):
    """Schreibt die Stundensumme, sobald eine Stunde mit Spitzen endet.

    Sie steht in der Datei des Tages, an dem sie geschrieben wird; die Summe der
    letzten Stunde eines Tages also in der Datei des Folgetags. Zugeordnet wird
    über hour_start_ts.
    """
    hour = memory.get("hour")
    memory["hour"] = None
    if not isinstance(hour, dict) or int(hour.get("detected") or 0) <= 0:
        return None
    try:
        hour_start_ts = int(time.mktime(time.strptime(str(hour.get("key")), "%Y%m%d%H")))
    except (OverflowError, TypeError, ValueError):
        hour_start_ts = None
    detected = int(hour.get("detected") or 0)
    logged = int(hour.get("logged") or 0)
    record = _plausibility_diag_record(
        "valid_spike_hour_summary",
        now_s,
        hour_start_ts=hour_start_ts,
    )
    record.update({
        "iso_hour": (
            time.strftime("%Y-%m-%dT%H:00:00%z", time.localtime(hour_start_ts))
            if hour_start_ts is not None
            else None
        ),
        "detected": detected,
        "logged": logged,
        "suppressed": max(0, detected - logged),
        "towards_import": int(hour.get("towards_import") or 0),
        "towards_export": int(hour.get("towards_export") or 0),
        "symmetric_3p": int(hour.get("symmetric_3p") or 0),
        "max_abs_height_w": round(float(hour.get("max_abs_height_w") or 0.0), 1),
        "total_detected": int(memory.get("total_detected") or 0),
        "rule": _plausibility_spike_rule(),
    })
    if diag_path:
        _append_plausibility_diag_record(diag_path, record, now_s=now_s)
    return record


def _count_plausibility_spike(memory, candidate, following, evidence, *, diag_path, now_s):
    """Zählt jede Spitze; Detailsätze nur bis zur Stundengrenze."""
    sample = candidate["sample"]
    spike_ts = _finite_optional_float(sample.get("ts"))
    spike_ts = now_s if spike_ts is None else spike_ts
    key = _plausibility_spike_hour_key(spike_ts)
    hour = memory.get("hour")
    if isinstance(hour, dict) and hour.get("key") != key:
        _close_plausibility_spike_hour(memory, now_s=now_s, diag_path=diag_path)
        hour = None
    if not isinstance(hour, dict):
        hour = {
            "key": key,
            "detected": 0,
            "logged": 0,
            "towards_import": 0,
            "towards_export": 0,
            "symmetric_3p": 0,
            "max_abs_height_w": 0.0,
        }
        memory["hour"] = hour
    hour["detected"] = int(hour.get("detected") or 0) + 1
    memory["total_detected"] = int(memory.get("total_detected") or 0) + 1
    hour[evidence["direction"]] = int(hour.get(evidence["direction"]) or 0) + 1
    if evidence.get("phase_form") == "symmetric_3p":
        hour["symmetric_3p"] = int(hour.get("symmetric_3p") or 0) + 1
    hour["max_abs_height_w"] = max(float(hour.get("max_abs_height_w") or 0.0), abs(float(evidence["height_w"])))
    if int(hour.get("logged") or 0) >= LIVE_PLAUSIBILITY_SPIKE_DETAIL_LIMIT_PER_HOUR:
        return {"action": "valid_spike_counted", "evidence": evidence}
    record = _plausibility_diag_record(
        "valid_spike",
        now_s,
        spike_ts=sample.get("ts"),
        spike_iso_ts=time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(spike_ts)),
    )
    record.update({
        **evidence,
        "frames": [candidate["previous"], sample, following],
        "diag": candidate.get("diag"),
        "counts": {
            "hour_detected": int(hour["detected"]),
            "hour_logged": int(hour.get("logged") or 0) + 1,
            "total_detected": int(memory["total_detected"]),
        },
    })
    _append_plausibility_diag_record(diag_path, record, now_s=now_s)
    hour["logged"] = int(hour.get("logged") or 0) + 1
    return {"action": "valid_spike_recorded", "evidence": evidence, "record": record}


def _plausibility_spike_memory(last_valid_path):
    memory = _LIVE_PLAUSIBILITY_SPIKE_MEMORY.get(last_valid_path)
    if not isinstance(memory, dict):
        memory = {"history": [], "candidate": None, "hour": None, "total_detected": 0}
        _LIVE_PLAUSIBILITY_SPIKE_MEMORY[last_valid_path] = memory
    return memory


def _track_live_plausibility_spikes(context, *, last_valid_path, diag_path):
    """Erkennt gültige Einzelframe-Spitzen mit einem Frame Verzögerung.

    Der Live-Pfad wartet nicht auf den Nachframe: Der Kandidat wird im
    Folgezyklus bestätigt und erst dann protokolliert.
    """
    memory = _plausibility_spike_memory(last_valid_path)
    now_s = float(context.now_s)
    sample = context.sample()
    result = None
    candidate = memory.get("candidate")
    memory["candidate"] = None
    if isinstance(candidate, dict):
        evidence = _plausibility_spike_evidence(candidate.get("previous"), candidate.get("sample"), sample)
        if evidence is not None:
            result = _count_plausibility_spike(
                memory,
                candidate,
                sample,
                evidence,
                diag_path=diag_path,
                now_s=now_s,
            )
    hour = memory.get("hour")
    if isinstance(hour, dict) and hour.get("key") != _plausibility_spike_hour_key(now_s):
        _close_plausibility_spike_hour(memory, now_s=now_s, diag_path=diag_path)
    history = memory.get("history") if isinstance(memory.get("history"), list) else []
    previous = history[-1] if history else None
    if _plausibility_spike_candidate(previous, sample):
        memory["candidate"] = {"previous": previous, "sample": sample, "diag": context.diag()}
    history.append(sample)
    memory["history"] = history[-3:]
    return result


def _reset_plausibility_spike_tracking(last_valid_path):
    memory = _LIVE_PLAUSIBILITY_SPIKE_MEMORY.get(last_valid_path)
    if isinstance(memory, dict):
        memory["candidate"] = None
        memory["history"] = []


def _guarded_track_live_plausibility_spikes(context, *, last_valid_path, diag_path):
    try:
        return _track_live_plausibility_spikes(context, last_valid_path=last_valid_path, diag_path=diag_path)
    except Exception as exc:
        _reset_plausibility_spike_tracking(last_valid_path)
        _live_plausibility_diag_failure("spike", exc)
        return None


def _plausibility_previous_sample(last_valid_path):
    """Vergleichswert des Vorframes; die Spitzenerkennung hängt den aktuellen Frame erst danach an."""
    memory = _LIVE_PLAUSIBILITY_SPIKE_MEMORY.get(last_valid_path)
    history = memory.get("history") if isinstance(memory, dict) else None
    return history[-1] if isinstance(history, list) and history else None


def _plausibility_episode_summary(episode, end_reason):
    return {
        "start_ts": episode.get("start_ts"),
        "signature": episode.get("signature"),
        "frames_seen": int(episode.get("seen") or 0),
        "frames_logged": int(episode.get("logged") or 0),
        "frames_dropped": int(episode.get("dropped") or 0),
        "frames_skipped": int(episode.get("skipped") or 0),
        "frame_limit": LIVE_PLAUSIBILITY_EPISODE_FRAME_LIMIT,
        "end_reason": end_reason,
    }


def _write_plausibility_episode_end(episode, *, now_s, diag_path, end_reason, context=None):
    """Abschluss einer Episode; der Erholungsframe zählt ins Detailbudget."""
    record = _plausibility_diag_record(
        "episode_end",
        now_s,
        episode=_plausibility_episode_summary(episode, end_reason),
    )
    if context is not None and int(episode.get("logged") or 0) < LIVE_PLAUSIBILITY_EPISODE_FRAME_LIMIT:
        episode["logged"] = int(episode.get("logged") or 0) + 1
        record["episode"]["frames_logged"] = int(episode["logged"])
        record["recovery_sample"] = context.sample()
        record["diag"] = context.diag()
    _append_plausibility_diag_record(diag_path, record, now_s=now_s)
    return record


def _plausibility_episode_for_state(last_valid_path, frame, state, *, now_s, diag_path, write):
    """Liefert die Diagnose-Episode zum Glitch-Zustand; ein neuer Zustand schließt die alte ab."""
    episode = _LIVE_PLAUSIBILITY_DIAG_EPISODES.get(last_valid_path)
    if isinstance(episode, dict) and episode.get("state") is state:
        return episode, False
    if isinstance(episode, dict) and write:
        _write_plausibility_episode_end(episode, now_s=now_s, diag_path=diag_path, end_reason="transition")
    episode = {
        "state": state,
        "start_ts": int(float(state.get("first_seen_ts") or now_s)),
        "signature": _plausibility_signature_payload(_plausibility_event_signature(frame)),
        "seen": 0,
        "logged": 0,
        "dropped": 0,
        "skipped": 0,
    }
    _LIVE_PLAUSIBILITY_DIAG_EPISODES[last_valid_path] = episode
    return episode, True


def _track_plausibility_episode(context, *, last_valid_path, diag_path):
    """Detailframes einer Glitch-Episode: höchstens 30 je Episode, danach nur Zählung."""
    frame = context.frame
    now_s = float(context.now_s)
    if frame.get("valid") and not (frame.get("reasons") or []):
        episode = _LIVE_PLAUSIBILITY_DIAG_EPISODES.pop(last_valid_path, None)
        if not isinstance(episode, dict):
            return None
        _write_plausibility_episode_end(
            episode,
            now_s=now_s,
            diag_path=diag_path,
            end_reason="recovered",
            context=context,
        )
        return {"action": "episode_end_recorded"}
    state = _LIVE_PLAUSIBILITY_EVENT_MEMORY.get(last_valid_path)
    if not isinstance(state, dict):
        return None
    episode, started = _plausibility_episode_for_state(
        last_valid_path, frame, state, now_s=now_s, diag_path=diag_path, write=True,
    )
    episode["seen"] = int(episode.get("seen") or 0) + 1
    if int(episode.get("logged") or 0) >= LIVE_PLAUSIBILITY_EPISODE_FRAME_LIMIT:
        # Budget erschöpft: keine Diagnose mehr, auch nicht für Heartbeat-Frames.
        episode["dropped"] = int(episode.get("dropped") or 0) + 1
        return {"action": "episode_frame_dropped"}
    episode["logged"] = int(episode.get("logged") or 0) + 1
    record = _plausibility_diag_record(
        "episode_frame",
        now_s,
        episode={
            "start_ts": episode["start_ts"],
            "index": int(episode["seen"]),
            "signature": episode["signature"],
        },
        frame=frame,
        diag=context.diag(),
    )
    if started:
        record["pre_frame"] = _plausibility_previous_sample(last_valid_path)
    _append_plausibility_diag_record(diag_path, record, now_s=now_s)
    return {"action": "episode_frame_recorded", "index": int(episode["seen"])}


def _skip_live_plausibility_diagnostics(frame, *, last_valid_path, now_s):
    """Ausgelassener Zyklus: nur Zähler im Speicher, keine Datei und keine Diagnose."""
    _reset_plausibility_spike_tracking(last_valid_path)
    if frame.get("valid") and not (frame.get("reasons") or []):
        _LIVE_PLAUSIBILITY_DIAG_EPISODES.pop(last_valid_path, None)
        return
    state = _LIVE_PLAUSIBILITY_EVENT_MEMORY.get(last_valid_path)
    if isinstance(state, dict):
        episode, _started = _plausibility_episode_for_state(
            last_valid_path, frame, state, now_s=now_s, diag_path=None, write=False,
        )
        episode["seen"] = int(episode.get("seen") or 0) + 1
        episode["skipped"] = int(episode.get("skipped") or 0) + 1


def _run_live_plausibility_diagnostics(
    clean,
    frame,
    *,
    last_valid_path,
    log_path,
    diag_log_path,
    now_s,
    acquisition,
    wallbox_status_path,
    allowed,
    deadline_s=None,
):
    """Synchrone Best-effort-Diagnose; Pause nach Überziehung, keine harte Frist."""
    stats = _LIVE_PLAUSIBILITY_DIAG_STATS
    try:
        started_s = _snapshot_clock()
        if deadline_s is not None:
            deadline = _finite_optional_float(deadline_s)
            allowed = bool(allowed and started_s is not None and deadline is not None
                           and deadline - started_s >= LIVE_PLAUSIBILITY_DIAG_MIN_SLACK_S)
        suspended = bool(
            started_s is not None
            and started_s < float(stats.get("suspended_until") or 0.0)
        )
        if suspended or not allowed:
            key = "skipped_suspended" if suspended else "skipped_late"
            stats[key] = int(stats.get(key) or 0) + 1
            _skip_live_plausibility_diagnostics(frame, last_valid_path=last_valid_path, now_s=now_s)
            return {"action": "diagnostics_skipped", "reason": key}
        diag_path = _plausibility_diag_log_path(log_path, diag_log_path, now_s)
        context = _LivePlausibilityFrameContext(
            clean,
            frame,
            acquisition=acquisition,
            now_s=now_s,
            wallbox_status_path=wallbox_status_path,
        )
        outcome = {"diag_path": diag_path}
        try:
            episode = _track_plausibility_episode(context, last_valid_path=last_valid_path, diag_path=diag_path)
        except Exception as exc:
            _LIVE_PLAUSIBILITY_DIAG_EPISODES.pop(last_valid_path, None)
            _live_plausibility_diag_failure("episode", exc)
            episode = None
        if episode is not None:
            outcome["episode"] = episode
        # Für den Abschluss beim Dienstende: Pfad wird dann zum Schlusszeitpunkt bestimmt.
        path_args = (log_path, diag_log_path)
        open_episode = _LIVE_PLAUSIBILITY_DIAG_EPISODES.get(last_valid_path)
        if isinstance(open_episode, dict):
            open_episode["path_args"] = path_args
        _plausibility_spike_memory(last_valid_path)["path_args"] = path_args
        # Nach der Episode: der Vorframe der Episode ist der letzte Eintrag der Spitzenhistorie.
        spike = _guarded_track_live_plausibility_spikes(context, last_valid_path=last_valid_path, diag_path=diag_path)
        if spike is not None:
            outcome["valid_spike"] = spike
        finished_s = _snapshot_clock()
        if (
            started_s is not None
            and finished_s is not None
            and finished_s - started_s > LIVE_PLAUSIBILITY_DIAG_BUDGET_S
        ):
            stats["overruns"] = int(stats.get("overruns") or 0) + 1
            stats["suspended_until"] = finished_s + LIVE_PLAUSIBILITY_DIAG_SUSPEND_S
            outcome["overrun_s"] = round(finished_s - started_s, 3)
            try:
                _live_log_limiter.failure(
                    logger,
                    "plausibility_diag_budget",
                    "Zusatzdiagnose brauchte %.2f s; sie pausiert %.0f s",
                    finished_s - started_s,
                    LIVE_PLAUSIBILITY_DIAG_SUSPEND_S,
                )
            except Exception:
                pass
        return outcome
    except Exception as exc:
        _live_plausibility_diag_failure("diagnostics", exc)
        return None


def _plausibility_flush_path(holder, now_s):
    log_path, diag_log_path = holder.get("path_args") or (None, None)
    return _plausibility_diag_log_path(log_path, diag_log_path, now_s)


def _flush_live_plausibility_diagnostics(now_s):
    """Beim sauberen Dienstende: offene Episoden und Stundensummen abschließen."""
    for last_valid_path, episode in list(_LIVE_PLAUSIBILITY_DIAG_EPISODES.items()):
        _LIVE_PLAUSIBILITY_DIAG_EPISODES.pop(last_valid_path, None)
        try:
            _write_plausibility_episode_end(
                episode,
                now_s=now_s,
                diag_path=_plausibility_flush_path(episode, now_s),
                end_reason="shutdown",
            )
        except Exception as exc:
            _live_plausibility_diag_failure("episode_flush", exc)
    for memory in list(_LIVE_PLAUSIBILITY_SPIKE_MEMORY.values()):
        if not isinstance(memory, dict):
            continue
        memory["candidate"] = None
        try:
            _close_plausibility_spike_hour(memory, now_s=now_s, diag_path=_plausibility_flush_path(memory, now_s))
        except Exception as exc:
            _live_plausibility_diag_failure("spike_flush", exc)


# ---------------------------------------------------------------------------
# Haupt-Schleife (Daemon + Einzel-Test)
# ---------------------------------------------------------------------------

def ext_inverter_start(cfg, reader=None):
    """Zusatzwechselrichter-Lesung (nur lesend, Diagnose) im eigenen Thread starten.

    Liefert (settings, poller); poller ist None bei Typ none oder ungültiger Konfiguration.
    Kein Verbraucher der Regelung wertet diese Daten aus; sie landen nur in live_data_py.json.
    """
    settings = ext_inverter_settings(cfg)
    if not settings.get("enabled"):
        if settings.get("type") != "none" or settings.get("error") != "disabled":
            logger.warning("Zusatzwechselrichter deaktiviert: %s", settings.get("error"))
        return settings, None
    poller = ExtInverterPoller(settings, **({"reader": reader} if reader is not None else {}))
    poller.start()
    logger.info(
        "Zusatzwechselrichter %s: Modbus TCP %s:%s Unit %s alle %s s (nur lesend, Diagnose)",
        settings.get("type"), settings.get("ip"), settings.get("port"), settings.get("unit_id"), settings.get("poll_s"),
    )
    return settings, poller


_EXT_INVERTER_FLAT_KEYS = ("ext_pv_p1_w", "ext_pv_p2_w", "ext_pv_p3_w", "ext_pv_dc_w", "ext_pv_age_s")


def ext_inverter_cycle_fields(settings, poller, now=None):
    """Felder je Live-Zyklus aus dem letzten Stand des Threads (nie blockierend, fail-closed)."""
    try:
        sample = poller.snapshot() if poller is not None else None
        return ext_inverter_live_fields(settings, sample, time.time() if now is None else now)
    except Exception as exc:
        fields = {
            "ext_inverter": {"schema": "ext_inverter_v1", "valid": False, "error": "%s: %s" % (type(exc).__name__, exc)},
            "ext_pv_valid": False,
        }
        fields.update({key: None for key in _EXT_INVERTER_FLAT_KEYS})
        return fields


# Zusatzwechselrichter-Konfiguration ohne Dienstneustart. Je Zyklus nur ein os.stat der Konfigdatei;
# erst bei geändertem mtime wird neu gelesen, und nur bei geänderten ext_inverter_*-Werten der Poller neu gestartet.
EXT_INVERTER_CONFIG_PATH = "/var/www/html/data/e3dc_v4.json"
_EXT_INVERTER_RELOAD_KEYS = ("type", "enabled", "ip", "port", "unit_id", "poll_s", "error")
_EXT_INVERTER_RELOAD_WARNED = {"mtime_ns": None}  # Warnung je unlesbarem Stand nur einmal


def _config_file_mtime_ns(path=EXT_INVERTER_CONFIG_PATH):
    """mtime (ns) der Konfigdatei oder None, wenn sie fehlt oder nicht lesbar ist."""
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


def ext_inverter_reload_if_changed(settings, poller, last_mtime_ns, *, config_path=EXT_INVERTER_CONFIG_PATH, loader=None, reader=None):
    """Zusatzwechselrichter-Lesung an eine geänderte Konfiguration anpassen (Anzeige/Diagnose, keine Regelgröße).

    Liefert (settings, poller, mtime_ns, reloaded). Datei fehlt oder mtime unverändert -> nichts (kein Voll-Parse).
    Bei geändertem mtime wird die Konfiguration einmal gelesen; sind type/ip/port/unit_id/poll_s (normalisiert)
    unverändert, bleibt der Poller. Sonst: alten Poller stoppen (nur Stopp-Signal – der alte Thread endet nach seiner
    laufenden Lesung von selbst, kein Warten im RSCP-Pfad), genau eine INFO-Zeile, Neustart über ext_inverter_start
    (fail-closed: ungültige Werte deaktivieren die Lesung, Block valid=False mit error). Lesefehler der Konfiguration
    (Ausnahme oder leeres Ergebnis, Datei während des Lesens geändert) lassen den bisherigen Stand aktiv; das mtime wird
    dann nicht gemerkt, der nächste Zyklus liest erneut.
    """
    mtime_ns = _config_file_mtime_ns(config_path)
    if mtime_ns is None:
        return settings, poller, last_mtime_ns, False
    if mtime_ns == last_mtime_ns:
        return settings, poller, mtime_ns, False
    load = loader if loader is not None else _find_config
    # _find_config fängt Lesefehler selbst ab und liefert {} – ein leeres Ergebnis ist KEIN gültiger
    # Stand „Typ none“, sondern ein Lesefehler (Datei gerade in Arbeit oder korrupt). Warnung einmal je mtime, bisheriger
    # Stand bleibt aktiv, mtime nicht merken -> nächster Zyklus liest erneut (selbstheilend, auch bei gleichem mtime).
    captured = io.StringIO()
    try:
        with contextlib.redirect_stdout(captured):
            cfg = load()
    except Exception as exc:
        cfg, detail = None, str(exc)
    else:
        detail = (captured.getvalue().strip().splitlines() or ["leeres Ergebnis"])[-1].strip()
    if _config_file_mtime_ns(config_path) != mtime_ns:
        return settings, poller, last_mtime_ns, False
    if not cfg:
        if _EXT_INVERTER_RELOAD_WARNED["mtime_ns"] != mtime_ns:
            _EXT_INVERTER_RELOAD_WARNED["mtime_ns"] = mtime_ns
            logger.warning("Zusatzwechselrichter: Konfiguration nicht lesbar (%s); bisheriger Stand bleibt aktiv, nächster Zyklus liest erneut", detail)
        return settings, poller, last_mtime_ns, False
    current = settings if isinstance(settings, dict) else {}
    wanted = ext_inverter_settings(cfg)
    changed = [
        "%s: %s -> %s" % (key, current.get(key), wanted.get(key))
        for key in _EXT_INVERTER_RELOAD_KEYS
        if current.get(key) != wanted.get(key)
    ]
    if not changed:
        return settings, poller, mtime_ns, False
    if poller is not None:
        poller.stop(join_timeout_s=0.0)
    logger.info("Zusatzwechselrichter neu geladen: %s", "; ".join(changed))
    new_settings, new_poller = ext_inverter_start(cfg, reader=reader) if reader is not None else ext_inverter_start(cfg)
    return new_settings, new_poller, mtime_ns, True


def run_test(host, port, user, pw, aes_pw, cfg, loops=1, interval=2, write=False):
    """
    Haupt-Schleife.
    loops=0  -> Endlosschleife (Daemon-Modus)
    loops>0  -> N Wiederholungen
    write=True -> schreibt live_data_py.json atomar (--write Flag)
    """
    run = 0
    fuse_reader = HouseFuseReader(cfg)
    roles_reader = PmRolesReader(cfg)
    voltage_reader = GridVoltageReader(cfg, roles_reader)
    kwh_retter = KwhRetterState()
    external_pv_topology = ExternalPvTopologyEvidenceTracker()
    daemon_quiet = bool(write and loops == 0)
    persistent_enabled = str(cfg.get("e3dc_live_persistent_connection", "0")).strip().lower() in {
        "1", "true", "yes", "on", "ein",
    }
    persistent_session = None
    if persistent_enabled:
        persistent_session = RscpAcquisitionSession(
            lambda: RscpConnection(host, port, aes_pw),
            lambda connection: connection.authenticate(user, pw),
        )
    # Zusatzwechselrichter im eigenen Thread (Zykluszeit unberührt).
    ext_inverter_cfg, ext_inverter_poller = ext_inverter_start(cfg)
    # None -> der erste Zyklus liest die Konfiguration einmal und gleicht sie ab (deckt das Fenster
    # zwischen dem Laden in __main__ und dem Schleifenstart ab); danach nur noch bei geändertem mtime.
    ext_inverter_cfg_mtime_ns = None
    # Weitere E3DC einer Farm: nur Anzeige, ohne eingetragene Geräte ohne Thread und ohne Datenblock.
    farm = FarmDevices(cfg)
    # OVUM-Wärmepumpe: nur Anzeige, bei jedem anderen Wärmepumpentyp ohne Thread und ohne Datenblock.
    ovum = OvumLive(cfg)
    # Eigener Außentemperaturfühler: ohne Eintrag ohne Thread und ohne Datenblock.
    outdoor = OutdoorSensor(cfg)
    while True:
        run += 1
        if loops > 0 and run > loops:
            flush_live_plausibility_event_states()
            kwh_retter.flush()
            if persistent_session is not None:
                persistent_session.close()
            if ext_inverter_poller is not None:
                ext_inverter_poller.stop()
            farm.stop()
            ovum.stop()
            outdoor.stop()
            break
        if loops != 1 and not daemon_quiet:  # Nicht bei Einzel-Run
            print(f"\n{'='*55}\nDurchlauf {run}{(' / ' + str(loops)) if loops > 0 else ' (Daemon)'}\n{'='*55}")

        # Geänderte Zusatzwechselrichter-Konfiguration ohne Dienstneustart übernehmen (nur os.stat je Zyklus).
        ext_inverter_cfg, ext_inverter_poller, ext_inverter_cfg_mtime_ns, _ext_reloaded = ext_inverter_reload_if_changed(
            ext_inverter_cfg, ext_inverter_poller, ext_inverter_cfg_mtime_ns
        )
        farm.reload_if_changed()
        ovum.reload_if_changed()
        outdoor.reload_if_changed()
        t_start = time.monotonic()
        voltage_reader.deadline_s = t_start + interval
        if not daemon_quiet:
            print(f"\nVerbinde mit E3DC {host}:{port} ...")

        data = {}
        errors = []
        acquisition_diagnostics = {"schema_version": "rscp_acquisition_v1", "mode": "legacy_per_cycle"}
        if persistent_session is not None:
            sections = persistent_acquisition_sections(cfg, fuse_reader, roles_reader, voltage_reader)
            output_context = contextlib.redirect_stdout(io.StringIO()) if daemon_quiet else contextlib.nullcontext()
            with output_context:
                data, errors, acquisition_diagnostics = persistent_session.acquire(sections)
            if acquisition_diagnostics.get("connected"):
                _live_log_limiter.recovery(logger, "rscp_connection", "Persistente RSCP-Verbindung wiederhergestellt")
            for error in errors:
                key = "rscp_connection" if error.startswith(("Verbindung:", "Reconnect-Backoff")) else "persistent_section"
                _live_log_limiter.failure(logger, key, "RSCP-Akquise: %s", error)
            # Der statische Eintrag ist keine Messgröße der Leistungsprobe.
            # Sein Fehler bleibt im Abschnitt und im Leser diagnostizierbar,
            # ohne gültige Leistungswerte oder PV-Laden zu entwerten.
            errors = [error for error in errors if not error.startswith("Hausabsicherung:")]
        else:
            conn = RscpConnection(host, port, aes_pw)
            try:
                output_context = contextlib.redirect_stdout(io.StringIO()) if daemon_quiet else contextlib.nullcontext()
                with output_context:
                    conn.connect()
                    conn.authenticate(user, pw)
                _live_log_limiter.recovery(logger, "rscp_connection", "RSCP-Verbindung wiederhergestellt")
                if not daemon_quiet:
                    print("[OK] Authentifiziert\n")

                sections = [
                    ("Power Snapshot",   lambda: get_power_snapshot(conn, cfg, roles_reader)),
                    ("EMS Anlagendata",  lambda: get_ems_config(conn, include_house_fuse=False)),
                    ("Hausabsicherung", lambda: fuse_reader.read(conn)),
                    ("DB-History (kWh)", lambda: get_db_history(conn)),
                    ("PVI DC/AC",        lambda: get_pvi(conn)),
                    ("Batterie",         lambda: get_bat(conn, cfg)),
                    ("Wallbox",          lambda: get_wb(conn, cfg)),
                    ("Wärmepumpe (E3DC PM)", lambda: get_wp_pm(conn, cfg)),
                    ("System-Info",      lambda: get_system_info(conn)),
                    ("PM-Rollen",        lambda: roles_reader.read(conn)),
                    ("Netzspannung",     lambda: voltage_reader.read(conn)),
                ]

                for name, fn in sections:
                    try:
                        output_context = contextlib.redirect_stdout(io.StringIO()) if daemon_quiet else contextlib.nullcontext()
                        with output_context:
                            data.update(fn())
                        _live_log_limiter.recovery(logger, f"section:{name}", "RSCP-Bereich %s wieder verfügbar", name)
                    except Exception as e:
                        if daemon_quiet:
                            _live_log_limiter.failure(logger, f"section:{name}", "RSCP-Bereich %s fehlgeschlagen: %s", name, e)
                        else:
                            print(f"  [!] {name} fehlgeschlagen: {e}")
                        errors.append(f"{name}: {e}")
                    if not daemon_quiet:
                        print()

            except Exception as e:
                if daemon_quiet:
                    _live_log_limiter.failure(logger, "rscp_connection", "RSCP-Verbindungsfehler zu %s:%s: %s", host, port, e)
                else:
                    print(f"[!] Verbindungsfehler: {e}")
                errors.append(str(e))
            finally:
                conn.close()

        data.update(fuse_reader.snapshot())
        data = normalise_live_ep_reserve(data, cfg)

        # Effizienz & Umwandlungsverluste sind reine Diagnose. Fehlende zwingende
        # DB-Zähler degradieren die Bilanz; die optionale, unbelegte WB-Energie
        # wird nicht als echte 0 publiziert und beendet den Liveprozess nicht.
        energy_metrics = calculate_energy_balance_metrics(data)
        data.update(energy_metrics)

        supply = energy_metrics["sys_energy_supply_kwh"]
        demand = energy_metrics["sys_energy_demand_kwh"]
        loss_kwh = energy_metrics["sys_loss_kwh"]
        loss_pct = energy_metrics["sys_loss_pct"]
        bat_net_kwh = energy_metrics["bat_net_discharge_kwh"]
        bat_rte_pct = energy_metrics["bat_rte_pct"]
        if energy_metrics["sys_energy_balance_valid"] and supply > 0 and not daemon_quiet:
            rte_str = (
                f"  Bat-RTE={bat_rte_pct}%"
                if bat_rte_pct is not None
                else f"  Bat-Netto-Entladen={bat_net_kwh}kWh"
            )
            print(f"  -> Effizienz: Eingang={supply:.3f}kWh  Ausgang={demand:.3f}kWh  "
                  f"Verluste={loss_kwh:.3f}kWh ({loss_pct}%){rte_str}")

        # kWh-Retter ausführen
        pv_p = _finite_optional_float(data.get("PV_Power"))
        derate_lim = data.get("derate_at_power_w", 0)
        inv_lim = data.get("ac_power_limit_w", 0)

        if pv_p is not None and data.get("PV_Power_Valid", True) is True:
            kwh_retter.add_sample(pv_p, derate_lim, inv_lim)
        retter_stats = kwh_retter.get_stats()
        data.update(retter_stats)

        # Gebe die Retter-Stats noch im Print aus
        if pv_p is not None and pv_p > 0 and not daemon_quiet:
            print(f"  -> kWh-Retter: Heute {retter_stats['saved_derating_today_kwh']:.2f} kWh (Abregelung) / {retter_stats['saved_inverter_today_kwh']:.2f} kWh (AC-Limit) gerettet")

        elapsed = time.monotonic() - t_start

        data.update(ext_inverter_cycle_fields(ext_inverter_cfg, ext_inverter_poller))
        data.update(farm.live_fields())
        data.update(ovum.live_fields())
        data.update(outdoor.live_fields())
        frame_now = time.time()
        clean = build_live_frame(data, errors, cfg, now_s=frame_now, elapsed_s=elapsed,
            acquisition=acquisition_diagnostics,
            grid_state=_read_json_file(LIVE_GRID_POWER_FILTER_STATE_PATH),
            decision_state=_read_json_file(LIVE_DECISION_STABILITY_PATH))
        # Persistenz außerhalb des reinen Rahmen-Erzeugers.
        if clean.get("RSCP_Sample_Valid"):
            try:
                if clean.get("Grid_Power_Filtered_Valid"):
                    _atomic_write_json(LIVE_GRID_POWER_FILTER_STATE_PATH, {
                        "schema_version": "grid_power_filter_state_v1", "ts": int(frame_now),
                        "raw_w": clean["Grid_Power"], "filtered_w": clean["Grid_Power_Filtered"],
                        "alpha": clean["Grid_Power_Filter"].get("alpha")})
                stability = clean["Power_Decision_Stability"]
                if any(row.get("valid") for row in stability["signals"].values()):
                    _atomic_write_json(LIVE_DECISION_STABILITY_PATH, {
                    "schema_version": "power_decision_stability_state_v1", "ts": int(frame_now),
                    "signals": {key: {"raw_w": row.get("raw_w"), "ewma_w": row.get("ewma_w"),
                        "decision_w": row.get("decision_w"), "valid": row.get("valid")}
                        for key, row in stability["signals"].items() if row.get("valid")}})
            except Exception as exc:
                logger.warning("Diagnostischer Filterzustand konnte nicht gespeichert werden: %s", exc)
        try:
            topology = (
                external_pv_topology.observe(clean, now_s=frame_now)
                if write
                else {**read_external_pv_topology(external_pv_topology.state_path), "write_performed": False}
            )
        except Exception as topology_exc:
            topology = {
                "topology_present": False,
                "valid": False,
                "source": "none",
                "evidence_state": "invalid",
                "reason": "persistence_error",
                "write_performed": False,
            }
            _live_log_limiter.failure(
                logger,
                "external_pv_topology",
                "Zusatz-WR-Topologienachweis ist fail-closed: %s",
                topology_exc,
                level=logging.ERROR,
            )
        clean["External_PV_Topology_Present"] = bool(topology.get("topology_present"))
        clean["External_PV_Topology_Valid"] = bool(topology.get("valid"))
        clean["External_PV_Topology_Source"] = str(topology.get("source") or "none")
        clean["External_PV_Topology_Evidence_State"] = str(topology.get("evidence_state") or "invalid")
        clean["External_PV_Topology_Reason"] = str(topology.get("reason") or "")

        if daemon_quiet:
            logger.info("RSCP-Live: Abruf %.2fs, %d Felder, %d Fehler", elapsed, len(clean), len(errors))
        else:
            print(f"[Datenabruf in {elapsed:.2f}s | {len(clean)} Felder | {len(errors)} Fehler]\n")

        # --write: live_data_py.json ist die permanente Zieldatei
        if write:
            out_path = LIVE_DATA_PATH
            tmp_path = out_path + '.tmp'
            ramdisk_dir = os.path.dirname(out_path)
            try:
                # Ramdisk-Verzeichnis sicherstellen (z.B. nach Neustart nicht gemountet)
                if not os.path.isdir(ramdisk_dir):
                    os.makedirs(ramdisk_dir, exist_ok=True)
                    logger.warning("Ramdisk-Verzeichnis %s fehlte und wurde angelegt; tmpfs-Mount prüfen", ramdisk_dir)
                with open(tmp_path, 'w', encoding='utf-8') as f:
                    f.write(json.dumps(clean, ensure_ascii=False, separators=(',', ':'), allow_nan=False))
                os.replace(tmp_path, out_path)  # Atomares Schreiben (kein halb-geschriebenes JSON)
                os.chmod(out_path, 0o664)       # www-data muss lesend zugreifen können
                _live_log_limiter.recovery(logger, "live_write", "Live-Daten können wieder geschrieben werden")
                if not daemon_quiet:
                    print(f"[OK] Geschrieben: {out_path}")
            except PermissionError as we:
                _user = os.environ.get('USER', 'pi')
                if daemon_quiet:
                    _live_log_limiter.failure(
                        logger,
                        "live_write",
                        "Schreiben nach %s verweigert (%s, Nutzer %s)",
                        ramdisk_dir,
                        we,
                        _user,
                        level=logging.ERROR,
                    )
                else:
                    print(f"[!] SCHREIBEN VERWEIGERT ({ramdisk_dir}): {we}")
            except Exception as we:
                if daemon_quiet:
                    _live_log_limiter.failure(logger, "live_write", "Live-Daten konnten nicht geschrieben werden: %s", we, level=logging.ERROR)
                else:
                    print(f"[!] Schreiben fehlgeschlagen: {we}")
        else:
            print("--- JSON-Ausgabe (würde in live_data_py.json geschrieben) ---")
            print(json.dumps(clean, indent=2, ensure_ascii=False, allow_nan=False))

        # Glitch-Log erst nach dem Live-Schreiben; es liest clean nur. Die
        # Zusatzdiagnose läuft nur, wenn bis zur nächsten Akquise genug Zeit bleibt.
        try:
            diag_slack_s = interval - (time.monotonic() - t_start)
            record_live_plausibility_state(
                clean,
                acquisition=data.get(POWER_SNAPSHOT_TIMING_KEY),
                diag_allowed=diag_slack_s >= LIVE_PLAUSIBILITY_DIAG_MIN_SLACK_S,
                diag_deadline_s=t_start + interval,
            )
        except Exception as diag_exc:
            if daemon_quiet:
                _live_log_limiter.failure(logger, "plausibility_write", "Plausibilitätsdiagnose konnte nicht geschrieben werden: %s", diag_exc)
            else:
                print(f"  [Plausibilität] Diagnose schreiben fehlgeschlagen: {diag_exc}")


        # Letzte Wartezeit vor dem nächsten Durchlauf
        if loops == 0 or run < loops:
            t_elapsed = time.monotonic() - t_start
            sleep_s = max(0.1, interval - t_elapsed)
            if not write:  # Im Daemon-Modus still schlafen
                print(f"  Warte {sleep_s:.1f}s ...")
            time.sleep(sleep_s)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _rscp_runtime_config_complete(host, port, user, password, rscp_password):
    try:
        port_value = int(port)
    except (TypeError, ValueError):
        return False
    return bool(
        str(host or "").strip()
        and 1 <= port_value <= 65535
        and str(user or "").strip()
        and str(password or "").strip()
        and str(rscp_password or "").strip()
    )

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="e3dc_live.py - E3DC Live-Daten Service via RSCP"
    )
    parser.add_argument("--host",     default=None)
    parser.add_argument("--port",     type=int, default=None)
    parser.add_argument("--user",     default=None)
    parser.add_argument("--pw",       default=None)
    parser.add_argument("--aes",      default=None)
    parser.add_argument("--loops",    type=int, default=1,
                        help="Anzahl Wiederholungen. 0 = Endlosschleife (Daemon)")
    parser.add_argument("--interval", type=int, default=2,
                        help="Sekunden zwischen Abfragen (Standard: 2)")
    parser.add_argument(
        "--write", action="store_true",
        help="Schreibt Ergebnis als live_data_py.json in RAM-Disk (Daemon-Modus)"
    )
    args = parser.parse_args()

    print("E3DC-Live-Dienst - lädt Konfiguration ...\n")
    cfg    = _find_config()
    host   = args.host   or cfg.get("server_ip") or ""
    port   = args.port if args.port is not None else (cfg.get("server_port") or 5033)
    user   = args.user   or cfg.get("e3dc_user") or ""
    pw     = args.pw     or cfg.get("e3dc_password") or ""
    aes_pw = args.aes    or cfg.get("aes_password") or pw

    if not _rscp_runtime_config_complete(host, port, user, pw, aes_pw):
        if args.write and args.loops == 0 and not (args.host or args.user or args.pw or args.aes):
            print("[!] E3DC-RSCP-Ziel oder Zugangsdaten fehlen - warte auf gespeicherte Konfiguration ...")
            while True:
                time.sleep(30)
                cfg    = _find_config()
                host   = cfg.get("server_ip") or ""
                port   = cfg.get("server_port") or 5033
                user   = cfg.get("e3dc_user") or ""
                pw     = cfg.get("e3dc_password") or ""
                aes_pw = cfg.get("aes_password") or pw
                if _rscp_runtime_config_complete(host, port, user, pw, aes_pw):
                    print("[OK] Konfiguration gefunden, starte RSCP Live-Dienst.")
                    break
                print("[i] Warte weiter auf vollständige E3DC-RSCP-Konfiguration in /var/www/html/data/e3dc_v4.json ...")
        else:
            print("[!] E3DC-RSCP-Ziel oder Zugangsdaten fehlen!")
            sys.exit(1)

    port = int(port)
    print(f"\nHost: {host}:{port}  Benutzer: {'gesetzt' if user else 'fehlt'}")
    if args.loops == 0:
        print(f"[Daemon] Endlosschleife, Intervall {args.interval}s")
    elif args.loops > 1:
        print(f"[N-Shot] {args.loops}x alle {args.interval}s")
    if args.write:
        print("[Write] -> /var/www/html/ramdisk/live_data_py.json")
        # Ramdisk-Vorabprüfung: Schreiben möglich?
        _rdir = '/var/www/html/ramdisk'
        if not os.path.isdir(_rdir):
            print(f"[!] Ramdisk-Verzeichnis fehlt: {_rdir}")
            print(f"[!] Erstelle Verzeichnis (kein tmpfs, aber besser als Absturz)...")
            try:
                os.makedirs(_rdir, mode=0o775, exist_ok=True)
            except Exception as _e:
                print(f"[!] Fehler beim Erstellen: {_e} – Berechtigungen prüfen!")
        elif not os.access(_rdir, os.W_OK):
            print(f"[!] Kein Schreibrecht auf {_rdir}!")
            print(f"[!] Fix: sudo chown -R pi:www-data {_rdir} && sudo chmod -R 775 {_rdir}")
    print()

    def _request_clean_shutdown(_signum, _frame):
        raise KeyboardInterrupt

    previous_sigterm_handler = signal.signal(
        signal.SIGTERM,
        _request_clean_shutdown,
    )
    try:
        run_test(
            host,
            port,
            user,
            pw,
            aes_pw,
            cfg,
            loops=args.loops,
            interval=args.interval,
            write=args.write,
        )
    except KeyboardInterrupt:
        print("\n[i] E3DC-Live-Dienst wird sauber beendet.")
    finally:
        try:
            flush_live_plausibility_event_states()
        finally:
            signal.signal(signal.SIGTERM, previous_sigterm_handler)
