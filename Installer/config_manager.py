import os
import json
import logging
import re
import shutil
import datetime
import sys
import stat
import tempfile

# Standard-Ausgabe auf UTF-8 erzwingen
try:
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
    else:
        sys.stdout.reconfigure(encoding='utf-8')\

except Exception:
    pass

from .utils import run_command
from .installer_config import (
    WEB_CONFIG_START_DEFAULTS,
    apply_web_config_start_defaults,
    get_install_path,
    get_install_user,
    load_config,
)
from . import config_secret_permissions as _config_secret_permissions
from .config_secret_permissions import apply_config_secret_permissions, config_secret_dir_mode_text, config_secret_file_mode_text
from .logging_manager import get_or_create_logger, log_task_completed, log_error, log_warning
from .aux_inverter_contract import (
    CONTRACT_REASON_KEY as AUX_INVERTER_CONTRACT_REASON_KEY,
    CONTRACT_STATUS_KEY as AUX_INVERTER_CONTRACT_STATUS_KEY,
    migrate_config_file as migrate_aux_inverter_config_file,
)

INSTALL_PATH = get_install_path()
INSTALLER_DIR = os.path.dirname(os.path.abspath(__file__))
V4_CONFIG_FILE = '/var/www/html/data/e3dc_v4.json'

GREEN = '\033[92m'
RED   = '\033[91m'
RESET = '\033[0m'


def _is_secret_config_key(key):
    # Ein laufender Alt-Updater kann config_secret_permissions noch in der
    # alten Generation geladen haben; dann bleibt jeder Wert maskiert.
    checker = getattr(_config_secret_permissions, 'is_secret_config_key', None)
    return True if checker is None else bool(checker(key))

# =============================================================================
# V4-SCHLÜSSEL-INVENTAR (kanonische Liste aller gültigen Konfigurationsschlüssel)
# Strukturiert in logische Blöcke. NUR diese Schlüssel werden in e3dc_v4.json
# zugelassen – alles andere (Laufzeitzustände, Eba-M-Altlasten) wird entfernt.
# =============================================================================

# --- Block 1: E3DC Verbindung ---
V4_BLOCK_CONNECTION = {
    'server_ip', 'server_port',
    'e3dc_user', 'e3dc_password', 'aes_password',
    'wurzelzaehler',
    'live_grid_pm_delta_soft_threshold_w',
    # Zusatzwechselrichter per Modbus TCP (nur lesend, Diagnose;
    # die Regelung nutzt weiterhin den E3DC-Messwert Ext_PV_Power).
    'ext_inverter_type', 'ext_inverter_ip', 'ext_inverter_port',
    'ext_inverter_unit_id', 'ext_inverter_poll_s',
    # Weitere E3DC einer Farm (Name und Adresse als JSON-Text, nur Anzeige).
    'farm_devices_config',
}

# --- Block 2: PV-Anlage & Standort ---
V4_BLOCK_PV = {
    'hoehe', 'laenge',
    'openmeteo',
    'forecast1', 'forecast2', 'forecast3',  # Dachflächen (Neigung/Azimut/kWp)
    'solcast_api_key', 'solcast_api_key_2',
    'solcast_calls_per_day', 'solcast_calls_per_day_2',
    'solcast_resource_id', 'solcast_resource_id_2', 'solcast_resource_id_3', 'solcast_resource_id_4',
    'solcast_api_slot_fc1', 'solcast_api_slot_fc2', 'solcast_api_slot_fc3', 'solcast_api_slot_fc4',
    'pv_forecast_coupling_fc1', 'pv_forecast_coupling_fc2',
    'pv_forecast_coupling_fc3', 'pv_forecast_coupling_fc4',
    # Stringzuordnung je Dachfläche für den Schneeschalter (leer = keine Zuordnung).
    'pv_forecast_strings_fc1', 'pv_forecast_strings_fc2',
    'pv_forecast_strings_fc3', 'pv_forecast_strings_fc4',
    # Versionierter V4-JSON-Vertrag: Gruppen, Flächen und Providerbindungen.
    # Legacy forecast*/FC-Felder bleiben parallel lesbar und werden nicht ersetzt.
    'pv_forecast_topology_config',
    'pv_e3dc_dc_inverter_limit_w', 'pv_external_ac_inverter_limit_w',
    'pv_external_ac_observation_mode',
    'forecast_diagnostics_enable',
    'ml_home_cap_kw',   # Max. Hausverbrauch im ML-Training (kW) – verhindert WB-Artefakte
    'ml_home_daily_cap_kwh', 'ml_training_legacy_source',
}

# --- Block 3: Energiepreise & Tarife ---
V4_BLOCK_TARIFF = {
    'cost_accounting_quarterhour_enable',
    'awattar', 'awmwst', 'awnebenkosten', 'awreserve', 'awsimulation',
    'strompreis_basis', 'strompreis_cheap', 'strompreis_uht', 'strompreis_spezial',
    'stromtarif_typ', 'tariff_provider', 'tibber_api_token', 'tibber_home_id',
    'entsoe_api_token',
    'grid_friendly_mode',
    # Abrechnungsfeste 15-Minuten-Bezugsbegrenzung; Storage Manager bleibt Owner.
    'peak_shaving_enable', 'peak_shaving_grid_import_limit_w',
    'peak_shaving_reserve_soc_pct', 'peak_shaving_max_discharge_w',
    'peak_shaving_grid_recharge_enable', 'peak_shaving_recharge_max_w',
    'peak_shaving_control_margin_w', 'peak_shaving_hysteresis_w',
    'peak_shaving_soc_hysteresis_pct', 'peak_shaving_max_sample_gap_s',
    # Negativpreis-Boost: Zusatz im Marktpfad, Verbraucher einzeln freigeben.
    'cheap_grid_boost_enable',
    'cheap_grid_battery_enable', 'cheap_grid_wallbox_enable',
    'cheap_grid_heatpump_enable', 'cheap_grid_heater_enable',
    'cheap_grid_battery_max_soc', 'cheap_grid_battery_max_w',
    'cheap_grid_pv_buffer_pct',
    'ems_budget_runtime_enable',
    'heat_heater_grid_boost_enable', 'heat_heater_grid_boost_ack',
    'heat_heater_grid_boost_requires_deficit',
    'heat_heater_grid_boost_price_limit_ct', 'heat_heater_grid_boost_max_w',
    'heat_heater_min_temp_c', 'heat_heater_max_temp_c',
    'heat_wp_daily_kwh',
    # Preisbasierte Speicherregelung: gemeinsame Marktökonomie ohne Direktvermarktungszwang.
    # Ladeprofil (economic|balanced|comfort|custom) und Komfort-Preislimit.
    'market_charge_profile', 'market_price_limit_ct', 'market_comfort_max_soc_pct',
    'market_min_margin_pct', 'market_safety_correction_ct_per_kwh',
    'market_degradation_ct_per_kwh', 'market_roundtrip_efficiency_pct',
    'market_grid_charge_min_job_wh', 'market_grid_charge_min_job_pct',
    'market_autarky_first_enable', 'market_autarky_low_soc_pct',
    'market_autarky_horizon_buffer_wh',
    'market_target_hysteresis_pct', 'market_owner_dwell_s',
    'market_late_fill_buffer_pct', 'market_late_fill_safety_min',
    'market_battery_grid_charge_enable', 'market_battery_hold_enable',
    'market_wallbox_enable',
    'market_heatpump_enable', 'market_heater_enable',
    # Direktvermarktung: nur Konfigurationsrahmen; Storage Manager bleibt alleiniger Owner.
    'direct_marketing_enable', 'direct_marketing_mode', 'direct_marketing_profit_profile', 'direct_marketing_provider_name',
    'direct_marketing_settlement_basis', 'direct_marketing_revenue_offset_ct',
    'direct_marketing_fee_ct_per_kwh', 'direct_marketing_fee_pct', 'direct_marketing_monthly_fee_eur',
    'direct_marketing_variable_fee_basis', 'direct_marketing_variable_fee_basis_ct_per_kwh',
    'direct_marketing_service_vat_pct', 'direct_marketing_input_vat_recoverable',
    'direct_marketing_installed_kwp', 'direct_marketing_balancing_cost_eur_per_kwp_month',
    'direct_marketing_balancing_cost_actual_eur_per_kwp_month',
    'direct_marketing_min_margin_pct', 'direct_marketing_min_profit_ct_per_kwh',
    'direct_marketing_min_window_profit_eur', 'direct_marketing_min_export_energy_kwh',
    'direct_marketing_min_export_window_min', 'direct_marketing_preferred_export_plateau_min',
    'direct_marketing_price_plateau_tolerance_ct', 'direct_marketing_max_daily_export_kwh',
    'direct_marketing_deep_cycle_threshold_pct', 'direct_marketing_deep_cycle_lcos_factor',
    'direct_marketing_profit_hold_ct_per_kwh', 'direct_marketing_margin_hold_pct',
    'direct_marketing_degradation_ct_per_kwh', 'direct_marketing_roundtrip_efficiency_pct',
    'direct_marketing_safety_margin_ct_per_kwh', 'direct_marketing_export_enable',
    'direct_marketing_grid_charge_enable', 'direct_marketing_arbitrage_enable',
    'direct_marketing_arbitrage_experimental_enable',
    'direct_marketing_pv_store_enable', 'direct_marketing_pv_store_threshold_ct',
    'direct_marketing_pv_store_max_w', 'direct_marketing_pv_store_min_surplus_w',
    'direct_marketing_pv_store_import_guard_w', 'direct_marketing_pv_store_min_hold_s',
    'direct_marketing_pv_store_ramp_step_w', 'direct_marketing_pv_store_dc_only_enable',
    'direct_marketing_aux_inverter_ac_storage_enable',
    'direct_marketing_aux_inverter_ac_storage_mode', 'direct_marketing_pv_store_aux_ac_mode',
    'direct_marketing_aux_inverter_ac_forecast_confidence_pct',
    'direct_marketing_aux_inverter_ac_deadband_wh',
    'direct_marketing_aux_inverter_ac_min_margin_ct_per_kwh',
    'direct_marketing_aux_inverter_ac_protected_target_soc_pct',
    'direct_marketing_aux_inverter_ac_grid_import_guard_w',
    'direct_marketing_pv_store_dc_charge_efficiency_pct',
    'direct_marketing_pv_store_aux_ac_charge_efficiency_pct',
    'direct_marketing_pv_store_discharge_efficiency_pct',
    'direct_marketing_pv_store_external_ac_guard_w',
    'direct_marketing_pv_store_export_limit_guard_w', 'direct_marketing_pv_store_export_limit_ramp_bypass_w',
    'direct_marketing_price_max_age_s',
    'direct_marketing_v2x_discharge_enable', 'direct_marketing_max_export_w',
    'direct_marketing_min_grid_export_w', 'direct_marketing_max_grid_charge_w', 'direct_marketing_max_cycles_per_day',
    'direct_marketing_home_reserve_soc_pct', 'direct_marketing_night_reserve_soc_pct',
    'direct_marketing_morning_export_target_soc_pct', 'direct_marketing_negative_price_no_export',
    'direct_marketing_e3dc_export_execution_owner',
    'direct_marketing_negative_headroom_enable', 'direct_marketing_negative_headroom_lookahead_min',
    'direct_marketing_negative_headroom_min_window_min', 'direct_marketing_negative_headroom_min_surplus_wh',
    'direct_marketing_negative_headroom_buffer_pct',
    'direct_marketing_low_price_headroom_enable',
    'direct_marketing_passive_normal_zero_charge_enable',
    'direct_marketing_low_price_no_export', 'direct_marketing_keep_headroom_pct',
    'direct_marketing_negative_price_charge_target_soc_pct',
    'direct_marketing_low_price_curtail_enable', 'direct_marketing_low_price_curtail_limit_w',
    'direct_marketing_market_value_solar_enable', 'direct_marketing_market_value_solar_source',
    'direct_marketing_aux_inverter_shelly_override', 'direct_marketing_aux_inverter_shelly_ip',
    'direct_marketing_aux_inverter_shelly_invert', 'direct_marketing_aux_inverter_shelly_dynamic_unblock_enable',
    'direct_marketing_aux_inverter_shelly_unblock_threshold_w',
    AUX_INVERTER_CONTRACT_STATUS_KEY, AUX_INVERTER_CONTRACT_REASON_KEY,
    'netztransparenz_client_id', 'netztransparenz_client_secret',
    'direct_marketing_eeg_enable', 'direct_marketing_eeg_commissioning_date',
    'direct_marketing_eeg_support_years', 'direct_marketing_eeg_tariff_tiers',
    'direct_marketing_eeg_rate_source', 'direct_marketing_eeg_system_type',
    'direct_marketing_eeg_feed_type', 'direct_marketing_eeg_compensation_basis',
    'direct_marketing_eeg_smart_meter_date', 'direct_marketing_eeg_negative_price_voluntary',
    'direct_marketing_eeg_part2_commissioning_date', 'direct_marketing_eeg_part2_kwp',
    'direct_marketing_eeg_part2_tariff_ct', 'grid_base_fee_eur_month',
    'direct_marketing_eeg_grid_export_risk_ack',
}

