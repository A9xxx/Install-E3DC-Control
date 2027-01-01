"""Quellenbuchung und hypothetische Verbraucherprojektion, ausschließlich im Speicher."""
import json
import math
try:
    from Installer import consumer_priority as cp, control_time, heatpump_pv_contract as wpv
    from Installer.storage_dispatch_contract import revision_hash
    from Installer.Storage.kern import HEIZSTAB_FRIST_S, LEISTUNG_MAX_W, waerme_hauslast, _kurve_gueltig
    from Installer.Wallbox.decision import arbitrate_grants, curve_floor_support_wh_limit
except ModuleNotFoundError:
    import consumer_priority as cp
    import control_time
    import heatpump_pv_contract as wpv
    from storage_dispatch_contract import revision_hash
    from Storage.kern import HEIZSTAB_FRIST_S, LEISTUNG_MAX_W, waerme_hauslast, _kurve_gueltig
    from Wallbox.decision import arbitrate_grants, curve_floor_support_wh_limit

# Heizstab ohne Sonne: Der Befehl folgt dem Sonnenanteil, eine Wolke trägt der Akku aus einem Wh-Konto, das die Sonne
# zurückzahlt, bevor der Heizstab wieder startet. Totband wie das Änderungstotband des Heizstab-Dienstes,
# Schrittgrenze wie beim Wolkenkontingent der Wallbox. Gilt für den alten Regler und den Speicherkern gleich.
HEIZSTAB_TOTBAND_W = 100
HEIZSTAB_SCHRITT_MAX_S = 30.0


def _endlich(wert):
    return type(wert) in (int, float) and math.isfinite(wert)


def heizstab_puffer_wh(cfg):
    """Wolkenpuffer eines laufenden Heizstabs: dieselbe Größe wie das Wolkenkontingent der Wallbox an der
    Korridor-Untergrenze (0,5 % der Speicherkapazität, mindestens 50 Wh); kein eigener Schalter."""
    return float(curve_floor_support_wh_limit(None, (cfg or {}).get("speichergroesse")))


def heizstab_min_soc(cfg):
    """Ladestand, unter dem der Heizstab keinen Wolkenpuffer aus dem Akku bekommt (``hs_min_soc``, Standard 20 %)."""
    try:
        wert = float((cfg or {}).get("hs_min_soc", 20))
    except (TypeError, ValueError):
        return 20.0
    return max(0.0, wert) if math.isfinite(wert) else 20.0


def heizstab_relais(cfg):
    """Ein Shelly-Relais schaltet nur ein oder aus; ein Modbus-Heizstab (etwa ELWA) folgt einem Sollwert. Der
    Speicherkern bekommt die Ausgangsart ohne die Geräteadresse (``heizstab_relais``)."""
    cfg = cfg or {}
    return cfg.get("heizstab_relais") is True or str(cfg.get("shelly_heiz_ip", "")).strip() not in ("", "0.0.0.0")


def heizstab_startschwelle_w(cfg):
    """Startschwelle eines stehenden Heizstabs, dieselbe wie im Heizstab-Dienst: Ein Relais braucht seine Nennleistung
    (``shelly_heiz_w``, Standard 1500 W), ein stufenloser Heizstab den Mindestüberschuss (``hs_min_surplus_w``,
    Standard 500 W). Die Untergrenze des Verbrauchervertrags (500 W) bleibt im Zuteiler; ein laufender Heizstab hält
    seine Istleistung."""
    cfg = cfg or {}
    schluessel, std = ("shelly_heiz_w", 1500.0) if heizstab_relais(cfg) else ("hs_min_surplus_w", 500.0)
    return int(math.ceil(max(0.0, _zahl_oder(cfg.get(schluessel), std))))


def heizstab_vollgas(live, jetzt_s):
    ts = live.get("Heater_Evidence_TS")
    return (_endlich(ts) and 0 <= jetzt_s - ts <= HEIZSTAB_FRIST_S
            and live.get("hs_manual_override") == "full")


def heizstab_puffer(ist_w, sonne_w, *, puffer_wh, vorher=None, jetzt_s=0.0, soc=None, min_soc=None,
                    reserve=False, relais=False, vollgas=False, an=False, nachlauf=False):
    """Befehlskappe des Heizstabs (None heißt frei) und Zustand für den nächsten Takt; gebucht bleibt seine
    Istleistung (genau einmal).

    Das Konto ist die Energie, die der Akku dem Heizstab über den Sonnenanteil hinaus geliefert hat. Es übersteht das
    Ausschalten: Liefert die Sonne mehr, als der Heizstab braucht (stehend: den ganzen Sonnenanteil), zahlt sie es
    zurück, bis 0. Nach oben reicht es bis zur doppelten Puffergröße, damit der Nachlauf bis zur nächsten Messung des
    Dienstes mitzählt. Während Vollgas bleibt das bestehende Konto stehen. Ein laufender
    Heizstab bleibt frei, solange der Ladestand gültig und mindestens ``min_soc`` ist und das Konto die Puffergröße
    nicht erreicht hat. Sonst folgt er dem Sonnenanteil: Ein stufenloser Heizstab bekommt den Sonnenanteil, ein Relais
    0, sobald der Sonnenanteil unter seiner Istleistung liegt; dann schaltet der vorhandene Stopp
    des Heizstab-Dienstes aus. Ein stehender Heizstab startet erst wieder, wenn die Sonne das Konto zurückgezahlt hat
    (Kappe 0 bis dahin). Ein eingeschalteter Heizstab ohne Last (``an``, Thermostat offen) bleibt frei, solange die
    Sonne einen Anteil liefert, und bekommt ohne Sonnenanteil die Kappe 0. An der Notstromreserve ist die Kappe 0,
    auch für einen stehenden Heizstab. Unbekannte Sonne zählt als 0, ein unbekannter Ladestand gibt keinen Puffer
    frei. ``nachlauf`` (neue Speicherregelung): Zeigt die Messung den gesenkten Befehl noch nicht, bleibt er stehen;
    sonst zählte die alte Leistung als Sonne, und der Heizstab schaltete wieder ein."""
    alt = vorher if isinstance(vorher, dict) else {}
    jetzt = float(jetzt_s) if _endlich(jetzt_s) else 0.0
    groesse = max(0.0, float(puffer_wh)) if _endlich(puffer_wh) else 0.0
    ist = max(0, int(ist_w)) if _endlich(ist_w) else 0
    sonne = max(0, int(sonne_w)) if _endlich(sonne_w) else 0
    zustand = dict(puffer_wh=groesse, ts=jetzt, ist_w=ist, sonne_w=sonne)
    konto = float(alt["konto_wh"]) if _endlich(alt.get("konto_wh")) else 0.0
    schritt = min(HEIZSTAB_SCHRITT_MAX_S, max(0.0, jetzt - float(alt["ts"]))) if _endlich(alt.get("ts")) else 0.0
    if not vollgas:
        konto = min(2.0 * groesse, max(0.0, konto + (ist - sonne) * schritt / 3600.0))
    if reserve is True:
        # An der Notstromreserve bekommt der Heizstab nichts, auch keinen neuen Start aus der Sonne.
        return dict(kappe_w=0, zustand=dict(zustand, konto_wh=round(konto, 3), kappe_w=0, grund="reserve"))
    if ist <= 0 and an is True:
        kappe = None if sonne > 0 else 0
        return dict(kappe_w=kappe, zustand=dict(zustand, konto_wh=round(konto, 3), kappe_w=kappe,
                                                grund="an" if kappe is None else "an_ohne_sonne"))
    if ist <= 0:
        kappe = None if konto <= 0 else 0
        return dict(kappe_w=kappe, zustand=dict(zustand, konto_wh=round(konto, 3), kappe_w=kappe,
                                                grund="steht" if kappe is None else "rueckzahlung"))
    if (nachlauf is True and not vollgas and alt.get("grund") in ("puffer_leer", "ohne_puffer_ladestand")
            and _endlich(alt.get("kappe_w")) and ist > alt["kappe_w"] + HEIZSTAB_TOTBAND_W):
        kappe = min(sonne, int(alt["kappe_w"]))
        return dict(kappe_w=kappe, zustand=dict(zustand, konto_wh=round(konto, 3), kappe_w=kappe, grund=alt["grund"]))
    soc_ok = _endlich(soc) and _endlich(min_soc) and soc >= min_soc
    if soc_ok and konto < groesse:
        kappe, grund = None, ("puffer" if ist - sonne > HEIZSTAB_TOTBAND_W else "sonne")
    elif sonne >= ist - (0 if relais else HEIZSTAB_TOTBAND_W):
        kappe, grund = (None if relais else sonne), "sonne"
    else:
        kappe, grund = (0 if relais else sonne), ("puffer_leer" if soc_ok else "ohne_puffer_ladestand")
    return dict(kappe_w=kappe, zustand=dict(zustand, konto_wh=round(konto, 3), kappe_w=kappe, grund=grund))


