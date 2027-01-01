#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Klimaanlagen-Status und Automatik (experimentell).

Der Dienst liest den Toshiba-Status, entscheidet je Innengerät über
climate_policy.py einen Auftrag und veröffentlicht ihn mit Begründung in der
Ramdisk. Befehle gehen ausschließlich über climate_sender.py und nur, wenn die
Klimasteuerung auf „Steuern“ und das Innengerät auf „Automatik“ steht.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import signal
import ssl
import stat
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable

try:
    from quiet_logging import ensure_utf8_stdio
except ImportError:
    from Installer.quiet_logging import ensure_utf8_stdio
try:
    from . import climate_policy as policy
    from . import climate_sender
    from .Storage.handauftrag_leser import storage_emergency_status
    from .Storage.ladepunkt_leser import wallbox_actual_power_snapshot
except ImportError:
    import climate_policy as policy
    import climate_sender
    from Storage.handauftrag_leser import storage_emergency_status
    from Storage.ladepunkt_leser import wallbox_actual_power_snapshot


CONFIG_FILE = Path("/var/www/html/data/e3dc_v4.json")
CLIMATE_LOAD_FILE = Path("/var/www/html/ramdisk/climate_load.json")
RAMDISK_FILE = Path("/var/www/html/ramdisk/climate_control.json")
TOSHIBA_BASE_URL = "https://mobileapi.toshibahomeaccontrols.com"
# Eigener Name statt einer Browser-Kennung: Anfragen mit Browser-Kennung weist Toshiba ab.
TOSHIBA_USER_AGENT = "E3DC-Control"
# Eigene Zufallskennung dieser Installation; ohne sie weist Toshiba die Anmeldung ab. Setzt ClimateRuntime.prepare.
TOSHIBA_OWN_ID = {"id": ""}
# Nach einer Abweisung höchstens ein Versuch je Stunde; nennt Toshiba eine längere Zeit, gilt diese.
TOSHIBA_WAIT_S = 3600
TOSHIBA_MAX_RETRY_AFTER_S = 7 * 24 * 3600
# Bei diesen Antworten fragt der Dienst erst nach einer Wartezeit wieder an.
TOSHIBA_WAIT_STATUS = (403, 429)
CYCLE_S = 60
CLICK_GAP_S = 5
REPORT_GAP_S = 15
CLOUD_POLL_S = 300
STATE_SCHEMA = "climate_state_v1"
CHOICE_SCHEMA = "climate_choice_v1"

RUNNING = True

DEFAULT_CONFIG: dict[str, Any] = {
    "climate_control_enable": "0",
    "climate_control_provider": "toshiba_cloud",
    "climate_control_mode": "off",
    "climate_poll_s": "15",
    "climate_meter2_ip": "",
    "climate_toshiba_cloud_enable": "0",
    "climate_toshiba_username": "",
    "climate_toshiba_password": "",
    "climate_toshiba_device_ids": "",
    "climate_power_source": "own",
    "luxtronik": "0",
    "stromtarif_typ": "",
    "strompreis_cheap": None,
    "strompreis_basis": None,
    "strompreis_uht": None,
    "heat_tariff_shift_windows": None,
    "storage_backup_hold_enable": "0",
}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if isinstance(value, str):
            value = value.strip().replace(",", ".")
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0, min_value: int | None = None, max_value: int | None = None) -> int:
    try:
        if isinstance(value, str):
            value = value.strip().replace(",", ".")
        parsed = int(round(float(value)))
    except (TypeError, ValueError):
        parsed = default
    if min_value is not None:
        parsed = max(min_value, parsed)
    if max_value is not None:
        parsed = min(max_value, parsed)
    return parsed


def _truthy(value: Any) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on", "ja", "ein"}


def cfg_text(cfg: dict[str, Any], key: str, default: str = "") -> str:
    value = cfg.get(key, default)
    if isinstance(value, dict):
        for nested_key in ("value", "Value", "val"):
            if nested_key in value:
                value = value[nested_key]
                break
    if value is None:
        return default
    return str(value).strip()


def load_config(path: Path = CONFIG_FILE) -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    try:
        if path.exists():
            with path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                for key in DEFAULT_CONFIG:
                    if key in data:
                        cfg[key] = data[key]
    except Exception as exc:
        cfg["_config_error"] = str(exc)
    return cfg


def read_json(path: Path) -> dict[str, Any]:
    try:
        if path.exists():
            with path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def normalize_provider(value: Any) -> str:
    raw = str(value or "toshiba_cloud").strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "toshiba": "toshiba_cloud",
        "toshiba_ac": "toshiba_cloud",
        "cloud": "toshiba_cloud",
        "local": "local_only",
        "none": "local_only",
    }
    return aliases.get(raw, raw if raw in {"toshiba_cloud", "local_only"} else "toshiba_cloud")


def parse_device_ids(value: Any) -> list[str]:
    if isinstance(value, list):
        raw_items = value
    else:
        raw_items = str(value or "").replace(";", ",").split(",")
    ids: list[str] = []
    for item in raw_items:
        text = str(item or "").strip()
        if text:
            ids.append(text)
    return ids


class ToshibaHttpError(RuntimeError):
    def __init__(self, status: int, path: str, retry_after_s: int | None = None):
        self.status = int(status)
        self.path = str(path)
        self.retry_after_s = retry_after_s
        super().__init__(f"HTTP {self.status} bei {self.path}")


class ToshibaApiError(RuntimeError):
    """Fehler ohne HTTP-Abweisung; safe_text ist selbst gebildet und nennt nie den Text der Gegenseite."""

    def __init__(self, text: str, path: str, safe_text: str):
        self.safe_text = safe_text
        super().__init__(f"{text} bei {path} ({safe_text})")


def _parse_retry_after_seconds(value: Any, now_ts: float | None = None) -> int | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    if raw.isdigit():
        return min(TOSHIBA_MAX_RETRY_AFTER_S, max(1, int(raw)))
    try:
        retry_at = parsedate_to_datetime(raw)
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        now = float(now_ts if now_ts is not None else time.time())
        return min(TOSHIBA_MAX_RETRY_AFTER_S, max(1, int(math.ceil(retry_at.timestamp() - now))))
    except (TypeError, ValueError, OverflowError):
        return None


