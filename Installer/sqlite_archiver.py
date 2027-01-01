#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
from contextlib import closing
import argparse
import hashlib
import shlex
import subprocess
import tempfile
import time
from zoneinfo import ZoneInfo
import math
import sqlite3
import os
import stat
import datetime
import sys
from pathlib import Path

try:
    from .config_secret_permissions import config_secret_dir_mode
    from .climate_live import HISTORY_RETENTION_DAYS
except ImportError:  # Direkter Aufruf durch Scheduler oder Konsole.
    from config_secret_permissions import config_secret_dir_mode
    from climate_live import HISTORY_RETENTION_DAYS

# Standard-Ausgabe auf UTF-8 erzwingen (verhindert UnicodeEncodeError z.B. bei cron oder SSH ohne Locale)
try:
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding='utf-8', line_buffering=True)
    else:
        sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

try:
    from . import cost_accounting
except ImportError:
    import cost_accounting

DB_DIR = "/var/www/html/data"
DB_PATH = os.path.join(DB_DIR, "e3dc_stats.db")
JSON_PATH = "/var/www/html/ramdisk/daily_stats.json"
HISTORY_PATH = "/var/www/html/ramdisk/live_history.txt"
HISTORY_BACKUP_DIR = "/var/www/html/data/history_backups"

DAILY_STATS_MIGRATION_COLUMNS = (
    'cost_total', 'cost_home', 'cost_bat', 'cost_wb', 'cost_wp',
    'wb2_consumption', 'cost_wb2', 'climate_consumption', 'cost_climate',
    'pv_balance_rest', 'bat_balance_rest', 'balance_unknown_rest',
    'saved_u', 'saved_td', 'saved_wb', 'pv_e3dc', 'pv_external',
    'pv_source_rest', 'pv_grid', 'bat_grid', 'house_includes_unknown_wallbox',
    'house_unknown_wallbox_minutes',
)


def _ensure_mode_if_needed(path, desired_mode):
    """Ändert Dateirechte nur, wenn der bestehende Modus wirklich abweicht."""
    try:
        current_mode = stat.S_IMODE(os.stat(path).st_mode)
        if current_mode != int(desired_mode):
            os.chmod(path, int(desired_mode))
            return True
    except OSError:
        return False
    return False


def _upsert_changed(cursor, table, key_column, columns, values):
    """UPSERT ohne SQLite-Schreibvorgang bei identischem Zeileninhalt."""
    identifiers = (table, key_column, *columns)
    if not all(str(value).replace('_', '').isalnum() for value in identifiers):
        raise ValueError("Ungültiger SQLite-Bezeichner")
    update_columns = tuple(column for column in columns if column != key_column)
    placeholders = ', '.join('?' for _ in columns)
    assignments = ', '.join(
        f"{column}=excluded.{column}" for column in update_columns
    )
    changed_where = ' OR '.join(
        f"{table}.{column} IS NOT excluded.{column}" for column in update_columns
    )
    cursor.execute(
        f"""
        INSERT INTO {table} ({', '.join(columns)})
        VALUES ({placeholders})
        ON CONFLICT({key_column}) DO UPDATE SET {assignments}
        WHERE {changed_where}
        """,
        tuple(values),
    )
    return cursor.rowcount > 0

def get_install_path():
    root = Path(__file__).resolve().parent.parent
    markers = (root / "VERSION", root / "installer_main.py", root / "Installer")
    if not all(marker.exists() for marker in markers):
        raise RuntimeError("SQLite-Archiv: Release-Root ist nicht eindeutig aufloesbar")
    return str(root)

def init_db():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    cursor = conn.cursor()
    # Erstelle die Tabelle für die Tageswerte, falls sie nicht existiert
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_stats (
            date TEXT PRIMARY KEY,
            pv_yield REAL,
            home_consumption REAL,
            grid_in REAL,
            grid_out REAL,
            bat_in REAL,
            bat_out REAL,
            wb_consumption REAL,
            wp_consumption REAL,
            climate_consumption REAL,
            autarky REAL,
            self_con REAL
        )
    ''')

    # Automatische Migration nur für tatsächlich fehlende Spalten.
    existing_columns = {
        str(row[1]) for row in cursor.execute("PRAGMA table_info(daily_stats)")
    }
    for col in DAILY_STATS_MIGRATION_COLUMNS:
        if col not in existing_columns:
            column_type = 'INTEGER' if col == 'house_unknown_wallbox_minutes' else 'REAL DEFAULT 0'
            cursor.execute(f"ALTER TABLE daily_stats ADD COLUMN {col} {column_type}")

    # Tabelle für Machine Learning Trainingsdaten (15-Minuten Raster aus Ertrag.X.txt)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ml_training_data (
            id TEXT PRIMARY KEY,
            date TEXT,
            time_gmt REAL,
            pv_prog_pct REAL,
            pv_real_pct REAL,
            home_kwh_cum REAL,
            wp_kwh_cum REAL,
            temp_c REAL,
            grid_kwh_cum REAL
        )
    ''')
    conn.commit()
    return conn

