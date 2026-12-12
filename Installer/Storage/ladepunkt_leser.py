"""Bestehende reine Einzelmessverträge; keine Wallbox-Steuerung."""
import math
from typing import Any, Dict, Optional
try:
    from Installer.data_models import (live_power_plausibility, published_measurement_valid,
        wallbox_type_is_e3dc, E3DC_WALLBOX_TYPES, STATUS_STALE_DEFAULT_S,
        wallbox_slot_measurement, read_wallbox_measurement, LIVE_SAMPLE_MAX_AGE_S)
    from Installer.Wallbox.modes import MODE_OFF, normalize_wb_mode, controller_mode
except ModuleNotFoundError:
    from data_models import (live_power_plausibility, published_measurement_valid,
        wallbox_type_is_e3dc, E3DC_WALLBOX_TYPES, STATUS_STALE_DEFAULT_S,
        wallbox_slot_measurement, read_wallbox_measurement, LIVE_SAMPLE_MAX_AGE_S)
    from Wallbox.modes import MODE_OFF, normalize_wb_mode, controller_mode
from .leistungsleser import safe_float, safe_int

WALLBOX_STATUS_SAMPLE_MAX_AGE_S = LIVE_SAMPLE_MAX_AGE_S
# Zyklusinterne Ergänzung fehlender Boxdetails nach R-WB-27, nur am Eingang gesetzt.
VEROEFFENTLICHTE_BELEGE = "_veroeffentlichte_belege"
# Frist der Manager-Absicht für Boxtyp und Ladepunkte (W5): eine ältere bestimmt nichts.
ABSICHT_FRIST_S = 60.0
AUSGESCHALTETE_BOX_TYPEN = frozenset(("none", "off", "aus", "disabled", "0", "false", "no", "nein",
    "deaktiviert", "keine", "keine_wallbox", "no_wallbox", "-1"))


def native_total_power_w(wb_native: Optional[Dict[str, Any]], *, now_s=None, cfg=None, intent=None) -> Optional[float]:
    """Summe der gebundenen verwalteten Punkte, niemals die EMS-Anlagensumme."""
    import time
    wb_native = wb_native or {}
    jetzt = time.time() if now_s is None else now_s
    types = _wallbox_slot_types(cfg, frische_absicht(intent, jetzt))
    points = read_storage_wallbox_points(wb_native, cfg, intent, jetzt, types=types)
    return _point_sum(points) if _wallbox_topology_known(wb_native, types, cfg) and not wb_native.get("missing_external_measurement") else None


def cfg_bool(cfg: Dict[str, Any], key: str, default: bool = False) -> bool:
    raw = cfg.get(key, default)
    if isinstance(raw, bool):
        return raw
    return str(raw).strip().lower() in ("1", "true", "yes", "on", "ja", "ein")


def runtime_input_age_s(timestamp: Any, now_s: float) -> Optional[float]:
    """Alter gelesener Laufzeitdaten; bis 2 s Vorlauf nach ms-Normalisierung.

    Ein Erzeuger kann zwischen Zyklusbeginn und Dateilesen publizieren.
    Größerer Vorlauf, fehlende und nicht endliche Zeitstempel sind ungültig.
    Frischeobergrenzen und interne Regleruhren bestimmt weiterhin der Aufrufer.
    """
    if type(timestamp) not in (int, float) or type(now_s) not in (int, float):
        return None
    stamp, now = float(timestamp), float(now_s)
    if not math.isfinite(stamp) or not math.isfinite(now) or stamp <= 0.0:
        return None
    if stamp > 100_000_000_000.0:
        stamp /= 1000.0
    age_s = now - stamp
    return max(0.0, age_s) if age_s >= -2.0 else None


