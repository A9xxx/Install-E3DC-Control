#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Weitere E3DC einer Farm (nur Anzeige, nur lesend per RSCP, experimentell).

Bei einer Farm regelt und misst E3DC-Control ausschließlich über den Farm Controller. Dieses Modul
liest zusätzlich jedes eingetragene Einzelgerät: PV-Leistung, Strings, Ladestand, Akku, erlaubter
Ladestrom und Zelltemperatur. Die Werte stehen nur im Block `farm_devices` der Live-Daten. Sie gehen
in keine Summe, kein Budget und keine Bilanz ein, weil der Farm Controller sie bereits enthält.

Je Gerät läuft ein eigener Thread mit einer Verbindung; der Live-Zyklus holt nur den letzten Stand.
Fehlende oder zu alte Werte sind `None`, nie 0. Fehlergründe sind feste Kennungen ohne Adresse.
"""

import ipaddress
import json
import logging
import math
import os
import threading
import time
from typing import Any, Callable, Dict, List, Optional

try:
    from rscp_client import RscpConnection, RscpTag, RscpType, find_tag
except ImportError:  # pragma: no cover - Paketimport
    from Installer.rscp_client import RscpConnection, RscpTag, RscpType, find_tag

logger = logging.getLogger("farm_devices")

SCHEMA_VERSION = "farm_devices_v1"
CONFIG_KEY = "farm_devices_config"
CONFIG_PATH = "/var/www/html/data/e3dc_v4.json"
DEVICE_PORT = 5033  # RSCP-Port der Einzelgeräte; server_port gilt nur für den Farm Controller (oft 5034)
POLL_S = 15.0
LOGIN_RETRY_S = 60.0  # nach abgelehnter Anmeldung, wie die längste Pause des Live-Dienstes
# Zwei ausgefallene Abfragen plus eine Antwortfrist, danach gilt ein Stand als zu alt.
MAX_AGE_S = 2.0 * POLL_S + float(RscpConnection.TIMEOUT)
MAX_NAME_LENGTH = 32
MAX_STRINGS = 8
STRING_NOISE_W = 5.0  # Auflösung des Wechselrichters rund 6 W, wie bei der Stringanzeige des E3DC

_VALUE_KEYS = (
    "pv_w", "soc_pct", "bat_w", "bat_v", "bat_a", "max_charge_a", "cell_temp_min_c", "cell_temp_max_c",
)


# ---------------------------------------------------------------------------
# Einstellung
# ---------------------------------------------------------------------------

def device_list(raw: Any) -> List[Dict[str, Any]]:
    """Geräteliste aus der Einstellung (JSON-Text oder Liste); unlesbar ergibt eine leere Liste.

    Jeder Eintrag trägt slot (Position ab 1), name, ip und address_valid. Leere Zeilen entfallen.
    """
    if isinstance(raw, str):
        try:
            raw = json.loads(raw) if raw.strip() else []
        except ValueError:
            return []
    devices: List[Dict[str, Any]] = []
    for entry in raw if isinstance(raw, list) else []:
        if not isinstance(entry, dict):
            continue
        name = " ".join(str(entry.get("name") or "").split())[:MAX_NAME_LENGTH]
        address = str(entry.get("ip") or "").strip()
        if not name and not address:
            continue
        try:
            ipaddress.IPv4Address(address)
            address_valid = True
        except ValueError:
            address_valid = False
        slot = len(devices) + 1
        devices.append({
            "slot": slot, "name": name or "E3DC %d" % slot, "ip": address, "address_valid": address_valid,
        })
    return devices


def farm_settings(cfg: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Geräte und mitgenutzter Zugang des Farm Controllers. Ohne eingetragene Geräte ist devices leer."""
    cfg = {str(key).lower(): value for key, value in (cfg or {}).items()}
    devices = device_list(cfg.get(CONFIG_KEY))
    if not devices:
        return {"devices": []}
    password = str(cfg.get("e3dc_password") or "")
    return {
        "devices": devices,
        "user": str(cfg.get("e3dc_user") or ""),
        "password": password,
        "rscp_password": str(cfg.get("aes_password") or password),
    }