@dataclass
class ToshibaCloudSession:
    access_token: str = field(default="", repr=False)
    token_type: str = field(default="", repr=False)
    consumer_id: str = field(default="", repr=False)
    account_signature: str = field(default="", repr=False)
    rate_limit_until_ts: float = 0.0
    rate_limit_started_ts: float = 0.0
    rate_limit_failures: int = 0
    rate_limit_backoff_s: int = 0
    rate_limit_http_status: int | None = None
    forbidden: bool = False  # HTTP 403 seit dem letzten gelungenen Lesen.
    # Vollständige Kennungen für den Sendeweg, nur im Arbeitsspeicher: Endung der Geräte-ID -> Angaben.
    devices: dict[str, dict[str, Any]] = field(default_factory=dict, repr=False)

    def clear_auth(self) -> None:
        self.devices = {}
        self.access_token = ""
        self.token_type = ""
        self.consumer_id = ""
        self.account_signature = ""

    def has_auth(self, account_signature: str) -> bool:
        return bool(
            self.account_signature == account_signature
            and self.access_token
            and self.token_type
            and self.consumer_id
        )

    def set_auth(self, login: dict[str, Any], account_signature: str) -> None:
        access_token = str(login.get("access_token") or "")
        token_type = str(login.get("token_type") or "")
        consumer_id = str(login.get("consumerId") or "")
        if not access_token or not token_type or not consumer_id:
            raise RuntimeError("Toshiba Login ohne Token oder Consumer-ID")
        self.access_token = access_token
        self.token_type = token_type
        self.consumer_id = consumer_id
        self.account_signature = account_signature

    def in_rate_limit(self, now_ts: float) -> bool:
        return self.rate_limit_until_ts > float(now_ts)

    def mark_rate_limited(self, now_ts: float, retry_after_s: int | None, http_status: int = 429) -> None:
        self.rate_limit_failures += 1
        self.rate_limit_started_ts = float(now_ts)
        self.rate_limit_backoff_s = max(TOSHIBA_WAIT_S, min(TOSHIBA_MAX_RETRY_AFTER_S, int(retry_after_s or 0)))
        self.rate_limit_until_ts = self.rate_limit_started_ts + self.rate_limit_backoff_s
        self.rate_limit_http_status = http_status

    def mark_rejected(self, now_ts: float, retry_after_s: int | None, http_status: int) -> None:
        """Ein einzelnes 403 ist ein gewöhnlicher Lesefehler. Beim zweiten in Folge gilt die Anmeldung als ungültig."""
        if http_status == 403:
            first, self.forbidden = not self.forbidden and bool(self.access_token), True
            if first:
                return
            self.clear_auth()
        self.mark_rate_limited(now_ts, retry_after_s, http_status)

    def clear_rate_limit(self) -> None:
        self.forbidden = False
        self.rate_limit_until_ts = 0.0
        self.rate_limit_started_ts = 0.0
        self.rate_limit_failures = 0
        self.rate_limit_backoff_s = 0
        self.rate_limit_http_status = None

    def restore_rate_limit(self, previous_status: dict[str, Any], now_ts: float) -> None:
        if not isinstance(previous_status, dict):
            return
        http_status = _safe_int(
            previous_status.get("cloud_http_status"),
            0,
            min_value=0,
            max_value=999,
        )
        retry_at = _safe_float(previous_status.get("cloud_retry_at_ts"), 0.0)
        now = float(now_ts)
        if http_status not in TOSHIBA_WAIT_STATUS or retry_at <= now:
            return
        failures = _safe_int(
            previous_status.get("cloud_rate_limit_failures"),
            0,
            min_value=0,
        )
        started_at = min(
            now,
            max(0.0, _safe_float(previous_status.get("cloud_rate_limit_started_ts"), 0.0)),
        )
        backoff_s = _safe_int(
            previous_status.get("cloud_backoff_s"),
            0,
            min_value=0,
            max_value=TOSHIBA_MAX_RETRY_AFTER_S,
        )
        self.rate_limit_failures = failures
        self.rate_limit_started_ts = started_at
        self.rate_limit_backoff_s = backoff_s
        self.rate_limit_http_status = http_status
        self.rate_limit_until_ts = min(retry_at, now + TOSHIBA_MAX_RETRY_AFTER_S)

    def public_backoff_fields(self, now_ts: float) -> dict[str, Any]:
        limited = self.in_rate_limit(now_ts)
        retry_at = int(math.ceil(self.rate_limit_until_ts)) if limited else None
        retry_in_s = max(0, int(math.ceil(self.rate_limit_until_ts - float(now_ts)))) if limited else 0
        return {
            "rate_limited": limited,
            "http_status": self.rate_limit_http_status,
            "rate_limit_started_ts": int(self.rate_limit_started_ts) if self.rate_limit_started_ts > 0 else None,
            "retry_at_ts": retry_at,
            "retry_at_iso": datetime.fromtimestamp(retry_at).isoformat(timespec="seconds") if retry_at is not None else "",
            "retry_in_s": retry_in_s,
            "backoff_s": self.rate_limit_backoff_s,
            "rate_limit_failures": self.rate_limit_failures,
        }


AUTH_FILE, AUTH_SCHEMA = "anmeldung.json", "climate_auth_v1"
AUTH_KEYS = ("account_signature", "access_token", "token_type", "consumer_id")


def _open_auth_dir() -> int | None:
    """Laufzeitverzeichnis der Diensteinheit, nur im Arbeitsspeicher und nur für den Dienstnutzer; sonst keine Ablage."""
    directory = None
    try:
        directory = os.open(os.environ.get("RUNTIME_DIRECTORY") or "",
                            os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        info = os.fstat(directory)
        device = f"{os.major(info.st_dev)}:{os.minor(info.st_dev)}"
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as mounts:
            in_memory = any(line.split()[2] == device and " - tmpfs " in line for line in mounts)
        if in_memory and info.st_uid == os.geteuid() and not info.st_mode & 0o077:
            return directory
    except OSError:
        pass
    if directory is not None:
        os.close(directory)
    return None


def _stored_auth(directory: int) -> dict[str, str]:
    handle = os.open(AUTH_FILE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=directory)
    with os.fdopen(handle, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600
                or info.st_uid != os.geteuid() or info.st_nlink != 1):
            raise ValueError("unsichere Ablage")
        data = json.loads(stream.read(65536))
    if (not isinstance(data, dict) or data.get("schema") != AUTH_SCHEMA
            or not all(isinstance(data.get(key), str) and data[key] for key in AUTH_KEYS)):
        raise ValueError("unvollständige Ablage")
    return {key: data[key] for key in AUTH_KEYS}


def keep_auth(session: ToshibaCloudSession | None) -> None:
    """Hält die Anmeldung über einen Dienstneustart, ohne Passwort; None löscht sie. Ohne Ablage folgt eine neue Anmeldung."""
    directory = _open_auth_dir()
    if directory is None:
        return
    temporary = AUTH_FILE + ".tmp"
    wanted = {key: getattr(session, key) for key in AUTH_KEYS} if session is not None else None
    try:
        try:
            if _stored_auth(directory) == wanted:
                return
        except (OSError, ValueError):
            pass
        for name in (temporary, AUTH_FILE):
            try:
                os.unlink(name, dir_fd=directory)
            except FileNotFoundError:
                pass
        if wanted:
            handle = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600,
                             dir_fd=directory)
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump({**wanted, "schema": AUTH_SCHEMA}, stream)
            os.replace(temporary, AUTH_FILE, src_dir_fd=directory, dst_dir_fd=directory)
    except OSError:
        pass
    finally:
        os.close(directory)


def restore_auth(session: ToshibaCloudSession) -> None:
    """Nach dem Dienststart: Ob die Anmeldung noch gilt, entscheiden die Kontosignatur beim Lesen und Toshiba selbst."""
    directory = _open_auth_dir()
    if directory is None:
        return
    try:
        for key, value in _stored_auth(directory).items():
            setattr(session, key, value)
    except (OSError, ValueError):
        pass  # Eine unbrauchbare Datei ersetzt oder löscht der nächste Durchlauf.
    finally:
        os.close(directory)


def _toshiba_api_request(
    path: str,
    *,
    token_type: str | None = None,
    token: str | None = None,
    get: dict[str, str] | None = None,
    post: dict[str, Any] | None = None,
    timeout: float = 20.0,
) -> Any:
    url = TOSHIBA_BASE_URL + path
    if get:
        url += "?" + urllib.parse.urlencode(get)
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": TOSHIBA_USER_AGENT,
    }
    if token_type and token:
        headers["Authorization"] = f"{token_type} {token}"
    if TOSHIBA_OWN_ID["id"]:
        headers["Device-ID"] = TOSHIBA_OWN_ID["id"]
    body = json.dumps(post).encode("utf-8") if post is not None else None
    request = urllib.request.Request(url, data=body, headers=headers, method="POST" if post is not None else "GET")
    context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            raw_payload = response.read()
    except urllib.error.HTTPError as exc:
        retry_after = exc.headers.get("Retry-After") if exc.headers is not None else None
        raise ToshibaHttpError(
            int(exc.code),
            path,
            _parse_retry_after_seconds(retry_after),
        ) from exc
    except Exception as exc:
        cause = getattr(exc, "reason", None)
        kind = type(cause if isinstance(cause, BaseException) else exc).__name__
        raise ToshibaApiError("Netzwerkfehler", path, f"Netzwerkfehler {kind}") from exc

    try:
        decoded = json.loads(raw_payload.decode("utf-8"))
    except Exception as exc:
        raise ToshibaApiError("Ungültige Antwort", path, "Antwort ist kein JSON") from exc

    if not isinstance(decoded, dict):
        raise ToshibaApiError("Unerwartete Antwort", path, "Antwort ohne Felder")
    if decoded.get("IsSuccess") is True:
        return decoded.get("ResObj")
    status = decoded.get("StatusCode")
    try:
        http_like_status = int(status)
    except (TypeError, ValueError):
        http_like_status = 0
    if status == "InvalidUserNameorPassword":
        http_like_status = 401
    if http_like_status in (401, *TOSHIBA_WAIT_STATUS):
        raise ToshibaHttpError(http_like_status, path)
    # Den Text der Gegenseite nie weitergeben, er kann Kennungen enthalten. Der Fehlercode ist eine Zahl oder ein festes Wort.
    word = status if isinstance(status, str) and re.fullmatch(r"[A-Z][A-Za-z]{2,39}", status) else None
    raise ToshibaApiError("Toshiba API-Fehler", path, f"Code {http_like_status or word}" if http_like_status or word else "ohne Zahlencode")


