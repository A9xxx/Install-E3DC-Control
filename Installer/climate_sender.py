"""Sendeweg zur Toshiba-Klimaanlage; keine Entscheidung, nur Prüfung und Übersetzung eines Befehls.

Benutzt die Anmeldung des Klimadienstes. Für Befehle verlangt Toshiba eine Registrierung als weiteres Gerät im Konto;
sie geschieht erst beim ersten Befehl, mit einer eigenen Zufallskennung. Dieselbe Kennung nennt schon die Anmeldung. Nur
sie und Sperrzeiten liegen auf dem Datenträger. Anmeldung und Zugangsschlüssel bleiben im Arbeitsspeicher und stehen in keiner Meldung.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import secrets
import ssl
import threading
import time
import urllib.parse
from pathlib import Path

REGISTER_PATH = "/api/Consumer/RegisterMobileDevice"
STATE_PATH = "/api/AC/GetCurrentACState"
DEVICE_SCHEMA = "climate_device_v1"
# Nach einem abgewiesenen Schaltbefehl oder einer abgewiesenen Registrierung so lange kein Einschalten.
LOCK_S = 24 * 3600
MIN_C, MAX_C = 18, 26
CONNECT_WAIT_S, ACK_WAIT_S = 20, 15
# Stehende Verbindung: Abstand der Verbindungsversuche, Pause nach einer Abweisung.
LISTEN_WAIT_S, LISTEN_REJECTED_S = 300, 3600
METHODS = "$iothub/methods/"
STATUS = {"ON": 0x30, "OFF": 0x31}
MODE = {"COOL": 0x42, "HEAT": 0x43}
FAN = {"AUTO": 0x41, "QUIET": 0x31, "LOW": 0x32, "MEDIUM_LOW": 0x33, "MEDIUM": 0x34, "MEDIUM_HIGH": 0x35, "HIGH": 0x36}
MERIT = {"OFF": 0x0, "HIGH_POWER": 0x1, "SILENT_1": 0x2, "ECO": 0x3, "SLEEP": 0x5, "FLOOR": 0x6, "COMFORT": 0x7, "SILENT_2": 0xA}
BYTE = {"status": 0, "mode": 1, "target_temp_c": 2, "fan": 3, "merit_a": 6}
CLEANING_BYTE, CLEANING, HEATING_8C = 14, 0x18, 0x4
OFF = {"status": "OFF"}


class NotSent(Exception):
    """Der Befehl hat das Haus nachweislich nicht verlassen. Der Text ist für die Oberfläche und nennt keine Kennungen."""


def can_heat(features):
    """Merkmale des Geräts: Bit 6 ohne Bit 7 heißt nur Kühlen; unlesbar gilt als nur Kühlen."""
    try:
        bits = f"{int(f'{str(features):<04.4}', 16):016b}"
    except ValueError:
        return False
    return not (bits[6] == "1" and bits[7] == "0")


def encode(command, features):
    """19 Byte Gerätezustand als Hex; ff heißt „unverändert“."""
    data = bytearray(b"\xff" * 19)
    for key, value in command.items():
        if key == "target_temp_c":
            if isinstance(value, bool) or not isinstance(value, int) or not MIN_C <= value <= MAX_C:
                raise NotSent(f"Solltemperatur außerhalb von {MIN_C} bis {MAX_C} °C")
            code = value
        else:
            code = {"status": STATUS, "mode": MODE, "fan": FAN, "merit_a": MERIT}.get(key, {}).get(value)
            if code is None:
                raise NotSent("Unbekannter Wert im Befehl")
        data[BYTE[key]] = 0xF0 | code if key == "merit_a" else code
    if command.get("status") == "ON" and not {"mode", "target_temp_c"} <= set(command):
        raise NotSent("Einschalten ohne Betriebsart oder Solltemperatur")
    if command.get("mode") == "HEAT" and not can_heat(features):
        raise NotSent("Dieses Innengerät kann laut Toshiba nicht heizen")
    return data.hex()


def split_token(token):
    """Rechner, Gerät und Ablaufzeit aus dem Zugangsschlüssel."""
    try:
        kind, rest = token.split(" ", 1)
        parts = dict(item.split("=", 1) for item in rest.split("&"))
        host, word, device = urllib.parse.unquote(parts["sr"]).split("/")
        expires = int(parts["se"])
        if kind != "SharedAccessSignature" or word != "devices" or not parts["sig"]:
            raise ValueError
    except (AttributeError, KeyError, ValueError):
        raise NotSent("Zugangsschlüssel von Toshiba hat ein unbekanntes Format") from None
    if not re.fullmatch(r"[A-Za-z0-9-]+\.azure-devices\.net", host):
        raise NotSent("Zugangsschlüssel nennt einen unerwarteten Rechner")
    return host, device, expires


def message(source, target, data_hex):
    if any(char in source + target for char in "'\"\\"):
        raise NotSent("Kennung mit unerwarteten Zeichen")
    return str({"sourceId": source, "messageId": "0000000", "targetId": [target], "cmd": "CMD_FCU_TO_AC",
                "payload": {"data": data_hex}, "timeStamp": "0000000"})


def topic(source):
    values = urllib.parse.urlencode([("$.ct", "application/json"), ("$.ce", "utf-8"), ("type", "mob")],
                                    quote_via=urllib.parse.quote)
    return f"devices/{source}/messages/events/{values}"


def mqtt_client(device):
    import paho.mqtt.client as mqtt
    options = {"client_id": device, "clean_session": True, "protocol": mqtt.MQTTv311}
    if hasattr(mqtt, "CallbackAPIVersion"):
        options["callback_api_version"] = mqtt.CallbackAPIVersion.VERSION2
    client = mqtt.Client(**options)
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    client.tls_set_context(context)
    return client


def _wait(client, done, seconds):
    # Eigene Schleife statt Hintergrundfaden: Nach einem Abriss wird nie neu verbunden und nichts nachgesendet.
    end = time.monotonic() + seconds
    while not done() and time.monotonic() < end:
        if client.loop(timeout=0.5) != 0:
            break
    return done()


class Listener(threading.Thread):
    """Stehende Verbindung zum Nachrichtendienst. Sie sendet keinen Befehl und merkt nur, welches Gerät sich geändert hat.

    Nach einem Abriss endet sie; über einen neuen Versuch entscheidet der Klimadienst.
    """

    def __init__(self, host, device, token):
        super().__init__(daemon=True)
        self.host, self.device, self.token = host, device, token
        self.code, self.ended, self.reports = None, threading.Event(), {}

    def run(self):
        client = None
        try:
            client = mqtt_client(self.device)
            client.on_connect, client.on_message = self._connected, self._received
            client.username_pw_set(f"{self.host}/{self.device}/?api-version=2021-04-12", self.token)
            client.connect(self.host, 8883, 60)
            until = time.monotonic() + CONNECT_WAIT_S
            while not self.ended.is_set() and self.code in (None, 0) and (self.code == 0 or time.monotonic() < until):
                if client.loop(timeout=0.5) != 0:
                    break
        except Exception:
            pass  # Der Text der Gegenseite könnte Kennungen tragen; ohne Verbindung bleibt der regelmäßige Abruf.
        finally:
            try:
                client.disconnect()
                client.loop(timeout=0.1)
            except Exception:
                pass

    def _connected(self, client, _user, _flags, code, *_rest):
        self.code = int(getattr(code, "value", code))
        if self.code == 0:
            client.subscribe(METHODS + "POST/#", qos=0)

    def _received(self, client, _user, received):
        # Toshiba erwartet auf jede Meldung eine Quittung.
        client.publish(METHODS + "res/0/?$rid=" + received.topic.partition("$rid=")[2], "", qos=0)
        try:
            data = json.loads(received.payload)
            if data["cmd"] == "CMD_FCU_FROM_AC":
                self.reports[data["sourceId"].casefold()] = (time.time(), bytes.fromhex(data["payload"]["data"][:8]))
        except (AttributeError, KeyError, TypeError, ValueError):
            pass


class ToshibaChannel:
    """Ausgang für Klimabefehle über die Toshiba-Cloud: je Aufruf höchstens eine Nachricht, keine Wiederholung."""

    def __init__(self, session, api):
        self.session, self.api = session, api
        self.enabled = importlib.util.find_spec("paho") is not None
        self.reason = "" if self.enabled else "Programmpaket paho-mqtt fehlt"
        self.path, self.state, self.readable = None, {}, True
        self.username = self._token = self._device = ""
        self.error = ""
        self._listener, self._listen_ts, self._listening = None, 0.0, False

    # --- Merker: nur die eigene Zufallskennung und Zeiten ----------------------------------------------------------
    def _load(self, path):
        if self.path == path:
            return
        self.path = path
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.readable = isinstance(data, dict) and data.get("schema") == DEVICE_SCHEMA
        except FileNotFoundError:
            data, self.readable = {}, True
        except (OSError, ValueError):
            self.readable = False
        self.state = data if self.readable else {}

    def _save(self, **values):
        """Vollständig auf den Datenträger und nur für den Dienstnutzer lesbar."""
        if not self.readable:
            raise NotSent("Die Datei mit der Gerätekennung ist nicht lesbar")
        state = {**self.state, **values, "schema": DEVICE_SCHEMA}
        temporary = self.path.with_name(self.path.name + ".tmp")
        try:
            temporary.unlink(missing_ok=True)
            with os.fdopen(os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8") as handle:
                json.dump(state, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except OSError as exc:
            raise NotSent(f"Die Gerätekennung lässt sich nicht speichern ({type(exc).__name__})") from None
        self.state = state

    def _lock(self, now, until):
        until = max(now + LOCK_S, until, self.state.get("lock_until_ts") or 0)
        self.state = {**self.state, "lock_until_ts": until}  # gilt auch, wenn das Speichern scheitert
        self._save()

    def prepare(self, username, data_dir, live, now):
        """Vor jedem Durchlauf: Merker laden, Umschalten auf „Steuern“ erkennen."""
        self._load(Path(data_dir) / "climate_device.json")
        self.username = username
        try:
            if not live and self.state.get("tried_ts") and not self.state.get("registered"):
                self._save(tried_ts=None)
        except NotSent as exc:
            self.error = str(exc)

    def own_id(self):
        """Eigene Zufallskennung, einmal erzeugt und gespeichert; leer, wenn die Datei nicht lesbar oder schreibbar ist."""
        try:
            if not self.state.get("id"):
                self._save(id=secrets.token_hex(8))
            return str(self.state["id"])
        except NotSent as exc:
            self.error = str(exc)
            return ""

    def status(self, now):
        lock = self.state.get("lock_until_ts") or 0
        return {"registered": bool(self.state.get("registered")), "send_error": self.error,
                "register_failed": bool(self.state.get("tried_ts")) and not self.state.get("registered"),
                "send_lock_until_ts": int(lock) if lock > now else None}

    # --- Toshiba ----------------------------------------------------------------------------------------------------
    def _call(self, path, now, listening=False, **values):
        if not self.session.access_token or self.session.in_rate_limit(now):
            raise NotSent("Keine bestehende Anmeldung bei Toshiba")
        try:
            return self.api(path, token_type=self.session.token_type, token=self.session.access_token, **values)
        except Exception as exc:  # Der Text der Gegenseite könnte Kennungen tragen.
            status = getattr(exc, "status", None)
            if status in (403, 429) and not listening:
                retry_after_s = getattr(exc, "retry_after_s", None)
                if path == REGISTER_PATH:
                    self.session.mark_rate_limited(now, retry_after_s, status)
                    self._lock(now, self.session.rate_limit_until_ts)
                elif status != 403:  # Ein 403 bewertet der nächste reguläre Abruf.
                    self.session.mark_rate_limited(now, retry_after_s, status)
            elif status == 401:
                self.session.clear_auth()
            detail = getattr(exc, "safe_text", "") or type(exc).__name__
            raise NotSent(f"Toshiba weist ab (HTTP {status})" if status else f"Toshiba antwortet nicht oder lehnt ab ({detail})") from None

    def _register(self, now, locked, listening=False):
        """Zugangsschlüssel holen: beim ersten Mal genau ein Versuch, danach mit derselben Kennung."""
        first = not self.state.get("registered")
        if first and self.state.get("tried_ts"):
            reason = self.state.get("register_error")
            raise NotSent("Die Registrierung als weiteres Gerät ist gescheitert" + (f": {reason}" if reason else ""))
        if first and locked:
            raise NotSent("Registrierung nach einer Abweisung durch Toshiba gesperrt")
        if not self.username:
            raise NotSent("Toshiba-Benutzer fehlt")
        # Kennung und Merker stehen vor dem Versuch auf dem Datenträger: kein zweiter Geräteplatz im Konto.
        self._save(id=self.own_id() or secrets.token_hex(8), tried_ts=int(now), register_error=None)
        device = f"{self.username}_{self.state['id']}"
        try:
            result = self._call(REGISTER_PATH, now, listening, post={"DeviceID": device, "DeviceType": "1", "Username": self.username})
            token = result.get("SasToken") if isinstance(result, dict) else None
            _, named, expires = split_token(token)
            if named.casefold() != device.casefold() or expires <= now:
                raise NotSent("Zugangsschlüssel von Toshiba passt nicht zur eigenen Kennung")
        except NotSent as exc:
            if first:
                self._save(register_error=str(exc))  # Der Grund steht bis zum nächsten Versuch auf der Klima-Seite.
            raise
        self._save(registered=True)
        self._token, self._device = token, device

    def _check_unchanged(self, unit, now):
        """Direkt vor dem Senden lesen: Nach einer Bedienung am Gerät oder in einem Sonderbetrieb geht nichts hinaus."""
        result = self._call(STATE_PATH, now, get={"consumerId": self.session.consumer_id, "ACId": unit["id"]})
        try:
            before, after = (bytes.fromhex(text[:38]) for text in (unit["state"], result["ACStateData"]))
            if min(len(before), len(after)) < 19:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise NotSent("Gerätezustand ist nicht lesbar") from None
        if before[:3] != after[:3]:
            raise NotSent("Am Gerät wurde gerade etwas geändert")
        if after[BYTE["merit_a"]] & 0xF == HEATING_8C or after[CLEANING_BYTE] == CLEANING:
            raise NotSent("Das Gerät reinigt sich oder hält 8 °C")

    def send(self, unit_id, command):
        """True heißt: abgeschickt, das Ergebnis zeigt nur die Rücklesung. False heißt: nachweislich nicht abgeschickt."""
        if not self.enabled:
            return False
        now = time.time()
        try:
            unit = self.session.devices.get(unit_id)
            if not unit:
                raise NotSent("Innengerät ohne eindeutige Kennung")
            data = encode(command, unit["features"])
            locked = now < (self.state.get("lock_until_ts") or 0)
            if command != OFF and locked:
                raise NotSent("Senden nach einer Abweisung durch Toshiba gesperrt")
            if not self.session.access_token or self.session.in_rate_limit(now):
                raise NotSent("Keine bestehende Anmeldung bei Toshiba")
            self._drop_old_token(now)
            if not self._token:
                self._register(now, locked)
            if command != OFF:
                self._check_unchanged(unit, now)
            self._hang_up()  # Toshiba erlaubt je Kennung nur eine Verbindung.
            self._publish(unit["target"], data, now)
            self.error = ""
            return True
        except NotSent as exc:
            self.error = str(exc)
        except Exception as exc:
            self.error = f"Unerwarteter Fehler ({type(exc).__name__})"
        print("Klima: Befehl nicht gesendet: " + self.error, flush=True)
        return False

    def _drop_old_token(self, now):
        if self._token and (split_token(self._token)[2] <= now + 60 or self._device.rsplit("_", 1)[0] != self.username):
            self._token = ""

    # --- Sofortige Rückmeldung --------------------------------------------------------------------------------------
    def _hang_up(self):
        """Beendet die stehende Verbindung; der nächste Durchlauf darf sie sofort wieder aufbauen."""
        if self._listener:
            self._listener.ended.set()
            self._listener.join(8)
            self._listener, self._listen_ts = None, 0.0

    def listen(self, now, wanted):
        """Nach jedem Durchlauf: Verbindung halten. Ein Fehlschlag sperrt weder das Schalten noch den regelmäßigen Abruf."""
        try:
            line = self._listener
            if line and not line.is_alive():
                self._listener = None
                if line.code not in (None, 0):
                    self._token, self._listen_ts = "", now + LISTEN_REJECTED_S
            self._drop_old_token(now)
            if self._listener and (not wanted or not self._token):
                self._hang_up()
            if (wanted and self.enabled and not self._listener and self.state.get("registered")
                    and self.session.access_token and not self.session.in_rate_limit(now) and not self.session.forbidden
                    and now >= (self.state.get("lock_until_ts") or 0)
                    and not 0 < self._listen_ts - now <= LISTEN_REJECTED_S):
                self._listen_ts = now + LISTEN_WAIT_S
                if not self._token:
                    try:
                        self._register(now, False, listening=True)
                    except NotSent:
                        self._listen_ts = now + LISTEN_REJECTED_S
                        raise
                self._listener = Listener(split_token(self._token)[0], self._device, self._token)
                self._listener.start()
        except NotSent:
            pass
        line = self._listener
        if line and line.is_alive() and line.code is None:
            return  # im Aufbau, auch nach jedem eigenen Befehl: noch nichts zu melden
        listening = bool(line and line.is_alive() and line.code == 0)
        if listening != self._listening:
            self._listening = listening
            print("Klima: Sofortige Rückmeldung von Toshiba " + (
                time.strftime("verbunden, Zugang gültig bis %d.%m.%Y %H:%M", time.localtime(split_token(self._token)[2]))
                if listening else "getrennt"), flush=True)

    def changed_since(self, ts):
        """Meldet ein Gerät seit `ts` ein anderes Ein/Aus, Betriebsart, Solltemperatur oder Lüfter als zuletzt gelesen?"""
        reports = dict(self._listener.reports) if self._listener else {}
        for unit in self.session.devices.values():
            stamp, new = reports.get(str(unit.get("target")).casefold(), (0, b""))
            try:
                old = bytes.fromhex(unit["state"][:8])
            except (KeyError, TypeError, ValueError):
                continue
            if stamp > ts and any(a != b and a != 0xFF for a, b in zip(new, old)):
                return True
        return False

    def _publish(self, target, data, now):
        host, device, _ = split_token(self._token)
        text, seen, handed_over = message(device, target, data), {}, False
        client = mqtt_client(device)
        client.on_connect = lambda c, u, flags, code, *rest: seen.update(code=int(getattr(code, "value", code)))
        client.on_publish = lambda *args: seen.update(acknowledged=True)
        client.username_pw_set(f"{host}/{device}/?api-version=2021-04-12", self._token)
        try:
            client.connect(host, 8883, 60)
            if not _wait(client, lambda: "code" in seen, CONNECT_WAIT_S):
                raise NotSent("Nachrichtendienst antwortet nicht")
            if seen["code"] in (4, 5, 134, 135):
                self._token = ""
                self._lock(now, 0)
            if seen["code"] != 0:
                raise NotSent("Nachrichtendienst weist die Verbindung ab")
            handed_over = True  # Ab hier ist offen, ob die Nachricht ankommt; sie wird nie wiederholt.
            info = client.publish(topic(device), text, qos=1)
            if info.rc == 4:  # MQTT_ERR_NO_CONN: nur vorgemerkt, nicht übertragen
                handed_over = False
                raise NotSent("Verbindung zum Nachrichtendienst ist abgerissen")
            _wait(client, lambda: "acknowledged" in seen, ACK_WAIT_S)
        except NotSent:
            raise
        except Exception as exc:
            if not handed_over:
                raise NotSent(f"Keine Verbindung zum Nachrichtendienst ({type(exc).__name__})") from None
        finally:
            try:
                client.disconnect()
                client.loop(timeout=0.1)
            except Exception:
                pass