def frische_absicht(intent, jetzt):
    """Die Absicht des Wallbox-Managers, solange sie höchstens 60 s alt ist, sonst leer.

    Ein Leser für die Frage, ob die Absicht noch gilt: Eine ältere Absicht bestimmt
    weder Boxtyp noch Ladepunkte; ohne gültigen Zeitstempel gilt sie als alt.
    """
    intent = intent if isinstance(intent, dict) else {}
    alter = runtime_input_age_s(safe_float(intent.get("ts"), 0.0), jetzt)
    return intent if alter is not None and alter <= ABSICHT_FRIST_S else {}


def live_with_managed_vehicle_phases(live, intent, now_s):
    """Derselbe frische Fahrzeuganteil für Netzladeregler und Vorschau."""
    age = runtime_input_age_s(safe_float(intent.get("ts"), 0.0), now_s)
    return dict(live, managed_vehicle_phases=(intent.get("managed_vehicle_phases")
        if age is not None and age <= 60.0 else None))


def _wallbox_status_sample_fresh(
    status: Dict[str, Any],
    *,
    now_s: float,
    max_age_s: float,
) -> bool:
    """Prüft native Leistungsbelege ohne Legacy-Default auf "gültig"."""

    if not isinstance(status, dict):
        return False
    published = published_measurement_valid(status, now_s, max_age_s)
    if published is not None:
        return published
    sample_ts = status.get("driver_status_last_sample_ts")
    if type(sample_ts) not in (int, float) or not math.isfinite(float(sample_ts)):
        return False
    sample_value = float(sample_ts)
    # Die zentrale Altersprüfung normalisiert genau einmal.
    return bool(
        status.get("driver_status_valid") is True
        and status.get("driver_status_stale") is False
        and status.get("driver_status_degraded") is False
        and status.get("driver_status_glitch") is False
        and status.get("driver_status_plausible") is True
        and sample_value > 0.0
        and math.isfinite(float(now_s))
        and math.isfinite(float(max_age_s))
        and float(max_age_s) > 0.0
        and ((_input_age_s := runtime_input_age_s(sample_value, float(now_s))) is not None and _input_age_s <= float(max_age_s))
    )


def wallbox_data_outage_context(cfg, intent, native, now_s, previous=None):
    """Bewertet jeden externen Messpunkt, ohne Last oder Freigaben zu erfinden."""
    previous = previous or {}
    rows = {safe_int(r.get("wb_id"), 0): r for r in intent.get("car_energy_needs", []) if isinstance(r, dict)}
    details = {safe_int(d.get("id"), 0): d for d in native.get("wb_details", []) if isinstance(d, dict)}
    prior = {p.get("id"): p for p in previous.get("points", []) if isinstance(p, dict)}
    points = []
    vehicle_present = dict(previous.get("vehicle_present") or {})
    if "wb_native_enable" in cfg and not cfg_bool(cfg, "wb_native_enable", False):
        return {"active": False, "points": []}
    for cid, measurement in read_storage_wallbox_points(native, cfg, intent, now_s).items():
        row, detail = rows.get(cid), details.get(cid, {})
        observation = measurement
        power = measurement["values"]["power_w"]
        valid = measurement["valid"]
        status_fresh = bool(detail.get("driver_status_valid") is True
            and not any(detail.get(k) is True for k in ("driver_status_stale", "driver_status_degraded", "driver_status_glitch"))
            and (age := runtime_input_age_s(detail.get("driver_status_last_sample_ts"), now_s)) is not None
            and age <= 10)
        intent_age = runtime_input_age_s(intent.get("ts"), now_s)
        row_fresh = bool(row is not None and intent_age is not None and intent_age <= 60)
        if status_fresh and detail.get("plug") is False or row_fresh and row.get("connected") is False:
            vehicle_present[str(cid)] = False
        elif (status_fresh and detail.get("plug") is True or row_fresh and row.get("connected") is True
              or valid and power >= 500):
            vehicle_present[str(cid)] = True
        if valid:
            continue
        # Diagnose enthält nur bekannte neutrale Codes, niemals URLs oder Fahrzeugdaten.
        raw_reason = str(observation.get("reason") or detail.get("driver_status_reason") or "")
        allowed = {"openwb_tls_required", "openwb_pin_changed", "openwb_target_changed",
                   "openwb_tls_pin_mismatch", "openwb_certificate_expired", "openwb_auth_rejected",
                   "openwb_acl_missing", "openwb_unavailable", "connection_refused", "status_timeout",
                   "http_error", "partial_measurement", "last_good_within_grace", "openwb_redirect_rejected",
                   "openwb_address_invalid", "openwb_mqtt_unavailable", "openwb_mqtt_waiting",
                   "openwb_cleartext_credentials"}
        reason = raw_reason if raw_reason in allowed else "wallbox_measurement_missing_or_stale"
        since = prior.get(cid, {}).get("since_ts")
        since = since if type(since) in (int, float) and 0 < since <= now_s else now_s
        points.append({"id": cid, "since_ts": since, "reason": reason,
                       "role": measurement.get("role"),
                       "vehicle_present": vehicle_present.get(str(cid), False),
                       "regulation": "Ohne Messwert regelt der Hausakku wie ohne diese Wallbox; die Notstromreserve bleibt geschützt"})
    return {"active": bool(points), "points": points, "vehicle_present": vehicle_present}


