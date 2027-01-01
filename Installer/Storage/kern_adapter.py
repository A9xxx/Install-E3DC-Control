"""Grundadapter G2: dieselben Quellenleser, keine zweite Datei- oder Preiswahl."""
from datetime import datetime
from math import floor, isfinite
from dataclasses import replace
import json
from . import backup_hold
try:
    from Installer.Storage import kern as k
    from Installer.Storage.kern import WALLBOX_QUELLENPRAEFIX
    from Installer.data_models import LiveDataSnapshot, control_home_power_w, PLAN_STALE_GRACE_MS
    from Installer.reserve import live_ep_reserve_details, effective_capacity_kwh, effective_ep_reserve_pct
except ModuleNotFoundError:
    from Storage import kern as k
    from Storage.kern import WALLBOX_QUELLENPRAEFIX
    from data_models import LiveDataSnapshot, control_home_power_w, PLAN_STALE_GRACE_MS
    from reserve import live_ep_reserve_details, effective_capacity_kwh, effective_ep_reserve_pct
from .kern_uebergabe import auftauen
from .kern_budget import heizstab_startschwelle_w
try:
    from Installer.Heat.tariff_shift import tariff_window, grid_boost_active
    from Installer.consumer_priority import CONSUMER_MIN_W, heater_automatic
except ModuleNotFoundError:
    from Heat.tariff_shift import tariff_window, grid_boost_active
    from consumer_priority import CONSUMER_MIN_W, heater_automatic
from .vorab_leser import (cfg_bool, predump_time_window, predump_plan_is_hard,
    adaptive_gate, predump_trajectory_state, predump_wallbox_block_window)
from .quellenrahmen import schatten_quellen
from .leistungsleser import effective_power_limit_cfg, safe_float, safe_int
from .handauftrag_leser import (manual_override_deadline, manual_override_max_age_s,
                               manual_override_expired, storage_emergency_status)
from .kurvenleser import adaptive_curve_context, current_curve
from .ladepunkt_leser import (belege_am_eingang, frische_absicht, storage_inputs_without_failed_wallboxes,
    wallbox_data_outage_context, wallbox_actual_power_snapshot, _wallbox_slot_types,
    wallbox_type_is_e3dc, runtime_input_age_s, AUSGESCHALTETE_BOX_TYPEN, wallbox_possible_power)


def _zahl(v):
    return type(v) in (int, float) and isfinite(v)


def _messwert(v, quelle, zeit, gueltig=True):
    ok = _zahl(v) and gueltig is True
    return k.Messwert(v if ok else None, ok, quelle, zeit if _zahl(zeit) else None,
                      "belegt" if ok else "fehlend oder ungültig")


def _konfigzahl(v):
    return safe_float(v, float("nan")) if type(v) in (str, int, float) else float("nan")


def _sekunden(v):
    return v / 1000.0 if _zahl(v) and v > 10000000000 else v if _zahl(v) else None


def _leistungsgrenze(cfg, live, richtung, jetzt):
    d = cfg["_power_limit_diagnostics"]
    device = "device_max_" + richtung + "_power_w"
    valid = d.get(device + "_valid") is True
    source = d.get(device + "_source", "unbekannt")
    zeit = (live.get(device + "_observed_at_s") if source != "rscp_get_power_settings_limits_off"
            else live.get("_ts"))
    # Eine bewusste Konfigurationskappe ist belegt; ein Legacy-Default nicht.
    key = "maximumladeleistung" if richtung == "charge" else "maximaleentladeleistung"
    configured = _konfigzahl(cfg.get("_power_limit_user_cfg", {}).get(key))
    if not valid and _zahl(configured) and configured >= 300:
        return _messwert(cfg[key], "config", jetzt)
    return _messwert(d.get("power_limit_" + richtung + "_effective_w"), source, zeit, valid)


def _platz_halten(plan, zeit):
    """Ob der Plan heute noch ein Fenster mit negativem Börsenpreis meldet, für das er Akkuplatz freihält.

    Den Beginn meldet der Planer nur bei wirksamem Freihalten und erwartetem Überschuss, auch wenn die Ladekurve schon
    genug Platz lässt. Ein begonnenes Fenster und das Fenster des nächsten Tages halten nichts frei."""
    meta = plan.get("target_curve_meta")
    status = meta.get("negative_price_hold") if isinstance(meta, dict) else None
    beginn = _sekunden(status.get("start_ts")) if isinstance(status, dict) else None
    try:
        return (beginn is not None and zeit < beginn
                and datetime.fromtimestamp(beginn).date() == datetime.fromtimestamp(zeit).date())
    except (OSError, OverflowError, ValueError):
        return False


def _kurve(plan, cfg, live, jetzt):
    raster = floor(jetzt / k.OPTIMIERUNGSTAKT_S) * k.OPTIMIERUNGSTAKT_S
    # A0: Raster ersetzt Interpolation je kurzem Dienstzyklus.
    vorschau_h = max(0.25, safe_float(cfg.get("tl_lookahead_h"), 1.0))
    vorstart = safe_float(live.get("PV_Power"), 0.0) > 250.0
    context = adaptive_curve_context(plan, 0.0, raster, vorschau_h, vorstart)
    boden, deckel = context["floor_soc"], context["ceiling_soc"]
    ziel, ende = context["target_soc"], context["target_ts"]
    frist = max(3600.0, safe_float(cfg.get("storage_parallel_pre_curve_hold_max_lead_s"), 8 * 3600.0))
    # Nur jenseits der Vorschau ist das Ziel sicher der erste Kurvenpunkt.
    # Bei langer Vorschau den gleichen Leser mit der Mindestfrist befragen.
    start = ende
    if vorstart and vorschau_h * 3600.0 > frist:
        start = adaptive_curve_context(plan, 0.0, raster, 1.0, True)["target_ts"]
    if vorstart and _zahl(start) and start - jetzt > frist:
        try:
            if datetime.fromtimestamp(start).date() > datetime.fromtimestamp(jetzt).date():
                return None
        except (OSError, OverflowError, ValueError):
            return None
    kapazitaet, quelle = effective_capacity_kwh(cfg, live)
    if not all(_zahl(v) for v in (boden, ziel, ende)) or kapazitaet <= 0:
        return None
    if deckel is None:
        # Bestandskurve hat ein symmetrisches Band; keine zusätzliche Servo-Policy.
        toleranz = cfg.get("storage_parallel_curve_tolerance_pct", 0.5)
        toleranz = toleranz if _zahl(toleranz) and toleranz >= 0 else 0.5
        boden, deckel = max(0.0, boden - toleranz), min(100.0, boden + toleranz)
    gueltig = _sekunden(plan.get("valid_until_ts_ms"))
    if gueltig is None:
        gueltig = ende
    else:
        # Planwechsel zur Viertelstunde: Der Folgeplan steht erst nach dem Simulatorlauf in der Datei. Die
        # Kurve gilt deshalb wie der Marktplan noch die Karenz PLAN_STALE_GRACE_MS über die Planfrist;
        # danach ist sie ohne Folgeplan ungültig.
        gueltig += PLAN_STALE_GRACE_MS / 1000.0
    zielstatus = plan.get("target_reach_state")
    # Der Planer hängt an die Kurve Randpunkte bis eine Stunde nach ihrem Ende an; ab dem Ende gilt kein Tagesziel mehr.
    kurvenende = _sekunden(plan.get("ladeende_ts"))
    if kurvenende is not None and 0 < kurvenende <= raster:
        zielstatus = k.KURVE_BEENDET
    # Hebt der Planer die Kurve großer Speicher auf die Komfort-Untergrenze an, steht die Tageskurve selbst in
    # ``target_timeline``. Ein Ladeanker von Hand gilt für Ladegrenze und Anspruch.
    meta = plan.get("target_curve_meta")
    meta = meta if isinstance(meta, dict) else {}
    anspruch_ziel = None
    if meta.get("adaptive_comfort_active") is True and meta.get("manual_anchor_active") is not True:
        anspruch_ziel = current_curve(plan, raster, vorschau_h, vorstart)[1]
    return k.Kurve(boden, deckel, ziel, ende, gueltig, kapazitaet * 1000.0,
                   "plan, Raster; Kapazität " + quelle, zielstatus if isinstance(zielstatus, str) else None,
                   _platz_halten(plan, raster), anspruch_ziel)


