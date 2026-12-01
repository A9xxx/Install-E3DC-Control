#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Schneeschalter je Dachfläche für die PV-Prognose.

Der Nutzer meldet Schnee. Für die betroffenen Dachflächen rechnet die Prognose
mit 0 statt mit dem Wert der Wettermodelle; alle Leser der Prognose sehen
denselben Wert. Eine automatische Schnee- oder Nebelerkennung gibt es nicht.

Zuschnitt:
- Eine Wechselrichtergruppe oder eine Dachfläche FC1 bis FC4 mit
  eingetragener Stringzuordnung hat einen eigenen Schalter. Die Nummern
  meinen bei der Kopplung „Externer AC-WR“ die Eingänge des
  Zusatzwechselrichters, sonst die Strings des E3DC. E3DC-Control prüft die
  Zuordnung nicht; dafür ist der Nutzer zuständig.
- Dachflächen ohne Zuordnung teilen sich je einen Schalter für den E3DC
  (Kopplung E3DC oder offen) und den Zusatzwechselrichter. Für das Ende
  vergleicht der gemeinsame Schalter die Leistung seines Wechselrichters
  mit der Prognose seiner Flächen. Bei offener Kopplung mit Zusatzwechselrichter
  zählen Gesamtleistung und Anlagenprognose.

Ende: Bei genügend Licht beendet E3DC-Control die Meldung, wenn die mittlere
Leistung einer abgeschlossenen Prognose-Viertelstunde mindestens die Hälfte
ihrer ungeschalteten Prognose erreicht und Messwerte mindestens die Hälfte
der Viertelstunde abdecken. Spätestens nach 72 Stunden endet die Meldung.

Dateien:
- ``SWITCH_FILE`` schreibt ausschließlich die Oberfläche (Nutzeraktion per POST).
- ``END_FILE`` schreibt ausschließlich der Prognosedienst (Ende mit Grund).
Das Modul sendet keine Gerätebefehle.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import tempfile
from typing import Any, Dict, Iterable, Mapping, Optional

try:
    from Installer.pv_forecast_topology import configured_generator_groups, has_explicit_topology_config
except ModuleNotFoundError:
    from pv_forecast_topology import configured_generator_groups, has_explicit_topology_config

SWITCH_FILE = "/var/www/html/data/pv_snow_switches.json"
END_FILE = "/var/www/html/data/pv_snow_switch_end.json"
SWITCH_SCHEMA = "pv_snow_switches_v1"
END_POLICY = "quarter_hour"
END_SCHEMA = "pv_snow_switch_end_v1"
STATUS_SCHEMA = "pv_snow_switch_status_v1"

ROOF_KEYS = ("FC1", "FC2", "FC3", "FC4")
STRING_CONFIG_KEYS = {key: "pv_forecast_strings_" + key.lower() for key in ROOF_KEYS}
STRING_CHOICES = ("", "1", "2", "3", "1,2", "1,3", "2,3", "1,2,3")
SHARED_E3DC = "e3dc"
SHARED_EXTERNAL = "ext"

MAX_DURATION_S = 72 * 3600
SLOT_S = 15 * 60
MIN_COVERAGE_S = SLOT_S / 2
SAMPLE_SUPPORT_S = 60.0
END_RATIO = 0.5
LIGHT_MIN_SHARE = 0.15
LIGHT_MIN_W = 300.0
E3DC_MEASUREMENT_MAX_AGE_S = 30.0
EXTERNAL_MEASUREMENT_MAX_AGE_S = 45.0
FUTURE_TOLERANCE_S = 300.0
MAX_FILE_BYTES = 65536

END_REASON_POWER = "power_recovered"
END_REASON_DURATION = "max_duration"
END_REASON_TEXT = {
    END_REASON_POWER: "Leistung erreicht",
    END_REASON_DURATION: "nach 72 Stunden",
    "manual": "von Hand beendet",
}

SLOT_ACTIVE_KEY = "pv_snow_switch_active"

logger = logging.getLogger("EnsemblePVForecaster")


