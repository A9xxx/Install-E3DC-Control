#!/usr/bin/env python3
import time
import json
import os
import re
import logging
import math
import socket
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler
import paho.mqtt.client as mqtt

try:
    import fcntl
except ImportError:  # pragma: no cover - Nur nicht-POSIX Testumgebungen
    fcntl = None

try:
    from quiet_logging import ensure_utf8_stdio, install_quiet_info_filter
except ImportError:  # pragma: no cover - Paketimport
    from Installer.quiet_logging import ensure_utf8_stdio, install_quiet_info_filter
try:
    from json_cache import read_json_cached as _read_json_cached
except ImportError:  # pragma: no cover - Paketimport
    from Installer.json_cache import read_json_cached as _read_json_cached
try:
    from live_snapshot import read_runtime_live_snapshot
except ImportError:  # pragma: no cover - Paketimport
    from Installer.live_snapshot import read_runtime_live_snapshot

try:
    from data_models import parse_mqtt_vehicle_allowlist, mqtt_vehicle_record_allowed
except ImportError:
    from Installer.data_models import parse_mqtt_vehicle_allowlist, mqtt_vehicle_record_allowed

# Pfade
LOG_DIR = "/var/www/html/logs"
RAMDISK_DIR = "/var/www/html/ramdisk"
CONFIG_CACHE = "/var/www/html/ramdisk/e3dc_config_cache.json"
VEHICLES_JSON_FILE = "/var/www/html/ramdisk/vehicles.json"
STORAGE_STATE_FILE = "/var/www/html/ramdisk/storage_manager_state.json"
WB_BUDGET_FILE = "/var/www/html/ramdisk/wb_pv_budget.json"
HEIZSTAB_DATA_FILE = "/var/www/html/ramdisk/heizstab_data.json"
HA_INBOUND_FILE = "/var/www/html/ramdisk/mqtt_ha_inbound.json"
EXTERNAL_WB_FILE = "/var/www/html/ramdisk/external_wb.json"
PRICE_BOOST_PLAN_FILE = "/var/www/html/ramdisk/price_boost_plan.json"
PREDUMP_CONSUMER_PLAN_FILE = "/var/www/html/ramdisk/predump_consumer_plan.json"
AVAILABILITY_TOPIC_SUFFIX = "status/availability"
INBOUND_MAX_AGE_S = 180
MAIN_CONNECTION_GENERATION = 0
MQTT_HUB_STATUS_FILE = os.path.join(RAMDISK_DIR, "mqtt_hub_status.json")
VEHICLE_INPUT_STATUS = {"rejected": 0, "reason": None}


def _reject_vehicle_input(reason):
    VEHICLE_INPUT_STATUS["rejected"] += 1
    VEHICLE_INPUT_STATUS["reason"] = reason


def setup_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    os.makedirs(RAMDISK_DIR, exist_ok=True)
    logger = logging.getLogger("MqttHub")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.handlers.clear()
    formatter = logging.Formatter('%(asctime)s - %(message)s', datefmt='%d.%m %H:%M:%S')

    fh = RotatingFileHandler(os.path.join(LOG_DIR, "e3dc_mqtt_hub.log"), maxBytes=1024*1024, backupCount=1, encoding="utf-8")
    fh.setFormatter(formatter)
    logger.addHandler(fh)
    install_quiet_info_filter(
        logger,
        min_interval_s=900.0,
        warning_min_interval_s=30.0,
        warning_max_interval_s=3600.0,
    )
    return logger

logger = setup_logging()


def _mqtt_context_valid(refresh=False):
    """Prüft diesen Dienststamm und mindestens eine kanonische Konfigurationsquelle."""
    try:
        module_file = os.path.abspath(__file__)
        if os.path.islink(module_file) or not os.path.isfile(module_file):
            return False
        install_root = os.path.dirname(os.path.dirname(module_file))
        markers = (
            os.path.join(install_root, "VERSION"),
            os.path.join(install_root, "installer_main.py"),
            os.path.join(install_root, "Installer", "installer_config.py"),
        )
        if not all(os.path.isfile(path) and not os.path.islink(path) for path in markers):
            return False
        config_sources = (
            "/var/www/html/data/e3dc_v4.json",
            "/var/www/html/e3dc_paths.json",
            os.path.join(install_root, "e3dc.config.txt"),
            "/var/www/html/data/e3dc.config.txt",
        )
        return any(os.path.isfile(path) and not os.path.islink(path) for path in config_sources)
    except Exception:
        return False


def create_mqtt_client():
    callback_versions = getattr(mqtt, "CallbackAPIVersion", None)
    version2 = getattr(callback_versions, "VERSION2", None)
    if version2 is not None:
        try:
            return mqtt.Client(callback_api_version=version2)
        except TypeError:
            pass
    return mqtt.Client()

def mqtt_reason_success(reason_code):
    if reason_code == 0:
        return True
    try:
        return int(reason_code) == 0
    except Exception:
        return str(reason_code).strip().lower() in ("0", "success")

def split_mqtt_endpoint(endpoint, default_port=1883):
    raw = str(endpoint or "").strip()
    host, sep, port_text = raw.partition(":")
    if not sep:
        return host, default_port
    try:
        return host, int(port_text)
    except Exception:
        return host, default_port

def log_mqtt_connect_error(label, host, port, exc):
    err_no = getattr(exc, "errno", None)
    if isinstance(exc, ConnectionRefusedError) or err_no in (111, 10061):
        logger.warning(
            f"{label} auf {host}:{port} nicht erreichbar: Verbindung abgelehnt. "
            "Broker (z.B. Mosquitto) starten/installieren oder MQTT-Broker-IP in der WebUI korrigieren."
        )
    else:
        logger.error(f"{label} Verbindungsfehler auf {host}:{port}: {exc}")

def read_json_file(path, max_age_s=None):
    data = _read_json_cached(path, max_age_s=max_age_s)
    return data if isinstance(data, dict) else {}

def write_json_atomic(path, payload, ensure_ascii=False):
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    stamp = getattr(time, "time_ns", lambda: int(time.time() * 1000000000))()
    tmp = f"{path}.tmp.{os.getpid()}.{stamp}.{id(payload)}"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=ensure_ascii)
        os.chmod(tmp, 0o664)
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass


def write_mqtt_hub_status(client, wb_client, wb2_client, repeat_status=None):
    """Schreibt Lebenszeichen, Verbindungen und Wiederholung, ohne Kontodaten."""
    connections = {}
    for name, connection in (("main", client), ("wallbox1", wb_client), ("wallbox2", wb2_client)):
        try:
            connections[name] = {"connected": bool(connection.is_connected()), "reason": None} if connection is not None else {"connected": None, "reason": "Kein Client verfügbar"}
        except Exception:
            connections[name] = {"connected": None, "reason": "Verbindungszustand nicht lesbar"}
    try:
        write_json_atomic(MQTT_HUB_STATUS_FILE, {
            "updated_at": time.time(), "connections": connections, **(repeat_status or {}),
            "vehicle_input": dict(VEHICLE_INPUT_STATUS),
        })
    except Exception:
        # Die Diagnoseausgabe darf den MQTT-Hauptzyklus nicht unterbrechen.
        logger.debug("MQTT-Lebenszeichen konnte nicht geschrieben werden.")


@contextmanager
def _vehicle_store_lock():
    """Teilt mit dem Bluelink-Client dieselbe RMW-Sperre."""
    lock_path = f"{VEHICLES_JSON_FILE}.lock"
    os.makedirs(os.path.dirname(lock_path) or ".", exist_ok=True)
    descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o664)
    try:
        try:
            os.chmod(lock_path, 0o664)
        except OSError:
            pass
        if fcntl is not None:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        if fcntl is not None:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def _disabled_mqtt_config():
    return {
        "mqtt_hub_enable": "0",
        "mqtt_ha_inbound_enable": "0",
        "mqtt_hub_ip": "",
        "wb_ip": "",
        "wb2_ip": "",
        "context_valid": False,
    }


def _write_disabled_mqtt_state():
    now = int(time.time())
    write_json_atomic(
        HA_INBOUND_FILE,
        {"ts": now, "enabled": False, "context_valid": False, "sources": {}},
        ensure_ascii=False,
    )
    write_json_atomic(
        EXTERNAL_WB_FILE,
        {
            "ts": now,
            "power": None,
            "enabled": False,
            "context_valid": False,
            "state": "unknown",
            "wb1": {"power": None, "ts": now, "context_valid": False, "state": "unknown"},
            "wb2": {"power": None, "ts": now, "context_valid": False, "state": "unknown"},
        },
        ensure_ascii=False,
    )
    return False


def as_float(value, default=0.0):
    try:
        if value is None:
            return default
        if isinstance(value, bool):
            return 1.0 if value else 0.0
        return float(str(value).strip().replace(",", "."))
    except Exception:
        return default

def as_int(value, default=0):
    return int(round(as_float(value, default)))

def finite_float(value, default=None):
    try:
        val = float(str(value).strip().replace(",", "."))
        return val if math.isfinite(val) else default
    except Exception:
        return default


