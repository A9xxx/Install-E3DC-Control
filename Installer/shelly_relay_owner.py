"""Kontaktidentität und Rücklesung für Shelly-Wärmepumpenausgänge."""
import ipaddress
import socket
from itertools import combinations
from urllib.parse import urlsplit


EVU_OFF = "shelly_pause_contact_off"
EVU_UNKNOWN = "shelly_pause_readback_unknown_or_stale"
EVU_MAX_AGE_S = 90.0
SHELLY_LOCK_PREFIX = "transport:http-shelly:"
SHELLY_RELAY_DEFAULTS = {
    "shelly_sg_ip": "",
    "shelly_pause_ip": "",
    "shelly_3em_ip": "",
    "shelly_3em_enable": "0",
    "shelly_3em_relay_id": -1,
}


def shelly_configured(value):
    return str(value or "").strip().lower() not in {"", "0", "0.0.0.0", "none", "null"}


def _address_parts(value):
    text = "".join(str(value or "").split()).lower()
    if not shelly_configured(text):
        return None, None
    try:
        host = str(ipaddress.ip_address(text))
        return host, 80
    except ValueError:
        pass
    try:
        parsed = urlsplit(text if "://" in text else "//" + text)
        host = (parsed.hostname or "").rstrip(".")
        if (not shelly_configured(host) or parsed.scheme not in ("", "http")
                or parsed.username is not None or parsed.path not in ("", "/")
                or parsed.query or parsed.fragment):
            return None, None
    except ValueError:
        return None, None
    try:
        port = parsed.port if parsed.port is not None else 80
        return host, port if port > 0 else None
    except ValueError:
        return host, None


def normalized_shelly_address(value, *, resolve=True):
    """Liefert die numerische Adresse und den wirksamen HTTP-Port."""
    host, port = _address_parts(value)
    if host is None or port is None:
        return None
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if not resolve:
            return None
        try:
            target = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)[0][4][0]
            address = ipaddress.ip_address(target)
        except (OSError, ValueError, IndexError, UnicodeError):
            return None
    if address.is_unspecified:
        return None
    return str(getattr(address, "ipv4_mapped", None) or address), port


def _authority(endpoint):
    host, port = endpoint
    host = f"[{host}]" if ":" in host else host
    return host if port == 80 else f"{host}:{port}"


def bind_shelly_address(value):
    """Bindet das HTTP-Ziel einmal. Ein nicht aufgelöster Eintrag bleibt erkennbar."""
    if not shelly_configured(value):
        return ""
    endpoint = normalized_shelly_address(value)
    return _authority(endpoint) if endpoint else str(value).strip()


def shelly_http_authority(value):
    endpoint = normalized_shelly_address(value, resolve=False)
    return _authority(endpoint) if endpoint else None


def shelly_lock_key(value, channel):
    endpoint = normalized_shelly_address(value, resolve=False)
    if endpoint is None or channel < 0:
        return "transport:unknown"
    host, port = endpoint
    # Port 80 behält den bisherigen Sperrschlüssel, auch bei IPv6.
    lock_address = host if port == 80 else _authority(endpoint)
    return f"{SHELLY_LOCK_PREFIX}{lock_address}:switch:{channel}"


def same_shelly_address(first, second, *, resolve=True):
    a = normalized_shelly_address(first, resolve=resolve)
    b = normalized_shelly_address(second, resolve=resolve)
    if a is not None or b is not None:
        return a is not None and a == b
    # Unaufgelöste Ziele sind keine Schaltziele. Gleiche Einträge bleiben warnbar.
    a_host, a_port = _address_parts(first)
    b_host, b_port = _address_parts(second)
    return bool(a_host and a_host == b_host and a_port is not None and a_port == b_port)


def relay_id(value):
    """Liest die Relais-ID wie cfg_int. Unlesbare Werte bedeuten Messbetrieb."""
    try:
        return int(float(str(value).strip()))
    except (ValueError, TypeError, OverflowError):
        return -1


def bind_shelly_relay_config(cfg):
    """Liest die Topologie aus einem Konfigurationsstand zum Dienststart."""
    bound = {key: cfg.get(key, default) for key, default in SHELLY_RELAY_DEFAULTS.items()}
    for key in ("shelly_sg_ip", "shelly_pause_ip", "shelly_3em_ip"):
        bound[key] = bind_shelly_address(bound[key])
    return bound


def shelly_relay_warnings(cfg, *, bound=False):
    """Nennt die betroffenen Rollen bei gemeinsam eingetragenen Kontakten."""
    roles = [
        ("shelly_sg_ip", "SG-Ready-Boost", cfg.get("shelly_sg_ip"), 0),
        ("shelly_pause_ip", "EVU-Pause", cfg.get("shelly_pause_ip"), 0),
    ]
    if (str(cfg.get("wp_type", "")).strip() == "3"
            and str(cfg.get("shelly_3em_enable", "0")).strip().lower() in {"1", "true", "yes", "on"}):
        roles.append(("shelly_3em_relay_id", "Pro3EM-Budgetrelais",
                      cfg.get("shelly_3em_ip"), relay_id(cfg.get("shelly_3em_relay_id"))))
    if not bound:
        roles = [(key, label, bind_shelly_address(address), channel)
                 for key, label, address, channel in roles]
    warnings = {}
    for (_, first, a, channel_a), (key, second, b, channel_b) in combinations(roles, 2):
        if channel_a < 0 or channel_a != channel_b:
            continue
        same_contact = same_shelly_address(a, b, resolve=False)
        a_host, a_port = _address_parts(a)
        b_host, b_port = _address_parts(b)
        unclear_port = bool(a_host and a_host == b_host and None in (a_port, b_port))
        if not (same_contact or unclear_port):
            continue
        assignment = "demselben" if same_contact else "möglicherweise demselben"
        message = f"{first} und {second} sind {assignment} Shelly-Relais zugeordnet. Verdrahtung und Zuordnung prüfen."
        if "EVU-Pause" in (first, second):
            message += " Die EVU-Pause benötigt einen eigenen Kontakt."
        warnings.setdefault(key, []).append(message)
    return {key: " ".join(messages) for key, messages in warnings.items()}


def shelly_relay_conflict(cfg):
    return bool(shelly_relay_warnings(cfg))


def read_shelly_relay(address, get_json, *, channel=0, gen2_only=False):
    """Liest den booleschen Istzustand des gewünschten Gen1-/Gen2-Kanals."""
    authority = shelly_http_authority(address)
    if authority is None:
        return None
    paths = [(f"/rpc/Switch.GetStatus?id={channel}", "output")]
    if not gen2_only:
        paths.insert(0, (f"/relay/{channel}", "ison"))
    for path, key in paths:
        try:
            data = get_json(f"http://{authority}{path}")
            if isinstance(data, dict) and type(data.get(key)) is bool:
                return data[key]
        except Exception:
            continue
    return None


def shelly_evu_reason(state, source_ts, now_ts):
    if type(state) is not bool or not source_ts or not 0 <= now_ts - source_ts <= EVU_MAX_AGE_S:
        return EVU_UNKNOWN
    return EVU_OFF if state is False else ""