# --- Block 4: Speicher-Manager (Ersatzwerte) ---
V4_BLOCK_STORAGE = {
    'storage_regulation_enabled', 'storage_regulation_changed_ts',
    'speichergroesse',           # Batteriegröße kWh (Fallback wenn RSCP nicht liefert)
    'maximumladeleistung',       # Max Ladeleistung W (Lade-Limit)
    'maximaleentladeleistung',   # Max Entladeleistung W
    'ems_budget_runtime_enable',
    # Kanonischer Storage-Dispatch: fehlend/unbekannt bleibt strikt Shadow.
    'storage_dispatch_runtime_mode', 'storage_dispatch_activation_gate',
    'storage_dispatch_activation_evidence_sha256',
    'storage_dispatch_activation_candidate_fingerprint',
    'storage_dispatch_runtime_budget_ms',
    'einspeiselimit',            # Einspeise-Limit W (für PV-Derating)
    'storage_curve_target_mode',
    # Prognose-100 später Vollstand nur mit Grund (0 = nie) und Kurvenende-Puffer (30–120 min).
    'storage_forecast100_late_full_guard_enable', 'storage_curve_end_guard_min',
    'storage_dc_first_charge_limit_enable',
    'storage_curve_charge_servo_mode', 'storage_curve_charge_servo_min_w',
    'storage_curve_charge_servo_deadband_w', 'storage_curve_charge_servo_step_up_w',
    'storage_curve_charge_servo_step_down_w', 'storage_curve_charge_servo_max_age_s',
    'storage_target_soc', 'storage_morning_soc',
    'storage_morning_hour', 'storage_predump_min_soc',
    'predump_enable', 'storage_headroom_discharge_enable',
    'storage_headroom_discharge_daily_limit_pct', 'storage_headroom_discharge_cooldown_min',
    'storage_headroom_discharge_target_plateau_margin_pct',
    'hard_predump_enable', 'hard_predump_target_soc',
    'hard_predump_grid_enable', 'hard_predump_grid_max_w',
    'predump_wallbox_enable', 'predump_heatpump_enable', 'predump_heater_enable',
    'predump_grid_guard_w', 'predump_pause_grid_guard_w',
    'storage_absorb_pct', 'storage_release_pct',
    'storage_hysteresis_cycles', 'ep_reserve_pct',
    # Einstellbare Zwischenziele für mehrteilige Ladekurve
    'storage_mid_target_soc',   # Frühes Zwischenziel (0=aus, z. B. 60)
    'storage_mid_hour',         # Ziel-Uhrzeit für frühes Zwischenziel
    'storage_noon_target_soc',  # Soll-SoC bis noon_hour (0=aus, z.B. 85)
    'storage_noon_hour',        # Ziel-Uhrzeit für Zwischenziel (z. B. 14 = 14:00 Uhr)
    # Akkuplatz vor negativen Börsenpreisen freihalten (experimentell, Standard aus, Entscheidung bis 31.10.2027).
    'storage_negative_price_hold_enable',
    # Dafür vorher ins Netz entladen (experimentell, Standard aus, Entscheidung bis 31.10.2027).
    'storage_negative_price_grid_discharge_enable',
    'storage_emergency_noon_target_soc',
    'storage_emergency_forecast_factor',
    'storage_manual_override_max_age_h',
    # Unwetterwächter: Wetterwarnungen können nur warnen oder die Ladekurve anheben.
    'storm_guard_mode', 'storm_guard_min_level',
    'storm_guard_precharge_lead_min', 'storm_guard_min_precharge_kwh',
    'storm_guard_max_soc', 'storm_guard_grid_enable', 'storm_guard_grid_min_level',
    'storm_guard_grid_morning_soc',
    # Netz-Laden / Preis-Override Schwellen (storage_manager.py price_override())
    'netz_laden_enable',          # 1 = Netzladen bei günstigen Preisen aktiv
    'grid_discharge_enable',      # 1 = Netz-Entladen bei teuren Preisen aktiv
    'netz_laden_price_limit',     # Max. Endkundenpreis ct/kWh für Günstig-Trigger (Standard 20.0)
    'netz_entladen_price_limit',  # Min. Endkundenpreis ct/kWh für Teuer-Trigger (Standard 35.0)
    'grid_max_reserve_amp',       # Reserve am Hausanschluss für echtes Preis-Netzladen
    # Firmware-Quirk Workaround (E3DC P10_2026_02 ignoriert SET_MAX_CHARGE_POWER)
    'storage_ems_charge_quirk',     # 1 = EMS_CHARGE statt set_limit() oberhalb der Kurve
    # Trajectory-Clamping (Ladekurve aus target_timeline aktiv verfolgen)
    'pd_eco_min', 'pd_eco_max', 'pd_max_hours', 'eco_dump_regelbuffer_pct',
    'eco_dump_min_soc',           # Altbestandsalias; storage_predump_min_soc bleibt führend
    'abregel_puffer_w', 'abregel_hysterese_w', 'abregel_min_charge_w',
    'abregel_auto_band_w', 'abregel_auto_grace_s',
    'tl_autodump_enable', 'tl_autodump_start_pct',
    'tl_autodump_release_pct', 'tl_autodump_horizon_h',
    'tl_autodump_min_w',
    'tl_tolerance_pct',    # % SOC Toleranzband oberhalb der Kurve bevor Bremse greift (default 3.0)
    'tl_emergency_tolerance_pct', # Mindest-Toleranz für harte TL-Notbremse (Standard 30.0)
    'tl_lookahead_h',      # Stunden Vorausschau für iFc-Zwischenziel (Standard 2.0)
    'tl_grid_limit_w',     # Max. Netzbezug (W), bevor die Bremse aufgehoben wird (Netzwächter, Standard 100)
    # Stellwerte des Kurvenreglers (ParallelStorageRegulator).
    'storage_parallel_curve_tolerance_pct',
    'storage_parallel_wb_hold_s', 'storage_parallel_auto_hold_s',
    'storage_parallel_wb_auto_grid_abort_w', 'storage_parallel_grid_relief_enter_w',
    'storage_curve_mode_wallbox_discharge_protect',
    'storage_backup_hold_enable', 'storage_backup_energy_kwh', 'storage_backup_reference_time', 'storage_backup_until_time', 'storage_backup_grid_charge_enable', 'storage_backup_grid_price_limit_ct', 'storage_backup_grid_max_w',
    # Neue Speicherregelung führt den Speicher (experimentell, Standard aus); wirkt ab dem nächsten Dienststart.
    'speicherkern_fuehrung_enable',
    # Testschalter: Führung auch bei Direktvermarktung (experimentell, Standard aus, Prüftermin 30.09.2027).
    'speicherkern_fuehrung_dv_test_enable',
    'speicherkern_wiedergabe_enable',  # Vergleich auf Ramdisk, experimentell bis 31.03.2027, Standard aus
    # Akkustützung nach Korridorlage: Mindest-
    # Hausgrundlast der Vor-Klemme und Messreserve der PV-only-Entladeklemme.
    # Beide liest storage_manager.py; ohne Inventar-Eintrag entfernte
    # cleanup_v4_config() sie als unbekannt.
    'wb_curve_house_baseline_min_w', 'wb_curve_pv_only_house_reserve_w',
    # Wärmepumpe im Hauswert – auto (Heuristik) /
    # include (Home = max(0, Home_roh − WP)) / separate (WP zusätzlich). Gelesen
    # in storage_manager.augment_consumer_live; ohne
    # Inventar-Eintrag entfernte cleanup_v4_config() den Schlüssel als unbekannt.
    'storage_home_wp_split',
    # Nur Inventar (kein Editor/Validator). Gelesen in
    # storage_simulator.py (adaptiver Komfort-SoC, Standard an / 80 % / 25 kWh);
    # ohne Inventar-Eintrag entfernt cleanup_v4_config() sie.
    'storage_adaptive_comfort_enable', 'storage_adaptive_comfort_soc',
    'storage_adaptive_large_storage_kwh',
    'storage_live_stale_guard_s', 'storage_parallel_curve_charge_reenter_w',
    'storage_parallel_curve_guard_enter_below_pct',
    'storage_auto_limit_heartbeat_enable', 'storage_auto_limit_heartbeat_s',
    # Versteckter Rückweg der Schreibbremse (Standard 1); nur Inventar.
    'storage_curve_frame_write_brake_enable',
    'storage_curve_latest_charge_freeze_s', 'storage_curve_latest_charge_replan_margin_s',
    'storage_curve_shortfall_late_catchup_enter_w',
    'storage_decision_history_enable', 'storage_decision_history_max_bytes',
    'storage_decision_history_retention_days', 'storage_decision_history_interval_s',
    'wallbox_decision_history_enable', 'wallbox_decision_history_max_bytes',
    'wallbox_decision_history_retention_days', 'wallbox_decision_history_interval_s',
    'energy_decision_history_enable', 'energy_decision_history_max_bytes',
    'energy_decision_history_retention_days', 'energy_decision_history_interval_s',
    'e3dc_live_persistent_connection', 'e3dc_live_static_poll_s',
    'e3dc_live_history_poll_s', 'e3dc_live_system_poll_s',
    # Explizite Zeitfenster für große, statische Fremdlasten.
    'planned_load_enable', 'planned_load_min_power_w',
    'planned_load_min_duration_min', 'planned_load_confirm_grace_min',
    'planned_load_late_grace_min', 'planned_load_early_grace_min',
    'planned_load_support_min_price_ct', 'planned_load_support_min_soc',
    'planned_load_support_max_kwh', 'planned_load_support_pv_recovery_factor',
    'planned_load_windows',
}