def _apply_vehicle_telemetry(
    vehicle,
    internal_attr,
    value,
    now_ts=None,
    retained=False,
):
    """Bindet nur einen echten MQTT-SoC an den SoC-Quellzeitpunkt."""
    if not isinstance(vehicle, dict):
        return vehicle
    now_ts = int(time.time()) if now_ts is None else int(now_ts)
    if (internal_attr == "soc" and retained
        and vehicle.get("soc_source") and vehicle.get("soc_source_ts")):
        vehicle["mqtt_retained_received_at"] = now_ts
        return vehicle
    if internal_attr == "soc":
        try:
            if isinstance(value, bool):
                raise TypeError("Bool ist kein Fahrzeug-SoC")
            soc = float(value)
            valid = math.isfinite(soc) and 0.0 <= soc <= 100.0
        except (TypeError, ValueError):
            soc = None
            valid = False
        vehicle[internal_attr] = soc if valid else None
        if retained:
            # Ein Broker-Retain belegt nur den Empfang, nicht das Alter der
            # Fahrzeugmessung. Vorhandene frischere SoC-Wahrheit bleibt daher
            # unangetastet; ein reiner Retain ist höchstens ein alter
            # Anzeigewert und nie ein Regelanker.
            source_ts = None
            vehicle["soc_source"] = "mqtt_retained"
        else:
            source_ts = now_ts if valid else None
            vehicle["soc_source"] = "mqtt"
        vehicle["soc_source_ts"] = source_ts
        vehicle["last_updated_at"] = source_ts
        vehicle["soc_rule_confirmed"] = bool(valid and not retained)
        vehicle["soc_stale"] = bool(not valid or retained)
    else:
        # Stecker, Reichweite, Ziel und Kapazität aktualisieren keinen SoC.
        vehicle[internal_attr] = value
        vehicle["telemetry_updated_at"] = now_ts
    return vehicle

