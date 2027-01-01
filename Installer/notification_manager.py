#!/usr/bin/env python3
import time
import sys
import subprocess
import os
import json
import stat
from datetime import datetime, timedelta
from pathlib import Path

try:
    from quiet_logging import ensure_utf8_stdio
except ImportError:
    from Installer.quiet_logging import ensure_utf8_stdio

try:
    from json_cache import atomic_write_json
    from release_version import stable_update_check
except ImportError:
    from Installer.json_cache import atomic_write_json
    from Installer.release_version import stable_update_check

V4_CONFIG = '/var/www/html/data/e3dc_v4.json'
UPDATE_DISPATCHER = '/usr/local/sbin/e3dc-web-update-launcher'
# Überlebt Dienst- und Rechnerneustart: Tag des letzten Updateversuchs und zuletzt gemeldete Version.
UPDATE_STATE_FILE = '/var/www/html/data/update_notifier_state.json'

def read_config():
    # 1. Versuch: Lese blitzschnell aus dem RAM-Disk Cache des Webportals
    cache_file = '/var/www/html/ramdisk/e3dc_config_cache.json'
    try:
        if os.path.exists(cache_file):
            with open(cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if 'config' in data:
                    return data['config']
    except: pass

    # 2. Fallback: Direkt aus e3dc_v4.json lesen (Single Source of Truth)
    config = {}
    try:
        with open(V4_CONFIG, 'r', encoding='utf-8') as f:
            for k, v in json.load(f).items():
                config[str(k).lower()] = str(v)
    except: pass
    return config

def get_ha_status():
    """Liest den aktuellen Cluster-Status aus der RAM-Disk."""
    try:
        with open('/var/www/html/ramdisk/ha_status.json', 'r') as f:
            return json.load(f)
    except:
        return {"mode": "off", "state": "unknown"}

def safe_execute(cmd_list, silent=False):
    """Führt einen Befehl sicher aus, falls die Zieldatei existiert."""
    try:
        script_path = cmd_list[1] if len(cmd_list) > 1 else cmd_list[0]
        if os.path.exists(script_path):
            
            res = subprocess.run(cmd_list, capture_output=True, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=False)
            
            if res.stderr.strip() and res.returncode != 0:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Fehler bei {' '.join(cmd_list)}:\n{res.stderr.strip()}", flush=True)
            elif res.stderr.strip() and not silent:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Hinweis von {' '.join(cmd_list)}:\n{res.stderr.strip()}", flush=True)
            if res.returncode != 0 and res.stdout.strip():
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Ausgabe:\n{res.stdout.strip()}", flush=True)
            if res.returncode != 0:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Befehl fehlgeschlagen (Rückgabecode {res.returncode}): {' '.join(cmd_list)}", flush=True)
                return False
            return True
        else:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Überspringe (Datei fehlt): {script_path}", flush=True)
            return False
    except Exception as e:
        print(f"Fehler bei der Ausführung von {cmd_list}: {e}", flush=True)
        return False

def normalize_time(t_str):
    """Stellt sicher, dass die Zeit immer HH:MM ist (z.B. 7:00 -> 07:00)"""
    try:
        h, m = map(int, t_str.split(':'))
        return f"{h:02d}:{m:02d}"
    except:
        return t_str


def _consume_docker_restart_flag(path):
    """Konsumiert genau das reguläre, inhaltlich gebundene Neustartflag."""
    before = os.lstat(path)
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_nlink != 1
        or before.st_size != 2
        or stat.S_IMODE(before.st_mode) != 0o660
    ):
        raise RuntimeError("Neustartflag verletzt Typ-, Link- oder Größenvertrag")

    open_flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise RuntimeError("O_NOFOLLOW ist für den Neustartflag-Vertrag nicht verfügbar")
    descriptor = os.open(path, open_flags | nofollow)
    try:
        opened = os.fstat(descriptor)
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_nlink != 1
            or opened.st_size != 2
            or stat.S_IMODE(opened.st_mode) != 0o660
            or (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino)
        ):
            raise RuntimeError("Neustartflag driftete beim sicheren Öffnen")
        payload = os.read(descriptor, 3)
        after_read = os.fstat(descriptor)
        at_path = os.lstat(path)
        if (
            payload != b"1\n"
            or (after_read.st_dev, after_read.st_ino, after_read.st_size)
            != (opened.st_dev, opened.st_ino, opened.st_size)
            or (at_path.st_dev, at_path.st_ino, at_path.st_size)
            != (opened.st_dev, opened.st_ino, opened.st_size)
            or at_path.st_nlink != 1
            or not stat.S_ISREG(at_path.st_mode)
            or stat.S_IMODE(at_path.st_mode) != 0o660
        ):
            raise RuntimeError("Neustartflag-Inhalt oder Inode ist nicht stabil gebunden")
    finally:
        os.close(descriptor)

    final = os.lstat(path)
    if (
        (final.st_dev, final.st_ino, final.st_size)
        != (before.st_dev, before.st_ino, before.st_size)
        or final.st_nlink != 1
        or not stat.S_ISREG(final.st_mode)
        or stat.S_IMODE(final.st_mode) != 0o660
    ):
        raise RuntimeError("Neustartflag driftete vor dem Konsum")
    os.unlink(path)

