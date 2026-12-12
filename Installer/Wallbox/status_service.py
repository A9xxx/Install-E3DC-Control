"""Treiberstatusprüfung und ausfallsichere Behandlung veralteter Daten."""

try:
    from Installer.data_models import (
        published_measurement_valid, STATUS_STALE_DEFAULT_S, read_wallbox_measurement,
        WALLBOX_MEASUREMENT_SCHEMA, WALLBOX_MEASUREMENT_MAX_AGE_S, wallbox_measurement_values,
    )
except ModuleNotFoundError:
    from data_models import (
        published_measurement_valid, STATUS_STALE_DEFAULT_S, read_wallbox_measurement,
        WALLBOX_MEASUREMENT_SCHEMA, WALLBOX_MEASUREMENT_MAX_AGE_S, wallbox_measurement_values,
    )


import math
import time


def status_stale_guard_s(config):
    try:
        return max(10.0, min(300.0, float(str((config or {}).get(
            "wallbox_status_stale_guard_s", STATUS_STALE_DEFAULT_S)).strip().replace(",", "."))))
    except (TypeError, ValueError):
        return STATUS_STALE_DEFAULT_S




STATUS_DIAGNOSTIC_KEYS = (
    'openwb_mqtt_field_age_s', 'openwb_mqtt_field_received_ts', 'openwb_mqtt_field_reason', 'openwb_mqtt_status_reason', 'openwb_status_fallback_reason', 'openwb_simpleapi_status_ts',
    "driver_status_valid", "driver_status_stale", "driver_status_degraded",
    "driver_status_age_s", "driver_status_reason", "driver_status_last_ok_ts",
    "driver_status_last_sample_ts", "driver_status_source", "driver_status_plausible",
    "driver_status_glitch", "driver_status_glitch_reason", "driver_status_last_good_ts",
    "driver_status_valid_until_ts", "driver_status_valid_for_s", "source_timestamp", "source_progress_ts",
    "command_target_amp", "command_target_ts",
)

NATIVE_STATUS_CONTRACT_KEYS = (
    "wb_status_source", "wb_status_reason",
)

NATIVE_STATUS_PHYSICAL_KEYS = (
    "plug_locked", "car_connected_rscp",
)

NATIVE_STATUS_POSITIVE_PROJECTION_KEYS = (
    "plug", "connected", "car_connected", "plug_locked",
    "car_connected_rscp", "alg_connected", "charging", "alg_charging",
)

_NATIVE_STATUS_OK_REASONS = {"", "ok", "fresh"}


def _native_status_present(status):
    """Erkennt nur den E3DC-Statusvertrag, nicht gleichnamige Fremd-WB-Felder."""

    if not isinstance(status, dict):
        return False
    return bool(
        "wb_status_valid" in status
        or any(key in status for key in NATIVE_STATUS_CONTRACT_KEYS)
        or "car_connected_rscp" in status
    )


def _native_status_fresh(status):
    if not _native_status_present(status):
        return False
    return bool(
        status.get("wb_status_valid") is True
        and (
            "driver_status_valid" not in status
            or status.get("driver_status_valid") is True
        )
        and not bool(status.get("driver_status_stale", False))
        and not bool(status.get("driver_status_degraded", False))
        and not bool(status.get("driver_status_glitch", False))
        and status.get("driver_status_plausible") is not False
        and status.get("valid") is not False
        and not bool(status.get("stale", False))
    )


def _native_status_failure_reason(*candidates, fallback="native_status_not_fresh"):
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        for key in (
            "driver_status_glitch_reason",
            "driver_status_reason",
            "wb_status_reason",
        ):
            reason = str(candidate.get(key) or "").strip()
            if reason.lower() not in _NATIVE_STATUS_OK_REASONS:
                return reason
    reason = str(fallback or "native_status_not_fresh").strip()
    if reason.lower() in _NATIVE_STATUS_OK_REASONS:
        return "native_status_not_fresh"
    return reason


def _invalidate_native_status(status, *reason_candidates, fallback="native_status_not_fresh"):
    if not isinstance(status, dict) or not any(
        _native_status_present(candidate)
        for candidate in (status,) + reason_candidates
    ):
        return status
    for candidate in reason_candidates:
        if not isinstance(candidate, dict):
            continue
        source = str(candidate.get("wb_status_source") or "").strip()
        if source:
            status["wb_status_source"] = source
            break
    if not str(status.get("wb_status_source") or "").strip():
        status["wb_status_source"] = "native_status_contract"
    status["wb_status_valid"] = False
    status["wb_status_reason"] = _native_status_failure_reason(
        *reason_candidates,
        status,
        fallback=fallback,
    )
    for key in NATIVE_STATUS_PHYSICAL_KEYS + ("alg_connected", "alg_charging"):
        if key in status:
            status[key] = False
    return status


