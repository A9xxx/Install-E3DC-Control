# -*- coding: utf-8 -*-
"""Forecast-based market economics contracts.

This module is deliberately side-effect free. It turns the prepared storage
timeline into a machine-readable owner contract, but the Storage Manager remains
the only component that may translate a contract into an RSCP command.
"""

import math
import time

try:
    from .data_models import LIVE_SAMPLE_MAX_AGE_S, PLAN_STALE_GRACE_MS
except ImportError:
    from data_models import LIVE_SAMPLE_MAX_AGE_S, PLAN_STALE_GRACE_MS
from datetime import datetime

try:
    from .tariff_schedule import supports_spot_market_prices, recurring_tariff_stages, configured_billing_price_for_timestamp
except ImportError:  # pragma: no cover - direkter Skriptstart
    from tariff_schedule import supports_spot_market_prices, recurring_tariff_stages, configured_billing_price_for_timestamp


SLOT_MS = 15 * 60 * 1000
# PLAN_STALE_GRACE_MS (Karenz des Stale-Wächters) steht mit Begründung in data_models.
HORIZON_MS = 48 * 60 * 60 * 1000
OWNER_CONTRACT_VERSION = 1
SUPPORTED_TARIFFS = {"tibber", "awattar", "dynamic", "epex", "octopus_heat", "special", "spezial", "special_tariff"}
BILLING_PRICE_REQUIRED_TARIFFS = {"octopus_heat", "special", "spezial", "special_tariff"}
DEFAULT_ROUNDTRIP_EFFICIENCY_PCT = 85.0
DEFAULT_DEGRADATION_CT_PER_KWH = 4.0
DEFAULT_MIN_MARGIN_PCT = 10.0
DEFAULT_PROFIT_HOLD_CT_PER_KWH = 0.5
DEFAULT_MARGIN_HOLD_PCT = 5.0
DEFAULT_LATE_FILL_BUFFER_PCT = 3.0
# Ein Replan-Slot (15 min) Sicherheit vor dem Fensterende (vorher 10).
DEFAULT_LATE_FILL_SAFETY_MIN = 15.0
DEFAULT_GRID_CHARGE_MIN_JOB_WH = 0.0
DEFAULT_GRID_CHARGE_MIN_JOB_PCT = 5.0
DEFAULT_AUTARKY_LOW_SOC_PCT = 20.0
DEFAULT_AUTARKY_HORIZON_BUFFER_WH = 500.0
CONSUMER_RELEASE_ACTIONS = {"grid_charge", "negative_price_absorb"}
# Ladeprofil für preisbasiertes Speicher-Netzladen. Das Profil setzt Marge,
# Sicherheitskorrektur und Mindestspread; Komfort ersetzt Defizitprüfung und Autarkie-Invariante durch ein
# Preislimit (market_price_limit_ct, leer = Mittelpreis des gebundenen Tarifhorizonts) und das Zeitziel bis zum
# Fensterende. Harte Schranken (Notstromreserve, Hausanschluss, Zieldeckel, fehlende Daten) gelten in jedem Profil.
MARKET_CHARGE_PROFILES = ("economic", "balanced", "comfort", "custom")
MARKET_CHARGE_PROFILE_PRESETS = {
    "economic": {"min_margin_pct": 10.0, "safety_ct": 0.0, "profit_hold_ct": None},
    "balanced": {"min_margin_pct": 0.0, "safety_ct": 0.0, "profit_hold_ct": 0.0},
    "comfort": {"min_margin_pct": 0.0, "safety_ct": 0.0, "profit_hold_ct": 0.0},
}
MARKET_CHARGE_PROFILE_LOCKED_FIELDS = ("market_min_margin_pct", "market_safety_correction_ct_per_kwh")
DEFAULT_COMFORT_MAX_SOC_PCT = 80.0
MARKET_PROFILE_MARGIN_EPS_PCT = 0.05
MARKET_PROFILE_SAFETY_EPS_CT = 0.005


def safe_float(value, default=0.0):
    try:
        if value is None or str(value).strip() == "":
            return float(default)
        return float(str(value).replace(",", "."))
    except Exception:
        return float(default)


def cfg_bool(value, default=False):
    if value is None:
        return bool(default)
    if isinstance(value, bool):
        return value
    raw = str(value).strip().lower()
    if raw == "":
        return bool(default)
    return raw in ("1", "true", "yes", "on", "ja", "ein")


def _clamp(value, low, high):
    return max(low, min(high, value))


# Vorläufige Faktoren: nach Messung Maintainer-Anlage ersetzen.
# Gemeinsame Definition für Lernen, Dienst und Planung; kein Eingabefeld.
MARKET_CHARGE_BANDS = ((0.0, 90.0, 0.73), (90.0, 95.0, 0.58),
                       (95.0, 97.0, 0.33), (97.0, 100.0, 0.33))
MARKET_CHARGE_MAX_AGE_S = 7 * 86400.0
MARKET_CHARGE_BUFFER_S = 1800.0
MARKET_CHARGE_INITIAL_SHARE = 1.0 / 3.0
# Liegen die Abrechnungspreise der Viertelstunden, die der Auftrag belegen kann, um mehr als diesen Preis auseinander,
# lädt der Auftrag als ein Block in der billigsten Lage statt mit Polster am Anfang und Rest am Ende.
MARKET_CHARGE_PRICE_TOLERANCE_CT = 0.5
MARKET_CHARGE_RAMP_S = 600.0
MARKET_CHARGE_CHANGE_W = 300
MARKET_CHARGE_MODE_DWELL_S = 120.0
MARKET_CHARGE_MODE_BAND_W = 300


def market_charge_profile(source, now_s):
    """Frische Bandwerte lesen; einzelne ungültige Bänder auf Startwert setzen."""
    source = source if isinstance(source, dict) else {}
    result = {}
    for index, (_low, _high, initial) in enumerate(MARKET_CHARGE_BANDS):
        row = source.get(str(index), {})
        row = row if isinstance(row, dict) else {}
        factor = safe_float(row.get("factor"), float("nan"))
        ts = safe_float(row.get("ts"), 0.0)
        fresh = (math.isfinite(factor) and 0.1 <= factor <= 1.0
                 and ts > 0 and -5 <= now_s - ts <= MARKET_CHARGE_MAX_AGE_S)
        samples = safe_float(row.get("samples"), 0.0)
        samples = max(0, int(samples)) if math.isfinite(samples) else 0
        result[str(index)] = {"factor": factor if fresh else initial,
                              "ts": ts if fresh else 0.0,
                              "samples": samples if fresh else 0}
    return result


def market_charge_duration_s(capacity_wh, soc, target, rate_w, device_w, profile):
    """Ladezeit als Summe Energie je SoC-Band / prognostizierte Ladeleistung."""
    if rate_w <= 0 or device_w <= 0:
        return float("inf")
    duration = 0.0
    for index, (low, high, initial) in enumerate(MARKET_CHARGE_BANDS):
        energy = max(0.0, min(target, high) - max(soc, low)) * capacity_wh / 100.0
        power = min(rate_w, device_w * profile.get(str(index), {}).get("factor", initial))
        duration += energy / max(1.0, power) * 3600.0
    return duration


def market_charge_price_start(prices, now_ms, latest_ms, duration_s):
    """Beginn des billigsten zusammenhängenden Blocks; None bei gleichem Preis.

    prices: (Beginn, Ende, ct/kWh) der lückenlos bekannten Fensterslots. Gleicher Preis: Die Abrechnungspreise der
    Viertelstunden, die der Auftrag von jetzt bis zum spätesten Start plus Blockdauer belegen kann (die laufende
    Viertelstunde eingeschlossen), liegen höchstens um die Toleranz auseinander. Kosten zwei Lagen gleich viel, gilt die
    früheste.
    """
    if not prices or not math.isfinite(duration_s) or duration_s <= 0 or latest_ms < now_ms:
        return None
    rows = sorted((int(a), int(b), float(c)) for a, b, c in prices if b > a and math.isfinite(float(c)))
    length = int(duration_s * 1000)
    reach = [c for a, b, c in rows if b > now_ms and a < latest_ms + length]
    if not reach or max(reach) - min(reach) <= MARKET_CHARGE_PRICE_TOLERANCE_CT + 1e-9:
        return None
    starts = {int(now_ms), int(latest_ms)}
    for a, b, _c in rows:
        for start in (a, b - length):
            if now_ms < start < latest_ms:
                starts.add(int(start))
    costs = []
    for start in sorted(starts):
        end, edge, total = start + length, start, 0.0
        for a, b, c in rows:
            if b <= edge:
                continue
            if a > edge or edge >= end:
                break
            stop = min(b, end)
            total += (stop - edge) * c
            edge = stop
        if edge >= end:
            costs.append((total / length, start))
    if not costs:
        return None
    best = min(cost for cost, _start in costs)
    return min(start for cost, start in costs if cost <= best + 1e-9)


def market_charge_deliverable_wh(capacity_wh, soc, target, seconds, limit_w, device_w, profile):
    """Tatsächlich lieferbare Energie mit demselben Bandmodell wie die Dauer."""
    delivered = 0.0
    for index, (low, high, initial) in enumerate(MARKET_CHARGE_BANDS):
        energy = max(0.0, min(target, high) - max(soc, low)) * capacity_wh / 100.0
        power = min(limit_w, device_w * profile.get(str(index), {}).get("factor", initial))
        take = min(energy, max(0.0, seconds) * max(0.0, power) / 3600.0)
        delivered += take
        seconds -= take / max(1.0, power) * 3600.0
    return delivered


def market_grid_charge_room_w(cfg, live, now_s=None):
    """Liefert den gemeinsamen Netzladerahmen nach der höchsten Grundlastphase."""
    return market_grid_charge_room_result(cfg, live, now_s=now_s)[0]


def market_grid_charge_room_result(cfg, live, now_s=None):
    """Gemeinsamer Netzladerahmen mit dem Grund einer ungültigen Eingangsprobe.

    Der E3DC-Leistungsmesser enthält die Verbraucher bereits. Die gemessenen
    geregelten Fahrzeuge werden einmal gelöst, ebenso die eigene Akkuleistung: nur bei gültiger PVI-Phasenzahl 1 einphasig,
    andernfalls wie bisher gleichmäßig auf drei Phasen.
    """
    amps = safe_float(cfg.get("grid_max_amps"), 0.0)
    if not math.isfinite(amps) or amps <= 0:
        return 0, "Netzladen wartet: Hausabsicherung nicht hinterlegt"
    invalid_reason = "Netzladen wartet: Keine Phasenwerte vom E3DC-Leistungsmesser"
    stamp = safe_float(live.get("_ts"), float("nan"))
    if (not math.isfinite(stamp) or stamp <= 0
            or not 0 <= (time.time() if now_s is None else now_s) - stamp <= LIVE_SAMPLE_MAX_AGE_S
            or live.get("live_stale") or live.get("RSCP_Sample_Valid") is False
            or live.get("grid_pm_available") is False
            or live.get("Grid_PM_Available") is False):
        return 0, invalid_reason
    phases = []
    for key in ("grid_p1", "grid_p2", "grid_p3", "Battery_Power"):
        raw = live.get(key)
        if raw is None or isinstance(raw, bool) or not str(raw).strip():
            return 0, invalid_reason
        value = safe_float(raw, float("nan"))
        if not math.isfinite(value):
            return 0, invalid_reason
        phases.append(value)
    if live.get("Battery_Power_Valid") is False:
        return 0, invalid_reason
    battery_w = phases.pop()
    reserve_amp = max(0.0, safe_float(cfg.get("grid_max_reserve_amp"), 2.0))
    phase_count = (1.0 if live.get("pvi_ac_max_phase_count_valid") is True
        and not isinstance(live.get("pvi_ac_max_phase_count"), bool)
        and live.get("pvi_ac_max_phase_count") == 1 else 3.0)
    # Nur frische, gemessene und selbst geregelte Fahrzeuge werden gelöst.
    # Unbekannte Verbraucher bleiben vollständig in der PM-Messung enthalten.
    vehicles = managed_vehicle_phase_w(live.get("managed_vehicle_phases"),
        time.time() if now_s is None else now_s)
    base = [watts - battery_w / phase_count - own
            for watts, own in zip(phases, vehicles)]
    highest_phase_w = max(0.0, max(base))
    return int(max(0.0, phase_count * (230.0 * (amps - reserve_amp) - highest_phase_w))), None


def managed_vehicle_phase_w(snapshot, now_s):
    """Gemessener Fahrzeuganteil; alte Erzeuger lassen alle Verbraucher im PM."""
    row = snapshot if isinstance(snapshot, dict) else {}
    stamp = row.get("ts")
    values = row.get("phase_w")
    if (type(stamp) not in (int, float) or not math.isfinite(stamp)
            or not 0 <= now_s - stamp <= LIVE_SAMPLE_MAX_AGE_S
            or not isinstance(values, (list, tuple)) or len(values) != 3
            or any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values)):
        return (0.0, 0.0, 0.0)
    return tuple(values)


def market_charge_schedule(capacity_wh, soc, target, limit_w, device_w, profile,
                           now_ms, window_start_ms, window_end_ms, target_ms,
                           previous=None, job_storage_wh=None, prices=None):
    """Ein Energieauftrag: festes erstes Drittel, Halten, gelatchter Hauptblock.

    Der SoC-Zuwachs belegt die im Akku angekommene Energie einschließlich PV.
    Ein kleinerer Restbedarf verändert den einmal gebundenen Puffer nicht.
    """
    old = previous if isinstance(previous, dict) else {}
    bound = (old.get("window_end_ts") == window_end_ms
             and old.get("window_start_ts") == window_start_ms
             and old.get("phase") in ("buffer", "wait", "main")
             and all(math.isfinite(safe_float(old.get(k), float("nan")))
                     for k in ("buffer_wh", "initial_soc", "bound_ts"))
             and isinstance(old.get("initial_soc"), (int, float))
             and isinstance(old.get("buffer_wh"), (int, float))
             and isinstance(old.get("bound_ts"), (int, float))
             and 0 <= old.get("initial_soc", -1) <= 100
             and 0 <= old.get("buffer_wh", -1) <= capacity_wh
             and 0 < old.get("bound_ts", 0) <= now_ms)
    remaining_wh = max(0.0, target - soc) * capacity_wh / 100.0
    initial_wh = remaining_wh if job_storage_wh is None else max(0.0, min(remaining_wh, job_storage_wh))
    initial_soc = old["initial_soc"] if bound else soc
    arrived_wh = max(0.0, soc - initial_soc) * capacity_wh / 100.0
    rate = max(0.0, min(limit_w, device_w))
    duration = market_charge_duration_s(capacity_wh, soc, target, rate, device_w, profile)
    latest = max(window_start_ms, int(target_ms - (duration + MARKET_CHARGE_RAMP_S) * 1000)) if math.isfinite(duration) else window_start_ms
    # Lage einmal je Auftrag: billigster Block bei Preisunterschied, sonst Polster und Rest zum spätesten Start.
    preferred = old.get("preferred_start_ts") if bound else market_charge_price_start(prices, now_ms, latest, duration)
    preferred = int(preferred) if isinstance(preferred, (int, float)) and math.isfinite(preferred) else None
    buffer_wh = old["buffer_wh"] if bound else (0.0 if preferred is not None else initial_wh * MARKET_CHARGE_INITIAL_SHARE)
    latest = latest if preferred is None else min(latest, max(window_start_ms, preferred))
    # Nach Beginn bleibt der Hauptblock aktiv, auch wenn PV den Start verschöbe.
    phase = ("main" if (bound and old["phase"] == "main") or now_ms >= latest else
             "buffer" if (not bound or old["phase"] == "buffer") and arrived_wh + 0.001 < buffer_wh else "wait")
    return dict(window_start_ts=window_start_ms, window_end_ts=window_end_ms,
        target_ts=target_ms, bound_ts=old["bound_ts"] if bound else now_ms,
        initial_soc=initial_soc, buffer_wh=buffer_wh, buffer_arrived_wh=arrived_wh,
        buffer_remaining_wh=max(0.0, min(remaining_wh, buffer_wh-arrived_wh)),
        remaining_wh=remaining_wh, latest_start_ts=latest, preferred_start_ts=preferred, phase=phase,
        calculation_power_w=rate, charge_duration_s=duration if math.isfinite(duration) else None)


# Ein Katalog für Planung und Darstellung. Herkunft bleibt Diagnose.
MARKET_PHASE_CATALOG = {
    "buffer": {"action": "grid_charge", "display": "grid_charge", "label": "Nachladen bei günstigem Preis"},
    "wait": {"action": "hold_economic", "display": "hold_economic", "label": "Speicher halten bis zum Nachladen"},
    "main": {"action": "grid_charge", "display": "grid_charge", "label": "Nachladen bei günstigem Preis"},
    "hold": {"action": "hold_economic", "display": "hold_economic", "label": "Speicher halten für teurere Stunden"},
    "baseline": {"action": "none", "display": None, "label": ""},
}


def market_charge_projection(job, rows, *, soc=None, start_ms=None, charge_cap_w=None):
    """Projiziert denselben D-Automaten mit prognostizierten Eingängen.

    Die Zeilen enthalten Zeitgrenzen und PV-Überschuss am Speicher. Die
    Lieferung ist speicherseitig; ihre Lieferzeit gilt auch für Ersatzquellen.
    Das prognostizierte Konto wird ausschließlich in dieser Rechnung geführt.
    """
    capacity = job["capacity_wh"]
    device = job["device_charge_power_w"]
    profile = job["charge_forecast"]
    previous = dict(job["charge_control"])
    soc = previous["initial_soc"] + previous["buffer_arrived_wh"] / capacity * 100 if soc is None else soc
    begin = previous["bound_ts"] if start_ms is None else start_ms
    end = job["window_end_ts"]
    target = job["target_end_soc_pct"]
    maximum = device if charge_cap_w is None else charge_cap_w
    rate = min(job["planned_charge_w"], previous["calculation_power_w"], maximum)
    segments = []
    for row in rows:
        left = max(begin, int(row["start_ts_ms"]))
        right = min(end, int(row["end_ts_ms"]))
        pv = min(maximum, max(0.0, row["base_power_w"]))
        while left < right:
            control = market_charge_schedule(capacity, soc, target, rate, device, profile,
                left, previous["window_start_ts"], end, job["target_ts"], previous,
                job_storage_wh=job["job_grid_wh"] * job["charge_efficiency"])
            phase = control["phase"]
            stop = min(right, left + 30000)
            if phase == "wait" and left < control["latest_start_ts"] < stop:
                stop = control["latest_start_ts"]
            requested = rate if phase != "wait" and rate >= 300 else 0.0
            # Ein Puffer endet an seiner Energiegrenze, auch innerhalb eines Takts.
            ceiling = min(target, soc + control["buffer_remaining_wh"] / capacity * 100) if phase == "buffer" else target
            duration = market_charge_duration_s(capacity, soc, ceiling,
                max(requested, pv), device, profile)
            if pv > 0:
                duration = min(duration, max(0.0, ceiling-soc) * capacity / 100 / pv * 3600)
            if phase == "buffer" and math.isfinite(duration) and duration > 0:
                stop = min(stop, left + max(1, int(math.ceil(duration * 1000))))
            hours = (stop - left) / 3600000.0
            charge = market_charge_deliverable_wh(capacity, soc, ceiling,
                hours * 3600, requested, device, profile)
            energy = min(capacity * (100-soc) / 100, max(pv * hours, charge))
            grid_wh = max(0.0, energy - pv * hours) / job["charge_efficiency"]
            item = dict(start_ts_ms=left, end_ts_ms=stop, phase=phase,
                storage_wh=energy, grid_wh=grid_wh,
                power_w=rate if phase != "wait" else 0.0)
            if (segments and segments[-1]["end_ts_ms"] == left
                    and segments[-1]["phase"] == phase
                    and segments[-1]["row_start_ts_ms"] == row["start_ts_ms"]):
                segments[-1]["end_ts_ms"] = stop
                segments[-1]["storage_wh"] += energy
                segments[-1]["grid_wh"] += grid_wh
            else:
                segments.append(dict(item, row_start_ts_ms=row["start_ts_ms"]))
            soc += energy / capacity * 100
            previous = control
            left = stop
    return segments


def market_charge_target_ts(window_start_ms, window_end_ms):
    span_s = max(0.0, (window_end_ms - window_start_ms) / 1000.0)
    return int(window_end_ms - min(MARKET_CHARGE_BUFFER_S, span_s / 2.0) * 1000.0)


def _format_t(ts):
    try:
        return datetime.fromtimestamp(float(ts) / 1000.0).strftime("%H:%M")
    except Exception:
        return ""


def _slot_ts(slot):
    return safe_float(slot.get("ts", slot.get("start_timestamp", 0.0)), 0.0)


def _slot_end_ts(slot):
    return safe_float(slot.get("end_timestamp"), _slot_ts(slot) + SLOT_MS)


def _market_ct(slot):
    return safe_float(slot.get("marketprice"), 0.0) / 10.0


def _billing_ct(slot, market_ct=None):
    if market_ct is None:
        market_ct = _market_ct(slot)
    billing = slot.get("billing_price_ct")
    if billing is None:
        billing = slot.get("billing_price")
    return safe_float(billing, market_ct)


def _has_explicit_billing_price(slot):
    for key in ("billing_price_ct", "billing_price"):
        value = slot.get(key)
        if value is not None and str(value).strip() != "":
            return True
    return False


def _duration_h(slot):
    return max(0.0, (_slot_end_ts(slot) - _slot_ts(slot)) / 3600000.0)


def _price_score(slot, min_billing_ct, max_billing_ct):
    span = max_billing_ct - min_billing_ct
    if span <= 0.001:
        return 50.0
    return _clamp(100.0 - (((_billing_ct(slot) - min_billing_ct) / span) * 100.0), 0.0, 100.0)


def _configured_float(config, primary_key, fallback_key, default):
    if isinstance(config, dict):
        primary = config.get(primary_key)
        if primary is not None and str(primary).strip() != "":
            return safe_float(primary, default)
        fallback = config.get(fallback_key)
        if fallback is not None and str(fallback).strip() != "":
            return safe_float(fallback, default)
    return float(default)


def _planned_load_w(slot):
    return max(0.0, safe_float(slot.get("planned_load_w"), 0.0))


def _configured_charge_power_w(config):
    physical = safe_float((config or {}).get("maximumladeleistung"), 0.0)
    market_cap = 0.0
    for key in ("market_battery_max_w", "cheap_grid_battery_max_w"):
        value = safe_float((config or {}).get(key), 0.0)
        if value >= 300.0:
            market_cap = value
            break
    # Eine Marktobergrenze darf die bekannte physische Grenze nicht anheben.
    if physical >= 300.0:
        return min(physical, market_cap) if market_cap >= 300.0 else physical
    return 0.0


def _finite_float(value, default=None):
    try:
        if value is None:
            return default
        text = str(value).strip().replace(",", ".")
        if not text or text.lower() in ("none", "null", "nan", "inf", "infinity"):
            return default
        result = float(text)
        if math.isfinite(result):
            return result
    except Exception:
        pass
    return default


def _target_curve_points(target_timeline):
    points = []
    for point in target_timeline or []:
        if not isinstance(point, dict):
            continue
        ts = _finite_float(point.get("ts", point.get("timestamp")), None)
        soc = _finite_float(point.get("soc", point.get("target_soc")), None)
        if ts is None or soc is None or ts <= 0:
            continue
        points.append({"ts": float(ts), "soc": _clamp(float(soc), 0.0, 100.0)})
    points.sort(key=lambda item: item["ts"])
    deduped = []
    for point in points:
        if deduped and abs(point["ts"] - deduped[-1]["ts"]) <= 1000.0:
            deduped[-1] = point
        else:
            deduped.append(point)
    return deduped


def _target_curve_floor_at(target_timeline, now_ms):
    points = _target_curve_points(target_timeline)
    if not points:
        return {}
    ts = float(now_ms)
    first = points[0]
    last = points[-1]
    if ts < first["ts"]:
        return {
            "active": True,
            "soc": round(first["soc"], 1),
            "source": "target_timeline_next",
            "points": len(points),
        }
    if ts > last["ts"] + SLOT_MS:
        return {
            "active": False,
            "soc": None,
            "source": "target_timeline_expired",
            "points": len(points),
        }
    previous = first
    for point in points[1:]:
        if ts <= point["ts"]:
            span = max(1.0, point["ts"] - previous["ts"])
            ratio = _clamp((ts - previous["ts"]) / span, 0.0, 1.0)
            soc = previous["soc"] + ((point["soc"] - previous["soc"]) * ratio)
            return {
                "active": True,
                "soc": round(_clamp(soc, 0.0, 100.0), 1),
                "source": "target_timeline",
                "points": len(points),
            }
        previous = point
    return {
        "active": True,
        "soc": round(last["soc"], 1),
        "source": "target_timeline_tail",
        "points": len(points),
    }


def _low_price_window(annotated, current_idx, slot_allowed=None, low_key="is_low"):
    # low_key 'is_comfort' im Komfort-Profil (Slots bis zum Preislimit).
    if current_idx < 0 or current_idx >= len(annotated):
        return {}
    current = annotated[current_idx]
    if slot_allowed is not None and not slot_allowed(current):
        return {}
    if not (current.get(low_key) or current.get("is_negative_billing")):
        return {}
    end_idx = current_idx
    while end_idx + 1 < len(annotated):
        slot = annotated[end_idx + 1]
        if slot_allowed is not None and not slot_allowed(slot):
            break
        if not (slot.get(low_key) or slot.get("is_negative_billing")):
            break
        if current.get("tariff_revision") and abs(slot["billing_ct"] - current["billing_ct"]) > 0.001:
            break
        if safe_float(slot.get("ts"), 0.0) > safe_float(annotated[end_idx].get("end_ts"), 0.0) + 1000.0:
            break
        end_idx += 1
    return {
        "start_ts": int(current["ts"]),
        "end_ts": int(annotated[end_idx]["end_ts"]),
        "end_idx": end_idx,
    }


def _window_reference_billing_ct(
    annotated, current_idx, window, low_key="is_low", slot_allowed=None, past_annotated=None, stats=None,
):
    """Referenzpreis des laufenden günstigen Fensters = Mittel der
    Abrechnungspreise aller zusammenhängenden Fensterslots in `annotated` (rückwärts ab current_idx, vorwärts bis
    window.end_idx). Er trägt die Gutschrift-Toleranz für Folgefenster und den wirtschaftlichen Deckel der Bedarfsspur.
    Der Planer verwirft Slots vor now − 1 Slot; für sich genommen ist dieses
    Mittel daher das Mittel des RESTfensters und wandert je Replan. Planunabhängig innerhalb eines Fensters wird die
    Referenz erst durch die Bindung in build_market_economics_plan: past_annotated = vergangene Slots der ungekürzten
    Zeitleiste (vor annotated[0], aufsteigend, mit den Schwellen dieses Plans annotiert) fließen in das Mittel ein,
    und die beim ersten Plan gebundene Referenz wird über den Plan-/Simulator-Zustand (window_reference, Identität =
    Fensterende) bis zum Fensterende gehalten. stats (dict, optional) erhält 'slots' = Anzahl gemittelter Slots.
    Ohne Fenster: Preis des laufenden Slots."""
    if current_idx < 0 or current_idx >= len(annotated):
        return None
    current_ct = safe_float(annotated[current_idx].get("billing_ct"), 0.0)
    if not window:
        return current_ct
    offset = 0
    if past_annotated:
        offset = len(past_annotated)
        annotated = list(past_annotated) + list(annotated)
        current_idx += offset
        window = dict(window, end_idx=int(safe_float(window.get("end_idx"), current_idx - offset)) + offset)
    start_idx = current_idx
    while start_idx - 1 >= 0:
        prev = annotated[start_idx - 1]
        if slot_allowed is not None and not slot_allowed(prev):
            break
        if not (prev.get(low_key) or prev.get("is_negative_billing")):
            break
        if annotated[current_idx].get("tariff_revision") and abs(prev["billing_ct"] - current_ct) > 0.001:
            break
        if safe_float(annotated[start_idx].get("ts"), 0.0) > safe_float(prev.get("end_ts"), 0.0) + 1000.0:
            break
        start_idx -= 1
    end_idx = max(current_idx, int(safe_float(window.get("end_idx"), current_idx)))
    values = [
        safe_float(slot.get("billing_ct"), 0.0)
        for slot in annotated[start_idx:end_idx + 1]
        if slot.get("billing_ct") is not None
    ]
    if isinstance(stats, dict):
        stats["slots"] = len(values)
        stats["past_slots"] = max(0, offset - start_idx)
    if not values:
        return current_ct
    return sum(values) / len(values)