def _signed_byte(value: int) -> int:
    return struct.unpack("b", bytes([value & 0xFF]))[0]


def _enum_value(raw: int, mapping: dict[int, str]) -> str:
    return mapping.get(raw, f"0x{raw:02x}")


def _temp_value(raw: int) -> int | None:
    signed = _signed_byte(raw)
    if signed in (-128, -1) or raw == 0x7F:
        return None
    if raw == 126:
        return -1
    return signed


def _decode_toshiba_state(hex_state: str) -> dict[str, Any]:
    if not isinstance(hex_state, str) or len(hex_state) < 38:
        return {"raw_len": len(hex_state) if isinstance(hex_state, str) else 0, "decode_error": "state too short"}
    extended = hex_state[:12] + "0" + hex_state[12] + "0" + hex_state[13:38]
    try:
        data = struct.unpack("BBbBBBBBBbbBBBBBBBBB", bytes.fromhex(extended))
    except Exception as exc:
        return {"raw_len": len(hex_state), "decode_error": str(exc)}
    return {
        "status": _enum_value(data[0], {0x30: "ON", 0x31: "OFF", 0x02: "NONE", 0xFF: "NONE"}),
        "mode": _enum_value(data[1], {0x41: "AUTO", 0x42: "COOL", 0x43: "HEAT", 0x44: "DRY", 0x45: "FAN", 0x00: "NONE", 0xFF: "NONE"}),
        "target_temp_c": _temp_value(data[2] & 0xFF),
        "fan": _enum_value(data[3], {0x41: "AUTO", 0x31: "QUIET", 0x32: "LOW", 0x33: "MEDIUM_LOW", 0x34: "MEDIUM", 0x35: "MEDIUM_HIGH", 0x36: "HIGH", 0x00: "NONE", 0xFF: "NONE"}),
        "swing": _enum_value(data[4], {0x31: "OFF", 0x41: "SWING_VERTICAL", 0x42: "SWING_HORIZONTAL", 0x43: "SWING_BOTH", 0x50: "FIXED_1", 0x51: "FIXED_2", 0x52: "FIXED_3", 0x53: "FIXED_4", 0x54: "FIXED_5", 0x00: "NONE", 0xFF: "NONE"}),
        "power_selection": _enum_value(data[5], {0x32: "POWER_50", 0x4B: "POWER_75", 0x64: "POWER_100", 0xFF: "NONE"}),
        "merit_a": _enum_value(data[7], {0x0: "OFF", 0x1: "HIGH_POWER", 0x2: "SILENT_1", 0x3: "ECO", 0x4: "HEATING_8C", 0x5: "SLEEP", 0x6: "FLOOR", 0x7: "COMFORT", 0xA: "SILENT_2", 0xF: "NONE"}),
        "indoor_temp_c": _temp_value(data[9] & 0xFF),
        "outdoor_temp_c": _temp_value(data[10] & 0xFF),
        "raw_len": len(hex_state),
    }


def _toshiba_device_summary(device: dict[str, Any], state_obj: dict[str, Any] | None) -> dict[str, Any]:
    current_state = ""
    if state_obj and isinstance(state_obj.get("ACStateData"), str):
        current_state = state_obj["ACStateData"]
    elif isinstance(device.get("ACStateData"), str):
        current_state = device["ACStateData"]
    decoded = _decode_toshiba_state(current_state) if current_state else {}
    cdu = (state_obj or {}).get("Cdu")
    fcu = (state_obj or {}).get("Fcu")
    summary = {
        "name": str(device.get("Name", "") or ""),
        "ac_id_tail": str(device.get("Id", "") or "")[-6:],
        "unique_id_tail": str(device.get("DeviceUniqueId", "") or "")[-6:],
        "firmware": str(device.get("FirmwareVersion", "") or ""),
        "model_id": str(device.get("ACModelId", "") or ""),
        "cdu_model": cdu.get("model_name") if isinstance(cdu, dict) else None,
        "fcu_model": fcu.get("model_name") if isinstance(fcu, dict) else None,
        "state": decoded,
    }
    if state_obj and "state_error" in state_obj:
        summary["state_error"] = str(state_obj["state_error"])
    return summary


def _login_rejected_text(session: ToshibaCloudSession) -> str:
    retry_at = datetime.fromtimestamp(math.ceil(session.rate_limit_until_ts)).strftime("%d.%m.%Y %H:%M")
    return f"Toshiba lehnt die Anmeldung ab (HTTP 401). Nächster Versuch ab {retry_at} Uhr, mit geänderten Zugangsdaten sofort."


def _own_error_text(exc: Exception) -> str:
    """Nur selbst formulierte Meldungen gehen in den Status; andere Fehlertexte können Inhalte der Gegenseite tragen."""
    return str(exc) if isinstance(exc, RuntimeError) else f"Unerwarteter Fehler ({type(exc).__name__})"