# Die Berechnung bleibt in helpers.php; Python übernimmt nur Speicherung und Wartung.
DAILY_STATS_HELPER = "/var/www/html/daily_stats_cli.php"
MAINTENANCE_COLUMNS = (
    'home_consumption', 'pv_yield', 'grid_in', 'grid_out', 'bat_in', 'bat_out',
    'wb_consumption', 'wb2_consumption', 'wp_consumption', 'climate_consumption',
    'pv_e3dc', 'pv_external', 'pv_source_rest', 'pv_grid', 'bat_grid',
    'pv_balance_rest', 'bat_balance_rest', 'balance_unknown_rest',
    'cost_total', 'cost_home', 'cost_bat', 'cost_wb', 'cost_wb2', 'cost_wp',
    'cost_climate', 'autarky', 'self_con',
    'house_includes_unknown_wallbox', 'house_unknown_wallbox_minutes', 'wallbox_history_quality',
)


def calculate_history_stats(rows, now=None):
    """Dieselbe Berechnung wie die historische Tagesansicht, ohne HTTP-Zugriff."""
    result = subprocess.run(
        ['php', DAILY_STATS_HELPER] + (['--now', str(float(now))] if now is not None else []),
        input=''.join(json.dumps(row, allow_nan=False) + '\n' for row in rows),
        capture_output=True, text=True, timeout=60, check=True,
    )
    data = json.loads(result.stdout)
    if not isinstance(data, dict) or data.get('sources', {}).get('home_energy_source') is None:
        raise ValueError('Web-Bilanzberechnung fehlt oder liefert ungültige Daten')
    return data


def _nullable_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _store_measure_only_display(conn, day, data):
    """Separate Anzeigegrößen, niemals Eingänge der Verbrauchsprognose."""
    if not isinstance(data, dict):
        return
    display = data.get('measure_only_display')
    columns = ('display_home_consumption', 'display_wb_consumption', 'display_wb2_consumption',
               'display_cost_home', 'display_cost_wb', 'display_cost_wb2')
    existing = {row[1] for row in conn.execute('PRAGMA table_info(daily_stats)')}
    if not isinstance(display, dict) and not any(column in existing for column in columns):
        return
    for column in columns:
        if column not in existing:
            conn.execute('ALTER TABLE daily_stats ADD COLUMN ' + column + ' REAL')
    values = [None] * len(columns)
    if isinstance(display, dict):
        stats = display.get('stats', {})
        values = [_nullable_number(stats.get(key)) for key in
                  ('total_home_kwh', 'total_wb_kwh', 'total_wb2_kwh')]
        values += [_nullable_number(display.get('costs', {}).get(key)) for key in ('home', 'wb', 'wb2')]
    conn.execute('UPDATE daily_stats SET ' + ', '.join(column + '=?' for column in columns) + ' WHERE date=?',
                 (*values, day.isoformat()))


def _daily_values(data):
    """Feldzuordnung ohne Ersatz fehlender Messungen oder Kosten durch Null."""
    stats, costs = data['stats'], data.get('costs', {})
    # Nur die Aufteilungsqualität speichern; alle Energiemengen bleiben erhalten.
    values = {column: _nullable_number(stats.get(key)) for column, key in {
        'home_consumption': 'total_home_kwh', 'grid_in': 'total_grid_in_kwh',
        'grid_out': 'total_grid_out_kwh', 'bat_in': 'total_bat_in_kwh',
        'bat_out': 'total_bat_out_kwh', 'wb_consumption': 'total_wb_kwh',
        'wb2_consumption': 'total_wb2_kwh', 'wp_consumption': 'total_wp_kwh',
        'climate_consumption': 'total_climate_kwh', 'pv_e3dc': 'pv_e3dc_kwh',
        'pv_external': 'pv_external_kwh', 'pv_source_rest': 'pv_source_rest_kwh',
        'pv_grid': 'pv_grid_kwh', 'bat_grid': 'bat_grid_kwh',
    }.items()}
    values.update(pv_yield=_nullable_number(data.get('pv_today_kwh')),
                  autarky=_nullable_number(data.get('autarky_day')),
                  self_con=_nullable_number(data.get('selfcon_day')))
    for key in ('total', 'home', 'bat', 'wb', 'wb2', 'wp', 'climate'):
        values['cost_' + key] = _nullable_number(costs.get(key))
    # Bilanzreste nur aus vollständig bekannten Flüssen bestimmen.
    def rest(total, keys):
        parts = [_nullable_number(stats.get(key)) for key in keys]
        return (round(max(0.0, total - sum(parts)), 3)
                if total is not None and all(part is not None for part in parts) else None)
    values['pv_balance_rest'] = rest(values['pv_yield'],
        ['pv_' + key + '_kwh' for key in ('home', 'wb', 'wb2', 'wp', 'climate', 'bat', 'grid')])
    values['bat_balance_rest'] = rest(values['bat_out'],
        ['bat_' + key + '_kwh' for key in ('home', 'wb', 'wb2', 'wp', 'climate', 'grid')])
    known = [values[key] for key in ('pv_yield', 'grid_in', 'bat_out', 'home_consumption',
        'wb_consumption', 'wb2_consumption', 'wp_consumption', 'climate_consumption',
        'grid_out', 'bat_in', 'pv_balance_rest', 'bat_balance_rest')]
    values['balance_unknown_rest'] = (round(max(0.0, sum(known[:3]) - sum(known[3:])), 3)
                                      if all(v is not None for v in known) else None)
    values['house_includes_unknown_wallbox'] = int(bool(data.get('house_includes_unknown_wallbox')))
    values['house_unknown_wallbox_minutes'] = data.get('house_unknown_wallbox_minutes')
    sources = data.get('sources', {})
    if sources.get('wallbox_history_version') == 1:
        values['wallbox_history_quality'] = json.dumps({
            'version': 1,
            'power_integral_complete': sources.get('power_integral_complete'),
            'interval_split_complete': sources.get('interval_split_complete'),
            'interval_energy_kwh': sources.get('interval_energy_kwh'),
            'energy_sources': {key: sources.get(key + '_energy_source') for key in ('home', 'wb', 'wb2')},
        }, ensure_ascii=False, sort_keys=True, allow_nan=False)
    saved = data.get('saved', {})
    for col, key in (('saved_u', 'total_today_kwh'), ('saved_td', 'derating_today_kwh'),
                     ('saved_wb', 'inverter_today_kwh')):
        if key in saved or col in data:
            values[col] = _nullable_number(saved.get(key, data.get(col)))
    if isinstance(data.get('climate_meters'), list) and data['climate_meters']:
        values['climate_meters'] = json.dumps(data['climate_meters'], ensure_ascii=False, allow_nan=False)
    return values