def storage_inputs_without_failed_wallboxes(cfg, intent, native, outage):
    """Entfernt ausgefallene Punkte ausschließlich aus der internen Regelungssicht.

    Der gemessene Hausverbrauch bleibt vollständig erhalten. Ein separater
    E3DC-Messpunkt und alle anderen Schutzkonfigurationen bleiben maßgeblich.
    """
    failed = {p["id"] for p in outage.get("points", []) if p.get("role") != "native_separate"}
    if not failed:
        return cfg, intent, native
    cfg, native = dict(cfg), dict(native)
    for cid in failed:
        cfg["wb_native_type" if cid == 1 else "wb_native_type2"] = "none"
        cfg[f"wb{cid}_mode"] = MODE_OFF
        cfg[f"wb{cid}_observe_storage_policy"] = ""
        cfg[f"wb{cid}_storage_observe_policy"] = ""
    points = [p for p in intent.get("wallbox_storage_points", [])
              if isinstance(p, dict) and safe_int(p.get("id"), 0) not in failed]
    rows = [r for r in intent.get("car_energy_needs", [])
            if isinstance(r, dict) and safe_int(r.get("wb_id"), 0) not in failed]
    details = [d for d in native.get("wb_details", [])
               if isinstance(d, dict) and safe_int(d.get("id"), 0) not in failed]
    for key in ("wb_possible_power_w", "wb_max_amp", "wb_global_max_amp"):
        native.pop(key, None)
    native["wb_details"] = details
    native["total_power_w"] = None
    native["total_power_valid"] = False
    native["missing_external_measurement"] = True
    native["charging_active"] = any(d.get("charging") for d in details)
    if not points and not rows and details and intent:
        # Beim Altschema bleiben einzeln belegte andere Ladepunkte erhalten.
        primary_ids = intent.get("openwb_primary_pv_mode_ids") or [1]
        for detail in details:
            cid = safe_int(detail.get("id"), 0)
            if cid <= 0:
                continue
            primary = cid in primary_ids and bool(intent.get("openwb_primary_pv_mode_active")
                                                  or intent.get("openwb_primary_observe_only"))
            points.append(dict(id=cid, configured=True, enabled=True, type=detail.get("type"),
                mode=normalize_wb_mode(cfg.get(f"wb{cid}_mode", intent.get("wb_mode_active", 0))),
                role="primary" if primary else "controlled",
                observe_storage_policy=cfg.get(f"wb{cid}_observe_storage_policy", intent.get("observe_storage_policy")),
                active=bool(detail.get("plug") or detail.get("charging")),
                car_active=bool(detail.get("plug") or detail.get("charging")),
                charging_active=bool(detail.get("charging")), measurement=detail.get("measurement")))
    if not points and not rows:
        return cfg, {}, native
    filtered = dict(intent, wallbox_storage_points=points, car_energy_needs=rows)
    # Aufträge einer ausgefallenen Box dürfen auch in Mischanlagen keinen
    # Start- oder Phasenrahmen reservieren. Gebundene Gruppen mit einem
    # ausgefallenen Mitglied müssen neu qualifiziert werden.
    allowed = {safe_int(p.get("id"), 0) for p in points} | {safe_int(r.get("wb_id"), 0) for r in rows}
    phases = [item for item in intent.get("phase_transition_reservations", [])
              if isinstance(item, dict) and safe_int(item.get("wb_id"), 0) in allowed]
    filtered["phase_transition_reservations"] = phases
    filtered["phase_transition_active"] = any(item.get("active") for item in phases)
    filtered["phase_transition_reserved_w"] = sum(max(0, safe_int(item.get("requested_w"), 0)) for item in phases)
    filtered["phase_transition_charger_ids"] = [safe_int(item.get("wb_id"), 0) for item in phases]
    filtered.pop("phase_transition_reservation", None)
    for key in ("active", "car_active", "charging_active", "grid_allowed", "price_opt_active",
                "scheduled_slot_active", "price_boost_active", "predump_wallbox_active"):
        filtered[key] = any(p.get(key) for p in points)
    filtered["connected"] = any(r.get("connected") is True for r in rows)
    filtered["plugged"] = filtered["connected"]
    filtered["wb_power_w"] = None
    filtered["wb_mode_active"] = max((normalize_wb_mode(p.get("mode", 0)) for p in points), default=0)
    filtered["wb_control_mode"] = controller_mode(filtered["wb_mode_active"])
    primary = [p["id"] for p in points if p.get("role") == "primary"]
    filtered["openwb_primary_pv_mode_ids"] = primary
    filtered["openwb_primary_pv_mode_active"] = bool(primary)
    filtered["openwb_primary_observe_only"] = bool(primary)
    filtered["external_wallbox_manager"] = bool(primary) and len(primary) == len(points)
    return cfg, filtered, native