# Toleranz für eine Bindung 'in der Zukunft' (Uhrensprung zwischen Plan und Lesung).
WINDOW_REFERENCE_CLOCK_TOLERANCE_MS = 60 * 1000


def _window_reference_state(state, window_end_ts, now_ms, tariff, low_key, tariff_revision=None):
    """Gebundene Fensterreferenz des letzten Plans (plan['window_reference'],
    vom Simulator aus storage_plan.json zurückgereicht) wiederverwenden – nur bei gleicher Fensteridentität
    (Fensterende), gleichem Tarif und Fensterschlüssel (is_low/is_comfort), Bindung > 0, nicht in der Zukunft
    (Toleranz WINDOW_REFERENCE_CLOCK_TOLERANCE_MS), nicht älter als HORIZON_MS und vor dem Fensterende. Alles andere
    -> None (fail-closed: der Planer bindet neu; nie wird ein fremder Wert übernommen).
    Rückgabe: {'ref_ct', 'bound_ts', 'slots'} oder None."""
    if not isinstance(state, dict) or int(safe_float(window_end_ts, 0.0)) <= 0:
        return None
    try:
        end_ts = int(safe_float(state.get("window_end_ts"), 0.0))
        ref_ct = float(state.get("ref_ct"))
        bound_ts = int(safe_float(state.get("bound_ts"), 0.0))
        slots = int(safe_float(state.get("slots"), 0.0))
    except Exception:
        return None
    if end_ts != int(safe_float(window_end_ts, 0.0)) or not math.isfinite(ref_ct):
        return None
    if bound_ts <= 0 or bound_ts > int(now_ms) + WINDOW_REFERENCE_CLOCK_TOLERANCE_MS:
        return None
    if int(now_ms) - bound_ts > HORIZON_MS or bound_ts >= end_ts:
        return None
    if str(state.get("tariff") or "") != str(tariff or "") or str(state.get("low_key") or "") != str(low_key or ""):
        return None
    if tariff_revision is not None and state.get("tariff_revision") != tariff_revision:
        return None
    return {"ref_ct": ref_ct, "bound_ts": bound_ts, "slots": max(0, slots)}


def _window_reference_past_annotated(
    timeline,
    annotated,
    now_ms,
    min_billing_ct,
    max_billing_ct,
    low_cut_ct,
    high_cut_ct,
    billing_price_required=False,
    comfort_profile=False,
    price_limit_ct=None,
    fixed_tariff=None,
    config=None,
):
    """Slots der ungekürzten Zeitleiste VOR dem ersten Planslot (vom Trim
    ts < now − 1 Slot verworfen), höchstens HORIZON_MS zurück, aufsteigend sortiert und mit den Preisschwellen dieses
    Plans annotiert (is_low/is_negative_billing wie _annotate_slots, is_comfort wie im Plan). Sie dienen nur der
    Fensterreferenz (Rückwärtslauf über zusammenhängende Fensterslots); Bedarf, Job und Verträge bleiben unberührt.
    Ohne vergangene Slots (Zeitleiste beginnt am Planstart): leere Liste."""
    if not annotated:
        return []
    first_ts = safe_float(annotated[0].get("ts"), 0.0)
    past_raw = []
    seen_ts = set()
    for slot in timeline or []:
        if not isinstance(slot, dict):
            continue
        ts = _slot_ts(slot)
        if ts >= first_ts or ts < int(now_ms) - HORIZON_MS or ts in seen_ts:
            continue
        seen_ts.add(ts)
        past_raw.append(slot)
    if not past_raw:
        return []
    past_raw.sort(key=_slot_ts)
    past = _annotate_slots(
        past_raw,
        min_billing_ct,
        max_billing_ct,
        low_cut_ct,
        high_cut_ct,
        billing_price_required=billing_price_required,
        fixed_tariff=fixed_tariff, config=config,
    )
    for slot in past:
        slot["is_comfort"] = bool(
            comfort_profile
            and price_limit_ct is not None
            and bool(slot.get("price_inputs_complete"))
            and safe_float(slot.get("billing_ct"), 0.0) <= safe_float(price_limit_ct, 0.0) + 0.001
        )
    return past


def _late_fill_buffer_wh(config, capacity_wh):
    """Puffer market_late_fill_buffer_pct (Standard 3 % der Kapazität) –
    Teil des Sollbestands am Fensterende (speicherseitig), kein Zuschlag auf den Job."""
    buffer_pct = _clamp(
        safe_float((config or {}).get("market_late_fill_buffer_pct"), DEFAULT_LATE_FILL_BUFFER_PCT),
        0.0,
        20.0,
    )
    return max(0.0, safe_float(capacity_wh, 0.0)) * buffer_pct / 100.0


def _grid_charge_min_job_wh(config, capacity_wh):
    capacity_wh = max(0.0, safe_float(capacity_wh, 0.0))
    absolute_wh = max(
        0.0,
        safe_float(
            (config or {}).get("market_grid_charge_min_job_wh"),
            DEFAULT_GRID_CHARGE_MIN_JOB_WH,
        ),
    )
    capacity_pct = _clamp(
        safe_float(
            (config or {}).get("market_grid_charge_min_job_pct"),
            DEFAULT_GRID_CHARGE_MIN_JOB_PCT,
        ),
        0.0,
        100.0,
    )
    return max(absolute_wh, capacity_wh * capacity_pct / 100.0)


def _grid_charge_job_state(
    config,
    annotated,
    current_idx,
    now_ms,
    forecast,
    capacity_wh,
    efficiency,
    slot_allowed=None,
    reserve=None,
    observed_charge_w=None,
    profile=None,
    running_grid_window_end_ts=None,
    window_reference=None,
):
    """Zeitgerichteter Netzladejob bis zum Fensterende.

    Bedarf = Sollbestand am Fensterende (required_stock_wh, inkl. Puffer)
    minus Bestand am Fensterende ohne Netz; Raumdeckel wird vor dem Bedarf geprüft; ein laufender
    Netzladevorgang im selben Fenster (running_grid_window_end_ts == Fensterende) läuft ohne Mindestjob bis
    zum Ziel weiter.

    Rückgabe: {} (kein günstiges Fenster / keine Prognose), {"active": False, "blocked_reason": ...} (Fenster
    vorhanden, aber kein Job) oder {"active": True, ...}. Bedarf = grid_charge_need_now_wh (bis zum nächsten
    nutzbaren günstigen Fenster) statt der 48-h-Fehlmenge; Deckel = freier Raum am Fensterende nach der
    erwarteten PV (room_wh); Ladeleistung P_phys = min(Konfiguration, beobachtete EWMA). Komfort-Profil:
    Job = Raum bis min(Ladeziel, Speicher max.) ohne Defizitprüfung, Gate = Energieprognose bis Fensterende.
    """
    if current_idx < 0 or current_idx >= len(annotated):
        return {}
    current = annotated[current_idx]
    if current.get("is_negative_billing"):
        return {}
    profile = profile if isinstance(profile, dict) else {}
    comfort = str(profile.get("profile") or "") == "comfort"
    low_key = "is_comfort" if comfort else "is_low"
    if not current.get(low_key):
        return {}
    window = _low_price_window(annotated, current_idx, slot_allowed=slot_allowed, low_key=low_key)
    if not window:
        return {}
    reserve = reserve if isinstance(reserve, dict) else {}
    efficiency = max(0.01, efficiency)
    configured_power_w = _configured_charge_power_w(config)
    observed_power_w = max(0.0, safe_float(observed_charge_w, 0.0))
    charge_power_source = "config"
    device_w = max(configured_power_w, safe_float(config.get("_market_device_charge_w"), safe_float(config.get("maximumladeleistung"), configured_power_w)))
    if configured_power_w >= 300.0 and 300.0 <= observed_power_w < configured_power_w:
        charge_power_source = "observed"
    profile_state = market_charge_profile(config.get("_market_charge_forecast"), now_ms / 1000.0)
    if profile_state["0"]["samples"] == 0 and 300 <= observed_power_w <= device_w:
        profile_state["0"].update(factor=max(0.1, min(1.0, observed_power_w/device_w)))
    max_charge_power_w = min(configured_power_w, device_w * profile_state["0"]["factor"])
    configured_power_cap = max_charge_power_w >= 300.0
    capacity_wh = max(0.0, safe_float(capacity_wh, 0.0))
    min_job_wh = _grid_charge_min_job_wh(config, capacity_wh)
    horizon_complete = bool(forecast.get("energy_horizon_complete"))
    window_energy_complete = bool(forecast.get("window_energy_complete", horizon_complete))
    full_shortage_wh = max(0.0, safe_float(forecast.get("full_horizon_shortage_wh"), 0.0))
    need_now_raw = forecast.get("grid_charge_need_now_wh")
    need_wh = (
        max(0.0, safe_float(need_now_raw, full_shortage_wh))
        if need_now_raw is not None
        else full_shortage_wh
    )
    stock_now_wh = max(
        0.0,
        safe_float(
            forecast.get("hard_available_discharge_wh"),
            safe_float(reserve.get("hard_available_discharge_wh"), 0.0),
        ),
    )
    stock_end_raw = forecast.get("stock_end_nogrid_wh")
    stock_end_nogrid_wh = (
        max(0.0, safe_float(stock_end_raw, stock_now_wh))
        if stock_end_raw is not None
        else stock_now_wh
    )
    hard_reserve_pct = _clamp(
        safe_float(
            reserve.get("configured_reserve_floor_soc_pct"),
            safe_float((config or {}).get("ep_reserve_pct"), 8.0),
        ),
        0.0,
        100.0,
    )
    target_soc_pct = _clamp(safe_float(reserve.get("target_soc_pct"), 100.0), 0.0, 100.0)
    comfort_max_soc_pct = None
    if comfort:
        comfort_max_soc_pct = _clamp(safe_float(profile.get("comfort_max_soc_pct"), DEFAULT_COMFORT_MAX_SOC_PCT), 0.0, 100.0)
        target_soc_pct = min(target_soc_pct, comfort_max_soc_pct)
    target_end_wh = max(0.0, (target_soc_pct - hard_reserve_pct) / 100.0 * capacity_wh)
    # Bestände relativ zum EP-Reserveboden (negativ = darunter). Der Raum bis zum
    # Ziel schließt die Auffüllung bis zum Boden ein; Ziel = Boden + Sollbestand bleibt unter Replan konstant.
    floor_gap_now_wh = max(0.0, safe_float(forecast.get("floor_gap_now_wh"), 0.0))
    floor_gap_end_wh = max(0.0, safe_float(forecast.get("floor_gap_end_wh"), 0.0))
    stock_now_rel_wh = stock_now_wh - floor_gap_now_wh
    stock_end_rel_wh = stock_end_nogrid_wh - floor_gap_end_wh
    room_wh = max(0.0, target_end_wh - stock_end_rel_wh)
    room_grid_wh = room_wh / efficiency
    # Der Late-Fill-Puffer ist Teil des Sollbestands (required_stock_wh, im
    # Planer über need_buffer_wh eingerechnet) – hier nur Diagnose, kein Zuschlag mehr auf den Job.
    buffer_pct = _clamp(
        safe_float((config or {}).get("market_late_fill_buffer_pct"), DEFAULT_LATE_FILL_BUFFER_PCT),
        0.0,
        20.0,
    )
    buffer_wh = _late_fill_buffer_wh(config, capacity_wh)
    required_stock_raw = forecast.get("required_stock_wh")
    required_stock_wh = max(0.0, safe_float(required_stock_raw, 0.0)) if required_stock_raw is not None else None
    running_end_ts = int(safe_float(running_grid_window_end_ts, 0.0)) if running_grid_window_end_ts is not None else 0
    job_running = bool(running_end_ts > 0 and running_end_ts == int(window["end_ts"]))
    base = {
        "active": False,
        "window_start_ts": int(window["start_ts"]),
        "window_end_ts": int(window["end_ts"]),
        "min_job_wh": round(min_job_wh, 0),
        "need_now_wh": round(need_wh, 0),
        "remaining_job_grid_wh": round(room_grid_wh if comfort else min(room_grid_wh, need_wh / efficiency), 3),
        "min_job_unit": "grid_wh",
        "stock_now_wh": round(stock_now_wh, 0),
        "stock_end_nogrid_wh": round(stock_end_nogrid_wh, 0),
        "required_stock_wh": round(required_stock_wh, 0) if required_stock_wh is not None else None,
        "target_end_soc_pct": round(target_soc_pct, 1),
        "room_wh": round(room_wh, 0),
        # Abstand unter dem Boden und Bestände relativ zum Boden (Zielrechnung).
        "floor_gap_now_wh": round(floor_gap_now_wh, 0),
        "floor_gap_end_wh": round(floor_gap_end_wh, 0),
        "stock_now_rel_floor_wh": round(stock_now_rel_wh, 0),
        "stock_end_rel_floor_wh": round(stock_end_rel_wh, 0),
        "charge_power_source": charge_power_source,
        "charge_profile": str(profile.get("profile") or "custom"),
        "comfort_max_soc_pct": comfort_max_soc_pct,
        "job_running": job_running,
    }
    if config.get("_market_live_frame_usable", True) is not True:
        return dict(base, blocked_reason="grid_charge_live_inputs_unusable")
    if not configured_power_cap:
        return dict(base, blocked_reason="grid_charge_power_unknown")
    job_econ_raw = forecast.get("job_econ_wh")
    uncovered_raw = forecast.get("uncovered_after_window_wh")
    if comfort:
        if not window_energy_complete:
            return dict(base, blocked_reason="forecast_energy_horizon_incomplete")
        job_grid_wh = room_grid_wh
        job_cap_source = "comfort_room"
        if job_grid_wh <= 0.001:
            return dict(base, blocked_reason="comfort_target_reached_by_pv")
        if job_grid_wh + 0.001 < (0.0 if job_running else min_job_wh):
            return dict(base, blocked_reason="grid_charge_job_below_minimum")
    else:
        if not horizon_complete:
            return {}
        # Raumdeckel zuerst (PV füllt den Raum bis zum Ziel), dann Bedarf =
        # Sollbestand − Bestand am Fensterende (Puffer im Sollbestand). Laufender Vorgang: kein Mindestjob.
        min_job_gate_wh = 0.0 if job_running else min_job_wh
        need_grid_wh = need_wh / efficiency
        if room_grid_wh <= 0.001 or room_grid_wh + 0.001 < min_job_gate_wh:
            return dict(base, blocked_reason="grid_charge_job_capped_by_window_room")
        # Gate auf den Bedarf oberhalb des Bodens – die Auffüllung bis zum Boden
        # allein öffnet keinen Job (für einen Bestand am/über dem Boden identisch mit dem bisherigen Gate).
        need_gate_wh = max(0.0, need_wh - floor_gap_end_wh)
        if need_gate_wh <= 0.001:
            return dict(base, blocked_reason="grid_charge_need_covered_until_next_low_window")
        required_total_raw = forecast.get("required_after_window_wh")
        required_econ_raw = forecast.get("required_after_window_econ_wh")
        econ_bound = bool(
            required_total_raw is not None
            and required_econ_raw is not None
            and safe_float(required_econ_raw, 0.0) + 0.5 < safe_float(required_total_raw, 0.0)
        )
        required_capped = bool(forecast.get("required_stock_capped"))
        if room_grid_wh + 0.001 < need_grid_wh or required_capped:
            job_grid_wh = min(room_grid_wh, need_grid_wh)
            job_cap_source = "room"
        else:
            job_grid_wh = need_grid_wh
            job_cap_source = "econ" if econ_bound else "need"
        if job_grid_wh <= 0.001:
            return dict(base, blocked_reason="grid_charge_need_covered_until_next_low_window")
    min_job_gate_wh = 0.0 if job_running else min_job_wh
    base["remaining_job_grid_wh"] = round(job_grid_wh, 3)
    if job_grid_wh + 0.001 < min_job_gate_wh:
        return dict(base, blocked_reason="grid_charge_job_below_minimum")
    safety_ms = int(
        max(
            0.0,
            safe_float((config or {}).get("market_late_fill_safety_min"), DEFAULT_LATE_FILL_SAFETY_MIN),
        )
        * 60000.0
    )
    remaining_window_ms = max(0, int(window["end_ts"]) - int(now_ms) - (0 if job_running else safety_ms))
    if remaining_window_ms <= 0:
        return dict(base, blocked_reason="grid_charge_window_too_short")
    # Zeit und Leistung begrenzen die tatsächlich lieferbare Netzenergie.
    # Ein kurzer Abschnitt wird weder auf 15 Minuten noch auf das Startminimum aufgefüllt.
    if configured_power_cap:
        start_soc_for_cap = hard_reserve_pct + stock_now_rel_wh / max(1.0, capacity_wh) * 100.0
        deliverable_grid_wh = market_charge_deliverable_wh(capacity_wh, start_soc_for_cap,
            target_soc_pct, remaining_window_ms / 1000.0, configured_power_w, device_w,
            profile_state) / efficiency
        if deliverable_grid_wh + 0.001 < job_grid_wh:
            job_grid_wh = deliverable_grid_wh
            job_cap_source = "time"
    base["remaining_job_grid_wh"] = round(job_grid_wh, 3)
    min_job_gate_wh = 0.0 if job_running else min_job_wh
    if job_grid_wh <= 0.001 or job_grid_wh + 0.001 < min_job_gate_wh:
        return dict(base, blocked_reason="grid_charge_job_below_minimum")

    device_w = max(configured_power_w, safe_float(config.get("_market_device_charge_w"), safe_float(config.get("maximumladeleistung"), configured_power_w)))
    start_soc = hard_reserve_pct + stock_now_rel_wh / max(1.0, capacity_wh) * 100.0
    end_soc = min(target_soc_pct, start_soc + job_grid_wh * efficiency / max(1.0, capacity_wh) * 100.0)
    reference = window_reference if isinstance(window_reference, dict) else {}
    bound_start = int(window["start_ts"])
    if reference.get("window_end_ts") == window["end_ts"]:
        bound_start = min(bound_start, int(safe_float(reference.get("bound_ts"), bound_start)))
    control_source = config.get("_market_grid_charge_control")
    if isinstance(control_source, dict) and control_source.get("window_end_ts") == window["end_ts"]:
        saved_start = safe_float(control_source.get("window_start_ts"), 0.0)
        if 0 < saved_start <= now_ms and now_ms-saved_start <= HORIZON_MS:
            bound_start = min(bound_start, int(saved_start))
    target_ts = market_charge_target_ts(bound_start, window["end_ts"])
    planning_duration_ms = max(1, target_ts - now_ms)
    planned_charge_w = int(max(0, min(configured_power_w, device_w))) if end_soc > start_soc else 0
    charge_duration_ms = int(market_charge_duration_s(capacity_wh, start_soc, end_soc,
        planned_charge_w, device_w, profile_state) * 1000.0)
    # In der gebundenen Wartezeit plant der Rest mit der eingestellten Leistung.
    # Den tatsächlichen Ladebeginn begrenzt der Regler mit frischen Phasenwerten.
    planning_power_w = configured_power_w if (
        isinstance(control_source, dict) and control_source.get("window_end_ts") == window["end_ts"]
        and control_source.get("phase") == "wait") else min(
            configured_power_w, safe_float(config.get("_market_grid_charge_room_w"), configured_power_w))
    prices = [(int(slot["ts"]), int(slot["end_ts"]), slot["billing_ct"])
              for slot in annotated[current_idx:int(window["end_idx"]) + 1]
              if slot.get("price_inputs_complete") and slot.get("billing_ct") is not None]
    control = market_charge_schedule(capacity_wh, start_soc, end_soc,
        planning_power_w, device_w, profile_state, now_ms, bound_start,
        int(window["end_ts"]), target_ts, config.get("_market_grid_charge_control"),
        job_storage_wh=job_grid_wh * efficiency, prices=prices)
    result = dict(base)
    result.update({
        "charge_control": control,
        "window_start_ts": bound_start,
        "capacity_wh": capacity_wh,
        "device_charge_power_w": device_w,
        "active": True,
        "window_remaining_min": round(
            max(0.0, (int(window["end_ts"]) - int(now_ms)) / 60000.0),
            1,
        ),
        "planning_duration_min": round(planning_duration_ms / 60000.0, 1),
        "target_ts": target_ts,
        "charge_forecast": profile_state,
        "charge_duration_min": round(charge_duration_ms / 60000.0, 1),
        "max_charge_power_w": int(round(max_charge_power_w)) if configured_power_cap else None,
        "power_cap_source": charge_power_source if configured_power_cap else "storage_manager_hardware_limit",
        "planned_charge_w": int(round(planned_charge_w)),
        "need_wh": round(need_wh, 0),
        "buffer_pct": round(buffer_pct, 1),
        "buffer_wh": round(buffer_wh, 0),
        "job_grid_wh": round(job_grid_wh, 0),
        "job_cap_source": job_cap_source,
        "job_econ_wh": round(safe_float(job_econ_raw, 0.0), 0) if job_econ_raw is not None else None,
        # Sollbestandsspur (Diagnose).
        "required_after_window_wh": forecast.get("required_after_window_wh"),
        "required_after_window_econ_wh": forecast.get("required_after_window_econ_wh"),
        "uncovered_after_window_wh": round(safe_float(uncovered_raw, 0.0), 0) if uncovered_raw is not None else None,
        "future_cheap_grid_credit_wh": forecast.get("future_cheap_grid_credit_wh"),
        "need_horizon_end_ts": forecast.get("need_horizon_end_ts"),
        "need_horizon_source": forecast.get("need_horizon_source"),
        "safety_min": round(safety_ms / 60000.0, 1),
    })
    return result


def _late_fill_state(config, now_ms, job):
    if not isinstance(job, dict) or not job.get("active"):
        return {}
    control = job.get("charge_control") or {}
    power = max(0.0, min(safe_float(job.get("planned_charge_w"), 0.0),
        safe_float(control.get("calculation_power_w"), 0.0)))
    if not control:
        return {}
    if power < 300:
        return dict(control, active=True, wait_active=True, buffer_end_ts=now_ms,
            charge_power_w=power, planned_charge_w=power, charge_duration_min=None)
    capacity = safe_float(job.get("capacity_wh"), 0.0)
    start_soc = control["initial_soc"] + control["buffer_arrived_wh"] / max(1.0, capacity) * 100.0
    buffer_target = start_soc + control["buffer_remaining_wh"] / max(1.0, capacity) * 100.0
    buffer_duration_s = market_charge_duration_s(capacity, start_soc, buffer_target,
        power, job.get("device_charge_power_w", power), job.get("charge_forecast") or {})
    latest = control["latest_start_ts"]
    return dict(control, active=True, wait_active=control["phase"] == "wait",
        latest_start_ts=latest,
        buffer_end_ts=int(now_ms + buffer_duration_s * 1000),
        charge_power_w=power, planned_charge_w=power,
        charge_duration_min=round(control["charge_duration_s"] / 60.0, 1),
        safety_min=(job["window_end_ts"] - job["target_ts"]) / 60000.0,
        job_grid_wh=job.get("job_grid_wh"), min_job_wh=job.get("min_job_wh"))


def _autarky_first_state(config, forecast, reserve, efficiency, enabled=True):
    # PV-/Prognosedeckung ist eine feste Schutzinvariante des normalen
    # Marktpfads. Das frühere abschaltbare UI-Feld bleibt ausschließlich als
    # rückwärtskompatibler, wirkungsloser Konfigurationsschlüssel erhalten.
    # 'enabled' kommt ausschließlich aus dem Ladeprofil (Komfort ersetzt die
    # Invariante durch das Zeitziel), nie aus market_autarky_first_enable.
    enabled = bool(enabled)
    current_soc = _clamp(safe_float((reserve or {}).get("current_soc_pct"), 0.0), 0.0, 100.0)
    low_soc_pct = _clamp(
        safe_float((config or {}).get("market_autarky_low_soc_pct"), DEFAULT_AUTARKY_LOW_SOC_PCT),
        0.0,
        100.0,
    )
    buffer_wh = max(
        0.0,
        safe_float((config or {}).get("market_autarky_horizon_buffer_wh"), DEFAULT_AUTARKY_HORIZON_BUFFER_WH),
    )
    available_discharge_wh = max(
        0.0,
        safe_float(
            (forecast or {}).get("hard_available_discharge_wh"),
            safe_float(
                (reserve or {}).get("hard_available_discharge_wh"),
                safe_float((reserve or {}).get("available_discharge_wh"), 0.0),
            ),
        ),
    )
    future_deficit_wh = max(0.0, safe_float((forecast or {}).get("future_deficit_wh"), 0.0))
    future_pv_surplus_wh = max(0.0, safe_float((forecast or {}).get("future_pv_surplus_wh"), 0.0))
    effective_future_pv_wh = future_pv_surplus_wh * max(0.01, efficiency)
    balance_wh = available_discharge_wh + effective_future_pv_wh - future_deficit_wh
    full_horizon_shortage_wh = max(
        0.0,
        safe_float((forecast or {}).get("full_horizon_shortage_wh"), 0.0),
    )
    energy_horizon_complete = bool((forecast or {}).get("energy_horizon_complete"))
    # Späterer PV-Ertrag kann eine vorherige Versorgungslücke nicht decken.
    # Die bereits chronologisch berechnete Unterdeckung berücksichtigt den
    # Speicherinhalt, seine Kapazität und den Zeitpunkt des PV-Überschusses.
    # Kleine Ladejobs bleiben durch die nachfolgende Mindestgröße gesperrt.
    aggregate_energy_sufficient = bool(balance_wh >= buffer_wh)
    chronological_energy_sufficient = bool(
        energy_horizon_complete and full_horizon_shortage_wh <= 0.001
    )
    horizon_sufficient = bool(
        aggregate_energy_sufficient and chronological_energy_sufficient
    )
    low_soc_escape = bool(current_soc <= low_soc_pct + 0.001)
    active = bool(enabled and horizon_sufficient and not low_soc_escape)
    return {
        "enabled": bool(enabled),
        "active": active,
        "horizon_sufficient": horizon_sufficient,
        "aggregate_energy_sufficient": aggregate_energy_sufficient,
        "chronological_energy_sufficient": chronological_energy_sufficient,
        "low_soc_escape": low_soc_escape,
        "current_soc_pct": round(current_soc, 1),
        "low_soc_threshold_pct": round(low_soc_pct, 1),
        "available_discharge_wh": round(available_discharge_wh, 0),
        "future_deficit_wh": round(future_deficit_wh, 0),
        "future_pv_surplus_effective_wh": round(effective_future_pv_wh, 0),
        "full_horizon_shortage_wh": round(full_horizon_shortage_wh, 0),
        "energy_horizon_complete": energy_horizon_complete,
        "balance_wh": round(balance_wh, 0),
        "buffer_wh": round(buffer_wh, 0),
    }