def as_bool(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in ("1", "true", "yes", "ja", "on", "ein", "active", "aktiv")

def first_value(data, keys, default=None):
    for key in keys:
        if isinstance(data, dict) and key in data and data[key] is not None:
            return data[key]
    return default

def first_number(data, keys, default=0.0):
    return as_float(first_value(data, keys, default), default)


def any_true(data, keys):
    if not isinstance(data, dict):
        return False
    return any(as_bool(data.get(key)) for key in keys if key in data)


def publish_json(client, topic, payload, retain=False):
    if not _mqtt_context_valid(refresh=True):
        _write_disabled_mqtt_state()
        return False
    client.publish(topic, json.dumps(payload, ensure_ascii=False, separators=(",", ":")), retain=retain)
    return True


def publish_raw(client, topic, payload, retain=False):
    if not _mqtt_context_valid(refresh=True):
        _write_disabled_mqtt_state()
        return False
    client.publish(topic, payload, retain=retain)
    return True


def publish_retained_offline(client, availability_topic, timeout_s=5.0):
    """Publiziert und bestätigt retained offline auch nach Verlust des Laufzeitkontexts."""
    if client is None:
        return False
    try:
        info = client.publish(availability_topic, "offline", qos=1, retain=True)
        rc = getattr(info, "rc", None)
        if rc is None and isinstance(info, (tuple, list)) and info:
            rc = info[0]
        success_rc = int(getattr(mqtt, "MQTT_ERR_SUCCESS", 0))
        if rc is None or int(rc) != success_rc:
            return False
        wait_for_publish = getattr(info, "wait_for_publish", None)
        is_published = getattr(info, "is_published", None)
        if not callable(wait_for_publish) or not callable(is_published):
            return False
        try:
            wait_for_publish(timeout=float(timeout_s))
        except TypeError:
            wait_for_publish(float(timeout_s))
        return bool(is_published())
    except Exception as exc:
        logger.error(f"Retained MQTT-offline konnte nicht bestätigt werden: {exc}")
        return False


def _abort_transport_for_lwt(client):
    """Schließt ungeordnet, damit der Broker das vorkonfigurierte retained LWT sendet."""
    if client is None:
        return False
    try:
        client.loop_stop()
    except Exception:
        pass
    try:
        mqtt_socket = client.socket()
    except Exception:
        mqtt_socket = None
    if mqtt_socket is None:
        return False
    try:
        mqtt_socket.shutdown(socket.SHUT_RDWR)
    except Exception:
        pass
    try:
        mqtt_socket.close()
        return True
    except Exception:
        return False


def shutdown_mqtt_for_context_loss(client, other_clients, base_topic):
    """Sendet keinen regulären Disconnect, bevor retained offline bestätigt ist."""
    availability_topic = f"{base_topic}/{AVAILABILITY_TOPIC_SUFFIX}"
    offline_confirmed = publish_retained_offline(client, availability_topic) if client is not None else True
    if client is not None:
        if offline_confirmed:
            try:
                client.disconnect()
            except Exception as exc:
                logger.warning(f"MQTT DISCONNECT nach bestätigtem offline fehlgeschlagen: {exc}")
                _abort_transport_for_lwt(client)
            try:
                client.loop_stop()
            except Exception:
                pass
        else:
            # Ein geordneter Disconnect unterdrückt das LWT; daher ungeordnet
            # schließen, damit der Broker das bereits konfigurierte retained offline publiziert.
            _abort_transport_for_lwt(client)
    for mqtt_connection in other_clients or ():
        if mqtt_connection is None:
            continue
        try:
            mqtt_connection.disconnect()
        except Exception:
            pass
        try:
            mqtt_connection.loop_stop()
        except Exception:
            pass
    return offline_confirmed

def topic_safe(name):
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", str(name).strip().lower())
    return safe.strip("_") or "value"

def mqtt_repeat_interval_s(value):
    """Begrenzt ganze Sekunden; ungültige oder negative Werte deaktivieren."""
    try:
        interval = int(str(value).strip())
    except (TypeError, ValueError):
        return 0
    return min(3600, max(10, interval)) if interval > 0 else 0


def effective_price_releases(plan):
    """Prüft Preisfreigaben am aktuellen Fensterrand, auch bei älteren Plänen."""
    if not as_bool(plan.get("enabled")) or not is_current_window_active(plan):
        return {}
    if plan.get("tariff_axis") == "configured_recurring":
        allow = plan.get("allow")
        return allow if isinstance(allow, dict) else {}
    if not as_bool(plan.get("active")):
        return {}
    releases = plan.get("consumer_releases")
    if isinstance(releases, dict):
        return releases
    allow = plan.get("allow")
    return allow if isinstance(allow, dict) else {}


WINDOW_STATE_KEYS = ("cheap_price_active", "predump_active", "abregel_active")


BUDGET_STATE_KEYS = (
    "free_for_consumers_w", "wallbox_budget_w",
    "wallbox_allowed", "heatpump_allowed", "heater_allowed",
)


def read_mqtt_budget():
    """Bindet die Frische an die gelesenen Bytes und deren Inhaltszeit."""
    budget, meta = _read_json_cached(WB_BUDGET_FILE, max_age_s=60, with_meta=True)
    if not budget or not meta.get("usable"):
        return {}, True
    now = time.time()
    age = max(0.0, now - (meta.get("source_ts") or 0))
    try:
        stamp = float(budget.get("ts"))
        # Positive Unix-Sekunden bis jetzt; ungültige Zukunfts-/Millisekundenwerte
        # liefern keine plausible Inhaltszeit, die mtime bleibt maßgeblich.
        if not isinstance(budget.get("ts"), bool) and math.isfinite(stamp) and 0 < stamp <= now:
            age = max(age, now - stamp)
    except (TypeError, ValueError, OverflowError):
        pass
    return (budget, False) if age <= 60 else ({}, True)


def mqtt_budget_state(state, budget):
    """Eine Quelle für Budgetwerte und Freigaben auf allen MQTT-Sendewegen."""
    result = dict(state)
    score = budget.get("energy_score")
    score = score if isinstance(score, dict) else {}
    free_w = first_number(score, ("free_for_limbs_w",), first_number(budget, ("budget_w",), 0))
    wallbox_w = first_number(budget, ("budget_w",), free_w)
    predump = as_bool(budget.get("predump_active"))
    allow = budget.get("predump_allow")
    allow = allow if isinstance(allow, dict) else {}
    result.update({
        "free_for_consumers_w": as_int(free_w),
        "wallbox_budget_w": as_int(wallbox_w),
        "wallbox_allowed": bool(budget) and (
            wallbox_w >= 300 or budget.get("state") in ("run", "ok", "abregelschutz")
            or (predump and as_bool(budget.get("predump_allow_wallbox", allow.get("wallbox"))))
        ),
        "heatpump_allowed": bool(budget) and (
            free_w >= 500 or as_bool(budget.get("heatpump_boost_permission_active"))
            or (predump and as_bool(budget.get("predump_allow_heatpump", allow.get("heatpump"))))
        ),
        "heater_allowed": bool(budget) and (
            free_w >= 500
            or (predump and as_bool(budget.get("predump_allow_heater", allow.get("heater"))))
        ),
    })
    return result


def valid_window_bounds(window):
    if not isinstance(window, dict):
        return None
    try:
        start_raw, end_raw = window["start_timestamp"], window["end_timestamp"]
        if isinstance(start_raw, bool) or isinstance(end_raw, bool):
            return None
        start, end = int(start_raw), int(end_raw)
        return (start, end) if 0 < start < end else None
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def valid_price_plan(plan):
    # Der Erzeuger verwendet kein Schema-Tag: Pflichtfelder bilden das Planschema.
    if not isinstance(plan, dict) or not all(isinstance(plan.get(key), bool) for key in ("enabled", "active")):
        return False
    windows = plan.get("windows")
    active_window = plan.get("active_window")
    if windows is None:
        return valid_window_bounds(active_window) is not None
    if not isinstance(windows, list) or any(valid_window_bounds(win) is None for win in windows):
        return False
    return active_window is None or valid_window_bounds(active_window) is not None


def is_current_window_active(plan):
    try:
        if not isinstance(plan, dict):
            return False
        now_ms = int(time.time() * 1000)
        for win in plan.get("windows", []) or []:
            bounds = valid_window_bounds(win)
            if bounds and bounds[0] <= now_ms < bounds[1]:
                return True
        bounds = valid_window_bounds(plan.get("active_window"))
        return bool(bounds and bounds[0] <= now_ms < bounds[1])
    except Exception:
        return False



def update_inbound_telemetry(device, key, value, source_topic):
    if not _mqtt_context_valid(refresh=True):
        return _write_disabled_mqtt_state()

    def normalize_device_name(name):
        normalized = topic_safe(name)
        aliases = {
            "wb": "wallbox",
            "wb1": "wallbox1",
            "wb2": "wallbox2",
            "wallbox_1": "wallbox1",
            "wallbox_2": "wallbox2",
        }
        return aliases.get(normalized, normalized)

    wallbox_keys = {"power_w", "plugged", "charging", "soc", "range_km"}
    allowed = {
        "heatpump": {
            "power_w", "state", "mode", "ww_temp", "ww_target_temp", "flow_temp",
            "return_temp", "outside_temp", "heat_kw", "electric_w", "boost_active"
        },
        "heater": {"power_w", "water_temp", "target_temp", "state", "mode"},
        "wallbox": wallbox_keys,
        "wallbox1": wallbox_keys,
        "wallbox2": wallbox_keys,
        "house": {"extra_power_w"},
    }
    device = normalize_device_name(device)
    key = topic_safe(key)
    if device not in allowed or key not in allowed[device]:
        logger.warning(f"MQTT Eingangs-Topic ignoriert (nicht erlaubt): {source_topic}")
        return False

    text_keys = {"state", "mode"}
    invalid_text_payloads = {"", "unavailable", "none", "null", "nan"}
    invalid_numeric_payloads = invalid_text_payloads | {"unknown"}
    if key in text_keys:
        if value is None:
            logger.info(f"MQTT Eingangs-Topic ohne gueltigen Statuswert ignoriert: {source_topic}")
            return False
        value = str(value).strip()
        if value.lower() in invalid_text_payloads:
            logger.info(f"MQTT Eingangs-Topic ohne gueltigen Statuswert ignoriert: {source_topic}")
            return False
    elif value is None or (isinstance(value, str) and value.strip().lower() in invalid_numeric_payloads):
        logger.info(f"MQTT Eingangs-Topic ohne gueltigen Messwert ignoriert: {source_topic}")
        return False
    if key not in text_keys and isinstance(value, (int, float)) and not math.isfinite(float(value)):
        logger.info(f"MQTT Eingangs-Topic ohne endlichen Messwert ignoriert: {source_topic}")
        return False

    if device == "heatpump" and key in {"power_w", "electric_w"}:
        try:
            value = float(value) if not isinstance(value, bool) else None
        except (TypeError, ValueError):
            value = None
        if value is None or not math.isfinite(value):
            logger.info("MQTT WP-Leistung ohne endlichen Messwert ignoriert")
            return False

    data = read_json_file(HA_INBOUND_FILE)
    if not data:
        data = {"ts": int(time.time()), "sources": {}}
    data["context_valid"] = True
    data["enabled"] = True
    sources = data.setdefault("sources", {})
    now = int(time.time())
    dev = sources.setdefault(device, {})
    dev[key] = value
    dev["ts"] = now
    dev["topic"] = source_topic
    dev.setdefault("_updated", {})[key] = now
    dev.setdefault("_topics", {})[key] = source_topic
    data["ts"] = now

    try:
        os.makedirs(RAMDISK_DIR, exist_ok=True)
        write_json_atomic(HA_INBOUND_FILE, data, ensure_ascii=False)
        return True
    except Exception as e:
        logger.error(f"Fehler beim Schreiben von mqtt_ha_inbound.json: {e}")
        return False

def bind_heatpump_power_source(cfg):
    """Entfernt vor der ersten Nachricht Werte einer abgelösten Leistungsquelle."""
    data = read_json_file(HA_INBOUND_FILE)
    sources = data.get("sources", {}) if isinstance(data, dict) else {}
    source = sources.get("heatpump", {}) if isinstance(sources, dict) else {}
    if not isinstance(source, dict):
        return
    configured = str(cfg.get("wp_power_topic") or "").strip()
    base = str(cfg.get("mqtt_hub_topic") or "e3dc").strip().strip('/') or 'e3dc'
    changed = False
    for key in ("power_w", "electric_w"):
        expected = configured if configured and key == "power_w" else f"{base}/in/heatpump/{key}"
        origin = source.get("_topics", {}).get(key)
        if key in source and ((configured and key == "electric_w" and str(cfg.get("wp_type", "")).strip() != "7")
                or (origin != expected and (configured or origin is not None))):
            source.pop(key, None)
            for metadata in ("_updated", "_topics"):
                source.get(metadata, {}).pop(key, None)
            changed = True
    if changed:
        write_json_atomic(HA_INBOUND_FILE, data, ensure_ascii=False)


def heatpump_inbound_power(source, cfg):
    """Bindet die Leistung an ihre konfigurierte Quelle und Feldzeit."""
    configured = str(cfg.get("wp_power_topic") or "").strip()
    base = str(cfg.get("mqtt_hub_topic") or "e3dc").strip().strip('/') or 'e3dc'
    for key in (("power_w",) if configured else ("power_w", "electric_w")):
        expected = configured or f"{base}/in/heatpump/{key}"
        origin = source.get("_topics", {}).get(key)
        if origin != expected and (configured or origin is not None):
            continue
        stamp = source.get("_updated", {}).get(key, source.get("ts"))
        if configured and stamp is None:
            continue
        if str(cfg.get("wp_type", "")).strip() == "7":
            # Die reine Anzeige braucht Herkunft und Feldzeit auch bei festen Topics.
            strict_stamp = finite_float(source.get("_updated", {}).get(key), None)
            if (origin != expected or strict_stamp is None
                    or not 0 <= time.time() - strict_stamp < INBOUND_MAX_AGE_S):
                continue
        if stamp is not None and time.time() - as_float(stamp) >= INBOUND_MAX_AGE_S:
            continue
        value = finite_float(source.get(key), None)
        if value is not None:
            if str(cfg.get("wp_type", "")).strip() == "7" and value < 0:
                continue
            return max(0.0, value)
    return None


def handle_inbound_telemetry(base_topic, topic, payload, enabled=True):
    if not _mqtt_context_valid(refresh=True):
        return _write_disabled_mqtt_state()
    prefix = f"{base_topic}/in/"
    if not topic.startswith(prefix):
        return False
    if not enabled:
        logger.info(f"MQTT Eingangs-Telemetrie deaktiviert, Topic ignoriert: {topic}")
        return True
    parts = topic[len(prefix):].strip("/").split("/")
    if len(parts) < 2:
        return True
    device = parts[0]
    key = parts[-1]
    update_inbound_telemetry(device, key, payload, topic)
    return True

def mqtt_home_power_w(live):
    """Wählt nur einen belegten bereinigten Hauswert vor dem Rohwert."""
    binding = live.get("home_projection_binding")
    if isinstance(binding, dict) and binding.get("valid") is True:
        return first_number(
            live,
            ("home", "home_raw", "Home_Power", "Hausverbrauch", "P_Home"),
            0,
        )
    return first_number(
        live,
        ("home_raw", "Home_Power", "Hausverbrauch", "P_Home", "home"),
        0,
    )

def heatpump_ha_power(live, source, cfg):
    """Wählt eine gebundene Messquelle statt des Maximums fremder Projektionen."""
    configured = str(cfg.get("wp_power_topic") or "").strip()
    wp_type = str(cfg.get("wp_type", "0")).strip()
    if wp_type == "7":
        # Die Anzeigequelle existiert schon vor der ersten Nachricht. Es gibt
        # keinen Hersteller-/Snapshot-Ersatz und keinen Kein-Gerät-Nullwert.
        if not as_bool(cfg.get("mqtt_ha_inbound_enable", "1")):
            return None
        try:
            file_age = time.time() - os.path.getmtime(HA_INBOUND_FILE)
        except OSError:
            return None
        if not 0 <= file_age < INBOUND_MAX_AGE_S:
            return None
        return heatpump_inbound_power(source, cfg)
    # Alte Erzeuger haben kein Herkunftsfeld. Ohne eigenes Topic bleibt ihr
    # Gerätevertrag nutzbar; beim PM belegen Gültigkeit und Quelle die Herkunft.
    legacy = None
    if "wp_power_binding" not in live:
        legacy_pm = (wp_type == "6" and live.get("wp_power_valid") is True
                     and str(live.get("wp_power_source") or "").startswith("e3dc_pm"))
        if not configured or legacy_pm:
            legacy = finite_float(first_value(live, ("wp", "WP_Power", "wp_electric_w"), None), None)
        if wp_type == "6":
            return max(0.0, legacy) if legacy_pm and legacy is not None else None
    binding = live.get("wp_power_binding")
    binding = binding if isinstance(binding, dict) else {}
    origin = binding.get("source")
    value = finite_float(binding.get("power_w"), None)
    stamp = finite_float(binding.get("field_ts"), None)
    file_stamp = finite_float(binding.get("file_ts"), None)
    now = time.time()
    fresh = (binding.get("valid") is True and value is not None
             and stamp is not None and file_stamp is not None
             and 0 <= now - stamp < INBOUND_MAX_AGE_S
             and 0 <= now - file_stamp < INBOUND_MAX_AGE_S)
    # Ein ausgewählter PM bekommt keinen Ersatz aus einer anderen Quelle.
    if wp_type == "6":
        return max(0.0, value) if fresh and origin == "e3dc_pm" else None
    if fresh and origin in {"e3dc_pm", "luxtronik_live", "stiebel_live",
                            "idm_live", "dimplex_live", "shelly_live", "native_live"}:
        return max(0.0, value)
    # Kein Gerät und kein Leistungseingang bedeutet den bekannten Wert 0 W.
    address = {"0": "luxtronik_ip", "1": "idm_ip", "4": "stiebel_isg_ip", "5": "dimplex_ip"}
    enabled = (as_bool(cfg.get("luxtronik", "0"))
               or ("luxtronik" not in cfg and bool(str(cfg.get(address.get(wp_type, "")) or "").strip())))
    device = (wp_type == "6" or (wp_type in address and enabled)
              or (wp_type == "3" and (enabled or bool(str(cfg.get("shelly_3em_ip") or "").strip()))))
    inbound_enabled = as_bool(cfg.get("mqtt_ha_inbound_enable", "1"))
    direct = heatpump_inbound_power(source, cfg) if inbound_enabled else None
    if legacy is not None and device:
        return max(0.0, legacy, direct or 0.0)
    if not device and not configured and origin != "mqtt_ha" and not any(key in source for key in ("power_w", "electric_w")):
        # Ein veralteter fester MQTT-Eingang bleibt eine fehlende konfigurierte
        # Messquelle. Seine Bytes dienen hier nur zur Erkennung, nie als Wert.
        record = read_json_file(HA_INBOUND_FILE) if inbound_enabled else {}
        sources = record.get("sources", {})
        old_source = sources.get("heatpump", {}) if isinstance(sources, dict) else {}
        if not isinstance(old_source, dict) or not any(key in old_source for key in ("power_w", "electric_w")):
            return 0.0
    if not inbound_enabled:
        return None
    base = str(cfg.get("mqtt_hub_topic") or "e3dc").strip().strip('/') or 'e3dc'
    keys = ("power_w",) if configured else ("power_w", "electric_w")
    topics = {configured or f"{base}/in/heatpump/{key}" for key in keys}
    if fresh and origin == "mqtt_ha" and binding.get("topic") in topics:
        # Auch ein noch frischer Snapshot darf keine jüngere Feldmessung ersetzen.
        updated = source.get("_updated", {})
        origins = source.get("_topics", {})
        newest = max((as_float(updated.get(key, source.get("ts")), 0)
                      for key in keys if key in source
                      and origins.get(key, configured or f"{base}/in/heatpump/{key}") in topics),
                     default=0)
        if stamp >= newest:
            return max(0.0, value)
    return direct


def build_ha_state(live, cfg=None, budget_context=None):
    if not _mqtt_context_valid(refresh=True):
        _write_disabled_mqtt_state()
        return {
            "ts": int(time.time()),
            "available": False,
            "context_valid": False,
            "mqtt_inbound_fresh": False,
        }

    def fresh_source(source):
        if not isinstance(source, dict):
            return {}
        ts = as_int(source.get("ts", 0), 0)
        if ts and time.time() - ts > INBOUND_MAX_AGE_S:
            return {}
        return source

    cfg = cfg or {}
    storage_state = read_json_file(STORAGE_STATE_FILE, max_age_s=900)
    wb_budget = read_json_file(WB_BUDGET_FILE, max_age_s=180)
    heizstab = read_json_file(HEIZSTAB_DATA_FILE, max_age_s=180)
    inbound_enabled = as_bool(cfg.get("mqtt_ha_inbound_enable", "1"))
    inbound = read_json_file(HA_INBOUND_FILE, max_age_s=INBOUND_MAX_AGE_S) if inbound_enabled else {}
    if isinstance(inbound, dict) and inbound.get("context_valid") is False:
        inbound = {}
    price_boost = read_json_file(PRICE_BOOST_PLAN_FILE, max_age_s=1800)
    predump_plan = read_json_file(PREDUMP_CONSUMER_PLAN_FILE, max_age_s=180)
    inbound_sources = inbound.get("sources", {}) if isinstance(inbound.get("sources"), dict) else {}
    inbound_wp = fresh_source(inbound_sources.get("heatpump", {}))
    inbound_heater = fresh_source(inbound_sources.get("heater", {}))
    inbound_wb = fresh_source(inbound_sources.get("wallbox", {}))
    inbound_wb1 = fresh_source(inbound_sources.get("wallbox1", inbound_wb))
    inbound_wb2 = fresh_source(inbound_sources.get("wallbox2", {}))
    inbound_house = fresh_source(inbound_sources.get("house", {}))

    energy_score = {}
    if isinstance(wb_budget.get("energy_score"), dict):
        energy_score = wb_budget.get("energy_score")

    pv_w = first_number(live, ("pv", "PV_Power", "P_PV", "Solar_Power"), 0)
    grid_w = first_number(live, ("grid", "Grid_Power", "P_Grid", "Netz_Power"), 0)
    bat_w = first_number(live, ("bat", "Battery_Power", "P_Battery", "Bat_Power"), 0)
    soc = first_number(live, ("soc", "SOC", "Battery_SOC", "bat_soc"), 0)
    home_w = mqtt_home_power_w(live)
    # Nur der beleggebundene Live-Snapshot liefert Einzel- und Managersumme.
    # Die EMS-Anlagensumme und HA-Eingänge sind keine Ersatzmessungen.
    def measured_w(key, valid_key):
        value = finite_float(live.get(key))
        return value if (live.get("wallbox_snapshot_valid") is True and live.get(valid_key) is True
                         and value is not None and value >= 0) else None

    wb1_w = measured_w("wb", "wb_power_valid")
    wb2_w = measured_w("wb2", "wb2_power_valid")
    wallbox_w = measured_w("wallbox_total_w", "wallbox_total_valid")
    ems_w = finite_float(live.get("wallbox_ems_w"))
    wp_w = heatpump_ha_power(live, inbound_wp, cfg)
    heater_w = max(first_number(live, ("hs_power", "Heizstab_Power", "heizstab_power"), 0), first_number(inbound_heater, ("power_w",), 0))
    price_ct = first_number(live, ("price_ct", "strompreis_ct", "price"), 0)
    if home_w <= 0 and first_number(inbound_house, ("extra_power_w",), 0) > 0:
        home_w = first_number(inbound_house, ("extra_power_w",), 0)

    free_for_limbs_w = first_number(
        live,
        ("free_for_limbs_w", "wb_budget_w"),
        first_number(energy_score, ("free_for_limbs_w",), first_number(wb_budget, ("budget_w",), 0)),
    )
    grid_export_w = max(0, -grid_w)
    grid_import_w = max(0, grid_w)
    surplus_w = max(0, first_number(energy_score, ("pv_surplus_w",), grid_export_w))

    storage_mode = str(first_value(live, ("storage_state",), first_value(storage_state, ("state",), "")) or "")
    storage_reason = str(first_value(live, ("storage_reason",), first_value(storage_state, ("reason",), "")) or "")
    storage_target_soc = first_number(
        live,
        ("target_soc", "storage_target_soc", "soll_soc_now"),
        first_number(storage_state, ("target_soc", "ziel_soc", "soll_soc"), 0),
    )

    predump_active = (
        storage_mode == "pre_discharge"
        or as_bool(first_value(wb_budget, ("predump_active",), False))
        or as_bool(first_value(predump_plan, ("active",), False))
    )
    abregel_active = storage_mode == "abregelschutz" or "ABREGELSCHUTZ" in storage_reason.upper()
    cheap_price_active = (
        as_bool(price_boost.get("enabled"))
        and (price_boost.get("tariff_axis") == "configured_recurring"
             or as_bool(price_boost.get("active")))
        and is_current_window_active(price_boost)
    ) if valid_price_plan(price_boost) else (
        as_bool(live.get("cheap_grid_boost_active"))
        and is_current_window_active({
            "active_window": live.get("cheap_grid_boost_window") or live.get("active_window")
        })
    )

    price_allow = effective_price_releases(price_boost)
    predump_allow = predump_plan.get("allow", {}) if isinstance(predump_plan.get("allow"), dict) else {}
    wb_state = str(first_value(live, ("wb_budget_state",), first_value(wb_budget, ("state",), "")) or "")

    wallbox_allowed = (
        free_for_limbs_w >= 300
        or as_bool(first_value(price_allow, ("wallbox",), False))
        or (predump_active and as_bool(first_value(predump_allow, ("wallbox",), False)))
        or wb_state in ("run", "ok", "abregelschutz")
    )
    heatpump_allowed = (
        free_for_limbs_w >= 500
        or as_bool(first_value(price_allow, ("heatpump",), False))
        or (predump_active and as_bool(first_value(predump_allow, ("heatpump",), False)))
        or as_bool(first_value(live, ("wp_boost_active",), False))
        or as_bool(first_value(live, ("wp_price_boost",), False))
    )
    heater_allowed = (
        free_for_limbs_w >= 500
        or as_bool(first_value(price_allow, ("heater",), False))
        or (predump_active and as_bool(first_value(predump_allow, ("heater",), False)))
        or as_bool(first_value(heizstab, ("hs_auto_mode", "predump_heater_active"), False))
    )

    wallbox_plugged = (
        any_true(
            live,
            (
                "wb_locked",
                "wb2_locked",
                "wb_plug_state",
                "wb2_plug_state",
            ),
        )
        or as_bool(first_value(inbound_wb1, ("plugged",), False))
        or as_bool(first_value(inbound_wb2, ("plugged",), False))
    )
    wallbox_charging = (
        any_true(
            live,
            (
                "wb_charging",
                "wb2_charging",
                "wb_charge_state",
                "wb2_charge_state",
            ),
        )
        or as_bool(first_value(inbound_wb1, ("charging",), False))
        or as_bool(first_value(inbound_wb2, ("charging",), False))
    )
    v2h_state = live.get("v2h") if isinstance(live.get("v2h"), dict) else {}

    state = {
        "ts": int(time.time()),
        "source": "e3dc_mqtt_hub",
        "available": True,
        "context_valid": True,
        "pv_w": as_int(pv_w),
        "grid_w": as_int(grid_w),
        "grid_export_w": as_int(grid_export_w),
        "grid_import_w": as_int(grid_import_w),
        "house_w": as_int(home_w),
        "battery_w": as_int(bat_w),
        "battery_soc": round(soc, 1),
        "wallbox_w": as_int(wallbox_w) if wallbox_w is not None else None,
        "wallbox1_w": as_int(wb1_w) if wb1_w is not None else None,
        "wallbox2_w": as_int(wb2_w) if wb2_w is not None else None,
        "wallbox_ems_w": as_int(ems_w) if ems_w is not None and ems_w >= 0 else None,
        "wallbox_power_valid": wallbox_w is not None,
        "wallbox1_power_valid": wb1_w is not None,
        "wallbox2_power_valid": wb2_w is not None,
        "wallbox_power_reason": live.get("wallbox_total_reason") or "measurement_missing",
        "wallbox1_power_reason": live.get("wb_power_reason") or "measurement_missing",
        "wallbox2_power_reason": live.get("wb2_power_reason") or "measurement_missing",
        "wallbox_plugged": wallbox_plugged,
        "wallbox_charging": wallbox_charging,
        "wallbox_allowed": wallbox_allowed,
        "wallbox_budget_w": as_int(free_for_limbs_w),
        "heatpump_w": as_int(wp_w) if wp_w is not None else None,
        "heatpump_power_reason": None if wp_w is not None else "Keine frische Leistung einer gebundenen Quelle",
        "heatpump_allowed": heatpump_allowed,
        "heater_w": as_int(heater_w),
        "heater_allowed": heater_allowed,
        "available_surplus_w": as_int(surplus_w),
        "free_for_consumers_w": as_int(free_for_limbs_w),
        "storage_mode": storage_mode,
        "storage_reason": storage_reason,
        "storage_target_soc": round(storage_target_soc, 1),
        "predump_active": predump_active,
        "abregel_active": abregel_active,
        "cheap_price_active": cheap_price_active,
        "price_ct": round(price_ct, 3),
        "v2h_allowed": as_bool(first_value(v2h_state, ("allowed",), first_value(live, ("v2h_allowed",), False))),
        "v2h_read_only": as_bool(first_value(v2h_state, ("read_only",), True)),
        "v2h_monitoring": as_bool(first_value(v2h_state, ("monitoring",), False)),
        "v2h_active": as_bool(first_value(v2h_state, ("active",), False)),
        "v2h_detected_discharge": as_bool(first_value(v2h_state, ("detected_discharge",), False)),
        "v2h_reason": str(first_value(v2h_state, ("reason",), "") or ""),
        "wp_mode_text": str(first_value(live, ("wp_mode_text",), first_value(inbound_wp, ("mode", "state"), ""))),
        "wp_ww_temp": first_value(live, ("wp_ww_temp",), first_value(inbound_wp, ("ww_temp",), None)),
        "wp_rl_temp": first_value(live, ("wp_rl_temp",), first_value(inbound_wp, ("return_temp",), None)),
        "wp_vl_temp": first_value(live, ("wp_vl_temp",), first_value(inbound_wp, ("flow_temp",), None)),
        "heater_water_temp": first_value(live, ("elwa_water_temp_c", "hs_water_temp_c"), first_value(inbound_heater, ("water_temp",), first_value(heizstab, ("elwa_water_temp_c",), None))),
        "mqtt_inbound_fresh": bool(inbound),
    }
    if mqtt_repeat_interval_s(cfg.get("mqtt_hub_repeat_interval_s", "0")):
        budget, _ = budget_context if budget_context is not None else read_mqtt_budget()
        state = mqtt_budget_state(state, budget)
    return state

def read_config():
    if not _mqtt_context_valid(refresh=True):
        _write_disabled_mqtt_state()
        return _disabled_mqtt_config()
    default_v4_file = "/var/www/html/data/e3dc_v4.json"
    try:
        if os.path.exists(CONFIG_CACHE):
            with open(CONFIG_CACHE, 'r') as f:
                cache = json.load(f)
            if isinstance(cache, dict) and isinstance(cache.get('config'), dict):
                cache_mtime = str(cache.get('mtime', ''))
                v4_mtime = str(int(os.path.getmtime(default_v4_file))) if os.path.exists(default_v4_file) else ''
                if cache_mtime and cache_mtime == v4_mtime:
                    return cache.get('config', {})
    except: pass
    # Fallback: direkt aus Dateisystem lesen (Pfade dynamisch!)
    config = {}
    import sys, os as _os
    _sdir = _os.path.dirname(_os.path.abspath(__file__))
    _repo_root = _os.path.dirname(_sdir)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)
    from Installer.utils import get_paths as _gp
    _paths = _gp()
    install_path = _paths['install_path']
    data_dir = _paths['data_dir']

    # Erst V4 JSON lesen (neue Quelle), dann Legacy e3dc.config.txt als Fallback
    v4_file = os.path.join(data_dir, 'e3dc_v4.json')
    if os.path.exists(v4_file):
        try:
            with open(v4_file, 'r') as f:
                config = json.load(f)
        except: pass

    if not config:
        # Legacy: e3dc.config.txt (nur wenn V4 leer oder nicht vorhanden)
        cfg_file = os.path.join(install_path, 'e3dc.config.txt')
        if not os.path.exists(cfg_file):
            cfg_file = '/var/www/html/data/e3dc.config.txt'
        try:
            with open(cfg_file, 'r') as f:
                for line in f:
                    if '=' in line and not line.strip().startswith('#'):
                        k, v = line.split('=', 1)
                        config[k.strip().lower()] = v.strip().strip('"').strip("'")
        except: pass
    return config

