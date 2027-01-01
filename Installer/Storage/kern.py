"""Reiner Speicherkern: Werte hinein, ein Vorschlag und explizites Gedächtnis heraus.

Kein Geräteausgang. Positive Akkuleistung bedeutet Laden, positiver Netzsaldo
Bezug. Der Aufrufer normalisiert Quellen und liefert beide Uhren als Werte.
"""

from dataclasses import dataclass, replace
from math import isfinite, ceil
try:
    from Installer.market_economics import market_grid_charge_room_w
except ModuleNotFoundError:
    from market_economics import market_grid_charge_room_w
try:
    from Installer.Wallbox.decision import wbminsoc_hold_zone_contract
except ModuleNotFoundError:
    from Wallbox.decision import wbminsoc_hold_zone_contract


# Startwerte; keine Herstellerparameter. Herkunft steht in der Spezifikation.
LIVE_FRIST_S = 10.0
# Heizstab: zwei Messtakte des Heizstab-Dienstes (15 s), wie LIVE_FRIST_S zwei Speichertakte (5 s); bleibt unter der
# Messfrist des alten Reglers (45 s). Eine kürzere Frist verlöre den laufenden Heizstab zwischen zwei Messungen.
HEIZSTAB_FRIST_S = 30.0
UEBERBRUECKUNG_S = 60.0             # Nur Deckel der im Haus gemessenen Wärmepumpe; Wallboxen nur mit Messfrist.
UHR_ABWEICHUNG_S = 2.0
GERAETE_FRIST_S = 1800.0
VORAB_ABSTAND_PP = 1.0              # Zielhysterese des Pre-Dump-Ziels.
RESERVE_ABSTAND_PP = 1.5
RESERVE_ERHOLUNG_S = 30.0
OPTIMIERUNGSTAKT_S = 30.0             # Annahme, keine gemessene Gerätezeit.
MODUS_ZEIT_S = 30.0
MODUS_ENERGIE_WH = 20.0
SCHREIBTOTBAND_W = 100.0
# Die Entladegrenze schreibt der Kern erst ab 200 W Änderung neu, wie das Produkt; schützende Absenkungen sofort.
ENTLADE_TOTBAND_W = 200.0
# Zuschlag nur im Hausbedarf, der den Akkutopf der Verbraucher bestimmt; der Entladedeckel hat keinen.
HAUS_AUFSCHLAG_W = 300.0
# Nach einer eigenen Änderung der Entladegrenze oder einem Zuordnungswechsel bleibt die Restlast so lange
# stehen, bis der Hauswert die Änderung enthält (Wirkzeit plus Meldeverzug der Akkuleistung plus ein Takt).
MESSFRIST_S = 9.0
# Bestehender Ladebeleg des Speicherdienstes, auch für native Wallboxen.
LADEBELEG_W = 500.0
WALLBOX_QUELLENPRAEFIX = "wallbox,"
HAUS_MIN_W = -100.0
LEISTUNG_MAX_W = 1000000.0
SEKUNDEN_PRO_STUNDE = 3600.0
# Auftragsarten, die der Kern selbst rechnet; jede andere gültige Art ist nicht abgedeckt.
AUFTRAGSMODI = ("HALTEN", "LADESP", "LADEBLOCK", "NETZLADEN", "VORAB", "ENTLADEN", "PVLADEN")
# Endliche Entladung: Abstand zum Ziel wie beim Handentladen (Ziel + 0,2) und technische Mindestleistung.
ENTLADE_ABSTAND_PP = 0.2
ENTLADE_MINDEST_W = 300.0


@dataclass(frozen=True)
class Messwert:
    wert: float | None = None
    gueltig: bool = False
    quelle: str = "unbekannt"
    zeit_s: float | None = None
    grund: str = "fehlend"
    frist_s: float | None = None     # Messfrist der Quelle; ohne Angabe LIVE_FRIST_S.

    def zahl(self, jetzt: float, unten: float, oben: float,
             frist: float | None = None) -> float | None:
        if frist is None:
            frist = self.frist_s if _zahl(self.frist_s) else LIVE_FRIST_S
        if (not _zahl(jetzt) or self.gueltig is not True or not isinstance(self.quelle, str) or not self.quelle
                or not _zahl(self.wert) or not _zahl(self.zeit_s)
                or not 0 <= jetzt - self.zeit_s <= frist
                or not unten <= self.wert <= oben):
            return None
        return float(self.wert)


@dataclass(frozen=True)
class Verbraucher:
    art: str                         # wallbox, heatpump, heater
    leistung: Messwert = Messwert()
    im_haus: bool = True
    laeuft: bool = False
    anfrage_w: float | None = None
    mindest_w: float = 0.0
    akku_freigabe: bool | None = None
    boden_pct: float | None = None
    akku_kappe_w: float | None = None
    klasse: str | None = None
    pv_only_w: float | None = None
    netzladen_gewollt: bool = False
    gesperrt: bool = False
    netzgedeckt: bool = False
    frist_s: float | None = None
    intent_revision: str | None = None
    vorab_angemeldet: bool = False   # Zusätzliche Quelle, normales Recht bleibt erhalten.
    # Nur beobachtete Box (Modus „Beobachten“ oder beobachtete openWB Primary); None: Angabe fehlt oder Absicht alt.
    # Beides heißt: Der Akku trägt die Box nie, fehlende Angaben geben nichts frei. Der Lesepfad setzt sie je Box.
    beobachtet: bool | None = False
    # Wallbox-Modus dieser Box für ihr Akkurecht („PV-Kurve ruhig“ auch für „Sofort bis Preislimit“ außerhalb des
    # Netzfensters); None: wie der Anlagenmodus der Haltezone (Angabe fehlt).
    modus: int | None = None
    # Teil der Anfrage, den das angesteckte Auto von seinem anliegenden Angebot nicht nimmt; 0: Angabe fehlt oder das
    # Auto nimmt sein Angebot. Er wird nicht gebucht, der Befehl bleibt.
    ungenutzt_w: float = 0.0

    def watt(self, jetzt: float) -> float | None:
        """Deckelmessung mit unverändertem Quellzeitstempel, keine Freigabe.

        Eine Wallbox (E3DC-Box und externe Box) zählt nur mit frischer Messung; nach der Messfrist gilt sie
        wie ohne Box. Nur die im Haus gemessene Wärmepumpe überbrückt eine fehlende Messung bis 60 s."""
        frist = UEBERBRUECKUNG_S if self.im_haus and self.art == "waermepumpe" else None
        return self.leistung.zahl(jetzt, 0, LEISTUNG_MAX_W, frist=frist)


@dataclass(frozen=True)
class HaltezonenEingang:
    eligible: bool = False
    # Anlagenmodus für Haltezone und Korridorrest: „PV-Kurve ruhig“, wenn alle geregelten Boxen so laden, sonst der
    # Gruppenmodus des Wallbox-Managers. Das Akkurecht je Box liest ``Verbraucher.modus``.
    mode: int | None = None
    hysterese_pct: float | None = None
    neustart_pct: float = 2.0


KURVE_BEENDET = "curve_ended"      # Zielstatus nach dem Ende der Ladekurve; die Randpunkte des Plans gelten noch.


@dataclass(frozen=True)
class Kurve:
    boden_pct: float
    deckel_pct: float
    ziel_pct: float
    zielzeit_s: float
    gueltig_bis_s: float
    kapazitaet_wh: float
    quelle: str
    # Planer-Meldung zum Tagesziel (`target_reach_state`), etwa "reachable" oder "unreachable_auto"; nach dem Ende der
    # Ladekurve (`ladeende_ts`) stattdessen KURVE_BEENDET.
    zielstatus: str | None = None
    # Das Freihalten vor negativen Börsenpreisen ist wirksam und sein nächstes Fenster beginnt heute noch.
    platz_halten: bool = False
    # Ziel der Tageskurve ohne Komfort-Untergrenze zur selben Zielzeit: Danach richtet sich nur der Anspruch des Akkus
    # am PV-Budget. Ladegrenze, Korridor und Akkurechte folgen Boden, Ziel und Deckel. None: Beide Ziele sind gleich.
    anspruch_ziel_pct: float | None = None


@dataclass(frozen=True)
class Netzpunkt:
    """Mindesteinspeisung eines Exportauftrags am Netzpunkt (gleiche Werte wie der Produktvertrag)."""
    mindest_w: float = 100.0
    totband_w: float = 30.0
    importwaechter_w: float = 30.0
    lastmarge_w: float = 0.0
    auf_w: float = 1000.0             # Rampe aufwärts je Takt
    ab_w: float = 100.0               # Rampe abwärts je Takt
    marge_w: float = 80.0             # Halteband: erst über Mindesteinspeisung + Marge wird zurückgenommen
    schritt_w: float = 100.0          # Budgetschritt, aufgerundet


@dataclass(frozen=True)
class PvLaderecht:
    """PV speichern der Direktvermarktung: Zielhysterese und Quellenrecht aus demselben Vertrag wie der Produktpfad.

    Der Auftrag öffnet die Ladegrenze im Automodus; der E3DC lädt selbst aus dem Überschuss, nie aus dem Netz."""
    hysterese_pct: float = 0.7          # Ziel erreicht ab Ziel minus Hysterese
    nur_dc: bool = False                 # nur der E3DC-DC-Überschuss (DC-only)
    dc_angebot_w: float | None = None    # DC-Überschuss aus dem gebundenen Quellensplit (nur für nur_dc)
    export_hart: bool = False            # harte Exportgrenze (Fenster, externe Abregelung): öffnen bis zur Gerätegrenze


@dataclass(frozen=True)
class Kurvenformung:
    """DV-Formung der normalen Kurvenladung (D09): Preiskurve hebt auf die angefragte DC-Ladeleistung, eine gültige
    Reservierung für ein künftiges PV-Speicherfenster begrenzt; Netzbezug über dem Wächter schließt die Reservierung."""
    preis_w: float | None = None
    reservierung_w: float | None = None
    importwaechter_w: float = 80.0


@dataclass(frozen=True)
class Platzregel:
    """Platzschaffen (N04) wie der Produktregler: Werte derselben Leser, vor der Entscheidung gebunden."""
    kurven_boden_pct: float | None    # adaptiver Kurvenboden, sonst Kurvenwert; None ohne aktive Kurve
    ausfuehrungsziel_pct: float | None
    zielkurve_pct: float | None       # Kurvenwert jetzt (Plateauprüfung)
    endziel_pct: float
    plateau_pct: float
    ein_pct: float
    halte_pct: float
    kuehl_s: float
    horizont_h: float
    schritt_w: float
    druck_wh: float
    min_druck_wh: float
    kapazitaet_wh: float
    min_w: float
    slot: str | None = None
    slot_rest_wh: float | None = None
    tag: int | None = None            # Ortstag des Tageskontos


@dataclass(frozen=True)
class Lastkappe:
    """Geplante externe Last (T06), bestätigt: Halten (0 W Entladung) oder preisgeführte Stütze bis kappe_w."""
    klasse: str                       # "halten" oder "stuetzen"
    kappe_w: float = 0.0


@dataclass(frozen=True)
class Spitze:
    """Lastspitzen-Kandidat des gemeinsamen Intervallplaners (L02/L03), vor der Entscheidung gebunden: aktive Kappe
    der Entladung auf den Viertelstundenbedarf (ohne Einspeisung) oder Pufferhalten (kein Entladen, Laden offen).
    Das Nachladen aus dem Netz kommt als gewöhnlicher Netzladeauftrag."""
    klasse: str                       # "active_cap" oder "reserve_hold"
    ziel_w: float = 0.0


@dataclass(frozen=True)
class Netzrueckfall:
    """Pre-Dump-Netzrückfall (V03): Werte derselben Leser wie der Produktpfad, vor der Entscheidung gebunden."""
    erlaubt: bool                     # Komfort-Pre-Dump immer, harter Pre-Dump nur mit Freigabe
    faellig: bool                     # späteste Entladezeit für die Restenergie erreicht
    frist_nah: bool                   # Frist vor dem Ladestart nah
    rate_w: float
    verfuegbar: bool                  # freigegebener Verbraucherpfad vorhanden
    last_w: float                     # tatsächliche Aufnahme der freigegebenen Verbraucher
    schwelle_w: float = 250.0
    warte_s: float = 180.0
    export_grenze_w: float | None = None
    hard_grenze_w: float | None = None
    schritt_w: float = 100.0
    bev_fenster: bool = False         # Fahrzeug-Zeitfenster gilt: keine Warteuhr, Fälligkeit aus dem Fenster
    bev_faellig: bool = False         # späteste Startzeit des Fahrzeugblocks erreicht
    waechter: bool = False            # Netzwächter des Pre-Dump aktiv (keine Rampe)
    rampe_w: float = 300.0            # Anhebeschritt ohne Dringlichkeit, wie im Produktpfad


# Quelle des Puffer-Nachladens der Lastspitzen: Beginn und Kandidatenleistung kommen jeden Zyklus neu aus dem
# Intervallplaner; neu bewertet wird der Auftrag wie jedes Netzladen ohne feste Energiemenge nur im Kerntakt.
SPITZE_NACHLADEN_QUELLE = "Lastspitzen; Puffer"