def derive_market_charge_profile(config):
    """Reine Ableitung des Ladeprofils aus Marge/Sicherheitskorrektur.

    Wird identisch von Vertrag (fehlender Schlüssel), Editor-Vorbelegung und Update-Migration verwendet:
    Marge != 10 oder Sicherheitskorrektur != 0 -> 'custom' (die Schlüssel gelten weiter wie sie stehen),
    sonst 'economic' (entspricht den bisherigen Standardwerten). Rückgabe: (profil, grund).
    """
    config = config if isinstance(config, dict) else {}
    margin = _configured_float(config, "market_min_margin_pct", "direct_marketing_min_margin_pct", DEFAULT_MIN_MARGIN_PCT)
    safety = _configured_float(config, "market_safety_correction_ct_per_kwh", "direct_marketing_safety_margin_ct_per_kwh", 0.0)
    if abs(margin - DEFAULT_MIN_MARGIN_PCT) > MARKET_PROFILE_MARGIN_EPS_PCT or abs(safety) > MARKET_PROFILE_SAFETY_EPS_CT:
        return "custom", "margin_or_safety_deviates"
    return "economic", "defaults"


def market_charge_profile_contract(config):
    """Ladeprofil-Vertrag (rein, ohne I/O, ohne Zeit).

    economic/balanced/comfort lesen Marge/Sicherheit/Mindestspread aus der Preset-Tabelle, custom exakt aus den
    Schlüsseln (inkl. direct_marketing_*-Rückfall). Fehlender/leerer Schlüssel -> Ableitung wie die Migration
    (source_class 'derived'); unbekannter Wert -> economic ('default_fallback', konservativstes Profil).
    Komfort: price_limit_ct aus market_price_limit_ct (> 0, 'config'), sonst None -> Mittelpreis des gebundenen
    Tarifhorizonts ('tariff_mean'); comfort_max_soc_pct = market_comfort_max_soc_pct, ohne gespeicherten Wert
    der bisherige gemeinsame Wert cheap_grid_battery_max_soc (Default 80).
    """
    config = config if isinstance(config, dict) else {}
    raw = str(config.get("market_charge_profile") or "").strip().lower()
    if raw == "":
        profile, reason = derive_market_charge_profile(config)
        source_class = "derived"
    elif raw in MARKET_CHARGE_PROFILES:
        profile, reason = raw, "configured"
        source_class = "custom_config" if raw == "custom" else "profile_preset"
    else:
        profile, reason = "economic", "unknown_profile"
        source_class = "default_fallback"
    if source_class == "derived":
        source_class = "custom_config" if profile == "custom" else "profile_preset"
    configured_profit_hold = max(
        0.0,
        _configured_float(config, "market_profit_hold_ct_per_kwh", "direct_marketing_profit_hold_ct_per_kwh", DEFAULT_PROFIT_HOLD_CT_PER_KWH),
    )
    if profile == "custom":
        min_margin_pct = max(
            0.0,
            _configured_float(config, "market_min_margin_pct", "direct_marketing_min_margin_pct", DEFAULT_MIN_MARGIN_PCT),
        )
        safety_ct = _clamp(
            _configured_float(config, "market_safety_correction_ct_per_kwh", "direct_marketing_safety_margin_ct_per_kwh", 0.0),
            -10.0,
            50.0,
        )
        profit_hold_ct = configured_profit_hold
        locked_fields = []
    else:
        preset = MARKET_CHARGE_PROFILE_PRESETS[profile]
        min_margin_pct = float(preset["min_margin_pct"])
        safety_ct = float(preset["safety_ct"])
        profit_hold_ct = configured_profit_hold if preset["profit_hold_ct"] is None else float(preset["profit_hold_ct"])
        locked_fields = list(MARKET_CHARGE_PROFILE_LOCKED_FIELDS)
    price_limit_ct = None
    price_limit_source = None
    comfort_max_soc_pct = None
    if profile == "comfort":
        configured_limit = safe_float(config.get("market_price_limit_ct"), 0.0)
        if configured_limit > 0.0:
            price_limit_ct = round(configured_limit, 2)
            price_limit_source = "config"
        else:
            price_limit_source = "tariff_mean"
        comfort_max_soc_pct = _clamp(safe_float(_comfort_max_soc_raw(config), DEFAULT_COMFORT_MAX_SOC_PCT), 0.0, 100.0)
    return {
        "profile": profile,
        "min_margin_pct": round(min_margin_pct, 2),
        "safety_ct": round(safety_ct, 2),
        "profit_hold_ct": round(profit_hold_ct, 2),
        "price_limit_ct": price_limit_ct,
        "price_limit_source": price_limit_source,
        "autarky_first_invariant": bool(profile != "comfort"),
        "source_class": source_class,
        "reason": reason,
        "locked_fields": locked_fields,
        "comfort_max_soc_pct": comfort_max_soc_pct,
    }


def _tariff_mean_billing_ct(annotated, current_idx, day_slots=None):
    """Mittelwert der billing_ct des gebundenen Preis-Prefix (aktueller Slot + lückenloser Prefix), 0,1 ct.

    day_slots (z. B. 96 = ein Tarif-Tag bei wiederkehrenden Tarifen): Mittel über genau diese Anzahl Slots ab jetzt,
    sofern der Prefix so weit reicht – damit ist der Mittelpreis der festen Tarifachse planunabhängig (Anti-Flattern).
    """
    if current_idx < 0 or current_idx >= len(annotated):
        return None
    prefix, _quality = _future_price_prefix(annotated, current_idx)
    rows = [annotated[current_idx]] + list(prefix)
    if day_slots and len(rows) >= int(day_slots):
        rows = rows[:int(day_slots)]
    values = [
        safe_float(slot.get("billing_ct"), 0.0)
        for slot in rows
        if bool(slot.get("price_inputs_complete")) and slot.get("billing_ct") is not None
    ]
    if not values:
        return None
    return round(sum(values) / len(values), 1)


def _market_enabled(config, key, default=False):
    if not isinstance(config, dict):
        return bool(default)
    raw = config.get(key)
    if raw is None or str(raw).strip() == "":
        return bool(default)
    return cfg_bool(raw, default)


def _comfort_max_soc_raw(config):
    """Komfort-Ziel „Speicher max.“: eigener Schlüssel, ohne gespeicherten Wert der bisherige gemeinsame Wert."""
    raw = config.get("market_comfort_max_soc_pct") if isinstance(config, dict) else None
    if raw is None or str(raw).strip() == "":
        raw = config.get("cheap_grid_battery_max_soc") if isinstance(config, dict) else None
    return raw


def _negative_price_consumer_release(config):
    if (
        not supports_spot_market_prices(config)
        or not _market_enabled(config, "cheap_grid_boost_enable", False)
    ):
        return {
            "storage": False,
            "wallbox": False,
            "heatpump": False,
            "heater": False,
        }
    return {
        "storage": _market_enabled(config, "cheap_grid_battery_enable", True),
        "wallbox": _market_enabled(config, "cheap_grid_wallbox_enable", False),
        "heatpump": _market_enabled(config, "cheap_grid_heatpump_enable", False),
        "heater": _market_enabled(config, "cheap_grid_heater_enable", False),
    }


def _consumer_release(config, action=None):
    """Return explicit normal-market consumer releases.

    Legacy ``cheap_grid_*`` flags intentionally do not unlock the normal
    forecast market path. They stay scoped to the legacy/negative-price boost.
    Grid charging includes discharge holding; hold-only operation remains
    available without permission to charge from the grid. The normal grid-charge market path must not release
    heat pumps: they already have forecast/PV/pre-dump owners with takt
    protection, and short relative-price slots are too coarse for compressor
    protection.
    """
    storage_grid = _market_enabled(config, "market_battery_grid_charge_enable", False)
    storage_hold = storage_grid or _market_enabled(config, "market_battery_hold_enable", False)
    action = str(action or "").strip()
    if action == "negative_price_absorb":
        return _negative_price_consumer_release(config)
    if action in ("grid_charge", "grid_charge_candidate"):
        storage = storage_grid
    elif action == "hold_discharge":
        storage = storage_hold
    else:
        storage = bool(storage_grid or storage_hold)
    return {
        "storage": storage,
        "wallbox": _market_enabled(config, "market_wallbox_enable", False),
        "heatpump": False,
        "heater": _market_enabled(config, "market_heater_enable", False),
    }


def _current_contract_from_market_plan(market, now_ms):
    if not isinstance(market, dict):
        return None
    contract = market.get("active_contract") if isinstance(market.get("active_contract"), dict) else None
    if not contract:
        return None
    start_ms = int(safe_float(contract.get("start_ts"), 0.0))
    end_ms = int(safe_float(contract.get("end_ts"), 0.0))
    if start_ms <= int(now_ms) < end_ms:
        return contract
    return None


def _market_plan_contract_error(market, now_ms):
    if not isinstance(market, dict) or not market:
        return "market_plan_missing"
    if not cfg_bool(market.get("enabled"), False) or not cfg_bool(market.get("commands_allowed"), False):
        return "market_plan_not_allowed"
    valid_until = int(safe_float(market.get("valid_until_ts"), 0.0))
    # Karenz PLAN_STALE_GRACE_MS, siehe Konstante.
    if valid_until <= 0 or valid_until + PLAN_STALE_GRACE_MS < int(now_ms):
        return "plan_expired"
    if int(safe_float(market.get("owner_contract_version"), 0.0)) != OWNER_CONTRACT_VERSION:
        return "owner_contract_mismatch"
    if not str(market.get("plan_owner") or "").startswith("market_economics:"):
        return "plan_owner_mismatch"
    if str(market.get("controller_owner") or "") != "storage_manager":
        return "controller_owner_mismatch"
    return ""


def current_market_consumer_release(storage_plan, device, config=None, now_ms=None):
    """Return the active market-plan release for one external consumer.

    This helper is intentionally read-only. It lets Wallbox, heatpump and heater
    managers consume the same Storage-Manager-owned market contract, also for
    the negative-price boost (``negative_price`` in the result).
    """
    config = config or {}
    plan = storage_plan if isinstance(storage_plan, dict) else {}
    market = plan.get("market_plan") if isinstance(plan.get("market_plan"), dict) else plan
    now_ms = int(now_ms if now_ms is not None else time.time() * 1000)
    result = {
        "allowed": False,
        "active": False,
        "source": "market_plan",
        "action": None,
        "reason": "market_plan_inactive",
        "negative_price": False,
        "contract": None,
        "released_consumers": [],
    }
    contract_error = _market_plan_contract_error(market, now_ms)
    if contract_error:
        result["reason"] = contract_error
        return result
    contract = _current_contract_from_market_plan(market, now_ms)
    if not contract:
        result["reason"] = "no_current_contract"
        return result

    action = str(contract.get("action") or "")
    released = contract.get("released_consumers") if isinstance(contract.get("released_consumers"), list) else []
    released_set = {str(item).strip().lower() for item in released}
    result.update({
        "active": bool(action in CONSUMER_RELEASE_ACTIONS),
        "action": action,
        "reason": str(contract.get("reason") or action or "market_contract"),
        "negative_price": action == "negative_price_absorb",
        "contract": contract,
        "released_consumers": sorted(released_set),
    })
    if action not in CONSUMER_RELEASE_ACTIONS:
        result["reason"] = "contract_not_consumer_release"
        return result
    # Ein gespeicherter Vertrag darf eine inzwischen widerrufene normale
    # Marktfreigabe nicht bis zur nächsten Planung weiterverwenden.
    if action != "negative_price_absorb" and not cfg_bool(config.get("grid_friendly_mode", 1), True):
        result["reason"] = "grid_friendly_mode_disabled"
        return result
    if str(device).strip().lower() not in released_set:
        result["reason"] = "consumer_not_released"
        return result
    device_key = str(device).strip().lower()
    if device_key == "heatpump" and action in ("grid_charge", "grid_charge_candidate"):
        result["reason"] = "heatpump_grid_charge_market_path_disabled"
        return result
    current_release = _consumer_release(config, action)
    if not bool(current_release.get(device_key)):
        if action == "negative_price_absorb" and not cfg_bool(config.get("cheap_grid_boost_enable"), False):
            result["reason"] = "negative_price_boost_disabled"
        else:
            result["reason"] = "consumer_release_disabled"
        return result
    result["allowed"] = True
    return result


def market_consumer_allowed(storage_plan, device, config=None, now_ms=None):
    return bool(current_market_consumer_release(storage_plan, device, config, now_ms).get("allowed"))


def _reserve_state(config, current_soc, capacity_wh, target_soc, target_timeline=None, now_ms=None):
    ep_reserve = _clamp(safe_float(config.get("ep_reserve_pct"), 8.0), 0.0, 100.0)
    current_soc = _clamp(safe_float(current_soc, 0.0), 0.0, 100.0)
    capacity_wh = max(0.0, safe_float(capacity_wh, 0.0))
    target_soc = _clamp(safe_float(target_soc, current_soc), 0.0, 100.0)
    curve_floor = _target_curve_floor_at(target_timeline, now_ms or time.time() * 1000.0)
    curve_soc = safe_float(curve_floor.get("soc"), -1.0) if curve_floor.get("active") else -1.0
    reserve_floor = ep_reserve
    reserve_source = "ep_reserve"
    if curve_soc >= 0.0 and curve_soc > reserve_floor + 0.05:
        reserve_floor = curve_soc
        reserve_source = curve_floor.get("source") or "target_timeline"
    target_soc = max(target_soc, reserve_floor)
    policy_available_soc = max(0.0, current_soc - reserve_floor)
    hard_available_soc = max(0.0, current_soc - ep_reserve)
    hard_usable_capacity_soc = max(0.0, 100.0 - ep_reserve)
    return {
        "current_soc_pct": round(current_soc, 1),
        "target_soc_pct": round(target_soc, 1),
        "reserve_floor_soc_pct": round(reserve_floor, 1),
        "configured_reserve_floor_soc_pct": round(ep_reserve, 1),
        "curve_floor_soc_pct": round(curve_soc, 1) if curve_soc >= 0.0 else None,
        "reserve_floor_source": reserve_source,
        "target_curve_floor_active": bool(curve_floor.get("active")),
        "target_curve_floor_source": curve_floor.get("source", ""),
        "target_curve_floor_points": int(curve_floor.get("points", 0) or 0),
        "available_discharge_soc_pct": round(policy_available_soc, 1),
        "available_discharge_wh": round((policy_available_soc / 100.0) * capacity_wh, 0),
        "policy_available_discharge_soc_pct": round(policy_available_soc, 1),
        "policy_available_discharge_wh": round((policy_available_soc / 100.0) * capacity_wh, 0),
        "hard_available_discharge_soc_pct": round(hard_available_soc, 1),
        "hard_available_discharge_wh": round((hard_available_soc / 100.0) * capacity_wh, 0),
        "hard_usable_capacity_wh": round((hard_usable_capacity_soc / 100.0) * capacity_wh, 0),
        "policy_usable_capacity_wh": round(((100.0 - reserve_floor) / 100.0) * capacity_wh, 0),
        # Abstand des Bestands unter dem EP-Reserveboden (Auffüllung, nie Entladung).
        "hard_reserve_gap_wh": round((max(0.0, ep_reserve - current_soc) / 100.0) * capacity_wh, 0),
    }


def _base_plan(
    reason,
    now_ms,
    enabled=False,
    tariff_supported=False,
    commands_allowed=False,
    blocked_reasons=None,
    reserve=None,
    economics=None,
):
    return {
        "version": "market_economics_v1",
        "phase_catalog": MARKET_PHASE_CATALOG,
        "active": False,
        "enabled": bool(enabled),
        "shadow": not bool(commands_allowed),
        "commands_allowed": bool(commands_allowed),
        "owner_contract_version": OWNER_CONTRACT_VERSION,
        "plan_owner": "market_economics:price_based",
        "controller_owner": "storage_manager",
        "reason": reason,
        "created_ts": int(now_ms),
        "valid_until_ts": int(now_ms + SLOT_MS),
        "tariff_supported": bool(tariff_supported),
        "current": {},
        "forecast": {},
        "economics": economics or {},
        "reserve": reserve or {},
        "active_contract": None,
        "contracts": [],
        "blocked_reasons": list(blocked_reasons or []),
        "summary": {
            "state": reason,
            "active": False,
            "current_action": None,
            "current_billing_allowed": True,
            "current_billing_ct": None,
            "grid_charge_billing_limit_ct": None,
            "next_grid_charge": None,
            "executable_grid_charge_job_wh": 0,
            "blocked_reasons": list(blocked_reasons or []),
        },
    }


def _slot_energy_quality(slot):
    reasons = []
    if _finite_float(slot.get("pv_w"), None) is None:
        reasons.append("pv_missing")
    if _finite_float(slot.get("home_w"), None) is None:
        reasons.append("home_missing")
    freshness_values = [
        slot.get(key)
        for key in ("forecast_fresh", "pv_forecast_fresh")
        if key in slot
    ]
    if not freshness_values:
        reasons.append("forecast_freshness_missing")
    elif any(value is not True for value in freshness_values):
        reasons.append("forecast_stale")
    home_quality = str(slot.get("home_quality") or "").strip().lower()
    if home_quality in ("missing", "invalid", "stale", "unresolved"):
        reasons.append("home_forecast_%s" % home_quality)
    return {
        "complete": not reasons,
        "reasons": reasons,
    }


def _slot_price_quality(slot, billing_price_required=False):
    reasons = []
    required_keys = ("price_available", "price_fresh", "price_stale")
    if any(key not in slot for key in required_keys):
        reasons.append("price_provenance_missing")
    else:
        if slot.get("price_available") is not True:
            reasons.append("price_unavailable")
        if slot.get("price_fresh") is not True or slot.get("price_stale") is True:
            reasons.append("price_stale")
    if _finite_float(slot.get("marketprice"), None) is None and not _has_explicit_billing_price(slot):
        reasons.append("price_missing")
    if billing_price_required and not _has_explicit_billing_price(slot):
        reasons.append("billing_price_missing")
    return {
        "complete": not reasons,
        "reasons": reasons,
    }


def _grid_price_profit_ok(price_ct, benefit_ct, efficiency, degradation, safety, spread_min, margin_min):
    cost = price_ct / max(0.01, efficiency) + degradation + safety
    spread = benefit_ct - cost
    margin = spread / max(1.0, abs(cost)) * 100.0
    return spread >= spread_min and margin >= margin_min


def _fixed_tariff_low(billing_ct, binding, config):
    prices = binding["prices"]
    if len(prices) < 2 or billing_ct >= prices[-1] - 0.001:
        return False
    if billing_ct <= prices[0] + 0.001:
        return True
    # Zwischenstufen müssen den gleichen Kostenabstand wie Netzladen tragen.
    profile = market_charge_profile_contract(config)
    efficiency = _clamp(_configured_float(config, "market_roundtrip_efficiency_pct",
        "direct_marketing_roundtrip_efficiency_pct", DEFAULT_ROUNDTRIP_EFFICIENCY_PCT), 1.0, 100.0) / 100.0
    degradation = max(0.0, _configured_float(config, "market_degradation_ct_per_kwh",
        "direct_marketing_degradation_ct_per_kwh", DEFAULT_DEGRADATION_CT_PER_KWH))
    return _grid_price_profit_ok(billing_ct, prices[-1], efficiency, degradation,
        _clamp(safe_float(profile.get("safety_ct"), 0.0), -10.0, 50.0),
        max(0.0, safe_float(profile.get("profit_hold_ct"), DEFAULT_PROFIT_HOLD_CT_PER_KWH)),
        max(0.0, safe_float(profile.get("min_margin_pct"), DEFAULT_MIN_MARGIN_PCT)))


def _annotate_slots(
    raw_slots,
    min_billing_ct,
    max_billing_ct,
    low_cut_ct,
    high_cut_ct,
    billing_price_required=False,
    fixed_tariff=None,
    config=None,
):
    annotated = []
    for slot in raw_slots:
        ts = _slot_ts(slot)
        end_ts = _slot_end_ts(slot)
        price_quality = _slot_price_quality(
            slot,
            billing_price_required=billing_price_required,
        )
        fixed_reason = None
        if fixed_tariff is not None:
            if not fixed_tariff.get("valid"):
                fixed_reason = fixed_tariff["reason"]
            else:
                raw_billing = slot.get("billing_price_ct")
                if raw_billing is None:
                    raw_billing = slot.get("billing_price")
                fixed_billing = _finite_float(raw_billing, None)
                expected = configured_billing_price_for_timestamp(config, ts / 1000.0)
                if fixed_billing is None:
                    fixed_reason = "fixed_tariff_billing_missing_or_invalid"
                elif (not any(abs(fixed_billing - price) <= 0.001 for price in fixed_tariff["prices"])
                        or expected is None or abs(fixed_billing - expected) > 0.001):
                    fixed_reason = "fixed_tariff_billing_conflicting"
            if fixed_reason:
                price_quality["complete"] = False
                price_quality["reasons"].append(fixed_reason)
        price_complete = bool(price_quality.get("complete"))
        if price_complete:
            market_ct = _market_ct(slot)
            billing_ct = _billing_ct(slot, market_ct)
            score = _price_score(slot, min_billing_ct, max_billing_ct)
        else:
            market_ct = None
            billing_ct = None
            score = None
        hours = max(0.0, (end_ts - ts) / 3600000.0)
        pv_w = max(0.0, safe_float(slot.get("pv_w"), 0.0))
        home_w = max(0.0, safe_float(slot.get("home_w"), 0.0))
        wp_w = max(0.0, safe_float(slot.get("wp_w"), 0.0))
        climate_w = max(0.0, safe_float(slot.get("climate_w"), 0.0))
        load_w = home_w + wp_w + climate_w + _planned_load_w(slot)
        deficit_wh = max(0.0, load_w - pv_w) * hours
        surplus_wh = max(0.0, pv_w - load_w) * hours
        if fixed_tariff is not None:
            is_low = _fixed_tariff_low(billing_ct, fixed_tariff, config) if price_complete else None
            is_high = bool(len(fixed_tariff["prices"]) > 1 and billing_ct >= fixed_tariff["prices"][-1] - 0.001) if price_complete else None
        else:
            is_low = bool(price_complete and (billing_ct <= low_cut_ct + 0.001 or score >= 75.0 - 1e-6))
            is_high = bool(price_complete and (billing_ct >= high_cut_ct - 0.001 or score <= 25.0 + 1e-6))
        energy_quality = _slot_energy_quality(slot)
        annotated.append({
            "ts": ts,
            "end_ts": end_ts,
            "market_ct": market_ct,
            "billing_ct": billing_ct,
            "score": score,
            "pv_w": pv_w,
            "load_w": load_w,
            "deficit_wh": deficit_wh,
            "surplus_wh": surplus_wh,
            "is_negative_billing": bool(price_complete and billing_ct < 0.0),
            "is_negative_market": bool(price_complete and market_ct < 0.0),
            **({"tariff_revision": fixed_tariff.get("revision"),
                "fixed_tariff_stage_reason": fixed_reason or ("fixed_tariff_uniform" if len(fixed_tariff["prices"]) < 2 else "fixed_tariff_stages_valid"),
                "fixed_tariff_variable": bool(price_complete and len(fixed_tariff["prices"]) > 1)} if fixed_tariff is not None else {}),
            "is_low": is_low,
            "is_high": is_high,
            "energy_inputs_complete": bool(energy_quality.get("complete")),
            "energy_input_reasons": list(energy_quality.get("reasons") or []),
            "price_inputs_complete": price_complete,
            "price_input_reasons": list(price_quality.get("reasons") or []),
            "price_tail_unpublished": bool(
                slot.get("price_available") is False
                and not _has_explicit_billing_price(slot)
            ),
        })
    return annotated


def _future_price_prefix(annotated, start_idx):
    """Bindet den lückenlosen, frischen Preis-Prefix ohne Imputation."""

    if start_idx < 0 or start_idx >= len(annotated):
        return [], {
            "price_prefix_usable": False,
            "price_horizon_complete": False,
            "price_horizon_reasons": ["price_horizon_empty"],
            "price_horizon_slot_count": 0,
            "price_horizon_actual_end_ts_ms": 0,
            "price_horizon_first_unusable_ts_ms": 0,
            "price_horizon_first_unusable_reasons": [],
            "price_horizon_terminal_tail": False,
            "price_horizon_normal_terminal_tail": False,
            "price_horizon_internal_gap": False,
            "price_horizon_no_imputation": True,
        }

    future_slots = annotated[start_idx + 1:]
    prefix = []
    expected_start_ts = safe_float(annotated[start_idx].get("end_ts"), 0.0)
    first_unusable_idx = None
    first_unusable_reasons = []

    for offset, slot in enumerate(future_slots):
        slot_ts = safe_float(slot.get("ts"), 0.0)
        if expected_start_ts > 0.0 and slot_ts > expected_start_ts + 1000.0:
            first_unusable_idx = offset
            first_unusable_reasons = ["price_horizon_gap"]
            break
        if not bool(slot.get("price_inputs_complete")):
            first_unusable_idx = offset
            first_unusable_reasons = list(
                slot.get("price_input_reasons") or ["price_inputs_incomplete"]
            )
            break
        prefix.append(slot)
        expected_start_ts = safe_float(
            slot.get("end_ts"),
            slot_ts + SLOT_MS,
        )

    first_unusable = (
        future_slots[first_unusable_idx]
        if first_unusable_idx is not None
        and 0 <= first_unusable_idx < len(future_slots)
        else None
    )
    later_price_available = bool(
        first_unusable_idx is not None
        and any(
            bool(slot.get("price_inputs_complete"))
            for slot in future_slots[first_unusable_idx + 1:]
        )
    )
    internal_gap = bool(first_unusable is not None and later_price_available)
    terminal_tail = bool(first_unusable is not None and not later_price_available)
    normal_terminal_tail = bool(
        terminal_tail
        and bool((first_unusable or {}).get("price_tail_unpublished"))
    )
    reasons = []
    if not prefix:
        reasons.append("price_horizon_empty")
    if internal_gap:
        reasons.append("price_horizon_internal_gap")
    if first_unusable is not None and not normal_terminal_tail:
        for reason in first_unusable_reasons:
            if reason not in reasons:
                reasons.append(reason)

    return prefix, {
        # Der Prefix bleibt auch bei einem späteren Fehler nutzbar. Ob er für
        # eine konkrete Aktion weit genug reicht, entscheidet deren Vertrag.
        "price_prefix_usable": bool(prefix),
        "price_horizon_complete": bool(
            prefix
            and not internal_gap
            and (first_unusable is None or normal_terminal_tail)
        ),
        "price_horizon_reasons": reasons,
        "price_horizon_slot_count": len(prefix),
        "price_horizon_actual_end_ts_ms": int(expected_start_ts),
        "price_horizon_first_unusable_ts_ms": int(
            safe_float((first_unusable or {}).get("ts"), 0.0)
        ),
        "price_horizon_first_unusable_reasons": first_unusable_reasons,
        "price_horizon_terminal_tail": terminal_tail,
        "price_horizon_normal_terminal_tail": normal_terminal_tail,
        "price_horizon_internal_gap": internal_gap,
        "price_horizon_no_imputation": True,
    }