def _store_climate_breakdown(conn, day, entries):
    """Migriert erst bei einer bestätigten Einzelenergie; vorhandene Qualität speichern."""
    if not entries:
        return 0
    has_column = 'climate_meters' in {row[1] for row in conn.execute("PRAGMA table_info(daily_stats)")}
    confirmed = any(_nullable_number(entry.get('daily_kwh')) is not None
                    and entry['daily_kwh'] >= 0 for entry in entries if isinstance(entry, dict))
    if not has_column:
        if not confirmed:
            return 0
        conn.execute("ALTER TABLE daily_stats ADD COLUMN climate_meters TEXT")
    payload = json.dumps(entries, ensure_ascii=False, allow_nan=False)
    columns, values = ('date', 'climate_meters'), (day.isoformat(), payload)
    if conn.execute('SELECT 1 FROM daily_stats WHERE date=?', (day.isoformat(),)).fetchone() is None:
        # Ohne Summenbilanz bleiben die übrigen Größen unbekannt, auch wenn das
        # Altschema für einzelne Spalten noch DEFAULT 0 definiert.
        unknown = tuple(row[1] for row in conn.execute("PRAGMA table_info(daily_stats)")
                        if row[1] not in columns)
        columns += unknown
        values += (None,) * len(unknown)
    return int(_upsert_changed(conn.cursor(), 'daily_stats', 'date', columns, values))


def _climate_history_signature(path, live, now):
    """Bindet Rohdatei und lesbaren Tagespuffer, ohne Messdaten zu speichern."""
    try:
        info = path.stat()
        raw = [info.st_size, info.st_mtime_ns]
    except FileNotFoundError:
        raw = None
    except OSError:
        return None  # Unlesbarer Zustand ist kein unveränderter Bestand.
    if live is None:
        return None
    buffered = None
    if str(live.get('ts_iso', ''))[:10] == path.stem:
        # Der PHP-Leser ergänzt diesen RAM-Satz. Seine Frischegrenze muss
        # auch ohne neue Erzeugerbytes eine erneute Auswertung erlauben.
        stamp = _nullable_number(live.get('ts'))
        fresh = stamp is not None and 0 <= now - stamp <= 120
        buffered = [hashlib.sha256(json.dumps(live, sort_keys=True,
                        ensure_ascii=False).encode('utf-8')).hexdigest(), fresh]
    return json.dumps([raw, buffered], separators=(',', ':'))


def _climate_readable_buffer():
    # Der eigentliche Append-/Retry-Puffer liegt ausschließlich im privaten
    # Prozessspeicher. Lesbar ist nur der vom PHP-Leser verwendete RAM-Satz.
    try:
        live = json.loads(Path('/var/www/html/ramdisk/climate_load.json').read_bytes())
        return live if isinstance(live, dict) else None
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None