def send_ha_discovery(client, base_topic):
    """Sendet Auto-Discovery Payloads an Home Assistant."""
    if not _mqtt_context_valid(refresh=True):
        return _write_disabled_mqtt_state()
    logger.info("Sende Home Assistant Auto-Discovery Konfigurationen...")
    state_topic = f"{base_topic}/ha/state"
    availability_topic = f"{base_topic}/{AVAILABILITY_TOPIC_SUFFIX}"
    device = {
        "identifiers": ["e3dc_control_ems"],
        "name": "E3DC-Control EMS",
        "manufacturer": "A9x / E3DC-Control",
        "model": "Native Python EMS"
    }

    sensors = [
        {"id": "pv_power", "name": "PV Leistung", "unit": "W", "class": "power", "key": "pv_w"},
        {"id": "grid_power", "name": "Netz Leistung", "unit": "W", "class": "power", "key": "grid_w"},
        {"id": "grid_export", "name": "Netzeinspeisung", "unit": "W", "class": "power", "key": "grid_export_w"},
        {"id": "grid_import", "name": "Netzbezug", "unit": "W", "class": "power", "key": "grid_import_w"},
        {"id": "home_power", "name": "Hausverbrauch", "unit": "W", "class": "power", "key": "house_w"},
        {"id": "battery_power", "name": "Batterie Leistung", "unit": "W", "class": "power", "key": "battery_w"},
        {"id": "battery_soc", "name": "Batterie SoC", "unit": "%", "class": "battery", "key": "battery_soc"},
        {"id": "wallbox_power", "name": "Wallbox Leistung", "unit": "W", "class": "power", "key": "wallbox_w"},
        {"id": "wallbox_budget", "name": "Wallbox Freigabe-Budget", "unit": "W", "class": "power", "key": "wallbox_budget_w"},
        {"id": "heatpump_power", "name": "Wärmepumpen Leistung", "unit": "W", "class": "power", "key": "heatpump_w"},
        {"id": "heater_power", "name": "Heizstab Leistung", "unit": "W", "class": "power", "key": "heater_w"},
        {"id": "available_surplus", "name": "Verfügbarer Überschuss", "unit": "W", "class": "power", "key": "available_surplus_w"},
        {"id": "free_for_consumers", "name": "Freigabe Verbraucher", "unit": "W", "class": "power", "key": "free_for_consumers_w"},
        {"id": "storage_target_soc", "name": "Speicher Ziel-SoC", "unit": "%", "class": "battery", "key": "storage_target_soc"},
        {"id": "strompreis", "name": "Aktueller Strompreis", "unit": "ct/kWh", "class": "monetary", "key": "price_ct"},
        {"id": "wp_ww_temp", "name": "Warmwasser Ist", "unit": "°C", "class": "temperature", "key": "wp_ww_temp"},
        {"id": "wp_vl_temp", "name": "WP Vorlauf", "unit": "°C", "class": "temperature", "key": "wp_vl_temp"},
        {"id": "wp_rl_temp", "name": "WP Rücklauf", "unit": "°C", "class": "temperature", "key": "wp_rl_temp"},
        {"id": "heater_water_temp", "name": "Heizstab Wasser", "unit": "°C", "class": "temperature", "key": "heater_water_temp"},
        {"id": "storage_mode", "name": "Speicher Modus", "unit": "", "class": None, "key": "storage_mode"},
    ]

    for s in sensors:
        topic = f"homeassistant/sensor/e3dc_control/{s['id']}/config"
        payload = {
            "name": s['name'],
            "state_topic": state_topic,
            "value_template": "{{ value_json.%s | default('unknown') }}" % s["key"],
            "unique_id": f"e3dc_ctrl_{s['id']}",
            "availability_topic": availability_topic,
            "payload_available": "online",
            "payload_not_available": "offline",
            "device": device
        }
        if s['unit']:
            payload["unit_of_measurement"] = s['unit']
        if s.get("class"):
            payload["device_class"] = s["class"]
        if s.get("class") in ("power", "battery", "temperature", "monetary"):
            payload["state_class"] = "measurement"
        publish_json(client, topic, payload, retain=True)

    binary_sensors = [
        {"id": "wallbox_allowed", "name": "Wallbox Freigabe", "key": "wallbox_allowed"},
        {"id": "wallbox_plugged", "name": "Wallbox Fahrzeug verbunden", "key": "wallbox_plugged"},
        {"id": "wallbox_charging", "name": "Wallbox lädt", "key": "wallbox_charging"},
        {"id": "heatpump_allowed", "name": "Wärmepumpe Freigabe", "key": "heatpump_allowed"},
        {"id": "heater_allowed", "name": "Heizstab Freigabe", "key": "heater_allowed"},
        {"id": "predump_active", "name": "Pre-Dump aktiv", "key": "predump_active"},
        {"id": "abregel_active", "name": "Abregelschutz aktiv", "key": "abregel_active"},
        {"id": "cheap_price_active", "name": "Preisfenster aktiv", "key": "cheap_price_active"},
        {"id": "v2h_allowed", "name": "V2H/V2G erlaubt (Read-only)", "key": "v2h_allowed"},
        {"id": "v2h_monitoring", "name": "V2H/V2G Beobachtung aktiv", "key": "v2h_monitoring"},
        {"id": "v2h_active", "name": "V2H/V2G Steuerung aktiv (Read-only)", "key": "v2h_active"},
        {"id": "v2h_detected_discharge", "name": "V2H/V2G Entladung erkannt", "key": "v2h_detected_discharge"},
    ]
    for s in binary_sensors:
        topic = f"homeassistant/binary_sensor/e3dc_control/{s['id']}/config"
        payload = {
            "name": s["name"],
            "state_topic": state_topic,
            "value_template": "{{ 'ON' if value_json.%s else 'OFF' }}" % s["key"],
            "payload_on": "ON",
            "payload_off": "OFF",
            "unique_id": f"e3dc_ctrl_{s['id']}",
            "availability_topic": availability_topic,
            "payload_available": "online",
            "payload_not_available": "offline",
            "device": device,
        }
        publish_json(client, topic, payload, retain=True)