def _art(v):
    return "wallbox" if v.art.startswith("wallbox_") else {
        "waermepumpe": "heatpump", "heizstab": "heater"}.get(v.art)


def _ist_w(v, jetzt):
    """Frische Istleistung eines laufenden Wärmeverbrauchers (Messfrist), sonst None; keine Ersatzzahl."""
    w = v.leistung.zahl(jetzt, 0, LEISTUNG_MAX_W)
    return int(w) if w is not None and w > 0 else None


def _box_ist_w(budget, jetzt, ersatz_w):
    """Gemessene Leistung aller Ladepunkte; ohne frische Messung ihre Buchung (keine Null als Messwert)."""
    werte = [v.leistung.zahl(jetzt, 0, LEISTUNG_MAX_W) for v in _gruppe(budget, "wallbox")]
    return int(ersatz_w) if None in werte else int(sum(werte))


def zuteilen(budget, *, order=None, now_s=0.0, previous_contract=None,
             wp_runon_s=600.0, reservations_w=None, priority_changed_at_s=-999999.0,
             wp_runon_active=None, wartend=(), gehalten=(), heizstab=None):
    """Ein bestehender Zuteiler, zwei Quellen innerhalb seiner Verbrauchsbuchung.

    Ein gesperrter Verbraucher (``wartend``: kein WP-Start während einer Phasenumschaltung) fragt in diesem Zyklus
    nichts an. Der Wärme-Nachlauf nach einem Prioritätswechsel kommt aus der gemeinsamen monotonen Wachuhr
    (wp_runon_active), nicht aus der Wandzeit. Ein gehaltener Verbraucher (Phasenumschaltung) zählt wie ein laufender:
    Seine Reservierung wird vor der Reihenfolge gebucht, höchstens in Höhe der eigenen Anfrage.

    Wärmepumpe: Gebucht ist nur ihre Messung, stehend nichts; den Start entscheidet der Energy Manager. Ihr Befehl ist
    der Rahmen, der nach der Reihenfolge für ihre Anfrage frei wäre: Derselbe Zuteiler rechnet ihn mit der Anfrage
    statt der Messung. Eine ladende Wallbox zählt darin nur dann vorab mit ihrer Mindestleistung, wenn sie in der
    Reihenfolge vor der Wärmepumpe steht; bis zu deren Messung behält sie immer ihren ganzen Anteil.

    Wallbox: Was das angesteckte Auto von seinem Angebot nicht nimmt (``ungenutzt_w``), bucht sie nicht; ein volles
    Auto bucht so 0 W. Ihr Befehl bleibt der Rahmen für die volle Anfrage. Während ihrer Phasenumschaltung gilt die
    Anfrage auch als Buchung.

    Laufende Wärme behält ihre frische Istleistung wie im Produkt; Geräteminima sind Startschwellen. Ohne eigenen
    Akkuvertrag steckt sie im Hausmesspunkt: Der Rahmen wächst um genau diesen Betrag, sie bucht ihn vor allen
    anderen, und für die übrigen bleibt der Rahmen gleich (genau einmal, kein zweiter Abzug). Ohne frische Messung
    bleibt sie ohne Anteil im Haus.

    Heizstab (``heizstab``: Ladestand, ``min_soc``, ``sonnenrest_w`` der aktuellen Probe, Puffergröße, Vorzustand,
    Reserve, Relais): Seine Buchung bleibt die Istleistung. Ein laufender stufenloser Heizstab bekommt als Befehl den
    Sonnenanteil nach dem Ladeanspruch des Akkus (PV-Teil des Speichers plus seine Istleistung), höchstens seine
    Anfrage. Die Kappe folgt dem Sonnenanteil plus Wolkenpuffer, und nach einer Wolke startet er erst, wenn die Sonne
    das Konto zurückgezahlt hat (``heizstab_puffer``). Sonnenanteil der Kappe ist ``sonnenrest_w`` plus die
    Istleistung des Heizstabs, also PV nach dem Haus ohne Heizstab (mit laufender Wärmepumpe) und nach fester
    Anlagenlast, wie beim alten Regler. Mit Pre-Dump-Freigabe für den Heizstab (``vorab``) gibt es keine Kappe.

    Reihenfolge im Lauf: Ein laufender Heizstab weicht dem Gerät vor ihm, soweit es wirklich nimmt. Dessen Angebot
    zählt seine Leistung aus Sonne als frei; sein eigener Sonnenanteil sinkt um die Messung der Wallbox vor ihm. In
    Handstellung „Voll“ (``vollgas``) und mit Pre-Dump-Freigabe (eigener Akkuvertrag) weicht er nicht."""
    previous = previous_contract or {}
    requests = dict.fromkeys(cp.CONSUMERS, 0)
    minimums = dict(cp.CONSUMER_MIN_W)
    enabled = dict.fromkeys(cp.CONSUMERS, False)
    active = dict(enabled)
    caps = dict(requests)
    hauslast = dict(requests)
    laufend = dict(requests)
    pegel = False
    rampe = schwelle = wp_anfrage = ungenutzt = 0
    for anteil in budget.verbraucher:
        v = anteil.verbraucher
        name = _art(v)
        if name is None or name in wartend:
            continue
        if v.anfrage_w is None or v.gesperrt:
            continue
        im_haus = v.laeuft and waerme_hauslast(v)
        ist = _ist_w(v, now_s) if name != "wallbox" and v.laeuft else None
        if name == "heater" and im_haus and ist is None and v.leistung.zahl(now_s, 0, LEISTUNG_MAX_W) == 0:
            # Eingeschaltet ohne Last (Thermostat offen): gebucht ist die Messung, 0 W; der Befehl bleibt als Pegel
            # auf der Startschwelle (kein neues Angebot, kein Aus mangels Buchung). Zieht er, zählt die Messung.
            minimums[name] = max(minimums[name], int(v.mindest_w))
            enabled[name] = pegel = True
            continue
        if im_haus and ist is None:
            continue
        request = max(0, int(v.anfrage_w))
        if im_haus:
            hauslast[name] += ist
            if name == "heater":
                # Laufender Heizstab: gebucht ist nur seine Messung (genau einmal im Haus). Was er darüber hinaus
                # aufnehmen könnte, steht nur im Befehlspegel (stufenlos bis zum Sonnenanteil nach dem Ladeanspruch
                # des Akkus, siehe unten).
                rampe, request, schwelle = request, ist, int(v.mindest_w)
        elif ist is not None:
            laufend[name] += ist
        if name == "heatpump":
            wp_anfrage += max(request, ist or 0)
            request = ist if ist is not None else request if v.laeuft else 0
        elif name == "wallbox" and name not in gehalten:
            ungenutzt += int(v.ungenutzt_w)
        requests[name] += request
        minimums[name] = max(minimums[name], int(v.mindest_w))
        enabled[name] = True
        active[name] = active[name] or v.laeuft
        caps[name] += max(0, int(anteil.battery_w.wert_w or 0))
    for name in gehalten:
        active[name] = active[name] or enabled.get(name, False)
    wb_gesamt = requests["wallbox"]
    if budget.haltezone and budget.haltezone["active"]:
        requests["wallbox"] = min(requests["wallbox"], budget.haltezone["frame_w"])
    wb_anfrage = requests["wallbox"]
    requests["wallbox"] = min(wb_anfrage, max(0, wb_gesamt - ungenutzt))
    if reservations_w:
        # Eine Reservierung bucht einen Teil der eigenen Anfrage, nie mehr (kein zweiter Lastabzug).
        reservations_w = {name: min(max(0, int(w)), requests.get(name, 0)) for name, w in reservations_w.items()}
    gueltig = budget.pv_w.gueltig and budget.rahmen_w is not None
    zuschlag = sum(hauslast.values()) if gueltig else 0
    pv = max(0, int(budget.pv_w.wert_w or 0)) + zuschlag
    total = max(0, int(budget.rahmen_w or 0)) + zuschlag
    pv = min(pv, total)
    vorn = tuple(name for name in ("heatpump", "heater") if zuschlag and hauslast[name] > 0)
    reservations_w = dict(reservations_w or {})
    for name in cp.CONSUMERS:
        # Laufende Wärme mit Vertrag: Startschwelle höchstens bis zur tragbaren Istleistung (PV plus eigenes Akkurecht).
        gebucht = (hauslast[name] if name in vorn else
            min(laufend[name], pv - zuschlag + min(total - pv, caps[name])))
        if gebucht > 0:
            minimums[name] = min(minimums[name], gebucht)
        if name in vorn:
            reservations_w[name] = max(reservations_w.get(name, 0), gebucht)
            active[name] = True
    grenzen = dict(heater=rampe, heatpump=wp_anfrage, wallbox=wb_anfrage)
    # Weichen: Wallbox (außer während ihrer Phasenumschaltung) und laufender Heizstab folgen in Sekunden. Im Rahmen
    # eines Geräts vor ihnen zählen sie deshalb als frei; gebucht bleibt überall die Messung.
    # Ein Heizstab in Handstellung „Voll“ folgt dem Budget nicht und weicht deshalb nicht; ohne diese Angabe ist nichts
    # frei. Mit Pre-Dump-Freigabe hat er einen eigenen Akkuvertrag und steht nicht in ``vorn``.
    hz = heizstab or {}
    folgsam = "heater" in vorn and hz.get("vollgas") is False
    folge = cp.parse_priority_order(order)
    schnell = [name for name, frei in (("wallbox", not reservations_w.get("wallbox")), ("heater", folgsam)) if frei]
    weicht = {name: tuple(n for n in schnell if folge.index(name) < folge.index(n)) for name in ("heatpump", "wallbox")}
    # Frei ist beim Heizstab nur, was die Sonne nach dem Ladeanspruch des Akkus trägt: Was er gerade aus dem Akku
    # (Wolkenpuffer) oder aus dessen Anspruch nimmt, bekommt das Auto oder die Wärmepumpe nicht (ohne gültige Sonne
    # nichts).
    rest, anspruch = hz.get("sonnenrest_w"), max(0.0, float(budget.akkuanspruch_w or 0.0))
    ohne_sonne = (0 if not folgsam else hauslast["heater"] if not _endlich(rest)
                  else int(min(hauslast["heater"], max(0.0, anspruch - rest))))

    def rechnen(wp_w, ruecknehmbar=(), wb_w=requests["wallbox"], abzug=0):
        # Unter der Mindestleistung der Box liegt nur eine Buchung nach der Messung, nie ihr Befehl.
        minima = dict(minimums, wallbox=min(minimums["wallbox"], wb_w)) if wb_w < wb_anfrage else minimums
        return cp.allocate_consumer_budget_contract(total - abzug, dict(requests, heatpump=wp_w, wallbox=wb_w), order,
            enabled=enabled, evidence_valid=gueltig,
            minimums_w=minima, maximums_w={name: max(requests[name], minimums[name], grenzen.get(name, 0))
                                             for name in cp.CONSUMERS},
            active=active, reservations_w=reservations_w or None,
            previous_active=previous.get("active"), priority_changed_at_s=priority_changed_at_s,
            now_s=now_s, wp_runon_s=wp_runon_s, wp_runon_active_override=wp_runon_active, pv_pool_w=pv - abzug,
            battery_pool_w=total-pv, battery_caps_w=caps,
            priority_front=tuple(name for name in vorn if name not in ruecknehmbar),
            reclaimable_active=ruecknehmbar)
    contract = rechnen(requests["heatpump"])
    rahmen = (rechnen(wp_anfrage, weicht["heatpump"], abzug=ohne_sonne if "heater" in weicht["heatpump"] else 0)
              if wp_anfrage > requests["heatpump"] else contract)
    wb_rahmen = (rechnen(requests["heatpump"], weicht["wallbox"], wb_w=wb_anfrage,
                         abzug=ohne_sonne if weicht["wallbox"] else 0)
                 if wb_anfrage > requests["wallbox"] or weicht["wallbox"] else contract)
    contract.update(command_eligible=dict(enabled),
        command_allocations=dict(contract["allocations"]),
        accounting_allocations=dict(contract["allocations"]))
    accounting = cp.validate_consumer_budget_contract(contract)
    # Befehlspegel des Heizstabs (gebucht bleibt die Messung): ohne Last auf der Startschwelle; ein laufendes Relais
    # bleibt mit seiner Startschwelle an; ein laufender stufenloser Heizstab bekommt den Befehl bis zum Sonnenanteil
    # nach dem Ladeanspruch des Akkus, höchstens seine Anfrage: PV-Teil des Speichers (PV nach Haus, Akkuanspruch und
    # fester Anlagenlast, ``pv - zuschlag``, nie unter 0) plus seine Messung. Nimmt er mehr an, steigt die gemessene
    # Hauslast, und die übrigen folgen der Messung. Was die Wallbox vor ihm gerade nimmt (während ihrer
    # Phasenumschaltung ihre Reservierung), geht einmal ab; eine laufende Wärmepumpe steckt schon im Haus.
    box_vorn_w = (max(_box_ist_w(budget, now_s, requests["wallbox"]), reservations_w.get("wallbox") or 0)
                  if folge.index("wallbox") < folge.index("heater") else 0)
    sonnenanteil_w = pv - zuschlag + hauslast["heater"] - box_vorn_w
    befehl_w = minimums["heater"] if pegel else 0
    if rampe > 0 and hauslast["heater"] > 0 and gueltig and hz.get("vorab") is not True:
        if hz.get("relais") is True:
            befehl_w = min(schwelle, rampe)
        else:
            befehl_w = min(rampe, sonnenanteil_w)
    befehle = {name: w for name, w in (("heater", befehl_w), ("heatpump", rahmen["allocations"]["heatpump"]),
                                       ("wallbox", wb_rahmen["allocations"]["wallbox"]))
               if accounting["valid"] and w > contract["command_allocations"][name]}
    if befehle:
        contract["command_level_w"] = befehle
        contract["command_allocations"].update(befehle)
    commands = cp.validate_consumer_command_allocations(contract)
    # Anteile aus Sonne und Akku gehören zur Rechnung, aus der der Befehl stammt: Trägt der Rahmen die Mindestleistung
    # nicht, bleibt der Befehl bei der Buchung nach der Messung.
    quelle = contract if wb_rahmen["allocations"]["wallbox"] < contract["allocations"]["wallbox"] else wb_rahmen
    wallbox_quellen = (quelle.get("source_allocations") or {}).get("wallbox")
    if heizstab is not None and heizstab.get("vorab") is not True:
        ist = hauslast["heater"] + laufend["heater"]
        sonne = rest + ist if gueltig and _endlich(rest) else None
        if sonne is not None and box_vorn_w and not pegel:
            # Er weicht der Wallbox vor ihm, auch soweit sie den Ladeanspruch des Akkus mitnimmt. Eingeschaltet ohne
            # Last nimmt er ihr nichts.
            sonne = min(sonne - box_vorn_w, sonnenanteil_w)
        puffer = heizstab_puffer(ist, sonne,
            puffer_wh=heizstab.get("puffer_wh"), vorher=heizstab.get("vorher"), jetzt_s=now_s,
            soc=heizstab.get("soc"), min_soc=heizstab.get("min_soc"), reserve=heizstab.get("reserve") is True,
            relais=heizstab.get("relais") is True, vollgas=heizstab.get("vollgas") is True, an=pegel,
            nachlauf=True)
        if (puffer["kappe_w"] is not None and accounting["valid"] and commands["valid"]
                and contract["command_allocations"]["heater"] > puffer["kappe_w"]):
            # Nur der Befehl sinkt; die Buchung (Hauslast, freier Rest) bleibt unverändert.
            contract = cp.cap_consumer_budget_contract(contract, {"heater": puffer["kappe_w"]})
            accounting = cp.validate_consumer_budget_contract(contract)
            commands = cp.validate_consumer_command_allocations(contract)
        contract["heater_cloud_buffer"] = puffer["zustand"]
    # Zuschlag laufender Wärme im Hausmesspunkt je Gruppe, genau wie oben auf den Rahmen gebucht; die Freigabe nimmt
    # ihn wieder ab (phasenfreigaben), damit der freie Rest die Bedeutung des alten Reglers behält.
    return dict(contract=contract, accounting=accounting, commands=commands,
        valid=accounting["valid"] and commands["valid"],
        wallbox_quellen=wallbox_quellen,
        heizstab_weicht_wp="heater" in weicht["heatpump"],
        hauslast_w={name: hauslast[name] if zuschlag else 0 for name in cp.CONSUMERS})