# --- Block 5: Preis-/KI-Logik ---
V4_BLOCK_INTELLIGENCE = {
    'super_intelligence_enable', 'super_intelligence_deadline',
    'heat_tariff_shift_mode', 'heat_tariff_shift_windows', 'heat_tariff_shift_ww_lead_min', 'heat_grid_boost_max_outdoor_c',
    'price_boost_enable', 'heat_price_boost_scope',
    'heat_price_boost_windows', 'price_limit', 'price_hard_limit',
    'price_pause_limit', 'price_min_duration', 'price_max_daily',
    'morning_boost_enable', 'morning_boost_prio', 'morning_boost_wb_power',
    'morning_boost_deadline', 'morning_boost_target_soc',
    'morning_boost_min_hours', 'morning_boost_min_pv_pct',
    'consumer_priority_order', 'consumer_priority_wp_runon_s',
    'show_forecast', 'frontend_variant', 'frontend_detail_mode',
    'check_updates', 'auto_update_enable', 'auto_update_time',
}

# --- Block 6: Wallbox ---
V4_BLOCK_WALLBOX = {
    'wb1_locked', 'wb2_locked', 'wb1_manual_pause', 'wb2_manual_pause',
    'wb_native_enable', 'wb_native_type', 'wb_native_ip',
    'wb_native_type2', 'wb_native_ip2',
    'wb1_e3dc_wbchar6_compat_enable', 'wb2_e3dc_wbchar6_compat_enable',
    'wb_e3dc_compat_migration_status',
    # Experimenteller E3DC-Direktvertrag für Phasenwechsel (Standard aus),
    # global und je Wallbox; ohne Inventar-Eintrag entfernt cleanup_v4_config() ihn.
    'wb_e3dc_direct_phase_control_enable', 'wb1_e3dc_direct_phase_control_enable',
    'wb2_e3dc_direct_phase_control_enable',
    # Experimentell (Standard aus): Zielladen einer beobachteten openWB in der Prognose, nur Anzeige.
    'wb_openwb_plan_forecast_enable',
    'wb1_e3dc_device_family', 'wb2_e3dc_device_family',
    'wb_e3dc_observe_mode',
    'wb_native_mode', 'wb_native_eco', 'wbmaxladestrom',
    'wb1_max_amp', 'wb2_max_amp',
    'wb1_min_amp', 'wb2_min_amp',
    'wb1_current_step_amp', 'wb2_current_step_amp',
    'wb_surplus_target_grid_w', 'wb_surplus_noise_w',
    'phase_transition_safety_margin_w', 'heatpump_start_settle_s',
    'grid_max_amps', 'grid_max_amps_confirmed', 'grid_max_amps_l1', 'grid_max_amps_l2',
    'grid_max_amps_l3', 'grid_wallbox_reserve_amps',
    'grid_wallbox_reserve_amps_l1', 'grid_wallbox_reserve_amps_l2',
    'grid_wallbox_reserve_amps_l3', 'dvcarlimit',
    # 1p-Deckel openWB Pro aus Netzphasenmessung –
    # Messbasis (e3dc_pm_active_power | off) und Schieflast-Wächter am Netzpunkt (10–32 A).
    'wb_pcc_phase_basis', 'grid_pcc_imbalance_max_a',
    # Nur Inventar (kein Editor/Validator). Gelesen in wallbox_manager.py
    # (Energie-Phasenpolitik 1p→3p: Export-Wh-Konto, Marge, Hochschaltpuffer,
    # Netzfreigabe; Zeitkonstante der Deckel-Anhebung); ohne Inventar-Eintrag
    # entfernt cleanup_v4_config() sie.
    'wb_phase_energy_policy_enable', 'wb_phase_up_export_wh',
    'wb_phase_up_export_margin_w', 'wb_phase_up_buffer_w',
    'wb_phase_up_grid_allow_w', 'wb_stable_follow_hold_s',
    # Symmetrie-Klausel der Hochschaltung 1p→3p (0/1,
    # Standard 0); Schwelle ist der bestehende Schieflastwert grid_pcc_imbalance_max_a.
    'wb_phase_up_symmetry_enable',
    'wb_restart_delay_s', 'wb_min_charge_time_s',
    'wb_cloud_stop_delay_s', 'wb_phase_change_hold_s',
    'wb1_restart_delay_s', 'wb1_min_charge_time_s',
    'wb1_cloud_stop_delay_s', 'wb1_phase_change_hold_s',
    'wb2_restart_delay_s', 'wb2_min_charge_time_s',
    'wb2_cloud_stop_delay_s', 'wb2_phase_change_hold_s',
    'wb_openwb_zero_budget_hold_s',
    # Freigabe-Hysterese + Gnadenfrist des PV-only-Laufhalts.
    'wb_pv_only_release_hold_s', 'wb_pv_only_hold_stale_guard_s',
    # Einschwingfrist des Defizitreglers nach neuem Netzbezug (0 = aus, 0 … 30 s);
    # Editor und Validator. Ohne Inventar-Eintrag entfernte cleanup_v4_config()
    # den Schlüssel bei jedem Docker-Start.
    'wb_grid_import_settle_s',
    # Nur Inventar (kein Editor/Validator). Gelesen in wallbox_manager.py
    # (Wh-Konto des Mindesthalts: Netztoleranz, Schwelle, Leck, Zeitschritt,
    # Entprellung; wbminSoC-Hysterese, Neustart-Abstand, Haltezeit des
    # Untergrenzen-Abstiegs, Phasenbestätigung). Die Doku nennt sie als
    # Stellschrauben; ohne Inventar-Eintrag entfernt cleanup_v4_config() sie.
    'wb_min_current_import_tolerance_w', 'wb_min_current_import_stop_wh',
    'wb_min_current_import_release_w', 'wb_min_current_import_max_step_s',
    'wb_min_current_import_debounce_s',
    'wb_soc_hysterese_pct', 'wb_target_restart_above_wbminsoc_pct',
    'wb_floor_pv_only_phase_down_hold_s', 'wb_phase_confirm_timeout_s',
    # Nur Inventar (kein Editor/Validator). Gelesen in
    # wallbox_manager.py (Wh-Stützkontingent unter der Kurve, Prognose-Stopp-
    # Defizit, Haltezeit nach der Schnellphase); ohne Inventar-Eintrag entfernt
    # cleanup_v4_config() sie.
    'wb_curve_floor_support_wh', 'wb_curve_forecast_stop_shortfall_wh',
    'wb_curve_relief_after_fast_hold_s',
    'openwb_pro_phase_cp_interrupt_duration_s',
    'openwb_pro_phase_restart_delay_s', 'openwb_pro_start_wakeup_delay_s',
    'openwb_pro_automatic_start_cp_enable', 'openwb_pro_start_cp_grace_s',
    # Startfenster/Wiederholzyklus; bisher unsichtbare Startschlüssel ins Inventar.
    'openwb_pro_start_hold_s', 'openwb_pro_start_retry_cycle_s', 'wb_openwb_start_cp_retries',
    'wb_openwb_start_retry_s', 'openwb_pro_start_reject_timeout_s', 'openwb_pro_start_grace_s',
    'wb_openwb_pro_curve_hold_s',
    'wb_native_floor_retry_enable', 'wb1_native_floor_retry_enable', 'wb2_native_floor_retry_enable',
    'wb_shadow_start_delay_s', 'wb_shadow_power_ramp_s',
    'wb_shadow_meter_delay_s', 'wb_shadow_meter_ramp_s',
    'wb_shadow_phase_pause_s', 'wb_shadow_zero_budget_stop_s',
    'wb_shadow_zero_budget_grid_stop_s',
    'wb_openwb_modbus_secondary_enable', 'wb_openwb_modbus_port',
    'wb_openwb_modbus_unit', 'wb_openwb_modbus_connector',
    'wb_openwb_modbus_offset',
    'wb_openwb_primary_enable', 'wb_openwb_auto_discovery',
    'wb_openwb_auto_role_enable', 'wb_openwb_command_fail_limit',
    'wb_openwb_command_block_s',
    # Adresse des openWB-Hauptgeräts, Pflicht im Docker-Bridge-Betrieb mit openWB als HTTP-Secondary.
    'wb_openwb_parent_ip',
    'wbhour', 'wbvon', 'wbbis', 'wb_sofort', 'wb_no_time_limit',
    'wb_battery_departure_window_h',
    'wb_phase_down_delay_s', 'wb_phase_up_forecast_hold_s',
    'wb1_plan_hours', 'wb1_wbvon', 'wb1_wbbis', 'wb1_plan_repeat',
    'wb1_battery_departure_time', 'wb1_battery_departure_window_h',
    'wb1_smart_wbhour_enable', 'wb1_native_eco',
    'wb2_plan_hours', 'wb2_wbvon', 'wb2_wbbis', 'wb2_plan_repeat',
    'wb2_battery_departure_time', 'wb2_battery_departure_window_h',
    'wb2_smart_wbhour_enable', 'wb2_native_eco',
    'wb_native_cp_id',
    'wb1_topic_prefix', 'wb2_topic_prefix',
    'wb1_mode', 'wb1_observe_storage_policy',
    'wb1_car_id', 'wb1_capacity', 'wb1_target_unit', 'wb1_target_kwh', 'wb1_target_soc',
    'wb1_charge_power', 'wb1_max_soc_si',
    'wb1_obc_max_power_kw', 'wb1_obc_max_phases',
    'wb1_grid_phase', 'wb1_grid_phase_rotation',
    'wb1_openwb_pro_1p_max_amp',
    # Angebot der openWB Pro nach dem Abstecken (safe = 0 A, fast_start = 6 A).
    'wb1_openwb_pro_unplug_offer',
    'wb2_mode', 'wb2_observe_storage_policy',
    'wb2_car_id', 'wb2_capacity', 'wb2_target_unit', 'wb2_target_kwh', 'wb2_target_soc',
    'wb2_charge_power', 'wb2_max_soc_si',
    'wb2_obc_max_power_kw', 'wb2_obc_max_phases',
    'wb2_grid_phase', 'wb2_grid_phase_rotation',
    'wb2_openwb_pro_1p_max_amp',
    'wb2_openwb_pro_unplug_offer',
    'smart_wbhour_enable', 'wbcostpowers',
    # Globaler Fahrzeug-Rückfall, wenn wb{n}_* fehlt; gepflegt im Config-Editor
    # unter „Fahrzeug und Ladeziel“.
    'car_capacity', 'car_target_unit', 'car_target_kwh', 'car_target_soc',
    'car_max_soc_si', 'car_charge_power',
    'shelly_wb_ip', 'shelly_wb2_ip',
    'v2h_enable', 'v2h_min_soc', 'v2h_bat_soc_limit',
    'wbminsoc',              # Mindest-SoC der Batterie für Wallbox-Betrieb (Hauspriorität)
}