def is_true(val):
    return str(val).lower() in ['1', 'true', 'on']

def send_push(script_dir, title, body, url, *extra):
    """Verschickt einen Web-Push und liefert die Antwort von send_push.py ({} = kein auswertbares Ergebnis)."""
    try:
        result = subprocess.run([
            sys.executable, os.path.join(script_dir, 'send_push.py'), title, body, '--url', url, *extra,
        ], capture_output=True, text=True, encoding="utf-8", errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=30, check=False)
        delivery = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}
    return delivery if result.returncode == 0 and isinstance(delivery, dict) else {}


def notify_heatpump_channel_alarm(cfg, last_run, script_dir):
    """Meldet einen offenen SHI-Rücknahmealarm einmal; Fehlversand wird wiederholt."""
    try:
        with open('/var/www/html/ramdisk/luxtronik.json', 'r', encoding='utf-8') as stream:
            alarm = json.load(stream).get('heatpump_channel_alarm') or {}
    except (OSError, ValueError, TypeError, AttributeError):
        return
    if not isinstance(alarm, dict):
        return
    if alarm.get('active') is not True:
        last_run.pop('heatpump_channel_alarm', None)
        return
    raw_channels = alarm.get('channels')
    if not isinstance(raw_channels, (list, tuple)):
        return
    channels = tuple(name for name in ('hz', 'ww') if name in raw_channels)
    if not channels or not is_true(cfg.get('push_notify_warnings', '0')):
        return
    if last_run.get('heatpump_channel_alarm') == channels:
        return
    title = 'Wärmepumpe: Rücknahme nicht bestätigt'
    body = 'Heizen' if channels == ('hz',) else 'Warmwasser' if channels == ('ww',) else 'Heizen und Warmwasser'
    body += ': Grundzustand nicht bestätigt. Bitte SHI-Verbindung und Gerätestatus prüfen.'
    if send_push(script_dir, title, body, '/index.php?seite=waermepumpe').get('success') is True:
        last_run['heatpump_channel_alarm'] = channels
    else:
        print('Wärmepumpe: Alarm-Push nicht bestätigt; erneuter Versuch folgt.', flush=True)


def _log(text):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {text}", flush=True)


def _update_state(**changes):
    """Liest den dauerhaften Update-Stand; mit Änderungen schreibt sie ihn zuerst (OSError bei Fehlschlag)."""
    try:
        with open(UPDATE_STATE_FILE, 'r', encoding='utf-8') as stream:
            state = json.load(stream)
    except (OSError, ValueError):
        state = {}
    if not isinstance(state, dict):
        state = {}
    if changes:
        state.update(changes)
        atomic_write_json(UPDATE_STATE_FILE, state)
    return state