def betriebsrechte(budget, jetzt):
    """Betriebsrecht je Verbrauchergruppe, getrennt vom Zusatzbudget.

    Laufende Wärme ohne eigenen Akkuvertrag steckt im Hausmesspunkt: Sie darf weiterlaufen (Betriebsrecht), bekommt
    aber keinen zweiten Budgetanteil (Zusatzbudget 0). Gesperrte oder pausierte Verbraucher haben kein Betriebsrecht.
    Ohne laufenden Verbraucher entscheidet allein das Zusatzbudget über einen Start."""
    rechte = dict.fromkeys(cp.CONSUMERS, False)
    for anteil in budget.verbraucher:
        v = anteil.verbraucher
        name = _art(v)
        if name is not None and v.laeuft and not v.gesperrt:
            rechte[name] = True
    return rechte


def reservierungen(phasen):
    """Laufende Phasenumschaltungen reservieren ihren Bedarf in derselben Zuteilung (kein zweiter Abzug).

    Quelle ist der vor der Entscheidung gebundene Phasenvertrag des Produkts (Frische, Frist, Pause, Fahrzeug voll)."""
    w = (phasen or {}).get("reserviert_w")
    return dict(wallbox=int(w)) if (phasen or {}).get("aktiv") is True and type(w) in (int, float) and w > 0 else None