# --- Block 7: Wärmepumpe / Energie-Manager ---
V4_BLOCK_HEATPUMP = {
    'wp_type', 'wp_source_type', 'wp_page_preview_enable', 'wp_buffer_sensor', 'wp_heating_circuit_pump', 'luxtronik', 'luxtronik_ip',
    'luxtronik_pause_setpoint_c',
    'idm_ip', 'idm_port', 'idm_e_total', 'idm_cooling_boost_min_at',
    'ovum_ip',               # OVUM mit MIRA-Regler (wp_type=8), nur Anzeige
    'wp_power_meter_ip',     # Shelly Pro 3EM für den Gesamtverbrauch (nur wp_type=8, nur gelesen; experimentell, Prüftermin 31.10.2027)
    'wp_outdoor_sensor', 'wp_outdoor_sensor_ip',  # Eigener Außentemperaturfühler (none, shelly, mqtt)
    'idm_pv_surplus_enable', 'idm_pv_surplus_max_kw', 'idm_pv_surplus_min_kw',
    'idm_pv_surplus_ramp_kw', 'idm_pv_surplus_deadband_kw',
    'idm_pv_surplus_heartbeat_s', 'idm_pv_surplus_min_write_interval_s',
    'shelly_sg_ip', 'shelly_pause_ip',
    'auto_mode', 'grid_start_limit',
    'pv_boost_delay', 'stop_delay_minutes', 'wp_min_runtime_min',
    'wp_restart_block_min', 'min_soc',
    'wp_pv_control_mode', 'wp_pv_start_power_w',
    'wp_pv_max_power_w', 'wp_pv_battery_limit_wh', 'wp_pv_grid_limit_wh',
    'wp_pv_battery_max_w', 'wp_pv_grid_max_w', 'wp_pv_reaction_s',
    'wp_pv_start_wait_s', 'wp_pv_handoff_timeout_s',
    'wp_pv_hz_hysteresis_k', 'wp_pv_ww_hysteresis_k', 'wp_pv_boost_release_s',
    'heizgrenze_temp', 'wws', 'www', 'hz', 'khl',
    'pv_pause_enable', 'pv_pause_soc', 'pv_pause_watt',
    'pv_pause_timeout_minutes', 'pv_pause_min_at', 'pv_pause_max_temp_drop',
    'manual_boost_min_soc', 'manual_boost_max_duration',
    'wq_min_temp', 'rl_source',
    'ww_timer_enable', 'wwvon', 'wwbis', 'ww_normal', 'ww_eco',
    # Warmwasser bei negativem Börsenpreis (experimentell, Standard 0 = wie gewohnt, Entscheidung bis 31.10.2027).
    'ww_negative_price_mode', 'ww_heater_power_w', 'ww_heater_wp_max_idle_days',
    'ww_circ_von', 'ww_circ_bis', 'ww_circ_on', 'ww_circ_off', 'ww_circ_boost',
    # Heizstab / Shelly / myPV
    'heizstab', 'heizstab_ip', 'heizstab_port', 'heizstab_type',  # Modbus-IP, Port, Typ (generic | mypv_elwa)
    'heizstab_max_w', 'shelly_heiz_ip', 'shelly_heiz_w',
    'hs_auto_mode', 'hs_min_surplus_w', 'hs_min_soc',
    # Shelly Pro3EM WP-Integration (wp_type=3)
    'shelly_3em_ip',       # IP des Shelly Pro3EM (Energiemessung + optionales Relais)
    'shelly_3em_relay_id', # Relais-ID 0-2 (-1 = nur messen, nicht schalten)
    'shelly_3em_wp_min_w', # WP Mindestleistung als Einschaltschwelle (W)
    'shelly_3em_wp_max_w', # WP-Nennleistung für Budgetberechnung (W)
    'shelly_3em_enable',   # 1=PV-Auto-Schalten, 0=nur Messen
    # E3DC Leistungsmesser WP-Integration (wp_type=6)
    'wp_e3dc_pm_index',    # PM-Index des E3DC-Leistungsmessers (0..7, üblich 1..6)
    # Klimaanlage / gemessener Zusatzverbraucher
    'climate_enable',
    'climate_name',
    'climate_meter_ip',
    'climate_meter_type',
    'climate_meter_phase',
    'climate_meter2_name',
    'climate_meter2_ip',
    'climate_meter2_type',
    'climate_meter2_phase',
    'climate_min_power_w',
    'climate_poll_s',
    'climate_history_enable',
    'climate_history_interval_s',
    'climate_forecast_enable',
    'climate_control_enable',
    'climate_control_provider',
    'climate_control_mode',
    'climate_toshiba_cloud_enable',
    'climate_toshiba_username',
    'climate_toshiba_password',
    'climate_toshiba_device_ids',
    # Klimasteuerung (experimentell, ab Werk aus; Entscheidung über Standard oder Rückbau bis 31.12.2027)
    'climate_power_source',
    # Stiebel Eltron ISG / WPM (wp_type=4)
    'stiebel_isg_ip',
    'stiebel_isg_port',
    'stiebel_isg_device_id',
    'stiebel_isg_power_heating_w',
    'stiebel_isg_power_dhw_w',
    'stiebel_isg_cop_estimate',
    'stiebel_isg_standby_w',
    'stiebel_isg_max_hz',
    'stiebel_isg_hz_power_map',
    'stiebel_isg_scrape_hz_enable',
    'stiebel_isg_web_user',
    'stiebel_isg_web_password',
    'stiebel_isg_power_meter_enable',
    'stiebel_isg_power_meter_ip',
    'stiebel_isg_power_meter_type',
    'stiebel_isg_sg_ready_write',  # Experimentell: SG-Ready-Eingang 1 per Modbus schreiben (Standard 0)
    # Dimplex WPM Touch / NWPM (wp_type=5)
    'dimplex_ip',
    'dimplex_port',
    'dimplex_unit_id',
    'dimplex_wpm_software',
    'dimplex_sg_register',
    'dimplex_modbus_zero_based',
    'dimplex_outdoor_register',
    'dimplex_dhw_register',
    'dimplex_return_register',
    'dimplex_flow_register',
    'dimplex_return_setpoint_register',
    'dimplex_dhw_setpoint_register',
    'dimplex_heat_source_in_register',
    'dimplex_heat_source_out_register',
    'dimplex_cooling_flow_register',
    'dimplex_cooling_return_register',
    'dimplex_cooling_primary_return_register',
    'dimplex_operating_mode_register',
    'dimplex_heat_power_register',
    'dimplex_electric_power_register',
    'dimplex_heartbeat_out_register',
    'dimplex_cop_estimate',
    'dimplex_temp_scale',
    'dimplex_sg_heartbeat_s',
    'dimplex_allow_dark_green',
}

