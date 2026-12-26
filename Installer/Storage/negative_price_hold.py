"""Akkuplatz vor negativen Börsenpreisen: Betroffenheit der Anlage, Fenster und Grenze der Ladekurve.

Reine Rechnung ohne Dateien und ohne Befehle. Der Speicherplan wendet das Ergebnis an, beide Speicherregler lesen
danach dieselbe Kurve.
"""
import math
import re
import time

ENABLE_KEY = "storage_negative_price_hold_enable"
GRID_DISCHARGE_KEY = "storage_negative_price_grid_discharge_enable"
# Quellen, deren ``marketprice`` ein Börsenpreis ist (wie e3dcCostSpot in html/cost_accounting.php).
SPOT_SOURCES = ("smard_quarterhour", "smard_hour", "smard", "energy_charts", "awattar", "entsoe", "epex")
# Zeitraum der eingebetteten Vergütungstabelle (wie e3dc_eeg_tariff_archive_meta in html/eeg_tariff_tables.php).
TARIFF_TABLE = ("2018-01-01", "2026-12-31")


def _text(config, key):
    value = (config or {}).get(key)
    if isinstance(value, dict) and "value" in value:
        value = value["value"]
    return "" if value is None else str(value).strip()


def _on(config, key):
    return _text(config, key).lower() in ("1", "true", "yes", "on", "ein")