def read_toshiba_cloud_status(
    cfg: dict[str, Any],
    now_ts: float | None = None,
    *,
    session: ToshibaCloudSession | None = None,
) -> dict[str, Any]:
    started = time.time()
    now = float(now_ts if now_ts is not None else started)
    username = cfg_text(cfg, "climate_toshiba_username")
    password = cfg_text(cfg, "climate_toshiba_password")
    cloud_session = session if session is not None else ToshibaCloudSession()
    account_signature = hashlib.sha256(f"{username}\0{password}".encode("utf-8")).hexdigest()
    request_performed = False
    login_performed = False
    session_reused = False
    reauthenticated = False

    def response_duration() -> float:
        return round(max(0.0, time.time() - started), 3)

    try:
        if not username or not password:
            raise RuntimeError("Toshiba-Zugangsdaten fehlen")

        if cloud_session.in_rate_limit(now):
            backoff = cloud_session.public_backoff_fields(now)
            retry_at_iso = str(backoff.get("retry_at_iso") or "")
            attempt_ts = cloud_session.rate_limit_started_ts or now
            return {
                "success": False,
                "ts": int(attempt_ts),
                "ts_iso": datetime.fromtimestamp(attempt_ts).isoformat(timespec="seconds"),
                "duration_s": response_duration(),
                "error": (_login_rejected_text(cloud_session) if cloud_session.rate_limit_http_status == 401
                          else f"Toshiba Cloud: Wartezeit bis {retry_at_iso}"),
                "request_performed": False,
                "login_performed": False,
                "session_reused": False,
                "reauthenticated": False,
                **backoff,
            }

        if cloud_session.account_signature and cloud_session.account_signature != account_signature:
            cloud_session.clear_auth()

        def login() -> None:
            nonlocal request_performed, login_performed
            request_performed = True
            login_result = _toshiba_api_request(
                "/api/Consumer/Login",
                post={"Username": username, "Password": password},
            )
            if not isinstance(login_result, dict):
                raise RuntimeError("Toshiba Login ohne gültiges Objekt")
            cloud_session.set_auth(login_result, account_signature)
            login_performed = True

        session_reused = cloud_session.has_auth(account_signature)
        if not session_reused:
            cloud_session.clear_auth()
            login()

        reauth_used = False

        def authorized_request(path: str, get_factory: Callable[[ToshibaCloudSession], dict[str, str]]) -> Any:
            nonlocal request_performed, login_performed, reauthenticated, reauth_used

            def perform() -> Any:
                nonlocal request_performed
                request_performed = True
                return _toshiba_api_request(
                    path,
                    get=get_factory(cloud_session),
                    token_type=cloud_session.token_type,
                    token=cloud_session.access_token,
                )

            try:
                return perform()
            except ToshibaHttpError as exc:
                if exc.status != 401 or reauth_used:
                    raise
                reauth_used = True
                reauthenticated = True
                cloud_session.clear_auth()
                login()
                return perform()

        mapping = authorized_request(
            "/api/AC/GetConsumerACMapping",
            lambda current: {"consumerId": current.consumer_id},
        )
        devices: list[dict[str, Any]] = []
        targets: dict[str, dict[str, Any]] = {}
        for group in mapping if isinstance(mapping, list) else []:
            if not isinstance(group, dict):
                continue
            ac_list = group.get("ACList")
            for item in ac_list if isinstance(ac_list, list) else []:
                if not isinstance(item, dict):
                    continue
                state_obj: dict[str, Any] | None = None
                ac_id = str(item.get("Id") or "")
                if ac_id:
                    try:
                        state_candidate = authorized_request(
                            "/api/AC/GetCurrentACState",
                            lambda current, current_ac_id=ac_id: {
                                "consumerId": current.consumer_id,
                                "ACId": current_ac_id,
                            },
                        )
                        state_obj = state_candidate if isinstance(state_candidate, dict) else None
                    except ToshibaHttpError as exc:
                        if exc.status in (401, *TOSHIBA_WAIT_STATUS):
                            raise
                        state_obj = {"state_error": str(exc)}
                    except Exception as exc:
                        state_obj = {"state_error": _own_error_text(exc)}
                devices.append(_toshiba_device_summary(item, state_obj))
                tail, target = ac_id[-6:], str(item.get("DeviceUniqueId") or "")
                if tail in targets or not tail or not target:
                    targets[tail] = {}  # nicht eindeutig: kein Befehl
                else:
                    targets[tail] = {"id": ac_id, "target": target, "features": item.get("MeritFeature"),
                                     "state": (state_obj or {}).get("ACStateData") or item.get("ACStateData")}

        cloud_session.devices = targets
        cloud_session.clear_rate_limit()
        return {
            "success": True,
            "ts": int(now),
            "ts_iso": datetime.fromtimestamp(now).isoformat(timespec="seconds"),
            "duration_s": response_duration(),
            "device_count": len(devices),
            "devices": devices,
            "request_performed": request_performed,
            "login_performed": login_performed,
            "session_reused": session_reused,
            "reauthenticated": reauthenticated,
            **cloud_session.public_backoff_fields(now),
        }
    except ToshibaHttpError as exc:
        if exc.status in (401, *TOSHIBA_WAIT_STATUS):
            cloud_session.mark_rejected(now, exc.retry_after_s, exc.status)
        backoff = cloud_session.public_backoff_fields(now)
        return {
            "success": False,
            "ts": int(now),
            "ts_iso": datetime.fromtimestamp(now).isoformat(timespec="seconds"),
            "duration_s": response_duration(),
            "error": str(exc) if exc.status != 401 else _login_rejected_text(cloud_session),
            "request_performed": request_performed,
            "login_performed": login_performed,
            "session_reused": session_reused,
            "reauthenticated": reauthenticated,
            **backoff,
            "http_status": exc.status,
        }
    except Exception as exc:
        return {
            "success": False,
            "ts": int(now),
            "ts_iso": datetime.fromtimestamp(now).isoformat(timespec="seconds"),
            "duration_s": response_duration(),
            "error": _own_error_text(exc),
            "request_performed": request_performed,
            "login_performed": login_performed,
            "session_reused": session_reused,
            "reauthenticated": reauthenticated,
            **cloud_session.public_backoff_fields(now),
        }


def _device_state_value(devices: list[dict[str, Any]], key: str) -> Any:
    for device in devices:
        state = device.get("state")
        if isinstance(state, dict) and state.get(key) not in (None, ""):
            return state[key]
    return None


def _clean_cloud_devices(devices: Any) -> list[dict[str, Any]]:
    if not isinstance(devices, list):
        return []
    clean: list[dict[str, Any]] = []
    allowed_device_keys = {"name", "ac_id_tail", "unique_id_tail", "firmware", "model_id", "cdu_model", "fcu_model", "state_error"}
    allowed_state_keys = {
        "status", "mode", "target_temp_c", "fan", "swing", "power_selection", "merit_a",
        "indoor_temp_c", "outdoor_temp_c", "raw_len", "decode_error",
    }
    for item in devices:
        if not isinstance(item, dict):
            continue
        device = {key: item.get(key) for key in allowed_device_keys if item.get(key) not in (None, "")}
        state = item.get("state")
        if isinstance(state, dict):
            device["state"] = {key: state.get(key) for key in allowed_state_keys if state.get(key) not in (None, "")}
        clean.append(device)
    return clean


def _normalize_selector(value: Any) -> str:
    return str(value or "").strip().casefold()


def _selector_matches_device(selector: str, device: dict[str, Any]) -> bool:
    normalized = _normalize_selector(selector)
    if not normalized:
        return False
    candidates = [
        _normalize_selector(device.get("name")),
        _normalize_selector(device.get("ac_id_tail")),
        _normalize_selector(device.get("unique_id_tail")),
    ]
    if normalized in candidates:
        return True
    for candidate in candidates[1:]:
        if candidate and len(candidate) >= 4 and normalized.endswith(candidate):
            return True
    return False


def _annotate_configured_devices(devices: list[dict[str, Any]], selectors: list[str]) -> tuple[int, list[str]]:
    matched: set[int] = set()
    for selector in selectors:
        for device in devices:
            if _selector_matches_device(selector, device):
                device["config_selector"] = selector
                device["configured"] = True
                matched.add(id(device))
                break
    for device in devices:
        if "configured" not in device:
            device["configured"] = False
    unmatched = [
        selector
        for selector in selectors
        if not any(_selector_matches_device(selector, device) for device in devices)
    ]
    return len(matched), unmatched