def _close_previous_climate_day(conn, today, now):
    """Offene Messtage nachholen; ausschließlich ihre Einzelaufteilung schreiben."""
    cutoff = today - datetime.timedelta(days=HISTORY_RETENTION_DAYS)
    saved = {}
    if 'climate_meters' in {row[1] for row in conn.execute("PRAGMA table_info(daily_stats)")}:
        for day_text, payload in conn.execute(
                'SELECT date, climate_meters FROM daily_stats WHERE date < ? AND climate_meters IS NOT NULL',
                (today.isoformat(),)):
            entries = json.loads(payload) if payload else []
            if entries:
                saved[datetime.date.fromisoformat(day_text)] = entries
    history = {}
    for path in Path('/var/www/html/data/climate_history').glob('????-??-??.jsonl'):
        try:
            day = datetime.date.fromisoformat(path.stem)
        except ValueError:
            continue
        if day < today and path.is_file():
            history[day] = path
    signatures = {}
    if saved or history:
        # Eigene Metadatentabelle: Tagesbilanz und Einzelwerte bleiben bytegleich.
        conn.execute('CREATE TABLE IF NOT EXISTS climate_archive_attempts '
                     '(date TEXT PRIMARY KEY, signature TEXT NOT NULL)')
        signatures = dict(conn.execute('SELECT date, signature FROM climate_archive_attempts'))
        conn.execute('DELETE FROM climate_archive_attempts WHERE date < ?', (cutoff.isoformat(),))
    live = _climate_readable_buffer()
    changed = 0
    for day in sorted(saved.keys() | history.keys()):
        previous = saved.get(day, [])
        expired = day < cutoff
        # Alte unvollständige Verriegelungen innerhalb der Aufbewahrung dürfen
        # erneut geprüft werden. Vollständige und abgelaufene Tage bleiben fest.
        if previous and all(entry.get('day_closed') and (entry.get('complete') or expired)
                            for entry in previous):
            continue
        day_path = Path('/var/www/html/data/climate_history') / (day.isoformat() + '.jsonl')
        signature = _climate_history_signature(day_path, live, now)
        if not expired and signature is not None and signatures.get(day.isoformat()) == signature:
            continue
        entries = []
        if not expired and day_path.is_file():
            result = subprocess.run(
                ['php', DAILY_STATS_HELPER, '--climate-day', day.isoformat(), '--now', str(float(now))],
                input='', capture_output=True, text=True, timeout=60, check=True,
            )
            entries = json.loads(result.stdout)
            if not isinstance(entries, list):
                raise ValueError('Klima-Tagesabschluss liefert ungültige Daten')
        old_by_id = {entry['identity']: entry for entry in previous}
        merged = {}
        for entry in entries:
            identity = entry['identity']
            old = old_by_id.get(identity)
            if old and old.get('complete') and old.get('day_closed'):
                merged[identity] = old
                continue
            energy = _nullable_number(entry.get('daily_kwh'))
            old_energy = _nullable_number(old.get('daily_kwh')) if old else None
            # Ein gekürzter oder zeitweise nicht lesbarer Erzeugerbestand darf
            # bestätigte Teilenergie nicht verringern. Belegte Unterbrechungen
            # und Zählerresets behalten dagegen ihren unbekannten Wert samt Grund.
            broken = entry.get('reason') in ('counter_reset', 'removed_midday', 'interrupted_day')
            if old_energy is not None and not broken and (energy is None or energy < old_energy):
                entry = dict(old, complete=False, reason=entry.get('reason') or 'end_missing')
            entry['day_closed'] = bool(entry.get('complete'))
            merged[identity] = entry
        for identity, old in old_by_id.items():
            if identity not in merged:
                entry = dict(old)
                if not (entry.get('complete') and entry.get('day_closed')):
                    entry['complete'] = False
                    entry['reason'] = entry.get('reason') or 'end_missing'
                    entry['day_closed'] = expired
                merged[identity] = entry
        # Keine Messung: keine erfundene Tagesaufteilung. Fehlende Erzeugerdaten
        # lassen bekannte Teilstände bis zum Ablauf offen.
        changed += _store_climate_breakdown(conn, day, list(merged.values()))
        # Vor dem Lesen gebunden: Ein konkurrierender Flush wird spätestens
        # beim nächsten Stundenlauf erkannt; Fehler speichern keinen Versuch.
        if not expired and signature is not None:
            conn.execute('INSERT INTO climate_archive_attempts (date, signature) VALUES (?, ?) '
                         'ON CONFLICT(date) DO UPDATE SET signature=excluded.signature',
                         (day.isoformat(), signature))
    return changed


def _ensure_text_column(conn, column):
    if column not in {row[1] for row in conn.execute('PRAGMA table_info(daily_stats)')}:
        conn.execute('ALTER TABLE daily_stats ADD COLUMN ' + column + ' TEXT')


def _archive_signature(values):
    """Prüfwert der automatisch archivierten Bilanz; eine Änderung von Hand passt nicht mehr dazu."""
    numbers = [None if values.get(key) is None else float(values[key]) + 0.0
               for key in MAINTENANCE_COLUMNS if key != 'wallbox_history_quality']
    return hashlib.sha256(json.dumps(numbers).encode('ascii')).hexdigest()


def _close_previous_day(conn, today):
    """Schließt den Vortag einmal aus seiner vollständigen Sicherung ab.

    Nur eine Zeile mit passendem Prüfwert wird ersetzt; der Abschluss löscht ihn.
    Fehlt noch ein Teil der Sicherung, prüft der nächste Stundenlauf erneut.
    """
    day = today - datetime.timedelta(days=1)
    cursor = conn.execute('SELECT * FROM daily_stats WHERE date=?', (day.isoformat(),))
    row = cursor.fetchone()
    stored = dict(zip((column[0] for column in cursor.description), row)) if row else {}
    if not stored.get('archive_signature'):
        return 0
    try:
        if stored['archive_signature'] != _archive_signature(stored):
            return 0
        rows, reason = _read_complete_backup(day)
        if reason:
            return 0
        data = calculate_history_stats(rows)
        values = _daily_values(data)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        # Der Vortag darf das laufende Tagesarchiv nicht aufhalten.
        print('Archiv: Vortag bleibt unverändert: ' + str(exc))
        return 0
    if values['home_consumption'] is None:
        values = {}
    # Die Klima-Einzelaufteilung schließt _close_previous_climate_day ab.
    values.pop('climate_meters', None)
    if 'wallbox_history_quality' in values:
        _ensure_text_column(conn, 'wallbox_history_quality')
    changed = _upsert_changed(conn.cursor(), 'daily_stats', 'date', ('date', *values, 'archive_signature'),
                              (day.isoformat(), *values.values(), None))
    if values:
        _store_measure_only_display(conn, day, data)
    return int(changed)