def on_connect(client, userdata, flags, reason_code, properties=None):
    global MAIN_CONNECTION_GENERATION
    if not _mqtt_context_valid(refresh=True):
        _write_disabled_mqtt_state()
        return
    if mqtt_reason_success(reason_code):
        MAIN_CONNECTION_GENERATION += 1
        logger.info("MQTT verbunden. Abonniere Fahrzeug- und HA/ioBroker-Topics...")
        base_topic = str(userdata.get('base_topic', 'e3dc') or 'e3dc').strip().strip('/') or 'e3dc'
        # Hört auf alle Fahrzeuge nach dem Muster: e3dc/vehicle/<NAME>/<ATTRIBUT>
        client.subscribe(f"{base_topic}/vehicle/#")
        # Kontrollierte HA/ioBroker-Telemetrie: keine Befehle, nur Allowlist-Werte.
        client.subscribe(f"{base_topic}/in/#")
        logger.info(
            "Abonniere HA/ioBroker Eingangs-Telemetrie: %s/in/# "
            "(u.a. wallbox/power_w, wallbox2/power_w)" % base_topic
        )

        wp_power_topic = userdata.get('wp_power_topic', '')
        if wp_power_topic:
            client.subscribe(wp_power_topic)
            logger.info("WP-Leistungs-Topic abonniert; bei reiner MQTT-Anzeige bleibt electric_w ein separater COP-Eingang")

        # Fallback für ein spezifisches, in der Config definiertes Topic (z.B. EVCC direkt)
        for key in ['sub_topic', 'sub_topic2']:
            st = userdata.get(key, '')
            if st:
                client.subscribe(st)
                logger.info("Abonniere SoC Topic auf Broker (konfigurierter Eingang)")
    else:
        logger.error(f"MQTT Verbindungsfehler, RC: {reason_code}")

