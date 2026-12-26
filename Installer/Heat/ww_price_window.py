"""Warmwasser an Tagen mit negativem Börsenpreis (experimentell, ab Werk aus, Entscheidung bis 31.10.2027).

Ein Fenster verschiebt nur den Beginn der eingestellten Warmwasserzeit; es gibt weder Netzstrom noch Akkustrom frei.
Ohne frischen Speicherplan gibt es kein Fenster. Bei Auswahl 2 heizt zusätzlich der Heizstab der Luxtronik; den
Gerätezugriff übernimmt allein der Treiber.
"""

import json
import math
import os
from datetime import datetime, timedelta

MODE_KEY = "ww_negative_price_mode"


def price_mode(config):
    """0 wie gewohnt, 1 Wärmepumpe wartet auf das Fenster, 2 Heizstab der Luxtronik; Unbekanntes zählt als 0."""
    text = str((config or {}).get(MODE_KEY) or "").strip()
    return int(text) if text in ("1", "2") else 0


def _periods(now_ts, von_h, bis_h):
    """Warmwasserzeiten, die gestern oder heute beginnen, in Ortszeit (auch über Mitternacht und Zeitumstellung)."""
    today = datetime.fromtimestamp(now_ts).replace(hour=0, minute=0, second=0, microsecond=0)
    for day in (today - timedelta(days=1), today):
        start = (day + timedelta(hours=von_h)).timestamp()
        end = (day + timedelta(hours=bis_h + (24 if bis_h < von_h else 0))).timestamp()
        if start < end:
            yield start, end


def wait_for_window(memory, *, now_ts, von_h, bis_h, windows, ww_running):
    """Wartet die Warmwasserzeit noch auf den Fensterbeginn? Rückgabe: (wartet, neuer Merker).

    ``memory`` gehört zu genau einer Warmwasserzeit (``period``). Nach dem Fensterbeginn bleibt sie freigegeben, auch
    wenn sich der Plan ändert. ``ww_running``: Eine schon laufende oder nicht beobachtbare Ladung wird nicht
    unterbrochen; das Warten beginnt dann erst nach ihrem Ende.
    """
    memory = memory if isinstance(memory, dict) else {}
    for start, end in _periods(now_ts, float(von_h), float(bis_h)):
        if end <= now_ts:
            continue
        known = memory if memory.get("period") == int(start) else {}
        if known.get("state") == "released":
            return False, known
        window = min((w for w in windows if w["start_ts"] / 1000 < end and w["end_ts"] / 1000 > max(start, now_ts)),
                     key=lambda w: w["start_ts"], default=None)
        if window is None:
            return False, {}
        merker = {"period": int(start), "window_start_ts": window["start_ts"], "window_end_ts": window["end_ts"]}
        begin = window["start_ts"] / 1000
        if now_ts >= begin:
            return False, dict(merker, state="released")
        inside = start <= now_ts
        if not inside and datetime.fromtimestamp(begin).date() != datetime.fromtimestamp(now_ts).date():
            return False, {}
        if inside and ww_running and known.get("state") != "waiting":
            return False, {}
        return True, dict(merker, state="waiting")
    return False, {}


def number(value, default=None):
    """Endliche Zahl aus einer Einstellung oder Messung, sonst ``default``."""
    try:
        result = float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def period_end(now_ts, von_h, bis_h):
    """Ende der laufenden Warmwasserzeit oder ``None``."""
    return next((end for start, end in _periods(now_ts, float(von_h), float(bis_h)) if start <= now_ts < end), None)