@dataclass(frozen=True)
class Auftrag:
    # HALTEN, NETZLADEN, LADESP (Nutzer), LADEBLOCK (Plan: Laden 0 W, Entladen normal), VORAB (Verbraucherangebot),
    # ENTLADEN (endliche Entladung bis zum Ziel; Rate ist Akkuleistung)
    modus: str
    beginn_s: float
    ende_s: float
    quelle: str
    rate_w: float | None = None
    ziel_pct: float | None = None
    rest_wh: float | None = None       # Energie nach energiebezug; NETZLADEN Netz, VORAB und ENTLADEN Akku
    konto: str | None = None
    unabhaengig: "Auftrag | None" = None
    energieziel_wh: float | None = None  # eigenes absolutes Ziel, auf Netzenergie bezogen
    # Ausdrücklicher Bezug von rest_wh: "netz" (Netzladen) oder "akku" (Entladen, Verbraucherangebot).
    energiebezug: str | None = None
    netzpunkt: Netzpunkt | None = None   # nur Exportaufträge
    netzrueckfall: Netzrueckfall | None = None  # nur VORAB
    druckveto: bool = False                      # Abregeldruck sperrt die Entladung (Platzschaffen)
    pv_laderecht: PvLaderecht | None = None       # nur PVLADEN
    # Nur HALTEN rund ums Markt-Netzladen (Warten, Ziel erreicht, Negativpreis): Ladegrenze ist die Gerätegrenze.
    pv_laedt_weiter: bool = False
    tagesgrenze_wh: float | None = None          # Tageskonto der Entladung je Kalendertag (Platzschaffen)
    platz: Platzregel | None = None              # nur Platzschaffen


@dataclass(frozen=True)
class Vorhalt:
    status: str
    grund: str
    boden_pct: float | None = None
    boden_wh: float | None = None
    kapazitaet_wh: float | None = None
    energie_wh: float | None = None
    konto: str | None = None           # Versiegelter, unveränderlicher Rechenzustand
    zeitbasis: str = ""
    gueltig_bis_s: float | None = None
    kapazitaetsquelle: str = "unbekannt"
    abweichungen: tuple[str, ...] = ()


@dataclass(frozen=True)
class Reserveanteil:
    quelle: str
    pct: float


@dataclass(frozen=True)
class Eingang:
    jetzt_s: float
    monoton_s: float
    zeitbasis: str
    messzeit_s: float | None
    soc: Messwert
    notstrom: Messwert               # 0/3 Netz, 1/4 Insel, 2 unbekannt
    pv: Messwert
    haus: Messwert
    netz: Messwert
    akku: Messwert
    max_laden: Messwert
    max_entladen: Messwert
    eigene_reserve: Messwert
    geraetereserve: Messwert
    anschluss_a: Messwert = Messwert()
    anschluss_abstand_a: float = 0.0
    regelung_an: bool | None = None
    rscp_fehler: bool | None = None          # ausschließlich echter RSCP-Fehler
    verbraucher: tuple[Verbraucher, ...] = ()
    haltezone: HaltezonenEingang = HaltezonenEingang()
    kurve: Kurve | None = None
    auftrag: Auftrag | None = None
    sonderfunktion: str | None = None
    # Fertiger Bedarf zur Einspeisebegrenzung, keine Rechnung aus Akku/Netz.
    einspeise_ladebedarf: Messwert = Messwert()
    # Optionaler bestehender DC-only-Quellenrahmen; None heißt nicht angefordert.
    quellen_ladekappe: Messwert | None = None
    vorhalt: Vorhalt | None = None
    # Hypothetischer Wirk-/Refreshvertrag; G6 bindet ihn am realen Gerät.
    ausgabe_dauer_s: float = 3.0
    anschluss_phasen: tuple[Messwert, Messwert, Messwert] = (Messwert(), Messwert(), Messwert())
    akku_phasen: int = 3
    fahrzeug_phasen: tuple[Messwert, ...] = ()
    kurvenformung: Kurvenformung | None = None
    spitze: Spitze | None = None
    last: Lastkappe | None = None
    native_anlage: Messwert | None = None
    # Getrennt gemessene Wärmepumpe, in ``haus`` enthalten: (Watt, Messzeit); nur für die Überbrückung im Folgetakt.
    wp_getrennt: tuple[float, float] | None = None


@dataclass(frozen=True)
class Stellgroesse:
    modus: str = "FREI"
    ladegrenze_w: float | None = None
    entladegrenze_w: float | None = None
    grenzen_frei: bool = True
    grid_soll_w: float | None = None
    # Transport für die Projektion: Restmenge, Frist und Ausgabedauer des
    # endlichen Netzauftrags; gekappt wird nur hier im Kern (_endlicher_auftrag).
    grid_rest_wh: float | None = None
    grid_gueltig_bis_s: float | None = None
    grid_dauer_s: float | None = None
    # Endliche Entladung: Akkuleistung als SET_POWER DISCH (nur Modus ENTLADEN).
    entlade_soll_w: float | None = None
    # Quellengebundenes PV-Laden: Ladeleistung als SET_POWER CHRG (nur Modus LADEN).
    lade_soll_w: float | None = None


@dataclass(frozen=True)
class Anteil:
    wert_w: float | None
    gueltig: bool
    grund: str


@dataclass(frozen=True)
class VerbraucherBudget:
    verbraucher: Verbraucher
    battery_w: Anteil
    normal_w: float | None = None    # Ausgangsrecht vor dem Pre-Dump-Zusatz, nur Protokoll


@dataclass(frozen=True)
class Budget:
    pv_w: Anteil
    battery_w: Anteil
    house_base_w: float | None = None
    akkuanspruch_w: float | None = None
    rahmen_w: float | None = None
    verbraucher: tuple[VerbraucherBudget, ...] = ()
    haltezone: dict | None = None     # Aktueller Vertrag, kein Vorzustand.
    vorab_rate_w: float | None = None
    vorab_boden_pct: float | None = None
    house_base_quelle: str = "unbekannt"


@dataclass(frozen=True)
class Optimierung:
    monoton_s: float
    vorgabe: tuple
    budget: Budget
    rate_w: float
    kandidat: str
    kurvenkappe_w: float
    grid_w: float | None
    netzrahmen_w: float | None


@dataclass(frozen=True)
class Zustand:
    soll: Stellgroesse | None = None
    reserve_aktiv: bool = False
    reserve_pct: float | None = None
    erholung_s: float = 0.0
    erholung_proben: int = 0
    letzte_messzeit_s: float | None = None
    letzte_zeit_s: float | None = None
    letzte_monoton_s: float | None = None
    zeitbasis: str = ""
    kandidat: str | None = None
    kandidat_s: float = 0.0
    kandidat_wh: float = 0.0
    # Letzte einzelne Probe als Ergebnisse, ohne Mittel oder Filter.
    optimierung: Optimierung | None = None
    reserve_anteile: tuple[Reserveanteil, ...] = ()
    reserve_ausloeser: tuple[str, ...] = ()
    vorhalt_konto: str | None = None
    vorhalt_zeitbasis: str = ""
    abweichungen: tuple[str, ...] = ()
    netzauftrag_konto: str | None = None
    netzauftrag_rest_wh: float | None = None
    netzauftrag_rate_w: float = 0.0
    netzauftrag_ziel_wh: float | None = None
    haltezone: dict | None = None
    vorab_latch: float | None = None
    # Nachgeführte Restlast des letzten gültigen Entladedeckels; kein Haltewert.
    restlast_w: float | None = None
    # Zuordnung der Verbraucher (Art, herausgerechnet belegt, Rechtsgrund), zu der diese Restlast gehört.
    restlast_zuordnung: tuple = ()
    # Beginn der Messfrist (monotone Zeit): letzte eigene Änderung der Entladegrenze oder letzter Zuordnungswechsel.
    messfrist_s: float | None = None
    # Pre-Dump-Netzrückfall: seit wann der Verbraucherpfad die Leistung nicht annimmt, und ob der Rückfall läuft.
    vorab_warte_seit_s: float | None = None
    vorab_netz_aktiv: bool = False
    # Energiekonto endlicher Entladeaufträge mit Restenergie (Akku): Konto, erbrachte Wh, Tag und Tages-Wh.
    entlade_konto: str | None = None
    entlade_wh: float = 0.0
    entlade_tag: int | None = None
    entlade_tag_wh: float = 0.0
    # Stillstandsabschluss des Handladeauftrags (B07): Auftrag, Fortschrittsanker (SoC, monotone Zeit), beendet.
    hand_konto: str | None = None
    hand_anker_soc: float | None = None
    hand_anker_s: float | None = None
    hand_fertig: bool = False
    # Platzschaffen: Slotkonto (Slot, erbrachte Wh) und monotone Zeit der letzten eigenen Entladung (Kühlzeit).
    entlade_slot: str | None = None
    entlade_slot_wh: float = 0.0
    platz_zuletzt_s: float | None = None
    # Letzte gültige Leistung der getrennt gemessenen Wärmepumpe (Watt, Messzeit); überbrückt bis UEBERBRUECKUNG_S.
    wp_getrennt: tuple[float, float] | None = None


@dataclass(frozen=True)
class Ergebnis:
    soll: Stellgroesse
    folgezustand: Zustand
    budget: Budget
    schreiben: bool                 # hypothetische Änderung, keine Quittung
    abgedeckt: bool
    grundcode: str
    satz: str
    netzladerahmen_w: float | None = None


def _zahl(wert: object) -> bool:
    return type(wert) in (float, int) and isfinite(wert)


def _schrittzeit(e: Eingang, z: Zustand) -> float:
    if (e.zeitbasis != z.zeitbasis or not _zahl(z.letzte_zeit_s)
            or not _zahl(z.letzte_monoton_s) or not _zahl(e.monoton_s)
            or not _zahl(e.jetzt_s)):
        return 0.0
    dt = e.monoton_s - z.letzte_monoton_s
    if not 0 < dt <= LIVE_FRIST_S or abs(e.jetzt_s - z.letzte_zeit_s - dt) > UHR_ABWEICHUNG_S:
        return 0.0
    return dt


def _abschluss(e: Eingang, z: Zustand, neu: Zustand, soll: Stellgroesse,
               budget: Budget, code: str, satz: str, *, abgedeckt: bool = True,
               rahmen: float | None = None) -> Ergebnis:
    neu = replace(neu, soll=soll, letzte_zeit_s=e.jetzt_s,
                  letzte_monoton_s=e.monoton_s, zeitbasis=e.zeitbasis)
    if _entladegrenze_wirksam(soll) != _entladegrenze_wirksam(z.soll):
        neu = replace(neu, messfrist_s=e.monoton_s)
    abgedeckt = abgedeckt and not bool(e.sonderfunktion)
    if _auftrag_gueltig(e.auftrag, e.jetzt_s) and e.auftrag.modus not in AUFTRAGSMODI:
        abgedeckt = False
    return Ergebnis(soll, neu, budget, soll != z.soll, abgedeckt, code, satz, rahmen)


def _unbekannt(grund: str) -> Budget:
    return Budget(Anteil(None, False, grund), Anteil(None, False, grund))


def waerme_hauslast(v) -> bool:
    """Wärmepumpe und Heizstab ohne eigenen Akkuvertrag sind Hauslast.

    Ihre Leistung bleibt im Hausmesspunkt des Verbraucherbudgets und zählt
    dort genau einmal; einen zweiten Budgetanteil erhalten sie nicht. Pause,
    Netzdeckung, ein eigener Vertrag und ein angemeldeter Pre-Dump behalten
    ihren bestehenden Weg als Verbraucher.
    """
    return (v.art in ("waermepumpe", "heizstab") and v.akku_freigabe is None
            and not v.gesperrt and not v.netzgedeckt and not v.vorab_angemeldet)


def _hausbasis(e: Eingang) -> float | None:
    haus = e.haus.zahl(e.jetzt_s, HAUS_MIN_W, LEISTUNG_MAX_W)
    if haus is None:
        return None
    enthalten = 0.0
    for v in e.verbraucher:
        w = v.leistung.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W)
        if v.im_haus and v.laeuft and w is not None and not waerme_hauslast(v):
            enthalten += w
    return haus - enthalten


def hauslast_fuer_rechte_w(haus_w: float | None) -> float | None:
    """Hauslast, aus der ein Recht entsteht: das Haus ohne herausgerechnete Verbraucher, nie unter 0.

    Zwei Werte, eine Quelle: Der Bilanzwert „Haus ohne Auto“ behält sein
    Vorzeichen (eine früher eintreffende Boxmessung kann ihn negativ machen;
    Bilanz und Diagnose zeigen das). Wo daraus ein Recht entsteht
    (PV-Überschuss, Rahmen für steuerbare Verbraucher, PV-Rahmen der Wallbox,
    Aufteilung), zählt das Haus nie unter 0. Geklemmt wird der Hausanteil nach
    allen herausgerechneten Verbrauchern; getrennt gemessene Verbraucher, die
    eine Stelle als Last zählt, kommen danach mit ihrem Messwert hinzu.
    Unbekannt bleibt unbekannt; ein positiver Wert bleibt unverändert (auch im Typ).
    """
    return None if haus_w is None else max(0, haus_w)


def sonnenrest_w(e: Eingang) -> float | None:
    """PV nach der Hauslast für Rechte (samt laufender Wärme) und der festen Anlagenlast, aus der aktuellen Probe:
    mit Vorzeichen, ohne Ladeanspruch und ungehalten. Der Zuteiler leitet daraus den Sonnenanteil eines laufenden
    Heizstabs ab. None, wenn PV, Haus oder eine vorhandene Anlagenmessung fehlt."""
    haus = hauslast_fuer_rechte_w(_hausbasis(e))
    pv = e.pv.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W)
    nativ = e.native_anlage.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W) if e.native_anlage is not None else None
    if pv is None or haus is None or (e.native_anlage is not None and nativ is None):
        return None
    return pv - haus - (nativ if nativ is not None and not any(v.art == "wallbox_nativ" for v in e.verbraucher)
                        else 0.0)