class StatusService:
    """Normalisiert frische, tolerierte und veraltete Wallbox-Samples."""

    def __init__(self, logger, diagnostic_keys=STATUS_DIAGNOSTIC_KEYS):
        self.logger = logger
        self.diagnostic_keys = tuple(diagnostic_keys)

    def copy_diagnostics(self, detail, status):
        if not isinstance(detail, dict):
            return detail
        detail["observation"] = self.observation(status)
        if isinstance(status, dict) and isinstance(status.get("measurement"), dict):
            detail["measurement"] = status["measurement"]
        if not isinstance(status, dict):
            return detail
        for key in self.diagnostic_keys:
            if key in status and key not in detail:
                detail[key] = status[key]

        native_status_present = _native_status_present(status)
        native_status_fresh = _native_status_fresh(status)
        if native_status_present:
            detail["wb_status_valid"] = native_status_fresh
            detail["wb_status_source"] = str(
                status.get("wb_status_source") or "native_status_contract"
            )
            detail["wb_status_reason"] = (
                str(status.get("wb_status_reason") or "fresh")
                if native_status_fresh
                else _native_status_failure_reason(status)
            )
        if native_status_fresh:
            for key in NATIVE_STATUS_PHYSICAL_KEYS:
                if key in status:
                    detail[key] = status[key]
        elif native_status_present:
            for key in NATIVE_STATUS_PHYSICAL_KEYS:
                detail.pop(key, None)
            for key in NATIVE_STATUS_POSITIVE_PROJECTION_KEYS:
                if key in detail:
                    detail[key] = False
        return detail

    @staticmethod
    def read_observation(driver):
        """Liest ohne Schreibbefehl; Treiber mit Lease-seitigem GET wählen ihren Diagnosepfad."""
        reader = getattr(driver, "get_observation_status", None)
        return reader() if callable(reader) else driver.get_status()

    @staticmethod
    def observation(status):
        """Anzeigeprojektion; interne ausfallsichere Reglerwerte bleiben unverändert."""
        sample = status if isinstance(status, dict) else {}
        fresh = bool(sample.get("driver_status_valid") is True
                     and not any(sample.get(key) for key in (
                         "driver_status_stale", "driver_status_degraded", "driver_status_glitch"))
                     and sample.get("driver_status_plausible") is not False
                     and (not _native_status_present(sample) or _native_status_fresh(sample)))
        missing = set(sample.get("observation_unavailable_fields") or [])

        def number(*keys):
            for key in keys:
                value = sample.get(key)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
                    return float(value)
            return None

        def flag(*keys):
            for key in keys:
                value = sample.get(key)
                if isinstance(value, bool):
                    return value
            return None

        plug = flag("plug_state", "plug", "car_connected_rscp")
        if plug is None and sample.get("car") in (1, 2, 3, 4) and not isinstance(sample.get("car"), bool):
            plug = sample["car"] != 1
        currents = [number("phase_current_l%d_a" % phase) for phase in (1, 2, 3)]
        values = {
            "plug": plug,
            "locked": flag("locked", "plug_locked"),
            "charging": flag("charging", "charge_state"),
            "power_w": number("real_power_w", "power_w"),
            "phases": number("phases_actual", "phases_in_use"),
            "current_a": max(currents) if all(value is not None for value in currents) else None,
        }
        for phase in (1, 2, 3):
            values["phase_power_l%d_w" % phase] = number("phase_power_l%d_w" % phase)
            values["phase_current_l%d_a" % phase] = currents[phase - 1]
        # Explizite Rohkanäle haben Vorrang vor historischen Reglerersatzwerten.
        # Fehlende Schlüssel dürfen nicht aus dem Reglerstatus aufgefüllt werden.
        observed = sample.get("observation_values")
        if isinstance(observed, dict):
            for key in values:
                value = observed.get(key)
                if key in ("plug", "locked", "charging"):
                    values[key] = value if isinstance(value, bool) else None
                else:
                    values[key] = float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None
        if isinstance(observed, dict):
            phases_source = observed.get("phases_source", "reported")
        elif all(value is not None for value in currents):
            values["phases"] = sum(abs(value) > 0.2 for value in currents)
            phases_source = "current_channels"
        elif any("phase_current_l%d_a" % phase in sample for phase in (1, 2, 3)):
            values["phases"] = None
            phases_source = "unknown"
        else:
            phases_source = "reported"
        if values["phases"] not in (0, 1, 2, 3):
            values["phases"] = None
        for key in values:
            if not fresh or key in missing:
                values[key] = None
        absent = [key for key, value in values.items() if value is None]
        hint = ""
        if not fresh or values["power_w"] is None:
            hint = "Wallbox ohne Daten – Ohne Messwert regelt der Hausakku wie ohne diese Wallbox; die Notstromreserve bleibt geschützt. Verbindung bzw. Sicherung der Wallbox prüfen. Externe Last bei Bedarf im Config-Editor unter „Peripherie › Verbraucher › Zusammenspiel und geplante Lasten“ → „Geplante Lastfenster“ absichern."
            if _native_status_present(sample):
                hint = "Die Wallbox kann derzeit nicht gelesen werden. Deshalb wird keine Akkustützung für das Fahrzeug freigegeben."
            reason_code = str(sample.get("driver_status_reason") or "").lower()
            # Nur bekannte Gründe übersetzen, niemals URLs oder Rohexceptionen anzeigen.
            # Die openWB-Transportgründe (openwb_transport.MESSAGES) zuerst, weil sie eindeutiger sind.
            if any(code in reason_code for code in ("pin_changed", "target_changed")):
                hint += " Ursache: Zertifikat bzw. Ziel der Wallbox geändert; Zertifikat im Wallbox-Abschnitt erneut prüfen und bestätigen."
            elif any(code in reason_code for code in ("auth_rejected", "acl_missing")):
                hint += " Ursache: Anmeldung abgelehnt oder Leserechte fehlen."
            elif "cleartext_credentials" in reason_code:
                hint += " Ursache: Zugangsdaten benötigen HTTPS."
            elif "redirect_rejected" in reason_code:
                hint += " Ursache: Unsichere Weiterleitung zurückgewiesen."
            elif "address_invalid" in reason_code:
                hint += " Ursache: Wallbox-Adresse ungültig."
            elif "mqtt_waiting" in reason_code:
                hint += " Ursache: MQTT verbunden, aber noch keine bestätigten Lesedaten."
            elif any(code in reason_code for code in ("certificate", "cert_verify", "tls_pin", "tls_untrusted", "tls_required", "ssl")):
                hint += " Ursache: Zertifikat nicht bestätigt oder ungültig."
            elif "openwb_chargepoint_missing" in reason_code:
                hint += f" Ursache: Der eingestellte Ladepunkt {sample.get('cp_id')} fehlt in der openWB-Antwort; Ladepunktnummer prüfen."
            elif "measurement_implausible" in reason_code:
                hint += " Ursache: Messwert außerhalb der physikalischen Wallbox-Grenzen."
            elif "source_timestamp_implausible" in reason_code:
                hint += " Ursache: Quellenzeitstempel der Wallbox ungültig."
            elif "source_timestamp_unconfirmed" in reason_code:
                hint += " Ursache: Fortschritt der Wallbox-Uhr noch nicht bestätigt."
            elif "source_timestamp_backwards" in reason_code:
                hint += " Ursache: Wallbox-Uhr zurückgelaufen."
            elif "source_timestamp_stale" in reason_code:
                hint += " Ursache: Wallbox-Uhr steht; Messwerte veraltet."
            elif "openwb_mqtt_stale" in reason_code:
                hint += " Ursache: MQTT-Messwerte fehlen oder sind veraltet."
            elif any(code in reason_code for code in ("timeout", "timed_out")):
                hint += " Ursache: Zeitüberschreitung."
            elif "connection_refused" in reason_code:
                hint += " Ursache: Verbindung abgelehnt."
            elif any(code in reason_code for code in ("unavailable", "http_error")):
                hint += " Ursache: Wallbox nicht erreichbar."
        return {
            "schema_version": "wallbox_observation_v1", "valid": fresh, "hint": hint,
            "data_outage": {"active": bool(hint) and not _native_status_present(sample), "since_ts": number("wallbox_data_outage_since_ts"),
                            "regulation": "Ohne Messwert regelt der Hausakku wie ohne diese Wallbox; die Notstromreserve bleibt geschützt" if hint and not _native_status_present(sample) else None},
            "source": str(sample.get("driver_status_source") or sample.get("wb_status_source") or "driver_readback"),
            "reason": str(sample.get("driver_status_reason") or "status_unavailable") if not fresh else ("partial_measurement" if absent else "fresh"),
            "sample_ts": number("driver_status_last_ok_ts"),
            **({"valid_until_ts": number("driver_status_valid_until_ts"),
                "valid_for_s": number("driver_status_valid_for_s")}
               if "driver_status_valid_until_ts" in sample else {}),
            "age_s": number("driver_status_age_s"), "values": values,
            "missing_fields": absent,
            "phases_source": phases_source if values["phases"] is not None and phases_source in (
                "current_channels", "power_channels", "reported") else "unknown",
        }

    def safe_stale_status(self, c_data, *, now_ts=None, age_s=999999.0, reason="status_unavailable"):
        now_value = time.time() if now_ts is None else float(now_ts)
        box = c_data if isinstance(c_data, dict) else {}
        last_status = box.get("last_valid")
        seed_status = last_status if isinstance(last_status, dict) else box.get("_last_invalid_status")
        status = dict(seed_status) if isinstance(seed_status, dict) else {}
        status.update({
            "car": 1, "amp": 0, "pha": 0, "charging": False, "charge_state": False,
            "plug_state": False, "locked": False, "real_power_w": 0.0, "power_w": 0.0,
            "evse_current": 0.0, "phase_power_l1_w": 0.0, "phase_power_l2_w": 0.0,
            "phase_power_l3_w": 0.0, "phase_power_sum_w": 0.0, "phase_power_verified": False,
            "phase_apparent_l1_va": 0.0, "phase_apparent_l2_va": 0.0,
            "phase_apparent_l3_va": 0.0, "apparent_power_va": 0.0, "power_factor": 0.0,
            "phases_in_use": 0, "phases_actual": 0, "driver_status_valid": False,
            "driver_status_stale": True, "driver_status_degraded": True,
            "driver_status_age_s": round(float(age_s), 1),
            "driver_status_reason": str(reason or "status_unavailable"),
            "driver_status_last_sample_ts": int(now_value),
            "driver_status_last_ok_ts": int(float(box.get("_status_last_ok_ts", 0.0) or 0.0)),
            "charge_contract": {}, "charge_truth": "unknown",
            "charge_source": "driver_status_stale",
        })
        _invalidate_native_status(
            status,
            seed_status,
            fallback=str(reason or "status_unavailable"),
        )
        if status.get("phases_target") is None:
            status["phases_target"] = 0
        return status

    def status_or_stale(self, c_data, raw_status, *, now_ts=None, stale_guard_s=45.0,
                        measurement_now_ts=None):
        now = time.time() if now_ts is None else float(now_ts)
        measurement_now = now if measurement_now_ts is None else measurement_now_ts
        measurement = self._measurement(c_data, raw_status, measurement_now)
        status = self._legacy_status_or_stale(c_data, raw_status, now_ts=now, stale_guard_s=stale_guard_s)
        # Alte Statusfelder und die alte observation bleiben bis zur gemeinsamen
        # Umstellung der Regel-Leser unverändert.
        if measurement is not None:
            status["measurement"] = measurement
        return status

    @staticmethod
    def _measurement(box, raw_status, now):
        """Einziger Halt des Originalbelegs; unabhängig vom alten Statuscache."""
        box = box if isinstance(box, dict) else {}
        driver = box.get("charger")
        binding_fn = getattr(driver, "measurement_binding", None)
        if not callable(binding_fn):
            return None
        binding = binding_fn()
        if not isinstance(binding, dict):
            return None
        if box.get("_physical_output_blocked") or getattr(driver, "_physical_output_blocked", False):
            binding["role"] = "measure_only"
        previous = box.get("_measurement_last_good")
        if isinstance(previous, dict) and any(previous.get(k) != binding.get(k) for k in ("id", "identity", "type", "role")):
            box.pop("_measurement_last_good", None)
            previous = None
        if previous is None:
            restored = box.pop("_measurement_restore_detail", None)
            if isinstance(restored, dict):
                previous = read_wallbox_measurement(restored, now, binding=binding)
                if previous["valid"]:
                    box["_measurement_last_good"] = previous
                elif not previous.get("source"):
                    previous = None
        if isinstance(previous, dict):
            previous = read_wallbox_measurement({"measurement": previous}, now, binding=binding)
        probe = raw_status.get("_measurement_probe") if isinstance(raw_status, dict) else None
        reason = (raw_status or {}).get("driver_status_reason") if isinstance(raw_status, dict) else None
        reason = reason or "measurement_response_missing"
        candidate = None
        if isinstance(probe, dict):
            reason = probe.get("reason") or "measurement_response_missing"
            same_binding = bool(binding.get("identity") and all(
                probe.get(k) == binding.get(k) for k in ("id", "identity", "type")))
            values = wallbox_measurement_values(probe.get("values"), native=binding.get("type", "").startswith("e3dc_"))
            candidate = {**probe, **binding, "schema_version": WALLBOX_MEASUREMENT_SCHEMA,
                         "values": values, "sample_valid": same_binding and reason in ("fresh", "goe_power_unit_unproven")
                         and any(value is not None for key, value in values.items()
                                 if key not in ("apparent_power_va", "power_factor")),
                         "valid": same_binding and reason == "fresh" and values["power_w"] is not None,
                         "freshness": "fresh"}
            sample = candidate.get("sample_ts")
            candidate["valid_until_ts"] = sample + WALLBOX_MEASUREMENT_MAX_AGE_S if type(sample) in (int, float) and math.isfinite(sample) else None
            candidate["valid_for_s"] = WALLBOX_MEASUREMENT_MAX_AGE_S
            candidate = read_wallbox_measurement({"measurement": candidate}, now, binding=binding)
            if candidate["valid"] and (not previous or previous.get("sample_ts") is None
                                       or candidate["sample_ts"] > previous["sample_ts"]
                                       or (not previous["valid"] and previous["sample_ts"] > now + 2)):
                box["_measurement_last_good"] = candidate
                return candidate
            if not same_binding:
                reason = "measurement_identity_mismatch"
            elif candidate["valid"]:
                reason = "measurement_original_time_unchanged"
            elif reason == "fresh":
                reason = candidate["reason"] if values["power_w"] is not None else "measurement_power_missing"
        if previous is not None:
            # Bei einer Teilantwort bleibt die frühere ganze Probe erhalten.
            previous["reason"] = reason
            previous["freshness"] = "held" if previous["valid"] else "unknown"
            if previous["valid"] or candidate is None or not candidate["sample_valid"]:
                return previous
        if candidate is not None and same_binding:
            # Auch eine unbestätigte Originalzeit oder ein fehlender Kanal
            # behalten den bekannten Messweg und den Fehlergrund.
            return candidate
        return read_wallbox_measurement({"measurement": {
            **binding, "schema_version": WALLBOX_MEASUREMENT_SCHEMA,
            "valid": False, "reason": reason, "freshness": "unknown",
        }}, now, binding=binding)

    def _legacy_status_or_stale(self, c_data, raw_status, *, now_ts=None, stale_guard_s=45.0):
        now_value = time.time() if now_ts is None else float(now_ts)
        box = c_data if isinstance(c_data, dict) else {}
        if raw_status is None:
            # Ein Transportfehler liefert keinen Messwert. Sein neutraler Grund
            # muss dennoch durch den bestehenden Manager-Export gelangen.
            driver_state = getattr(box.get("charger"), "state", {})
            reason = driver_state.get("driver_status_reason") if isinstance(driver_state, dict) else None
            if isinstance(reason, str) and reason.startswith("openwb_"):
                raw_status = {key: driver_state[key] for key in self.diagnostic_keys if key in driver_state}
                raw_status.update(driver_status_valid=False, driver_status_reason=reason, cp_id=driver_state.get("cp_id"))
        raw_invalid = bool(isinstance(raw_status, dict) and (
            raw_status.get("driver_status_valid") is False
            or raw_status.get("driver_status_stale") is True
            or raw_status.get("driver_status_degraded") is True
            or raw_status.get("driver_status_plausible") is False
            or raw_status.get("driver_status_glitch") is True
            or (
                _native_status_present(raw_status)
                and raw_status.get("wb_status_valid") is not True
            )
        ))
        if isinstance(raw_status, dict) and raw_status and not raw_invalid:
            raw_status.update({
                "driver_status_valid": True, "driver_status_stale": False,
                "driver_status_degraded": False, "driver_status_age_s": 0.0,
                "driver_status_reason": str(raw_status.get("driver_status_reason") or "fresh"),
                "driver_status_last_sample_ts": int(now_value),
                "driver_status_last_ok_ts": int(now_value),
            })
            # Veröffentlichter Ablauf ergänzt die engeren Altersgrenzen der Leser.
            # Eine Übergabe mit stale_guard_s=0 verbietet Ersatzproben;
            # sie macht den gerade gelesenen Messwert nicht sofort ungültig.
            sample_guard_s = float(stale_guard_s) if float(stale_guard_s) > 0 else STATUS_STALE_DEFAULT_S
            deadline = now_value + sample_guard_s
            source_deadline = raw_status.get("driver_status_valid_until_ts")
            if "source_progress_ts" in raw_status and type(source_deadline) in (int, float) and math.isfinite(source_deadline):
                deadline = min(deadline, source_deadline)
            raw_status["driver_status_valid_until_ts"] = deadline
            raw_status["driver_status_valid_for_s"] = sample_guard_s
            values = raw_status.get("observation_values")
            power = values.get("power_w") if isinstance(values, dict) else raw_status.get("real_power_w", raw_status.get("power_w"))
            power_valid = type(power) in (int, float) and math.isfinite(power) and power >= 0
            if power_valid:
                box.pop("_wallbox_data_outage_since_ts", None)
            else:
                box.setdefault("_wallbox_data_outage_since_ts", now_value)
            raw_status["wallbox_data_outage_since_ts"] = box.get("_wallbox_data_outage_since_ts")
            box["_status_last_ok_ts"] = now_value
            box["_status_last_fail_ts"] = 0.0
            box["_status_stale_logged"] = False
            box["last_valid"] = dict(raw_status)
            return raw_status
        if isinstance(raw_status, dict):
            box["_last_invalid_status"] = dict(raw_status)

        since = box.setdefault("_wallbox_data_outage_since_ts", now_value)
        last_ok_ts = float(box.get("_status_last_ok_ts", 0.0) or 0.0)
        last_status = box.get("last_valid")
        age_s = now_value - last_ok_ts if last_ok_ts > 0.0 else 999999.0
        box["_status_last_fail_ts"] = now_value
        if isinstance(last_status, dict) and age_s <= float(stale_guard_s):
            status = dict(last_status)
            status["wallbox_data_outage_since_ts"] = since
            status.update({
                "driver_status_valid": False, "driver_status_degraded": True,
                "driver_status_stale": False, "driver_status_age_s": round(float(age_s), 1),
                "driver_status_reason": str(
                    (raw_status or {}).get("driver_status_glitch_reason")
                    or (raw_status or {}).get("driver_status_reason")
                    or "last_good_within_grace"
                ),
                "driver_status_last_sample_ts": int(now_value),
                "driver_status_last_ok_ts": int(last_ok_ts),
            })
            for key in ('openwb_mqtt_field_age_s', 'openwb_mqtt_field_received_ts', 'openwb_mqtt_field_reason', 'openwb_mqtt_status_reason', 'openwb_status_fallback_reason', 'openwb_simpleapi_status_ts') + ("driver_status_source", "driver_status_plausible", "driver_status_glitch", "driver_status_glitch_reason", "driver_status_last_good_ts", "cp_id"):
                if isinstance(raw_status, dict) and key in raw_status:
                    status[key] = raw_status[key]
            _invalidate_native_status(
                status,
                raw_status,
                last_status,
                fallback=str(status.get("driver_status_reason") or "last_good_within_grace"),
            )
            return status

        if not box.get("_status_stale_logged", False):
            try:
                self.logger.warning(
                    "WB%d Status stale: keine frischen Treiberdaten seit %.0fs, Messwerte werden entwertet."
                    % (int(box.get("id", 0) or 0), float(age_s))
                )
            except Exception:
                pass
            box["_status_stale_logged"] = True
        stale_reason = (
            (raw_status or {}).get("driver_status_glitch_reason")
            or (raw_status or {}).get("driver_status_reason")
            or "status_timeout"
        )
        stale = self.safe_stale_status(box, now_ts=now_value, age_s=age_s, reason=str(stale_reason))
        for key in ('openwb_mqtt_field_age_s', 'openwb_mqtt_field_received_ts', 'openwb_mqtt_field_reason', 'openwb_mqtt_status_reason', 'openwb_status_fallback_reason', 'openwb_simpleapi_status_ts') + ("driver_status_source", "cp_id"):
            if isinstance(raw_status, dict) and key in raw_status:
                stale[key] = raw_status[key]
        stale["wallbox_data_outage_since_ts"] = since
        return stale