class HeaterControl:
    """Heizstab der Luxtronik für Warmwasser im Preisfenster (Auswahl 2).

    Einziger Entscheider über die Betriebsart Warmwasser (0 Automatik, 1 zweiter Wärmeerzeuger). Sie liegt im
    Dauerspeicher des Reglers: höchstens ein Start und eine Rückstellung je Tag, dazu begrenzte Wiederholungen bei
    Fehlern. Der Besitzmerker liegt vor dem ersten Befehl auf der Festplatte; ohne ihn ändert die Klasse nichts.
    Der Heizstab steckt im gemessenen Hausverbrauch und wird nirgends zusätzlich abgezogen.
    """

    POLL_S = 60.0            # Abstand zwischen zwei Zugriffen auf den Regler
    START_TRIES = 2
    RESET_TRIES = 5          # danach Störung melden; gelesen wird weiter jede Minute
    DAY_WRITES = START_TRIES + RESET_TRIES  # höchstens so viele Schreibvorgänge je Tag, auch nach einem Neustart
    HANDOVER_S = 7200.0      # Rest der Warmwasserzeit, der der Wärmepumpe bleibt, wenn der Heizstab nicht läuft
    GRID_BAND_W = 200.0      # Messband am Netzpunkt wie beim PV-Betrieb der Wärmepumpe
    TARGET_BAND_K = 0.5
    COMPRESSOR_SAVE_S = 21600.0

    def __init__(self, path, device_for, log):
        """``device_for(host)`` liefert den Treiber für ``host`` (``None``: die eingestellte Wärmepumpe)."""
        self.path, self.device_for, self.log = path, device_for, log
        try:
            with open(path, encoding="utf-8") as handle:
                state = json.load(handle)
        except (OSError, ValueError):
            state = {}
        state = state if isinstance(state, dict) else {}
        self.state = {key: state.get(key) for key in ("day", "result", "host") if isinstance(state.get(key), str)}
        self.state.update({key: number(state[key], 0) for key in ("writes_today", "writes_total", "last_compressor_ts")
                           if state.get(key) is not None})
        self.state["owned"] = bool(state.get("owned") is True and self.state.get("host"))
        self.confirmed = False
        self.waiting = self.silent = False
        self.surplus_since = self.lack_since = self.window_end = None
        self.next_access = 0.0
        self.tries = 0
        # Ein Merker aus dem letzten Lauf gehört nie zu einem laufenden Heizstab: zuerst zurückstellen.
        self.ending = self.state["owned"]

    # --- Dauerhafter Zustand -------------------------------------------------------------------------------------

    def _save(self, **changes):
        state = dict(self.state, **changes)
        tmp = "%s.tmp.%d" % (self.path, os.getpid())
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump(state, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.path)
            folder = os.open(os.path.dirname(self.path), os.O_RDONLY)
            try:
                os.fsync(folder)
            finally:
                os.close(folder)
        except OSError as exc:
            self.log.error("Heizstab Warmwasser: Merker nicht gespeichert (%s)", exc)
            return False
        self.state = state
        return True

    @staticmethod
    def _day(now):
        return datetime.fromtimestamp(now).strftime("%Y-%m-%d")

    def _result(self, now):
        return self.state.get("result") if self.state.get("day") == self._day(now) else None

    def _writes(self, now):
        return int(self.state.get("writes_today") or 0) if self.state.get("day") == self._day(now) else 0

    def _finish(self, now, result):
        """Ergebnis des Tages; auch ohne Speicherplatz gilt es in diesem Lauf."""
        changes = dict(day=self._day(now), result=result, writes_today=self._writes(now))
        if not self._save(**changes):
            self.state = dict(self.state, **changes)
        self.waiting = False
        self.log.info("Heizstab Warmwasser: %s", RESULT_TEXT.get(result, result))

    def note_compressor(self, now, running):
        """Letzten Verdichterlauf merken (Heizen zählt mit), höchstens alle sechs Stunden auf die Festplatte."""
        last = number(self.state.get("last_compressor_ts"))
        if running and (last is None or not 0 <= now - last < self.COMPRESSOR_SAVE_S):
            if not self._save(last_compressor_ts=now):
                self.state = dict(self.state, last_compressor_ts=now)

    def compressor_due(self, now, idle_days):
        """Unbekannter letzter Lauf heißt: Die Wärmepumpe ist dran. 0 schaltet die Frist aus."""
        last = number(self.state.get("last_compressor_ts"))
        return bool(idle_days > 0 and (last is None or now - last >= idle_days * 86400.0))

    # --- Entscheidung --------------------------------------------------------------------------------------------

    def gate(self, now, *, window, end_ts, power_w, idle_days, ww_running):
        """(Warmwasserzeit offen, PV-Boost wartet) für die laufende Warmwasserzeit; sonst gilt Auswahl 1.

        Solange der Heizstab zuständig ist, startet die Wärmepumpe das Warmwasser nicht: Bis zur bestätigten
        Betriebsart gilt der Sparwert, danach der Normalwert.
        """
        was_waiting, self.waiting = self.waiting, False
        if self.state["owned"] and not self.ending:
            return self.confirmed, True
        if window is None or end_ts is None:
            return True, False
        if self._result(now) or self.ending:
            return True, False
        if not power_w or power_w <= 0 or now >= end_ts - self.HANDOVER_S:
            return True, False
        if ww_running and not was_waiting:
            self._finish(now, "wp_running")
        elif self.compressor_due(now, idle_days):
            self._finish(now, "wp_due")
        else:
            self.waiting = True
        return not self.waiting, self.waiting

    def step(self, now, *, stop, window, end_ts, power_w, compressor_running, water_c, target_c, hysteresis_k,
             grid_w, bat_w, delay_s, release_s):
        """Ein Regelschritt. ``stop``: Grund für das sofortige Ende (Nutzer-Aus, Einstellung, Vorrang, Notstrom)."""
        if window is None:
            self.waiting = False
        if self.state["owned"]:
            if not self.ending:
                self._run(now, stop, window, end_ts, water_c, target_c, grid_w, bat_w, release_s)
            if self.ending:
                self._reset(now)
            return
        ready = bool(self.waiting and not stop and compressor_running is False and None not in (water_c, grid_w, bat_w)
                     and water_c < target_c - hysteresis_k
                     # Nur gemessene Einspeisung zählt; Akkuentladung wird abgezogen, Akkuladen nicht dazugerechnet.
                     and -grid_w + min(0.0, bat_w) >= power_w)
        if not ready:
            self.surplus_since = None
            return
        if self.surplus_since is None:
            self.surplus_since = now
        if now - self.surplus_since < delay_s or now < self.next_access:
            return
        self.next_access = now + self.POLL_S
        host = self.device_for(None).ip
        mode = self.device_for(host).read_ww_operating_mode()
        self.silent = mode is None
        if self.silent:
            return
        if mode != 0:
            self._finish(now, "foreign")
            return
        self.window_end = min(window["end_ts"] / 1000, end_ts)
        self.confirmed, self.lack_since, self.tries = False, None, 0
        self._start(now, host)

    def _start(self, now, host):
        self.tries += 1
        # Der Merker liegt vor dem Befehl auf der Festplatte; gelingt das nicht, gibt es keinen Befehl.
        if not self._save(owned=True, host=host, day=self._day(now), result=None, writes_today=self._writes(now) + 1,
                          writes_total=int(self.state.get("writes_total") or 0) + 1):
            if self.state["owned"]:
                self._end(now, "failed")
            else:
                self._finish(now, "failed")
            return
        self.device_for(host).write_ww_operating_mode(1)
        self._check(now)

    def _check(self, now):
        self.next_access = now + self.POLL_S
        mode = self.device_for(self.state["host"]).read_ww_operating_mode()
        if mode == 1:
            if not self.confirmed:
                self.log.info("Heizstab Warmwasser: eingeschaltet (Betriebsart 1 bestätigt)")
            self.confirmed = True
        elif self.confirmed and mode is not None or mode not in (None, 0):
            # Jemand anders hat die Betriebsart geändert: Merker löschen, nichts überschreiben.
            self._finish(now, "foreign")
            self.ending, self.confirmed = not self._save(owned=False), False

    def _run(self, now, stop, window, end_ts, water_c, target_c, grid_w, bat_w, release_s):
        if window is not None and end_ts is not None:
            self.window_end = min(window["end_ts"] / 1000, end_ts)
        lack = (window is None or None in (water_c, grid_w, bat_w)
                or max(0.0, grid_w) + max(0.0, -bat_w) > self.GRID_BAND_W)
        self.lack_since = (now if self.lack_since is None else self.lack_since) if lack else None
        if stop:
            self._end(now, stop)
        elif self.window_end is None or now >= self.window_end:
            self._end(now, "window_end")
        elif water_c is not None and water_c >= target_c - self.TARGET_BAND_K:
            self._end(now, "done")
        elif self.lack_since is not None and now - self.lack_since >= release_s:
            self._end(now, "lack")
        elif now >= self.next_access:
            self._check(now)
            if self.state["owned"] and not self.confirmed and not self.ending:
                if self.tries >= self.START_TRIES:
                    self._end(now, "failed")
                else:
                    self._start(now, self.state["host"])

    def _end(self, now, result):
        self._finish(now, result)
        self.ending, self.confirmed, self.tries, self.next_access = True, False, 0, 0.0

    def _reset(self, now, force=False):
        """Eigene Betriebsart zurückstellen: erst lesen, nur den eigenen Wert 1 ändern, danach rücklesen."""
        if now < self.next_access and not force:
            return
        self.tries += 1
        self.next_access = now + self.POLL_S
        device = self.device_for(self.state["host"])
        mode = device.read_ww_operating_mode()
        if mode == 1 and self._writes(now) < self.DAY_WRITES:
            # Ein voller Speicher verhindert die Rückstellung nicht.
            changes = dict(day=self._day(now), result=self._result(now), writes_today=self._writes(now) + 1,
                           writes_total=int(self.state.get("writes_total") or 0) + 1)
            if not self._save(**changes):
                self.state = dict(self.state, **changes)
            device.write_ww_operating_mode(0)
            mode = device.read_ww_operating_mode()
        if mode is None or mode == 1:
            if self.tries % 60 == self.RESET_TRIES:
                self.log.error("Heizstab Warmwasser: Betriebsart 1 nicht zurückgestellt (%d Versuche). Am Regler der "
                               "Wärmepumpe Warmwasser auf „Automatik“ stellen.", self.tries)
            return
        if self._save(owned=False):
            self.ending, self.tries, self.next_access = False, 0, now + self.POLL_S
            self.log.info("Heizstab Warmwasser: zurückgestellt (Betriebsart %s)", mode)

    def release(self, now, result):
        """Dienstende, Dienststart und Bereitschaft: eigenen Merker sofort auflösen (ein Versuch je Aufruf)."""
        self.waiting = False
        if self.state["owned"]:
            if not self.ending:
                self._end(now, result)
            elif self.state.get("day") == self._day(now) and not self._result(now):
                self._finish(now, result)
            self._reset(now, force=result == "restart")

    def status(self, now, *, power_w):
        """Anzeige und Diagnose; keine Regelgröße."""
        if self.state["owned"]:
            phase = ("fault" if self.tries >= self.RESET_TRIES else "resetting") if self.ending else (
                "running" if self.confirmed else "starting")
        elif not power_w or power_w <= 0:
            phase = "no_power"
        else:
            phase = ("silent" if self.silent else "waiting") if self.waiting else self._result(now) or "idle"
        return {"phase": phase, "text": PHASE_TEXT.get(phase) or "Heizstab aus: " + RESULT_TEXT.get(phase, phase),
                "writes_today": self._writes(now), "writes_total": int(self.state.get("writes_total") or 0),
                "last_compressor_ts": self.state.get("last_compressor_ts")}