def _current_index(annotated, now_ms):
    for idx, slot in enumerate(annotated):
        if slot["ts"] <= now_ms < slot["end_ts"]:
            return idx
    for idx, slot in enumerate(annotated):
        if slot["ts"] >= now_ms:
            return idx
    return len(annotated) - 1 if annotated else -1


def _need_track_draw(energy_wh, deficit_wh):
    """Entnahme aus der Bedarfsspur nur oberhalb des EP-Reservebodens.

    energy_wh ist der Bestand relativ zum Boden (negativ = darunter). Für energy_wh >= 0 identisch mit
    max(0, energy_wh - deficit_wh); darunter bleibt der Abstand unverändert (keine Entladung unter den Boden).
    """
    return energy_wh - min(max(0.0, energy_wh), max(0.0, deficit_wh))


def _future_charge_window(annotated, idx, credit_cfg, billing_cap, price_timestamps):
    """Bestandsunabhängige Ladefähigkeit eines bekannten günstigen Fensters."""
    if (not credit_cfg.get("commands_allowed")
            or safe_float(credit_cfg.get("charge_power_w"), 0.0) < 300):
        return {}, None
    def allowed(slot):
        gate = credit_cfg.get("slot_allowed")
        return bool(int(slot["ts"]) in price_timestamps
                    and slot.get("price_inputs_complete")
                    and slot.get("billing_ct") is not None
                    and slot["billing_ct"] <= billing_cap + 0.001
                    and not slot.get("is_negative_billing")
                    and (gate is None or gate(slot)))
    window = _low_price_window(annotated, idx, slot_allowed=allowed,
                               low_key=str(credit_cfg.get("low_key") or "is_low"))
    return window or {}, allowed


def _executable_future_window(annotated, idx, reserve, efficiency, horizon_end,
                              credit_cfg, billing_cap, price_timestamps, stock_wh, buffer_wh):
    """Unabhängiger Startnachweis für eine projizierte spätere Nachladung."""
    config = credit_cfg.get("config")
    profile = credit_cfg.get("profile") or {}
    low_key = str(credit_cfg.get("low_key") or "is_low")
    power = max(0.0, safe_float(credit_cfg.get("charge_power_w"), 0.0))
    if not isinstance(config, dict) or not credit_cfg.get("commands_allowed") or power < 300:
        return {}
    window, allowed = _future_charge_window(annotated, idx, credit_cfg, billing_cap, price_timestamps)
    if not window:
        return {}
    projected = dict(reserve, hard_available_discharge_wh=max(0.0, stock_wh),
                     policy_available_discharge_wh=max(0.0, stock_wh),
                     hard_reserve_gap_wh=max(0.0, -stock_wh))
    economics = credit_cfg.get("economics") or {}
    ref = _window_reference_billing_ct(annotated, idx, window, low_key=low_key, slot_allowed=allowed)
    cost = ref / max(0.01, efficiency) + safe_float(economics.get("battery_cost_ct_per_kwh"), 0.0) + safe_float(economics.get("safety_correction_ct_per_kwh"), 0.0)
    start = int(annotated[idx]["ts"])
    independent = _future_need(annotated, idx, projected, efficiency, horizon_end,
                               now_ms=start, cut_window_end_ts_ms=int(window["end_ts"]),
                               econ_cut_ct=cost, need_buffer_wh=buffer_wh,
                               future_cheap_credit=dict(credit_cfg, reference_billing_ct=ref,
                                                        capacity_only=True))
    # Ein späteres Fenster plant ohne den momentanen Anschlussrahmen.
    future_config = dict(config)
    future_config.pop("_market_grid_charge_room_w", None)
    job = _grid_charge_job_state(future_config,
                                annotated, idx, start, independent,
                                credit_cfg.get("capacity_wh"), efficiency,
                                slot_allowed=allowed, reserve=projected,
                                observed_charge_w=None, profile=profile)
    price_proof = _price_action_contract("grid_charge", annotated[idx], independent, True,
        int(window["end_ts"]))
    if not job.get("active") or not independent.get("energy_horizon_complete") or not price_proof.get("complete"):
        return dict(window, active=False, blocked_reason=job.get("blocked_reason") or "future_window_inputs_incomplete",
                    window_end_ts=int(window["end_ts"]))
    if str(profile.get("profile")) != "comfort":
        served = independent.get("grid_charge_served_slots") or []
        benefit_wh = sum(row["deficit_wh"] for row in served)
        benefit = sum(row["deficit_wh"] * row["billing_ct"] for row in served) / benefit_wh if benefit_wh > 0.001 else None
        if benefit is None or not _grid_price_profit_ok(ref, benefit, efficiency,
                safe_float(economics.get("battery_cost_ct_per_kwh"), 0.0),
                safe_float(economics.get("safety_correction_ct_per_kwh"), 0.0),
                safe_float(economics.get("profit_hold_ct_per_kwh"), 0.0),
                safe_float(economics.get("min_margin_pct"), 0.0)):
            return dict(window, active=False, window_end_ts=int(window["end_ts"]))
    job["binding_basis"] = "forecast"
    job["charge_efficiency"] = efficiency
    delivery_end = int(window["end_ts"]) - int(safe_float(job.get("safety_min"), 0.0) * 60000)
    return dict(job, delivery_end_ts=delivery_end, reference_billing_ct=round(ref, 4),
                basis="projected_executable")


def _future_need(
    annotated,
    start_idx,
    reserve,
    efficiency,
    required_energy_horizon_end_ts_ms,
    now_ms=None,
    hold_billing_floor_ct=None,
    cut_window_end_ts_ms=None,
    future_cheap_credit=None,
    econ_cut_ct=None,
    need_buffer_wh=0.0,
):
    # Drei optionale Mitführungen (Default = heutiges Verhalten, Rückgabe nur ergänzt):
    # cut_window_end_ts_ms -> Bestand am Fensterende ohne Netz (PV zuerst), future_cheap_credit -> Gutschrift des
    # nächsten nutzbaren günstigen Fensters (Bedarfshorizont), econ_cut_ct -> nur Fehlmengen mit Slotpreis >=
    # effektive Ladekosten. full_horizon_shortage_wh / energy_horizon_complete bleiben unverändert (48 h).
    policy_available_from_storage_wh = max(
        0.0,
        safe_float(
            reserve.get("policy_available_discharge_wh"),
            reserve.get("available_discharge_wh"),
        ),
    )
    hard_available_from_storage_wh = max(
        0.0,
        safe_float(
            reserve.get("hard_available_discharge_wh"),
            policy_available_from_storage_wh,
        ),
    )
    hard_usable_capacity_wh = max(
        hard_available_from_storage_wh,
        safe_float(
            reserve.get("hard_usable_capacity_wh"),
            hard_available_from_storage_wh,
        ),
    )
    pv_buffer_wh = 0.0
    future_deficit_wh = 0.0
    future_surplus_wh = 0.0
    high_deficit_wh = 0.0
    uncovered_high_deficit_wh = 0.0
    full_horizon_shortage_wh = 0.0
    horizon_energy_wh = min(hard_available_from_storage_wh, hard_usable_capacity_wh)
    policy_capacity_wh = max(0.0, safe_float(
        reserve.get("policy_usable_capacity_wh"),
        hard_usable_capacity_wh - max(
            0.0, hard_available_from_storage_wh - policy_available_from_storage_wh,
        ),
    ))
    policy_energy_wh = min(policy_available_from_storage_wh, policy_capacity_wh)
    held_energy_wh = policy_energy_wh
    hold_hard_energy_wh = horizon_energy_wh
    hold_hard_shortage_wh = 0.0
    economic_shift_need_wh = 0.0
    best_future_hold = None
    hold_energy_complete = True
    current = annotated[start_idx] if 0 <= start_idx < len(annotated) else {}
    # Der laufende Slot zählt beim Halten nur mit seiner verbleibenden Last.
    # Die bestehende Netzladebilanz über zukünftige Slots bleibt unverändert.
    if now_ms is not None and current:
        remaining = _clamp(
            (safe_float(current.get("end_ts"), 0.0) - now_ms)
            / max(1.0, safe_float(current.get("end_ts"), 0.0) - current["ts"]),
            0.0, 1.0,
        )
        policy_energy_wh = max(0.0, policy_energy_wh - current["deficit_wh"] * remaining)
        hold_hard_energy_wh = max(0.0, hold_hard_energy_wh - current["deficit_wh"] * remaining)
        current_surplus_wh = current["surplus_wh"] * remaining * max(0.01, efficiency)
        policy_energy_wh = min(policy_capacity_wh, policy_energy_wh + current_surplus_wh)
        held_energy_wh = min(policy_capacity_wh, held_energy_wh + current_surplus_wh)
        hold_hard_energy_wh = min(hard_usable_capacity_wh, hold_hard_energy_wh + current_surplus_wh)
        hold_energy_complete = bool(current.get("energy_inputs_complete"))
    energy_horizon_complete = True
    energy_horizon_reasons = []
    energy_horizon_slot_count = 0
    expected_start_ts = (
        safe_float(annotated[start_idx].get("end_ts"), 0.0)
        if 0 <= start_idx < len(annotated)
        else 0.0
    )
    energy_horizon_start_ts_ms = int(expected_start_ts)
    required_horizon_end_ts_ms = max(
        energy_horizon_start_ts_ms,
        int(safe_float(required_energy_horizon_end_ts_ms, 0.0)),
    )
    best_future_high = None
    best_future_high_deficit = None
    first_shortage_ts_ms = 0
    last_shortage_end_ts_ms = 0
    shortage_slot_count = 0
    price_prefix, price_horizon = _future_price_prefix(annotated, start_idx)
    price_prefix_timestamps = {
        int(safe_float(slot.get("ts"), 0.0))
        for slot in price_prefix
    }
    # Bedarfsspur (need_track) – dieselbe chronologische Bilanz wie horizon_energy_wh,
    # zusätzlich anteiliger laufender Slot, Fensterend-Schnitt, Folgefenster-Gutschrift und Preisliste der Fehlmengen.
    cut_ms = int(safe_float(cut_window_end_ts_ms, 0.0)) if cut_window_end_ts_ms is not None else 0
    credit_cfg = future_cheap_credit if isinstance(future_cheap_credit, dict) else {}
    need_track = bool(cut_ms > 0 or credit_cfg or econ_cut_ct is not None)
    # Bedarfsspur mit Vorzeichen relativ zum EP-Reserveboden. Liegt der Bestand
    # darunter, beginnt die Spur bei -Abstand: PV und Gutschriften füllen zuerst bis zum Boden, Entladung nur
    # oberhalb (_need_track_draw). Die 48-h-Bilanz (horizon_energy_wh) bleibt unverändert.
    floor_gap_now_wh = max(0.0, safe_float(reserve.get("hard_reserve_gap_wh"), 0.0)) if need_track else 0.0
    need_energy_wh = horizon_energy_wh - floor_gap_now_wh
    window_deficit_wh = 0.0
    window_pv_credit_wh = 0.0
    window_energy_complete = bool(current.get("energy_inputs_complete")) if current else False
    window_reached = False
    stock_end_nogrid_wh = None
    future_cheap_credit_wh = 0.0
    future_cheap_credit_total_wh = 0.0
    future_required_storage_projection_wh = 0.0
    need_horizon_end_ts = 0
    need_horizon_window_end_ts = 0.0
    uncovered_after_window = []
    served_deficit_slots = []
    # Im laufenden Preisfenster ist die Entladung gesperrt (das Haus bezieht zum
    # günstigen Preis) – die Fensterlast ist kein Bestandsabzug (nur Diagnose deficit_window_wh), die PV-Gutschrift
    # bleibt; ohne Fenster zählt der laufende Slot wie bisher. Zusätzlich eine Sollbestandsspur ab E0 = 0 hinter
    # dem Fensterende (required_*): benötigter Bestand am Fensterende, unabhängig vom heutigen Bestand.
    if need_track and now_ms is not None and current:
        current_remaining = _clamp(
            (safe_float(current.get("end_ts"), 0.0) - now_ms)
            / max(1.0, safe_float(current.get("end_ts"), 0.0) - current["ts"]),
            0.0, 1.0,
        )
        window_deficit_wh += current["deficit_wh"] * current_remaining
        current_credit_wh = current["surplus_wh"] * current_remaining * max(0.01, efficiency)
        window_pv_credit_wh += current_credit_wh
        if cut_ms <= 0:
            need_energy_wh = _need_track_draw(need_energy_wh, current["deficit_wh"] * current_remaining)
        need_energy_wh = min(hard_usable_capacity_wh, need_energy_wh + current_credit_wh)
    need_start_stock_wh = need_energy_wh
    required_energy_wh = 0.0
    required_track_active = bool(cut_ms <= 0)
    required_after_window = []
    credit_low_key = str(credit_cfg.get("low_key") or "is_low")
    credit_windows = {}
    credit_checked_until = cut_ms
    future_window_evidence = []
    credit_power_w = max(0.0, safe_float(credit_cfg.get("charge_power_w"), 0.0))
    credit_billing_cap_ct = safe_float(
        credit_cfg.get("reference_billing_ct", credit_cfg.get("current_billing_ct")), 0.0,
    ) * (
        1.0 + max(0.0, safe_float(credit_cfg.get("tolerance_pct"), 0.0)) / 100.0
    )
    capacity_only = credit_cfg.get("capacity_only") is True
    # Ohne vollständige Energieprognose entsteht auch keine Ladefähigkeit.
    # Ein fehlender Börsen-Preisschwanz bleibt dagegen ein normales Prefix-Ende.
    credit_inputs_complete = bool(current.get("energy_inputs_complete")
        and annotated and annotated[-1]["end_ts"] + 1000 >= required_horizon_end_ts_ms
        and all(row.get("energy_inputs_complete") and
                abs(row["ts"] - previous["end_ts"]) <= 1000
                for previous, row in zip(annotated[start_idx:], annotated[start_idx + 1:]))
        and not price_horizon.get("price_horizon_internal_gap"))

    for slot in annotated[start_idx + 1:]:
        energy_horizon_slot_count += 1
        slot_ts = safe_float(slot.get("ts"), 0.0)
        if expected_start_ts > 0.0 and slot_ts > expected_start_ts + 1000.0:
            energy_horizon_complete = False
            if "energy_horizon_gap" not in energy_horizon_reasons:
                energy_horizon_reasons.append("energy_horizon_gap")
        expected_start_ts = safe_float(slot.get("end_ts"), slot_ts + SLOT_MS)
        slot_end_ts_for_need = expected_start_ts  # Bedarfsspur
        if not bool(slot.get("energy_inputs_complete")):
            energy_horizon_complete = False
            for reason in slot.get("energy_input_reasons") or ["energy_inputs_incomplete"]:
                if reason not in energy_horizon_reasons:
                    energy_horizon_reasons.append(reason)

        future_deficit_wh += slot["deficit_wh"]
        future_surplus_wh += slot["surplus_wh"]
        slot_has_bound_price = (
            int(safe_float(slot.get("ts"), 0.0))
            in price_prefix_timestamps
        )
        hold_energy_complete = bool(hold_energy_complete and energy_horizon_complete)
        hold_hard_slot_shortage_wh = max(0.0, slot["deficit_wh"] - hold_hard_energy_wh)
        hold_hard_energy_wh = min(hard_usable_capacity_wh, max(
            0.0, hold_hard_energy_wh - slot["deficit_wh"],
        ) + slot["surplus_wh"] * max(0.01, efficiency))
        # Beide Vorräte beachten alle Hauslasten und dieselbe rechtzeitige PV.
        # Der Vergleichsvorrat wird nur vor teuren Lastslots erhalten. Eine
        # spätere Vollladung begrenzt ihn ebenso; PV-Spill erzeugt keinen Nutzen.
        policy_shortage_wh = max(0.0, slot["deficit_wh"] - policy_energy_wh)
        policy_energy_wh = max(0.0, policy_energy_wh - slot["deficit_wh"])
        if (
            slot["is_high"]
            and slot_has_bound_price
            and (hold_billing_floor_ct is None or slot["billing_ct"] >= hold_billing_floor_ct)
        ):
            held_shortage_wh = max(0.0, slot["deficit_wh"] - held_energy_wh)
            held_energy_wh = max(0.0, held_energy_wh - slot["deficit_wh"])
            avoidable_wh = max(0.0, policy_shortage_wh - held_shortage_wh)
            if (
                hold_energy_complete
                and avoidable_wh > 0.001
            ):
                economic_shift_need_wh += avoidable_wh
                hold_hard_shortage_wh += hold_hard_slot_shortage_wh
                if best_future_hold is None or slot["billing_ct"] > best_future_hold["billing_ct"]:
                    best_future_hold = slot
        if slot["surplus_wh"] > 0.0:
            added_wh = slot["surplus_wh"] * max(0.01, efficiency)
            policy_energy_wh = min(policy_capacity_wh, policy_energy_wh + added_wh)
            held_energy_wh = min(policy_capacity_wh, held_energy_wh + added_wh)
        if slot_has_bound_price:
            if (
                best_future_high is None
                or slot["billing_ct"] > best_future_high["billing_ct"]
            ):
                best_future_high = slot
            if (
                slot["deficit_wh"] > 0.0
                and (
                    best_future_high_deficit is None
                    or slot["billing_ct"] > best_future_high_deficit["billing_ct"]
                )
            ):
                best_future_high_deficit = slot

            if slot["is_high"] and slot["deficit_wh"] > 0.0:
                high_deficit_wh += slot["deficit_wh"]
                covered_by_pv = min(pv_buffer_wh, slot["deficit_wh"])
                pv_buffer_wh -= covered_by_pv
                uncovered_high_deficit_wh += max(
                    0.0,
                    slot["deficit_wh"] - covered_by_pv,
                )
            if slot["surplus_wh"] > 0.0:
                pv_buffer_wh += (
                    slot["surplus_wh"] * max(0.01, efficiency)
                )

        if slot["deficit_wh"] > 0.0:
            covered_from_horizon = min(horizon_energy_wh, slot["deficit_wh"])
            horizon_energy_wh -= covered_from_horizon
            slot_shortage_wh = max(
                0.0,
                slot["deficit_wh"] - covered_from_horizon,
            )
            full_horizon_shortage_wh += slot_shortage_wh
            if slot_shortage_wh > 0.001:
                shortage_slot_count += 1
                if first_shortage_ts_ms <= 0:
                    first_shortage_ts_ms = int(
                        safe_float(slot.get("ts"), 0.0)
                    )
                last_shortage_end_ts_ms = int(
                    safe_float(slot.get("end_ts"), 0.0)
                )
        elif slot["surplus_wh"] > 0.0:
            horizon_energy_wh = min(
                hard_usable_capacity_wh,
                horizon_energy_wh + slot["surplus_wh"] * max(0.01, efficiency),
            )

        if need_track:
            # Bedarfsspur. Fensterend-Schnitt vor dem ersten Slot nach dem Fenster;
            # Fehlmengen innerhalb des Fensters sind kein Jobbedarf (Entladung ist dort gesperrt, das Haus bezieht
            # zum günstigen Preis); danach Gutschrift jedes späteren nutzbaren günstigen Slots in chronologischer
            # Reihenfolge, je Slot gedeckelt auf P_phys·h·η und freie Kapazität (future_cheap_grid_credit_wh zählt nur
            # das nächste Fenster, _total alle). Ohne bekannte Ladeleistung entsteht keine Gutschrift (fehlende Daten
            # ≠ Entlastung); ungebundene Preise zählen nie als Fenster.
            in_window = bool(cut_ms > 0 and slot_end_ts_for_need <= cut_ms + 1000.0)
            if cut_ms > 0 and not in_window and stock_end_nogrid_wh is None:
                stock_end_nogrid_wh = need_energy_wh
                window_reached = True
            if in_window:
                window_energy_complete = bool(window_energy_complete and slot.get("energy_inputs_complete"))
                window_deficit_wh += slot["deficit_wh"]
            # Sollbestand: Ladefähigkeit unabhängig von Marge und Mindestjob.
            # Bestand: nur der ausführbare Auftrag. Im inneren Nachweis werden
            # ausschließlich Ladefähigkeiten verwendet; keine rekursiven Nachweise.
            if credit_cfg and credit_inputs_complete and not in_window and slot_ts >= credit_checked_until:
                idx = start_idx + energy_horizon_slot_count
                window, _allowed = _future_charge_window(
                    annotated, idx, credit_cfg, credit_billing_cap_ct, price_prefix_timestamps)
                credit_checked_until = int(window.get("end_ts") or slot_end_ts_for_need)
                if window:
                    proof = {} if capacity_only else _executable_future_window(
                        annotated, idx, reserve, efficiency, required_horizon_end_ts_ms,
                        credit_cfg, credit_billing_cap_ct, price_prefix_timestamps,
                        need_energy_wh, need_buffer_wh,
                    )
                    if proof.get("active"):
                        future_window_evidence.append(proof)
                    energy_left = safe_float(proof.get("job_grid_wh"), 0.0) * efficiency
                    safety_min = max(0.0, safe_float((credit_cfg.get("config") or {}).get(
                        "market_late_fill_safety_min"), DEFAULT_LATE_FILL_SAFETY_MIN))
                    delivery_end = int(window["end_ts"]) - int(safety_min * 60000)
                    for row in annotated[idx:]:
                        row_ts = int(row["ts"])
                        if row_ts >= int(window["end_ts"]):
                            break
                        hours = max(0.0, (min(int(row["end_ts"]), delivery_end) - row_ts) / 3600000.0)
                        capacity_wh = credit_power_w * hours * efficiency
                        amount = capacity_wh if capacity_only else min(energy_left, capacity_wh)
                        credit_windows[row_ts] = (amount, proof, capacity_wh)
                        energy_left -= amount
            credit_entry = credit_windows.get(int(slot_ts))
            required_cheap_slot = bool(credit_entry)
            cheap_slot = bool(credit_entry and (capacity_only or credit_entry[1].get("active")))
            slot_billing_for_need = (
                safe_float(slot.get("billing_ct"), 0.0)
                if (slot_has_bound_price and slot.get("billing_ct") is not None)
                else None
            )
            # Im laufenden Fenster und in einem nutzbaren günstigen Folgeslot bezieht das Haus günstig aus dem
            # Netz (Entladung gesperrt): kein Abzug vom Bestand, keine Fehlmenge; im Folgeslot Gutschrift.
            if cheap_slot or in_window:
                need_uncovered_wh = 0.0
            else:
                # Unter dem Boden keine Entladung (volle Slotlast ist Fehlmenge).
                need_uncovered_wh = max(0.0, slot["deficit_wh"] - max(0.0, need_energy_wh))
                need_energy_wh = _need_track_draw(need_energy_wh, slot["deficit_wh"])
            need_added_wh = slot["surplus_wh"] * max(0.01, efficiency)
            if in_window:
                window_pv_credit_wh += need_added_wh
            need_energy_wh = min(hard_usable_capacity_wh, need_energy_wh + need_added_wh)
            if need_uncovered_wh > 0.001 and not in_window:
                uncovered_after_window.append((need_uncovered_wh, slot_billing_for_need))
                if slot_billing_for_need is not None and (econ_cut_ct is None or slot_billing_for_need + 0.001 >= econ_cut_ct):
                    served_deficit_slots.append({"start_ts": int(slot_ts), "end_ts": int(slot_end_ts_for_need),
                        "deficit_wh": round(need_uncovered_wh, 3), "billing_ct": slot_billing_for_need})
            # Sollbestandsspur ab E0 = 0 hinter dem Fensterende (ohne Fenster: ab jetzt), dieselben Regeln.
            if not in_window:
                required_track_active = True
            if required_track_active:
                if required_cheap_slot:
                    required_uncovered_wh = 0.0
                else:
                    required_uncovered_wh = max(0.0, slot["deficit_wh"] - required_energy_wh)
                    required_energy_wh = max(0.0, required_energy_wh - slot["deficit_wh"])
                required_energy_wh = min(hard_usable_capacity_wh, required_energy_wh + need_added_wh)
                if required_uncovered_wh > 0.001:
                    required_after_window.append((required_uncovered_wh, slot_billing_for_need))
            if required_cheap_slot:
                if need_horizon_end_ts <= 0:
                    need_horizon_end_ts = int(safe_float(slot.get("ts"), 0.0))
                    need_horizon_window_end_ts = slot_end_ts_for_need
                in_next_window = bool(safe_float(slot.get("ts"), 0.0) <= need_horizon_window_end_ts + 1000.0)
                if in_next_window:
                    need_horizon_window_end_ts = max(need_horizon_window_end_ts, slot_end_ts_for_need)
                if credit_power_w >= 300.0:
                    slot_credit_cap_wh = credit_entry[0] if cheap_slot else 0.0
                    credit_wh = min(
                        max(0.0, hard_usable_capacity_wh - need_energy_wh),
                        slot_credit_cap_wh,
                    )
                    need_energy_wh = min(hard_usable_capacity_wh, need_energy_wh + credit_wh)
                    future_cheap_credit_total_wh += credit_wh
                    if in_next_window:
                        future_cheap_credit_wh += credit_wh
                    if required_track_active:
                        projected_credit_wh = min(
                            max(0.0, hard_usable_capacity_wh - required_energy_wh), credit_entry[2],
                        )
                        required_energy_wh = min(hard_usable_capacity_wh, required_energy_wh + projected_credit_wh)
                        future_required_storage_projection_wh += projected_credit_wh

    if energy_horizon_slot_count <= 0:
        energy_horizon_complete = False
        energy_horizon_reasons.append("energy_horizon_empty")

    actual_horizon_end_ts_ms = int(expected_start_ts)
    if actual_horizon_end_ts_ms + 1000 < required_horizon_end_ts_ms:
        energy_horizon_complete = False
        if "energy_horizon_tail_missing" not in energy_horizon_reasons:
            energy_horizon_reasons.append("energy_horizon_tail_missing")

    full_horizon_shortage_wh = max(0.0, full_horizon_shortage_wh)
    need_track_result = {}
    if need_track:
        # Fenster reicht bis zum Horizontende -> Schnitt am Ende; fehlt der Horizont bis
        # zum Fensterende, gilt die Fensterprognose als unvollständig (fail-closed für den Komfort-Job).
        if cut_ms > 0 and stock_end_nogrid_wh is None:
            stock_end_nogrid_wh = need_energy_wh
            window_reached = bool(actual_horizon_end_ts_ms + 1000 >= cut_ms)
        if cut_ms > 0 and not window_reached:
            window_energy_complete = False
        uncovered_total_wh = sum(wh for wh, _ct in uncovered_after_window)
        if econ_cut_ct is None:
            job_econ_wh = sum(wh for wh, ct in uncovered_after_window if ct is not None)
        else:
            job_econ_wh = sum(
                wh for wh, ct in uncovered_after_window
                if ct is not None and ct + 0.001 >= safe_float(econ_cut_ct, 0.0)
            )
        # Sollbestand am Fensterende R = min(hard_usable, Bedarf ab E0 = 0
        # (econ_cut) + Puffer); Bedarf jetzt = max(0, R − Bestand am Fensterende ohne Netz), gedeckelt auf die
        # 48-h-Fehlmenge + Puffer (die 48-h-Bilanz bleibt die Zulassung, die Puffer bleiben Teil des
        # Sollbestands). Puffer gehören zum Sollbestand, nicht zum Job: Ziel und Job bleiben unter Replan
        # invariant, der Fertig-Latch greift am Ziel (kein Wandern mit dem SoC).
        required_total_wh = sum(wh for wh, _ct in required_after_window)
        if econ_cut_ct is None:
            required_econ_wh = sum(wh for wh, ct in required_after_window if ct is not None)
        else:
            required_econ_wh = sum(
                wh for wh, ct in required_after_window
                if ct is not None and ct + 0.001 >= safe_float(econ_cut_ct, 0.0)
            )
        required_stock_raw_wh = required_econ_wh + max(0.0, safe_float(need_buffer_wh, 0.0))
        required_stock_wh = min(hard_usable_capacity_wh, required_stock_raw_wh)
        need_reference_stock_wh = stock_end_nogrid_wh if cut_ms > 0 else need_start_stock_wh
        # Bezug mit Vorzeichen. Bedarf oberhalb des Bodens wie bisher (Deckel 48-h-
        # Fehlmenge + Puffer, erweitert um den heutigen Abstand, den die geklammerte 48-h-Bilanz nicht kennt);
        # besteht Bedarf, gehört die Auffüllung bis zum Boden zum Job (physisch nötig, sonst wandert das Ziel mit
        # dem SoC). Ohne Bedarf oberhalb des Bodens entsteht kein Job allein für den Boden.
        need_reference_signed_wh = safe_float(need_reference_stock_wh, 0.0)
        floor_gap_end_wh = max(0.0, -need_reference_signed_wh)
        need_above_floor_wh = min(
            max(0.0, required_stock_wh - max(0.0, need_reference_signed_wh)),
            full_horizon_shortage_wh + max(0.0, safe_float(need_buffer_wh, 0.0)) + floor_gap_now_wh,
        )
        need_now_wh = need_above_floor_wh + (floor_gap_end_wh if need_above_floor_wh > 0.001 else 0.0)
        need_track_result = {
            "required_after_window_wh": round(required_total_wh, 0),
            "required_after_window_econ_wh": round(required_econ_wh, 0),
            "required_stock_wh": round(required_stock_wh, 0),
            "required_stock_capped": bool(required_stock_raw_wh > hard_usable_capacity_wh + 0.001),
            "stock_end_nogrid_wh": round(max(0.0, stock_end_nogrid_wh or 0.0), 0) if cut_ms > 0 else None,
            "window_energy_complete": bool(window_energy_complete) if cut_ms > 0 else None,
            "pv_credit_window_wh": round(window_pv_credit_wh, 0),
            "deficit_window_wh": round(window_deficit_wh, 0),
            "future_cheap_grid_credit_wh": round(future_cheap_credit_wh, 0),
            "future_cheap_grid_credit_total_wh": round(future_cheap_credit_total_wh, 0),
            "future_grid_window_evidence": future_window_evidence,
            "future_required_storage_projection_wh": round(future_required_storage_projection_wh, 3),
            "grid_charge_served_slots": served_deficit_slots,
            "need_horizon_window_end_ts": int(need_horizon_window_end_ts),
            "need_horizon_end_ts": int(need_horizon_end_ts),
            "need_horizon_source": "next_low_window" if need_horizon_end_ts > 0 else "price_prefix_end",
            "uncovered_after_window_wh": round(uncovered_total_wh, 0),
            "job_econ_wh": round(job_econ_wh, 0),
            "econ_cut_ct": round(safe_float(econ_cut_ct, 0.0), 2) if econ_cut_ct is not None else None,
            "need_buffer_wh": round(max(0.0, safe_float(need_buffer_wh, 0.0)), 0),
            "grid_charge_need_now_wh": round(max(0.0, need_now_wh), 0),
            # Abstand unter dem EP-Reserveboden jetzt / am Fensterende, Bedarf oberhalb
            # des Bodens (stock_end_nogrid_wh bleibt der Bestand oberhalb des Bodens).
            "floor_gap_now_wh": round(floor_gap_now_wh, 0),
            "floor_gap_end_wh": round(floor_gap_end_wh, 0),
            "grid_charge_need_above_floor_wh": round(need_above_floor_wh, 0),
        }
    return {
        "future_deficit_wh": round(future_deficit_wh, 0),
        "future_pv_surplus_wh": round(future_surplus_wh, 0),
        "future_high_deficit_wh": round(high_deficit_wh, 0),
        "future_high_deficit_uncovered_by_pv_wh": round(uncovered_high_deficit_wh, 0),
        "available_discharge_wh": round(policy_available_from_storage_wh, 0),
        "policy_available_discharge_wh": round(policy_available_from_storage_wh, 0),
        "hard_available_discharge_wh": round(hard_available_from_storage_wh, 0),
        "hard_usable_capacity_wh": round(hard_usable_capacity_wh, 0),
        "economic_shift_need_wh": round(economic_shift_need_wh, 0),
        "best_future_hold_billing_ct": best_future_hold["billing_ct"] if best_future_hold else None,
        "best_future_hold_end_ts": int((best_future_hold or {}).get("end_ts", 0)),
        "hold_hard_high_shortage_wh": round(hold_hard_shortage_wh, 0),
        "full_horizon_shortage_wh": round(full_horizon_shortage_wh, 0),
        "grid_charge_need_wh": round(full_horizon_shortage_wh, 0),
        "energy_horizon_complete": bool(energy_horizon_complete),
        "energy_horizon_reasons": list(energy_horizon_reasons),
        "energy_horizon_slot_count": int(energy_horizon_slot_count),
        "energy_horizon_start_ts_ms": energy_horizon_start_ts_ms,
        "energy_horizon_actual_end_ts_ms": actual_horizon_end_ts_ms,
        "energy_horizon_required_end_ts_ms": required_horizon_end_ts_ms,
        **price_horizon,
        "first_shortage_ts_ms": first_shortage_ts_ms,
        "last_shortage_end_ts_ms": last_shortage_end_ts_ms,
        "shortage_slot_count": shortage_slot_count,
        "energy_horizon_end_wh": round(horizon_energy_wh, 0),
        **need_track_result,
        "best_future_high_billing_ct": (
            round(
                safe_float(
                    (
                        best_future_high_deficit
                        or best_future_high
                        or {}
                    ).get("billing_ct"),
                    0.0,
                ),
                2,
            )
            if best_future_high_deficit or best_future_high
            else None
        ),
        "best_future_high_ts": int((best_future_high_deficit or best_future_high or {}).get("ts", 0) or 0),
        "best_future_high_end_ts": int(
            (
                best_future_high_deficit
                or best_future_high
                or {}
            ).get("end_ts", 0)
            or 0
        ),
    }