def _bestand_auftrag(manual, ergebnis, cfg, soc, max_laden, jetzt, plan, lade_daten_gueltig, plan_revision=None,
                     markt=None, kern_vorzustand=None):
    if manual and not manual_override_expired(manual, jetzt, manual_override_max_age_s(cfg)):
        modus = str(manual.get("mode") or "").lower()      # wie im Produkt: Großschreibung ist kein anderer Modus
        ende = manual_override_deadline(manual, jetzt, manual_override_max_age_s(cfg))
        beginn = safe_float(manual.get("ts"), safe_float(manual.get("created_ts"), float("nan")))
        ziel = _konfigzahl(manual.get("target_soc"))
        if modus == "hold":
            return k.Auftrag("LADESP", beginn, ende, "manual"), None
        if modus == "charge":
            # Nutzervertrag: Die Oberfläche setzt immer Ziel und Richtung; ohne gültiges Ziel kein Auftrag (kein
            # Sonderfall). Zielabschluss unverändert bei target - 0,2; kein Kern-Halten.
            if not _zahl(ziel) or not 0 < ziel <= 100:
                return None, "manueller Auftrag ohne Ziel"
            if _zahl(soc) and soc >= ziel - 0.2:
                return None, None
            return k.Auftrag("NETZLADEN", beginn, ende, "manual", max_laden, ziel), None
        if modus == "discharge":
            # B08: endliche Entladung mit Gerätemaximum bis Ziel + 0,2 (Akkuenergie bzw. SoC-Ziel); die Reserve
            # bleibt Boden. Ohne gültiges Ziel kein Auftrag, nur Diagnose (kein Sonderfall).
            if not _zahl(ziel) or not 0 < ziel <= 100:
                return None, "manuelles Entladen ohne Ziel"
            if _zahl(soc) and soc <= ziel + k.ENTLADE_ABSTAND_PP:
                return None, None
            return k.Auftrag("ENTLADEN", beginn, ende, "manual", None, ziel, energiebezug="akku"), None
        return None, "unbekannter Handauftrag"
    storm = plan.get("storm_grid_charge") or {}
    if (storm.get("active") is True
            and str(cfg.get("storm_guard_mode", "warn")).strip().lower() not in ("off", "aus", "0")):
        beginn, ende = _sekunden(storm.get("window_start")), _sekunden(storm.get("window_end"))
        frist = _sekunden(plan.get("valid_until_ts_ms"))
        if not all(_zahl(v) for v in (beginn, ende, frist)):
            return None, "Unwetter: Fenster oder Planfrist fehlt oder ist ungültig"
        if beginn <= jetzt < min(ende, frist):
            ziel, rate = storm.get("target_soc"), storm.get("charge_w")
            if not all(_zahl(v) for v in (ziel, rate, max_laden)) or not 0 <= ziel <= 100 or rate <= 0:
                return None, "Unwetter: Ziel oder Ladeleistung fehlt oder ist ungültig"
            revision = plan_revision or plan.get("plan_id") or plan.get("revision")
            return k.Auftrag("NETZLADEN", beginn, min(ende, frist),
                "produkt, Unwetter; " + str(revision), min(rate, max_laden), ziel,
                konto="unwetter:" + str(storm["window_start"])), None
    # Der Markt kommt aus dem vor der Entscheidung gebundenen Marktvertrag (Erzeuger), nicht aus dem
    # Produktergebnis; nur ohne gebundene Aufnahme (ältere Aufrufer) bleibt das Ergebnis die Quelle.
    quelle = ergebnis if markt is None else markt
    state = quelle.get("state", "")
    contract = quelle.get("market_economics_contract") or {}
    ende = _sekunden(contract.get("end_ts"))
    beginn = _sekunden(contract.get("start_ts"))
    forecast = quelle.get("market_economics_forecast") or contract.get("forecast") or {}
    if state in ("market_discharge_hold", "market_grid_done_hold", "market_grid_wait", "market_grid_pv_wait",
                 "market_negative_absorb_wait", "market_negative_absorb_hold"):
        ende = _sekunden(quelle.get("market_late_fill_window_end_ts")) or ende
        vertrag_ende = _sekunden(contract.get("end_ts"))
        if (quelle.get("market_plan_grace") or {}).get("active") is True and vertrag_ende is not None:
            # Planübergangs-Karenz des Produkts: Es hält den Vertrag an der Slotgrenze bis zum Folgeplan,
            # höchstens PLAN_STALE_GRACE_MS über das Vertragsende; der Kern hält im selben Fenster.
            ende = max(ende, vertrag_ende + PLAN_STALE_GRACE_MS / 1000.0)
        # Rund ums Netzladen und im Negativpreis lässt das Produkt die Ladegrenze offen („PV lädt weiter“); nur die
        # Markt-Entladesperre lädt innerhalb der Kurve.
        weiter = state != "market_discharge_hold"
        if ende is not None and beginn is not None:
            return k.Auftrag("HALTEN", beginn, ende, "produkt, Marktvertrag", pv_laedt_weiter=weiter), None
        if state == "market_grid_done_hold" and ende is not None:
            # Fertig-Latch ohne Planvertrag: Der Erzeuger hält nach erreichtem Netzladeziel bis zum Fensterende und
            # prüft Plan, Freigabe und Ladestand wie der Latch; der Kern hält bis zu diesem Ende. Einen Beginn nennt
            # der Latch nicht: Es gilt der Beginn des laufenden Markthaltens im Kern (gleiches Ende), sonst jetzt.
            # Dasselbe Halten ist so kein neuer Auftrag je Takt (wie beim Wallbox-HALTEN).
            vorher = kern_vorzustand.optimierung.vorgabe[1] if kern_vorzustand and kern_vorzustand.optimierung else None
            beginn = (vorher.beginn_s if isinstance(vorher, k.Auftrag) and vorher.modus == "HALTEN"
                and vorher.quelle == "produkt, Marktvertrag" and vorher.ende_s == ende and vorher.beginn_s <= jetzt
                else jetzt)
            return k.Auftrag("HALTEN", beginn, ende, "produkt, Marktvertrag", pv_laedt_weiter=True), None
        return None, "Markthalten ohne Vertragsfenster"
    if state in ("market_grid_charge", "market_negative_absorb_grid"):
        ziel = quelle.get("market_economics_target_soc_pct", forecast.get("grid_charge_target_soc_pct"))
        rate = quelle.get("market_economics_planned_charge_w", forecast.get("grid_charge_planned_charge_w"))
        if state == "market_negative_absorb_grid":
            # Die Negativpreis-Aufnahme fordert die freigegebene Geräteleistung;
            # val enthält bereits den eigenen Phasenrahmen und ist kein Auftrag.
            maximum = safe_int(cfg.get("market_battery_max_w"), 0)
            if maximum <= 0:
                maximum = safe_int(cfg.get("cheap_grid_battery_max_w"), 0)
            rate = min(max_laden, maximum) if maximum > 0 and _zahl(max_laden) else max_laden
        if all(_zahl(v) for v in (beginn, ende, ziel, rate)):
            return k.Auftrag("NETZLADEN", beginn, ende, "produkt, Marktvertrag", rate, ziel), None
        return None, "Marktladen ohne Ziel, Rate oder Fenster"
    return None, None


def _hand_wirksam(manual, cfg, soc, max_laden, jetzt, plan, lade_daten_gueltig):
    """K5: Nicht die Handdatei, sondern der daraus tatsächlich wirksame Handauftrag
    (Ladesperre oder Netzladen bis Ziel) setzt den Vorhalt aus. Eine Quelle für
    „wirksam“: derselbe Bestandsauftrag wie für den Kernauftrag."""
    if not manual or manual_override_expired(manual, jetzt, manual_override_max_age_s(cfg)):
        return False
    return _bestand_auftrag(manual, {}, cfg, soc, max_laden, jetzt, plan, lade_daten_gueltig)[0] is not None


def _vorhalt(aufnahme, cfg, live, plan, hand_wirksam, jetzt, monoton, zeitbasis,
             regelung_an, max_entladen, vorzustand):
    """Dieselbe Kontorechnung, eigener Schattenzustand, keine Dienst-Endreferenz."""
    quelle = 'config:speichergroesse'
    capacity = backup_hold.number(cfg.get('speichergroesse'))
    if capacity is None or capacity <= 0:
        capacity = backup_hold.number(live.get('bat_full_cap_kwh'))
        quelle = 'live:bat_full_cap_kwh'
    capacity = capacity*1000 if capacity is not None and capacity > 0 else None
    previous = json.loads(vorzustand.vorhalt_konto) if vorzustand and vorzustand.vorhalt_konto else {}
    if not previous:
        previous = dict(closed_account=aufnahme.get('startkonto') or {})
    if not vorzustand or vorzustand.vorhalt_zeitbasis != zeitbasis:
        previous = dict(closed_account=previous.get('closed_account') or {})
    eigene = effective_ep_reserve_pct(cfg, {}, default=8.0)
    geraet = live_ep_reserve_details(cfg, live)['effective_pct']
    alter_boden = max([a.pct for a in vorzustand.reserve_anteile if a.quelle != 'vorhalt'] or [eigene]) if vorzustand else eigene
    basis = max(eigene, geraet if geraet is not None else alter_boden)
    contract = aufnahme['contract']
    abweichungen = ('A0-G3-1', 'A0-G3-2', 'A0-G3-3', 'A0-G3-4')
    status, grund = 'aktiv', 'backup_hold'
    if aufnahme.get('fehler'):
        status, grund = 'Schattenfehler', 'backup_shadow_error'
        # Der Fehler lässt eine angeforderte Vorhaltung unbekannt; Aus bleibt Aus.
        if backup_hold.config_contract(cfg)['mode'] != 2:
            grund = 'backup_disabled'
    elif regelung_an is False or contract['mode'] != 2:
        status, grund = 'aus', 'backup_disabled'
    elif hand_wirksam:
        status, grund = 'manuell', 'backup_manual_suspended'
    elif storage_emergency_status(live) in (1, 4):
        status, grund = 'Insel', 'backup_island'
    stamp = backup_hold.number(live.get('_ts'))
    # Nur die 10-s-Kernfrist (A0-G3-3); Regelung, RSCP-Fehler, SoC, Uhr und
    # Probenvertrag prüfen der Kern (Schutzliste 2) und die Kontorechnung selbst.
    if status == 'aktiv' and not (stamp is not None and 0 <= jetzt-stamp <= k.LIVE_FRIST_S):
        status, grund = 'Live ungültig', 'backup_live_unknown_or_stale'
    context = backup_hold.konto_fortschreiben(cfg, plan, now_s=jetzt,
        monotonic_s=monoton, live=live, reserve_wh=capacity*basis/100 if capacity else None,
        capacity_wh=capacity, max_discharge_w=max_entladen, previous=previous,
        # Codeschalter (A0-G3-1): Ablauf mit dem Umschaltauftrag, dann eine Rechnung ohne Schalter.
        prognose_bestaetigen=False, contract=contract, preisvertrag=aufnahme['preise'])
    context = context or dict(closed_account=previous.get('closed_account') or {})
    if status == 'aktiv' and not context.get('valid'):
        status, grund = (('Prognosefallback', 'backup_capacity_unknown') if capacity is None
                         else ('Live ungültig', context.get('reason', 'backup_live_unknown_or_stale')))
    if status == 'aktiv':
        grund = context['reason']
        if not context.get('execution_binding'):
            status = 'Prognosefallback'
        if aufnahme.get('hard_owner') is not False:
            context.update(grid_job=None, grid_reason='backup_external_owner')
        job = context.get('grid_job') or {}
        if ((job.get('source_scope') == 'E3DC_DC_ONLY' or aufnahme.get('dc_only'))
                and not aufnahme.get('grid_charge_enable')):
            context.update(grid_job=None, grid_reason='backup_dc_only_grid_forbidden')
    else:
        context.update(active=False, grid_job=None, reason=grund, grid_reason=grund)
    # Auch die 10-s-Kernfrist beendet Kontinuität: keine Übernahmeuhr oder Wh
    # aus Proben, die der Kern bereits als ungültig zurückgenommen hat.
    if status == 'Live ungültig':
        context.update(valid=False, takeover_since_mono=None, pv_recharge_credit_wh=0)
    context['status'] = status
    floor = context.get('floor_wh') if status in ('aktiv', 'Prognosefallback') else None
    if floor is None:
        pct = None
    else:
        pct = min(100.0, floor/capacity*100) if capacity else None
    # Ausgangsprojektion und deren Latch gehören ausschließlich zum Dienst.
    # Das Schattenkonto übernimmt nur Rechnung, Quellen und Bestandsfortschritt.
    konto = {key: value for key, value in context.items() if key not in (
        'locked', 'coverage_since_mono', 'discharge_cap_w', 'export_cap_w',
        'requested_discharge_w', 'confirmed_discharge_w', 'release_confirmed',
        'reaction_s', 'entry_buffer_wh', 'hysteresis_wh')}
    v = k.Vorhalt(status, grund, pct, floor, capacity, context.get('current_energy_wh'),
        json.dumps(konto, sort_keys=True, ensure_ascii=False, separators=(',', ':')),
        zeitbasis, stamp+k.LIVE_FRIST_S if stamp is not None else None, quelle, abweichungen)
    return v, context


