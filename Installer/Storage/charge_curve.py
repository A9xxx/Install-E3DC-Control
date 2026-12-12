#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ladekurven- und Prognosehelfer für den Storage Manager."""

from __future__ import annotations

try:
    from Installer.Storage.kurvenleser import (_plan_ts_s, adaptive_curve_context, current_curve as _current_curve)
except ModuleNotFoundError:
    from Storage.kurvenleser import (_plan_ts_s, adaptive_curve_context, current_curve as _current_curve)


import datetime
import re
import time
from typing import Any, Dict, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    from Installer.Storage.common import safe_float, safe_int
except ModuleNotFoundError:
    from Storage.common import safe_float, safe_int  # type: ignore


def latest_charge_start_clamp_context(
    cfg: Dict[str, Any],
    previous_state: Optional[Dict[str, Any]],
    current_latest_s: float,
    now_s: float,
) -> Dict[str, Any]:
    previous_state = previous_state or {}
    current_latest_s = _plan_ts_s(current_latest_s)
    previous_latest_s = _plan_ts_s(previous_state.get("latest_charge_start_ts", 0.0))
    if current_latest_s <= 0.0 or previous_latest_s <= 0.0:
        return {"active": False, "latest_charge_start_ts": current_latest_s}
    if current_latest_s <= previous_latest_s:
        return {"active": False, "latest_charge_start_ts": current_latest_s}

    try:
        current_day = datetime.datetime.fromtimestamp(current_latest_s).date()
        previous_day = datetime.datetime.fromtimestamp(previous_latest_s).date()
        now_day = datetime.datetime.fromtimestamp(now_s).date()
    except Exception:
        current_day = previous_day = now_day = None
    if current_day is not None and (current_day != previous_day or current_day != now_day):
        return {"active": False, "latest_charge_start_ts": current_latest_s}

    freeze_s = max(
        300.0,
        safe_float(
            cfg.get("storage_curve_latest_charge_freeze_s"),
            3600.0,
        ),
    )
    replan_margin_s = max(0.0, safe_float(cfg.get("storage_curve_latest_charge_replan_margin_s"), 60.0))
    previous_due = bool(previous_state.get("adaptive_latest_charge_due"))
    previous_risk = bool(
        previous_due
        or safe_float(previous_state.get("evening_shortfall_wh"), 0.0) > 0.0
    )
    previous_near = bool(now_s + freeze_s >= previous_latest_s)
    moved_later = current_latest_s > previous_latest_s + replan_margin_s
    if not (moved_later and (previous_near or previous_risk)):
        return {"active": False, "latest_charge_start_ts": current_latest_s}

    return {
        "active": True,
        "latest_charge_start_ts": previous_latest_s,
        "raw_latest_charge_start_ts": current_latest_s,
        "previous_latest_charge_start_ts": previous_latest_s,
        "freeze_s": freeze_s,
        "replan_margin_s": replan_margin_s,
        "previous_due": previous_due,
    }


