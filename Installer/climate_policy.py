"""Reine Entscheidung der Klimaanlagen-Automatik; keine Datei-, Netz- oder Gerätezugriffe.

Stellgröße ist je Innengerät ein Auftrag: Aus, Heizen auf X oder Kühlen auf Y, in der Ruhezeit leise und mit Eco.
Es gilt der oberste zutreffende Rang aus decide_unit(). Unbekannte oder alte Daten geben nichts frei.
"""
from __future__ import annotations

import copy
import math
from datetime import datetime, timedelta

try:
    from .Heat.tariff_shift import tariff_window
except ImportError:
    from Heat.tariff_shift import tariff_window

MIN_HOLD_S = 3600
START_KWH = 2.0
RUN_KWH = 0.5
START_SHARE = 0.25
RUN_SHARE = 0.5
SHARE_WINDOW_S = 900
# Ein Durchlauf je Minute ergibt 14 bis 15 Proben; zwei Drittel davon lassen Lücken bis 5 Minuten zu (LIVE_MAX_AGE_S),
# und eine einzelne Lastspitze zählt höchstens ein Zehntel.
SHARE_MIN_PROBES = 10
HORIZON_S = 86400
PLAN_MAX_AGE_S = 1800
LIVE_MAX_AGE_S = 300
SEASON_MAX_AGE_S = 900
UNIT_MAX_AGE_S = 660
CONFIRM_S = 120
START_CONFIRM_S = 600
OFF_TRIES = 3
ALARM_SHOW_S = 86400
# So spät wird das Ende von „Läuft bis“ noch nachgeholt, etwa nach einem Ausfall von Toshiba.
TIMER_LATE_S = 4 * 3600
RUNNING = ("heat", "cool", "other")
# Tagesmittel draußen: darunter heizt die Automatik nur, darüber kühlt sie nur, dazwischen bleibt die letzte Richtung.
HEAT_BELOW_C, COOL_ABOVE_C = 15, 18
FORECAST_MAX_AGE_S = 86400
MIN_TEMP_C, MAX_TEMP_C, MAX_HEAT_C = 18, 26, 25
DIRECTION = {"HEAT": "heat", "COOL": "cool", "DRY": "cool"}
OPPOSITE = {"heat": "cool", "cool": "heat"}
NIGHT_FIELDS = {"fan": "QUIET", "merit_a": "ECO"}


def number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def normalize_mode(value):
    """Aus, Nur anzeigen oder Steuern. Steuern verlangt den Wert „switch“; frühere Werte schalten nie von selbst."""
    raw = str(value or "off").strip().lower()
    return {"preview": "preview", "schedule": "preview", "auto": "preview", "1": "preview",
            "zeitplan": "preview", "control": "preview", "switch": "control"}.get(raw, "off")


def minute_of_day(value, default):
    """HH:MM als Minute des Tages; ein ungültiger Wert gilt als Vorgabe."""
    for raw in (value, default):
        hour, sep, minute = str(raw or "").strip().partition(":")
        if sep and hour.isdigit() and minute.isdigit() and int(hour) < 24 and int(minute) < 60:
            return int(hour) * 60 + int(minute)
    raise ValueError("Vorgabezeit ungültig")


def temperature(value, default):
    parsed = number(value)
    # Die Geräte kennen nur ganze Grad.
    return int(math.floor(min(MAX_TEMP_C, max(MIN_TEMP_C, default if parsed is None else parsed)) + 0.5))


def settings(config):
    """Einstellungen fürs ganze Haus."""
    return {
        "mode": normalize_mode(config.get("climate_control_mode")),
        "tariff_allowed": str(config.get("climate_power_source") or "").strip().lower() == "tariff",
    }


def unit_settings(stored):
    """Einstellungen eines Innengeräts von der Klima-Seite; fehlende oder ungültige Werte gelten als Vorgabe."""
    stored = stored if isinstance(stored, dict) else {}
    mode, outdoor = stored.get("quiet_mode"), number(stored.get("outdoor"))
    return {
        "heat_c": min(temperature(stored.get("heat_c"), 21), MAX_HEAT_C),
        "cool_c": temperature(stored.get("cool_c"), 24),
        "quiet_from": minute_of_day(stored.get("quiet_from"), "22:00"),
        "quiet_to": minute_of_day(stored.get("quiet_to"), "06:00"),
        "quiet_mode": mode if mode in ("off", "quiet_eco", "day") else "quiet_eco",
        "outdoor": outdoor if outdoor in (1, 2, 3) else None,
        "saved_ts": number(stored.get("ts")) or 0,
    }