def _vorhalte_auftrag(manual, ergebnis, cfg, soc, max_laden, jetzt, plan, lade_daten_gueltig,
             *, vorhalt=None, context=None, quelle=None, hand_wirksam=False, plan_revision=None,
             kern_vorzustand=None):
    # Die unabhängige Marktentscheidung wurde vor der Produkt- und Reserveentscheidung gebunden (M01–M03).
    # Ohne Marktleser (nur Aufrufer außerhalb des Dienstes) bleibt das Ergebnis die Quelle.
    markt = (quelle or {}).get('markt') if isinstance(quelle, dict) else None
    markt_fehler = isinstance(markt, dict) and markt.get('fehler') is True
    a, marker = _bestand_auftrag(manual, ergebnis, cfg, soc, max_laden, jetzt, plan, lade_daten_gueltig, plan_revision,
        markt={} if markt_fehler else markt, kern_vorzustand=kern_vorzustand)
    if markt_fehler and a is None and marker is None:
        marker = "Markt: Aufnahme fehlgeschlagen"
    if hand_wirksam:
        return a, marker
    if ((quelle or {}).get('hard_owner') is not False
            or (context or {}).get('grid_reason') == 'backup_dc_only_grid_forbidden'):
        return (None if a and a.modus == 'NETZLADEN' else a), marker
    job = (context or {}).get('grid_job')
    if not job or not vorhalt or vorhalt.status != 'aktiv' or not lade_daten_gueltig:
        return a, marker
    # Dieselbe endliche Netzenergie und technische Mindestleistung wie im
    # Bestandsvertrag; der Kern begrenzt sie je tatsächlichem Ausgabefenster.
    rest = min(job['remaining_storage_wh']/job['efficiency'], job['grid_wh'])
    if rest*3600/3 < 300 or max_laden is None or max_laden < 300:
        return a, marker
    max_laden = min(max_laden, job.get('max_charge_w') or max_laden)
    ende = min(job['end_ts_ms'], job['deadline_ts_ms'],
        (plan['backup_hold_observation']['execution'])['valid_until_ts_ms'],
        (plan['backup_hold_observation']['execution'])['source_issue_ts_ms']+10800000,
        (plan['backup_hold_observation']['execution'])['load_issue_ts_ms']+10800000)/1000
    ziel = min(100.0, job['target_energy_wh']/vorhalt.kapazitaet_wh*100)
    if a and a.modus == 'NETZLADEN' and _zahl(a.ziel_pct):
        ziel = max(ziel, a.ziel_pct)
    konto = ((context.get('closed_account') or {}).get('key', '')+':'+str(job['deadline_ts_ms'])
             +':'+str(int(job['start_ts_ms']//backup_hold.SLOT_MS)))
    return k.Auftrag('NETZLADEN', job['start_ts_ms']/1000, ende, 'Reserve-Netzladen',
        max_laden, ziel, rest, konto, a, job["target_energy_wh"]/job["efficiency"]), marker


def _vorab_teilnehmer(plan, cfg, live, jetzt, verbraucher, ziel):
    """Freigegebene Geräte des Pre-Dump mit Wallbox-Mindestleistung und spätestem gemeinsamem Beginn.

    Nur die Wallbox startet kurz und passend zum Fristende; Wärmepumpe und Heizstab beginnen mit dem Fenster. Solange
    die Box auf ihre Startzeit wartet und andere Geräte freigegeben sind, fehlt allein sie in der Liste."""
    frei = [v for v in verbraucher if not v.gesperrt and cfg_bool(cfg,
        "predump_" + ("wallbox" if v.art.startswith("wallbox_") else
            {"waermepumpe": "heatpump", "heizstab": "heater"}.get(v.art, "unbekannt")) + "_enable")]
    boxen = [v for v in frei if v.art.startswith("wallbox_")]
    minimum = max((v.mindest_w for v in boxen), default=0.0)
    block = predump_wallbox_block_window(cfg, live, plan, dict(target_soc=ziel), jetzt,
        _konfigzahl(cfg.get("maximaleentladeleistung")), minimum, start_buffer_s=120.0) if minimum and not any(
            v.laeuft for v in boxen) else {}
    start = block.get("start_ts", 0.0)
    if jetzt < start and len(boxen) < len(frei):
        return [v for v in frei if not v.art.startswith("wallbox_")], 0.0, 0.0
    return frei, minimum, start


def _vorab(plan, cfg, live, jetzt, verbraucher):
    """Nur Planrechnung; G3b kontiert VORAB nicht als endliches Netzladen."""
    if not cfg_bool(cfg, "predump_enable", True):
        return None, "predump_enable aus"
    meta = plan.get("target_curve_meta") or {}
    value = lambda key: plan.get(key, meta.get(key))
    if value("predump_enabled") is False:
        return None, "Plan: Pre-Dump aus"
    if not value("predump_curve_active"):
        return None, "kein Pre-Dump im Plan"
    window = predump_time_window(cfg, plan)
    if not window["valid"]:
        return None, "Pflichtfeld: " + window["reason_code"]
    if not window["start_ts"] <= jetzt < window["deadline_ts"]:
        return None, "Trajektorie waiting/expired"
    hard = predump_plan_is_hard(plan)
    if hard and not cfg_bool(cfg, "hard_predump_enable", False):
        return None, "hard_predump_enable aus"
    if plan.get("weather_reserve_active") is True:
        return None, "Wetterreserve"
    target, dump = value("predump_curve_soc"), value("predump_dump_wh")
    capacity = plan.get("battery_capacity", _konfigzahl(cfg.get("speichergroesse"))*1000)
    soc = live.get("SOC")
    maximum = _konfigzahl(cfg.get("maximaleentladeleistung"))
    floor_pct = _konfigzahl(cfg.get("storage_predump_min_soc", cfg.get("eco_dump_min_soc", cfg.get("ep_reserve_pct", 8))))
    if (not all(_zahl(v) for v in (target, dump, capacity, soc, maximum, floor_pct))
            or not 0 <= target <= 100 or not 0 <= floor_pct <= 100
            or not 0 <= soc <= 100 or capacity <= 0 or dump < 0 or maximum < 300):
        return None, "Pflichtfeld: Ziel, Restenergie, Ladestand, Kapazität oder Gerätemaximum"
    gate = adaptive_gate(cfg, plan, jetzt, soc, target, dump, hard)
    if not gate.get("allowed"):
        return None, gate.get("reason", "Gates geschlossen")
    target = max(floor_pct, gate.get("target_soc", target))
    trajectory = predump_trajectory_state(cfg, live, plan, jetzt, target,
        gate.get("planned_dump_wh", dump), hysteresis_pct=0.0)
    if trajectory.get("phase") in ("waiting", "expired", "invalid") or not trajectory:
        return None, "Trajektorie " + str(trajectory.get("phase", "invalid"))
    _, minimum, start = _vorab_teilnehmer(plan, cfg, live, jetzt, verbraucher, target)
    if minimum > maximum:
        return None, "Wallbox-Mindestblock über Gerätemaximum"
    begin = max(window["start_ts"], start)
    revision = plan.get("_vorab_revision") or plan.get("plan_id") or plan.get("revision")
    if not revision:
        return None, "Pflichtfeld: Planrevision"
    return k.Auftrag("VORAB", begin, window["deadline_ts"],
        ("plan, Hard-Pre-Dump; " if hard else "plan, Pre-Dump; ") + str(revision),
        min(maximum, max(300.0, minimum, trajectory["required_w"])), target,
        max(0.0, (soc-target)*capacity/100)), "Pre-Dump"


NETZPUNKT_FELDER = ("mindest_w", "totband_w", "importwaechter_w", "lastmarge_w", "auf_w", "ab_w", "marge_w",
    "schritt_w")


def _dv_auftrag(dv, cfg, jetzt):
    """Direktvermarktung als eigener Kernauftrag aus der vor der Entscheidung gebundenen Lage (D01–D09).

    Wirkungslose Lagen (beobachten, HOLD, NORMAL, gesperrte, ungebundene oder nicht freigegebene Aktion wie
    DV-Netzladen) geben keinen Auftrag und sind abgedeckt. Der Ladeblock (CHARGE_BLOCK_WAIT) wird ein befristeter
    LADEBLOCK am gebundenen Planslot; Hausversorgung bleibt reservebegrenzt. Noch nicht gebaute Wirkungen bleiben
    ein fester Hinweis. Rückgabe: (Auftrag oder None, Hinweis oder None, Hinweis gilt nur ohne DV-Aktion).

    Der Phase-5-Feldmodus ändert den Auftrag nicht: Der Vergleich zeigt so, wo Phase 5 anders handelt als der
    Richtungspfad. Führt der Kern mit dem Testschalter (``speicherkern_fuehrung``), gilt dieser Auftrag auch dort."""
    if not cfg_bool(cfg, "direct_marketing_enable", False):
        return None, None, False
    if not dv or dv.get("aufnahmefehler") is True or dv.get("aktiv") not in (True, False):
        return None, "Direktvermarktung: Aufnahme fehlt", False
    if dv["aktiv"] is False:
        return None, None, False
    # Die Preisformung der normalen Kurve (D09) rechnet der Kern selbst (Eingang.kurvenformung).
    formung = dv.get("kurvenformung")
    passiv = None if formung is None or isinstance(formung, dict) else "Direktvermarktung: Kurvenformung unbekannt"
    if not (dv.get("befehle") is True and not dv.get("fehler") and dv.get("gate") is True):
        # Grundregel: Gibt der Marktplan eine aktive Vorgabe, die nicht ausgeführt werden darf, bleibt im laufenden
        # Planabschnitt das Laden gesperrt (Laden 0 W, Hausversorgung frei). Ohne Vorgabe oder mit Fehler gilt sie nicht.
        beginn, ende = _sekunden(dv.get("sperre_beginn_ms")), _sekunden(dv.get("sperre_ende_ms"))
        # Ausnahme: Scheitert ein Verkauf nur am zu kleinen Verkaufsbudget (unter 300 W, etwa Einspeisegrenze
        # erreicht), bleibt das Laden frei; sonst würde PV abgeregelt statt gespeichert.
        budget_fehlt = dv.get("ziel") == "FORCE_EXPORT" and _zahl(dv.get("export_w")) and dv["export_w"] < 300
        if (dv.get("befehle") is True and not dv.get("fehler") and _zahl(beginn) and _zahl(ende)
                and beginn <= jetzt < ende and not budget_fehlt):
            return k.Auftrag("LADEBLOCK", beginn, ende, "Direktvermarktung; Vorgabe ohne Freigabe"), None, False
        return None, passiv, True
    ziel = dv.get("ziel")
    # Headroom-Halten vor einem Exportfenster sperrt wie der Ladeblock nur das Laden (D04).
    if ziel == "CHARGE_BLOCK_WAIT" or ziel == "HEADROOM_EXPORT" and dv.get("headroom_halten") is True:
        beginn, ende = _sekunden(dv.get("beginn_ms")), _sekunden(dv.get("ende_ms"))
        if not (_zahl(beginn) and _zahl(ende) and beginn <= jetzt < ende):
            return None, "Direktvermarktung: Ladeblock ohne Fenster", False
        return k.Auftrag("LADEBLOCK", beginn, ende,
            "Direktvermarktung; " + str(dv.get("aktion_id") or dv.get("slot_id") or "")), None, False
    if ziel in ("FORCE_EXPORT", "HEADROOM_EXPORT"):
        # D05/D06: endliche Entladung am gebundenen Planslot. Rate ist das Exportbudget als Akkuleistung (Energiebezug
        # Akku wie Planer und Produkt), begrenzt durch den Einspeiserahmen; Boden ist der DV-Reserveboden.
        beginn, ende = _sekunden(dv.get("beginn_ms")), _sekunden(dv.get("ende_ms"))
        rate, grenze = dv.get("export_w"), dv.get("export_grenze_w")
        boden, netzpunkt = dv.get("reserve_boden_pct"), dv.get("netzpunkt") or {}
        if not (_zahl(beginn) and _zahl(ende) and beginn <= jetzt < ende and _zahl(rate) and _zahl(boden)
                and all(_zahl(netzpunkt.get(key)) for key in NETZPUNKT_FELDER)):
            return None, "Direktvermarktung: Export ohne Fenster, Budget oder Boden", False
        if dv.get("wallbox_laedt") is not False:
            # Wie im Produkt: keine Batterieeinspeisung, solange eine Wallbox lädt oder ein Wert fehlt.
            return None, None, False
        if _zahl(grenze):
            rate = min(rate, grenze)
        if rate < k.ENTLADE_MINDEST_W:
            return None, None, False      # Wie im Produkt: unter 300 W keine Batterieeinspeisung.
        return k.Auftrag("ENTLADEN", beginn, ende, "Direktvermarktung; " + str(dv.get("aktion_id") or ""),
            rate, boden, energiebezug="akku", netzpunkt=k.Netzpunkt(**{key: float(netzpunkt[key])
                for key in NETZPUNKT_FELDER})), None, False
    if ziel == "FORCE_CHARGE_PV":
        # D03: PV speichern am gebundenen Planslot. Der Auftrag öffnet die Ladegrenze im Automodus bis zum Ziel; mit
        # „Speicherladung auf E3DC-DC begrenzen“ gilt dabei die Quellenkappe wie bei jeder Ladung.
        pv = dv.get("pv_laden") if isinstance(dv.get("pv_laden"), dict) else {}
        beginn, ende = _sekunden(dv.get("beginn_ms")), _sekunden(dv.get("ende_ms"))
        if not (_zahl(beginn) and _zahl(ende) and beginn <= jetzt < ende and _zahl(dv.get("lade_w"))
                and all(_zahl(pv.get(key)) for key in ("ziel_pct", "hysterese_pct")) and type(pv.get("nur_dc")) is bool):
            return None, "Direktvermarktung: PV-Speicher ohne Fenster, Ziel oder Grenzen", False
        if pv.get("messung_vollstaendig") is not True:
            return None, None, False      # Wie im Produkt: ohne vollständige PV-/Hausmessung kein PV-Speichern.
        rate = min(dv["lade_w"], pv["max_w"]) if _zahl(pv.get("max_w")) else dv["lade_w"]
        if rate < k.ENTLADE_MINDEST_W:
            return None, None, False      # Kein Ladebudget: das Produkt speichert ebenfalls nicht.
        recht = k.PvLaderecht(float(pv["hysterese_pct"]), pv["nur_dc"],
            float(pv["dc_ueberschuss_w"]) if _zahl(pv.get("dc_ueberschuss_w")) else None, pv.get("export_hart") is True)
        return k.Auftrag("PVLADEN", beginn, ende, "Direktvermarktung; " + str(dv.get("aktion_id") or ""),
            float(rate), float(pv["ziel_pct"]), energiebezug="akku", pv_laderecht=recht), None, False
    return None, "Direktvermarktung: " + str(ziel)[:40], False


PLATZ_ZAHLEN = ("beginn_s", "frist_s", "boden_pct", "rest_wh", "min_w", "max_w", "min_pv_w", "luecke_s",
    "export_marge_w", "importwaechter_w")


def _platz_auftrag(p, live, verbraucher, jetzt, messung_gueltig=False):
    """N04: Platzschaffen als derselbe endliche Entladeauftrag (Restenergie Akku, eigenes Konto im Kern).

    Ausführungsvertrag aus dem Plan (Restenergie, Frist, harter Boden); einfache Bedingungen wie im Regler: genug PV,
    keine ladende Wallbox, Exportraum unter dem Einspeiseziel und kein Netzbezug über dem Wächter. Abregeldruck
    prüft der Kern (Veto). Ohne Aufnahme (Aufrufer außerhalb des Dienstes) kein Auftrag. Boden aus Kurve und Ziel,
    Slotkonto, Ein-/Haltehysterese, Kühlzeit, Plateau, Druckleistung mit Rampe und Ortstag rechnet der Kern aus der
    gebundenen Regel; fehlt sie, bleibt das eine Fehlstelle."""
    if not p:
        return None, None
    if p.get("aufnahmefehler") is True or p.get("aktiv") not in (True, False):
        return None, "Platzschaffen: Aufnahme fehlt"
    if p["aktiv"] is False:
        return None, None
    if not all(_zahl(p.get(key)) for key in PLATZ_ZAHLEN) or not isinstance(p.get("konto"), str):
        return None, "Platzschaffen: Aufnahme unvollständig"
    regel = _platzregel(p.get("regel"))
    offen = None if regel is not None else "Platzschaffen: Regel fehlt"
    pv, netz = live.get("PV_Power"), live.get("Grid_Power")
    if not (messung_gueltig and _zahl(pv) and _zahl(netz) and _zahl(p.get("export_ziel_w"))) or pv < p["min_pv_w"]:
        return None, offen
    if any(v.art.startswith("wallbox_") and v.laeuft for v in verbraucher):
        return None, offen
    raum = p["export_ziel_w"] - max(0.0, -netz) - p["export_marge_w"]
    if max(0.0, netz) > p["importwaechter_w"] or raum < p["min_w"]:
        return None, offen
    rate = min(p["max_w"], raum, p["rest_wh"] * 3600.0 / p["luecke_s"])
    if rate < p["min_w"] or not p["beginn_s"] <= jetzt < p["frist_s"]:
        return None, offen
    return k.Auftrag("ENTLADEN", p["beginn_s"], p["frist_s"], "Platzschaffen; " + p["konto"], rate, p["boden_pct"],
        rest_wh=p["rest_wh"], konto=p["konto"], energiebezug="akku", druckveto=True,
        tagesgrenze_wh=p.get("tagesgrenze_wh") if _zahl(p.get("tagesgrenze_wh")) else None, platz=regel), offen


PLATZREGEL_ZAHLEN = ("endziel_pct", "plateau_pct", "ein_pct", "halte_pct", "kuehl_s", "horizont_h", "schritt_w",
    "druck_wh", "min_druck_wh", "kapazitaet_wh", "min_w")


def _platzregel(r):
    """Regel des Platzschaffens aus der gebundenen Aufnahme; unvollständig → None (Fehlstelle, keine Ersatzwerte)."""
    if not isinstance(r, dict) or not all(_zahl(r.get(key)) for key in PLATZREGEL_ZAHLEN):
        return None
    if r["horizont_h"] <= 0 or r["kapazitaet_wh"] <= 0:
        return None
    wert = lambda key: float(r[key]) if _zahl(r.get(key)) else None
    return k.Platzregel(wert("kurven_boden_pct"), wert("ausfuehrungsziel_pct"), wert("zielkurve_pct"),
        *(float(r[key]) for key in PLATZREGEL_ZAHLEN), slot=str(r["slot"]) if r.get("slot") else None,
        slot_rest_wh=wert("slot_rest_wh"), tag=r["tag"] if type(r.get("tag")) is int else None)


def _netzrueckfall(n):
    """Netzrückfall des Pre-Dump aus der gebundenen Aufnahme; (Rückfall oder None, Hinweis oder None).

    Ohne Aufnahme (Aufrufer außerhalb des Dienstes) bleibt nur der Verbraucherauftrag; der Dienst bindet sie immer."""
    if not n:
        return None, None
    if n.get("aufnahmefehler") is True or n.get("aktiv") not in (True, False):
        return None, "Pre-Dump-Netzfallback: Aufnahme fehlt"
    if n["aktiv"] is False:
        return None, None
    zahlen = ("rate_w", "last_w", "schwelle_w", "warte_s", "schritt_w", "rampe_w")
    if not all(_zahl(n.get(key)) for key in zahlen) or not all(type(n.get(key)) is bool
            for key in ("erlaubt", "faellig", "frist_nah", "verfuegbar", "bev_fenster", "bev_faellig", "waechter")):
        return None, "Pre-Dump-Netzfallback: Aufnahme unvollständig"
    return k.Netzrueckfall(n["erlaubt"], n["faellig"], n["frist_nah"], float(n["rate_w"]), n["verfuegbar"],
        float(n["last_w"]), float(n["schwelle_w"]), float(n["warte_s"]),
        float(n["export_grenze_w"]) if _zahl(n.get("export_grenze_w")) else None,
        float(n["hard_grenze_w"]) if _zahl(n.get("hard_grenze_w")) else None, float(n["schritt_w"]),
        n["bev_fenster"], n["bev_faellig"], n["waechter"], float(n["rampe_w"])), None


def _auftrag(manual, ergebnis, cfg, soc, max_laden, jetzt, plan, lade_daten_gueltig,
             *, live=None, verbraucher=(), intent=None, kern_vorzustand=None, dv=None, platz=None,
             platz_messung=False, **kwargs):
    a, marker = _vorhalte_auftrag(manual, ergebnis, cfg, soc, max_laden, jetzt, plan,
        lade_daten_gueltig, kern_vorzustand=kern_vorzustand, **kwargs)
    # Hand, Reserve, Unwetter und Preis-Boost bleiben vor dem Verbraucherpfad.
    if marker or a and a.quelle != "produkt, Marktvertrag":
        return a, marker
    # Direktvermarktung steht wie im Produkt vor Markt und Wallbox; ohne DV-Aktion folgt der normale Weg.
    dv_auftrag, dv_hinweis, passiv = _dv_auftrag(dv if isinstance(dv, dict) else {}, cfg, jetzt)
    if dv_auftrag is not None or dv_hinweis and not passiv:
        return dv_auftrag, dv_hinweis
    wallbox = _wallbox_auftrag(verbraucher, intent or {}, jetzt,
        kwargs.get("hand_wirksam", False), kern_vorzustand)
    if wallbox is not None:
        # Laufendes Akku-Netzladen aus dem Marktvertrag geht dem Haltewunsch einer
        # netzladenden Wallbox vor; Markthalten und Pre-Dump bleiben unverändert.
        markt = a is not None and a.modus == "NETZLADEN" and a.beginn_s <= jetzt < a.ende_s
        return (a if markt else wallbox), dv_hinweis
    vorab, grund = _vorab(dict(plan, _vorab_revision=kwargs.get("plan_revision")),
        cfg, live or {}, jetzt, verbraucher)
    if grund.startswith("Pflichtfeld:"):
        return None, "; ".join(filter(None, (dv_hinweis, "Pre-Dump: " + grund)))
    if vorab or a:
        return vorab or a, dv_hinweis
    # Platzschaffen ist wie im Produkt die nachrangige Entladung der normalen Regelung.
    platz_auftrag, platz_hinweis = _platz_auftrag(platz if isinstance(platz, dict) else {}, live or {}, verbraucher,
        jetzt, platz_messung is True)
    return platz_auftrag, "; ".join(filter(None, (dv_hinweis, platz_hinweis))) or None


def _punkt_modus(p):
    """Modus eines Ladepunkts der Absicht für sein Akkurecht; None bei fehlenden oder falsch typisierten Angaben.

    „Sofort bis Preislimit“ ohne Netzrecht dieser Box (kein offenes Preisfenster, kein Ladeplan-Slot, keine
    Marktfreigabe, kein Boost) lädt beim Akku wie „PV-Kurve ruhig“ und zählt als Modus 2."""
    modus, netz, slot = p.get("mode"), p.get("grid_allowed"), p.get("scheduled_slot_active")
    if type(modus) is not int or type(netz) is not bool or type(slot) is not bool:
        return None
    return k.PV_KURVE_MODUS if modus == 5 and not netz and not slot else modus


def _anlagenmodus(intent, jetzt):
    """Modus der Anlage für Haltezone und Korridorrest: „PV-Kurve ruhig“, wenn jede gesteckte, geregelte Box so lädt
    (ein Punkt je Box, alle Angaben gültig); sonst der Gruppenmodus des Wallbox-Managers wie bisher."""
    punkte = [p for p in frische_absicht(intent, jetzt).get("wallbox_storage_points") or [] if isinstance(p, dict)]
    ids = [p.get("id") for p in punkte]
    gesteckt = [p for p in punkte if (p.get("car_active") is True or p.get("charging_active") is True)
                and p.get("observe_only") is False and p.get("mode") != 0]
    if (gesteckt and len(ids) == len(set(ids)) and all(type(i) is int for i in ids)
            and all(_punkt_modus(p) == k.PV_KURVE_MODUS for p in gesteckt)):
        return k.PV_KURVE_MODUS
    return intent.get("wb_mode_active")


def _verbraucher(live, native, cfg, intent, jetzt, energy_decision=None, plan=None):
    intent_age = runtime_input_age_s(safe_float(intent.get("ts"), 0.0), jetzt)
    absicht = frische_absicht(intent, jetzt)
    types = _wallbox_slot_types(cfg, absicht)
    power = wallbox_actual_power_snapshot(live, native, now_s=jetzt, cfg=cfg, external_types=types)
    punkte = {}
    for p in absicht.get("wallbox_storage_points") or []:
        if isinstance(p, dict) and type(p.get("id")) is int:
            punkte.setdefault(p["id"], []).append(p)

    def beobachtet(cid):
        """Ob der Wallbox-Manager die Box nur beobachtet (Modus „Beobachten“ oder beobachtete openWB Primary).

        None, wenn die Angabe fehlt, doppelt ist oder die Absicht älter als 60 s ist (Schranke 4); der Kern trägt
        die Box dann wie eine beobachtete nicht."""
        p = punkte.get(cid) or []
        nur, modus = (p[0].get("observe_only"), p[0].get("mode")) if len(p) == 1 else (None, None)
        return nur or modus == 0 if type(nur) is bool and type(modus) is int else None

    def box_modus(cid):
        """Modus der Box für ihr Akkurecht, aus genau einem Punkt der frischen Absicht (Schranke 4: sonst None)."""
        p = punkte.get(cid) or []
        return _punkt_modus(p[0]) if len(p) == 1 else None

    def ungenutzt_w(cid, ist):
        """Anteil der Anfrage, den das Auto liegen lässt: Die Box meldet seit über 30 s, dass es weniger nimmt als
        sein Angebot (``below_offer_since_ts``). Ein volles Auto ist derselbe Fall mit 0 W. Ohne frische Messung oder
        eindeutige Angaben 0: Dann gilt die Anfrage."""
        p = punkte.get(cid) or []
        d = [x for x in (native or {}).get("wb_details") or () if isinstance(x, dict) and x.get("id") == cid]
        alter = runtime_input_age_s(p[0].get("below_offer_since_ts"), jetzt) if len(p) == 1 else None
        if ist is None or len(d) != 1 or alter is None or alter <= 30.0:
            return 0.0
        return max(0.0, wallbox_possible_power(cfg, intent, dict(native, wb_details=d)) - ist)

    def eigenes_recht(cid):
        """Eine Box, die wie „PV-Kurve ruhig“ lädt, übernimmt kein Akkurecht aus der Gruppenabsicht.

        Die Absicht des Wallbox-Managers gilt für die Gruppe; laden alle Boxen so, meldet sie ohnehin keine Stützung.
        Das Pre-Dump-Zusatzrecht setzt der Kern für angemeldete Boxen selbst (``_vorab_anteil``)."""
        return box_modus(cid) != k.PV_KURVE_MODUS
    result = []
    frisch = intent_age is not None and intent_age <= 60.0
    request = intent.get("battery_request") if frisch else None
    # Über wbminSoC meldet der Wallbox-Manager das freigegebene Netz als „release“ mit „grid_allowed_mode“, darunter als
    # „hold_discharge“. Beides ist dasselbe gewollte Netzladen (R-SP-12). Ein gültiger Pre-Dump geht über wbminSoC vor.
    netzladen = bool(request == "hold_discharge" and (intent.get("scheduled_slot_active")
        or intent.get("price_plan_storage_protect") or intent.get("reason") in
        ("slot_grid_storage_protection", "price_plan_storage_protection"))
        or request == "release" and intent.get("reason") == "grid_allowed_mode"
        and _vorab(dict(plan or {}, _vorab_revision="-"), cfg, live, jetzt, ())[0] is None)
    # Not-Aus sperrt alle Ladepunkte sofort; der Wallbox-Manager schreibt im Not-Aus keine neue Absicht, nur seinen
    # Status mit dem Not-Aus-Kennzeichen.
    gesperrt = (not frisch or intent.get("wb_mode_active") == 0 or any(intent.get(key) is True for key in
        ("manual_pause", "bev_full_blocked", "battery_departure_blocked"))
        or isinstance(native, dict) and native.get("emergency_stop_active") is True)
    # Anfrage aller Ladepunkte aus derselben Funktion wie im alten Regler (Summe der aktiven Boxen, Fallback aus
    # Höchststrom und Phasen); ohne angestecktes Fahrzeug fragt keine Box an, wie ``wb_car_present`` dort.
    angesteckt = any(intent.get(key) for key in ("active", "car_active", "connected", "plugged"))
    moeglich = wallbox_possible_power(cfg, intent, native) if angesteckt else 0
    def box(art, cid, item):
        messwert = _messwert(item["values"]["power_w"], item["source"] or "unbekannt",
                             item["sample_ts"], item["valid"])
        ist = messwert.zahl(jetzt, 0, k.LEISTUNG_MAX_W)
        # Die Anfrage ist Gerätefähigkeit, keine Messung: Sie bleibt bei unbekannter Boxmessung erhalten wie im alten
        # Regler; was dann frei wird, entscheiden Rahmen und Akkuanteil im Kern (unbekannte Boxleistung ohne Akkuanteil).
        anfrage = moeglich
        # Akkurecht und Klasse je Box aus ihrem eigenen Modus: Eine Box, die wie „PV-Kurve
        # ruhig“ lädt, liest die Korridorklasse der Absicht, die übrigen die Klasse der Gruppe wie bisher. Fehlt die
        # Korridorklasse (älterer Wallbox-Dienst), gilt die Gruppenklasse wie bisher; sie gibt ohne eigenes Recht der
        # Box nicht mehr frei als heute.
        modus = box_modus(cid)
        kurvenartig = modus == k.PV_KURVE_MODUS
        # Nur die frische Messung belegt eine laufende Box; nach der Messfrist gilt sie wie ohne Box.
        return k.Verbraucher(art, messwert, art != "wallbox_nativ",
            ist is not None and ist > k.LADEBELEG_W, anfrage, CONSUMER_MIN_W["wallbox"],
            # „Grundladung stabil“ trägt der Akku auch ohne Entlastungswunsch der Gruppe („none“); Boden, Reserve und
            # Speicher-Veto gelten wie bei jedem Recht.
            (request == "allow_discharge" or request == "none" and modus == k.GRUNDLADUNG_MODUS)
            and intent.get("battery_support_authorized") is not False
            and eigenes_recht(cid) if request is not None else None,
            intent.get("effective_wb_floor_soc", intent.get("wbminsoc", cfg.get("wbminsoc"))),
            _box_kappe(intent), intent.get("curve_corridor_class", intent.get("curve_support_class"))
            if kurvenartig else intent.get("curve_support_class"),
            intent.get("pv_only_authorized_w", intent.get("pv_only_allowed_w")), netzladen, gesperrt,
            beobachtet=beobachtet(cid), modus=modus, ungenutzt_w=ungenutzt_w(cid, ist))
    for cid, item in power["points"].items():
        art = "wallbox_nativ" if item["role"] == "native_separate" else "wallbox_extern"
        result.append(box(art, cid, item))
    if len(result) > 1:
        gesamt = sum(v.leistung.wert or 0 for v in result)
        result = [replace(v, anfrage_w=(v.anfrage_w * (v.leistung.wert or 0) / gesamt
            if gesamt > 0 and _zahl(v.anfrage_w) else v.anfrage_w if i == 0 else 0))
            for i, v in enumerate(result)]
    automatik_aus = str(cfg.get("auto_mode", 1)).strip().lower() in ("0", "false", "no", "off", "nein", "aus")
    for art, prefix, feld, bekannt, vorhanden in (
        ("waermepumpe", "Heatpump", "Heatpump_Power", "Heatpump_Power_Known",
            str(cfg.get("luxtronik", "")).strip().lower() in ("1", "true", "yes", "on")
            or str(cfg.get("wp_type", "")).strip() in ("0", "1", "3", "4", "5", "6", "7")),
        ("heizstab", "Heater", "Heizstab_Power", "Heater_Power_Known",
            "Heizstab_Power" in live or cfg.get("heizstab"))):
        # Nach Nutzer-Aus bleibt die physische Restlast im Hausmesspunkt.
        if not vorhanden or automatik_aus or art == "heizstab" and not heater_automatic(cfg, plan, jetzt):
            continue
        messung = _messwert(live.get(feld, live.get("WP_Power") if art == "waermepumpe" else None),
            "live:" + feld, live.get("_ts") if art == "waermepumpe"
                and str(cfg.get("wp_type", "")).strip() == "6" else live.get(prefix + "_Evidence_TS"),
            live.get(bekannt) is True)
        if art == "heizstab":
            # Der Heizstab-Dienst misst alle 15 s; seine Messung gilt zwei Messtakte (siehe HEIZSTAB_FRIST_S).
            messung = replace(messung, frist_s=k.HEIZSTAB_FRIST_S)
        wert = messung.zahl(jetzt, 0, k.LEISTUNG_MAX_W)
        laeuft = (live.get("Heatpump_Compressor_Running") is True
            if art == "waermepumpe" and live.get("Heatpump_Compressor_Observation_Valid") is True
            else wert is not None and wert >= (500 if art == "waermepumpe" else 1))
        if art == "heizstab" and wert == 0 and live.get("Heater_Output_On") is True:
            # Eingeschaltet ohne Last (Thermostat offen): Der Ausgang steht laut frischer Rückmeldung des
            # Heizstab-Dienstes an, die Messung zeigt 0 W. Er läuft mit 0 W (Pegel), nicht als stehender Heizstab.
            laeuft = True
        start_w = live.get(prefix + "_Start_Request_W")
        # Ein gültiges Startangebot ist keine Leistungsmessung. Beide Verträge
        # bleiben getrennt: unbekannte Istleistung bleibt unverändert im Haus.
        anfrage_w = max(wert or 0, start_w) if _zahl(start_w) else wert
        # Ohne eigenen Akkuvertrag (R-WP-01): Die Akkuüberbrückung der WP zählt im Kern nur mit (Hauslast).
        # Der Heizstab startet ab derselben Schwelle wie im Heizstab-Dienst (Relais: Nennleistung, sonst
        # Mindestüberschuss), kein Teilangebot darunter.
        v = k.Verbraucher(art, messung, True, laeuft, anfrage_w,
            CONSUMER_MIN_W["heatpump"] if art == "waermepumpe" else heizstab_startschwelle_w(cfg), boden_pct=0.0,
            gesperrt=art == "waermepumpe" and live.get("Heatpump_Pause_Active") is True)
        if art == "waermepumpe":
            deckel_w = v.watt(jetzt)
            v = replace(v, leistung=replace(messung, wert=None, gueltig=False,
                    grund="fehlend oder abgelaufen") if deckel_w is None else
                    replace(messung, grund="überbrückt") if wert is None else messung,
                laeuft=deckel_w is not None and (live.get("Heatpump_Compressor_Running") is True
                    if live.get("Heatpump_Compressor_Observation_Valid") is True else deckel_w >= 500))
            # Bei der Luxtronik (Typ 0) ist die Warmwasser-Timerabsicht die Grundstellung am Gerät; die WP
            # startet sie über die eigene Hysterese. Eine stehende WP bekommt dafür kein Startangebot, wie im alten
            # Regler, dessen PV-Pfad die Timerklassen nicht als Wärmebedarf führt. Andere WP-Typen starten den Timer
            # über das Budget-Starttor und behalten die Anfrage; die Messung bleibt in jedem Fall Hauslast.
            if (not v.laeuft and str(cfg.get("wp_type", "")).strip() == "0"
                    and str(live.get("Heatpump_Start_Demand_Class") or "").strip().casefold()
                    in ("ww_timer_comfort", "ww_timer_eco")):
                v = replace(v, anfrage_w=wert)
        result.append(v)
    return tuple(_waerme_senke(v, cfg, energy_decision or {}, jetzt, live) if v.art == "waermepumpe"
        else v for v in result)


def _waerme_senke(v, cfg, record, jetzt, live):
    decision = record.get("decision") or {}
    if decision.get("predump_heatpump_active") is True:
        return v  # Pre-Dump bleibt im eigenen Wärmepfad.
    request = decision.get("heat_tariff_shift") or {}
    window = tariff_window(cfg, jetzt)
    ts, ende = request.get("ts"), request.get("valid_until_ts")
    frist, revision = None, request.get("intent_revision")
    if (cfg.get("heat_tariff_shift_mode") == "active" and request.get("mode") == "active"
            and (request.get("active") is True or request.get("would_start") is True)
            and _zahl(ts) and 0 <= jetzt-ts <= 30 and _zahl(ende)
            and isinstance(revision, str) and revision
            and window["valid"] and (request.get("window") or {}).get("revision") == window["revision"]):
        frist = min(ende, window["end_ts"])
    elif grid_boost_active(cfg, record, jetzt):
        frist, revision = float(record["ts"]) + 45, "heatpump_grid_boost"
    evidence_ts = live.get("Heatpump_Evidence_TS")
    if (frist is None or not jetzt < frist
            or not _zahl(evidence_ts) or not 0 <= jetzt-evidence_ts <= k.UEBERBRUECKUNG_S
            or v.watt(jetzt) is None):
        return v
    return replace(v, netzgedeckt=True, frist_s=frist, intent_revision=revision,
                   akku_freigabe=False)


def _box_kappe(intent):
    """Akkukappe der Box: nur der weich auslaufende Taperrahmen nahe wbminSoC.

    Der volle Pullrahmen des Wallbox-Managers ist im bisherigen Regler ein Mindestrahmen für Start und Lauf, keine
    Kappe. Er rechnet den Entladespielraum aus der gemessenen Akkuleistung nach und steht auf 0 W, sobald der Akku
    die Zielentladung erreicht; als Kappe gelesen schloss er dann die Entladegrenze und öffnete sie einen Takt später
    wieder. Den Spielraum rechnet der Kern selbst (Entladerahmen minus Hausbedarf)."""
    wert = (intent.get("wbminsoc_discharge_taper_limit_w")
            if intent.get("wbminsoc_discharge_taper_active") is True else None)
    return wert if _zahl(wert) and wert >= 0 else None


def _wp_getrennt(live, cfg, kern_vorzustand, jetzt, ts):
    """Leistung der Wärmepumpe mit eigenem Zähler, die im Hauswert fehlt: (Watt, Messzeit) oder None.

    Fehlt die Messung, gilt der letzte gültige Wert bis 60 s nach seiner Messzeit; eine gültige Null gilt sofort."""
    wert = live.get("WP_Power")
    if _zahl(wert):
        if live.get("Home_Includes_WP") is not False:
            return None
        zeit = ts if str(cfg.get("wp_type", "")).strip() == "6" else live.get("Heatpump_Evidence_TS")
        return max(0.0, float(wert)), zeit if _zahl(zeit) else jetzt
    alt = kern_vorzustand.wp_getrennt if kern_vorzustand is not None else None
    return alt if alt and 0 <= jetzt - alt[1] <= k.UEBERBRUECKUNG_S else None


def _wallbox_auftrag(verbraucher, intent, jetzt, hand_wirksam, vorzustand):
    if hand_wirksam:
        return None
    if not any(v.netzladen_gewollt and v.laeuft and not v.gesperrt for v in verbraucher):
        return None
    ts = safe_float(intent.get("ts"), float("nan"))
    quelle = WALLBOX_QUELLENPRAEFIX + " gewolltes Netzladen"
    vorher = vorzustand.optimierung.vorgabe[1] if vorzustand and vorzustand.optimierung else None
    beginn = (vorher.beginn_s if isinstance(vorher, k.Auftrag) and vorher.modus == "HALTEN"
        and vorher.quelle == quelle and vorher.ende_s >= jetzt else ts)
    return k.Auftrag("HALTEN", beginn, ts + 60, quelle)


def eingang_bauen(uebergabe, quellen_vorzustand=None, kern_vorzustand=None):
    return eingang_und_quellen_bauen(uebergabe, quellen_vorzustand, kern_vorzustand)[0]


def eingang_und_quellen_bauen(uebergabe, quellen_vorzustand=None, kern_vorzustand=None):
    e = uebergabe.eingaenge
    live, plan, cfg, native, intent, manual, ergebnis, probe = map(auftauen,
        (e.live, e.plan, e.cfg, e.wb_native, e.wb_intent, e.manual, uebergabe.ergebnis, e.zeitprobe))
    jetzt = e.start
    # R-WB-27 einmal am Eingang, wie im Produktpfad.
    native = belege_am_eingang(native, intent)
    # Anfrage und Rechte behalten die konfigurierten Verbraucher. Der bestehende
    # Ausfallfilter bereinigt nur die übrige Regelungssicht; der Messleser lehnt
    # abgelaufene Erzeugerwerte weiterhin selbst ab.
    verbraucher_cfg_basis, verbraucher_intent, verbraucher_native = cfg, intent, native
    # C09: Datenausfall aus der eigenen Aufnahme (gemeinsamer Leser, eigenes Gedächtnis), nicht aus dem Produkt;
    # ohne Aufnahme (Aufrufer außerhalb des Dienstes) derselbe Leser ohne Vorzustand.
    outage = auftauen(e.ausfall) or None
    if outage is None or outage.get("aufnahmefehler") is True:
        outage = wallbox_data_outage_context(cfg, intent, native, jetzt)
    cfg, intent, native = storage_inputs_without_failed_wallboxes(cfg, intent, native, outage)
    model = LiveDataSnapshot.from_dict(live, now_s=jetzt)
    cfg = effective_power_limit_cfg(cfg, model.raw, now_s=jetzt)
    ts = live.get("_ts")
    ts = ts if _zahl(ts) and ts > 0 else None
    reserve = live_ep_reserve_details(cfg, live)
    maximum = _leistungsgrenze(cfg, live, "charge", jetzt)
    entladen = _leistungsgrenze(cfg, live, "discharge", jetzt)
    zeit_ok = (probe.get("valid") is True and _zahl(probe.get("wall_ts"))
        and abs(probe["wall_ts"] - jetzt) <= k.UHR_ABWEICHUNG_S
        and _zahl(probe.get("monotonic_ts")) and probe.get("boot_id") and probe.get("process_epoch"))
    zeitbasis = (str(probe["boot_id"])+":"+str(probe["process_epoch"])) if zeit_ok else ""
    monoton = probe['monotonic_ts'] if zeit_ok else float('nan')
    quelle = auftauen(e.vorhalt)
    lade_ok = (model.soc_valid and model.grid_valid and model.battery_valid
        and model.plausibility.get("sample_valid") is True and live.get("Power_Decision_Usable") is not False)
    hand_wirksam = _hand_wirksam(manual, cfg, model.soc, maximum.wert, jetzt, plan, lade_ok)
    vorhalt, context = _vorhalt(quelle, cfg, live, plan, hand_wirksam, jetzt, monoton, zeitbasis,
        e.regelung_an, entladen.wert, kern_vorzustand)
    marker = None
    sonder = [marker] if marker else []
    if quelle.get("fehler"):
        sonder.append("Vorhaltung: Schattenaufnahme fehlgeschlagen")
    if quelle["contract"]["mode"] == 2 and vorhalt.kapazitaet_wh is None:
        sonder.append("Vorhaltung: Kapazität unbekannt")
    # Direktvermarktung bewertet der Kern selbst aus der gebundenen Lage (kein Produktzustand als Eingang).
    for name, status in auftauen(e.funktionsstatus).items():
        if name not in ("Unwetter", "Wärme-Tarif", "Pre-Dump", "Vorhaltung", "Preis-Boost", "Direktvermarktung",
                        "Lastspitzen") and (
                status.get("angefordert") is True or status.get("wirksam") is True):
            sonder.append(name)
    # Konfiguriert allein erzeugt keinen Marker. Lastspitzen rechnet der Kern aus der eigenen Aufnahme.
    spitze, spitzen_auftrag, spitzen_hinweis = _spitze(auftauen(e.spitze), jetzt)
    if spitzen_hinweis:
        sonder.append(spitzen_hinweis)
    lastkappe, last_hinweis = _lastkappe(auftauen(e.last))
    if last_hinweis:
        sonder.append(last_hinweis)
    haus_quelle ="Bilanz" if model.plausibility.get("home_independent") is False or "balance" in model.plausibility.get("home_source", "").lower() else model.plausibility.get("home_source", "live")
    hauswert = model.home_w
    if live.get("Home_Includes_WP") is True:
        # Der gemeinsame Erzeuger kann die separat geführte WP aus Home
        # entfernt haben. Der Kern führt keine zweite WP-Senke: Gesamtmessung
        # erhalten, damit die physische Last weiterhin genau einmal zählt.
        hauswert = control_home_power_w(dict(Home_Power=live.get("Home_Power_Raw"),
                                            Home_Power_Valid=model.home_valid))
    # Eigener Zähler der WP: Der Hauswert enthält sie nicht. Der Kern rechnet sie
    # wie in der anderen Messlage als Hauslast, auch hier genau einmal.
    wp_getrennt = _wp_getrennt(live, cfg, kern_vorzustand, jetzt, ts)
    if wp_getrennt and hauswert is not None:
        hauswert += wp_getrennt[0]
    reserve_ts = live.get("ep_reserve_observed_at_s", ts)
    house_fuse = auftauen(e.house_fuse)
    verbraucher_quelle = auftauen(e.verbraucher)
    verbraucher_cfg = dict(verbraucher_cfg_basis, **verbraucher_quelle["cfg"])
    verbraucher = _verbraucher(live, verbraucher_native, verbraucher_cfg, verbraucher_intent,
        jetzt, auftauen(e.energy_decision), plan)
    # Ein vom Produkt projizierter Pre-Dump-Boden ist kein normales Recht.
    # Der Kern setzt seinen eigenen Zielboden erst aus dem eigenen Auftrag. Gelesen wird aus
    # derselben Sicht wie die Verbraucher, sonst gäbe ein Datenausfall den Pre-Dump-Boden frei.
    if (verbraucher_intent.get("predump_wallbox_active") is True
            or verbraucher_intent.get("reason") == "predump_wallbox_consumer"):
        normalboden = verbraucher_intent.get("wbminsoc")
        if normalboden is None:
            normalboden = verbraucher_cfg.get("wbminsoc")
        verbraucher = tuple(replace(v, boden_pct=normalboden)
            if v.art.startswith("wallbox_") else v for v in verbraucher)
    auftrag, marker = _auftrag(manual, ergebnis, cfg, model.soc, maximum.wert, jetzt, plan, lade_ok,
        vorhalt=vorhalt, context=context, quelle=quelle, hand_wirksam=hand_wirksam, plan_revision=e.plan_revision,
        live=live, verbraucher=verbraucher, intent=verbraucher_intent, kern_vorzustand=kern_vorzustand,
        dv=auftauen(e.dv), platz=auftauen(e.platz), platz_messung=bool(model.pv_valid and model.grid_valid))
    if marker:
        sonder.append(marker)
    # V03: Der Netzrückfall kommt aus der vor der Entscheidung gebundenen Aufnahme (dieselben Leser wie der
    # Produktpfad, kein Produktergebnis); Warteuhr und laufenden Rückfall führt der Kern selbst.
    if auftrag and auftrag.modus == "VORAB" and cfg_bool(cfg, "predump_enable", True):
        rueckfall, hinweis = _netzrueckfall(auftauen(e.vorab_netz))
        if hinweis:
            sonder.append(hinweis)
        if rueckfall is not None:
            auftrag = replace(auftrag, netzrueckfall=rueckfall)
    if auftrag is None and spitzen_auftrag is not None and quelle.get("hard_owner") is False:
        # L03: Nachladen des Puffers nur ohne anderen Auftrag (nachrangig) und wie Markt, Unwetter und Vorhaltung
        # nicht, solange ein externer Besitzer die harte Einspeisegrenze hält oder der Besitzer unbekannt ist.
        auftrag = spitzen_auftrag
    if auftrag and auftrag.modus == "VORAB":
        angemeldet = _vorab_teilnehmer(plan, cfg, live, jetzt, verbraucher, auftrag.ziel_pct)[0]
        verbraucher = tuple(replace(v, vorab_angemeldet=v in angemeldet) for v in verbraucher)
    # Haltezone aus derselben Sicht wie die Verbraucher: Behält eine ausgefallene Box
    # Anfrage und Rechte, behält sie auch die Haltezone (sonst gäbe der Datenausfall
    # Akkubudget frei).
    zone_intent = verbraucher_intent
    alter = runtime_input_age_s(safe_float(zone_intent.get("ts"), 0.0), jetzt)
    zone = k.HaltezonenEingang(eligible=bool(alter is not None and alter <= 60
        and zone_intent.get("wb_control_mode") == 10 and not zone_intent.get("external_wallbox_manager")
        and not any(zone_intent.get(key) for key in ("manual_pause", "bev_full_blocked", "battery_departure_active",
            "wbminsoc_runtime_raise_active", "price_opt_active", "scheduled_slot_active",
            "price_boost_active"))
        # C03: Am eigenen Pre-Dump-Ziel (Bodenhalt) keine Haltezone, wie der Wallbox-Stopp des Produkts.
        and not (kern_vorzustand is not None and kern_vorzustand.vorab_latch is not None)),
        mode=_anlagenmodus(zone_intent, jetzt),
        hysterese_pct=zone_intent.get("wb_soc_hysterese_pct", verbraucher_cfg.get("wb_soc_hysterese_pct",
            verbraucher_cfg.get("wb_hysterese_pct"))),
        neustart_pct=verbraucher_cfg.get("wb_target_restart_above_wbminsoc_pct", 2.0))
    domains = wallbox_actual_power_snapshot(live, verbraucher_native, now_s=jetzt, cfg=verbraucher_cfg,
        external_types=_wallbox_slot_types(verbraucher_cfg, frische_absicht(verbraucher_intent, jetzt)))
    native_w = domains["native_managed_w"]
    native_stamps = [p["sample_ts"] for p in domains["points"].values()
                     if p["role"] == "native_separate" and p["valid"]]
    if native_w is None and not any(v.art == "wallbox_nativ" for v in verbraucher):
        # Ohne nativen Verbraucher kann die getrennte Anlagenmessung als
        # feste Last stehen bleiben. Sie ist kein Ladepunktbeleg.
        native_anlage = _messwert(domains["live_w"], domains["live_source"], domains["live_sample_ts"],
                                domains["live_evidence_valid"])
    else:
        native_anlage = _messwert(native_w, "native_point_measurements",
                                min(native_stamps, default=ts), native_w is not None)
    nativ_w = native_anlage.zahl(jetzt, 0, k.LEISTUNG_MAX_W)
    # Dieselben vorhandenen Messwertverträge wie im Kern; keine zweite Wertregel.
    pv_messwert = _messwert(model.pv_w, "live:PV", ts, model.pv_valid)
    netz_messwert = _messwert(model.grid_w, "live:Netz", ts, model.grid_valid)
    akku_messwert = _messwert(model.battery_w, "live:Akku", ts, model.battery_valid)
    leistungsdaten_gueltig = all(w.zahl(jetzt, unten, k.LEISTUNG_MAX_W) is not None
        for w, unten in ((pv_messwert, 0), (netz_messwert, -k.LEISTUNG_MAX_W),
                         (akku_messwert, -k.LEISTUNG_MAX_W)))
    kurve = _kurve(plan, cfg, live, jetzt)
    # Dieselben eingefrorenen Eingänge wie der Kern; kein zweiter Rohsatz.
    quellen = schatten_quellen(cfg, live, haus_w=hauswert,
        nativ_w=nativ_w, kurve=kurve, max_laden_w=maximum.wert,
        leistungsdaten_gueltig=leistungsdaten_gueltig,
        vorzustand=quellen_vorzustand, jetzt_s=jetzt)
    fahrzeug = live.get("managed_vehicle_phases")
    fahrzeug = fahrzeug if isinstance(fahrzeug, dict) else {}
    fahrzeugwerte = fahrzeug.get("phase_w")
    fahrzeugwerte = fahrzeugwerte if isinstance(fahrzeugwerte, (tuple, list)) else ()
    return k.Eingang(jetzt_s=jetzt, monoton_s=probe["monotonic_ts"] if zeit_ok else float("nan"),
        zeitbasis=(str(probe["boot_id"]) + ":" + str(probe["process_epoch"])) if zeit_ok else "",
        messzeit_s=ts, soc=_messwert(model.soc, "live:SOC", ts, model.soc_valid),
        notstrom=_messwert(storage_emergency_status(live), "live:Notstrom", ts),
        pv=pv_messwert,
        haus=_messwert(hauswert, haus_quelle, ts, model.home_valid),
        netz=netz_messwert,
        akku=akku_messwert,
        max_laden=maximum, max_entladen=entladen,
        eigene_reserve=_messwert(effective_ep_reserve_pct(cfg, {}, default=8.0), "config", jetzt),
        geraetereserve=_messwert(reserve["effective_pct"], reserve["source"] or "Gerätereserve unbekannt", reserve_ts),
        anschluss_a=_messwert(_konfigzahl(house_fuse.get("effective")),
            "config:" + str(house_fuse.get("source", "unbekannt")), jetzt,
            house_fuse.get("source") not in (None, "invalid", "none")),
        anschluss_phasen=tuple(_messwert(live.get(key), "live:PM:" + key, ts,
            live.get("grid_pm_available") is not False and live.get("Grid_PM_Available") is not False)
            for key in ("grid_p1", "grid_p2", "grid_p3")),
        akku_phasen=(1 if live.get("pvi_ac_max_phase_count_valid") is True
            and type(live.get("pvi_ac_max_phase_count")) in (int, float)
            and live.get("pvi_ac_max_phase_count") == 1 else 3),
        fahrzeug_phasen=tuple(_messwert(w, "Wallbox-Manager:PM-Anteil", fahrzeug.get("ts"))
            for w in fahrzeugwerte),
        anschluss_abstand_a=max(0.0, safe_float(cfg.get("grid_max_reserve_amp"), 2.0)),
        regelung_an=e.regelung_an, rscp_fehler=e.rscp_fehler,
        verbraucher=verbraucher, native_anlage=native_anlage, wp_getrennt=wp_getrennt, haltezone=zone, kurve=kurve,
        vorhalt=vorhalt,
        auftrag=auftrag, sonderfunktion="; ".join(sonder) or None,
        einspeise_ladebedarf=k.Messwert(quellen.bedarf_w, quellen.bedarf_w is not None,
            'gemeinsame Druckrechnung:' + quellen.revision, quellen.zeit_s, quellen.grund),
        quellen_ladekappe=(_messwert(quellen.ladekappe_w, 'DC-only, gebundener Quellensplit',
            quellen.zeit_s, quellen.quellen['gueltig'])
            if quellen.ladekappe_angefordert else None),
        kurvenformung=_kurvenformung(auftauen(e.dv), cfg), spitze=spitze, last=lastkappe), quellen


def _spitze(s, jetzt):
    """L01–L03: Lastspitzen aus der gebundenen Aufnahme (gemeinsamer Intervallplaner, eigenes Gedächtnis).

    Rückgabe (Kappe/Puffer oder None, Netzladeauftrag oder None, Hinweis oder None). Ohne Aufnahme (Aufrufer
    außerhalb des Dienstes) keine Wirkung; ein Aufnahmefehler oder ein unbekannter Kandidat bleibt Fehlstelle."""
    if not s:
        return None, None, None
    if s.get("aufnahmefehler") is True or s.get("aktiv") not in (True, False):
        return None, None, "Lastspitzen: Aufnahme fehlt"
    klasse = s.get("klasse")
    if s["aktiv"] is False or klasse in (None, "release", "observe", "idle"):
        return None, None, None
    if klasse == "active_cap" and _zahl(s.get("ziel_w")):
        return k.Spitze("active_cap", float(s["ziel_w"])), None, None
    if klasse == "reserve_hold":
        return k.Spitze("reserve_hold"), None, None
    if klasse == "grid_recharge" and all(_zahl(s.get(key)) for key in ("lade_w", "puffer_pct", "ende_s")):
        # Nachladen des Puffers aus dem Netz innerhalb der Viertelstunde: derselbe Netzladeweg wie Markt und Unwetter.
        return None, k.Auftrag("NETZLADEN", jetzt, float(s["ende_s"]), k.SPITZE_NACHLADEN_QUELLE, float(s["lade_w"]),
            float(s["puffer_pct"])), None
    return None, None, "Lastspitzen: " + str(klasse)[:30]


def _lastkappe(l):
    """T06: geplante externe Last aus der gebundenen Aufnahme; (Kappe oder None, Hinweis oder None)."""
    if not l:
        return None, None
    if l.get("aufnahmefehler") is True or l.get("aktiv") not in (True, False):
        return None, "Geplante Last: Aufnahme fehlt"
    if l["aktiv"] is False:
        return None, None
    if l.get("klasse") == "halten":
        return k.Lastkappe("halten"), None
    if l.get("klasse") == "stuetzen" and _zahl(l.get("kappe_w")):
        return k.Lastkappe("stuetzen", float(l["kappe_w"])), None
    return None, "Geplante Last: " + str(l.get("klasse"))[:30]


def _kurvenformung(dv, cfg):
    """D09: Preiskurve und Ladereservierung der Direktvermarktung aus der gebundenen Lage, sonst keine Formung."""
    f = dv.get("kurvenformung") if dv.get("aktiv") is True and cfg_bool(cfg, "direct_marketing_enable", False) else None
    if not isinstance(f, dict) or not (_zahl(f.get("preis_w")) or _zahl(f.get("reservierung_w"))):
        return None
    return k.Kurvenformung(float(f["preis_w"]) if _zahl(f.get("preis_w")) else None,
        float(f["reservierung_w"]) if _zahl(f.get("reservierung_w")) else None,
        float(f["importwaechter_w"]) if _zahl(f.get("importwaechter_w")) else 80.0)