def _entladegrenze_wirksam(soll: Stellgroesse | None) -> float | None:
    """Die Entladegrenze, die der Sollsatz an das Gerät gibt; None heißt frei (kein Grenzwert)."""
    return None if soll is None or soll.grenzen_frei else soll.entladegrenze_w


def _restlast_nachfuehren(wert: float, e: Eingang, z: Zustand, zuordnung: tuple) -> float:
    """Messfrist: Nach einer eigenen Änderung der Entladegrenze bleibt die Restlast stehen, sonst der Messwert.

    Der Hauswert ist eine Bilanz mit der gemeldeten Akkuleistung; die kommt
    einige Sekunden nach der Wirkung. Bis dahin erscheint jede eigene Änderung
    der Entladegrenze mit umgekehrtem Vorzeichen als Hauslast. Deshalb bleibt
    die Restlast nach jeder eigenen Änderung (und nach einem Zuordnungswechsel,
    etwa einem Boxstart) MESSFRIST_S lang stehen; danach gilt der Messwert ganz.
    Ohne gültigen Vortakt (Datenlücke, Uhrsprung, andere Zeitbasis) gilt der
    Messwert, ebenso nach jedem Wechsel der Zuordnung (Lauf, Messung, Recht,
    Sperre, Netzdeckung eines Verbrauchers): Rechte wirken im selben Takt.
    """
    if (not _zahl(z.restlast_w) or z.restlast_zuordnung != zuordnung or e.zeitbasis != z.zeitbasis
            or not _zahl(z.letzte_zeit_s) or not _zahl(z.letzte_monoton_s) or not _zahl(z.messfrist_s)):
        return wert
    dt = e.monoton_s - z.letzte_monoton_s
    if not 0 < dt or abs(e.jetzt_s - z.letzte_zeit_s - dt) > UHR_ABWEICHUNG_S:
        return wert
    return z.restlast_w if e.monoton_s - z.messfrist_s < MESSFRIST_S else wert


def _ladebelegt(v, jetzt):
    # Bestätigte netzgedeckte Wärme braucht nur eine positive Messung;
    # der allgemeine Ladebeleg bleibt für alle anderen Verbraucher.
    schwelle = 0 if v.art == "waermepumpe" and v.netzgedeckt else LADEBELEG_W
    return v.laeuft and (v.watt(jetzt) or 0) > schwelle


def _als_hauslast(anteil) -> bool:
    """Wärmepumpe und Heizstab ohne eigenen Akkuvertrag sind Hauslast: Der Akku trägt sie mit dem Haus."""
    return (anteil.verbraucher.art in ("waermepumpe", "heizstab")
            and anteil.battery_w.grund == "AKKU_NICHT_FREIGEGEBEN:kein_vertrag")


# Gründe, mit denen der Akku eine laufende Box nach den Regeln ganz trägt: wbminSoC-Haltezone, Boden
# bis zum Unterdeckungsstopp (auch Wolke in „PV-Kurve ruhig“ und Pre-Dump-Ziel) und Pre-Dump mit angemeldeter Box.
GANZ_GETRAGEN = ("AKKU_NICHT_FREIGEGEBEN:wbminsoc_hold_zone", "AKKU_NICHT_FREIGEGEBEN:boden", "Pre-Dump")


def _getragen_w(anteil, w) -> float:
    """Wie viel der gemessenen Leistung ``w`` eines ladebelegten Verbrauchers der Akku trägt; der Rest ist offen.

    Ganz: eine Box mit einem Grund aus ``GANZ_GETRAGEN``; sonst das Akkurecht (volles Recht heißt ganz). Nie: eine
    beobachtete Box oder eine Box ohne diese Angabe; Sperre, Reserve, Netzdeckung, gewolltes Netzladen, Auftrag und
    unbekannte Boxmessung haben kein Recht und stehen in der Grundkette vor den Traggründen."""
    v = anteil.verbraucher
    box = v.art.startswith("wallbox_")
    if box and v.beobachtet is not False:
        return 0.0
    if box and anteil.battery_w.grund in GANZ_GETRAGEN:
        return w
    return min(w, max(0.0, anteil.battery_w.wert_w or 0.0))


PV_KURVE_MODUS = 2                 # Gespeicherter Wallbox-Modus „PV-Kurve ruhig“, vom Wallbox-Manager normalisiert.
# Gespeicherte Wallbox-Modi mit Akkustützung bis wbminSoC („PV + Akku bis Untergrenze“, „Sofort bis Preislimit“,
# „Akku bis Abfahrt“; im Wallbox-Manager STORAGE_FLOOR_MODES). Dort begrenzt allein wbminSoC die Stützung, nicht die
# Korridorlage der Ladekurve (R-WB-32, Vertrag „wbminsoc_floor_open“). „Sofort bis Preislimit“ außerhalb des
# Netzfensters liest der Lesepfad je Box als „PV-Kurve ruhig“; der Eintrag 5 wirkt im Netzfenster der Box und ohne
# Modusangabe der Box (bisheriges Verhalten).
UNTERGRENZE_MODI = (4, 5, 12)
# „Grundladung stabil“: Die Entladegrenze bleibt über wbminSoC in jeder Korridorlage offen wie im bisherigen Regler
# (R-SP-15); das Recht der Box setzt der Lesepfad.
GRUNDLADUNG_MODUS = 3


def _modus(v, e):
    """Modus der Box für ihr Akkurecht; ohne Angabe der Anlagenmodus (bisheriges Verhalten)."""
    return v.modus if v.modus is not None else e.haltezone.mode


def _wolke_getragen(v, e, kurve_ok) -> bool:
    """In „PV-Kurve ruhig“ trägt der Akku eine laufende Box ohne eigenes Akkurecht wie am Boden: im und über dem
    Korridor (Klasse ``full``), darunter nur mit dem Wolkenkontingent der Box (``floor_contingent``). Die Klasse
    vergibt der Wallbox-Manager aus der Korridorlage, die dieser Kern meldet; sie folgt binnen eines Wallbox-Takts."""
    return (v.art.startswith("wallbox_") and v.akku_freigabe is False and _ladebelegt(v, e.jetzt_s)
            and kurve_ok and _modus(v, e) == PV_KURVE_MODUS
            and v.klasse in ("floor_contingent", "full"))


def _korridorrest(e, soc, kurve_ok, aktiv, pv, haus) -> bool:
    """Korridorrest (R-SP-09): Steht in „PV-Kurve ruhig“ ein gestecktes Auto, das laden darf, aber nicht lädt, und liegt
    der Akku im Korridor, lädt der Akku frei bis zur Korridor-Obergrenze; sein Anspruch am Budget ist dann die Steigung
    der Korridor-Untergrenze. Ausgenommen (alles wie bisher): beobachtete oder unbekannte Boxen an der Anlage, jedes
    Nutzer-Aus, aktive Notstromreserve, alte Messwerte (jede Box frisch gemessen, PV und Haus bekannt), Aufträge an den
    Akku, die Kurvenformung der Direktvermarktung und bis zum Fensterbeginn das Freihalten vor negativen Börsenpreisen.
    Keine eigene Schwelle, Uhr oder Merker: Die Startqualifizierung der Box ist die Hysterese, der Moduswechsel des
    Akkus die vorhandene (Zeit und Energie)."""
    boxen = [v for v in e.verbraucher if v.art.startswith("wallbox_")]
    return bool(boxen and kurve_ok and not aktiv and pv is not None and haus is not None
                and e.haltezone.mode == PV_KURVE_MODUS and e.kurvenformung is None
                and not e.kurve.platz_halten and not _auftrag_gueltig(e.auftrag, e.jetzt_s)
                and e.kurve.boden_pct <= soc < e.kurve.deckel_pct
                and all(v.beobachtet is False and not v.gesperrt and v.watt(e.jetzt_s) is not None for v in boxen)
                and not any(v.laeuft for v in boxen)
                and any(_zahl(v.anfrage_w) and v.anfrage_w > 0 and not v.netzladen_gewollt for v in boxen))


def _akkuanteil(v, e, soc, reserve, gesperrt, modus, kurve_ok, entlade_max, hausbedarf, zone):
    if v.art.startswith("wallbox_") and v.leistung.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W) is None:
        return VerbraucherBudget(v, Anteil(None, False, "WALLBOX_MESSUNG_UNBEKANNT"))
    grund = ("gesperrt" if v.gesperrt else "reserve" if gesperrt or reserve is None else
        "netzgedeckt" if v.netzgedeckt else
        "netzladen_gewollt" if v.netzladen_gewollt else
        "auftrag" if modus in ("HALTEN", "NETZLADEN", "ENTLADEN", "LADEN") else
        "wbminsoc_hold_zone" if v.art.startswith("wallbox_") and zone["active"] else
        "kein_vertrag" if v.akku_freigabe is None else
        "boden_unbekannt" if not _zahl(v.boden_pct) or not 0 <= v.boden_pct <= 100 else
        "boden" if soc <= max(reserve, v.boden_pct) or _wolke_getragen(v, e, kurve_ok) else
        "keine_freigabe" if v.akku_freigabe is not True else
        "klasse" if v.klasse in ("pv_only", "floor_closed") else
        # Bis zur Korridor-Oberkante kein Akkurecht, außer in „Grundladung stabil“ und den Modi bis zur Untergrenze:
        # Dort gilt das Recht des Wallbox-Vertrags über wbminSoC wie im bisherigen Regler; es endet am Boden
        # (wbminSoC bzw. Reserve).
        "kurve" if (kurve_ok and soc <= e.kurve.deckel_pct and v.klasse != "floor_contingent"
                    and _modus(v, e) not in (*UNTERGRENZE_MODI, GRUNDLADUNG_MODUS)) else
        "hausbedarf_unbekannt" if hausbedarf is None else "")
    kappe = max(0.0, v.akku_kappe_w) if _zahl(v.akku_kappe_w) else entlade_max
    wert = (min(max(0.0, entlade_max - hausbedarf), kappe) if not grund else
        None if grund in ("kein_vertrag", "hausbedarf_unbekannt", "boden_unbekannt") else 0.0)
    return VerbraucherBudget(v, Anteil(wert, wert is not None,
        "AKKU_NICHT_FREIGEGEBEN:" + grund if grund else "AKKU_FREIGEGEBEN"))


def _vorab_boden(reserve, ziel):
    """Der zusätzliche Auftrag und die Haltezone lesen denselben gültigen Boden."""
    return max(reserve, ziel) if (_zahl(reserve) and 0 <= reserve <= 100
        and _zahl(ziel) and 0 <= ziel <= 100) else None


def _vorab_anteil(v, e, soc, reserve, gesperrt, modus, kurve_ok,
                  entlade_max, hausbedarf, zone, aktiv, rate, am_ziel=None):
    normal = _akkuanteil(v, e, soc, reserve, gesperrt, modus, kurve_ok,
        entlade_max, hausbedarf, zone)
    if (am_ziel is not None and v.vorab_angemeldet and v.art.startswith("wallbox_")
            and (normal.battery_w.wert_w or 0) <= 0):
        # Am Pre-Dump-Ziel endet das Recht; die angemeldete Box steht am Boden (Ziel samt Hysterese).
        # Eine laufende Box trägt der Deckel bis zum Unterdeckungsstopp, eine stehende bekommt keinen Anteil.
        # Sperre, Reserve, Netzdeckung, Auftrag und Haltezone gehen wie bei jedem Recht vor.
        ende = _akkuanteil(replace(v, akku_freigabe=True, boden_pct=min(100.0, am_ziel + VORAB_ABSTAND_PP)),
            e, soc, reserve, gesperrt, modus, False, entlade_max, hausbedarf, zone)
        return replace(ende, verbraucher=v)
    if not aktiv:
        return normal
    normal = replace(normal, normal_w=normal.battery_w.wert_w)
    if not v.vorab_angemeldet:
        return normal
    anfrage = (max(v.anfrage_w, rate) if v.art.startswith("wallbox_")
        and _zahl(v.anfrage_w) else v.anfrage_w)
    normal = replace(normal, verbraucher=replace(v, anfrage_w=anfrage))
    # Eine Box lädt bis zum Pre-Dump-Ziel mit dem ganzen Entladerahmen hinter dem Haus: Der Akku wird gleich tief
    # geleert, und was die Box nicht nimmt, ginge ins Netz. Wärmepumpe und Heizstab folgen der geplanten Leistung.
    vorab = replace(v, akku_freigabe=True, boden_pct=_vorab_boden(reserve, e.auftrag.ziel_pct),
        akku_kappe_w=None if v.art.startswith("wallbox_") else rate, klasse="Pre-Dump", anfrage_w=anfrage)
    zusatz = _akkuanteil(vorab, e, soc, reserve, gesperrt, modus,
        False, entlade_max, hausbedarf, zone)
    # F1: Null Zusatzanteil entzieht niemals ein bestehendes Akkurecht.
    if (zusatz.battery_w.wert_w or 0) <= (normal.battery_w.wert_w or 0):
        return normal
    return replace(zusatz, normal_w=normal.battery_w.wert_w,
        battery_w=replace(zusatz.battery_w, grund="Pre-Dump"))