def _wallbox_slot_types(cfg, wb_intent):
    """Explizite Konfiguration vor der slotgebundenen Manager-Veröffentlichung."""
    cfg = cfg or {}
    types = {}
    for point in (wb_intent or {}).get("wallbox_storage_points") or []:
        if isinstance(point, dict) and type(point.get("id")) is int and point["id"] > 0:
            types[point["id"]] = str(point.get("type") or "").strip().lower()
    for cid, key in ((1, "wb_native_type"), (2, "wb_native_type2")):
        kind = str(cfg.get(key) or "").strip().lower()
        if kind:
            types[cid] = kind
    return types


def belege_am_eingang(native, intent):
    """R-WB-27 einmal am Eingang.

    Fehlen in der Statusmeldung die Details eines Ladepunkts, gilt der vom
    Manager schon veröffentlichte Beleg desselben Ladepunkts weiter, höchstens
    10 s ab Originalzeit; der Parser prüft Identität, Rolle und Frist und nutzt
    die Ergänzung nur für ein wirklich fehlendes Detail (nie statt eines
    vorhandenen ungültigen). Eine doppelte Veröffentlichung ergänzt nichts.
    Die Statusdetails selbst bleiben unverändert; ein wiederholter Aufruf
    rechnet die Ergänzung neu.
    """
    native = native if isinstance(native, dict) else {}
    belege = {}
    for p in (intent or {}).get("wallbox_storage_points") or []:
        if isinstance(p, dict) and type(p.get("id")) is int and p["id"] > 0 and isinstance(p.get("measurement"), dict):
            belege.setdefault(p["id"], []).append(p)
    ergaenzt = {cid: ps[0] for cid, ps in belege.items() if len(ps) == 1}
    rest = {k: v for k, v in native.items() if k != VEROEFFENTLICHTE_BELEGE}
    return dict(rest, **{VEROEFFENTLICHTE_BELEGE: ergaenzt}) if ergaenzt else rest