def quiet_time(cfg, now):
    """Ruhezeit „off“ oder „quiet_eco“, sonst leer. Ortszeit, auch über Mitternacht."""
    local = datetime.fromtimestamp(now)
    minute, start, end = local.hour * 60 + local.minute, cfg["quiet_from"], cfg["quiet_to"]
    inside = start <= minute < end if start <= end else minute >= start or minute < end
    return cfg["quiet_mode"] if inside and cfg["quiet_mode"] != "day" else ""


def tariff_state(config, now):
    """Offenes günstiges Fenster."""
    current = tariff_window(config, now)
    return {"open_until_ts": current["end_ts"] if current["valid"] else None, "reason": current["reason"],
            "usable": current["valid"] or current["reason"] == "outside_cheap_window"}


def grid_share(probes, now):
    """Anteil des Netzstroms am Verbrauch ohne Auto im Mittel der letzten 15 Minuten; None ist unbekannt.

    Haus, Wärmepumpe und Klimaanlage gelten als ein Verbraucher. Eine Probe ist (Zeit, Netzbezug ohne Wallboxen in W,
    Verbrauch ohne Wallboxen in W).
    """
    recent = [probe for probe in probes if 0 <= now - probe[0] < SHARE_WINDOW_S]
    if len(recent) < SHARE_MIN_PROBES:
        return None
    grid, used = (sum(probe[i] for probe in recent) / len(recent) for i in (1, 2))
    return max(0.0, grid) / used if used > 0 else None


def rest_kwh(plan, soc_pct, now, until):
    """Was der Akku bis `until` laut Speicherplan übrig hat.

    Der Plan enthält Haus und Wärmepumpe. Die Klimaanlage steckt ohne eigenen Zähler im Hausverbrauch, mit Zähler nur
    bei eingeschalteter Klima-Prognose; sonst zeigt sie sich im gemessenen Akkustand. Hier wird nichts abgezogen.
    """
    result = {"kwh": None, "valid": False, "reason": "plan_missing", "until_ts": until}
    soc = number(soc_pct)
    if soc is None:
        return {**result, "reason": "e3dc_invalid"}
    if not isinstance(plan, dict) or not isinstance(plan.get("slots"), list):
        return result
    generated = number(plan.get("generated_at_ts_ms"))
    if generated is None or not 0 <= now - generated / 1000 <= PLAN_MAX_AGE_S:
        return {**result, "reason": "plan_stale"}
    capacity = number(plan.get("bat_cap_kwh"))
    if capacity is None or capacity <= 0:
        return {**result, "reason": "plan_incomplete"}
    margins, cursor = [], now
    rows = [row for row in plan["slots"] if isinstance(row, dict)]
    for row in sorted(rows, key=lambda item: number(item.get("start_ts_ms")) or 0):
        start, end = number(row.get("start_ts_ms")), number(row.get("end_ts_ms"))
        if start is None or end is None or end <= start:
            return {**result, "reason": "plan_incomplete"}
        start, end = start / 1000, end / 1000
        if end <= cursor:
            continue
        if cursor >= until:
            break
        contract = row.get("soc_pct") if isinstance(row.get("soc_pct"), dict) else {}
        planned, floor = number(contract.get("end")), number(contract.get("notstrom_floor"))
        if start > cursor or planned is None or floor is None or not (0 <= planned <= 100 and 0 <= floor <= 100):
            return {**result, "reason": "plan_incomplete"}
        if not margins:
            margins.append(soc - floor)
        margins.append(planned - floor)
        cursor = end
    if cursor < until:
        return {**result, "reason": "plan_incomplete"}
    return {**result, "kwh": round(max(0.0, min(margins)) / 100 * capacity, 2), "valid": True, "reason": ""}


def limit_rest(rest, hold, now):
    """Begrenzt den Rest auf das, was die Notstrom-Vorhaltung bis zu ihrem Boden freigibt; None heißt keine Vorhaltung."""
    if hold is None or not rest["valid"]:
        return rest
    stamp, free = hold.get("ts"), hold.get("free_wh")
    # Der Speicherdienst kann zwischen dem Lesen der Uhr und der Datei geschrieben haben.
    if stamp is None or free is None or not -5 <= now - stamp <= LIVE_MAX_AGE_S:
        return {**rest, "kwh": None, "valid": False, "reason": "backup_hold_unknown"}
    return {**rest, "kwh": round(max(0.0, min(rest["kwh"], free / 1000)), 2)}


def day_mean(forecast, now):
    """Mittlere Außentemperatur des laufenden Kalendertags (Ortszeit) aus der Wettervorhersage; None ist unbekannt."""
    hourly = forecast.get("hourly")
    try:
        age = abs(now - datetime.fromisoformat(str(forecast.get("fetched_at"))).timestamp())
    except (ValueError, OverflowError):
        return None
    if age > FORECAST_MAX_AGE_S or not isinstance(hourly, dict):
        return None
    start = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
    slots = [hourly.get(str(ts)) for ts in range(int(start.timestamp()), int((start + timedelta(days=1)).timestamp()), 3600)]
    values = [number(slot.get("temp_c")) if isinstance(slot, dict) else None for slot in slots]
    if any(value is None or abs(value) > 60 for value in values):
        return None
    return round(sum(values) / len(values), 1)