def build_control_status(
    cfg: dict[str, Any],
    climate_load: dict[str, Any] | None = None,
    now_ts: float | None = None,
    *,
    read_cloud: bool = False,
    cloud_reader: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    cloud_session: ToshibaCloudSession | None = None,
    closing: bool = False,
) -> dict[str, Any]:
    now = float(now_ts if now_ts is not None else time.time())
    climate_load = climate_load if isinstance(climate_load, dict) else {}
    provider = normalize_provider(cfg.get("climate_control_provider"))
    mode = policy.normalize_mode(cfg_text(cfg, "climate_control_mode", "off"))
    device_ids = parse_device_ids(cfg.get("climate_toshiba_device_ids"))

    enabled = _truthy(cfg.get("climate_control_enable", "0"))
    cloud_enabled = _truthy(cfg.get("climate_toshiba_cloud_enable", "0"))
    has_account = bool(cfg_text(cfg, "climate_toshiba_username") and cfg_text(cfg, "climate_toshiba_password"))
    has_device = bool(device_ids)

    reason = "disabled"
    control_ready = False
    if enabled:
        if mode == "off":
            reason = "mode_off"
        elif provider == "local_only":
            reason = "local_adapter_not_available"
        elif not cloud_enabled:
            reason = "toshiba_cloud_disabled"
        elif not has_account:
            reason = "toshiba_cloud_config_incomplete"
        else:
            reason = "toshiba_adapter_not_implemented"

    has_meter_list = isinstance(climate_load.get("meters"), list)
    meter2_ip = cfg_text(cfg, "climate_meter2_ip").lower()
    dual_meter = has_meter_list or meter2_ip not in {"", "0", "0.0.0.0", "none", "null"}
    if has_meter_list:
        climate_load = next((m for m in climate_load["meters"] if isinstance(m, dict) and m.get("id") == "meter1"), {})
    power_w = _safe_float(climate_load.get("power_w", climate_load.get("climate_power_w")), 0.0)
    load_age_s = max(0.0, now - _safe_float(climate_load.get("ts"), now))
    meter_power_valid = True
    meter_reason = ""
    if dual_meter:
        # Auch beim Schemaübergang ausschließlich die frische Primärmessung verwenden.
        value = climate_load.get("power_w", climate_load.get("climate_power_w"))
        stamp = climate_load.get("ts")
        valid_stamp = bool(isinstance(stamp, (int, float)) and not isinstance(stamp, bool)
                           and math.isfinite(stamp) and 0 < stamp <= now)
        load_age_s = now - stamp if valid_stamp else None
        max_age_s = max(30, min(120, 3 * max(5, _safe_float(cfg.get("climate_poll_s"), 15))))
        valid_value = bool(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value))
        valid_flag = climate_load.get("power_valid", climate_load.get("measurement_valid", False))
        meter_power_valid = bool(valid_value and valid_flag and climate_load.get("online")
                                 and load_age_s is not None and load_age_s <= max_age_s)
        if not meter_power_valid:
            power_w = None
            if not climate_load:
                meter_reason = "missing"
            elif not valid_stamp:
                meter_reason = "timestamp_invalid"
            elif load_age_s > max_age_s:
                meter_reason = "stale"
            else:
                meter_reason = str(climate_load.get("reason") or "power_invalid")

    devices: list[dict[str, Any]] = []
    cloud_connected = False
    cloud_error = ""
    cloud_duration_s: float | None = None
    cloud_read_ts: int | None = None
    cloud_read_iso = ""
    cloud_rate_limited = False
    cloud_http_status: int | None = None
    cloud_retry_at_ts: int | None = None
    cloud_retry_at_iso = ""
    cloud_retry_in_s = 0
    cloud_backoff_s = 0
    cloud_rate_limit_started_ts: int | None = None
    cloud_rate_limit_failures = 0
    cloud_request_performed = False
    cloud_login_performed = False
    cloud_session_reused = False
    cloud_reauthenticated = False
    # closing: Ein eigener Lauf ist noch auszuschalten; bis zur Bestätigung wird trotz Abschaltung gelesen.
    regular = enabled and provider == "toshiba_cloud" and cloud_enabled
    should_read_cloud = bool(read_cloud and has_account and (regular or closing))
    if should_read_cloud:
        try:
            cloud_status = cloud_reader(cfg) if cloud_reader is not None else read_toshiba_cloud_status(
                cfg,
                now_ts=now,
                session=cloud_session,
            )
        except Exception as exc:
            cloud_status = {"success": False, "error": _own_error_text(exc), "ts": int(now), "duration_s": 0.0}
        cloud_connected = bool(cloud_status.get("success"))
        cloud_error = "" if cloud_connected else str(cloud_status.get("error", "Toshiba Cloud konnte nicht gelesen werden"))
        cloud_duration_s = _safe_float(cloud_status.get("duration_s"), 0.0)
        cloud_read_ts = _safe_int(cloud_status.get("ts"), int(now), min_value=0)
        cloud_read_iso = str(cloud_status.get("ts_iso") or datetime.fromtimestamp(cloud_read_ts).isoformat(timespec="seconds"))
        cloud_rate_limited = bool(cloud_status.get("rate_limited"))
        cloud_http_status = _safe_int(cloud_status.get("http_status"), 0, min_value=0, max_value=999) or None
        cloud_retry_at_ts = _safe_int(cloud_status.get("retry_at_ts"), 0, min_value=0) or None
        cloud_retry_at_iso = str(cloud_status.get("retry_at_iso") or "")
        cloud_retry_in_s = _safe_int(cloud_status.get("retry_in_s"), 0, min_value=0, max_value=TOSHIBA_MAX_RETRY_AFTER_S)
        cloud_backoff_s = _safe_int(cloud_status.get("backoff_s"), 0, min_value=0, max_value=TOSHIBA_MAX_RETRY_AFTER_S)
        cloud_rate_limit_started_ts = _safe_int(cloud_status.get("rate_limit_started_ts"), 0, min_value=0) or None
        cloud_rate_limit_failures = _safe_int(
            cloud_status.get("rate_limit_failures"),
            0,
            min_value=0,
        )
        cloud_request_performed = bool(cloud_status.get("request_performed"))
        cloud_login_performed = bool(cloud_status.get("login_performed"))
        cloud_session_reused = bool(cloud_status.get("session_reused"))
        cloud_reauthenticated = bool(cloud_status.get("reauthenticated"))
        devices = _clean_cloud_devices(cloud_status.get("devices"))
        if not regular:
            pass
        elif cloud_connected:
            reason = "mode_off" if mode == "off" else "toshiba_cloud_readonly"
        elif cloud_rate_limited:
            reason = "toshiba_cloud_rate_limited"
        else:
            reason = "toshiba_cloud_read_failed"
    configured_device_count, unmatched_device_ids = _annotate_configured_devices(devices, device_ids)

    room_temp_c = _device_state_value(devices, "indoor_temp_c")
    outside_temp_c = _device_state_value(devices, "outdoor_temp_c")
    target_temp_c = _device_state_value(devices, "target_temp_c")
    ac_status = _device_state_value(devices, "status")
    ac_mode = _device_state_value(devices, "mode")
    fan = _device_state_value(devices, "fan")
    primary_device_name = str(devices[0].get("name") or "") if devices else ""

    status = {
        "success": True,
        "enabled": enabled,
        "read_only": True,
        "prepared": True,
        "active": False,
        "commands_allowed": False,
        "control_ready": control_ready,
        "reason": reason,
        "provider": provider,
        "mode": mode,
        "adapter": "planned",
        "cloud_enabled": cloud_enabled,
        "cloud_connected": cloud_connected,
        "cloud_error": cloud_error,
        "cloud_duration_s": round(cloud_duration_s, 3) if cloud_duration_s is not None else None,
        "cloud_last_read_ts": cloud_read_ts,
        "cloud_last_read_iso": cloud_read_iso,
        "cloud_rate_limited": cloud_rate_limited,
        "cloud_http_status": cloud_http_status,
        "cloud_rate_limit_started_ts": cloud_rate_limit_started_ts,
        "cloud_retry_at_ts": cloud_retry_at_ts,
        "cloud_retry_at_iso": cloud_retry_at_iso,
        "cloud_retry_in_s": cloud_retry_in_s,
        "cloud_backoff_s": cloud_backoff_s,
        "cloud_rate_limit_failures": cloud_rate_limit_failures,
        "cloud_request_performed": cloud_request_performed,
        "cloud_login_performed": cloud_login_performed,
        "cloud_session_reused": cloud_session_reused,
        "cloud_reauthenticated": cloud_reauthenticated,
        "cloud_device_count": len(devices),
        "credentials_configured": has_account,
        "device_ids_configured": has_device,
        "configured_device_count": configured_device_count,
        "unmatched_device_ids": unmatched_device_ids,
        "device_count": len(devices) if devices else len(device_ids),
        "device_ids": device_ids,
        "devices": devices,
        "primary_device_name": primary_device_name,
        "room_temp_c": room_temp_c,
        "indoor_temp_c": room_temp_c,
        "outside_temp_c": outside_temp_c,
        "outdoor_temp_c": outside_temp_c,
        "target_temp_c": target_temp_c,
        "ac_status": ac_status,
        "ac_mode": ac_mode,
        "fan": fan,
        "climate_power_w": round(max(0.0, power_w), 1) if power_w is not None else None,
        "climate_active": bool(climate_load.get("active", (power_w or 0) > 50.0)) and (not dual_meter or meter_power_valid),
        "climate_meter_online": bool(climate_load.get("online", False)) and (not dual_meter or meter_power_valid),
        "climate_load_age_s": round(load_age_s, 1) if load_age_s is not None else None,
        "ts": int(now),
        "ts_iso": datetime.fromtimestamp(now).isoformat(timespec="seconds"),
        "note": "Toshiba Cloud read-only; Kommandos bleiben gesperrt." if cloud_connected else "Vorbereitung ohne aktive Toshiba-Kommandos",
    }
    if dual_meter:
        status["climate_power_valid"] = meter_power_valid
        status["climate_meter_reason"] = meter_reason
    return status


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(tmp, path)


def write_state(path: Path, data: dict[str, Any]) -> None:
    """Dauerhafter Merker: vollständig auf den Datenträger, dann ersetzen."""
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.chmod(tmp, 0o664)
    os.replace(tmp, path)