def read_storage_wallbox_points(native, cfg, intent, now_s, *, types=None):
    """Ein parsergebundener Beleg je Slot; eine fehlende Probe bleibt unbekannt."""
    native = native or {}
    types = dict(_wallbox_slot_types(cfg, frische_absicht(intent, now_s)) if types is None else types)
    details = native.get("wb_details") or []
    by_id = {}
    duplicate = set()
    for detail in details:
        if not isinstance(detail, dict) or type(detail.get("id")) is not int or detail["id"] <= 0:
            continue
        cid = detail["id"]
        if cid in by_id:
            duplicate.add(cid)
        by_id[cid] = detail
        if cid not in types:
            # Nur ein explizit typgebundener Beleg trägt die Rolle bei
            # Aufrufern ohne Konfiguration. Keine Typwahl nach Watt.
            m = detail.get("measurement") or {}
            types[cid] = detail.get("type") or m.get("type") or ""
    points, identities = {}, {}
    for cid, kind in types.items():
        if kind in AUSGESCHALTETE_BOX_TYPEN:
            continue
        detail = by_id.get(cid, {}) if cid not in duplicate else {}
        if cid not in by_id and cid not in duplicate:
            # R-WB-27: der am Eingang einmal ergänzte Beleg (belege_am_eingang),
            # für jeden Leser gleich, auch ohne eigene Absicht.
            detail = (native.get(VEROEFFENTLICHTE_BELEGE) or {}).get(cid) or {}
        item = wallbox_slot_measurement(detail, now_s, slot=cid, kind=kind, cfg=cfg)
        points[cid] = item
        identity = item.get("identity")
        if identity:
            identities.setdefault(identity, []).append(cid)
    for ids in identities.values():
        if len(ids) > 1:
            for cid in ids:
                item = points[cid]
                item.update(valid=False, sample_valid=False, freshness="unknown", reason="duplicate_wallbox_identity")
                item["values"] = dict.fromkeys(item["values"])
                item["known"] = dict.fromkeys(item["known"], False)
    return points


def _point_sum(points):
    return (sum(p["values"]["power_w"] for p in points.values())
            if all(p["valid"] for p in points.values()) else None)


def _wallbox_detail_power_w(detail, *, now_s=None, cfg=None, kind=None):
    import time
    return wallbox_slot_measurement(detail, time.time() if now_s is None else now_s,
                                    kind=kind, cfg=cfg)["values"]["power_w"]