def house_direction(mean, last):
    """Heizen oder Kühlen fürs ganze Haus; None, solange es noch keine Richtung gibt."""
    if mean is not None and mean < HEAT_BELOW_C:
        return "heat"
    if mean is not None and mean > COOL_ABOVE_C:
        return "cool"
    return last if last in OPPOSITE else None


def cooling_block(heat_pump, record, now):
    """Leer, wenn gekühlt werden darf; ohne Wärmepumpe entfällt die Heizzeit."""
    if not heat_pump:
        return ""
    record = record if isinstance(record, dict) else {}
    values = record.get("heatpump") if isinstance(record.get("heatpump"), dict) else {}
    stamp = number(record.get("ts"))
    if (stamp is None or not 0 <= now - stamp <= SEASON_MAX_AGE_S or values.get("season_valid") is not True
            or values.get("season") not in ("summer", "winter")):
        return "Kein Kühlen, Angabe zur Heizzeit fehlt"
    return "Kein Kühlen in der Heizzeit" if values["season"] == "winter" else ""


def clock(ts):
    return datetime.fromtimestamp(ts).strftime("%H:%M")


def usable_report(state):
    """Gemeldete Werte des Innengeräts, None ohne verwertbares Ein/Aus."""
    state = state if isinstance(state, dict) else {}
    if state.get("status") not in ("ON", "OFF") or (state["status"] == "ON" and not state.get("mode")):
        return None
    return {key: state.get(key) for key in ("status", "mode", "target_temp_c", "fan", "merit_a", "indoor_temp_c")}


def _baseline(report):
    if report["status"] == "OFF":
        return {"status": "OFF"}
    return {key: report[key] for key in ("status", "mode", "target_temp_c") if report[key] is not None}


def _matches(report, expected):
    """True, False oder None, wenn ein zu vergleichender Wert in der Rückmeldung fehlt."""
    if not expected:
        return False
    if report["status"] != expected["status"]:
        return False
    if expected["status"] == "OFF":
        return True
    if any(report[key] is not None and report[key] != value for key, value in expected.items()):
        return False
    return None if any(report[key] is None for key in expected) else True


def _send(entry, expect, now, order, before, change, older=None):
    # Ganze Sekunden wie die Lesezeit, sonst gälte eine Meldung nach genau zwei Minuten noch als zu früh.
    entry["sent"] = {"expect": expect, "ts": int(now), "order": order, "before": before, "change": change,
                     "older": older, "lost": False, "tries": 1}


def _send_off(entry, now):
    order = {"action": "off", "temp_c": None, "ts": now}
    _send(entry, {"status": "OFF"}, now, order, entry["order"], True)
    entry["order"] = order
    return {"status": "OFF"}


def _repeat_off(entry, now):
    entry["sent"].update(ts=int(now), tries=entry["sent"]["tries"] + 1)
    return {"status": "OFF"}


def mark_lost(entry, blocked=False):
    """Ein nachweislich nicht gesendetes Einschalten: der alte Auftrag gilt, die Mindestdauer zählt ab dem Versuch.

    Ein Aus bleibt fällig und wird wie ein unbestätigtes begrenzt wiederholt.
    """
    sent = entry["sent"]
    if not sent or sent["expect"]["status"] == "OFF":
        return
    if sent["change"]:
        entry["order"] = dict(sent["before"] or {"action": "off", "temp_c": None}, ts=sent["ts"])
    sent.update(lost=True, blocked=blocked)


def _by_hand(entry, read_ts, text, alarm=False):
    entry.update(manual_since_ts=read_ts, manual_text=text, alarm=alarm, order=None, sent=None, night=None)
    return "manual"


def owns(entry):
    """Eigener Lauf am Gerät: selbst eingeschaltet oder übernommen, oder das eigene Aus ist noch nicht bestätigt."""
    sent = entry.get("sent")
    return not entry["virtual"] and bool((entry.get("order") or {}).get("action") in RUNNING
                                         or (sent and sent["expect"]["status"] == "OFF"))