def start_web_update():
    """Übergibt das Update an denselben root-eigenen Hintergrundauftrag wie die Weboberfläche."""
    if not (os.path.isfile(UPDATE_DISPATCHER) and os.access(UPDATE_DISPATCHER, os.X_OK)):
        _log(f"Auto-Update nicht möglich: {UPDATE_DISPATCHER} fehlt oder ist nicht ausführbar.")
        return
    cmd = [UPDATE_DISPATCHER] if os.geteuid() == 0 else ['/usr/bin/sudo', '-n', '--', UPDATE_DISPATCHER]
    try:
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace", timeout=30, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        _log(f"Auto-Update konnte nicht gestartet werden: {exc}")
        return
    if result.returncode == 0:
        _log("Auto-Update gestartet: e3dc-web-update.service; Protokoll: /var/log/e3dc-control/web-update.log")
    else:
        _log(f"Auto-Update abgelehnt (Rückgabecode {result.returncode}):\n{(result.stdout or '').strip()}")


def check_for_update(cfg, last_run, now, script_dir, is_standby):
    """Prüft täglich zur Auto-Update-Uhrzeit den veröffentlichten Release: Auto-Update (Bare Metal) oder Push-Hinweis."""
    # Seit dem letzten Durchlauf verstrichene Zeit: Eine lange Aufgabe des Dienstes darf die Minute nicht verschlucken.
    # Monoton gemessen, damit ein Uhrensprung nach dem Start keine alte Uhrzeit nachholt.
    tick = time.monotonic()
    window_start = (now - timedelta(seconds=tick - last_run.get('update_tick', tick))).replace(second=0, microsecond=0)
    last_run['update_tick'] = tick
    auto_update = is_true(cfg.get('auto_update_enable', '0'))
    # Wie im Config-Editor gilt ohne gespeicherten Wert „an“.
    if is_standby or not (auto_update or is_true(str(cfg.get('push_notify_updates', '')) or '1')):
        return
    if auto_update and (os.environ.get("E3DC_CONTAINER_MODE") == "1" or os.path.isfile('/.dockerenv')):
        return  # Im Container führt Watchtower das Auto-Update aus (7b).
    try:
        hour, minute = map(int, str(cfg.get('auto_update_time', '23:00')).split(':'))
        due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    except ValueError:
        due = now.replace(hour=23, minute=0, second=0, microsecond=0)
    if not window_start <= due <= now or last_run.get('update_check') == due:
        return
    last_run['update_check'] = due

    release = stable_update_check(Path(script_dir).parent)
    if release.get('success') is not True:
        _log(f"Update-Prüfung ohne Ergebnis: {release.get('error') or 'unbekannter Fehler'}")
        return
    if release.get('missing') != 1:
        return
    today, version = now.strftime('%Y-%m-%d'), str(release['target_version'])
    try:
        # Der Vermerk steht vor der Aktion; ohne ihn gibt es weder Update noch Meldung.
        state = _update_state()
        if auto_update:
            if state.get('attempt_date') != today:
                _update_state(attempt_date=today)
                start_web_update()
        elif state.get('notified_version') != version:
            _update_state(notified_version=version)
            delivery = send_push(
                script_dir, 'Neues Update verfügbar!',
                f"E3DC-Control {version} ist veröffentlicht, installiert ist {release['current_version']}. "
                "Bitte im System-Menü aktualisieren.", '/index.php?seite=config',
                '--actions', json.dumps([{"action": "update_now", "title": "Jetzt aktualisieren"}]),
            )
            # Sicher nichts verschickt (kein Gerät, kein Schlüssel, Dienst nicht erreichbar): am nächsten Tag erneut.
            if delivery.get('retryable') is True or delivery.get('configured') is False:
                _update_state(notified_version=state.get('notified_version'))
    except OSError as exc:
        _log(f"Update-Stand nicht gespeichert, keine Aktion: {exc}")


