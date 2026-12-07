import sys
import time
import json
import copy
import uuid
import os
import sys
import subprocess
import shutil
import math
import stat
import socket
import struct
from datetime import datetime, timedelta
import logging
from logging.handlers import RotatingFileHandler
import re
import requests
import sqlite3
from luxtronik import LuxtronikModbus
try:
    from quiet_logging import ensure_utf8_stdio, install_quiet_info_filter
    from decision_history import HISTORY_NORMAL_HEARTBEAT_S, write_history_record
    from ems_decision_diagnostics import (
        build_energy_surface_record,
        default_surface_path,
        write_decision_surface_record,
    )
    from consumer_priority import (
        validate_consumer_budget_contract,
        validate_consumer_command_allocations,
    )
except ModuleNotFoundError:
    _INSTALLER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _INSTALLER_DIR not in sys.path:
        sys.path.insert(0, _INSTALLER_DIR)
    from quiet_logging import ensure_utf8_stdio, install_quiet_info_filter
    from decision_history import HISTORY_NORMAL_HEARTBEAT_S, write_history_record
    from ems_decision_diagnostics import (
        build_energy_surface_record,
        default_surface_path,
        write_decision_surface_record,
    )
    from consumer_priority import (
        validate_consumer_budget_contract,
        validate_consumer_command_allocations,
    )

try:
    from Installer.Heat import forecast as heat_forecast
    from Installer.Heat import intent as heat_intent
    from Installer.Heat import policy as heat_policy
    from Installer.Heat import price_boost as heat_price_boost
    from Installer import control_time
    from Installer.heatpump_pv_contract import (
        stiebel_sg_ready_output_contract,
        heatpump_start_semantics,
        HEATPUMP_START_SEMANTICS_SG_READY,
        heatpump_start_reservation_duration_s as _heatpump_start_reservation_duration_s,
        heatpump_idle_threshold_w,
        HEATPUMP_SG_READY_START_RESERVATION_S,
        HEATPUMP_DIRECT_START_RESERVATION_S,
        heatpump_pv_config,
        heatpump_grid_stop,
        heatpump_ww_pv_takeover,
        qualify_heatpump_pv_demand,
        ww_release_withdrawal_scope_contract,
        ww_circulation_boost_contract,
        HARD_PROTECTIONS,
        PV_START_MARGIN_W,
    )
    from Installer.heatpump_pv_state import load_heatpump_pv_command_checkpoint, persist_heatpump_pv_command_checkpoint
    from Installer.heatpump_em_dispatch import (
        E3DC_GAP_AUTO_TOLERANCE_S,
        E3DC_GAP_USER_TOLERANCE_S,
        LuxtronikChannelController,
        e3dc_live_gap_update,
        soc_runtime_episode,
        restart_anchor_ts as heatpump_restart_anchor_ts,
        restored_restart_anchor_ts as heatpump_restored_restart_anchor_ts,
    )
    from Installer.storage_dispatch_contract import (
        revision_hash as storage_contract_revision_hash,
    )
    from Installer.heat_actuator_safety import default_heat_actuator_gate
    from Installer.live_snapshot import (
        read_bound_json_value,
        read_runtime_live_snapshot,
    )
    from Installer.Wallbox.soc_tracker import (
        CONFIRMED_MANUAL_SOC_SOURCES,
        SESSION_ESTIMATE_KEYS,
        vehicle_soc_age_contract,
        vehicle_soc_max_age_s,
        vehicle_soc_rule_age_valid,
        vehicle_soc_source_contract,
    )
except ModuleNotFoundError:
    _INSTALLER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _INSTALLER_DIR not in sys.path:
        sys.path.insert(0, _INSTALLER_DIR)
    from Heat import forecast as heat_forecast
    from Heat import intent as heat_intent
    from Heat import policy as heat_policy
    from Heat import price_boost as heat_price_boost
    import control_time
    from heatpump_pv_contract import (
        stiebel_sg_ready_output_contract,
        heatpump_start_semantics,
        HEATPUMP_START_SEMANTICS_SG_READY,
        heatpump_start_reservation_duration_s as _heatpump_start_reservation_duration_s,
        heatpump_idle_threshold_w,
        HEATPUMP_SG_READY_START_RESERVATION_S,
        HEATPUMP_DIRECT_START_RESERVATION_S,
        heatpump_pv_config,
        heatpump_grid_stop,
        heatpump_ww_pv_takeover,
        qualify_heatpump_pv_demand,
        ww_release_withdrawal_scope_contract,
        ww_circulation_boost_contract,
        HARD_PROTECTIONS,
        PV_START_MARGIN_W,
    )
    from heatpump_pv_state import load_heatpump_pv_command_checkpoint, persist_heatpump_pv_command_checkpoint
    from heatpump_em_dispatch import (
        E3DC_GAP_AUTO_TOLERANCE_S,
        E3DC_GAP_USER_TOLERANCE_S,
        LuxtronikChannelController,
        e3dc_live_gap_update,
        soc_runtime_episode,
        restart_anchor_ts as heatpump_restart_anchor_ts,
        restored_restart_anchor_ts as heatpump_restored_restart_anchor_ts,
    )
    from storage_dispatch_contract import (
        revision_hash as storage_contract_revision_hash,
    )
    from heat_actuator_safety import default_heat_actuator_gate
    from live_snapshot import read_bound_json_value, read_runtime_live_snapshot
    from Wallbox.soc_tracker import (
        CONFIRMED_MANUAL_SOC_SOURCES,
        SESSION_ESTIMATE_KEYS,
        vehicle_soc_age_contract,
        vehicle_soc_max_age_s,
        vehicle_soc_rule_age_valid,
        vehicle_soc_source_contract,
    )

try:
    from tariff_schedule import (
        TARIFF_TIMEZONE_NAME,
        supports_spot_market_prices,
        tariff_type as configured_tariff_type,
    )
except ModuleNotFoundError:
    from Installer.tariff_schedule import (
        TARIFF_TIMEZONE_NAME,
        supports_spot_market_prices,
        tariff_type as configured_tariff_type,
    )

try:
    from ..shelly_relay_owner import (
        EVU_OFF, EVU_UNKNOWN, bind_shelly_address, bind_shelly_relay_config, read_shelly_relay,
        same_shelly_address, shelly_configured, shelly_evu_reason, shelly_http_authority,
        shelly_lock_key, shelly_relay_warnings,
    )
except ImportError:
    from shelly_relay_owner import (
        EVU_OFF, EVU_UNKNOWN, bind_shelly_address, bind_shelly_relay_config, read_shelly_relay,
        same_shelly_address, shelly_configured, shelly_evu_reason, shelly_http_authority,
        shelly_lock_key, shelly_relay_warnings,
    )

logger = logging.getLogger("EnergyManager")
_SESSION_WRITE_WARNED = set()
UPDATE_DISPATCHER = "/usr/local/sbin/e3dc-web-update-launcher"


try:
    from Installer.heatpump_channel_owner import user_stop_plan, user_stop_transport, user_stop_grant
except ImportError:
    from heatpump_channel_owner import user_stop_plan, user_stop_transport, user_stop_grant


def run_user_stop_output(wp, state, plan, operation, persist):
    """Gemeinsamer Plan und Versuchsbuch, bestehender Aktorvertrag."""
    if plan["warn"] and persist():
        logger.warning("Eigene Wärmepumpen-Rücknahme nicht bestätigt.")
    def transport(begin):
        if not _authorize_heatpump_output(wp, "heatpump:user_stop") or not begin():
            return False
        # Nur der laufende Transport umgeht den ersetzten Treiber-Backoff.
        wp.user_stop_transport = True
        try:
            return operation()
        finally:
            wp.user_stop_transport = False
    return user_stop_transport(state, plan, persist, transport)


def user_stop_readback(wp, state):
    """Frische Rücklesung des noch eigenen Wertes; keine erneute Freigabe."""
    if isinstance(wp, StiebelIsgSgReady):
        return (wp.readback.get("input1") == 1 if wp.readback.get("valid")
            and 0 <= time.time() - wp.readback.get("ts", 0) <= wp.READBACK_FRESH_S else None)
    if not isinstance(wp, (IDMHeatpump, DimplexHeatpump)):
        return None
    from pymodbus.client import ModbusTcpClient
    client = ModbusTcpClient(wp.ip, port=getattr(wp, "port", 502))
    try:
        if not client.connect():
            return None
        addresses = (1712, 1710, 1711) if isinstance(wp, IDMHeatpump) else (wp.sg_address,)
        values = [(wp._call_modbus(client, "read_holding_registers", address=address, count=1)
            if isinstance(wp, DimplexHeatpump) else client.read_holding_registers(address=address, count=1))
            for address in addresses]
        if any(value is None or value.isError() or not value.registers for value in values):
            return None
        return [value.registers[0] for value in values] == state.get("owned_value")
    except Exception:
        return None
    finally:
        client.close()


def _new_energy_actuator_gate():
    return default_heat_actuator_gate(
        __file__,
        "Installer/luxtronik/energy_manager.py",
        "energy_manager",
    )


def _authorize_heatpump_output(instance, action, driver_key=None):
    """Prüft exakten Tree und Treiber-Lease unmittelbar vor I/O erneut.

    Aus einem ungültigen Kontext ist keine Wärmepumpenfreigabe erlaubt. Das Halten
    des Vorzustands ist beabsichtigt: Ein laufender Verdichter darf nicht allein
    wegen eines verlorenen lokalen Installationskontexts gestoppt oder pausiert werden.
    """
    verdict = instance._actuator_gate.authorize(
        driver_key or instance._actuator_driver_key,
        action,
        allow_release_on_invalid=False,
        preserve_existing=True,
    )
    instance.actor_writes_blocked = not verdict.allowed
    instance.actor_write_block_reason = "" if verdict.allowed else verdict.reason
    if not verdict.allowed:
        logger.error("%s: Aktorausgang blockiert (%s)", instance.__class__.__name__, verdict.reason)
    return verdict.allowed


def write_json_atomic_tolerant(path, payload, mode=0o664, warn_label="Session-Datei"):
    """Write helper-state JSON without letting stale permissions kill the manager."""
    tmp_path = f"{path}.tmp.{os.getpid()}"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp_path, "w") as f:
            json.dump(payload, f)
        try:
            os.chmod(tmp_path, mode)
        except Exception:
            pass
        os.replace(tmp_path, path)
        try:
            os.chmod(path, mode)
        except Exception:
            pass
        return True
    except Exception as exc:
        warn_key = f"{warn_label}:{path}"
        if warn_key not in _SESSION_WRITE_WARNED:
            suffix = (
                " Virtueller Fahrzeug-SoC wird bis zur Rechte-Reparatur nicht persistiert."
                if warn_label == "Session-Datei"
                else ""
            )
            logger.warning(
                "%s kann nicht geschrieben werden (%s): %s.%s",
                warn_label,
                path,
                exc,
                suffix,
            )
            _SESSION_WRITE_WARNED.add(warn_key)
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        return False


def write_bounded_json_checkpoint(
    path,
    payload,
    runtime_state,
    *,
    semantic_keys,
    heartbeat_s=120.0,
    now_ts=None,
    force=False,
    warn_label="Checkpoint-Datei",
):
    """Persistiert kompakte Restart-Zustände nur bei Kanten oder Heartbeat."""

    current_ts = time.time() if now_ts is None else float(now_ts)
    heartbeat_s = max(60.0, min(900.0, float(heartbeat_s or 120.0)))
    signature_payload = {
        str(key): payload.get(key)
        for key in semantic_keys
    }
    signature = json.dumps(
        signature_payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    last_write_ts = float(runtime_state.get("last_write_ts", 0.0) or 0.0)
    elapsed_s = current_ts - last_write_ts
    semantic_changed = signature != runtime_state.get("signature")
    heartbeat_due = (
        last_write_ts <= 0.0
        or elapsed_s < 0.0
        or elapsed_s >= heartbeat_s
    )
    if not (force or semantic_changed or heartbeat_due):
        return False

    checkpoint = dict(payload)
    checkpoint["checkpoint_ts"] = current_ts
    if not write_json_atomic_tolerant(
        path,
        checkpoint,
        mode=0o664,
        warn_label=warn_label,
    ):
        return False
    runtime_state["signature"] = signature
    runtime_state["last_write_ts"] = current_ts
    return True


class SafeLuxtronik:
    """Stateful Modbus Wrapper. Hält EINE Verbindung dauerhaft offen.
    Verhindert Fehler 816 (Mehrere Quellen) durch Port-Wiederverwendung und
    Fehler 1313 (Timeout) durch regelmäßige Keep-Alive Pings."""
    def __init__(self, ip, safety_gate=None):
        from luxtronik import LuxtronikModbus
        self.wp = LuxtronikModbus(ip)
        self.ip = ip
        self._connected = False
        self.last_activity = 0
        self.curr_ext_ww = 0
        self.curr_ext_hz = 0
        self.last_sent_ww = None
        self.last_sent_hz = None
        self.last_sent_ww_time = 0.0
        self.last_sent_hz_time = 0.0
        self.last_failed_ww = None
        self.last_failed_hz = None
        self.last_failed_ww_time = 0.0
        self.last_failed_hz_time = 0.0
        self._actuator_gate = safety_gate or _new_energy_actuator_gate()
        self._actuator_driver_key = f"transport:luxtronik-shi:{self.ip}:502"
        self.actor_writes_blocked = False
        self.actor_write_block_reason = ""

    def connect(self):
        if self._connected and getattr(self.wp, 'socket', None) is not None:
            return True
        self._connected = False
        if self.wp.connect():
            self._connected = True
            self.last_activity = time.time()
            logger.debug(f"Luxtronik Modbus TCP Verbindung erfolgreich aufgebaut ({self.ip})")
            return True
        return False

    def request_boost(self, hz_mode, hz_temp, ww_mode, ww_temp, kuehl_mode=0,
                      kuehl_soll=None, wp_data=None, *, owner="pv", purpose=""):
        """Nimmt eine Policy-Absicht an; True ist ausdrücklich kein Schreib-ACK."""
        for channel, mode, target in (("hz", hz_mode, hz_temp), ("ww", ww_mode, ww_temp)):
            if mode is None:
                continue
            if mode == 1 and owner != "pv" and isinstance(wp_data, dict):
                actual = _luxtronik_pv_number(wp_data.get(
                    "Ruecklauf_Ist" if channel == "hz" else "Warmwasser_Ist"))
                target_value = _luxtronik_pv_number(target)
                if actual is not None and target_value is not None:
                    active = bool(getattr(self, "curr_ext_" + channel, 0) == 1)
                    if channel == "ww":
                        active = active or heatpump_ww_cycle_running({}, wp_data, ww_requested=True)
                    hysteresis = 2.0 if channel == "hz" else 8.0
                    if actual >= target_value or (not active and actual >= target_value - hysteresis):
                        mode = 0
            self.request_channel(channel, mode, target, owner=owner, purpose=purpose)
        return True

    def request_channel(self, channel, mode, target=None, *, owner="pv", purpose=""):
        if channel not in ("hz", "ww") or mode not in (0, 1):
            return False
        if not hasattr(self, "channel_intents"):
            self.channel_intents = []
        self.channel_intents.append({"channel": channel, "mode": mode,
                                     "target_c": target if mode == 1 else None,
                                     "owner": owner, "purpose": purpose})
        self.last_boost_outcome = {"status": "intent_accepted", "attempted": False,
                                   "command_sent": False, "readback_confirmed": False,
                                   "reason": "channel_intent_pending"}
        return True

    # Kompatible Aufrufnamen nehmen ebenfalls ausschließlich Absichten an.
    # Kein Altpfad kann darüber den serialisierten Ausgang umgehen.
    def set_boost(self, *args, **kwargs):
        return self.request_boost(*args, **kwargs)

    def write_hz_boost(self, mode, temp=None):
        return self.request_channel("hz", mode, temp)

    def write_ww_boost(self, mode, temp=None):
        return self.request_channel("ww", mode, temp)

    def dispatch_channel_action(self, action):
        """Einziger SHI-Writer; unveränderte Automatenaktion, genauer Transportbeleg."""
        self.last_channel_transport_sample = None
        channel, mode, target = action["channel"], action["mode"], action["target_c"]
        if (channel not in ("hz", "ww") or mode not in (0, 1)
                or (mode == 0 and target is not None)):
            raise ValueError("invalid_channel_action")
        if not _authorize_heatpump_output(self, "luxtronik:channel_preflight"):
            return "connect_failed"
        begin = getattr(self, "user_stop_begin", None)
        if begin is not None and not begin():
            return "connect_failed"
        if not self.connect():
            return "connect_failed"
        action_key = (action["id"], action["kind"], mode, target)
        if getattr(self, "_last_channel_action_" + channel, None) == action_key:
            return "cache_hit"
        if not _authorize_heatpump_output(self, "luxtronik:write_" + channel + "_boost"):
            return "connect_failed"
        try:
            # Der Treiber quittiert Modus und bei Modus 1 zusätzlich das Ziel.
            # Gesamt-False kann eine Teilwirkung besitzen; der Automat behält sie.
            if channel == "hz":
                result = self.wp.write_hz_boost(mode, target)
            else:
                result = self.wp.write_ww_boost(mode, target)
            self.last_channel_transport_sample = control_time.sample()
            if result is not True:
                self.close()
                return "write_failed"
            now_ts = time.time()
            setattr(self, "_last_channel_action_" + channel, action_key)
            setattr(self, "last_sent_" + channel, (mode, target))
            setattr(self, "last_sent_" + channel + "_time", now_ts)
            setattr(self, "curr_ext_" + channel, mode)
            if channel == "ww":
                self.last_ww_mode, self.last_ww_temp, self.last_ww_cmd_time = mode, target, now_ts
            self.last_activity = now_ts
            return "written"
        except Exception:
            self.last_channel_transport_sample = control_time.sample()
            self.close()
            return "write_failed"

    def observe_shi_status(self, hz_mode, hz_setpoint, ww_mode, ww_setpoint):
        """Synchronisiert bestätigte SHI-Werte ohne Wiederholung durch Statuslatenz."""
        now_ts = time.time()
        if hz_mode in (0, 1, 2):
            observed_hz = (hz_mode, hz_setpoint if hz_mode else None)
            if (
                self.last_sent_hz is None
                or observed_hz == self.last_sent_hz
                or now_ts - self.last_sent_hz_time >= 60.0
            ):
                self.curr_ext_hz = hz_mode
                self.last_sent_hz = observed_hz
        if ww_mode in (0, 1, 2):
            observed_ww = (ww_mode, ww_setpoint if ww_mode else None)
            if (
                self.last_sent_ww is None
                or observed_ww == self.last_sent_ww
                or now_ts - self.last_sent_ww_time >= 60.0
            ):
                self.curr_ext_ww = ww_mode
                self.last_sent_ww = observed_ww

    def read_channel_status(self):
        """Liest ausschließlich die bestehenden SHI-Holdingregister seriell."""
        if not self.connect():
            return {}
        try:
            query_ts = time.time()
            result = self.wp.read_shi_status()
            if not isinstance(result, dict) or not result:
                self.close()
                return {}
            result = dict(result)
            result["sample_ts"] = time.time()
            result["query_ts"] = query_ts
            result["source"] = "modbus_read"
            self.last_activity = result["sample_ts"]
            return result
        except Exception:
            self.close()
            return {}

    def read_runtime_status(self):
        """Liest physische Zustände über die bereits bestehende SHI-Sitzung."""
        if not self.connect():
            return {}
        try:
            result = self.wp.read_runtime_status()
            usable = bool(
                isinstance(result, dict)
                and any(
                    result.get(key) is not None
                    for key in ('Status_Waermepumpe_Bitmask', 'Betriebsart')
                )
            )
            if not usable:
                self.close()
                return {}
            self.last_activity = time.time()
            return result
        except Exception:
            self.close()
            return {}

    def write_zirkulation(self, mode):
        success = False
        if not _authorize_heatpump_output(self, "luxtronik:write_zirkulation_preflight"):
            return False
        if self.connect():
            try:
                if not _authorize_heatpump_output(self, "luxtronik:write_zirkulation"):
                    return False
                res = self.wp.write_zirkulation(mode)
                if res is None or res is False:
                    self.close()
                else:
                    success = True
                    self.last_activity = time.time()
            except:
                self.close()
        return success

    def keep_alive(self, force_open=True):
        """Hält die Modbus-Verbindung offen. Gibt die Modbus-Außentemperatur zurueck
        (oder None bei Fehler) -- wird im Hauptloop mit WebSocket-Wert verglichen."""
        if not force_open:
            self.close()
            return None

        # WICHTIG: Die Wärmepumpe fällt in den Automatik-Modus zurück, wenn
        # die Modbus-Verbindung geschlossen wird oder idled. MUSS offen bleiben!
        # Polling: Lese Außentemperatur (Input-Reg 10108, FC4) als Keep-Alive, max alle 5s
        if self.connect():
            if time.time() - self.last_activity >= 5:
                try:
                    val = self.wp._send_request(4, 10108, 1)  # Input-Reg 10108 = Außentemperatur
                    if val is None:
                        self.close()
                        return None
                    else:
                        self.last_activity = time.time()
                        # Rohwert: signed int16 / 10 = Temperatur in Grad Celsius
                        raw = val[0]
                        signed = raw if raw < 32768 else raw - 65536
                        modbus_at = signed / 10.0
                        self.last_modbus_at = modbus_at
                        return modbus_at
                except:
                    self.close()
                    return None
        return None

    def read_source_temperatures(self):
        """Liest Aussen/Sole-Temperaturen direkt per Modbus als Fallback."""
        if not self.connect():
            return {}
        try:
            vals = self.wp._send_request(4, 10108, 4)
            if not vals or len(vals) < 4:
                self.close()
                return {}

            def to_s(raw):
                signed = raw if raw < 32768 else raw - 65536
                return signed / 10.0

            self.last_activity = time.time()
            return {
                'Aussentemp': to_s(vals[0]),
                'Aussentemp_Mittel': to_s(vals[1]),
                'Sole_Ein': to_s(vals[2]),
                'Sole_Aus': to_s(vals[3]),
            }
        except Exception:
            self.close()
            return {}


    def close(self):
        if self._connected:
            logger.debug("Luxtronik Modbus TCP Verbindung wird geschlossen.")
            try: self.wp.close()
            except: pass
            self._connected = False

    def update_surplus(self, grid_w, **kwargs):
        pass # Für Luxtronik ignorieren wir kontinuierlichen Überschuss

def request_heatpump_boost(wp, *args, owner="pv", purpose="", **kwargs):
    """Luxtronik liefert eine Absicht; andere Aktoren behalten ihre Semantik."""
    if isinstance(wp, SafeLuxtronik):
        return wp.request_boost(*args, owner=owner, purpose=purpose, **kwargs)
    confirmed = wp.set_boost(*args, **kwargs)
    if confirmed and any(value == 1 for value in args[::2]):
        states = getattr(wp, "user_stop_states", None)
        if isinstance(states, dict):
            if (states.get("direct") or {}).get("active"):
                states["direct"] = user_stop_grant(states["direct"])
            states.setdefault("direct", {})["owned"] = True
            states["direct"]["owned_value"] = (list(wp.last_ext_states) if isinstance(wp, IDMHeatpump)
                and getattr(wp, "last_ext_states", None) is not None else [getattr(wp, "last_sent_sg_state", None)] if isinstance(wp, DimplexHeatpump) else None)
            persist = getattr(wp, "user_stop_persist", None)
            if persist:
                persist()
    elif confirmed:
        states = getattr(wp, "user_stop_states", None)
        if isinstance(states, dict):
            states.setdefault("direct", {})["owned"] = False
    return confirmed


def request_heatpump_channel(wp, channel, mode, target=None, *, owner="pv"):
    if isinstance(wp, SafeLuxtronik):
        return wp.request_channel(channel, mode, target, owner=owner)
    return (wp.write_hz_boost(mode, target) if channel == "hz"
            else wp.write_ww_boost(mode, target))


def manual_direct_boost_gap_action(state, *, e3dc_valid, gap_elapsed_s, safety_stop=False,
                                   tolerance_s=E3DC_GAP_USER_TOLERANCE_S):
    """Manueller Boost ohne Luxtronik-Kanalautomat (iDM, Dimplex, SG-Ready) bei E3DC-Datenlücke.

    Es gilt dieselbe Regel wie im Kanalautomaten: In der Lücke startet kein
    Boost. Ein laufender Boost wird mit unveränderten Werten gehalten und nach
    ``tolerance_s`` oder bei unbekannter Lückendauer zurückgenommen, ohne den
    Auftrag zu verbrauchen. Die unabhängige Sicherheitsabschaltung
    (``safety_stop``) nimmt einen laufenden oder möglicherweise laufenden Boost
    sofort zurück. ``state["state"]`` ist ``running`` (eigener positiver Befehl
    mit ``args`` angenommen), ``idle`` (kein eigener Boost) oder ``unknown``
    (nach Neustart oder Standby; ein Boost kann laufen).

    Rückgabe: ``normal`` (gültige Daten), ``hold`` (Werte halten), ``wait``
    (weder starten noch schreiben) oder ``stop`` (zurücknehmen).
    """
    state = state if isinstance(state, dict) else {}
    phase = state.get("state")
    if safety_stop:
        return "wait" if phase == "idle" else "stop"
    if e3dc_valid:
        return "normal"
    elapsed = (float(gap_elapsed_s)
               if type(gap_elapsed_s) in (int, float) and math.isfinite(gap_elapsed_s) else None)
    within = bool(elapsed is not None and 0.0 <= elapsed < float(tolerance_s))
    if phase == "running" and state.get("args"):
        return "hold" if within else "stop"
    if phase == "idle":
        return "wait"
    return "wait" if within else "stop"


class ShellyHeatpump:
    """Wrapper für Wärmepumpen via Shelly (SG-Ready Boost und/oder EVU Pause)."""
    def __init__(self, sg_ip, pause_ip, state_path="", safety_gate=None, *, bound=False):
        self.sg_ip = sg_ip if bound else bind_shelly_address(sg_ip)
        self.pause_ip = pause_ip if bound else bind_shelly_address(pause_ip)
        self.separate_pause = self._relay_configured(self.pause_ip) and not same_shelly_address(
            self.sg_ip, self.pause_ip, resolve=False
        )
        self.state_path = state_path
        self._connected = True
        self.sg_state = None
        self.pause_state = None
        self.pause_owned = False
        self.last_sync_reason = ""
        self.last_live_sg_state = None
        self.last_live_pause_state = None
        self.last_live_sg_ts = 0.0
        self.last_live_pause_ts = 0.0
        self.last_sg_readback_attempt_ts = 0.0
        self._actuator_gate = safety_gate or _new_energy_actuator_gate()
        self._actuator_driver_key = shelly_lock_key(self.sg_ip or self.pause_ip, 0)
        self.actor_writes_blocked = False
        self.actor_write_block_reason = ""
        self._checkpoint_runtime = {}
        self._checkpoint_heartbeat_s = 120.0
        self._load_persisted_state()

    @staticmethod
    def _bool_or_none(value):
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            lower = value.strip().lower()
            if lower in ("1", "true", "on", "yes", "ja", "ein"):
                return True
            if lower in ("0", "false", "off", "no", "nein", "aus"):
                return False
        return None

    def _load_persisted_state(self):
        if not self.state_path or not os.path.exists(self.state_path):
            return
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                state = json.load(f)
            if not isinstance(state, dict):
                return
            if same_shelly_address(state.get("sg_ip"), self.sg_ip):
                self.sg_state = self._bool_or_none(state.get("sg_state"))
            if same_shelly_address(state.get("pause_ip"), self.pause_ip):
                self.pause_state = self._bool_or_none(state.get("pause_state"))
                self.pause_owned = self.pause_state is False and state.get("pause_owned") is True
        except Exception as exc:
            logger.debug("Shelly WP: gespeicherter Relaisstatus nicht lesbar: %s", exc)

    def _persist_state(self, reason="", force=False):
        if not self.state_path:
            return False
        payload = {
            "ts": datetime.now().isoformat(),
            "sg_ip": self.sg_ip,
            "pause_ip": self.pause_ip,
            "sg_state": self.sg_state,
            "pause_state": self.pause_state,
            "pause_owned": self.pause_owned,
            "live_sg_state": self.last_live_sg_state,
            "live_pause_state": self.last_live_pause_state,
            "live_sg_ts": self.last_live_sg_ts,
            "live_pause_ts": self.last_live_pause_ts,
            "reason": reason or self.last_sync_reason,
        }
        return write_bounded_json_checkpoint(
            self.state_path,
            payload,
            self._checkpoint_runtime,
            semantic_keys=(
                "sg_ip",
                "pause_ip",
                "sg_state",
                "pause_state",
                "pause_owned",
                "live_sg_state",
                "live_pause_state",
            ),
            heartbeat_s=self._checkpoint_heartbeat_s,
            force=force,
            warn_label="Shelly-WP-Statusdatei",
        )

    @staticmethod
    def _response_json(response):
        if response is None:
            return {}
        if hasattr(response, "raise_for_status"):
            response.raise_for_status()
        if hasattr(response, "json"):
            try:
                data = response.json()
                return data if isinstance(data, dict) else {}
            except Exception:
                return {}
        return {}

    def _read_relay_state(self, ip):
        return read_shelly_relay(ip, lambda url: self._response_json(requests.get(url, timeout=2)))

    def _refresh_pause_readback(self):
        if not self._relay_configured(self.pause_ip):
            return None
        readback_ts = time.time()
        pause_live = self._read_relay_state(self.pause_ip)
        self.last_live_pause_state = pause_live
        self.last_live_pause_ts = readback_ts if pause_live is not None else 0.0
        if shelly_evu_reason(pause_live, self.last_live_pause_ts, time.time()) != EVU_UNKNOWN:
            self.pause_state = pause_live
            if pause_live is True:
                self.pause_owned = False
        return pause_live

    def _record_live_relay_state(self, ip, state, now_ts=None):
        """Materialisiert ausschließlich einen tatsächlich gelesenen Relaiszustand."""

        if not isinstance(state, bool):
            return False
        readback_ts = time.time() if now_ts is None else _safe_float(now_ts, 0.0)
        if readback_ts <= 0.0:
            return False
        recorded = False
        if self._relay_configured(self.sg_ip) and ip == self.sg_ip:
            self.last_live_sg_state = state
            self.last_live_sg_ts = readback_ts
            recorded = True
        if self._relay_configured(self.pause_ip) and ip == self.pause_ip:
            self.last_live_pause_state = state
            self.last_live_pause_ts = readback_ts
            recorded = True
        return recorded

    def refresh_relay_states(self, *, changed_only=False):
        previous = (self.sg_state, self.pause_state, self.pause_owned)
        self.last_sg_readback_attempt_ts = time.time()
        sg_live = self._read_relay_state(self.sg_ip)
        if sg_live is not None:
            self.sg_state = sg_live
            self._record_live_relay_state(self.sg_ip, sg_live)
        pause_live = self._refresh_pause_readback()
        changed = previous != (self.sg_state, self.pause_state, self.pause_owned)
        if (sg_live is not None or pause_live is not None) and (changed or not changed_only):
            self._persist_state("relay_readback_reconciled" if changed_only else "refresh")
        return {"sg": sg_live, "pause": pause_live}

    def refresh_sg_readback_if_due(self, now_ts=None, min_interval_s=30.0):
        """Bindet beide eingerichteten Istwerte ohne Schaltkante."""
        current_ts = time.time() if now_ts is None else _safe_float(now_ts, 0.0)
        interval_s = max(5.0, _safe_float(min_interval_s, 30.0))
        if current_ts <= 0.0 or (current_ts - self.last_sg_readback_attempt_ts) < interval_s:
            return self.last_live_sg_state
        return self.refresh_relay_states(changed_only=True)["sg"]

    _relay_configured = staticmethod(shelly_configured)

    def relay_readback_contract(self, relay_states):
        """Bewertet nur frische Aktorzustände, keine Wärmepumpen-Telemetrie."""

        states = relay_states if isinstance(relay_states, dict) else {}
        configured = {
            "sg": self._relay_configured(self.sg_ip),
            "pause": self._relay_configured(self.pause_ip),
        }
        required = tuple(name for name, is_configured in configured.items() if is_configured)
        valid = bool(required) and all(isinstance(states.get(name), bool) for name in required)
        return {
            "valid": valid,
            "required_contacts": required,
            "confirmed_contacts": tuple(
                name for name in required if isinstance(states.get(name), bool)
            ),
            "source": "shelly_relay_readback",
        }

    def _write_relay_state(self, ip, target_on):
        ip = shelly_http_authority(ip)
        if ip is None:
            return False
        driver_key = shelly_lock_key(ip, 0)
        if not _authorize_heatpump_output(
            self,
            f"shelly:relay:{ip}:{'on' if target_on else 'off'}",
            driver_key=driver_key,
        ):
            return False
        state_str = "on" if target_on else "off"
        write_ok = False
        try:
            response = requests.get(f"http://{ip}/relay/0?turn={state_str}", timeout=2)
            if hasattr(response, "raise_for_status"):
                response.raise_for_status()
            write_ok = True
        except Exception:
            try:
                if not _authorize_heatpump_output(
                    self,
                    f"shelly:relay:{ip}:{'on' if target_on else 'off'}:gen2",
                    driver_key=driver_key,
                ):
                    return False
                response = requests.post(
                    f"http://{ip}/rpc",
                    json={"id": 1, "method": "Switch.Set", "params": {"id": 0, "on": bool(target_on)}},
                    timeout=2,
                )
                if hasattr(response, "raise_for_status"):
                    response.raise_for_status()
                write_ok = True
            except Exception:
                return False
        if not write_ok:
            return False
        confirmed = self._read_relay_state(ip)
        if confirmed != bool(target_on):
            logger.error(
                "Shelly WP %s: Relais-Readback unbestätigt (Soll=%s Ist=%s)",
                ip,
                bool(target_on),
                confirmed,
            )
            return False
        self._record_live_relay_state(ip, confirmed, time.time())
        return True

    def _rollback_safe_state(self):
        """Bestätigt nach einem Teilschreibvorgang die Rücknahme von SG."""
        rollback_ok = not self._relay_configured(self.sg_ip) or self._write_relay_state(self.sg_ip, False)
        if rollback_ok and self._relay_configured(self.sg_ip):
            self.sg_state = False
        self.last_sync_reason = (
            "partial_write_safe_rollback_confirmed"
            if rollback_ok
            else "partial_write_safe_rollback_incomplete"
        )
        self._persist_state(self.last_sync_reason, force=True)
        return rollback_ok

    def _write_pause(self, target_on):
        if not self._write_relay_state(self.pause_ip, target_on):
            return False
        self.pause_state = target_on
        self.pause_owned = not target_on
        return True

    def connect(self): return True
    def close(self): pass
    def keep_alive(self, force_open=True): pass

    def set_boost(self, hz_mode, hz_temp, ww_mode, ww_temp, kuehl_mode=0, kuehl_soll=None, wp_data=None, force=False, reason=""):
        # Luxtronik-Pause (Aushungern) erkennen: hz_mode=1, hz_temp<=20.0
        is_pause = hz_mode == 1 and hz_temp is not None and hz_temp <= 20.0
        is_boost = not is_pause and (hz_mode == 1 or ww_mode == 1)
        has_sg = self._relay_configured(self.sg_ip)
        has_pause = self._relay_configured(self.pause_ip)
        self.last_sync_reason = reason or ("pause" if is_pause else "boost" if is_boost else "normal")

        if is_boost and not has_sg:
            return False

        success = True
        write_attempted = False
        release_pause = False
        if self.separate_pause:
            pause_live = self._refresh_pause_readback()
            pause_block = shelly_evu_reason(pause_live, self.last_live_pause_ts, time.time())
            release_pause = not is_pause and pause_block == EVU_OFF and self.pause_owned
            if is_boost and pause_block and not release_pause:
                self.last_sync_reason = pause_block
                return False
            if is_pause and not pause_block:
                write_attempted = True
                success = self._write_pause(False)
            elif is_pause and pause_block and pause_block != EVU_OFF:
                success = False
            elif is_boost and release_pause:
                write_attempted = True
                success = self._write_pause(True)
        elif has_pause:
            # Ungeklärte Doppelbelegung behält die bisherige Befehlsfolge.
            target_pause = not is_pause
            if force or target_pause != self.pause_state:
                write_attempted = True
                success = self._write_pause(target_pause)

        if has_sg and (success or not is_boost) and (force or is_boost != self.sg_state):
            write_attempted = True
            if self._write_relay_state(self.sg_ip, is_boost):
                self.sg_state = is_boost
            else:
                success = False

        if success and not is_boost and release_pause:
            write_attempted = True
            success = self._write_pause(True)

        if not success and write_attempted:
            if not self._rollback_safe_state():
                logger.error("Shelly WP: bestätigter Safe-State-Rollback unvollständig")
            return False

        self._persist_state(self.last_sync_reason, force=write_attempted)
        # Die Rücknahme bleibt offen, solange das eigene EVU-Aus besteht.
        return success and (is_pause or not self.separate_pause or not self.pause_owned)

    def write_hz_boost(self, mode, temp=None):
        return self.set_boost(mode, temp, 0, None)

    def write_ww_boost(self, mode, temp=45.0):
        return self.set_boost(0, None, mode, temp)

    def write_zirkulation(self, mode):
        # Der Shelly-Kontakt hat keine Zirkulationssteuerung. Erfolg ohne Buszugriff,
        # sonst meldet der Zirkulationspfad jeden Heartbeat eine Abweisung.
        return True

    def release_sg_contact(self, reason=""):
        """Schaltet ausschließlich den SG-Ready-Kontakt aus (mit Rücklesen).

        Ein konfigurierter EVU-/Pause-Kontakt bleibt unberührt; set_boost(0)
        würde ihn auf Ein schalten.
        """

        if not self._relay_configured(self.sg_ip):
            return True
        if not self._write_relay_state(self.sg_ip, False):
            return False
        self.sg_state = False
        self.last_sync_reason = reason or "sg_release"
        self._persist_state(self.last_sync_reason, force=True)
        return True

    def update_surplus(self, grid_w, **kwargs):
        pass # Für Luxtronik ignorieren wir kontinuierlichen Überschuss


class IDMHeatpump:
    """Modbus Wrapper für IDM-Wärmepumpen (Native Überschusssteuerung via Reg 74)."""
    COOLING_START_HYSTERESIS_C = 2.0

    def __init__(self, ip, safety_gate=None):
        self.ip = ip
        self._connected = False
        self.client = None
        self.last_activity = 0
        self.last_pw_logged = None
        self.last_sent_surplus_kw = 0.0
        self.last_surplus_write_ts = 0.0
        self.surplus_enabled = True
        self.surplus_max_kw = 2.0
        self.surplus_min_kw = 0.8
        self.surplus_ramp_kw = 0.2
        self.surplus_deadband_kw = 0.1
        self.surplus_heartbeat_s = 60.0
        self.surplus_min_write_interval_s = 10.0
        self.last_surplus_info_bucket = None

        # Interner Status für Thermostat-Hysterese
        self.curr_ext_ww = False
        self.curr_ext_hz = False
        self.curr_ext_khl = False
        self._actuator_gate = safety_gate or _new_energy_actuator_gate()
        self._actuator_driver_key = f"transport:modbus-tcp:{self.ip}:502"
        self.actor_writes_blocked = False
        self.actor_write_block_reason = ""
        self.last_boost_outcome = {
            "status": "idle",
            "attempted": False,
            "command_sent": False,
            "readback_confirmed": False,
            "reason": "",
        }

    def _set_boost_outcome(self, status, *, attempted, command_sent, readback_confirmed, reason=""):
        self.last_boost_outcome = {
            "status": str(status),
            "attempted": bool(attempted),
            "command_sent": bool(command_sent),
            "readback_confirmed": bool(readback_confirmed),
            "reason": str(reason or ""),
        }

    def connect(self):
        # Modbus-TCP Server (speziell IDM) hassen Dauerverbindungen!
        # Daher versuchen wir hier in der Hauptschleife gar nicht erst einen Socket
        # aufzubauen, um den Port nicht für idm_live.py zu blockieren.
        self._connected = True
        self.last_activity = time.time()
        return True

    def close(self):
        self._connected = False

    def keep_alive(self, force_open=True):
        pass # Für IDM verboten: Keine Dauerverbindungen!

    def _read_float(self, client, address):
        """Liest eine 32-Bit Float aus 2 Registern der IDM (High/Low Word order IDM-spezifisch)."""
        import struct, math
        res = client.read_holding_registers(address=address, count=2)
        if res.isError() or len(res.registers) < 2: return None
        packed = struct.pack('>HH', res.registers[1], res.registers[0])
        val = struct.unpack('>f', packed)[0]
        return None if math.isnan(val) or math.isinf(val) else round(val, 1)

    def configure_surplus(self, enabled=True, max_kw=2.0, min_kw=0.8, ramp_kw=0.2, deadband_kw=0.1, heartbeat_s=60.0, min_write_interval_s=10.0):
        self.surplus_enabled = bool(int(float(enabled))) if str(enabled).strip() != "" else True
        self.surplus_max_kw = max(0.0, float(max_kw or 0.0))
        self.surplus_min_kw = max(0.0, float(min_kw or 0.0))
        self.surplus_ramp_kw = max(0.05, float(ramp_kw or 0.2))
        self.surplus_deadband_kw = max(0.02, float(deadband_kw or 0.1))
        self.surplus_heartbeat_s = max(15.0, float(heartbeat_s or 60.0))
        self.surplus_min_write_interval_s = max(2.0, float(min_write_interval_s or 10.0))

    def _write_float(self, client, address, value):
        """Schreibt einen 32-Bit Float in IDM-Wordorder (Low-Word vor High-Word)."""
        import struct
        packed = struct.pack('>f', float(value))
        regs = struct.unpack('>HH', packed)
        return client.write_registers(address, [regs[1], regs[0]])

    @staticmethod
    def _response_ok(result):
        return bool(result is not None and not (hasattr(result, "isError") and result.isError()))

    def _write_register_confirmed(self, client, address, value, action):
        if not _authorize_heatpump_output(self, action):
            return False
        result = client.write_register(address=address, value=int(value))
        if not self._response_ok(result):
            return False
        readback = client.read_holding_registers(address=address, count=1)
        if not self._response_ok(readback) or not getattr(readback, "registers", None):
            return False
        return int(readback.registers[0]) == int(value)

    def _write_float_confirmed(self, client, address, value, action):
        if not _authorize_heatpump_output(self, action):
            return False
        result = self._write_float(client, address, value)
        if not self._response_ok(result):
            return False
        readback = self._read_float(client, address)
        return readback is not None and abs(float(readback) - float(value)) <= 0.11

    def _rollback_safe_state_confirmed(self, client, reason):
        """Entfernt alle schreibbaren externen Anforderungen.

        Register 1006 ist der vom Navigator gemeldete Read-only-Smart-Grid-Status
        und darf nie Teil eines Befehls oder Rollbacks sein.
        """
        steps = (
            (1710, 0, "idm:rollback_heat_request"),
            (1712, 0, "idm:rollback_ww_request"),
            (1711, 0, "idm:rollback_cooling_request"),
        )
        results = []
        for address, value, action in steps:
            try:
                results.append(self._write_register_confirmed(client, address, value, action))
            except Exception:
                results.append(False)
        rollback_ok = bool(results and all(results))
        if rollback_ok:
            self.curr_ext_hz = False
            self.curr_ext_ww = False
            self.curr_ext_khl = False
            self.last_ext_states = (False, False, False)
            logger.warning("IDM Safe-State-Rollback bestätigt (%s)", reason)
        else:
            self.curr_ext_hz = None
            self.curr_ext_ww = None
            self.curr_ext_khl = None
            self.last_ext_states = None
            logger.error("IDM Safe-State-Rollback unvollständig (%s)", reason)
        return rollback_ok

    def _ramp_surplus_kw(self, target_kw):
        current = float(getattr(self, 'last_sent_surplus_kw', 0.0) or 0.0)
        # Ein sinkendes zentrales Wattlimit ist eine Schutzkante und darf nicht
        # durch die Komfort-Rampe verzögert werden. Nur zusätzliche Leistung
        # wird schrittweise angeboten.
        if target_kw < current:
            return target_kw
        if target_kw > current + self.surplus_ramp_kw:
            return current + self.surplus_ramp_kw
        return target_kw

    def set_boost(self, hz_mode, hz_temp, ww_mode, ww_temp, kuehl_mode=0, kuehl_soll=None, wp_data=None,
                  hold_only=False):
        """Software-Thermostat: Überwacht Ist-Temperaturen und schaltet nur 1710/1711/1712.

        ``hold_only`` (Halten eines laufenden Boosts, etwa während einer
        E3DC-Datenlücke): bereits aktive Anforderungen bleiben bestehen oder
        enden am Ziel, eine neue Anforderung entsteht nicht.
        """
        if not _authorize_heatpump_output(self, "idm:set_boost_preflight"):
            self._set_boost_outcome(
                "blocked",
                attempted=True,
                command_sent=False,
                readback_confirmed=False,
                reason=self.actor_write_block_reason or "actor_gate_denied",
            )
            return False
        from pymodbus.client import ModbusTcpClient
        client = ModbusTcpClient(self.ip, port=502)

        connected = False
        for _ in range(3):
            if client.connect():
                connected = True
                break
            time.sleep(1)

        if not connected:
            self._set_boost_outcome(
                "failed",
                attempted=True,
                command_sent=False,
                readback_confirmed=False,
                reason="modbus_connect_failed",
            )
            logger.error(f"IDM set_boost: Modbus-Verbindung zu {self.ip} fehlgeschlagen (Port belegt?)")
            return False

        writes_started = False
        try:
            # 1. Ist-Werte auslesen
            ist_ww_zapf = self._read_float(client, 1030) # Warmwasserzapftemperatur
            ist_ww_oben = self._read_float(client, 1014) # Trinkwassererwaermertemp. oben
            ist_ww = ist_ww_oben if ist_ww_oben is not None else ist_ww_zapf
            ist_hz = self._read_float(client, 1008) # Wärmespeichertemperatur
            ist_khl = self._read_float(client, 1010) # Kältespeichertemperatur

            # --- PV-Pause Logik (Aushungern) ---
            is_pause = (hz_mode == 1 and hz_temp is not None and hz_temp <= 20.0)

            new_ext_ww = False
            new_ext_hz = False
            new_ext_khl = False

            if not is_pause:
                # --- Warmwasser Logik ---
                if ww_mode == 1 and ww_temp and ist_ww is not None:
                    target_ww = float(ww_temp)
                    # 8°C Hysterese für Warmwasser, um WP-Takten im Minutentakt zu verhindern!
                    if ist_ww < (target_ww - 8.0):
                        new_ext_ww = True
                    elif ist_ww >= target_ww:
                        new_ext_ww = False
                    else:
                        new_ext_ww = getattr(self, 'curr_ext_ww', False)

                # --- Heizung Logik ---
                if hz_mode == 1 and hz_temp and ist_hz is not None:
                    target_hz = float(hz_temp)
                    if ist_hz < (target_hz - 2.0):
                        new_ext_hz = True
                    elif ist_hz >= target_hz:
                        new_ext_hz = False
                    else:
                        new_ext_hz = getattr(self, 'curr_ext_hz', False)

                # --- Kühlung Logik ---
                if kuehl_mode == 1 and kuehl_soll and ist_khl is not None:
                    target_khl = float(kuehl_soll)
                    if ist_khl > (target_khl + self.COOLING_START_HYSTERESIS_C):
                        new_ext_khl = True
                    elif ist_khl <= target_khl:
                        new_ext_khl = False
                    else:
                        new_ext_khl = getattr(self, 'curr_ext_khl', False)

            if hold_only:
                new_ext_ww = bool(new_ext_ww and getattr(self, 'curr_ext_ww', False))
                new_ext_hz = bool(new_ext_hz and getattr(self, 'curr_ext_hz', False))
                new_ext_khl = bool(new_ext_khl and getattr(self, 'curr_ext_khl', False))

            # --- 2. Register nur schreiben wenn nötig ---
            val_ww = 1 if new_ext_ww else 0
            val_hz = 1 if new_ext_hz else 0
            val_khl = 1 if new_ext_khl else 0

            status_ww = f"EIN (Speicher oben: {ist_ww}°C < Soll: {ww_temp}°C)" if new_ext_ww else f"AUS (Speicher oben: {ist_ww}°C, Zapf: {ist_ww_zapf}°C)"
            status_hz = f"EIN (Ist: {ist_hz}°C < Soll: {hz_temp}°C)" if new_ext_hz else f"AUS (Ist: {ist_hz}°C)"
            status_khl = f"EIN (Ist: {ist_khl}°C > Soll: {kuehl_soll}°C)" if new_ext_khl else (f"AUS (Ist: {ist_khl}°C)" if ist_khl is not None else "AUS")

            log_str = f"WW: {status_ww} | HZ: {status_hz} | KHL: {status_khl}" if (ww_mode == 1 or hz_mode == 1 or kuehl_mode == 1) else "Alle externen Anforderungen deaktiviert."

            current_states = (new_ext_ww, new_ext_hz, new_ext_khl)
            if not hasattr(self, 'last_ext_states') or self.last_ext_states != current_states:
                writes_started = True
                writes_ok = (
                    self._write_register_confirmed(client, 1712, val_ww, "idm:write_ww_request")
                    and self._write_register_confirmed(client, 1710, val_hz, "idm:write_heat_request")
                    and self._write_register_confirmed(client, 1711, val_khl, "idm:write_cooling_request")
                )
                if not writes_ok:
                    raise RuntimeError("IDM Thermostat-Write/Readback nicht vollständig bestätigt")
                self.curr_ext_ww = new_ext_ww
                self.curr_ext_hz = new_ext_hz
                self.curr_ext_khl = new_ext_khl
                logger.info(f"IDM Thermostat Status-Wechsel -> {log_str}")
                self.last_ext_states = current_states

        except Exception as e:
            if writes_started:
                self._rollback_safe_state_confirmed(client, "set_boost_partial_failure")
            self._set_boost_outcome(
                "failed",
                attempted=True,
                command_sent=writes_started,
                readback_confirmed=False,
                reason=f"write_or_readback_failed:{type(e).__name__}",
            )
            logger.error(f"Fehler im IDM Thermostat (set_boost): {e}")
            return False
        finally:
            client.close()

        self._set_boost_outcome(
            "confirmed",
            attempted=True,
            command_sent=writes_started,
            readback_confirmed=True,
            reason="typed_register_readback" if writes_started else "cached_confirmed_register_state",
        )
        return True

    def write_hz_boost(self, mode, temp=None):
        return self.set_boost(mode, temp, 0, None)

    def write_ww_boost(self, mode, temp=45.0):
        return self.set_boost(0, None, mode, temp)

    def write_zirkulation(self, mode):
        # iDM hat über diesen Treiber keine Zirkulationssteuerung. Ohne die
        # Methode bricht der Zirkulationspfad jeden Zyklus mit WW-Timer ab.
        return True

    def force_boost(self, hz_on, ww_on, khl_on, ww_max=None, hz_max=None, khl_min=None):
        """Manueller Boost: schreibt Register 1710/1711/1712 DIREKT ohne Hysterese-Check.
        Optionale Schutz-Limits verhindern eine Aktivierung bei bereits erfülltem Ziel.
        Externe Kühlung wird ohne gültige Kältespeicher-Mindestgrenze nie freigegeben."""
        if not _authorize_heatpump_output(self, "idm:force_boost_preflight"):
            return False
        from pymodbus.client import ModbusTcpClient
        client = ModbusTcpClient(self.ip, port=502)

        connected = False
        for _ in range(3):
            if client.connect():
                connected = True
                break
            time.sleep(1)

        if not connected:
            logger.error("IDM force_boost: Modbus Verbindung fehlgeschlagen")
            return False
        writes_started = False
        try:
            # Schutz-Check: Ist-Temperaturen direkt vor dem Modbus-Schreiben lesen.
            if ww_max is not None or hz_max is not None:
                ist_ww = self._read_float(client, 1030)  # Warmwasserzapftemperatur
                ist_hz = self._read_float(client, 1008)  # Wärmespeichertemperatur
                if ww_max is not None and ist_ww is not None and ist_ww >= ww_max:
                    logger.info(f"IDM force_boost: WW bereits bei {ist_ww}C >= Soll {ww_max}C - WW-Anforderung deaktiviert")
                    ww_on = False
                if hz_max is not None and ist_hz is not None and ist_hz >= hz_max:
                    logger.info(f"IDM force_boost: HZ bereits bei {ist_hz}C >= Soll {hz_max}C - HZ-Anforderung deaktiviert")
                    hz_on = False

            if khl_on:
                try:
                    target_khl = float(khl_min) if khl_min is not None else None
                except (TypeError, ValueError):
                    target_khl = None
                if target_khl is None or not math.isfinite(target_khl):
                    logger.warning("IDM force_boost: KHL-Anforderung ohne gültige Kältespeicher-Mindestgrenze abgelehnt")
                    khl_on = False
                else:
                    ist_khl = self._read_float(client, 1010)  # Kältespeichertemperatur
                    if ist_khl is None:
                        logger.warning("IDM force_boost: Kältespeicher-Istwert fehlt - KHL-Anforderung sicherheitshalber abgelehnt")
                        khl_on = False
                    elif ist_khl <= target_khl:
                        logger.info(
                            f"IDM force_boost: Kältespeicher bereits bei {ist_khl}C <= Mindestgrenze "
                            f"{target_khl}C - KHL-Anforderung deaktiviert"
                        )
                        khl_on = False
                    elif ist_khl <= target_khl + self.COOLING_START_HYSTERESIS_C:
                        logger.info(
                            f"IDM force_boost: Kältespeicher bei {ist_khl}C unter Startschwelle "
                            f"{target_khl + self.COOLING_START_HYSTERESIS_C}C - KHL-Anforderung deaktiviert"
                        )
                        khl_on = False

            writes_started = True
            writes_ok = (
                self._write_register_confirmed(client, 1710, 1 if hz_on else 0, "idm:force_heat")
                and self._write_register_confirmed(client, 1712, 1 if ww_on else 0, "idm:force_ww")
                and self._write_register_confirmed(client, 1711, 1 if khl_on else 0, "idm:force_cooling")
            )
            if not writes_ok:
                raise RuntimeError("IDM Force-Boost-Write/Readback nicht vollständig bestätigt")
            self.curr_ext_hz  = hz_on
            self.curr_ext_ww  = ww_on
            self.curr_ext_khl = khl_on
            logger.info(f"IDM force_boost: HZ={hz_on} WW={ww_on} KHL={khl_on}")
            return True
        except Exception as e:
            if writes_started:
                self._rollback_safe_state_confirmed(client, "force_boost_partial_failure")
            logger.error(f"IDM force_boost Fehler: {e}")
            return False
        finally:
            client.close()

    def update_surplus(self, grid_w, free_for_limbs_w=None, force_kw=None, *, owned_only=False):
        """Meldet begrenzten PV-Ueberschuss ueber Register 74 (FLOAT, kW).

        Es werden keine Temperatur-Sollwerte geschrieben. Register 74 ist eine
        fluechtige PV-Vorgabe und eignet sich fuer eine ruhige iDM-Grundlast,
        z.B. auf 2 kW begrenzt.
        """
        # Nur der bestätigte eigene positive Registerwert begründet Rücknahmebesitz.
        if owned_only and not (self.last_sent_surplus_kw > 0.001):
            return True
        if not _authorize_heatpump_output(self, "idm:update_surplus_preflight"):
            return False
        from pymodbus.client import ModbusTcpClient

        if not self.surplus_enabled:
            target_kw = 0.0
        elif force_kw is not None:
            target_kw = float(force_kw)
        elif free_for_limbs_w is not None:
            target_kw = max(0.0, float(free_for_limbs_w) / 1000.0)
        else:
            target_kw = max(0.0, -float(grid_w or 0.0) / 1000.0)

        if target_kw < self.surplus_min_kw:
            target_kw = 0.0
        target_kw = min(target_kw, self.surplus_max_kw)
        send_kw = round(max(0.0, self._ramp_surplus_kw(target_kw)), 2)

        now_ts = time.time()
        last_kw = float(getattr(self, 'last_sent_surplus_kw', 0.0) or 0.0)
        cap_reduction = send_kw < (last_kw - 0.001)
        min_interval_due = (now_ts - getattr(self, 'last_surplus_write_ts', 0.0)) >= self.surplus_min_write_interval_s
        heartbeat_due = (now_ts - getattr(self, 'last_surplus_write_ts', 0.0)) >= self.surplus_heartbeat_s
        # Derselbe fehlgeschlagene Zielwert nutzt die vorhandene Schreibfrist.
        # Eine neue Absenkung bleibt sofort möglich; ein Retry ist keine neue Kante.
        if not getattr(self, "user_stop_transport", False) and (not cap_reduction or getattr(self, "last_failed_surplus_kw", None) == send_kw) and not min_interval_due and not heartbeat_due:
            # Normale Rampen warten erfolgreich; eine offene Aus-Rücknahme bleibt unbestätigt.
            return not owned_only or abs(send_kw - last_kw) <= 0.001
        # 0.00 kW ist nur ein Freigabe-Aus-Zustand. Wenn er bereits anliegt,
        # braucht Register 74 keinen Minutentakt und das Log bleibt ruhig.
        if send_kw <= 0.001 and last_kw <= 0.001 and getattr(self, 'last_surplus_write_ts', 0.0) > 0:
            return True
        if (
            not cap_reduction
            and abs(send_kw - last_kw) < self.surplus_deadband_kw
            and not heartbeat_due
        ):
            return True

        self.last_surplus_write_ts = now_ts
        self.last_failed_surplus_kw = send_kw
        client = ModbusTcpClient(self.ip, port=502)
        connected = False
        for _ in range(3):
            if client.connect():
                connected = True
                break
            time.sleep(1)
        if not connected:
            client.close()
            logger.error(f"IDM update_surplus: Modbus-Verbindung zu {self.ip} fehlgeschlagen")
            return False
        try:
            if not self._write_float_confirmed(client, 74, send_kw, "idm:write_surplus"):
                raise RuntimeError("IDM Überschuss-Write/Readback nicht bestätigt")
            self.last_sent_surplus_kw = send_kw
            states = getattr(self, "user_stop_states", None)
            if states is not None:
                if send_kw > 0.001 and (states.get("idm74") or {}).get("active"):
                    states["idm74"] = user_stop_grant(states["idm74"])
                states.setdefault("idm74", {})["owned_kw"] = send_kw
                persist = getattr(self, "user_stop_persist", None)
                if persist:
                    persist()
            self.last_failed_surplus_kw = None
            source_bucket = "force" if force_kw is not None else ("off" if not self.surplus_enabled else "auto")
            kw_bucket = 0.0 if send_kw <= 0.001 else round(send_kw / 0.5) * 0.5
            info_bucket = (source_bucket, kw_bucket)
            if self.last_surplus_info_bucket != info_bucket:
                logger.info(f"IDM PV-Überschuss (Reg 74) -> {send_kw:.2f} kW (Ziel {target_kw:.2f} kW, Limit {self.surplus_max_kw:.2f} kW)")
                self.last_surplus_info_bucket = info_bucket
            else:
                logger.debug(f"IDM PV-Überschuss gehalten -> {send_kw:.2f} kW (Ziel {target_kw:.2f} kW)")
            return True
        except Exception as e:
            logger.error(f"IDM update_surplus Fehler: {e}")
            return False
        finally:
            client.close()


class DimplexHeatpump:
    """Modbus wrapper for Dimplex WPM Touch / NWPM SG-Ready control."""

    SG_NORMAL = 0
    SG_GREEN = 11
    SG_RED = 12
    SG_DARK_GREEN = 13

    def __init__(self, ip, port=502, unit_id=1, sg_register=5167, zero_based=False, heartbeat_s=300, allow_dark_green=False, safety_gate=None):
        self.ip = str(ip or "").strip()
        self.port = int(float(port or 502))
        self.unit_id = int(float(unit_id or 1))
        self.sg_register = int(float(sg_register or 5167))
        self.zero_based = str(zero_based or "0").strip().lower() in ("1", "true", "yes", "on", "ja", "ein")
        self.heartbeat_s = max(60.0, float(heartbeat_s or 300))
        self.allow_dark_green = str(allow_dark_green or "0").strip().lower() in ("1", "true", "yes", "on", "ja", "ein")
        self._connected = bool(self.ip and self.ip != "0.0.0.0")
        self.curr_sg_state = None
        self.last_sent_sg_state = None
        self.last_sg_write_ts = 0.0
        self.last_sg_readback_state = None
        self.last_sg_readback_ts = 0.0
        self._actuator_gate = safety_gate or _new_energy_actuator_gate()
        self._actuator_driver_key = f"transport:modbus-tcp:{self.ip}:{self.port}"
        self.actor_writes_blocked = False
        self.actor_write_block_reason = ""

    @property
    def sg_address(self):
        return max(0, self.sg_register if self.zero_based else self.sg_register - 1)

    def connect(self):
        self._connected = bool(self.ip and self.ip != "0.0.0.0")
        return self._connected

    def close(self):
        self._connected = False

    def keep_alive(self, force_open=True):
        return None

    def update_surplus(self, grid_w, **kwargs):
        pass

    def _call_modbus(self, client, method_name, **kwargs):
        method = getattr(client, method_name)
        for unit_kw in ("slave", "unit", None):
            call_kwargs = dict(kwargs)
            if unit_kw:
                call_kwargs[unit_kw] = self.unit_id
            try:
                return method(**call_kwargs)
            except TypeError:
                if unit_kw is None:
                    raise
                continue

    def _target_sg_state(self, hz_mode, hz_temp, ww_mode, ww_temp, kuehl_mode=0):
        is_pause = hz_mode == 1 and hz_temp is not None and _safe_float(hz_temp, 99.0) <= 20.0
        if is_pause:
            return self.SG_RED
        if ww_mode == 1 and self.allow_dark_green:
            return self.SG_DARK_GREEN
        if hz_mode == 1 or ww_mode == 1 or kuehl_mode == 1:
            return self.SG_GREEN
        return self.SG_NORMAL

    def _write_sg_state(self, target_state, reason=""):
        if not _authorize_heatpump_output(self, "dimplex:write_sg_preflight"):
            return False
        if not self.connect():
            logger.error("Dimplex SG: IP nicht konfiguriert")
            return False

        now_ts = time.time()
        if (
            self.last_sent_sg_state == target_state
            and (now_ts - self.last_sg_write_ts) < self.heartbeat_s
        ):
            return True

        from pymodbus.client import ModbusTcpClient
        client = ModbusTcpClient(self.ip, port=self.port)
        connected = False
        for _ in range(3):
            if client.connect():
                connected = True
                break
            time.sleep(1)
        if not connected:
            logger.error(f"Dimplex SG: Modbus-Verbindung zu {self.ip}:{self.port} fehlgeschlagen")
            return False
        try:
            # Verbindungswiederholungen können mehrere Sekunden dauern. Deshalb
            # direkt vor dem physischen Schreibvorgang erneut prüfen.
            if not _authorize_heatpump_output(self, "dimplex:write_sg_state"):
                return False
            result = self._call_modbus(
                client,
                "write_register",
                address=self.sg_address,
                value=int(target_state),
            )
            if result is None or (hasattr(result, "isError") and result.isError()):
                logger.error(f"Dimplex SG: Register {self.sg_register} write error: {result}")
                return False
            if not _authorize_heatpump_output(self, "dimplex:confirm_sg_write"):
                return False
            readback = self._call_modbus(
                client,
                "read_holding_registers",
                address=self.sg_address,
                count=1,
            )
            if (
                readback is None
                or (hasattr(readback, "isError") and readback.isError())
                or not getattr(readback, "registers", None)
                or int(readback.registers[0]) != int(target_state)
            ):
                logger.error(
                    "Dimplex SG: Register %s Readback unbestätigt (Soll=%s)",
                    self.sg_register,
                    target_state,
                )
                return False
            confirmed_state = int(readback.registers[0])
            self.curr_sg_state = confirmed_state
            self.last_sent_sg_state = confirmed_state
            self.last_sg_readback_state = confirmed_state
            self.last_sg_readback_ts = time.time()
            self.last_sg_write_ts = now_ts
            labels = {
                self.SG_NORMAL: "Gelb/Normalbetrieb",
                self.SG_GREEN: "Grün/Smart Grid Anhebung",
                self.SG_RED: "Rot/EVU-Sperre",
                self.SG_DARK_GREEN: "Dunkelgrün/maximale Anhebung",
            }
            logger.info(
                "Dimplex SG-Ready -> %s (%s, Register %s/PDU %s)",
                labels.get(int(target_state), str(target_state)),
                reason or "Energy Manager",
                self.sg_register,
                self.sg_address,
            )
            return True
        except Exception as exc:
            logger.error(f"Dimplex SG Fehler: {exc}")
            return False
        finally:
            try:
                client.close()
            except Exception:
                pass

    def set_boost(self, hz_mode, hz_temp, ww_mode, ww_temp, kuehl_mode=0, kuehl_soll=None, wp_data=None):
        target_state = self._target_sg_state(hz_mode, hz_temp, ww_mode, ww_temp, kuehl_mode)
        if target_state == self.SG_RED:
            reason = "Pause/EVU-Sperre"
        elif target_state == self.SG_DARK_GREEN:
            reason = "PV-/Preis-Boost mit maximaler Anhebung"
        elif target_state == self.SG_GREEN:
            reason = "PV-/Preis-Boost"
        else:
            reason = "Normalbetrieb"
        return self._write_sg_state(target_state, reason=reason)

    def write_hz_boost(self, mode, temp=None):
        return self.set_boost(mode, temp, 0, None)

    def write_ww_boost(self, mode, temp=45.0):
        return self.set_boost(0, None, mode, temp)

    def write_zirkulation(self, mode):
        return True



# Diagnoseschwelle für Schreibvorgänge am Stiebel-ISG je Tag. Sie ist keine
# Sperre: Die Doku sagt nichts zur Speicherung der SG-Ready-Register, deshalb
# macht der Zähler ungewöhnlich viele Wechsel sichtbar (zum Beispiel einen
# fremden Schreiber), ohne neue Regellogik einzuführen.
STIEBEL_SG_READY_WRITE_WARN_PER_DAY = 24

STIEBEL_SG_READY_REASON_TEXT = {
    "idle": "Noch keine Anforderung der zentralen Entscheidung",
    "normal_not_owned": "Normalbetrieb: kein eigener Eingang gesetzt",
    "normal_confirmed": "Normalbetrieb: eigener Eingang 1 zurückgenommen und bestätigt",
    "positive_confirmed": "SG Ready Eingang 1 gesetzt und bestätigt",
    "opt_in_off": "Schreibschalter „SG Ready schreiben (experimentell)“ ist aus",
    "automatic_mode_off": "„Automatik darf Geräte steuern“ ist aus",
    "sg_ready_not_enabled_in_wpm": "SG Ready im WPM nicht aktiviert (Register 4001 = 0)",
    "input2_not_normal": "SG-Ready-Eingang 2 (4003) ist gesetzt; keine Freigabe",
    "readback_invalid": "SG-Ready-Register nicht lesbar oder ungültig",
    "isg_unreachable": "ISG nicht erreichbar; keine Freigabe",
    "modbus_error": "ISG hat den Modbus-Zugriff mit einem Fehler beantwortet; keine Freigabe",
    "foreign_input_active": "Eingang 1 wurde von einem fremden Schreiber gesetzt",
    "foreign_reset_latched": "Eigener Eingang wurde extern zurückgesetzt; neue Freigabe erst nach Normalbetrieb der Entscheidung",
    "foreign_reset_backoff": "Eigener Eingang wurde extern zurückgesetzt; neue Freigabe erst nach der Wartezeit (15 min, bei Wiederholung länger, höchstens 2 h)",
    "owner_marker_unwritable": "Eigentumsmerker nicht speicherbar; keine Freigabe",
    "write_not_confirmed": "Schreibvorgang nicht durch Rücklesen bestätigt",
    "unconfirmed_write_latched": "Letzter Schreibvorgang auf Eingang 1 unbestätigt; neuer Versuch erst nach Normalbetrieb, nach dem Ende der Freigabeanforderung oder nach 15 Minuten",
    "release_backoff": "Rücknahme von Eingang 1 mehrfach unbestätigt; nächster Versuch nach der Wartezeit von 15 Minuten",
    "isg_not_ready": "ISG liefert unvollständige SG-Ready-Werte (zum Beispiel beim Hochlauf); keine Freigabe und keine Bewertung",
    "actuator_gate_blocked": "Aktorausgang gesperrt",
    "startup_reconcile_pending": "Startabgleich des eigenen Eingangs noch offen",
    "io_backoff": "Wartezeit nach einem Verbindungsfehler",
    "register_lock": "Registersperre hat einen Zugriff abgewiesen",
}


class StiebelSgRegisterLockError(RuntimeError):
    """Ein Modbus-Zugriff außerhalb der festen SG-Ready-Allowlist wurde abgewiesen."""


class StiebelSgModbusExceptionResponse(RuntimeError):
    """Das ISG hat eine Anfrage mit einer Modbus-Exception beantwortet, also nicht ausgeführt."""

    def __init__(self, code=None):
        self.code = code
        super().__init__(f"Modbus-Exception {code}")


class StiebelIsgSgReady:
    """Experimenteller SG-Ready-Ausgang über das Stiebel-Eltron-ISG (Modbus TCP).

    Der Treiber ist bewusst dumm. Er übersetzt ausschließlich den SG-Ready-
    Zielzustand der zentralen Entscheidung im Energy Manager, mit derselben
    ``set_boost``-Semantik wie der Shelly-SG-Ready-Kontakt: NORMAL (auch
    Pause) ergibt Eingang 1 = 0, PV- oder Preis-/Boost-Freigabe ergibt
    Eingang 1 = 1. Die Zustände 1 (Sperre) und 4 (Maximalwerte) steuert er nie
    an; Eingang 2 und der Funktionsschalter werden nur gelesen.

    Harte Registersperre: Der einzige Schreibzugriff ist FC06 auf die
    Codeadresse 4001 (Doku 4002) mit dem Wert 0 oder 1. Blockschreiben und jede
    andere Adresse weist der Transport vor dem Senden ab.

    Schreibdisziplin: Geschrieben wird nur bei einem Wechsel des eigenen
    Eingangs, nie zyklisch. Jeder Schreibvorgang wird durch Rücklesen von 4002
    und 5001 bestätigt. Einen fremd gesetzten Eingang setzt der Treiber nie
    zurück; er meldet ihn als Konflikt. Den eigenen Eingang nimmt er beim
    Start, beim sauberen Beenden und nach einer Verbindungslücke zurück.

    Ein gesendetes, aber nicht bestätigtes „1“ gilt nur im Latenzfenster
    ``UNCONFIRMED_EFFECT_WINDOW_S`` ab dem eigenen FC06 als unbestätigt eigen;
    ein danach gelesenes „1“ ist fremd. Es sperrt weitere Schreibversuche auf
    „1“. Die Sperre endet mit
    der nächsten NORMAL-Entscheidung oder wenn die Entscheidung länger als
    ``UNCONFIRMED_ADOPT_S`` keine Freigabe mehr verlangt; nach
    ``UNCONFIRMED_RETRY_S`` Sperre ist genau ein neuer Schreibversuch erlaubt.
    Liefert das ISG unvollständige Werte (Hochlauf), schreibt der Treiber nicht
    und bewertet nichts als fremd. Der Eigentumsmerker ist an Reglertyp (5002)
    und Unit gebunden; die Adresse ist nur ein Hinweis.
    """

    DOC_SWITCH = 4001
    DOC_INPUT1 = 4002
    DOC_INPUT2 = 4003
    DOC_STATE = 5001
    DOC_CONTROLLER = 5002
    HOLDING_READ = (3, DOC_SWITCH - 1, 3)
    INPUT_READ = (4, DOC_STATE - 1, 2)
    WRITE_FUNCTION = 6
    WRITE_ADDRESS = DOC_INPUT1 - 1
    WRITE_VALUES = (0, 1)
    OPERATING_STATES = (1, 2, 3, 4)
    READBACK_FRESH_S = 30.0
    REFRESH_INTERVAL_S = 30.0
    RETRY_INTERVAL_S = 15.0
    CONFLICT_LOG_INTERVAL_S = 900.0
    # Frist, in der die zentrale Entscheidung ein verspätet wirksames eigenes
    # „1“ durch eine erneute Freigabe übernehmen kann (zwei ihrer 60-s-Wiederholungen
    # plus Reserve). Liegt die letzte Freigabe länger zurück, nimmt die Leserunde
    # es zurück. Dieselbe Frist beendet eine Schreibsperre (Episode).
    UNCONFIRMED_ADOPT_S = 150.0
    # Latenzfenster ab dem eigenen, unbestätigten FC06 „1“: Nur ein in dieser Zeit
    # gelesenes „1“ gilt als späte Wirkung des eigenen Schreibvorgangs. Danach fällt
    # der unbestätigte Anspruch; ein später gelesenes „1“ gilt als fremd.
    UNCONFIRMED_EFFECT_WINDOW_S = 150.0
    # Nach einem fremden Rücksetzen des eigenen Eingangs: nächste eigene Freigabe
    # frühestens nach FOREIGN_RESET_BACKOFF_S, bei Wiederholung doppelt so lange,
    # höchstens FOREIGN_RESET_BACKOFF_MAX_S. Der Zähler beginnt erst neu, wenn
    # FOREIGN_RESET_MEMORY_S lang kein fremdes Rücksetzen vorkam.
    FOREIGN_RESET_BACKOFF_S = 900.0
    FOREIGN_RESET_BACKOFF_MAX_S = 7200.0
    FOREIGN_RESET_MEMORY_S = 7200.0
    # Weicht der Reglertyp so lange oder so oft ohne zwei gleiche Lesungen ab,
    # gilt der Merker als abweichend.
    CONTROLLER_MISMATCH_S = 900.0
    CONTROLLER_MISMATCH_READS = 10
    # Nach so langer Sperre wegen eines unbestätigten „1“ ist genau ein neuer
    # Schreibversuch erlaubt; bleibt er unbestätigt, beginnt eine neue Sperre.
    UNCONFIRMED_RETRY_S = 900.0
    # Nicht bestätigte Rücknahmen: Nach so vielen Versuchen folgt nur noch ein
    # Versuch je RELEASE_BACKOFF_S. Gelesen wird weiter.
    RELEASE_RETRY_LIMIT = 3
    RELEASE_BACKOFF_S = 900.0
    # Warnung, wenn das ISG so lange keine vollständigen SG-Ready-Werte liefert.
    INCOMPLETE_WARN_S = 900.0
    OWNER_SCHEMA = "stiebel_sg_ready_owner_v1"

    def __init__(
        self,
        ip,
        port=502,
        unit_id=1,
        state_path="",
        safety_gate=None,
        socket_factory=None,
        timeout_s=3.0,
        write_warn_per_day=STIEBEL_SG_READY_WRITE_WARN_PER_DAY,
    ):
        self.ip = str(ip or "").strip()
        self.port = _safe_int(port, 502) or 502
        self.unit_id = max(0, min(247, _safe_int(unit_id, 1)))
        self.state_path = str(state_path or "")
        self.timeout_s = max(0.5, _safe_float(timeout_s, 3.0))
        self.write_warn_per_day = max(1, _safe_int(write_warn_per_day, STIEBEL_SG_READY_WRITE_WARN_PER_DAY))
        self._socket_factory = socket_factory
        self._transaction_id = 0
        self._actuator_gate = safety_gate or _new_energy_actuator_gate()
        self._actuator_driver_key = f"transport:modbus-tcp:{self.ip}:{self.port}"
        self.actor_writes_blocked = False
        self.actor_write_block_reason = ""
        self.enabled = True
        self.auto_mode_enabled = True
        self.desired = None
        self.owned = False
        self.owned_confirmed = False
        self.owner_marker_error = ""
        self.startup_reconcile_pending = True
        self.release_pending = False
        self.release_pending_reason = ""
        self.recovery_check_pending = False
        self.foreign_reset_latched = False
        self.foreign_reset_since_ts = 0.0
        self.foreign_reset_episode = 0
        self.foreign_reset_count = 0
        self.foreign_reset_last_ts = 0.0
        self.foreign_reset_block_until_ts = 0.0
        self.unconfirmed_write_latched = False
        self.unconfirmed_since_ts = 0.0
        # Zählt die Sperr-Episoden; die Hauptschleife warnt je Episode nur einmal.
        self.unconfirmed_latch_episode = 0
        self.last_positive_request_ts = 0.0
        # Zeitpunkt des eigenen, unbestätigten FC06 „1“ (Beginn des Latenzfensters)
        # und ob in diesem Fenster ein „1“ gelesen wurde.
        self.unconfirmed_write_ts = 0.0
        self._late_effect_seen = False
        self.release_attempts_failed = 0
        self.release_backoff_until_ts = 0.0
        self._release_backoff_warned = False
        self._release_immediate = False
        self.isg_ready = None
        self._not_ready_seen = False
        self._incomplete_since_ts = 0.0
        self._incomplete_warned = False
        self._pending_owner_marker = None
        self._pending_controller_read = None
        self._pending_controller_first_ts = 0.0
        self._pending_controller_reads = 0
        self.owner_identity = ""
        self._last_controller_id = None
        self.conflict = {"active": False, "kind": "", "since_ts": 0.0, "message": ""}
        self._conflict_logged_ts = 0.0
        self.readback = {
            "valid": False,
            "ts": 0.0,
            "switch": None,
            "input1": None,
            "input2": None,
            "state": None,
            "controller_id": None,
        }
        self.reachable = None
        self.last_error = ""
        self._last_error_log_ts = 0.0
        self.last_io_attempt_ts = 0.0
        self.io_not_before_ts = 0.0
        self.expected_state = None
        self.last_write_ts = 0.0
        self.last_write_value = None
        self.last_write_confirmed = None
        self.writes_day = datetime.now().date().isoformat()
        self.writes_today = 0
        self._write_warned_day = ""
        self.last_reason = "idle"
        self.last_boost_outcome = {
            "status": "idle",
            "attempted": False,
            "command_sent": False,
            "readback_confirmed": False,
            "reason": "idle",
        }
        self._load_owner_marker()

    # --- Transport mit harter Registersperre ---------------------------------

    @classmethod
    def _read_request_pdu(cls, function, address, count):
        request = (function, address, count)
        if any(type(part) is not int for part in request) or request not in (cls.HOLDING_READ, cls.INPUT_READ):
            raise StiebelSgRegisterLockError(f"Lesezugriff außerhalb der SG-Ready-Allowlist: {request!r}")
        return struct.pack(">BHH", function, address, count)

    @classmethod
    def _write_request_pdu(cls, address, value):
        if type(address) is not int or address != cls.WRITE_ADDRESS:
            raise StiebelSgRegisterLockError(f"Schreibzugriff auf gesperrte Adresse: {address!r}")
        if type(value) is not int or value not in cls.WRITE_VALUES:
            raise StiebelSgRegisterLockError(f"Schreibwert außerhalb 0/1: {value!r}")
        return struct.pack(">BHH", cls.WRITE_FUNCTION, address, value)

    @classmethod
    def _assert_allowed_pdu(cls, pdu):
        """Zweite Sperre direkt vor dem Senden: nur die drei erlaubten PDUs."""
        if type(pdu) is not bytes or len(pdu) != 5:
            raise StiebelSgRegisterLockError("Modbus-PDU außerhalb der SG-Ready-Allowlist")
        function, address, value = struct.unpack(">BHH", pdu)
        if function == cls.WRITE_FUNCTION:
            cls._write_request_pdu(address, value)
        else:
            cls._read_request_pdu(function, address, value)

    def _open(self):
        factory = self._socket_factory or socket.create_connection
        sock = factory((self.ip, self.port), timeout=self.timeout_s)
        try:
            sock.settimeout(self.timeout_s)
        except Exception:
            pass
        return sock

    @staticmethod
    def _recv_exact(sock, count):
        data = b""
        while len(data) < count:
            chunk = sock.recv(count - len(data))
            if not chunk:
                raise RuntimeError("Modbus-Verbindung vorzeitig beendet")
            data += chunk
        return data

    def _exchange(self, sock, pdu):
        self._assert_allowed_pdu(pdu)
        self._transaction_id = (self._transaction_id + 1) & 0xFFFF
        transaction = self._transaction_id
        sock.sendall(struct.pack(">HHHB", transaction, 0, len(pdu) + 1, self.unit_id) + pdu)
        header = self._recv_exact(sock, 7)
        tid, protocol, length, unit = struct.unpack(">HHHB", header)
        if tid != transaction or protocol != 0 or unit != self.unit_id or not 2 <= length <= 260:
            raise RuntimeError("ungültiger Modbus-Antwortkopf")
        body = self._recv_exact(sock, length - 1)
        if body[0] & 0x80:
            code = body[1] if len(body) > 1 else None
            raise StiebelSgModbusExceptionResponse(code)
        if body[0] != pdu[0]:
            raise RuntimeError("Modbus-Funktionscode der Antwort passt nicht")
        return body

    @staticmethod
    def _decode_registers(body, count):
        byte_count = body[1] if len(body) > 1 else 0
        if byte_count != 2 * count or len(body) < 2 + byte_count:
            raise RuntimeError("Modbus-Antwort unvollständig")
        values = struct.unpack(">" + "H" * count, body[2:2 + byte_count])
        return [None if int(value) == 0x8000 else int(value) for value in values]

    def _read_registers(self, sock):
        holding = self._decode_registers(self._exchange(sock, self._read_request_pdu(*self.HOLDING_READ)), 3)
        inputs = self._decode_registers(self._exchange(sock, self._read_request_pdu(*self.INPUT_READ)), 2)
        return {
            "switch": holding[0],
            "input1": holding[1],
            "input2": holding[2],
            "state": inputs[0],
            "controller_id": inputs[1],
        }

    def _send_write(self, sock, value):
        pdu = self._write_request_pdu(self.WRITE_ADDRESS, value)
        body = self._exchange(sock, pdu)
        if body[:5] != pdu:
            raise RuntimeError("FC06-Antwort bestätigt Adresse oder Wert nicht")

    # --- Zustand und Eigentumsmerker -----------------------------------------

    def _target_id(self):
        return f"{self.ip}:{self.port}:{self.unit_id}"

    def _load_owner_marker(self):
        if not self.state_path or not os.path.exists(self.state_path):
            return
        try:
            with open(self.state_path, "r", encoding="utf-8") as handle:
                marker = json.load(handle)
        except Exception as exc:
            # Unklarer Merker: nichts als eigen behandeln, fremde Werte bleiben unberührt.
            self.owner_marker_error = f"unlesbar:{type(exc).__name__}"
            logger.warning("Stiebel-ISG SG Ready: Eigentumsmerker unlesbar (%s); Eingang gilt als fremd.", exc)
            return
        if not isinstance(marker, dict) or marker.get("schema") != self.OWNER_SCHEMA:
            self.owner_marker_error = "schema"
            return
        if self._marker_unit_id(marker) != self.unit_id:
            return
        if self._valid_controller_id(marker.get("controller_id")) is not None:
            # Bindung an Reglertyp (5002) und Unit: Ob der Merker zu diesem Regler
            # gehört, entscheidet das vollständige Rücklesen von 5002; weicht der
            # Wert ab, erst zwei aufeinanderfolgende gleiche Lesungen. Die
            # Adresse ist nur ein Hinweis, damit ein DHCP-Wechsel das Eigentum
            # nicht verliert.
            self._pending_owner_marker = dict(marker)
            return
        if marker.get("target") != self._target_id():
            return
        self._adopt_owner_marker(marker)
        self.owner_identity = "address"

    @staticmethod
    def _valid_controller_id(value):
        return value if type(value) is int and value > 0 else None

    @staticmethod
    def _marker_unit_id(marker):
        unit = marker.get("unit_id")
        if type(unit) is int:
            return unit
        return _safe_int(str(marker.get("target") or "").rsplit(":", 1)[-1], -1)

    def _adopt_owner_marker(self, marker):
        self.owned = marker.get("owned") is True
        self.owned_confirmed = bool(self.owned and marker.get("confirmed") is True)
        if marker.get("writes_day") == self.writes_day:
            self.writes_today = max(0, _safe_int(marker.get("writes_today"), 0))
        self.last_write_ts = _safe_float(marker.get("last_write_ts"), 0.0)
        last_value = marker.get("last_write_value")
        self.last_write_value = last_value if last_value in (0, 1) else None
        if self.owned and not self.owned_confirmed:
            # Unbestätigter Anspruch aus dem Merker: dasselbe Latenzfenster ab dem
            # gespeicherten Schreibzeitpunkt (der Merker entsteht vor dem FC06).
            self.unconfirmed_write_ts = max(
                _safe_float(marker.get("ts"), 0.0),
                self.last_write_ts if self.last_write_value == 1 else 0.0,
            )
            self._late_effect_seen = False

    def _resolve_owner_marker(self, controller_id, now_ts=None):
        """Ordnet einen an den Reglertyp gebundenen Merker nach vollständigem Rücklesen zu.

        Stimmt die erste Lesung von 5002 mit dem Merker überein, gilt der Merker
        sofort. Weicht sie ab, bleibt er offen, bis zwei aufeinanderfolgende
        Lesungen denselben Wert liefern; erst dieser Wert entscheidet. Ein
        einzelner Fehlwert macht einen eigenen Eingang so nicht zum fremden.
        Kommen nach CONTROLLER_MISMATCH_S oder CONTROLLER_MISMATCH_READS
        abweichenden Lesungen keine zwei gleichen zustande, gilt der Merker als
        abweichend (Warnung und Konflikt).
        """

        marker = self._pending_owner_marker
        if marker is None:
            return
        current_ts = time.time() if now_ts is None else float(now_ts)
        marker_controller = self._valid_controller_id(marker.get("controller_id"))
        same_address = marker.get("target") == self._target_id()
        read_controller = self._valid_controller_id(controller_id)
        undecided_too_long = False
        if read_controller is not None:
            agreed = bool(
                read_controller == self._pending_controller_read
                or (self._pending_controller_read is None and read_controller == marker_controller)
            )
            if not agreed:
                if self._pending_controller_read is None:
                    self._pending_controller_first_ts = current_ts
                    self._pending_controller_reads = 0
                    logger.info(
                        "Stiebel-ISG SG Ready: Reglertyp %s weicht vom Eigentumsmerker (%s) ab; der "
                        "Merker bleibt offen, bis zwei aufeinanderfolgende Lesungen übereinstimmen.",
                        read_controller,
                        marker_controller,
                    )
                self._pending_controller_read = read_controller
                self._pending_controller_reads += 1
                undecided_too_long = bool(
                    self._pending_controller_reads >= self.CONTROLLER_MISMATCH_READS
                    or current_ts - self._pending_controller_first_ts >= self.CONTROLLER_MISMATCH_S
                )
                if not undecided_too_long:
                    return
            adopt = bool(not undecided_too_long and read_controller == marker_controller)
            identity = "controller_id"
        else:
            # Liefert das ISG keinen Reglertyp, bindet nur die unveränderte Adresse.
            adopt = same_address
            identity = "address"
        self._pending_owner_marker = None
        self._pending_controller_read = None
        self._pending_controller_first_ts = 0.0
        self._pending_controller_reads = 0
        if undecided_too_long:
            self.owner_identity = "mismatch"
            logger.warning(
                "Stiebel-ISG SG Ready: Reglertyp wechselt ohne zwei gleiche Lesungen (zuletzt %s, "
                "Merker %s); der Eigentumsmerker gilt als abweichend, ein gesetzter Eingang als fremd.",
                read_controller,
                marker_controller,
            )
            self._set_conflict(
                "controller_type_mismatch",
                "Reglertyp 5002 passt nicht zum Eigentumsmerker",
                current_ts,
            )
            return
        if not adopt:
            self.owner_identity = "mismatch"
            logger.warning(
                "Stiebel-ISG SG Ready: Eigentumsmerker gehört zu einem anderen Regler (Reglertyp %s, "
                "Merker %s); ein gesetzter Eingang gilt als fremd.",
                read_controller,
                marker_controller,
            )
            return
        self._adopt_owner_marker(marker)
        self.owner_identity = identity
        if not same_address:
            logger.info(
                "Stiebel-ISG SG Ready: ISG-Adresse hat sich geändert; eigener Eingang über "
                "Reglertyp %s und Unit %s erkannt.",
                read_controller,
                self.unit_id,
            )

    def _persist_owner_marker(self, owned, *, confirmed, reason, now_ts):
        if not self.state_path:
            return False
        payload = {
            "schema": self.OWNER_SCHEMA,
            "target": self._target_id(),
            "unit_id": int(self.unit_id),
            "controller_id": self._last_controller_id,
            "owned": bool(owned),
            "confirmed": bool(confirmed),
            "ts": float(now_ts),
            "reason": str(reason or ""),
            "writes_day": self.writes_day,
            "writes_today": int(self.writes_today),
            "last_write_ts": float(self.last_write_ts or 0.0),
            "last_write_value": self.last_write_value,
        }
        ok = write_json_atomic_tolerant(
            self.state_path,
            payload,
            mode=0o664,
            warn_label="Stiebel-SG-Ready-Eigentumsmerker",
        )
        if not ok:
            self.owner_marker_error = "nicht_speicherbar"
        return bool(ok)

    def _roll_write_day(self, now_ts):
        day = datetime.fromtimestamp(now_ts).date().isoformat()
        if day != self.writes_day:
            self.writes_day = day
            self.writes_today = 0

    def _count_write(self, value, now_ts):
        self._roll_write_day(now_ts)
        self.writes_today += 1
        self.last_write_ts = float(now_ts)
        self.last_write_value = int(value)
        if self.writes_today >= self.write_warn_per_day and self._write_warned_day != self.writes_day:
            self._write_warned_day = self.writes_day
            logger.warning(
                "Stiebel-ISG SG Ready: %s Schreibvorgänge heute (Warnschwelle %s). "
                "Bitte prüfen, ob ein zweiter SG-Ready-Schreiber aktiv ist.",
                self.writes_today,
                self.write_warn_per_day,
            )

    @classmethod
    def _snapshot_readiness(cls, values):
        """Leer, wenn das ISG vollständige SG-Ready-Werte liefert, sonst der Grund.

        Während des Hochlaufs liefert das ISG zeitweise Ersatzwerte (0x8000) oder
        Nullen. Solange Betriebszustand 5001 nicht 1 bis 4 ist oder die
        Reglerkennung 5002 als 0 gelesen wird, gilt das Rücklesen als
        unvollständig: kein Schreiben, keine Bewertung als fremd.
        """
        if not (
            values.get("switch") in (0, 1)
            and values.get("input1") in (0, 1)
            and values.get("input2") in (0, 1)
        ):
            return "readback_invalid"
        if values.get("state") not in cls.OPERATING_STATES or values.get("controller_id") == 0:
            return "isg_not_ready"
        return ""

    @classmethod
    def _registers_valid_except_controller(cls, values):
        """4001 bis 4003 und 5001 gültig gelesen, nur der Reglertyp 5002 steht auf 0."""

        return bool(
            values.get("switch") in (0, 1)
            and values.get("input1") in (0, 1)
            and values.get("input2") in (0, 1)
            and values.get("state") in cls.OPERATING_STATES
            and values.get("controller_id") == 0
        )

    def _release_readback_usable(self, snapshot):
        """Reicht das Rücklesen, um den eigenen Eingang zurückzunehmen?

        Normalerweise nur bei vollständigen Werten. Meldet ein ISG den Reglertyp
        5002 dauerhaft als 0, sind 4002 und 5001 trotzdem gültig gelesen: Ein
        eigenes „1“ darf dann zurückgenommen werden. Geschrieben wird so nie „1“.
        """

        if self.readback.get("valid") is True:
            return True
        return bool(self.owned and self._registers_valid_except_controller(snapshot))

    def _record_snapshot(self, snapshot, now_ts):
        values = dict(snapshot)
        not_ready_reason = self._snapshot_readiness(values)
        values["valid"] = not not_ready_reason
        values["ts"] = float(now_ts)
        self.readback = values
        if not_ready_reason:
            if self.isg_ready is not False:
                logger.info(
                    "Stiebel-ISG SG Ready: ISG liefert unvollständige SG-Ready-Werte (%s); "
                    "keine Schreibvorgänge und keine Bewertung, bis die Werte vollständig sind.",
                    not_ready_reason,
                )
            if self._incomplete_since_ts <= 0.0:
                self._incomplete_since_ts = float(now_ts)
            elif (
                not self._incomplete_warned
                and float(now_ts) - self._incomplete_since_ts >= self.INCOMPLETE_WARN_S
            ):
                self._incomplete_warned = True
                logger.warning(
                    "Stiebel-ISG SG Ready: ISG liefert seit %d min keine vollständigen SG-Ready-Werte "
                    "(%s, Betriebszustand 5001=%s, Reglertyp 5002=%s); keine Freigabe. Bitte ISG "
                    "und SG-Ready-Einstellungen prüfen.",
                    int((float(now_ts) - self._incomplete_since_ts) // 60),
                    not_ready_reason,
                    values.get("state"),
                    values.get("controller_id"),
                )
            self.isg_ready = False
            self._not_ready_seen = True
        else:
            self._incomplete_since_ts = 0.0
            self._incomplete_warned = False
            if self.reachable is False or self._not_ready_seen:
                # Nach Ausfall oder Hochlauf des ISG: Der Eingang ist flüchtig und
                # kann wieder auf 0 stehen; das ist kein fremdes Rücksetzen.
                self.recovery_check_pending = True
                logger.info("Stiebel-ISG SG Ready: ISG wieder erreichbar; eigener Eingang wird geprüft.")
            self._not_ready_seen = False
            self.isg_ready = True
            controller_id = self._valid_controller_id(values.get("controller_id"))
            if controller_id is not None:
                self._last_controller_id = controller_id
            self._resolve_owner_marker(values.get("controller_id"), now_ts)
        self.reachable = True
        self.last_error = ""
        self.io_not_before_ts = 0.0

    def _record_failure(self, exc, now_ts, context="read"):
        """Hält einen Fehler fest; ``context``: ``fc06``, ``readback_after_write`` oder ``read``."""

        rejected = isinstance(exc, StiebelSgModbusExceptionResponse)
        if not rejected:
            # Eine Modbus-Exception ist eine Antwort des ISG: Es ist erreichbar und
            # hat abgewiesen. Ein früher erkannter Ausfall bleibt dabei bestehen.
            self.reachable = False
        self.last_error = f"{type(exc).__name__}: {exc}"[:200]
        self.readback = dict(self.readback, valid=False)
        self.io_not_before_ts = float(now_ts) + self.RETRY_INTERVAL_S
        if rejected and context == "readback_after_write":
            # Je Schreibvorgang genau eine Zeile: Die Wirkung des FC06 ist offen.
            logger.warning(
                "Stiebel-ISG SG Ready: FC06 quittiert, Rücklesen abgewiesen (Exception %s), Wirkung unbekannt.",
                getattr(exc, "code", None),
            )
            return
        if now_ts - self._last_error_log_ts >= self.CONFLICT_LOG_INTERVAL_S or self._last_error_log_ts <= 0.0:
            self._last_error_log_ts = float(now_ts)
            if rejected and context == "fc06":
                logger.warning(
                    "Stiebel-ISG SG Ready: ISG hat abgewiesen (Exception %s); keine Freigabe.",
                    getattr(exc, "code", None),
                )
            elif rejected:
                logger.warning(
                    "Stiebel-ISG SG Ready: ISG hat einen Lesezugriff abgewiesen (Exception %s); keine Freigabe.",
                    getattr(exc, "code", None),
                )
            else:
                logger.warning("Stiebel-ISG SG Ready: ISG nicht erreichbar (%s); keine Freigabe.", self.last_error)

    def _set_conflict(self, kind, message, now_ts):
        if not self.conflict.get("active") or self.conflict.get("kind") != kind:
            self.conflict = {"active": True, "kind": kind, "since_ts": float(now_ts), "message": message}
            self._conflict_logged_ts = 0.0
        if now_ts - self._conflict_logged_ts >= self.CONFLICT_LOG_INTERVAL_S or self._conflict_logged_ts <= 0.0:
            self._conflict_logged_ts = float(now_ts)
            logger.warning("Stiebel-ISG SG Ready: fremder Schreiber – %s. Kein Gegenschreiben.", message)

    def _clear_conflict(self):
        if self.conflict.get("active") and not self.foreign_reset_latched:
            self.conflict = {"active": False, "kind": "", "since_ts": 0.0, "message": ""}

    @staticmethod
    def _failure_reason(exc):
        return "isg_unreachable" if isinstance(exc, OSError) else "modbus_error"

    def _outcome(self, status, reason, *, attempted=False, command_sent=False, readback_confirmed=False):
        self.last_reason = reason
        self.last_boost_outcome = {
            "status": status,
            "attempted": bool(attempted),
            "command_sent": bool(command_sent),
            "readback_confirmed": bool(readback_confirmed),
            "reason": reason,
        }
        return status == "confirmed"

    # --- Schreibvorgang -------------------------------------------------------

    @staticmethod
    def _expected_operating_state(switch, input2, input1):
        """Betriebszustand 5001 laut Herstellerdoku für (Eingang 2, Eingang 1)."""
        if switch != 1 or input2 not in (0, 1) or input1 not in (0, 1):
            return None
        return {(1, 0): 1, (0, 0): 2, (0, 1): 3, (1, 1): 4}[(input2, input1)]

    def _latch_unconfirmed_write(self, now_ts):
        """Sperrt weitere Schreibversuche auf 1 (neue Sperr-Episode).

        Die Sperre endet mit der nächsten NORMAL-Entscheidung oder wenn die
        Entscheidung länger als UNCONFIRMED_ADOPT_S keine Freigabe mehr verlangt;
        nach UNCONFIRMED_RETRY_S Sperre folgt genau ein neuer Schreibversuch.
        """

        if not self.unconfirmed_write_latched:
            self.unconfirmed_since_ts = float(now_ts)
            self.unconfirmed_latch_episode += 1
        self.unconfirmed_write_latched = True

    def _expire_unconfirmed_latch(self, now_ts):
        """Beendet die Sperre, wenn die Entscheidung keine Freigabe mehr verlangt."""

        if not self.unconfirmed_write_latched:
            return
        last_request_ts = max(self.last_positive_request_ts, self.unconfirmed_since_ts)
        idle_s = float(now_ts) - last_request_ts
        if idle_s > self.UNCONFIRMED_ADOPT_S:
            # Nur die Schreibsperre endet; den unbestätigten eigenen Anspruch
            # begrenzt das Latenzfenster (siehe _expire_unconfirmed_claim).
            self.unconfirmed_write_latched = False
            logger.info(
                "Stiebel-ISG SG Ready: Die Entscheidung verlangt seit %d s keine Freigabe mehr; "
                "Sperre nach unbestätigtem Schreibvorgang beendet.",
                int(idle_s),
            )

    def _latch_foreign_reset(self, now_ts):
        """Sperre nach fremdem Rücksetzen des eigenen Eingangs (neue Episode, kein Gegenschreiben).

        Zusätzlich gilt eine Wartezeit bis zur nächsten eigenen Freigabe: 15 min,
        bei Wiederholung doppelt so lange, höchstens 2 h. Das Ende der Episode
        setzt sie nicht zurück; der Zähler beginnt erst nach 2 h ohne fremdes
        Rücksetzen neu.
        """

        current_ts = float(now_ts)
        if not self.foreign_reset_latched:
            self.foreign_reset_since_ts = current_ts
            self.foreign_reset_episode += 1
            if (
                self.foreign_reset_last_ts <= 0.0
                or current_ts - self.foreign_reset_last_ts >= self.FOREIGN_RESET_MEMORY_S
            ):
                self.foreign_reset_count = 0
            self.foreign_reset_count += 1
            self.foreign_reset_last_ts = current_ts
            backoff_s = min(
                self.FOREIGN_RESET_BACKOFF_MAX_S,
                self.FOREIGN_RESET_BACKOFF_S * (2 ** (self.foreign_reset_count - 1)),
            )
            self.foreign_reset_block_until_ts = max(self.foreign_reset_block_until_ts, current_ts + backoff_s)
            logger.info(
                "Stiebel-ISG SG Ready: eigener Eingang 1 wurde extern zurückgesetzt (%s. Mal); "
                "nächste eigene Freigabe frühestens in %d min.",
                self.foreign_reset_count,
                int(backoff_s // 60),
            )
        self.foreign_reset_latched = True

    def _expire_foreign_reset_latch(self, now_ts):
        """Beendet die Sperre nach fremdem Rücksetzen, wenn die Freigabe-Episode endet.

        Wie bei der Sperre nach einem unbestätigten Schreibvorgang: Verlangt die
        Entscheidung länger als UNCONFIRMED_ADOPT_S keine Freigabe, darf die nächste
        Episode wieder schreiben. Solange sie weiter verlangt, bleibt die Sperre.
        """

        if not self.foreign_reset_latched:
            return
        last_request_ts = max(self.last_positive_request_ts, self.foreign_reset_since_ts)
        idle_s = float(now_ts) - last_request_ts
        if idle_s > self.UNCONFIRMED_ADOPT_S:
            self.foreign_reset_latched = False
            if self.conflict.get("kind") == "foreign_reset":
                self.conflict = {"active": False, "kind": "", "since_ts": 0.0, "message": ""}
            logger.info(
                "Stiebel-ISG SG Ready: Die Entscheidung verlangt seit %d s keine Freigabe mehr; "
                "Sperre nach fremdem Rücksetzen beendet.",
                int(idle_s),
            )

    def _expire_unconfirmed_claim(self, now_ts):
        """Beendet einen unbestätigten eigenen Anspruch nach dem Latenzfenster.

        Wurde innerhalb von UNCONFIRMED_EFFECT_WINDOW_S nach dem eigenen FC06 kein
        „1“ gelesen, fällt der Anspruch. Ein danach gelesenes „1“ gilt als fremd:
        Es wird gemeldet und nie geschrieben.
        """

        if not self.owned or self.owned_confirmed or self._late_effect_seen:
            return
        if float(now_ts) - self.unconfirmed_write_ts <= self.UNCONFIRMED_EFFECT_WINDOW_S:
            return
        self._drop_own_claim("unconfirmed_claim_expired", now_ts)
        logger.info(
            "Stiebel-ISG SG Ready: Eigener Schreibvorgang auf Eingang 1 blieb %d s ohne sichtbare "
            "Wirkung; der unbestätigte Anspruch endet, ein späteres „1“ gilt als fremd.",
            int(self.UNCONFIRMED_EFFECT_WINDOW_S),
        )

    def _note_unconfirmed_input(self, input1, now_ts):
        """Ein im Latenzfenster gelesenes „1“ ist die späte Wirkung des eigenen FC06."""

        self._expire_unconfirmed_claim(now_ts)
        if self.owned and not self.owned_confirmed and input1 == 1:
            self._late_effect_seen = True

    def _confirm_own_input(self, reason, now_ts):
        self.owned = True
        self.owned_confirmed = True
        self.unconfirmed_write_latched = False
        self._late_effect_seen = False
        self._persist_owner_marker(True, confirmed=True, reason=reason, now_ts=now_ts)

    def _clear_release_backoff(self):
        self.release_attempts_failed = 0
        self.release_backoff_until_ts = 0.0
        self._release_backoff_warned = False
        self._release_immediate = False

    def _clear_pending_release(self):
        """Eine offene Rücknahme samt Wartezeit ist erledigt (Entscheidung verlangt wieder „1“)."""

        self.release_pending = False
        self.release_pending_reason = ""
        self._clear_release_backoff()

    def _note_release_failed(self, reason, now_ts):
        """Nicht bestätigte Rücknahme: offen halten, nach mehreren Versuchen nur noch selten."""

        self.release_pending = True
        self.release_pending_reason = reason
        self.release_attempts_failed += 1
        if self.release_attempts_failed >= self.RELEASE_RETRY_LIMIT:
            self.release_backoff_until_ts = float(now_ts) + self.RELEASE_BACKOFF_S
            if not self._release_backoff_warned:
                self._release_backoff_warned = True
                logger.warning(
                    "Stiebel-ISG SG Ready: Rücknahme von Eingang 1 %s-mal nicht bestätigt; weiterer "
                    "Versuch nur noch alle %d min, gelesen wird weiter. Bitte 4002 im ISG prüfen.",
                    self.release_attempts_failed,
                    int(self.RELEASE_BACKOFF_S // 60),
                )

    def _release_backoff_active(self, now_ts):
        return bool(float(now_ts) < self.release_backoff_until_ts and not self._release_immediate)

    def _write_input(self, sock, value, reason, now_ts):
        """Schreibt Eingang 1 genau einmal und bestätigt per Rücklesen von 4002 und 5001."""

        if not _authorize_heatpump_output(self, f"stiebel_isg:sg_input1:{value}"):
            if value == 0 and self.owned:
                self.release_pending = True
                self.release_pending_reason = reason
            return self._outcome("blocked", "actuator_gate_blocked")
        if value == 1:
            # Der Merker entsteht vor dem Schreiben: Auch ein Abbruch zwischen
            # Schreiben und Bestätigung lässt den Eingang als eigen erkennbar.
            if not self._persist_owner_marker(True, confirmed=False, reason=reason, now_ts=now_ts):
                return self._outcome("blocked", "owner_marker_unwritable")
            self.owned = True
            self.owned_confirmed = False
            # Beginn des Latenzfensters für eine späte Wirkung dieses FC06.
            self.unconfirmed_write_ts = float(now_ts)
            self._late_effect_seen = False
        self._count_write(value, now_ts)
        self.last_write_confirmed = False
        try:
            self._send_write(sock, value)
        except StiebelSgRegisterLockError:
            raise
        except Exception as exc:
            self._record_failure(exc, now_ts, context="fc06")
            if value == 0:
                self._note_release_failed(reason, now_ts)
            elif isinstance(exc, StiebelSgModbusExceptionResponse):
                # Nur eine Exception-Antwort auf das FC06 selbst heißt: Das ISG hat
                # den Schreibzugriff abgewiesen, Eingang 1 ist nicht gesetzt.
                self.owned = False
                self.owned_confirmed = False
                self._latch_unconfirmed_write(now_ts)
                self._persist_owner_marker(False, confirmed=True, reason="write_rejected", now_ts=now_ts)
            else:
                # Wirkung unbekannt: Der Eingang bleibt als unbestätigt eigen markiert.
                self._latch_unconfirmed_write(now_ts)
            return self._outcome("failed", self._failure_reason(exc), attempted=True, command_sent=True)
        try:
            snapshot = self._read_registers(sock)
        except StiebelSgRegisterLockError:
            raise
        except Exception as exc:
            # Das FC06 ist per Echo quittiert; nur das Rücklesen danach scheiterte
            # (auch mit einer Modbus-Exception). Die Wirkung ist unbekannt, nie
            # „abgewiesen“: Ein „1“ bleibt unbestätigt eigen und sperrt weitere
            # Schreibversuche, eine Rücknahme bleibt offen.
            self._record_failure(exc, now_ts, context="readback_after_write")
            if value == 0:
                self._note_release_failed(reason, now_ts)
            else:
                self.owned = True
                self.owned_confirmed = False
                self._latch_unconfirmed_write(now_ts)
            return self._outcome("failed", self._failure_reason(exc), attempted=True, command_sent=True)
        self._record_snapshot(snapshot, now_ts)
        confirmed = bool(
            snapshot.get("input1") == value
            and (
                self.readback.get("valid") is True
                # Rücknahme bei dauerhaft 0 gemeldetem Reglertyp: 4002 und 5001 gültig.
                or (value == 0 and self._registers_valid_except_controller(snapshot))
            )
        )
        self.last_write_confirmed = bool(confirmed)
        self.expected_state = self._expected_operating_state(snapshot.get("switch"), snapshot.get("input2"), value)
        if value == 1:
            # Per Echo quittiert: Das „1“ bleibt eigen, auch wenn das Rücklesen es
            # (noch) nicht zeigt. Unbestätigt sperrt es weitere Schreibversuche
            # (siehe _latch_unconfirmed_write).
            self.owned = True
            self.owned_confirmed = bool(confirmed)
            if confirmed:
                self.unconfirmed_write_latched = False
                self._late_effect_seen = False
            else:
                self._latch_unconfirmed_write(now_ts)
            self._persist_owner_marker(True, confirmed=confirmed, reason=reason, now_ts=now_ts)
        elif confirmed:
            self.startup_reconcile_pending = self.recovery_check_pending = False
            self.owned = False
            self.owned_confirmed = False
            self.release_pending = False
            self.release_pending_reason = ""
            self._clear_release_backoff()
            self._persist_owner_marker(False, confirmed=True, reason=reason, now_ts=now_ts)
        else:
            self._note_release_failed(reason, now_ts)
        if not confirmed:
            logger.error(
                "Stiebel-ISG SG Ready: Eingang 1 -> %s nicht bestätigt (gelesen %s, Grund %s).",
                value,
                snapshot.get("input1"),
                reason,
            )
            self.io_not_before_ts = float(now_ts) + self.RETRY_INTERVAL_S
            return self._outcome("failed", "write_not_confirmed", attempted=True, command_sent=True)
        logger.info(
            "Stiebel-ISG SG Ready: Eingang 1 -> %s bestätigt (%s); Betriebszustand 5001=%s, erwartet %s.",
            value,
            reason,
            snapshot.get("state"),
            self.expected_state,
        )
        return self._outcome(
            "confirmed",
            "positive_confirmed" if value == 1 else "normal_confirmed",
            attempted=True,
            command_sent=True,
            readback_confirmed=True,
        )

    def _with_connection(self, action, now_ts):
        self.last_io_attempt_ts = float(now_ts)
        sock = None
        try:
            try:
                sock = self._open()
            except Exception as exc:
                self._record_failure(exc, now_ts)
                return None, exc
            return action(sock), None
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass

    # --- Schnittstelle zum Energy Manager ------------------------------------

    def update_runtime(self, *, enabled, auto_mode_enabled):
        """Bindet Opt-in und Nutzerfreigabe je Zyklus; ein eigener Eingang wird dann zurückgenommen."""

        was_active = bool(self.enabled and self.auto_mode_enabled)
        self.enabled = bool(enabled)
        self.auto_mode_enabled = bool(auto_mode_enabled)
        if self.owned and not (self.enabled and self.auto_mode_enabled):
            if was_active:
                # Nutzer-Aus und Schreibschalter aus: Der erste Rücknahmeversuch
                # folgt sofort, auch während einer Wartezeit nach unbestätigten
                # Rücknahmen.
                self._release_immediate = True
            if not self.release_pending:
                self.release_pending = True
                self.release_pending_reason = "opt_in_off" if not self.enabled else "automatic_mode_off"

    def connect(self):
        return bool(self.ip and self.ip != "0.0.0.0")

    def close(self):
        return None

    def keep_alive(self, force_open=True):
        return None

    def update_surplus(self, grid_w, **kwargs):
        return None

    def write_zirkulation(self, mode):
        return True

    def write_hz_boost(self, mode, temp=None):
        return self.set_boost(mode, temp, 0, None)

    def write_ww_boost(self, mode, temp=45.0):
        return self.set_boost(0, None, mode, temp)

    def set_boost(self, hz_mode, hz_temp, ww_mode, ww_temp, kuehl_mode=0, kuehl_soll=None, wp_data=None, **kwargs):
        is_pause = bool(hz_mode == 1 and hz_temp is not None and _safe_float(hz_temp, 99.0) <= 20.0)
        positive = bool(not is_pause and (hz_mode == 1 or ww_mode == 1))
        return self.apply_target(1 if positive else 0)

    def apply_target(self, target, now_ts=None):
        """Setzt den eigenen Eingang 1 auf den Zielzustand der zentralen Entscheidung."""

        current_ts = time.time() if now_ts is None else float(now_ts)
        self._roll_write_day(current_ts)
        self._expire_unconfirmed_claim(current_ts)
        target = 1 if target == 1 else 0
        if target == 1:
            # Eine Freigabe nach längerer Pause beginnt eine neue Episode.
            self._expire_unconfirmed_latch(current_ts)
            self._expire_foreign_reset_latch(current_ts)
            self.last_positive_request_ts = current_ts
        self.desired = target
        if target == 0:
            # Eine NORMAL-Entscheidung beendet die Sperren nach einem fremden
            # Rücksetzen und nach einem unbestätigten Schreibvorgang.
            self.foreign_reset_latched = False
            self.unconfirmed_write_latched = False
            if not self.owned:
                # Kein eigener Eingang: nichts zurückzunehmen, kein Buszugriff.
                if self.readback.get("input1") != 1:
                    self._clear_conflict()
                return self._outcome("confirmed", "normal_not_owned", readback_confirmed=True)
            if not getattr(self, "user_stop_transport", False) and current_ts < self.io_not_before_ts:
                self.release_pending = True
                self.release_pending_reason = self.release_pending_reason or "decision_normal"
                return self._outcome("failed", "io_backoff")
            if not getattr(self, "user_stop_transport", False) and self._release_backoff_active(current_ts):
                # Rücknahme mehrfach unbestätigt: nur noch ein Versuch je Wartezeit.
                self.release_pending = True
                self.release_pending_reason = self.release_pending_reason or "decision_normal"
                return self._outcome("failed", "release_backoff")

            def release(sock):
                snapshot = self._read_registers(sock)
                self._record_snapshot(snapshot, current_ts)
                self._note_unconfirmed_input(snapshot.get("input1"), current_ts)
                if not self.owned:
                    # Der unbestätigte Anspruch ist mit dem Latenzfenster gefallen.
                    return self._outcome("confirmed", "normal_not_owned", readback_confirmed=True)
                if not self._release_readback_usable(snapshot):
                    # Unvollständige Werte (Hochlauf): Eigentum bleibt, Rücknahme später.
                    self.release_pending = True
                    self.release_pending_reason = "decision_normal"
                    return self._outcome("failed", self._snapshot_readiness(snapshot) or "readback_invalid")
                if snapshot.get("input1") == 1:
                    self._release_immediate = False
                    return self._write_input(sock, 0, "decision_normal", current_ts)
                if not self.owned_confirmed:
                    # Unbestätigter eigener Anspruch: Er bleibt nur im Latenzfenster
                    # ab dem eigenen FC06; ein darin wirksames eigenes „1“ nimmt der
                    # Manager zurück, ein späteres gilt als fremd.
                    self._clear_pending_release()
                    return self._outcome("confirmed", "normal_confirmed", readback_confirmed=True)
                self.owned = False
                self.owned_confirmed = False
                self.release_pending = False
                self.release_pending_reason = ""
                self._clear_release_backoff()
                self._persist_owner_marker(False, confirmed=True, reason="already_normal", now_ts=current_ts)
                return self._outcome("confirmed", "normal_confirmed", readback_confirmed=True)

            result, error = self._run_io(release, current_ts)
            if error is not None:
                self.release_pending = True
                self.release_pending_reason = "decision_normal"
                return self._outcome("failed", self._failure_reason(error))
            return result

        if not self.enabled:
            return self._outcome("blocked", "opt_in_off")
        if not self.auto_mode_enabled:
            return self._outcome("blocked", "automatic_mode_off")
        if self.foreign_reset_latched:
            return self._outcome("blocked", "foreign_reset_latched")
        if current_ts < self.foreign_reset_block_until_ts:
            # Wartezeit nach fremdem Rücksetzen: gilt über das Ende der Episode hinaus.
            return self._outcome("blocked", "foreign_reset_backoff")
        if self.startup_reconcile_pending:
            return self._outcome("blocked", "startup_reconcile_pending")
        readback_age_s = current_ts - _safe_float(self.readback.get("ts"), 0.0)
        readback_fresh = bool(
            self.readback.get("valid") is True
            and 0.0 <= readback_age_s <= self.READBACK_FRESH_S
        )
        if (
            self.unconfirmed_write_latched
            and (current_ts - self.unconfirmed_since_ts) >= self.UNCONFIRMED_RETRY_S
            and not (self.owned and readback_fresh and self.readback.get("input1") == 1)
        ):
            # Nach 15 Minuten Sperre ist genau ein neuer Schreibversuch erlaubt;
            # bleibt auch er unbestätigt, beginnt eine neue Sperre.
            self.unconfirmed_write_latched = False
            logger.info(
                "Stiebel-ISG SG Ready: Sperre nach unbestätigtem Schreibvorgang seit %d min; "
                "ein neuer Schreibversuch.",
                int((current_ts - self.unconfirmed_since_ts) // 60),
            )
        if self.unconfirmed_write_latched:
            # Kein weiterer Schreibversuch. Zeigt das Rücklesen das eigene „1“
            # inzwischen doch, übernimmt die Entscheidung es mit dieser Freigabe.
            if self.owned and readback_fresh and self.readback.get("input1") == 1:
                self._confirm_own_input("own_input_confirmed_late", current_ts)
                self._clear_pending_release()
                return self._outcome("confirmed", "positive_confirmed", readback_confirmed=True)
            if (
                not self.owned
                or current_ts < self.io_not_before_ts
                or (current_ts - self.last_io_attempt_ts) < self.RETRY_INTERVAL_S
            ):
                # Höchstens ein reiner Lesezugriff je 15 s, nie ein Schreibversuch.
                return self._outcome("blocked", "unconfirmed_write_latched")

            def check_late_effect(sock):
                snapshot = self._read_registers(sock)
                self._record_snapshot(snapshot, current_ts)
                self._note_unconfirmed_input(snapshot.get("input1"), current_ts)
                if self.owned and self.readback.get("valid") is True and snapshot.get("input1") == 1:
                    self._confirm_own_input("own_input_confirmed_late", current_ts)
                    self._clear_pending_release()
                    return self._outcome("confirmed", "positive_confirmed", readback_confirmed=True)
                return self._outcome("blocked", "unconfirmed_write_latched")

            result, error = self._run_io(check_late_effect, current_ts)
            if error is not None:
                return self._outcome("blocked", "unconfirmed_write_latched")
            return result
        if not getattr(self, "user_stop_transport", False) and current_ts < self.io_not_before_ts:
            return self._outcome("blocked", "io_backoff")
        if self.owned and self.owned_confirmed and readback_fresh and self.readback.get("input1") == 1:
            # Bereits eigener, frisch bestätigter Eingang: kein Nachschreiben. Eine
            # noch offene Rücknahme erledigt sich, weil die Entscheidung wieder
            # „1“ verlangt.
            self._clear_pending_release()
            return self._outcome("confirmed", "positive_confirmed", readback_confirmed=True)

        def engage(sock):
            snapshot = self._read_registers(sock)
            self._record_snapshot(snapshot, current_ts)
            self._note_unconfirmed_input(snapshot.get("input1"), current_ts)
            if snapshot.get("input1") not in (0, 1) or snapshot.get("switch") not in (0, 1) or snapshot.get("input2") not in (0, 1):
                return self._outcome("blocked", "readback_invalid")
            if snapshot.get("switch") != 1:
                return self._outcome("blocked", "sg_ready_not_enabled_in_wpm")
            if self.readback.get("valid") is not True:
                # Hochlauf: weder schreiben noch einen Eingang als fremd bewerten.
                return self._outcome("blocked", "isg_not_ready")
            if snapshot.get("input2") != 0:
                return self._outcome("blocked", "input2_not_normal")
            if snapshot.get("input1") == 1:
                if self.owned:
                    if not self.owned_confirmed:
                        self._confirm_own_input("own_input_confirmed_late", current_ts)
                    self.recovery_check_pending = False
                    self._clear_pending_release()
                    return self._outcome("confirmed", "positive_confirmed", readback_confirmed=True)
                self._set_conflict(
                    "foreign_input_active",
                    "Eingang 1 (4002) ist bereits fremd gesetzt; er wird nicht übernommen",
                    current_ts,
                )
                return self._outcome("blocked", "foreign_input_active")
            if self.owned and self.recovery_check_pending:
                # Nach Ausfall oder Hochlauf des ISG steht der flüchtige Eingang
                # wieder auf 0. Das ist kein fremdes Rücksetzen; die weiter
                # verlangte Freigabe setzt ihn neu.
                self.owned = False
                self.owned_confirmed = False
                self._persist_owner_marker(False, confirmed=True, reason="own_input_lost_isg_restart", now_ts=current_ts)
                logger.info("Stiebel-ISG SG Ready: Eingang 1 steht nach ISG-Ausfall wieder auf 0; Freigabe wird neu gesetzt.")
            elif self.owned and self.owned_confirmed:
                # Bestätigt eigener Eingang ist ohne eigenen Schreibvorgang auf 0
                # gefallen: fremder Eingriff, kein Gegenschreiben.
                self.owned = False
                self.owned_confirmed = False
                self._persist_owner_marker(False, confirmed=True, reason="own_input_reset_externally", now_ts=current_ts)
                self._latch_foreign_reset(current_ts)
                self._set_conflict(
                    "foreign_reset",
                    "eigener Eingang 1 wurde extern auf 0 gesetzt",
                    current_ts,
                )
                return self._outcome("blocked", "foreign_reset_latched")
            self.recovery_check_pending = False
            self._clear_conflict()
            return self._write_input(sock, 1, "decision_positive", current_ts)

        result, error = self._run_io(engage, current_ts)
        if error is not None:
            return self._outcome("failed", self._failure_reason(error))
        return result

    def _run_io(self, action, now_ts):
        try:
            return self._with_connection(action, now_ts)
        except StiebelSgRegisterLockError as exc:
            logger.critical("Stiebel-ISG SG Ready: Registersperre ausgelöst (%s)", exc)
            return self._outcome("blocked", "register_lock"), None
        except Exception as exc:
            self._record_failure(exc, now_ts)
            return None, exc

    def refresh_readback_if_due(self, now_ts=None, min_interval_s=None, *, observe_only=False):
        """Liest die SG-Ready-Register periodisch und nimmt nur den eigenen Eingang zurück.

        Die Leserunde bewertet Start, Wiederkehr nach Verbindungsverlust,
        ausgeschalteten Schreibschalter, Nutzer-Aus und fremde Schreiber. Sie
        setzt nie einen fremd gesetzten Eingang zurück und schreibt nie 1.
        """

        current_ts = time.time() if now_ts is None else float(now_ts)
        self._roll_write_day(current_ts)
        self._expire_unconfirmed_latch(current_ts)
        self._expire_foreign_reset_latch(current_ts)
        self._expire_unconfirmed_claim(current_ts)
        if not self.connect():
            return self.readback
        if not self.enabled and not self.owned and self._pending_owner_marker is None:
            # Opt-in aus und kein eigener Eingang: kein einziger Buszugriff.
            return self.readback
        urgent = self.startup_reconcile_pending or self.release_pending
        interval = self.RETRY_INTERVAL_S if urgent else _safe_float(min_interval_s, self.REFRESH_INTERVAL_S)
        if self.last_io_attempt_ts > 0.0 and (current_ts - self.last_io_attempt_ts) < interval:
            return self.readback
        if not getattr(self, "user_stop_transport", False) and current_ts < self.io_not_before_ts:
            return self.readback

        def observe(sock):
            snapshot = self._read_registers(sock)
            self._record_snapshot(snapshot, current_ts)
            if observe_only:
                if not self.owned or snapshot.get("input1") == 0:
                    self.startup_reconcile_pending = False
                if snapshot.get("input1") == 0 and self.owned and self._release_readback_usable(snapshot):
                    self._drop_own_claim("own_input_already_normal", current_ts)
                return None
            return self._reconcile(sock, snapshot, current_ts)

        self._run_io(observe, current_ts)
        return self.readback

    def _release_reason(self, input1, input2, now_ts):
        """Grund, den eigenen gesetzten Eingang zurückzunehmen, sonst leer."""

        if not (self.owned and input1 == 1):
            return ""
        if self.release_pending:
            return self.release_pending_reason or "release_retry"
        if not self.enabled:
            return "opt_in_off"
        if input2 == 1:
            # Mit gesetztem Eingang 2 ergäbe der eigene Eingang Zustand 4 (Maximalwerte).
            return "input2_active_release"
        if self.startup_reconcile_pending:
            # Im Dienst entscheidet der gemeinsame Plan nach allen Quellenlesern.
            if hasattr(self, "user_stop_states"):
                return ""
            _, plan = user_stop_plan({}, clock=control_time.sample(), stopping=True, owned=self.owned)
            return "startup_own_input_reset" if plan["attempt"] else ""
        if self.desired != 1:
            return "decision_normal"
        if not self.owned_confirmed and now_ts - self.last_positive_request_ts > self.UNCONFIRMED_ADOPT_S:
            # Ein im Latenzfenster wirksam gewordenes eigenes „1“ wird nur
            # zurückgenommen, wenn die Entscheidung seit UNCONFIRMED_ADOPT_S keine
            # Freigabe mehr verlangt. Verlangt sie weiter, übernimmt ihre nächste
            # Freigabe den Eingang als bestätigt eigen (apply_target).
            return "unconfirmed_write_late_effect"
        return ""

    def _release_own_input(self, sock, reason, now_ts):
        if self._release_backoff_active(now_ts):
            # Rücknahme mehrfach unbestätigt: bis zum Ende der Wartezeit nur lesen.
            return None
        self._release_immediate = False
        result = self._write_input(sock, 0, reason, now_ts)
        return result

    def _drop_own_claim(self, reason, now_ts):
        self.owned = False
        self.owned_confirmed = False
        self._late_effect_seen = False
        self.release_pending = False
        self.release_pending_reason = ""
        self._clear_release_backoff()
        self._persist_owner_marker(False, confirmed=True, reason=reason, now_ts=now_ts)

    def _reconcile(self, sock, snapshot, now_ts):
        input1 = snapshot.get("input1")
        input2 = snapshot.get("input2")
        # Unbestätigter Anspruch: Nur ein im Latenzfenster gelesenes „1“ ist eigen.
        self._note_unconfirmed_input(input1, now_ts)
        if self.readback.get("valid") is not True or input1 not in (0, 1):
            # Unvollständige Werte (etwa beim Hochlauf des ISG): kein Schreiben von
            # „1“, keine Bewertung als fremd; jeder offene Abgleich bleibt offen.
            # Meldet das ISG nur den Reglertyp 5002 als 0, sind 4002 und 5001
            # gültig gelesen: Der eigene Eingang darf zurückgenommen werden.
            if self._release_readback_usable(snapshot):
                release_reason = self._release_reason(input1, input2, now_ts)
                if release_reason:
                    return self._release_own_input(sock, release_reason, now_ts)
                if input1 == 0 and (
                    self.owned_confirmed
                    or self.startup_reconcile_pending
                    or self._late_effect_seen
                ):
                    self._drop_own_claim("own_input_already_normal", now_ts)
            return None
        release_reason = self._release_reason(input1, input2, now_ts)
        if release_reason:
            return self._release_own_input(sock, release_reason, now_ts)
        if self.startup_reconcile_pending and self.owned and hasattr(self, "user_stop_states"):
            return None
        if self.owned and input1 == 0:
            externally_reset = bool(
                self.owned_confirmed
                and self.desired == 1
                and not self.startup_reconcile_pending
                and not self.recovery_check_pending
            )
            keep_unconfirmed_claim = bool(
                not self.owned_confirmed
                and not self.startup_reconcile_pending
                and not self._late_effect_seen
            )
            if keep_unconfirmed_claim:
                # Unbestätigter eigener Schreibvorgang ohne sichtbare Wirkung: Der
                # Anspruch bleibt nur im Latenzfenster ab dem eigenen FC06 (siehe
                # _expire_unconfirmed_claim); ein darin wirksames „1“ ist eigen.
                self.release_pending = False
                self.release_pending_reason = ""
            else:
                self._drop_own_claim("own_input_already_normal", now_ts)
            if externally_reset:
                self._latch_foreign_reset(now_ts)
                self._set_conflict("foreign_reset", "eigener Eingang 1 wurde extern auf 0 gesetzt", now_ts)
        elif not self.owned and input1 == 1 and self._pending_owner_marker is None:
            self._set_conflict(
                "foreign_input_active",
                "Eingang 1 (4002) steht auf 1, ohne dass der Energy Manager ihn gesetzt hat",
                now_ts,
            )
        elif input1 == 0:
            self._clear_conflict()
        if not self.owned:
            self.release_pending = False
            self.release_pending_reason = ""
        if self._pending_owner_marker is None:
            # Solange der Merker noch offen ist (abweichender Reglertyp), bleibt
            # der Startabgleich offen: kein neues „1“ und keine Bewertung als fremd.
            self.startup_reconcile_pending = False
        self.recovery_check_pending = False
        return None

    def release_owned_input(self, reason="shutdown", now_ts=None):
        """Nimmt beim Beenden ausschließlich den eigenen Eingang zurück (kein Backoff)."""

        current_ts = time.time() if now_ts is None else float(now_ts)
        self._expire_unconfirmed_claim(current_ts)
        if not self.owned and self._pending_owner_marker is None:
            return True

        def release(sock):
            snapshot = self._read_registers(sock)
            self._record_snapshot(snapshot, current_ts)
            self._note_unconfirmed_input(snapshot.get("input1"), current_ts)
            if not self.owned:
                # Der noch offene Merker gehört nicht zu diesem Regler, oder der
                # unbestätigte Anspruch ist mit dem Latenzfenster gefallen.
                return "not_owned"
            if not self._release_readback_usable(snapshot):
                # Hochlauf des ISG: nicht schreiben; der nächste Start prüft erneut.
                return False
            if snapshot.get("input1") == 1:
                return self._write_input(sock, 0, reason, current_ts)
            self._drop_own_claim(reason, current_ts)
            return True

        result, error = self._run_io(release, current_ts)
        if error is None and result == "not_owned":
            return True
        if error is not None or result is not True:
            logger.error(
                "Stiebel-ISG SG Ready: eigener Eingang beim Beenden nicht bestätigt zurückgenommen (%s); "
                "der nächste Start prüft ihn erneut.",
                self.last_error or self.last_reason,
            )
            return False
        logger.info("Stiebel-ISG SG Ready: eigener Eingang beim Beenden zurückgenommen (%s).", reason)
        return True

    def actuator_readback_evidence(self):
        return {
            "valid": bool(self.readback.get("valid")),
            "ts": _safe_float(self.readback.get("ts"), 0.0),
            "switch": self.readback.get("switch"),
            "input1": self.readback.get("input1"),
            "input2": self.readback.get("input2"),
            "state": self.readback.get("state"),
        }

    def diagnostic_export(self, now_ts=None):
        """Diagnoseblock ohne persönliche Daten (keine Adresse, keine Zugangsdaten)."""

        current_ts = time.time() if now_ts is None else float(now_ts)
        readback_ts = _safe_float(self.readback.get("ts"), 0.0)
        state = self.readback.get("state")
        return {
            "schema": "stiebel_sg_ready_v1",
            "experimental": True,
            "active": True,
            "write_enabled": bool(self.enabled),
            "auto_mode_enabled": bool(self.auto_mode_enabled),
            "target_input1": self.desired,
            "input1": self.readback.get("input1"),
            "operating_state": state,
            "expected_operating_state": self.expected_state,
            "operating_state_matches": (
                bool(state == self.expected_state)
                if state is not None and self.expected_state is not None
                else None
            ),
            "sg_ready_switch": self.readback.get("switch"),
            "input2": self.readback.get("input2"),
            "controller_id": self.readback.get("controller_id"),
            "readback_valid": bool(self.readback.get("valid")),
            "readback_age_s": round(current_ts - readback_ts, 1) if readback_ts > 0.0 else None,
            "isg_reachable": self.reachable,
            "isg_ready": self.isg_ready,
            "own_input": bool(self.owned),
            "own_input_confirmed": bool(self.owned and self.owned_confirmed),
            "unconfirmed_write_latched": bool(self.unconfirmed_write_latched),
            "owner_identity": self.owner_identity or ("pending" if self._pending_owner_marker is not None else ""),
            "owner_marker_error": self.owner_marker_error,
            "release_pending": bool(self.release_pending),
            "release_backoff_active": bool(current_ts < self.release_backoff_until_ts),
            "startup_reconcile_pending": bool(self.startup_reconcile_pending),
            "last_write_ts": self.last_write_ts or None,
            "last_write_value": self.last_write_value,
            "last_write_confirmed": self.last_write_confirmed,
            "writes_today": int(self.writes_today),
            "writes_warn_threshold": int(self.write_warn_per_day),
            "writes_warning": bool(self.writes_today >= self.write_warn_per_day),
            "reason": self.last_reason,
            "reason_text": STIEBEL_SG_READY_REASON_TEXT.get(self.last_reason, self.last_reason),
            "conflict": {
                "active": bool(self.conflict.get("active")),
                "kind": self.conflict.get("kind") or "",
                "since_ts": self.conflict.get("since_ts") or None,
                "message": self.conflict.get("message") or "",
                "foreign_reset_latched": bool(self.foreign_reset_latched),
                "foreign_reset_count": int(self.foreign_reset_count),
                "foreign_reset_backoff_until_ts": (
                    self.foreign_reset_block_until_ts
                    if current_ts < self.foreign_reset_block_until_ts
                    else None
                ),
            },
            "last_error": self.last_error,
        }



def stiebel_sg_ready_diagnostic(wp, wp_type, config, *, stale_owner_marker=False, now_ts=None):
    """Diagnoseblock ``stiebel_sg_ready`` für luxtronik.json (nur bei Stiebel)."""

    if isinstance(wp, StiebelIsgSgReady):
        return wp.diagnostic_export(now_ts=now_ts)
    if _safe_int(wp_type, -1) != 4:
        return None
    contract = stiebel_sg_ready_output_contract(config)
    reason = contract["reason"] if not contract["active"] else "restart_required"
    texts = {
        "opt_in_off": "Schreibschalter „SG Ready schreiben (experimentell)“ ist aus; es wird nichts geschrieben",
        "heatpump_logging_off": "WP-/Verbrauchslogging ist aus",
        "isg_ip_missing": "ISG-Adresse fehlt",
        "shelly_sg_ready_configured": "Shelly-SG-Ready/EVU-Kontakt ist konfiguriert und hat Vorrang",
        "restart_required": "Schreibschalter wurde eingeschaltet; wirksam nach Neustart des Wärmepumpen-Managers",
    }
    return {
        "schema": "stiebel_sg_ready_v1",
        "experimental": True,
        "active": False,
        "reason": reason,
        "reason_text": texts.get(reason, reason),
        "stale_owner_marker": bool(stale_owner_marker),
        "writes_today": 0,
    }


def stiebel_sg_ready_owner_marker_present(path):
    """Meldet einen noch als eigen markierten Eingang, ohne den Bus anzufassen."""

    try:
        with open(path, "r", encoding="utf-8") as handle:
            marker = json.load(handle)
    except Exception:
        return False
    return bool(isinstance(marker, dict) and marker.get("owned") is True)


# Pfade
script_dir = os.path.dirname(os.path.abspath(__file__))
installer_dir = os.path.dirname(script_dir)
if installer_dir not in sys.path:
    sys.path.insert(0, installer_dir)
try:
    from market_economics import current_market_consumer_release
except Exception:
    def current_market_consumer_release(storage_plan, device, config=None, now_ms=None):
        return {"allowed": False, "reason": "market_plan_import_error"}

# NEU: Logging Konfiguration
LOG_DIR = "/var/www/html/logs"

# Bestehende Pfade
RAMDISK_FILE = "/var/www/html/ramdisk/luxtronik.json"
HISTORY_FILE = "/var/www/html/ramdisk/luxtronik_history.json"
BACKUP_DIR = "/var/www/html/data/luxtronik_archive"
LUXTRONIK_RAMDISK_HISTORY_MAX_LINES = 1440
LUXTRONIK_RAMDISK_HISTORY_MAX_BYTES = 8 * 1024 * 1024
LUXTRONIK_RAMDISK_HISTORY_TRIM_INTERVAL_S = 600
LUXTRONIK_ARCHIVE_INTERVAL_S = 5 * 60
LUXTRONIK_ARCHIVE_RETENTION_DAYS = 7
LEGACY_ENERGY_STATE_FILE = "/var/www/html/data/morning_boost_state.json"
ENERGY_STATE_FILE = "/var/www/html/data/energy_manager_state.json"
SHELLY_HEATPUMP_STATE_FILE = "/var/www/html/data/shelly_heatpump_state.json"
# Eigentumsmerker des experimentellen ISG-SG-Ready-Ausgangs. Er liegt im
# persistenten Datenordner, damit auch nach einem Stromausfall nur der eigene
# Eingang zurückgenommen wird; geschrieben wird nur bei Eigentumswechseln.
STIEBEL_SG_READY_STATE_FILE = "/var/www/html/data/stiebel_sg_ready_state.json"
ENERGY_STATE_CHECKPOINT_ACTIVE_HEARTBEAT_S = 120.0
ENERGY_STATE_CHECKPOINT_IDLE_HEARTBEAT_S = 900.0
CAR_SESSION_CHECKPOINT_ACTIVE_HEARTBEAT_S = 120.0
CAR_SESSION_CHECKPOINT_IDLE_HEARTBEAT_S = 900.0
ENERGY_STATE_ACTIVE_RESTORE_MAX_AGE_S = 1200.0
HEATPUMP_LIVE_REVALIDATION_MAX_AGE_S = 120.0
STORAGE_PRIMARY_BUDGET_MAX_AGE_S = 30.0
STORAGE_PRIMARY_BUDGET_SCHEMAS = frozenset({"wb_pv_budget_control_v2"})
STORAGE_PRIMARY_BUDGET_IDENTITY_SCHEMA = "storage_consumer_budget_identity_v1"
STORAGE_PRIMARY_BUDGET_IDENTITY_KEYS = frozenset({
    "schema_version",
    "decision_generation",
    "decision_ts",
    "decision_owner",
    "decision_effect",
    "decision_state",
    "decision_mode",
    "decision_value_w",
    "decision_protected",
    "authorized_wallbox_budget_w",
    "authorized_heatpump_budget_w",
    "authorized_heater_budget_w",
    "binding_status",
    "plan_id",
    "slot_id",
    "action_id",
})
STORAGE_PRIMARY_BUDGET_BINDING_NOT_APPLICABLE = "not_applicable"
STORAGE_BUDGET_FALLBACK_MAX_AGE_S = 90.0
STORAGE_BUDGET_FALLBACK_SCHEMAS = frozenset({"storage_manager_state_v1"})
STORAGE_BUDGET_IDENTITY_KEYS = (
    "budget_revision",
    "budget_id",
    "plan_id",
    "slot_id",
)
HEATPUMP_SG_READY_START_RESERVATION_MAX_S = HEATPUMP_SG_READY_START_RESERVATION_S
HEATPUMP_DIRECT_START_RESERVATION_MAX_S = HEATPUMP_DIRECT_START_RESERVATION_S
# Kompatibilitätsname für bestehende Diagnose-/Testflächen. Neue
# Laufzeitentscheidungen verwenden die typisierte Dauer unten.
HEATPUMP_START_RESERVATION_MAX_S = HEATPUMP_SG_READY_START_RESERVATION_MAX_S
HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S = 600.0
FLAG_FILE = "/var/www/html/ramdisk/manual_boost.flag"
VEHICLES_JSON_FILE = "/var/www/html/ramdisk/vehicles.json"
WS_JSON_FILE = "/var/www/html/ramdisk/waermepumpe.json"
FORCE_FLAG_FILE = "/var/www/html/ramdisk/force_bluelink.flag"
V4_CONFIG_PATH = "/var/www/html/data/e3dc_v4.json"
LEGACY_CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "e3dc.config.txt",
)
STORAGE_PLAN_PATH = "/var/www/html/ramdisk/storage_plan.json"
PRICE_BOOST_PLAN_PATH = "/var/www/html/ramdisk/price_boost_plan.json"
PRICE_BOOST_PLAN_MAX_AGE_S = 45 * 60
PRICE_BOOST_CONSUMER_CONFIG = {
    "battery": ("cheap_grid_battery_enable", True),
    "wallbox": ("cheap_grid_wallbox_enable", False),
    "heatpump": ("cheap_grid_heatpump_enable", False),
    "heater": ("cheap_grid_heater_enable", False),
}
PREDUMP_PLAN_PATH = "/var/www/html/ramdisk/predump_consumer_plan.json"
ENERGY_DECISION_LATEST_PATH = "/var/www/html/ramdisk/energy_decision_latest.json"
EMS_DECISION_LATEST_PATH = default_surface_path("/var/www/html/ramdisk")
HEAT_POLICY_LATEST_PATH = "/var/www/html/ramdisk/heat_policy_latest.json"
ENERGY_DECISION_HISTORY_PREFIX = "energy_decision_history_"

_energy_decision_history_state = {}

def read_manual_boost_command(path=FLAG_FILE):
    """Liest einen privaten atomaren Auftrag, ohne Links zu folgen oder Inode-Wechsel zu überholen."""
    absent = {"present": False, "valid": False, "action": "none", "reason": "absent"}
    try:
        lst = os.lstat(path)
    except FileNotFoundError:
        return absent
    except OSError as exc:
        return {**absent, "present": True, "reason": f"lstat_error:{type(exc).__name__}"}

    if not stat.S_ISREG(lst.st_mode) or lst.st_nlink != 1:
        return {**absent, "present": True, "reason": "not_regular_single_link"}
    if lst.st_mode & 0o007:
        return {**absent, "present": True, "reason": "world_accessible"}
    if lst.st_size <= 0 or lst.st_size > 4096:
        return {**absent, "present": True, "reason": "invalid_size"}

    fd = None
    try:
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags)
        opened = os.fstat(fd)
        if (
            opened.st_dev != lst.st_dev
            or opened.st_ino != lst.st_ino
            or not stat.S_ISREG(opened.st_mode)
            or opened.st_nlink != 1
        ):
            return {**absent, "present": True, "reason": "inode_changed"}
        chunks = []
        remaining = 4097
        while remaining > 0:
            chunk = os.read(fd, min(remaining, 1024))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
        if len(raw) > 4096:
            return {**absent, "present": True, "reason": "oversize"}
        text = raw.decode("utf-8", errors="strict").strip()
    except (OSError, UnicodeError) as exc:
        return {**absent, "present": True, "reason": f"read_error:{type(exc).__name__}"}
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass

    action = "on"
    schema = "legacy_manual_boost_flag"
    if text.startswith("{"):
        try:
            payload = json.loads(text)
        except (TypeError, ValueError):
            return {**absent, "present": True, "reason": "invalid_json"}
        if not isinstance(payload, dict) or payload.get("schema") != "manual_heatpump_command_v1":
            return {**absent, "present": True, "reason": "invalid_schema"}
        action = str(payload.get("action") or "").strip().lower()
        if action not in ("on", "off"):
            return {**absent, "present": True, "reason": "invalid_action"}
        schema = "manual_heatpump_command_v1"
    elif not text:
        return {**absent, "present": True, "reason": "empty_legacy_flag"}

    return {
        "present": True,
        "valid": True,
        "action": action,
        "schema": schema,
        "mtime": float(lst.st_mtime),
        "dev": int(lst.st_dev),
        "ino": int(lst.st_ino),
        "reason": "ok",
    }


def manual_boost_command_is_current(command, path=FLAG_FILE):
    """Prüft, ob ein bereits gelesener Auftrag weiterhin den aktuellen Inode bezeichnet."""
    if not isinstance(command, dict) or not command.get("valid"):
        return False
    try:
        current = os.lstat(path)
        return bool(
            stat.S_ISREG(current.st_mode)
            and current.st_nlink == 1
            and int(current.st_dev) == int(command.get("dev", -1))
            and int(current.st_ino) == int(command.get("ino", -1))
        )
    except OSError:
        return False


def _lock_manual_command_directory(path):
    """Sperrt das von Web-Submitter und Owner gemeinsam verwendete Befehlsverzeichnis."""
    import fcntl

    parent = os.path.dirname(os.path.abspath(path))
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(parent, flags)
    metadata = os.fstat(fd)
    if not stat.S_ISDIR(metadata.st_mode):
        os.close(fd)
        raise OSError("manual command parent is not a directory")
    fcntl.flock(fd, fcntl.LOCK_EX)
    return fd


def _unlock_manual_command_directory(fd):
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def consume_manual_boost_command(command, path=FLAG_FILE):
    """Übernimmt und verbraucht atomar nur den exakt erfolgreich angewendeten Auftrag."""
    lock_fd = None
    claim_path = ""
    try:
        lock_fd = _lock_manual_command_directory(path)
        if not manual_boost_command_is_current(command, path):
            return False
        claim_path = f"{path}.claimed.{os.getpid()}.{time.time_ns()}"
        os.replace(path, claim_path)
        claimed = os.lstat(claim_path)
        if (
            int(claimed.st_dev) != int(command.get("dev", -1))
            or int(claimed.st_ino) != int(command.get("ino", -1))
            or not stat.S_ISREG(claimed.st_mode)
            or claimed.st_nlink != 1
        ):
            if not os.path.lexists(path):
                os.replace(claim_path, path)
                claim_path = ""
            return False
        os.unlink(claim_path)
        claim_path = ""
        os.fsync(lock_fd)
        return True
    except OSError:
        return False
    finally:
        if lock_fd is not None:
            try:
                _unlock_manual_command_directory(lock_fd)
            except OSError:
                pass

def _safe_float(value, default=0.0):
    try:
        if value is None:
            return float(default)
        result = float(str(value).replace(",", "."))
        return result if math.isfinite(result) else float(default)
    except Exception:
        return float(default)

def _safe_int(value, default=0):
    return int(round(_safe_float(value, default)))


def _optional_finite_float(value):
    """Liest einen optionalen Messwert, ohne fehlende Evidenz als 0 zu deuten."""

    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _single_vehicle_fallback(vehicles):
    """Verhindert eine willkürliche vehicles[0]-Bindung bei mehreren Autos."""

    if not isinstance(vehicles, list) or len(vehicles) != 1:
        return None
    return vehicles[0] if isinstance(vehicles[0], dict) else None


def _strict_storage_budget_ts(value):
    """Liest einen Producer-Zeitstempel ohne Typ-Imputation."""

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    parsed = float(value)
    if not math.isfinite(parsed) or parsed <= 0.0:
        return None
    return parsed


def _storage_budget_revision(value):
    return bool(
        isinstance(value, str)
        and re.fullmatch(r"sha256:[0-9a-f]{64}", value)
    )


def _storage_primary_authorized_consumer_budgets(primary_payload):
    """Liest die drei versiegelten Verbraucheranteile ohne Typ-Imputation."""

    data = primary_payload if isinstance(primary_payload, dict) else {}
    validation = validate_consumer_budget_contract(
        data.get("consumer_budget_contract")
    )
    command_validation = validate_consumer_command_allocations(
        data.get("consumer_budget_contract")
    )
    if (
        validation.get("valid") is not True
        or command_validation.get("valid") is not True
    ):
        return None
    energy_score = (
        data.get("energy_score")
        if isinstance(data.get("energy_score"), dict)
        else {}
    )
    total_w = data.get("consumer_total_budget_w")
    if (
        type(total_w) is not int
        or total_w != validation.get("total_budget_w")
    ):
        return None
    accounting = dict(validation.get("allocations") or {})
    authorized = dict(command_validation.get("allocations") or {})
    for container in (data, energy_score):
        allocations = container.get("consumer_allocations")
        if not isinstance(allocations, dict):
            return None
        if allocations != authorized:
            return None
        if container.get("consumer_accounting_allocations") != accounting:
            return None
    wallbox_w = data.get("budget_w")
    if type(wallbox_w) is not int or wallbox_w != authorized.get("wallbox"):
        return None
    return authorized


def _storage_primary_budget_provenance_contract(primary_payload):
    """Validiert die vollständige Control-v2-Producer- und Gesamtgeneration."""

    data = primary_payload if isinstance(primary_payload, dict) else {}
    result = {
        "schema_version": "storage_primary_budget_provenance_validation_v1",
        "valid": False,
        "reason_code": "PRODUCER_IDENTITY_MISSING",
    }
    identity = data.get("producer_identity")
    if not isinstance(identity, dict):
        return result
    if frozenset(identity) != STORAGE_PRIMARY_BUDGET_IDENTITY_KEYS:
        return {**result, "reason_code": "PRODUCER_IDENTITY_KEYS_INVALID"}
    if identity.get("schema_version") != STORAGE_PRIMARY_BUDGET_IDENTITY_SCHEMA:
        return {**result, "reason_code": "PRODUCER_IDENTITY_SCHEMA_INVALID"}

    decision_ts = identity.get("decision_ts")
    source_ts = data.get("ts")
    if not bool(
        type(decision_ts) is int
        and decision_ts > 0
        and type(source_ts) is int
        and source_ts == decision_ts
    ):
        return {**result, "reason_code": "PRODUCER_TIMESTAMP_INVALID"}
    if identity.get("decision_owner") != "storage_manager":
        return {**result, "reason_code": "PRODUCER_OWNER_INVALID"}
    if identity.get("decision_effect") != "flexible_consumer_power_budget":
        return {**result, "reason_code": "PRODUCER_EFFECT_INVALID"}
    if not isinstance(identity.get("decision_state"), str) or not str(
        identity.get("decision_state")
    ).strip():
        return {**result, "reason_code": "PRODUCER_STATE_INVALID"}

    authorized_budgets = _storage_primary_authorized_consumer_budgets(data)
    authorized_wallbox_budget_w = identity.get(
        "authorized_wallbox_budget_w"
    )
    authorized_heatpump_budget_w = identity.get(
        "authorized_heatpump_budget_w"
    )
    authorized_heater_budget_w = identity.get(
        "authorized_heater_budget_w"
    )
    if not bool(
        type(identity.get("decision_mode")) is int
        and type(identity.get("decision_value_w")) is int
        and identity.get("decision_value_w") >= 0
        and isinstance(identity.get("decision_protected"), bool)
        and isinstance(authorized_budgets, dict)
        and type(authorized_wallbox_budget_w) is int
        and authorized_wallbox_budget_w
        == authorized_budgets.get("wallbox")
        and type(authorized_heatpump_budget_w) is int
        and authorized_heatpump_budget_w
        == authorized_budgets.get("heatpump")
        and type(authorized_heater_budget_w) is int
        and authorized_heater_budget_w
        == authorized_budgets.get("heater")
    ):
        return {**result, "reason_code": "PRODUCER_WATT_CONTRACT_INVALID"}

    binding_status = identity.get("binding_status")
    binding_values = tuple(
        identity.get(key) for key in ("plan_id", "slot_id", "action_id")
    )
    if binding_status == "bound":
        binding_valid = all(
            _storage_budget_revision(value) for value in binding_values
        )
    elif binding_status == STORAGE_PRIMARY_BUDGET_BINDING_NOT_APPLICABLE:
        binding_valid = all(
            value == STORAGE_PRIMARY_BUDGET_BINDING_NOT_APPLICABLE
            for value in binding_values
        )
    else:
        binding_valid = False
    if not binding_valid:
        return {**result, "reason_code": "PRODUCER_PLAN_BINDING_INVALID"}

    generation = identity.get("decision_generation")
    generation_material = {
        key: value
        for key, value in identity.items()
        if key != "decision_generation"
    }
    if not _storage_budget_revision(generation):
        return {**result, "reason_code": "PRODUCER_GENERATION_INVALID"}
    try:
        expected_generation = storage_contract_revision_hash(
            generation_material
        )
    except (TypeError, ValueError):
        return {**result, "reason_code": "PRODUCER_GENERATION_MATERIAL_INVALID"}
    if generation != expected_generation:
        return {**result, "reason_code": "PRODUCER_GENERATION_MISMATCH"}

    budget_revision = data.get("budget_revision")
    if not _storage_budget_revision(budget_revision):
        return {**result, "reason_code": "BUDGET_REVISION_INVALID"}
    revision_material = {
        key: value
        for key, value in data.items()
        if key != "budget_revision"
    }
    try:
        expected_budget_revision = storage_contract_revision_hash(
            revision_material
        )
    except (TypeError, ValueError):
        return {**result, "reason_code": "BUDGET_REVISION_MATERIAL_INVALID"}
    if budget_revision != expected_budget_revision:
        return {
            **result,
            "reason_code": "BUDGET_REVISION_MISMATCH",
            "observed_budget_revision": budget_revision,
            "expected_budget_revision": expected_budget_revision,
            "budget_timestamp_s": data.get("ts"),
        }

    return {
        **result,
        "valid": True,
        "reason_code": "PRIMARY_PRODUCER_AND_BUDGET_REVISION_BOUND",
        "producer_identity": copy.deepcopy(identity),
        "budget_revision": budget_revision,
        "decision_generation": generation,
        "decision_owner": identity.get("decision_owner"),
        "decision_effect": identity.get("decision_effect"),
        "decision_ts": decision_ts,
        "authorized_wallbox_budget_w": authorized_wallbox_budget_w,
        "authorized_heatpump_budget_w": authorized_heatpump_budget_w,
        "authorized_heater_budget_w": authorized_heater_budget_w,
        "binding_status": binding_status,
    }


def _storage_budget_identity(payload):
    """Bindet nur reale, hashbasierte IDs; fehlende IDs bleiben Evidenzlücke."""

    source = payload if isinstance(payload, dict) else {}
    scopes = [source]
    for scope_key in ("storage_dispatch_runtime", "budget_contract"):
        nested = source.get(scope_key)
        if isinstance(nested, dict):
            scopes.append(nested)

    identity = {}
    invalid = []
    for key in STORAGE_BUDGET_IDENTITY_KEYS:
        values = []
        for scope in scopes:
            if key not in scope:
                continue
            value = scope.get(key)
            if not isinstance(value, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
                invalid.append(key)
                continue
            values.append(value)
        if len(set(values)) > 1:
            invalid.append(key)
        elif values:
            identity[key] = values[0]
    return identity, sorted(set(invalid))


def storage_primary_budget_contract(
    primary_payload,
    *,
    now_ts=None,
    file_age_s=None,
    max_age_s=STORAGE_PRIMARY_BUDGET_MAX_AGE_S,
):
    """Bindet das primäre Verbraucherbudget an Schema und Producer-Zeit.

    Die Dateizeit darf als zusätzliche Transportprüfung sperren, ist aber nie
    Ersatz für den im Budget versiegelten Producer-Zeitstempel. Ein bloßes
    erneutes Anfassen einer alten Ramdisk-Datei kann deshalb keine Wärme- oder
    Verbraucherfreigabe erzeugen.
    """

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    max_age_value = max(0.0, _safe_float(max_age_s, STORAGE_PRIMARY_BUDGET_MAX_AGE_S))
    base = {
        "schema_version": "storage_primary_budget_contract_v1",
        "accepted": False,
        "source": "wb_pv_budget",
        "evidence_status": "INVALID",
        "reason_code": "PRIMARY_PAYLOAD_INVALID",
        "timestamp_s": None,
        "age_s": None,
        "file_age_s": None,
        "max_age_s": max_age_value,
        "revision_status": "EVIDENCE_LIMIT",
        "identity": {},
        "producer_provenance": {},
    }
    if not isinstance(primary_payload, dict):
        return base
    schema = primary_payload.get("schema_version")
    if not isinstance(schema, str) or schema not in STORAGE_PRIMARY_BUDGET_SCHEMAS:
        return {**base, "reason_code": "PRIMARY_SCHEMA_INVALID"}
    source_ts = _strict_storage_budget_ts(primary_payload.get("ts"))
    if source_ts is None:
        return {**base, "reason_code": "PRIMARY_TIMESTAMP_INVALID"}
    age_s = now_value - source_ts
    timed = {**base, "timestamp_s": source_ts, "age_s": age_s}
    if age_s < 0.0:
        return {**timed, "reason_code": "PRIMARY_TIMESTAMP_FUTURE"}
    if age_s > max_age_value:
        return {**timed, "reason_code": "PRIMARY_STALE"}
    if file_age_s is not None:
        if (
            isinstance(file_age_s, bool)
            or not isinstance(file_age_s, (int, float))
            or not math.isfinite(float(file_age_s))
            or float(file_age_s) < 0.0
        ):
            return {**timed, "reason_code": "PRIMARY_FILE_AGE_INVALID"}
        timed["file_age_s"] = float(file_age_s)
        if float(file_age_s) > max_age_value:
            return {**timed, "reason_code": "PRIMARY_FILE_STALE"}
    provenance = _storage_primary_budget_provenance_contract(primary_payload)
    if provenance.get("valid") is not True:
        return {
            **timed,
            "reason_code": str(
                provenance.get("reason_code")
                or "PRIMARY_PROVENANCE_INVALID"
            ),
            "producer_provenance": provenance,
        }
    identity = {
        "budget_revision": provenance.get("budget_revision"),
        "decision_generation": provenance.get("decision_generation"),
        "decision_owner": provenance.get("decision_owner"),
        "decision_effect": provenance.get("decision_effect"),
        "decision_ts": provenance.get("decision_ts"),
        "authorized_wallbox_budget_w": provenance.get(
            "authorized_wallbox_budget_w"
        ),
        "authorized_heatpump_budget_w": provenance.get(
            "authorized_heatpump_budget_w"
        ),
        "authorized_heater_budget_w": provenance.get(
            "authorized_heater_budget_w"
        ),
        "binding_status": provenance.get("binding_status"),
    }
    consumer_contract = (
        primary_payload.get("consumer_budget_contract")
        if isinstance(primary_payload.get("consumer_budget_contract"), dict)
        else {}
    )
    heatpump_boost_permission_active = bool(
        primary_payload.get("heatpump_boost_permission_active") is True
        and consumer_contract.get("heatpump_boost_permission_active") is True
    )
    return {
        **timed,
        "accepted": True,
        "evidence_status": "VALID",
        "reason_code": "PRIMARY_FRESH_REVISION_BOUND",
        "revision_status": "BOUND",
        "identity": dict(identity),
        "producer_provenance": provenance,
        "heatpump_boost_permission_active": (
            heatpump_boost_permission_active
        ),
    }


def select_storage_primary_budget(
    primary_payload,
    *,
    now_ts=None,
    file_age_s=None,
    max_age_s=STORAGE_PRIMARY_BUDGET_MAX_AGE_S,
):
    """Projiziert nur ein frisch producer-gebundenes Primärbudget."""

    contract = storage_primary_budget_contract(
        primary_payload,
        now_ts=now_ts,
        file_age_s=file_age_s,
        max_age_s=max_age_s,
    )
    if (
        not contract.get("accepted")
        or contract.get("evidence_status") != "VALID"
    ):
        return contract, None
    return contract, _storage_budget_consumer_projection(
        primary_payload,
        state_key="storage_state",
    )


def storage_budget_fallback_contract(
    fallback_payload,
    *,
    primary_payload=None,
    previous_guard=None,
    now_ts=None,
    max_age_s=STORAGE_BUDGET_FALLBACK_MAX_AGE_S,
):
    """Validiert den Storage-State ausschließlich als Diagnosequelle.

    Die heutige v1-Fläche enthält weder den vollständigen zentralen
    Verbraucher-Vertrag noch eine Producer- und Hashbindung aller projizierbaren
    Wattfelder. Deshalb bleibt auch eine beobachtete gemeinsame ID
    ``EVIDENCE_LIMIT`` und darf keine Verbraucherfreigabe erzeugen. Eine spätere
    v2-Fläche braucht dafür einen eigenen vollständig validierten Vertrag.
    """

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    max_age_value = max(0.0, _safe_float(max_age_s, STORAGE_BUDGET_FALLBACK_MAX_AGE_S))
    prior = previous_guard if isinstance(previous_guard, dict) else {}
    base = {
        "schema_version": "storage_budget_fallback_contract_v1",
        "accepted": False,
        "source": "storage_manager_state",
        "evidence_status": "INVALID",
        "reason_code": "FALLBACK_PAYLOAD_INVALID",
        "timestamp_s": None,
        "age_s": None,
        "max_age_s": max_age_value,
        "revision_status": "EVIDENCE_LIMIT",
        "common_identity": {},
        "replay_guard": dict(prior),
    }
    if not isinstance(fallback_payload, dict):
        return base
    if fallback_payload.get("service") != "storage_manager":
        return {**base, "reason_code": "FALLBACK_SOURCE_INVALID"}

    schema = fallback_payload.get("schema_version")
    if schema is not None and (
        not isinstance(schema, str)
        or schema not in STORAGE_BUDGET_FALLBACK_SCHEMAS
    ):
        return {**base, "reason_code": "FALLBACK_SCHEMA_INVALID"}

    source_ts = _strict_storage_budget_ts(fallback_payload.get("ts"))
    if source_ts is None:
        return {**base, "reason_code": "FALLBACK_TIMESTAMP_INVALID"}
    age_s = now_value - source_ts
    timed = {**base, "timestamp_s": source_ts, "age_s": age_s}
    if age_s < 0.0:
        return {**timed, "reason_code": "FALLBACK_TIMESTAMP_FUTURE"}
    if age_s > max_age_value:
        return {**timed, "reason_code": "FALLBACK_STALE"}

    fallback_identity, fallback_identity_invalid = _storage_budget_identity(fallback_payload)
    if fallback_identity_invalid:
        return {
            **timed,
            "reason_code": "FALLBACK_IDENTITY_INVALID",
            "invalid_identity_keys": fallback_identity_invalid,
        }

    primary = primary_payload if isinstance(primary_payload, dict) else {}
    primary_identity, _primary_identity_invalid = _storage_budget_identity(primary)
    common_keys = sorted(set(fallback_identity) & set(primary_identity))
    common_identity = {key: fallback_identity[key] for key in common_keys}
    mismatches = [
        key
        for key in common_keys
        if fallback_identity[key] != primary_identity[key]
    ]
    if mismatches:
        return {
            **timed,
            "reason_code": "FALLBACK_REVISION_MISMATCH",
            "revision_status": "MISMATCH",
            "common_identity": common_identity,
            "mismatched_identity_keys": mismatches,
        }

    primary_ts = None
    if primary.get("schema_version") == "wb_pv_budget_control_v2":
        primary_ts = _strict_storage_budget_ts(primary.get("ts"))
    if primary_ts is not None and source_ts < primary_ts:
        return {
            **timed,
            "reason_code": "FALLBACK_REPLAY_BEHIND_PRIMARY",
            "common_identity": common_identity,
        }

    previous_ts = _strict_storage_budget_ts(prior.get("timestamp_s"))
    if previous_ts is not None and source_ts < previous_ts:
        return {
            **timed,
            "reason_code": "FALLBACK_REPLAY_BEHIND_ACCEPTED",
            "common_identity": common_identity,
        }
    previous_identity = prior.get("identity") if isinstance(prior.get("identity"), dict) else {}
    same_ts_identity_mismatch = sorted(
        key
        for key in set(fallback_identity) & set(previous_identity)
        if source_ts == previous_ts and fallback_identity[key] != previous_identity[key]
    )
    if same_ts_identity_mismatch:
        return {
            **timed,
            "reason_code": "FALLBACK_REPLAY_IDENTITY_CHANGED",
            "revision_status": "MISMATCH",
            "common_identity": common_identity,
            "mismatched_identity_keys": same_ts_identity_mismatch,
        }

    return {
        **timed,
        "accepted": True,
        "evidence_status": "EVIDENCE_LIMIT",
        "reason_code": (
            "FALLBACK_FRESH_IDENTITY_DIAGNOSTIC_ONLY"
            if common_keys
            else "FALLBACK_FRESH_REVISION_UNAVAILABLE"
        ),
        "revision_status": "EVIDENCE_LIMIT",
        "common_identity": common_identity,
        "replay_guard": {
            "timestamp_s": source_ts,
            "identity": dict(fallback_identity),
        },
    }


def _storage_budget_consumer_projection(payload, *, state_key="state"):
    """Projiziert ein bereits validiertes Budget atomar auf sichere Leserwerte."""

    source = payload if isinstance(payload, dict) else {}
    energy_score = source.get("energy_score") if isinstance(source.get("energy_score"), dict) else {}
    allocations = source.get("consumer_allocations") or energy_score.get("consumer_allocations") or {}
    allocations = dict(allocations) if isinstance(allocations, dict) else {}
    accounting_allocations = (
        source.get("consumer_accounting_allocations")
        or energy_score.get("consumer_accounting_allocations")
        or {}
    )
    accounting_allocations = (
        dict(accounting_allocations)
        if isinstance(accounting_allocations, dict)
        else {}
    )
    consumer_total_budget_w = max(
        0,
        _safe_int(
            source.get("consumer_total_budget_w"),
            _safe_int(energy_score.get("free_for_limbs_w"), 0),
        ),
    )
    heatpump_budget_w = None
    if "heatpump" in allocations:
        heatpump_budget_w = max(0, _safe_int(allocations.get("heatpump"), 0))
    # ``free_for_limbs_w`` ist ein ungebundener Legacy-Resttopf und darf eine
    # bereits je Verbraucher versiegelte Zuteilung nicht erneut freigeben.
    # Wärmeentscheidungen verwenden ausschließlich ``heatpump_budget_w``.
    free_w = 0
    heatpump_accounting_budget_w = None
    if "heatpump" in accounting_allocations:
        heatpump_accounting_budget_w = max(
            0,
            _safe_int(accounting_allocations.get("heatpump"), 0),
        )
    pause_request = source.get("heatpump_pause_request")
    consumer_contract = (
        source.get("consumer_budget_contract")
        if isinstance(source.get("consumer_budget_contract"), dict)
        else {}
    )
    heatpump_boost_permission_active = bool(
        source.get("heatpump_boost_permission_active") is True
        and consumer_contract.get("heatpump_boost_permission_active") is True
    )
    return {
        "free_for_limbs_w": free_w,
        "consumer_total_budget_w": consumer_total_budget_w,
        "must_consume_w": _safe_int(energy_score.get("must_consume_w"), 0),
        "consumer_allocations": allocations,
        "heatpump_budget_w": heatpump_budget_w,
        "heatpump_accounting_budget_w": heatpump_accounting_budget_w,
        "heatpump_boost_permission_active": (
            heatpump_boost_permission_active
        ),
        "wallbox_phase_transition_active": wallbox_phase_transition_blocks_heatpump_start(source),
        "wallbox_phase_transition_reserved_w": max(
            0,
            _safe_int(source.get("wallbox_phase_transition_reserved_w"), 0),
            _safe_int(source.get("wallbox_phase_transition_requested_w_total"), 0),
        ),
        "wallbox_phase_transition_until_ts": _safe_float(
            source.get("wallbox_phase_transition_until_ts"),
            0.0,
        ),
        "heatpump_running_commitment_w": max(
            0,
            _safe_int(source.get("heatpump_running_commitment_w"), 0),
        ),
        "heatpump_pause_request": dict(pause_request) if isinstance(pause_request, dict) else {},
        "storage_state_name": str(source.get(state_key) or "unknown"),
    }


def select_storage_budget_fallback(
    fallback_payload,
    *,
    primary_payload=None,
    previous_guard=None,
    now_ts=None,
    max_age_s=STORAGE_BUDGET_FALLBACK_MAX_AGE_S,
):
    """Hält die heutige Storage-State-v1-Fläche strikt diagnose-only."""

    contract = storage_budget_fallback_contract(
        fallback_payload,
        primary_payload=primary_payload,
        previous_guard=previous_guard,
        now_ts=now_ts,
        max_age_s=max_age_s,
    )
    # Eine spätere Projektion braucht eine explizite v2-Implementierung samt
    # vollständigem Consumer-, Producer- und Hashvertrag. Das bloße Hochstufen
    # eines Diagnoseurteils auf VALID darf diesen Hardwarepfad nicht öffnen.
    return contract, None


def heatpump_keepalive_force_open(
    wp_type,
    boost_active=False,
    pv_pause_active=False,
    pre_pause_active=False,
    price_boost_active=False,
):
    """Hält die empfindliche Luxtronik-SHI-Sitzung auch in NORMAL offen."""
    if _safe_int(wp_type, -1) == 0:
        return True
    return bool(
        boost_active
        or pv_pause_active
        or pre_pause_active
        or price_boost_active
    )


def normalize_luxtronik_shi_mode(value):
    """Normalisiert den SHI-Auftragsmodus, nicht den physischen WP-Status."""
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        mode = int(value)
        return mode if mode in (0, 1, 2) else None

    text = str(value).strip().casefold()
    if not text:
        return None
    try:
        mode = int(float(text.replace(",", ".")))
        return mode if mode in (0, 1, 2) else None
    except (TypeError, ValueError):
        pass

    if text in {
        "aus",
        "auto",
        "normal",
        "---",
        "none",
        "keine beeinflussung",
        "standby",
        "frost",
        "ferien",
        "urlaub",
        "nacht",
        "absenkung",
    }:
        return 0
    if "setpoint" in text or "sollwert" in text:
        return 1
    if "offset" in text:
        return 2
    return None


def normalize_luxtronik_operating_mode(value):
    """Normalisiert die physische Betriebsart aus Modbus oder WebSocket."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        mode = int(value)
        return mode if mode in (0, 1, 2, 3, 4, 5, 6, 7) else None
    text = str(value).strip().casefold()
    if not text:
        return None
    try:
        mode = int(float(text.replace(",", ".")))
        return mode if mode in (0, 1, 2, 3, 4, 5, 6, 7) else None
    except (TypeError, ValueError):
        pass
    if "warmw" in text or "brauchw" in text:
        return 1
    if "schwimm" in text or "pool" in text:
        return 2
    if "evu" in text or "sperr" in text:
        return 3
    if "abtau" in text or "defrost" in text:
        return 4
    if "kühl" in text or "kuehl" in text:
        return 7
    if "heiz" in text:
        return 0
    if text in {"aus", "standby", "keine anforderung", "keine anf."}:
        return 5
    return None


def normalize_native_heatpump_live_payload(raw_payload, wp_type):
    """Bindet die gemeinsame Live-Datei an ihren typisierten Provider.

    Luxtronik und iDM liefern flache Nutzdaten. Dimplex und Stiebel schreiben
    dagegen einen Wrapper mit ``data`` und ``status``. Insbesondere der reale
    Stiebel-Provider heißt ``stiebel_live``; seine vorhandenen Heating-/DHW-
    Statusfelder werden nur für wp_type=4 als Modus-Evidenz übernommen.
    """

    raw = raw_payload if isinstance(raw_payload, dict) else {}
    source = str(raw.get("source") or "").strip().casefold()
    provider_status = (
        raw.get("status") if isinstance(raw.get("status"), dict) else {}
    )
    wrapped_sources = {
        "dimplex_live",
        "stiebel_isg_live",
        "stiebel_live",
    }
    wrapped = bool(source in wrapped_sources and isinstance(raw.get("data"), dict))
    data = dict(raw.get("data") or {}) if wrapped else dict(raw)
    quality = raw.get("quality") if isinstance(raw.get("quality"), dict) else {}
    compressor_quality = quality.get("compressor") if isinstance(quality.get("compressor"), dict) else {}
    compressor_valid = compressor_quality.get("valid") is True
    provider_valid = True
    if source == "idm_live" or source in wrapped_sources:
        provider_valid = raw.get("success") is True

    hz_mode_raw = data.get("Modus Heizen")
    ww_mode_raw = data.get("Modus Warmw.")
    if _safe_int(wp_type, -1) == 4:
        # Ein Qualitätsflag aus einem fehlgeschlagenen oder fremden Wrapper
        # belegt keinen aktuellen Verdichterstatus.
        compressor_valid = bool(compressor_valid and raw.get("success") is True
                                and source == "stiebel_live" and wrapped)
        provider_valid = bool(
            provider_valid
            and source == "stiebel_live"
            and wrapped
            and provider_status.get("valid") is True
            and compressor_valid
        )
        if hz_mode_raw is None:
            hz_mode_raw = provider_status.get(
                "Heating",
                data.get("stiebel_heating_active"),
            )
        if ww_mode_raw is None:
            ww_mode_raw = provider_status.get(
                "DHW",
                data.get("stiebel_dhw_active"),
            )

    return {
        "data": data,
        "source": source,
        "provider_status": provider_status,
        "compressor_valid": compressor_valid,
        "provider_valid": bool(provider_valid),
        "wrapped": wrapped,
        "hz_mode_raw": hz_mode_raw,
        "ww_mode_raw": ww_mode_raw,
    }


def heatpump_compressor_running(wp_data=None, wp_status=None):
    """Ermittelt den Verdichterlauf aus offiziellen und kompatiblen Signalen."""
    data = wp_data if isinstance(wp_data, dict) else {}
    status = wp_status if isinstance(wp_status, dict) else {}
    bitmask = data.get("Status_Waermepumpe_Bitmask", status.get("Status_Waermepumpe_Bitmask"))
    if bitmask is not None:
        return bool(_safe_int(bitmask, 0) & 0x03)
    if (str(data.get("Quelle") or "").casefold() == "stiebel_live"
            or str(status.get("source") or "").casefold() == "stiebel_live"
            or data.get("dimplex_compressor_source") == "modbus_coil"):
        # Schätzleistung und COP dürfen fehlenden Status nicht in Lauf verwandeln.
        # Dimplex: Mit gelesenem Ausgang „Verdichter 1“ zählt nur dieses Signal.
        return any(_safe_int(data.get(key), 0) > 0 for key in ("Verdichter_Ein", "Verdichter"))
    for key in ("Verdichter_Ein", "Verdichter", "Verdichter 1"):
        if key in data or key in status:
            if _safe_int(data.get(key, status.get(key)), 0) > 0:
                return True
    # Rund 150 W können bei Luxtronik ausschließlich Pumpenvorlauf sein. Nur
    # belastbare Leistungsaufnahme oberhalb dieses Vorlaufs ist ein Fallback,
    # wenn kein explizites Verdichtersignal vorliegt.
    if _safe_float(data.get("Leistung_Verdichter_W", status.get("Leistung_Verdichter_W")), 0.0) >= 500.0:
        return True
    for key in ("Leistungsaufnahme", "Leistung_Heiz_kW", "Heizleistung Ist"):
        if _safe_float(data.get(key, status.get(key)), 0.0) >= 0.5:
            return True
    return False

def heatpump_budget_deficit(storage_manager_owns_energy, free_for_limbs_w, grid_start_limit):
    """Return true when a Storage-Manager-owned heat boost has lost its budget."""
    if not storage_manager_owns_energy:
        return False
    required_w = abs(_safe_int(grid_start_limit, -3500))
    if required_w <= 0:
        return False
    return _safe_int(free_for_limbs_w, 0) < required_w


def running_heatpump_budget_underfunded(
    accounting_valid,
    effective_budget_w,
    accounting_w,
    tolerance_w,
):
    """Vergleicht eine laufende WP mit dem wirksamen, nicht nur dem Startbudget."""

    return bool(
        accounting_valid
        and max(0, _safe_int(effective_budget_w, 0))
        + max(0, _safe_int(tolerance_w, 0))
        < max(0, _safe_int(accounting_w, 0))
    )


def heatpump_valid_soc(value):
    """Bewahrt unbekannte und unplausible Akkustände als unbekannt."""
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and 0.0 <= result <= 100.0 else None


def heatpump_soc_protection(soc, min_soc, *, wp_takt_protect=False,
                            last_start_ts=None, min_runtime_min=0.0,
                            signal_window=None, now_ts=None):
    """SoC-Ende nach den parallel laufenden, bereits belegten Haltfristen."""
    now_s = time.time() if now_ts is None else float(now_ts)
    value = heatpump_valid_soc(soc)
    minimum = heatpump_valid_soc(min_soc)
    threshold = max(5.0, minimum - 5.0) if minimum is not None else None
    low = value is not None and threshold is not None and value < threshold
    start = _safe_float(last_start_ts, 0.0)
    known_start = math.isfinite(start) and 0 < start <= now_s
    runtime_left = (heatpump_takt_stop_block(True, start, min_runtime_min, now_ts=now_s)
                    if wp_takt_protect and known_start else 0.0 if not wp_takt_protect else None)
    window = signal_window if isinstance(signal_window, dict) else {}
    signal_left = None
    if window.get("active") is True and window.get("elapsed_s") is not None:
        signal_left = max(0.0, HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S - _safe_float(window["elapsed_s"], 0.0))
    elif window.get("active") is False:
        signal_left = 0.0
    remaining = max(runtime_left or 0.0, signal_left or 0.0)
    # Ohne Taktschutz bleibt die bisherige SoC-Stoppsemantik erhalten.
    held = bool(low and wp_takt_protect and remaining > 0)
    return {"soc": value, "soc_valid": value is not None,
            "soc_reason": None if value is not None else "soc_unknown_or_invalid",
            "start_allowed": value is not None and minimum is not None and value >= minimum,
            "stop_threshold": threshold, "below_stop_threshold": low,
            "compressor_start_ts": start if known_start else None,
            "compressor_reason": None if known_start else "compressor_start_unknown",
            "runtime_remaining_s": runtime_left,
            "signal_remaining_s": signal_left,
            "remaining_s": remaining if runtime_left is not None else None,
            "remaining_reason": None if runtime_left is not None else "compressor_start_unknown",
            "hold_active": held,
            "stop": bool(low and not held and (wp_takt_protect or value > 0)),
            "reason": "soc_minimum_hold" if held else "soc_below_stop_threshold" if low else None,
            "text": "Akku unter Min SoC − 5: Ende nach Mindestlaufzeit" if low else None}


def heatpump_budget_allows_start(storage_manager_owns_energy, free_for_limbs_w, grid_start_limit, soc, min_soc):
    """Return true when the PV heat boost may start from the current budget."""
    required_w = abs(_safe_int(grid_start_limit, -3500))
    if required_w <= 0:
        return False
    if _safe_int(free_for_limbs_w, 0) < required_w:
        return False
    value = heatpump_valid_soc(soc)
    minimum = heatpump_valid_soc(min_soc)
    return value is not None and minimum is not None and value >= minimum


def _legacy_heat_primary_budget_binding(storage_budget_contract):
    """Projiziert ausschließlich einen bereits vollständig validierten Primärvertrag."""

    budget = storage_budget_contract if isinstance(storage_budget_contract, dict) else {}
    provenance = (
        budget.get("producer_provenance")
        if isinstance(budget.get("producer_provenance"), dict)
        else {}
    )
    producer_identity = (
        provenance.get("producer_identity")
        if isinstance(provenance.get("producer_identity"), dict)
        else {}
    )
    normalized_identity = (
        budget.get("identity")
        if isinstance(budget.get("identity"), dict)
        else {}
    )
    source_contract_sha256 = None
    try:
        source_contract_sha256 = heat_intent.revision_hash(budget)
    except (TypeError, ValueError):
        pass
    valid = bool(
        budget.get("schema_version") == "storage_primary_budget_contract_v1"
        and budget.get("source") == "wb_pv_budget"
        and budget.get("accepted") is True
        and budget.get("evidence_status") == "VALID"
        and budget.get("revision_status") == "BOUND"
        and provenance.get("valid") is True
        and provenance.get("reason_code")
        == "PRIMARY_PRODUCER_AND_BUDGET_REVISION_BOUND"
        and producer_identity.get("decision_owner") == "storage_manager"
        and producer_identity.get("decision_effect")
        == "flexible_consumer_power_budget"
        and normalized_identity.get("budget_revision")
        == provenance.get("budget_revision")
        and normalized_identity.get("decision_generation")
        == provenance.get("decision_generation")
        and normalized_identity.get("decision_owner")
        == provenance.get("decision_owner")
        and normalized_identity.get("decision_effect")
        == provenance.get("decision_effect")
        and normalized_identity.get("decision_ts")
        == provenance.get("decision_ts")
        and normalized_identity.get("authorized_wallbox_budget_w")
        == provenance.get("authorized_wallbox_budget_w")
        and normalized_identity.get("authorized_heatpump_budget_w")
        == provenance.get("authorized_heatpump_budget_w")
        and normalized_identity.get("authorized_heater_budget_w")
        == provenance.get("authorized_heater_budget_w")
        and normalized_identity.get("binding_status")
        == provenance.get("binding_status")
        and _storage_budget_revision(provenance.get("budget_revision"))
        and _storage_budget_revision(provenance.get("decision_generation"))
        and _storage_budget_revision(source_contract_sha256)
    )
    return {
        "schema_version": "legacy_heat_primary_budget_binding_v1",
        "valid": valid,
        "source_contract_schema": budget.get("schema_version"),
        "source": budget.get("source"),
        "evidence_status": budget.get("evidence_status"),
        "revision_status": budget.get("revision_status"),
        "source_contract_sha256": source_contract_sha256,
        "budget_revision": provenance.get("budget_revision"),
        "producer_identity": copy.deepcopy(producer_identity),
        "decision_generation": provenance.get("decision_generation"),
        "decision_owner": provenance.get("decision_owner"),
        "decision_effect": provenance.get("decision_effect"),
        "decision_ts": provenance.get("decision_ts"),
        "authorized_wallbox_budget_w": provenance.get(
            "authorized_wallbox_budget_w"
        ),
        "authorized_heatpump_budget_w": provenance.get(
            "authorized_heatpump_budget_w"
        ),
        "authorized_heater_budget_w": provenance.get(
            "authorized_heater_budget_w"
        ),
        "binding_status": provenance.get("binding_status"),
    }


def _legacy_heat_primary_budget_binding_valid(binding):
    """Prüft Owner, Effekt, Watt und Generation des projizierten Primärbudgets."""

    if not isinstance(binding, dict):
        return False
    identity = binding.get("producer_identity")
    if not isinstance(identity, dict):
        return False
    if frozenset(identity) != STORAGE_PRIMARY_BUDGET_IDENTITY_KEYS:
        return False
    if identity.get("schema_version") != STORAGE_PRIMARY_BUDGET_IDENTITY_SCHEMA:
        return False
    generation = identity.get("decision_generation")
    generation_material = {
        key: value
        for key, value in identity.items()
        if key != "decision_generation"
    }
    try:
        generation_valid = bool(
            _storage_budget_revision(generation)
            and generation == storage_contract_revision_hash(
                generation_material
            )
        )
    except (TypeError, ValueError):
        generation_valid = False
    binding_status = identity.get("binding_status")
    binding_values = tuple(
        identity.get(key) for key in ("plan_id", "slot_id", "action_id")
    )
    plan_binding_valid = bool(
        (
            binding_status == "bound"
            and all(_storage_budget_revision(value) for value in binding_values)
        )
        or (
            binding_status == STORAGE_PRIMARY_BUDGET_BINDING_NOT_APPLICABLE
            and all(
                value == STORAGE_PRIMARY_BUDGET_BINDING_NOT_APPLICABLE
                for value in binding_values
            )
        )
    )
    return bool(
        binding.get("schema_version")
        == "legacy_heat_primary_budget_binding_v1"
        and binding.get("valid") is True
        and binding.get("source_contract_schema")
        == "storage_primary_budget_contract_v1"
        and binding.get("source") == "wb_pv_budget"
        and binding.get("evidence_status") == "VALID"
        and binding.get("revision_status") == "BOUND"
        and _storage_budget_revision(binding.get("source_contract_sha256"))
        and _storage_budget_revision(binding.get("budget_revision"))
        and generation_valid
        and binding.get("decision_generation") == generation
        and binding.get("decision_owner") == "storage_manager"
        and binding.get("decision_owner") == identity.get("decision_owner")
        and binding.get("decision_effect")
        == "flexible_consumer_power_budget"
        and binding.get("decision_effect") == identity.get("decision_effect")
        and type(binding.get("decision_ts")) is int
        and binding.get("decision_ts") == identity.get("decision_ts")
        and type(binding.get("authorized_wallbox_budget_w")) is int
        and binding.get("authorized_wallbox_budget_w") >= 0
        and binding.get("authorized_wallbox_budget_w")
        == identity.get("authorized_wallbox_budget_w")
        and type(binding.get("authorized_heatpump_budget_w")) is int
        and binding.get("authorized_heatpump_budget_w") >= 0
        and binding.get("authorized_heatpump_budget_w")
        == identity.get("authorized_heatpump_budget_w")
        and type(binding.get("authorized_heater_budget_w")) is int
        and binding.get("authorized_heater_budget_w") >= 0
        and binding.get("authorized_heater_budget_w")
        == identity.get("authorized_heater_budget_w")
        and binding.get("binding_status") == binding_status
        and plan_binding_valid
    )


def build_central_heatpump_start_budget_gate(
    storage_budget_contract,
    projected_heatpump_budget_w,
    required_start_w,
    *,
    demand_class,
    demand_first_seen_ts,
    projected_boost_permission=None,
    now_ts=None,
):
    """Bindet eine positive Wärmekante an die nächste zentrale Zuteilung.

    Die lokale Nachfrage wird zuerst auf der bestehenden Energy-Decision-Fläche
    publiziert. Ein bereits vor dieser Nachfrage erzeugtes Budget darf deshalb
    keinen Start autorisieren. Erst eine danach erzeugte, producer-, revisions-
    und wattgebundene ``authorized_heatpump_budget_w``-Zuteilung öffnet die
    positive Kante. Stop, Normal und Safety benutzen diesen Helfer nicht.
    """

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    budget = storage_budget_contract if isinstance(storage_budget_contract, dict) else {}
    demand = str(demand_class or "none").strip().casefold()
    required_w = (
        int(required_start_w)
        if type(required_start_w) is int and required_start_w > 0
        else 0
    )
    first_seen = _strict_storage_budget_ts(demand_first_seen_ts)
    binding = _legacy_heat_primary_budget_binding(budget)
    authorized_w = binding.get("authorized_heatpump_budget_w")
    decision_ts = binding.get("decision_ts")
    timestamp_s = _strict_storage_budget_ts(budget.get("timestamp_s"))
    max_age_s = budget.get("max_age_s")
    max_age_valid = bool(
        not isinstance(max_age_s, bool)
        and isinstance(max_age_s, (int, float))
        and math.isfinite(float(max_age_s))
        and float(max_age_s) >= 0.0
    )
    fresh = bool(
        timestamp_s is not None
        and max_age_valid
        and timestamp_s <= now_value <= timestamp_s + float(max_age_s)
    )
    followup_revision = bool(
        type(decision_ts) is int
        and first_seen is not None
        and decision_ts >= int(math.ceil(first_seen))
    )
    allocation_exact = bool(
        type(projected_heatpump_budget_w) is int
        and type(authorized_w) is int
        and projected_heatpump_budget_w == authorized_w
    )
    permission_contract_present = type(projected_boost_permission) is bool
    boost_permission_active = (
        bound_central_heatpump_boost_permission(
            budget,
            projected_boost_permission,
            now_ts=now_value,
        )
        if permission_contract_present
        else False
    )
    blockers = []
    if demand in ("", "none"):
        blockers.append("HEATPUMP_POSITIVE_DEMAND_MISSING")
    if required_w <= 0:
        blockers.append("HEATPUMP_START_POWER_INVALID")
    if not _legacy_heat_primary_budget_binding_valid(binding) or not fresh:
        blockers.append("HEATPUMP_CENTRAL_BUDGET_NOT_FRESH_BOUND")
    if first_seen is None or not followup_revision:
        blockers.append("HEATPUMP_BUDGET_PREDATES_DEMAND")
    if permission_contract_present:
        if not boost_permission_active:
            blockers.append("HEATPUMP_BOOST_PERMISSION_INACTIVE")
    # Rückwärtskompatible alte Snapshots können das Bool noch nicht liefern;
    # ihre Wattbindung bleibt trotzdem derselben Prüfung unterworfen.
    # Das boolesche Signal ist ein Aktorvertrag, aber keine Energiequelle.
    # Auch v2 darf eine positive Startkante nur öffnen, wenn derselbe frische
    # Vertrag die vollständige Startleistung exakt an diesen Verbraucher
    # projiziert. Ein alter oder fehlerhafter True-Wert kann damit weder einen
    # 1-W- noch einen 0-W-Start autorisieren.
    if not allocation_exact:
        blockers.append("HEATPUMP_ALLOCATION_PROJECTION_MISMATCH")
    if type(authorized_w) is not int or authorized_w < required_w:
        blockers.append("HEATPUMP_AUTHORIZED_WATTS_INSUFFICIENT")
    blockers = list(dict.fromkeys(blockers))
    return {
        "schema_version": "central_heatpump_start_budget_gate_v1",
        "allowed": not blockers,
        "demand_class": demand or "none",
        "demand_first_seen_ts": first_seen,
        "required_start_w": required_w,
        "authorized_heatpump_budget_w": authorized_w if type(authorized_w) is int else None,
        "projected_heatpump_budget_w": (
            projected_heatpump_budget_w
            if type(projected_heatpump_budget_w) is int
            else None
        ),
        "budget_decision_ts": decision_ts if type(decision_ts) is int else None,
        "followup_revision": followup_revision,
        "heatpump_boost_permission_active": boost_permission_active,
        "action_binding_status": "FOLLOWUP_BUDGET_REVISION_ONLY",
        "blockers": blockers,
        "reason_code": blockers[0] if blockers else "HEATPUMP_CENTRAL_START_BUDGET_AUTHORIZED",
    }


def heatpump_foreign_start_lock(wp, wp_type, wp_data, wp_status, *,
                                own_pause=False, automatic=False, now_ts=None):
    """Eine fremde Sperre bleibt zu; automatische Starts brauchen frische Rücklesung."""
    now_value = time.time() if now_ts is None else _safe_float(now_ts, 0.0)
    if isinstance(wp, ShellyHeatpump) and wp.separate_pause:
        reason = shelly_evu_reason(wp.last_live_pause_state, wp.last_live_pause_ts, now_value)
        if reason == EVU_OFF and wp.pause_owned:
            return ""
        return reason
    elif wp_type == 5 and isinstance(wp, DimplexHeatpump):
        if automatic:
            source_ts = _strict_storage_budget_ts((wp_status or {}).get("source_ts"))
            if (not isinstance(wp_status, dict) or wp_status.get("valid") is not True
                    or source_ts is None or not 0.0 <= now_value - source_ts <= 90.0
                    or _safe_int(wp_data.get("dimplex_sg_value"), -1)
                    not in (wp.SG_NORMAL, wp.SG_GREEN, wp.SG_RED, wp.SG_DARK_GREEN)):
                return "dimplex_sg_readback_unknown_or_stale"
        if (not own_pause and isinstance(wp_status, dict)
                and wp_status.get("valid") is True
                and _safe_int(wp_data.get("dimplex_sg_value"), -1) == DimplexHeatpump.SG_RED):
            return "dimplex_sg_red"
    return ""


def bound_central_heatpump_command_cap_w(
    storage_budget_contract,
    projected_heatpump_budget_w,
    *,
    now_ts=None,
):
    """Liefert ausschließlich eine frisch und exakt gebundene Wärme-Zuteilung.

    Die iDM-Überschussvorgabe darf weder das gesamte Restbudget noch eine
    Messleistung oder eine historische Manager-Zusage als Kommandorahmen
    verwenden. Ein ungültiger, stale oder wattmäßig abweichender Vertrag ist
    deshalb stets ein harter 0-W-Cap.
    """

    budget = (
        storage_budget_contract
        if isinstance(storage_budget_contract, dict)
        else {}
    )
    now_value = time.time() if now_ts is None else _safe_float(now_ts, 0.0)
    timestamp_s = _strict_storage_budget_ts(budget.get("timestamp_s"))
    max_age_s = budget.get("max_age_s")
    max_age_valid = bool(
        not isinstance(max_age_s, bool)
        and isinstance(max_age_s, (int, float))
        and math.isfinite(float(max_age_s))
        and float(max_age_s) >= 0.0
    )
    fresh = bool(
        now_value > 0.0
        and timestamp_s is not None
        and max_age_valid
        and timestamp_s <= now_value <= timestamp_s + float(max_age_s)
    )
    binding = _legacy_heat_primary_budget_binding(budget)
    authorized_w = binding.get("authorized_heatpump_budget_w")
    exact_projection = bool(
        type(projected_heatpump_budget_w) is int
        and type(authorized_w) is int
        and projected_heatpump_budget_w == authorized_w
    )
    if not (
        fresh
        and _legacy_heat_primary_budget_binding_valid(binding)
        and exact_projection
    ):
        return 0
    return max(0, int(authorized_w))


def bound_central_heatpump_boost_permission(
    storage_budget_contract,
    projected_permission,
    *,
    now_ts=None,
):
    """Liest die boolsche Wärmefreigabe nur frisch und revisionsgebunden.

    Die Freigabe ist ein Aktorvertrag, kein wattgenauer Sollwert. Die reale
    Leistungsaufnahme wird weiterhin ausschließlich als Accounting gebunden.
    """

    budget = (
        storage_budget_contract
        if isinstance(storage_budget_contract, dict)
        else {}
    )
    now_value = time.time() if now_ts is None else _safe_float(now_ts, 0.0)
    timestamp_s = _strict_storage_budget_ts(budget.get("timestamp_s"))
    max_age_s = budget.get("max_age_s")
    fresh = bool(
        now_value > 0.0
        and timestamp_s is not None
        and not isinstance(max_age_s, bool)
        and isinstance(max_age_s, (int, float))
        and math.isfinite(float(max_age_s))
        and float(max_age_s) >= 0.0
        and timestamp_s <= now_value <= timestamp_s + float(max_age_s)
    )
    binding = _legacy_heat_primary_budget_binding(budget)
    return bool(
        fresh
        and _legacy_heat_primary_budget_binding_valid(binding)
        and type(projected_permission) is bool
        and projected_permission is True
        and budget.get("heatpump_boost_permission_active") is True
    )


def build_heatpump_positive_signal_window(
    signal_started_ts,
    *,
    compressor_running,
    signal_readback_confirmed=True,
    signal_hold_guard=None,
    clock_sample=None,
    start_reservation_allowed=True,
    start_reservation_max_s=HEATPUMP_SG_READY_START_RESERVATION_MAX_S,
    now_ts=None,
):
    """Trennt die aktortypisierte Startreserve von der Signalhaltezeit."""

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    reservation_max_s = max(
        0.0,
        _safe_float(
            start_reservation_max_s,
            HEATPUMP_SG_READY_START_RESERVATION_MAX_S,
        ),
    )
    started = _strict_storage_budget_ts(signal_started_ts)
    if started is None:
        return {
            "active": False,
            "bookkeeping_active": False,
            "readback_confirmed": False,
            "elapsed_s": 0.0,
            "wall_elapsed_s": 0.0,
            "full_start_reservation_active": False,
            "full_start_reservation_max_s": reservation_max_s,
            "acceptance_late": False,
            "minimum_signal_hold_active": False,
            "normal_release_allowed": True,
            "hold_guard": {},
        }
    wall_elapsed_s = max(0.0, now_value - started)
    current_clock_sample = (
        copy.deepcopy(clock_sample)
        if isinstance(clock_sample, dict)
        else control_time.sample(wall_ts=now_value)
    )
    if isinstance(signal_hold_guard, dict) and signal_hold_guard:
        evaluated_hold_guard = control_time.evaluate_guard(
            signal_hold_guard,
            current_clock_sample,
            minimum_s=HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
        )
    else:
        evaluated_hold_guard = control_time.begin_guard(
            HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
            current_clock_sample,
            minimum_s=HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
            epoch_mode=control_time.EPOCH_MODE_SAME_BOOT_MONOTONIC,
        )
    hold_remaining_s = max(
        0.0,
        _safe_float(
            evaluated_hold_guard.get("remaining_s"),
            HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
        ),
    )
    elapsed_s = max(
        0.0,
        HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S - hold_remaining_s,
    )
    if signal_readback_confirmed is not True:
        # Ein Restart-Checkpoint konserviert ausschließlich Zeit und
        # Demand-Klasse. Ohne frischen positiven Aktor-Readback darf daraus
        # weder eine Haltekante noch ein Refresh oder eine Startreserve
        # entstehen. Eine neue positive Kante benötigt den normalen
        # Demand->Folgebudget-Handshake.
        return {
            "active": False,
            "bookkeeping_active": True,
            "readback_confirmed": False,
            "elapsed_s": elapsed_s,
            "wall_elapsed_s": wall_elapsed_s,
            "full_start_reservation_active": False,
            "full_start_reservation_max_s": reservation_max_s,
            "acceptance_late": False,
            "minimum_signal_hold_active": False,
            "normal_release_allowed": False,
            "hold_guard": copy.deepcopy(evaluated_hold_guard),
        }
    compressor_confirmed = bool(compressor_running)
    full_start_reservation_active = bool(
        start_reservation_allowed is True
        and evaluated_hold_guard.get("fail_closed") is not True
        and evaluated_hold_guard.get("rearmed") is not True
        and not compressor_confirmed
        and elapsed_s < reservation_max_s
    )
    return {
        "active": True,
        "bookkeeping_active": True,
        "readback_confirmed": True,
        "elapsed_s": elapsed_s,
        "wall_elapsed_s": wall_elapsed_s,
        "full_start_reservation_active": full_start_reservation_active,
        "full_start_reservation_max_s": reservation_max_s,
        "acceptance_late": bool(
            not compressor_confirmed
            and not full_start_reservation_active
        ),
        "minimum_signal_hold_active": bool(
            evaluated_hold_guard.get("active") is True
        ),
        "normal_release_allowed": bool(
            evaluated_hold_guard.get("active") is not True
        ),
        "hold_guard": copy.deepcopy(evaluated_hold_guard),
    }


def heatpump_positive_actuator_permission_active(
    signal_window,
    demand_class,
    *,
    safety_stop=False,
):
    """Hält eine bestätigte Aktorfreigabe getrennt vom Watt-Accounting.

    Ein kurzzeitig fehlendes Zuteilungs- oder Messwatt beendet das Modbus-/SG-
    Signal nicht. Während der Mindesthaltezeit überlebt auch eine einzelne
    leere Demand-Projektion; danach braucht es weiterhin fachliche Nachfrage.
    """

    window = signal_window if isinstance(signal_window, dict) else {}
    demand = str(demand_class or "none").strip().casefold()
    return bool(
        safety_stop is not True
        and window.get("active") is True
        and (
            demand not in ("", "none")
            or window.get("minimum_signal_hold_active") is True
        )
    )


def heatpump_positive_actuator_readback(ctx, now_ts=None):
    """Typisiert einen frischen positiven oder nichtpositiven Aktorzustand.

    Bewertet die im aktuellen Zyklus gebundene SG-/SHI-Rückmeldung. Für iDM
    liest ausschließlich der Rücknahmepfad die bestehenden Anforderungsregister
    direkt; der Helfer schreibt nichts. Lokale Sollcaches und
    Restart-Checkpoints sind ausdrücklich keine physische Evidenz.
    """

    source = ctx if isinstance(ctx, dict) else {}
    config = (
        source.get("current_config")
        if isinstance(source.get("current_config"), dict)
        else {}
    )
    wp_obj = source.get("wp")
    wp_type = source.get("wp_type")
    wp_status = (
        source.get("wp_status")
        if isinstance(source.get("wp_status"), dict)
        else {}
    )
    wp_data = (
        source.get("wp_data")
        if isinstance(source.get("wp_data"), dict)
        else {}
    )
    current_ts = time.time() if now_ts is None else _safe_float(now_ts, 0.0)
    max_age_s = max(
        1.0,
        _safe_float(
            config.get("consumer_acceptance_evidence_max_age_s"),
            45.0,
        ),
    )

    def fresh_timestamp(value):
        timestamp = _strict_storage_budget_ts(value)
        return (
            timestamp
            if timestamp is not None
            and current_ts > 0.0
            and 0.0 <= current_ts - timestamp <= max_age_s
            else None
        )

    def result(
        *,
        state_confirmed=False,
        positive=False,
        provider="none",
        timestamp=0.0,
        state=None,
        reason="no_fresh_positive_actuator_readback",
    ):
        confirmed = bool(state_confirmed)
        positive_confirmed = bool(confirmed and positive)
        return {
            "schema_version": "heatpump_positive_actuator_readback_v1",
            "state_confirmed": confirmed,
            "positive_confirmed": positive_confirmed,
            "nonpositive_confirmed": bool(confirmed and not positive),
            "provider": str(provider or "none"),
            "ts": float(timestamp or 0.0),
            "state": copy.deepcopy(state),
            "reason": str(reason),
        }

    if isinstance(wp_obj, ShellyHeatpump):
        sg_configured = wp_obj._relay_configured(wp_obj.sg_ip)
        pause_configured = wp_obj._relay_configured(wp_obj.pause_ip)
        sg_state = getattr(wp_obj, "last_live_sg_state", None)
        pause_state = getattr(wp_obj, "last_live_pause_state", None)
        sg_ts = fresh_timestamp(getattr(wp_obj, "last_live_sg_ts", 0.0))
        pause_ts = fresh_timestamp(
            getattr(wp_obj, "last_live_pause_ts", 0.0)
        )
        state = {"sg": sg_state, "pause": pause_state}
        if not sg_configured or type(sg_state) is not bool or sg_ts is None:
            return result(
                provider="shelly",
                state=state,
                reason="shelly_sg_readback_missing_or_stale",
            )
        if sg_state is False:
            return result(
                state_confirmed=True,
                positive=False,
                provider="shelly",
                timestamp=sg_ts,
                state=state,
                reason="shelly_sg_normal_confirmed",
            )
        if pause_configured:
            if type(pause_state) is not bool or pause_ts is None:
                return result(
                    provider="shelly",
                    state=state,
                    reason="shelly_pause_readback_missing_or_stale",
                )
            if pause_state is False:
                return result(
                    provider="shelly",
                    state=state,
                    reason="shelly_pause_confirmed",
                )
            readback_ts = min(sg_ts, pause_ts)
        else:
            readback_ts = sg_ts
        return result(
            state_confirmed=True,
            positive=True,
            provider="shelly",
            timestamp=readback_ts,
            state=state,
            reason="shelly_positive_sg_confirmed",
        )

    if isinstance(wp_obj, StiebelIsgSgReady):
        # Aktor-Evidenz ist allein der frisch gelesene Eingang 1 (4002) des ISG,
        # nie der lokale Sollwert oder der Eigentumsmerker.
        evidence = wp_obj.actuator_readback_evidence()
        input1 = evidence.get("input1")
        readback_ts = fresh_timestamp(evidence.get("ts"))
        state = {
            "input1": input1,
            "input2": evidence.get("input2"),
            "switch": evidence.get("switch"),
            "operating_state": evidence.get("state"),
        }
        if evidence.get("valid") is not True or type(input1) is not int or readback_ts is None:
            return result(
                provider="stiebel_isg",
                state=state,
                reason="stiebel_sg_readback_missing_or_stale",
            )
        return result(
            state_confirmed=True,
            positive=input1 == 1,
            provider="stiebel_isg",
            timestamp=readback_ts,
            state=state,
            reason=(
                "stiebel_positive_sg_confirmed"
                if input1 == 1
                else "stiebel_sg_normal_confirmed"
            ),
        )

    if type(wp_type) is int and wp_type == 0:
        source_ts = fresh_timestamp(wp_status.get("source_ts"))
        hz_mode = wp_status.get("SHI_HZ_Mode")
        ww_mode = wp_status.get("SHI_WW_Mode")
        hz_setpoint = wp_status.get("HZ_Setpoint")
        ww_setpoint = wp_status.get("WW_Setpoint")
        status_typed = bool(
            wp_status.get("valid") is True
            and wp_status.get("source_fresh") is True
            and source_ts is not None
            and type(hz_mode) is int
            and type(ww_mode) is int
        )
        state = {
            "SHI_HZ_Mode": hz_mode,
            "HZ_Setpoint": hz_setpoint,
            "SHI_WW_Mode": ww_mode,
            "WW_Setpoint": ww_setpoint,
        }
        if not status_typed:
            return result(
                provider="luxtronik",
                state=state,
                reason="luxtronik_shi_readback_missing_or_stale",
            )
        hz_setpoint_valid = bool(
            not isinstance(hz_setpoint, bool)
            and isinstance(hz_setpoint, (int, float))
            and math.isfinite(float(hz_setpoint))
        )
        luxtronik_pause_setpoint_c = max(
            15.0,
            min(
                22.0,
                _safe_float(
                    config.get("luxtronik_pause_setpoint_c"),
                    20.0,
                ),
            ),
        )
        heating_pause = bool(
            hz_mode == 1
            and hz_setpoint_valid
            and abs(
                float(hz_setpoint) - luxtronik_pause_setpoint_c
            ) < 1.0
        )
        positive = bool(
            ww_mode == 1
            or (
                hz_mode == 1
                and hz_setpoint_valid
                and float(hz_setpoint) > 20.0
                and not heating_pause
            )
        )
        if heating_pause and ww_mode == 1:
            return result(
                provider="luxtronik",
                state=state,
                reason="luxtronik_conflicting_pause_and_positive_readback",
            )
        if positive:
            return result(
                state_confirmed=True,
                positive=True,
                provider="luxtronik",
                timestamp=source_ts,
                state=state,
                reason="luxtronik_positive_shi_confirmed",
            )
        if (hz_mode == 0 and ww_mode == 0) or (
            heating_pause and ww_mode == 0
        ):
            return result(
                state_confirmed=True,
                positive=False,
                provider="luxtronik",
                timestamp=source_ts,
                state=state,
                reason=(
                    "luxtronik_pause_confirmed"
                    if heating_pause
                    else "luxtronik_shi_normal_confirmed"
                ),
            )
        return result(
            provider="luxtronik",
            state=state,
            reason="luxtronik_shi_state_not_positive_typed",
        )

    if type(wp_type) is int and wp_type == 5:
        state = wp_data.get("dimplex_sg_readback_state")
        timestamp = fresh_timestamp(wp_data.get("dimplex_sg_readback_ts"))
        confirmed = bool(
            wp_data.get("dimplex_sg_readback_confirmed") is True
            and type(state) is int
            and timestamp is not None
        )
        object_ts = fresh_timestamp(
            getattr(wp_obj, "last_sg_readback_ts", 0.0) if wp_obj else 0.0
        )
        object_state = (
            getattr(wp_obj, "last_sg_readback_state", None)
            if wp_obj
            else None
        )
        if (
            type(object_state) is int
            and object_ts is not None
            and (timestamp is None or object_ts >= timestamp)
        ):
            state = object_state
            timestamp = object_ts
            confirmed = True
        if not confirmed:
            return result(
                provider="dimplex",
                state=state,
                reason="dimplex_sg_readback_missing_or_stale",
            )
        if state in (DimplexHeatpump.SG_GREEN, DimplexHeatpump.SG_DARK_GREEN):
            return result(
                state_confirmed=True,
                positive=True,
                provider="dimplex",
                timestamp=timestamp,
                state=state,
                reason="dimplex_positive_sg_confirmed",
            )
        if state in (DimplexHeatpump.SG_NORMAL, DimplexHeatpump.SG_RED):
            return result(
                state_confirmed=True,
                positive=False,
                provider="dimplex",
                timestamp=timestamp,
                state=state,
                reason=(
                    "dimplex_sg_normal_confirmed"
                    if state == DimplexHeatpump.SG_NORMAL
                    else "dimplex_pause_confirmed"
                ),
            )
        return result(
            provider="dimplex",
            state=state,
            reason="dimplex_sg_state_unknown",
        )

    if isinstance(wp_obj, IDMHeatpump) and source.get("withdrawal_only") is True:
        # Bestehender Anforderungsvertrag: keine neuen Register und kein neuer
        # periodischer Schreibpfad.
        # Nur lesen: Ein Checkpoint allein beweist keinen gesetzten Ausgang.
        from pymodbus.client import ModbusTcpClient
        client = ModbusTcpClient(wp_obj.ip, port=502)
        try:
            if client.connect():
                reply = client.read_holding_registers(address=1710, count=3)
                values = getattr(reply, "registers", [])
                if (not reply.isError() and len(values) == 3
                        and all(type(value) is int and value in (0, 1) for value in values)):
                    return result(state_confirmed=True, positive=any(values),
                        provider="idm", timestamp=current_ts,
                        state={"hz": values[0], "khl": values[1], "ww": values[2]},
                        reason="idm_request_registers_confirmed")
        except Exception:
            logger.debug("iDM: Anforderungs-Readback beim Neustart nicht verfügbar")
        finally:
            client.close()

    # iDM-Sollcaches werden beim Prozessstart initialisiert und sind damit
    # ausdrücklich kein frischer Register-Readback. Der direkte iDM-Lesepfad
    # oben dient ausschließlich der Rücknahme. Eine positive Kante nach Neustart
    # braucht weiterhin einen neuen zentralen Demand->Budget-Handshake.
    return result(
        provider="idm" if type(wp_type) is int and wp_type == 1 else "none",
        reason="positive_actuator_readback_evidence_limit",
    )


def reconcile_heatpump_driver_cache_from_readback(wp_obj, wp_type, readback):
    """Übernimmt ausschließlich einen bestätigten physischen Aktorzustand.

    Dadurch kann ein danach weiterhin verlangtes Positivkommando nicht wegen
    eines veralteten Sollcaches übersprungen werden. Der Helfer schreibt keine
    Hardware und wertet unbestätigte Telemetrie ausdrücklich nicht aus.
    """

    evidence = readback if isinstance(readback, dict) else {}
    if evidence.get("state_confirmed") is not True:
        return False
    state = evidence.get("state")
    if isinstance(wp_obj, ShellyHeatpump) and isinstance(state, dict):
        sg_state = state.get("sg")
        pause_state = state.get("pause")
        if type(sg_state) is bool:
            wp_obj.sg_state = sg_state
        if type(pause_state) is bool:
            wp_obj.pause_state = pause_state
        return type(sg_state) is bool
    if type(wp_type) is int and wp_type == 0 and isinstance(state, dict):
        hz_mode = state.get("SHI_HZ_Mode")
        ww_mode = state.get("SHI_WW_Mode")
        if type(hz_mode) is int:
            wp_obj.curr_ext_hz = hz_mode
            wp_obj.last_sent_hz = (
                hz_mode,
                state.get("HZ_Setpoint") if hz_mode else None,
            )
        if type(ww_mode) is int:
            wp_obj.curr_ext_ww = ww_mode
            wp_obj.last_sent_ww = (
                ww_mode,
                state.get("WW_Setpoint") if ww_mode else None,
            )
        return type(hz_mode) is int and type(ww_mode) is int
    if type(wp_type) is int and wp_type == 5 and type(state) is int:
        wp_obj.curr_sg_state = state
        wp_obj.last_sent_sg_state = state
        return True
    return False


def build_legacy_heat_automation_owner_contract(
    *,
    runtime_enabled,
    auto_mode,
    actuator_write_allowed,
    storage_budget_contract,
    now_ts=None,
):
    """Versiegelt die historische Automatik an ihre reale Budgetquelle."""

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    budget = storage_budget_contract if isinstance(storage_budget_contract, dict) else {}
    budget_schema = str(budget.get("schema_version") or "")
    budget_source = str(budget.get("source") or "")
    budget_binding = _legacy_heat_primary_budget_binding(budget)
    timestamp_s = _strict_storage_budget_ts(budget.get("timestamp_s"))
    max_age_s = _safe_float(budget.get("max_age_s"), -1.0)
    age_s = (
        now_value - timestamp_s
        if timestamp_s is not None
        else None
    )
    fresh = bool(
        timestamp_s is not None
        and max_age_s >= 0.0
        and age_s is not None
        and 0.0 <= age_s <= max_age_s
    )
    budget_digest = None
    try:
        budget_digest = heat_intent.revision_hash(budget)
    except (TypeError, ValueError):
        pass
    valid = bool(
        runtime_enabled is False
        and auto_mode is True
        and actuator_write_allowed is True
        and budget.get("accepted") is True
        and budget_schema == "storage_primary_budget_contract_v1"
        and budget_source == "wb_pv_budget"
        and budget.get("evidence_status") == "VALID"
        and budget.get("revision_status") == "BOUND"
        and budget_binding.get("valid") is True
        and fresh
        and budget_digest
    )
    contract = {
        "schema_version": "legacy_heat_automation_owner_v1",
        "contract_version": 1,
        "valid": valid,
        "owner": "legacy_heat_automation",
        "effect_scope": "automatic_heat_start_pause_stop",
        "runtime_enabled": runtime_enabled if isinstance(runtime_enabled, bool) else None,
        "auto_mode": auto_mode if isinstance(auto_mode, bool) else None,
        "actuator_write_allowed": (
            actuator_write_allowed
            if isinstance(actuator_write_allowed, bool)
            else None
        ),
        "storage_budget_schema": budget_schema or None,
        "storage_budget_source": budget_source or None,
        "storage_budget_accepted": budget.get("accepted") is True,
        "storage_budget_evidence_status": budget.get("evidence_status"),
        "storage_budget_revision_status": budget.get("revision_status"),
        "storage_budget_binding": budget_binding,
        "storage_budget_timestamp_s": timestamp_s,
        "storage_budget_max_age_s": max_age_s if max_age_s >= 0.0 else None,
        "storage_budget_valid_until_ts": (
            timestamp_s + max_age_s
            if timestamp_s is not None and max_age_s >= 0.0
            else None
        ),
        "storage_budget_contract_sha256": budget_digest,
        "evaluated_ts": now_value,
        "reason_code": (
            "LEGACY_HEAT_AUTOMATION_OWNER_BOUND"
            if valid
            else "LEGACY_HEAT_AUTOMATION_OWNER_INCOMPLETE"
        ),
    }
    contract["owner_id"] = heat_intent.revision_hash(contract)
    return contract


def legacy_heat_automation_owner_contract_valid(contract, *, now_ts=None):
    """Prüft den versiegelten Legacy-Owner ohne Typ- oder Frischeimputation."""

    if not isinstance(contract, dict):
        return False
    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    owner_id = contract.get("owner_id")
    material = copy.deepcopy(contract)
    material.pop("owner_id", None)
    try:
        expected_owner_id = heat_intent.revision_hash(material)
    except (TypeError, ValueError):
        return False
    source_pair_valid = bool(
        contract.get("storage_budget_schema")
        == "storage_primary_budget_contract_v1"
        and contract.get("storage_budget_source") == "wb_pv_budget"
    )
    valid_until_ts = _strict_storage_budget_ts(
        contract.get("storage_budget_valid_until_ts")
    )
    timestamp_s = _strict_storage_budget_ts(
        contract.get("storage_budget_timestamp_s")
    )
    max_age_s = contract.get("storage_budget_max_age_s")
    max_age_valid = bool(
        not isinstance(max_age_s, bool)
        and isinstance(max_age_s, (int, float))
        and math.isfinite(float(max_age_s))
        and float(max_age_s) >= 0.0
    )
    return bool(
        contract.get("schema_version") == "legacy_heat_automation_owner_v1"
        and type(contract.get("contract_version")) is int
        and contract.get("contract_version") == 1
        and contract.get("valid") is True
        and contract.get("owner") == "legacy_heat_automation"
        and contract.get("effect_scope")
        == "automatic_heat_start_pause_stop"
        and contract.get("runtime_enabled") is False
        and contract.get("auto_mode") is True
        and contract.get("actuator_write_allowed") is True
        and contract.get("storage_budget_accepted") is True
        and contract.get("storage_budget_evidence_status") == "VALID"
        and contract.get("storage_budget_revision_status") == "BOUND"
        and _legacy_heat_primary_budget_binding_valid(
            contract.get("storage_budget_binding")
        )
        and contract.get("storage_budget_binding", {}).get(
            "source_contract_sha256"
        ) == contract.get("storage_budget_contract_sha256")
        and source_pair_valid
        and timestamp_s is not None
        and max_age_valid
        and valid_until_ts is not None
        and abs(
            valid_until_ts - (timestamp_s + float(max_age_s))
        ) <= 0.001
        and timestamp_s <= now_value <= valid_until_ts
        and isinstance(contract.get("storage_budget_contract_sha256"), str)
        and re.fullmatch(
            r"sha256:[0-9a-f]{64}",
            contract.get("storage_budget_contract_sha256"),
        )
        is not None
        and isinstance(owner_id, str)
        and owner_id == expected_owner_id
    )


def automatic_heat_demand_actuation_allowed(
    demand_class,
    *,
    policy_actuation_allowed,
    ww_timer_owner_contract,
    now_ts=None,
):
    """Trennt den Nutzer-WW-Timer von der noch gesperrten Heat-Policy.

    Der konfigurierte Warmwasser-Zeitplan ist eine konventionelle Nachfrage
    und keine Freigabe der neuen PV-/Preis-Policy. Er darf deshalb bei einem
    frischen, revisionsgebundenen Storage-Budget weiterarbeiten, auch wenn
    ``heat_intent_v1`` noch ausschließlich im Shadow läuft. Alle anderen
    Nachfrageklassen bleiben an den ausführbaren Policy-Vertrag gebunden.
    """

    if demand_class in {"ww_timer_comfort", "ww_timer_eco"}:
        return legacy_heat_automation_owner_contract_valid(
            ww_timer_owner_contract,
            now_ts=now_ts,
        )
    return policy_actuation_allowed is True


def heat_runtime_actuation_contract(
    runtime_enabled,
    *,
    validated_intent=None,
    runtime_validation=None,
    policy_owner=None,
    legacy_owner_contract=None,
    now_ts=None,
):
    """Bindet einen zentralen Wärmeausgang an Intent, Runtime und Owner.

    ``heat_intent_v1`` ist derzeit ausdrücklich ``shadow_only``. Der Vertrag
    macht deshalb keine implizite Feldfreigabe aus einem Policy-Ziel: Erst ein
    späterer, explizit aktivierter Intent samt passender Runtimevalidierung
    kann ``authorized=True`` erreichen. Der getrennte Legacy-Modus wird bei
    ``runtime_enabled=False`` weder bewertet noch verändert.
    """

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    runtime_flag_valid = isinstance(runtime_enabled, bool)
    enabled = runtime_enabled is True
    applicable = bool(enabled or not runtime_flag_valid)
    source = validated_intent if isinstance(validated_intent, dict) else {}
    runtime = runtime_validation if isinstance(runtime_validation, dict) else {}
    owner = str(policy_owner or "").strip()
    intent_id = source.get("intent_id")
    owner_binding_id = (
        heat_intent.revision_hash({
            "intent_id": intent_id,
            "policy_owner": owner,
        })
        if isinstance(intent_id, str) and intent_id and owner
        else None
    )
    base = {
        "schema_version": "heat_runtime_actuation_contract_v1",
        "applicable": applicable,
        "authorized": False,
        "runtime_enabled": enabled,
        "runtime_flag_valid": runtime_flag_valid,
        "intent_id": intent_id if isinstance(intent_id, str) else None,
        "policy_owner": owner or None,
        "owner_binding_id": owner_binding_id,
    }
    if runtime_enabled is False:
        legacy_valid = legacy_heat_automation_owner_contract_valid(
            legacy_owner_contract,
            now_ts=now_value,
        )
        return {
            **base,
            "applicable": True,
            "authorized": legacy_valid,
            "legacy_owner_contract": (
                copy.deepcopy(legacy_owner_contract)
                if isinstance(legacy_owner_contract, dict)
                else None
            ),
            "reason_codes": [
                "LEGACY_HEAT_AUTOMATION_OWNER_BOUND"
                if legacy_valid
                else "LEGACY_HEAT_AUTOMATION_OWNER_INVALID"
            ],
        }
    if not runtime_flag_valid:
        return {
            **base,
            "reason_codes": ["HEAT_RUNTIME_ENABLE_FLAG_INVALID"],
        }

    reasons = []
    intent_validation = heat_intent.validate_heat_intent(source)
    if intent_validation.get("valid") is not True:
        reasons.append("HEAT_INTENT_INVALID")
    if source.get("shadow_only") is not False:
        reasons.append("HEAT_INTENT_SHADOW_ONLY")
    if source.get("commands_allowed") is not True:
        reasons.append("HEAT_INTENT_COMMANDS_NOT_ALLOWED")
    if source.get("executable") is not True:
        reasons.append("HEAT_INTENT_NOT_EXECUTABLE")
    if not isinstance(intent_id, str) or not re.fullmatch(
        r"sha256:[0-9a-f]{64}",
        intent_id,
    ):
        reasons.append("HEAT_INTENT_ID_INVALID")
    if runtime.get("schema_version") != "heat_intent_runtime_validation_v1":
        reasons.append("HEAT_RUNTIME_VALIDATION_SCHEMA_INVALID")
    if runtime.get("validation_valid") is not True:
        reasons.append("HEAT_RUNTIME_VALIDATION_INVALID")
    if runtime.get("binding_valid") is not True:
        reasons.append("HEAT_RUNTIME_BINDING_INVALID")
    if runtime.get("activation_authorized") is not True:
        reasons.append("HEAT_RUNTIME_ACTIVATION_NOT_AUTHORIZED")
    if runtime.get("shadow_only") is not False:
        reasons.append("HEAT_RUNTIME_SHADOW_ONLY")
    if runtime.get("commands_allowed") is not True:
        reasons.append("HEAT_RUNTIME_COMMANDS_NOT_ALLOWED")
    if runtime.get("executable") is not True:
        reasons.append("HEAT_RUNTIME_NOT_EXECUTABLE")
    if runtime.get("intent_id") != intent_id:
        reasons.append("HEAT_RUNTIME_INTENT_ID_MISMATCH")
    if not owner or runtime.get("policy_owner") != owner:
        reasons.append("HEAT_RUNTIME_OWNER_MISMATCH")
    if (
        owner_binding_id is None
        or runtime.get("owner_binding_id") != owner_binding_id
    ):
        reasons.append("HEAT_RUNTIME_OWNER_BINDING_MISMATCH")
    reasons = list(dict.fromkeys(reasons))
    return {
        **base,
        "authorized": not reasons,
        "reason_codes": reasons or ["HEAT_RUNTIME_ACTUATION_AUTHORIZED"],
    }


def automatic_heat_policy_actuation_allowed(runtime_enabled, contract):
    """Jede automatische Wirkung braucht ihren typisierten Ownervertrag."""

    return bool(
        isinstance(contract, dict)
        and isinstance(runtime_enabled, bool)
        and contract.get("applicable") is True
        and contract.get("authorized") is True
    )


def attempt_heatpump_pv_boost_start(
    wp,
    boost_args,
    *,
    now_ts=None,
    retry_not_before_ts=0.0,
    retry_backoff_s=60.0,
    runtime_enabled=False,
    validated_intent=None,
    runtime_validation=None,
    policy_owner=None,
    owner_contract=None,
):
    """Führt ausschließlich einen PV-Boost-Start mit typisiertem Ergebnis aus.

    Der Backoff begrenzt fehlgeschlagene Startversuche. Stop-, Nutzer-Aus- und
    Safety-Pfade rufen diesen Starthelfer bewusst nicht auf und bleiben daher
    jederzeit ausführbar.
    """
    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    runtime_contract = heat_runtime_actuation_contract(
        runtime_enabled,
        validated_intent=validated_intent,
        runtime_validation=runtime_validation,
        policy_owner=policy_owner,
        legacy_owner_contract=owner_contract,
        now_ts=now_value,
    )
    if (
        runtime_contract.get("applicable") is True
        and runtime_contract.get("authorized") is not True
    ):
        return {
            "status": "blocked",
            "pending": False,
            "attempted": False,
            "confirmed": False,
            "failed": False,
            "command_sent": False,
            "readback_confirmed": False,
            "reason": str(
                (runtime_contract.get("reason_codes") or [
                    "heat_runtime_actuation_not_authorized"
                ])[0]
            ),
            "retry_not_before_ts": now_value + max(
                1.0,
                _safe_float(retry_backoff_s, 60.0),
            ),
            "runtime_actuation_contract": runtime_contract,
        }
    retry_at = max(0.0, _safe_float(retry_not_before_ts, 0.0))
    if now_value < retry_at:
        return {
            "status": "backoff",
            "pending": True,
            "attempted": False,
            "confirmed": False,
            "failed": False,
            "command_sent": False,
            "readback_confirmed": False,
            "reason": "retry_backoff_active",
            "retry_not_before_ts": retry_at,
        }

    if wp is None:
        return {
            "status": "failed",
            "pending": False,
            "attempted": False,
            "confirmed": False,
            "failed": True,
            "command_sent": False,
            "readback_confirmed": False,
            "reason": "heatpump_driver_missing",
            "retry_not_before_ts": now_value + max(1.0, _safe_float(retry_backoff_s, 60.0)),
        }

    raw_result = False
    raised_reason = ""
    try:
        raw_result = bool(request_heatpump_boost(wp, *tuple(boost_args), owner="pv"))
    except Exception as exc:
        raised_reason = f"driver_exception:{type(exc).__name__}"

    driver_outcome = getattr(wp, "last_boost_outcome", None)
    if isinstance(driver_outcome, dict):
        attempted = bool(driver_outcome.get("attempted", True))
        command_sent = bool(driver_outcome.get("command_sent", False))
        readback_confirmed = bool(driver_outcome.get("readback_confirmed", False))
        reason = str(driver_outcome.get("reason", "") or raised_reason)
        driver_status = str(driver_outcome.get("status", "") or "failed")
        confirmed = bool(raw_result and driver_status == "confirmed" and readback_confirmed)
    else:
        # Bestehende Nicht-IDM-Treiber liefern True nur nach ihrem bestätigten
        # Treibervertrag. Der neue IDM-Pfad verwendet immer das typisierte Dict.
        attempted = True
        command_sent = bool(raw_result)
        readback_confirmed = bool(raw_result)
        reason = raised_reason or ("legacy_driver_confirmed" if raw_result else "legacy_driver_failed")
        driver_status = "confirmed" if raw_result else "failed"
        confirmed = bool(raw_result)

    if driver_status == "intent_accepted":
        return {"status": "intent_accepted", "pending": True, "attempted": False,
                "confirmed": False, "failed": False, "command_sent": False,
                "readback_confirmed": False, "reason": reason,
                "retry_not_before_ts": 0.0}
    if confirmed:
        return {
            "status": "confirmed",
            "pending": False,
            "attempted": attempted,
            "confirmed": True,
            "failed": False,
            "command_sent": command_sent,
            "readback_confirmed": readback_confirmed,
            "reason": reason,
            "retry_not_before_ts": 0.0,
        }

    return {
        "status": "blocked" if driver_status == "blocked" else "failed",
        "pending": True,
        "attempted": attempted,
        "confirmed": False,
        "failed": True,
        "command_sent": command_sent,
        "readback_confirmed": readback_confirmed,
        "reason": reason or "start_not_confirmed",
        "retry_not_before_ts": now_value + max(1.0, _safe_float(retry_backoff_s, 60.0)),
    }


def wallbox_phase_transition_blocks_heatpump_start(budget_surface, now_ts=None):
    """Blockiere nur neue WP-Starts während einer frischen Wallbox-Umschaltung."""

    data = budget_surface if isinstance(budget_surface, dict) else {}
    nested = data.get("wallbox_phase_transition")
    nested = nested if isinstance(nested, dict) else {}
    active = bool(
        data.get("wallbox_phase_transition_active")
        or nested.get("active")
    )
    reserved_w = max(
        0,
        _safe_int(data.get("wallbox_phase_transition_reserved_w"), 0),
        _safe_int(data.get("wallbox_phase_transition_requested_w_total"), 0),
        _safe_int(nested.get("requested_w", nested.get("reserved_w", 0)), 0),
    )
    expires_ts = _safe_float(
        data.get(
            "wallbox_phase_transition_until_ts",
            nested.get("expires_ts", 0.0),
        ),
        0.0,
    )
    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    return bool(
        active
        and reserved_w > 0
        and (expires_ts <= 0.0 or now_value < expires_ts)
    )


def heatpump_surplus_budget_during_phase_transition(
    free_for_limbs_w,
    wallbox_phase_transition_active,
    *,
    heatpump_running=False,
    heatpump_running_commitment_w=0,
):
    """Sperrt neue Starts, erhält aber eine bereits laufende Wärmepumpenfreigabe."""

    if wallbox_phase_transition_active:
        if heatpump_running:
            return max(
                0,
                _safe_int(heatpump_running_commitment_w, 0),
                _safe_int(free_for_limbs_w, 0),
            )
        return 0
    return max(0, _safe_int(free_for_limbs_w, 0))


def heatpump_takt_start_block(wp_takt_protect, last_stop_ts, restart_block_min, now_ts=None):
    """Return remaining restart-block seconds for a heat-pump boost start."""
    if not wp_takt_protect:
        return 0.0
    last_stop = _safe_float(last_stop_ts, 0.0)
    block_s = max(0.0, _safe_float(restart_block_min, 0.0) * 60.0)
    if last_stop <= 0.0 or block_s <= 0.0:
        return 0.0
    now_s = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    return max(0.0, block_s - max(0.0, now_s - last_stop))

def heatpump_takt_stop_block(wp_takt_protect, last_start_ts, min_runtime_min, now_ts=None, emergency_stop=False):
    """Return remaining minimum-runtime seconds before a non-emergency stop."""
    if emergency_stop or not wp_takt_protect:
        return 0.0
    last_start = _safe_float(last_start_ts, 0.0)
    min_s = max(0.0, _safe_float(min_runtime_min, 0.0) * 60.0)
    if last_start <= 0.0 or min_s <= 0.0:
        return 0.0
    now_s = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    return max(0.0, min_s - max(0.0, now_s - last_start))

def heatpump_ww_price_stop_allowed(
    price_action,
    started_ts,
    *,
    now_ts=None,
    min_runtime_s=None,
):
    """Erlaubt einen rein ökonomischen WW-Stopp erst nach belegter Mindestzeit."""

    if str(price_action or "") != "PAUSE_HIGH_PRICE":
        return False
    started = _safe_float(started_ts, 0.0)
    if started <= 0.0:
        return False
    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    required_s = max(
        float(heat_policy.WW_CYCLE_MIN_RUNTIME_S),
        _safe_float(min_runtime_s, heat_policy.WW_CYCLE_MIN_RUNTIME_S),
    )
    return max(0.0, now_value - started) >= required_s

def heatpump_native_source_timestamp(wp_status):
    """Liefert ausschließlich einen typisierten nativen Messzeitpunkt."""

    status = wp_status if isinstance(wp_status, dict) else {}
    source_ts = status.get("source_ts")
    if (
        isinstance(source_ts, bool)
        or not isinstance(source_ts, (int, float))
        or not math.isfinite(float(source_ts))
        or float(source_ts) <= 0.0
    ):
        return None
    return float(source_ts)


def heatpump_native_source_freshness(source_ts, *, now_ts=None, max_age_s=None):
    """Prüft native Datei-Frische ohne Zukunftszeit zu imputieren."""

    source = heatpump_native_source_timestamp({"source_ts": source_ts})
    now_value = time.time() if now_ts is None else now_ts
    maximum_age_s = (
        HEATPUMP_LIVE_REVALIDATION_MAX_AGE_S
        if max_age_s is None
        else max_age_s
    )
    values_typed = bool(
        source is not None
        and not isinstance(now_value, bool)
        and isinstance(now_value, (int, float))
        and math.isfinite(float(now_value))
        and float(now_value) >= 0.0
        and not isinstance(maximum_age_s, bool)
        and isinstance(maximum_age_s, (int, float))
        and math.isfinite(float(maximum_age_s))
        and float(maximum_age_s) >= 0.0
    )
    if not values_typed:
        return {
            "source_ts": source,
            "source_age_s": None,
            "source_fresh": False,
        }
    source_age_s = float(now_value) - float(source)
    return {
        "source_ts": float(source),
        "source_age_s": source_age_s,
        "source_fresh": bool(
            0.0 <= source_age_s <= float(maximum_age_s)
        ),
    }


def heatpump_power_observation(wp_data, wp_status=None):
    """Bindet WP-Leistung an frische, gültige native Messdaten.

    Ein fehlender, ungültiger oder veralteter Quellstatus darf insbesondere
    nicht als gemessene 0 W erscheinen. Rund 150 W bleiben bei gültiger
    Evidenz als Pumpenvorlauf sichtbar; erst ab 500 W gilt die Aufnahme als
    Verdichterannahme.
    """

    data = wp_data if isinstance(wp_data, dict) else {}
    status = wp_status if isinstance(wp_status, dict) else {}
    source_ts = heatpump_native_source_timestamp(status)
    source_valid = bool(
        status.get("valid") is True
        and status.get("source_fresh") is True
        and source_ts is not None
    )
    raw_power_w = data.get("Leistung_Verdichter_W")
    power_typed = bool(
        not isinstance(raw_power_w, bool)
        and isinstance(raw_power_w, (int, float))
        and math.isfinite(float(raw_power_w))
        and float(raw_power_w) >= 0.0
    )
    if not source_valid or not power_typed:
        return None, False, False
    observed_wp_power_w = int(float(raw_power_w))
    return observed_wp_power_w, True, observed_wp_power_w >= 500


def _luxtronik_pv_number(value):
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def luxtronik_pv_boost_active(*, measured, boost_latched, season_hz, season_ww,
                              thermal_hz, thermal_ww):
    """Entscheidet die PV-Boost-Anforderung.

    Ein ausgespielter Auftrag hält den Boost (Latch). Im Messwertbetrieb wird in
    der Saison ohne thermischen Startbedarf angefordert: Die Sollwerte stehen wie
    eine SG-Ready-Freigabe, sobald der Storage Manager die PV-Deckung bestätigt;
    die Anlage startet nach eigener Hysterese, die Startreservierung ist auf
    höchstens 60 Sekunden ab Versand befristet. Im reservierten Betrieb bindet die Reservierung
    die volle Leistung für die ganze Laufzeit, deshalb bleibt dort der thermische
    Bedarf nach Anlagenhysterese der Auslöser.
    """

    if boost_latched:
        return True
    if measured:
        return bool(season_hz or season_ww)
    return bool(thermal_hz or thermal_ww)


def read_wallbox_grid_hold(now_s, path="/var/www/html/ramdisk/wallbox_native.json", config=None):
    """Prüft Erzeugerzeit am Lesen; danach bindet die Frische an diesen Bedarf."""
    result = {"active": False, "sample_ts": None, "eligible": None,
              "reason": "wallbox_grid_evidence_missing", "ended_owners": []}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            native = json.load(handle)
        cfg = heatpump_pv_config(config or {})
        band = 200.0  # Standby-Leistung, unabhängig von der Netzbezugstoleranz.
        counter = native.get("wb_deficit_counter") or {}
        stamp = _luxtronik_pv_number(counter.get("sample_ts"))
        owner = counter.get("owner_wb_id")
        stage = str(counter.get("stage") or "")
        pending = stage in ("phase_down_pending", "stop_pending")
        details = [d for d in native.get("wb_details", []) if isinstance(d, dict)]
        try:
            from Installer.data_models import wallbox_slot_measurement
        except ModuleNotFoundError:
            from data_models import wallbox_slot_measurement
        measurements = {}
        for detail in details:
            cid = detail.get("id")
            if type(cid) is not int:
                continue
            kind = (config or {}).get("wb_native_type" if cid == 1 else "wb_native_type2")
            measurements[cid] = wallbox_slot_measurement(detail, now_s, kind=kind, cfg=config)
        def fresh_detail(detail):
            sample = _luxtronik_pv_number(detail.get("driver_status_last_sample_ts"))
            return bool(sample is not None and 0 <= now_s - sample <= 10.0
                        and detail.get("driver_status_valid") is True
                        and not any(detail.get(k) is True for k in (
                            "driver_status_stale", "driver_status_degraded", "driver_status_glitch")))
        # Auch wenn das Netzkonto nach dem Stop schon verschwunden ist, enthält
        # die Statusdatei noch den frischen physischen Abschluss je Ladepunkt.
        for detail in details:
            measurement = measurements.get(detail.get("id")) or {}
            power = (measurement.get("values") or {}).get("power_w")
            transition = bool((detail.get("phase_transition_reservation") or {}).get("active") is True
                or any(detail.get(key) is True for key in (
                    "cp_interrupt_isactive", "phase_switch_in_progress", "phase_switching", "phase_change_active"))
                or detail.get("phase_transition_active") is True
                or detail.get("openwb_pro_session_phase_wait_active") is True
                or detail.get("id") == owner and stage == "phase_down_pending")
            stopped = bool(detail.get("plug") is False or (
                detail.get("charging") is False and detail.get("charge_truth") == "not_charging"
                and measurement.get("freshness") == "fresh" and power is not None and power <= band and not transition))
            if fresh_detail(detail) and stopped:
                result["ended_owners"].append({"owner_wb_id": detail.get("id"),
                    "sample_ts": detail.get("driver_status_last_sample_ts")})
        # Der WP-Nachlauf zählt ab der Lesung (wie vor dem Messbeleg); die Gültigkeit
        # der Wallbox-Evidenz hängt allein am Messbeleg (fresh_measurement).
        result["sample_ts"] = now_s
        selected = [d for d in details if d.get("id") == owner]
        if len(selected) != 1 or stamp is None or not 0 <= now_s - stamp <= 10.0:
            return result
        detail = selected[0]
        measurement = measurements.get(owner) or {}
        power = (measurement.get("values") or {}).get("power_w")
        fresh_measurement = measurement.get("valid") is True and measurement.get("freshness") == "fresh"
        excluded = counter.get("excluded_reasons") or {}
        eligible = bool(counter.get("schema_version") == "wallbox_deficit_counter_display_v1"
            and counter.get("valid") is True and counter.get("binding_ready") is True
            and owner in (counter.get("candidate_ids") or [])
            and not excluded.get(str(owner)) and not excluded.get(owner)
            and stage in ("three_phase_min_watch", "one_phase_min_watch", "phase_down_pending", "stop_pending"))
        # Eine kurze fehlende Bindung ist noch kein frischer Ausschluss.
        explicit_exclusion = bool(excluded.get(str(owner)) or excluded.get(owner)
            or stage in ("three_phase_current", "one_phase_current"))
        active = bool(eligible and fresh_measurement and fresh_detail(detail)
            and not any(item["owner_wb_id"] == owner for item in result["ended_owners"]) and (
            pending or counter.get("component") == "grid" and counter.get("accumulating") is True
            and power is not None and power > band))
        onset_ready = bool(eligible and fresh_measurement and fresh_detail(detail) and power is not None and power > band
            and not any(item["owner_wb_id"] == owner for item in result["ended_owners"]))
        result.update(active=active, onset_ready=onset_ready, owner_wb_id=owner, stage=stage, power_w=power,
            source_sample_ts=measurement.get("sample_ts"), counter_sample_ts=stamp, used_wh=_luxtronik_pv_number(counter.get("used_wh")),
            deficit_w=_luxtronik_pv_number(counter.get("deficit_w")),
            eligible=False if explicit_exclusion else True if eligible else None,
            reason="Wallbox im Netzhalt" if active else "wallbox_not_in_grid_hold")
        return result
    except (OSError, ValueError, TypeError, AttributeError):
        return result


def luxtronik_pv_contract_cycle(ctx, previous, *, clock_sample):
    """Kanalbedarf und Rückmeldung; die Quellen- und Laufzeitbindung besitzt Storage."""
    ctx = ctx if isinstance(ctx, dict) else {}
    state = copy.deepcopy(previous) if isinstance(previous, dict) else {}
    config = ctx.get("current_config") or {}
    cfg = heatpump_pv_config(config)
    now_s = clock_sample["wall_ts"]
    status = ctx.get("wp_status") or {}
    data = ctx.get("wp_data") or {}
    sample_ts = _luxtronik_pv_number(status.get("source_ts"))
    fresh = bool(status.get("valid") is True and status.get("source_fresh") is True
                 and sample_ts is not None and 0 <= now_s - sample_ts <= 45)
    observation = {
        "sample_ts": sample_ts, "fresh": fresh,
        "compressor_running": (bool(ctx.get("wp_compressor_running_now"))
                               if fresh and ctx.get("wp_compressor_observation_valid") else None),
        "power_w": heatpump_power_observation(data, status)[0] if fresh else None,
        "ww_running": bool(fresh and ctx.get("wp_compressor_observation_valid")
            and ctx.get("wp_compressor_running_now")
            and _safe_int(data.get("Betriebsart", status.get("Betriebsart")), -1) == 1
            and not luxtronik_ww_runtime_state(status, data).get("other_domain_evidence")),
        "hz_mode": status.get("SHI_HZ_Mode_Raw") if "SHI_Source_valid" in status else status.get("SHI_HZ_Mode"),
        "hz_target_c": _luxtronik_pv_number(status.get("HZ_Setpoint_Raw") if "SHI_Source_valid" in status else status.get("HZ_Setpoint")),
        "ww_mode": status.get("SHI_WW_Mode_Raw") if "SHI_Source_valid" in status else status.get("SHI_WW_Mode"),
        "ww_target_c": _luxtronik_pv_number(status.get("WW_Setpoint_Raw") if "SHI_Source_valid" in status else status.get("WW_Setpoint")),
    }
    comfort_target = _luxtronik_pv_number(ctx.get("ww_timer_target_c"))
    comfort = {"active": bool(ctx.get("WW_TIMER_ENABLE") and comfort_target is not None),
               "target_c": comfort_target}
    if ctx.get("manual_ww_active"):
        comfort = {"active": True, "target_c": _luxtronik_pv_number(ctx.get("manual_ww_target_c"))}
    command = state.get("command") if isinstance(state.get("command"), dict) else {}
    controller = ctx.get("heatpump_channel_controller")
    if isinstance(controller, LuxtronikChannelController):
        command = controller.pv_command(command)
        was_withdrawal_confirmed = command.get("withdrawal_confirmed") is True
        command_channels = command.get("channels") or {}
        command_outstanding = bool((command.get("issued_ts") or command.get("prepared_ts"))
                                   and command.get("withdrawal_confirmed") is not True)
        newer_readback, withdrawals = False, []
    else:
        if (not (command.get("issued_ts") or command.get("prepared_ts")) and fresh
                and ctx.get("heatpump_positive_signal_demand_class") == "pv_surplus"
                and 0 < float(ctx.get("heatpump_positive_signal_started_ts") or 0) <= now_s):
            adopted = {}
            for name, expected in (("hz", ctx.get("CONF_HZ")),
                                   ("ww", ctx.get("CONF_WWS") if ctx.get("at_mittel", 0) > ctx.get("HEIZGRENZE_TEMP", 0) else ctx.get("CONF_WWW"))):
                target = observation[name + "_target_c"]
                normal_ww = name == "ww" and comfort["active"] and comfort["target_c"] is not None and target is not None and target <= comfort["target_c"]
                if (type(observation[name + "_mode"]) is int and observation[name + "_mode"] == 1
                        and target is not None and _luxtronik_pv_number(expected) is not None
                        and abs(target - float(expected)) <= 0.1 and not normal_ww):
                    adopted[name] = {"active": True, "target_c": target}
            if adopted:
                state.setdefault("request_id", uuid.uuid4().hex)
                state.setdefault("revision", 0)
                command = {"request_id": state["request_id"], "revision": state["revision"],
                           "issued_ts": float(ctx["heatpump_positive_signal_started_ts"]),
                           "confirmed": False, "withdrawal_confirmed": False,
                           "channels": adopted, "legacy_adopted": True}
        was_withdrawal_confirmed = command.get("withdrawal_confirmed") is True
        command_channels = command.get("channels") or {}
        # Eine fremde WW-Freigabe bestätigt niemals einen HZ-Auftrag. Auch ein
        # Entzug wird pro zuvor besessenem Kanal gegen dessen Normalziel bestätigt.
        confirmations, withdrawals = [], []
        for channel in ("hz", "ww"):
            owned = command_channels.get(channel) or {}
            if not owned.get("active"):
                continue
            mode = observation[channel + "_mode"]
            target = observation[channel + "_target_c"]
            wanted = _luxtronik_pv_number(owned.get("target_c"))
            typed = type(mode) is int and mode in (0, 1) and target is not None
            confirmations.append(bool(typed and mode == 1 and wanted is not None
                                      and abs(target - wanted) <= 0.1))
            normal_ww = bool(channel == "ww" and comfort["active"] and typed
                             and mode == 1 and comfort["target_c"] is not None
                             and target <= comfort["target_c"] + 0.1)
            withdrawals.append(bool(typed and (mode == 0 or normal_ww)))
        newer_readback = bool(fresh and sample_ts > float(command.get("issued_ts") or command.get("prepared_ts") or 0))
        # Ein Schreib-ACK ist noch keine bestätigte Übernahme durch die WP.
        # Der erste frische Datensatz kann weiterhin den vorherigen Normalwert
        # enthalten. Das ist ohne vorherige Übernahme kein externer Entzug.
        readback_confirmed = bool(newer_readback and confirmations and all(confirmations))
        command["readback_confirmed"] = bool(command.get("readback_confirmed") is True
                                              or command.get("confirmed") is True
                                              or readback_confirmed)
        command["confirmed"] = readback_confirmed
        command["withdrawal_confirmed"] = bool(
            newer_readback and withdrawals and all(withdrawals)
            and (command["readback_confirmed"] or command.get("withdrawal_requested") is True))
        command_outstanding = bool((command.get("issued_ts") or command.get("prepared_ts")) and not command["withdrawal_confirmed"])
    budget = ctx.get("wb_budget_data") if isinstance(ctx.get("wb_budget_data"), dict) else {}
    source, projection = select_storage_primary_budget(budget, now_ts=now_s)
    grant = budget.get("heatpump_pv_contract")
    grant = grant if isinstance(grant, dict) else {}
    grant_ts = _luxtronik_pv_number(grant.get("sample_ts"))
    source_valid = bool(projection is not None and source.get("accepted") is True
                        and grant.get("schema") == "heatpump_pv_contract_v1"
                        and grant_ts is not None and 0 <= now_s - grant_ts <= 45)
    # Nach einem Neustart kann der private Schreibintent älter sein als
    # der bereits bestätigte Abschluss bei Storage. Nur denselben Auftrag
    # bei frischem Normalzustand und ruhendem Verdichter abschließen.
    grant_state = grant.get("state") if isinstance(grant.get("state"), dict) else {}
    closed_command = grant_state.get("closed_command")
    closed_command = closed_command if isinstance(closed_command, dict) else {}
    closed_in_storage = bool(
        source_valid and grant.get("valid") is True
        and grant.get("request_id") == command.get("request_id")
        and grant.get("revision") == command.get("revision")
        and grant.get("signal_withdrawn") is True and grant.get("cycle_owned") is False
        and (command.get("issued_ts") or command.get("prepared_ts"))
        and closed_command.get("request_id") == command.get("request_id")
        and closed_command.get("revision") == command.get("revision")
        and closed_command.get("issued_ts") == (command.get("issued_ts") or command.get("prepared_ts"))
        and newer_readback and withdrawals and all(withdrawals)
        and observation.get("compressor_running") is False)
    if closed_in_storage:
        command["withdrawal_confirmed"] = True
        command_outstanding = False
    control_identity = command if command_outstanding else state
    fresh_control = bool(source_valid and (grant.get("valid") is True
                         or (cfg.get("control_mode") == "measured"
                             and grant.get("measurement_gap_control_valid") is True
                             and command_outstanding))
                         and grant.get("request_id") == control_identity.get("request_id")
                         and grant.get("revision") == control_identity.get("revision"))
    control_clock = state.get("control_clock") or {}
    control_data_invalid = False
    control_source_expired = False
    if fresh_control:
        state["control_clock"] = copy.deepcopy(clock_sample)
    elif command_outstanding:
        if not control_clock:
            state["control_clock"] = copy.deepcopy(clock_sample)
        else:
            old_mono = _luxtronik_pv_number(control_clock.get("monotonic_ts"))
            elapsed = clock_sample["monotonic_ts"] - old_mono if old_mono is not None else -1
            old_wall = _luxtronik_pv_number(control_clock.get("wall_ts"))
            control_data_invalid = bool(not clock_sample.get("valid") or elapsed < 0
                                        or control_clock.get("boot_id") != clock_sample.get("boot_id")
                                        or old_wall is None
                                        or abs(now_s - old_wall - elapsed) > 5.0)
            control_source_expired = elapsed >= 45.0
    # Nur der Verlust der Zusage darf den eigenen Resthalt erhalten. Fremde
    # Identitäten, beschädigte Budgets und Uhrwidersprüche bleiben Schutzfälle.
    grant_episode_bound = bool(command_outstanding
        and grant_state.get("request_id") == command.get("request_id")
        and type(grant_state.get("revision")) is int
        and grant_state.get("revision") == command.get("revision"))
    producer_budget_gap = bool(control_source_expired and command_outstanding
        and not control_data_invalid and not state.get("intent_quarantined")
        and ((source_valid and grant.get("valid") is False
              and not grant.get("request_id") and grant_episode_bound
              and "demand_invalid_or_stale" in (grant.get("blockers") or []))
             or (not source_valid
                 and (source.get("reason_code") in ("PRIMARY_STALE", "PRIMARY_FILE_STALE")
                      and _storage_primary_budget_provenance_contract(budget).get("valid") is True
                      and (not grant.get("request_id") and grant_episode_bound
                           or grant.get("request_id") == command.get("request_id")
                           and type(grant.get("revision")) is int
                           and grant.get("revision") == command.get("revision"))
                      or not budget and (ctx.get("storage_primary_budget_diagnostic") or {}).get("status") != "read_error"))))
    old_channels = state.get("channels") or {}
    outside = _luxtronik_pv_number(ctx.get("at_mittel"))
    heating_limit = _luxtronik_pv_number(ctx.get("HEIZGRENZE_TEMP"))
    summer = bool(outside is not None and heating_limit is not None and outside > heating_limit)
    hz_target = _luxtronik_pv_number(ctx.get("CONF_HZ"))
    ww_target = _luxtronik_pv_number(ctx.get("CONF_WWS") if summer else ctx.get("CONF_WWW"))
    hz_actual = next((_luxtronik_pv_number(data.get(key)) for key in
                      ("Ruecklauf_Ist", "Rücklauf", "Rücklauf-Ist")
                      if _luxtronik_pv_number(data.get(key)) is not None), None)
    ww_actual = next((_luxtronik_pv_number(data.get(key)) for key in
                      ("Warmwasser_Ist", "Warmwasser-Ist")
                      if _luxtronik_pv_number(data.get(key)) is not None), None)
    # Nur im unbeeinflussten HZ-Modus ist der normale Rücklaufsollwert eine
    # brauchbare Untergrenze. Ein bereits angehobener Sollwert lernt sich nicht ein.
    normal_hz = next((_luxtronik_pv_number(data.get(key)) for key in
                      ("Ruecklauf_Soll", "Rückl.-Soll", "Rücklauf-Soll")
                      if _luxtronik_pv_number(data.get(key)) is not None), None)
    if fresh and observation["hz_mode"] == 0 and normal_hz is not None:
        state["normal_hz_target_c"] = normal_hz
    baseline = _luxtronik_pv_number(state.get("normal_hz_target_c"))
    if hz_target is not None and baseline is not None:
        hz_target = max(hz_target, baseline)
    # Fehlende oder ungültige E3DC-Livedaten nehmen einen laufenden PV-Auftrag
    # erst nach derselben Toleranz wie die Speicherzusage zurück. Eine
    # unbekannte Lückendauer zählt als abgelaufen; neue Starts warten immer.
    e3dc_gap = ctx.get("e3dc_live_gap") if isinstance(ctx.get("e3dc_live_gap"), dict) else {}
    e3dc_missing = not ctx.get("e3dc_valid")
    e3dc_gap_s = _luxtronik_pv_number(e3dc_gap.get("elapsed_s")) if e3dc_gap.get("valid") is False else None
    e3dc_expired = bool(e3dc_missing and (e3dc_gap_s is None or e3dc_gap_s >= E3DC_GAP_AUTO_TOLERANCE_S))
    protection = ""
    if ctx.get("AUTO_MODE") != 1 or "manual_user_off" in (ctx.get("heatpump_positive_output_block_reasons") or []):
        protection = "user_off"
    elif "manual_source_temperature_stop" in (ctx.get("heatpump_positive_output_block_reasons") or []):
        protection = "heat_source_limit"
    elif control_data_invalid or state.get("intent_quarantined"):
        protection = "invalid_control_data"
    elif (fresh and not e3dc_expired and not ctx.get("heatpump_emergency_veto")
          and ctx.get("budget_is_fresh")
          and ctx.get("storage_state_name") == "ep_reserve_discharge_hold"):
        # Ein frischer Reservebeleg gilt auch ohne gebundenen PV-Teilgrant.
        # Ungültige WP-/E3DC-Daten haben Vorrang; Nutzerbefehle bleiben frei.
        protection = "emergency_reserve"
    elif not fresh or e3dc_expired or control_data_invalid or control_source_expired or state.get("intent_quarantined"):
        protection = "invalid_control_data"
    elif getattr(ctx.get("heat_policy_decision"), "owner", "") == "hardware_protection":
        protection = "hardware_fault"
    elif getattr(ctx.get("heat_policy_decision"), "owner", "") == "source_protection":
        protection = "heat_source_limit"
    storage_protection = (grant.get("protection_reason")
                          if source_valid and (grant.get("request_id") == control_identity.get("request_id")
                          and grant.get("revision") == control_identity.get("revision")
                          or producer_budget_gap and grant_episode_bound)
                          and grant.get("protection_reason") in HARD_PROTECTIONS else "")
    # Die Quelle bleibt im Speicher gesperrt. Nur ihre PV-Kanalrücknahme
    # wartet bei reinem Netzanteil auf die belegte Wallbox-Abschaltung.
    if (storage_protection == "bridge_source_disabled"
            and (grant.get("grid_withdrawal_deferred") is True
                 or grant.get("hold_required") is True and not grant.get("withdrawal_required"))):
        storage_protection = ""
    output_protection = (storage_protection if producer_budget_gap and storage_protection
                         else protection or storage_protection)
    # Begründet allein die abgelaufene E3DC-Lücke den Schutz, gilt er nur für
    # den PV-Auftrag; andere Kanäle behalten die Toleranz ihres Besitzers.
    protection_scope = ("e3dc_live_gap" if protection == "invalid_control_data" and fresh
                        and not control_data_invalid and not control_source_expired
                        and not state.get("intent_quarantined") and not storage_protection else "")
    if (protection == "invalid_control_data" and producer_budget_gap
            and not e3dc_expired and not storage_protection):
        protection_scope = "producer_budget_gap"
    if (protection == "invalid_control_data" and not fresh and not e3dc_expired
            and not control_data_invalid and not state.get("intent_quarantined")
            and not storage_protection and not producer_budget_gap):
        protection_scope = "luxtronik_observation_gap"
    competing_owner = bool(ctx.get("manual_ww_active") or ctx.get("price_boost_active")
                           or ctx.get("price_heatpump_start_requested")
                           or ctx.get("predump_heatpump_active")
                           or (ctx.get("manual_boost_command") or {}).get("valid"))
    ordinary_pause = bool(ctx.get("pre_pause_active") or ctx.get("pv_pause_active")
                          or ctx.get("price_action") in ("PAUSE", "PAUSE_HIGH_PRICE"))
    grid_counted = _luxtronik_pv_number(grant.get("grid_counted_w")) if fresh_control else None
    if ordinary_pause and command_outstanding and grid_counted is not None and grid_counted > 0:
        state["pause_grid_stop_request"] = command.get("request_id")
    pause_grid_stop = bool(command_outstanding and command.get("request_id")
        and state.get("pause_grid_stop_request") == command.get("request_id"))
    pv_effect = bool(isinstance(controller, LuxtronikChannelController) and any(
        ch.get("owner") == "pv" and ch.get("possible_effect")
        for ch in controller.checkpoint["channels"].values()))
    pause_waits = bool(ordinary_pause and cfg.get("control_mode") == "measured"
        and command_outstanding and pv_effect and not pause_grid_stop
        and not competing_owner and not output_protection
        and not ctx.get("source_recovery_pause_eligible"))
    pending_pause = bool(not pause_waits and (ctx.get("pre_pause_active") or ctx.get("pv_pause_active")
                         or ctx.get("price_action") in ("PAUSE", "PAUSE_HIGH_PRICE")
                         or ctx.get("source_recovery_pause_eligible")))
    # Der Luxtronik-PV-Pfad erhält seine Freigabe ausschließlich aus der
    # identitätsgebundenen Speicherzusage unten. Ein Preis-Shadow-Gate darf
    # diese bestehende Freigabe weder ersetzen noch zusätzlich sperren.
    pv_day_blocked = bool(isinstance(controller, LuxtronikChannelController)
                          and controller.checkpoint.get("pv_day_protection", {}).get("blocked"))
    allowed = bool(not protection and not competing_owner and not pending_pause
                   and not pv_day_blocked
                   and isinstance(ctx.get("wp"), SafeLuxtronik))
    def thermal(channel, actual, target, hysteresis):
        if actual is None or target is None:
            return False
        threshold = target if (old_channels.get(channel) or {}).get("active") else target - hysteresis
        return actual < threshold
    # Die Hysterese ist die der Anlage (wp_pv_hz_hysteresis_k / wp_pv_ww_hysteresis_k):
    # Sie bestimmt nur, ab wann Bedarf gemeldet wird; den Verdichterstart entscheidet
    # die Wärmepumpe mit stehendem Sollwert selbst.
    hz_hysteresis_k = _luxtronik_pv_number(cfg.get("hz_hysteresis_k"))
    ww_hysteresis_k = _luxtronik_pv_number(cfg.get("ww_hysteresis_k"))
    hz_hysteresis_k = 3.5 if hz_hysteresis_k is None else hz_hysteresis_k
    ww_hysteresis_k = 8.0 if ww_hysteresis_k is None else ww_hysteresis_k
    # Der PV-Boost ist ein Latch wie eine
    # SG-Ready-Freigabe. Die Saison bestimmt die Kanäle (Winter: Heizung und
    # Warmwasser, Sommer: Warmwasser, sofern der Komfort-Timer das Ziel nicht
    # ohnehin hält). Ein ausgespielter Auftrag hält alle Saisonkanäle, bis der
    # Storage Manager ihn zurücknimmt (PV-Deckung fehlt länger als
    # wp_pv_boost_release_s oder Schutz). Die Luxtronik regelt intern.
    # Beispiel: Im Sommer liegt das Warmwasser über dem Timer-Sollwert, aber
    # unter dem PV-Sollwert. Im Messwertbetrieb wird der Boost in der Saison ohne thermischen
    # Startbedarf angefordert – die PV-Deckung entscheidet im Storage Manager,
    # den Verdichterstart die Anlage; die Startreservierung ist befristet. Der
    # reservierte Betrieb behält den thermischen Auslöser nach Anlagenhysterese.
    live = ctx.get("e3dc") if ctx.get("e3dc_valid") and isinstance(ctx.get("e3dc"), dict) else {}
    takeover = heatpump_ww_pv_takeover(observation,
        dict(fresh=bool(live), balance_fresh=bool(live), sample_ts=live.get("_ts"),
             balance_grid_w=live.get("grid"), balance_battery_w=live.get("bat")), now_s=now_s)
    ww_takeover = bool(cfg.get("control_mode") == "measured" and takeover["eligible"]
        and not command_outstanding and allowed)
    season_hz = bool(not ww_takeover and allowed and not summer and outside is not None
                     and heating_limit is not None and baseline is not None)
    season_ww = bool(allowed and not (comfort["active"] and comfort["target_c"] is not None
                                      and ww_target is not None and comfort["target_c"] >= ww_target))
    thermal_hz = bool(season_hz and thermal("hz", hz_actual, hz_target, hz_hysteresis_k))
    thermal_ww = bool(season_ww and thermal("ww", ww_actual, ww_target, ww_hysteresis_k))
    boost_latched = bool(command_outstanding
                         and any((value or {}).get("active") for value in command_channels.values()))
    measured_boost = bool(cfg.get("control_mode") == "measured")
    boost_active = luxtronik_pv_boost_active(
        measured=measured_boost, boost_latched=boost_latched,
        season_hz=bool(season_hz and hz_actual is not None and hz_target is not None and hz_actual < hz_target),
        season_ww=bool(season_ww and ww_actual is not None and ww_target is not None and ww_actual < ww_target),
        thermal_hz=thermal_hz, thermal_ww=thermal_ww)
    channels = {
        "hz": {"active": bool(season_hz and boost_active), "target_c": hz_target},
        "ww": {"active": bool(season_ww and boost_active), "target_c": ww_target},
    }
    command_ww_target = _luxtronik_pv_number((command_channels.get("ww") or {}).get("target_c"))
    timer_takeover = bool(command_outstanding and comfort["active"]
        and comfort["target_c"] is not None
        and (command_channels.get("ww") or {}).get("active")
        and command_ww_target is not None and comfort["target_c"] >= command_ww_target)
    if command_outstanding and allowed and command_channels:
        # Saison und Ziele sind an den laufenden Auftrag gebunden. Änderungen
        # gelten ab dem nächsten Auftrag; Pendeln um die Heizgrenze entzieht
        # weder einen PV-gedeckten Verdichterlauf noch das Sollwertangebot.
        channels = {name: copy.deepcopy(command_channels.get(name) or
                    {"active": False, "target_c": channels[name]["target_c"]})
                    for name in ("hz", "ww")}
        if timer_takeover:
            channels["ww"]["active"] = False
    thermal_requested = any(channel["active"] for channel in channels.values())
    requested = thermal_requested
    if (command.get("withdrawal_confirmed") and not was_withdrawal_confirmed
            and not command.get("withdrawal_requested") and not closed_in_storage
            and not measured_boost):
        # Ein externer Entzug ist kein Anlass, denselben Auftrag automatisch
        # erneut zu senden. Erst eine neue Bedarfskante darf wieder qualifizieren.
        # Im Messwertbetrieb steht die Anforderung wie ein SG-Ready-Signal;
        # die neue Kante ist die PV-Requalifikation (Storage Manager, Sperrzeiten
        # wp_pv_start_wait_s / Wiedereinschaltsperre), kein thermischer Reset.
        state["await_thermal_reset"] = True
    if not thermal_requested or measured_boost:
        state["await_thermal_reset"] = False
    if state.get("await_thermal_reset"):
        requested = False
    active_requested = {name: value for name, value in channels.items() if value.get("active")}
    active_owned = {name: value for name, value in command_channels.items() if value.get("active")}
    if command_outstanding and active_requested != active_owned:
        # Kanal-/Sollwertwechsel wird nach dem geschützten Entzug des bisherigen
        # Auftrags neu zugelassen. Seine Restlaufzeit bleibt bei Storage erhalten.
        requested = False
    withdrawal_ack = bool(source_valid and grant.get("request_id") == command.get("request_id")
                          and grant.get("revision") == command.get("revision")
                          and grant.get("signal_withdrawn") is True
                          and not grant.get("cycle_owned"))
    retiring = bool((command.get("issued_ts") or command.get("prepared_ts")) and command.get("withdrawal_confirmed"))
    if retiring:
        requested = False
    # Solange ein alter Kanalentzug aussteht, bleibt dessen Identität erhalten.
    # Neue thermische Ziele dürfen keinen offenen Hardwareauftrag verschwinden lassen.
    if not state.get("request_id") or (requested and not state.get("requested") and not command_outstanding):
        state["request_id"] = uuid.uuid4().hex
        state["revision"] = 0
        command = {"request_id": state["request_id"], "revision": 0, "issued_ts": None,
                   "confirmed": False, "withdrawal_confirmed": False, "channels": {}}
    elif channels != old_channels and not command_outstanding and not retiring:
        state["revision"] = int(state.get("revision", 0)) + 1
    # Quell-Erholung ist Optimierung. Ihr Entzug durchläuft die vorhandene
    # Zeit-/Energiebestätigung; Schutz und Nutzer-Aus bleiben sofort wirksam.
    withdrawal_class = ("protection" if protection or pv_day_blocked else "owner_change"
        if competing_owner or timer_takeover else "debounced")
    debounce = False
    if measured_boost and command_outstanding and not requested and withdrawal_class == "debounced":
        anchor = state.get("request_withdrawn_clock") or {}
        elapsed = clock_sample["monotonic_ts"] - float(anchor.get("monotonic_ts", clock_sample["monotonic_ts"]))
        if not anchor:
            state["request_withdrawn_clock"] = copy.deepcopy(clock_sample)
        debounce = bool(clock_sample.get("valid") and 0 <= elapsed < 45.0
                        and (not anchor or anchor.get("boot_id") == clock_sample.get("boot_id")))
    else:
        state.pop("request_withdrawn_clock", None)
    demand = {
        "schema": "heatpump_pv_demand_v1",
        "withdrawal_class": withdrawal_class,
        "withdrawal_cause": (protection or ("pv_day" if pv_day_blocked else
            "source_recovery" if ctx.get("source_recovery_pause_eligible") else
            "manual_ww" if ctx.get("manual_ww_active") else
            "price_heatpump" if ctx.get("price_boost_active") or ctx.get("price_heatpump_start_requested") else
            "predump_heatpump" if ctx.get("predump_heatpump_active") else
            "manual_boost" if (ctx.get("manual_boost_command") or {}).get("valid") else
            "comfort_ww" if timer_takeover else "")) if not requested else "",
        "wallbox_grid_hold": copy.deepcopy(ctx.get("wallbox_grid_hold") or {}), "sample_ts": now_s,
        "request_id": state["request_id"], "revision": state.get("revision", 0),
        "requested": requested, "qualified": False, "channels": channels,
        "comfort_ww": comfort, "observation": observation, "command": command,
        "request_w": (max(0.0, float(observation["power_w"]))
                      if cfg.get("control_mode") == "measured"
                      and observation.get("compressor_running") is True
                      and observation.get("power_w") is not None
                      and observation["power_w"] > 0
                      else cfg.get("start_power_w", cfg["max_power_w"])
                      if cfg.get("control_mode") == "measured" else cfg["max_power_w"]),
        "control_mode": cfg.get("control_mode", "reserved"),
        "start_power_w": cfg.get("start_power_w", cfg["max_power_w"]),
        "protection_reason": protection,
        "blockers": ([protection] if protection else []) +
                    ([] if baseline is not None or summer else ["normal_heating_target_missing"]) +
                    ([] if cfg["valid"] else ["electrical_profile_missing_or_invalid"]),
    }
    demand["ww_takeover"] = ww_takeover
    demand["ww_takeover_budget_w"] = takeover["start_budget_w"] if ww_takeover else None
    old_qualification = state.get("qualification") or {}
    if state.get("boot_id") != clock_sample.get("boot_id") or not clock_sample.get("valid"):
        old_qualification = {}
    release = ctx.get("source_recovery_release") or {}
    if release.get("active") and not command_outstanding and not pending_pause:
        old_qualification = {**(release.get("qualification") or {}),
                             "request_id": demand["request_id"], "revision": demand["revision"]}
    qualification = qualify_heatpump_pv_demand(
        old_qualification,
        {**demand, "request_w": demand["request_w"] + (0.0 if ww_takeover else
            (_luxtronik_pv_number(grant.get("start_margin_w")) or PV_START_MARGIN_W))}
        if measured_boost and not command_outstanding else demand,
        (takeover["start_budget_w"] if ww_takeover else grant.get("prospective_capacity_w", 0)) if source_valid else 0,
        now_s=clock_sample["monotonic_ts"], delay_s=cfg["qualification_s"],
    )
    demand["qualified"] = bool(qualification["qualified"] and cfg["valid"] and not protection
                               and ctx.get("wp_write_allowed") is not False)
    identity_bound = bool(source_valid
                 and grant.get("request_id") == demand["request_id"]
                 and grant.get("revision") == demand["revision"])
    bound = bool(identity_bound and grant.get("valid") is True)
    released_pause_pending = bool(release.get("active")
        and isinstance(controller, LuxtronikChannelController)
        and any(channel.get("possible_effect") and channel.get("owner") == "price"
                and str(channel.get("request_id") or "").startswith("price_pause:")
                for channel in controller.checkpoint["channels"].values()))
    # Erst die Pausenrücknahme bestätigen; ein neuer PV-Signalhalt darf
    # den bisherigen Pausenkanal nicht erneut in seiner Haltezeit binden.
    start = bool(not released_pause_pending and bound and grant.get("command_authorized") is True
                 and demand["qualified"] and not command_outstanding and not output_protection
                 and not e3dc_missing)
    # Nur eine vom Energy Manager begründete Rücknahme bleibt klebend.
    # Ein einzelner Kanalfehler darf den gesamten PV-Auftrag nicht
    # abschließen und dadurch neue Schreibversuche ermöglichen.
    withdraw = bool(command_outstanding and (command.get("withdrawal_requested") is True
        and state.get("first_withdrawal_reason")
        or output_protection or pause_grid_stop or (identity_bound and grant.get("withdrawal_required"))))
    if withdraw:
        command["withdrawal_requested"] = True
        if not state.get("first_withdrawal_reason"):
            state["first_withdrawal_reason"] = (output_protection or (
                grant.get("first_withdrawal_reason") or grant.get("withdrawal_reason")
                or grant.get("reason") if identity_bound else "") or "withdrawal_required")
            state["first_withdrawal_sources"] = (list(grant.get("first_withdrawal_sources")
                or grant.get("energy_guard_sources") or []) if identity_bound
                and state["first_withdrawal_reason"] in ("energy_guard_exhausted", "wp_grid_energy_exhausted") else [])
    if start:
        state.pop("first_withdrawal_reason", None)
        state.pop("first_withdrawal_sources", None)
    # Diagnose ergänzt den bestehenden Historieneintrag, ohne Regelwirkung.
    demand["pv_energy_diagnostics"] = {
        key: copy.deepcopy(grant.get(key)) if identity_bound else None
        for key in ("window_battery_used_wh", "window_grid_used_wh",
                    "battery_remaining_wh", "grid_remaining_wh",
                    "measurement_gap_charged", "measurement_gap_battery_wh",
                    "measurement_gap_grid_wh", "measurement_gap_reason",
                    "window_grid_measured_wh", "window_grid_unmeasured_wh",
                    "window_battery_measured_wh", "window_battery_unmeasured_wh",
                    "grid_counted_w", "grid_measurement_band_w",
                    "grid_withdrawal_deferred", "grid_withdrawal_defer_reason",
                    "minimum_runtime_reason", "first_withdrawal_ts",
                    "first_withdrawal_class", "first_withdrawal_cause", "withdrawal_healed_ts",
                    "time_confirmation_source", "energy_recovery_reason", "energy_recovery_text",
                    "energy_quarantine_until_wall_s", "quarantine_remaining_s",
                    "restart_gap_battery_upper_wh", "restart_gap_grid_upper_wh", "restart_gap_energy_source")
    }
    gap_event = state.get("measurement_gap_event") or {}
    if gap_event.get("request_id") != demand["request_id"] or retiring and withdrawal_ack:
        gap_event = {}
    if identity_bound and not (retiring and withdrawal_ack) and grant.get("measurement_gap_charged") and not gap_event:
        gap_event = {"request_id": demand["request_id"],
                     "reason": grant.get("measurement_gap_reason")}
    state["measurement_gap_event"] = gap_event
    demand["pv_energy_diagnostics"]["measurement_gap_event"] = copy.deepcopy(gap_event)
    demand["first_withdrawal_reason"] = state.get("first_withdrawal_reason", "")
    demand["first_withdrawal_sources"] = list(state.get("first_withdrawal_sources") or [])
    keep = bool(command_outstanding and not withdraw)
    # Halten ist keine neue Startkante: bei unbekanntem Grant nur den vorhandenen
    # Sollwert unangetastet lassen. Eine externe Rücknahme wird niemals restauriert.
    output = {"start": start, "keep": keep, "withdraw": withdraw,
              "request_withdrawal_debounced": bool(debounce and keep),
              "pause_waits_for_pv_end": bool(pause_waits and keep),
              "pause_requires_stop": pause_grid_stop,
              "bound": bound, "reason": output_protection or grant.get("reason", "grant_missing"),
              "curve_forecast_hold": bool(bound and grant.get("curve_forecast_hold")),
              "curve_forecast": copy.deepcopy(grant.get("curve_forecast")) if bound else None,
              "protection_reason": output_protection,
              "withdrawal_reason": state.get("first_withdrawal_reason", ""),
              "withdrawal_sources": list(state.get("first_withdrawal_sources") or []),
              "protection_scope": protection_scope,
              "channels": copy.deepcopy(channels if start else command_channels),
              "command_outstanding": command_outstanding,
              "hold_required": bool(bound and grant.get("hold_required")),
              "competing_owner": bool(ctx.get("manual_ww_active")
                                      or ctx.get("price_boost_active")
                                      or ((ctx.get("pre_pause_active") or ctx.get("pv_pause_active")) and not pause_waits)
                                      or (ctx.get("manual_boost_command") or {}).get("valid"))}
    persisted_command = command
    if retiring and withdrawal_ack:
        persisted_command = {}
    state.update({"channels": channels, "requested": requested, "command": persisted_command,
                  "qualification": qualification, "boot_id": clock_sample.get("boot_id")})
    return state, demand, output


def luxtronik_pv_withdrawal_text(output):
    """Ersten belegten Rücknahmegrund allgemeinverständlich protokollieren."""
    reason = output.get("withdrawal_reason") or output.get("reason") or "withdrawal_required"
    if reason == "energy_guard_exhausted":
        names = {"battery": "Akku", "grid": "Netz"}
        sources = "/".join(names[name] for name in output.get("withdrawal_sources", []) if name in names)
        text = "Netzkontingent der Wärmepumpe aufgebraucht" if "grid" in output.get("withdrawal_sources", []) else "Wh-Kontingent der Wärmepumpe aufgebraucht"
    else:
        text = {
            "wp_grid_energy_exhausted": "Netzkontingent der Wärmepumpe verbraucht; Mindestlaufzeit schützt den Verdichter",
            "bms_limit": "Batteriemanagement begrenzt die Stützung",
            "electrical_profile_exceeded": "Elektrische Leistungsgrenze der Wärmepumpe überschritten",
            "hard_battery_energy_limit": "Harte Grenze der Akkuenergie erreicht",
            "hard_grid_energy_limit": "Harte Grenze der Netzenergie erreicht",
            "bridge_source_disabled": "Benötigte Akku- oder Netzbrücke ausgeschaltet",
            "pv_unqualified": "PV-Deckung länger als die Überbrückungszeit nicht ausreichend",
            "request_withdrawn": "Wärmeanforderung beendet",
            "command_unconfirmed": "Sollwertübernahme nicht bestätigt",
            "invalid_control_data": "Steuerdaten fehlen oder sind ungültig",
            "user_off": "Automatik vom Nutzer ausgeschaltet",
            "heat_source_limit": "Schutz der Wärmequelle aktiv",
            "hardware_fault": "Geräteschutz aktiv",
            "emergency_reserve": "Notstromreserve schützt den Speicher",
            "house_connection_limit": "Hausanschlussgrenze erreicht",
        }.get(reason, "Rücknahme durch die PV-Regelung")
    return "PV-Freigabe zurückgezogen: %s (%s)" % (text, reason)


def luxtronik_pv_prepare_output(state, demand, output, *, now_s):
    """Schreibt die mögliche Kanalwirkung dauerhaft vor einer positiven Flanke."""
    command = copy.deepcopy(state.get("command") or {})
    if output.get("start"):
        command = {"schema": "heatpump_pv_command_state_v1",
                   "request_id": demand["request_id"], "revision": demand["revision"],
                   "prepared_ts": now_s, "issued_ts": None, "confirmed": False,
                   "readback_confirmed": False,
                   "withdrawal_confirmed": False, "withdrawal_requested": False,
                   "channels": {name: copy.deepcopy(value) for name, value in
                                (output.get("channels") or {}).items() if value.get("active")},
                   "acknowledged_channels": {}}
    elif output.get("withdraw") and command:
        command["schema"] = "heatpump_pv_command_state_v1"
        command.setdefault("prepared_ts", command.get("issued_ts"))
        command["withdrawal_requested"] = True
        command.setdefault("withdrawal_prepared_ts", now_s)
    else:
        return True
    persisted = persist_heatpump_pv_command_checkpoint(command, now_s=now_s, force=True)
    state["intent_persisted"] = bool(persisted)
    if persisted:
        state["command"] = command
        demand["command"] = copy.deepcopy(command)
    elif output.get("start"):
        output["start"] = False
        output["reason"] = "command_intent_not_durable"
    # Ein freigegebener Safety-Entzug bleibt auch bei einem defekten Datenträger
    # erlaubt. Lediglich eine neue positive Hardwarewirkung braucht den Beleg.
    return bool(persisted)


def luxtronik_pv_note_write(state, demand, channel, mode, target_c, *, now_s):
    """Ein Schreib-ACK bestätigt den Transport; der vorbereitete Intent bleibt."""
    if mode != 1:
        return
    command = state.setdefault("command", {})
    if not command.get("prepared_ts") or command.get("withdrawal_confirmed"):
        command.update({"schema": "heatpump_pv_command_state_v1",
                        "request_id": demand["request_id"], "revision": demand["revision"],
                        "prepared_ts": now_s, "issued_ts": None,
                        "readback_confirmed": False,
                        "confirmed": False, "withdrawal_confirmed": False,
                        "withdrawal_requested": False, "channels": {}, "acknowledged_channels": {}})
    if not command.get("issued_ts"):
        command["issued_ts"] = now_s
    value = {"active": True, "target_c": target_c}
    command.setdefault("channels", {})[channel] = copy.deepcopy(value)
    command.setdefault("acknowledged_channels", {})[channel] = copy.deepcopy(value)
    demand["command"] = copy.deepcopy(command)
    state["intent_persisted"] = bool(persist_heatpump_pv_command_checkpoint(command, now_s=now_s, force=True))


def luxtronik_pv_ww_overlay(output, mode, target_c):
    """PV am vorhandenen WW-Ausgang ergänzen; ein Komfortauftrag bleibt bestehen."""
    channel = (output.get("channels") or {}).get("ww") or {}
    if not channel.get("active") or output.get("competing_owner"):
        return mode, target_c, False
    if output.get("start"):
        requested = channel.get("target_c")
        return 1, max(requested, target_c) if mode == 1 and target_c is not None else requested, True
    if output.get("keep"):
        if mode == 1 and target_c is not None and target_c >= channel.get("target_c", target_c):
            return mode, target_c, False
        # Kein regelmäßiges Wiederholen eines unbestätigten PV-Signals.
        return None, None, False
    if output.get("withdraw") and mode is None:
        return 0, channel.get("target_c"), False
    return mode, target_c, False


def heatpump_start_rearm_readiness(ctx, now_ts=None):
    """Bestätigt die Ruhephase vor einer neuen Budgetanfrage am eigenen Ausgang.

    Nach einer ungenutzten Startlease bleibt die zentrale Ready-Latch gesperrt.
    Ein frischer Normal-Readback ohne Verdichter/Pumpenvorlauf darf nach der
    Rücknahmefrist eine Ready-Low-Runde anfordern. Er erteilt keinen Startbefehl.
    """
    source = ctx if isinstance(ctx, dict) else {}
    inactive = {"active": False, "reason": "no_confirmed_rearm"}
    if _safe_int(source.get("AUTO_MODE"), 0) != 1:
        return inactive
    now_value = time.time() if now_ts is None else now_ts
    payload = source.get("wb_budget_data")
    if not isinstance(payload, dict):
        return inactive
    _contract, projection = select_storage_primary_budget(payload, now_ts=now_value)
    if projection is None:
        return inactive
    lease = payload.get("consumer_budget_contract", {}).get("start_leases", {}).get("heatpump", {})
    if not isinstance(lease, dict) or lease.get("rearm_required") is not True:
        return inactive
    if lease.get("evidence_limit") is True or lease.get("timebase_evidence_limit") is True:
        return inactive
    if lease.get("offered") is True or lease.get("late_start_unresolved") is True:
        return inactive
    ended = max(_safe_float(lease.get("expires_s"), 0), _safe_float(lease.get("withdrawal_watermark_s"), 0))
    retry = _safe_float(lease.get("retry_not_before_s"), 0)
    if ended <= 0 or now_value < max(retry, ended + 60.0):
        return inactive
    readback = heatpump_positive_actuator_readback(source, now_ts=now_value)
    power_w, power_known, _accepting = heatpump_power_observation(source.get("wp_data"), source.get("wp_status"))
    idle_evidence_ts = _safe_float(readback.get("ts"), 0)
    normal_readback = bool(readback.get("nonpositive_confirmed") is True and idle_evidence_ts > ended)
    # iDM bietet keine gebundene Rücklesung seiner direkten Startanforderung.
    # Ohne eigenen positiven Auftrag genügt hier der frische reale Stillstand
    # für die interne Ready-Low-Runde. Dies bestätigt keinen Aktorzustand und
    # erteilt weiterhin keinen Schreibbefehl.
    if not normal_readback:
        status = source.get("wp_status") or {}
        idle_evidence_ts = _safe_float(status.get("source_ts"), 0)
        if not (
            isinstance(source.get("wp"), IDMHeatpump)
            and source.get("heatpump_positive_signal_started_ts") == 0
            and source.get("heatpump_positive_signal_restored_unconfirmed") is False
            and source.get("boost_active") is False
            and source.get("price_boost_active") is False
            and ended < idle_evidence_ts <= now_value
        ):
            return inactive
    idle_config = dict(source.get("current_config") or {}, wp_type=source.get("wp_type"))
    if not power_known or power_w >= heatpump_idle_threshold_w(idle_config) or source.get("wp_compressor_running_now") is not False:
        return inactive
    if source.get("wp_compressor_observation_valid") is not True:
        return inactive
    return {"active": True, "reason": "confirmed_idle_ready_low_handshake", "expired_at": ended,
            "readback_ts": readback["ts"] if normal_readback else None,
            "idle_evidence_ts": idle_evidence_ts, "actuator_command_allowed": False}


def heatpump_prospective_start_capacity(payload, *, now_ts):
    """Liest nur den versiegelten Qualifizierungsrahmen, ohne Aktorfreigabe."""
    raw = payload if isinstance(payload, dict) else {}
    primary, projection = select_storage_primary_budget(raw, now_ts=now_ts)
    if projection is None:
        return None
    contract = raw.get("consumer_budget_contract") or {}
    capacity = (contract.get("prospective_start_allocations") or {}).get("heatpump")
    return capacity if type(capacity) is int and capacity >= 0 else projection.get("heatpump_budget_w")


def heatpump_budget_request_readiness(ctx):
    """Bindet eine neue Budgetanfrage an frische Geräte- und Temperaturgates."""

    source = ctx if isinstance(ctx, dict) else {}
    wp_data = source.get("wp_data") if isinstance(source.get("wp_data"), dict) else {}
    wp_status = source.get("wp_status") if isinstance(source.get("wp_status"), dict) else {}
    config = source.get("current_config") if isinstance(source.get("current_config"), dict) else {}
    request_w = max(0, abs(_safe_int(source.get("GRID_START_LIMIT"), -3500)))
    demand_class = str(
        source.get("heatpump_budget_demand_class") or "none"
    ).strip().casefold()
    demand_target_c = source.get("heatpump_budget_demand_target_c")
    signal_window = (
        source.get("heatpump_positive_signal_window")
        if isinstance(source.get("heatpump_positive_signal_window"), dict)
        else {}
    )
    blockers = []
    rearm_request = source.get("heatpump_start_rearm_request")
    if isinstance(rearm_request, dict) and rearm_request.get("active") is True:
        blockers.append("heatpump_start_rearm_pending")
    if demand_class in ("", "none"):
        blockers.append("heatpump_positive_demand_missing")
    # Die aktortypisierte Startreserve (direkt 25 s, SG-Ready 150 s) ist nur
    # ein Accounting-Fenster. Ihr Ablauf beendet weder den fachlichen
    # Wärmebedarf noch eine bereits erteilte Aktorfreigabe. Sonst würde die
    # Wärmepumpe nach der Pumpenvorlaufzeit ihren eigenen Demand verlieren.
    if not bool(source.get("wp")) or not bool(source.get("wp_connected")):
        blockers.append("heatpump_not_connected")
    if _safe_int(source.get("AUTO_MODE"), 0) != 1:
        blockers.append("heatpump_auto_off")
    if wp_status.get("valid") is not True or wp_status.get("source_fresh") is not True:
        blockers.append("heatpump_status_invalid")
    if bool(source.get("heatpump_pause_blocks_boost")):
        blockers.append("heatpump_pause_active")
    if bool(source.get("car_blocks_boost_applied")):
        blockers.append("heatpump_blocked_by_vehicle_priority")
    if bool(source.get("wallbox_phase_transition_active")):
        blockers.append("wallbox_phase_transition_active")
    if bool(source.get("predump_heatpump_targets_reached")):
        blockers.append("heatpump_target_reached")
    if bool(source.get("predump_heatpump_protect_block")):
        blockers.append("heatpump_source_protection")
    if _safe_float(source.get("price_heatpump_start_block_remaining_s"), 0.0) > 0.0:
        blockers.append("heatpump_restart_block")
    wp_obj = source.get("wp")
    if bool(getattr(wp_obj, "actor_writes_blocked", False)):
        blockers.append("heatpump_actuator_blocked")

    deadband_c = max(
        0.1,
        _safe_float(config.get("heat_policy_temperature_deadband_c"), 0.2),
    )
    if demand_class.startswith("ww_"):
        ww_actual_c = wp_data.get(
            "Warmwasser_Ist",
            wp_data.get("Warmwasser-Ist"),
        )
        target_valid = bool(
            not isinstance(demand_target_c, bool)
            and isinstance(demand_target_c, (int, float))
            and math.isfinite(float(demand_target_c))
        )
        actual_valid = bool(
            not isinstance(ww_actual_c, bool)
            and isinstance(ww_actual_c, (int, float))
            and math.isfinite(float(ww_actual_c))
        )
        temperature = {
            "temperature_valid": bool(target_valid and actual_valid),
            "temperature_c": float(ww_actual_c) if actual_valid else None,
            "temperature_max_c": float(demand_target_c) if target_valid else None,
            "temperature_source": "warmwater_demand",
        }
    else:
        temperature = _heat_policy_temperature_context(
            config,
            wp_data,
            source.get("at_mittel", 20.0),
            source.get("HEIZGRENZE_TEMP", 10.0),
            source.get("CONF_WWS", 50.0),
            source.get("CONF_HZ", 32.0),
            wp_status=wp_status,
        )
    if not temperature.get("temperature_valid"):
        blockers.append("heatpump_temperature_invalid")
    elif (
        temperature.get("temperature_max_c") is not None
        and _safe_float(temperature.get("temperature_c"), 0.0)
        >= _safe_float(temperature.get("temperature_max_c"), 0.0) - deadband_c
    ):
        blockers.append("heatpump_temperature_satisfied")
    if request_w <= 0:
        blockers.append("heatpump_start_request_invalid")
    return {
        "schema_version": "heatpump_budget_request_readiness_v1",
        "ready": not blockers,
        "start_qualified": bool(not blockers and source.get("wp_write_allowed") is not False and (
            demand_class != "pv_surplus" or source.get("heatpump_pv_start_qualified") is True)),
        "request_w": request_w if not blockers else 0,
        "signal_semantics": "start_recommendation_not_acceptance",
        "demand_class": demand_class or "none",
        "demand_target_c": (
            float(demand_target_c)
            if not isinstance(demand_target_c, bool)
            and isinstance(demand_target_c, (int, float))
            and math.isfinite(float(demand_target_c))
            else None
        ),
        "full_start_reservation_max_s": _safe_float(
            signal_window.get("full_start_reservation_max_s"),
            heatpump_start_reservation_duration_s(
                source.get("wp_type", -1),
                config.get("shelly_sg_ip", ""),
                sg_ready_output=isinstance(source.get("wp"), StiebelIsgSgReady),
                config=config,
            ),
        ),
        "positive_signal_min_hold_s": HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
        "blockers": blockers,
        "temperature": temperature,
        "deadband_c": deadband_c,
    }

_last_luxtronik_history_trim_ts = 0.0
_last_luxtronik_history_byte_warning_ts = None
_last_luxtronik_archive_bucket_by_path = {}

def _warn_once(key, message, *args):
    if key in _SESSION_WRITE_WARNED:
        return
    logger.warning(message, *args)
    _SESSION_WRITE_WARNED.add(key)

def _luxtronik_history_date(payload, now_obj=None):
    ts_raw = payload.get("ts") if isinstance(payload, dict) else None
    try:
        if ts_raw:
            return datetime.fromisoformat(str(ts_raw)).strftime("%Y-%m-%d")
    except Exception:
        pass
    if isinstance(now_obj, datetime):
        return now_obj.strftime("%Y-%m-%d")
    return datetime.now().strftime("%Y-%m-%d")

def luxtronik_archive_path_for_payload(payload, now_obj=None):
    return os.path.join(BACKUP_DIR, f"luxtronik_{_luxtronik_history_date(payload, now_obj)}.json")

def _luxtronik_payload_timestamp(payload, now_obj=None):
    if isinstance(now_obj, datetime):
        return now_obj.timestamp()
    ts_raw = payload.get("ts") if isinstance(payload, dict) else None
    try:
        if isinstance(ts_raw, (int, float)):
            return float(ts_raw)
        if ts_raw:
            return datetime.fromisoformat(str(ts_raw)).timestamp()
    except Exception:
        pass
    return time.time()

def _luxtronik_archive_bucket(payload, now_obj=None):
    return int(
        _luxtronik_payload_timestamp(payload, now_obj)
        // max(60, int(LUXTRONIK_ARCHIVE_INTERVAL_S))
    )

LUXTRONIK_RAMDISK_HISTORY_DATA_KEYS = (
    # Tages-Energiezähler (helpers.php; Archiv zuerst, Ramdisk als Rückfall).
    'Wärmemenge Gesamt',
    'Energie_Waerme_kWh',
    'Leistungsaufnahme_Gesamt',
    'Energie_Elek_kWh',
    # Tages-Min/Max und COP (waermepumpe.php).
    'Leistung_Heiz_kW',
    'Heizleistung Ist',
    'Leistung_Verdichter_W',
    'Leistungsaufnahme',
    # Diagramm (get_chart_data.php; einschließlich Namensvarianten).
    'Vorlauf_Ist',
    'Vorlauf',
    'Ruecklauf_Ist',
    'Rücklauf',
    'Warmwasser_Ist',
    'Warmwasser-Ist',
    'Aussentemp',
    'Außentemperatur',
    'Freq_Ist',
    'Kaeltespeicher_Ist',
    'Kaeltespeicher_Temp',
    'Kältespeicher_Ist',
    'Kaeltespeicher_Soll',
    'Kältespeicher_Soll',
)

def _luxtronik_compact_archive_payload(payload):
    source = payload if isinstance(payload, dict) else {}
    return {
        "schema_version": "luxtronik_archive_v2",
        "ts": source.get("ts"),
        "data": source.get("data") if isinstance(source.get("data"), dict) else {},
        "status": source.get("status") if isinstance(source.get("status"), dict) else {},
    }

def _luxtronik_compact_ramdisk_payload(payload):
    compact = _luxtronik_compact_archive_payload(payload)
    compact["schema_version"] = "luxtronik_ramdisk_v3"
    data = compact["data"]
    # Fehlende Messwerte bleiben null; alle Statusfelder bleiben erhalten.
    compact["data"] = {
        key: data.get(key) for key in LUXTRONIK_RAMDISK_HISTORY_DATA_KEYS
    }
    return compact


def _last_jsonl_record(path, tail_bytes=64 * 1024):
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - max(1024, int(tail_bytes))))
            raw = handle.read()
        for line in reversed(raw.splitlines()):
            if not line.strip():
                continue
            try:
                record = json.loads(line.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                # Nach einem Stromausfall kann ausschließlich die letzte
                # Append-Zeile unvollständig sein. Für den Bucket-Neustart
                # zählt dann weiterhin der vorherige vollständig lesbare Satz.
                continue
            if isinstance(record, dict):
                return record
    except Exception:
        return None
    return None

def _luxtronik_archive_due(archive_path, payload, now_obj=None):
    bucket = _luxtronik_archive_bucket(payload, now_obj)
    if archive_path not in _last_luxtronik_archive_bucket_by_path:
        previous = _last_jsonl_record(archive_path)
        if isinstance(previous, dict):
            _last_luxtronik_archive_bucket_by_path[archive_path] = (
                _luxtronik_archive_bucket(previous)
            )
    return (
        _last_luxtronik_archive_bucket_by_path.get(archive_path) != bucket,
        bucket,
    )

def _append_history_line(path, line, mode=0o664):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    existed = os.path.exists(path)
    encoded = line.encode("utf-8")
    with open(path, "ab+") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        if size > 0:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                # Eine partielle Crash-Zeile bleibt forensisch erhalten, wird
                # aber klar vom ersten gültigen Satz nach Neustart getrennt.
                f.seek(0, os.SEEK_END)
                f.write(b"\n")
        f.seek(0, os.SEEK_END)
        f.write(encoded)
    if not existed:
        try:
            os.chmod(path, mode)
        except Exception:
            pass

def trim_luxtronik_ramdisk_history(
    path=HISTORY_FILE,
    max_lines=LUXTRONIK_RAMDISK_HISTORY_MAX_LINES,
    max_bytes=LUXTRONIK_RAMDISK_HISTORY_MAX_BYTES,
    force=False,
    now_ts=None,
):
    """Begrenzt den Luxtronik-Minutenpuffer in der Ramdisk.

    Neue Zeilen enthalten nur gelesene Datenfelder und den vollständigen Status
    (luxtronik_ramdisk_v3). Alte volle Zeilen bleiben bis zum Kürzen unverändert.
    Das Tagesarchiv behält alle Datenfelder in Fünf-Minuten-Stützstellen
    (luxtronik_archive_v2); RAMDISK_FILE enthält den aktuellen Vollzustand.
    """
    global _last_luxtronik_history_byte_warning_ts
    try:
        if not os.path.exists(path):
            return True
        current_size = os.path.getsize(path)
        with open(path, "r", encoding="utf-8") as f:
            lines = [line for line in f.readlines() if line.strip()]
        if (
            not force
            and current_size <= max_bytes
            and len(lines) <= max(1, int(max_lines))
        ):
            return True
        keep_lines = lines[-max(1, int(max_lines)):]
        while keep_lines and sum(len(line.encode("utf-8")) for line in keep_lines) > max_bytes:
            keep_lines = keep_lines[max(1, len(keep_lines) // 10):]
        tmp_path = f"{path}.trim.{os.getpid()}"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                f.writelines(keep_lines)
            try:
                os.chmod(tmp_path, 0o664)
            except Exception:
                pass
            os.replace(tmp_path, path)
        finally:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass
        try:
            os.chmod(path, 0o664)
        except Exception:
            pass
        if len(keep_lines) != len(lines) or current_size > max_bytes:
            logger.debug(
                "Luxtronik-Ramdisk-Historie begrenzt: %s -> %s Zeilen, %.1f MB -> %.1f MB",
                len(lines),
                len(keep_lines),
                current_size / (1024 * 1024),
                os.path.getsize(path) / (1024 * 1024) if os.path.exists(path) else 0.0,
            )
        if len(keep_lines) < min(len(lines), max(1, int(max_lines))):
            now_ts = time.time() if now_ts is None else float(now_ts)
            if (
                _last_luxtronik_history_byte_warning_ts is None
                or now_ts - _last_luxtronik_history_byte_warning_ts >= 3600.0
            ):
                logger.warning(
                    "Luxtronik-Ramdisk-Historie: Bytegrenze kürzt zusätzlich "
                    "auf %s Zeilen; Historienzeilen sind größer als erwartet.",
                    len(keep_lines),
                )
                _last_luxtronik_history_byte_warning_ts = now_ts
        return True
    except Exception as exc:
        _warn_once(
            f"lux_history_trim:{path}",
            "Luxtronik-Ramdisk-Historie konnte nicht begrenzt werden (%s): %s",
            path,
            exc,
        )
        return False

def maybe_trim_luxtronik_ramdisk_history(now_ts=None, path=HISTORY_FILE):
    global _last_luxtronik_history_trim_ts
    now_ts = time.time() if now_ts is None else float(now_ts)
    if now_ts - _last_luxtronik_history_trim_ts < LUXTRONIK_RAMDISK_HISTORY_TRIM_INTERVAL_S:
        return True
    _last_luxtronik_history_trim_ts = now_ts
    return trim_luxtronik_ramdisk_history(path=path, now_ts=now_ts)

def append_luxtronik_history(payload, now_obj=None, history_path=HISTORY_FILE):
    # Tagesarchiv: alle Datenfelder; Ramdisk-Minutenpuffer: nur gelesene Felder.
    # Beide enthalten ts und den vollständigen Status, mit eigener Formatkennung.
    # RAMDISK_FILE bleibt der unveränderte aktuelle Vollzustand.
    line = (
        json.dumps(
            _luxtronik_compact_archive_payload(payload),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n"
    )
    ramdisk_line = (
        json.dumps(
            _luxtronik_compact_ramdisk_payload(payload),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n"
    )
    archive_path = luxtronik_archive_path_for_payload(payload, now_obj)
    archive_ok = True
    archive_due, archive_bucket = _luxtronik_archive_due(
        archive_path,
        payload,
        now_obj,
    )
    if archive_due:
        try:
            _append_history_line(archive_path, line)
            _last_luxtronik_archive_bucket_by_path[archive_path] = archive_bucket
        except Exception as exc:
            archive_ok = False
            _warn_once(
                f"lux_history_archive:{archive_path}",
                "Luxtronik-Archiv kann nicht geschrieben werden (%s): %s",
                archive_path,
                exc,
            )

    ramdisk_ok = True
    try:
        _append_history_line(history_path, ramdisk_line)
        maybe_trim_luxtronik_ramdisk_history(path=history_path)
    except Exception as exc:
        trim_luxtronik_ramdisk_history(path=history_path, force=True)
        try:
            _append_history_line(history_path, ramdisk_line)
            maybe_trim_luxtronik_ramdisk_history(path=history_path)
        except Exception as retry_exc:
            ramdisk_ok = False
            _warn_once(
                f"lux_history_ramdisk:{history_path}",
                "Luxtronik-Ramdisk-Historie kann nicht geschrieben werden (%s): %s; nach Begrenzung: %s",
                history_path,
                exc,
                retry_exc,
            )
    return archive_ok and ramdisk_ok

def cleanup_luxtronik_archives(
    *,
    now_ts=None,
    archive_dir=None,
    retention_days=LUXTRONIK_ARCHIVE_RETENTION_DAYS,
):
    """Entfernt ausschließlich Luxtronik-Tagesarchive außerhalb von sieben Tagen."""

    archive_dir = str(archive_dir or BACKUP_DIR)
    cutoff_ts = (
        time.time() if now_ts is None else float(now_ts)
    ) - max(1, int(retention_days)) * 86400
    removed = []
    for file_name in os.listdir(archive_dir):
        if not (
            file_name.startswith("luxtronik_")
            and file_name.endswith(".json")
        ):
            continue
        file_path = os.path.join(archive_dir, file_name)
        if (
            os.path.isfile(file_path)
            and os.path.getmtime(file_path) < cutoff_ts
        ):
            os.remove(file_path)
            removed.append(file_path)
    return removed

def write_manager_json_atomic(path, payload, mode=0o664):
    tmp_path = f"{path}.tmp.{os.getpid()}"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        try:
            os.chmod(tmp_path, mode)
        except Exception:
            pass
        os.replace(tmp_path, path)
        try:
            os.chmod(path, mode)
        except Exception:
            pass
        return True
    except Exception as exc:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        logger.debug("Manager-JSON konnte nicht geschrieben werden (%s): %s", path, exc)
        return False

def _cleanup_energy_decision_history(retention_days):
    global _energy_decision_history_state
    today = datetime.now().date().isoformat()
    if _energy_decision_history_state.get("legacy_cleanup_day") == today:
        return
    _energy_decision_history_state["legacy_cleanup_day"] = today
    cutoff = time.time() - max(1, int(retention_days or 14)) * 86400
    try:
        for name in os.listdir(LOG_DIR):
            if not name.startswith(ENERGY_DECISION_HISTORY_PREFIX):
                continue
            if not (name.endswith(".jsonl") or name.endswith(".jsonl.gz")):
                continue
            path = os.path.join(LOG_DIR, name)
            if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
                os.remove(path)
    except Exception as exc:
        logger.debug("Energy-Decision Cleanup übersprungen: %s", exc)

def energy_history_critical_events(record):
    """Verdichtet nur sicherheits- und aktorrelevante Energy-Kanten."""

    source = record if isinstance(record, dict) else {}
    decision = source.get("decision") if isinstance(source.get("decision"), dict) else {}
    heatpump = source.get("heatpump") if isinstance(source.get("heatpump"), dict) else {}
    events = []

    actions = []
    for raw_action in decision.get("actions") or []:
        if isinstance(raw_action, dict):
            if not (
                raw_action.get("confirmed") is True
                or raw_action.get("attempted") is True
                or raw_action.get("command_sent") is True
            ):
                continue
            action = {
                key: raw_action.get(key)
                for key in (
                    "action",
                    "owner",
                    "reason",
                    "confirmed",
                    "attempted",
                    "command_sent",
                    "readback_confirmed",
                    "min_runtime_s",
                )
                if raw_action.get(key) is not None
            }
        else:
            continue
        if action:
            actions.append(action)
    if actions:
        events.append({"event": "actuator_actions", "actions": actions})

    outcome = (
        heatpump.get("pv_boost_start_outcome")
        if isinstance(heatpump.get("pv_boost_start_outcome"), dict)
        else {}
    )
    if outcome and (
        outcome.get("attempted")
        or outcome.get("pending")
        or outcome.get("failed")
        or outcome.get("confirmed")
    ):
        events.append({
            "event": "actuator_outcome",
            **{
                key: outcome.get(key)
                for key in (
                    "status",
                    "attempted",
                    "pending",
                    "failed",
                    "confirmed",
                    "command_sent",
                    "readback_confirmed",
                    "reason",
                )
                if outcome.get(key) is not None
            },
        })
    if heatpump.get("actor_writes_blocked"):
        events.append({
            "event": "actuator_veto",
            "reason": str(heatpump.get("actor_write_block_reason") or "blocked"),
        })

    if heatpump.get("configured"):
        readback = {
            "event": "heatpump_readback",
            "connected": bool(heatpump.get("connected")),
            "power_known": bool(heatpump.get("power_known")),
        }
        for key in (
            "status_valid",
            "source_fresh",
            "restart_state_valid",
            "restart_actuator_state_valid",
            "dimplex_sg_readback_confirmed",
            "dimplex_sg_readback_state",
            "shelly_sg_readback_confirmed",
            "shelly_sg_readback_state",
            "shelly_pause_readback_state",
        ):
            if heatpump.get(key) is not None:
                readback[key] = heatpump.get(key)
        events.append(readback)

    stale_reasons = []
    if heatpump.get("configured") and not heatpump.get("connected"):
        stale_reasons.append("connection_missing")
    if heatpump.get("source_fresh") is False and heatpump.get("source_age_s") is not None:
        stale_reasons.append("telemetry_stale")
    if heatpump.get("status_valid") is False and heatpump.get("source_fresh") is not None:
        stale_reasons.append("status_invalid")
    if heatpump.get("restart_safe_stop_required"):
        stale_reasons.append("restart_revalidation_required")
    if stale_reasons:
        events.append({"event": "stale", "reasons": sorted(set(stale_reasons))})

    if heatpump.get("protect_block"):
        events.append({"event": "protect", "reason": "heat_source_protection"})

    minimum_runtime = {
        "predump_hold": bool(heatpump.get("predump_hold_active")),
        "price_start_blocked": bool(heatpump.get("price_takt_start_blocked")),
        "price_stop_held": bool(heatpump.get("price_takt_stop_held")),
        "ww_cycle_hold": bool(
            _safe_float(heatpump.get("ww_cycle_min_runtime_remaining_s"), 0.0) > 0.0
        ),
    }
    if any(minimum_runtime.values()):
        events.append({"event": "minimum_runtime", **minimum_runtime})

    holds = {
        "pv_pause": bool(decision.get("pv_pause_active")),
        "pre_pause": bool(decision.get("pre_pause_active")),
        "source_recovery": bool(decision.get("source_recovery_pause_latched")),
        "predump": bool(heatpump.get("predump_hold_active")),
    }
    if any(holds.values()):
        events.append({"event": "hold", **holds})
    pv = heatpump.get("pv_contract") or {}
    diagnostics = pv.get("pv_energy_diagnostics") or {}
    gap_event = diagnostics.get("measurement_gap_event") or {}
    if gap_event or ("measurement_gap_event" not in diagnostics and diagnostics.get("measurement_gap_charged")):
        events.append({"event": "heatpump_pv_gap_charge",
                       "request_id": pv.get("request_id"),
                       "measurement_gap_reason": gap_event.get("reason", diagnostics.get("measurement_gap_reason"))})
    if pv.get("first_withdrawal_reason"):
        events.append({"event": "heatpump_pv_withdrawal",
                       "request_id": pv.get("request_id"),
                       "reason": pv["first_withdrawal_reason"],
                       "sources": pv.get("first_withdrawal_sources", [])})
    return events


def read_heat_tariff_storage_hold(config, checkpoint, *, now):
    """Bindet den Tarif-Halt an Eigenauftrag, frischen Speicherzyklus und Rücklesung.

    Ein Aktivflag allein genügt nicht: Kappung und Schreibbremse können die
    Entladegrenze über den Hausbedarf ohne Wärmepumpe anheben. Dieser Leser
    verändert weder Speichergrenzen noch Verbraucherbudget.
    """
    holds = {}
    if config.get("heat_tariff_shift_mode") != "active":
        return holds
    try:
        from Heat.tariff_shift import revision, tariff_window
        with open(os.path.join(os.path.dirname(RAMDISK_FILE), "storage_manager_state.json"), "r", encoding="utf-8") as stream:
            storage = json.load(stream)
        grant = storage.get("heat_tariff_shift") or {}
        limit = storage.get("auto_limit") or {}
        proof = storage.get("rscp_power_settings") or {}
        requested = proof.get("requested") or {}
        readback = proof.get("readback") or {}
        stamp = _luxtronik_pv_number(grant.get("ts"))
        published = _luxtronik_pv_number(storage.get("ts"))
        observed = _luxtronik_pv_number(proof.get("readback_cycle_ts", proof.get("ts")))
        measured = _luxtronik_pv_number(grant.get("hold_w"))
        cap = _luxtronik_pv_number(grant.get("discharge_cap_w"))
        grid = _luxtronik_pv_number(storage.get("grid_w"))
        battery = _luxtronik_pv_number(storage.get("bat_w"))
        actual_cap = _luxtronik_pv_number(readback.get("max_discharge_w"))
        if (storage.get("service") != "storage_manager" or storage.get("mode") != 0
                or any(ts is None or not 0 <= now - ts <= 10.0 for ts in (stamp, published, observed))
                or not -1.0 <= published - stamp <= 10.0
                or grant.get("active") is not True or grant.get("safety_free") is not True
                or grant.get("safety_veto") is not False
                or grant.get("reason") != "measured_heatpump_hold"
                or measured is None or measured <= 0 or cap is None or cap < 0
                or grid is None or battery is None or actual_cap is None or actual_cap < 0
                or limit.get("enabled") is not True or limit.get("release") is not False
                or _luxtronik_pv_number(limit.get("max_discharge_w")) != cap
                or proof.get("schema") != "rscp_power_settings_v1" or proof.get("confirmed") is not True
                or requested.get("limits_used") is not True or readback.get("limits_used") is not True
                or _luxtronik_pv_number(requested.get("max_discharge_w")) != cap
                or cap > max(0.0, grid - battery - measured)
                or actual_cap > max(0.0, grid - battery - measured)):
            return holds
        window = tariff_window(config, now)
        if not window.get("valid"):
            return holds
        for name, state in (checkpoint.get("channels") or {}).items():
            if name not in ("hz", "ww") or state.get("owner") != "tariff" or state.get("possible_effect") is not True:
                continue
            identity = revision({"request_id": state.get("request_id"), "target": name,
                                 "target_c": state.get("target_c"), "window": window})
            if grant.get("intent_revision") == identity:
                holds[name] = {"request_id": state["request_id"], "revision": state["revision"],
                               "ts": stamp, "hold_w": measured, "discharge_cap_w": cap}
    except (OSError, ValueError, TypeError, AttributeError, ImportError):
        return {}
    return holds


def run_heat_tariff_cycle(config, ctx, checkpoint, runtime, *, now):
    """Optionaler Tarifpfad: Aus lädt nichts; Fehler lassen den WP-Zyklus weiterlaufen."""
    if config.get("heat_tariff_shift_mode", "off") == "off":
        return None, None
    try:
        if runtime is None:
            from Heat.tariff_runtime import TariffShiftRuntime
            runtime = TariffShiftRuntime()
        decision = runtime.cycle(ctx, checkpoint, now=now)
        owned = [(name, state) for name, state in (checkpoint.get("channels") or {}).items()
                 if state.get("owner") == "tariff" and state.get("possible_effect") is True]
        if len(owned) == 1 and decision.get("active") is True and decision.get("commands_allowed") is not True:
            # Der Startwunsch endet sofort. Während der Rücknahme bleibt der
            # tatsächlich gehaltene Auftrag für den Speicher identifizierbar.
            from Heat.tariff_shift import revision
            name, state = owned[0]
            decision.update(request_id=state["request_id"], target=name, target_c=state["target_c"])
            decision["intent_revision"] = revision({key: decision[key]
                for key in ("request_id", "target", "target_c", "window")})
        return runtime, decision
    except Exception:  # Der optionale Pfad darf die normale Wärmeversorgung nicht abbrechen.
        return None, {"schema": "heat_tariff_shift_v1", "mode": "off", "ts": now,
                      "would_start": False, "commands_allowed": False, "active": False,
                      "hold_w": None, "blockers": ["tariff_runtime_unavailable"]}


def write_energy_decision_history(record, config):
    enabled_value = get_cfg_value(config, "energy_decision_history_enable", 1)
    enabled = str(enabled_value).strip().lower()
    disabled = bool(
        enabled in ("0", "0.0", "false", "no", "off", "nein", "aus")
        or (
            isinstance(enabled_value, (int, float))
            and not isinstance(enabled_value, bool)
            and float(enabled_value) == 0.0
        )
        or enabled_value is False
    )
    if disabled:
        # Diese Datei ist die volatile IPC-Steuerfläche zum Storage Manager,
        # keine persistente Diagnosehistorie. SD-Schonung darf nur JSONL/GZIP
        # abschalten und niemals die Wärmeanforderung stale werden lassen.
        write_json_atomic_tolerant(
            ENERGY_DECISION_LATEST_PATH,
            record,
            warn_label="Energy-Decision Steuerfläche",
        )
        return
    try:
        write_history_record(
            record,
            config=config or {},
            log_dir=LOG_DIR,
            latest_path=ENERGY_DECISION_LATEST_PATH,
            prefix=ENERGY_DECISION_HISTORY_PREFIX,
            enable_key="energy_decision_history_enable",
            max_bytes_key="energy_decision_history_max_bytes",
            retention_key="energy_decision_history_retention_days",
            interval_key="energy_decision_history_interval_s",
            state=_energy_decision_history_state,
            signature_paths=(
                "decision.state",
                "decision.reason",
                "heatpump.accepting_power",
                "heatpump.targets_reached",
            ),
            critical_signature_paths=(
                "decision.critical_events",
            ),
            summary_paths=(
                "inputs.grid_w",
                "inputs.bat_w",
                "inputs.soc",
                "inputs.free_for_limbs_w",
                "inputs.heatpump_budget_w",
                "heatpump.wp_power_w",
                "heatpump.ww_ist_c",
                "heatpump.rl_ist_c",
            ),
            summary_state_path="decision.state",
            default_interval_s=HISTORY_NORMAL_HEARTBEAT_S,
            minimum_interval_s=HISTORY_NORMAL_HEARTBEAT_S,
            default_max_bytes=8 * 1024 * 1024,
            default_retention_days=2,
            logger=logger,
            config_get=get_cfg_value,
        )
    except Exception as exc:
        logger.debug("Energy-Decision History konnte nicht geschrieben werden: %s", exc)

def heatpump_boost_targets_reached(wp_data, at_mittel, heizgrenze_temp, conf_wws, conf_www, conf_hz,
                                   *, config=None, wp_status=None):
    """Meldet das Zielende anhand der gültigen Temperaturkanäle."""
    data = wp_data or {}
    if heatpump_start_semantics(config) == HEATPUMP_START_SEMANTICS_SG_READY:
        temperatures = _heatpump_sg_ready_temperatures(data, wp_status)
        targets = {"ww": _safe_float(conf_www, 48.0), "hz": _safe_float(conf_hz, 32.0)}
        return bool(temperatures) and all(
            value >= targets[channel] - 0.2 for channel, value in temperatures.items()
        )
    if _safe_float(at_mittel, 20.0) > _safe_float(heizgrenze_temp, 10.0):
        ww_target = _safe_float(conf_wws, 50.0)
        ww_ist = data.get("Warmwasser_Ist", data.get("Warmwasser-Ist"))
        return ww_ist is not None and _safe_float(ww_ist, -99.0) >= (ww_target - 0.2)
    ww_ist = data.get("Warmwasser_Ist", data.get("Warmwasser-Ist"))
    hz_ist = data.get("Ruecklauf_Ist", data.get("Ruecklauf"))
    ww_ok = ww_ist is not None and _safe_float(ww_ist, -99.0) >= (_safe_float(conf_www, 48.0) - 0.2)
    hz_ok = hz_ist is not None and _safe_float(hz_ist, -99.0) >= (_safe_float(conf_hz, 32.0) - 0.2)
    return bool(ww_ok and hz_ok)

def idm_cooling_boost_allowed(wp_type, at_mittel, cooling_min_at):
    """Gate iDM cooling boost separately from the general heating boundary."""
    try:
        if int(wp_type) != 1:
            return True
    except (TypeError, ValueError):
        return True
    return _safe_float(at_mittel, -99.0) >= _safe_float(cooling_min_at, 23.0)

def idm_cooling_diagnostics(wp_type, wp_data, external_cooling_request=False):
    """Trennt iDM-interne Kühlung von einer externen EMS-Anforderung."""
    try:
        is_idm = int(wp_type) == 1
    except (TypeError, ValueError):
        is_idm = False

    data = wp_data if isinstance(wp_data, dict) else {}
    state_text = str(data.get("Betriebszustand") or "").strip().casefold()
    cooling_active = bool(is_idm and ("kühl" in state_text or "kuehl" in state_text))
    if isinstance(external_cooling_request, bool):
        external_request = bool(is_idm and external_cooling_request)
    else:
        external_request = bool(is_idm and _safe_int(external_cooling_request, 0))
    internal_cooling = bool(cooling_active and not external_request)
    if not is_idm:
        origin = "not_idm"
    elif external_request:
        origin = "external_request"
    elif internal_cooling:
        origin = "internal_control"
    else:
        origin = "off"
    return {
        "idm_cooling_active": cooling_active,
        "idm_external_cooling_request": external_request,
        "idm_internal_cooling": internal_cooling,
        "idm_cooling_origin": origin,
    }

def heatpump_live_float(wp_data, keys, default=0.0):
    """Return the first numeric heat-pump live value, ignoring missing/null sensors."""
    data = wp_data if isinstance(wp_data, dict) else {}
    for key in keys:
        if key not in data:
            continue
        value = data.get(key)
        if value is None or value == "":
            continue
        return _safe_float(value, default)
    return _safe_float(default, default)

def luxtronik_ww_command_request(
    target_ww_mode,
    target_ww_temp,
    wp_status,
    wp_data,
    last_ww_mode,
    last_ww_temp,
    time_since_last_ww_cmd,
    ww_boost_owner_recent,
    cooldown_s,
    blind_heartbeat_s,
    *,
    persistent_timer_target=False,
    timer_reduction_allowed=False,
):
    """Return the WW command that should be sent, or (None, None, None).

    Live SHI status is the primary source. Identical WW timer targets are not
    resent while the heat pump already reports the desired state.
    """
    if target_ww_mode is None or ww_boost_owner_recent:
        return None, None, None

    status = wp_status or {}
    data = wp_data or {}
    send_mode = target_ww_mode
    send_temp = target_ww_temp if target_ww_mode == 1 else None

    ww_satisfied_by_temp = False
    # Der Software-Timer besitzt auch nach Erreichen seinen Sollwert.
    # SHI-Modus 0 gäbe die interne Warmwasserregelung wieder frei.
    if target_ww_mode == 1 and target_ww_temp is not None and not persistent_timer_target:
        ww_ist = data.get("Warmwasser_Ist", data.get("Warmwasser-Ist"))
        if ww_ist is not None:
            ww_satisfied_by_temp = _safe_float(ww_ist, -99.0) >= _safe_float(target_ww_temp, 0.0)
            if ww_satisfied_by_temp:
                send_mode = 0
                send_temp = None

    last_mode_matches = last_ww_mode == send_mode
    last_temp_matches = (
        send_mode == 0
        or (
            last_ww_temp is not None
            and send_temp is not None
            and abs(_safe_float(last_ww_temp, -999.0) - _safe_float(send_temp, 999.0)) <= 0.05
        )
    )
    last_matches = bool(last_mode_matches and last_temp_matches)

    # Auch innerhalb des Schreib-Cooldowns darf der Timer einen noch
    # laufenden WW-Zyklus nicht durch einen niedrigeren Sollwert beenden.
    if persistent_timer_target and not timer_reduction_allowed and send_mode == 1:
        current_target = status.get("WW_Setpoint")
        if current_target is None:
            current_target = last_ww_temp
        if (current_target is not None and send_temp is not None
                and _safe_float(send_temp, 0.0) < _safe_float(current_target, 0.0) - 0.5):
            return None, None, None

    if time_since_last_ww_cmd < cooldown_s:
        if not last_matches:
            return send_mode, send_temp, "target_changed"
        return None, None, None

    if status.get("valid"):
        live_ww_mode = status.get("WW_Mode")
        live_ww_temp = status.get("WW_Setpoint")
        if send_mode == 0:
            if live_ww_mode != 0:
                if last_ww_mode == 0 and _safe_float(time_since_last_ww_cmd, 0.0) < 1800.0:
                    return None, None, None
                return send_mode, send_temp, "target_reached" if ww_satisfied_by_temp else "live_mismatch"
            return None, None, None

        if send_mode == 1 and live_ww_mode == 1 and live_ww_temp is not None and send_temp is not None:
            if (not (persistent_timer_target and timer_reduction_allowed)
                    and _safe_float(send_temp, 0.0) < (_safe_float(live_ww_temp, 0.0) - 0.5)):
                ww_ist = data.get("Warmwasser_Ist", data.get("Warmwasser-Ist"))
                if ww_ist is not None and _safe_float(ww_ist, -99.0) < (_safe_float(live_ww_temp, 0.0) - 0.5):
                    return None, None, None

        temp_mismatch = (
            live_ww_temp is None
            or abs(_safe_float(live_ww_temp, -999.0) - _safe_float(send_temp, 999.0)) > 0.5
        )
        if live_ww_mode != send_mode or temp_mismatch:
            return send_mode, send_temp, "live_mismatch"
        return None, None, None

    if not last_matches:
        return send_mode, send_temp, "target_changed"
    if time_since_last_ww_cmd >= blind_heartbeat_s:
        return send_mode, send_temp, "blind_heartbeat"
    return None, None, None


def luxtronik_ww_target_readback_confirmed(
    target_ww_mode,
    target_ww_temp,
    wp_status=None,
):
    """Bestätigt einen bereits ohne neuen Write erreichten WW-Rückfall."""

    status = wp_status if isinstance(wp_status, dict) else {}
    if status.get("valid") is not True or target_ww_mode is None:
        return False
    live_mode = normalize_luxtronik_shi_mode(
        status.get("SHI_WW_Mode", status.get("WW_Mode"))
    )
    target_mode = normalize_luxtronik_shi_mode(target_ww_mode)
    if target_mode == 0:
        return live_mode == 0
    if target_mode != 1 or live_mode != 1 or target_ww_temp is None:
        return False
    live_temp = status.get("SHI_WW_Setpoint", status.get("WW_Setpoint"))
    return bool(
        live_temp is not None
        and abs(
            _safe_float(live_temp, -999.0)
            - _safe_float(target_ww_temp, 999.0)
        )
        <= 0.5
    )


def heatpump_ww_timer_target_allowed(
    wp_type,
    automatic_heat_start_allowed,
    positive_signal_active,
    *,
    restart_block_left_s=0.0,
):
    """Trennt direkten Luxtronik-Zeitplan von budgetgebundenen Timer-Starts.

    Ein neuer automatischer Timer-Start (ohne laufendes positives Signal) ist
    ein Verdichterstart und wartet die Wiedereinschaltsperre ab. Ein bereits
    laufendes Signal darf der Timer weiter halten.
    """

    return bool(
        _safe_int(wp_type, -1) == 0
        or positive_signal_active
        or (
            automatic_heat_start_allowed
            and _safe_float(restart_block_left_s, 0.0) <= 0.0
        )
    )


# Warmwasser sofort: Grenzen des Nutzerbefehls (Luxtronik SHI).
MANUAL_WW_SOFORT_READBACK_GRACE_S = 60.0
MANUAL_WW_SOFORT_WRITE_BLOCK_ABORT_S = 300.0
MANUAL_WW_SOFORT_WRITE_FAILURE_ABORT = 5
MANUAL_WW_SOFORT_RECOMMAND_MAX = 3
# Warmwasser sofort an SG-Kontakten und iDM (zentraler Startweg): Diese Sperrgründe
# des Zyklus gehören zum Budget-Handshake und gelten nicht für den Nutzerbefehl.
# Jeder andere Grund (Nutzer-Aus, Sicherheits-/Herstellerschranke, eine Rücknahme
# oder Pause im selben Zyklus) hält den Start zurück.
MANUAL_WW_CENTRAL_START_IGNORED_BLOCK_REASONS = frozenset({
    "heatpump_start_rearm_pending",
    "luxtronik_ww_start_budget_expired",
})
# Speicherzustände des Storage Managers, in denen er alle externen Budgets sperrt
# (Notstrom/Inselbetrieb). Die Notstromreserve sperrt die Akkuentladung
# im Speicher; Nutzerbefehle dürfen aus dem Netz laufen. Der PV-Auftrag bleibt
# an das zentrale Budget und dessen Schutzart gebunden.


def manual_ww_central_actuator_for(wp, wp_type):
    """„Warmwasser sofort“ läuft an SG-Kontakten und bei iDM über den zentralen Startweg."""

    return bool(
        isinstance(wp, (StiebelIsgSgReady, ShellyHeatpump, IDMHeatpump))
        or (wp_type == 5 and isinstance(wp, DimplexHeatpump))
    )


def heatpump_emergency_power_veto(storage_state_name, notstrom_status):
    """Notstrom-/Inselbetrieb: kein Nutzer-Boost ohne Budget.

    Rückgabe ist der Grund ``emergency_power`` oder leer.
    Gewertet werden der E3DC-Notstromstatus (1 Notstrom, 4 Inselbetrieb) und
    der Speicherzustand aus dem frischen Budget des Storage Managers. Fehlen
    beide, gibt es keinen Beleg für ein Veto.
    """

    if _safe_int(notstrom_status, 0) in (1, 4):
        return "emergency_power"
    state = str(storage_state_name or "").strip()
    if state == "emergency_power":
        return "emergency_power"
    return ""
# Warmwasser sofort: 'Ziel erreicht' ist das reguläre Ende eines Warmwasser-Zyklus - Toleranz zur Solltemperatur und
# die Laufzustände, in denen kein Warmwasser-Zyklus mehr läuft. Die eingestellte Dauer bleibt die Obergrenze.
MANUAL_WW_SOFORT_TARGET_TOLERANCE_K = 0.5
MANUAL_WW_SOFORT_CYCLE_DONE_STATES = frozenset({"not_running", "other_domain"})
MANUAL_WW_SOFORT_SOURCE_RECOVERY_PRIORITY_TEXT = (
    "Warmwasser-Sofort (Nutzerbefehl) hat Vorrang vor Quell-Erholung"
)
MANUAL_WW_SOFORT_REASON_TEXT = {
    "expired": "Dauer abgelaufen",
    "target_reached": "Zieltemperatur erreicht",
    "user_stop": "vom Nutzer gestoppt",
    "hardware_or_source_protection": "Hardware-/Quellenschutz der Wärmepumpe",
    "source_recovery_pause": "Quell-Erholungspause",
    "write_not_allowed": "Schreibsperre (Live-Daten ungültig, Ferien-/Frostschutzmodus oder Anlaufwartezeit) länger als 5 min",
    "modbus_write_failed": "Modbus-Schreibfehler (5x in Folge)",
    "readback_not_confirmed": "Luxtronik übernimmt den SHI-Befehl nicht (nach Neubefehl weiterhin Modus 0)",
    "readback_lost_repeatedly": "SHI-Befehl wiederholt zurückgesetzt",
    # Warmwasser sofort: der WP-Regelblock läuft nicht -> niemand führt den Befehl aus (Flag bleibt, Anzeige 'angefordert').
    "automatic_off": "Wärmepumpen-Automatik aus",
    "manual_boost": "manueller Wärmepumpen-Boost aktiv",
    "heatpump_unavailable": "Wärmepumpe nicht verbunden",
}


def manual_ww_sofort_reason_text(reason):
    """Klartext eines WW-Sofort-Endegrunds für Log und Anzeige."""
    key = str(reason or "").strip()
    return MANUAL_WW_SOFORT_REASON_TEXT.get(key, key or "unbekannt")


MANUAL_WW_SOFORT_HOLD_TEXT = {
    "e3dc_live_gap": "keine gültigen E3DC-Livedaten",
    "restart_block": "Wiedereinschaltsperre nach Verdichterstillstand",
    "stop_until": "Sperrzeit nach einer Rücknahme",
}
MANUAL_WW_SOFORT_HOLD_KEYS = ("interrupted", "hold_reason", "resume_ts", "status_text")


def manual_ww_sofort_hold_annotation(state, hold, *, now_ts):
    """Meldet eine Rücknahme oder Sperre eines angeforderten WW-Sofort-Befehls ehrlich.

    ``hold`` ist die Zurückhaltung des Warmwasserkanals aus dem Kanalautomaten
    (``heatpump_channel_dispatch.hold.ww``). Der Befehl bleibt angefordert; der
    Zustand erhält ``interrupted``, den Grund und, falls bekannt, den frühesten
    Neustart (``status_text`` etwa „unterbrochen, Neustart ab 14:05“). Endet
    die Sperre erst mit oder nach dem Befehl (``until_ts`` des Zustands), gibt es
    keinen Neustart mehr: ``resume_ts`` bleibt leer, der Text meldet „kein
    Neustart vor Ablauf des Befehls“.
    """
    result = dict(state) if isinstance(state, dict) else {}
    for key in MANUAL_WW_SOFORT_HOLD_KEYS:
        result.pop(key, None)
    hold = hold if isinstance(hold, dict) else {}
    reason = str(hold.get("reason") or "").strip()
    if not reason or not (result.get("active") or result.get("pending")):
        return result
    until = _safe_float(hold.get("until_ts"), 0.0)
    resume = until if until > _safe_float(now_ts, 0.0) else None
    command_end = _safe_float(result.get("until_ts"), 0.0)
    text = "unterbrochen (%s)" % MANUAL_WW_SOFORT_HOLD_TEXT.get(reason, reason)
    if resume is not None and command_end > 0.0 and resume >= command_end:
        resume = None
        text += ", kein Neustart vor Ablauf des Befehls"
    elif resume is not None:
        text += ", Neustart ab %s" % datetime.fromtimestamp(resume).strftime("%H:%M")
    result.update({"interrupted": True, "hold_reason": reason,
                   "resume_ts": resume, "status_text": text})
    return result


def _manual_ww_sofort_readback(wp_status, now_ts, max_age_s):
    """Frische, typisierte SHI-WW-Rücklesung (Modus, Sollwert, Zeitstempel) oder valid=False."""
    status = wp_status if isinstance(wp_status, dict) else {}
    source_ts = _strict_storage_budget_ts(status.get("source_ts"))
    mode = normalize_luxtronik_shi_mode(status.get("SHI_WW_Mode", status.get("WW_Mode")))
    setpoint = status.get("WW_Setpoint")
    now_value = _safe_float(now_ts, 0.0)
    valid = bool(
        status.get("valid") is True
        and status.get("source_fresh") is True
        and source_ts is not None
        and 0.0 <= now_value - source_ts <= max(1.0, _safe_float(max_age_s, 45.0))
        and mode is not None
    )
    return {
        "valid": valid,
        "ts": source_ts if valid else 0.0,
        "mode": mode if valid else None,
        "setpoint": (
            _safe_float(setpoint, -999.0)
            if valid and setpoint is not None and not isinstance(setpoint, bool)
            else None
        ),
    }


def luxtronik_manual_ww_sofort_contract(
    state,
    *,
    flag_present,
    flag_ts,
    duration_s,
    now_ts,
    target_c,
    write_allowed,
    hard_stop_reason="",
    wp_status=None,
    last_cmd=None,
    other_write_ts=0.0,
    write_failures=0,
    timer_enabled=False,
    readback_max_age_s=45.0,
    readback_grace_s=MANUAL_WW_SOFORT_READBACK_GRACE_S,
    ww_ist_c=None,  # Warmwasser sofort: Warmwasser-Ist, Frische und Laufzustand entscheiden über das reguläre Ende
    ww_ist_fresh=False,
    ww_runtime_state="",
    target_tolerance_k=MANUAL_WW_SOFORT_TARGET_TOLERANCE_K,
    control_inactive_reason="",
):
    """Nutzerbefehl Warmwasser sofort (Luxtronik SHI) – ein Entscheider.

    Ziel ist SHI-Modus 1 mit der Boost-Solltemperatur für die konfigurierte Dauer ab Flag-Zeitpunkt, unabhängig vom
    PV-/Speicherbudget (der Budget-Handshake meldet den Bedarf nur als Speicherstützung). Reguläres Ende ist die
    erreichte Zieltemperatur (ww_ist_c frisch und mindestens target_c - target_tolerance_k und ww_runtime_state
    meldet keinen laufenden Warmwasser-Zyklus mehr -> Ereignis end/target_reached, Flag entfernt, genau einmal je
    Flag-Zeitstempel; fehlende oder veraltete Temperaturdaten beenden nie). Dieses reguläre
    Ende setzt einen BELEGTEN Warmwasser-Zyklus voraus - erst wenn in diesem Befehl einmal ww_runtime_state
    'ww_running' gemeldet hat (cycle_seen), darf die erreichte Temperatur beenden. Ohne Verdichterevidenz meldet
    der Laufzustand 'not_running', ohne etwas gemessen zu haben; ein bereits warmer Speicher hat nie einen Zyklus
    gezeigt. In beiden Fällen bleibt es beim bisherigen Ende. Sonst endet der Befehl durch
    Ablauf, Nutzer-Stopp (Flag entfernt) oder harte Schutzgründe (hard_stop_reason: Hardware-/Quellenschutz;
    Schreibsperre länger als MANUAL_WW_SOFORT_WRITE_BLOCK_ABORT_S; wiederholte Schreibfehler;
    Rücklesung nach dem Neubefehl weiterhin Modus 0). Rücklesungs-Karenz: eine Rücklesung Modus 0, deren Zeitstempel
    höchstens readback_grace_s nach dem letzten eigenen Befehl liegt (eigener WW-Befehl oder Direktschreibung anderer
    Pfade, other_write_ts), ist kein Verlust und hält weitere Befehle zurück (command_hold, deckungsgleich mit dem
    Verlustfenster; ohne Rücklesung hält ein passender eigener Befehl für die Karenz). Danach zählt eine frische
    Rücklesung Modus 0 als Verlust: genau ein Neubefehl (Ereignis readback_lost); bleibt die Rücklesung nach dessen
    Karenz auf 0, endet der Befehl (readback_not_confirmed). Eine Rücklesung Modus 1 mit Soll nach dem eigenen Befehl
    bestätigt sofort (readback_confirmed). Setzt eine eigene Direktschreibung eines anderen Regelpfads (other_write_ts
    jünger als der eigene WW-Befehl) den Kanal auf 0, folgt sofort ein Neubefehl (Ereignis channel_reset, einmal je
    Direktschreibung). control_inactive_reason (automatic_off | manual_boost | heatpump_unavailable) meldet, dass der
    WP-Regelblock nicht läuft: ein aktiver Befehl wird beendet (abort, Flag bleibt), ein angeforderter bleibt wartend.
    Ohne Schreibrecht wird nicht gestartet (wartend); der Zustand bleibt erhalten, bis die Sperre die Frist
    überschreitet. Nach dem Ende übernimmt der WW-Timer die Automatik; ohne Timer bleibt release_pending, bis einmal
    Modus 0 geschrieben oder zurückgelesen wurde.
    Rückgabe: active, target_ww_mode, target_ww_temp, until_ts, command_hold, readback_tolerated, release_pending,
    remove_flag, pending, events ([{event, reason}] mit start | end | abort | readback_lost | readback_confirmed),
    readback (Diagnose), state (persistieren und beim nächsten Aufruf übergeben).
    """
    prev = state if isinstance(state, dict) else {}
    now = _safe_float(now_ts, 0.0)
    duration = max(60.0, _safe_float(duration_s, 0.0))
    flag_at = _safe_float(flag_ts, 0.0) if flag_present else 0.0
    requested = bool(flag_at > 0.0 and now < flag_at + duration)
    expired = bool(flag_at > 0.0 and now >= flag_at + duration)
    target = _safe_float(target_c, 0.0)
    cmd = last_cmd if isinstance(last_cmd, dict) else {}
    cmd_ts = _safe_float(cmd.get("ts"), 0.0)
    cmd_mode = _safe_int(cmd.get("mode"), -1) if cmd.get("mode") is not None else -1
    cmd_matches = bool(
        cmd_mode == 1
        and cmd.get("temp") is not None
        and target > 0.0
        and abs(_safe_float(cmd.get("temp"), -999.0) - target) <= 0.5
    )
    grace = max(0.0, _safe_float(readback_grace_s, MANUAL_WW_SOFORT_READBACK_GRACE_S))
    own_ts = max(cmd_ts, _safe_float(other_write_ts, 0.0))
    readback = _manual_ww_sofort_readback(wp_status, now, readback_max_age_s)
    was_active = bool(prev.get("active"))
    stop_reason = str(hard_stop_reason or "").strip()
    control_reason = str(control_inactive_reason or "").strip()  # Warmwasser sofort
    timer = bool(timer_enabled)
    events = []
    remove_flag = False
    command_hold = False
    readback_tolerated = False
    # Warmwasser sofort: ein Warmwasser-Zyklus. Das Ziel gilt als erreicht, wenn die frische Isttemperatur die
    # Solltemperatur (abzüglich Toleranz) hält UND kein Warmwasser-Zyklus mehr läuft. Fehlende, veraltete oder
    # nicht domänengebundene Daten beenden nie - dann bleiben Ablauf, Nutzer-Stopp und die harten Schranken.
    ww_tolerance = max(0.0, _safe_float(target_tolerance_k, MANUAL_WW_SOFORT_TARGET_TOLERANCE_K))
    ww_ist = (
        _safe_float(ww_ist_c, -999.0)
        if ww_ist_c is not None and not isinstance(ww_ist_c, bool)
        else None
    )
    ww_runtime_now = str(ww_runtime_state or "").strip()
    # Warmwasser sofort: 'Ziel erreicht' setzt einen belegten Warmwasser-Zyklus voraus. Der Laufzustand meldet
    # 'not_running' auch dann, wenn gar keine Verdichterevidenz vorliegt - fehlende Daten sind keine Freigabe.
    # Erst wenn in diesem Befehl einmal 'ww_running' beobachtet wurde, darf die erreichte Temperatur beenden;
    # ein bereits warmer Speicher hält damit weiterhin den Sollwert bis zum Ablauf der Dauer.
    ww_cycle_seen = bool(was_active and (bool(prev.get("cycle_seen")) or ww_runtime_now == "ww_running"))
    ww_target_reached = bool(
        ww_cycle_seen
        and bool(ww_ist_fresh)
        and ww_ist is not None
        and ww_ist > -900.0
        and target > 0.0
        and ww_ist >= target - ww_tolerance
        and ww_runtime_now in MANUAL_WW_SOFORT_CYCLE_DONE_STATES
    )
    completed_flag_ts = _safe_float(prev.get("completed_flag_ts"), 0.0)
    new = {
        "active": False,
        "pending": False,
        "started_ts": 0.0,
        "until_ts": 0.0,
        "target_c": 0.0,
        "readback_confirmed": False,
        "recommand_pending": False,
        "recommand_total": 0,
        "write_blocked_since": 0.0,
        "channel_reset_ts": 0.0,
        "cycle_seen": False,  # Warmwasser sofort: in diesem Befehl wurde ein laufender WW-Zyklus beobachtet
        "completed_flag_ts": completed_flag_ts,  # Warmwasser sofort: genau ein Warmwasser-Zyklus je Flag-Zeitstempel
        "release_pending": bool(prev.get("release_pending")) and not timer,
        "last_event": str(prev.get("last_event") or ""),
        "last_event_reason": str(prev.get("last_event_reason") or ""),
        "last_event_ts": _safe_float(prev.get("last_event_ts"), 0.0),
    }

    def keep_active():
        new.update({
            "active": True,
            "pending": False,
            "started_ts": _safe_float(prev.get("started_ts"), 0.0) or flag_at,
            "until_ts": flag_at + duration,
            "target_c": target,
            "readback_confirmed": bool(prev.get("readback_confirmed")),
            "recommand_pending": bool(prev.get("recommand_pending")),
            "recommand_total": max(0, _safe_int(prev.get("recommand_total"), 0)),
            "write_blocked_since": 0.0,
            "channel_reset_ts": _safe_float(prev.get("channel_reset_ts"), 0.0),
            "cycle_seen": ww_cycle_seen,  # Warmwasser sofort: belegter Warmwasser-Zyklus dieses Befehls
            "release_pending": False,
        })

    def finish(event, why):
        new.update({
            "active": False,
            "pending": False,
            "started_ts": 0.0,
            "until_ts": 0.0,
            "target_c": 0.0,
            "readback_confirmed": False,
            "recommand_pending": False,
            "recommand_total": 0,
            "write_blocked_since": 0.0,
            "channel_reset_ts": 0.0,
            "release_pending": not timer,
            "last_event": event,
            "last_event_reason": why,
            "last_event_ts": now,
        })
        events.append({"event": event, "reason": why})

    if was_active:
        if not flag_present:
            finish("end", "user_stop")
        elif expired:
            finish("end", "expired")
            remove_flag = True
        elif control_reason:
            # Warmwasser sofort: der WP-Regelblock läuft nicht (Automatik aus, manueller WP-Boost, keine Wärmepumpe) -
            # niemand führt den Befehl aus: ehrlich beenden; das Flag bleibt (Anzeige 'angefordert', Neustart mit der Automatik).
            finish("abort", control_reason)
        elif stop_reason:
            finish("abort", stop_reason)
            remove_flag = True
        elif ww_target_reached:
            # Warmwasser sofort: reguläres Ende - der Warmwasser-Zyklus ist fertig (Ziel erreicht, kein Zyklus mehr).
            # Die eingestellte Dauer ist nur die Obergrenze; das Flag wird entfernt, danach übernimmt die Automatik.
            finish("end", "target_reached")
            remove_flag = True
            new["completed_flag_ts"] = flag_at
        elif _safe_int(write_failures, 0) >= MANUAL_WW_SOFORT_WRITE_FAILURE_ABORT:
            finish("abort", "modbus_write_failed")
            remove_flag = True
        elif not write_allowed:
            since = _safe_float(prev.get("write_blocked_since"), 0.0) or now
            if now - since >= MANUAL_WW_SOFORT_WRITE_BLOCK_ABORT_S:
                finish("abort", "write_not_allowed")
                remove_flag = True
            else:
                keep_active()
                new["write_blocked_since"] = since
        else:
            keep_active()
            # Warmwasser sofort: Halten und Verlustfenster sind deckungsgleich. Eine Rücklesung Modus 0 innerhalb der Karenz
            # nach dem letzten eigenen Befehl wird toleriert UND hält weitere Befehle zurück; erst der festgestellte Verlust
            # (Rücklesung jünger als own_ts + Karenz) gibt genau einen Neubefehl frei. Ohne Rücklesung hält der eigene
            # passende Befehl für die Karenz (Blind-Heartbeat bleibt).
            command_hold = bool(cmd_matches and (now - cmd_ts) < grace)
            other_ts = _safe_float(other_write_ts, 0.0)
            channel_reset = bool(cmd_matches and other_ts > cmd_ts)
            if cmd_matches and readback["valid"]:
                readback_matches = bool(
                    readback["mode"] == 1
                    and readback["setpoint"] is not None
                    and abs(readback["setpoint"] - target) <= 0.5
                )
                if readback_matches and readback["ts"] >= own_ts:
                    # Bestätigung unabhängig von der Karenz: die Rücklesung nach dem eigenen Befehl zeigt den Zielzustand.
                    if not new["readback_confirmed"]:
                        events.append({"event": "readback_confirmed", "reason": "shi_mode_1"})
                    new["readback_confirmed"] = True
                    new["recommand_pending"] = False
                elif readback["mode"] == 0:
                    if readback["ts"] > own_ts + grace:
                        if new["recommand_pending"]:
                            finish("abort", "readback_not_confirmed")
                            remove_flag = True
                        elif new["recommand_total"] >= MANUAL_WW_SOFORT_RECOMMAND_MAX:
                            finish("abort", "readback_lost_repeatedly")
                            remove_flag = True
                        else:
                            new["readback_confirmed"] = False
                            new["recommand_pending"] = True
                            new["recommand_total"] += 1
                            events.append({"event": "readback_lost", "reason": "shi_mode_0_after_grace"})
                        command_hold = False
                    elif channel_reset and readback["ts"] >= other_ts:
                        # Eigene Direktschreibung eines anderen Regelpfads hat den WW-Kanal auf 0 gesetzt: kein Verlust,
                        # sofort ein Neubefehl (eine Schreibrunde je Übergang), Ereignis einmal je Direktschreibung.
                        readback_tolerated = True
                        command_hold = False
                        if new["channel_reset_ts"] != other_ts:
                            new["channel_reset_ts"] = other_ts
                            new["readback_confirmed"] = False
                            events.append({"event": "channel_reset", "reason": "own_direct_write"})
                    else:
                        readback_tolerated = True
                        command_hold = True
    elif requested and flag_at > 0.0 and completed_flag_ts == flag_at:
        # Warmwasser sofort: dieser Nutzerbefehl ist mit erreichter Zieltemperatur bereits beendet (genau einmal).
        # Liegt das Flag noch (Entfernen fehlgeschlagen), wird es weiter angefordert, aber nicht neu gestartet.
        remove_flag = True
    elif requested:
        if control_reason:
            new["pending"] = True  # Warmwasser sofort: wartend, bis der WP-Regelblock wieder läuft (kein Start, kein Ereignis)
        elif stop_reason:
            finish("abort", stop_reason)
            remove_flag = True
        elif not write_allowed:
            since = _safe_float(prev.get("write_blocked_since"), 0.0) or now
            if now - since >= MANUAL_WW_SOFORT_WRITE_BLOCK_ABORT_S:
                finish("abort", "write_not_allowed")
                remove_flag = True
            else:
                new["pending"] = True
                new["write_blocked_since"] = since
        else:
            new.update({
                "active": True,
                "pending": False,
                "started_ts": flag_at,
                "until_ts": flag_at + duration,
                "target_c": target,
                "release_pending": False,
                "last_event": "start",
                "last_event_reason": "",
                "last_event_ts": now,
            })
            events.append({"event": "start", "reason": "user_command"})
            command_hold = bool(cmd_matches and (now - cmd_ts) < grace)
    elif expired:
        remove_flag = True

    if new["release_pending"] and not new["active"]:
        if (
            timer
            or (readback["valid"] and readback["mode"] == 0)
            or (cmd_mode == 0 and cmd_ts > 0.0 and cmd_ts >= new["last_event_ts"])
        ):
            new["release_pending"] = False
    active = bool(new["active"])
    return {
        "active": active,
        "target_ww_mode": 1 if active else None,
        "target_ww_temp": target if active else None,
        "until_ts": new["until_ts"],
        "command_hold": bool(active and command_hold),
        "readback_tolerated": bool(active and readback_tolerated),
        "release_pending": bool(new["release_pending"]),
        "remove_flag": remove_flag,
        "pending": bool(new["pending"]),
        "events": events,
        "readback": readback,
        "state": new,
    }


def heatpump_start_reservation_duration_s(wp_type, shelly_sg_ip="", sg_ready_output=False, config=None):
    """Kompatible Schnittstelle zur gemeinsamen Startsemantik."""
    cfg = dict(config or {}, wp_type=wp_type)
    if shelly_sg_ip or "shelly_sg_ip" not in cfg:
        cfg["shelly_sg_ip"] = shelly_sg_ip
    return _heatpump_start_reservation_duration_s(cfg, sg_ready_output=sg_ready_output)


_LUXTRONIK_TIMER_BUDGET_WITHDRAWAL_REASONS = frozenset({
    "typed_demand_ended",
    "price_or_predump_stop",
    "pv_budget_deficit_stop",
    "luxtronik_ww_start_budget_expired",
})


def luxtronik_timer_hard_blocked(
    positive_output_blocked,
    block_reasons,
    *,
    force_pause=False,
):
    """Trennt Safety-/Nutzer-Vetos vom reinen Ende eines Wärmebudgets.

    Nur bekannte Budget-Rücknahmekanten dürfen den normalen Luxtronik-Timer
    weiterlaufen lassen. Unbekannte Gründe bleiben fail-closed.
    """

    if force_pause:
        return True
    if not positive_output_blocked:
        return False
    reasons = {
        str(reason or "").strip()
        for reason in (block_reasons or [])
        if str(reason or "").strip()
    }
    return bool(
        not reasons
        or not reasons.issubset(_LUXTRONIK_TIMER_BUDGET_WITHDRAWAL_REASONS)
    )


def luxtronik_ww_budget_target(
    *,
    timer_enabled,
    timer_target_c,
    boost_requested,
    authorized_heatpump_budget_w,
    boost_permission_active=False,
    boost_target_c,
    fallback_target_c,
    hard_blocked=False,
):
    """Projiziert Budget auf Luxtronik-Solltemperatur, niemals auf Leistung.

    Der Timer ist die normale, budgetunabhängige Solltemperatur. Eine Anhebung
    benötigt die ausdrückliche Start- oder geschützte Haltefreigabe. Bereits
    laufende Leistung ist Verbrauchsbuchung und erzeugt keine neue Freigabe.
    """

    if hard_blocked:
        return {
            "mode": 0,
            "target_c": fallback_target_c,
            "budget_boost_active": False,
            "boost_target_active": False,
            "boost_permission_active": False,
            "timer_active": False,
        }
    budget_boost_active = bool(
        boost_requested
        and boost_permission_active is True
        and type(authorized_heatpump_budget_w) is int
        and authorized_heatpump_budget_w > 0
    )
    boost_target_active = bool(
        boost_requested
        and boost_permission_active is True
    )
    if boost_target_active:
        return {
            "mode": 1,
            "target_c": boost_target_c,
            "budget_boost_active": budget_boost_active,
            "boost_target_active": True,
            "boost_permission_active": boost_permission_active is True,
            "timer_active": bool(timer_enabled),
        }
    if timer_enabled and timer_target_c is not None:
        return {
            "mode": 1,
            "target_c": timer_target_c,
            "budget_boost_active": False,
            "boost_target_active": False,
            "boost_permission_active": False,
            "timer_active": True,
        }
    return {
        "mode": None,
        "target_c": None,
        "budget_boost_active": False,
        "boost_target_active": False,
        "boost_permission_active": False,
        "timer_active": False,
    }


def luxtronik_direct_setpoint_permission(
    wp_type,
    central_permission,
    held_permission,
    demand_class,
    *,
    force_pause=False,
    hard_blocked=False,
    ww_runtime_state="unknown",
    minimum_signal_hold_active=False,
):
    """Bindet den direkten 55-°C-Setpoint an Grant oder sicheren Hold.

    Der erste Modbus-Sollwert darf unmittelbar aus dem frischen boolschen
    Storage-Grant entstehen. Nach dem Write hält ausschließlich der lokale,
    safety-geprüfte Signalzustand die Freigabe; ein Prozessneustart kann ihn
    daher nicht blind wiederherstellen. Nach Ende der Mindesthaltezeit trägt
    ein Heizlauf oder Stillstand keine weitere Warmwasser-Anhebung. Ein echter
    Warmwasserzyklus und unklare physische Zustände bleiben geschützt.
    """

    boost_demand = str(demand_class or "none").strip().casefold() in {
        "pv_surplus",
        "pre_dump",
        "market_price",
        "price",
        "ww_immediate_manual",
    }
    return bool(
        _safe_int(wp_type, -1) == 0
        and boost_demand
        and not force_pause
        and not hard_blocked
        and (
            central_permission is True
            or (
                held_permission is True
                and (
                    minimum_signal_hold_active is True
                    or ww_runtime_state in ("ww_running", "unknown")
                )
            )
        )
    )


def heatpump_budget_withdrawal_readback(ctx, now_ts=None):
    """Normalisiert ausschließlich frisch bestätigte SG-Normal-Readbacks.

    Ein Sollzustand, eine fehlende Rückmeldung oder eine veraltete Rückmeldung
    gilt ausdrücklich nicht als Rücknahme einer zuvor angebotenen
    Verbraucher-Budgetlease. Der Storage Manager darf damit nur Budget
    freigeben; Eigentümer des SG-/Boost-Aktors bleibt der Energy Manager.
    """

    source = ctx if isinstance(ctx, dict) else {}
    config = (
        source.get("current_config")
        if isinstance(source.get("current_config"), dict)
        else {}
    )
    current_ts = time.time() if now_ts is None else _safe_float(now_ts, 0.0)
    max_age_s = max(
        1.0,
        _safe_float(config.get("consumer_acceptance_evidence_max_age_s"), 45.0),
    )
    wp_obj = source.get("wp")
    candidates = []

    def append_candidate(provider, state, readback_ts, confirmed, normal, origin):
        timestamp = _safe_float(readback_ts, 0.0)
        fresh = bool(
            current_ts > 0.0
            and timestamp > 0.0
            and 0.0 <= current_ts - timestamp <= max_age_s
        )
        if confirmed is True and fresh:
            candidates.append({
                "provider": provider,
                "state": state,
                "ts": timestamp,
                "normal": bool(normal),
                "source": str(origin or provider),
            })

    wp_status = (
        source.get("wp_status")
        if isinstance(source.get("wp_status"), dict)
        else {}
    )
    wp_type = source.get("wp_type")
    luxtronik_hz_mode = wp_status.get("SHI_HZ_Mode")
    luxtronik_ww_mode = wp_status.get("SHI_WW_Mode")
    luxtronik_source_age_s = _safe_float(
        wp_status.get("source_age_s"),
        -1.0,
    )
    luxtronik_status_typed = bool(
        type(wp_type) is int
        and wp_type == 0
        and wp_status.get("valid") is True
        and wp_status.get("source_fresh") is True
        and type(luxtronik_hz_mode) is int
        and type(luxtronik_ww_mode) is int
        and 0.0 <= luxtronik_source_age_s <= max_age_s
    )
    if luxtronik_status_typed:
        append_candidate(
            "luxtronik",
            {
                "SHI_HZ_Mode": luxtronik_hz_mode,
                "SHI_WW_Mode": luxtronik_ww_mode,
            },
            wp_status.get("source_ts"),
            True,
            bool(
                # Luxtronik-SHI: 0 bedeutet in beiden Auftragskanälen
                # „keine Beeinflussung“. Das ist nicht die generische
                # vierstufige SG-Ready-Codierung aus Heat/policy.py.
                luxtronik_hz_mode == 0
                and luxtronik_ww_mode == 0
            ),
            "luxtronik_shi_confirmed_readback",
        )

    # Der direkte PV-Auftrag kann in einen bestätigten normalen WW-Sollwert
    # zurückkehren, dessen SHI-Modus weiterhin 1 ist. Nur die eigene,
    # vollständig rückgelesene Kanalrücknahme belegt dann sein Ende.
    pv_contract = source.get("heatpump_pv_contract")
    pv_contract = pv_contract if isinstance(pv_contract, dict) else {}
    pv_command = pv_contract.get("command")
    pv_command = pv_command if isinstance(pv_command, dict) else {}
    pv_channels = pv_command.get("channels")
    pv_channels = pv_channels if isinstance(pv_channels, dict) else {}
    pv_completion = pv_command.get("channel_completion")
    pv_completion = pv_completion if isinstance(pv_completion, dict) else {}
    pv_readbacks = []
    identity_bound = bool(
        isinstance(pv_contract.get("request_id"), str) and pv_contract["request_id"]
        and type(pv_contract.get("revision")) is int and pv_contract["revision"] >= 0
        and pv_command.get("request_id") == pv_contract["request_id"]
        and type(pv_command.get("revision")) is int
        and pv_command["revision"] == pv_contract["revision"]
    )
    if (luxtronik_status_typed and identity_bound
            and pv_command.get("withdrawal_confirmed") is True
            and pv_command.get("withdrawal_requested") is True
            and pv_channels and set(pv_channels).issubset({"hz", "ww"})):
        for name, channel in pv_channels.items():
            completed = pv_completion.get(name)
            if not isinstance(channel, dict) or type(channel.get("active")) is not bool:
                pv_readbacks = []
                break
            if channel["active"] is False:
                continue
            completed = completed if isinstance(completed, dict) else {}
            times = [_luxtronik_pv_number(completed.get(key)) for key in (
                "prepared_ts", "issued_ts", "withdraw_requested_ts", "withdraw_ack_ts", "withdraw_readback_ts")]
            source_ts = _luxtronik_pv_number(wp_status.get("source_ts"))
            ordered = bool(all(value is not None for value in times) and source_ts is not None
                and 0 < times[0] <= times[1] <= times[2] <= times[3] < times[4] <= source_ts <= current_ts
                and 0 <= current_ts - times[3] <= max_age_s
                and 0 <= current_ts - times[4] <= max_age_s)
            if not (ordered and completed.get("terminal") is True
                    and completed.get("reason") == "withdrawal_readback_confirmed"
                    and completed.get("request_id") == pv_command["request_id"]
                    and type(completed.get("revision")) is int
                    and completed["revision"] == pv_command["revision"]):
                pv_readbacks = []
                break
            pv_readbacks.append(times[4])
    if pv_readbacks:
        append_candidate("luxtronik_pv_channels", pv_command["request_id"],
            max(pv_readbacks), True, True,
            "luxtronik_pv_withdrawal_readback_confirmed")

    dimplex_state = source.get("dimplex_sg_readback_state")
    append_candidate(
        "dimplex",
        dimplex_state,
        source.get("dimplex_sg_readback_ts"),
        source.get("dimplex_sg_readback_confirmed"),
        type(dimplex_state) is int and dimplex_state == DimplexHeatpump.SG_NORMAL,
        source.get("dimplex_sg_readback_source"),
    )

    shelly_state = source.get(
        "shelly_sg_readback_state",
        getattr(wp_obj, "last_live_sg_state", None) if wp_obj else None,
    )
    shelly_ts = source.get(
        "shelly_sg_readback_ts",
        getattr(wp_obj, "last_live_sg_ts", 0.0) if wp_obj else 0.0,
    )
    shelly_confirmed = source.get("shelly_sg_readback_confirmed")
    if type(shelly_confirmed) is not bool:
        shelly_confirmed = bool(type(shelly_state) is bool and _safe_float(shelly_ts, 0.0) > 0.0)
    append_candidate(
        "shelly",
        shelly_state,
        shelly_ts,
        shelly_confirmed,
        shelly_state is False,
        source.get("shelly_sg_readback_source")
        or "shelly_relay_confirmed_readback",
    )

    if isinstance(wp_obj, StiebelIsgSgReady):
        stiebel_evidence = wp_obj.actuator_readback_evidence()
        stiebel_input1 = stiebel_evidence.get("input1")
        append_candidate(
            "stiebel_isg",
            stiebel_input1,
            stiebel_evidence.get("ts"),
            bool(stiebel_evidence.get("valid") is True and type(stiebel_input1) is int),
            stiebel_input1 == 0,
            "stiebel_isg_modbus_readback",
        )

    if not candidates:
        return {
            "schema_version": "heatpump_budget_withdrawal_readback_v1",
            "confirmed": False,
            "state_confirmed": False,
            "active": False,
            "ts": 0.0,
            "source": "",
            "provider": "none",
            "state": None,
            "reason": "no_fresh_confirmed_readback",
        }
    latest = next((item for item in candidates if item["provider"] == "luxtronik_pv_channels"),
                  max(candidates, key=lambda item: item["ts"]))
    return {
        "schema_version": "heatpump_budget_withdrawal_readback_v1",
        "confirmed": bool(latest["normal"]),
        "state_confirmed": True,
        "active": not bool(latest["normal"]),
        "ts": float(latest["ts"]),
        "source": str(latest["source"]),
        "provider": str(latest["provider"]),
        "state": latest["state"],
        "reason": "confirmed_sg_normal" if latest["normal"] else "confirmed_non_normal_state",
    }


def heatpump_season_diagnostic(ctx):
    """Veröffentlicht die Saisonwerte der Regelung, ohne deren Entscheidung zu ändern."""
    data = ctx.get("wp_data") if isinstance(ctx.get("wp_data"), dict) else {}
    config = ctx.get("current_config") if isinstance(ctx.get("current_config"), dict) else {}
    outside = _luxtronik_pv_number(ctx.get("at_mittel"))
    limit = _luxtronik_pv_number(ctx.get("HEIZGRENZE_TEMP"))
    mean = _luxtronik_pv_number(data.get("Aussentemp_Mittel"))
    measured = mean if mean is not None else _luxtronik_pv_number(data.get("Aussentemp"))
    valid = bool(
        ctx.get("wp_live_fresh") and outside is not None and measured is not None
        and outside == measured and limit is not None
        and _luxtronik_pv_number(config.get("heizgrenze_temp")) is not None
    )
    return {
        "season": ("summer" if outside > limit else "winter") if valid else None,
        "season_at_mittel_c": outside if valid else None,
        "season_heating_limit_c": limit if valid else None,
        "season_valid": valid,
        "season_temperature_source": ("mittel" if mean is not None else "momentan") if valid else None,
        "season_reason": None if valid else "temperature_or_heating_limit_missing_or_stale",
    }


def build_energy_decision_record(ctx):
    """Build one Energy-R5 record with safe defaults for missing heat pumps."""
    ctx = ctx or {}
    now_obj = ctx.get("now")
    record_ts = _safe_int(ctx.get("record_ts", time.time()), int(time.time()))
    record_time = ctx.get("record_time")
    if not record_time:
        if isinstance(now_obj, datetime):
            record_time = now_obj.isoformat(timespec="seconds")
        else:
            record_time = datetime.fromtimestamp(record_ts).isoformat(timespec="seconds")

    wp_data = ctx.get("wp_data") if isinstance(ctx.get("wp_data"), dict) else {}
    wp_status = ctx.get("wp_status") if isinstance(ctx.get("wp_status"), dict) else {}
    heatpump_pause_request = ctx.get("heatpump_pause_request") if isinstance(ctx.get("heatpump_pause_request"), dict) else {}
    consumer_allocations = ctx.get("consumer_allocations") if isinstance(ctx.get("consumer_allocations"), dict) else {}
    cycle_actions = ctx.get("cycle_actions") if isinstance(ctx.get("cycle_actions"), list) else []
    local_autonomy_blocked = ctx.get("local_autonomy_blocked")
    if not isinstance(local_autonomy_blocked, list):
        local_autonomy_blocked = []

    predump_heatpump_active = bool(ctx.get("predump_heatpump_active", False))
    predump_heatpump_hold_active = bool(ctx.get("predump_heatpump_hold_active", False))
    price_boost_active = bool(ctx.get("price_boost_active", False))
    market_plan_heatpump_active = bool(
        ctx.get("market_plan_heatpump_active", ctx.get("market_heatpump_active", False))
    )
    market_plan_release = ctx.get("market_heatpump_release") if isinstance(ctx.get("market_heatpump_release"), dict) else {}
    market_plan_action = ctx.get("market_plan_action", market_plan_release.get("action"))
    market_plan_reason = ctx.get("market_plan_reason", market_plan_release.get("reason"))
    legacy_price_heatpump_active = bool(ctx.get("legacy_price_heatpump_active", False))
    pv_pause_active = bool(ctx.get("pv_pause_active", False))
    pv_pause_owner = str(ctx.get("pv_pause_owner") or "none")
    manual_heatpump_active = bool(ctx.get("manual_heatpump_active", False))
    manual_ww_boost_active_export = bool(ctx.get("manual_ww_boost_active_export", False))
    boost_active = bool(ctx.get("boost_active", False))
    source_recovery_pause_requested = bool(ctx.get("source_recovery_pause_requested", False))
    source_recovery_pause_latched = bool(ctx.get("source_recovery_pause_latched", False))
    source_recovery_pause_blocks_boost = bool(ctx.get("source_recovery_pause_blocks_boost", False))
    source_recovery_heat_budget_override = bool(ctx.get("source_recovery_heat_budget_override", False))
    predump_heatpump_targets_reached = bool(ctx.get("predump_heatpump_targets_reached", False))
    predump_heatpump_protect_block = bool(ctx.get("predump_heatpump_protect_block", False))
    heat_policy_record = ctx.get("heat_policy_export") if isinstance(ctx.get("heat_policy_export"), dict) else {}
    heatpump_budget_withdrawal = heatpump_budget_withdrawal_readback(
        ctx,
        # Für Frischeprüfungen die Producer-Zeit nicht auf ganze Sekunden
        # kürzen: Ein bestätigter Readback aus demselben Wandzeit-Sekundenfeld
        # darf dadurch nicht fälschlich als „aus der Zukunft“ verworfen werden.
        now_ts=_safe_float(ctx.get("record_ts"), time.time()),
    )
    # Schutzreste müssen vor der Rücknehmbarkeit feststehen. Fehlende
    # Evidenz ist kein abgelaufener Halt und bleibt als null sichtbar.
    ww_remaining_s = _luxtronik_pv_number(ctx.get("ww_cycle_min_runtime_remaining_s"))
    if ww_remaining_s is not None and ww_remaining_s < 0.0:
        ww_remaining_s = None
    signal_window = ctx.get("heatpump_positive_signal_window")
    signal_window = signal_window if isinstance(signal_window, dict) else {}
    protection_evidence_valid = bool(
        ww_remaining_s is not None and ww_remaining_s >= 0.0
        and type(signal_window.get("minimum_signal_hold_active")) is bool
        and type(signal_window.get("normal_release_allowed")) is bool
    )
    wp_obj = ctx.get("wp")
    idm_cooling_diag = idm_cooling_diagnostics(
        ctx.get("wp_type", -1),
        wp_data,
        getattr(wp_obj, "curr_ext_khl", False) if wp_obj else False,
    )

    decision_state = "beobachtet"
    decision_reason = "Keine aktive Wärmefreigabe"
    observed_wp_power_w, heatpump_power_known, heatpump_accepting_power = heatpump_power_observation(
        wp_data,
        wp_status,
    )
    heatpump_source_ts = heatpump_native_source_timestamp(wp_status)
    heatpump_source_fresh = bool(
        wp_status.get("valid") is True
        and wp_status.get("source_fresh") is True
        and heatpump_source_ts is not None
    )
    heatpump_budget_readiness = heatpump_budget_request_readiness(ctx)
    if predump_heatpump_active:
        decision_state = "predump_waerme_hold" if predump_heatpump_hold_active else "predump_waerme_start"
        decision_reason = "Pre-Dump gibt Wärmepumpe frei; Mindestlaufzeit schützt vor kurzem Takten"
    elif price_boost_active:
        decision_state = "preis_waerme_aktiv" if heatpump_accepting_power else "preis_waerme_budget_frei"
        if market_plan_heatpump_active:
            decision_reason = (
                "Marktvertrag aktiv; Wärmepumpe nimmt Leistung an"
                if heatpump_accepting_power
                else (
                    "Marktvertrag bietet Wärmebudget an; Wärmepumpe nimmt aktuell keine Leistung auf"
                    if heatpump_power_known
                    else "Marktvertrag bietet Wärmebudget an; Leistungsaufnahme wird für diesen Freigabepfad nicht gemessen"
                )
            )
        else:
            decision_reason = (
                "Preis-/Tariffenster aktiv; Wärmepumpe nimmt Leistung an"
                if heatpump_accepting_power
                else (
                    "Preis-/Tariffenster bietet Wärmebudget an; Wärmepumpe nimmt aktuell keine Leistung auf"
                    if heatpump_power_known
                    else "Preis-/Tariffenster bietet Wärmebudget an; Leistungsaufnahme wird für diesen Freigabepfad nicht gemessen"
                )
            )
    elif pv_pause_active:
        decision_state = "waerme_pause"
        decision_reason = (
            str(heatpump_pause_request.get("reason") or "Quell-Erholung aktiv; Wärmepumpe wird wegen Preis/PV-Strategie gehalten")
            if source_recovery_pause_requested or pv_pause_owner == "source_recovery_heatpump"
            else "Quell-Erholung aktiv; Wärmepumpe wird wegen Preis/PV-Strategie gehalten"
        )
    elif manual_heatpump_active or manual_ww_boost_active_export:
        decision_state = "manuelle_waermefreigabe"
        decision_reason = "Manuelle Wärmefreigabe aktiv"
    elif boost_active:
        decision_state = "pv_waerme_aktiv" if heatpump_accepting_power else "pv_waerme_budget_frei"
        decision_reason = (
            "PV-/Budget-Freigabe aktiv; Wärmepumpe nimmt Leistung an"
            if heatpump_accepting_power
            else (
                "PV-/Budget-Freigabe angeboten; Wärmepumpe nimmt aktuell keine Leistung auf"
                if heatpump_power_known
                else "PV-/Budget-Freigabe aktiv; SG-Ready-/Freigabekontakt gesetzt, Leistungsaufnahme wird nicht gemessen"
            )
        )
    elif predump_heatpump_targets_reached:
        decision_state = "zieltemperatur_erreicht"
        decision_reason = "Pre-Dump-Wärmefreigabe blockiert: Zieltemperaturen erreicht"
    elif predump_heatpump_protect_block:
        decision_state = "wq_schutz"
        decision_reason = "Wärmefreigabe blockiert: Wärmequelle zu kalt"

    if ((ctx.get("heatpump_soc_state") or {}).get("below_stop_threshold")
            and not (ctx.get("heatpump_soc_state") or {}).get("overridden_by")
            and ctx.get("AUTO_MODE", 1) == 1
            and "manual_user_off" not in (ctx.get("heatpump_positive_output_block_reasons") or [])):
        decision_reason = (ctx["heatpump_soc_state"].get("text") or decision_reason)

    predump_heatpump_hold_until = _safe_float(ctx.get("predump_heatpump_hold_until", 0.0), 0.0)
    heatpump_budget_w = ctx.get("heatpump_budget_w")
    PREDUMP_HEATPUMP_MIN_RUNTIME_MIN = _safe_float(ctx.get("PREDUMP_HEATPUMP_MIN_RUNTIME_MIN", 60.0), 60.0)

    record = {
        "ts": record_ts,
        "time": record_time,
        "service": "energy_manager",
        "decision": {
            "state": decision_state,
            "reason": decision_reason,
            "price_action": ctx.get("price_action", "NONE"),
            "boost_active": bool(boost_active),
            "price_boost_active": bool(price_boost_active),
            "market_plan_heatpump_active": bool(market_plan_heatpump_active),
            "market_plan_action": market_plan_action,
            "market_plan_reason": market_plan_reason,
            "legacy_price_heatpump_active": bool(legacy_price_heatpump_active),
            "pv_pause_active": bool(pv_pause_active),
            "pv_pause_owner": pv_pause_owner,
            "pre_pause_active": bool(ctx.get("pre_pause_active", False)),
            "heatpump_boost_owner": ctx.get("heatpump_boost_owner", "none"),
            "source_recovery_pause_requested": bool(source_recovery_pause_requested),
            "source_recovery_pause_allowed": bool(ctx.get("source_recovery_pause_allowed", False)),
            "source_recovery_pause_latched": bool(source_recovery_pause_latched),
            "source_recovery_pause_blocks_boost": bool(source_recovery_pause_blocks_boost),
            "source_recovery_heat_budget_override": bool(source_recovery_heat_budget_override),
            "source_recovery_release_reason": ctx.get("source_recovery_release_reason", ""),
            "source_recovery_release": copy.deepcopy(ctx.get("source_recovery_release") or {}),
            "source_recovery_history_allowed": bool(ctx.get("source_recovery_history_allowed", False)),
            "source_recovery_history_reason": ctx.get("source_recovery_history_reason", ""),
            "source_recovery_compressor_off_before_s": ctx.get("source_recovery_compressor_off_before_s"),
            "source_recovery_planned_pause_s": _safe_float(ctx.get("source_recovery_planned_pause_s", 0.0), 0.0),
            "storage_manager_owns_energy": bool(ctx.get("storage_manager_owns_energy", True)),
            "energy_autonomy_allowed": bool(ctx.get("energy_autonomy_allowed", False)),
            "local_autonomy_blocked": local_autonomy_blocked,
            "actions": cycle_actions[-8:],
            **({"heat_tariff_shift": copy.deepcopy(ctx["heat_tariff_shift"])}
               if ctx.get("heat_tariff_shift") else {}),
            "heat_policy": {
                "target_state": heat_policy_record.get("target_state"),
                "sg_ready_state": heat_policy_record.get("sg_ready_state"),
                "available_budget_w": heat_policy_record.get("available_budget_w"),
                "block_reason": heat_policy_record.get("block_reason"),
                "owner": heat_policy_record.get("owner"),
                "runtime_enabled": heat_policy_record.get("runtime_enabled"),
            },
        },
        "inputs": {
            "grid_w": _safe_int(ctx.get("grid", 0)),
            "bat_w": _safe_int(ctx.get("bat", 0)),
            "soc": heatpump_valid_soc(ctx.get("heatpump_soc_value", ctx.get("soc"))),
            "current_price_ct": _safe_float(ctx.get("current_price", 99.9), 99.9),
            "storage_state": ctx.get("storage_state_name", ""),
            "free_for_limbs_w": _safe_int(ctx.get("free_for_limbs_w", 0)),
            "heatpump_budget_w": _safe_int(heatpump_budget_w, 0) if heatpump_budget_w is not None else None,
            "consumer_allocations": consumer_allocations,
            "heatpump_pause_request": heatpump_pause_request,
        },
        "heatpump": {
            "soc_protection": copy.deepcopy(ctx.get("heatpump_soc_state") or heatpump_soc_protection(
                None, ctx.get("MIN_SOC"), wp_takt_protect=ctx.get("WP_TAKT_PROTECT", True), now_ts=record_ts)),
            "configured": bool(ctx.get("wp")),
            "connected": bool(ctx.get("wp_connected", False)),
            "type": _safe_int(ctx.get("wp_type", -1), -1),
            "wp_power_w": observed_wp_power_w,
            "power_known": bool(heatpump_power_known),
            "accepting_power": bool(heatpump_accepting_power),
            "source_ts": heatpump_source_ts,
            "budget_start_ready": bool(heatpump_budget_readiness.get("ready")),
            "budget_running_reclaimable": bool(
                heatpump_power_known and heatpump_accepting_power
                and ctx.get("wp_compressor_observation_valid") is True
                and ctx.get("wp_compressor_running_now") is True
                and 0 < _safe_float(ctx.get("wp_compressor_last_start_ts"), 0.0) <= record_ts
                and not heatpump_takt_stop_block(
                    ctx.get("WP_TAKT_PROTECT", True),
                    ctx.get("wp_compressor_last_start_ts"),
                    ctx.get("WP_MIN_RUNTIME_MIN", 30.0), now_ts=record_ts,
                )
                and protection_evidence_valid and ww_remaining_s == 0.0
                and signal_window["minimum_signal_hold_active"] is False
                and signal_window["normal_release_allowed"] is True
                and _safe_float(ctx.get("predump_heatpump_hold_until"), 0.0) <= record_ts
            ),
            "budget_start_qualified": bool(heatpump_budget_readiness.get("start_qualified")),
            "budget_demand_satisfied": any(reason in heatpump_budget_readiness.get("blockers", [])
                                         for reason in ("heatpump_temperature_satisfied", "heatpump_target_reached")),
            "pv_contract": copy.deepcopy(ctx.get("heatpump_pv_contract") or {}),
            "start_rearm_request": copy.deepcopy(ctx.get("heatpump_start_rearm_request") or {}),
            "budget_start_request_w": _safe_int(
                heatpump_budget_readiness.get("request_w"),
                0,
            ),
            "budget_start_demand_class": str(
                heatpump_budget_readiness.get("demand_class") or "none"
            ),
            "budget_start_demand_target_c": heatpump_budget_readiness.get(
                "demand_target_c"
            ),
            "budget_start_blockers": list(
                heatpump_budget_readiness.get("blockers") or []
            ),
            "central_start_budget_gate": copy.deepcopy(
                ctx.get("central_heatpump_start_budget_gate")
                if isinstance(ctx.get("central_heatpump_start_budget_gate"), dict)
                else {}
            ),
            "positive_signal_window": copy.deepcopy(
                ctx.get("heatpump_positive_signal_window")
                if isinstance(ctx.get("heatpump_positive_signal_window"), dict)
                else {}
            ),
            "positive_signal_restored_unconfirmed": bool(
                ctx.get("heatpump_positive_signal_restored_unconfirmed")
            ),
            "positive_signal_restart_readback": copy.deepcopy(
                ctx.get("heatpump_positive_signal_restart_readback")
                if isinstance(
                    ctx.get("heatpump_positive_signal_restart_readback"),
                    dict,
                )
                else {}
            ),
            "budget_offered": bool(
                boost_active
                or price_boost_active
                or predump_heatpump_active
                or (
                    isinstance(ctx.get("heatpump_positive_signal_window"), dict)
                    and ctx.get("heatpump_positive_signal_window", {}).get(
                        "active"
                    )
                    is True
                )
            ),
            "budget_signal_active_confirmed": bool(
                heatpump_budget_withdrawal.get("active") is True
                and heatpump_budget_withdrawal.get("state_confirmed") is True
            ),
            "budget_signal_readback_ts": _safe_float(
                heatpump_budget_withdrawal.get("ts"),
                0.0,
            ),
            "budget_signal_readback_source": str(
                heatpump_budget_withdrawal.get("source") or ""
            ),
            "budget_signal_readback_state": heatpump_budget_withdrawal.get(
                "state"
            ),
            "budget_withdrawal_confirmed": bool(
                heatpump_budget_withdrawal.get("confirmed") is True
            ),
            "budget_withdrawal_ts": _safe_float(
                heatpump_budget_withdrawal.get("ts"),
                0.0,
            ),
            "budget_withdrawal_source": str(
                heatpump_budget_withdrawal.get("source") or ""
            ),
            "budget_withdrawal_reason": str(
                heatpump_budget_withdrawal.get("reason")
                or "no_fresh_confirmed_readback"
            ),
            "at_c": _safe_float(ctx.get("at", 0.0), 0.0),
            "at_mittel_c": _safe_float(ctx.get("at_mittel", ctx.get("at", 0.0)), 0.0),
            **heatpump_season_diagnostic(ctx),
            "wq_aus_c": _safe_float(ctx.get("wq_aus", 0.0), 0.0),
            "hz_mode": wp_status.get("HZ_Mode"),
            "ww_mode": wp_status.get("WW_Mode"),
            "compressor_running": bool(ctx.get("wp_compressor_running_now", False)),
            "compressor_observation_valid": bool(ctx.get("wp_compressor_observation_valid", False)),
            "compressor_history_valid": bool(ctx.get("wp_compressor_history_valid", False)),
            "compressor_last_start_ts": _safe_float(ctx.get("wp_compressor_last_start_ts", 0.0), 0.0),
            "compressor_last_stop_ts": _safe_float(ctx.get("wp_compressor_last_stop_ts", 0.0), 0.0),
            "compressor_last_run_s": ctx.get("wp_compressor_last_run_s"),
            "compressor_last_run_reason": ("compressor_start_unknown"
                if ctx.get("wp_compressor_last_run_s") is None else None),
            "ww_ist_c": _safe_float(wp_data.get("Warmwasser_Ist"), 0.0) if wp_data.get("Warmwasser_Ist") is not None else None,
            "rl_ist_c": _safe_float(wp_data.get("Ruecklauf_Ist"), 0.0) if wp_data.get("Ruecklauf_Ist") is not None else None,
            "predump_raw_active": bool(ctx.get("predump_heatpump_raw_active", False)),
            "predump_active": bool(predump_heatpump_active),
            "predump_hold_active": bool(predump_heatpump_hold_active),
            "predump_hold_until": int(predump_heatpump_hold_until or 0),
            "predump_hold_remaining_s": max(0, int(predump_heatpump_hold_until - time.time())) if predump_heatpump_hold_until else 0,
            "predump_min_runtime_s": int(PREDUMP_HEATPUMP_MIN_RUNTIME_MIN * 60),
            "targets_reached": bool(predump_heatpump_targets_reached),
            "protect_block": bool(predump_heatpump_protect_block),
            "market_plan_active": bool(market_plan_heatpump_active),
            "market_plan_action": market_plan_action,
            "market_plan_reason": market_plan_reason,
            "price_takt_start_blocked": bool(ctx.get("price_heatpump_takt_start_blocked", False)),
            "price_takt_stop_held": bool(ctx.get("price_heatpump_takt_stop_held", False)),
            "budget_protection_evidence_valid": protection_evidence_valid,
            "budget_protection_evidence_reason": "known" if protection_evidence_valid else "ww_or_signal_hold_evidence_missing_or_invalid",
            "ww_cycle_min_runtime_remaining_s": ww_remaining_s,
            "status_valid": (
                bool(wp_status.get("valid")) if "valid" in wp_status else None
            ),
            "source_fresh": (
                heatpump_source_fresh if "source_fresh" in wp_status else None
            ),
            "source_age_s": wp_status.get("source_age_s"),
            "restart_state_valid": (
                bool((ctx.get("restart_revalidation") or {}).get("state_fresh"))
                if isinstance(ctx.get("restart_revalidation"), dict)
                and "state_fresh" in ctx.get("restart_revalidation")
                else None
            ),
            "restart_actuator_state_valid": (
                bool((ctx.get("restart_revalidation") or {}).get("actuator_state_valid"))
                if isinstance(ctx.get("restart_revalidation"), dict)
                and "actuator_state_valid" in ctx.get("restart_revalidation")
                else None
            ),
            "restart_safe_stop_required": bool(
                (ctx.get("restart_revalidation") or {}).get("safe_stop_required", False)
            ) if isinstance(ctx.get("restart_revalidation"), dict) else False,
            "actor_writes_blocked": bool(getattr(wp_obj, "actor_writes_blocked", False)) if wp_obj else False,
            "actor_write_block_reason": str(getattr(wp_obj, "actor_write_block_reason", "") or "") if wp_obj else "",
            "pv_boost_start_outcome": dict(ctx.get("pv_boost_last_outcome") or {}),
            "dimplex_sg_readback_state": ctx.get("dimplex_sg_readback_state"),
            "dimplex_sg_readback_ts": _safe_float(
                ctx.get("dimplex_sg_readback_ts"),
                0.0,
            ),
            "dimplex_sg_readback_source": str(
                ctx.get("dimplex_sg_readback_source") or ""
            ),
            "dimplex_sg_readback_confirmed": (
                bool(ctx.get("dimplex_sg_readback_confirmed"))
                if "dimplex_sg_readback_confirmed" in ctx
                else None
            ),
            "shelly_sg_readback_state": getattr(wp_obj, "last_live_sg_state", None) if wp_obj else None,
            "shelly_sg_readback_ts": _safe_float(
                ctx.get(
                    "shelly_sg_readback_ts",
                    getattr(wp_obj, "last_live_sg_ts", 0.0) if wp_obj else 0.0,
                ),
                0.0,
            ),
            "shelly_sg_readback_source": str(
                ctx.get("shelly_sg_readback_source")
                or ("shelly_relay_confirmed_readback" if wp_obj else "")
            ),
            "shelly_sg_readback_confirmed": (
                isinstance(getattr(wp_obj, "last_live_sg_state", None), bool)
                and _safe_float(getattr(wp_obj, "last_live_sg_ts", 0.0), 0.0) > 0.0
            ) if wp_obj else None,
            "shelly_pause_readback_state": getattr(wp_obj, "last_live_pause_state", None) if wp_obj else None,
            **idm_cooling_diag,
        },
        "wallbox_context": {
            "wb1_locked": bool(ctx.get("wb1_locked", False)),
            "wb2_locked": bool(ctx.get("wb2_locked", False)),
            "car_blocks_boost": bool(ctx.get("car_blocks_boost", False)),
            "car_blocks_boost_applied": bool(ctx.get("car_blocks_boost_applied", False)),
            "car_blocks_pause": bool(ctx.get("car_blocks_pause", False)),
        },
    }
    record["decision"]["critical_events"] = energy_history_critical_events(record)
    return record

def source_recovery_history_gate(
    heatpump_pause_request,
    *,
    pause_active,
    compressor_running,
    compressor_history_valid,
    compressor_last_stop_ts,
    now_ts=None,
):
    """Verhindert eine Quell-Erholung ohne vorherige reale Quellenbelastung."""
    request = heatpump_pause_request if isinstance(heatpump_pause_request, dict) else {}
    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    planned_pause_s = max(
        0.0,
        _safe_float(
            request.get("planned_pause_s"),
            request.get("min_runtime_s", 15.0 * 60.0),
        ),
    )
    last_stop = _safe_float(compressor_last_stop_ts, 0.0)
    off_before_s = max(0.0, now_value - last_stop) if last_stop > 0.0 else None

    if pause_active:
        return {
            "allowed": True,
            "reason": "Laufende Quell-Erholung bleibt bis zu ihrem Endzustand verriegelt",
            "planned_pause_s": planned_pause_s,
            "compressor_off_before_s": off_before_s,
        }
    if not request.get("active") or request.get("owner") != "source_recovery_heatpump":
        return {
            "allowed": False,
            "reason": "Keine aktive Quell-Erholungsanforderung",
            "planned_pause_s": planned_pause_s,
            "compressor_off_before_s": off_before_s,
        }
    if compressor_running:
        return {
            "allowed": False,
            "reason": "Verdichter läuft; Quell-Erholung darf keinen laufenden Zyklus unterbrechen",
            "planned_pause_s": planned_pause_s,
            "compressor_off_before_s": 0.0,
        }
    if not compressor_history_valid or off_before_s is None:
        return {
            "allowed": False,
            "reason": "Verdichterhistorie unbekannt; Quell-Erholung bleibt sicher gesperrt",
            "planned_pause_s": planned_pause_s,
            "compressor_off_before_s": off_before_s,
        }
    if planned_pause_s <= 0.0 or off_before_s >= planned_pause_s:
        return {
            "allowed": False,
            "reason": "Quelle bereits erholt: Verdichter war vor Pausenstart lange genug aus",
            "planned_pause_s": planned_pause_s,
            "compressor_off_before_s": off_before_s,
        }
    return {
        "allowed": True,
        "reason": "Vorherige Verdichterlast rechtfertigt Quell-Erholung",
        "planned_pause_s": planned_pause_s,
        "compressor_off_before_s": off_before_s,
    }


def source_recovery_pause_latch(heatpump_pause_request, pause_active, context, current_price, now_ts=None, grace_s=120.0):
    """Hält eine gestartete Quell-Erholung bis zum geplanten PV-Zeitpunkt stabil."""
    now_ts = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    request = heatpump_pause_request if isinstance(heatpump_pause_request, dict) else {}
    cached = context if isinstance(context, dict) else {}
    owner_is_source_recovery = request.get("owner") == "source_recovery_heatpump"
    expires_ts = _safe_float(request.get("expires_ts", 0), 0.0)
    price_ok = _safe_float(current_price, 0.0) > 0
    requested_now = bool(
        request.get("active")
        and owner_is_source_recovery
        and expires_ts >= (now_ts - 5)
        and price_ok
    )
    grace_s = max(0.0, _safe_float(grace_s, 0.0))
    last_seen_ts = _safe_float(cached.get("_last_seen_ts", 0.0), 0.0)
    short_gap_fresh = bool(
        pause_active
        and cached
        and price_ok
        and last_seen_ts > 0
        and (now_ts - last_seen_ts) <= grace_s
    )

    started_ts = _safe_float(cached.get("_started_ts", cached.get("ts", 0.0)), 0.0)
    pause_until_ts = _safe_float(cached.get("pause_until_ts", 0.0), 0.0)
    timeout_s = max(0.0, _safe_float(cached.get("timeout_s", 0.0), 0.0))
    timeout_deadline = started_ts + timeout_s if started_ts > 0.0 and timeout_s > 0.0 else 0.0
    deadlines = [value for value in (pause_until_ts, timeout_deadline) if value > 0.0]
    hold_until_ts = min(deadlines) if deadlines else 0.0
    planned_hold_fresh = bool(
        pause_active
        and cached
        and price_ok
        and hold_until_ts > now_ts
    )
    cached_fresh = bool(short_gap_fresh or planned_hold_fresh)

    if requested_now:
        next_context = dict(request)
        next_context["_last_seen_ts"] = now_ts
        next_context["_started_ts"] = _safe_float(cached.get("_started_ts", now_ts), now_ts)
        active_request = dict(request)
    elif cached_fresh:
        next_context = dict(cached)
        active_request = {key: value for key, value in cached.items() if not str(key).startswith("_")}
    else:
        next_context = {}
        active_request = dict(request)

    return {
        "allowed": bool(requested_now or cached_fresh),
        "requested": requested_now,
        "seen": bool(owner_is_source_recovery),
        "cached_fresh": cached_fresh,
        "planned_hold_fresh": planned_hold_fresh,
        "hold_until_ts": hold_until_ts,
        "request": active_request,
        "context": next_context,
    }

def source_recovery_pv_release_state(ctx, previous, *, clock_sample):
    """Qualifiziert die Quellenfreigabe am vorhandenen, gemessenen PV-Vertrag.

    Die Startleistung steckt bereits im Vertragsrahmen. Eine laufende WP
    wird deshalb hier weder nochmals abgezogen noch nochmals hinzugezählt.
    Die Episode hält die Freigabe, solange ihre Deckung unverändert gilt.
    """
    previous = previous if isinstance(previous, dict) else {}
    def payload(value):
        return value if isinstance(value, dict) else {}
    request = payload(ctx.get("heatpump_pause_request"))
    budget = payload(ctx.get("wb_budget_data"))
    grant = payload(budget.get("heatpump_pv_contract"))
    forecast = payload(grant.get("curve_forecast"))
    cfg = heatpump_pv_config(ctx.get("current_config") or {})
    now_s = clock_sample["wall_ts"]
    source, projection = select_storage_primary_budget(budget, now_ts=now_s)
    stamp = _luxtronik_pv_number(grant.get("sample_ts"))
    status = ctx.get("wp_status") or {}
    source_ts = _luxtronik_pv_number(status.get("source_ts"))
    edge = request.get("forecast_edge_id")
    edge = edge if isinstance(edge, str) and edge else None
    owner = getattr(ctx.get("heat_policy_decision"), "owner", None)
    target = getattr(ctx.get("heat_policy_decision"), "target_state", None)
    source_temp = _luxtronik_pv_number(ctx.get("wq_aus"))
    source_limit = _luxtronik_pv_number(ctx.get("WQ_MIN_TEMP"))
    tariff_planned = False
    config = payload(ctx.get("current_config"))
    if config.get("heat_tariff_shift_mode") == "active":
        try:
            try:
                from Heat.tariff_shift import tariff_window
            except ImportError:
                from Installer.Heat.tariff_shift import tariff_window
            tariff_planned = tariff_window(config, now_s).get("valid") is True
        except (ImportError, TypeError, ValueError):
            tariff_planned = True
    recovery_pause = bool(ctx.get("pv_pause_active")
                          and ctx.get("pv_pause_owner") == "source_recovery_heatpump")
    checkpoint = payload(getattr(ctx.get("heatpump_channel_controller"), "checkpoint", None))
    price_channels = [channel for channel in payload(checkpoint.get("channels")).values()
                      if isinstance(channel, dict) and channel.get("possible_effect")
                      and channel.get("owner") in ("price", "predump")]
    recovery_pause = bool(recovery_pause or (previous.get("active") and price_channels
        and all(str(channel.get("request_id") or "").startswith("price_pause:")
                for channel in price_channels)))
    # Auch der Pausenkanal hat den technischen Besitzer „price“. Das ist
    # noch kein geplantes Wärmefenster.
    planned = bool((ctx.get("price_boost_active") and not recovery_pause)
        or ctx.get("price_heatpump_start_requested")
        or ctx.get("heat_price_boost_candidate_requested") or ctx.get("predump_heatpump_active")
        or payload(ctx.get("market_heatpump_release")).get("allowed") is True
        or ctx.get("manual_ww_active") or ctx.get("manual_ww_requested_before_io")
        or (ctx.get("manual_ww_sofort_state") or {}).get("active")
        or (ctx.get("manual_boost_command") or {}).get("valid")
        or target in (heat_policy.TARGET_BOOST, heat_policy.TARGET_PRE_DUMP)
        or tariff_planned or payload(ctx.get("heat_tariff_shift")).get("active"))
    protected = bool(ctx.get("AUTO_MODE") != 1 or ctx.get("heatpump_emergency_veto")
        or (source_temp is not None and source_limit is not None and source_temp < source_limit)
        or owner in ("source_protection", "hardware_protection")
        or grant.get("protection_reason")
        or any(reason in ("manual_user_off", "manual_source_temperature_stop",
                          "pre_control_independent_safety_stop")
               for reason in (ctx.get("heatpump_positive_output_block_reasons") or [])))
    valid = bool(cfg.get("valid") and cfg.get("control_mode") == "measured"
        and grant.get("control_mode") == "measured"
        and projection is not None and source.get("accepted") is True
        and grant.get("schema") == "heatpump_pv_contract_v1" and grant.get("valid") is True
        and stamp is not None and 0 <= now_s - stamp <= 45
        and ctx.get("e3dc_valid") and status.get("valid") is True
        and status.get("source_fresh") is True and source_ts is not None
        and 0 <= now_s - source_ts <= 45 and clock_sample.get("valid") is True)
    forecast_covers = bool(forecast.get("valid") is True and forecast.get("covers") is True)
    capacity = _luxtronik_pv_number(grant.get("prospective_capacity_w"))
    start = _luxtronik_pv_number(cfg.get("start_power_w"))
    margin = _luxtronik_pv_number(grant.get("start_margin_w"))
    required = start + margin if start is not None and margin is not None and margin >= 0 else None
    surplus_covers = bool(capacity is not None and required is not None and required > 0
                          and capacity >= required)
    covered = bool(valid and forecast_covers and surplus_covers and not planned and not protected
        and edge and request.get("owner") == "source_recovery_heatpump"
        and request.get("active") is True
        and _safe_float(request.get("expires_ts"), 0.0) >= now_s - 5)
    old_qualification = previous.get("qualification") or {}
    if previous.get("boot_id") != clock_sample.get("boot_id"):
        old_qualification = {}
    # Prognosehöhe und verschobener Spitzenzeitpunkt sind Messwerte, keine
    # neue Bedarfskante. Nur durchgängige gültige Deckung verdient Startzeit.
    qualification = qualify_heatpump_pv_demand(old_qualification,
        {"request_id": "source_recovery_heatpump", "revision": 0, "requested": covered, "request_w": required},
        capacity, now_s=clock_sample["monotonic_ts"], delay_s=cfg["qualification_s"])
    same_episode = bool(covered and previous.get("active") is True
                        and previous.get("boot_id") == clock_sample.get("boot_id"))
    eligible = bool(covered and (qualification["qualified"] or same_episode))
    return {"active": False, "eligible": eligible, "forecast_edge_id": edge,
            "reason": "PV-Überschuss wird als Wärme genutzt" if eligible else "",
            "qualification": qualification, "boot_id": clock_sample.get("boot_id"),
            "forecast_covers": forecast_covers, "surplus_covers": surplus_covers,
            "contract_valid": valid, "planned_window": planned, "protected": protected}


def source_recovery_heat_override_state(
    *,
    source_recovery_pause_allowed,
    source_recovery_pause_active,
    free_for_limbs_w,
    grid_start_limit,
    storage_manager_owns_energy,
    soc,
    min_soc,
    heat_policy_decision=None,
    ww_cycle_started_ts=0.0,
    manual_ww_sofort_active=False,
    measured_pv_release=False,
    now_ts=None,
):
    """Entscheidet, ob nutzbares Wärmebudget eine Quellen-Erholungspause beendet.

    Ein laufender Nutzerbefehl 'Warmwasser sofort' hat Vorrang. Die
    Quell-Erholung ist Optimierung, keine harte Schranke: Sie startet nicht und gibt eine
    laufende Pause frei, solange der Nutzerbefehl läuft; danach greift sie wieder normal.
    """

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    relevant = bool(source_recovery_pause_allowed or source_recovery_pause_active)
    # Eine Quellenpause beenden erteilt keinen neuen positiven Boostauftrag.
    # Das Speicherbudget darf die Eigenregelung wie bisher freigeben; ein
    # anschließender automatischer Boost prüft sein SoC-Starttor gesondert.
    budget_ready = (abs(_safe_int(grid_start_limit, -3500)) > 0
        and _safe_int(free_for_limbs_w, 0) >= abs(_safe_int(grid_start_limit, -3500))) if storage_manager_owns_energy else heatpump_budget_allows_start(
        False, free_for_limbs_w, grid_start_limit, soc, min_soc)
    started = _safe_float(ww_cycle_started_ts, 0.0)
    ww_remaining_s = 0.0
    if started > 0.0:
        ww_remaining_s = max(
            0.0,
            heat_policy.WW_CYCLE_MIN_RUNTIME_S - max(0.0, now_value - started),
        )

    target_state = getattr(heat_policy_decision, "target_state", None)
    owner = getattr(heat_policy_decision, "owner", None)
    policy_pv_budget = target_state == heat_policy.TARGET_PV_SURPLUS and budget_ready
    policy_forced_heat = target_state in (heat_policy.TARGET_BOOST, heat_policy.TARGET_PRE_DUMP)
    policy_ww_hold = target_state == heat_policy.TARGET_PROTECTED and owner == "ww_cycle"
    policy_allows_heat = bool(policy_pv_budget or policy_forced_heat or policy_ww_hold)

    override = False
    release_reason = ""
    if relevant:
        if manual_ww_sofort_active:
            # Warmwasser sofort: Nutzerbefehl schlägt die Optimierung - die Quell-Erholung wartet auf das Vertragsende.
            override = True
            release_reason = MANUAL_WW_SOFORT_SOURCE_RECOVERY_PRIORITY_TEXT
        elif ww_remaining_s > 0.0 or policy_ww_hold:
            override = True
            release_reason = "WW-Mindestlaufzeit hat Vorrang vor Quell-Erholung"
        elif policy_forced_heat:
            override = True
            release_reason = "Heat Policy fordert Preis-/Pre-Dump-Wärmefreigabe"
        elif policy_pv_budget:
            override = True
            release_reason = "PV-Wärmebudget ist durch die Heat Policy freigegeben"
        elif measured_pv_release and owner not in ("source_protection", "hardware_protection"):
            override = True
            release_reason = "PV-Überschuss wird als Wärme genutzt"
        elif heat_policy_decision is None and budget_ready:
            override = True
            release_reason = "PV-Wärmebudget ist vor Policy-Bewertung verfügbar"

    return {
        "active_or_allowed": relevant,
        "budget_ready": bool(budget_ready),
        "policy_allows_heat": policy_allows_heat,
        "override": bool(override),
        "blocks_boost": bool(relevant and not override),
        "release_reason": release_reason,
        "ww_cycle_min_runtime_remaining_s": ww_remaining_s,
    }

def source_recovery_release_cooldown_s(heatpump_pause_request, pv_boost_delay_s, ww_remaining_s=0.0):
    """Liefert nach der Quellen-Erholung eine begrenzte Wiedereinschaltsperre."""

    request = heatpump_pause_request if isinstance(heatpump_pause_request, dict) else {}
    requested_min_s = _safe_float(request.get("min_runtime_s", 0.0), 0.0)
    base_s = max(
        _safe_float(pv_boost_delay_s, 30.0) * 2.0,
        requested_min_s,
        heat_policy.WW_CYCLE_MIN_RUNTIME_S,
        _safe_float(ww_remaining_s, 0.0),
    )
    return max(60.0, min(3600.0, base_s))


def release_heatpump_pause(wp, wp_type, pause_owner, ww_temp):
    """Löst eine Luxtronik-Quell-Erholung ohne Eingriff in den WW-Kanal."""
    if wp is None:
        return False
    if pause_owner == "source_recovery_heatpump" and _safe_int(wp_type, -1) == 0:
        return bool(request_heatpump_channel(wp, "hz", 0, None, owner="price"))
    return bool(request_heatpump_boost(wp, 0, None, 0, ww_temp, owner="price", purpose="price_pause"))

def _heat_config_value(config, keys, default=None):
    for key in keys:
        value = get_cfg_value(config, key, None)
        if value is not None and value != "":
            return value
    return default

def _heatpump_sg_ready_temperatures(wp_data, wp_status):
    """Nur frische, endliche Isttemperaturen; ein fehlender Kanal zählt nicht."""
    status = wp_status if isinstance(wp_status, dict) else {}
    fresh = heatpump_native_source_freshness(status.get("source_ts"))
    if (status.get("valid") is not True or status.get("source_fresh") is not True
            or fresh["source_fresh"] is not True):
        return {}
    data = wp_data if isinstance(wp_data, dict) else {}
    values = {
        "ww": data.get("Warmwasser_Ist", data.get("Warmwasser-Ist")),
        "hz": data.get("Ruecklauf_Ist", data.get("Rücklauf", data.get("Ruecklauf"))),
    }
    return {channel: float(value) for channel, value in values.items()
            if not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(float(value))}


def _heat_policy_temperature_context(config, wp_data, at_mittel, heizgrenze_temp, conf_wws, conf_hz,
                                     *, wp_status=None):
    data = wp_data if isinstance(wp_data, dict) else {}
    if heatpump_start_semantics(config) == HEATPUMP_START_SEMANTICS_SG_READY:
        temperatures = _heatpump_sg_ready_temperatures(data, wp_status)
        channels = []
        for channel, actual in temperatures.items():
            target = conf_wws if channel == "ww" else conf_hz
            channels.append({
                "temperature_valid": True,
                "temperature_c": actual,
                "temperature_min_c": _safe_float(_heat_config_value(
                    config, ("heat_policy_" + channel + "_min_c",), target), target),
                "temperature_max_c": _safe_float(_heat_config_value(
                    config, ("heat_policy_" + channel + "_max_c",), target + 3.0), target + 3.0),
            })
        # Der größte Abstand unter dem Maximum bildet den Bedarf aus WW ODER HZ
        # im bestehenden einkanaligen Policy-Vertrag ab, unabhängig von der Saison.
        return min(channels, key=lambda c: c["temperature_c"] - c["temperature_max_c"]) if channels else {
            "temperature_valid": False, "temperature_c": None,
            "temperature_min_c": None, "temperature_max_c": None,
            "temperature_reason": "missing_or_stale_temperatures",
        }
    summer_mode = _safe_float(at_mittel, 20.0) > _safe_float(heizgrenze_temp, 10.0)
    if summer_mode:
        raw_temp = data.get("Warmwasser_Ist", data.get("Warmwasser-Ist"))
        min_temp = _heat_config_value(config, ("heat_policy_ww_min_c",), conf_wws)
        max_temp = _heat_config_value(config, ("heat_policy_ww_max_c",), _safe_float(conf_wws, 50.0) + 3.0)
    else:
        raw_temp = data.get("Ruecklauf_Ist", data.get("Rücklauf", data.get("Vorlauf_Ist")))
        min_temp = _heat_config_value(config, ("heat_policy_hz_min_c",), conf_hz)
        max_temp = _heat_config_value(config, ("heat_policy_hz_max_c",), _safe_float(conf_hz, 32.0) + 3.0)
    if raw_temp is None or raw_temp == "":
        return {
            "temperature_valid": False,
            "temperature_c": None,
            "temperature_min_c": _safe_float(min_temp, 0.0),
            "temperature_max_c": _safe_float(max_temp, 0.0),
        }
    return {
        "temperature_valid": True,
        "temperature_c": _safe_float(raw_temp, 0.0),
        "temperature_min_c": _safe_float(min_temp, 0.0),
        "temperature_max_c": _safe_float(max_temp, 0.0),
    }

def _heat_policy_user_fallback_kwh(config):
    value = _heat_config_value(
        config,
        (
            "heat_wp_daily_kwh",
            "wp_forecast_daily_kwh",
            "wp_daily_need_kwh",
            "wp_energy_need_kwh",
        ),
        None,
    )
    if value is None:
        return None
    return max(0.0, _safe_float(value, 0.0))

def _market_release_end_ts_s(release):
    contract = release.get("contract") if isinstance(release, dict) else None
    if not isinstance(contract, dict):
        return None
    end_ms = _safe_float(contract.get("end_ts"), 0.0)
    return end_ms / 1000.0 if end_ms > 0 else None

def luxtronik_ww_runtime_state(wp_status=None, wp_data=None):
    """Klassifiziert einen Verdichterlauf domänenscharf als Warmwasser.

    SHI-WW-Modus und Sollwert sind nur unser Auftrag. Sie dürfen weder einen
    Heiztakt noch einen stehenden Verdichter in einen laufenden WW-Zyklus
    umdeuten. Als WW-Evidenz gelten ausschließlich der laufende Verdichter plus
    dokumentierter Betriebs-/WW-Status oder die frische vorhandene BUP-Kante.
    Bei widersprüchlicher Heiz- und WW-Evidenz gewinnt der WW-Schutz; der
    Konflikt bleibt als Diagnosegrund sichtbar und wird nicht blind beendet.
    """

    status = wp_status if isinstance(wp_status, dict) else {}
    data = wp_data if isinstance(wp_data, dict) else {}
    compressor_running = heatpump_compressor_running(data, status)
    if not compressor_running:
        return {
            "state": "not_running",
            "ww_running": False,
            "compressor_running": False,
            "reason": "compressor_off",
        }

    operating_raw = data.get("Betriebsart", status.get("Betriebsart"))
    ww_status_raw = data.get(
        "Status_Warmwasser",
        status.get("Status_Warmwasser"),
    )
    heating_status_raw = data.get(
        "Status_Heizen",
        status.get("Status_Heizen"),
    )
    operating_mode = (
        _safe_int(operating_raw, -1)
        if operating_raw is not None
        else None
    )
    ww_status = (
        _safe_int(ww_status_raw, -1)
        if ww_status_raw is not None
        else None
    )
    heating_status = (
        _safe_int(heating_status_raw, -1)
        if heating_status_raw is not None
        else None
    )
    bup_raw = data.get("BUP", status.get("BUP"))
    bup_fresh = bool(status.get("source_fresh") is True)

    ww_evidence = []
    other_domain_evidence = []
    if operating_mode == 1:
        ww_evidence.append("operating_mode_ww")
    elif operating_mode is not None and operating_mode >= 0:
        other_domain_evidence.append("operating_mode_other")
    if ww_status == 3:
        ww_evidence.append("warmwater_status_active")
    if heating_status == 3:
        other_domain_evidence.append("heating_status_active")
    if bup_fresh and _safe_int(bup_raw, 0) > 0:
        ww_evidence.append("bup_active")

    if ww_evidence:
        return {
            "state": "ww_running",
            "ww_running": True,
            "compressor_running": True,
            "reason": (
                "ww_running_with_conflict"
                if other_domain_evidence
                else ww_evidence[0]
            ),
            "ww_evidence": ww_evidence,
            "other_domain_evidence": other_domain_evidence,
        }
    if other_domain_evidence:
        return {
            "state": "other_domain",
            "ww_running": False,
            "compressor_running": True,
            "reason": other_domain_evidence[0],
            "ww_evidence": [],
            "other_domain_evidence": other_domain_evidence,
        }
    return {
        "state": "unknown",
        "ww_running": False,
        "compressor_running": True,
        "reason": "compressor_domain_unbound",
        "ww_evidence": [],
        "other_domain_evidence": [],
    }


def luxtronik_operating_stage(
    wp_status=None,
    wp_data=None,
    *,
    compressor_observation_valid=False,
):
    """Projiziert den belegten Luxtronik-Warmwasserablauf für die Anzeige.

    SHI-WW beschreibt die externe Sollwertvorgabe, auch bei Eco ohne Bedarf.
    Eine Anforderung benötigt den frischen Geräte-Warmwasserstatus.
    BUP beziehungsweise eine an den WW-Betriebszustand gebundene ZUP
    beweisen die Hydraulik, aber niemals
    den Verdichter. Ein Verdichterstart benötigt eine eigene, frische
    Beobachtung. Die 40-Hz-Zwischenstufe wird nur aus der Istfrequenz gezeigt.
    Das Erreichen eines vorhandenen, höheren Frequenzsolls ist eine Ziellast;
    ohne separates Geräte-Maximum wird daraus keine Volllast erfunden.
    """

    status = wp_status if isinstance(wp_status, dict) else {}
    data = wp_data if isinstance(wp_data, dict) else {}
    web_fresh = status.get("source_fresh") is True
    physical_fresh = status.get("physical_valid") is True
    any_fresh = bool(web_fresh or physical_fresh)

    result = {
        "schema_version": "luxtronik_operating_stage_v1",
        "status": "EVIDENCE_LIMIT",
        "stage": "unknown",
        "label": "Luxtronik-Status nicht belegt",
        "reason_code": "LUXTRONIK_LIVE_EVIDENCE_MISSING",
        "domain": "unknown",
        "ww_requested": None,
        "hydraulics_active": None,
        "compressor_running": None,
        "frequency_hz": None,
        "frequency_target_hz": None,
        "target_load_confirmed": False,
        "full_load_confirmed": False,
        "evidence": [],
    }
    if not any_fresh:
        return result

    evidence = []
    operating_raw = data.get("Betriebsart", status.get("Betriebsart"))
    operating_mode = normalize_luxtronik_operating_mode(operating_raw)
    ww_status = None
    if physical_fresh:
        ww_status = _optional_finite_float(
            data.get("Status_Warmwasser", status.get("Status_Warmwasser"))
        )
        if ww_status is not None:
            ww_status = int(round(ww_status))

    bup = _optional_finite_float(data.get("BUP")) if web_fresh else None
    zup = _optional_finite_float(data.get("ZUP")) if web_fresh else None
    bup_active = bup is not None and bup > 0.0
    operating_ww = operating_mode == 1
    status_ww_requested = ww_status in (2, 3)
    status_ww_active = ww_status == 3
    ww_domain = bool(operating_ww or status_ww_requested or bup_active)
    ww_requested = status_ww_requested

    if status_ww_requested:
        evidence.append(
            "warmwater_status_active"
            if status_ww_active
            else "warmwater_status_requested"
        )
    if operating_ww:
        evidence.append("operating_mode_warmwater")
    if bup_active:
        evidence.append("bup_active")

    # ZUP ist auch in anderen Betriebsarten aktiv. Sie wird deshalb nur bei
    # unabhängig gebundener WW-Domäne als WW-Hydraulikevidenz verwendet.
    zup_active_for_ww = bool(zup is not None and zup > 0.0 and ww_domain)
    if zup_active_for_ww:
        evidence.append("zup_active_in_warmwater_domain")
    hydraulics_active = bool(status_ww_active or bup_active or zup_active_for_ww)

    compressor_known = bool(compressor_observation_valid and any_fresh)
    compressor_running = (
        heatpump_compressor_running(data, status)
        if compressor_known
        else None
    )
    if compressor_running is True:
        evidence.append("compressor_running_confirmed")
    elif compressor_running is False:
        evidence.append("compressor_off_confirmed")

    frequency_hz = _optional_finite_float(data.get("Freq_Ist")) if web_fresh else None
    frequency_target_hz = (
        _optional_finite_float(data.get("Freq_Soll")) if web_fresh else None
    )
    if frequency_hz is not None and frequency_hz <= 0.0:
        frequency_hz = None
    if frequency_target_hz is not None and frequency_target_hz <= 0.0:
        frequency_target_hz = None

    result.update({
        "status": "OK",
        "reason_code": "LUXTRONIK_STANDBY_CONFIRMED",
        "domain": "warmwater" if ww_domain else (
            "other" if operating_mode is not None else "unknown"
        ),
        "ww_requested": ww_requested,
        "hydraulics_active": hydraulics_active,
        "compressor_running": compressor_running,
        "frequency_hz": round(frequency_hz, 1) if frequency_hz is not None else None,
        "frequency_target_hz": (
            round(frequency_target_hz, 1)
            if frequency_target_hz is not None
            else None
        ),
        "evidence": evidence,
    })

    if compressor_running is True and not ww_domain:
        result.update({
            "stage": "compressor_other_domain",
            "label": (
                "Verdichter läuft (Heizen)"
                if operating_mode == 0
                else "Verdichter läuft (WW nicht belegt)"
            ),
            "reason_code": (
                "COMPRESSOR_HEATING_DOMAIN_CONFIRMED"
                if operating_mode == 0
                else "COMPRESSOR_DOMAIN_EVIDENCE_LIMIT"
            ),
        })
        if operating_mode != 0:
            result["status"] = "EVIDENCE_LIMIT"
        return result

    if compressor_running is True and ww_domain:
        target_load_tolerance_hz = (
            max(2.0, frequency_target_hz * 0.03)
            if frequency_target_hz is not None
            else None
        )
        target_load_confirmed = bool(
            frequency_hz is not None
            and frequency_target_hz is not None
            and frequency_target_hz > 45.0
            and frequency_hz >= frequency_target_hz - target_load_tolerance_hz
        )
        if target_load_confirmed:
            result.update({
                "stage": "ww_target_load",
                "label": "WW-Ziellast erreicht",
                "reason_code": "WW_FREQUENCY_TARGET_REACHED",
                "target_load_confirmed": True,
            })
            result["evidence"].append("frequency_target_reached")
        elif (
            frequency_hz is not None
            and 35.0 <= frequency_hz <= 45.0
        ):
            result.update({
                "stage": "ww_40hz_stage",
                "label": "WW-Verdichter bei 40 Hz",
                "reason_code": "WW_40HZ_STAGE_OBSERVED",
            })
            result["evidence"].append("frequency_40hz_observed")
        else:
            result.update({
                "stage": "ww_compressor_started",
                "label": "WW-Verdichter läuft",
                "reason_code": "WW_COMPRESSOR_CONFIRMED",
            })
        return result

    if hydraulics_active:
        result.update({
            "stage": "ww_hydraulics_active",
            "label": "WW-Hydraulik aktiv",
            "reason_code": "WW_HYDRAULICS_WITHOUT_COMPRESSOR",
        })
        return result

    if ww_requested:
        result.update({
            "stage": "ww_requested",
            "label": "Warmwasser angefordert",
            "reason_code": "WW_REQUEST_READBACK_CONFIRMED",
        })
        return result

    if compressor_running is None:
        result.update({
            "status": "EVIDENCE_LIMIT",
            "stage": "unknown",
            "label": "Verdichterstatus nicht belegt",
            "reason_code": "COMPRESSOR_OBSERVATION_MISSING",
        })
        return result

    result.update({
        "stage": "standby",
        "label": "Standby",
    })
    return result


def heatpump_ww_cycle_running(wp_status=None, wp_data=None, ww_requested=False):
    """Kompatibler herstellerübergreifender WW-Laufvertrag.

    Luxtronik-spezifische Entscheidungen verwenden zusätzlich
    ``luxtronik_ww_runtime_state``. Andere Treiber besitzen nicht zwingend die
    Luxtronik-Domänenfelder und behalten deshalb ihre bisherige Kombination
    aus WW-Anforderung und physischer Verdichterevidenz.
    """

    status = wp_status if isinstance(wp_status, dict) else {}
    data = wp_data if isinstance(wp_data, dict) else {}
    physical_ww_status = data.get(
        "Status_Warmwasser",
        status.get("Status_Warmwasser"),
    )
    if (
        physical_ww_status is not None
        and _safe_int(physical_ww_status, -1) == 3
    ):
        return True

    operating_mode = data.get("Betriebsart", status.get("Betriebsart"))
    compressor_running = heatpump_compressor_running(data, status)
    if (
        operating_mode is not None
        and _safe_int(operating_mode, -1) == 1
        and compressor_running
    ):
        return True
    if not ww_requested:
        return False
    ww_mode = normalize_luxtronik_shi_mode(
        status.get(
            "SHI_WW_Mode",
            status.get(
                "WW_Mode",
                data.get("WW_Mode", data.get("Modus Warmw.")),
            ),
        )
    )
    if ww_mode != 1:
        return False
    if compressor_running:
        return True
    for key in ("Verdichter", "Verdichter_Ein", "BUP", "SLP"):
        if _safe_int(data.get(key, status.get(key)), 0) > 0:
            return True
    return False


def luxtronik_ww_fresh_start_budget_allowed(
    demand_active,
    command_cap_w,
    required_start_w,
    boost_permission_active,
    start_budget_gate=None,
):
    """Akzeptiert nur ein zur aktuellen Demand-Generation gehörendes Budget."""

    gate = start_budget_gate if isinstance(start_budget_gate, dict) else {}
    return bool(
        demand_active
        and gate.get("allowed") is True
        and _safe_int(command_cap_w, 0) >= max(
            1,
            _safe_int(required_start_w, 1),
        )
        and boost_permission_active is True
    )


def luxtronik_ww_budget_loss_guard(
    state=None,
    *,
    demand_active,
    signal_active,
    fresh_start_budget,
    runtime_state,
    duration_s,
    signal_release_allowed,
    clock_sample=None,
):
    """Begrenzt eine nicht angenommene direkte WW-Startfreigabe.

    Die globale 600-s-Signalhaltezeit bleibt unangetastet. Erst nach Ablauf
    dieser Hardwarekante *und* der konfigurierten Defizitfrist wird der
    WW-Sollwert blockiert. Ein echter WW-Lauf bleibt geschützt; ein Heiztakt
    darf die WW-Lease dagegen nicht verlängern. Nach Ablauf kann ausschließlich
    ein neues frisches startfähiges Command-Budget die Lease wieder öffnen.
    """

    source = copy.deepcopy(state) if isinstance(state, dict) else {}
    runtime = str(runtime_state or "unknown").strip().casefold()
    current_sample = (
        copy.deepcopy(clock_sample)
        if isinstance(clock_sample, dict)
        else control_time.sample()
    )
    duration = max(1.0, _safe_float(duration_s, 600.0))

    if not demand_active:
        return {
            "blocked": False,
            "effective_block": False,
            "timer_guard": {},
            "runtime_state": runtime,
            "reason": "demand_ended",
            "evidence_limit": False,
        }
    if fresh_start_budget:
        return {
            "blocked": False,
            "effective_block": False,
            "timer_guard": {},
            "runtime_state": runtime,
            "reason": "fresh_start_budget",
            "evidence_limit": False,
        }
    if source.get("blocked") is True:
        return {
            "blocked": True,
            "effective_block": bool(
                signal_release_allowed
                and runtime in ("not_running", "other_domain")
            ),
            "timer_guard": {},
            "runtime_state": runtime,
            "reason": (
                "latched_but_physical_ww_protected"
                if runtime == "ww_running"
                else str(source.get("reason") or "budget_loss_latched")
            ),
            "evidence_limit": runtime == "unknown",
        }
    if runtime == "ww_running":
        return {
            "blocked": False,
            "effective_block": False,
            "timer_guard": {},
            "runtime_state": runtime,
            "reason": "physical_ww_cycle_running",
            "evidence_limit": False,
        }
    if runtime == "unknown":
        return {
            "blocked": False,
            "effective_block": False,
            "timer_guard": copy.deepcopy(source.get("timer_guard") or {}),
            "runtime_state": runtime,
            "reason": "ww_runtime_evidence_limit",
            "evidence_limit": True,
        }
    if not signal_active:
        return {
            "blocked": False,
            "effective_block": False,
            "timer_guard": {},
            "runtime_state": runtime,
            "reason": "waiting_for_positive_signal",
            "evidence_limit": False,
        }

    previous_guard = source.get("timer_guard")
    if isinstance(previous_guard, dict) and previous_guard:
        timer_guard = control_time.evaluate_guard(
            previous_guard,
            current_sample,
            minimum_s=duration,
        )
    else:
        timer_guard = control_time.begin_guard(
            duration,
            current_sample,
            minimum_s=duration,
            epoch_mode=control_time.EPOCH_MODE_SAME_BOOT_MONOTONIC,
        )
    blocked = bool(
        timer_guard.get("active") is not True
        or timer_guard.get("fail_closed") is True
    )
    return {
        "blocked": blocked,
        "effective_block": bool(blocked and signal_release_allowed),
        "timer_guard": {} if blocked else copy.deepcopy(timer_guard),
        "runtime_state": runtime,
        "reason": (
            "budget_loss_expired"
            if blocked
            else "budget_loss_grace_active"
        ),
        "evidence_limit": bool(timer_guard.get("fail_closed") is True),
    }

def heatpump_ww_temperature_below_target(wp_status=None, wp_data=None, target_temp_c=None, fallback_target_c=0.0):
    """Return (below_target, actual, target) for warm-water stop protection."""

    status = wp_status if isinstance(wp_status, dict) else {}
    data = wp_data if isinstance(wp_data, dict) else {}
    actual_raw = data.get("Warmwasser_Ist", data.get("Warmwasser-Ist"))
    if actual_raw is None:
        return False, None, None
    target_raw = target_temp_c
    if target_raw is None:
        target_raw = status.get("WW_Setpoint", data.get("Warmwasser_Soll", data.get("Warmwasser-Soll", fallback_target_c)))
    actual = _safe_float(actual_raw, -999.0)
    target = _safe_float(target_raw, _safe_float(fallback_target_c, 0.0))
    if actual < -100.0 or target <= 0.0:
        return False, actual, target
    return actual < (target - 0.05), actual, target

def heatpump_ww_cycle_min_runtime_guard(
    target_ww_mode,
    target_ww_temp,
    wp_status=None,
    wp_data=None,
    *,
    started_ts=0.0,
    latched_target_c=0.0,
    now_ts=None,
    min_runtime_s=None,
    abort_allowed=False,
    physical_running=None,
    retain_episode=False,
):
    """Schützt WW ab physischem Verdichterstart, nicht ab Sollwertauftrag."""

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    min_s = max(float(heat_policy.WW_CYCLE_MIN_RUNTIME_S), _safe_float(min_runtime_s, heat_policy.WW_CYCLE_MIN_RUNTIME_S))
    start_value = _safe_float(started_ts, 0.0)
    requested = _safe_int(target_ww_mode, 0) == 1
    target_value = _safe_float(
        target_ww_temp if target_ww_temp is not None else latched_target_c,
        _safe_float(latched_target_c, 0.0),
    )
    below_target, actual_c, resolved_target_c = heatpump_ww_temperature_below_target(
        wp_status,
        wp_data,
        target_value if target_value > 0.0 else None,
        _safe_float(latched_target_c, 0.0),
    )
    target_known = resolved_target_c is not None and _safe_float(resolved_target_c, 0.0) > 0.0
    if target_known:
        target_value = _safe_float(resolved_target_c, target_value)
    if physical_running is None:
        physical_running = heatpump_ww_cycle_running(
            wp_status,
            wp_data,
            ww_requested=True,
        )
    physical_running = bool(physical_running)

    if requested:
        if actual_c is not None and not below_target:
            return {
                "target_ww_mode": target_ww_mode,
                "target_ww_temp": target_ww_temp,
                "started_ts": start_value if retain_episode else 0.0,
                "target_c": target_value if retain_episode and start_value > 0.0 else 0.0,
                "hold_active": False,
                "remaining_s": 0.0,
                "reason": "target_reached",
            }
        if start_value <= 0.0 and physical_running:
            start_value = now_value
        return {
            "target_ww_mode": 1,
            "target_ww_temp": target_ww_temp if target_ww_temp is not None else target_value,
            "started_ts": start_value,
            "target_c": target_value,
            "hold_active": False,
            "remaining_s": (
                max(0.0, min_s - max(0.0, now_value - start_value))
                if start_value > 0.0
                else 0.0
            ),
            "reason": "physical_running" if physical_running else "requested_waiting_for_physical_start",
        }

    if (
        start_value <= 0.0
        and physical_running
        and target_value > 0.0
        and below_target
        and not abort_allowed
    ):
        # Der Verdichter kann zwischen Sollwertauftrag und Folgetakt anlaufen,
        # während das Budget bereits entfällt. Das vorgemerkte Ziel ordnet
        # diesen physischen Start noch dem begonnenen WW-Zyklus zu.
        start_value = now_value

    if start_value <= 0.0:
        return {
            "target_ww_mode": target_ww_mode,
            "target_ww_temp": target_ww_temp,
            "started_ts": start_value if retain_episode else 0.0,
            "target_c": target_value if retain_episode and start_value > 0.0 else 0.0,
            "hold_active": False,
            "remaining_s": 0.0,
            "reason": "idle",
        }

    elapsed_s = max(0.0, now_value - start_value)
    remaining_s = max(0.0, min_s - elapsed_s)
    target_reached = bool(actual_c is not None and not below_target)
    if abort_allowed or target_reached or remaining_s <= 0.0:
        return {
            "target_ww_mode": target_ww_mode,
            "target_ww_temp": target_ww_temp,
            "started_ts": start_value if retain_episode else 0.0,
            "target_c": target_value if retain_episode and start_value > 0.0 else 0.0,
            "hold_active": False,
            "remaining_s": 0.0,
            "reason": "abort_allowed" if abort_allowed else ("target_reached" if target_reached else "min_runtime_done"),
        }

    hold_target = target_value if target_value > 0.0 else _safe_float(target_ww_temp, 0.0)
    return {
        "target_ww_mode": 1,
        "target_ww_temp": hold_target if hold_target > 0.0 else target_ww_temp,
        "started_ts": start_value,
        "target_c": hold_target,
        "hold_active": True,
        "remaining_s": remaining_s,
        "reason": "min_runtime_hold",
    }

def _heat_contract_ts(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        parsed = float(value)
        if parsed > 10_000_000_000:
            parsed /= 1000.0
        return parsed if math.isfinite(parsed) and parsed > 0.0 else None
    text = str(value).strip()
    if not text:
        return None
    try:
        parsed = float(text)
        if parsed > 10_000_000_000:
            parsed /= 1000.0
        return parsed if math.isfinite(parsed) and parsed > 0.0 else None
    except ValueError:
        pass
    try:
        normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
        return datetime.fromisoformat(normalized).timestamp()
    except Exception:
        return None


def _heat_contract_revision(value):
    text = str(value or "")
    return bool(re.fullmatch(r"sha256:[0-9a-f]{64}", text))


def heat_price_boost_evidence_contract(
    live_data,
    forecast_result,
    *,
    now_ts=None,
    horizon_h=24.0,
):
    """Bewertet die kanonische Wärme-/PV-Projektion rein diagnostisch.

    PV wird mit P10, sonst 70 Prozent P50 oder frischer Punktprognose bewertet.
    Lasten verwenden P50 oder gültige Punkte; die Diagnose erteilt keine Freigabe.
    """

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    required_h = max(0.25, _safe_float(horizon_h, 24.0))
    required_s = required_h * 3600.0
    base = {
        "schema_version": "heat_price_boost_evidence_v1",
        "evidence_status": "EVIDENCE_LIMIT",
        "eligible": False,
        "selected": False,
        "executable": False,
        "confirmed": False,
        "shadow_only": True,
        "commands_allowed": False,
        "heat_forecast_valid": False,
        "heat_forecast_need_kwh": None,
        "pv_coverage_valid": False,
        "pv_coverage_kwh": None,
        "pv_method": None,
        "load_method": None,
        "conservative_pv_coverage_valid": False,
        "horizon_h": round(required_h, 3),
        "plan_id": None,
        "slot_id": None,
        "input_revisions": None,
    }
    heat_need = _safe_float(getattr(forecast_result, "need_kwh", None), -1.0)
    heat_coverage_h = _safe_float(getattr(forecast_result, "coverage_h", None), 0.0)
    heat_horizon_h = _safe_float(getattr(forecast_result, "horizon_h", None), 0.0)
    heat_valid = bool(
        forecast_result is not None
        and getattr(forecast_result, "valid", False)
        and not getattr(forecast_result, "stale", False)
        and str(getattr(forecast_result, "quality", "")) == "ml_prediction"
        and heat_need >= 0.0
        and heat_horizon_h + 1e-6 >= required_h
        and heat_coverage_h + 1e-6 >= required_h
    )
    if not heat_valid:
        reason = (
            "heat_forecast_horizon_incomplete"
            if forecast_result is not None
            and heat_horizon_h + 1e-6 >= required_h
            and heat_coverage_h + 1e-6 < required_h
            else "heat_forecast_not_authoritative"
        )
        return {
            **base,
            "reason": reason,
            "heat_forecast_need_kwh": heat_need if heat_need >= 0.0 else None,
        }

    payload = live_data if isinstance(live_data, dict) else {}
    plan_meta = payload.get("storage_plan_meta") if isinstance(payload.get("storage_plan_meta"), dict) else {}
    projection = (
        payload.get("heat_price_boost_forecast")
        if isinstance(payload.get("heat_price_boost_forecast"), dict)
        else {}
    )
    plan_id = str(plan_meta.get("plan_id") or "")
    projection_plan_id = str(projection.get("plan_id") or "")
    input_revisions = (
        plan_meta.get("input_revisions")
        if isinstance(plan_meta.get("input_revisions"), dict)
        else {}
    )
    required_revisions = ("pv_ensemble", "load_ensemble", "config")
    binding_valid = bool(
        _heat_contract_revision(plan_id)
        and projection.get("schema_version") == "heat_price_boost_forecast_v1"
        and projection_plan_id == plan_id
        and all(_heat_contract_revision(input_revisions.get(key)) for key in required_revisions)
    )
    if not binding_valid:
        return {
            **base,
            "reason": "storage_plan_binding_invalid",
            "heat_forecast_valid": True,
            "heat_forecast_need_kwh": heat_need,
            "plan_id": plan_id or None,
            "input_revisions": input_revisions or None,
        }

    valid_from = _heat_contract_ts(plan_meta.get("valid_from"))
    valid_until = _heat_contract_ts(plan_meta.get("valid_until"))
    horizon_end = _heat_contract_ts(plan_meta.get("horizon_end"))
    generated_at = _heat_contract_ts(plan_meta.get("generated_at"))
    plan_active = bool(
        valid_from is not None
        and valid_until is not None
        and generated_at is not None
        and valid_from <= now_value < valid_until + 300.0
        and generated_at <= now_value + 60.0
        and now_value - generated_at <= 30 * 60
        and horizon_end is not None
        and horizon_end + 1e-6 >= now_value + required_s
    )
    if not plan_active:
        return {
            **base,
            "reason": "storage_plan_stale_or_inactive",
            "heat_forecast_valid": True,
            "heat_forecast_need_kwh": heat_need,
            "plan_id": plan_id,
            "input_revisions": input_revisions,
        }

    try:
        from ..Heat.tariff_shift import forecast_contract
    except ImportError:
        from Heat.tariff_shift import forecast_contract
    forecast = forecast_contract(payload, now_value, now_value + required_s)
    return {
        **base,
        "reason": "forecast_evidence_limit" if forecast["valid"] else forecast["reason"],
        "heat_forecast_valid": True,
        "heat_forecast_need_kwh": round(max(0.0, heat_need), 4),
        "pv_coverage_valid": forecast["valid"],
        "pv_coverage_kwh": round(forecast["pv_cover_kwh"], 4) if forecast["valid"] else None,
        "pv_method": forecast["pv_method"],
        "load_method": forecast["load_method"],
        "plan_id": plan_id,
        "slot_id": next((row.get("slot_id") for row in (projection.get("slots") or [])
                         if (_heat_contract_ts(row.get("end_ts_ms")) or 0) > now_value), None),
        "input_revisions": input_revisions,
    }


def build_heat_intent_shadow_projection(
    live_data,
    *,
    now_ts=None,
    heat_policy_decision=None,
):
    """Validiert den Plan-Candidate quer gegen die aktuelle Laufzeitprojektion.

    Das Ergebnis ist ausschließlich Diagnose. Selbst ein vollständig
    konsistenter Shadow-Intent bleibt ``commands_allowed=False`` und wird von
    keinem Preis-, Ziel- oder Treiberpfad gelesen.
    """

    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    payload = live_data if isinstance(live_data, dict) else {}
    projection = (
        payload.get("heat_price_boost_forecast")
        if isinstance(payload.get("heat_price_boost_forecast"), dict)
        else {}
    )
    plan_meta = (
        payload.get("storage_plan_meta")
        if isinstance(payload.get("storage_plan_meta"), dict)
        else {}
    )
    runtime = (
        payload.get("storage_dispatch_runtime")
        if isinstance(payload.get("storage_dispatch_runtime"), dict)
        else {}
    )
    candidate = (
        projection.get("candidate")
        if isinstance(projection.get("candidate"), dict)
        else None
    )
    reasons = []
    plan_id = str(plan_meta.get("plan_id") or "")
    projection_plan_id = str(projection.get("plan_id") or "")
    runtime_plan_id = str(runtime.get("plan_id") or "")
    runtime_slot_id = str(runtime.get("slot_id") or "")
    input_revisions = (
        plan_meta.get("input_revisions")
        if isinstance(plan_meta.get("input_revisions"), dict)
        else {}
    )

    if projection.get("schema_version") != "heat_price_boost_forecast_v1":
        reasons.append("HEAT_PROJECTION_SCHEMA_INVALID")
    if not _heat_contract_revision(plan_id):
        reasons.append("PLAN_ID_INVALID")
    if projection_plan_id != plan_id:
        reasons.append("PROJECTION_PLAN_ID_MISMATCH")
    if runtime.get("schema_version") != "storage_dispatch_runtime_v1":
        reasons.append("STORAGE_RUNTIME_SCHEMA_INVALID")
    if runtime.get("plan_valid") is not True:
        reasons.append("STORAGE_RUNTIME_PLAN_NOT_VALID")
    if runtime_plan_id != plan_id:
        reasons.append("STORAGE_RUNTIME_PLAN_ID_MISMATCH")
    if not _heat_contract_revision(runtime_slot_id):
        reasons.append("STORAGE_RUNTIME_SLOT_ID_INVALID")

    generated_at = _heat_contract_ts(plan_meta.get("generated_at"))
    valid_from = _heat_contract_ts(plan_meta.get("valid_from"))
    valid_until = _heat_contract_ts(plan_meta.get("valid_until"))
    if (
        generated_at is None
        or valid_from is None
        or valid_until is None
        or not (valid_from <= now_value < valid_until)
        or generated_at > now_value + 60.0
        or now_value - generated_at > 30 * 60
    ):
        reasons.append("PLAN_NOT_CURRENT")

    if candidate is None:
        reasons.append("HEAT_INTENT_CANDIDATE_MISSING")
        draft_intent = heat_intent.validate_heat_intent_candidate(None)
    else:
        binding = (
            candidate.get("binding")
            if isinstance(candidate.get("binding"), dict)
            else {}
        )
        if binding.get("plan_id") != plan_id:
            reasons.append("CANDIDATE_PLAN_ID_MISMATCH")
        if binding.get("plan_revision") != plan_id:
            reasons.append("CANDIDATE_PLAN_REVISION_MISMATCH")
        if binding.get("slot_id") != runtime_slot_id:
            reasons.append("CANDIDATE_SLOT_ID_MISMATCH")
        if binding.get("slot_revision") != runtime_slot_id:
            reasons.append("CANDIDATE_SLOT_REVISION_MISMATCH")

        inputs = (
            candidate.get("inputs")
            if isinstance(candidate.get("inputs"), dict)
            else {}
        )
        user = inputs.get("user") if isinstance(inputs.get("user"), dict) else {}
        capability = (
            inputs.get("capability")
            if isinstance(inputs.get("capability"), dict)
            else {}
        )
        forecast_evidence = (
            inputs.get("forecast_evidence")
            if isinstance(inputs.get("forecast_evidence"), dict)
            else {}
        )
        heat_evidence = (
            forecast_evidence.get("heat_need")
            if isinstance(forecast_evidence.get("heat_need"), dict)
            else {}
        )
        pv_evidence = (
            forecast_evidence.get("pv_coverage")
            if isinstance(forecast_evidence.get("pv_coverage"), dict)
            else {}
        )
        config_revision = input_revisions.get("config")
        if (
            not _heat_contract_revision(config_revision)
            or user.get("revision") != config_revision
            or capability.get("revision") != config_revision
        ):
            reasons.append("CANDIDATE_CONFIG_REVISION_MISMATCH")
        if heat_evidence.get("source_revision") != input_revisions.get("load_ensemble"):
            reasons.append("CANDIDATE_HEAT_REVISION_MISMATCH")
        method_revision = forecast_evidence.get("method_revision")
        expected_pv_revision = heat_intent.revision_hash({
            "pv_ensemble": input_revisions.get("pv_ensemble"),
            "load_ensemble": input_revisions.get("load_ensemble"),
            "method_revision": method_revision,
        })
        if pv_evidence.get("source_revision") != expected_pv_revision:
            reasons.append("CANDIDATE_PV_REVISION_MISMATCH")
        if candidate.get("selected") is True:
            # Preisfenster, Storage-Budget, Policy-/Root-Generation und Ack
            # sind in v1 noch nicht vollständig gebunden. Eine Auswahl wäre
            # deshalb selbst bei struktureller Konsistenz unzulässig.
            reasons.append("CANDIDATE_SELECTION_NOT_SUPPORTED_IN_V1")
        draft_intent = heat_intent.validate_heat_intent_candidate(candidate)

    draft_validation = heat_intent.validate_heat_intent(draft_intent)
    if draft_validation.get("valid") is not True:
        reasons.append("HEAT_INTENT_CONTRACT_INVALID")
    reasons = list(dict.fromkeys(reasons))
    if reasons:
        exported_intent = heat_intent.validate_heat_intent_candidate(None)
    else:
        exported_intent = draft_intent

    policy_owner = str(
        getattr(heat_policy_decision, "owner", None) or ""
    ).strip()
    intent_id = exported_intent.get("intent_id")
    owner_binding_id = (
        heat_intent.revision_hash({
            "intent_id": intent_id,
            "policy_owner": policy_owner,
        })
        if isinstance(intent_id, str) and intent_id and policy_owner
        else None
    )
    return exported_intent, {
        "schema_version": "heat_intent_runtime_validation_v1",
        "validation_valid": bool(
            draft_validation.get("valid") is True and not reasons
        ),
        "binding_valid": not reasons,
        "activation_authorized": False,
        "shadow_only": True,
        "commands_allowed": False,
        "executable": False,
        "confirmed": False,
        "plan_id": plan_id or None,
        "slot_id": runtime_slot_id or None,
        "candidate_id": (
            candidate.get("candidate_id")
            if isinstance(candidate, dict)
            else None
        ),
        "intent_id": exported_intent.get("intent_id"),
        "policy_owner": policy_owner or None,
        "owner_binding_id": owner_binding_id,
        "evidence_status": exported_intent.get("status"),
        "policy_target_state": getattr(
            heat_policy_decision,
            "target_state",
            None,
        ),
        "reason_codes": reasons or ["VALIDATED_EFFECTLESS_SHADOW"],
    }


def build_heatpump_policy_decision(
    *,
    config,
    now_ts,
    auto_mode,
    wp,
    wp_data,
    wp_status,
    at_mittel,
    heizgrenze_temp,
    conf_wws,
    conf_hz,
    free_for_limbs_w,
    grid_start_limit,
    soc,
    min_soc,
    current_price,
    price_action,
    price_pause_limit,
    price_hard_limit,
    market_heatpump_release,
    legacy_price_heatpump_active,
    predump_heatpump_active,
    boost_active,
    price_boost_active,
    is_ww_timer_running,
    ww_cycle_started_ts=0.0,
    source_protection_active,
    restart_block_remaining_s,
    price_block_started_ts,
    boost_delivered_kwh,
    price_block_control_authorized=False,
    previous_target_state=heat_policy.TARGET_NORMAL,
    previous_sg_ready_state=heat_policy.SG_READY_NORMAL,
    previous_available_budget_w=0,
    forecast_result=None,
    wp_type=None,
):
    """Translate Energy-Manager state into the central heat policy contract."""

    temp_ctx = _heat_policy_temperature_context(config, wp_data, at_mittel, heizgrenze_temp, conf_wws, conf_hz,
                                                wp_status=wp_status)
    if forecast_result is None:
        forecast_result = heat_forecast.predict_wp_energy_need_kwh(
            forecast_temp_c=_safe_float(at_mittel, 8.0),
            now_ts=now_ts,
            user_fallback_kwh=_heat_policy_user_fallback_kwh(config),
        )
    forecast_deficit_kwh = heat_forecast.calculate_heat_deficit_kwh(
        forecast_result.need_kwh,
        delivered_kwh=boost_delivered_kwh,
    )
    price_value = _safe_float(current_price, 99.9)
    price_valid = current_price is not None and price_value < 99.0
    expensive_price_window_active = bool(price_valid and price_value >= _safe_float(price_pause_limit, 35.0))
    low_price_window_active = bool(
        price_action == "BOOST"
        or bool(legacy_price_heatpump_active)
        or heatpump_negative_price_release_requested(
            market_heatpump_release
        )
    )
    market_end_ts = _market_release_end_ts_s(market_heatpump_release if isinstance(market_heatpump_release, dict) else {})
    window_end_ts = market_end_ts
    required_w = abs(_safe_int(grid_start_limit, -3500))
    pv_budget_w = max(0, _safe_int(free_for_limbs_w, 0))
    predump_budget_w = pv_budget_w if predump_heatpump_active else 0
    battery_empty_soc = _safe_float(_heat_config_value(config, ("heat_price_block_empty_soc",), max(5.0, min(15.0, _safe_float(min_soc, 80.0) - 20.0))), 10.0)
    summer_mode = _safe_float(at_mittel, 20.0) > _safe_float(heizgrenze_temp, 10.0)
    ww_requested = bool(boost_active or price_boost_active or predump_heatpump_active or is_ww_timer_running)
    ww_cycle_running = bool(
        luxtronik_ww_runtime_state(wp_status, wp_data).get("ww_running")
        is True
        if _safe_int(wp_type, -1) == 0
        else heatpump_ww_cycle_running(
            wp_status,
            wp_data,
            ww_requested=ww_requested,
        )
    )
    operating_mode = normalize_luxtronik_operating_mode(
        wp_data.get("Betriebsart") if isinstance(wp_data, dict) else None
    )
    operating_text = str(
        wp_data.get("Betriebszustand", "") if isinstance(wp_data, dict) else ""
    ).casefold()
    defrost_active = bool(
        operating_mode == 4
        or "abtau" in operating_text
        or "defrost" in operating_text
    )
    legionella_active = bool(
        "legion" in operating_text
        or "desinfektion" in operating_text
    )
    ctx = heat_policy.HeatPolicyInput(
        now_ts=now_ts,
        auto_enabled=bool(auto_mode),
        heat_enabled=bool(wp),
        heatpump_configured=bool(wp),
        heater_configured=False,
        pv_available_budget_w=pv_budget_w,
        pv_start_w=required_w,
        pv_stop_w=max(0, min(required_w, 500)),
        pv_hysteresis_active=bool(previous_target_state == heat_policy.TARGET_PV_SURPLUS),
        predump_available_budget_w=predump_budget_w,
        low_price_window_active=low_price_window_active,
        expensive_price_window_active=expensive_price_window_active,
        price_quality_valid=price_valid,
        current_price_ct=price_value if price_valid else None,
        price_window_end_ts=window_end_ts,
        price_pain_limit_ct=_safe_float(price_pause_limit, 45.0),
        battery_empty=bool(_safe_float(soc, 0.0) <= battery_empty_soc),
        price_block_started_ts=price_block_started_ts if price_block_started_ts and price_block_started_ts > 0 else None,
        price_block_control_authorized=bool(
            price_block_control_authorized
        ),
        forecast_need_kwh=forecast_result.need_kwh,
        forecast_deficit_kwh=forecast_deficit_kwh,
        forecast_valid=bool(forecast_result.valid and not forecast_result.stale),
        forecast_source=forecast_result.source,
        forecast_quality=forecast_result.quality,
        boost_delivered_kwh=boost_delivered_kwh,
        control_cycle_s=60.0,
        heatpump_grid_boost_enable=True,
        heatpump_grid_boost_max_w=max(0, required_w),
        temperature_valid=bool(temp_ctx["temperature_valid"]),
        temperature_c=temp_ctx["temperature_c"],
        temperature_min_c=temp_ctx["temperature_min_c"],
        temperature_max_c=temp_ctx["temperature_max_c"],
        ww_cycle_requested=bool(price_action == "BOOST" and summer_mode),
        ww_cycle_running=ww_cycle_running,
        ww_cycle_started_ts=ww_cycle_started_ts,
        defrost_active=defrost_active,
        legionella_active=legionella_active,
        source_protection_active=bool(source_protection_active),
        restart_block_remaining_s=max(0.0, _safe_float(restart_block_remaining_s, 0.0)),
        previous_target_state=previous_target_state,
        previous_sg_ready_state=previous_sg_ready_state,
        previous_available_budget_w=previous_available_budget_w,
    )
    return heat_policy.decide_heat_policy(ctx), forecast_result

def send_webpush(config_key, title, body, url="/", actions=None):
    """
    Hilfsfunktion: Prüft, ob der Nutzer in e3dc_v4.json die Benachrichtigung
    (z.B. push_notify_soc = 1) aktiviert hat und verschickt dann die Push-Nachricht über send_push.py.
    """
    push_enabled = False
    try:
        if os.path.exists(V4_CONFIG_PATH):
            with open(V4_CONFIG_PATH, 'r', encoding='utf-8') as f:
                v4_data = json.load(f)
                val = v4_data.get(config_key)
                if val in [1, '1', True, 'true']:
                    push_enabled = True
    except Exception as e:
        logger.error(f"Fehler beim Web-Push Config-Lesen ({config_key}): {e}")

    if push_enabled:
        logger.info(f"Sende Web-Push '{title}': {body}")
        try:
            install_root = os.path.dirname(os.path.dirname(os.path.abspath(script_dir)))
            push_script = os.path.join(install_root, "Installer", "send_push.py")
            cmd_python = sys.executable if os.path.isabs(sys.executable) and os.path.isfile(sys.executable) else ""

            if cmd_python and os.path.exists(push_script):
                # Wir rufen es asynchron (fire and forget) per subprocess auf,
                # damit der energy_manager nicht auf eine Antwort der Apple/Google Server warten muss!
                cmd_args = [cmd_python, push_script, title, body, "--url", url]
                if actions:
                    cmd_args.extend(["--actions", actions])

                subprocess.Popen(cmd_args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                logger.error("Push-Aufruf blockiert: Release-Skript oder aktueller Interpreter fehlt")
        except Exception as e:
             logger.error(f"Fehler beim Web-Push Aufruf: {e}")

def setup_logging():
    """Initialisiert ein rotierendes Logfile für den Energy Manager."""
    ensure_utf8_stdio()
    os.makedirs(LOG_DIR, exist_ok=True)
    log_file = os.path.join(LOG_DIR, "energy_manager.log")

    logger.setLevel(logging.INFO)

    formatter = logging.Formatter('%(asctime)s - %(message)s', datefmt='%d.%m %H:%M:%S')

    if not logger.handlers:
        # 1. Dateiausgabe (für das Web-Dashboard)
        file_handler = RotatingFileHandler(log_file, maxBytes=1024*1024, backupCount=1, encoding='utf-8')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # 2. Konsolenausgabe (für journalctl)
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    # Berechtigungen für das Logfile setzen, damit es vom Webserver gelesen werden kann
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
            "update-prozess",
            "konfiguration aktualisiert",
            "start pv-boost",
            "stop pv-boost",
            "preis-steuerung",
            "superintelligence beendet",
            "morning-boost beendet",
        ),
    )
    try:
        os.chmod(log_file, 0o664)
        # Owner/Group vom Verzeichnis erben
        st = os.stat(LOG_DIR)
        os.chown(log_file, st.st_uid, st.st_gid)
    except Exception: pass
    return logger

# Verzeichnis für Archiv erstellen
if not os.path.exists(BACKUP_DIR):
    os.makedirs(BACKUP_DIR)

def read_e3dc_config_value_raw(key):
    """Liest einen Rohwert aus der e3dc_v4.json."""
    try:
        if os.path.exists(V4_CONFIG_PATH):
            with open(V4_CONFIG_PATH, 'r', encoding='utf-8') as f:
                v4_data = json.load(f)
                val = v4_data.get(key)
                if val is not None:
                    if isinstance(val, bool): return "1" if val else "0"
                    return str(val).strip()
    except Exception: pass
    return None

def read_e3dc_config_value(key, default=None):
    """Liest einen Wert aus e3dc_v4.json und gibt einen Default zurueck, falls nicht gefunden."""
    value = read_e3dc_config_value_raw(key)
    if value is None:
        return default
    # Konvertiere 'true'/'false' Strings zu Booleans, Zahlen zu Zahlen etc.
    if value.lower() in ['true', '1']: return 1
    if value.lower() in ['false', '0']: return 0
    try: return float(value)
    except ValueError: return value

def load_e3dc_config_dict():
    """Liest die gesamte V4 JSON Config in ein Dictionary (Performance)."""
    config = {}
    try:
        if os.path.exists(V4_CONFIG_PATH):
            with open(V4_CONFIG_PATH, 'r', encoding='utf-8') as f:
                v4_data = json.load(f)
                for k, v in v4_data.items():
                    val = v
                    if isinstance(v, str):
                        v_lower = v.strip().lower()
                        if v_lower in ['true', '1']: val = 1
                        elif v_lower in ['false', '0']: val = 0
                    elif isinstance(v, bool):
                        val = 1 if v else 0
                    config[k.strip().lower()] = val
    except Exception as e:
        logger = logging.getLogger("EnergyManager")
        logger.error(f"Fehler beim Laden von e3dc_v4.json: {e}")

    return config

def get_cfg_value(config_dict, key, default=None):
    """Holt Wert aus dem Cache-Dict."""
    if config_dict is None: return default
    val = config_dict.get(key.lower(), default)
    if val == '': return default
    try: return float(val)
    except (ValueError, TypeError): return val

def get_cfg_int(config_dict, key, default=0):
    val = get_cfg_value(config_dict, key, default)
    try: return int(float(val))
    except: return default

def cleanup_legacy_energy_state_file(path=LEGACY_ENERGY_STATE_FILE):
    """Remove stale Morning-Boost/SI state left by pre-V5 Energy Manager runs."""
    if not os.path.exists(path):
        return False
    mode = "unknown"
    try:
        with open(path, "r", encoding="utf-8") as f:
            state_data = json.load(f)
            mode = str(state_data.get("mode") or mode)
    except Exception:
        pass
    try:
        os.remove(path)
        logger.info("Entferne alten Energy-Manager-Status %s: V5 nutzt Pre-Dump, Ladekurve und Storage-Manager-Aufträge.", mode)
        return True
    except Exception as exc:
        logger.debug("Alter Energy-Manager-Status konnte nicht entfernt werden: %s", exc)
        return False


ENERGY_RESTART_CHECKPOINT_KEYS = (
    "automatic_heat_foreign_sg_endpoint",
    "automatic_heat_foreign_sg_release_pending",
    "automatic_heat_foreign_restart_not_before_ts",
    "wp_compressor_observation_valid",
    "wp_compressor_running",
    "wp_compressor_last_start_ts",
    "wp_compressor_last_stop_ts",
    "heatpump_pv_state",
    "heatpump_pv_transition",
    "daily_boost_counter",
    "last_pv_boost_time",
    "last_wp_command_time",
    "last_notstrom_status",
    "boost_active",
    "price_boost_active",
    "pre_pause_active",
    "pv_pause_active",
    "pv_pause_blocked_until",
    "wp_last_pv_boost_start_ts",
    "wp_last_pv_boost_stop_ts",
    "heatpump_positive_signal_started_ts",
    "heatpump_positive_signal_demand_class",
    "heatpump_positive_signal_hold_guard",
    "heatpump_user_stop",
    "heatpump_soc_runtime_episodes",
    "luxtronik_ww_budget_loss_guard_state",
    "luxtronik_ww_budget_loss_blocked_until_fresh_budget",
    "heatpump_budget_demand_first_seen_ts",
    "wp_last_ww_cycle_start_ts",
    "wp_last_ww_cycle_target_c",
    "wp_curr_ext_ww",
    "wp_curr_ext_hz",
    "wp_curr_ext_khl",
    "idm_ext_ww",
    "idm_ext_hz",
    "idm_ext_khl",
    "predump_heatpump_active",
    "predump_heatpump_started_ts",
    "predump_heatpump_hold_until",
    "heat_price_block_started_ts",
    "heat_policy_boost_delivered_kwh",
)
# Beobachtungsgültigkeit und momentaner Laufwert bleiben im Payload
# und im erzwungenen Neustartcheckpoint. Nur die gemessenen Start-/Stoppanker
# erzeugen eine Laufwechselkante; Messlücken allein schreiben nicht erneut.
ENERGY_RESTART_SEMANTIC_KEYS = (
    "automatic_heat_foreign_sg_endpoint",
    "automatic_heat_foreign_sg_release_pending",
    "automatic_heat_foreign_restart_not_before_ts",
    "wp_compressor_last_start_ts",
    "wp_compressor_last_stop_ts",
    "heatpump_pv_transition",
    "daily_boost_counter",
    "last_notstrom_status",
    "boost_active",
    "price_boost_active",
    "pre_pause_active",
    "pv_pause_active",
    "heatpump_positive_signal_started_ts",
    "heatpump_positive_signal_demand_class",
    "heatpump_soc_runtime_episodes",
    "luxtronik_ww_budget_loss_blocked_until_fresh_budget",
    "wp_last_ww_cycle_start_ts",
    "wp_last_ww_cycle_target_c",
    "wp_curr_ext_ww",
    "wp_curr_ext_hz",
    "wp_curr_ext_khl",
    "idm_ext_ww",
    "idm_ext_hz",
    "idm_ext_khl",
    "predump_heatpump_active",
    "pv_pause_hold_active",
    "predump_heatpump_hold_active",
)
CAR_SESSION_SEMANTIC_KEYS = (
    "start_soc",
    "start_kwh",
    "last_car_ts",
    "last_manual_ts",
    "soc_source_ts",
    "car_id",
    "car_capacity",
    "is_manual",
    "soc_source",
    "soc_rule_confirmed",
    "target_soc",
    "charging",
)


def build_energy_restart_checkpoint(live_state, now_ts=None):
    """Reduziert den großen Live-Status auf den Restart-/Safety-Vertrag."""

    current_ts = time.time() if now_ts is None else float(now_ts)
    checkpoint = {
        "schema_version": "energy_manager_restart_checkpoint_v1",
        "ts": datetime.fromtimestamp(current_ts).isoformat(),
    }
    if isinstance(live_state, dict):
        for key in ENERGY_RESTART_CHECKPOINT_KEYS:
            if key in live_state:
                checkpoint[key] = live_state.get(key)
    checkpoint["pv_pause_hold_active"] = bool(
        _safe_float(checkpoint.get("pv_pause_blocked_until"), 0.0) > current_ts
    )
    checkpoint["predump_heatpump_hold_active"] = bool(
        _safe_float(checkpoint.get("predump_heatpump_hold_until"), 0.0) > current_ts
    )
    return checkpoint


def persist_energy_restart_checkpoint(path, live_state, runtime_state, *, now_ts=None, force=False):
    checkpoint = build_energy_restart_checkpoint(live_state, now_ts=now_ts)
    active_runtime_state = any(
        bool(checkpoint.get(key))
        for key in (
            "boost_active",
            "price_boost_active",
            "pre_pause_active",
            "pv_pause_active",
            "predump_heatpump_active",
            "pv_pause_hold_active",
            "predump_heatpump_hold_active",
            "heatpump_positive_signal_started_ts",
            "wp_curr_ext_ww",
            "wp_curr_ext_hz",
            "wp_curr_ext_khl",
            "idm_ext_ww",
            "idm_ext_hz",
            "idm_ext_khl",
        )
    )
    return write_bounded_json_checkpoint(
        path,
        checkpoint,
        runtime_state,
        semantic_keys=ENERGY_RESTART_SEMANTIC_KEYS,
        heartbeat_s=(
            ENERGY_STATE_CHECKPOINT_ACTIVE_HEARTBEAT_S
            if active_runtime_state
            else ENERGY_STATE_CHECKPOINT_IDLE_HEARTBEAT_S
        ),
        now_ts=now_ts,
        force=force,
        warn_label="Energy-Manager-Restart-Checkpoint",
    )


def car_session_paths(wb_idx):
    wb_id = int(wb_idx)
    live_name = "car_charge_session.json" if wb_id == 1 else f"car_charge_session_wb{wb_id}.json"
    legacy_name = live_name
    return {
        "live": os.path.join("/var/www/html/ramdisk", live_name),
        "checkpoint": os.path.join(
            "/var/www/html/data",
            f"car_charge_session_checkpoint_wb{wb_id}.json",
        ),
        "legacy": os.path.join("/var/www/html/tmp", legacy_name),
    }


def load_car_session_state(wb_idx, paths=None, now_ts=None):
    """Liest RAM zuerst, danach neuen Checkpoint und zuletzt den Altpfad."""

    candidates = paths or car_session_paths(wb_idx)
    current_ts = time.time() if now_ts is None else float(now_ts)
    for key, max_age_s in (
        ("live", 300.0),
        ("checkpoint", 36 * 3600.0),
        ("legacy", 36 * 3600.0),
    ):
        path = candidates.get(key)
        if not path or not os.path.exists(path):
            continue
        try:
            if max(0.0, current_ts - os.path.getmtime(path)) > max_age_s:
                continue
            with open(path, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
            if isinstance(payload, dict):
                return payload, path
        except Exception:
            continue
    return {}, ""


def discard_invalid_car_session_state(
    paths,
    *,
    wb_idx=None,
    checkpoint_runtime=None,
    latest_sessions=None,
):
    """Entfernt einen ungültigen Altanker samt persistenten Wiederladepfaden."""

    candidates = paths if isinstance(paths, dict) else {}
    for path in {
        str(candidates.get(key) or "")
        for key in ("live", "checkpoint", "legacy")
    }:
        if not path:
            continue
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
            pass
    if isinstance(checkpoint_runtime, dict):
        checkpoint_runtime.clear()
    if isinstance(latest_sessions, dict) and wb_idx is not None:
        latest_sessions.pop(int(wb_idx), None)


def persist_car_session_checkpoint(
    path,
    session,
    runtime_state,
    *,
    charging=None,
    now_ts=None,
    force=False,
):
    checkpoint = dict(session or {})
    checkpoint["schema_version"] = "car_charge_session_checkpoint_v1"
    if charging is None:
        charging = bool(checkpoint.get("charging", False))
    checkpoint["charging"] = bool(charging)
    return write_bounded_json_checkpoint(
        path,
        checkpoint,
        runtime_state,
        semantic_keys=CAR_SESSION_SEMANTIC_KEYS,
        heartbeat_s=(
            CAR_SESSION_CHECKPOINT_ACTIVE_HEARTBEAT_S
            if checkpoint["charging"]
            else CAR_SESSION_CHECKPOINT_IDLE_HEARTBEAT_S
        ),
        now_ts=now_ts,
        force=force,
        warn_label="Fahrzeug-Session-Checkpoint",
    )


def load_previous_energy_state(paths=None, now_obj=None):
    """Load the newest Energy-Manager state from ramdisk or persistent data."""
    now_obj = now_obj or datetime.now()
    candidates = []
    for path in paths or (RAMDISK_FILE, ENERGY_STATE_FILE):
        if not path or not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                continue
            ts_obj = None
            raw_ts = data.get("ts")
            if raw_ts:
                try:
                    ts_obj = datetime.fromisoformat(str(raw_ts))
                except Exception:
                    ts_obj = None
            if ts_obj is None:
                ts_obj = datetime.fromtimestamp(os.path.getmtime(path))
            age_s = max(0.0, (now_obj - ts_obj).total_seconds())
            candidates.append((ts_obj.timestamp(), path, data, age_s))
        except Exception as exc:
            logger.debug("Energy-Manager-Status %s nicht lesbar: %s", path, exc)
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    _, path, data, age_s = candidates[0]
    return {"path": path, "data": data, "age_s": age_s}


def restored_heatpump_state_contract(
    saved,
    state_age_s,
    *,
    auto_mode_enabled,
    now_ts=None,
    max_state_age_s=ENERGY_STATE_ACTIVE_RESTORE_MAX_AGE_S,
    restore_withdrawal_bookkeeping=False,
):
    """Übernimmt nach Neustart nur konservative Holds, niemals Aktorzustände."""

    saved = saved if isinstance(saved, dict) else {}
    now_value = time.time() if now_ts is None else _safe_float(now_ts, time.time())
    age_s = max(0.0, _safe_float(state_age_s, max_state_age_s + 1.0))
    max_age_s = max(0.0, _safe_float(max_state_age_s, ENERGY_STATE_ACTIVE_RESTORE_MAX_AGE_S))
    state_fresh = bool(age_s < max_age_s)
    auto_enabled = bool(auto_mode_enabled)

    started_ts = _safe_float(saved.get("wp_last_ww_cycle_start_ts"), 0.0)
    target_c = _safe_float(saved.get("wp_last_ww_cycle_target_c"), 0.0)
    elapsed_s = now_value - started_ts if started_ts > 0.0 else float("inf")
    ww_hold_valid = bool(
        state_fresh
        and auto_enabled
        and started_ts > 0.0
        and 0.0 <= elapsed_s < float(heat_policy.WW_CYCLE_MIN_RUNTIME_S)
        and 20.0 <= target_c <= 70.0
    )

    # Der gespeicherte Verdichterlauf bindet auch einen abgelaufenen WW-Halt.
    # Er wird erst durch eine frische Geräteprobe im neuen Prozess bestätigt.
    run_start = _luxtronik_pv_number(saved.get("wp_compressor_last_start_ts"))
    run_stop = _luxtronik_pv_number(saved.get("wp_compressor_last_stop_ts"))
    episode_checkpoint = (_strict_storage_budget_ts(saved.get("checkpoint_ts"))
                          or _heat_contract_ts(saved.get("ts")))
    ww_episode_valid = bool(state_fresh and age_s <= 45.0 and auto_enabled
        and episode_checkpoint is not None and 0 <= now_value - episode_checkpoint <= 45.0
        and abs(now_value - episode_checkpoint - age_s) <= 5.0
        and saved.get("wp_compressor_observation_valid") is True
        and saved.get("wp_compressor_running") is True
        and run_start is not None and 0 < run_start <= started_ts <= now_value
        and (run_stop is None or run_stop < run_start)
        and 20.0 <= target_c <= 70.0)

    blocked_until = _safe_float(saved.get("pv_pause_blocked_until"), 0.0)
    pause_hold_valid = bool(state_fresh and auto_enabled and blocked_until > now_value)
    active_command_saved = bool(
        saved.get("boost_active")
        or saved.get("pv_pause_active")
        or saved.get("price_boost_active")
        or saved.get("pre_pause_active")
        or _safe_int(saved.get("wp_curr_ext_ww", saved.get("idm_ext_ww", 0)), 0)
        or _safe_int(saved.get("wp_curr_ext_hz", saved.get("idm_ext_hz", 0)), 0)
        or _safe_int(saved.get("wp_curr_ext_khl", saved.get("idm_ext_khl", 0)), 0)
    )
    saved_signal_started_ts = _strict_storage_budget_ts(
        saved.get("heatpump_positive_signal_started_ts")
    )
    saved_signal_hold_guard = (
        copy.deepcopy(saved.get("heatpump_positive_signal_hold_guard"))
        if isinstance(
            saved.get("heatpump_positive_signal_hold_guard"),
            dict,
        )
        else {}
    )
    saved_signal_demand_class = str(
        saved.get("heatpump_positive_signal_demand_class") or "none"
    ).strip().casefold()
    saved_signal_demand_valid = bool(
        saved_signal_demand_class in {
            "ww_immediate_manual",
            "ww_timer_comfort",
            "ww_timer_eco",
            "pre_dump",
            "market_price",
            "price",
            "pv_surplus",
        }
    )
    saved_checkpoint_ts = _strict_storage_budget_ts(
        saved.get("checkpoint_ts")
    )
    checkpoint_age_s = (
        now_value - saved_checkpoint_ts
        if saved_checkpoint_ts is not None
        else None
    )
    signal_timebase_valid = bool(
        checkpoint_age_s is not None
        and checkpoint_age_s >= 0.0
        and abs(checkpoint_age_s - age_s) <= 5.0
    )
    positive_signal_bookkeeping_valid = bool(
        state_fresh
        and (auto_enabled or restore_withdrawal_bookkeeping)
        and saved_signal_started_ts is not None
        and saved_signal_demand_valid
    )
    if positive_signal_bookkeeping_valid and (
        not signal_timebase_valid
        or saved_signal_started_ts > now_value
    ):
        # Eine unklare oder rückwärts gesprungene Wandzeit darf die
        # Mindesthaltezeit nicht verkürzen. Nur die lokale 600-s-Signalkante
        # beginnt konservativ neu; die monotone 150-s-Leistungslease bleibt
        # ausschließlich beim Storage Manager gebunden und wird nicht remintet.
        saved_signal_started_ts = now_value

    if not auto_enabled:
        reason = "Nutzer-Aus: gespeicherte Aktorzustände und Holds verworfen"
    elif not state_fresh:
        reason = "Statusdatei stale: gespeicherte Aktorzustände und Holds verworfen"
    elif positive_signal_bookkeeping_valid or active_command_saved:
        reason = (
            "Physischer Zustand unbekannt: aktive Kommandos verworfen; "
            "nur Zeit-/Demand-Buchhaltung und gültige Schutz-Holds übernommen"
        )
    else:
        reason = "Keine aktiven Aktorkommandos wiederhergestellt"

    return {
        "diagnostic_signature": "HEATPUMP_RESTART_REVALIDATION",
        "state_fresh": state_fresh,
        "state_age_s": age_s,
        "auto_mode_enabled": auto_enabled,
        "physical_state_valid": False,
        "actuator_state_valid": False,
        "restore_active_commands": False,
        "active_command_saved": active_command_saved,
        "positive_signal_bookkeeping_valid": positive_signal_bookkeeping_valid,
        "positive_signal_timebase_status": (
            "wall_time_consistent"
            if signal_timebase_valid
            else "EVIDENCE_LIMIT_REARMED"
        ),
        "heatpump_positive_signal_started_ts": (
            saved_signal_started_ts
            if positive_signal_bookkeeping_valid
            else 0.0
        ),
        "heatpump_positive_signal_demand_class": (
            saved_signal_demand_class
            if positive_signal_bookkeeping_valid
            else "none"
        ),
        "heatpump_positive_signal_hold_guard": (
            saved_signal_hold_guard
            if positive_signal_bookkeeping_valid
            else {}
        ),
        # Vor der ersten frischen Live-Validierung bleibt jeder Neustartzustand
        # sicher gesperrt. Auch ein leerer Cache beweist keinen physischen Stillstand.
        "safe_stop_required": True,
        "ww_hold_restored": ww_hold_valid,
        "ww_episode_restored": ww_episode_valid,
        "ww_cycle_started_ts": started_ts if ww_hold_valid or ww_episode_valid else 0.0,
        "ww_cycle_target_c": target_c if ww_hold_valid or ww_episode_valid else 0.0,
        "pause_hold_restored": pause_hold_valid,
        "pv_pause_blocked_until": blocked_until if pause_hold_valid else 0.0,
        "reason": reason,
    }


def revalidate_restored_heatpump_state(
    contract,
    *,
    live_state_valid,
    auto_mode_enabled,
    actuator_state_valid=False,
    validation_source="heatpump_live",
    now_ts=None,
):
    """Bestätigt nur den frischen physischen Zustand, nie den alten Aktor-Cache."""

    result = dict(contract) if isinstance(contract, dict) else {}
    live_valid = bool(live_state_valid)
    actuator_valid = bool(actuator_state_valid)
    auto_enabled = bool(auto_mode_enabled)
    result["auto_mode_enabled"] = auto_enabled
    result["physical_state_valid"] = bool(live_valid and auto_enabled)
    result["actuator_state_valid"] = bool(actuator_valid and auto_enabled)
    result["validation_source"] = str(validation_source or "unknown")
    result["restore_active_commands"] = False
    if not auto_enabled:
        result["safe_stop_required"] = True
        result["reason"] = "Nutzer-Aus: Wärmepumpe bleibt ohne EMS-Aktorbefehl"
    elif not (live_valid or actuator_valid):
        result["safe_stop_required"] = True
        result["reason"] = "Physischer Zustand weiterhin unbekannt oder stale: sicherer Stillstand"
    else:
        result["safe_stop_required"] = False
        result["revalidated_at"] = time.time() if now_ts is None else _safe_float(now_ts, time.time())
        if actuator_valid and not live_valid:
            result["reason"] = (
                "Frischer Shelly-Relaiszustand validiert; "
                "Policy entscheidet ohne Verdichter- oder Bedarfsannahme neu"
            )
        else:
            result["reason"] = "Frischer physischer Zustand validiert; Policy entscheidet ohne alten Aktor-Cache neu"
    return result


def revalidate_shelly_restart_state(contract, wp, *, auto_mode_enabled, now_ts=None):
    """Liest konfigurierte Shelly-Kontakte einmal frisch und öffnet nur den Aktorpfad."""

    if not isinstance(wp, ShellyHeatpump):
        raise TypeError("ShellyHeatpump erforderlich")
    if not bool(auto_mode_enabled):
        return revalidate_restored_heatpump_state(
            contract,
            live_state_valid=False,
            actuator_state_valid=False,
            auto_mode_enabled=False,
            validation_source="shelly_relay_readback",
            now_ts=now_ts,
        )
    relay_states = wp.refresh_relay_states()
    relay_contract = wp.relay_readback_contract(relay_states)
    result = revalidate_restored_heatpump_state(
        contract,
        live_state_valid=False,
        actuator_state_valid=relay_contract["valid"],
        auto_mode_enabled=True,
        validation_source=relay_contract["source"],
        now_ts=now_ts,
    )
    result["relay_required_contacts"] = relay_contract["required_contacts"]
    result["relay_confirmed_contacts"] = relay_contract["confirmed_contacts"]
    return result


def get_v4_eco_score():
    """Liest den aktuellen Optimization-Score und Billing-Price aus der Ramdisk"""
    try:
        path = "/var/www/html/ramdisk/eco_score.json"
        if not os.path.exists(path):
            return None, None

        with open(path, "r") as f:
            scores = json.load(f)

        now_ms = time.time() * 1000
        for s in scores:
            if s["start_timestamp"] <= now_ms < s["end_timestamp"]:
                return s.get("optimization_score", 50.0), s.get("billing_price", 99.9)

    except Exception as e:
        logger.error(f"Fehler beim Lesen der V4 Eco-Score JSON: {e}")
    return None, None


def _config_flag(value, default=False):
    if value is None or str(value).strip() == "":
        return bool(default)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def current_price_boost_consumer_allowed(config, device):
    """Aktuelle Nutzerfreigaben sind ein hartes Veto gegen alte Pläne."""
    if not isinstance(config, dict):
        return False
    # Der alte Preisplan darf seine Verbraucherfreigaben nur aus echten
    # Börsenpreisen ableiten. Wiederkehrende Tarifzeiten werden im
    # Wärmepumpen-Preis-Boost separat und bedarfsgeführt behandelt.
    if not supports_spot_market_prices(config):
        return False
    if not _config_flag(config.get("cheap_grid_boost_enable"), False):
        return False
    consumer_contract = PRICE_BOOST_CONSUMER_CONFIG.get(str(device or "").strip().lower())
    if consumer_contract is None:
        return False
    config_key, default = consumer_contract
    return _config_flag(config.get(config_key), default)


def _price_boost_plan_allows_device(plan, device):
    """Lässt nur einen expliziten booleschen Verbraucher-Vertrag passieren."""
    if not isinstance(plan, dict):
        return False
    allow = plan.get("allow")
    if not isinstance(allow, dict):
        return False
    return allow.get(str(device or "").strip().lower()) is True


def _read_price_boost_context(device):
    """Liest aktuelle Freigabe und exakt dazugehörige Plan-Dateievidenz."""
    try:
        with open(V4_CONFIG_PATH, "r", encoding="utf-8") as handle:
            config = json.load(handle)
        if not current_price_boost_consumer_allowed(config, device):
            return None, None

        now_s = time.time()
        with open(PRICE_BOOST_PLAN_PATH, "r", encoding="utf-8") as handle:
            metadata = os.fstat(handle.fileno())
            plan = json.load(handle)
        if str((plan or {}).get("tariff_axis") or "") == "configured_recurring":
            if configured_tariff_type(config) != "octopus_heat":
                return None, None
            file_age_s = now_s - float(metadata.st_mtime)
            if file_age_s < 0.0 or file_age_s > PRICE_BOOST_PLAN_MAX_AGE_S:
                return None, None
        return plan, int(now_s * 1000)
    except Exception:
        return None, None


def active_price_boost_window(plan, now_ms=None):
    """Wertet nur frische konfigurierte Tariffenster an der Slotgrenze aus."""
    if not isinstance(plan, dict) or not plan.get("enabled"):
        return None
    if plan.get("context_valid", True) is False or plan.get("release_valid", True) is False:
        return None

    now_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    recurring_axis = str(plan.get("tariff_axis") or "") == "configured_recurring"
    if recurring_axis:
        try:
            generated_ms = int(plan.get("ts", 0) or 0)
            valid_until_ms = int(plan.get("valid_until_ts_ms", 0) or 0)
        except (TypeError, ValueError):
            return None
        if (
            str(plan.get("timezone") or "") != TARIFF_TIMEZONE_NAME
            or generated_ms <= 0
            or now_ms < generated_ms
            or now_ms - generated_ms > PRICE_BOOST_PLAN_MAX_AGE_S * 1000
            or valid_until_ms < now_ms
            or valid_until_ms > generated_ms + PRICE_BOOST_PLAN_MAX_AGE_S * 1000
        ):
            return None
        candidates = plan.get("windows") if isinstance(plan.get("windows"), list) else []
    else:
        if not plan.get("active"):
            return None
        candidates = [plan.get("active_window") or {}]

    for raw_window in candidates:
        if not isinstance(raw_window, dict):
            continue
        try:
            start_ms = int(raw_window.get("start_timestamp", 0) or 0)
            end_ms = int(raw_window.get("end_timestamp", 0) or 0)
        except (TypeError, ValueError):
            continue
        if start_ms > 0 and start_ms <= now_ms < end_ms:
            return raw_window
    return None


def price_boost_allows(device):
    """Zentraler EPEX-Preisboost: Geraete nur einschalten, wenn explizit erlaubt."""
    plan, now_ms = _read_price_boost_context(device)
    return bool(
        active_price_boost_window(plan, now_ms=now_ms) is not None
        and _price_boost_plan_allows_device(plan, device)
    ) if isinstance(plan, dict) else False

def price_boost_window_end_ts(device):
    """Return active cheap-grid window end timestamp in seconds for diagnostics/guards."""
    plan, now_ms = _read_price_boost_context(device)
    if not isinstance(plan, dict):
        return None
    try:
        win = active_price_boost_window(plan, now_ms=now_ms)
        if win is None or not _price_boost_plan_allows_device(plan, device):
            return None
        end_ms = int(win.get("end_timestamp", 0) or 0)
        return end_ms / 1000.0 if end_ms > 0 else None
    except Exception:
        return None

def read_storage_market_plan():
    try:
        if not os.path.exists(STORAGE_PLAN_PATH):
            return {}
        if time.time() - os.path.getmtime(STORAGE_PLAN_PATH) > 1800:
            return {}
        with open(STORAGE_PLAN_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def market_plan_allows(device, config=None, storage_plan=None):
    """Storage-Manager-Vertrag für externe Verbraucher lesen."""
    try:
        plan = storage_plan if isinstance(storage_plan, dict) else read_storage_market_plan()
        ctx = current_market_consumer_release(plan, device, config)
        return ctx if isinstance(ctx, dict) else {"allowed": False}
    except Exception:
        return {"allowed": False, "reason": "market_plan_error"}


def heatpump_negative_price_release_requested(release):
    """Akzeptiert nur die explizite Negativpreisfreigabe des Storage-Vertrags."""
    return bool(
        isinstance(release, dict)
        and release.get("allowed") is True
        and release.get("negative_price") is True
    )


def experimental_heat_price_runtime_contract(
    config, market_release, policy_decision, *, owner_contract, wp_type,
    now_ts=None,
):
    """Gibt den bestehenden Negativpreisauftrag für den Luxtronik-Pilot frei.

    Die Preisentscheidung und Quellenfreigabe kommen weiterhin vom Speicher.
    Dieser Vertrag aktiviert keine allgemeine Preisfensterauswahl und verändert
    den wirkungslosen heat_intent_v1-Vertrag nicht.
    """
    now_value = time.time() if now_ts is None else _safe_float(now_ts, 0.0)
    cfg = config if isinstance(config, dict) else {}
    enabled = get_cfg_int(cfg, "price_boost_enable", 0) == 1
    release = market_release if isinstance(market_release, dict) else {}
    window_end = _market_release_end_ts_s(release)
    decision_owner = str(getattr(policy_decision, "owner", "") or "")
    reasons = []
    if not enabled:
        reasons.append("PRICE_PILOT_DISABLED")
    if _safe_int(wp_type, -1) != 0:
        reasons.append("PRICE_PILOT_LUXTRONIK_ONLY")
    if get_cfg_int(cfg, "auto_mode", 1) != 1:
        reasons.append("PRICE_PILOT_USER_OFF")
    if heat_price_boost.normalize_scope(cfg.get("heat_price_boost_scope", "both")) is None:
        reasons.append("PRICE_PILOT_WINDOW_OR_SCOPE_INVALID")
    if not current_price_boost_consumer_allowed(cfg, "heatpump"):
        reasons.append("PRICE_PILOT_NEGATIVE_PRICE_CONFIG_DISABLED")
    if not heatpump_negative_price_release_requested(release):
        reasons.append("PRICE_PILOT_STORAGE_RELEASE_MISSING")
    if window_end is None or window_end <= now_value:
        reasons.append("PRICE_PILOT_STORAGE_WINDOW_EXPIRED")
    if not legacy_heat_automation_owner_contract_valid(owner_contract, now_ts=now_value):
        reasons.append("PRICE_PILOT_STORAGE_BUDGET_INVALID")
    if not (
        getattr(policy_decision, "target_state", None) == heat_policy.TARGET_BOOST
        and decision_owner == "heatpump_grid_boost"
        and getattr(policy_decision, "available_budget_w", 0) > 0
    ):
        reasons.append("PRICE_PILOT_HEAT_POLICY_BLOCKED")
    return {
        "schema_version": "heat_price_pilot_actuation_v1",
        "applicable": True,
        "experimental": True,
        "configured": enabled,
        "authorized": not reasons,
        "shadow_only": bool(reasons),
        "commands_allowed": not reasons,
        "policy_owner": decision_owner or None,
        "valid_until_ts": window_end,
        "reason_codes": reasons or ["PRICE_PILOT_STORAGE_AND_POLICY_BOUND"],
    }


def predump_allows(device):
    """Pre-Dump-Verbraucherfreigabe: Speicherplatz schaffen, ohne zuerst einzuspeisen."""
    try:
        if os.path.exists(V4_CONFIG_PATH):
            with open(V4_CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            key = "predump_%s_enable" % device
            if str(cfg.get(key, 0)).strip().lower() not in ("1", "true", "yes", "on"):
                return False
        if not os.path.exists(PREDUMP_PLAN_PATH):
            return False
        with open(PREDUMP_PLAN_PATH, "r", encoding="utf-8") as f:
            plan = json.load(f)
        return bool(plan.get("enabled") and plan.get("active")
                    and int(time.time()) <= int(plan.get("expires_ts", 0) or 0)
                    and plan.get("allow", {}).get(device, False))
    except Exception:
        return False

def get_ml_prediction():
    """Liest die aktuelle KI-Prognose aus der RAM-Disk."""
    pred_file = "/var/www/html/ramdisk/ml_prediction.json"
    try:
        if os.path.exists(pred_file):
            with open(pred_file, "r") as f:
                return json.load(f)
    except Exception: pass
    return None

def _energy_live_from_ramdisk(data):
    """Mappt den validierten nativen Livevertrag für die Wärmeentscheidung."""
    if not isinstance(data, dict):
        return {}
    mapped = dict(data)

    def first_value(*keys):
        for key in keys:
            value = data.get(key)
            if value is not None:
                return value
        return None

    mapped.setdefault("grid", first_value("grid", "Grid_Power"))
    mapped.setdefault("grid_filtered", first_value("grid_filtered", "Grid_Power_Filtered"))
    mapped.setdefault("bat", first_value("bat", "Battery_Power"))
    mapped.setdefault("soc", first_value("soc", "SOC"))
    mapped.setdefault(
        "notstrom_status",
        first_value(
            "notstrom_status",
            "Notstrom_Status",
            "ems_emergency_power_status",
        ),
    )
    mapped.setdefault("wb_power", first_value("wb_power", "Wallbox_Power"))
    mapped.setdefault("wb", first_value("wb", "Wallbox_Power", "wb_power"))
    mapped.setdefault("wb2", first_value("wb2", "Wallbox2_Power", "Wallbox_2_Power", "wb2_power"))
    mapped.setdefault("wb_session_kwh", first_value("wb_session_kwh", "Wallbox_Session_kWh"))
    mapped.setdefault("wb2_session_kwh", first_value("wb2_session_kwh", "Wallbox2_Session_kWh", "Wallbox_2_Session_kWh"))
    mapped.setdefault("wb_locked", first_value("wb_locked", "Wallbox_Locked"))
    mapped.setdefault("wb2_locked", first_value("wb2_locked", "Wallbox2_Locked", "Wallbox_2_Locked"))
    mapped.setdefault("prices", [])
    mapped.setdefault("forecast", [])
    return mapped


def _energy_forecast_from_ramdisk(
    forecast_path="/var/www/html/ramdisk/pv_forecast.json",
    max_age_s=3 * 3600,
    now_s=None,
    lookahead_s=90 * 60,
):
    """Projiziert ausschließlich bestätigte Slots im absoluten Nahhorizont."""
    try:
        slots, metadata = read_bound_json_value(
            forecast_path,
            max_age_s=max(60.0, float(max_age_s)),
            max_bytes=8 * 1024 * 1024,
            copy_data=False,
        )
        if not metadata.get("valid") or not isinstance(slots, list):
            return []
        current_s = time.time() if now_s is None else float(now_s)
        earliest_s = current_s - 15 * 60
        latest_s = current_s + max(15 * 60, float(lookahead_s))
        projected = []
        for slot in slots[:512]:
            if (
                not isinstance(slot, dict)
                or slot.get("forecast_fresh") is not True
                or slot.get("pv_forecast_fresh") is not True
            ):
                continue
            start_ms = _safe_float(slot.get("start_timestamp"), 0.0)
            predicted_kw = _safe_float(slot.get("predicted_kwh"), 0.0)
            if start_ms <= 0 or predicted_kw < 0:
                continue
            start_s = start_ms / 1000.0 if start_ms > 20_000_000_000 else start_ms
            if start_s < earliest_s or start_s > latest_s:
                continue
            utc = time.gmtime(start_s)
            projected.append({
                "h": utc.tm_hour + utc.tm_min / 60.0,
                "w": max(0.0, predicted_kw * 1000.0),
                "start_ts": start_s,
            })
        return projected
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return []


def e3dc_live_error_text(diagnostics):
    """Klartext, warum der E3DC-Livevertrag in diesem Zyklus nicht nutzbar ist."""
    diagnostics = diagnostics if isinstance(diagnostics, dict) else {}
    reason = str(diagnostics.get("reason") or "")
    if reason == "missing":
        return "live_data_py.json fehlt"
    if reason == "stale":
        return "live_data_py.json ist %.0f s alt (Grenze %.0f s)" % (
            _safe_float(diagnostics.get("age_s"), 0.0),
            _safe_float(diagnostics.get("max_age_s"), 10.0),
        )
    if reason == "control_invalid":
        return (
            "live_data_py.json ohne gültigen RSCP-/Netzpunktvertrag "
            "(RSCP-Probe %s, Netzpunkt %s)" % (
                "gültig" if diagnostics.get("rscp_sample_valid") else "ungültig",
                "gültig" if diagnostics.get("grid_power_valid") else "ungültig",
            )
        )
    if reason == "incomplete":
        return "live_data_py.json ohne vollständige Kernwerte (PV, Netz, Speicher, Haus, SoC)"
    if reason == "unreadable":
        return "live_data_py.json nicht lesbar (%s)" % (diagnostics.get("source_reason") or "unbekannt")
    return (
        "live_data_py.json fehlt, ist veraltet oder besitzt keinen "
        "gültigen RSCP-/Netzpunktvertrag"
    )


def read_e3dc_live_for_energy_manager(
    timeout=10,
    live_path="/var/www/html/ramdisk/live_data_py.json",
    forecast_path="/var/www/html/ramdisk/pv_forecast.json",
    wallbox_path="/var/www/html/ramdisk/wallbox_native.json",
    include_heat_forecast=True,
):
    """Liest den kompakten nativen Zustand direkt aus der RAM-Disk.

    ``timeout`` bleibt für Aufruferkompatibilität erhalten. Ein zyklischer
    HTTP-Aufruf des vollständigen Web-Samplers findet bewusst nicht mehr statt.
    """
    del timeout

    diagnostics = {}
    data = read_runtime_live_snapshot(
        live_path=live_path,
        wallbox_path=wallbox_path,
        wallbox_max_age_s=30.0,
        require_control_valid=True,
        include_web_projection=False,
        diagnostics=diagnostics,
    )
    if not data:
        raise RuntimeError(e3dc_live_error_text(diagnostics))

    mapped = _energy_live_from_ramdisk(data)
    if not mapped:
        raise RuntimeError("live_data_py.json lieferte kein JSON-Objekt")
    mapped["forecast"] = _energy_forecast_from_ramdisk(forecast_path)
    if not include_heat_forecast:
        return mapped
    try:
        try:
            from ..Heat.plan_forecast import read_plan_forecast
        except ImportError:
            from Heat.plan_forecast import read_plan_forecast
        mapped.update(read_plan_forecast(os.path.join(os.path.dirname(live_path), "storage_plan.json")))
    except Exception:
        # Optionale Prognosefehler ändern die Gültigkeit der Live-Messung nicht.
        mapped.update(storage_plan_meta={}, heat_price_boost_forecast={},
                      heat_forecast_source_reason="forecast_reader_unavailable")
    return mapped

try:
    from ..house_fuse import resolve_house_fuse, house_fuse_config, system_house_fuse
except ImportError:
    from house_fuse import resolve_house_fuse, house_fuse_config, system_house_fuse


def _wallbox_live_power_or_none(live, key):
    """Wallboxleistung je Ladepunkt aus der Live-Projektion: Messbeleg oder None.

    ``None`` (kein gültiger Beleg) bleibt unbekannt und wird nie als 0 W gelesen.
    """
    value = (live or {}).get(key) if isinstance(live, dict) else None
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and number not in (float("inf"), float("-inf")) else None


def _car_priority_blocks(live, locked, grid, car_soc, car_needs_energy):
    """Vorrang eines angesteckten Autos vor PV-Pause und PV-Boost der WP.

    Rückgabe: (PV-Pause blockiert, PV-Boost blockiert). Maßgeblich ist die gemessene
    Gesamtleistung aller Ladepunkte aus der Live-Projektion; jeder Messbeleg zählt
    genau einmal, ein nicht vorhandener zweiter Ladepunkt macht sie nicht unbekannt.
    Unter 200 W wartet das Auto auf Überschuss. Unbekannte Leistung zählt wie ein
    wartendes Auto, denn Unbekanntes gibt den PV-Boost nicht frei. Starker
    Überschuss oder ein Auto am Ziel heben den Vorrang auf.
    """
    if not locked:
        return False, False
    total_w = (_wallbox_live_power_or_none(live, 'wallbox_total_w')
               if isinstance(live, dict) and live.get('wallbox_total_valid') is True else None)
    if total_w is not None and abs(total_w) >= 200:
        return True, False
    if grid <= -4150 or (car_soc is not None and not car_needs_energy):
        return False, False
    return True, True


def main():
    setup_logging()

    # Initiales Lesen (einmalig beim Start)
    luxtronik_enabled = read_e3dc_config_value('luxtronik', 0) == 1
    wp_ip = read_e3dc_config_value('luxtronik_ip')
    startup_config = load_e3dc_config_dict()
    relay_config = bind_shelly_relay_config(startup_config)
    shelly_sg_ip = relay_config["shelly_sg_ip"]
    shelly_pause_ip = relay_config["shelly_pause_ip"]

    logger.info("Dienst wird gestartet...")
    wp = None

    # SIGTERM-Handler wird NACH WP-Initialisierung registriert (weiter unten),
    # damit wp im Closure der Handler-Funktion verfuegbar ist.
    # Kein fruehzeitiger Handler noetig — systemd wartet auf TimeoutStopSec.

    # WP-Steuerung initialisieren (Prio: 1. IDM, 2. Luxtronik, 3. Shelly)
    wp_type = get_cfg_int(startup_config, 'wp_type', -1)
    relay_config["wp_type"] = wp_type
    idm_ip = read_e3dc_config_value('idm_ip', '')
    dimplex_ip = read_e3dc_config_value('dimplex_ip', '')
    has_shelly_heatpump = shelly_configured(shelly_sg_ip) or shelly_configured(shelly_pause_ip)
    # Experimenteller SG-Ready-Ausgang über das Stiebel-ISG (Opt-in, Standard aus).
    stiebel_sg_ready_startup_contract = stiebel_sg_ready_output_contract({
        "wp_type": wp_type,
        "luxtronik": 1 if luxtronik_enabled else 0,
        "stiebel_isg_sg_ready_write": read_e3dc_config_value('stiebel_isg_sg_ready_write', 0),
        "stiebel_isg_ip": read_e3dc_config_value('stiebel_isg_ip', ''),
        "shelly_sg_ip": shelly_sg_ip,
        "shelly_pause_ip": shelly_pause_ip,
    })
    stiebel_sg_ready_stale_owner = bool(
        wp_type == 4
        and not stiebel_sg_ready_startup_contract["active"]
        and stiebel_sg_ready_owner_marker_present(STIEBEL_SG_READY_STATE_FILE)
    )
    heatpump_start_reservation_max_s = heatpump_start_reservation_duration_s(
        wp_type,
        shelly_sg_ip,
        sg_ready_output=stiebel_sg_ready_startup_contract["active"],
        config={"pv_boost_delay": read_e3dc_config_value("pv_boost_delay", 30),
                "consumer_start_lease_duration_s": read_e3dc_config_value("consumer_start_lease_duration_s", 25)},
    )

    for warning in shelly_relay_warnings(dict(relay_config, wp_type=wp_type), bound=True).values():
        logger.warning("%s", warning)

    if wp_type == 1 and idm_ip and luxtronik_enabled:
        try:
            wp = IDMHeatpump(idm_ip)
            logger.info(f"IDM WP-Steuerung aktiv (Modbus-TCP: {idm_ip}).")
        except Exception as e:
            logger.error(f"Fehler bei IDM-Initialisierung: {e}")
    elif wp_type == 5 and dimplex_ip and luxtronik_enabled:
        try:
            wp = DimplexHeatpump(
                dimplex_ip,
                read_e3dc_config_value('dimplex_port', 502),
                read_e3dc_config_value('dimplex_unit_id', 1),
                read_e3dc_config_value('dimplex_sg_register', 5167),
                read_e3dc_config_value('dimplex_modbus_zero_based', 0),
                read_e3dc_config_value('dimplex_sg_heartbeat_s', 300),
                read_e3dc_config_value('dimplex_allow_dark_green', 0),
            )
            logger.info(f"Dimplex WPM Touch SG-Steuerung aktiv (Modbus-TCP: {dimplex_ip}).")
        except Exception as e:
            logger.error(f"Fehler bei Dimplex-Initialisierung: {e}")
    elif wp_type == 0 and luxtronik_enabled and wp_ip and wp_ip != '0.0.0.0':
        try:
            wp = SafeLuxtronik(wp_ip)
            logger.info("Luxtronik-Modul aktiv und verbunden.")
        except Exception as e:
            logger.error(f"Fehler bei Luxtronik-Initialisierung: {e}")
    elif stiebel_sg_ready_startup_contract["active"]:
        try:
            wp = StiebelIsgSgReady(
                read_e3dc_config_value('stiebel_isg_ip', ''),
                read_e3dc_config_value('stiebel_isg_port', 502),
                read_e3dc_config_value('stiebel_isg_device_id', 1),
                state_path=STIEBEL_SG_READY_STATE_FILE,
            )
            logger.warning(
                "Stiebel-ISG SG-Ready-Ausgang aktiv (experimentell): nur Eingang 1 (4002) wird bei "
                "Zustandswechseln der zentralen Entscheidung geschrieben."
            )
        except Exception as e:
            logger.error(f"Fehler bei Stiebel-ISG-SG-Ready-Initialisierung: {e}")
    elif has_shelly_heatpump:
        wp = ShellyHeatpump(shelly_sg_ip, shelly_pause_ip, SHELLY_HEATPUMP_STATE_FILE, bound=True)
        logger.info(f"Shelly SG-Ready WP-Steuerung aktiv (SG-Ready: {shelly_sg_ip}, EVU-Pause: {shelly_pause_ip}).")
    elif wp_type < 0 or wp_type == 7:
        logger.info("Keine native Wärmepumpe aktiv; Energy Manager läuft nur für Smart Charging/Heizstab.")
    if (
        wp_type == 4
        and not stiebel_sg_ready_startup_contract["active"]
        and stiebel_sg_ready_startup_contract["reason"] == "shelly_sg_ready_configured"
        and str(read_e3dc_config_value('stiebel_isg_sg_ready_write', 0)).strip() in ("1", "1.0")
    ):
        logger.warning(
            "Stiebel-ISG SG Ready schreiben ist eingeschaltet, aber ein Shelly-SG-Ready-/EVU-Kontakt "
            "ist konfiguriert und behält Vorrang. Das ISG wird nicht beschrieben."
        )
    if stiebel_sg_ready_stale_owner:
        logger.warning(
            "Stiebel-ISG SG Ready: Ein früher selbst gesetzter Eingang 1 ist noch markiert, der "
            "Schreibschalter ist aber aus. Es wird nichts geschrieben; bitte 4002 im ISG prüfen."
        )
    stiebel_sg_output_active = isinstance(wp, StiebelIsgSgReady)

    # Prüfen, ob der Neustart durch ein Update ausgelöst wurde, um eine Endlosschleife zu verhindern.
    restarted_by_update = False
    update_flag_path = "/var/www/html/ramdisk/em_restarted_by_update.flag"
    if os.path.exists(update_flag_path):
        try:
            restarted_by_update = True
            os.remove(update_flag_path)
            logger.info("Neustart durch Update erkannt. Erster Auto-Update-Check wird übersprungen.")
        except Exception as e:
            logger.warning(f"Konnte Update-Flag nicht entfernen: {e}")

    # Altes Flag im /tmp Verzeichnis sicherheitshalber ignorieren/löschen
    if os.path.exists("/tmp/em_restarted_by_update.flag"):
        try: os.remove("/tmp/em_restarted_by_update.flag")
        except: pass

    # Vorab-Deklaration für send_telegram (Closure Scope)
    TELEGRAM_TOKEN = ''
    TELEGRAM_CHAT_ID = ''

    # Wenn durch Update neugestartet, den ersten Check überspringen.
    update_checked_today = restarted_by_update

    boost_active = False
    price_boost_active = False
    pv_pause_active = False
    pv_pause_start_time = None
    pv_pause_owner = "none"
    source_recovery_pause_context = {}
    source_recovery_release = {}
    pre_pause_active = False
    deficit_start_time = None
    last_day = datetime.now().day
    last_debug_archive_hour = datetime.now().hour
    first_run = True
    daily_boost_counter = 0
    last_pv_boost_time = 0
    last_price_warning_time = 0
    # 0 statt time.time(): Beim Start/Crash-Restart wird der erste Safety-Log
    # sofort ausgegeben. Die 1800s-Bedingung throttelt NUR den Log, nicht den Reset.
    last_safety_check_time = 0
    last_ww_off_guard_log_time = 0.0
    last_wp_command_time = time.time()
    last_e3dc_error_log_time = 0.0
    # Lücke der E3DC-Livedaten; ein Neustart beginnt ohne geschenkte Toleranz.
    e3dc_live_gap = {}
    # Eigener manueller Boost ohne Luxtronik-Kanalautomat; nach dem Start ist
    # unbekannt, ob noch ein Boost läuft (manual_direct_boost_gap_action).
    manual_direct_boost = {"state": "unknown"}
    # Sperrende nach einer schutzbedingten Rücknahme dieses Boosts (mindestens
    # zehn Minuten bzw. wp_restart_block_min ab der Rücknahme).
    manual_direct_restart_floor_ts = 0.0
    manual_direct_restart_logged_until = 0.0
    wp_last_pv_boost_start_ts = 0.0
    wp_last_pv_boost_stop_ts = 0.0
    wp_last_ww_cycle_start_ts = 0.0
    wp_last_ww_cycle_target_c = 0.0
    # Warmwasser sofort: Zustand des Nutzerbefehls (luxtronik_manual_ww_sofort_contract) und eigener Schreibfehlerzähler.
    manual_ww_sofort_state = {}
    manual_ww_sofort = {}
    manual_ww_write_failures = 0
    manual_ww_sofort_interrupt_logged = ""
    wp_compressor_was_running = None
    wp_compressor_last_observation_ts = 0.0
    wp_compressor_restored_start_ts = 0.0
    wp_compressor_restored_until_ts = 0.0
    wp_compressor_running_now = False
    wp_compressor_observation_valid = False
    wp_compressor_last_start_ts = 0.0
    wp_compressor_last_stop_ts = 0.0
    wp_compressor_last_run_s = 0.0
    wp_compressor_history_valid = False
    heatpump_positive_signal_started_ts = 0.0
    heatpump_boost_permission_active = False
    heatpump_soc_runtime_episodes = {}
    heatpump_soc_runtime_episodes_restored = False
    heatpump_positive_signal_demand_class = "none"
    heatpump_positive_signal_restored_unconfirmed = False
    heatpump_positive_signal_restart_budget_rearm_pending = False
    heatpump_positive_signal_hold_guard = {}
    heatpump_positive_signal_start_reservation_allowed = False
    luxtronik_ww_budget_loss_guard_state = {}
    luxtronik_ww_budget_loss_blocked_until_fresh_budget = False
    heatpump_budget_demand_active_class = "none"
    heatpump_budget_demand_first_seen_ts = 0.0
    predump_heatpump_started_ts = 0.0
    predump_heatpump_hold_until = 0.0
    heat_price_block_started_ts = 0.0
    heat_policy_boost_delivered_kwh = 0.0
    heat_policy_last_energy_ts = 0.0
    last_wp_takt_log_time = 0.0
    last_source_recovery_release_error_log_time = 0.0
    last_idm_cooling_gate_log_time = 0.0
    pv_boost_pending_start = None
    pv_boost_retry_not_before_ts = 0.0
    # Ohne bestätigten Neustartbeleg gibt nur frisches SG-Aus wieder frei.
    automatic_heat_foreign_sg_configured = bool(
        isinstance(wp, ShellyHeatpump) and ShellyHeatpump._relay_configured(wp.sg_ip)
    )
    automatic_heat_foreign_lock_seen = automatic_heat_foreign_sg_configured
    automatic_heat_foreign_sg_release_confirmed = not automatic_heat_foreign_sg_configured
    automatic_heat_foreign_sg_release_requested_this_process = False
    automatic_heat_foreign_restart_not_before_ts = 0.0
    # Stiebel-ISG: die Warnung „Start PV-Boost nicht bestätigt … gesperrt“ nur
    # einmal je Sperr-Episode des Treibers, danach DEBUG.
    pv_boost_unconfirmed_warned_episode = None
    # Warmwasser sofort über den zentralen Startweg: Warnung zu einem nicht
    # bestätigten Start nur einmal je Grund bzw. Sperr-Episode, danach DEBUG.
    manual_ww_start_warned_key = None
    # Flag-Zeitstempel des „Warmwasser sofort“-Befehls, der über den zentralen
    # Startweg gestartet ist (ein Warmwasser-Zyklus je Befehl), und die zuletzt
    # gemeldete fremde Sperre am Ausgang.
    manual_ww_central_started_flag_ts = 0.0
    manual_ww_central_last_end = ""
    manual_ww_foreign_lock_logged = ""
    # Lücke im frischen Speicher-Budget (Kriterium des PV-/Preis-Boosts), verfolgt
    # wie eine E3DC-Datenlücke; ein Neustart beginnt ohne geschenkte Toleranz.
    manual_ww_budget_gap = {}
    # Stiebel mit Shelly-SG-Kontakt: letzter Rücksetzversuch eines hängenden Relais
    # und Zustand der Episode (Rücksetzungen, nicht gehaltene Rücksetzungen, Konflikt).
    stiebel_shelly_sg_reset_attempt_ts = 0.0
    stiebel_shelly_sg_guard = {
        "resets": 0,
        "failed_resets": 0,
        "unconfirmed_resets": 0,
        "last_reset_ts": 0.0,
        "awaiting_hold": False,
        "conflict": "",
        "conflict_since_ts": 0.0,
    }
    heatpump_positive_signal_retry_not_before_ts = 0.0
    pv_boost_last_outcome = {
        "status": "idle",
        "pending": False,
        "attempted": False,
        "confirmed": False,
        "failed": False,
        "command_sent": False,
        "readback_confirmed": False,
        "reason": "",
        "retry_not_before_ts": 0.0,
    }
    pv_pause_pending_end = None
    pv_pause_blocked_until = 0
    legacy_discharge_warned = False
    legacy_autonomy_warned = False
    smart_wbhour_handoff_logged = False

    last_wb_locked = False
    last_wakeup_trigger_time = 0
    e3dc_initialized = False
    guest_car_active = False
    last_history_write = 0
    energy_checkpoint_runtime = {}
    latest_energy_live_state = {}
    car_session_checkpoint_runtime = {1: {}, 2: {}}
    latest_car_sessions = {}
    storage_budget_fallback_replay_guard = {}

    # Web-Push State Trackers
    last_push_soc_sent = False
    last_push_unplugged_sent = False
    last_notstrom_status = 0

    def send_telegram(msg):
        notify_script = "/usr/local/bin/boot_notify.sh"
        if os.path.exists(notify_script):
            try:
                subprocess.run([notify_script, msg], timeout=10)
                return
            except Exception: pass

        if TELEGRAM_TOKEN and TELEGRAM_CHAT_ID:
            try:
                url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
                data = {"chat_id": TELEGRAM_CHAT_ID, "text": msg}
                requests.post(url, data=data, timeout=5)
            except: pass

    # Restore Status: Docker nutzt /var/www/html/ramdisk als tmpfs. Nach Watchtower
    # Recreate ist luxtronik.json weg; energy_manager_state.json im data-Volume bleibt.
    startup_config.update(relay_config)
    startup_auto_mode_enabled = get_cfg_int(startup_config, 'auto_mode', 1) != 0
    restart_revalidation = restored_heatpump_state_contract(
        {},
        ENERGY_STATE_ACTIVE_RESTORE_MAX_AGE_S + 1.0,
        auto_mode_enabled=startup_auto_mode_enabled,
    )
    previous_state = load_previous_energy_state()
    heatpump_user_stop = copy.deepcopy(((previous_state or {}).get("data") or {}).get("heatpump_user_stop") or {})
    if not isinstance(heatpump_user_stop, dict):
        heatpump_user_stop = {}
    if wp is not None:
        wp.user_stop_states = heatpump_user_stop
        if isinstance(wp, IDMHeatpump):
            # Nur bestätigter eigener Vorbesitz, niemals ein fremder Registerwert.
            wp.last_sent_surplus_kw = _safe_float((heatpump_user_stop.get("idm74") or {}).get("owned_kw"), 0.0)
            saved_surplus = heatpump_user_stop.get("idm74") or {}
            if (saved_surplus.get("active") and not saved_surplus.get("confirmed")
                    and _safe_float(saved_surplus.get("attempts"), 0.0) > 0):
                wp.last_failed_surplus_kw = 0.0

    def persist_user_stop():
        latest_energy_live_state["heatpump_user_stop"] = copy.deepcopy(heatpump_user_stop)
        return persist_energy_restart_checkpoint(ENERGY_STATE_FILE,
            dict(((previous_state or {}).get("data") or {}), **latest_energy_live_state),
            energy_checkpoint_runtime, force=True)

    if wp is not None:
        wp.user_stop_persist = persist_user_stop
    saved_foreign_sg = (previous_state or {}).get("data") or {}
    if (automatic_heat_foreign_sg_configured
            and ("automatic_heat_foreign_sg_endpoint" not in saved_foreign_sg
                 or same_shelly_address(saved_foreign_sg["automatic_heat_foreign_sg_endpoint"], wp.sg_ip))
            and saved_foreign_sg.get("schema_version") in (None, "energy_manager_restart_checkpoint_v1")):
        saved_foreign_restart_floor = (
            _luxtronik_pv_number(saved_foreign_sg.get("automatic_heat_foreign_restart_not_before_ts"))
            if "automatic_heat_foreign_restart_not_before_ts" in saved_foreign_sg else 0.0
        )
        # Eine korrigierte Uhr darf keine beliebig lange Zusatzsperre erben.
        # Ohne plausiblen Zeitbezug verdient frisches SG-Aus beide Fristen neu.
        restart_revalidation_window_s = (
            max(0.0, _safe_float(get_cfg_value(startup_config, 'wp_restart_block_min', 20.0), 20.0)) * 60.0
            + max(0.0, get_cfg_int(startup_config, 'pv_boost_delay', 30))
        )
        saved_foreign_checkpoint_ts = _heat_contract_ts(saved_foreign_sg.get("ts"))
        latest_plausible_foreign_ts = time.time() + restart_revalidation_window_s
        if (saved_foreign_restart_floor is not None
                and 0.0 <= saved_foreign_restart_floor <= latest_plausible_foreign_ts
                and (saved_foreign_checkpoint_ts is None
                     or saved_foreign_checkpoint_ts <= latest_plausible_foreign_ts)):
            automatic_heat_foreign_restart_not_before_ts = saved_foreign_restart_floor
            if saved_foreign_sg.get("automatic_heat_foreign_sg_release_pending") is False:
                # Nur der explizite Abschluss belegt eine abgeschlossene Episode.
                # Eine offene Rücknahme verfällt auch bei altem Checkpoint nicht.
                automatic_heat_foreign_sg_release_confirmed = True
                automatic_heat_foreign_lock_seen = False
    heatpump_pv_state = copy.deepcopy(((previous_state or {}).get("data") or {}).get("heatpump_pv_state") or {})
    if not isinstance(heatpump_pv_state, dict):
        heatpump_pv_state = {}
    private_pv_command = load_heatpump_pv_command_checkpoint()
    if private_pv_command.get("quarantined"):
        heatpump_pv_state["intent_quarantined"] = True
    elif private_pv_command:
        heatpump_pv_state["command"] = copy.deepcopy(private_pv_command)
        heatpump_pv_state["request_id"] = private_pv_command["request_id"]
        heatpump_pv_state["revision"] = private_pv_command["revision"]
    heatpump_channel_controller = (LuxtronikChannelController(
        legacy_command=heatpump_pv_state.get("command"),
        legacy_state=(previous_state or {}).get("data"),
        clock_sample=control_time.sample(),
    ) if isinstance(wp, SafeLuxtronik) else None)
    heatpump_channel_dispatch = {}
    ww_circ_boost_state = {}
    heatpump_pv_contract = {}
    heatpump_pv_output = {}
    heatpump_pv_last_signal_release = None
    heatpump_grid_stop_state = {}
    restored_state_source = ""
    if previous_state:
        try:
            saved = previous_state.get("data") or {}
            heatpump_soc_runtime_episodes_restored = True
            heatpump_soc_runtime_episodes = copy.deepcopy(
                saved.get("heatpump_soc_runtime_episodes")
                if isinstance(saved.get("heatpump_soc_runtime_episodes"), dict) else {})
            restored_state_source = previous_state.get("path") or ""
            saved_ts = datetime.fromisoformat(saved["ts"]) if saved.get("ts") else datetime.now()
            if saved_ts.date() == datetime.now().date():
                daily_boost_counter = saved.get('daily_boost_counter', 0)
            last_pv_boost_time = saved.get('last_pv_boost_time', 0)
            last_wp_command_time = _safe_float(saved.get('last_wp_command_time', last_wp_command_time), last_wp_command_time)
            wp_last_pv_boost_start_ts = saved.get('wp_last_pv_boost_start_ts', 0.0)
            saved_run_start = _luxtronik_pv_number(saved.get("wp_compressor_last_start_ts"))
            saved_run_stop = _luxtronik_pv_number(saved.get("wp_compressor_last_stop_ts"))
            if (saved.get("wp_compressor_observation_valid") is True
                    and saved.get("wp_compressor_running") is True
                    and 0 <= previous_state.get("age_s", 999999) <= 45.0
                    and saved_run_start is not None and 0 < saved_run_start <= time.time()
                    and (saved_run_stop is None or saved_run_stop < saved_run_start)):
                # Das Ausschalten der Automatik startet diesen Dienst neu.
                # Der nächste frische Gerätestatus muss den Lauf bestätigen;
                # erst dann gilt der erhaltene Anker für die Restlaufzeit.
                wp_compressor_restored_start_ts = saved_run_start
                wp_compressor_restored_until_ts = time.time() + max(0.0, 45.0 - previous_state.get("age_s", 999999))
            # Bis zum ersten selbst gemessenen Stillstand zählt die Sperre ab dem
            # spätesten bekannten Zeitpunkt aus Rücknahme-Quittung und gespeichertem
            # Stillstand (lief der Verdichter beim Speichern: ab Speicherzeitpunkt).
            # Der gespeicherte Stillstand gilt hier nicht als gemessen.
            wp_last_pv_boost_stop_ts = heatpump_restored_restart_anchor_ts(saved, now_ts=time.time())
            restart_revalidation = restored_heatpump_state_contract(
                saved,
                previous_state.get("age_s", 999999),
                auto_mode_enabled=startup_auto_mode_enabled,
                # Bei direkten Ausgängen bleibt nur die Rücknahmebuchhaltung:
                # Erst frischer Aktor-Readback bestätigt den eigenen Restauftrag.
                restore_withdrawal_bookkeeping=not isinstance(wp, SafeLuxtronik),
            )
            if restart_revalidation.get(
                "positive_signal_bookkeeping_valid"
            ) or (not startup_auto_mode_enabled and not isinstance(wp, SafeLuxtronik)
                    and restart_revalidation.get("state_fresh")
                    and saved.get("boost_active") is True):
                heatpump_positive_signal_started_ts = _safe_float(
                    restart_revalidation.get(
                        "heatpump_positive_signal_started_ts"
                    ),
                    0.0,
                )
                heatpump_positive_signal_demand_class = str(
                    restart_revalidation.get(
                        "heatpump_positive_signal_demand_class"
                    )
                    or "none"
                )
                heatpump_positive_signal_hold_guard = copy.deepcopy(
                    restart_revalidation.get(
                        "heatpump_positive_signal_hold_guard"
                    )
                    if isinstance(
                        restart_revalidation.get(
                            "heatpump_positive_signal_hold_guard"
                        ),
                        dict,
                    )
                    else {}
                )
                # Eine persistierte Signalkante darf nie die 150-s-Vollreserve
                # neu bewaffnen. Diese Lease gehört ausschließlich dem
                # Storage Manager.
                heatpump_positive_signal_start_reservation_allowed = False
                heatpump_positive_signal_restored_unconfirmed = True
                heatpump_positive_signal_restart_budget_rearm_pending = True
                heatpump_budget_demand_active_class = (
                    heatpump_positive_signal_demand_class
                )
                restored_demand_first_seen = _strict_storage_budget_ts(
                    saved.get("heatpump_budget_demand_first_seen_ts")
                )
                heatpump_budget_demand_first_seen_ts = (
                    restored_demand_first_seen
                    if restored_demand_first_seen is not None
                    and restored_demand_first_seen <= time.time()
                    else time.time()
                )
            saved_ww_budget_loss_guard = saved.get(
                "luxtronik_ww_budget_loss_guard_state"
            )
            saved_ww_budget_loss_pending = bool(
                saved.get(
                    "luxtronik_ww_budget_loss_blocked_until_fresh_budget"
                )
                is True
                or (
                    isinstance(saved_ww_budget_loss_guard, dict)
                    and (
                        saved_ww_budget_loss_guard.get("blocked") is True
                        or bool(saved_ww_budget_loss_guard.get("timer_guard"))
                    )
                )
            )
            if saved_ww_budget_loss_pending:
                # Ein Neustart darf die Ablaufzeit einer bereits budgetlosen
                # 55-°C-Lease nicht neu minten. Bis zu einem frischen
                # startfähigen Folgebudget bleibt sie daher konservativ
                # abgelaufen; ein physisch belegter WW-Lauf wird unten dennoch
                # geschützt.
                luxtronik_ww_budget_loss_guard_state = {
                    "blocked": True,
                    "effective_block": False,
                    "timer_guard": {},
                    "runtime_state": "unknown",
                    "reason": "restart_budget_loss_conservative",
                    "evidence_limit": True,
                }
                luxtronik_ww_budget_loss_blocked_until_fresh_budget = True
            if wp_type != 0 or restart_revalidation.get("ww_episode_restored"):
                wp_last_ww_cycle_start_ts = restart_revalidation["ww_cycle_started_ts"]
                wp_last_ww_cycle_target_c = restart_revalidation["ww_cycle_target_c"]
            pv_pause_blocked_until = restart_revalidation["pv_pause_blocked_until"]
            predump_heatpump_started_ts = saved.get('predump_heatpump_started_ts', 0.0)
            predump_heatpump_hold_until = saved.get('predump_heatpump_hold_until', 0.0)
            heat_price_block_started_ts = saved.get('heat_price_block_started_ts', 0.0)
            heat_policy_boost_delivered_kwh = saved.get('heat_policy_boost_delivered_kwh', 0.0)
            if restart_revalidation["active_command_saved"]:
                logger.warning(
                    "%s: %s (%s)",
                    restart_revalidation["diagnostic_signature"],
                    restart_revalidation["reason"],
                    os.path.basename(restored_state_source),
                )
            elif restart_revalidation["ww_hold_restored"] or restart_revalidation["pause_hold_restored"]:
                logger.info(
                    "%s: Nur konservative Sicherheits-Holds wiederhergestellt (%s)",
                    restart_revalidation["diagnostic_signature"],
                    os.path.basename(restored_state_source),
                )

            last_notstrom_status = saved.get('last_notstrom_status', 0)
        except Exception as exc:
            logger.debug("Energy-Manager-Status konnte nicht wiederhergestellt werden: %s", exc)

    cleanup_legacy_energy_state_file()

    # Init Ramdisk
    init_json = {"ts": datetime.now().isoformat(), "success": False, "error": "Dienst startet...", "data": {}, "status": {}}
    write_json_atomic_tolerant(RAMDISK_FILE, init_json, mode=0o664, warn_label="Luxtronik-Live-Datei")
    shelly_startup_sync_pending = bool(has_shelly_heatpump and wp)
    shelly_startup_sync_source = os.path.basename(restored_state_source) if restored_state_source else "cold_start"
    last_shelly_startup_sync_log_time = 0.0

    # Config Cache Init
    config_cache = startup_config
    if os.path.exists(V4_CONFIG_PATH):
        config_mtime = os.path.getmtime(V4_CONFIG_PATH)
    else:
        config_mtime = 0

    auto_mode_init = get_cfg_int(config_cache, 'auto_mode', 1)
    grid_limit_init = get_cfg_value(config_cache, 'GRID_START_LIMIT', -3500)

    if auto_mode_init == 0: logger.info("Automatik-Regelung ist DEAKTIVIERT (Nur Monitoring).")
    elif not wp: logger.info("Nur Lademanagement-Regeln sind aktiv.")
    else: logger.info(f"Start bei > {abs(grid_limit_init)}W Einspeisung.")

    script_start_time = time.time()
    last_wakeup_trigger_time = 0
    last_wb_locked = False
    last_wb2_locked = False
    guest_car_active = False
    last_history_write = 0
    last_push_awattar_sent = False

    import signal
    import sys
    def handle_sigterm(sig, frame):
        logger.info("Dienst wird beendet (SIGTERM). Schließe Verbindung sauber ab...")
        try:
            if latest_energy_live_state:
                persist_energy_restart_checkpoint(
                    ENERGY_STATE_FILE,
                    latest_energy_live_state,
                    energy_checkpoint_runtime,
                    force=True,
                )
            for wb_id, session in tuple(latest_car_sessions.items()):
                if session:
                    persist_car_session_checkpoint(
                        car_session_paths(wb_id)["checkpoint"],
                        session,
                        car_session_checkpoint_runtime.setdefault(int(wb_id), {}),
                        force=True,
                    )
        except Exception as checkpoint_exc:
            logger.error("Restart-Checkpoint beim Beenden fehlgeschlagen: %s", checkpoint_exc)
        if isinstance(wp, StiebelIsgSgReady):
            # Nur den selbst gesetzten SG-Ready-Eingang zurücknehmen, fremde Werte nie.
            try:
                wp.release_owned_input("sigterm")
            except Exception as release_exc:
                logger.error("Stiebel-ISG SG Ready: Rücknahme beim Beenden fehlgeschlagen: %s", release_exc)
        # wp ist direkt aus dem aeusseren Scope (Closure) zugaenglich — kein globals() noetig!
        if wp is not None and hasattr(wp, 'close'):
            try:
                wp.close()
                logger.info("WP-Verbindung geschlossen.")
            except Exception as e:
                logger.error(f"Fehler beim Schließen der WP-Verbindung: {e}")
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    while True:
        now = datetime.now()
        cycle_actions = []
        price_action = "NONE"
        predump_heatpump_raw_active = False
        predump_heatpump_active = False
        predump_heatpump_targets_reached = False
        predump_heatpump_protect_block = False
        predump_heatpump_hold_active = bool(predump_heatpump_hold_until and time.time() < predump_heatpump_hold_until)
        market_heatpump_release = {"allowed": False}
        market_heatpump_active = False
        market_heatpump_requested = False
        legacy_price_heatpump_active = False
        price_heatpump_start_block_remaining_s = 0.0
        price_heatpump_stop_block_remaining_s = 0.0
        price_heatpump_takt_start_blocked = False
        price_heatpump_takt_stop_held = False
        storage_manager_owns_energy = True
        energy_autonomy_allowed = False
        local_autonomy_blocked = []
        car_blocks_boost_applied = False
        heat_policy_decision = None
        heat_forecast_result = None
        heat_intent_export, heat_intent_runtime_validation = (
            build_heat_intent_shadow_projection({}, now_ts=time.time())
        )
        legacy_heat_automation_owner = (
            build_legacy_heat_automation_owner_contract(
                runtime_enabled=False,
                auto_mode=False,
                actuator_write_allowed=False,
                storage_budget_contract={},
                now_ts=time.time(),
            )
        )
        ww_timer_automation_owner = (
            build_legacy_heat_automation_owner_contract(
                runtime_enabled=False,
                auto_mode=False,
                actuator_write_allowed=False,
                storage_budget_contract={},
                now_ts=time.time(),
            )
        )
        heat_runtime_actuation = heat_runtime_actuation_contract(
            False,
            validated_intent=heat_intent_export,
            runtime_validation=heat_intent_runtime_validation,
            policy_owner=None,
            legacy_owner_contract=legacy_heat_automation_owner,
            now_ts=time.time(),
        )
        automatic_heat_actuation_allowed = False
        heatpump_pv_contract = {}
        heatpump_pv_output = {}
        heatpump_pv_hold_decision = None
        heatpump_pv_hold_reason = "not_evaluated"
        luxtronik_pv_direct = False
        heat_policy_price_gate_reason = ""
        heat_policy_runtime_enabled = False
        manual_ww_active = False
        ww_timer_window_active = False
        # Fehlende WP-Daten eröffnen weder Warmwasser- noch Kühlfreigaben.
        is_ww_timer_running = False
        ww_timer_target_c = None
        cooling_boost_allowed = False
        cooling_boost_mode = 0
        heatpump_budget_demand_class = "none"
        heatpump_budget_demand_target_c = None
        heatpump_positive_output_blocked_this_cycle = False
        heatpump_positive_output_block_reasons = []
        heatpump_soc_state = heatpump_soc_protection(None, None, now_ts=time.time())
        heatpump_soc_stop = False
        heatpump_soc_value = None
        heatpump_positive_signal_window = build_heatpump_positive_signal_window(
            heatpump_positive_signal_started_ts,
            compressor_running=wp_compressor_running_now,
            signal_readback_confirmed=(
                not heatpump_positive_signal_restored_unconfirmed
            ),
            signal_hold_guard=heatpump_positive_signal_hold_guard,
            clock_sample=control_time.sample(),
            start_reservation_allowed=(
                heatpump_positive_signal_start_reservation_allowed
            ),
            start_reservation_max_s=heatpump_start_reservation_max_s,
            now_ts=time.time(),
        )
        heatpump_positive_signal_hold_guard = copy.deepcopy(
            heatpump_positive_signal_window.get("hold_guard") or {}
        )
        if heatpump_positive_signal_started_ts <= 0.0:
            heatpump_boost_permission_active = False
        heatpump_positive_signal_restart_readback = {
            "schema_version": "heatpump_positive_actuator_readback_v1",
            "state_confirmed": False,
            "positive_confirmed": False,
            "nonpositive_confirmed": False,
            "provider": "none",
            "ts": 0.0,
            "state": None,
            "reason": "restart_positive_signal_not_pending",
        }
        heatpump_positive_signal_actuator_readback = {
            "schema_version": "heatpump_positive_actuator_readback_v1",
            "state_confirmed": False,
            "positive_confirmed": False,
            "nonpositive_confirmed": False,
            "provider": "none",
            "ts": 0.0,
            "state": None,
            "reason": "positive_signal_not_active",
        }
        central_heatpump_start_budget_gate = {
            "schema_version": "central_heatpump_start_budget_gate_v1",
            "allowed": False,
            "reason_code": "HEATPUMP_POSITIVE_DEMAND_MISSING",
            "blockers": ["HEATPUMP_POSITIVE_DEMAND_MISSING"],
        }
        central_heatpump_command_cap_w = 0
        central_heatpump_effective_budget_w = 0
        central_heatpump_effective_budget_source = "none"
        automatic_heat_start_allowed = False
        running_heatpump_observed_w = 0
        running_heatpump_accounting_w = 0
        running_heatpump_accounting_valid = False
        running_heatpump_budget_tolerance_w = 250
        running_heatpump_underfunded = False

        # ML-Prognose: Jeden Tag um 00:06 Uhr laden (Notifier erstellt sie um 00:05)
        if now.hour == 0 and now.minute == 6 and now.second < 5:
            ml_data = get_ml_prediction()
            if ml_data:
                logger.info(f"🧠 KI Tages-Prognose geladen: Haus ~{ml_data.get('home_kwh', 0):.1f} kWh | WP ~{ml_data.get('wp_kwh', 0):.1f} kWh")
            time.sleep(5) # Verhindert Mehrfach-Ausführung in der gleichen Minute

        # HA Standby Check: Wenn dieser Pi der Slave ist, darf er nicht auf Modbus zugreifen!
        is_standby = False
        try:
            if os.path.exists("/var/www/html/ramdisk/ha_status.json"):
                with open("/var/www/html/ramdisk/ha_status.json", "r") as f:
                    ha_data = json.load(f)
                    is_standby = (ha_data.get('mode') == 'slave' and ha_data.get('state') != 'failover')
        except: pass

        if is_standby:
            if wp: wp.close() # Modbus-Schnittstelle sofort für den Master freigeben!
            # Im Standby beobachtet diese Instanz weder E3DC noch Wärmepumpe:
            # Danach ist der Beginn einer Datenlücke unbekannt (keine geschenkte
            # Toleranz) und ein eigener manueller Boost nicht mehr belegt.
            e3dc_live_gap = {}
            manual_direct_boost = {"state": "unknown"}
            time.sleep(10)
            continue # Schleife abbrechen, nichts regel

        wp_write_allowed = (time.time() - script_start_time) > 65

        # 1. Konfiguration nur bei Dateiänderung neu laden (Smart Caching)
        try:
            if os.path.exists(V4_CONFIG_PATH):
                current_mtime = os.path.getmtime(V4_CONFIG_PATH)
                if current_mtime != config_mtime:
                    config_cache = load_e3dc_config_dict()
                    config_mtime = current_mtime
                    logger.info("Konfiguration aktualisiert (Dateiänderung erkannt).")
        except Exception as e:
            logger.error(f"Fehler beim Konfigurations-Check: {e}")

        current_config = dict(config_cache, **relay_config)

        try:
            # Dynamisches Nachladen wichtiger Parameter sicher im Try-Block
            AUTO_UPDATE_ENABLE = get_cfg_int(current_config, 'auto_update_enable', 0)
            update_time_str = str(get_cfg_value(current_config, 'auto_update_time', "23:00"))
            try: update_hour, update_minute = map(int, update_time_str.split(':'))
            except: update_hour, update_minute = 23, 0

            GRID_START_LIMIT = get_cfg_value(current_config, 'GRID_START_LIMIT', -3500)
            PV_BOOST_DELAY = get_cfg_int(current_config, 'pv_boost_delay', 30)
            heatpump_start_reservation_max_s = heatpump_start_reservation_duration_s(
                wp_type, shelly_sg_ip, sg_ready_output=isinstance(wp, StiebelIsgSgReady),
                config=current_config,
            )
            sg_ready_temperature_control = (
                heatpump_start_semantics(current_config) == HEATPUMP_START_SEMANTICS_SG_READY
            )
            STOP_DELAY_MINUTES = get_cfg_int(current_config, 'stop_delay_minutes', 10)
            WP_MIN_RUNTIME_MIN = get_cfg_value(current_config, 'wp_min_runtime_min', 30.0)
            WP_RESTART_BLOCK_MIN = get_cfg_value(current_config, 'wp_restart_block_min', 20.0)
            PREDUMP_HEATPUMP_MIN_RUNTIME_MIN = max(0.0, get_cfg_value(current_config, 'predump_heatpump_min_runtime_min', 60.0))
            WP_TAKT_PROTECT = (int(wp_type) in (0, 1, 3, 5) or has_shelly_heatpump) and (WP_MIN_RUNTIME_MIN > 0 or WP_RESTART_BLOCK_MIN > 0)
            # Der Stiebel-ISG-SG-Ready-Ausgang unterliegt denselben Takt- und Wiedereinschaltsperren.
            WP_TAKT_PROTECT = WP_TAKT_PROTECT or (stiebel_sg_output_active and (WP_MIN_RUNTIME_MIN > 0 or WP_RESTART_BLOCK_MIN > 0))
            MIN_SOC = get_cfg_value(current_config, 'MIN_SOC', 80)
            AUTO_MODE = get_cfg_int(current_config, 'auto_mode', 1)
            HEIZGRENZE_TEMP = get_cfg_value(current_config, 'HEIZGRENZE_TEMP', 10.0)
            storage_manager_owns_energy = get_cfg_int(current_config, 'storage_manager_owns_energy_distribution', 1) == 1
            energy_autonomy_allowed = (
                not storage_manager_owns_energy
                or get_cfg_int(current_config, 'energy_manager_legacy_autonomy_enable', 0) == 1
            )
            # Gecachte Sollwerte für die Schleife
            CONF_WWS = get_cfg_value(current_config, 'WWS', 50.0)
            CONF_WWW = get_cfg_value(current_config, 'WWW', 48.0)
            CONF_HZ  = get_cfg_value(current_config, 'HZ', 32.0)
            CONF_KHL = get_cfg_value(current_config, 'KHL', 16.0)
            IDM_COOLING_BOOST_MIN_AT = get_cfg_value(current_config, 'idm_cooling_boost_min_at', 23.0)
            IDM_PV_SURPLUS_ENABLE = get_cfg_int(current_config, 'idm_pv_surplus_enable', 1)
            IDM_PV_SURPLUS_MAX_KW = get_cfg_value(current_config, 'idm_pv_surplus_max_kw', 2.0)
            IDM_PV_SURPLUS_MIN_KW = get_cfg_value(current_config, 'idm_pv_surplus_min_kw', 0.8)
            IDM_PV_SURPLUS_RAMP_KW = get_cfg_value(current_config, 'idm_pv_surplus_ramp_kw', 0.2)
            IDM_PV_SURPLUS_DEADBAND_KW = get_cfg_value(current_config, 'idm_pv_surplus_deadband_kw', 0.1)
            IDM_PV_SURPLUS_HEARTBEAT_S = get_cfg_value(current_config, 'idm_pv_surplus_heartbeat_s', 60.0)
            IDM_PV_SURPLUS_MIN_WRITE_INTERVAL_S = get_cfg_value(current_config, 'idm_pv_surplus_min_write_interval_s', 10.0)
            if wp_type == 1 and wp and hasattr(wp, 'configure_surplus'):
                wp.configure_surplus(
                    IDM_PV_SURPLUS_ENABLE,
                    IDM_PV_SURPLUS_MAX_KW,
                    IDM_PV_SURPLUS_MIN_KW,
                    IDM_PV_SURPLUS_RAMP_KW,
                    IDM_PV_SURPLUS_DEADBAND_KW,
                    IDM_PV_SURPLUS_HEARTBEAT_S,
                    IDM_PV_SURPLUS_MIN_WRITE_INTERVAL_S
                )

            # WW Software-Timer
            WW_TIMER_ENABLE = get_cfg_int(current_config, 'ww_timer_enable', 0)
            WW_VON = get_cfg_value(current_config, 'wwvon', 0.0)
            WW_BIS = get_cfg_value(current_config, 'wwbis', 24.0)
            WW_NORMAL = get_cfg_value(current_config, 'ww_normal', 45.0)
            WW_ECO = get_cfg_value(current_config, 'ww_eco', 35.0)
            WW_CIRC_VON = get_cfg_value(current_config, 'ww_circ_von', 5.5)
            WW_CIRC_BIS = get_cfg_value(current_config, 'ww_circ_bis', 20.0)
            WW_CIRC_ON = get_cfg_int(current_config, 'ww_circ_on', 5)
            WW_CIRC_OFF = get_cfg_int(current_config, 'ww_circ_off', 25)
            WW_CIRC_BOOST = get_cfg_int(current_config, 'ww_circ_boost', 0)
            WW_SOFORT_DURATION = get_cfg_int(current_config, 'ww_sofort_duration', 120)

            # Der allgemeine Wärme-Preis-Boost ist in dieser Migrationsphase
            # ausschließlich ein Candidate/Shadow. Dieser Nutzerwunsch darf
            # weder durch die historische Energy-Manager-Autonomie noch durch
            # einen NT-Zeitpfad direkt in einen Aktorbefehl übersetzt werden.
            heat_price_boost_candidate_requested = (
                get_cfg_int(current_config, 'price_boost_enable', 0) == 1
            )
            PRICE_LIMIT = get_cfg_value(current_config, 'price_limit', 20.0)
            PRICE_MIN_DURATION = get_cfg_value(current_config, 'price_min_duration', 60)
            PRICE_MAX_DAILY = get_cfg_value(current_config, 'price_max_daily', 180)
            PRICE_HARD_LIMIT = get_cfg_value(current_config, 'price_hard_limit', -99.0)
            PRICE_PAUSE_LIMIT = get_cfg_value(current_config, 'price_pause_limit', 35.0)
            HEAT_POLICY_RUNTIME_ENABLE = get_cfg_int(current_config, 'heat_policy_runtime_enable', 0)
            heat_policy_runtime_enabled = HEAT_POLICY_RUNTIME_ENABLE == 1
            heat_runtime_actuation = heat_runtime_actuation_contract(
                heat_policy_runtime_enabled,
                validated_intent=heat_intent_export,
                runtime_validation=heat_intent_runtime_validation,
                policy_owner=None,
                legacy_owner_contract=legacy_heat_automation_owner,
                now_ts=time.time(),
            )
            automatic_heat_actuation_allowed = (
                automatic_heat_policy_actuation_allowed(
                    heat_policy_runtime_enabled,
                    heat_runtime_actuation,
                )
            )
            WQ_MIN_TEMP = get_cfg_value(current_config, 'wq_min_temp', 1.0)
            RL_SOURCE = str(get_cfg_value(current_config, 'rl_source', 'internal'))
            MANUAL_BOOST_MIN_SOC = get_cfg_value(current_config, 'manual_boost_min_soc', 25)
            MANUAL_BOOST_MAX_DURATION = get_cfg_value(current_config, 'manual_boost_max_duration', 180)

            legacy_mb_enable = get_cfg_int(current_config, 'morning_boost_enable', 0)
            legacy_si_enable = get_cfg_int(current_config, 'super_intelligence_enable', 0)
            if not legacy_discharge_warned and (legacy_mb_enable == 1 or legacy_si_enable == 1):
                logger.info("Legacy-Speicherentladung im Energy Manager ist deaktiviert; Storage Manager/Simulator steuern Pre-Dump und Ladekurve.")
                legacy_discharge_warned = True

            SMART_WBHOUR_ENABLE_RAW = get_cfg_int(current_config, 'smart_wbhour_enable', 0)
            SMART_WBHOUR_ENABLE = SMART_WBHOUR_ENABLE_RAW if energy_autonomy_allowed else 0
            try: CAR_CAPACITY = float(get_cfg_value(current_config, 'car_capacity', 72.0))
            except: CAR_CAPACITY = 72.0
            try: CAR_TARGET_SOC = float(get_cfg_value(current_config, 'car_target_soc', 80.0))
            except: CAR_TARGET_SOC = 80.0
            try: CAR_CHARGE_POWER = float(get_cfg_value(current_config, 'car_charge_power', 11.0))
            except: CAR_CHARGE_POWER = 11.0

            V2H_ENABLE = get_cfg_int(current_config, 'v2h_enable', 0)
            V2H_MIN_SOC = float(get_cfg_value(current_config, 'v2h_min_soc', 40.0))
            V2H_BAT_SOC_LIMIT = float(get_cfg_value(current_config, 'v2h_bat_soc_limit', 10.0))

            BL_IGNORE_PLUG = get_cfg_int(current_config, 'bluelink_ignore_plug_status', 0)

            TELEGRAM_TOKEN = str(get_cfg_value(current_config, 'telegram_token', ''))
            TELEGRAM_CHAT_ID = str(get_cfg_value(current_config, 'telegram_chat_id', ''))

            PV_PAUSE_ENABLE_RAW = get_cfg_int(current_config, 'pv_pause_enable', 0)
            PV_PAUSE_ENABLE = PV_PAUSE_ENABLE_RAW if energy_autonomy_allowed else 0
            PV_PAUSE_SOC = get_cfg_value(current_config, 'pv_pause_soc', 80)
            PV_PAUSE_WATT = get_cfg_value(current_config, 'pv_pause_watt', 3000.0)
            PV_PAUSE_TIMEOUT_MINUTES = get_cfg_value(current_config, 'pv_pause_timeout_minutes', 120)
            PV_PAUSE_MIN_AT = get_cfg_value(current_config, 'pv_pause_min_at', 0.0)
            PV_PAUSE_MAX_TEMP_DROP = get_cfg_value(current_config, 'pv_pause_max_temp_drop', 4.0)
            LUXTRONIK_PAUSE_SETPOINT_C = max(
                15.0,
                min(22.0, get_cfg_value(current_config, 'luxtronik_pause_setpoint_c', 20.0)),
            )
            PAUSE_SETPOINT_C = LUXTRONIK_PAUSE_SETPOINT_C if wp_type == 0 else 20.0
            SOURCE_RECOVERY_REQUEST_GRACE_S = max(90.0, min(300.0, float(PV_BOOST_DELAY) * 3.0))
            local_autonomy_blocked = []
            if heat_price_boost_candidate_requested:
                local_autonomy_blocked.append(
                    "allgemeine Wärmepumpen-Preisverschiebung (nur Candidate/Shadow)"
                )
            if not energy_autonomy_allowed:
                if PV_PAUSE_ENABLE_RAW == 1:
                    local_autonomy_blocked.append("PV-Pause")
                if SMART_WBHOUR_ENABLE_RAW == 1:
                    local_autonomy_blocked.append("Smart-wbhour")
                if legacy_mb_enable == 1 or legacy_si_enable == 1:
                    local_autonomy_blocked.append("Legacy-Morning/SI")
            if local_autonomy_blocked and not legacy_autonomy_warned:
                logger.info(
                    "Zentrale Besitzerregel aktiv: Storage Manager entscheidet Energieverteilung; "
                    "Energy Manager führt nur gebundene Freigaben aus. Blockierte lokale Autonomie: %s. "
                    "Pre-Dump-, Negativpreisplan- und manuelle Freigaben bleiben getrennt erlaubt.",
                    ", ".join(local_autonomy_blocked),
                )
                legacy_autonomy_warned = True

            # Auto-Update Check oder Update-Benachrichtigung
            push_notify_updates = str(get_cfg_value(current_config, 'push_notify_updates', '0')).lower() in ['1', 'true']

            if AUTO_UPDATE_ENABLE == 1 or push_notify_updates:
                if now.hour == update_hour and now.minute == update_minute:
                    if not update_checked_today:
                        logger.info(f"Starte tägliche Update-Prüfung ({update_hour:02d}:{update_minute:02d} Uhr)...")
                        install_root = os.path.abspath(os.path.join(script_dir, "../../"))

                        if AUTO_UPDATE_ENABLE == 1:
                            if os.path.isfile("/.dockerenv"):
                                logger.error(
                                    "Auto-Update im Container ist gesperrt; "
                                    "der Release-Wechsel muss auf dem Docker-Host erfolgen."
                                )
                            elif os.path.isfile(UPDATE_DISPATCHER) and os.access(UPDATE_DISPATCHER, os.X_OK):
                                try:
                                    log_file = os.path.join(LOG_DIR, "auto_self_update.log")
                                    cmd = (
                                        [UPDATE_DISPATCHER]
                                        if os.geteuid() == 0
                                        else ["/usr/bin/sudo", "-n", "--", UPDATE_DISPATCHER]
                                    )

                                    with open(log_file, "w") as f:
                                        f.write(f"=== Starting Auto-Update at {datetime.now()} ===\n")
                                        f.write("Command: " + " ".join(cmd) + "\n---\n")
                                    os.chmod(log_file, 0o664)

                                    logger.info("Übergebe Auto-Update an den root-eigenen Hintergrund-Dispatcher.")
                                    with open(log_file, "a") as output:
                                        result = subprocess.run(
                                            cmd,
                                            stdin=subprocess.DEVNULL,
                                            stdout=output,
                                            stderr=subprocess.STDOUT,
                                            timeout=30,
                                            check=False,
                                        )
                                    if result.returncode == 0:
                                        logger.info(
                                            "Update gestartet: e3dc-web-update.service; "
                                            "Status: systemctl status --no-pager e3dc-web-update.service; "
                                            "Protokoll: journalctl -fu e3dc-web-update.service; "
                                            "Dateilog: tail -f /var/log/e3dc-control/web-update.log"
                                        )
                                    else:
                                        logger.error(
                                            "Update-Dispatcher lehnte den Auftrag ab (Exit %s); "
                                            "Details: %s",
                                            result.returncode,
                                            log_file,
                                        )
                                except Exception as e:
                                    logger.error(f"Fehler beim Starten des Auto-Updates: {e}")
                            else:
                                logger.error(
                                    "Auto-Update fehlgeschlagen: root-eigener Update-Dispatcher "
                                    "fehlt oder ist nicht ausführbar (%s).",
                                    UPDATE_DISPATCHER,
                                )

                        # Nur Benachrichtigung (kein Auto-Update)
                        elif push_notify_updates:
                            try:
                                # 1. Fetch remote (kurzer Prozess)
                                subprocess.run(["git", "-C", install_root, "fetch"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                                # 2. Count new commits
                                res = subprocess.run(["git", "-C", install_root, "rev-list", "--count", "HEAD..@{u}"], capture_output=True, text=True, timeout=5)
                                if res.returncode == 0:
                                    commits_behind = int(res.stdout.strip())
                                    if commits_behind > 0:
                                        # "Nur 1x benachrichtigen, auch wenn weitere Commits hinzukommen" (vergleiche lokalen HEAD Hash)
                                        local_hash_res = subprocess.run(["git", "-C", install_root, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5)
                                        if local_hash_res.returncode == 0:
                                            local_hash = local_hash_res.stdout.strip()
                                            notified_file = "/var/www/html/ramdisk/last_notified_update_hash.txt"

                                            already_notified = False
                                            if os.path.exists(notified_file):
                                                with open(notified_file, "r") as nf:
                                                    if nf.read().strip() == local_hash:
                                                        already_notified = True

                                            if not already_notified:
                                                actions = json.dumps([
                                                    {"action": "update_now", "title": "Jetzt Aktualisieren"}
                                                ])
                                                send_webpush('push_notify_updates', 'Neues Update verfügbar!', f"Es gibt {commits_behind} neue Änderung(en) für E3DC-Control. Bitte im System-Menü aktualisieren.", url="/logs.php", actions=actions)
                                                with open(notified_file, "w") as nf:
                                                    nf.write(local_hash)
                            except Exception as e:
                                logger.error(f"Fehler bei Update-Prüfung für Web-Push: {e}")

                        update_checked_today = True
                else:
                    update_checked_today = False

            manual_boost_command = read_manual_boost_command()
            manual_ww_requested_before_io = False
            try:
                _ww_flag_ts = os.path.getmtime("/var/www/html/ramdisk/manual_ww_boost.flag")
                manual_ww_requested_before_io = bool(
                    0 <= time.time() - _ww_flag_ts < float(WW_SOFORT_DURATION) * 60.0)
            except OSError:
                pass
            if isinstance(wp, SafeLuxtronik):
                wp.channel_intents = []
                _channel_command_ts_before_policy = last_wp_command_time
                _channel_stop_ts_before_policy = wp_last_pv_boost_stop_ts
                _channel_signal_ts_before_policy = heatpump_positive_signal_started_ts
                _channel_signal_guard_before_policy = copy.deepcopy(heatpump_positive_signal_hold_guard)
            wp_data = {}
            wp_status = {}
            wp_compressor_running_now = False
            wp_compressor_observation_valid = False
            luxtronik_ww_runtime_contract = {
                "state": "unknown",
                "ww_running": False,
                "compressor_running": False,
                "reason": "runtime_not_sampled",
            }
            luxtronik_operating_stage_contract = {
                "schema_version": "luxtronik_operating_stage_v1",
                "status": "EVIDENCE_LIMIT",
                "stage": "unknown",
                "label": "Luxtronik-Status nicht belegt",
                "reason_code": "LUXTRONIK_RUNTIME_NOT_SAMPLED",
                "domain": "unknown",
                "ww_requested": None,
                "hydraulics_active": None,
                "compressor_running": None,
                "frequency_hz": None,
                "frequency_target_hz": None,
                "target_load_confirmed": False,
                "full_load_confirmed": False,
                "evidence": [],
            }
            luxtronik_ww_budget_loss_effective_block = False
            wp_live_ts = None
            wp_live_age_s = None
            wp_live_fresh = False
            at = 20.0
            at_mittel = at
            success = False
            wq_aus = 10.0
            wp_error_msg = ""
            if not wp: success = True

            # 1. Daten von WP holen
            try:
                with open(WS_JSON_FILE, "r", encoding="utf-8") as f:
                    wp_live_ts = os.path.getmtime(WS_JSON_FILE)
                    wp_live_freshness = heatpump_native_source_freshness(
                        wp_live_ts,
                        now_ts=time.time(),
                        max_age_s=HEATPUMP_LIVE_REVALIDATION_MAX_AGE_S,
                    )
                    wp_live_age_s = wp_live_freshness["source_age_s"]
                    wp_live_fresh = wp_live_freshness["source_fresh"]
                    raw_ws_data = json.load(f)
                    native_live = normalize_native_heatpump_live_payload(
                        raw_ws_data,
                        wp_type,
                    )
                    ws_data = native_live["data"]
                    # Mappe das WebSocket-JSON auf die alten Modbus-Keys für Kompatibilität, aber behalte Originale!
                    wp_data = dict(ws_data)



                    # Helper Funktion um nur echte Werte zu mappen ohne Fake-Defaults wie 30.0 / 10.0 zu erzeugen
                    def _map(target, sources, transform=None):
                        for s in sources:
                            if s in ws_data and ws_data[s] is not None:
                                wp_data[target] = transform(ws_data[s]) if transform else ws_data[s]
                                return

                    _map('Aussentemp', ['Außentemperatur'])
                    _map('Aussentemp_Mittel', ['Außentemperatur_Mittel', 'Gemittelte Außentemperatur', 'Mitteltemperatur'])
                    _map('Sole_Ein', ['Wärmequelle-Ein', 'Zuluft'])
                    _map('Sole_Aus', ['Wärmequelle-Aus'])
                    _map('Vorlauf_Ist', ['Vorlauf_Ist', 'Vorlauf'])
                    _map('Ruecklauf_Ist', ['Ruecklauf_Ist', 'Rücklauf'])
                    _map('Ruecklauf_Soll', ['Ruecklauf_Soll', 'Rückl.-Soll'])
                    _map('Ruecklauf_Extern', ['Ruecklauf_Extern', 'Rückl.-Extern'])
                    _map('Warmwasser_Ist', ['Warmwasser-Ist', 'Warmwasser_Ist'])
                    _map('Warmwasser_Soll', ['Warmwasser-Soll', 'Warmwasser_Soll'])
                    _map('Leistung_Heiz_kW', ['Heizleistung Ist', 'Leistung_Heiz_kW'])
                    _map('Leistung_Verdichter_W', ['Leistungsaufnahme'], lambda x: x * 1000.0)
                    _map('Verdichter_Ein', ['Verdichter', 'Verdichter 1'])
                    _map('Energie_Waerme_kWh', ['Wärmemenge Gesamt', 'Wärmemenge_Gesamt'])
                    _map('Energie_Elek_kWh', ['Leistungsaufnahme_Gesamt', 'Leistungsaufnahme Gesamt'])
                    _map('Freq_Ist', ['Freq_Ist', 'Freq. aktuell'])
                    _map('Freq_Soll', ['Freq_Soll', 'Freq. Sollwert'])

                    # Der WebSocket liefert auf manchen Luxtronik-Versionen nur
                    # Waermequelle-Ein. Sole_Aus kommt dann direkt aus Modbus 10111.
                    if hasattr(wp, 'read_source_temperatures'):
                        _src_temps = wp.read_source_temperatures()
                        for _k, _v in _src_temps.items():
                            if _v is not None and (wp_data.get(_k) is None or wp_data.get(_k) == ''):
                                wp_data[_k] = _v

                    operating_mode_ws = normalize_luxtronik_operating_mode(ws_data.get('Betriebszustand'))
                    if operating_mode_ws is not None:
                        wp_data['Betriebsart'] = operating_mode_ws

                    hz_mode_raw = native_live["hz_mode_raw"]
                    ww_mode_raw = native_live["ww_mode_raw"]
                    shi_hz_mode = normalize_luxtronik_shi_mode(hz_mode_raw)
                    shi_ww_mode = normalize_luxtronik_shi_mode(ww_mode_raw)
                    has_valid_status_data = bool(
                        wp_live_fresh
                        and native_live["provider_valid"]
                        and (shi_hz_mode is not None or shi_ww_mode is not None)
                    )

                    # Pausiere Steuerung, wenn WP manuell in den Ferien- oder Frostschutzmodus versetzt wurde
                    wp_is_vacation = False
                    for m_str in [str(hz_mode_raw).lower(), str(ww_mode_raw).lower()]:
                        if any(x in m_str for x in ['ferien', 'urlaub', 'frost']):
                            wp_is_vacation = True

                    if wp_is_vacation:
                        wp_write_allowed = False

                    # Luxtronik hat den statischen "Sollwert Warmw." und das aktuelle Live-Ziel "Warmwasser-Soll"
                    ww_soll = ws_data.get('Warmwasser-Soll', ws_data.get('Sollwert Warmw.', 45.0))
                    if not isinstance(ww_soll, (int, float)): ww_soll = 45.0

                    hz_soll = ws_data.get('Sollwert Heizen', 20.0)
                    if not isinstance(hz_soll, (int, float)): hz_soll = 20.0

                    wp_status = {
                        'valid': has_valid_status_data,
                        'source_fresh': wp_live_fresh,
                        'source_ts': wp_live_ts,
                        'source_age_s': wp_live_age_s,
                        'source': native_live["source"] or None,
                        'provider_valid': native_live["provider_valid"],
                        'power_source': ws_data.get('stiebel_power_source'),
                        'SHI_HZ_Mode': shi_hz_mode,
                        'SHI_HZ_Mode_Raw': hz_mode_raw,
                        'HZ_Mode': shi_hz_mode,
                        'HZ_Setpoint': float(hz_soll),
                        'HZ_Setpoint_Raw': ws_data.get('Sollwert Heizen'),
                        'SHI_WW_Mode': shi_ww_mode,
                        'SHI_WW_Mode_Raw': ww_mode_raw,
                        'WW_Mode': shi_ww_mode,
                        'WW_Setpoint': float(ww_soll),
                        'WW_Setpoint_Raw': ws_data.get('Sollwert Warmw.'),
                        # Zirkulationsstatus aus WebSocket: "Ein"->1, "Aus"->0, "---"->None
                        'CIRC_Mode': (1 if 'ein' in str(ws_data.get('Zirkulation', '---')).lower()
                                      else (0 if 'aus' in str(ws_data.get('Zirkulation', '---')).lower()
                                            else None))
                    }
            except Exception as e:
                logger.debug(f"Konnte waermepumpe.json nicht lesen: {e}")

            if isinstance(wp, SafeLuxtronik):
                # WebSocket-Komfortziele sind keine SHI-Registerbelege. Der
                # bestehende serielle Treiber liest Modus und Ziel gemeinsam.
                _raw_shi = wp.read_channel_status()
                wp_status["SHI_Source_ts"] = _raw_shi.get("sample_ts")
                wp_status["SHI_Source_valid"] = bool(_raw_shi)
                wp_status["SHI_Query_ts"] = _raw_shi.get("query_ts")
                wp_status["SHI_Readback_source"] = _raw_shi.get("source")
                for _channel in ("HZ", "WW"):
                    wp_status["SHI_" + _channel + "_Mode_Raw"] = _raw_shi.get("SHI_" + _channel + "_Mode")
                    wp_status[_channel + "_Setpoint_Raw"] = _raw_shi.get("SHI_" + _channel + "_Setpoint")

            restart_was_valid = not bool(restart_revalidation.get("safe_stop_required", True))
            if isinstance(wp, ShellyHeatpump):
                if bool(restart_revalidation.get("actuator_state_valid")) and bool(AUTO_MODE):
                    restart_revalidation = revalidate_restored_heatpump_state(
                        restart_revalidation,
                        live_state_valid=False,
                        actuator_state_valid=True,
                        auto_mode_enabled=True,
                        validation_source="shelly_relay_readback",
                    )
                else:
                    restart_revalidation = revalidate_shelly_restart_state(
                        restart_revalidation,
                        wp,
                        auto_mode_enabled=bool(AUTO_MODE),
                    )
            else:
                restart_revalidation = revalidate_restored_heatpump_state(
                    restart_revalidation,
                    live_state_valid=bool(wp_status.get("valid")),
                    auto_mode_enabled=bool(AUTO_MODE),
                )
            if isinstance(wp, ShellyHeatpump):
                # Regelmäßige Istwerte für Planung und Anzeige. Positive
                # Befehle lesen den separaten EVU-Kontakt selbst erneut.
                wp.refresh_sg_readback_if_due()
            if isinstance(wp, StiebelIsgSgReady):
                # Opt-in und Nutzerfreigabe je Zyklus binden; die Leserunde nimmt
                # ausschließlich den eigenen Eingang zurück (Start, Nutzer-Aus,
                # Schreibschalter aus, Wiederkehr) und schreibt nie 1.
                try:
                    wp.update_runtime(
                        enabled=stiebel_sg_ready_output_contract(current_config)["active"],
                        auto_mode_enabled=(AUTO_MODE == 1),
                    )
                    wp.refresh_readback_if_due(observe_only=bool(AUTO_MODE == 0
                        or manual_boost_command.get("action") == "off"
                        or wp.startup_reconcile_pending
                        or (heatpump_user_stop.get("direct") or {}).get("active")
                            and not (heatpump_user_stop.get("direct") or {}).get("confirmed")))
                except Exception as stiebel_exc:
                    logger.error("Stiebel-ISG SG Ready: Leserunde fehlgeschlagen: %s", stiebel_exc)
            if heatpump_positive_signal_restored_unconfirmed:
                heatpump_positive_signal_restart_readback = (
                    heatpump_positive_actuator_readback(
                        {
                            "wp": wp,
                            "wp_type": wp_type,
                            "wp_status": wp_status,
                            "wp_data": wp_data,
                            "current_config": current_config,
                            "withdrawal_only": AUTO_MODE == 0,
                        },
                        now_ts=time.time(),
                    )
                )
                restart_revalidation["positive_signal_readback"] = copy.deepcopy(
                    heatpump_positive_signal_restart_readback
                )
                reconcile_heatpump_driver_cache_from_readback(
                    wp,
                    wp_type,
                    heatpump_positive_signal_restart_readback,
                )
                if heatpump_positive_signal_restart_readback.get(
                    "positive_confirmed"
                ) is True:
                    # Nur der frische non-normale Aktor-Readback macht aus der
                    # restaurierten Zeit-/Demand-Buchhaltung wieder eine
                    # laufende Signalhaltezeit. Es wird kein Write ausgelöst.
                    # Die lokale Freigabelatch wird dabei aus genau diesem
                    # Readback rehydriert. Die zentrale Startfreigabe bleibt
                    # getrennt: Sie darf bei 0 W nicht als neue Startquelle
                    # dienen, während der bestehende Aktorzustand nach einem
                    # Prozessneustart weiterhin bis zum Safety-/Hold-Entscheid
                    # beobachtet werden muss.
                    heatpump_boost_permission_active = True
                    heatpump_positive_signal_restored_unconfirmed = False
                    heatpump_positive_signal_restart_budget_rearm_pending = (
                        False
                    )
                    if heatpump_positive_signal_demand_class in {
                        "pre_dump",
                        "market_price",
                        "price",
                        "pv_surplus",
                    } or (AUTO_MODE == 0 and restart_revalidation.get("active_command_saved")):
                        boost_active = True
                    if heatpump_positive_signal_demand_class in {
                        "market_price",
                        "price",
                    }:
                        price_boost_active = True
                    restart_revalidation[
                        "positive_signal_restore_status"
                    ] = "fresh_positive_readback_confirmed"
                    logger.info(
                        "WP-Restart: positive %s-Freigabe frisch bestätigt; "
                        "bestehende Signalzeit wird weiter beobachtet.",
                        heatpump_positive_signal_restart_readback.get(
                            "provider",
                            "Aktor",
                        ),
                    )
                elif heatpump_positive_signal_restart_readback.get(
                    "nonpositive_confirmed"
                ) is True:
                    # Ein frischer Normal-/Pause-Readback widerlegt das alte
                    # positive Signal. Ein neuer Start muss wieder Nachfrage
                    # publizieren und auf das Folgezyklus-Budget warten.
                    heatpump_positive_signal_started_ts = 0.0
                    heatpump_positive_signal_demand_class = "none"
                    heatpump_positive_signal_restored_unconfirmed = False
                    heatpump_positive_signal_hold_guard = {}
                    heatpump_positive_signal_start_reservation_allowed = False
                    heatpump_positive_signal_restart_budget_rearm_pending = (
                        False
                    )
                    heatpump_budget_demand_active_class = "none"
                    heatpump_budget_demand_first_seen_ts = 0.0
                    boost_active = False
                    price_boost_active = False
                    restart_revalidation[
                        "positive_signal_restore_status"
                    ] = "fresh_nonpositive_readback_discarded"
                    logger.info(
                        "WP-Restart: %s-Aktor ist frisch nichtpositiv; "
                        "altes Signal-Bookkeeping verworfen.",
                        heatpump_positive_signal_restart_readback.get(
                            "provider",
                            "Aktor",
                        ),
                    )
                else:
                    restart_revalidation[
                        "positive_signal_restore_status"
                    ] = "EVIDENCE_LIMIT"
                    if heatpump_positive_signal_restart_budget_rearm_pending:
                        # Das alte Demand-Wasserzeichen darf kein neues
                        # Positivkommando freigeben. Die nächste reale Nachfrage
                        # erhält daher eine neue First-seen-Kante.
                        heatpump_budget_demand_active_class = "none"
                        heatpump_budget_demand_first_seen_ts = 0.0
                        heatpump_positive_signal_restart_budget_rearm_pending = (
                            False
                        )
                        logger.warning(
                            "WP-Restart: positive Aktorrückmeldung fehlt; "
                            "keine Signalhalte-/Refresh-Kante, neuer Start nur "
                            "nach frischem Folgezyklus-Budget."
                        )
                heatpump_positive_signal_window = (
                    build_heatpump_positive_signal_window(
                        heatpump_positive_signal_started_ts,
                        compressor_running=wp_compressor_running_now,
                        signal_readback_confirmed=(
                            not heatpump_positive_signal_restored_unconfirmed
                        ),
                        signal_hold_guard=heatpump_positive_signal_hold_guard,
                        clock_sample=control_time.sample(),
                        start_reservation_allowed=(
                            heatpump_positive_signal_start_reservation_allowed
                        ),
                        start_reservation_max_s=heatpump_start_reservation_max_s,
                        now_ts=time.time(),
                    )
                )
                heatpump_positive_signal_hold_guard = copy.deepcopy(
                    heatpump_positive_signal_window.get("hold_guard") or {}
                )
            if restart_revalidation.get("safe_stop_required"):
                # Stale oder unbekannte Messwerte dürfen nach der Anlaufwartezeit
                # keinen neuen Aktorbefehl freigeben. Nutzer-Aus bleibt ebenfalls Aus.
                wp_write_allowed = False
            if not restart_revalidation.get("safe_stop_required") and not restart_was_valid:
                logger.info(
                    "%s: Frischer %s-Zustand bestätigt; Policy entscheidet neu.",
                    restart_revalidation.get("diagnostic_signature", "HEATPUMP_RESTART_REVALIDATION"),
                    restart_revalidation.get("validation_source", "Wärmepumpen-Live"),
                )

            wp_connected = False
            if wp:
                wp_connected = wp.connect()
                if wp_connected:

                    if hasattr(wp, 'read_runtime_status'):
                        runtime_status = wp.read_runtime_status()
                        if isinstance(runtime_status, dict) and runtime_status:
                            for key, value in runtime_status.items():
                                if value is not None:
                                    wp_data[key] = value
                            wp_status['physical_valid'] = bool(runtime_status.get('Runtime_Status_Valid'))
                            wp_status['Status_Heizen'] = runtime_status.get('Status_Heizen')
                            wp_status['Status_Warmwasser'] = runtime_status.get('Status_Warmwasser')
                            wp_status['Betriebsart'] = runtime_status.get('Betriebsart')
                            wp_status['Status_Waermepumpe_Bitmask'] = runtime_status.get('Status_Waermepumpe_Bitmask')

                    if hasattr(wp, 'observe_shi_status') and wp_status.get('source_fresh'):
                        wp.observe_shi_status(
                            wp_status.get('SHI_HZ_Mode'),
                            wp_status.get('HZ_Setpoint'),
                            wp_status.get('SHI_WW_Mode'),
                            wp_status.get('WW_Setpoint'),
                        )

                    wp_compressor_observation_valid = bool(
                        (wp_status.get('physical_valid') is True
                         and wp_data.get('Status_Waermepumpe_Bitmask') is not None)
                        or (
                            wp_live_fresh
                            and (wp_type != 4 or native_live["compressor_valid"])
                            and any(
                                wp_data.get(key) is not None
                                for key in ('Verdichter_Ein', 'Verdichter', 'Verdichter 1', 'Leistung_Verdichter_W')
                            )
                        )
                    )
                    if wp_compressor_observation_valid:
                        wp_compressor_running_now = heatpump_compressor_running(wp_data, wp_status)
                        compressor_transition_ts = time.time()
                        if wp_compressor_running_now and wp_compressor_was_running is not True:
                            if (wp_compressor_restored_start_ts > 0
                                    and compressor_transition_ts <= wp_compressor_restored_until_ts):
                                wp_compressor_last_start_ts = wp_compressor_restored_start_ts
                            elif (wp_compressor_was_running is False
                                    and 0 <= compressor_transition_ts - wp_compressor_last_observation_ts <= 60.0):
                                wp_compressor_last_start_ts = compressor_transition_ts
                            else:
                                # Erstprobe oder Beobachtungslücke: kein neuer Startbeleg.
                                wp_compressor_last_start_ts = 0.0
                        elif not wp_compressor_running_now and wp_compressor_was_running is True:
                            wp_compressor_last_stop_ts = compressor_transition_ts
                            wp_last_pv_boost_start_ts = 0.0
                            # Nur ein gemessener Stillstand beendet die WW-Episode.
                            wp_last_ww_cycle_start_ts = 0.0
                            wp_last_ww_cycle_target_c = 0.0
                            wp_compressor_last_run_s = (max(0.0,
                                compressor_transition_ts - wp_compressor_last_start_ts)
                                if wp_compressor_last_start_ts > 0.0 else None)
                            # Der beobachtete Übergang belegt den Stillstand auch
                            # bei unbekannter Laufdauer; kein neuer Startanker.
                            wp_compressor_history_valid = True
                        # Erst der frische Status bestätigt den übernommenen Lauf.
                        # Ein beim Neustart gestoppter Verdichter erzeugt keinen
                        # erfundenen neuen Stoppzeitpunkt.
                        wp_compressor_restored_start_ts = 0.0
                        wp_compressor_was_running = wp_compressor_running_now
                        wp_compressor_last_observation_ts = compressor_transition_ts
                        if (
                            wp_compressor_running_now
                            and heatpump_positive_signal_started_ts > 0.0
                            and wp_last_pv_boost_start_ts <= 0.0
                            and wp_compressor_last_start_ts > 0.0
                        ):
                            # Erst der physisch bestätigte Verdichterstart, nie
                            # das SG-/Boost-Kommando oder rund 150 W Pumpenvorlauf,
                            # eröffnet Mindestlaufzeit und geschützte Accountinglast.
                            wp_last_pv_boost_start_ts = wp_compressor_last_start_ts
                            if heatpump_positive_signal_demand_class == "pre_dump":
                                predump_heatpump_started_ts = wp_last_pv_boost_start_ts
                                predump_heatpump_hold_until = max(
                                    predump_heatpump_hold_until,
                                    wp_last_pv_boost_start_ts
                                    + (PREDUMP_HEATPUMP_MIN_RUNTIME_MIN * 60.0),
                                )

                    wq_aus = heatpump_live_float(wp_data, ('Sole_Aus', 'WQ_Austritt'), 10.0)
                    at = heatpump_live_float(wp_data, ('Aussentemp',), 20.0)
                    at_mittel = heatpump_live_float(wp_data, ('Aussentemp_Mittel',), at)
                    cooling_boost_allowed = idm_cooling_boost_allowed(wp_type, at_mittel, IDM_COOLING_BOOST_MIN_AT)
                    cooling_boost_mode = 1 if cooling_boost_allowed else 0

                    if first_run: first_run = False

                    # Prüfe vorab auf WW-Timer und WW-Sofort, damit der Sicherheitscheck WW nicht fälschlicherweise abwürgt
                    is_ww_timer_running = False
                    ww_timer_target_c = WW_ECO
                    if WW_TIMER_ENABLE:
                        cur_h = now.hour + (now.minute / 60.0)
                        if WW_VON <= WW_BIS:
                            ww_timer_window_active = WW_VON <= cur_h < WW_BIS
                        else:
                            ww_timer_window_active = cur_h >= WW_VON or cur_h < WW_BIS
                        is_ww_timer_running = ww_timer_window_active
                        ww_timer_target_c = WW_NORMAL if ww_timer_window_active else WW_ECO

                    man_flag = "/var/www/html/ramdisk/manual_ww_boost.flag"
                    if os.path.exists(man_flag) and (time.time() - os.path.getmtime(man_flag)) < (WW_SOFORT_DURATION * 60):
                        manual_ww_active = True
                        is_ww_timer_running = True

                    # Sicherheits-Check: Prüfen ob WP in einem fremden Boost-Modus ist
                    # (nicht für IDM, da diese ihre eigene Hysterese-Regelung hat)
                    # Wenn der WW_TIMER_ENABLE aktiv ist, wird WW absichtlich auf Mode=1 gehalten.
                    # Wenn HZ_Mode=1 aber HZ_Setpoint deutlich über 20°C: das ist die WP-eigene
                    # Zeitschaltuhr (Komfort) -- NICHT unser Boost! Soll still akzeptiert werden.
                    illegal_ww = wp_status.get('WW_Mode') == 1 and not is_ww_timer_running and not WW_TIMER_ENABLE
                    hz_set = wp_status.get('HZ_Setpoint', 0)
                    hz_mode_on = wp_status.get('HZ_Mode') == 1
                    # HZ ist nur "illegal" wenn wir selbst keinen Boost gesetzt haben UND
                    # der Setpoint nicht nach WP-internem Komfort-Timer aussieht (> 22°C)
                    hz_is_wp_own_schedule = hz_mode_on and hz_set > 22.0  # WP-eigener Komfort-Timer
                    illegal_hz = hz_mode_on and not hz_is_wp_own_schedule
                    # Stiebel (wp_type 4) meldet mit Heating/DHW nur die Aktivität des WPM,
                    # keinen von E3DC-Control geschriebenen Modus; einen Sollwert Heizen gibt
                    # es dort nicht (Ersatz 20 °C = Pausen-Sollwert). Eigenes Heizen der
                    # Anlage ist deshalb weder fremder Boost noch weiche Sollwertsperre.
                    # Den eigenen SG-Ready-Ausgang belegen allein dessen Rücklesewerte
                    # (ISG-Eingang 4002/5001 bzw. Shelly-Relais).
                    heatpump_status_is_activity_only = bool(wp_type == 4)

                    if wp_type not in (1, 5) and not heatpump_status_is_activity_only and wp_status.get('valid') and not boost_active and not os.path.exists(FLAG_FILE) and (illegal_ww or illegal_hz):
                        if hz_is_wp_own_schedule:
                            # WP laeuft nach eigener Zeitschaltuhr (Komfort) -- nur debug, nicht eingreifen
                            logger.debug(f"WP HZ Komfort-Timer aktiv (Setpoint={hz_set}C) -- WP-eigene Zeitschaltuhr, kein Eingriff.")
                        elif wp_status.get('HZ_Mode') == 1 and abs(hz_set - PAUSE_SETPOINT_C) < 1.0:
                            if PV_PAUSE_ENABLE == 1:
                                logger.info(
                                    "Erkenne aktive weiche Sollwertsperre (%.1f°C). Übernehme.",
                                    PAUSE_SETPOINT_C,
                                )
                                boost_active = True
                                pv_pause_active = True
                                if not pv_pause_start_time: pv_pause_start_time = time.time()
                        else:
                            # Gnadenfrist von 60s nach Befehlen, da WP Zeit braucht den Status zu aktualisieren
                            if (time.time() - last_wp_command_time) > 60:
                                # Nicht resetten wenn ein aktueller Boost-/Pause-Pfad aktiv ist.
                                boost_possible = bool(
                                    price_boost_active
                                    or bool((heatpump_pv_state.get("command") or {}).get("issued_ts")
                                            and not (heatpump_pv_state.get("command") or {}).get("withdrawal_confirmed"))
                                    or pre_pause_active
                                    or pv_pause_active
                                    or heatpump_positive_signal_window.get(
                                        "active"
                                    )
                                    is True
                                )

                                if not boost_possible:
                                    # Log-Throttling: Debug-Ausgabe max. 1x alle 30 Min (nicht bei jedem Zyklus)
                                    # WICHTIG: Der Reset SELBST (unten) ist NICHT von dieser Bedingung abhaengig!
                                    # Er laeuft bei jedem Zyklus, sobald wp_write_allowed=True gilt.
                                    # D.h. nach einem Crash wird der Boost spaetestens nach 65s zurueckgesetzt.
                                    if (time.time() - last_safety_check_time) > 1800:
                                        logger.info(f"Sicherheits-Reset: WP Boost (WW={wp_status.get('WW_Mode')}, HZ={wp_status.get('HZ_Mode')}, HZ-Set={hz_set}C) ohne SW-Anforderung - setze zurück.")
                                        last_safety_check_time = time.time()

                                    if wp_write_allowed:
                                        heatpump_positive_output_blocked_this_cycle = True
                                        heatpump_positive_output_block_reasons.append(
                                            "unowned_positive_output_reset"
                                        )
                                        reset_ok = True
                                        if illegal_hz:
                                            if not request_heatpump_channel(wp, "hz", 0, None, owner="unowned"):
                                                logger.warning(f"HZ-Reset fehlgeschlagen! WP läuft im Boost (HZ_Mode=1, Set={hz_set}C) ohne SW-Anforderung.")
                                                reset_ok = False
                                        if illegal_ww:
                                            if not request_heatpump_channel(wp, "ww", 0, CONF_WWW, owner="unowned"):
                                                logger.warning(f"WW-Reset fehlgeschlagen! WP läuft im Boost (WW_Mode=1) ohne SW-Anforderung.")
                                                reset_ok = False
                                        if reset_ok:
                                            logger.debug("WP Boost Reset erfolgreich.")
                                        last_wp_command_time = time.time()

                    # Stiebel mit Shelly-SG-Kontakt: Heiz-/WW-Aktivität des WPM ist kein
                    # Boost-Signal, deshalb greifen dort weder der Fremd-Boost- noch der
                    # externe Reset-Check. Ein hängendes Relais belegt allein dessen frischer
                    # Readback: Steht der SG-Kontakt laut Rücklesen auf Ein, ohne dass ein
                    # Besitzer aktiv ist (Preis, Pre-Dump, Pause, manueller Boost, frisches
                    # WW-Sofort, positives Signalfenster, geführte Freigabe), und kam seit
                    # 60 s kein Befehl, schaltet der Manager ausschließlich den SG-Kontakt aus
                    # (ein EVU-/Pause-Kontakt bleibt unberührt). Bei Automatik aus schreibt er
                    # nicht, er meldet nur (einmal je Episode). Hält ein Rücksetzen nicht (das
                    # Relais steht ohne eigenen Befehl wieder auf Ein), folgt nach dem zweiten
                    # erfolglosen Rücksetzen einer Episode keines mehr: Konflikt „fremder
                    # Schreiber am SG-Relais“ (zweimal nicht bestätigtes Ausschalten:
                    # Konflikt „reset_unconfirmed“). Die Episode endet mit einem eigenen Besitzer
                    # oder wenn das Relais aus gelesen wird (nach einem Rücksetzen erst, wenn
                    # es 5 min gehalten hat).
                    if heatpump_status_is_activity_only and isinstance(wp, ShellyHeatpump):
                        stiebel_shelly_now = time.time()
                        stiebel_shelly_readback_fresh = bool(
                            ShellyHeatpump._relay_configured(wp.sg_ip)
                            and 0.0 <= (stiebel_shelly_now - _safe_float(wp.last_live_sg_ts, 0.0)) <= 90.0
                        )
                        stiebel_shelly_sg_live_on = bool(
                            stiebel_shelly_readback_fresh and wp.last_live_sg_state is True
                        )
                        stiebel_shelly_sg_live_off = bool(
                            stiebel_shelly_readback_fresh and wp.last_live_sg_state is False
                        )
                        stiebel_shelly_manual_ww_fresh = False
                        try:
                            stiebel_shelly_manual_ww_fresh = (
                                os.path.exists("/var/www/html/ramdisk/manual_ww_boost.flag")
                                and (
                                    time.time()
                                    - os.path.getmtime("/var/www/html/ramdisk/manual_ww_boost.flag")
                                )
                                < (WW_SOFORT_DURATION * 60)
                            )
                        except Exception:
                            stiebel_shelly_manual_ww_fresh = False
                        stiebel_shelly_owner_active = bool(
                            boost_active
                            or price_boost_active
                            or pre_pause_active
                            or pv_pause_active
                            or predump_heatpump_hold_active
                            or os.path.exists(FLAG_FILE)
                            or stiebel_shelly_manual_ww_fresh
                            # Der gemeinsame Aus-Plan hält nur den eigenen Restlauf.
                            or (
                                (heatpump_user_stop.get("direct") or {}).get("active") is True
                                and (heatpump_user_stop.get("direct") or {}).get("owned") is True
                                and not (heatpump_user_stop.get("direct") or {}).get("confirmed")
                                and _safe_float((heatpump_user_stop.get("direct") or {}).get("remaining_s"), 0.0) > 0.0
                            )
                            or heatpump_positive_signal_window.get("active")
                            is True
                        )
                        stiebel_shelly_last_reset_ts = _safe_float(
                            stiebel_shelly_sg_guard.get("last_reset_ts"), 0.0
                        )
                        stiebel_shelly_episode_end = bool(
                            stiebel_shelly_owner_active
                            or (
                                stiebel_shelly_sg_live_off
                                and (
                                    stiebel_shelly_last_reset_ts <= 0.0
                                    or stiebel_shelly_now - stiebel_shelly_last_reset_ts >= 300.0
                                )
                            )
                        )
                        if stiebel_shelly_episode_end and (
                            stiebel_shelly_sg_guard.get("resets")
                            or stiebel_shelly_sg_guard.get("unconfirmed_resets")
                            or stiebel_shelly_sg_guard.get("conflict")
                        ):
                            stiebel_shelly_sg_guard = {
                                "resets": 0,
                                "failed_resets": 0,
                                "unconfirmed_resets": 0,
                                "last_reset_ts": 0.0,
                                "awaiting_hold": False,
                                "conflict": "",
                                "conflict_since_ts": 0.0,
                            }
                        if AUTO_MODE == 1 and stiebel_shelly_sg_guard.get("conflict") == "automatic_off_hanging":
                            # Automatik wieder an: Der Hinweis ist erledigt, der Wächter prüft neu.
                            stiebel_shelly_sg_guard["conflict"] = ""
                            stiebel_shelly_sg_guard["conflict_since_ts"] = 0.0
                        if stiebel_shelly_sg_live_on and stiebel_shelly_sg_guard.get("awaiting_hold"):
                            # Das Relais steht ohne eigenen Befehl wieder auf Ein: Das
                            # letzte Rücksetzen hat nicht gehalten.
                            stiebel_shelly_sg_guard["awaiting_hold"] = False
                            stiebel_shelly_sg_guard["failed_resets"] = (
                                int(stiebel_shelly_sg_guard.get("failed_resets") or 0) + 1
                            )
                        if (
                            stiebel_shelly_sg_live_on
                            and not stiebel_shelly_owner_active
                            and (stiebel_shelly_now - last_wp_command_time) > 60
                        ):
                            if AUTO_MODE != 1:
                                # Automatik aus: Deaktivierte Systeme werden beobachtet,
                                # nicht angesteuert. Nur Warnung und Diagnose.
                                if stiebel_shelly_sg_guard.get("conflict") != "automatic_off_hanging":
                                    stiebel_shelly_sg_guard["conflict"] = "automatic_off_hanging"
                                    stiebel_shelly_sg_guard["conflict_since_ts"] = stiebel_shelly_now
                                    logger.warning(
                                        "Stiebel mit Shelly-SG-Kontakt: Relais steht ohne aktiven "
                                        "Besitzer auf Ein; die Automatik ist aus, der Kontakt wird "
                                        "nicht geschaltet. Bitte das Relais prüfen."
                                    )
                            elif int(stiebel_shelly_sg_guard.get("failed_resets") or 0) >= 2:
                                if stiebel_shelly_sg_guard.get("conflict") != "foreign_writer":
                                    stiebel_shelly_sg_guard["conflict"] = "foreign_writer"
                                    stiebel_shelly_sg_guard["conflict_since_ts"] = stiebel_shelly_now
                                    logger.warning(
                                        "Stiebel mit Shelly-SG-Kontakt: fremder Schreiber am SG-Relais "
                                        "- das Relais steht nach zwei Rücksetzungen wieder auf Ein. "
                                        "Kein weiteres Rücksetzen; bitte Shelly-Einstellungen (etwa "
                                        "Auto-On) und andere Automationen prüfen."
                                    )
                            elif int(stiebel_shelly_sg_guard.get("unconfirmed_resets") or 0) >= 2:
                                pass
                            elif (
                                wp_write_allowed
                                and (stiebel_shelly_now - stiebel_shelly_sg_reset_attempt_ts) > 60
                            ):
                                stiebel_shelly_sg_reset_attempt_ts = stiebel_shelly_now
                                heatpump_positive_output_blocked_this_cycle = True
                                heatpump_positive_output_block_reasons.append(
                                    "stiebel_shelly_unowned_sg_reset"
                                )
                                logger.info(
                                    "Stiebel mit Shelly-SG-Kontakt: Relais steht laut Rücklesen ohne "
                                    "aktiven Besitzer auf Ein - schalte den SG-Kontakt aus."
                                )
                                if wp.release_sg_contact("unowned_sg_reset"):
                                    stiebel_shelly_sg_guard["resets"] = (
                                        int(stiebel_shelly_sg_guard.get("resets") or 0) + 1
                                    )
                                    stiebel_shelly_sg_guard["last_reset_ts"] = stiebel_shelly_now
                                    stiebel_shelly_sg_guard["awaiting_hold"] = True
                                    last_wp_command_time = time.time()
                                    wp_last_pv_boost_stop_ts = time.time()
                                    heatpump_positive_signal_started_ts = 0.0
                                    heatpump_positive_signal_demand_class = "none"
                                    heatpump_positive_signal_restored_unconfirmed = False
                                    heatpump_positive_signal_start_reservation_allowed = False
                                    heatpump_positive_signal_hold_guard = {}
                                else:
                                    # Ein nicht bestätigtes Ausschalten zählt als erfolgloses
                                    # Rücksetzen: nach dem zweiten keines mehr in dieser Episode.
                                    stiebel_shelly_sg_guard["unconfirmed_resets"] = (
                                        int(stiebel_shelly_sg_guard.get("unconfirmed_resets") or 0) + 1
                                    )
                                    if int(stiebel_shelly_sg_guard["unconfirmed_resets"]) >= 2:
                                        stiebel_shelly_sg_guard["conflict"] = "reset_unconfirmed"
                                        stiebel_shelly_sg_guard["conflict_since_ts"] = stiebel_shelly_now
                                        logger.warning(
                                            "Stiebel mit Shelly-SG-Kontakt: Ausschalten des SG-Kontakts "
                                            "zweimal nicht bestätigt; kein weiteres Rücksetzen, bis das "
                                            "Relais aus gelesen wird. Bitte den Shelly prüfen."
                                        )
                                    else:
                                        logger.warning(
                                            "Stiebel mit Shelly-SG-Kontakt: Ausschalten des SG-Kontakts "
                                            "nicht bestätigt; neuer Versuch frühestens in 60 s."
                                        )

                    # Externer Reset Check (Gilt nicht für IDM/Dimplex, da dort nur Freigaben vorgegeben werden).
                    # Bei Stiebel (ISG-Ausgang oder Shelly-SG-Kontakt) ist Heiz-/WW-Aktivität kein
                    # Boost-Signal: Ruht der WPM trotz SG-Freigabe, würde der Check nur die Merker
                    # löschen und den Ausgang stehen lassen (Relais bliebe an). Den ISG-Ausgang
                    # prüft der Treiber selbst über 4002/5001; ein hängendes Shelly-Relais setzt
                    # der Block davor anhand des Relais-Readbacks zurück. Das reguläre Ende der
                    # Freigabe regelt die zentrale Entscheidung über den Ausgang.
                    if wp_type not in (1, 5) and not stiebel_sg_output_active and not heatpump_status_is_activity_only and wp_status.get('valid') and boost_active and wp_status and (time.time() - last_wp_command_time) > 120:
                        if wp_status.get('WW_Mode') != 1 and wp_status.get('HZ_Mode') != 1:
                            if not is_ww_timer_running:
                                heatpump_positive_output_blocked_this_cycle = True
                                heatpump_positive_output_block_reasons.append(
                                    "external_positive_output_reset"
                                )
                                logger.info("Boost-Modus extern deaktiviert. Reset.")
                                boost_active = False
                                deficit_start_time = None
                                price_boost_active = False
                                pre_pause_active = False
                                pv_pause_active = False
                                heatpump_positive_signal_started_ts = 0.0
                                heatpump_positive_signal_demand_class = "none"
                                heatpump_positive_signal_restored_unconfirmed = False
                                heatpump_positive_signal_start_reservation_allowed = False
                                heatpump_positive_signal_hold_guard = {}

                    success = True
                else:
                    wp_error_msg = "Verbindung zur Wärmepumpe im Modbus-Netzwerk fehlgeschlagen."
                    logger.warning("Verbindung zur WP fehlgeschlagen")

            # 2. E3DC Daten holen
            e3dc = {}
            grid = 0
            bat = 0
            soc = 0
            wb_locked = False
            current_price = 99.9
            prices = []
            forecast = []
            price_start_hour = 0
            price_interval = 1.0
            e3dc_valid = False
            is_tiered_nt = False
            v2h_allowed = False
            v2h_reason = "V2H deaktiviert"

            # --- KI 3.0: Gehirn lesen (Storage Manager) ---
            # Primär: wb_pv_budget.json (wird alle 5s frisch geschrieben, inkl. tl_brake)
            # Fallback: storage_manager_state.json energy_score
            free_for_limbs_w = 0
            heat_policy_budget_w = 0
            must_consume_w = 0
            consumer_allocations = {}
            wallbox_phase_transition_active = False
            wallbox_phase_transition_reserved_w = 0
            wallbox_phase_transition_until_ts = 0.0
            heatpump_running_commitment_w = 0
            heatpump_pause_request = {}
            source_recovery_request_seen = False
            source_recovery_pause_requested = False
            source_recovery_pause_allowed = False
            source_recovery_pause_latched = False
            source_recovery_pause_blocks_boost = False
            source_recovery_heat_budget_override = False
            source_recovery_budget_ready = False
            source_recovery_release_reason = ""
            source_recovery_history_allowed = False
            source_recovery_history_reason = ""
            source_recovery_compressor_off_before_s = None
            source_recovery_planned_pause_s = 0.0
            heatpump_budget_w = None
            heatpump_accounting_budget_w = None
            central_heatpump_boost_permission_active = False
            storage_state_name = 'unknown'
            heatpump_start_rearm_request = {"active": False, "reason": "not_evaluated"}
            budget_is_fresh = False
            storage_budget_source_contract = {
                "schema_version": "storage_budget_fallback_contract_v1",
                "accepted": False,
                "source": "none",
                "evidence_status": "INVALID",
                "reason_code": "NO_FRESH_BUDGET_SOURCE",
            }
            storage_primary_budget_diagnostic = {
                "schema_version": "storage_primary_budget_cycle_diagnostic_v1",
                "status": "not_evaluated",
                "reason_code": "PRIMARY_BUDGET_NOT_EVALUATED",
                "exception_type": "",
            }
            storage_loaded_observed_revision = None
            storage_loaded_expected_revision = None
            try:
                wb_budget_path = "/var/www/html/ramdisk/wb_pv_budget.json"
                sm_path = "/var/www/html/ramdisk/storage_manager_state.json"
                wb_budget_data = {}
                sm_data = {}

                # wb_pv_budget.json: primäre Budget-Quelle (alle 5s aktualisiert)
                if os.path.exists(wb_budget_path):
                    _age = time.time() - os.path.getmtime(wb_budget_path)
                    try:
                        with open(
                            wb_budget_path,
                            'r',
                            encoding='utf-8',
                            errors='strict',
                        ) as f:
                            observed_wb_budget = json.load(f)
                        if isinstance(observed_wb_budget, dict):
                            wb_budget_data = observed_wb_budget
                            storage_loaded_observed_revision = (
                                wb_budget_data.get("budget_revision")
                            )
                            storage_loaded_expected_revision = (
                                storage_contract_revision_hash({
                                    key: value
                                    for key, value in wb_budget_data.items()
                                    if key != "budget_revision"
                                })
                            )
                    except Exception as exc:
                        wb_budget_data = {}
                        storage_primary_budget_diagnostic = {
                            "schema_version": "storage_primary_budget_cycle_diagnostic_v1",
                            "status": "read_error",
                            "reason_code": "PRIMARY_BUDGET_JSON_READ_FAILED",
                            "exception_type": type(exc).__name__,
                        }
                    storage_budget_source_contract, primary_projection = select_storage_primary_budget(
                        wb_budget_data,
                        now_ts=time.time(),
                        file_age_s=_age,
                    )
                    storage_primary_budget_diagnostic = {
                        "schema_version": "storage_primary_budget_cycle_diagnostic_v1",
                        "status": (
                            "valid"
                            if primary_projection is not None
                            else "rejected"
                        ),
                        "reason_code": str(
                            storage_budget_source_contract.get("reason_code")
                            or "PRIMARY_BUDGET_REASON_MISSING"
                        ),
                        "exception_type": "",
                        "evidence_status": storage_budget_source_contract.get(
                            "evidence_status"
                        ),
                        "revision_status": storage_budget_source_contract.get(
                            "revision_status"
                        ),
                        "timestamp_s": storage_budget_source_contract.get(
                            "timestamp_s"
                        ),
                    }
                    primary_provenance_diagnostic = (
                        storage_budget_source_contract.get(
                            "producer_provenance"
                        )
                        if isinstance(
                            storage_budget_source_contract.get(
                                "producer_provenance"
                            ),
                            dict,
                        )
                        else {}
                    )
                    for diagnostic_key in (
                        "observed_budget_revision",
                        "expected_budget_revision",
                        "budget_timestamp_s",
                    ):
                        if diagnostic_key in primary_provenance_diagnostic:
                            storage_primary_budget_diagnostic[
                                diagnostic_key
                            ] = primary_provenance_diagnostic[diagnostic_key]
                    storage_primary_budget_diagnostic[
                        "loaded_observed_budget_revision"
                    ] = storage_loaded_observed_revision
                    storage_primary_budget_diagnostic[
                        "loaded_expected_budget_revision"
                    ] = storage_loaded_expected_revision
                    if primary_projection is not None:
                        free_for_limbs_w = primary_projection["free_for_limbs_w"]
                        must_consume_w = primary_projection["must_consume_w"]
                        consumer_allocations = primary_projection["consumer_allocations"]
                        heatpump_budget_w = primary_projection["heatpump_budget_w"]
                        heat_policy_budget_w = max(
                            0,
                            _safe_int(heatpump_budget_w, 0),
                        )
                        heatpump_accounting_budget_w = primary_projection[
                            "heatpump_accounting_budget_w"
                        ]
                        central_heatpump_boost_permission_active = bool(
                            primary_projection.get(
                                "heatpump_boost_permission_active"
                            )
                        )
                        wallbox_phase_transition_active = primary_projection[
                            "wallbox_phase_transition_active"
                        ]
                        wallbox_phase_transition_reserved_w = primary_projection[
                            "wallbox_phase_transition_reserved_w"
                        ]
                        wallbox_phase_transition_until_ts = primary_projection[
                            "wallbox_phase_transition_until_ts"
                        ]
                        heatpump_running_commitment_w = primary_projection[
                            "heatpump_running_commitment_w"
                        ]
                        heatpump_pause_request = primary_projection["heatpump_pause_request"]
                        storage_state_name = primary_projection["storage_state_name"]
                        budget_is_fresh = True

                # Fallback: storage_manager_state.json (wird seltener geschrieben)
                # Ein frisches 0W-Budget ist ein echtes Stop-Signal und darf
                # nicht durch ältere storage_manager_state-Werte überschrieben werden.
                if (not budget_is_fresh) and os.path.exists(sm_path):
                    with open(
                        sm_path,
                        'r',
                        encoding='utf-8',
                        errors='strict',
                    ) as f:
                        sm_data = json.load(f)
                    storage_budget_source_contract, fallback_projection = select_storage_budget_fallback(
                        sm_data,
                        primary_payload=wb_budget_data,
                        previous_guard=storage_budget_fallback_replay_guard,
                        now_ts=time.time(),
                    )
                    if fallback_projection is not None:
                        free_for_limbs_w = fallback_projection["free_for_limbs_w"]
                        must_consume_w = fallback_projection["must_consume_w"]
                        consumer_allocations = fallback_projection["consumer_allocations"]
                        heatpump_budget_w = fallback_projection["heatpump_budget_w"]
                        heat_policy_budget_w = max(
                            0,
                            _safe_int(heatpump_budget_w, 0),
                        )
                        heatpump_accounting_budget_w = fallback_projection.get(
                            "heatpump_accounting_budget_w"
                        )
                        wallbox_phase_transition_active = fallback_projection[
                            "wallbox_phase_transition_active"
                        ]
                        wallbox_phase_transition_reserved_w = fallback_projection[
                            "wallbox_phase_transition_reserved_w"
                        ]
                        wallbox_phase_transition_until_ts = fallback_projection[
                            "wallbox_phase_transition_until_ts"
                        ]
                        heatpump_running_commitment_w = fallback_projection[
                            "heatpump_running_commitment_w"
                        ]
                        heatpump_pause_request = fallback_projection["heatpump_pause_request"]
                        storage_state_name = fallback_projection["storage_state_name"]
                        storage_budget_fallback_replay_guard = dict(
                            storage_budget_source_contract.get("replay_guard") or {}
                        )

                if isinstance(heatpump_pause_request, dict):
                    expires_ts = _safe_float(heatpump_pause_request.get("expires_ts", 0), 0.0)
                    source_recovery_request_seen = bool(
                        heatpump_pause_request.get("owner") == "source_recovery_heatpump"
                    )
                    source_recovery_pause_requested = bool(
                        heatpump_pause_request.get("active")
                        and heatpump_pause_request.get("owner") == "source_recovery_heatpump"
                        and expires_ts >= (time.time() - 5)
                    )

            except Exception as exc:
                storage_primary_budget_diagnostic = {
                    "schema_version": "storage_primary_budget_cycle_diagnostic_v1",
                    "status": "evaluation_error",
                    "reason_code": "PRIMARY_BUDGET_EVALUATION_FAILED",
                    "exception_type": type(exc).__name__,
                }

            legacy_heat_automation_owner = (
                build_legacy_heat_automation_owner_contract(
                    runtime_enabled=heat_policy_runtime_enabled,
                    auto_mode=AUTO_MODE == 1,
                    actuator_write_allowed=bool(wp_write_allowed),
                    storage_budget_contract=storage_budget_source_contract,
                    now_ts=time.time(),
                )
            )
            ww_timer_automation_owner = (
                build_legacy_heat_automation_owner_contract(
                    runtime_enabled=False,
                    auto_mode=AUTO_MODE == 1,
                    actuator_write_allowed=bool(wp_write_allowed),
                    storage_budget_contract=storage_budget_source_contract,
                    now_ts=time.time(),
                )
            )
            heat_runtime_actuation = heat_runtime_actuation_contract(
                heat_policy_runtime_enabled,
                validated_intent=heat_intent_export,
                runtime_validation=heat_intent_runtime_validation,
                policy_owner=None,
                legacy_owner_contract=legacy_heat_automation_owner,
                now_ts=time.time(),
            )
            automatic_heat_actuation_allowed = (
                automatic_heat_policy_actuation_allowed(
                    heat_policy_runtime_enabled,
                    heat_runtime_actuation,
                )
            )

            try:
                e3dc = read_e3dc_live_for_energy_manager(
                    timeout=10, include_heat_forecast=(
                        current_config.get('heat_tariff_shift_mode', 'off') in ('shadow', 'active')
                        or heat_price_boost_candidate_requested))
                grid = e3dc.get('grid')
                if grid is None: grid = 0
                bat = e3dc.get('bat')
                if bat is None: bat = 0
                # Die neue Startsperre verwendet die Rohgültigkeit, keinen Ersatzwert.
                heatpump_soc_value = heatpump_valid_soc(e3dc.get('soc'))
                soc = e3dc.get('soc')
                if soc is None: soc = 0
                wb_locked_live = e3dc.get('wb_locked', False)
                current_price = e3dc.get('price_ct')

                if current_price is None or current_price == 99.9:
                    v4_opt_score, v4_billing_price = get_v4_eco_score()
                    if v4_billing_price is not None:
                        current_price = v4_billing_price
                    else:
                        current_price = 99.9  # Fallback

                prices = e3dc.get('prices', [])
                forecast = e3dc.get('forecast', [])
                e3dc_valid = True

                # Notstrom / Inselbetrieb Überwachung
                notstrom_status_live = e3dc.get('notstrom_status', 0)
                if notstrom_status_live != last_notstrom_status:
                    if notstrom_status_live in [1, 4]:
                        n_mode = "Inselbetrieb" if notstrom_status_live == 4 else "Notstrom"
                        actions = json.dumps([
                            {"action": "emergency_stop", "title": "Großverbraucher ABSCHALTEN"}
                        ])
                        send_webpush('push_notify_notstrom', f'⚠️ ACHTUNG: {n_mode}!', f'Das System läuft aktuell im {n_mode} Modus! Netzstrom-Ausfall erkannt.', actions=actions)
                    elif last_notstrom_status in [1, 4] and notstrom_status_live == 0:
                        send_webpush('push_notify_notstrom', '✅ Netz ist zurück', 'Der E3DC Notstrom / Inselbetrieb wurde beendet. Das Stromnetz ist verfügbar.')
                    last_notstrom_status = notstrom_status_live

            except Exception as e:
                if AUTO_MODE == 1 or os.path.exists(FLAG_FILE) or has_shelly_heatpump or stiebel_sg_output_active:
                    now_err = time.time()
                    if now_err - last_e3dc_error_log_time >= 60:
                        logger.error(f"Fehler bei E3DC Abfrage: {e}")
                        last_e3dc_error_log_time = now_err
            e3dc_live_gap = e3dc_live_gap_update(
                e3dc_live_gap, valid=bool(e3dc_valid), clock_sample=control_time.sample())

            # --- Fahrzeug & SoC Management (Dual Wallbox Support) ---
            wb1_session_kwh = e3dc.get('wb_session_kwh')
            wb2_session_kwh = e3dc.get('wb2_session_kwh')
            wb1_locked = bool(e3dc.get('wb_locked', False))
            wb2_locked = bool(e3dc.get('wb2_locked', False))

            # Bei nativer E3DC-Wallbox stammen Session und Steckstatus aus dem
            # exklusiven RSCP-Vertrag des Wallbox-Managers. Die alten
            # Mischpfade bleiben nur als source=rscp-Lesefallback erhalten.
            wb_native_type = get_cfg_value(current_config, 'wb_native_type', '').strip().lower()
            wb_native_enable = str(get_cfg_value(current_config, 'wb_native_enable', '0')).strip().lower()
            if wb_native_enable in ('1', 'true') and wb_native_type in ('e3dc', 'native'):
                for wb_live_session_path in (
                    '/var/www/html/ramdisk/wb_native_rscp_session.json',
                    '/var/www/html/ramdisk/wb_live_session.json',
                    '/var/www/html/logs/wb_live_session.json',
                ):
                    try:
                        if (
                            not os.path.exists(wb_live_session_path)
                            or (time.time() - os.path.getmtime(wb_live_session_path)) >= 30
                        ):
                            continue
                        with open(wb_live_session_path, 'r') as f:
                            _wls = json.load(f)
                        if _wls.get('source') != 'rscp':
                            continue
                        _rscp_kwh = _wls.get('session_kwh')
                        if _rscp_kwh is not None and _rscp_kwh >= 0:
                            wb1_session_kwh = _rscp_kwh
                        # Tri-State strikt erhalten: None ist keine bestätigte
                        # Trennung und darf die aktuelle Wahrheit nicht in
                        # bool(None)=False umwandeln.
                        _rscp_connected = _wls.get('car_connected')
                        if type(_rscp_connected) is bool:
                            wb1_locked = _rscp_connected
                        break
                    except Exception:
                        continue  # Nächster Read-Fallback, danach C++-Wert

            wb1_car_id = get_cfg_value(current_config, 'wb1_car_id', 'car1')
            wb2_car_id = get_cfg_value(current_config, 'wb2_car_id', '')

            all_vehicles = []
            try:
                if os.path.exists(VEHICLES_JSON_FILE):
                    with open(VEHICLES_JSON_FILE, "r") as f:
                        v_data = json.load(f)
                        all_vehicles = v_data.get('vehicles', [])
            except: pass

            _cloud_interval_bound = 'bluelink_interval' in current_config
            _cloud_interval_raw = current_config.get('bluelink_interval', 15)
            if (not _cloud_interval_bound
                and isinstance(current_config.get('config'), dict)
                and 'bluelink_interval' in current_config['config']):
                _cloud_interval_raw = current_config['config']['bluelink_interval']
                _cloud_interval_bound = True
            if not _cloud_interval_bound and os.path.isfile(LEGACY_CONFIG_PATH):
                try:
                    with open(
                        LEGACY_CONFIG_PATH,
                        'r',
                        encoding='utf-8',
                        errors='ignore',
                    ) as _legacy_config:
                        for _legacy_line in _legacy_config:
                            if '=' not in _legacy_line or _legacy_line.lstrip().startswith('#'):
                                continue
                            _legacy_key, _legacy_value = _legacy_line.split('=', 1)
                            if _legacy_key.strip().lower() == 'bluelink_interval':
                                _cloud_interval_raw = _legacy_value.strip()
                                break
                except OSError:
                    pass
            _soc_age_config = dict(current_config)
            _soc_age_config['bluelink_interval'] = _cloud_interval_raw
            cloud_soc_freshness_s = vehicle_soc_max_age_s(
                'bluelink',
                _soc_age_config,
            )

            def soc_timestamp(value):
                if value in (None, ''):
                    return 0.0
                if isinstance(value, bool):
                    return 0.0
                try:
                    parsed = float(value)
                    if parsed > 100000000000.0:
                        parsed /= 1000.0
                    return parsed if math.isfinite(parsed) and parsed > 0.0 else 0.0
                except (TypeError, ValueError):
                    try:
                        return datetime.fromisoformat(
                            str(value).replace('Z', '+00:00')
                        ).timestamp()
                    except (TypeError, ValueError):
                        return 0.0

            def soc_source_uses_openwb_pro_anchor(source):
                contract = vehicle_soc_source_contract(source)
                return bool(
                    contract
                    and contract['base_source'] in (
                        'openwb_pro_raw', 'openwb_pro_estimated',
                    )
                )

            def soc_source_is_cloud(source):
                contract = vehicle_soc_source_contract(source)
                return bool(contract and contract['kind'] == 'cloud')

            def soc_source_is_untrusted(source):
                return vehicle_soc_source_contract(source) is None

            def soc_source_is_mqtt(source):
                contract = vehicle_soc_source_contract(source)
                return bool(contract and contract['base_source'] in ('mqtt', 'openwb_mqtt'))

            def soc_contract_flag_active(value):
                if value is True:
                    return True
                if isinstance(value, bool) or value is None:
                    return False
                if isinstance(value, (int, float)):
                    numeric = float(value)
                    return math.isfinite(numeric) and numeric == 1.0
                return str(value).strip().lower() in (
                    '1', 'true', 'yes', 'ja', 'on', 'active',
                    'stale', 'expired', 'invalid', 'degraded',
                )

            def soc_percent_value(value):
                if isinstance(value, bool) or value in (None, ''):
                    return None
                try:
                    normalized = float(value)
                except (TypeError, ValueError):
                    return None
                if (
                    not math.isfinite(normalized)
                    or normalized < 0.0
                    or normalized > 100.0
                ):
                    return None
                return normalized

            def soc_record_source_ts(record):
                item = record if isinstance(record, dict) else {}
                source = str(
                    item.get('soc_source', item.get('source', ''))
                ).strip().lower()
                if soc_source_is_untrusted(source):
                    return 0.0
                if 'soc_source_ts' in item:
                    source_ts = soc_timestamp(item.get('soc_source_ts'))
                    if source_ts > 0.0:
                        return source_ts
                    raw_ts = soc_timestamp(item.get('raw_soc_ts'))
                    return raw_ts if raw_ts > 0.0 else 0.0
                raw_ts = soc_timestamp(item.get('raw_soc_ts'))
                if raw_ts > 0.0:
                    return raw_ts
                # Ausschließlich bekannte manuelle Nutzeraktionen dürfen den
                # historischen Aktionszeitpunkt aus ``ts`` übernehmen. Ein
                # Maschinen-Heartbeat ist kein SoC-Quellanker.
                if source in CONFIRMED_MANUAL_SOC_SOURCES:
                    return soc_timestamp(item.get('ts'))
                return 0.0

            def soc_source_rule_confirmed(
                source,
                rule_confirmed=None,
                source_ts=None,
                now_ts=None,
                derived_context=False,
                record=None,
            ):
                contract = vehicle_soc_source_contract(source)
                if contract is None:
                    return False
                exact_true = rule_confirmed is True
                explicit = None if rule_confirmed is None else exact_true
                if explicit is False:
                    return False
                manual_direct = bool(
                    not contract['derived']
                    and contract['base_source'] in CONFIRMED_MANUAL_SOC_SOURCES
                )
                # Jede Maschinenquelle bleibt auch in einer abgeleiteten
                # Session nur mit dem exakt typisierten Producer-Vertrag
                # regelwirksam. ``"true"``, ``1`` oder ein fehlendes Feld
                # dürfen dabei nie nachträglich aufgewertet werden.
                if not manual_direct and not exact_true:
                    return False
                anchor_ts = soc_timestamp(source_ts)
                now_value = time.time() if now_ts is None else float(now_ts)
                # Kanonische Altersregel: sitzungsgebundene Cloud-Fortschreibung
                # nach laufender Trackerbestätigung, sonst Vertrag der Quelle.
                return bool(
                    anchor_ts > 0.0
                    and anchor_ts <= now_value + 300.0
                    and vehicle_soc_rule_age_valid(
                        record if isinstance(record, dict) else {},
                        source,
                        anchor_ts,
                        now=now_value,
                        config=_soc_age_config,
                    )
                )

            def soc_record_rule_contract(record, source):
                item = record if isinstance(record, dict) else {}
                source_text = str(source or '').strip().lower()
                return bool(
                    item.get('soc_rule_confirmed') is True
                    or (
                        source_text in CONFIRMED_MANUAL_SOC_SOURCES
                        and 'soc_rule_confirmed' not in item
                    )
                )

            def soc_record_vetoed(record):
                item = record if isinstance(record, dict) else {}
                if any(
                    soc_contract_flag_active(item.get(key))
                    for key in (
                        'soc_stale', 'car_soc_stale', 'stale',
                        'estimate_expired', 'soc_expired', 'car_soc_expired',
                        'expired', 'soc_profile_binding_invalid',
                        'car_soc_profile_binding_invalid',
                        'profile_binding_invalid', 'driver_status_stale',
                        'driver_status_degraded',
                    )
                ):
                    return True

                def field_true(value):
                    if value is True:
                        return True
                    if isinstance(value, bool) or value is None:
                        return False
                    if isinstance(value, (int, float)):
                        numeric = float(value)
                        return math.isfinite(numeric) and numeric == 1.0
                    return str(value).strip().lower() in (
                        '1', 'true', 'yes', 'ja', 'on',
                    )

                return any(
                    key in item and not field_true(item.get(key))
                    for key in (
                        'driver_status_valid', 'soc_profile_bound',
                        'car_soc_profile_bound', 'plug_state', 'plugged',
                        'is_plugged_in',
                    )
                )

            def soc_record_binding_valid(
                record,
                wb_idx=None,
                car_id='',
                require_plugged=False,
                expected_vehicle=None,
                allow_legacy_missing_slot=False,
            ):
                item = record if isinstance(record, dict) else {}
                if not item:
                    return False
                if require_plugged:
                    plugged = (
                        item.get('is_plugged_in')
                        if 'is_plugged_in' in item
                        else item.get('plugged')
                    )
                    if plugged is not True:
                        return False
                if wb_idx is not None:
                    slot_key = (
                        'wb_slot' if 'wb_slot' in item
                        else 'wb' if 'wb' in item
                        else ''
                    )
                    if not slot_key or item.get(slot_key) in (None, ''):
                        if not allow_legacy_missing_slot:
                            return False
                    else:
                        raw_slot = item.get(slot_key)
                        if isinstance(raw_slot, bool):
                            return False
                        try:
                            slot = int(raw_slot)
                            if slot <= 0:
                                if not (allow_legacy_missing_slot and slot == 0):
                                    return False
                            elif slot != int(wb_idx):
                                return False
                        except (TypeError, ValueError):
                            return False

                def compact(value):
                    return ''.join(
                        char for char in str(value or '').strip().lower()
                        if char.isalnum()
                    )

                expected_aliases = {compact(car_id)} if compact(car_id) else set()
                if isinstance(expected_vehicle, dict):
                    expected_aliases.update(
                        compact(expected_vehicle.get(key))
                        for key in (
                            'id', 'profile_id', 'car_id', 'vehicle_id',
                            'cloud_vehicle_id', 'rfid_tag',
                        )
                        if compact(expected_vehicle.get(key))
                    )
                if expected_aliases:
                    record_aliases = {
                        compact(item.get(key))
                        for key in (
                            'id', 'profile_id', 'car_id', 'vehicle_id',
                            'cloud_vehicle_id', 'rfid_tag',
                        )
                        if compact(item.get(key))
                    }
                    if not record_aliases.intersection(expected_aliases):
                        return False
                return True

            def soc_session_anchor(
                record,
                wb_idx=None,
                car_id='',
                allow_legacy_missing_slot=False,
            ):
                item = record if isinstance(record, dict) else {}
                source = item.get('soc_source', '')
                start_soc = soc_percent_value(item.get('start_soc'))
                source_ts = soc_timestamp(item.get('soc_source_ts'))
                if source_ts <= 0.0:
                    source_ts = soc_timestamp(
                        item.get('last_manual_ts')
                        if item.get('is_manual')
                        else item.get('last_car_ts')
                    )
                if (
                    start_soc is None
                    or soc_record_vetoed(item)
                    or not soc_record_binding_valid(
                        item,
                        wb_idx,
                        car_id,
                        require_plugged=False,
                        allow_legacy_missing_slot=allow_legacy_missing_slot,
                    )
                    or not soc_record_rule_contract(item, source)
                    or not soc_source_rule_confirmed(
                        source,
                        item.get('soc_rule_confirmed'),
                        source_ts,
                        derived_context=True,
                        record=item,
                    )
                ):
                    return None
                return start_soc, source_ts

            def configured_vehicle_binding_unique(wb_idx, car_id):
                def compact(value):
                    return ''.join(
                        char for char in str(value or '').strip().lower()
                        if char.isalnum()
                    )

                selected = compact(car_id)
                if not selected:
                    return False
                assignments = [compact(wb1_car_id), compact(wb2_car_id)]
                try:
                    current = assignments[int(wb_idx) - 1]
                except (IndexError, TypeError, ValueError):
                    return False
                return current == selected and assignments.count(selected) == 1

            def process_car_session(wb_idx, car_id, session_kwh, is_locked, wb_power_w):
                session_files = car_session_paths(wb_idx)
                session_file = session_files["live"]
                session_checkpoint_file = session_files["checkpoint"]

                manual_soc_file = f"/var/www/html/ramdisk/manual_soc_wb{wb_idx}.json"
                if wb_idx == 1 and not os.path.exists(manual_soc_file): manual_soc_file = "/var/www/html/tmp/manual_soc.json"

                # Temporäre RSCP Kollisionen beim Regeln können kurzzeitig is_locked=False erzeugen!
                # Daher löschen wir die Session-/Fahrzeugdaten NICHT mehr blindlings weg ("Auto bleibt gesetzt").
                # Wenn das Auto wirklich abgesteckt wurde, fällt session_kwh beim nächsten Anstecken auf 0,
                # was unsere Logik weiter unten ohnehin als neue Session erkennt.
                # Der persistente Checkpoint behält dabei konservativ die letzte bestätigte
                # verbundene Session. Nach diesem Rücksprung gibt es weder Disconnect-Kante
                # noch Idle-Heartbeat; so wird ein einzelner RSCP-Glitch nicht zum Crash-Stand.
                if not is_locked:
                    return None

                if not car_id or car_id == '': return None

                target_v = next((v for v in all_vehicles if v.get('id') == car_id), None)
                if not target_v and car_id == 'car1':
                    target_v = _single_vehicle_fallback(all_vehicles)
                soc_raw = target_v.get('soc') if target_v else None
                car_soc = soc_percent_value(soc_raw)
                if not target_v:
                    car_soc = None
                car_ts = soc_timestamp(
                    target_v.get('soc_source_ts')
                    if isinstance(target_v, dict) else None
                )
                car_soc_confirmed = bool(
                    target_v
                    and car_soc is not None
                    and target_v.get('soc_rule_confirmed') is True
                    and 'soc_source_ts' in target_v
                    and not soc_record_vetoed(target_v)
                    and soc_record_binding_valid(
                        target_v,
                        wb_idx,
                        car_id,
                        require_plugged=True,
                        expected_vehicle=target_v,
                        allow_legacy_missing_slot=(
                            configured_vehicle_binding_unique(wb_idx, car_id)
                        ),
                    )
                    and soc_source_rule_confirmed(
                        target_v.get('soc_source', target_v.get('source', '')),
                        target_v.get('soc_rule_confirmed'),
                        car_ts,
                        record=target_v,
                    )
                )
                if not car_soc_confirmed:
                    car_soc = None


                manual_data = None
                if os.path.exists(manual_soc_file):
                    try:
                        with open(manual_soc_file, "r") as f: manual_data = json.load(f)
                    except: pass
                manual_source = str(
                    (manual_data or {}).get('source', '')
                ).strip()
                manual_user_source = (
                    manual_source.lower() in CONFIRMED_MANUAL_SOC_SOURCES
                )
                manual_soc_raw = (manual_data or {}).get('soc')
                manual_soc = soc_percent_value(manual_soc_raw)
                manual_source_ts = soc_record_source_ts(manual_data)
                manual_soc_confirmed = bool(
                    manual_data
                    and manual_soc is not None
                    and soc_record_rule_contract(manual_data, manual_source)
                    and not soc_record_vetoed(manual_data)
                    and soc_record_binding_valid(
                        manual_data,
                        wb_idx,
                        car_id,
                        require_plugged=True,
                        expected_vehicle=target_v,
                        # manual_soc_wbX.json ist über den Dateipfad bereits
                        # eindeutig an diese Wallbox gebunden.
                        allow_legacy_missing_slot=True,
                    )
                    and soc_source_rule_confirmed(
                        manual_source,
                        manual_data.get('soc_rule_confirmed'),
                        manual_source_ts,
                        record=manual_data,
                    )
                )

                sess, _session_source = load_car_session_state(wb_idx, session_files)
                if manual_data and not manual_soc_confirmed and sess.get('is_manual'):
                    discard_invalid_car_session_state(
                        session_files,
                        wb_idx=wb_idx,
                        checkpoint_runtime=(
                            car_session_checkpoint_runtime.setdefault(
                                int(wb_idx),
                                {},
                            )
                        ),
                        latest_sessions=latest_car_sessions,
                    )
                    sess = {}
                    if not car_soc_confirmed:
                        return None

                if sess:
                    stored_anchor = soc_session_anchor(
                        sess,
                        wb_idx=wb_idx,
                        car_id=car_id,
                        # Sessiondateien sind per WB getrennt. Ein vorhandenes
                        # Feld muss dennoch exakt passen.
                        allow_legacy_missing_slot=True,
                    )
                    if stored_anchor is not None:
                        sess['start_soc'], sess['soc_source_ts'] = stored_anchor
                        sess['soc_rule_confirmed'] = True
                    else:
                        sess = {}

                try:
                    session_kwh = round(float(session_kwh), 2)
                except (ValueError, TypeError):
                    session_kwh = None

                # RSCP Glitch Protection: Wenn der session_kwh Wert plötzlich auf 0 fällt (während das Auto noch angesteckt ist),
                # ist das ein Polling-Glitch des C++ Kerns aufgrund von RSCP-Kollisionen.
                # Wir stellen den alten Wert aus der Session wieder her.
                if session_kwh in [0, 0.0, None] and sess.get('start_kwh', 0) > 0:
                    session_kwh = sess.get('last_valid_session_kwh', sess.get('start_kwh', 0))
                else:
                    sess['last_valid_session_kwh'] = session_kwh

                manual_ts = manual_source_ts if manual_soc_confirmed else 0
                if manual_ts > sess.get('last_manual_ts', 0):
                    sess = {
                        'wb': wb_idx,
                        'car_id': car_id,
                        'start_soc': manual_soc,
                        'start_kwh': session_kwh or 0,
                        'last_car_ts': car_ts,
                        'last_manual_ts': manual_ts,
                        'car_name': manual_data.get('name', ''),
                        'car_capacity': manual_data.get('capacity', 0.0),
                        'is_manual': True,
                        'soc_source': manual_source,
                        'soc_source_ts': manual_source_ts,
                        'soc_rule_confirmed': True,
                        'last_valid_session_kwh': session_kwh or 0
                    }
                elif not sess or sess.get('start_kwh', -1) > (session_kwh or 0) or (car_ts > sess.get('last_car_ts', 0) and not sess.get('is_manual')):
                    if car_soc is None:
                        return None
                    # Neuer Cloud-Sync erkannt: SoC und kwh-Zähler synchronisieren, um Sprünge zu vermeiden
                    # Wir behalten die Session bei, setzen aber den Nullpunkt neu auf den Cloud-Wert
                    sess['start_soc'] = car_soc or 0
                    sess['start_kwh'] = session_kwh or 0
                    sess['last_car_ts'] = car_ts
                    sess['is_manual'] = False
                    sess['soc_source'] = (target_v or {}).get(
                        'soc_source',
                        (target_v or {}).get('source', ''),
                    )
                    sess['soc_source_ts'] = car_ts
                    sess['soc_rule_confirmed'] = True
                    sess['last_valid_session_kwh'] = session_kwh or 0

                added_kwh = max(0, (session_kwh or 0) - sess.get('start_kwh', 0))
                net_added_kwh = added_kwh * 0.92

                if net_added_kwh > 0.02:
                    raw_session_source = str(sess.get('soc_source', '')).strip().lower()
                    if not raw_session_source.startswith('wallbox_estimated_from_'):
                        raw_contract = vehicle_soc_source_contract(raw_session_source)
                        if raw_contract is not None:
                            sess['soc_source'] = (
                                'wallbox_estimated_from_' + raw_contract['base_source']
                            )

                conf_cap = get_cfg_value(current_config, f'wb{wb_idx}_capacity', CAR_CAPACITY)
                if sess.get('car_capacity', 0) > 0: cap = sess['car_capacity']
                elif target_v and target_v.get('capacity'): cap = float(target_v['capacity'])
                else: cap = float(conf_cap)
                if cap <= 0: cap = 72.0

                virtual_soc = sess.get('start_soc', 0) + ((net_added_kwh / cap) * 100.0)
                current_soc = min(100.0, virtual_soc)
                if car_soc is not None and current_soc < car_soc and not sess.get('is_manual'): current_soc = car_soc

                sess['current_virtual_soc'] = round(current_soc, 2)
                sess['wb'] = wb_idx
                sess['car_id'] = car_id
                sess['car_capacity'] = cap
                session_source_ts = soc_timestamp(sess.get('soc_source_ts'))
                if session_source_ts <= 0.0:
                    session_source_ts = soc_timestamp(
                        sess.get('last_manual_ts')
                        if sess.get('is_manual')
                        else sess.get('last_car_ts')
                    )
                sess['soc_source_ts'] = session_source_ts or None
                # Beruht diese Session auf genau dem aktuell bestätigten Anker der
                # Tracker-Fortschreibung, gilt deren Sitzungsvertrag auch hier.
                for key in SESSION_ESTIMATE_KEYS:
                    sess.pop(key, None)
                if (
                    sess.get('is_manual')
                    and manual_soc_confirmed
                    and isinstance(manual_data, dict)
                    and session_source_ts > 0.0
                    and abs(session_source_ts - manual_source_ts) <= 1.0
                ):
                    for key in SESSION_ESTIMATE_KEYS:
                        if key in manual_data:
                            sess[key] = manual_data[key]
                    if 'soc_session_contract' in sess and manual_source.startswith('wallbox_estimated_from_'):
                        # Dieselbe Fortschreibung: Quelle folgt dem Tracker, auch
                        # wenn seit dem Anker noch keine Energie geflossen ist.
                        sess['soc_source'] = manual_source
                sess['soc_rule_confirmed'] = soc_source_rule_confirmed(
                    sess.get('soc_source', ''),
                    sess.get('soc_rule_confirmed'),
                    session_source_ts,
                    derived_context=True,
                    record=sess,
                )
                session_age_contract = vehicle_soc_age_contract(
                    sess.get('soc_source', ''),
                    _soc_age_config,
                )
                if session_age_contract is None:
                    return None
                sess['soc_age_contract'] = session_age_contract['schema_version']
                sess['soc_age_contract_source'] = session_age_contract['source']
                sess['soc_max_age_s'] = session_age_contract['max_age_s']
                sess['ts'] = time.time()

                target_soc = float(get_cfg_value(current_config, f'wb{wb_idx}_target_soc', CAR_TARGET_SOC))
                if target_v and target_v.get('target_soc'):
                    car_limit = float(target_v['target_soc'])
                    if car_limit > 0: target_soc = min(target_soc, car_limit)
                sess['target_soc'] = target_soc
                # Unbekannte Wallboxleistung (kein gültiger Messbeleg) ändert den
                # bisherigen Ladezustand der Sitzung nicht und ist keine 0 W.
                if wb_power_w is not None:
                    sess['charging'] = bool(wb_power_w > 500)

                if wb_power_w is not None and wb_power_w > 500:
                    needed_kwh = max(0, (target_soc - current_soc) * cap / 100.0)
                    kw = wb_power_w / 1000.0
                    sess['time_to_target_mins'] = int((needed_kwh / kw) * 60) if kw > 0.5 else None
                else:
                    sess['time_to_target_mins'] = None

                write_json_atomic_tolerant(session_file, sess)
                persist_car_session_checkpoint(
                    session_checkpoint_file,
                    sess,
                    car_session_checkpoint_runtime.setdefault(int(wb_idx), {}),
                    charging=sess['charging'],
                )
                latest_car_sessions[int(wb_idx)] = dict(sess)
                return sess

            # Live-Leistung je Ladepunkt ist der Messbeleg oder None (unbekannt).
            wb1_measured_w = _wallbox_live_power_or_none(e3dc, 'wb')
            wb2_measured_w = _wallbox_live_power_or_none(e3dc, 'wb2')
            processed_wb1 = process_car_session(1, wb1_car_id, wb1_session_kwh, wb1_locked,
                                                abs(wb1_measured_w) if wb1_measured_w is not None else None)
            processed_wb2 = process_car_session(2, wb2_car_id, wb2_session_kwh, wb2_locked,
                                                abs(wb2_measured_w) if wb2_measured_w is not None else None)

            primary_sess = processed_wb1 or processed_wb2
            primary_sess_usable = bool(
                primary_sess
                and primary_sess.get('soc_rule_confirmed') is True
            )
            fallback_vehicle = _single_vehicle_fallback(all_vehicles)
            fallback_wb_idx = (
                1 if wb1_locked and not wb2_locked
                else 2 if wb2_locked and not wb1_locked
                else None
            )
            fallback_vehicle_ts = soc_timestamp(
                fallback_vehicle.get('soc_source_ts')
                if isinstance(fallback_vehicle, dict) else None
            )
            fallback_vehicle_soc = soc_percent_value(
                fallback_vehicle.get('soc')
                if isinstance(fallback_vehicle, dict) else None
            )
            fallback_vehicle_usable = bool(
                fallback_vehicle
                and fallback_vehicle_soc is not None
                and fallback_vehicle.get('soc_rule_confirmed') is True
                and 'soc_source_ts' in fallback_vehicle
                and fallback_wb_idx is not None
                and not soc_record_vetoed(fallback_vehicle)
                and soc_record_binding_valid(
                    fallback_vehicle,
                    fallback_wb_idx,
                    fallback_vehicle.get('id', ''),
                    require_plugged=True,
                    expected_vehicle=fallback_vehicle,
                    # Genau ein Fahrzeug und genau eine verriegelte Wallbox
                    # bilden den einzigen slotlosen Legacy-Fallback.
                    allow_legacy_missing_slot=True,
                )
                and soc_source_rule_confirmed(
                    fallback_vehicle.get(
                        'soc_source',
                        fallback_vehicle.get('source', ''),
                    ),
                    fallback_vehicle.get('soc_rule_confirmed'),
                    fallback_vehicle_ts,
                )
            )
            car_soc = (
                primary_sess['current_virtual_soc']
                if primary_sess_usable
                else fallback_vehicle_soc
                if fallback_vehicle_usable
                else None
            )

            car_needs_energy = True
            if car_soc is not None:
                p_target = primary_sess['target_soc'] if primary_sess else CAR_TARGET_SOC
                if car_soc >= (p_target - 1): car_needs_energy = False

            if V2H_ENABLE == 1:
                v2h_allowed = True
                v2h_reason = ""
                if not (wb1_locked or wb2_locked):
                    v2h_allowed = False
                    v2h_reason = "Kein Fahrzeug"
                elif car_soc is None:
                    v2h_allowed = False
                    v2h_reason = "SoC unbekannt"
                elif soc > V2H_BAT_SOC_LIMIT:
                    v2h_allowed = False
                    v2h_reason = "Hausakku > Limit"
                elif car_soc <= V2H_MIN_SOC:
                    v2h_allowed = False
                    v2h_reason = "Autoakku am Limit"
                if not v2h_allowed and wb1_measured_w is not None and wb1_measured_w < -50:
                    # V2H/V2G bleibt beobachtend. Das Ergebnis wird als Telemetrie
                    # exportiert, aber dieser Dienst darf nie zweiter Wallbox-Schreiber
                    # werden oder CP, Phasen beziehungsweise Leistung ändern.
                    logger.warning(
                        "[V2H] Read-only monitoring reports a limit violation; "
                        "no wallbox command is issued."
                    )

            # Autovorrang aus der gemessenen Gesamtleistung der Ladepunkte.
            car_blocks_pause, car_blocks_boost = _car_priority_blocks(
                e3dc, wb1_locked or wb2_locked, grid, car_soc, car_needs_energy)
            car_blocks_boost_applied = bool(car_blocks_boost and energy_autonomy_allowed)

            if SMART_WBHOUR_ENABLE == 1 and car_soc is not None:
                current_wbh = get_cfg_int(current_config, 'wbhour', -1)
                if not smart_wbhour_handoff_logged:
                    logger.info(
                        "Smart-wbhour wird vom Wallbox-Planer geführt; "
                        "Energy Manager schreibt keine Wallbox-Ladeplanung mehr."
                    )
                    smart_wbhour_handoff_logged = True
                if not car_needs_energy:
                    if current_wbh > 0:
                        logger.debug("Smart-wbhour Ziel erreicht; Plan-Reset liegt beim Wallbox-Planer.")
                else:
                    max_h = 0
                    for s in [processed_wb1, processed_wb2]:
                        if s:
                            m_s = max(0, s['target_soc'] - s['current_virtual_soc'])
                            m_k = (m_s / 100.0) * s['car_capacity'] * 1.12
                            p_kw = get_cfg_value(current_config, f'wb{1 if s==processed_wb1 else 2}_charge_power', CAR_CHARGE_POWER)
                            if p_kw <= 0: p_kw = 11.0
                            h = int(math.ceil(m_k / float(p_kw)))
                            if h > max_h: max_h = h

                    # --- Wakeup Trigger & Guest Car Logic ---
                    if e3dc_valid:
                        # Wakeup Trigger (Force Refresh)
                        if (wb1_locked and not last_wb_locked) or (wb2_locked and not last_wb2_locked):
                            if (time.time() - last_wakeup_trigger_time) > 900:
                                logger.info("Fahrzeug angesteckt. Fordere SoC-Refresh an.")
                                try:
                                    with open("/var/www/html/ramdisk/force_bluelink.flag", 'w') as f: f.write("1")
                                    last_wakeup_trigger_time = time.time()
                                except: pass

                            # Action-Push
                            try:
                                actions_json = json.dumps([
                                    {"action": "wb_direct_99", "title": "Maximal (99h)"},
                                    {"action": "wb_pv_50", "title": "Auf 50%, dann PV"},
                                    {"action": "wb_stop_direct", "title": "Klar! Nur smart / PV"}
                                ])
                                send_webpush('push_notify_plugged', 'Fahrzeug angesteckt 🔌', 'Soll sofort ein Ladevorgang gestartet werden?', url="/mobile.php?seite=charging", actions=actions_json)
                            except Exception as e:
                                logger.error(f"Fehler bei Action-Push: {e}")
                        last_wb_locked = wb1_locked
                        last_wb2_locked = wb2_locked

                        # Push: Ziel SoC erreicht
                        if car_soc is not None:
                            if not car_needs_energy and (wb1_locked or wb2_locked):
                                if not last_push_soc_sent:
                                    send_webpush('push_notify_soc', 'Ladeziel erreicht', f"Fahrzeug hat das gesetzte Ziel von {p_target}% erreicht.")
                                    last_push_soc_sent = True
                            elif car_needs_energy and (wb1_locked or wb2_locked):
                                last_push_soc_sent = False

                        # Push: Fahrzeug nicht angesteckt bei Ladeplanung (nur abends zwischen 18 und 23 Uhr zur Erinnerung max 1x)
                        if not wb1_locked and not wb2_locked:
                            active_plan = False
                            if current_wbh > 0: active_plan = True

                            if active_plan:
                                h = now.hour
                                if (18 <= h <= 23) and not last_push_unplugged_sent:
                                    send_webpush('push_notify_unplugged', 'Fahrzeug nicht angesteckt!', "Eine intelligente Ladeplanung für die Wallbox steht an, aber es ist kein Fahrzeug verbunden.")
                                    last_push_unplugged_sent = True
                        else:
                            last_push_unplugged_sent = False

                        # Gast-Auto Erkennung (WB belegt aber Cloud meldet abgesteckt)
                        # Hinweis: Wir prüfen hier nur das primäre Fahrzeug (wb1) für die Einfachheit
                        if wb1_locked and all_vehicles:
                            target_v = next(
                                (v for v in all_vehicles if v.get('id') == wb1_car_id),
                                None,
                            )
                            if target_v is None and wb1_car_id == 'car1':
                                target_v = _single_vehicle_fallback(all_vehicles)
                            if (target_v is not None
                                and not target_v.get('is_plugged_in', True)
                                and (time.time() - last_wakeup_trigger_time) > 60):
                                # Wenn nach Wakeup immer noch abgesteckt gemeldet wird -> Gast
                                if not guest_car_active:
                                    logger.info("Gast-Auto an WB1 erkannt (Cloud meldet 'abgesteckt').")
                                    guest_car_active = True
                            else:
                                guest_car_active = False
                        else:
                            guest_car_active = False
                    if current_wbh > 0 and 0 < max_h < current_wbh and (wb1_locked or wb2_locked): max_h = current_wbh
                    if current_wbh != max_h:
                        logger.debug(
                            "Smart-wbhour Bedarf wäre %sh; Wallbox-Planer berechnet und schreibt den Plan.",
                            max_h,
                        )
            # --- Ende Fahrzeug & SoC management ---
            luxtronik_pv_direct = bool(wp_type == 0 and isinstance(wp, SafeLuxtronik))
            wallbox_grid_hold = read_wallbox_grid_hold(time.time(), config=current_config) if luxtronik_pv_direct else {}

            _grid_live = e3dc if e3dc_valid and isinstance(e3dc, dict) else {}
            grid_stop_config = house_fuse_config(current_config, resolve_house_fuse(current_config, system_house_fuse(_grid_live)))
            # Wirksame Besitzer des WP-Ausgangs in diesem Zyklus (Kanal-Checkpoint mit dem Stand des
            # letzten Befehls). Sie bestimmen die Grenze des Netzbezug-Stopps und die Tarifausnahme
            # der SoC-Vorsperre unten.
            soc_owned_channels = (heatpump_channel_controller.checkpoint.get("channels", {})
                if luxtronik_pv_direct and heatpump_channel_controller is not None else {})
            soc_effect_owners = [channel.get("owner") for channel in soc_owned_channels.values()
                                 if channel.get("possible_effect")]
            # Tariffenster in diesem Zyklus offen: Tarifmodus „active“ (wie in der Tarifentscheidung)
            # und gültiges Fenster. Ohne Besitzer gilt dann die Tarifgrenze des Netzbezug-Stopps
            # auch für den Tarifstart bei schon laufender WP.
            grid_stop_tariff_window = False
            if luxtronik_pv_direct:
                try:
                    try:
                        from Heat.tariff_shift import migrate as _tariff_migrate, tariff_window as _tariff_window_now
                    except ImportError:
                        from Installer.Heat.tariff_shift import migrate as _tariff_migrate, tariff_window as _tariff_window_now
                    _tariff_cfg = _tariff_migrate(current_config)
                    grid_stop_tariff_window = bool(_tariff_cfg.get("heat_tariff_shift_mode") == "active"
                        and _tariff_window_now(_tariff_cfg, time.time()).get("valid") is True)
                except (ImportError, TypeError, ValueError, AttributeError):
                    grid_stop_tariff_window = False
            heatpump_grid_stop_state = heatpump_grid_stop(
                heatpump_grid_stop_state,
                dict(fresh=wp_status.get("valid") is True and wp_status.get("source_fresh") is True,
                     sample_ts=wp_status.get("source_ts"),
                     power_w=heatpump_power_observation(wp_data, wp_status)[0],
                     owners=soc_effect_owners, tariff_window=grid_stop_tariff_window),
                dict(fresh=e3dc_valid, sample_ts=_grid_live.get("_ts"),
                     grid_w=_grid_live.get("grid"),
                     **{key: _grid_live.get(key) for key in ("grid_p1", "grid_p2", "grid_p3")}),
                clock_sample=control_time.sample(), config=grid_stop_config)
            heatpump_grid_safety_stop = heatpump_grid_stop_state["stop"]

            # Direkte Kanäle (insbesondere Tarif) haben ihren eigenen Signalbeleg.
            soc_signal_window = heatpump_positive_signal_window
            soc_channel_sent = max((_safe_float(channel.get("sent_ts"), 0.0)
                for channel in soc_owned_channels.values() if channel.get("possible_effect")), default=0.0)
            if soc_channel_sent > 0 and not soc_signal_window.get("active"):
                soc_signal_window = {"active": True, "elapsed_s": max(0.0, time.time() - soc_channel_sent)}
            soc_manual_sent = (_safe_float(manual_direct_boost.get("sent_ts"), 0.0)
                if manual_direct_boost.get("state") == "running" else 0.0)
            if soc_manual_sent > 0 and not soc_signal_window.get("active"):
                soc_signal_window = {"active": True, "elapsed_s": max(0.0, time.time() - soc_manual_sent)}
            soc_compressor_start = wp_last_pv_boost_start_ts or (
                wp_compressor_last_start_ts if soc_channel_sent > 0 or soc_manual_sent > 0 else 0.0)
            soc_episode = soc_runtime_episode(
                heatpump_soc_runtime_episodes.get("signal"),
                signal_started_ts=heatpump_positive_signal_started_ts or soc_channel_sent or soc_manual_sent
                    or ((heatpump_soc_runtime_episodes.get("signal") or {}).get("signal_started_ts")
                        if isinstance(wp, StiebelIsgSgReady) and wp.startup_reconcile_pending and wp.owned else None),
                compressor_started_ts=soc_compressor_start,
                min_runtime_min=(PREDUMP_HEATPUMP_MIN_RUNTIME_MIN
                    if heatpump_positive_signal_demand_class == "pre_dump" else WP_MIN_RUNTIME_MIN),
                now_ts=time.time(),
                runtime_class="predump" if heatpump_positive_signal_demand_class == "pre_dump" else "general",
                restored=heatpump_soc_runtime_episodes_restored,
                configured_runtimes={"predump": PREDUMP_HEATPUMP_MIN_RUNTIME_MIN, "general": WP_MIN_RUNTIME_MIN})
            heatpump_soc_runtime_episodes["signal"] = soc_episode
            heatpump_soc_state = heatpump_soc_protection(
                heatpump_soc_value if e3dc_valid else None, MIN_SOC,
                wp_takt_protect=WP_TAKT_PROTECT,
                last_start_ts=soc_compressor_start,
                min_runtime_min=soc_episode.get("min_runtime_min", WP_MIN_RUNTIME_MIN),
                signal_window=soc_signal_window, now_ts=time.time())
            # Laufender Tarifauftrag: Der Beleg „Akku speist die WP nicht“ der Tarifentscheidung
            # (voriger Zyklus) ersetzt die Akkuschwelle. Der Grund bleibt für das Tarif-Tor sichtbar,
            # endet der Beleg, nimmt der Kanalregler den Auftrag nach der Mindestlaufzeit zurück.
            soc_tariff_previous = locals().get("heat_tariff_shift")
            if (heatpump_soc_state["below_stop_threshold"] and soc_effect_owners
                    and all(owner == "tariff" for owner in soc_effect_owners)
                    and isinstance(soc_tariff_previous, dict)
                    and soc_tariff_previous.get("battery_not_feeding") is True):
                heatpump_soc_state.update(hold_active=False, stop=False,
                                          overridden_by="tariff_battery_not_feeding")
            heatpump_soc_stop = heatpump_soc_state["stop"]
            if heatpump_soc_state["below_stop_threshold"]:
                heatpump_positive_output_block_reasons.append(heatpump_soc_state["reason"])
                if ((heatpump_soc_stop or not soc_signal_window.get("active"))
                        and not heatpump_soc_state.get("overridden_by")):
                    heatpump_positive_output_blocked_this_cycle = True
            if heatpump_grid_safety_stop:
                heatpump_positive_output_blocked_this_cycle = True
                heatpump_positive_output_block_reasons.append(
                    "pre_control_independent_safety_stop"
                )
            # Inselbetrieb beendet auch einen bereits laufenden PV-Kanal.
            # An der Notstromreserve sperrt der Speicher die Entladung;
            # Nutzerbefehle laufen aus dem Netz, der Verdichter behält seine Mindestlaufzeit.
            heatpump_emergency_veto = heatpump_emergency_power_veto(
                storage_state_name if budget_is_fresh else "",
                e3dc.get("notstrom_status") if e3dc_valid and isinstance(e3dc, dict) else None,
            )

            user_stop_requested = bool(AUTO_MODE == 0 or manual_boost_command.get("valid")
                and (manual_boost_command.get("action") == "off"
                    or time.time() - manual_boost_command.get("mtime", time.time()) > MANUAL_BOOST_MAX_DURATION * 60))
            user_stop_plans = {}
            if wp and not isinstance(wp, SafeLuxtronik):
                device_owned = bool(boost_active or manual_direct_boost.get("state") == "running"
                    or getattr(wp, "owned", False)
                    or (heatpump_user_stop.get("direct") or {}).get("owned") is True)
                for output, owned, volatile in (("direct", device_owned, isinstance(wp, ShellyHeatpump)),
                        ("idm74", isinstance(wp, IDMHeatpump) and wp.last_sent_surplus_kw > 0.001, True)):
                    old_stop = heatpump_user_stop.get(output) or {}
                    stop_state, stop_plan = user_stop_plan(old_stop,
                        clock=control_time.sample(), stopping=user_stop_requested or isinstance(wp, StiebelIsgSgReady) and wp.startup_reconcile_pending, owned=owned,
                        started_ts=wp_compressor_last_start_ts,
                        minimum_s=(soc_episode.get("min_runtime_min", WP_MIN_RUNTIME_MIN)
                            if isinstance(wp, StiebelIsgSgReady) and wp.startup_reconcile_pending
                            else WP_MIN_RUNTIME_MIN) * 60.0 if WP_TAKT_PROTECT else 0.0,
                        running=wp_compressor_running_now if wp_compressor_observation_valid else None,
                        device_ts=wp_status.get("source_ts") if wp_compressor_observation_valid else None,
                        e3dc_ts=_grid_live.get("_ts") if e3dc_valid else None,
                        protection=bool(heatpump_grid_safety_stop or heatpump_emergency_veto
                            or heatpump_soc_stop or wq_aus < WQ_MIN_TEMP
                            or wp_data.get("Betriebsart") == 3
                            or isinstance(wp, StiebelIsgSgReady) and (
                                not wp.enabled or wp.readback.get("input2") == 1)),
                        volatile=volatile, readback=user_stop_readback(wp, old_stop) if output == "direct" and old_stop.get("warned") else None)
                    stop_state["owned"] = owned
                    if (output == "direct" and isinstance(wp, StiebelIsgSgReady)
                            and wp.startup_reconcile_pending and stop_plan["action"] == "halten"):
                        wp.startup_reconcile_pending, wp.desired = False, 1
                    if output == "idm74":
                        stop_state["owned_kw"] = wp.last_sent_surplus_kw if isinstance(wp, IDMHeatpump) else 0.0
                    heatpump_user_stop[output] = stop_state
                    user_stop_plans[output] = stop_plan

            # Nutzer-Aus beendet auch die gespeicherte manuelle Startabsicht.
            # Der eigene direkte Ausgang bleibt ausschließlich als Restlaufbesitz erhalten.
            if AUTO_MODE == 0 and manual_boost_command.get("valid") and manual_boost_command.get("action") == "on":
                consume_manual_boost_command(manual_boost_command)
                manual_boost_command = dict(manual_boost_command, valid=False, reason="automatic_mode_user_off")

            # Manueller Boost Check: vor dem ersten SHI-Connect gebunden.
            if not (AUTO_MODE == 0 and manual_direct_boost.get("state") == "running"
                    or manual_boost_command.get("valid")
                    and (manual_boost_command.get("action") == "on"
                        or (not isinstance(wp, SafeLuxtronik)
                            and manual_boost_command.get("action") == "off"))):
                # Ein OFF beendet die Absicht; bis zur bestätigten Rücknahme
                # bleibt die vorhandene Buchhaltung des eigenen Ausgangs erhalten.
                manual_direct_boost = {"state": "idle"}
            if manual_boost_command.get("present") and not manual_boost_command.get("valid"):
                _warn_once(
                    f"manual_boost_command:{manual_boost_command.get('reason')}",
                    "Manueller Wärmepumpenauftrag wird nicht ausgeführt (%s).",
                    manual_boost_command.get("reason"),
                )
            if (
                manual_boost_command.get("valid")
                and wp
                and manual_boost_command_is_current(manual_boost_command)
            ):
                try:
                    if (
                        manual_boost_command.get("action") == "on"
                        and manual_boost_command.get("schema")
                        != "manual_heatpump_command_v1"
                    ):
                        _warn_once(
                            "legacy_manual_heatpump_on_blocked",
                            "Historischer manueller Wärme-Boost bleibt gesperrt; "
                            "für eine positive Komfortkante ist der typisierte "
                            "manual_heatpump_command_v1-Auftrag erforderlich.",
                        )
                    elif user_stop_requested:
                        heatpump_positive_output_blocked_this_cycle = True
                        heatpump_positive_output_block_reasons.append("manual_user_off")
                        consume_manual_boost_command(manual_boost_command)
                        manual_boost_command = dict(manual_boost_command, valid=False, reason="user_off")
                        if manual_ww_central_actuator_for(wp, wp_type):
                            try:
                                os.remove("/var/www/html/ramdisk/manual_ww_boost.flag")
                            except FileNotFoundError:
                                pass
                            manual_ww_central_started_flag_ts = 0.0
                    elif wq_aus < WQ_MIN_TEMP:
                        heatpump_positive_output_blocked_this_cycle = True
                        heatpump_positive_output_block_reasons.append(
                            "manual_source_temperature_stop"
                        )
                        if wp_write_allowed:
                            logger.warning(f"NOT-AUS (Manuell): WQ Aus zu kalt ({wq_aus}°C).")
                            if request_heatpump_boost(wp, 0, None, 0, CONF_WWW, owner="manual"):
                                last_wp_command_time = time.time()
                                manual_direct_boost = {"state": "idle"}
                                heatpump_positive_signal_started_ts = 0.0
                                heatpump_positive_signal_demand_class = "none"
                                heatpump_positive_signal_restored_unconfirmed = False
                                heatpump_positive_signal_start_reservation_allowed = False
                                heatpump_positive_signal_hold_guard = {}
                                consume_manual_boost_command(manual_boost_command)
                    elif (
                        e3dc_valid
                        and soc < MANUAL_BOOST_MIN_SOC
                        and isinstance(wp, SafeLuxtronik)
                    ):
                        # Der Boost-Mindest-SoC sperrt nur den Start. Ein laufender
                        # Boost endet regulär über den Kanalautomaten, also erst nach
                        # Mindestlaufzeit und Signalhalt. Unter MIN_SOC - 5 greift
                        # weiterhin die unabhängige Sicherheitsabschaltung. Ein
                        # fehlender SoC ist kein SoC von 0 %.
                        manual_boost_running = any(
                            value["owner"] == "manual"
                            and value["possible_effect"]
                            and str(value["request_id"]).startswith("manual:")
                            for value in heatpump_channel_controller.checkpoint["channels"].values()
                        )
                        heatpump_positive_output_block_reasons.append(
                            "manual_low_soc_release"
                            if manual_boost_running
                            else "manual_low_soc_start_blocked"
                        )
                        if wp_write_allowed:
                            if manual_boost_running:
                                logger.info(
                                    "Manueller Boost endet regulär: SoC %s %% unter dem Boost-Mindest-SoC %s %%; "
                                    "Mindestlaufzeit und Signalhalt bleiben erhalten.",
                                    soc,
                                    MANUAL_BOOST_MIN_SOC,
                                )
                            else:
                                logger.info(
                                    "Manueller Boost nicht gestartet: SoC %s %% unter dem Boost-Mindest-SoC %s %%.",
                                    soc,
                                    MANUAL_BOOST_MIN_SOC,
                                )
                            consume_manual_boost_command(manual_boost_command)
                    elif e3dc_valid and soc < MANUAL_BOOST_MIN_SOC:
                        heatpump_positive_output_blocked_this_cycle = True
                        heatpump_positive_output_block_reasons.append(
                            "manual_low_soc_stop"
                        )
                        if wp_write_allowed:
                            logger.info(f"Manueller Boost gestoppt: SoC niedrig ({soc}%).")
                            if request_heatpump_boost(wp, 0, None, 0, CONF_WWW, owner="manual"):
                                last_wp_command_time = time.time()
                                manual_direct_boost = {"state": "idle"}
                                heatpump_positive_signal_started_ts = 0.0
                                heatpump_positive_signal_demand_class = "none"
                                heatpump_positive_signal_restored_unconfirmed = False
                                heatpump_positive_signal_start_reservation_allowed = False
                                heatpump_positive_signal_hold_guard = {}
                                consume_manual_boost_command(manual_boost_command)
                    else:
                        # Ohne Luxtronik-Kanalautomat (iDM, Dimplex, SG-Ready) gilt bei
                        # fehlenden E3DC-Livedaten dieselbe Regel wie im Kanalautomaten:
                        # kein Start; ein laufender Boost wird mit denselben Werten
                        # gehalten und nach fünf Minuten oder bei unbekannter Dauer
                        # zurückgenommen, ohne den Auftrag zu verbrauchen. Die
                        # unabhängige Sicherheitsabschaltung nimmt ihn sofort zurück.
                        manual_direct_safety_stop = bool(
                            not isinstance(wp, SafeLuxtronik)
                            and (
                                "pre_control_independent_safety_stop" in heatpump_positive_output_block_reasons
                                or heatpump_soc_stop
                                or heatpump_emergency_veto
                            )
                        )
                        manual_direct_gap_action = (
                            "normal"
                            if isinstance(wp, SafeLuxtronik)
                            else manual_direct_boost_gap_action(
                                manual_direct_boost,
                                e3dc_valid=e3dc_valid,
                                gap_elapsed_s=e3dc_live_gap.get("elapsed_s"),
                                safety_stop=manual_direct_safety_stop,
                            )
                        )
                        if manual_direct_gap_action in ("wait", "stop"):
                            heatpump_positive_output_blocked_this_cycle = True
                            if not manual_direct_safety_stop:
                                heatpump_positive_output_block_reasons.append(
                                    "manual_e3dc_gap_start_blocked"
                                    if manual_direct_gap_action == "wait"
                                    else "manual_e3dc_gap_withdrawn"
                                )
                            if manual_direct_gap_action == "stop" and wp_write_allowed:
                                if manual_direct_safety_stop:
                                    logger.warning(
                                        "Manueller Boost zurückgenommen: SoC-Ende nach Mindesthalt oder Schutzabschaltung "
                                        "(Ladestand %s %%, Netz %s W%s); der Auftrag bleibt bestehen.",
                                        soc,
                                        grid,
                                        ", Notstromveto %s" % heatpump_emergency_veto
                                        if heatpump_emergency_veto else "",
                                    )
                                else:
                                    logger.warning(
                                        "Manueller Boost zurückgenommen: keine gültigen E3DC-Livedaten (%s); "
                                        "der Auftrag bleibt bestehen.",
                                        "Dauer unbekannt"
                                        if e3dc_live_gap.get("elapsed_s") is None
                                        else "seit %.0f s" % _safe_float(e3dc_live_gap.get("elapsed_s"), 0.0),
                                    )
                                if request_heatpump_boost(wp, 0, None, 0, CONF_WWW, owner="manual"):
                                    # Schutzbedingte Rücknahme: als Stopp buchen (Anker der
                                    # Wiedereinschaltsperre) und mindestens zehn Minuten bzw.
                                    # wp_restart_block_min ab jetzt sperren, gegen Flattern.
                                    manual_direct_stop_ts = time.time()
                                    last_wp_command_time = manual_direct_stop_ts
                                    wp_last_pv_boost_stop_ts = max(
                                        _safe_float(wp_last_pv_boost_stop_ts, 0.0), manual_direct_stop_ts)
                                    manual_direct_restart_floor_ts = manual_direct_stop_ts + max(
                                        600.0, max(0.0, _safe_float(WP_RESTART_BLOCK_MIN, 0.0)) * 60.0)
                                    manual_direct_boost = {"state": "idle"}
                                    heatpump_positive_signal_started_ts = 0.0
                                    heatpump_positive_signal_demand_class = "none"
                                    heatpump_positive_signal_restored_unconfirmed = False
                                    heatpump_positive_signal_start_reservation_allowed = False
                                    heatpump_positive_signal_hold_guard = {}
                        # Keep-Alive fuer manuellen Boost: Temperaturwerte alle 30s nachschreiben
                        # damit Config-Aenderungen (z.B. www=55) sofort wirken; während
                        # einer E3DC-Datenlücke nur die bisherigen Werte (keine Anhebung).
                        elif (
                            wp_write_allowed
                            and not heatpump_positive_output_blocked_this_cycle
                        ):
                            # Ein neuer Start (kein laufender eigener Boost) wartet auf die
                            # Wiedereinschaltsperre ab dem Verdichterstillstand und auf die
                            # Sperre nach einer schutzbedingten Rücknahme, wie die anderen Startwege.
                            manual_direct_restart_left_s = 0.0
                            if not isinstance(wp, SafeLuxtronik) and manual_direct_boost.get("state") != "running":
                                manual_direct_restart_left_s = max(
                                    heatpump_takt_start_block(
                                        WP_TAKT_PROTECT,
                                        heatpump_restart_anchor_ts(
                                            wp_last_pv_boost_stop_ts,
                                            observation_valid=wp_compressor_observation_valid,
                                            compressor_stop_ts=wp_compressor_last_stop_ts,
                                        ),
                                        WP_RESTART_BLOCK_MIN,
                                    ),
                                    manual_direct_restart_floor_ts - time.time(),
                                )
                            if manual_direct_restart_left_s > 0.0:
                                heatpump_positive_output_blocked_this_cycle = True
                                heatpump_positive_output_block_reasons.append("manual_restart_block")
                                manual_direct_restart_until = time.time() + manual_direct_restart_left_s
                                if abs(manual_direct_restart_until - manual_direct_restart_logged_until) > 5.0:
                                    logger.info(
                                        "Manueller Boost wartet: Wiedereinschaltsperre bis %s.",
                                        datetime.fromtimestamp(manual_direct_restart_until).strftime("%H:%M"),
                                    )
                                    manual_direct_restart_logged_until = manual_direct_restart_until
                            elif (time.time() - last_wp_command_time) > 30:
                                if manual_direct_gap_action == "hold":
                                    manual_boost_args = tuple(manual_direct_boost["args"])
                                elif sg_ready_temperature_control:
                                    manual_boost_args = (1, CONF_HZ, 1, CONF_WWW)
                                elif at_mittel > HEIZGRENZE_TEMP:
                                    if wp_type == 1:
                                        manual_boost_args = (
                                            0,
                                            None,
                                            1,
                                            CONF_WWS,
                                            cooling_boost_mode,
                                            CONF_KHL,
                                        )
                                    else:
                                        manual_boost_args = (0, None, 1, CONF_WWS)
                                else:
                                    manual_boost_args = (1, CONF_HZ, 1, CONF_WWW)
                                # Beim Halten bestätigt der iDM-Softwarethermostat nur bereits
                                # aktive Anforderungen und stellt keine neue.
                                manual_boost_hold_kwargs = (
                                    {"hold_only": True}
                                    if manual_direct_gap_action == "hold" and isinstance(wp, IDMHeatpump)
                                    else {}
                                )
                                if (
                                    request_heatpump_boost(wp, *manual_boost_args, wp_data=wp_data, owner="manual",
                                                           **manual_boost_hold_kwargs)
                                    and not isinstance(wp, SafeLuxtronik)
                                ):
                                    manual_direct_boost = {"state": "running", "args": manual_boost_args,
                                        "sent_ts": (manual_direct_boost.get("sent_ts", time.time())
                                            if manual_direct_boost.get("state") == "running" else
                                            heatpump_positive_signal_started_ts if heatpump_positive_signal_window.get("active") else time.time())}
                                last_wp_command_time = time.time()
                            else:
                                wp.keep_alive(force_open=True)
                except Exception as e: logger.error(f"Fehler Manual-Boost: {e}")

            # Marktfenster vor der Quellenentscheidung frisch aus dem bestehenden Vertrag lesen.
            market_heatpump_release = market_plan_allows("heatpump", current_config)
            previous_source_recovery_release = source_recovery_release
            source_recovery_release_failed = False
            try:
                source_recovery_release = source_recovery_pv_release_state(
                    locals(), previous_source_recovery_release, clock_sample=control_time.sample())
            except Exception:
                # Ein fehlerhafter Entscheider gibt in diesem Zyklus keinen neuen Befehl frei.
                wp_write_allowed = False
                source_recovery_release_failed = True
                source_recovery_release = {"active": False, "eligible": False,
                    "reason": "PV-Quellenfreigabe fehlgeschlagen", "forecast_edge_id": None,
                    "qualification": {}, "contract_valid": False}
                logger.exception("PV-Quellenfreigabe fehlgeschlagen; Gerätebefehle in diesem Zyklus gesperrt")
            if source_recovery_release["eligible"] and previous_source_recovery_release.get("active"):
                price_boost_active = False  # Die freigegebene Quell-Pause ist kein Preisboost.
            if previous_source_recovery_release.get("active") and not source_recovery_release["eligible"]:
                pv_pause_blocked_until = max(pv_pause_blocked_until, time.time() +
                    source_recovery_release_cooldown_s(heatpump_pause_request, PV_BOOST_DELAY))

            # Beobachtung und Nutzer-Aus werden auch außerhalb des Automatik-
            # Zweigs veröffentlicht. Der früh gebundene Auftrag schützt vor
            # konkurrierenden alten Pause-/Preis-Ausgängen desselben Zyklus.
            if luxtronik_pv_direct:
                heatpump_pv_state, heatpump_pv_contract, heatpump_pv_output = luxtronik_pv_contract_cycle(
                    locals(), heatpump_pv_state, clock_sample=control_time.sample(),
                )
                if AUTO_MODE == 0 and heatpump_pv_output.get("withdraw") and wp_write_allowed:
                    owned_pv_channels = heatpump_pv_output.get("channels") or {}
                    if (owned_pv_channels.get("hz") or {}).get("active"):
                        request_heatpump_channel(wp, "hz", 0, 20.0, owner="pv")
                    if (owned_pv_channels.get("ww") or {}).get("active"):
                        normal_ww = heatpump_pv_contract.get("comfort_ww") or {}
                        request_heatpump_channel(wp, "ww", 0, None, owner="pv")

            # Gemeinsamer Aus-Plan, je Ausgang genau ein Transportweg.
            if wp and not isinstance(wp, SafeLuxtronik):
                if isinstance(wp, IDMHeatpump):
                    state = heatpump_user_stop["idm74"]
                    if run_user_stop_output(wp, state, user_stop_plans["idm74"],
                            lambda: wp.update_surplus(grid, force_kw=0.0, owned_only=True), persist_user_stop):
                        state["owned_kw"] = 0.0
                        state["owned"] = False
                state = heatpump_user_stop["direct"]
                if user_stop_requested or state.get("active") and state.get("owned") and not state.get("confirmed"):
                    heatpump_positive_output_blocked_this_cycle = True
                    heatpump_positive_output_block_reasons.append("automatic_mode_user_off")
                    pv_boost_pending_start = None
                    if run_user_stop_output(wp, state, user_stop_plans["direct"],
                            lambda: request_heatpump_boost(wp, 0, None, 0, CONF_WWW, owner="pv"), persist_user_stop):
                        state["owned"] = False
                        if heatpump_positive_signal_demand_class == "ww_immediate_manual":
                            manual_direct_restart_floor_ts = max(manual_direct_restart_floor_ts,
                                time.time() + max(600.0, max(0.0, _safe_float(WP_RESTART_BLOCK_MIN, 0.0)) * 60.0))
                        last_wp_command_time = time.time()
                        heatpump_positive_signal_started_ts = 0.0
                        heatpump_positive_signal_demand_class = "none"
                        heatpump_positive_signal_restored_unconfirmed = False
                        heatpump_positive_signal_start_reservation_allowed = False
                        heatpump_positive_signal_hold_guard = {}
                        boost_active = False
                        pv_pause_active = False
                        pre_pause_active = False
                        manual_direct_boost = {"state": "idle"}
                        pv_pause_owner = "none"
                        source_recovery_pause_context = {}

            if not os.path.exists(FLAG_FILE) and AUTO_MODE == 1 and wp:
                try:
                    # Ein echtes Defizit liegt nur vor, wenn wir Strom aus dem Netz beziehen UND die Batterie nicht massiv lädt,
                    # ODER wenn wir die Batterie entladen (bat < -50) und nicht massiv einspeisen (grid > -100)
                    is_deficit = (grid > 50 and bat < 100) or (bat < -50 and grid > -100)

                    # PV PAUSE
                    source_recovery_pause_active = bool(
                        pv_pause_active
                        and pv_pause_owner == "source_recovery_heatpump"
                    )
                    source_recovery_history = source_recovery_history_gate(
                        heatpump_pause_request,
                        pause_active=source_recovery_pause_active,
                        compressor_running=wp_compressor_running_now,
                        compressor_history_valid=bool(
                            wp_compressor_history_valid
                            and wp_compressor_observation_valid
                        ),
                        compressor_last_stop_ts=wp_compressor_last_stop_ts,
                        now_ts=time.time(),
                    )
                    source_recovery_history_allowed = bool(source_recovery_history.get("allowed"))
                    source_recovery_history_reason = str(source_recovery_history.get("reason") or "")
                    source_recovery_compressor_off_before_s = source_recovery_history.get("compressor_off_before_s")
                    source_recovery_planned_pause_s = _safe_float(
                        source_recovery_history.get("planned_pause_s"),
                        0.0,
                    )
                    if (
                        isinstance(heatpump_pause_request, dict)
                        and heatpump_pause_request.get("active")
                        and heatpump_pause_request.get("owner") == "source_recovery_heatpump"
                        and not source_recovery_pause_active
                        and not source_recovery_history_allowed
                    ):
                        blocked_request = dict(heatpump_pause_request)
                        blocked_request["active"] = False
                        blocked_request["history_gate_allowed"] = False
                        blocked_request["history_gate_reason"] = source_recovery_history_reason
                        heatpump_pause_request = blocked_request
                    source_recovery_latch = source_recovery_pause_latch(
                        heatpump_pause_request,
                        source_recovery_pause_active,
                        source_recovery_pause_context,
                        current_price,
                        now_ts=time.time(),
                        grace_s=SOURCE_RECOVERY_REQUEST_GRACE_S,
                    )
                    source_recovery_pause_requested = bool(source_recovery_latch.get("requested"))
                    source_recovery_request_seen = bool(source_recovery_latch.get("seen"))
                    source_recovery_pause_allowed = bool(source_recovery_latch.get("allowed"))
                    source_recovery_pause_latched = bool(source_recovery_latch.get("cached_fresh"))
                    heatpump_pause_request = source_recovery_latch.get("request") or {}
                    source_recovery_pause_context = source_recovery_latch.get("context") or {}
                    # Warmwasser sofort: Vorrang des Nutzerbefehls vor der Quell-Erholung. Gelesen wird der Zustand des
                    # Vorzyklus, weil dieser Pausenblock vor dem Flag-Block des Nutzerbefehls liegt.
                    manual_ww_sofort_priority_active = bool(manual_ww_requested_before_io or manual_ww_sofort_state.get("active"))
                    if heat_policy_runtime_enabled:
                        source_recovery_pre_policy_state = source_recovery_heat_override_state(
                            source_recovery_pause_allowed=source_recovery_pause_allowed,
                            source_recovery_pause_active=source_recovery_pause_active,
                            free_for_limbs_w=heat_policy_budget_w,
                            grid_start_limit=GRID_START_LIMIT,
                            storage_manager_owns_energy=storage_manager_owns_energy,
                            soc=soc,
                            min_soc=MIN_SOC,
                            ww_cycle_started_ts=wp_last_ww_cycle_start_ts,
                            manual_ww_sofort_active=manual_ww_sofort_priority_active,
                            measured_pv_release=source_recovery_release["eligible"],
                            now_ts=time.time(),
                        )
                    else:
                        source_recovery_pre_policy_state = {
                            "override": bool(
                                (manual_ww_sofort_priority_active or source_recovery_release["eligible"])
                                and (source_recovery_pause_allowed or source_recovery_pause_active)
                            ),
                            "budget_ready": False,
                            "release_reason": (
                                MANUAL_WW_SOFORT_SOURCE_RECOVERY_PRIORITY_TEXT
                                if manual_ww_sofort_priority_active
                                else source_recovery_release["reason"]
                            ),
                            "blocks_boost": bool(
                                (source_recovery_pause_allowed or source_recovery_pause_active)
                                and not manual_ww_sofort_priority_active
                                and not source_recovery_release["eligible"]
                            ),
                            "ww_cycle_min_runtime_remaining_s": 0.0,
                        }
                    source_recovery_heat_budget_override = bool(source_recovery_pre_policy_state.get("override"))
                    source_recovery_budget_ready = bool(source_recovery_pre_policy_state.get("budget_ready"))
                    source_recovery_release_reason = str(source_recovery_pre_policy_state.get("release_reason") or "")
                    heatpump_pause_blocks_boost = bool(source_recovery_pre_policy_state.get("blocks_boost"))
                    source_recovery_pause_blocks_boost = heatpump_pause_blocks_boost
                    source_recovery_pause_eligible = bool(source_recovery_pause_allowed and heatpump_pause_blocks_boost)
                    effective_pv_pause_enable = 1 if source_recovery_pause_eligible else PV_PAUSE_ENABLE
                    pause_label = "Quell-Erholung" if source_recovery_pause_eligible else "PV-Pause"
                    pause_min_at = (
                        _safe_float(heatpump_pause_request.get("min_outdoor_temp_c"), PV_PAUSE_MIN_AT)
                        if source_recovery_pause_eligible
                        else PV_PAUSE_MIN_AT
                    )
                    pause_timeout_s = (
                        max(60, _safe_int(heatpump_pause_request.get("timeout_s"), int(PV_PAUSE_TIMEOUT_MINUTES * 60)))
                        if source_recovery_pause_eligible
                        else int(PV_PAUSE_TIMEOUT_MINUTES * 60)
                    )
                    pause_restart_block_s = (
                        max(0, _safe_int(heatpump_pause_request.get("restart_block_s"), 3 * 3600))
                        if source_recovery_pause_eligible
                        else 3 * 3600
                    )
                    pause_max_drop_k = (
                        _safe_float(heatpump_pause_request.get("max_temp_drop_k"), PV_PAUSE_MAX_TEMP_DROP)
                        if source_recovery_pause_eligible
                        else PV_PAUSE_MAX_TEMP_DROP
                    )
                    source_recovery_active_before_pause_logic = bool(
                        pv_pause_active
                        and pv_pause_owner == "source_recovery_heatpump"
                    )
                    source_recovery_release_pending = bool(
                        source_recovery_active_before_pause_logic
                        and not source_recovery_pause_eligible
                    )
                    if (
                        effective_pv_pause_enable == 1
                        and current_price > 0
                        and not source_recovery_release_pending
                    ):
                        # Auskühlschutz: Keine Pause bei tiefen Temperaturen
                        if at < pause_min_at:
                            if pv_pause_active:
                                if wp_write_allowed:
                                    logger.info(f"PV-Pause beendet (Auskühlschutz, AT {at}°C < Limit {PV_PAUSE_MIN_AT}°C).")
                                    if release_heatpump_pause(wp, wp_type, pv_pause_owner, CONF_WWW):
                                        last_wp_command_time = time.time()
                                        pv_pause_active = False; boost_active = False; pv_pause_start_time = None

                        elif car_blocks_pause:
                            if pv_pause_active:
                                if wp_write_allowed:
                                    logger.info("PV-Pause beendet (Auto an Wallbox hat Priorität).")
                                    if release_heatpump_pause(wp, wp_type, pv_pause_owner, CONF_WWW):
                                        last_wp_command_time = time.time()
                                        pv_pause_active = False; boost_active = False; pv_pause_start_time = None
                                        pv_pause_pending_end = None

                        elif pv_pause_active:
                            # Temperatur-Hysterese prüfen (Auskühlschutz)
                            is_idm = (wp_type == 1)
                            if is_idm:
                                # IDM ist Vorlaufgeregelt
                                curr_ist = wp_data.get('Vorlauf_Ist', 30.0)
                                curr_soll = wp_data.get('Vorlauf_Soll', 30.0)
                                temp_drop = curr_soll - curr_ist
                                max_drop = 4.0
                                log_var = f"VL {curr_ist}°C"
                            else:
                                curr_ist = wp_data.get('Ruecklauf_Extern', 30.0) if RL_SOURCE == 'external' else wp_data.get('Ruecklauf_Ist', 30.0)
                                curr_soll = wp_data.get('Ruecklauf_Soll', 30.0)
                                temp_drop = curr_soll - curr_ist
                                max_drop = pause_max_drop_k
                                log_var = f"RL {curr_ist}°C"

                            if temp_drop >= max_drop:
                                if wp_write_allowed:
                                    logger.warning(f"PV-Pause Notabbruch! Haus kühlt aus ({log_var} ist {temp_drop:.1f}K unter Soll {curr_soll}°C).")
                                    if release_heatpump_pause(wp, wp_type, pv_pause_owner, CONF_WWW):
                                        last_wp_command_time = time.time()
                                        pv_pause_active = False; boost_active = False; pv_pause_start_time = None
                                        pv_pause_pending_end = None
                                        pv_pause_blocked_until = time.time() + (4 * 3600)  # 4 Stunden Sperre!

                            elif (
                                (not source_recovery_pause_eligible)
                                and not wallbox_phase_transition_active
                                and heat_policy_budget_w >= abs(GRID_START_LIMIT)
                            ):
                                if pv_pause_pending_end is None:
                                    pv_pause_pending_end = now
                                elif (now - pv_pause_pending_end).total_seconds() > PV_BOOST_DELAY:
                                    if wp_write_allowed and automatic_heat_actuation_allowed:
                                        logger.info(f"PV-Pause beendet -> Gehirn-Budget bestätigt ({heat_policy_budget_w}W über {PV_BOOST_DELAY}s).")
                                        if release_heatpump_pause(wp, wp_type, pv_pause_owner, CONF_WWW):
                                            last_wp_command_time = time.time()
                                            pv_pause_active = False; boost_active = False; pv_pause_start_time = None
                                            pv_pause_pending_end = None
                                            if pv_pause_owner == "source_recovery_heatpump":
                                                cooldown_s = source_recovery_release_cooldown_s(
                                                    heatpump_pause_request,
                                                    PV_BOOST_DELAY,
                                                    source_recovery_pre_policy_state.get("ww_cycle_min_runtime_remaining_s", 0.0),
                                                )
                                                pv_pause_blocked_until = max(pv_pause_blocked_until, time.time() + cooldown_s)

                            elif e3dc_valid and soc > 0 and soc < (PV_PAUSE_SOC - 5):
                                if wp_write_allowed:
                                    logger.warning("PV-Pause abgebrochen (SoC tief).")
                                    if release_heatpump_pause(wp, wp_type, pv_pause_owner, CONF_WWW):
                                        last_wp_command_time = time.time()
                                        pv_pause_active = False; boost_active = False; pv_pause_start_time = None
                            elif pv_pause_start_time and (time.time() - pv_pause_start_time) > pause_timeout_s:
                                if wp_write_allowed:
                                    logger.warning("PV-Pause Timeout. Sperre erneute Pause für 3 Stunden.")
                                    if release_heatpump_pause(wp, wp_type, pv_pause_owner, CONF_WWW):
                                        last_wp_command_time = time.time()
                                        pv_pause_active = False; boost_active = False; pv_pause_start_time = None
                                        pv_pause_blocked_until = time.time() + pause_restart_block_s
                            elif forecast and not source_recovery_pause_eligible:
                                gmt = time.gmtime(); now_gmt = gmt.tm_hour + gmt.tm_min / 60.0
                                peak_still_valid = False; max_future_w = 0.0; current_w = 0.0
                                for entry in forecast:
                                    h = entry['h'];
                                    if h < (now_gmt - 12): h += 24
                                    if abs(h - now_gmt) < 0.25: current_w = entry['w']
                                    if now_gmt < h <= (now_gmt + 1.5) and entry['w'] > max_future_w: max_future_w = entry['w']
                                if max_future_w >= PV_PAUSE_WATT and max_future_w > (current_w * 1.1): peak_still_valid = True

                                if not peak_still_valid:
                                    if wp_write_allowed and automatic_heat_actuation_allowed:
                                        logger.info("PV-Pause beendet (Trend entfallen).")
                                        if release_heatpump_pause(wp, wp_type, pv_pause_owner, CONF_WWW):
                                            last_wp_command_time = time.time()
                                            pv_pause_active = False; boost_active = False; pv_pause_start_time = None

                            # Hysterese: Timer abbrechen, wenn Netzbezug um 500W über Limit steigt
                            if pv_pause_active and pv_pause_pending_end is not None and grid > (GRID_START_LIMIT + 500):
                                pv_pause_pending_end = None
                            # Warmwasser sofort: der Nutzerbefehl hat Vorrang vor JEDER Pause, nicht nur vor der
                            # als Quell-Erholung etikettierten - eine PV-Prognosepause schriebe sonst WW-Modus 0
                            # mitten in den laufenden Befehl.
                            elif not boost_active and soc >= PV_PAUSE_SOC and not car_blocks_pause and not manual_ww_sofort_priority_active and time.time() > pv_pause_blocked_until:
                                peak_found = False
                                if forecast:
                                    gmt = time.gmtime(); now_gmt = gmt.tm_hour + gmt.tm_min / 60.0
                                    max_future_w = 0.0; current_w = 0.0
                                    for entry in forecast:
                                        h = entry['h'];
                                        if h < (now_gmt - 12): h += 24
                                        if abs(h - now_gmt) < 0.25: current_w = entry['w']
                                        if now_gmt < h <= (now_gmt + 1.5) and entry['w'] > max_future_w: max_future_w = entry['w']
                                    if max_future_w >= PV_PAUSE_WATT and max_future_w > (current_w * 1.1): peak_found = True

                                    if peak_found:
                                        if wp_write_allowed and automatic_heat_actuation_allowed:
                                            logger.info(f"Starte PV-Pause (Prognose > {PV_PAUSE_WATT}W).")
                                            heatpump_positive_output_blocked_this_cycle = True
                                            heatpump_positive_output_block_reasons.append(
                                                "legacy_pv_pause"
                                            )
                                            if request_heatpump_boost(wp, 1, PAUSE_SETPOINT_C, 0, CONF_WWW, owner="price", purpose="price_pause"):
                                                last_wp_command_time = time.time()
                                                heatpump_positive_signal_started_ts = 0.0
                                                heatpump_positive_signal_demand_class = "none"
                                                heatpump_positive_signal_restored_unconfirmed = False
                                                heatpump_positive_signal_start_reservation_allowed = False
                                                heatpump_positive_signal_hold_guard = {}
                                                pv_pause_active = True; boost_active = True; pv_pause_start_time = time.time()
                                                pv_pause_owner = "legacy_pv_pause"
                        elif not boost_active and not car_blocks_pause and time.time() > pv_pause_blocked_until:
                            peak_found = bool(source_recovery_pause_eligible)
                            # Warmwasser sofort: Vorrang des Nutzerbefehls auch im Rückfall auf die
                            # PV-Prognosepause - sonst startet bei gleicher Prognoselage doch eine Pause.
                            if not peak_found and not manual_ww_sofort_priority_active and soc >= PV_PAUSE_SOC and forecast:
                                gmt = time.gmtime(); now_gmt = gmt.tm_hour + gmt.tm_min / 60.0
                                max_future_w = 0.0; current_w = 0.0
                                for entry in forecast:
                                    h = entry['h'];
                                    if h < (now_gmt - 12): h += 24
                                    if abs(h - now_gmt) < 0.25: current_w = entry['w']
                                    if now_gmt < h <= (now_gmt + 1.5) and entry['w'] > max_future_w: max_future_w = entry['w']
                                if max_future_w >= PV_PAUSE_WATT and max_future_w > (current_w * 1.1): peak_found = True

                            if (
                                peak_found
                                and wp_write_allowed
                                and automatic_heat_actuation_allowed
                            ):
                                # Warmwasser sofort: ehrliche Anzeige - der Grundtext der Quell-Erholung gehört
                                # zur Quell-Erholung; eine PV-Prognosepause nennt ihren eigenen Grund.
                                pause_reason = (
                                    str(heatpump_pause_request.get("reason") or f"Prognose > {PV_PAUSE_WATT}W")
                                    if source_recovery_pause_eligible
                                    else f"Prognose > {PV_PAUSE_WATT}W"
                                )
                                logger.info(f"Starte {pause_label} ({pause_reason}).")
                                heatpump_positive_output_blocked_this_cycle = True
                                heatpump_positive_output_block_reasons.append(
                                    "source_recovery_pause"
                                    if source_recovery_pause_eligible
                                    else "legacy_pv_pause"
                                )
                                if request_heatpump_boost(wp, 1, PAUSE_SETPOINT_C, 0, CONF_WWW, owner="price", purpose="price_pause"):
                                    last_wp_command_time = time.time()
                                    heatpump_positive_signal_started_ts = 0.0
                                    heatpump_positive_signal_demand_class = "none"
                                    heatpump_positive_signal_restored_unconfirmed = False
                                    heatpump_positive_signal_start_reservation_allowed = False
                                    heatpump_positive_signal_hold_guard = {}
                                    pv_pause_active = True; boost_active = True; pv_pause_start_time = time.time()
                                    pv_pause_owner = "source_recovery_heatpump" if source_recovery_pause_eligible else "legacy_pv_pause"
                    elif (
                        pv_pause_active
                        and not source_recovery_pause_eligible
                        and (
                            PV_PAUSE_ENABLE != 1
                            or pv_pause_owner == "source_recovery_heatpump"
                            # Warmwasser sofort: ein laufender Nutzerbefehl gibt jede Pause frei, nicht nur die
                            # als Quell-Erholung etikettierte.
                            or manual_ww_sofort_priority_active
                        )
                    ):
                        source_recovery_was_owner = pv_pause_owner == "source_recovery_heatpump"
                        pause_release_succeeded = False
                        if wp_write_allowed and (automatic_heat_actuation_allowed or
                                source_recovery_was_owner and source_recovery_release["eligible"]):
                            pause_release_succeeded = release_heatpump_pause(
                                wp,
                                wp_type,
                                pv_pause_owner,
                                CONF_WWW,
                            )
                            if pause_release_succeeded:
                                last_wp_command_time = time.time()
                                if source_recovery_was_owner and source_recovery_heat_budget_override:
                                    logger.info(
                                        "Beende Quell-Erholung: %s.",
                                        source_recovery_release_reason or "Wärmebudget hat Vorrang",
                                    )
                                elif source_recovery_was_owner:
                                    logger.info(
                                        "Beende Quell-Erholung: geplanter Pausenendpunkt erreicht "
                                        "oder Quell-Erholungsauftrag beendet."
                                    )
                                else:
                                    logger.info("Beende alte PV-Pause: PV-Pause ist deaktiviert oder Storage Manager ist Besitzer der Energieverteilung.")
                            elif (time.time() - last_source_recovery_release_error_log_time) >= 60.0:
                                logger.warning("Pausenfreigabe konnte nicht geschrieben werden; Zustand bleibt aktiv.")
                                last_source_recovery_release_error_log_time = time.time()
                        if pause_release_succeeded:
                            pv_pause_active = False
                            source_recovery_pause_active = False
                            pv_pause_start_time = None
                            pv_pause_pending_end = None
                            boost_active = bool(price_boost_active or pre_pause_active)
                    if source_recovery_active_before_pause_logic and not pv_pause_active:
                        cooldown_s = source_recovery_release_cooldown_s(
                            source_recovery_pause_context or heatpump_pause_request,
                            PV_BOOST_DELAY,
                            source_recovery_pre_policy_state.get("ww_cycle_min_runtime_remaining_s", 0.0),
                        )
                        pv_pause_blocked_until = max(
                            pv_pause_blocked_until,
                            time.time() + cooldown_s,
                        )
                    if not pv_pause_active:
                        pv_pause_owner = "none"
                        source_recovery_pause_context = {}

                    source_recovery_release["active"] = bool(
                        source_recovery_release["eligible"] and not pv_pause_active)
                    if source_recovery_release["active"]:
                        price_boost_active = False

                    # PREIS BOOST
                    heat_energy_now_ts = time.time()
                    observed_price_wp_power_w, observed_price_power_known, _observed_price_accepting = heatpump_power_observation(
                        wp_data,
                        wp_status,
                    )
                    if price_boost_active and heat_policy_last_energy_ts > 0 and observed_price_power_known:
                        elapsed_h = max(0.0, heat_energy_now_ts - heat_policy_last_energy_ts) / 3600.0
                        heat_policy_boost_delivered_kwh += max(0, observed_price_wp_power_w) * elapsed_h / 1000.0
                    heat_policy_last_energy_ts = heat_energy_now_ts if price_boost_active else 0.0

                    price_action = "NONE"
                    effective_price_limit = PRICE_LIMIT
                    estimated_cop = 3.5
                    predump_heatpump_raw_active = predump_allows("heatpump")
                    predump_heatpump_targets_reached = heatpump_boost_targets_reached(
                        wp_data, at_mittel, HEIZGRENZE_TEMP, CONF_WWS, CONF_WWW, CONF_HZ,
                        config=current_config, wp_status=wp_status,
                    )
                    predump_heatpump_protect_block = bool(wq_aus < WQ_MIN_TEMP)
                    predump_heatpump_hold_active = bool(predump_heatpump_hold_until and time.time() < predump_heatpump_hold_until)
                    predump_heatpump_active = bool(
                        (predump_heatpump_raw_active or predump_heatpump_hold_active)
                        and not predump_heatpump_targets_reached
                        and not predump_heatpump_protect_block
                    )

                    # `price_boost_enable` erzeugt hier absichtlich keine
                    # aktive Preisentscheidung mehr. Allgemeine günstige oder
                    # teure Fenster werden nur im heat_intent-Shadowvertrag
                    # bewertet. Aktive BOOST-Werte dürfen weiterhin nur aus
                    # den getrennten, zentral gebundenen Negativpreis- oder
                    # Pre-Dump-Verträgen stammen.

                    market_heatpump_requested = (
                        heatpump_negative_price_release_requested(
                            market_heatpump_release
                        )
                    )
                    # Die Wärmepumpe akzeptiert den Negativpreis-Sonderpfad
                    # ausschließlich aus dem Storage-Manager-Vertrag und nur
                    # unter der zentralen Heat Policy. Der historische
                    # price_boost_plan bleibt für diesen Aktor wirkungslos.
                    market_heatpump_active = bool(
                        market_heatpump_requested
                        and heat_policy_runtime_enabled
                        and heat_price_boost_candidate_requested
                        and wp_type == 0
                    )
                    legacy_price_heatpump_active = False
                    if market_heatpump_active or predump_heatpump_active:
                        price_action = "BOOST"
                    if (
                        (not heat_policy_runtime_enabled)
                        and source_recovery_pause_allowed
                        and price_action == "BOOST"
                        and not predump_heatpump_active
                    ):
                        price_action = "NONE"
                    price_candidate_requested = bool(
                        price_action == "BOOST"
                        or price_action == "PAUSE_HIGH_PRICE"
                    )
                    if price_candidate_requested and not price_boost_active and not predump_heatpump_active:
                        price_heatpump_start_block_remaining_s = heatpump_takt_start_block(
                            WP_TAKT_PROTECT,
                            heatpump_restart_anchor_ts(
                                wp_last_pv_boost_stop_ts,
                                observation_valid=wp_compressor_observation_valid,
                                compressor_stop_ts=wp_compressor_last_stop_ts,
                            ),
                            WP_RESTART_BLOCK_MIN,
                        )
                        price_heatpump_takt_start_blocked = price_heatpump_start_block_remaining_s > 0.0
                    price_value_for_policy = _safe_float(current_price, 99.9)
                    price_valid_for_policy = current_price is not None and price_value_for_policy < 99.0
                    battery_empty_soc = _safe_float(
                        _heat_config_value(
                            current_config,
                            ("heat_price_block_empty_soc",),
                            max(5.0, min(15.0, _safe_float(MIN_SOC, 80.0) - 20.0)),
                        ),
                        10.0,
                    )
                    # Allgemeine Hochpreisfenster bleiben bis zu einem eigenen
                    # Nutzer- und Laufzeitvertrag reine Shadow-Evidenz. Der
                    # zentrale Heat-Runtime-Schalter allein autorisiert weder
                    # eine Preis-Pause noch den Abbruch eines WW-Zyklus.
                    heat_price_block_control_authorized = False
                    if (
                        heat_price_block_control_authorized
                        and price_valid_for_policy
                        and price_value_for_policy
                        >= _safe_float(PRICE_PAUSE_LIMIT, 35.0)
                        and _safe_float(soc, 0.0) <= battery_empty_soc
                    ):
                        if heat_price_block_started_ts <= 0:
                            heat_price_block_started_ts = time.time()
                    else:
                        heat_price_block_started_ts = 0.0
                    heat_policy_decision, heat_forecast_result = build_heatpump_policy_decision(
                        config=current_config,
                        now_ts=time.time(),
                        auto_mode=AUTO_MODE == 1,
                        wp=wp,
                        wp_data=wp_data,
                        wp_status=wp_status,
                        at_mittel=at_mittel,
                        heizgrenze_temp=HEIZGRENZE_TEMP,
                        conf_wws=CONF_WWS,
                        conf_hz=CONF_HZ,
                        # Die allgemeine Speicherzusage ist bei einem Marktauftrag
                        # keine ausgewiesene PV-Quelle. Das reale Startbudget
                        # und die Quellenentscheidung bleiben beim Speicher.
                        free_for_limbs_w=(0 if market_heatpump_active else heat_policy_budget_w),
                        grid_start_limit=GRID_START_LIMIT,
                        soc=soc,
                        min_soc=MIN_SOC,
                        current_price=current_price,
                        price_action=price_action,
                        price_pause_limit=PRICE_PAUSE_LIMIT,
                        price_hard_limit=PRICE_HARD_LIMIT,
                        market_heatpump_release=market_heatpump_release,
                        legacy_price_heatpump_active=legacy_price_heatpump_active,
                        predump_heatpump_active=predump_heatpump_active,
                        boost_active=boost_active,
                        price_boost_active=price_boost_active,
                        is_ww_timer_running=is_ww_timer_running,
                        ww_cycle_started_ts=wp_last_ww_cycle_start_ts,
                        source_protection_active=predump_heatpump_protect_block,
                        restart_block_remaining_s=price_heatpump_start_block_remaining_s,
                        price_block_started_ts=heat_price_block_started_ts,
                        boost_delivered_kwh=heat_policy_boost_delivered_kwh,
                        price_block_control_authorized=(
                            heat_price_block_control_authorized
                        ),
                        previous_target_state=(
                            heat_policy.TARGET_BOOST
                            if (price_boost_active or predump_heatpump_active)
                            else (
                                heat_policy.TARGET_PV_SURPLUS
                                if (boost_active and not pv_pause_active and not pre_pause_active)
                                else heat_policy.TARGET_NORMAL
                            )
                        ),
                        previous_sg_ready_state=(
                            heat_policy.SG_READY_BOOST
                            if (price_boost_active or predump_heatpump_active)
                            else (
                                heat_policy.SG_READY_PV
                                if (boost_active and not pv_pause_active and not pre_pause_active)
                                else heat_policy.SG_READY_NORMAL
                            )
                        ),
                        previous_available_budget_w=heat_policy_budget_w,
                        wp_type=wp_type,
                    )
                    heat_intent_export, heat_intent_runtime_validation = (
                        build_heat_intent_shadow_projection(
                            e3dc,
                            now_ts=time.time(),
                            heat_policy_decision=heat_policy_decision,
                        )
                    )
                    heat_runtime_actuation = heat_runtime_actuation_contract(
                        heat_policy_runtime_enabled,
                        validated_intent=heat_intent_export,
                        runtime_validation=heat_intent_runtime_validation,
                        policy_owner=heat_policy_decision.owner,
                        legacy_owner_contract=legacy_heat_automation_owner,
                        now_ts=time.time(),
                    )
                    heat_price_pilot_actuation = experimental_heat_price_runtime_contract(
                        current_config, market_heatpump_release, heat_policy_decision,
                        owner_contract=ww_timer_automation_owner, wp_type=wp_type,
                        now_ts=time.time(),
                    )
                    if heat_price_pilot_actuation.get("authorized") is True:
                        heat_runtime_actuation = heat_price_pilot_actuation
                    automatic_heat_actuation_allowed = (
                        automatic_heat_policy_actuation_allowed(
                            heat_policy_runtime_enabled,
                            heat_runtime_actuation,
                        )
                    )
                    heat_policy_target = heat_policy_decision.target_state
                    heat_policy_protected_hold = bool(
                        heat_policy_target == heat_policy.TARGET_PROTECTED
                        and heat_policy_decision.owner in ("ww_cycle", "defrost", "legionella", "hardware_protection")
                    )
                    heat_policy_allows_active_heatpump = bool(
                        heat_policy_target in (
                            heat_policy.TARGET_PV_SURPLUS,
                            heat_policy.TARGET_BOOST,
                            heat_policy.TARGET_PRE_DUMP,
                        )
                        or heat_policy_protected_hold
                    )
                    source_recovery_policy_state = source_recovery_pre_policy_state
                    if heat_policy_runtime_enabled:
                        source_recovery_policy_state = source_recovery_heat_override_state(
                            source_recovery_pause_allowed=source_recovery_pause_allowed,
                            source_recovery_pause_active=source_recovery_pause_active,
                            free_for_limbs_w=heat_policy_budget_w,
                            grid_start_limit=GRID_START_LIMIT,
                            storage_manager_owns_energy=storage_manager_owns_energy,
                            soc=soc,
                            min_soc=MIN_SOC,
                            heat_policy_decision=heat_policy_decision,
                            ww_cycle_started_ts=wp_last_ww_cycle_start_ts,
                            manual_ww_sofort_active=manual_ww_sofort_priority_active,
                            measured_pv_release=source_recovery_release["eligible"],
                            now_ts=time.time(),
                        )
                        source_recovery_heat_budget_override = bool(source_recovery_policy_state.get("override"))
                        source_recovery_budget_ready = bool(source_recovery_policy_state.get("budget_ready"))
                        if source_recovery_policy_state.get("release_reason"):
                            source_recovery_release_reason = str(source_recovery_policy_state.get("release_reason"))
                        heatpump_pause_blocks_boost = bool(source_recovery_policy_state.get("blocks_boost"))
                        source_recovery_pause_blocks_boost = heatpump_pause_blocks_boost
                        if (
                            source_recovery_heat_budget_override
                            and not wallbox_phase_transition_active
                            and pv_pause_active
                            and pv_pause_owner == "source_recovery_heatpump"
                        ):
                            pause_release_succeeded = False
                            if wp_write_allowed and automatic_heat_actuation_allowed:
                                pause_release_succeeded = release_heatpump_pause(
                                    wp,
                                    wp_type,
                                    pv_pause_owner,
                                    CONF_WWW,
                                )
                                if pause_release_succeeded:
                                    last_wp_command_time = time.time()
                                    logger.info(
                                        "Beende Quell-Erholung: %s.",
                                        source_recovery_release_reason or "Heat Policy gibt Wärme frei",
                                    )
                                elif (time.time() - last_source_recovery_release_error_log_time) >= 60.0:
                                    logger.warning("Quell-Erholung konnte nicht freigegeben werden; Wärmefreigabe wartet.")
                                    last_source_recovery_release_error_log_time = time.time()
                            if pause_release_succeeded:
                                cooldown_s = source_recovery_release_cooldown_s(
                                    heatpump_pause_request,
                                    PV_BOOST_DELAY,
                                    source_recovery_policy_state.get("ww_cycle_min_runtime_remaining_s", 0.0),
                                )
                                pv_pause_blocked_until = max(pv_pause_blocked_until, time.time() + cooldown_s)
                                pv_pause_active = False
                                source_recovery_pause_active = False
                                pv_pause_start_time = None
                                pv_pause_pending_end = None
                                pv_pause_owner = "none"
                                source_recovery_pause_context = {}
                                boost_active = bool(price_boost_active or pre_pause_active)
                            else:
                                heatpump_pause_blocks_boost = True
                                source_recovery_pause_blocks_boost = True
                    if heat_policy_runtime_enabled:
                        if heat_policy_decision.owner == "price_block":
                            price_action = "PAUSE_HIGH_PRICE"
                        elif price_action == "PAUSE_HIGH_PRICE":
                            price_action = "NONE"
                            heat_policy_price_gate_reason = heat_policy_decision.block_reason
                        elif price_action == "BOOST" and heat_policy_target not in (heat_policy.TARGET_BOOST, heat_policy.TARGET_PRE_DUMP):
                            if heat_policy_protected_hold and (price_boost_active or predump_heatpump_active):
                                heat_policy_price_gate_reason = heat_policy_decision.block_reason
                            else:
                                price_action = "NONE"
                                heat_policy_price_gate_reason = heat_policy_decision.block_reason
                        price_heatpump_start_requested = bool(
                            (
                                price_action == "BOOST"
                                and heat_policy_target in (heat_policy.TARGET_BOOST, heat_policy.TARGET_PRE_DUMP)
                            )
                            or (
                                price_action == "BOOST"
                                and heat_policy_protected_hold
                                and price_boost_active
                            )
                        )
                    else:
                        heat_policy_price_gate_reason = "Shadow only - heat_policy_runtime_enable=0"
                        price_heatpump_start_requested = bool(price_action == "BOOST")

                    if (
                        heat_policy_runtime_enabled
                        and not automatic_heat_actuation_allowed
                    ):
                        price_action = "NONE"
                        price_heatpump_start_requested = False
                        pv_boost_pending_start = None
                        heat_policy_price_gate_reason = str(
                            (heat_runtime_actuation.get("reason_codes") or [
                                "HEAT_RUNTIME_ACTUATION_NOT_AUTHORIZED"
                            ])[0]
                        )

                    # Warmwasser sofort: Solange der Nutzerbefehl aktiv ist, bewertet allein sein Vertrag die WW-Rücklesung
                    # (Karenz 60 s, ein Neubefehl, dann Abbruch) – keine zweite Rücknahmekante, kein Modus-0/1-Flattern.
                    manual_ww_sofort_owns_readback = bool(
                        wp_type == 0 and manual_ww_sofort_state.get("active")
                    )
                    if (
                        wp
                        and not luxtronik_pv_direct
                        and heatpump_positive_signal_started_ts > 0.0
                        and not heatpump_positive_signal_restored_unconfirmed
                        and not manual_ww_sofort_owns_readback
                    ):
                        heatpump_positive_signal_actuator_readback = (
                            heatpump_positive_actuator_readback(
                                {
                                    "wp": wp,
                                    "wp_type": wp_type,
                                    "wp_status": wp_status,
                                    "wp_data": wp_data,
                                    "current_config": current_config,
                                },
                                now_ts=time.time(),
                            )
                        )
                        readback_postdates_positive_edge = bool(
                            _safe_float(
                                heatpump_positive_signal_actuator_readback.get(
                                    "ts"
                                ),
                                0.0,
                            )
                            > heatpump_positive_signal_started_ts
                        )
                        if readback_postdates_positive_edge:
                            reconcile_heatpump_driver_cache_from_readback(
                                wp,
                                wp_type,
                                heatpump_positive_signal_actuator_readback,
                            )
                        if (
                            heatpump_positive_signal_actuator_readback.get(
                                "nonpositive_confirmed"
                            )
                            is True
                            and readback_postdates_positive_edge
                        ):
                            previous_signal_demand_class = (
                                heatpump_positive_signal_demand_class
                            )
                            logger.warning(
                                "Positive Wärmefreigabe physisch zurückgenommen "
                                "(%s: %s); alter Signalvertrag verfällt.",
                                heatpump_positive_signal_actuator_readback.get(
                                    "provider",
                                    "Aktor",
                                ),
                                heatpump_positive_signal_actuator_readback.get(
                                    "reason",
                                    "fresh_nonpositive_readback",
                                ),
                            )
                            heatpump_positive_signal_started_ts = 0.0
                            heatpump_positive_signal_demand_class = "none"
                            heatpump_positive_signal_restored_unconfirmed = False
                            heatpump_positive_signal_restart_budget_rearm_pending = (
                                False
                            )
                            heatpump_positive_signal_hold_guard = {}
                            heatpump_positive_signal_start_reservation_allowed = (
                                False
                            )
                            heatpump_budget_demand_active_class = "none"
                            heatpump_budget_demand_first_seen_ts = 0.0
                            heatpump_positive_signal_retry_not_before_ts = max(
                                heatpump_positive_signal_retry_not_before_ts,
                                time.time() + 60.0,
                            )
                            heatpump_positive_output_blocked_this_cycle = True
                            heatpump_positive_output_block_reasons.append(
                                "fresh_nonpositive_actuator_readback"
                            )
                            boost_active = False
                            price_boost_active = False
                            deficit_start_time = None
                            pv_boost_pending_start = None
                            cycle_actions.append({
                                "action": "positive_signal_readback_withdrawn",
                                "owner": previous_signal_demand_class,
                                "provider": (
                                    heatpump_positive_signal_actuator_readback.get(
                                        "provider",
                                        "none",
                                    )
                                ),
                                "new_start_requires_followup_budget": True,
                                "start_reservation_rearmed": False,
                            })
                            restart_revalidation[
                                "positive_signal_runtime_status"
                            ] = "fresh_nonpositive_readback_discarded"

                    # Positive Wärme-Nachfrage wird zuerst publiziert und erst
                    # mit einer danach erzeugten zentralen Wattzuteilung zur
                    # Aktorkante. Die Demand-Klasse bleibt Diagnose/Handshake;
                    # der Storage Manager ist weiterhin alleiniger Budget-Owner.
                    heatpump_positive_signal_window = (
                        build_heatpump_positive_signal_window(
                            heatpump_positive_signal_started_ts,
                            compressor_running=wp_compressor_running_now,
                            signal_readback_confirmed=(
                                not heatpump_positive_signal_restored_unconfirmed
                            ),
                            signal_hold_guard=(
                                heatpump_positive_signal_hold_guard
                            ),
                            clock_sample=control_time.sample(),
                            start_reservation_allowed=(
                                heatpump_positive_signal_start_reservation_allowed
                            ),
                            start_reservation_max_s=heatpump_start_reservation_max_s,
                            now_ts=time.time(),
                        )
                    )
                    heatpump_positive_signal_hold_guard = copy.deepcopy(
                        heatpump_positive_signal_window.get("hold_guard") or {}
                    )
                    ww_actual_raw = wp_data.get(
                        "Warmwasser_Ist",
                        wp_data.get("Warmwasser-Ist"),
                    )
                    wp_temperature_evidence_fresh = bool(
                        wp_status.get("valid") is True
                        and wp_status.get("source_fresh") is True
                    )
                    ww_actual_valid = bool(
                        wp_temperature_evidence_fresh
                        and not isinstance(ww_actual_raw, bool)
                        and isinstance(ww_actual_raw, (int, float))
                        and math.isfinite(float(ww_actual_raw))
                    )
                    ww_deadband_c = max(
                        0.1,
                        _safe_float(
                            current_config.get(
                                "heat_policy_temperature_deadband_c"
                            ),
                            0.2,
                        ),
                    )
                    manual_ww_target_c = (
                        CONF_WWS if at_mittel > HEIZGRENZE_TEMP else CONF_WWW
                    )
                    # Warmwasser sofort: der Nutzerbefehl senkt nie einen aktiven Timer-Sollwert.
                    if WW_TIMER_ENABLE and ww_timer_target_c is not None:
                        manual_ww_target_c = max(
                            _safe_float(manual_ww_target_c, 0.0),
                            _safe_float(ww_timer_target_c, 0.0),
                        )
                    existing_ww_signal = bool(
                        heatpump_positive_signal_window.get("active") is True
                        and heatpump_positive_signal_demand_class.startswith(
                            "ww_"
                        )
                    )
                    manual_ww_demand = bool(
                        manual_ww_active
                        and (
                            (
                                ww_actual_valid
                                and float(ww_actual_raw)
                                < float(manual_ww_target_c) - ww_deadband_c
                            )
                            or (
                                not ww_actual_valid
                                and existing_ww_signal
                                and heatpump_positive_signal_window.get(
                                    "minimum_signal_hold_active"
                                )
                                is True
                            )
                        )
                    )
                    timer_ww_demand = bool(
                        WW_TIMER_ENABLE
                        and ww_timer_target_c is not None
                        and (
                            (
                                ww_actual_valid
                                and float(ww_actual_raw)
                                < float(ww_timer_target_c) - ww_deadband_c
                            )
                            or (
                                not ww_actual_valid
                                and existing_ww_signal
                                and heatpump_positive_signal_window.get(
                                    "minimum_signal_hold_active"
                                )
                                is True
                            )
                        )
                    )
                    pv_temperature = _heat_policy_temperature_context(
                        current_config,
                        wp_data,
                        at_mittel,
                        HEIZGRENZE_TEMP,
                        CONF_WWS,
                        CONF_HZ,
                        wp_status=wp_status,
                    )
                    pv_temperature_demand = bool(
                        wp_temperature_evidence_fresh
                        and pv_temperature.get("temperature_valid")
                        and pv_temperature.get("temperature_max_c") is not None
                        and _safe_float(
                            pv_temperature.get("temperature_c"),
                            0.0,
                        )
                        < _safe_float(
                            pv_temperature.get("temperature_max_c"),
                            0.0,
                        )
                        - ww_deadband_c
                    )
                    # Warmwasser sofort an SG-Kontakten (Stiebel-ISG, Shelly, Dimplex) und
                    # bei iDM: Der Nutzerbefehl startet über den zentralen Startweg mit
                    # Besitzer „manual“, ohne PV-/Speicherbudget (siehe START WARMWASSER
                    # SOFORT). Der Luxtronik-Weg hat seinen eigenen Vertrag.
                    manual_ww_central_actuator = manual_ww_central_actuator_for(wp, wp_type)
                    # Ein Warmwasser-Zyklus je Befehl: Hat der über den zentralen Startweg
                    # gestartete Befehl sein Ziel erreicht, endet er (Flag entfernt), auch
                    # wenn inzwischen ein anderer Besitzer, etwa ein Pre-Dump, das
                    # Signalfenster hält. Ziel erreicht gilt nur mit gültigem Warmwasser-Ist.
                    if manual_ww_central_actuator and manual_ww_central_started_flag_ts > 0.0:
                        try:
                            manual_ww_flag_mtime = float(
                                os.path.getmtime("/var/www/html/ramdisk/manual_ww_boost.flag")
                            )
                        except OSError:
                            manual_ww_flag_mtime = 0.0
                        if manual_ww_flag_mtime != manual_ww_central_started_flag_ts:
                            # Flag abgelaufen, vom Nutzer entfernt oder neuer Befehl.
                            manual_ww_central_started_flag_ts = 0.0
                        elif (
                            manual_ww_active
                            and ww_actual_valid
                            and float(ww_actual_raw)
                            >= float(manual_ww_target_c) - ww_deadband_c
                        ):
                            try:
                                os.remove("/var/www/html/ramdisk/manual_ww_boost.flag")
                            except OSError:
                                pass
                            manual_ww_central_started_flag_ts = 0.0
                            manual_ww_central_last_end = "target_reached"
                            manual_ww_active = False
                            manual_ww_demand = False
                            logger.info("Warmwasser sofort beendet: Zieltemperatur erreicht.")
                            cycle_actions.append({
                                "action": "manual_ww_sofort_end",
                                "owner": "manual_ww_sofort",
                                "reason": "target_reached",
                            })
                    manual_ww_central_priority = bool(
                        manual_ww_central_actuator
                        and (
                            manual_ww_active
                            or heatpump_positive_signal_demand_class
                            == "ww_immediate_manual"
                        )
                    )
                    if manual_ww_demand:
                        heatpump_budget_demand_class = "ww_immediate_manual"
                        heatpump_budget_demand_target_c = manual_ww_target_c
                    elif (
                        predump_heatpump_active
                        and not predump_heatpump_targets_reached
                        and not predump_heatpump_protect_block
                        and pv_temperature_demand
                    ):
                        heatpump_budget_demand_class = "pre_dump"
                    elif price_heatpump_start_requested and pv_temperature_demand:
                        heatpump_budget_demand_class = (
                            "market_price"
                            if market_heatpump_active
                            else "price"
                        )
                    elif (
                        AUTO_MODE == 1
                        and not luxtronik_pv_direct
                        and pv_temperature_demand
                    ):
                        heatpump_budget_demand_class = "pv_surplus"
                        heatpump_budget_demand_target_c = (
                            CONF_WWS if at_mittel > HEIZGRENZE_TEMP else CONF_HZ
                        )
                    elif timer_ww_demand:
                        heatpump_budget_demand_class = (
                            "ww_timer_comfort"
                            if ww_timer_window_active
                            else "ww_timer_eco"
                        )
                        heatpump_budget_demand_target_c = ww_timer_target_c


                    if (
                        not luxtronik_pv_direct
                        and heatpump_positive_signal_window.get("active") is True
                        and heatpump_budget_demand_class != "none"
                        and heatpump_budget_demand_class
                        != heatpump_positive_signal_demand_class
                    ):
                        previous_signal_demand_class = (
                            heatpump_positive_signal_demand_class
                        )
                        heatpump_positive_signal_demand_class = (
                            heatpump_budget_demand_class
                        )
                        signal_owner_is_ww = (
                            heatpump_positive_signal_demand_class.startswith(
                                "ww_"
                            )
                        )
                        boost_active = not signal_owner_is_ww
                        price_boost_active = bool(
                            heatpump_positive_signal_demand_class
                            in {"pre_dump", "market_price", "price"}
                        )
                        cycle_actions.append({
                            "action": "positive_signal_owner_transition",
                            "from": previous_signal_demand_class,
                            "to": heatpump_positive_signal_demand_class,
                            "signal_restarted": False,
                            "start_reservation_rearmed": False,
                        })

                    if luxtronik_pv_direct:
                        heatpump_pv_state, heatpump_pv_contract, heatpump_pv_output = luxtronik_pv_contract_cycle(
                            locals(), heatpump_pv_state, clock_sample=control_time.sample(),
                        )

                    heatpump_start_rearm_request = heatpump_start_rearm_readiness(locals(), now_ts=time.time())
                    if heatpump_start_rearm_request.get("active") is True:
                        heatpump_positive_output_blocked_this_cycle = True
                        heatpump_positive_output_block_reasons.append("heatpump_start_rearm_pending")
                        heatpump_budget_demand_active_class = "none"
                        heatpump_budget_demand_first_seen_ts = 0.0

                    if (
                        heatpump_budget_demand_class
                        != heatpump_budget_demand_active_class
                    ):
                        heatpump_budget_demand_active_class = (
                            heatpump_budget_demand_class
                        )
                        heatpump_budget_demand_first_seen_ts = (
                            time.time()
                            if heatpump_budget_demand_class != "none"
                            else 0.0
                        )

                    heatpump_pv_start_qualified = False
                    prospective_start_contract = (wb_budget_data.get("consumer_budget_contract") or {}).get("prospective_start_allocations")
                    prospective_start_active = isinstance(prospective_start_contract, dict)
                    if heatpump_budget_demand_class == "pv_surplus" and not luxtronik_pv_direct and prospective_start_active:
                        prospective_capacity_w = heatpump_prospective_start_capacity(
                            wb_budget_data, now_ts=time.time(),
                        )
                        prequalification_ready = heatpump_budget_request_readiness(locals()).get("ready") is True
                        if (prequalification_ready and prospective_capacity_w is not None
                                and prospective_capacity_w >= abs(_safe_int(GRID_START_LIMIT, -3500))
                                and not wallbox_phase_transition_active):
                            if pv_boost_pending_start is None:
                                pv_boost_pending_start = now
                            heatpump_pv_start_qualified = (now - pv_boost_pending_start).total_seconds() > PV_BOOST_DELAY
                        else:
                            pv_boost_pending_start = None

                    central_heatpump_start_budget_gate = (
                        build_central_heatpump_start_budget_gate(
                            storage_budget_source_contract,
                            heatpump_budget_w,
                            max(0, abs(_safe_int(GRID_START_LIMIT, -3500))),
                            demand_class=heatpump_budget_demand_class,
                            demand_first_seen_ts=(
                                heatpump_budget_demand_first_seen_ts
                            ),
                            projected_boost_permission=(
                                central_heatpump_boost_permission_active
                                if wp_type == 0
                                else None
                            ),
                            now_ts=time.time(),
                        )
                    )
                    # Warmwasser sofort braucht wie der PV- und Preis-Boost ein frisches,
                    # gebundenes Speicher-Budget (dasselbe Kriterium des zentralen
                    # Starttors), aber keine Budgethöhe. Eine Lücke darin wird wie eine
                    # E3DC-Datenlücke verfolgt.
                    manual_ww_budget_fresh = bool(
                        "HEATPUMP_CENTRAL_BUDGET_NOT_FRESH_BOUND"
                        not in (central_heatpump_start_budget_gate.get("blockers") or [])
                    )
                    manual_ww_budget_gap = e3dc_live_gap_update(
                        manual_ww_budget_gap,
                        valid=manual_ww_budget_fresh,
                        clock_sample=control_time.sample(),
                    )
                    heat_demand_owner_allowed = (
                        automatic_heat_demand_actuation_allowed(
                            heatpump_budget_demand_class,
                            policy_actuation_allowed=(
                                automatic_heat_actuation_allowed
                            ),
                            ww_timer_owner_contract=(
                                ww_timer_automation_owner
                            ),
                            now_ts=time.time(),
                        )
                    )
                    automatic_soc_start_allowed = bool(
                        (heatpump_budget_demand_class in ("pre_dump", "ww_immediate_manual")
                         and not heatpump_soc_state["below_stop_threshold"])
                        or heatpump_soc_state["start_allowed"])
                    if heatpump_soc_state["below_stop_threshold"]:
                        automatic_soc_start_allowed = False
                    central_heatpump_start_budget_gate["soc"] = dict(heatpump_soc_state)
                    automatic_heat_foreign_lock = heatpump_foreign_start_lock(
                        wp, wp_type, wp_data, wp_status,
                        own_pause=bool(pre_pause_active or pv_pause_active),
                        automatic=True, now_ts=time.time(),
                    )
                    automatic_heat_restart_left_s = heatpump_takt_start_block(
                        WP_TAKT_PROTECT,
                        heatpump_restart_anchor_ts(
                            wp_last_pv_boost_stop_ts,
                            observation_valid=wp_compressor_observation_valid,
                            compressor_stop_ts=wp_compressor_last_stop_ts,
                        ),
                        WP_RESTART_BLOCK_MIN,
                    )
                    if automatic_heat_foreign_lock in (
                        "shelly_pause_contact_off", "dimplex_sg_red",
                    ):
                        if (not automatic_heat_foreign_lock_seen
                                and automatic_heat_foreign_sg_release_confirmed
                                and not manual_ww_active
                                and isinstance(wp, ShellyHeatpump)
                                and (wp.sg_state is True or wp.last_live_sg_state is True)):
                            # Nur das eigene SG-Angebot zurücknehmen. set_boost(0)
                            # würde den fremden Pause-Kontakt wieder einschalten.
                            automatic_heat_foreign_sg_release_requested_this_process = True
                            automatic_heat_foreign_sg_release_confirmed = bool(
                                wp_write_allowed and wp.release_sg_contact("foreign_pause_contact_off")
                            )
                            if automatic_heat_foreign_sg_release_confirmed:
                                automatic_heat_foreign_sg_release_requested_this_process = False
                                last_wp_command_time = time.time()
                                # Bestätigte Befehlsrücknahme ist kein
                                # gemessener Verdichterstopp.
                                wp_last_pv_boost_stop_ts = time.time()
                            else:
                                logger.warning(
                                    "Fremde Wärmepumpensperre: SG-Rücknahme nicht bestätigt; "
                                    "keine neue automatische Freigabe."
                                )
                        automatic_heat_foreign_lock_seen = True
                        if (automatic_heat_foreign_sg_configured
                                and not (wp.last_live_sg_state is False
                                         and 0.0 <= time.time() - _safe_float(wp.last_live_sg_ts, 0.0) <= 90.0)):
                            # Auch eine gesehene Sperre ohne lesbaren SG-Zustand
                            # bleibt offen, bis die Rücklesung SG-Aus bestätigt.
                            automatic_heat_foreign_sg_release_confirmed = False
                    elif not automatic_heat_foreign_lock and automatic_heat_foreign_lock_seen:
                        automatic_heat_foreign_lock_seen = False
                        # Nur automatische Neustarts qualifizieren neu. Der
                        # Nutzerknopf behält seinen eigenen unveränderten Pfad.
                        automatic_heat_foreign_restart_not_before_ts = max(
                            automatic_heat_foreign_restart_not_before_ts,
                            time.time() + automatic_heat_restart_left_s + max(0.0, PV_BOOST_DELAY),
                        )
                    if (not automatic_heat_foreign_sg_release_confirmed
                            and automatic_heat_foreign_sg_configured
                            and wp.last_live_sg_state is False
                            and 0.0 <= time.time() - _safe_float(wp.last_live_sg_ts, 0.0) <= 90.0):
                        automatic_heat_foreign_sg_release_confirmed = True
                        automatic_heat_foreign_lock_seen = True
                        if automatic_heat_foreign_sg_release_requested_this_process:
                            # Nur die Quittung einer hier angeforderten Rücknahme
                            # gehört in den gemeinsamen Befehls-Stoppanker.
                            wp_last_pv_boost_stop_ts = time.time()
                        automatic_heat_foreign_sg_release_requested_this_process = False
                        # Neustartprüfung schützt automatische Starts; sie erzeugt
                        # keinen neuen Stoppanker für den unveränderten Nutzerknopf.
                        automatic_heat_foreign_restart_not_before_ts = max(
                            automatic_heat_foreign_restart_not_before_ts,
                            time.time() + heatpump_takt_start_block(
                                WP_TAKT_PROTECT, time.time(), WP_RESTART_BLOCK_MIN,
                            ) + max(0.0, PV_BOOST_DELAY),
                        )
                    automatic_heat_foreign_start_floor_ts = automatic_heat_foreign_restart_not_before_ts
                    if heatpump_budget_demand_class == "pv_surplus" and automatic_heat_foreign_start_floor_ts > 0:
                        # Der PV-Pfad verdient seine eigene Qualifikation erst
                        # nach dem Wiederanlaufende; sie zählt hier nicht doppelt.
                        automatic_heat_foreign_start_floor_ts -= max(0.0, PV_BOOST_DELAY)
                    automatic_heat_start_allowed = bool(
                        automatic_soc_start_allowed
                        and not automatic_heat_foreign_lock
                        and not automatic_heat_foreign_lock_seen
                        and automatic_heat_foreign_sg_release_confirmed
                        and automatic_heat_restart_left_s <= 0.0
                        and time.time() >= automatic_heat_foreign_start_floor_ts
                        and heat_demand_owner_allowed
                        and central_heatpump_start_budget_gate.get("allowed")
                        is True
                        and not heatpump_positive_output_blocked_this_cycle
                        and time.time()
                        >= heatpump_positive_signal_retry_not_before_ts
                    )
                    central_heatpump_start_budget_gate[
                        "retry_not_before_ts"
                    ] = heatpump_positive_signal_retry_not_before_ts
                    central_heatpump_start_budget_gate["retry_blocked"] = bool(
                        time.time()
                        < heatpump_positive_signal_retry_not_before_ts
                    )
                    central_heatpump_command_cap_w = (
                        bound_central_heatpump_command_cap_w(
                            storage_budget_source_contract,
                            heatpump_budget_w,
                            now_ts=time.time(),
                        )
                    )
                    if heatpump_positive_output_blocked_this_cycle:
                        automatic_heat_start_allowed = False
                        central_heatpump_command_cap_w = 0
                        central_heatpump_start_budget_gate[
                            "positive_output_cycle_blocked"
                        ] = True

                    (
                        running_heatpump_observed_w,
                        running_heatpump_power_known,
                        _running_heatpump_accepting,
                    ) = heatpump_power_observation(wp_data, wp_status)
                    running_heatpump_accounting_valid = bool(
                        wp_compressor_running_now
                        and running_heatpump_power_known
                        and wp_temperature_evidence_fresh
                    )
                    running_heatpump_accounting_w = max(
                        0,
                        _safe_int(running_heatpump_observed_w, 0),
                        max(0, _safe_int(heatpump_running_commitment_w, 0)),
                    )
                    running_heatpump_budget_tolerance_w = max(
                        50,
                        min(
                            500,
                            _safe_int(
                                current_config.get(
                                    "consumer_offer_acceptance_tolerance_w"
                                ),
                                250,
                            ),
                        ),
                    )
                    central_heatpump_effective_budget_w = max(
                        0,
                        _safe_int(central_heatpump_command_cap_w, 0),
                    )
                    central_heatpump_effective_budget_source = (
                        "command_allocation"
                        if central_heatpump_effective_budget_w > 0
                        else "none"
                    )
                    if (
                        wp_type == 0
                        and budget_is_fresh
                        and running_heatpump_accounting_valid
                        and type(heatpump_accounting_budget_w) is int
                        and heatpump_accounting_budget_w > 0
                        and abs(
                            heatpump_accounting_budget_w
                            - running_heatpump_accounting_w
                        )
                        <= running_heatpump_budget_tolerance_w
                    ):
                        # Eine laufende Modbus-Wärmepumpe benötigt keinen
                        # erneuten Start-Command. Ihre frisch gemessene und im
                        # zentralen Vertrag bestätigte Accounting-Leistung bleibt
                        # dennoch ein autorisiertes Wärme-Teilbudget.
                        central_heatpump_effective_budget_w = (
                            heatpump_accounting_budget_w
                        )
                        central_heatpump_effective_budget_source = (
                            "accepted_running_accounting"
                        )

                    luxtronik_ww_runtime_contract = (
                        luxtronik_ww_runtime_state(wp_status, wp_data)
                    )
                    luxtronik_operating_stage_contract = (
                        luxtronik_operating_stage(
                            wp_status,
                            wp_data,
                            compressor_observation_valid=(
                                wp_compressor_observation_valid
                            ),
                        )
                        if wp_type == 0
                        else luxtronik_operating_stage_contract
                    )
                    luxtronik_ww_budget_demand_active = bool(
                        wp_type == 0
                        and at_mittel > HEIZGRENZE_TEMP
                        and str(
                            heatpump_budget_demand_class or "none"
                        ).strip().casefold()
                        in {
                            "pv_surplus",
                            "pre_dump",
                            "market_price",
                            "price",
                        }
                    )
                    luxtronik_ww_required_start_w = max(
                        1,
                        _safe_int(
                            central_heatpump_start_budget_gate.get(
                                "required_start_w"
                            ),
                            abs(_safe_int(GRID_START_LIMIT, -3500)),
                        ),
                    )
                    luxtronik_ww_fresh_start_budget = (
                        luxtronik_ww_fresh_start_budget_allowed(
                            luxtronik_ww_budget_demand_active,
                            central_heatpump_command_cap_w,
                            luxtronik_ww_required_start_w,
                            central_heatpump_boost_permission_active,
                            central_heatpump_start_budget_gate,
                        )
                    )
                    luxtronik_ww_budget_loss_guard_state = (
                        luxtronik_ww_budget_loss_guard(
                            luxtronik_ww_budget_loss_guard_state,
                            demand_active=(
                                luxtronik_ww_budget_demand_active
                            ),
                            signal_active=bool(
                                heatpump_positive_signal_started_ts > 0.0
                                or boost_active
                            ),
                            fresh_start_budget=(
                                luxtronik_ww_fresh_start_budget
                            ),
                            runtime_state=(
                                luxtronik_ww_runtime_contract.get("state")
                            ),
                            duration_s=max(
                                1.0,
                                _safe_float(STOP_DELAY_MINUTES, 10.0)
                                * 60.0,
                            ),
                            signal_release_allowed=bool(
                                heatpump_positive_signal_window.get(
                                    "normal_release_allowed"
                                )
                                is True
                            ),
                            clock_sample=control_time.sample(),
                        )
                    )
                    luxtronik_ww_budget_loss_blocked_until_fresh_budget = bool(
                        luxtronik_ww_budget_loss_guard_state.get("blocked")
                        is True
                    )
                    luxtronik_ww_budget_loss_effective_block = bool(
                        luxtronik_ww_budget_loss_guard_state.get(
                            "effective_block"
                        )
                        is True
                    )
                    if luxtronik_ww_budget_loss_effective_block:
                        heatpump_positive_output_blocked_this_cycle = True
                        if (
                            "luxtronik_ww_start_budget_expired"
                            not in heatpump_positive_output_block_reasons
                        ):
                            heatpump_positive_output_block_reasons.append(
                                "luxtronik_ww_start_budget_expired"
                            )
                        automatic_heat_start_allowed = False
                        central_heatpump_command_cap_w = 0
                        central_heatpump_start_budget_gate[
                            "luxtronik_ww_start_budget_expired"
                        ] = True

                    # Nach der aktortypisierten Startlease endet nur die volle
                    # ungenutzte Reserve (SG-Ready 150 s, Modbus direkt 25 s).
                    # Das positive Signal bleibt bis zum Ende des Bedarfs und
                    # mindestens 600 s bestehen. Ein später Verdichterstart
                    # wird über seine frische Istleistung zentral abgerechnet.
                    heatpump_signal_typed_protection_stop = bool(
                        heat_policy_decision is not None
                        and heat_policy_decision.owner
                        in ("hardware_protection", "source_protection")
                    )
                    heatpump_signal_independent_safety_stop = bool(
                        heatpump_grid_safety_stop
                        or heatpump_signal_typed_protection_stop
                        or heatpump_emergency_veto == "emergency_power"
                    )
                    if (heatpump_signal_independent_safety_stop
                            or _safe_int(wp_data.get("Betriebsart"), -1) == 3):
                        heatpump_soc_state["hold_active"] = False
                        heatpump_soc_state["overridden_by"] = (
                            "grid_safety_stop" if heatpump_grid_safety_stop else
                            "hardware_or_source_protection" if heatpump_signal_typed_protection_stop else
                            "emergency_power" if heatpump_emergency_veto == "emergency_power" else "evu_or_external_lock")
                    heatpump_positive_actuator_permission = (
                        bool(
                            heatpump_boost_permission_active
                            and heatpump_positive_signal_started_ts > 0.0
                            and heatpump_positive_actuator_permission_active(
                                heatpump_positive_signal_window,
                                heatpump_budget_demand_class,
                                safety_stop=(
                                    heatpump_signal_independent_safety_stop
                                ),
                            )
                        )
                    )
                    if heatpump_signal_independent_safety_stop:
                        heatpump_positive_output_blocked_this_cycle = True
                        heatpump_positive_output_block_reasons.append(
                            "independent_safety_or_manufacturer_stop"
                        )
                        # Ein im Safety-Zyklus gebildetes Budget darf nach dem
                        # OFF weder einen zweiten Positivbefehl noch iDM-Reg-74
                        # wieder öffnen. Nach Freigabe beginnt der reguläre
                        # Demand->Folgebudget-Handshake neu.
                        automatic_heat_start_allowed = False
                        central_heatpump_command_cap_w = 0
                        heatpump_budget_demand_active_class = "none"
                        heatpump_budget_demand_first_seen_ts = 0.0
                        central_heatpump_start_budget_gate[
                            "independent_safety_blocked"
                        ] = True
                    heatpump_signal_manufacturer_cycle_hold = bool(
                        heat_policy_protected_hold
                        and heat_policy_decision is not None
                        and heat_policy_decision.owner
                        in ("ww_cycle", "defrost", "legionella")
                    )
                    heatpump_signal_demand_ended = bool(
                        heatpump_budget_demand_class == "none"
                        and not heatpump_signal_manufacturer_cycle_hold
                        # Der direkte PV-Vertrag hält sein Sollwertangebot unabhängig
                        # von Startreserve und Verdichterlauf bis zum Speicherentzug.
                        and not (
                            luxtronik_pv_direct
                            and heatpump_pv_contract.get("control_mode") == "measured"
                            and heatpump_pv_output.get("keep")
                            and not source_recovery_pause_blocks_boost
                        )
                    )
                    # Momentaufnahme vor der Rücknahme: spätere Kanalprojektionen
                    # dürfen die entscheidenden Eingänge nicht verdecken.
                    heatpump_pv_hold_reason = (
                        "independent_safety_stop" if heatpump_signal_independent_safety_stop
                        else "not_direct_pv" if not luxtronik_pv_direct
                        else "not_measured" if heatpump_pv_contract.get("control_mode") != "measured"
                        else "source_recovery_pause" if source_recovery_pause_blocks_boost
                        else "pv_withdrawal" if heatpump_pv_output.get("withdraw")
                        else "measured_pv_offer_held_forecast_covers_curve"
                        if heatpump_pv_output.get("keep") and heatpump_pv_output.get("curve_forecast_hold")
                        else "measured_pv_offer_held_waiting_for_compressor"
                        if heatpump_pv_output.get("keep") and not wp_compressor_running_now
                        else "measured_pv_offer_held" if heatpump_pv_output.get("keep")
                        else "no_outstanding_pv_offer"
                    )
                    heatpump_pv_hold_decision = {
                        "ts": time.time(),
                        "scope": "typed_demand_release",
                        "reason": heatpump_pv_hold_reason,
                        "curve_forecast": copy.deepcopy(heatpump_pv_output.get("curve_forecast")),
                        "direct": bool(luxtronik_pv_direct),
                        "control_mode": heatpump_pv_contract.get("control_mode"),
                        "keep": heatpump_pv_output.get("keep"),
                        "withdraw": heatpump_pv_output.get("withdraw"),
                        "contract_reason": heatpump_pv_output.get("reason"),
                        "command_confirmed": (heatpump_pv_contract.get("command") or {}).get("confirmed"),
                        "source_recovery_blocks": bool(source_recovery_pause_blocks_boost),
                        "demand_class": heatpump_budget_demand_class,
                        "demand_ended": bool(heatpump_signal_demand_ended),
                        "normal_release_allowed": heatpump_positive_signal_window.get("normal_release_allowed"),
                        "policy_runtime_enabled": bool(heat_policy_runtime_enabled),
                        "policy_target": getattr(heat_policy_decision, "target_state", None),
                        "policy_owner": getattr(heat_policy_decision, "owner", None),
                        "policy_reason": getattr(heat_policy_decision, "block_reason", None),
                    }
                    # Warmwasser sofort (zentraler Startweg) folgt denselben Regeln wie der
                    # manuelle Direkt-Boost: In einer E3DC-Datenlücke wird das Signal
                    # höchstens 5 min gehalten und dann zurückgenommen; bei Notstrom-/
                    # Inselbetrieb sofort. Ein nicht mehr
                    # frisches Speicher-Budget gilt wie eine Datenlücke (höchstens 5 min
                    # halten). Der Befehl bleibt in allen Fällen angefordert.
                    manual_ww_window_active = bool(
                        manual_ww_central_actuator
                        and heatpump_positive_signal_window.get("active") is True
                        and heatpump_positive_signal_demand_class == "ww_immediate_manual"
                    )
                    manual_ww_gap_stop = bool(
                        manual_ww_window_active
                        and manual_direct_boost_gap_action(
                            {"state": "running"},
                            e3dc_valid=e3dc_valid,
                            gap_elapsed_s=e3dc_live_gap.get("elapsed_s"),
                        )
                        == "stop"
                    )
                    manual_ww_budget_stop = bool(
                        manual_ww_window_active
                        and manual_direct_boost_gap_action(
                            {"state": "running"},
                            e3dc_valid=manual_ww_budget_gap.get("valid") is True,
                            gap_elapsed_s=manual_ww_budget_gap.get("elapsed_s"),
                        )
                        == "stop"
                    )
                    manual_ww_emergency_stop = bool(
                        manual_ww_window_active and heatpump_emergency_veto
                    )
                    manual_ww_protective_stop = bool(
                        manual_ww_gap_stop or manual_ww_budget_stop or manual_ww_emergency_stop
                    )
                    if (
                        heatpump_positive_signal_window.get("active") is True
                        and (
                            heatpump_signal_independent_safety_stop
                            or heatpump_soc_stop
                            or (
                                heatpump_signal_demand_ended
                                and heatpump_positive_signal_window.get(
                                    "normal_release_allowed"
                                )
                                is True
                            )
                            or manual_ww_protective_stop
                        )
                        and wp_write_allowed
                        and wp
                    ):
                        heatpump_positive_output_blocked_this_cycle = True
                        heatpump_positive_output_block_reasons.append(
                            "independent_safety_stop"
                            if heatpump_signal_independent_safety_stop
                            else "soc_below_stop_threshold" if heatpump_soc_stop
                            else "manual_emergency_power_stop"
                            if manual_ww_emergency_stop
                            else "manual_e3dc_gap_withdrawn"
                            if manual_ww_gap_stop
                            else "manual_storage_budget_stale_withdrawn"
                            if manual_ww_budget_stop
                            else "typed_demand_ended"
                        )
                        automatic_heat_start_allowed = False
                        central_heatpump_command_cap_w = 0
                        # Die Rücknahme entfernt ausschließlich das eigene
                        # Angebot. Trägt der WW-Kanal erkennbar den Auftrag des
                        # normalen Timers, bleibt er unangetastet; sonst stellt
                        # ihn die Mismatch-Korrektur Sekunden später wieder her
                        # und jeder dieser Schreibvorgänge startet kurz WW.
                        _ww_withdrawal_scope = ww_release_withdrawal_scope_contract(
                            independent_safety_stop=bool(
                                heatpump_signal_independent_safety_stop
                                or manual_ww_protective_stop or heatpump_soc_stop
                            ),
                            timer_enabled=bool(
                                wp_type == 0
                                and WW_TIMER_ENABLE
                                and ww_timer_target_c is not None
                            ),
                            timer_target_c=ww_timer_target_c,
                            live_ww_mode=(wp_status or {}).get("WW_Mode"),
                            live_ww_setpoint=(wp_status or {}).get(
                                "WW_Setpoint"
                            ),
                            status_valid=bool((wp_status or {}).get("valid")),
                        )
                        heatpump_ww_withdrawal_scope = dict(
                            _ww_withdrawal_scope
                        )
                        # Protokolliert wird nur, was tatsächlich endet: ein eigenes
                        # Freigabesignal (Nachfrageklasse gesetzt), eine WW-Rücknahme oder
                        # eine Schutzschranke. Hält allein der normale WW-Timer den Kanal,
                        # endet nichts; die Zeile bliebe sonst ein Rauschen im 5-min-Takt.
                        _release_ends_own_signal = bool(
                            heatpump_signal_independent_safety_stop
                            or manual_ww_protective_stop
                            or str(heatpump_positive_signal_demand_class or "none") != "none"
                            or _ww_withdrawal_scope.get("touch_ww") is not False
                        )
                        _released_manual_ww = bool(
                            heatpump_positive_signal_demand_class == "ww_immediate_manual"
                        )
                        if request_heatpump_boost(wp,
                            0,
                            None,
                            _ww_withdrawal_scope.get("ww_mode"),
                            CONF_WWW, owner="release"):
                            # Bestätigt die Annahme der Absicht, nicht den Busvollzug.
                            if _release_ends_own_signal:
                                heatpump_pv_last_signal_release = dict(
                                    heatpump_pv_hold_decision,
                                    release_reason=heatpump_positive_output_block_reasons[-1],
                                    intent_accepted=True,
                                )
                            if _released_manual_ww:
                                # Warmwasser sofort (zentraler Startweg): Der Hardware-/
                                # Quellenschutz beendet den Befehl (Flag entfernt), ebenso
                                # vorher das erreichte Ziel (siehe oben); die übrigen
                                # Schutzstopps unterbrechen ihn nur.
                                if heatpump_signal_typed_protection_stop:
                                    try:
                                        os.remove("/var/www/html/ramdisk/manual_ww_boost.flag")
                                    except OSError:
                                        pass
                                    manual_ww_active = False
                                    manual_ww_central_started_flag_ts = 0.0
                                    _manual_ww_end_reason = "hardware_or_source_protection"
                                    logger.warning(
                                        "Warmwasser sofort abgebrochen: Hardware-/Quellenschutz der Wärmepumpe."
                                    )
                                elif manual_ww_emergency_stop:
                                    _manual_ww_end_reason = "emergency_power_veto"
                                    logger.warning(
                                        "Warmwasser sofort unterbrochen: Notstrom-/Inselbetrieb "
                                        "(%s); der Befehl bleibt angefordert.",
                                        heatpump_emergency_veto,
                                    )
                                elif heatpump_signal_independent_safety_stop:
                                    _manual_ww_end_reason = "independent_safety_stop"
                                    logger.warning(
                                        "Warmwasser sofort unterbrochen: unabhängige Sicherheitsschranke "
                                        "(SoC oder Netzbezug); Neustart frühestens nach der "
                                        "Wiedereinschaltsperre, solange der Befehl gilt."
                                    )
                                elif manual_ww_gap_stop:
                                    _manual_ww_end_reason = "e3dc_live_gap"
                                    logger.warning(
                                        "Warmwasser sofort unterbrochen: keine gültigen E3DC-Livedaten (%s); "
                                        "der Befehl bleibt angefordert.",
                                        "Dauer unbekannt"
                                        if e3dc_live_gap.get("elapsed_s") is None
                                        else "seit %.0f s" % _safe_float(e3dc_live_gap.get("elapsed_s"), 0.0),
                                    )
                                elif manual_ww_budget_stop:
                                    _manual_ww_end_reason = "storage_budget_stale"
                                    logger.warning(
                                        "Warmwasser sofort unterbrochen: kein frisches Speicher-Budget (%s); "
                                        "der Befehl bleibt angefordert.",
                                        "Dauer unbekannt"
                                        if manual_ww_budget_gap.get("elapsed_s") is None
                                        else "seit %.0f s" % _safe_float(manual_ww_budget_gap.get("elapsed_s"), 0.0),
                                    )
                                elif manual_ww_active:
                                    _manual_ww_end_reason = "ww_actual_invalid"
                                    logger.info(
                                        "Warmwasser sofort unterbrochen: Warmwasser-Ist nicht gültig; "
                                        "der Befehl bleibt angefordert."
                                    )
                                else:
                                    _manual_ww_end_reason = manual_ww_central_last_end or "expired_or_user_stop"
                                    logger.info(
                                        "Warmwasser sofort: Freigabe zurückgenommen (%s).",
                                        "Zieltemperatur erreicht"
                                        if _manual_ww_end_reason == "target_reached"
                                        else "Dauer abgelaufen oder vom Nutzer gestoppt",
                                    )
                                # Neustartsperre nach jeder Rücknahme des Knopfsignals, wie beim
                                # manuellen Direkt-Boost: frühestens nach max(10 min,
                                # Wiedereinschaltsperre) ab jetzt, auch ohne gemessenen
                                # Verdichterlauf (sonst flattert der Kontakt, etwa bei
                                # anhaltender WP-Netzbezug über 2500 W).
                                manual_direct_restart_floor_ts = max(
                                    manual_direct_restart_floor_ts,
                                    time.time() + max(
                                        600.0, max(0.0, _safe_float(WP_RESTART_BLOCK_MIN, 0.0)) * 60.0),
                                )
                                cycle_actions.append({
                                    "action": "boost_stop",
                                    "owner": "manual_ww_sofort",
                                    "confirmed": True,
                                    "reason": _manual_ww_end_reason,
                                })
                            (logger.info if _release_ends_own_signal else logger.debug)(
                                "Beende positive Wärmefreigabe: %s. WW-Kanal: %s.",
                                "Netz-, Hardware- oder Herstellerschranke"
                                if heatpump_signal_independent_safety_stop
                                else heatpump_soc_state["text"] if heatpump_soc_stop
                                else "Notstrom-/Inselveto"
                                if manual_ww_emergency_stop
                                else "E3DC-Datenlücke länger als die Toleranz"
                                if manual_ww_gap_stop
                                else "Speicher-Budget länger als die Toleranz nicht frisch"
                                if manual_ww_budget_stop
                                else luxtronik_pv_withdrawal_text(heatpump_pv_output)
                                if heatpump_pv_output.get("withdraw")
                                else "fachliche Nachfrage im aktuellen Zyklus beendet",
                                "unverändert, normaler Timer besitzt den Auftrag"
                                if _ww_withdrawal_scope.get("touch_ww") is False
                                else "zurückgenommen (%s)"
                                % str(_ww_withdrawal_scope.get("reason") or ""),
                            )
                            last_wp_command_time = time.time()
                            wp_last_pv_boost_stop_ts = time.time()
                            heatpump_positive_signal_started_ts = 0.0
                            heatpump_positive_signal_demand_class = "none"
                            heatpump_positive_signal_restored_unconfirmed = False
                            heatpump_positive_signal_start_reservation_allowed = (
                                False
                            )
                            heatpump_positive_signal_hold_guard = {}
                            heatpump_positive_signal_window = (
                                build_heatpump_positive_signal_window(
                                    0.0,
                                    compressor_running=wp_compressor_running_now,
                                    start_reservation_max_s=heatpump_start_reservation_max_s,
                                    now_ts=time.time(),
                                )
                            )
                            boost_active = False
                            price_boost_active = False
                            predump_heatpump_started_ts = 0.0
                            predump_heatpump_hold_until = 0.0
                            deficit_start_time = None

                    if shelly_startup_sync_pending and isinstance(wp, ShellyHeatpump):
                        if restart_revalidation.get("actuator_state_valid"):
                            # Der frische Readback ist nur Aktor-Evidence. Es wird hier
                            # weder ein alter Sollzustand wiederholt noch ein sicherer
                            # Gleichzustands-Write erzwungen. Erst die reguläre Policy
                            # darf in einem späteren Schritt eine Schaltkante erzeugen.
                            shelly_startup_sync_pending = False
                            logger.info(
                                "Shelly Recreate-Readback abgeschlossen: SG=%s Pause=%s Quelle=%s",
                                getattr(wp, "last_live_sg_state", None),
                                getattr(wp, "last_live_pause_state", None),
                                shelly_startup_sync_source,
                            )
                        elif (time.time() - last_shelly_startup_sync_log_time) > 60:
                            logger.warning(
                                "Shelly Recreate-Readback unvollständig; konfigurierte Kontakte bleiben schreibgesperrt."
                            )
                            last_shelly_startup_sync_log_time = time.time()

                    if price_action == "PAUSE" or price_action == "PAUSE_HIGH_PRICE":
                        if not pre_pause_active:
                            if (
                                wp_write_allowed
                                and automatic_heat_actuation_allowed
                                and heatpump_positive_signal_window.get(
                                    "minimum_signal_hold_active"
                                )
                                is not True
                                # Warmwasser sofort hat Vorrang vor jeder Pause; am
                                # einzelnen SG-/iDM-Ausgang würde die Preis-Pause
                                # den Nutzerbefehl sonst beenden.
                                and not manual_ww_central_priority
                            ):
                                reason = "Preis-Pause (Vorlauf)" if price_action == "PAUSE" else f"Hochpreis-Pause (> {PRICE_PAUSE_LIMIT}ct)"
                                logger.info(f"Start {reason}.")
                                heatpump_positive_output_blocked_this_cycle = True
                                heatpump_positive_output_block_reasons.append(
                                    "price_pause"
                                )
                                automatic_heat_start_allowed = False
                                central_heatpump_command_cap_w = 0
                                if request_heatpump_boost(wp, 1, PAUSE_SETPOINT_C, 0, CONF_WWW, owner="price", purpose="price_pause"):
                                    last_wp_command_time = time.time()
                                    heatpump_positive_signal_started_ts = 0.0
                                    heatpump_positive_signal_demand_class = "none"
                                    heatpump_positive_signal_restored_unconfirmed = False
                                    heatpump_positive_signal_start_reservation_allowed = False
                                    heatpump_positive_signal_hold_guard = {}
                                    pre_pause_active = True; price_boost_active = False; boost_active = True

                    elif (
                        price_heatpump_start_requested
                        and wallbox_phase_transition_active
                        and not boost_active
                    ):
                        if (time.time() - last_wp_takt_log_time) > 300:
                            logger.info(
                                "WP-Start wartet auf abgeschlossenen Wallbox-Phasenwechsel "
                                "(Reservierung %dW).",
                                wallbox_phase_transition_reserved_w,
                            )
                            last_wp_takt_log_time = time.time()

                    elif price_heatpump_start_requested and price_heatpump_takt_start_blocked:
                        if (time.time() - last_wp_takt_log_time) > 300:
                            logger.info(
                                f"WP-Taktschutz: Start Preis-/Markt-Boost noch {price_heatpump_start_block_remaining_s/60:.1f} Min gesperrt "
                                f"(Wiedereinschaltsperre {WP_RESTART_BLOCK_MIN:.0f} Min)."
                            )
                            last_wp_takt_log_time = time.time()

                    elif price_heatpump_start_requested:
                        # NT-Fenster oder dynamischer Boost
                        if not price_boost_active:
                            if wp_write_allowed and automatic_heat_start_allowed:
                                if predump_heatpump_active:
                                    msg = "Start Pre-Dump-Verbraucherfreigabe (Wärmepumpe)."
                                else:
                                    msg = f"Start Preis-Boost ({current_price} ct)" if price_action == "BOOST" else f"Start Nachtstrom-Boost (NT: {current_price} ct)"
                                logger.info(msg)

                                # Web-Push für extrem billigen Strom
                                if price_action == "BOOST" and current_price <= 0:
                                    if not last_push_awattar_sent:
                                        actions = json.dumps([
                                            {"action": "wb_direct_max", "title": "Auto voll Laden"},
                                        ])
                                        send_webpush('push_notify_warnings', '🤑 Börsenstrom negativ!', f"Der aktuelle Strompreis liegt bei {current_price} ct/kWh. Booster wurden gestartet. Auto auch laden?", url="/mobile.php?seite=charging", actions=actions)
                                        last_push_awattar_sent = True
                                elif current_price > 0:
                                    last_push_awattar_sent = False

                                if sg_ready_temperature_control:
                                    success_w = request_heatpump_boost(
                                        wp, 1, CONF_HZ, 1, CONF_WWW, wp_data=wp_data,
                                        owner=("predump" if predump_heatpump_active else "price"))
                                elif market_heatpump_active:
                                    price_target_modes = heat_price_boost.boost_target_modes(
                                        current_config.get("heat_price_boost_scope", "both"),
                                        separate_targets=True,
                                        summer_mode=at_mittel > HEIZGRENZE_TEMP,
                                    )
                                    success_w = request_heatpump_boost(
                                        wp, price_target_modes["heating_mode"], CONF_HZ,
                                        price_target_modes["dhw_mode"],
                                        CONF_WWS if at_mittel > HEIZGRENZE_TEMP else CONF_WWW,
                                        wp_data=wp_data, owner="price",
                                    )
                                elif at_mittel > HEIZGRENZE_TEMP: success_w = request_heatpump_boost(wp, 0, None, 1, CONF_WWS, wp_data=wp_data, owner=("predump" if predump_heatpump_active else "price"))
                                else: success_w = request_heatpump_boost(wp, 1, CONF_HZ, 1, CONF_WWW, wp_data=wp_data, owner=("predump" if predump_heatpump_active else "price"))
                                if success_w:
                                    heatpump_positive_signal_retry_not_before_ts = 0.0
                                    heatpump_boost_permission_active = True
                                    last_wp_command_time = time.time()
                                    if (
                                        heatpump_positive_signal_restored_unconfirmed
                                        or heatpump_positive_signal_started_ts <= 0.0
                                    ):
                                        heatpump_positive_signal_started_ts = time.time()
                                        heatpump_positive_signal_demand_class = (
                                            heatpump_budget_demand_class
                                        )
                                        heatpump_positive_signal_hold_guard = (
                                            control_time.begin_guard(
                                                HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
                                                control_time.sample(),
                                                minimum_s=(
                                                    HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S
                                                ),
                                                epoch_mode=(
                                                    control_time.EPOCH_MODE_SAME_BOOT_MONOTONIC
                                                ),
                                            )
                                        )
                                        heatpump_positive_signal_start_reservation_allowed = (
                                            True
                                        )
                                    if heatpump_positive_signal_restored_unconfirmed:
                                        restart_revalidation[
                                            "positive_signal_restore_status"
                                        ] = "new_positive_command_confirmed"
                                    heatpump_positive_signal_restored_unconfirmed = (
                                        False
                                    )
                                    heatpump_positive_signal_window = (
                                        build_heatpump_positive_signal_window(
                                            heatpump_positive_signal_started_ts,
                                            compressor_running=(
                                                wp_compressor_running_now
                                            ),
                                            signal_hold_guard=(
                                                heatpump_positive_signal_hold_guard
                                            ),
                                            clock_sample=control_time.sample(),
                                            start_reservation_allowed=(
                                                heatpump_positive_signal_start_reservation_allowed
                                            ),
                                            start_reservation_max_s=heatpump_start_reservation_max_s,
                                            now_ts=time.time(),
                                        )
                                    )
                                    heatpump_positive_signal_hold_guard = copy.deepcopy(
                                        heatpump_positive_signal_window.get(
                                            "hold_guard"
                                        )
                                        or {}
                                    )
                                    # Das bestätigte SG-/Boost-Signal ist noch
                                    # kein Verdichterstart und eröffnet daher
                                    # keine Mindestlaufzeit.
                                    wp_last_pv_boost_start_ts = 0.0
                                    if predump_heatpump_active:
                                        cycle_actions.append({
                                            "action": "boost_start",
                                            "owner": "predump_heatpump",
                                            "confirmed": True,
                                            "signal_confirmed": True,
                                            "compressor_confirmed": False,
                                            "min_runtime_s": int(PREDUMP_HEATPUMP_MIN_RUNTIME_MIN * 60),
                                            "budget_w": int(
                                                central_heatpump_command_cap_w
                                            ),
                                        })
                                    else:
                                        boost_owner = (
                                            "market_plan_heatpump"
                                            if market_heatpump_active
                                            else ("price_plan_heatpump" if legacy_price_heatpump_active else "price_heatpump")
                                        )
                                        cycle_actions.append({
                                            "action": "boost_start",
                                            "owner": boost_owner,
                                            "confirmed": True,
                                            "signal_confirmed": True,
                                            "compressor_confirmed": False,
                                            "price_ct": current_price,
                                            "market_plan_action": market_heatpump_release.get("action"),
                                        })
                                    price_boost_active = True; pre_pause_active = False; boost_active = True
                                else:
                                    heatpump_positive_signal_retry_not_before_ts = max(
                                        heatpump_positive_signal_retry_not_before_ts,
                                        time.time() + 60.0,
                                    )
                        if price_action == "BOOST" and not predump_heatpump_active:
                             daily_boost_counter += 0.5 # Nur bei dynamischem Boost das tägliche Limit zählen

                    elif (
                        (price_boost_active or pre_pause_active)
                        and ((price_action == "NONE" and heatpump_budget_demand_class == "none")
                             or heatpump_soc_stop)
                        and not heatpump_signal_manufacturer_cycle_hold
                    ):
                        emergency_stop = heatpump_grid_safety_stop or heatpump_signal_typed_protection_stop
                        if price_boost_active and not predump_heatpump_active:
                            price_heatpump_stop_block_remaining_s = heatpump_takt_stop_block(
                                WP_TAKT_PROTECT,
                                wp_last_pv_boost_start_ts,
                                WP_MIN_RUNTIME_MIN,
                                emergency_stop=emergency_stop,
                            )
                            if (
                                not emergency_stop
                                and heatpump_positive_signal_window.get("active")
                                is True
                            ):
                                price_heatpump_stop_block_remaining_s = max(
                                    price_heatpump_stop_block_remaining_s,
                                    max(
                                        0.0,
                                        HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S
                                        - _safe_float(
                                            heatpump_positive_signal_window.get(
                                                "elapsed_s"
                                            ),
                                            0.0,
                                        ),
                                    ),
                                )
                            price_heatpump_takt_stop_held = price_heatpump_stop_block_remaining_s > 0.0
                        if price_heatpump_takt_stop_held:
                            if (time.time() - last_wp_takt_log_time) > 300:
                                logger.info(
                                    f"WP-Taktschutz: Ende Preis-/Markt-Boost noch {price_heatpump_stop_block_remaining_s/60:.1f} Min verzögert "
                                    f"(Mindestlaufzeit {WP_MIN_RUNTIME_MIN:.0f} Min)."
                                )
                                last_wp_takt_log_time = time.time()
                        elif wp_write_allowed:
                            heatpump_positive_output_blocked_this_cycle = True
                            heatpump_positive_output_block_reasons.append(
                                "price_or_predump_stop"
                            )
                            automatic_heat_start_allowed = False
                            central_heatpump_command_cap_w = 0
                            logger.info("Ende Preis-Steuerung.")
                            if request_heatpump_boost(wp, 0, None, 0, CONF_WWW, owner="release"):
                                last_wp_command_time = time.time()
                                wp_last_pv_boost_stop_ts = time.time()
                                heatpump_positive_signal_started_ts = 0.0
                                heatpump_positive_signal_demand_class = "none"
                                heatpump_positive_signal_restored_unconfirmed = False
                                heatpump_positive_signal_start_reservation_allowed = False
                                heatpump_positive_signal_hold_guard = {}
                                if predump_heatpump_started_ts:
                                    cycle_actions.append({
                                        "action": "boost_stop",
                                        "owner": "predump_heatpump",
                                        "confirmed": True,
                                        "reason": (
                                            "temperatur_erreicht" if predump_heatpump_targets_reached
                                            else ("wq_schutz" if predump_heatpump_protect_block else "haltezeit_abgelaufen")
                                        ),
                                    })
                                else:
                                    cycle_actions.append({
                                        "action": "boost_stop",
                                        "owner": "price_heatpump",
                                        "confirmed": True,
                                    })
                                predump_heatpump_started_ts = 0.0
                                predump_heatpump_hold_until = 0.0
                                price_boost_active = False; pre_pause_active = False; boost_active = False

                    # LAUFENDE ÜBERWACHUNG (PV-Boost)
                    if (
                        boost_active
                        and not luxtronik_pv_direct
                        and heatpump_positive_signal_demand_class == "pv_surplus"
                        and not price_boost_active
                        and not pre_pause_active
                        and not pv_pause_active
                    ):
                        # PV-Boost aktiv: Wir haben den Speicherstart bereits passiert
                        last_pv_boost_time = time.time()

                        # Dynamische Parameteranpassung Sommer/Winter während laufendem Boost
                        if (
                            wp_write_allowed
                            and wp
                            and heatpump_positive_signal_window.get("active")
                            is True
                            and not heatpump_positive_output_blocked_this_cycle
                            and not automatic_heat_foreign_lock
                            and not automatic_heat_foreign_lock_seen
                            and automatic_heat_foreign_sg_release_confirmed
                            and time.time() >= automatic_heat_foreign_restart_not_before_ts
                            and (time.time() - last_wp_command_time) > 25
                        ):
                            if sg_ready_temperature_control:
                                request_heatpump_boost(wp, 1, CONF_HZ, 1, CONF_WWW, wp_data=wp_data, owner="pv")
                            elif at_mittel > HEIZGRENZE_TEMP: request_heatpump_boost(wp, 0, None, 1, CONF_WWS, cooling_boost_mode, CONF_KHL, wp_data=wp_data, owner="release")
                            else: request_heatpump_boost(wp, 1, CONF_HZ, 1, CONF_WWW, wp_data=wp_data, owner="pv")
                            last_wp_command_time = time.time()

                        # DEFIZIT-Check (Strenge Version):
                        # Wir stoppen, wenn wir massiv importieren (grid > 100) UND
                        # entweder der Akku nicht mehr massiv lädt (bat < 500)
                        # ODER das Gehirn sagt, dass kein Budget mehr da ist.
                        transition_protects_running_heatpump = bool(
                            (
                                wallbox_phase_transition_active
                                and (boost_active or wp_compressor_running_now)
                            )
                            or heat_policy_protected_hold
                        )
                        independent_safety_stop = bool(
                            heatpump_grid_safety_stop
                            or heatpump_signal_typed_protection_stop
                        )
                        running_heatpump_underfunded = (
                            running_heatpump_budget_underfunded(
                                running_heatpump_accounting_valid,
                                central_heatpump_effective_budget_w,
                                running_heatpump_accounting_w,
                                running_heatpump_budget_tolerance_w,
                            )
                        )
                        pending_positive_signal = bool(
                            heatpump_positive_signal_window.get("active")
                            is True
                            and not wp_compressor_running_now
                        )
                        pending_signal_demand_active = bool(
                            pending_positive_signal
                            and heatpump_budget_demand_class != "none"
                        )
                        is_deficit = bool(independent_safety_stop)
                        is_strict_deficit = bool(
                            not pending_signal_demand_active
                            and (grid > 200)
                            and (
                                running_heatpump_underfunded
                                if running_heatpump_accounting_valid
                                else central_heatpump_effective_budget_w < 500
                            )
                            and (
                                not transition_protects_running_heatpump
                                or independent_safety_stop
                            )
                        )
                        is_budget_deficit = bool(
                            not pending_signal_demand_active
                            and not transition_protects_running_heatpump
                            and (
                                running_heatpump_underfunded
                                if running_heatpump_accounting_valid
                                else heatpump_budget_deficit(
                                    storage_manager_owns_energy,
                                    central_heatpump_effective_budget_w,
                                    GRID_START_LIMIT,
                                )
                            )
                        )
                        if (
                            heatpump_positive_actuator_permission
                            and not independent_safety_stop
                        ):
                            # Der zyklische Wattrahmen ist nur Accounting. Eine
                            # bereits bestätigte boolsche Aktorfreigabe bleibt
                            # bis zum fachlichen Ziel-/Safety-Ende stabil.
                            is_deficit = False
                            is_strict_deficit = False
                            is_budget_deficit = False
                            deficit_start_time = None
                        elif (
                            pending_signal_demand_active
                            and not independent_safety_stop
                        ):
                            # Nach der aktortypisierten Startlease endet nur die
                            # Vollreserve. Das noch
                            # nicht angenommene SG-/Boost-Signal bleibt trotz
                            # 0-W-Command-Cap bestehen, solange der Bedarf gilt.
                            is_deficit = False
                            deficit_start_time = None
                        elif transition_protects_running_heatpump and not independent_safety_stop:
                            is_deficit = False
                            deficit_start_time = None

                        if is_deficit or is_strict_deficit or is_budget_deficit:
                            if deficit_start_time is None:
                                deficit_start_time = now
                                reason_str = "Gehirn-Budget" if is_budget_deficit else "Standard"
                                logger.info(
                                    "Defizit erkannt (%s | Netz: %.0fW, "
                                    "Heat-Cap: %sW, Quelle: %s). Timer start.",
                                    reason_str,
                                    grid,
                                    central_heatpump_effective_budget_w,
                                    central_heatpump_effective_budget_source,
                                )
                            elif (now - deficit_start_time).total_seconds() > (STOP_DELAY_MINUTES * 60):
                                min_runtime_left_s = 0.0
                                if WP_TAKT_PROTECT and wp_last_pv_boost_start_ts and WP_MIN_RUNTIME_MIN > 0:
                                    min_runtime_left_s = (WP_MIN_RUNTIME_MIN * 60) - (time.time() - wp_last_pv_boost_start_ts)
                                emergency_stop = (
                                    heatpump_grid_safety_stop
                                    or heatpump_signal_typed_protection_stop
                                )
                                if (
                                    not emergency_stop
                                    and heatpump_positive_signal_window.get("active")
                                    is True
                                ):
                                    min_runtime_left_s = max(
                                        min_runtime_left_s,
                                        HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S
                                        - _safe_float(
                                            heatpump_positive_signal_window.get(
                                                "elapsed_s"
                                            ),
                                            0.0,
                                        ),
                                    )
                                if min_runtime_left_s > 0 and not emergency_stop:
                                    if (time.time() - last_wp_takt_log_time) > 300:
                                        logger.info(f"WP-Taktschutz: Stop PV-Boost noch {min_runtime_left_s/60:.1f} Min verzögert (Mindestlaufzeit {WP_MIN_RUNTIME_MIN:.0f} Min).")
                                        last_wp_takt_log_time = time.time()
                                elif wp_write_allowed:
                                    heatpump_positive_output_blocked_this_cycle = True
                                    heatpump_positive_output_block_reasons.append(
                                        "pv_budget_deficit_stop"
                                    )
                                    automatic_heat_start_allowed = False
                                    central_heatpump_command_cap_w = 0
                                    logger.info(f"Stop PV-Boost (Defizit | Netz: {grid:.0f}W, Heat-Cap: {central_heatpump_command_cap_w}W).")
                                    if request_heatpump_boost(wp, 0, None, 0, CONF_WWW, owner="release"):
                                        last_wp_command_time = time.time()
                                        wp_last_pv_boost_stop_ts = time.time()
                                        heatpump_positive_signal_started_ts = 0.0
                                        heatpump_positive_signal_demand_class = "none"
                                        heatpump_positive_signal_restored_unconfirmed = False
                                        heatpump_positive_signal_start_reservation_allowed = False
                                        heatpump_positive_signal_hold_guard = {}
                                        boost_active = False; deficit_start_time = None
                        else:
                            deficit_start_time = None

                    # START WARMWASSER SOFORT (SG-Kontakte, iDM)
                    # Der Nutzerbefehl startet ohne PV-/Speicherbudget über den zentralen
                    # Startweg: Startbuchführung, positives Signalfenster mit Mindesthalt,
                    # Mindestlaufzeit ab Verdichterstart, Besitzer „manual“. Es gelten die
                    # Tore des Luxtronik-Wegs: Automatik an und kein manueller WP-Boost
                    # (sonst läuft dieser Block nicht), Schreibfreigabe, gültige
                    # E3DC-Livedaten, keine unabhängige Sicherheits-/Herstellerschranke
                    # (SoC unter Mindest-SoC − 5 %, anhaltender WP-Netzbezug über 2500 W, Hardware-/
                    # Quellenschutz), kein Notstrom-/Inselbetrieb, kein Nutzer-Aus,
                    # die Wiedereinschaltsperre ab
                    # Verdichterstillstand und wie beim manuellen Direkt-Boost die
                    # Sperre nach der letzten Rücknahme. Wie der PV- und Preis-Boost
                    # braucht der Start ein frisches, gebundenes Speicher-Budget
                    # (Sperrgrund storage_budget_stale), aber keine Budgethöhe.
                    # Fahrzeugvorrang und eigene Pausen gelten nicht; eine laufende
                    # eigene Preis- oder PV-Pause übernimmt der Befehl, weil der Ausgang
                    # nur einen Zustand kennt. Eine fremde Sperre (Pause-Kontakt, Dimplex „Rot“) überschreibt
                    # er nicht. Das Ende (Dauer, Ziel erreicht, Nutzer-Stopp, Schutzstopp,
                    # Daten- oder Budgetlücke über 5 min) folgt über den zentralen Stopp.
                    if (
                        wp
                        and manual_ww_central_actuator
                        and heatpump_budget_demand_class == "ww_immediate_manual"
                        and heatpump_positive_signal_window.get("active") is not True
                        and not price_boost_active
                        and (not boost_active or pre_pause_active or pv_pause_active)
                    ):
                        pv_boost_pending_start = None
                        # Wiedereinschaltsperre ab Verdichterstillstand und, wie beim
                        # manuellen Direkt-Boost, die Sperre nach der letzten Rücknahme
                        # eines Nutzerbefehls (manual_direct_restart_floor_ts).
                        manual_ww_restart_block_left_s = max(
                            heatpump_takt_start_block(
                                WP_TAKT_PROTECT,
                                heatpump_restart_anchor_ts(
                                    wp_last_pv_boost_stop_ts,
                                    observation_valid=wp_compressor_observation_valid,
                                    compressor_stop_ts=wp_compressor_last_stop_ts,
                                ),
                                WP_RESTART_BLOCK_MIN,
                            ),
                            manual_direct_restart_floor_ts - time.time(),
                        )
                        manual_ww_start_blockers = [
                            reason
                            for reason in heatpump_positive_output_block_reasons
                            if reason not in MANUAL_WW_CENTRAL_START_IGNORED_BLOCK_REASONS
                        ]
                        # Der Knopf überschreibt keine fremde externe Sperre (Netz-/EVU-
                        # Schutz vor Nutzerwunsch): Ein ausgeschalteter Pause-Kontakt am
                        # Shelly bzw. Dimplex-SG „Rot“ (12) ohne eigene Pause ist fremd.
                        manual_ww_foreign_lock = heatpump_foreign_start_lock(
                            wp, wp_type, wp_data, wp_status,
                            own_pause=bool(pre_pause_active or pv_pause_active),
                            now_ts=time.time(),
                        )
                        manual_ww_wait_reason = (
                            heatpump_emergency_veto
                            or manual_ww_foreign_lock
                            or ("" if manual_ww_budget_fresh else "storage_budget_stale")
                        )
                        if manual_ww_wait_reason != manual_ww_foreign_lock_logged:
                            manual_ww_foreign_lock_logged = manual_ww_wait_reason
                            if manual_ww_wait_reason:
                                logger.warning(
                                    "Warmwasser sofort wartet: %s (%s); kein Start.",
                                    "Notstrom-/Inselbetrieb"
                                    if heatpump_emergency_veto
                                    else "fremde Sperre am Ausgang, der Knopf überschreibt sie nicht"
                                    if manual_ww_foreign_lock
                                    else "kein frisches Speicher-Budget",
                                    manual_ww_wait_reason,
                                )
                        if manual_ww_restart_block_left_s > 0:
                            if (time.time() - last_wp_takt_log_time) > 300:
                                logger.info(
                                    "WP-Taktschutz: Start Warmwasser sofort noch %.1f Min gesperrt "
                                    "(Wiedereinschaltsperre %.0f Min).",
                                    manual_ww_restart_block_left_s / 60.0,
                                    _safe_float(WP_RESTART_BLOCK_MIN, 0.0),
                                )
                                last_wp_takt_log_time = time.time()
                        elif (
                            wp_write_allowed
                            and e3dc_valid
                            and not heatpump_signal_independent_safety_stop
                            and not heatpump_emergency_veto
                            and not manual_ww_foreign_lock
                            and manual_ww_budget_fresh
                            and not manual_ww_start_blockers
                            and not wallbox_phase_transition_active
                            and time.time() >= heatpump_positive_signal_retry_not_before_ts
                        ):
                            manual_ww_start_ok = False
                            manual_ww_start_error = ""
                            try:
                                manual_ww_start_ok = bool(
                                    request_heatpump_boost(
                                        wp, 0, None, 1, manual_ww_target_c, 0, None, wp_data,
                                        owner="manual",
                                    )
                                )
                            except Exception as exc:
                                manual_ww_start_error = f"driver_exception:{type(exc).__name__}"
                            manual_ww_outcome = getattr(wp, "last_boost_outcome", None)
                            if isinstance(manual_ww_outcome, dict):
                                manual_ww_start_ok = bool(
                                    manual_ww_start_ok
                                    and manual_ww_outcome.get("status") == "confirmed"
                                    and manual_ww_outcome.get("readback_confirmed")
                                )
                            if manual_ww_start_ok:
                                heatpump_positive_signal_retry_not_before_ts = 0.0
                                manual_ww_start_warned_key = None
                                # Merkt den gestarteten Befehl (Flag-Zeitstempel) für
                                # „ein Warmwasser-Zyklus je Befehl“.
                                try:
                                    manual_ww_central_started_flag_ts = float(
                                        os.path.getmtime("/var/www/html/ramdisk/manual_ww_boost.flag")
                                    )
                                except OSError:
                                    manual_ww_central_started_flag_ts = 0.0
                                manual_ww_central_last_end = ""
                                last_wp_command_time = time.time()
                                heatpump_positive_signal_started_ts = time.time()
                                heatpump_positive_signal_demand_class = "ww_immediate_manual"
                                heatpump_positive_signal_hold_guard = control_time.begin_guard(
                                    HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
                                    control_time.sample(),
                                    minimum_s=HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
                                    epoch_mode=control_time.EPOCH_MODE_SAME_BOOT_MONOTONIC,
                                )
                                heatpump_positive_signal_start_reservation_allowed = True
                                if heatpump_positive_signal_restored_unconfirmed:
                                    restart_revalidation[
                                        "positive_signal_restore_status"
                                    ] = "new_positive_command_confirmed"
                                heatpump_positive_signal_restored_unconfirmed = False
                                heatpump_positive_signal_window = build_heatpump_positive_signal_window(
                                    heatpump_positive_signal_started_ts,
                                    compressor_running=wp_compressor_running_now,
                                    signal_hold_guard=heatpump_positive_signal_hold_guard,
                                    clock_sample=control_time.sample(),
                                    start_reservation_allowed=(
                                        heatpump_positive_signal_start_reservation_allowed
                                    ),
                                    start_reservation_max_s=heatpump_start_reservation_max_s,
                                    now_ts=time.time(),
                                )
                                heatpump_positive_signal_hold_guard = copy.deepcopy(
                                    heatpump_positive_signal_window.get("hold_guard") or {}
                                )
                                # Das bestätigte Signal ist noch kein Verdichterstart;
                                # die Mindestlaufzeit beginnt mit dem gemessenen Start.
                                wp_last_pv_boost_start_ts = 0.0
                                if pre_pause_active or pv_pause_active:
                                    logger.info(
                                        "Warmwasser sofort übernimmt den Ausgang von der laufenden %s.",
                                        "Preis-Pause" if pre_pause_active else "PV-Pause",
                                    )
                                pre_pause_active = False
                                pv_pause_active = False
                                pv_pause_start_time = None
                                pv_pause_pending_end = None
                                pv_pause_owner = "none"
                                boost_active = True
                                deficit_start_time = None
                                logger.info(
                                    "Warmwasser sofort gestartet: Freigabe über den zentralen Startweg, "
                                    "Ziel %.1f °C (Nutzerbefehl, unabhängig vom PV-/Speicherbudget).",
                                    _safe_float(manual_ww_target_c, 0.0),
                                )
                                cycle_actions.append({
                                    "action": "boost_start",
                                    "owner": "manual_ww_sofort",
                                    "confirmed": True,
                                    "signal_confirmed": True,
                                    "compressor_confirmed": False,
                                    "target_c": _safe_float(manual_ww_target_c, 0.0),
                                })
                            else:
                                heatpump_positive_signal_retry_not_before_ts = max(
                                    heatpump_positive_signal_retry_not_before_ts,
                                    time.time() + 60.0,
                                )
                                manual_ww_fail_reason = str(
                                    (manual_ww_outcome or {}).get("reason")
                                    if isinstance(manual_ww_outcome, dict)
                                    else (manual_ww_start_error or "start_not_confirmed")
                                )
                                manual_ww_latch_counter = {
                                    "unconfirmed_write_latched": "unconfirmed_latch_episode",
                                    "foreign_reset_latched": "foreign_reset_episode",
                                    "foreign_reset_backoff": "foreign_reset_episode",
                                }.get(manual_ww_fail_reason)
                                manual_ww_warn_key = (
                                    manual_ww_fail_reason,
                                    getattr(wp, manual_ww_latch_counter, None)
                                    if manual_ww_latch_counter
                                    else None,
                                )
                                (
                                    logger.debug
                                    if manual_ww_warn_key == manual_ww_start_warned_key
                                    else logger.warning
                                )(
                                    "Start Warmwasser sofort nicht bestätigt (reason=%s); neuer "
                                    "Startversuch frühestens in 60s.",
                                    manual_ww_fail_reason,
                                )
                                manual_ww_start_warned_key = manual_ww_warn_key

                    # PV BOOST START-SEQUENZ
                    if heatpump_pause_blocks_boost or wallbox_phase_transition_active:
                        pv_boost_pending_start = None
                    if (
                        not luxtronik_pv_direct
                        and not boost_active and not heatpump_pause_blocks_boost and not car_blocks_boost_applied
                        and not wallbox_phase_transition_active
                        # Warmwasser sofort startet an SG-Kontakten und iDM nur über den
                        # eigenen Startweg oben (Besitzer „manual“, ohne Budget).
                        and not (
                            manual_ww_central_actuator
                            and heatpump_budget_demand_class == "ww_immediate_manual"
                        )
                    ):
                        # KI 3.0: Wir verzichten auf die eigenmächtige Grid-Prüfung (grid <= GRID_START_LIMIT)
                        # und vertrauen voll auf den Storage Manager (Gehirn).
                        # Der GRID_START_LIMIT dient hier als Schwellwert für den vom Gehirn
                        # ausgewiesenen 'echten' Überschuss nach Batterieladung.
                        restart_block_left_s = heatpump_takt_start_block(
                            WP_TAKT_PROTECT,
                            heatpump_restart_anchor_ts(
                                wp_last_pv_boost_stop_ts,
                                observation_valid=wp_compressor_observation_valid,
                                compressor_stop_ts=wp_compressor_last_stop_ts,
                            ),
                            WP_RESTART_BLOCK_MIN,
                        )
                        if restart_block_left_s > 0:
                            pv_boost_pending_start = None
                            if (time.time() - last_wp_takt_log_time) > 300:
                                # Nur die Meldungsstufe prüft den Startwunsch ohne Wiederanlaufsperre.
                                (
                                    logger.info
                                    if (
                                        wp and wp_write_allowed
                                        and automatic_soc_start_allowed
                                        and not automatic_heat_foreign_lock
                                        and not automatic_heat_foreign_lock_seen
                                        and automatic_heat_foreign_sg_release_confirmed
                                        and time.time() >= automatic_heat_foreign_start_floor_ts
                                        and heat_demand_owner_allowed
                                        and central_heatpump_start_budget_gate.get("allowed") is True
                                        and not heatpump_positive_output_blocked_this_cycle
                                        and time.time() >= heatpump_positive_signal_retry_not_before_ts
                                        and (
                                            (heat_policy_runtime_enabled
                                             and heat_policy_decision is not None
                                             and heat_policy_decision.target_state == heat_policy.TARGET_PV_SURPLUS)
                                            or (not heat_policy_runtime_enabled
                                                and heatpump_budget_allows_start(
                                                    storage_manager_owns_energy, heat_policy_budget_w,
                                                    GRID_START_LIMIT, soc, MIN_SOC,
                                                ))
                                        )
                                    )
                                    else logger.debug
                                )(f"WP-Taktschutz: Start PV-Boost noch {restart_block_left_s/60:.1f} Min gesperrt (Wiedereinschaltsperre {WP_RESTART_BLOCK_MIN:.0f} Min).")
                                last_wp_takt_log_time = time.time()
                        else:
                            policy_allows_pv_start = bool(
                                heat_policy_runtime_enabled
                                and automatic_heat_start_allowed
                                and heat_policy_decision is not None
                                and heat_policy_decision.target_state == heat_policy.TARGET_PV_SURPLUS
                            )
                            legacy_allows_pv_start = bool(
                                (not heat_policy_runtime_enabled)
                                and automatic_heat_start_allowed
                                and heatpump_budget_allows_start(
                                    storage_manager_owns_energy,
                                    heat_policy_budget_w,
                                    GRID_START_LIMIT,
                                    soc,
                                    MIN_SOC,
                                )
                            )
                        if restart_block_left_s <= 0 and (policy_allows_pv_start or legacy_allows_pv_start) and wp:
                            if pv_boost_pending_start is None:
                                pv_boost_pending_start = now
                            elif (now - pv_boost_pending_start).total_seconds() > PV_BOOST_DELAY:
                                if wp_write_allowed:
                                    if sg_ready_temperature_control:
                                        boost_args = (1, CONF_HZ, 1, CONF_WWW, 0, None, wp_data)
                                    elif at_mittel > HEIZGRENZE_TEMP:
                                        if wp_type == 1 and not cooling_boost_allowed and (time.time() - last_idm_cooling_gate_log_time) > 300:
                                            logger.info(f"iDM Kühl-Boost bleibt aus: Außentemperatur {_safe_float(at_mittel, 0.0):.1f}°C < Kühlgrenze {_safe_float(IDM_COOLING_BOOST_MIN_AT, 23.0):.1f}°C.")
                                            last_idm_cooling_gate_log_time = time.time()
                                        boost_args = (0, None, 1, CONF_WWS, cooling_boost_mode, CONF_KHL, wp_data)
                                    else:
                                        boost_args = (1, CONF_HZ, 1, CONF_WWW, 0, None, wp_data)
                                    pv_boost_last_outcome = attempt_heatpump_pv_boost_start(
                                        wp,
                                        boost_args,
                                        now_ts=time.time(),
                                        retry_not_before_ts=pv_boost_retry_not_before_ts,
                                        retry_backoff_s=60.0,
                                        runtime_enabled=heat_policy_runtime_enabled,
                                        validated_intent=heat_intent_export,
                                        runtime_validation=(
                                            heat_intent_runtime_validation
                                        ),
                                        policy_owner=(
                                            heat_policy_decision.owner
                                            if heat_policy_decision is not None
                                            else None
                                        ),
                                        owner_contract=legacy_heat_automation_owner,
                                    )
                                    pv_boost_retry_not_before_ts = _safe_float(
                                        pv_boost_last_outcome.get("retry_not_before_ts"),
                                        pv_boost_retry_not_before_ts,
                                    )
                                    if pv_boost_last_outcome.get("confirmed"):
                                        heatpump_positive_signal_retry_not_before_ts = 0.0
                                        heatpump_boost_permission_active = True
                                        logger.info(
                                            "Start PV-Boost bestätigt (Gehirn-Budget: %sW >= %sW; "
                                            "command_sent=%s, readback_confirmed=%s).",
                                            central_heatpump_command_cap_w,
                                            abs(GRID_START_LIMIT),
                                            pv_boost_last_outcome.get("command_sent"),
                                            pv_boost_last_outcome.get("readback_confirmed"),
                                        )
                                        last_wp_command_time = time.time()
                                        if (
                                            heatpump_positive_signal_restored_unconfirmed
                                            or heatpump_positive_signal_started_ts <= 0.0
                                        ):
                                            heatpump_positive_signal_started_ts = time.time()
                                            heatpump_positive_signal_demand_class = (
                                                heatpump_budget_demand_class
                                            )
                                            heatpump_positive_signal_hold_guard = (
                                                control_time.begin_guard(
                                                    HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
                                                    control_time.sample(),
                                                    minimum_s=(
                                                        HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S
                                                    ),
                                                    epoch_mode=(
                                                        control_time.EPOCH_MODE_SAME_BOOT_MONOTONIC
                                                    ),
                                                )
                                            )
                                            heatpump_positive_signal_start_reservation_allowed = (
                                                True
                                            )
                                        if heatpump_positive_signal_restored_unconfirmed:
                                            restart_revalidation[
                                                "positive_signal_restore_status"
                                            ] = "new_positive_command_confirmed"
                                        heatpump_positive_signal_restored_unconfirmed = (
                                            False
                                        )
                                        heatpump_positive_signal_window = (
                                            build_heatpump_positive_signal_window(
                                                heatpump_positive_signal_started_ts,
                                                compressor_running=(
                                                    wp_compressor_running_now
                                                ),
                                                signal_hold_guard=(
                                                    heatpump_positive_signal_hold_guard
                                                ),
                                                clock_sample=control_time.sample(),
                                                start_reservation_allowed=(
                                                    heatpump_positive_signal_start_reservation_allowed
                                                ),
                                                start_reservation_max_s=heatpump_start_reservation_max_s,
                                                now_ts=time.time(),
                                            )
                                        )
                                        heatpump_positive_signal_hold_guard = copy.deepcopy(
                                            heatpump_positive_signal_window.get(
                                                "hold_guard"
                                            )
                                            or {}
                                        )
                                        wp_last_pv_boost_start_ts = 0.0
                                        boost_active = True; deficit_start_time = None
                                        pv_boost_pending_start = None
                                    elif pv_boost_last_outcome.get("status") != "backoff":
                                        # Gesperrter Stiebel-ISG-Ausgang: je Sperr-Episode nur
                                        # eine WARNING; die 60-s-Wiederholungen als DEBUG.
                                        latch_reason = pv_boost_last_outcome.get("reason")
                                        latch_counter = {
                                            "unconfirmed_write_latched": "unconfirmed_latch_episode",
                                            "foreign_reset_latched": "foreign_reset_episode",
                                            "foreign_reset_backoff": "foreign_reset_episode",
                                        }.get(latch_reason)
                                        latch_episode = (
                                            (latch_reason, getattr(wp, latch_counter, None))
                                            if latch_counter and getattr(wp, latch_counter, None) is not None
                                            else None
                                        )
                                        latch_warning_repeat = bool(
                                            latch_episode is not None
                                            and latch_episode == pv_boost_unconfirmed_warned_episode
                                        )
                                        if latch_episode is not None:
                                            pv_boost_unconfirmed_warned_episode = latch_episode
                                        (logger.debug if latch_warning_repeat else logger.warning)(
                                            "Start PV-Boost nicht bestätigt (status=%s, command_sent=%s, "
                                            "readback_confirmed=%s, reason=%s); neuer Startversuch frühestens in 60s.",
                                            pv_boost_last_outcome.get("status"),
                                            pv_boost_last_outcome.get("command_sent"),
                                            pv_boost_last_outcome.get("readback_confirmed"),
                                            pv_boost_last_outcome.get("reason"),
                                        )
                        elif automatic_heat_foreign_lock or (restart_block_left_s <= 0 and (heatpump_budget_demand_class != "pv_surplus" or not prospective_start_active)):
                            pv_boost_pending_start = None

                    # Der direkte PV-Vertrag besitzt ausschließlich seine HZ-
                    # Überlagerung. WW wird später am bestehenden Ausgang ergänzt.
                    if luxtronik_pv_direct and wp_write_allowed and wp:
                        hz_pv = (heatpump_pv_output.get("channels") or {}).get("hz") or {}
                        if hz_pv.get("active") and not heatpump_pv_output.get("competing_owner"):
                            if heatpump_pv_output.get("start"):
                                if request_heatpump_channel(wp, "hz", 1, hz_pv.get("target_c"), owner="pv"):
                                    cycle_actions.append({"action": "pv_hz_offer", "confirmed": False})
                            elif heatpump_pv_output.get("withdraw"):
                                if request_heatpump_channel(wp, "hz", 0, 20.0, owner="pv"):
                                    cycle_actions.append({"action": "pv_hz_withdrawal", "confirmed": False})

                    # Native iDM Überschusssteuerung
                    if (wp_write_allowed and wp and not user_stop_requested
                            and user_stop_plans.get("idm74", {}).get("action", "abgeschlossen") == "abgeschlossen"):
                        wp.update_surplus(
                            grid,
                            free_for_limbs_w=(
                                0
                                if heatpump_positive_output_blocked_this_cycle
                                else central_heatpump_command_cap_w
                            ),
                        )

                    # Modbus Keep-Alive + Dual-Channel Health-Check
                    # Vergleich Modbus-Außentemperatur (Register 10108) mit WebSocket-Außentemperatur.
                    if wp_write_allowed:
                        force_socket_open = heatpump_keepalive_force_open(
                            wp_type,
                            boost_active,
                            pv_pause_active,
                            pre_pause_active,
                            price_boost_active,
                        )
                        modbus_at = wp.keep_alive(force_open=force_socket_open)

                        # Health-Check: Nur wenn beide Quellen frische Werte haben
                        ws_at = wp_data.get('Aussentemp') if wp_data else None
                        if modbus_at is not None and ws_at is not None:
                            diff = abs(modbus_at - float(ws_at))
                            if diff > 3.0:
                                logger.warning(f"Modbus Health-Check: Außentemp Divergenz! Modbus={modbus_at:.1f}C vs WebSocket={ws_at:.1f}C (Diff={diff:.1f}K) -> Reconnect")
                                wp.close()  # Erzwingt Reconnect beim naechsten Zyklus

                    # ---------------------------------------------------------
                    # WARM WATER SOFTWARE TIMER ENFORCEMENT & WW SOFORT
                    # ---------------------------------------------------------
                    manual_ww_flag = "/var/www/html/ramdisk/manual_ww_boost.flag"
                    manual_ww_flag_ts = 0.0
                    if os.path.exists(manual_ww_flag):
                        try:
                            manual_ww_flag_ts = float(os.path.getmtime(manual_ww_flag))
                            if (time.time() - manual_ww_flag_ts) < (WW_SOFORT_DURATION * 60):
                                manual_ww_active = True
                        except Exception:
                            manual_ww_flag_ts = 0.0
                    # Warmwasser sofort (Luxtronik): Nutzerbefehl = Modus 1 + Boost-Soll für ww_sofort_duration, unabhängig vom
                    # PV-/Speicherbudget; Ende nur durch Ablauf, Nutzer-Stopp oder harte Schutzgründe. Andere Aktortypen
                    # behalten den bisherigen Pfad.
                    if wp_type == 0 and wp:
                        manual_ww_hard_stop_reason = ""
                        if heatpump_signal_typed_protection_stop:
                            manual_ww_hard_stop_reason = "hardware_or_source_protection"
                        # Warmwasser sofort: Die Quell-Erholung ist Optimierung, keine harte Schranke - sie beendet den
                        # Nutzerbefehl nicht mehr, sondern wartet, bis er regulär endet (Ziel erreicht, Ablauf, Stopp).
                        # Warmwasser-Ist und Laufzustand entscheiden über das reguläre Ende (ein Warmwasser-Zyklus).
                        manual_ww_ist_c = wp_data.get("Warmwasser_Ist") if isinstance(wp_data, dict) else None
                        manual_ww_ist_fresh = bool(
                            manual_ww_ist_c is not None
                            and isinstance(wp_status, dict)
                            and wp_status.get("valid") is True
                            and wp_status.get("source_fresh") is True
                        )
                        manual_ww_sofort = luxtronik_manual_ww_sofort_contract(
                            manual_ww_sofort_state,
                            flag_present=manual_ww_flag_ts > 0.0,
                            flag_ts=manual_ww_flag_ts,
                            duration_s=float(WW_SOFORT_DURATION) * 60.0,
                            now_ts=time.time(),
                            target_c=manual_ww_target_c,
                            write_allowed=bool(wp_write_allowed),
                            hard_stop_reason=manual_ww_hard_stop_reason,
                            wp_status=wp_status,
                            last_cmd={
                                "ts": getattr(wp, "last_ww_cmd_time", 0.0),
                                "mode": getattr(wp, "last_ww_mode", None),
                                "temp": getattr(wp, "last_ww_temp", None),
                            },
                            other_write_ts=last_wp_command_time,
                            write_failures=manual_ww_write_failures,
                            timer_enabled=bool(WW_TIMER_ENABLE),
                            readback_max_age_s=_safe_float(
                                current_config.get("consumer_acceptance_evidence_max_age_s"),
                                45.0,
                            ),
                            ww_ist_c=manual_ww_ist_c,
                            ww_ist_fresh=manual_ww_ist_fresh,
                            # Warmwasser sofort: ohne gültige Verdichterbeobachtung ist der Laufzustand nicht
                            # belegt - dann 'unknown' statt 'not_running'. Fehlende Daten sind keine Freigabe.
                            ww_runtime_state=str(luxtronik_ww_runtime_contract.get("state") or "")
                            if wp_compressor_observation_valid
                            else "unknown",
                        )
                        manual_ww_sofort_state = manual_ww_sofort["state"]
                        if not manual_ww_sofort["active"]:
                            manual_ww_write_failures = 0
                        for manual_ww_event in manual_ww_sofort["events"]:
                            manual_ww_kind = str(manual_ww_event.get("event") or "")
                            manual_ww_why = str(manual_ww_event.get("reason") or "")
                            if manual_ww_kind == "start":
                                logger.info(
                                    "WW-Sofort gestartet: SHI-Modus 1, Ziel %.1f °C bis %s "
                                    "(Nutzerbefehl, unabhängig vom PV-/Speicherbudget).",
                                    _safe_float(manual_ww_target_c, 0.0),
                                    datetime.fromtimestamp(manual_ww_sofort["until_ts"]).strftime("%H:%M"),
                                )
                            elif manual_ww_kind == "end":
                                logger.info(
                                    "WW-Sofort beendet: %s; Rückkehr in die Automatik.",
                                    manual_ww_sofort_reason_text(manual_ww_why),
                                )
                            elif manual_ww_kind == "abort":
                                logger.warning(
                                    "WW-Sofort abgebrochen: %s; Rückkehr in die Automatik.",
                                    manual_ww_sofort_reason_text(manual_ww_why),
                                )
                            elif manual_ww_kind == "readback_lost":
                                logger.error(
                                    "WW-Sofort: Luxtronik meldet SHI-Modus 0 mehr als %d s nach dem eigenen Befehl "
                                    "- einmaliger Neubefehl (Modus 1, Ziel %.1f °C).",
                                    int(MANUAL_WW_SOFORT_READBACK_GRACE_S),
                                    _safe_float(manual_ww_target_c, 0.0),
                                )
                            elif manual_ww_kind == "readback_confirmed":
                                logger.info(
                                    "WW-Sofort: Luxtronik bestätigt SHI-Modus 1, Ziel %.1f °C.",
                                    _safe_float(manual_ww_target_c, 0.0),
                                )
                            elif manual_ww_kind == "channel_reset":
                                # Warmwasser sofort: eigene Direktschreibung eines anderen Regelpfads (z. B. Pausen-/Preis-/
                                # Sicherheitsstopp) hat den WW-Kanal auf 0 gesetzt - kein Verlust, ein Neubefehl.
                                logger.info(
                                    "WW-Sofort: WW-Kanal durch eine Direktschreibung eines anderen Regelpfads auf SHI-Modus 0 "
                                    "gesetzt - Sollwert wird erneut gesetzt (Modus 1, Ziel %.1f °C).",
                                    _safe_float(manual_ww_target_c, 0.0),
                                )
                            cycle_actions.append({
                                "action": "manual_ww_sofort_%s" % manual_ww_kind,
                                "owner": "manual_ww_sofort",
                                "reason": manual_ww_why,
                                "target_c": _safe_float(manual_ww_target_c, 0.0),
                                "until_ts": manual_ww_sofort["until_ts"],
                            })
                        if manual_ww_sofort["remove_flag"]:
                            try:
                                os.remove(manual_ww_flag)
                            except OSError:
                                pass
                    else:
                        manual_ww_sofort = {}
                        if manual_ww_flag_ts > 0.0 and (time.time() - manual_ww_flag_ts) >= (WW_SOFORT_DURATION * 60):
                            try:
                                os.remove(manual_ww_flag)
                            except OSError:
                                pass

                    if wp_write_allowed and wp:
                        current_hour_decimal = now.hour + (now.minute / 60.0)

                        target_ww_mode = None
                        target_ww_temp = None
                        target_circ = None
                        ww_circ_boost_source = ""

                        boost_ww_temp = CONF_WWS if at_mittel > HEIZGRENZE_TEMP else CONF_WWW
                        force_pause = (pre_pause_active or pv_pause_active)
                        # SG-Ready-Kontakte (Stiebel-ISG, Shelly, Dimplex) sind ein
                        # einzelner Ausgang ohne getrennten WW-Kanal. Dort ist der
                        # WW-Pfad kein eigener Schreiber: Die Nachfrage des WW-Timers
                        # (ww_timer_*) startet nur über den zentralen Startweg
                        # (Wiedereinschaltsperre ab Verdichterstillstand,
                        # Startbuchführung, Mindestlaufzeit, Budget), Warmwasser sofort
                        # als Nutzerbefehl ebenfalls dort, aber ohne Budget (siehe START
                        # WARMWASSER SOFORT). Beide enden über den zentralen Stopp.
                        # Pause, Sicherheits- und Nutzer-Aus schreiben
                        # ihre eigenen Pfade. Ein zweiter Schreiber würde denselben
                        # Kontakt an der Mindestlaufzeit vorbei beenden oder eine Pause
                        # (Shelly-EVU-Kontakt, Dimplex Rot) aufheben.
                        ww_sg_contact_output = bool(
                            wp_type != 0
                            and (
                                isinstance(wp, (StiebelIsgSgReady, ShellyHeatpump))
                                or (wp_type == 5 and isinstance(wp, DimplexHeatpump))
                            )
                        )
                        # Registerbasierter WW-Kanal (iDM): Ein automatischer
                        # Timer-Start ist ein Verdichterstart und achtet deshalb
                        # dieselbe Wiedereinschaltsperre wie der zentrale Startweg.
                        ww_timer_restart_block_left_s = heatpump_takt_start_block(
                            WP_TAKT_PROTECT,
                            heatpump_restart_anchor_ts(
                                wp_last_pv_boost_stop_ts,
                                observation_valid=wp_compressor_observation_valid,
                                compressor_stop_ts=wp_compressor_last_stop_ts,
                            ),
                            WP_RESTART_BLOCK_MIN,
                        )
                        ww_positive_output_hard_blocked = bool(
                            heatpump_positive_output_blocked_this_cycle
                            if wp_type != 0
                            else luxtronik_timer_hard_blocked(
                                heatpump_positive_output_blocked_this_cycle,
                                heatpump_positive_output_block_reasons,
                            )
                        )
                        # Warmwasser sofort: Budget-/Ökonomie-Sperrgründe gelten nicht für den Nutzerbefehl; seine harten
                        # Schutzgründe prüft der Vertrag selbst (bei aktivem Vertrag liegt keiner vor).
                        manual_ww_sofort_active = bool(manual_ww_sofort.get("active"))
                        if manual_ww_sofort_active:
                            ww_positive_output_hard_blocked = False
                        positive_signal_active = bool(
                            heatpump_positive_signal_window.get("active")
                            is True
                        )
                        positive_signal_min_hold = bool(
                            positive_signal_active
                            and heatpump_positive_signal_window.get(
                                "minimum_signal_hold_active"
                            )
                            is True
                        )
                        # iDM: set_boost schreibt 1710/1711/1712 gemeinsam; write_ww_boost(1)
                        # nimmt dabei Heiz- und Kühlanforderung zurück. Der WW-Pfad schreibt
                        # deshalb nur, wenn der WW-Timer der einzige Besitzer ist. Solange ein
                        # zentraler Besitzer aktiv ist (Preis/Pre-Dump, PV-Freigabe bzw.
                        # geführter Boost, positives Signalfenster eines anderen Besitzers,
                        # Pause, manueller Boost, Warmwasser sofort), gehört ihm der Aktor;
                        # danach setzt der Timer wieder auf (mit Wiedereinschaltsperre).
                        ww_idm_central_owner_active = bool(
                            wp_type == 1
                            and (
                                price_boost_active
                                or predump_heatpump_active
                                or boost_active
                                or (
                                    positive_signal_active
                                    and not str(
                                        heatpump_positive_signal_demand_class or ""
                                    ).startswith("ww_timer")
                                )
                                or force_pause
                                or os.path.exists(FLAG_FILE)
                                or manual_ww_active
                            )
                        )
                        # Kein eigener WW-Schreiber: SG-Ready-Kontakt oder iDM mit
                        # zentralem Besitzer.
                        ww_path_no_writer = bool(
                            ww_sg_contact_output or ww_idm_central_owner_active
                        )
                        luxtronik_boost_permission_active = (
                            not luxtronik_ww_budget_loss_effective_block
                            and luxtronik_direct_setpoint_permission(
                                wp_type,
                                central_heatpump_boost_permission_active,
                                bool(
                                    heatpump_positive_actuator_permission
                                    and heatpump_boost_permission_active
                                    and heatpump_positive_signal_started_ts
                                    > 0.0
                                ),
                                heatpump_budget_demand_class,
                                force_pause=force_pause,
                                hard_blocked=(
                                    ww_positive_output_hard_blocked
                                ),
                                ww_runtime_state=(
                                    luxtronik_ww_runtime_contract.get("state")
                                ),
                                minimum_signal_hold_active=(
                                    positive_signal_min_hold
                                ),
                            )
                        )
                        luxtronik_ww_target = luxtronik_ww_budget_target(
                            timer_enabled=bool(WW_TIMER_ENABLE),
                            timer_target_c=ww_timer_target_c,
                            boost_requested=bool(
                                not force_pause
                                and not luxtronik_ww_budget_loss_effective_block
                                and (
                                    boost_active
                                    or luxtronik_boost_permission_active
                                )
                            ),
                            authorized_heatpump_budget_w=(
                                central_heatpump_effective_budget_w
                            ),
                            boost_permission_active=(
                                luxtronik_boost_permission_active
                            ),
                            boost_target_c=boost_ww_temp,
                            fallback_target_c=CONF_WWW,
                            hard_blocked=ww_positive_output_hard_blocked,
                        )
                        luxtronik_boost_target_active = bool(
                            wp_type == 0
                            and luxtronik_ww_target.get("boost_target_active")
                        )
                        active_boost_type = bool(
                            not force_pause
                            and (
                                luxtronik_boost_target_active
                                if wp_type == 0
                                else boost_active
                            )
                        )
                        force_ww = bool(
                            active_boost_type
                            or (
                                manual_ww_active
                                and (
                                    automatic_heat_start_allowed
                                    or positive_signal_active
                                )
                            )
                            or (
                                positive_signal_min_hold
                                and (
                                    wp_type != 0
                                    or luxtronik_boost_permission_active
                                )
                                and heatpump_positive_signal_demand_class.startswith(
                                    "ww_"
                                )
                            )
                        )
                        source_recovery_owns_pause = bool(
                            pv_pause_active
                            and pv_pause_owner == "source_recovery_heatpump"
                        )

                        if manual_ww_sofort_active:
                            # Warmwasser sofort: Nutzerbefehl schlägt Budget-Tor, Legacy-PV-/Preis-Pause und Boost-Pfade.
                            target_ww_mode = manual_ww_sofort.get("target_ww_mode")
                            target_ww_temp = manual_ww_sofort.get("target_ww_temp")
                        elif ww_positive_output_hard_blocked:
                            target_ww_mode = 0
                            target_ww_temp = CONF_WWW
                        elif force_pause and source_recovery_owns_pause:
                            target_ww_mode = None
                            target_ww_temp = None
                        elif force_pause:
                            target_ww_mode = 0  # Externe SHI-Beeinflussung zurückgeben
                            target_ww_temp = CONF_WWW
                        elif force_ww:
                            if wp_type == 0 and luxtronik_boost_target_active:
                                target_ww_mode = luxtronik_ww_target.get("mode")
                                target_ww_temp = luxtronik_ww_target.get("target_c")
                            else:
                                target_ww_mode = 1
                                target_ww_temp = (
                                    heatpump_budget_demand_target_c
                                    if heatpump_budget_demand_target_c is not None
                                    else boost_ww_temp
                                )
                        elif (
                            wp_type == 0
                            and luxtronik_ww_budget_loss_effective_block
                        ):
                            # Nur den WW-Auftrag zurücknehmen. Ein gleichzeitig
                            # laufender Heizverdichter und dessen HZ-SHI bleiben
                            # unangetastet.
                            target_ww_mode = luxtronik_ww_target.get("mode")
                            target_ww_temp = luxtronik_ww_target.get("target_c")
                            if target_ww_mode is None:
                                target_ww_mode = 0
                                target_ww_temp = CONF_WWW
                        elif manual_ww_active and wp_type != 0:
                            # Bisheriger Pfad anderer Aktortypen; Luxtronik: Warmwasser sofort (Vertrag oben).
                            target_ww_mode = 0
                            target_ww_temp = CONF_WWW
                        elif WW_TIMER_ENABLE:
                            # Der Luxtronik-Zeitplan ist ein direkter
                            # Komfort-Setpoint und keine SG-Ready-Startreserve.
                            # Er bleibt unter den harten Pause-/Safety-Gates,
                            # darf aber nicht von einem aktuellen
                            # Überschussbudget abhängen. Andere Aktorpfade
                            # behalten ihre budgetgebundene Startsemantik.
                            if wp_type == 0:
                                target_ww_mode = luxtronik_ww_target.get("mode")
                                target_ww_temp = luxtronik_ww_target.get("target_c")
                            elif ww_sg_contact_output:
                                # SG-Ready-Kontakt: kein eigener Schreiber (siehe oben);
                                # die Timer-Nachfrage startet über den zentralen Startweg.
                                target_ww_mode = None
                                target_ww_temp = None
                            elif heatpump_ww_timer_target_allowed(
                                wp_type,
                                automatic_heat_start_allowed,
                                positive_signal_active,
                                restart_block_left_s=ww_timer_restart_block_left_s,
                            ):
                                target_ww_mode = 1
                                target_ww_temp = ww_timer_target_c
                            else:
                                target_ww_mode = 0
                                target_ww_temp = CONF_WWW
                        elif manual_ww_sofort.get("release_pending"):
                            # Warmwasser sofort: nach dem Ende ohne Timer einmal Modus 0 (Rückkehr in die Automatik).
                            target_ww_mode = 0
                            target_ww_temp = CONF_WWW

                        # Nur der Luxtronik-PV-Kanal setzt diesen Merker. Ohne Vorbelegung
                        # bricht jeder WW-Befehl anderer Aktoren (iDM, Dimplex, SG-Ready)
                        # die Zykluslogik mit UnboundLocalError ab („Fehler Logik“).
                        heatpump_pv_ww_write = False
                        if luxtronik_pv_direct:
                            if (heatpump_pv_output.get("start") or heatpump_pv_output.get("keep")):
                                ww_positive_output_hard_blocked = bool(heatpump_pv_contract.get("protection_reason"))
                            if (not ww_positive_output_hard_blocked and not force_pause
                                    and not price_boost_active and not predump_heatpump_active
                                    and not manual_ww_active):
                                # Ein alter aggregierter Boost-Permissionwert ist
                                # kein Ersatz für den vorbereiteten PV-Kanalintent.
                                normal_ww = heatpump_pv_contract.get("comfort_ww") or {}
                                target_ww_mode = 1 if normal_ww.get("active") else None
                                target_ww_temp = normal_ww.get("target_c") if normal_ww.get("active") else None
                            target_ww_mode, target_ww_temp, heatpump_pv_ww_write = luxtronik_pv_ww_overlay(
                                heatpump_pv_output, target_ww_mode, target_ww_temp,
                            )
                        if ww_path_no_writer:
                            # SG-Ready-Kontakt oder iDM mit zentralem Besitzer: Der WW-Pfad
                            # schreibt nicht (siehe oben), weder Freigabe noch Rücknahme.
                            target_ww_mode = None
                            target_ww_temp = None

                        # Zirkulationstimer (laeuft IMMER, unabhaengig von force_ww/force_pause)
                        # WW_CIRC_BOOST kann target_circ auf 1 erzwingen, aber nicht loeschen.
                        if WW_TIMER_ENABLE and not force_pause:
                            if WW_CIRC_VON <= WW_CIRC_BIS:
                                in_circ = (WW_CIRC_VON <= current_hour_decimal < WW_CIRC_BIS)
                            else:
                                in_circ = (current_hour_decimal >= WW_CIRC_VON or current_hour_decimal < WW_CIRC_BIS)

                            if in_circ and (WW_CIRC_ON + WW_CIRC_OFF) > 0:
                                cycle_time_minutes = (now.hour * 60 + now.minute) % (WW_CIRC_ON + WW_CIRC_OFF)
                                target_circ = 1 if cycle_time_minutes < WW_CIRC_ON else 0
                            else:
                                target_circ = 0
                            # Nur frische tatsächliche WW-Bereitung darf nach
                            # kurzer Einschaltentprellung den Timer übersteuern.
                            _ww_circ_boost = ww_circulation_boost_contract(
                                circ_boost_enabled=bool(WW_CIRC_BOOST),
                                legacy_force_ww=bool(force_ww),
                                pv_direct=bool(luxtronik_pv_direct),
                                pv_output=heatpump_pv_output,
                                observation={
                                    "sample_ts": wp_status.get("source_ts"),
                                    "fresh": wp_status.get("valid") is True and wp_status.get("source_fresh") is True,
                                    "compressor_running": wp_compressor_running_now if wp_compressor_observation_valid else None,
                                    "ww_running": (luxtronik_ww_runtime_state(wp_status, wp_data).get("ww_running") is True
                                        and _safe_int(wp_data.get("Betriebsart", wp_status.get("Betriebsart")), -1) == 1),
                                },
                                previous=ww_circ_boost_state,
                                now_s=time.time(),
                            )
                            ww_circ_boost_state = _ww_circ_boost
                            if _ww_circ_boost["force_on"]:
                                target_circ = 1
                                ww_circ_boost_source = _ww_circ_boost["source"]

                        pv_ww_contract_withdrawal = bool(
                            luxtronik_pv_direct and heatpump_pv_output.get("withdraw"))
                        ww_cycle_abort_allowed = bool(
                            pv_ww_contract_withdrawal or
                            heatpump_soc_stop
                            or (heatpump_grid_safety_stop and _safe_float(soc, 0.0) <= _safe_float(MIN_SOC, 80.0))
                            or heatpump_ww_price_stop_allowed(
                                price_action,
                                wp_last_ww_cycle_start_ts,
                            )
                            or not AUTO_MODE
                            or not wp_write_allowed
                            or ww_positive_output_hard_blocked
                            or bool(
                                restart_revalidation.get("ww_hold_restored")
                                and not wp_status.get("valid")
                            )
                        )
                        ww_cycle_guard = heatpump_ww_cycle_min_runtime_guard(
                            target_ww_mode,
                            target_ww_temp,
                            wp_status,
                            wp_data,
                            started_ts=wp_last_ww_cycle_start_ts,
                            latched_target_c=wp_last_ww_cycle_target_c,
                            min_runtime_s=heat_policy.WW_CYCLE_MIN_RUNTIME_S,
                            abort_allowed=ww_cycle_abort_allowed,
                            retain_episode=bool(wp_type == 0),
                            physical_running=(
                                luxtronik_ww_runtime_contract.get("state")
                                == "ww_running"
                                if wp_type == 0
                                else None
                            ),
                        )
                        if ww_cycle_guard.get("hold_active") and (time.time() - last_ww_off_guard_log_time) > 300.0:
                            logger.info(
                                "WW-Zyklus gehalten: Mindestlaufzeit noch %.1f Min, Ziel %.1f°C.",
                                _safe_float(ww_cycle_guard.get("remaining_s"), 0.0) / 60.0,
                                _safe_float(ww_cycle_guard.get("target_c"), 0.0),
                            )
                            last_ww_off_guard_log_time = time.time()
                        target_ww_mode = ww_cycle_guard.get("target_ww_mode")
                        target_ww_temp = ww_cycle_guard.get("target_ww_temp")
                        if ww_positive_output_hard_blocked and not ww_path_no_writer:
                            target_ww_mode = 0
                            target_ww_temp = CONF_WWW
                        if ww_path_no_writer:
                            # Auch ein Zyklus-Halt entsteht dort nicht aus dem WW-Pfad.
                            target_ww_mode = None
                            target_ww_temp = None
                        wp_last_ww_cycle_start_ts = _safe_float(ww_cycle_guard.get("started_ts"), 0.0)
                        wp_last_ww_cycle_target_c = _safe_float(ww_cycle_guard.get("target_c"), 0.0)

                        # ── WW Setpoint Refresh-Logik ──────────────────────────────────────
                        # Die Luxtronik SHI kann externe Register zuruecksetzen. Deshalb ist
                        # der Live-Status die fuehrende Referenz: passt er bereits, wird kein
                        # identischer Timerwert erneut auf den Bus geschrieben. Nur ohne
                        # Live-Status bleibt ein gedehnter Blind-Heartbeat als Sicherheitsnetz.
                        WW_HEARTBEAT_SECS = 900  # Blind-Heartbeat nur ohne Live-Status
                        WW_COOLDOWN_SECS  = 15   # Cooldown nach Write (Luxtronik Verarbeitungszeit)
                        ww_boost_owner_recent = bool(
                            (active_boost_type or force_pause)
                            and (time.time() - float(last_wp_command_time or 0.0)) < max(WW_COOLDOWN_SECS, 30.0)
                        )
                        if manual_ww_sofort_active:
                            # Warmwasser sofort: Karenz des eigenen Befehls statt Boost-/Pausen-Cooldown.
                            ww_boost_owner_recent = bool(manual_ww_sofort.get("command_hold"))

                        time_since_last_ww_cmd = time.time() - getattr(wp, 'last_ww_cmd_time', 0)
                        send_ww_mode, send_ww_temp, ww_update_reason = luxtronik_ww_command_request(
                            target_ww_mode,
                            target_ww_temp,
                            wp_status,
                            wp_data,
                            getattr(wp, 'last_ww_mode', None),
                            getattr(wp, 'last_ww_temp', None),
                            time_since_last_ww_cmd,
                            ww_boost_owner_recent,
                            WW_COOLDOWN_SECS,
                            WW_HEARTBEAT_SECS,
                            persistent_timer_target=manual_ww_sofort_active or bool(  # Warmwasser sofort: Soll bleibt bis zum Ende
                                wp_type == 0 and WW_TIMER_ENABLE
                                and not force_ww and not force_pause
                                and not ww_positive_output_hard_blocked
                                and target_ww_mode == 1
                                and target_ww_temp is not None and ww_timer_target_c is not None
                                and abs(float(target_ww_temp) - float(ww_timer_target_c)) <= 0.05
                            ),
                            # Eine Absenkung wartet konservativ auf das bestätigte
                            # Ende eines laufenden WW-Zyklus. Boost-/Schutzpfade
                            # behalten ihre vorgelagerten Rücknahmebedingungen.
                            timer_reduction_allowed=(
                                luxtronik_ww_runtime_contract.get("state") == "not_running"
                            ),
                        )

                        ww_positive_bookkeeping_active = bool(
                            heatpump_positive_signal_started_ts > 0.0
                            or boost_active
                            or price_boost_active
                        )
                        ww_budget_release_readback_confirmed = bool(
                            luxtronik_ww_budget_loss_effective_block
                            and ww_positive_bookkeeping_active
                            and send_ww_mode is None
                            and luxtronik_ww_target_readback_confirmed(
                                target_ww_mode,
                                target_ww_temp,
                                wp_status,
                            )
                        )
                        if ww_budget_release_readback_confirmed:
                            heatpump_positive_signal_started_ts = 0.0
                            heatpump_positive_signal_demand_class = "none"
                            heatpump_positive_signal_restored_unconfirmed = False
                            heatpump_positive_signal_start_reservation_allowed = False
                            heatpump_positive_signal_hold_guard = {}
                            heatpump_boost_permission_active = False
                            boost_active = False
                            price_boost_active = False
                            wp_last_pv_boost_stop_ts = time.time()
                            heatpump_budget_demand_active_class = "none"
                            heatpump_budget_demand_first_seen_ts = 0.0
                            deficit_start_time = None
                            pv_boost_pending_start = None
                            cycle_actions.append({
                                "action": "ww_boost_budget_release",
                                "owner": "luxtronik_ww",
                                "confirmed": True,
                                "confirmation_source": "fresh_shi_readback",
                                "mode": target_ww_mode,
                                "target_c": target_ww_temp,
                                "new_start_requires_followup_budget": True,
                            })

                        if ww_update_reason is not None and send_ww_mode == 0:
                            ww_below_target, ww_actual_c, ww_target_c = heatpump_ww_temperature_below_target(
                                wp_status,
                                wp_data,
                                target_ww_temp,
                                CONF_WWW,
                            )
                            ww_off_abort_allowed = bool(
                                pv_ww_contract_withdrawal or
                                heatpump_soc_stop
                                or (heatpump_grid_safety_stop and _safe_float(soc, 0.0) <= _safe_float(MIN_SOC, 80.0))
                                or heatpump_ww_price_stop_allowed(
                                    price_action,
                                    wp_last_ww_cycle_start_ts,
                                )
                                or not AUTO_MODE
                                or not wp_write_allowed
                                or ww_positive_output_hard_blocked
                            )
                            if (
                                (
                                    luxtronik_ww_runtime_contract.get("state")
                                    in ("ww_running", "unknown")
                                    if wp_type == 0
                                    else heatpump_ww_cycle_running(
                                        wp_status,
                                        wp_data,
                                        ww_requested=True,
                                    )
                                )
                                and ww_below_target
                                and not ww_off_abort_allowed
                            ):
                                if (time.time() - last_ww_off_guard_log_time) > 300.0:
                                    logger.warning(
                                        "WP-Schutz: Blockiere unplausibles WW-Off-Kommando "
                                        "(Verdichter läuft, Temp %s°C < Ziel %s°C, keine harte Abbruchfreigabe).",
                                        ww_actual_c,
                                        ww_target_c,
                                    )
                                    last_ww_off_guard_log_time = time.time()
                                send_ww_mode = None
                                ww_update_reason = None

                        if (
                            ww_positive_output_hard_blocked
                            and send_ww_mode == 1
                        ):
                            send_ww_mode = 0
                            send_ww_temp = CONF_WWW
                            ww_update_reason = "positive_output_cycle_blocked"

                        if ww_update_reason is not None and send_ww_mode is not None:
                            ww_channel_owner = (
                                "manual" if manual_ww_sofort_active else
                                "pv" if (
                                    heatpump_pv_ww_write
                                    or (
                                        send_ww_mode == 0
                                        and heatpump_pv_output.get("withdraw")
                                    )
                                ) else
                                "predump" if predump_heatpump_active else
                                "price" if price_boost_active else
                                "timer"
                            )
                            ww_positive_start_attempt = bool(
                                send_ww_mode == 1
                                and ww_channel_owner != "timer"
                                and heatpump_positive_signal_started_ts <= 0.0
                            )
                            ww_positive_stop_attempt = bool(
                                (
                                    send_ww_mode == 0
                                    or luxtronik_ww_budget_loss_effective_block
                                )
                                and ww_positive_bookkeeping_active
                            )
                            if ww_positive_stop_attempt:
                                heatpump_positive_output_blocked_this_cycle = True
                                heatpump_positive_output_block_reasons.append(
                                    "ww_positive_output_stop"
                                )
                                automatic_heat_start_allowed = False
                                central_heatpump_command_cap_w = 0
                            # Ein unveränderter, noch ungesendeter PV-Auftrag steht
                            # bereits im Vertrag. Der Kanalautomat prüft ihn weiter;
                            # eine neue WW-Absicht samt Log würde nur dieselbe Sperre
                            # in jedem Umlauf erneut anbieten.
                            ww_intent_key = (ww_channel_owner, send_ww_mode, send_ww_temp,
                                             heatpump_pv_contract.get("request_id"),
                                             heatpump_pv_contract.get("revision"))
                            ww_pending_pv_intent = bool(
                                isinstance(wp, SafeLuxtronik) and ww_channel_owner == "pv"
                                and heatpump_pv_contract.get("control_mode") == "measured"
                                and send_ww_mode == 1
                                and not (heatpump_pv_contract.get("command") or {}).get("issued_ts"))
                            if (ww_pending_pv_intent
                                    and getattr(wp, "last_pending_pv_ww_intent", None) == ww_intent_key):
                                pass
                            elif request_heatpump_channel(wp, "ww", send_ww_mode, send_ww_temp, owner=ww_channel_owner):
                                wp.last_pending_pv_ww_intent = ww_intent_key if ww_pending_pv_intent else None
                                if manual_ww_sofort_active and send_ww_mode == 1:
                                    manual_ww_write_failures = 0  # Warmwasser sofort
                                if ww_positive_start_attempt:
                                    heatpump_positive_signal_retry_not_before_ts = 0.0
                                if not isinstance(wp, SafeLuxtronik):
                                    wp.last_ww_mode = send_ww_mode
                                    wp.last_ww_temp = send_ww_temp
                                    wp.last_ww_cmd_time = time.time()
                                if ww_positive_stop_attempt:
                                    heatpump_positive_signal_started_ts = 0.0
                                    heatpump_positive_signal_demand_class = "none"
                                    heatpump_positive_signal_restored_unconfirmed = False
                                    heatpump_positive_signal_start_reservation_allowed = False
                                    heatpump_positive_signal_hold_guard = {}
                                    heatpump_boost_permission_active = False
                                    boost_active = False
                                    price_boost_active = False
                                    wp_last_pv_boost_stop_ts = time.time()
                                    heatpump_budget_demand_active_class = "none"
                                    heatpump_budget_demand_first_seen_ts = 0.0
                                    deficit_start_time = None
                                    pv_boost_pending_start = None
                                    cycle_actions.append({
                                        "action": "ww_boost_budget_release",
                                        "owner": "luxtronik_ww",
                                        "confirmed": True,
                                        "mode": send_ww_mode,
                                        "target_c": send_ww_temp,
                                        "new_start_requires_followup_budget": True,
                                    })
                                elif (
                                    send_ww_mode == 1
                                    and luxtronik_boost_target_active
                                ):
                                    heatpump_boost_permission_active = True
                                if (
                                    not ww_positive_stop_attempt
                                    and
                                    send_ww_mode == 1
                                    and ww_channel_owner != "timer"
                                    and (
                                        heatpump_positive_signal_restored_unconfirmed
                                        or heatpump_positive_signal_started_ts <= 0.0
                                    )
                                ):
                                    heatpump_positive_signal_started_ts = time.time()
                                    heatpump_positive_signal_demand_class = (
                                        heatpump_budget_demand_class
                                    )
                                    heatpump_positive_signal_hold_guard = (
                                        control_time.begin_guard(
                                            HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
                                            control_time.sample(),
                                            minimum_s=(
                                                HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S
                                            ),
                                            epoch_mode=(
                                                control_time.EPOCH_MODE_SAME_BOOT_MONOTONIC
                                            ),
                                        )
                                    )
                                    heatpump_positive_signal_start_reservation_allowed = (
                                        True
                                    )
                                    if heatpump_positive_signal_restored_unconfirmed:
                                        restart_revalidation[
                                            "positive_signal_restore_status"
                                        ] = "new_positive_command_confirmed"
                                    heatpump_positive_signal_restored_unconfirmed = (
                                        False
                                    )
                                    wp_last_pv_boost_start_ts = 0.0
                                    heatpump_positive_signal_window = (
                                        build_heatpump_positive_signal_window(
                                            heatpump_positive_signal_started_ts,
                                            compressor_running=(
                                                wp_compressor_running_now
                                            ),
                                            signal_hold_guard=(
                                                heatpump_positive_signal_hold_guard
                                            ),
                                            clock_sample=control_time.sample(),
                                            start_reservation_allowed=(
                                                heatpump_positive_signal_start_reservation_allowed
                                            ),
                                            start_reservation_max_s=heatpump_start_reservation_max_s,
                                            now_ts=time.time(),
                                        )
                                    )
                                    heatpump_positive_signal_hold_guard = copy.deepcopy(
                                        heatpump_positive_signal_window.get(
                                            "hold_guard"
                                        )
                                        or {}
                                    )
                                elif (
                                    not ww_positive_stop_attempt
                                    and send_ww_mode == 0
                                ):
                                    heatpump_positive_signal_started_ts = 0.0
                                    heatpump_positive_signal_demand_class = "none"
                                    heatpump_positive_signal_restored_unconfirmed = False
                                    heatpump_positive_signal_start_reservation_allowed = False
                                    heatpump_positive_signal_hold_guard = {}
                                if ww_update_reason == "blind_heartbeat":
                                    logger.debug(f"WW Blind-Heartbeat: Mode={send_ww_mode}, Temp={send_ww_temp}")
                                elif isinstance(wp, SafeLuxtronik):
                                    # Nur eine Absicht: Ob und wann geschrieben wird,
                                    # entscheidet der Kanalautomat (heatpump_channel_dispatch).
                                    ww_intent = (send_ww_mode, send_ww_temp, ww_update_reason)
                                    if ww_intent != getattr(wp, "last_logged_ww_intent", None):
                                        logger.info(f"WW Timer/Boost Absicht: Mode={send_ww_mode}, Temp={send_ww_temp} ({ww_update_reason}); Ausgabe über den Kanalautomaten")
                                        wp.last_logged_ww_intent = ww_intent
                                else:
                                    logger.info(f"WW Timer/Boost Set: Mode={send_ww_mode}, Temp={send_ww_temp} ({ww_update_reason})")
                            else:
                                if ww_positive_start_attempt:
                                    heatpump_positive_signal_retry_not_before_ts = max(
                                        heatpump_positive_signal_retry_not_before_ts,
                                        time.time() + 60.0,
                                    )
                                if manual_ww_sofort_active and send_ww_mode == 1:
                                    manual_ww_write_failures += 1  # Warmwasser sofort: 5 Fehlschläge in Folge beenden den Befehl
                                logger.warning(
                                    "WW Timer/Boost konnte nicht geschrieben werden: Mode=%s, Temp=%s (%s).",
                                    send_ww_mode,
                                    send_ww_temp,
                                    ww_update_reason,
                                )

                        if target_circ is not None:
                            # Zirkulation: Statuswechsel sofort schreiben, plus 90s-Heartbeat
                            # (SHI-Register werden intern periodic zurueckgesetzt wie WW/HZ)
                            time_since_last_circ_cmd = time.time() - getattr(wp, 'last_circ_cmd_time', 0)
                            circ_mode_changed = getattr(wp, 'last_circ_mode', None) != target_circ
                            circ_heartbeat    = time_since_last_circ_cmd >= WW_HEARTBEAT_SECS

                            if circ_mode_changed or circ_heartbeat:
                                success_circ = wp.write_zirkulation(target_circ)
                                if success_circ:
                                    wp.last_circ_mode = target_circ
                                    wp.last_circ_cmd_time = time.time()
                                    if circ_heartbeat and not circ_mode_changed:
                                        logger.debug(f"Zirkulation Heartbeat: {target_circ}")
                                    else:
                                        (logger.info if ww_circ_boost_source else logger.debug)(
                                            "Zirkulation Set: %s%s",
                                            target_circ,
                                            f" (Boost: {ww_circ_boost_source})" if ww_circ_boost_source else "",
                                        )
                                else:
                                    # GANZ WICHTIG: mode auf target_circ setzen, auch bei Fehler!
                                    # Wenn es auf 'None' bleibt, versucht die nächste Iteration (2 Sek später)
                                    # wieder zu senden, weil "circ_mode_changed" dann True ist -> DEADLOCK / SPAMMING!
                                    wp.last_circ_mode = target_circ
                                    wp.last_circ_cmd_time = time.time()
                                    logger.error(f"Zirkulation Set {target_circ} via Modbus abgewiesen! (Sperre für Heartbeat-Zeit)")

                except Exception as req_err: logger.error(f"Fehler Logik: {req_err}")

            # Warmwasser sofort: Läuft der WP-Regelblock nicht (manueller WP-Boost, Automatik aus, keine Wärmepumpe), führt
            # niemand den Nutzerbefehl aus. Derselbe Vertrag setzt einen aktiven Zustand dann ehrlich zurück (Ereignis abort,
            # Flag bleibt -> Anzeige 'angefordert', Neustart sobald die Automatik wieder läuft); ein angeforderter Befehl
            # bleibt wartend, ein abgelaufenes Flag wird entfernt.
            manual_ww_sofort_flag_path = "/var/www/html/ramdisk/manual_ww_boost.flag"
            if wp_type == 0 and (os.path.exists(FLAG_FILE) or AUTO_MODE != 1 or not wp) and (
                manual_ww_sofort_state.get("active")
                or manual_ww_sofort_state.get("pending")
                or os.path.exists(manual_ww_sofort_flag_path)
            ):
                try:
                    manual_ww_skip_flag_ts = float(os.path.getmtime(manual_ww_sofort_flag_path))
                except OSError:
                    manual_ww_skip_flag_ts = 0.0
                manual_ww_skip_reason = (
                    "manual_boost" if os.path.exists(FLAG_FILE)
                    else ("automatic_off" if AUTO_MODE != 1 else "heatpump_unavailable")
                )
                manual_ww_sofort = luxtronik_manual_ww_sofort_contract(
                    manual_ww_sofort_state,
                    flag_present=manual_ww_skip_flag_ts > 0.0,
                    flag_ts=manual_ww_skip_flag_ts,
                    duration_s=float(WW_SOFORT_DURATION) * 60.0,
                    now_ts=time.time(),
                    target_c=_safe_float(manual_ww_sofort_state.get("target_c"), 0.0),
                    write_allowed=False,
                    control_inactive_reason=manual_ww_skip_reason,
                    timer_enabled=bool(WW_TIMER_ENABLE),
                )
                manual_ww_sofort_state = manual_ww_sofort["state"]
                manual_ww_write_failures = 0
                for manual_ww_event in manual_ww_sofort["events"]:
                    manual_ww_kind = str(manual_ww_event.get("event") or "")
                    manual_ww_why = str(manual_ww_event.get("reason") or "")
                    if manual_ww_kind == "abort":
                        logger.warning(
                            "WW-Sofort ausgesetzt: %s; der Befehl bleibt angefordert, bis die Automatik wieder "
                            "übernimmt oder die Dauer abläuft.",
                            manual_ww_sofort_reason_text(manual_ww_why),
                        )
                    elif manual_ww_kind == "end":
                        logger.info("WW-Sofort beendet: %s.", manual_ww_sofort_reason_text(manual_ww_why))
                    cycle_actions.append({
                        "action": "manual_ww_sofort_%s" % manual_ww_kind,
                        "owner": "manual_ww_sofort",
                        "reason": manual_ww_why,
                        "target_c": _safe_float(manual_ww_sofort_state.get("target_c"), 0.0),
                        "until_ts": manual_ww_sofort["until_ts"],
                    })
                if manual_ww_sofort["remove_flag"]:
                    try:
                        os.remove(manual_ww_sofort_flag_path)
                    except OSError:
                        pass

            if isinstance(wp, SafeLuxtronik):
                heat_tariff_runtime, heat_tariff_shift = run_heat_tariff_cycle(
                    current_config, locals(), heatpump_channel_controller.checkpoint,
                    locals().get("heat_tariff_runtime"), now=time.time())
                heat_tariff_storage_hold = read_heat_tariff_storage_hold(
                    current_config, heatpump_channel_controller.checkpoint, now=time.time())
                _channel_ww = heatpump_channel_controller.checkpoint["channels"]["ww"]
                _channel_ww_guard = heatpump_ww_cycle_min_runtime_guard(
                    0, None, wp_status, wp_data,
                    started_ts=wp_last_ww_cycle_start_ts,
                    latched_target_c=_channel_ww.get("target_c") or wp_last_ww_cycle_target_c,
                    now_ts=time.time(), abort_allowed=False, retain_episode=True,
                    physical_running=bool(luxtronik_ww_runtime_contract.get("ww_running")),
                )
                if (_channel_ww.get("possible_effect")
                        and wp_compressor_observation_valid
                        and luxtronik_ww_runtime_contract.get("ww_running")
                        and wp_last_ww_cycle_start_ts <= 0.0):
                    wp_last_ww_cycle_start_ts = _safe_float(_channel_ww_guard.get("started_ts"), 0.0)
                    wp_last_ww_cycle_target_c = _safe_float(_channel_ww_guard.get("target_c"), 0.0)
                heatpump_channel_stop_allowed = {"ww": not _channel_ww_guard["hold_active"]}
                # Ein Entscheidungsfehler erzeugt weder neue Starts noch normale Entzüge.
                # Nutzer-Aus und unabhängige Schutzfälle gehen weiter über den Einzelentscheider.
                release_fault_holds_output = bool(source_recovery_release_failed and AUTO_MODE == 1
                    and not heatpump_emergency_veto
                    and not heatpump_pv_output.get("protection_reason")
                    and not any(reason in ("manual_user_off", "manual_source_temperature_stop",
                                           "pre_control_independent_safety_stop", "soc_below_stop_threshold")
                                for reason in heatpump_positive_output_block_reasons))
                if release_fault_holds_output:
                    wp.channel_intents = []
                    heatpump_channel_dispatch = {"actions": [], "hold": {},
                        "reason": "source_recovery_release_fault"}
                else:
                    heatpump_channel_dispatch = heatpump_channel_controller.cycle(
                        locals(), wp, clock_sample=control_time.sample())
                heatpump_pv_state["command"] = heatpump_channel_controller.pv_command(
                    heatpump_pv_state.get("command"))
                heatpump_pv_contract["command"] = copy.deepcopy(heatpump_pv_state["command"])
                _owned_channels = heatpump_channel_controller.checkpoint["channels"]
                last_wp_command_time = max(
                    _channel_command_ts_before_policy,
                    getattr(wp, "last_sent_hz_time", 0.0),
                    getattr(wp, "last_sent_ww_time", 0.0))
                wp_last_pv_boost_stop_ts = max(
                    [_channel_stop_ts_before_policy] + [value["withdraw_ack_ts"] or 0.0
                                                       for value in _owned_channels.values()
                                                       if value["owner"] is not None])
                _effect_channels = [value for value in _owned_channels.values() if value["possible_effect"]]
                boost_active = bool(_effect_channels)
                price_boost_active = any(value["owner"] in ("price", "predump") for value in _effect_channels)
                _actual_sent = [value["sent_ts"] for value in _effect_channels if value["sent_ts"] is not None]
                heatpump_positive_signal_started_ts = min(_actual_sent) if _actual_sent else 0.0
                if heatpump_positive_signal_started_ts:
                    if heatpump_positive_signal_started_ts == _channel_signal_ts_before_policy:
                        heatpump_positive_signal_hold_guard = _channel_signal_guard_before_policy
                    else:
                        heatpump_positive_signal_hold_guard = control_time.begin_guard(
                            HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
                            heatpump_channel_controller.clock,
                            minimum_s=HEATPUMP_POSITIVE_SIGNAL_MIN_HOLD_S,
                            epoch_mode=control_time.EPOCH_MODE_SAME_BOOT_MONOTONIC)
                if not _effect_channels:
                    heatpump_positive_signal_demand_class = "none"
                    heatpump_positive_signal_hold_guard = {}
                elif (manual_ww_sofort_state.get("active")
                        and manual_ww_sofort_state.get("readback_confirmed")):
                    # WW-Sofort übernimmt den vorhandenen Gerätelauf; die
                    # ursprüngliche SoC-Episode und Signalkante bleiben erhalten.
                    heatpump_positive_signal_demand_class = "ww_immediate_manual"
                elif any(value["owner"] == "pv" for value in _effect_channels):
                    heatpump_positive_signal_demand_class = "pv_surplus"
                elif any(value["owner"] == "predump" for value in _effect_channels):
                    heatpump_positive_signal_demand_class = "pre_dump"
                elif any(value["owner"] == "price" for value in _effect_channels):
                    heatpump_positive_signal_demand_class = "price"
                for _event in heatpump_channel_dispatch["actions"]:
                    # Stabile Aktionskennung für die typisierte Historie; die
                    # Kanalaktion steht getrennt. Ein Transport-ACK ist kein Readback.
                    _channel_action = (copy.deepcopy(_event.get("action"))
                                       if isinstance(_event.get("action"), dict) else {})
                    _outcome = _event.get("outcome")
                    cycle_actions.append({
                        "action": "shi_channel_output",
                        "channel_action": _channel_action,
                        "outcome": _outcome,
                        "reason": "%s:%s:%s" % (_channel_action.get("channel"),
                                                _channel_action.get("kind"), _outcome),
                        "attempted": _outcome in ("written", "write_failed"),
                        "command_sent": _outcome == "written",
                        "confirmed": False,
                        "readback_confirmed": False,
                    })
                # Absichtsannahme ist weder Transport- noch Readbackbestätigung.
                for _event in cycle_actions:
                    if _event.get("action") in ("boost_start", "boost_stop", "ww_boost_budget_release"):
                        _event["confirmed"] = False
                        _event["signal_confirmed"] = False
                        _event["intent_accepted"] = True
                if (manual_boost_command.get("action") == "off"
                        and all(not value.get("alarm") and not value["possible_effect"]
                                and (channel == "hz"
                                     or value["state"] == "frei" and value["withdraw_ack_ts"] is not None)
                                for channel, value in _owned_channels.items())):
                    consume_manual_boost_command(manual_boost_command)
                # WW-Sofort bleibt angefordert, meldet eine Rücknahme oder Sperre
                # des Warmwasserkanals aber ehrlich (einmal je Unterbrechung im Log).
                manual_ww_sofort_state = manual_ww_sofort_hold_annotation(
                    manual_ww_sofort_state,
                    (heatpump_channel_dispatch.get("hold") or {}).get("ww"),
                    now_ts=time.time(),
                )
                _ww_interrupt_text = str(manual_ww_sofort_state.get("status_text") or "")
                if _ww_interrupt_text and _ww_interrupt_text != manual_ww_sofort_interrupt_logged:
                    logger.warning("WW-Sofort %s.", _ww_interrupt_text)
                manual_ww_sofort_interrupt_logged = _ww_interrupt_text

            # WW-Halt einmal bestimmen, bevor beide Laufzeitexporte entstehen.
            ww_cycle_min_runtime_remaining_s = max(
                0.0, heat_policy.WW_CYCLE_MIN_RUNTIME_S
                - max(0.0, time.time() - wp_last_ww_cycle_start_ts),
            ) if wp_last_ww_cycle_start_ts else 0.0

            # 3. Daten schreiben
            manual_heatpump_active = bool(
                manual_boost_command.get("valid")
                and manual_boost_command.get("action") == "on"
            )
            manual_ww_boost_active_export = os.path.exists("/var/www/html/ramdisk/manual_ww_boost.flag")
            heatpump_boost_owner = "none"
            if predump_heatpump_active:
                heatpump_boost_owner = "predump_heatpump"
            elif price_boost_active:
                if market_heatpump_active:
                    heatpump_boost_owner = "market_plan_heatpump"
                elif legacy_price_heatpump_active:
                    heatpump_boost_owner = "price_plan_heatpump"
                else:
                    heatpump_boost_owner = "legacy_price_heatpump"
            elif pv_pause_active:
                heatpump_boost_owner = "source_recovery_heatpump" if pv_pause_owner == "source_recovery_heatpump" else "legacy_pv_pause"
            elif manual_heatpump_active:
                heatpump_boost_owner = "manual_heatpump"
            elif manual_ww_boost_active_export:
                heatpump_boost_owner = "manual_ww_heatpump"
            elif boost_active:
                heatpump_boost_owner = "storage_budget_heatpump"

            if heat_policy_decision is None:
                heat_policy_decision = heat_policy.decide_heat_policy(
                    heat_policy.HeatPolicyInput(
                        now_ts=time.time(),
                        auto_enabled=bool(AUTO_MODE == 1),
                        heat_enabled=bool(wp),
                        heatpump_configured=bool(wp),
                        heater_configured=False,
                    )
                )
            heat_policy_export = heat_policy_decision.as_dict()
            heat_policy_export.update({
                "ts": int(time.time()),
                "time": now.isoformat(timespec="seconds"),
                "service": "energy_manager",
                "domain": "heatpump",
                "hal_output": True,
                "runtime_enabled": bool(heat_policy_runtime_enabled),
                "boost_delivered_kwh": round(max(0.0, _safe_float(heat_policy_boost_delivered_kwh, 0.0)), 4),
                "price_block_started_ts": int(heat_price_block_started_ts or 0),
                "price_block_control_authorized": False,
                "price_gate_reason": heat_policy_price_gate_reason,
            })
            if heat_forecast_result is not None:
                heat_policy_export["forecast_input"] = heat_forecast_result.as_dict()

            # Die Fristwahl mit der tatsächlich gesendeten Kante sichern,
            # bevor ein späterer Umlauf Klasse oder Konfiguration ändern kann.
            heatpump_soc_runtime_episodes["signal"] = soc_runtime_episode(
                heatpump_soc_runtime_episodes.get("signal"),
                signal_started_ts=heatpump_positive_signal_started_ts,
                compressor_started_ts=wp_last_pv_boost_start_ts or (
                    wp_compressor_last_start_ts if heatpump_positive_signal_started_ts else None),
                min_runtime_min=(PREDUMP_HEATPUMP_MIN_RUNTIME_MIN
                    if heatpump_positive_signal_demand_class == "pre_dump" else WP_MIN_RUNTIME_MIN),
                now_ts=time.time(),
                runtime_class="predump" if heatpump_positive_signal_demand_class == "pre_dump" else "general")
            heatpump_soc_runtime_episodes_restored = False

            idm_cooling_diag = idm_cooling_diagnostics(
                wp_type,
                wp_data,
                getattr(wp, "curr_ext_khl", False) if wp else False,
            )
            dimplex_sg_readback_state = wp_data.get("dimplex_sg_readback_state")
            dimplex_sg_readback_ts = _safe_float(
                wp_data.get("dimplex_sg_readback_ts"),
                0.0,
            )
            dimplex_sg_readback_source = str(
                wp_data.get("dimplex_sg_readback_source") or ""
            )
            dimplex_sg_readback_confirmed = bool(
                wp_data.get("dimplex_sg_readback_confirmed") is True
                and dimplex_sg_readback_state is not None
                and dimplex_sg_readback_ts > 0.0
            )
            dimplex_write_readback_ts = _safe_float(
                getattr(wp, "last_sg_readback_ts", 0.0) if wp else 0.0,
                0.0,
            )
            if (
                wp_type == 5
                and wp
                and getattr(wp, "last_sg_readback_state", None) is not None
                and dimplex_write_readback_ts > dimplex_sg_readback_ts
            ):
                dimplex_sg_readback_state = int(wp.last_sg_readback_state)
                dimplex_sg_readback_ts = dimplex_write_readback_ts
                dimplex_sg_readback_source = "dimplex_modbus_confirmed_readback"
                dimplex_sg_readback_confirmed = True

            heatpump_pv_command = heatpump_pv_state.get("command") or {}
            private_command_observation = (heatpump_pv_contract.get("command") or heatpump_pv_command)
            if private_command_observation.get("prepared_ts") or private_command_observation.get("issued_ts"):
                private_command_observation = copy.deepcopy(private_command_observation)
                private_command_observation["schema"] = "heatpump_pv_command_state_v1"
                private_command_observation.setdefault("prepared_ts", private_command_observation.get("issued_ts"))
                heatpump_pv_state["intent_persisted"] = bool(
                    persist_heatpump_pv_command_checkpoint(private_command_observation, now_s=time.time()))
            heatpump_pv_transition = {
                "request_id": heatpump_pv_state.get("request_id"),
                "revision": heatpump_pv_state.get("revision"),
                "requested": heatpump_pv_state.get("requested"),
                "issued_ts": heatpump_pv_command.get("issued_ts"),
                "confirmed": heatpump_pv_command.get("confirmed"),
                "withdrawal_confirmed": heatpump_pv_command.get("withdrawal_confirmed"),
            }
            json_export = {
                **({"heat_tariff_shift": copy.deepcopy(heat_tariff_shift)}
                   if isinstance(wp, SafeLuxtronik) and heat_tariff_shift else {}),
                "heatpump_channel_checkpoint": copy.deepcopy(heatpump_channel_controller.checkpoint) if isinstance(wp, SafeLuxtronik) else None,
                "heatpump_channel_dispatch": copy.deepcopy(heatpump_channel_dispatch),
                "heatpump_pv_day_protection": copy.deepcopy(heatpump_channel_controller.checkpoint.get("pv_day_protection", {})) if isinstance(wp, SafeLuxtronik) else {},
                "heatpump_channel_alarm": {
                    "active": bool(isinstance(wp, SafeLuxtronik) and any(
                        state.get("alarm") for state in heatpump_channel_controller.checkpoint["channels"].values())),
                    "channels": [name for name, state in heatpump_channel_controller.checkpoint["channels"].items()
                                 if state.get("alarm")] if isinstance(wp, SafeLuxtronik) else [],
                    "reasons": {name: state.get("diagnostic")
                                for name, state in heatpump_channel_controller.checkpoint["channels"].items()
                                if state.get("alarm")} if isinstance(wp, SafeLuxtronik) else {},
                    "reason": "withdrawal_unresolved" if isinstance(wp, SafeLuxtronik) and any(
                        state.get("alarm") for state in heatpump_channel_controller.checkpoint["channels"].values()) else "",
                    "message": "Wärmepumpe: Rücknahme nicht bestätigt. Bitte SHI-Verbindung und Gerätestatus prüfen.",
                },
                "heatpump_pv_state": copy.deepcopy(heatpump_pv_state),
                "heatpump_pv_transition": heatpump_pv_transition,
                "heatpump_pv_contract": copy.deepcopy(heatpump_pv_contract),
                "heatpump_pv_hold_reason": heatpump_pv_hold_reason,
                "heatpump_grid_stop": copy.deepcopy(heatpump_grid_stop_state),
                "heatpump_pv_hold_decision": copy.deepcopy(heatpump_pv_hold_decision),
                "heatpump_pv_last_signal_release": copy.deepcopy(heatpump_pv_last_signal_release),
                "ts": now.isoformat(), "data": wp_data, "status": wp_status,
                "wp_type": wp_type,
                "automatic_heat_foreign_sg_endpoint": wp.sg_ip if automatic_heat_foreign_sg_configured else None,
                "automatic_heat_foreign_sg_release_pending": not automatic_heat_foreign_sg_release_confirmed,
                "automatic_heat_foreign_restart_not_before_ts": automatic_heat_foreign_restart_not_before_ts,
                "boost_active": boost_active, "auto_mode": AUTO_MODE,
                "daily_boost_counter": daily_boost_counter,
                "last_pv_boost_time": last_pv_boost_time,
                "last_wp_command_time": last_wp_command_time,
                "last_notstrom_status": last_notstrom_status,
                "price_boost_active": price_boost_active, "pre_pause_active": pre_pause_active,
                "market_plan_heatpump_active": bool(market_heatpump_active),
                "market_plan_heatpump_requested": bool(market_heatpump_requested),
                "market_plan_heatpump_policy_gate": (
                    "allowed"
                    if market_heatpump_active
                    else "heat_policy_runtime_required"
                    if market_heatpump_requested
                    else str(market_heatpump_release.get("reason") or "not_requested")
                ),
                "market_plan_action": market_heatpump_release.get("action"),
                "market_plan_reason": market_heatpump_release.get("reason"),
                "legacy_price_heatpump_active": bool(legacy_price_heatpump_active),
                "pv_pause_active": pv_pause_active, "success": success, "error": wp_error_msg,
                "pv_pause_owner": pv_pause_owner,
                "pv_pause_start_time": pv_pause_start_time,
                "free_for_limbs_w": free_for_limbs_w, "storage_state": storage_state_name,
                "heatpump_budget_w": heatpump_budget_w,
                "heatpump_accounting_budget_w": heatpump_accounting_budget_w,
                "central_heatpump_command_cap_w": central_heatpump_command_cap_w,
                "central_heatpump_effective_budget_w": central_heatpump_effective_budget_w,
                "central_heatpump_effective_budget_source": (
                    central_heatpump_effective_budget_source
                ),
                "heatpump_budget_demand_class": heatpump_budget_demand_class,
                "heatpump_budget_demand_target_c": heatpump_budget_demand_target_c,
                "heatpump_budget_demand_first_seen_ts": heatpump_budget_demand_first_seen_ts,
                "central_heatpump_start_budget_gate": dict(
                    central_heatpump_start_budget_gate
                ),
                "heatpump_soc_protection": dict(heatpump_soc_state),
                "heatpump_soc_runtime_episodes": copy.deepcopy(heatpump_soc_runtime_episodes),
                "heatpump_positive_signal_window": dict(
                    heatpump_positive_signal_window
                ),
                "heatpump_positive_signal_hold_guard": copy.deepcopy(
                    heatpump_positive_signal_hold_guard
                ),
                "heatpump_positive_signal_restored_unconfirmed": bool(
                    heatpump_positive_signal_restored_unconfirmed
                ),
                "heatpump_positive_signal_restart_readback": dict(
                    heatpump_positive_signal_restart_readback
                ),
                "heatpump_positive_signal_actuator_readback": dict(
                    heatpump_positive_signal_actuator_readback
                ),
                "heatpump_positive_signal_demand_class": (
                    heatpump_positive_signal_demand_class
                ),
                "heatpump_boost_permission_active": bool(
                    heatpump_boost_permission_active
                ),
                "central_heatpump_boost_permission_active": bool(
                    central_heatpump_boost_permission_active
                ),
                "heatpump_positive_signal_retry_not_before_ts": (
                    heatpump_positive_signal_retry_not_before_ts
                ),
                "heatpump_positive_output_blocked_this_cycle": bool(
                    heatpump_positive_output_blocked_this_cycle
                ),
                "heatpump_positive_output_block_reasons": list(
                    dict.fromkeys(heatpump_positive_output_block_reasons)
                ),
                "storage_budget_source_contract": storage_budget_source_contract,
                "storage_primary_budget_diagnostic": (
                    storage_primary_budget_diagnostic
                ),
                "consumer_allocations": consumer_allocations,
                "wallbox_phase_transition_active": wallbox_phase_transition_active,
                "wallbox_phase_transition_reserved_w": wallbox_phase_transition_reserved_w,
                "wallbox_phase_transition_until_ts": wallbox_phase_transition_until_ts,
                "heatpump_running_commitment_w": heatpump_running_commitment_w,
                "heatpump_running_observed_w": running_heatpump_observed_w,
                "heatpump_running_accounting_w": running_heatpump_accounting_w,
                "heatpump_running_accounting_valid": bool(
                    running_heatpump_accounting_valid
                ),
                "heatpump_running_budget_tolerance_w": (
                    running_heatpump_budget_tolerance_w
                ),
                "heatpump_running_underfunded": bool(
                    running_heatpump_underfunded
                ),
                "heatpump_new_start_allowed": not wallbox_phase_transition_active,
                "heatpump_pause_request": heatpump_pause_request,
                "source_recovery_pause_context": source_recovery_pause_context,
                "source_recovery_pause_requested": source_recovery_pause_requested,
                "source_recovery_pause_allowed": source_recovery_pause_allowed,
                "source_recovery_pause_latched": source_recovery_pause_latched,
                "source_recovery_pause_blocks_boost": source_recovery_pause_blocks_boost,
                "source_recovery_heat_budget_override": source_recovery_heat_budget_override,
                "source_recovery_budget_ready": source_recovery_budget_ready,
                "source_recovery_release_reason": source_recovery_release_reason,
                "source_recovery_release": copy.deepcopy(source_recovery_release),
                "source_recovery_history_allowed": source_recovery_history_allowed,
                "source_recovery_history_reason": source_recovery_history_reason,
                "source_recovery_compressor_off_before_s": source_recovery_compressor_off_before_s,
                "source_recovery_planned_pause_s": source_recovery_planned_pause_s,
                "storage_manager_owns_energy": storage_manager_owns_energy,
                "energy_autonomy_allowed": energy_autonomy_allowed,
                "local_autonomy_blocked": local_autonomy_blocked,
                "car_blocks_boost": car_blocks_boost,
                "car_blocks_boost_applied": car_blocks_boost_applied,
                "pv_pause_blocked_until": pv_pause_blocked_until,
                "manual_heatpump_active": manual_heatpump_active,
                "manual_ww_boost_active": manual_ww_boost_active_export,
                # Warmwasser sofort: Zustand des Nutzerbefehls (aktiv bis, Rücklesung, letztes Ereignis mit Grund).
                "manual_ww_sofort": dict(manual_ww_sofort_state),
                "wp_last_pv_boost_start_ts": wp_last_pv_boost_start_ts,
                "wp_last_pv_boost_stop_ts": wp_last_pv_boost_stop_ts,
                "luxtronik_ww_runtime": dict(
                    luxtronik_ww_runtime_contract
                ),
                "luxtronik_operating_stage": dict(
                    luxtronik_operating_stage_contract
                ),
                "luxtronik_ww_budget_loss_guard_state": copy.deepcopy(
                    luxtronik_ww_budget_loss_guard_state
                ),
                "luxtronik_ww_budget_loss_blocked_until_fresh_budget": bool(
                    luxtronik_ww_budget_loss_blocked_until_fresh_budget
                ),
                "luxtronik_ww_budget_loss_effective_block": bool(
                    luxtronik_ww_budget_loss_effective_block
                ),
                "pv_boost_start_outcome": dict(pv_boost_last_outcome),
                "pv_boost_retry_not_before_ts": pv_boost_retry_not_before_ts,
                "wp_last_ww_cycle_start_ts": wp_last_ww_cycle_start_ts,
                "wp_last_ww_cycle_target_c": wp_last_ww_cycle_target_c,
                "wp_compressor_running": bool(wp_compressor_running_now) if (wp_type != 4 or wp_compressor_observation_valid) else None,
                "wp_compressor_observation_valid": bool(wp_compressor_observation_valid),
                "heatpump_user_stop": copy.deepcopy(heatpump_user_stop),
                "wp_compressor_history_valid": bool(wp_compressor_history_valid),
                "wp_compressor_last_start_ts": wp_compressor_last_start_ts,
                "wp_compressor_last_stop_ts": wp_compressor_last_stop_ts,
                "wp_compressor_last_run_s": wp_compressor_last_run_s,
                "restart_revalidation": restart_revalidation,
                "wp_live_revalidation": {
                    "valid": bool(wp_status.get("valid")),
                    "source_fresh": bool(wp_status.get("source_fresh")),
                    "source_age_s": wp_status.get("source_age_s"),
                },
                "ww_cycle_min_runtime_remaining_s": max(
                    0.0, ww_cycle_min_runtime_remaining_s,
                ),
                "wp_last_ww_mode": getattr(wp, 'last_ww_mode', None) if wp else None,
                "wp_last_ww_temp": getattr(wp, 'last_ww_temp', None) if wp else None,
                "wp_last_ww_cmd_time": getattr(wp, 'last_ww_cmd_time', 0.0) if wp else 0.0,
                "wp_curr_ext_ww": int(getattr(wp, 'curr_ext_ww', 0) or 0) if wp else 0,
                "wp_curr_ext_hz": int(getattr(wp, 'curr_ext_hz', 0) or 0) if wp else 0,
                "predump_heatpump_active": predump_heatpump_active,
                "predump_heatpump_raw_active": predump_heatpump_raw_active,
                "predump_heatpump_started_ts": predump_heatpump_started_ts,
                "predump_heatpump_hold_until": predump_heatpump_hold_until,
                "predump_heatpump_hold_remaining_s": max(0, int(predump_heatpump_hold_until - time.time())) if predump_heatpump_hold_until else 0,
                "heatpump_boost_owner": heatpump_boost_owner,
                "heat_policy": heat_policy_export,
                "heat_intent": heat_intent_export,
                "heat_intent_runtime_validation": heat_intent_runtime_validation,
                "heat_runtime_actuation": dict(heat_runtime_actuation),
                "legacy_heat_automation_owner": dict(
                    legacy_heat_automation_owner
                ),
                "ww_timer_automation_owner": dict(
                    ww_timer_automation_owner
                ),
                "heat_price_block_started_ts": heat_price_block_started_ts,
                "heat_policy_boost_delivered_kwh": heat_policy_boost_delivered_kwh,
                "predump_heatpump_targets_reached": predump_heatpump_targets_reached,
                "predump_heatpump_protect_block": predump_heatpump_protect_block,
                "wp_takt_protect": {
                    "active": WP_TAKT_PROTECT,
                    "min_runtime_min": WP_MIN_RUNTIME_MIN,
                    "restart_block_min": WP_RESTART_BLOCK_MIN,
                    "price_start_blocked": bool(price_heatpump_takt_start_blocked),
                    "price_start_remaining_s": max(0, int(price_heatpump_start_block_remaining_s)),
                    "price_stop_held": bool(price_heatpump_takt_stop_held),
                    "price_stop_remaining_s": max(0, int(price_heatpump_stop_block_remaining_s))
                },
                "idm_surplus_kw": (None if getattr(wp, 'last_failed_surplus_kw', None) is not None
                    else getattr(wp, 'last_sent_surplus_kw', 0.0)) if wp else 0.0,
                "idm_surplus_reason": ("write_unconfirmed" if getattr(wp, 'last_failed_surplus_kw', None) is not None
                    else "last_confirmed_command"),
                "idm_ext_ww": int(getattr(wp, 'curr_ext_ww', False) or 0) if wp else 0,
                "idm_ext_hz": int(getattr(wp, 'curr_ext_hz', False) or 0) if wp else 0,
                "idm_ext_khl": int(getattr(wp, 'curr_ext_khl', False) or 0) if wp else 0,
                **idm_cooling_diag,
                "dimplex_sg_state": getattr(wp, 'curr_sg_state', None) if wp_type == 5 and wp else None,
                "dimplex_sg_readback_state": dimplex_sg_readback_state if wp_type == 5 else None,
                "dimplex_sg_readback_ts": dimplex_sg_readback_ts if wp_type == 5 else 0.0,
                "dimplex_sg_readback_source": dimplex_sg_readback_source if wp_type == 5 else "",
                "dimplex_sg_readback_confirmed": bool(dimplex_sg_readback_confirmed) if wp_type == 5 else False,
                "dimplex_sg_register": getattr(wp, 'sg_register', None) if wp_type == 5 and wp else None,
                "dimplex_sg_address": getattr(wp, 'sg_address', None) if wp_type == 5 and wp else None,
                "dimplex_allow_dark_green": bool(getattr(wp, 'allow_dark_green', False)) if wp_type == 5 and wp else False,
                # Experimenteller Stiebel-ISG-SG-Ready-Ausgang: Diagnose ohne Adresse/Zugangsdaten.
                "stiebel_sg_ready": stiebel_sg_ready_diagnostic(
                    wp,
                    wp_type,
                    current_config,
                    stale_owner_marker=stiebel_sg_ready_stale_owner,
                ),
                "shelly_sg_state": getattr(wp, 'sg_state', None) if has_shelly_heatpump and wp else None,
                "shelly_pause_state": getattr(wp, 'pause_state', None) if has_shelly_heatpump and wp else None,
                "shelly_live_sg_state": getattr(wp, 'last_live_sg_state', None) if has_shelly_heatpump and wp else None,
                "shelly_live_pause_state": getattr(wp, 'last_live_pause_state', None) if has_shelly_heatpump and wp else None,
                # Stiebel mit Shelly-SG-Kontakt: Rücksetzen eines hängenden Relais.
                "shelly_sg_relay_guard": (
                    copy.deepcopy(stiebel_shelly_sg_guard)
                    if wp_type == 4 and isinstance(wp, ShellyHeatpump)
                    else None
                ),
                "shelly_sg_readback_state": getattr(wp, 'last_live_sg_state', None) if has_shelly_heatpump and wp else None,
                "shelly_sg_readback_ts": _safe_float(getattr(wp, 'last_live_sg_ts', 0.0), 0.0) if has_shelly_heatpump and wp else 0.0,
                "shelly_sg_readback_source": "shelly_relay_confirmed_readback" if has_shelly_heatpump and wp else "",
                "shelly_sg_readback_confirmed": bool(
                    has_shelly_heatpump
                    and wp
                    and isinstance(getattr(wp, 'last_live_sg_state', None), bool)
                    and _safe_float(getattr(wp, 'last_live_sg_ts', 0.0), 0.0) > 0.0
                ),
                "shelly_startup_sync_pending": bool(shelly_startup_sync_pending),
                "actor_writes_blocked": bool(getattr(wp, "actor_writes_blocked", False)) if wp else False,
                "actor_write_block_reason": str(getattr(wp, "actor_write_block_reason", "") or "") if wp else "",
                "manual_heatpump_command": {
                    "valid": bool(manual_boost_command.get("valid")),
                    "action": str(manual_boost_command.get("action") or "none"),
                    "schema": str(manual_boost_command.get("schema") or "none"),
                    "reason": str(manual_boost_command.get("reason") or "absent"),
                },
                "v2h": {
                    "active": False,
                    "monitoring": V2H_ENABLE == 1,
                    "read_only": True,
                    "allowed": v2h_allowed,
                    "detected_discharge": bool(wb1_measured_w is not None and wb1_measured_w < -50),
                    "reason": v2h_reason,
                }
            }
            write_json_atomic_tolerant(RAMDISK_FILE, json_export, mode=0o664, warn_label="Luxtronik-Live-Datei")
            latest_energy_live_state.clear()
            latest_energy_live_state.update(json_export)
            persist_energy_restart_checkpoint(
                ENERGY_STATE_FILE,
                json_export,
                energy_checkpoint_runtime,
            )
            write_json_atomic_tolerant(HEAT_POLICY_LATEST_PATH, heat_policy_export, mode=0o664, warn_label="Heat-Policy-Latest")

            if time.time() - last_history_write >= 60:
                append_luxtronik_history(json_export, now)
                last_history_write = time.time()

            decision_state = "beobachtet"
            decision_reason = "Keine aktive Wärmefreigabe"
            observed_wp_power_w, heatpump_power_known, heatpump_accepting_power = heatpump_power_observation(
                wp_data,
                wp_status,
            )
            heatpump_source_ts = heatpump_native_source_timestamp(wp_status)
            if predump_heatpump_active:
                decision_state = "predump_waerme_hold" if predump_heatpump_hold_active else "predump_waerme_start"
                decision_reason = "Pre-Dump gibt Wärmepumpe frei; Mindestlaufzeit schützt vor kurzem Takten"
            elif price_boost_active:
                decision_state = "preis_waerme_aktiv" if heatpump_accepting_power else "preis_waerme_budget_frei"
                if market_heatpump_active:
                    decision_reason = (
                        "Marktvertrag aktiv; Wärmepumpe nimmt Leistung an"
                        if heatpump_accepting_power
                        else (
                            "Marktvertrag bietet Wärmebudget an; Wärmepumpe nimmt aktuell keine Leistung auf"
                            if heatpump_power_known
                            else "Marktvertrag bietet Wärmebudget an; Leistungsaufnahme wird für diesen Freigabepfad nicht gemessen"
                        )
                    )
                else:
                    decision_reason = (
                        "Preis-/Tariffenster aktiv; Wärmepumpe nimmt Leistung an"
                        if heatpump_accepting_power
                        else (
                            "Preis-/Tariffenster bietet Wärmebudget an; Wärmepumpe nimmt aktuell keine Leistung auf"
                            if heatpump_power_known
                            else "Preis-/Tariffenster bietet Wärmebudget an; Leistungsaufnahme wird für diesen Freigabepfad nicht gemessen"
                        )
                    )
            elif pv_pause_active:
                decision_state = "waerme_pause"
                decision_reason = (
                    str(heatpump_pause_request.get("reason") or "Quell-Erholung aktiv; Wärmepumpe wird wegen Preis/PV-Strategie gehalten")
                    if pv_pause_owner == "source_recovery_heatpump"
                    else "Quell-Erholung aktiv; Wärmepumpe wird wegen Preis/PV-Strategie gehalten"
                )
            elif manual_heatpump_active or manual_ww_boost_active_export:
                decision_state = "manuelle_waermefreigabe"
                decision_reason = "Manuelle Wärmefreigabe aktiv"
            elif boost_active:
                decision_state = "pv_waerme_aktiv" if heatpump_accepting_power else "pv_waerme_budget_frei"
                decision_reason = (
                    "PV-/Budget-Freigabe aktiv; Wärmepumpe nimmt Leistung an"
                    if heatpump_accepting_power
                    else (
                        "PV-/Budget-Freigabe angeboten; Wärmepumpe nimmt aktuell keine Leistung auf"
                        if heatpump_power_known
                        else "PV-/Budget-Freigabe aktiv; SG-Ready-/Freigabekontakt gesetzt, Leistungsaufnahme wird nicht gemessen"
                    )
                )
            elif predump_heatpump_targets_reached:
                decision_state = "zieltemperatur_erreicht"
                decision_reason = "Pre-Dump-Wärmefreigabe blockiert: Zieltemperaturen erreicht"
            elif predump_heatpump_protect_block:
                decision_state = "wq_schutz"
                decision_reason = "Wärmefreigabe blockiert: Wärmequelle zu kalt"

            energy_record = {
                "ts": int(time.time()),
                "time": datetime.now().isoformat(timespec="seconds"),
                "service": "energy_manager",
                "decision": {
                    "state": decision_state,
                    "reason": decision_reason,
                    "price_action": price_action,
                    "boost_active": bool(boost_active),
                    "price_boost_active": bool(price_boost_active),
                    "market_plan_heatpump_active": bool(market_heatpump_active),
                    "market_plan_action": market_heatpump_release.get("action"),
                    "market_plan_reason": market_heatpump_release.get("reason"),
                    "legacy_price_heatpump_active": bool(legacy_price_heatpump_active),
                    "pv_pause_active": bool(pv_pause_active),
                    "pv_pause_owner": pv_pause_owner,
                    "pre_pause_active": bool(pre_pause_active),
                    "heatpump_boost_owner": heatpump_boost_owner,
                    "source_recovery_pause_requested": bool(source_recovery_pause_requested),
                    "source_recovery_pause_allowed": bool(source_recovery_pause_allowed),
                    "source_recovery_pause_latched": bool(source_recovery_pause_latched),
                    "source_recovery_pause_blocks_boost": bool(source_recovery_pause_blocks_boost),
                    "source_recovery_heat_budget_override": bool(source_recovery_heat_budget_override),
                    "source_recovery_release_reason": source_recovery_release_reason,
                    "source_recovery_release": copy.deepcopy(source_recovery_release),
                    "storage_manager_owns_energy": bool(storage_manager_owns_energy),
                    "energy_autonomy_allowed": bool(energy_autonomy_allowed),
                    "local_autonomy_blocked": local_autonomy_blocked,
                    "actions": cycle_actions[-8:],
                },
                "inputs": {
                    "grid_w": _safe_int(grid),
                    "bat_w": _safe_int(bat),
                    "soc": _safe_float(soc),
                    "current_price_ct": _safe_float(current_price, 99.9),
                    "storage_state": storage_state_name,
                    "free_for_limbs_w": _safe_int(free_for_limbs_w),
                    "heatpump_budget_w": _safe_int(heatpump_budget_w, 0) if heatpump_budget_w is not None else None,
                    "storage_budget_source_contract": storage_budget_source_contract,
                    "storage_primary_budget_diagnostic": (
                        storage_primary_budget_diagnostic
                    ),
                    "consumer_allocations": consumer_allocations,
                    "wallbox_phase_transition_active": bool(wallbox_phase_transition_active),
                    "wallbox_phase_transition_reserved_w": _safe_int(wallbox_phase_transition_reserved_w),
                    "wallbox_phase_transition_until_ts": _safe_float(wallbox_phase_transition_until_ts),
                    "heatpump_pause_request": heatpump_pause_request,
                },
                "heatpump": {
                    "configured": bool(wp),
                    "connected": bool(wp_connected),
                    "type": int(wp_type),
                    "wp_power_w": observed_wp_power_w,
                    "power_known": bool(heatpump_power_known),
                    "accepting_power": bool(heatpump_accepting_power),
                    "source_ts": heatpump_source_ts,
                    "budget_offered": bool(
                        boost_active
                        or price_boost_active
                        or predump_heatpump_active
                        or heatpump_positive_signal_window.get("active") is True
                    ),
                    "at_c": _safe_float(at, 0.0),
                    "at_mittel_c": _safe_float(at_mittel, 0.0),
                    "wq_aus_c": _safe_float(wq_aus, 0.0),
                    "hz_mode": wp_status.get("HZ_Mode") if isinstance(wp_status, dict) else None,
                    "ww_mode": wp_status.get("WW_Mode") if isinstance(wp_status, dict) else None,
                    "ww_ist_c": _safe_float(wp_data.get("Warmwasser_Ist"), 0.0) if isinstance(wp_data, dict) and wp_data.get("Warmwasser_Ist") is not None else None,
                    "rl_ist_c": _safe_float(wp_data.get("Ruecklauf_Ist"), 0.0) if isinstance(wp_data, dict) and wp_data.get("Ruecklauf_Ist") is not None else None,
                    "predump_raw_active": bool(predump_heatpump_raw_active),
                    "predump_active": bool(predump_heatpump_active),
                    "predump_hold_until": int(predump_heatpump_hold_until or 0),
                    "predump_hold_remaining_s": max(0, int(predump_heatpump_hold_until - time.time())) if predump_heatpump_hold_until else 0,
                    "predump_min_runtime_s": int(PREDUMP_HEATPUMP_MIN_RUNTIME_MIN * 60),
                    "targets_reached": bool(predump_heatpump_targets_reached),
                    "protect_block": bool(predump_heatpump_protect_block),
                    "market_plan_active": bool(market_heatpump_active),
                    "market_plan_action": market_heatpump_release.get("action"),
                    "market_plan_reason": market_heatpump_release.get("reason"),
                },
                "wallbox_context": {
                    "wb1_locked": bool(wb1_locked),
                    "wb2_locked": bool(wb2_locked),
                    "car_blocks_boost": bool(car_blocks_boost),
                    "car_blocks_boost_applied": bool(car_blocks_boost_applied),
                    "car_blocks_pause": bool(car_blocks_pause),
                    "phase_transition_active": bool(wallbox_phase_transition_active),
                    "phase_transition_reserved_w": _safe_int(wallbox_phase_transition_reserved_w),
                },
            }
            energy_record = build_energy_decision_record(locals())
            write_energy_decision_history(energy_record, current_config)
            try:
                write_decision_surface_record(
                    build_energy_surface_record(energy_record),
                    path=EMS_DECISION_LATEST_PATH,
                )
            except Exception as exc:
                logger.debug("EMS-Decision-Surface für Energy konnte nicht geschrieben werden: %s", exc)

            # --- Stündliches Datei-Backup (Ersatz für blockierte C++ system() Aufrufe) ---
            if now.minute == 2 and last_debug_archive_hour != now.hour:
                try:
                    if os.path.exists(AWATTAR_DEBUG_PATH):
                        dst = os.path.join(os.path.dirname(AWATTAR_DEBUG_PATH), f"awattardebug.{now.hour}.txt")
                        shutil.copy2(AWATTAR_DEBUG_PATH, dst)

                    if now.hour == 0:
                        dv_src = os.path.join(os.path.dirname(AWATTAR_DEBUG_PATH), "dv.txt")
                        if os.path.exists(dv_src):
                            dv_dst = os.path.join(os.path.dirname(dv_src), f"dv.{now.day}.txt")
                            shutil.copy2(dv_src, dv_dst)
                except Exception: pass
                last_debug_archive_hour = now.hour

            # Tageswechsel
            if now.day != last_day:
                try:
                    trim_luxtronik_ramdisk_history(force=True)
                except Exception as e:
                    logger.warning(f"Fehler beim Archivieren der Luxtronik-Historie: {e}")

                daily_boost_counter = 0
                heat_policy_boost_delivered_kwh = 0.0
                heat_policy_last_energy_ts = 0.0
                last_day = now.day

                # Das kompakte Betriebsarchiv besitzt genau einen Vertrag:
                # sieben Tage Retention, unabhängig von Minutenpuffer und ML.
                try:
                    cleanup_luxtronik_archives()
                except Exception as e:
                    logger.warning(f"Fehler beim Bereinigen des Luxtronik-Archivs: {e}")

        except Exception as e:
            logger.critical(f"Kritischer Fehler: {e}", exc_info=True)
            write_json_atomic_tolerant(
                RAMDISK_FILE,
                {"success": False, "error": str(e), "ts": now.isoformat()},
                mode=0o664,
                warn_label="Luxtronik-Live-Datei",
            )

        # --- Freeze Detection / Auto-Restart Hook (ENTFERNT) ---
        # Wurde für das alte C++ System benutzt. Da das V6 System rein Python-basiert ist,
        # und e3dc.service (Eba-M) ausgemustert wurde, wurde dieser Watchdog-Restart deaktiviert.
        stale_file = '/var/www/html/ramdisk/live_stale_hash.json'
        if os.path.exists(stale_file):
            try:
                os.remove(stale_file)
            except Exception:
                pass


        time.sleep(2)

if __name__ == "__main__":
    main()