class CommandChannel:
    """Einziger Ausgang für Klimabefehle. Diese Umsetzung sendet nichts; der Dienst setzt ToshibaChannel ein."""

    enabled = False
    reason = "nicht freigeschaltet"

    def prepare(self, username: str, data_dir: Path, live: bool, now: float) -> None:
        pass

    def own_id(self) -> str:
        return ""

    def status(self, now: float) -> dict[str, Any]:  # noqa: ARG002
        return {}

    def send(self, unit_id: str, command: dict[str, Any]) -> bool:  # noqa: ARG002
        return False

    def changed_since(self, ts: float) -> bool:  # noqa: ARG002
        return False


class ClimateRuntime:
    """Ein Durchlauf je Minute: Toshiba alle fünf Minuten lesen (nach Befehl, Klick oder Meldung sofort), entscheiden, merken."""

    def __init__(self, cloud_session: ToshibaCloudSession, channel: CommandChannel | None = None):
        self.session = cloud_session
        self.channel = channel or CommandChannel()
        self.cloud: dict[str, Any] | None = None
        self.cloud_due_ts = 0.0
        self.cloud_account = ""
        self.cloud_try_ts = 0.0
        self.units: dict[str, dict[str, Any]] = {}
        self.choices: dict[str, Any] = {}
        self.live_control = self.closing = self.active = False
        self.live: dict[str, Any] = {}
        self.hold: dict[str, Any] = {}
        self.probes: list[tuple[float, float, float]] = []
        self.logged: dict[str, str] = {}
        self.share_known_ts: float | None = None
        self.state: dict[str, Any] | None = None
        self.saved = ""

    def read_cloud(self, cfg: dict[str, Any], now: float) -> dict[str, Any]:
        account = cfg_text(cfg, "climate_toshiba_username") + "\0" + cfg_text(cfg, "climate_toshiba_password")
        account = hashlib.sha256(account.encode("utf-8")).hexdigest()
        changed = account != self.cloud_account
        if changed and self.session.rate_limit_http_status == 401:
            self.session.clear_rate_limit()  # Die Wartezeit galt den alten Zugangsdaten.
        if self.cloud is None or changed or not 0 < self.cloud_due_ts - now <= CLOUD_POLL_S:
            self.cloud = read_toshiba_cloud_status(cfg, now_ts=now, session=self.session)
            self.cloud_due_ts, self.cloud_try_ts = now + CLOUD_POLL_S, now
            self.cloud_account = account
        elif self.cloud.get("rate_limited"):
            http_status = self.cloud.get("http_status")
            self.cloud = {**self.cloud, **self.session.public_backoff_fields(now), "http_status": http_status}
        return self.cloud

    def _load_state(self, path: Path, now: float) -> None:
        if self.state is not None:
            return
        data = read_json(path)
        if data.get("schema") == STATE_SCHEMA and isinstance(data.get("units"), dict):
            self.state = data
            self.saved = json.dumps(data, sort_keys=True)
        else:
            # Ohne Merker ist ein früherer Handeingriff unbekannt: Nur eine frische Wahl gilt.
            self.state = {"schema": STATE_SCHEMA, "hand_before_ts": now - 600, "units": {}}
        if not isinstance(self.state.get("hand"), dict):
            self.state["hand"] = {}

    def prepare(self, cfg: dict[str, Any], data_dir: Path, now: float) -> None:
        """Vor dem Lesen: Merker und Wahl laden, eigenen Lauf nach dem Abschalten erkennen, Lesezeitpunkt vorziehen."""
        self._load_state(data_dir / "climate_state.json", now)
        choices = read_json(data_dir / "climate_choice.json")
        choices = choices.get("units") if choices.get("schema") == CHOICE_SCHEMA else {}
        self.choices = {key: item for key, item in choices.items() if isinstance(item, dict)} if isinstance(choices, dict) else {}
        for key, item in self.choices.items():
            until = policy.number(item.get("until_ts"))
            if item.get("choice") == "manual" and until is not None and until <= now:
                # „Läuft bis“ ist erreicht: derselbe Weg wie ein Klick auf „Ausschalten“ zu dieser Zeit.
                self.choices[key] = {**item, "choice": "off", "ts": until, "timer": True}
        enabled, entries = _truthy(cfg_text(cfg, "climate_control_enable")), self.state["units"].values()
        cloud = (enabled and _truthy(cfg_text(cfg, "climate_toshiba_cloud_enable"))
                 and normalize_provider(cfg.get("climate_control_provider")) == "toshiba_cloud")
        self.live_control = (
            self.channel.enabled and cloud and policy.normalize_mode(cfg_text(cfg, "climate_control_mode")) == "control")
        self.channel.prepare(cfg_text(cfg, "climate_toshiba_username"), data_dir, self.live_control, now)
        TOSHIBA_OWN_ID["id"] = self.channel.own_id() if cloud else ""
        off = self.channel.enabled and not self.live_control
        self.closing = off and any(policy.owns(entry) for entry in entries)
        self.active = enabled or self.closing or (off and any(entry.get("alarm") for entry in entries))
        # Nach einem Klick und nach einem Befehl zählt der frische Stand, nicht der nächste Fünf-Minuten-Takt.
        # Ohne Verbindung wartet ein Klick auf den regulären Abruf.
        connected = bool(self.cloud and self.cloud.get("success"))
        clicked = [policy.number(item.get("ts")) or 0 for item in self.choices.values()
                   if connected and item.get("choice") in ("automatic", "off")]
        sent = [entry["sent"]["ts"] for entry in entries if entry.get("sent") and not entry["sent"]["lost"]]
        hands = {key: item["hand"] for key, item in self.choices.items() if isinstance(item.get("hand"), dict)}
        clicked += [policy.number(hand.get("ts")) or 0 for key, hand in hands.items()
                    if connected and self.state["hand"].get(key, {}).get("ts") != policy.number(hand.get("ts"))]
        sent += [record["sent_ts"] for record in self.state["hand"].values() if record["state"] == "sent"]
        # Nach einem 403 bleibt es beim regulären Abruf, sonst folgte das zweite schon nach einer Minute.
        if not self.session.forbidden and (any(self.cloud_try_ts < ts + 1 and ts <= now for ts in clicked)
                                           or any(self.cloud_try_ts < ts + policy.CONFIRM_S for ts in sent)):
            self.cloud_due_ts = now
        # Eine Meldung vom Gerät zieht nur den Abruf vor. Ist er noch auf dem alten Stand, folgt mit dem Minutentakt einer.
        elif self.changed(now, late_s=30):
            self.cloud_due_ts = now

    def changed(self, now: float, late_s: float = 0) -> bool:
        """Änderung am Gerät gemeldet und noch nicht gelesen. Auf einen eigenen Befehl wartet der Minutentakt."""
        state = self.state or {}
        waiting = (any(entry.get("sent") and not entry["sent"]["lost"] for entry in state.get("units", {}).values())
                   or any(record["state"] == "sent" for record in state.get("hand", {}).values()))
        return bool(self.live_control and self.cloud and self.cloud.get("success") and not self.session.forbidden
                    and not waiting and self.channel.changed_since(self.cloud_try_ts - late_s))

    def _grid_share(self, live: dict[str, Any], wallboxes: dict[str, Any], now: float) -> float | None:
        """Eine Probe je E3DC-Meldung: Netzbezug und Verbrauch, jede Wallbox genau einmal abgezogen."""
        boxes = wallbox_actual_power_snapshot(live, wallboxes, now_s=now)
        stamp, cars = policy.number(live.get("_ts")), boxes["live_w"]  # Summe der E3DC-Wallboxen
        values = [policy.number(live.get(key)) if live.get(key + "_Valid") is True else None
                  for key in ("Grid_Power", "PV_Power", "Battery_Power")]
        plugged = {item.get("id") for item in wallboxes.get("wb_details") or [] if isinstance(item, dict) and item.get("plug") is True}
        for key, point in boxes["points"].items():
            if point["role"] == "native_separate" or cars is None:
                continue
            if point["valid"]:
                cars += point["values"]["power_w"]
            elif key in plugged:
                cars = None
            # Ohne Messung und ohne Auto bleibt sie Teil des Verbrauchs; das macht die Regel höchstens strenger.
        if cars is not None and None not in values and (not self.probes or stamp > self.probes[-1][0]):
            grid, pv, battery = values
            self.probes.append((stamp, grid - cars, grid + pv - battery - cars))
        self.probes = [probe for probe in self.probes if now - probe[0] < policy.SHARE_WINDOW_S]
        share = policy.grid_share(self.probes, now)
        if share is not None or self.share_known_ts is None:
            self.share_known_ts = now
        return share

    def _hold(self, cfg: dict[str, Any], ramdisk: Path) -> dict[str, Any] | None:
        """Letzte gültige Angabe des Speicherdienstes, was über dem Boden der Notstrom-Vorhaltung liegt; None ohne „Halten“."""
        if cfg_text(cfg, "storage_backup_hold_enable") != "2":
            return None
        control = read_json(ramdisk / "storage_manager_state.json").get("backup_hold_control")
        control = control if isinstance(control, dict) else {}
        free = policy.number(control.get("remaining_energy_wh"))
        if control.get("active") is True and free is not None:
            self.hold = {"ts": policy.number(control.get("now_s")), "free_wh": free}
        return self.hold

    def _facts(self, cfg: dict[str, Any], options: dict[str, Any], ramdisk: Path, now: float) -> dict[str, Any]:
        live = read_json(ramdisk / "live_data_py.json")
        share = self._grid_share(live, read_json(ramdisk / "wallbox_native.json"), now)
        if live.get("RSCP_Sample_Valid") is True:
            self.live = {"ts": policy.number(live.get("_ts")), "soc": policy.number(live.get("SOC")),
                         "emergency_status": storage_emergency_status(live)}
        live = self.live
        e3dc_valid = bool(live.get("ts") is not None and 0 <= now - live["ts"] <= policy.LIVE_MAX_AGE_S
                          and live["soc"] is not None and live["emergency_status"] is not None)
        tariff = policy.tariff_state({key: cfg[key] for key in (
            "stromtarif_typ", "strompreis_cheap", "strompreis_basis", "strompreis_uht", "heat_tariff_shift_windows",
        ) if cfg.get(key) is not None}, now)
        rest = policy.rest_kwh(read_json(ramdisk / "storage_plan.json"), live["soc"] if e3dc_valid else None, now,
                               now + policy.HORIZON_S)
        rest = policy.limit_rest(rest, self._hold(cfg, ramdisk), now)
        mean = policy.day_mean(read_json(ramdisk / "weather_forecast.json"), now)
        direction = policy.house_direction(mean, self.state.get("direction"))
        if direction:
            self.state["direction"] = direction
        return {
            "now": now, "cfg": options, "e3dc_valid": e3dc_valid,
            "emergency": e3dc_valid and live["emergency_status"] in (1, 4), "rest": rest, "tariff": tariff,
            "grid_share": share, "share_pending": now - self.share_known_ts < policy.SHARE_WINDOW_S,
            "window_until_ts": tariff["open_until_ts"], "real": self.live_control,
            "direction": direction, "outdoor_mean_c": mean,
            "cooling_block": policy.cooling_block(_truthy(cfg_text(cfg, "luxtronik")),
                                                  read_json(ramdisk / "energy_decision_latest.json"), now),
        }

    @staticmethod
    def _known_state(device: dict[str, Any]) -> dict[str, Any]:
        """Eco kennen nur die Modellnummern 2 und 3; sonst bleibt die Zusatzfunktion unberührt."""
        state = device.get("state") or {}
        return state if str(device.get("model_id")) in ("2", "3") else {**state, "merit_a": None}

    def step(self, cfg: dict[str, Any], status: dict[str, Any], data_dir: Path, ramdisk: Path,
             now: float) -> dict[str, Any]:
        """Entscheidet für alle Innengeräte und gibt den Anzeigeblock zurück."""
        state_path = data_dir / "climate_state.json"
        entries = self.state["units"]
        if status["cloud_connected"]:
            self.units = {
                str(device["ac_id_tail"]): {
                    "name": str(device.get("name") or device["ac_id_tail"]), "read_ts": status["cloud_last_read_ts"],
                    "report": policy.usable_report(self._known_state(device)),
                    "selected": bool(device["configured"] or not status["device_ids"]),
                }
                for device in status["devices"] if device.get("ac_id_tail")
                and (device["configured"] or not status["device_ids"] or str(device["ac_id_tail"]) in entries)
            }
            self.state["names"] = {key: unit["name"] for key, unit in self.units.items() if unit["selected"]}
        # Nach einem Dienststart ohne Verbindung bleiben die zuletzt gelesenen Innengeräte sichtbar und einstellbar.
        known = {} if self.units else self.state.get("names")
        if known is None:  # Merker ohne Namensliste: Bediente Geräte erscheinen bis zum ersten Lesen mit ihrer Kennung.
            known = {key: "Innengerät " + key for key in self.choices}
        known = {**known, **{key: entry["name"] for key, entry in entries.items() if not self.units or policy.owns(entry)}}
        units = {key: {"name": name, "read_ts": None, "report": None, "selected": not self.units} for key, name in known.items()}
        units.update(self.units)
        options = policy.settings({key: cfg_text(cfg, key) for key in cfg if key.startswith("climate_")})
        if not status["enabled"]:
            options["mode"] = "off"
        block: dict[str, Any] = {
            "mode": options["mode"], "sending": self.live_control, "sending_reason": self.channel.reason, "units": [],
        }
        commands: list[tuple[str, dict[str, Any]]] = []
        for key, unit in units.items():
            choice = self.choices.get(key, {})
            unit = units[key] = {**unit, "choice": choice.get("choice"), "choice_ts": policy.number(choice.get("ts")),
                                 "choice_live": choice.get("live") is True, "timer": choice.get("timer"),
                                 "until_ts": policy.number(choice.get("until_ts")),
                                 "hand_on": policy.hand_on(self.state["hand"].get(key), now), "cfg": policy.unit_settings(choice.get("settings"))}
            entry, own = entries.get(key), self.live_control and unit["selected"]
            off_click = own and unit["choice"] == "off" and unit["choice_ts"] is not None
            if not off_click and (own or not self.channel.enabled or not entry
                                  or not (policy.owns(entry) or entry.get("alarm"))):
                continue
            entry, view, command = (policy.switch_off if off_click else policy.close_unit)(unit, entry, now)
            if entry is None:
                entries.pop(key, None)
            else:
                entries[key] = entry
            if command:
                commands.append((key, command))
            if view:
                unit["closing"] = True
                block["units"].append({"id": key, "name": unit["name"], **view})
        if options["mode"] == "off":
            for entry in entries.values():
                if entry["virtual"]:
                    entry.update(order=None, sent=None, night=None)
        else:
            facts = self._facts(cfg, options, ramdisk, now)
            facts["hand_before_ts"] = self.state["hand_before_ts"]
            for key, unit in units.items():
                if unit.get("closing") or not unit["selected"]:
                    continue
                opposite = {
                    policy.direction(entries.get(other), units[other]["report"]) for other in units
                    if other != key and policy.same_outdoor(unit["cfg"], units[other]["cfg"])
                }
                entry, view, command = policy.decide_unit({**unit, "opposite": opposite}, entries.get(key), facts)
                if entry is None:
                    entries.pop(key, None)
                else:
                    entries[key] = entry
                if command and options["mode"] == "control" and (facts["real"] or not self.channel.enabled):
                    commands.append((key, command))
                if facts["emergency"] and (unit["report"] or {}).get("status") == "ON" and not (facts["real"] and view.get("action")):
                    view["text"] += ". Notstrombetrieb: Das Gerät läuft weiter und verbraucht Akku; bei Bedarf am Gerät ausschalten"
                block["units"].append({"id": key, "name": unit["name"], **view})
            tariff = facts["tariff"]
            block.update(
                direction=facts["direction"], outdoor_mean_c=facts["outdoor_mean_c"],
                power_source="tariff" if options["tariff_allowed"] else "own",
                rest_kwh=facts["rest"]["kwh"], rest_valid=facts["rest"]["valid"], rest_reason=facts["rest"]["reason"],
                rest_until_ts=facts["rest"]["until_ts"], e3dc_valid=facts["e3dc_valid"],
                grid_share_pct=None if facts["grid_share"] is None else round(facts["grid_share"] * 100, 1),
                grid_share_valid=facts["grid_share"] is not None, grid_share_probes=len(self.probes),
                tariff_usable=tariff["usable"], tariff_reason=tariff["reason"], tariff_open_until_ts=tariff["open_until_ts"],
            )
        for row in block["units"]:
            unit = units[row["id"]]
            read = unit["read_ts"] is not None and 0 <= now - unit["read_ts"] <= policy.UNIT_MAX_AGE_S
            report = unit["report"] if read else None
            # Ohne frische Meldung sind Betrieb und Raumtemperatur unbekannt, nicht „aus“.
            row.update(running=report["status"] == "ON" if report else None, room_c=report["indoor_temp_c"] if report else None)
            # Für die Rückmeldung nach „Ausschalten“: Nur ein eigener Lauf wird auch später noch ausgeschaltet.
            row.update(connected=read, own_run=row["id"] in entries and policy.owns(entries[row["id"]]))
            if not read:
                row["text"] = "Zurzeit nicht verbunden. " + row["text"]
            if self.logged.get(row["id"]) != row["text"]:
                self.logged[row["id"]] = row["text"]
                print("Klima %s: %s" % (row["name"], row["text"]), flush=True)
        busy, hands = {key for key, _ in commands}, []
        self.state["hand"] = {key: item for key, item in self.state["hand"].items() if key in self.choices}
        for row in block["units"] if self.live_control else []:
            key, choice = row["id"], self.choices.get(row["id"], {})
            until, sent = policy.number(choice.get("until_ts")), (entries.get(key) or {}).get("sent")
            if choice.get("choice") == "manual" and until is not None:
                row.update(until_ts=int(until))
                if row["running"] is not False:
                    row["text"] = row["text"].replace("E3DC-Control ändert von selbst nichts", "E3DC-Control schaltet um %s aus" % policy.clock(until))
            elif choice.get("choice") == "automatic" and until is not None:
                entry = entries.get(key)
                if entry and entry["manual_since_ts"] is None and entry.get("until_done") != until:
                    row.update(until_ts=int(until))
            if not units[key]["selected"] or choice.get("choice") == "off" or not isinstance(choice.get("hand"), dict):
                continue
            record, shown, command = policy.hand_order(
                units[key], choice["hand"], self.state["hand"].get(key), key in busy or bool(sent and not sent["lost"]),
                facts["emergency"], now)
            if record:
                self.state["hand"][key] = record
            if command:
                hands.append((key, command))
            if shown:
                row["hand"] = {name: shown[name] for name in ("ts", "state", "text", "command")}
        # Erst merken, dann senden: Nach einem Absturz wird nichts doppelt gesendet.
        for _ in range(2):
            after = json.dumps(self.state, sort_keys=True)
            if after != self.saved or not state_path.exists():
                try:
                    write_state(state_path, self.state)
                    self.saved = after
                except OSError as exc:
                    # Ohne dauerhaften Merker ginge ein Handeingriff beim Neustart verloren: nichts senden.
                    block["state_error"] = str(exc)
                    for key, _ in commands:
                        policy.mark_lost(entries[key])
                    for key, _ in hands:
                        self.state["hand"][key].update(state="failed", text="Die Merker lassen sich nicht speichern")
                    commands, hands = [], []
            pending, commands = commands, []
            for key, command in pending:
                if not self.channel.send(key, command) and self.channel.enabled:
                    policy.mark_lost(entries[key], bool(self.channel.status(now).get("register_failed")))
            pending, hands = hands, []
            for key, command in pending:
                if not self.channel.send(key, command):
                    self.state["hand"][key].update(
                        state="failed", text=str(self.channel.status(now).get("send_error") or "nicht gesendet"))
        for row in block["units"]:
            if row.get("hand", {}).get("state") == "sent":
                row["hand"].update({name: self.state["hand"][row["id"]][name] for name in ("state", "text")})
        block.update(self.channel.status(now))
        return block


