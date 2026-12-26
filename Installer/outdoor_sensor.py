#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Eigener Außentemperaturfühler für die Wärmepumpe (Shelly oder MQTT, nur lesend, experimentell).

Der Fühler ersetzt genau einen Eingang: die Außentemperatur der Wärmepumpe samt Mittelwert. Er entscheidet
nichts. Der Live-Dienst liest ihn in einem eigenen Thread und veröffentlicht den Block `outdoor_sensor`
als einzigen Weg. `apply` setzt die Werte dort ein, wo die Daten der Wärmepumpe
übernommen werden. Ohne gültigen Fühlerwert bleiben diese Daten unverändert.

Gültig heißt: vorhanden, endlich, physikalisch möglich und höchstens MAX_AGE_S alt. Es gibt keinen Vergleich
mit der Temperatur der Wärmepumpe. Fehlergründe sind feste Kennungen ohne Adresse.

Quellen (Herstellerbeschreibung der Schnittstelle, shelly-api-docs.shelly.cloud):
  ab Gen2  GET /rpc/Shelly.GetStatus  „temperature:<id>“ mit „tC“; tC ist null bei einem Lesefehler. Die Nummern
           100 bis 199 gehören zu angeschlossenen Fühlern. Kleinere Nummern sind eingebaut und gelten nur
           neben „humidity:<id>“ (Raumfühler); sonst wäre es die Temperatur im Gerät.
  Gen1     GET /status  „ext_temperature“ mit „tC“ je Fühler, 999 bei ungültigem Wert. „temperature“ und
           „tmp“ bleiben unbeachtet.
  MQTT     <Basis>/in/heatpump/outside_temp über den vorhandenen MQTT-Hub. Es zählt nur eine neu gesendete
           Nachricht, nicht der beim Verbinden zugestellte alte Wert.