def _take_values(entry, report, expected, read_ts):
    """Am Gerät eingestellte Werte gelten bis zum nächsten Einschalten durch die Automatik."""
    action, order = {"HEAT": "heat", "COOL": "cool"}.get(report["mode"], "other"), entry["order"]
    temp = expected.get("target_temp_c") if report["target_temp_c"] is None else report["target_temp_c"]
    if (order and order["action"] != "off"
            and (report["mode"], temp) != (expected.get("mode"), expected.get("target_temp_c"))):
        entry["order"] = {**order, "action": "other" if temp is None else action, "temp_c": temp, "by_user_ts": read_ts}
    entry["reference"] = _baseline(report)
    if entry["night"] is not None:
        entry["reference"].update({key: report[key] for key in NIGHT_FIELDS if report[key] is not None})
        # Was in der Ruhezeit von Hand verstellt wurde, stellt ihr Ende nicht zurück.
        entry["night"] = {key: value for key, value in entry["night"].items() if report[key] == NIGHT_FIELDS[key]}
    entry["sent"] = None
    return "ok"


def adopt_report(entry, report, read_ts):
    """Vergleicht die Rückmeldung mit dem eigenen Stand. Rückgabe: ok, manual, unknown oder repeat.

    Geänderte Werte eines laufenden Geräts werden übernommen, jedes Ausschalten am Gerät beendet die Automatik. Von Hand
    eingeschaltet heißt nur: Das Gerät läuft ohne eigenen Auftrag, es gibt keinen weiteren Zustand.
    Ein Aus darf wiederholt werden, ein Einschalten nie: Der alte Stand „aus“ kann auch vom Nutzer kommen.
    """
    sent = entry.get("sent")
    pending = sent if sent and not sent["lost"] and read_ts > sent["ts"] else None
    expected = pending["expect"] if pending else entry["reference"]
    match = _matches(report, expected)
    if match is None:
        return "unknown"
    if match:
        if pending:
            keep = expected if entry.get("night") is not None else {
                key: value for key, value in expected.items() if key not in NIGHT_FIELDS}
            entry.update(reference=keep, order=pending["order"], sent=None)
        return "ok"
    known_on = entry["reference"]["status"] == "ON"
    if not pending:
        if report["status"] == "ON":
            return _take_values(entry, report, expected, read_ts)
        return _by_hand(entry, read_ts, "am Gerät ausgeschaltet")
    age = read_ts - pending["ts"]
    if expected["status"] == "OFF":
        if age < CONFIRM_S:
            return "ok"
        return "repeat" if pending["tries"] < OFF_TRIES else _by_hand(entry, read_ts, "Ausschalten nicht bestätigt", True)
    if report["status"] == "OFF":
        if known_on:
            return _by_hand(entry, read_ts, "am Gerät ausgeschaltet")
        return "ok" if age < START_CONFIRM_S else _by_hand(
            entry, read_ts, "Einschalten nicht bestätigt oder gleich danach am Gerät ausgeschaltet. Das Gerät kann trotzdem "
            "laufen, bitte am Gerät nachsehen")
    if not known_on and _matches(report, pending["older"]):
        # Der Befehl davor ist angekommen, der letzte noch nicht.
        entry["reference"], known_on = _baseline(report), True
    if known_on and age < START_CONFIRM_S and _matches(report, entry["reference"]):
        return "ok"
    return _take_values(entry, report, expected, read_ts)


def same_outdoor(cfg_a, cfg_b):
    """Ohne Angabe gelten zwei Innengeräte als am selben Außengerät."""
    return None in (cfg_a["outdoor"], cfg_b["outdoor"]) or cfg_a["outdoor"] == cfg_b["outdoor"]


def direction(entry, report):
    """Laufende Richtung eines Innengeräts nach Auftrag oder Rückmeldung."""
    order = (entry or {}).get("order") or {}
    if order.get("action") in ("heat", "cool"):
        return order["action"]
    return DIRECTION.get(report["mode"]) if report and report["status"] == "ON" else None


def _is_fresh(unit, now):
    return unit.get("report") is not None and unit["read_ts"] is not None and 0 <= now - unit["read_ts"] <= UNIT_MAX_AGE_S


def _hand_view(entry, unit, now):
    if entry.get("alarm") and _is_fresh(unit, now) and unit["report"]["status"] == "OFF":
        entry.update(alarm=False, manual_text="am Gerät ausgeschaltet")
    since, back = clock(entry["manual_since_ts"]), "E3DC-Control ändert von selbst nichts, bis hier wieder „Automatik“ gewählt wird"
    text = "Beobachten seit %s: %s. %s" % (since, entry["manual_text"], back)
    if entry.get("alarm"):
        text = ("Das Gerät hat das Ausschalten bis %s nicht bestätigt und läuft vermutlich weiter. Bitte am Gerät oder in "
                "der Toshiba-App ausschalten. %s" % (since, back))
    return {"control": "manual", "rank": 1, "since_ts": entry["manual_since_ts"], "hold_until_ts": None, "text": text,
            "warning": bool(entry.get("alarm"))}