def _hold_replacement_sources(annotated, current_idx, need_pass, economics, efficiency,
                              planning_charge_power_w, charge_limit_w, *, comfort_profile=False, need_buffer_wh=0.0):
    """Bindet ausschließlich startfähige, günstigere Nachladungen an ihre Lieferzeit."""
    result = {"slots": {}, "windows": [], "reason": "no_executable_window"}
    current = annotated[current_idx]
    if not current.get("price_inputs_complete"):
        result["reason"] = "current_price_incomplete"
        return result
    if not need_pass.get("energy_horizon_complete") or not need_pass.get("price_horizon_complete"):
        result["reason"] = "replacement_horizon_incomplete"
        return result
    battery_cost = safe_float(economics.get("battery_cost_ct_per_kwh"), 0.0)
    safety = safe_float(economics.get("safety_correction_ct_per_kwh"), 0.0)
    for proof in need_pass.get("future_grid_window_evidence") or []:
        if proof.get("active") is not True:
            continue
        ref = _finite_float(proof.get("reference_billing_ct"), None)
        if ref is None:
            continue
        if not _grid_price_profit_ok(ref, current["billing_ct"], efficiency, battery_cost, safety,
                safe_float(economics.get("profit_hold_ct_per_kwh"), 0.0),
                safe_float(economics.get("min_margin_pct"), 0.0)):
            result["reason"] = "replacement_not_cheaper"
            continue
        cost = ref / max(0.01, efficiency) + battery_cost + safety
        offered_wh = max(0.0, safe_float(proof.get("job_grid_wh"), 0.0)) * efficiency
        buffer_wh = 0.0 if comfort_profile else min(offered_wh, max(0.0, safe_float(need_buffer_wh, 0.0)))
        left = max(0.0, offered_wh - buffer_wh)
        window_end = int(safe_float(proof.get("window_end_ts"), 0.0))
        window_start = int(safe_float(proof.get("window_start_ts"), 0.0))
        total = 0.0
        rows = [dict(start_ts_ms=int(row["ts"]), end_ts_ms=int(row["end_ts"]),
            base_power_w=float(row["surplus_wh"]) / ((row["end_ts"]-row["ts"])/3600000.0))
            for row in annotated[current_idx+1:] if window_start <= row["ts"] < window_end]
        for segment in market_charge_projection(proof, rows, charge_cap_w=charge_limit_w):
            ts = segment["row_start_ts_ms"]
            amount = min(left, segment["grid_wh"] * efficiency)
            if amount <= 0.001:
                continue
            result["slots"].setdefault(ts, []).append({
                "amount_wh": amount, "cost_ct": cost, "window_end_ts": window_end,
            })
            left -= amount
            total += amount
        if total > 0.001:
            result["windows"].append({"window_end_ts": window_end,
                "replacement_wh": round(total, 3), "replacement_cost_ct": round(cost, 4),
                "buffer_wh": round(buffer_wh, 3)})
    if result["windows"]:
        result["reason"] = "executable_cheaper_replacement"
    return result


def _hold_horizon_allocation(annotated, current_idx, reserve, efficiency, now_ms,
                             charge_limit_w=None, discharge_limit_w=None, replacement_sources=None):
    """Verteilt vorhandene Energie und rechtzeitige PV nach Bezugskosten.

    Min-Cost-Max-Flow auf einem zeitgerichteten Speichernetz: erst möglichst
    viel prognostizierten Bedarf decken, dann die vermiedenen Bezugskosten
    maximieren. Nachgewiesenes Nachladen zählt erst ab seinem Lieferzeitpunkt
    zu seinen Ersatzkosten; keine neue Reserve und keine Geräteausgänge.
    Die Ladekurve ist ein Ladeziel; die Hausversorgung verwendet ausschließlich
    den Bestand oberhalb der bereits gebundenen harten Reserve.
    """
    from collections import deque
    from math import isfinite

    # Die Slots dienen nur der Anzeige. Sie gehen mit dem Marktplan in die Plankennung ein; neue Slots entstehen
    # nur mit einer neuen Plangeneration, deren Kennung sich über den Erzeugungszeitpunkt ohnehin ändert.
    diagnostics = ({
        "replacement_total_wh": round(sum(row["replacement_wh"] for row in replacement_sources["windows"]), 3),
        "replacement_windows": [dict(window, slots=[
            {"start_ts": int(row["ts"]), "end_ts": int(row["end_ts"]),
             "amount_wh": entry["amount_wh"]}
            for row in annotated[current_idx + 1:]
            for entry in replacement_sources["slots"].get(int(row["ts"]), [])
            if entry["window_end_ts"] == window["window_end_ts"]
        ]) for window in replacement_sources["windows"]],
        "buffer_wh": round(sum(row.get("buffer_wh", 0.0) for row in replacement_sources["windows"]), 3),
        "replacement_reason": replacement_sources["reason"],
    } if replacement_sources is not None else {})
    eps = 1e-6
    current = annotated[current_idx]
    prefix, _quality = _future_price_prefix(annotated, current_idx)
    rows = [current] + prefix
    if len(rows) < 2 or len(rows) > 193:
        return {"valid": False, "reason": "hold_horizon_unavailable", **diagnostics}
    expected = current["ts"]
    for row in rows:
        if (not row.get("energy_inputs_complete") or not row.get("price_inputs_complete")
                or abs(row["ts"] - expected) > 1000):
            return {"valid": False, "reason": "hold_horizon_inputs_incomplete", **diagnostics}
        expected = row["end_ts"]
    capacity = max(0.0, safe_float(reserve.get("hard_usable_capacity_wh"), 0))
    available = min(capacity, max(0.0, safe_float(reserve.get("hard_available_discharge_wh"), 0)))
    flow_available = available
    remaining = _clamp((current["end_ts"] - now_ms) / max(1, current["end_ts"] - current["ts"]), 0, 1)
    loads = [float(row["deficit_wh"]) * (remaining if i == 0 else 1) for i, row in enumerate(rows)]
    pv = [float(row["surplus_wh"]) * efficiency * (remaining if i == 0 else 1) for i, row in enumerate(rows)]
    prices = [float(row["billing_ct"]) for row in rows]

    hours = [(row["end_ts"] - (now_ms if i == 0 else row["ts"])) / 3600000
             for i, row in enumerate(rows)]
    numbers = [capacity, available, efficiency, *loads, *pv, *prices, *hours]
    numbers += [v for v in (charge_limit_w, discharge_limit_w) if v is not None]
    if (not all(isfinite(float(v)) for v in numbers) or not 0 < efficiency <= 1
            or any(v < 0 for v in loads + pv) or any(v <= 0 for v in hours)
            or any(loads[i] > eps and pv[i] > eps for i in range(len(rows)))
            or any(v is not None and v < 0 for v in (charge_limit_w, discharge_limit_w))):
        return {"valid": False, "reason": "hold_horizon_inputs_invalid", **diagnostics}
    if charge_limit_w is not None:
        pv = [min(value, charge_limit_w * hours[i] * efficiency) for i, value in enumerate(pv)]
    demand_caps = [min(value, discharge_limit_w * hours[i]) if discharge_limit_w is not None else value
                   for i, value in enumerate(loads)]

    def allocate(initial, demands):
        count = len(rows)
        source, sink = count, count + 1
        graph = [[] for _ in range(count + 2)]
        def edge(u, v, cap, cost):
            forward = [v, len(graph[v]), max(0.0, cap), cost]
            reverse = [u, len(graph[u]), 0.0, -cost]
            graph[u].append(forward); graph[v].append(reverse)
            return forward
        edge(source, 0, initial, 0.0)
        sinks = []
        for i in range(count):
            edge(source, i, pv[i], 0.0)
            if i >= 1 and replacement_sources:
                for replacement in replacement_sources["slots"].get(int(rows[i]["ts"]), []):
                    edge(source, i, replacement["amount_wh"], replacement["cost_ct"])
            sinks.append(edge(i, sink, demands[i], -prices[i]))
            if i + 1 < count:
                edge(i, i + 1, capacity, 0.0)
        # Kürzeste augmentierende Wege; Rückkanten erlauben die Korrektur
        # früherer Zuteilungen, statt Energie beim ersten Bedarf zu verbrauchen.
        for _ in range(4 * count * count + 1):
            distance = [float('inf')] * len(graph)
            parents = [None] * len(graph)
            distance[source] = 0.0
            queue = deque([source]); queued = {source}
            relaxations = 0
            while queue:
                u = queue.popleft(); queued.remove(u)
                for j, e in enumerate(graph[u]):
                    if e[2] > eps and distance[e[0]] > distance[u] + e[3] + eps:
                        relaxations += 1
                        if relaxations > 8 * len(graph) ** 3:
                            raise ValueError("hold_horizon_path_limit")
                        distance[e[0]] = distance[u] + e[3]
                        parents[e[0]] = (u, j)
                        if e[0] not in queued:
                            queue.append(e[0]); queued.add(e[0])
            if parents[sink] is None:
                delivered = [max(0.0, demands[i] - sinks[i][2]) for i in range(count)]
                return delivered
            amount = float('inf'); node = sink
            while node != source:
                u, j = parents[node]; amount = min(amount, graph[u][j][2]); node = u
            node = sink
            while node != source:
                u, j = parents[node]; e = graph[u][j]
                e[2] -= amount; graph[node][e[1]][2] += amount; node = u
        raise ValueError("hold_horizon_iteration_limit")

    try:
        supplied = allocate(flow_available, demand_caps)
        automatic_now = min(flow_available, demand_caps[0])
        forced_loads = list(demand_caps); forced_loads[0] -= automatic_now
        forced = allocate(flow_available - automatic_now, forced_loads)
    except ValueError as exc:
        return {"valid": False, "reason": str(exc), **diagnostics}
    forced[0] += automatic_now
    hold_wh = max(0.0, automatic_now - supplied[0])
    saving_ct = sum((supplied[i] - forced[i]) * prices[i] / 1000 for i in range(len(rows)))
    benefit_price = prices[0] + saving_ct * 1000 / hold_wh if hold_wh > eps else prices[0]
    baseline_missing = max(0.0, sum(loads) - sum(forced))
    end_ts = int(current["end_ts"])
    if demand_caps[0] > eps and hold_wh > eps:
        # Zeitanteil statt neuer dynamischer Leistungsregister: vorhandene
        # Entladesperre für die benötigte Energiemenge, danach wieder AUTO.
        end_ts = int(min(current["end_ts"], now_ms + (current["end_ts"] - now_ms) * hold_wh / demand_caps[0]))
    schedule = [{"start_ts": int(row["ts"]), "end_ts": int(row["end_ts"]),
                 "billing_ct": prices[i], "load_wh": round(loads[i], 3),
                 "battery_pv_supply_wh": round(supplied[i], 3),
                 "grid_wh": round(max(0.0, loads[i] - supplied[i]), 3)} for i, row in enumerate(rows)]
    used_future = [i for i in range(1, len(rows)) if supplied[i] > forced[i] + eps]
    return {"valid": True, "reason": "chronological_cost_allocation",
            "schema_version": "storage_hold_horizon_v1", "reserve_source": "physical_reserve",
            "available_wh": round(available, 3), "hold_wh": round(hold_wh, 3),
            "saving_ct": round(max(0.0, saving_ct), 6), "benefit_price_ct": benefit_price,
            "hold_end_ts": end_ts, "needed_end_ts": int(rows[max(used_future)]["end_ts"]) if used_future else end_ts,
            "baseline_uncovered_wh": round(baseline_missing, 3), "schedule": schedule, **diagnostics}


def _hold_profit_check(allocation, billing_ct, economics):
    """Halteentscheidung für die Startviertelstunde eines gültigen Flusslaufs: eine Stelle für den Haltevertrag
    des Planers und für die Vorschau. Rückgabe (Nutzenpreis, Abstand, Marge, Halten lohnt)."""
    hold_wh = safe_float(allocation.get("hold_wh"), 0.0)
    hold_benefit = safe_float(allocation.get("benefit_price_ct"), billing_ct)
    hold_cost = billing_ct + economics["safety_correction_ct_per_kwh"]
    hold_spread = hold_benefit - hold_cost
    hold_margin = hold_spread / max(1.0, abs(hold_cost)) * 100.0
    return hold_benefit, hold_spread, hold_margin, bool(
        hold_wh > 0.001
        and allocation.get("saving_ct", 0) > 0.000001
        and hold_benefit > billing_ct
        and hold_spread >= economics["profit_hold_ct_per_kwh"]
        and hold_margin >= economics["margin_hold_pct"])


HOLD_PREVIEW_SCHEMA = "market_hold_preview_v1"


def _hold_preview(annotated, current_idx, reserve, efficiency, now_ms, *, first_flow, need_pass, economics,
                  planning_charge_power_w, charge_limit_w, discharge_limit_w, comfort_profile, need_buffer_wh,
                  credit_cfg, required_end_ts_ms, active_job, active_target_soc_pct, contract_action,
                  hold_released, capacity_wh):
    """Gemeinsamer Ablauf aus Haltefahrplan und Nachladeplan, nur für die Anzeige.

    Liest die bereits getroffene Entscheidung und rechnet abschnittsweise weiter: Haltefahrplan bis zum
    nächsten belegten Nachladefenster, dort den Fensterauftrag mit dem dann erreichten Bestand neu
    nachgewiesen, ab dem Fensterende ein neuer Flusslauf mit dem Bestand nach dem Laden und der
    Ersatzprüfung zum Preis der Startviertelstunde des Abschnitts. Bestände in Wh relativ zum
    EP-Reserveboden. Fehlende Eingaben beenden den Ablauf als unbekannt; kein Ersatzwert.
    """
    preview = {"schema_version": HOLD_PREVIEW_SCHEMA, "complete": False, "reason": None,
               "start_ts": int(now_ms), "end_ts": int(now_ms), "hold_released": bool(hold_released),
               "slots": [], "windows": [], "sections": []}
    try:
        return _hold_preview_build(preview, annotated, current_idx, reserve, efficiency, now_ms,
            first_flow, need_pass, economics, planning_charge_power_w, charge_limit_w, discharge_limit_w,
            comfort_profile, need_buffer_wh, credit_cfg, required_end_ts_ms, active_job,
            active_target_soc_pct, contract_action, hold_released, capacity_wh)
    except (ValueError, TypeError, LookupError, AttributeError, ArithmeticError) as exc:
        # Die Vorschau ist nur Anzeige: Ein Fehler hier darf den Planlauf und seine Entscheidung nie abbrechen.
        preview.update(complete=False, reason="hold_preview_failed", error=type(exc).__name__, slots=[], windows=[],
                       sections=[], end_ts=int(now_ms))
        return preview


def _hold_preview_build(preview, annotated, current_idx, reserve, efficiency, now_ms, first_flow, need_pass,
                        economics, planning_charge_power_w, charge_limit_w, discharge_limit_w, comfort_profile,
                        need_buffer_wh, credit_cfg, required_end_ts_ms, active_job, active_target_soc_pct,
                        contract_action, hold_released, capacity_wh):
    eps = 1e-6
    usable = max(0.0, safe_float(reserve.get("hard_usable_capacity_wh"), 0.0))
    floor_pct = safe_float(reserve.get("configured_reserve_floor_soc_pct"), 0.0)
    stock = (max(0.0, safe_float(reserve.get("hard_available_discharge_wh"), 0.0))
             - max(0.0, safe_float(reserve.get("hard_reserve_gap_wh"), 0.0)))
    by_ts = {int(row["ts"]): i for i, row in enumerate(annotated)}
    evidence = [proof for proof in need_pass.get("future_grid_window_evidence") or []
                if isinstance(proof, dict) and proof.get("active") is True
                and proof.get("basis") == "projected_executable"]
    # Belegte Fenster in zeitlicher Folge: der laufende Netzladeauftrag des Vertrags, danach die belegten späteren.
    windows = []
    taken_end = 0
    if active_job:
        windows.append(("active", active_job))
        taken_end = int(active_job["window_end_ts"])
    for proof in sorted(evidence, key=lambda item: int(item["window_start_ts"])):
        if int(proof["window_start_ts"]) >= taken_end:
            windows.append(("future", proof))
            taken_end = int(proof["window_end_ts"])
    price_prefix, price_quality = _future_price_prefix(annotated, current_idx)
    price_timestamps = {int(safe_float(slot.get("ts"), 0.0)) for slot in price_prefix}
    billing_cap_ct = safe_float(credit_cfg.get("reference_billing_ct", credit_cfg.get("current_billing_ct")), 0.0) * (
        1.0 + max(0.0, safe_float(credit_cfg.get("tolerance_pct"), 0.0)) / 100.0)
    required_end = max(int(annotated[current_idx]["end_ts"]), int(safe_float(required_end_ts_ms, 0.0)))
    consumed = set()

    def flow_from(idx, start_ms):
        # Ersatzquellen mit dem Preis der Startviertelstunde dieses Abschnitts, ohne verbrauchte Fenster.
        sources = _hold_replacement_sources(
            annotated, idx, dict(need_pass, future_grid_window_evidence=[
                proof for proof in evidence if int(proof["window_end_ts"]) not in consumed]),
            economics, efficiency, planning_charge_power_w, charge_limit_w,
            comfort_profile=comfort_profile, need_buffer_wh=need_buffer_wh)
        return _hold_horizon_allocation(
            annotated, idx, dict(reserve, hard_available_discharge_wh=max(0.0, stock)), efficiency, start_ms,
            charge_limit_w=charge_limit_w, discharge_limit_w=discharge_limit_w, replacement_sources=sources)

    def add_slot(item, action, supply, stock_start, stock_end, section):
        load = round(float(item["load_wh"]), 3)
        supply = round(min(load, max(0.0, supply)), 3)
        preview["slots"].append({
            "start_ts": int(item["start_ts"]), "end_ts": int(item["end_ts"]), "action": action,
            "billing_ct": item["billing_ct"], "load_wh": load, "battery_pv_supply_wh": supply,
            "grid_wh": round(max(0.0, load - supply), 3),
            "stock_start_wh": None if stock_start is None else round(stock_start, 3),
            "stock_end_wh": None if stock_end is None else round(stock_end, 3), "section": section})

    def run_flow(flow, until_ts, section, reject_current):
        """Übernimmt den Flusslauf bis until_ts; Rückgabe Neustart-Index oder None."""
        nonlocal stock
        rows = flow["schedule"]
        restart = None
        if reject_current:
            # Die Entscheidung hält jetzt nicht: nur diese Viertelstunde wie Normalbetrieb. Ab der nächsten
            # Viertelstunde entscheidet dieselbe Halteprüfung wie im Planer mit dem dann erreichten Bestand neu.
            restart = 1
        for i, item in enumerate(rows):
            if int(item["start_ts"]) >= until_ts or (restart is not None and i >= restart):
                break
            row_idx = by_ts[int(item["start_ts"])]
            row = annotated[row_idx]
            left = max(int(item["start_ts"]), int(now_ms)) if row_idx == current_idx else int(item["start_ts"])
            hours = (int(item["end_ts"]) - left) / 3600000.0
            load = float(item["load_wh"])
            pv_in = float(row["surplus_wh"]) * efficiency * (load <= eps) * hours / max(eps, _duration_h(row))
            if charge_limit_w is not None:
                pv_in = min(pv_in, charge_limit_w * hours * efficiency)
            cap = load if discharge_limit_w is None else min(load, discharge_limit_w * hours)
            supply = float(item["battery_pv_supply_wh"])
            if reject_current and restart is not None or not hold_released:
                supply = min(cap, max(0.0, stock))
            stock_start = stock
            if load > eps:
                supply = min(supply, max(0.0, stock))
                stock = stock - supply
            else:
                supply = 0.0
                stock = min(usable, stock + pv_in)
            hold = bool(round(load, 3) > 0 and supply <= eps and stock_start > 0.5)
            add_slot(item, "hold" if hold else "supply", supply, stock_start, stock, section)
        if restart is not None and restart < len(rows) and int(rows[restart]["start_ts"]) < until_ts:
            return by_ts[int(rows[restart]["start_ts"])]
        return None

    pos_idx, pos_ms, flow, section, w = current_idx, int(now_ms), first_flow, 0, 0
    # Verworfen ist nur ein Halten des heutigen Bestands (über der Reserve > 0,5 Wh); ohne Bestand gibt es nichts
    # zu verwerfen, und der Fahrplan hält erst mit späterer PV-Ladung.
    reject_current = bool(contract_action is None and first_flow.get("valid") is True
                          and safe_float(first_flow.get("hold_wh"), 0.0) > eps and stock > 0.5)
    decide = False
    # Je Viertelstunde höchstens ein Neustart nach einer abgelehnten Halteentscheidung.
    for _guard in range(2 * len(windows) + len(annotated) + 4):
        window = windows[w] if w < len(windows) else None
        start_w = int(window[1]["window_start_ts"]) if window else None
        if window is None or start_w > int(annotated[pos_idx]["ts"]):
            if flow is None:
                flow = flow_from(pos_idx, pos_ms)
            if decide and hold_released and flow.get("valid") is True:
                # Neustart nach abgelehnter Entscheidung: dieselbe Halteprüfung wie der Planer zu dieser Zeit.
                reject_current = bool(safe_float(flow.get("hold_wh"), 0.0) > eps and stock > 0.5
                                      and not _hold_profit_check(flow, annotated[pos_idx]["billing_ct"], economics)[3])
            decide = False
            preview["sections"].append({"kind": "flow", "start_ts": int(pos_ms), "reason": flow.get("reason"),
                "billing_ct": annotated[pos_idx]["billing_ct"], "hold_wh": flow.get("hold_wh")})
            if flow.get("valid") is not True:
                preview.update(reason=str(flow.get("reason") or "hold_horizon_invalid"))
                break
            flow_end = int(flow["schedule"][-1]["end_ts"])
            until = start_w if window else flow_end + 1
            restart = run_flow(flow, until, section, reject_current)
            reject_current = False
            section += 1
            flow = None
            if restart is not None:
                pos_idx, pos_ms, decide = restart, int(annotated[restart]["ts"]), True
                continue
            if window is None or flow_end < start_w:
                # Der Preishorizont endet (oder vor dem nächsten Fenster): die Vorschau endet dort. Fehlen Preise
                # mitten im Horizont, gilt der Rest als unbekannt; kein Ersatzwert.
                known = price_quality.get("price_horizon_complete") is True
                preview.update(complete=known, reason="price_horizon_end" if known else str(
                    (price_quality.get("price_horizon_reasons") or ["price_inputs_missing"])[0]))
                break
            if start_w not in by_ts:
                preview.update(reason="window_outside_timeline")
                break
            pos_idx, pos_ms = by_ts[start_w], start_w
        kind, source = window
        end_w = int(source["window_end_ts"])
        w += 1
        consumed.add(end_w)
        stock_start = stock
        if kind == "active":
            job = source
            target = safe_float(active_target_soc_pct, None)
            if target is None:
                preview.update(reason="active_job_target_missing")
                break
            stock_end = min(usable, (target - floor_pct) / 100.0 * capacity_wh)
            # Wie bei späteren Fenstern: höchstens der Bestand plus die noch geplante Netzmenge nach Ladeverlust.
            remaining = safe_float(job.get("remaining_job_grid_wh"), None)
            if remaining is None:
                remaining = safe_float(job.get("job_grid_wh"), None)
            if remaining is not None:
                stock_end = max(stock_start, min(stock_end, stock_start + max(0.0, remaining) * efficiency))
        else:
            # Neuer Nachweis mit dem dann erreichten Bestand; Preise und Energie nur aus dem heute bekannten Horizont.
            job = _executable_future_window(annotated, by_ts[start_w], reserve, efficiency, required_end,
                credit_cfg, billing_cap_ct, price_timestamps, stock, need_buffer_wh)
            stock_end = None
            if job.get("active"):
                stock_end = min(usable, safe_float(job.get("stock_end_rel_floor_wh"), 0.0)
                    + safe_float(job.get("job_grid_wh"), 0.0) * efficiency,
                    (safe_float(job.get("target_end_soc_pct"), 100.0) - floor_pct) / 100.0 * capacity_wh)
        executable = bool(kind == "active" or job.get("active"))
        preview["windows"].append({
            "source": kind, "executable": executable, "window_start_ts": int(source["window_start_ts"]),
            "window_end_ts": end_w, "stock_start_wh": round(stock_start, 3),
            "stock_end_wh": round(stock_end, 3) if executable else None,
            "blocked_reason": None if executable else job.get("blocked_reason"),
            "job": job if (executable and kind == "future") else None})
        if not executable:
            # Mit dem gehaltenen Bestand kein Auftrag: der Ablauf rechnet durch das Fenster weiter.
            flow = None
            continue
        preview["sections"].append({"kind": "window", "start_ts": int(pos_ms), "end_ts": end_w, "source": kind})
        idx = pos_idx
        while idx < len(annotated) and int(annotated[idx]["ts"]) < end_w:
            row = annotated[idx]
            left = max(int(row["ts"]), int(pos_ms))
            fraction = (int(row["end_ts"]) - left) / max(1.0, float(row["end_ts"] - row["ts"]))
            last = bool(int(row["end_ts"]) >= end_w)
            add_slot({"start_ts": row["ts"], "end_ts": row["end_ts"], "billing_ct": row["billing_ct"],
                      "load_wh": float(row["deficit_wh"]) * fraction}, "grid_charge", 0.0,
                     stock_start if idx == pos_idx else None, stock_end if last else None, section)
            idx += 1
        section += 1
        stock = stock_end
        if idx >= len(annotated) or end_w not in by_ts:
            preview.update(complete=True, reason="timeline_end")
            break
        pos_idx, pos_ms, flow = by_ts[end_w], end_w, None
    else:
        preview.update(reason="hold_preview_section_limit")
    if preview["slots"]:
        preview["end_ts"] = int(preview["slots"][-1]["end_ts"])
    return preview