def send_boot_message(last_run):
    """Startmeldung; scheitert der Versand (Netz noch nicht bereit), folgt je Minute ein Versuch, 15 Minuten lang."""
    tick = time.monotonic()
    if last_run.get('boot') == 'done' or tick < last_run.get('boot_next', tick):
        return
    until = last_run.setdefault('boot_until', tick + 15 * 60)
    sent = safe_execute(["/usr/bin/php", "/var/www/html/send_status_telegram.php", "boot"])
    if sent or time.monotonic() >= until:
        last_run['boot'] = 'done'
    last_run['boot_next'] = time.monotonic() + 60


def main():
    ensure_utf8_stdio()
    print("Starte E3DC Notification & Schedule Manager...", flush=True)
    last_run = {}
    script_dir = os.path.dirname(os.path.abspath(__file__))

    sqlite_script = os.path.join(script_dir, "sqlite_archiver.py")
    ml_script = os.path.join(script_dir, "ml_predictor.py")
    
    while True:
        cfg = read_config()
        now = datetime.now()
        c_time = now.strftime("%H:%M")
        c_date = now.strftime("%Y-%m-%d")
        c_minute = now.strftime("%M")
        
        # HA-Status ermitteln (Slave im Standby darf keine Stats senden)
        ha_status = get_ha_status()
        is_standby = (ha_status.get('mode') == 'slave' and ha_status.get('state') != 'failover')

        if not is_standby:
            notify_heatpump_channel_alarm(cfg, last_run, script_dir)

        # Update-Hinweis und Auto-Update auf Bare Metal, vor den länger laufenden Aufgaben
        check_for_update(cfg, last_run, now, script_dir, is_standby)

        # 1. Boot-Benachrichtigung einmalig nach dem Start des Dienstes senden
        if not is_standby:
            send_boot_message(last_run)

        # 2. Täglicher Statusbericht (Uptime, Temp)
        if is_true(cfg.get('telegram_status_enable', '0')) and not is_standby:
            status_time = normalize_time(cfg.get('telegram_status_time', '12:00'))
            run_id = f"{c_date}_{status_time}"
            if c_time == status_time and last_run.get('status') != run_id:
                # safe_execute(["/bin/bash", "/usr/local/bin/boot_notify.sh", "status"])
                if safe_execute(["/usr/bin/php", "/var/www/html/send_status_telegram.php"]):
                    last_run['status'] = run_id

        # 3. Tägliche Statistik (gestern)
        if is_true(cfg.get('telegram_stats_enable', '0')) and not is_standby:
            stats_time = normalize_time(cfg.get('telegram_stats_time', '07:00'))
            run_id = f"{c_date}_{stats_time}"
            if c_time == stats_time and last_run.get('stats') != run_id:
                if safe_execute(["/usr/bin/php", "/var/www/html/send_daily_telegram.php"]):
                    last_run['stats'] = run_id

        # 4. Wöchentliche Statistik (Sonntag = 6)
        if is_true(cfg.get('telegram_weekly_enable', '0')) and not is_standby:
            try: weekly_day = int(cfg.get('telegram_weekly_day', '6'))
            except: weekly_day = 6
            weekly_time = normalize_time(cfg.get('telegram_weekly_time', '20:00'))
            run_id = f"{c_date}_{weekly_time}"
            if c_time == weekly_time and now.weekday() == weekly_day and last_run.get('weekly') != run_id:
                if safe_execute(["/usr/bin/php", "/var/www/html/send_weekly_telegram.php"]):
                    last_run['weekly'] = run_id

        # 5. History Backup (Immer um Mitternacht)
        backup_id = f"{c_date}_00:00"
        if c_time == "00:00" and last_run.get('backup') != backup_id and not is_standby:
            if safe_execute(["/usr/bin/php", "/var/www/html/backup_history.php"]):
                last_run['backup'] = backup_id

        # Stündliche Minutensicherung vor der Berechnung der Tageszeile.
        history_id = f"{c_date}_{now.strftime('%H')}"
        if c_minute == "55" and last_run.get('history_backup') != history_id and not is_standby:
            if safe_execute(["/usr/bin/php", "/var/www/html/backup_history.php", "--heute"]):
                last_run['history_backup'] = history_id

        # 6. SQLite Archiver (Immer um Minute 55, ersetzt Cron)
        archiver_id = f"{c_date}_{now.strftime('%H')}"
        if c_minute == "55" and last_run.get('archiver') != archiver_id and not is_standby:
            safe_execute(["/usr/bin/python3", sqlite_script])
            last_run['archiver'] = archiver_id
            
        # 6b. ML-Modelltraining: stündlich prüfen, fällig jede Nacht ab 03:00 Uhr (auch nachträglich)
        ml_train_id = f"{c_date}_{now.strftime('%H')}"
        if c_minute == "00" and last_run.get('ml_train') != ml_train_id and not is_standby:
            safe_execute(["/usr/bin/python3", ml_script, "--train-due"], silent=True)
            last_run['ml_train'] = ml_train_id
            
        # 6c. Tägliche KI-Prognose (Um 00:05 Uhr)
        ml_pred_id = f"{c_date}_predict"
        if c_time == "00:05" and last_run.get('ml_predict') != ml_pred_id and not is_standby:
            safe_execute(["/usr/bin/python3", ml_script, "--predict"])
            last_run['ml_predict'] = ml_pred_id

        # 7. Live History Writer (Jede Minute, ersetzt Cron)
        history_id = f"{c_date}_{c_time}"
        if last_run.get('history') != history_id and not is_standby:
            safe_execute(
                [
                    "/usr/bin/php",
                    "/var/www/html/get_live_json.php",
                    "--history-sample",
                ],
                silent=True,
            )
            last_run['history'] = history_id

        # 7b. Docker-Auto-Update: Der Nutzer entscheidet im Config-Editor
        # (auto_update_enable, auto_update_time); Watchtower führt nur aus.
        # Ohne neues Image bleibt der Lauf leer, der Container läuft weiter.
        # Bare Metal übernimmt denselben Schalter in check_for_update().
        if os.environ.get("E3DC_CONTAINER_MODE") == "1" and is_true(cfg.get('auto_update_enable', '0')) and not is_standby:
            auto_update_time = normalize_time(cfg.get('auto_update_time', '23:00'))
            auto_update_id = f"{c_date}_{auto_update_time}"
            if c_time == auto_update_time and last_run.get('docker_auto_update') != auto_update_id:
                last_run['docker_auto_update'] = auto_update_id
                print(
                    f"[{datetime.now().strftime('%H:%M:%S')}] Auto-Update: Signal an Watchtower "
                    f"({auto_update_time} Uhr).",
                    flush=True,
                )
                safe_execute([
                    "/usr/bin/python3",
                    os.path.join(script_dir, "docker_watchtower_client.py"),
                    "trigger",
                    "--reason",
                    "schedule",
                ])

        # 8. Docker-Neustartsignal: Das Entfernen bestätigt genau einen Konsum.
        # Der ungleiche Exit wird von PID 1 über wait -n erkannt und beendet den
        # vollständigen Dienstsatz; restart: unless-stopped startet ihn neu.
        restart_flag = "/var/www/html/ramdisk/restart_container.flag"
        if os.environ.get("E3DC_CONTAINER_MODE") == "1" and os.path.lexists(restart_flag):
            try:
                _consume_docker_restart_flag(restart_flag)
            except Exception as exc:
                print(
                    f"[{datetime.now().strftime('%H:%M:%S')}] Neustartflag konnte nicht sicher konsumiert werden: {exc}",
                    flush=True,
                )
                raise SystemExit(74)
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Neustartflag konsumiert. "
                "Notifier beendet sich für den vollständigen Container-Neustart.",
                flush=True,
            )
            raise SystemExit(75)

        time.sleep(10) # 10s Taktung für minütliche Präzision

if __name__ == '__main__':
    main()