def on_message(client, userdata, msg):
    if not _mqtt_context_valid(refresh=True):
        _write_disabled_mqtt_state()
        return
    topic = msg.topic
    base_topic = userdata.get('base_topic', 'e3dc')
    sub_topic = userdata.get('sub_topic', '')
    sub_topic2 = userdata.get('sub_topic2', '')
    allowed, valid = parse_mqtt_vehicle_allowlist(read_config().get("mqtt_vehicle_allowlist"))
    # Ohne Liste bleibt die generische Zuordnung vor den dedizierten Topics.
    # Mit Liste behält ein dediziertes Topic auch bei Überlappung seinen Namen.
    dedicated = bool(allowed is not None and topic and topic in (sub_topic, sub_topic2))
    match = re.fullmatch(rf"{re.escape(base_topic)}/vehicle/([^/]+)/([^/]+)", topic)
    generic = bool(match and not dedicated)
    if generic:
        if not valid or (allowed is not None and match.group(1) not in allowed):
            _reject_vehicle_input("invalid_allowlist" if not valid else "not_allowed")
            return
    wp_power_topic = str(userdata.get('wp_power_topic') or '').strip()
    base_topic = userdata.get('base_topic', 'e3dc')
    # Exaktes Routing vor /in/: auch ein dort liegendes eigenes Topic ersetzt beide Aliase.
    if wp_power_topic and topic == wp_power_topic:
        if userdata.get('inbound_enable', True):
            try:
                value = float(msg.payload.decode('utf-8').strip())
            except (ValueError, UnicodeError):
                value = None
            if value is not None and math.isfinite(value):
                update_inbound_telemetry('heatpump', 'power_w', value, topic)
            else:
                logger.info("MQTT WP-Leistung ohne endlichen Messwert ignoriert")
        return
    if wp_power_topic and (topic == f"{base_topic}/in/heatpump/power_w"
            or (topic == f"{base_topic}/in/heatpump/electric_w"
                and str(read_config().get("wp_type", "")).strip() != "7")):
        logger.debug("Fester WP-Leistungseingang ersetzt, Nachricht ignoriert")
        return
    try:
        payload = msg.payload.decode('utf-8').strip()
    except:
        return

    try:
        val = float(payload)
        if not math.isfinite(val):
            logger.info("MQTT Topic mit NaN/Inf ignoriert")
            return
    except:
        if payload.lower() in ['true', 'on', '1']: val = True
        elif payload.lower() in ['false', 'off', '0']: val = False
        else: val = payload

    base_topic = userdata.get('base_topic', 'e3dc')
    sub_topic = userdata.get('sub_topic', '')
    sub_topic2 = userdata.get('sub_topic2', '')

    if handle_inbound_telemetry(base_topic, topic, val, userdata.get('inbound_enable', True)):
        return

    # Format: e3dc/vehicle/tesla/soc
    match = re.match(rf"^{re.escape(base_topic)}/vehicle/([^/]+)/([^/]+)$", topic)
    if match and not dedicated:
        v_id = match.group(1)
        attr = match.group(2).lower()
    elif sub_topic and topic == sub_topic:
        v_id = userdata.get('sub_topic_name', 'Mqtt_car')
        attr = "soc"
    elif sub_topic2 and topic == sub_topic2:
        v_id = userdata.get('sub_topic_name2', 'Mqtt_car2')
        attr = "soc"
    else:
        return

    attr_map = {"soc": "soc", "plugged": "is_plugged_in", "range": "range_km", "target": "target_soc", "capacity": "capacity"}
    internal_attr = attr_map.get(attr)
    if not internal_attr:
        return

    try:
        with _vehicle_store_lock():
            old_data = {"ts": int(time.time()), "vehicles": []}
            try:
                if os.path.exists(VEHICLES_JSON_FILE):
                    with open(VEHICLES_JSON_FILE, "r") as f:
                        loaded = json.load(f)
                    if isinstance(loaded, dict):
                        old_data = loaded
            except Exception:
                pass

            vehicles = old_data.get("vehicles", [])
            if not isinstance(vehicles, list):
                vehicles = []
            target_v = next(
                (v for v in vehicles if isinstance(v, dict) and v.get("id") == v_id),
                None,
            )
            if generic and allowed is not None and target_v and (
                target_v.get("mqtt_vehicle_origin") == "dedicated"
                or str(target_v.get("soc_source") or target_v.get("source") or "").lower()
                not in ("", "mqtt", "mqtt_retained", "legacy_vehicle_unknown")
            ):
                # Gemeinsame IDs verleihen einem Eingang keine fremde Schreibhoheit.
                _reject_vehicle_input("source_conflict")
                return
            if not target_v:
                target_v = {
                    "id": v_id,
                    "name": v_id.capitalize(),
                    "is_plugged_in": True,
                }
                vehicles.append(target_v)

            now_ts = int(time.time())
            previous_source = target_v.get("soc_source_ts"), target_v.get("soc_source")
            _apply_vehicle_telemetry(
                target_v,
                internal_attr,
                val,
                now_ts,
                retained=bool(getattr(msg, "retain", False)),
            )

            # Retained darf die Herkunft eines unveränderten SoC nicht umetikettieren.
            legacy_overlap = allowed is None and bool(topic and topic in (sub_topic, sub_topic2)) and bool(match)
            if not legacy_overlap and ((internal_attr == "soc" and (not bool(getattr(msg, "retain", False)) or previous_source != (
                    target_v.get("soc_source_ts"), target_v.get("soc_source")))) or not target_v.get("soc_source")):
                target_v["mqtt_vehicle_origin"] = "generic" if generic else "dedicated"
                target_v["mqtt_vehicle_id"] = v_id

            if internal_attr == "soc" and "name" not in target_v:
                target_v["name"] = v_id.capitalize()

            old_data["vehicles"] = vehicles
            old_data["ts"] = now_ts
            os.makedirs(RAMDISK_DIR, exist_ok=True)
            write_json_atomic(VEHICLES_JSON_FILE, old_data)
    except Exception as e:
        logger.error("Fehler beim Schreiben der vehicles.json")