# Startangebote gibt es nicht: Eine stehende Wärmepumpe bucht nichts, sie bekommt nur den freien Rahmen als Befehl
# (siehe zuteilen); ab der ersten Messung zählt die Messung. Ein stehender Heizstab bekommt seinen Anteil ab der
# Startschwelle nach der Reihenfolge, bis die erste frische Messung nach dem Einschalten vorliegt; danach zählt nur
# die Messung (Hauslast, genau einmal), auch bei Teilannahme. Eingeschaltet
# ohne Last (Thermostat offen) bucht er 0 W, sein Befehl bleibt als Pegel auf der Startschwelle, solange die Sonne
# einen Anteil liefert; ein laufender stufenloser Heizstab bekommt den Befehl bis zum Sonnenanteil nach dem
# Ladeanspruch des Akkus. Er endet über den Sonnenanteil mit Wolkenpuffer und die Notstromreserve (unter hs_min_soc
# ohne Wolkenpuffer aus dem Akku). Die Wallbox hat keine Angebotsuhr: Ihr Start ist die 60-s-Qualifizierung des
# Wallbox-Managers, solange Anfrage und Rahmen tragen.


def _zahl_oder(wert, std):
    try:
        zahl = float(wert)
    except (TypeError, ValueError):
        return std
    return zahl if math.isfinite(zahl) else std