def _number(text):
    try:
        value = float(str(text).replace("\xa0", "").replace(" ", "").replace(",", "."))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _date_ok(text):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return False
    try:
        time.strptime(text, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _manual_rate(raw):
    """Ein positiver Satz in den von Hand eingetragenen Vergütungsstufen genügt."""
    for line in raw.splitlines():
        numbers = re.findall(r"-?[0-9]+(?:[,.][0-9]+)?", line.split("#")[0])
        if numbers and _number(numbers[min(1, len(numbers) - 1)]) > 0:
            return True
    return False


def affected_share(config, day, capacity_kwp):
    """Anteil der Anlage, für den bei negativem Börsenpreis am Tag ``day`` keine Vergütung gezahlt wird.

    ``None`` heißt: Die Angaben zur Einspeisevergütung reichen für eine Aussage nicht. Der Wert entspricht
    ``affected_share`` aus ``e3dcBuildEegRevenueConfig`` (html/helpers.php); ein Test vergleicht beide.
    """
    first = _text(config, "direct_marketing_eeg_commissioning_date")
    second = _text(config, "direct_marketing_eeg_part2_commissioning_date")
    power = _text(config, "direct_marketing_eeg_part2_kwp")
    manual = _text(config, "direct_marketing_eeg_part2_tariff_ct")
    meter = _text(config, "direct_marketing_eeg_smart_meter_date")
    voluntary = _on(config, "direct_marketing_eeg_negative_price_voluntary")
    years = _number(_text(config, "direct_marketing_eeg_support_years"))
    years = 20 if years is None else max(0, math.floor(years + 0.5))
    total = max(0.0, float(capacity_kwp or 0.0))
    expanded = bool(second or power or manual)
    kw2 = _number(power) if expanded else 0.0
    source = _text(config, "direct_marketing_eeg_rate_source") or "manual"
    in_table = lambda date: _date_ok(date) and TARIFF_TABLE[0] <= date <= TARIFF_TABLE[1]
    rate1 = (True if source == "bnetza_current_2026_02" else in_table(first) if source == "bnetza_archive"
             else _manual_rate(_text(config, "direct_marketing_eeg_tariff_tiers")))
    rate2 = _number(manual) if manual else (1.0 if in_table(second) else None)
    if (not _on(config, "direct_marketing_eeg_enable")
            or meter and not _date_ok(meter) or first and not _date_ok(first)
            or expanded and (not _date_ok(second) or kw2 is None or kw2 <= 0 or kw2 > total
                             or rate2 is None or rate2 < 0 or total > kw2 and not rate1)):
        return None
    kw1 = max(0.0, total - kw2)
    until = lambda date: "%04d-12-31" % (int(date[:4]) + years)
    legacy = not expanded and not voluntary and not meter
    active = affected = 0.0
    supported = False
    for date, kw, paid, opted in ((first, kw1, rate1, voluntary),
                                  (second, kw2, bool(rate2 and rate2 > 0), False))[:2 if expanded else 1]:
        if date > day and not legacy:
            continue
        active += kw
        if date and day > until(date):
            continue
        supported = supported or paid and (kw > 0 or not expanded)
        since = date if kw >= 100 else max(date, "%04d-01-01" % (int(meter[:4]) + 1)) if meter else None
        if kw >= 2 and (opted or date >= "2025-02-25") and since is not None and day >= since:
            affected += kw
    if not supported or active <= 0 or not (first or voluntary or not kw1):
        return None
    return affected / active


def grid_charging(config):
    """Wahr, wenn eine Einstellung den Speicher aus dem Netz laden darf.

    Vorheriges Entladen ins Netz entfällt dann, damit entladene Energie nie mit Netzstrom ersetzt wird.
    """
    return (_on(config, "market_battery_grid_charge_enable") or _on(config, "storm_guard_grid_enable")
            or _on(config, "storage_backup_hold_enable") and _on(config, "storage_backup_grid_charge_enable")
            or _on(config, "peak_shaving_enable") and _on(config, "peak_shaving_grid_recharge_enable")
            or _on(config, "cheap_grid_boost_enable") and (_on(config, "cheap_grid_battery_enable")
                                                           or not _text(config, "cheap_grid_battery_enable"))
            or (_number(_text(config, "bat_buy_price_limit")) or 0) > 0)


def spot_price(slot):
    """Bekannter, frischer Börsenpreis der Viertelstunde, sonst ``None``; ein Endkundenpreis zählt nicht."""
    if slot.get("market_price_available") is not True or slot.get("market_price_stale") is not False:
        return None
    value = slot.get("direct_marketing_marketprice")
    if value is None:  # eigenes Feld, wenn ``marketprice`` der Endkundenpreis eines Stromanbieters ist
        value = slot.get("spot_marketprice")
    if value is None:
        source = slot.get("market_price_source") or slot.get("tariff_provider") or "epex"
        value = slot.get("marketprice") if source in SPOT_SOURCES else None
    return None if value is None or isinstance(value, bool) else _number(value)


def negative_price(slot):
    """Wahr nur bei bekanntem Börsenpreis unter null."""
    price = spot_price(slot)
    return price is not None and price < 0


def hold_windows(slots, now_ms, lookahead_ms):
    """Kommende Fenster aus ``(Beginn, Ende, ladbare Wh)`` negativer Viertelstunden mit Überschuss.

    Lücken bis zur Vorschau der Regler gehören zum Fenster. ``energy_wh`` zählt ab Fensterbeginn bis Tagesende,
    jede Viertelstunde einmal. Ein begonnenes Fenster hält nichts mehr frei.
    """
    windows = []
    for start, end, energy in sorted(slots):
        if energy <= 0 or end <= now_ms:
            continue
        if windows and start - windows[-1]["end_ts"] <= lookahead_ms:
            windows[-1]["end_ts"] = end
        else:
            windows.append({"start_ts": start, "end_ts": end, "energy_wh": 0.0})
        for window in windows:
            window["energy_wh"] += energy
    return [window for window in windows if window["start_ts"] > now_ms]


def consumers_waiting(config):
    """Wahr, wenn der Heizstab oder das Warmwasser auf Fenster mit negativem Börsenpreis eingestellt ist."""
    return _text(config, "hs_auto_mode") == "2" or _text(config, "ww_negative_price_mode") in ("1", "2")


def consumer_windows(slots, config, capacity_kwp):
    """Fenster für Verbraucher als ``[{"start_ts", "end_ts"}]`` in ms: Viertelstunden mit bekanntem negativem
    Börsenpreis an Tagen, an denen für mindestens einen Teil der Anlage die Vergütung entfällt. Lücken bis eine Stunde
    mit bekanntem Preis gehören dazu, damit eine einzelne Viertelstunde keinen Verbraucher abschaltet.

    Ein Fenster sagt nur, wann eigener Überschuss günstig ist. Es gibt weder Netzstrom noch Akkustrom frei.
    """
    slots = list(slots)
    windows, shares, known = [], {}, {int(s["ts"]) for s in slots if spot_price(s) is not None}
    for slot in sorted((s for s in slots if negative_price(s)), key=lambda s: s["ts"]):
        start = int(slot["ts"])
        day = time.strftime("%Y-%m-%d", time.localtime(start / 1000))
        if day not in shares:
            shares[day] = affected_share(config, day, capacity_kwp)
        if not shares[day]:
            continue
        if (windows and start - windows[-1]["end_ts"] <= 3600000
                and all(ts in known for ts in range(windows[-1]["end_ts"], start, 900000))):
            windows[-1]["end_ts"] = start + 900000
        else:
            windows.append({"start_ts": start, "end_ts": start + 900000})
    return windows


def plan_windows(plan):
    """Gültige Fenster aus einem frischen Speicherplan; über die Frische entscheidet der lesende Dienst."""
    rows = (plan or {}).get("negative_price_windows")
    return [w for w in rows if isinstance(w, dict) and isinstance(w.get("start_ts"), int)
            and isinstance(w.get("end_ts"), int) and w["start_ts"] < w["end_ts"]] if isinstance(rows, list) else []


def active_window(plan, now_ms):
    """Das laufende Fenster oder ``None``."""
    return next((w for w in plan_windows(plan) if w["start_ts"] <= now_ms < w["end_ts"]), None)


def limit_floor(points, windows, lookahead_ms, target_soc, capacity_wh, min_soc, from_ts=0):
    """Begrenzt den Boden der Ladekurve vor jedem Fenster auf Ziel minus Fensterenergie.

    Der Boden steigt nie. Die Regler laden bereits auf den Kurvenwert am Ende ihrer Vorschau; der Sprung zurück auf
    die normale Kurve liegt deshalb eine Vorschau nach dem Fensterbeginn, damit das Laden mit dem Fenster beginnt.
    Der letzte Kurvenpunkt (Tagesziel) und alles bis ``from_ts`` (Zwischenziel des Nutzers) bleiben unverändert.
    """
    points = sorted(({"ts": int(p["ts"]), "soc": float(p["soc"])} for p in points), key=lambda p: p["ts"])
    if len(points) < 2 or capacity_wh <= 0:
        return points, False

    def soc_at(ts):
        for left, right in zip(points, points[1:]):
            if ts <= right["ts"]:
                span = max(1, right["ts"] - left["ts"])
                return left["soc"] + (right["soc"] - left["soc"]) * max(0.0, min(1.0, (ts - left["ts"]) / span))
        return points[-1]["soc"]

    spans, begin = [], max(points[0]["ts"], int(from_ts) + 1 if from_ts else 0)
    for window in windows:
        stop = min(int(window["start_ts"] + lookahead_ms), points[-1]["ts"])
        limit = max(min_soc, target_soc - window["energy_wh"] / capacity_wh * 100.0)
        if begin < stop:
            spans.append((begin, stop, limit))
        begin = max(begin, int(window["end_ts"]), stop)

    def limited(ts):
        soc = soc_at(ts)
        return min([soc] + [limit for start, stop, limit in spans if start <= ts < stop])

    times = {p["ts"] for p in points}
    for start, stop, _ in spans:
        times.update(ts for ts in (start - 1, start, stop - 1, stop) if points[0]["ts"] <= ts <= points[-1]["ts"])
    result = [{"ts": ts, "soc": round(limited(ts), 2)} for ts in sorted(times)]
    return result, any(p["soc"] < soc_at(p["ts"]) - 0.05 for p in result)
