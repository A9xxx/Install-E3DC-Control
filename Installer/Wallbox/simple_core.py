"""Ein Wallbox-Regler auf dem zugeteilten Speicherbudget, ohne Ein-/Ausgabe.

Alle Zeiten sind monotone Sekunden aus dem Aufrufer. ``decide`` pflegt nur
Qualifizierungszeiten. Erst ``acknowledge`` übernimmt quittierte Ausgänge.
Das Budget ist absolut: die eigene Ladeleistung wird niemals abgezogen.
"""
import math

from .phase_transition import planned_reservation_power_w

# Führt die neue Speicherregelung, braucht ein Start aus Sonne 60 s lang das 1,1-Fache der Mindestladeleistung, der
# Stopp bleibt beim 1,0-Fachen (R-WB-31): Die Lücke dazwischen ist die Start-/Stopphysterese. Starts aus Netz oder
# Akkuanteil und alle Starts unter dem bisherigen Speicherregler bleiben beim 1,0-Fachen.
START_FACTOR = 1.1
# Budgetquelle der neuen Speicherregelung (Quellenbuchung des Kerns) in der Budgetdatei des Speicherdienstes. Fehlt sie,
# ist sie eine andere oder ist das Budget nicht frisch und gültig, gilt das 1,0-Fache.
STORAGE_CORE_BUDGET_SOURCE = "consumer_source_booking"


def number(value):
    """Unbekannte Werte bleiben unbekannt, insbesondere bool und NaN."""
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _floor(value, step):
    return round(math.floor((value + 1e-9) / step) * step, 6)


def _since(state, key, now, active):
    if not active:
        state.pop(key, None)
        return 0.0
    if number(state.get(key)) is None:
        state[key] = now
    return max(0.0, now - state[key])