def _kurvenrate(k: Kurve, ziel, soc, jetzt) -> float:
    return max(0.0, (ziel - soc) / 100.0 * k.kapazitaet_wh * SEKUNDEN_PRO_STUNDE / (k.zielzeit_s - jetzt))


def _kurve_gueltig(k: Kurve | None, jetzt: float) -> bool:
    return bool(isinstance(k, Kurve) and isinstance(k.quelle, str) and k.quelle and all(_zahl(v) for v in (
        k.boden_pct, k.deckel_pct, k.ziel_pct, k.zielzeit_s,
        k.gueltig_bis_s, k.kapazitaet_wh))
        and 0 <= k.boden_pct <= k.deckel_pct <= 100
        and 0 <= k.ziel_pct <= 100 and k.kapazitaet_wh > 0
        and jetzt <= k.gueltig_bis_s and jetzt < k.zielzeit_s)


def _auftrag_gueltig(a: Auftrag | None, jetzt: float) -> bool:
    return bool(isinstance(a, Auftrag) and isinstance(a.quelle, str) and a.quelle and _zahl(a.beginn_s)
                and _zahl(a.ende_s) and a.beginn_s <= jetzt < a.ende_s)


def _rohbilanz(e: Eingang) -> Eingang:
    """Der Hauswert der Bilanz verwendet dieselben rohen Quellen genau einmal."""
    if e.haus.quelle != "Bilanz":
        return e
    pv = e.pv.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W)
    netz = e.netz.zahl(e.jetzt_s, -LEISTUNG_MAX_W, LEISTUNG_MAX_W)
    akku = e.akku.zahl(e.jetzt_s, -LEISTUNG_MAX_W, LEISTUNG_MAX_W)
    nativ = ((e.native_anlage.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W),)
             if e.native_anlage is not None else tuple(p.leistung.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W)
                  for p in e.verbraucher if p.art == "wallbox_nativ" and not p.im_haus))
    haus = (replace(e.haus, wert=max(0.0, pv + netz - akku - sum(nativ)))
            if None not in (pv, netz, akku) and None not in nativ else
            replace(e.haus, wert=None, gueltig=False, grund="BILANZQUELLE_UNGUELTIG"))
    return replace(e, haus=haus)


def _reserve(e, z, neu, soc, fehler):
    """Ein Maximum, ein Latch mit Herkunft, ein energiebasierter Entladerahmen."""
    dt = _schrittzeit(e, z)
    eigene = e.eigene_reserve.zahl(e.jetzt_s, 0, 100, GERAETE_FRIST_S)
    geraet = e.geraetereserve.zahl(e.jetzt_s, 0, 100, GERAETE_FRIST_S)
    alt = {a.quelle: a.pct for a in z.reserve_anteile}
    # Ein altes Zweikomponentengedächtnis enthält ausschließlich Basisreserve.
    if not alt and z.reserve_pct is not None:
        alt = dict(eigene=z.reserve_pct, geraet=z.reserve_pct)
    altbasis = max((wert for name, wert in alt.items() if name != 'vorhalt'), default=None)
    basis = {name: wert if wert is not None else altbasis
             for name, wert in (("eigene", eigene), ("geraet", geraet))}
    anteile = {name: wert for name, wert in basis.items() if wert is not None}
    v = e.vorhalt
    angefordert = (e.regelung_an is True and e.notstrom.zahl(e.jetzt_s, 0, 4) not in (1, 4)
                   and v is not None and v.status in ("aktiv", "Prognosefallback", "Schattenfehler")
                   and v.grund != "backup_disabled")
    vorhalt = (v.boden_pct if angefordert
               and _zahl(v.boden_pct) and _zahl(v.gueltig_bis_s)
               and e.jetzt_s <= v.gueltig_bis_s else None)
    unbekannt = angefordert and vorhalt is None
    if vorhalt is not None:
        anteile['vorhalt'] = vorhalt
    reserve = max(anteile.values()) if anteile else None
    nur_geraet = eigene == 0.0 and geraet is not None and reserve == geraet and not (
        vorhalt is not None and vorhalt > geraet)
    ausloeser = set(z.reserve_ausloeser)
    if z.reserve_aktiv and not ausloeser:
        ausloeser = {name for name, wert in alt.items() if wert == z.reserve_pct}
    ausloeser.intersection_update(anteile)
    if nur_geraet:
        ausloeser.difference_update(('eigene', 'geraet'))
    if not fehler and soc is not None:
        ausloeser.update(name for name, wert in anteile.items() if wert > 0 and soc <= wert
                        and not (nur_geraet and name in ('eigene', 'geraet')))
    aktiv = bool(ausloeser)
    erholung, proben = 0.0, 0
    if (not fehler and aktiv and reserve is not None and soc > reserve
            and soc >= min(100.0, reserve + RESERVE_ABSTAND_PP)
            and (eigene is not None or geraet is not None or vorhalt is not None)):
        # Bewegliche Böden verdienen dieselbe kontinuierliche Erholung, solange
        # jede Probe den jeweils aktuellen Energieabstand tatsächlich belegt.
        if (dt > 0 and _zahl(z.letzte_messzeit_s) and _zahl(z.erholung_s)
                and type(z.erholung_proben) is int
                and 0 <= z.erholung_s <= max(0, z.erholung_proben - 1) * LIVE_FRIST_S
                and 0 <= e.messzeit_s - z.letzte_messzeit_s <= LIVE_FRIST_S):
            if e.messzeit_s == z.letzte_messzeit_s:
                erholung, proben = z.erholung_s, z.erholung_proben
            else:
                erholung = z.erholung_s + (min(dt, e.messzeit_s-z.letzte_messzeit_s)
                                           if z.erholung_proben else 0.0)
                proben = z.erholung_proben + 1
        else:
            proben = 1
        if erholung >= RESERVE_ERHOLUNG_S:
            aktiv, ausloeser = False, set()
    neu = replace(neu, reserve_aktiv=aktiv, reserve_pct=reserve,
        reserve_anteile=tuple(Reserveanteil(name, wert) for name, wert in sorted(anteile.items())),
        reserve_ausloeser=tuple(sorted(ausloeser)), erholung_s=erholung,
        erholung_proben=proben, letzte_messzeit_s=e.messzeit_s if not fehler else None,
        vorhalt_konto=v.konto if v else z.vorhalt_konto,
        vorhalt_zeitbasis=v.zeitbasis if v else z.vorhalt_zeitbasis,
        abweichungen=v.abweichungen if v else ())
    entladen = e.max_entladen.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W, GERAETE_FRIST_S)
    rahmen = 0.0 if unbekannt or aktiv or reserve is None or eigene == 0 and geraet is None else entladen
    if (rahmen is not None and v and vorhalt is not None and _zahl(v.kapazitaet_wh)
            and _zahl(v.energie_wh) and _zahl(e.ausgabe_dauer_s) and e.ausgabe_dauer_s > 0):
        # Eine ganze SoC-Stufe trägt die Quantisierung; die Reichweite trägt
        # die mögliche Ausgabehaltung. Kein weiterer Vorhalteausgang.
        reichweite = max(35.0, LIVE_FRIST_S + e.ausgabe_dauer_s)
        safe_wh = max(0.0, v.energie_wh - reserve*v.kapazitaet_wh/100 - v.kapazitaet_wh/100)
        rahmen = min(rahmen, safe_wh*SEKUNDEN_PRO_STUNDE/reichweite)
    return neu, reserve, nur_geraet, rahmen, unbekannt


def _endlicher_auftrag(e, z, neu, soc):
    a = e.auftrag
    rest_alt = z.netzauftrag_rest_wh
    if _zahl(rest_alt):
        vergangen = max(0.0, e.monoton_s-z.letzte_monoton_s) if (
            e.zeitbasis == z.zeitbasis and _zahl(z.letzte_monoton_s) and _zahl(e.monoton_s)) else 0.0
        rest_alt = max(0.0, rest_alt-z.netzauftrag_rate_w*vergangen/3600)
    neu = replace(neu, netzauftrag_rest_wh=rest_alt, netzauftrag_rate_w=0.0)
    if not _auftrag_gueltig(a, e.jetzt_s):
        return a.unabhaengig if a and a.rest_wh is not None else a, neu, None
    if a.rest_wh is None:
        return a, neu, None
    rest = a.rest_wh
    if z.netzauftrag_konto == a.konto and _zahl(rest_alt):
        # Tatsächlich gehaltene Ausgabezeit, auch bei noch nicht fälliger
        # Optimierung. Replan und Duplikatprobe erneuern das Konto nicht.
        # Eine tatsächlich höhere Zielpflicht darf nur ihre zusätzliche Energie
        # nachfordern. Gleiches Replan-Ziel oder Zurück-/Wiederhochsetzen geben
        # bereits kontierte Wh nicht noch einmal frei.
        mehrbedarf = max(0.0, a.energieziel_wh-z.netzauftrag_ziel_wh) if (
            _zahl(a.energieziel_wh) and _zahl(z.netzauftrag_ziel_wh)) else 0.0
        rest = min(rest, rest_alt+mehrbedarf)
    ziel = max(a.energieziel_wh, z.netzauftrag_ziel_wh) if (
        z.netzauftrag_konto == a.konto and _zahl(a.energieziel_wh)
        and _zahl(z.netzauftrag_ziel_wh)) else a.energieziel_wh
    neu = replace(neu, netzauftrag_konto=a.konto, netzauftrag_rest_wh=rest,
                  netzauftrag_rate_w=0.0, netzauftrag_ziel_wh=ziel)
    dauer = e.ausgabe_dauer_s
    rate = min(a.rate_w, rest*3600/dauer) if (_zahl(rest) and _zahl(dauer) and dauer > 0
        and _zahl(a.rate_w)) else 0.0
    if rate < 300 or (_zahl(a.ziel_pct) and _zahl(soc) and soc >= a.ziel_pct):
        return a.unabhaengig, neu, None
    if _auftrag_gueltig(a.unabhaengig, e.jetzt_s):
        b = a.unabhaengig
        if b.modus == 'NETZLADEN' and _zahl(b.rate_w) and _zahl(b.ziel_pct):
            rate = max(rate, b.rate_w)
    return replace(a, rate_w=rate, rest_wh=rest), neu, rate


def _entladeleistung(a, e, z, entlade_max, akku):
    """Akkuleistung eines Entladeauftrags (Energiebezug Akku).

    Die Rate, ohne Rate das Gerätemaximum, nie über dem reservebegrenzten Rahmen. Ein Exportauftrag folgt dem
    Netzpunktvertrag des Produkts: Das Exportbudget (Rate) ist die Obergrenze; unter der Mindesteinspeisung hebt er
    bis dahin an, nimmt erst über einem Halteband zurück, mit Rampen und aufgerundetem Schritt, und exportiert nicht,
    wenn die Entladung den lokalen Bedarf nicht deckt. Vorwert ist der eigene letzte Sollsatz. Eine Rate
    0 W heißt 0 W, nur ein Auftrag ohne Rate nutzt das Gerätemaximum. Ohne gültige Messung: None (gibt nichts frei)."""
    if not _zahl(entlade_max) or akku is None:
        return None
    basis = min(max(0.0, a.rate_w), entlade_max) if _zahl(a.rate_w) else entlade_max
    n = a.netzpunkt
    if n is None:
        return basis
    netz = e.netz.zahl(e.jetzt_s, -LEISTUNG_MAX_W, LEISTUNG_MAX_W)
    pv = e.pv.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W)
    haus = e.haus.zahl(e.jetzt_s, HAUS_MIN_W, LEISTUNG_MAX_W)
    if None in (netz, akku, pv, haus):
        return None
    ist = max(0.0, -akku)
    # Hausverbrauch einschließlich der Verbraucher im Haus, genau einmal (Prinzip 7).
    defizit = max(0.0, haus - pv)
    fehler = max(0.0, netz + n.mindest_w - n.totband_w)
    netz_bedarf = ist + fehler if fehler > 0 else 0.0
    # Wie im Produkt: Der Wunsch bleibt im Exportbudget; Mehrbedarf des Hauses hebt nicht darüber (Importwächter).
    gewuenscht = min(basis, max(basis, netz_bedarf))
    vorher = (z.soll.entlade_soll_w if z.soll is not None and z.soll.modus == "ENTLADEN"
              and _zahl(z.soll.entlade_soll_w) else ist)
    vorher = max(0.0, min(basis, vorher))
    if gewuenscht > vorher:
        soll = max(min(gewuenscht, vorher + n.auf_w), min(gewuenscht, max(defizit + n.mindest_w, netz_bedarf)))
    elif gewuenscht < vorher:
        raum = max(0.0, max(0.0, -netz) - n.mindest_w - max(n.totband_w, n.marge_w))
        soll = vorher if raum < n.schritt_w else max(gewuenscht, vorher - min(n.ab_w, raum), basis)
    else:
        soll = gewuenscht
    stufe = max(1.0, n.schritt_w)
    soll = min(basis, ceil(soll / stufe) * stufe) if soll > 0 else 0.0
    # Importwächter aus dem lokalen Bedarf (Haus inklusive Verbraucher minus PV), nicht aus dem Netzbezug: Der hängt
    # von der eigenen Entladung ab. Im Exportbetrieb ist beides gleich; nach dem Ende deckt der Speicher das Haus
    # selbst, das Netz steht bei 0, und eine Netzprüfung gäbe den Export im nächsten Takt wieder frei (Pendeln).
    # Wie im Produkt: stationärer Lagenunterschied bis etwa η = 0,81,
    # höchstens ((1 − η) / η)² des Solls plus 2 W Rundung.
    # Verzögerte Übergangswerte stützen den neuen Zustand.
    lief = (z.soll is not None and z.soll.modus == "ENTLADEN"
            and _zahl(z.soll.entlade_soll_w) and z.soll.entlade_soll_w > 0)
    if defizit - soll > n.lastmarge_w - (0 if lief else ceil(0.056 * soll) + 2):
        return 0.0
    return soll


