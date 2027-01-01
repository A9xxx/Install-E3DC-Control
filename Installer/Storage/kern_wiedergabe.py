"""Flüchtige Vergleichssätze. Die Aufnahme beginnt direkt vor kern.schritt."""
from dataclasses import fields
import hashlib
import json
import math
import os
import re
import stat

from . import kern as k, kern_projektion as p
from .kern_uebergabe import auftauen

NAME = "speicherkern.wds"
SCHEMA = "speicherkern.vergleich"
# 2: Auftrag.pv_laedt_weiter (Halten rund ums Markt-Netzladen); 3: Kurve.zielstatus (Tagesziel);
# 4: Verbraucher.modus (Akkurecht je Box, ganze Zahl oder leer);
# 5: Kurve.platz_halten (Freihalten vor negativen Börsenpreisen, ja/nein);
# 6: Kurve.anspruch_ziel_pct (Ziel der Tageskurve ohne Komfort-Untergrenze, Zahl oder leer);
# 7: Verbraucher.ungenutzt_w (nicht genommener Teil des Angebots, Zahl);
# 8: Eingang.wp_getrennt und Zustand.wp_getrennt (getrennt gemessene Wärmepumpe: Watt und Messzeit, oder leer).
VERSION = 8
GRENZE = 8 * 1024 * 1024
# Feste Typen und Reihenfolge des Drahtformats. Keine Klassen aus der Datei laden.
TYPEN = (k.Eingang, k.Messwert, k.Verbraucher, k.HaltezonenEingang, k.Kurve, k.Netzpunkt,
         k.PvLaderecht, k.Kurvenformung, k.Platzregel, k.Lastkappe, k.Spitze, k.Netzrueckfall,
         k.Auftrag, k.Vorhalt, k.Reserveanteil, k.Stellgroesse, k.Anteil, k.VerbraucherBudget,
         k.Budget, k.Optimierung, k.Zustand, p.Projektionszustand, p.Grenzen)
FELDER = {typ: tuple(f.name for f in fields(typ)) for typ in TYPEN}
# Versionsbindung der Positivliste. Neue Felder (auch numerische Kennungen) brauchen eine eigene Prüfung.
SIGNATUR = "|".join(typ.__name__ + ":" + ",".join(namen) for typ, namen in FELDER.items())
if hashlib.sha256(SIGNATUR.encode()).hexdigest() != "d5ec989cf9c437d739525d403e5aa8e9850e3ae53d8cd8d87c4123e9c582bc2b":
    raise ValueError("Geänderte Kernfelder benötigen eine neue Satzversion")
WORTE = frozenset((*k.AUFTRAGSMODI, *k.GANZ_GETRAGEN, "", "FREI", "KURVE", "LADEN",
    "manual", "wallbox, gewolltes Netzladen", "akku", "netz", "eigene", "geraet", "vorhalt",
    "Bilanz", "aktiv", "Prognosefallback", "Schattenfehler", "backup_disabled", "belegt",
    "fehlend oder ungültig", "BILANZQUELLE_UNGUELTIG", "wallbox_nativ", "wallbox_extern",
    "waermepumpe", "heizstab", "floor_contingent", "full", "pv_only", "floor_closed",
    "reserve_hold", "active_cap", "halten", "stuetzen",
    # Zielstatus des Plans (Kurve.zielstatus): der Kern öffnet bei „unreachable_auto“ und nach dem Kurvenende die
    # Ladegrenze.
    "reachable", "evidence_limit", "unreachable_auto", k.KURVE_BEENDET,
    # Der Kern übernimmt den gehaltenen PV-Grund und vergleicht die Restlastzuordnung am Stützpunkt.
    "PV_NACH_HAUS_UND_ANSPRUCH", "PV_ODER_HAUS_UNGUELTIG", "PV_HALTEZONE", "EMS_ANLAGENMESSUNG_UNBEKANNT",
    "WALLBOX_MESSUNG_UNBEKANNT", "AKKU_FREIGEGEBEN",
    *("AKKU_NICHT_FREIGEGEBEN:" + grund for grund in ("gesperrt", "reserve", "netzgedeckt",
        "netzladen_gewollt", "auftrag", "kein_vertrag", "boden_unbekannt", "keine_freigabe",
        "klasse", "kurve", "hausbedarf_unbekannt"))))
KONFIG = ("maximumladeleistung", "maximaleentladeleistung", "speichergroesse", "ep_reserve_pct",
          "grid_max_amps", "grid_max_reserve_amp", "storage_parallel_curve_tolerance_pct",
          "direct_marketing_enable", "wb_native_enable", "peak_shaving_enable", "predump_enable")
PROFIL = ("pvi_ac_max_phase_count", "pvi_ac_max_phase_count_valid", "installed_capacity_wh",
          "device_max_charge_power_w", "device_max_discharge_power_w", "battery_capacity_wh")
KURVEN = ("target_timeline", "soc_min_curve", "soc_ceiling_curve", "storage_target_curve", "timeline")