def _gruppe(budget, name):
    return [a.verbraucher for a in budget.verbraucher if _art(a.verbraucher) == name]


def startfinanzierung(budget, zuteilung):
    """WP-Startfinanzierung im gemeinsamen Vertragsformat aus der eigenen Zuteilung."""
    gruppe = _gruppe(budget, "heatpump")
    erforderlich = max([cp.CONSUMER_MIN_W["heatpump"]] + [int(v.mindest_w) for v in gruppe])
    gueltig = zuteilung["valid"]
    gebucht = int((zuteilung["accounting"].get("allocations") or {}).get("heatpump") or 0) if gueltig else 0
    befohlen = int(zuteilung["commands"]["allocations"].get("heatpump") or 0) if gueltig else 0
    if any(v.laeuft for v in gruppe):
        zustand, grund = "running", "heatpump_running_measured"
    else:
        zustand, grund = "idle", "no_start_funding" if befohlen < erforderlich else "start_funded"
    return cp.build_heatpump_start_funding_contract(required_start_w=erforderlich, accounting_allocated_w=gebucht,
        command_authorized_w=befohlen, state=zustand, reason_code=grund)


def pv_waermevertrag(budget, zuteilung, eingang, waerme, *, reihenfolge, phasen=None, reserve=False):
    """PV-Startfreigabe und PV-Halten der Luxtronik (Typ 0) mit der bewährten Vertragslogik und Kerneingängen.

    Quellbild aus den Kernmessungen (Netz, Akku, PV, SoC, Verbraucher, je mit Messfrist) und dem Ladeanspruch des
    Kerns; die gemessenen Quellen werden wie im alten Regler einmal zugeordnet (Haus zuerst, dann die konfigurierte
    Reihenfolge). Startkapazität aus der Messung, für eine stehende WP ohne offene Wirkung höchstens der PV-Topf des
    Kerns abzüglich der Verbraucher vor ihr. Die WP bleibt Hausverbraucher (R-WP-01): Akku- und Netzanteil sind 0,
    die Akkuüberbrückung zählt nur mit. Gebunden wird an die Kernzuteilung."""
    jetzt, konfig = eingang.jetzt_s, waerme.get("konfig") or {}
    gemessen = konfig.get("control_mode") == "measured"
    vertrag = zuteilung["contract"]
    zuteilungen = zuteilung["commands"]["allocations"] if zuteilung["valid"] else dict.fromkeys(cp.CONSUMERS, 0)
    netz, akku = (getattr(eingang, n).zahl(jetzt, -LEISTUNG_MAX_W, LEISTUNG_MAX_W) for n in ("netz", "akku"))
    pv, soc, haus = eingang.pv.zahl(jetzt, 0, LEISTUNG_MAX_W), eingang.soc.zahl(jetzt, 0, 100), budget.house_base_w

    def messung(passt):
        werte = [v.leistung.zahl(jetzt, 0, LEISTUNG_MAX_W) for v in eingang.verbraucher if passt(v.art)]
        return None if None in werte else sum(werte)
    wp_w, box_w = messung(lambda art: art == "waermepumpe"), messung(lambda art: art.startswith("wallbox_"))
    stab_w = messung(lambda art: art == "heizstab")
    bilanz = netz is not None and akku is not None
    lasten = dict(house=max(0.0, haus - (wp_w or 0) - (stab_w or 0)) if haus is not None else 0.0,
                  heatpump=wp_w or 0, wallbox=box_w or 0, heater=stab_w or 0)
    toepfe, zuordnung, offen = dict(pv=max(0.0, pv or 0.0), battery=max(0.0, -(akku or 0.0)),
                                    grid=max(0.0, netz or 0.0)), {}, 0.0
    for name in ("house",) + tuple(reihenfolge):
        rest, zuordnung[name] = float(lasten[name]), {}
        for topf in ("pv", "battery", "grid"):
            zuordnung[name][topf] = min(rest, toepfe[topf])
            toepfe[topf] -= zuordnung[name][topf]
            rest -= zuordnung[name][topf]
        offen += rest
    frisch = bool(bilanz and None not in (pv, soc, haus, wp_w, box_w, stab_w) and offen <= 250.0)
    anspruch = budget.akkuanspruch_w
    angebot = max(0.0, -netz - max(0.0, anspruch - akku)) if bilanz and anspruch is not None else None
    defizit = max(0.0, netz + max(0.0, anspruch - akku)) if angebot is not None else None
    boxen = [v for v in eingang.verbraucher if v.art.startswith("wallbox_")]
    phasen_aktiv = (phasen or {}).get("aktiv") is True
    wp_vorrang = bool(reihenfolge.index("heatpump") < reihenfolge.index("wallbox") and box_w is not None
                      and any(not v.gesperrt for v in boxen) and not phasen_aktiv)
    # Gemessene Leistung, die der Wärmepumpe weicht: Wallbox und laufender Heizstab hinter ihr.
    stab_weicht = zuteilung.get("heizstab_weicht_wp") is True
    nachrangig_w = ((box_w or 0) if wp_vorrang else 0) + ((stab_w or 0) if stab_weicht else 0)
    laeuft = any(v.laeuft for v in eingang.verbraucher if v.art == "waermepumpe")
    reihe = list(vertrag.get("consumer_priority_effective_order") or reihenfolge)
    davor = (set(vertrag.get("priority_front") or ()) | set(reihe[:reihe.index("heatpump")] if "heatpump" in reihe
                                                            else reihe)) - ({"heatpump", "heater"} if stab_weicht else {"heatpump"})
    quellen = vertrag.get("source_allocations") or {}
    pv_rest = max(0, int(vertrag.get("pv_pool_w") or 0) - sum(int((quellen.get(n) or {}).get("pv_w") or 0)
                                                              for n in davor)) if zuteilung["valid"] else 0
    kapazitaet = (max(0.0, angebot - defizit + (wp_w or 0) + nachrangig_w)
                  if gemessen and angebot is not None else pv_rest)
    if not laeuft and waerme.get("wirkung_offen") is not True:
        kapazitaet = min(kapazitaet, pv_rest)
    bedarf = waerme.get("bedarf") if isinstance(waerme.get("bedarf"), dict) else None
    alter = jetzt - bedarf["sample_ts"] if bedarf and type(bedarf.get("sample_ts")) in (int, float) else None
    schutz = ("user_off" if waerme.get("auto_aus") is True else bedarf["protection_reason"]
              if alter is not None and 0.0 <= alter <= 45.0 and bedarf.get("protection_reason") in wpv.HARD_PROTECTIONS
              else "heatpump_source_evidence_invalid" if not frisch and not (bilanz and gemessen)
              else "emergency_reserve" if reserve else "heatpump_source_evidence_invalid" if not frisch else "")
    reaktion_w = 0.0 if gemessen else float(konfig.get("max_power_w") or konfig.get("start_power_w") or 0.0)
    quelle = dict(schema="heatpump_pv_source_v1", source_owner="speicherkern",
        control_mode=konfig.get("control_mode", "reserved"), fresh=frisch, balance_fresh=bilanz,
        sample_ts=float(eingang.messzeit_s or 0.0), balance_grid_w=netz if bilanz else None,
        balance_battery_w=akku if bilanz else None, measured_pv_offer_w=angebot, measured_pv_deficit_w=defizit,
        wallbox_measured_w=int(box_w) if bilanz and box_w is not None else None,
        deficit_wallbox_reclaim_w=int(nachrangig_w) if bilanz and (wp_vorrang or nachrangig_w) else None,
        prospective_capacity_w=kapazitaet, shared_capacity_w=kapazitaet,
        battery_available_w=0, battery_available_wh=0.0, battery_reaction_available_w=0, grid_available_w=0,
        battery_response_required_w=reaktion_w,
        battery_response_required_wh=reaktion_w * float(konfig.get("reaction_s") or 0.0) / 3600.0,
        battery_actual_w=zuordnung["heatpump"]["battery"] if frisch else 0.0,
        grid_actual_w=zuordnung["heatpump"]["grid"] if frisch else 0.0,
        protection_reason=schutz, source_assignments_w=zuordnung, source_unassigned_w=offen,
        curve_forecast=waerme.get("prognose") or dict(valid=False, covers=False, reason="curve_forecast_missing"),
        restart=waerme.get("neustart") is True)
    pfad = waerme.get("pfad") is True
    bewertet = dict(bedarf, requested=False, qualified=False) if bedarf is not None and not pfad else bedarf
    anfrage = wpv.evaluate_heatpump_pv_request(bewertet, bedarf.get("observation") if bedarf is not None else {},
        waerme.get("vorzustand"), quelle, clock_sample=waerme.get("uhr"), config=konfig)
    if waerme.get("berechtigt") is not True or phasen_aktiv:
        anfrage["start_candidate"] = False
        anfrage.setdefault("blockers", []).append("heatpump_start_not_eligible")
        if not (anfrage.get("state") or {}).get("active_command") and anfrage.get("control_mode") != "measured":
            anfrage["request_w"] = int(wp_w or 0) if laeuft else 0
    wp_zuteilung = int(zuteilungen.get("heatpump") or 0)
    grant = wpv.bind_heatpump_pv_grant(anfrage, allocated_w=wp_zuteilung,
        shared_funded_w=min(wp_zuteilung, int(kapazitaet)), battery_funded_w=0, grid_funded_w=0,
        wallbox_actual_w=box_w if box_w is not None else math.inf,
        wallbox_target_w=int(zuteilungen.get("wallbox") or 0), phase_transition_active=phasen_aktiv,
        clock_sample=waerme.get("uhr"), handoff_required=not wp_vorrang)
    grant["allocation_owned"] = pfad
    if not pfad:
        grant.update(command_authorized=False, hold_required=False, withdrawal_required=False, protection_reason="",
                     reason="accounting_only_other_heat_demand")
    return dict(vertrag=grant, quelle=quelle, pfad=pfad,
                freigabe=grant.get("command_authorized") is True or grant.get("hold_required") is True)