def _silent_view(entry, unit):
    """Toshiba antwortet nicht; ein eigener Lauf läuft dann ohne E3DC-Control weiter."""
    text = "Toshiba antwortet nicht" + (", letzter Stand " + clock(unit["read_ts"]) if unit["read_ts"] else "")
    running = owns(entry)
    if running:
        text += (". Das Gerät läuft vermutlich weiter (letzter Auftrag %s) und lässt sich gerade nur am Gerät oder in der "
                 "Toshiba-App ausschalten" % clock(entry["order"]["ts"]))
    return {"control": "automatic", "rank": 1, "since_ts": None, "hold_until_ts": None, "text": text, "warning": running}


def _new_entry(unit, real):
    return {"choice_ts": unit["choice_ts"], "name": unit["name"], "reference": _baseline(unit["report"]), "order": None,
            "sent": None, "night": None, "manual_since_ts": None, "manual_text": None, "alarm": False, "virtual": not real}


def _repeat_text(entry):
    return "Ausschalten nicht bestätigt, Versuch %d von %d" % (entry["sent"]["tries"], OFF_TRIES)


def close_unit(unit, entry, now):
    """Regelung abgeschaltet: Ein eigener Lauf endet mit einem bestätigten Aus. Ohne Anzeige ist nichts mehr zu tun."""
    entry = copy.deepcopy(entry)
    if unit.get("choice") == "manual":
        return None, None, None
    verdict = "ok"
    if entry["manual_since_ts"] is None:
        if not _is_fresh(unit, now):
            return entry, _silent_view(entry, unit), None
        verdict = adopt_report(entry, unit["report"], unit["read_ts"])
    if entry["manual_since_ts"] is not None:
        view = _hand_view(entry, unit, now)
        show = entry.get("alarm") and now - entry["manual_since_ts"] < ALARM_SHOW_S
        return entry, view if show else None, None
    if verdict == "unknown":
        return entry, _silent_view(entry, unit), None
    if not owns(entry):
        return entry, None, None
    view, command = {"control": "automatic", "rank": 2, "since_ts": None, "hold_until_ts": None, "warning": False,
                     "text": "Ausschalten gesendet, wartet auf die Bestätigung"}, None
    if verdict == "repeat":
        command = _repeat_off(entry, now)
        view["text"] = _repeat_text(entry)
    elif not entry["sent"] or entry["sent"]["expect"]["status"] != "OFF":
        command = _send_off(entry, now)
    return entry, view, command


def switch_off(unit, entry, now):
    """Klick auf „Ausschalten“: ein bestätigtes Aus ohne Mindestlaufzeit, danach gilt „Beobachten“."""
    view, command = {"control": "manual", "rank": 1, "since_ts": None, "hold_until_ts": None, "warning": False,
                     "text": "Beobachten, E3DC-Control ändert von selbst nichts"}, None
    since = unit["read_ts"] - unit["choice_ts"] if _is_fresh(unit, now) else None
    if entry and (owns(entry) or entry["choice_ts"] == unit["choice_ts"]):
        entry, closing, command = close_unit(unit, entry, now)
        entry["choice_ts"], view = unit["choice_ts"], closing or view
    elif since is None or since <= 0:
        view["text"] = "Ausschalten gewählt, wartet auf die nächste Meldung von Toshiba"
    elif since <= (TIMER_LATE_S if unit.get("timer") else UNIT_MAX_AGE_S):
        entry = _new_entry(unit, True)
        if unit["report"]["status"] == "ON" or unit.get("hand_on"):
            command = _send_off(entry, now)
            view["text"] = "Ausschalten gesendet, wartet auf die Bestätigung"
    return entry, {**view, "control": "manual"}, command


def take_over(entry, unit, facts):
    """Der Klick auf „Automatik“ übernimmt ein laufendes Gerät mit den eigenen Einstellungen. Gibt den Befehl zurück."""
    cfg, report = unit["cfg"], unit["report"]
    # Mit dem Klick entscheidet die Automatik: Das Gerät läuft in ihrer Richtung weiter.
    action = facts["direction"]
    if action is None or (action != DIRECTION.get(report["mode"]) and (
            OPPOSITE[action] in unit["opposite"] or (action == "cool" and facts["cooling_block"]))):
        return None
    temp = cfg["heat_c"] if action == "heat" else cfg["cool_c"]
    entry["order"] = {"action": action, "temp_c": temp, "ts": unit["choice_ts"]}
    if (report["mode"], report["target_temp_c"]) == (action.upper(), temp):
        return None
    return {"status": "ON", "mode": action.upper(), "target_temp_c": temp}