def on_wb_message(client, userdata, msg):
    if not _mqtt_context_valid(refresh=True):
        _write_disabled_mqtt_state()
        return
    try:
        payload = msg.payload.decode('utf-8').strip()
        topic = msg.topic

        # --- NEU: Prüfe ob dieses Topic eigentlich ein SoC-Topic ist ---
        sub_topic = userdata.get('sub_topic', '')
        sub_topic2 = userdata.get('sub_topic2', '')

        if (sub_topic and topic == sub_topic) or (sub_topic2 and topic == sub_topic2):
             on_message(client, userdata, msg)
             return

        wb_id = userdata.get('wb_id', 'wb1')
        power = None

        if payload.startswith('{') and payload.endswith('}'):
            try:
                data = json.loads(payload)
                data_lower = {k.lower(): v for k, v in data.items()}
                for key in ['power', 'p', 'total_power', 'watt', 'w', 'power_w']:
                    if key in data_lower:
                        power = finite_float(data_lower[key])
                        break
            except: pass

        if power is None:
            power = finite_float(payload)

        if power is None: return
        measure_power_raw = power
        power = max(0.0, power)

        ext_wb_file = EXTERNAL_WB_FILE
        os.makedirs(RAMDISK_DIR, exist_ok=True)
        all_wb_data = {
            "context_valid": True,
            "enabled": True,
            "wb1": {"power": None, "ts": 0, "context_valid": False},
            "wb2": {"power": None, "ts": 0, "context_valid": False},
        }
        try:
            if os.path.exists(ext_wb_file):
                with open(ext_wb_file, 'r') as f:
                    old_data = json.load(f)
                    if "wb1" in old_data: all_wb_data.update(old_data)
                    else: all_wb_data["wb1"] = old_data
        except: pass

        all_wb_data["context_valid"] = True
        all_wb_data["enabled"] = True
        all_wb_data[wb_id] = {
            "power": power,
            "measure_power_raw": measure_power_raw,
            "ts": int(time.time()),
            "topic": topic,
            "source": "direct_mqtt",
            "context_valid": True,
        }
        all_wb_data["power"] = all_wb_data["wb1"]["power"]
        all_wb_data["ts"] = all_wb_data["wb1"]["ts"]
        all_wb_data["source"] = "direct_mqtt"

        write_json_atomic(ext_wb_file, all_wb_data)

        inbound_device = "wallbox2" if wb_id == "wb2" else "wallbox1"
        update_inbound_telemetry(inbound_device, "power_w", power, topic)
        if power > 50:
            update_inbound_telemetry(inbound_device, "charging", True, topic)
    except Exception as e:
        logger.error(f"Fehler in on_wb_message: {e}")