def korridorlage(eingang):
    """Korridorlage im Format des alten Reglers aus der Kurve, nach der der Kern den Akku führt (Kerneingang
    ``kurve``): ``no_curve``, wenn der Plan keine Kurve trägt, sonst der SoC gegen Boden und Deckel dieser Kurve.
    Ein ungültiger SoC oder eine ungültige oder abgelaufene Kurve ergibt eine leere Lage; die gibt nichts frei."""
    soc = eingang.soc.zahl(eingang.jetzt_s, 0, 100)
    if soc is None:
        return ""
    if eingang.kurve is None:
        return "no_curve"
    if not _kurve_gueltig(eingang.kurve, eingang.jetzt_s):
        return ""
    k = eingang.kurve
    return "above_ceiling" if soc > k.deckel_pct else "inside_band" if soc >= k.boden_pct else "below_floor"


def phasenfreigaben(budget, contract, phasen, jetzt, *, heizstab_w=0):
    """Phasenfreigaben im Format des alten Reglers; der Kern stellt sie selbst aus.

    Dieselbe reine Freigabe wie dort (``Wallbox.decision.arbitrate_grants``) mit dem Kernrahmen als Budget: Der Rahmen enthält die
    laufende Box, die Reservierung zählt also nur in der Zuteilung (kein zweiter Abzug); eine laufende WP behält ihre
    Istleistung, die Sicherheitsmarge kommt aus der Aufnahme. Der Zuschlag eines laufenden Heizstabs im Hausmesspunkt
    (``heizstab_w``, aus der Zuteilung) steckt im Gesamtrahmen und geht vorab ab, wie beim alten Regler, dessen Rahmen
    nach dem Haus samt Heizstab kommt: Der Heizstab zählt genau einmal, der freie Rest ist der Rest nach allen
    gemessenen Lasten. Ohne gültige Zuteilung ist der Rahmen 0: Eine neue Anfrage wartet, eine gebundene Sequenz behält
    ihre Freigabe. Die Freigabe erlaubt nur den Wechsel; den Hausanschluss je Phase schützt weiter der Wallbox-Pfad."""
    wp = [a.verbraucher for a in budget.verbraucher if _art(a.verbraucher) == "heatpump" and a.verbraucher.laeuft]
    marge = phasen.get("marge_w")
    freigaben = arbitrate_grants(list(phasen.get("reservierungen") or ()),
        available_w=max(0, int(contract.get("total_budget_w") or 0) - max(0, int(heizstab_w or 0))),
        heatpump_running=bool(wp),
        heatpump_running_commitment_w=sum(_ist_w(v, jetzt) or 0 for v in wp),
        safety_margin_w=max(0, int(marge)) if type(marge) in (int, float) and math.isfinite(marge) else 0,
        now_ts=jetzt)
    return dict(wallbox_phase_transition_grants=freigaben,
        wallbox_phase_transition_requested_w_total=max(0, int(phasen.get("reserviert_w") or 0)),
        wallbox_phase_transition_until_ts=float(phasen.get("frist_s") or 0.0))


