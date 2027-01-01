#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OVUM-Wärmepumpe mit MIRA-Regler (nur Anzeige, nur lesend per Modbus TCP, experimentell).

Der Leser kennt ausschließlich die Modbus-Funktion 03 (Halteregister lesen). Er schreibt nichts, meldet
sich nicht an und kennt keinen Login-Code; er liest nur, ob der Regler den Zugriff freigegeben hat.
Die Werte stehen allein im Block `ovum_heatpump` der Live-Daten. Regelung, Budget und Bilanz des
Speichers verwenden diesen Block nicht, denn die Leistung steckt bereits im Hausverbrauch des E3DC.

Optional misst ein Shelly Pro 3EM den Gesamtverbrauch der Wärmepumpe samt Heizstab (`wp_power_meter_ip`, nur
gelesen, experimentell). Seine Summe steht mit eigener Gültigkeit und eigenem Alter unter `meter`. Ohne Eintrag
fehlt dieser Teil.

Ein eigener Thread fragt über eine Verbindung ab; der Live-Zyklus holt nur den letzten Stand.
Fehlende, unmögliche oder zu alte Werte sind `None`, nie 0. Fehlergründe sind feste Kennungen ohne Adresse.

Registerbelegung nach der öffentlichen Modbus-Beschreibung des Herstellers für MIRA ab V1.1.3
(Adressen wie auf der Leitung, höherwertiges Wort zuerst):

    Einheit 110/111   100    Zugriff freigegeben (0 = nein)
    Einheit 111     56021    Aufnahmeleistung Verdichter ohne Heizstab, float32, kW
    Einheit 111     56023    Wärmeleistung, float32, kW, berechnet und nicht geeicht
    Einheit 111     56025    Status, int16
    Einheit 111     56026    Rücklauf (Eintritt), float32, °C
    Einheit 111     56028    Vorlauf (Austritt), float32, °C
    Einheit 111     56030    Betriebszeit Verdichter, int32, Minuten
    Einheit 110     55004    Warmwasser Sollwert, float32, °C
    Einheit 110     55007    Warmwasser oben, float32, °C
    Einheit 110     55028    Heizungspuffer unten, float32, °C
    Einheit 110     55070    PV-Vorgabe eines anderen Systems, int16 (0 neutral, 1 erhöhen, 2 reduzieren)
    Einheit 110     56048    Außentemperatur, float32, °C