RESULT_TEXT = {
    "done": "Wasser ist warm",
    "window_end": "Preisfenster beendet",
    "lack": "zu wenig eigener Überschuss oder Messwerte fehlen",
    "user_off": "Automatik ausgeschaltet",
    "setting": "Auswahl geändert",
    "priority": "Nutzerauftrag für Warmwasser oder Boost hat Vorrang",
    "emergency": "Notstrombetrieb",
    "foreign": "Betriebsart am Regler ist fremd eingestellt",
    "failed": "Einschalten nicht bestätigt",
    "restart": "Dienst neu gestartet",
    "standby": "anderes System regelt",
    "wp_due": "Wärmepumpe ist mit einem Lauf an der Reihe",
    "wp_running": "Wärmepumpe lädt das Warmwasser bereits",
}
PHASE_TEXT = {
    "running": "Heizstab heizt das Warmwasser",
    "starting": "Heizstab wird eingeschaltet",
    "resetting": "Heizstab wird zurückgestellt",
    "fault": "Störung: Betriebsart Warmwasser am Regler auf „Automatik“ stellen",
    "no_power": "Heizstab gesperrt: Leistung des Heizstabs fehlt",
    "silent": "Heizstab nicht schaltbar: Regler antwortet nicht auf Port 8889",
    "waiting": "Heizstab wartet auf genug eigenen Überschuss",
    "idle": "Heizstab hat gerade keinen Einsatz",
}