def projektion(budget, zuteilung, eingang, jetzt, *, haltezone=None, intent=None, phasen=None, waerme=None):
    """Erzeugt einen eigenständigen Draht-Snapshot ohne Datei- oder MQTT-Schreibweg; kein Produktfeld wird
    übernommen (die frühere Durchreichung entfällt). Betriebsrecht, WP-Startfinanzierung und
    Phasenreservierung stammen aus der eigenen Zuteilung; PV-Vertrag und PV-Pause der WP (``waerme``, nur im
    Führungsbetrieb) aus dem eigenen Vertrag."""
    haltezone = budget.haltezone if haltezone is None else haltezone
    contract = zuteilung["contract"]
    valid = zuteilung["valid"]
    allocations = dict(zuteilung["commands"]["allocations"]) if valid else dict.fromkeys(cp.CONSUMERS, 0)
    accounting = dict(zuteilung["accounting"].get("allocations") or dict.fromkeys(cp.CONSUMERS, 0))
    wb = allocations["wallbox"]
    sources = zuteilung.get("wallbox_quellen") or dict(pv_w=0, battery_w=0)   # Quellen des Befehls
    finanzierung = startfinanzierung(budget, zuteilung)
    waerme = waerme or {}
    pv_vertrag = {key: waerme[key] for key in ("vertrag", "quelle") if key in waerme}
    # Startfreigabe der WP im Leserformat, genau eine Schreibstelle: im PV-Pfad der Luxtronik der PV-Vertrag des Kerns
    # (Freigabe oder Halten), sonst die eigene Startfinanzierung (der Rahmen trägt die Startleistung, kein laufender
    # Verdichter); dieselbe Bedeutung wie die Startfreigabe des Produkt-Zuteilers.
    wp_start = (waerme["freigabe"] is True if waerme.get("pfad") is True else bool(valid
                and finanzierung["state"] == "idle"
                and 0 < finanzierung["required_start_w"] <= finanzierung["command_authorized_w"]))
    contract = dict(contract, heatpump_boost_permission_active=wp_start,
                    authorized_heatpump_budget_w=int(allocations["heatpump"]),
                    **({"heatpump_pv_contract": pv_vertrag["vertrag"], "heatpump_pv_source": pv_vertrag["quelle"]}
                       if pv_vertrag else {}))
    result = dict(consumer_operating_rights=betriebsrechte(budget, jetzt),
        heatpump_start_funding=finanzierung, heatpump_boost_permission_active=wp_start,
        wallbox_phase_transition_active=bool((phasen or {}).get("aktiv") is True),
        # Gebuchte Phasenreservierung: höchstens die eigene Anfrage der Box (kein zweiter Lastabzug).
        wallbox_phase_transition_reserved_w=int((contract.get("reservations_w") or {}).get("wallbox") or 0)
            if (phasen or {}).get("aktiv") is True else 0)
    if pv_vertrag:
        result["heatpump_pv_contract"] = pv_vertrag["vertrag"]
    if "pause" in waerme:
        result["heatpump_pause_request"] = waerme["pause"]
    # Eine Freigaberechnung je Takt: Phasenfreigaben nur bei aktiver Umschaltung; Verpflichtung der laufenden WP und
    # der flexible Rest nach Verpflichtungen immer, in der Bedeutung des alten Reglers (frei für Wallbox, WP und
    # Heizstab, nicht die Zuteilung an die Wallbox; ein laufender Heizstab ist abgezogen). Leser: Luxtronik
    # (Betriebskonto), MQTT-Hub und Oberfläche.
    freigabe = phasenfreigaben(budget, contract if valid else {},
                               phasen if (phasen or {}).get("aktiv") is True else {}, jetzt,
                               heizstab_w=(zuteilung.get("hauslast_w") or {}).get("heater", 0) if valid else 0)
    if (phasen or {}).get("aktiv") is True:
        result.update(freigabe)
    grants = freigabe["wallbox_phase_transition_grants"]
    frei_w = grants["flexible_budget_after_commitments_w"]
    result["heatpump_running_commitment_w"] = grants["heatpump_running_commitment_w"]
    result.update(schema_version="wb_pv_budget_control_v2", ts=int(jetzt),
        data_valid=valid, live_sample_invalid=not valid, budget_w=wb,
        raw_iAVal_w=wb, iAVal_w=wb,
        budget_amp_1ph=max(6, min(32, int(wb/230))) if wb >= 6*230 else 0,
        budget_amp_3ph=max(6, min(32, int(wb/690))) if wb >= 6*690 else 0,
        budget_pv_w=sources["pv_w"] if valid else None,
        budget_battery_w=sources["battery_w"] if valid else None,
        budget_pv_valid=valid, budget_pv_source="consumer_source_booking",
        consumer_allocations=allocations, consumer_accounting_allocations=accounting,
        consumer_budget_contract=contract, consumer_budget_contract_valid=valid,
        consumer_total_budget_w=contract["total_budget_w"], consumer_requests_w=contract["requests_w"],
        storage_charge_request_w=budget.akkuanspruch_w,
        adaptive_curve_relation=korridorlage(eingang),
        wallbox_wbminsoc_hold_zone=haltezone,
        energy_score=dict(free_for_limbs_w=frei_w, free_for_consumers_raw_w=budget.rahmen_w,
            bat_charge_request_w=budget.akkuanspruch_w, pv_surplus_w=budget.pv_w.wert_w,
            consumer_allocations=allocations, consumer_accounting_allocations=accounting), state="speicherkern_schatten")
    boxen = [a for a in budget.verbraucher if _art(a.verbraucher) == "wallbox"]
    if haltezone and haltezone.get("active"):
        result.update(battery_support_authorized=False, battery_support_reason="wbminsoc_hold_zone")
    elif any(a.verbraucher.netzladen_gewollt for a in budget.verbraucher):
        result.update(battery_support_authorized=False,
            battery_support_reason="price_plan_storage_protection"
            if (intent or {}).get("price_plan_storage_protect") or
                (intent or {}).get("reason") == "price_plan_storage_protection"
            else "slot_grid_storage_protection")
    elif boxen and not any((a.battery_w.wert_w or 0) > 0 for a in boxen):
        result.update(battery_support_authorized=False,
            battery_support_reason=boxen[0].battery_w.grund.split(":", 1)[-1])
    if sources["battery_w"] > 0 and any(a.verbraucher.klasse == "Pre-Dump"
            and (a.battery_w.wert_w or 0) > 0 for a in boxen):
        result.update(battery_support_authorized=True, battery_support_reason="Pre-Dump")
    vorab = vorab_projektion(budget, eingang, jetzt)
    result.update(predump_consumer_plan=vorab, predump_active=vorab["active"],
        predump_allow=vorab["allow"],
        predump_allow_wallbox=vorab["allow"]["wallbox"],
        predump_allow_heatpump=vorab["allow"]["heatpump"],
        predump_allow_heater=vorab["allow"]["heater"],
        predump_target_soc=vorab["target_soc"], predump_floor_soc=vorab["floor_soc"],
        predump_bev_block_w=max((a.verbraucher.mindest_w for a in budget.verbraucher
            if a.verbraucher.art.startswith("wallbox_") and a.verbraucher.vorab_angemeldet), default=0)
            if vorab["active"] else 0)
    if vorab["active"]:
        result["state"] = vorab["state"]
    elif str(result["state"]).startswith(("pre_discharge", "predump")):
        result["state"] = "idle"
    identity = dict(schema_version="storage_consumer_budget_identity_v1", decision_ts=int(jetzt),
        decision_owner="speicherkern_schatten", decision_effect="hypothetical_consumer_power_budget",
        decision_state=result["state"], decision_mode=0, decision_value_w=0, decision_protected=False,
        authorized_wallbox_budget_w=wb, authorized_heatpump_budget_w=allocations["heatpump"],
        authorized_heater_budget_w=allocations["heater"], binding_status="not_applicable",
        plan_id="not_applicable", slot_id="not_applicable", action_id="not_applicable")
    identity["decision_generation"] = revision_hash(identity)
    result["producer_identity"] = identity
    result = json.loads(json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False))
    result["budget_revision"] = revision_hash(result)
    return result