def _signal_handler(signum, frame):  # noqa: ARG001
    global RUNNING
    RUNNING = False


def _restored_cloud_session(output_path: Path, now_ts: float | None = None) -> ToshibaCloudSession:
    now = float(now_ts if now_ts is not None else time.time())
    session = ToshibaCloudSession()
    session.restore_rate_limit(read_json(output_path), now)
    restore_auth(session)
    return session


def run_once(
    config_path: Path,
    climate_path: Path,
    output_path: Path,
    *,
    cloud_session: ToshibaCloudSession | None = None,
    runtime: ClimateRuntime | None = None,
) -> dict[str, Any]:
    now = time.time()
    cfg = load_config(config_path)
    if runtime is None:
        runtime = ClimateRuntime(cloud_session if cloud_session is not None else _restored_cloud_session(output_path))
    runtime.prepare(cfg, config_path.parent, now)
    asked = False

    def cloud_reader(current: dict[str, Any]) -> dict[str, Any]:
        nonlocal asked
        asked = True
        return runtime.read_cloud(current, now)

    status = build_control_status(
        cfg,
        read_json(climate_path),
        now_ts=now,
        read_cloud=True,
        closing=runtime.closing,
        cloud_reader=cloud_reader,
    )
    # Vor der Automatik, damit auch ein Abbruch dort keine neue Anmeldung kostet.
    keep_auth(runtime.session if asked and runtime.session.has_auth(runtime.cloud_account) else None)
    if runtime.active:
        # Der Abruf bei Toshiba dauert; die E3DC-Werte danach sind jünger als `now`.
        status["automation"] = runtime.step(cfg, status, config_path.parent, output_path.parent, time.time())
    if runtime.live_control:
        status.update(commands_allowed=True, read_only=False, control_ready=True, adapter="toshiba_cloud",
                      note="Die Automatik schaltet Innengeräte, die auf „Automatik“ stehen.")
    atomic_write_json(output_path, status)
    return status