def _entladekonto(a, e, z, neu, akku):
    """Energiekonto eines Entladeauftrags mit Restenergie (Akku): gemessene Entladung je Schritt, solange der
    eigene Sollsatz dieses Kontos entlud; ein Neuplan mit demselben Konto setzt es nicht zurück. Rückgabe
    (verbleibende Wh einschließlich Tagesgrenze, Folgezustand)."""
    dt = _schrittzeit(e, z)
    lief = z.entlade_konto == a.konto and z.soll is not None and z.soll.modus == "ENTLADEN"
    zuwachs = max(0.0, -akku) * dt / SEKUNDEN_PRO_STUNDE if lief and akku is not None else 0.0
    erbracht = (z.entlade_wh if z.entlade_konto == a.konto and _zahl(z.entlade_wh) else 0.0) + zuwachs
    p = a.platz
    # Tageskonto je Ortstag (Platzschaffen wie der Produktregler), sonst je UTC-Tag.
    tag = p.tag if p is not None and isinstance(p.tag, int) else int(e.jetzt_s // 86400)
    tag_wh = (z.entlade_tag_wh if z.entlade_tag == tag and _zahl(z.entlade_tag_wh) else 0.0) + zuwachs
    neu = replace(neu, entlade_konto=a.konto, entlade_wh=erbracht, entlade_tag=tag, entlade_tag_wh=tag_wh)
    rest = max(0.0, a.rest_wh - erbracht)
    if p is not None and p.slot is not None and _zahl(p.slot_rest_wh):
        # Zweites Konto je Planslot: der Rest späterer Slots wird nicht im aktuellen entladen.
        slot_wh = (z.entlade_slot_wh if z.entlade_slot == p.slot and _zahl(z.entlade_slot_wh) else 0.0) + (
            zuwachs if z.entlade_slot == p.slot else 0.0)
        neu = replace(neu, entlade_slot=p.slot, entlade_slot_wh=slot_wh)
        rest = min(rest, max(0.0, p.slot_rest_wh - slot_wh))
    if _zahl(a.tagesgrenze_wh):
        rest = min(rest, max(0.0, a.tagesgrenze_wh - tag_wh))
    return rest, neu


def _platz_leistung(a, e, z, soc, boden, entlade_max):
    """Leistung des Platzschaffens wie im Produktregler: aus SoC-Abstand über dem Halteabstand oder aus dem Druck je
    Horizont, mindestens die Mindestleistung, höchstens die Auftragsrate; Rampe je Takt ab dem eigenen letzten Satz,
    der Start beginnt bei Mindestleistung plus einem Schritt."""
    p = a.platz
    rate = min(a.rate_w, entlade_max) if _zahl(a.rate_w) and _zahl(entlade_max) else None
    if rate is None:
        return None
    abstand_w = max(0.0, soc - boden - p.halte_pct) / 100.0 * p.kapazitaet_wh / p.horizont_h
    druck_w = p.druck_wh / p.horizont_h
    ziel = max(p.min_w, min(rate, max(abstand_w, druck_w)))
    lief = (z.soll is not None and z.soll.modus == "ENTLADEN" and z.entlade_konto == a.konto
            and _zahl(z.soll.entlade_soll_w) and z.soll.entlade_soll_w > 0)
    if lief:
        vorher = z.soll.entlade_soll_w
        soll = min(ziel, vorher + p.schritt_w) if ziel > vorher else max(ziel, vorher - p.schritt_w)
    else:
        soll = min(ziel, p.min_w + p.schritt_w)
    return max(0.0, min(soll, rate))


def _netzbox_ladewert(e, z, faellig, ladegrenze, rahmen):
    """Fester Ladewert für den Kurvenbedarf des Speichers, während eine Wallbox gewollt aus dem Netz lädt.

    Im Automodus lädt der Speicher in dieser Lage nichts, weil das Auto den Netzpunkt in den Bezug zieht. Der Wert
    ist die normale Ladegrenze, höchstens der Sonnenrest (PV nach dem Haus ohne Wallbox und nach einer festen
    Anlagenlast, derselbe Wert wie im Verbraucherbudget) und höchstens der Netzladerahmen je Phase. Die Wallbox
    zählt genau einmal: Die externe ist aus dem Hauswert herausgerechnet, die E3DC-Wallbox steckt nicht darin; hier
    wird keine abgezogen. Gerechnet wird nur im Kerntakt aus eingeschwungenen Werten, dazwischen bleibt der letzte
    Sollsatz stehen. Ohne gültige PV-, Haus-, Anlagen-, Phasen- oder Wallboxmessung gibt es keinen Ladewert (None:
    Halten). Start ab Mindestleistung plus Totband, Halten bis zur Mindestleistung.
    """
    boxen = [v for v in e.verbraucher if v.art.startswith("wallbox_")]
    rest = sonnenrest_w(e)
    if (rest is None or rahmen is None or not boxen
            or any(v.leistung.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W) is None for v in boxen)):
        return None
    lief = z.soll is not None and z.soll.modus == "LADEN" and e.zeitbasis == z.zeitbasis
    if not faellig:
        return z.soll.lade_soll_w if lief else None
    wert = min(ladegrenze, rest, rahmen)
    return wert if wert >= ENTLADE_MINDEST_W + (0.0 if lief else ENTLADE_TOTBAND_W) else None


HAND_STILLSTAND_PCT = 95.0
HAND_STILLSTAND_S = 600.0


def _hand_stillstand(a, e, z, neu, soc):
    """B07: Ein Handladeauftrag endet wie im Produkt, wenn der Speicher ab 95 % zehn Minuten lang nicht um einen
    Prozentpunkt steigt; danach bleibt er beendet (normale Regelung, kein Halten). Die Frist läuft auf der monotonen
    Kernuhr; eine neue Zeitbasis beginnt sie konservativ neu, ein beendeter Auftrag bleibt beendet."""
    if a.quelle != "manual" or not _zahl(soc):
        return False, neu
    konto = "manual:%s:%s" % (a.beginn_s, a.ziel_pct)
    if z.hand_konto == konto and z.hand_fertig:
        return True, neu
    if soc < HAND_STILLSTAND_PCT:
        return False, replace(neu, hand_konto=konto, hand_anker_soc=None, hand_anker_s=None, hand_fertig=False)
    gleich = z.hand_konto == konto and e.zeitbasis == z.zeitbasis and _zahl(z.hand_anker_s)
    if not gleich or not _zahl(z.hand_anker_soc) or soc >= z.hand_anker_soc + 1.0:
        return False, replace(neu, hand_konto=konto, hand_anker_soc=soc, hand_anker_s=e.monoton_s, hand_fertig=False)
    fertig = e.monoton_s - z.hand_anker_s >= HAND_STILLSTAND_S
    return fertig, replace(neu, hand_fertig=fertig)