def hand_on(record, now):
    """Gerade von Hand eingeschaltet: Ein „Ausschalten“ geht auch hinaus, solange Toshiba noch „aus“ meldet."""
    return bool(record and now - (record.get("on_ts") or 0) <= START_CONFIRM_S)


def hand_order(unit, hand, record, busy, emergency, now):
    """Bedienung im Fenster der Klima-Seite. Gibt (Merker, Anzeige, Befehl oder None) zurück.

    Sie wirkt wie eine Bedienung in der Toshiba-App: ein Befehl je Eingabe, keine Wiederholung, kein eigener Auftrag. Was sie
    für die Automatik bedeutet, entscheidet allein deren Vergleich mit der nächsten Rückmeldung.
    """
    ts, command = number(hand.get("ts")), hand.get("command")
    if ts is None or ts > now + 300 or not isinstance(command, dict) or not command:
        return record, None, None
    fresh, report = _is_fresh(unit, now), unit.get("report")
    if not record or record["ts"] != ts:
        # Was noch unbestätigt unterwegs ist, wird zusammen mit der neuen Eingabe erwartet.
        base = {"ts": ts, "command": {**(record["command"] if record and record["state"] == "sent" else {}), **command}, "sent_ts": now,
                "on_ts": (record or {}).get("on_ts")}
        if now - ts > UNIT_MAX_AGE_S:
            record = {**base, "state": "failed", "text": "Toshiba war zu lange nicht verbunden"}
        elif busy or not fresh or unit["read_ts"] < int(ts):
            return record, {**base, "state": "waiting", "text": ""}, None
        elif emergency and report["status"] == "OFF":
            record = {**base, "state": "failed", "text": "Im Notstrombetrieb schaltet E3DC-Control nichts ein"}
        else:
            record = {**base, "state": "sent", "text": "", "on_ts": now if command.get("status") == "ON" else base["on_ts"]}
            return record, record, command
    elif record["state"] == "sent":
        if fresh and unit["read_ts"] > record["sent_ts"] and all(report.get(key) in (None, value) for key, value in command.items()):
            record = {**record, "state": "confirmed"}
        elif now - record["sent_ts"] > START_CONFIRM_S:
            record = {**record, "state": "unconfirmed"}
    return record, record, None


SHARE_UNKNOWN_TEXT = "Messwerte zum Netzbezug der letzten 15 Minuten fehlen"


def _off_text(facts, running):
    rest, share = facts["rest"], facts["grid_share"]
    if not facts["e3dc_valid"]:
        return "Aus, keine gültigen Werte vom E3DC"
    if not rest["valid"]:
        return ("Aus, Angaben zur Notstrom-Vorhaltung fehlen" if rest["reason"] == "backup_hold_unknown"
                else "Aus, der Speicherplan fehlt oder ist veraltet")
    if rest["kwh"] < RUN_KWH:
        return "Aus, der Akku wird fürs Haus gebraucht"
    return ("Aus: " if running else "Wartet: ") + (
        SHARE_UNKNOWN_TEXT if share is None else "Haus bezieht gerade Strom aus dem Netz")