def _finite(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def parse_strings(value: Any, max_number: int = 3) -> tuple:
    """Gültige Auswahl als Zahlentupel; leer, unbekannt oder unlesbar heißt keine Zuordnung."""

    text = str(value if value is not None else "").replace(" ", "").strip()
    parts = text.split(",")
    if any(part not in ("1", "2", "3", "4") for part in parts):
        return ()
    numbers = tuple(int(part) for part in parts)
    return numbers if numbers[-1] <= max_number and tuple(sorted(set(numbers))) == numbers else ()


def configured_string_assignments(config: Optional[Mapping[str, Any]]) -> dict:
    """Stringauswahl je Fläche, unabhängig von Modellbindung und Topologie-Revision."""
    if has_explicit_topology_config(config):
        values = (
            (surface_key(surface_id), parse_strings(value, 3 if group["coupling"] == "EXTERNAL_AC" else 4))
            for group in configured_generator_groups(config)
            if not group.get("invalid")
            for surface_id, value in group["surface_strings"].items()
        )
    else:
        cfg = {str(key).lower(): value for key, value in (config or {}).items()}
        values = ((roof, parse_strings(cfg.get(key))) for roof, key in STRING_CONFIG_KEYS.items())
    return {roof: list(strings) for roof, strings in values if strings}


def surface_key(surface_id):
    return "surface:" + surface_id


def _surface_label(group_name, surface):
    azimuth = _finite(surface.get("azimuth"))
    if azimuth is None:
        return _roof_label(group_name, surface["kwp"])
    directions = ("Süd", "Südwest", "West", "Nordwest", "Nord", "Nordost", "Ost", "Südost")
    # Genau auf der Sektorgrenze zählt die Richtung zum größeren Winkel.
    direction = directions[math.floor((azimuth + 22.5) / 45) % len(directions)]
    return _roof_label(group_name + " · " + direction, surface["kwp"])


def _roof_identity(coupling, surfaces):
    geometry = sorted((surface["surface_id"], surface["tilt"] or 0.0, surface["azimuth"] or 0.0, surface["kwp"])
                      for surface in surfaces)
    data = json.dumps([coupling, geometry], separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _roof_label(name: str, kwp: Optional[float]) -> str:
    if kwp is None or kwp <= 0.0:
        return name
    return name + " " + f"{kwp:.4f}".rstrip("0").rstrip(".").replace(".", ",") + " kWp"


def _read_json(path: str) -> Any:
    try:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_FILE_BYTES + 1)
    except OSError:
        return None
    if len(raw) > MAX_FILE_BYTES:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None


def _atomic_write_json(path: str, payload: Mapping[str, Any]) -> None:
    directory = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(prefix=".pv_snow_switch_end.", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, sort_keys=True)
            handle.write("\n")
        os.chmod(tmp, 0o664)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def switch_layout(config: Optional[Mapping[str, Any]], topology: Optional[Mapping[str, Any]],
                  kwp_by_roof: Optional[Mapping[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    """Eigene Schalter je zugeordneter Fläche und gemeinsame Schalter je Wechselrichter."""

    explicit = has_explicit_topology_config(config)
    assignments = configured_string_assignments(config)
    kwp_by_roof = dict(kwp_by_roof or {})
    layout: Dict[str, Dict[str, Any]] = {}
    topology = topology or {}
    modbus_external = str((config or {}).get("ext_inverter_type") or "none").strip().lower() != "none"
    has_external = modbus_external or topology.get("external_ac_source_configured") is True
    source_roofs = {SHARED_E3DC: [], SHARED_EXTERNAL: []}
    has_open_coupling = False
    roof_labels = {}
    for item in topology.get("resources", []) or []:
        if not isinstance(item, Mapping):
            continue
        group = str(item.get("resource_key") or "").strip()
        if not group:
            continue
        coupling = item.get("coupling")
        has_open_coupling |= coupling not in ("E3DC_DC", "EXTERNAL_AC")
        source = SHARED_EXTERNAL if coupling == "EXTERNAL_AC" else SHARED_E3DC
        source_name = "Zusatzwechselrichter" if source == SHARED_EXTERNAL else "E3DC"
        surfaces = item.get("surfaces") or []
        leaves = [(surface_key(surface["surface_id"]), surface) for surface in surfaces] if explicit else []
        for roof, surface in leaves or [(group, None)]:
            if roof in roof_labels:
                continue
            kwp_by_roof.setdefault(roof, surface["kwp"] if surface else item.get("kwp"))
            source_roofs[source].append(roof)
            group_name = item.get("inverter_group") or source_name
            roof_labels[roof] = _surface_label(group_name, surface) if surface else (
                _roof_label(group_name, _finite(kwp_by_roof[roof])) if explicit else roof
            )
            strings = assignments.get(roof)
            switch_id = (roof if explicit else roof.lower()) if strings else source
            entry = layout.setdefault(switch_id, {"roofs": [], "source": source, "strings": strings})
            if explicit:
                entry["label"] = roof_labels[roof] if strings else "Schnee auf dem " + source_name
                if strings:
                    entry["roof_identity"] = _roof_identity(coupling, [surface])
            entry["roofs"].append(roof)

    all_roofs = sorted(roof_labels)
    for switch_id, entry in layout.items():
        entry["roofs"] = sorted(entry["roofs"])
        if explicit:
            entry["roof_labels"] = [roof_labels[roof] for roof in entry["roofs"]]
        if switch_id == SHARED_E3DC and has_external and has_open_coupling:
            entry.update(measurement="total", reference_roofs=all_roofs)
        elif switch_id == SHARED_E3DC and has_open_coupling:
            entry.update(measurement=SHARED_E3DC, reference_roofs=all_roofs, open_coupling=True)
        elif switch_id in source_roofs:
            entry.update(measurement=entry["source"], reference_roofs=sorted(source_roofs[entry["source"]]))
        else:
            entry.update(measurement="strings", reference_roofs=entry["roofs"])
        if entry["measurement"] in ("total", SHARED_EXTERNAL):
            entry["modbus_external"] = modbus_external
        values = [_finite(kwp_by_roof.get(roof)) for roof in entry["reference_roofs"]]
        entry["kwp"] = (
            round(sum(values), 4)
            if values and all(value is not None and value > 0.0 for value in values)
            else None
        )
    return dict(sorted(layout.items()))


def load_switches(path: str = SWITCH_FILE) -> Dict[str, Dict[str, Any]]:
    data = _read_json(path)
    if not isinstance(data, dict) or data.get("schema") != SWITCH_SCHEMA:
        return {}
    switches = data.get("switches")
    if not isinstance(switches, dict):
        return {}
    return {str(key): dict(value) for key, value in switches.items() if isinstance(value, dict)}


def load_ends(path: str = END_FILE) -> Dict[str, Dict[str, Any]]:
    data = _read_json(path)
    if not isinstance(data, dict) or data.get("schema") != END_SCHEMA:
        return {}
    ends = data.get("ends")
    if not isinstance(ends, dict):
        return {}
    return {str(key): dict(value) for key, value in ends.items() if isinstance(value, dict)}


def switch_context(layout, switches, ends, now_s):
    """Behält offene Wünsche auch dann bedienbar, wenn ihre Fläche nicht mehr zugeordnet ist."""

    effective = dict(layout)
    wishes = {}
    for switch_id, wish in switches.items():
        definition = layout.get(switch_id)
        identity = definition.get("roof_identity") if definition is not None else None
        if definition is not None and (identity is None or identity == wish.get("roof_identity")):
            wishes[switch_id] = wish
        else:
            # Ohne passende aktuelle Fläche bleibt nur das Handende oder die Frist.
            on = _switched_on(wish, now_s)
            if (on is not None and now_s < on["expires_ts"]
                    and (ends.get(switch_id) or {}).get("activation_id") != on["activation_id"]):
                effective[switch_id] = {}
                wishes[switch_id] = wish
    return effective, wishes


def _switched_on(entry: Mapping[str, Any], now_s: float) -> Optional[Dict[str, Any]]:
    if not isinstance(entry, Mapping) or entry.get("state") != "on":
        return None
    start = _finite(entry.get("start_ts"))
    activation = entry.get("activation_id")
    if start is None or not isinstance(activation, str) or not activation.strip():
        return None
    if start > now_s + FUTURE_TOLERANCE_S:
        return None
    return {"start_ts": start, "activation_id": activation, "expires_ts": start + MAX_DURATION_S}


def published_state(layout: Mapping[str, Mapping[str, Any]], switches: Mapping[str, Mapping[str, Any]],
                    ends: Mapping[str, Mapping[str, Any]], now_s: float) -> Dict[str, Dict[str, Any]]:
    """Der eine Ort für den Zustand je Schalter: aktiv, beendet (mit Grund) oder aus.

    Der Prognosedienst rechnet ihn und veröffentlicht ihn in den Metadaten; die Oberfläche zeigt nur an.
    ``wish_state`` und ``activation_id`` nennen den Nutzerwunsch, den der Dienst dabei gesehen hat.
    """

    out: Dict[str, Dict[str, Any]] = {}
    for switch_id in layout:
        entry = switches.get(switch_id) or {}
        wish = entry.get("state") if entry.get("state") in ("on", "off") else None
        activation = entry.get("activation_id") if isinstance(entry.get("activation_id"), str) else None
        start = _finite(entry.get("start_ts"))
        row = {"wish_state": wish, "activation_id": activation, "active": False, "start_ts": start,
               "expires_ts": start + MAX_DURATION_S if start is not None else None,
               "end_ts": None, "end_reason": None}
        on = _switched_on(entry, now_s)
        end = ends.get(switch_id) or {}
        if on is not None and end.get("activation_id") == on["activation_id"]:
            row.update(end_ts=_finite(end.get("end_ts")), end_reason=end.get("reason"))
        elif on is not None and now_s >= on["expires_ts"]:
            row.update(end_ts=on["expires_ts"], end_reason=END_REASON_DURATION)
        elif on is not None:
            row["active"] = True
        elif wish == "off" and _finite(entry.get("off_ts")) is not None:
            row.update(end_ts=_finite(entry.get("off_ts")), end_reason="manual")
        row["end_text"] = END_REASON_TEXT.get(row["end_reason"])
        out[switch_id] = row
    return out


def active_switches(layout: Mapping[str, Mapping[str, Any]], switches: Mapping[str, Mapping[str, Any]],
                    ends: Mapping[str, Mapping[str, Any]], now_s: float) -> Dict[str, Dict[str, Any]]:
    """Eingeschaltet, nicht beendet und jünger als 72 Stunden (aus ``published_state``)."""

    return {
        switch_id: {"start_ts": row["start_ts"], "activation_id": row["activation_id"],
                    "expires_ts": row["expires_ts"],
                    "power_end": (switches[switch_id].get("end_policy") == END_POLICY
                                  and bool(layout[switch_id].get("measurement"))),
                    "roofs": list(layout[switch_id].get("roofs") or [])}
        for switch_id, row in published_state(layout, switches, ends, now_s).items()
        if row["active"]
    }


def apply_to_slot(slot_start_ms: Any, total_w: float, resource_w: Mapping[str, Any],
                  projection_status: str, active: Mapping[str, Mapping[str, Any]],
                  resource_keys: Iterable[str]):
    """Ersetzt die Prognose der verschneiten Dachflächen durch 0 (eine Stelle für alle Leser).

    Rückgabe: (Gesamtwert W, Beiträge je Fläche W, Kennzeichnung oder None).
    Ist der Anteil einer verschneiten Fläche nicht belegt, wird kein Anteil
    erfunden: Der Slot rechnet dann insgesamt mit 0.
    """

    start_ms = _finite(slot_start_ms)
    roofs: Dict[str, str] = {}
    for switch_id, state in sorted(active.items()):
        expires = _finite(state.get("expires_ts"))
        begin = _finite(state.get("start_ts"))
        # Nur Slots ab dem Einschalten bis zum spätesten Ende; vergangene Slots bleiben unverändert.
        if start_ms is None or expires is None or start_ms >= expires * 1000.0:
            continue
        if begin is not None and start_ms + SLOT_S * 1000.0 <= begin * 1000.0:
            continue
        for roof in state.get("roofs") or []:
            roofs[str(roof)] = switch_id
    if not roofs:
        return total_w, resource_w, None
    total = max(0.0, _finite(total_w) or 0.0)
    values = dict(resource_w or {})
    unswitched = {roof: _finite(values.get(roof)) for roof in sorted(roofs)}
    keys = [str(key) for key in resource_keys]
    if projection_status == "complete" and all(value is not None for value in unswitched.values()):
        new_values = dict(values)
        for roof in roofs:
            new_values[roof] = 0.0
        new_total = max(0.0, total - sum(max(0.0, value) for value in unswitched.values()))
        reason = "ROOFS_ZEROED"
    else:
        new_values = {key: 0.0 for key in values}
        new_total = 0.0
        reason = "ALL_ROOFS_ZEROED" if keys and set(keys) <= set(roofs) else "ROOF_SHARE_UNKNOWN_SLOT_ZERO"
    info = {
        **({"pv_snow_roof_share_unknown": True} if reason == "ROOF_SHARE_UNKNOWN_SLOT_ZERO" else {}),
        SLOT_ACTIVE_KEY: True,
        "pv_snow_switches": sorted(set(roofs.values())),
        "pv_snow_roofs": sorted(roofs),
        "pv_snow_reason": reason,
        "pv_snow_unswitched_kwh": round(total / 1000.0, 4),
        "pv_snow_unswitched_roof_w": {
            roof: (round(max(0.0, value), 3) if value is not None else None)
            for roof, value in unswitched.items()
        },
    }
    return new_total, new_values, info


def status_block(layout: Mapping[str, Any], active: Mapping[str, Any],
                 state: Optional[Mapping[str, Any]] = None, *, assignments=None) -> Dict[str, Any]:
    """Öffentliche Zusammenfassung für die Metadaten der Prognose (ohne Messwerte); die Anzeige liest nur sie."""

    return {
        "schema": STATUS_SCHEMA,
        **({"assignments": assignments} if assignments is not None else {}),
        "layout": {key: dict(value) for key, value in layout.items()},
        "state": {key: dict(value) for key, value in (state or {}).items()},
        "active": {
            key: {
                "activation_id": value.get("activation_id"),
                "start_ts": value.get("start_ts"),
                "expires_ts": value.get("expires_ts"),
                "roofs": list(value.get("roofs") or []),
            }
            for key, value in active.items()
        },
    }


def _power(value, stamp, now_s, max_age):
    watts, stamp = _finite(value), _finite(stamp)
    if watts is not None and watts >= 0.0 and stamp is not None and 0.0 <= now_s - stamp <= max_age:
        return stamp, watts
    return None


def _e3dc_string_measurement(live, strings, now_s):
    stamp = live.get("pvi_dc_observed_at_s")
    values = [_finite(live.get("dc%d_w" % (number - 1))) for number in strings]
    if values and all(value is not None and value >= 0.0 for value in values):
        return _power(sum(values), stamp, now_s, E3DC_MEASUREMENT_MAX_AGE_S)
    return None


def _external_measurement(live, now_s, *, strings=(), power_key="dc_w"):
    block = live.get("ext_inverter")
    if not isinstance(block, Mapping) or block.get("enabled") is not True or block.get("valid") is not True:
        return None
    stamp = block.get("sample_ts")
    limit = _finite(block.get("max_age_s"))
    limit = min(limit, EXTERNAL_MEASUREMENT_MAX_AGE_S) if limit is not None else EXTERNAL_MEASUREMENT_MAX_AGE_S
    if not strings:
        return _power(block.get(power_key), stamp, now_s, limit)
    total = 0.0
    entries = [item for item in (block.get("mppt") or []) if isinstance(item, Mapping)]
    for number in strings:
        matches = [item for item in entries if item.get("index") == number]
        value = _finite(matches[0].get("w")) if len(matches) == 1 else None
        if value is None or value < 0.0:
            return None
        total += value
    return _power(total, stamp, now_s, limit)


def _ems_external_measurement(live, now_s):
    if isinstance(live, Mapping) and live.get("Ext_PV_Power_Valid") is True:
        return _power(live.get("Ext_PV_Power"), live.get("Ext_PV_Power_Observed_At_S"),
                      now_s, E3DC_MEASUREMENT_MAX_AGE_S)
    return None


def measurement(definition: Mapping[str, Any], live: Any, now_s: float):
    """Liefert die Messzeit und Watt der zur Prognose passenden Quelle."""

    if not isinstance(live, Mapping):
        return None
    kind = definition.get("measurement")
    if kind == "strings":
        strings = definition["strings"]
        if definition["source"] == SHARED_EXTERNAL:
            return _external_measurement(live, now_s, strings=strings)
        return _e3dc_string_measurement(live, strings, now_s)
    own = None
    if live.get("E3DC_PV_Power_Valid") is True:
        own = _power(live.get("E3DC_PV_Power"), live.get("E3DC_PV_Power_Observed_At_S"),
                     now_s, E3DC_MEASUREMENT_MAX_AGE_S)
    if kind == SHARED_E3DC:
        return own
    if kind not in ("total", SHARED_EXTERNAL):
        return None

    extra = None
    if definition.get("modbus_external"):
        extra = _external_measurement(live, now_s, power_key="ac_w" if kind == "total" else "dc_w")
    if extra is None and (kind == "total" or not definition.get("modbus_external")):
        extra = _ems_external_measurement(live, now_s)
    if kind == SHARED_EXTERNAL:
        return extra
    if own is not None and extra is not None and own[0] // SLOT_S == extra[0] // SLOT_S:
        return min(own[0], extra[0]), own[1] + extra[1]
    return None


def scoped_forecast(resource_w, surface_groups, surface_shares):
    """Skaliert Flächenanteile mit dem bestehenden Gruppenwert der jeweiligen Stufe."""
    scoped = {}
    for group, value in resource_w.items():
        surfaces = surface_groups.get(group)
        if not surfaces:
            scoped[group] = value
        elif len(surfaces) == 1:
            scoped[next(iter(surfaces))] = value
        elif value == 0.0:
            scoped.update(dict.fromkeys(surfaces, 0.0))
        elif value is None:
            continue
        elif group in surface_shares:
            scoped.update({roof: value * share for roof, share in surface_shares[group].items()})
    return scoped


def end_forecasts(layout, switch_ids, projection, resource_keys, projection_reason,
                  surface_groups=None, surface_shares=None):
    """Leistungsreferenzen aus derselben Viertelstunde ohne Schneeschalter."""

    resource_w = {}
    if projection_reason != "RESOURCE_PROJECTION_TOTAL_MISMATCH":
        resource_w = {item["resource_key"]: item["forecast_w"] for item in projection["resources"]}
        resource_w = scoped_forecast(resource_w, surface_groups or {}, surface_shares or {})
    forecasts = {}
    for switch_id in switch_ids:
        roofs = layout[switch_id]["reference_roofs"]
        if set(roofs) == set(resource_keys):
            forecasts[switch_id] = _finite(projection["total_pv_w"])
            continue
        values = [_finite(resource_w.get(roof)) for roof in roofs]
        watts = sum(values) if values and all(value is not None for value in values) else None
        forecasts[switch_id] = round(watts, 3) if surface_groups and watts is not None else watts
    return forecasts


def _credit_sample(row, until):
    if row["sample"] is not None:
        stamp, watts = row["sample"]
        # Jeder Messwert trägt höchstens einen Diensttakt bei. Intervalle überlappen sich nicht.
        begin = max(stamp, row["covered_until"])
        end = min(until, row["slot"] + SLOT_S, stamp + SAMPLE_SUPPORT_S)
        seconds = max(0.0, end - begin)
        row["covered_s"] += seconds
        row["watt_seconds"] += watts * seconds
        row["covered_until"] = max(begin, end)
        row["sample"] = None


class SnowEndMonitor:
    """Prüft jede abgeschlossene Prognose-Viertelstunde für sich."""

    def __init__(self):
        self.progress: Dict[str, Dict[str, Any]] = {}
        # Zustand, für den schon eine Neuberechnung angefordert wurde (keine Wiederholschleife).
        self.requested = None

    def evaluate(self, *, layout, active, forecast_slots, live, now_s) -> list:
        current_slot = math.floor(now_s / SLOT_S) * SLOT_S
        forecasts = {
            start: slot.get("pv_snow_end_forecast_w")
            for slot in forecast_slots if isinstance(slot, Mapping)
            if (start := _finite(slot.get("start_timestamp"))) is not None
            and _finite(slot.get("end_timestamp")) == start + SLOT_S * 1000
        }
        ends = []
        for switch_id in self.progress.keys() - active.keys():
            del self.progress[switch_id]
        for switch_id, state in sorted(active.items()):
            definition = layout[switch_id]
            if not state["power_end"]:
                self.progress.pop(switch_id, None)
                continue
            row = self.progress.get(switch_id)
            if definition.get("open_coupling"):
                total_definition = dict(definition, measurement="total")
                extra = _ems_external_measurement(live, now_s)
                # Erst gemessene Erzeugung belegt hier einen Zusatzwechselrichter.
                # Für dieselbe Aktivierung bleibt die belegte Bezugsart auch bei Messlücken gültig.
                if ((extra is not None and extra[0] >= state["start_ts"] and extra[1] > 0.0)
                        or (row is not None and row["identity"] == (state["activation_id"], total_definition))):
                    definition = total_definition
            identity = (state["activation_id"], definition)
            if row is None or row["identity"] != identity or now_s < row["checked_at"]:
                row = {"identity": identity, "slot": current_slot, "sample": None, "last_stamp": None,
                       "covered_s": 0.0, "watt_seconds": 0.0, "covered_until": current_slot,
                       "checked_at": now_s, "result": None}
                self.progress[switch_id] = row
            row["checked_at"] = now_s
            if row["result"] is not None:
                ends.append(row["result"])  # Wiederholen, falls die Ende-Datei nicht geschrieben werden konnte.
                continue

            sample = measurement(definition, live, now_s)
            if sample is None or sample[0] < state["start_ts"]:
                _credit_sample(row, now_s)
                sample = None
            elif row["last_stamp"] is not None and sample[0] <= row["last_stamp"]:
                sample = None  # Dieselbe Probe deckt keine weitere Zeit ab.
            else:
                stamp = sample[0]
                _credit_sample(row, stamp)
                row["last_stamp"] = stamp
                if row["slot"] <= stamp < row["slot"] + SLOT_S:
                    row["sample"] = sample

            if row["slot"] < current_slot:
                _credit_sample(row, row["slot"] + SLOT_S)
                slot_forecasts = forecasts.get(row["slot"] * 1000)
                expected = _finite(slot_forecasts.get(switch_id)) if isinstance(slot_forecasts, Mapping) else None
                kwp = _finite(definition.get("kwp"))
                covered = row["covered_s"]
                # Bei ausreichend Licht und Messabdeckung genügt eine Viertelstunde über der halben Prognose.
                if (covered >= MIN_COVERAGE_S and kwp is not None and kwp > 0.0 and expected is not None
                        and expected >= max(LIGHT_MIN_W, LIGHT_MIN_SHARE * kwp * 1000.0)):
                    mean = row["watt_seconds"] / covered
                    if mean >= END_RATIO * expected:
                        row["result"] = (switch_id, state["activation_id"], END_REASON_POWER, mean, expected)
                        ends.append(row["result"])
                row.update(slot=current_slot, covered_s=0.0, watt_seconds=0.0, covered_until=current_slot,
                           sample=sample if sample is not None and sample[0] >= current_slot else None)
        return ends


def record_end(switch_id: str, activation_id: str, reason: str, now_s: float, path: str = END_FILE) -> None:
    ends = load_ends(path)
    ends[str(switch_id)] = {"activation_id": activation_id, "end_ts": int(now_s), "reason": reason}
    _atomic_write_json(path, {"schema": END_SCHEMA, "ends": ends})


def active_signature(active: Mapping[str, Mapping[str, Any]]) -> list:
    return sorted("%s:%s" % (key, value.get("activation_id")) for key, value in active.items())


def state_signature(state: Mapping[str, Mapping[str, Any]]) -> list:
    """Was die Anzeige zeigt und die Prognose bestimmt: Wunsch, Einschaltung, aktiv, Ende."""
    return sorted(json.dumps([key, value.get("wish_state"), value.get("activation_id"), value.get("active"),
                              value.get("end_ts"), value.get("end_reason")], sort_keys=True)
                  for key, value in state.items())


def _record_end_logged(switch_id, activation_id, reason, now_s, end_path, label, detail=""):
    try:
        record_end(switch_id, activation_id, reason, now_s, end_path)
    except OSError as exc:
        logger.warning("Ende des Schneeschalters %s konnte nicht gespeichert werden: %s", label, exc)
        return False
    logger.info("Schneeschalter %s beendet: %s%s.", label, END_REASON_TEXT[reason], detail)
    return True


def _published_manual_ends(switches, forecast_path, now_s):
    """Gespeicherte Handenden für Schalter, die noch in der laufenden Prognose wirken."""
    off = {key: wish for key, wish in switches.items() if wish.get("state") == "off"}
    if not off:
        return []
    slots = read_json_file(forecast_path)
    if not isinstance(slots, list):
        return []
    pending = set()
    for slot in slots:
        if not isinstance(slot, Mapping) or (_finite(slot.get("end_timestamp")) or 0.0) <= now_s * 1000:
            continue
        ids = slot.get("pv_snow_switches")
        if isinstance(ids, list):
            pending.update(key for key in ids if isinstance(key, str) and key in off)
    return [(key, off[key].get("activation_id"), off[key].get("off_ts")) for key in sorted(pending)]


def service_check(monitor: SnowEndMonitor, now_s: float, *, meta_path: str, forecast_path: str,
                  live_path: str, switch_path: str = SWITCH_FILE, end_path: str = END_FILE,
                  config_path: Optional[str] = None) -> bool:
    """Ein Prüfschritt im Dienst-Takt. True, wenn die Prognose neu gerechnet werden muss.

    Neu gerechnet wird bei geändertem Zustand, geänderter Fläche oder Stringzuordnung, je Änderung höchstens einmal;
    schlägt die Neuberechnung fehl, folgt kein minütlicher Neuversuch.
    """

    meta = read_json_file(meta_path)
    status = meta.get("pv_snow_switches") if isinstance(meta, dict) else None
    switches = load_switches(switch_path)
    if not isinstance(status, dict) or status.get("schema") != STATUS_SCHEMA:
        manual = _published_manual_ends(switches, forecast_path, now_s)
        wanted = ("manual", manual)
        if not manual or monitor.requested == wanted:
            return False
        monitor.requested = wanted
        return True
    layout = status.get("layout") if isinstance(status.get("layout"), dict) else {}
    published = status.get("active") if isinstance(status.get("active"), dict) else {}
    published_view = status.get("state") if isinstance(status.get("state"), dict) else {}
    ends = load_ends(end_path)
    configured = read_json_file(config_path) if config_path else None
    assignments = configured_string_assignments(configured) if isinstance(configured, dict) else None
    if assignments is not None and "assignments" in status:
        identities = {
            surface_key(surface["surface_id"]): _roof_identity(group["coupling"], [surface])
            for group in configured_generator_groups(configured)
            if not group["invalid"]
            for surface in group["surfaces"]
            if surface_key(surface["surface_id"]) in assignments
        } if has_explicit_topology_config(configured) else {}
        published_identities = {definition["roofs"][0]: definition["roof_identity"]
                                for definition in layout.values() if definition.get("roof_identity")}
        if assignments != status["assignments"] or identities != published_identities:
            wanted = ("assignments", assignments, identities, switches)
            if monitor.requested == wanted:
                return False
            monitor.requested = wanted
            return True
    layout, switches = switch_context(layout, switches, ends, now_s)
    active = active_switches(layout, switches, ends, now_s)
    for switch_id, state in sorted(published.items()):
        if switch_id in active and active[switch_id].get("activation_id") == state.get("activation_id"):
            continue
        end = ends.get(switch_id) or {}
        if end.get("activation_id") == state.get("activation_id"):
            continue
        expires = _finite(state.get("expires_ts"))
        if expires is not None and now_s >= expires:
            _record_end_logged(switch_id, str(state.get("activation_id")), END_REASON_DURATION, now_s, end_path,
                               layout.get(switch_id, {}).get("label", switch_id))
    if active:
        forecast = read_json_file(forecast_path)
        live = read_json_file(live_path)
        for switch_id, activation_id, reason, measured, expected in monitor.evaluate(
                layout=layout, active=active, forecast_slots=forecast if isinstance(forecast, list) else [],
                live=live, now_s=now_s):
            detail = " (%.0f W bei %.0f W Prognose ohne Schalter, Viertelstundenmittel)" % (measured, expected)
            _record_end_logged(switch_id, activation_id, reason, now_s, end_path,
                               layout[switch_id].get("label", switch_id), detail)
    else:
        monitor.progress.clear()
    now_state = published_state(layout, switches, load_ends(end_path), now_s)
    wanted = state_signature(now_state)
    if wanted == state_signature(published_view):
        monitor.requested = None
        return False
    if monitor.requested == wanted:
        return False
    monitor.requested = wanted
    for switch_id, row in sorted(now_state.items()):
        before = published_view.get(switch_id) or {}
        if row.get("end_reason") == "manual" and before.get("end_reason") != "manual":
            logger.info("Schneeschalter %s beendet: %s.", layout[switch_id].get("label", switch_id),
                        END_REASON_TEXT["manual"])
    return True


def read_json_file(path: str) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None