# ---------------------------------------------------------------------------
# Lesung
# ---------------------------------------------------------------------------

def _item(tag, kind, value=None):
    return {"tag": tag, "type": kind, "value": value}


def _nil(tag):
    return _item(tag, RscpType.Nil)


def _number(item, low, high) -> Optional[float]:
    """Zahl eines Antwortfelds, auch in einem Container; Fehlerantwort oder unmöglicher Wert ergibt None."""
    values = item.get("value") if isinstance(item, dict) else None
    for candidate in values if isinstance(values, list) else [item]:
        if not isinstance(candidate, dict) or candidate.get("type") in (RscpType.Error, RscpType.Nil, RscpType.Container):
            continue
        # Im Container steht neben dem Messwert auch der Index als Ganzzahl; der Messwert ist eine Kommazahl.
        if isinstance(values, list) and candidate.get("type") not in (RscpType.Float32, RscpType.Double64):
            continue
        value = candidate.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return None
        return float(value) if low <= value <= high else None
    return None


def _children(response, tag) -> list:
    item = find_tag(response, tag)
    value = item.get("value") if isinstance(item, dict) else None
    return value if isinstance(value, list) else []


def read_device(connection, string_count: Optional[int] = None) -> Dict[str, Any]:
    """Eine Lesung über eine angemeldete Verbindung. Nicht gelieferte Werte bleiben None."""
    ems = connection.request([
        _nil(RscpTag.EMS_REQ_POWER_PV), _nil(RscpTag.EMS_REQ_POWER_BAT), _nil(RscpTag.EMS_REQ_BAT_SOC),
    ])
    battery = _children(connection.request([_item(RscpTag.BAT_REQ_DATA, RscpType.Container, [
        _item(RscpTag.BAT_INDEX, RscpType.Uint16, 0),
        _nil(RscpTag.BAT_REQ_RSOC),
        _nil(RscpTag.BAT_REQ_MODULE_VOLTAGE),
        _nil(RscpTag.BAT_REQ_CURRENT),
        _nil(RscpTag.BAT_REQ_MAX_CHARGE_CURRENT),
        _nil(RscpTag.BAT_REQ_MIN_DCB_CELL_TEMPERATURE),
        _nil(RscpTag.BAT_REQ_MAX_DCB_CELL_TEMPERATURE),
    ])]), RscpTag.BAT_DATA)
    if string_count is None:
        info = _children(connection.request([_item(RscpTag.PVI_REQ_DATA, RscpType.Container, [
            _item(RscpTag.PVI_INDEX, RscpType.Uint16, 0), _nil(RscpTag.PVI_REQ_DC_MAX_STRING_COUNT),
        ])]), RscpTag.PVI_DATA)
        reported = _number(find_tag(info, RscpTag.PVI_DC_MAX_STRING_COUNT), 1, MAX_STRINGS)
        string_count = int(reported) if reported is not None else None
    strings = []
    for index in range(string_count or 0):
        answer = _children(connection.request([_item(RscpTag.PVI_REQ_DATA, RscpType.Container, [
            _item(RscpTag.PVI_INDEX, RscpType.Uint16, 0),
            _item(RscpTag.PVI_REQ_DC_POWER, RscpType.Uint16, index),
            _item(RscpTag.PVI_REQ_DC_VOLTAGE, RscpType.Uint16, index),
            _item(RscpTag.PVI_REQ_DC_CURRENT, RscpType.Uint16, index),
        ])]), RscpTag.PVI_DATA)
        power = _number(find_tag(answer, RscpTag.PVI_DC_POWER), -1000.0, 100000.0)
        if power is not None and abs(power) <= STRING_NOISE_W:
            power = 0.0
        voltage = _number(find_tag(answer, RscpTag.PVI_DC_VOLTAGE), -50.0, 2000.0)
        current = _number(find_tag(answer, RscpTag.PVI_DC_CURRENT), -50.0, 200.0)
        strings.append({
            "index": index + 1,
            "w": None if power is None else int(round(power)),
            "v": None if voltage is None else round(voltage, 1),
            "a": None if current is None else round(current, 2),
        })
    # Der Ladestand der Batterie trägt eine Nachkommastelle, der des EMS ist ganzzahlig.
    soc = _number(find_tag(battery, RscpTag.BAT_RSOC), 0.0, 100.0)
    if soc is None:
        soc = _number(find_tag(ems, RscpTag.EMS_BAT_SOC), 0.0, 100.0)
    pv_w = _number(find_tag(ems, RscpTag.EMS_POWER_PV), -1000.0, 1000000.0)
    bat_w = _number(find_tag(ems, RscpTag.EMS_POWER_BAT), -1000000.0, 1000000.0)

    def battery_value(tag, low, high, digits):
        value = _number(find_tag(battery, tag), low, high)
        return None if value is None else round(value, digits)

    return {
        "pv_w": None if pv_w is None else int(round(pv_w)),
        "strings": strings,
        "string_count": string_count,
        "soc_pct": None if soc is None else round(soc, 1),
        "bat_w": None if bat_w is None else int(round(bat_w)),
        "bat_v": battery_value(RscpTag.BAT_MODULE_VOLTAGE, 0.0, 2000.0, 1),
        "bat_a": battery_value(RscpTag.BAT_CURRENT, -1000.0, 1000.0, 2),
        "max_charge_a": battery_value(RscpTag.BAT_MAX_CHARGE_CURRENT, 0.0, 1000.0, 1),
        "cell_temp_min_c": battery_value(RscpTag.BAT_MIN_DCB_CELL_TEMPERATURE, -50.0, 120.0, 1),
        "cell_temp_max_c": battery_value(RscpTag.BAT_MAX_DCB_CELL_TEMPERATURE, -50.0, 120.0, 1),
    }