def hard_noon_anchor(plan: Dict[str, Any], now_s: Optional[float] = None) -> Dict[str, Any]:
    meta = plan.get("target_curve_meta") if isinstance(plan.get("target_curve_meta"), dict) else {}
    anchors = plan.get("curve_anchors") if isinstance(plan.get("curve_anchors"), list) else []
    hard_anchors = []
    for anchor in anchors:
        if not isinstance(anchor, dict) or str(anchor.get("kind") or "") not in {"intermediate", "noon"}:
            continue
        ts = safe_float(anchor.get("ts"), 0.0)
        soc = safe_float(anchor.get("soc"), -1.0)
        if ts > 0 and soc >= 0.0:
            ts_s = ts / 1000.0 if ts > 10000000000.0 else ts
            hard_anchors.append({
                "active": True,
                "locked": bool(meta.get("intermediate_anchors_locked", meta.get("noon_anchor_locked", meta.get("noon_anchor_active", True)))),
                "ts_s": ts_s,
                "soc": max(0.0, min(100.0, soc)),
                "t": str(anchor.get("t") or meta.get("noon_anchor_t") or ""),
                "kind": str(anchor.get("kind") or ""),
                "label": str(anchor.get("label") or ""),
            })
    if hard_anchors:
        hard_anchors.sort(key=lambda item: safe_float(item.get("ts_s"), 0.0))
        if now_s is not None:
            now_f = safe_float(now_s, 0.0)
            for anchor in hard_anchors:
                if safe_float(anchor.get("ts_s"), 0.0) >= now_f:
                    return anchor
            return hard_anchors[-1]
        return hard_anchors[0]

    meta_anchors = meta.get("intermediate_anchors") if isinstance(meta.get("intermediate_anchors"), list) else []
    hard_anchors = []
    for anchor in meta_anchors:
        if not isinstance(anchor, dict):
            continue
        ts = safe_float(anchor.get("ts"), 0.0)
        soc = safe_float(anchor.get("soc"), -1.0)
        if ts > 0 and soc >= 0.0:
            hard_anchors.append({
                "active": True,
                "locked": bool(meta.get("intermediate_anchors_locked", True)),
                "ts_s": ts / 1000.0 if ts > 10000000000.0 else ts,
                "soc": max(0.0, min(100.0, soc)),
                "t": str(anchor.get("t") or ""),
                "kind": str(anchor.get("kind") or ""),
                "label": str(anchor.get("label") or ""),
            })
    if hard_anchors:
        hard_anchors.sort(key=lambda item: safe_float(item.get("ts_s"), 0.0))
        if now_s is not None:
            now_f = safe_float(now_s, 0.0)
            for anchor in hard_anchors:
                if safe_float(anchor.get("ts_s"), 0.0) >= now_f:
                    return anchor
            return hard_anchors[-1]
        return hard_anchors[0]

    if not bool(meta.get("noon_anchor_active") or meta.get("noon_anchor_locked")):
        return {"active": False}
    soc = safe_float(meta.get("noon_anchor_soc"), -1.0)
    day_start = safe_float(meta.get("curve_day_start_ts"), 0.0)
    label = str(meta.get("noon_anchor_t") or "").strip()
    if soc < 0.0 or day_start <= 0.0 or ":" not in label:
        return {"active": False}
    try:
        hour_s, minute_s = label.split(":", 1)
        hour = max(0, min(23, int(hour_s)))
        minute = max(0, min(59, int(minute_s[:2])))
    except Exception:
        return {"active": False}
    day_start_s = day_start / 1000.0 if day_start > 10000000000.0 else day_start
    return {
        "active": True,
        "locked": bool(meta.get("noon_anchor_locked", True)),
        "ts_s": day_start_s + hour * 3600.0 + minute * 60.0,
        "soc": max(0.0, min(100.0, soc)),
        "t": label,
        "kind": "noon",
        "label": "Z2",
    }