def archive_today(conn=None, now=None):
    """Archiviert die laufende Webbilanz und ergänzt die Einzelaufteilung offener Messtage."""
    current_now = time.time() if now is None else float(now)
    today = datetime.date.today() if now is None else datetime.date.fromtimestamp(now)
    rows = _history_lines_for_date(today)
    cached = {}
    try:
        if datetime.date.fromtimestamp(os.path.getmtime(JSON_PATH)) == today:
            with open(JSON_PATH, encoding='utf-8') as stream:
                cached = json.load(stream)
    except (OSError, ValueError):
        pass
    if not isinstance(cached, dict):
        cached = {}
    if len(rows) >= 2:
        data = calculate_history_stats(rows, now=now) if now is not None else calculate_history_stats(rows)
        # Zusatzstatistik stammt weiterhin aus dem Tageserzeuger.
        for key in ('saved', 'saved_u', 'saved_td', 'saved_wb'):
            if key in cached:
                data[key] = cached[key]
    elif cached.get('sources', {}).get('home_energy_source'):
        data = cached
    else:
        print('Archiv: keine aktuelle Webbilanz oder Tageshistorie.')
        data = None
    values = _daily_values(data) if data is not None else {}
    if values and values['home_consumption'] is None:
        print('Archiv: Hausverbrauch unbekannt: ' + str(data['sources']['home_energy_source']))
    owns_connection = conn is None
    db_conn = init_db() if owns_connection else conn
    try:
        if owns_connection:
            db_conn.execute('BEGIN IMMEDIATE')
        previous_changed = _close_previous_climate_day(db_conn, today, current_now)
        previous_changed += _close_previous_day(db_conn, today)
        current_changed = False
        entries = json.loads(values.pop('climate_meters')) if 'climate_meters' in values else []
        if values:
            # Die Zusatzqualität gehört nur zu tatsächlich markierten Tagen.
            if 'wallbox_history_quality' in values:
                _ensure_text_column(db_conn, 'wallbox_history_quality')
            # Der Prüfwert erlaubt den einmaligen Abschluss am Folgetag.
            _ensure_text_column(db_conn, 'archive_signature')
            values['archive_signature'] = _archive_signature(values)
            columns = ('date', *values)
            current_changed = _upsert_changed(db_conn.cursor(), 'daily_stats', 'date', columns,
                                              (today.isoformat(), *values.values()))
        _store_measure_only_display(db_conn, today, data)
        split_changed = _store_climate_breakdown(db_conn, today, entries)
        changed = previous_changed + int(current_changed or split_changed)
        if owns_connection:
            db_conn.commit()
    finally:
        if owns_connection:
            db_conn.close()
    _ensure_mode_if_needed(DB_PATH, 0o664)
    _ensure_mode_if_needed(DB_DIR, config_secret_dir_mode())
    return int(changed)


def _history_lines_for_date(day):
    day_s = day.isoformat() if hasattr(day, "isoformat") else str(day)
    paths = [
        os.path.join(HISTORY_BACKUP_DIR, f"history_{day_s}.txt"),
        HISTORY_PATH,
    ]
    seen = set()
    rows = []
    for path in paths:
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if day_s not in line:
                        continue
                    try:
                        row = json.loads(line)
                    except Exception:
                        continue
                    ts = str(row.get("ts", ""))
                    if not ts.startswith(day_s):
                        continue
                    key = ts + "|" + str(row.get("e_home", "")) + "|" + str(row.get("home", ""))
                    if key in seen:
                        continue
                    seen.add(key)
                    rows.append(row)
        except Exception:
            continue
    # Doppelte Ortsstunden nach ihrem tatsächlichen Zeitpunkt ordnen.
    rows.sort(key=lambda r: (_parse_history_ts(r).timestamp()
                            if _parse_history_ts(r) is not None else float("-inf")))
    return rows

def _parse_history_ts(row):
    try:
        return datetime.datetime.fromisoformat(str(row.get("ts", "")).replace("Z", "+00:00"))
    except Exception:
        return None