# --- Block 8: Fahrzeuge & Bluelink ---
# Anmeldung mit Benutzer/Passwort/PIN/Marke; der alte Refresh-Token steht in der Sperrliste.
V4_BLOCK_VEHICLE = {
    'bluelink_user', 'bluelink_password', 'bluelink_pin', 'bluelink_brand',
    'bluelink_vin', 'bluelink_car_name',
    'bluelink_interval', 'bluelink_ignore_plug_status',
}

# --- Block 9: Benachrichtigungen ---
V4_BLOCK_NOTIFY = {
    'telegram_token', 'telegram_chat_id', 'telegram_device_name',
    'telegram_status_enable', 'telegram_status_time',
    'telegram_stats_enable', 'telegram_stats_time',
    'telegram_weekly_enable', 'telegram_weekly_time', 'telegram_weekly_day',
    'push_notify_soc', 'push_notify_plugged', 'push_notify_unplugged',
    'push_notify_autostart', 'push_notify_warnings',
    'push_notify_notstrom', 'push_notify_updates',
    # Von webpush_api.php erzeugtes Schlüsselpaar; ohne den privaten Schlüssel sendet Web-Push nichts.
    'push_vapid_public', 'push_vapid_private',
}

# --- Block 10: HA & Netzwerk ---
V4_BLOCK_HA = {
    'ha_mode', 'ha_peer_ip', 'ha_sync_interval',
    'ha_fail_timeout', 'ha_auto_recover', 'ha_auto_failover',
    'shadow_master_url', 'shadow_master_ip', 'shadow_sync_interval_s',
    'shadow_fetch_timeout_s', 'shadow_snapshot_max_age_s',
    'shadow_snapshot_token',
    'mqtt_hub_ip', 'mqtt_hub_port', 'mqtt_hub_user', 'mqtt_hub_pass',
    'mqtt_hub_topic', 'mqtt_hub_repeat_interval_s', 'wp_power_topic', 'mqtt_vehicle_allowlist',
    'mqtt_hub_sub_soc_topic', 'mqtt_hub_sub_soc_name',
    'mqtt_hub_sub_soc_topic_2', 'mqtt_hub_sub_soc_name_2',
    # Direkter externer Wallbox-MQTT-Messwert, z.B. evcc/loadpoints/1/chargePower.
    'wb1_openwb_username', 'wb1_openwb_password', 'wb1_openwb_tls_binding',
    'wb2_openwb_username', 'wb2_openwb_password', 'wb2_openwb_tls_binding',
    'wb_ip', 'wb_topic', 'wb_user', 'wb_pass',
    'wb2_ip', 'wb2_topic', 'wb2_user', 'wb2_pass',
    'mqtt_ha_inbound_enable', 'mqtt_ha_inbound_history_enable',
}

# --- Block 11: Web-UI & System ---
V4_BLOCK_UI = {
    'darkmode', 'web_pin', 'web_remote_pin_optout', 'matter_bridge',
    'pvatmosphere', 'show_forecast', 'frontend_variant', 'frontend_detail_mode',
    'config_secret_protection_mode',
    'check_updates', 'auto_update_enable', 'auto_update_time',
    'logfile', 'ui_energy_flow',
}

# --- Block 8: System, Entwicklung und Altbestand ---
V4_BLOCK_SYSTEM = {
    'e3dcwallboxtxt',
    'installer_debug_console',
    # WICHTIG: Pfade müssen in der V4-JSON bleiben, da PHP sie benötigt!
    'install_user', 'home_dir', 'install_path', 'venv_name', 'venv_path', '_comment'
}

# Gesamtes gültiges Inventar
V4_ALL_KEYS = (
    V4_BLOCK_CONNECTION | V4_BLOCK_PV | V4_BLOCK_TARIFF |
    V4_BLOCK_STORAGE | V4_BLOCK_INTELLIGENCE | V4_BLOCK_WALLBOX |
    V4_BLOCK_HEATPUMP | V4_BLOCK_VEHICLE | V4_BLOCK_NOTIFY |
    V4_BLOCK_HA | V4_BLOCK_UI | V4_BLOCK_SYSTEM
)

V4_LOCAL_PATH_KEYS = {'install_user', 'home_dir', 'install_path', 'venv_name', 'venv_path'}

# Globale Fahrzeug-Rückfallwerte (car_*) werden im Config-Editor gepflegt und nicht
# aus einer alten e3dc.config.txt übernommen. Die Textübernahme prüft weder
# Inline-Kommentare noch Wertebereiche; ein ungültiger Wert bliebe dauerhaft in
# e3dc_v4.json, und die Wallbox-Transaktionsprüfung lehnte danach jede Änderung ab.
V4_TXT_IMPORT_SKIP_KEYS = frozenset({
    'wb1_locked', 'wb2_locked', 'wb1_manual_pause', 'wb2_manual_pause',
    'car_capacity', 'car_target_unit', 'car_target_kwh', 'car_target_soc',
    'car_max_soc_si', 'car_charge_power',
})

# Schlüssel, die NIEMALS in e3dc_v4.json gespeichert werden dürfen
V4_BLACKLIST = {
    # Altlast ohne Wirkung; nach zwei Releases entfernbar.
    'tl_enable', 'storage_pv_floor_ratio', 'storage_pv_floor_threshold_w', 'storage_pv_floor_max_w',
    # Die Leistungsfaktor-Marge im Hausanschluss entfällt; ein Altwert wird ignoriert.
    'wb_pcc_power_factor_margin',
    # Laufzeitzustände (gehören in die Ramdisk)
    'wbhour', 'wb_sofort', 'wb_locked', 'wbbis', 'wbvon', 'wbmode',
    # Lokale Installationspfade sind gültige Metadaten. Import/Rollback schützt sie
    # separat gegen Fremdwerte; Cleanup darf sie nicht zyklisch entfernen.
    # Dopplung
    'config',
    # ===== C++ LEGACY (entfernt mit V4-Pure Migration) =====
    # Speicher-Parameter (nur C++ awattar.cpp / Eba-M relevant)
    'speicherev',       # Ladewirkungsgrad (C++ intern)
    'speichereta',      # Gesamtwirkungsgrad (C++ intern)
    'unload',           # Entladen bis % (C++ intern)
    'ladeschwelle',     # Ladestart SoC (C++ intern)
    'ladeende',         # Ladeende SoC (C++ intern)
    'ladeende2',        # Zweites Ladeende (C++ intern)
    'ladeende2rampe',   # Rampe (C++ intern)
    'winterminimum',    # Winter SoC Minimum (C++ intern)
    'sommermaximum',    # Sommer SoC Maximum (C++ intern)
    'sommerladeende',   # Sommer Ladeende (C++ intern)
    # Prognose-Parameter (nur C++ awattar.cpp relevant)
    'forecastsoc',        # Forecast SoC Ziel (C++ awattar.cpp)
    'forecastconsumption', # Forecast Verbrauch (C++ awattar.cpp)
    'forecastreserve',    # Forecast Reserve (C++ awattar.cpp)
    'forecast4', 'forecast5',  # Zusatz-Arrays (C++ intern, nicht in Python genutzt)
    # Atmosphäre (Installer-Setup nur; nicht im laufenden Betrieb)
    'pvatmosphere',
    # Logfile Pfad (C++ intern; Python nutzt journald/systemd)
    'logfile',
    # Veralteter Altbestandsschalter
    'openwb',
    # Bluelink meldet sich mit Benutzer/Passwort an; der oAuth-Refresh-Token ist Altbestand
    'bluelink_refresh_token',
    'shelly0v10v', 'shelly0v10v_ip', 'shelly0v10vmin', 'shelly0v10vmax',
    'shelly0v10vezh1', 'shelly0v10vezh2', 'shelly0v10vezh3', 'shelly0v10vezh4',
    'tasmota',
    'bwwpein', 'bwwpaus', 'bwwpon', 'bwwpoff', 'bwwpmax', 'bwwpsupport',
    'bwwptasmotadauer', 'bwwptasmota', 'bwwp_power', 'bwwp_port', 'bwwp_ip',
    'mqtt_ip', 'mqtt2_ip', 'mqtt3_ip', 'mqtt4_ip', 'mqtt4_topic', 'mqttavl',
    'forecast4', 'forecast5',
    'wpheizlast', 'wpleistung', 'wpheizgrenze', 'wpnat', 'wpmin', 'wpmax',
    'wppvon', 'wppvoff', 'wphk1', 'wphk1max', 'wphk2on', 'wphk2off',
    'wpehz', 'wpzwe', 'wpzwepvon', 'wpoffset', 'wpdyncop',
    # C++-Altbestand: Schlüssel für den Wallbox-Wirkungsgrad (leere Strings führen zum float()-Abbruch)
    # Großbuchstaben-Duplikate, die config_editor.php fälschlicherweise schreibt
    # (Korrekte Kleinbuchstaben-Keys existieren bereits)
    'GRID_START_LIMIT', 'MIN_SOC', 'HEIZGRENZE_TEMP', 'WWS', 'WWW', 'HZ', 'KHL',
}

# Reihenfolge der Blöcke für die strukturierte JSON-Ausgabe
V4_BLOCK_ORDER = [
    ('E3DC Verbindung',             V4_BLOCK_CONNECTION),
    ('PV-Anlage & Standort',        V4_BLOCK_PV),
    ('Energiepreise & Tarife',      V4_BLOCK_TARIFF),
    ('Speicher-Manager (Gehirn)',   V4_BLOCK_STORAGE),
    ('Preis-/KI-Logik',            V4_BLOCK_INTELLIGENCE),
    ('Wallbox',                     V4_BLOCK_WALLBOX),
    ('Wärmepumpe / Energie-Mgr',  V4_BLOCK_HEATPUMP),
    ('Fahrzeuge & Bluelink',        V4_BLOCK_VEHICLE),
    ('Benachrichtigungen',          V4_BLOCK_NOTIFY),
    ('HA & Netzwerk',               V4_BLOCK_HA),
    ('Web-UI & System',             V4_BLOCK_UI),
]