def daten(wert):
    return json.dumps(wert, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def zahlen(objekt, namen):
    return {f: objekt[f] for f in namen if f in objekt and
            (objekt[f] is None or type(objekt[f]) in (bool, float, int) and math.isfinite(objekt[f]))}


def revisionen(e):
    plan = auftauen(e.plan)
    auszug = zahlen(plan, ("ladestart_ts", "ladeende_ts", "valid_until_ts_ms", "battery_capacity"))
    auszug["fenster"] = zahlen(auftauen(e.dv), ("beginn_ms", "ende_ms", "reserve_boden_pct"))
    for name in KURVEN:
        if name in plan:
            auszug[name] = [zahlen(row, ("ts", "soc", "target_soc", "grid_dump_w")) for row in plan[name]]
    cfg = auftauen(e.cfg)
    konfig = zahlen(cfg, KONFIG)
    for name in KONFIG:
        wert = cfg.get(name)
        if type(wert) is str and re.fullmatch(r"-?[0-9]{1,9}(?:[.][0-9]{1,9})?", wert.strip()):
            konfig[name] = float(wert)
    return auszug, konfig, zahlen(auftauen(e.live), PROFIL)


def ausfallstart(alt):
    # Die zwei Positionen entsprechen den konfigurierten Anschlüssen. Keine freien Schlüssel.
    if not alt:
        return None
    punkte = {r.get("id"): r for r in alt.get("points", ())}
    return [zahlen(alt, ("active",)), [zahlen(punkte.get(i, {}), ("since_ts", "vehicle_present"))
            for i in (1, 2)], zahlen(alt.get("vehicle_present", {}), ("1", "2"))]


def entscheidung(r):
    """Stellgrößen und sämtliche Leistungsrechte ohne wiederholte Eingangsdaten."""
    b = r.budget
    def anteil(a):
        return [a.wert_w, a.gueltig, a.grund]
    zone = b.haltezone or {}
    vertrag = zahlen(zone, ("active", "budget_valid", "budget_w", "band_inside", "frame_w", "ts", "max_age_s"))
    # Nur die festen Vertragsgründe und numerischen Betriebsarten übernehmen.
    if zone.get("reason") in ("soc_or_floor_unknown", "mode_without_hold_zone", "not_eligible",
                              "outside_band", "hold_zone_pv_frame"):
        vertrag["reason"] = zone["reason"]
    modi = zone.get("modes")
    if isinstance(modi, (list, tuple)) and all(type(m) is int for m in modi):
        vertrag["modes"] = list(modi)

    def recht(v):
        # Im Vorabauftrag kann der Kern Anfrage, Klasse und Akkufreigabe ändern.
        x = v.verbraucher
        klasse = x.klasse if x.klasse in ("Pre-Dump", "floor_closed", "pv_only", "floor_contingent", "full") else None
        return [x.art, anteil(v.battery_w), v.normal_w, klasse,
                zahlen(vars(x), ("anfrage_w", "akku_freigabe"))]

    return dict(soll={f: getattr(r.soll, f) for f in FELDER[k.Stellgroesse]},
                schreiben=r.schreiben, abgedeckt=r.abgedeckt, grundcode=r.grundcode,
                netzladerahmen_w=r.netzladerahmen_w, pv=anteil(b.pv_w), akku=anteil(b.battery_w),
                haus=b.house_base_w, anspruch=b.akkuanspruch_w, rahmen=b.rahmen_w,
                vorab=[b.vorab_rate_w, b.vorab_boden_pct],
                reserve_aktiv=r.folgezustand.reserve_aktiv is True, haltezone=vertrag,
                verbraucher=[recht(v) for v in b.verbraucher])


def delta(alt, neu, pfad=()):
    if type(alt) is type(neu):
        if isinstance(neu, list) and len(alt) == len(neu):
            for i, (a, b) in enumerate(zip(alt, neu)):
                yield from delta(a, b, (*pfad, i))
            return
        if isinstance(neu, dict) and alt.keys() == neu.keys():
            for key, wert in neu.items():
                yield from delta(alt[key], wert, (*pfad, key))
            return
        if type(neu) not in (dict, list) and alt == neu and (
                type(neu) is not float or math.copysign(1, alt) == math.copysign(1, neu)):
            return
    yield [*pfad, neu]


def oeffnen(ordner):
    # Auch bei fehlendem Ramdisk-Mount niemals auf den darunterliegenden Datenträger schreiben.
    verzeichnis = os.open(ordner, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        dev = os.fstat(verzeichnis).st_dev
        nummer = f"{os.major(dev)}:{os.minor(dev)}"
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as mounts:
            if not any(row.split()[2] == nummer and " - tmpfs " in row for row in mounts):
                raise OSError("Ramdisk fehlt")
        fd = os.open(NAME, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=verzeichnis)
    finally:
        os.close(verzeichnis)
    info = os.fstat(fd)
    if (not stat.S_ISREG(info.st_mode) or info.st_dev != dev or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size > GRENZE):
        os.close(fd)
        raise OSError("Ungültiges Ziel")
    return os.fdopen(fd, "r+b", buffering=0)


class Ring:
    def __init__(self):
        self.datei = self.pos = self.folge = None
        self.n, self.neubeginn = -1, False

    def schliessen(self):
        if self.datei is not None:
            try:
                self.datei.close()
            except OSError:
                pass
            self.datei = None

    def __del__(self):
        self.schliessen()

    def kodieren(self, x):
        typ = type(x)
        if typ in FELDER:
            werte = [typ.__name__, *(self.kodieren(getattr(x, f)) for f in FELDER[typ])]
            if typ is k.Zustand and x.hand_konto and re.fullmatch(r"manual:[0-9.]+:[0-9.]+", x.hand_konto):
                # Nur der vom Kern selbst aus Beginn und Ziel gebildete Stillstandsanker.
                werte[1 + FELDER[typ].index("hand_konto")] = x.hand_konto
            return werte
        if typ is tuple:
            return ["T", *map(self.kodieren, x)]
        if typ is dict:  # Gedächtnis der Haltezone
            return zahlen(x, ("band_inside", "ts"))
        if typ is str:
            if x in WORTE:
                return x
            # Nur die Gleichheit von Zeitbasis, Konten und Quellen ist relevant.
            # Die Zuordnung verlässt den Prozess nicht und endet am Stützpunkt.
            if x not in self.namen:
                self.namen[x] = "~" + str(len(self.namen))
            return self.namen[x]
        if typ is float and not math.isfinite(x):
            return "ungueltig"
        if typ in (int, float) and x == self.jetzt:
            return "@i" if typ is int else "@f"
        if x is None or typ in (bool, int, float):
            return x
        raise ValueError("Unbekannter Eingangstyp")

    def schreiben(self, ordner, e, eingang, ergebnis, vorher, ausfall):
        self.n += 1  # Ein Versuch, auch bei Schreibfehler und bei erneuter Kodierung am Umlauf.
        if self.datei is None:
            self.datei = oeffnen(ordner)
            alt = self.datei.read(GRENZE).partition(b"\0")[0]
            ende = alt.rfind(b"\n") + 1
            if ende:
                try:
                    kopf = alt.rindex(b'"schema":', 0, ende)
                    anfang = alt.rfind(b"\n", 0, kopf) + 1
                    json.loads(alt[anfang:alt.index(b"\n", kopf)])["schema"]
                    letzte = json.loads(alt[alt.rfind(b"\n", 0, ende - 1) + 1:ende])["n"]
                    if type(letzte) is not int or letzte < 0:
                        raise ValueError
                    if self.pos is None:
                        self.n += letzte + 1
                except (ValueError, KeyError, TypeError):
                    self.neubeginn = True
                    ende = self.datei.truncate(0)
            self.pos, self.stunde = ende, None
        self._satz(e, eingang, ergebnis, vorher, ausfall)

    def _satz(self, e, eingang, ergebnis, vorher, ausfall):
        stunde = int(e.start // 3600)
        fd = self.datei.fileno()
        if os.fstat(fd).st_nlink != 1:
            raise OSError("Datei entfernt")
        neu = not self.pos or stunde != self.stunde or vorher.kern_zustand is not self.folge
        if neu:
            self.namen, self.revisionen, self.letzte = {}, {}, None
        zeile = {"n": self.n, "t": e.start}
        self.jetzt = None
        if neu:
            if self.neubeginn:
                zeile["neubeginn"] = True
            zeile.update(schema=SCHEMA, version=VERSION,
                kern=self.kodieren(vorher.kern_zustand), projektion=self.kodieren(vorher.projektionszustand),
                quellen=dict(zahlen(vorher.quellen_vorzustand, ("previous_parallel_val", "zeit_s")),
                    parallel=vorher.quellen_vorzustand.get("previous_parallel_state") == "parallel_curve_charge_cap"),
                ausfall=ausfallstart(ausfall))
        refs = []
        for art, wert in zip(("plan", "konfig", "profil"), revisionen(e)):
            digest = hashlib.sha256(daten(wert)).hexdigest()
            key = (art, digest)
            if key not in self.revisionen:
                self.revisionen[key] = len(self.revisionen)
                zeile.setdefault("revisionen", []).append([art, digest, wert])
            refs.append(self.revisionen[key])
        self.jetzt = e.start
        aktuell = [self.kodieren(eingang), entscheidung(ergebnis)]
        zeile.update(ref=refs, d=list(delta(self.letzte, aktuell)))
        raw = daten(zeile) + b"\n\0"
        if len(raw) > GRENZE:
            raise ValueError("Satz zu groß")
        if self.pos + len(raw) > GRENZE:
            # Nur den ungenutzten Rest abschneiden. Am Dateianfang immer eigenständig beginnen.
            os.ftruncate(fd, self.pos)
            self.pos = 0
            if not neu:
                return self._satz(e, eingang, ergebnis, vorher, ausfall)
        if os.pwrite(fd, raw, self.pos) != len(raw):
            raise OSError("Kurzer Schreibvorgang")
        self.pos += len(raw) - 1
        self.stunde, self.neubeginn = stunde, False
        self.letzte, self.folge = aktuell, ergebnis.folgezustand