class FarmDeviceReader:
    """Liest ein Gerät im eigenen Thread über eine stehende Verbindung; live_entry() wartet nie auf das Gerät."""

    def __init__(self, device: Dict[str, Any], settings: Dict[str, Any], *,
                 connection_factory: Callable[..., Any] = RscpConnection,
                 clock: Callable[[], float] = time.time, poll_s: float = POLL_S) -> None:
        self._device = device
        self._settings = settings
        self._factory = connection_factory
        self._clock = clock
        self._poll_s = float(poll_s)
        self._connection = None
        self._string_count: Optional[int] = None
        self._lock = threading.Lock()
        self._sample: Optional[Dict[str, Any]] = None
        self._sample_ts: Optional[float] = None
        self._error = "no_sample_yet"
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def _close(self) -> None:
        connection, self._connection = self._connection, None
        self._string_count = None
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass

    def poll_once(self) -> bool:
        """Eine Abfrage. Ein Fehler lässt den letzten Stand mit seinem Zeitpunkt stehen und baut die Verbindung neu auf."""
        stage = "unreachable"
        try:
            if self._connection is None:
                connection = self._factory(self._device["ip"], DEVICE_PORT, self._settings["rscp_password"])
                self._connection = connection
                connection.connect()
                stage = "login_failed"
                connection.authenticate(self._settings["user"], self._settings["password"])
            stage = "read_failed"
            sample = read_device(self._connection, self._string_count)
            self._string_count = sample.pop("string_count")
            error = "" if any(sample[key] is not None for key in _VALUE_KEYS) else "no_values"
        except Exception as exc:
            # Der Ausnahmetext kann die Adresse enthalten; nach außen geht nur die feste Kennung.
            sample, error = None, "timeout" if isinstance(exc, TimeoutError) else stage
            self._close()
        with self._lock:
            changed = bool(error) != bool(self._error) or self._error == "no_sample_yet"
            self._error = error
            if not error:
                self._sample, self._sample_ts = sample, self._clock()
        if changed:
            if error:
                logger.warning("Farmgerät %d: keine Daten (%s)", self._device["slot"], error)
            else:
                logger.info("Farmgerät %d: Daten werden gelesen (nur Anzeige)", self._device["slot"])
        return not error

    def _run(self) -> None:
        try:
            while not self._stop.is_set():
                started = time.monotonic()
                self.poll_once()
                pause_s = LOGIN_RETRY_S if self._error == "login_failed" else self._poll_s
                if self._stop.wait(max(0.5, pause_s - (time.monotonic() - started))):
                    break
        finally:
            self._close()

    def start(self) -> None:
        if self._thread is None and self._device.get("address_valid"):
            self._thread = threading.Thread(target=self._run, name="farm-%d" % self._device["slot"], daemon=True)
            self._thread.start()

    def stop(self) -> None:
        """Nur das Stoppsignal; der Thread endet nach seiner laufenden Abfrage und schließt die Verbindung selbst."""
        self._stop.set()

    def live_entry(self, now: float) -> Dict[str, Any]:
        """Eintrag für die Live-Daten: ohne frische Lesung sind alle Messwerte None."""
        with self._lock:
            sample, sample_ts, error = self._sample, self._sample_ts, self._error
        if not self._device.get("address_valid"):
            error = "invalid_address"
        age = None if sample_ts is None else float(now) - sample_ts
        valid = sample is not None and age is not None and 0.0 <= age <= MAX_AGE_S
        entry: Dict[str, Any] = {
            "slot": self._device["slot"],
            "name": self._device["name"],
            "valid": valid,
            "age_s": None if age is None or age < 0.0 else round(age, 1),
            "error": "" if valid else (error or "stale"),
        }
        for key in _VALUE_KEYS:
            entry[key] = sample[key] if valid else None
        entry["strings"] = [dict(row) for row in sample["strings"]] if valid else []
        return entry