WALLBOX_TYPE_ALIASES = {
    '': '',
    'none': 'none',
    'off': 'none',
    'disabled': 'none',
    'deaktiviert': 'none',
    'aus': 'none',
    'keine': 'none',
    'keine_wallbox': 'none',
    'no_wallbox': 'none',
    'false': 'none',
    'no': 'none',
    '0': 'none',
    '-1': 'none',
    'goe': 'go-e',
    'go-echarger': 'go-e',
    'openwb-pro': 'openwb_pro',
    'openwbpro': 'openwb_pro',
    'e3dc_multi_connect': 'e3dc_multi',
    'e3dc-multi': 'e3dc_multi',
    'e3dc multi': 'e3dc_multi',
    'multiconnect': 'e3dc_multi',
    'multi_connect': 'e3dc_multi',
    'e3dc_easy': 'e3dc_easy_connect',
    'easy_connect': 'e3dc_easy_connect',
    'e3dc easy connect': 'e3dc_easy_connect',
    'efy': 'e3dc_efy',
    'e3dc efy': 'e3dc_efy',
    'e3dc_legacy': 'e3dc',
    'native': 'e3dc',
}


# =============================================================================
# HILFSFUNKTIONEN
# =============================================================================

def _normalise_wallbox_type(value) -> str:
    """Normalisiert UI-/Alt-Aliase auf die kanonischen V4-Wallbox-Typen."""
    typ = str(value or '').strip().lower()
    return WALLBOX_TYPE_ALIASES.get(typ, typ)


def _normalise_percent(value, fallback: float = 50.0) -> float:
    try:
        if isinstance(value, str):
            value = value.strip().replace(',', '.')
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = fallback
    return max(4.0, min(96.0, round(parsed, 2)))


def _normalise_flow_color(value, fallback: str) -> str:
    raw = str(value or '').strip().lower()
    if len(raw) == 7 and raw.startswith('#'):
        try:
            int(raw[1:], 16)
            return raw
        except ValueError:
            pass
    if len(raw) == 4 and raw.startswith('#'):
        try:
            int(raw[1:], 16)
            return '#' + raw[1] * 2 + raw[2] * 2 + raw[3] * 2
        except ValueError:
            pass
    return fallback


def _farm_flow_keys(values: dict) -> list:
    """Schlüssel der Farmkreise (farm_1 bis farm_99) in einem gespeicherten Layout."""
    return [key for key in values if re.fullmatch(r"farm_[1-9][0-9]?", str(key))]


def _normalise_ui_energy_flow(value) -> dict:
    """Bewahrt das Energiefluss-Layout bei der Bereinigung als strukturierte UI-Konfiguration."""
    if not isinstance(value, dict):
        return {}
    allowed_nodes = ('pv', 'external_pv', 'grid', 'battery', 'home', 'wallbox', 'wallbox2', 'heatpump', 'heater', 'climate', 'generation', 'consumption', 'center')
    default_colors = {
        'pv': '#ffc107',
        'external_pv': '#22c55e',
        'grid': '#6c757d',
        'grid_import': '#ef4444',
        'grid_export': '#2ecc71',
        'home': '#0dcaf0',
        'battery': '#198754',
        'battery_charge': '#2ecc71',
        'wallbox': '#2ecc71',
        'wallbox2': '#34d399',
        'heatpump': '#f97316',
        'heater': '#fd7e14',
        'climate': '#38bdf8',
        'generation': '#22c55e',
        'consumption': '#0dcaf0',
        'center': '#0d6efd',
    }
    clean: dict = {}
    for layout in ('desktop', 'mobile'):
        nodes = {}
        raw_layout = value.get(layout, {})
        raw_nodes = raw_layout.get('nodes', {}) if isinstance(raw_layout, dict) else {}
        if isinstance(raw_nodes, dict):
            for key in (*allowed_nodes, *_farm_flow_keys(raw_nodes)):
                node = raw_nodes.get(key)
                if not isinstance(node, dict):
                    continue
                nodes[key] = {
                    'x': _normalise_percent(node.get('x'), 50.0),
                    'y': _normalise_percent(node.get('y'), 50.0),
                }
        clean[layout] = {'nodes': nodes}

    raw_colors = value.get('colors', {})
    colors = {}
    if isinstance(raw_colors, dict):
        for key, fallback in default_colors.items():
            colors[key] = _normalise_flow_color(raw_colors.get(key, fallback), fallback)
    if colors:
        clean['colors'] = colors
    allowed_labels = ('pv', 'external_pv', 'grid', 'battery', 'home', 'wallbox', 'wallbox2', 'heatpump', 'heater', 'climate', 'generation', 'consumption')
    raw_labels = value.get('labels', {})
    labels = {}
    if isinstance(raw_labels, dict):
        for key in (*allowed_labels, *_farm_flow_keys(raw_labels)):
            raw_label = raw_labels.get(key)
            if not isinstance(raw_label, (str, int, float)):
                continue
            label = re.sub(r'[\x00-\x1f\x7f]', '', str(raw_label)).replace('<', '').replace('>', '').strip()[:32]
            if label:
                labels[key] = label
    if labels:
        clean['labels'] = labels
    return clean


def _normalise_v4_values(data: dict) -> dict:
    """Bereinigt Werte, ohne unbekannte Keys zu entfernen."""
    result = dict(data or {})
    for key in ('wb_native_type', 'wb_native_type2'):
        if key in result:
            result[key] = _normalise_wallbox_type(result.get(key))
    if 'ui_energy_flow' in result:
        result['ui_energy_flow'] = _normalise_ui_energy_flow(result.get('ui_energy_flow'))
    return result


def _enabled_config_value(value) -> bool:
    return str(value or '').strip().lower() in {'1', 'true', 'yes', 'on'}


def resolve_legacy_e3dc_auto_wbchar6_migration(data: dict) -> tuple[dict, dict]:
    """Bewahrt einen aktiven alten e3dc_auto-Regelpfad genau einmal.

    Ein fehlender neuer Schlüssel entspricht keiner expliziten Nutzerwahl. Nur
    ein bereits aktiver nativer Manager zusammen mit dem alten automatischen
    E3/DC-Typ belegt, dass der frühere WBchar6-Kompatibilitätspfad verwendet
    wurde. Neuinstallationen bleiben deaktiviert; eine explizite Null wird nie
    überschrieben.
    """
    source = dict(data or {})
    result = dict(source)
    migrated = []
    if _enabled_config_value(source.get('wb_native_enable')):
        for wb_id, type_key, compat_key in (
            (1, 'wb_native_type', 'wb1_e3dc_wbchar6_compat_enable'),
            (2, 'wb_native_type2', 'wb2_e3dc_wbchar6_compat_enable'),
        ):
            if compat_key in source:
                continue
            if _normalise_wallbox_type(source.get(type_key)) != 'e3dc_auto':
                continue
            result[compat_key] = '1'
            migrated.append(wb_id)
    if migrated:
        result['wb_e3dc_compat_migration_status'] = (
            'legacy_e3dc_auto_wbchar6_compat_enabled:'
            + ','.join(f'wb{wb_id}' for wb_id in migrated)
        )
    return result, {
        'changed': bool(migrated),
        'migrated_wallboxes': migrated,
        'reason': 'legacy_e3dc_auto_active_missing_key' if migrated else 'not_applicable_or_explicit',
    }


MARKET_CHARGE_PROFILES = ('economic', 'balanced', 'comfort', 'custom')


def _market_profile_float(data: dict, primary: str, fallback: str, default: float) -> float:
    for key in (primary, fallback):
        raw = data.get(key)
        if raw is None or str(raw).strip() == '':
            continue
        try:
            return float(str(raw).replace(',', '.'))
        except (TypeError, ValueError):
            continue
    return float(default)


def derive_market_charge_profile(data: dict) -> tuple[str, str]:
    """Reine Ableitung des Ladeprofils aus den vorhandenen Werten.

    Identisch zu Installer/market_economics.derive_market_charge_profile (Vertrag bei fehlendem Schlüssel) und
    zur Editor-Vorbelegung: Marge != 10 oder Sicherheitskorrektur != 0 -> 'custom', sonst 'economic'.
    Kein Wert wird umgeschrieben; 'custom' liest exakt die heutigen Schlüssel.
    """
    source = data if isinstance(data, dict) else {}
    margin = _market_profile_float(source, 'market_min_margin_pct', 'direct_marketing_min_margin_pct', 10.0)
    safety = _market_profile_float(source, 'market_safety_correction_ct_per_kwh', 'direct_marketing_safety_margin_ct_per_kwh', 0.0)
    if abs(margin - 10.0) > 0.05 or abs(safety) > 0.005:
        return 'custom', 'margin_or_safety_deviates'
    return 'economic', 'defaults'


def resolve_market_charge_profile_migration(data: dict) -> tuple[dict, dict]:
    """Setzt market_charge_profile genau einmal aus den vorhandenen Werten.

    Nur wenn der Schlüssel fehlt oder leer ist; ein gesetzter Wert wird nie überschrieben, keine anderen Werte
    werden verändert. Ergebnis: {schema, changed, profile, reason}.
    """
    source = dict(data or {})
    result = dict(source)
    current = str(source.get('market_charge_profile') or '').strip().lower()
    if current:
        return result, {
            'schema': 'market_charge_profile_v1',
            'changed': False,
            'profile': current,
            'reason': 'already_set' if current in MARKET_CHARGE_PROFILES else 'unknown_value_kept',
        }
    profile, reason = derive_market_charge_profile(source)
    result['market_charge_profile'] = profile
    return result, {
        'schema': 'market_charge_profile_v1',
        'changed': True,
        'profile': profile,
        'reason': reason,
    }


def market_charge_profile_migration_message(status: dict) -> str:
    profile = str((status or {}).get('profile') or '')
    if profile == 'custom':
        return 'Ladeprofil gesetzt: Eigene Einstellungen (abweichende Marge/Sicherheitskorrektur erkannt)'
    return 'Ladeprofil gesetzt: Wirtschaftlich (Standardwerte)'


DV_LOOKAHEAD_KEY = 'direct_marketing_negative_headroom_lookahead_min'