def import_ertrag_file(filepath, file_date, cursor):
    """Hilfsfunktion zum Einlesen einer einzelnen Ertrag.txt Datei."""
    count = 0
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        for line in lines:
            if "Day Prognose" in line or "30Tage" in line or "Zeit Stat" in line:
                continue

            parts = line.split()
            if len(parts) >= 14 and parts[4] == '/' and parts[8] == '/':
                try:
                    time_gmt = float(parts[0])
                    pv_prog_pct = float(parts[5].replace('%', ''))
                    pv_real_pct = float(parts[6].replace('%', ''))
                    home_kwh_cum = float(parts[9])
                    wp_kwh_cum = float(parts[10])
                    temp_c = float(parts[11].replace('°', ''))
                    grid_kwh_cum = float(parts[13])

                    record_id = f"{file_date.isoformat()}_{time_gmt:.2f}"

                    columns = (
                        'id', 'date', 'time_gmt', 'pv_prog_pct', 'pv_real_pct',
                        'home_kwh_cum', 'wp_kwh_cum', 'temp_c', 'grid_kwh_cum',
                    )
                    values = (
                        record_id, file_date.isoformat(), time_gmt, pv_prog_pct,
                        pv_real_pct, home_kwh_cum, wp_kwh_cum, temp_c,
                        grid_kwh_cum,
                    )
                    if _upsert_changed(
                        cursor,
                        'ml_training_data',
                        'id',
                        columns,
                        values,
                    ):
                        count += 1
                except ValueError: pass
    except Exception: pass
    return count

def archive_ml_data(conn=None):
    """Liest die Ertrag.X.txt Datei des heutigen Tages."""
    today = datetime.date.today()
    ertrag_file = os.path.join(get_install_path(), f"Ertrag.{today.day}.txt")

    if not os.path.exists(ertrag_file):
        return 0

    owns_connection = conn is None
    db_conn = init_db() if owns_connection else conn
    changed = import_ertrag_file(ertrag_file, today, db_conn.cursor())
    if owns_connection:
        db_conn.commit()
        db_conn.close()
    return changed


def run_hourly_archive():
    """Bündelt reguläre Stundenwerte in einer gemeinsamen SQLite-Transaktion."""
    conn = init_db()
    try:
        conn.execute('BEGIN IMMEDIATE')
        archive_today(conn=conn)
        archive_ml_data(conn=conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    else:
        # Optionale Kostenfehler dürfen das festgeschriebene Kernarchiv nicht berühren.
        try:
            cost_accounting.archive_costs(conn, Path(DB_DIR).parent)
        except Exception as exc:
            print(f"  [WARN] Kostenhistorie übersprungen ({type(exc).__name__}): {exc}")
        try:
            cost_accounting.automatic_backfill(sys.modules[__name__], conn)
        except Exception as exc:
            print(f"  [WARN] Nachberechnung übersprungen ({type(exc).__name__}): {exc}")
    finally:
        conn.close()

def backfill_ml_data():
    """Liest ALLE vergangenen Ertrag.X.txt Dateien für das ML-Training ein."""
    install_path = get_install_path()
    conn = init_db()
    cursor = conn.cursor()
    today = datetime.date.today()
    total_count = 0

    for i in range(1, 32):
        ertrag_file = os.path.join(install_path, f"Ertrag.{i}.txt")
        if os.path.exists(ertrag_file):
            month = today.month
            year = today.year
            if i > today.day:
                month -= 1
                if month == 0:
                    month = 12; year -= 1
            try:
                file_date = datetime.date(year, month, i)
            except ValueError:
                mtime = os.path.getmtime(ertrag_file)
                file_date = datetime.date.fromtimestamp(mtime)

            added = import_ertrag_file(ertrag_file, file_date, cursor)
            if added > 0:
                print(f"✓ {os.path.basename(ertrag_file)} importiert ({file_date.isoformat()}) -> {added} Einträge")
            total_count += added

    conn.commit()
    conn.close()
    print(f"\nBackfill erfolgreich! Insgesamt {total_count} 15-Minuten-Datensätze geladen.")

def _read_complete_backup(day):
    """Vollständigkeit anhand Erzeugerformat, Tagesrändern und Intervallabdeckung."""
    path = Path(HISTORY_BACKUP_DIR) / ('history_' + day.isoformat() + '.txt')
    if not path.is_file():
        return None, 'Sicherung fehlt'
    try:
        raw = path.read_bytes()
        rows = [json.loads(line) for line in raw.decode('utf-8').splitlines() if line.strip()]
        if len(rows) < 2:
            return None, 'Sicherung unvollständig: weniger als zwei Messpunkte'
        zone = ZoneInfo('Europe/Berlin')
        start = datetime.datetime.combine(day, datetime.time(), zone).timestamp()
        end = datetime.datetime.combine(day + datetime.timedelta(days=1), datetime.time(), zone).timestamp()
        stamps = []
        for row in rows:
            stamp = _parse_history_ts(row)
            if stamp is None:
                raise ValueError('ungültiger Zeitstempel')
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=zone)
            if stamp.astimezone(zone).date() != day:
                raise ValueError('fremder Kalendertag')
            stamps.append(stamp.timestamp())
        if stamps[0] - start > 300 or end - stamps[-1] > 300:
            return None, 'Sicherung unvollständig: Tagesanfang oder Tagesende fehlt'
        if any(not 0 < b - a < 3600 for a, b in zip(stamps, stamps[1:])):
            return None, 'Sicherung unvollständig: Zeitlücke oder ungeordnete Messpunkte'
        return rows, None
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        return None, 'Sicherung ungültig: ' + str(exc)


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _readonly_database(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True, timeout=30)