def _economic_state(
    config,
    annotated,
    current_idx,
    reserve,
    required_energy_horizon_end_ts_ms,
    now_ms=None,
    profile=None,
    price_limit_ct=None,
):
    # Marge, Sicherheitskorrektur und Mindestspread kommen aus dem Ladeprofil-Vertrag;
    # im Komfort-Profil ersetzt das Preislimit (price_limit_ct, je Plan gebunden) den Spread-/Margenvergleich.
    profile = profile if isinstance(profile, dict) else market_charge_profile_contract(config)
    comfort = str(profile.get("profile") or "") == "comfort"
    efficiency_pct = _clamp(
        _configured_float(
            config,
            "market_roundtrip_efficiency_pct",
            "direct_marketing_roundtrip_efficiency_pct",
            DEFAULT_ROUNDTRIP_EFFICIENCY_PCT,
        ),
        1.0,
        100.0,
    )
    efficiency = efficiency_pct / 100.0
    degradation = max(
        0.0,
        _configured_float(
            config,
            "market_degradation_ct_per_kwh",
            "direct_marketing_degradation_ct_per_kwh",
            DEFAULT_DEGRADATION_CT_PER_KWH,
        ),
    )
    # Lesung wandert in market_charge_profile_contract (custom = heutige Lesung).
    safety_correction = _clamp(safe_float(profile.get("safety_ct"), 0.0), -10.0, 50.0)
    min_margin_pct = max(0.0, safe_float(profile.get("min_margin_pct"), DEFAULT_MIN_MARGIN_PCT))
    profit_hold_ct = max(0.0, safe_float(profile.get("profit_hold_ct"), DEFAULT_PROFIT_HOLD_CT_PER_KWH))
    margin_hold_pct = max(
        0.0,
        _configured_float(
            config,
            "market_margin_hold_pct",
            "direct_marketing_margin_hold_pct",
            DEFAULT_MARGIN_HOLD_PCT,
        ),
    )

    current = annotated[current_idx]
    current_billing_ct = safe_float(current.get("billing_ct"), 0.0)
    effective_hold_cost_ct = current_billing_ct + safety_correction
    hold_billing_floor_ct = effective_hold_cost_ct + max(
        profit_hold_ct,
        max(1.0, abs(effective_hold_cost_ct)) * margin_hold_pct / 100.0,
    )
    forecast = _future_need(
        annotated,
        current_idx,
        reserve,
        efficiency,
        required_energy_horizon_end_ts_ms,
        now_ms=now_ms,
        hold_billing_floor_ct=hold_billing_floor_ct,
    )
    future_benefit_ct = safe_float(
        forecast.get("best_future_high_billing_ct"),
        current_billing_ct,
    )
    effective_charge_cost_ct = (
        current_billing_ct / max(0.01, efficiency)
    ) + degradation + safety_correction
    grid_spread_ct = future_benefit_ct - effective_charge_cost_ct
    grid_margin_pct = (grid_spread_ct / max(1.0, abs(effective_charge_cost_ct))) * 100.0
    negative_profit_ok = current["is_negative_billing"]
    # Komfort -> Preislimit statt Spread/Marge (Spread/Marge bleiben Diagnose).
    effective_price_limit_ct = None
    effective_price_limit_source = None
    if comfort:
        effective_price_limit_source = profile.get("price_limit_source")
        if price_limit_ct is not None:
            effective_price_limit_ct = safe_float(price_limit_ct, 0.0)
        elif profile.get("price_limit_ct") is not None:
            effective_price_limit_ct = safe_float(profile.get("price_limit_ct"), 0.0)
        else:
            tariff_name = str((config or {}).get("stromtarif_typ", "") or "").strip().lower()
            effective_price_limit_ct = _tariff_mean_billing_ct(
                annotated, current_idx,
                day_slots=int(24 * 3600000 / SLOT_MS) if tariff_name in BILLING_PRICE_REQUIRED_TARIFFS else None,
            )
            effective_price_limit_source = "tariff_mean"
        comfort_price_ok = bool(
            effective_price_limit_ct is not None
            and bool(current.get("price_inputs_complete"))
            and current_billing_ct <= effective_price_limit_ct + 0.001
        )
        grid_profit_ok = bool(negative_profit_ok or comfort_price_ok)
    else:
        grid_profit_ok = bool(negative_profit_ok or _grid_price_profit_ok(current_billing_ct, future_benefit_ct, efficiency, degradation, safety_correction, profit_hold_ct, min_margin_pct))

    # Holding the battery is not grid-charging: no additional storage cycle is
    # created, so roundtrip efficiency and battery wear do not belong here.
    future_hold_benefit_ct = safe_float(
        forecast.get("best_future_hold_billing_ct"), current_billing_ct,
    )
    future_hold_spread_ct = future_hold_benefit_ct - effective_hold_cost_ct
    future_hold_margin_pct = (future_hold_spread_ct / max(1.0, abs(effective_hold_cost_ct))) * 100.0
    economic_shift_need_wh = safe_float(forecast.get("economic_shift_need_wh"), 0.0)
    hold_profit_ok = bool(
        economic_shift_need_wh > 100.0
        and forecast.get("future_high_deficit_wh", 0.0) > 0.0
        and future_hold_benefit_ct > current_billing_ct
        and future_hold_spread_ct > 0.0
        and future_hold_spread_ct >= profit_hold_ct
        and future_hold_margin_pct >= margin_hold_pct
    )

    economics = {
        "roundtrip_efficiency_pct": round(efficiency_pct, 1),
        "battery_cost_ct_per_kwh": round(degradation, 2),
        "safety_correction_ct_per_kwh": round(safety_correction, 2),
        "min_margin_pct": round(min_margin_pct, 1),
        "profit_hold_ct_per_kwh": round(profit_hold_ct, 2),
        "margin_hold_pct": round(margin_hold_pct, 1),
        "current_billing_ct": round(current_billing_ct, 2) if current.get("price_inputs_complete") or "fixed_tariff_stage_reason" not in current else None,
        "future_benefit_ct": round(future_benefit_ct, 2),
        "effective_grid_charge_cost_ct": round(effective_charge_cost_ct, 2),
        "effective_hold_cost_ct": round(effective_hold_cost_ct, 2),
        "future_hold_benefit_ct": round(future_hold_benefit_ct, 2),
        "grid_spread_ct_per_kwh": round(grid_spread_ct, 2),
        "grid_margin_pct": round(grid_margin_pct, 1),
        "grid_profit_ok": grid_profit_ok,
        "hold_spread_ct_per_kwh": round(future_hold_spread_ct, 2),
        "hold_margin_pct": round(future_hold_margin_pct, 1),
        "hold_profit_ok": hold_profit_ok,
        # Ladeprofil (Diagnose; die Editor-Vorschau rechnet selbst).
        "charge_profile": str(profile.get("profile") or "custom"),
        "charge_profile_source": str(profile.get("source_class") or ""),
        "price_limit_ct": round(effective_price_limit_ct, 2) if effective_price_limit_ct is not None else None,
        "price_limit_source": effective_price_limit_source,
        "comfort_max_soc_pct": profile.get("comfort_max_soc_pct"),
    }
    return economics, forecast, efficiency


def _grid_charge_job_profit(forecast, job, economics, efficiency, billing_ct, profile):
    """Marge nach der Menge der tatsächlich versorgten Defizitslots prüfen."""
    remaining_wh = max(0.0, safe_float(job.get("job_grid_wh"), 0.0)) * efficiency
    served_wh = 0.0
    served_value = 0.0
    for slot in forecast.get("grid_charge_served_slots") or []:
        amount = min(remaining_wh, max(0.0, safe_float(slot.get("deficit_wh"), 0.0)))
        served_wh += amount
        served_value += amount * safe_float(slot.get("billing_ct"), 0.0)
        remaining_wh -= amount
    benefit = served_value / served_wh if served_wh > 0.001 else None
    forecast["grid_charge_served_deficit_wh"] = round(served_wh, 3)
    forecast["grid_charge_served_benefit_ct"] = round(benefit, 3) if benefit is not None else None
    # Nur neue Jobs zulassen; eine frische Fortsetzung behält ihren bisherigen Vertrag.
    if (str(profile.get("profile")) == "comfort"
            or not job.get("active") or job.get("job_running")):
        return
    efficiency = max(0.01, efficiency)
    degradation = safe_float(economics.get("battery_cost_ct_per_kwh"), 0.0)
    safety = safe_float(economics.get("safety_correction_ct_per_kwh"), 0.0)
    cost = billing_ct / efficiency + degradation + safety if billing_ct is not None else None
    spread = benefit - cost if benefit is not None and cost is not None else None
    economics.update({
        "future_benefit_ct": round(benefit, 3) if benefit is not None else None,
        "grid_spread_ct_per_kwh": round(spread, 3) if spread is not None else None,
        "grid_margin_pct": round(spread / max(1.0, abs(cost)) * 100.0, 3) if spread is not None else None,
        "grid_profit_ok": bool(benefit is not None and billing_ct is not None and _grid_price_profit_ok(
            billing_ct, benefit, efficiency, degradation, safety,
            safe_float(economics.get("profit_hold_ct_per_kwh"), 0.0),
            safe_float(economics.get("min_margin_pct"), 0.0))),
    })


def _grid_charge_billing_limit_ct(tariff, config, annotated, current_idx, forecast, efficiency, price_limit_ct=None):
    if tariff not in BILLING_PRICE_REQUIRED_TARIFFS:
        return None
    if current_idx < 0 or current_idx >= len(annotated):
        return None
    # Komfort -> Slots bis zum Preislimit erlaubt.
    if price_limit_ct is not None:
        return round(safe_float(price_limit_ct, 0.0), 2)
    high_ts = safe_float(forecast.get("best_future_high_ts"), 0.0)
    candidates = []
    for slot in annotated[current_idx:]:
        if high_ts > 0.0 and safe_float(slot.get("ts"), 0.0) > high_ts:
            break
        if not bool(slot.get("price_inputs_complete")):
            break
        candidates.append(slot)
    if not candidates:
        return None

    cheapest = min(safe_float(slot.get("billing_ct"), 0.0) for slot in candidates)
    need_wh = max(0.0, safe_float(forecast.get("grid_charge_need_wh"), 0.0)) / max(0.01, efficiency)
    charge_power_w = _configured_charge_power_w(config)
    if need_wh <= 100.0 or charge_power_w < 300.0:
        return round(cheapest, 2)

    covered_wh = 0.0
    threshold = cheapest
    for slot in sorted(candidates, key=lambda item: (safe_float(item.get("billing_ct"), 0.0), safe_float(item.get("ts"), 0.0))):
        threshold = safe_float(slot.get("billing_ct"), cheapest)
        covered_wh += charge_power_w * _duration_h({"ts": slot["ts"], "end_timestamp": slot["end_ts"]})
        if covered_wh >= need_wh:
            break
    return round(threshold, 2)


def _grid_charge_billing_allowed(tariff, slot, billing_limit_ct):
    if not bool(slot.get("price_inputs_complete")):
        return False
    if tariff not in BILLING_PRICE_REQUIRED_TARIFFS:
        return True
    if slot.get("is_negative_billing"):
        return True
    if billing_limit_ct is None:
        return False
    return safe_float(slot.get("billing_ct"), 0.0) <= safe_float(billing_limit_ct, 0.0) + 0.001


def _price_action_contract(
    action,
    current,
    forecast,
    current_price_complete,
    required_end_ts_ms,
):
    available_end_ts_ms = int(
        safe_float(
            forecast.get("price_horizon_actual_end_ts_ms"),
            current.get("end_ts"),
        )
    )
    required_end_ts_ms = max(
        int(safe_float(current.get("end_ts"), 0.0)),
        int(safe_float(required_end_ts_ms, 0.0)),
    )
    # Eine interne Preislücke bleibt ein fehlender Vergleich bis zum Bedarf.
    # Nur das unbekannte Ende der Preisliste verliert die Fehlmengenfrist.
    if action == "grid_charge" and forecast.get("price_horizon_internal_gap"):
        required_end_ts_ms = max(required_end_ts_ms,
            int(safe_float(forecast.get("last_shortage_end_ts_ms"), 0.0)))
    prefix_usable = bool(forecast.get("price_prefix_usable"))
    complete = bool(
        current_price_complete
        and prefix_usable
        and available_end_ts_ms + 1000 >= required_end_ts_ms
    )
    if not current_price_complete:
        reason = "current_price_invalid"
    elif not prefix_usable:
        reason = "future_price_comparison_missing"
    elif available_end_ts_ms + 1000 < required_end_ts_ms:
        reason = "%s_price_comparison_pending" % action
    else:
        reason = "complete"
    return {
        "schema_version": "market_price_action_horizon_v1",
        "action": str(action),
        "start_ts_ms": int(safe_float(current.get("ts"), 0.0)),
        "required_end_ts_ms": required_end_ts_ms,
        "available_prefix_end_ts_ms": available_end_ts_ms,
        "complete": complete,
        "reason": reason,
        "first_unusable_ts_ms": int(
            safe_float(
                forecast.get("price_horizon_first_unusable_ts_ms"),
                0.0,
            )
        ),
        "first_unusable_reasons": list(
            forecast.get("price_horizon_first_unusable_reasons") or []
        ),
        "terminal_tail": bool(
            forecast.get("price_horizon_terminal_tail")
        ),
        "internal_gap": bool(
            forecast.get("price_horizon_internal_gap")
        ),
        "no_imputation": True,
    }


def negative_price_storage_target(config, annotated, current_idx, current_soc, capacity_wh, target_soc,
                                  target_timeline=None, now_ms=None):
    """Speicherziel im Negativpreis-Boost: min(Höchst-SoC, Ladeziel − erwartete PV nach dem Fenster − Puffer).

    Das Fenster ist die zusammenhängende Folge negativer Viertelstunden ab jetzt. Die erwartete PV ist der
    prognostizierte Überschuss (PV über Haus, WP, Klima und geplanten Lasten) vom Fensterende bis zum Ende der
    Zielkurve (ohne Zielkurve 24 h). Liegt das Ziel unter dem Ladestand, gilt der Ladestand: der Speicher hält.
    Fehlen Kapazität oder Ladestand, ist das Ziel unbekannt (None) und es wird nicht aus dem Netz geladen.
    """
    config = config if isinstance(config, dict) else {}
    result = {
        "target_soc_pct": None,
        "max_soc_pct": None,
        "pv_buffer_pct": None,
        "window_end_ts": None,
        "future_pv_wh": None,
        "pv_space_target_soc_pct": None,
        "reason": "",
    }
    if not annotated or not 0 <= int(current_idx) < len(annotated):
        result["reason"] = "price_slots_missing"
        return result
    # Das Fensterende ist eine Preisangabe und gilt auch bei unbekanntem Ladestand (Vertragsende).
    window_end = int(annotated[current_idx]["end_ts"])
    for slot in annotated[current_idx + 1:]:
        if int(slot["ts"]) > window_end + 1000 or not slot.get("is_negative_billing"):
            break
        window_end = int(slot["end_ts"])
    result["window_end_ts"] = window_end
    soc = _finite_float(current_soc, None)
    capacity = _finite_float(capacity_wh, None)
    if soc is None or not 0.0 <= soc <= 100.0 or capacity is None or capacity <= 0.0:
        result["reason"] = "storage_state_unknown"
        return result
    goal = _finite_float(target_soc, None)
    goal = 100.0 if goal is None else _clamp(goal, 0.0, 100.0)
    max_soc = _clamp(safe_float(config.get("cheap_grid_battery_max_soc"), 80.0), 0.0, 100.0)
    buffer_pct = _clamp(safe_float(config.get("cheap_grid_pv_buffer_pct"), 2.0), 0.0, 100.0)
    now_ms = int(now_ms if now_ms is not None else time.time() * 1000)
    horizon_end = now_ms + 24 * 3600 * 1000
    if isinstance(target_timeline, list) and target_timeline:
        last = target_timeline[-1] if isinstance(target_timeline[-1], dict) else {}
        horizon_end = int(safe_float(last.get("ts"), horizon_end))
    future_pv_wh = sum(
        max(0.0, safe_float(slot.get("surplus_wh"), 0.0))
        for slot in annotated
        if window_end <= int(slot["ts"]) <= horizon_end
    )
    pv_space_target = goal - future_pv_wh / capacity * 100.0 - buffer_pct
    target = min(max_soc, goal, max(soc, pv_space_target))
    result.update({
        "target_soc_pct": round(_clamp(target, 0.0, 100.0), 1),
        "max_soc_pct": round(max_soc, 1),
        "pv_buffer_pct": round(buffer_pct, 1),
        "window_end_ts": window_end,
        "future_pv_wh": round(future_pv_wh, 0),
        "pv_space_target_soc_pct": round(pv_space_target, 1),
        "reason": "pv_space" if pv_space_target < min(max_soc, goal) else "max_soc",
    })
    return result


def _new_contract(slot, action, reason, forecast=None, economics=None, consumers=None):
    contract = {
        "start_ts": int(slot["ts"]),
        "end_ts": int(slot["end_ts"]),
        "start_t": _format_t(slot["ts"]),
        "end_t": _format_t(slot["end_ts"]),
        "action": action,
        "reason": reason,
        "market_ct": round(slot["market_ct"], 2),
        "billing_ct": round(slot["billing_ct"], 2),
        "score": round(slot["score"], 1),
    }
    if forecast:
        contract["forecast"] = forecast
    if economics:
        contract["economics"] = {
            "grid_profit_ok": bool(economics.get("grid_profit_ok")),
            "hold_profit_ok": bool(economics.get("hold_profit_ok")),
            "grid_spread_ct_per_kwh": economics.get("grid_spread_ct_per_kwh"),
            "grid_margin_pct": economics.get("grid_margin_pct"),
            # Ladeprofil und Komfort-Preislimit im Vertrag (Storage Manager, Diagnose).
            "charge_profile": economics.get("charge_profile"),
            "price_limit_ct": economics.get("price_limit_ct"),
        }
    if consumers:
        contract["released_consumers"] = [name for name, active in consumers.items() if active]
    return contract


def _group_contracts(contracts):
    grouped = []
    for entry in sorted(contracts, key=lambda item: item["start_ts"]):
        current = grouped[-1] if grouped else None
        mergeable = (
            current is not None
            and current.get("action") == entry.get("action")
            and current.get("reason") == entry.get("reason")
            and current.get("released_consumers") == entry.get("released_consumers")
            and abs(int(current.get("end_ts", 0)) - int(entry.get("start_ts", 0))) <= 1000
        )
        if not mergeable:
            item = dict(entry)
            item["slot_count"] = 1
            item["_billing"] = [entry["billing_ct"]]
            item["_score"] = [entry["score"]]
            grouped.append(item)
            continue
        current["end_ts"] = entry["end_ts"]
        current["end_t"] = entry["end_t"]
        current["slot_count"] += 1
        current["_billing"].append(entry["billing_ct"])
        current["_score"].append(entry["score"])

    for item in grouped:
        billing = item.pop("_billing", [])
        scores = item.pop("_score", [])
        if billing:
            item["avg_billing_ct"] = round(sum(billing) / len(billing), 2)
            item["min_billing_ct"] = round(min(billing), 2)
            item["max_billing_ct"] = round(max(billing), 2)
        if scores:
            item["avg_score"] = round(sum(scores) / len(scores), 1)
    return grouped


def _compact_grid_charge_contract(contract, late_fill=None, billing_limit_ct=None, active=False):
    if not isinstance(contract, dict) or not contract:
        return None
    forecast = contract.get("forecast") if isinstance(contract.get("forecast"), dict) else {}
    economics = contract.get("economics") if isinstance(contract.get("economics"), dict) else {}
    result = {
        "active": bool(active),
        "action": str(contract.get("action") or ""),
        "reason": str(contract.get("reason") or ""),
        "start_ts": int(safe_float(contract.get("start_ts"), 0.0)),
        "end_ts": int(safe_float(contract.get("end_ts"), 0.0)),
        "start_t": contract.get("start_t"),
        "end_t": contract.get("end_t"),
        "billing_ct": contract.get("billing_ct"),
        "avg_billing_ct": contract.get("avg_billing_ct", contract.get("billing_ct")),
        "max_billing_ct": contract.get("max_billing_ct", contract.get("billing_ct")),
        "released_consumers": contract.get("released_consumers") if isinstance(contract.get("released_consumers"), list) else [],
        "grid_charge_need_wh": forecast.get("grid_charge_need_wh"),
        "full_horizon_shortage_wh": forecast.get("full_horizon_shortage_wh"),
        "economic_shift_need_wh": forecast.get("economic_shift_need_wh"),
        "grid_charge_min_job_wh": forecast.get("grid_charge_min_job_wh"),
        "grid_charge_job_grid_wh": forecast.get("grid_charge_job_grid_wh"),
        "grid_charge_planned_charge_w": forecast.get("grid_charge_planned_charge_w"),
        "grid_charge_target_soc_pct": forecast.get("grid_charge_target_soc_pct"),
        "grid_spread_ct_per_kwh": economics.get("grid_spread_ct_per_kwh"),
        # Zeitgerichteter Bedarf und Deckelquelle in der Kurzfassung.
        "grid_charge_need_now_wh": forecast.get("grid_charge_need_now_wh"),
        "grid_charge_stock_end_nogrid_wh": forecast.get("stock_end_nogrid_wh"),
        "grid_charge_job_cap_source": (forecast.get("grid_charge_job") or {}).get("job_cap_source") if isinstance(forecast.get("grid_charge_job"), dict) else None,
        # Herkunft der Jobwerte - 'executable' (Bedarfsspur dieses Plans, identisch
        # mit dem Netzladevertrag) oder 'projection_48h' (späteres Fenster, 48-h-Fehlmenge ab heutigem Bestand).
        "grid_charge_job_basis": forecast.get("grid_charge_job_basis"),
    }
    if billing_limit_ct is not None:
        max_billing_ct = safe_float(result.get("max_billing_ct"), safe_float(result.get("billing_ct"), 0.0))
        result["billing_limit_ct"] = round(safe_float(billing_limit_ct, 0.0), 2)
        result["billing_allowed"] = bool(max_billing_ct <= safe_float(billing_limit_ct, 0.0) + 0.001)
    if isinstance(late_fill, dict) and late_fill:
        result.update({
            "late_fill_phase": late_fill.get("phase"),
            "late_fill_wait_active": bool(late_fill.get("wait_active")),
            "late_fill_latest_start_ts": late_fill.get("latest_start_ts"),
            "late_fill_window_end_ts": late_fill.get("window_end_ts"),
            "late_fill_required_storage_wh": late_fill.get("required_storage_wh"),
        })
    return result