def decide_unit(unit, entry, facts):
    """Ein Auftrag je Innengerät und Durchlauf. Gibt (Merker, Anzeige, Befehl oder None) zurück.

    unit: name, cfg, choice (automatic/manual/off), choice_ts, choice_live (Sendeweg offen), report, read_ts, opposite (Richtungen)
    facts: now, cfg, emergency, e3dc_valid, rest, grid_share, share_pending, window_until_ts, cooling_block, real, hand_before_ts,
           direction (heat/cool/None), outdoor_mean_c
    """
    now, cfg, report = facts["now"], unit["cfg"], unit.get("report")
    entry = copy.deepcopy(entry) if entry else None
    view = {"control": "manual", "rank": 1, "since_ts": None, "hold_until_ts": None, "warning": False,
            "text": "Beobachten, E3DC-Control ändert von selbst nichts"}
    chosen = (unit.get("choice") == "automatic" and unit.get("choice_ts") is not None
              and facts["hand_before_ts"] < unit["choice_ts"] <= now + 300 and unit["choice_live"] >= facts["real"])
    if not chosen:
        return None, view, None
    fresh, taken, before = _is_fresh(unit, now), None, None
    if not entry or entry["choice_ts"] != unit["choice_ts"]:
        # Der Klick übernimmt das Gerät mit einem Stand, der nach dem Klick gelesen wurde.
        if not fresh or unit["read_ts"] <= unit["choice_ts"]:
            return entry, {**view, "control": "automatic",
                           "text": "Automatik gewählt, wartet auf die nächste Meldung von Toshiba"}, None
        entry = _new_entry(unit, facts["real"])
        if report["status"] == "ON" and unit["read_ts"] - unit["choice_ts"] <= UNIT_MAX_AGE_S:
            taken = take_over(entry, unit, facts)
            if entry["order"]:
                before = {**entry["order"], "temp_c": report["target_temp_c"]}
    elif entry["virtual"] == facts["real"]:
        # Nur angezeigte Aufträge sind am Gerät nie angekommen; umgekehrt endet ein eigener Lauf vorher in close_unit().
        entry.update(order=None, sent=None, night=None, virtual=not facts["real"])
    verdict = "ok"
    if entry["manual_since_ts"] is None and fresh:
        verdict = adopt_report(entry, report, unit["read_ts"])
    if entry["manual_since_ts"] is not None:
        return entry, _hand_view(entry, unit, now), None
    view["control"] = "automatic"
    if not fresh or verdict == "unknown":
        return entry, _silent_view(entry, unit), None
    if verdict == "repeat":
        command = _repeat_off(entry, now)
        return entry, {**view, "rank": 2, "text": _repeat_text(entry), "action": "off", "target_temp_c": None}, command

    order, sent = entry["order"], entry["sent"]
    action = order["action"] if order else None
    running, goal = action in RUNNING, {"heat": cfg["heat_c"], "cool": cfg["cool_c"]}
    room, rest = number(report["indoor_temp_c"]), facts["rest"]
    window_until = facts["window_until_ts"] if facts["cfg"]["tariff_allowed"] else None
    window_open = window_until is not None
    share = facts["grid_share"]
    # Nach einem Dienststart ist das Mittel kurz unbekannt: Das beendet keinen Lauf, gibt aber keinen Start frei.
    own_run = facts["share_pending"] if share is None else share <= RUN_SHARE
    run_ok = facts["e3dc_valid"] and (window_open or (rest["valid"] and rest["kwh"] >= RUN_KWH and own_run))
    window_start = window_open and window_until - now >= MIN_HOLD_S
    own_rest = rest["valid"] and rest["kwh"] >= START_KWH
    own_start = own_rest and share is not None and share <= START_SHARE
    source = "aus eigenem Strom" if own_start or not window_open else "im günstigen Fenster"
    new, rank, text, quiet = None, 8, "", quiet_time(cfg, now)
    # Läuft ohne eigenen Auftrag: von Hand eingeschaltet. Die Automatik schaltet es nicht aus, sie übernimmt es beim Start.
    by_hand = report["status"] == "ON" and not running and not (sent and sent["expect"]["status"] == "OFF")

    # „Läuft 2 Stunden“ gilt nur dem Handlauf: Mit dem Ende oder der Übernahme durch die Automatik ist die Laufzeit erledigt.
    timer = unit.get("until_ts")
    timed = by_hand and timer is not None and timer != entry.get("until_done")
    if timed and 0 <= now - timer <= TIMER_LATE_S:
        rank, text, new, by_hand = 2, "Laufzeit vorbei, wird ausgeschaltet", "off", False
    elif facts["emergency"]:
        rank, text, new = 2, "Aus wegen Notstrom", "off" if running else None
    elif order and now - order["ts"] < MIN_HOLD_S:
        rank, until = 3, clock(order["ts"] + MIN_HOLD_S)
        text = ("Läuft noch mindestens bis " if running else "Bleibt aus, mindestens bis ") + until
        view["hold_until_ts"] = order["ts"] + MIN_HOLD_S
    elif quiet == "off":
        rank, text, new = 4, "Aus, Ruhezeit bis %02d:%02d" % divmod(cfg["quiet_to"], 60), "off" if running else None
    elif not run_ok:
        rank, text, new = 4, _off_text(facts, running), "off" if running else None
    elif room is None:
        rank, text = 1, "Toshiba meldet keine Raumtemperatur"
    elif action == "heat" and room >= order["temp_c"] + 1:
        rank, text, new = 5, "Aus, Raum ist warm genug", "off"
    elif action == "cool" and room <= order["temp_c"] - 1:
        rank, text, new = 5, "Aus, Raum ist kühl genug", "off"
    elif not running:
        wanted = facts["direction"]
        if wanted is None:
            text = "Wartet, Heizen oder Kühlen steht noch nicht fest: " + (
                "Die Wettervorhersage für heute fehlt" if facts["outdoor_mean_c"] is None else
                "Tagesmittel draußen " + str(facts["outdoor_mean_c"]).replace(".", ",") + " °C")
        elif room > goal["heat"] - 1 if wanted == "heat" else room < goal["cool"] + 1:
            if room >= max(goal.values()) + 1 or room <= min(goal.values()) - 1:
                text = "Kein Kühlen, die Richtung ist Heizen" if wanted == "heat" else "Kein Heizen, die Richtung ist Kühlen"
        else:
            temp = goal[wanted]
            rank = 6 if wanted == "heat" else 7
            if wanted == "cool" and facts["cooling_block"]:
                rank, text = 8, facts["cooling_block"]
            elif OPPOSITE[wanted] in unit["opposite"]:
                rank, text = 8, "Wartet, am selben Außengerät läuft die Gegenrichtung"
            elif by_hand and DIRECTION.get(report["mode"]) not in (None, wanted):
                rank, text = 8, "Wartet, das Gerät läuft in der Gegenrichtung"
            elif any(quiet_time(cfg, now + step) == "off" for step in range(0, MIN_HOLD_S, 60)):
                rank, text = 8, "Wartet, in weniger als 60 Minuten beginnt die Ruhezeit"
            elif own_start or window_start:
                new = wanted
            else:
                rank, text = 8, ("Wartet, für einen Start bleibt zu wenig eigener Strom übrig" if not own_rest else
                                 "Wartet: " + SHARE_UNKNOWN_TEXT if share is None else
                                 "Wartet: Haus bezieht noch zu viel Strom aus dem Netz")
        if not text and new is None:
            text = "Aus, die Raumtemperatur passt"

    if (running and new is None and rank != 2 and action != "other" and order["temp_c"] != goal[action]
            and cfg["saved_ts"] > order.get("by_user_ts", 0)
            and (not sent or (sent["lost"] and now - sent["ts"] >= MIN_HOLD_S))):
        # Auf der Klima-Seite gespeichert: gilt sofort, die Laufzeit zählt weiter.
        before, order = order, {"action": action, "temp_c": goal[action], "ts": order["ts"]}
        taken = {"status": "ON", "mode": action.upper(), "target_temp_c": goal[action]}
    before, command = before or order, None if new else taken
    if new:
        order = {"action": new, "temp_c": None if new == "off" else temp, "ts": now}
        running = new != "off"
        command = {"status": "OFF"} if new == "off" else {
            "status": "ON", "mode": new.upper(), "target_temp_c": temp}
        view["hold_until_ts"] = now + MIN_HOLD_S
        if by_hand and (report["mode"], report["target_temp_c"]) == (new.upper(), temp):
            new = command = None
    if timer is not None and (running or timer <= now):
        entry["until_done"] = timer
    if by_hand and not running:
        text = "Von Hand eingeschaltet, " + (
            "E3DC-Control schaltet um %s aus, wenn die Automatik nicht vorher übernimmt" % clock(timer) if timed and timer > now
            else "läuft mit den Werten vom Gerät, bis die Automatik selbst einschalten würde")
    elif running and (not text or rank == 8):
        text = "%s auf %s °C %s" % ("Heizt" if order["action"] == "heat" else "Kühlt", order["temp_c"], source)
        if order["action"] == "other":
            text = {"DRY": "Entfeuchtet", "FAN": "Lüftet"}.get(report["mode"], "Läuft in der Betriebsart des Geräts")
    if running and order.get("by_user_ts"):
        text += " (am Gerät gewählt, gilt bis zum nächsten Einschalten)"
    entry["order"] = order

    if running and rank != 1:
        extra = {}
        if quiet == "quiet_eco" and (new or entry["night"] is None):
            if entry["night"] is None:
                eco = new or report["mode"] in ("HEAT", "COOL", "AUTO")
                entry["night"] = {key: report[key] for key in NIGHT_FIELDS
                                  if report[key] is not None and not str(report[key]).startswith("0x")
                                  and (eco or key != "merit_a")}
            extra = {key: NIGHT_FIELDS[key] for key in entry["night"]}
        elif quiet != "quiet_eco" and entry["night"] is not None:
            extra, entry["night"] = entry["night"], None
        if extra:
            command = {**(command or {}), **extra}
    if command and facts["real"]:
        # Die Nachtstellung baut auf einem noch unbestätigten Befehl auf, nicht auf dem Stand davor.
        pending = sent if sent and not sent["lost"] else None
        base = {} if new or taken else (pending or {}).get("expect", entry["reference"])
        carried = not new and pending is not None and pending["change"]
        _send(entry, {**base, **command}, now, order, pending["before"] if carried else before,
              bool(new or taken) or carried, pending["expect"] if pending else None)
    if rank == 3 and not command and sent and not sent["lost"]:
        text = "Gesendet, wartet auf die Bestätigung"
    elif rank == 3 and not command and sent:
        text = ("Schaltet nicht, die Registrierung bei Toshiba ist gescheitert" if sent.get("blocked") else
                "Befehl wurde nicht gesendet, nächster Versuch ab " + clock(sent["ts"] + MIN_HOLD_S))
    shown = None if by_hand and not running else order
    view.update(rank=rank, text=text, action=shown["action"] if shown else None, target_temp_c=shown["temp_c"] if shown else None)
    return entry, view, command