def _verified_statistics_backup(changes, *, cost_only=False, deadline=None):
    """Konsistentes SQLite-Backup, vor der ersten Änderung dauerhaft geprüft."""
    if cost_only:
        return cost_accounting._verified_cost_backup(sys.modules[__name__], deadline=deadline)
    directory = Path(DB_DIR) / 'statistics_backups'
    directory.mkdir(mode=0o770, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix='tagesbilanz-', dir=directory))
    os.chmod(backup, 0o770)
    snapshot = backup / 'e3dc_stats.db'
    deadline = time.monotonic() + 30
    def progress(_status, _remaining, _total):
        if time.monotonic() > deadline:
            raise TimeoutError('SQLite-Backup überschreitet 30 Sekunden')
    # Die Wartungsverbindung hält BEGIN IMMEDIATE; die zweite Verbindung liest
    # den unveränderten, konsistenten Stand einschließlich eines vorhandenen WAL.
    with closing(_readonly_database(DB_PATH)) as source, closing(sqlite3.connect(snapshot)) as destination:
        source.backup(destination, pages=256, progress=progress, sleep=0.05)
        if destination.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise RuntimeError('SQLite-Backup ist nicht konsistent')
        for change in changes:
            columns = tuple(change['vorher'])
            row = destination.execute('SELECT ' + ', '.join(columns) +
                ' FROM daily_stats WHERE date=?', (change['tag'],)).fetchone()
            if row != tuple(change['vorher'].values()):
                raise RuntimeError('SQLite-Backup stimmt nicht mit dem Ausgangsstand überein')
    os.chmod(snapshot, 0o660)
    with snapshot.open('rb') as stream:
        os.fsync(stream.fileno())
    manifest = {'format': 'tagesbilanz_backup_v1', 'sha256': _sha256_file(snapshot),
                'datenbank': str(Path(DB_PATH).resolve()), 'tage': changes}
    manifest_path = backup / 'backup.json'
    with manifest_path.open('x', encoding='utf-8') as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(manifest_path, 0o660)
    for folder in (backup, directory):
        descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    if _sha256_file(snapshot) != manifest['sha256']:
        raise RuntimeError('Prüfsumme des SQLite-Backups stimmt nicht')
    return backup


def recalculate_statistics(*, apply=False, days=30, today=None):
    """Explizite Wartung für höchstens 30 abgeschlossene Tage, niemals beim Start."""
    if not 1 <= days <= 30:
        raise ValueError('Erlaubt sind 1 bis 30 Tage')
    today = today or datetime.datetime.now(ZoneInfo('Europe/Berlin')).date()
    report = {'modus': 'anwenden' if apply else 'trockenlauf', 'tage': [],
              'geändert': 0, 'backup': None, 'rückweg': None}
    if not Path(DB_PATH).is_file():
        raise FileNotFoundError('Statistikdatenbank fehlt: ' + DB_PATH)
    conn = sqlite3.connect(Path(DB_PATH).resolve().as_uri() + '?mode=rw', uri=True, timeout=30) if apply else _readonly_database(DB_PATH)
    try:
        # Vorhandene SQLite-Sperre statt einer unabhängigen Sperrdatei.
        conn.execute('BEGIN IMMEDIATE' if apply else 'BEGIN')
        existing = {row[1] for row in conn.execute('PRAGMA table_info(daily_stats)')}
        # Vor dem ersten regulären Archivzyklus kann die neue Hinweisspalte fehlen.
        # Der Trockenlauf bleibt lesend; nur vorhandene Spalten werden gewartet.
        maintenance_columns = tuple(key for key in MAINTENANCE_COLUMNS if key in existing)
        if maintenance_columns not in (MAINTENANCE_COLUMNS, MAINTENANCE_COLUMNS[:-1], MAINTENANCE_COLUMNS[:-2], MAINTENANCE_COLUMNS[:-3]):
            raise ValueError('Statistikdatenbank enthält nicht das unterstützte Wartungsschema')
        columns = ', '.join(maintenance_columns)
        changes = []
        for offset in range(1, days + 1):
            day = today - datetime.timedelta(days=offset)
            entry = {'tag': day.isoformat()}
            report['tage'].append(entry)
            old = conn.execute('SELECT ' + columns + ' FROM daily_stats WHERE date=?',
                               (day.isoformat(),)).fetchone()
            rows, reason = _read_complete_backup(day)
            if reason or old is None:
                entry.update(status='übersprungen', grund=reason or 'Statistikzeile fehlt')
                continue
            data = calculate_history_stats(rows)
            values = _daily_values(data)
            if values['home_consumption'] is None:
                entry.update(status='übersprungen', grund=data['sources']['home_energy_source'])
                continue
            before = dict(zip(maintenance_columns, old))
            after = {key: values.get(key) if key == 'wallbox_history_quality' else values[key] for key in maintenance_columns}
            entry.update(vorher=before, nachher=after,
                         differenz={key: round(after[key] - before[key], 6)
                             if isinstance(before[key], (int, float)) and isinstance(after[key], (int, float)) else None
                             for key in maintenance_columns},
                         quellen=data['sources'])
            if before == after:
                entry['status'] = 'unverändert'
                continue
            entry['status'] = 'geplant'
            changes.append(entry)
        if apply and changes:
            backup = _verified_statistics_backup(changes)
            report['backup'] = str(backup)
            report['rückweg'] = shlex.join([sys.executable, '-B', str(Path(__file__).resolve()),
                '--wiederherstellen', str(backup), '--web-root', str(Path(DB_DIR).parent)])
            for change in changes:
                assignments = ', '.join(key + '=?' for key in maintenance_columns)
                conn.execute('UPDATE daily_stats SET ' + assignments + ' WHERE date=?',
                    (*change['nachher'].values(), change['tag']))
            conn.commit()
            for change in changes:
                change['status'] = 'geändert'
            report['geändert'] = len(changes)
        else:
            conn.rollback()
    finally:
        conn.close()
    return report


