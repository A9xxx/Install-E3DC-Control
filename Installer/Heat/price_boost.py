#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reine Konfigurationsverträge für den Wärmepumpen-Preis-Boost.

Dieses Modul plant keine Wärme und sendet keine Aktorbefehle. Es begrenzt nur,
wann ein anderweitig fachlich freigegebener Preis-Boost zulässig ist und welche
getrennten Wärmeanforderungen ein geeigneter Treiber erhalten darf.
"""

from __future__ import annotations

import math
import re


VALID_SCOPES = frozenset({"heating", "dhw", "both"})
_WINDOW_PATTERN = re.compile(
    r"^\s*([01]?\d|2[0-3]):([0-5]\d)\s*-\s*"
    r"((?:[01]?\d|2[0-3]):[0-5]\d|24:00)\s*$"
)


def normalize_scope(value):
    raw = str(value).strip().lower()
    aliases = {
        "heat": "heating",
        "heizen": "heating",
        "heizung": "heating",
        "warmwasser": "dhw",
        "ww": "dhw",
        "beide": "both",
    }
    normalized = aliases.get(raw, raw)
    return normalized if normalized in VALID_SCOPES else None


def parse_allowed_windows(value):
    """Parst lokale Uhrzeitfenster; leere Eingabe bedeutet ganztägig.

    Über-Mitternacht-Fenster wie ``22:00-06:00`` sind zulässig. Ungültige
    nichtleere Einträge werden separat zurückgegeben und öffnen kein Fenster.
    """
    raw = str(value or "").strip()
    if not raw:
        return [], []
    tokens = [
        token.strip()
        for token in re.split(r"[\n,;]+", raw)
        if token.strip()
    ]
    windows = []
    invalid = []
    for token in tokens:
        match = _WINDOW_PATTERN.match(token)
        if not match:
            invalid.append(token)
            continue
        start_min = int(match.group(1)) * 60 + int(match.group(2))
        end_text = match.group(3)
        if end_text == "24:00":
            end_min = 24 * 60
        else:
            end_hour, end_minute = end_text.split(":", 1)
            end_min = int(end_hour) * 60 + int(end_minute)
        if start_min == end_min:
            invalid.append(token)
            continue
        windows.append((start_min, end_min))
    return windows, invalid


def boost_target_modes(scope, separate_targets, summer_mode):
    """Liefert HZ-/WW-Modi für einen bereits freigegebenen Preis-Boost."""
    if not separate_targets:
        return {"heating_mode": 1, "dhw_mode": 1, "scope": "both"}
    normalized = normalize_scope(scope)
    heating_mode = int(normalized in {"heating", "both"} and not bool(summer_mode))
    dhw_mode = int(normalized in {"dhw", "both"})
    return {
        "heating_mode": heating_mode,
        "dhw_mode": dhw_mode,
        "scope": normalized,
    }


def boost_outdoor_temperature(value):
    """Gültiger Mitteltemperaturwert ohne Ersatz durch Momentantemperatur."""
    if value is None or isinstance(value, bool):
        return None
    try:
        value = float(value)
        return value if math.isfinite(value) and -60 <= value <= 60 else None
    except (ValueError, TypeError):
        return None


def heating_boost_allowed(config, outside, *, running=False):
    """Mittlere Außentemperatur: Start unter Grenze, Rücknahme 1 K darüber.

    Das Band verhindert Flattern der zusätzlichen HZ-Anforderung; bestehender
    Kanal- und Verdichterschutz bleibt wirksam. WW benötigt diesen Wert nicht.
    """
    def finite(value):
        if value is None or isinstance(value, bool):
            return None
        try:
            value = float(value)
            return value if math.isfinite(value) else None
        except (ValueError, TypeError):
            return None
    temperature = boost_outdoor_temperature(outside)
    if temperature is None:
        return False
    raw = config.get('heat_grid_boost_max_outdoor_c', 10)
    if raw == '':
        return True
    limit = finite(raw)
    return limit is not None and temperature < limit + (1.0 if running else 0.0)