def _market_plan_summary(
    active_contract,
    grouped_contracts,
    current_summary,
    blocked_reasons,
    late_fill,
    billing_limit_ct=None,
    commands_allowed=False,
):
    current_action = str(active_contract.get("action") or "") if isinstance(active_contract, dict) else ""
    next_grid_charge = None
    next_grid_charge_active = False
    if current_action == "grid_charge":
        next_grid_charge = active_contract
        next_grid_charge_active = True
    else:
        for contract in grouped_contracts:
            action = str(contract.get("action") or "")
            if action in ("grid_charge", "grid_charge_candidate"):
                next_grid_charge = contract
                break

    if current_action == "grid_charge":
        state = "grid_charge_wait" if bool((late_fill or {}).get("wait_active")) else "grid_charge_due"
    elif current_action:
        state = current_action
    elif next_grid_charge:
        state = "grid_charge_candidate_pending"
    elif blocked_reasons:
        state = "blocked"
    else:
        state = "normal_forecast_control"

    # Ausführbarer Netzladejob dieses Plans (0 ohne Netzladevertrag);
    # next_grid_charge kann ein späteres Fenster als 48-h-Projektion zeigen (grid_charge_job_basis).
    executable_job_wh = 0.0
    if current_action == "grid_charge" and isinstance(active_contract.get("forecast"), dict):
        executable_job_wh = max(0.0, safe_float(active_contract["forecast"].get("grid_charge_job_grid_wh"), 0.0))
    return {
        "state": state,
        "active": bool(active_contract and commands_allowed),
        "current_action": current_action or None,
        "executable_grid_charge_job_wh": round(executable_job_wh, 0),
        "current_billing_allowed": bool((current_summary or {}).get("grid_charge_billing_allowed", True)),
        "current_billing_ct": (current_summary or {}).get("billing_ct"),
        "grid_charge_billing_limit_ct": billing_limit_ct,
        "next_grid_charge": _compact_grid_charge_contract(
            next_grid_charge,
            late_fill=late_fill,
            billing_limit_ct=billing_limit_ct,
            active=next_grid_charge_active,
        ),
        "blocked_reasons": list(blocked_reasons or []),
    }