def resolve_dv_lookahead_default_migration(data: dict) -> tuple[dict, bool]:
    """Hebt den früheren Standard-Vorlauf der Direktvermarktung (240 Minuten) auf den neuen Standard (720 Minuten).

    Nur der exakt gespeicherte frühere Standardwert wird ersetzt; jeder andere Wert und ein fehlender Schlüssel
    bleiben unverändert. Ergebnis: (Konfiguration, geändert).
    """
    result = dict(data or {})
    value = result.get(DV_LOOKAHEAD_KEY)
    try:
        alt = not isinstance(value, bool) and float(str(value).strip().replace(',', '.')) == 240.0
    except (TypeError, ValueError):
        alt = False
    if not alt:
        return result, False
    result[DV_LOOKAHEAD_KEY] = '720'
    return result, True


def migrate_legacy_e3dc_auto_wbchar6_config(path: str, dry_run: bool = False) -> dict:
    """Sichert und migriert ausschließlich eine belegte aktive Altkonfiguration atomar."""
    log = logging.getLogger('config_manager')
    config_path = os.path.abspath(path)
    try:
        with open(config_path, 'r', encoding='utf-8') as handle:
            source = json.load(handle)
    except Exception as exc:
        return {'changed': False, 'ok': False, 'reason': f'config_unreadable:{type(exc).__name__}'}
    if not isinstance(source, dict):
        return {'changed': False, 'ok': False, 'reason': 'config_not_object'}
    migrated, status = resolve_legacy_e3dc_auto_wbchar6_migration(source)
    status['ok'] = True
    status['backup_path'] = None
    if not status['changed'] or dry_run:
        return status

    backup_dir = os.path.join(os.path.dirname(config_path), 'config_backups')
    os.makedirs(backup_dir, exist_ok=True)
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    backup_path = os.path.join(
        backup_dir,
        f'e3dc_v4_{timestamp}_pre_wbchar6_compat_migration.json.bak',
    )
    temporary = config_path + f'.wbchar6-migrate-{os.getpid()}'
    try:
        shutil.copy2(config_path, backup_path)
        with open(temporary, 'w', encoding='utf-8') as handle:
            json.dump(migrated, handle, indent=4, ensure_ascii=False)
            handle.write('\n')
        os.replace(temporary, config_path)
        try:
            apply_config_secret_permissions(backup_path, install_user=get_install_user(), data=source)
            apply_config_secret_permissions(config_path, install_user=get_install_user(), data=migrated)
        except Exception:
            pass
    except Exception as exc:
        try:
            if os.path.exists(temporary):
                os.unlink(temporary)
        except Exception:
            pass
        log.error('E3/DC-WBchar6-Kompatibilitätsmigration fehlgeschlagen: %s', type(exc).__name__)
        return {'changed': False, 'ok': False, 'reason': f'write_failed:{type(exc).__name__}', 'backup_path': backup_path}

    status['backup_path'] = backup_path
    log.info(
        'E3/DC-WBchar6-Kompatibilität einmalig migriert: %s; Backup=%s',
        ','.join(f'WB{wb_id}' for wb_id in status['migrated_wallboxes']),
        os.path.basename(backup_path),
    )
    return status