def main():
    ensure_utf8_stdio()
    if not _mqtt_context_valid(refresh=True):
        _write_disabled_mqtt_state()
        logger.error("MQTT-Hub gesperrt: Installationskontext ist nicht vertrauenswuerdig.")
        return
    cfg = read_config()
    broker_ip = cfg.get('mqtt_hub_ip', '127.0.0.1')
    broker_port = int(cfg.get('mqtt_hub_port', 1883))
    user = cfg.get('mqtt_hub_user', '')
    password = cfg.get('mqtt_hub_pass', '')
    base_topic = str(cfg.get('mqtt_hub_topic', 'e3dc') or 'e3dc').strip().strip('/') or 'e3dc'
    sub_topic = cfg.get('mqtt_hub_sub_soc_topic', '')
    sub_topic_name = cfg.get('mqtt_hub_sub_soc_name', 'Mqtt_car')
    sub_topic2 = cfg.get('mqtt_hub_sub_soc_topic_2', '')
    sub_topic_name2 = cfg.get('mqtt_hub_sub_soc_name_2', 'Mqtt_car2')
    inbound_enable = as_bool(cfg.get('mqtt_ha_inbound_enable', '1'))
    wp_power_topic = str(cfg.get('wp_power_topic') or '').strip()
    bind_heatpump_power_source(cfg)
    repeat_interval = mqtt_repeat_interval_s(cfg.get('mqtt_hub_repeat_interval_s', 0))

    wb_ip = cfg.get('wb_ip', '')
    wb_topic = cfg.get('wb_topic', '')
    wb_user = cfg.get('wb_user', '')
    wb_pass = cfg.get('wb_pass', '')

    wb2_ip = cfg.get('wb2_ip', '')
    wb2_topic = cfg.get('wb2_topic', '')
    wb2_user = cfg.get('wb2_user', '')
    wb2_pass = cfg.get('wb2_pass', '')

    has_main_broker = bool(broker_ip and broker_ip != '0.0.0.0')
    has_wb_broker = bool(wb_ip and wb_ip != '0.0.0.0' and wb_topic)
    has_wb2_broker = bool(wb2_ip and wb2_ip != '0.0.0.0' and wb2_topic)

    if not has_main_broker and not has_wb_broker and not has_wb2_broker:
        logger.warning("Kein MQTT Broker in der Config definiert. Beende Dienst.")
        return

    def connect_main_mqtt_client():
        if not _mqtt_context_valid(refresh=True):
            _write_disabled_mqtt_state()
            return None
        logger.info(f"Verbinde zu MQTT Broker auf {broker_ip}:{broker_port}...")
        mqtt_client = create_mqtt_client()
        mqtt_client.user_data_set({'base_topic': base_topic, 'sub_topic': sub_topic, 'sub_topic2': sub_topic2, 'sub_topic_name': sub_topic_name, 'sub_topic_name2': sub_topic_name2, 'inbound_enable': inbound_enable, 'wp_power_topic': wp_power_topic})
        mqtt_client.on_connect = on_connect
        mqtt_client.on_message = on_message
        mqtt_client.will_set(f"{base_topic}/{AVAILABILITY_TOPIC_SUFFIX}", "offline", qos=1, retain=True)
        if user: mqtt_client.username_pw_set(user, password)

        try:
            mqtt_client.connect(broker_ip, broker_port, 60)
            mqtt_client.loop_start()
            publish_raw(
                mqtt_client,
                f"{base_topic}/{AVAILABILITY_TOPIC_SUFFIX}",
                "offline",
                retain=True,
            )
            send_ha_discovery(mqtt_client, base_topic)
            return mqtt_client
        except Exception as e:
            log_mqtt_connect_error("MQTT Broker", broker_ip, broker_port, e)
            try:
                mqtt_client.loop_stop()
            except Exception:
                pass
            return None

    client = connect_main_mqtt_client() if has_main_broker else None
    next_main_retry = time.time() + 60 if has_main_broker and client is None else 0

    wb_client = None
    wb2_client = None

    if has_wb_broker:
        if not _mqtt_context_valid(refresh=True):
            _write_disabled_mqtt_state()
            return
        wb_host, wb_port = split_mqtt_endpoint(wb_ip)
        logger.info(f"Verbinde zu Wallbox 1 MQTT Broker auf {wb_host}:{wb_port} (Topic: {wb_topic})...")
        wb_client = create_mqtt_client()
        wb_client.user_data_set({'wb_id': 'wb1', 'sub_topic': sub_topic, 'sub_topic2': sub_topic2, 'sub_topic_name': sub_topic_name, 'sub_topic_name2': sub_topic_name2, 'base_topic': base_topic})
        wb_client.on_message = on_wb_message
        if wb_user:
            wb_client.username_pw_set(wb_user, wb_pass)
        try:
            wb_client.connect(wb_host, wb_port, 60)
            wb_client.subscribe(wb_topic)
            if sub_topic: wb_client.subscribe(sub_topic)
            if sub_topic2: wb_client.subscribe(sub_topic2)
            wb_client.loop_start()
        except Exception as e:
            log_mqtt_connect_error("Wallbox 1 MQTT Broker", wb_host, wb_port, e)

    if has_wb2_broker:
        if not _mqtt_context_valid(refresh=True):
            _write_disabled_mqtt_state()
            return
        wb2_host, wb2_port = split_mqtt_endpoint(wb2_ip)
        logger.info(f"Verbinde zu Wallbox 2 MQTT Broker auf {wb2_host}:{wb2_port} (Topic: {wb2_topic})...")
        wb2_client = create_mqtt_client()
        wb2_client.user_data_set({'wb_id': 'wb2', 'sub_topic': sub_topic, 'sub_topic2': sub_topic2, 'sub_topic_name': sub_topic_name, 'sub_topic_name2': sub_topic_name2, 'base_topic': base_topic})
        wb2_client.on_message = on_wb_message
        if wb2_user:
            wb2_client.username_pw_set(wb2_user, wb2_pass)
        try:
            wb2_client.connect(wb2_host, wb2_port, 60)
            wb2_client.subscribe(wb2_topic)
            if sub_topic: wb2_client.subscribe(sub_topic)
            if sub_topic2: wb2_client.subscribe(sub_topic2)
            wb2_client.loop_start()
        except Exception as e:
            log_mqtt_connect_error("Wallbox 2 MQTT Broker", wb2_host, wb2_port, e)

    last_data = ""
    last_ha_state = ""
    last_individual = {}
    live_source_available = None
    observed_connection_generation = -1
    next_status_at = 0.0
    last_sent = {}
    last_ha_sent = None
    last_suppressed_at = None
    repeat_status = {
        "repeat_interval_s": repeat_interval,
        "repeats_sent": 0,
        "repeats_suppressed_stale": 0,
        "repeats_budget_stale": 0,
        "last_repeat_ts": None,
    }
    while True:
        if not _mqtt_context_valid(refresh=True):
            _write_disabled_mqtt_state()
            offline_confirmed = shutdown_mqtt_for_context_loss(
                client,
                (wb_client, wb2_client),
                base_topic,
            )
            if not offline_confirmed:
                logger.critical(
                    "MQTT-Kontextverlust: retained offline nicht direkt bestätigt; "
                    "Transport ungraceful für retained LWT geschlossen."
                )
            logger.error("MQTT-Hub beendet: Installationskontext ist nicht mehr vertrauenswuerdig.")
            return
        if has_main_broker and client is None and time.time() >= next_main_retry:
            client = connect_main_mqtt_client()
            next_main_retry = time.time() + 60 if client is None else 0
            if client is not None:
                live_source_available = None
                observed_connection_generation = -1
                last_data = ""
                last_ha_state = ""
                last_individual = {}
        if client:
            try:
                if observed_connection_generation != MAIN_CONNECTION_GENERATION:
                    observed_connection_generation = MAIN_CONNECTION_GENERATION
                    live_source_available = None
                    last_data = ""
                    last_ha_state = ""
                    last_individual = {}
                live_json = read_runtime_live_snapshot(
                    live_max_age_s=15.0,
                    wallbox_max_age_s=30.0,
                    web_snapshot_max_age_s=180.0,
                    require_control_valid=True,
                    include_web_projection=True,
                )
                cycle_now = time.monotonic()
                repeat_due = bool(repeat_interval and (
                    (last_ha_sent is not None and cycle_now - last_ha_sent >= repeat_interval)
                    or any(cycle_now - sent >= repeat_interval for sent in last_sent.values())
                ))
                if not live_json:
                    if live_source_available is not False:
                        publish_raw(
                            client,
                            f"{base_topic}/{AVAILABILITY_TOPIC_SUFFIX}",
                            "offline",
                            retain=True,
                        )
                    live_source_available = False
                    last_data = ""
                    if repeat_due and (last_suppressed_at is None
                                       or cycle_now - last_suppressed_at >= repeat_interval):
                        repeat_status["repeats_suppressed_stale"] += 1
                        last_suppressed_at = cycle_now
                else:
                    if live_source_available is not True:
                        publish_raw(
                            client,
                            f"{base_topic}/{AVAILABILITY_TOPIC_SUFFIX}",
                            "online",
                            retain=True,
                        )
                        last_data = ""
                    live_source_available = True
                    last_suppressed_at = None
                    new_data = json.dumps(
                        live_json,
                        ensure_ascii=False,
                        allow_nan=False,
                        separators=(",", ":"),
                    )
                    live_changed = new_data != last_data
                    if live_changed:
                        publish_raw(client, f"{base_topic}/live", new_data, retain=False)
                    # Zeitfenster laufen auch bei unveränderten Live-Bytes ab.
                    if live_source_available:
                        budget_context = read_mqtt_budget() if repeat_interval else ({}, False)
                        ha_state = build_ha_state(live_json, cfg, budget_context)
                        ha_state_json = json.dumps(
                            ha_state,
                            ensure_ascii=False,
                            allow_nan=False,
                            sort_keys=True,
                            separators=(",", ":"),
                        )
                        repeated_state = ha_state
                        budget_stale = budget_context[1]
                        sent_repeats = 0
                        budget_repeat = False
                        budget_changed = bool(repeat_interval) and any(
                            last_individual.get(key) != (ha_state[key], budget_stale)
                            for key in BUDGET_STATE_KEYS
                        )
                        window_changed = any(
                            last_individual.get(key) != ha_state.get(key)
                            for key in WINDOW_STATE_KEYS
                        )
                        state_changed = (live_changed and ha_state_json != last_ha_state) or budget_changed or window_changed
                        state_due = bool(repeat_interval and last_ha_sent is not None
                                         and cycle_now - last_ha_sent >= repeat_interval)
                        if state_changed or state_due:
                            payload = ha_state if state_changed else repeated_state
                            publish_json(client, f"{base_topic}/ha/state", payload, retain=True)
                            last_ha_state = ha_state_json
                            last_ha_sent = cycle_now
                            if not state_changed:
                                sent_repeats += 1
                                budget_repeat = True

                        for key, raw_value in ha_state.items():
                            if isinstance(raw_value, (dict, list)):
                                continue
                            # Auch die Rückkehr eines unveränderten 0-W-Budgets
                            # ist eine Änderung seiner Gültigkeit.
                            value = (raw_value, budget_stale) if repeat_interval and key in BUDGET_STATE_KEYS else raw_value
                            changed = (live_changed or key in WINDOW_STATE_KEYS or (repeat_interval and key in BUDGET_STATE_KEYS)) and last_individual.get(key) != value
                            due = bool(repeat_interval and key in last_sent
                                       and cycle_now - last_sent[key] >= repeat_interval)
                            if key == "heatpump_w" and key not in last_individual:
                                changed = True
                            if changed or due:
                                sent_value = raw_value
                                scalar_payload = str(sent_value)
                                publish_raw(client, f"{base_topic}/ha/{topic_safe(key)}", scalar_payload, retain=True)
                                # Der Filter bindet Wert und Budgetgültigkeit;
                                # Wiederholungen ändern diese Signatur nicht.
                                last_individual[key] = value
                                last_sent[key] = cycle_now
                                if not changed:
                                    sent_repeats += 1
                                    budget_repeat |= key in (
                                        "free_for_consumers_w", "wallbox_budget_w",
                                        "wallbox_allowed", "heatpump_allowed", "heater_allowed",
                                    )
                        if sent_repeats:
                            repeat_status["repeats_sent"] += sent_repeats
                            repeat_status["last_repeat_ts"] = time.time()
                            if budget_stale and budget_repeat:
                                repeat_status["repeats_budget_stale"] += 1
                    last_data = new_data
            except Exception as e:
                if live_source_available is not False:
                    try:
                        publish_raw(
                            client,
                            f"{base_topic}/{AVAILABILITY_TOPIC_SUFFIX}",
                            "offline",
                            retain=True,
                        )
                    except Exception:
                        pass
                live_source_available = False
                last_data = ""
                logger.debug(f"MQTT Live-Publish pausiert: {e}")
        now_monotonic = time.monotonic()
        if now_monotonic >= next_status_at:
            write_mqtt_hub_status(client, wb_client, wb2_client, repeat_status)
            next_status_at = now_monotonic + 30.0
        time.sleep(2)

if __name__ == "__main__":
    main()