"""

import ipaddress
import json
import logging
import math
import os
import socket
import struct
import threading
import time
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger("ovum_live")

SCHEMA_VERSION = "ovum_heatpump_v1"
WP_TYPE = 8
CONFIG_KEY = "ovum_ip"
METER_KEY = "wp_power_meter_ip"
CONFIG_PATH = "/var/www/html/data/e3dc_v4.json"
PORT = 502
READ_HOLDING_REGISTERS = 3
POLL_S = 10.0
TIMEOUT_S = 3.0
POLL_DEADLINE_S = 10.0  # Obergrenze für eine vollständige Abfrage
RETRY_MAX_S = 300.0
LOGIN_RETRY_S = 60.0
# Ein ausgefallener Durchlauf wird überbrückt, danach gilt der Stand als zu alt.
MAX_AGE_S = 45.0

UNIT_MANAGER = 110
UNIT_HEATPUMP = 111
LOGIN_ADDRESS = 100

# Feld: (Einheit, Adresse, Format, Faktor, kleinster Wert, größter Wert, Nachkommastellen)
VALUES = {
    "power_w": (UNIT_HEATPUMP, 56021, ">f", 1000.0, 0.0, 100000.0, 0),
    "heat_w": (UNIT_HEATPUMP, 56023, ">f", 1000.0, 0.0, 300000.0, 0),
    "state_code": (UNIT_HEATPUMP, 56025, ">h", 1.0, 0.0, 100.0, 0),
    "return_c": (UNIT_HEATPUMP, 56026, ">f", 1.0, -50.0, 120.0, 1),
    "flow_c": (UNIT_HEATPUMP, 56028, ">f", 1.0, -50.0, 120.0, 1),
    "compressor_min": (UNIT_HEATPUMP, 56030, ">i", 1.0, 0.0, 2147483647.0, 0),
    "ww_target_c": (UNIT_MANAGER, 55004, ">f", 1.0, 0.0, 100.0, 1),
    "ww_c": (UNIT_MANAGER, 55007, ">f", 1.0, -50.0, 120.0, 1),
    "buffer_c": (UNIT_MANAGER, 55028, ">f", 1.0, -50.0, 120.0, 1),
    "pv_request_code": (UNIT_MANAGER, 55070, ">h", 1.0, 0.0, 2.0, 0),
    "outside_c": (UNIT_MANAGER, 56048, ">f", 1.0, -60.0, 70.0, 1),
}

STATE_INVERTER_OFFLINE = 1


class OvumError(RuntimeError):
    """Abfrage gescheitert; der Text ist eine feste Kennung ohne Adresse."""


class ModbusException(OvumError):
    """Der Regler hat die Abfrage eines einzelnen Registers abgelehnt; die Verbindung bleibt nutzbar."""


class ModbusReader:
    """Eine Modbus-TCP-Verbindung, die nur Halteregister lesen kann."""

    def __init__(self, ip: str, port: int = PORT, timeout_s: float = TIMEOUT_S) -> None:
        self._timeout_s = float(timeout_s)
        self._transaction = 0
        self._sock = socket.create_connection((ip, int(port)), timeout=self._timeout_s)

    def close(self) -> None:
        self._sock.close()

    def _receive(self, size: int, deadline: float) -> bytes:
        data = b""
        while len(data) < size:
            remaining = deadline - time.monotonic()
            if remaining <= 0.0:
                raise socket.timeout()
            self._sock.settimeout(remaining)
            chunk = self._sock.recv(size - len(data))
            if not chunk:
                raise OvumError("connection_closed")
            data += chunk
        return data

    def read(self, unit: int, address: int, count: int) -> bytes:
        """Liest count Register am Stück und gibt ihre Bytes in Leitungsreihenfolge zurück."""
        self._transaction = (self._transaction + 1) & 0xFFFF
        self._sock.settimeout(self._timeout_s)
        self._sock.sendall(struct.pack(
            ">HHHBBHH", self._transaction, 0, 6, unit, READ_HOLDING_REGISTERS, address, count))
        deadline = time.monotonic() + self._timeout_s
        transaction, protocol, length, answered_unit = struct.unpack(">HHHB", self._receive(7, deadline))
        if transaction != self._transaction or protocol != 0 or answered_unit != unit or not 3 <= length <= 253:
            raise OvumError("invalid_response")
        body = self._receive(length - 1, deadline)
        if body[0] == READ_HOLDING_REGISTERS | 0x80:
            raise ModbusException("register_rejected")
        if body[0] != READ_HOLDING_REGISTERS or body[1] != 2 * count or len(body) != 2 + 2 * count:
            raise OvumError("invalid_response")
        return body[2:]


def _login_ok(connection: Any, unit: int) -> bool:
    try:
        return struct.unpack(">H", connection.read(unit, LOGIN_ADDRESS, 1))[0] != 0
    except ModbusException:
        return False


def _value(connection: Any, field: str) -> Optional[float]:
    """Ein Messwert; abgelehnt, keine Zahl oder unmöglich ergibt None."""
    unit, address, kind, factor, low, high, digits = VALUES[field]
    try:
        raw = struct.unpack(kind, connection.read(unit, address, struct.calcsize(kind) // 2))[0]
    except ModbusException:
        return None
    value = float(raw) * factor
    if not math.isfinite(value) or not low <= value <= high:
        return None
    return round(value, digits) if digits else int(round(value))


def read_heatpump(connection: Any, deadline: Optional[float] = None) -> Dict[str, Any]:
    """Eine Lesung. Ohne Freigabe der Wärmepumpe entsteht kein Messwert, ohne die des Managers fehlen seine Werte."""
    if not _login_ok(connection, UNIT_HEATPUMP):
        raise OvumError("login_required")
    manager_ok = _login_ok(connection, UNIT_MANAGER)
    sample: Dict[str, Any] = {"manager_login_ok": manager_ok}
    for field, spec in VALUES.items():
        if deadline is not None and time.monotonic() > deadline:
            raise OvumError("timeout")
        sample[field] = _value(connection, field) if manager_ok or spec[0] == UNIT_HEATPUMP else None
    if sample["state_code"] == STATE_INVERTER_OFFLINE:
        # Ohne Verbindung zum Inverter hat der Regler keine aktuelle Leistung.
        sample["power_w"] = sample["heat_w"] = None
    return sample


def read_meter(address: str) -> int:
    """Summe des Shelly in W. Ohne brauchbare Summe: OvumError."""
    try:
        from climate_live import parse_shelly_pro3em_status, read_shelly_status
    except ImportError:
        from Installer.climate_live import parse_shelly_pro3em_status, read_shelly_status
    try:
        # _climate_dual schaltet die strenge Prüfung ein: Ein fehlender Messwert bleibt unbekannt statt 0 W.
        status = parse_shelly_pro3em_status(
            read_shelly_status(address), {"climate_meter_phase": "total", "_climate_dual": True})
    except (ValueError, AttributeError):
        raise OvumError("no_sum")
    if not status["power_valid"]:
        raise OvumError("no_sum")
    power_w = int(round(status["raw_power_w"]))
    if power_w < 0:
        raise OvumError("negative_power")
    return power_w


def _address(value: Any) -> str:
    try:
        address = ipaddress.IPv4Address(str(value or "").strip())
    except ValueError:
        return ""
    return "" if address.is_unspecified else str(address)


def configured_address(cfg: Optional[Dict[str, Any]]) -> Optional[str]:
    """Adresse der Wärmepumpe; None bei anderem Typ, leer bei fehlender oder ungültiger Adresse."""
    cfg = {str(key).lower(): value for key, value in (cfg or {}).items()}
    if str(cfg.get("wp_type", "")).strip() != str(WP_TYPE):
        return None
    return _address(cfg.get(CONFIG_KEY))


def configured_meter(cfg: Optional[Dict[str, Any]]) -> Optional[str]:
    """Adresse des Shelly; None ohne Eintrag oder bei anderem Typ, leer bei ungültigem Eintrag."""
    cfg = {str(key).lower(): value for key, value in (cfg or {}).items()}
    if configured_address(cfg) is None or str(cfg.get(METER_KEY) or "").strip() in ("", "0", "0.0.0.0"):
        return None
    return _address(cfg.get(METER_KEY))


class OvumLive:
    """Leser im eigenen Thread. Eine geänderte Einstellung wirkt ohne Neustart des Live-Dienstes."""

    def __init__(self, cfg: Optional[Dict[str, Any]], *, connection_factory: Callable[[str], Any] = ModbusReader,
                 clock: Callable[[], float] = time.time, poll_s: float = POLL_S,
                 meter_reader: Callable[[str], int] = read_meter) -> None:
        self._factory = connection_factory
        self._meter_reader = meter_reader
        self._clock = clock
        self._poll_s = float(poll_s)
        self._config_mtime_ns: Optional[int] = None
        self._address: Optional[str] = None
        self._meter: Optional[str] = None
        self._reader: Optional["_Reader"] = None
        self._apply(configured_address(cfg), configured_meter(cfg))

    def _apply(self, address: Optional[str], meter: Optional[str]) -> None:
        if (address, meter) == (self._address, self._meter):
            return
        self.stop()
        self._address, self._meter = address, meter
        if address or meter:
            self._reader = _Reader(address or "", self._factory, self._clock, self._poll_s, meter or "", self._meter_reader)
            self._reader.start()

    def reload_if_changed(self, config_path: str = CONFIG_PATH) -> None:
        """Je Zyklus nur ein os.stat; gelesen wird erst bei geändertem Zeitstempel. Unlesbar: bisheriger Stand bleibt."""
        try:
            mtime_ns = os.stat(config_path).st_mtime_ns
            if mtime_ns == self._config_mtime_ns:
                return
            with open(config_path, "r", encoding="utf-8") as handle:
                cfg = json.load(handle)
        except (OSError, ValueError):
            return
        if isinstance(cfg, dict):
            self._config_mtime_ns = mtime_ns
            self._apply(configured_address(cfg), configured_meter(cfg))

    def live_fields(self, now: Optional[float] = None) -> Dict[str, Any]:
        """Block `ovum_heatpump` für die Live-Daten; bei jedem anderen Wärmepumpentyp leer."""
        if self._address is None:
            return {}
        now = self._clock() if now is None else float(now)
        sample, sample_ts, error = self._reader.state() if self._reader else (None, None, "no_address")
        age = None if sample_ts is None else now - sample_ts
        valid = sample is not None and age is not None and 0.0 <= age <= MAX_AGE_S
        block: Dict[str, Any] = {
            "schema": SCHEMA_VERSION,
            "valid": valid,
            "ts": sample_ts,
            "max_age_s": MAX_AGE_S,
            "error": "" if valid else (error or "stale"),
            "manager_login_ok": sample["manager_login_ok"] if valid else None,
        }
        for field in VALUES:
            block[field] = sample[field] if valid else None
        if self._meter is not None:
            power_w, meter_ts, meter_error = self._reader.meter_state() if self._meter else (None, None, "no_address")
            meter_valid = power_w is not None and meter_ts is not None and 0.0 <= now - meter_ts <= MAX_AGE_S
            block["meter"] = {
                "valid": meter_valid,
                "ts": meter_ts,
                "max_age_s": MAX_AGE_S,
                "error": "" if meter_valid else (meter_error or "stale"),
                "power_w": power_w if meter_valid else None,
            }
        return {"ovum_heatpump": block}

    def stop(self) -> None:
        """Nur das Stoppsignal; der Thread endet nach seiner laufenden Abfrage und schließt die Verbindung selbst."""
        if self._reader is not None:
            self._reader.stop()
        self._reader = None


class _Reader:
    def __init__(self, address: str, factory: Callable[[str], Any], clock: Callable[[], float], poll_s: float,
                 meter: str = "", meter_reader: Callable[[str], int] = read_meter) -> None:
        self._address = address
        self._meter = meter
        self._meter_reader = meter_reader
        self._meter_w: Optional[int] = None
        self._meter_ts: Optional[float] = None
        self._meter_error = "no_sample_yet"
        self._factory = factory
        self._clock = clock
        self._poll_s = poll_s
        self._connection = None
        self._failures = 0
        self._lock = threading.Lock()
        self._sample: Optional[Dict[str, Any]] = None
        self._sample_ts: Optional[float] = None
        self._error = "no_sample_yet" if address else "no_address"
        self._stop = threading.Event()

    def state(self):
        with self._lock:
            return self._sample, self._sample_ts, self._error

    def meter_state(self):
        with self._lock:
            return self._meter_w, self._meter_ts, self._meter_error

    def poll_meter(self) -> None:
        """Eine Abfrage des Shelly. Eine Störung lässt den letzten Wert mit seinem Zeitpunkt stehen."""
        started, power_w, error = self._clock(), None, ""
        try:
            power_w = self._meter_reader(self._meter)
        except OvumError as exc:
            error = str(exc)
        except OSError as exc:
            # HTTPError trägt den Statuscode; einen Zeitablauf beim Verbinden verpackt urllib in URLError.reason.
            code = getattr(exc, "code", None)
            if code is not None:
                error = "auth_required" if code == 401 else "no_sum"
            else:
                error = "timeout" if isinstance(getattr(exc, "reason", exc), TimeoutError) else "unreachable"
        except Exception:
            error = "read_failed"
        with self._lock:
            changed, self._meter_error = error != self._meter_error, error
            if not error:
                self._meter_w, self._meter_ts = power_w, started
        if changed and error:
            logger.warning("Shelly der OVUM-Wärmepumpe: keine Leistung (%s)", error)
        elif changed:
            logger.info("Shelly der OVUM-Wärmepumpe: Leistung wird gelesen")

    def _close(self) -> None:
        connection, self._connection = self._connection, None
        if connection is not None:
            try:
                connection.close()
            except OSError:
                pass

    def poll_once(self) -> bool:
        """Eine Abfrage. Eine Störung lässt den letzten Stand mit seinem Zeitpunkt stehen und trennt die Verbindung."""
        started, deadline = self._clock(), time.monotonic() + POLL_DEADLINE_S
        sample, error = None, ""
        try:
            if self._connection is None:
                self._connection = self._factory(self._address)
            sample = read_heatpump(self._connection, deadline)
        except OvumError as exc:
            error = str(exc)
        except (socket.timeout, TimeoutError):
            error = "timeout"
        except OSError:
            error = "unreachable"
        except Exception:
            error = "read_failed"
        if error:
            self._close()
        with self._lock:
            changed = error != self._error
            self._error = error
            if not error:
                self._sample, self._sample_ts = sample, started
            elif error == "login_required":
                # Der Zugriff ist entzogen; der letzte Stand gilt nicht weiter.
                self._sample = self._sample_ts = None
        self._failures = self._failures + 1 if error else 0
        if changed:
            if error:
                logger.warning("OVUM-Wärmepumpe: keine Daten (%s)", error)
            else:
                logger.info("OVUM-Wärmepumpe: Daten werden gelesen (nur Anzeige)")
        return not error

    def pause_s(self) -> float:
        """Pause bis zur nächsten Abfrage; nach wiederholten Störungen verdoppelt sie sich bis 5 Minuten."""
        if self._error == "login_required":
            return max(self._poll_s, LOGIN_RETRY_S)
        return min(RETRY_MAX_S, self._poll_s * 2 ** min(10, max(0, self._failures - 1)))

    def _run(self) -> None:
        try:
            due = 0.0
            while not self._stop.is_set():
                started = time.monotonic()
                if self._meter:
                    # Der Shelly behält seinen Takt, auch wenn die Wärmepumpe nach Störungen seltener gefragt wird.
                    self.poll_meter()
                if not self._address:
                    due = math.inf
                elif time.monotonic() >= due:
                    polled = time.monotonic()
                    self.poll_once()
                    due = self.pause_s() + (time.monotonic() if self._failures else polled)
                wake = min(due, started + self._poll_s) if self._meter else due
                if self._stop.wait(max(0.5, wake - time.monotonic())):
                    break
        finally:
            self._close()

    def start(self) -> None:
        threading.Thread(target=self._run, name="ovum-live", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