# ---------------------------------------------------------------------------
# Anbindung an den Live-Dienst
# ---------------------------------------------------------------------------

class FarmDevices:
    """Alle Leser der Farm. Eine geänderte Einstellung wirkt ohne Neustart des Live-Dienstes."""

    def __init__(self, cfg: Optional[Dict[str, Any]], *, connection_factory: Callable[..., Any] = RscpConnection,
                 clock: Callable[[], float] = time.time, poll_s: float = POLL_S) -> None:
        self._options = {"connection_factory": connection_factory, "clock": clock, "poll_s": poll_s}
        self._clock = clock
        self._config_mtime_ns: Optional[int] = None
        self._settings: Dict[str, Any] = {"devices": []}
        self._readers: List[FarmDeviceReader] = []
        self._apply(farm_settings(cfg))

    def _apply(self, settings: Dict[str, Any]) -> None:
        if settings == self._settings:
            return
        self.stop()
        self._settings = settings
        self._readers = [FarmDeviceReader(device, settings, **self._options) for device in settings["devices"]]
        for reader in self._readers:
            reader.start()
        logger.info("Farm: %d weitere Geräte werden nur zur Anzeige gelesen", len(self._readers))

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
            self._apply(farm_settings(cfg))

    def live_fields(self, now: Optional[float] = None) -> Dict[str, Any]:
        """Block `farm_devices` für die Live-Daten; ohne eingetragene Geräte leer."""
        if not self._readers:
            return {}
        now = self._clock() if now is None else now
        return {"farm_devices": {
            "schema": SCHEMA_VERSION,
            "max_age_s": MAX_AGE_S,
            "devices": [reader.live_entry(now) for reader in self._readers],
        }}

    def stop(self) -> None:
        for reader in self._readers:
            reader.stop()
        self._readers = []