# Speicherkern, Teil Budget: Im Führungsbetrieb ist das Kernbudget die Quelle
# des veröffentlichten Verbraucherbudgets. Aus dem Budget des alten Reglers (Hülle) bleiben nur reine Anzeigefelder;
# jedes Feld, aus dem ein Leser Leistung, Start, Stopp oder Akkustützung ableitet, kommt vom Kern oder fehlt (dann
# gilt der Standard des Lesers). Identität, Revision und Zeitstempel bildet weiter der Produktschreiber.
FUEHRUNG_ANZEIGE = frozenset((
    "manager_title", "state_label", "display_reason", "reason", "control_owner", "control_owner_label",
    "data_reason", "abregel_active", "abregel_source"))
# Gemessene Viertelstunde der Lastspitzenkappung: kein Beschluss des alten Reglers, sondern dieselbe Messung; der
# Wallbox-Manager liest daraus den oberen Rahmen der Ladepunkte.
FUEHRUNG_MESSUNG = frozenset(("peak_shaving", "grid_import_headroom_w"))


def fuehrungsbudget(huelle, kern, *, reserve=False, ausfall=None):
    """Budget im Produktformat für den Führungsbetrieb: Anzeige und gemessene Lastspitzen-Viertelstunde aus der Hülle,
    alles andere aus der Kernprojektion.
    Hält der Kern im selben Schritt die Notstromreserve (``reserve``), trägt die Datei denselben Zustandsnamen wie der
    alte Regler; die Leser (etwa der Reservebeleg des Wärme-Tarifs) erkennen die Reserve an diesem Namen.
    ``ausfall`` ist der Wallbox-Datenausfall aus der eigenen Aufnahme des Kerns (nur Diagnose und Anzeige); ohne
    gültige Aufnahme fehlt der Block, nie der des mitrechnenden alten Reglers."""
    budget = {key: json.loads(json.dumps(wert)) for key, wert in (huelle or {}).items()
              if key in FUEHRUNG_ANZEIGE or key in FUEHRUNG_MESSUNG}
    budget.update({key: json.loads(json.dumps(wert)) for key, wert in kern.items()
                   if key not in ("producer_identity", "budget_revision")})
    if (isinstance(ausfall, dict) and ausfall.get("aufnahmefehler") is not True
            and type(ausfall.get("active")) is bool and isinstance(ausfall.get("points"), list)):
        budget["wallbox_data_outage"] = json.loads(json.dumps(
            {key: ausfall[key] for key in ("active", "points", "vehicle_present") if key in ausfall}))
    if budget.get("state") == "speicherkern_schatten":
        budget["state"] = "ep_reserve_discharge_hold" if reserve is True else "speicherkern"
    budget["storage_state"] = budget["state"]
    # Akkustützung nur aus dem eigenen Akkuanteil (Notstrom-Veto und fehlendes Recht: kein Akkuanteil, keine Stützung).
    if "battery_support_authorized" not in budget:
        anteil = budget.get("budget_battery_w")
        budget.update(battery_support_authorized=type(anteil) is int and anteil > 0,
                      battery_support_reason="consumer_source_booking")
    return budget


def vorab_projektion(budget, eingang, jetzt):
    """Bestehender Verbrauchervertrag als Wert, ohne Sender oder Quittung."""
    a = eingang.auftrag
    aktiv = (a is not None and a.modus == "VORAB" and a.beginn_s <= jetzt < a.ende_s
        and budget.vorab_rate_w is not None and budget.pv_w.gueltig)
    allow = {name: bool(aktiv and any(_art(x.verbraucher) == name
        and x.verbraucher.vorab_angemeldet and not x.verbraucher.gesperrt
        for x in budget.verbraucher)) for name in cp.CONSUMERS}
    last = sum(x.verbraucher.leistung.zahl(jetzt, 0, 1000000) or 0
        for x in budget.verbraucher if allow.get(_art(x.verbraucher))
        and x.verbraucher.vorab_angemeldet) if aktiv else 0
    return dict(enabled=bool(aktiv), active=bool(aktiv), ts=int(jetzt), expires_ts=int(jetzt)+20,
        allow=allow, budget_w=(budget.pv_w.wert_w + budget.battery_w.wert_w) if aktiv else 0,
        discharge_w=budget.vorab_rate_w if aktiv else 0, no_grid=True, grid_fallback=False,
        target_soc=a.ziel_pct if aktiv else None, floor_soc=budget.vorab_boden_pct if aktiv else None,
        state=("pre_discharge_consumer_auto" if last >= 250 else "pre_discharge_wait") if aktiv else "idle",
        reason="Pre-Dump" if aktiv else "Pre-Dump inaktiv",
        abweichungen=["A0-S5-"+str(i) for i in (1, 2, 3, 5, 6, 7, 8)] if aktiv else [])


def status_projektion(projektion):
    return json.loads(json.dumps(dict(state=projektion["state"], mode=0, val=0,
        auto_limit=projektion.get("auto_limit"), budget=projektion,
        energy_score=projektion["energy_score"],
        authorized_heatpump_budget_w=projektion.get("authorized_heatpump_budget_w")), allow_nan=False))