"""

import http.client
import ipaddress
import json
import logging
import math
import os
import socket
import threading
import time
from typing import Any, Callable, Dict, Optional, Tuple

logger = logging.getLogger("outdoor_sensor")

SCHEMA_VERSION = "outdoor_sensor_v1"
SOURCE_KEY = "wp_outdoor_sensor"
ADDRESS_KEY = "wp_outdoor_sensor_ip"
CONFIG_PATH = "/var/www/html/data/e3dc_v4.json"
STATE_PATH = "/var/www/html/data/outdoor_sensor_state.json"
LIVE_PATH = "/var/www/html/ramdisk/live_data_py.json"
HEATPUMP_PATH = "/var/www/html/ramdisk/waermepumpe.json"
MQTT_PATH = "/var/www/html/ramdisk/mqtt_ha_inbound.json"

POLL_S = 60.0
TIMEOUT_S = 4.0
# Batteriefühler melden spätestens alle 2 Stunden; eine Stunde Reserve verhindert den Wechsel kurz vor jeder Meldung.
MAX_AGE_S = 3 * 3600.0
MEAN_S = 24 * 3600.0
SAVE_S = 3600.0
HEATPUMP_MAX_AGE_S = 300.0
# 85 °C, -127 °C und 999 sind Fehlerwerte üblicher Fühler und liegen außerhalb.
MIN_C, MAX_C = -60.0, 60.0

TEMPERATURE_KEYS = ("Aussentemp", "Außentemperatur", "Aussentemperatur")
MEAN_KEYS = ("Aussentemp_Mittel", "Außentemperatur_Mittel", "Gemittelte Außentemperatur", "Mitteltemperatur",
             "Aussentemperatur_Mittel", "Gemittelte Aussentemperatur", "Aussen_Mittel")
HEATPUMP_VALUE_KEY = "Waermepumpe_Aussenfuehler"


class SensorError(RuntimeError):
    """Lesung gescheitert; der Text ist eine feste Kennung."""


def _number(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def temperature(value: Any) -> Optional[float]:
    """Außentemperatur in °C oder None bei fehlendem oder unmöglichem Wert."""
    number = _number(value)
    return number if number is not None and MIN_C <= number <= MAX_C else None


def _read_json(path: str) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def configured(cfg: Optional[Dict[str, Any]]) -> Optional[Tuple[str, str]]:
    """(Quelle, Adresse) oder None ohne eigenen Fühler; die Adresse ist leer, wenn sie fehlt oder ungültig ist."""
    cfg = {str(key).lower(): value for key, value in (cfg or {}).items()}
    source = str(cfg.get(SOURCE_KEY) or "").strip().lower()
    if source == "mqtt":
        return source, ""
    if source != "shelly":
        return None
    try:
        address = ipaddress.IPv4Address(str(cfg.get(ADDRESS_KEY) or "").strip())
    except ValueError:
        return source, ""
    return source, "" if address.is_unspecified else str(address)


def http_json(address: str, path: str, port: int = 80, timeout_s: float = TIMEOUT_S) -> Optional[Dict[str, Any]]:
    """Ein lesender Abruf; None, wenn das Gerät diesen Pfad nicht kennt."""
    connection = http.client.HTTPConnection(address, port, timeout=timeout_s)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        if response.status == 401:
            raise SensorError("auth_required")
        if response.status != 200:
            return None
        data = json.loads(response.read(256 * 1024).decode("utf-8"))
    finally:
        connection.close()
    return data if isinstance(data, dict) else None


def shelly_temperature(status: Dict[str, Any]) -> Optional[float]:
    """Temperatur des ersten Außenfühlers. Ohne Fühler: SensorError, bei unbrauchbarem Wert None."""
    external = status.get("ext_temperature")
    if isinstance(external, dict) and external:
        return temperature((external[min(external)] or {}).get("tC"))
    numbers = sorted(int(key[12:]) for key in status if key.startswith("temperature:") and key[12:].isdigit())
    found = [n for n in numbers if 100 <= n <= 199] or [n for n in numbers if n < 100 and f"humidity:{n}" in status]
    if not found:
        raise SensorError("no_sensor")
    return temperature((status[f"temperature:{found[0]}"] or {}).get("tC"))


def read_shelly(address: str, fetch: Callable[[str, str], Optional[Dict[str, Any]]], now: float) -> Tuple[float, float]:
    if not address:
        raise SensorError("no_address")
    status = fetch(address, "/rpc/Shelly.GetStatus") or fetch(address, "/status")
    if not status:
        raise SensorError("no_sensor")
    value = shelly_temperature(status)
    if value is None:
        raise SensorError("invalid_value")
    return value, now


def read_mqtt(path: str) -> Tuple[float, float]:
    data = _read_json(path)
    if data.get("context_valid") is False or data.get("enabled") is False:
        raise SensorError("mqtt_off")
    source = (data.get("sources") or {}).get("heatpump") or {}
    message = (source.get("_live") or {}).get("outside_temp") or {}
    stamp = _number(message.get("ts"))
    if stamp is None:
        raise SensorError("mqtt_missing")
    value = temperature(message.get("value"))
    if value is None:
        raise SensorError("invalid_value")
    return value, stamp


def fresh(stamp: Any, now: float, max_age_s: float = MAX_AGE_S) -> bool:
    number = _number(stamp)
    return number is not None and 0.0 <= now - number <= max_age_s


def heatpump_mean(path: str, now: float) -> Optional[float]:
    """Mittelwert der Wärmepumpe als Startwert, wenn sie einen liefert und ihre Datei frisch ist."""
    try:
        if not fresh(os.path.getmtime(path), now, HEATPUMP_MAX_AGE_S):
            return None
    except OSError:
        return None
    raw = _read_json(path)
    data = raw["data"] if isinstance(raw.get("data"), dict) else raw
    return next((value for value in (temperature(data.get(key)) for key in MEAN_KEYS) if value is not None), None)


def next_mean(mean: float, value: float, elapsed_s: float) -> float:
    """Gleitendes Mittel über rund 24 Stunden; ein Wert zählt höchstens so lange, wie er als frisch gilt."""
    return mean + (value - mean) * (1.0 - math.exp(-min(max(elapsed_s, 0.0), MAX_AGE_S) / MEAN_S))


class OutdoorSensor:
    """Leser im eigenen Thread. Eine geänderte Einstellung wirkt ohne Neustart des Live-Dienstes."""

    def __init__(self, cfg: Optional[Dict[str, Any]], *, fetch: Callable[..., Any] = http_json,
                 clock: Callable[[], float] = time.time, poll_s: float = POLL_S, state_path: str = STATE_PATH,
                 mqtt_path: str = MQTT_PATH, heatpump_path: str = HEATPUMP_PATH, threaded: bool = True) -> None:
        self._options = dict(fetch=fetch, clock=clock, poll_s=float(poll_s), state_path=state_path,
                             mqtt_path=mqtt_path, heatpump_path=heatpump_path)
        self._clock = clock
        self._threaded = threaded
        self._config_mtime_ns: Optional[int] = None
        self._setting: Optional[Tuple[str, str]] = None
        self.reader: Optional["_Reader"] = None
        self._apply(configured(cfg), restore=True)

    def _apply(self, setting: Optional[Tuple[str, str]], restore: bool = False) -> None:
        if setting == self._setting:
            return
        self.stop()
        self._setting = setting
        if setting:
            self.reader = _Reader(setting, restore=restore, **self._options)
            if self._threaded:
                self.reader.start()

    def reload_if_changed(self, config_path: str = CONFIG_PATH) -> None:
        """Je Zyklus nur ein os.stat; gelesen wird erst bei geändertem Zeitstempel. Unlesbar: bisheriger Stand bleibt."""
        try:
            mtime_ns = os.stat(config_path).st_mtime_ns
        except OSError:
            return
        if mtime_ns == self._config_mtime_ns:
            return
        cfg = _read_json(config_path)
        if cfg:
            self._config_mtime_ns = mtime_ns
            self._apply(configured(cfg))

    def live_fields(self, now: Optional[float] = None) -> Dict[str, Any]:
        """Felder für die Live-Daten; ohne eigenen Fühler leer."""
        if self.reader is None:
            return {}
        now = self._clock() if now is None else float(now)
        value, stamp, mean, error = self.reader.state()
        valid = value is not None and mean is not None and fresh(stamp, now)
        block = {
            "schema": SCHEMA_VERSION,
            "source": self._setting[0],
            "valid": valid,
            "value_c": round(value, 1) if valid else None,
            "mean_c": round(mean, 2) if valid else None,
            "ts": stamp,
            "max_age_s": MAX_AGE_S,
            "error": "" if valid else (error or "stale"),
        }
        return {"outdoor_sensor": block}

    def stop(self) -> None:
        if self.reader is not None:
            self.reader.stop()
        self.reader = None


class _Reader:
    def __init__(self, setting: Tuple[str, str], *, restore: bool, fetch: Callable[..., Any], clock: Callable[[], float],
                 poll_s: float, state_path: str, mqtt_path: str, heatpump_path: str) -> None:
        self._source, self._address = setting
        self._fetch, self._clock, self._poll_s = fetch, clock, poll_s
        self._state_path, self._mqtt_path, self._heatpump_path = state_path, mqtt_path, heatpump_path
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._error: Optional[str] = "no_sample_yet"
        self._logged: Optional[str] = None
        saved = _read_json(state_path)
        now = clock()
        self._mean = temperature(saved.get("mean_c")) if fresh(saved.get("mean_ts"), now, MEAN_S) else None
        self._mean_ts = _number(saved.get("mean_ts")) if self._mean is not None else None
        self._saved_ts = self._mean_ts
        # Der letzte Messwert überbrückt nur einen Neustart mit derselben Quelle, nie eine geänderte Einstellung.
        usable = restore and saved.get("source") == self._source and fresh(saved.get("ts"), now)
        self._value = temperature(saved.get("value_c")) if usable else None
        self._ts = _number(saved.get("ts")) if self._value is not None else None

    def state(self) -> Tuple[Optional[float], Optional[float], Optional[float], Optional[str]]:
        with self._lock:
            return self._value, self._ts, self._mean, self._error

    def poll_once(self) -> bool:
        """Eine Lesung. Eine Störung lässt den letzten Wert mit seinem Zeitpunkt stehen; er veraltet von selbst."""
        now, error = self._clock(), ""
        value, stamp = self._value, self._ts
        try:
            if self._source == "mqtt":
                value, stamp = read_mqtt(self._mqtt_path)
            else:
                value, stamp = read_shelly(self._address, self._fetch, now)
        except SensorError as exc:
            error = str(exc)
        except (socket.timeout, TimeoutError):
            error = "timeout"
        except OSError:
            error = "unreachable"
        except Exception:
            error = "invalid_value"
        valid = value is not None and fresh(stamp, now)
        mean, mean_ts = self._mean, self._mean_ts
        if valid:
            if mean is None or not fresh(mean_ts, now, MEAN_S):
                start = heatpump_mean(self._heatpump_path, now)
                mean = value if start is None else start
            else:
                mean = next_mean(mean, value, now - mean_ts)
            mean_ts = now
        with self._lock:
            self._value, self._ts, self._mean, self._mean_ts, self._error = value, stamp, mean, mean_ts, error
        if valid and (self._saved_ts is None or not 0.0 <= now - self._saved_ts < SAVE_S):
            self._save(now)
        outcome = "" if valid else (error or "stale")
        if outcome != self._logged:
            self._logged = outcome
            if valid:
                logger.info("Außentemperatur: eigener Fühler gilt (%.1f °C, Mittel %.1f °C)", value, mean)
            else:
                logger.warning("Außentemperatur: eigener Fühler ohne Wert (%s), es gilt die Wärmepumpe", outcome)
        return valid

    def _save(self, now: float) -> None:
        """Höchstens einmal je Stunde auf die Festplatte."""
        temporary = self._state_path + ".tmp"
        self._saved_ts = now
        try:
            with open(temporary, "w", encoding="utf-8") as handle:
                json.dump({"schema": SCHEMA_VERSION, "source": self._source, "value_c": self._value, "ts": self._ts,
                           "mean_c": round(self._mean, 3), "mean_ts": self._mean_ts}, handle)
            os.replace(temporary, self._state_path)
        except OSError:
            logger.warning("Außentemperatur: Mittelwert konnte nicht gespeichert werden")

    def _run(self) -> None:
        while not self._stop.is_set():
            self.poll_once()
            if self._stop.wait(self._poll_s):
                break

    def start(self) -> None:
        threading.Thread(target=self._run, name="outdoor-sensor", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()


def current(live_path: str = LIVE_PATH, now: Optional[float] = None) -> Optional[Dict[str, float]]:
    """Gültiger Stand aus den Live-Daten als {value_c, mean_c} oder None."""
    block = _read_json(live_path).get("outdoor_sensor")
    if not isinstance(block, dict) or block.get("valid") is not True:
        return None
    if not fresh(block.get("ts"), time.time() if now is None else now):
        return None
    value, mean = temperature(block.get("value_c")), temperature(block.get("mean_c"))
    return None if value is None or mean is None else {"value_c": value, "mean_c": mean}


def apply(values: Dict[str, Any], live_path: str = LIVE_PATH, now: Optional[float] = None) -> bool:
    """Ersetzt in den Werten der Wärmepumpe die Außentemperatur und ihr Mittel. Ohne gültigen Fühler unverändert."""
    sensor = current(live_path, now)
    if sensor is None:
        return False
    values[HEATPUMP_VALUE_KEY] = values.get("Aussentemp")
    for keys, value in ((TEMPERATURE_KEYS, sensor["value_c"]), (MEAN_KEYS, sensor["mean_c"])):
        for key in keys:
            if key == keys[0] or key in values:
                values[key] = value
    return True