def _choice_stamp(data_dir: Path) -> int:
    try:
        return (data_dir / "climate_choice.json").stat().st_mtime_ns
    except OSError:
        return 0


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Klimaanlagen-Status lesen und Automatik entscheiden.")
    parser.add_argument("--config", default=str(CONFIG_FILE))
    parser.add_argument("--climate-load", default=str(CLIMATE_LOAD_FILE))
    parser.add_argument("--output", default=str(RAMDISK_FILE))
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)

    config_path = Path(args.config)
    climate_path = Path(args.climate_load)
    output_path = Path(args.output)

    signal.signal(signal.SIGTERM, _signal_handler)
    signal.signal(signal.SIGINT, _signal_handler)
    session = _restored_cloud_session(output_path)

    if args.once:
        # Einzelabfrage: Die Automatik gehört allein dem laufenden Dienst, sonst schalteten zwei Programme.
        atomic_write_json(output_path, build_control_status(
            load_config(config_path), read_json(climate_path), read_cloud=True, cloud_session=session))
        return 0

    runtime = ClimateRuntime(session, climate_sender.ToshibaChannel(session, _toshiba_api_request))

    while RUNNING:
        stamp = _choice_stamp(config_path.parent)
        run_once(config_path, climate_path, output_path, runtime=runtime)
        runtime.channel.listen(time.time(), runtime.live_control)
        started = time.time()
        # Eine Bedienung auf der Klima-Seite wartet nicht auf den Minutentakt, folgt dem letzten Durchlauf aber mit Abstand.
        while RUNNING and time.time() < started + CYCLE_S and (
                time.time() < started + CLICK_GAP_S or _choice_stamp(config_path.parent) == stamp) and (
                time.time() < started + REPORT_GAP_S or not runtime.changed(time.time())):
            time.sleep(min(1.0, max(0.0, started + CYCLE_S - time.time())))
    runtime.channel.listen(time.time(), False)
    runtime.prepare(load_config(config_path), config_path.parent, time.time())
    if not runtime.active:
        keep_auth(None)  # abgeschaltet, nicht nur neu gestartet
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