def _load_v4() -> dict:
    """Lädt e3dc_v4.json. Gibt bei einem Fehler {} zurück."""
    if not os.path.exists(V4_CONFIG_FILE):
        return {}
    try:
        with open(V4_CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logging.getLogger('config_manager').error(f'Fehler beim Lesen von e3dc_v4.json: {e}')
        return {}


def _save_v4(data: dict) -> bool:
    """Veröffentlicht die Konfiguration erst nach bestätigten Dateirechten."""
    tmp = None
    try:
        import grp
        import pwd

        def identity(metadata):
            return (
                metadata.st_dev, metadata.st_ino, metadata.st_mode,
                metadata.st_uid, metadata.st_gid, metadata.st_nlink,
                metadata.st_size, metadata.st_mtime_ns, metadata.st_ctime_ns,
            )

        try:
            before = os.lstat(V4_CONFIG_FILE)
        except FileNotFoundError:
            before = None
        if before is not None and (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1):
            raise OSError('Die vorhandene Konfiguration ist keine einzelne reguläre Datei.')

        uid = pwd.getpwnam(get_install_user()).pw_uid
        gid = grp.getgrnam('www-data').gr_gid
        mode = int(config_secret_file_mode_text(data), 8)
        fd, tmp = tempfile.mkstemp(prefix='.e3dc_v4.', suffix='.tmp', dir=os.path.dirname(V4_CONFIG_FILE))
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
            f.flush()
            # Im Container läuft die Migration als root und braucht kein sudo.
            # Auch der reguläre Installationsbenutzer kann seine Datei direkt setzen.
            for operation, command in (
                (lambda: os.fchown(f.fileno(), uid, gid), ['chown', f'{uid}:{gid}']),
                (lambda: os.fchmod(f.fileno(), mode), ['chmod', f'{mode:o}']),
            ):
                try:
                    operation()
                except PermissionError:
                    if os.geteuid() == 0:
                        raise
                    result = run_command(['sudo', '-n', *command, '--', tmp], use_shell=False)
                    if not isinstance(result, dict) or result.get('success') is not True:
                        raise OSError('Die Dateirechte der vorbereiteten Konfiguration konnten nicht gesetzt werden.')
            prepared = os.fstat(f.fileno())
            named = os.lstat(tmp)
            if (
                identity(prepared) != identity(named)
                or not stat.S_ISREG(prepared.st_mode)
                or prepared.st_nlink != 1
                or prepared.st_uid != uid
                or prepared.st_gid != gid
                or stat.S_IMODE(prepared.st_mode) != mode
            ):
                raise OSError('Die Dateirechte der vorbereiteten Konfiguration sind nicht bestätigt.')
            os.fsync(f.fileno())
            try:
                current = os.lstat(V4_CONFIG_FILE)
            except FileNotFoundError:
                current = None
            if (before is None) != (current is None) or (
                before is not None and identity(before) != identity(current)
            ):
                raise OSError('Die vorhandene Konfiguration wurde während der Vorbereitung verändert.')
            os.replace(tmp, V4_CONFIG_FILE)
            tmp = None
        return True
    except Exception as e:
        logging.getLogger('config_manager').error(f'Fehler beim Schreiben von e3dc_v4.json: {e}')
        return False
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass
def _sort_by_blocks(data: dict) -> dict:
    """Sortiert ein Dict nach der kanonischen Block-Reihenfolge."""
    data = _normalise_v4_values(data)
    result = {}
    seen = set()
    for block_name, block_keys in V4_BLOCK_ORDER:
        for key in sorted(block_keys):
            if key in data and key not in seen:
                result[key] = data[key]
                seen.add(key)
    # Verbleibende (unbekannte, aber nicht gesperrte) Schlüssel ans Ende
    for key in sorted(data.keys()):
        if key not in seen:
            result[key] = data[key]
    return result


# =============================================================================
# HAUPT-FUNKTIONEN
# =============================================================================

def cleanup_v4_config(dry_run: bool = False) -> bool:
    """
    Bereinigt e3dc_v4.json:
    1. Entfernt gesperrte und unbekannte Schlüssel (Laufzeitzustände, Eba-M-Altlasten)
    2. Sortiert nach kanonischer Block-Struktur
    3. Erstellt vorher ein Backup

    dry_run=True: zeigt nur an, was gelöscht und ergänzt würde, schreibt aber nicht.
    """
    log = logging.getLogger('config_manager')
    print('\n=== V4 Konfigurations-Bereinigung ===\n')

    if not os.path.exists(V4_CONFIG_FILE):
        print(f'  [!] {V4_CONFIG_FILE} nicht gefunden. Nichts zu bereinigen.')
        return True

    # Der vollständige Zusatz-WR-Vertrag muss vor den Standardwerten aufgelöst
    # sein, sonst kann die Bereinigung unbekannter Schlüssel eine Seite der
    # Rückfallbrücke verwerfen.
    try:
        migration = migrate_aux_inverter_config_file(V4_CONFIG_FILE, dry_run=dry_run)
    except Exception as exc:
        print(f'  [!] Zusatz-WR-Konfigurationsmigration fehlgeschlagen: {type(exc).__name__}')
        log.error('Zusatz-WR-Konfigurationsmigration fehlgeschlagen: %s', type(exc).__name__)
        return False
    if migration.get('blocked'):
        reason = migration.get('reason', 'unvollständiger oder widersprüchlicher Altvertrag')
        print(f'  [!] Zusatz-WR-Konfigurationsmigration blockiert: {reason}')
        log.error('Zusatz-WR-Konfigurationsmigration blockiert: %s', reason)
        return False
    if migration.get('changed'):
        print(f"  [OK] Zusatz-WR-Vertrag: {migration.get('reason', 'migriert')}")

    compat_migration = migrate_legacy_e3dc_auto_wbchar6_config(V4_CONFIG_FILE, dry_run=dry_run)
    if not compat_migration.get('ok'):
        print(f"  [!] E3/DC-WBchar6-Kompatibilitätsmigration fehlgeschlagen: {compat_migration.get('reason')}")
        log.error('E3/DC-WBchar6-Kompatibilitätsmigration fehlgeschlagen: %s', compat_migration.get('reason'))
        return False
    if compat_migration.get('changed'):
        wallboxes = ', '.join(f"WB{wb_id}" for wb_id in compat_migration.get('migrated_wallboxes', []))
        suffix = 'Dry-run, noch kein Backup/Write' if dry_run else 'Backup angelegt'
        print(f"  [OK] E3/DC-WBchar6-Kompatibilität erhalten: {wallboxes}; {suffix}.")

    data = _load_v4()
    if not data:
        print('  [!] e3dc_v4.json ist leer oder unlesbar.')
        return False

    # Ladeprofil vor Standardwerten und Unbekannt-Bereinigung aus den vorhandenen
    # Werten setzen (nur wenn der Schlüssel fehlt); das Backup entsteht unten vor dem Schreiben, dry_run schreibt nicht.
    data, profile_migration = resolve_market_charge_profile_migration(data)
    if profile_migration.get('changed'):
        message = market_charge_profile_migration_message(profile_migration)
        print(f"  [OK] {message}" + ('; Dry-run, kein Write' if dry_run else ''))
        log.info('Marktpfad-Migration: %s', message)

    data, lookahead_changed = resolve_dv_lookahead_default_migration(data)
    if lookahead_changed:
        message = 'Direktvermarktung: Vorlauf vor Preisfenstern vom früheren Standard 240 auf 720 Minuten gesetzt'
        print(f"  [OK] {message}" + ('; Dry-run, kein Write' if dry_run else ''))
        log.info(message)

    before_defaults = dict(data)
    data = apply_web_config_start_defaults(data)
    filled_defaults = [
        key for key in WEB_CONFIG_START_DEFAULTS
        if before_defaults.get(key) != data.get(key)
    ]
    if profile_migration.get('changed'):
        filled_defaults.append('market_charge_profile')
    if lookahead_changed:
        filled_defaults.append(DV_LOOKAHEAD_KEY)

    removed_blacklist = []
    removed_unknown  = []
    kept = {}

    for key, val in data.items():
        k = key.lower()
        if k in V4_BLACKLIST:
            removed_blacklist.append(key)
        elif k not in V4_ALL_KEYS and k != 'wurzelzaehler_invertiert':
            removed_unknown.append(key)
        else:
            kept[k] = val

    if removed_blacklist:
        print(f'  Entferne {len(removed_blacklist)} Altlast-Keys (Blacklist):')
        for k in removed_blacklist:
            print(f'    - {k}')
        if any(k.lower() == 'bluelink_refresh_token' for k in removed_blacklist):
            print('  [i] Bluelink: Der Refresh-Token wird nicht mehr verwendet. Bitte Benutzer (E-Mail) und Passwort '
                  'des Hyundai/Kia-Kontos im Konfigurations-Editor unter Fahrzeug Integration (Bluelink) hinterlegen.')
            log.info('Bluelink-Migration: bluelink_refresh_token entfernt; Zugangsdaten (bluelink_user/bluelink_password) erforderlich.')
    if removed_unknown:
        print(f'  Entferne {len(removed_unknown)} unbekannte Keys:')
        for k in removed_unknown:
            print(f'    - {k}')
    if filled_defaults:
        print(f'  Ergänze {len(filled_defaults)} Start-Standardwerte:')
        for k in filled_defaults:
            print(f'    + {k} = {data.get(k)}')

    if not removed_blacklist and not removed_unknown and not filled_defaults:
        print(f'  [OK] Keine Altlasten gefunden. Datei ist sauber.')
    else:
        total = len(removed_blacklist) + len(removed_unknown)
        if dry_run:
            print(f'\n  [Dry-Run] {total} Schlüssel WÜRDEN entfernt, {len(filled_defaults)} Standardwerte WÜRDEN ergänzt.')
        else:
            # Sicherung nur vor einer tatsächlichen Änderung
            ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_dir = os.path.join(os.path.dirname(V4_CONFIG_FILE), 'config_backups')
            os.makedirs(backup_dir, exist_ok=True)
            try:
                run_command(f'sudo chgrp www-data {backup_dir} && sudo chmod {config_secret_dir_mode_text()} {backup_dir}')
            except: pass

            bak = os.path.join(backup_dir, f'e3dc_v4_{ts}.json.bak')
            try:
                shutil.copy2(V4_CONFIG_FILE, bak)
                apply_config_secret_permissions(bak, install_user=get_install_user())
                print(f'  [OK] Backup: {os.path.basename(bak)}')
            except Exception as e:
                print(f'  [!] Backup fehlgeschlagen: {e}')
                log.error(f'V4 Backup fehlgeschlagen: {e}')
                return False

            sorted_kept = _sort_by_blocks(kept)
            if _save_v4(sorted_kept):
                print(f'\n  [OK] {total} Schlüssel entfernt, {len(filled_defaults)} Standardwerte ergänzt. Datei nach Blockschema sortiert.')
            else:
                print(f'  [!] Fehler beim Schreiben der bereinigten Datei.')
                return False

    log.info(f'V4-Bereinigung: {len(removed_blacklist)} gesperrte, {len(removed_unknown)} unbekannte Schlüssel entfernt, {len(filled_defaults)} Standardwerte ergänzt.')
    return True


def check_config_duplicates():
    """Prüft e3dc.config.txt auf doppelte Einträge und entfernt Duplikate."""
    log = logging.getLogger('config_manager')
    print('\n=== Prüfung auf Konfigurationsduplikate (e3dc.config.txt) ===\n')

    config_candidates = [
        os.path.join('/var/www/html/data', 'e3dc.config.txt'),
        os.path.join(INSTALL_PATH, 'e3dc.config.txt'),
    ]
    config_file = next((p for p in config_candidates if os.path.exists(p)), None)

    if not config_file:
        print(f'  [OK] e3dc.config.txt nicht gefunden – keine Prüfung nötig (V4 Pure).')
        return True

    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        seen = set()
        new_lines = []
        removed = 0
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                new_lines.append(line)
                continue
            if '=' in stripped:
                key = stripped.split('=', 1)[0].strip().lower()
                if key in seen:
                    if _is_secret_config_key(key) or key.endswith(('_user', '_username', '_login', '_vin')):
                        value_state = 'gesetzt' if stripped.split('=', 1)[1].strip() else 'fehlt'
                        print(f'  [!] Duplikat entfernt: {key} = {value_state}')
                    else:
                        print(f'  [!] Duplikat entfernt: {stripped}')
                    removed += 1
                    continue
                seen.add(key)
            new_lines.append(line)

        if removed:
            with open(config_file, 'w', encoding='utf-8') as f:
                f.writelines(new_lines)
            print(f'  [OK] {removed} Duplikate in e3dc.config.txt entfernt.')
            log.info(f'e3dc.config.txt: {removed} Duplikate entfernt.')
        else:
            print(f'  [OK] Keine Duplikate gefunden.')
        return True
    except Exception as e:
        print(f'  [!] Fehler: {e}')
        log.error(f'Duplikatprüfung fehlgeschlagen: {e}')
        return False


def _migrate_luxtronik_config():
    """Prüft auf eine alte config.lux.json und migriert die Werte in e3dc_v4.json."""
    log = logging.getLogger('config_manager')
    lux_path = os.path.join(INSTALLER_DIR, 'luxtronik', 'config.lux.json')
    if not os.path.exists(lux_path):
        return

    print('\n=== Veraltete Luxtronik-Konfiguration gefunden: Migriere in V4 ===\n')
    log.info('Veraltete config.lux.json gefunden – starte V4-Migration.')

    try:
        with open(lux_path, 'r', encoding='utf-8') as f:
            lux_conf = json.load(f)

        v4 = _load_v4()
        for k, v in lux_conf.items():
            key_lower = k.lower()
            if (key_lower in V4_ALL_KEYS
                    and key_lower not in {'wb1_locked', 'wb2_locked', 'wb1_manual_pause', 'wb2_manual_pause'}):
                v4[key_lower] = str(v)
                if _is_secret_config_key(key_lower) or key_lower.endswith(('_user', '_username', '_login', '_vin')):
                    value_state = 'gesetzt' if str(v).strip() else 'fehlt'
                    print(f'  [OK] Migriert: {key_lower} = {value_state}')
                else:
                    print(f'  [OK] Migriert: {key_lower} = {v}')

        _save_v4(_sort_by_blocks(v4))
        os.rename(lux_path, lux_path + '.migrated')
        print(f'  [OK] Migration abgeschlossen. Alte Datei umbenannt zu .migrated\n')
        log.info('Luxtronik-Migration abgeschlossen.')
    except Exception as e:
        print(f'  [!] Fehler bei Migration: {e}')
        log.error(f'Luxtronik-Migration fehlgeschlagen: {e}')


def _migrate_txt_config():
    """Prüft e3dc.config.txt und migriert fehlende Werte in e3dc_v4.json."""
    log = logging.getLogger('config_manager')
    config_candidates = [
        os.path.join('/var/www/html/data', 'e3dc.config.txt'),
        os.path.join(INSTALL_PATH, 'e3dc.config.txt'),
    ]
    txt_file = next((p for p in config_candidates if os.path.exists(p)), None)

    if not txt_file:
        return

    try:
        with open(txt_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        v4 = _load_v4()
        migrated_keys = 0

        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith('#') or '=' not in stripped:
                continue

            key, val = stripped.split('=', 1)
            key = key.strip().lower()
            val = val.strip()

            # Nur gültige Schlüssel migrieren, die im JSON noch nicht existieren
            if (key in V4_ALL_KEYS and key not in V4_TXT_IMPORT_SKIP_KEYS
                    and key not in V4_BLACKLIST
                    and key not in v4 and val != ''):
                v4[key] = val
                migrated_keys += 1
                print(f'  [OK] V3-Migration: {key} in e3dc_v4.json übernommen.')

        if migrated_keys > 0:
            _save_v4(_sort_by_blocks(v4))
            print(f'  [OK] {migrated_keys} Konfigurationswerte aus e3dc.config.txt nach e3dc_v4.json migriert.\n')
            log.info(f'V3 Text-Config Migration abgeschlossen. {migrated_keys} Keys migriert.')
    except Exception as e:
        print(f'  [!] Fehler bei V3 Text-Migration: {e}')
        log.error(f'V3 Text-Migration fehlgeschlagen: {e}')


def run_config_wizard():
    """Führt alle Konfigurationsprüfungen und Migrationen aus."""
    log_task_completed('Konfigurations-Management gestartet', details='V4 prüfen und migrieren')

    try:
        migration = migrate_aux_inverter_config_file(V4_CONFIG_FILE)
    except Exception as exc:
        logging.getLogger('config_manager').error(
            'Zusatz-WR-Konfigurationsmigration vor Wizard fehlgeschlagen: %s',
            type(exc).__name__,
        )
        return False
    if migration.get('blocked'):
        logging.getLogger('config_manager').error(
            'Zusatz-WR-Konfigurationsmigration vor Wizard blockiert: %s',
            migration.get('reason', 'unvollständiger oder widersprüchlicher Altvertrag'),
        )
        return False

    _migrate_luxtronik_config()
    _migrate_txt_config()
    check_config_duplicates()
    if not cleanup_v4_config(dry_run=False):
        return False

    log_task_completed('Konfigurations-Management beendet')
    return True