def wallbox_possible_power(cfg: Dict[str, Any], wb_intent: Dict[str, Any], wb_native: Dict[str, Any]) -> int:
    # Das Wallbox-Potenzial darf nicht an der
    # maximalen Leistungsfähigkeit EINER Box hängen. Es ist die SUMME über alle
    # aktiven Boxen; eine phasenschaltfähige Box zählt mit ihrem 3p-Potenzial,
    # auch wenn sie gerade 1p lädt (sonst deckelt das Budget die Hochschaltung
    # vorab). Schieflast-/Hausanschluss-/Deckelgrenzen setzt der Wallbox-Manager.
    # Eine Rechnung für den alten Regler und den Kernadapter.
    possible = safe_int(wb_native.get("wb_possible_power_w"), 0)
    possible_sum = 0
    details = wb_native.get("wb_details") or []
    for detail in details if isinstance(details, list) else []:
        if not isinstance(detail, dict):
            continue
        active = bool(
            detail.get("plug")
            or detail.get("charging")
            or safe_int(detail.get("amp"), 0) > 0
            or (_wallbox_detail_power_w(detail, cfg=cfg) or 0) > 250
        )
        if not active:
            continue
        amp = safe_int(detail.get("max_amp", detail.get("amp")), 0)
        phases = next((value for key in ("phase_effective_phases", "phases_target", "phases_in_use", "phases_actual")
                       if (value := safe_int(detail.get(key), 0)) in (1, 2, 3)), 1)
        capability = detail.get("wallbox_capability")
        if not isinstance(capability, dict):
            capability = {}
        phase_contract = detail.get("phase_contract")
        if not isinstance(phase_contract, dict):
            phase_contract = {}
        phase_switchable = bool(
            detail.get("can_switch_phases")
            or detail.get("phase_can_switch")
            or capability.get("phase_switch_capable")
            or phase_contract.get("evse_phase_switch_capable")
        )
        if phase_switchable:
            # Eine explizit gemeldete
            # einphasige Versorgung (evse_supply_phases 1) bleibt 1p; nur eine
            # unbekannte Versorgung zählt mit dem 3p-Potenzial der Box.
            supply_phases = safe_int(phase_contract.get("evse_supply_phases"), 0)
            phases = max(phases, supply_phases if supply_phases in (1, 2, 3) else 3)
        # Nur das hochgerechnete Schaltpotenzial braucht den Fahrzeugdeckel.
        # Ohne Phasenumschaltung enthält der Vertrag bereits Messung und Profil;
        # ein falsches Profil darf die gemessenen Sitzungsphasen nicht verkleinern.
        vehicle_max_phases = safe_int(phase_contract.get("vehicle_max_phases"), 0)
        if phase_switchable and vehicle_max_phases in (1, 2, 3):
            phases = min(phases, vehicle_max_phases)
        if amp > 0:
            possible_sum += max(6, min(32, amp)) * 230 * phases
    possible = max(possible, possible_sum)
    if possible <= 0:
        amp = max(
            safe_int(wb_native.get("wb_max_amp"), 0),
            safe_int(wb_native.get("wb_global_max_amp"), 0),
            safe_int(wb_intent.get("max_amp", wb_intent.get("set_amp", wb_intent.get("cap_amp"))), 0),
            safe_int(cfg.get("wbmaxladestrom", cfg.get("wb_max_amp")), 16),
        )
        phases = safe_int(wb_intent.get("detected_phases", wb_native.get("detected_phases")), 1)
        if phases not in (1, 2, 3):
            phases = 1
        possible = max(0, max(6, min(32, amp)) * 230 * phases)
    return int(possible)


def _wallbox_detail_measurement(detail, *, now_s, sample_age_limit_s,
                                require_fresh_evidence, external_slot):
    """Kompatible Schnittstelle; Leistung und Ausfall teilen denselben Beleg."""
    item = wallbox_slot_measurement(detail, now_s)
    power = item["values"]["power_w"]
    return dict(usable=item["valid"], known=item["valid"], power_w=power,
                running=power is not None and power > 250, measurement=item)


def _wallbox_topology_known(wb_native, types, cfg=None):
    """Eine leere oder beschädigte Datei beweist keine abwesende Wallbox."""
    details = wb_native.get("wb_details")
    if details is not None and (not isinstance(details, list) or any(
            not isinstance(d, dict) or type(d.get("id")) is not int or d["id"] <= 0 for d in details)):
        return False
    return bool(types or details or (cfg and "wb_native_enable" in cfg
                                      and not cfg_bool(cfg, "wb_native_enable", False)))


def _external_wallbox_power_snapshot(wb_native, types, now_s, max_age_s, *, require_fresh_evidence=False):
    points = read_storage_wallbox_points(wb_native, None, None, now_s, types=types)
    return _external_domain(wb_native, points, _wallbox_topology_known(wb_native, types))


def _external_domain(wb_native, points, topology_known):
    external = {cid: p for cid, p in points.items() if p.get("role") != "native_separate"}
    external_w = _point_sum(external)
    if wb_native.get("missing_external_measurement") or not topology_known:
        external_w = None
    return dict(external_w=external_w,
                external_reason=("measured_external_slots" if external_w is not None else
                                 "wallbox_topology_unknown" if not topology_known else "external_measurement_invalid"),
                external_sample_ts=(min(p["sample_ts"] for p in external.values())
                    if external and external_w is not None else None),
                home_includes_wallbox=external_w is None or external_w > 0)