def _abrunden(wert, schritt):
    """Wie der Produktvertrag: auf den Budgetschritt abrunden, unter 300 W keine Entladung."""
    stufe = max(1.0, schritt) if _zahl(schritt) else 100.0
    return max(ENTLADE_MINDEST_W, (wert // stufe) * stufe) if _zahl(wert) and wert >= ENTLADE_MINDEST_W else 0.0


def _vorab_netz(a, e, z, neu, entlade_max, akku):
    """V03: Netzrückfall des Pre-Dump über denselben Entladeweg; sonst bleibt der Verbraucherpfad.

    Der Rückfall beginnt, wenn kein Verbraucherpfad frei ist, die Frist naht, die späteste Entladezeit erreicht ist
    oder die Verbraucher die Leistung länger als die Wartezeit nicht annehmen; ein laufender Rückfall bleibt, bis ein
    Verbraucher annimmt. Gilt das Fahrzeug-Zeitfenster, entscheidet dessen späteste Startzeit statt der Warteuhr.
    Ob die Verbraucher bei naher Frist zu wenig annehmen (unter 65 %), misst der Kern an der Rate seines Auftrags
    (aus Plan und Ladestand), nicht an der Rückfallrate der Aufnahme: Diese folgt der Netz- und Akkumessung und damit
    dem eigenen Befehl des Vortakts.
    Ohne Entladerahmen (Reserve, Schranke 2) oder ohne gültige Netzmessung (Schranke 4) beginnt und hält kein
    Rückfall. Ohne Dringlichkeit hebt er wie der Produktpfad in Rampenschritten an. Rückgabe (Akkuleistung oder None,
    Folgezustand)."""
    f = a.netzrueckfall
    nimmt = f.last_w >= f.schwelle_w
    gleich = e.zeitbasis == z.zeitbasis
    seit = (e.jetzt_s if nimmt or not gleich or not _zahl(z.vorab_warte_seit_s) or z.vorab_warte_seit_s > e.jetzt_s
            else z.vorab_warte_seit_s)
    laeuft = gleich and z.vorab_netz_aktiv
    neu = replace(neu, vorab_warte_seit_s=seit)
    faellig = (laeuft and not nimmt or not f.verfuegbar
               or not nimmt and (f.frist_nah or f.faellig or f.bev_faellig
                                 or not f.bev_fenster and e.jetzt_s - seit >= f.warte_s)
               or nimmt and f.last_w < max(f.schwelle_w, 0.65 * a.rate_w) and f.frist_nah)
    netz = e.netz.zahl(e.jetzt_s, -LEISTUNG_MAX_W, LEISTUNG_MAX_W)
    if not faellig or not f.erlaubt or not _zahl(entlade_max) or entlade_max <= 0 or netz is None:
        return None, neu
    rate = min(f.rate_w, entlade_max)
    if _zahl(f.export_grenze_w):
        rate = _abrunden(min(rate, f.export_grenze_w), f.schritt_w)
        if rate < ENTLADE_MINDEST_W:
            # Am Exportlimit hält ein laufender Rückfall DISCH 0 W, ein neuer wartet (Produktvertrag).
            return (0.0, replace(neu, vorab_netz_aktiv=True)) if laeuft else (None, neu)
    if not nimmt and _zahl(f.hard_grenze_w):
        rate = min(rate, _abrunden(f.hard_grenze_w, f.schritt_w))
    if not (f.waechter or f.frist_nah or f.faellig or f.bev_faellig):
        # Rampe wie im Produktpfad: Basis ist der eigene letzte Rückfallsatz, beim Übergang die gemessene Entladung.
        vorher = (z.soll.entlade_soll_w if laeuft and z.soll is not None and z.soll.modus == "ENTLADEN"
                  and _zahl(z.soll.entlade_soll_w) else max(0.0, -akku) if akku is not None else 0.0)
        vorher = 0.0 if not laeuft and vorher < 250.0 else min(max(0.0, vorher), rate)
        if rate > vorher:
            gerampt = min(rate, vorher + f.rampe_w)
            if 0 < gerampt < ENTLADE_MINDEST_W:
                gerampt = min(rate, ENTLADE_MINDEST_W)
            stufe = max(1.0, f.schritt_w)
            rate = min(rate, ceil(gerampt / stufe) * stufe)
    return rate, replace(neu, vorab_netz_aktiv=True)


def schritt(eingang: Eingang, vorzustand: Zustand) -> Ergebnis:
    """Entscheidet ohne I/O; der Vorzustand wird niemals verändert."""
    e, z = eingang, vorzustand
    # Warteuhr und Rückfall des Pre-Dump gelten nur, solange der Verbraucherauftrag sie in diesem Zyklus fortschreibt.
    neu = replace(z, kandidat=None, kandidat_s=0.0, kandidat_wh=0.0, restlast_w=None, restlast_zuordnung=(),
                  vorab_warte_seit_s=None, vorab_netz_aktiv=False, wp_getrennt=e.wp_getrennt)
    notstrom = e.notstrom.zahl(e.jetzt_s, 0, 4)
    soc = e.soc.zahl(e.jetzt_s, 0, 100)
    # Schutzliste 2: genau die vier vereinbarten Gesamtauslöser.
    fehler = (not _zahl(e.messzeit_s) or not _zahl(e.jetzt_s)
              or not 0 <= e.jetzt_s - e.messzeit_s <= LIVE_FRIST_S
              or not _zahl(e.monoton_s) or not isinstance(e.zeitbasis, str) or not e.zeitbasis
              or e.regelung_an is not True or e.rscp_fehler is not False or soc is None or notstrom not in (0, 2, 3))
    neu, reserve, nur_geraet, entlade_max, reserve_vorgabe = _reserve(e, z, neu, soc, fehler)
    # Akkubezogene Aufträge haben ihr eigenes Konto; das Netzladekonto gilt nur für Netzenergie (keine Umdeutung).
    if e.auftrag is not None and e.auftrag.modus in ("VORAB", "ENTLADEN"):
        a, endliche_rate = e.auftrag, None
        neu = replace(neu, netzauftrag_rate_w=0.0)
    else:
        a, neu, endliche_rate = _endlicher_auftrag(e, z, neu, soc)
    # Schutzliste 1: Nutzer und echte Insel haben Vorrang vor Datenfehlern.
    if e.regelung_an is False or notstrom in (1, 4):
        code = "REGELUNG_AUS" if e.regelung_an is False else "INSEL"
        neu = replace(neu, optimierung=None, erholung_s=0, erholung_proben=0, letzte_messzeit_s=None,
                      netzauftrag_konto=None, netzauftrag_rest_wh=None, netzauftrag_rate_w=0.0,
                      netzauftrag_ziel_wh=None)
        return _abschluss(e, z, neu, Stellgroesse(), _unbekannt(code), code,
                           "Die Regelung gibt die Grenzen einmalig an das Gerät zurück.")
    if fehler:
        soll = (Stellgroesse(entladegrenze_w=0.0, grenzen_frei=False)
                if neu.reserve_aktiv else Stellgroesse())
        neu = replace(neu, optimierung=None, erholung_s=0, erholung_proben=0, letzte_messzeit_s=None)
        return _abschluss(e, z, neu, soll, _unbekannt("DATENFEHLER"), "DATENFEHLER",
                           "Die Messdaten fehlen; nur eine bereits aktive Entladesperre bleibt bestehen.")

    dt = _schrittzeit(e, z)
    aktiv = neu.reserve_aktiv
    eigene = e.eigene_reserve.zahl(e.jetzt_s, 0, 100, GERAETE_FRIST_S)
    geraet = e.geraetereserve.zahl(e.jetzt_s, 0, 100, GERAETE_FRIST_S)
    laden = e.max_laden.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W, GERAETE_FRIST_S)
    entladen = e.max_entladen.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W, GERAETE_FRIST_S)
    # Fehlende Gerätegrenzen werden nicht als gemessene Null ausgegeben.
    if laden is None or entladen is None:
        soll = Stellgroesse(entladegrenze_w=0.0, grenzen_frei=False) if aktiv else Stellgroesse()
        return _abschluss(e, z, replace(neu, optimierung=None), soll, _unbekannt("GERAETEGRENZE_UNBEKANNT"),
                           "GERAETEGRENZE_UNBEKANNT", "Ohne belegte Gerätegrenzen gibt es keine neue Optimierung.")
    e = _rohbilanz(e)
    kurve_ok = _kurve_gueltig(e.kurve, e.jetzt_s)
    # Laufender Rest ist kein neuer Optimierungsauftrag. Eine reine Ratenänderung eines Netzladeauftrags ohne feste
    # Energiemenge (Markt, Preis-Boost, Unwetter, Hand, Lastspitzenpuffer) ist ebenfalls kein neuer Auftrag; die neue
    # Rate wirkt im nächsten Kerntakt. Neue Anweisung bleiben Art, Quelle, Ende und Ziel (eine Regel statt des früheren
    # Sonderfalls für das Puffer-Nachladen).
    # Auch bei PV speichern sind Rate und DC-Überschuss, die sich je Zyklus ändern, keine neue Anweisung.
    vorgabe_auftrag = (a.modus, a.quelle, a.ende_s, a.ziel_pct) if (
        a is not None and (a.modus in ("VORAB", "PVLADEN") or a.modus == "NETZLADEN" and a.rest_wh is None)) else (
        a.modus, a.konto, a.ende_s, a.unabhaengig) if a is not None and a.rest_wh is not None else a
    vorgabe = (e.kurve if kurve_ok else None,
               vorgabe_auftrag if _auftrag_gueltig(a, e.jetzt_s) else None)
    o = z.optimierung
    # Die Frischeverlängerung desselben Wallbox-HALTEN ist kein neuer Auftrag.
    vergleich = vorgabe
    if (o is not None and isinstance(vorgabe[1], Auftrag)
            and isinstance(o.vorgabe[1], Auftrag) and a.modus == "HALTEN"
            and a.quelle.startswith(WALLBOX_QUELLENPRAEFIX)):
        vergleich = (vorgabe[0], replace(a, ende_s=o.vorgabe[1].ende_s))
    # Andere Vorgabenbeginne/-enden bleiben unmittelbare Anweisungen.
    faellig = (o is None or e.zeitbasis != z.zeitbasis or not _zahl(o.monoton_s)
               or not 0 <= e.monoton_s - o.monoton_s < OPTIMIERUNGSTAKT_S
               or vergleich != o.vorgabe or aktiv != z.reserve_aktiv)
    vorab = (_auftrag_gueltig(a, e.jetzt_s) and a.modus == "VORAB"
        and _zahl(a.ziel_pct) and 0 <= a.ziel_pct <= 100
        and _zahl(a.rate_w) and 300 <= a.rate_w <= entladen)
    if vorab:
        neu = replace(neu, vorab_latch=z.vorab_latch if not faellig or
            o is not None and e.zeitbasis == z.zeitbasis and o.vorgabe[1] == vorgabe_auftrag else
            a.ziel_pct if soc < a.ziel_pct + VORAB_ABSTAND_PP else None)
        if soc <= a.ziel_pct:
            neu = replace(neu, vorab_latch=a.ziel_pct)
        elif soc >= a.ziel_pct + VORAB_ABSTAND_PP:
            neu = replace(neu, vorab_latch=None)
        faellig = faellig or neu.vorab_latch != z.vorab_latch
    elif z.vorab_latch is not None and not (_auftrag_gueltig(a, e.jetzt_s) and a.modus == "VORAB"):
        # C03: Ohne gültigen Pre-Dump-Auftrag gibt es kein eigenes Ziel mehr; der Bodenhalt (und mit ihm die Sperre
        # der Haltezone) endet mit dem Auftrag, nicht erst am Abstand über dem Ziel.
        neu = replace(neu, vorab_latch=None)
    # Anschlussrahmen nur an einer Fälligkeit; der kurze Takt prüft
    # weiter die Daten, reagiert aber nicht auf eigene Leistungssprünge.
    phasen = tuple(w.zahl(e.jetzt_s, -LEISTUNG_MAX_W, LEISTUNG_MAX_W)
                   for w in e.anschluss_phasen)
    akku = e.akku.zahl(e.jetzt_s, -LEISTUNG_MAX_W, LEISTUNG_MAX_W)
    anschluss = e.anschluss_a.zahl(e.jetzt_s, 0, 1000, GERAETE_FRIST_S)
    rahmen = None
    if (len(phasen) == 3 and None not in phasen and akku is not None and anschluss is not None
            and _zahl(e.anschluss_abstand_a) and e.anschluss_abstand_a >= 0):
        # Derselbe Phasenvertrag wie im Speicherregler, ohne Ersatz aus der Netzsumme.
        rahmen = (market_grid_charge_room_w(
            dict(grid_max_amps=anschluss, grid_max_reserve_amp=e.anschluss_abstand_a),
            dict(zip(("grid_p1", "grid_p2", "grid_p3"), phasen),
                Battery_Power=akku, _ts=e.jetzt_s, pvi_ac_max_phase_count=e.akku_phasen,
                pvi_ac_max_phase_count_valid=True, managed_vehicle_phases=dict(ts=e.jetzt_s,
                    phase_w=[w.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W) for w in e.fahrzeug_phasen])),
            now_s=e.jetzt_s) if faellig else o.netzrahmen_w)
    if (e.sonderfunktion or (_auftrag_gueltig(e.auftrag, e.jetzt_s)
                             and e.auftrag.modus not in AUFTRAGSMODI)):
        soll = Stellgroesse(ladegrenze_w=laden, entladegrenze_w=entlade_max, grenzen_frei=False)
        return _abschluss(e, z, replace(neu, optimierung=None), soll, _unbekannt("NICHT_ABGEDECKT"),
                           "NICHT_ABGEDECKT", "Eine Sonderfunktion wird von diesem Kern noch nicht abgedeckt.",
                           abgedeckt=False, rahmen=rahmen)

    haus = _hausbasis(e)
    # Bilanz und Diagnose behalten das Vorzeichen; Angebot und PV-Anteile nur aus der Hauslast für Rechte.
    haus_recht = hauslast_fuer_rechte_w(haus)
    pv = e.pv.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W)
    rate = 0.0
    modus = "FREI"
    code = "FREI"
    korridorrest = _korridorrest(e, soc, kurve_ok, aktiv, pv, haus)
    # Steigung der Korridor-Untergrenze: Anspruch im Korridorrest, unabhängig vom Ladestand (kein zusätzlicher Abzug).
    bodenrate = (min(laden, max(0.0, (e.kurve.ziel_pct - e.kurve.boden_pct) / 100.0 * e.kurve.kapazitaet_wh
                                * SEKUNDEN_PRO_STUNDE / (e.kurve.zielzeit_s - e.jetzt_s))) if korridorrest else 0.0)
    if kurve_ok:
        k = e.kurve
        rate = (0.0 if soc >= k.deckel_pct else
                min(laden, _kurvenrate(k, k.ziel_pct, soc, e.jetzt_s)))
        # Unter dem Korridor frei aufholen, ab dem Boden verzögert laden; im Korridorrest frei bis zum Deckel.
        modus = "FREI" if soc < k.boden_pct or korridorrest else "KURVE"
        if not faellig:
            rate, modus = o.rate_w, o.kandidat
        code = "KURVE" if modus == "KURVE" else "KORRIDORREST" if korridorrest else "KURVE_AUFHOLEN"
        vorher = z.soll.modus if z.soll else None
        if vorher in ("FREI", "KURVE") and modus != vorher:
            zeit = z.kandidat_s + dt if z.kandidat == modus and dt else 0.0
            energie = (z.kandidat_wh if z.kandidat == modus and dt else 0.0)
            angebot = (max(0.0, pv - haus_recht) if faellig and pv is not None and haus is not None
                       else ((o.budget.pv_w.wert_w or 0.0) + (o.budget.akkuanspruch_w or 0.0)
                             if (o.budget.pv_w.wert_w or 0.0) > 0 else 0.0)
                       if not faellig else 0.0)
            energie += abs(min(laden, angebot) - min(rate, angebot)) * dt / SEKUNDEN_PRO_STUNDE
            neu = replace(neu, kandidat=modus, kandidat_s=zeit, kandidat_wh=energie)
            if zeit < MODUS_ZEIT_S or energie < MODUS_ENERGIE_WH:
                modus, code = vorher, "KORRIDOR_HYSTERESE"
    kandidat = ("FREI" if soc < e.kurve.boden_pct or korridorrest else "KURVE") if kurve_ok and faellig else (
        o.kandidat if not faellig else "FREI")
    ladeseite = modus
    entlade_soll = lade_soll = None
    if _auftrag_gueltig(a, e.jetzt_s):
        if a.modus == "HALTEN":
            modus, code = "HALTEN", "PLAN_HALTEN"
        elif a.modus == "LADESP":
            modus, rate, code = "KURVE", 0.0, "NUTZER_LADESP"
        elif a.modus == "LADEBLOCK" and not (aktiv or reserve is not None and soc <= reserve):
            # Planauftrag mit gleicher Wirkung wie die Ladesperre, aber Optimierung statt Nutzerwunsch.
            # Unter der Notstromreserve weicht er: Laden bleibt dort frei.
            modus, rate, code = "KURVE", 0.0, "PLAN_LADEBLOCK"
        elif a.modus == "VORAB" and vorab and not (aktiv or nur_geraet and soc <= reserve):
            if neu.vorab_latch is not None:
                code = "ZIEL_ERREICHT"
            elif not kurve_ok or soc >= e.kurve.boden_pct:
                rate = a.rate_w if faellig else o.rate_w
                code = "PLAN_VORAB"
                if a.netzrueckfall is not None:
                    netz_soll, neu = _vorab_netz(a, e, z, neu, entlade_max, akku)
                    if netz_soll is not None:
                        modus, code, entlade_soll = "ENTLADEN", "PLAN_VORAB_NETZ", netz_soll
            else:
                code = "KURVE_AUFHOLEN"
        elif (a.modus == "NETZLADEN" and _zahl(a.rate_w) and a.rate_w > 0
              and _zahl(a.ziel_pct) and 0 <= a.ziel_pct <= 100):
            stillstand, neu = _hand_stillstand(a, e, z, neu, soc)
            if stillstand:
                code = "HAND_STILLSTAND"     # Abschluss wie im Produkt: normale Regelung, kein Halten.
            elif soc < a.ziel_pct and rahmen is not None and rahmen > 0:
                modus, code = "NETZLADEN", "PLAN_NETZLADEN"
            elif soc >= a.ziel_pct:
                # Ziel bis zum Auftragsende erhalten: derselbe HALTEN-Modus,
                # kein Ziel-Latch, kein neuer Timer und keine Ladesperre.
                modus, code = "HALTEN", "ZIEL_ERREICHT"
            else:
                modus, code = "HALTEN", "NETZRAHMEN_UNBEKANNT" if rahmen is None else "NETZRAHMEN_NULL"
        elif a.modus == "ENTLADEN" and a.energiebezug == "akku" and _zahl(a.ziel_pct) and 0 <= a.ziel_pct <= 100:
            # Der Boden liegt nie unter der Notstromreserve; der Rahmen ist bereits reservebegrenzt (Schranke 2).
            boden = max(a.ziel_pct, reserve if _zahl(reserve) else 0.0)
            entlade_soll = _entladeleistung(a, e, z, entlade_max, akku)
            rest = None
            if _zahl(a.rest_wh):
                rest, neu = _entladekonto(a, e, z, neu, akku)
            druck = e.einspeise_ladebedarf.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W)
            p = a.platz
            lief_platz = (p is not None and z.soll is not None and z.soll.modus == "ENTLADEN"
                          and z.entlade_konto == a.konto)
            if p is not None:
                # Boden wie im Produktregler: Reserve, Kurvenboden, Ausführungsziel und harter Boden.
                boden = max([boden] + [w for w in (p.kurven_boden_pct, p.ausfuehrungsziel_pct) if _zahl(w)])
                entlade_soll = _platz_leistung(a, e, z, soc, boden, entlade_max) if akku is not None else None
                kuehl = (not lief_platz and _zahl(z.platz_zuletzt_s) and e.zeitbasis == z.zeitbasis
                         and 0 <= e.monoton_s - z.platz_zuletzt_s < p.kuehl_s)
                plateau = (_zahl(p.zielkurve_pct) and p.zielkurve_pct >= p.endziel_pct - p.plateau_pct
                           and soc >= p.zielkurve_pct - p.plateau_pct)
            if p is not None and not _zahl(p.kurven_boden_pct):
                code = "PLATZ_OHNE_KURVE"
            elif p is not None and soc - boden < (p.halte_pct if lief_platz else p.ein_pct):
                code = "ENTLADEZIEL_ERREICHT"
            elif p is not None and kuehl:
                code = "PLATZ_KUEHLZEIT"
            elif p is not None and p.druck_wh < p.min_druck_wh:
                code = "PLATZ_OHNE_DRUCK"
            elif p is not None and plateau:
                code = "PLATZ_PLATEAU"
            elif soc <= boden + ENTLADE_ABSTAND_PP:
                code = "ENTLADEZIEL_ERREICHT"
            elif rest is not None and rest <= 0:
                code = "ENTLADEN_REST_ERBRACHT"
            elif a.druckveto and (druck is None or druck > 0):
                # Abregeldruck (oder unbekannter Druck) hat Vorrang: Platz entsteht dann durch Laden, nicht Entladen.
                code = "ENTLADEN_DRUCKVETO"
            elif entlade_soll is None or entlade_soll < ENTLADE_MINDEST_W:
                code = "ENTLADEN_OHNE_RAHMEN"
            else:
                modus, code = "ENTLADEN", "PLAN_ENTLADEN"
                if p is not None:
                    neu = replace(neu, platz_zuletzt_s=e.monoton_s)
        elif (a.modus == "PVLADEN" and a.energiebezug == "akku" and a.pv_laderecht is not None and _zahl(a.ziel_pct)
              and 0 <= a.ziel_pct <= 100):
            # PV speichern: Bis zum Ziel öffnet der Auftrag die Ladegrenze im Automodus (kein fester Ladebefehl).
            # Ohne Auftragswirkung (Ziel erreicht, DC-only ohne gültigen DC-Wert) bleibt die normale Regelung.
            if soc >= a.ziel_pct - a.pv_laderecht.hysterese_pct:
                code = "PV_LADEZIEL_ERREICHT"
            elif a.pv_laderecht.nur_dc and not _zahl(a.pv_laderecht.dc_angebot_w):
                code = "PV_LADEN_OHNE_ANGEBOT"
            else:
                code = "PLAN_PV_LADEN"

    # Halten und Begrenzen nutzen dieselbe Vorrangregel. Handaufträge und aktives Laden gehen vor.
    # Beim Pufferhalten bleibt die Ladeseite erhalten, und das Budget sagt keinen Akkuanteil zu.
    pv_speichern = code == "PLAN_PV_LADEN"
    ladesperre = code in ("NUTZER_LADESP", "PLAN_LADEBLOCK", "PLAN_VORAB", "PLAN_ENTLADEN", "PLAN_VORAB_NETZ")
    kurvenladung = modus == "KURVE"
    hand = a is not None and a.quelle == "manual" and _auftrag_gueltig(a, e.jetzt_s)
    spitze = e.spitze
    spitzenrahmen = spitze is not None and not hand and modus not in ("NETZLADEN", "LADEN")
    if spitzenrahmen and spitze.klasse == "reserve_hold":
        modus, code = "HALTEN", "LASTSPITZE_PUFFER"
    bedarf = e.einspeise_ladebedarf.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W)
    kurvenkappe = min(laden, max(rate, bedarf or 0.0)) if faellig else min(laden, o.kurvenkappe_w)
    gridrate = (min(a.rate_w, laden) if _auftrag_gueltig(a, e.jetzt_s)
                and a.modus == "NETZLADEN" and _zahl(a.rate_w) and a.rate_w > 0 else None)
    if not faellig:
        gridrate = min(laden, o.grid_w) if o.grid_w is not None else None
    if endliche_rate is not None:
        gridrate = min(laden, endliche_rate)
    grid = min(gridrate, rahmen) if modus == "NETZLADEN" and gridrate is not None else None
    # Die endgültige Rate trägt die technische Mindestleistung und das
    # vorhandene Schreibtotband; Gedächtnis ist allein der letzte Sollsatz.
    if (grid is not None and grid < (300.0 if z.soll and z.soll.modus == "NETZLADEN"
                                    else 300.0 + SCHREIBTOTBAND_W)):
        modus, grid, code = "HALTEN", None, "NETZLADEN_MINDESTLEISTUNG"
    ladegrenze = (kurvenkappe
                 if modus == "KURVE" or modus == "HALTEN" and ladeseite == "KURVE" else laden)
    if kurve_ok and soc >= e.kurve.deckel_pct:
        ladegrenze = min(ladegrenze, bedarf or 0.0)
    # Meldet der Plan, dass die PV nicht reicht, lädt der Akku, was die Sonne bringt: Gerätegrenze statt Kurvenkappe
    # und Kurvendeckel, wie der bisherige Regler; der Anspruch am PV-Budget bleibt die Kurvenrate. Drei Planmeldungen:
    # - Tagesziel unerreichbar („unreachable_auto“) in der Kurvenladung; mit „Speicherladung auf E3DC-DC begrenzen“
    #   gilt dort die Ladekurve, deshalb nur ohne DC-Kappe.
    # - Ende der Ladekurve vorbei: Das Tagesziel ist ein Mindeststand, die Restsonne lädt darüber hinaus. Vor einem noch
    #   kommenden Fenster mit negativem Börsenpreis bleibt der Platz frei. Auch in „FREI“: Kommt der Akku von unten an
    #   den Deckel, wechselt der Modus erst nach der Hysterese.
    # - Markthalten rund ums Netzladen („PV lädt weiter“): Laden aus dem Netz heißt, die PV reicht laut Plan nicht;
    #   die DC-Kappe begrenzt danach wie jede Ladegrenze.
    # Aufträge (auch das gewollte Netzladen einer Wallbox), DV-Reservierung, Ladesperre und DC-Kappe danach bleiben
    # vorrangig. Die DV-Formung wirkt nur auf die Kurvenladung, also nie auf das Markthalten.
    ziel_offen = (modus == "KURVE" and kurve_ok and e.kurve.zielstatus == "unreachable_auto"
                  and e.quellen_ladekappe is None)
    kurve_beendet = (modus in ("FREI", "KURVE") and kurve_ok and e.kurve.zielstatus == KURVE_BEENDET
                     and not e.kurve.platz_halten)
    markt_offen = code == "PLAN_HALTEN" and a.pv_laedt_weiter
    if ziel_offen or kurve_beendet or markt_offen:
        ladegrenze = laden
    formung = e.kurvenformung
    if formung is not None and kurvenladung:
        # Nur die normale Kurvenladung wird geformt; Aufträge und Nullgrenzen danach bleiben vorrangig.
        if _zahl(formung.preis_w):
            ladegrenze = max(ladegrenze, min(laden, max(0.0, formung.preis_w)))
        if _zahl(formung.reservierung_w):
            netz_jetzt = e.netz.zahl(e.jetzt_s, -LEISTUNG_MAX_W, LEISTUNG_MAX_W)
            ladegrenze = (0.0 if netz_jetzt is None or netz_jetzt > formung.importwaechter_w
                          else min(ladegrenze, max(0.0, formung.reservierung_w)))
    if pv_speichern:
        # PV speichern öffnet die Ladegrenze bis zur Rate des Auftrags, bei harter Exportgrenze bis zur Gerätegrenze,
        # mit DC-only höchstens bis zum E3DC-DC-Überschuss. Die normale Ladegrenze senkt der Auftrag nie.
        recht = a.pv_laderecht
        pv_rate = min(laden, a.rate_w) if _zahl(a.rate_w) and a.rate_w > 0 else laden
        offen = laden if recht.export_hart else pv_rate
        if recht.nur_dc:
            offen = min(offen, max(0.0, recht.dc_angebot_w))
        ladegrenze = max(ladegrenze, offen)
    if ladesperre:
        ladegrenze = 0.0
    # Einspeisedruck öffnet nur innerhalb des erlaubten Quellenrahmens; nur
    # tatsächliches Netzladen ist kein PV-Ladepfad und bleibt davon frei.
    if e.quellen_ladekappe is not None and modus != "NETZLADEN":
        quellenkappe = e.quellen_ladekappe.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W)
        ladegrenze = min(ladegrenze, quellenkappe if quellenkappe is not None else 0.0)
        if pv_speichern:
            pv_rate = min(pv_rate, quellenkappe if quellenkappe is not None else 0.0)
    if (code == "PLAN_HALTEN" and a.quelle.startswith(WALLBOX_QUELLENPRAEFIX) and kurve_ok
            and spitze is None):
        # Gewolltes Netzladen einer Wallbox ändert die Akkuregelung nicht: Der Kurvenbedarf lädt aus der PV weiter.
        lade_soll = _netzbox_ladewert(e, z, faellig, ladegrenze, rahmen)
        if lade_soll is not None:
            modus, code = "LADEN", "NETZBOX_KURVENLADEN"
    if modus == "LADEN":
        # Fester Ladewert bei gewolltem Netzladen einer Wallbox: Der Wert ist die Ladeleistung (SET_POWER CHRG).
        ladegrenze = lade_soll
    # Genau ein Anspruch; niemals Akku-Istleistung oder Wallboxlast als Rate.
    # Hebt die Komfort-Untergrenze die Kurve an, geht der Akku den Verbrauchern nur bis zur Tageskurve vor; was sie nicht
    # nehmen, lädt er bei offener Ladegrenze weiter bis zur Komfort-Untergrenze.
    kurvenrate = (min(rate, _kurvenrate(e.kurve, e.kurve.anspruch_ziel_pct, soc, e.jetzt_s))
                  if kurve_ok and _zahl(e.kurve.anspruch_ziel_pct) else rate)
    anspruch = (grid if modus == "NETZLADEN" else lade_soll if modus == "LADEN" else kurvenrate if kurve_ok else 0.0)
    if korridorrest and modus in ("FREI", "KURVE"):
        anspruch = bodenrate
    if aktiv and modus in ("FREI", "KURVE", "HALTEN"):
        # Die normale Ladeseite kann den PV-Überschuss bis zur Ladegrenze aufnehmen.
        anspruch = ladegrenze
    if pv_speichern:
        # Der Speicher geht mit der Rate des Auftrags den Verbrauchern vor (ein Anspruch, kein Abzug je Verbraucher).
        # Der Anspruch folgt nicht dem DC-Überschuss: Der sinkt mit jedem Watt eines Verbrauchers, und das Budget
        # gäbe dem Verbraucher dieses Watt zurück.
        anspruch = max(anspruch, pv_rate)
    if ladesperre:
        anspruch = 0.0
    nativ = e.native_anlage.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W) if e.native_anlage is not None else None
    # Native Punkte belegen ihren Anteil im Zuteiler. Ohne einen nativen
    # Verbraucher bleibt die separate Anlagenlast fest gebucht; aus ihr
    # wird nie durch Subtraktion eine weitere Box hergeleitet.
    native_fest = nativ if nativ is not None and not any(v.art == "wallbox_nativ" for v in e.verbraucher) else 0.0
    pv_frei = (None if e.native_anlage is not None and nativ is None else
        pv - haus_recht - anspruch - native_fest
        if pv is not None and haus is not None else None)
    pv_anteil = (Anteil(None, False, "PV_ODER_HAUS_UNGUELTIG") if pv_frei is None else
        Anteil(max(0.0, pv_frei), True, "PV_NACH_HAUS_UND_ANSPRUCH"))
    hausbedarf = (max(0.0, haus - pv) + HAUS_AUFSCHLAG_W if haus is not None and pv is not None else None)
    # Ein Aufruf: Der Produktvertrag liefert Band und PV-Rahmen.
    boxen = [v for v in e.verbraucher if v.art.startswith("wallbox_")]
    boxwerte = [v.leistung.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W) for v in boxen]
    box_w = sum(w for w in boxwerte if w is not None)
    boeden = [(_vorab_boden(reserve, a.ziel_pct)
        if code == "PLAN_VORAB" and v.vorab_angemeldet else v.boden_pct) for v in boxen]
    boeden = [b for b in boeden if _zahl(b)]
    h = e.haltezone
    # Im Fenster PV speichern ruht die Haltezone: Der Speicher geht der Box vor.
    zone = wbminsoc_hold_zone_contract(eligible=h.eligible and not aktiv and not nur_geraet and not pv_speichern
        and modus not in ("HALTEN", "NETZLADEN", "ENTLADEN", "LADEN") and haus is not None and pv is not None
        and not any(v.gesperrt for v in boxen), mode=h.mode, soc=soc,
        floor_soc=(None if code == "PLAN_VORAB" and reserve is None else
            max(boeden) if boeden else None),
        soc_hysteresis_pct=h.hysterese_pct, restart_above_pct=h.neustart_pct,
        wallbox_w=box_w, wallbox_measurement_valid=bool(boxwerte and None not in boxwerte),
        residual_w=(pv - haus - native_fest - sum(v.leistung.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W) or 0
            for v in e.verbraucher if v.laeuft and not waerme_hauslast(v))
            if pv is not None and haus is not None else 0),
        previous=z.haltezone, now_s=e.jetzt_s)
    neu = replace(neu, haltezone={key: zone[key] for key in ("band_inside", "ts")})
    # Am Reserveboden zählt nur der aktuelle Überschuss hinter Haus und Ladeanspruch.
    pv_gehalten = not (faellig or aktiv or zone["active"]) and pv is not None and haus is not None
    if zone["active"]:
        # Produktregel: Im Band keine vorrangige Kurvenladung.
        anspruch = 0.0
        pv_anteil = (Anteil(None, False, "EMS_ANLAGENMESSUNG_UNBEKANNT")
            if e.native_anlage is not None and nativ is None else
            Anteil(max(0.0, pv - haus_recht - native_fest), True, "PV_HALTEZONE"))
    elif pv_gehalten:
        # Ladeanspruch, Grund und Hausbasis bleiben bis zum nächsten Optimierungstakt.
        # Nur der abgelaufene Messbeleg kann keine alte Leistungsgutschrift tragen. Fehlte die Messung im Takt selbst,
        # gibt es nichts zu halten: Das Budget gilt wieder, sobald sie da ist.
        box_unbekannt = any(v.leistung.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W) is None
                            for v in boxen)
        if not pv_anteil.gueltig or box_unbekannt or not o.budget.pv_w.gueltig:
            pv_gehalten = False
        else:
            pv_anteil = o.budget.pv_w
            anspruch = o.budget.akkuanspruch_w
            if pv_anteil.gueltig:
                # Der Anteil folgt in beide Richtungen dem aktuellen Überschuss hinter Haus, gehaltenem Ladeanspruch
                # und fester Anlagenlast (die Box folgt der Wolke und dem Wolkenende). Grund, Gültigkeit und gehaltene
                # Hausbasis bleiben.
                pv_anteil = replace(pv_anteil, wert_w=max(0.0, pv - haus_recht - anspruch - native_fest))
    anteile = tuple(_vorab_anteil(v, e, soc, reserve, aktiv or nur_geraet,
        modus, kurve_ok, entlade_max, hausbedarf, zone, code == "PLAN_VORAB", rate,
        neu.vorab_latch if code == "ZIEL_ERREICHT" and a is not None and a.modus == "VORAB" else None)
        for v in e.verbraucher)
    if pv_speichern:
        # Im Fenster PV speichern gibt keine Akkufreigabe Akkustrom: Der Speicher speichert und entlädt nicht in einen
        # Verbraucher. Hauslast (Wärmepumpe ohne eigenen Vertrag) und der Mindesthalt einer Box bleiben wie sonst.
        anteile = tuple(replace(x, battery_w=Anteil(0.0, True, "AKKU_NICHT_FREIGEGEBEN:auftrag"))
            if x.battery_w.grund == "AKKU_FREIGEGEBEN" else x for x in anteile)
    gruppen = {}
    for anteil in anteile:
        art = "wallbox" if anteil.verbraucher.art.startswith("wallbox_") else anteil.verbraucher.art
        gruppen[art] = gruppen.get(art, 0.0) + max(0.0, anteil.battery_w.wert_w or 0.0)
    batterie = Anteil(min(max(0.0, entlade_max - (hausbedarf or 0.0)),
        max(gruppen.values(), default=0.0)), True, "INDIVIDUELLE_AKKUVERTRAEGE")
    # Ein aktueller Deckel: Erlaubte externe Last bleibt im Hausmesspunkt.
    # Nur gemessene, nicht getragene Anteile verlassen ihn genau einmal.
    # Nur solange offene Last bleibt (mehr als das Schreibtotband), bindet der
    # Deckel die Akkuleistung; nur dann wartet die gemessene Restlast nach einer
    # eigenen Änderung die Messfrist ab (kein Pendeln). Rechte gelten immer
    # ungeglättet; nach einem Wechsel der Zuordnung gilt der Messwert, und die Frist beginnt.
    haus_roh = e.haus.zahl(e.jetzt_s, HAUS_MIN_W, LEISTUNG_MAX_W)
    deckel = None
    gemessen = haus_roh is not None and pv is not None
    # Eine Einteilung je gemessenem Verbraucher, auch ohne gültigen Haus- oder
    # PV-Wert: getragen (siehe ``_getragen_w``) und offen (Rest).
    restlast, rechte, offen = (haus_roh - pv if gemessen else 0.0), 0.0, 0.0
    for anteil in anteile:
        v = anteil.verbraucher
        if not _ladebelegt(v, e.jetzt_s) or _als_hauslast(anteil):
            continue
        w = v.watt(e.jetzt_s)
        getragen = _getragen_w(anteil, w)
        rechte += getragen
        offen += w - getragen
        if v.im_haus:
            restlast -= w
    # Dasselbe 100-W-Maß wie das Schreibtotband, damit Messrauschen um das
    # Akkurecht den Entladedeckel nicht zwischen zwei Rahmen kippt; Schutzgrenzen wirken unverändert sofort.
    offen_last = offen > SCHREIBTOTBAND_W
    if gemessen:
        # Hauslast-Verbraucher bleiben im Hausmesspunkt; ihre Belegung gehört nicht zur Zuordnung.
        zuordnung = tuple((a.verbraucher.art, _ladebelegt(a.verbraucher, e.jetzt_s) and not _als_hauslast(a),
                           a.battery_w.grund) for a in anteile)
        if offen_last:
            restlast = _restlast_nachfuehren(restlast, e, z, zuordnung)
        neu = replace(neu, restlast_w=restlast, restlast_zuordnung=zuordnung)
        if zuordnung != z.restlast_zuordnung:
            neu = replace(neu, messfrist_s=e.monoton_s)
        # PV-Überschuss deckt zuerst die offenen Anteile; der Akku trägt höchstens den Rest bis zu den Rechten.
        # Überschuss ist höchstens die PV: Eine Hausbasis unter 0 (der Boxzähler meldet eine Absenkung nach dem
        # Hausmesspunkt) bleibt mit den Rechten verrechnet; so hebt sich der Zählerversatz auf, die Box zählt einmal.
        deckel = max(0.0, min(rechte + max(restlast, min(0.0, restlast + pv)), restlast + rechte + offen))
    entladedeckel = min(entladen, deckel) if deckel is not None else None
    entladegrenze = min(entlade_max, entladedeckel) if entladedeckel is not None else 0.0
    # Ohne offene Last bleibt der reservebegrenzte Rahmen, auch ohne gültigen Haus- oder PV-Wert.
    # Ohne frische Messung (Wallbox nach der Messfrist, Wärmepumpe nach der Überbrückung) gilt
    # „Haus inkl. Verbraucher“.
    if not offen_last:
        entladegrenze = entlade_max
    if modus == "HALTEN":
        entladegrenze = 0.0
    elif modus == "ENTLADEN":
        entladegrenze = entlade_soll
    elif modus == "LADEN":
        entladegrenze = 0.0
    normalbetrieb = modus in ("FREI", "KURVE") and not (a is not None and _auftrag_gueltig(a, e.jetzt_s))
    # Bestätigte geplante Last in der normalen Regelung: Halten sperrt die Entladung, die Preisstütze begrenzt
    # sie (mindestens 300 W). Die Lastspitzenkappe kann den Rahmen weiter verkleinern.
    last_kappe = bool(e.last is not None and normalbetrieb)
    if last_kappe:
        entladegrenze = 0.0 if e.last.klasse == "halten" else min(entladegrenze, max(ENTLADE_MINDEST_W, e.last.kappe_w))
    spitzen_kappe = spitzenrahmen and spitze.klasse == "active_cap" and entladegrenze > 0
    if spitzen_kappe:
        entladegrenze = min(entladegrenze, max(0.0, spitze.ziel_w))
        # Als AUTO-Grenze deckt die Kappe nur lokalen Bedarf, auch bei einem aktiven Exportauftrag.
        if modus == "ENTLADEN":
            modus, code = "FREI", "LASTSPITZE_KAPPE"

    # Ein alleiniger belegter Geräteboden hat keine zweite eigene Nullgrenze.
    # Andere Vorgaben (HALTEN, Kurve, Ladesperre) bleiben unabhängig wirksam.
    if (nur_geraet and modus == "FREI" and not kurve_ok and not reserve_vorgabe and not spitzen_kappe
            and not last_kappe
            and not any(v.netzgedeckt and _ladebelegt(v, e.jetzt_s)
                for v in e.verbraucher)):
        soll = Stellgroesse()
    else:
        soll = Stellgroesse(modus, ladegrenze, entladegrenze, False, grid)
    # S5: ein Totband je Grenze, gegen den letzten ausgegebenen Sollsatz (Entladegrenze 200 W, sonst 100 W).
    # Harte Kappen und Nullgrenzen wirken sofort; kein Transport-/Besitzergedächtnis.
    if z.soll and soll.modus == z.soll.modus and not z.soll.grenzen_frei:
        werte = {}
        entlade_band = SCHREIBTOTBAND_W if soll.modus == "ENTLADEN" else ENTLADE_TOTBAND_W
        for feld, maximum, band in (("ladegrenze_w", laden, SCHREIBTOTBAND_W),
                                    ("entladegrenze_w", entlade_max, entlade_band)):
            alt, wert = getattr(z.soll, feld), getattr(soll, feld)
            if (alt is not None and wert is not None and 0 < wert and alt <= maximum
                    and abs(wert - alt) < band
                    and not (spitzen_kappe and feld == "entladegrenze_w" and alt > wert)):
                werte[feld] = alt
        soll = replace(soll, **werte)
        if (grid is not None and z.soll.grid_soll_w is not None
                and z.soll.grid_soll_w <= min(laden, rahmen, endliche_rate if endliche_rate is not None else laden)
                and abs(grid - z.soll.grid_soll_w) < SCHREIBTOTBAND_W):
            soll = replace(soll, grid_soll_w=z.soll.grid_soll_w)
    if soll.modus == "ENTLADEN":
        # Derselbe Sollsatz nach dem Totband ist die DISCH-Leistung (ein Wert, keine zweite Rechnung).
        soll = replace(soll, entlade_soll_w=soll.entladegrenze_w)
    elif soll.modus == "LADEN":
        soll = replace(soll, lade_soll_w=soll.ladegrenze_w)
    if a is not None and a.rest_wh is not None and grid is not None:
        soll = replace(soll, grid_rest_wh=a.rest_wh, grid_gueltig_bis_s=a.ende_s,
                       grid_dauer_s=e.ausgabe_dauer_s)
        neu = replace(neu, netzauftrag_rate_w=soll.grid_soll_w)
    # Unterschiedliche Namen bei identischer Hardwarewirkung sind kein Wechsel.
    if (z.soll and {soll.modus, z.soll.modus} == {"FREI", "KURVE"}
            and soll.ladegrenze_w == z.soll.ladegrenze_w
            and soll.entladegrenze_w == z.soll.entladegrenze_w):
        soll = replace(soll, modus=z.soll.modus)
    rahmen_w = pv_anteil.wert_w + batterie.wert_w if pv_anteil.gueltig else None
    basis_unbekannt = any(v.art == "wallbox_extern" and
        v.leistung.zahl(e.jetzt_s, 0, LEISTUNG_MAX_W) is None for v in e.verbraucher)
    budget = Budget(pv_anteil, batterie,
        None if basis_unbekannt else o.budget.house_base_w if pv_gehalten else haus,
        anspruch, rahmen_w, anteile, zone,
        house_base_quelle="Haus inkl. Verbraucher" if basis_unbekannt else
            ("gehaltene_optimierung:" if pv_gehalten else "aktuelle_verbraucherbereinigung:") + e.haus.quelle)
    if vorab and not aktiv:
        # Auch im Netzrückfall bleiben die Geräte freigegeben: Nimmt eines an, endet er (``_vorab_netz``). Einen
        # Akkuanteil bekommen sie dort nicht; ihr Verbrauch steckt in der einen Entladeleistung.
        budget = replace(budget, vorab_rate_w=rate if code in ("PLAN_VORAB", "PLAN_VORAB_NETZ") else None,
            vorab_boden_pct=_vorab_boden(reserve, a.ziel_pct))
    if faellig:
        neu = replace(neu, optimierung=Optimierung(e.monoton_s, vorgabe, budget, rate,
            kandidat, kurvenkappe, gridrate, rahmen))
    if deckel is None:
        code = "HAUS_UNGUELTIG:" + e.haus.grund if haus_roh is None else "PV_UNGUELTIG:" + e.pv.grund
        budget = replace(budget, battery_w=Anteil(None, False, code))
    # Die Öffnung bei unerreichbarem Tagesziel oder nach dem Kurvenende steht im Satz (Log und Anzeige); Code und
    # Etikett bleiben „KURVE“.
    zusatz = ("" if soll.modus != "KURVE" else
              " Tagesziel laut Plan nicht erreichbar: Ladegrenze offen bis zur Gerätegrenze." if ziel_offen else
              " Ende der Ladekurve: Die Kurve begrenzt das Laden nicht mehr." if kurve_beendet else "")
    return _abschluss(e, z, neu, soll, budget, code,
                       f"{soll.modus}: Grund {code}.{zusatz}",
                       rahmen=rahmen)