def restore_statistics(backup):
    """Setzt betroffene Spalten transaktional zurück; spätere andere Daten bleiben."""
    backup = Path(backup)
    manifest = json.loads((backup / 'backup.json').read_text(encoding='utf-8'))
    snapshot = backup / 'e3dc_stats.db'
    if manifest.get('format') != 'tagesbilanz_backup_v1' or _sha256_file(snapshot) != manifest.get('sha256'):
        raise ValueError('Backupformat oder Prüfsumme ungültig')
    if manifest.get('datenbank') != str(Path(DB_PATH).resolve()):
        raise ValueError('Backup gehört zu einer anderen Statistikdatenbank')
    conn = sqlite3.connect(Path(DB_PATH).resolve().as_uri() + '?mode=rw', uri=True, timeout=30)
    try:
        conn.execute('BEGIN IMMEDIATE')
        pending = []
        with closing(_readonly_database(snapshot)) as source:
            if source.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise ValueError('Backup ist nicht konsistent')
            for change in manifest['tage']:
                columns = tuple(change['vorher'])
                if columns not in (MAINTENANCE_COLUMNS, MAINTENANCE_COLUMNS[:-1], MAINTENANCE_COLUMNS[:-2], MAINTENANCE_COLUMNS[:-3]):
                    raise ValueError('Backup enthält unerwartete Spalten')
                query = 'SELECT ' + ', '.join(columns) + ' FROM daily_stats WHERE date=?'
                before = source.execute(query, (change['tag'],)).fetchone()
                if before != tuple(change['vorher'].values()):
                    raise ValueError('Backupwerte und Beschreibung weichen ab')
                current = conn.execute(query, (change['tag'],)).fetchone()
                if current == before:
                    continue
                if current != tuple(change['nachher'].values()):
                    raise ValueError('Tageswerte inzwischen verändert: ' + change['tag'])
                pending.append((change['tag'], before, columns))
        for day, before, columns in pending:
            conn.execute('UPDATE daily_stats SET ' + ', '.join(key + '=?' for key in columns)
                         + ' WHERE date=?', (*before, day))
        conn.commit()
        return {'wiederhergestellt': len(pending), 'backup': str(backup)}
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description='Tagesarchiv und ausdrücklich aufgerufene Statistikwartung')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--kosten-nachberechnen', action='store_true', help='Kosten der letzten 30 Tage ergänzen')
    action.add_argument('--kosten-wiederherstellen', metavar='BACKUP')
    action.add_argument('--nachberechnen', action='store_true', help='Letzte 30 abgeschlossene Tage prüfen')
    action.add_argument('--wiederherstellen', metavar='BACKUP')
    action.add_argument('--backfill', action='store_true', help='Bestehender ML-Historienimport')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--trockenlauf', action='store_true', help='Standard bei --nachberechnen; schreibt nichts')
    mode.add_argument('--anwenden', action='store_true', help='Nach verifiziertem Backup anwenden')
    parser.add_argument('--web-root', default='/var/www/html', help='Web-Verzeichnis der laufenden Instanz')
    args = parser.parse_args()
    if (args.anwenden or args.trockenlauf) and not (args.nachberechnen or args.kosten_nachberechnen):
        parser.error('--anwenden/--trockenlauf benötigen --nachberechnen oder --kosten-nachberechnen')
    global DB_DIR, DB_PATH, JSON_PATH, HISTORY_PATH, HISTORY_BACKUP_DIR, DAILY_STATS_HELPER
    root = Path(args.web_root).resolve()
    DB_DIR, DB_PATH = str(root / 'data'), str(root / 'data/e3dc_stats.db')
    JSON_PATH, HISTORY_PATH = str(root / 'ramdisk/daily_stats.json'), str(root / 'ramdisk/live_history.txt')
    HISTORY_BACKUP_DIR, DAILY_STATS_HELPER = str(root / 'data/history_backups'), str(root / 'daily_stats_cli.php')
    try:
        if args.kosten_nachberechnen:
            result = cost_accounting.maintain(sys.modules[__name__], apply=args.anwenden)
        elif args.kosten_wiederherstellen:
            result = cost_accounting.restore(sys.modules[__name__], args.kosten_wiederherstellen)
        elif args.nachberechnen:
            result = recalculate_statistics(apply=args.anwenden)
        elif args.wiederherstellen:
            result = restore_statistics(args.wiederherstellen)
        elif args.backfill:
            backfill_ml_data()
            return 0
        else:
            run_hourly_archive()
            return 0
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, RuntimeError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print('Statistik unverändert oder Transaktion zurückgerollt: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