def _frame_floor(state, house, now):
    """Kleinster elektrischer Rahmen der letzten ``RAISE_HOLD_S`` Sekunden.

    Je Box ein kleiner Zustand: Beginn des laufenden Fensters und je Fenster
    der kleinste Rahmen. Ein unbekannter Rahmen wird nicht eingetragen.
    """
    count = int(RAISE_HOLD_S // FRAME_WINDOW_S) + 1
    row = state.get("frame_low") if isinstance(state.get("frame_low"), dict) else {}
    start = number(row.get("t"))
    lows = list(row.get("low") or [])
    if start is None or now < start or len(lows) != count:
        start, lows = now, [None] * count
    shift = int((now - start) // FRAME_WINDOW_S)
    if shift > 0:
        lows = (lows + [None] * shift)[-count:]
        start += shift * FRAME_WINDOW_S
    if house is not None:
        lows[-1] = house if lows[-1] is None else min(lows[-1], house)
    state["frame_low"] = dict(t=start, low=lows)
    known = [value for value in lows if value is not None]
    return min(known) if known else None


# Getragene Überschreitung am Hausanschluss je Phase, solange Wallboxen auf
# dem Mindeststrom stehen (Schranke 3).
TOLERATED_OVERLOAD_S = 30.0
TOLERATED_OVERLOAD_FACTOR = 1.3
# Trägt der Rahmen den Mindeststrom, stoppt eine Box nur, wenn sie der Absenkung
# am elektrischen Rahmen nicht folgt: mäßig nach 30 s, über dem 1,3-Fachen nach
# 20 s ab dem Absenkbefehl, jeweils mit einer danach gemessenen Zählerprobe.
STRONG_OVERLOAD_S = 20.0
# Anheben am elektrischen Rahmen erst, wenn der Rahmen das höhere Soll so lange
# trägt: Obergrenze ist der kleinste Rahmen der letzten 120 s, gemerkt in
# Fenstern zu 60 s (ein Tal wirkt 120 bis 180 s). Ein taktender Verbraucher senkt
# so einmal; angehoben wird erst nach dem Takten. Absenken bleibt sofort.
RAISE_HOLD_S = 120.0
FRAME_WINDOW_S = 60.0
CURRENT_ACK_SETTLE_S = 30.0
# Die Messung vor einem Befehl ist Bezug der Folgeprüfung nur, solange sie frisch
# ist (dieselbe Frist wie für einen Live-Wert).
MEASURED_BEFORE_MAX_AGE_S = 10.0
# „Lädt wirklich“ endet erst nach 45 s unter 300 W (vorhandene Regel für Planer
# und Speicher); ein Wechsel um 0,5 kW macht aus einem ladenden Auto kein ruhendes.
REAL_CHARGE_END_W = 300.0
REAL_CHARGE_END_S = 45.0
# Gemeinsame Datenfrist der laufenden Ladung: Fehlen Kerneingänge (Phasenwerte
# des E3DC-Leistungsmessers, Boxstatus nach dem 10-s-Halt, Budget), hält die Box
# den Mindeststrom höchstens so lange und stoppt dann.
DATA_TIMEOUT_S = 60.0


def offer_idle(snapshot, state, now, active=None, budget=False):
    """Stehendes Angebot ohne Abnahme: gilt wie eine Box ohne Auto (R-WB-01).

    Nur mit frischem Status, nach quittiertem Start bzw. quittierter Erhöhung,
    außerhalb einer Phasenfolge und bei der nativen Box nur mit frisch
    gemeldeter Freigabe (nicht abgebrochen). Der Kern lässt das Angebot sofort
    stehen, sobald das Auto nicht lädt. Für Budget und gemeinsame Zuteilung
    (``budget=True``) gilt das Auto erst als ruhend, wenn „lädt wirklich“
    geendet hat; ein Wechsel um 0,5 kW verschiebt so keinen Anteil.
    """
    s = snapshot if isinstance(snapshot, dict) else {}
    state = state if isinstance(state, dict) else {}
    if active is None:
        active = bool(s.get("charging") is True or state.get("session_active")
                      or s.get("phase_in_progress") is True)
    power = number(s.get("power_w"))
    if s.get("status_valid") is True and (s.get("charging") is True
                                         or (power is not None and power >= REAL_CHARGE_END_W)):
        state["draw_seen_ts"] = float(now)
    seen = number(state.get("draw_seen_ts"))
    return bool(active and s.get("connected") is True and s.get("charging") is not True
                and s.get("status_valid") is True and s.get("phase_in_progress") is not True
                and not state.get("phase_resume_pending") and not state.get("stop_acknowledged")
                and (state.get("current_ack") or {}).get("acknowledged") is not False
                and (not budget or seen is None or float(now) - seen >= REAL_CHARGE_END_S)
                and not (s.get("native") is True and s.get("abort_active") is not False))


def below_offer_since(state, power_w, phases, now, connected=True, claim=True, charging=False):
    """Seit wann das angesteckte Auto weniger nimmt als sein Angebot, sonst None (monotone Uhr).

    Weniger heißt: Die Messung liegt mehr als 1 A je Phase unter dem anliegenden Strom; ein volles Auto ist derselbe
    Fall mit 0 W. Die Uhr läuft ab der Minderabnahme und nicht ab dem letzten Strombefehl: Neue Befehle bei
    wechselnder Sonne beginnen sie nicht neu. Eine Box, die auf ihren Start wartet, hat noch kein Angebot (None).
    ``claim=False`` (pausiert, voll gemeldet, nur beobachtet) meldet keinen Startanspruch an; ein unbekannter Strom
    zählt bei messbarer Ladung als Minderabnahme, gebucht wird dann die Messung."""
    power, amp = number(power_w), number(state.get("output_amp"))
    if power is None and connected:
        return state.get("below_offer_ts")
    offer = state.get("session_active") is True and not state.get("phase_resume_pending")
    if not connected or not (offer or charging or not claim) or (
            claim and amp and power >= (amp - 1.0) * 230.0 * phases):
        state.pop("below_offer_ts", None)
        return None
    return state.setdefault("below_offer_ts", float(now))


def support_authorized(snapshot):
    """Speicher-Veto vor Kurvenklasse; keine Freigabe aus fehlendem SoC."""
    if snapshot.get("battery_support_authorized") is False:
        return False
    if snapshot.get("predump_active") is True:
        return (snapshot.get("battery_support_authorized") is True
                and snapshot.get("soc_valid") is True and snapshot.get("floor_open") is True)
    mode = snapshot.get("mode")
    curve = snapshot.get("curve_support") or {}
    if mode in (4, 5, 12):
        return snapshot.get("soc_valid") is True and snapshot.get("floor_open") is True
    if mode == 3:
        return snapshot.get("explicit_support") is True
    if mode == 2:
        if curve.get("contingent_exhausted") is True:
            return False
        return bool(curve.get("authorized") is True and (
            curve.get("relation") != "below_floor" or (
                curve.get("contingent_applicable") is True
                and curve.get("contingent_exhausted") is not True
                and (number(curve.get("support_wh_remaining")) or 0) > 0)))
    return False


def energy_source(snapshot):
    """Anteilsquelle und Haltestützung sind getrennte Wahrheiten."""
    if snapshot.get("observe_only") is True or snapshot.get("mode") == 0:
        return None
    if snapshot.get("local_grid_allowed") is True:
        return "grid"
    if ((snapshot.get("mode") in (4, 5, 12) or snapshot.get("predump_active") is True)
            and snapshot.get("soc_valid") is True
            and snapshot.get("floor_open") is True
            and snapshot.get("battery_support_authorized") is True):
        return "battery"
    return "pv"


def energy_shares(boxes, budget_w, budget_pv_w, distribution=0, peak_w=None):
    """Absolute Anteile: Netz ohne Budget, Akku zuerst, danach verbleibende PV.

    Die elektrische Prüfung mit Phasenlage erfolgt anschließend im Zuteiler.
    Der Speicher zählt Netzboxen im Gesamtbudget mit. Ihre frische
    Messleistung wird dort genau einmal abgezogen, niemals vom PV-Rahmen.
    ``peak_w`` ist der Rahmen der Lastspitzenkappung für alle Ladepunkte
    (erlaubter Restbezug der Viertelstunde ohne die Wallboxen); er wird in
    der Verteilreihenfolge auf die Anteile gelegt (``peak_w`` je Box).
    """
    total = number(budget_w)
    pv = number(budget_pv_w)
    result = {box["id"]: dict(source=energy_source(box), share_w=0.0) for box in boxes}
    grid_power = measured_grid_power([box for box in boxes
        if result[box["id"]]["source"] == "grid"])
    if total is not None:
        total = max(0.0, total-grid_power) if grid_power is not None else (
            min(total, pv) if pv is not None else None)

    def limits(box):
        phases = box.get("phases")
        lo, hi = number(box.get("min_amp")), number(box.get("max_amp"))
        if phases not in (1, 2, 3) or lo is None or hi is None:
            return None
        return lo*230*phases, max(0.0, hi)*230*phases

    def distribute(group, available):
        if available is None:
            for box in group:
                result[box["id"]]["share_w"] = None
            return 0.0
        available = max(0.0, available)
        for box in group:
            if limits(box) is None:
                result[box["id"]]["share_w"] = None
        group = [box for box in group if limits(box) is not None
                 and box.get("eligible", True) is True]
        from .distribution import order_key
        group.sort(key=lambda box: order_key(box, distribution))
        if distribution not in (1, 2) and group and available >= sum(limits(box)[0] for box in group):
            remaining = list(group)
            # Gleiche Wattanteile, soweit die unterschiedlichen Minima und Maxima es erlauben.
            while remaining:
                equal = available/len(remaining)
                bound = next((box for box in remaining if equal < limits(box)[0]
                              or equal >= limits(box)[1]), None)
                if bound is None:
                    for box in remaining:
                        result[box["id"]]["share_w"] = equal
                    break
                minimum, maximum = limits(bound)
                value = minimum if equal < minimum else maximum
                result[bound["id"]]["share_w"] = value
                available -= value
                remaining.remove(bound)
        else:
            for box in group:
                minimum, maximum = limits(box)
                # Ohne weiteren Empfänger bleibt das Restangebot sichtbar:
                # Der vorhandene Phasenautomat kann damit den Abstieg qualifizieren.
                alone = sum(box.get("eligible", True) is True and energy_source(box) is not None for box in boxes) == 1
                value = min(maximum, available) if available >= minimum or alone else 0.0
                result[box["id"]]["share_w"] = value
                available -= value
        return sum(result[box["id"]]["share_w"] or 0 for box in group)

    for box in boxes:
        if result[box["id"]]["source"] == "grid" and box.get("eligible", True) is True:
            result[box["id"]]["share_w"] = limits(box)[1] if limits(box) is not None else None
    used = distribute([box for box in boxes if result[box["id"]]["source"] == "battery"], total)
    distribute([box for box in boxes if result[box["id"]]["source"] == "pv"],
               max(0.0, pv-used) if pv is not None else None)
    frame = number(peak_w)
    if frame is not None:
        # Wie der Hausanschluss ein oberer Rahmen, kein zweites Budget.
        from .distribution import order_key
        frame = max(0.0, frame)
        for box in sorted(boxes, key=lambda box: order_key(box, distribution)):
            share = number(result[box["id"]]["share_w"])
            if share is not None:
                result[box["id"]]["peak_w"] = min(share, frame)
                frame -= result[box["id"]]["peak_w"]
    return result


def unplug_offer_target(state, now, *, safe, grid, budget_w, phases, minimum,
                        budget_valid, previous_target):
    """Stehendes Angebot mit den vorhandenen Start- und Unterdeckungsuhren."""
    if not safe or (not grid and not budget_valid) or phases not in (1, 2, 3):
        state.pop("start_since", None)
        state.pop("under_since", None)
        return 0.0
    available = number(budget_w)
    covered = bool(grid or (available is not None and available >= minimum*230*phases))
    qualified = _since(state, "start_since", now, covered)
    under = _since(state, "under_since", now, not covered)
    if grid or (covered and qualified >= 60):
        return minimum
    if previous_target > 0 and (covered or under < 180):
        return minimum
    return 0.0


def measured_grid_power(grid_boxes):
    """Eindeutige frische Messsumme; unbekannt bleibt unbekannt."""
    power = 0.0
    seen = set()
    for box in grid_boxes:
        if box["id"] in seen:
            continue
        seen.add(box["id"])
        age, watts = number(box.get("status_age_s")), number(box.get("power_w"))
        if box.get("status_valid") is not True or age is None or not 0 <= age <= 15 or watts is None or watts < 0:
            return None
        power += watts
    return power


def permitted_grid_import(grid_w, grid_boxes, now):
    """Nur frische gemessene Netzboxleistung abziehen; sonst roher Netzwert."""
    grid = number(grid_w)
    settling = any(box.get("current_acknowledged", True) is not True for box in grid_boxes)
    power = measured_grid_power(grid_boxes)
    return (grid-power if grid is not None and power is not None else grid), settling


def stop_display(reason):
    """Anzeigetext und Abzeichen; der technische Stoppgrund bleibt intern."""
    labels = {
        "user_off": ("Nutzer-Aus: Ladung angehalten", "protection"),
        "manual_pause": ("Ladung manuell pausiert", "protection"),
        "emergency_stop": ("Not-Aus: Ladung bleibt gesperrt", "protection"),
        "electrical_limit": ("Hausanschluss je Phase: Ladung beenden", "protection"),
        "data_timeout": ("Messdaten oder Ladebudget fehlen: Ladung beenden", "protection"),
        "soc_unknown": ("Ladezustand nicht lesbar: Ladung beenden", "protection"),
        "no_vehicle": ("Kein Fahrzeug verbunden", "idle"),
        "no_vehicle_connected": ("Kein Fahrzeug verbunden", "idle"),
        "observe": ("Nur beobachten", "idle"),
        "mode0": ("Nur beobachten", "idle"),
        "window_end": ("Ladefenster beendet", "stopped"),
        "grid_window_end": ("Ladefenster beendet", "stopped"),
        "departure_window": ("Außerhalb des Abfahrtsfensters", "idle"),
        "target_reached": ("Ladeziel erreicht", "idle"),
        "target_kwh_reached": ("Ladeziel erreicht", "idle"),
        "target_soc_reached": ("Ladeziel erreicht", "idle"),
        "support_ended": ("Speicherunterstützung beendet", "stopped"),
        "simple_core_stop": ("Zu wenig Ladeleistung: Ladung beenden", "stopped"),
    }
    return labels.get(reason, ("Ladung beendet", "idle"))


def limit_display_reason(decision):
    """Auskunftsgrund, getrennt vom unveränderten Verhaltensgrund des Kerns."""
    reason = decision.get("reason")
    cause = decision.get("limit_cause")
    if reason == "electrical_limit" and cause == "device_limit":
        return cause
    return reason


def decide(snapshot, state, now, previous_snapshot=None):
    """Liefert höchstens eine Aktion; elektrische und Nutzergrenzen gelten sofort.

    Pflichtwerte tragen ihre Gültigkeit im Schnappschuss. ``share_w`` ist der
    Anteil des vorhandenen Zuteilers in den beobachteten Phasen. ``cap_amp``
    ist dessen elektrischer Deckel, kein zweites Leistungsbudget.
    """
    now = float(now)
    s = snapshot
    if (s.get("connected") is False or (previous_snapshot
            and s.get("plug_session_id")
            and s.get("plug_session_id") != previous_snapshot.get("plug_session_id"))):
        state.pop("charge_seen_ts", None)
        if snapshot.get("unplug_offer_active") is not True:
            state.pop("under_since", None)
    phases = s.get("phases") if s.get("phases") in (1, 2, 3) else None
    minimum = number(s.get("min_amp"))
    maximum = number(s.get("max_amp"))
    step = number(s.get("step_amp"))
    cap = number(s.get("cap_amp"))
    house = number(s.get("house_fuse_cap_amp"))
    # Jeder Managerzyklus trägt den Rahmen ein, auch wenn er absenkt oder wartet.
    frame_low = _frame_floor(state, house, now)
    share = number(s.get("share_w"))
    if s.get("source") == "grid" and maximum is not None and phases:
        # Netzladen nutzt den gültigen elektrischen Rahmen unabhängig vom PV-Budget.
        share = maximum * 230 * phases
    peak = number(s.get("peak_w"))
    if peak is not None and share is not None:
        # Lastspitzenkappung: Rest der Viertelstunde als oberer Rahmen jeder
        # Quelle; reicht er nicht für den Mindeststrom, gilt die Unterdeckung.
        share = min(share, peak)
    offered = number(s.get("offered_amp"))
    power = number(s.get("power_w"))
    if (s.get('native') is True and s.get('abort_restart_seen')
            and state.get('stop_reason') == 'window_end'
            and s.get('local_grid_allowed') is not True):
        # Das beendete Fenster bleibt beim beobachteten Fremdstart beendet,
        # auch wenn die physische Netzsitzung inzwischen abgeschlossen ist.
        s = dict(s, window_ended=True)
    # Nicht-native Ausgänge sind idempotent. Native Flanken folgen allein
    # dem vom Gerätezustand geführten Tor, unabhängig von der Leistung.
    last_stop = number(state.get("last_stop_ts"))
    proof_ts = number(s.get("charge_proof_ts"))
    retry_gap = number(s.get("stop_retry_gap_s"))
    retry_due = bool(s.get('native') is not True and state.get("stop_acknowledged") and last_stop is not None
        and retry_gap is not None and retry_gap > 0 and now-last_stop >= retry_gap
        and proof_ts is not None and proof_ts >= last_stop+retry_gap
        and proof_ts <= now and s.get("fresh_charge_proof") is True
        and s.get("status_valid") is True and s.get("charging") is True)
    takeover = bool(s.get('native') is True and s.get('abort_restart_seen')
                    and state.get('stop_reason') in ('simple_core_stop', 'support_ended'))
    if takeover and s.get('charging') is True:
        # Der beobachtete Fremdstart wird zur normalen Sitzung. Die vorhandenen
        # Qualifizierungen beginnen am beobachteten Ladebeginn, nicht an der
        # früheren EMS-Sitzung. Die Übernahme weiter unten bleibt unverändert.
        state.update(stop_acknowledged=False, session_active=True)
        if offered is not None:
            state['output_amp'] = offered
        if not state.get('external_takeover'):
            state['last_start_ts'] = now
            state['external_takeover'] = True
        state.get('native_edges', {}).update(event={}, own_stop_confirmed=False, restart_seen=False)
    native = (state.get("native_edges") or {}) if s.get("native") is True else {}
    stop_event = native.get("event") or {}
    taken_over, confirmed_at, sent_at = (number(v) for v in (
        state.get("stop_taken_over_at"), native.get("confirmed_mono"), stop_event.get("mono")))
    if (s.get("abort_stop_confirmed") is True and s.get("charging") is not True and state.get("session_active")
            and stop_event.get("action") == "stop" and s.get("phase_in_progress") is not True
            and None not in (taken_over, confirmed_at, sent_at)
            and taken_over <= confirmed_at <= sent_at + 45):
        # Der eigene Stopp wirkt an der E3DC-Box verzögert (bis 30 s, Statusprobe bis 15 s). Kommt seine Bestätigung
        # erst nach der Übernahme, beendet sie die Sitzung; danach gilt der normale Start (R-WB-01). Ein späterer
        # Abbruch ist ein Stopp an der Box und startet nichts.
        acknowledge(state, {"action": "stop", "reason": state.get("stop_reason") or "simple_core_stop"}, now)
    active = bool((s.get("charging") is True)
                  or state.get("session_active") or s.get("phase_in_progress") is True)
    if "session_active" not in state and s.get("status_valid") is True:
        # Nur frische Beobachtung übernehmen, nie den alten Manager-Sollwert.
        state["session_active"] = active
        if active:
            state["last_start_ts"] = now
    base = number(state.get("output_amp"))
    if (state.get("phase_resume_pending") and s.get("status_valid") is True
            and s.get("charging") is not True and offered is not None):
        base = offered
        state["output_amp"] = base
    if base is None:
        base = offered if s.get("status_valid") is True else None
        if base is None and phases and power is not None and s.get("status_valid") is True:
            base = round(power / (230 * phases))
        if base is not None:
            state["output_amp"] = base
    # Ein Auto, das nicht lädt, wird wie eine Box ohne Auto behandelt: Das
    # Angebot bleibt stehen, ohne Absenkung, Unterdeckungsuhr oder Stopp. Das
    # gilt nur mit gemessenen Phasenwerten, gültiger Gruppenzuteilung und einem
    # Anschlussrahmen (ohne die eigenen Wallboxen), der den Mindeststrom der
    # Box trägt; sonst gilt der bisherige Schutz.
    frame = number(s.get("connection_frame_amp"))
    frame_ok = bool(s.get("phase_overload") is not None and share is not None
                    and frame is not None and minimum is not None and frame >= minimum - 1e-6)
    resting = offer_idle(s, state, now, active)
    idle = bool(resting and frame_ok)
    edges = state.setdefault("native_edges", {}) if s.get("native") is True else {}
    measured_frame = bool(s.get("live_valid") is True and s.get("status_valid") is True
        and s.get("phase_overload") is not None and house is not None
        and minimum is not None and step is not None and step > 0)
    if measured_frame and _floor(house, step) >= minimum:
        # Nur ein wieder tragender Messrahmen verwirft den fälligen Stopp,
        # nicht die durch die eigene Absenkung wieder greifende R2-Toleranz.
        edges.pop("electrical_stop_pending", None)

    def result(action="none", target=None, reason="budget", sentence=None, status="idle", target_phases=None):
        if (s.get('native') is True and s.get('abort_start_retry_allowed') is True
                and action in ('none', 'set_current') and reason in ('budget', 'cycle_wait')
                and not s.get('phase_in_progress') and not state.get('phase_resume_pending')
                and share is not None and phases and share >= minimum * 230 * phases):
            # Der vorhandene Easy-Connect-Vertrag besitzt Anzahl und Abstand.
            # Erst nach allen normalen Budget- und Schutzentscheidungen wird
            # daraus wieder ein expliziter Startauftrag durch denselben Ausgang.
            action, reason = 'start', 'native_start_retry'
            target = min(ceiling, max(minimum, _floor(share / (230 * phases), step)))
            sentence, status = 'Freigabe der Box erneut anfordern', 'start_wait'
        started = number(state.get("last_start_ts"))
        if (active and s.get("charging") is not True and s.get("connected") is True
                and not s.get("phase_in_progress") and not state.get("phase_resume_pending")
                and started is not None and now-started >= 30
                and action in ("none", "set_current") and reason in ("budget", "cycle_wait")):
            reason, sentence, status = "vehicle_wait", "Fahrzeug lädt nicht: Angebot bleibt stehen", "hold"
        if reason == "cycle_wait":
            sentence = state.get("last_real_sentence") or sentence
        else:
            state["last_real_sentence"] = sentence or reason
        decision = {"action": action, "target_amp": target,
                    "target_phases": target_phases if target_phases is not None else phases,
                    "reason": reason, "sentence": sentence or reason, "state": status}
        if reason == "electrical_limit" and action != "set_current":
            decision["limit_cause"] = "house_connection"
        return decision

    def stop(reason, protection=True):
        text, display_state = stop_display(reason)
        state.pop("start_since", None)
        if not active:
            for key in ("reserve_phases", "phase_target", "phase_since"):
                state.pop(key, None)
        if s.get('native') is True:
            if s.get('abort_stop_confirmed'):
                return result('stop_confirmed', 0, reason, text, display_state)
            if (reason == "electrical_limit" and edges.get("electrical_stop_pending")
                    and s.get("abort_active") is None):
                sentence = ("Hausanschluss je Phase: Stopp unbestätigt – Zustand der Box "
                            "nicht lesbar; Grenze nicht vollständig eingehalten")
                # Der vorhandene typisierte Mindeststrompfad senkt nur eine
                # frisch belegte laufende Ladung, ohne eine Flanke zu senden.
                if (measured_frame and s.get("charging") is True
                        and s.get("connected") is True and power is not None and power > 250
                        and phases and minimum >= 6 and base is not None and base > minimum
                        and (offered if offered is not None else power / (230 * phases)) > minimum):
                    return dict(result("set_current", minimum, reason, sentence, "protection"),
                                limit_cause="house_connection")
                return result(reason=reason, sentence=sentence, status="protection")
            if (state.get('external_takeover') and not protection and active
                    and (_since(state, 'under_since', now, True) < 180
                         or now - state.get('last_start_ts', now) < 300)):
                return result('set_current', minimum, reason, 'Übernommene Ladung: Mindestladezeit und Unterdeckung abwarten', 'hold')
            if (s.get('abort_stop_allowed') is not True
                    and s.get('abort_error') != 'native_stop_ineffective'):
                return result(reason=reason,
                              sentence=('Stopp wartet auf frischen Zustand der Box'
                                  if s.get('status_valid') is not True or s.get('abort_fresh') is not True else text),
                              status='protection' if display_state == 'protection' else 'stop_wait')
            return result('stop', 0, reason, text, display_state)
        if (not active and not retry_due) or (state.get("stop_acknowledged") and not retry_due):
            return result(reason=reason, sentence=text, status=display_state)
        return result("stop", 0, reason, text, display_state)

    # Nutzer-Aus wird für beobachtete Rollen vom vorgeschalteten Pausenpfad
    # quittiert. Der Kern eröffnet dafür keinen zweiten Stopppfad.
    if s.get("mode") == 0 or s.get("observe_only") is True:
        return result(reason="observe", sentence="Nur beobachten")
    # Sicherheitsnetz für Schranke 1; der Pausenpfad quittiert Nutzer-Aus zuerst.
    if s.get("user_off") is True:
        return stop("user_off")
    if s.get("departure_blocked") is True:
        return stop("departure_window")
    if s.get("window_ended") is True or s.get("target_reached") is True:
        return stop("window_end" if s.get("window_ended") else "target_reached")
    limits_unknown = (minimum is None or maximum is None or step is None or step <= 0
        or minimum <= 0 or maximum < 0 or phases is None or cap is None or house is None)
    invalid = s.get("live_valid") is not True or s.get("status_valid") is not True
    # Alle fehlenden Kerneingänge teilen dieselbe Datenfrist, auch ein
    # ausbleibendes Budget; eine eigene Budgetfrist gibt es nicht. Ein Wechsel
    # der Fehlerart darf weder verlängern noch einen alten Anteil freigeben.
    data_invalid = (invalid or share is None or limits_unknown
        or (s.get("source") != "grid" and s.get("budget_valid") is not True))
    # Eine kurze gültige Probe beendet die bestehende Datenfrist nicht.
    # Die Erholung nutzt dieselben zehn Sekunden wie der kurze Datenhalt.
    if data_invalid:
        state.pop("data_valid_since", None)
    elif number(state.get("invalid_since")) is not None:
        data_invalid = _since(state, "data_valid_since", now, True) < 10
        if not data_invalid:
            state.pop("data_valid_since", None)
    invalid_age = _since(state, "invalid_since", now, data_invalid)
    soc_invalid_age = _since(state, "soc_invalid_since", now,
                             s.get("mode") == 4 and s.get("soc_valid") is not True)
    if (s.get("unplug_offer_active") is True and s.get("connected") is False
            and s.get("charging") is not True):
        # Der Kern führt im Leerlauf schon das stehende Angebot mit genau
        # diesen Uhren. Die spätere Einzelbox-Beobachtung qualifiziert es
        # nicht nochmals und löscht es auch nicht als Phasenfehler.
        state["session_active"] = False
        for key in ("reserve_phases", "phase_target", "phase_since"):
            state.pop(key, None)
        return result(reason="no_vehicle", sentence="Kein Fahrzeug verbunden")
    # Bekannte elektrische Grenzen haben Vorrang vor der Datenfrist.
    # Ein im nativen Flankentor ausstehender Hausanschluss-Stopp bleibt
    # fällig, auch wenn die Absenkung den Zähler unter 1,3 × gebracht hat.
    if edges.get("electrical_stop_pending"):
        return stop("electrical_limit")
    # Slot 0 ist Unterdeckung, kein elektrischer Schutzstopp.
    if not limits_unknown:
        # Vom Hausanschluss belegt jede andere Box ihre Messung, bis zur Quittung
        # eines Starts oder einer Erhöhung ihr Angebot (``house``). Erhöht wird
        # nur in diesem gemessenen Rahmen. Sinkt in diesem Takt eine andere Box,
        # bleibt ein stehender Sollstrom bis zur gemeinsamen Zuteilung; so sinkt
        # bei einer Überschreitung nur die nachrangige Box, ohne Überschwingen.
        room = min(maximum, house)
        if (active and base is not None and not idle and s.get("others_sinking") is True
                and _floor(room, step) >= minimum):
            room = max(room, min(maximum, cap, base))
        hard_ceiling = _floor(room, step)
        ceiling = min(hard_ceiling, _floor(max(minimum, cap) if active else cap, step))
        # Trägt der Rahmen den Mindeststrom, regelt die Box auf den Rahmen. Ein
        # Stopp nach Zeit folgt nur, wenn sie einer Absenkung nicht gefolgt ist
        # und eine danach gemessene Zählerprobe ihre Phase weiter über dem
        # Anschluss zeigt (R-WB-21). Meldet die Box selbst einen
        # anderen Sollstrom (Eingriff in der Hersteller-App), stellt der
        # vorhandene Wiederholungsweg die Vorgabe zurück, ohne Stopp (R-WB-41).
        # Der Merker wird zuerst ausgewertet, damit eine Probe am Anschluss ihn
        # auch dann beendet, wenn die übrigen Bedingungen gerade nicht gelten.
        if (_lowering_not_followed(s, state)
                and hard_ceiling >= minimum and active and not resting and not data_invalid
                and s.get("setpoint_deviation") is not True):
            return stop("electrical_limit")
        # Eine Box, die nichts zieht (ruhendes Auto oder keine Ladung), stoppt
        # hier nur, wenn schon der Anschlussrahmen ihren Mindeststrom nicht trägt;
        # dass die anderen Boxen den Rest belegen, nimmt ihr Angebot nicht weg.
        if hard_ceiling < minimum and not ((resting or not active) and frame_ok):
            if (active and not resting and not data_invalid and _floor(maximum, step) >= minimum
                    and s.get("phase_overload") is False):
                # Reicht der gemessene Rahmen nicht für den Mindeststrom, sinkt
                # eine laufende Box auf den Mindeststrom statt zu stoppen. Eine
                # dabei verbleibende Überschreitung am Anschluss bis 30 s und bis
                # zum 1,3-fachen ist getragen; länger oder höher stoppt der
                # Phasenschutz wie bisher, ebenso bei ungültigen Eingängen oder
                # ohne gültige Gruppenzuteilung (R-WB-26).
                hard_ceiling = ceiling = minimum
            else:
                if (s.get("native") is True and s.get("abort_active") is None
                        and s.get("connected") is True and measured_frame and _floor(house, step) < minimum):
                    edges["electrical_stop_pending"] = True
                return stop("electrical_limit")
    # Gültige Eingänge erholen sich im vorhandenen Datenhalt. Bei einem
    # erneuten Fehler gilt sofort wieder die unveränderte alte Frist.
    if (data_invalid and invalid_age >= DATA_TIMEOUT_S and not idle
            and number(state.get("data_valid_since")) is None):
        return stop("data_timeout")
    if limits_unknown:
        state.pop("start_since", None)
        state.pop("phase_since", None)
        state.pop("phase_target", None)
        state.pop("reserve_phases", None)
        return result(reason="limits_unknown", sentence="Gerätegrenzen oder Phasen unbekannt", status="protection")
    if active and base is not None and base > hard_ceiling + 1e-6 and not idle:
        # Sofort auf den freien Rahmen, abgerundet auf ganze Ampere: strenger als
        # das Geräteraster und ohne Zehntel-Kaskaden (ceiling trägt den Mindeststrom).
        lowered = max(minimum, _floor(ceiling, max(1.0, step)))
        # Nur Auskunft: derselbe Sollstrom und derselbe technische Grund.
        device = number(s.get("device_max_amp", maximum))
        cause, sentence, display = "unknown", "Elektrischer Rahmen: Strom absenken", "protection"
        note = None
        if (device is not None and _floor(device, step) < base - 1e-6
                and _floor(device, step) == hard_ceiling and device <= room + 1e-6
                and _floor(device, step) < _floor(house, step)):
            cause, sentence, display = "device_limit", "Gerätegrenze der Box: Strom begrenzen", "limited"
        elif _floor(house, step) < base - 1e-6:
            cause, sentence = "house_connection", "Hausanschluss je Phase: Strom absenken"
            # Die gemessene Akkuleistung steckt im Rahmen; lädt der Akku, nennt
            # die Meldung das als Zusatz (Rangfolge über die Messung, kein Vorhalt).
            battery = number(s.get("battery_w"))
            note = battery is not None and battery >= REAL_CHARGE_END_W
            if note:
                sentence += " – der Akku lädt mit Vorrang aus dem Netz"
        return dict(result("set_current", lowered, "electrical_limit", sentence, display),
                    limit_cause=cause, battery_note=note)
    if soc_invalid_age >= 10 and s.get("mode") == 4 and s.get("soc_valid") is not True and not idle:
        return stop("soc_unknown")
    # Unbekannter Steckzustand ist keine Trennung: Eine laufende Sitzung geht
    # in den vorhandenen Datenhalt unten (Mindeststrom, nach 60 s Datenstopp).
    if s.get("connected") is False or (s.get("connected") is not True and not (active and data_invalid)):
        state.pop("start_since", None)
        state["session_active"] = False
        for key in ("reserve_phases", "phase_target", "phase_since"):
            state.pop(key, None)
        return result(reason="no_vehicle", sentence="Kein Fahrzeug verbunden")
    if data_invalid and not idle:
        phase_missing = s.get("house_phase_source") == "phases_missing"
        phase_sentence = ("Keine Phasenwerte vom E3DC-Leistungsmesser – Quelle: " + str(s.get("grid_pm_source") or "unbekannt")
                          + ". Im Config-Editor die Zuordnung unter „Wurzelzähler / PM-Index“ prüfen. Eine Änderung wirkt nach einem Neustart des Live-Dienstes.")
        state.pop("rest_since", None)
        state.pop("start_since", None)
        state.pop("phase_since", None)
        state.pop("phase_target", None)
        state.pop("reserve_phases", None)
        if (s.get("phase_in_progress") is True or state.get("phase_resume_pending")) and phase_missing:
            return result(reason="data_stale", sentence=phase_sentence, status="hold")
        if number(state.get("data_valid_since")) is not None or (not phase_missing and invalid and share is not None and invalid_age < 10):
            return result(reason="data_hold", sentence=phase_sentence if phase_missing else "Kurzer Datenhalt ohne Änderung", status="hold" if active else "idle")
        action = "set_current" if active and base is not None and base > minimum + 1e-6 else "none"
        # Eine Box, die nicht lädt, startet im Datenhalt nicht; die Anzeige sagt das statt „Mindeststrom halten“.
        stale = "Veraltete Daten: Mindeststrom halten" if active else "Veraltete Daten: kein Ladestart"
        return result(action, minimum if active else None, "data_stale", phase_sentence if phase_missing else stale, "hold" if active else "idle")

    support = support_authorized(s)
    one_phase_need = planned_reservation_power_w(
        restart_amp=minimum, target_phases=1, current_step_amp=step)
    target_phases = s.get("phase_target") if s.get("phase_target") in (1, 3) else phases
    target_need = one_phase_need if target_phases == 1 and target_phases != phases else minimum * 230 * target_phases
    # Mindesthaltezeit nach einem Phasenwechsel ist die vorhandene Phasensperre
    # der Box (höchstens 480 s): keine Unterdeckungsstopps, nur Schutzstopps.
    phase_hold = s.get("phase_hold") is True
    # Endet die Akkustützung, gilt die normale Unterdeckung: 180 s und
    # Mindestladezeit wie die Ausschaltverzögerung bei evcc, kein Sofortstopp.
    if (state.get("stop_acknowledged") and share < target_need
            and (state.get("stop_reason") == "simple_core_stop" or not support)):
        # Ein weiter anstehender Unterdeckungsstopp bleibt dieselbe Episode,
        # auch wenn die erste Quittung die Qualifizierungsuhr geleert hat.
        return stop("simple_core_stop" if support else "support_ended", False)
    if (state.get("stop_acknowledged") and s.get("status_valid") is True
            and s.get("charging") is True):
        # Der Stoppgrund ist entfallen: laufende Sitzung übernehmen, ohne
        # daraus einen Startbefehl oder eine neue Wiederanlaufsperre abzuleiten.
        state.update(stop_acknowledged=False, session_active=True, stop_taken_over_at=now)
        state.pop("stop_reason", None)
        if offered is not None:
            base = offered
            state["output_amp"] = offered
    # Kurze Fahrzeugpausen gehören zur selben Ladeepisode.
    # Ein ausstehender Stopp eröffnet keine neue Mindestladezeit.
    # Die Episode beginnt mit der ersten beobachteten Ladung, vor der Taktbremse
    # (W6, Bericht 834): Die Mindestladezeit zählt ab der echten Ladeflanke.
    if (s.get("charging") is True and not state.get("stop_acknowledged")
            and not state.get("stop_reason")):
        state.setdefault("charge_seen_ts", now)

    # Optimierung genau im 10-s-Takt; Schutzstopps und Deckel stehen davor.
    last_tick = number(state.get("last_tick"))
    if (last_tick is not None and now - last_tick < 10 - 1e-6
            and not (not active and s.get("source") == "grid")):
        return result(reason="cycle_wait", sentence="Nächsten Regeltakt abwarten", status=state.get("state", "idle"))
    if last_tick is not None and now - last_tick > 30:
        state.pop("start_since", None)
        state.pop("phase_since", None)
        state["import_count"] = 0
    state["last_tick"] = now
    watts_per_amp = 230 * phases
    need = minimum * watts_per_amp
    minimum_time = max(300.0, number(s.get("min_charge_time_s")) or 300.0)
    rest_age = _since(state, "rest_since", now,
        s.get("connected") is True and s.get("charging") is not True and not s.get("phase_in_progress")
        and not state.get("phase_resume_pending") and not state.get("stop_acknowledged"))
    if rest_age >= minimum_time:
        state.pop("charge_seen_ts", None)
        state.pop("under_since", None)
    if not active:
        if number(state.get("charge_seen_ts")) is None:
            state.pop("under_since", None)
        # Ein neuer Start benötigt die vorhandenen 60 s Budgetqualifizierung;
        # eine zusätzliche Wiederanlaufsperre entfällt.
    if idle:
        # Wie eine Box ohne Auto: Das Angebot bleibt stehen; die Unterdeckung
        # zählt erst wieder, wenn das Auto zieht (keine hängende Uhr). Eine kurze
        # Pause, bevor „lädt wirklich“ geendet hat (45 s), unterbricht sie nicht.
        seen = number(state.get("draw_seen_ts"))
        for key in ("start_since", "reserve_phases", "phase_target", "phase_since"):
            state.pop(key, None)
        if seen is None or now - seen >= REAL_CHARGE_END_S:
            state.pop("under_since", None)
        return result(reason="vehicle_wait", sentence="Fahrzeug lädt nicht: Angebot bleibt stehen", status="hold")
    # Eine kurze Fahrzeugpause unterbricht eine laufende Unterdeckung nicht; ohne aktive
    # Ladung bleibt die Uhr unberührt (der Stopp setzt eine aktive Ladung voraus).
    under_age = _since(state, "under_since", now, share < need or (
        s.get("charging") is not True and number(state.get("under_since")) is not None)) if active else 0.0
    if active:
        # Die bestehenden Schutz- und Sequenzpfade bleiben vor der Phasenwahl.
        if s.get("phase_in_progress") is True:
            return result("set_phases", minimum, "phase_sequence", "Phasensequenz fortsetzen", "hold", s.get("phase_target"))
        if s.get("charging") is True:
            state.pop("phase_resume_pending", None)
            state.pop("phase_resume_target", None)
    started = number(state.get("charge_seen_ts"))
    if started is None:
        started = number(state.get("last_start_ts"))
    stop_due = (active and share < need and under_age >= 180 and started is not None
        and now-started >= minimum_time and not phase_hold)
    # Startschwelle: 1,1-fache Mindestladeleistung beim Start aus Sonne unter der neuen Speicherregelung, sonst und bei
    # Netz- und Akkuanteil 1,0-fach (R-WB-31); höchstens die Höchstleistung der Box, denn ihr Anteil endet dort
    # (Höchststrom unter dem 1,1-Fachen des Mindeststroms).
    core_led = (s.get("budget_pv_source") == STORAGE_CORE_BUDGET_SOURCE and s.get("budget_valid") is True
                and s.get("budget_stale") is False)
    start_factor = (1.0 if s.get("source") != "pv" or not core_led else
        min(START_FACTOR, max(1.0, maximum / minimum)) if maximum and minimum else START_FACTOR)
    if not active:
        qualified = _since(state, "start_since", now, share >= target_need * start_factor
            and (ceiling >= minimum or target_phases != phases)
            and (s.get("mode") != 4 or s.get("soc_valid") is True))
    phase_target = target_phases if target_phases != phases else None
    if s.get("phase_capable") is True and phase_target and not invalid and s.get("phase_ready") is True:
        if state.get("phase_target") != phase_target:
            state.pop("phase_since", None)
        state["phase_target"] = phase_target
        age = _since(state, "phase_since", now, True)
        # Reservierung ab der ersten Qualifizierungsprobe, keine zweite Uhr.
        state["reserve_phases"] = phase_target
        if (qualified >= 60 if not active else age >= 60) and s.get("phase_ready") is True and (phase_target == 1 or s.get("phase_grant") is True):
            # Der vollständig qualifizierte, erneut angebotene Phasenwunsch
            # verdrängt den bereits fälligen Unterdeckungsstopp nicht.
            return (stop("simple_core_stop", False) if stop_due else
                result("set_phases", minimum, "phase_qualified", "Phasenwechsel qualifiziert", "charging", phase_target))
    else:
        state.pop("phase_since", None)
        state.pop("phase_target", None)
        state.pop("reserve_phases", None)
    if not active:
        if phases != target_phases:
            return result(reason="start_wait", sentence="Startqualifizierung und Phasenwahl laufen gemeinsam", status="start_wait")
        if share < need * start_factor or ceiling < minimum or (s.get("mode") == 4 and s.get("soc_valid") is not True):
            return dict(result(reason="start_budget", sentence="Budget reicht noch nicht zum Start"),
                        need_w=need * start_factor)
        if qualified < 60 and s.get("source") != "grid":
            return result(reason="start_wait", sentence="Start in %d s, Budget %.0f W ≥ %.0f W" % (math.ceil(60-qualified), share, need * start_factor), status="start_wait")
        return result("start", min(ceiling, max(minimum, _floor(share/watts_per_amp, step))),
                      "start_qualified", "Start mit Netzfreigabe" if s.get("source") == "grid" else "Start nach 60 s Budgetfreigabe", "start_wait")

    if share < need:
        if (under_age >= 60 and phases == 3 and target_phases == 1
                and s.get("phase_capable") is True and s.get("phase_ready") is True
                and not invalid and share >= one_phase_need):
            # Die Unterdeckung bleibt auch nach einem kurzen Datenhalt gültig.
            # Das Phasenziel stammt weiterhin aus der gemeinsamen Verteilung.
            state["phase_target"] = state["reserve_phases"] = 1
            return result("set_phases", minimum, "phase_qualified", "Phasenwechsel qualifiziert", "charging", 1)
        if stop_due:
            return stop("simple_core_stop", False)
        target = minimum
        state_name = "hold" if support or phase_hold else "stop_wait"
        reason = "support_hold" if support else "phase_hold" if phase_hold else "support_ended"
        sentence = ("Halten am Mindeststrom: Akkustützung freigegeben" if support
            else "Mindesthaltezeit nach Phasenwechsel: Mindeststrom halten" if phase_hold
            else "Mindeststrom bis zum qualifizierten Abstieg oder Unterdeckungsstopp halten")
    else:
        # Der gemeinsame Haltezonenrahmen wird auf ganze Ampere abgerundet;
        # elektrische Deckel und Gerätegrenzen bleiben unverändert vorrangig.
        target = min(ceiling, max(minimum, _floor(share/watts_per_amp,
            max(1.0, step) if s.get("battery_support_reason") == "wbminsoc_hold_zone" else step)))
        state_name, reason = "charging", "budget"
        sentence = "Budget %.0f W → %g A (%dp)" % (share, target, phases)

    grid = number(s.get("grid_w"))
    settling = bool(s.get("current_acknowledged", True) is not True
                    or s.get("grid_box_settling") is True)
    high = grid is not None and grid > 300 and not settling and s.get("source") != "grid"
    if s.get("source") == "grid":
        state.pop("import_cap_amp", None)
    state["import_count"] = state.get("import_count", 0) + 1 if high else 0
    low_age = _since(state, "grid_low_since", now, grid is not None and grid < 300)
    if "import_cap_amp" in state and low_age >= 30:
        state.pop("import_cap_amp", None)
    if state["import_count"] >= 2 and "import_cap_amp" not in state and power is not None:
        state["import_cap_amp"] = max(minimum, _floor((power-grid)/watts_per_amp, step))
    import_cap = number(state.get("import_cap_amp"))
    if import_cap is not None:
        target = min(target, import_cap)
        reason, sentence = "grid_correction", "Netzbezug: Strom begrenzen bis 30 s Beruhigung"

    if base is None:
        return result(reason="offer_unknown", sentence="Frisches Stromangebot fehlt", status="hold")
    unrounded_cap = number(s.get("unrounded_cap_amp"))
    unrounded_ceiling = ceiling if unrounded_cap is None else min(hard_ceiling, max(minimum, unrounded_cap))
    unrounded = min(unrounded_ceiling, max(minimum, share/watts_per_amp))
    if import_cap is not None or share < need:
        unrounded = target
    resume = bool(state.get("phase_resume_pending") and s.get("charging") is not True
                  and phases == state.get("phase_resume_target"))
    if not resume and base >= minimum - 1e-6 and max(target, unrounded) > base + 1e-6:
        # Anheben nur bis zum kleinsten Rahmen der letzten 120 s (RAISE_HOLD_S);
        # Absenkungen wirken sofort. Bindet der Rahmen nicht, wirkt das nicht.
        raise_limit = max(base, min(house, frame_low if frame_low is not None else house))
        target = min(target, max(base, _floor(raise_limit, step)))
        unrounded = min(unrounded, raise_limit)
    # Die Netzkorrektur erfüllt ihre eigene 300-W-Schwelle auch dann,
    # wenn das feinere Geräteraster weniger als 1 A absenkt.
    correction = import_cap is not None and target < base
    if resume:
        reason, sentence = "phase_resume", "Phasenwechsel bestätigt: Ladung fortsetzen"
    action = "set_current" if resume or (target != base and (correction or abs(unrounded-base) >= 1-1e-6)) else "none"
    return result(action, target, reason, sentence, state_name)


def acknowledge(state, decision, now, executed_amp=None):
    """Nur nach neuem Ausgangsbeleg aufrufen, niemals nach einem Versuch."""
    action = decision["action"]
    if action in ("start", "set_current"):
        amp = number(executed_amp)
        if amp is None or amp <= 0:
            return
        previous = number(state.get("output_amp"))
        if action == "start" or previous != amp or decision.get("reason") == "phase_resume":
            phases = decision.get("target_phases")
            old_phases = (state.get("current_ack") or {}).get("phases", phases)
            prior_ack = state.get("current_ack") or {}
            # Ein unquittierter Vorbefehl ist kein physischer Stand.
            # Bis zur Quittung bleibt der zuletzt quittierte Vektor maßgeblich.
            previous_local = (_current_vector(0.0 if action == "start" else previous, old_phases)
                if action == "start" or prior_ack.get("acknowledged") is not False
                else prior_ack.get("previous_local_a"))
            # Bezug für Boxen, deren Messung mit 230 V rechnet: die frische Messung
            # vor dem Befehl in derselben Umrechnung wie die Messung danach.
            before = state.get("measured_local_a") or {}
            before_ts = number(before.get("ts"))
            if action == "start":
                measured_before = None
            elif prior_ack.get("acknowledged") is False:
                measured_before = prior_ack.get("measured_before_a")
            else:
                measured_before = (list(before["a"]) if before.get("a") is not None and before_ts is not None
                    and 0 <= float(now)-before_ts <= MEASURED_BEFORE_MAX_AGE_S else None)
            state["current_ack"] = dict(sent_ts=float(now), phases=phases,
                previous_local_a=previous_local, measured_before_a=measured_before, acknowledged=False)
            if (action == "set_current" and decision.get("reason") == "electrical_limit"
                    and previous is not None and amp < previous):
                # Absenkung am elektrischen Rahmen: Folgt die Box ihr nicht,
                # stoppt der Phasenschutz nach der Frist (``_lowering_not_followed``).
                state["current_ack"]["frame_lowering"] = True
        state["output_amp"] = amp
        if decision.get("reason") == "electrical_limit":
            # Der Schutz senkt sofort ab; die nächste Optimierung beginnt
            # danach frühestens im nächsten vorhandenen 10-s-Takt.
            state["last_tick"] = float(now)
        state.pop("phase_resume_pending", None)
        state.pop("phase_resume_target", None)
        if action == "start":
            state.update(session_active=True, last_start_ts=float(now), stop_acknowledged=False)
            state.pop("start_since", None)
            state.pop("charge_seen_ts", None)
            state.pop("under_since", None)
            state.pop("stop_reason", None)
    elif action == "stop":
        phases = decision.get("target_phases") or (state.get("current_ack") or {}).get("phases")
        state["current_ack"] = dict(sent_ts=float(now), phases=phases,
            previous_local_a=_current_vector(number(state.get("output_amp")), phases), acknowledged=False)
        state.update(session_active=False, output_amp=0.0, last_stop_ts=float(now),
                     stop_acknowledged=True, stop_reason=decision.get("reason"))
        state.pop("phase_resume_pending", None)
        state.pop("phase_resume_target", None)
        state.pop("under_since", None)
        state.pop("charge_seen_ts", None)
        for key in ("reserve_phases", "phase_target", "phase_since", "stop_taken_over_at"):
            state.pop(key, None)
    elif action == "set_phases":
        state.pop("phase_since", None)
        state.pop("phase_target", None)
        state.pop("reserve_phases", None)
        state["phase_resume_pending"] = True
        state["phase_resume_target"] = decision.get("target_phases")
        target = decision.get("target_phases")
        state["current_ack"] = dict(sent_ts=float(now), phases=target,
            previous_local_a=_current_vector(number(state.get("output_amp")), 3 if target == 1 else 1),
            acknowledged=False)


def _lowering_not_followed(s, state):
    """Absenkung am Rahmen nicht befolgt und die Phase der Box weiter zu hoch.

    Die Frist zählt ab dem Absenkbefehl, gemessen an der Originalzeit der
    Zählerprobe (``meter_sample_ts``, Uhr des Kerns): Eine unveränderte
    Zählerdatei ist keine neue Messung. Mäßig: 30 s und Phase über dem
    Anschluss; stark: 20 s und Phase über dem 1,3-Fachen. Hat die Messquittung
    gezeigt, dass die Box gefolgt ist, gibt es keinen Stopp nach Zeit. Zeigt
    eine Zählerprobe nach dem Befehl die Phase am oder unter dem Anschluss,
    ist die Überschreitung beendet und der Merker erlischt; eine neue
    Überschreitung beginnt mit einer neuen Absenkung.
    """
    mark = state.get("current_ack")
    if not isinstance(mark, dict) or mark.get("frame_lowering") is not True:
        return False
    if mark.get("measurement_followed") is True:
        return False
    sent = number(mark.get("sent_ts"))
    meter = number(s.get("meter_sample_ts"))
    if sent is None or meter is None:
        return False
    if meter > sent and s.get("phase_over_connection") is False:
        mark["frame_lowering"] = False
        return False
    if s.get("phase_over_strong") is True and meter - sent >= STRONG_OVERLOAD_S:
        return True
    return bool(s.get("phase_over_connection") is True and meter - sent >= TOLERATED_OVERLOAD_S)


def _current_vector(amp, phases):
    if amp == 0:
        return (0.0, 0.0, 0.0)
    if amp is None or phases not in (1, 2, 3):
        return None
    return tuple(max(0.0, amp) if index < phases else 0.0 for index in range(3))


def acknowledge_measurement(state, measured_local_a, sample_ts, now):
    """Abruf nach dem Ausgang: näher am neuen Vektor oder 30 s eingeschwungen."""
    mark = state.get("current_ack")
    if not isinstance(mark, dict):
        return True
    if mark.get("acknowledged") is True:
        return True
    sent = number(mark.get("sent_ts"))
    sample = number(sample_ts)
    target = _current_vector(number(state.get("output_amp")), mark.get("phases"))
    previous = mark.get("previous_local_a")
    if sent is None or sample is None or not sent < sample <= now:
        return False
    if now-sent >= CURRENT_ACK_SETTLE_S:
        mark["acknowledged"] = True
        mark["measurement_followed"] = False
        mark["sample_ts"] = sample
        return True
    if target is None or previous is None:
        return False
    closer = (sum(abs(value-goal) for value, goal in zip(measured_local_a, target))
        < sum(abs(value-goal) for value, goal in zip(measured_local_a, previous)))
    before = mark.get("measured_before_a")
    if not closer and before is not None and len(before) == len(target):
        # Rechnet die Messung mit 230 V statt der Netzspannung, liegt sie nach einem
        # kleinen Schritt noch näher am alten Sollstrom. Gefolgt ist die Box auch, wenn
        # sich ihre Messung um mehr als den halben Befehlsschritt in Befehlsrichtung bewegt hat.
        expected = tuple(max(0.0, base-(old-new)) for base, old, new in zip(before, previous, target))
        closer = (sum(abs(value-goal) for value, goal in zip(measured_local_a, expected))
            < sum(abs(value-base) for value, base in zip(measured_local_a, before)))
    mark["acknowledged"] = bool(closer)
    if closer:
        mark["measurement_followed"] = True
        mark["sample_ts"] = sample
    return mark["acknowledged"]


def checkpoint(state, now, wall_now):
    """Kleiner Zusatz zur vorhandenen Zustandsdatei, ohne Uhrabhängigkeit."""
    result = {"saved_wall_ts": float(wall_now), "saved_monotonic_ts": float(now)}
    for key in ("last_stop_ts", "last_start_ts", "invalid_since", "soc_invalid_since"):
        value = number(state.get(key))
        if value is not None:
            result[key + "_age_s"] = max(0.0, now-value)
    return result


def restore(saved, now, wall_now):
    """Alte Dateien ohne Kernfelder bleiben gültig; Uhrsprung öffnet kein Tor."""
    if not isinstance(saved, dict):
        return {}
    elapsed = number(wall_now)
    stamp = number(saved.get("saved_wall_ts"))
    elapsed = elapsed-stamp if elapsed is not None and stamp is not None else 0
    if elapsed < 0 or elapsed > 86400:
        elapsed = 0
    result = {}
    for key in ("last_stop_ts", "last_start_ts", "invalid_since", "soc_invalid_since"):
        age = number(saved.get(key + "_age_s"))
        if age is not None and age >= 0:
            result[key] = float(now) - age - elapsed
    return result