def wallbox_actual_power_snapshot(
    live: Dict[str, Any],
    wb_native: Optional[Dict[str, Any]] = None,
    *,
    now_s: Optional[float] = None,
    max_age_s: float = 10.0,
    require_fresh_evidence: bool = False,
    cfg: Optional[Dict[str, Any]] = None,
    sample_max_age_s: Optional[float] = None,
    external_types: Optional[Dict[int, str]] = None,
) -> Dict[str, Any]:
    """Getrennte EMS-Anlagensumme und gebundene Punktbelege, ohne Zahlenwahl."""
    import time
    wb_native = wb_native or {}
    now_value = time.time() if now_s is None else now_s
    types = _wallbox_slot_types(cfg, {}) if external_types is None else external_types
    topology_known = _wallbox_topology_known(wb_native, types, cfg)
    points = read_storage_wallbox_points(wb_native, cfg, None, now_value, types=types)
    owned_w = None if wb_native.get("missing_external_measurement") or not topology_known else _point_sum(points)
    native = {cid: p for cid, p in points.items() if p.get("role") == "native_separate"}
    external = _external_domain(wb_native, points, topology_known)
    live_raw = live.get("Wallbox_Live_Power", live.get("Wallbox_Power"))
    live_sample_ts = live.get("Wallbox_Live_Power_Sample_TS", live.get("_ts"))
    age = runtime_input_age_s(live_sample_ts, now_value)
    live_ok = bool(type(live_raw) in (int, float) and math.isfinite(live_raw) and live_raw >= 0
                   and age is not None and age <= LIVE_SAMPLE_MAX_AGE_S
                   and live.get("Wallbox_Live_Power_Valid", live.get("Wallbox_Power_Valid")) is not False
                   and live.get("Power_Decision_Usable", True) is not False
                   and live.get("RSCP_Sample_Valid", True) is not False)
    live_w = float(live_raw) if live_ok else None
    ems_source = (live.get("Wallbox_Live_Power_Source") if "Wallbox_Live_Power" in live else
                  live.get("Wallbox_Power_Source"))
    ems_source = (ems_source or "EMS_POWER_WB_ALL") if live_ok else "unknown"
    external_w = external["external_w"]
    total_w = live_w + external_w if live_w is not None and external_w is not None else None
    home_raw = live.get("Home_Power")
    home_age = runtime_input_age_s(live.get("_ts"), now_value)
    home_w = (float(home_raw) if type(home_raw) in (int, float) and math.isfinite(home_raw)
              and home_age is not None and home_age <= LIVE_SAMPLE_MAX_AGE_S
              and live.get("Home_Power_Valid") is not False else None)
    base = home_w - external_w if home_w is not None and external_w is not None else None
    return {
        "power_w": total_w, "source": "ems_plus_external" if total_w is not None else "unknown",
        "power_known": total_w is not None, "measurement_valid": total_w is not None,
        "reason": "measured_domains" if total_w is not None else "wallbox_measurement_invalid",
        "live_w": live_w, "live_evidence_valid": live_ok, "live_sample_ts": live_sample_ts if live_ok else None,
        "live_source": ems_source,
        "native_w": owned_w, "native_evidence_valid": owned_w is not None,
        "native_details_complete": owned_w is not None,
        # Ohne eingetragenen nativen Ladepunkt gibt es keine Punktsumme, die die
        # EMS-Anlagenlast ersetzen könnte (``None``, nicht 0 W).
        "native_managed_w": _point_sum(native) if topology_known and native else None,
        "points": points, "home_w": home_w, "home_valid": home_w is not None,
        "home_sample_ts": live.get("_ts") if home_w is not None else None,
        "home_source": live.get("Home_Power_Source", "EMS_POWER_HOME") if home_w is not None else "unknown",
        "house_base_w": base,
        "house_base_reason": "measured_home_minus_external" if base is not None else "house_including_consumers",
        "house_base_diagnostic": ("Boxmessung höher als Hausverbrauch"
                                  if base is not None and external_w > 0 and external_w > home_w else None),
        "running_detail_count": sum(p["valid"] and p["values"]["power_w"] > 250 for p in points.values()),
        **external,
    }