def build_market_economics_plan(
    config,
    timeline,
    current_soc,
    capacity_wh,
    target_soc=None,
    now_ms=None,
    target_timeline=None,
    required_energy_horizon_end_ts_ms=None,
    observed_charge_w=None,
    running_grid_window_end_ts=None,
    window_reference=None,
):
    """Return the forecast-based price regulation contract.

    window_reference = gebundene Fensterreferenz des letzten Plans
    (plan['window_reference'], vom Simulator zurückgereicht); bei gleichem Fensterende wird sie wiederverwendet,
    sonst wird sie neu aus allen zusammenhängenden Fensterslots (auch vergangenen der ungekürzten Zeitleiste)
    gebunden. Ohne Angabe: Bindung je Plan (heutiges Verhalten plus vergangene Slots).

    running_grid_window_end_ts = Fensterende eines laufenden Markt-Netzlade-
    vorgangs (Storage Manager, MODE_GRID) – der Job läuft in diesem Fenster ohne Mindestjob bis zum Ziel weiter.

    observed_charge_w = beobachtete Batterieladeleistung (EWMA des Storage Managers);
    deckelt nur die Planung (Ladedauer, spätester Start), nie die Ausführung.

    The returned plan intentionally stays in shadow mode. It is the common
    contract basis for normal price regulation; direct marketing can build the
    active sell/export branch on top of the same economics.
    """
    config = config or {}
    now_ms = int(now_ms if now_ms is not None else time.time() * 1000)
    declared_energy_horizon_end_raw = safe_float(
        required_energy_horizon_end_ts_ms,
        0.0,
    )
    if (
        not math.isfinite(declared_energy_horizon_end_raw)
        or declared_energy_horizon_end_raw <= now_ms
    ):
        declared_energy_horizon_end_ts_ms = now_ms + HORIZON_MS
    else:
        declared_energy_horizon_end_ts_ms = int(
            declared_energy_horizon_end_raw
        )
    required_energy_horizon_end_ts_ms = min(
        declared_energy_horizon_end_ts_ms,
        now_ms + HORIZON_MS,
    )
    reserve = _reserve_state(
        config,
        current_soc,
        capacity_wh,
        target_soc or current_soc,
        target_timeline=target_timeline,
        now_ms=now_ms,
    )
    tariff = str(config.get("stromtarif_typ", "") or "").strip().lower()
    tariff_supported = tariff in SUPPORTED_TARIFFS

    raw_slots = []
    for slot in timeline or []:
        if not isinstance(slot, dict):
            continue
        ts = _slot_ts(slot)
        if ts < now_ms - SLOT_MS:
            continue
        if ts >= required_energy_horizon_end_ts_ms:
            continue
        raw_slots.append(slot)
    raw_slots.sort(key=_slot_ts)

    if not raw_slots:
        return _base_plan(
            "no_timeline",
            now_ms,
            enabled=False,
            tariff_supported=tariff_supported,
            blocked_reasons=["no_timeline"],
            reserve=reserve,
        )

    current_raw_idx = next(
        (
            idx
            for idx, slot in enumerate(raw_slots)
            if _slot_ts(slot) <= now_ms < _slot_end_ts(slot)
        ),
        -1,
    )
    if current_raw_idx < 0:
        current_raw_idx = next(
            (
                idx
                for idx, slot in enumerate(raw_slots)
                if _slot_ts(slot) >= now_ms
            ),
            -1,
        )
    current_raw_slot = (
        raw_slots[current_raw_idx]
        if 0 <= current_raw_idx < len(raw_slots)
        else None
    )

    missing_billing_slots = []
    if tariff in BILLING_PRICE_REQUIRED_TARIFFS:
        for slot in raw_slots:
            if (
                _slot_price_quality(
                    slot,
                    billing_price_required=False,
                ).get("complete")
                and not _has_explicit_billing_price(slot)
            ):
                missing_billing_slots.append(int(_slot_ts(slot)))
        current_billing_missing = bool(
            current_raw_slot is not None
            and _slot_price_quality(
                current_raw_slot,
                billing_price_required=False,
            ).get("complete")
            and not _has_explicit_billing_price(current_raw_slot)
        )
        if current_billing_missing:
            plan = _base_plan(
                "billing_price_unavailable",
                now_ms,
                enabled=False,
                tariff_supported=tariff_supported,
                commands_allowed=False,
                blocked_reasons=["billing_price_unavailable"],
                reserve=reserve,
            )
            plan["tariff"] = tariff
            plan["price_quality"] = {
                "billing_price_required": True,
                "billing_price_missing_slots": len(missing_billing_slots),
                "first_missing_billing_ts": missing_billing_slots[0],
            }
            return plan

    billing_price_required = tariff in BILLING_PRICE_REQUIRED_TARIFFS
    priced_raw_slots = []
    expected_price_start_ts = 0.0
    if current_raw_idx >= 0:
        for slot in raw_slots[current_raw_idx:]:
            slot_ts = _slot_ts(slot)
            if (
                expected_price_start_ts > 0.0
                and slot_ts > expected_price_start_ts + 1000.0
            ):
                break
            if not _slot_price_quality(
                slot,
                billing_price_required=billing_price_required,
            ).get("complete"):
                break
            priced_raw_slots.append(slot)
            expected_price_start_ts = _slot_end_ts(slot)
    billing_values = [_billing_ct(slot) for slot in priced_raw_slots]
    sorted_billing = sorted(billing_values)
    if sorted_billing:
        low_idx = max(0, int((len(sorted_billing) - 1) * 0.25))
        high_idx = min(
            len(sorted_billing) - 1,
            int(round((len(sorted_billing) - 1) * 0.75)),
        )
        min_billing_ct = min(billing_values)
        max_billing_ct = max(billing_values)
        low_cut_ct = sorted_billing[low_idx]
        high_cut_ct = sorted_billing[high_idx]
    else:
        min_billing_ct = 0.0
        max_billing_ct = 0.0
        low_cut_ct = 0.0
        high_cut_ct = 0.0
    fixed_tariff = recurring_tariff_stages(config) if billing_price_required else None
    if fixed_tariff is not None:
        low_cut_ct = fixed_tariff["prices"][0] if fixed_tariff.get("valid") else None
        high_cut_ct = fixed_tariff["prices"][-1] if fixed_tariff.get("valid") else None
    annotated = _annotate_slots(
        raw_slots,
        min_billing_ct,
        max_billing_ct,
        low_cut_ct,
        high_cut_ct,
        billing_price_required=billing_price_required,
        fixed_tariff=fixed_tariff, config=config,
    )
    current_idx = _current_index(annotated, now_ms)
    if current_idx < 0:
        return _base_plan(
            "no_current_slot",
            now_ms,
            enabled=False,
            tariff_supported=tariff_supported,
            blocked_reasons=["no_current_slot"],
            reserve=reserve,
        )

    # Ladeprofil einmal je Plan binden; im Komfort-Profil das Preislimit je Plan
    # (Anti-Flattern: Kandidatenslots rechnen mit demselben Limit) und is_comfort je Slot annotieren.
    charge_profile = market_charge_profile_contract(config)
    comfort_profile = str(charge_profile.get("profile") or "") == "comfort"
    economics, forecast, _efficiency = _economic_state(
        config,
        annotated,
        current_idx,
        reserve,
        required_energy_horizon_end_ts_ms,
        now_ms=now_ms,
        profile=charge_profile,
    )
    forecast = dict(forecast)
    current = annotated[current_idx]
    plan_price_limit_ct = economics.get("price_limit_ct") if comfort_profile else None
    for slot in annotated:
        slot["is_comfort"] = bool(
            comfort_profile
            and (fixed_tariff is None or slot.get("fixed_tariff_variable") is True)
            and plan_price_limit_ct is not None
            and bool(slot.get("price_inputs_complete"))
            and safe_float(slot.get("billing_ct"), 0.0) <= safe_float(plan_price_limit_ct, 0.0) + 0.001
        )
    grid_low_key = "is_comfort" if comfort_profile else "is_low"
    charge_limit_w = max(0.0, safe_float(config.get("maximumladeleistung"), 5000.0))
    discharge_limit_w = max(0.0, safe_float(config.get("maximaleentladeleistung"), charge_limit_w))
    current_price_complete = bool(annotated[current_idx].get("price_inputs_complete"))
    current_price_reasons = list(annotated[current_idx].get("price_input_reasons") or [])
    price_prefix_usable = bool(
        current_price_complete
        and forecast.get("price_prefix_usable")
    )
    price_horizon_complete = bool(
        current_price_complete
        and forecast.get("price_horizon_complete")
    )
    price_horizon_reasons = list(forecast.get("price_horizon_reasons") or [])
    for reason in current_price_reasons:
        if reason not in price_horizon_reasons:
            price_horizon_reasons.append(reason)
    forecast["current_price_complete"] = current_price_complete
    forecast["current_price_reasons"] = current_price_reasons
    forecast["price_prefix_usable"] = price_prefix_usable
    forecast["price_horizon_complete"] = price_horizon_complete
    forecast["price_horizon_reasons"] = price_horizon_reasons
    autarky_first = _autarky_first_state(
        config, forecast, reserve, _efficiency,
        enabled=bool(charge_profile.get("autarky_first_invariant", True)),
    )
    forecast["autarky_first"] = autarky_first
    capacity = max(0.0, safe_float(capacity_wh, 0.0))
    grid_charge_min_job_wh = _grid_charge_min_job_wh(config, capacity)
    grid_charge_need_wh = max(
        0.0,
        safe_float(forecast.get("full_horizon_shortage_wh"), 0.0),
    )
    energy_horizon_complete = bool(forecast.get("energy_horizon_complete"))
    forecast_need_open = bool(
        energy_horizon_complete
        and grid_charge_need_wh > 0.001
    )
    forecast["grid_charge_min_job_wh"] = round(grid_charge_min_job_wh, 0)
    grid_charge_billing_limit_ct = _grid_charge_billing_limit_ct(
        tariff, config, annotated, current_idx, forecast, _efficiency,
        price_limit_ct=plan_price_limit_ct,
    )
    grid_slot_allowed = lambda slot: _grid_charge_billing_allowed(tariff, slot, grid_charge_billing_limit_ct)
    # Reihenfolge Fenster (+ Billing-Limit) -> Bedarfsspur -> Job. Die
    # Bedarfsspur ergänzt die 48-h-Bilanz nur um Fensterend-Schnitt, Folgefenster-Gutschrift und Preisliste.
    grid_charge_window = (
        _low_price_window(annotated, current_idx, slot_allowed=grid_slot_allowed, low_key=grid_low_key)
        if (current.get(grid_low_key) and not current.get("is_negative_billing"))
        else {}
    )
    # Ein wanderndes Quantil darf das laufende, bereits gebundene Fenster
    # nicht bis in spätere teure Slots verlängern. Ein neues Fenster bindet erst
    # nach dem bisherigen Ende neu; die Gutschrift späterer Fenster bleibt eigenständig.
    previous_end = int(safe_float((window_reference or {}).get("window_end_ts"), 0.0)) if isinstance(window_reference, dict) else 0
    previous_binding = _window_reference_state(
        window_reference, previous_end, now_ms, tariff, grid_low_key,
        tariff_revision=fixed_tariff.get("revision") if fixed_tariff is not None else None,
    ) if previous_end > now_ms else None
    if previous_binding and grid_charge_window and int(grid_charge_window["end_ts"]) > previous_end:
        bound_slots = int(previous_binding.get("slots") or 0)
        bound_start = previous_end - bound_slots*SLOT_MS
        source_quotes = [row for row in timeline if isinstance(row, dict)
            and bound_start <= _slot_ts(row) < previous_end
            and _slot_price_quality(row, billing_price_required=billing_price_required).get("complete")]
        quotes_unchanged = bool(bound_slots > 0 and previous_binding["bound_ts"] >= bound_start-1000)
        if len(source_quotes) == bound_slots:
            quotes_unchanged = bool(quotes_unchanged and abs(
                sum(_billing_ct(row) for row in source_quotes)/bound_slots - previous_binding["ref_ct"]
            ) <= 0.001)
        if quotes_unchanged:
            original_gate = grid_slot_allowed
            grid_slot_allowed = lambda row: bool(original_gate(row)
                and bound_start <= int(row["ts"]) and int(row["end_ts"]) <= previous_end)
            grid_charge_window = _low_price_window(annotated, current_idx,
                slot_allowed=grid_slot_allowed, low_key=grid_low_key)
    configured_w = _configured_charge_power_w(config)
    device_w = max(configured_w, safe_float(config.get("_market_device_charge_w"), safe_float(config.get("maximumladeleistung"), configured_w)))
    observed_power_w = max(0.0, safe_float(observed_charge_w, 0.0))
    planning_profile = market_charge_profile(config.get("_market_charge_forecast"), now_ms / 1000.0)
    # Ein gültiger Altwert kann auch oberhalb des vorsichtigen Startwerts
    # liegen. Vor Hauptjob UND Folgefenstern einmal ins gemeinsame Profil übernehmen.
    if planning_profile["0"]["ts"] <= 0 and 300 <= observed_power_w <= device_w:
        planning_profile["0"].update(factor=max(0.1, min(1.0, observed_power_w/device_w)),
                                     ts=now_ms/1000.0)
        config = dict(config, _market_charge_forecast=planning_profile)
    planning_charge_power_w = min(configured_w, device_w * planning_profile["0"]["factor"])
    # Fester Anschlussrahmen nur für Zukunftsgutschriften, ohne Momentlast.
    credit_charge_power_w = min(planning_charge_power_w, max(0.0, safe_float(
        config.get("_market_grid_credit_frame_w"), planning_charge_power_w)))
    # Referenzpreis des Fensters (Mittel, inkl. vergangener Fensterslots) trägt
    # die Gutschrift-Toleranz und den wirtschaftlichen Deckel (Referenz/η + Akkukosten + Sicherheitskorrektur).
    # Der Sollbestand trägt Prognosepuffer und Late-Fill-Puffer (speicherseitig).
    # Die Referenz wird je Fenster (Identität = Fensterende) EINMAL gebunden
    # und über die Replans gehalten – erst damit sind Toleranz und Deckel innerhalb des Fensters planunabhängig:
    # (1) gebundener Zustand des letzten Plans (window_reference, Simulator <- storage_plan.json) bei gleichem
    # Fensterende, Tarif und Fensterschlüssel und nicht stale -> 'held'; (2) sonst neu binden ('bound') aus allen
    # zusammenhängenden Fensterslots einschließlich der vom Trim verworfenen vergangenen Slots der ungekürzten
    # Zeitleiste. Fail-closed: passt der Zustand nicht, wird neu gebunden, nie ein fremder Wert übernommen.
    window_reference_out = None
    credit_reference_source = "slot"
    credit_reference_bound_ts = int(now_ms)
    credit_reference_stats = {"slots": 0, "past_slots": 0}
    held_reference = (
        _window_reference_state(window_reference, int(grid_charge_window["end_ts"]), now_ms, tariff, grid_low_key,
            tariff_revision=fixed_tariff.get("revision") if fixed_tariff is not None else None)
        if grid_charge_window
        else None
    )
    if held_reference is not None:
        credit_reference_ct = float(held_reference["ref_ct"])
        credit_reference_source = "held"
        credit_reference_bound_ts = int(held_reference["bound_ts"])
        credit_reference_stats["slots"] = int(held_reference["slots"])
    else:
        past_annotated = (
            _window_reference_past_annotated(
                timeline, annotated, now_ms, min_billing_ct, max_billing_ct, low_cut_ct, high_cut_ct,
                billing_price_required=billing_price_required, comfort_profile=comfort_profile,
                price_limit_ct=plan_price_limit_ct,
                fixed_tariff=fixed_tariff, config=config,
            )
            if grid_charge_window
            else []
        )
        credit_reference_ct = _window_reference_billing_ct(
            annotated, current_idx, grid_charge_window, low_key=grid_low_key, slot_allowed=grid_slot_allowed,
            past_annotated=past_annotated, stats=credit_reference_stats,
        )
        if grid_charge_window:
            credit_reference_source = "bound"
    if credit_reference_ct is None:
        credit_reference_ct = safe_float(current.get("billing_ct"), 0.0)
    if grid_charge_window:
        window_reference_out = {
            "window_end_ts": int(grid_charge_window["end_ts"]),
            **({"tariff_revision": fixed_tariff.get("revision")} if fixed_tariff is not None else {}),
            "ref_ct": round(safe_float(credit_reference_ct, 0.0), 4),
            "bound_ts": int(credit_reference_bound_ts),
            "source": credit_reference_source,
            "tariff": tariff,
            "low_key": grid_low_key,
            "slots": int(credit_reference_stats.get("slots") or 0),
            "past_slots": int(credit_reference_stats.get("past_slots") or 0),
        }
    econ_cut_reference_ct = (
        safe_float(credit_reference_ct, 0.0) / max(0.01, _efficiency)
        + safe_float(economics.get("battery_cost_ct_per_kwh"), 0.0)
        + safe_float(economics.get("safety_correction_ct_per_kwh"), 0.0)
    )
    late_fill_buffer_wh = _late_fill_buffer_wh(config, capacity)
    need_buffer_wh = (
        max(0.0, safe_float(config.get("market_autarky_horizon_buffer_wh"), DEFAULT_AUTARKY_HORIZON_BUFFER_WH))
        + late_fill_buffer_wh
    )
    future_cheap_credit_cfg = {
        "low_key": grid_low_key,
        "config": config,
        "profile": charge_profile,
        "economics": economics,
        "capacity_wh": capacity,
        "commands_allowed": bool(cfg_bool(config.get("grid_friendly_mode", 1), True)
            and _consumer_release(config, "grid_charge").get("storage")
            and config.get("_market_live_frame_usable", True) is True),
        "require_low_key": True,
        "charge_power_w": credit_charge_power_w,
        "current_billing_ct": safe_float(current.get("billing_ct"), 0.0),
        "reference_billing_ct": safe_float(credit_reference_ct, 0.0),
        "tolerance_pct": safe_float(economics.get("min_margin_pct"), 0.0),
        "slot_allowed": lambda row: _grid_charge_billing_allowed(tariff, row, grid_charge_billing_limit_ct),
    }
    need_pass = _future_need(
        annotated,
        current_idx,
        reserve,
        _efficiency,
        required_energy_horizon_end_ts_ms,
        now_ms=now_ms,
        cut_window_end_ts_ms=int(grid_charge_window["end_ts"]) if grid_charge_window else None,
        future_cheap_credit=future_cheap_credit_cfg,
        econ_cut_ct=econ_cut_reference_ct,
        need_buffer_wh=need_buffer_wh,
    )
    for need_key in (
        "stock_end_nogrid_wh", "window_energy_complete", "pv_credit_window_wh", "deficit_window_wh",
        "future_cheap_grid_credit_wh", "future_cheap_grid_credit_total_wh", "future_grid_window_evidence", "future_required_storage_projection_wh",
        "grid_charge_served_slots", "need_horizon_window_end_ts", "need_horizon_end_ts", "need_horizon_source", "uncovered_after_window_wh",
        "job_econ_wh", "econ_cut_ct", "need_buffer_wh", "grid_charge_need_now_wh",
        "required_after_window_wh", "required_after_window_econ_wh", "required_stock_wh", "required_stock_capped",
        "floor_gap_now_wh", "floor_gap_end_wh", "grid_charge_need_above_floor_wh",
    ):
        forecast[need_key] = need_pass.get(need_key)
    replacement_sources = _hold_replacement_sources(
        annotated, current_idx, need_pass, economics, _efficiency,
        planning_charge_power_w, charge_limit_w, comfort_profile=comfort_profile, need_buffer_wh=need_buffer_wh,
    )
    hold_allocation = _hold_horizon_allocation(
        annotated, current_idx, reserve, _efficiency, now_ms,
        charge_limit_w=charge_limit_w, discharge_limit_w=discharge_limit_w,
        replacement_sources=replacement_sources,
    )
    forecast["hold_horizon"] = hold_allocation
    allocation_valid = hold_allocation.get("valid") is True
    hold_wh = safe_float(hold_allocation.get("hold_wh"), 0.0) if allocation_valid else 0.0
    if allocation_valid:
        hold_benefit, hold_spread, hold_margin, hold_ok = _hold_profit_check(
            hold_allocation, current["billing_ct"], economics)
        economics.update({
            "future_hold_benefit_ct": round(hold_benefit, 3),
            "hold_spread_ct_per_kwh": round(hold_spread, 3),
            "hold_margin_pct": round(hold_margin, 3),
            "hold_profit_ok": hold_ok,
        })
    else:
        # Unbekannte Preise bleiben unbekannt; kein Ersatzpreis und kein Halteauftrag.
        hold_benefit = forecast.get("best_future_hold_billing_ct")
        economics["hold_profit_ok"] = False
    forecast.update({"economic_shift_need_wh": hold_wh,
        "best_future_hold_billing_ct": hold_benefit,
        "best_future_hold_end_ts": hold_allocation.get("needed_end_ts", current["end_ts"]),
        "hold_hard_high_shortage_wh": hold_allocation.get("baseline_uncovered_wh", 0)})
    forecast["credit_reference_ct"] = round(safe_float(credit_reference_ct, 0.0), 2)
    # Herkunft der Referenz ('held' = gehalten, 'bound' = neu gebunden,
    # 'slot' = kein Fenster) und Bindungszeitpunkt (Diagnose).
    forecast["credit_reference_source"] = credit_reference_source
    forecast["credit_reference_bound_ts"] = int(credit_reference_bound_ts)
    forecast["late_fill_buffer_wh"] = round(late_fill_buffer_wh, 0)
    grid_charge_job = _grid_charge_job_state(
        config,
        annotated,
        current_idx,
        now_ms,
        forecast,
        capacity,
        _efficiency,
        slot_allowed=grid_slot_allowed,
        reserve=reserve,
        observed_charge_w=observed_charge_w,
        profile=charge_profile,
        running_grid_window_end_ts=running_grid_window_end_ts,
        window_reference=window_reference_out,
    )
    grid_charge_job_active = bool(grid_charge_job.get("active"))
    forecast["grid_charge_remaining_job_grid_wh"] = grid_charge_job.get("remaining_job_grid_wh")
    forecast["grid_charge_min_job_unit"] = "grid_wh"
    _grid_charge_job_profit(forecast, grid_charge_job, economics, _efficiency,
                            current["billing_ct"], charge_profile)
    grid_charge_job_block_reason = str(grid_charge_job.get("blocked_reason") or "")
    if not grid_charge_job_active:
        grid_charge_job = {}
    # Komfort: Job offen = Energieprognose bis Fensterende vollständig und Job >= Mindestjob (kein Defizit nötig).
    comfort_job_open = bool(comfort_profile and grid_charge_job_active)
    grid_charge_job_open = comfort_job_open if comfort_profile else bool(
        grid_charge_job_active and (forecast_need_open or grid_charge_job.get("job_running"))
    )
    forecast["grid_charge_job_eligible"] = grid_charge_job_open
    if grid_charge_job:
        forecast["grid_charge_job"] = grid_charge_job
        forecast["grid_charge_job_basis"] = "executable"
        forecast["grid_charge_job_grid_wh"] = grid_charge_job.get("job_grid_wh")
        forecast["grid_charge_planned_charge_w"] = grid_charge_job.get("planned_charge_w")
    grid_charge_price_required_end_ts_ms = max(
        int(safe_float(current.get("end_ts"), 0.0)),
        int(
            safe_float(
                (grid_charge_job or {}).get("window_end_ts"),
                0.0,
            )
        ),
    )
    grid_charge_price_action_contract = _price_action_contract(
        "grid_charge",
        current,
        forecast,
        current_price_complete,
        grid_charge_price_required_end_ts_ms,
    )
    hold_price_action_contract = _price_action_contract(
        "hold_discharge",
        current,
        forecast,
        current_price_complete,
        int(
            safe_float(
                forecast.get("best_future_hold_end_ts"),
                current.get("end_ts"),
            )
        ),
    )
    negative_price_action_contract = {
        **_price_action_contract(
            "negative_price_absorb",
            current,
            {
                **forecast,
                "price_prefix_usable": True,
                "price_horizon_actual_end_ts_ms": int(
                    safe_float(current.get("end_ts"), 0.0)
                ),
            },
            current_price_complete,
            int(safe_float(current.get("end_ts"), 0.0)),
        ),
        "current_slot_only": True,
    }
    forecast["price_action_contracts"] = {
        "grid_charge": grid_charge_price_action_contract,
        "hold_discharge": hold_price_action_contract,
        "negative_price_absorb": negative_price_action_contract,
    }
    late_fill = _late_fill_state(config, now_ms, grid_charge_job)
    reserve_target_soc = safe_float(reserve.get("target_soc_pct"), current_soc)
    if grid_charge_job and capacity > 0.0:
        # Ziel = erwarteter SoC am Fensterende inkl. PV und Job (speicherseitig
        # job·η), gedeckelt auf reserve.target_soc_pct bzw. im Komfort auf min(Ladeziel, Speicher max.).
        job_grid_wh = safe_float(grid_charge_job.get("job_grid_wh"), 0.0)
        # Bestände relativ zum EP-Reserveboden (mit Vorzeichen) - Ziel = Boden +
        # Sollbestand statt SoC + Sollbestand (wanderte unter dem Boden mit jedem Replan nach oben).
        stock_now_wh = safe_float(
            grid_charge_job.get("stock_now_rel_floor_wh", grid_charge_job.get("stock_now_wh")), 0.0,
        )
        stock_end_nogrid_wh = safe_float(
            grid_charge_job.get("stock_end_rel_floor_wh", grid_charge_job.get("stock_end_nogrid_wh")), stock_now_wh,
        )
        target_soc_cap = reserve_target_soc
        if comfort_profile and grid_charge_job.get("comfort_max_soc_pct") is not None:
            target_soc_cap = min(target_soc_cap, safe_float(grid_charge_job.get("comfort_max_soc_pct"), target_soc_cap))
        target_job_grid_wh = job_grid_wh
        if comfort_profile:
            # Eine vorsichtige Leistungsprognose darf das gewählte Ziel nicht
            # absenken: bei Rückstand bis zur Grenze aufholen, bis Fensterende.
            target_job_grid_wh = safe_float(grid_charge_job.get("room_wh"), 0.0) / max(0.01, _efficiency)
        elif grid_charge_job.get("job_cap_source") == "time":
            # Die lieferbare Teilmenge sinkt mit der Restzeit, das Bedarfsziel bleibt
            # am Sollbestand gebunden. Ein Zeitdeckel darf kein früheres Fertig-Latch vortäuschen.
            target_job_grid_wh = min(
                safe_float(grid_charge_job.get("room_wh"), 0.0) / max(0.01, _efficiency),
                safe_float(forecast.get("grid_charge_need_now_wh"), 0.0) / max(0.01, _efficiency),
            )
        delta_soc = (stock_end_nogrid_wh - stock_now_wh + target_job_grid_wh * max(0.01, _efficiency)) / capacity * 100.0
        grid_charge_target_soc = _clamp(
            safe_float(current_soc, 0.0) + delta_soc,
            safe_float(current_soc, 0.0),
            target_soc_cap,
        )
        forecast["grid_charge_target_soc_pct"] = round(grid_charge_target_soc, 1)
        forecast["grid_charge_target_source"] = "window_end_fill"
    if late_fill:
        forecast["late_fill"] = late_fill
    if grid_charge_window:
        # Diagnoseblock für storage_plan.json / incident_timeline.
        forecast["grid_charge_window_fill"] = {
            "window_start_ts": int(grid_charge_window["start_ts"]),
            "window_end_ts": int(grid_charge_window["end_ts"]),
            "e_now_wh": round(safe_float(forecast.get("hard_available_discharge_wh"), 0.0), 0),
            "stock_end_nogrid_wh": forecast.get("stock_end_nogrid_wh"),
            "pv_credit_window_wh": forecast.get("pv_credit_window_wh"),
            "deficit_window_wh": forecast.get("deficit_window_wh"),
            "window_energy_complete": forecast.get("window_energy_complete"),
            "need_now_wh": forecast.get("grid_charge_need_now_wh"),
            "remaining_job_grid_wh": forecast.get("grid_charge_remaining_job_grid_wh"),
            "min_job_wh": round(grid_charge_min_job_wh, 3),
            "min_job_unit": "grid_wh",
            "need_horizon_end_ts": forecast.get("need_horizon_end_ts"),
            "need_horizon_source": forecast.get("need_horizon_source"),
            "future_cheap_grid_credit_wh": forecast.get("future_cheap_grid_credit_wh"),
            "job_econ_wh": forecast.get("job_econ_wh"),
            "uncovered_after_window_wh": forecast.get("uncovered_after_window_wh"),
            # Sollbestand, Fensterreferenz, wirtschaftlicher Deckel, laufender Job.
            "required_stock_wh": forecast.get("required_stock_wh"),
            "required_after_window_econ_wh": forecast.get("required_after_window_econ_wh"),
            "credit_reference_ct": forecast.get("credit_reference_ct"),
            "credit_reference_source": forecast.get("credit_reference_source"),
            "credit_reference_bound_ts": forecast.get("credit_reference_bound_ts"),
            "econ_cut_ct": forecast.get("econ_cut_ct"),
            "late_fill_buffer_wh": forecast.get("late_fill_buffer_wh"),
            "job_running": bool(grid_charge_job.get("job_running")) if grid_charge_job else False,
            "room_wh": grid_charge_job.get("room_wh") if grid_charge_job else None,
            "job_grid_wh": grid_charge_job.get("job_grid_wh") if grid_charge_job else None,
            "job_cap_source": grid_charge_job.get("job_cap_source") if grid_charge_job else None,
            "blocked_reason": grid_charge_job_block_reason or None,
            "latest_start_ts": late_fill.get("latest_start_ts") if late_fill else None,
            "planned_charge_w": grid_charge_job.get("planned_charge_w") if grid_charge_job else None,
            "charge_power_source": grid_charge_job.get("charge_power_source") if grid_charge_job else None,
            "target_soc_pct": forecast.get("grid_charge_target_soc_pct"),
            "charge_profile": str(charge_profile.get("profile") or ""),
            "price_limit_ct": economics.get("price_limit_ct"),
            "comfort_max_soc_pct": charge_profile.get("comfort_max_soc_pct"),
        }
    if (grid_charge_job_active and not economics.get("grid_profit_ok")
            and not comfort_profile and not grid_charge_job.get("job_running")
            and isinstance(forecast.get("grid_charge_window_fill"), dict)):
        forecast["grid_charge_window_fill"]["blocked_reason"] = "margin_below_threshold"
    consumer_policy = _consumer_release(config)
    grid_consumers = _consumer_release(config, "grid_charge")
    negative_consumers = _consumer_release(config, "negative_price_absorb")
    hold_consumers = _consumer_release(config, "hold_discharge")
    any_grid_consumer_released = any(bool(active) for active in grid_consumers.values())
    any_negative_consumer_released = any(bool(active) for active in negative_consumers.values())
    any_consumer_released = any(bool(active) for active in consumer_policy.values()) or any_negative_consumer_released
    storage_hold_released = bool(hold_consumers.get("storage"))
    enabled = bool(tariff_supported and annotated)
    commands_allowed = bool(enabled and cfg_bool(config.get("grid_friendly_mode", 1), True))
    grid_charge_price_action_complete = bool(
        grid_charge_price_action_contract.get("complete")
    )
    hold_price_action_complete = bool(
        hold_price_action_contract.get("complete")
    )
    economic_shift_need_open = (
        safe_float(forecast.get("economic_shift_need_wh"), 0.0) > 0.001
    )
    normal_market_autarky_blocked = bool(autarky_first.get("active")
        and not (grid_charge_job_active and grid_charge_job.get("job_running")))
    # Der Haltenachweis enthält auch die verbleibende Last des aktuellen
    # Slots. Eine dort belegte echte Lücke darf nicht von der ausschließlich
    # zukünftigen Netzladebilanz als gedeckt zurückgewiesen werden.
    hold_autarky_blocked = bool(
        normal_market_autarky_blocked
        and safe_float(forecast.get("hold_hard_high_shortage_wh"), 0.0) <= 0.001
    )
    blocked_reasons = []
    if not tariff_supported:
        blocked_reasons.append("unsupported_tariff")
    if enabled and not commands_allowed:
        blocked_reasons.append("grid_friendly_mode_disabled")
    if enabled and not any_consumer_released:
        blocked_reasons.append("market_consumers_disabled")
    if enabled and (comfort_job_open if comfort_profile else forecast_need_open) and not any_grid_consumer_released:
        blocked_reasons.append("market_grid_consumers_disabled")
    if enabled and economics.get("hold_profit_ok") and not storage_hold_released:
        blocked_reasons.append("market_storage_hold_disabled")
    # Komfort kennt keine Defizitsperre; neue Gründe aus dem Jobzustand.
    if comfort_profile:
        if grid_charge_job_block_reason:
            blocked_reasons.append(grid_charge_job_block_reason)
        elif not energy_horizon_complete and not grid_charge_job:
            blocked_reasons.append("forecast_energy_horizon_incomplete")
        elif current.get(grid_low_key) and not grid_charge_job:
            blocked_reasons.append("grid_charge_job_unplannable")
    elif not energy_horizon_complete:
        blocked_reasons.append("forecast_energy_horizon_incomplete")
    elif grid_charge_need_wh <= 0.001:
        blocked_reasons.append("forecast_pv_or_stored_energy_sufficient")
    elif grid_charge_job_block_reason:
        blocked_reasons.append(grid_charge_job_block_reason)
    elif current["is_low"] and not grid_charge_job:
        blocked_reasons.append("grid_charge_job_unplannable")
    if grid_charge_job_block_reason and grid_charge_job_block_reason not in blocked_reasons:
        blocked_reasons.append(grid_charge_job_block_reason)
    if normal_market_autarky_blocked:
        blocked_reasons.append("autarky_first_horizon_sufficient")
    if not current_price_complete:
        blocked_reasons.append("current_price_invalid")
    if not price_prefix_usable:
        blocked_reasons.append("price_horizon_incomplete")
    if (
        current.get(grid_low_key)
        and grid_charge_job_open
        and bool(grid_charge_job)
        and not grid_charge_price_action_complete
    ):
        blocked_reasons.append(
            grid_charge_price_action_contract.get("reason")
            or "grid_charge_price_comparison_pending"
        )
    if (
        economics.get("hold_profit_ok")
        and economic_shift_need_open
        and not hold_price_action_complete
    ):
        blocked_reasons.append(
            hold_price_action_contract.get("reason")
            or "hold_discharge_price_comparison_pending"
        )
    if not economics.get("grid_profit_ok"):
        blocked_reasons.append("comfort_price_above_limit" if comfort_profile else "margin_below_threshold")
    if tariff in BILLING_PRICE_REQUIRED_TARIFFS and not _grid_charge_billing_allowed(tariff, current, grid_charge_billing_limit_ct):
        blocked_reasons.append("billing_price_not_best_charge_tier")

    active_contract = None
    if (
        current["is_negative_billing"]
        and current_price_complete
        and any_negative_consumer_released
    ):
        forecast["negative_price_storage"] = negative_price_storage_target(
            config, annotated, current_idx, current_soc, capacity, target_soc, target_timeline, now_ms,
        )
        active_contract = _new_contract(
            current,
            "negative_price_absorb",
            "negative_total_price",
            forecast=forecast,
            economics=economics,
            consumers=negative_consumers,
        )
        # Wie der Netzladevertrag gilt der Negativvertrag bis zum Ende des zusammenhängenden Negativfensters, nicht
        # nur bis zum Slotende: Der Folgeplan liegt erst einige Sekunden nach der Viertelstundengrenze vor, und in
        # dieser Lücke fiele der Speicher sonst aus dem Negativzustand. valid_until_ts (+15 min) bleibt Stale-Wächter.
        negative_window_end_ts = int(safe_float(forecast["negative_price_storage"].get("window_end_ts"), 0.0))
        if negative_window_end_ts > int(active_contract["end_ts"]):
            active_contract["end_ts"] = negative_window_end_ts
            active_contract["end_t"] = _format_t(negative_window_end_ts)
    elif (
        current.get(grid_low_key)
        and any_grid_consumer_released
        and grid_charge_job_open
        and bool(grid_charge_job)
        and grid_charge_price_action_complete
        and not normal_market_autarky_blocked
        and economics.get("grid_profit_ok")
        and _grid_charge_billing_allowed(tariff, current, grid_charge_billing_limit_ct)
    ):
        active_contract = _new_contract(
            current,
            "grid_charge",
            "forecast_price_valley_before_deficit_peak",
            forecast=forecast,
            economics=economics,
            consumers=grid_consumers,
        )
        # Der Netzladevertrag gilt bis zum Ende des günstigen Fensters, nicht
        # nur bis zum Slotende (Präzedenz: hold_discharge setzt end_ts ebenfalls abweichend). Damit entsteht an
        # Slotgrenzen keine Wartephasen-Lücke mit Entladefreigabe; valid_until_ts (+15 min) bleibt Stale-Wächter.
        grid_charge_window_end_ts = int(safe_float(grid_charge_job.get("window_end_ts"), 0.0))
        if grid_charge_window_end_ts > int(active_contract["end_ts"]):
            active_contract["end_ts"] = grid_charge_window_end_ts
            active_contract["end_t"] = _format_t(grid_charge_window_end_ts)
    elif (
        economics.get("hold_profit_ok")
        and storage_hold_released
        and economic_shift_need_open
        and hold_price_action_complete
        and not hold_autarky_blocked
        and reserve.get("hard_available_discharge_wh", 0.0) > 0.001
    ):
        active_contract = _new_contract(
            current,
            "hold_discharge",
            "forecast_price_peak_ahead",
            forecast=forecast,
            economics=economics,
            consumers={"storage": True},
        )
        active_contract["end_ts"] = min(active_contract["end_ts"], hold_allocation["hold_end_ts"])
        active_contract["end_t"] = datetime.fromtimestamp(active_contract["end_ts"] / 1000).strftime("%H:%M")

    # Zusätzliche Ausgabe nach der unveränderten Entscheidung: ein gemeinsamer Ablauf aus Haltefahrplan und
    # Nachladeplan für die Anzeige. Kein Regler und keine Entscheidung liest dieses Feld.
    contract_action = (active_contract or {}).get("action")
    hold_preview = _hold_preview(
        annotated, current_idx, reserve, _efficiency, now_ms,
        first_flow=hold_allocation, need_pass=need_pass, economics=economics,
        planning_charge_power_w=planning_charge_power_w, charge_limit_w=charge_limit_w,
        discharge_limit_w=discharge_limit_w, comfort_profile=comfort_profile, need_buffer_wh=need_buffer_wh,
        credit_cfg=future_cheap_credit_cfg, required_end_ts_ms=required_energy_horizon_end_ts_ms,
        active_job=grid_charge_job if contract_action == "grid_charge" else None,
        active_target_soc_pct=forecast.get("grid_charge_target_soc_pct"),
        contract_action=contract_action, hold_released=storage_hold_released,
        capacity_wh=capacity,
    )

    contracts = []
    current_price_prefix_end_ts_ms = int(
        safe_float(
            forecast.get("price_horizon_actual_end_ts_ms"),
            current.get("end_ts"),
        )
    )
    for idx, slot in enumerate(annotated):
        if idx == current_idx and active_contract:
            contracts.append(active_contract)
            continue
        if (
            idx != current_idx
            and safe_float(slot.get("ts"), 0.0)
            >= current_price_prefix_end_ts_ms - 1000.0
        ):
            continue
        slot_economics = economics
        slot_forecast = forecast
        slot_autarky_blocked = normal_market_autarky_blocked
        if idx != current_idx:
            if not bool(slot.get("price_inputs_complete")):
                continue
            slot_economics, slot_forecast, _slot_efficiency = _economic_state(
                config,
                annotated,
                idx,
                reserve,
                required_energy_horizon_end_ts_ms,
                now_ms=now_ms,
                profile=charge_profile,
                price_limit_ct=plan_price_limit_ct,
            )
            slot_forecast = dict(slot_forecast)
            slot_current_price_complete = bool(
                slot.get("price_inputs_complete")
            )
            slot_forecast["current_price_complete"] = (
                slot_current_price_complete
            )
            slot_forecast["price_prefix_usable"] = bool(
                slot_current_price_complete
                and slot_forecast.get("price_prefix_usable")
            )
            slot_forecast["price_horizon_complete"] = bool(
                slot_current_price_complete
                and slot_forecast.get("price_horizon_complete")
            )
            slot_forecast["autarky_first"] = _autarky_first_state(
                config, slot_forecast, reserve, _slot_efficiency,
                enabled=bool(charge_profile.get("autarky_first_invariant", True)),
            )
            slot_autarky_blocked = bool(slot_forecast["autarky_first"].get("active"))
            slot_need_wh = max(
                0.0,
                safe_float(slot_forecast.get("full_horizon_shortage_wh"), 0.0),
            )
            slot_min_job_wh = _grid_charge_min_job_wh(config, capacity)
            slot_forecast["grid_charge_min_job_wh"] = round(slot_min_job_wh, 0)
            # Kandidaten (Projektion) ohne Bedarfsspur – 48-h-Fehlmenge wie bisher;
            # Komfort-Kandidaten sind Slots bis zum Preislimit mit vollständiger Prognose.
            slot_job = _grid_charge_job_state(
                config,
                annotated,
                idx,
                int(safe_float(slot.get("ts"), now_ms)),
                slot_forecast,
                capacity,
                _slot_efficiency,
                slot_allowed=lambda candidate: _grid_charge_billing_allowed(
                    tariff,
                    candidate,
                    grid_charge_billing_limit_ct,
                ),
                reserve=reserve,
                observed_charge_w=observed_charge_w,
                profile=charge_profile,
            )
            if not bool(slot_job.get("active")):
                slot_job = {}
            slot_forecast["grid_charge_job_eligible"] = bool(
                bool(slot_job) if comfort_profile else (
                    slot_forecast.get("energy_horizon_complete")
                    and slot_need_wh > 0.001
                    and bool(slot_job)
                )
            )
            if slot_job:
                slot_forecast["grid_charge_job"] = slot_job
                slot_forecast["grid_charge_job_grid_wh"] = slot_job.get("job_grid_wh")
                slot_forecast["grid_charge_planned_charge_w"] = slot_job.get("planned_charge_w")
            slot_price_action_contract = _price_action_contract(
                "grid_charge",
                slot,
                slot_forecast,
                slot_current_price_complete,
                max(
                    int(safe_float(slot.get("end_ts"), 0.0)),
                    int(
                        safe_float(
                            (slot_job or {}).get("window_end_ts"),
                            0.0,
                        )
                    ),
                ),
            )
            slot_forecast["price_action_contracts"] = {
                "grid_charge": slot_price_action_contract,
            }
            slot_price_complete = bool(
                slot_price_action_contract.get("complete")
            )
        else:
            slot_job = grid_charge_job
            slot_price_complete = grid_charge_price_action_complete
        # Kandidaten im laufenden günstigen Fenster folgen der ausführbaren
        # Entscheidung dieses Plans (Bedarfsspur bis zum nächsten nutzbaren Fenster, Sollbestand): ohne ausführbaren
        # Job kein Kandidat, mit Job dieselben Werte wie der Netzladevertrag. Spätere Fenster bleiben 48-h-Projektion
        # ab dem heutigen Bestand und sind als solche gekennzeichnet (grid_charge_job_basis). Ein bereits
        # abgelaufener Slot ist nie ausführbar und wird kein Kandidat.
        if idx != current_idx and int(safe_float(slot.get("end_ts"), 0.0)) <= int(now_ms):
            slot_job = {}
        elif (
            idx != current_idx
            and grid_charge_window
            and int(grid_charge_window["start_ts"])
            <= int(safe_float(slot.get("ts"), 0.0))
            < int(grid_charge_window["end_ts"])
        ):
            if grid_charge_job_active:
                slot_job = grid_charge_job
                slot_forecast = forecast
                slot_economics = economics
            else:
                slot_job = {}
        elif idx != current_idx and slot_job:
            slot_forecast["grid_charge_job_basis"] = "projection_48h"
        if idx != current_idx and slot_job and slot_forecast is not forecast:
            benefit_forecast = _future_need(
                annotated, idx, reserve, _slot_efficiency, required_energy_horizon_end_ts_ms,
                now_ms=int(slot["ts"]), cut_window_end_ts_ms=int(slot_job["window_end_ts"]),
            )
            _grid_charge_job_profit(benefit_forecast, slot_job, slot_economics,
                                   _slot_efficiency, slot["billing_ct"], charge_profile)
            for key in ("grid_charge_served_deficit_wh", "grid_charge_served_benefit_ct"):
                slot_forecast[key] = benefit_forecast[key]
        if (
            slot["is_negative_billing"]
            and slot.get("price_inputs_complete")
            and any_negative_consumer_released
        ):
            contracts.append(_new_contract(slot, "negative_price_absorb", "negative_total_price", consumers=negative_consumers))
        elif (
            slot.get(grid_low_key)
            and any_grid_consumer_released
            and slot_price_complete
            and bool(slot_forecast.get("grid_charge_job_eligible"))
            and bool(slot_job)
            and not (normal_market_autarky_blocked or slot_autarky_blocked)
            and slot_economics.get("grid_profit_ok")
            and _grid_charge_billing_allowed(tariff, slot, grid_charge_billing_limit_ct)
        ):
            contracts.append(_new_contract(
                slot,
                "grid_charge_candidate",
                "relative_price_valley",
                forecast=slot_forecast,
                economics=slot_economics,
                consumers=grid_consumers,
            ))
    current_billing_allowed = _grid_charge_billing_allowed(tariff, current, grid_charge_billing_limit_ct)
    current_summary = {
        "ts": int(current["ts"]),
        "end_ts": int(current["end_ts"]),
        "t": _format_t(current["ts"]),
        "market_ct": (
            round(safe_float(current.get("market_ct"), 0.0), 2)
            if current_price_complete
            else None
        ),
        "billing_ct": (
            round(safe_float(current.get("billing_ct"), 0.0), 2)
            if current_price_complete
            else None
        ),
        "grid_charge_billing_allowed": bool(current_billing_allowed),
        "grid_charge_billing_limit_ct": grid_charge_billing_limit_ct,
        "score": (
            round(safe_float(current.get("score"), 0.0), 1)
            if current_price_complete
            else None
        ),
        "is_low": current["is_low"],
        **({"fixed_tariff_stage_reason": current.get("fixed_tariff_stage_reason"),
            "tariff_revision": current.get("tariff_revision")} if fixed_tariff is not None else {}),
        "is_comfort": bool(current.get("is_comfort")),
        "is_high": current["is_high"],
        "is_negative_billing": bool(current["is_negative_billing"]),
        "deficit_wh": round(current["deficit_wh"], 0),
        "surplus_wh": round(current["surplus_wh"], 0),
        "price_inputs_complete": current_price_complete,
        "price_input_reasons": current_price_reasons,
    }
    if active_contract:
        reason = active_contract["action"]
        negative_current_only = reason == "negative_price_absorb"
        blocked_reasons = [
            item
            for item in blocked_reasons
            if item not in (
                "margin_below_threshold",
                "comfort_price_above_limit",
                "forecast_pv_or_stored_energy_sufficient",
                "autarky_first_horizon_sufficient",
            )
            and not (
                negative_current_only
                and item in (
                    "price_horizon_incomplete",
                    "future_price_comparison_missing",
                    "grid_charge_price_comparison_pending",
                )
            )
        ]
    else:
        reason = "normal_forecast_control"

    grouped_contracts = _group_contracts(contracts)
    summary = _market_plan_summary(
        active_contract,
        grouped_contracts,
        current_summary,
        blocked_reasons,
        late_fill,
        billing_limit_ct=grid_charge_billing_limit_ct,
        commands_allowed=commands_allowed,
    )

    return {
        "version": "market_economics_v1",
        "phase_catalog": MARKET_PHASE_CATALOG,
        "active": bool(active_contract and commands_allowed),
        "enabled": enabled,
        "shadow": not commands_allowed,
        "commands_allowed": commands_allowed,
        "owner_contract_version": OWNER_CONTRACT_VERSION,
        "plan_owner": "market_economics:price_based",
        "controller_owner": "storage_manager",
        "reason": reason,
        "created_ts": int(now_ms),
        "valid_until_ts": int(now_ms + SLOT_MS),
        "tariff_supported": tariff_supported,
        "tariff": tariff,
        "price_quality": {
            "billing_price_required": bool(tariff in BILLING_PRICE_REQUIRED_TARIFFS),
            "billing_price_missing_slots": len(missing_billing_slots),
            "first_missing_billing_ts": (
                missing_billing_slots[0]
                if missing_billing_slots
                else None
            ),
            "priced_slot_count": len(priced_raw_slots),
            "grid_charge_billing_limit_ct": grid_charge_billing_limit_ct,
            "current_price_complete": current_price_complete,
            "current_price_reasons": current_price_reasons,
            "price_horizon_complete": price_horizon_complete,
            "price_horizon_reasons": price_horizon_reasons,
            "price_action_contracts": forecast.get(
                "price_action_contracts"
            ),
        },
        "current": current_summary,
        "forecast": forecast,
        # Gebundene Fensterreferenz (None ohne Fenster); der Simulator reicht
        # sie beim nächsten Plan zurück (window_reference), Identität = Fensterende.
        "window_reference": window_reference_out,
        "economics": economics,
        "reserve": reserve,
        "consumer_policy": {
            "storage_grid_charge": bool(grid_consumers.get("storage")),
            "storage_hold": bool(hold_consumers.get("storage")),
            "wallbox": bool(consumer_policy.get("wallbox")),
            "heatpump": bool(consumer_policy.get("heatpump")),
            "heater": bool(consumer_policy.get("heater")),
        },
        "active_contract": active_contract,
        "contracts": grouped_contracts,
        "blocked_reasons": blocked_reasons,
        "summary": summary,
        # Nur Anzeige (Prognoselinie), kein Eingang einer Regelung.
        "hold_preview": hold_preview,
    }


def reserve_grid_contract(control, now_s, *, capacity_wh, max_charge_w):
    """Eng begrenzter Reservegrund für den vorhandenen Preis-Ladejob.

    Sein Opt-in ersetzt weder Daten-/Quellenvalidität noch Anschlussraum.
    Es entsteht keine zweite Leistung und kein zusätzliches PV-Kontingent.
    """
    if not isinstance(control, dict) or control.get('active') is not True:
        return None
    job = control.get('grid_job')
    if not isinstance(job, dict) or capacity_wh <= 0:
        return None
    now_ms = now_s * 1000
    if not job['start_ts_ms'] <= now_ms < min(job['end_ts_ms'], job['deadline_ts_ms']):
        return None
    remaining_wh = min(job['remaining_storage_wh'], job['grid_wh'] * job['efficiency'])
    if remaining_wh <= 0:
        return None
    # Kleine Reste ohne 5-%-Minimum; die endliche Restmenge begrenzt die
    # nächste 3-s-Ausgabe. Unter der technischen 300-W-Grenze kein Überladen.
    power = min(max_charge_w, int(job.get('max_charge_w') or max_charge_w),
        int(remaining_wh / job['efficiency'] * 3600 / 3))
    if power < 300:
        return None
    return dict(action='grid_charge', start_ts=job['start_ts_ms'], end_ts=job['end_ts_ms'],
        released_consumers=['storage'], execution_binding=job['execution_binding'],
        economics=dict(charge_profile='reserve', price_limit_ct=job['price_ct']),
        forecast=dict(grid_charge_target_soc_pct=job['target_energy_wh'] / capacity_wh * 100,
            grid_charge_planned_charge_w=power, grid_charge_job_grid_wh=remaining_wh / job['efficiency'],
            grid_charge_job=dict(job_grid_wh=remaining_wh / job['efficiency'],min_job_wh=0,
                planned_charge_w=power,window_end_ts=job['end_ts_ms']),
            grid_charge_late_fill=dict(required_storage_wh=remaining_wh,
                latest_start_ts=now_ms,window_end_ts=job['end_ts_ms'],wait_active=False,min_job_wh=0)))