def build_ladekurve_meta(plan: Dict[str, Any]) -> Dict[str, Any]:
    now_ms = time.time() * 1000.0
    target_tl = plan.get("target_timeline") or []
    sim_tl = plan.get("timeline") or []
    if not isinstance(target_tl, list):
        target_tl = []
    if not isinstance(sim_tl, list):
        sim_tl = []
    canonical_plan = bool(
        plan.get("schema_version") == "storage_dispatch_plan_v1"
        and re.fullmatch(r"sha256:[0-9a-f]{64}", str(plan.get("plan_id") or ""))
        and isinstance(plan.get("slots"), list)
    )
    if canonical_plan:
        canonical_sim_tl = []
        for slot in plan.get("slots") or []:
            if not isinstance(slot, dict):
                continue
            projection = (
                slot.get("projection")
                if isinstance(slot.get("projection"), dict)
                else {}
            )
            soc = safe_float(projection.get("soc_pct"), -1.0)
            start_ts_ms = safe_float(slot.get("start_ts_ms"), 0.0)
            if not (0.0 <= soc <= 100.0 and start_ts_ms > 0.0):
                continue
            canonical_sim_tl.append({
                "ts": start_ts_ms,
                "soc": soc,
                **({"soc_start": projection["soc_start_pct"]}
                   if projection.get("soc_start_pct") is not None else {}),
                "pv_w": safe_float(projection.get("pv_w"), 0.0),
            })
        if len(canonical_sim_tl) < 2:
            return {}
        sim_tl = canonical_sim_tl
    if not target_tl and not sim_tl:
        return {}

    timezone_name = str(plan.get("timezone") or "Europe/Berlin")
    try:
        storage_tz = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        storage_tz = ZoneInfo("Europe/Berlin")
    today0_dt = datetime.datetime.now(storage_tz).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    today0_ms = today0_dt.timestamp() * 1000.0
    meta = plan.get("target_curve_meta") if isinstance(plan.get("target_curve_meta"), dict) else {}

    display_start_ms: Optional[float] = None
    display_start_from_simulator_meta = False
    display_label = "Heute"
    if meta.get("curve_day_start_ts"):
        try:
            raw_start_ms = float(meta.get("curve_day_start_ts") or 0.0)
            # curve_day_start_ts is already the simulator's display-day
            # boundary. Re-normalizing it to the host timezone can move the
            # window back by a day on UTC bare-metal systems.
            display_start_ms = raw_start_ms
            display_start_from_simulator_meta = True
            display_label = str(meta.get("curve_day_label") or display_label)
        except Exception:
            display_start_ms = None

    if display_start_ms is None:
        days = []
        all_points = sim_tl or target_tl
        for offset in (0, 1):
            day_date = today0_dt.date() + datetime.timedelta(days=offset)
            next_date = day_date + datetime.timedelta(days=1)
            start = datetime.datetime.combine(
                day_date,
                datetime.time.min,
                tzinfo=storage_tz,
            ).timestamp() * 1000.0
            end = datetime.datetime.combine(
                next_date,
                datetime.time.min,
                tzinfo=storage_tz,
            ).timestamp() * 1000.0
            slots = []
            for point in all_points:
                try:
                    ts = float(point.get("ts", 0) or 0)
                except Exception:
                    continue
                if start <= ts < end:
                    slots.append(point)
            if not slots:
                continue
            future_slots = [s for s in slots if safe_float(s.get("ts"), 0.0) >= now_ms - 15 * 60000]
            max_pv = max((safe_float(s.get("pv_w"), 0.0) for s in slots), default=0.0)
            max_future_pv = max((safe_float(s.get("pv_w"), 0.0) for s in future_slots), default=0.0)
            last_pv_ts = max(
                (safe_float(s.get("ts"), 0.0) for s in slots if safe_float(s.get("pv_w"), 0.0) > 500.0),
                default=0.0,
            )
            days.append({
                "start": start,
                "offset": offset,
                "max_pv": max_pv,
                "max_future_pv": max_future_pv,
                "last_pv_ts": last_pv_ts,
            })
        display = next((d for d in days if d["offset"] == 0), None)
        today_done = bool(display) and display["max_future_pv"] < 500.0 and now_ms > (display["last_pv_ts"] + 30 * 60000)
        if today_done:
            display = next((d for d in days if d["offset"] == 1 and d["max_pv"] > 500.0), display)
        if not display and days:
            display = days[0]
        if display:
            display_start_ms = float(display["start"])
            display_label = "Morgen" if int(display["offset"]) == 1 else "Heute"

    if display_start_ms is None and target_tl:
        first_ts = safe_float(target_tl[0].get("ts"), 0.0)
        display_start_ms = datetime.datetime.fromtimestamp(first_ts / 1000.0, storage_tz).replace(
            hour=0, minute=0, second=0, microsecond=0
        ).timestamp() * 1000.0
        display_label = "Morgen" if display_start_ms > today0_ms + 3600000.0 else "Heute"
    if display_start_ms is None:
        return {}

    display_date = datetime.datetime.fromtimestamp(
        display_start_ms / 1000.0,
        storage_tz,
    ).date()
    if display_start_from_simulator_meta:
        # Eine explizite Simulatorgrenze kann absichtlich von Mitternacht
        # abweichen. Das Ende muss relativ zu genau derselben lokalen Grenze
        # am Folgetag gebildet werden; sonst schrumpft z. B. ein um 22 Uhr
        # beginnender Anzeigetag auf zwei Stunden. Die lokale Tagesaddition
        # bewahrt dabei auch über eine Sommerzeitgrenze dieselbe Wanduhrzeit.
        display_start_dt = datetime.datetime.fromtimestamp(
            display_start_ms / 1000.0,
            storage_tz,
        )
        display_end_ms = (
            display_start_dt + datetime.timedelta(days=1)
        ).timestamp() * 1000.0
    else:
        display_end_ms = datetime.datetime.combine(
            display_date + datetime.timedelta(days=1),
            datetime.time.min,
            tzinfo=storage_tz,
        ).timestamp() * 1000.0
    day_offset = (display_date - today0_dt.date()).days

    canonical_slot_ids = []
    for slot in plan.get("slots") or []:
        if not isinstance(slot, dict):
            continue
        slot_id = str(slot.get("slot_id") or "")
        start_ts_ms = safe_float(slot.get("start_ts_ms"), 0.0)
        end_ts_ms = safe_float(slot.get("end_ts_ms"), 0.0)
        if not (
            re.fullmatch(r"sha256:[0-9a-f]{64}", slot_id)
            and display_start_ms <= start_ts_ms < display_end_ms
            and end_ts_ms > start_ts_ms
        ):
            continue
        canonical_slot_ids.append(slot_id)

    target_points = []
    for point in target_tl:
        ts = safe_float(point.get("ts"), 0.0)
        if display_start_ms <= ts < display_end_ms:
            target_points.append((ts, safe_float(point.get("soc"), 0.0)))
    target_points.sort(key=lambda item: item[0])

    sim_points = []
    for point in sim_tl:
        ts = safe_float(point.get("ts"), 0.0)
        if display_start_ms <= ts < display_end_ms:
            sim_points.append(point)
    sim_points.sort(key=lambda item: safe_float(item.get("ts"), 0.0))

    if canonical_plan and len(sim_points) < 2:
        return {}
    if not canonical_plan and not sim_points and target_points:
        # Alte, nicht kanonische Pläne hatten teilweise nur eine
        # target_timeline. Dieser reine Kompatibilitätspfad bewahrt deren
        # bisherige Metadatenanzeige; für storage_dispatch_plan_v1 bleibt die
        # Trennung zwischen Sollkurve und belegter SoC-Projektion strikt.
        sim_points = [
            {"ts": ts, "soc": soc, "pv_w": 0.0}
            for ts, soc in target_points
        ]
    if not target_points and not sim_points:
        return {}

    def soc_near(ts: float, fallback: float) -> float:
        if not sim_points:
            return fallback
        nearest = min(
            sim_points,
            key=lambda item: abs(safe_float(item.get("ts"), 0.0) - ts),
        )
        return safe_float(nearest.get("soc_start", nearest.get("soc")), fallback)

    first_ts, first_soc = (
        safe_float(sim_points[0].get("ts"), 0.0),
        safe_float(sim_points[0].get("soc_start", sim_points[0].get("soc")), 0.0),
    )
    last_ts, last_soc = (
        safe_float(sim_points[-1].get("ts"), 0.0),
        safe_float(sim_points[-1].get("soc"), 0.0),
    )
    peak = None
    if sim_points:
        peak_slot = max(sim_points, key=lambda item: safe_float(item.get("pv_w"), 0.0))
        peak_ts = safe_float(peak_slot.get("ts"), first_ts)
        peak_pv_w = safe_float(peak_slot.get("pv_w"), 0.0)
        if peak_pv_w > 500.0:
            peak = {
                "t": datetime.datetime.fromtimestamp(peak_ts / 1000.0, storage_tz).strftime("%H:%M"),
                "soc": round(soc_near(peak_ts, safe_float(peak_slot.get("soc"), first_soc)), 1),
                "pv_kw": round(peak_pv_w / 1000.0, 1),
                "past": peak_ts < now_ms,
                "source": "storage_plan",
            }
    if peak is None:
        nearest_point = min(
            sim_points,
            key=lambda item: abs(safe_float(item.get("ts"), 0.0) - now_ms),
        )
        nearest_ts = safe_float(nearest_point.get("ts"), first_ts)
        nearest_soc = safe_float(nearest_point.get("soc"), first_soc)
        peak = {
            "t": datetime.datetime.fromtimestamp(nearest_ts / 1000.0, storage_tz).strftime("%H:%M"),
            "soc": round(nearest_soc, 1),
            "past": nearest_ts < now_ms,
            "source": "storage_plan_projection",
        }

    freilauf_ts = safe_float(plan.get("ladeende_ts"), 0.0) or safe_float(meta.get("curve_end_ts"), 0.0) or last_ts
    if not (display_start_ms <= freilauf_ts < display_end_ms):
        freilauf_ts = last_ts
    freilauf_soc = safe_float(plan.get("ladeende_soc"), last_soc)
    return {
        "schema_version": "storage_ladekurve_meta_v1",
        "plan_id": plan.get("plan_id"),
        "slot_ids": canonical_slot_ids,
        "slot_count": len(canonical_slot_ids),
        "day_label": display_label,
        "day_offset": int(day_offset),
        "day_start_ts": int(display_start_ms),
        "date": display_date.isoformat(),
        "has_target_curve": bool(target_points),
        "ladestart": {
            "t": datetime.datetime.fromtimestamp(first_ts / 1000.0, storage_tz).strftime("%H:%M"),
            "soc": round(first_soc, 1),
            "past": first_ts < now_ms,
            "forecast": display_start_ms > today0_ms,
        },
        "peak": peak,
        "freilauf": {
            "t": datetime.datetime.fromtimestamp(freilauf_ts / 1000.0, storage_tz).strftime("%H:%M"),
            "soc": round(freilauf_soc, 1),
            "past": freilauf_ts < now_ms,
        },
    }


def current_curve(plan, now_s=None, lookahead_h=1.0, allow_before_start=False, timeline_key="target_timeline"):
    return _current_curve(plan, time.time() if now_s is None else now_s, lookahead_h, allow_before_start, timeline_key)
